"""Reddit as an idea source (2026-12-05): the official API with an app key, NSFW posts kept, no network here."""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))

import ideas  # noqa: E402
import settings  # noqa: E402


def listing(*posts):
    return {"data": {"children": [{"data": p} for p in posts]}}


class RedditItems(unittest.TestCase):
    def test_posts_become_items(self):
        out = ideas.reddit_items("todayilearned", listing(
            {"title": "TIL that octopuses have three hearts", "score": 5100, "permalink": "/r/todayilearned/x/"},
            {"title": "Rules of the sub", "stickied": True},
            {"title": "NSFW but curious: what if beds were edible", "over_18": True, "score": 9}))
        self.assertEqual([o["text"] for o in out], ["octopuses have three hearts",
                                                    "NSFW but curious: what if beds were edible"])
        self.assertEqual(out[0]["where"], "r/todayilearned")
        self.assertEqual(out[0]["source"], "reddit")
        self.assertTrue(out[0]["url"].startswith("https://www.reddit.com/r/todayilearned"))
        self.assertIn("5100 upvotes", out[0]["context"])

    def test_askreddit_keeps_only_hypotheticals(self):
        out = ideas.reddit_items("AskReddit", listing({"title": "What's your favourite snack?"},
                                                      {"title": "What would happen if the moon vanished?"}))
        self.assertEqual([o["text"] for o in out], ["What would happen if the moon vanished?"])

    def test_sub_list(self):
        self.assertEqual(ideas.reddit_subs({}), ideas.REDDIT_SUBS)
        self.assertEqual(ideas.reddit_subs({"reddit_subs": "r/whatif\nhttps://www.reddit.com/r/askscience/\n"
                                                            "WhatIf\nbad name!\n"}), ["whatif", "askscience"])


class RedditFetch(unittest.TestCase):
    def test_skipped_without_a_key(self):
        logs = []
        with mock.patch.object(ideas, "reddit_top") as top:
            ideas.gather(logs.append, {k: False for k, _ in ideas.SOURCES.values() if k} | {"reddit": True})
        top.assert_not_called()
        self.assertTrue(any("Reddit: skipped" in m for m in logs))

    def test_every_sub_asked_and_secret_hidden(self):
        logs = []
        cfg = {k: False for k, _ in ideas.SOURCES.values() if k} | {
            "reddit": True, "reddit_id": "abc", "reddit_secret": "s3cr3t", "reddit_subs": ["whatif", "askscience"]}

        def top(sub, cid, secret):
            if sub == "askscience":
                raise RuntimeError("refused s3cr3t")
            return [{"text": "What if cats could fly", "source": "reddit", "region": "WW", "where": "r/whatif"}]
        with mock.patch.object(ideas, "reddit_top", side_effect=top):
            got = ideas.gather(logs.append, cfg)
        self.assertEqual(len(got), 1)
        self.assertFalse(any("s3cr3t" in m for m in logs))

    def test_token_reused(self):
        ideas._REDDIT_TOKEN.clear()

        class R:
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self):
                return b'{"access_token": "T", "expires_in": 3600}'
        with mock.patch.object(ideas.urllib.request, "urlopen", return_value=R()) as op:
            self.assertEqual(ideas.reddit_token("id", "sec", now=1000), "T")
            self.assertEqual(ideas.reddit_token("id", "sec", now=2000), "T")
        self.assertEqual(op.call_count, 1)

    def test_settings(self):
        self.assertIn(("ideas", "reddit_secret"), settings.SECRETS)
        self.assertIn("reddit", ideas.SOURCES)
        self.assertEqual(ideas.SOURCES["reddit"][0], "reddit")


if __name__ == "__main__":
    unittest.main()
