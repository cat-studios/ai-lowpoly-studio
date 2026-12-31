"""YouTube uploads (pipeline/ytpost.py) and jobs offered again after a restart (web/jobsave.py, run_episode's kept
frames).  python -m unittest discover tests"""
import json
import sys
import tempfile
import unittest
import urllib.parse
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
sys.path.insert(0, str(ROOT / "web"))
import jobsave  # noqa: E402
import run_episode  # noqa: E402
import schedule  # noqa: E402
import weekly  # noqa: E402
import ytpost  # noqa: E402

GOOD = {"seconds": 40.0, "fps": 30.0, "width": 1080, "height": 1920, "vcodec": "h264", "pix": "yuv420p"}
CFG = {"client_id": "cid", "client_secret": "sec", "refresh_token": "rt"}


class Connect(unittest.TestCase):
    def test_consent_page(self):
        url, state, verifier = ytpost.auth_url("http://127.0.0.1:8765/api/youtube/callback", CFG)
        q = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(url).query))
        self.assertEqual(q["state"], state)
        self.assertEqual(q["access_type"], "offline")
        self.assertEqual(q["code_challenge_method"], "S256")
        self.assertIn("youtube.upload", q["scope"])
        self.assertIn("yt-analytics.readonly", q["scope"])        # the Stats retention numbers keep working
        self.assertNotIn(verifier, url)

    def test_needs_a_client(self):
        with self.assertRaises(ytpost.YtError):
            ytpost.auth_url("x", {})


class Upload(unittest.TestCase):
    def test_body(self):
        b = ytpost.video_body({"title": "A <b>cat</b>  question", "caption": "hi #shorts", "tags": ["#cats", "fun"],
                               "privacy": "unlisted", "category": "23"})
        self.assertEqual(b["snippet"]["title"], "A bcat/b question")
        self.assertEqual(b["snippet"]["tags"], ["cats", "fun"])
        self.assertEqual(b["status"], {"privacyStatus": "unlisted", "selfDeclaredMadeForKids": False, "embeddable": True})
        self.assertEqual(b["snippet"]["categoryId"], "23")

    def test_shorts_notes(self):
        self.assertEqual(ytpost.notes(GOOD), [])
        self.assertTrue(ytpost.notes(dict(GOOD, seconds=200)))
        self.assertTrue(ytpost.notes(dict(GOOD, width=1920, height=1080)))

    def test_quota_by_pacific_day(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(ytpost, "QUOTA", Path(d) / "q.json"):
            now = 1765000000
            self.assertEqual(ytpost.quota(now)["left_uploads"], 6)
            for _ in range(6):
                ytpost.spend("upload", now)
            self.assertEqual(ytpost.quota(now)["left_uploads"], 0)
            self.assertEqual(ytpost.quota(now + 86400)["left_uploads"], 6)

    def test_post(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "v.mp4").write_bytes(b"x")
            calls = []
            with mock.patch.object(ytpost, "OUT", root), mock.patch.object(ytpost, "STORE", root / "yt.json"), \
                    mock.patch.object(ytpost, "QUOTA", root / "q.json"), mock.patch.object(ytpost, "cfg", lambda: CFG), \
                    mock.patch.object(ytpost, "access_token", lambda c=None: "AT"), \
                    mock.patch.object(ytpost.igpost, "probe", lambda p: GOOD), \
                    mock.patch.object(ytpost, "upload", lambda p, b, t, log: calls.append(b) or {"id": "Y1"}), \
                    mock.patch.object(ytpost, "_api", lambda *a, **k: calls.append(a[1]) or {}), \
                    mock.patch("postiz.cover_for", lambda *a: (None, None, "")), \
                    mock.patch("stats.update", lambda *a: None), mock.patch.object(ytpost, "report", lambda *a: None):
                rec = ytpost.post("v", {"title": "T", "caption": "C", "comment": "Q?"}, log=lambda *a: None)
            self.assertEqual(rec["url"], "https://youtube.com/shorts/Y1")
            self.assertTrue(rec["short"])
            self.assertIn("commentThreads", calls)
            self.assertEqual(json.loads((root / "q.json").read_text())["units"], 1650)

    def test_calendar(self):
        self.assertEqual(schedule.PLATFORMS["youtube"]["script"], "ytpost.py")
        self.assertEqual(weekly.calendar_for({"calendar": "all"}), "instagram,facebook,youtube,tiktok")



class StaleSave(unittest.TestCase):
    def test_a_page_opened_before_connecting_keeps_the_login(self):
        import settings as S
        with tempfile.TemporaryDirectory() as d, mock.patch.object(S, "SETTINGS_FILE", Path(d) / "s.json"):
            page = S.public_settings(S.load_settings())          # opened before connecting: no login yet
            ytpost._store({"refresh_token": "RT1", "connected_as": "Lavender"})
            page["youtube"]["privacy"] = "unlisted"              # then 💾 Save from that page
            S.save_settings(page)
            y = S.load_settings()["youtube"]
            self.assertEqual((y["refresh_token"], y["connected_as"], y["privacy"]), ("RT1", "Lavender", "unlisted"))

def fake_job(i, status, kind="render", pid=None):
    return SimpleNamespace(id=i, kind=kind, title=f"Render {i}", cmd=["python", Path("x.py")], result={"episode": i},
                           status=status, created=1, started=None, progress=0.5, stage="Rendering",
                           proc=SimpleNamespace(pid=pid) if pid else None)


class Restart(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = Path(self.tmp.name)
        self.p = [mock.patch.object(jobsave, "OPEN", d / "open.json"),
                  mock.patch.object(jobsave, "INTERRUPTED", d / "intr.json"),
                  mock.patch.dict(jobsave._READY, {"on": False})]
        for m in self.p:
            m.start()

    def tearDown(self):
        for m in self.p:
            m.stop()
        self.tmp.cleanup()

    def run_once(self):
        jobsave.recover()
        a, b, c = fake_job("a", "running", pid=42), fake_job("b", "queued"), fake_job("c", "queued", "instagram")
        done = fake_job("d", "done")
        jobsave.save([a, b, c, done], {"render": [b], "other": [c]})
        return a, b, c

    def test_nothing_is_saved_before_the_last_run_is_read(self):
        jobsave.save([fake_job("a", "running")], {})
        self.assertFalse(jobsave.OPEN.exists())

    def test_a_restart_offers_the_open_jobs(self):
        self.run_once()
        self.assertEqual(jobsave.recover(), 3)                  # the next start
        got = {j["id"]: j for j in jobsave.interrupted()}
        self.assertEqual(set(got), {"a", "b", "c"})
        self.assertTrue(got["a"]["tick"] and got["b"]["tick"])
        self.assertFalse(got["c"]["tick"])                      # posting: ask first, unticked
        self.assertEqual(json.loads(jobsave.OPEN.read_text())["jobs"], [])

    def test_a_post_that_was_going_out_is_looked_at_first(self):
        jobsave.recover()
        run, wait = fake_job("r", "running", "facebook"), fake_job("w", "queued", "instagram")
        jobsave.save([run, wait, fake_job("v", "running")], {"post": [wait]})
        jobsave.recover()
        got = {j["id"]: (j["look"], j["tick"], bool(j["why"])) for j in jobsave.interrupted()}
        self.assertEqual(got, {"r": (True, False, True), "w": (False, False, True), "v": (False, True, False)})

    def test_unanswered_ones_stay_over_another_restart(self):
        self.run_once()
        jobsave.recover()
        jobsave.recover()
        self.assertEqual(len(jobsave.interrupted()), 3)

    def test_take(self):
        self.run_once()
        jobsave.recover()
        took = jobsave.take({"a"})
        self.assertEqual([j["id"] for j in took], ["a"])
        self.assertEqual(took[0]["pid"], 42)
        self.assertEqual(took[0]["cmd"], ["python", "x.py"])
        self.assertEqual(len(jobsave.take(None)), 2)
        self.assertEqual(jobsave.interrupted(), [])


class KeptFrames(unittest.TestCase):
    def test_the_last_frame_is_made_again(self):
        with tempfile.TemporaryDirectory() as d:
            for n in (1, 2, 3):
                (Path(d) / f"f_{n:04d}.png").write_bytes(b"x")
            self.assertEqual(run_episode._drop_last_frame(d), 2)
            self.assertEqual(sorted(p.name for p in Path(d).iterdir()), ["f_0001.png", "f_0002.png"])
            self.assertEqual(run_episode._drop_last_frame(Path(d) / "none"), 0)


if __name__ == "__main__":
    unittest.main()
