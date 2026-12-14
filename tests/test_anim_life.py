"""Eyes, word beats, listening, wind-up (2026-12-15, the user: "build 1, 2, 3, and 4").
python -m unittest discover tests"""
import math
import re
import unittest
from pathlib import Path

_src = (Path(__file__).resolve().parent.parent / "pipeline" / "blender_build.py").read_text(encoding="utf-8")
_ns = {"math": math}
exec(re.search(r"STRESS_SKIP = .*?\n\n\nEYE_MAX", _src, re.S).group(0)[:-len("\n\n\nEYE_MAX")], _ns)


def spans(line, step=0.4):
    return [(i * step, i * step + 0.3, w) for i, w in enumerate(line.split())]


class WordBeats(unittest.TestCase):
    def test_leans_on_long_capital_and_number_words(self):
        w = spans("Honestly, this is the BIGGEST surprise of my entire life.")
        self.assertEqual([round(b, 2) for b in _ns["stress_beats"](w)], [0.0, 1.6, 3.2])      # Honestly, BIGGEST, entire (0.6 s apart)
        self.assertEqual([round(b, 2) for b in _ns["stress_beats"](spans("I ate 47 cakes"))], [0.8])

    def test_short_line_still_gets_its_longest_word(self):
        self.assertEqual([round(b, 2) for b in _ns["stress_beats"](spans("Oh no, not cake"))], [1.2])

    def test_pulse_on_the_beat_only(self):
        self.assertGreater(_ns["beat_at"]([1.0], 1.0), 0.5)
        self.assertEqual(_ns["beat_at"]([1.0], 2.0), 0.0)


if __name__ == "__main__":
    unittest.main()
