"""Ready-made places (hand-built recipes in assets/ready_sets): every place builds, they are listed as kind "ready",
and they (and game maps) are picked before any made set; a new set only when none fits."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))

import catalog  # noqa: E402
import direct_places as DP  # noqa: E402
import ready_sets as RS  # noqa: E402
import setgen  # noqa: E402


# blender_detail.SIZES (that module needs Blender)
DETAIL_KINDS = {"wood", "tile", "tile_small", "metal", "plaster", "brick", "stone", "grass", "sand", "snow", "asphalt",
                "fabric", "sugar"}


class Places(unittest.TestCase):
    def test_thirty_places_build(self):
        self.assertGreaterEqual(len(RS.PLACES), 30)
        for pid in RS.PLACES:
            r = RS.recipe(pid)
            self.assertTrue(r["id"].startswith("r_") or r.get("home"), pid)
            self.assertTrue(r.get("ready"), pid)
            self.assertTrue(r["props"], pid)
            self.assertTrue(r["marks"], pid)
            self.assertTrue(r["lights"]["fill"] and r["lights"]["rim"] and r["contact_shadows"], pid)
            self.assertIn(r["materials"]["floor"], DETAIL_KINDS, pid)
            self.assertIn(r["materials"]["wall"], DETAIL_KINDS, pid)

    def test_checked_in_files(self):
        for pid in RS.PLACES:
            self.assertTrue((setgen.READY_DIR / f"{pid}.json").exists(), pid)
            self.assertTrue((setgen.READY_DIR / f"{pid}.png").exists(), pid)

    def test_listed_as_ready(self):
        sets = catalog.all_sets()
        self.assertEqual(sets["r_bedroom"]["kind"], "ready")
        self.assertEqual(sets["cafe"]["kind"], "ready")
        self.assertEqual(sets["cafe"]["name"], "Cafe")
        self.assertEqual(sets["park"]["name"], "Park")
        self.assertEqual(catalog.set_kind({"theme": "opart"}), "pattern")
        self.assertEqual(catalog.set_kind({"map": {"file": "x"}}), "map")
        self.assertEqual(catalog.set_kind({"theme": "kitchen"}), "made")


class Priority(unittest.TestCase):
    SETS = {
        "r_haunted_house": {"name": "Haunted House", "kind": "ready", "words": "haunted mansion spooky ghost"},
        "cafe": {"name": "Cafe", "kind": "ready", "words": "coffee shop"},
        "haunted_house_99": {"name": "Haunted House", "kind": "made", "description": "a haunted house"},
        "gm_yard": {"name": "Yard", "kind": "map", "map": "yard", "words": ""},
    }

    def test_ready_wins_over_a_made_set(self):
        self.assertEqual(DP.match_set("haunted house", self.SETS), "r_haunted_house")

    def test_ready_even_when_a_new_set_was_asked(self):
        self.assertEqual(DP.match_set("cozy coffee shop", self.SETS, "new"), "cafe")

    def test_new_only_when_nothing_fits(self):
        self.assertEqual(DP.match_set("volcano lair", self.SETS, "new"), "new:volcano lair")

    def test_maps_count_as_first(self):
        self.assertEqual(DP.match_set("the yard", self.SETS, "new"), "gm_yard")


if __name__ == "__main__":
    unittest.main()
