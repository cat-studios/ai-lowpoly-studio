"""📊 Stats straight from the platforms, and Zipline links for Discord posts. Nothing is sent: the calls are mocked.
python -m unittest discover tests"""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import fbpost  # noqa: E402
import postiz as P  # noqa: E402
import stats as ST  # noqa: E402
import zipline as Z  # noqa: E402


class Direct(unittest.TestCase):
    """The numbers come from the platforms themselves; Postiz is never asked."""
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.p = [mock.patch.object(ST, "STORE", self.tmp / "stats.json"), mock.patch.object(P, "_req", side_effect=AssertionError("Postiz asked")),
                  mock.patch.object(ST, "_video_titles", return_value={"cloud": "How heavy is a cloud?", "cat": "Why does a cat purr at night?"}),
                  mock.patch.object(ST.S, "load_settings", return_value={"instagram": {"token": "EAAx", "user_id": "1"}, "postiz": {"url": "u", "api_key": "k"},
                                                                         "youtube": {"channel_id": "UC1"}, "ideas": {"youtube_key": "k"}})]
        for x in self.p:
            x.start()

    def tearDown(self):
        for x in self.p:
            x.stop()
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_what_went_to_postiz_is_still_noted(self):
        ST.remember_postiz("cloud", [{"postId": "p1", "integration": "ig"}, {"postId": "p2", "integration": "?"}], {"ig": "instagram"})
        self.assertEqual(ST.load()["videos"]["cloud"]["pz"], {"instagram": {"post": "p1", "integration": "ig"}})

    def test_older_instagram_posts_too_and_a_known_link(self):
        ST.save({"videos": {"cloud": {"views": 1, "permalink": "https://ig/old"}}, "posts": []})
        asked = []

        def get(path, token, **k):
            if path.endswith("/insights"):
                return {"data": [{"name": "views", "values": [{"value": 90}]}]}
            asked.append(k.get("after"))
            if not k.get("after"):
                return {"data": [{"id": "n", "caption": "no title", "permalink": "https://ig/new"}], "paging": {"next": "u", "cursors": {"after": "A"}}}
            return {"data": [{"id": "o", "caption": "other words", "permalink": "https://ig/old"}], "paging": {"cursors": {"after": "B"}}}
        with mock.patch.object(ST, "_get", side_effect=get):
            ST.fetch(log=lambda *a: None)
        v = ST.load()["videos"]["cloud"]
        self.assertEqual((asked, v["views"], v["ig_id"]), ([None, "A"], 90, "o"))

    def test_the_newest_posts_count_when_the_older_page_fails(self):
        def get(path, token, **k):
            if k.get("after"):
                raise OSError("down")
            return {"data": []} if path.endswith("/insights") else {
                "data": [{"id": "n", "caption": "How heavy is a cloud?", "like_count": 3}], "paging": {"next": "u", "cursors": {"after": "A"}}}
        with mock.patch.object(ST, "_get", side_effect=get):
            self.assertEqual(ST.fetch(log=lambda *a: None), 1)

    def test_youtube_keeps_the_video_known_by_its_link(self):
        ST.save({"videos": {"cloud": {"yt": {"url": "https://www.youtube.com/shorts/abcdefghi_1", "via": "postiz"}}}, "posts": []})
        with mock.patch.object(ST, "_yt_videos", return_value=(5, [{"id": "abcdefghi_1", "title": "renamed", "views": 8, "likes": 1, "comments": 0}])):
            ST.fetch_youtube(log=lambda *a: None)
        self.assertEqual({k: ST.load()["videos"]["cloud"]["yt"][k] for k in ("id", "views")}, {"id": "abcdefghi_1", "views": 8})

    def facebook(self, call):
        said = []
        with mock.patch.object(fbpost, "load", return_value={"cloud": [{"video_id": "S"}]}), mock.patch.object(fbpost, "call", side_effect=call), \
                mock.patch.object(fbpost, "page_token", return_value=("PG", "Page", "t")):
            ST.fetch_facebook(log=said.append)
        return ST.load()["videos"], said

    def test_facebook_reels_known_by_their_link(self):
        ST.save({"videos": {"cat": {"fb": {"url": "https://www.facebook.com/reel/123", "views": 7}}, "cloud": {"fb": {"url": "https://www.facebook.com/reel/111", "views": 5000}, "yt": {"id": "oldoldold_1", "avg_view_pct": 70}}}, "posts": []})
        ST.update("cloud", {"fb_id": "S", "yt_id": "newnewnew_1"})       # as fbpost / ytpost after posting
        self.assertNotIn("avg_view_pct", ST.load()["videos"]["cloud"]["yt"])
        v, _ = self.facebook(lambda method, path, token, **k: {"data": [{"name": "blue_reels_play_count", "values": [{"value": 40}]}]} if path == "123/video_insights" else {})
        self.assertEqual((v["cat"]["fb"]["views"], v["cat"]["fb"]["id"]), (40, "123"))
        self.assertEqual((v["cloud"]["fb"]["id"], v["cloud"]["fb"].get("views")), ("S", None))      # posted again: not the old post's views

    def test_a_missing_facebook_permission_is_said_once(self):
        ST.save({"videos": {"cat": {"fb": {"url": "https://www.facebook.com/reel/123", "views": 7}}}, "posts": []})
        for text in ("(#200) Permissions error", "(#200) read_insights permission missing"):
            asked = []

            def call(method, path, token, **k):
                if path.endswith("video_insights"):
                    asked.append(path)
                    raise fbpost.FbError(text)
                return {"likes": {"summary": {"total_count": 3}}}
            v, said = self.facebook(call)
            self.assertEqual((len(asked), v["cat"]["fb"]["likes"], v["cat"]["fb"]["views"], v["cloud"]["fb"]["likes"]), (1, 3, 7, 3))   # (same post: its last views stay)
            self.assertEqual(sum("read_insights" in s for s in said), 1)

    def test_an_older_post_with_the_same_title_takes_nothing_over(self):
        ST.save({"videos": {"cloud": {"ig_id": "n", "yt": {"id": "newnewnew_1"}}}, "posts": []})
        posts = [{"id": i, "caption": "How heavy is a cloud?", "permalink": i, "like_count": k} for i, k in (("n", 100), ("o", 1))]
        cats = [{"id": i, "caption": "Why does a cat purr at night?", "permalink": i, "like_count": k} for i, k in (("c2", 50), ("c1", 2))]
        with mock.patch.object(ST, "_get", side_effect=lambda path, *a, **k: {"data": []} if path.endswith("/insights") else {"data": posts + cats}):
            ST.fetch(log=lambda *a: None)
        ups = [{"id": i, "title": "How heavy is a cloud?", "views": k, "likes": 0, "comments": 0} for i, k in (("newnewnew_1", 800), ("oldoldold_1", 2))]
        with mock.patch.object(ST, "_yt_videos", return_value=(5, ups)):
            ST.fetch_youtube(log=lambda *a: None)
        v = ST.load()["videos"]
        self.assertEqual((v["cloud"]["likes"], v["cloud"]["yt"]["views"], v["cat"]["likes"], v["cat"]["ig_id"]), (100, 800, 50, "c2"))

    def test_a_link_taken_off_by_hand_stays_off(self):
        ST.save({"videos": {"cloud": {"ig_id": "x", "permalink": "p"}}, "posts": []})
        ST.update("cloud", {"ig_id": ""})
        with mock.patch.object(ST, "_get", side_effect=lambda path, *a, **k: {"data": [{"id": "x", "caption": "other", "permalink": "p"}]} if "media" in path else {"data": []}):
            self.assertEqual(ST.fetch(log=lambda *a: None), 0)

    def test_one_odd_reel_does_not_stop_the_others(self):
        ST.save({"videos": {"cat": {"fb": {"url": "https://www.facebook.com/reel/123"}}}, "posts": []})

        def call(method, path, token, **k):
            if path == "S/video_insights":
                raise fbpost.FbError("cannot be loaded due to missing permissions, or does not support this operation")
            return {"data": [{"name": "blue_reels_play_count", "values": [{"value": 70}]}]} if path.endswith("insights") else {}
        v, _ = self.facebook(call)
        self.assertEqual(v["cat"]["fb"]["views"], 70)

    def test_a_broken_listing_takes_no_known_link_over(self):
        for link in ({"ig_id": "L"}, {"permalink": "l"}):
            ST.save({"videos": {"cloud": {**link, "views": 900}}, "posts": []})

            def get(path, *a, **k):
                if path.endswith("/insights"):
                    return {"data": []}
                if k.get("after"):
                    raise OSError("timed out")
                return {"data": [{"id": "N", "caption": "How heavy is a cloud?", "permalink": "n"}], "paging": {"next": "u", "cursors": {"after": "x"}}}
            with mock.patch.object(ST, "_get", side_effect=get):
                ST.fetch(log=lambda *a: None)
            v = ST.load()["videos"]["cloud"]
            self.assertEqual((v["views"], v.get("ig_id")), (900, link.get("ig_id")))

    def test_paging_always_ends(self):
        for paging in ({"next": "u"}, {"next": "u", "cursors": {"after": "same"}}):
            with mock.patch.object(ST, "_get", side_effect=lambda path, *a, **k: {"data": [], "paging": paging}) as got:
                ST.fetch(log=lambda *a: None)
            self.assertLessEqual(got.call_count, 2)

    def test_a_limit_stops_the_asking(self):
        asked = []

        def get(path, *a, **k):
            if path.endswith("/insights"):
                asked.append(path)
                raise OSError("(#4) Application request limit reached")
            return {"data": [{"id": str(i), "caption": "x"} for i in range(9)]}
        with mock.patch.object(ST, "_get", side_effect=get):
            ST.fetch(log=lambda *a: None)
        self.assertEqual(len(asked), 1)

    def test_when_it_was_fetched_whichever_platform(self):
        ST.save({"videos": {}, "posts": [], "youtube": {"fetched": 5}, "fb_fetched": 9})
        self.assertEqual(ST.summary()["fetched"], 9)

    def test_only_postiz_is_not_connected(self):
        with mock.patch.object(ST.S, "load_settings", return_value={"postiz": {"url": "u", "api_key": "k"}}):
            self.assertFalse(ST.connected())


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
