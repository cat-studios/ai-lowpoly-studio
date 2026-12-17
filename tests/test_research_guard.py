"""The writer's Wikipedia lookup (llm_writer.research) keeps an article only when it's really about the title:
"Airport Mystery - A surreal encounter with a man" got Trompe-l'oeil through the one word "surreal" (2026-12-13).
python -m unittest discover tests"""
import hashlib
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
                mock.patch.object(factcheck, "_wiki", return_value={"query": {"pages": [{"title": name, "extract": intro}]}}), \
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
        """(the article research() took, the ones it read whole, the list the model chose from): articles {name: text},
        says = the model's answer, or a function that makes it."""
        read, asked = [], []

        def chat(url, model, system, user, *a, **k):
            if "know Wikipedia" in system:
                return {"articles": names}
            asked.append(user)
            return says() if callable(says) else says

        def text(name):
            read.append(name)
            return (f"https://en.wikipedia.org/wiki/{name}", articles[name]) if name in articles else (None, "")

        def wiki(params, tries=3):                         # the intros of them all, in one call; "Chips" is moved to "Chip"
            got = params["titles"].split("|")
            return {"query": {"redirects": [{"from": "Chips", "to": "Chip"}], "pages": [
                {"title": n, "extract": articles[n]} if n in articles else {"title": n, "missing": True}
                for n in reversed(dict.fromkeys(n.replace("Chips", "Chip") for n in got))]}}
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(W, "RESEARCH_DIR", Path(tmp)), mock.patch.object(W.llm, "chat_json", chat), \
                mock.patch.object(W, "_article_text", text), mock.patch.object(factcheck, "_wiki", wiki), \
                mock.patch.object(factcheck, "article", return_value=(None, "")):
            url = W.research(title, lambda *a: None, "u", "m", **kw)[0]
        return url and url.rpartition("/")[2], read, asked

    def test_the_model_picks_one_article_of_the_list(self):
        title, pages = "How does a phone chip work like a laptop's?", {
            "Laptop": "A laptop is a computer. It works like a phone with a chip.", "Chip": "The Chip is a 2001 film.",
            "Microprocessor": "A microprocessor is a processor.", "Transistor": "A transistor is a switch."}
        names = ["Laptop", "Chips", "Nope#Microprocessor", "Transistor", "Fifth"]
        got = self.look(title, pages, {"asks": "x", "number": 2}, names)
        self.assertEqual(got[:2], ("Microprocessor", ["Microprocessor"]))                  # it beats the name in the title
        self.assertIn("1. Laptop: A laptop is a computer. It works like a phone with a chip.\n2. Microprocessor: A microprocessor is a processor.\n3. Transistor:", got[2][0])
        self.assertNotIn("film", got[2][0])
        self.assertEqual(len(got[2]), 1)
        self.assertEqual(self.look(title, pages, {"number": 0}, names)[0], "Laptop")        # none: the one named in the title
        self.assertEqual(self.look(title, pages, {"number": 0}, ["Microprocessor"])[0], None)

    def test_no_answer_is_the_old_rule(self):
        title, pages = "Why is the sky blue?", {"Color": "Color is seen.", "Rayleigh scattering": "Rayleigh scattering makes the sky look blue."}
        for dead in ({}, {"number": 9}, {"number": "none"}, {"number": True}, [], lambda: 1 / 0):
            self.assertEqual(self.look(title, pages, dead, list(pages))[0], "Rayleigh scattering", dead)
        self.assertEqual(self.look(title, pages, {"number": 0}, list(pages))[0], None)
        self.assertEqual(self.look(title, {}, {"number": 1}, ["Nope"])[2], [])                # nothing to choose from

    def test_the_prompts_own_small_object_is_no_object(self):
        import llm_lines
        for token in ("hold: small object", "hold: a small object", "hold: <a small object>", "hold: that object's name", "hold: <that object's name>", "hold: the thing", "cutaway: the thing"):
            self.assertIsNone(llm_lines._bracket_ok(token, {}), token)
        self.assertEqual(llm_lines._bracket_ok("hold: small spoon", {}), "hold: small spoon")
        self.assertNotIn("small object", W.STORY_RULES)

    def test_other_ways_to_say_the_number(self):
        title, pages = "Why is the sky blue?", {"Color": "Color is seen.", "Light": "Light is seen too."}
        for said in (2, 2.0, "2", "2.", [2], "Light", ["light"]):
            self.assertEqual(self.look(title, pages, {"number": said}, list(pages))[0], "Light", said)
        for said in (2.5, 9, True, [], [1, 2], None, "Sound", -1):
            self.assertEqual(self.look(title, pages, {"number": said}, list(pages))[0], None, said)

    def test_names_lead_on_through_redirects(self):
        wiki = {"query": {"normalized": [{"from": "sunlight", "to": "Sunlight"}], "redirects": [{"from": "Sunlight", "to": "Sun rays"}],
                          "pages": [{"title": "Sun rays", "extract": "Sun rays are light."}]}}
        with mock.patch.object(factcheck, "_wiki", return_value=wiki), mock.patch.object(W.llm, "chat_json", return_value={"number": 1}):
            self.assertEqual(W._best_article("u", "m", "Why is it warm?", ["sunlight", "Nope"])[0], ["Sun rays"])

    def test_what_is_kept_for_the_next_time(self):
        def run(tmp, pick, **kw):
            def chat(url, model, system, user, *a, **k):
                return {"articles": ["Color"]} if "know Wikipedia" in system else pick
            with mock.patch.object(W, "RESEARCH_DIR", Path(tmp)), mock.patch.object(W.llm, "chat_json", side_effect=chat), \
                    mock.patch.object(factcheck, "_wiki", return_value={"query": {"pages": [{"title": "Color", "extract": "Color is seen."}]}}), \
                    mock.patch.object(factcheck, "article", return_value=(None, "")), \
                    mock.patch.object(W, "_article_text", return_value=("https://en.wikipedia.org/wiki/Color", "Color is seen.")):
                return W.research("Why is the sky blue?", lambda *a: None, "u", "m", **kw)[0]
        with tempfile.TemporaryDirectory() as tmp:
            old = Path(tmp) / (hashlib.sha1(b"v5 sky blue").hexdigest()[:14] + ".json")              # picked by an older rule
            old.write_text('{"url": "https://x.org", "title": "", "text": "x", "brief": "x"}', encoding="utf-8")
            self.assertIsNone(run(tmp, {"number": "?"}))
            self.assertEqual(len(list(Path(tmp).iterdir())), 1)                                      # no answer: asked again next time
            self.assertIsNone(run(tmp, {"number": 0}))
            self.assertEqual(len(list(Path(tmp).iterdir())), 2)
            self.assertIsNone(run(tmp, {"number": 1}))                                               # "none of them" is kept
            self.assertIsNone(run(tmp, {"number": 1}, brief=True))                                   # a made-up kind has its own
            self.assertEqual(len(list(Path(tmp).iterdir())), 3)

    def test_a_made_up_kind_looks_up_as_before(self):
        pages = {"Beatle": "John Lennon was one, and existed.", "B": "x"}
        got = self.look("What if John Lennon never existed?", pages, {"number": 2}, ["x#y", "Beatle", "B"], brief=True)
        self.assertEqual(got, ("Beatle", ["x#y", "Beatle"], []))

    def test_the_whole_article_is_kept_for_the_check_and_the_writer_gets_the_paragraphs_about_the_title(self):
        purr = "Cats purr for many reasons, and nobody knows all of them yet. " * 12
        text = "\n".join(["Purring is a sound made by cats, often heard at home.", "== History ==",
                          *[f"Paragraph {i} is on something else altogether, a farm of {i} cows." for i in range(400)], *[purr] * 9])
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(W, "RESEARCH_DIR", Path(tmp)), \
                mock.patch.object(W.llm, "chat_json", return_value={"articles": ["Purring"]}) as cj, \
                mock.patch.object(factcheck, "_wiki", return_value={"query": {"pages": [{"title": "Purring", "extract": text}]}}), \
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
            self.assertEqual(cj.call_count, 2)                   # the names, and which one


if __name__ == "__main__":
    unittest.main()
