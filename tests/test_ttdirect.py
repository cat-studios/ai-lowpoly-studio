"""Posting straight to TikTok (pipeline/ttpost.py `direct`): only with the user's choices and consent for that one video.
Everything mocked, nothing is sent.  python -m unittest discover tests"""
import json
import sys
import tempfile
import time
import unittest
import urllib.parse
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
sys.path.insert(0, str(ROOT / "web"))
import server  # noqa: E402,F401
import igreply  # noqa: E402
import jobsave  # noqa: E402
import schedule  # noqa: E402
import schedule_web as W  # noqa: E402
import settings as S  # noqa: E402
import ttpost  # noqa: E402
import videos_web  # noqa: E402

CFG = {"client_key": "ck", "client_secret": "sec", "refresh_token": "rt", "connected_as": "Lav", "direct": True,
       "scopes": "user.info.basic,video.publish,video.upload"}
WHO = {"creator_nickname": "Lav", "creator_username": "lav", "creator_avatar_url": "https://a/x.jpg",
       "privacy_level_options": ["PUBLIC_TO_EVERYONE", "MUTUAL_FOLLOW_FRIENDS", "SELF_ONLY"], "comment_disabled": False,
       "duet_disabled": False, "stitch_disabled": True, "max_video_post_duration_sec": 60}
quiet = lambda *a, **k: None  # noqa: E731


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.out = self.root / "output"
        self.out.mkdir()
        (self.root / "episodes").mkdir()
        (self.out / "v.mp4").write_bytes(b"x" * 100)
        self.cfg, self.calls = dict(CFG), []
        self.who, self.init, self.status = dict(WHO), None, [{"status": "PUBLISH_COMPLETE", "publicaly_available_post_id": [77]}]
        for obj, name, value in ((ttpost, "OUT", self.out), (ttpost, "STORE", self.out / "tiktok.json"), (ttpost, "report", quiet),
                                 (ttpost, "cfg", lambda: self.cfg), (ttpost, "access_token", lambda c=None: "AT"),
                                 (ttpost, "_api", self.api), (ttpost, "upload", self.upload), (ttpost, "POLL", 0),
                                 (ttpost.igpost, "probe", lambda p: {"seconds": 30.0, "width": 1080, "height": 1920}),
                                 (schedule, "ROOT", self.root), (schedule, "STORE", self.out / "schedule.json"),
                                 (schedule, "SPECS", self.root / "build"), (W.SV, "OUTPUT", self.out),
                                 (W.SV, "ROOT", self.root), (W.SV, "EPISODES", self.root / "episodes")):
            p = mock.patch.object(obj, name, value)
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch("postiz.cover_for", return_value=(None, 1500, ""))
        p.start()
        self.addCleanup(p.stop)

    def api(self, method, path, token, body=None, **k):
        self.calls.append((path, body))
        if "creator_info" in path:
            return self.who
        if "init" in path:
            if self.init:
                raise self.init
            return {"publish_id": "P1", "upload_url": "https://u"}
        got = self.status.pop(0) if len(self.status) > 1 else self.status[0]
        if isinstance(got, Exception):
            raise got
        return got

    def upload(self, *a):
        self.calls.append(("upload", None))

    def spec(self, **k):
        return {"direct": True, "caption": "hi #fyp", "privacy": "PUBLIC_TO_EVERYONE", "account": "lav", "film": ttpost.film("v"),
                "consent": ttpost.CONSENT, "comment": True, "duet": False, "stitch": False, "disclose": False, "brand": False,
                "branded": False, "ai": False, **k}

    def refused(self, text, **k):
        """Refused in the calendar, by the web route's check and by the job itself; TikTok is never asked."""
        spec = self.spec(**k)
        with self.assertRaisesRegex(ValueError, text):
            schedule.add("v", "tiktok", time.time() + 99, spec)
        with self.assertRaisesRegex(ttpost.TtError, text):
            ttpost.post("v", spec, log=quiet)
        self.assertEqual((self.calls, schedule.items(), ttpost.load()), ([], [], {}))


class Scopes(Base):
    def scope(self, c):
        return dict(urllib.parse.parse_qsl(urllib.parse.urlparse(ttpost.auth_url("http://x", c)[0]).query))["scope"]

    def test_only_asked_for_when_switched_on(self):
        self.assertIs(S.DEFAULTS["tiktok"]["direct"], False)
        self.assertEqual(self.scope(dict(CFG, direct=False)), "user.info.basic,video.upload")
        self.assertEqual(self.scope(CFG), "user.info.basic,video.upload,video.publish")

    def connect(self, scope):
        answer = {"access_token": "AT", "refresh_token": "R", "scope": scope}
        with mock.patch.object(ttpost, "_post_form", return_value=answer), mock.patch.object(ttpost, "_user", return_value={"display_name": "Lav"}), \
                mock.patch.object(S, "SETTINGS_FILE", self.root / "s.json"), mock.patch.object(ttpost, "TOKEN_CACHE", self.root / "t.json"):
            got = ttpost.finish_connect("code", "http://x", "v")
            page = S.public_settings(S.load_settings())
            page["tiktok"]["scopes"] = "video.publish"                   # the page can't give itself a scope
            S.save_settings(page)
            stored = S.load_settings()["tiktok"]["scopes"]
            ttpost.disconnect()
            return got, stored, S.load_settings()["tiktok"]["scopes"]

    def test_kept_and_forgotten(self):
        got, stored, after = self.connect("user.info.basic,video.upload,video.publish")
        self.assertEqual((got["note"], stored, after), ("", "user.info.basic,video.publish,video.upload", ""))

    def test_upload_alone_still_connects(self):
        got, stored, _ = self.connect("user.info.basic,video.upload")
        self.assertIn("hasn't allowed posting directly", got["note"])
        self.assertIn("Drafts still work", got["note"])
        self.assertEqual(stored, "user.info.basic,video.upload")

    def test_off_or_not_allowed_is_refused(self):
        self.cfg["direct"] = False
        self.refused("switched off")
        self.cfg.update(direct=True, scopes="")
        self.refused("hasn't allowed")


class Consent(Base):
    def test_refused_without_the_users_choices(self):
        for text, k in (("who can see", {"privacy": ""}), ("who can see", {"privacy": "PUBLIC"}), ("haven't agreed", {"consent": ""}),
                        ("haven't agreed", {"consent": True}), ("which account", {"account": ""}), ("made again", {"film": ""}),
                        ("yourself, a third party, or both", {"disclose": True}), ("disclosure is off", {"brand": True}),
                        ("haven't agreed", {"disclose": True, "branded": True}),          # the other sentence was shown
                        ("cannot be set to private", {"disclose": True, "branded": True, "privacy": "SELF_ONLY", "consent": ttpost.CONSENT_BRANDED}),
                        ("on or off", {"branded": "yes"}), ("too long", {"caption": "😀" * 1101}),
                        ("by hand", {"auto": True}), ("by hand", {"everywhere": True})):
            with self.subTest(k):
                self.refused(text, **k)

    def test_the_caption_is_counted_as_tiktok_does(self):
        self.assertEqual(ttpost.direct_problem("v", self.spec(caption="😀" * 1100)), "")

    def test_a_new_render_needs_a_new_consent(self):
        spec = self.spec()
        (self.out / "v_nokw.mp4").write_bytes(b"y" * 50)                 # now that copy would go
        with self.assertRaisesRegex(ttpost.TtError, "made again"):
            ttpost.post("v", spec, log=quiet)
        self.assertEqual(self.calls, [])

    def test_the_calendar_keeps_the_consent_and_never_makes_one(self):
        it = schedule.add("v", "tiktok", time.time() + 99, self.spec())
        schedule.update(it["id"], {"caption": "new"})
        schedule.move(it["id"], time.time() + 200)
        self.assertEqual(schedule.items()[0]["spec"], self.spec(caption="new"))
        draft = schedule.add("v", "tiktok", time.time() + 99, {"caption": "d"})
        for iid, change in ((it["id"], {"privacy": "SELF_ONLY"}), (it["id"], {"consent": ""}), (it["id"], {"direct": False}),
                            (draft["id"], self.spec()), (draft["id"], {"direct": True}), (it["id"], {"caption": "x" * 2201})):
            with self.assertRaises(ValueError):
                schedule.update(iid, change)
        self.assertEqual([i["spec"] for i in schedule.items(platform="tiktok") if i["id"] == draft["id"]], [{"caption": "d"}])


class Automatic(Base):
    def test_everything_automatic_makes_drafts(self):
        with mock.patch.object(ttpost, "caption", return_value={"caption": "c"}):
            self.assertNotIn("direct", W.spec_for("v", "tiktok"))
            ep = self.root / "ep.json"
            ep.write_text(json.dumps({"to_calendar": "tiktok"}), encoding="utf-8")
            with mock.patch("logs.event"):
                W._after_render(ep, "v")
                self.assertEqual(schedule.items()[0]["spec"], {"caption": "c", "auto": True})
                schedule.delete(schedule.items()[0]["id"])
                plan, run = W._post_all("v", time.time() + 99, False, ["tiktok"])
                run()
        self.assertEqual(schedule.items()[0]["spec"], {"caption": "c", "auto": True, "everywhere": True})

    def test_post_everywhere_leaves_a_waiting_direct_post_alone(self):
        schedule.add("v", "tiktok", time.time() + 9999, self.spec())
        self.assertFalse(W.post_all_plan("v", ("tiktok",))["tiktok"]["go"])
        with self.assertRaisesRegex(ValueError, "direct post is waiting"):
            W._post_all("v", None, False, ["tiktok"])

    def test_one_direct_post_of_a_video_at_a_time(self):
        it = schedule.add("v", "tiktok", time.time() + 99, self.spec())
        with self.assertRaisesRegex(ValueError, "already on the"):            # a double click on Schedule
            schedule.add("v", "tiktok", time.time() + 99, self.spec())
        schedule.add("v", "tiktok", time.time() + 99, {"caption": "a draft"})
        schedule.delete(it["id"])
        schedule.add("v", "tiktok", time.time() + 99, self.spec())

    def test_stopped_while_it_waits_for_the_link_is_posted(self):
        it = schedule.add("v", "tiktok", time.time(), self.spec())
        schedule.tick(lambda i: "J", lambda j: None, log=quiet)
        rec = {"publish_id": "P", "direct": True, "at": it["at"] + 5}
        for state in ("failed", "gone"):
            for r, status in ((rec, "posted"), ({**rec, "maybe": True}, "failed"), ({**rec, "at": it["at"] - 50}, "failed")):
                with self.subTest((state, r)):
                    ttpost.STORE.write_text(json.dumps({"v": [r]}), encoding="utf-8")
                    db = schedule.load()
                    db["items"][0].update(status="posting", job="J")
                    schedule.save(db)
                    schedule.tick(None, lambda j: state, log=quiet)
                    self.assertEqual(schedule.items()[0]["status"], status)

    def test_a_restart_asks_first(self):
        self.assertIn("tiktok", jobsave.ASK_FIRST)


class Route(Base):
    def call(self, action, body):
        h, jobs = mock.Mock(), []
        h.body_json.return_value = body
        with mock.patch.object(W.SV, "submit", side_effect=lambda j: jobs.append(j) or j), mock.patch.object(videos_web, "video_title", return_value="V"), \
                mock.patch("logs.job_created"):
            videos_web.handle(h, "POST", ["tiktok", action])
        return h.send_json.call_args[0][0], jobs

    def test_post(self):
        with self.assertRaisesRegex(ValueError, "haven't agreed"):
            self.call("post", {"video": "v", **self.spec(consent="")})
        _, jobs = self.call("post", {"video": "v", **self.spec()})
        self.assertIn("direct post", jobs[0].title)
        self.assertEqual(json.loads(Path(jobs[0].cmd[-1]).read_text(encoding="utf-8")), self.spec())
        schedule.save({"items": []})                                          # (that one is done)
        _, more = self.call("post", {"video": "v", "caption": "d", "privacy": "PUBLIC_TO_EVERYONE"})
        self.assertIn("draft", more[0].title)
        self.assertEqual(json.loads(Path(more[0].cmd[-1]).read_text(encoding="utf-8")), {"caption": "d"})
        self.assertNotEqual(jobs[0].cmd[-1], more[0].cmd[-1])
        schedule.save({"items": []})
        with mock.patch.dict(W.SV.JOBS, {"j": mock.Mock(kind="tiktok", status="running", cmd=jobs[0].cmd)}), \
                self.assertRaisesRegex(ValueError, "being posted there right now"):
            self.call("post", {"video": "v", **self.spec()})
        schedule.add("v", "tiktok", time.time() + 99, self.spec())
        with self.assertRaisesRegex(ValueError, "already on the"):            # posted now and again at its time
            self.call("post", {"video": "v", **self.spec()})

    def test_creator(self):
        got, _ = self.call("creator", {"video": "v"})
        self.assertEqual((got["creator"]["nickname"], got["creator"]["off"], got["creator"]["max_s"]), ("Lav", ["stitch"], 60))
        self.assertEqual((got["film"], got["consent"]), (ttpost.film("v"), ttpost.CONSENT))
        with mock.patch.object(ttpost, "_api", side_effect=ttpost.TtError(ttpost.why({"code": "spam_risk_too_many_posts"}))):
            got, _ = self.call("creator", {"video": "v"})
        self.assertFalse(got["ok"])
        self.assertIn("try again tomorrow", got["error"])


class Drafts(Base):
    """The TikTok page: drafts and their captions."""
    def setUp(self):
        super().setUp()
        self.db = {"v": [{"at": 1.5, "caption": "old"}, {"at": 2.5, "caption": "hi", "status": "SEND_TO_USER_INBOX"},
                         {"at": 3.5, "caption": "live", "direct": True}],
                   "gone": [{"at": 9.5, "caption": ""}], "live": [{"at": 4.5, "direct": True}]}
        S.write_json(ttpost.STORE, self.db)

    def test_the_last_draft_of_each_video(self):
        self.assertEqual([(d["video"], d["at"], d["caption"], d["done"]) for d in ttpost.drafts()], [("gone", 9.5, "", False), ("v", 2.5, "hi", False)])
        h = mock.Mock()
        with mock.patch.object(videos_web, "load_labels", return_value={"v": "My name"}):
            videos_web.handle(h, "GET", ["tiktok", "drafts"])
        self.assertEqual([d["title"] for d in h.send_json.call_args[0][0]["drafts"]], ["gone", "My name"])

    def test_only_that_draft_changes_and_the_records_stay(self):
        h = mock.Mock()
        for new in ({"caption": "new"}, {"done": True, "status": "x"}):
            h.body_json.return_value = {"video": "v", "at": 2.5, **new}
            videos_web.handle(h, "POST", ["tiktok", "drafts"])
        self.assertEqual((ttpost.load(), self.calls), (self.db, []))      # (a posting job writes that file: the page never does)
        got = ttpost.drafts()[1]
        self.assertEqual((got["caption"], got["done"], got["at"]), ("new", True, 2.5))
        ttpost.remember("v", {"at": 5.5, "caption": "again"})            # sent again: a new draft, not posted yet
        got = ttpost.drafts()[1]
        self.assertEqual((got["caption"], got["done"], ttpost.noted("v", ttpost.posted("v"))["caption"]), ("again", False, "again"))

    def test_write_one_never_brings_back_an_emptied_caption(self):
        S.write_json(ttpost.STORE, {"v": self.db["v"][:2]})
        for mine, want in ((None, "hi"), ("mine", "mine"), ("", "AI"), ("  ", "AI")):
            if mine is not None:
                ttpost.edit_draft("v", 2.5, {"caption": mine})
            with mock.patch.object(ttpost, "caption", return_value={"caption": "AI", "title": ""}):
                self.assertEqual(self.prepared()["caption"], want)

    def prepared(self):
        h = mock.Mock()
        h.body_json.return_value = {"video": "v"}
        with mock.patch.object(videos_web, "igpost_probe", return_value={"seconds": 30.0, "width": 1080, "height": 1920}):
            videos_web.handle(h, "POST", ["tiktok", "prepare"])
        return h.send_json.call_args[0][0]

    def test_two_changes_at_once_both_stay(self):
        import threading
        for i in range(20):
            jobs = [threading.Thread(target=ttpost.edit_draft, args=("v", 2.5, new)) for new in ({"caption": str(i)}, {"done": i % 2 == 0})]
            for j in jobs:
                j.start()
            for j in jobs:
                j.join()
            got = ttpost.drafts()[1]
            self.assertEqual((got["caption"], got["done"]), (str(i), i % 2 == 0))

    def test_refused(self):
        for key, at, new in (("v", 3.5, {"done": True}), ("v", 7, {"done": True}), ("x", 1, {}), ("v", 2.5, {"caption": "a" * 2201})):
            with self.assertRaises(ValueError):
                ttpost.edit_draft(key, at, new)
        self.assertEqual([d["done"] for d in ttpost.drafts()], [False, False])


class Post(Base):
    def test_posted(self):
        rec = ttpost.post("v", self.spec(disclose=True, branded=True, consent=ttpost.CONSENT_BRANDED, ai=True), log=quiet)
        self.assertEqual([c[0].split("publish/")[-1] for c in self.calls], ["creator_info/query/", "video/init/", "upload", "status/fetch/"])
        body = self.calls[1][1]
        self.assertEqual(body["source_info"]["source"], "FILE_UPLOAD")
        self.assertEqual(body["post_info"], {"title": "hi #fyp", "privacy_level": "PUBLIC_TO_EVERYONE", "disable_comment": False,
                                             "disable_duet": True, "disable_stitch": True, "brand_organic_toggle": False,
                                             "brand_content_toggle": True, "is_aigc": True, "video_cover_timestamp_ms": 1500})
        self.assertEqual(rec["permalink"], "https://www.tiktok.com/@lav/video/77")
        kept = ttpost.load()["v"]
        self.assertEqual((len(kept), kept[0]["direct"], kept[0].get("maybe"), kept[0]["permalink"]), (1, True, None, rec["permalink"]))
        self.assertEqual(ttpost.sent_today(), 0)                         # only drafts wait in the inbox
        now = time.localtime()
        shown = schedule.month(now.tm_year, now.tm_mon)[0]
        self.assertEqual((shown["status"], shown["permalink"], shown["spec"]["direct"]), ("posted", rec["permalink"], True))

    def test_an_inbox_status_is_not_posted_yet(self):
        self.status = [{"status": "SEND_TO_USER_INBOX"}, {"status": "PUBLISH_COMPLETE"}]
        rec = ttpost.post("v", self.spec(privacy="SELF_ONLY"), log=quiet)
        self.assertEqual((rec["status"], rec.get("permalink")), ("PUBLISH_COMPLETE", None))

    def test_no_link_yet_is_still_posted(self):
        self.status = [{"status": "PUBLISH_COMPLETE"}, ttpost.TtError("x")]
        self.assertEqual(ttpost.post("v", self.spec(), log=quiet)["permalink"], "")
        self.assertFalse(ttpost.load()["v"][0].get("maybe"))

    def test_the_account_changed_since(self):
        for text, who, k in (("doesn't offer", {"privacy_level_options": ["SELF_ONLY"]}, {}), ("Comment is switched off", {"comment_disabled": True}, {}),
                             ("30 seconds long", {"max_video_post_duration_sec": 20}, {}), ("is connected now", {"creator_username": "other"}, {})):
            with self.subTest(text):
                self.who, self.calls[:] = {**WHO, **who}, []
                with self.assertRaisesRegex(ttpost.TtError, text):
                    ttpost.post("v", self.spec(**k), log=quiet)
                self.assertEqual((len(self.calls), ttpost.load()), (1, {}))      # only the question, no post

    def test_unaudited(self):
        self.init = ttpost.TtError(ttpost.why({"code": "unaudited_client_can_only_post_to_private_accounts"}, 403))
        with self.assertRaisesRegex(ttpost.TtError, "account to private"):
            ttpost.post("v", self.spec(), log=quiet)
        self.assertEqual(ttpost.load(), {})

    def test_maybe_posted(self):
        self.status = [igreply.said(ttpost.TtError, "no answer", TimeoutError())]
        with self.assertRaises(ttpost.TtError):
            ttpost.post("v", self.spec(), log=quiet)
        kept = ttpost.load()["v"][0]
        self.assertEqual((kept["maybe"], kept["direct"]), (True, True))
        with self.assertRaisesRegex(ttpost.TtError, "not posted again"):
            ttpost.post("v", self.spec(asked=kept["at"] - 5), log=quiet)
        self.status = [{"status": "FAILED", "fail_reason": "spam_risk"}]
        ttpost.STORE.unlink()
        with self.assertRaisesRegex(ttpost.TtError, "safety check"):
            ttpost.post("v", self.spec(), log=quiet)
        self.assertEqual(ttpost.load(), {})

    def test_a_draft_goes_as_before(self):
        self.status, self.cfg["direct"] = [{"status": "SEND_TO_USER_INBOX"}], False
        ttpost.post("v", {"caption": "c"}, log=quiet)
        self.assertEqual(self.calls[0][0], "post/publish/inbox/video/init/")
        self.assertEqual(list(self.calls[0][1]), ["source_info"])
        self.assertEqual(ttpost.sent_today(), 1)


if __name__ == "__main__":
    unittest.main()
