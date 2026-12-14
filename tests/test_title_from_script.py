"""Auto-made videos get a title that fits the finished script when the idea's title doesn't (2026-12-15).
python -m unittest discover tests"""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import batch  # noqa: E402
import llm  # noqa: E402
import llm_writer  # noqa: E402

GNOMES = ("[hold: jar of pickled gnomes] I found a jar of pickled gnomes!\nThe elders said they were immortal, nya!\n"
          "[card: Eternal Snack] It's called the Eternal Snack!\nNow every single one of us is dinner!")


class TitleFromScript(unittest.TestCase):
    def test_fits(self):
        self.assertFalse(batch.title_fits("What If Every Character Was a Puppy?", GNOMES))
        self.assertTrue(batch.title_fits("What if Paris is just a big hug?", "Paris feels like a hug. A big one."))
        self.assertTrue(batch.title_fits("Do you know how to hack dinner?", "Wait, you want to hack dinner?"))

    def test_new_title_must_share_a_word_with_the_script(self):
        with mock.patch.object(llm, "chat", return_value="Why do puppies bark?\nThe Ancient Lore of Pickled Gnomes"), \
                mock.patch.object(llm_writer, "rank_titles", side_effect=lambda u, m, t: t):
            self.assertEqual(llm.title_from_script("u", "m", {}, GNOMES), "The Ancient Lore of Pickled Gnomes")
        with mock.patch.object(llm, "chat", side_effect=ConnectionError):
            self.assertEqual(llm.title_from_script("u", "m", {}, GNOMES), "")      # AI off: keep the old title


if __name__ == "__main__":
    unittest.main()
