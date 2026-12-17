"""The check fixes what it finds (2026-12-15): flagged shots get a straight-on camera in one redo pass."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import review  # noqa: E402


class FixPlan(unittest.TestCase):
    def test_hidden_and_empty_shots(self):
        ep = {"shots": [{"camera": "side"}, {"camera": "medium"}, {"camera": "high"}, {"camera": "waist"}]}
        issues = [{"kind": "hidden", "shots": [1, 2]}, {"kind": "empty", "shots": [3, 4]},
                  {"kind": "pace", "shots": [1]}]
        self.assertEqual(review.fix_plan(ep, issues), {0: "medium", 1: "waist", 2: "waist", 3: "closeup"})

    def test_a_co_star_walking_in_keeps_its_camera(self):
        ep = {"shots": [{"camera": "medium", "arrive": ["rosie"]}]}
        self.assertEqual(review.fix_plan(ep, [{"kind": "hidden", "shots": [1]}]), {})

    def test_nothing_to_fix(self):
        self.assertEqual(review.fix_plan({"shots": [{}]}, [{"kind": "held", "shots": [1]}]), {})


if __name__ == "__main__":
    unittest.main()
