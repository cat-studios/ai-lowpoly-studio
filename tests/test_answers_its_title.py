"""A script answers its title's question from the right page, and an AI's script never asks for the straight-on views (2026-12-25).
No real AI or network.  python -m unittest discover tests"""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "pipeline"), str(ROOT / "web")]
import factcheck  # noqa: E402
import grounded  # noqa: E402
import llm_writer as W  # noqa: E402
import method  # noqa: E402
import script_fix  # noqa: E402
import story_editor as SE  # noqa: E402

HER = {"name": "Lavender", "about": "a catgirl"}
PAGE = {"url": "", "title": "Bells", "text": "The bell is old. It is named after the baker Ada Stone, who paid for it. It rings at noon."}
TRUE = {"quote": "It is named after the baker Ada Stone, who paid for it.", "answer": "It is named after Ada Stone, a baker."}
VAGUE = ["Why a queen, nya?", "Bells are loud.", "So I asked around.", "Everybody shrugged at me.", "Now that's a name!"]
TOLD = VAGUE[:3] + ["It's no queen, it's Ada Stone, a baker!", "She paid for it, nya."]


def write(title="Why is the bell named after a queen?", drafts=(VAGUE,), shape="explainer", found=TRUE, kind="method", src=PAGE, **kw):
    """(script, report, every (system, user) sent). The editor finds the answer where a line names Ada."""
    sent, drafts = [], list(drafts)

    def chat(url, model, system, user, *a, **k):
        sent.append((system, user))
        return "\n".join(drafts.pop(0) if len(drafts) > 1 else drafts[0])

    def chat_json(url, model, system, user, *a, **k):
        sent.append((system, user))
        if system == method.PICK:
            return {"shape": shape}
        if system == SE.ANSWER:
            return dict(found)
        if system.startswith(SE.EDITOR[:40]):
            lines = [ln for ln in user.split("\n") if ln[:1].isdigit()]
            return {"answered": next((n for n, ln in enumerate(lines, 1) if "Ada" in ln), 0), "about": "a bell", "problem": "p",
                    "ending": "e", "lines": [1] * len(lines), "why": {}}
        return {"problem": "p", "worse": "w", "turn": "t", "ending": "e", "objects": [], "better": 1}
    report = {}
    with mock.patch.object(W.llm, "chat", chat), mock.patch.object(W.llm, "chat_json", chat_json), \
            mock.patch.object(W, "off_overlays", return_value=set()), mock.patch.object(SE, "in_library", return_value=""), \
            mock.patch.object(W, "research", return_value=(None, "")):
        out = W.generate_script("u", "m", title, HER, {"name": "Cafe"}, lines=5, kind=kind, story=True, drafts=1, source=src,
                                hook_style="question", report=report, log=lambda *a: None, **kw)
    return out, report, sent


class Answered(unittest.TestCase):
    def test_a_script_that_never_answers_its_title_is_written_again_from_the_source(self):
        out, report, sent = write(drafts=(VAGUE, TOLD))
        self.assertIn("It's no queen, it's Ada Stone, a baker!", out)
        self.assertNotIn("weak", report)
        again = [u for s, u in sent if "A script editor read" in u][0]
        self.assertIn(TRUE["answer"], again.split("A script editor read")[1])
        self.assertIn("who paid for it", again)

    def test_one_that_still_doesnt_is_weak_and_one_that_does_is_left_alone(self):
        out, report, _ = write()
        self.assertTrue(report["weak"])
        self.assertIn("answer", report["why"])
        _, report, sent = write(drafts=(TOLD,))
        self.assertNotIn("weak", report)
        self.assertFalse([u for _, u in sent if "A script editor read" in u])

    def read(self, n, lines=VAGUE, answer=TRUE["answer"]):
        got = {"about": "x", "problem": "p", "ending": "e", "lines": [1] * len(lines), **({} if n == "missing" else {"answered": n})}
        with mock.patch.object(SE.llm, "chat_json", return_value=got):
            return SE.read("u", "m", "t", lines, answer=answer)

    def test_a_good_answer_in_her_own_words_is_not_weak(self):
        for answer, line in (("The air scatters blue light the most.", "Air throws blue all over the place!"),
                             ("The gravity of the Moon pulls the water up.", "That big rock up there tugs on the sea!"),
                             ("They lose heat through their ears.", "Giant ears, instant fan."),
                             ("Cats purr to calm themselves and to heal.", "It's how they relax, nya!")):
            self.assertFalse(self.read(2, ["Why, nya?", line, "Huh.", "Okay.", "Bye."], answer)["weak"], line)

    def test_only_a_clear_no_is_no_answer(self):
        for n in (4, 4.0, "4", "4.", "line 4", [4], True, None, "missing", "", [], {}, "unclear", 99):
            self.assertFalse(self.read(n)["weak"], n)
        for n in (0, 0.0, "0", "0.", [0], "none", "None.", "no line says it", False):
            self.assertTrue(self.read(n)["weak"], n)
            self.assertFalse(self.read(n, answer="")["weak"], n)

    def edited(self, old, new):
        """Is the rewrite taken? old, new: (the line with the answer, how many of 5 lines are broken)."""
        read = iter([{"answered": a, "about": "x", "problem": "p", "ending": "e", "lines": [0] * bad + [1] * (5 - bad)}
                     for a, bad in (old, new, new)])
        with mock.patch.object(SE.llm, "chat_json", lambda *a, **k: next(read)):
            return SE.edit("u", "m", "t", VAGUE, lambda *a: TOLD, log=lambda *a: None, answer=TRUE["answer"])[0] == TOLD

    def test_an_answer_never_buys_a_broken_script(self):
        self.assertFalse(self.edited((0, 0), (4, 4)))
        self.assertTrue(self.edited((0, 0), (4, 1)))
        self.assertTrue(self.edited((0, 3), (4, 3)))                 # no worse than it was
        self.assertTrue(self.edited((4, 4), (4, 1)))
        self.assertFalse(self.edited((4, 2), (0, 0)))                # nor does a smooth one that lost the answer

    def test_only_what_the_source_says_is_an_answer(self):
        for bad in ({"quote": "It is named after a queen.", "answer": "A queen."}, {"quote": "", "answer": "A baker."},
                    {"quote": TRUE["quote"], "answer": "In 1850 she paid for it."}, {"quote": TRUE["quote"], "answer": ""}, {}, []):
            with mock.patch.object(SE.llm, "chat_json", return_value=bad):
                self.assertFalse(SE.answer("u", "m", "Why the name?", PAGE["text"], log=lambda *a: None), bad)
        said = {"quote": TRUE["quote"], "answer": "Scientists believe a baker paid for it."}      # the page has it: it stays the source
        with mock.patch.object(SE.llm, "chat_json", return_value=said):
            self.assertIsNone(SE.answer("u", "m", "Why the name?", PAGE["text"], log=lambda *a: None))
        self.assertEqual(write(found=said, source_idea=True)[1]["source"], PAGE)
        there = "They have two big round holes on top of their heads through which air is taken in and let out."
        for quote, fine in ((there.replace("They", "Whales"), True), ("Whales have gills on their sides through which water is taken in and let out.", False)):
            with mock.patch.object(SE.llm, "chat_json", return_value={"quote": quote, "answer": "Through holes on their heads."}):
                self.assertEqual(bool(SE.answer("u", "m", "How do whales breathe?", there, log=lambda *a: None)), fine)
        _, report, sent = write(found={"quote": "", "answer": ""})
        self.assertNotIn("weak", report)                       # nothing to hold it against: as it was

    def test_a_page_without_the_answer_is_not_told_as_fact(self):
        none = {"quote": "", "answer": ""}
        _, report, sent = write(found=none)                                              # your page: its facts, her guess
        said = "".join(map("".join, sent))
        self.assertEqual((report["source"], grounded.UNANSWERED in said, "gets a true answer inside" in said), (PAGE, True, False))
        self.assertIn("who paid for it", said)
        self.assertNotIn("(for a real question: the true answer)", said)
        _, report, sent = write(found=none, source_idea=True)                            # the idea's own: as if there was none
        writer = "".join(u for s, u in sent if s != SE.ANSWER)
        self.assertEqual((report["source"], grounded.GUESS in writer, "who paid for it" in writer), (None, True, False))
        with mock.patch.object(SE, "answer", return_value=None):                         # nobody could be asked: as before
            self.assertNotIn(grounded.UNANSWERED, "".join(map("".join, write()[2])))

    def test_stories_mysteries_lists_what_ifs_and_made_up_kinds_are_never_asked(self):
        asked = lambda **kw: any(s == SE.ANSWER for s, _ in write(**kw)[2])          # noqa: E731
        self.assertTrue(asked())
        self.assertFalse(asked(title="What if a bell was a queen?"))
        self.assertFalse(asked(title="The bell that rang at noon"))
        self.assertFalse(asked(title="Top 5 bells"))
        self.assertFalse(asked(shape="story"))
        self.assertFalse(asked(src=None))
        self.assertFalse(asked(shape="story", idea="The bell - it rings by itself", idea_where="r/scarystories"))


class RightPage(unittest.TestCase):
    PAGES = {"Paint": "Paint is a coating. " * 5, "Otter": "An otter swims. Otters eat fish. The otter has fur. Otters play.",
             "Resin": "Resin is sticky.\nAn otter is named once in all of this."}

    def look(self, says, names, pages=None, search=(None, "")):
        pages, says, read = pages or self.PAGES, list(says), []

        def text(name):
            read.append(name)
            return (f"https://en.wikipedia.org/wiki/{name}", pages[name]) if name in pages else (None, "")

        def wiki(params, tries=3):
            return {"query": {"pages": [{"title": n, "extract": pages[n]} for n in params["titles"].split("|") if n in pages]}}
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(W, "RESEARCH_DIR", Path(tmp)), \
                mock.patch.object(W.llm, "chat_json", lambda u, m, system, *a, **k: {"articles": names} if "know Wikipedia" in system else says.pop(0)), \
                mock.patch.object(W, "_article_text", text), mock.patch.object(factcheck, "_wiki", wiki), \
                mock.patch.object(factcheck, "article", return_value=search):
            url = W.research("Why is otter fur so sticky?", lambda *a: None, "u", "m")[0]
        return url and url.rpartition("/")[2]

    def test_a_page_that_never_names_the_titles_subject_gives_way_to_the_next(self):
        self.assertEqual(self.look([{"number": 1, "thing": "otter fur"}, {"number": 1, "thing": "otter fur"}], ["Paint", "Otter"]), "Otter")
        self.assertEqual(self.look([{"number": 1, "thing": "otter fur"}, {"number": 1, "thing": "otter fur"},
                                    {"number": 0, "thing": "otter fur"}], ["Paint", "Resin"]), None)       # named once in passing

    def test_none_fits_is_no_page_also_from_the_search(self):
        found = ("https://en.wikipedia.org/wiki/Sticky", "Sticky things stick. " * 9)
        self.assertEqual(self.look([{"number": 1, "thing": "otter"}, {"number": 0}], ["Paint"], search=found), None)

    def test_the_subjects_own_page_under_another_name_is_right(self):
        pages = {"Lutra": "A mammal that swims.", "otter fur": "A mammal that swims."}
        with mock.patch.dict(self.PAGES, clear=True):
            def text(name):
                return ("https://en.wikipedia.org/wiki/Lutra", pages["Lutra"]) if name in pages else (None, "")
            with mock.patch.object(W, "_article_text", text):
                self.assertTrue(W._covers(pages["Lutra"], "https://en.wikipedia.org/wiki/Lutra", "otter fur", "Why is otter fur so sticky?"))
                self.assertFalse(W._covers("Paint.", "https://en.wikipedia.org/wiki/Paint", "otter fur", "Why is otter fur so sticky?"))
        self.assertTrue(W._covers("Paint.", "u", "", "Why?"))                          # the model didn't say: as before
        self.assertTrue(W._covers("Paint.", "u", "a badger", "Why is otter fur so sticky?"))      # nor from the title

    def test_every_word_of_the_subject_as_a_whole_word(self):
        with mock.patch.object(W, "_article_text", return_value=(None, "")):
            title, thing = "What did the first underground trains look like?", "the first underground trains"
            self.assertFalse(W._covers("A steam engine pulls trains. It is under pressure, under load, under a roof.", "u", thing, title))
            self.assertTrue(W._covers("The Metro was an underground railway. Its trains ran on steam.", "u", thing, title))
            self.assertTrue(W._covers("Euro banknotes: each note has a bridge.", "u", "fifty euro note", "What's on the fifty euro note?"))
            self.assertFalse(W._covers("Euro coins are round.", "u", "fifty euro note", "What's on the fifty euro note?"))

    def test_the_ideas_own_topic_is_a_page_to_choose_from(self):
        asked = []

        def chat(u, m, system, user, *a, **k):
            if "know Wikipedia" in system:
                return {"articles": ["Paint"]}
            asked.append(user)
            return {"number": 2 if "2. Otter" in user else 0, "thing": "otter"}
        pages = lambda names: [{"title": n, "extract": self.PAGES[n]} for n in names if n in self.PAGES]      # noqa: E731
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(W, "RESEARCH_DIR", Path(tmp)), mock.patch.object(W.llm, "chat_json", chat), \
                mock.patch.object(W, "_article_text", lambda n: (f"https://en.wikipedia.org/wiki/{n}", self.PAGES[n])), \
                mock.patch.object(factcheck, "_wiki", lambda p, tries=3: {"query": {"pages": pages(p["titles"].split("|"))}}), \
                mock.patch.object(factcheck, "article", return_value=(None, "")):
            look = lambda **kw: W.research("Why do otters swim?", lambda *a: None, "u", "m", **kw)[0]      # noqa: E731
            self.assertIsNone(look())
            self.assertNotIn("The idea behind", asked[-1])
            self.assertTrue(look(topic="Otter").endswith("/Otter"))                      # (and what was found without it isn't reused)
            self.assertIn("The idea behind the video: Otter\n", asked[-1])
            looked = []
            with mock.patch.object(factcheck, "_wiki", lambda p, tries=3: looked.append(p["titles"]) or {"query": {"pages": []}}):
                look(topic="My neighbour told me his otter can swim")
            self.assertFalse([t for t in looked if "neighbour" in t])      # what someone typed isn't sent

    def test_one_or_many_is_the_same_subject(self):
        with mock.patch.object(W, "_article_text", return_value=(None, "")):
            for thing, page in (("birds", "A bird lays eggs."), ("bird", "Birds lay eggs."), ("flies", "A fly has wings."),
                                ("cars", "The car has wheels."), ("foxes", "A fox digs.")):
                self.assertTrue(W._covers(page, "u", thing, f"Why are {thing} odd?"), thing)
                self.assertFalse(W._covers("Ammonia is a gas.", "u", thing, f"Why are {thing} odd?"), thing)
            self.assertFalse(W._covers("Ammonia is a gas.\nBirds make it. A bird too.", "u", "bird", "Why are birds odd?"))    # twice in passing
            for thing, page in (("cars", "Carbon is in a carpet."), ("cat", "A category in a catalog."), ("ants", "Antarctica is cold.")):
                self.assertFalse(W._covers(page, "u", thing, f"Why are {thing} odd?"), thing)


class Views(unittest.TestCase):
    DRAFT = ["[closeup, surprised] A bell rang.", "[medium] It was mine.", "[waist, point] Look at it.", "[low, think] So I looked.", "[wide] Ada did it."]

    def test_the_method_neither_offers_nor_keeps_the_straight_on_views(self):
        out, _, sent = write("The bell that rang", (self.DRAFT,), "story")
        self.assertEqual(out, ["A bell rang.", "It was mine.", "[point] Look at it.", "[low, think] So I looked.", "[wide] Ada did it."])
        rules = [s for s, _ in sent if s.startswith("You write short scripts")][0]
        self.assertNotRegex(rules, "medium|closeup")
        self.assertIn("(wide, low, high)", rules)

    def test_other_kinds_as_they_were(self):
        out, _, sent = write("The bell that rang", (self.DRAFT,), kind="mini_story", src=None)
        self.assertEqual(out[:2], ["[closeup] A bell rang.", self.DRAFT[1]])      # (llm_lines.free_opening)
        self.assertIn("(wide, medium, closeup, low, high)", [s for s, _ in sent if s.startswith("You write short scripts")][0])

    def better(self, old, new, note="funnier", kind="method"):
        with mock.patch.object(script_fix.llm, "chat", return_value="\n".join(new)) as chat:
            return script_fix.improve("u", "m", "A bell", old, note, HER, log=lambda *a: None, kind=kind), chat.call_args[0][2]

    def test_make_it_better_keeps_yours_and_adds_none(self):
        old = ["A bell rang.", "[closeup, happy] It was mine.", "So I looked.", "[sad] Ada did it."]
        new = ["[closeup] A bell rang.", "[closeup, happy] It was mine.", "[medium, think] So I looked.", "[sad] Ada did it, again."]
        out, _ = self.better(old, new)
        self.assertEqual(out, ["A bell rang.", old[1], "[think] So I looked.", "[sad] Ada did it, again."])
        self.assertEqual(self.better(old, new, kind="")[0], new)                         # an old kind
        self.assertEqual(self.better(old, new, "add a closeup at the start")[0], new)   # you asked for it
        self.assertNotRegex(self.better(["A bell rang.", "It was mine.", "So I looked."], new[:3])[1], "medium|closeup")

    def test_your_camera_stays_however_it_is_written(self):
        for cam in ("close-up", "close up", "Close-Up", "closeup", "medium shot", "mid", "medium", "waist", "close-up shot", "closeup surprised"):
            old = ["A bell rang.", f"[{cam}, happy] It was mine.", "So I looked.", "Ada did it."]
            with mock.patch.object(script_fix.llm, "chat", lambda u, m, system, user, *a, **k: user.split("The script:\n")[1].split("\n\nWhat's")[0]):
                out = script_fix.improve("u", "m", "A bell", old, "funnier", HER, log=lambda *a: None, kind="method")
            self.assertEqual(out, old, cam)                      # (every line came back as the AI got it)

    def test_your_camera_stays_when_lines_come_go_and_change(self):
        old = ["A bell rang.", "[closeup] It was mine.", "So I looked.", "Ada did it."]
        more = ["[medium] A bell rang.", "Really loud.", "[closeup] That bell belongs to me, nya!", "So I looked.", "[closeup] Ada did it."]
        self.assertEqual(self.better(old, more)[0], ["A bell rang.", *more[1:4], "Ada did it."])
        fewer = ["[closeup] It was mine.", "[closeup] So I looked.", "Ada did it."]
        self.assertEqual(self.better(old, fewer)[0], [fewer[0], "So I looked.", "Ada did it."])
        self.assertEqual(self.better([ln.replace("[closeup] ", "") for ln in old], more)[0],
                         ["A bell rang.", "Really loud.", "That bell belongs to me, nya!", "So I looked.", "Ada did it."])


if __name__ == "__main__":
    unittest.main()
