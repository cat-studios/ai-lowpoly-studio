"""Nothing is posted twice: a second press, a lost answer, a crash between "start" and "started".
Everything mocked, nothing is sent.  python -m unittest discover tests"""
import json
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
sys.path.insert(0, str(ROOT / "web"))
import fbpost  # noqa: E402
import server  # noqa: E402,F401
import igpost  # noqa: E402
import igreply  # noqa: E402
import schedule  # noqa: E402
import schedule_web as W  # noqa: E402
import ttpost  # noqa: E402
import ytpost  # noqa: E402

GOOD = {"seconds": 40.0, "fps": 30.0, "width": 1080, "height": 1920, "vcodec": "h264", "pix": "yuv420p",
        "acodec": "aac", "rate": 48000}
quiet = lambda *a, **k: None  # noqa: E731


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.out = self.root / "output"
        self.out.mkdir()
        for v in ("v", "w"):
            (self.out / f"{v}.mp4").write_bytes(b"x")
        self.on(schedule, "ROOT", self.root)
        self.on(schedule, "STORE", self.out / "schedule.json")
        self.on(schedule, "SPECS", self.root / "build")
        self.on(W.SV, "OUTPUT", self.out)
        self.on(W, "_not_ready", lambda p: "" if p in ("instagram", "facebook") else "not connected")
        for mod, f in ((igpost, "instagram"), (fbpost, "facebook"), (ytpost, "youtube"), (ttpost, "tiktok")):
            self.on(mod, "OUT", self.out)
            self.on(mod, "STORE", self.out / f"{f}.json")
            self.on(mod, "report", quiet)
        self.on(igpost, "probe", lambda p: GOOD)
        self.on(igpost, "reels_copy", lambda k, m, log=None: m)
        for name in ("postiz.cover_for", "stats.update"):
            p = mock.patch(name, return_value=(None, None, ""))
            p.start()
            self.addCleanup(p.stop)

    def on(self, obj, name, value):
        p = mock.patch.object(obj, name, value)
        p.start()
        self.addCleanup(p.stop)


class SecondPress(Base):
    def setUp(self):
        super().setUp()
        self.go, self.started = threading.Event(), []
        self.on(W, "spec_for", self.slow)
        self.on(W, "_start", lambda i: self.started.append((i["video"], i["platform"])) or "J")
        self.on(W, "_state", lambda j: None)

    def slow(self, key, platform):
        self.go.wait(10)
        return {"caption": "c"}

    def done(self):
        self.go.set()
        end = time.time() + 10
        while W.PREPARING and time.time() < end:
            time.sleep(0.01)

    def test_refused_while_the_first_is_prepared(self):
        W.post_all("v")
        with self.assertRaisesRegex(ValueError, "already being prepared"):
            W.post_all("v")
        W.post_all("w")                                          # another video goes beside it
        self.done()
        self.assertEqual(sorted(self.started), [(v, p) for v in "vw" for p in ("facebook", "instagram")])
        with self.assertRaisesRegex(ValueError, "being posted right now"):
            W.post_all("v")

    def test_an_error_lets_go(self):
        with mock.patch.object(W, "post_all_plan", side_effect=OSError("x")), self.assertRaises(OSError):
            W.post_all("v")
        self.assertFalse(W.PREPARING)
        with mock.patch.object(schedule, "add", side_effect=OSError("x")), mock.patch.object(schedule, "tick", side_effect=OSError("y")):
            W.post_all("v")
            self.done()
        self.assertFalse(W.PREPARING)


class LostAnswers(Base):
    """The platform may have the post although its answer never came: written down, never posted again by itself."""

    def check_maybe(self, platform, mod, n=1):
        recs = mod.load()["v"]
        self.assertEqual(len(recs), n)
        self.assertTrue(recs[-1]["maybe"])
        self.on(W, "_not_ready", lambda p: "")
        got = W.post_all_plan("v", (platform,))[platform]
        self.assertFalse(got["go"])
        self.assertIn("may already be there", got["why"])

    def instagram(self, publish):
        def json_call(path, token, body):
            if path.endswith("/media"):
                return {"id": "C1"}
            return publish()
        with mock.patch("igreply.creds", return_value=("EAAtoken", "1")), mock.patch("zipline.configured", return_value=True), \
                mock.patch("zipline.upload", return_value="https://z/v.mp4"), mock.patch.object(igpost, "wait_ready"), \
                mock.patch("igreply._json_call", side_effect=json_call), mock.patch("igreply._call", return_value={}):
            return igpost.post("v", {"caption": "c"}, log=quiet)

    def fail(self, exc):                                         # noqa: A003
        def f(*a, **k):
            raise exc
        return f

    def test_instagram(self):
        lost = igreply.said(igreply.IgError, "no answer", TimeoutError())
        with self.assertRaises(igreply.IgError):
            self.instagram(self.fail(lost))
        self.check_maybe("instagram", igpost)
        self.instagram(lambda: {"id": "M1"})                     # by hand it still goes
        self.assertEqual([bool(r.get("maybe")) for r in igpost.load()["v"]], [True, False])
        self.assertEqual(W.post_all_plan("v")["instagram"]["why"], "already posted")

    def test_a_clear_no_is_not_a_maybe(self):
        with self.assertRaises(igreply.IgError):
            self.instagram(self.fail(igreply.IgError("Instagram said no (400)")))
        self.assertEqual(igpost.load(), {})

    def test_what_counts_as_lost(self):
        http = lambda code: urllib.error.HTTPError("u", code, "x", {}, None)     # noqa: E731
        for exc, want in ((TimeoutError(), True), (ConnectionResetError(), True), (ValueError("not JSON"), True),
                          (http(500), True), (http(400), False), (urllib.error.URLError("no network"), False)):
            self.assertEqual(igreply.said(igreply.IgError, "m", exc).lost, want, exc)
        with mock.patch("urllib.request.urlopen", side_effect=TimeoutError("slow")):
            for call in (lambda: igreply._call("POST", "p", "t"), lambda: igreply._json_call("p", "t", {}),
                         lambda: fbpost.call("POST", "p", "t"), lambda: ytpost._api("POST", "p", "t"),
                         lambda: ttpost._api("POST", "p", "t")):
                with self.assertRaises((igreply.IgError, fbpost.FbError, ytpost.YtError, ttpost.TtError)) as e:
                    call()
                self.assertTrue(e.exception.lost)

    def facebook(self, kind, upload=lambda *a: "V2", finish=lambda: {"success": True}, status=None):
        def call(method, path, token, hide=(), **p):
            if p.get("upload_phase") == "start":
                return {"video_id": "V1"}
            if p.get("upload_phase") == "finish":
                return finish()
            if p.get("fields") == "status":
                return status() if status else {"status": {"video_status": "ready"}}
            return {}
        with mock.patch.object(fbpost, "user_token", lambda: "EAA"), mock.patch.object(fbpost, "upload_video", upload), \
                mock.patch.object(fbpost, "page_token", lambda t: ("P1", "Page", "PT")), \
                mock.patch.object(fbpost, "call", side_effect=call), mock.patch.object(fbpost, "_rupload", quiet):
            return fbpost.post("v", {"as": kind, "caption": "c"}, log=quiet, sleep=quiet)

    def test_facebook_remembers_the_video_at_once(self):
        for kind, vid in (("video", "V2"), ("reel", "V1")):
            with self.subTest(kind):
                fbpost.STORE.unlink(missing_ok=True)
                with self.assertRaises(fbpost.FbError):
                    self.facebook(kind, status=self.fail(fbpost.FbError("couldn't reach Facebook")))
                self.assertEqual(fbpost.load()["v"][0]["video_id"], vid)
                self.check_maybe("facebook", fbpost)
        lost = igreply.said(fbpost.FbError, "no answer", TimeoutError())
        for kw in ({"kind": "video", "upload": self.fail(lost)}, {"kind": "reel", "finish": self.fail(lost)}):
            with self.subTest(kw["kind"]):
                fbpost.STORE.unlink()
                with self.assertRaises(fbpost.FbError):
                    self.facebook(**kw)
                self.check_maybe("facebook", fbpost)

    def test_facebook_refused_or_broken_videos_leave_nothing(self):
        for kw in ({"upload": self.fail(fbpost.FbError("no"))},
                   {"status": lambda: {"status": {"video_status": "error"}}}):
            with self.assertRaises(fbpost.FbError):
                self.facebook("video", **kw)
            self.assertEqual(fbpost.load(), {})
        self.facebook("video")
        self.assertFalse(fbpost.load()["v"][0].get("maybe"))

    def youtube(self, upload, **api):
        with mock.patch.object(ytpost, "configured", return_value=True), mock.patch.object(ytpost, "access_token", return_value="t"), \
                mock.patch.object(ytpost, "QUOTA", self.root / "q.json"), mock.patch.object(ytpost, "upload", upload), \
                mock.patch.object(ytpost, "_api", **api):
            return ytpost.post("v", {"title": "T", "comment": "Q?"}, log=quiet)

    def test_youtube(self):
        with self.assertRaises(ytpost.YtError):
            self.youtube(self.fail(ytpost.YtError("said no")))
        self.assertEqual(ytpost.load(), {})
        with self.assertRaises(ytpost.YtError):
            self.youtube(self.fail(igreply.said(ytpost.YtError, "x", TimeoutError())))
        self.check_maybe("youtube", ytpost)
        with self.assertRaises(RuntimeError):                    # uploaded, then the first comment blew up
            self.youtube(lambda *a: {"id": "Y1"}, side_effect=RuntimeError("x"))
        self.assertEqual(ytpost.load()["v"][-1]["video_id"], "Y1")
        self.assertFalse(ytpost.load()["v"][-1].get("maybe"))

    def test_tiktok(self):
        def run(status, upload=quiet):
            def api(method, path, token, body=None, **k):
                return {"publish_id": "T1", "upload_url": "https://u"} if "init" in path else status()
            with mock.patch.object(ttpost, "configured", return_value=True), mock.patch.object(ttpost, "access_token", return_value="t"), \
                    mock.patch.object(ttpost, "_api", side_effect=api), mock.patch.object(ttpost, "upload", upload):
                return ttpost.post("v", {"caption": "c"}, log=quiet)
        for kw in ({"status": lambda: {"status": "FAILED"}}, {"status": quiet, "upload": self.fail(ttpost.TtError("no"))}):
            with self.assertRaises(ttpost.TtError):
                run(**kw)
            self.assertEqual(ttpost.load(), {})
        with self.assertRaises(ttpost.TtError):
            run(self.fail(ttpost.TtError("couldn't reach TikTok")))
        self.check_maybe("tiktok", ttpost)
        run(lambda: {"status": "SEND_TO_USER_INBOX"})
        self.assertFalse(ttpost.load()["v"][-1].get("maybe"))


class TwoJobs(Base):
    """A Post box's job still uploading, then Post everywhere: no second post."""

    def test_the_plan_sees_the_other_job(self):
        job = mock.Mock(kind="instagram", status="running", cmd=["py", "-u", "igpost.py", "v", "--spec", "x"])
        with mock.patch.dict(W.SV.JOBS, {"j": job}):
            self.assertEqual(W.post_all_plan("v")["instagram"]["why"], "being posted right now")
            self.assertTrue(W.post_all_plan("w")["instagram"]["go"])

    def test_the_script_itself_refuses(self):
        asked = time.time()
        for mod, err in ((igpost, igpost.PostError), (fbpost, fbpost.FbError), (ytpost, ytpost.YtError), (ttpost, ttpost.TtError)):
            with self.subTest(mod.__name__):
                mod.STORE.write_text(json.dumps({"v": [{"at": asked + 5, "maybe": True}]}), encoding="utf-8")
                with mock.patch("igreply.creds", return_value=("EAA", "1")), mock.patch.object(fbpost, "user_token", lambda: "EAA"), \
                        mock.patch.object(ytpost, "configured", return_value=True), \
                        mock.patch.object(ttpost, "configured", return_value=True), \
                        self.assertRaisesRegex(err, "not posted again"):
                    mod.post("v", {"asked": asked}, log=quiet)
                self.assertEqual(igpost.twice(mod.STORE, "v", {"asked": asked + 10}), "")     # asked again after it
                self.assertEqual(igpost.twice(mod.STORE, "v", {}), "")                         # by hand from Python


class Calendar(Base):
    def due(self):
        it = schedule.add("v", "instagram", time.time(), {"caption": "c"})
        return it, it["at"] + 1

    def maybe(self, at):
        (self.out / "instagram.json").write_text(json.dumps({"v": [{"at": at, "maybe": True}]}), encoding="utf-8")

    def test_written_down_before_the_job_starts(self):
        _, now = self.due()
        seen = []
        schedule.tick(lambda i: seen.append(schedule.items()[0]["status"]) or "J", quiet, now=now, log=quiet)
        self.assertEqual(seen, ["posting"])
        self.assertEqual(schedule.items()[0]["job"], "J")

    def test_no_job_when_it_cant_be_written_down(self):
        _, now = self.due()
        started = []
        with mock.patch.object(schedule, "save", side_effect=OSError("disk full")), self.assertRaises(OSError):
            schedule.tick(started.append, quiet, now=now, log=quiet)
        self.assertEqual((started, schedule.items()[0]["status"]), ([], "waiting"))

    def test_a_crash_in_between_posts_nothing_again(self):
        _, now = self.due()

        def crash(item):
            raise KeyboardInterrupt
        with self.assertRaises(KeyboardInterrupt):
            schedule.tick(crash, quiet, now=now, log=quiet)
        started = []
        schedule.tick(started.append, lambda j: "gone", now=now + 30, log=quiet)
        self.assertEqual((started, schedule.items()[0]["status"]), ([], "failed"))

    def test_a_job_that_cant_start(self):
        _, now = self.due()

        def no(item):
            raise ValueError("x")
        schedule.tick(no, quiet, now=now, log=quiet)
        self.assertEqual(schedule.items()[0]["status"], "failed")

    def test_a_lost_answer_is_said_on_the_calendar(self):
        _, now = self.due()
        schedule.tick(lambda i: "J", quiet, now=now, log=quiet)
        self.maybe(now + 1)
        schedule.tick(lambda i: "J", lambda j: "failed", now=now + 30, log=quiet)
        it = schedule.items()[0]
        self.assertEqual(it["status"], "failed")
        self.assertIn("may already be there", it["error"])
        day = time.localtime(now)
        shown = schedule.month(day.tm_year, day.tm_mon)
        self.assertEqual([i["status"] for i in shown], ["failed"])

    def test_the_clock_leaves_a_maybe_alone_but_you_can_post_it(self):
        it, now = self.due()
        self.maybe(time.time() + 0.5)                            # posted by hand meanwhile, no answer
        started = []
        schedule.tick(lambda i: started.append(1) or "J", quiet, now=now, log=quiet)
        self.assertEqual((started, schedule.items()[0]["status"]), ([], "failed"))
        self.maybe(time.time() - 1)
        schedule.move(it["id"], time.time())                     # ▶ post it now
        schedule.tick(lambda i: started.append(1) or "J", quiet, log=quiet)
        self.assertEqual(started, [1])

    def test_the_clock_leaves_a_video_posted_meanwhile_alone(self):
        it, now = self.due()
        rec = lambda at: (self.out / "instagram.json").write_text(json.dumps({"v": [{"at": at, "permalink": "x"}]}), encoding="utf-8")  # noqa: E731
        rec(time.time() + 0.5)                                   # the job panel's Try again went through while this one waited
        started = []
        schedule.tick(lambda i: started.append(1) or "J", quiet, now=now, log=quiet)
        got = schedule.items()[0]
        self.assertEqual((started, got["status"]), ([], "missed"))
        self.assertIn("was posted there after", got["error"])
        rec(time.time() - 5)                                     # asked for after that post: a repeat on purpose goes out
        schedule.move(it["id"], time.time())
        schedule.tick(lambda i: started.append(1) or "J", quiet, log=quiet)
        self.assertEqual(started, [1])

    def test_the_videos_page_knows_when_to_look_first(self):
        _, now = self.due()
        schedule.tick(lambda i: "J", quiet, now=now, log=quiet)
        schedule.tick(lambda i: "J", lambda j: "gone", now=now + 30, log=quiet)        # restarted while it was posting
        self.maybe(now + 1)
        self.assertEqual([(i["look"], i["maybe_at"]) for i in schedule.of_video("v")], [(True, now + 1)])


class JobPanel(unittest.TestCase):
    def test_seen_is_when_you_open_it(self):
        with mock.patch("logs.job_created"):
            job = server.Job("render", "x", ["python"])
        for status, query, want in (("failed", "from=0", False), ("running", "from=0&open=1", False), ("failed", "from=0&open=1", True)):
            job.status = status
            h = mock.Mock(path=f"/api/jobs/{job.id}?{query}")
            with mock.patch.dict(server.JOBS, {job.id: job}):
                server.Handler.api(h, "GET", ["jobs", job.id])
            self.assertIs(job.seen, want)

    def test_a_failed_post_without_a_clear_answer(self):
        """The job panel says "look first" (server.look_first); a list nobody can read counts as unsure too."""
        with mock.patch("logs.job_created"):
            job = server.Job("instagram", "Reel", ["python", "-u", "igpost.py", "v"])
        for recs, status, want in (({"v": [{"at": 1, "maybe": True}]}, "failed", True), ({"v": [{"at": 1, "maybe": True}]}, "running", False), ({"v": [{"at": 1}]}, "failed", False), ({}, "failed", False)):
            job.status = status
            with mock.patch.object(schedule, "posted_records", lambda p: recs):
                self.assertIs(server.look_first(job), want)
        with mock.patch.object(schedule, "posted_records", side_effect=ValueError("broken")):
            self.assertIs(server.look_first(job), True)


if __name__ == "__main__":
    unittest.main()
