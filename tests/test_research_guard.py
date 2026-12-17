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

    def look(self, title, articles, says, names, **kw):
        """What research() took and which articles it read: articles {name: text}, says(name) = the model's answer."""
        read = []

        def chat(url, model, system, user, *a, **k):
            return {"articles": names} if "know Wikipedia" in system else says(user.split("Article: ")[1].split("\n")[0])

        def text(name):
            read.append(name)
            return (f"https://en.wikipedia.org/wiki/{name}", articles[name]) if name in articles else (None, "")
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(W, "RESEARCH_DIR", Path(tmp)), mock.patch.object(W.llm, "chat_json", chat), \
                mock.patch.object(W, "_article_text", text), mock.patch.object(factcheck, "article", return_value=(None, "")):
            url = W.research(title, lambda *a: None, "u", "m", **kw)[0]
        return url and url.rpartition("/")[2], read

    def test_the_model_says_which_article_fits(self):
        title, pages = "How does a phone's chip work?", {
            "Laptop": "A laptop is a computer. It works like a phone with a chip.", "Chip": "The Chip is a 2001 film.",
            "Microprocessor": "A microprocessor is a processor.", "Transistor": "A transistor is a switch."}
        yes = lambda name: {"explains": name in ("Microprocessor", "Chip")}  # noqa: E731
        self.assertEqual(self.look(title, pages, yes, ["Laptop", "Chip", "Nope#Microprocessor", "Transistor"]),
                         ("Microprocessor", ["Laptop", "Chip", "Microprocessor"]))          # four names, the part after # first, no film
        self.assertEqual(self.look(title, pages, yes, ["Transistor", "a", "b", "c", "Microprocessor"])[0], None)         # (not the fifth)
        self.assertEqual(self.look("Why does honey never spoil?", {"Honey": "Honey is food."}, lambda name: self.fail("asked"), ["Honey"])[0], "Honey")
        for dead in (lambda name: {}, lambda name: {"explains": "maybe"}, lambda name: 1 / 0):
            self.assertEqual(self.look(title, pages, dead, ["Microprocessor", "Laptop"])[0], "Laptop")                 # the old rule

    def test_a_made_up_kind_looks_up_as_before(self):
        pages = {"Beatle": "John Lennon was one, and existed.", "B": "x"}
        got = self.look("What if John Lennon never existed?", pages, lambda name: self.fail("asked"), ["x#y", "Beatle", "B"], brief=True)
        self.assertEqual(got, ("Beatle", ["x#y", "Beatle"]))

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
            self.assertEqual(cj.call_count, 1)                   # its name is in the title: nothing to ask


if __name__ == "__main__":
    unittest.main()
