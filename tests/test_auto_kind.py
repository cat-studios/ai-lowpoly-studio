"""✨ Auto kind of video from the title, and each kind's home places (2026-12-10)."""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import autodirect  # noqa: E402
import autopick  # noqa: E402
import templates  # noqa: E402


class AutoKind(unittest.TestCase):
    def test_rules(self):
        for title, kind in [("Top 5 weirdest animals", "top_five"), ("Is it true goldfish forget everything?", "myth_or_fact"),
                            ("POV: you're a cat", "pov"), ("Cats or dogs?", "this_or_that"),
                            ("How does a toilet work?", "how_it_works"), ("What if cats ruled the world?", "what_if"),
                            ("Why is the sky blue?", "quick_facts"), ("Guess this animal", "guess_what")]:
            self.assertEqual(autopick.kind_for_title(title)[0], kind, title)

    def test_co_star_kinds_only_with_a_co_star(self):
        self.assertEqual(autopick.kind_for_title("Our first date")[0] in templates.TEMPLATES, True)
        self.assertNotEqual(autopick.kind_for_title("Our first date")[0], "couch_date")
        self.assertEqual(autopick.kind_for_title("Our first date", co_stars=True)[0], "couch_date")
        self.assertEqual(autopick.kind_for_title("Why is the sky blue?", co_stars=True)[0], "conversation")

    def test_ai_only_without_a_rule_and_only_general_kinds(self):
        with mock.patch("llm.chat_json", return_value={"kinds": ["couch_date", "deep_theory"]}) as ai:
            self.assertEqual(autopick.kind_for_title("Bananas", ollama={"url": "x", "model": "m"})[0], "deep_theory")
            autopick.kind_for_title("Top 5 bananas", ollama={"url": "x", "model": "m"})
            self.assertEqual(ai.call_count, 1)
        with mock.patch("llm.chat_json", side_effect=ConnectionError):
            self.assertIn(autopick.kind_for_title("Bananas", ollama={"url": "x", "model": "m"})[0], autopick.GENERAL_KINDS)


class Homes(unittest.TestCase):
    def test_auto_set_uses_a_home(self):
        sid, _ = autodirect.auto_set("Top 5 weirdest animals", template="top_five")
        self.assertIn(sid, templates.HOMES["top_five"])

    def test_least_used_home_first(self):
        with mock.patch("direct_places.recent_sets", return_value=["r_lab", "r_lab", "r_classroom"]):
            self.assertEqual(autodirect.auto_set("Why?", template="quick_facts")[0], "r_museum")


if __name__ == "__main__":
    unittest.main()
