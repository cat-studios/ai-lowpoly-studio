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


if __name__ == "__main__":
    unittest.main()
