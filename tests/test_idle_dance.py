"""The three dancing idles on trial (2026-12-16): small, no jumps, feet planted, nobody in step.
python -m unittest discover tests"""
import ast
import math
import random
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
import animlib  # noqa: E402
import catalog  # noqa: E402
import run_episode as R  # noqa: E402

FPS = 30


class Spot:
    def __init__(self, x, y):
        self.x, self.y = x, y


def lifted():
    want = {"clamp", "smooth", "lerp", "default_pose", "wob", "vary", "bend", "arm", "put", "a_idle", "leg_ik", "_idle_beat",
            "a_idle_bounce", "a_idle_bop", "a_idle_sway", "LOW_HANDS", "SKIRT_HANDS", "NO_WINDUP"}

    def name(n):
        return n.name if isinstance(n, ast.FunctionDef) else n.targets[0].id if isinstance(n, ast.Assign) \
            and isinstance(n.targets[0], ast.Name) else ""
    tree = ast.parse((ROOT / "pipeline" / "blender_build.py").read_text(encoding="utf-8"))
    ns = {"math": math, "random": random, "animlib": animlib, "FPS": FPS, "Vector": tuple,
          "SHOTS": [{"beat_group": 1}, {"beat_group": 1}, {"beat_group": 2}]}
    exec(compile(ast.Module([n for n in tree.body if name(n) in want], []), "blender_build", "exec"), ns)
    return ns


NS = lifted()


def poses(name, seconds=20, x=0.0, f0=1, shot=0):
    seg = {"f0": f0, "p0": Spot(x, 0.0), "shot": shot}
    out = []
    for k in range(int(seconds * FPS)):
        p = NS["default_pose"]()
        NS["a_" + name](p, k / FPS, seconds, seg)
        out.append(p)
    return out


CHANNELS = [c for c, v in NS["default_pose"]().items() if isinstance(v, float)]


class IdleDance(unittest.TestCase):
    def test_playable_but_never_picked(self):
        for n in R.IDLE_TRIAL:
            self.assertIn("a_" + n, NS)
            self.assertIn(n, NS["NO_WINDUP"])
            self.assertNotIn(n, catalog.ANIMS)
            self.assertNotIn(n, catalog.BUILTIN_ANIMS)
            self.assertEqual(catalog.prefer_builtin(n), n)

    def test_small_and_without_jumps(self):
        for n in R.IDLE_TRIAL:
            ps = poses(n)
            for a, b in zip(ps, ps[1:]):
                for c in CHANNELS:
                    self.assertLess(abs(a[c] - b[c]), 0.07, f"{n} {c}")
            for c, most in {"shift": 0.085, "bob": 0.04, "sway": 0.2, "twist": 0.4, "tilt": 0.3, "turn": 0.3, "nod": 0.12}.items():
                self.assertLess(max(abs(p[c]) for p in ps), most, f"{n} {c}")
            self.assertGreater(max(p["sway"] + p["twist"] for p in ps) - min(p["sway"] + p["twist"] for p in ps), 0.08)

    def test_a_cut_goes_on_where_it_was(self):
        for n in R.IDLE_TRIAL:
            whole, later = poses(n, 4), poses(n, 2, f0=61, shot=1)        # the next beat of the same line
            for c in CHANNELS:
                self.assertAlmostEqual(whole[75][c], later[15][c], places=6, msg=f"{n} {c}")

    def test_lines_differ_and_nobody_is_in_step(self):
        for n in R.IDLE_TRIAL:
            me = [p["sway"] + p["twist"] for p in poses(n)]
            self.assertNotEqual(me, [p["sway"] + p["twist"] for p in poses(n, shot=2)])
            for x in (0.8, 2.0, -1.3):
                other = [p["sway"] + p["twist"] for p in poses(n, x=x)]
                self.assertGreater(max(abs(a - b) for a, b in zip(me, other)), 0.06, f"{n} {x}")

    def test_feet_stay_on_the_floor(self):
        thigh, shin = 0.4, 0.38
        for n in R.IDLE_TRIAL:
            for p in poses(n):
                self.assertTrue(p["flat_feet"])
                NS["leg_ik"](p, thigh, shin)
                up = []
                for s in "LR":
                    a, k = p["leg" + s], p["knee" + s]
                    up.append(thigh + shin + p["bob"] - thigh * math.cos(a) - shin * math.cos(a + k))
                self.assertLess(abs(min(up)), 0.012, n)                   # one foot always stands
                self.assertLess(max(up), 0.04, n)


if __name__ == "__main__":
    unittest.main()
