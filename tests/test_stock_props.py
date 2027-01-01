"""Stock props (hand-built in code, never AI / ComfyUI), looser matching, the not-a-thing gate, the new prop order
(imported / stock first, then on demand), no automatic sprites, and gone models replaced."""
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))

import propgen  # noqa: E402
import propwords as PW  # noqa: E402
import stock_props as SP  # noqa: E402

QUIET = dict(log=lambda *a: None)


class Words(unittest.TestCase):
    def test_describing_words_go(self):
        self.assertEqual(PW.simple_kind("shiny_old_red_alarm_clock"), "alarm_clock")
        self.assertEqual(PW.simple_kind("ice_cream_cone"), "ice_cream_cone")       # a compound stays
        self.assertEqual(PW.head("cup_of_coffee"), "cup")

    def test_not_a_thing(self):
        for k in ("rain", "orion", "birds", "review_wall", "rivet_strip", "steel_hull_panel", "flock_of_birds",
                  "cold_air", "steel"):
            self.assertTrue(PW.not_a_thing(k), k)
        for k in ("control_panel", "wall_clock", "light_bulb", "rocket", "climbing_wall", "school_bus", "magic_wand"):
            self.assertFalse(PW.not_a_thing(k), k)


class Stock(unittest.TestCase):
    def test_every_prop_builds(self):
        for sid, e in SP.STOCK.items():
            for v in e["variants"] or [None]:
                d = SP.stock_def(sid, variant=v)
                self.assertTrue(d["parts"], sid)
                self.assertEqual(d["by"], "stock")
                self.assertAlmostEqual(d["height"], e["height"], delta=e["height"] * 0.05 + 0.01)

    def test_matching_is_loose_but_not_silly(self):
        self.assertEqual(SP.match("shiny_old_red_alarm_clock"), "alarm_clock")
        self.assertEqual(SP.match("coins"), "coin_stack")
        for k in ("pizza_oven", "orion", "rain", "dog"):
            self.assertIsNone(SP.match(k), k)

    def test_a_note_is_a_sheet_of_paper(self):        # a mystery's "[hold: note]" was a bundle of cash (2026-12-24)
        for k in ("note", "notes", "a small hand-held note", "old_note", "ransom_note", "love_note"):
            self.assertEqual(SP.match(k), "note", k)
        for k in ("bank_note", "bank_notes", "banknote", "ten_euro_note", "currency_note", "yen_notes", "cash", "money", "dollar"):
            self.assertEqual(SP.match(k), "cash", k)
        self.assertEqual(SP.match("sticky_note"), "sticky_notes")
        for k in ("music_note", "musical_note"):           # a model of its own since 2027-01-01
            self.assertEqual(SP.match(k), "music_note", k)
        self.assertIsNone(SP.match("post_it_note"))
        d = SP.stock_def("note", "note", "a small hand-held note")        # as she holds it: upright, its front to the camera
        self.assertGreater(d["height"], 0.18)
        self.assertGreater(d["width"], 0.12)
        paper, *writing = d["parts"]
        for p in writing:
            self.assertLess(p["pos"][1] - p["size"][1] / 2, paper["pos"][1] - paper["size"][1] / 2)

    def test_a_newspaper_is_no_vending_box(self):
        for k in ("newspaper", "newspapers", "old_newspaper"):
            self.assertEqual(SP.match(k), "newspaper", k)
        for k in ("newspaper_box", "newspaper_stand"):
            self.assertEqual(SP.match(k), "newspaper_box", k)

    def test_variants_and_colours(self):
        self.assertEqual(SP.stock_def("painting", "sunset_painting")["variant"], "sunset_sea")
        a = SP.stock_def("painting", "painting_in_the_hall")["variant"]
        self.assertEqual(a, SP.stock_def("painting", "painting_in_the_hall")["variant"])     # always the same
        d = SP.stock_def("mug", "blue_mug")
        self.assertIn(SP.COLOUR_WORDS["blue"], [p["color"] for p in d["parts"]])

    def test_size_words(self):
        h = SP.STOCK["trophy"]["height"]
        self.assertAlmostEqual(SP.stock_def("trophy", "giant_trophy")["height"], h * 1.8, delta=0.02)
        self.assertAlmostEqual(SP.stock_def("trophy", "tiny_trophy")["height"], h * 0.25, delta=0.02)

    def test_painting_pictures_exist(self):
        for v in SP.STOCK["painting"]["variants"]:
            img = [p["image"] for p in SP.stock_def("painting", variant=v)["parts"] if p.get("image")]
            self.assertTrue(img and (ROOT / img[0]).exists(), v)


class Order(unittest.TestCase):
    def test_stock_before_on_demand_and_stand_ins(self):
        with mock.patch.object(propgen, "imported_def", return_value={"name": "Ambulance", "stand_in": True}), \
                mock.patch.object(propgen, "library", return_value={}):
            self.assertEqual(propgen.design("old_alarm_clock", "", save=False, **QUIET)["by"], "stock")

    def test_an_imported_model_of_the_thing_wins(self):
        real = {"name": "Clock", "source": "imported"}
        with mock.patch.object(propgen, "imported_def", return_value=real):
            self.assertIs(propgen.design("alarm_clock", "", save=False, **QUIET), real)

    def test_built_in_kinds_keep_their_build(self):
        self.assertIsNone(propgen.stock_for("crate", **QUIET))

    def test_non_objects_get_nothing(self):
        with mock.patch.object(propgen, "imported_def", return_value=None), \
                mock.patch.object(propgen, "library", return_value={}):
            for k in ("rain", "steel_hull_panel", "birds"):
                d = propgen.design(k, "", save=False, **QUIET)
                self.assertTrue(d.get("nothing") and not d["parts"], k)

    def test_library_found_without_adjectives(self):
        lib = {"lute": {"kind": "lute", "parts": [{"shape": "box"}], "looks": "a lute", "size_checked": True,
                        "check_v": 99}}
        with mock.patch.object(propgen, "imported_def", return_value=None), \
                mock.patch.object(propgen, "library", return_value=lib):
            self.assertEqual(propgen.design("shiny_golden_lute", "", save=False, **QUIET)["kind"], "lute")

    def test_no_automatic_sprites(self):
        d = {"kind": "x", "parts": []}
        self.assertIs(propgen.add_sprite(d, {"url": "http://x"}), d)

    def test_stock_never_made_real(self):
        self.assertFalse(propgen.can_make_real(SP.stock_def("mug")))


class GoneModels(unittest.TestCase):
    def test_a_gone_model_becomes_the_library_shapes(self):
        gone = {"source": "imported", "model": {"file": "assets/imported/packs/made_3d/nope.glb"}, "height": 1}
        lib = {"lamp_x": {"kind": "lamp_x", "parts": [{"shape": "box"}], "made": {"id": "nope"}}}
        d = propgen.fix_def("lamp_x", gone, lib, **QUIET)
        self.assertEqual(d["parts"], [{"shape": "box"}])
        self.assertNotIn("made", d)

    def test_else_stock_else_a_stand_in(self):
        gone = {"source": "imported", "model": {"file": "assets/nope.glb"}, "height": 1.2, "looks": "a mug"}
        self.assertEqual(propgen.fix_def("mug", gone, {}, **QUIET)["by"], "stock")
        d = propgen.fix_def("zorblax", dict(gone, looks="a zorblax"), {}, **QUIET)
        self.assertNotIn("model", d)

    def test_stock_is_rebuilt(self):
        old = dict(SP.stock_def("mug"), parts=[])
        self.assertTrue(propgen.fix_def("mug", old, {}, **QUIET)["parts"])


if __name__ == "__main__":
    unittest.main()
