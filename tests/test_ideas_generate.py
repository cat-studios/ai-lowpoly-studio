"""✨ Generate ideas (Ideas page): ideas.invent - the AI's made-up ideas, checked like trending ones.
python -m unittest discover tests"""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import ideas  # noqa: E402
import llm  # noqa: E402


class Invent(unittest.TestCase):
    def test_keeps_good_ideas_and_drops_blocked_ones(self):
        answer = {"ideas": [
            {"topic": "Why cats knead", "angle": "the kitten habit adults keep", "template": "quick_facts"},
            {"topic": "Serial killer facts", "angle": "true crime", "template": "what_if"},
            {"topic": "Moon cheese", "angle": "what if the moon was cheese", "template": "not_a_kind"},
            "junk",
        ]}
        with mock.patch.object(llm, "chat_json", return_value=answer) as chat:
            out = ideas.invent({"url": "u", "model": "m"}, 8, "cats", ["Old idea"])
        self.assertEqual([i["topic"] for i in out], ["Why cats knead", "Moon cheese"])
        self.assertEqual(out[1]["template"], "what_if")             # an unknown kind -> the classic
        self.assertTrue(all(i["source"] == "ai" for i in out))
        ask = chat.call_args[0][3]
        self.assertIn("about: cats", ask)
        self.assertIn("Old idea", ask)

    def test_a_statement_becomes_whole_ideas(self):
        import llm_writer
        answer = {"truth": "D-D fusion is real, a kitchen-sized reactor isn't.", "ideas": [
            {"title": "Could I run my car on banana peels?", "template": "how_it_works", "hook": "I put trash in my car.",
             "steps": ["Deuterium is in all water.", "Fusing it takes 100 million degrees"], "ending": "I'm taking the bus."},
            {"title": "", "hook": "no title"}, {"title": "Plain one", "steps": "not a list", "template": "nope"}, "junk"]}
        with mock.patch.object(llm, "chat_json", return_value=answer), \
                mock.patch.object(llm_writer, "research", return_value=(None, "")):
            out, truth = ideas.from_statement({"url": "u", "model": "m"}, "Mr. Fusion is possible in real life", 5)
        self.assertEqual([i["titles"] for i in out], [["Could I run my car on banana peels?"], ["Plain one"]])
        self.assertIn("Deuterium is in all water; Fusing it takes", out[0]["angle"])
        self.assertIn("I'm taking the bus.", out[0]["angle"])
        self.assertIn(truth, out[0]["angle"])                       # the writer is told what's true
        self.assertEqual(out[1]["template"], "what_if")
        db = {"ideas": []}
        self.assertEqual(ideas.add(db, out[0])["titles"], out[0]["titles"])


if __name__ == "__main__":
    unittest.main()
