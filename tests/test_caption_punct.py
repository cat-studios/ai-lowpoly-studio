"""Captions without commas and dashes (the voice is unchanged). python -m unittest discover tests"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import run_episode as R  # noqa: E402
import settings as S  # noqa: E402


class CapWord(unittest.TestCase):
    def test_words(self):
        self.assertEqual(R.cap_word("WAIT,"), "WAIT")
        self.assertEqual(R.cap_word("1,000"), "1,000")         # digits keep theirs (2026-12-03)
        self.assertEqual(R.cap_word("WAIT—WHAT"), "WAIT WHAT")
        self.assertEqual(R.cap_word("—"), "")
        self.assertEqual(R.cap_word("-"), "")
        self.assertEqual(R.cap_word("--"), "")
        self.assertEqual(R.cap_word("BED-SHAKER-O-MATIC"), "BED-SHAKER-O-MATIC")
        self.assertEqual(R.cap_word("WAIT,", clean=False), "WAIT,")


class Captions(unittest.TestCase):
    def ass(self, line, **cap):
        c = dict(S.DEFAULTS["captions"], style="pixel", mode="words", group=2, hook_pop=False, hud=False, **cap)
        shots = [{"line": line, "talk": 2.0, "lead": 0.1}]
        timing = {"fps": 24, "total_frames": 72, "shots": [{"f0": 1, "n": 72}]}
        p = Path(tempfile.mkdtemp()) / "c.ass"
        R.write_captions(p, {}, shots, timing, (216, 384), c, {})
        return "\n".join(x for x in p.read_text(encoding="utf-8").splitlines() if ",Caption," in x)

    def test_clean(self):
        out = self.ass("Wait, the moon — it moved, really")
        self.assertTrue(out)
        for x in out.splitlines():
            text = R.re.sub(r"\{[^}]*\}", "", x.split(",,", 2)[-1])     # the words, without the effect tags
            self.assertNotIn(",", text)
            self.assertNotIn("—", text)
        self.assertIn("WAIT", out)

    def test_off(self):
        self.assertIn("—", self.ass("Wait — what", clean_punct=False))


if __name__ == "__main__":
    unittest.main()
