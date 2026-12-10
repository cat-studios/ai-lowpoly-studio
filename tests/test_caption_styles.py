"""Caption looks from the 2026-12-03 reference Reels: pixel (classic), boxed subtitles, highlight (one yellow word).
python -m unittest discover tests"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import run_episode as R  # noqa: E402
import settings as S  # noqa: E402

SHOTS = [{"line": "Hello guests, I want to play a game with you", "talk": 3.0, "lead": 0.1, "camera": "medium"}]
TIMING = {"fps": 24, "total_frames": 96, "shots": [{"f0": 1, "n": 96}]}


def ass(style, **extra):
    cap = S.deep_merge(S.DEFAULTS["captions"], {"style": style, "hook_pop": False, **extra})
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "c.ass"
        R.write_captions(p, {"title": ""}, SHOTS, TIMING, [216, 384], cap, {})
        return p.read_text(encoding="utf-8")


def dialogue(text):
    return [ln for ln in text.splitlines() if ln.startswith("Dialogue: 0,") and ",Caption," in ln]


class Styles(unittest.TestCase):
    def test_pixel_unchanged(self):
        t = ass("pixel")
        self.assertIn("HELLO", t)
        self.assertEqual(len(dialogue(t)), 5)        # 10 words, 2 at a time

    def test_boxed(self):
        t = ass("boxed")
        style = next(ln for ln in t.splitlines() if ln.startswith("Style: Caption,"))
        self.assertEqual(style.split(",")[15], "3")   # BorderStyle 3 = a box
        self.assertIn("Hello guests", t)              # sentence case
        self.assertEqual(len(dialogue(t)), 3)         # cut at the comma, the rest in two even halves

    def test_phrase_is_the_default(self):
        t = ass(S.DEFAULTS["captions"]["style"])
        texts = [R.re.sub(r"\{[^}]*\}", "", ln.split(",,", 2)[-1]) for ln in dialogue(t)]
        self.assertEqual(texts, ["Hello guests", "I want to play", "a game with you"])

    def test_highlight_one_key_word_a_group(self):
        t = ass("highlight")
        lines = dialogue(t)
        self.assertEqual(len(lines), 3)
        self.assertTrue(all(ln.count(R.ass_color("#ffe14d")) <= 1 for ln in lines))
        self.assertIn(R.ass_color("#ffe14d") + "&}guests", t)

    def test_brain_rot_keeps_one_word(self):
        self.assertEqual(R.caption_look({"style": "boxed", "group": 1})["group"], 1)


if __name__ == "__main__":
    unittest.main()
