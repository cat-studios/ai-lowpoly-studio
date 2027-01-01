"""The method, sub-part D: the Void. A fake-out told face to face loses its place on its turn word (method.void, run_episode
place_void), stays quiet, and a [walk_off] line walks her off, shows the empty stage and walks her back (method.walk_off,
run_episode hold_walks; Blender: blender_void).
python -m unittest discover tests"""
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "pipeline"), str(ROOT / "web")]
import make_web  # noqa: E402
import method  # noqa: E402
import pet  # noqa: E402
import run_episode  # noqa: E402

FAKEOUT = """Hello you, I made you something special.
I worked on it all night...
Well but actually I ate it, nya.
[walk_off] Hang on a sec.
Oops, that was not me."""


def no_ai(url, model, system, user, *a, **k):
    raise OSError("no AI in tests")


def run(script=FAKEOUT, staging="face_to_face", shape="fakeout"):
    b = {"script": script, "set": "auto", "title": "A gift for you", "template": "method", "shape": shape, "cast": {}}
    with mock.patch("llm.chat_json", no_ai), mock.patch.object(method, "last_staging", return_value=""), \
            mock.patch.object(make_web.S, "load_character", return_value={"name": "Mika"}), \
            mock.patch.object(method, "pick_staging", return_value=staging):
        return make_web.direct_script(b, "reuse", True)[0]


class Planned(unittest.TestCase):
    def test_a_fakeout_face_to_face_gets_one_void_on_the_turn_word(self):
        res = run(FAKEOUT.replace("[walk_off] ", ""))
        voids = [(k, s["void"]) for k, s in enumerate(res["shots"]) if s.get("void")]
        self.assertEqual(voids, [(2, {"share": round(1 / 7, 3)})])      # "Well [but] actually I ate it, nya."
        self.assertEqual(res["captions"], {"style": "phrase"})

    def test_no_turn_word_the_line_after_the_pause(self):
        res = run(FAKEOUT.replace("Well but actually", "Then").replace("[walk_off] ", ""))
        self.assertEqual([k for k, s in enumerate(res["shots"]) if s.get("void")], [2])
        self.assertEqual(res["shots"][2]["void"], {"share": 0.0})

    def test_other_shapes_and_stagings_none(self):
        for shape, staging in (("story", "face_to_face"), ("fakeout", "stage"), ("fakeout", "on_location")):
            res = run(staging=staging, shape=shape)
            self.assertFalse([s for s in res["shots"] if s.get("void")], (shape, staging))
            self.assertNotIn("captions", res)

    def test_quiet_and_in_the_void_to_the_end(self):
        shots = [{"line": "One.", "visual": {"kind": "number"}, "hud": [{"kind": "label"}]},
                 {"line": "Two...", "light": "night"},
                 {"line": "But no.", "light": "stage"},
                 {"line": "Three.", "light": "lights_on", "set": "park", "hud": [{"kind": "meter"}]},
                 {"line": "Four.", "visual": {"kind": "icon"}}]
        self.assertTrue(method.void(shots, ["her", "her", "twist", "her", "her"], "fakeout", "face_to_face"))
        self.assertFalse(any(s.get("visual") or s.get("hud") for s in shots))
        self.assertNotIn("light", shots[2])                 # the place goes on the word, not at the line's start
        self.assertEqual([s.get("light") for s in shots[3:]], ["stage", "stage"])
        self.assertNotIn("set", shots[3])                   # (no other place after it)
        self.assertEqual(shots[1]["light"], "night")
        plain = [{"line": "One."}, {"line": "Two."}, {"line": "Three."}]
        self.assertFalse(method.void(plain, ["her"] * 3, "fakeout", "face_to_face"))     # (no turn, no pause: none)
        self.assertFalse(method.void(plain, ["her"] * 2, "fakeout", "face_to_face"))     # (jobs that don't fit: none)

    def test_never_on_someone_elses_line_or_a_cutaway_the_next(self):
        for extra in ({"speaker": "rosie"}, {"cutaway": "cake"}):
            shots = [{"line": "One..."}, {"line": "But no.", **extra}, {"line": "Two."}]
            self.assertTrue(method.void(shots, ["her", "twist", "her"], "fakeout", "face_to_face"), extra)
            self.assertEqual([k for k, s in enumerate(shots) if s.get("void")], [2], extra)     # her next line
        shots = [{"line": "One..."}, {"line": "But no.", "speaker": "rosie"}]
        self.assertFalse(method.void(shots, ["her", "twist"], "fakeout", "face_to_face"))     # (none left: none)

    def test_void_is_in_the_picture_key(self):
        self.assertFalse({"void", "void_t", "empty", "walk_off", "walk_in"} & run_episode.SHOT_SKIP)


class WalkOff(unittest.TestCase):
    def test_three_shots(self):
        res = run()
        s = res["shots"]
        self.assertEqual(len(s), 6)
        self.assertTrue(s[3]["walk_off"])
        self.assertEqual({k: s[4][k] for k in ("line", "empty", "duration")}, {"line": "", "empty": True,
                                                                               "duration": method.EMPTY_S})
        self.assertTrue(s[5]["walk_in"])
        for k in (3, 4, 5):
            self.assertEqual((s[k]["camera"], s[k]["move"]), ("wide", "static"), k)

    def test_once_and_never_on_the_last_line(self):
        shots = [{"line": "A.", "walk_off": True}, {"line": "B.", "walk_off": True}, {"line": "C."}]
        method.walk_off(shots)
        self.assertEqual([bool(s.get("walk_off")) for s in shots], [True, False, False, False])
        last = [{"line": "A."}, {"line": "B.", "walk_off": True}]
        method.walk_off(last)
        self.assertEqual(last, [{"line": "A."}, {"line": "B."}])

    def test_not_in_a_fall_or_into_someone_elses_line(self):
        for a, b in (({"action": "trip"}, {}), ({}, {"speaker": "rosie"}), ({"cutaway": "cake"}, {})):
            shots = [{"line": "A.", "walk_off": True, **a}, {"line": "B.", **b}]
            method.walk_off(shots)
            self.assertEqual(len(shots), 2, (a, b))
            self.assertNotIn("walk_off", shots[0])

    def test_the_render_makes_room_for_both_walks(self):
        shots = [{"line": "A.", "walk_off": True, "duration": 2.0, "lead": 0.3},
                 {"line": "", "empty": True, "duration": 1.0},
                 {"line": "B.", "walk_in": True, "duration": 2.0, "lead": 0.3}]
        run_episode.hold_walks(shots)
        W = run_episode.blender_void.WALK_S
        self.assertEqual([s["duration"] for s in shots], [2.0 + W, 1.0, 2.0 + W])
        self.assertEqual((shots[0]["lead"], shots[2]["lead"]), (0.3, round(0.3 + W, 3)))   # the voice waits for her

    def test_a_walk_off_directed_before_the_void_stays(self):
        shots = [{"line": "A.", "walk_off": True, "duration": 2.0}, {"line": "B.", "duration": 2.0}]   # (no empty shot)
        run_episode.hold_walks(shots)
        self.assertEqual([s["duration"] for s in shots], [2.0, 2.0])

    def test_old_shots_untouched(self):
        shots = [{"line": "A.", "duration": 2.0, "lead": 0.3}]
        run_episode.hold_walks(shots)
        run_episode.place_void(shots)
        self.assertEqual(shots, [{"line": "A.", "duration": 2.0, "lead": 0.3}])


class Timed(unittest.TestCase):
    def test_void_t_from_the_word_said(self):
        s = {"line": "Well but actually I ate it, nya.", "void": {"share": round(1 / 7, 3)}, "lead": 0.5, "talk": 2.0,
             "word_t": [0.0, 0.3, 0.5, 0.9, 1.0, 1.2, 1.5]}
        run_episode.place_void([s])
        self.assertEqual(s["void_t"], 0.8)

    def test_void_at_share_when_translated(self):
        # the English line had 7 words, the turn on the 2nd; said in Lithuanian (5 words) it lands at the same share
        s = {"line": "Na bet iš tikrųjų suvalgiau", "line_src": "Well but actually I ate it, nya.",
             "void": {"share": round(1 / 7, 3)}, "lead": 0.5, "talk": 2.0, "word_t": [0.0, 0.4, 0.7, 1.1, 1.6]}
        run_episode.place_void([s])
        self.assertEqual(s["void_t"], 0.9)               # word 1 of 5 (1/7 x 5 = 0.71 -> the 2nd word, "bet")

    def test_no_word_times_spread_over_the_talk(self):
        s = {"line": "Well but actually I ate it, nya.", "void": {"share": 0.5}, "lead": 0.5, "talk": 2.0}
        run_episode.place_void([s])
        self.assertEqual(s["void_t"], 1.5)


BV = run_episode.blender_void


class InBlender(unittest.TestCase):
    """blender_void's helpers (no Blender needed)."""
    def test_the_void_frame(self):
        info = [{"f0": 1, "n": 30}, {"f0": 31, "n": 60}]
        self.assertEqual(BV.void_frame([{}, {"void_t": 1.0}], info, 30), 61)
        self.assertEqual(BV.void_frame([{}, {"void_t": 9.0}], info, 30), 90)      # (never past its shot)
        self.assertIsNone(BV.void_frame([{}, {}], info, 30))

    def test_the_off_mark_is_out_of_the_wide_frame(self):
        for her in ((0.0, 0.0), (1.2, -0.5), (-2.0, 1.0)):
            x, y = BV.off_mark(her)
            self.assertFalse(BV.in_wide(x - her[0]), her)
            self.assertEqual(y, her[1])
            self.assertGreater((x - her[0]) * (her[0] or 1), 0, her)        # on her side of the room

    def test_a_10_by_8_room_keeps_it_inside_the_side_wall(self):
        x, _ = BV.off_mark((2.0, 0.0), room_hw=5.0)
        self.assertEqual(x, 5.0 - BV.WALL_IN)
        self.assertFalse(BV.in_wide(x - 2.0))

    def test_no_way_out_drops_the_walk_off(self):
        self.assertIsNone(BV.off_mark((0.0, 0.0), room_hw=2.5))           # a 5 m wide room: still in the picture
        self.assertIsNone(BV.off_mark((0.0, 0.0), wall=lambda a, b: 2.0))  # a map wall 2 m away on both sides

    def test_things_along_the_wall_and_the_other_side(self):
        cupboard = (3.0, 4.6, -1.0, 1.0)                                    # along the right wall, in her way
        x, _ = BV.off_mark((1.0, 0.0), room_hw=5.0, blocks=[cupboard])
        self.assertEqual(x, round(1.0 - (BV.WIDE_K * BV.WIDE_D + BV.OFF_PAST), 3))    # the left side then
        far = (3.0, 4.6, 3.0, 5.0)                                          # further back: not in her way
        self.assertEqual(BV.off_mark((1.0, 0.0), room_hw=5.0, blocks=[far])[0], 4.16)

    def test_specks_drift(self):
        import blender_fx
        fx = blender_fx.FX[BV.SPECKS]
        self.assertEqual((fx["shape"], fx["n"], fx["vel"], fx["size"], fx["unlit"]),
                         ("ico", 40, (0, 0, 0.05), (0.02,) * 3, True))
        self.assertNotIn(BV.SPECKS, blender_fx.ALIASES.values())


class Checked(unittest.TestCase):
    """The checker's findings (2026-12-18)."""
    TW = ["her", "her", "twist", "her", "her"]

    def shots(self, **at):
        out = [{"line": "One."}, {"line": "Two..."}, {"line": "But no."}, {"line": "Three."}, {"line": "Four."}]
        for k, extra in at.items():
            out[int(k[1:])].update(extra)
        return out

    def test_no_end_bookend_after_the_void(self):
        ep = {"set": "cafe", "home_bookend": "end", "shots": [{"line": "Hi."}, {"line": "But no.", "void": {"share": 0}}]}
        self.assertEqual(run_episode.home_bookends(ep, {}), 0)
        ep["shots"][1].pop("void")
        self.assertEqual(run_episode.home_bookends(ep, {}), 1)

    def test_the_void_keeps_its_own_place(self):
        s = self.shots(s2={"set": "park"}, s3={"set": "cafe"})
        method.void(s, self.TW, "fakeout", "face_to_face")
        self.assertEqual([x.get("set") for x in s[2:]], ["park", "park", "park"])

    def test_not_on_a_phone_or_desktop_line(self):
        for extra in ({"phone": "lock"}, {"desk": "on"}):
            s = self.shots(s2=extra)
            self.assertTrue(method.void(s, self.TW, "fakeout", "face_to_face"))
            self.assertEqual([k for k, x in enumerate(s) if x.get("void")], [3], extra)    # the next free line

    def test_never_on_or_before_a_seat(self):
        s = self.shots(s4={"seat": "sofa"})
        self.assertFalse(method.void(s, self.TW, "fakeout", "face_to_face"))          # (the last line sits: none)
        s = self.shots(s3={"seat": "sofa"})
        self.assertTrue(method.void(s, self.TW, "fakeout", "face_to_face"))
        self.assertEqual([k for k, x in enumerate(s) if x.get("void")], [4])         # after the seat
        s = self.shots(s2={"action": "sit"})
        self.assertTrue(method.void(s, self.TW, "fakeout", "face_to_face"))
        self.assertEqual([k for k, x in enumerate(s) if x.get("void")], [3])

    def test_walk_off_not_on_a_seat_hug_held_thing_or_a_fall_back(self):
        cases = (({"seat": "sofa"}, {}), ({"hug": "mom"}, {}), ({"action": "kiss"}, {}), ({}, {"action": "trip"}),
                 ({"events": [{"who": "cup", "do": "hold"}]}, {}))
        for a, b in cases:
            shots = [{"line": "A.", "walk_off": True, **a}, {"line": "B.", **b}]
            method.walk_off(shots)
            self.assertEqual(len(shots), 2, (a, b))
        put_down = [{"line": "Z.", "events": [{"who": "cup", "do": "hold"}]},
                    {"line": "A.", "walk_off": True, "events": [{"who": "cup", "do": "drop"}]}, {"line": "B."}]
        method.walk_off(put_down)
        self.assertEqual(len(put_down), 4)

    def test_no_way_out_is_known_before_the_timing(self):
        def ep(room):
            return {"set": "x", "start": "center", "set_recipe": {"indoor": True, "room": room, "marks": {"center": [0, 0]}},
                    "shots": [{"line": "A.", "walk_off": True}, {"line": "", "empty": True},
                              {"line": "B.", "walk_in": True}]}
        narrow, wide = ep([5.0, 8.0]), ep([10.0, 8.0])
        run_episode.stuck_walks(narrow, log=lambda *a: None)
        run_episode.stuck_walks(wide, log=lambda *a: None)
        self.assertEqual(narrow["shots"], [{"line": "A."}, {"line": "B."}])
        self.assertEqual(len(wide["shots"]), 3)
        game = ep([10.0, 8.0])
        game["set_recipe"]["map"] = "maps/x.bsp"                 # a game map: its walls only Blender knows
        run_episode.stuck_walks(game, log=lambda *a: None)
        self.assertEqual(game["shots"], [{"line": "A."}, {"line": "B."}])

    def test_things_beside_her_go_with_the_place(self):
        cast = {"cake": {"type": "thing"}, "cup": {"type": "thing"}, "mom": {"type": "person"}, "box": {"type": "thing"}}
        shots = [{"events": [{"who": "cake", "do": "appear"}, {"who": "cup", "do": "hold"}]}, {"void_t": 1.0},
                 {}, {"events": [{"who": "box", "do": "appear"}]}]
        self.assertEqual(BV.thing_plan(shots, cast, 1), {"cake": None, "box": 3})


class Keyed:
    """A Blender thing that remembers its keys; at() = its value there, eased in between like Blender does (or anything else would)."""
    def __init__(self, **k):
        self.__dict__.update(k, keys={})

    def keyframe_insert(self, path, frame):
        self.keys.setdefault(path, {})[frame] = getattr(self, path)

    def at(self, path, frame):
        k = self.keys[path]
        a, b = max(f for f in k if f <= frame), min((f for f in k if f >= frame), default=max(k))
        return k[a] if a == b or k[a] == k[b] else k[a] + (k[b] - k[a]) * (frame - a) / (b - a)


class Spotlight(unittest.TestCase):
    """blender_void.apply on a light that already goes with her (blender_lights.build)."""
    INFO = [{"f0": 1, "n": 200}, {"f0": 201, "n": 72}, {"f0": 273, "n": 30}, {"f0": 303, "n": 90}]
    HOME = types.SimpleNamespace(x=0.5, y=1.0)

    def setUp(self):
        self.con = Keyed()
        self.light = Keyed(name="stage_light0", type="LIGHT", constraints=types.SimpleNamespace(new=lambda kind: self.con))
        self.her = lambda f: (self.HOME.x + 3.2 * max(0, min(1, (f - 200) / 72)), self.HOME.y, 0)       # she walks off in shot 2
        for f in range(1, 393):
            self.light.location = self.her(f)
            self.light.keyframe_insert("location", f)
        bpy = types.SimpleNamespace(data=types.SimpleNamespace(objects=[self.light]))
        BV.apply(types.SimpleNamespace(bpy=bpy, EP={}, VOID_F=None, SHOTS=[{}, {"walk_off": True}, {"empty": True}, {"walk_in": True}], shot_info=self.INFO,
                                       WALK_OFF={"home": self.HOME, "ok": True}, empty=lambda *a: a, Vector=lambda v: types.SimpleNamespace(x=0, y=0, z=5)))

    def test_over_her_while_she_walks_off_and_back(self):
        for f in (*range(1, 273), *range(303, 393)):
            self.assertEqual((self.con.at("influence", f), self.light.at("location", f)), (0, self.her(f)), f)

    def test_still_on_the_empty_stage(self):
        for f in range(273, 303):
            self.assertEqual((self.con.at("influence", f), self.light.at("location", f)), (1, (0.5, 1.0, 5)), f)

    def test_empty_shots_in_a_row_and_at_the_start(self):
        self.assertEqual(BV.stage_keys([(1, 10), (11, 20)]), {1: 1, 10: 1, 11: 1, 20: 1, 21: 0})
        self.assertEqual(BV.stage_keys([(5, 5)]), {1: 0, 4: 0, 5: 1, 6: 0})


class NoCat(unittest.TestCase):
    def test_her_cat_stays_out_of_the_void(self):
        cfg = {"pet": {"on": True}}
        ep = {"set": "home", "shots": [{"line": "Hi."}, {"line": "But no.", "void": {"share": 0.0}}]}
        self.assertEqual(pet.add_to_episode(ep, cfg, log=lambda *a: None), 0)
        self.assertNotIn("cast", ep)


if __name__ == "__main__":
    unittest.main()
