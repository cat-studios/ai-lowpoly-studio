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
TREE = ast.parse((ROOT / "pipeline" / "blender_build.py").read_text(encoding="utf-8"))
WANT = {"clamp", "smooth", "lerp", "default_pose", "wob", "vary", "bend", "arm", "put", "a_idle", "leg_ik", "_idle_beat", "rest",
        "a_idle_bounce", "a_idle_sway", "SKIRT_HANDS", "speaker_of", "PRIMARY", "ANIM_EXPR", "STILL_CAMS", "STILL_FACES",
        "CLOSE_CAMS", "CLOSE_SIZE", "CALM_SIZE", "SIZE_EASE", "PRESSED", "_video_size", "_dance", "_dance_size", "a_stand"}


def build(shots, ep=None, near=(), held=()):
    """blender_build's standing code for these shots, outside Blender (two seconds a shot)."""
    def name(n):
        return n.name if isinstance(n, ast.FunctionDef) else n.targets[0].id if isinstance(n, ast.Assign) \
            and isinstance(n.targets[0], ast.Name) else ""
    ns = {"bisect": bisect, "math": math, "re": re, "random": random, "animlib": animlib, "FPS": FPS, "Vector": tuple, "EP": ep or {}, "SHOTS": shots,
          "shot_info": [{"f0": 1 + 60 * i, "n": 60} for i in range(len(shots))], "HELD": set(held), "_DANCE": {},
          "_in_the_way": lambda who: lambda s: list(near) if s["shot"] == len(shots) - 1 else [],
          "TRACKS": {"main": {"segs": [{"shot": i, "p0": spot(0.0)} for i in range(len(shots))]}}}
    exec(compile(ast.Module([n for n in TREE.body if name(n) in WANT], []), "blender_build", "exec"), ns)
    return ns


def dance_at(shots, si=0, who="main", ep=None, near=(), held=(), t=1.0, **seg):
    """(dance, size) `who` does in shot si: "bounce", "sway" or "" (plain standing)."""
    ns, did = build(shots, ep, near, held), []
    ns["a_idle_bounce"] = lambda p, t, T, seg, size=1.0: did.append(("bounce", round(size, 3)))
    ns["a_idle_sway"] = lambda p, t, T, seg, size=1.0: did.append(("sway", round(size, 3)))
    ns["a_idle"] = lambda *a: did.append(("", 0.0))
    seg = {"f0": 1 + 60 * si, "p0": spot(0.0), "shot": si, "who": who, "a": {}, **seg}
    ns["a_stand"]({}, t, 2.0, seg)
    return did[0]


def dance(*a, **kw):
    return dance_at(*a, **kw)[0]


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
        self.assertEqual(dance([shot(big="meteor")]), "")
        self.assertEqual(dance([shot()], a={"_seat": 0.5}), "")
        self.assertEqual(dance([shot()], alt0=2.0, alt1=2.0), "")
        self.assertEqual(dance([shot()], alt0=0.0, alt1=2.0), "")
        self.assertEqual(dance([shot()], ep={"set_recipe": {"air": True}}), "")

    def test_close_cameras_dance_small(self):
        for c in ("closeup", "dramatic", "pov"):
            self.assertEqual(dance_at([shot(camera=c, expression="happy")]), ("sway", NS["CLOSE_SIZE"]), c)
        for c in ("macro", "selfie"):
            self.assertEqual(dance([shot(camera=c)]), "", c)
        self.assertEqual(dance_at([shot(camera="closeup", deadpan=True)]), ("", 0.0))
        self.assertEqual(dance_at([shot(camera="closeup", expression="sad")])[0], "")

    def test_calm_kinds_bounce_at_half_size(self):
        for kind in templates.TEMPLATES:
            calm = kind in ("deep_theory", "fake_lore")
            for e in ("neutral", "happy"):
                want = ("bounce", NS["CALM_SIZE"]) if calm else ("sway" if e == "happy" else "bounce", 1.0)
                self.assertEqual(dance_at([shot(expression=e)], ep={"template": kind}), want, kind)
        self.assertEqual(dance_at([shot(camera="closeup")], ep={"template": "fake_lore"}), ("bounce", NS["CLOSE_SIZE"]))

    def test_serious_titles_stand_still_unless_the_kind_jokes(self):
        for title in ("Why did the plague spread?", "How Heavy Does a Nuclear Burger Actually Taste?"):
            self.assertEqual(dance([shot()], ep={"title": title}), "")
            self.assertEqual(dance([shot()], ep={"title": title, "template": "how_it_works"}), "")
            for kind in (*templates.MADE_UP, "cosy_explainer"):
                self.assertEqual(dance([shot()], ep={"title": title, "template": kind}), "bounce", kind)
        self.assertEqual(dance([shot()], ep={"title": "Why do cats purr?"}), "bounce")

    def test_one_dance_a_line(self):
        close = [shot(), shot(camera="closeup"), shot()]
        self.assertEqual([dance_at(close, i) for i in range(3)], [("bounce", 1.0), ("bounce", NS["CLOSE_SIZE"]), ("bounce", 1.0)])
        sad = [shot(), shot(expression="sad"), shot()]
        self.assertEqual([dance(sad, i) for i in range(3)], [""] * 3)
        mixed = [shot(expression="happy"), shot(expression="wink"), shot(beat_group=2)]
        self.assertEqual([dance(mixed, i) for i in range(3)], ["sway", "sway", "bounce"])
        alone = [shot(beat_group=None, expression="sad"), shot(beat_group=None)]
        self.assertEqual([dance(alone, i) for i in range(2)], ["", "bounce"])

    def test_the_size_eases_inside_a_line(self):
        for cam in ("closeup", *NS["STILL_CAMS"]):
            line = [shot(), shot(camera=cam), shot()]
            sizes = [dance_at(line, i, t=k / FPS)[1] for i in range(3) for k in range(60)]
            self.assertEqual(sizes[59], 1.0)
            self.assertLess(sizes[119], 0.34)
            self.assertLess(max(abs(a - b) for a, b in zip(sizes, sizes[1:])), 0.13, cam)
        cut = [shot(), shot(camera="closeup", beat_group=2)]
        self.assertEqual(dance_at(cut, 1, t=0.0)[1], NS["CLOSE_SIZE"])           # a new line starts at its own size

    def test_a_guests_long_wait_follows_the_lines(self):
        shots = [shot(), shot(beat_group=2, expression="sad"), shot(beat_group=3)]
        ns, did = build(shots), []
        ns["a_idle_bounce"], ns["a_idle"] = (lambda *a, **k: did.append("bounce")), (lambda *a: did.append(""))
        for t in (1.0, 3.0, 5.0):
            ns["a_stand"]({}, t, 6.0, {"f0": 1, "p0": spot(0.0), "a": {}})
        self.assertEqual(did, ["bounce", "", "bounce"])

    def test_arms_in_when_someone_is_near_or_something_is_held(self):
        happy = [shot(expression="happy")]
        self.assertEqual(dance(happy, near=[(0.72, 0.0, 0.3)]), "bounce")
        self.assertEqual(dance(happy, near=[(1.3, 0.4, 0.3)]), "sway")
        self.assertEqual(dance(happy, held=[0]), "bounce")
        self.assertEqual([dance(happy * 2, i, near=[(0.72, 0.0, 0.3)]) for i in (0, 1)], ["bounce"] * 2)     # comes mid-line

    def test_someone_she_hugged_is_near_until_they_move_or_leave(self):
        def near(*later):
            shots = [shot(events=[{"who": "harry", "do": "hug"}]), *[shot(events=e) for e in later]]
            fn = [n for n in TREE.body if isinstance(n, ast.FunctionDef) and n.name == "_in_the_way"]
            ns = {"OBST": [], "SHOTS": shots, "PRIMARY": "main", "hug_spot": lambda q: spot(q.x + 0.3),
                  "_primary_pos_at": lambda si: spot(0.5), "TRACKS": {}}
            exec(compile(ast.Module(fn, []), "blender_build", "exec"), ns)
            return ns["_in_the_way"]("main")({"shot": len(shots) - 1})
        self.assertEqual(near(), [(0.8, 0.0, 0.45)])
        self.assertEqual(near([], [{"who": "harry", "do": "shake"}]), [(0.8, 0.0, 0.45)])
        for do in ("exit", "vanish", "walk_to", "run_to", "sneak_to"):
            self.assertEqual(near([{"who": "harry", "do": do}]), [], do)
        self.assertEqual(near([{"who": "harry", "do": "walk_to", "to": [2, 1]}]), [(2.0, 1.0, 0.45)])

    def test_pressed_together_after_a_hug_both_stand_still(self):
        pair = [shot(), shot(expression="happy"), shot(beat_group=2)]
        for who in ("main", None):
            self.assertEqual([dance(pair, i, who=who, near=[(0.3, 0.08, 0.45)]) for i in range(3)], ["bounce", "bounce", ""])
            self.assertEqual([dance(pair[:2], i, who=who, near=[(0.3, 0.08, 0.45)]) for i in (0, 1)], ["", ""])      # every beat
        self.assertEqual(dance([shot()], near=[(0.5, 0.0, 0.3)]), "bounce")


NS = build([shot(), shot(), shot(beat_group=2)])
CHANNELS = [c for c, v in NS["default_pose"]().items() if isinstance(v, float)]
DANCES = ("idle_bounce", "idle_sway")


def poses(name, seconds=20, x=0.0, f0=1, si=0, who="main", size=1.0):
    seg = {"f0": f0, "p0": spot(x), "shot": si, "who": who}
    out = []
    for k in range(int(seconds * FPS)):
        p = NS["default_pose"]()
        NS["a_" + name](p, k / FPS, seconds, seg, size)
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

    def test_two_people_drift_apart(self):
        """No mirror: their beats drift by half a beat or more within ten seconds, whoever stands where."""
        def beat(who, x, t):
            return NS["_idle_beat"](t, {"f0": 1, "p0": spot(x), "shot": 0, "who": who}, 2.1)[1]
        for x in (0.3, 0.8, 1.3, -1.3, 2.0, -2.0):
            gap = [beat("main", 0.0, t) - beat("mom", x, t) for t in (0.0, 10.0)]
            self.assertGreater(abs(gap[1] - gap[0]), math.pi, x)

    def test_small_is_the_same_dance_smaller(self):
        for n in DANCES:
            whole, small = poses(n), poses(n, size=0.33)
            for c in ("shift", "sway", "twist", "tilt"):
                span = [max(p[c] for p in ps) - min(p[c] for p in ps) for ps in (whole, small)]
                self.assertLessEqual(span[1], span[0], f"{n} {c}")
            self.assertLess(max(abs(p["twist"]) for p in small), 0.4 * max(abs(p["twist"]) for p in whole), n)

    def test_feet_stay_on_the_floor(self):
        thigh, shin, ball = 0.4, 0.38, 0.13
        for n, size in ((n, size) for n in DANCES for size in (1.0, 0.5, 0.33)):
            for p in poses(n, size=size):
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
        plain, whole = NS["default_pose"](), poses("idle_bounce", 2, who=None)[30]
        NS["a_idle"](plain, 1.0, 4.0, {"f0": 1, "p0": spot(0.0), "shot": 0})
        for c in CHANNELS:
            self.assertAlmostEqual(calm[c], plain[c], msg=c)
            self.assertAlmostEqual(free[c], whole[c], msg=c)
            self.assertAlmostEqual(half[c], (plain[c] + whole[c]) / 2, msg=c)


if __name__ == "__main__":
    unittest.main()
