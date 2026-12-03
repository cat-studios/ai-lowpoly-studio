"""Auto-make brings another main character now and then (Settings co_star_chance), and the 🎲 deck has trippy
places (2026-12-04: auto-made videos always had no co-stars)."""
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import autopick  # noqa: E402
import opart_set  # noqa: E402
import randomvid  # noqa: E402
import settings  # noqa: E402


class AutoCoStar(unittest.TestCase):
    def test_pick_by_chance(self):
        self.assertIsNone(autopick.pick_co_star(0, ["twin"]))
        self.assertIsNone(autopick.pick_co_star(100, []))
        self.assertEqual(autopick.pick_co_star(100, ["twin"]), "twin")

    def test_plan_items_writes_co_stars(self):
        items = [{"topic": "bees"}, {"topic": "moon"}]
        autopick.plan_items(items, [], 0, 30, rng=random.Random(1), co_star_chance=100, co_stars=["puppygirl"])
        self.assertTrue(all(it["co_stars"] == ["puppygirl"] for it in items))
        items = [{"topic": "bees"}]
        autopick.plan_items(items, [], 0, 30, co_star_chance=0, co_stars=["puppygirl"])
        self.assertNotIn("co_stars", items[0])

    def test_never_the_main_character(self):
        main = settings.load_settings().get("active_character") or "catgirl"
        self.assertNotIn(main, autopick.co_star_ids(main))

    def test_defaults(self):
        self.assertEqual(settings.DEFAULTS["idle"]["co_star_chance"], 25)
        self.assertEqual(settings.DEFAULTS["plan"]["co_star_chance"], 25)

    def test_trippy_cards_make_pattern_worlds(self):
        trippy = [s for s in randomvid.CARDS["scene"] if opart_set.wants_pattern(s)]
        self.assertGreaterEqual(len(trippy), 3)


if __name__ == "__main__":
    unittest.main()
