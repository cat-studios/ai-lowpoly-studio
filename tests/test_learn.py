"""🧠 Learning from the numbers (pipeline/learn.py) - made-up Stats rows, nothing read from disk."""
import random
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import learn  # noqa: E402
import autopick  # noqa: E402


def row(kind, views, hook="question", likes=0, secs=40):
    return {"template": kind, "views": views, "likes": likes, "hook_style": hook, "seconds": secs}


# top_five does far better than what_if, on every video
ROWS = [row("top_five", 5000 + i * 100, likes=300) for i in range(5)] + \
       [row("what_if", 100 + i * 10, hook="number") for i in range(5)] + [{"template": "what_if"}]  # no numbers
CFG = {"on": True, "explore": 0, "min_videos": 6}


class Scores(unittest.TestCase):
    def test_ranks_and_lifts(self):
        self.assertEqual(learn._ranks([1, None, 3, 3]), [0.0, None, 0.75, 0.75])
        lf, n = learn.lifts(ROWS)
        self.assertEqual(n, 10)                      # the row without views doesn't count
        self.assertGreater(lf["kind"]["top_five"]["lift"], 1.2)
        self.assertLess(lf["kind"]["what_if"]["lift"], 0.8)
        self.assertEqual(lf["kind"]["top_five"]["videos"], 5)

    def test_few_videos_stay_near_average(self):
        lf, _ = learn.lifts([row("guess_what", 9000), row("what_if", 10)])
        self.assertLess(abs(lf["kind"]["guess_what"]["lift"] - 1), 0.4)   # one video, shrunk by PRIOR

    def test_unrecorded_traits_left_out(self):
        lf, _ = learn.lifts([dict(row("what_if", 5), hook_style=None)])
        self.assertNotIn("?", lf["hook_style"])


class Choosing(unittest.TestCase):
    def test_not_active_below_min_videos(self):
        with mock.patch.object(learn, "cfg", return_value=dict(CFG, min_videos=20)):
            m = learn.model(ROWS)
            self.assertFalse(m[2])
            self.assertEqual(learn.rank("kind", ["what_if", "top_five"], m=m), ["what_if", "top_five"])
            self.assertEqual(learn.choose("kind", ["a", "b"], fallback=lambda o: "b", m=m), "b")

    def test_rank_and_choose_lean_to_winners(self):
        with mock.patch.object(learn, "cfg", return_value=CFG):
            m = learn.model(ROWS)
            self.assertTrue(m[2])
            self.assertEqual(learn.rank("kind", ["what_if", "myth_or_fact", "top_five"], m=m),
                             ["top_five", "myth_or_fact", "what_if"])   # no numbers = 1.0, in the middle
            rng = random.Random(1)
            picks = [learn.choose("kind", ["what_if", "top_five"], rng=rng, m=m) for _ in range(300)]
            self.assertGreater(picks.count("top_five"), 200)

    def test_explore_always_is_plain(self):
        with mock.patch.object(learn, "cfg", return_value=dict(CFG, explore=100)):
            m = learn.model(ROWS)
            self.assertEqual(learn.choose("kind", ["what_if", "top_five"], fallback=lambda o: "what_if", m=m), "what_if")

    def test_off_switch(self):
        with mock.patch.object(learn, "cfg", return_value=dict(CFG, on=False)):
            self.assertFalse(learn.model(ROWS)[2])
            self.assertFalse(learn.report(ROWS)["active"])

    def test_report(self):
        with mock.patch.object(learn, "cfg", return_value=CFG):
            r = learn.report(ROWS)
        self.assertEqual(r["videos"], 10)
        kind = next(d for d in r["dims"] if d["dim"] == "kind")
        self.assertEqual(kind["values"][0]["value"], "top_five")


class AutoPick(unittest.TestCase):
    def test_ranked_kinds_uses_the_numbers(self):
        with mock.patch.object(learn, "cfg", return_value=CFG), \
                mock.patch.object(learn, "model", return_value=learn.lifts(ROWS) + (True,)):
            order = autopick.ranked_kinds(["what_if", "top_five"], [], rng=random.Random(0))
        self.assertEqual(order[0], "top_five")

    def test_ranked_kinds_variety_without_numbers(self):
        with mock.patch.object(learn, "model", return_value=({}, 0, False)):
            order = autopick.ranked_kinds(["what_if", "top_five"], ["top_five"], rng=random.Random(0))
        self.assertEqual(order[0], "what_if")          # least used lately first


if __name__ == "__main__":
    unittest.main()
