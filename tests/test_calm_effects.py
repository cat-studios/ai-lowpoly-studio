"""Calm sound effects: no meow for a word, one sparkle a video, all equally loud, none on a line's first letters.
python -m unittest discover tests"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import autodirect  # noqa: E402
import pet  # noqa: E402
import run_episode as R  # noqa: E402
import settings as S  # noqa: E402
import sfx  # noqa: E402

PLAIN = ("Cats sleep all day", "They nap on my bed", "They snore very much", "So now you know", "See you around")
TURN = (*PLAIN[:2], "But they hunt at night", *PLAIN[3:])


def sounds(lines=PLAIN, style="phrase", sx=None, pops=(), **shots):
    """The sounds of 4 s lines (24 fps, first letters at 4k + 0.15 s). pops: the lines with a picture 2 s in; s<k>: shot k's own fields."""
    ep = {"cues": False, "shots": [{"line": t, "lead": .15, "talk": 3.5, "duration": 4.0, "beat_group": k, "sfx": "",
                                    **shots.get(f"s{k}", {})} for k, t in enumerate(lines)]}
    timing = {"fps": 24, "total_frames": 96 * len(lines), "shots": [{"f0": 1 + 96 * k, "n": 96} for k in range(len(lines))]}
    for k in pops:
        ep["shots"][k]["visual_on"] = {"kind": "icon", "t0": 2.0, "t1": 4.0, "pop": True}
        timing["shots"][k]["visual"] = {"shown": 1, "side": "left", "boxes": [[f, .05, .15, .3, .3] for f in range(48, 96, 2)]}
    with mock.patch.object(R.sfxlib, "path_for", lambda slot: "x.wav"):
        return R.episode_sounds(ep, ep["shots"], timing, (216, 384), S.deep_merge(S.DEFAULTS["captions"], {"style": style}),
                                {}, {**S.DEFAULTS["sfx"], **(sx or {})})


AUTO = {"sfx": "sparkle", "sfx_auto": True}


class Meow(unittest.TestCase):
    def test_only_when_asked_or_for_her_cat(self):
        self.assertIsNone(sfx.trigger("Nya! Meow, nyaa."))
        shots = autodirect.direct("Nya, hello you!\n[sfx: meow] Look at that.\n[meow] And that.")["shots"]
        self.assertEqual([s.get("sfx") for s in shots if s.get("sfx") == "meow"], ["meow"] * 2)
        s = {"line": "Here is Mochi"}
        pet._sfx(s)
        self.assertEqual(s["sfx"], "meow")

    def test_one_saved_over_her_nya_is_gone(self):
        mine, hers = {"sfx": "meow"}, {"sfx": "meow", "sfx_auto": True}
        meows = lambda line, shot: sum(s == "meow" for s, *_ in sounds((line,), s0=shot))      # noqa: E731
        self.assertEqual([meows("It works, nya!", hers), meows("It works, nya!", mine), meows("Here is Mochi", hers)], [0, 1, 1])

    def test_her_cat_meows_beside_a_nya(self):
        ep = {"set": "home", "shots": [{"line": "Come here Mochi, nya!"}]}
        pet.add_to_episode(ep, {"pet": {**S.DEFAULTS["pet"], "on": True, "name": "Mochi"}}, log=lambda *_: None)
        self.assertEqual((ep["shots"][0]["sfx"], ep["shots"][0]["sfx_auto"]), ("meow", True))
        self.assertFalse(R.word_meow(ep, ep["shots"][0]))
        self.assertTrue(R.word_meow(ep, {"line": "It works, nya!"}))


class RealMeow(unittest.TestCase):
    def test_the_kept_recording_plays_unless_the_user_has_an_own_one(self):
        with mock.patch.object(sfx, "custom_file", lambda slot: None):
            self.assertEqual(sfx.path_for("meow"), sfx.REAL / "meow.wav")
            row = next(r for r in sfx.list_library() if r["slot"] == "meow")
            self.assertEqual((row["url"], row["has_builtin"]), ("/sfx/real/meow.wav", True))
        with mock.patch.object(sfx, "custom_file", lambda slot: Path("mine.wav")):
            self.assertEqual(sfx.path_for("meow"), Path("mine.wav"))


class Words(unittest.TestCase):
    def test_hoping_is_no_hop(self):
        for line, sound in {"I tried ignoring it, hoping it would stop": None, "She hoped so": None, "I was taping the box": None, "We were hopping around": "jump",
                            "It popped": "pop", "It kept booming": "boom", "Hoppp!": "jump", "He taps the glass": "click", "The cat hissed": "hiss"}.items():
            self.assertEqual(sfx.trigger(line), sound, line)


class Knocks(unittest.TestCase):
    LINES = ("They say something is knocking", "Nobody was ever found", "One… two… three… it is here again")

    def heard(self, lines=LINES, case="mystery", **last):
        ep = {"case_file": case and {"kind": case}, "cta": {"word": "KNOCK"}, "cues": False, "shots": [{"line": x, "lead": .15, "talk": 3.5} for x in lines]}
        ep["shots"][-1].update({"word_t": [0, .9, 1.8, 2.9, 3.0, 3.1, 3.2], **last})
        timing = {"fps": 24, "shots": [{"f0": 1 + 96 * k, "n": 96} for k in range(len(lines))]}
        return [round(t, 2) for s, t, _ in R.sfx_events(ep, timing, S.DEFAULTS["sfx"]) if s == "knock"]

    def test_after_each_number_else_once_after_the_word(self):
        self.assertEqual(self.heard(), [8.81, 9.71, 10.61])
        self.assertEqual(self.heard(word_t=None), [3.73])
        self.assertEqual(self.heard(word_t=[0, .3, .6, 2.9, 3.0, 3.1, 3.2]), [3.73])          # counted too fast: no pause to knock in

    def test_she_counts_in_the_middle_of_a_line(self):
        louder = ("They say something is knocking", "Nobody was ever found", "It got louder, one\u2026 two\u2026 three knocks")
        self.assertEqual(self.heard(louder, word_t=[0, .2, .4, .8, 1.7, 2.6, 2.9]), [9.61, 10.51, 11.73])        # (the third: no pause before the line's end)
        self.assertEqual(self.heard((self.LINES[2], "I hid", "And now? Another knock"), word_t=None), [11.73])
        ep = {"case_file": {"kind": "mystery"}, "shots": [{"line": x, "lead": .15, "talk": 3.5} for x in (self.LINES[2], "I hid", "And now? Another knock")]}
        ep["shots"][0]["word_t"] = [0, .9, 1.8, 2.9, 3.0, 3.1, 3.2]
        timing = {"fps": 24, "shots": [{"f0": 1 + 96 * k, "n": 96} for k in range(3)]}
        self.assertEqual([round(t, 2) for t in R.knocks(ep, timing)], [0.81, 1.71, 2.61, 11.73])        # the count's, and the scare's own
        ep["shots"][2]["line"] = "Three knocks on my door"
        self.assertEqual(len(R.knocks(ep, timing)), 3)          # (the same ones told again)
        ep["shots"][0]["line"], ep["shots"][2]["line"] = "One\u2026 two\u2026 three\u2026 it knocks once more", "I hid again"
        self.assertEqual([round(t, 2) for t in R.knocks(ep, timing)], [0.81, 1.71, 2.61])        # (no fourth in her own count's line)
        for other in ("I went down, one\u2026 two\u2026 three steps", "Nobody knocked there, one\u2026 two\u2026 three seconds"):
            times = [.2 * k for k in range(other.split().index("one\u2026"))]
            self.assertEqual(self.heard((*louder[:2], other), word_t=[*times, .8, 1.7, 2.6, 2.9]), [3.73], other)

    def test_as_many_as_the_last_line_says(self):
        many = ("They say something is knocking", "I hid", "Three knocks, right behind me, now")
        self.assertEqual(self.heard(many, word_t=None), [11.73, 12.03, 12.33])
        five = self.heard((*many[:2], "Five knocks, right behind me, now"), word_t=None)
        self.assertEqual((len(five), five[-1] < 11.65 + 1.55 - 0.39), (5, True), five)
        self.assertEqual(self.heard((many[0], many[2], "I hid"), word_t=None), [7.73])           # (she goes on talking: no room)

    def test_a_fast_count_gets_room_for_the_knocks(self):
        import array
        import json
        import math
        import wave
        rate, text = 44100, "One\u2026 two\u2026 three."
        words = [["One,", 0.0, 0.4], ["two,", 0.64, 0.92], ["three.", 1.46, 1.86]]      # a real take (2027-01-02)
        tone = array.array("h", [int(8000 * math.sin(k / 20)) if any(a <= k / rate < b for _, a, b in words) else 0 for k in range(int(2.2 * rate))])
        with tempfile.TemporaryDirectory() as d:
            wav = Path(d) / "line_01.wav"

            def take(line=text, kind="mystery", other="Something knocks", tone=tone, words=words, more=None):
                with wave.open(str(wav), "wb") as w:
                    w.setparams((1, 2, rate, 0, "NONE", ""))
                    w.writeframes(tone.tobytes())
                wav.with_suffix(".words.json").write_text(json.dumps(words), encoding="utf-8")
                ep = {"case_file": {"kind": kind}, "shots": [{"line": other, "lead": .15, "talk": 3.5}, {"line": line, "lead": .15}]}
                ep["shots"][1].update(more or {})
                return ep, R.room_to_knock(ep, [1], line, wav, 2.2)
            ep, long = take()
            marks = R.word_starts(text, wav, long)
            self.assertEqual([round(b - a, 2) for a, b in zip(marks, marks[1:])], [0.95, 0.95])
            self.assertAlmostEqual(long, 2.2 + 0.31 + 0.13, places=2)
            with wave.open(str(wav), "rb") as w:
                got = array.array("h", w.readframes(w.getnframes()))
            sound = lambda x: sum(abs(v) for v in x)                          # noqa: E731
            self.assertEqual(sound(got), sound(tone))                          # nothing of her voice is cut
            ep["shots"][1].update(talk=long, word_t=marks)
            beat = {"fps": 24, "shots": [{"f0": 1, "n": 96}, {"f0": 97, "n": 96}]}
            heard = R.knocks(ep, beat)
            self.assertEqual(len(heard), 3)
            for k in heard[:2]:                                                # each in the silence: 0.25 s and more before the next number
                t = k - 4.15
                self.assertEqual(sound(got[int(t * rate):int((t + 0.2) * rate)]), 0, t)
            self.assertAlmostEqual(take(words=[[str(n), a, b] for n, (_, a, b) in enumerate(words, 1)])[1], long, places=2)       # Whisper: "1 2 3"
            loud = array.array("h", [int(8000 * math.sin(k / 20)) for k in range(len(tone))])                                     # no pause at all
            for other in ({"kind": "claim"}, {"other": "I hid"}, {"line": "One two three."}, {"tone": loud}, {"more": {"sfx": "boing"}},
                          {"other": "It knocks, one\u2026 two\u2026 three\u2026"}):
                self.assertEqual(take(**other)[1], 2.2, other)

    def test_only_in_a_mystery_about_knocking_and_never_over_a_choice(self):
        self.assertEqual((self.heard(case="claim"), self.heard(case=None)), ([], []))
        self.assertEqual(self.heard(("Nobody was ever found", self.LINES[2])), [])
        self.assertEqual(self.heard(sfx=""), [3.73])
        for line in ("It knocked her out cold", "Nobody knocked", "It was a knockoff"):
            self.assertEqual(self.heard(("They say something is knocking", line)), [3.73], line)

    def test_after_the_whole_line_and_not_for_the_comment_word(self):
        beats = self.heard(("I heard it knocking", "under the old stairs", "Comment KNOCK"), word_t=None)
        self.assertEqual(beats, [3.73])
        ep = {"case_file": {"kind": "mystery"}, "shots": [{"line": x, "lead": .15, "talk": 3.5, "beat_group": 1} for x in ("I heard it knocking", "under the old stairs")]}
        timing = {"fps": 24, "shots": [{"f0": 1, "n": 96}, {"f0": 97, "n": 96}]}
        self.assertEqual([round(t, 2) for t in R.knocks(ep, timing)], [7.73])
        ep["shots"][1]["sfx"] = ""
        self.assertEqual(R.knocks(ep, timing), [])


class TakesGoRound(unittest.TestCase):
    def test_a_sound_takes_no_move_away(self):
        said = lambda word: autodirect.direct(f"[{word}] Here we go.")["shots"][0]             # noqa: E731
        for word in ("sit_down", "pick_up"):
            self.assertNotEqual(said(word).get("sfx"), word)
            self.assertEqual(said(f"sfx: {word}").get("sfx"), word)
        self.assertEqual(said("door_close").get("sfx"), "door_close")

    def test_in_the_order_they_play(self):
        with mock.patch.object(sfx, "custom_file", lambda slot: None):
            self.assertEqual([sfx.path_for("step_grass", n).name for n in range(4)],
                             ["step_grass_1.wav", "step_grass_2.wav", "step_grass_3.wav", "step_grass_1.wav"])
            self.assertEqual(sfx.path_for("meow", 3), sfx.REAL / "meow.wav")
            self.assertIsNone(sfx.path_for("nothing_like_it", 2))
        with mock.patch.object(sfx, "custom_file", lambda slot: Path("mine.wav")):
            self.assertEqual(sfx.path_for("step_grass", 1), Path("mine.wav"))


class OneSparkle(unittest.TestCase):
    def at(self, *a, **k):
        return [round(t, 2) for s, t, _ in sounds(*a, **k) if s == "sparkle"]

    def test_the_first_from_the_turn_on(self):
        self.assertEqual(self.at(TURN, pops=(0, 2, 4)), [10.0])
        self.assertEqual(self.at(TURN, pops=(0, 3, 4)), [14.0])

    def test_no_turn_or_nothing_after_it_is_the_last(self):
        self.assertEqual(self.at(pops=(0, 1, 3)), [14.0])
        self.assertEqual(self.at(TURN, pops=(0, 1)), [6.0])
        self.assertEqual(self.at(), [])

    def test_a_picture_beats_a_word(self):
        self.assertEqual(self.at(TURN, pops=(4,), s3=dict(AUTO, sfx_at=1.0)), [13.0])    # timed by hand: kept
        self.assertEqual(self.at(TURN, pops=(4,), s3=AUTO), [18.0])
        self.assertEqual(len(self.at(TURN, s0=AUTO, s3=AUTO)), 1)

    def test_sentence_text(self):
        for lines in (PLAIN, TURN):
            for mode in ("all", "big"):
                got = self.at(lines, "build", {"sparkle": mode}, pops=(0,))
                self.assertEqual(len(got), 1, (lines, mode))
        self.assertGreaterEqual(self.at(TURN, "build")[0], 8)

    def test_asked_for_is_kept_and_alone(self):
        for mode in ("all", "big", "off"):
            self.assertEqual(self.at(TURN, pops=(2, 4), sx={"sparkle": mode}, s0={"sfx": "sparkle"}, s1={"sfx": ["pop", "sparkle"]}, s3=AUTO),
                             [0.05, 4.05], mode)

    def test_modes(self):
        self.assertEqual(self.at(pops=(1,), s3=AUTO, sx={"sparkle": "big"}), [6.0])
        self.assertEqual(self.at(s3=AUTO, sx={"sparkle": "big"}), [])
        self.assertEqual(self.at(pops=(1,), s3=AUTO, sx={"sparkle": "off"}), [])

    def test_not_on_another_sound(self):
        self.assertEqual(self.at(pops=(1, 3), s3={"sfx": "coin", "sfx_at": 2.2}), [6.0])


class FirstLetters(unittest.TestCase):
    def one(self, **shot):
        return [round(t, 3) for _, t, _ in sounds(s1=shot)]

    def test_the_studios_own_move(self):
        self.assertEqual(self.one(sfx="boing", sfx_auto=True), [4.3])
        self.assertEqual(self.one(events=[{"who": "cup", "do": "appear", "at": 0.2}]), [4.3])

    def test_asked_for_or_timed_stay(self):
        self.assertEqual(self.one(sfx="boing"), [4.05])
        self.assertEqual(self.one(sfx="boing", sfx_auto=True, sfx_at=0.2), [4.2])
        self.assertEqual(self.one(events=[{"who": "cup", "do": "appear", "at": 0.2, "sfx": "coin"}]), [4.2])

    def test_a_moved_one_never_lands_on_another(self):
        shot = {"sfx": "boing", "sfx_auto": True, "events": [{"who": "cup", "do": "appear", "at": 0.45}]}
        self.assertEqual(self.one(**shot), [4.45])

    def test_only_from_a_tenth_before_to_015_after(self):
        spans = [{"start": 4.0}]
        for at, want in ((3.89, 3.89), (3.9, 4.15), (4.0, 4.15), (4.14, 4.15), (4.2, 4.2)):
            self.assertAlmostEqual(R.off_first_letters(at, spans), want)
        self.assertEqual(R.off_first_letters(1.0, []), 1.0)


@unittest.skipUnless(shutil.which("ffmpeg"), "needs ffmpeg")
class EquallyLoud(unittest.TestCase):
    def test_gain(self):
        with tempfile.TemporaryDirectory() as d:
            def gain(name, source):
                p = Path(d) / f"{name}.wav"
                subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", source, str(p)], check=True)
                return sfx.level_gain(p)
            tone = "aevalsrc='{}*sin(2*PI*1000*t)':s=44100:d={}"
            loud, quiet = gain("loud", tone.format(0.8, 1)), gain("quiet", tone.format(0.2, 1))
            self.assertAlmostEqual(quiet - loud, 12.04, delta=0.3)                       # both come out the same
            self.assertEqual(gain("faint", tone.format(0.01, 1)), 12.0)                  # no more than that
            self.assertLess(gain("short", tone.format(0.8, 0.08)), loud + 10)
            self.assertAlmostEqual(gain("click", tone.format(0.5, 0.02)), 5.0, delta=0.3)     # its peak stays under -1 dBFS
            self.assertEqual(gain("silent", "anullsrc=d=1"), 0.0)
            (Path(d) / "broken.wav").write_text("no sound", encoding="utf-8")
            self.assertEqual(sfx.level_gain(Path(d) / "broken.wav"), 0.0)
            with mock.patch.object(sfx.subprocess, "run", side_effect=AssertionError("measured twice")):
                self.assertEqual(sfx.level_gain(Path(d) / "loud.wav"), loud)
            self.assertEqual(sfx.level_gain(Path(d) / "gone.wav"), 0.0)


@unittest.skipUnless(shutil.which("ffmpeg"), "needs ffmpeg")
class NoHole(unittest.TestCase):
    def quietest(self, path):
        """The lowest and the middle loudness (dB) of a file played three times in a row, a tenth of a second at a time."""
        said = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-stream_loop", "2", "-i", str(path), "-af",
                               "asetnsamples=4410,astats=metadata=1:reset=1,ametadata=print:key=lavfi.astats.Overall.RMS_level:file=-",
                               "-f", "null", "-"], capture_output=True, text=True).stdout
        rms = sorted(float(x.split("=")[1]) for x in said.split() if "RMS_level=" in x)[1:]      # (the last piece is short)
        return rms[0], rms[len(rms) // 2]

    def test_a_faded_loop_is_mended_once(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(sfx, "LOOPS", Path(d) / "loops"):
            f = Path(d) / "amb_x.wav"
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "anoisesrc=r=44100:a=0.3:d=12:s=1", "-af",
                            "afade=t=in:d=1,afade=t=out:st=10.5:d=1.5", str(f)], check=True)
            low, mid = self.quietest(f)
            self.assertGreater(mid - low, 15)
            out = sfx.seamless(f)
            low, mid = self.quietest(out)
            self.assertLess(mid - low, 3)
            with mock.patch.object(sfx.awake, "run", side_effect=AssertionError("made twice")):
                self.assertEqual(sfx.seamless(f), out)

    def test_the_air_goes_on_over_a_cut(self):
        self.assertEqual(R.one_air([("a", 0, 3), ("a", 3, 5), ("b", 5, 8), ("a", 8, 9), ("a", 12, 15)]),
                         [("a", 0, 5.4), ("b", 5, 8.4), ("a", 8, 9), ("a", 12, 15)])

    def test_short_broken_or_kept_ones_stay(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(sfx, "LOOPS", Path(d) / "loops"):
            short, broken = Path(d) / "short.wav", Path(d) / "broken.wav"
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", "anoisesrc=r=44100:d=3", str(short)], check=True)
            broken.write_text("no sound", encoding="utf-8")
            for f in (short, broken, Path(d) / "gone.wav", sfx.REAL / "amb_room.ogg"):
                self.assertEqual(sfx.seamless(f), f)
        self.assertEqual(sfx.builtin_file("amb_room"), sfx.REAL / "amb_room.ogg")


if __name__ == "__main__":
    unittest.main()
