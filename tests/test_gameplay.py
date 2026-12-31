"""Gameplay: a recording is measured and its liveliest parts become one vertical video (pipeline/gameplay.py)."""
import base64
import errno
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import urllib.error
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


def pixels(path, at, chain):
    """One picture of a video after these filters, raw."""
    return subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-ss", str(at), "-i", str(path), "-frames:v", "1", "-vf", chain, "-f", "rawvideo", "-"],
                          capture_output=True, check=True).stdout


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

    def cut(self, src, parts, name="out", boxes=(), **kw):
        out = self.dir / "output" / f"{name}.mp4"
        with mock.patch("builtins.print"):
            G.cut(src, parts, out, G.probe(src), boxes, work=self.dir / "work", **kw)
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

    def test_a_clock_in_the_pictures(self):
        ff("-t", 4, "-i", self.mute, "-c:v", "mpeg2video", self.dir / "clock.ts")       # timecode=00:00:00:00 on a picture
        self.assertGreater(min(G.measure(self.dir / "clock.ts", 4)["light"]), 60)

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


class ChangedSize(Media):
    """A recording whose picture has another size from 3 s to 6 s."""
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        with open(cls.dir / "sizes.ts", "wb") as f:
            for n, size in enumerate(("640x360", "480x480", "640x360")):
                ff("-f", "lavfi", "-i", f"testsrc2=s={size}:r=30,format=yuv420p", "-t", 3, "-c:v", "libx264", "-preset", "ultrafast",
                   "-g", 30, "-output_ts_offset", 3 * n, cls.dir / "one.ts")
                f.write((cls.dir / "one.ts").read_bytes())
        cls.src = cls.dir / "sizes.mkv"
        ff("-i", cls.dir / "sizes.ts", "-c", "copy", cls.src)

    def test_cut_comes_to_an_end(self):
        def encode(cmd, cwd, *a):
            subprocess.run(cmd, cwd=cwd, check=True, timeout=90)        # it went on for ever
        with mock.patch("run_episode.encode_with_progress", encode):
            out = self.cut(self.src, [part(2, 4), part(5, 6.5)], "sizes", boxes=[{"x": 0.7, "y": 0, "w": 0.3, "h": 0.3}], sound="off")
        v = streams(out)[0]
        self.assertEqual((v["width"], v["height"]), (1080, 1920))
        self.assertAlmostEqual(float(v["duration"]), 3.5, delta=0.05)

    def test_the_rest_reads_it_too(self):
        info = G.probe(self.src)
        self.assertGreater(min(G.measure(self.src, 9)["light"]), 60)
        self.assertEqual(len(G.stills(self.src, 4, 9)), 5)
        self.assertEqual(len(G._grey(self.src, 1, 8, 96, 54)), 28)      # 4 a second: _black counts them
        self.assertTrue(0 <= G.crop_x(self.src, 1, 8, info) <= 1)


class HeldPicture(Media):
    """Recorders write no new pictures while the screen stands still: the AI has to judge the one the video shows."""
    def film(self, name, a, b, colour="red"):
        src = self.dir / f"{name}.mkv"                          # a red "list" on one picture from a to b, green after it
        ff("-f", "lavfi", "-i", "color=gray:s=640x360:r=30", "-f", "lavfi", "-i", "sine=f=440:r=48000", "-t", 40, "-vf",
           f"drawbox=c={colour}:t=fill:enable='between(t,{a},{b})',drawbox=c=green:t=fill:enable='gt(t,{b})',select='lt(t,{a + 0.02})+gt(t,{b})'",
           "-fps_mode", "vfr", "-c:v", "libx264", "-preset", "ultrafast", "-g", 30, src)
        return src

    @staticmethod
    def red(raw):
        return [raw[k] > 200 and raw[k + 1] < 60 for k in range(0, len(raw), 3)]

    def one(self, src, t):
        r = subprocess.run(["ffmpeg", "-v", "error", "-i", "-", "-vf", "scale=1:1,format=rgb24", "-f", "rawvideo", "-"],
                           input=base64.b64decode(G._still(src, t)), capture_output=True, check=True)
        return self.red(r.stdout)[0]

    def in_video(self, out):
        r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(out), "-vf", "fps=4,scale=1:1,format=rgb24", "-f", "rawvideo", "-"],
                           capture_output=True, check=True)
        return self.red(r.stdout)

    def test_the_ai_sees_what_the_video_shows(self):
        for name, a, b in (("short", 9.4, 14.05), ("long", 9.4, 24.05)):
            src = self.film(name, a, b)
            self.assertEqual([t for t in range(6, 28) if self.one(src, t)], [t for t in range(6, 28) if a <= t <= b])
            shown = self.in_video(self.cut(src, [part(8, 11), part(12, 16)], name))
            for k, red in enumerate(shown):                     # a part that begins inside the hold begins with that picture
                t = 8 + k / 4 if k < 12 else 9 + k / 4
                if min(abs(t - a), abs(t - b)) > 0.3:
                    self.assertEqual(red, a <= t <= b, (name, t))

            def ask(url, model, system, user, temperature, images=None, max_tokens=None):
                r = subprocess.run(["ffmpeg", "-v", "error", "-i", "-", "-vf", "scale=1:1,format=rgb24", "-f", "rawvideo", "-"],
                                   input=base64.b64decode(images[0]), capture_output=True, check=True)
                return {"play": True, "names": self.red(r.stdout)[0]}
            with mock.patch.object(llm, "chat_json", ask), mock.patch("builtins.print"):
                parts, _, looked = G.parts_of(src, [{"at": 10, "score": 5}, {"at": 30, "score": 3}], "15-30", G.probe(src), "", AI.CFG, [])
            self.assertTrue(looked)
            self.assertFalse(any(p["whole"] for p in parts))
            self.assertFalse(any(self.in_video(self.cut(src, parts, name))), (name, parts))

    def test_black_that_is_held(self):
        self.assertEqual(G._black(self.film("dark", 9.4, 24.05, "black"), 12, 16), [[12, 16]])

    def test_a_key_picture_minutes_before(self):
        src = self.dir / "keys.mp4"
        ff("-f", "lavfi", "-i", "color=red:s=64x36:r=5,format=yuv420p", "-t", 130, "-c:v", "libx264", "-preset", "ultrafast", "-g", 9999, src)
        self.assertEqual(self.in_video(self.cut(src, [part(80, 81), part(120, 121)], "keys")), [True] * 8)
        self.assertTrue(self.one(src, 120))
        self.assertEqual(len(G._grey(src, 120, 122, 32, 18)), 8)

    def test_the_start_of_a_file_is_not_skipped(self):
        red = self.dir / "red.flv"                              # red for a second, the next key picture at 2 s
        ff("-f", "lavfi", "-i", "color=lime:s=320x180:r=30", "-t", 6, "-vf", "drawbox=c=red:t=fill:enable='lt(t,1)',format=yuv420p",
           "-c:v", "libx264", "-bf", 3, "-g", 60, red)
        self.assertEqual((self.one(red, 0), self.one(red, 1.5)), (True, False))
        self.assertEqual(sum(self.in_video(self.cut(red, [part(0, 3)], "red"))), 4)
        self.assertNotEqual(*G._grey(red, 0, 3, 32, 18)[::11])
        late = self.dir / "late.mkv"                            # the picture begins 1.5 s after the sound
        ff("-itsoffset", 1.5, "-f", "lavfi", "-t", 6, "-i", "testsrc2=s=320x180:r=30,format=yuv420p", "-f", "lavfi", "-t", 7.5, "-i",
           "sine=f=440:r=48000", "-map", 0, "-map", 1, "-c:v", "libx264", "-g", 30, "-c:a", "aac", late)
        for start in (0, 0.5):
            self.assertNotIn("silence_start", heard(self.cut(late, [part(start, 4)], "late"), "silencedetect=n=-40dB:d=0.2"), start)

    def test_the_sound_stays_in_step(self):
        src = self.dir / "beep.mkv"                             # keyframe only at 0, the tone starts at 7
        ff("-t", 12, "-i", self.mute, "-f", "lavfi", "-t", 12, "-i", "aevalsrc='sin(2764*t)*gte(t,7)':s=48000", "-g", 999, "-c:v", "libx264",
           "-preset", "ultrafast", "-c:a", "aac", src)
        out = self.cut(src, [part(6, 10)], "beep")
        self.assertAlmostEqual(float(re.search(r"silence_end: ([\d.]+)", heard(out, "silencedetect=n=-40dB:d=0.3")).group(1)), 1, delta=0.06)
        self.assertEqual([round(float(s["duration"]), 1) for s in streams(out)], [4, 4])


class Black(Media):
    def test_at_the_start_and_the_end(self):
        for (a, b), want in (((40, 48), [(45, 48)]), ((52, 60), [(52, 55)]), ((46, 54), [(46, 54)]), ((40, 45.3), []), ((43, 57), []), ((20, 28), [])):
            got = G._black(self.clip, a, b)
            self.assertEqual(len(got), len(want), (a, b, got))
            for span, right in zip(got, want):
                for x, y in zip(span, right):
                    self.assertAlmostEqual(x, y, delta=0.3)
        self.assertEqual(G._black(self.dir / "gone.mp4", 0, 8), [])
        held = self.dir / "held.mkv"                            # the picture stops at 3 s and stays: not black
        ff("-t", 3, "-i", self.clip, "-t", 12, "-i", self.clip, "-map", "0:v", "-map", "1:a", "-c", "copy", held)
        self.assertEqual(G._black(held, 0, 8), [])

    def test_left_out_without_ai(self):
        moments = [{"at": at, "score": s} for at, s in ((42, 9), (10, 8), (25, 7))]     # the first ends in black
        with mock.patch.object(llm, "chat_json", side_effect=llm.LocalOff("off")), mock.patch("builtins.print"):
            parts, how, looked = G.parts_of(self.clip, moments, "15-30", G.probe(self.clip), "", AI.CFG, [])
        self.assertEqual((how, looked), ("measured", False))
        self.assertTrue(15 <= total(parts) <= 30)
        self.assertTrue(any(p["start"] == 39 and 44.5 <= p["end"] <= 45 for p in parts), parts)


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
            G.cut(bad, [part(0, 2)], out, {"tracks": [], "w": 640, "h": 360}, (), work=self.dir / "work")
        self.assertFalse(out.exists())
        self.assertEqual(list((self.dir / "work").glob("*.mp4")), [])

    def test_nothing_in_output_before_it_is_finished(self):
        out, seen = self.dir / "output" / "late.mp4", []

        def encode(cmd, *a):
            seen.append((out.exists(), Path(cmd[-1]).parent))
            raise KeyboardInterrupt
        with mock.patch("run_episode.encode_with_progress", encode), self.assertRaises(KeyboardInterrupt):
            G.cut(self.mute, [part(0, 2)], out, G.probe(self.mute), (), work=self.dir / "work")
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
        self.assertEqual([(g["key"], g["title"], [i["kind"] for i in g["check"]], g["episode"]) for g in got],
                         [(self.KEY, "X®: 2: best moments", ["names"], None)])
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
        self.assertEqual([i["kind"] for i in G.S.read_json(self.out / f"{self.KEY}_check.json", {})["issues"]], ["names"])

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
        self.checked, self.play = [], lambda t: {"play": True, "names": False}      # the single stills: their seconds, the answers
        self.followed, self.where = [], lambda t: {"view": "unclear"}               # the same for those that look for the player
        for p in (mock.patch.object(llm, "chat_json", self.answer), mock.patch.object(G, "stills", return_value=["cGlj"] * 5),
                  mock.patch.object(G, "_still", lambda path, t, chain="": str(t)), mock.patch.object(G, "_grey", return_value=[]),
                  mock.patch("builtins.print")):
            self.said = p.start()
            self.addCleanup(p.stop)

    def answer(self, url, model, system, user, temperature, images=None, max_tokens=None):
        self.assertTrue(llm._stays_here())
        self.assertEqual((url, model), (self.CFG["url"], "eyes" if images else "text"))
        if system == G.PLAY:
            self.assertNotIn("Some Game", user)                            # asked blind
            self.checked.append(int(*images))
            got = self.play(self.checked[-1])
            if isinstance(got, Exception):
                raise got
            return got
        if system == G.PLAYER:
            self.followed.append(float(*images))
            got = self.where(self.followed[-1])
            if isinstance(got, Exception):
                raise got
            return got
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
        self.assertEqual(G.seen(was(screen="a \ud83d b"))["screen"], "a b")         # half an emoji: found.json couldn't be saved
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
        for bad in (llm.LocalOff("off"), urllib.error.URLError(TimeoutError("timed out")), OSError("HTTP Error 404: Not Found"),
                    ValueError("no JSON cGlj"), {"foo": 1}):
            self.asked, self.looks = [], [was(), bad, was(), bad, bad, was()]
            got = self.look([moment(at) for at in range(0, 90, 10)])
            self.assertEqual((len(self.asked), ["seen" in m for m in got].count(True)), (5, 2), bad)
        self.assertNotIn("cGlj", self.log())

    def test_a_time_out_is_only_busy(self):
        late = TimeoutError("timed out")
        self.looks, ticks = [was(1), late, late, late, was(2), late, was(3), late], []
        got = self.look([moment(at) for at in range(0, 50, 10)], tick=lambda *a: ticks.append(a))
        # 10, 20 and 30 are asked again at the end, once: 10 and 30 are late again
        self.assertEqual([m.get("seen", {}).get("exciting") for m in got], [1, None, 3, None, 2])
        self.assertEqual((len(self.asked), ticks[-1]), (8, (5, 5)))
        self.looks = [llm.LocalOff("off"), late, llm.LocalOff("off"), was()]            # and it isn't an answer either
        self.asked = []
        self.look([moment(at) for at in range(0, 50, 10)])
        self.assertEqual(len(self.asked), 3)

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
        at, how, _ = self.choose([menu, moment(200, 8, 2)])                # nothing but dull ones: the calm one, and no menu
        self.assertEqual((200 in at, 100 in at, how, len(self.asked)), (True, False, "ai", 1))
        self.asked = []
        at, how, _ = self.choose([menu])                                   # nothing but menus
        self.assertEqual((100 in at, how, self.asked), (True, "measured", []))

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
        self.assertEqual([(p["start"], p["end"], p["whole"]) for p in parts], [(0, 7, False), (15, 25, False)])
        for at, left in ((0, (6.2, 25)), (24, (0, 18.8))):                 # at the ends all that was looked at goes too
            parts = self.choose([{**board, "at": at}], "30-60", 25)[2]
            self.assertEqual([(p["start"], p["end"], p["whole"]) for p in parts], [(*left, False)])
        parts = self.choose([board], "30-60", 12)[2]                       # too little would be left: hidden
        self.assertEqual([(p["start"], p["end"], p["whole"]) for p in parts], [(0, 5.8, False), (5.8, 12, True)])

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

    # ---- the chosen parts, still by still
    def parts(self, moments, menu=(), names=(), length="15-30", seconds=600, limits=True):
        """parts_of, where these spans show a menu / a list of names."""
        def play(t):
            return {"play": not any(a <= t <= b for a, b in menu), "names": any(a <= t <= b for a, b in names)}
        self.checked, self.play = [], play if self.play.__name__ == "<lambda>" else self.play
        parts, _, self.looked = G.parts_of("x.mp4", moments, length, {"seconds": seconds, "w": 1920, "h": 1080}, "Some Game", self.CFG, [])
        self.assertEqual(parts, sorted(parts, key=lambda p: p["start"]))
        self.assertTrue(all(a["end"] <= b["start"] for a, b in zip(parts, parts[1:])))
        self.assertEqual(len(self.checked), len(set(self.checked)))        # never twice
        if limits:
            low, high = G.LENGTHS[length]
            self.assertTrue((low if seconds > low else seconds / 2) <= total(parts) <= high, parts)      # (a short one is used nearly whole)
        self.play = lambda t: {"play": True, "names": False}
        return [(p["start"], p["end"], p["whole"]) for p in parts]

    def test_play_stays_as_it_is(self):
        self.assertEqual(self.parts([moment(100, 5), moment(200, 4), moment(300, 3)]), [(97, 105, False), (197, 205, False)])
        self.assertTrue(self.looked)
        self.assertEqual(sorted(self.checked), [*range(97, 106), *range(197, 206)])
        self.assertEqual(set(self.checked[:4]), {97, 105, 197, 205})       # the ends first

    def test_a_menu_at_an_end_is_cut_off(self):
        moments = [moment(100, 5), moment(200, 4), moment(300, 3)]
        self.assertEqual(self.parts(moments, menu=[(103, 110)]), [(97, 102, False), (197, 205, False), (297, 305, False)])
        self.assertEqual(self.parts(moments, menu=[(190, 198)]), [(97, 105, False), (199, 205, False), (297, 305, False)])
        self.assertEqual(self.parts(moments, menu=[(101, 110)])[0], (97, 100, False))      # 3 s is enough
        self.assertEqual(self.parts(moments, menu=[(100, 110)])[0], (197, 205, False))

    def test_mostly_menu_is_replaced_by_the_next_best(self):
        moments = [moment(100, 5), moment(200, 4), moment(300, 3), moment(400, 2)]
        self.assertEqual(self.parts(moments, menu=[(100, 110), (290, 310)]), [(197, 205, False), (397, 405, False)])

    def test_one_odd_answer_in_the_middle_changes_nothing(self):
        self.assertEqual(self.parts([moment(100, 5), moment(200, 4)], menu=[(102, 102)])[0], (97, 105, False))
        long = [moment(at, 5) for at in range(100, 140, 8)]                # a long one is cut in two
        self.assertEqual(self.parts([*long, moment(300, 1)], menu=[(110, 118)], length="30-60"), [(97, 109, False), (119, 137, False)])

    def test_a_list_of_names_is_left_out_like_a_menu(self):
        moments = [moment(100, 5), moment(200, 4), moment(300, 3)]
        self.assertEqual(self.parts(moments, names=[(98, 104)]), [(197, 205, False), (297, 305, False)])
        # a banner before the names panel stays: up to the last still without names, no crumbs, and no blur at the end
        self.assertEqual(self.parts(moments, names=[(302, 306), (203, 203)]), [(97, 105, False), (197, 202, False), (297, 301, False)])
        self.assertTrue(self.looked)

    def test_unanswered_stills_beside_a_list_go_too(self):
        clean, names, nobody = (True, False), (True, True), (None, None)
        self.assertEqual(G._lists({10: clean, 11: nobody, 12: names, 13: nobody, 14: clean}), [[10, 14]])
        self.assertEqual(G._lists({12: names, 13: names, 40: clean}), [[11, 14], [11, 14]])         # not all the way to 40

    def test_no_crumbs(self):
        parts = G._hide_names([part(0, 20)], [[1, 5], [8, 10], [11, 19.5]])
        self.assertEqual([(p["start"], p["end"]) for p in parts if not p["whole"]], [(5, 8)])
        bad = [[20, 21], [5, 15]]                                           # longer pieces come back first
        self.assertEqual([(p["start"], p["end"]) for p in G.pick([], "15-30", 60, bad=bad, only=[part(30, 40)])], [(5, 10), (30, 40)])

    def test_no_blurred_ending_without_need(self):
        moments = [moment(100, 5), moment(200, 4), moment(300, 3)]
        parts, _ = G.choose(moments, "15-30", 600, "", self.CFG, lambda parts: ([], [[290, 310]], []))
        self.assertFalse(any(p["whole"] for p in parts))
        won = {**moment(300, 9), "achievement": "First"}                   # what has to stay is blurred, also at the end
        parts, _ = G.choose([won, *moments[:2]], "15-30", 600, "", self.CFG, lambda parts: ([], [[290, 310]], []))
        self.assertEqual([(p["start"], p["whole"]) for p in parts], [(97, False), (297, True)])

    def test_a_short_recording_loses_its_menus_too(self):
        self.assertEqual(self.parts([], menu=[(0, 5)], seconds=14), [(6, 14, False)])
        self.assertEqual(self.parts([], menu=[(0, 9)], seconds=14), [(0, 14, False)])

    def test_nothing_but_menus_is_still_a_video(self):
        for length in G.LENGTHS:
            for seconds in (25, 31, 100, 600.4):
                for names in ([(0, 999)], []):
                    got = self.parts([moment(at, 1) for at in range(5, int(seconds), 40)], menu=[(0, 999)], names=names, length=length, seconds=seconds)
                    self.assertTrue(all(whole is bool(names) for _, _, whole in got), (length, seconds, got))
                    self.assertTrue(got[0][0] >= 0 and got[-1][1] <= seconds, got)
                    self.assertTrue(self.looked or names)

    def test_out_of_time_shows_no_new_menu(self):
        """What came in instead of a menu and couldn't be looked at any more isn't shown."""
        now = [0]

        def clock():
            now[0] += 6
            return now[0]
        with mock.patch.object(G.awake, "clock", clock):
            got = self.parts([{**moment(500, 0), "achievement": "First"}, *(moment(at, 1) for at in range(5, 480, 20))], menu=[(0, 999)], names=[(0, 999)])
        self.assertLess(len(self.checked), 32)
        self.assertTrue(all(whole for _, _, whole in got), got)
        self.assertIn((497, 505, True), got)                               # an achievement stays also then

    def test_an_ai_that_stops_keeps_the_first_parts(self):
        self.play = lambda t: {"play": False, "names": False} if t < 110 else llm.LocalOff("off")
        self.play.__name__ = "stops"
        self.assertEqual(self.parts([moment(100, 5), moment(200, 4), moment(300, 3)]), [(97, 104, False), (197, 205, False)])
        self.assertFalse(self.looked)

    def test_unsure_is_as_before_with_the_warning(self):
        want = [(97, 105, False), (197, 205, False)]
        for bad in ({"play": "maybe", "names": None}, {}, {"play": [False], "names": 1}, llm.LocalOff("off"), TimeoutError("timed out"), {"play": True}):
            self.play = mock.Mock(return_value=bad, __name__="bad")
            self.checked = []
            parts, _, looked = G.parts_of("x.mp4", [moment(100, 5), moment(200, 4)], "15-30", {"seconds": 600, "w": 1920, "h": 1080}, "", self.CFG, [])
            self.assertEqual(([(p["start"], p["end"], p["whole"]) for p in parts], looked), (want, False), bad)
        self.assertEqual([G._yes(x) for x in (True, "Yes", " false", 0, None, [True])], [True, True, False, None, None, None])

    def test_a_late_part_seen_as_play_stays(self):
        """Also when the AI stopped before all of its stills were looked at."""
        self.play = lambda t: {"play": t > 110, "names": False} if t < 290 or t in (297, 305) else llm.LocalOff("off")
        self.play.__name__ = "stops"
        self.assertEqual(self.parts([moment(100, 5), moment(200, 4), moment(300, 3)]), [(197, 205, False), (297, 305, False)])
        self.assertFalse(self.looked)

    def test_no_picture_is_not_looked_at(self):
        for gone, looked in ((lambda t: t > 99, False), (lambda t: t > 599, True)):    # held for seconds, or only the very end
            with mock.patch.object(G, "_still", lambda path, t, chain="": "" if gone(t) else str(t)):
                self.parts([moment(100 if not looked else 599, 5), moment(50, 4)], seconds=600.5)
            self.assertIs(self.looked, looked)

    def test_a_time_out_is_asked_again(self):
        late = []

        def play(t):
            if t in (97, 105, 98) and t not in late:
                late.append(t)
                self.checked.pop()
                return TimeoutError("timed out")
            return {"play": t < 104, "names": False}
        self.play = play
        self.assertEqual(self.parts([moment(100, 5), moment(50, 4), moment(20, 3)]), [(17, 25, False), (47, 55, False), (97, 103, False)])
        self.assertTrue(self.looked)

    def test_an_achievement_stays_on_a_menu(self):
        won = {**moment(500, 0), "achievement": "First"}
        got = self.parts([won, moment(100, 5), moment(200, 4)], menu=[(490, 510)], names=[(490, 510)])
        self.assertEqual(got, [(97, 105, False), (497, 505, True)])

    def test_black_is_not_asked_about(self):
        with mock.patch.object(G, "_black", lambda path, a, b: [[b - 2, b]] if b == 105 else []):
            self.assertEqual(self.parts([moment(100, 5), moment(200, 4), moment(300, 3)]), [(97, 103, False), (197, 205, False), (297, 305, False)])
            self.assertFalse({103, 104, 105} & set(self.checked))
            self.play = lambda t: llm.LocalOff("off")                      # the next best comes in without AI too, and it's only tried once
            self.play.__name__ = "off"
            self.assertEqual(self.parts([moment(100, 5), moment(200, 4), moment(300, 3)]), [(97, 103, False), (197, 205, False), (297, 305, False)])
            self.assertEqual(len(self.checked), 2)

    def test_the_story_is_only_asked_for_once(self):
        self.picks = {"parts": [1, 3]}
        got = self.parts([moment(100, 5, 5), moment(200, 4, 9), moment(300, 3, 5)], menu=[(295, 310)])
        self.assertEqual((got, len(self.asked)), ([(97, 105, False), (197, 205, False)], 1))

    def test_the_lengths_hold_whatever_is_seen(self):
        dice = random.Random(5)
        for _ in range(150):
            seconds = dice.choice((20, 31, 45, 70, 95, 200, 600)) + dice.random()
            menu, names = ([(a, a + dice.randint(0, 40)) for a in dice.sample(range(int(seconds)), dice.randint(0, 6))] for _ in "ab")
            moments = [moment(at, dice.random()) for at in range(dice.randint(0, 9), int(seconds), dice.randint(9, 60))]
            got = self.parts(moments, menu, names, dice.choice(list(G.LENGTHS)), seconds)
            for a, b, whole in got:                                        # no name that was looked at is shown
                self.assertTrue(whole or not any(a <= t < b and any(x <= t <= y for x, y in names) for t in self.checked), got)
            self.assertTrue(got[0][0] >= 0 and got[-1][1] <= seconds, got)

    def test_a_replay_is_not_play(self):
        """The game's own BEST PLAY of someone else, and the title before it."""
        self.play = lambda t: {"play": t != 201, "names": False, "replay": 201 < t < 210}
        self.play.__name__ = "replay"
        self.assertEqual(self.parts([moment(100, 5), moment(200, 4), moment(300, 3)]), [(97, 105, False), (197, 200, False), (297, 305, False)])
        for odd in (None, "maybe", False):                                 # not said, or no: as before
            self.play = lambda t: {"play": True, "names": False, "replay": odd}
            self.play.__name__ = "odd"
            self.assertEqual(self.parts([moment(100, 5), moment(200, 4)]), [(97, 105, False), (197, 205, False)])
        self.play = lambda t: {"play": True, "names": False, "replay": True}       # nothing else there: still a video
        self.play.__name__ = "all"
        self.parts([moment(100, 5), moment(200, 4)])

    # ---- where the player is
    def crops(self, where, place=0.5, moments=((100, 5), (200, 4)), info=None):
        self.followed, self.where = [], where
        with mock.patch.object(G, "crop_x", return_value=0.123) as self.moved:
            parts, _, _ = G.parts_of("x.mp4", [moment(*m) for m in moments], "15-30", info or {"seconds": 600, "w": 1920, "h": 1080}, "", self.CFG, [],
                                     None, place)
        return [p["crop"] for p in parts]

    def test_the_window_goes_to_the_player(self):
        left, right = self.crops(lambda t: seen_at(0.3 if t < 150 else 0.8))
        self.assertEqual((left, right), (round((0.3 - WIDE / 2) / (1 - WIDE), 4), round((0.8 - WIDE / 2) / (1 - WIDE), 4)))
        self.assertFalse(self.moved.called)
        self.assertEqual((len(self.followed), len(set(self.followed))), (18, 18))
        self.assertEqual({round(t, 1) for t in self.followed[:4]}, {97, 104.9, 197, 204.9})        # the ends first
        self.assertLess(self.crops(lambda t: seen_at(0.5), G.FREE["left"])[0], self.crops(lambda t: seen_at(0.5), G.FREE["right"])[0])
        self.assertEqual(self.crops(lambda t: {"view": "eyes", "box": None}, G.FREE["left"]), [0.5, 0.5])

    def test_no_answer_is_as_before(self):
        for bad, most in ((llm.LocalOff("off"), 2), ({"view": "unclear"}, 18), ({}, 2), ([], 2), (TimeoutError("timed out"), 36)):
            self.assertEqual(self.crops(lambda t: bad), [0.123, 0.123], bad)
            self.assertLessEqual(len(self.followed), most, bad)
        few = self.crops(lambda t: seen_at(0.3) if t < 99 or 199 < t < 205 else {"view": "unclear"})       # 2 of 9, 5 of 9
        self.assertEqual(few[0], 0.123)
        self.assertNotEqual(few[1], 0.123)
        self.assertEqual(self.crops(lambda t: seen_at(0.3), info={"seconds": 600, "w": 1080, "h": 1920}), [0.123, 0.123])
        self.assertEqual(self.followed, [])                                # upright: nothing to ask

    def test_following_does_not_take_forever(self):
        now = [0]

        def clock():
            now[0] += 10
            return now[0]
        with mock.patch.object(G.awake, "clock", clock):
            self.crops(lambda t: seen_at(0.3))
        self.assertLess(len(self.followed), 13)

    def test_blurred_parts_are_not_followed(self):
        with mock.patch.object(G, "choose", return_value=([part(0, 5), {**part(5, 9), "whole": True}], "ai")):
            got = self.crops(lambda t: seen_at(0.3))
        self.assertEqual(got[1], 0.5)
        self.assertLess(max(self.followed), 5)

    # ---- the whole job
    def job(self, game="", looks=(), picks=None, moments=None):
        """One run of make; (labels, issues, moments kept, the parts that were cut)."""
        if not hasattr(self, "root"):
            tmp = tempfile.TemporaryDirectory()
            self.addCleanup(tmp.cleanup)
            self.root = Path(tmp.name)
            G.S.write_json(self.root / "recordings/r1/recording.json", {"id": "r1", "file": "source.mp4", "silent": False, "videos": [],
                                                                        "seconds": 600, "w": 1920, "h": 1080, "tracks": []})
            G.S.write_json(self.root / "recordings/r1/found.json", {"tracks": [0], "game": game, "moments": moments or [
                {"at": at, "score": 9 - at / 100} for at in range(50, 590, 90)]})
        self.asked, self.looks, self.picks = [], list(looks), picks or {"parts": [1, 2, 3, 4]}
        with mock.patch.object(G, "cut") as cut, mock.patch.object(G, "finish") as finish, mock.patch.object(G, "crop_x", return_value=0.5), \
                mock.patch.object(G.S, "load_settings", return_value={"ollama": self.CFG}):
            self.runs = getattr(self, "runs", 0) + 1       # each time another video of it (the same one again: test_gameplay_make)
            G.make("r1", f"k{self.runs}", game, root=self.root)
        issues = [i for i in finish.call_args.args[4] if i["kind"] != "names"]
        return finish.call_args.args[1], issues, G.S.read_json(self.root / "recordings/r1/found.json", {})["moments"], \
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
                self.play = lambda t: bad
                _, issues, kept, parts = self.job(looks=[was(8)] * n + [bad] * 12, picks=bad)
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


WIDE = 1080 * 9 / 16 / 1920         # the 9:16 window, as a share of a 16:9 picture


def seen_at(x):
    return {"character": "a red square", "view": "character", "box": [x * 1000 - 40, 300, x * 1000 + 40, 600]}


class Follow(unittest.TestCase):
    """From the picture model's answers to the way of the 9:16 window."""

    def inside(self, keys, at):
        """Where in the window the player is at each known moment."""
        crops = dict(keys) if isinstance(keys, list) else dict.fromkeys((t for t, _ in at), keys)
        self.assertTrue(all(0 <= c <= 1 for c in crops.values()), crops)
        return [(x - crops[t] * (1 - WIDE)) / WIDE for t, x in at]

    def fastest(self, keys):
        return max(abs(b[1] - a[1]) * (1 - WIDE) / WIDE / (b[0] - a[0]) for a, b in zip(keys, keys[1:]))

    def test_odd_answers(self):
        good = {"character": "a man", "view": " Character", "box": [100, 200, 300, 400.5]}
        self.assertEqual((G._player(good), G._player({"view": "Eyes"}), G._player({**good, "view": "unclear"})), (0.2, "eyes", 0.2))
        for raw in (None, [good], "eyes", {}, {"view": ["character"]}, {"box": good["box"]}):
            self.assertIsNone(G._player(raw), raw)
        for box in (None, "1,2,3,4", [1, 2, 3], [1, 2, 3, 4, 5], [300, 200, 100, 400], [100, 400, 300, 200], [100, 200, 100, 400], [-5, 0, 50, 50],
                    [0, 0, 1001, 50], [float("nan"), 0, 50, 50], [0, 0, float("inf"), 50], ["100", 200, 300, 400], [True, 200, 300, 400],
                    [0, 0, 1000, 1000], [20, 0, 980, 500], {"left": 1}):
            self.assertIsNone(G._player({**good, "box": box}), box)

    def test_the_ends_first(self):
        self.assertEqual([G._spread(n) for n in (1, 2, 5)], [[0], [0, 1], [0, 4, 2, 1, 3]])
        self.assertEqual(sorted(G._spread(91)), list(range(91)))

    def test_what_the_answers_say(self):
        def aim(*answers):
            return G._aim(dict(enumerate(answers)), WIDE, 0.5)
        self.assertEqual(aim("eyes", "eyes", 0.2, None), 0.5)
        for few in ((), (0.2,), (0.2, None, None), (0.2, 0.2, None, None, None), ("eyes", None, None), ("eyes", "eyes", 0.2, 0.2, None)):
            self.assertIsNone(aim(*few), few)
        self.assertEqual(aim(0.3, 0.3, 0.9, 0.3, 0.3), aim(0.3, 0.3, 0.3))         # one wrong answer
        self.assertEqual({aim(0.9, 0.3, 0.3, 0.3), aim(0.3, 0.3, 0.3, 0.9)}, {aim(0.3, 0.3, 0.3)})     # nor one at an end
        self.assertIsInstance(aim(0.3, 0.3, 0.3, 0.55), list)                      # a dash at the end is followed
        self.assertIsNone(aim(0.2, 0.8, 0.2, 0.8, 0.2, 0.8))                       # nothing but jumps
        self.assertIsInstance(aim(0.1, 0.35, 0.6, 0.85), list)                     # a run isn't one

    def test_still_when_it_can(self):
        for place in (0.42, 0.5, 0.58):
            at = [(t, 0.5 + 0.07 * (-1) ** t) for t in range(9)]
            crop = G._camera(at, WIDE, place)
            self.assertIsInstance(crop, float)
            self.assertTrue(all(0.25 <= x <= 0.75 for x in self.inside(crop, at)))
        self.assertAlmostEqual(self.inside(G._camera([(0, 0.5), (1, 0.5)], WIDE, 0.42), [(0, 0.5)])[0], 0.42, places=2)
        self.assertEqual((G._camera([(0, 0.02), (1, 0.05)], WIDE, 0.5), G._camera([(0, 0.99), (1, 0.97)], WIDE, 0.5)), (0, 1))

    def test_stands_glides_stands(self):
        at = [(t, 0.3) for t in range(5)] + [(t, 0.7) for t in range(5, 10)]
        keys = G._camera(at, WIDE, 0.5)
        self.assertTrue(all(0.05 <= x <= 0.95 for x in self.inside(keys, at)))
        self.assertLessEqual(self.fastest(keys), G.FASTEST + 0.01)
        at = [(t, 0.3 if t < 12 else 0.5) for t in range(24)]
        crops = [c for _, c in G._camera(at, WIDE, 0.5)]
        self.assertLess(max(crops[:12]) - min(crops[:12]), 0.01)
        self.assertLess(max(crops[12:]) - min(crops[12:]), 0.01)
        self.assertEqual(crops, sorted(crops))

    def test_a_swing_hardly_moves_it(self):
        at = [(t, 0.5 + 0.27 * WIDE * (-1) ** t) for t in range(12)]                # a bit too wide for a window that stands still
        crops = [c for _, c in G._camera(at, WIDE, 0.42)]
        self.assertLess((max(crops) - min(crops)) * (1 - WIDE) / WIDE, 0.06)

    def test_the_glide_between_the_keys(self):
        """The expression for ffmpeg, worked out here: through every key, on without a stop at them, never past one."""
        keys, kept = [[0.0, 0.1], [1.0, 0.2], [2.0, 0.3], [3.0, 0.8], [4.0, 0.8]], {}
        names = {"st": lambda k, x: kept.__setitem__(k, x) or x, "ld": kept.get, "clip": lambda x, a, b: max(a, min(b, x)), "lt": lambda a, b: a < b,
                 "when": lambda test, a, b: a() if test else b()}
        def lazy(text):                                                             # if(a,b,c): only the branch that counts may use st and ld
            if not text.startswith("if("):
                return text
            depth, cuts = 0, []
            for i, c in enumerate(text[3:-1], 3):
                depth += (c == "(") - (c == ")")
                if c == "," and not depth:
                    cuts.append(i)
            return f"when({text[3:cuts[0]]},lambda:{lazy(text[cuts[0] + 1:cuts[1]])},lambda:{lazy(text[cuts[1] + 1:-1])})"
        code = lazy(G._glide(keys)[1:-1])
        at = lambda t: eval(code, {**names, "t": t})
        for t, x in keys:
            self.assertAlmostEqual(at(t), x, places=3)
        self.assertAlmostEqual((at(1.05) - at(0.95)) / 0.1, 0.1, places=2)
        way = [at(k / 50) for k in range(201)]
        self.assertTrue(all(b >= a - 1e-4 for a, b in zip(way, way[1:])) and max(way) <= 0.8001)

    def test_whatever_the_player_does(self):
        dice = random.Random(3)
        for _ in range(120):
            x, at = dice.random(), []
            for t in range(dice.randint(2, 40)):
                x = max(0, min(1, x + dice.uniform(-0.25, 0.25)))
                at.append((t * 0.99, x))
            keys = G._camera(at, WIDE, dice.choice((0.42, 0.5, 0.58)))
            self.assertTrue(all(-0.001 <= x <= 1.001 for x in self.inside(keys, at)))
            if isinstance(keys, list):
                self.assertLessEqual(self.fastest(keys), G.FASTEST + 0.01)
        self.assertLessEqual(G.FASTEST, 1.5)
        keys = G._camera([(0, 0), (1, 1), (2, 1)], WIDE, 0.5)              # faster than any calm window
        self.assertLessEqual(self.fastest(keys), G.FASTEST + 0.01)


class Glide(Media):
    """The cut with a window that moves: a red square runs through a drawn recording, 6 s from 10 % to 90 % of its width, with stops."""
    X = "0.1+0.4*clip((t-S-1)/2,0,1)+0.4*clip((t-S-4)/1.5,0,1)"

    def film(self, name, start, *out, size="640x360"):
        src = self.dir / f"{name}.mp4"
        ff("-f", "lavfi", "-i", f"color=gray:s={size}:r=30", "-f", "lavfi", "-i", "color=red:s=20x40:r=30", "-t", start + 6.5, "-filter_complex",
           f"[0][1]overlay=x='W*({self.X.replace('S', str(start))})-10':y=160,format=yuv420p[v]", "-map", "[v]", "-c:v", "libx264", "-preset", "ultrafast",
           "-g", 60, *out, src)
        return src

    def at(self, t):
        return 0.1 + 0.4 * max(0, min(1, (t - 1) / 2)) + 0.4 * max(0, min(1, (t - 4) / 1.5))

    def keys(self):
        keys = G._camera([(t, self.at(t)) for t in range(7)], WIDE, 0.5)
        self.assertIsInstance(keys, list)
        return keys

    def red(self, out, t):
        """The middle of the red in the finished video at t, 0-1 of its width; None = not there."""
        raw = pixels(out, t, "scale=108:192,format=rgb24")
        xs = [k // 3 % 108 for k in range(0, len(raw), 3) if raw[k] > 180 and raw[k + 1] < 70]
        return (sum(xs) / len(xs) + 0.5) / 108 if xs else None

    def follows(self, out, keys, before=0.0):
        for t, crop in keys[:-1]:
            self.assertAlmostEqual(self.red(out, before + t), (self.at(t) - crop * (1 - WIDE)) / WIDE, delta=0.03, msg=t)
        for t in range(1, 24):                                             # and between them
            self.assertTrue(0.05 < self.red(out, before + t / 4) < 0.95, t / 4)

    def test_the_square_stays_in_the_window(self):
        keys = self.keys()
        for start in (0, 3, 14):                                           # near the start of a file it is read in another way
            out = self.cut(self.film(f"run{start}", start), [part(start, start + 6, keys)], f"run{start}")
            self.follows(out, keys)
            v = streams(out)[0]
            self.assertEqual((v["width"], v["height"], int(v["nb_frames"])), (1080, 1920, 180))
        out = self.cut(self.film("run3", 3), [part(0, 1), {**part(1, 2), "whole": True}, part(3, 9, keys), part(4, 5, 0.2)], "four",
                       boxes=[{"x": 0, "y": 0, "w": 0.3, "h": 0.2}])       # t is each part's own, also behind the blur
        self.follows(out, keys, 2)
        self.assertEqual(int(streams(out)[0]["nb_frames"]), 270)

    def test_a_recording_that_changes_its_size(self):
        a, b, both, keys = self.film("a", 0), self.film("b", 0, size="960x540"), self.dir / "both.ts", self.keys()
        halves = []
        for k, src in enumerate((a, b)):
            halves.append(self.dir / f"half{k}.ts")
            ff("-ss", 3 * k, "-i", src, "-t", 3 + k / 2, "-c:v", "libx264", "-preset", "ultrafast", halves[-1])
        both.write_bytes(b"".join(x.read_bytes() for x in halves))
        with mock.patch.object(G, "probe", return_value={"seconds": 6.5, "w": 640, "h": 360, "tracks": []}):
            out = self.cut(both, [part(0, 6, keys)], "both")
        self.follows(out, keys)
        self.assertEqual(int(streams(out)[0]["nb_frames"]), 180)

    def test_many_keys(self):
        keys = [[k / 30, 0.5 + 0.3 * (-1) ** k] for k in range(91)]        # as many as a part of 90 s has
        self.assertEqual(int(streams(self.cut(self.film("run0", 0), [part(0, 3, keys)], "many"))[0]["nb_frames"]), 90)

    def test_a_command_windows_can_start(self):
        """18 moving parts with 12 blurred places: longer than the 32,767 characters Windows allows, so it goes in a file."""
        film, boxes = self.film("run0", 0), [{"x": k / 13, "y": 0.9, "w": 0.05, "h": 0.05} for k in range(12)]
        parts = [part(k / 5, k / 5 + 0.2, [[j / 60, 0.3 + j / 90] for j in range(12)]) for k in range(18)]
        self.assertEqual(int(streams(self.cut(film, parts, "long", boxes=boxes))[0]["nb_frames"]), 108)
        graph = (self.dir / "work/cut.filter").read_text(encoding="utf-8")
        self.assertGreater(len(graph), 32767)
        self.assertIn("scale=-2:1920,crop=", graph)                        # else a slow glide trembles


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
        self.assertEqual(G._still(self.clip, 99), "")
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), before)


class CropX(Media):
    """The crop goes where the action is, and only when it's clear."""

    def film(self, name, chain, size="640x360", seconds=3):
        src = self.dir / f"{name}.mp4"
        ff("-f", "lavfi", "-i", f"color=gray:s={size}:r=30,format=yuv420p{chain}", "-t", seconds, "-preset", "ultrafast", src)
        return src

    def block(self, name, x, y="80+60*sin(5*t)", size="640x360", what="color=red:s=60x120:r=30"):
        return self.film(name, f"[g];{what}[b];[g][b]overlay=x='{x}':y='{y}'", size)

    def crop(self, src, end=3, **kw):
        return G.crop_x(src, 0, end, G.probe(src), **kw)

    def test_the_action_at_one_side(self):
        right = self.block("right", "530+30*sin(6*t)")
        self.assertGreater(self.crop(right), 0.8)
        self.assertLess(self.crop(self.block("left", "30+30*sin(6*t)")), 0.2)
        self.assertGreater(self.crop(right, 99), 0.8)               # longer than the recording
        edge = self.block("edge", "615+20*sin(6*t)")
        self.assertEqual(self.crop(edge), 1)
        self.assertGreater(self.crop(self.block("wide", "760+30*sin(6*t)", size="860x360")), 0.8)
        self.assertGreater(self.crop(self.block("square", "280+30*sin(6*t)", size="360x360")), 0.8)
        out = self.cut(right, [part(0, 0.5, self.crop(right))], "right_cut")
        raw = pixels(out, 0.2, "scale=9:16,format=rgb24")
        red = [k // 3 % 9 for k in range(0, len(raw), 3) if raw[k] > 200 and raw[k + 1] < 60]
        self.assertTrue(red and all(1 < x < 8 for x in red), red)

    def test_the_middle_when_it_is_not_clear(self):
        for name, chain in (("still", ""), ("pan", "[g];[g]nullsink;testsrc2=s=640x360:r=30,scroll=h=0.02:v=0.01"),
                            ("run", "[g];[g]nullsink;testsrc2=s=640x360:r=30,zoompan=z='1+mod(on,30)/30':x='iw/2-iw/zoom/2':"
                                    "y='ih/2-ih/zoom/2':d=1:s=640x360:fps=30"),
                            ("hud", ",drawbox=x=560:y=20:w=60:h=20:c=white:t=fill:enable='lt(mod(t,0.5),0.25)'"),
                            ("black", ",drawbox=c=black:t=fill:enable='gt(t,1)'")):
            self.assertEqual(self.crop(self.film(name, chain)), 0.5, name)
        self.assertEqual(self.crop(self.block("tall", "150+30*sin(6*t)", size="202x360")), 0.5)
        two = self.film("two", "[g];color=red:s=60x120:r=30,split[a][b];[g][a]overlay=x='530+30*sin(6*t)':y='80+60*sin(5*t)'[h];"
                               "[h][b]overlay=x='30+20*sin(6*t)':y='80+60*sin(5*t)'")
        self.assertEqual(self.crop(two), 0.5)

    def test_what_is_blurred_does_not_count(self):
        chat = self.block("chat", "500", what="testsrc2=s=140x120:r=30,scroll=v=0.03")
        self.assertGreater(self.crop(chat), 0.8)
        self.assertEqual(self.crop(chat, boxes=[{"x": 0.75, "y": 0, "w": 0.25, "h": 1}]), 0.5)

    def test_nothing_to_read_is_the_middle(self):
        for path, start in ((self.dir / "gone.mp4", 0), (self.clip, 500)):
            self.assertEqual(G.crop_x(path, start, start + 3, {"w": 640, "h": 360}), 0.5)
        with mock.patch.object(G.awake, "run", side_effect=subprocess.TimeoutExpired("ffmpeg", 1)):
            self.assertEqual(G.crop_x(self.clip, 0, 3, {"w": 640, "h": 360}), 0.5)


class Names(Media):
    """Other players' names never get out readable (the places themselves: test_gamenames)."""
    CORNER = [{"x": 0.70, "y": 0.02, "w": 0.29, "h": 0.28}]
    answer = {"play": True, "names": False}

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.name = cls.dir / "name.mp4"
        ff("-f", "lavfi", "-i", f"color=black:s=1280x720:r=30,format=yuv420p{cls.lines(1280)}", "-t", 3, "-preset", "ultrafast", cls.name)

    @staticmethod
    def lines(w):
        """Sharp white lines at the top right, inside CORNER."""
        return "".join(f",drawbox=x={x}:y=ih*0.03:w=4:h=ih*0.26:c=white:t=fill" for x in range(int(w * 0.71), int(w * 0.98), 8))

    def contrast(self, out, at=0.2, where="200:200:260:150"):
        raw = pixels(out, at, f"crop={where},format=gray")
        return max(raw) - min(raw)

    def test_blurred_before_the_crop(self):
        for boxes, readable in ((self.CORNER, False), ([], True)):
            out = self.cut(self.name, [part(0, 0.5, 1.0)], "names", boxes=boxes)
            self.assertEqual(self.contrast(out) > 100, readable, self.contrast(out))
            self.assertLess(self.contrast(out), 256 if readable else 30)

    def test_whole_blurs_only_its_part(self):
        out = self.cut(self.name, [part(0, 0.5, 1.0), {**part(1, 1.5, 1.0), "whole": True}, part(2, 2.5, 1.0)], "whole")
        self.assertGreater(self.contrast(out, 0.2), 100)
        self.assertLess(self.contrast(out, 0.75), 30)
        self.assertGreater(self.contrast(out, 1.2), 100)

    def test_a_turned_phone_video_is_blurred_where_it_is_seen(self):
        flat, turned = self.dir / "flat.mp4", self.dir / "turned_name.mp4"
        ff("-f", "lavfi", "-i", f"color=black:s=720x1280:r=30,format=yuv420p{self.lines(720)},transpose=1", "-t", 1, "-preset", "ultrafast", flat)
        ff("-display_rotation", 90, "-i", flat, "-c", "copy", turned)
        for boxes, readable in (([], True), (self.CORNER, False)):
            out = self.cut(turned, [part(0, 0.5)], "turned_name", boxes=boxes)
            self.assertEqual(self.contrast(out, where="100:100:830:210") > 100, readable)

    def test_no_blur_no_video(self):
        out = self.dir / "output" / "unsafe.mp4"
        with self.assertRaises(TypeError):                          # nobody can forget the places
            G.cut(self.name, [part(0, 1)], out, G.probe(self.name))
        with self.assertRaisesRegex(ValueError, "place to blur"):
            self.cut(self.name, [part(0, 1)], "unsafe", boxes=[*self.CORNER, {"x": 2}])
        with mock.patch.object(G.gamenames, "chain", return_value="[r0]nofilter[b0]"), self.assertRaisesRegex(RuntimeError, "couldn't cut"):
            self.cut(self.name, [part(0, 1)], "unsafe", boxes=self.CORNER)
        self.assertFalse(out.exists())

    def test_the_ai_sees_the_places_blurred(self):
        """What the video hides anyway isn't a list of names; and the picture is the whole one, a menu is easier to see so."""
        shown = []

        def look(url, model, system, user, temperature, images=None, max_tokens=None):
            r = subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", "-", "-vf", "crop=iw*200/768:iw*100/768:iw*545/768:iw*25/768,format=gray", "-f", "rawvideo", "-"],
                               input=base64.b64decode(images[0]), capture_output=True, check=True)
            shown.append(max(r.stdout) - min(r.stdout))
            return {"play": True, "names": False}
        for boxes, readable in ((self.CORNER, False), ([], True)):
            shown.clear()
            with mock.patch.object(llm, "chat_json", look), mock.patch("builtins.print"), mock.patch.object(G, "_grey", return_value=[]):
                G.parts_of(self.name, [], "15-30", G.probe(self.name), "", AI.CFG, boxes)
            self.assertTrue(shown)
            self.assertTrue(all((x > 100) is readable for x in shown), shown)

    def make(self, game):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            G.S.write_json(root / "recordings/boxes.json", {"mine": self.CORNER, "open": []})
            G.S.write_json(root / "recordings/r1/recording.json", {"id": "r1", "file": "source.mp4", "silent": False, "videos": [],
                                                                   "seconds": 9, "w": 1280, "h": 720, "tracks": []})
            G.S.write_json(root / "recordings/r1/found.json", {"tracks": [0], "game": game, "moments": []})
            parts = [part(0, 4), {**part(4, 9), "whole": True}]
            def choose(moments, length, seconds, game, cfg, check):
                check(parts)
                return parts, "ai"
            with mock.patch.object(G, "choose", choose), mock.patch.object(G, "look"), mock.patch("builtins.print"), \
                    mock.patch.object(G, "_still", return_value="x"), mock.patch.object(llm, "chat_json", return_value=self.answer), \
                    mock.patch.object(G, "crop_x", return_value=0.9), mock.patch.object(G, "cut") as cut, mock.patch.object(G, "finish") as finish:
                G.make("r1", "k", game, root=root)
        self.assertEqual([p["crop"] for p in cut.call_args.args[1]], [0.9, 0.5])
        return cut.call_args.args[4], finish.call_args.args[4]

    def test_the_check_comes_unless_the_places_are_yours(self):
        import gamenames as N
        for game, boxes in (("Minecraft", N.READY["minecraft"]), ("Some Game", N.USUAL), ("", N.USUAL)):
            got, issues = self.make(game)
            self.assertEqual((got, [(i["level"], i["kind"]) for i in issues]), (boxes, [("warn", "names")]), game)
            self.assertRegex(issues[0]["what"], "^Check for names: .*Hide players' names")
        self.assertEqual(self.make("Mine"), (self.CORNER, []))
        self.assertEqual(self.make("Open"), ([], []))
        self.answer = {"play": True}                                # nobody knows about lists of names: then also with yours
        self.assertEqual([i["kind"] for i in self.make("Mine")[1]], ["names"])


class SteamRecording(unittest.TestCase):
    """The job of a recording picked from Steam: copied first, then like any other. The Steam here is made up."""
    @classmethod
    def setUpClass(cls):
        import steamrec
        import test_steamrec as fake
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.R, cls.fake, cls.home = steamrec, fake, Path(tmp.name) / "steam"
        cls.steam = fake.record(cls.home / "video" / fake.BG)
        G.S.write_json(cls.home / "timelines/timeline_11120261225_235102.json",
                       {"entries": [{"time": "14000", "type": "achievement", "achievement_name": "SECRET_1"}]})

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.folder = self.root / "recordings/r1"
        self.rec = {"id": "r1", "file": "source.mkv", "steam": self.fake.BG, "size": 1, "listed": 5, "silent": False, "game": "", "videos": []}
        G.S.write_json(self.folder / "recording.json", self.rec)
        for target, name, value in ((self.R, "steam_root", lambda: None), (G.S, "load_settings", lambda: {
                "gameplay": {"steam_folder": str(self.home)}, "ollama": {}}), (G, "print", lambda *a: None)):
            p = mock.patch.object(target, name, value, create=True)
            p.start()
            self.addCleanup(p.stop)

    def saved(self):
        return json.loads((self.folder / "recording.json").read_text("utf-8"))

    def test_copied_once_and_started_over_after_a_stop(self):
        before, said = self.fake.state(self.home), []
        (self.folder / "source.part").write_bytes(b"half of it")
        with mock.patch.object(G, "report", lambda x, stage: said.append((x, stage))):
            got = G.fetch(self.folder, self.rec)
        self.assertEqual(got, self.saved())
        self.assertAlmostEqual(got["seconds"], 21, delta=0.5)
        self.assertEqual((got["size"], got["silent"], len(got["tracks"]), got["w"]), ((self.folder / "source.mkv").stat().st_size, False, 1, 320))
        self.assertEqual((got["listed"], [round(a["at"]) for a in got["achievements"]]), (21, [14]))
        self.assertFalse((self.folder / "source.part").exists())
        self.assertEqual(self.fake.state(self.home), before)
        self.assertEqual({s for _, s in said}, {"Fetching the recording"})
        self.assertTrue(all(0 <= x <= 0.1 for x, _ in said))
        with mock.patch.object(self.R, "join", side_effect=AssertionError("joined again")):
            G.fetch(self.folder, self.rec)                              # the same job once more
        G.S.write_json(self.folder / "recording.json", self.rec)        # stopped after the copy, before it was written down
        self.assertAlmostEqual(G.fetch(self.folder, self.rec)["achievements"][0]["at"], 14, delta=0.2)

    def test_what_can_go_wrong_is_said_plainly(self):
        for error in (None, ValueError("gone")):
            with mock.patch.object(self.R, "found", return_value=([], True)) if not error else mock.patch.object(self.R, "join", side_effect=error):
                with self.assertRaisesRegex(SystemExit, "isn't in Steam's folder any more"):
                    G.fetch(self.folder, self.rec)
        with mock.patch.object(G.shutil, "disk_usage", return_value=mock.Mock(free=5 * 10 ** 9)), self.assertRaisesRegex(SystemExit, "Not enough room"):
            G.fetch(self.folder, self.rec)
        self.assertEqual(self.saved(), self.rec)

    def test_the_whole_job(self):
        with mock.patch.object(G, "look"), mock.patch.object(G, "cut") as cut, mock.patch.object(G, "finish"), mock.patch.object(G, "report"):
            G.make("r1", "k", "Some Game", "15-30", root=self.root)
        self.assertTrue(any(p["start"] < 14 < p["end"] for p in cut.call_args.args[1]))
        self.assertEqual((self.saved()["videos"], self.saved()["game"]), (["k"], "Some Game"))
        self.assertIn("achievement", json.loads((self.folder / "found.json").read_text("utf-8"))["moments"][0])

    def test_a_removed_recording_does_not_come_back(self):
        with self.assertRaisesRegex(SystemExit, "removed"):
            G.make("gone", "k", root=self.root)
        self.assertFalse((self.root / "recordings/gone").exists())

    def test_achievements_are_always_shown_up_to_the_length(self):
        dull = [{"at": s, "score": 9} for s in range(100, 900, 20)]
        for at in (0.4, 3, 101, 455.5, 905, 999.9):
            moments = G.with_achievements(dull, [{"at": at, "name": "A"}, {"at": at, "name": "B"}])
            self.assertEqual((moments[0]["at"], sum("achievement" in m for m in moments)), (at, 1))
            self.assertTrue(all(abs(m["at"] - at) >= G.APART for m in moments[1:]))
            parts, _ = G.choose(moments, "15-30", 1000, "", {})
            self.assertTrue(any(p["start"] <= at <= p["end"] for p in parts), at)
        near = G.with_achievements([], [{"at": a, "name": ""} for a in (100, 107, 109)])
        self.assertEqual([m["at"] for m in near], [100, 107])           # the last is in the part of the one before
        many = G.with_achievements(dull, [{"at": s, "name": ""} for s in range(5, 995, 30)])
        parts, _ = G.choose(many, "15-30", 1000, "", {})
        self.assertTrue(15 <= sum(p["end"] - p["start"] for p in parts) <= 30)


if __name__ == "__main__":
    unittest.main()
