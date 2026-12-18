"""Reddit ideas are used before the other sources (the user, 2026-12-07: "it has way more unique ideas")."""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))

import ideas  # noqa: E402
import weekly  # noqa: E402
import method  # noqa: E402

# tests never read your "Good method video" approvals (output/method_ok.json): a file that isn't there
_NO_OK = mock.patch.object(method, "OK_FILE", Path(__file__).resolve().parent / "_none" / "method_ok.json")
setUpModule, tearDownModule = _NO_OK.start, _NO_OK.stop



def idea(i, source, template="what_if", starred=False, added=0):
    return {"id": i, "topic": "why cats purr", "angle": "", "source": source, "template": template, "starred": starred,
            "hidden": False, "used": [], "added": added, "seen": added, "region": "WW"}


class RedditFirst(unittest.TestCase):
    def test_pick_takes_reddit_before_newer_news(self):
        db = {"ideas": [idea("n1", "news", added=9), idea("r1", "reddit", added=1), idea("r2", "reddit", added=2)]}
        self.assertEqual([it["id"] for it in weekly.pick(db, 3, kinds=["what_if"])], ["r2", "r1", "n1"])

    def test_starred_still_first(self):
        db = {"ideas": [idea("r1", "reddit", added=5), idea("s1", "news", starred=True, added=1)]}
        self.assertEqual([it["id"] for it in weekly.pick(db, 2, kinds=["what_if"])], ["s1", "r1"])

    def test_fresh_cards_reddit_first(self):
        db = {"ideas": [idea("n1", "news", added=9), idea("r1", "reddit", added=1)]}
        with mock.patch.object(ideas, "load", return_value=db):
            self.assertEqual([i["id"] for i in ideas.fresh(2)], ["r1", "n1"])


if __name__ == "__main__":
    unittest.main()
