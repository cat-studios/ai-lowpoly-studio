"""Gameplay: a recording is measured and its liveliest parts become one vertical video (pipeline/gameplay.py)."""
import base64
import errno
import json
import os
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
import gamemedia  # noqa: E402
import gameplay as G  # noqa: E402
import llm  # noqa: E402
from gamemedia import ff  # noqa: E402


def streams(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(path)], capture_output=True, text=True)
    return json.loads(r.stdout)["streams"]


def heard(path, chain):
    """What ffmpeg says about the file's sound (or picture) after these filters."""
    kind = "-vf" if chain.startswith("black") else "-af"
    return subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-i", str(path), kind, chain, "-f", "null", "-"],
                          capture_output=True, text=True).stderr


def lufs(path):
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", heard(path, "ebur128"))[-1])


def level(path, hz):
    return float(re.search(r"mean_volume: (-?[\d.]+)", heard(path, f"bandpass=f={hz}:width_type=h:w=40,volumedetect")).group(1))


def total(parts):
    return sum(p["end"] - p["start"] for p in parts)


def part(start, end, crop=0.5):
    return {"start": start, "end": end, "crop": crop, "whole": False}


class Media(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.dir = Path(tmp.name)
        cls.clip = gamemedia.clip(cls.dir / "clip.mp4", black=(45, 55))
        cls.mute = gamemedia.clip(cls.dir / "mute.mkv", sound=False)

    def cut(self, src, parts, name="out", **kw):
        out = self.dir / "output" / f"{name}.mp4"
        with mock.patch("builtins.print"):
            G.cut(src, parts, out, G.probe(src), work=self.dir / "work", **kw)
        return out


class Probe(Media):
    def test_length_size_and_tracks(self):
        p = G.probe(self.clip)
        self.assertAlmostEqual(p["seconds"], 60, delta=0.1)
        self.assertEqual((p["w"], p["h"], [t["index"] for t in p["tracks"]]), (640, 360, [0]))
        self.assertEqual(G.probe(self.mute)["tracks"], [])

    def test_a_turned_phone_video(self):
        turned = self.dir / "turned.mp4"
        ff("-display_rotation", 90, "-t", 3, "-i", self.clip, "-c", "copy", turned)
        p = G.probe(turned)
        self.assertEqual((p["w"], p["h"]), (360, 640))

    def test_not_a_video(self):
        text, tone = self.dir / "text.mp4", self.dir / "tone.m4a"
        text.write_text("no video at all " * 50)
        ff("-t", 2, "-i", self.clip, "-vn", "-c", "copy", tone)
        for path in (text, tone, self.dir / "gone.mp4"):
            with self.assertRaisesRegex(ValueError, "couldn't read this as a video"):
                G.probe(path)

    def test_a_file_that_does_not_say_its_length(self):
        with open(self.dir / "live.mkv", "wb") as f:       # through a pipe the length is never written into it
            subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(self.mute), "-c", "copy", "-live", "1", "-f", "matroska", "-"],
                           stdout=f, check=True)
        self.assertAlmostEqual(G.probe(self.dir / "live.mkv")["seconds"], 60, delta=0.2)

    def test_track_names(self):
        named = self.dir / "named.mkv"
        ff("-t", 2, "-i", self.clip, "-map", "0:v", "-map", "0:a", "-map", "0:a", "-c", "copy",
           "-metadata:s:a:1", "title=Mic", named)
        self.assertEqual(G.probe(named)["tracks"], [{"index": 0, "title": ""}, {"index": 1, "title": "Mic"}])


class Measure(Media):
    def test_the_burst_is_the_loudest_and_moves_most(self):
        ticks = []
        m = G.measure(self.clip, 60, tick=ticks.append)
        self.assertEqual([len(m[k]) for k in ("loud", "move", "light")], [60, 60, 60])
        for k in ("loud", "move"):
            self.assertIn(max(range(60), key=m[k].__getitem__), range(30, 34), k)
        self.assertTrue(all(x < 20 for x in m["light"][45:55]))
        self.assertGreater(min(m["light"][:44]), 60)
        self.assertEqual(ticks, sorted(ticks))
        self.assertTrue(ticks and 0 <= ticks[0] and ticks[-1] <= 1)
        moments = G.candidates(m)
        self.assertTrue(28 <= moments[0]["at"] <= 35, moments[0])
        self.assertTrue(all(m["light"][x["at"]] >= 20 for x in moments))

    def test_without_sound(self):
        self.assertEqual(G.measure(self.mute, 60)["loud"], [-90.0] * 60)

    def test_sound_that_ends_early_and_a_late_start(self):
        odd = self.dir / "odd.mkv"
        ff("-i", self.clip, "-t", 40, "-i", self.clip, "-map", "0:v", "-map", "1:a", "-c", "copy",
           "-output_ts_offset", 100, odd)
        m = G.measure(odd, 60)
        self.assertEqual(set(m["loud"][42:]), {-90.0})
        for k in ("loud", "move"):
            self.assertIn(max(range(60), key=m[k].__getitem__), range(30, 34), k)

    def test_stopped_in_the_middle_leaves_no_ffmpeg(self):
        started, real = [], subprocess.Popen

        def popen(*a, **kw):
            started.append(real(*a, **kw))
            return started[-1]
        with mock.patch.object(G.subprocess, "Popen", popen), self.assertRaises(KeyboardInterrupt):
            G.measure(self.clip, 60, tick=mock.Mock(side_effect=KeyboardInterrupt))
        self.assertTrue(started and all(p.poll() is not None for p in started))

    def test_unreadable_says_so(self):
        bad = self.dir / "bad.mp4"
        bad.write_bytes(b"x" * 5000)
        with mock.patch.object(G, "probe", return_value={"tracks": []}), self.assertRaisesRegex(RuntimeError, "couldn't read"):
            G.measure(bad, 60)


class Candidates(unittest.TestCase):
    def test_apart_and_not_too_many(self):
        n = 7200
        m = {"loud": [-30.0 + (i * 7919 % 101) / 9 for i in range(n)], "move": [(i * 104729 % 97) / 5 for i in range(n)],
             "light": [90.0] * n}
        for i in range(0, n, 100):                          # loud for a few seconds: one moment, not four
            m["loud"][i:i + 4] = [0.0] * 4
        got = G.candidates(m)
        self.assertEqual(len(got), 40)
        at = sorted(x["at"] for x in got)
        self.assertGreaterEqual(min(b - a for a, b in zip(at, at[1:])), 9)
        self.assertEqual([x["score"] for x in got], sorted((x["score"] for x in got), reverse=True))

    def test_nothing_to_see(self):
        self.assertEqual(G.candidates({"loud": [], "move": [], "light": []}), [])
        self.assertEqual(G.candidates({"loud": [-20.0] * 30, "move": [5.0] * 30, "light": [16.0] * 30}), [])


class Pick(unittest.TestCase):
    def check(self, parts, length, seconds):
        lo, hi = G.LENGTHS[length]
        self.assertTrue(lo <= total(parts) <= hi, (total(parts), length))
        self.assertTrue(parts[0]["start"] >= 0 and parts[-1]["end"] <= seconds)
        self.assertTrue(all(a["end"] < b["start"] for a, b in zip(parts, parts[1:])))

    def test_best_first_in_the_recordings_order(self):
        moments = [{"at": at, "score": 1.0} for at in (100, 0, 199, 60, 20, 40)]
        for length in G.LENGTHS:
            self.check(G.pick(moments, length, 200), length, 200)
        first = G.pick(moments, "15-30", 200)
        self.assertIn(97, [p["start"] for p in first])
        self.assertEqual(first[0], {"start": 0, "end": 5, "crop": 0.5, "whole": False})

    def test_close_ones_become_one_part(self):
        parts = G.pick([{"at": 50, "score": 2}, {"at": 58, "score": 1}], "15-30", 200)
        self.assertEqual([(p["start"], p["end"]) for p in parts], [(47, 63)])

    def test_a_short_recording_is_used_whole(self):
        self.assertEqual([(p["start"], p["end"]) for p in G.pick([{"at": 9, "score": 1}], "30-60", 25)], [(0, 25)])

    def test_too_few_moments_are_filled_up(self):
        self.check(G.pick([{"at": 300, "score": 1}], "60-90", 600.4), "60-90", 600.4)
        self.check(G.pick([{"at": 3, "score": 1}], "30-60", 31), "30-60", 31)

    def test_no_moments_are_spread_evenly(self):
        parts = G.pick([], "30-60", 600)
        self.check(parts, "30-60", 600)
        self.assertGreater(len(parts), 3)
        self.assertTrue(parts[0]["start"] < 150 and parts[-1]["start"] > 450)


class Cut(Media):
    def test_two_parts(self):
        out = self.cut(self.clip, [part(5, 6.5), part(29.5, 31.5)])
        v, a = streams(out)
        self.assertEqual((v["width"], v["height"], v["r_frame_rate"], v["pix_fmt"], v["codec_name"]),
                         (1080, 1920, "30/1", "yuv420p", "h264"))
        self.assertEqual((a["codec_name"], a["sample_rate"]), ("aac", "48000"))
        self.assertAlmostEqual(float(v["duration"]), 3.5, delta=0.1)
        self.assertAlmostEqual(float(v["duration"]), float(a["duration"]), delta=0.1)
        self.assertEqual([p.name for p in out.parent.iterdir() if p.stem == "out"], ["out.mp4"])
        on = lufs(out)
        self.assertAlmostEqual(on, -14, delta=1.5)
        self.assertLess(lufs(self.cut(self.clip, [part(30, 31.5)], sound="quiet")), on - 8)
        self.assertLess(level(self.cut(self.clip, [part(30, 30.5)], sound="off"), 440), -80)

    def test_without_sound_there_is_a_silent_track(self):
        v, a = streams(self.cut(self.mute, [part(30, 31)]))
        self.assertAlmostEqual(float(a["duration"]), float(v["duration"]), delta=0.1)

    def test_a_part_where_only_the_sound_goes_on(self):
        src = self.dir / "sound_longer.mkv"
        ff("-t", 6, "-i", self.clip, "-t", 20, "-i", self.clip, "-map", "0:v", "-map", "1:a", "-c", "copy", src)
        v, a = streams(self.cut(src, [part(1, 2), part(12, 14)], "sound_longer"))
        self.assertAlmostEqual(float(v["duration"]), 3, delta=0.05)
        self.assertAlmostEqual(float(a["duration"]), 3, delta=0.05)

    def test_a_still_end_is_held_and_late_sound_stays_late(self):
        src = self.dir / "still.mkv"
        ff("-t", 2, "-i", self.clip, "-itsoffset", 1, "-ss", 30, "-t", 2.9, "-i", self.clip, "-map", "0:v", "-map", "1:a", src)
        out = self.cut(src, [part(0, 3.9)], "still")
        self.assertNotIn("black_start", heard(out, "blackdetect=d=0.5"))
        quiet = re.search(r"silence_start: (-?[\d.]+).*?silence_end: ([\d.]+)", heard(out, "silencedetect=n=-50dB:d=0.5"), re.S)
        self.assertAlmostEqual(float(quiet.group(2)), 1, delta=0.1)

    def test_loud_enough_after_the_limiter(self):
        src = self.dir / "shots.mkv"
        ff("-t", 8, "-i", self.mute, "-f", "lavfi", "-t", 8, "-i",
           "aevalsrc='(0.05+0.95*lt(mod(t,0.5),0.01))*sin(2764*t)':s=48000", "-c:v", "copy", "-c:a", "pcm_s16le", src)
        self.assertAlmostEqual(lufs(self.cut(src, [part(0, 6)], "shots")), -14, delta=1.5)

    def test_a_failure_in_the_middle_leaves_nothing(self):
        def encode(cmd, cwd, *a):
            Path(cmd[-1]).write_bytes(b"half")
            (Path(cwd) / "encode.log").write_text("FFMPEG:\nNo space left on device\n", encoding="utf-8")
            raise subprocess.CalledProcessError(1, "ffmpeg")
        with mock.patch("run_episode.encode_with_progress", encode), self.assertRaisesRegex(RuntimeError, "No space left"):
            self.cut(self.mute, [part(0, 1)], "full")
        self.assertEqual(list((self.dir / "work").glob("*.mp4")), [])

    def test_output_on_another_drive(self):
        real = os.rename

        def rename(a, b):
            if Path(a).name == "cut.mp4":
                raise OSError(errno.EXDEV, "another drive")
            real(a, b)

        def full(a, b):
            Path(b).write_bytes(b"half")
            raise OSError(errno.ENOSPC, "full")
        with mock.patch("shutil.move", full), self.assertRaisesRegex(OSError, "full"):
            self.cut(self.mute, [part(0, 0.2)], "drive")
        self.assertEqual([p.name for p in (self.dir / "output").iterdir() if p.name.startswith("drive")], [])
        with mock.patch("os.rename", rename):
            self.cut(self.mute, [part(0, 0.2)], "drive")
        self.assertEqual([p.name for p in (self.dir / "output").iterdir() if p.name.startswith("drive")], ["drive.mp4"])

    def test_an_upright_and_a_turned_recording(self):
        for name, args in (("upright", ["-vf", "scale=360:640"]), ("tall", ["-vf", "scale=360:800"]),
                           ("square", ["-vf", "scale=360:360"])):
            src = self.dir / f"{name}.mp4"
            ff("-ss", 30, "-t", 2, "-i", self.clip, *args, "-preset", "ultrafast", src)
            v = streams(self.cut(src, [part(0, 0.4)], name))[0]
            self.assertEqual((v["width"], v["height"], v.get("sample_aspect_ratio", "1:1")), (1080, 1920, "1:1"), name)

    def test_both_tracks_are_heard(self):
        src = gamemedia.clip(self.dir / "two.mkv", 6, (1, 5), tracks=2)
        both, first = (self.cut(src, [part(1, 2)], f"t{len(t)}", tracks=t) for t in ((0, 1), (0,)))
        self.assertGreater(level(both, 440), -40)
        self.assertGreater(level(both, 880), level(first, 880) + 15)

    def test_a_difficult_recording(self):
        """HEVC, 10 bit, 1920x1010, 60 fps with frames missing, one keyframe, a late start, sound that ends early, an odd name."""
        src = self.dir / "Kätzchen's best run, 100% [1].mkv"
        ff("-ss", 40, "-t", 12, "-i", self.clip, "-ss", 40, "-t", 7, "-i", self.clip, "-map", "0:v", "-map", "1:a", "-vf",
           "fps=60,scale=1920:1010,select='not(mod(n,7))+lt(mod(n,90),30)',format=yuv420p10le", "-fps_mode", "vfr",
           "-c:v", "libx265", "-preset", "ultrafast", "-x265-params", "keyint=9999:min-keyint=9999:scenecut=0:log-level=error",
           "-output_ts_offset", 5, src)
        self.assertAlmostEqual(G.probe(src)["seconds"], 12, delta=0.3)
        out = self.cut(src, [part(4, 5.7), part(8, 8.8)], "difficult")           # black from 5 s on
        v, a = streams(out)
        self.assertEqual(v["pix_fmt"], "yuv420p")
        self.assertAlmostEqual(float(v["duration"]), 2.5, delta=0.05)
        self.assertAlmostEqual(float(a["duration"]), 2.5, delta=0.05)
        black = re.search(r"black_start:([\d.]+) black_end:([\d.]+)", heard(out, "blackdetect=d=0.5"))
        self.assertAlmostEqual(float(black.group(1)), 1, delta=0.15)

    def test_a_failure_says_why_and_leaves_nothing(self):
        bad = self.dir / "broken.mp4"
        bad.write_bytes(b"x" * 5000)
        out = self.dir / "output" / "broken.mp4"
        with mock.patch("builtins.print"), self.assertRaisesRegex(RuntimeError, "couldn't cut the recording: .*[Ii]nvalid"):
            G.cut(bad, [part(0, 2)], out, {"tracks": []}, work=self.dir / "work")
        self.assertFalse(out.exists())
        self.assertEqual(list((self.dir / "work").glob("*.mp4")), [])

    def test_nothing_in_output_before_it_is_finished(self):
        out, seen = self.dir / "output" / "late.mp4", []

        def encode(cmd, *a):
            seen.append((out.exists(), Path(cmd[-1]).parent))
            raise KeyboardInterrupt
        with mock.patch("run_episode.encode_with_progress", encode), self.assertRaises(KeyboardInterrupt):
            G.cut(self.mute, [part(0, 2)], out, G.probe(self.mute), work=self.dir / "work")
        self.assertEqual(seen, [(False, (self.dir / "work").resolve())])
        self.assertFalse(out.exists())


def spread(pic):
    """How different a picture's pixels are: grey = 0."""
    raw = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(pic), "-vf", "scale=16:16,format=gray", "-f", "rawvideo", "-"],
                         capture_output=True).stdout
    return max(raw) - min(raw)


class Finish(Media):
    """A gameplay video is an ordinary entry: cover, name, check, posting, Stats."""
    KEY = "gameplay_x_261226_120000"

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.out = self.root / "output"
        rec = self.root / "recordings" / "r1"
        rec.mkdir(parents=True)
        shutil.copy(self.clip, rec / "source.mp4")
        G.S.write_json(rec / "recording.json", {"id": "r1", "file": "source.mp4", "silent": False, "videos": [], **G.probe(self.clip)})
        G.S.write_json(rec / "found.json", {"tracks": [0], "moments": [{"at": 50, "score": 9}, {"at": 31, "score": 8}, {"at": 3, "score": 1}]})

    def make(self, key=KEY, **kw):
        with mock.patch.object(G, "choose", return_value=([part(2, 4), part(30, 32)], "ai")), \
                mock.patch.object(G, "look"), mock.patch("builtins.print") as said:
            out = G.make("r1", key, root=self.root, **kw)
        self.assertTrue(out.exists())
        return " ".join(str(c.args[0]) for c in said.call_args_list if c.args)

    def labels(self):
        return G.S.read_json(self.out / "labels.json", {})

    def test_an_ordinary_entry(self):
        import igpost
        import server as SV
        import stats
        import ttpost
        import videos_web as W
        import ytpost
        G.S.write_json(self.out / "labels.json", {"a": "Mine"})
        self.make(game="X®: 2")
        cover = self.out / f"{self.KEY}_cover.jpg"
        v = streams(cover)[0]
        self.assertEqual((v["width"], v["height"]), (1080, 1920))
        self.assertGreater(spread(cover), 60)                    # the burst: the best moment that is in the video
        self.assertEqual(self.labels(), {"a": "Mine", self.KEY: "X®: 2: best moments"})
        for obj, name, val in ((SV, "ROOT", self.root), (SV, "EPISODES", self.root / "episodes"), (SV, "OUTPUT", self.out),
                               (W, "LABELS_FILE", self.out / "labels.json"), (stats, "ROOT", self.root), (stats, "STORE", self.root / "stats.json")):
            p = mock.patch.object(obj, name, val)
            p.start()
            self.addCleanup(p.stop)
        h = mock.Mock()
        W.handle(h, "GET", ["videos"])
        (got,), _ = h.send_json.call_args
        self.assertEqual([(g["key"], g["title"], g["check"], g["episode"]) for g in got], [(self.KEY, "X®: 2: best moments", [], None)])
        self.assertTrue(got[0]["thumb"])
        W.handle(h, "GET", ["stats"])
        self.assertEqual(h.send_json.call_args[0][0]["videos"], [{"key": self.KEY, "title": "X®: 2: best moments"}])
        mp4 = self.out / f"{self.KEY}.mp4"
        info, size = igpost.probe(mp4), mp4.stat().st_size
        self.assertEqual(igpost.spec_problems(info, size) + ytpost.problems(info, size) + ttpost.problems(info, size), [])
        f = stats.facts(self.KEY)
        self.assertEqual((f["template"], f["seconds"]), ("gameplay", 4.0))
        W.delete_video(self.KEY)
        self.assertEqual([p.name for p in self.out.glob(self.KEY + "*")], [])
        self.assertEqual(self.labels(), {"a": "Mine"})

    def finish(self, key=KEY, title="X: best moments", parts=(), moments=(), issues=()):
        with mock.patch("builtins.print"):
            G.finish(key, title, parts or [part(0, 2), part(30, 32)], moments, issues, root=self.root)

    def test_names(self):
        self.make()
        self.assertRegex(self.labels()[self.KEY], r"^Gameplay, \d{1,2} [A-Z][a-z]+$")
        G.S.write_json(self.out / "labels.json", {"a": "X: best moments", self.KEY: "My own name"})
        self.finish()                                            # made again: your name stays
        self.finish("gameplay_x_2")
        self.finish("gameplay_x_3")
        self.assertEqual(self.labels(), {"a": "X: best moments", self.KEY: "My own name", "gameplay_x_2": "X: best moments (2)",
                                         "gameplay_x_3": "X: best moments (3)"})

    def test_no_name_is_lost_with_two_writers(self):
        code = ("import sys; from pathlib import Path; import gameplay as G; G.awake.run = lambda *a, **k: G.subprocess.CompletedProcess(a, 0)\n"
                "for i in range(25): G.finish(f'gameplay_{sys.argv[2]}_{i}', 'X', [], [], [], Path(sys.argv[1]))")
        env = {**os.environ, "PYTHONPATH": str(Path(G.__file__).parent)}
        two = [subprocess.Popen([sys.executable, "-c", code, str(self.root), str(n)], env=env) for n in (1, 2)]
        self.assertEqual([p.wait() for p in two], [0, 0])
        self.assertEqual(len(set(self.labels().values())), 50)

    def test_made_again_after_a_break_is_listed_once(self):
        self.make()
        self.make()
        self.assertEqual(G.S.read_json(self.root / "recordings/r1/recording.json", {})["videos"], [self.KEY])

    def test_nothing_that_fails_loses_the_video(self):
        self.out.mkdir()
        (self.out / "labels.json").write_text("{broken", encoding="utf-8")
        with mock.patch.object(G.awake, "run", side_effect=OSError("no ffmpeg")):
            said = self.make()
        self.assertIn("no ffmpeg", said)
        self.assertEqual((self.out / "labels.json").read_text(encoding="utf-8"), "{broken")
        self.assertEqual(G.S.read_json(self.root / "recordings/r1/recording.json", {})["videos"], [self.KEY])
        self.assertEqual(G.S.read_json(self.out / f"{self.KEY}_check.json", {}), {"issues": []})

    def test_issues_the_videos_page_can_show(self):
        self.finish(issues=[{"level": "warn", "kind": "names", "what": "Check for names"}])
        self.assertEqual(G.S.read_json(self.out / f"{self.KEY}_check.json", {})["issues"],
                         [{"level": "warn", "kind": "names", "what": "Check for names", "shots": []}])

    def test_where_the_best_moment_is(self):
        parts = [part(2, 4), {**part(10, 20), "whole": True}, part(30, 32)]
        at = [{"at": n} for n in (50, 12, 31, 3)]
        self.assertEqual(G._best_at(parts, at), 13.5)             # 50 isn't shown, 12 is blurred all over
        self.assertEqual(G._best_at(parts, at[3:]), 1.5)
        self.assertEqual(G._best_at(parts, []), 1)
        self.assertLess(G._best_at([part(0, 3.2)], [{"at": 3}]), 3.2)


def was(exciting=5, result="playing", **kw):
    return {"screen": "a cave", "changed": "it gets dark", "result": result, "exciting": exciting, "scoreboard": False, **kw}


def moment(at, score=1.0, exciting=None, **kw):
    return {"at": at, "score": score, **({} if exciting is None else {"seen": was(exciting)}), **kw}


class AI(unittest.TestCase):
    """This PC's AI looks at the moments and picks the parts. It's never really asked here."""
    CFG = {"url": "http://127.0.0.1:11434", "model": "text", "vision_model": "eyes"}

    def setUp(self):
        self.asked, self.looks, self.picks = [], [], {"parts": []}         # what was asked, the answers in turn
        for p in (mock.patch.object(llm, "chat_json", self.answer), mock.patch.object(G, "stills", return_value=["cGlj"] * 5),
                  mock.patch("builtins.print")):
            self.said = p.start()
            self.addCleanup(p.stop)

    def answer(self, url, model, system, user, temperature, images=None, max_tokens=None):
        self.assertTrue(llm._stays_here())
        self.assertEqual((url, model), (self.CFG["url"], "eyes" if images else "text"))
        self.asked.append((system, user, images))
        got = (self.looks.pop(0) if self.looks else was()) if images else self.picks
        if isinstance(got, Exception):
            raise got
        return got

    def log(self):
        return " ".join(str(c.args[0]) for c in self.said.call_args_list if c.args)

    def look(self, moments, game="Some Game", **kw):
        return G.look("x.mp4", moments, game, {"seconds": 600}, self.CFG, **kw)

    def choose(self, moments, length="15-30", seconds=600, game="Some Game"):
        parts, how = G.choose(moments, length, seconds, game, self.CFG)
        self.assertEqual([p["start"] for p in parts], sorted(p["start"] for p in parts))
        self.assertLessEqual(total(parts), G.LENGTHS[length][1])
        return [p["start"] + 3 for p in parts], how, parts

    # ---- one answer
    def test_odd_answers(self):
        self.assertEqual(G.seen({**was(8, "won"), "died": False, "game": "Guessed"}), was(8, "won"))
        for raw in ([was()], None, "won", {}, {"foo": 1}, {"screen": ["a"], "changed": None, "result": {}}):
            self.assertIsNone(G.seen(raw), raw)
        for given, kept in (("8", 8), ("8/10", 8), (7.5, 7.5), ("high", 0), (None, 0), (True, 0), ([9], 0), (99, 10), (-3, 0), (float("nan"), 0)):
            self.assertEqual(G.seen(was(given))["exciting"], kept, given)
        for given, kept in (("Won", "won"), ("victory", "unclear"), (["won"], "unclear"), (None, "unclear")):
            self.assertEqual(G.seen(was(result=given))["result"], kept, given)
        for given in ("true", 1, None, [True]):
            self.assertIs(G.seen(was(scoreboard=given))["scoreboard"], False)
        self.assertIs(G.seen(was(scoreboard=True))["scoreboard"], True)
        self.assertEqual(G.seen(was(screen="a\n\n b " + "x" * 500))["screen"][:4], "a b ")
        self.assertEqual(len(G.seen(was(screen="x" * 500))["screen"]), 160)

    # ---- looking
    def test_the_game_is_only_said_when_given(self):
        self.look([moment(5)])
        self.look([moment(5)], game="")
        (_, named, pics), (rules, unnamed, _) = self.asked
        self.assertIn("The game is Some Game.", named)
        self.assertEqual(len(pics), 5)
        self.assertIn("only what kind of game", unnamed)
        self.assertIn('"scoreboard"', rules)

    def test_only_what_is_not_seen_yet_is_asked(self):
        ticks, moments = [], [moment(5), moment(50, exciting=9), moment(90)]
        got = self.look(moments, tick=lambda *a: ticks.append(a))
        self.assertEqual((len(self.asked), ticks), (2, [(1, 2), (2, 2)]))
        self.assertEqual([m["seen"]["exciting"] for m in got], [5, 9, 5])

    def test_two_failures_in_a_row_are_enough(self):
        for bad in (llm.LocalOff("off"), TimeoutError("timed out"), OSError("HTTP Error 404: Not Found"), ValueError("no JSON cGlj"), {"foo": 1}):
            self.asked, self.looks = [], [was(), bad, was(), bad, bad, was()]
            got = self.look([moment(at) for at in range(0, 90, 10)])
            self.assertEqual((len(self.asked), ["seen" in m for m in got].count(True)), (5, 2), bad)
        self.assertNotIn("cGlj", self.log())

    def test_a_moment_without_a_picture_is_not_asked(self):
        with mock.patch.object(G, "stills", side_effect=[[], [], [], ["cGlj"]]):
            got = self.look([moment(at) for at in (0, 10, 20, 30)])
        self.assertEqual((len(self.asked), ["seen" in m for m in got]), (1, [False, False, False, True]))

    def test_watching_does_not_take_forever(self):
        with mock.patch.object(G.awake, "clock", side_effect=[0, 1, 2, G.WATCH_MOST + 3]):
            self.look([moment(at) for at in range(0, 90, 10)])
        self.assertEqual(len(self.asked), 2)

    # ---- choosing
    def test_the_models_parts_in_the_recordings_order(self):
        self.picks = {"parts": [3, 1, 3, 99, "x", None, True]}
        moments = [moment(300, 5, 4), moment(100, 4, 4), moment(200, 3, 9), moment(400, 2, 9)]
        at, how, _ = self.choose(moments)
        self.assertEqual((at, how), ([100, 300], "ai"))
        system, user, pics = self.asked[0]
        self.assertIsNone(pics)
        self.assertLess(user.index("1. "), user.index("4. "))
        self.assertIn("The game is Some Game.", user)
        self.assertIn("a small story", system)

    def test_filled_up_by_excitement_before_the_ending(self):
        self.picks = {"parts": [1, 4]}
        moments = [moment(at, 1, e) for at, e in ((100, 4), (200, 5), (250, 9), (300, 6), (400, 10))]
        self.assertEqual(self.choose(moments, "30-60")[:2], ([100, 200, 250, 300], "ai"))

    def test_too_many_are_cut_and_the_ending_is_kept(self):
        self.picks = {"parts": [1, 2, 3, 4, "5"]}
        at, how, _ = self.choose([moment(100, 1, 9), moment(200, 1, 4), moment(300, 1, 8), moment(400, 1, 5), moment(500, 1, 3)])
        self.assertEqual((at, how), ([100, 300, 500], "ai"))

    def test_dull_ones_are_left_out(self):
        self.picks = {"parts": [1, 2]}
        menu = {**moment(100, 9), "seen": was(9, "menu")}
        at, _, _ = self.choose([menu, moment(200, 8, 2), moment(300, 1, 3), moment(400, 1, 3)], "30-60", 420)
        self.assertTrue({300, 400} <= set(at))
        self.assertFalse([x for x in at if abs(x - 100) < 8 or abs(x - 200) < 8])
        self.asked = []
        at, how, _ = self.choose([menu, moment(200, 8, 2)])                # nothing but dull ones
        self.assertEqual((at, how, self.asked), ([100, 200], "measured", []))

    def test_an_achievement_stays(self):
        self.picks = {"parts": [1, 2, 3, 4]}
        won = {**moment(500, 0, achievement="First"), "seen": was(0, "menu", scoreboard=True)}
        at, _, parts = self.choose([moment(100, 1, 9), moment(200, 1, 9), moment(300, 1, 9), won])
        self.assertEqual((len(at), at[-1]), (3, 500))
        self.assertEqual([p["whole"] for p in parts], [False, False, True])
        self.picks = llm.LocalOff("off")
        self.assertIn(500, self.choose([moment(100, 9), moment(200, 9), moment(300, 9), won])[0])

    def test_a_list_of_names_is_left_out_or_hidden(self):
        board = {**moment(10, 9), "seen": was(9, scoreboard=True)}
        self.assertNotIn(10, self.choose([board, moment(100, 1, 5), moment(200, 1, 5)])[0])
        self.assertNotIn(10, self.choose([board])[0])
        parts = self.choose([board], "30-60", 25)[2]                       # shorter than the video: used whole
        self.assertEqual([(p["start"], p["end"], p["whole"]) for p in parts], [(0, 7, False), (7, 15, True), (15, 25, False)])

    def test_without_an_answer_the_measured_ones(self):
        moments = [moment(100, 1, 9), moment(200, 5, 3), moment(300, 4, 3)]
        for bad in (llm.LocalOff("off"), TimeoutError(), ValueError(), {"parts": []}, {"parts": 5}, {"parts": "123"}, {"best": [1]}):
            self.picks = bad
            at, how, _ = self.choose(moments)
            self.assertEqual((at, how), ([200, 300], "measured"), bad)
        self.asked = []
        self.assertEqual(self.choose([moment(100, 1), moment(200, 5)])[1], "measured")
        self.assertEqual(self.choose([])[1], "measured")
        self.assertEqual(self.asked, [])                                   # nothing was seen: nothing to choose from

    # ---- the whole job
    def job(self, game="", looks=(), picks=None, moments=None):
        """One run of make; (labels, issues, moments kept, the parts that were cut)."""
        if not hasattr(self, "root"):
            tmp = tempfile.TemporaryDirectory()
            self.addCleanup(tmp.cleanup)
            self.root = Path(tmp.name)
            G.S.write_json(self.root / "recordings/r1/recording.json", {"id": "r1", "file": "source.mp4", "silent": False, "videos": [],
                                                                        "seconds": 600, "tracks": []})
            G.S.write_json(self.root / "recordings/r1/found.json", {"tracks": [0], "game": game, "moments": moments or [
                {"at": at, "score": 9 - at / 100} for at in range(50, 590, 90)]})
        self.asked, self.looks, self.picks = [], list(looks), picks or {"parts": [1, 2, 3, 4]}
        with mock.patch.object(G, "cut") as cut, mock.patch.object(G, "finish") as finish, \
                mock.patch.object(G.S, "load_settings", return_value={"ollama": self.CFG}):
            G.make("r1", "k", game, root=self.root)
        return finish.call_args.args[1], finish.call_args.args[4], G.S.read_json(self.root / "recordings/r1/found.json", {})["moments"], \
            cut.call_args.args[1]

    def test_no_name_the_ai_says_gets_out(self):
        guess = was(8, game="Guessed", screen="Guessed, by PlayerName")
        title, issues, kept, _ = self.job(looks=[guess] * 6)
        self.assertRegex(title, r"^Gameplay, ")
        self.assertEqual(issues, [])
        self.assertNotIn("Guessed", self.log())
        self.assertNotIn("PlayerName", self.log())
        self.assertNotIn("cGlj", json.dumps(kept))

    def test_ai_off(self):
        said = [{"level": "info", "kind": "picked", "what": "The best parts were picked by sound and movement only."}]
        for n in (0, 4):                                                   # off from the first or the fifth moment on
            for bad in (llm.LocalOff("off"), TimeoutError("timed out"), OSError("HTTP Error 404: Not Found"), {"no": 1}):
                self.__dict__.pop("root", None)
                _, issues, kept, parts = self.job(looks=[was(8)] * n + [bad] * 9, picks=bad)
                self.assertEqual((issues, sum("seen" in m for m in kept), len(parts)), (said, n, 4), (n, bad))
        self.assertEqual(self.job(looks=[was(8)] * 2)[1], [])              # it's back: only the two that are missing
        self.assertEqual(sum(bool(pics) for _, _, pics in self.asked), 2)

    def test_watched_once_for_a_game(self):
        self.job("Some Game")
        self.assertEqual(sum(bool(pics) for _, _, pics in self.asked), 6)
        self.job("Some Game")
        self.assertEqual([pics for _, _, pics in self.asked], [None])
        self.job("Other")
        self.assertEqual(sum(bool(pics) for _, _, pics in self.asked), 6)

    def test_a_stopped_job_keeps_what_was_seen(self):
        with self.assertRaises(KeyboardInterrupt), mock.patch.object(G, "stills", side_effect=[["cGlj"], ["cGlj"], KeyboardInterrupt]):
            self.job()
        kept = G.S.read_json(self.root / "recordings/r1/found.json", {})["moments"]
        self.assertEqual(sum("seen" in m for m in kept), 2)


class Stills(Media):
    def test_five_in_order_and_inside_the_recording(self):
        before = sorted(p.name for p in self.dir.iterdir())
        for at, seconds in ((30, 60), (0, 60), (59, 60)):
            got = G.stills(self.clip, at, seconds)
            self.assertEqual(len(got), 5, at)
            for b in got:
                raw = base64.b64decode(b)
                self.assertEqual((raw[:2], raw[-2:]), (b"\xff\xd8", b"\xff\xd9"))
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=width,height", "-of", "csv=p=0", "-f", "image2pipe", "-"],
                           input=raw, capture_output=True)
        self.assertEqual(r.stdout.decode().strip(), "768,432")
        self.assertEqual(len(G.stills(self.clip, 1, 4)), 3)
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), before)


if __name__ == "__main__":
    unittest.main()
