"""The Ideas page's pull buttons (2026-12-05): everything, or one source at a time."""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web"))

import ideas  # noqa: E402
import ideas_web  # noqa: E402


class OneSource(unittest.TestCase):
    def test_only_that_source_even_when_off(self):
        cfg = {k: True for k, _ in ideas.SOURCES.values() if k} | {"bluesky": False}
        with mock.patch.object(ideas, "bluesky_trending", return_value=[{"text": "cats", "source": "bluesky",
                                                                          "region": "WW"}]) as bs, \
                mock.patch.object(ideas, "hackernews") as hn, mock.patch.object(ideas, "google_trends") as gt:
            got = ideas.gather(lambda m: 0, cfg, only="bluesky")
        bs.assert_called_once()
        hn.assert_not_called()
        gt.assert_not_called()
        self.assertEqual(len(got), 1)

    def test_pulled_times(self):
        db = {"ideas": []}
        with mock.patch.object(ideas, "gather", return_value=[]), mock.patch.object(ideas, "load", return_value=db), \
                mock.patch.object(ideas, "save"), mock.patch("progress.report"):
            ideas.fetch(lambda m: 0, only="reddit")
            self.assertIn("reddit", db["pulled"])
            self.assertNotIn("fetched", db)              # one source doesn't reset the 12-hour clock
            ideas.fetch(lambda m: 0)
            self.assertIn("fetched", db)
            self.assertIn("hackernews", db["pulled"])
            self.assertNotIn("mine", db["pulled"])

    def test_unknown_source_refused(self):
        with self.assertRaises(SystemExit):
            ideas.fetch(lambda m: 0, only="myspace")


class Jobs(unittest.TestCase):
    class Job:
        def __init__(self, kind, title, cmd):
            self.kind, self.title, self.cmd, self.status = kind, title, cmd, "queued"

    def test_one_job_per_source(self):
        jobs = {}

        def submit(j):
            jobs[len(jobs)] = j
            return j
        a = ideas_web.start_fetch(submit, self.Job, Path("."), jobs, "reddit")
        self.assertIs(ideas_web.start_fetch(submit, self.Job, Path("."), jobs, "reddit"), a)
        b = ideas_web.start_fetch(submit, self.Job, Path("."), jobs, "bluesky")
        self.assertIsNot(a, b)
        self.assertEqual(a.cmd[-1], "reddit")
        self.assertIn("Reddit", a.title)
        full = ideas_web.start_fetch(submit, self.Job, Path("."), jobs)
        self.assertEqual(full.cmd[-1], "fetch")
        self.assertIs(ideas_web.start_fetch(submit, self.Job, Path("."), jobs, "nasa"), full)   # a full one covers it


if __name__ == "__main__":
    unittest.main()
