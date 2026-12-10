"""What a cutaway shows (run_episode.resolve_cutaways) - from the Top 5 test video, where "a speeding car zooming by"
became a thing called "car_by".  python -m unittest discover tests"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import propgen as P  # noqa: E402
import run_episode as R  # noqa: E402


def subject(text):
    ep = {"shots": [{"line": text + " yes", "cutaway": text}], "cast": {}}
    R.resolve_cutaways(ep, log=lambda m: None)
    return list(ep["cast"])


class Subjects(unittest.TestCase):
    def test_describing_words_are_not_the_thing(self):
        self.assertEqual(subject("a speeding car zooming by"), ["car"])
        self.assertEqual(subject("a running cheetah"), ["cheetah"])
        self.assertEqual(subject("a cheetah running"), ["cheetah"])

    def test_ing_nouns_stay(self):
        self.assertEqual(subject("a tall building"), ["building"])   # describing words live in its looks
        self.assertEqual(subject("a diamond ring sparkling"), ["diamond_ring"])

    def test_a_cast_entry_of_that_name_is_reused(self):
        ep = {"shots": [{"line": "a rubber band snaps", "cutaway": "a stretched rubber band"}],
              "cast": {"rubber_band": {"type": "thing", "looks": "red", "model_id": "x"}}}
        R.resolve_cutaways(ep, log=lambda m: None)
        self.assertEqual(list(ep["cast"]), ["rubber_band"])          # a card's swap isn't lost to rubber_band2


class WeakCutaways(unittest.TestCase):
    def test_a_bit_off_is_shown_a_clear_fail_is_not(self):
        ep = {"shots": [{"cutaway": "cheetah", "events": [{"who": "cheetah", "cutaway": True}]},
                        {"cutaway": "blob", "events": [{"who": "blob", "cutaway": True}]}],
              "cast": {"cheetah": {"type": "thing", "def": {"checked": False, "look_score": 4}},
                       "blob": {"type": "thing", "def": {"checked": False, "look_score": 2}}}}
        R.drop_weak_cutaways(ep, log=lambda m: None)
        self.assertTrue(ep["shots"][0].get("events"))              # 4/10 "missing spots": shown (the user's choice)
        self.assertFalse(ep["shots"][1].get("events"))             # 2/10: not the thing at all


class CheckVersion(unittest.TestCase):
    def test_props_checked_before_the_fix_are_checked_again(self):
        self.assertGreaterEqual(P.CHECK_V, 2)
        self.assertLess({"checked": True}.get("check_v", 1), P.CHECK_V)


if __name__ == "__main__":
    unittest.main()
