"""After a hug the guest steps back (2026-12-17): a generic guest's big head stayed in her face for as long as they stood there.
python -m unittest discover tests"""
import math
import sys
import unittest
from collections import defaultdict
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_pigeon_1216 import Vec as V2, blender_cast  # noqa: E402

N, FPS = 30, 30          # frames a shot


class Vec(V2):
    copy = lambda s: Vec(s)
    lerp = lambda a, b, u: a + (b - a) * u
    __add__ = lambda a, b: Vec(p + q for p, q in zip(a, b))
    __sub__ = lambda a, b: Vec(p - q for p, q in zip(a, b))
    __mul__ = lambda a, k: Vec(p * k for p in a)
    __neg__ = lambda s: s * -1
    normalized = lambda s: s * (1 / s.length)
    normalize = lambda s: s.__init__(s.normalized())


def shot(*do, hug=None, speaker=None):
    return {"line": "x", "hug": hug, "speaker": speaker, "events": [{"who": "Tom", "do": d, "to": "far"} for d in do]}


HUG = shot("hug", hug="Tom")


def play(shots, at=(1.1, 0.5), taken=(), height=1.0, desk=(), board=lambda x, y: False):
    """Where Tom is at every frame, and which way he is asked to face: she stands at (0, 0), Tom starts at `at`."""
    with mock.patch("test_pigeon_1216.Vec", Vec):
        BC = blender_cast()
    info = [{"f0": 1 + N * i, "n": N} for i in range(len(shots))]
    total = N * len(shots)

    def walk(p, t, T, s):
        p["loc"], p["yaw"] = s["p0"].lerp(s["p1"], min(1.0, t / T)), 9.0
    B = BC.B = mock.MagicMock(
        SHOTS=shots, shot_info=info, FPS=FPS, TOTAL=total, MARKS={"start": at, "far": (3.0, 1.0)}, OBST=list(desk), BOARD=None, TRACKS={},
        CAST_TRACKS={}, PRIMARY="main", HUG_GAP=0.3, HUG_YAW=1.15, TALK_TURN=0.65, AUDIO_LEAD=0.15, FRONT=1.0, FRONT_BODY=1.0,
        char_loc={f: Vec() for f in range(1, total + 1)}, MOVE_ANIMS={"walk_to", "run_to", "sneak_to"}, ANIM_EXPR={})
    B.ANIMS = {**{a: lambda *a_: None for a in ("idle", "hug", "wave")}, "walk_to": walk, "run_to": walk}
    B._clear_of = lambda q: q
    B.speaker_of = lambda s: s.get("speaker") or "main"
    B.lerp_angle = lambda a, b, u: a + (b - a) * u
    B.default_pose = lambda: defaultdict(float)
    B.VRoidRig = type("Rig", (), {})
    BC.TAKEN += [(Vec((*q, 0.0)), 0.3) for q in taken]
    yaws = []
    turn = BC.blender_people.Turn.step
    with mock.patch.object(BC.blender_people.Turn, "step", lambda s, want, *a: yaws.append(want) or turn(s, want, *a)), \
            mock.patch.object(BC.blender_visuals, "in_front", lambda b, x, y, r, her: board(x, y)), \
            mock.patch("builtins.print"):
        BC.animate_person("Tom", {"start": "start", "height": height}, 1)
    return [B.CAST_TRACKS["Tom"]["loc"][f] for f in range(1, total + 1)], yaws


def apart(p):
    return round(p.length, 2)


class AfterAHug(unittest.TestCase):
    def test_steps_back_towards_where_they_stood(self):
        loc, yaw = play([HUG, shot(speaker="Tom"), shot()])
        self.assertEqual(apart(loc[N - 1]), 0.31)                      # the hug itself: pressed together
        self.assertEqual({apart(p) for p in loc[N + 15:]}, {0.75})     # there in half a second, and they stay
        self.assertGreater(loc[-1].y, 0.2)                             # on the line to their old place
        self.assertLess(max((b - a).length for a, b in zip(loc[N:], loc[N + 1:])), 0.05)
        self.assertNotIn(9.0, yaw[N:])                                 # facing her, not the way they step

    def test_a_big_one_steps_further(self):
        self.assertEqual(apart(play([HUG, shot()], height=1.2)[0][-1]), 0.9)

    def test_who_came_from_her_other_side_stays_on_this_one(self):
        loc, _ = play([HUG, shot()], at=(-1.1, 0.5))
        self.assertEqual(apart(loc[-1]), 0.75)
        self.assertGreater(min(p.x for p in loc[N:]), 0.29)            # not back through her

    def test_the_hug_lasts_her_whole_line(self):
        loc, _ = play([HUG, shot(hug="Tom"), shot()])
        self.assertEqual({apart(p) for p in loc[N:2 * N]}, {0.31})
        self.assertEqual(apart(loc[-1]), 0.75)

    def test_no_step(self):
        self.assertEqual(apart(play([shot(), HUG])[0][-1]), 0.31)                          # the video ends with the hug
        self.assertEqual({apart(p) for p in play([HUG, HUG])[0][N:]}, {0.31})              # another hug
        left = play([HUG, shot("exit")])[0]                                                # they leave from where they are
        self.assertEqual(apart(left[N]), 0.31)
        for y in (0.3, -0.6):                                                              # someone on every side
            around = [(0.9, y), (0.4, 1.2), (0.4, -1.2), (0.9, 0.9)]
            self.assertEqual(apart(play([HUG, shot()], taken=around)[0][-1]), 0.31)

    def test_round_what_stands_in_the_way(self):
        for desk in ((1.2, 0.5, 0.5), (1.1, 1.0, 0.6), (1.2, -0.4, 0.4)):                  # x, y, radius
            end = play([HUG, shot()], desk=[desk])[0][-1]
            self.assertEqual(apart(end), 0.75, desk)
            self.assertGreater(math.hypot(end.x - desk[0], end.y - desk[1]), desk[2] + 0.39, desk)
            self.assertGreater(end.x, 0)                               # still on their side of her

    def test_never_between_her_and_the_camera(self):
        end = play([HUG, shot()], desk=[(0.8, 1.0, 0.7), (1.5, 0.2, 0.5)])[0][-1]
        self.assertTrue(apart(end) == 0.31 or end.y >= 0 or end.x > 0.44, end)

    def test_not_hidden_behind_her(self):
        self.assertGreaterEqual(play([HUG, shot()], at=(0.2, 1.5))[0][-1].x, 0.45)                  # came from behind her
        self.assertEqual(apart(play([HUG, shot()], at=(0.2, 1.5), desk=[(1.2, 0.0, 0.7)])[0][-1]), 0.75)     # ... the only way

    def test_a_board_is_kept_free_if_it_can_be(self):
        end = play([HUG, shot()], board=lambda x, y: y > 0.2)[0][-1]
        self.assertEqual((apart(end), end.y <= 0.2), (0.75, True))
        self.assertEqual(apart(play([HUG, shot()], board=lambda x, y: True)[0][-1]), 0.75)          # ... but not at her face's cost

    def test_again_after_a_second_hug(self):
        self.assertEqual(apart(play([HUG, shot(), HUG, shot()])[0][-1]), 0.75)

    def test_without_a_hug_they_stand_where_they_did(self):
        self.assertEqual({tuple(p) for p in play([shot(), shot("wave"), shot()])[0]}, {(1.1, 0.5, 0.0)})


if __name__ == "__main__":
    unittest.main()
