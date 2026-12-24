"""Texts that get posted never tell the ending (2026-12-17). python -m unittest discover tests"""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import batch  # noqa: E402
import llm  # noqa: E402
import llm_writer as W  # noqa: E402
import postiz as P  # noqa: E402
import method  # noqa: E402

# tests never read your "Good method video" approvals (output/method_ok.json): a file that isn't there
_NO_OK = mock.patch.object(method, "OK_FILE", Path(__file__).resolve().parent / "_none" / "method_ok.json")
setUpModule, tearDownModule = _NO_OK.start, _NO_OK.stop


TITLE = "What is the most hated brand?"
LINES = ["I'm thinking of a brand everybody hates.", "It's in your kitchen right now.", "It once sold water to a desert.",
         "People have boycotted it since 1977.", "It sells coffee, too.", "It's Nestlé!", "Three thousand products, one villain."]
COUNTDOWN = ["Five signs of a toxic boss!", "Number 5: Yelling.", "Number 4: Passive aggression.", "Number 3: Micromanaging.",
             "Number 2: Stealing ideas.", "Number 1: Public humiliation!"]


def copy(title=TITLE, lines=LINES, **ai):
    """(what social_copy gives for this AI answer, the prompt the AI got)"""
    with mock.patch.object(llm, "chat_json", return_value=ai) as m:
        return W.social_copy("u", "m", title, lines), m.call_args.args[3]


class Split(unittest.TestCase):
    def test_the_ai_never_sees_the_ending(self):
        _, asked = copy()
        self.assertIn("everybody hates", asked)
        self.assertNotIn("Nestl", asked)
        _, asked = copy("5 signs of a toxic boss", COUNTDOWN + ["Which one would you pick?"] * 6)
        self.assertNotIn("Number 1", asked)

    def test_the_keyword_line_is_not_the_ending(self):
        closers = ["Comment GOLD and I'll send you a little secret!", "Follow me for more!"]
        self.assertEqual(W.split_ending("", ["A", "B", "the gold melts"]), W.split_ending("", ["A", "B", "the gold melts", *closers]))

    def test_short_scripts(self):
        self.assertEqual(W.split_ending("t", ["Only line."])[0], ["Only line."])
        self.assertEqual(W.split_ending("t", ["Hello.", "It was Harry."]), (["Hello."], {"harr"}))
        self.assertEqual(W.split_ending("t", []), ([], set()))


class Check(unittest.TestCase):
    def test_a_sentence_that_tells_goes(self):
        out, _ = copy(caption="Guess the brand! It's nestle, of course. Which one do you hate?", discord="Nestlé did it.",
                      youtube_title="Why Nestle's hated #shorts", comment="Is it the Coffee?")
        self.assertEqual(out["caption"], "Guess the brand! Which one do you hate?")
        self.assertEqual((out["discord"], out["youtube_title"], out["comment"]), ("", "", ""))

    def test_hashtags(self):
        out, _ = copy(hashtags=["#nestlecoffee", "#Nestlé", "#brand", "#kitchen", "#3000products", "#coffees"])
        self.assertEqual(out["hashtags"], ["#brand", "#kitchen"])

    def test_hashtags_in_one_string(self):
        want = ["#brand", "#kitchen", "#foodfacts"]
        for got in ("#brand #nestle #kitchen #foodfacts", "brand, kitchen, nestlecoffee, foodfacts", "brand kitchen foodfacts",
                    ["brand #kitchen #nestle #foodfacts"], ["brand", "kitchen", 5, "#foodfacts"]):
            self.assertEqual(copy(hashtags=got)[0]["hashtags"], want, got)
        self.assertEqual(copy(hashtags=["8-10 specific hashtags, e.g. #science #ants"])[0]["hashtags"], [])
        with mock.patch.object(P, "cfg", return_value={}), mock.patch.object(P, "episode_for", return_value={"title": TITLE, "shots": []}), \
                mock.patch.object(llm, "chat_json", return_value={"hashtags": "#brand #kitchen #" + "x" * 31}):
            out = P.captions("v", [{"id": "x", "identifier": "x"}], log=lambda *a: None)
        self.assertTrue(out["x"]["content"].endswith("#brand #kitchen"), out["x"]["content"])      # the length rule still holds

    def test_numbers_and_plurals(self):
        secret = W.split_ending("", ["Guess.", "It takes 3,000 puppies and seven deepfakes."])[1]
        for told in ("Three thousand!", "3k of them", "A puppy", "7 of them", "one deepfake"):
            self.assertEqual(W.no_spoilers(told, secret), "", told)
        self.assertEqual(W.no_spoilers("You'll never guess what happens next!", secret), "You'll never guess what happens next!")

    def test_a_compound_is_not_its_first_word(self):
        secret = W.split_ending("", ["I'm full of water, and hackers love me.", "Guess!", "It's a watermelon! Who hacked it?"])[1]
        self.assertIn("watermelon", secret)
        self.assertNotIn("hack", secret)
        self.assertEqual(W.no_spoilers("It's a watermelon!", secret), "")
        self.assertTrue(W.spoiler_tag("#watermelon", secret))

    def test_short_answers(self):
        secret = W.split_ending("", ["Who wrote this?", "Guess!", "It was AI! And UCC paid."])[1]
        self.assertEqual(W.no_spoilers("It was AI all along", secret), "")
        for tag in ("#ai", "#AI", "#ucccoffee"):
            self.assertTrue(W.spoiler_tag(tag, secret), tag)
        self.assertFalse(W.spoiler_tag("#coffee", secret))
        self.assertEqual(W._telling_words("It hasn't, you could've. OK, NO!"), set())

    def test_what_the_title_or_the_opening_says_stays(self):
        out, _ = copy(caption="The most hated brand is in your kitchen 👀")
        self.assertEqual(out["caption"], "The most hated brand is in your kitchen 👀")
        self.assertEqual(W.no_spoilers("It's Nestle! 😱", {"nestl"}), "")
        self.assertEqual(W.no_spoilers("Coffee! 😱 #shorts", {"coffe"}), "")      # only an emoji and a tag left = nothing


class Posts(unittest.TestCase):
    def test_every_platform_falls_back_without_the_answer(self):
        shots = [{"line": b, "beat_group": i} for i, ln in enumerate(LINES) for b in (ln[:12], ln[12:]) if b]
        chans = [{"id": p, "identifier": p, "name": p} for p in ("instagram", "facebook", "youtube", "tiktok", "discord", "x")]
        ai = {k: "It's Nestlé all along!" for k in ("caption", "youtube_title", "discord", "comment")}
        with mock.patch.object(P, "cfg", return_value={}), mock.patch.object(P, "episode_for", return_value={"title": TITLE, "shots": shots}), \
                mock.patch.object(llm, "chat_json", return_value={**ai, "hashtags": ["#nestle"]}):
            out = P.captions("v", chans, log=lambda *a: None)
        self.assertNotIn("nestl", str(out).lower())
        for c in out.values():
            self.assertIn(TITLE, c["content"])
            self.assertTrue(c.get("title", "x"))


class Titles(unittest.TestCase):
    def test_title_never_tells_the_ending(self):
        with mock.patch.object(llm, "chat", return_value="Why is Nestle the most hated brand?\nWhat brand does everybody hate?") as m, \
                mock.patch.object(W, "rank_titles", side_effect=lambda u, mo, t: t):
            self.assertEqual(W.title_from_script("u", "m", {}, "\n".join(LINES)), "What brand does everybody hate?")
            self.assertNotIn("Nestl", m.call_args.args[3].split("SECRET")[0])
        with mock.patch.object(llm, "chat", return_value="What brand does everybody hate?"), \
                mock.patch.object(W, "rank_titles", return_value=["Does everybody hate the Nestle brand?"]):
            self.assertEqual(W.title_from_script("u", "m", {}, "\n".join(LINES), "Old title"), "")      # the old one stays

    def test_a_title_naming_the_subject_goes_before_a_vague_one(self):
        with mock.patch.object(llm, "chat", return_value="What if everybody is wrong?\nWhich brand hides in your kitchen?"), \
                mock.patch.object(W, "rank_titles", side_effect=lambda u, mo, t: t):
            self.assertEqual(W.title_from_script("u", "m", {}, "\n".join(LINES)), "Which brand hides in your kitchen?")


NACHO = ("[happy] There's a new waiter at the taco bar.\nMom: He never says his name?\nI asked for cheese and he ran to me.\n"
         "I asked for dip and he ran again.\nIt turns out his name is Nacho!\nComment NACHO and I'll send you a little secret!")


class AutoTitles(unittest.TestCase):
    """batch.py: a title picked before the script that says what only the ending says isn't kept."""

    def make(self, title, ai, script=NACHO, **spec):
        eps = []

        def call(base, method, path, body=None, **k):
            if path == "/api/ai/script":
                return {"script": script, "set": "cafe", "cta": {"word": "NACHO", "gift": "text", "message": ""}}
            if path == "/api/autodirect":
                self.directed = body["script"]
                return {"set": "cafe", "start": "front", "shots": [{"line": "Hi."}]}
            if path.startswith("/api/episodes/"):
                eps.append(body)
            return {"id": "job1"}
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "spec.json"
            p.write_text(json.dumps({"base": "http://x", "ideas": [{"id": "a", "topic": "waiter", "template": "mini_story",
                                                                    "titles": [title]}], **spec}), encoding="utf-8")
            with mock.patch("dm_secret.write", side_effect=lambda ep, key: f"about {ep['title']}"), mock.patch.object(batch, "call", call), mock.patch.object(batch, "report", lambda *a: None), \
                    mock.patch.object(llm, "chat", return_value=ai), mock.patch.object(W, "rank_titles", side_effect=lambda u, m, t: t):
                batch.main(p)
        return eps[0]

    def test_an_auto_title_that_tells_gets_a_new_one(self):
        ep = self.make("Was Nacho the waiter's name?", "Who is Nacho the waiter?\nWhy does the new waiter run?")
        self.assertEqual(ep["title"], "Why does the new waiter run?")
        self.assertEqual(ep["cta"]["word"], "NEW")                        # the keyword came from the old title
        self.assertIn("Comment NEW and", self.directed)
        self.assertEqual(ep["cta"]["message"], "about Why does the new waiter run?")      # the DM's secret, from the final title

    def test_nothing_better_is_a_plain_line_of_the_opening(self):
        self.assertEqual(self.make("Was Nacho the waiter's name?", "Who is Nacho?")["title"], "He never says his name?")

    def test_a_title_that_tells_nothing_or_a_part_2_stays(self):
        self.assertEqual(self.make("Who is the new waiter at the taco bar?", "Is it new?")["title"], "Who is the new waiter at the taco bar?")
        self.assertEqual(self.make("Was Nacho the waiter, part 2?", "Is it new?", variation_of={"id": "e", "title": "t", "mode": "part2"})["title"],
                         "Was Nacho the waiter, part 2?")

    def test_the_subject_said_late_is_no_answer(self):
        script = "I smell something.\nIt's burnt.\nSo what does a toaster dream of?\nOf bread!\nAnd it cost 3,000 dollars."
        self.assertFalse(W.title_tells("What does a toaster dream of?", script))
        self.assertTrue(W.title_tells("Why does a dream cost $3,000?", script))


if __name__ == "__main__":
    unittest.main()
