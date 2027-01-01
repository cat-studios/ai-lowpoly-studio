"""The handmade story videos' models as stock props (stock_story.py), and the parts' one new key, `top`."""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))

import stock_props as SP  # noqa: E402
import stock_story as ST  # noqa: E402
import stock_story2 as ST2  # noqa: E402


def variants(e):
    return e["variants"] or [None]


class StoryProps(unittest.TestCase):
    def test_every_word_finds_its_own_prop(self):
        for sid, e in ST.MORE.items():
            self.assertIn(sid, SP.STOCK)
            for w in e["words"]:
                self.assertEqual(SP.match(" ".join(w)), sid, w)

    def test_no_word_is_taken_from_another_prop(self):
        old = {tuple(sorted(w)): sid for sid, e in SP.STOCK.items() if sid not in ST.MORE for w in e["words"]}
        for sid, e in ST.MORE.items():
            for w in e["words"]:
                self.assertNotIn(tuple(sorted(w)), old, sid)
        for name, sid in (("cat tower", "cat_tree"), ("cloud", "cloud_puff"), ("moon", "moon"), ("full moon", "moon"),
                          ("gramophone", "record_player"), ("airlock", "scifi_door"), ("clock tower", "clock_tower"),
                          ("robot", "robot"), ("robot vacuum", "robot_vacuum"), ("cake slice", "cake_slice"),
                          ("cookie jar", "cookie_jar"), ("toaster", "toaster"), ("pillow fort", "play_tent"),
                          ("front door", "apartment_door"), ("wall clock", "wall_clock"), ("bowl of soup", "bowl"),
                          ("ball of yarn", "yarn_basket"), ("socks", "sock_pile"), ("ball", "beach_ball"),
                          ("moon crater", "crater"), ("box with cat", "cardboard_box")):
            self.assertEqual(SP.match(name), sid, name)

    def test_new_names(self):
        for name, sid in (("ghost", "shy_ghost"), ("a goose", "goose"), ("scoreboard", "scoreboard"), ("flower pot", "potted_daisy"),
                          ("castle gate", "castle_gate"), ("stray cloud", "cloud_face"), ("smiling sun", "sun_face")):
            self.assertEqual(SP.match(name), sid, name)
        for name in ("goose bumps", "ghost town", "ghost writer", "a baker", "a mayor", "a knight", "a mailman"):    # not a toy
            self.assertNotIn(SP.match(name), ST.MORE, name)

    def test_a_name_picks_its_variant(self):
        for name, sid, v in (("scared_ghost", "shy_ghost", "scared"), ("a goose with a top hat", "goose", "top_hat"),
                             ("open_castle_gate", "castle_gate", "open"), ("midnight_clock", "midnight_clock", "one_minute"),
                             ("clock_missing_hand", "midnight_clock", "missing_hand"), ("blue_town_house", "gable_house", "blue")):
            d = SP.find(name)
            self.assertEqual((d["stock"], d["variant"]), (sid, v), name)

    def test_parts(self):
        """`top` only narrows a part, and never one that has a picture or writing; no prop is a heap of parts."""
        for sid, e in SP.STOCK.items():
            for v in variants(e):
                parts = e["build"](v)
                for p in parts:
                    if "top" in p:
                        self.assertIn(sid, {*ST.MORE, *ST2.MORE, "pudding"}, "the older props are drawn as before")
                        self.assertEqual(len(p["top"]), 2, sid)
                        self.assertTrue(all(0 <= t <= 1 for t in p["top"]), sid)
                        self.assertFalse(p.get("text") or p.get("image"), sid)
                    self.assertRegex(p["color"], r"^#[0-9a-f]{6}$")
                if sid in ST.MORE:
                    self.assertLessEqual(len(parts), 90, sid)

    def test_a_tube_that_widens_stands_on_its_foot(self):
        p = ST.tube(.05, .1, (0, 0, 1), "#ffffff", .1)       # a cup: its wide end is the part's foot, turned up
        self.assertEqual((p["rot"][0], p["top"]), (180, [.5, .5]))
        self.assertAlmostEqual(p["pos"][2], 1.05)
        self.assertEqual(p["size"][:2], [.2, .2])

    def test_every_picture_is_there(self):
        folder = ROOT / "assets" / "stock" / "previews"
        for sid, e in ST.MORE.items():
            for name in [sid] + [f"{sid}__{v}" for v in e["variants"][1:]]:
                self.assertTrue((folder / f"{name}.png").is_file(), name)

    def test_both_builders_know_top(self):
        src = (ROOT / "pipeline" / "blender_sets.py").read_text(encoding="utf-8")
        self.assertEqual(len(re.findall(r"_taper\(o, part\)\n", src)), 2)


if __name__ == "__main__":
    unittest.main()
