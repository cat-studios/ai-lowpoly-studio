"""No floor camera under a raised knee, and the faces Story mode's writer may use (2027-01-01). python -m unittest discover tests"""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "web"), str(ROOT / "pipeline")]
import autodirect as A      # noqa: E402
import llm_writer as W      # noqa: E402


class RaisedLegs(unittest.TestCase):
    def test_no_floor_camera_under_a_raised_knee(self):
        src = (ROOT / "pipeline" / "blender_build.py").read_text(encoding="utf-8")
        high = set(re.findall(r'"(\w+)"', "".join(re.search(rf"^{name} = {{(.*?)}}", src, re.S | re.M)[1] for name in ("OFF_GROUND", "LEGS_UP"))))
        self.assertLessEqual({"march", "tantrum", "rawr", "pom_poms", "karate_chop", "surf", "airplane", "tightrope", "ride_horse", "gorilla",
                              "lift_weights", "throw", "squat", "climb", "yoga_tree", "bunny_hop", "kick", "jump"}, high)
        self.assertIn('shot.get("action") in {"sit", *LEGS_UP}', src)


class Faces(unittest.TestCase):
    def test_wink_and_eyeroll_are_offered(self):
        for face in ("wink", "eyeroll"):
            self.assertIn(face, W.STORY_WORDS)
            self.assertIn(face, W.METHOD_WORDS)
            shots = A.direct(f"Okay.\n[{face}] Sure you did.", "park", title="t", beat_words=0, simple=True)["shots"]
            self.assertEqual(shots[1]["expression"], face)


if __name__ == "__main__":
    unittest.main()
