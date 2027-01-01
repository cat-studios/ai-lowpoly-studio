"""No camera looks up a skirt: blender_hems' limit, and the studio's own cameras against it (no Blender).
python -m unittest discover tests"""
import ast
import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
import blender_hems as H  # noqa: E402

SRC = (ROOT / "pipeline" / "blender_build.py").read_text(encoding="utf-8")
CAMS = next(ast.literal_eval(n.value) for n in ast.parse(SRC).body if isinstance(n, ast.Assign) and ast.unparse(n.targets[0]) == "CAMS")
SCALES = (0.6, 0.72, 0.9, 1.0, 1.3)       # the base models' own, then others: small and tall guests, models in metres


def up(at, hem):
    """Degrees a camera at `at` looks up at a hem that stands out NEAR towards it."""
    return math.degrees(math.atan2(hem[2] - at[2], max(0.05, math.hypot(at[0] - hem[0], at[1] - hem[1]) - H.NEAR)))


def too_steep(cams):
    return {(c, s) for c, (off, _, _) in cams.items() for s in SCALES if up([x * s for x in off], (0, 0, H.HIGHEST * s)) > H.TILT_DEG}


class Limit(unittest.TestCase):
    def test_no_camera_looks_up_at_the_hem_of_somebody_standing(self):
        self.assertEqual(too_steep(CAMS), set())

    def test_the_cameras_before_did(self):
        was = {"low": ((0.8, -2.8, 0.35), "head", 22), "worm": ((0.35, -3.2, 0.4), "head", 26)}
        self.assertEqual(too_steep(was), {(c, s) for c in was for s in SCALES})

    def test_low_cameras_are_still_low(self):
        for c in ("low", "worm"):
            self.assertLess(CAMS[c][0][2], 0.8)            # below her hem, far below her face

    def test_least_is_exactly_the_limit(self):
        for x, y in ((0.8, -2.8), (0, 1.5), (4, 3)):
            at = [x, y, 0]
            at[2] = H.least(at, (0.3, 0.1, 0.9))
            self.assertAlmostEqual(up(at, (0.3, 0.1, 0.9)), H.TILT_DEG)


class Floor(unittest.TestCase):
    HEM = (0.0, 0.0, 0.8)

    def test_one_height_for_the_whole_shot(self):
        path = [(0, -2.7 + k * 0.1, 0.3) for k in range(9)]
        low = H.floor(path, [[self.HEM]] * 9, [1.4] * 9)
        self.assertEqual(len(set(low)), 1)
        self.assertAlmostEqual(max(up((*p[:2], z), self.HEM) for p, z in zip(path, low)), H.TILT_DEG)      # as little as needed: the nearest frame

    def test_the_highest_hem_counts(self):
        path, other = [(0, -2, 0.3)], (0.8, 0, 1.0)
        self.assertEqual(H.floor(path, [[self.HEM, other]], [1.4]), H.floor(path, [[other]], [1.4]))

    def test_never_above_what_it_looks_at(self):
        path = [(0, -2, 0.3)] * 3
        low = H.floor(path, [[self.HEM], [self.HEM], [(0, 0, 0.1)]], [1.4, 1.0, 0.2])     # she falls: it goes down with her
        self.assertEqual(low, [H.least(path[0], self.HEM)] * 2 + [0.2])
        self.assertEqual(H.floor(path[:1], [[(0, 0, 9.0)]], [1.4]), [1.4])                # somebody up in the air

    def test_nobody_in_the_picture(self):
        self.assertEqual(H.floor([(0, -2, 0.3)], [[]], [1.4]), [-math.inf])


class InTheBuild(unittest.TestCase):
    def test_after_the_last_camera_and_before_what_goes_by_it(self):
        self.assertEqual(SRC.count("blender_hems.lift("), 1)
        self.assertLess(SRC.rindex("SHOT_CAMS.append("), SRC.index("blender_hems.lift("))
        self.assertLess(SRC.index("blender_hems.lift("), SRC.index("blender_fx.build("))


if __name__ == "__main__":
    unittest.main()
