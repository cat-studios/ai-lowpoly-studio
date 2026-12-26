"""Arms that don't snap at a cut, and the thud of a fall (2026-12-15).
python -m unittest discover tests"""
import ast
import math
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
import animlib  # noqa: E402
import autodirect as A  # noqa: E402
import run_episode as R  # noqa: E402
import sfx  # noqa: E402

FPS = 30


class Vec(tuple):
    """Just enough of mathutils.Vector to run the smoother outside Blender."""
    __sub__ = lambda a, b: Vec(p - q for p, q in zip(a, b))
    length = property(lambda s: math.hypot(*s))
    copy = lambda s: s


def lifted(**extra):
    want = {"clamp", "smooth", "lerp", "default_pose", "SPRINGS", "ARM_CHANNELS", "ARM_BLEND_S", "HAND_UP", "HOLD_ARM", "Smoother", "TRIP_LAND", "note_landings"}
    def names(node):
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)):
            return {node.name}
        return {n.id for t in getattr(node, "targets", []) for n in ast.walk(t) if isinstance(n, ast.Name)}
    tree = ast.parse((ROOT / "pipeline" / "blender_build.py").read_text(encoding="utf-8"))
    ns = {"math": math, "animlib": animlib, "Vector": lambda v=(0, 0, 0): Vec(v), "FPS": FPS, **extra}
    exec(compile(ast.Module([n for n in tree.body if names(n) & want], []), "blender_build", "exec"), ns)
    return ns


NS = lifted()


def run(frames, ns=NS, anim="idle", n=60):
    """armR per frame for [(segment's first frame, armR asked for, x where she stands, talking)]."""
    sm, out = ns["Smoother"](), []
    for seg, arm, x, talking in frames:
        p = ns["default_pose"]()
        p.update(armR=arm, loc=Vec((x, 0.0, 0.0)), talking=talking, calm=True)
        sm.apply(p, {"f0": seg, "n": n, "anim": anim})
        out.append(p["armR"])
    return out


def steps(v):
    return [b - a for a, b in zip(v, v[1:])]


class SoftArms(unittest.TestCase):
    def soft(self, v, cut):
        """A 1.2 rad change after `cut`: starts and stops softly, 10 -> 90 % in 0.25-0.4 s, gets there."""
        self.assertLess(max(abs(b - a) for a, b in zip(steps(v), steps(v)[1:])), 0.04)
        done = [(x - v[cut - 1]) / (v[-1] - v[cut - 1]) for x in v[cut:]]
        took = (next(i for i, u in enumerate(done) if u > 0.9) - next(i for i, u in enumerate(done) if u > 0.1)) / FPS
        self.assertTrue(0.25 <= took <= 0.4, took)
        self.assertAlmostEqual(v[-1], -1.2, 1)

    def test_across_a_cut(self):
        self.soft(run([(1, 0.0, 0, False)] * 20 + [(21, -1.2, 0, False)] * 30), 20)

    def test_when_talking_starts_inside_a_shot(self):
        self.soft(run([(1, 0.0, 0, False)] * 20 + [(1, -1.2, 0, True)] * 30), 20)

    def test_gesture_to_gesture_never_leaves_the_two_poses(self):
        """yawn -> phew: the new gesture rises by itself while the old one fades (added up, the elbow went to 2.9)."""
        sm, out = NS["Smoother"](), []
        for k in range(50):
            p = NS["default_pose"]()
            p.update(loc=Vec((0, 0, 0)), talking=False, elbowR=2.2 if k < 20 else 2.3 * min(1.0, (k - 20) / 8))
            sm.apply(p, {"f0": 1 if k < 20 else 21, "n": 30})
            out.append(p["elbowR"])
        self.assertLess(max(out), 2.45)

    def test_a_short_gesture_is_still_held(self):
        v = run([(1, 0.0, 0, False)] * 20 + [(21, -1.2, 0, False)] * 15, anim="think", n=15)           # half a second
        self.assertGreaterEqual(sum(a < -1.0 for a in v), 6)

    def test_storyboards_show_the_new_pose(self):
        for fps, frames in ((2, 1), (12, 5)):
            v = run([(1, 0.0, 0, False)] * 5 + [(6, -1.2, 0, False)] * frames, lifted(FPS=fps), n=2 * fps)
            self.assertAlmostEqual(v[-1], -1.2, delta=0.25, msg=fps)

    def test_the_beats_of_one_line_are_one_action(self):
        """A pat over two beats (POV: palm up / down over the lens) goes on as if there was no cut."""
        pat = [-1.45 - 0.3 * math.cos(k / FPS * math.tau) for k in range(60)]
        out = []
        for cut in (60, 30):
            sm, v = NS["Smoother"](), []
            for k, a in enumerate(pat):
                p = NS["default_pose"]()
                p.update(armR=a, loc=Vec((0, 0, 0)), talking=False)
                sm.apply(p, {"f0": 1 + (k // cut) * cut, "n": cut, "_t0": (k // cut) * cut / FPS, "_T": 2.0})
                v.append(p["armR"])
            out.append(v)
        self.assertEqual(*out)
        self.assertGreater(max(out[0][15:]) - min(out[0][15:]), 0.45)           # of 0.6: not flattened

    def test_getting_up_from_lying_is_not_slowed(self):
        def arm(roll):
            sm = NS["Smoother"]()
            for k in range(26):
                p = NS["default_pose"]()
                p.update(loc=Vec((0, 0, 0)), talking=False, armR=-1.2 if k < 20 else 0.0, roll=roll if k < 20 else 0.0)
                sm.apply(p, {"f0": 1 if k < 20 else 21, "n": 60, "anim": "idle"})
            return p["armR"]
        self.assertGreater(arm(1.57), arm(0.0) + 0.3)

    def test_a_second_change_before_the_first_is_over(self):
        v = run([(1, 0.0, 0, False)] * 20 + [(21, -1.2, 0, False)] * 5 + [(26, 0.4, 0, True)] * 30)
        self.assertLess(max(abs(b - a) for a, b in zip(steps(v), steps(v)[1:])), 0.05)
        self.assertAlmostEqual(v[-1], 0.4, 1)

    def test_fast_moves_inside_a_gesture_stay_fast(self):
        clap = [-0.6 - 0.6 * math.sin(k / FPS * math.tau * 3) for k in range(60)]
        sm, want = NS["Smoother"](), []
        with mock.patch.object(NS["Smoother"], "ease_arms", lambda *a: None):         # the springs alone
            for a in clap:
                p = NS["default_pose"]()
                p["armR"] = a
                sm.apply(p, {"f0": 1, "n": 60})
                want.append(p["armR"])
        self.assertEqual(run([(1, a, 0, False) for a in clap]), want)

    def test_a_held_thing_never_comes_down_past_her_face(self):
        def elbow(was, holding):
            """Her elbow on the first frames after a cut from a pose with it bent `was`."""
            sm, out = NS["Smoother"](), []
            for k in range(26):
                p = NS["default_pose"]()
                p.update(loc=Vec((0, 0, 0)), talking=False, elbowR=was if k < 20 else 0.45, holding=holding and k >= 20)
                sm.apply(p, {"f0": 1 if k < 20 else 21, "n": 60, "anim": "idle"})
                out.append(p["elbowR"])
            return out[20:]
        self.assertLess(max(elbow(2.3, True)), 0.5)                   # hand on her chin, then a box in it: there at the cut
        self.assertGreater(elbow(2.3, False)[0], 2.0)                 # nothing in her hand: it fades as before
        self.assertEqual(elbow(0.2, True), elbow(0.2, False))         # her hand was low: as before

    def test_a_new_place_starts_in_the_pose(self):
        v = run([(1, 0.0, 0, False)] * 20 + [(21, -1.2, 1.5, False)] * 5)
        self.assertEqual(v[20:], [-1.2] * 5)


class Landing(unittest.TestCase):
    def test_once_per_fall_at_the_frame_she_lands(self):
        shots = [{"f0": 1, "n": 20}, {"f0": 21, "n": 60}, {"f0": 81, "n": 60}]
        ns = lifted(shot_info=shots)
        ns["note_landings"]([dict(f0=1, n=20, _trip=(0.8, 0.3, [])), dict(f0=21, n=60, _trip=(0.8, 0.3, []), _t0=20 / FPS),
                             dict(f0=81, n=60, _trip=None)])                   # (a stumble)
        self.assertEqual([s.get("land") for s in shots], [None, [9], None])    # 0.95 s = frame 29 of the fall
        ns["note_landings"]([dict(f0=81, n=60, _trip=(0.8, 0.3, []))], lambda s: False)                  # not on screen
        self.assertNotIn("land", shots[2])


class Thud(unittest.TestCase):
    TM = {"fps": 30, "shots": [{"f0": 1, "n": 60}, {"f0": 61, "n": 20}, {"f0": 81, "n": 60, "land": [9]}]}

    def thuds(self, sx=None, **shot):
        ep = {"cues": False, "shots": [{"line": "Hello"}, {"line": "Now watch", "action": "trip", "beat_group": 1, **shot},
                                       {"line": "me walk", "action": "trip", "beat_group": 1}]}
        with mock.patch.object(sfx, "path_for", lambda slot: Path("x.wav")):
            return [e for e in R.sfx_events(ep, self.TM, {"auto": True, "volume": 0.6, **(sx or {})}) if e[0] == "thud"]

    def test_when_she_lands(self):
        (slot, at, vol), = self.thuds()
        self.assertAlmostEqual(at, (81 + 9 - 1) / 30)
        self.assertAlmostEqual(vol, 0.3)

    def test_not_over_the_shots_own_sound_or_switched_off(self):
        for kw in ({"sfx": "boing"}, {"sfx": ""}, {"sx": {"auto": False}}):
            self.assertEqual(self.thuds(**kw), [], kw)

    def test_beside_a_sound_the_director_added_by_itself(self):
        shot = next(s for s in A.direct("Hello there.\n[trip] Oops, I fell on my face.", "cafe", "center", simple=True)["shots"]
                    if s.get("sfx"))
        self.assertTrue(shot["sfx_auto"])
        for fx in ("fail", ""):
            self.assertEqual(len(self.thuds(sfx=fx, sfx_auto=True)), 1, fx)
        asked = A.direct("Hello there.\n[trip, sfx: boing] Oops, I fell on my face.", "cafe", "center", simple=True)["shots"]
        self.assertFalse(any(s.get("sfx_auto") for s in asked if s.get("sfx") == "boing"))

    def test_a_built_in_sound_nothing_else_triggers(self):
        self.assertEqual(sfx.SLOTS["thud"][1:3], ("oneshot", ""))
        self.assertIn("thud", {s["slot"] for s in sfx.list_library()})
        self.assertEqual(sfx.trigger("a thud"), "stomp")


if __name__ == "__main__":
    unittest.main()
