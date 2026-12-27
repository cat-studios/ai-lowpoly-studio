"""Settings -> Free up disk space (web/storage_web.py): what it counts and what its buttons remove.
python -m unittest discover tests"""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "web"), str(ROOT / "pipeline")]
import server  # noqa: E402
import storage_web as W  # noqa: E402

FILES = {"build/a/frames/0001.png": 10, "build/a/frames/sub/0002.png": 5, "build/a/scene1/frames/0001.png": 7,
         "build/a/scene.blend": 100, "build/a/timing.json": 3, "build/tts_cache/x.wav": 40, "build/igpost/a.mp4": 9,
         "output/a.mp4": 50, "output/a_cover.jpg": 2, "output/previous/a-1.mp4": 20, "output/.trash/old.mp4": 30,
         "sets/s.json": 4, "sets/s.png": 6, "sets/.hidden.json": 1, "sets/.trash/t.json": 8, "assets/props/p.json": 2}


class Disk(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for name, size in FILES.items():
            p = self.root / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b"x" * size)

    def left(self):
        return {p.relative_to(self.root).as_posix() for p in self.root.rglob("*") if p.is_file()}

    def test_sizes(self):
        r = W.report(self.root)
        self.assertEqual({g["key"]: (g["bytes"], g["files"]) for g in r["groups"]},
                         {"frames": (122, 4), "old": (0, 0), "leftover": (0, 0), "logs": (0, 0), "previous": (20, 1), "posting": (0, 0), "recordings": (0, 0), "trash": (38, 2), "generated": (12, 3), "tts": (40, 1), "videos": (50, 1)})
        self.assertEqual(r["total"], 282)
        self.assertEqual(W.group(self.root, "trash")["parts"], [{"path": "output/.trash", "bytes": 30, "files": 1},
                                                                 {"path": "sets/.trash", "bytes": 8, "files": 1}])
        self.assertEqual(self.left(), set(FILES))                    # looking removes nothing
        with tempfile.TemporaryDirectory() as empty:
            self.assertEqual(W.report(empty)["total"], 0)

    @unittest.skipUnless(os.name == "nt", "junctions")
    def test_never_through_a_link(self):
        with tempfile.TemporaryDirectory() as far:
            for name in ("frames/1.png", "old.log"):
                (Path(far) / name).parent.mkdir(exist_ok=True)
                (Path(far) / name).write_bytes(b"x")
            os.utime(Path(far) / "old.log", (5, 5))
            (self.root / "logs").mkdir()
            for link in ("build/x", "logs/jobs"):
                subprocess.run(["cmd", "/c", "mklink", "/J", str(self.root / link), far], check=True, capture_output=True)
            self.addCleanup(lambda: [os.rmdir(self.root / link) for link in ("build/x", "logs/jobs")])
            for what in ("leftover", "logs", "frames"):
                W.clean(self.root, what)
            self.assertTrue((Path(far) / "frames/1.png").exists() and (Path(far) / "old.log").exists())

    def test_only_old_or_removed_videos_and_old_logs(self):
        for name in ("build/b/frames/1.png", "build/a_nokw/frames/1.png", "episodes/a.json", "logs/trace/jobs/old.jsonl",
                     "logs/trace/jobs/new.jsonl", "logs/server-2026-01-01.log", "logs/trace/keep.txt"):
            p = self.root / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b"x" * 11)
        for name in ("build/a/frames", "build/a/scene1/frames", "build/a/scene.blend", "logs/trace/jobs/old.jsonl", "logs/server-2026-01-01.log"):
            os.utime(self.root / name, (5, 5))
        before = self.left()
        self.assertEqual(W.clean(self.root, "leftover")["freed"], 11)
        self.assertEqual(before - self.left(), {"build/b/frames/1.png"})         # a_nokw is a copy of a, which is there
        self.assertEqual(W.clean(self.root, "logs")["freed"], 22)
        self.assertEqual(W.clean(self.root, "old")["freed"], 122)
        self.assertEqual(before - self.left(), {"build/b/frames/1.png", "logs/trace/jobs/old.jsonl", "logs/server-2026-01-01.log",
                                                "build/a/frames/0001.png", "build/a/frames/sub/0002.png",
                                                "build/a/scene1/frames/0001.png", "build/a/scene.blend"})

    def test_the_cut_of_a_gameplay_video(self):
        for name in ("build/gameplay_x/game.mp4", "build/gameplay_x/parts.json", "output/gameplay_x.mp4"):
            (self.root / name).parent.mkdir(exist_ok=True)
            (self.root / name).write_bytes(b"x" * 1000)
        self.assertIn("gameplay cuts", W.group(self.root, "frames")["label"])
        before = self.left()
        self.assertEqual(W.clean(self.root, "frames")["freed"], 1122)
        self.assertEqual({n for n in before - self.left() if "gameplay" in n}, {"build/gameplay_x/game.mp4"})

    def test_the_copies_made_for_posting(self):
        d = self.root / "build/igpost"
        for name in ("a.mp4", "previous_a.mp4", "busy.mp4", "notes.json", "sub/deep.mp4"):
            (d / name).parent.mkdir(exist_ok=True)
            (d / name).write_bytes(b"x" * 9)
            os.utime(d / name, (5, 5))
        (d / "now.mp4").write_bytes(b"x" * 9)                        # just made: its post may still be running
        g = W.group(self.root, "posting")
        self.assertEqual((g["bytes"], g["files"], g["action"]), (27, 3, "delete"))
        rm = W._rm

        def locked(p):
            if p.name == "busy.mp4":
                raise PermissionError("in use")
            rm(p)
        with mock.patch.object(W, "_rm", locked):
            self.assertEqual(W.clean(self.root, "posting"), {"ok": True, "freed": 18})
        self.assertEqual(self.left(), (set(FILES) - {"build/igpost/a.mp4"})
                         | {f"build/igpost/{n}" for n in ("busy.mp4", "notes.json", "sub/deep.mp4", "now.mp4")})

    @unittest.skipUnless(os.name == "nt", "Windows links")
    def test_the_copies_are_never_looked_for_through_a_link(self):
        d = self.root / "build/igpost"
        (d / "a.mp4").unlink()
        d.rmdir()
        os.utime(self.root / "output/a.mp4", (5, 5))
        subprocess.run(["cmd", "/c", "mklink", "/J", str(d), str(self.root / "output")], check=True, capture_output=True)
        self.addCleanup(os.rmdir, d)
        self.assertEqual(W.clean(self.root, "posting")["freed"], 0)
        self.assertTrue((self.root / "output/a.mp4").exists())

    def recording(self, rid, whole=True, old=True):
        d = self.root / "recordings" / rid
        d.mkdir(parents=True)
        (d / ("source.mp4" if whole else "source.part")).write_bytes(b"x" * 60)
        rec = {"id": rid, "size": 60 if whole else 90, "file": "source.mp4", **({"seconds": 5} if whole else {})}
        (d / "recording.json").write_text(json.dumps(rec), encoding="utf-8")
        for p in d.iterdir():
            if old:
                os.utime(p, (5, 5))
        return sum(p.stat().st_size for p in d.iterdir())

    def there(self):
        return {p.name for p in (self.root / "recordings").iterdir()}

    def test_the_gameplay_recordings(self):
        size = self.recording("done", old=False) + self.recording("given_up", whole=False)
        self.recording("sent_now", whole=False, old=False)
        self.recording("goes_on", whole=False)                       # its file was just chosen again: no new byte yet
        os.utime(self.root / "recordings/goes_on/recording.json")
        (self.root / "recordings/boxes.json").write_text("{}")
        g = W.group(self.root, "recordings")
        self.assertEqual((g["bytes"], g["files"], g["action"]), (size, 4, "trash"))
        self.assertEqual(W.clean(self.root, "recordings"), {"ok": True, "freed": 0})
        self.assertEqual(self.there(), {"sent_now", "goes_on", "boxes.json", ".trash"})
        self.assertEqual({p.name.rsplit("-", 2)[0] for p in (self.root / "recordings/.trash").iterdir()}, {"done", "given_up"})
        self.assertEqual(W.group(self.root, "recordings")["bytes"], 0)
        self.assertEqual(W.clean(self.root, "trash")["freed"], 38 + size)
        self.assertEqual(self.there(), {"sent_now", "goes_on", "boxes.json", ".trash"})

    def test_a_recording_in_use_stays(self):
        for rid in ("made_now", "open_file", "free"):
            self.recording(rid)
        move = W.G._move

        def locked(src, dst):
            if src.name == "open_file":
                raise PermissionError("in use")
            move(src, dst)
        job = server.Job("gameplay", "x", [], result={"recording": "made_now"})      # started after the button was pressed
        with mock.patch.dict(server.JOBS, {job.id: job}, clear=True), mock.patch.object(W.G, "_move", locked):
            W.clean(self.root, "recordings")
        self.assertEqual(self.there(), {"made_now", "open_file", ".trash"})

    def test_a_recording_that_changes_while_it_is_counted(self):
        self.recording("a")
        with mock.patch.object(W.G, "_whole", side_effect=FileNotFoundError("renamed")):
            self.assertEqual(W.group(self.root, "recordings")["bytes"], 0)

    @unittest.skipUnless(os.name == "nt", "junctions")
    def test_a_linked_recording_stays(self):
        self.recording("here")
        with tempfile.TemporaryDirectory() as far:
            (Path(far) / "recording.json").write_text("{}")
            os.utime(Path(far) / "recording.json", (5, 5))
            link = self.root / "recordings/linked"
            subprocess.run(["cmd", "/c", "mklink", "/J", str(link), far], check=True, capture_output=True)
            self.addCleanup(lambda: link.is_junction() and os.rmdir(link))
            W.clean(self.root, "recordings")
            self.assertEqual(self.there(), {"linked", ".trash"})
            os.rmdir(link)

    def test_the_page_lists_every_group(self):
        js = (ROOT / "web/js/settings.js").read_text(encoding="utf-8")
        self.assertEqual(re.findall(r"(\w+): \"", js.split("const DISK_GROUPS = {")[1].split("};")[0]), list(W.GROUPS))

    def test_nothing_goes_while_a_job_is_open(self):
        os.utime(self.root / "build/igpost/a.mp4", (5, 5))
        h = mock.Mock()
        h.body_json.return_value = {"what": "posting"}
        with self.assertRaisesRegex(ValueError, "1 job"):
            W.handle(h, "POST", ["clean"], root=self.root, busy=[object()])
        self.assertEqual(self.left(), set(FILES))
        W.handle(h, "POST", ["clean"], root=self.root, busy=[])
        self.assertEqual(self.left(), set(FILES) - {"build/igpost/a.mp4"})

    def test_the_buttons(self):
        self.assertEqual(W.clean(self.root, "frames")["freed"], 122)
        now = {n for n in FILES if "frames" not in n and "scene.blend" not in n}
        self.assertEqual(self.left(), now)
        self.assertEqual(W.clean(self.root, "previous")["freed"], 0)
        self.assertEqual(len(list((self.root / "output/.trash").glob("a-1-trashed-*.mp4"))), 1)
        self.assertEqual(W.clean(self.root, "trash")["freed"], 58)
        self.assertEqual(self.left(), {n for n in now if ".trash" not in n and "previous" not in n})
        for bad in ("tts", "videos", "", "igpost"):
            with self.assertRaises(ValueError):
                W.clean(self.root, bad)


if __name__ == "__main__":
    unittest.main()
