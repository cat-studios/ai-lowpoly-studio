"""Reddit as an idea source (2026-12-05): the user's own Redlib (its HTML), Arctic Shift as the backup; NSFW posts
kept. No network here - the Redlib sample below copies the markup of a real Redlib listing page."""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))

import ideas  # noqa: E402
import settings  # noqa: E402

BASE = "https://redlib.example"


def post(pid, title, score, extra_cls="", nsfw=False):
    tag = '<small class="nsfw">NSFW</small>' if nsfw else ""
    return f'''<div class="post{extra_cls}" id="{pid}">
        <p class="post_header"><a class="post_subreddit" href="/r/whatif">r/whatif</a>{tag}
            <span class="created" title="Dec 05 2026, 03:03:16 UTC">7h ago</span></p>
        <h2 class="post_title">
                <a href="/r/whatif/search?q=flair_name%3A%22Science%22&amp;restrict_sr=on" class="post_flair"
                   style="color:black; background:;" dir="ltr"><span>Science</span></a>
            <a href="/r/whatif/comments/{pid}/some_slug/">{title}</a>
        </h2>
        <div class="post_score" title="{score}">
                {score}
            <span class="label"> Upvotes</span></div>
        <div class="post_footer"><a href="/r/whatif/comments/{pid}/some_slug/" class="post_comments"
            title="9 comments">9 comments</a></div>
    </div>'''


PAGE = "<main>" + post("a1", "What if the moon was made of cheese &amp; jam?", 1520) + \
       post("a2", "Welcome to the sub - rules", 10, " stickied") + \
       post("a3", "What if beds were edible", 7, nsfw=True) + "</main>"


class Redlib(unittest.TestCase):
    def test_page_becomes_items(self):
        out = ideas.redlib_items("whatif", PAGE, BASE + "/")
        self.assertEqual([o["text"] for o in out], ["What if the moon was made of cheese & jam?",
                                                    "What if beds were edible"])
        self.assertEqual(out[0]["url"], BASE + "/r/whatif/comments/a1/some_slug/")
        self.assertEqual(out[0]["score"], 1520)
        self.assertEqual(out[0]["where"], "r/whatif")
        self.assertIn("NSFW", out[1]["context"])          # adult posts are kept

    def test_askreddit_keeps_only_hypotheticals(self):
        page = post("b1", "What's your favourite snack?", 9) + post("b2", "What would happen if the sun went out?", 4)
        out = ideas.redlib_items("AskReddit", page, BASE)
        self.assertEqual([o["text"] for o in out], ["What would happen if the sun went out?"])

    def test_til_prefix_stripped(self):
        out = ideas.redlib_items("todayilearned", post("c1", "TIL that octopuses have three hearts", 3), BASE)
        self.assertEqual(out[0]["text"], "octopuses have three hearts")


class ArcticShift(unittest.TestCase):
    def test_sorted_by_score_removed_skipped(self):
        d = {"data": [{"id": "x1", "title": "What if cats ran banks", "score": 3, "over_18": False},
                      {"id": "x2", "title": "What if rain was soup", "score": 900, "over_18": True},
                      {"id": "x3", "title": "gone", "score": 5000, "removed_by_category": "moderator"},
                      {"id": "x4", "title": "pinned", "score": 4000, "stickied": True}]}
        out = ideas.arctic_items("whatif", d)
        self.assertEqual([o["text"] for o in out], ["What if rain was soup", "What if cats ran banks"])
        self.assertEqual(out[0]["url"], "https://www.reddit.com/r/whatif/comments/x2/")


class Fallback(unittest.TestCase):
    def test_redlib_first(self):
        with mock.patch.object(ideas, "redlib_top", return_value=[{"text": "a"}]) as rl, \
                mock.patch.object(ideas, "arctic_top") as ar:
            self.assertEqual(ideas.reddit_sub("whatif", BASE, log=lambda m: 0), [{"text": "a"}])
        rl.assert_called_once()
        ar.assert_not_called()

    def test_arctic_when_redlib_fails_or_is_empty(self):
        logs = []
        for redlib in (mock.Mock(side_effect=OSError("down")), mock.Mock(return_value=[])):
            with mock.patch.object(ideas, "redlib_top", redlib), \
                    mock.patch.object(ideas, "arctic_top", return_value=[{"text": "b"}]):
                self.assertEqual(ideas.reddit_sub("whatif", BASE, log=logs.append), [{"text": "b"}])
        self.assertEqual(len(logs), 2)
        self.assertTrue(all("using Arctic Shift" in m for m in logs))

    def test_no_redlib_set(self):
        with mock.patch.object(ideas, "redlib_top") as rl, mock.patch.object(ideas, "arctic_top", return_value=[]):
            ideas.reddit_sub("whatif", "", log=lambda m: 0)
        rl.assert_not_called()

    def test_gather_asks_every_sub(self):
        cfg = {k: False for k, _ in ideas.SOURCES.values() if k} | {
            "reddit": True, "redlib_url": BASE, "reddit_subs": ["r/whatif", "https://www.reddit.com/r/askscience/"]}
        asked = []
        with mock.patch.object(ideas, "reddit_sub", side_effect=lambda s, b, log: asked.append((s, b)) or []):
            ideas.gather(lambda m: 0, cfg)
        self.assertEqual(asked, [("whatif", BASE), ("askscience", BASE)])


class Subs(unittest.TestCase):
    def test_sub_list(self):
        self.assertEqual(ideas.reddit_subs({}), ideas.REDDIT_SUBS)
        self.assertEqual(ideas.reddit_subs({"reddit_subs": "r/whatif\nhttps://www.reddit.com/r/askscience/\n"
                                                            "WhatIf\nbad name!\n"}), ["whatif", "askscience"])

    def test_settings(self):
        self.assertEqual(ideas.SOURCES["reddit"][0], "reddit")
        self.assertIn("redlib_url", settings.DEFAULTS["ideas"])
        self.assertNotIn("reddit_secret", settings.DEFAULTS["ideas"])
        self.assertFalse(any(k.startswith("reddit_") and k != "reddit_subs" for k in settings.DEFAULTS["ideas"]))


if __name__ == "__main__":
    unittest.main()
