"""Clothes that hang: gravity on skirt panels (blender_springs.hang) - off a leg, never through it, and held by a seat."""
import ast
import math
import unittest
from pathlib import Path

SRC = (Path(__file__).resolve().parent.parent / "pipeline" / "blender_springs.py").read_text(encoding="utf-8")


class V(tuple):
    """As much of a Blender Vector as `hang` uses."""
    def __new__(cls, xyz):
        return super().__new__(cls, xyz)

    z = property(lambda self: self[2])

    def __sub__(self, o):
        return V(a - b for a, b in zip(self, o))

    def dot(self, o):
        return sum(a * b for a, b in zip(self, o))


ns = {"Vector": V, "math": math}
for node in ast.parse(SRC).body:
    if isinstance(node, ast.FunctionDef) and node.name in ("hang", "on_lap") or isinstance(node, ast.Assign) and node.targets[0].id in ("PUFF", "SEATED", "LAP"):
        exec(ast.get_source_segment(SRC, node), ns)
hang = ns["hang"]


def leg(deg):
    """A thigh lifted forward (she faces -y): where its cloth points, and which way is out for the front and back panel."""
    a = math.radians(deg)
    return V((0, -math.sin(a), -math.cos(a))), V((0, -math.cos(a), math.sin(a))), V((0, math.cos(a), -math.sin(a)))


class Hang(unittest.TestCase):
    def test_a_lifted_thigh_carries_the_front_while_the_back_drops(self):
        d, front, back = leg(50)
        self.assertEqual(hang(d, front, 0, 0), 0)
        self.assertEqual(hang(d, back, 0, 0), 1)

    def test_a_leg_swung_back_is_the_other_way_round(self):
        d, front, back = leg(-30)
        self.assertGreater(hang(d, front, 0, 0), 0.9)
        self.assertEqual(hang(d, back, 0, 0), 0)

    def test_the_seat_holds_the_back(self):
        d, front, back = leg(85)
        self.assertEqual(hang(d, back, 0, 1), 0)
        self.assertEqual(hang(d, front, 0, 1), 0)

    def test_sitting_down_has_no_jump(self):
        d, _, back = leg(55)
        steps = [hang(d, back, 0, k / 10) for k in range(11)]
        self.assertLess(max(a - b for a, b in zip(steps, steps[1:])), 0.11)

    def test_a_panel_on_top_of_a_leg_isnt_pulled_through_it(self):
        self.assertEqual(hang(V((0, -1, 0)), V((0, 0, 1)), 1, 0), 0)      # she lies on her side

    def test_the_front_lies_down_on_a_lap_and_no_step_does_it(self):
        lap = [ns["on_lap"](math.sin(math.radians(a))) for a in range(91)]
        self.assertEqual((lap[35], lap[65], lap[83]), (0, 1, 1))          # a big step, somebody in a deep seat, on a chair
        self.assertLess(max(b - a for a, b in zip(lap, lap[1:])), 0.05)     # no jump on the way down

    def test_the_puff_keeps_the_hem_down(self):
        self.assertLessEqual(1 - math.cos(ns["PUFF"][3]), 0.1)            # a hem rises a tenth of the skirt's length at most


class BonesAreHeldAfterwards(unittest.TestCase):
    """loosen goes through edit mode: a bone taken before it points at freed memory (cameras looked at her feet, now and then, 2027-01-01)."""
    def test_it_comes_before_the_first_bone(self):
        src = (Path(__file__).resolve().parent.parent / "pipeline" / "blender_build.py").read_text(encoding="utf-8")
        init = src[src.index("class VRoidRig"):]
        init = init[init.index("def __init__"):init.index("self.springs = ")]
        self.assertLess(init.index("blender_springs.loosen(self.arm)"), min(init.index(x) for x in (".data.bones", ".pose.bones", "head_local")))
        self.assertNotIn("loosen(", SRC[SRC.index("class Springs"):])


if __name__ == "__main__":
    unittest.main()
