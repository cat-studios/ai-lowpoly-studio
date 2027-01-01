"""No camera looks up a skirt: blender_hems' limit, and the studio's own cameras against it (no Blender).
python -m unittest discover tests"""
import ast
import math
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
import blender_hems as H  # noqa: E402

SRC = (ROOT / "pipeline" / "blender_build.py").read_text(encoding="utf-8")
CAMS = next(ast.literal_eval(n.value) for n in ast.parse(SRC).body if isinstance(n, ast.Assign) and ast.unparse(n.targets[0]) == "CAMS")
SCALES = (0.6, 0.72, 0.9, 1.0, 1.3)       # the base models' own, then others: small and tall guests, models in metres


def up(at, hem):
    """Degrees a camera at `at` looks up at a hem that stands out NEAR towards it."""
    return math.degrees(math.atan2(hem[2] - at[2], max(0.05, math.hypot(at[0] - hem[0], at[1] - hem[1]) - H.NEAR)))


def too_steep(cams):
    return {(c, s) for c, (off, _, _) in cams.items() for s in SCALES if up([x * s for x in off], (0, 0, H.HIGHEST * s)) > H.TILT_DEG}


class Limit(unittest.TestCase):
    def test_no_camera_looks_up_at_the_hem_of_somebody_standing(self):
        self.assertEqual(too_steep(CAMS), set())

    def test_the_cameras_before_did(self):
        was = {"low": ((0.8, -2.8, 0.35), "head", 22), "worm": ((0.35, -3.2, 0.4), "head", 26)}
        self.assertEqual(too_steep(was), {(c, s) for c in was for s in SCALES})

    def test_low_cameras_are_still_low(self):
        for c in ("low", "worm"):
            self.assertLess(CAMS[c][0][2], 0.8)            # below her hem, far below her face

    def test_least_is_exactly_the_limit(self):
        for x, y in ((0.8, -2.8), (0, 1.5), (4, 3)):
            at = [x, y, 0]
            at[2] = H.least(at, (0.3, 0.1, 0.9))
            self.assertAlmostEqual(up(at, (0.3, 0.1, 0.9)), H.TILT_DEG)


class Floor(unittest.TestCase):
    HEM = (0.0, 0.0, 0.8)

    def test_one_height_for_the_whole_shot(self):
        path = [(0, -2.7 + k * 0.1, 0.3) for k in range(9)]
        low = H.floor(path, [[self.HEM]] * 9, [1.4] * 9)
        self.assertEqual(len(set(low)), 1)
        self.assertAlmostEqual(max(up((*p[:2], z), self.HEM) for p, z in zip(path, low)), H.TILT_DEG)      # as little as needed: the nearest frame

    def test_the_highest_hem_counts(self):
        path, other = [(0, -2, 0.3)], (0.8, 0, 1.0)
        self.assertEqual(H.floor(path, [[self.HEM, other]], [1.4]), H.floor(path, [[other]], [1.4]))

    def test_never_above_what_it_looks_at(self):
        path = [(0, -2, 0.3)] * 3
        low = H.floor(path, [[self.HEM], [self.HEM], [(0, 0, 0.1)]], [1.4, 1.0, 0.2])     # she falls: it goes down with her
        self.assertEqual(low, [H.least(path[0], self.HEM)] * 2 + [0.2])

    def test_over_what_it_looks_at_for_somebody_who_floats(self):
        path, up_there = [(0, -2, 0.3)] * 3, (0.8, 0, 3.0)
        want = H.least(path[0], up_there)
        self.assertGreater(want, 2)
        self.assertEqual(H.floor(path, [[self.HEM, up_there]] * 3, [1.0] * 3), [want] * 3)
        self.assertEqual(H.floor(path, [[self.HEM], [self.HEM], [up_there]], [1.4, 1.0, 0.2]), [want] * 3)      # she falls, the other floats

    def test_it_goes_down_without_a_jolt_and_nowhere_lower(self):
        was = [1.06] * 12 + [0.9] * 12
        now = H.calm(was, 4)
        self.assertTrue(all(b >= a - 1e-9 for a, b in zip(was, now)))
        self.assertLess(max(a - b for a, b in zip(now, now[1:])), 0.02)
        self.assertEqual((now[0], round(now[-1], 9)), (1.06, 0.9))
        self.assertIs(H.calm([1.0] * 5, 4)[0], 1.0)

    def test_nobody_in_the_picture(self):
        self.assertEqual(H.floor([(0, -2, 0.3)], [[]], [1.4]), [-math.inf])


class V(list):
    """Just enough of mathutils.Vector for blender_hems.lift."""
    x, y, z = (property(lambda s, i=i: s[i], lambda s, v, i=i: s.__setitem__(i, v)) for i in range(3))
    xy = property(lambda s: V(s[:2]), lambda s, v: s.__setitem__(slice(0, 2), v))
    copy = lambda s: V(s)
    __add__ = lambda a, b: V(p + q for p, q in zip(a, b))
    __sub__ = lambda a, b: V(p - q for p, q in zip(a, b))
    __mul__ = lambda s, k: V(p * k for p in s)
    length = property(lambda s: math.hypot(*s))
    angle = lambda a, b: math.acos(max(-1.0, min(1.0, H._dot(a, b) / a.length / b.length)))


class Thing:
    """An object of a scene whose place goes by the frame: at(frame) -> (x, y, z)."""
    def __init__(self, scene, name, at, parent=None, **k):
        self.scene, self.name, self.at, self.parent, self.keys, self.delta_location = scene, name, at, parent, {}, V((0, 0, 0))
        self.__dict__.update(k)

    evaluated_get = lambda self, now: self
    matrix_world = property(lambda self: types.SimpleNamespace(translation=V(self.at(self.scene.frame_current)) + self.delta_location, to_scale=lambda: V((1, 1, 1))))

    def keyframe_insert(self, path, frame):
        self.keys[frame] = V(getattr(self, path))


def skirt(lean=0.0, high=0.8, wide=0.2):
    """The edge of a skirt round (0, 0), counted round as seen from above; leaning back shows what's under it to somebody in front (-y)."""
    ring = [(wide * math.cos(a), wide * math.sin(a), 0.0) for a in (k * math.tau / 24 for k in range(24))]
    return [(x, y * math.cos(lean), high - y * math.sin(lean)) for x, y, _ in ring]


class Under(unittest.TestCase):
    """What a straight look reaches under a skirt (a thigh at 0.83 m, its edge at 0.8)."""
    THIGH = (0.05, -0.05, 0.83)

    def enters(self, lens, point=THIGH, **k):
        hole = H.opening(skirt(**k))
        return H.below(lens, hole) and H.enters(lens, point, hole)

    def test_from_below_the_edge(self):
        for y in (-2, 2):
            self.assertTrue(self.enters((0.1, y, 0.2)))
        self.assertFalse(self.enters((0, -2, 0.85)))                      # from further up than the edge
        self.assertFalse(self.enters((0, -2, 0.6), (0.05, -0.05, 0.75)))      # a leg below it
        self.assertFalse(self.enters((0, -2, 0.79), self.THIGH))            # so flat that the cloth in front is in the way

    def test_eight_degrees_do_not_say_it_all(self):
        lens = (0, -2, 1.0)                                                # a jump: the camera is over the edge, she leans back
        self.assertLess(up(lens, (0, 0, 0.8)), H.TILT_DEG)
        self.assertFalse(self.enters(lens))
        self.assertTrue(self.enters(lens, (0, 0.06, 0.88), lean=0.7))

    def test_what_is_in_the_picture(self):
        inside = lambda p, edges=(-0.3, 0.3, -0.5, 0.5): all(H._dot(n, p) >= far for n, far in H.picture((0, -2, 1), (0, 2, 0), edges))        # noqa: E731
        for p, there in (((0, 0, 1), True), ((0.59, 0, 1), True), ((0.61, 0, 1), False), ((0, 0, 1.99), True), ((0, 0, 2.01), False), ((0, -3, 1), False)):
            self.assertEqual(inside(p), there, p)
        self.assertFalse(inside((0, 0, 1.9), (-0.3, 0.3, -0.9, 0.1)))         # a lens that is shifted down

    def test_the_smallest_change_first(self):
        ways = H.ways_out(1.0)
        self.assertEqual(ways[0], (0.0, 0.0, 1.0, False))
        self.assertEqual([w for w in ways if w[1:] == (0.0, 1.0, False)][-1][0], 1.0)
        self.assertLess(ways.index((0.4, 0.0, 1.0, False)), ways.index((0.0, 0.5, 1.0, False)))
        self.assertLess(max(abs(w[1]) for w in ways), math.radians(30))       # never round to her side or her back


class Lift(unittest.TestCase):
    """blender_hems.lift on two people without skeletons, hips at 1.1 m: their hems are at 0.8 m."""
    N = 10

    def film(self, cams, her=lambda f: 0.0, other=None, wall=None, still=False):
        """cams = [(height, what it looks at: "her", "other" or a height of its own, has keys)], a shot each -> {frame: (x, y, z)} after lift, the cameras.
        wall(lens) = does something hide everybody from there; still = the log has to say STILL."""
        scene = types.SimpleNamespace(frame_current=1, objects=[Thing(None, "floor", None, type="MESH", hide_viewport=False)])
        scene.frame_set = lambda f: setattr(scene, "frame_current", f)
        scene.ray_cast = lambda now, p, way: (bool(wall and wall(p)), p, None, 0, types.SimpleNamespace(parent=None))
        ups, roots, people = {"her": (0.0, her), "other": (1.3, other)}, {}, {}
        frames = range(1, self.N * len(cams) + 1)
        for who, (x, rises) in ups.items():
            if rises:
                roots[who] = Thing(scene, who, lambda f, x=x, rises=rises: (x, 0, rises(f)))
                body = Thing(scene, "body", lambda f, x=x, rises=rises: (x, 0, rises(f) + 0.8 / H.LOWER), roots[who])
                people[who] = {"rig": types.SimpleNamespace(aim_body=body), "loc": {f: V((x, 0, rises(f))) for f in frames}}
        shots, pos = [], {}
        for k, (z, aim, keyed) in enumerate(cams):
            what = Thing(scene, "both0", lambda f, aim=aim: (0.65, 0, aim)) if not isinstance(aim, str) else \
                Thing(scene, "aim_head", lambda f, x=ups[aim][0], rises=ups[aim][1]: (x, 0, rises(f) + 1.4), roots[aim])
            cam = Thing(scene, f"cam{k}", None, constraints=[types.SimpleNamespace(target=what, type="TRACK_TO")], data=types.SimpleNamespace(lens=28, shift_y=0.0), location=None, animation_data=keyed)
            shots.append((cam, k * self.N + 1, (k + 1) * self.N))
            pos.update({f: V((ups[aim][0] if isinstance(aim, str) else 0.65, -4.4, z)) for f in range(shots[-1][1], shots[-1][2] + 1)})
        B = types.SimpleNamespace(scene=scene, TRACKS=people, CAST_TRACKS={}, SHOT_CAMS=shots, CAM_POS=pos, MAP_BVH=None,
                                  empty=lambda name, parent, at: Thing(scene, name, lambda f: at, location=V(at)), _view_blocked=lambda *a: False,
                                  bpy=types.SimpleNamespace(context=types.SimpleNamespace(evaluated_depsgraph_get=lambda: None)))
        with mock.patch.dict(sys.modules, {"blender_cast": types.SimpleNamespace(SILENT={}), "mathutils": types.SimpleNamespace(Vector=V)}), \
                mock.patch("builtins.print") as said:
            H.lift(B)
        self.assertEqual((scene.frame_current, scene.objects[0].hide_viewport), (1, False))
        (self.assertIn if still else self.assertNotIn)("STILL", str(said.mock_calls))
        for f, p in pos.items():
            for who, t in people.items():
                if t["loc"][f][2] > 5:
                    continue
                self.assertLessEqual(up(p, (*t["loc"][f][:2], t["loc"][f][2] + 0.8)), H.TILT_DEG + 1e-6, (f, who))
        return pos, [c for c, _, _ in shots]

    def test_a_low_camera_goes_up_and_a_high_one_stays(self):
        pos, cams = self.film([(0.1, "her", False), (0.1, "her", True), (1.0, "her", False)])
        self.assertAlmostEqual(pos[1][2], H.least((0, -4.4), (0, 0, 0.8)))
        self.assertEqual((cams[0].location, cams[0].keys), (pos[1], {}))
        self.assertEqual(cams[1].keys, {f: pos[f] for f in range(11, 21)})              # it had keys: they have to go along
        self.assertEqual((pos[25], cams[2].location), ([0, -4.4, 1.0], None))

    def test_somebody_floats_beside_the_one_who_talks(self):
        pos, cams = self.film([(1.7, 1.0, False), (1.4, "other", False)], her=lambda f: 2.2, other=lambda f: 0.0)
        for cam, f in zip(cams, (1, 11)):                                 # a two-shot, and one that had only the other one in its middle
            self.assertGreater(pos[f][2], 2.2)
            aim = cam.constraints[0].target
            self.assertTrue(aim.name.startswith("both"))
            self.assertGreater(aim.delta_location.z, 0.5)                 # it looks between them now
            half = math.atan(18 / 28)
            look = math.atan2(aim.matrix_world.translation.z - pos[f][2], 4.4)
            for z in (1.1, 2.2 + 1.9):                                    # hips of one, top of the other's head
                self.assertLess(abs(math.atan2(z - pos[f][2], 4.4) - look), half)

    def test_somebody_out_of_the_picture_changes_nothing(self):
        cam, look = (0, -2, 1.4), (0, 0, 1.4)
        for x, feet, there in ((0.5, 0.0, True), (0.5, 7.0, False), (30, 0.0, False)):                  # beside it, far over it, far beside it
            self.assertEqual(H.pictured((x, 0, feet + 1.7, feet + 1.1), feet, cam, look, 35), there, (x, feet))
        self.assertTrue(H.pictured((0.5, 0, 8.7, 8.1), 7.0, cam, look, 35, several=True))
        up_there = (1.3, 0.2, 3.9, 3.2)                                     # a camera that looks up sees more of both sides up there
        self.assertEqual([H.pictured(up_there, 2.2, (0.6, -2, 0.55), (0, 0, z), 26) for z in (0.55, 1.5)], [False, True])
        pos, cams = self.film([(1.4, "other", False)], her=lambda f: 7.0, other=lambda f: 0.0)
        self.assertEqual((pos[1], cams[0].location), ([1.3, -4.4, 1.4], None))

    def wearing(self, cams, **k):
        """Somebody in a skirt (pretend bones and rays, the real sum): in frames 4 to 6 she leans back, and the camera at 1 m sees up it."""
        thigh, asked = (0.0, 0.06, 0.88), []

        class Now:
            def __init__(self, ring):
                self.hole = H.opening(ring)

            def seen(self, lens, inside=None, rough=1):
                asked.append(tuple(lens))
                return [V(thigh)] if H.below(lens, self.hole) and all(H._dot(n, thigh) >= far for n, far in inside) and H.enters(lens, thigh, self.hole) else []

        class Wearer:
            def __init__(self, track):
                self.loc, self.rig, self.under = track["loc"], types.SimpleNamespace(arm=None, pb={"hips": types.SimpleNamespace(name="hips"), "head": None}, aim_body=track["rig"].aim_body), None
                self.rig.arm = types.SimpleNamespace(name="arm", evaluated_get=lambda now: self.ring())
                self.edge, self.scene = types.SimpleNamespace(bones=["hips"], ring=range(24)), track["rig"].aim_body.scene
            face = lambda self, scene, kept=None: (V((0, 0, 1.4)), V((0, -1, 0)))
            ring = lambda self: skirt(0.7 if self.scene.frame_current in (4, 5, 6) else 0.0)

            def now(self, scene):
                return [(*p, 0.0) for p in self.ring()], (0, 0, 1.6, 1.0), 0.8, 1.0, 0.0, H.ROOM, self.ring()
        with mock.patch.object(H, "Person", Wearer), mock.patch.object(H, "Under", lambda *a: types.SimpleNamespace(now=Now)), \
                mock.patch.object(H, "look_under", return_value=["something"]):
            return *self.film(cams, **k), thigh, asked

    def test_it_leaves_no_look_under_a_skirt(self):
        pos, cams, thigh, asked = self.wearing([(1.15, "her", False), (2.6, "her", False)])
        self.assertGreater(pos[5][2], 1.15)
        self.assertEqual({tuple(pos[f]) for f in range(1, 11)}, {tuple(pos[5])})                       # one height for the whole shot
        self.assertFalse(H.below(pos[5], H.opening(skirt(0.7))) and H.enters(pos[5], thigh, H.opening(skirt(0.7))))
        self.assertEqual((pos[15], cams[1].location), ([0, -4.4, 2.6], None))                          # the other one never could
        self.assertTrue(all(p[2] < 2.6 for p in asked))                                                # and nobody looked at it with rays

    def test_nobody_is_hidden_or_turned_away_for_it(self):
        pos, cams, *_ = self.wearing([(1.15, "her", False)], wall=lambda p: p[2] > 1.16 or abs(p[0]) > 0.1 or p[1] > -4.3, still=True)
        self.assertEqual((pos[5], cams[0].location), ([0, -4.4, 1.15], None))                            # no better place: it stays, and the log says so
        pos, *_ = self.wearing([(1.15, "her", False)], wall=lambda p: p[2] > 1.16 and abs(p[0]) < 0.1)
        self.assertLess(abs(math.atan2(pos[5][0], -pos[5][1])), H.FACING)                               # round the post, her face still to the lens
        self.assertGreater(abs(pos[5][0]), 0.1)

    def test_it_goes_down_with_a_fall(self):
        pos, cams = self.film([(0.1, "her", False)], her=lambda f: 0.0 if f < 6 else -1.2)
        self.assertAlmostEqual(pos[5][2], H.least((0, -4.4), (0, 0, 0.8)))
        self.assertLess(pos[10][2], pos[5][2])
        self.assertEqual(set(cams[0].keys), set(range(1, 11)))


class InTheBuild(unittest.TestCase):
    def test_after_the_last_camera_and_before_what_goes_by_it(self):
        self.assertEqual(SRC.count("blender_hems.lift("), 1)
        self.assertLess(SRC.rindex("SHOT_CAMS.append("), SRC.index("blender_hems.lift("))
        self.assertLess(SRC.index("blender_hems.lift("), SRC.index("blender_fx.build("))


if __name__ == "__main__":
    unittest.main()
