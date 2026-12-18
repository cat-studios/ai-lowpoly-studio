"""▶ YouTube -> 💬 Discord: the link + a message posted to a channel's webhook after an upload (pipeline/ytpost.py).
python -m unittest discover tests"""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
sys.path.insert(0, str(ROOT / "web"))
import settings as S  # noqa: E402
import ytpost  # noqa: E402
import method  # noqa: E402

# tests never read your "Good method video" approvals (output/method_ok.json): a file that isn't there
_NO_OK = mock.patch.object(method, "OK_FILE", Path(__file__).resolve().parent / "_none" / "method_ok.json")
setUpModule, tearDownModule = _NO_OK.start, _NO_OK.stop


HOOK = "https://discord.com/api/webhooks/123456/abcDEF-token"
CFG = {"client_id": "c", "client_secret": "s", "refresh_token": "r", "discord": True, "discord_webhook": HOOK}


class Webhook(unittest.TestCase):
    def test_only_discord_webhooks(self):
        self.assertTrue(ytpost.webhook_ok(HOOK))
        self.assertTrue(ytpost.webhook_ok("https://discordapp.com/api/webhooks/1/x"))
        for bad in ("", "http://discord.com/api/webhooks/1/x", "https://evil.com/api/webhooks/1/x",
                    "https://discord.com/channels/1/2", "https://discord.com.evil.com/api/webhooks/1/x"):
            self.assertFalse(ytpost.webhook_ok(bad), bad)

    def test_switch(self):
        self.assertTrue(ytpost.discord_on(CFG))
        self.assertFalse(ytpost.discord_on(dict(CFG, discord=False)))
        self.assertFalse(ytpost.discord_on(dict(CFG, discord_webhook="")))

    def test_message(self):
        self.assertEqual(ytpost.discord_message("New video!", "https://y/1"), "New video!\nhttps://y/1")
        self.assertEqual(ytpost.discord_message("New: **{title}**", "https://y/1", "Cats"), "New: **Cats**\nhttps://y/1")
        self.assertEqual(ytpost.discord_message("Watch {url} now", "https://y/1"), "Watch https://y/1 now")
        self.assertEqual(ytpost.discord_message("", "https://y/1"), "https://y/1")
        self.assertLessEqual(len(ytpost.discord_message("x" * 5000, "https://y/1")), 2000)

    def test_sent_without_pings(self):
        sent = {}

        class Resp:
            def __enter__(self):
                return self

            def __exit__(self, *a):
                return False

            def read(self):
                return b"{}"

        def fake(req, timeout=0):
            sent["url"], sent["body"] = req.full_url, json.loads(req.data)
            return Resp()

        with mock.patch.object(ytpost.urllib.request, "urlopen", side_effect=fake):
            self.assertTrue(ytpost.tell_discord("@everyone new video", "https://y/1", c=CFG))
        self.assertEqual(sent["url"], HOOK + "?wait=true")
        self.assertEqual(sent["body"]["allowed_mentions"], {"parse": []})
        self.assertIn("https://y/1", sent["body"]["content"])

    def test_a_secret(self):
        self.assertIn(("youtube", "discord_webhook"), S.SECRETS)


class AfterUpload(unittest.TestCase):
    def run_post(self, spec, privacy="public", cfg=CFG, fail=False):
        told = []

        def tell(text, url, title="", c=None, log=print):
            if fail:
                raise ytpost.YtError("Discord said no (404)")
            told.append((text, url, title))
            return True

        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "v.mp4").write_bytes(b"x" * 100)
            with mock.patch.object(ytpost, "OUT", root), mock.patch.object(ytpost, "STORE", root / "yt.json"), \
                    mock.patch.object(ytpost, "QUOTA", root / "q.json"), \
                    mock.patch.object(ytpost, "cfg", return_value=cfg), \
                    mock.patch.object(ytpost, "access_token", return_value="AT"), \
                    mock.patch.object(ytpost, "upload", return_value={"id": "VID"}), \
                    mock.patch.object(ytpost, "tell_discord", side_effect=tell), \
                    mock.patch.object(ytpost, "report"), \
                    mock.patch.object(ytpost.igpost, "probe", return_value={"seconds": 30.0, "width": 1080, "height": 1920}), \
                    mock.patch("postiz.cover_for", return_value=(None, 0, None)), \
                    mock.patch("stats.update"):
                rec = ytpost.post("v", dict(spec, privacy=privacy), log=lambda *a: None)
        return rec, told

    def test_link_goes_to_discord(self):
        rec, told = self.run_post({"title": "Cats", "discord": "New video: **{title}**"})
        self.assertEqual(told, [("New video: **{title}**", "https://youtube.com/shorts/VID", "Cats")])
        self.assertTrue(rec["discord"])

    def test_not_asked_not_private_not_fatal(self):
        self.assertEqual(self.run_post({"title": "Cats", "discord": ""})[1], [])
        self.assertEqual(self.run_post({"title": "Cats", "discord": "hi"}, privacy="private")[1], [])
        self.assertEqual(self.run_post({"title": "Cats", "discord": "hi"}, cfg=dict(CFG, discord_webhook=""))[1], [])
        rec, _ = self.run_post({"title": "Cats", "discord": "hi"}, fail=True)
        self.assertIn("404", rec["discord_error"])                  # the upload itself still counts

    def test_calendar_spec_has_the_message(self):
        import schedule_web
        with mock.patch.object(ytpost, "cfg", return_value=CFG), \
                mock.patch.object(ytpost, "caption", return_value={"title": "T", "discord": "Look!"}):
            self.assertEqual(schedule_web.spec_for("v", "youtube")["discord"], "Look!")
        with mock.patch.object(ytpost, "cfg", return_value=dict(CFG, discord=False)), \
                mock.patch.object(ytpost, "caption", return_value={"title": "T", "discord": "Look!"}):
            self.assertEqual(schedule_web.spec_for("v", "youtube")["discord"], "")


if __name__ == "__main__":
    unittest.main()
