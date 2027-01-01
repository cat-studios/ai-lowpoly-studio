"""Her mouth opens with the sound of the voice (2026-12-16, the user: "the mouth movement isn't as good as it was").
python -m unittest discover tests"""
import array
import math
import re
import sys
import tempfile
import unicodedata
import unittest
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
import run_episode as R  # noqa: E402

_src = (ROOT / "pipeline" / "blender_build.py").read_text(encoding="utf-8")
_ns = {"math": math, "unicodedata": unicodedata}
exec(re.search(r"OPEN_SMILES = .*?(?=\n\n\nEYES_CLOSED)", _src, re.S).group(0), _ns)
exec(re.search(r"VOWEL_SHAPE = .*?(?=\n\n\nSTRESS_SKIP)", _src, re.S).group(0), _ns)
KEYS = ["Fcl_MTH_" + k for k in ("A", "I", "U", "E", "O", "Joy", "Sorrow", "Surprised", "Fun")]
# how far each shape parts her lips at 1.0, in mm (measured on the user's model)
GAP = dict(zip(KEYS, (18.5, 1.4, 10.3, 5.8, 23.2, 27.1, 14.2, 24.4, -1.4)))


def take(path, loud):
    """A wav that buzzes where loud(t) > 0."""
    a = array.array("h", (int(9000 * loud(i / 24000) * math.sin(i * 0.05)) for i in range(72000)))
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(24000)
        w.writeframes(a.tobytes())


def gap(amt, vowel, **face):
    vals = {**dict.fromkeys(KEYS, 0.0), **face}
    _ns["talk_mouth"](vals, {"talking": True, "talk_amt": amt, "viseme": vowel}, 0.0)
    return sum(GAP[k] * v for k, v in vals.items())


class LipSync(unittest.TestCase):
    def test_one_opening_a_syllable_and_shut_in_a_pause(self):
        syllable = lambda t: 0.0 if 1 <= t < 2 else 0.25 + 0.75 * math.sin(math.pi * 4 * t) ** 2     # 4 a second
        with tempfile.TemporaryDirectory() as d:
            take(Path(d) / "a.wav", syllable)
            m = R.mouth_track(Path(d) / "a.wav")
        self.assertAlmostEqual(len(m), 90, delta=1)
        self.assertLess(max(m[31:59]), 5)                                                    # the pause
        up = sum(1 for a, b in zip(m[:30], m[1:30]) if a < 60 <= b)
        self.assertEqual(up, 4)
        self.assertGreater(max(m), 90)
        self.assertLess(min(m[4:26]), 40)

    def test_an_odd_file_gives_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "a.wav").write_bytes(b"ID3 not a wav")
            self.assertEqual(R.mouth_track(Path(d) / "a.wav"), [])
            take(Path(d) / "a.wav", lambda t: 1.0)
            (Path(d) / "a.wav").write_bytes((Path(d) / "a.wav").read_bytes()[:-1001])       # cut off mid-sample
            self.assertEqual(R.mouth_track(Path(d) / "a.wav"), [])

    def test_each_beat_gets_its_own_part_of_the_take(self):
        shots = [{"beat_group": 0, "talk": 1.0}, {"beat_group": 0, "talk": 2.0}, {"mouth": [1]}, {"talk": 3.0}]
        with tempfile.TemporaryDirectory() as d:
            wav = Path(d) / "a.wav"
            take(wav, lambda t: abs(math.sin(5 * t)))
            whole = R.mouth_track(wav)
            R.share_mouth(shots, [(0, wav), (3, wav)], {0: [0, 1]})
        self.assertEqual([len(s.get("mouth", [])) for s in shots], [30, 60, 0, 90])
        self.assertEqual(shots[0]["mouth"] + shots[1]["mouth"], whole)
        self.assertEqual(shots[3]["mouth"], whole)

    def test_the_track_reaches_her_mouth_and_a_guests(self):
        def call(src, at):                           # the arguments of the secondary(...) call after `at`
            part = src[src.index("secondary(p, (fr - 1)", src.index(at)):]
            return re.sub(r"#.*", "", part[:part.index("glances(")])
        cast = (ROOT / "pipeline" / "blender_cast.py").read_text(encoding="utf-8")
        self.assertIn('shot.get("mouth")', call(_src, "for who, tr in TRACKS.items():"))
        self.assertIn('ln.get("mouth") if mine', call(cast, "def animate_person("))
        self.assertIn("talk_mouth(vals, p, tg)", _src.split("class VRoidRig")[1])
        ns = {**_ns, "blinking": lambda t: False, "wob": lambda *a: 0.0, "beat_at": lambda *a: 0.0,
              "stress_beats": lambda w: []}
        exec(re.search(r"def secondary\(.*?(?=\n\n\ndef )", _src, re.S).group(0), ns)
        for words in (None, [(0.0, 0.5, "ah")]):
            for loud, want in ((0, 0.0), (100, 1.0)):
                p = dict.fromkeys(("bob", "lean", "earL", "earR", "nod", "tilt"), 0.0)
                p.update(eye=[1.0, 1.0], mouth=[1.0, 1.0])
                ns["secondary"](p, 0.0, 0.1, words, [loud] * 9)
                vals = dict.fromkeys(KEYS, 0.0)
                ns["talk_mouth"](vals, p, 0.0)
                self.assertEqual(vals["Fcl_MTH_A"], want)
                self.assertAlmostEqual(p["mouth"][1], 1.0 + 2.2 * want)              # the plain body's mouth

    def test_every_vowel_is_seen(self):
        for v in ("A", "E", "I", "O", "U", None):
            self.assertGreater(gap(1.0, v), 14, v)
            self.assertLess(gap(1.0, v), 25, v)

    def test_a_smile_or_a_gasp_can_close(self):
        for face in ({"Fcl_MTH_Joy": 0.6}, {"Fcl_MTH_Surprised": 0.8}, {"Fcl_MTH_Sorrow": 0.6}, {"Fcl_MTH_Fun": 0.8}):
            self.assertLess(gap(0.0, "A", **face), 4.5)
            self.assertGreater(gap(1.0, "A", **face) - gap(0.0, "A", **face), 15)

    def test_a_gasp_is_seen_while_she_talks(self):
        """Most scared lines end with their last word: shut between the syllables, the gasp was hardly ever seen (2027-01-01)."""
        face = re.search(r'"scared": *(\{[^}]*\})', _src).group(1)
        mouth = {k: v for k, v in eval(face).items() if k.startswith("Fcl_MTH_")}
        def parted(amt, vowel, expr="scared"):
            vals = {**dict.fromkeys([*KEYS, "Fcl_MTH_Down"], 0.0), **mouth}
            _ns["talk_mouth"](vals, {"talking": True, "talk_amt": amt, "viseme": vowel, "expr": expr}, 0.0)
            return sum(GAP.get(k, 0) * v for k, v in vals.items())
        self.assertGreater(parted(0.0, "A"), 10)              # between two syllables, and in a pause
        self.assertGreater(parted(0.0, None), 10)             # no word times, before the first word, after "Hmm..."
        self.assertLess(parted(0.0, "M"), 4.5)                # m, b, p: her lips meet
        self.assertEqual(_ns["mouth_at"]([(0.0, 0.4, "moon")], 0.02, [0] * 30), (0.0, "M"))
        self.assertLess(parted(0.0, "A", "surprised"), 4.5)   # any other face as before
        self.assertGreater(parted(1.0, "A"), 15)

    def test_a_lowered_mouth_goes_back_as_it_opens(self):
        """Both at once pushed her lower teeth through the chin (the scared face, 2027-01-01)."""
        for talking, amt, want in ((True, 1.0, 0.0), (True, 0.5, 0.25), (True, 0.0, 0.5), (False, 0.0, 0.5)):
            vals = {"Fcl_MTH_A": 0.0, "Fcl_MTH_Down": 0.5}
            _ns["talk_mouth"](vals, {"talking": talking, "talk_amt": amt, "viseme": "A"}, 0.0)
            self.assertAlmostEqual(vals["Fcl_MTH_Down"], want, msg=(talking, amt))

    def test_opens_with_the_loudness_lips_together_on_m(self):
        loud = [100] * 30
        words = [(0.0, 0.4, "moon"), (0.5, 0.9, "ėjo")]
        self.assertEqual(_ns["mouth_at"](words, 0.02, loud)[0], 0.0)
        self.assertEqual(_ns["mouth_at"](words, 0.2, loud), (1.0, "O"))
        self.assertEqual(_ns["mouth_at"](words, 0.45, loud), (1.0, "O"))                     # still sounding: still open
        self.assertEqual(_ns["mouth_at"](words, 0.52, loud), (1.0, "E"))                     # an accented vowel
        self.assertEqual(_ns["mouth_at"](words, 0.2, [0] * 30)[0], 0.0)

    def test_no_word_times_or_no_sound(self):
        self.assertEqual(_ns["mouth_at"](None, 0.1, [50] * 9), (0.5, None))
        self.assertGreater(max(_ns["mouth_at"](None, k / 30)[0] for k in range(30)), 0.9)


if __name__ == "__main__":
    unittest.main()
