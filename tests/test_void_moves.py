"""The Void's five moves (2026-12-15): finger poke, belly laugh, loser L, trip, dust off.
python -m unittest discover tests"""
import ast
import math
import random
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
import animlib  # noqa: E402
import autodirect  # noqa: E402
import catalog  # noqa: E402
import direct_story as D  # noqa: E402

NEW = ["finger_poke", "belly_laugh", "loser_l", "trip", "dust_off"]
FULL_BODY = ("wide", "medium")
SRC = (ROOT / "pipeline" / "blender_build.py").read_text(encoding="utf-8")


class Vec(tuple):
    """Just enough of mathutils.Vector to run the moves outside Blender."""
    def __new__(cls, v=(0.0, 0.0, 0.0)):
        return tuple.__new__(cls, v)
    x, y, z = (property(lambda s, i=i: s[i]) for i in range(3))
    __add__ = lambda a, b: Vec(p + q for p, q in zip(a, b))
    __mul__ = lambda a, k: Vec(p * k for p in a)


def moves():
    """The five moves and their helpers, lifted out of blender_build (it only imports inside Blender)."""
    want = {"clamp", "smooth", "lerp", "default_pose", "env", "wob", "vary", "bend", "settle", "rest", "a_idle", "keyed",
            "arm", "put", "REST", "FRONT", "root_at", "trip_side", "POKE", "FRONTS", "ELL", "TRIP_CATCH", "TRIP_TURN",
            "SPLAT", "SKIRT_TOP", "SHOULDER", "lerp_angle", "fall_path", "set_falls"} | {"a_" + n for n in NEW}
    def names(node):
        if isinstance(node, ast.FunctionDef):
            return {node.name}
        return {n.id for t in getattr(node, "targets", []) for n in ast.walk(t) if isinstance(n, ast.Name)}
    body = [n for n in ast.parse(SRC).body if names(n) & want]
    ns = {"math": math, "random": random, "animlib": animlib, "Vector": Vec, "SHOTS": [], "FPS": 24, "OBST": [],
          "EP": {}}
    exec(compile(ast.Module(body, []), "blender_build", "exec"), ns)
    ns["a_stand"] = ns["a_idle"]            # (the dance: test_idle_dance.py)
    return ns


NS = moves()


def pose(name, t, T=4.0, **seg):
    p = NS["default_pose"]()
    s = dict(dict(f0=1, p0=Vec(), y0=0.0, prev_same=False, next_same=False, _trip=(NS["TRIP_TURN"], 0.3)), **seg)
    NS["a_" + name](p, t, T, s)
    return p


def directed(script, **kw):
    return autodirect.direct(script, "cafe", **kw)["shots"]


class Registered(unittest.TestCase):
    def test_everywhere_a_built_in_is(self):
        for n in NEW:
            self.assertIn(n, catalog.ANIMS)
            self.assertIn(n, catalog.BUILTIN_ANIMS)
            self.assertNotIn(n, catalog.CAST_VERBS)
            self.assertNotIn(n, animlib.NOT_ACTIONS)
            self.assertIn(f'"{n}": a_{n}', SRC)
            self.assertIn(f'"{n}"', re.search(r"RIGHT_ARM_ANIMS = \{.*?\}", SRC, re.S).group(0))
        self.assertGreaterEqual(len(catalog.BUILTIN_ANIMS), 165)

    def test_other_words_for_them(self):
        for word, want in (("tripped", "trip"), ("faceplant", "trip"), ("stumble", "trip"), ("loser", "loser_l"),
                           ("dust", "dust_off"), ("poke_fingers", "finger_poke"), ("brush_off", "shoo")):
            self.assertEqual(catalog.builtin_for(word), want, word)


class Cues(unittest.TestCase):
    def picked(self, line):
        shots = [{"action": "idle", "line": line}]
        D.gestures(shots)
        return shots[0]["action"]

    def test_right_lines(self):
        for line, want in (
                ("Um, can I ask you something?", "finger_poke"),
                ("I was wondering if you'd come too.", "finger_poke"),
                ("I'm laughing so hard my tummy hurts!", "belly_laugh"),
                ("I can't stop laughing.", "belly_laugh"),
                ("Sucks to be you!", "loser_l"),
                ("Bye, losers!", "loser_l"),
                ("And then I tripped over the cable.", "trip"),
                ("I fell flat on my face.", "trip"),
                ("Dust myself off and go again.", "dust_off"),
                ("And then I fell flat on my face.", "trip"),
                ("I totally tripped and dropped the cake.", "trip"),
                ("Nobody saw that!", "dust_off"),
                ("You didn't see that.", "dust_off")):
            self.assertEqual(self.picked(line), want, line)

    def test_wrong_lines(self):
        for line in ("We took a trip to Paris.", "I trip out every Monday.", "It was a long road trip.",
                     "I almost tripped on the stairs.", "He tripped the alarm.", "I tripped the breaker.",
                     "My stomach hurts.", "You lose heat through your head.", "The loser pays the bill.",
                     "I almost fell on my face.", "He fell on my face.", "If I fall flat on my face, laugh.",
                     "What if I tripped over it?", "I never tripped on it.", "I tripped over my words.",
                     "Nobody saw that coming.", "You didn't see that coming!", "He laughed so hard he cried.",
                     "You laugh too much.", "A belly laugh burns calories.", "The dust on Mars is red.",
                     "Volcanic dust settles slowly.", "Can I eat this?"):
            self.assertNotIn(self.picked(line), NEW, line)


    def test_the_whole_line_counts_not_one_beat(self):
        shots = [{"action": "idle", "beat_group": 1, "line": x} for x in ("I tripped over", "my own words")]
        D.gestures(shots)
        self.assertEqual([s["action"] for s in shots], ["idle", "idle"])

    def test_not_in_mid_air(self):
        shots = [{"action": "float_up", "line": "Up we go"}, {"action": "idle", "line": "I tripped over a cloud."},
                 {"action": "land", "line": "Down."}, {"action": "idle", "line": "I tripped over a cat."}]
        D.gestures(shots)
        self.assertEqual([s["action"] for s in shots], ["float_up", "idle", "land", "trip"])


class Written(unittest.TestCase):
    """The script writer is told about them, in both modes."""
    def test_both_prompts(self):
        import llm_lines
        import llm_writer
        for text in (llm_writer.STORY_RULES, llm_lines.writer_system("Why is the floor wet?")):
            for n in NEW:
                self.assertIn(n, text)
            self.assertIn("at most once a video", text)
        full = llm_lines.writer_system("Why is the floor wet?")
        self.assertIn("actions: ", full)
        self.assertIn("dust_off", re.search(r"actions: (.*)", full).group(1))


class Brackets(unittest.TestCase):
    def test_a_trip_can_be_a_place(self):
        for place in ("school trip", "road trip"):
            d, _ = autodirect.parse_directions(f"[@ {place}] We're off!", {"center"})
            self.assertEqual(d.get("scene"), place)
            self.assertNotIn("action", d)
        d, _ = autodirect.parse_directions("[@ kitchen jump] Hi!", {"center"})
        self.assertEqual((d["scene"], d["action"]), ("kitchen", "jump"))

    def test_face(self):
        for line, want in (("[trip] Ow!", "surprised"), ("[trip, angry] Ow!", "angry"), ("[angry, trip] Ow!", "angry"),
                           ("[loser_l] The end is near.", "smug")):
            s = directed("Hello there.\n" + line + "\nAnd then it was fine.")[1]
            self.assertEqual(s["expression"], want, line)


class AtRender(unittest.TestCase):
    def test_a_short_line_runs_until_she_lands(self):
        import run_episode as R
        shots = [{"action": "trip", "beat_group": 1, "duration": 0.5},
                 {"action": "trip", "beat_group": 1, "duration": 0.4},
                 {"action": "idle", "beat_group": 2, "duration": 0.4}, {"action": "trip", "duration": 3.0},
                 {"action": "idle", "duration": 0.6, "events": [{"who": "mom", "do": "trip"}]}]
        R.hold_falls(shots)
        self.assertEqual([s["duration"] for s in shots], [0.5, 1.1, 0.4, 3.0, 1.6])

    def test_no_trip_in_the_air(self):
        import run_episode as R
        from unittest import mock
        ep = {"set": "sky", "shots": [{"action": "trip", "line": "Oops"}]}
        def embed(sub):
            sub["set_recipe"] = {"air": "sky", "motion": "float", "marks": {"center": [0, 0]}}
        with mock.patch.object(R, "embed_set", embed):
            self.assertEqual(R.segment_episode(ep, "sky", [0], True)["shots"][0]["action"], "float")

    def test_cutaway_people_by_whole_words(self):
        import run_episode as R
        for text, want in (("a man in a striped shirt", "appear"), ("a man dancing", "dance"),
                           ("a man jumping", "jump")):
            ep = {"title": "x", "cast": {}, "shots": [{"line": "That man again", "cutaway": text}]}
            R.resolve_cutaways(ep)
            self.assertEqual(ep["shots"][0]["events"][0]["do"], want, text)


class Framing(unittest.TestCase):
    def test_hands_are_in_frame(self):
        for act, want in (("finger_poke", "waist"), ("belly_laugh", "waist"), ("dust_off", "waist"),
                          ("loser_l", "closeup")):
            shots = [{"beat_group": 0, "line": "one two", "camera": "dramatic", "action": "idle"},
                     {"beat_group": 1, "line": "one two", "action": act,
                      "camera": "closeup" if want == "waist" else "medium"}]
            D.steady_cameras(shots)
            self.assertEqual(shots[1]["camera"], want, act)


class TripIsFilmedWhole(unittest.TestCase):
    def check(self, shots, n=1):
        falls = [s for s in shots if s.get("action") == "trip"]
        self.assertGreaterEqual(len(falls), n)
        for s in falls:
            self.assertIn(s["camera"], FULL_BODY)
            self.assertEqual(s["move"], "static")
        return falls

    def test_never_close(self):
        lines = "Hello there.\n[%strip] I was running to the door.\nAnd then it was fine."
        for cam in ("", "closeup, ", "macro, ", "selfie, ", "pov, ", "low, ", "fisheye, ", "side, "):
            for simple in (False, True):
                self.check(directed(lines % cam, simple=simple))
        self.check(directed(lines % "", camera="selfie"))

    def test_a_guests_fall_too(self):
        shots = directed("Hello there.\n[+mom enter] Mom: Hi.\n[closeup, +mom trip] Watch out!\nAnd then it was fine.")
        s = next(s for s in shots if any(e["do"] == "trip" for e in s.get("events", [])))
        self.assertIn(s["camera"], FULL_BODY)

    def test_stays_down_for_the_line_and_is_up_on_the_next(self):
        shots = directed("Hello there.\n[trip] I was running to the door with a huge cake and a tiny dog in my arms."
                         "\nAnd then it was fine.", beat_words=4)
        falls = self.check(shots, 2)
        self.assertEqual(len({s["beat_group"] for s in falls}), 1)
        self.assertEqual(len({s["camera"] for s in falls}), 1)
        line = [s["action"] for s in shots if s.get("beat_group") == falls[0]["beat_group"]]
        self.assertEqual(line, ["trip"] * len(falls))
        self.assertNotEqual(shots[-1]["action"], "trip")


class Poses(unittest.TestCase):
    def test_within_limits_and_smooth(self):
        limits = {"arm": 2.2, "raise": 2.6, "rot": 2.2, "elbow": 2.4, "nod": 0.7, "lean": 0.8, "tilt": 0.5, "turn": 0.8,
                  "knee": 1.9, "leg": 1.2, "wrist": 1.1}
        for n in NEW:
            prev = None
            for f in range(96):
                p = pose(n, f / 24)
                for k, top in limits.items():
                    for key in (k, k + "L", k + "R"):
                        self.assertLessEqual(abs(p.get(key, 0.0)), top, f"{n} {key} at {f / 24:.2f}")
                        if prev:                  # nothing teleports (the springs only round it off)
                            step = abs(p.get(key, 0.0) - prev.get(key, 0.0))
                            self.assertLess(step, 0.75, f"{n} {key} at {f / 24:.2f}")
                prev = p

    def test_trip_lands_flat_bounces_and_stays_down(self):
        land = NS["TRIP_LAND"]
        self.assertEqual(pose("trip", 0.1)["pitch"], 0.0)                        # stumbling, still on her feet
        self.assertAlmostEqual(pose("trip", land)["pitch"], math.pi / 2, 2)
        self.assertLess(pose("trip", land + 0.11)["pitch"], math.pi / 2 - 0.1)   # the little bounce
        for t in (land + 0.5, 3.0, 3.99):
            self.assertAlmostEqual(pose("trip", t)["pitch"], math.pi / 2, 3)
        self.assertLessEqual(max(pose("trip", f / 48)["pitch"] for f in range(192)), math.pi / 2 + 1e-6)

    def test_she_lies_on_the_floor_not_in_it(self):
        z = NS["root_at"](pose("trip", 3.0)).z
        self.assertAlmostEqual(z, NS["FRONT"], 3)       # raised by how far her front sticks out
        self.assertEqual(NS["root_at"](NS["default_pose"]()).z, 0.0)

    def test_falls_where_there_is_room(self):
        turn, path = NS["TRIP_TURN"], NS["fall_path"]
        far = [(2.1 * math.sin(a), -2.1 * math.cos(a), 0.05) for a in (turn, -turn, 1.15, -1.15)]
        self.assertEqual(path(Vec(), [])[:2], (turn, 0.3))
        self.assertEqual(path(Vec(), [(0.9, -0.8, 0.5)])[0], -turn)                # a table, or someone, on her left
        self.assertEqual(path(Vec(), far)[1], 0.0)                                  # only a shorter fall fits
        self.assertIsNone(path(Vec(), [(0.8, -0.6, 0.5), (-0.8, -0.6, 0.5)]))
        NS["EP"]["set_recipe"] = {"indoor": True, "room": [8, 6]}                  # right beside the left wall
        self.assertEqual(path(Vec((3.3, 0.0, 0.0)), [])[0], -turn)
        NS["EP"].clear()

    def test_no_room_is_a_stumble(self):
        for t in (0.3, 0.8, 1.5, 3.0):
            p = pose("trip", t, _trip=None)
            self.assertFalse(p.get("pitch"))
        self.assertLess(abs(p["raiseR"]), 0.4)

    def test_one_fall_for_the_whole_line(self):
        segs = [dict(anim="trip", p0=Vec()), dict(anim="trip", p0=Vec(), _t0=1.0), dict(anim="idle", p0=Vec())]
        blocks = iter([[(0.9, -0.8, 0.5)], []])
        NS["set_falls"](segs, lambda s: next(blocks))
        self.assertEqual(segs[0]["_trip"], segs[1]["_trip"])
        self.assertNotIn("_trip", segs[2])

    def test_camera_ignores_the_fall(self):
        p = pose("trip", 2.0)
        self.assertEqual((p["cam_yaw"], p["fall"]), (0.0, NS["TRIP_TURN"]))

    def test_held_moves_hold_and_the_others_settle(self):
        for n in ("finger_poke", "loser_l"):
            self.assertLess(pose(n, 3.5, 9.0)["armR"], -0.4)
        for n in ("belly_laugh", "dust_off"):
            self.assertGreater(pose(n, 5.0, 9.0)["armR"], -0.2)


if __name__ == "__main__":
    unittest.main()
