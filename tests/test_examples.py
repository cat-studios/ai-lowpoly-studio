"""Example scripts for the writer + 4 drafts judged in pairs (2026-12-15)."""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import examples  # noqa: E402
import llm_writer  # noqa: E402

LIST = [{"id": "bees", "kind": "top_five", "title": "What 5 things do bees make?", "script": "Number 5: honey."},
        {"id": "catnip", "kind": "what_if", "title": "What if a catgirl got catnip?", "script": "One sniff."},
        {"id": "duo", "kind": "couch_date", "title": "Fireflies are stars", "script": "Hi.\n{co}: Stars don't buzz."}]


class Pick(unittest.TestCase):
    def test_same_kind_first_and_co_star_examples_only_with_one(self):
        with mock.patch.object(examples, "load", return_value=LIST):
            self.assertEqual([e["id"] for e in examples.pick("top_five", "5 facts about ants")], ["bees", "catnip"])
            self.assertEqual([e["id"] for e in examples.pick("couch_date", "x", co_star=True)], ["duo"])
            self.assertIn("Rosie: Stars", examples.note("couch_date", "x", "Rosie"))
            self.assertEqual(examples.note("couch_date", "x", ""), examples.note("couch_date", "x"))

    def test_save_cleans_and_makes_ids_unique(self):
        with mock.patch("settings.write_json") as w:
            out = examples.save([{"title": "A b", "script": "x"}, {"title": "A b", "script": "y"}, {"script": " "}])
        self.assertEqual([e["id"] for e in out], ["a_b", "a_b_2"])
        w.assert_called_once()


class Judge(unittest.TestCase):
    def test_knock_out_keeps_the_winners(self):
        drafts = [["a"] * 6, ["b"] * 6, ["c"] * 6, ["d"] * 6]
        picks = iter([1, 0, 1])                 # b beats a, c beats d, then c beats b
        with mock.patch.object(llm_writer, "judge_pair", side_effect=lambda *a, **k: next(picks)):
            self.assertEqual(llm_writer.best_draft("u", "m", "t", drafts, 6, log=lambda *_: None), ["c"] * 6)

    def test_short_drafts_never_win(self):
        with mock.patch.object(llm_writer, "judge_pair", return_value=0):
            self.assertEqual(llm_writer.best_draft("u", "m", "t", [["a"], ["b"] * 6], 6, log=lambda *_: None), ["b"] * 6)


if __name__ == "__main__":
    unittest.main()
