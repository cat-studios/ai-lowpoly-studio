"""📸 Posting to Instagram from the studio (pipeline/igpost.py) - everything mocked, nothing is sent."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import igpost  # noqa: E402

GOOD = {"seconds": 40.0, "fps": 30.0, "width": 1080, "height": 1920, "vcodec": "h264", "pix": "yuv420p",
        "acodec": "aac", "rate": 44100}


class Spec(unittest.TestCase):
    def test_good_video(self):
        self.assertEqual(igpost.spec_problems(GOOD, 50 * 1048576), [])

    def test_problems(self):
        bad = dict(GOOD, seconds=2.0, fps=12.0, vcodec="vp9", width=2160)
        self.assertEqual(len(igpost.spec_problems(bad, 400 * 1048576)), 5)


class Container(unittest.TestCase):
    def test_trial_reel(self):
        b = igpost.container_body({"caption": "hi", "trial": True, "graduation": "manual", "thumb_offset": 1500},
                                  "https://z/u/a.mp4")
        self.assertEqual(b["media_type"], "REELS")
        self.assertEqual(b["video_url"], "https://z/u/a.mp4")
        self.assertEqual(b["trial_params"], {"graduation_strategy": "MANUAL"})
        self.assertEqual(b["thumb_offset"], 1500)

    def test_plain_reel_resumable(self):
        b = igpost.container_body({"caption": "x", "cover_url": "https://z/c.jpg", "thumb_offset": 5})
        self.assertEqual(b["upload_type"], "resumable")
        self.assertNotIn("trial_params", b)
        self.assertNotIn("thumb_offset", b)          # cover_url wins
        self.assertEqual(igpost.container_body({"trial": True, "graduation": "??"}, "u")["trial_params"],
                         {"graduation_strategy": "SS_PERFORMANCE"})


class Post(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        out = Path(self.tmp.name)
        (out / "v.mp4").write_bytes(b"x")
        self.patches = [mock.patch.object(igpost, "OUT", out), mock.patch.object(igpost, "STORE", out / "instagram.json"),
                        mock.patch.object(igpost, "reels_copy", return_value=out / "v.mp4"),
                        mock.patch("postiz.cover_for", return_value=(None, 2500, "frame")),
                        mock.patch.object(igpost, "report")]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()

    def test_needs_zipline_for_instagram_login(self):
        with mock.patch("igreply.creds", return_value=("IGtoken", "1")), mock.patch("zipline.configured", return_value=False):
            with self.assertRaises(igpost.PostError):
                igpost.post("v", {"caption": "c"}, log=lambda *_: None)

    def test_whole_flow(self):
        sent, calls = [], []
        status = iter([{"status_code": "IN_PROGRESS"}, {"status_code": "FINISHED"}])

        def json_call(path, token, body):
            sent.append((path, body))
            return {"id": "C1"} if path.endswith("/media") else {"id": "M1"}

        def call(method, path, token, **p):
            calls.append((method, path, p))
            if path == "C1":
                return next(status)
            if path == "M1":
                return {"permalink": "https://instagram.com/reel/x"}
            return {"id": "cm"}

        with mock.patch("igreply.creds", return_value=("IGtoken", "1")), mock.patch("zipline.configured", return_value=True), \
                mock.patch("zipline.upload", return_value="https://z/u/v.mp4"), \
                mock.patch("igreply._json_call", side_effect=json_call), mock.patch("igreply._call", side_effect=call), \
                mock.patch("stats.update") as upd:
            rec = igpost.post("v", {"caption": "c", "trial": True, "graduation": "MANUAL", "comment": "Q?"},
                              log=lambda *_: None, sleep=lambda s: None)
        self.assertEqual(sent[0][0], "1/media")
        self.assertEqual(sent[0][1]["trial_params"], {"graduation_strategy": "MANUAL"})
        self.assertEqual(sent[0][1]["thumb_offset"], 2500)
        self.assertEqual(sent[1], ("1/media_publish", {"creation_id": "C1"}))
        self.assertIn(("POST", "M1/comments", {"message": "Q?"}), calls)
        self.assertEqual(rec["permalink"], "https://instagram.com/reel/x")
        self.assertTrue(rec["trial"])
        upd.assert_called_once()
        self.assertEqual(igpost.posted("v")["media_id"], "M1")

    def test_processing_error(self):
        with mock.patch("igreply._call", return_value={"status_code": "ERROR", "status": "bad"}):
            with self.assertRaises(igpost.PostError):
                igpost.wait_ready("C1", "t", log=lambda *_: None, sleep=lambda s: None)


if __name__ == "__main__":
    unittest.main()
