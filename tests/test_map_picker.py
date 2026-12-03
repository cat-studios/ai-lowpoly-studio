"""The map spot picker (2026-12-03): the picker's view data, a picked spot as bsp_set's centre, pins of sets
already made from a map, floor levels.  python -m unittest discover tests"""
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pipeline"))
sys.path.insert(0, str(HERE))
import bsp_convert as BC  # noqa: E402
import bsp_view as BV  # noqa: E402
from test_bsp_convert import make_bsp  # noqa: E402


class ViewData(unittest.TestCase):
    def setUp(self):
        self.bsp = BC.Bsp(make_bsp(ceiling=True))
        self.d = BV.view_data(self.bsp)

    def test_floors_walls_mesh_in_metres(self):
        d = self.d
        self.assertTrue(d["floors"] and d["walls"])
        self.assertEqual(len(d["mesh"]["tri"]), len(d["mesh"]["col"]) * 9)
        self.assertTrue(all(0 <= c < len(d["palette"]) for c in d["mesh"]["col"]))
        x0, y0, z0, x1, y1, z1 = d["bounds"]
        self.assertTrue(10 < x1 - x0 < 20 and z1 - z0 < 5)          # a ~15 m yard, metres not Hammer units
        for w in d["walls"]:
            self.assertLessEqual(w[4], w[5])
        self.assertEqual(d["levels"], [0.0])
        self.assertEqual(d["spots"][0]["z"], 0.0)

    def test_picked_spot_round_trips_with_its_yaw(self):
        c = BV.hammer_centre(1.0, -2.0, 0.0, 400)
        origin, yaw, _ = BC.pick_centre(self.bsp, c)
        self.assertAlmostEqual(origin[0] * BC.UNIT, 1.0, places=2)
        self.assertAlmostEqual(origin[1] * BC.UNIT, -2.0, places=2)
        self.assertAlmostEqual(yaw, 40.0)
        self.assertEqual(BC.pick_centre(self.bsp, "10,20,30")[1], 0.0)   # the old 3-number form still works

    def test_pins_of_existing_sets(self):
        recs = [{"id": "a", "name": "Yard", "map": {"center": BV.hammer_centre(2.0, 1.0, 0.0, 180), "turn": 0,
                                                     "radius": 6}},
                {"id": "b", "name": "Spawn", "map": {"center": "spawn", "turn": 90, "radius": 8}}]
        pins = BV.pins(self.bsp, recs, self.d["floors"])
        self.assertEqual([p["set"] for p in pins], ["a", "b"])
        self.assertAlmostEqual(pins[0]["x"], 2.0, places=1)
        self.assertEqual(pins[0]["yaw"], 180.0)
        self.assertEqual(pins[1]["yaw"], 0.0)                       # the spawn's 90 turned by 90
        self.assertEqual(pins[0]["z"], 0.0)                         # on the floor, not the centre's +8 units

    def test_cached_next_to_the_file(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "yard.bsp"
            f.write_bytes(make_bsp())
            a = BV.cached(f)
            self.assertTrue((Path(d) / "yard.bsp.view.json").exists())
            self.assertEqual(BV.cached(f)["key"], a["key"])


class Levels(unittest.TestCase):
    def test_two_storeys(self):
        floors = [{"z": 0.0, "a": 40}, {"z": 0.4, "a": 3}, {"z": 3.5, "a": 30}, {"z": 7.0, "a": 1}]
        self.assertEqual(BV.levels(floors), [0.0, 3.5])             # a 1 m2 ledge isn't a level


if __name__ == "__main__":
    unittest.main()
