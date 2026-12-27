"""The Gameplay page's API (web/gameplay_web.py) over a real local server: uploads of any size that go on after a break.
python -m unittest discover tests"""
import http.client
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock
from urllib.parse import quote

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "web"), str(ROOT / "pipeline"), str(ROOT / "tests")]
import gamemedia  # noqa: E402
import gameplay  # noqa: E402
import gameplay_web as W  # noqa: E402
import server  # noqa: E402
import steamrec  # noqa: E402
import test_steamrec as FAKE  # noqa: E402

GB = 10 ** 9
STEP = 100_000


def free(n):
    return mock.patch.object(W.shutil, "disk_usage", lambda p: SimpleNamespace(free=n))


class Studio(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.clip = gamemedia.clip(Path(tmp.name) / "clip.mp4", seconds=6, burst=(1, 5)).read_bytes()
        cls.quiet = gamemedia.clip(Path(tmp.name) / "quiet.mkv", seconds=3, burst=(1, 2), sound=False).read_bytes()

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root, self.pin, self.client = Path(tmp.name), "", None
        real = server.Handler.setup

        def setup(h):
            if self.client:
                h.client_address = (self.client, 5)
            real(h)
        for target, name, value in ((server, "ROOT", self.root), (server, "current_pin", lambda: self.pin),
                                    (server.Handler, "setup", setup), (server.logs, "request", lambda *a: None),
                                    (server.logs, "event", lambda *a: None), (server.logs, "error", lambda *a: None)):
            p = mock.patch.object(target, name, value)
            p.start()
            self.addCleanup(p.stop)
        room = free(100 * GB)
        room.start()
        self.addCleanup(room.stop)
        self.serve()

    def serve(self):
        srv = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        self.port = srv.server_address[1]
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)

    def ask(self, path, body=None, method="POST", **headers):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=60)
        self.addCleanup(c.close)
        if not isinstance(body, (bytes, type(None))):
            body, headers = json.dumps(body), {"Content-Type": "application/json", **headers}
        c.request(method, path, body, headers)
        r = c.getresponse()
        return r.status, json.loads(r.read())

    def start(self, name="clip.mp4", size=None, modified=1):
        return self.ask("/api/gameplay/upload", {"name": name, "size": len(self.clip) if size is None else size, "modified": modified})

    def put(self, rid, at, data):
        return self.ask(f"/api/gameplay/upload/{rid}?at={at}", data, "PUT")

    def send(self, rid, data, at=0):
        """The rest of a file, piece by piece; the last answer."""
        for k in range(at, len(data), STEP):
            got = self.put(rid, k, data[k:k + STEP])
            if got[0] != 200:
                break
        return got

    def open_piece(self, rid, at, says, data):
        """A sender that says `says` bytes come, sends `data` and then nothing more."""
        s = socket.create_connection(("127.0.0.1", self.port), timeout=30)
        self.addCleanup(s.close)
        s.sendall(f"PUT /api/gameplay/upload/{rid}?at={at} HTTP/1.1\r\nHost: localhost\r\nContent-Length: {says}\r\n\r\n".encode() + data)
        return s

    def until(self, have, **file):
        end = time.monotonic() + 10
        while (got := self.start(**file)[1])["have"] != have and time.monotonic() < end:
            time.sleep(0.02)
        self.assertEqual(got["have"], have)
        return got

    def at(self, rid, name="source.part"):
        return self.root / "recordings" / rid / name

    def record(self, rid):
        return json.loads(self.at(rid, "recording.json").read_text(encoding="utf-8"))

    def trashed(self):
        return [p.name for p in (self.root / "recordings/.trash").glob("*")]


class Uploads(Studio):
    # ---- going on
    def test_goes_on_after_a_break(self):
        code, got = self.start()
        rid = got["id"]
        self.assertEqual((code, got), (200, {"id": rid, "have": 0, "ready": False}))
        self.assertRegex(rid, r"^clip_mp4_[0-9a-f]{8}$")
        self.assertEqual(self.put(rid, 0, self.clip[:STEP])[1], {"id": rid, "have": STEP, "ready": False})
        self.open_piece(rid, STEP, STEP, self.clip[STEP:STEP + 40_000]).close()
        self.assertEqual(self.until(STEP + 40_000)["id"], rid)
        self.assertEqual(self.at(rid).stat().st_size, STEP + 40_000)
        self.assertNotIn("seconds", self.record(rid))
        self.serve()                                                    # the studio was restarted
        W.LOCKS.clear()
        self.assertEqual(self.send(rid, self.clip, STEP + 40_000), (200, {"id": rid, "have": len(self.clip), "ready": True}))
        self.assertEqual(self.at(rid, "source.mp4").read_bytes(), self.clip)
        self.assertFalse(self.at(rid).exists())
        rec = self.record(rid)
        self.assertAlmostEqual(rec["seconds"], 6, delta=0.1)
        self.assertEqual((rec["w"], rec["h"], rec["silent"], len(rec["tracks"]), rec["name"], rec["size"], rec["videos"]),
                         (640, 360, False, 1, "clip.mp4", len(self.clip), []))
        self.assertEqual(self.start(), (200, {"id": rid, "have": len(self.clip), "ready": True}))      # asked for again
        self.assertEqual(self.put(rid, 0, self.clip[:STEP])[0], 409)
        self.assertEqual(self.at(rid, "source.mp4").read_bytes(), self.clip)

    def test_a_piece_in_the_wrong_place(self):
        rid = self.start()[1]["id"]
        self.put(rid, 0, self.clip[:STEP])
        for where in (0, STEP - 1, STEP + 1, 2 ** 33):                    # the first = the same piece a second time
            self.assertEqual(self.put(rid, where, self.clip[:STEP])[0], 409)
        self.assertEqual(self.ask(f"/api/gameplay/upload/{rid}", b"x", "PUT")[0], 409)       # no place given
        self.assertEqual(self.at(rid).read_bytes(), self.clip[:STEP])

    def test_never_more_than_announced(self):
        rid = self.start(size=1000)[1]["id"]
        self.assertEqual(self.put(rid, 0, b"x" * 1001)[0], 400)
        self.assertEqual(self.start(size=1000)[1]["have"], 0)
        self.assertEqual(self.put(rid, 0, b"x" * 999)[1]["have"], 999)
        self.assertEqual(self.put(rid, 999, b"xx")[0], 400)
        self.assertEqual(self.at(rid).stat().st_size, 999)

    def test_two_files_at_once(self):
        a, b = self.start()[1]["id"], self.start(modified=2)[1]["id"]     # the same name and size
        self.assertNotEqual(a, b)
        said = []
        both = [threading.Thread(target=lambda r=r: said.append(self.send(r, self.clip))) for r in (a, b)]
        [t.start() for t in both]
        [t.join() for t in both]
        self.assertEqual([x[1]["ready"] for x in said], [True, True])
        for r in (a, b):
            self.assertEqual(self.at(r, "source.mp4").read_bytes(), self.clip)

    def test_two_tabs_send_the_same_file(self):
        rid, said = self.start()[1]["id"], []

        def tab():
            for _ in range(500):
                got = self.start()[1]
                if got["ready"]:
                    return said.append(got)
                self.put(rid, got["have"], self.clip[got["have"]:got["have"] + 30_000])
        tabs = [threading.Thread(target=tab) for _ in range(3)]
        [t.start() for t in tabs]
        [t.join() for t in tabs]
        self.assertEqual(len(said), 3)
        self.assertEqual(self.at(rid, "source.mp4").read_bytes(), self.clip)

    def test_a_stalled_sender_stops_nobody(self):
        rid = self.start()[1]["id"]
        with mock.patch.object(W, "STALLED", 1.5):
            s = self.open_piece(rid, 0, len(self.clip), self.clip[:STEP])
            time.sleep(0.2)
            began = time.monotonic()
            self.assertEqual(self.start()[1]["have"], 0)
            self.assertTrue(self.send(rid, self.clip)[1]["ready"])      # the same file, sent anew
            self.assertEqual(self.start(name="other.mp4")[0], 200)
            self.assertLess(time.monotonic() - began, 10)
            self.assertTrue(s.recv(100))                                # and it's let go
        self.assertEqual(self.at(rid, "source.mp4").read_bytes(), self.clip)

    def test_more_than_32_bits(self):
        size = 20 * 2 ** 30
        rid = self.start(size=size)[1]["id"]
        with mock.patch.object(W, "_have", lambda folder, rec: size - 10):
            self.assertEqual(self.put(rid, size - 10, b"x" * 11)[0], 400)
            self.assertEqual(self.put(rid, size - 9, b"x")[0], 409)
        self.assertEqual(self.record(rid)["size"], size)

    # ---- the end
    def test_finishing_again(self):
        rid = self.start()[1]["id"]
        for broken in ((W, "_move", PermissionError("in use")), (W.gameplay, "probe", RuntimeError("the studio stopped"))):
            with mock.patch.object(*broken[:2], side_effect=broken[2]):
                have = self.start()[0]
                self.assertEqual((self.send(rid, self.clip) if have == 200 else self.start())[0], 500)
        self.assertNotIn("seconds", self.record(rid))
        self.assertTrue(self.start()[1]["ready"])
        self.assertEqual(self.at(rid, "source.mp4").read_bytes(), self.clip)
        self.assertEqual(self.trashed(), [])

    def test_in_use_for_a_moment(self):
        rid = self.start()[1]["id"]
        self.send(rid, self.clip[:-10])
        with self.at(rid).open("rb") as fh:                             # a virus scanner looks at it
            threading.Timer(0.3, fh.close).start()
            self.assertTrue(self.put(rid, len(self.clip) - 10, self.clip[-10:])[1]["ready"])

    def test_not_a_video(self):
        junk = os.urandom(STEP + 5)
        rid = self.start(size=len(junk))[1]["id"]
        code, got = self.send(rid, junk)
        self.assertEqual((code, got["error"]), (400, "couldn't read this as a video"))
        self.assertFalse(self.at(rid).parent.exists())
        self.assertEqual(len(self.trashed()), 1)
        self.assertTrue(self.trashed()[0].startswith(rid))
        self.assertEqual(self.start(size=len(junk))[1]["have"], 0)

    def test_without_sound(self):
        rid = self.start("q.MKV", len(self.quiet))[1]["id"]
        self.assertTrue(self.send(rid, self.quiet)[1]["ready"])
        self.assertEqual((self.record(rid)["silent"], self.record(rid)["file"]), (True, "source.mkv"))

    def test_silent(self):
        d = self.root
        gamemedia.ff("-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-f", "lavfi", "-i", "sine=f=440:r=48000", "-map", "0", "-map", "1",
                     "-t", 8, d / "two.mka")
        self.assertTrue(gameplay.silent(d / "two.mka", 8, [0]))
        self.assertFalse(gameplay.silent(d / "two.mka", 8, [0, 1]))
        self.assertTrue(gameplay.silent(d / "two.mka", 8, []))
        self.assertFalse(gameplay.silent(d / "two.mka", 8, [5]))        # couldn't listen: never called silent
        with mock.patch.object(gameplay.awake, "run", side_effect=subprocess.TimeoutExpired("ffmpeg", 120)):
            self.assertFalse(gameplay.silent(d / "two.mka", 8, [0]))

    def test_ffprobe_fails_on_a_good_file(self):
        rid = self.start()[1]["id"]
        for code, out, err in ((1, "{\n\n}\n", "source.mp4: Permission denied"), (0xC0000005, '{"streams": [', "")):
            with mock.patch.object(gameplay.awake, "run", return_value=subprocess.CompletedProcess([], code, out, err)):
                have = self.start()[0]
                self.assertEqual((self.send(rid, self.clip) if have == 200 else self.start())[0], 500)
        self.assertEqual(self.trashed(), [])
        self.assertTrue(self.start()[1]["ready"])

    # ---- room
    def test_no_room(self):
        with free(7 * GB):
            code, got = self.start(size=3 * GB)
            self.assertEqual((code, got["error"]), (400, "Not enough room: this needs 8.0 GB, 7.0 GB is free"))
            self.assertFalse((self.root / "recordings").exists())
            self.assertEqual(self.start(size=2 * GB)[0], 200)
        with free(5 * GB + len(self.clip) - STEP):                      # only what is still missing counts
            self.assertEqual(self.start()[0], 400)
        rid = self.start()[1]["id"]
        self.put(rid, 0, self.clip[:STEP])
        with free(5 * GB + len(self.clip) - STEP):
            self.assertEqual(self.start()[0], 200)
        with free(GB):                                                  # it filled up meanwhile
            self.assertIn("1.0 GB is free", self.put(rid, STEP, self.clip[STEP:2 * STEP])[1]["error"])
        self.assertEqual(self.start()[1]["have"], STEP)
        self.assertTrue(self.send(rid, self.clip, STEP)[1]["ready"])
        with free(0):
            self.assertTrue(self.start()[1]["ready"])

    def test_the_disk_is_full_in_the_middle_of_a_piece(self):
        rid = self.start()[1]["id"]
        room = iter([100 * GB, 0])
        with mock.patch.object(W.shutil, "disk_usage", lambda p: SimpleNamespace(free=next(room))), \
                mock.patch.object(W, "_append", side_effect=OSError(28, "No space left on device")):
            code, got = self.put(rid, 0, self.clip[:STEP])
        self.assertEqual(code, 400)
        self.assertIn("Not enough room", got["error"])
        self.assertTrue(self.send(rid, self.clip)[1]["ready"])

    # ---- what's refused
    def test_names(self):
        for name in ("\U0001f3ae Söldner " + "x" * 400 + ".mp4", "日本.MOV", "..\\..\\up.mp4", "../../up.mp4", "con.mp4"):
            code, got = self.start(name)
            self.assertEqual(code, 200, name)
            self.assertRegex(got["id"], r"^[a-z0-9_]{1,60}$")
            self.assertEqual(self.at(got["id"]).parent.parent, self.root / "recordings")
        self.assertEqual(len(list((self.root / "recordings").iterdir())), 5)
        self.assertEqual([p.name for p in self.root.iterdir()], ["recordings"])
        self.assertEqual(self.record(self.start("日本.MOV")[1]["id"])["name"], "日本.MOV")

    def test_refused(self):
        for name, size, modified in (("a.exe", 5, 1), ("mp4", 5, 1), ("", 5, 1), (None, 5, 1), ("a.mp4", 0, 1), ("a.mp4", -5, 1),
                                     ("a.mp4", "5", 1), ("a.mp4", 5.5, 1), ("a.mp4", True, 1), ("a.mp4", 5, None), ("\ud800.mp4", 5, 1)):
            self.assertEqual(self.ask("/api/gameplay/upload", {"name": name, "size": size, "modified": modified})[0], 400, (name, size))
        self.assertEqual(self.ask("/api/gameplay/upload", [1])[0], 400)
        code, got = self.ask("/api/gameplay/upload", {"name": "a.TS", "size": 5, "modified": 1})
        self.assertEqual((code, "Remux Recordings" in got["error"]), (400, True))
        page = (Path(__file__).resolve().parent.parent / "web" / "js" / "gameplay.js").read_text(encoding="utf-8")
        accept = page.split('accept="video/*,')[1].split('"')[0].split(",")
        self.assertEqual(sorted(accept), sorted(W.VIDEO_EXT))
        (self.root / "recording.json").write_text("{}", encoding="utf-8")
        for rid in ("../x", "..%2Fx", "..%5Cx", "..", ".trash", "UP", "a" * 61, "nobody_12345678"):
            self.assertEqual(self.put(rid, 0, b"x")[0], 404, rid)
        self.assertFalse((self.root / "recordings").exists())

    def test_a_refused_piece_gets_its_answer(self):
        rid, big = self.start()[1]["id"], bytes(8 << 20)                # unread bytes would reset the connection
        for _ in range(5):
            self.assertEqual(self.put("nobody_12345678", 0, big)[0], 404)
            self.assertEqual(self.put(rid, 5, big)[0], 409)
            self.assertEqual(self.put(rid, "9" * 5000, big)[0], 409)
            self.assertEqual(self.put(rid, 0, big)[0], 400)

    def test_no_length(self):
        rid = self.start()[1]["id"]
        for line in ("Transfer-Encoding: chunked\r\n\r\n1\r\nx\r\n0\r\n", "\r\n".strip(), "Content-Length: -1\r\n", "Content-Length: x\r\n",
                     f"Content-Length: {server.MAX_UPLOAD + 1}\r\n"):
            s = socket.create_connection(("127.0.0.1", self.port), timeout=10)
            self.addCleanup(s.close)
            s.sendall(f"PUT /api/gameplay/upload/{rid}?at=0 HTTP/1.1\r\nHost: localhost\r\n{line}\r\n".encode())
            self.assertIn(b" 400 ", s.recv(100), line)
        self.assertFalse(self.at(rid).exists())

    def test_who_may_send(self):
        rid = self.start()[1]["id"]             # (nothing is sent along: Windows aborts a refused connection with unread bytes)
        for method, path in (("POST", "/api/gameplay/upload"), ("PUT", f"/api/gameplay/upload/{rid}?at=0")):
            self.assertEqual(self.ask(path, b"", method, Origin="https://evil.example")[0], 403)
        self.pin, self.client = "4711", "192.168.1.50"
        for method, path in (("POST", "/api/gameplay/upload"), ("PUT", f"/api/gameplay/upload/{rid}?at=0")):
            self.assertEqual(self.ask(path, b"", method, Host="192.168.1.20:8765")[0], 401)
        self.assertFalse(self.at(rid).exists())


class Making(Studio):
    """The API with jobs that are only put in the line."""
    def setUp(self):
        super().setUp()
        for p in (mock.patch.dict(server.JOBS, clear=True), mock.patch.object(server, "OUTPUT", self.root / "output"),
                  mock.patch.object(server, "submit", lambda job: server.JOBS.setdefault(job.id, job)),
                  mock.patch.object(server.logs, "job_created", lambda *a: None), mock.patch.object(W.S, "character_ids", lambda: ["amber", "catgirl"]),
                  mock.patch.object(W.S, "load_settings", lambda: json.loads(json.dumps(W.S.DEFAULTS)))):
            p.start()
            self.addCleanup(p.stop)

    def ready(self, name="clip.mp4", data=None, modified=1):
        data = data or self.clip
        rid = self.start(name, len(data), modified)[1]["id"]
        self.assertTrue(self.send(rid, data)[1]["ready"])
        return rid

    def make(self, rid, **b):
        return self.ask("/api/gameplay/make", {"id": rid, "game": "", "length": "30-60", "sound": "on", **b})

    def list(self):
        return self.ask("/api/gameplay", method="GET")[1]


class Make(Making):
    """From a recording to the job, over the API."""
    def test_the_job(self):
        rid = self.ready()
        code, got = self.make(rid, game="  Some\nGame\0 ", length="15-30", sound="quiet", tracks=[0])
        self.assertEqual((code, got["note"]), (200, ""))
        job = server.JOBS[got["job"]["id"]]
        key = job.result["video"]
        self.assertRegex(key, r"^gameplay_some_game_\d{6}_\d{6}$")
        self.assertEqual(job.result, {"video": key, "recording": rid})
        self.assertEqual((job.kind, server.lane_of(job)), ("gameplay", "render"))
        self.assertEqual(job.cmd, [sys.executable, "-u", str(server.PIPE / "gameplay.py"), "make", rid, "--key", key, "--game=Some Game",
                                   "--length=15-30", "--sound=quiet", "--tracks=0", "--character=catgirl", "--mode=player", "--side=right", "--size=normal"])     # (a page from before)
        self.assertNotIn("hint", self.record(rid))
        self.assertEqual(self.list()["recordings"][0]["job"]["id"], job.id)
        self.assertEqual(self.make(rid)[0], 400)                        # a double tap
        job.status = "failed"
        self.assertEqual(self.list()["recordings"][0]["job"]["status"], "failed")
        self.assertEqual(self.make(rid)[0], 200)

    def test_the_name_when_no_game_is_given(self):
        rid = self.ready("日本 run.mp4")
        job = server.JOBS[self.make(rid)[1]["job"]["id"]]
        self.assertRegex(job.result["video"], r"^gameplay_run_\d{6}_\d{6}$")
        job.status = "done"
        rec = self.at(rid, "recording.json")
        rec.write_text(json.dumps({**self.record(rid), "game": "Old Game"}), encoding="utf-8")
        self.assertIn("--game=Old Game", server.JOBS[self.make(rid)[1]["job"]["id"]].cmd)
        self.assertEqual(self.list()["games"], ["Old Game"])

    def test_two_at_once_get_their_own_names(self):
        rids = [self.ready(modified=n) for n in range(3)]
        with mock.patch.object(W, "_key_time", side_effect=["a", "a", "b", "a", "b", "c"]), mock.patch.object(W.time, "sleep"):
            keys = [self.make(r, game="x")[1]["job"]["result"]["video"] for r in rids]
        self.assertEqual(keys, ["gameplay_x_a", "gameplay_x_b", "gameplay_x_c"])

    def test_refused_choices(self):
        rid = self.ready()
        for b in ({"length": "5"}, {"length": ["30-60"]}, {"sound": "loud"}, {"sound": None}, {"tracks": [1]}, {"tracks": [True]}, {"tracks": ["0"]},
                  {"tracks": 0}, {"tracks": [[0]]}, {"game": 5}):
            self.assertEqual(self.make(rid, **b)[0], 400, b)
        half = self.start(modified=2)[1]["id"]
        self.assertEqual(self.make(half)[0], 400)
        for other in ("nobody_12345678", "../x", ".trash", None, 5):
            self.assertEqual(self.make(other)[0], 404, other)
        self.assertEqual(self.ask("/api/gameplay/make", [1])[0], 404)
        self.assertEqual(server.JOBS, {})
        self.assertEqual(self.make(rid, tracks=[])[0], 200)             # every box unticked

    def test_who_speaks(self):
        rid = self.ready()
        for b, want in (({"character": "amber", "mode": "teasing", "side": "left", "size": "small"},
                         ["--character=amber", "--mode=teasing", "--side=left", "--size=small"]),
                        ({"character": "none"}, ["--character=none", "--mode=player", "--side=right", "--size=normal"])):
            job = server.JOBS[self.make(rid, **b)[1]["job"]["id"]]
            self.assertEqual(job.cmd[-4:], want)
            with mock.patch.object(gameplay, "make") as made, mock.patch("builtins.print"):
                gameplay.main(job.cmd[3:])                              # the job itself takes every one of them
            self.assertEqual([f"--{k}={v}" for k, v in made.call_args.kwargs.items()], want)
            job.status = "done"
        for b in ({"character": "nobody"}, {"character": "../x"}, {"character": None}, {"character": ["amber"]}, {"mode": "loud"}, {"mode": None},
                  {"side": "top"}, {"size": ["small"]}, {"hint": 5}, {"hint": None}):
            self.assertEqual(self.make(rid, **b)[0], 400, b)
        self.assertIn("doesn't exist", self.make(rid, character="nobody")[1]["error"])

    def test_the_hint_is_only_in_the_recording(self):
        rid, lines = self.ready(), []
        with mock.patch.object(server.logs, "request", lambda *a: lines.append(str(a))):
            job = server.JOBS[self.make(rid, hint="  my first\n try\0 " + "x" * 400)[1]["job"]["id"]]
        self.assertEqual(self.record(rid)["hint"], {"key": job.result["video"], "text": ("my first try " + "x" * 400)[:300]})
        self.assertNotIn("hint", self.list()["recordings"][0])
        self.assertIn("hint=***", lines[0])
        self.assertNotIn("first", str(lines) + str(job.cmd) + json.dumps(job.to_dict()))
        job.status = "done"
        self.make(rid)
        self.assertNotIn("hint", self.record(rid))                      # the next video doesn't get the old one

    def test_the_hint_is_there_before_the_job_starts(self):
        rid, seen = self.ready(), []
        with mock.patch.object(server, "submit", lambda job: seen.append((job.result["video"], self.record(rid)["hint"])) or job):
            self.assertEqual(self.make(rid, hint="my first try")[0], 200)
        self.assertEqual(seen, [(seen[0][0], {"key": seen[0][0], "text": "my first try"})])

    def test_what_a_job_wrote_meanwhile_stays(self):
        rid = self.ready()
        folder = W.recordings() / rid
        old = self.record(rid)
        self.at(rid, "recording.json").write_text(json.dumps({**old, "videos": ["one"]}), encoding="utf-8")
        W.make(folder, {"length": "30-60", "sound": "on"}, old)
        self.assertEqual(self.record(rid)["videos"], ["one"])
        server.JOBS.clear()
        W.remove(folder)
        with mock.patch.object(W, "_whole", lambda *a: True), self.assertRaisesRegex(ValueError, "removed"):      # just after that look
            W.make(folder, {"length": "30-60", "sound": "on"}, old)
        self.assertFalse(folder.exists())

    def test_silent_is_said_first(self):
        rid = self.ready("q.mkv", self.quiet)
        said = "This recording has no sound. In the video you only hear the character, if you pick one."
        self.assertEqual(self.list()["recordings"][0]["note"], said)
        code, got = self.make(rid)
        self.assertEqual((code, got["note"], got["job"]["status"]), (200, said, "queued"))

    def test_the_list(self):
        self.assertEqual(self.list(), {"recordings": [], "games": [], "free": 100 * GB})
        a, b = self.ready(), self.start(modified=2)[1]["id"]
        self.put(b, 0, self.clip[:STEP])
        for rid, added in ((a, 5), (b, 9)):
            rec = {**self.record(rid), "added": added, "videos": ["kept", "deleted"]}
            self.at(rid, "recording.json").write_text(json.dumps(rec), encoding="utf-8")
        (self.root / "output").mkdir()
        (self.root / "output/kept.mp4").write_bytes(b"x")
        (self.root / "recordings/boxes.json").write_text("{}", encoding="utf-8")
        (self.root / "recordings/stray").mkdir()
        got = self.list()["recordings"]
        self.assertEqual([r["id"] for r in got], [b, a])
        self.assertEqual((got[0]["have"], "seconds" in got[0], got[0]["job"]), (STEP, False, None))
        self.assertEqual((got[1]["videos"], got[1]["name"]), (["kept"], "clip.mp4"))

    def test_remove(self):
        rid = self.ready()
        out = self.root / "output"
        out.mkdir()
        (out / "gameplay_x.mp4").write_bytes(b"x")
        job = server.JOBS[self.make(rid)[1]["job"]["id"]]
        for status in ("queued", "running"):
            job.status = status
            self.assertEqual(self.ask(f"/api/gameplay/{rid}", method="DELETE")[0], 400)
            self.assertTrue(self.at(rid, "source.mp4").exists())
        job.status = "done"
        self.assertEqual(self.ask(f"/api/gameplay/{rid}", method="DELETE")[0], 200)
        self.assertEqual(len(self.trashed()), 1)
        self.assertEqual(self.list()["recordings"], [])
        self.assertTrue((out / "gameplay_x.mp4").exists())
        for other in (rid, "..", ".trash", "stray", "make"):
            self.assertEqual(self.ask(f"/api/gameplay/{other}", method="DELETE")[0], 404, other)

    def test_a_retry_that_ended_hides_no_open_job(self):
        rid = self.ready()
        first = server.JOBS[self.make(rid)[1]["job"]["id"]]
        first.status = "running"
        retry = server.Job("gameplay", "again", [], result=dict(first.result))
        retry.status = "failed"
        server.JOBS[retry.id] = retry
        self.assertEqual(self.list()["recordings"][0]["job"]["id"], first.id)
        self.assertEqual(self.make(rid)[0], 400)
        self.assertEqual(self.ask(f"/api/gameplay/{rid}", method="DELETE")[0], 400)

    def test_a_file_that_is_gone_can_be_sent_again(self):
        rid = self.ready()
        self.at(rid, "source.mp4").unlink()
        got = self.list()["recordings"][0]
        self.assertEqual((got["have"], "seconds" in got), (0, False))
        self.assertEqual(self.make(rid)[0], 400)
        self.assertTrue(self.send(self.start()[1]["id"], self.clip)[1]["ready"])
        self.assertEqual(self.make(rid)[0], 200)

    def test_what_was_said_goes_when_no_job_listens(self):
        rid = self.ready()
        left = self.at(rid, "listen")
        left.mkdir()
        (left / "0.wav").write_bytes(b"x")
        job = server.JOBS[self.make(rid)[1]["job"]["id"]]
        for status in ("queued", "running"):
            job.status = status
            self.list()
            self.assertTrue((left / "0.wav").exists(), status)
        job.status = "failed"
        self.list()
        self.assertFalse(left.exists())
        self.assertTrue(self.at(rid, "source.mp4").exists())

    def raw(self, path, **headers):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=60)
        self.addCleanup(c.close)
        c.request("GET", path, headers=headers)
        r = c.getresponse()
        return r.status, r.read(), dict(r.getheaders())

    def test_a_still_to_mark_names_on(self):
        rid = self.ready()
        before = sorted(p for p in self.root.rglob("*"))
        pictures = {}
        for at in ("0", "3.5", "5.9", "99999", "-4", ""):
            code, body, head = self.raw(f"/api/gameplay/{rid}/still?at={at}")
            self.assertEqual((code, body[:2], head["Content-Type"], head["Cache-Control"]), (200, b"\xff\xd8", "image/jpeg", "no-store"), at)
            pictures[at] = body
        self.assertEqual(pictures["0"], pictures["-4"])
        self.assertNotEqual(pictures["3.5"], pictures["99999"])         # moving there, grey at the end
        self.assertEqual(sorted(p for p in self.root.rglob("*")), before)       # nothing kept
        for at in ("nan", "inf", "x"):
            self.assertEqual(self.raw(f"/api/gameplay/{rid}/still?at={at}")[0], 400, at)
        half = self.start(modified=2)[1]["id"]
        self.assertEqual(self.raw(f"/api/gameplay/{half}/still?at=0")[0], 400)
        for other in ("nobody_12345678", "..", ".trash", "steam"):
            self.assertEqual(self.raw(f"/api/gameplay/{other}/still?at=0")[0], 404, other)
        self.pin, self.client = "4711", "192.168.1.50"
        for path in (f"/api/gameplay/{rid}/still?at=0", "/api/gameplay/boxes?game=x"):
            self.assertEqual(self.raw(path, Host="192.168.1.20:8765")[0], 401)

    def test_marked_places(self):
        def places(game):
            return self.ask(f"/api/gameplay/boxes?game={quote(game)}", method="GET")[1]
        usual, mine = W.gamenames.USUAL, [{"x": .1, "y": .1, "w": .2, "h": .2}]
        self.assertEqual(places("Some Game"), {"boxes": usual, "usual": usual})
        rid = self.ready()
        code, got = self.ask("/api/gameplay/boxes", {"game": " Some  Game ", "boxes": mine, "id": rid}, "PUT")
        self.assertEqual((code, got), (200, {"boxes": mine, "usual": usual}))
        self.assertEqual(places("some game®"), got)
        self.assertEqual(W.gamenames.boxes("SOME GAME", self.root), (mine, "yours"))        # what the next video uses
        self.assertEqual(self.record(rid)["game"], "Some Game")         # so the next video of it is one of this game
        self.assertIn("--game=Some Game", server.JOBS[self.make(rid)[1]["job"]["id"]].cmd)
        self.assertEqual(self.ask("/api/gameplay/boxes", {"game": "Other", "boxes": [], "id": rid}, "PUT")[1]["boxes"], [])
        self.assertEqual(self.record(rid)["game"], "Some Game")
        long = "x" * 200                                                # cut like the name of the video's game
        self.assertEqual(self.ask("/api/gameplay/boxes", {"game": long, "boxes": mine}, "PUT")[0], 200)
        self.assertEqual(W.gamenames.boxes(long[:80], self.root)[1], "yours")
        note = self.root / "recordings" / rid / "recording.json"           # a damaged one: the places are saved, it's left alone
        whole = note.read_bytes()
        note.write_text("{broken", encoding="utf-8")
        self.assertEqual(self.ask("/api/gameplay/boxes", {"game": "Third", "boxes": mine, "id": rid}, "PUT")[0], 200)
        note.write_bytes(whole)
        kept = (self.root / "recordings/boxes.json").read_bytes()
        for b in ({"game": "a", "boxes": mine * 13}, {"game": "a", "boxes": "x"}, {"game": "a"}, {"game": "", "boxes": mine}, {"game": 5, "boxes": mine},
                  {"boxes": mine}, {"game": "a", "boxes": [{**mine[0], "x": float("nan")}]}, {"game": "a", "boxes": [{**mine[0], "x": "0"}]}, [1]):
            self.assertEqual(self.ask("/api/gameplay/boxes", b, "PUT")[0], 400, b)
        self.assertEqual((self.root / "recordings/boxes.json").read_bytes(), kept)

    def test_chosen_again_counts_as_going_on(self):
        rid = self.start()[1]["id"]
        self.put(rid, 0, self.clip[:STEP])
        for name in ("recording.json", "source.part"):
            os.utime(self.at(rid, name), (5, 5))
        self.start()                                                    # (storage_web looks at the time)
        self.assertGreater(self.at(rid, "recording.json").stat().st_mtime, time.time() - 60)

    def test_removed_while_it_is_sent(self):
        rid = self.start()[1]["id"]
        s = self.open_piece(rid, 0, len(self.clip), self.clip[:STEP])
        time.sleep(0.2)
        self.assertEqual(self.ask(f"/api/gameplay/{rid}", method="DELETE")[0], 200)
        s.sendall(self.clip[STEP:])
        self.assertIn(b" 404 ", s.recv(100))
        self.assertFalse(self.at(rid).parent.exists())


class Steam(Making):
    """Steam's recordings on the page. The Steam here is made up in a temporary folder."""
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.master = FAKE.record(Path(tmp.name) / "master")
        cls.mute = FAKE.record(Path(tmp.name) / "mute", 16, sounds=0)

    def setUp(self):
        super().setUp()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.steam = Path(tmp.name) / "Steam"
        self.home = self.steam / "userdata" / "222" / "gamerecordings"
        self.home.mkdir(parents=True)
        (self.steam / "steamapps").mkdir()
        (self.steam / "steamapps" / "appmanifest_111.acf").write_text('"name" "Some Game"', "utf-8")
        for target, name, value in ((steamrec, "steam_root", lambda: self.steam), (W, "BROKEN", set()), (W, "STEAM", {"items": []})):
            p = mock.patch.object(target, name, value)
            p.start()
            self.addCleanup(p.stop)

    def put_steam(self, name=FAKE.BG, master=None):
        return FAKE.shutil.copytree(master or self.master, self.home / "video" / name)

    def pick(self, sid=FAKE.BG, **b):
        return self.ask("/api/gameplay/make", {"steam": sid, "game": "", "length": "30-60", "sound": "on", **b})

    def raw(self, path):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=60)
        self.addCleanup(c.close)
        c.request("GET", path)
        r = c.getresponse()
        return r.status, r.read()

    def fetched(self, rid, listed=21.0):
        """What the job leaves when the copy is whole."""
        self.at(rid, "source.mkv").write_bytes(b"x" * 9)
        rec = {**self.record(rid), "size": 9, "seconds": 15.0, "listed": listed, "tracks": [{"index": 0, "title": ""}], "achievements": [{"at": 1.0, "name": "SECRET_1"}]}
        self.at(rid, "recording.json").write_text(json.dumps(rec), encoding="utf-8")

    def folders(self):
        return sorted(p.name for p in (self.root / "recordings").glob("[!.]*"))

    def test_the_list(self):
        self.assertEqual(self.raw("/api/gameplay/steam"), (200, b'{"items": [], "found": true, "note": ""}'))
        self.put_steam()
        self.put_steam("bg_999_20261226_100000")
        code, body = self.raw("/api/gameplay/steam")
        got = json.loads(body)
        self.assertEqual([(x["id"], x["game"], x["kind"], x["seconds"]) for x in got["items"]],
                         [("bg_999_20261226_100000", "", "recording", 21.0), (FAKE.BG, "Some Game", "recording", 21.0)])
        self.assertNotIn(b"folder", body)
        self.assertNotIn(b"gamerecordings", body)
        with mock.patch.object(steamrec, "steam_root", lambda: None):
            self.assertEqual(self.raw("/api/gameplay/steam"), (200, b'{"items": [], "found": false, "note": ""}'))

    def test_the_folder_from_settings(self):
        self.put_steam()
        cfg = {"gameplay": {"steam_folder": str(self.home)}}
        with mock.patch.object(steamrec, "steam_root", lambda: None), mock.patch.object(W.S, "load_settings", lambda: cfg):
            self.assertEqual(len(json.loads(self.raw("/api/gameplay/steam")[1])["items"]), 1)
            for folder, note in ((r"\\host\share", W.NETWORK), (5, ""), (None, "")):
                cfg["gameplay"]["steam_folder"] = folder
                code, body = self.raw("/api/gameplay/steam")
                self.assertEqual((code, json.loads(body)), (200, {"items": [], "found": False, "note": note}), folder)

    def test_half_a_copy_counts_as_room(self):
        self.put_steam()
        size = json.loads(self.raw("/api/gameplay/steam")[1])["items"][0]["size"]
        rid = self.pick()[1]["job"]["result"]["recording"]
        server.JOBS.clear()
        half = [self.at(rid, f"source.{n}part") for n in ("", "0.", "cut.")]

        def left():
            for p in half:
                p.write_bytes(b"x")

        def disk(p):
            return SimpleNamespace(free=5 * GB + size - sum(x.exists() for x in half))
        left()
        with mock.patch.object(W.shutil, "disk_usage", disk):
            self.assertEqual(self.make(rid)[0], 200)
            left()
            with mock.patch.object(steamrec, "join", side_effect=RuntimeError("far enough")), mock.patch("builtins.print"), \
                    self.assertRaisesRegex(RuntimeError, "far enough"):
                gameplay.fetch(self.at(rid).parent, self.record(rid))

    def test_pictures(self):
        folder = self.put_steam()
        before, url = FAKE.state(self.steam), f"/api/gameplay/steam/{FAKE.BG}/picture"
        with mock.patch.object(steamrec, "still", wraps=steamrec.still) as still:
            for _ in range(2):
                code, body = self.raw(url)
                self.assertEqual((code, body[:2]), (200, b"\xff\xd8"))
            self.assertEqual(still.call_count, 1)
        self.assertEqual(FAKE.state(self.steam), before)
        for other in ("..", "../../x", "%2e%2e", "bg_1", FAKE.BG + "x"):
            self.assertEqual(self.raw(f"/api/gameplay/steam/{other}/picture")[0], 404, other)
        kept = self.root / "build/gameplay_thumbs" / f"{FAKE.BG}.jpg"
        self.assertTrue(kept.exists())
        FAKE.shutil.rmtree(folder)                                      # Steam deleted the recording: its picture goes too
        self.raw("/api/gameplay/steam")
        self.assertFalse(kept.exists())

    def test_a_broken_picture_is_tried_once(self):
        self.put_steam()
        for error in (RuntimeError("no"), OSError("no"), SyntaxError("broken xml")):
            W.BROKEN.clear()
            with mock.patch.object(steamrec, "still", side_effect=error) as still:
                for _ in range(2):
                    self.assertEqual(self.raw(f"/api/gameplay/steam/{FAKE.BG}/picture")[0], 404)
                self.assertEqual(still.call_count, 1)

    def test_picked(self):
        self.put_steam()
        before = FAKE.state(self.steam)
        code, got = self.pick()
        self.assertEqual((code, got["note"]), (200, ""))
        job = server.JOBS[got["job"]["id"]]
        rid = job.result["recording"]
        self.assertRegex(rid, r"^steam_recording_[0-9a-f]{8}$")
        self.assertRegex(job.result["video"], r"^gameplay_some_game_\d{6}_\d{6}$")
        self.assertEqual(job.cmd[3:5] + job.cmd[7:], ["make", rid, "--game=Some Game", "--length=30-60", "--sound=on", "--tracks=0",
                                                         "--character=catgirl", "--mode=player", "--side=right", "--size=normal"])
        rec = self.record(rid)
        self.assertEqual((rec["steam"], rec["game"], rec["file"], rec["silent"], rec["videos"]), (FAKE.BG, "Some Game", "source.mkv", False, []))
        self.assertNotIn("seconds", rec)
        row = self.list()["recordings"][0]
        self.assertEqual((row["id"], row["have"], row["job"]["status"]), (rid, 0, "queued"))
        self.assertEqual(FAKE.state(self.steam), before)
        self.assertEqual(self.ask(f"/api/gameplay/upload/{rid}?at=0", b"x", "PUT")[0], 409)       # never written to from outside

    def test_the_hint_for_a_steam_recording(self):
        self.put_steam()
        seen = []
        with mock.patch.object(server, "submit", lambda job: seen.append((job, self.record(job.result["recording"])["hint"])) or job):
            self.assertEqual(self.pick(hint="my first try", character="amber")[0], 200)
        job, hint = seen[0]                                             # what is there when the job starts
        self.assertEqual(hint, {"key": job.result["video"], "text": "my first try"})
        self.assertNotIn("first", str(job.cmd))

    def test_the_typed_game_wins(self):
        self.put_steam()
        self.assertIn("--game=Mine", server.JOBS[self.pick(game=" Mine ")[1]["job"]["id"]].cmd)

    def test_picked_twice(self):
        self.put_steam()
        said = []
        tabs = [threading.Thread(target=lambda: said.append(self.pick())) for _ in range(3)]
        [t.start() for t in tabs]
        [t.join() for t in tabs]
        self.assertEqual(sorted(code for code, _ in said), [200, 400, 400])
        self.assertIn("being made already", next(got["error"] for code, got in said if code == 400))
        self.assertEqual(len(self.folders()), 1)
        job, = server.JOBS.values()
        rid = job.result["recording"]
        job.status = "failed"                                           # stopped while it was copied
        self.at(rid).write_bytes(b"half")
        row = self.list()["recordings"][0]
        self.assertNotIn("seconds", row)
        self.assertEqual(self.make(rid)[1]["job"]["result"]["recording"], rid)      # from its row
        job = list(server.JOBS.values())[-1]
        job.status = "done"
        self.fetched(rid)
        self.assertNotIn("SECRET_1", json.dumps(self.list()))
        self.assertEqual(self.pick()[1]["job"]["result"]["recording"], rid)
        self.assertEqual((len(self.folders()), self.record(rid)["seconds"]), (1, 15.0))

    def test_picked_again_after_it_went_on_recording(self):
        self.put_steam()
        rid = self.pick()[1]["job"]["result"]["recording"]
        server.JOBS.clear()
        self.fetched(rid, listed=600.0)                                 # Steam deleted the beginning since: the copy has more
        self.assertEqual(self.pick()[1]["job"]["result"]["recording"], rid)
        server.JOBS.clear()
        self.fetched(rid)
        FAKE.shutil.rmtree(self.home / "video" / FAKE.BG)
        FAKE.record(self.home / "video" / FAKE.BG, 84)
        other = self.pick()[1]["job"]["result"]["recording"]
        self.assertNotEqual(other, rid)
        self.assertEqual(len(self.folders()), 2)
        self.assertTrue(self.at(rid, "source.mkv").exists())

    def test_picked_again_after_it_was_removed(self):
        self.put_steam()
        rid = self.pick()[1]["job"]["result"]["recording"]
        self.assertEqual(self.ask(f"/api/gameplay/{rid}", method="DELETE")[0], 400)
        server.JOBS.clear()
        self.fetched(rid)
        self.assertEqual(self.ask(f"/api/gameplay/{rid}", method="DELETE")[0], 200)
        self.assertEqual(self.pick()[1]["job"]["result"]["recording"], rid)
        self.assertNotIn("seconds", self.record(rid))

    def test_steam_deleted_it(self):
        folder = self.put_steam()
        self.assertEqual(len(json.loads(self.raw("/api/gameplay/steam")[1])["items"]), 1)
        rid = self.pick()[1]["job"]["result"]["recording"]
        server.JOBS.clear()
        FAKE.shutil.rmtree(folder)
        for code, got in (self.pick(), self.make(rid)):
            self.assertEqual(code, 404)
            self.assertEqual(got["error"], gameplay.GONE)
        for other in ("..", "", None, 5, [FAKE.BG], {"a": 1}):
            self.assertEqual(self.pick(other)[0], 404, other)
        self.assertEqual(server.JOBS, {})
        self.fetched(rid)                                               # the copy that is here still works
        self.assertEqual(self.make(rid)[0], 200)

    def test_refused_leaves_nothing(self):
        self.put_steam()
        size = json.loads(self.raw("/api/gameplay/steam")[1])["items"][0]["size"]
        with free(5 * GB + size - 1):
            code, got = self.pick()
        self.assertEqual(code, 400)
        self.assertIn("Not enough room", got["error"])
        for b in ({"length": "5"}, {"sound": None}, {"tracks": [1]}, {"game": 5}, {"character": "nobody"}, {"hint": 5}):
            self.assertEqual(self.pick(**b)[0], 400, b)
        self.assertEqual((self.folders(), server.JOBS), ([], {}))
        with free(5 * GB + size):
            self.assertEqual(self.pick()[0], 200)

    def test_silent_is_said_first(self):
        self.put_steam(master=self.mute)
        code, got = self.pick()
        self.assertEqual((code, got["note"]), (200, W.NO_SOUND))
        self.assertEqual(self.list()["recordings"][0]["note"], W.NO_SOUND)


class Job(unittest.TestCase):
    """The job itself: gameplay.make on a made-up recording."""
    def test_from_recording_to_video(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        folder = root / "recordings" / "run_1"
        folder.mkdir(parents=True)
        src = gamemedia.clip(folder / "source.mp4", tracks=2)
        info = gameplay.probe(src)

        def record():
            return json.loads((folder / "recording.json").read_text(encoding="utf-8"))

        def make(key, game="Some Game", tracks=(0,), length="15-30"):
            with mock.patch("builtins.print"), mock.patch("llm.chat_json", side_effect=OSError("no AI in tests")):
                return gameplay.make("run_1", key, game, length, "on", tracks, root=root)
        rec = {"id": "run_1", "name": "run.mp4", "file": "source.mp4", "game": "", "silent": False, "videos": [], **info}
        (folder / "recording.json").write_text(json.dumps(rec), encoding="utf-8")
        out = make("one")
        self.assertEqual(out, root / "output/one.mp4")
        self.assertTrue(15 <= gameplay.probe(out)["seconds"] <= 30.1)
        self.assertEqual((record()["videos"], record()["game"]), (["one"], "Some Game"))
        found = json.loads((folder / "found.json").read_text(encoding="utf-8"))
        self.assertEqual(found["game"], "Some Game")
        self.assertAlmostEqual(found["moments"][0]["at"], 31, delta=3)
        with mock.patch.object(gameplay, "cut") as cut:
            with mock.patch.object(gameplay, "measure", side_effect=AssertionError("measured again")):
                make("two")
                make("three", game="Other")
                self.assertEqual(json.loads((folder / "found.json").read_text(encoding="utf-8"))["game"], "Other")
            with mock.patch.object(gameplay, "measure", wraps=gameplay.measure) as measured:
                make("four", tracks=(1,))                               # another sound = other loud moments
                self.assertEqual(measured.call_count, 1)
            (folder / "recording.json").write_text(json.dumps({**record(), "silent": True}), encoding="utf-8")
            make("five")
            self.assertEqual(cut.call_args.kwargs["sound"], "off")
            self.assertEqual(record()["videos"], ["one", "two", "three", "four", "five"])
            cut.side_effect = RuntimeError("no room")
            with self.assertRaises(RuntimeError):
                make("six")
            self.assertNotIn("six", record()["videos"])

    def test_the_command(self):
        with mock.patch.object(gameplay, "make", return_value=Path("x/k.mp4")) as make, mock.patch("builtins.print") as said:
            gameplay.main(["make", "run_1", "--key", "k", "--game=--Odd Game", "--length=60-90", "--sound=off", "--tracks=0,2"])
            gameplay.main(["make", "run_1", "--key", "k", "--tracks="])
        alone = {"character": "none", "mode": "player", "side": "right", "size": "normal"}         # a job saved before there was a character
        self.assertEqual(make.call_args_list, [mock.call("run_1", "k", "--Odd Game", "60-90", "off", [0, 2], **alone),
                                               mock.call("run_1", "k", "", "30-60", "on", [], **alone)])
        said.assert_called_with("VIDEO=k")


if __name__ == "__main__":
    unittest.main()
