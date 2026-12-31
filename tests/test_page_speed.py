"""The pages' lists are kept between looks (settings.glance, videos_web, stats) and files answered with "not changed": never
older than what's on disk. python -m unittest discover tests"""
import gzip
import http.client
import json
import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "web"), str(ROOT / "pipeline")]
import server as SV  # noqa: E402
import settings as S  # noqa: E402
import stats  # noqa: E402
import videos_web as W  # noqa: E402


class Pages(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.eps, self.out = self.root / "episodes", self.root / "output"
        for d in (self.eps, self.out, self.root / "build" / "a"):
            d.mkdir(parents=True)
        for obj, name, val in ((SV, "ROOT", self.root), (SV, "EPISODES", self.eps), (SV, "OUTPUT", self.out), (SV, "WEB", self.root),
                               (W, "LABELS_FILE", self.out / "labels.json"), (stats, "ROOT", self.root),
                               (stats, "STORE", self.root / "stats.json"), (SV, "current_pin", lambda: self.pin), (SV, "logs", mock.Mock())):
            p = mock.patch.object(obj, name, val)
            p.start()
            self.addCleanup(p.stop)
        self.pin = ""
        self.ep("a", title="One")
        (self.out / "a.mp4").write_bytes(b"v")

    def ep(self, name, **more):
        (self.eps / f"{name}.json").write_text(json.dumps({"shots": [{"line": "Hi"}], **more}), encoding="utf-8")

    def video(self, key="a"):
        return next((v for v in W.list_videos() if v["key"] == key), None)

    def test_an_edit_a_render_and_a_delete_show_at_once(self):
        v = self.video()
        self.assertEqual((v["title"], v["cover"], v["thumb"], v["check"], v["nokw"]), ("One", None, None, None, None))
        self.ep("a", title="Two", series={"idea": "x"})
        self.assertEqual((self.video()["title"], self.video()["series"], W.list_episodes()[0]["title"]), ("Two", {"idea": "x"}, "Two"))
        for issues in ([{"what": "x"}], []):                    # a render: its cover, its check
            (self.out / "a_check.json").write_text(json.dumps({"issues": issues}), encoding="utf-8")
            (self.out / "a_cover.jpg").write_bytes(b"j")
            self.assertEqual(self.video()["check"], issues)
        old = self.video()["thumb"]
        os.utime(self.out / "a_cover.jpg", (5, 5))
        self.assertNotEqual(self.video()["thumb"], old)
        (self.out / "a_nokw.mp4").write_bytes(b"v")
        self.assertEqual((self.video()["nokw"], self.video("a_nokw")), ("/media/a_nokw.mp4", None))
        (self.eps / "a.json").write_text("{broken", encoding="utf-8")
        self.assertEqual((self.video()["title"], W.list_episodes()), ("", []))
        W.delete_video("a")
        self.assertEqual(W.list_videos(), [])

    def test_unchanged_files_are_read_once(self):
        W.warm_up()
        with mock.patch.object(S.json, "loads", side_effect=AssertionError("read again")):
            self.assertEqual(S.glance(self.eps / "a.json", W._ep_card)["title"], "One")

    def test_the_closet_shares_what_the_videos_page_read(self):
        """The first look at the Closet read every video's file again, 20 to 30 s with 2,000 of them."""
        import closet_web
        self.ep("a", title="One", outfits={"x": "test_outfit"})
        W.warm_up()
        closet = mock.Mock(outfits=lambda: [{"id": "test_outfit"}])
        with mock.patch.object(closet_web, "module", lambda: closet), mock.patch.object(closet_web.S, "character_ids", lambda: []), \
                mock.patch.object(S.json, "loads", side_effect=AssertionError("read again")):
            self.assertEqual(closet_web.everything()["outfits"][0]["videos"], ["One"])

    def test_one_outfit_is_looked_up_without_reading_the_others(self):
        import closet
        (self.root / "patterns").mkdir()
        (self.root / "patterns" / "catalogue.json").write_text(json.dumps({"a": {"name": "A"}, "b": {"name": "B", "default_for": "x"}, "c": {}}), encoding="utf-8")
        (self.root / ".hidden.json").write_text('["c"]', encoding="utf-8")
        read, real = [], S.read_json
        with mock.patch.object(closet, "CLOSET", self.root), mock.patch.object(closet.S, "read_json", lambda p, *a, **k: read.append(Path(p).parent.name) or real(p, *a, **k)), \
                mock.patch.object(closet.S, "load_character", lambda c: {"outfit": "a"} if c == "y" else {}):
            self.assertEqual([closet.get("b"), closet.get("c"), closet.get("d")], [next(o for o in closet.outfits() if o["id"] == "b"), None, None])
            del read[:]
            self.assertEqual((closet.default_for("x"), closet.default_for("y"), closet.default_for("z")), ("b", "a", closet.PLAIN))
        self.assertEqual({r for r in read if r in "abc"}, {"a", "b"})

    def test_stats_follow_the_script_and_the_render(self):
        stats.save({"videos": {"a": {"views": 5}}, "posts": [], "fetched": 0})
        row = stats.summary()["rows"][0]
        self.assertEqual((row["title"], row["hook"], row["seconds"], row["views"]), ("One", "Hi", None, 5))
        self.ep("a", title="Two")
        (self.root / "build/a/timing.json").write_text('{"total_frames": 90, "fps": 30}', encoding="utf-8")
        self.assertEqual([stats.summary()["rows"][0][k] for k in ("title", "seconds")], ["Two", 3.0])
        self.assertEqual(stats.facts("gone")["title"], "gone")

    def test_a_small_cover(self):
        def ffmpeg(cmd, **kw):
            Path(cmd[-1]).write_bytes(b"small " + Path(cmd[cmd.index("-i") + 1]).read_bytes())
        src = self.out / "a_cover.jpg"
        with mock.patch.object(W.subprocess, "run", side_effect=ffmpeg) as run:
            src.write_bytes(b"1")
            self.assertEqual([W.thumb(src.name).read_bytes() for _ in range(3)], [b"small 1"] * 3)
            self.assertEqual(run.call_count, 1)
            src.write_bytes(b"2")
            os.utime(src, (5, 5))                               # an older file put back counts too
            self.assertEqual(W.thumb(src.name).read_bytes(), b"small 2")
            run.side_effect = OSError("no ffmpeg")
            src.write_bytes(b"3")
            self.assertEqual(W.thumb(src.name), src)

            def cut(cmd, **kw):                                 # stopped halfway
                Path(cmd[-1]).write_bytes(b"half")
                raise W.subprocess.TimeoutExpired(cmd, 20)
            run.side_effect = cut
            self.assertEqual(W.thumb(src.name), src)
            self.assertEqual([p.name for p in (self.root / "build/thumbs").iterdir()], [src.name])

    # ---- over the real server
    def ask(self, path, **headers):
        srv = SV.ThreadingHTTPServer(("127.0.0.1", 0), SV.Handler)
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            c = http.client.HTTPConnection("127.0.0.1", srv.server_address[1], timeout=20)
            c.request("GET", path, headers={k.replace("_", "-"): v for k, v in headers.items()})
            r = c.getresponse()
            r.body = r.read()
            c.close()
            return r
        finally:
            srv.shutdown()
            srv.server_close()

    def test_the_same_file_is_not_sent_twice(self):
        f = self.root / "x.js"
        f.write_text("let a = 1;\n" * 400, encoding="utf-8")
        r = self.ask("/static/x.js", Accept_Encoding="gzip")
        self.assertEqual((gzip.decompress(r.body), r.headers["Content-Encoding"], r.headers["Cache-Control"]), (f.read_bytes(), "gzip", "no-cache"))
        self.assertEqual(self.ask("/static/x.js").body, f.read_bytes())            # who can't unzip gets it as it is
        tag = r.headers["ETag"]
        again = self.ask("/static/x.js", If_None_Match=tag)
        self.assertEqual((again.status, again.body), (304, b""))
        f.write_text("let a = 2;\n" * 400, encoding="utf-8")                      # an edit: sent again, no restart
        self.assertEqual((self.ask("/static/x.js", If_None_Match=tag).status, self.ask("/static/x.js").body), (200, f.read_bytes()))

    def test_videos_go_out_as_before_and_answers_are_not_kept(self):
        (self.out / "a.mp4").write_bytes(b"0123456789" * 500)
        r = self.ask("/media/a.mp4", Range="bytes=2-4", Accept_Encoding="gzip")
        self.assertEqual((r.status, r.body, r.headers["ETag"], r.headers["Content-Encoding"]), (206, b"234", None, None))
        for i in range(30):
            self.ep(f"e{i}", title="A long title for a video")
        r = self.ask("/api/episodes", Accept_Encoding="gzip")
        self.assertEqual((r.headers["Cache-Control"], len(json.loads(gzip.decompress(r.body)))), ("no-store", 31))

    def test_the_pin_comes_first(self):
        (self.out / "a_cover.jpg").write_bytes(b"j")
        tag = self.ask("/media/a_cover.jpg").headers["ETag"]
        self.pin = "1234"
        with mock.patch.object(SV, "local_host", lambda h: False), mock.patch.object(SV, "_SECRET", [b"k" * 32]):
            for path in ("/media/a_cover.jpg", "/media/thumb/a_cover.jpg"):
                self.assertEqual(self.ask(path, If_None_Match=tag).status, 303)
        self.assertEqual(self.ask("/media/thumb/..%2Fx_cover.jpg").status, 404)


if __name__ == "__main__":
    unittest.main()
