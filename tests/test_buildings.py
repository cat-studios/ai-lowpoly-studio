"""A building is full screen (a cutaway) in every kind of video, never a toy beside her (the user, 2026-12-25)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))

import autodirect  # noqa: E402
import direct_story as DS  # noqa: E402
import run_episode  # noqa: E402
import templates  # noqa: E402


def cuts(res):
    return [s.get("cutaway") for s in res["shots"]]


class Buildings(unittest.TestCase):
    def direct(self, *lines, **kw):
        res = autodirect.direct("\n".join(lines), "park", **{"simple": True, **kw})
        for s in res["shots"]:                           # none of them small, whatever brought it on
            self.assertFalse([e for e in s.get("events") or [] if DS.is_building(e["who"])], s)
            self.assertFalse(DS.is_building((s.get("show") or {}).get("who")), s)
        return res

    def test_what_is_a_building(self):
        for w in ("house", "old_barn", "white_house", "haunted_houses", "water_tower", "skyscraper", "lighthouse", "toy_shop", "pet_hospital", "home"):
            self.assertTrue(DS.is_building(w), w)
        for w in ("greenhouse_gas", "doll_house", "dollhouse", "toy_house", "gingerbread_house", "birdhouse", "bird_house", "house_cat", "house_key",
                  "lighthouse_keeper", "house_plant", "sand_castle", "pillow_fortress", "food_pyramid", "coin_tower", "school_bus", "beehive", "act_globe"):
            self.assertFalse(DS.is_building(w), w)

    def test_brought_on_by_the_script(self):
        for ask in ("+barn appear object", "+barn crash_in from_left", "+barn enter", "hold: barn", "show: barn", "show: old barn open", "show: barn door"):
            res = self.direct("Listen up.", f"[{ask}] This barn is mine.", "I live there.", "Bye now.")
            self.assertIn("barn", cuts(res)[1] or "", ask)
            self.assertEqual([bool(c) for c in cuts(res)], [False, True, False, False], ask)
            ep = {"title": "x", "shots": res["shots"], "cast": res["cast"]}      # and the render shows it
            run_episode.resolve_cutaways(ep, lambda *a: None)
            self.assertEqual([e.get("cutaway") for e in ep["shots"][1]["events"]], [True], ask)

    def test_an_asked_one_is_shown_though_its_line_never_names_it(self):
        for ask in ("show: castle", "+castle enter"):
            res = self.direct("Listen up.", f"[{ask}] Look at this beauty.", "It is all mine.", "Bye now.")
            ep = {"title": "x", "shots": res["shots"], "cast": res["cast"]}
            run_episode.resolve_cutaways(ep, lambda *a: None)
            self.assertEqual(cuts(ep), [None, "castle", None, None], ask)

    def test_a_second_cutaway_of_it_keeps_the_first(self):
        res = self.direct("Listen up.", "[show: castle] Look at this beauty.", "It is mine.", "[cutaway: castle] The castle is old.", "Bye now.")
        self.assertEqual((cuts(res), list(res["cast"])), ([None, "castle", None, "castle", None], ["castle"]))

    def test_not_over_her_opening_line(self):
        res = self.direct("[+barn appear object] I bought a barn.", "The barn is empty.", "Bye now.")
        self.assertEqual(cuts(res), [None, "barn", None])

    def test_every_kind(self):
        for kind in templates.TEMPLATES:
            res = self.direct("Listen up, please.", "[+castle appear object] This castle is very old and very cold.", "I sleep there every night.", "Bye now.",
                              **{**templates.pacing(kind), "simple": False})
            self.assertIn("castle", cuts(res), kind)

    def test_the_rest_stays(self):
        res = autodirect.direct("Hi.\n[show: toy house] My toy house is pink.\n[show: engine] This engine hums.\n[show: barn] This barn hums.\nBye.", "park", simple=True)
        self.assertEqual([(s.get("show") or {}).get("who") for s in res["shots"]], [None, "house", "engine", None, None])
        self.assertEqual([e["do"] for e in res["shots"][3]["events"]], ["vanish"])       # (the engine goes)
        res = autodirect.direct("Hi.\n[sign: HAUNTED HOUSE] This house is haunted.\nBye.", "park", simple=True)
        self.assertEqual(res["shots"][1]["events"][0]["who"], "sign_haunted_house")

    def test_never_more_cutaways_than_a_video_has(self):
        shots = [{"line": f"A {w}.", "cutaway": w} for w in ("fox", "cow", "pig", "hen", "owl")] + [
            {"line": "The barn.", "events": [{"who": "barn", "do": "appear"}]}]
        DS.only_full_screen(shots, {"barn": {"type": "thing"}})
        self.assertEqual(shots[-1], {"line": "The barn."})

    def test_what_the_ai_brings_on(self):
        res = autodirect.direct("Hi.\nThis barn is mine.\nBye.", "park", simple=True)
        autodirect.add_cast_plan(res, {"cast": {"barn": {"type": "thing", "looks": "a barn"}}, "events": [{"line": 1, "who": "barn", "do": "enter"}]})
        self.assertEqual((cuts(res), list(res["cast"])), ([None, "barn", None], ["barn"]))


if __name__ == "__main__":
    unittest.main()
