"""The writer's Wikipedia lookup (llm_writer.research) keeps an article only when it's really about the title:
"Airport Mystery - A surreal encounter with a man" got Trompe-l'oeil through the one word "surreal" (2026-12-13).
python -m unittest discover tests"""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import factcheck  # noqa: E402
import llm_writer as W  # noqa: E402


class Guard(unittest.TestCase):
    def run_research(self, title, name, intro):
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(W, "RESEARCH_DIR", Path(tmp)), \
                mock.patch.object(W.llm, "chat_json", return_value={"articles": [name]}), \
                mock.patch.object(W, "_article_text", return_value=(f"https://en.wikipedia.org/wiki/{name}", intro)), \
                mock.patch.object(factcheck, "article", return_value=(None, "")):
            return W.research(title, log=lambda *a: None, url="u", model="m")[0]

    def test_one_shared_word_in_the_intro_is_not_enough(self):
        self.assertIsNone(self.run_research("Airport Mystery - A surreal encounter with a man", "Trompe-l'oeil",
                                            "Trompe-l'oeil is an art technique, loved by surrealist painters."))

    def test_the_article_named_like_the_title_is_kept(self):
        self.assertIsNotNone(self.run_research("Why do cats purr?", "Purring", "Purring is a sound made by cats."))

    def test_two_shared_words_in_the_intro_are_kept(self):
        self.assertIsNotNone(self.run_research("Why is the sky blue?", "Rayleigh scattering",
                                               "Rayleigh scattering makes the daytime sky look blue."))


if __name__ == "__main__":
    unittest.main()
