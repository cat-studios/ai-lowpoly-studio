"""In her own room she stood outside the front wall (2027-01-01): a 15 m skyline, a souvenir on her shelf at 2.7 % of its size, counted as a
15 m wide obstacle and pushed every mark away. python -m unittest discover tests"""
import ast
import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
import setgen      # noqa: E402

NEEDED = {"WALK_MARGIN", "BUILTIN_OBST", "TALL_H", "TALL_PROPS", "AUDIENCE", "FLAT_H", "OBST_H", "WALL_GAP", "_obstacles", "_room", "_clear_of",
          "_blocked", "_route"}
TREE = ast.parse((ROOT / "pipeline" / "blender_build.py").read_text(encoding="utf-8"))


def built(recipe, place="home"):
    """blender_build's own obstacles and marks for a place, without Blender: mark -> where she stands."""
    names = lambda n: {n.name} if isinstance(n, ast.FunctionDef) else {t.id for t in getattr(n, "targets", []) if isinstance(t, ast.Name)}  # noqa: E731
    ns = {"EP": {"set": place, "set_recipe": recipe}, "math": math, "PARK_TREES": []}
    exec(compile(ast.Module([n for n in TREE.body if names(n) & NEEDED], []), "blender_build", "exec"), ns)
    ns["OBST"], ns["ROOM"] = ns["_obstacles"](), ns["_room"]()
    return ns


SKYLINE = {"kind": "souv_berlin_skyline", "pos": [0.95, 3.7], "z": 0.95, "scale": 0.027}
MARKS = {"center": [0.0, 0.0], "front": [0.0, -2.5], "left": [-2.6, -0.5], "right": [2.6, -0.5], "back": [0.0, 2.2], "shelf": [-0.63, 2.49],
         "bed": [2.9, 0.85], "desk": [-2.9, 2.1]}


def room(props, defs, **kw):
    return {"indoor": True, "room": [10.0, 8.0], "props": props, "custom_props": defs, "marks": MARKS, **kw}


class HerRoom(unittest.TestCase):
    def test_a_tiny_souvenir_of_a_huge_thing(self):
        b = built(room([SKYLINE], {"souv_berlin_skyline": {"radius": 15.019, "height": 14.0}}))
        self.assertAlmostEqual(b["OBST"][0][2], 15.019 * 0.027, 3)
        for name, at in MARKS.items():
            self.assertEqual(b["_clear_of"](at), tuple(at), name)

    def test_nothing_pushes_her_through_a_wall(self):
        for where in ([0.0, 3.0], [4.5, 0.0], [-4.5, 0.0], [0.0, -4.0]):
            b = built(room([{"kind": "big", "pos": where}], {"big": {"radius": 9.0, "height": 2.0}}))
            for name, at in MARKS.items():
                x, y = b["_clear_of"](at)
                self.assertTrue(abs(x) <= 5.0 - 0.3 and -5.0 + 0.3 <= y <= 4.0 - 0.3, (where, name, x, y))

    def test_who_comes_in_from_outside_may_stand_there(self):
        self.assertEqual(built(room([], {}))["_clear_of"]((8.0, 0.0)), (8.0, 0.0))

    def test_outdoors_has_no_walls(self):
        b = built(room([{"kind": "big", "pos": [0.0, 3.0]}], {"big": {"radius": 9.0, "height": 2.0}}, indoor=False))
        self.assertLess(b["_clear_of"]((0.0, 0.0))[1], -6.0)


class EveryPlace(unittest.TestCase):
    def test_marks_of_the_ready_places_stay_in_the_room(self):
        for sid, rec in setgen.load_all().items():
            if not rec.get("ready") or not rec.get("indoor"):
                continue
            b = built(rec, sid)
            hw, hd = (float(v) / 2 for v in rec.get("room") or (14.0, 12.0))
            for name, at in (rec.get("marks") or {}).items():
                x, y = b["_clear_of"](at)
                if abs(at[0]) <= hw - 0.3 and -hd - 0.7 <= at[1] <= hd - 0.3:
                    self.assertTrue(abs(x) <= hw - 0.29 and -hd - 0.71 <= y <= hd - 0.29, (sid, name, x, y))

    def test_no_walk_leads_through_a_wall(self):
        """Round the furniture on the side where the room is (81 places had a detour behind a wall)."""
        for sid, rec in setgen.load_all().items():
            if not rec.get("ready") or not rec.get("indoor"):
                continue
            b = built(rec, sid)
            x0, x1, y0, y1 = b["ROOM"]
            spots = [b["_clear_of"](at) for at in rec["marks"].values()]
            for p in spots:
                for q in spots:
                    for x, y in b["_route"](p, q)[1:-1]:
                        self.assertTrue(x0 <= x <= x1 and y0 <= y <= y1, (sid, p, q, x, y))

    def test_a_made_bigger_train_keeps_the_platform_free(self):
        rec = setgen.load_all()["r_train_platform"]
        b = built(rec, "r_train_platform")
        self.assertLess(math.dist(b["_clear_of"](rec["marks"]["front"]), rec["marks"]["front"]), 0.1)


if __name__ == "__main__":
    unittest.main()
