"""Nobody stands still (2026-12-17): the small dance everyone stands in, who gets which, and when it's plain standing.
python -m unittest discover tests"""
import ast
import bisect
import math
import random
import re
import sys
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
import animlib  # noqa: E402
import autopick  # noqa: E402
import templates  # noqa: E402

FPS = 30
WANT = {"clamp", "smooth", "lerp", "default_pose", "wob", "vary", "bend", "arm", "put", "a_idle", "leg_ik", "_idle_beat", "rest",
        "a_idle_bounce", "a_idle_sway", "SKIRT_HANDS", "speaker_of", "PRIMARY", "ANIM_EXPR", "STILL_CAMS", "STILL_FACES",
        "_still_video", "_dance", "a_stand"}


def build(shots, ep=None, near=(), held=()):
    """blender_build's standing code for these shots, outside Blender (two seconds a shot)."""
    def name(n):
        return n.name if isinstance(n, ast.FunctionDef) else n.targets[0].id if isinstance(n, ast.Assign) \
            and isinstance(n.targets[0], ast.Name) else ""
    tree = ast.parse((ROOT / "pipeline" / "blender_build.py").read_text(encoding="utf-8"))
    ns = {"bisect": bisect, "math": math, "re": re, "random": random, "animlib": animlib, "FPS": FPS, "Vector": tuple, "EP": ep or {}, "SHOTS": shots,
          "shot_info": [{"f0": 1 + 60 * i, "n": 60} for i in range(len(shots))], "HELD": set(held), "_DANCE": {},
          "_in_the_way": lambda who: lambda s: list(near) if s["shot"] == len(shots) - 1 else [],
          "TRACKS": {"main": {"segs": [{"shot": i, "p0": spot(0.0)} for i in range(len(shots))]}}}
    exec(compile(ast.Module([n for n in tree.body if name(n) in WANT], []), "blender_build", "exec"), ns)
    return ns


def dance(shots, si=0, who="main", ep=None, near=(), held=(), **seg):
    """Which dance `who` does in shot si: "bounce", "sway" or "" (plain standing)."""
    ns, did = build(shots, ep, near, held), []
    ns["a_idle_bounce"] = lambda *a: did.append("bounce")
    ns["a_idle_sway"] = lambda *a: did.append("sway")
    ns["a_idle"] = lambda *a: did.append("")
    seg = {"f0": 1 + 60 * si, "p0": spot(0.0), "shot": si, "who": who, "a": {}, **seg}
    ns["a_stand"]({}, 0.5, 2.0, seg)
    return did[0]


def spot(x):
    return types.SimpleNamespace(x=x, y=0.0)


def shot(**kw):
    return {"line": "Hello there", "camera": "waist", "expression": "neutral", "beat_group": 1, **kw}


class Chooser(unittest.TestCase):
    def test_everyone_bounces_and_she_sways_when_happy(self):
        self.assertEqual(dance([shot()]), "bounce")
        self.assertEqual(dance([shot(expression="surprised")]), "bounce")
        self.assertEqual(dance([shot(expression="happy")]), "sway")
        self.assertEqual(dance([shot(expression="happy")], who="puppygirl"), "bounce")
        self.assertEqual(dance([shot(expression="happy")], who=None), "bounce")                  # a guest
        self.assertEqual(dance([shot(expression="happy", speaker="mom")]), "bounce")             # she listens

    def test_plain_standing(self):
        for e in ("sad", "scared", "angry"):
            self.assertEqual(dance([shot(expression=e)]), "", e)
            self.assertEqual(dance([shot(expression=e)], who=None), "", e)
        self.assertEqual(dance([shot(action="sad")]), "")
        for c in ("closeup", "macro", "dramatic", "selfie", "pov"):
            self.assertEqual(dance([shot(camera=c, expression="happy")]), "", c)
        self.assertEqual(dance([shot(deadpan=True)]), "")
        self.assertEqual(dance([shot(big="meteor")]), "")
        self.assertEqual(dance([shot()], a={"_seat": 0.5}), "")
        self.assertEqual(dance([shot()], alt0=2.0, alt1=2.0), "")
        self.assertEqual(dance([shot()], alt0=0.0, alt1=2.0), "")
        self.assertEqual(dance([shot()], ep={"set_recipe": {"air": True}}), "")

    def test_serious_videos(self):
        for kind in templates.TEMPLATES:
            want = "" if kind in ("deep_theory", "fake_lore") else "bounce"
            self.assertEqual(dance([shot()], ep={"template": kind}), want, kind)
        self.assertEqual(dance([shot()], ep={"title": "Why did the plague spread?"}), "")
        self.assertEqual(dance([shot()], ep={"title": "Why do cats purr?"}), "bounce")

    def test_one_dance_a_line(self):
        close = [shot(), shot(camera="closeup"), shot()]
        self.assertEqual([dance(close, i) for i in range(3)], ["", "", ""])
        mixed = [shot(expression="happy"), shot(expression="wink"), shot(beat_group=2)]
        self.assertEqual([dance(mixed, i) for i in range(3)], ["sway", "sway", "bounce"])
        alone = [shot(beat_group=None, camera="closeup"), shot(beat_group=None)]
        self.assertEqual([dance(alone, i) for i in range(2)], ["", "bounce"])

    def test_a_guests_long_wait_follows_the_lines(self):
        shots = [shot(), shot(beat_group=2, expression="sad"), shot(beat_group=3)]
        ns, did = build(shots), []
        ns["a_idle_bounce"], ns["a_idle"] = (lambda *a: did.append("bounce")), (lambda *a: did.append(""))
        for t in (1.0, 3.0, 5.0):
            ns["a_stand"]({}, t, 6.0, {"f0": 1, "p0": spot(0.0), "a": {}})
        self.assertEqual(did, ["bounce", "", "bounce"])

    def test_arms_in_when_someone_is_near_or_something_is_held(self):
        happy = [shot(expression="happy")]
        self.assertEqual(dance(happy, near=[(0.72, 0.0, 0.3)]), "bounce")
        self.assertEqual(dance(happy, near=[(1.3, 0.4, 0.3)]), "sway")
        self.assertEqual(dance(happy, held=[0]), "bounce")
        self.assertEqual([dance(happy * 2, i, near=[(0.72, 0.0, 0.3)]) for i in (0, 1)], ["bounce"] * 2)     # comes mid-line


NS = build([shot(), shot(), shot(beat_group=2)])
CHANNELS = [c for c, v in NS["default_pose"]().items() if isinstance(v, float)]
DANCES = ("idle_bounce", "idle_sway")


def poses(name, seconds=20, x=0.0, f0=1, si=0):
    seg = {"f0": f0, "p0": spot(x), "shot": si}
    out = []
    for k in range(int(seconds * FPS)):
        p = NS["default_pose"]()
        NS["a_" + name](p, k / FPS, seconds, seg)
        out.append(p)
    return out


class Dances(unittest.TestCase):
    def test_small_and_without_jumps(self):
        for n in DANCES:
            ps = poses(n)
            for a, b in zip(ps, ps[1:]):
                for c in CHANNELS:
                    self.assertLess(abs(a[c] - b[c]), 0.07, f"{n} {c}")
            for c, most in {"shift": 0.085, "bob": 0.04, "sway": 0.2, "twist": 0.4, "tilt": 0.3, "turn": 0.3, "nod": 0.12}.items():
                self.assertLess(max(abs(p[c]) for p in ps), most, f"{n} {c}")

    def test_a_cut_goes_on_where_it_was(self):
        for n in DANCES:
            whole, later = poses(n, 4), poses(n, 2, f0=61, si=1)
            for c in CHANNELS:
                self.assertAlmostEqual(whole[75][c], later[15][c], places=6, msg=f"{n} {c}")

    def test_lines_differ_and_nobody_is_in_step(self):
        for n in DANCES:
            me = [p["sway"] + p["twist"] for p in poses(n)]
            self.assertNotEqual(me, [p["sway"] + p["twist"] for p in poses(n, si=2)])
            for x in (0.8, 2.0, -1.3):
                other = [p["sway"] + p["twist"] for p in poses(n, x=x)]
                self.assertGreater(max(abs(a - b) for a, b in zip(me, other)), 0.06, f"{n} {x}")

    def test_feet_stay_on_the_floor(self):
        thigh, shin, ball = 0.4, 0.38, 0.13
        for n in DANCES:
            for p in poses(n):
                NS["leg_ik"](p, thigh, shin)
                both, low = min(p["toesL"], p["toesR"]), []
                for s in "LR":
                    a, k = p["leg" + s], p["knee" + s]
                    ankle = thigh + shin + p["bob"] + ball * math.sin(both) - thigh * math.cos(a) - shin * math.cos(a + k)
                    low.append(ankle - ball * math.sin(p["toes" + s]))
                self.assertGreater(min(low), -0.006, n)
                self.assertLess(min(low), 0.012, n)                   # one foot always stands

    def test_under_a_gesture_it_is_calm_and_comes_back_as_it_settles(self):
        def at(k):
            p = NS["default_pose"]()
            NS["rest"](p, 1.0, 4.0, {"f0": 1, "p0": spot(0.0), "shot": 0, "a": {}}, k)
            return p
        calm, half, free = at(1.0), at(0.5), at(0.0)
        plain, whole = NS["default_pose"](), poses("idle_bounce", 2)[30]
        NS["a_idle"](plain, 1.0, 4.0, {"f0": 1, "p0": spot(0.0), "shot": 0})
        for c in CHANNELS:
            self.assertAlmostEqual(calm[c], plain[c], msg=c)
            self.assertAlmostEqual(free[c], whole[c], msg=c)
            self.assertAlmostEqual(half[c], (plain[c] + whole[c]) / 2, msg=c)


if __name__ == "__main__":
    unittest.main()
