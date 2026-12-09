"""Looped data animations vary from cycle to cycle (animlib.sample), the first cycle is the one that was checked."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import animlib  # noqa: E402

LOOP = {"name": "t", "length": 1.0, "loop": True,
        "keys": [{"t": 0.0, "R": "rest", "head": ""}, {"t": 0.5, "R": "wave_up", "head": "head_tilt"},
                 {"t": 1.0, "R": "rest"}],
        "shake": [{"channel": "turn", "amount": 0.1, "speed": 6}]}


def old_sample(a, t):
    return animlib.sample(dict(a, loop=False), t % a["length"])


class Loops(unittest.TestCase):
    def test_first_cycle_as_made(self):
        for t in (0.0, 0.2, 0.5, 0.9):
            self.assertEqual(animlib.sample(LOOP, t, seed=3), old_sample(LOOP, t))

    def test_later_cycles_not_exact_repeats(self):
        a = animlib.sample(LOOP, 0.3, seed=3)
        later = [animlib.sample(LOOP, 0.3 + n, seed=3) for n in range(1, 8)]
        self.assertTrue(any(x != a for x in later))

    def test_seed_changes_it_and_is_steady(self):
        self.assertEqual(animlib.sample(LOOP, 5.3, seed=1), animlib.sample(LOOP, 5.3, seed=1))
        self.assertNotEqual(animlib.sample(LOOP, 5.3, seed=1), animlib.sample(LOOP, 5.3, seed=2))

    def test_cycles_cover_time_smoothly(self):
        prev = None
        for i in range(400):                    # 20 s at 20 fps: inside a cycle time moves forward, a little
            n, u = animlib._cycle(LOOP, i / 20, 7)
            self.assertTrue(0.0 <= u <= LOOP["length"] + 1e-9)
            if prev and prev[0] == n:
                self.assertGreaterEqual(u, prev[1])
                self.assertLess(u - prev[1], 0.07)
            prev = (n, u)
        self.assertGreater(prev[0], 10)

    def test_arm_poses_kept(self):
        for n in range(1, 6):
            v = animlib.sample(LOOP, n + 0.5, seed=4)
            self.assertAlmostEqual(v["armR"], old_sample(LOOP, 0.5)["armR"], delta=0.5)

    def test_one_shot_untouched(self):
        a = dict(LOOP, loop=False)
        self.assertEqual(animlib.sample(a, 3.0, seed=9), animlib.sample(a, 3.0))


if __name__ == "__main__":
    unittest.main()


class Polish(unittest.TestCase):
    def test_elbow_bends_first_straightens_last(self):
        self.assertGreater(animlib.joint_u("elbowR", 0.1, 2.0, 0.3), 0.3)     # bending: ahead
        self.assertLess(animlib.joint_u("elbowR", 2.0, 0.1, 0.3), 0.3)        # straightening: behind
        self.assertEqual(animlib.joint_u("armR", 0.1, 2.0, 0.3), 0.3)         # other joints: as they were

    def test_hugs_hold_gestures_settle(self):
        lib = animlib.library()
        self.assertTrue(lib["hug"].get("hold") and lib["hug_you"].get("hold"))
        self.assertFalse(lib["show_big"].get("hold"))

    def test_hug_open_is_not_a_t_pose(self):
        arm, raise_, rot, elbow = animlib.ARM["hug_open"]
        self.assertLess(raise_, 1.0)            # arms forward to the lens, not straight out to the sides


class NewGestures(unittest.TestCase):
    NEW = ["shrug", "giggle", "hands_on_hips", "impatient", "scratch_head", "phew", "fist_pump", "beckon", "shy",
           "rub_hands"]

    def test_in_the_catalog(self):
        import catalog
        for n in self.NEW:
            self.assertIn(n, catalog.ANIMS)
            self.assertNotIn(n, animlib.NOT_ACTIONS)

    def test_director_picks_them_from_words(self):
        import direct_story as D
        cases = {"I don't know, who knows?": "shrug", "Phew, that was close": "phew",
                 "Wait, what? That makes no sense": "scratch_head", "Let's go!": "fist_pump", "Hehe, gotcha": "giggle",
                 "Come here, I'll show you": "beckon", "Okay I confess, a crush": "shy",
                 "My evil plan is simple": "rub_hands", "Obviously I was right": "hands_on_hips",
                 "Hurry up already": "impatient", "No, that's wrong": "shake_head", "Yes, exactly": "nod"}
        for line, want in cases.items():
            shots = [{"action": "idle", "line": line}]
            D.gestures(shots)
            self.assertEqual(shots[0]["action"], want, line)


class ClipCheckParts(unittest.TestCase):
    """clipcheck sorts her vertex groups into the hands that test, the forearms, and the body they must stay out of."""

    def test_parts(self):
        import clipcheck as C
        self.assertEqual(C.part_of("J_Bip_R_Index2"), "R_hand")
        self.assertEqual(C.part_of("J_Bip_L_Hand"), "L_hand")
        self.assertEqual(C.part_of("J_Bip_L_LowerArm"), "L_fore")
        self.assertEqual(C.part_of("J_Bip_R_UpperArm"), "arm")
        self.assertEqual(C.part_of("J_Sec_Hair1_03"), "hair")
        self.assertEqual(C.part_of("J_Bip_C_Head"), "body")
        self.assertEqual(C.part_of("J_Bip_L_UpperLeg"), "body")


class MoreGestures(unittest.TestCase):
    """The second ten (2026-12-10): in the catalog, built in, and picked by the director from their words."""
    NEW = ["fan_self", "hand_on_heart", "giddy", "curtsy", "cup_ear", "hold_up", "heart_hands", "ta_da", "beg",
           "check_watch"]

    def test_in_the_catalog(self):
        import catalog
        for n in self.NEW:
            self.assertIn(n, catalog.ANIMS)
            self.assertNotIn(n, animlib.NOT_ACTIONS)
            self.assertNotIn(n, catalog.CAST_VERBS)

    def test_director_picks_them_from_words(self):
        import direct_story as D
        cases = {"It's so hot in here": "fan_self", "I promise, I mean it": "hand_on_heart", "I can't wait!": "giddy",
                 "Pleased to meet you, my lady": "curtsy", "What did you say?": "cup_ear",
                 "Hold up, not so fast": "hold_up", "I love you all": "heart_hands", "Ta-da, behold": "ta_da",
                 "Pretty please with a cherry": "beg", "Look at the time": "check_watch"}
        for line, want in cases.items():
            shots = [{"action": "idle", "line": line}]
            D.gestures(shots)
            self.assertEqual(shots[0]["action"], want, line)

    def test_please_alone_is_no_begging(self):
        import direct_story as D
        shots = [{"action": "idle", "line": "Please subscribe for more"}]
        D.gestures(shots)
        self.assertNotEqual(shots[0]["action"], "beg")
