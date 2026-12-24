"""Instagram comment-keyword auto-reply (pipeline/igreply.py), the end card's keyword and Postiz trial reels."""
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import igreply  # noqa: E402
import postiz  # noqa: E402
import run_episode  # noqa: E402


class Keywords(unittest.TestCase):
    def test_pick_word(self):
        self.assertEqual(igreply.pick_word("What is inside a volcano?"), "VOLCANO")
        self.assertEqual(igreply.pick_word("Why?"), "CAT")

    def test_says_word(self):
        self.assertTrue(igreply.says_word("volcano 🔥🔥", "VOLCANO"))
        self.assertTrue(igreply.says_word("Volcano!", "VOLCANO"))
        self.assertFalse(igreply.says_word("volcanoes are cool", "VOLCANO"))
        self.assertFalse(igreply.says_word("", "VOLCANO"))

    def test_resolve_cta(self):
        self.assertIsNone(igreply.resolve_cta(None, "x"))
        with mock.patch.object(igreply, "cfg", return_value={"cta_auto": False}):
            self.assertIsNone(igreply.resolve_cta("auto", "What is a volcano?"))
        with mock.patch.object(igreply, "cfg", return_value={"cta_auto": True, "cta_chance": 100, "cta_gift": "facts"}):
            self.assertEqual(igreply.resolve_cta("auto", "What is a volcano?"),
                             {"word": "VOLCANO", "gift": "facts", "message": ""})
        c = igreply.resolve_cta({"word": "lava!", "gift": "nope"}, "t")
        self.assertEqual((c["word"], c["gift"]), ("LAVA", "text"))
        self.assertEqual(igreply.resolve_cta({"word": ""}, "Giant squid")["word"], "GIANT")

    def test_line(self):
        self.assertEqual(igreply.cta_line({"word": "LAVA", "gift": "wallpaper"}),
                         "Comment LAVA and I'll send you the wallpaper!")

    def test_end_card(self):
        b = run_episode.cta_brand({"end_text": "Follow!"}, {"cta": {"word": "lava"}})
        self.assertEqual(b["end_text"], "Follow!\nCOMMENT LAVA")
        self.assertEqual(run_episode.cta_brand({"end_text": ""}, {"cta": {"word": "lava"}})["end_text"], "COMMENT LAVA")
        self.assertEqual(run_episode.cta_brand({"end_text": "Hi"}, {})["end_text"], "Hi")


class TrialReels(unittest.TestCase):
    def test_settings(self):
        off = postiz.settings_for("instagram", "instagram", {}, {})
        self.assertFalse(off["is_trial_reel"])
        self.assertNotIn("graduation_strategy", off)
        on = postiz.settings_for("instagram", "instagram", {}, {"trial_reels": True, "graduation": "manual"})
        self.assertTrue(on["is_trial_reel"])
        self.assertEqual(on["graduation_strategy"], "MANUAL")


class RunOnce(unittest.TestCase):
    def test_answers_keyword_comments_once(self):
        now = time.time()
        stamp = time.strftime("%Y-%m-%dT%H:%M:%S+0000", time.gmtime(now - 3600))
        old = time.strftime("%Y-%m-%dT%H:%M:%S+0000", time.gmtime(now - 9 * 86400))
        ep = {"title": "Volcano", "cta": {"word": "LAVA", "gift": "text", "message": "Here you go!"}}
        calls, db = [], {"replied": {}, "runs": []}

        def fake_call(method, path, token, **p):
            calls.append((method, path))
            if path.endswith("/media"):
                return {"data": [{"id": "p1", "caption": "Comment LAVA and I'll DM you", "timestamp": stamp,
                                  "username": "me"}]}
            if path.endswith("/comments"):
                return {"data": [{"id": "c1", "text": "lava pls", "timestamp": stamp, "username": "fan"},
                                 {"id": "c2", "text": "nice", "timestamp": stamp, "username": "fan2"},
                                 {"id": "c3", "text": "LAVA", "timestamp": old, "username": "late"},
                                 {"id": "c4", "text": "LAVA", "timestamp": stamp, "username": "me"}]}
            return {"id": "r"}

        dms = []
        with mock.patch.object(igreply, "cfg", return_value={"token": "t", "user_id": "u", "public_reply": True}), \
                mock.patch.object(igreply, "videos_with_cta", return_value={"volcano": (ep, igreply.cta_of(ep))}), \
                mock.patch.object(igreply, "_call", side_effect=fake_call), \
                mock.patch.object(igreply, "_json_call", side_effect=lambda path, tok, body: dms.append(body) or {}), \
                mock.patch.object(igreply, "load", return_value=db), mock.patch.object(igreply, "save"), \
                mock.patch.object(igreply, "GAP", 0), mock.patch("stats.load", return_value={"videos": {}}):
            r = igreply.run_once(log=lambda *_: None, now=now)
            self.assertEqual(r["replied"], 1)
            self.assertEqual(dms[0]["recipient"], {"comment_id": "c1"})
            self.assertIn(("POST", "c1/replies"), calls)
            self.assertNotIn("c2", db["replied"])
            self.assertFalse(db["replied"]["c3"]["ok"])           # too old for a DM: remembered, not sent
            self.assertNotIn("c4", db["replied"])                 # my own comment
            r2 = igreply.run_once(log=lambda *_: None, now=now)   # the next run doesn't answer c1 again
            self.assertEqual(r2["replied"], 0)
            self.assertEqual(len(dms), 1)

    def test_replies_read_and_hidden_ones_counted(self):
        # production 2026-12-07: the MONEY post had comments_count 2 but /comments gave only her own first comment
        now = time.time()
        stamp = time.strftime("%Y-%m-%dT%H:%M:%S+0000", time.gmtime(now - 3600))
        ep = {"title": "Money", "cta": {"word": "MONEY", "gift": "text", "message": "hi"}}
        db, dms = {"replied": {}, "runs": []}, []

        def fake_call(method, path, token, **p):
            if path.endswith("/media"):
                return {"data": [{"id": "p1", "caption": "Comment MONEY", "timestamp": stamp, "comments_count": 4}]}
            if path.endswith("/comments"):
                return {"data": [{"id": "c1", "text": "Your guess?", "timestamp": stamp, "username": "me",
                                  "replies": {"data": [{"id": "r1", "text": "money!", "timestamp": stamp,
                                                        "username": "fan"}]}}]}
            return {"id": "r"}
        with mock.patch.object(igreply, "cfg", return_value={"token": "t", "user_id": "u", "username": "me"}), \
                mock.patch.object(igreply, "videos_with_cta", return_value={"money": (ep, igreply.cta_of(ep))}), \
                mock.patch.object(igreply, "_call", side_effect=fake_call), \
                mock.patch.object(igreply, "_json_call", side_effect=lambda path, tok, body: dms.append(body) or {}), \
                mock.patch.object(igreply, "load", return_value=db), mock.patch.object(igreply, "save"), \
                mock.patch.object(igreply, "GAP", 0), mock.patch("stats.load", return_value={"videos": {}}):
            r = igreply.run_once(log=lambda *_: None, now=now)
        self.assertEqual(dms[0]["recipient"], {"comment_id": "r1"})     # the reply under her comment got the DM
        self.assertEqual(r["unseen"], 2)                                 # 4 counted, 2 shown

    def test_dm_goes_to_the_account_id_and_a_failed_one_is_retried(self):
        self.assertEqual(igreply.dm_path("IGabc", "178"), "178")       # Instagram login: never "me"
        self.assertEqual(igreply.dm_path("EAAB", "178"), "178")        # a Facebook-login token too (production)
        self.assertEqual(igreply.dm_path("EAAB", ""), "me")
        now = time.time()
        stamp = time.strftime("%Y-%m-%dT%H:%M:%S+0000", time.gmtime(now - 60))
        ep = {"title": "Cats", "cta": {"word": "GRAVITY", "gift": "text", "message": "hi"}}
        db = {"replied": {"c1": {"at": now - 300, "user": "fan", "ok": False, "dm": False, "public": True,
                                 "why": "Instagram said no (400)"}}, "runs": []}
        paths, publics = [], []

        def fake_call(method, path, token, **p):
            if path.endswith("/media"):
                return {"data": [{"id": "p1", "caption": "Comment GRAVITY", "timestamp": stamp}]}
            if path.endswith("/comments"):
                return {"data": [{"id": "c1", "text": "gravity", "timestamp": stamp, "username": "fan"}]}
            publics.append(path)
            return {"id": "r"}

        with mock.patch.object(igreply, "cfg", return_value={"token": "IGtok", "user_id": "178", "public_reply": True}), \
                mock.patch.object(igreply, "videos_with_cta", return_value={"cats": (ep, igreply.cta_of(ep))}), \
                mock.patch.object(igreply, "_call", side_effect=fake_call), \
                mock.patch.object(igreply, "_json_call", side_effect=lambda path, tok, body: paths.append(path) or {}), \
                mock.patch.object(igreply, "load", return_value=db), mock.patch.object(igreply, "save"), \
                mock.patch.object(igreply, "GAP", 0), mock.patch("stats.load", return_value={"videos": {}}):
            igreply.run_once(log=lambda *_: None, now=now)
        self.assertEqual(paths, ["178/messages"])
        self.assertEqual(publics, [])                                   # its public reply was already there
        self.assertTrue(db["replied"]["c1"]["ok"])
        self.assertEqual(db["replied"]["c1"]["tries"], 2)

    def test_retry_failed_gives_tries_back(self):
        now = time.time()
        db = {"replied": {"a": {"at": now, "ok": False, "tries": 3}, "b": {"at": now, "ok": True},
                          "c": {"at": now, "ok": False, "why": "older than 7 days"}}, "runs": []}
        with mock.patch.object(igreply, "load", return_value=db), mock.patch.object(igreply, "save"):
            self.assertEqual(igreply.retry_failed(now=now), 1)
        self.assertEqual(db["replied"]["a"]["tries"], 0)

    def test_no_token(self):
        with mock.patch.object(igreply, "cfg", return_value={}):
            self.assertTrue(igreply.run_once(log=lambda *_: None)["errors"])


class Privacy(unittest.TestCase):
    def test_old_records_forgotten_and_forget_one_person(self):
        now = time.time()
        db = {"replied": {"a": {"at": now - 100 * 86400, "user": "old"}, "b": {"at": now, "user": "Fan"},
                          "c": {"at": now, "user": "other"}}, "runs": []}
        written = {}
        with mock.patch.object(igreply.S, "write_json", side_effect=lambda p, d: written.update(d)):
            igreply.save(db, now=now)
            self.assertEqual(set(written["replied"]), {"b", "c"})          # past KEEP_DAYS: gone
            with mock.patch.object(igreply, "load", return_value=written):
                self.assertEqual(igreply.forget("@fan"), 1)
            self.assertEqual(set(written["replied"]), {"c"})


if __name__ == "__main__":
    unittest.main()
