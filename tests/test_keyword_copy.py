"""Videos with a comment keyword get a copy without it for the platforms without the auto-reply (2026-12-07)."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))

import igreply  # noqa: E402
import postiz  # noqa: E402

EP = {"title": "Why is hair greasy?", "cta": {"word": "HAIR", "gift": "text"},
      "shots": [{"line": "Hair is weird.", "beat_group": 0}, {"line": "Oil everywhere.", "beat_group": 1},
                {"line": "Comment HAIR and", "beat_group": 2}, {"line": "I'll send you a secret!", "beat_group": 2}]}


class KeywordShots(unittest.TestCase):
    def test_the_whole_keyword_line(self):
        self.assertEqual(igreply.keyword_shots(EP), [2, 3])

    def test_none_without_a_keyword(self):
        self.assertEqual(igreply.keyword_shots({**EP, "cta": None}), [])

    def test_the_word_alone_is_not_the_line(self):
        ep = {**EP, "shots": EP["shots"][:2] + [{"line": "My hair, my rules."}]}
        self.assertEqual(igreply.keyword_shots(ep), [])


class Scrub(unittest.TestCase):
    def test_sentence_out(self):
        self.assertEqual(igreply.scrub_keyword("Greasy truth! Comment HAIR for a secret 💌", "HAIR"), "Greasy truth!")

    def test_other_text_untouched(self):
        self.assertEqual(igreply.scrub_keyword("Comment below what you think!", "HAIR"), "Comment below what you think!")


class FileFor(unittest.TestCase):
    def test_instagram_full_others_copy(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            (out / "v.mp4").write_bytes(b"x")
            self.assertEqual(igreply.file_for("v", "youtube", out).name, "v.mp4")       # no copy yet
            (out / "v_nokw.mp4").write_bytes(b"x")
            self.assertEqual(igreply.file_for("v", "instagram", out).name, "v.mp4")
            self.assertEqual(igreply.file_for("v", "youtube", out).name, "v_nokw.mp4")


class Captions(unittest.TestCase):
    def test_only_instagram_asks_for_the_keyword(self):
        seen = {}

        def social(url, model, title, lines):
            seen["lines"] = lines
            return {"caption": "Hair is gross. Comment HAIR to get it!", "hashtags": ["#hair"]}

        chans = [{"id": "i", "identifier": "instagram"}, {"id": "y", "identifier": "youtube"}]
        with mock.patch.object(postiz, "episode_for", return_value=EP), mock.patch("llm.social_copy", social):
            out = postiz.captions("v", chans, log=lambda *a: None)
        self.assertEqual(seen["lines"], ["Hair is weird.", "Oil everywhere."])
        self.assertNotIn("COMMENT HAIR", out["y"]["content"].upper())
        self.assertIn("Hair is gross.", out["y"]["content"])
        self.assertIn("Comment HAIR", out["i"]["content"])


if __name__ == "__main__":
    unittest.main()
