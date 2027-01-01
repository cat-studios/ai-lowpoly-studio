"""Part 5 Desk, sub-part B: she sits at the desk (shot seat "desk") with her hands on it and gestures over it, filmed by
two desk cameras of its own; the gossip lean. Nothing else changes: couch shots, other cameras, other places.
python -m unittest discover tests"""
import ast
import contextlib
import copy
import hashlib
import io
import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
import animlib  # noqa: E402
import catalog  # noqa: E402
import ready_sets as RS  # noqa: E402
import run_episode as R  # noqa: E402
import visuals  # noqa: E402

SRC = (ROOT / "pipeline" / "blender_build.py").read_text(encoding="utf-8")
TREE = ast.parse(SRC)


class V(tuple):
    """Just enough of mathutils.Vector for the seat code."""
    def __new__(cls, xyz):
        return super().__new__(cls, (float(v) for v in xyz))

    x, y, z = (property(lambda s, i=i: s[i]) for i in range(3))

    def __add__(self, o):
        return V(a + b for a, b in zip(self, o))

    def __sub__(self, o):
        return V(a - b for a, b in zip(self, o))

    def __mul__(self, k):
        return V(a * k for a in self)

    @property
    def length(self):
        return math.sqrt(sum(a * a for a in self))

    def copy(self):
        return V(self)


def blender(names, **ns):
    """These top-level names of blender_build, run outside Blender."""
    def wanted(n):
        if isinstance(n, ast.FunctionDef):
            return n.name in names
        return isinstance(n, ast.Assign) and bool(names & {x.id for x in ast.walk(n.targets[0]) if isinstance(x, ast.Name)})
    ns = {"math": math, "Vector": V, "animlib": animlib, **ns}
    exec(compile(ast.Module([n for n in TREE.body if wanted(n)], []), "blender_build", "exec"), ns)
    return ns


def value(name):
    """A top-level constant of blender_build."""
    return blender({name})[name]


def digest(d, skip=()):
    return hashlib.md5(repr(sorted((k, v) for k, v in d.items() if k not in skip)).encode()).hexdigest()


SEATING = {"SEAT_H", "BUILTIN_SEAT", "SEAT_HALF", "NOT_SEAT", "SEAT_AWAY", "SEAT_FRONT", "KNEE_PAST", "seat_top", "seat_edge",
           "seat_fwd", "seat_place", "seat_act", "SEAT_SLOT", "KISS_SLOT", "CUDDLE_SLOT", "MOVE_ANIMS", "LAP_UP", "LAP_FWD",
           "LAP_TURN", "LAP_SIDE"}


def desk_corner():
    ep = {"set": "r_desk_corner", "title": "", "set_variant": 0}
    with contextlib.redirect_stdout(io.StringIO()):
        R.embed_set(ep)
    return ep["set_recipe"]


def seating(recipe, shots, order=("main",)):
    return blender(SEATING, EP={"set_recipe": recipe}, BUILTIN_THINGS={}, SHOTS=shots, SEATS={}, SEAT_ORDER=list(order), PRIMARY="main",
                   entrance=lambda s, w: None, stands_in=lambda si, w: False, speaker_of=lambda s: "main")


class Seat(unittest.TestCase):
    def test_the_desk_chair(self):
        ns = seating(desk_corner(), [])
        c, yaw, h, half = ns["seat_place"]("desk", V((0, 0, 0)))[:4]
        chair = next(p for p in desk_corner()["props"] if p["kind"].startswith("st_office_chair"))
        self.assertEqual((round(c.x, 3), round(c.y, 3)), tuple(chair["pos"]))
        self.assertEqual(yaw, 0.0)                                    # facing the room
        self.assertAlmostEqual(h, 0.53, places=2)

    def test_a_desk_shot_sits_with_its_hands_on_the_desk(self):
        shot = {"seat": "desk", "action": "nod", "line": "Hi"}
        ns = seating(desk_corner(), [shot])
        a, spot = ns["seat_act"]("main", 0, shot, True, [{"anim": "nod"}], V((0, 0, 0)))
        self.assertEqual((a["anim"], a["_desk"], a["_seat"] > 0.5), ("nod", True, True))
        self.assertAlmostEqual(spot.y, 2.55 - 0.05)                   # hips just in front of the chair's middle

    def test_only_she_sits_at_the_desk(self):
        shot = {"seat": "desk", "action": "idle", "line": "Hi"}
        ns = seating(desk_corner(), [shot], ("main", "rosie"))
        self.assertIsNone(ns["seat_act"]("rosie", 0, shot, False, [], V((0, 0, 0))))      # a co-star stands beside
        a, spot = ns["seat_act"]("main", 0, shot, True, [{"anim": "idle"}], V((0, 0, 0)))
        self.assertAlmostEqual(spot.x, 0.0)                           # on her chair's middle, not shoved over

    def test_no_chair_no_desk_seat(self):
        shot = {"seat": "desk", "action": "idle", "line": "Hi"}
        ns = seating({"props": [{"kind": "sofa", "pos": [0.5, 2.0], "rot": 0.0}]}, [shot])
        self.assertIsNone(ns["seat_place"]("desk", V((0, 0, 0))))
        self.assertIsNone(ns["seat_act"]("main", 0, shot, True, [{"anim": "idle"}], V((0, 0, 0))))
        self.assertIsNone(seating({}, [shot])["seat_act"]("main", 0, shot, True, [], V((0, 0, 0))))   # the Void

    def test_a_couch_shot_is_as_before(self):
        shot = {"seat": "sofa", "action": "idle", "line": "Hi"}
        rec = {"props": [{"kind": "sofa", "pos": [0.5, 2.0], "rot": 0.0}]}
        ns = seating(rec, [shot])
        a, spot = ns["seat_act"]("main", 0, shot, True, [{"anim": "idle"}], V((0, 0, 0)))
        self.assertEqual(a, {"_seat": 0.58, "_yaw": 0.0, "_side": None, "_look": 0.0, "anim": "idle"})
        self.assertEqual((round(spot.x, 3), round(spot.y, 3)), (0.5, 1.95))
        self.assertEqual(ns["seat_place"]("sofa", V((0, 0, 0)))[:3], (V((0.5, 2.0, 0)), 0.0, 0.58))

    def test_hands_on_the_desk_only_at_rest(self):
        ns = blender({"seated", "_arm_to", "SEAT_ARMS", "DESK_ARMS", "DESK_PALM", "SEAT_REST", "SEAT_TALK", "SEAT_HIP", "SIT_KNEES_IN", "SIT_LEGS_SIDE"},
                     lerp=lambda a, b, u: a + (b - a) * u, smooth=lambda u: u)

        def arms(anim, **a):
            p = {"bob": 0.0, "lean": 0.0, "turn": 0.0, "twist": 0.0, "armL": 0.3, "raiseL": 0.3, "rotL": 0.3, "elbowL": 0.3}
            ns["seated"](p, 1.0, 2.0, {"anim": anim, "a": {"_seat": 0.53, **a}}, 0.8)
            return tuple(round(p[k + "L"], 6) for k in ("arm", "raise", "rot", "elbow"))
        self.assertEqual(arms("idle", _desk=True), ns["DESK_ARMS"])
        self.assertEqual(arms("idle"), ns["SEAT_ARMS"])                # a sofa: in her lap, as before
        self.assertEqual(arms("wave", _desk=True), (0.3, 0.3, 0.3, 0.3))   # a gesture plays over the desk
        self.assertNotEqual(ns["DESK_ARMS"], ns["SEAT_ARMS"])

    def test_talking_at_the_desk_rest_keeps_the_hands_down(self):
        # (C check, 2026-12-19: secondary's talking hands lifted a forearm off the desk on every line)
        import random
        ns = blender({"seated", "_arm_to", "SEAT_ARMS", "DESK_ARMS", "DESK_PALM", "SEAT_REST", "SEAT_TALK", "SEAT_HIP", "SIT_KNEES_IN", "SIT_LEGS_SIDE",
                      "secondary", "wob", "mouth_at", "beat_at", "stress_beats", "STRESS_SKIP", "_STRESS",
                      "default_pose", "VISEMES"},
                     lerp=lambda a, b, u: a + (b - a) * u, smooth=lambda u: u, random=random, blinking=lambda tg: 0.0, Vector=lambda xyz=(0, 0, 0): V(xyz))

        def hands(anim, **a):
            p = ns["default_pose"]()
            ns["seated"](p, 1.0, 2.0, {"anim": anim, "a": {"_seat": 0.53, **a}}, 0.8)
            ns["secondary"](p, 3.0, 0.7)
            return tuple(round(p[k + s], 6) for s in "LR" for k in ("arm", "raise", "elbow"))
        rest = tuple(v for _ in "LR" for v in (ns["DESK_ARMS"][0], ns["DESK_ARMS"][1], ns["DESK_ARMS"][3]))
        self.assertEqual(hands("idle", _desk=True), rest)
        self.assertNotEqual(hands("idle"), tuple(v for _ in "LR" for v in (ns["SEAT_ARMS"][0], ns["SEAT_ARMS"][1], ns["SEAT_ARMS"][3])))  # a sofa: talking hands as before


class Furniture(unittest.TestCase):
    def poses(self, seat):
        ep = {"set": "r_desk_corner", "shots": [{"line": "Hi", "seat": seat, "action": "idle"}]}
        R.embed_set(ep)
        with contextlib.redirect_stdout(io.StringIO()):
            R.furniture_poses(ep, log=lambda m: None)
        return ep

    def test_the_desk_stays_where_it_is(self):
        ep = self.poses("desk")
        self.assertEqual((ep["set"], ep["shots"][0].get("set", ep["set"])), ("r_desk_corner", "r_desk_corner"))

    def test_a_couch_date_without_a_sofa_still_moves(self):
        self.assertEqual(self.poses("sofa")["set"], R.COUCH_SET)


# the camera tables before the desk (md5 of their other entries; CAMS: low and worm higher since 2027-01-01)
OLD = {"CAMS": "5f549a7dd7afe0b82297538cdfcb4278", "HEADROOM": "b998c99ba5bb5474ed5e5ebf67787fac",
       "FACE_AT": "d67f981847ce66cd7dec130424c43b1a"}


class Cameras(unittest.TestCase):
    DESK = ("desk_front", "desk_close")

    def test_desk_cameras_exist(self):
        cams, head = value("CAMS"), value("HEADROOM")
        for c in self.DESK:
            with self.subTest(c):
                off, aim, lens = cams[c]
                self.assertGreaterEqual(off[2], value("SEAT_CAM_Z"))   # never under the seated limit
                self.assertEqual(off[0], 0.0)                         # straight in front, the monitor out of the way
                self.assertIn(c, head)
                self.assertLessEqual(R.FACE_AT[c][2], 0.40)           # her chin in the top 40 %: room for the card below

    def test_old_cameras_unchanged(self):
        self.assertEqual(digest(value("CAMS"), self.DESK), OLD["CAMS"])
        self.assertEqual(digest(value("HEADROOM"), self.DESK), OLD["HEADROOM"])
        self.assertEqual(digest(R.FACE_AT, self.DESK), OLD["FACE_AT"])

    def test_not_a_script_camera(self):
        for c in self.DESK:
            self.assertNotIn(c, catalog.CAMERAS)

    def test_no_seated_drop_on_the_desk_cameras(self):
        def chin(**s):
            shot = {"line": "hi", "camera": "desk_close", "action": "idle", **s}
            box = R.text_boxes({"shots": [shot]}, [shot], {"fps": 30, "shots": [{"f0": 1, "n": 30}]})
            return round(box[0][6], 3)
        self.assertEqual(chin(seat="desk"), round(R.FACE_AT["desk_close"][2] + R.FACE_GAP[1], 3))
        self.assertGreater(chin(seat="sofa", camera="closeup"), R.FACE_AT["closeup"][2] + 0.27)



class Board(unittest.TestCase):
    """The monitor beside her is the picture board at the desk: the line cuts to the monitor alone, she's a voice-over."""
    END = {"kind": "words", "text": "the end", "word": "end", "where": "auto"}

    def made(self, seat="desk", camera="desk_close", sid="r_desk_corner"):
        shots = [{"line": "this is the end", "camera": camera, "beat_group": 1, "action": "idle", "seat": seat, "lead": 0.0,
                  "talk": 1.2, "duration": 1.5, "visual": dict(self.END)}]
        ep = {"title": "", "set": sid, "set_variant": 0, "start": "center", "shots": copy.deepcopy(shots)}
        with contextlib.redirect_stdout(io.StringIO()):
            R.embed_set(ep)
            R.make_visuals(ep, log=lambda m: None)
        return ep["shots"][0]

    def test_seated_at_the_desk_the_monitor_shows_it(self):
        s = self.made()
        self.assertEqual(s["visual_on"]["place"], "surface")
        self.assertTrue(s["visual_on"]["surface"]["hide"][0].startswith("st_monitor"))
        self.assertEqual((s["camera"], s["action"], s["move"], s["monitor"]), ("screen", "idle", "static", True))   # no pointing
        self.assertNotIn("aside", s)

    def test_only_from_the_cue_word_on(self):
        shots = [{"line": "so this is", "camera": "desk_close", "beat_group": 1, "action": "idle", "seat": "desk", "lead": 0.0,
                  "talk": 1.0, "duration": 1.2, "visual": dict(self.END)},
                 {"line": "the end", "camera": "desk_close", "beat_group": 1, "action": "idle", "seat": "desk", "lead": 0.0,
                  "talk": 1.0, "duration": 1.2}]
        ep = {"title": "", "set": "r_desk_corner", "set_variant": 0, "start": "center", "shots": shots}
        with contextlib.redirect_stdout(io.StringIO()):
            R.embed_set(ep)
            R.make_visuals(ep, log=lambda m: None)
        self.assertEqual([(s["camera"], bool(s.get("monitor"))) for s in ep["shots"]], [("desk_close", False), ("screen", True)])

    def test_two_in_a_row_framed_apart(self):
        shots = [{"line": f"this is the end {k}", "camera": "desk_close", "beat_group": k, "action": "idle", "seat": "desk",
                  "lead": 0.0, "talk": 1.2, "duration": 1.5, "visual": dict(self.END)} for k in (1, 2)]
        ep = {"title": "", "set": "r_desk_corner", "set_variant": 0, "start": "center", "shots": shots}
        with contextlib.redirect_stdout(io.StringIO()):
            R.embed_set(ep)
            R.make_visuals(ep, log=lambda m: None)
        self.assertEqual([(s["camera"], bool(s.get("aside"))) for s in ep["shots"]], [("screen", False), ("screen", True)])

    def test_other_seats_still_float(self):
        s = self.made(seat="chair", camera="waist")
        self.assertEqual((s["visual_on"]["place"], s["camera"]), ("float", "waist"))
        self.assertNotIn("monitor", s)

    def test_a_desk_seat_elsewhere_floats(self):
        s = self.made(sid="r_classroom")                              # only the monitor is beside her
        self.assertEqual((s["visual_on"]["place"], s["camera"]), ("float", "desk_close"))

    def test_on_camera_rules_for_everyone_else(self):
        self.assertFalse(visuals._on_camera({"camera": "waist", "seat": "sofa"}))
        self.assertFalse(visuals._on_camera({"camera": "side", "seat": "desk"}))
        self.assertTrue(visuals._on_camera({"camera": "desk_front", "seat": "desk"}))
        self.assertFalse(visuals._on_camera({"camera": "desk_front", "seat": "desk", "cutaway": "x"}))


class Gossip(unittest.TestCase):
    def test_hand_beside_her_mouth_not_in_front(self):
        hand, mouth = value("GOSSIP_HAND"), animlib.ARM["hand_at_mouth"]
        self.assertGreaterEqual(hand[1] - mouth[1], 0.25)              # the elbow out: the hand at her cheek, cupped
        self.assertGreater(value("GOSSIP_EYES"), 0.15)                 # a side-eye

    def test_a_built_in_gesture(self):
        self.assertIn("gossip_lean", catalog.ANIMS)
        self.assertIn("gossip_lean", catalog.BUILTIN_ANIMS)
        self.assertIn('"gossip_lean": a_gossip_lean', SRC)
        for w in ("gossip", "gossiping", "lean_in"):
            self.assertEqual(catalog.builtin_for(w), "gossip_lean", w)
        self.assertIn("whisper", animlib.NOT_ACTIONS)                  # a voice direction: still nothing for the body


if __name__ == "__main__":
    unittest.main()


class MonitorShot(unittest.TestCase):
    """A monitor shot doesn't show her: the picture check doesn't look for her there."""

    def test_review_skips_it(self):
        import review
        src = Path(review.__file__).read_text(encoding="utf-8")
        self.assertIn('s.get("monitor")', src)

    def test_not_text_only(self):
        self.assertNotIn("monitor", R.SHOT_SKIP)                     # it changes the frames


class DeskHands(unittest.TestCase):
    """Hands go over the desk top, never through it, and never jump there."""

    def setUp(self):
        self.ns = blender({"desk_hands", "ARM_LEN", "DESK_REACH", "DESK_DROP", "DESK_STEP", "HAND_LEN"}, FPS=30)

    def pose(self, arm, elbow, raise_=0.1):
        return {f"{c}{s}": v for s in "LR" for c, v in (("arm", arm), ("elbow", elbow), ("raise", raise_), ("rot", 0.2))}

    def run_sweep(self, arms, elbow=0.3, raise_=0.0):
        ns, state, out = self.ns, {}, []
        for a in arms:
            p = self.pose(a, elbow, raise_)
            ns["desk_hands"](p, state)
            out.append((p["armL"], p["elbowL"]))
        return out

    def inside(self, a, e):
        ns = self.ns
        a = -a
        k, k2 = ns["ARM_LEN"], ns["ARM_LEN"] + ns["HAND_LEN"]       # fingertips count
        return (k * math.sin(a) + k2 * math.sin(a + e) > ns["DESK_REACH"] + 1e-6
                and k * math.cos(a) + k2 * math.cos(a + e) > ns["DESK_DROP"] + 1e-6)

    def test_hardly_ever_inside(self):
        for e in (0.3, 0.9):                                           # into it from behind, from above
            out = self.run_sweep([-0.2 - k * 0.02 for k in range(60)] + [-1.4] * 10, e)
            self.assertLessEqual(sum(self.inside(a, e_) for a, e_ in out), 6, e)    # (while the push catches up)
            self.assertFalse(self.inside(*out[-1]))

    def test_at_rest_the_push_eases_off(self):
        # (the rest pose lies on the desk by design: hands flat on its top, 2026-12-19 still deskC/idle2.png)
        state, ns = {}, self.ns
        for _ in range(20):                                            # a gesture into the desk: pushed out
            ns["desk_hands"](self.pose(-0.4, 0.6), state)
        pushed, out = state["L"], []
        for _ in range(40):
            p = {**self.pose(-0.35, 0.6), "desk_rest": True}
            ns["desk_hands"](p, state)
            out.append(p["armL"])
        self.assertTrue(any(pushed))
        self.assertEqual(state["L"], (0.0, 0.0))                     # none at rest...
        self.assertLess(max(abs(b - a) for a, b in zip(out, out[1:])), ns["DESK_STEP"] / 30 + 1e-6)   # ...eased, no jump

    def test_rest_pose_flat_hands_palms_down(self):
        ns = blender({"seated", "_arm_to", "SEAT_ARMS", "DESK_ARMS", "DESK_PALM", "SEAT_REST", "SEAT_TALK", "SEAT_HIP", "SIT_KNEES_IN",
                      "SIT_LEGS_SIDE"}, lerp=lambda a, b, u: a + (b - a) * u, smooth=lambda u: u)
        p = {"bob": 0.0, "lean": 0.0, "turn": 0.0, "twist": 0.0}
        ns["seated"](p, 1.0, 2.0, {"anim": "idle", "a": {"_seat": 0.53, "_desk": True}}, 0.8)
        self.assertEqual((p["hand_L"], p["hand_R"], p["palmL"]), ("flat", "flat", ns["DESK_PALM"]))
        p = {"bob": 0.0, "lean": 0.0, "turn": 0.0, "twist": 0.0}
        ns["seated"](p, 1.0, 2.0, {"anim": "idle", "a": {"_seat": 0.53}}, 0.8)
        self.assertFalse({"hand_L", "palmL"} & set(p))                 # a sofa: as before

    def test_no_pops(self):
        arms = [-0.2 - k * 0.02 for k in range(60)] + [-1.4 + k * 0.02 for k in range(60)]
        out = self.run_sweep(arms)
        for (a0, e0), (a1, e1) in zip(out, out[1:]):
            self.assertLess(max(abs(a1 - a0), abs(e1 - e0)), 0.02 + self.ns["DESK_STEP"] / 30 + 1e-6)

    def test_raised_arms_left_alone(self):
        for r in (1.6, 2.25):                                          # out to the side, a pat on someone's head
            p = self.pose(-0.9, 0.3, r)
            before = dict(p)
            self.ns["desk_hands"](p, {})
            self.assertEqual(p, before)


class DeskGuest(unittest.TestCase):
    """A co-star at the desk stands on her free side, off the desk's end - never behind the monitor."""

    def spot(self, monitor_x):
        ns = blender({"desk_guest_spot", "DESK_GUEST_GAP"}, MONITOR_X=monitor_x)
        return ns["desk_guest_spot"](V((0.0, 2.5, 0.0)))

    def test_away_from_the_monitor(self):
        for mx in (0.85, -0.85):                                       # the place mirrored too
            s = self.spot(mx)
            self.assertLess(s.x * mx, 0)
            self.assertGreaterEqual(abs(s.x), 0.8)                     # outside the desk cameras' view of her
            self.assertLessEqual(abs(s.x), 1.1)                        # ... but in the wide shot
            self.assertAlmostEqual(s.y, 2.5)                           # level with her, behind the desk (its back 2.26)
