"""A co-star the script brings on ("[+rosie enter]") is away until then and walks in (2026-12-17): the step was dropped, so
they stood beside her from the first frame.
python -m unittest discover tests"""
import ast
import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for p in (ROOT / "pipeline", ROOT / "web"):
    sys.path.insert(0, str(p))
sys.path.insert(0, str(ROOT / "tests"))
from test_after_hug import Vec as V3  # noqa: E402
import autodirect  # noqa: E402
import direct_places as DP  # noqa: E402
import run_episode as R  # noqa: E402

SPEAKERS = {"rosie": "puppygirl", "puppygirl": "puppygirl"}


def direct(script, **kw):
    r = autodirect.direct(script, "cafe", None, {}, speakers=dict(SPEAKERS), beat_words=4, title="t", simple=True, **kw)
    return r, [k for k, s in enumerate(r["shots"]) if s.get("arrive")]


class Directed(unittest.TestCase):
    def test_walks_in_the_shot_before_they_speak(self):
        r, at = direct("Guess what happened today, it was odd.\nNobody came in at all.\n[+rosie enter] Rosie: I need a coffee.\n"
                       "You never pay.\nRosie: I pay with love.")
        sh = r["shots"]
        first = next(k for k, s in enumerate(sh) if s.get("speaker") == "puppygirl")
        self.assertEqual(at, [first - 1])
        self.assertEqual(sh[at[0]]["arrive"], ["puppygirl"])
        self.assertIn(sh[at[0]]["camera"], autodirect.ARRIVAL_CAMS)
        self.assertNotIn("rosie", r["cast"])
        self.assertFalse([e for s in sh for e in s.get("events") or [] if e["who"] == "rosie"])
        for s in sh[:at[0]]:
            self.assertNotEqual(s.get("talk_to"), "puppygirl")
            self.assertFalse(s.get("both"))

    def test_first_line_and_a_new_place_keep_the_arrival_on_their_own_line(self):
        self.assertEqual(direct("[+rosie enter] Rosie: Good morning to you.\nWhy are you here?")[1], [0])
        r, at = direct("I was bored at home.\n[@ park] [+rosie enter] Rosie: Nice duck over there.\nThanks.")
        self.assertEqual(r["shots"][at[0]].get("speaker"), "puppygirl")

    def test_someone_already_there_does_not_come_in(self):
        self.assertEqual(direct("[+rosie wave] Look who is here.\n[+rosie enter] Rosie: Hello again.")[1], [])
        self.assertEqual(direct("Rosie: Hi.\nHello you.")[1], [])

    def test_a_line_before_their_entrance_brings_them_on_there(self):          # (enter_before_talking, as for guests)
        r, at = direct("Who ate my cake?\nRosie: Not me.\nReally?\n[+rosie enter] Rosie: Maybe me.")
        self.assertEqual(r["shots"][at[0] + 1].get("speaker"), "puppygirl")
        self.assertEqual(len(at), 1)

    def test_guests_keep_their_own_entrance(self):
        r, at = direct("Who is that?\n[+mom enter] Mom: Clean your room.\n[+rosie enter] Rosie: Yes, clean it.")
        self.assertEqual(len([e for s in r["shots"] for e in s.get("events") or [] if e["who"] == "mom"]), 1)
        self.assertEqual([r["shots"][k]["arrive"] for k in at], [["puppygirl"]])

    def test_a_cutaway_waits_for_the_next_normal_shot(self):
        sh = [{"line": "a", "talk_to": "x", "both": True}, {"line": "b", "cutaway": "duck", "arrive": ["x"]},
              {"line": "c", "camera": "closeup", "move": "follow"}, {"line": "d", "speaker": "x"}]
        DP.settle_arrivals(sh)
        self.assertEqual([s.get("arrive") for s in sh], [None, None, ["x"], None])
        self.assertEqual((sh[2]["camera"], sh[2]["move"]), ("medium", "static"))
        self.assertNotIn("talk_to", sh[0])
        self.assertNotIn("both", sh[0])

    def test_a_model_beside_her_hides_nobody(self):              # (how_it_works: eight talk_to lost for no walk)
        sh = [{"line": "a", "show": {"who": "brain"}, "arrive": ["x"]}, {"line": "b", "speaker": "x", "show": {"who": "brain"}},
              {"line": "c", "talk_to": "x", "show": {"who": "brain"}}, {"line": "d"}]
        DP.settle_arrivals(sh)
        self.assertEqual([s.get("arrive") for s in sh], [["x"], None, None, None])
        self.assertEqual(sh[2]["talk_to"], "x")

    def test_no_arrival_takes_nothing_away(self):                # they speak over the cutaway they would have come in after
        sh = [{"line": "a", "talk_to": "x", "both": True}, {"line": "b", "cutaway": "duck", "arrive": ["x"]},
              {"line": "c", "cutaway": "duck", "speaker": "x"}, {"line": "d"}]
        DP.settle_arrivals(sh)
        self.assertFalse([s for s in sh if "arrive" in s])
        self.assertEqual((sh[0]["talk_to"], sh[0]["both"]), ("x", True))

    def test_two_shot_of_others_already_here_stays(self):
        sh = [{"line": "a", "speaker": "y"}, {"line": "b", "talk_to": "y", "both": True}, {"line": "c", "arrive": ["x"]}]
        DP.settle_arrivals(sh)
        self.assertTrue(sh[1]["both"])
        self.assertEqual(sh[1]["talk_to"], "y")


class Resolved(unittest.TestCase):
    EP = {"co_stars": [{"id": "x"}]}

    def test_away_before_in_then(self):
        ep = {**self.EP, "shots": [{}, {"hug": None}, {"arrive": ["x"]}, {"speaker": "x"}]}
        R.resolve_entrances(ep)
        self.assertEqual([s.get("entrance") for s in ep["shots"]], [{"x": "away"}, {"x": "away"}, {"x": "in"}, None])

    def test_nothing_changes_without_an_arrival(self):
        for shots in ([{}, {"speaker": "x"}], [{"speaker": "x"}, {"arrive": ["x"]}], [{"hug": "x"}, {"arrive": ["x"]}],
                      [{"touch": {"by": "main", "to": "x"}}, {"arrive": ["x"]}], [{}, {"arrive": ["gone"]}]):
            ep = {**self.EP, "shots": [dict(s) for s in shots]}
            R.resolve_entrances(ep)
            self.assertEqual(ep["shots"], shots)

    def test_room_for_the_walk(self):
        shots = [{"entrance": {"x": "in"}, "beat_group": 1, "duration": 0.6}, {"beat_group": 2, "duration": 0.6},
                 {"entrance": {"x": "in"}, "beat_group": 3, "duration": 0.6}, {"beat_group": 3, "duration": 0.6}]
        R.hold_arrivals(shots)
        self.assertEqual([s["duration"] for s in shots], [R.ARRIVE_S, 0.6, 0.6, 0.6])    # mid-line the voice runs on

    def test_it_changes_the_picture(self):
        self.assertNotIn("arrive", R.SHOT_SKIP)


class Vec(V3):
    __radd__ = lambda s, o: s                     # sum([...], Vector())
    __add__ = lambda a, b: Vec(p + q for p, q in zip(a, b))
    __truediv__ = lambda s, k: Vec(p / k for p in s)
    dot = lambda a, b: sum(p * q for p, q in zip(a, b))


def blender(shot, seats=None, obst=()):
    """blender_build's way in, without Blender: an empty place (or with these round props) and one shot."""
    src = (ROOT / "pipeline" / "blender_build.py").read_text(encoding="utf-8")
    names = {"CAMS", "ENTER_CAMS", "ENTER_WALK, ENTER_TURN, ENTER_MIN", "_clear_of", "_blocked", "_route", "lerp", "entrance", "turn_z",
             "walk_time", "stands_in", "frame_all", "arrival_view", "in_frame", "cut_off", "whole_too", "BESIDE", "COVERS, APART", "side_gap", "hides", "turned_apart", "_behind_seat", "roomy_side", "off_walls", "keeps_still", "enter_way", "enter_spot", "way_len", "way_at"}
    ns = {"math": math, "Vector": lambda v=(0, 0, 0): Vec(v), "EP": {}, "WALK_MARGIN": 0.55, "SHOTS": [shot], "SEATS": seats or {},
          "STANDS": {}, "CAM_SCALE": 1.0, "ROOM_HW": 0.0, "SIDE_PAD": 1.6, "PRIMARY": "main", "OBST": list(obst), "ROOM": None, "speaker_of": lambda s: s.get("speaker") or "main",
          "seat_fwd": lambda st: 0.2}
    for n in ast.parse(src).body:
        name = n.name if isinstance(n, ast.FunctionDef) else ast.unparse(n.targets[0]).strip("()") if isinstance(n, ast.Assign) else ""
        if name in names:
            exec(ast.get_source_segment(src, n), ns)
    return ns


class WayIn(unittest.TestCase):
    HER, SPOT = Vec((0, 0, 0)), Vec((1.3, 0.4, 0))

    def test_from_just_outside_the_frame_at_a_walk(self):
        for cam in autodirect.ARRIVAL_CAMS:
            b = blender({"camera": cam, "entrance": {"x": "in"}, "duration": R.ARRIVE_S})
            way = b["enter_way"](self.SPOT, self.HER, 0, "x")
            view = b["arrival_view"](0, [self.HER, self.SPOT])
            self.assertFalse(b["in_frame"](Vec((*way[0], 0)), *view), cam)
            self.assertTrue(b["in_frame"](self.SPOT, *view), cam)
            secs = min(b["walk_time"](0, "x"), b["ENTER_TURN"] + b["way_len"](way) / b["ENTER_WALK"])
            self.assertLess(b["way_len"](way) / (secs - b["ENTER_TURN"]), 1.7, cam)

    def test_beside_the_couch_or_seated_when_there_is_no_way(self):
        shot = {"camera": "medium", "entrance": {"x": "in"}, "duration": R.ARRIVE_S, "seat": "sofa"}
        couch = {0: (Vec((0, 0, 0)), 0.0, 0.45, 0.9)}
        self.assertTrue(blender(shot, couch)["stands_in"](0, "x"))
        self.assertFalse(blender({**shot, "kiss": "x"}, couch)["stands_in"](0, "x"))
        crowd = [(s * x * 0.5, y * 0.5, 0.4) for s in (1, -1) for x in range(3, 12) for y in range(-8, 6)]
        self.assertFalse(blender(shot, couch, crowd)["stands_in"](0, "x"))


if __name__ == "__main__":
    unittest.main()
