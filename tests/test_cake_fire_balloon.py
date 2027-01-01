"""What the first two real videos after the repairs showed (2027-01-01): a cake as wide as a table that fell behind grandma, its fire on the
floor beside the aunt, and a balloon that stood still at "It's rising!". python -m unittest discover tests"""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest import mock

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parent.parent / "pipeline")]
import autodirect as A      # noqa: E402
import run_episode as R     # noqa: E402
from test_pigeon_1216 import Vec, blender_cast      # noqa: E402

BC = blender_cast()


class Size(unittest.TestCase):
    def wide(self, height, radius, **info):
        return 2 * radius * BC.thing_size("it", info, height, radius, bool(info.get("held")), log=lambda *a: None)

    def test_a_flat_thing_is_no_table(self):
        for height, radius in ((0.1, 0.14), (0.03, 0.25), (0.01, 0.15)):              # a cake, a pizza, a banknote
            self.assertAlmostEqual(self.wide(height, radius), 0.9, 2)

    def test_the_others_as_before(self):
        self.assertAlmostEqual(BC.thing_size("mug", {}, 0.1, 0.05, False), 5.5)         # small and not flat: 0.55 m high
        self.assertEqual(BC.thing_size("chair", {}, 0.9, 0.3, False), 1.0)
        self.assertEqual(BC.thing_size("rug", {}, 0.05, 1.5, False), 1.0)               # wide by itself: never made smaller for it
        self.assertEqual(BC.thing_size("it", {"scale": 2.0}, 0.1, 0.5, False), 2.0)


def track(events, people=(), name="cake", height=0.1, radius=0.14, what=0, **shot):
    """Where a thing is (what 2: how big), frame by frame: shots of two seconds, one event each (None = nothing), shot = what each also has."""
    ep = {"cast": {name: {"type": "thing", "def": {"kind": name, "name": name, "height": height, "radius": radius}}},
          "shots": [{**shot, "events": [dict(e, who=name)] if e else []} for e in events]}
    bc, total = blender_cast(), 60 * len(events)
    bc.B = mock.MagicMock(TOTAL=total, FPS=30, SHOTS=ep["shots"], MARKS={"front": (0.0, 0.0), "back": (0.0, 3.0)}, OBST=[], BOARD=None, TRACKS={},
                          LENS_LOOK={}, EP=ep, char_loc={f: Vec() for f in range(1, total + 1)}, smooth=lambda u: u * u * (3 - 2 * u),
                          speaker_of=lambda s: None, shot_info=[{"f0": 1 + 60 * k, "n": 60} for k in range(len(events))])
    bc.AWAY = Vec(bc.AWAY)
    bc.TAKEN[:] = [(Vec(p), 0.35) for p in people]
    with mock.patch.dict(sys.modules, {"blender_physics": mock.MagicMock(LAUNCH=3)}):
        bc.animate_thing(name, ep["cast"][name], 1)
    return bc.STOOD[name][what]


class TipOver(unittest.TestCase):
    def test_it_stands_in_front_where_you_see_it(self):
        for people in ((), ((1.1, 0.5, 0.0), (-1.1, 0.5, 0.0))):                       # alone, and with two guests beside her
            at = track([None, {"do": "tip_over"}], people)[30]
            self.assertLess(at.y, 0.0, people)
            self.assertTrue(0.5 < abs(at.x) < 1.5, people)
            for p in people:
                self.assertGreater((at - Vec(p)).length, 0.8)

    def test_also_when_it_came_on_first(self):
        at = track([{"do": "appear", "to": [0.3, 2.5]}, {"do": "tip_over"}])[50]
        self.assertLess(at.y, 0.0)

    def test_a_big_one_stays_where_it_was(self):
        self.assertGreaterEqual(track([None, {"do": "tip_over"}], name="tree", height=2.0, radius=0.9)[30].y, 0.0)


class CloseUp(unittest.TestCase):
    """The stairs of a scary story (2027-01-01) popped up tiny on their own close-up."""

    def size(self, **shot):
        return track([{"do": "appear", "cutaway": True}], name="stairs", height=1.6, radius=1.1, what=2, **shot)

    def test_a_mysterys_object_or_a_building_stands_there_from_the_cut_on(self):
        size = self.size(cut_close=True)
        self.assertEqual({round(size[f], 3) for f in range(1, 50)}, {round(size[40], 3)})
        self.assertGreater(size[1], 0.5)

    def test_also_when_it_stood_there_before(self):
        size = track([{"do": "appear", "to": [1.2, 0.5]}, {"do": "appear", "cutaway": True}], name="stairs", height=1.6, radius=1.1, what=2, cut_close=True)
        self.assertEqual({round(size[f], 3) for f in range(40, 110)}, {round(size[40], 3)})

    def test_any_other_cutaway_still_pops_in(self):
        size = self.size()
        self.assertLess(size[1], 0.1)
        self.assertGreater(size[40], 0.5)


class Rise(unittest.TestCase):
    def test_it_goes_up_and_stays_there(self):
        at = track([{"do": "appear", "to": [1.2, 0.3]}, {"do": "rise"}, None], name="balloon")
        self.assertAlmostEqual(at[59].z, 0.0)
        self.assertGreater(at[90].z, 0.2)
        self.assertAlmostEqual(at[170].z, BC.RISE)
        self.assertEqual(at[170][:2], at[59][:2])

    def events(self, line, thing="hot_air_balloon"):
        out = A.direct(f"Okay.\n[+{thing} appear object] A {thing.replace('_', ' ')}!\n{line}", "park", title="t", beat_words=4, simple=True)
        return [e["who"] for s in out["shots"] for e in s.get("events") or [] if e["do"] == "rise"]

    def test_when_she_says_so(self):
        for line in ("Look! It\u2019s rising!", "The balloon lifts off!", "And it goes up, up, up!"):
            self.assertEqual(self.events(line), ["hot_air_balloon"], line)
        for line in ("Is it rising?", "It isn't rising.", "I thought it would go up!", "My voice is rising.", "The balloon goes up in flames!",
                     "The price of the balloon went up!", "This balloon took off in 1903.", "It takes off my hat!", "It could be rising!",
                     "The balloon has a red rose on it!"):
            self.assertEqual(self.events(line), [], line)

    def test_only_what_flies(self):
        self.assertEqual(self.events("It's rising!", "bread"), [])
        self.assertEqual(self.events("It's rising!", "rocket"), ["rocket"])

    def test_once_and_never_out_of_her_hand(self):
        out = A.direct("Okay.\n[+rocket appear object] A rocket!\nIt's rising!\nIt's rising!", "park", title="t", beat_words=0, simple=True)
        self.assertEqual(sum(e["do"] == "rise" for s in out["shots"] for e in s.get("events") or []), 1)
        held = A.direct("Okay.\n[hold: kite] A kite!\nIt's rising!", "park", title="t", beat_words=0, simple=True)
        self.assertFalse([e for s in held["shots"] for e in s.get("events") or [] if e["do"] == "rise"])
        at = track([{"do": "appear", "to": [1.2, 0.3]}, {"do": "rise"}, {"do": "rise"}], name="balloon")
        self.assertAlmostEqual(at[170].z, BC.RISE)

    def test_aunt_rose_walks_in(self):
        ev = A.parse_directions("[+aunt rose enter] Hi!", [])[0]["events"]
        self.assertEqual({e["do"] for e in ev}, {"enter"})

    def test_typed(self):
        self.assertEqual(A.parse_directions("[+rocket rises] Go!", [])[0]["events"][0]["do"], "rise")


class Fire(unittest.TestCase):
    def test_the_cake_is_the_cake(self):
        """blender_fire without Blender: which object burns."""
        burned = []
        objects = {"cast_cake": NS(name="cast_cake")}
        fake = mock.MagicMock()
        fake.data.objects = objects
        with mock.patch.dict(sys.modules, {"bpy": fake, "mathutils": NS(Vector=Vec)}):
            sys.modules.pop("blender_fire", None)
            import blender_fire as F
        sys.modules.pop("blender_fire", None)
        for name, cast in (("the cake", "cake"), ("cake", "cake"), ("the chocolate cake", "cake"), ("my_cake", "cake"), ("the_old_mill", "the_old_mill"),
                           ("my snow man", None)):
            objects.clear()
            objects.update({f"cast_{c}": NS(name=f"cast_{c}") for c in (cast, "man") if c})
            with mock.patch.multiple(F, _burn=lambda root, *a: burned.append(root.name), _place=lambda root, height=None: [1], _lying=lambda *a: None,
                                     _props_named=lambda s: [], _ground_spot=lambda f: NS(name="fire_spot")):
                F.build(NS(SHOTS=[{"fire": [name]}], shot_info=[{"f0": 1, "n": 5}], TOTAL=5, EP={"cast": {"cake": {}, "man": {"type": "person"}}}, char_loc={}))
            self.assertEqual(burned.pop(), f"cast_{cast}" if cast else "fire_spot", name)
            self.assertFalse(burned)

    SCRIPT = "Okay.\n[+cake appear object] A cake!\n[fire: the cake] Oh no! The sacred flame consumed it!\nJust a sugary mess now."

    def shots(self, script=SCRIPT, words=4):
        return A.direct(script, "park", title="t", simple=True, beat_words=words)["shots"]

    def test_the_line_opens_on_it_then_cuts_to_her(self):
        """"Oh no!" was on her face, the burning cake came 2.5 s later (2027-01-01)."""
        shots = self.shots()
        k = next(i for i, s in enumerate(shots) if s.get("fire"))
        self.assertEqual(shots[k]["line"].split()[0], "Oh")
        self.assertEqual((shots[k]["camera"], shots[k]["see_fire"]), ("wide", "wide"))
        self.assertEqual(shots[k + 1]["camera"], "waist")
        self.assertEqual(sum("see_fire" in s for s in shots), 1)

    def test_not_over_her_hook_a_chosen_camera_or_a_long_line(self):
        for script, words in ((self.SCRIPT.replace("[fire", "[closeup, fire"), 4), ("[fire: the cake] Oh no! The cake!\nIt burns.", 4), (self.SCRIPT, 0),
                              (self.SCRIPT.replace("[fire", "[trip, fire"), 4), (self.SCRIPT.replace("the cake]", "window]"), 4)):
            self.assertFalse([s for s in self.shots(script, words) if "see_fire" in s], script)

    def test_what_the_camera_films(self):
        fake = mock.MagicMock()
        with mock.patch.dict(sys.modules, {"bpy": fake, "mathutils": NS(Vector=Vec)}):
            sys.modules.pop("blender_fire", None)
            import blender_fire as F
        sys.modules.pop("blender_fire", None)
        fake.data.objects = {"cast_cake": "root"}
        people = {}
        ns = NS(SHOTS=[{}, {"fire": ["cake"]}, {"fire": ["cake"]}], EP={}, shot_info=[{"f0": 1 + 10 * i, "n": 10} for i in range(3)],
                empty=lambda name, parent, at: at, TRACKS={}, CAST_TRACKS=people, ROOM_HW=5.0, _view_blocked=lambda *a: False)
        with mock.patch.multiple(F, _burning=lambda name, cast: ("cast_cake", ["root"]), _box=lambda root, fr: (Vec((1.2, -3.5, 0.0)), Vec((2.2, -2.5, 0.5)))):
            cut = F.close_up(ns, 1)
            self.assertIsNone(F.close_up(ns, 2))       # it burned before
            self.assertAlmostEqual(cut["center"].x, 1.7)
            self.assertGreater(cut["off"].z, 1.4)      # from above, never up at whoever stands behind
            self.assertGreater(cut["off"].x, 0)
            people["aunt"] = {"loc": {11: cut["center"] + cut["off"]}}
            self.assertLess(F.close_up(ns, 1)["off"].x, 0)     # round whoever stands there
            ns._view_blocked = lambda *a: True
            self.assertIsNone(F.close_up(ns, 1))


if __name__ == "__main__":
    unittest.main()
