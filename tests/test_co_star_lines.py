"""A co-star's lines keep their name: the plan names who says each beat, and a draft that dropped the labels gets
them back (the puppygirl video, 2026-12-03: Lavender said all 13 lines)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import llm_lines  # noqa: E402
import llm_writer  # noqa: E402

PUP = [{"name": "puppygirl"}]
BEATS = ["Lavender: What if we made out forever, nya?",
         "puppygirl: Forever? Like, forever and ever?",
         "Lavender: Forever and ever and ever and ever!",
         "puppygirl: Then the whole world would smell like us."]
DRAFT = ["What if we made out forever, nya?",
         "Forever? Like, forever and ever?",
         "Forever and ever and ever and ever!",
         "Then the whole world would smell like us."]


class CoStarLines(unittest.TestCase):
    def test_same_count_line_by_line(self):
        out = llm_writer.carry_speakers(DRAFT, BEATS, PUP)
        self.assertEqual(out[0], DRAFT[0])
        self.assertEqual(out[1], "puppygirl: Forever? Like, forever and ever?")
        self.assertEqual(out[3], "puppygirl: Then the whole world would smell like us.")

    def test_own_label_and_brackets_kept(self):
        out = llm_writer.carry_speakers(["Lavender: hi there", "[happy] Forever? Like, forever and ever?",
                                         "x", "y"], BEATS, PUP)
        self.assertEqual(out[0], "Lavender: hi there")
        self.assertEqual(out[1], "[happy] puppygirl: Forever? Like, forever and ever?")

    def test_other_count_by_words(self):
        out = llm_writer.carry_speakers(["Wait, what?", "The whole world would smell like us!"], BEATS, PUP)
        self.assertEqual(out, ["Wait, what?", "puppygirl: The whole world would smell like us!"])

    def test_no_co_star_or_plan(self):
        self.assertEqual(llm_writer.carry_speakers(DRAFT, BEATS, []), DRAFT)
        self.assertEqual(llm_writer.carry_speakers(DRAFT, [], PUP), DRAFT)

    def test_prompt_names_both(self):
        s = llm_lines.writer_system("t", others=PUP)
        self.assertIn("talk to EACH OTHER", s)
        self.assertNotIn("ONE animated character", s)
        self.assertIn("ONE animated character", llm_lines.writer_system("t"))


if __name__ == "__main__":
    unittest.main()
