"""Reddit ideas are used before the other sources (the user, 2026-12-07: "it has way more unique ideas")."""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))

import ideas  # noqa: E402
import weekly  # noqa: E402


def idea(i, source, template="what_if", starred=False, added=0):
    return {"id": i, "topic": "why cats purr", "angle": "", "source": source, "template": template, "starred": starred,
            "hidden": False, "used": [], "added": added, "seen": added, "region": "WW"}


class RedditFirst(unittest.TestCase):
    def test_pick_takes_reddit_before_newer_news(self):
        db = {"ideas": [idea("n1", "news", added=9), idea("n2", "google", "quick_facts", added=8),
                        idea("r1", "reddit", added=1), idea("r2", "reddit", "top_five", added=2)]}
        got = [it["id"] for it in weekly.pick(db, 3)]
        self.assertEqual(set(got[:2]), {"r1", "r2"})
        self.assertEqual(got[2], "n1")

    def test_starred_still_first(self):
        db = {"ideas": [idea("r1", "reddit", added=5), idea("s1", "news", starred=True, added=1)]}
        self.assertEqual([it["id"] for it in weekly.pick(db, 2)], ["s1", "r1"])

    def test_kinds_still_mixed_inside_reddit(self):
        db = {"ideas": [idea("a", "reddit", added=3), idea("b", "reddit", added=2),
                        idea("c", "reddit", "top_five", added=1)]}
        self.assertEqual([it["id"] for it in weekly.pick(db, 2)], ["a", "c"])

    def test_fresh_cards_reddit_first(self):
        db = {"ideas": [idea("n1", "news", added=9), idea("r1", "reddit", added=1)]}
        with mock.patch.object(ideas, "load", return_value=db):
            self.assertEqual([i["id"] for i in ideas.fresh(2)], ["r1", "n1"])


if __name__ == "__main__":
    unittest.main()
