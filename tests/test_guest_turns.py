"""Guests turn without a snap, and imported people move like everyone else (the user, 2026-12-16: "the generic guests when
rotating kept snapping back", "models like construction workers harry have only 1 animation").
python -m unittest discover tests"""
import math
import re
import sys
import textwrap
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import blender_people as P  # noqa: E402

FPS = 30
D = math.radians


def play(turn, spans):
    """spans: (degrees to face, frames, settled). Every span starts a new beat."""
    return [turn.step(D(want), k == 0, settled and k == 0) for want, n, settled in spans for k in range(n)]


def biggest_step(yaws):
    return max(abs(math.degrees(b - a)) for a, b in zip(yaws, yaws[1:]))


class Turning(unittest.TestCase):
    def test_a_turn_eases_and_arrives(self):
        y = play(P.Turn(FPS), [(0, 5, False), (60, 30, False), (0, 30, False)])
        self.assertLess(biggest_step(y), 10)                        # (60 degrees in one frame before)
        self.assertAlmostEqual(math.degrees(y[5 + 12]), 60, 3)      # there within 0.3-0.5 s
        self.assertLess(math.degrees(y[5 + 8]), 59)
        self.assertAlmostEqual(math.degrees(y[-1]), 0, 3)

    def test_stays_turned_over_beats(self):
        y = play(P.Turn(FPS), [(50, 10, False)] * 5)
        self.assertEqual({round(math.degrees(v), 6) for v in y}, {50.0})

    def test_a_beat_shorter_than_the_turn(self):
        y = play(P.Turn(FPS), [(0, 3, False), (90, 4, False), (90, 30, False), (-40, 5, False), (90, 30, False)])
        self.assertLess(biggest_step(y), 20)
        self.assertAlmostEqual(math.degrees(y[-1]), 90, 3)

    def test_the_short_way_round(self):
        y = play(P.Turn(FPS), [(170, 5, False), (-170, 30, False)])
        self.assertGreaterEqual(min(y), D(169.9))                   # over 180, not back through 0
        self.assertAlmostEqual(math.degrees(y[-1]), 190, 3)         # (-170: no jump in the number either)
        self.assertLess(biggest_step(y), 4)

    def test_half_a_circle_is_no_spin(self):
        y = play(P.Turn(FPS), [(0, 5, False), (180, 40, False)])
        self.assertLess(biggest_step(y), 10.5)                      # (22 a frame, 24 on top of the arrival's own turn)
        self.assertAlmostEqual(math.degrees(y[5 + 27]), 180, 3)     # there in 0.9 s

    def test_settled_after_a_hug(self):
        y = play(P.Turn(FPS), [(-66, 20, False), (30, 5, True)])
        self.assertAlmostEqual(math.degrees(y[20]), 30, 6)

    def test_a_hug_inside_one_line_is_eased(self):
        code = re.search(r'^ +hugged = .*?(?=^ +if )', (Path(P.__file__).parent / "blender_cast.py").read_text(encoding="utf-8"), re.S | re.M).group(0)
        info = [{"f0": 1, "n": 20}, {"f0": 21, "n": 30}]
        hug = {"f0": 5, "n": 16, "anim": "hug", "hug_yaw": D(-66), "present": True}

        def after(a, b, **seg):
            shots = [{"beat_group": a}, {"beat_group": b}]
            ns = {"s": {**hug, **seg}, "blender_people": P, "B": mock.Mock(SHOTS=shots, shot_info=info)}
            exec(textwrap.dedent(code), ns)
            return biggest_step(play(P.Turn(FPS), [(-66, 20, False), (-17, 30, ns["turned"])]))
        self.assertLess(after(3, 3), 10)                            # beats of one line, no cut (49 degrees in one frame before)
        for a, b in ((3, 4), (None, None), (3, None)):
            self.assertAlmostEqual(after(a, b), 49, 3)              # a real cut: they simply stand there
        self.assertAlmostEqual(after(3, 3, gone_after=True), 49, 3)

    def test_a_storyboard_at_two_frames_a_second(self):
        y = play(P.Turn(2), [(0, 2, False), (60, 1, False)])
        self.assertAlmostEqual(math.degrees(y[-1]), 60, 3)


class OnABoardLine(unittest.TestCase):
    """Who speaks beside a board or screen was filmed from behind or in profile."""
    code = textwrap.dedent(re.search(r'^ +face = s\["hug_yaw"\].*?(?=^ +p\["yaw"\] =)', (Path(P.__file__).parent / "blender_cast.py")
                                     .read_text(encoding="utf-8"), re.S | re.M).group(0))

    def face(self, camera, speaker="Tom", frame=0, **seg):
        shots = [{"camera": "waist", "speaker": "Tom"}, {"camera": camera, "speaker": speaker}]
        ns = {"s": {"p0": (0, 0), "y0": 0.0, **seg}, "fr": frame, "who": "Tom", "share": 0.6, "yaw_to": lambda *a: 9.0, "her": lambda fr: None,
              "facing": lambda at, fr, share: share * D(90), "B": mock.Mock(
                  SHOTS=shots, shot_info=[{"f0": 0, "n": 10}, {"f0": 10, "n": 40}], speaker_of=lambda s: s.get("speaker"))}
        exec(self.code, ns)
        return math.degrees(ns["face"])

    def test_half_as_far_turned(self):
        self.assertAlmostEqual(self.face("screen", frame=12), 27)
        self.assertAlmostEqual(self.face("waist", frame=12), 54)
        self.assertAlmostEqual(self.face("screen", speaker="main", frame=12), 54)              # listening: to her, as before
        self.assertAlmostEqual(self.face("screen", frame=12, hug_yaw=D(-66)), -66)

    def test_eases_into_it(self):
        t = P.Turn(FPS)
        self.assertLess(biggest_step([t.step(D(self.face("screen", frame=f)), f in (0, 10)) for f in range(50)]), 10)


SIDES = [b + s for s in ("L", "R") for b in ("UpperArm.", "LowerArm.", "UpperLeg.", "LowerLeg.", "Foot.", "Shoulder.")]
BODY = ["Body", "Hips", "Abdomen", "Torso", "Neck", "Head"] + SIDES


class Skeletons(unittest.TestCase):
    def test_the_library_s_people(self):
        for hand, root in (("Wrist.", ["Root", "Chest"]), ("Palm.", ["Bone"])):        # Harry's pack, the Animated Men
            got = P.bones_of(root + BODY + [hand + "L", hand + "R"])
            self.assertEqual((got["armL"], got["kneeR"], got["handL"], got["hips"]),
                             ("UpperArm.L", "LowerLeg.R", hand + "L", "Body"))

    def test_hands_are_not_needed(self):
        self.assertNotIn("handL", P.bones_of(BODY))

    def test_an_unknown_skeleton_is_left_alone(self):
        self.assertIsNone(P.bones_of(["Root", "Torso", "Neck", "Head"]))                        # a flying enemy
        self.assertIsNone(P.bones_of([b for b in BODY if "Arm" not in b]))                      # a mech: no arms
        self.assertIsNone(P.bones_of([]))

    def test_swapped_gestures_exist(self):
        import catalog
        swap = {**P.SWAP, **P.SWAP_ALL}
        self.assertLessEqual(set(swap) | set(swap.values()), set(catalog.BUILTIN_ANIMS))
        self.assertFalse(set(swap) & set(swap.values()))

    def test_fingers(self):
        self.assertEqual(P.finger_of("Pinky2.R"), ("Little", "R"))
        self.assertEqual(P.finger_of("Fingers.L"), ("Middle", "L"))
        for n in ("Index3.L_end", "Index4.L", "Wrist.L", "MiddleHand.L"):
            self.assertIsNone(P.finger_of(n))


class Eased(unittest.TestCase):
    """A hand kept out of the head: nothing lost, no jump, nothing over a cut, any frame rate."""
    FIX = {f: (0.6, 0, 0, 0, 0, 0) for f in range(20, 26)}

    def test_no_jump_and_never_less(self):
        out = P.eased(self.FIX, {1}, 60, 3)
        row = [out.get(f, (0,))[0] for f in range(1, 61)]
        self.assertLess(max(abs(b - a) for a, b in zip(row, row[1:])), 0.1)
        self.assertTrue(all(out[f][0] > 0.599 for f in self.FIX))
        self.assertEqual((min(out), max(out)), (14, 31))

    def test_stops_at_a_cut(self):
        out = P.eased(self.FIX, {1, 20, 26}, 60, 3)
        self.assertEqual(sorted(out), sorted(self.FIX))

    def test_a_storyboard_keeps_the_exact_ones(self):
        self.assertEqual(P.eased(self.FIX, {1}, 60, 0), self.FIX)


class Picked(unittest.TestCase):
    """Who may be picked as a guest, and which actors move."""
    def setUp(self):
        import imported
        self.IM = imported
        names = ("Female Sitting", "Female Running", "Female PickingUp", "Female Standing Hips")
        pack = {"id": "x", "name": "Posed", "models": [
            {"id": n, "name": n, "status": "ok", "category": "People", "file": "x.fbx", "format": "fbx", "height": 1.7,
             "width": 0.6, "depth": 0.4} for n in names]}
        for m, cat in (("wall", "Building parts"), ("Dragon", "Fantasy & creatures")):
            pack["models"].append(dict(pack["models"][0], id=m, name=m, category=cat))
        patcher = mock.patch.object(imported, "packs", lambda *a, **k: [pack])
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_nobody_frozen_in_a_pose(self):
        for who in ("mom", "seated woman", "running woman"):
            self.assertEqual(self.IM.person_def(who)["name"], "Female Standing Hips", who)

    def test_unless_the_script_names_that_model(self):
        self.assertEqual(self.IM.person_def("female_running")["name"], "Female Running")

    def test_a_wall_stands_still(self):
        import actors
        still = {m: actors.imported_def({"id": "a", "model_id": m}).get("still") for m in ("wall", "Dragon", "Female Sitting")}
        self.assertEqual(still, {"wall": True, "Dragon": False, "Female Sitting": False})


if __name__ == "__main__":
    unittest.main()
