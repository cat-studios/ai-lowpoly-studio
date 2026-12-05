"""Demo things beside her (2026-12-05, production "Guess how many ideas are in one essay"): a talk show desk landed on
her, things stacked on the same two spots, and every thing had a pickup ring + name tag."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))

import autodirect  # noqa: E402
import run_episode  # noqa: E402
import visual_plan  # noqa: E402


class Rings(unittest.TestCase):
    CFG = {"captions": {"hud_kinds": {"pickup": True}}}

    def test_only_cosy_explainer(self):
        self.assertFalse(run_episode.pickup_rings_on({"template": "talk_show"}, self.CFG))
        self.assertTrue(run_episode.pickup_rings_on({"template": "cosy_explainer"}, self.CFG))
        self.assertFalse(run_episode.pickup_rings_on({"template": "cosy_explainer"},
                                                     {"captions": {"hud_kinds": {"pickup": False}}}))

    def test_copied_captions_dont_count_but_the_video_tick_does(self):
        ep = {"template": "what_if", "captions": {"hud_kinds": {"pickup": True}}}
        self.assertFalse(run_episode.pickup_rings_on(ep, self.CFG))
        self.assertTrue(run_episode.pickup_rings_on(ep | {"rings": True}, self.CFG))
        self.assertFalse(run_episode.pickup_rings_on({"template": "cosy_explainer", "rings": False}, self.CFG))


class Furniture(unittest.TestCase):
    def test_plan_never_brings_furniture(self):
        out = visual_plan.apply(["Welcome to the show."], [{"say": "x", "show": "talk show desk"}],
                                [{"show": "talk show desk"}], log=lambda m: 0)
        self.assertNotIn("+", out[0])

    def test_director_drops_furniture_things(self):
        cast = {"talk_show_desk": {"type": "thing"}, "beach_ball": {"type": "thing"}}
        shots = [{"line": "a", "events": [{"who": "talk_show_desk", "do": "appear", "kind": "thing"},
                                          {"who": "beach_ball", "do": "appear", "kind": "thing"}]},
                 {"line": "b", "events": [{"who": "talk_show_desk", "do": "vanish"}]}]
        autodirect.place_objects(shots, cast)
        self.assertNotIn("talk_show_desk", cast)
        self.assertEqual([e["who"] for s in shots for e in s["events"]], ["beach_ball"])


class Earthquake(unittest.TestCase):
    """Production "Do you know where earthquakes start?": a held "model" filled the selfie, the meter on 5 of 6 lines."""
    def test_no_holds_on_selfie_shots(self):
        cast = {"model": {"type": "thing", "held": True}}
        shots = [{"camera": "selfie", "events": [{"who": "model", "do": "hold"}]},
                 {"camera": "selfie", "events": [{"who": "model", "do": "vanish"}]}]
        autodirect.no_close_holds(shots, cast)
        self.assertEqual(cast, {})
        self.assertEqual([s["events"] for s in shots], [[], []])

    def test_hold_kept_on_a_medium_shot(self):
        cast = {"cup": {"type": "thing", "held": True}}
        shots = [{"camera": "medium", "events": [{"who": "cup", "do": "hold"}]}]
        autodirect.no_close_holds(shots, cast)
        self.assertIn("cup", cast)

    def test_vague_names(self):
        self.assertTrue(visual_plan.is_vague("model"))
        self.assertTrue(visual_plan.is_vague("the figure"))
        self.assertFalse(visual_plan.is_vague("plate model"))

    def test_meter_three_readings_at_most(self):
        shots = [{"hud": [{"kind": "meter", "name": "MYSTERY", "value": v}]} for v in (9, 6, 3, 1, 0)]
        autodirect.limit_meters(shots)
        self.assertEqual([s["hud"][0]["value"] for s in shots if s.get("hud")], [9, 3, 0])


class OverlaysOff(unittest.TestCase):
    """The user: "the meter I don't really want" - a switched-off kind is left out of the writer's script too."""
    def test_switched_off_kinds(self):
        import llm_lines
        self.assertEqual(llm_lines.off_overlays({"captions": {"hud_kinds": {"meter": False, "label": True}}}), {"meter"})
        self.assertIn("meter", llm_lines.off_overlays({"captions": {"hud": False}}))

    def test_brackets_dropped(self):
        import llm_lines
        self.assertEqual(llm_lines.drop_off_overlays(["[meter: stress 90, happy] Hi.", "[battery: you 12] Hey.",
                                                      "[label: X] Ok."], {"meter"}),
                         ["[happy] Hi.", "Hey.", "[label: X] Ok."])


if __name__ == "__main__":
    unittest.main()
