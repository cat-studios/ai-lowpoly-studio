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


if __name__ == "__main__":
    unittest.main()
