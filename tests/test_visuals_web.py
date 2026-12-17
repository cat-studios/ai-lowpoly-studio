"""Pictures on cue, the editor's API (web/visuals_web.py) over a real local server: no AI, no drawing.
python -m unittest discover tests"""
import http.client
import json
import socket
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "web"), str(ROOT / "pipeline")]
import server  # noqa: E402
import visuals  # noqa: E402
import visuals_web as W  # noqa: E402

LINE = "The volcano never sleeps."
PIC = {"kind": "picture", "subject": "a volcano", "word": "volcano"}


def made(source, ext, *more):
    return subprocess.run([server.FFMPEG, "-nostdin", "-loglevel", "error", "-f", "lavfi", "-i", source, "-frames:v", "1", *more,
                           "-f", "image2pipe", "-c:v", {"png": "png", "jpg": "mjpeg"}[ext], "-"], capture_output=True, check=True).stdout


def rgba(path):
    """(width, height, pixels)"""
    raw = path.read_bytes()
    w, h = int.from_bytes(raw[16:20]), int.from_bytes(raw[20:24])
    return w, h, subprocess.run([server.FFMPEG, "-nostdin", "-loglevel", "error", "-i", str(path), "-f", "rawvideo", "-pix_fmt", "rgba",
                                 "-"], capture_output=True, check=True).stdout


class Web(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root, self.jobs = Path(tmp.name), []
        for target, name, value in ((server, "ROOT", self.root), (server, "submit", lambda j: self.jobs.append(j) or j),
                                    (server, "current_pin", lambda: ""), (server.logs, "request", lambda *a: None),
                                    (server.logs, "error", lambda *a: None), (server.logs, "job_created", lambda *a: None)):
            p = mock.patch.object(target, name, value)
            p.start()
            self.addCleanup(p.stop)
        srv = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        self.port = srv.server_address[1]
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)

    def ask(self, path, body=None, method="POST", **headers):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=60)
        self.addCleanup(c.close)
        if not isinstance(body, (bytes, type(None))):
            body, headers = json.dumps(body), {"Content-Type": "application/json"}
        c.request(method, path, body, headers)
        r = c.getresponse()
        raw = r.read()
        return r.status, json.loads(raw) if "json" in r.getheader("Content-Type") else raw

    def kept(self):
        return list((self.root / "assets/visuals").glob("*"))

    # choose
    def test_choose(self):
        picked = {"1": {**PIC, "file": "assets/visuals/a.png"}, "2": PIC}
        with mock.patch.object(visuals.llm, "chat_json", return_value=picked):
            ask = {"title": "Fire", "shots": [{"line": LINE}, {"line": LINE}]}
            self.assertEqual(self.ask("/api/visuals/choose", ask), (200, {"visuals": {"1": {**PIC, "where": "auto"}}, "note": ""}))
            got = self.ask("/api/visuals/choose", {**ask, "captions": {"style": "build"}})[1]["visuals"]
            self.assertEqual(list(got), ["0", "1"])                     # Big sentence text: the title isn't there

    def test_choose_ai_off(self):
        with mock.patch.object(visuals.llm, "chat_json", side_effect=OSError("off")):
            code, got = self.ask("/api/visuals/choose", {"shots": [{"line": "Hi."}, {"line": "It is 46% fake."}]})
        self.assertEqual((code, got["visuals"]["1"]["value"]), (200, 46))
        self.assertIn("didn't answer", got["note"])

    def test_choose_odd_bodies(self):
        for body in ([], {}, {"shots": "x"}, {"shots": [1]}):
            self.assertEqual(self.ask("/api/visuals/choose", body)[0], 400, body)

    # draw
    def draw(self, **more):
        code, got = self.ask("/api/visuals/draw", {"visual": PIC, "line": LINE, **more})
        self.assertEqual(code, 200, got)
        job = self.jobs[-1]
        return got, job, json.loads(Path(job.cmd[-1]).read_text(encoding="utf-8"))

    def test_draw_is_a_job(self):
        got, job, spec = self.draw(visual={**PIC, "file": "../../x.png", "evil": 1})
        self.assertEqual((got["lane"], got["result"]), ("other", {"line": LINE, "visual": None}))
        self.assertEqual(spec, {"visual": {**PIC, "where": "auto"}, "line": LINE})
        self.assertEqual(job.cmd[2:4], [str(server.PIPE / "visuals.py"), "draw"])
        job.log = ["[pictures] x", 'VISUAL={"kind": "picture", "file": "assets/visuals/n.png"}']
        job.on_done(job)
        self.assertEqual(job.result, {"line": LINE, "visual": {"kind": "picture", "file": "assets/visuals/n.png"}})

    def test_draw_for_the_place(self):
        spec = self.draw(set="r_classroom", set_variant=0, title="x")[2]
        self.assertEqual(spec["style"], "chalk")
        self.assertGreater(spec["shape"][0], spec["shape"][1])
        for more in ({"visual": {**PIC, "where": "float"}, "set": "r_classroom"}, {"set": "cafe"}, {"set": "new:bakery"},
                     {"set": "gone"}, {"set": "../../config/settings"}, {"set": ["x"]}):
            self.assertNotIn("style", self.draw(**more)[2], more)

    def test_draw_refuses(self):
        for visual in (None, {**PIC, "kind": "words", "text": "never"}, {**PIC, "word": "pill"}, {**PIC, "subject": "Pikachu"},
                       {**PIC, "subject": "a big volcano " * 30}):
            code, got = self.ask("/api/visuals/draw", {"visual": visual, "line": LINE})
            self.assertEqual((code, "can't be drawn" in got["error"]), (400, True), visual)
        self.assertEqual(self.jobs, [])

    # upload
    def test_upload_and_show(self):
        raw = made("testsrc2=s=1600x800", "jpg")
        names = []
        for name in ("my cat.jpg", "../../config/settings.json"):
            code, got = self.ask("/api/visuals/upload", raw, **{"X-Filename": name, "Content-Type": "image/jpeg"})
            self.assertEqual((code, got["note"]), (200, ""))
            self.assertRegex(got["file"], r"^assets/visuals/[0-9a-f]{12}\.png$")
            names.append(got["file"])
        self.assertNotEqual(*names)
        self.assertEqual(len(self.kept()), 2)
        self.assertEqual(rgba(self.root / names[0])[:2], (1024, 512))          # never stretched
        self.assertEqual(self.ask("/visualimg/" + Path(names[0]).name, method="GET"), (200, (self.root / names[0]).read_bytes()))

    def test_upload_trims_see_through_margins(self):
        raw = made("color=black@0:s=400x300,format=rgba,drawbox=x=100:y=50:w=60:h=40:c=red:t=fill:replace=1", "png")
        w, h, px = rgba(self.root / self.ask("/api/visuals/upload", raw)[1]["file"])
        self.assertEqual((w, h, px[3]), (62, 42, 0))                            # and a pixel round it: still a cut-out
        self.assertEqual(px[4 * (w + 1) + 3], 255)
        raw = made("testsrc2=s=40x30,format=rgba", "png")
        self.assertEqual(rgba(self.root / self.ask("/api/visuals/upload", raw)[1]["file"])[:2], (40, 30))

    def test_upload_without_ffmpeg_keeps_it_and_says_so(self):
        raw = made("testsrc2=s=40x30", "png")
        with mock.patch.object(server, "FFMPEG", "no_such_program"):
            code, got = self.ask("/api/visuals/upload", raw)
        self.assertEqual((code, (self.root / got["file"]).read_bytes()), (200, raw))
        self.assertIn("couldn't be trimmed", got["note"])

    def test_upload_refuses(self):
        png, jpg = made("testsrc2=s=640x480", "png"), made("testsrc2=s=640x480", "jpg")
        bomb = png[:16] + (60000).to_bytes(4) * 2 + png[24:]
        for raw, why in ((b"GIF89a" + bytes(50), "PNG or JPG"), (b"<svg/>", "PNG or JPG"), (png[:len(png) // 2], "opened"),
                         (jpg[:len(jpg) // 2], "opened"), (bomb, "opened"), (b"", "at most 20 MB"),
                         (made("color=black@0:s=40x30,format=rgba", "png"), "see-through")):
            code, got = self.ask("/api/visuals/upload", raw)
            self.assertEqual(code, 400)
            self.assertIn(why, got["error"])
        self.assertEqual(self.kept(), [])

    def raw_upload(self, length, body):
        """A request whose Content-Length says something else than what comes."""
        with socket.create_connection(("127.0.0.1", self.port), timeout=20) as s:
            s.sendall(b"POST /api/visuals/upload HTTP/1.1\r\nHost: x\r\nContent-Length: %d\r\n\r\n" % length + body)
            s.shutdown(socket.SHUT_WR)
            return s.makefile("rb").read().decode()

    def test_upload_too_big_or_cut_short(self):
        self.assertIn("at most 20 MB", self.raw_upload(W.MAX_BYTES + 1, b""))
        self.assertIn("at most 20 MB", self.raw_upload(-5, b""))
        self.assertIn("at most 20 MB", self.ask("/api/visuals/upload", bytes(W.MAX_BYTES + 2 ** 20))[1]["error"])    # all of it sent
        self.assertIn("cut short", self.raw_upload(500_000, made("testsrc2=s=64x48", "png")))
        self.assertEqual(self.kept(), [])

    # remix
    def test_a_remix_in_another_place_keeps_the_pictures(self):
        episodes = self.root / "episodes"
        episodes.mkdir()
        src = {"title": "Fire", "set": "cafe", "script": "Look at this.\nNo.\nThe volcano never sleeps at all tonight.\nNo.",
               "shots": [{"line": "Look at this."}, {"line": "No."}, {"line": "The volcano never sleeps", "beat_group": 3, "visual": PIC},
                         {"line": "at all tonight.", "beat_group": 3}, {"line": "No.", "visual": {**PIC, "word": "No"}}]}
        (episodes / "fire.json").write_text(json.dumps(src))
        made = []
        with mock.patch.object(server, "EPISODES", episodes), \
                mock.patch.object(server, "queue_render", lambda p: made.append(p) or server.Job("render", "x", [])):
            code, got = self.ask("/api/remix", {"episode": "fire", "variants": [{"set": "park"}]})
        self.assertEqual(code, 200, got)
        shots = json.loads(made[0].read_text(encoding="utf-8"))["shots"]
        self.assertEqual([(text, shots[a].get("visual", {}).get("word")) for a, _, text in visuals.lines(shots)],
                         [("Look at this.", None), ("No.", None), ("The volcano never sleeps at all tonight.", "volcano"), ("No.", "No")])

    def test_not_found(self):
        folder = self.root / "assets/visuals"
        folder.mkdir(parents=True)
        (folder / "index.json").write_text("{}")
        for method, path in (("GET", "/visualimg/gone.png"), ("GET", "/visualimg/index.json"), ("GET", "/visualimg/..%2f..%2fx.png"),
                             ("GET", "/visualimg/..%5cx.png"), ("GET", "/api/visuals/upload"), ("POST", "/api/visuals/nope"),
                             ("POST", "/api/visuals/upload/x"), ("POST", "/api/visuals")):
            self.assertEqual(self.ask(path, method=method)[0], 404, path)


if __name__ == "__main__":
    unittest.main()
