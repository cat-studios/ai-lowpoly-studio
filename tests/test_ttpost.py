"""TikTok drafts (pipeline/ttpost.py): PKCE, chunks, tokens kept, the inbox upload.
python -m unittest discover tests"""
import hashlib
import json
import sys
import tempfile
import unittest
import urllib.parse
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
sys.path.insert(0, str(ROOT / "web"))
import jobsave  # noqa: E402
import schedule  # noqa: E402
import settings as S  # noqa: E402
import ttpost  # noqa: E402

MB = 1024 * 1024
CFG = {"client_key": "ck", "client_secret": "sec", "refresh_token": "rt"}


class Connect(unittest.TestCase):
    def test_consent_page(self):
        url, state, verifier = ttpost.auth_url("http://127.0.0.1:8765/api/tiktok/callback/", CFG)
        q = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(url).query))
        self.assertEqual(q["client_key"], "ck")
        self.assertEqual(q["scope"], "user.info.basic,video.upload")
        self.assertEqual(q["state"], state)
        self.assertEqual(q["code_challenge"], hashlib.sha256(verifier.encode()).hexdigest())   # hex, TikTok desktop
        self.assertNotIn(verifier, url)
        self.assertNotIn("sec", url)

    def test_needs_a_client(self):
        with self.assertRaises(ttpost.TtError):
            ttpost.auth_url("x", {})

    def test_a_stale_settings_page_keeps_the_login(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(S, "SETTINGS_FILE", Path(d) / "s.json"):
            page = S.public_settings(S.load_settings())
            ttpost._store({"refresh_token": "RT1", "connected_as": "lavender"})
            page["tiktok"]["client_key"] = "ck2"
            S.save_settings(page)
            t = S.load_settings()["tiktok"]
            self.assertEqual((t["refresh_token"], t["connected_as"], t["client_key"]), ("RT1", "lavender", "ck2"))
            self.assertEqual(S.public_settings(S.load_settings())["tiktok"]["refresh_token"], S.MASK)

    def test_a_new_refresh_token_is_kept(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(S, "SETTINGS_FILE", Path(d) / "s.json"), \
                mock.patch.object(ttpost, "TOKEN_CACHE", Path(d) / "tok.json"):
            ttpost._store(CFG)
            answer = {"access_token": "AT", "expires_in": 86400, "refresh_token": "rt2"}
            with mock.patch.object(ttpost, "_post_form", return_value=answer) as pf:
                self.assertEqual(ttpost.access_token(), "AT")
                self.assertEqual(S.load_settings()["tiktok"]["refresh_token"], "rt2")
                self.assertEqual(ttpost.access_token(), "AT")       # cached for the new refresh token
                self.assertEqual(pf.call_count, 1)


class Disconnect(unittest.TestCase):
    def test_forgets_the_login(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(S, "SETTINGS_FILE", Path(d) / "s.json"),                 mock.patch.object(ttpost, "TOKEN_CACHE", Path(d) / "tok.json"):
            ttpost._store(dict(CFG, connected_as="lav"))
            with mock.patch.object(ttpost, "access_token", return_value="AT"),                     mock.patch.object(ttpost, "_post_form", side_effect=ttpost.TtError("no")):
                self.assertEqual(ttpost.disconnect(), {"ok": True, "revoked": False})
            t = S.load_settings()["tiktok"]
            self.assertEqual((t["refresh_token"], t["connected_as"], t["client_key"]), ("", "", "ck"))
            self.assertFalse(ttpost.configured())


class Upload(unittest.TestCase):
    def test_small_video_one_chunk(self):
        self.assertEqual(ttpost.chunks(3 * MB), (3 * MB, 1, [(0, 3 * MB - 1)]))

    def test_up_to_64_mb_is_one_chunk(self):
        size = 12 * MB + 5                   # production: chunk_size 10 MB for a 12 MB file was "invalid"
        self.assertEqual(ttpost.chunks(size), (size, 1, [(0, size - 1)]))

    def test_last_chunk_takes_the_rest(self):
        size = 95 * MB + 123
        chunk, n, parts = ttpost.chunks(size)
        self.assertEqual((chunk, n), (10 * MB, 9))
        self.assertEqual(parts[-1], (80 * MB, size - 1))
        self.assertEqual(sum(b - a + 1 for a, b in parts), size)

    def test_problems(self):
        good = {"seconds": 40.0, "width": 1080, "height": 1920}
        self.assertEqual(ttpost.problems(good, 20 * MB), [])
        self.assertTrue(ttpost.problems(dict(good, seconds=1), 1))
        self.assertTrue(ttpost.problems(dict(good, seconds=700), 1))

    def test_error_hint(self):
        msg = ttpost.why({"code": "spam_risk_too_many_pending_share", "message": "too many"})
        self.assertIn("5 drafts", msg)

    def test_post_to_inbox(self):
        calls = []

        def api(method, path, token, body=None, **kw):
            calls.append(path)
            if path.endswith("init/"):
                self.assertEqual(body["source_info"]["source"], "FILE_UPLOAD")
                return {"publish_id": "p1", "upload_url": "https://up"}
            return {"status": "SEND_TO_USER_INBOX"}

        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "v.mp4").write_bytes(b"x" * 1000)
            with mock.patch.object(ttpost, "OUT", root), mock.patch.object(ttpost, "STORE", root / "tt.json"), \
                    mock.patch.object(ttpost, "cfg", return_value=dict(CFG, connected_as="lav")), \
                    mock.patch.object(ttpost, "access_token", return_value="AT"), \
                    mock.patch.object(ttpost, "_api", side_effect=api), \
                    mock.patch.object(ttpost, "upload") as up, \
                    mock.patch.object(ttpost, "report"), \
                    mock.patch.object(ttpost.igpost, "probe", return_value={"seconds": 30.0, "width": 1080, "height": 1920}):
                rec = ttpost.post("v", {"caption": "hello #fyp"}, log=lambda *a: None)
                self.assertEqual(rec["status"], "SEND_TO_USER_INBOX")
                self.assertTrue(up.called)
                self.assertEqual(json.loads((root / "tt.json").read_text())["v"][0]["caption"], "hello #fyp")
                self.assertEqual(ttpost.sent_today(), 1)
        self.assertEqual(calls, ["post/publish/inbox/video/init/", "post/publish/status/fetch/"])

    def test_wired_in(self):
        self.assertEqual(schedule.PLATFORMS["tiktok"]["script"], "ttpost.py")
        self.assertIn("tiktok", jobsave.ASK_FIRST)


if __name__ == "__main__":
    unittest.main()
