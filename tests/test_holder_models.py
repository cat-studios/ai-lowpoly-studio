"""An imported model named after a holder first is that holder (imported._held_by, 2026-12-08: "shelf small candles"
played a hand-held candle)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipeline"))
import imported as I  # noqa: E402


class HolderModels(unittest.TestCase):
    def test_holder_before_the_thing(self):
        self.assertTrue(I._held_by("shelf small candles", "candle", ["candle"]))
        self.assertTrue(I._held_by("crate apples", "apple", ["apple"]))

    def test_the_thing_itself(self):
        self.assertFalse(I._held_by("gold coin stack", "coin", ["coin"]))       # stack after the thing
        self.assertFalse(I._held_by("candle holder", "candle", ["candle"]))
        self.assertFalse(I._held_by("basket apples", "apple", ["basket", "apple"]))   # asked for the basket of apples
        self.assertFalse(I._held_by("shelf small candles", "shelf", ["shelf"]))


if __name__ == "__main__":
    unittest.main()
