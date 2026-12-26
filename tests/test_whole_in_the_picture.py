"""Ten method videos (2026-12-25): a guest who talks was half a body at the frame's edge, and a house's cutaway was black (it
stood over the desk lamp that follows her) and filmed as a door. The parts that don't need Blender."""
import ast
import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
sys.path.insert(0, str(ROOT / "tests"))
import blender_lights as BL  # noqa: E402
from test_co_star_enters import Vec, blender  # noqa: E402


class Lamp(unittest.TestCase):
    HOUSE, MUG = {"r": 2.2, "h": 2.25}, {"r": 0.1, "h": 0.2}

    def test_in_front_of_a_house_and_as_much_brighter(self):
        for _kind, _col, watts, off, _cone in BL.PRACTICALS["lamp"]:
            at, power = BL.clear_of(off, watts, self.HOUSE)
            far = math.hypot(*at[:2])
            self.assertGreater(far, self.HOUSE["r"])                      # not inside it
            self.assertLess(at[1], 0)                                      # on the camera's side
            self.assertEqual(at[0] > 0, off[0] > 0)
            self.assertAlmostEqual(power / far ** 2, watts / math.hypot(*off[:2]) ** 2)

    def test_small_things_and_high_lights_stay_as_they_were(self):
        self.assertTrue(all(BL.clear_of(x[3], x[2], self.MUG) is None for x in BL.PRACTICALS["lamp"]))
        self.assertIsNone(BL.clear_of(BL.PRACTICALS["stage"][0][3], 1600.0, self.HOUSE))


class Frame(unittest.TestCase):
    HER, OFF = Vec((0, 0, 0)), Vec((0, -3, 1.35))

    def setUp(self):
        self.b = blender({"camera": "medium"})

    def test_half_a_body_at_the_edge(self):
        cut = lambda x, **k: self.b["cut_off"](Vec((x, -0.3, 0)), self.HER, self.OFF, 30, **k)      # noqa: E731
        self.assertTrue(cut(-0.95))                                        # Mom, in the telescope video
        self.assertFalse(cut(0.4))
        self.assertFalse(cut(3.0))                                         # not in the picture at all
        self.assertTrue(cut(1.35, turns=(0.0, 0.3, -0.3)))                 # an orbit comes round to them

    def test_framed_together_nobody_is_cut(self):
        mom = Vec((-0.95, -0.3, 0))
        mid, off = self.b["frame_all"](self.OFF, 30, [self.HER, mom])
        for q in (self.HER, mom):
            self.assertFalse(self.b["cut_off"](q, mid, off, 30))

    def test_a_third_one_is_taken_in_or_left_out(self):
        clerk, mom, far = Vec((-1.2, -0.3, 0)), Vec((1.0, 0.2, 0)), Vec((6.0, 0, 0))      # the clerk comes on, Mom stands there
        view = lambda ps: self.b["frame_all"](self.OFF, 30, ps)      # noqa: E731
        pts = self.b["whole_too"]([self.HER, clerk], [clerk, mom, far], view, 30)
        self.assertTrue(self.b["cut_off"](mom, *view([self.HER, clerk]), 30))
        self.assertEqual(pts, [self.HER, clerk, mom])
        self.assertFalse(any(self.b["cut_off"](q, *view(pts), 30) for q in pts))

    def test_a_guest_in_a_side_shot_in_a_room(self):
        b, off, mom = self.b, Vec((5, -1.5, 1.6)), Vec((1.43, 0.35, 0))
        seen = lambda ps: (lambda mid, o: (mid, b["off_walls"](mid, o)))(*(b["frame_all"](off, 30, ps) if len(ps) > 1 else (ps[0], off)))      # noqa: E731
        self.assertEqual(b["whole_too"]([self.HER], [mom], seen, 30), [self.HER])          # out of doors she's not at the edge
        b["ROOM_HW"] = 5.0                                                                 # the wall holds the camera nearer
        self.assertTrue(b["cut_off"](mom, *seen([self.HER]), 30))
        pts = b["whole_too"]([self.HER], [mom], seen, 30)
        self.assertEqual(pts, [self.HER, mom])
        self.assertFalse(any(b["cut_off"](q, *seen(pts), 30) for q in pts))
        self.assertLess(b["roomy_side"](Vec((2.6, 0, 0)), off).x, 0)                       # by the right wall: from the left
        self.assertEqual(b["roomy_side"](self.HER, off), off)

    def side_shot(self, room, mom):
        """blender_build's own branch for a side shot with a guest near her -> where the camera looks, its offset."""
        tree = ast.parse((ROOT / "pipeline" / "blender_build.py").read_text(encoding="utf-8"))
        branch = next(n for n in ast.walk(tree) if isinstance(n, ast.If) and "(*ENTER_CAMS, 'side')" in ast.unparse(n.test))
        b = self.b
        b.update(ROOM_HW=room, near=[mom], both=False, name="side", shot={}, loc_of={0: self.HER}, f0=0, f1=0, si=0, lens=30,
                 center=self.HER, off=Vec((5, -1.5, 1.6)), flat=lambda q: q, empty=lambda *a: a)
        self.assertTrue(eval(ast.unparse(branch.test), b))
        exec(compile(ast.Module(branch.body, []), "blender_build", "exec"), b)
        return b["center"], b["off_walls"](b["center"], b["roomy_side"](b["center"], b["off"]))

    def test_a_side_shot_takes_the_guest_in_where_there_is_room(self):
        mom = Vec((1.43, 0.35, 0))
        for q in (self.HER, mom):
            self.assertFalse(self.b["cut_off"](q, *self.side_shot(5.0, mom), 30))
        for mom in (Vec((-1.43, -0.3, 0)), Vec((1.1, -0.6, 0))):              # a 7 m room is too narrow for two: she stays whole
            self.assertFalse(self.b["cut_off"](self.HER, *self.side_shot(3.5, mom), 30))

    def beside(self, center, off, room=5.0, speaks="main", mom=Vec((-1.12, 0.5, 0)), yaw=0.75, blocked=lambda *a: False, bob=None, **shot):
        """blender_build's own last step for a side shot, she at (0, 0) and Mom beside her -> (looks at, offset)."""
        tree = ast.parse((ROOT / "pipeline" / "blender_build.py").read_text(encoding="utf-8"))
        step = next(n for n in tree.body if isinstance(n, ast.For) and "cam_spans" in ast.unparse(n.iter))
        step = next(n for n in step.body if isinstance(n, ast.If) and "turned_apart" in ast.unparse(n))
        her, guest = {"loc": {0: self.HER}, "yaw": {0: 0.0}}, {"loc": {0: mom}, "yaw": {0: yaw}}
        b, sp = self.b, her if speaks == "main" else guest
        third = {"bob": {"loc": {0: bob}, "yaw": {0: 0.0}}} if bob else {}
        b.update(ROOM_HW=room, MAP_BVH=None, TRACKS={"main": her}, CAST_TRACKS={"mom": guest, **third}, SP=sp, guest=sp is guest, name="side",
                 cut=None, both=False, fell=None, shot=shot, move_=shot.get("move", "static"), sweep={}, loc_of=sp["loc"], f0=0, f1=0, si=0,
                 lens=30, center=center, off=off, seat_front=[], IN_SHOT=[], _view_blocked=blocked,
                 flat=lambda q: Vec((q.x, q.y, 0)), empty=lambda *a: a)
        exec(compile(ast.Module([step], []), "blender_build", "exec"), b)
        return b["center"], b["off"]

    def both_seen(self, mid, off, mom):
        self.assertFalse(self.b["hides"]([self.HER, mom], mid, off, 0.7))
        self.assertFalse(any(self.b["cut_off"](q, mid, off, 30) for q in (self.HER, mom)))
        self.assertLess((mid + off).y, 0)                                          # their faces, not their backs

    def test_side_by_side_nobody_hides_behind_the_other(self):
        was = self.HER, Vec((3.4, -1.08, 1.15))                                    # a bakery: Mom right behind her
        for mom, off in ((Vec((-1.12, 0.5, 0)), was[1]), (Vec((1.12, 0.5, 0)), Vec((-3.4, -1.08, 1.15)))):
            yaw = 0.75 if mom.x < 0 else -0.75
            self.assertTrue(self.b["hides"]([self.HER, mom], self.HER, off))
            for shot in ({}, {"move": "orbit"}):
                self.both_seen(*self.beside(self.HER, off, mom=mom, yaw=yaw, **shot), mom)
        mom = Vec((-1.12, 0.5, 0))
        self.both_seen(*self.beside(mom, Vec((4.52, 2.01, 1.6)), speaks="mom", yaw=0.29), mom)       # Mom speaks: it stood behind her
        left = lambda cam, *a: cam.x > -1      # noqa: E731                        # furniture on this side: from the other one
        mid, off = self.beside(*was, blocked=left)
        self.assertLess((mid + off).x, -1)
        self.both_seen(mid, off, mom)
        self.assertEqual(self.beside(*was, blocked=lambda *a: True), was)          # no better place: as it was

    def test_of_three_nobody_is_hidden(self):
        mom, bob = Vec((-1.12, 0.5, 0)), Vec((-0.4, 1.45, 0))                       # a forest: never all 0.75 m apart
        for center, off, who in ((self.HER, Vec((3.6, -1.08, 1.15)), "main"), (mom, Vec((4.3, -1.3, 1.15)), "mom")):
            self.assertTrue(self.b["hides"]([self.HER, mom, bob], center, off))
            mid, new = self.beside(center, off, mom=mom, speaks=who, bob=bob, room=0)
            self.assertFalse(self.b["hides"]([self.HER, mom, bob], mid, new))

    def test_a_side_shot_that_was_fine_does_not_move(self):
        fine = Vec((0.56, 0.25, 0)), Vec((2.93, -0.79, 1.15))                      # the kitchen: Mom nearer the camera, beside her
        self.assertEqual(self.beside(*fine, mom=Vec((1.12, 0.5, 0)), yaw=-0.75, move="orbit"), fine)
        alone = self.HER, Vec((3.4, -1.08, 1.15))
        self.assertEqual(self.beside(*alone, mom=Vec((-6.0, 1.9, 0))), alone)      # Mom far behind her
        self.assertEqual(self.beside(*alone, mom=Vec((-0.35, 0.1, 0))), alone)     # a hug

    def test_a_fixed_aim_only_for_who_stays_put(self):
        still = lambda *at: self.b["keeps_still"](dict(enumerate(map(Vec, at))), 0, len(at) - 1)      # noqa: E731
        self.assertTrue(still((1, 1, 0), (1.05, 1, 0.1), (1, 1, 0)))
        self.assertFalse(still((0, 0, 0.8), (0, 0, 0.8)))                          # she floats
        self.assertFalse(still((0, 0, 0), (0, 0, 0.4), (0, 0, 0)))                 # jumps, back on the floor at both ends
        self.assertFalse(still((0, 0, 0), (1.2, 0, 0)))                            # walks


if __name__ == "__main__":
    unittest.main()
