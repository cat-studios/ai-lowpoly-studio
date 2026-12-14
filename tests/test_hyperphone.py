"""The HyperFrames lock screen (hyperphone.py) and the pixel explosion sheet (blender_events.SPRITE)."""
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))

import hyperphone  # noqa: E402
import run_episode  # noqa: E402


class Page(unittest.TestCase):
    def test_texts_escaped_and_timed(self):
        h = hyperphone.page(6.0, 8.8, [(6.4, "<i>hi</i>"), (7.2, "are u mad?")], "Lavender", "#b48cff", "Tuesday")
        self.assertIn('data-duration="2.800"', h)
        self.assertIn("&lt;i&gt;hi&lt;/i&gt;", h)
        self.assertNotIn("<i>hi", h)
        self.assertIn('tl.fromTo("#c0"', h)
        self.assertIn(", 0.400);", h)                       # the first text arrives 0.4 s into the stretch
        self.assertIn('tl.to("#c0", {y: ', h)               # pushed down when the second one comes

    def test_filters_shift_and_chain(self):
        f = hyperphone.filters([{"a": 1.0, "b": 2.0, "frames": "a"}, {"a": 5.0, "b": 6.0, "frames": "b"}],
                               3, 216, 384, "[ph]", "[out]")
        self.assertIn("[3:v]", f[0])
        self.assertIn("[4:v]", f[2])
        self.assertIn("setpts=PTS+5.000/TB", f[2])
        self.assertEqual(f[-1], "[hfo1]null[out]")


class PhoneLinesSkip(unittest.TestCase):
    def test_hyperframes_stretch_not_drawn_twice(self):
        shots = [{"line": "a", "phone": "lock", "texts": ["hello??"]}, {"line": "b", "phone": ""}]
        timing = {"fps": 12, "shots": [{"f0": 1, "n": 36}, {"f0": 37, "n": 24}]}
        ep = {"character": {"name": "Lavender"}}
        old = run_episode.phone_lines(ep, shots, timing, [216, 384], "Arial")
        self.assertTrue(any("hello??" in ln for ln in old))
        ep["_phone_hf"] = [{"a": 0.0, "b": 3.0, "frames": "x"}]
        self.assertEqual(run_episode.phone_lines(ep, shots, timing, [216, 384], "Arial"), [])


class ExplosionSheet(unittest.TestCase):
    def test_sheet_matches_its_numbers(self):
        import blender_events as E
        path, cols, rows, frames, fw, fh, pivot = E.SPRITE
        data = (ROOT / path).read_bytes()[:24]
        w, h = struct.unpack(">II", data[16:24])
        self.assertEqual((w, h), (cols * fw, rows * fh))
        self.assertLessEqual(frames, cols * rows)
        self.assertLess(pivot, fh)
        self.assertTrue((ROOT / "assets/fx_sprites/LICENSE-pixelfx.txt").exists())


if __name__ == "__main__":
    unittest.main()
