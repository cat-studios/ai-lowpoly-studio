"""Skits: music, effects and voices in one sound file (pipeline/skit_sound.py). It needs numpy, so it runs in the voice maker's own
Python: STUDIO_VOICE_PY, else tools/voice-venv. Without one these tests are skipped."""
import array
import json
import math
import os
import subprocess
import sys
import tempfile
import unittest
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
import skit_beats as B  # noqa: E402
import skit_air
import skit_story  # noqa: E402

PY = Path(os.environ.get("STUDIO_VOICE_PY") or ROOT / "tools" / "voice-venv" / "Scripts" / "python.exe")
RATE = 48000
SECONDS = 24.3              # not a whole beat
TURN = 16
GAP = (2.5, 4)              # line a1 is silent here, seconds in the line
LINES = {"a1": (.5, 6), "b1": (13.5, 2.3)}         # start in the video, length


def speak(path, seconds, gap=(0, 0), loud=.3):
    """A made-up voice at 44.1 kHz: a tone that keeps rising, in syllables."""
    def at(t):
        if t % .3 > .24 or gap[0] <= t < gap[1]:
            return 0
        return int(32767 * loud * math.sin(2 * math.pi * (180 * t + 15 * t * t)))
    with wave.open(str(path), "wb") as f:
        f.setparams((1, 2, 44100, 0, "NONE", ""))
        f.writeframes(array.array("h", (at(i / 44100) for i in range(round(seconds * 44100)))).tobytes())


def job(**other):
    # every sound there is, after the lines
    cues = [{"sound": s, "t": 17 + i * .1, "loud": .1, "side": 0, **({"long": 2} if s == "hum" else {})} for i, s in enumerate(B.SOUNDS)]
    return {"seconds": SECONDS, "turn": TURN, "song": "sneak", "cues": cues,
            "voices": [[key, f"{key}.wav", start] for key, (start, _) in LINES.items()], **other}


def run(work, data):
    (work / "sound.json").write_text(json.dumps(data), encoding="utf-8")
    return subprocess.run([str(PY), "-B", str(ROOT / "pipeline" / "skit_sound.py"), str(work)], capture_output=True, text=True,
                          stdin=subprocess.DEVNULL)


def samples(path):
    """The left and right numbers of a 32-bit float wav, one after the other."""
    raw, at = path.read_bytes(), 12
    while raw[at:at + 4] != b"data":
        at += 8 + int.from_bytes(raw[at + 4:at + 8], "little")
    return array.array("f", raw[at + 8:at + 8 + int.from_bytes(raw[at + 4:at + 8], "little")])


def level(mix, a, b):
    """Loudness from second a to b."""
    part = mix[round(a * RATE) * 2:round(b * RATE) * 2]
    return math.sqrt(sum(x * x for x in part) / len(part))


def silences(mix, floor, least):
    """Where the sound stays under floor dB for `least` seconds."""
    step, out, start = .05, [], None
    count = int(len(mix) / 2 / RATE / step)
    for i in range(count + 1):
        quiet = i < count and 20 * math.log10(level(mix, i * step, (i + 1) * step) + 1e-9) < floor
        if quiet and start is None:
            start = i
        elif not quiet and start is not None:
            if (i - start) * step >= least:
                out.append((start * step, i * step))
            start = None
    return out


@unittest.skipUnless(PY.is_file(), "no voice maker's Python (STUDIO_VOICE_PY or tools/voice-venv)")
class SoundTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.work = Path(folder.name)
        speak(cls.work / "a1.wav", LINES["a1"][1], GAP)
        speak(cls.work / "b1.wav", LINES["b1"][1], loud=.08)        # a quiet take
        done = run(cls.work, job())
        if done.returncode:
            raise AssertionError(done.stderr)
        cls.mix = samples(cls.work / "mix.wav")
        cls.check = json.loads((cls.work / "sound_check.json").read_text(encoding="utf-8"))

    def test_every_line_is_whole_in_the_mix(self):      # the overflow that once cut her voice out after a second
        self.assertEqual([(x["key"], x["whole"]) for x in self.check["lines"]], [("a1", True), ("b1", True)])

    def test_the_end_of_a_long_line_is_heard(self):     # the same, without trusting the script's own check
        self.assertGreater(level(self.mix, 6, 6.2), .08)

    def test_voices_stand_out(self):
        self.assertGreaterEqual(min(x["above_db"] for x in self.check["lines"]), 9)

    def test_a_quiet_take_is_as_loud_as_the_others(self):
        self.assertAlmostEqual(level(self.mix, .5, 2.9) / level(self.mix, 13.5, 15.8), 1, delta=.1)

    def test_music_never_stops(self):
        self.assertEqual(silences(self.mix, floor=-45, least=.3), [])

    def test_music_steps_back_for_the_whole_line(self):
        # the pause inside the line against the same bars of the song without a line, 8 seconds later
        a, b = (LINES["a1"][0] + t for t in GAP)
        self.assertLess(level(self.mix, a, b), .4 * level(self.mix, a + 8, b + 8))

    def test_length_is_exact(self):
        self.assertEqual(len(self.mix) / 2, round(SECONDS * RATE))

    def test_peak(self):
        self.assertAlmostEqual(self.check["peak"], 20 * math.log10(max(map(abs, self.mix))), delta=.01)
        self.assertLess(self.check["peak"], 0)

    def test_a_line_cut_off_by_the_end_is_not_whole(self):
        with tempfile.TemporaryDirectory() as folder:
            speak(Path(folder) / "a1.wav", 2)
            done = run(Path(folder), job(seconds=3, voices=[["a1", "a1.wav", 1.5]]))
            self.assertEqual(done.returncode, 0, done.stderr)
            check = json.loads((Path(folder) / "sound_check.json").read_text(encoding="utf-8"))
        self.assertFalse(check["lines"][0]["whole"])

    def test_what_is_wrong_is_named(self):
        with tempfile.TemporaryDirectory() as folder:
            folder = Path(folder)
            (folder / "zero.wav").touch()
            speak(folder / "short.wav", 0)
            speak(folder / "mute.wav", 1, loud=0)
            wrong = {"kazoo": {"cues": [{"sound": "kazoo", "t": 1, "loud": .1, "side": 0}]}, "polka": {"song": "polka"},
                     "outside the video": {"voices": [["a1", "short.wav", 99]]},
                     **{name: {"voices": [["a1", name, 1]]} for name in ("gone.wav", "zero.wav", "short.wav", "mute.wav")}}
            for name, other in wrong.items():
                with self.subTest(name):
                    done = run(folder, job(**{"voices": [], **other}))
                    self.assertNotEqual(done.returncode, 0)
                    self.assertIn(name, done.stderr)
                    self.assertNotIn("Traceback", done.stderr)
                    self.assertFalse((folder / "mix.wav").exists())

    def song(self, name, seconds=30, **other):
        """Only the music of a story's song."""
        with tempfile.TemporaryDirectory() as folder:
            done = run(Path(folder), {"seconds": seconds, "song": name, "cues": [], "voices": [], **other})
            self.assertEqual(done.returncode, 0, done.stderr)
            return samples(Path(folder) / "mix.wav")

    def test_places_instead_of_music(self):
        """No song, but the sound of each place from the first to the last second: over a cut, in a very short one and in one
        that has no recording too."""
        places = [["amb_room", 0, 7], ["amb_room", 7, 9], ["amb_kitchen", 9, 12], ["amb_nowhere", 12, 20], ["amb_kitchen", 20, 20.2], ["amb_room", 20.2, 30]]
        mix = self.song(None, turn=None, places=places)
        self.assertEqual(len(mix) / 2, 30 * RATE)
        self.assertEqual(silences(mix[:int(29.4 * RATE) * 2], floor=-52, least=.1), [])
        self.assertGreater(level(mix, 9.5, 12), 1.1 * level(mix, 4, 8.9))          # the fridge hums louder than the quiet room
        self.assertAlmostEqual(level(mix, 13, 19) / level(mix, 4, 8.9), 1, delta=.1)      # an unknown place sounds like that room

    def test_a_solo_is_never_silent(self):
        """One who walks through every place, by day, at night and in the rain: as skit.make hands it over."""
        scenes = [(p, light, "none") for p in skit_story.PLACES for light in ("day", "night")] + [("garden", "day", "rain")]
        shots = [{"start": n, "dur": 1, "scene": dict(zip(("place", "light", "event"), s))} for n, s in enumerate(scenes)]
        with tempfile.TemporaryDirectory() as folder:
            speak(Path(folder) / "a1.wav", 2)
            done = run(Path(folder), job(seconds=len(shots), turn=None, song=None, cues=[], voices=[["a1", "a1.wav", 5]], places=skit_air.backgrounds(shots)))
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertNotIn("no background", done.stdout)
            mix, check = samples(Path(folder) / "mix.wav"), json.loads((Path(folder) / "sound_check.json").read_text(encoding="utf-8"))
        self.assertEqual(silences(mix[:int((len(shots) - .6) * RATE) * 2], floor=-52, least=.1), [])
        self.assertTrue(check["lines"][0]["whole"])

    def test_odd_places_never_stop_the_video(self):
        for places in ([["amb_room", -2, 3], ["amb_kitchen", -1, 9]], [["amb_room", 0, 3], ["amb_kitchen", 5, 5], ["amb_waves", 7, 9]], [["amb_kitchen", 9, 12]]):
            with self.subTest(places):
                self.assertEqual(silences(self.song(None, seconds=5, turn=None, places=places)[:int(4.3 * RATE) * 2], floor=-52, least=.1), [])

    def test_a_recording_is_loudest_on_its_cue(self):
        """Takes in turn, a door that begins softly, and one that is missing: the loud moment lies on the picture, and nothing stops."""
        cues = [{"sound": s, "t": t, "loud": .2, "side": 0} for s, t in (("step_grass", 2), ("step_grass", 4), ("door_close", 7), ("cloth", 9))]
        mix = self.song(None, seconds=12, turn=None, cues=[*cues, {"sound": "amb_rain", "t": 9.5, "loud": .09, "side": 0, "long": 1.5}])
        for c in cues[:3]:
            parts = {k: level(mix, c["t"] + k / 20, c["t"] + k / 20 + .05) for k in range(-12, 12)}
            self.assertLessEqual(abs(max(parts, key=parts.get) + .5), 1.5, c)
        self.assertGreater(level(mix, 9.9, 10.6), 5 * level(mix, 11.1, 11.3))
        self.assertGreater(level(mix, 1.98, 2.08), 3 * level(mix, 1.4, 1.7))

    def test_every_recording_is_there(self):
        import sfx
        for name in skit_story.RECORDED:
            self.assertTrue(sfx.builtin_takes(name) and sfx.builtin_takes(name)[0].parent == sfx.REAL, name)

    def test_a_place_goes_on_when_it_comes_back(self):
        code = """import sys
sys.path.insert(0, sys.argv[1])
import numpy as np, skit_sound as K
K.background = lambda name: np.arange(5. * K.SR) if name == "garden" else np.zeros(K.SR)
track = K.backgrounds(8 * K.SR, [["garden", 0, 2], ["kitchen", 2, 4], ["garden", 4, 6], ["kitchen", 6, 8]])[:, 0] / K.PLACE
for second in (1, 4.5, 5.5):
    assert abs(track[int(second * K.SR)] - (second % 5) * K.SR) < 1, second"""
        done = subprocess.run([str(PY), "-B", "-c", code, str(ROOT / "pipeline")], capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)

    def test_a_broken_background_is_replaced(self):
        code = """import sys, tempfile, pathlib
sys.path.insert(0, sys.argv[1])
import sfx, skit_sound as K
bad = pathlib.Path(tempfile.mkdtemp()) / "amb_room.wav"
bad.write_text("no sound")
sfx.custom_file = lambda slot: bad
assert len(K.background("amb_nowhere")) > 20 * K.SR
sfx.builtin_file = lambda slot: None
assert len(K.background("amb_nowhere")) == 20 * K.SR"""
        done = subprocess.run([str(PY), "-B", "-c", code, str(ROOT / "pipeline")], capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)

    def test_a_place_stands_back_for_the_voice(self):
        with tempfile.TemporaryDirectory() as folder:
            speak(Path(folder) / "a1.wav", *LINES["a1"][1:], GAP)
            done = run(Path(folder), job(seconds=12, turn=None, song=None, cues=[], voices=[["a1", "a1.wav", .5]], places=[["amb_room", 0, 12]]))
            self.assertEqual(done.returncode, 0, done.stderr)
            check, mix = json.loads((Path(folder) / "sound_check.json").read_text(encoding="utf-8")), samples(Path(folder) / "mix.wav")
        self.assertTrue(check["lines"][0]["whole"])
        self.assertGreater(check["lines"][0]["above_db"], 18)
        self.assertLess(level(mix, 3.2, 4.3), .8 * level(mix, 8, 11))

    def test_no_song_and_no_places_is_the_soft_air(self):
        self.assertEqual(silences(self.song(None, turn=None)[:int(29.4 * RATE) * 2], floor=-55, least=.1), [])

    def test_story_songs_play_from_start_to_end(self):
        for name in skit_story.SONGS:
            with self.subTest(name):
                mix = self.song(name, seed=3, turn=17)      # not at the start of a bar
                self.assertEqual(silences(mix, floor=-36, least=.5), [])
                self.assertGreater(level(mix, 0, .5), .05)
                self.assertGreater(level(mix, 29, 29.4), .04)       # the last chord
                before, after = level(mix, 9, 17), level(mix, 17, 25)
                self.assertLess(abs(20 * math.log10(after / before)), 2.5)

    def test_a_story_song_without_a_turn_or_with_an_odd_one(self):
        for turn in (None, 0, .5, 29.9, 40):
            with self.subTest(turn):
                self.assertEqual(silences(self.song("dreamy", turn=turn), floor=-36, least=.5), [])

    def test_the_seed_decides_the_song(self):
        one, again, other = (self.song("happy", seconds=10, turn=5, seed=seed) for seed in (1, 1, 2))
        self.assertEqual(one, again)
        self.assertNotEqual(one, other)

    def test_story_sounds(self):
        """Each one alone, by the script's own makers: heard, never too loud, no click at its ends, as long as asked."""
        code = ("import json, skit_sound as K\n"
                "made = {n: abs(m(*a, *([2] if n in K.LASTS else []))) for n, (m, *a) in K.SOUNDS.items() if n.startswith('s_')}\n"
                "print(json.dumps({n: [float(x.max()), float(max(x[0], x[-1])), len(x) / K.SR, n in K.LASTS] for n, x in made.items()}))")
        done = subprocess.run([str(PY), "-B", "-c", code], cwd=ROOT / "pipeline", capture_output=True, text=True, stdin=subprocess.DEVNULL)
        self.assertEqual(done.returncode, 0, done.stderr)
        made = json.loads(done.stdout)
        self.assertEqual(sorted(made), sorted(skit_story.STORY_SOUNDS))
        for name, (peak, ends, seconds, lasts) in made.items():
            with self.subTest(name):
                self.assertTrue(.3 < peak < 3.5, peak)
                self.assertLess(ends, .001)
                if lasts:
                    self.assertAlmostEqual(seconds, 2, delta=.05)

    def test_every_story_sound_in_a_story_song(self):
        cues = [{"sound": s, "t": 1 + i * .2, "loud": .1, "side": 0, "long": 1} for i, s in enumerate(skit_story.STORY_SOUNDS)]
        self.assertGreater(level(self.song("grand", seconds=10, seed=4, cues=cues), 1, 6), .05)


if __name__ == "__main__":
    unittest.main()
