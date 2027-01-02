"""Who the web server listens to (web/server.py): other sites' pages, made-up host names, PIN guessing.
python -m unittest discover tests"""
import http.client
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "web"))
import server  # noqa: E402

PHONE = "192.168.1.50"


class Asked(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        cls.port = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.pin, self.client, self.reached = "", None, []

        def api(h, method, parts):
            self.reached.append((method, parts))
            return h.send_json({"ok": True})
        real = server.Handler.setup

        def setup(h):
            if self.client:
                h.client_address = (self.client, 5)
            real(h)
        for p in (mock.patch.object(server, "current_pin", lambda: self.pin), mock.patch.object(server.Handler, "api", api),
                  mock.patch.object(server.Handler, "setup", setup), mock.patch.object(server, "logs"),
                  mock.patch.object(server.time, "sleep"), mock.patch.object(server, "SECRET_FILE", Path(tmp.name) / "c.key"),
                  mock.patch.object(server, "_SECRET", []), mock.patch.object(server, "GUESSES", {})):
            p.start()
            self.addCleanup(p.stop)

    def ask(self, method="GET", path="/api/meta", body=None, host=None, **headers):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=20)
        h = {"Host": host or f"127.0.0.1:{self.port}", **{k.replace("_", "-"): v for k, v in headers.items()}}
        c.request(method, path, body, {k: v for k, v in h.items() if v is not None})
        r = c.getresponse()
        r.body = r.read().decode("utf-8", "replace")
        c.close()
        return r

    # ---- other sites
    def test_a_foreign_page_changes_nothing(self):
        here = f"127.0.0.1:{self.port}"
        for h in ({"Origin": "https://evil.example"}, {"Origin": "null"}, {"Origin": f"http://localhost:{self.port + 1}"},
                  {"Sec_Fetch_Site": "cross-site"}, {"Sec_Fetch_Site": "same-site", "Origin": "http://localhost:3000"}):
            for method in ("POST", "PUT", "DELETE"):
                r = self.ask(method, "/api/storage/clean", b"{}", Content_Type="text/plain", **h)
                self.assertEqual(r.status, 403, h)
        self.assertEqual(self.reached, [])
        for h in ({}, {"Origin": f"http://{here}"}, {"Origin": f"http://{here}", "Sec_Fetch_Site": "same-origin"}):
            self.assertEqual(self.ask("POST", "/api/storage/clean", b"{}", **h).status, 200, h)     # scripts, our own page

    def test_the_phone_and_a_proxy(self):
        self.client = PHONE
        lan = "192.168.1.20:8765"
        self.assertEqual(self.ask("POST", "/api/render", b"{}", host=lan, Origin=f"http://{lan}").status, 200)
        self.assertEqual(self.ask("PUT", "/api/x", b"{}", host="pc.tail1234.ts.net", Origin="https://pc.tail1234.ts.net").status, 200)
        self.assertEqual(self.ask("PUT", "/api/x", b"{}", host="192.168.1.20:8765", Origin="https://studio.lan",
                                  Sec_Fetch_Site="same-origin").status, 200)        # a proxy that changes the Host

    def test_coming_back_from_google_or_tiktok(self):
        for path in ("/api/youtube/callback?code=x&state=y", "/api/tiktok/callback/?code=x&state=y"):
            self.assertEqual(self.ask("GET", path, Sec_Fetch_Site="cross-site", Referer="https://accounts.google.com/").status, 200)
        self.assertEqual(self.ask("GET", "/static/style.css", Sec_Fetch_Site="cross-site").status, 200)

    # ---- host names
    def test_names(self):
        for name in ("localhost", "127.0.0.1:8765", "[::1]:8765", "192.168.1.20:8765", "[fe80::1]", "DESKTOP-ABC:8765",
                     "studio.local", "pc.lan:8765", "pc.home", "pc.home.arpa", "pc.tail1234.ts.net",
                     "mypc.fritz.box", "mypc.localdomain", "pc.internal", "PC.Local."):
            self.assertTrue(server.known_host(name), name)
        for name in ("evil.example", "evil.example:8765", "127.0.0.1.evil.example", "localhost.evil.example", "evilts.net",
                     "[bad", "a.local.evil.com", "fritz.box.evil.com"):
            self.assertFalse(server.known_host(name), name)
        server.full_name.cache_clear()
        self.addCleanup(server.full_name.cache_clear)
        with mock.patch.object(server.socket, "getfqdn", return_value="pc.corp.example"):
            self.assertTrue(server.known_host("pc.corp.example:8765"))
        for name, want in (("localhost:1", True), ("app.localhost", True), ("127.0.0.1", True), ("[::1]:8765", True),
                           ("192.168.1.20", False), ("evil.example", False), ("localhost.evil.example", False)):
            self.assertEqual(server.local_host(name), want, name)

    def test_a_made_up_name_gets_nothing_without_a_pin(self):
        r = self.ask(host=f"evil.example:{self.port}")
        self.assertEqual((r.status, self.reached), (403, []))
        self.assertIn("PIN", r.body)
        self.assertEqual(self.ask(path="/", host="evil.example").status, 403)
        self.assertEqual(self.ask(host="localhost").status, 200)

    def test_this_pc_needs_no_pin_only_by_its_own_name(self):
        self.pin = "4711"
        self.assertEqual(self.ask(host="localhost").status, 200)
        self.assertEqual(self.ask(host="evil.example").status, 401)

    # ---- the PIN
    def login(self, pin):
        return self.ask("POST", "/login", f"pin={pin}", host="192.168.1.20:8765", Origin="http://192.168.1.20:8765",
                        Content_Type="application/x-www-form-urlencoded")

    def cookie(self, value):
        return self.ask(host="192.168.1.20:8765", Cookie=f"lp_auth={value}").status

    def test_login_and_cookie(self):
        self.pin, self.client = "4711", PHONE
        self.assertEqual(self.ask(path="/", host="192.168.1.20").getheader("Location"), "/login")
        self.assertEqual(self.ask(path="/login", host="192.168.1.20").status, 200)
        self.assertEqual(self.ask(path="/manifest.webmanifest", host="192.168.1.20").status, 200)
        good = self.login("4711").getheader("Set-Cookie").split(";")[0].split("=")[1]
        self.assertEqual(self.cookie(good), 200)
        import hashlib
        self.assertEqual(self.cookie(hashlib.sha256(b"lowpoly:4711").hexdigest()[:32]), 401)      # the old, guessable one
        server._SECRET.clear()                                   # a restart: the same secret, still logged in
        self.assertEqual(self.cookie(good), 200)
        self.pin = "4712"
        self.assertEqual(self.cookie(good), 401)

    def test_guessing_stops_cookies_and_pins_together(self):
        self.pin, self.client = "4711", PHONE
        good = server.pin_token("4711")
        for n in range(server.MAX_GUESSES // 2):
            self.assertEqual(self.cookie(f"x{n}"), 401)
        for n in range(server.MAX_GUESSES - server.MAX_GUESSES // 2):
            self.assertEqual(self.login(f"{n:04}").status, 200)
        r = self.login("4711")                                   # right, but too late
        self.assertEqual((r.status, r.getheader("Set-Cookie")), (429, None))
        self.assertEqual(self.cookie(good), 200)                 # who is logged in stays in
        self.client = "192.168.1.51"
        self.assertEqual(self.login("4711").status, 303)         # another phone too
        self.client = None
        self.assertEqual(self.ask(host="localhost").status, 200)
        self.client = PHONE
        with mock.patch.object(server.time, "time", return_value=server.time.time() + server.GUESS_TIME + 1):
            self.assertEqual(self.login("4711").status, 303)

    def test_an_open_page_with_last_years_cookie_locks_nobody_out(self):
        self.pin, self.client = "4711", PHONE
        for _ in range(server.MAX_GUESSES * 3):
            self.assertEqual(self.cookie("old"), 401)
        self.assertEqual(self.login("4711").status, 303)

    def test_odd_pins_and_cookies(self):
        self.pin, self.client = "4711", PHONE
        self.assertEqual(self.login("%C3%A9%C3%A9").status, 200)
        self.assertEqual(self.cookie("\xe9"), 401)


class CharacterNames(unittest.TestCase):
    def test_a_damaged_character_file_stops_no_page(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(server.S, "CHAR_DIR", Path(tmp)):
            for name, text in (("anna", '{"name": "Anna"}'), ("old_cat", "{}"), ("torn", "{broken")):
                (Path(tmp) / f"{name}.json").write_text(text, encoding="utf-8")
            self.assertEqual(server.character_names(), {"anna": "Anna"})


if __name__ == "__main__":
    unittest.main()
