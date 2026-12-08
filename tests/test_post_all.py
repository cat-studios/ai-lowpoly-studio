"""🚀 Post everywhere: Instagram, Facebook and YouTube now, never TikTok (web/schedule_web.post_all).
python -m unittest discover tests"""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
sys.path.insert(0, str(ROOT / "web"))
import schedule  # noqa: E402
import schedule_web as W  # noqa: E402


class PostEverywhere(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        (root / "output").mkdir()
        (root / "output" / "v.mp4").write_bytes(b"x")
        self.p = [mock.patch.object(schedule, "ROOT", root),
                  mock.patch.object(schedule, "STORE", root / "output" / "s.json"),
                  mock.patch.object(schedule, "SPECS", root / "build"),
                  mock.patch.object(W.SV, "OUTPUT", root / "output"),
                  mock.patch.object(W, "spec_for", side_effect=lambda k, p: {"caption": p}),
                  mock.patch.object(W, "_not_ready", side_effect=lambda p: "" if p != "youtube" else "not connected"),
                  mock.patch.object(W, "_start", side_effect=lambda item: "J-" + item["platform"]),
                  mock.patch.object(W, "_state", return_value=None),
                  mock.patch.object(W.threading, "Thread", side_effect=self.now)]
        for x in self.p:
            x.start()

    @staticmethod
    def now(target, args=(), daemon=None):
        return mock.Mock(start=lambda: target(*args))

    def tearDown(self):
        for x in self.p:
            x.stop()
        self.tmp.cleanup()

    def test_never_tiktok(self):
        self.assertNotIn("tiktok", W.POST_ALL)
        self.assertEqual(set(W.post_all_plan("v")), {"instagram", "facebook", "youtube"})

    def test_ready_ones_post_now(self):
        plan = W.post_all("v", log=lambda *a: None)
        self.assertFalse(plan["youtube"]["go"])
        got = {i["platform"]: i for i in schedule.items(video="v")}
        self.assertEqual(set(got), {"instagram", "facebook"})
        self.assertTrue(all(i["status"] == "posting" for i in got.values()))   # the jobs started at once
        self.assertEqual(got["instagram"]["spec"]["caption"], "instagram")
        self.assertFalse(got["instagram"]["spec"]["trial"])                  # not a trial reel unless ticked

    def test_only_the_ticked_platforms(self):
        W.post_all("v", platforms=["tiktok", "facebook", "nowhere"], log=lambda *a: None)
        self.assertEqual({i["platform"] for i in schedule.items(video="v")}, {"tiktok", "facebook"})
        self.assertIn("tiktok", W.post_all_plan("v", W.POST_TO))

    def test_trial_only_when_ticked(self):
        W.post_all("v", trial=True, log=lambda *a: None)
        self.assertTrue(schedule.items(video="v", platform="instagram")[0]["spec"]["trial"])

    def test_a_waiting_post_goes_now_with_its_caption(self):
        it = schedule.add("v", "instagram", None, {"caption": "mine"})
        self.assertEqual(W.post_all_plan("v")["instagram"]["item"], it["id"])
        W.post_all("v", log=lambda *a: None)
        ig = schedule.items(video="v", platform="instagram")
        self.assertEqual(len(ig), 1)
        self.assertEqual(ig[0]["spec"]["caption"], "mine")
        self.assertEqual(ig[0]["status"], "posting")

    def test_scheduled_for_later(self):
        import time
        old = schedule.add("v", "facebook", None, {"caption": "mine"})
        at = time.time() + 7200
        W.post_all("v", at, log=lambda *a: None)
        got = {i["platform"]: i for i in schedule.items(video="v")}
        self.assertEqual(set(got), {"instagram", "facebook"})
        self.assertTrue(all(i["status"] == "waiting" and i["at"] == at for i in got.values()))   # not posted yet
        self.assertEqual(got["facebook"]["id"], old["id"])                    # the waiting one moved, caption kept
        self.assertEqual(got["facebook"]["spec"]["caption"], "mine")
        with self.assertRaises(ValueError):
            W.post_all("v", 1000)                                             # in the past

    def test_already_posted_skipped(self):
        with mock.patch.object(W, "_posted", side_effect=lambda k, p: {"id": 1} if p == "facebook" else None):
            plan = W.post_all_plan("v")
        self.assertEqual(plan["facebook"]["why"], "already posted")
        self.assertTrue(plan["instagram"]["go"])

    def test_nothing_ready(self):
        with mock.patch.object(W, "_not_ready", return_value="not set up"):
            with self.assertRaises(ValueError):
                W.post_all("v")
        with self.assertRaises(ValueError):
            W.post_all("nope")


if __name__ == "__main__":
    unittest.main()
