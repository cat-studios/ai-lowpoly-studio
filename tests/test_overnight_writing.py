"""Fixes from the overnight auto-made videos (2026-12-11): ideas keep their kind, her lines in the first person, the
fix chain only for story kinds, no copied placeholders.  python -m unittest discover tests"""
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import llm_lines  # noqa: E402
import llm_writer  # noqa: E402
import randomvid  # noqa: E402
import templates  # noqa: E402


class OvernightWriting(unittest.TestCase):
    def test_an_idea_keeps_its_kind(self):
        it = randomvid.item(random.Random(1), ["what_if"], {"topic": "countries", "template": "top_five"})
        self.assertEqual(it["template"], "top_five")
        it = randomvid.item(random.Random(1), ["what_if"], {"topic": "x", "template": "conversation"})
        self.assertEqual(it["template"], "what_if")             # no co-star in a random video

    def test_her_third_person_lines_are_found_and_cost_points(self):
        lines = ["[wide] So she invented a sled!", "Mom: She is fine.", "I love it.", "[do:x] the catgirl balanced"]
        self.assertEqual(llm_writer.third_person_lines(lines), [0, 3])
        self.assertLess(llm_writer.score_script(lines, 0, "sled"),
                        llm_writer.score_script(["[wide] So I invented a sled!"] + lines[1:3] + ["I balanced"], 0, "sled"))

    def test_she_as_the_subject_becomes_i(self):
        self.assertEqual(llm_writer.first_person(["[shrug] She stopped to grab her shoes.", "So she pushes it.",
                                                  "Then she's really done.", "Mom says she is fine.", "Mom: So she runs."]),
                         ["[shrug] I stopped to grab my shoes.", "So I push it.", "Then I'm really done.",
                          "Mom says she is fine.", "Mom: So she runs."])

    def test_the_chain_only_for_story_kinds(self):
        self.assertEqual(templates.wants_game("what_if"), "chain")
        self.assertIs(templates.wants_game("conversation"), True)
        self.assertIs(templates.wants_game("top_five"), False)
        self.assertIn("the chain", llm_writer.game_rule(6, chain=True))
        self.assertNotIn("the chain", llm_writer.game_rule(6))
        self.assertNotIn("<fix", llm_writer.game_rule(6, chain=True))

    def test_placeholder_lines_go(self):
        out, bad = llm_lines.tidy_writer_lines(["Hi there friend!", "[pov] <fix 1> and <fix 2>, and now it's here.",
                                                "Bye now!"], {"name": "Lavender"})
        self.assertEqual(out, ["Hi there friend!", "Bye now!"])


if __name__ == "__main__":
    unittest.main()
