"""Every AI answer has a length cap (production 2026-12-04: a run-on title list blocked Ollama for 300 s)."""
import sys
import unittest
from pathlib import Path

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

    def test_cloud_gets_max_tokens(self):
        p = {"messages": [], "options": {"temperature": 0.5, "num_predict": 123}}
        self.assertEqual(llm.openrouter_payload(p, "x")["max_tokens"], 123)


if __name__ == "__main__":
    unittest.main()
