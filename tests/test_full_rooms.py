"""Rooms furnished all the way round (pipeline/full_rooms.py, 2026-12-15): side and lead shots looked at blank paint."""
import copy
import json
import sys
import unittest
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import full_rooms as F  # noqa: E402
import ready_sets as RS  # noqa: E402
import stock_props as SP  # noqa: E402

INDOOR = [pid for pid, p in RS.PLACES.items() if p["indoor"]]
ROOMS = {(pid, n): F.furnish(RS.vary(RS.recipe(pid), n)) for pid in INDOOR for n in (0, 1)}


def box(rec, p):
    d = (rec["surround"]["defs"] if "wall" in p else rec["custom_props"]).get(p["kind"])
    return F._box(d, (*p["pos"], p["z"]), p["rot"], p["scale"])


class Lists(unittest.TestCase):
    def test_every_indoor_place_has_a_kind_of_room(self):
        self.assertEqual([p for p in INDOOR if F.KIND.get(p) not in F.ROOMS], [])
        self.assertEqual([k for k, v in F.KIND.items() if v not in F.ROOMS], [])

    def test_lists_name_real_props_for_the_right_row(self):
        for kind, walls in F.ROOMS.items():
            for text in walls:
                floor, wall = text.split("/")
                for hung, names in ((False, floor), (True, wall)):
                    for name in names.split():
                        k, _, v = name.lstrip("+").partition(":")
                        e = SP.STOCK.get(k)
                        self.assertIsNotNone(e, f"{kind}: {name}")
                        self.assertEqual(e["on"] == "wall", hung, f"{kind}: {name}")
                        self.assertTrue(not v or v in e["variants"], f"{kind}: {name} {e['variants']}")


class Furnished(unittest.TestCase):
    def test_every_wall_gets_something(self):
        for key, rec in ROOMS.items():
            n = Counter(p["wall"] for p in rec["surround"]["props"])
            self.assertEqual(len(n), 3, key)
            if F.KIND[key[0]] not in ("dream", "pillars", "airplane", "cave"):      # (bare on purpose, or small things)
                self.assertGreaterEqual(min(n.values()), 3, (key, n))

    def test_inside_the_room_against_its_wall(self):
        for key, rec in ROOMS.items():
            for p in rec["surround"]["props"]:
                x0, x1, y0, y1, z0, z1 = box(rec, p)
                self.assertTrue(x0 >= -5 and x1 <= 5 and y0 >= -5 and y1 <= 4 and z0 >= -0.01 and z1 <= 5, (key, p))
                gap = {"left": x0 + 5, "right": 5 - x1, "front": y0 + 5}[p["wall"]]
                self.assertAlmostEqual(gap, 0.06, places=2, msg=f"{key} {p}")
                reach = {"left": x1 + 5, "right": 5 - x0, "front": y1 + 5}[p["wall"]]
                self.assertLessEqual(reach, F.MAX_DEPTH + 0.07, (key, p))

    def test_clear_of_marks_and_of_everything_else(self):
        for key, rec in ROOMS.items():
            around = rec["surround"]["props"]
            boxes = [box(rec, p) for p in around]
            for p, b in zip(around, boxes):
                for name, (mx, my) in rec["marks"].items():
                    if b[4] < 1.0:
                        self.assertFalse(b[0] - 0.5 < mx < b[1] + 0.5 and b[2] - 0.5 < my < b[3] + 0.5, (key, p, name))
            own = [box(rec, p) for p in rec["props"] if p["kind"] in rec["custom_props"] and
                   not p["kind"].startswith("base_lamps")]
            for i, (p, a) in enumerate(zip(around, boxes)):
                for b in own + boxes[:i]:
                    self.assertFalse(all(a[k] < b[k + 1] - 0.01 and b[k] < a[k + 1] - 0.01 for k in (0, 2, 4)),
                                     (key, p, b))

    def test_no_one_off_twice(self):
        for key, rec in ROOMS.items():
            n = Counter(rec["surround"]["defs"][p["kind"]]["stock"] for p in rec["surround"]["props"])
            own = {d["stock"] for d in rec["custom_props"].values() if d.get("stock")}
            twice = {k for k, c in n.items() if c > 1 or k in own} - F.REPEAT
            meant = {name.lstrip("+").partition(":")[0] for text in F.ROOMS[F.KIND[key[0]]] for name in text.split()
                     if name[0] == "+"}                    # a hallway's doors, a laundromat's machines
            self.assertEqual(twice - meant, set(), key)

    def test_the_same_every_time_and_nothing_else_touched(self):
        rec = RS.recipe("r_kitchen")
        before = copy.deepcopy(rec)
        a = F.furnish(copy.deepcopy(rec))
        self.assertEqual(json.dumps(a), json.dumps(F.furnish(rec)))
        a.pop("surround")
        self.assertEqual(a, before)

    def test_only_rooms_we_know(self):
        for pid in ("r_city_street", "r_beach"):
            self.assertNotIn("surround", F.furnish(RS.recipe(pid)))
        for more in ({"air": "sky"}, {"map": {"file": "x"}}, {"pattern": {"kinds": ["rings"]}}, {"theme": "ai"},
                     {"indoor": False}):
            self.assertNotIn("surround", F.furnish({**RS.recipe("r_kitchen"), **more}))

    def test_a_small_base_room(self):
        rec = F.furnish({"theme": "base:bedroom", "name": "Bedroom", "indoor": True, "room": [7.0, 6.0],
                         "props": [{"kind": "bed", "pos": [2, 2]}], "marks": {"center": [0, 0]}})
        self.assertTrue(rec["surround"]["props"])
        for p in rec["surround"]["props"]:
            x0, x1, y0, y1, *_ = box(rec, p)
            self.assertTrue(x0 >= -3.5 and x1 <= 3.5 and y0 >= -4 and y1 <= 3, p)


class Round2(unittest.TestCase):
    def test_no_twins_side_by_side(self):
        for key, rec in ROOMS.items():
            last = None
            along = lambda p: (p["wall"], p["z"] > 0.5, p["pos"][p["wall"] != "front"])
            for p in sorted(rec["surround"]["props"], key=along):
                here = (p["wall"], p["z"] > 0.5, p["kind"])
                kind = p["kind"].partition("__")[0]
                if here == last and kind not in F.ROW:
                    self.assertIn("+" + kind, " ".join(F.ROOMS[F.KIND[key[0]]]), (key, here))
                last = here

    def test_a_borrowed_base_stays_bare(self):
        rec = lambda base, name, about: {"theme": "base:" + base, "indoor": True, "room": [10.0, 8.0], "props": [],
                                         "marks": {}, "name": name, "description": about}
        for base, name, about in (
                ("kitchen", "Inside A Stomach", "A kitchen wall and shelf turned into a stomach lining."),
                ("scifi", "The Giant Mouth", "A surreal dining room where a massive jaw replaces the hero."),
                ("bedroom", "Harbour Night Quay", "A moonlit sea harbour where townsfolk hold up glowing phones."),
                ("living_room", "Gpu Supply Warehouse", "A vast sci-fi warehouse.")):
            self.assertNotIn("surround", F.furnish(rec(base, name, about)), name)
        for base, name, about in (("kitchen", "Kitchen", "A calm kitchen island."),
                                  ("shop", "Cheese Shop", "A cozy artisan cheese shop."),
                                  ("bedroom", "Gamer Den", "A cluttered bedroom repurposed as a gaming den.")):
            self.assertIn("surround", F.furnish(rec(base, name, about)), name)

    def test_a_set_named_after_a_place_gets_its_list(self):
        for base, name, kind in (("bedroom", "Holiday Dining Room", "living"),
                                 ("living_room", "Apartment Hallway", "hallway"), ("classroom", "Antique Study", "study"),
                                 ("kitchen", "Kitchen", "kitchen"), ("scifi", "Memory Bank", ""),
                                 ("shop", "Old Bank", "bank"), ("bedroom", "Grimy Bathroom", "bathroom"),
                                 ("scifi", "Synapse Hallway", ""), ("bedroom", "Dining Room Of The Sea", "")):
            self.assertEqual(F.kind_of({"theme": "base:" + base, "name": name, "description": "A place."}), kind, name)

    def test_fire_never_takes_the_things_round_the_room(self):
        from types import SimpleNamespace as N
        from unittest import mock
        stubs = {"bpy": mock.MagicMock(), "mathutils": mock.MagicMock()}
        spot = mock.MagicMock(**{"__sub__.return_value": N(length=1)})
        sys.modules.pop("blender_fire", None)
        with mock.patch.dict(sys.modules, stubs):
            import blender_fire as fire
        stubs["bpy"].data.objects = [N(name=n, type="EMPTY", parent=None, matrix_world=N(translation=spot))
                                     for n in ("around_window_3", "base_window_l0", "cast_window1", "around_7")]
        fire.B = N(char_loc={1: spot})
        self.assertEqual([o.name for o in fire._props_named("window")], ["base_window_l0"])

    def test_the_rim_light_stays_behind_her(self):
        import math
        import blender_lights as L
        for deg in (0, 30, -66, 80):                          # front and side cameras: as it always was
            self.assertEqual(L.rim_turn(math.radians(deg)), 0)
        for deg in (130, 180, -150):                          # behind her: all the way round
            self.assertAlmostEqual(L.rim_turn(math.radians(deg)), math.radians(deg))
        turns = [L.rim_turn(math.radians(d)) for d in range(0, 181)]
        self.assertLess(max(b - a for a, b in zip(turns, turns[1:])), 0.12)      # an orbit has no jump


if __name__ == "__main__":
    unittest.main()
