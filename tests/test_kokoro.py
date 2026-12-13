"""Kokoro voices (2026-12-14): the engine falls back to Edge when it isn't installed, and every uncached Kokoro line
of a video goes in one batch. python -m unittest discover tests"""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import kokoro_tts  # noqa: E402
import run_episode as R  # noqa: E402


class Kokoro(unittest.TestCase):
    def test_not_installed_falls_back_to_edge(self):
        with mock.patch.object(R, "KOKORO_PY", Path("Z:/nowhere/python.exe")):
            v = R._normalize_voice({"engine": "kokoro", "name": "am_adam", "shift": 1.1})
        self.assertEqual(v["engine"], "edge")
        self.assertEqual(v["shift"], 1.1)

    def test_lines_go_in_one_batch(self):
        got = []
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(R, "KOKORO_PY", Path(__file__)), \
                mock.patch.dict(R.BATCHED, {"kokoro": (lambda: Path(__file__), got.append, "Kokoro")}):
            v = {"engine": "kokoro", "name": "bf_emma"}
            R.prefetch_local([("Hello there.", v), ("Hello there.", v), ("Second line.", v),
                              ("Edge line.", {"engine": "edge"})], Path(tmp))
        self.assertEqual(len(got), 1)
        self.assertEqual([t for t, _, _ in got[0]], ["Hello there.", "Second line."])

    def test_voices_are_english_ids(self):
        self.assertIn(kokoro_tts.DEFAULT, kokoro_tts.VOICES)
        self.assertTrue(all(k[:1] in "ab" and k[1:2] in "fm" for k in kokoro_tts.VOICES))


if __name__ == "__main__":
    unittest.main()
