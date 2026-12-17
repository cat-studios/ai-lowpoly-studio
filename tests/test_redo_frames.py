"""The check's redo (--redo-shots) draws only its shots again; failed or stopped, the finished render is whole again; a
later text change keeps its cameras (code check 2026-12-17, findings 14 and 16). Blender is a stand-in here: it writes
each missing frame with its shot's camera in it.  python -m unittest discover tests"""
import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
import run_episode as R  # noqa: E402

NAME = "zz_test_redo_frames"
BUILD = ROOT / "build" / NAME


class Encoding(Exception):
    """The frames are done, the video would be put together now."""


class Redo(unittest.TestCase):
    place = None                                         # the shots' own place

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(shutil.rmtree, BUILD, True)
        shutil.rmtree(BUILD, ignore_errors=True)
        self.file, self.runs, self.stop_after = Path(tmp.name) / f"{NAME}.json", 0, None
        self.ep = {"title": "T", "set": "cafe", "fps": 10, "music": "", "ambience": "",
                   "shots": [{"line": x, "camera": c, **({"set": self.place} if self.place else {})}
                             for x, c in (("One two three.", "medium"), ("Four five.", "wide"), ("Six.", "waist"))]}

    def blender(self, cmd, **kw):
        if not any("blender_build" in str(c) for c in cmd):
            raise AssertionError(cmd)
        ep_file, frames = Path(cmd[-3]), Path(cmd[-2])
        ep, f, shots = json.loads(ep_file.read_text(encoding="utf-8")), 1, []
        self.runs += 1
        self.drawn = []
        frames.mkdir(parents=True, exist_ok=True)
        for s in ep["shots"]:
            n = max(1, round(s["duration"] * ep["fps"]))
            shots.append({"f0": f, "n": n})
            f += n
        (ep_file.parent / "timing.json").write_text(json.dumps({"fps": ep["fps"], "total_frames": f - 1, "shots": shots}))
        for k, t in enumerate(shots):
            for i in range(t["f0"], t["f0"] + t["n"]):
                p = frames / f"f_{i:04d}.png"
                if p.exists() and ep.get("_resume_frames"):
                    continue
                if self.stop_after is not None and len(self.drawn) >= self.stop_after:
                    raise KeyboardInterrupt
                p.write_text(f"{ep['shots'][k]['camera']} run {self.runs}")
                self.drawn.append(k)
        return mock.Mock(returncode=0)

    def run_it(self, *more):
        self.file.write_text(json.dumps(self.ep), encoding="utf-8")
        self.drawn = []
        with mock.patch.object(R.subprocess, "run", self.blender), mock.patch.object(R, "tool", lambda n, *a: n), \
                mock.patch("sfx.generate_builtin"), mock.patch("factcheck.applies", return_value=False), \
                mock.patch.object(R, "_trace"), mock.patch.object(R, "write_captions", side_effect=Encoding), \
                mock.patch("propgen.MAKING", {}), contextlib.redirect_stdout(io.StringIO()), \
                mock.patch("sys.argv", ["run_episode.py", str(self.file), "--no-tts", *more]), \
                self.assertRaises((Encoding, KeyboardInterrupt, SystemExit)) as got:
            R.main()
        return type(got.exception)

    def frames(self):
        """Per shot what its frames say."""
        tm = json.loads((BUILD / "timing.json").read_text())
        self.assertEqual(len(list((BUILD / "frames").glob("*.png"))), tm["total_frames"])
        return [{(BUILD / "frames" / f"f_{i:04d}.png").read_text() for i in range(t["f0"], t["f0"] + t["n"])} for t in tm["shots"]]

    FIRST = [{"medium run 1"}, {"wide run 1"}, {"waist run 1"}]

    def test_only_the_flagged_shot_is_drawn_again(self):
        self.assertIs(self.run_it(), Encoding)
        self.assertEqual(self.frames(), self.FIRST)
        self.assertIs(self.run_it("--redo-shots", "1:medium"), Encoding)
        self.assertEqual(self.frames(), [self.FIRST[0], {"medium run 2"}, self.FIRST[2]])
        self.assertEqual(set(self.drawn), {1})
        self.assertFalse((BUILD / "redo_keep").exists())
        # only text changed: the same frames, the check's camera kept
        self.ep["captions"] = {"group": 1}
        self.assertIs(self.run_it(), Encoding)
        self.assertEqual(self.runs, 2)
        self.assertEqual(json.loads((BUILD / "resolved.json").read_text())["shots"][1]["camera"], "medium")
        # the picture changed: drawn from scratch, with the episode's own cameras
        self.ep["shots"][0]["camera"] = "low"
        self.assertIs(self.run_it(), Encoding)
        self.assertEqual(self.frames(), [{"low run 3"}, {"wide run 3"}, {"waist run 3"}])
        self.assertFalse((BUILD / "redo.json").exists())

    def test_render_in_full_starts_from_the_episodes_cameras(self):
        self.run_it()
        self.run_it("--redo-shots", "1:medium")
        self.run_it("--full-render")
        self.assertEqual(self.frames(), [{"medium run 3"}, {"wide run 3"}, {"waist run 3"}])

    def test_a_stopped_redo_gives_the_frames_back(self):
        self.run_it()
        self.stop_after = 3
        self.assertIs(self.run_it("--redo-shots", "1:medium"), KeyboardInterrupt)
        (BUILD / "scene0").mkdir(exist_ok=True)
        (BUILD / "scene0" / "done.key").write_text("old")
        self.stop_after = None
        self.assertIs(self.run_it(), Encoding)                 # the job is offered again: nothing to draw ...
        self.assertEqual((self.runs, self.frames()), (2, self.FIRST))
        self.assertFalse((BUILD / "scene0" / "done.key").exists())
        self.assertIs(self.run_it("--redo-shots", "1:medium"), Encoding)            # ... and the redo starts over
        self.assertEqual(self.frames(), [self.FIRST[0], {"medium run 3"}, self.FIRST[2]])

    def test_a_failed_redo_gives_the_frames_back(self):
        self.run_it()
        before = {n: (BUILD / n).read_bytes() for n in R.REDO_FILES}
        with mock.patch.object(self, "blender", return_value=mock.Mock(returncode=1)):
            self.assertIs(self.run_it("--redo-shots", "1:medium"), SystemExit)
        R.redo_undo(BUILD)                                     # what the render that started it does
        self.assertEqual(self.frames(), self.FIRST)
        self.assertEqual({n: (BUILD / n).read_bytes() for n in R.REDO_FILES}, before)
        R.redo_undo(BUILD)                                     # nothing left to undo
        self.assertEqual(self.frames(), self.FIRST)

    def test_an_episode_edited_meanwhile_is_drawn_whole(self):
        self.run_it()
        self.ep["shots"][2]["camera"] = "low"
        self.run_it("--redo-shots", "1:medium")
        self.assertEqual(self.frames(), [{"medium run 2"}, {"medium run 2"}, {"low run 2"}])

    def test_a_library_change_meanwhile_keeps_the_frames_for_this_video_only(self):
        self.run_it()
        (BUILD / "picture.key").write_text("what it was with yesterday's props")
        self.run_it("--redo-shots", "1:medium")
        self.assertEqual(self.frames(), [self.FIRST[0], {"medium run 2"}, self.FIRST[2]])
        self.run_it()                                          # two kinds of frames: never taken for this picture
        self.assertEqual(self.frames(), [{"medium run 3"}, {"wide run 3"}, {"waist run 3"}])

    def test_a_stopped_render_in_her_room_starts_again_when_her_shelf_changed(self):
        """Carrying on after another video added a souvenir would show her shelf two ways in one video. A finished
        render is reused all the same (a caption fix)."""
        room = {"home": True, "props": [{"kind": "bed"}, {"kind": "souv_cup", "souvenir": True}]}
        with mock.patch.object(R, "embed_set", lambda e: e.update(set_recipe=json.loads(json.dumps(room)))):
            self.stop_after = 5
            self.run_it()
            self.stop_after = None
            room["props"].append({"kind": "souv_crown", "souvenir": True})
            self.run_it()
            self.assertEqual(self.frames(), [{"medium run 2"}, {"wide run 2"}, {"waist run 2"}])
            room["props"].append({"kind": "souv_hat", "souvenir": True})
            self.ep["captions"] = {"group": 1}
            self.run_it()
            self.assertEqual(self.runs, 2)

    def test_a_stopped_render_still_carries_on(self):
        self.stop_after = 5
        self.assertIs(self.run_it(), KeyboardInterrupt)
        self.stop_after = None
        self.run_it()
        self.assertEqual(self.frames()[0], {"medium run 1", "medium run 2"})


class RedoElsewhere(Redo):
    """All its shots in one place that isn't the video's own: rendered "place by place" (scene0/)."""
    place = "park"


if __name__ == "__main__":
    unittest.main()
