"""Posting to the Facebook Page (pipeline/fbpost.py), its calendar entry and Stats.  python -m unittest discover tests"""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import fbpost  # noqa: E402
import schedule  # noqa: E402
import stats  # noqa: E402
import weekly  # noqa: E402

GOOD = {"seconds": 40.0, "fps": 30.0, "width": 1080, "height": 1920, "vcodec": "h264", "pix": "yuv420p",
        "acodec": "aac", "rate": 48000}


class Spec(unittest.TestCase):
    def test_reel_limits(self):
        self.assertEqual(fbpost.problems(GOOD, 10 << 20), [])
        self.assertTrue(fbpost.problems(dict(GOOD, seconds=120), 10 << 20))
        self.assertTrue(fbpost.problems(dict(GOOD, width=1920, height=1080), 10 << 20))
        self.assertTrue(fbpost.problems(dict(GOOD, width=270, height=480), 10 << 20))

    def test_a_video_post_takes_longer_and_wide_videos(self):
        self.assertEqual(fbpost.problems(dict(GOOD, seconds=120, width=1920, height=1080), 10 << 20, "video"), [])


class Pages(unittest.TestCase):
    def test_the_only_page(self):
        with mock.patch.object(fbpost, "call", return_value={"data": [{"id": "77", "name": "Cat Page"}]}):
            self.assertEqual(fbpost.page_id("EAAx", {}), "77")

    def test_several_pages_need_a_pick(self):
        two = {"data": [{"id": "1", "name": "A"}, {"id": "2", "name": "B"}]}
        with mock.patch.object(fbpost, "call", return_value=two):
            with self.assertRaises(fbpost.FbError):
                fbpost.page_id("EAAx", {})
            self.assertEqual(fbpost.page_id("EAAx", {"page_id": "2"}), "2")

    def test_instagram_login_tokens_cant(self):
        with self.assertRaises(fbpost.FbError):
            fbpost.pages("IGQx")


class Post(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        (root / "v.mp4").write_bytes(b"x")
        self.calls = []

        def call(method, path, token, hide=(), **params):
            self.calls.append((method, path, params))
            if path.endswith("video_reels") and params.get("upload_phase") == "start":
                return {"video_id": "V1"}
            if params.get("fields") == "status":
                return {"status": {"video_status": "ready", "publishing_phase": {"status": "complete"}}}
            if params.get("fields") == "permalink_url":
                return {"permalink_url": "/reel/V1"}
            return {"success": True}
        self.patches = [
            mock.patch.object(fbpost, "OUT", root), mock.patch.object(fbpost, "STORE", root / "facebook.json"),
            mock.patch.object(fbpost, "user_token", lambda: "EAAuser"),
            mock.patch.object(fbpost, "page_token", lambda t: ("P1", "Cat Page", "PAGETOKEN")),
            mock.patch.object(fbpost, "call", side_effect=call),
            mock.patch.object(fbpost, "_rupload", lambda *a: {"success": True}),
            mock.patch.object(fbpost, "upload_video", lambda *a: "V2"),
            mock.patch.object(fbpost, "set_thumbnail", lambda *a: {}),
            mock.patch.object(fbpost.igpost, "probe", lambda p: GOOD),
            mock.patch.object(fbpost.igpost, "reels_copy", lambda k, m, log: m),
            mock.patch("postiz.cover_for", lambda *a: (None, None, "")),
            mock.patch("stats.update", lambda *a: None),
            mock.patch.object(fbpost, "report", lambda *a: None),
        ]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()

    def test_a_reel(self):
        rec = fbpost.post("v", {"as": "reel", "caption": "hi", "title": "T", "comment": "Q?"}, log=lambda *a: None,
                          sleep=lambda s: None)
        self.assertEqual(rec["video_id"], "V1")
        self.assertEqual(rec["permalink"], "https://www.facebook.com/reel/V1")
        fin = [c for c in self.calls if c[2].get("upload_phase") == "finish"]
        self.assertEqual(fin[0][2]["video_state"], "PUBLISHED")
        self.assertEqual(fin[0][2]["description"], "hi")
        self.assertIn(("POST", "V1/comments", {"message": "Q?"}), self.calls)
        self.assertEqual(fbpost.posted("v")["as"], "reel")

    def test_a_video_post_is_the_default(self):
        with mock.patch.object(fbpost, "cfg", lambda: {}):
            rec = fbpost.post("v", {"caption": "hi"}, log=lambda *a: None, sleep=lambda s: None)
        self.assertEqual((rec["video_id"], rec["as"]), ("V2", "video"))
        self.assertFalse([c for c in self.calls if "video_reels" in c[1]])


class Calendar(unittest.TestCase):
    def test_platforms(self):
        self.assertEqual(schedule.PLATFORMS["facebook"]["script"], "fbpost.py")
        self.assertEqual(weekly.calendar_for({"calendar": "both"}), "instagram,facebook")
        self.assertEqual(weekly.calendar_for({"calendar": "instagram,facebook"}), "instagram,facebook")
        self.assertEqual(weekly.calendar_for({"calendar": "facebook"}), "facebook")
        self.assertIsNone(weekly.calendar_for({"calendar": "myspace"}))

    def test_posts_made_straight_away_show_on_the_month(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "output").mkdir()
            (root / "output" / "facebook.json").write_text(json.dumps({"v": [{"at": 1764979200, "permalink": "u"}]}))
            with mock.patch.object(schedule, "ROOT", root), mock.patch.object(schedule, "STORE", root / "s.json"):
                items = schedule.month(2025, 12)
                self.assertEqual([(i["platform"], i["video"]) for i in items], [("facebook", "v")])
                self.assertEqual(schedule._posted_record({"platform": "facebook", "video": "v"})["permalink"], "u")


class Numbers(unittest.TestCase):
    def test_insights(self):
        ins = [{"name": "blue_reels_play_count", "values": [{"value": 1500}]},
               {"name": "post_video_likes_by_reaction_type", "values": [{"value": {"REACTION_LIKE": 30, "REACTION_LOVE": 5}}]},
               {"name": "post_video_social_actions", "values": [{"value": {"share": 4, "comment": 2}}]}]
        self.assertEqual(fbpost and stats.fb_numbers(ins, {}), {"views": 1500, "likes": 35, "shares": 4, "comments": 2})

    def test_summaries_fill_the_gaps(self):
        n = stats.fb_numbers([], {"likes": {"summary": {"total_count": 9}}, "comments": {"summary": {"total_count": 1}}})
        self.assertEqual(n, {"likes": 9, "comments": 1})



class NoPages(unittest.TestCase):
    def test_says_what_is_missing(self):
        def call(method, path, token, **k):
            if path == "me/accounts":
                return {"data": []}
            if path == "me/permissions":
                return {"data": [{"permission": "instagram_basic", "status": "granted"},
                                 {"permission": "pages_show_list", "status": "declined"}]}
            return {"name": "LowPoly Studio System User"}
        with mock.patch.object(fbpost, "call", call), mock.patch.object(fbpost, "user_token", lambda: "EAAx"),                 mock.patch.object(fbpost, "cfg", lambda: {}):
            r = fbpost.check()
        self.assertFalse(r["ok"])
        self.assertIn("missing pages_show_list, pages_manage_posts, pages_read_engagement", r["error"])
        self.assertIn("assign your Page", r["error"])

if __name__ == "__main__":
    unittest.main()
