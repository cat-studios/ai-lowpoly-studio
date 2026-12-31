"""Copy for Claude on the Logs page (web/trace_web.py for_claude): only what is known to be safe, never what only looks harmless.
python -m unittest discover tests"""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "pipeline"), str(ROOT / "web")]
import trace_web as W  # noqa: E402
from test_pages_js import NODE, js  # noqa: E402

# what must never be in the text, wherever and however it stands
SECRET = ["milo", "Jane", "Doe", "nas01", "bigbox", "192.168", "fe80", "example", "tok_", "abc123", "EAA", "sk-or", "holiday", "Toaster"]
LINES = [
    r"ERROR: couldn't write C:\Users\milo77\my studio\f_0120.png: no space left on the disk", r"ERROR: could not open C:\Users\Jane Doe", "ERROR: no such file file:///C:/Users/Jane%20Doe/holiday.mp4",
    "ERROR: can't open C%3A%5CUsers%5Cmilo77%5Choliday.mp4", "ERROR: can't reach //nas01/holiday/clip.mp4", r"ERROR: can't reach \\nas01\holiday", "ERROR: can't reach bigbox:11435", "ERROR: can't reach nas01",
    "ERROR: 401 for https://files.example/x?token=abc123&u=milo77", "ERROR: Authorization: Bearer abc123", "ERROR: x-api-key: abc123", 'ERROR: {"client_secret": "abc123", "id": "tok_9"}', "ERROR: client_secret = abc123",
    "ERROR: posted as @milo_makes", "ERROR: hello Jane", "ERROR: jane.doe@mail.example said no", "ERROR: 192.168.1.20 refused", "ERROR: fe80::1ff:fe23:4567:890a refused", "ERROR: sk-or-v1-0123456789abcdef0123 refused",
    "ERROR: login failed for milo77", "ERROR: “My Toaster holiday” is missing", "ERROR: can't find 'Toaster", "OSError: [Errno 2] No such file or directory: 'C:\\Users\\Jane Doe\\holiday'", "ValueError: Toaster holiday", "my secret line milo77",
    "Started: Skit: Toaster holiday", "AI: writer Toaster holiday", "voice: Toaster holiday says Jane", r'File "C:\Users\Jane Doe\holiday\toaster.py", line 3, in milo77',
]


class Copy(unittest.TestCase):
    def text(self, *events, kind="render", status=""):
        return W.for_claude([{"i": k, "t": 100 + 10 * k, "kind": e[0], "title": e[1], **({"data": e[2]} if e[2:] else {})} for k, e in enumerate(events)], kind, status)

    def test_nothing_private_gets_through(self):
        for kind in ("error", "log", "step", "warn", "job", "ai", "image", "voice", "plan"):
            for line in LINES:
                got = self.text((kind, line), ("job", "FAILED: Skit: Toaster holiday", {"status": "failed"}))
                for word in SECRET:
                    self.assertNotIn(word.lower(), got.lower(), (kind, line))
        self.assertNotIn("holiday", self.text(("log", "x"), kind="holiday toaster"))

    def test_what_helps_is_there(self):
        got = self.text(("job", "Started: Render my cat"), ("step", "Best parts"), ("step", "Drawing Jane Doe"), ("ai", "AI: x"), ("log", "[render] x"), ("log", "[render] y"),
                        ("log", "Traceback (most recent call last):"), ("log", r'  File "C:\Users\milo77\studio\pipeline\run_episode.py", line 412, in main'), ("log", r'  File "C:\Python315\Lib\json\decoder.py", line 5, in decode'),
                        ("error", "OSError: [Errno 28] No space left on device"), ("job", "FAILED: Render my cat (100 s)", {"status": "failed"}))
        self.assertEqual(got, """Low Poly Studio, job: render
How it ended: failed, after 100 s

Steps:
+10 s  Best parts
+20 s  Drawing ...

What happened: 1 AI calls, 5 log lines, 1 errors

What went wrong:
pipeline/run_episode.py, line 412
OSError: Errno 28, No space left on device""")

    def test_the_studios_own_sentences_stay_whole(self):
        for f, line, want in (("error", "ERROR: Instagram said no (400): Jane Doe", "Error: Instagram said no (400): ..."), ("error", "ValueError: that time has already passed", "ValueError: that time has already passed")):
            self.assertIn(want, self.text((f, line)))

    def test_a_strangers_sentence_never(self):
        for line, want in (("ERROR: My first video is not good enough for you", "Error: ..."), ("ERROR: PIN is 4821", "Error: ..."), ("ERROR: call 0612 345 678", "Error: ..."),
                           ("RuntimeError: HTTP Error 503: my cat video", "RuntimeError: HTTP Error 503"), ("RuntimeError: CUDA out of memory in my cat video", "RuntimeError: out of memory")):
            self.assertEqual(self.text(("error", line)).splitlines()[-1], want)

    def test_only_the_studios_own_files(self):
        self.assertNotIn("nope.py", self.text(("log", r'File "C:\x\pipeline\nope.py", line 3, in a')))
        self.assertIn("web/server.py, line 3", self.text(("log", 'File "/home/jane/x/web/server.py", line 3, in a')))

    def test_an_empty_or_odd_file(self):
        self.assertIn("How it ended: not known", W.for_claude([], "render"))
        self.assertIn("the app itself", self.text(("ai", "x"), kind=""))

    @unittest.skipUnless(NODE, "needs Node")
    def test_it_is_seen_before_it_is_copied(self):
        got = js("""const did = []; api = async () => ({ text: "A <b>" }); copyText = async (t) => did.push(t); let o; openModal = async (x) => { o = x; };
          await logsCopy("job/a")({ currentTarget: el() }); const before = did.length; await o.buttons[1].onClick(Object.assign(el(), { querySelector: () => ({ select() {} }) })); return [before, o.body.includes("A &lt;b&gt;"), did];""", "logs.js")
        self.assertEqual(got, [0, True, ["A <b>"]])

    EV = [{"i": 0, "t": 100, "kind": "job", "title": "Started: x"}, {"i": 1, "t": 101, "kind": "ai", "title": "AI: writer"}, {"i": 2, "t": 105, "kind": "error", "title": "ERROR: no space"}]

    def test_the_list_says_why(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(W.T, "DIR", Path(d)):
            jobs = Path(d) / "jobs"
            jobs.mkdir()
            for name, status in (("aaaaaa", "failed"), ("bbbbbb", "stopped"), ("cccccc", "done")):
                end = {"t": 9, "kind": "job", "title": "x", "data": {"status": status}}
                (jobs / f"{name}.jsonl").write_text("".join(json.dumps(e) + "\n" for e in (*self.EV[:3], end)), encoding="utf-8")
            live = SimpleNamespace(id="dddddd", title="t", kind="gif", status="failed", stopped=True, created=1, started=1, ended=2, progress=None, stage="", log=["x"])
            got = {j["id"]: (j["status"], j["why"]) for j in W.job_list({"dddddd": live})}
        self.assertEqual(got, {"aaaaaa": ("failed", "ERROR: no space"), "bbbbbb": ("stopped", ""), "cccccc": ("done", ""), "dddddd": ("stopped", "")})

    @unittest.skipUnless(NODE, "needs Node")
    def test_the_box_shows_the_newest_failure(self):
        got = js("""const now = Date.now() / 1000, j = (id, status, title = id, ended = now) => ({ id, status, title, ended }), of = (...l) => logsBad(l)?.id ?? null;
          return [of(j("a", "done"), j("b", "failed"), j("c", "failed")), of(j("a", "done", "b"), j("b", "failed")), of(j("b", "failed", "b", now - 9e5)), of(j("s", "stopped"), j("a", "done"))];""", "logs.js")
        self.assertEqual(got, ["b", None, None, None])


if __name__ == "__main__":
    unittest.main()
