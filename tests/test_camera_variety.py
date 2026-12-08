"""Line-start camera variety (direct_story.steady_cameras, 2026-12-08: a stomach video was ~20 near-identical
straight-on shots)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipeline"))
import direct_story as D  # noqa: E402


def lines(n, cam="medium"):
    return [{"line": "one two three four five six", "camera": cam, "action": "idle", "beat_group": i}
            for i in range(n)]


class CameraVariety(unittest.TestCase):
    def test_a_real_angle_every_few_lines(self):
        shots = lines(9)
        D.steady_cameras(shots)
        cams = [s["camera"] for s in shots]
        self.assertEqual(cams[0], "waist")                      # the hook line keeps its framing
        at = [k for k, c in enumerate(cams) if c in D.ANGLES]
        self.assertEqual(at, list(range(1, 9, D.ANGLE_EVERY)))   # right after the hook, then every ANGLE_EVERY lines
        self.assertIn("wide", cams)
        self.assertIn("low", cams)

    def test_no_two_lines_open_the_same(self):
        shots = lines(8)
        D.steady_cameras(shots)
        cams = [s["camera"] for s in shots]
        self.assertTrue(all(a != b for a, b in zip(cams, cams[1:])), cams)


if __name__ == "__main__":
    unittest.main()
