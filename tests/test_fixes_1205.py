"""2026-12-05 round: cutaways moved to the line that names them, the picture check skips other speakers' shots,
no POV camera on a co-star's planned line, the feature test list."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))

import feature_tests  # noqa: E402
import review  # noqa: E402
import run_episode  # noqa: E402
import visual_plan  # noqa: E402


class Cutaways(unittest.TestCase):
    def test_moved_to_the_line_that_says_it(self):
        ep = {"shots": [{"line": "New York is 74 dB,", "beat_group": 0, "cutaway": "Tokyo"},
                        {"line": "and louder!", "beat_group": 0},
                        {"line": "But Tokyo is even louder.", "beat_group": 1}]}
        run_episode.relocate_cutaways(ep, log=lambda m: 0)
        self.assertNotIn("cutaway", ep["shots"][0])
        self.assertEqual(ep["shots"][2]["cutaway"], "Tokyo")

    def test_kept_when_its_line_says_it(self):
        ep = {"shots": [{"line": "Look, a rubber", "beat_group": 0}, {"line": "duck!", "beat_group": 0,
                                                                     "cutaway": "a rubber duck"}]}
        run_episode.relocate_cutaways(ep, log=lambda m: 0)
        self.assertEqual(ep["shots"][1]["cutaway"], "a rubber duck")

    def test_too_far_stays_put(self):
        ep = {"shots": [{"line": f"line {k}", "beat_group": k} for k in range(5)]}
        ep["shots"][0]["cutaway"] = "a whale"
        ep["shots"][4]["line"] = "a whale"
        run_episode.relocate_cutaways(ep, log=lambda m: 0)
        self.assertEqual(ep["shots"][0]["cutaway"], "a whale")


class Check(unittest.TestCase):
    def test_other_speakers_shots_skipped(self):
        ep = {"character": {"id": "catgirl"}}
        self.assertTrue(review.shows_her({}, ep))
        self.assertTrue(review.shows_her({"speaker": "main"}, ep))
        self.assertFalse(review.shows_her({"speaker": "business_man"}, ep))
        self.assertTrue(review.shows_her({"speaker": "business_man", "both": True}, ep))


class Plan(unittest.TestCase):
    def test_no_pov_on_a_co_stars_line(self):
        out = visual_plan.apply(["ratboy: Oceans rush to the poles."], [{"say": "x"}], [{"shot": "pov"}],
                                log=lambda m: 0)
        self.assertNotIn("pov", out[0])


class FeatureTests(unittest.TestCase):
    def test_every_test_is_complete(self):
        for name, t in feature_tests.TESTS.items():
            for k in ("title", "template", "set", "look", "script"):
                self.assertTrue(t.get(k), (name, k))
            self.assertEqual(t.get("co_star", False), feature_tests.CO in t["script"], name)


if __name__ == "__main__":
    unittest.main()
