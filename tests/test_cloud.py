"""Local / cloud AI (Settings -> AI tools): llm._chat sends each job to OpenRouter or the local Ollama, with the local
one taking over when the cloud fails, and nothing when both are off.  python -m unittest discover tests"""
import base64
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
sys.path.insert(0, str(ROOT / "web"))
import cloud_web  # noqa: E402
import llm  # noqa: E402
import studiotrace as T  # noqa: E402

PAYLOAD = {"model": "local-model", "stream": False, "think": False, "options": {"temperature": 0.4},
           "messages": [{"role": "system", "content": "sys"}, {"role": "user", "content": "hi"}]}


class Routing(unittest.TestCase):
    def setUp(self):
        self._saved = (llm.ai_cfg, llm.openrouter_chat, llm._chat_once, llm._remote_for, llm._DOWN_FILE)
        self.tmp = tempfile.TemporaryDirectory()
        llm._DOWN_FILE = Path(self.tmp.name) / "down.json"        # never the real build/remote_down.json
        llm._REMOTE_DOWN.clear()
        llm._remote_for = lambda url, has_images: None
        self.calls = []
        llm._chat_once = lambda url, payload, timeout=300: self.calls.append(("local", payload["model"])) or {"message": {"content": "local"}}
        self.cloud_fails = None

        def cloud(key, model, payload):
            self.calls.append(("cloud", model))
            if self.cloud_fails:
                raise self.cloud_fails
            return {"message": {"content": "cloud"}}
        llm.openrouter_chat = cloud

    def tearDown(self):
        llm.ai_cfg, llm.openrouter_chat, llm._chat_once, llm._remote_for, llm._DOWN_FILE = self._saved
        llm._REMOTE_DOWN.clear()
        self.tmp.cleanup()

    def use(self, local=True, cloud=True, **o):
        cfg = {"key": "sk-test", "text": True, "model": "google/gemini-x", "vision": True,
               "vision_model": "google/gemini-v", "design": True, "design_model": "", **o}
        llm.ai_cfg = lambda: ({"local": local, "cloud": cloud}, cfg)

    def test_cloud_does_its_jobs(self):
        self.use()
        self.assertEqual(llm._chat("http://local", PAYLOAD)["message"]["content"], "cloud")
        llm._chat("http://local", PAYLOAD, has_images=True)
        with llm.job("design"):                  # no design model of its own = the writing model
            llm._chat("http://local", PAYLOAD)
        self.assertEqual(self.calls, [("cloud", "google/gemini-x"), ("cloud", "google/gemini-v"), ("cloud", "google/gemini-x")])

    def test_a_job_left_unticked_stays_local(self):
        self.use(vision=False)
        llm._chat("http://local", PAYLOAD, has_images=True)
        self.assertEqual(self.calls, [("local", "local-model")])

    def test_cloud_off_or_no_key_means_local(self):
        self.use(cloud=False)
        llm._chat("http://local", PAYLOAD)
        self.use(key="")
        llm._chat("http://local", PAYLOAD)
        self.assertEqual(self.calls, [("local", "local-model")] * 2)

    def test_a_failing_cloud_falls_back_and_is_left_alone_for_a_while(self):
        self.use()
        self.cloud_fails = urllib.error.HTTPError("u", 402, "Payment Required", {}, None)
        self.assertEqual(llm._chat("http://local", PAYLOAD)["message"]["content"], "local")
        llm._chat("http://local", PAYLOAD)                     # skipped now: straight to local
        self.assertEqual(self.calls, [("cloud", "google/gemini-x"), ("local", "local-model"), ("local", "local-model")])
        self.assertEqual(llm._or_why(self.cloud_fails), "out of credit (top up on openrouter.ai)")

    def test_local_off(self):
        self.use(local=False, text=False)
        with self.assertRaises(llm.LocalOff):                  # cloud doesn't write, local is off: no AI
            llm._chat("http://local", PAYLOAD)
        self.use(local=False)
        self.cloud_fails = TimeoutError("timed out")
        with self.assertRaises(OSError):                       # LocalOff is an OSError: callers treat it as "offline"
            llm._chat("http://local", PAYLOAD)
        self.assertNotIn(("local", "local-model"), self.calls)


class OnlyHere(unittest.TestCase):
    """llm.only_here(): gameplay stills and what was made from them never leave this PC, and are never kept."""
    HOME, BIG, FAR = "http://127.0.0.1:11434", "http://big.example:11434", "http://far.example:11434"
    PIC = base64.b64encode(b"\xff\xd8" + bytes(range(256)) * 4).decode()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        tmp = Path(self.tmp.name)
        self.cfg = {"ai": {"local": True, "cloud": True},
                    "openrouter": {"key": "sk-test", "text": True, "model": "g/t", "vision": True, "vision_model": "g/v",
                                   "design": True},
                    "ollama": {"url": self.HOME, "model": "m", "big_server": True, "design_url": self.BIG, "design_scope": "text"}}
        self.sent, self.cloud, self.fails, self.show = [], [], None, {}

        def req(url, path, payload=None, timeout=300):
            if path == "/api/show":
                return self.show
            self.sent.append(url)
            if self.fails:
                raise self.fails
            return {"models": [{"name": "m"}]} if path != "/api/chat" else {"message": {"content": '{"a": 1}'}}

        def cloud(key, model, payload):
            self.cloud.append(model)
            return {"message": {"content": '{"a": 1}'}}
        self.real_req = llm._req
        for p in (mock.patch("settings.load_settings", lambda: self.cfg), mock.patch.object(llm, "_req", req),
                  mock.patch.object(llm, "openrouter_chat", cloud), mock.patch.object(llm, "_DOWN_FILE", tmp / "down.json"),
                  mock.patch.object(llm, "SPEND_FILE", tmp / "spend.json"), mock.patch.dict(llm._REMOTE_DOWN, clear=True),
                  mock.patch.dict(llm._BIG_MODEL, clear=True), mock.patch.object(T, "DIR", tmp), mock.patch.object(T, "IMG", tmp / "img"),
                  mock.patch.dict(os.environ, {"STUDIO_TRACE_TESTS": "1", "STUDIO_JOB_ID": "abc"})):
            p.start()
            self.addCleanup(p.stop)

    def ask(self, url=None, model="m", images=None):
        return llm.chat_json(url or self.HOME, model, "sys", "what happens?", images=images)

    def ask_all(self, url=None, model="m"):
        """With and without pictures, and as each kind of job."""
        self.ask(url, model, [self.PIC])
        for kind in llm.JOBS:
            with llm.job(kind):
                self.ask(url, model)

    def refused(self, url=None, model="m"):
        for images in (None, [self.PIC]):
            with llm.only_here(), self.assertRaises(llm.LocalOff):
                self.ask(url, model, images)
        self.assertEqual((self.sent, self.cloud), ([], []))

    def test_never_leaves_this_pc(self):
        with llm.only_here():
            self.ask_all()
        self.assertEqual((self.sent, self.cloud), ([self.HOME] * 4, []))
        self.assertFalse(llm._DOWN_FILE.exists())                # the big server wasn't even looked at
        self.ask()
        self.assertEqual(self.cloud, ["g/t"])                    # outside: as before
        self.cfg["ai"]["cloud"] = False
        self.ask()
        self.assertEqual(self.sent[-1], self.BIG)

    def test_a_failure_here_is_not_tried_elsewhere(self):
        for self.fails in (OSError("down"), TimeoutError("timed out"), ValueError("nonsense"),
                           urllib.error.HTTPError("u", 400, "Bad Request", {}, None)):
            for images in (None, [self.PIC]):
                with self.assertRaises(type(self.fails)), llm.only_here():
                    self.ask(images=images)
        self.assertEqual((set(self.sent), self.cloud), ({self.HOME}, []))
        self.fails = None
        self.ask()                                               # the block ended with an error: as before again
        self.assertEqual(self.cloud, ["g/t"])

    def test_an_address_elsewhere_is_refused(self):
        with mock.patch.object(llm.socket, "gethostbyname_ex", return_value=("me", [], ["10.0.0.5"])):
            for url in (self.FAR, "far.example:11434", "http://localhost.example.com:11434", "http://127.0.0.1.example.com",
                        "http://127.0.0.1@far.example:11434", "HTTP://FAR.EXAMPLE", "http://10.0.0.6:11434", "http://localhost.:11434"):
                with self.subTest(url):
                    self.cfg["ollama"]["url"] = url
                    self.refused(url)
            for url in ("http://LOCALHOST:11434", "http://[::1]:11434/", "http://127.0.0.1", "http://10.0.0.5:11434"):
                with self.subTest(url), llm.only_here():
                    self.cfg["ollama"]["url"] = url
                    self.ask_all(url)
                    self.assertEqual(self.sent[-4:], [url] * 4)
        self.assertEqual(self.cloud, [])

    def test_local_ai_off_is_refused(self):
        self.cfg["ai"]["local"] = False
        self.refused()

    def test_a_model_ollama_runs_online_is_refused(self):
        for model in ("gpt-oss:120b-cloud", "Big:Cloud"):
            self.refused(model=model)
        self.show = {"remote_host": "https://ollama.com:443", "remote_model": "big"}      # a copy under a name of its own
        self.refused(model="mine:latest")
        self.cfg["ai"]["cloud"] = self.cfg["ollama"]["big_server"] = False
        self.ask()                                               # outside: as before, not even looked up
        self.assertEqual(self.sent, [self.HOME])

    def test_looking_up_models_stays_here_too(self):
        with llm.only_here():
            self.assertTrue(llm.writer_up())
        self.assertEqual((self.sent, self.cloud), ([self.HOME], []))
        with mock.patch.object(llm, "_req", self.real_req), mock.patch("urllib.request.OpenerDirector.open") as go, llm.only_here():
            with self.assertRaises(llm.LocalOff):
                llm.list_models(self.FAR)
            self.assertIsNone(llm.big_server_model(self.BIG))
            with self.assertRaises(llm.LocalOff):
                llm._or_post("sk-test", {})
        go.assert_not_called()

    def test_helper_threads_stay_here(self):
        with llm.only_here():
            with llm.only_here():
                pass
            with ThreadPoolExecutor(1) as ex:
                ex.submit(self.ask_all).result()
        self.assertEqual((self.sent, self.cloud), ([self.HOME] * 4, []))

    def test_a_thread_that_outlives_the_block_keeps_no_picture(self):
        asked, go_on = threading.Event(), threading.Event()

        def slow(url, payload, timeout=300):
            asked.set()
            go_on.wait(10)
            return {"message": {"content": "{}"}}
        with mock.patch.object(llm, "_chat_once", slow):
            with llm.only_here():
                t = threading.Thread(target=self.ask, kwargs={"images": [self.PIC]})
                t.start()
                self.assertTrue(asked.wait(10))
            go_on.set()
            t.join()
        self.assertFalse(T.IMG.exists())

    def test_a_call_that_outlives_the_block_stays_here(self):
        seen, go_on, kept = threading.Event(), threading.Event(), []

        def slow(url, payload, timeout=300):
            seen.set()
            go_on.wait(10)
            kept.append(llm._stays_here())                       # what a second try (no "think") would go by
            return {"message": {"content": "{}"}}
        with mock.patch.object(llm, "_chat_once", slow):
            with llm.only_here():
                t = threading.Thread(target=self.ask)
                t.start()
                self.assertTrue(seen.wait(10))
            go_on.set()
            t.join()
        self.assertEqual((kept, llm._stays_here()), ([True], False))

    def test_two_blocks_at_once(self):
        with ThreadPoolExecutor(1) as ex:
            a, b = llm.only_here(), llm.only_here()
            ex.submit(a.__enter__).result()
            b.__enter__()
            b.__exit__(None, None, None)
            self.assertTrue(llm._stays_here())                   # the other thread's is still open
            ex.submit(a.__exit__, None, None, None).result()
        self.assertFalse(llm._stays_here())

    def test_no_proxy_in_between(self):
        got = []

        class Web(BaseHTTPRequestHandler):
            def do_POST(self):
                got.append((self.server.name, self.path))
                self.rfile.read(int(self.headers["Content-Length"]))
                self.send_response(200)
                self.end_headers()
                self.wfile.write(b"{}")

            def log_message(self, *a):
                pass
        web = {}
        for name in ("ollama", "proxy"):
            web[name] = srv = HTTPServer(("127.0.0.1", 0), Web)
            srv.name = name
            self.addCleanup(srv.server_close)
            self.addCleanup(srv.shutdown)
            threading.Thread(target=srv.serve_forever, daemon=True).start()
        with mock.patch.dict(os.environ, {"http_proxy": f"http://127.0.0.1:{web['proxy'].server_port}", "no_proxy": ""}), \
                llm.only_here():
            self.real_req(f"http://127.0.0.1:{web['ollama'].server_port}", "/api/chat", {"a": 1})
        self.assertEqual(got, [("ollama", "/api/chat")])

    def test_stills_are_not_logged(self):
        with mock.patch.object(T, "save_image", wraps=T.save_image) as save:
            with llm.only_here():
                self.ask(images=[self.PIC] * 3)
                self.fails = OSError(f"bad request: {self.PIC}")
                with self.assertRaises(OSError):
                    self.ask(images=[self.PIC])
            save.assert_not_called()
            self.assertFalse(T.IMG.exists())
            text = T.path_for().read_text(encoding="utf-8")
            self.assertNotIn(self.PIC[:60], text)
            self.assertIn("what happens?", text)
            self.assertIn("3 pictures seen, not kept", text)
            self.assertIn("1 pictures seen, not kept", text)
            self.fails = None
            self.ask(images=[self.PIC])
            save.assert_called_once()                            # outside: kept as before
        self.assertEqual(len(list(T.IMG.glob("*.jpg"))), 1)


class DailyLimit(Routing):
    """Routing's set-up, with today's spending in a temporary file."""
    def setUp(self):
        super().setUp()
        self._spend = llm.SPEND_FILE
        llm.SPEND_FILE = Path(self.tmp.name) / "spend.json"
        llm._CAPPED_SAID.clear()

    def tearDown(self):
        llm.SPEND_FILE = self._spend
        super().tearDown()

    def test_spending_adds_up_per_day(self):
        llm.add_spend(0.25)
        d = llm.add_spend(0.5, estimated=True)
        self.assertEqual((d["spent"], d["calls"], d["estimated"]), (0.75, 2, 1))
        llm.SPEND_FILE.write_text('{"day": "2000-01-01", "spent": 9, "calls": 3}', encoding="utf-8")
        self.assertEqual(llm.spend_today()["spent"], 0.0)          # yesterday's doesn't count

    def test_limit_reached_means_local(self):
        self.use(daily_limit=1.0)
        llm.add_spend(0.99)
        llm._chat("http://local", PAYLOAD)
        llm.add_spend(0.02)
        llm._chat("http://local", PAYLOAD)
        self.assertEqual(self.calls, [("cloud", "google/gemini-x"), ("local", "local-model")])
        self.use(daily_limit=0)                                     # 0 = no limit
        llm._chat("http://local", PAYLOAD)
        self.assertEqual(self.calls[-1], ("cloud", "google/gemini-x"))

    def test_limit_reached_and_local_off(self):
        self.use(local=False, daily_limit=0.5)
        llm.add_spend(0.6)
        with self.assertRaisesRegex(llm.LocalOff, "limit"):
            llm._chat("http://local", PAYLOAD)

    def test_cost_from_answer_or_price(self):
        self.assertEqual(llm.call_cost({"usage": {"cost": 0.0123}}, "m"), (0.0123, False))
        llm._PRICES.clear()
        llm._PRICES["m"] = (0.000002, 0.00001)
        cost, est = llm.call_cost({"usage": {"prompt_tokens": 1000, "completion_tokens": 500}}, "m")
        self.assertEqual((round(cost, 6), est), (0.007, True))
        llm._PRICES.clear()


class Payload(unittest.TestCase):
    def test_pictures_and_json(self):
        p = dict(PAYLOAD, format="json", messages=[{"role": "user", "content": "look", "images": ["iVBORpng", "/9j/jpg"]}])
        out = llm.openrouter_payload(p, "m")
        self.assertEqual((out["model"], out["temperature"], out["response_format"]), ("m", 0.4, {"type": "json_object"}))
        parts = out["messages"][0]["content"]
        self.assertEqual(parts[0], {"type": "text", "text": "look"})
        self.assertTrue(parts[1]["image_url"]["url"].startswith("data:image/png;base64,iVBOR"))
        self.assertTrue(parts[2]["image_url"]["url"].startswith("data:image/jpeg;base64,/9j/"))
        self.assertEqual(llm.openrouter_payload(PAYLOAD, "m")["messages"][1]["content"], "hi")


class Models(unittest.TestCase):
    def test_trim(self):
        raw = [{"id": "g/gem", "name": "Gem", "pricing": {"prompt": "0.000002", "completion": "0.00001"},
                "architecture": {"input_modalities": ["text", "image"], "output_modalities": ["text"]}},
               {"id": "g/gem:batch", "architecture": {}},
               {"id": "x/painter", "architecture": {"output_modalities": ["image"]}},
               {"id": "n/tiny:free", "pricing": {"prompt": "0", "completion": "0"},
                "architecture": {"input_modalities": ["text"]}}]
        out = cloud_web.trim(raw)
        self.assertEqual([m["id"] for m in out], ["g/gem", "n/tiny:free"])
        self.assertEqual((out[0]["in"], out[0]["out"], out[0]["vision"], out[0]["free"]), (2.0, 10.0, True, False))
        self.assertTrue(out[1]["free"])


if __name__ == "__main__":
    unittest.main()
