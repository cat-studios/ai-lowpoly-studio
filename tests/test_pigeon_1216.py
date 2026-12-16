"""The pigeon and POV test videos (2026-12-16): captions over each other, a bird that flew in from the other side, its
size, pointing over its head.  python -m unittest discover tests"""
import ast
import importlib.util
import math
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
import propgen  # noqa: E402
import run_episode as R  # noqa: E402
import settings as S  # noqa: E402


class Vec(tuple):
    """Just enough of mathutils.Vector."""
    def __new__(cls, v=(0.0, 0.0, 0.0)):
        return tuple.__new__(cls, v)
    x, y, z = (property(lambda s, i=i: s[i]) for i in range(3))
    length = property(lambda s: math.sqrt(sum(p * p for p in s)))
    length_squared = property(lambda s: sum(p * p for p in s))
    __add__ = lambda a, b: Vec(p + q for p, q in zip(a, b))
    __sub__ = lambda a, b: Vec(p - q for p, q in zip(a, b))
    __mul__ = lambda a, k: Vec(p * k for p in a)
    dot = lambda a, b: sum(p * q for p, q in zip(a, b))


def blender_cast():
    with mock.patch.dict(sys.modules, {"mathutils": NS(Vector=Vec)}):
        spec = importlib.util.spec_from_file_location("blender_cast_test", ROOT / "pipeline" / "blender_cast.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    return mod


BC = blender_cast()
PIGEON = {"kind": "pigeon", "name": "pigeon", "by": "ollama", "height": 0.3, "radius": 0.2}


class Captions(unittest.TestCase):
    def times(self, style, word_t):
        shots = [{"line": "See? Already better.", "talk": 1.369, "lead": 0.15, "word_t": word_t}]
        timing = {"fps": 30, "total_frames": 60, "shots": [{"f0": 1, "n": 60}]}
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "c.ass"
            R.write_captions(p, {"title": ""}, shots, timing, [216, 384],
                             S.deep_merge(S.DEFAULTS["captions"], {"style": style, "hook_pop": False}), {})
            rows = [r.split(",") for r in p.read_text(encoding="utf-8").splitlines() if ",Caption," in r]
        return sorted({tuple(float(x.split(":")[-1]) for x in r[1:3]) for r in rows})

    def test_never_over_each_other(self):
        for style in R.CAPTION_STYLES:
            got = self.times(style, [0.0, 0.0, 0.74])             # Whisper missed "See?"
            if style == "build":
                continue
            self.assertGreaterEqual(got[0][1] - got[0][0], 0.2, style)
            for a, b in zip(got, got[1:]):
                self.assertLessEqual(a[1], b[0], style)

    def test_good_times_stay(self):
        self.assertEqual(R.chunk_starts([0.0, 0.3, 0.42, 0.9], [5, 5, 5, 5], 1.5), [0.0, 0.3, 0.42, 0.9])
        self.assertEqual(R.chunk_starts([0.0, 0.08, 0.5], [4, 5, 6], 1.0), [0.0, 0.12, 0.5])      # said fast: hardly moved
        late = R.chunk_starts([0.0, 0.3, 1.2, 1.9], [4, 5, 6, 3], 1.0)                          # past the shot's end
        self.assertEqual(late[:2], [0.0, 0.3])
        self.assertLessEqual(late[-1], 0.88 + 1e-6)


class TakeOff(unittest.TestCase):
    def test_from_where_it_stands(self):
        ep = {"cast": {}, "shots": [{"events": [{"who": "pigeon", "do": d}]} for d in ("fly_by", "appear", "fly_by")]}
        R.flying_copy(ep, "pigeon", {}, {})
        self.assertEqual([e.get("takes_off") for s in ep["shots"] for e in s["events"] if e["do"] == "fly_by"], [None, "pigeon"])

    def test_up_and_out_on_its_own_side(self):
        BC.B = NS(TOTAL=90, FPS=30, char_loc={f: Vec() for f in range(1, 91)} | {1: NS(copy=lambda: NS(x=0.0, z=0.0))},
                  LENS_LOOK={"side": ((5.0, -1.5), 0.75)}, TRACKS={"her": {"cam_scale": 0.72}}, PRIMARY="her")
        her, friend = Vec(), Vec((3.0, 0.8, 0.0))
        for people in ([her], [her, friend]):
            with mock.patch.object(BC, "her", lambda f: her), mock.patch.object(BC, "_people", lambda a, b: people):
                for x in (1.15, -1.15):
                    at = Vec((x, 0.3, 0.0))
                    for cam in ("wide", "side"):
                        to = BC.take_off(at, 10, 48, 0.2, cam)
                        self.assertGreater(to.x * x, x * x)
                        self.assertGreater(to.z, 2)
                        for p in people + ([Vec((3.6, -1.08, 0.0))] if cam == "side" else []):
                            self.assertGreater(BC._seg_dist(p, at, to), 0.6)


class AnimalSize(unittest.TestCase):
    def shown(self, d, **info):
        return round(d["height"] * BC.thing_size(d["kind"], {"def": d, "demo": True, **info}, d["height"], d["radius"], False), 2)

    def test_life_size_animals_only(self):
        self.assertEqual(self.shown(PIGEON), 0.33)
        self.assertEqual(self.shown(dict(PIGEON, kind="bee", name="bee", height=0.05, radius=0.04)), 0.3)
        self.assertEqual(self.shown(dict(PIGEON, kind="horse", name="Horse", height=1.65)), 0.9)
        for kind, name in (("mug", "mug"), ("rubber_duck", "Rubber duck"), ("duck", "Rubber duck"), ("hot_dog", "Hot dog"),
                           ("box_with_cat", "cardboard box"), ("ant", "ant farm")):
            d = dict(PIGEON, kind=kind, name=name)
            self.assertFalse(propgen.real_animal(d), name)
            self.assertEqual(self.shown(d), 0.6, name)            # as before


class PointAtIt(unittest.TestCase):
    AT = [1.15, 0.3]

    def mid(self, d, si=1, **info):
        shots = [{"events": [{"who": "it", "do": "appear", "to": self.AT}]}, {}, {"events": [{"who": "it", "do": "fly_by"}]}, {}]
        return BC.mid_height(shots, {"it": {"type": "thing", "def": d, "demo": True, **info}}, si, self.AT)

    def test_its_middle(self):
        self.assertAlmostEqual(self.mid(PIGEON), 0.165)
        self.assertIsNone(self.mid(PIGEON, si=3))                                             # it flew off
        self.assertIsNone(self.mid(PIGEON, type="person"))

    def test_the_arm_goes_down_to_it(self):
        src = (ROOT / "pipeline" / "blender_build.py").read_text(encoding="utf-8")
        want = {"clamp", "smooth", "lerp", "a_point", "SHOULDER_Z"}
        body = [n for n in ast.parse(src).body if getattr(n, "name", None) in want
                or isinstance(n, ast.Assign) and getattr(n.targets[0], "id", None) in want]
        ns = {"math": math, "Vector": Vec, "env": lambda *a: 1.0}
        exec(compile(ast.Module(body, []), "blender_build", "exec"), ns)

        def arm(z, to=(1.15, -0.3, 0.0)):
            p = dict.fromkeys(("yaw", "turn", "twist", "lean", "shift", "nod"), 0.0) | {"loc": Vec()}
            ns["a_point"](p, 0.0, 2.0, {"_at_xy": Vec(to), "_at_z": z})
            return p
        level, low, tall = arm(None), arm(0.165), arm(2.5)
        self.assertLess(low["raiseL"], level["raiseL"] * 0.65)
        self.assertGreater(low["nod"], 0.1)
        self.assertGreater(tall["raiseL"], level["raiseL"])
        self.assertEqual(level["nod"], 0.0)


if __name__ == "__main__":
    unittest.main()
