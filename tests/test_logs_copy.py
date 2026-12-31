"""Copy for Claude on the Logs page (web/trace_web.py): the list's lines without the user's folders, names, addresses and keys.
python -m unittest discover tests"""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "pipeline"), str(ROOT / "web")]
import settings as S  # noqa: E402
import trace_web as W  # noqa: E402
from test_pages_js import NODE, js  # noqa: E402

ENV = {"USERNAME": "milo77", "USER": "", "COMPUTERNAME": "MILO-PC", "HOSTNAME": ""}


class Clean(unittest.TestCase):
    def clean(self, text, **cfg):
        with mock.patch.dict(W.os.environ, ENV), mock.patch.object(Path, "home", lambda: Path("C:/Users/milo77")), \
                mock.patch.object(S, "load_settings", lambda: S.deep_merge(copy.deepcopy(S.DEFAULTS), cfg)):
            return W.clean(text)

    def test_folders(self):
        for path, left in ((r"C:\Users\milo77\my studio\pipeline\run_episode.py", "run_episode.py"), ("C:/Users/milo77/x/f_0001.png", "f_0001.png"), (r"D:\\Games\\Milo files\\clip.mp4", "clip.mp4"),
                           (r"\\nas01\share\music\a.wav", "a.wav"), ("/c/Users/milo77/a.py", "a.py"), ("/home/milo77/b.txt", "b.txt")):
            self.assertEqual(self.clean(f'File "{path}", line 4: it failed'), f'File "{left}", line 4: it failed', path)

    def test_names_addresses_and_keys(self):
        cfg = {"zipline": {"url": "https://files.milo.example/up", "token": "tok_12345"}, "ollama": {"design_url": "http://bigbox:11435"}, "youtube": {"connected_as": "Milo Makes"}, "instagram": {"token": "EAAabc"}}
        text = "milo77 on MILO-PC asked http://bigbox:11435/api/tags and bigbox, files.milo.example, 192.168.1.20:8765, fe80::1ff:fe23:4567:890a, https://x.example/a?b=c with tok_12345 and EAAabc for Milo Makes, me@mail.example, @milo_makes"
        got = self.clean(text, **cfg)
        for word in ("milo", "bigbox", "192.168", "fe80", "x.example", "tok_", "EAA", "mail.example"):
            self.assertNotIn(word, got.lower() if word.islower() else got)

    def test_what_helps_stays(self):
        for line in ("[render] shot 3/12 at 12:30:45, 1.5 s, scale 0.5", "ERROR: HTTP 400 (Bad Request) in run_episode.py line 4", "Ollama at http://127.0.0.1:11434 isn't running", "ratio 9/16, 24/30 fps, and/or"):
            self.assertEqual(self.clean(line), line)


class Copy(unittest.TestCase):
    EV = [{"i": 0, "t": 100, "kind": "job", "title": "Started: Gameplay: my secret run"}, {"i": 1, "t": 101, "kind": "ai", "title": "AI: writer", "data": {"messages": [{"content": "a long prompt"}]}},
          {"i": 2, "t": 105, "kind": "error", "title": "ERROR: no space"}, {"i": 3, "t": 106, "kind": "job", "title": "FAILED: Gameplay: my secret run (6 s)"}]

    def test_no_prompts_and_no_gameplay_title(self):
        with mock.patch.object(W, "_own_words", return_value=[]):
            got = W.for_claude(self.EV, "gameplay", "failed")
            self.assertIn("my cat", W.for_claude([{"i": 0, "t": 1, "kind": "job", "title": "Started: Render my cat"}], "render"))
        self.assertIn("+5 s  error: ERROR: no space", got)
        for word in ("secret", "a long prompt"):
            self.assertNotIn(word, got)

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
