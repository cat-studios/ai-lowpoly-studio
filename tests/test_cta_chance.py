"""Comment keywords only on some auto-made videos (TikTok / YouTube don't answer them) - igreply.auto_cta.
python -m unittest discover tests"""
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
import igreply  # noqa: E402

ON = {"cta_auto": True, "cta_gift": "text", "cta_message": ""}


class Chance(unittest.TestCase):
    def test_off_is_never(self):
        self.assertIsNone(igreply.auto_cta("Why do volcanoes erupt?", {"cta_auto": False, "cta_chance": 100}))

    def test_every_video_at_100(self):
        for _ in range(20):
            self.assertTrue(igreply.auto_cta("Why do volcanoes erupt?", dict(ON, cta_chance=100)))

    def test_none_at_0(self):
        for _ in range(20):
            self.assertIsNone(igreply.auto_cta("Why do volcanoes erupt?", dict(ON, cta_chance=0)))

    def test_some_of_them(self):
        with mock.patch.object(igreply.random, "random", return_value=0.2):
            self.assertTrue(igreply.auto_cta("Why do volcanoes erupt?", dict(ON, cta_chance=30)))
        with mock.patch.object(igreply.random, "random", return_value=0.5):
            self.assertIsNone(igreply.auto_cta("Why do volcanoes erupt?", dict(ON, cta_chance=30)))
        with mock.patch.object(igreply.random, "random", return_value=0.1):
            self.assertTrue(igreply.auto_cta("Why do volcanoes erupt?", ON))        # default 30 %

    def test_a_chosen_keyword_always_stays(self):
        c = igreply.resolve_cta({"word": "lava", "gift": "text", "message": ""}, "Why do volcanoes erupt?")
        self.assertEqual(c["word"], "LAVA")


if __name__ == "__main__":
    unittest.main()
