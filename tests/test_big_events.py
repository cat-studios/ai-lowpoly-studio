"""From production "Why is he called a femboy?" (2026-12-11): "the shadow has grown" now grows it, "a giant wave
engulfed the city" / meteors / explosions / blackouts happen, and a director-chosen spot is checked for every thing.
python -m unittest discover tests"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import autodirect  # noqa: E402
import blender_events  # noqa: E402
import blender_lights  # noqa: E402
import direct_story  # noqa: E402


def direct(script):
    return autodirect.direct(script, set_name="park", title="t", beat_words=0)


class GrowShrink(unittest.TestCase):
    def test_a_thing_on_stage_grows(self):
        r = direct("[+dragon appear object] A dragon. Cute.\nNow the dragon has grown to fill the whole room!")
        ev = r["shots"][1]["events"][0]
        self.assertEqual((ev["who"], ev["do"], ev["factor"]), ("dragon", "grow", 3.0))
        self.assertEqual(r["shots"][1]["camera"], "wide")

    def test_it_shrinks_and_grew_up_is_not_growing(self):
        r = direct("[+cookie appear object] A cookie.\nThen it shrinks to a tiny dot.\nI grew up near the sea.")
        self.assertEqual(r["shots"][1]["events"][0]["do"], "shrink")
        self.assertEqual(r["shots"][1]["events"][0]["factor"], 0.3)
        self.assertFalse(r["shots"][2].get("events"))

    def test_nothing_on_stage_nothing_grows(self):
        r = direct("My plants grow fast.")
        self.assertFalse(r["shots"][0].get("events"))


class BigEvents(unittest.TestCase):
    def test_kinds(self):
        r = direct("A giant wave engulfed the city.\nThe ground is shaking.\nThe car just explodes.\n"
                   "And the lights went out.\nOkay, I'm fine.")
        self.assertEqual([s.get("big") for s in r["shots"]], ["wave", "quake", "blast", "blackout", None])
        self.assertEqual([s.get("light") for s in r["shots"]][3:], ["blackout", "lights_on"])
        self.assertEqual(r["shots"][1]["move"], "shake")
        self.assertIn("dust", r["shots"][1]["particles"])

    def test_not_what_could_happen(self):
        r = direct("This volcano could explode any day.\nNot an earthquake, just my stomach.\n"
                   "An explosion of flavour.\nA flood of messages.")
        self.assertEqual([s.get("big") for s in r["shots"]], [None] * 4)

    def test_a_meteor_cutaway_gives_way_to_the_meteor(self):
        shots = [{"line": "A meteor crashed down.", "cutaway": "meteor", "beat_group": 0}]
        direct_story.big_events(shots)
        self.assertEqual(shots[0]["big"], "meteor")
        self.assertNotIn("cutaway", shots[0])

    def test_spans_run_to_the_line_end(self):
        shots = [{"big": "wave", "beat_group": 1, "lead": 0.5}, {"beat_group": 1}, {"beat_group": 2}]
        info = [{"f0": 1, "n": 24}, {"f0": 25, "n": 24}, {"f0": 49, "n": 24}]
        self.assertEqual(blender_events.spans(shots, info, 24), [("wave", 0, 13, 48)])

    def test_lights_on_is_the_sets_own_light(self):
        keys = {"night": 1, "blackout": 1, "lights_on": None}
        shots = [{"light": "night"}, {"light": "blackout"}, {"light": "lights_on"}, {}]
        self.assertEqual(blender_lights.current_lights(shots, keys), ["night", "blackout", None, None])


if __name__ == "__main__":
    unittest.main()
