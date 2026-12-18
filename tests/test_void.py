"""The method, sub-part D: the Void. A fake-out told face to face loses its place on its turn word (method.void, run_episode
place_void), stays quiet, and a [walk_off] line walks her off, shows the empty stage and walks her back (method.walk_off,
run_episode hold_walks; Blender: blender_void).
python -m unittest discover tests"""
import sys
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

    def test_never_on_someone_elses_line_or_a_cutaway(self):
        for extra in ({"speaker": "rosie"}, {"cutaway": "cake"}):
            shots = [{"line": "One..."}, {"line": "But no.", **extra}, {"line": "Two."}]
            self.assertFalse(method.void(shots, ["her", "twist", "her"], "fakeout", "face_to_face"), extra)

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


class NoCat(unittest.TestCase):
    def test_her_cat_stays_out_of_the_void(self):
        cfg = {"pet": {"on": True}}
        ep = {"set": "home", "shots": [{"line": "Hi."}, {"line": "But no.", "void": {"share": 0.0}}]}
        self.assertEqual(pet.add_to_episode(ep, cfg, log=lambda *a: None), 0)
        self.assertNotIn("cast", ep)


if __name__ == "__main__":
    unittest.main()
