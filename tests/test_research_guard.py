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
import source  # noqa: E402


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

    def test_the_whole_article_is_kept_for_the_check_and_the_writer_gets_the_paragraphs_about_the_title(self):
        purr = "Cats purr for many reasons, and nobody knows all of them yet. " * 12
        text = "\n".join(["Purring is a sound made by cats, often heard at home.", "== History ==",
                          *[f"Paragraph {i} is on something else altogether, a farm of {i} cows." for i in range(400)], *[purr] * 9])
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(W, "RESEARCH_DIR", Path(tmp)), \
                mock.patch.object(W.llm, "chat_json", return_value={"articles": ["Purring"]}) as cj, \
                mock.patch.object(W, "_article_text", return_value=("https://en.wikipedia.org/wiki/Cat_purring", text)):
            for _ in range(2):                                   # looked up, then out of the cache
                used = {}
                url, facts = W.research("Why do cats purr?", lambda *a: None, "u", "m", used)
                self.assertEqual((url, used["url"], used["title"]), ("https://en.wikipedia.org/wiki/Cat_purring",) * 2 + ("Cat purring",))
                self.assertIn("Cats purr for many reasons", facts)
                self.assertNotIn("cows", facts)
                self.assertLessEqual(len(facts), 3500)
                self.assertIn("a farm of 7 cows", used["text"])
                self.assertIn("Cats purr for many", used["text"])          # it stood after the first 20,000 characters
                self.assertLessEqual(len(used["text"]), source.MAX_TEXT)
            self.assertEqual(cj.call_count, 1)


if __name__ == "__main__":
    unittest.main()
