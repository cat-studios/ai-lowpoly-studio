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


class Thing:
    """An object of a scene whose place goes by the frame: at(frame) -> (x, y, z)."""
    def __init__(self, scene, name, at, parent=None, **k):
        self.scene, self.name, self.at, self.parent, self.keys, self.delta_location = scene, name, at, parent, {}, V((0, 0, 0))
        self.__dict__.update(k)

    evaluated_get = lambda self, now: self
    matrix_world = property(lambda self: types.SimpleNamespace(translation=V(self.at(self.scene.frame_current)) + self.delta_location, to_scale=lambda: V((1, 1, 1))))

    def keyframe_insert(self, path, frame):
        self.keys[frame] = V(getattr(self, path))


class Lift(unittest.TestCase):
    """blender_hems.lift on two people without skeletons, hips at 1.1 m: their hems are at 0.8 m."""
    N = 10

    def film(self, cams, her=lambda f: 0.0, other=None):
        """cams = [(height, what it looks at: "her", "other" or a height of its own, has keys)], a shot each -> {frame: (x, y, z)} after lift, the cameras."""
        scene = types.SimpleNamespace(frame_current=1, objects=[Thing(None, "floor", None, type="MESH", hide_viewport=False)])
        scene.frame_set = lambda f: setattr(scene, "frame_current", f)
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
            cam = Thing(scene, f"cam{k}", None, constraints=[types.SimpleNamespace(target=what)], data=types.SimpleNamespace(lens=28), location=None, animation_data=keyed)
            shots.append((cam, k * self.N + 1, (k + 1) * self.N))
            pos.update({f: V((ups[aim][0] if isinstance(aim, str) else 0.65, -4.4, z)) for f in range(shots[-1][1], shots[-1][2] + 1)})
        B = types.SimpleNamespace(scene=scene, TRACKS=people, CAST_TRACKS={}, SHOT_CAMS=shots, CAM_POS=pos, MAP_BVH=None,
                                  empty=lambda name, parent, at: Thing(scene, name, lambda f: at, location=V(at)),
                                  bpy=types.SimpleNamespace(context=types.SimpleNamespace(evaluated_depsgraph_get=lambda: None)))
        with mock.patch.dict(sys.modules, {"blender_cast": types.SimpleNamespace(SILENT={}), "mathutils": types.SimpleNamespace(Vector=V)}), \
                mock.patch("builtins.print") as said:
            H.lift(B)
        self.assertEqual((scene.frame_current, scene.objects[0].hide_viewport), (1, False))
        self.assertNotIn("STILL", str(said.mock_calls))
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
