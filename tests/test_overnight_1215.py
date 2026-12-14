"""Script slips from the 2026-12-15 overnight videos. python -m unittest discover tests"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import llm  # noqa: E402
import llm_writer as W  # noqa: E402


def tidy(lines):
    return llm.tidy_writer_lines(lines, {"name": "Lavender"})[0]


class Slips(unittest.TestCase):
    def test_chat_arrow_and_past_tense_label(self):
        self.assertEqual(tidy(["Hi!", "[+pip enter] > Pip gasped: It smells like 1402!"])[-1],
                         "[+pip enter] Pip: It smells like 1402!")

    def test_glued_nya(self):
        self.assertEqual(tidy(["So I slid past that cold doornya!"]), ["So I slid past that cold door, nya!"])
        self.assertEqual(tidy(["I love Kenya, nya!"]), ["I love Kenya, nya!"])

    def test_name_verb_words(self):
        out = tidy(["Hi!", "[+barnaby enter] (that dumb dog)", "[hold: remote] Barnaby bark One, two!"])
        self.assertTrue(out[-1].endswith("Barnaby: One, two!"), out)
        self.assertNotIn("dumb dog", " ".join(out))

    def test_placeholder_line_goes(self):
        self.assertEqual(tidy(["Hi!", "[+name enter] Name: Director! the spirit shouts!"]), ["Hi!"])

    def test_others_actions_are_theirs(self):
        out = tidy(["Hi there!", "[+tiny enter] Then Tiny with a snicker and pokes my nose.", "So rude!",
                    "Tiny presses his cold snout against my ears.", "Okay, okay!"])
        self.assertEqual(out[1:], ["[+tiny enter, +tiny poke] So rude!", "[+tiny pat] Okay, okay!"])

    def test_a_line_to_her_by_name_is_someone_elses(self):
        out = tidy(["Hi!", "Lavender, did you just turn the kitchen into a server?",
                    "[+mailman enter] Mailman: Just dropping off gigabytes!"])
        self.assertEqual(out[1], "[+mailman enter] Mailman: Lavender, did you just turn the kitchen into a server?")
        self.assertEqual(tidy(["Lavender, you can do this!"]), ["You can do this!"])     # nobody else: not her name

    def test_film_page_only_for_a_name(self):
        self.assertFalse(W.named_in_title("Retro (2025 film)", "Why do screens change to match retro moods?"))
        self.assertTrue(W.named_in_title("John Lennon", "What if John Lennon never existed?"))


if __name__ == "__main__":
    unittest.main()
