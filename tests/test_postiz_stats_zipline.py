"""📊 Stats from Postiz's analytics, and Zipline links for Discord posts. Nothing is sent: the calls are mocked.
python -m unittest discover tests"""
import json
import shutil
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import postiz as P  # noqa: E402
import stats as ST  # noqa: E402
import zipline as Z  # noqa: E402


class Numbers(unittest.TestCase):
    def test_labels(self):
        ig = [{"label": "Views", "data": [{"total": "1,200", "date": "2026-11-29"}]},
              {"label": "Likes", "data": [{"total": "80", "date": "2026-11-28"}, {"total": "20", "date": "2026-11-29"}]},
              {"label": "Saves", "total": "7"}, {"label": "Skip Rate", "data": [{"total": "40"}], "average": True}]
        self.assertEqual(ST.pz_numbers(ig), {"views": 1200, "likes": 100, "saved": 7})
        fb = [{"label": "Plays", "data": [{"total": "50"}]}, {"label": "Reactions", "data": [{"total": "4"}]}]
        self.assertEqual(ST.pz_numbers(fb), {"views": 50, "likes": 4})
        self.assertEqual(ST.pz_numbers({"missing": True}), {})


class Fetch(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.store = self.tmp / "stats.json"
        self.p = [mock.patch.object(ST, "STORE", self.store),
                  mock.patch.object(ST, "_video_titles", return_value={"cloud": "How heavy is a cloud?"})]
        for x in self.p:
            x.start()

    def tearDown(self):
        for x in self.p:
            x.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_remember_then_fetch(self):
        ST.remember_postiz("cloud", [{"postId": "p1", "integration": "ig"}, {"postId": "p2", "integration": "fb"},
                                     {"postId": "p3", "integration": "yt"}],
                           {"ig": "instagram", "fb": "facebook", "yt": "youtube"})
        listed = {"posts": [{"id": "p1", "state": "PUBLISHED", "releaseURL": "https://ig/1", "publishDate": P.iso(P.datetime.now(P.timezone.utc) - P.timedelta(days=1)),
                             "integration": {"id": "ig", "providerIdentifier": "instagram-standalone"}},
                            {"id": "p2", "state": "PUBLISHED", "integration": {"id": "fb", "providerIdentifier": "facebook"}},
                            {"id": "p3", "state": "DRAFT", "integration": {"id": "yt", "providerIdentifier": "youtube"}}]}
        calls = []

        def req(method, path, *a, **k):
            calls.append(path)
            if path.startswith("/posts?"):
                return listed
            if "/p1?" in path:
                return [{"label": "Views", "total": "900"}, {"label": "Likes", "total": "60"}]
            return [{"label": "Views", "total": "40"}]
        with mock.patch.object(P, "_req", side_effect=req):
            ST.fetch_postiz(log=lambda *a: None)
        v = ST.load()["videos"]["cloud"]
        self.assertEqual((v["views"], v["likes"], v["permalink"]), (900, 60, "https://ig/1"))
        self.assertEqual(v["fb"]["views"], 40)
        self.assertNotIn("yt", v)                               # still a draft: no numbers asked for
        self.assertIn("/analytics/post/p1?date=7", calls)
        n = len(calls)
        with mock.patch.object(P, "_req", side_effect=req):
            ST.fetch_postiz(log=lambda *a: None)
        self.assertEqual(len(calls), n + 1)                     # just the list: fresh numbers aren't asked again
        self.assertEqual(ST._score(ST.summary()["rows"][0]), 900)


class Zip(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.mp4 = self.tmp / "v.mp4"
        self.mp4.write_bytes(b"x" * 10)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_answers(self):
        self.assertEqual(Z.link_from('{"files": [{"id": "1", "url": "https://files.example.com/u/a.mp4"}]}'), "https://files.example.com/u/a.mp4")
        self.assertEqual(Z.link_from('{"files": ["https://files.example.com/u/b.mp4"]}'), "https://files.example.com/u/b.mp4")
        self.assertEqual(Z.link_from("https://files.example.com/u/c.mp4\n"), "https://files.example.com/u/c.mp4")
        self.assertIsNone(Z.link_from('{"error": "no"}'))

    def test_upload_once_with_options(self):
        sent = []

        def req(c, method, path, data=None, headers=None, **k):
            sent.append((path, headers))
            return json.dumps({"files": [{"url": "https://files.example.com/u/v.mp4"}]})
        c = {"url": "files.example.com", "token": "t", "expires": "30d"}
        with mock.patch.object(Z, "_req", side_effect=req), mock.patch.object(Z, "LINKS", self.tmp / "links.json"),                 mock.patch.object(Z, "check", return_value="kat"):
            self.assertEqual(Z.upload(self.mp4, c, log=lambda *a: None), "https://files.example.com/u/v.mp4")
            self.assertEqual(Z.upload(self.mp4, c, log=lambda *a: None), "https://files.example.com/u/v.mp4")
        self.assertEqual(len(sent), 1)
        self.assertEqual(sent[0][1]["x-zipline-deletes-at"], "30d")
        self.assertEqual(Z.base(c), "https://files.example.com")

    def test_folder_by_name(self):
        Z._FOLDER.clear()
        rows = json.dumps([{"id": "cm1abc", "name": "Reels"}, {"id": "cm2def", "name": "Other"}])
        with mock.patch.object(Z, "_req", return_value=rows):
            self.assertEqual(Z._options({"folder": "reels"})["x-zipline-folder"], "cm1abc")
            self.assertEqual(Z._options({"folder": "cm2def"})["x-zipline-folder"], "cm2def")
            with self.assertRaisesRegex(Z.ZiplineError, '"Reels", "Other"'):
                Z._options({"folder": "Videos"})
        self.assertEqual(Z._options({}), {})

    def test_cut_off_then_pieces(self):
        paths = []

        def req(c, method, path, data=None, headers=None, **k):
            paths.append(path)
            if path == "/api/upload":
                raise Z.CutOff("10053")
            return json.dumps({"files": [{"url": "https://files.example.com/u/p.mp4"}]})
        c = {"url": "https://files.example.com", "token": "t"}
        with mock.patch.object(Z, "_req", side_effect=req), mock.patch.object(Z, "LINKS", self.tmp / "links.json"),                 mock.patch.object(Z, "check", return_value="kat"):
            self.assertEqual(Z.upload(self.mp4, c, log=lambda *a: None), "https://files.example.com/u/p.mp4")
        self.assertEqual(paths, ["/api/upload", "/api/upload/partial"])

    def test_refused_token_says_so(self):
        with mock.patch.object(Z, "check", side_effect=Z.ZiplineError("Zipline said 401 - the token was refused")),                 mock.patch.object(Z, "LINKS", self.tmp / "links.json"):
            with self.assertRaisesRegex(Z.ZiplineError, "token was refused"):
                Z.upload(self.mp4, {"url": "https://files.example.com", "token": "bad"}, log=lambda *a: None)
        self.assertTrue(Z._cut_off(ConnectionAbortedError(10053, "aborted")))

    def test_cut_off_everywhere_asks_why(self):
        paths = []

        def req(c, method, path, data=None, headers=None, **k):
            paths.append((method, path, len(data or b"")))
            if len(data or b"") > Z.PROBE * 2:
                raise Z.CutOff("10053")
            if method == "DELETE":
                return "{}"
            return json.dumps({"files": [{"id": "probe1", "url": "https://files.example.com/u/x.mp4"}]})
        self.mp4.write_bytes(b"x" * 300000)
        with mock.patch.object(Z, "_req", side_effect=req), mock.patch.object(Z, "LINKS", self.tmp / "links.json"),                 mock.patch.object(Z, "check", return_value="kat"):
            with self.assertRaisesRegex(Z.ZiplineError, "SIZE"):
                Z.upload(self.mp4, {"url": "https://files.example.com", "token": "t"}, log=lambda *a: None)
        self.assertEqual(paths[-1][:2], ("DELETE", "/api/user/files/probe1"))      # the test piece is removed again

    def test_probe_shows_zipline_message(self):
        def req(c, method, path, data=None, headers=None, **k):
            if len(data or b"") > Z.PROBE * 2:
                raise Z.CutOff("10053")
            raise Z.ZiplineError('Zipline said 400: {"error":"Invalid deletes-at"}')
        self.mp4.write_bytes(b"x" * 300000)
        with mock.patch.object(Z, "_req", side_effect=req), mock.patch.object(Z, "LINKS", self.tmp / "links.json"),                 mock.patch.object(Z, "check", return_value="kat"):
            with self.assertRaisesRegex(Z.ZiplineError, "Invalid deletes-at"):
                Z.upload(self.mp4, {"url": "https://files.example.com", "token": "t", "expires": "forever"}, log=lambda *a: None)

    def test_discord_post_gets_the_link(self):
        out = self.tmp / "output"
        out.mkdir()
        mp4 = out / "v.mp4"
        mp4.write_bytes(b"x")
        sent = []

        def req(method, path, body=None, **k):
            if path == "/integrations":
                return [{"id": "dc", "name": "DC", "identifier": "discord"}]
            if path == "/posts":
                sent.append(body)
            return []
        cfg = {"url": "http://x", "api_key": "k", "cover": "off", "channels": {"dc": {"enabled": True, "discord_channel": "1"}}}
        with mock.patch.object(P, "ROOT", self.tmp), mock.patch.object(P, "cfg", return_value=cfg), \
                mock.patch.object(P, "USED_SLOTS", self.tmp / "s.json"), mock.patch.object(P, "_req", side_effect=req), \
                mock.patch.object(P, "upload", return_value={"id": "v", "path": "https://p/v.mp4"}), \
                mock.patch.object(Z, "configured", return_value=True), \
                mock.patch.object(Z, "upload", return_value="https://files.example.com/u/v.mp4"), \
                mock.patch("progress.report"), mock.patch.dict(sys.modules, {"stats": mock.Mock()}):
            P.draft("v", {"dc": {"content": "New video!"}}, log=lambda *a: None, when="2030-01-01T10:00:00Z")
        value = sent[0]["posts"][0]["value"][0]
        self.assertEqual(value, {"content": "New video!\nhttps://files.example.com/u/v.mp4", "image": []})


if __name__ == "__main__":
    unittest.main()
