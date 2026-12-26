"""Gameplay: a recording is measured and its liveliest parts become one vertical video (pipeline/gameplay.py)."""
import errno
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

for _d in ("pipeline", "tests"):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / _d))
import gamemedia  # noqa: E402
import gameplay as G  # noqa: E402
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


if __name__ == "__main__":
    unittest.main()
