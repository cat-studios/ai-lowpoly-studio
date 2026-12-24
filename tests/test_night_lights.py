"""Lamps light up at night (blender_lights.night_lamps) - the parts that don't need Blender."""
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


if __name__ == "__main__":
    unittest.main()
