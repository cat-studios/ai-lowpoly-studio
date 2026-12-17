"""2026-12-08: the check's new findings (held models too big, look-alike shot runs), places taking turns, and the
new stock props / ready places."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))

import direct_places  # noqa: E402
import ready_sets  # noqa: E402
import review  # noqa: E402
import setgen  # noqa: E402
import stock_props  # noqa: E402

NEW_PLACES = ("r_study", "r_backstage", "r_ruins", "r_greenhouse", "r_lighthouse", "r_rooftop", "r_laundromat",
              "r_gaming_room", "r_airplane", "r_fast_food", "r_hallway", "r_football_pitch")


class ReviewChecks(unittest.TestCase):
    def test_held_too_big(self):
        with tempfile.TemporaryDirectory() as d:
            lg = Path(d) / "blender.log"
            lg.write_text("[cast] candle: held - 0.89 m on its biggest side, shown at 0.3 m\n"
                          "[cast] cup: held - 0.12 m on its biggest side, shown at 0.12 m\n", encoding="utf-8")
            ep = {"shots": [{"events": [{"who": "candle", "do": "hold"}]}]}
            out = []
            review.held_issues(ep, [lg], out)
        self.assertEqual(len(out), 1)
        self.assertIn("candle", out[0]["what"])
        self.assertNotIn("cup", out[0]["what"])
        self.assertEqual(out[0]["shots"], [1])

    def test_sameness_run(self):
        ep = {"set": "cafe", "shots": [{"camera": "waist"}] * 12 + [{"camera": "wide"}] + [{"camera": "closeup"}] * 3}
        out = []
        review.sameness_issues(ep, out)
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["shots"], list(range(1, 13)))
        out = []
        review.sameness_issues({"set": "cafe", "shots": [{"camera": "waist"}, {"camera": "side"}] * 10}, out)
        self.assertEqual(out, [])


class TakingTurns(unittest.TestCase):
    SETS = {"r_kitchen": {"kind": "ready", "name": "Kitchen", "description": "a kitchen", "words": "kitchen cook"},
            "r_fast_food": {"kind": "ready", "name": "Kitchen Diner", "description": "a diner kitchen",
                            "words": "kitchen cook"}}

    def test_least_used_close_fit_wins(self):
        with mock.patch.object(direct_places, "recent_sets", return_value=["r_kitchen", "r_kitchen"]):
            self.assertEqual(direct_places.match_set("a kitchen", self.SETS), "r_fast_food")
        with mock.patch.object(direct_places, "recent_sets", return_value=["r_fast_food"]):
            self.assertEqual(direct_places.match_set("a kitchen", self.SETS), "r_kitchen")


class NewContent(unittest.TestCase):
    def test_new_props_match_and_build(self):
        for name, sid in (("a soccer goal", "soccer_goal"), ("gaming chair", "gaming_chair"),
                          ("airplane seat", "airplane_seat"), ("broken pillar", "broken_pillar"),
                          ("french fries", "fries"), ("velvet curtain", "velvet_curtain")):
            self.assertEqual(stock_props.match(name), sid, name)
        self.assertIsNone(stock_props.match("goal"))
        import stock_more
        for sid in stock_more.MORE:
            self.assertTrue(stock_props.stock_def(sid, sid, "", None)["parts"], sid)

    def test_new_places_build(self):
        for pid in NEW_PLACES:
            r = ready_sets.recipe(pid)
            self.assertGreaterEqual(len(r["props"]), 10, pid)
            self.assertTrue((setgen.READY_DIR / f"{pid}.png").exists(), pid)


class ThousandAndHundred(unittest.TestCase):
    """The 1,000-prop / 100-place round: the counts, every stock prop builds, every place has its picture, and a
    few new things are found by their everyday names."""
    def test_counts(self):
        self.assertEqual(len(stock_props.STOCK), 1010)
        self.assertEqual(len(ready_sets.PLACES), 115)

    def test_every_stock_prop_builds(self):
        for sid in stock_props.STOCK:
            self.assertTrue(stock_props.stock_def(sid, sid, "", None)["parts"], sid)

    def test_new_names_match(self):
        for name, sid in (("ferris wheel", "ferris_wheel"), ("potion", "potion_bottle"), ("volcano", "volcano"),
                          ("pool table", "pool_table"), ("sarcophagus", "sarcophagus"), ("bonsai", "bonsai")):
            self.assertEqual(stock_props.match(name), sid, name)

    def test_new_places_found_by_their_words(self):
        import catalog
        sets = catalog.all_sets()
        for place, pid in (("pizzeria", "r_pizzeria"), ("graveyard", "r_graveyard"), ("wizard tower", "r_wizard_tower"),
                           ("night market", "r_night_market"), ("grand parade ground", "r_parade_ground")):
            with mock.patch.object(direct_places, "recent_sets", return_value=[]):
                self.assertEqual(direct_places.match_set(place, sets), pid, place)



class TheatreStage(unittest.TestCase):
    def test_found_by_its_name_takes_nothing_from_the_others(self):
        import catalog
        sets = catalog.all_sets()
        with mock.patch.object(direct_places, "recent_sets", return_value=[]):
            for place in ("theatre stage", "auditorium", "keynote presentation"):
                self.assertEqual(direct_places.match_set(place, sets), "r_theatre_stage", place)
            self.assertNotEqual(direct_places.match_set("conference room", sets), "r_theatre_stage")
        others = ("r_cinema", "r_talk_show", "r_backstage")
        with mock.patch.object(direct_places, "recent_sets", return_value=list(others) * 9):       # however often they were used
            for sid in others:
                for word in sets[sid]["words"].split():
                    if word not in ("theatre", "theater", "stage"):                                 # its own name
                        self.assertNotEqual(direct_places.match_set(word, sets), "r_theatre_stage", word)

    def test_props_match(self):
        for name, sid in (("theatre screen", "stage_screen"), ("footlights", "aisle_light"), ("big screen", "big_screen"),
                          ("cinema screen", "projector_screen"), ("stage light", "spotlight_stand"), ("theatre seats", "theatre_seats")):
            self.assertEqual(stock_props.match(name), sid, name)

    def test_colours_and_marks(self):
        for n in range(4):
            rec = ready_sets.vary(ready_sets.recipe("r_theatre_stage"), n)
            self.assertIn("st_velvet_curtain__red", rec["custom_props"])
            self.assertEqual(rec["palette"]["wall"], "#4a1c2a")
            self.assertEqual(rec["marks"]["front"][1], 0.4)                # on the stage, not down between the seats
            seats = [p["pos"][1] for p in rec["props"] if p["kind"].startswith("st_theatre_seat")]
            self.assertLess(max(seats), -3.0)                             # nearer, a back hid a guest's legs


class DreamcoreAndSuburbs(unittest.TestCase):
    """2026-12-08: 10 dreamcore places + 3 suburbs, 7 props for them; their colours never vary."""

    def test_props_match(self):
        for name, sid in (("a flight of stairs", "stairs"), ("fluffy pink cloud", "cloud_puff"),
                          ("black monolith", "monolith"), ("round door", "round_door"),
                          ("city skyline", "city_skyline"), ("pink house", "house_two"), ("house", "house_small")):
            self.assertEqual(stock_props.match(name), sid, name)

    def test_places_found(self):
        import catalog
        sets = catalog.all_sets()
        for place, pid in (("pink suburb", "r_pink_suburb"), ("suburban street", "r_suburb_street"),
                           ("cul de sac", "r_cul_de_sac"), ("white stairwell", "r_white_stairwell"),
                           ("above the clouds", "r_cloud_road"), ("porthole corridor", "r_porthole_corridor")):
            with mock.patch.object(direct_places, "recent_sets", return_value=[]):
                self.assertEqual(direct_places.match_set(place, sets), pid, place)

    def test_fixed_colours_survive_variants(self):
        rec = ready_sets.recipe("r_pink_suburb")
        before = {k: d.get("variant") for k, d in rec["custom_props"].items()}
        ready_sets.vary(rec, 3)
        self.assertEqual({k: d.get("variant") for k, d in rec["custom_props"].items()}, before)
        self.assertEqual(rec["props"][0]["pos"][0], 3.0)             # still mirrored (built at x -3.0)


if __name__ == "__main__":
    unittest.main()
