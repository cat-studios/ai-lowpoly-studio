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
ROWS = [row("top_five", 5000 + i * 100, likes=300) for i in range(8)] + \
       [row("what_if", 100 + i * 10, hook="number") for i in range(8)] + [{"template": "what_if"}]  # no numbers
CFG = {"on": True, "explore": 0, "min_videos": 6}


class Scores(unittest.TestCase):
    def test_lifts(self):
        lf, n = learn.lifts(ROWS)
        self.assertEqual(n, 16)                      # the row without views doesn't count
        self.assertGreater(lf["kind"]["top_five"]["lift"], 1.2)
        self.assertLess(lf["kind"]["what_if"]["lift"], 0.8)
        self.assertEqual(lf["kind"]["top_five"]["videos"], 8)

    def test_few_videos_stay_near_average(self):
        lf, _ = learn.lifts([row("guess_what", 900), row("what_if", 100)])
        self.assertLess(abs(lf["kind"]["guess_what"]["lift"] - 1), 0.4)   # one video, shrunk by PRIOR

    def test_unrecorded_traits_left_out(self):
        lf, _ = learn.lifts([dict(row("what_if", 5), hook_style=None)])
        self.assertNotIn("?", lf["hook_style"])


    def test_gameplay_videos_teach_nothing(self):
        game = [row("gameplay", 90000, secs=60) for _ in range(9)]
        self.assertEqual(learn.lifts(ROWS + game), learn.lifts(ROWS))
        young = dict(row("gameplay", 5), published="2026-12-25T10:00:00+00:00", updated=1798200000)
        with mock.patch.object(learn, "cfg", return_value=CFG):
            self.assertEqual(learn.report(ROWS + game + [young])["waiting"], 0)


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
        self.assertEqual(r["videos"], 16)
        kind = next(d for d in r["dims"] if d["dim"] == "kind")
        self.assertEqual(kind["values"][0]["value"], "top_five")


class AutoPick(unittest.TestCase):
    def test_the_numbers_pick_the_kind(self):
        with mock.patch.object(learn, "cfg", return_value=CFG), \
                mock.patch.object(learn, "model", return_value=learn.lifts(ROWS) + (True,)):
            got = [autopick.pick_kind(["what_if", "top_five"], [], rng=random.Random(n)) for n in range(20)]
        self.assertGreater(got.count("top_five"), 10)

    def test_variety_without_numbers(self):
        with mock.patch.object(learn, "model", return_value=({}, 0, False)):
            self.assertEqual(autopick.pick_kind(["what_if", "top_five"], ["top_five"]), "what_if")


# ---- stagings (the method, sub-part F) ----
import json  # noqa: E402
import tempfile  # noqa: E402
from collections import Counter  # noqa: E402
import method  # noqa: E402
import stats  # noqa: E402
OFF = ({}, 0, False)


def srow(kind, views, staging=None):
    r = {"template": kind, "views": views, "likes": 0, "hook_style": "question", "seconds": 40}
    if staging:
        r["staging"] = staging
    return r


class Learning(unittest.TestCase):
    def test_stagings_are_a_trait(self):
        self.assertIn("staging", learn.DIMS)
        self.assertEqual(learn.traits(srow("what_if", 5))["staging"], "-")          # an old video
        rows = [srow("method", 5000 + i, "stage") for i in range(5)] + [srow("method", 10 + i, "on_location") for i in range(5)]
        lf, _ = learn.lifts(rows)
        self.assertGreater(lf["staging"]["stage"]["lift"], 1.2)
        self.assertLess(lf["staging"]["on_location"]["lift"], 0.8)

    def test_stats_rows_and_averages(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "episodes").mkdir()
            (Path(d) / "episodes" / "m.json").write_text(json.dumps({"template": "method", "staging": "stage"}), encoding="utf-8")
            (Path(d) / "episodes" / "o.json").write_text(json.dumps({"template": "pov"}), encoding="utf-8")
            with mock.patch.object(stats, "ROOT", Path(d)):
                self.assertEqual(stats.facts("m")["staging"], "stage")
                self.assertEqual(stats.facts("o")["staging"], "-")
                with mock.patch.object(stats, "load", return_value={"videos": {"m": {"views": 9}, "o": {"views": 3}}}), \
                        mock.patch.object(stats, "keyword_counts", return_value={}):
                    lf, _ = learn.lifts(stats.summary()["rows"])
        self.assertEqual(set(lf["staging"]), {"stage", "-"})

    def test_learning_picks_the_wish_only_when_on(self):
        opts = ("stage", "on_location", "face_to_face")
        rows = [srow("method", 5000 + i, "on_location") for i in range(8)] + [srow("method", 10 + i, "stage") for i in range(8)]
        with mock.patch.object(learn, "cfg", return_value={"on": True, "explore": 0, "min_videos": 6}):
            m = learn.model(rows)
        with mock.patch.object(learn, "model", return_value=m), mock.patch.object(learn, "cfg", return_value={"on": True, "explore": 0, "min_videos": 6}):
            got = Counter(autopick.next_staging([], random.Random(n)) for n in range(200))
        self.assertGreater(got["on_location"], got["stage"] * 3)
        self.assertNotIn("together", got)
        with mock.patch.object(learn, "model", return_value=OFF):
            self.assertEqual(autopick.next_staging(["stage", "on_location"], random.Random(1)), "face_to_face")

    def test_hand_made_staging_never_learned(self):
        with mock.patch.object(learn, "choose", side_effect=AssertionError("learning asked")):
            self.assertEqual(method.pick_staging({"stage": 4, "on_location": 1, "face_to_face": 1}, "", 1), "stage")


if __name__ == "__main__":
    unittest.main()
