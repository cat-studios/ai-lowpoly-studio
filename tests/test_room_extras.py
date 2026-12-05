"""The 2026-12-05 round: her room's seasons and souvenir labels, bookend shots, missed places, ready-place variants,
the ready look for made sets, fabric on soft stock props."""
import datetime
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))

import home  # noqa: E402
import missed_places  # noqa: E402
import ready_sets  # noqa: E402
import run_episode  # noqa: E402
import stock_props  # noqa: E402


class Seasons(unittest.TestCase):
    def test_season_dates(self):
        self.assertEqual(home.season_of(datetime.date(2026, 12, 5))[0], "christmas")
        self.assertEqual(home.season_of(datetime.date(2027, 1, 3))[0], "christmas")      # over New Year
        self.assertEqual(home.season_of(datetime.date(2026, 10, 31))[0], "halloween")
        self.assertIsNone(home.season_of(datetime.date(2026, 6, 15)))

    def test_decorate_swaps_the_season(self):
        with mock.patch.object(home, "seasons_on", return_value=True):
            rec = home.ready_recipe()
            n = len(rec["props"])
            home.decorate(rec, datetime.date(2026, 12, 5))
            self.assertEqual(rec["season"], "christmas")
            tree = [p for p in rec["props"] if p.get("season")]
            self.assertTrue(tree and len(rec["props"]) > n)
            home.decorate(rec, datetime.date(2026, 6, 1))          # out of season: the things come down
            self.assertEqual(len(rec["props"]), n)
            self.assertNotIn("season", rec)

    def test_switched_off(self):
        with mock.patch.object(home, "seasons_on", return_value=False):
            rec = home.decorate(home.ready_recipe(), datetime.date(2026, 12, 5))
            self.assertFalse(any(p.get("season") for p in rec["props"]))

    def test_every_season_thing_is_a_stock_prop(self):
        for s in home.SEASONS:
            for kind, k, *_ in s[3]:
                self.assertIn(k, stock_props.STOCK, (s[0], k))


class Labels(unittest.TestCase):
    def test_short_two_lines_no_trailing_little_word(self):
        t = home.label_text({"kind": "x", "from": "What if cats ran the post office on Mars"})
        self.assertLessEqual(len(t.replace(" / ", " ")), 26)
        self.assertIn(" / ", t)
        self.assertNotIn(t.split()[-1].lower(), home.LABEL_STOP)

    def test_a_short_title_is_one_line(self):
        self.assertEqual(home.label_text({"kind": "x", "from": "Cat facts"}), "Cat facts")

    def test_label_has_sign_text(self):
        d = home.label_def("souvlabel_x", "Hi / there")
        self.assertEqual(d["sign"]["text"], "Hi / there")


class Bookends(unittest.TestCase):
    def ep(self, **kw):
        return {"title": "t", "set": "cafe", "start": "front",
                "shots": [{"line": "Hello there."}, {"line": "Bye."}], **kw}

    def test_both_ends(self):
        ep = self.ep(home_bookend="both")
        with mock.patch("catalog.all_sets", return_value={"home": {}, "cafe": {}}):
            self.assertEqual(run_episode.home_bookends(ep, {}), 2)
        s = ep["shots"]
        self.assertTrue(s[0]["bookend"] and s[-1]["bookend"])
        self.assertEqual(s[0]["set"], "home")
        self.assertEqual(s[1]["set"], "cafe")            # the video's own place keeps its set and start
        self.assertEqual(s[1]["start"], "front")
        self.assertEqual(s[0]["line"], "")

    def test_not_when_set_in_her_room_or_desktop(self):
        for ep in (self.ep(set="home", home_bookend="end"), self.ep(desktop=True, home_bookend="end")):
            with mock.patch("catalog.all_sets", return_value={"home": {}}):
                self.assertEqual(run_episode.home_bookends(ep, {}), 0)

    def test_setting_and_hidden(self):
        ep = self.ep()
        with mock.patch("catalog.all_sets", return_value={"cafe": {}}):     # her room hidden
            self.assertEqual(run_episode.home_bookends(ep, {"home": {"bookend": "end"}}), 0)
        with mock.patch("catalog.all_sets", return_value={"home": {}}):
            self.assertEqual(run_episode.home_bookends(ep, {"home": {"bookend": "end"}}), 1)
            self.assertEqual(run_episode.home_bookends(ep, {"home": {"bookend": "end"}}), 0)   # never twice


class Missed(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = mock.patch.object(missed_places, "FILE", Path(self.tmp.name) / "missed.json")
        self.p.start()
        os.environ["STUDIO_MISSES_TESTS"] = "1"

    def tearDown(self):
        os.environ.pop("STUDIO_MISSES_TESTS", None)
        self.p.stop()
        self.tmp.cleanup()

    def test_key_ignores_fillers(self):
        self.assertEqual(missed_places.key_of("A busy bakery"), missed_places.key_of("the bakery"))

    def test_similar_places_merge_and_count(self):
        missed_places.record("grand parade ground")
        missed_places.record("muddy parade ground")
        missed_places.record("a lighthouse")
        db = json.loads(missed_places.FILE.read_text(encoding="utf-8"))
        self.assertEqual(sorted(e["count"] for e in db.values()), [1, 2])
        top = missed_places.top(sets={})
        self.assertEqual(top[0]["count"], 2)
        self.assertTrue(missed_places.hide(top[0]["key"]))
        self.assertEqual(len(missed_places.top(sets={})), 1)

    def test_new_and_auto_are_not_places(self):
        missed_places.record("new:somewhere")
        self.assertFalse(missed_places.FILE.exists())


class Variants(unittest.TestCase):
    def recipe(self):
        return json.loads((ready_sets.DIR / "r_kitchen.json").read_text(encoding="utf-8"))

    def test_variant_zero_is_as_built(self):
        a = self.recipe()
        self.assertEqual(ready_sets.vary(self.recipe(), 0), a)

    def test_mirror_swaps_marks_and_positions(self):
        a, b = self.recipe(), ready_sets.vary(self.recipe(), 1)
        self.assertEqual(b["variant"], 1)
        self.assertAlmostEqual(b["props"][0]["pos"][0], -a["props"][0]["pos"][0], places=3)
        if "left" in a["marks"]:
            self.assertAlmostEqual(b["marks"]["right"][0], -a["marks"]["left"][0], places=3)

    def test_wall_colours(self):
        a, b = self.recipe(), ready_sets.vary(self.recipe(), 2)
        self.assertNotEqual(a["palette"]["wall"], b["palette"]["wall"])
        self.assertEqual(a["props"], b["props"])

    def test_her_room_never_varies(self):
        r = home.ready_recipe()
        r["home"] = True
        self.assertNotIn("variant", ready_sets.vary(r, 3))

    def test_variant_is_stable(self):
        self.assertEqual(ready_sets.variant_of("A title", "r_kitchen"), ready_sets.variant_of("A title", "r_kitchen"))


class MadeLook(unittest.TestCase):
    def test_made_set_gets_lights_shadows_materials(self):
        r = ready_sets.dress_made({"indoor": True, "light": "day", "floor": "planks"})
        self.assertIn("lights", r)
        self.assertTrue(r["contact_shadows"])
        self.assertEqual(r["materials"]["floor"], "wood")

    def test_map_only_lights_and_others_untouched(self):
        m = ready_sets.dress_made({"map": {"file": "x"}, "light": "night"})
        self.assertIn("lights", m)
        self.assertNotIn("materials", m)
        for rec in ({"ready": True}, {"air": "sky"}, {"theme": "opart"}):
            self.assertNotIn("lights", ready_sets.dress_made(dict(rec)))

    def test_a_recipe_keeps_its_own(self):
        r = ready_sets.dress_made({"materials": {"floor": "tile"}, "lights": {"fill": None}})
        self.assertEqual(r["materials"], {"floor": "tile"})
        self.assertEqual(r["lights"], {"fill": None})


class Fabric(unittest.TestCase):
    def test_soft_main_parts_are_fabric(self):
        d = stock_props.stock_def("couch")
        self.assertTrue(any(p.get("mat") == "fabric" for p in d["parts"]))
        self.assertFalse(all(p.get("mat") == "fabric" for p in d["parts"]))      # the legs stay plain

    def test_rugs_are_fabric_all_over(self):
        d = stock_props.stock_def("rug_round")
        self.assertTrue(all(p.get("mat") == "fabric" for p in d["parts"]))

    def test_hard_things_are_not(self):
        d = stock_props.stock_def("desk")
        self.assertFalse(any(p.get("mat") for p in d["parts"]))


if __name__ == "__main__":
    unittest.main()
