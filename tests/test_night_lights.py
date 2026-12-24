"""Lamps light up at night (blender_lights.night_lamps) - the parts that don't need Blender."""
import contextlib
import io
import sys
import types
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pipeline"))
import blender_lights as BL  # noqa: E402

KEYS = {"day": 0, "sunset": 0, "night": 0, "dawn": 0, "stage": 0}


def node(kind):
    return types.SimpleNamespace(bl_idname=kind)


def obj(name, pos, glowing=True, kind="MESH"):
    nodes = [node("ShaderNodeEmission"), node("ShaderNodeOutputMaterial")]
    if not glowing:
        nodes.append(node("ShaderNodeBsdfDiffuse"))
    mat = types.SimpleNamespace(node_tree=types.SimpleNamespace(nodes=nodes))
    return types.SimpleNamespace(name=name, type=kind, material_slots=[types.SimpleNamespace(material=mat)],
                                 matrix_world=types.SimpleNamespace(translation=types.SimpleNamespace(
                                     x=pos[0], y=pos[1], z=pos[2])))


class NightLamps(unittest.TestCase):
    def test_levels_follow_the_light_in_force(self):
        shots = [{}, {"light": "night"}, {}, {"light": "stage"}, {"light": "day"}]
        self.assertEqual(BL.lamp_levels(shots, KEYS, None), [0.0, 1.0, 1.0, 0.0, 0.0])
        self.assertEqual(BL.lamp_levels([{}, {}], KEYS, "night"), [1.0, 1.0])       # a night set: on from the start
        self.assertEqual(BL.lamp_levels([{"light": "sunset"}], KEYS, "night"), [BL.LAMP_LEVEL["sunset"]])
        self.assertEqual(BL.lamp_levels([{"light": "stage"}], KEYS, "night"), [0.0])             # only where the place says
        self.assertEqual(BL.lamp_levels([{"light": "stage"}, {"light": "day"}], KEYS, "night", 1.0), [1.0, 0.0])

    def test_a_mysterys_windows_are_dark_by_lamp_light(self):
        keys, lamp = {**KEYS, "lamp": 0}, {"light": "lamp", "dark_windows": True}
        self.assertEqual(BL.dark_windows([lamp, {"dark_windows": True}], keys, "day"), [True, True])
        self.assertEqual(BL.dark_windows([{"light": "lamp"}, {"light": "night"}, {"light": "day"}], keys, "day"),
                         [False, True, False])                    # any other video's lamp (the Desk's twist): as before
        self.assertEqual(BL.dark_windows([{**lamp, "light": "day"}, {"dark_windows": True}], keys, "day"), [False, False])

    def test_a_places_own_stage_light(self):
        import ready_sets as RS
        own = BL.practicals(RS.recipe("r_theatre_stage"))
        self.assertNotEqual(own["stage"], BL.PRACTICALS["stage"])
        self.assertEqual([len(v) for v in own["stage"]], [6, 6])
        self.assertEqual({**own, "stage": BL.PRACTICALS["stage"]}, BL.PRACTICALS)
        for rec in (None, {}, *(RS.recipe(pid) for pid in RS.PLACES if pid != "r_theatre_stage")):         # nobody else's changes
            self.assertEqual(BL.practicals(rec), BL.PRACTICALS)

    def test_only_glowing_lamp_parts(self):
        objs = [obj("st_table_lamp__pink_2", (1, 1, 0.5)),
                obj("st_table_lamp__pink_0", (1, 1, 0.1), glowing=False),     # its base: lit, not a lamp
                obj("st_table_lamp__pink_3", (1.2, 1, 0.55)),                 # the same lamp's bulb: merged
                obj("screen", (0, 0, 1)),                                     # glowing, not a lamp
                obj("moon", (18, 60, 28)), obj("st_traffic_light_1", (3, 3, 2)),
                obj("lantern", (4, 0, 1)), obj("lamp", (5, 0, 1), kind="LIGHT")]
        self.assertEqual(BL.lamp_spots(objs), [(1, 1, 0.5), (4, 0, 1)])

    def test_nearest_lamps_first_and_capped(self):
        objs = [obj(f"candle_{i}", (i * 2.0, 0, 1)) for i in range(12)]
        spots = BL.lamp_spots(objs, near=(22.0, 0.0))
        self.assertEqual(len(spots), BL.MAX_LAMPS)
        self.assertEqual(spots[0][0], 22.0)


class DarkGlass(unittest.TestCase):
    """night_windows with stand-ins for Blender's objects."""
    def build(self, objs, shots, **rec):
        made, out = [], [o for o in objs]
        for o in objs:
            o.dimensions = types.SimpleNamespace(x=o.w, z=1.5)
            o.keys = {}
            o.hide_render = False
            o.keyframe_insert = lambda _p, frame, o=o: o.keys.update({frame: o.hide_render})

            def copy(o=o):
                n = types.SimpleNamespace(**{**vars(o), "keys": {}, "of": o,
                                             "material_slots": [types.SimpleNamespace(link="DATA", material=None)]})
                n.keyframe_insert = lambda _p, frame: n.keys.update({frame: n.hide_render})
                made.append(n)
                return n
            o.copy = copy
        ep = {"set_recipe": rec, "shots": shots,
              "cast": {"old_mirror": {"type": "thing", "def": {"stock": "standing_mirror"}}, "cup": {"type": "thing"}}}
        with contextlib.redirect_stdout(io.StringIO()):
            BL.night_windows(types.SimpleNamespace(
                EP=ep, SHOTS=shots, LIGHT_KEYS={**KEYS, "lamp": 0}, mat=lambda c, unlit=False: c,
                shot_info=[{"f0": 1 + 10 * i} for i in range(len(shots))],
                bpy=types.SimpleNamespace(data=types.SimpleNamespace(objects=out)),
                scene=types.SimpleNamespace(collection=types.SimpleNamespace(objects=types.SimpleNamespace(link=lambda o: None)))))
        return made

    def part(self, name, w, root, glowing=True):
        o = obj(name, (0, 0, 1), glowing)
        o.w, o.parent = w, types.SimpleNamespace(name=root)
        return o

    def mirror(self, root, name, end=""):
        return [self.part(f"{name}_0{end}", .6, root, glowing=False), self.part(f"{name}_1{end}", .5, root),
                self.part(f"{name}_2{end}", .1, root)]

    LAMP = [{"light": "lamp", "dark_windows": True}, {"light": "day"}]

    def test_two_mirrors_of_a_mystery(self):
        objs = self.mirror("prop_1", "st_standing_mirror") + self.mirror("prop_2", "st_standing_mirror", ".001")
        made = self.build(objs, self.LAMP)
        self.assertEqual({id(p.of) for p in made}, {id(o) for o in objs if o.name[-5:] != "_0" and "_0" not in o.name[-6:]})
        self.assertEqual([p.keys for p in made], [{1: False, 11: True}] * 4)           # dark glass and streak, then the day's
        self.assertEqual([o.keys for o in objs[:3]], [{}, {1: True, 11: False}, {1: True, 11: False}])
        self.assertEqual([p.material_slots[0].material for p in made], [BL.MIRROR_GLASS, BL.MIRROR_STREAK] * 2)

    def test_along_the_walls_and_in_the_cast(self):
        for objs in (self.mirror("around_standing_mirror_4", "around_standing_mirror_4"), self.mirror("cast_old_mirror", "old_mirror")):
            self.assertEqual(len(self.build(objs, self.LAMP)), 2, objs[0].name)

    def test_other_videos_and_other_mirrors(self):
        objs = self.mirror("prop_1", "st_standing_mirror")
        self.assertEqual(self.build(objs, [{"light": "night"}, {"light": "lamp"}]), [])        # (only method.dark sets dark_windows)
        self.assertEqual([o.keys for o in objs], [{}] * 3)
        for name in ("st_haunted_mirror", "st_vanity_mirror", "cup"):
            self.assertEqual(self.build(self.mirror("prop_1", name), self.LAMP), [], name)

    def test_a_night_place(self):
        both = lambda: self.mirror("prop_1", "st_standing_mirror") + [self.part("base_window_r0_1", 1, "prop_2")]      # noqa: E731
        self.assertEqual([p.of.parent.name for p in self.build(both(), self.LAMP, night=True)], ["prop_1"] * 2)      # its windows: drawn dark
        self.assertEqual(self.build(both(), [{"light": "night"}], night=True), [])
        self.assertEqual(len(self.build(both(), [{"light": "night", "dark_windows": True}], night=True)), 2)
        self.assertEqual(len(self.build(both(), self.LAMP)), 3)

    def test_what_stays_apart_along_the_walls(self):
        self.assertEqual(BL.dark_kinds({"case_file": {"kind": "mystery"}, "shots": [{}]}), ("window",))      # (not in the picture key)
        self.assertEqual(BL.dark_kinds({"shots": [{}, {"dark_windows": True}]}), ("window", "standing_mirror"))

    def test_a_mirror_under_another_name_in_a_made_set(self):
        props = {"old_mirror": {"stock": "standing_mirror"}, "round_mirror": {"stock": "mirror_round"}}
        self.assertEqual(len(self.build(self.mirror("prop_1", "old_mirror"), self.LAMP, custom_props=props)), 2)
        self.assertEqual(self.build(self.mirror("prop_1", "round_mirror"), self.LAMP, custom_props=props), [])


if __name__ == "__main__":
    unittest.main()
