"""Texts that get posted never tell the ending (2026-12-17). python -m unittest discover tests"""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import llm  # noqa: E402
import llm_writer as W  # noqa: E402
import postiz as P  # noqa: E402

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


if __name__ == "__main__":
    unittest.main()
