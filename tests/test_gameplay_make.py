"""Gameplay: one job from the recording to the finished video with the character in it (gameplay.make). AI, voice and Blender are made up."""
import contextlib
import io
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

for _d in ("pipeline", "web", "tests"):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / _d))
import commentary as C  # noqa: E402
import gamemedia  # noqa: E402
import gameplay as G  # noqa: E402
import gameplay_host as H  # noqa: E402
import llm  # noqa: E402
import run_episode as R  # noqa: E402

KEY, HINT, LINE, SEEN = "gameplay_x_1", "HINTHINT my dog helped", "LINELINE that cave again", "SEENSEEN a cave"
PARTS = [{"start": 1, "end": 2, "crop": 0.5, "whole": False}, {"start": 3, "end": 4, "crop": 0.5, "whole": False}]


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.clip = gamemedia.clip(Path(tmp.name) / "clip.mp4", 6, (3, 5))
        two = gamemedia.clip(Path(tmp.name) / "slow.mp4", 2, (0, 1))            # as long as PARTS
        cls.two = Path(tmp.name) / "two.mp4"                                    # its length at the start of the file, like a real cut
        subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(two), "-c", "copy", "-movflags", "+faststart", str(cls.two)], check=True)

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.folder, self.work, self.out = self.root / "recordings/r1", self.root / "build" / KEY, self.root / "output" / f"{KEY}.mp4"
        self.folder.mkdir(parents=True)
        shutil.copy(self.clip, self.folder / "source.mp4")
        self.record()
        G.S.write_json(self.folder / "found.json", {"tracks": [0], "game": "", "moments": [{"at": 3, "score": 2}, {"at": 1, "score": 1}]})
        self.how = "ai"
        self.fake = {}
        for target, name, do in (
                (G, "parts_of", lambda *a: ([dict(p) for p in PARTS], "ai", True)), (G, "look", None), (G, "cut", self.cut),
                (G.S, "load_settings", lambda: {"ollama": {}}),
                (G.S, "character_ids", lambda: ["mimi"]), (R, "encode_with_progress", self.encode),
                (G.S, "load_character", lambda cid: {"id": cid, "name": "Mimi"}),
                (C, "watch", lambda *a: [{"at": 1, "seen": {"screen": SEEN}}]),
                (C, "write", lambda *a: ([{"at": 0.5, "from": 0.2, "line": LINE, "feeling": "happy"}], self.how)),
                (H, "speak", lambda comments, *a: ([{**c, "wav": "x.wav", "seconds": 0.6, "words": []} for c in comments], "")),
                (H, "stage", lambda *a: {"shots": []}), (H, "perform", lambda ep, work, lo, hi: work / "frames"),
                (H, "lay_over", self.lay_over)):
            p = mock.patch.object(target, name, side_effect=do)
            self.fake[name] = p.start()
            self.addCleanup(p.stop)

    def record(self, **kw):
        G.S.write_json(self.folder / "recording.json", {"id": "r1", "file": "source.mp4", "silent": False, "videos": [], "seconds": 6, "w": 640,
                                                        "h": 360, "tracks": [{"index": 0, "title": ""}], "hint": {"key": KEY, "text": HINT}, **kw})

    def cut(self, path, parts, out, *a, **kw):
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(self.two, out)

    def encode(self, cmd, *a):
        Path(cmd[-1]).write_bytes(b"plain")

    def again(self):
        """Forgets what was called, not what is in the folders."""
        for m in self.fake.values():
            m.reset_mock()

    def fresh(self):
        shutil.rmtree(self.work, ignore_errors=True)
        self.out.unlink(missing_ok=True)

    def outputs(self):
        return [p.name for p in self.root.glob("output/*")]

    def lay_over(self, cut, frames, spoken, out, *a, **kw):
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(b"with her")

    def make(self, *more):
        """The command of the web app -> what it printed."""
        said, root = io.StringIO(), self.root
        real = G.make
        with contextlib.redirect_stdout(said), mock.patch.object(G, "make", lambda *a, **kw: real(*a, **kw, root=root)):
            G.main(["make", "r1", "--key", KEY, "--length=15-30", *(more or ("--character=mimi",))])
        return said.getvalue()

    def issues(self):
        return {i["kind"]: i["what"] for i in G.S.read_json(self.root / "output" / f"{KEY}_check.json", {})["issues"] if i["kind"] != "names"}

    def calls(self):
        return {k for k, m in self.fake.items() if m.called and k in ("parts_of", "cut", "watch", "write", "speak", "perform", "lay_over")}


class Job(Base):
    def test_with_her(self):
        said = self.make("--character=mimi", "--mode=teasing", "--side=left", "--size=small")
        self.assertEqual((self.out.read_bytes(), self.issues()), (b"with her", {}))
        self.assertEqual((self.fake["cut"].call_args.args[2], self.fake["cut"].call_args.kwargs["crf"]), (self.work / "game.mp4", 14))
        self.assertEqual(self.fake["write"].call_args.args[1:6], (2.0, "teasing", {"id": "mimi", "name": "Mimi"}, "", HINT))
        (comment,), who, _ = self.fake["speak"].call_args.args
        self.assertIn(comment["gesture"], C.FEELINGS["happy"])
        self.assertEqual((comment["from"], who, self.fake["stage"].call_args.args[3]), (0.2, "mimi", "left"))
        got = self.fake["lay_over"].call_args.kwargs
        self.assertEqual((got["side"], got["size"], got["work"]), ("left", "small", self.work))
        steps = re.findall(r"PROGRESS ([\d.]+) (\w+)", said)
        self.assertEqual([float(x) for x, _ in steps], sorted(float(x) for x, _ in steps))
        self.assertEqual([s for _, s in steps][-5:], ["Cutting", "Writing", "Writing", "Voice", "Video"])
        for secret in (HINT, LINE, SEEN):
            self.assertNotIn(secret[:8], said)
        rec = G.S.read_json(self.folder / "recording.json", {})
        self.assertEqual((rec["videos"], rec["hint"]["text"]), ([KEY], HINT))
        self.assertEqual(G.S.read_json(self.work / "timing.json", {}), {"total_frames": 60, "fps": 30})

    def test_the_player_goes_to_her_free_side(self):
        for more, place in ((("--character=mimi", "--side=right"), 0.42), (("--character=mimi", "--side=left"), 0.58), (("--character=none",), 0.5)):
            self.fresh()
            self.make(*more)
            self.assertEqual(self.fake["parts_of"].call_args.args[8], place)

    def test_no_one_and_an_old_command(self):
        for more in (("--sound=quiet",), ("--sound=quiet", "--character=none")):
            self.out.unlink(missing_ok=True)
            self.make(*more)
            self.assertEqual(self.calls(), {"parts_of", "cut"})
            args, kw = self.fake["cut"].call_args
            self.assertEqual((args[2], kw), (self.out, {"sound": "quiet", "tracks": [0], "work": self.work}))
            self.assertEqual(self.issues(), {})

    def test_whatever_fails_there_is_a_video(self):
        for step in ("watch", "write", "speak", "stage", "perform", "lay_over"):
            for error in (RuntimeError("broken"), SystemExit("gone"), KeyError(LINE)):
                self.fresh()
                was, self.fake[step].side_effect = self.fake[step].side_effect, error
                said = self.make()
                self.fake[step].side_effect = was
                self.assertEqual(self.out.read_bytes(), b"plain", step)
                self.assertRegex(self.issues()["missing"], r"^Mimi is missing in this video: .+\.$")
                self.assertNotIn(LINE, said + str(self.issues()))
                self.assertIn(f"VIDEO={KEY}", said)
                self.assertTrue((self.work / "game.mp4").exists())

    def test_no_line_that_fits(self):
        with mock.patch.object(H, "fit", return_value=[]):
            self.make()
        self.assertEqual((self.out.read_bytes(), self.issues()), (b"plain", {"missing": "Mimi is missing in this video: the video is too short for the comments."}))

    def test_what_the_check_says(self):
        self.record(silent=True)
        self.how = "reactions"
        self.fake["speak"].side_effect = lambda comments, *a: ([{**c, "wav": "x", "seconds": 0.6, "words": []} for c in comments], "The Windows voice speaks.")
        self.make()
        got = self.issues()
        self.assertEqual((set(got), got["voice"]), ({"comments", "voice", "silent"}, "The Windows voice speaks."))
        self.assertRegex(got["comments"], "only general reactions, because the AI")
        self.assertRegex(got["silent"], "has no sound")
        self.assertEqual(self.fake["cut"].call_args.kwargs["sound"], "off")

    def test_stopped_and_gone_on(self):
        for step, again in (("cut", {"cut", "watch", "write", "speak", "perform", "lay_over"}), ("write", {"watch", "write", "speak", "perform", "lay_over"}),
                            ("speak", {"speak", "perform", "lay_over"}), ("perform", {"speak", "perform", "lay_over"}),
                            ("lay_over", {"speak", "perform", "lay_over"})):
            self.fresh()
            was, self.fake[step].side_effect = self.fake[step].side_effect, KeyboardInterrupt
            with self.assertRaises(KeyboardInterrupt):
                self.make()
            self.fake[step].side_effect = was
            self.assertFalse(self.out.exists())
            self.again()
            self.make()
            self.assertEqual((self.calls(), self.out.read_bytes()), (again, b"with her"), step)
        self.assertEqual(G.S.read_json(self.folder / "recording.json", {})["videos"], [KEY])
        self.assertEqual(len(G.S.read_json(self.root / "output/labels.json", {})), 1)

    def test_a_finished_video_is_not_made_twice(self):
        self.how = "reactions"
        for more in ("--character=mimi", "--character=none"):
            self.make(more)
            before = self.issues()
            self.again()
            self.make(more)
            self.assertEqual((self.calls(), self.issues()), (set(), before))
        self.fresh()
        self.make()
        self.out.unlink()                                                   # finished, but it isn't there any more
        self.again()
        self.make()
        self.assertEqual((self.calls(), self.out.read_bytes()), ({"speak", "perform", "lay_over"}, b"with her"))

    def test_without_her_is_tried_again(self):
        self.how = "reactions"
        was, self.fake["perform"].side_effect = self.fake["perform"].side_effect, RuntimeError("no Blender")
        self.make()
        self.assertEqual((self.out.read_bytes(), set(self.issues())), (b"plain", {"missing"}))      # (not what she would have said)

        def perform(*a):
            self.assertEqual(self.out.read_bytes(), b"plain")
            return was(*a)
        self.fake["perform"].side_effect = perform
        self.again()
        self.make()
        self.assertEqual((self.calls(), self.out.read_bytes(), set(self.issues())), ({"speak", "perform", "lay_over"}, b"with her", {"comments"}))
        self.assertEqual(G.S.read_json(self.folder / "recording.json", {})["videos"], [KEY])

    def test_the_video_without_her(self):
        self.record(silent=True)
        self.fake["perform"].side_effect = RuntimeError("no Blender")
        self.make()
        cmd = self.fake["encode_with_progress"].call_args.args[0]
        self.assertEqual((cmd[cmd.index("-crf") + 1], cmd[cmd.index("-c:a") + 1]), ("20", "copy"))
        self.assertEqual(self.issues()["silent"], "The recording has no sound, so the video has none.")
        self.assertEqual(set(self.issues()), {"missing", "silent"})
        self.fresh()
        self.fake["encode_with_progress"].side_effect = subprocess.CalledProcessError(1, "ffmpeg")
        self.make()
        self.assertEqual(self.out.read_bytes(), self.two.read_bytes())      # then as it was cut

        def full(a, b):
            Path(b).write_bytes(b"half")
            raise OSError("full")
        self.fresh()
        before = self.outputs()
        with mock.patch("shutil.move", full), self.assertRaisesRegex(OSError, "full"):
            self.make()
        self.assertEqual(self.outputs(), before)
        self.fake["encode_with_progress"].side_effect = KeyboardInterrupt
        with self.assertRaises(KeyboardInterrupt):
            self.make()
        self.assertEqual(self.outputs(), before)

    def test_a_damaged_cut_is_cut_again(self):
        whole = self.two.read_bytes()
        start = whole[:len(whole) * 6 // 10]                                # (only its first part was written)
        for bad in (b"broken", self.clip.read_bytes(), start, start + bytes(len(whole) - len(start))):   # not a video, or of another length
            self.fresh()
            was, self.fake["perform"].side_effect = self.fake["perform"].side_effect, KeyboardInterrupt
            with self.assertRaises(KeyboardInterrupt):
                self.make()
            self.fake["perform"].side_effect = was
            (self.work / "game.mp4").write_bytes(bad)
            self.again()
            self.make()
            self.assertEqual(self.calls(), {"cut", "speak", "perform", "lay_over"})
            self.assertEqual((self.work / "game.mp4").read_bytes(), self.two.read_bytes())

    def test_what_was_chosen_without_the_ai_is_asked_again(self):
        plan = self.fake["parts_of"].side_effect
        for who, step in (("none", "cut"), ("mimi", "cut")):
            self.fresh()
            self.fake["parts_of"].side_effect = lambda *a: ([dict(p) for p in PARTS], "measured", True)
            was, self.fake[step].side_effect = self.fake[step].side_effect, KeyboardInterrupt
            with self.assertRaises(KeyboardInterrupt):
                self.make(f"--character={who}")
            self.fake[step].side_effect, self.fake["parts_of"].side_effect = was, plan
            self.make(f"--character={who}")
            self.assertEqual(self.issues(), {}, who)
        for begun, how in ((False, "ai"), (True, "reactions")):              # her comments too, until Blender has begun with them
            self.fresh()
            self.how = "reactions"
            was, self.fake["perform"].side_effect = self.fake["perform"].side_effect, KeyboardInterrupt
            with self.assertRaises(KeyboardInterrupt):
                self.make()
            self.fake["perform"].side_effect, self.how = was, "ai"
            if begun:
                (self.work / "frames").mkdir()
            self.again()
            self.make()
            self.assertEqual(("write" in self.calls(), G.S.read_json(self.work / "comments.json", {})["how"]), (not begun, how))

    def test_no_room_on_the_disk(self):
        with mock.patch.object(G.shutil, "disk_usage", return_value=mock.Mock(free=G.ROOM + 39 * 10 ** 6)):      # 2 s need 40 MB
            self.make()
        self.assertEqual((self.issues(), "perform" in self.calls()), ({"missing": "Mimi is missing in this video: there isn't enough room on the disk."}, False))
        (self.work / "frames").mkdir()
        for k in range(30):                                                 # those already made don't need it again
            (self.work / "frames" / f"f_{k:04d}.png").touch()
        with mock.patch.object(G.shutil, "disk_usage", return_value=mock.Mock(free=G.ROOM + 39 * 10 ** 6)):
            self.make()
        self.assertEqual(self.out.read_bytes(), b"with her")

    def test_a_deleted_character(self):
        self.fake["character_ids"].side_effect = lambda: ["amber"]
        self.make()
        self.assertEqual((self.out.read_bytes(), self.issues()), (b"plain", {"missing": "mimi is missing in this video: this character was deleted."}))
        self.assertFalse(self.calls() & {"watch", "speak", "perform"})

    def test_stopped_just_after_the_video(self):
        real = G.S.write_json
        for name, again in (("made.json", {"speak", "perform", "lay_over"}), ("recording.json", set()), ("labels.json", set())):
            self.fresh()
            (self.root / "output/labels.json").unlink(missing_ok=True)
            self.record()

            def write(path, data, *a):
                if Path(path).name == name and self.out.exists():
                    raise KeyboardInterrupt
                real(path, data, *a)
            with mock.patch.object(G.S, "write_json", write), self.assertRaises(KeyboardInterrupt):
                self.make()
            self.again()
            self.make()
            self.assertEqual((self.calls(), self.out.read_bytes(), self.issues()), (again, b"with her", {}), name)
            self.assertEqual(G.S.read_json(self.folder / "recording.json", {})["videos"], [KEY])
            self.assertEqual(list(G.S.read_json(self.root / "output/labels.json", {})), [KEY])

    def test_other_choices_are_not_mixed(self):
        self.make()
        for more in (["--mode=teasing"], ["--sound=off"], ["--game=Other"]):
            self.again()
            self.make("--character=mimi", *more)
            self.assertEqual(self.calls(), {"parts_of", "cut", "watch", "write", "speak", "perform", "lay_over"}, more)
        self.again()
        G.S.write_json(self.root / "recordings/boxes.json", {"Other": []})             # a place marked since then: cut again
        self.make("--character=mimi", "--game=Other")
        self.assertIn("cut", self.calls())

    def test_another_videos_hint_is_not_used(self):
        for hint in ({"key": "gameplay_y", "text": HINT}, "", None, HINT):
            self.fresh()
            self.record(hint=hint)
            self.make()
            self.assertEqual(self.fake["write"].call_args.args[5], "")


class Real(Base):
    """With ffmpeg's real cut: the plain video comes out whole, and the same with or without a try to add her."""
    def cut(self, *a, **kw):
        return REAL_CUT(*a, **kw)

    def encode(self, *a):
        return REAL_ENCODE(*a)

    def test_the_plain_cut_plays(self):
        self.fake["perform"].side_effect = SystemExit("no Blender")
        self.make()
        info = G.probe(self.out)
        self.assertEqual((info["w"], info["h"], len(info["tracks"])), (1080, 1920, 1))
        self.assertAlmostEqual(info["seconds"], 2, delta=0.1)
        self.assertTrue((self.root / "output" / f"{KEY}_cover.jpg").exists())
        self.assertEqual([p.name for p in self.work.glob("*.mp4")], ["game.mp4"])

    def test_she_is_in_the_video_and_on_its_cover(self):
        """The real cut, fit and lay_over; her frames are a red picture, her voice a tone."""
        def speak(comments, character, work):
            gamemedia.ff("-f", "lavfi", "-i", "sine=f=300:d=0.6:r=48000", work / "line.wav")
            return [{**c, "wav": str(work / "line.wav"), "seconds": 0.6, "words": []} for c in comments], ""

        def perform(episode, work, lo, hi):
            (work / "frames").mkdir()
            gamemedia.ff("-f", "lavfi", "-i", "color=red:s=1000x1200:r=30:d=2,format=rgba", work / "frames" / "f_%04d.png")
            G.S.write_json(work / "her" / "timing.json", {"shots": [{}]})
            return work / "frames"
        self.fake["speak"].side_effect, self.fake["perform"].side_effect = speak, perform
        self.fake["lay_over"].side_effect = REAL_LAY
        self.fake["load_settings"].side_effect = lambda: G.S.DEFAULTS
        self.make()
        self.assertEqual(self.issues(), {})
        self.assertAlmostEqual(G.probe(self.out)["seconds"], 2, delta=0.1)
        raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(self.root / "output" / f"{KEY}_cover.jpg"), "-vf", "crop=20:20:800:1800,scale=1:1",
                              "-pix_fmt", "rgb24", "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
        self.assertTrue(raw[0] > 200 and raw[1] < 60 and raw[2] < 60, list(raw))


class CalmGame(unittest.TestCase):
    """Nothing exciting is seen in a farming game: the AI still picks a small story."""
    def choose(self, moments, answer):
        with mock.patch.object(llm, "chat_json", side_effect=answer) as ask, mock.patch("builtins.print"):
            parts, how = G.choose(moments, "15-30", 900, "", {"url": "http://127.0.0.1:11434", "model": "text"})
        return [p["start"] + 3 for p in parts], how, ask

    def moment(self, at, exciting=2, result="playing", **kw):
        return {"at": at, "score": at / 100, "seen": {"screen": "a field", "changed": "", "result": result, "exciting": exciting, "scoreboard": False, **kw}}

    def test_the_story_of_calm_moments(self):
        calm = [self.moment(50 + 60 * k, k % 3) for k in range(12)]
        menus = [self.moment(20, 2, "menu"), self.moment(800, 1, scoreboard=True), self.moment(850, 2, "unclear")]
        at, how, ask = self.choose(calm + menus, lambda *a, **kw: {"parts": [2, 5, 9]})
        self.assertEqual((at, how, ask.call_count), ([110, 290, 530], "ai", 1))
        self.assertEqual(ask.call_args.args[3].count("a field"), 12)
        at, how, _ = self.choose(calm + menus, llm.LocalOff("off"))
        self.assertEqual(how, "measured")
        self.assertFalse({20, 800, 850} & set(at))

    def test_an_achievement_is_not_the_only_one_told(self):
        got = {**self.moment(300, 0), "achievement": "First"}
        at, _, ask = self.choose([got, *(self.moment(50 + 100 * k) for k in range(8) if k != 2)], lambda *a, **kw: {"parts": [1, 5]})
        self.assertEqual(ask.call_args.args[3].count("a field"), 8)
        self.assertIn(300, at)


REAL_CUT, REAL_LAY, REAL_ENCODE = G.cut, H.lay_over, R.encode_with_progress

if __name__ == "__main__":
    unittest.main()
