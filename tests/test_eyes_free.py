"""Her hands never cover her eyes and glasses (2026-12-25): scared, and no talking hand while she thinks or kneels.
python -m unittest discover tests"""
import math
import random
import unittest

from test_desk_seat import V, animlib, blender

NS = blender({"a_think", "a_kneel", "a_scared", "a_idle", "a_angry", "settle", "secondary", "seated", "_arm_to", "default_pose", "bend", "wob",
              "mouth_at", "beat_at", "stress_beats", "STRESS_SKIP", "_STRESS", "KNEEL_TURN", "KNEEL_DROP", "SEAT_ARMS",
              "DESK_ARMS", "DESK_PALM", "SEAT_REST", "SEAT_HIP", "SEAT_TALK", "line_hands", "SIT_KNEES_IN", "SIT_LEGS_SIDE"},
             lerp=lambda a, b, u: a + (b - a) * u, smooth=lambda u: u, random=random, vary=lambda seg: (0.0, 1.0, 0.0, 0.5), blinking=lambda tg: 0.0, FPS=30,
             env=lambda *a: 1.0, hip_height=lambda: 0.8, Vector=lambda xyz=(0, 0, 0): V(xyz))
ARMS = [c + s for c in ("arm", "raise", "rot", "elbow") for s in "LR"]


def arms(anim, talk_t, sit=False):
    """Her arms 1 s into the animation, talk_t s into her line (None = silent)."""
    seg = {"anim": anim, "a": {"_seat": 0.53}, "p0": V((0, 0, 0)), "f0": 1}
    p = NS["default_pose"]()
    NS["a_" + anim](p, 1.0, 3.0, seg)
    if sit:
        NS["seated"](p, 1.0, 3.0, seg, 0.8)
    NS["secondary"](p, 3.0, talk_t)
    return [round(p[c], 6) for c in ARMS]


class EyesFree(unittest.TestCase):
    def test_no_talking_hand_comes_up(self):
        for anim, sit in (("think", False), ("think", True), ("kneel", False), ("scared", False), ("scared", True)):
            for t in (0.2, 0.9, 1.7, 2.6):
                self.assertEqual(arms(anim, t, sit), arms(anim, None, sit), (anim, sit, t))

    def test_the_hands_stay_under_her_eyes(self):
        # her wrist over her shoulder, upper arm and forearm 0.24 m each: 6 cm at most now, 13-14 cm in the poses that hid her eyes
        for anim in ("think", "scared", "kneel"):
            a = dict(zip(ARMS, arms(anim, 0.9)))
            for s in "LR":
                up, el = -a["arm" + s], a["elbow" + s] + 0.25
                self.assertLess(-0.24 * math.cos(up) - 0.24 * math.cos(up + el), 0.1, (anim, s))

    def test_the_other_arm_lies_across_her_while_she_thinks(self):
        # pointing at the lens it was 0.34 m out before her shoulder: over her eye in a selfie, at her chin from below
        a = dict(zip(ARMS, arms("think", 0.9)))
        up, el, rot = -a["armL"], a["elbowL"] + 0.25, a["rotL"]
        self.assertLess(0.24 * (math.sin(up) + math.sin(up) * math.cos(el) + math.cos(up) * math.sin(el) * math.cos(rot)), 0.27)

    def test_from_her_lap_the_talking_hand_stays_low(self):
        """It came up over her eye (2027-01-01): her wrist at most 8 cm over her shoulder, also on the liveliest line."""
        for anim in ("idle", "angry"):
            seg = {"anim": anim, "a": {"_seat": 0.53}, "p0": V((0, 0, 0)), "f0": 1}
            tops = []
            for k in range(60):
                p = NS["default_pose"]()
                NS["a_" + anim](p, 1.0, 3.0, seg)
                NS["seated"](p, 1.0, 3.0, seg, 0.8)
                NS["line_hands"](p, seg)
                NS["secondary"](p, 3.0, k / 20)
                up, el = -p["armR"], p["elbowR"] + 0.25
                tops.append(-0.24 * math.cos(up) - 0.24 * math.cos(up + el))
            self.assertLess(max(tops), 0.08, anim)

    def test_standing_calmly_she_still_talks_with_her_hands(self):
        self.assertNotEqual(arms("idle", 0.9), arms("idle", None))


if __name__ == "__main__":
    unittest.main()
