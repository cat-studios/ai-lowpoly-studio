"""The check fixes what it finds (2026-12-15): flagged shots get a straight-on camera in one redo pass."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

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

    def test_a_camera_by_hand_is_left_alone_and_the_check_says_so(self):
        ep = {"shots": [{"camera": "side", "hand": {"v": 1, "camera": {"from": {"pos": [0, -2, 1], "look": [0, 0, 1]}}}}, {"camera": "side"}]}
        self.assertEqual(review.fix_plan(ep, [{"kind": "hidden", "shots": [1, 2]}]), {1: "medium"})
        found = lambda ep, t, b, f, o, out, log: review._issue(out, "warn", "She isn't seen", [1, 2], kind="hidden")        # noqa: E731
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(review, "picture_issues", found):
            out = review.check(ep, {}, Path(tmp), Path(tmp) / "a.mp4", {}, log=lambda m: None)
        self.assertIn("She isn't seen (camera by hand in shot 1: not changed)", [i["what"] for i in out])

    def test_somebody_the_camera_should_follow_was_not_there(self):
        out = []
        review.hand_issues({"shots": [{}, None, {"camera_lost": "tom"}]}, out)
        self.assertEqual([(i["shots"], i["what"][:25]) for i in out], [([3], "Tom isn't in this shot, s")])

    def test_nothing_to_fix(self):
        self.assertEqual(review.fix_plan({"shots": [{}]}, [{"kind": "held", "shots": [1]}]), {})


if __name__ == "__main__":
    unittest.main()
