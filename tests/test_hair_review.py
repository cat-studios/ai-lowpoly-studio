"""Fixes from production's "What happens if you don't wash your hair for a month?" (2026-12-06).
python -m unittest discover tests"""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
import autodirect  # noqa: E402
import igreply  # noqa: E402
import llm_lines  # noqa: E402
import visual_plan as V  # noqa: E402


class Keyword(unittest.TestCase):
    def test_a_thing_from_the_title(self):
        self.assertEqual(igreply.pick_word("What happens if you don't wash your hair for a month?"), "HAIR")
        self.assertEqual(igreply.pick_word("What is inside a volcano?"), "VOLCANO")
        self.assertEqual(igreply.pick_word("How heavy is a cloud?"), "CLOUD")

    def test_the_text_gift_reads_well(self):
        self.assertNotIn("send you it", igreply.cta_line({"word": "HAIR", "gift": "text"}))


class Headings(unittest.TestCase):
    def test_said_not_cast(self):
        self.assertEqual(llm_lines.fix_label("Recap: Oil, bugs, flakes."), "Recap - Oil, bugs, flakes.")
        self.assertEqual(llm_lines.fix_label("[shrug] The real answer: it adapts."),
                         "[shrug] The real answer - it adapts.")
        self.assertEqual(llm_lines.fix_label("Mom: Wash it now!"), "Mom: Wash it now!")
        r = autodirect.direct("Hi.\nRecap: Oil, bugs, flakes.\nThe real answer: it adapts.", "cafe")
        self.assertFalse({"recap", "the_real_answer"} & set(r["cast"]))

    def test_never_a_thing(self):
        for n in ("recap", "the_real_answer", "bundle"):
            self.assertTrue(V.is_junk(n), n)


class Comparisons(unittest.TestCase):
    def test_metaphor(self):
        self.assertTrue(V.is_metaphor("Your scalp is basically a greasy factory.", "factory"))
        self.assertTrue(V.is_metaphor("Smells a bit like a bakery.", "bakery"))
        self.assertFalse(V.is_metaphor("Look at this volcano!", "volcano"))
        self.assertFalse(V.is_metaphor("I bought a lamp I like.", "lamp"))

    def test_plan_and_director_leave_it_out(self):
        out = V.apply(["Hi!", "Your scalp is basically a greasy factory."], ["Hi!", "Your scalp is a factory."],
                      [{}, {"show": "a greasy factory", "do": "points", "shot": "thing"}], log=lambda *a: None)
        self.assertNotIn("+", out[1])                   # no factory brought on
        r = autodirect.direct("Hi.\n[+factory appear object] Your scalp is basically a greasy factory.", "cafe")
        self.assertNotIn("factory", r["cast"])


class InstagramPermission(unittest.TestCase):
    def run_it(self, spec, refuse):
        import igpost
        from unittest import mock
        sent = []

        def call(path, token, body):
            sent.append(dict(body))
            if refuse(body):
                raise igpost.igreply.IgError("Instagram said no (400): Application does not have permission for this action")
            return {"id": "C1"}
        with mock.patch.object(igpost.igreply, "_json_call", side_effect=call):
            try:
                return igpost.create_container("u", "t", spec, "https://v", log=lambda *a: None), sent
            except igpost.PostError as exc:
                return str(exc), sent

    def test_cover_link_dropped_once(self):
        got, sent = self.run_it({"trial": True, "cover_url": "https://c"}, lambda b: "cover_url" in b)
        self.assertEqual(got, {"id": "C1"})
        self.assertEqual(len(sent), 2)
        self.assertIn("trial_params", sent[1])                       # still a trial reel

    def test_trial_never_posted_as_normal(self):
        got, sent = self.run_it({"trial": True, "cover_url": "https://c"}, lambda b: True)
        self.assertIn("Trial reel", got)
        self.assertTrue(all("trial_params" in b for b in sent))


if __name__ == "__main__":
    unittest.main()
