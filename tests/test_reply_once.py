"""The comment auto-reply (pipeline/igreply.py): one reply per comment ever, `forget` at any moment, no names in logs.
Everything mocked, nothing is sent.  python -m unittest discover tests"""
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
sys.path.insert(0, str(ROOT / "web"))
import igreply  # noqa: E402
import logs  # noqa: E402


def lost():
    return igreply.said(igreply.IgError, "no clear answer from Instagram (timed out)", TimeoutError())


class Once(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.stamp = time.strftime("%Y-%m-%dT%H:%M:%S+0000", time.gmtime(time.time() - 3600))
        ep = {"title": "Lava", "cta": {"word": "LAVA", "gift": "text", "message": "hi"}}
        self.dms, self.publics, self.lines = [], [], []
        self.on_dm = self.on_public = lambda cid: None
        for p in (mock.patch.object(igreply, "STORE", Path(tmp.name) / "replies.json"),
                  mock.patch.object(igreply, "cfg", return_value={"token": "t", "user_id": "u"}),
                  mock.patch.object(igreply, "videos_with_cta", return_value={"lava": (ep, igreply.cta_of(ep))}),
                  mock.patch.object(igreply, "_call", side_effect=self.call),
                  mock.patch.object(igreply, "_json_call", side_effect=self.dm),
                  mock.patch.object(igreply, "GAP", 0), mock.patch("stats.load", return_value={"videos": {}})):
            p.start()
            self.addCleanup(p.stop)

    def call(self, method, path, token, **p):
        if path.endswith("/media"):
            return {"data": [{"id": "p1", "caption": "Comment LAVA", "timestamp": self.stamp}]}
        if path.endswith("/comments"):
            return {"data": [{"id": f"c{n}", "text": "lava", "timestamp": self.stamp, "username": f"fan{n}"} for n in (1, 2, 3)]}
        self.publics.append(path.split("/")[0])
        self.on_public(self.publics[-1])
        return {}

    def dm(self, path, token, body):
        self.dms.append(body["recipient"]["comment_id"])
        self.on_dm(self.dms[-1])
        return {}

    def run_once(self):
        r = igreply.run_once(log=self.lines.append)
        self.lines += r["errors"]
        return r

    def test_a_lost_answer_never_means_a_second_reply(self):
        def dm(cid):
            if cid == "c3":
                raise lost()
        self.on_dm = dm
        for _ in range(4):
            self.run_once()
        self.assertEqual((self.dms, self.publics), (["c1", "c2", "c3"], ["c1", "c2", "c3"]))
        self.assertTrue(igreply.load()["replied"]["c3"]["maybe"])
        self.assertEqual(igreply.counts()["lava"], {"asked": 3, "sent": 2})
        self.on_dm = lambda cid: None                            # 🔁 Retry failed DMs, by hand
        self.assertEqual(igreply.retry_failed(), 1)
        self.run_once()
        self.assertEqual((self.dms[3:], self.publics[3:]), (["c3"], []))

    def test_a_killed_run_is_remembered(self):
        def die(cid):
            if cid == "c2":
                raise KeyboardInterrupt
        for where in ("on_dm", "on_public"):
            with self.subTest(where):
                igreply.STORE.unlink(missing_ok=True)
                del self.dms[:], self.publics[:]
                setattr(self, where, die)
                with self.assertRaises(KeyboardInterrupt):
                    self.run_once()
                setattr(self, where, lambda cid: None)
                self.run_once()
                self.assertEqual(sorted(self.dms), ["c1", "c2", "c3"])
                self.assertEqual(len(self.publics), len(set(self.publics)))

    def test_a_refused_dm_is_tried_again_but_its_public_reply_isnt_repeated(self):
        def no(cid):
            raise igreply.IgError("Instagram said no (400)")
        self.on_dm = no
        for _ in range(5):
            self.run_once()
        self.assertEqual(self.dms.count("c1"), igreply.DM_TRIES)
        self.assertEqual(self.publics, ["c1", "c2", "c3"])
        self.on_public = no
        igreply.STORE.unlink()
        self.publics.clear()
        self.run_once()
        self.assertFalse(igreply.load()["replied"]["c1"]["public"])

    def test_forget_during_a_run(self):
        """Someone answered, someone whose DM is on its way and someone still to come: none is left in the list, and
        nobody is answered a second time."""
        def forget(cid):
            if cid == "c2":
                for n in (1, 2, 3):
                    igreply.forget(f"@Fan{n}")
        self.on_dm = forget
        self.run_once()
        text = igreply.STORE.read_text(encoding="utf-8")
        self.assertNotIn("fan1", text)
        self.assertNotIn("fan2", text)
        self.on_dm = lambda cid: None
        self.run_once()
        self.assertEqual(self.dms, ["c1", "c2", "c3"])

    def test_forget_while_a_retry_is_prepared(self):
        def no(cid):
            raise igreply.IgError("Instagram said no (400)")
        self.on_dm = no
        self.run_once()
        self.on_dm = lambda cid: None
        real = igreply.gift_text

        def slow(key, *a, **k):
            igreply.forget("fan2")                               # pressed while the retry's gift is made
            return real(key, *a, **k)
        with mock.patch.object(igreply, "gift_text", side_effect=slow):
            self.run_once()
        self.assertEqual(self.dms.count("c2"), 1)
        self.assertNotIn("fan2", igreply.STORE.read_text(encoding="utf-8"))

    def test_a_damaged_list_is_explained(self):
        import server
        igreply.STORE.write_text("{bad", encoding="utf-8")
        h = mock.Mock()
        with mock.patch("builtins.print"), mock.patch.object(server, "logs"):
            import autoreply_web
            with self.assertRaisesRegex(ValueError, "damaged.*copy is kept"):
                autoreply_web.handle(h, "GET", [])

    def test_no_names_in_the_log(self):
        def no(cid):
            raise igreply.IgError("no")
        self.run_once()
        igreply.STORE.unlink()
        self.on_dm = self.on_public = no
        self.run_once()
        igreply.STORE.unlink()
        igreply.run_once(log=self.lines.append, dry=True)
        self.assertTrue(self.lines)
        self.assertNotIn("fan", " ".join(self.lines))
        self.assertEqual(logs.summary({"user": "fan1"}), "user=***")

    def test_a_dry_run_writes_nothing(self):
        igreply.run_once(log=self.lines.append, dry=True)
        self.assertFalse(igreply.STORE.exists())


class OldLogs(unittest.TestCase):
    def test_only_old_server_logs_go(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(logs, "LOGS", Path(d)):
            old = time.time() - 91 * 86400
            for name, when in (("server-2026-01-01.log", old), ("server-2026-12-01.log", time.time()),
                               ("hang-1.txt", old), ("notes.log", old)):
                (Path(d) / name).write_text("x")
                os.utime(Path(d) / name, (when, when))
            self.assertEqual(logs.prune(), 1)
            self.assertEqual(sorted(p.name for p in Path(d).iterdir()), ["hang-1.txt", "notes.log", "server-2026-12-01.log"])


if __name__ == "__main__":
    unittest.main()
