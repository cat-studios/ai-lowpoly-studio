"""Keeping the Instagram token alive (igreply.renew_token) - mocked, nothing is sent."""
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import igreply  # noqa: E402

DAY = 86400


class Renew(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = Path(self.tmp.name)
        self.settings = d / "settings.json"
        self.settings.write_text(json.dumps({"instagram": {"token": "IGold", "user_id": "1"}, "look": {"x": 1}}))
        self.p = [mock.patch.object(igreply, "TOKEN_STATE", d / "token.json"),
                  mock.patch.object(igreply.S, "SETTINGS_FILE", self.settings),
                  mock.patch.object(igreply, "creds", side_effect=lambda c=None: (
                      json.loads(self.settings.read_text())["instagram"]["token"], "1"))]
        for p in self.p:
            p.start()

    def tearDown(self):
        for p in self.p:
            p.stop()
        self.tmp.cleanup()

    def answer(self, body):
        return mock.patch("urllib.request.urlopen", return_value=mock.MagicMock(
            __enter__=lambda s: io.BytesIO(json.dumps(body).encode()), __exit__=lambda *a: False))

    def test_not_due_for_a_week(self):
        t0 = 1_000_000.0
        igreply.token_state(now=t0)
        with mock.patch("urllib.request.urlopen") as u:
            igreply.renew_token(log=lambda *_: None, now=t0 + 3 * DAY)
            u.assert_not_called()

    def test_renews_and_saves_only_the_token(self):
        t0 = 1_000_000.0
        igreply.token_state(now=t0)
        with self.answer({"access_token": "IGnew", "expires_in": 5184000}):
            st = igreply.renew_token(log=lambda *_: None, now=t0 + 8 * DAY)
        raw = json.loads(self.settings.read_text())
        self.assertEqual(raw["instagram"], {"token": "IGnew", "user_id": "1"})
        self.assertEqual(raw["look"], {"x": 1})
        self.assertEqual(st["renewed"], t0 + 8 * DAY)
        self.assertNotIn("error", st)
        with mock.patch("urllib.request.urlopen") as u:       # fresh again: nothing for a week
            igreply.renew_token(log=lambda *_: None, now=t0 + 9 * DAY)
            u.assert_not_called()

    def test_failure_waits_before_trying_again(self):
        t0 = 1_000_000.0
        igreply.token_state(now=t0)
        with mock.patch("urllib.request.urlopen", side_effect=OSError("down")):
            st = igreply.renew_token(log=lambda *_: None, now=t0 + 8 * DAY)
        self.assertIn("down", st["error"])
        with mock.patch("urllib.request.urlopen") as u:
            igreply.renew_token(log=lambda *_: None, now=t0 + 8 * DAY + 3600)
            u.assert_not_called()

    def test_facebook_tokens_are_left_alone(self):
        self.settings.write_text(json.dumps({"instagram": {"token": "EAAold", "user_id": "1"}}))
        igreply.token_state(now=1.0)
        with mock.patch("urllib.request.urlopen") as u:
            igreply.renew_token(log=lambda *_: None, now=30 * DAY)
            u.assert_not_called()


if __name__ == "__main__":
    unittest.main()
