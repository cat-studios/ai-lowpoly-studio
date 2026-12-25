"""Ten method videos (2026-12-25): a guest who talks was half a body at the frame's edge, and a house's cutaway was black (it
stood over the desk lamp that follows her) and filmed as a door. The parts that don't need Blender."""
import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
sys.path.insert(0, str(ROOT / "tests"))
import blender_lights as BL  # noqa: E402
from test_co_star_enters import Vec, blender  # noqa: E402


class Lamp(unittest.TestCase):
    HOUSE, MUG = {"r": 2.2, "h": 2.25}, {"r": 0.1, "h": 0.2}

    def test_in_front_of_a_house_and_as_much_brighter(self):
        for _kind, _col, watts, off, _cone in BL.PRACTICALS["lamp"]:
            at, power = BL.clear_of(off, watts, self.HOUSE)
            far = math.hypot(*at[:2])
            self.assertGreater(far, self.HOUSE["r"])                      # not inside it
            self.assertLess(at[1], 0)                                      # on the camera's side
            self.assertEqual(at[0] > 0, off[0] > 0)
            self.assertAlmostEqual(power / far ** 2, watts / math.hypot(*off[:2]) ** 2)

    def test_small_things_and_high_lights_stay_as_they_were(self):
        self.assertTrue(all(BL.clear_of(x[3], x[2], self.MUG) is None for x in BL.PRACTICALS["lamp"]))
        self.assertIsNone(BL.clear_of(BL.PRACTICALS["stage"][0][3], 1600.0, self.HOUSE))


class Frame(unittest.TestCase):
    HER, OFF = Vec((0, 0, 0)), Vec((0, -3, 1.35))

    def setUp(self):
        self.b = blender({"camera": "medium"})

    def test_half_a_body_at_the_edge(self):
        cut = lambda x, **k: self.b["cut_off"](Vec((x, -0.3, 0)), self.HER, self.OFF, 30, **k)      # noqa: E731
        self.assertTrue(cut(-0.95))                                        # Mom, in the telescope video
        self.assertFalse(cut(0.4))
        self.assertFalse(cut(3.0))                                         # not in the picture at all
        self.assertTrue(cut(1.35, turns=(0.0, 0.3, -0.3)))                 # an orbit comes round to them

    def test_framed_together_nobody_is_cut(self):
        mom = Vec((-0.95, -0.3, 0))
        mid, off = self.b["frame_all"](self.OFF, 30, [self.HER, mom])
        for q in (self.HER, mom):
            self.assertFalse(self.b["cut_off"](q, mid, off, 30))

    def test_a_third_one_is_taken_in_or_left_out(self):
        clerk, mom, far = Vec((-1.2, -0.3, 0)), Vec((1.0, 0.2, 0)), Vec((6.0, 0, 0))      # the clerk comes on, Mom stands there
        view = lambda ps: self.b["frame_all"](self.OFF, 30, ps)      # noqa: E731
        pts = self.b["whole_too"]([self.HER, clerk], [clerk, mom, far], view, 30)
        self.assertTrue(self.b["cut_off"](mom, *view([self.HER, clerk]), 30))
        self.assertEqual(pts, [self.HER, clerk, mom])
        self.assertFalse(any(self.b["cut_off"](q, *view(pts), 30) for q in pts))

    def test_a_fixed_aim_only_for_who_stays_put(self):
        still = lambda *at: self.b["keeps_still"](dict(enumerate(map(Vec, at))), 0, len(at) - 1)      # noqa: E731
        self.assertTrue(still((1, 1, 0), (1.05, 1, 0.1), (1, 1, 0)))
        self.assertFalse(still((0, 0, 0.8), (0, 0, 0.8)))                          # she floats
        self.assertFalse(still((0, 0, 0), (0, 0, 0.4), (0, 0, 0)))                 # jumps, back on the floor at both ends
        self.assertFalse(still((0, 0, 0), (1.2, 0, 0)))                            # walks


if __name__ == "__main__":
    unittest.main()
