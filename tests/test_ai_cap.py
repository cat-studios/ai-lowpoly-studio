"""Every AI answer has a length cap (production 2026-12-04: a run-on title list blocked Ollama for 300 s)."""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import llm  # noqa: E402


class Cap(unittest.TestCase):
    def setUp(self):
        self.sent = []
        self.old = llm._chat
        llm._chat = lambda url, payload, has_images=False: (self.sent.append(payload)
                                                             or {"message": {"content": "How heavy is a cloud?\n"
                                                                                        "Why is the sky blue?"}})

    def tearDown(self):
        llm._chat = self.old

    def test_default_cap(self):
        llm.chat("u", "m", "s", "x")
        self.assertEqual(self.sent[-1]["options"]["num_predict"], llm.MAX_TOKENS)

    def test_titles_are_capped_short(self):
        llm.generate_titles("u", "m", {}, count=8)
        self.assertTrue(all(p["options"]["num_predict"] <= 1000 for p in self.sent))

    def test_only_this_pc_is_told_how_much_to_keep_in_mind(self):
        sent = []
        with mock.patch.object(llm, "_chat", self.old), mock.patch.object(llm, "ai_cfg", lambda: ({}, {})), \
                mock.patch.object(llm, "_chat_once", lambda url, p, timeout=300: sent.append((url, p["options"])) or {"message": {"content": "{}"}}):
            for big in (None, ("http://10.0.0.9:11435", "big")):
                with mock.patch.object(llm, "_remote_for", lambda *a: big):
                    llm.chat("http://127.0.0.1:11434", "m", "s", "x")
            with mock.patch.object(llm, "_remote_for", lambda *a: None):
                llm.chat_json("http://localhost:11434", "m", "s", "x", images=["iVBO"], max_tokens=9)
                llm.chat_json("http://10.0.0.9:11435", "m", "s", "x")            # 3D design asks the big server itself
        self.assertEqual([(u, o.get("num_ctx")) for u, o in sent], [("http://127.0.0.1:11434", llm.NUM_CTX), ("http://10.0.0.9:11435", None),
                         ("http://localhost:11434", llm.NUM_CTX), ("http://10.0.0.9:11435", None)])
        self.assertNotIn("num_ctx", str(llm.openrouter_payload({"messages": [], "options": sent[0][1]}, "x")))

    def test_which_address_is_this_pc(self):
        with mock.patch.object(llm.socket, "gethostname", lambda: "MyPC"), \
                mock.patch.object(llm.socket, "gethostbyname_ex", mock.Mock(return_value=("mypc", [], ["192.168.0.5"]))) as look:
            llm._this_pc.cache_clear()
            for url in ("http://LOCALHOST:11434", "http://127.0.0.5:1", "http://[::1]:11434", "0.0.0.0:11434", "http://mypc:11434", "http://192.168.0.5:11434"):
                self.assertTrue(llm._this_pc(url), url)
            for url in ("http://localhost.example.com", "http://10.0.0.9:11435", "http://127.example.com", "", "http://192.168.0.50"):
                self.assertFalse(llm._this_pc(url), url)
            with mock.patch.object(llm, "_chat", self.old), mock.patch.object(llm, "ai_cfg", lambda: ({}, {})), \
                    mock.patch.object(llm, "_remote_for", lambda *a: None), \
                    mock.patch.object(llm, "_chat_once", lambda url, p, timeout=300: self.sent.append(p["options"]) or {"message": {"content": "{}"}}):
                for url in ("http://192.168.0.5:11434", "http://localhost.example.com"):                  # what it says is what's sent
                    llm.chat(url, "m", "s", "x")
            self.assertEqual([o.get("num_ctx") for o in self.sent], [llm.NUM_CTX, None])
            n = look.call_count
            llm._this_pc("http://10.0.0.9:11435")
            self.assertEqual(look.call_count, n)                          # looked up once
            look.side_effect = OSError("no name")
            self.assertFalse(llm._this_pc("http://10.0.0.77"))
            llm._this_pc.cache_clear()

    def test_cloud_gets_max_tokens(self):
        p = {"messages": [], "options": {"temperature": 0.5, "num_predict": 123}}
        self.assertEqual(llm.openrouter_payload(p, "x")["max_tokens"], 123)


if __name__ == "__main__":
    unittest.main()
