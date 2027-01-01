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


def direct(script, place="park", **more):
    return autodirect.direct(script, set_name=place, **{"title": "t", "beat_words": 0, **more})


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
        for line, kind in (("A giant wave engulfed the city.", "wave"), ("The ground is shaking.", "quake"),
                           ("The car just explodes.", "blast"), ("A meteor falls!", "meteor")):
            self.assertEqual([s.get("big") for s in direct(f"{line}\nOkay, I'm fine.")["shots"]], [kind, None], line)
        r = direct("And the lights went out.\nOkay, I'm fine.")
        self.assertEqual([(s.get("big"), s.get("light")) for s in r["shots"]], [("blackout", "blackout"), (None, "lights_on")])
        r = direct("The ground is shaking.")
        self.assertEqual(r["shots"][0]["move"], "shake")
        self.assertIn("dust", r["shots"][0]["particles"])

    def test_one_a_video(self):
        r = direct("The ground is shaking.\nThe car just explodes.\nAnd the lights went out.")
        self.assertEqual([s.get("big") for s in r["shots"]], ["quake", None, None])

    def test_the_whole_line_is_read_not_four_words(self):
        for line, kind in (("Suddenly the power goes out.", "blackout"), ("And then the whole ground is shaking.", "quake"),
                           ("My neighbour's old car just blew up!", "blast"), ("All at once the lights went out!", "blackout")):
            shots = direct("Okay.\n" + line, beat_words=4)["shots"]
            at = [s for s in shots if s.get("big")]
            self.assertEqual([s["big"] for s in at], [kind], line)
            rest = shots[shots.index(at[0]):]
            self.assertTrue(kind != "blackout" or all(s.get("light") == "blackout" for s in rest), line)
        said = direct("My hair really just exploded!", beat_words=4)["shots"]
        self.assertFalse([s for s in said if s.get("big")])

    def test_a_question_sets_nothing_off(self):
        for line in ("Is that the Great Flood?", "What if the car explodes?", "Did an earthquake do this? No."):
            self.assertFalse([s for s in direct(line)["shots"] if s.get("big")], line)
        self.assertEqual(direct("Huh? The car just explodes!")["shots"][0].get("big"), "blast")

    def test_waves_and_meteors_need_the_sky(self):
        for line in ("A giant wave comes!", "A meteor falls!"):
            self.assertFalse([s for s in direct(line, "r_living_room")["shots"] if s.get("big")], line)
            self.assertFalse([s for s in direct(line, "new:somewhere")["shots"] if s.get("big")], line)
        self.assertEqual(direct("The oven explodes!", "r_living_room")["shots"][0].get("big"), "blast")
        two = direct("A giant wave comes!\nAnd the lights go out.", "r_living_room")["shots"]
        self.assertEqual([s.get("big") for s in two], [None, "blackout"])           # what can't come doesn't count
        shots = [{"line": "Out we go.", "beat_group": 0}, {"line": "A meteor falls!", "beat_group": 1, "set": "park"}]
        direct_story.big_events(shots, set_name="r_living_room")
        self.assertEqual(shots[1].get("big"), "meteor")

    def test_back_in_the_first_place(self):
        shots = [{"line": "Out.", "beat_group": 0, "set": "park"}, {"line": "A meteor falls!", "beat_group": 1}]      # no "set" = the video's own
        direct_story.big_events(shots, set_name="r_living_room")
        self.assertNotIn("big", shots[1])
        shots = [{"line": "In.", "beat_group": 0, "set": "r_living_room"}, {"line": "A meteor falls!", "beat_group": 1}]
        direct_story.big_events(shots, set_name="park")
        self.assertEqual(shots[1].get("big"), "meteor")

    def test_old_facts_wishes_and_habits(self):
        for line in ("An asteroid killed the dinosaurs.", "In 1906 an earthquake destroyed San Francisco.", "The lights went out in 1965.",
                     "Nothing exploded.", "No earthquake, just a truck.", "If the lights go out, I scream.", "Popcorn explodes at 180 degrees.",
                     "I dreamed the car exploded.", "The flavour explodes in your mouth!", "Snow falls from the sky.",
                     "When the lights go out, I scream."):
            self.assertFalse([s for s in direct(line)["shots"] if s.get("big")], line)

    def test_other_ways_to_say_it(self):
        for line, kind in (("The lights just went out!", "blackout"), ("The power just went out!", "blackout"), ("The lights flicker and go out!", "blackout"),
                           ("The ground starts shaking!", "quake"), ("The ground shook!", "quake"), ("Oh no, it blows up!", "blast"),
                           ("I was asleep when the lights went out.", "blackout")):
            self.assertEqual(direct(line)["shots"][0].get("big"), kind, line)

    def test_calm_and_serious_videos_only_go_dark(self):
        for kw in ({"calm": True}, {"title": "How 300 people died in the war"}):
            self.assertFalse([s for s in direct("The car explodes!", **kw)["shots"] if s.get("big")], kw)
            self.assertEqual(direct("The lights go out.", **kw)["shots"][0].get("big"), "blackout", kw)

    def test_not_what_could_happen(self):
        r = direct("This volcano could explode any day.\nNot an earthquake, just my stomach.\n"
                   "An explosion of flavour.\nA flood of messages.")
        self.assertEqual([s.get("big") for s in r["shots"]], [None] * 4)

    def test_a_meteor_cutaway_gives_way_to_the_meteor(self):
        shots = [{"line": "A meteor crashed down.", "cutaway": "meteor", "beat_group": 0}]
        direct_story.big_events(shots, set_name="park")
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


class WhatTheWriterMayUse(unittest.TestCase):
    """Story mode's "one big moment" offered fire, a ghost, a guest or a thing to hold: 2 of 413 videos had a big event."""
    def test_by_place_and_kind(self):
        import llm_writer
        out, inside = ({"indoor": False}, {"indoor": True})
        note = llm_writer.big_note("what_if", out)
        for word in ("explodes", "meteor", "giant wave", "ground shakes", "lights go out"):
            self.assertIn(word, note)
        self.assertNotRegex(llm_writer.big_note("what_if", inside), "meteor|wave")
        self.assertNotRegex(llm_writer.big_note("what_if", {}), "meteor|wave")
        self.assertEqual(llm_writer.big_note("deep_theory", out), "")               # calm
        self.assertEqual(llm_writer.big_note("what_if", out, "How 300 people died in the war"), "")
        self.assertEqual(llm_writer.big_note("method", out), "")
        self.assertNotRegex(llm_writer.big_note("fake_lore", out), "meteor|wave")   # another place every line

    def test_the_page_says_if_it_is_outdoors(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web"))
        import types
        from unittest import mock
        import make_web
        got = []

        def write(url, model, title, char, set_info, **kw):
            got.append(set_info["indoor"])
            return ["Hi."]
        with mock.patch.object(make_web.llm, "generate_script", write):
            for sid in ("park", "r_living_room", "new:somewhere odd"):
                page = types.SimpleNamespace(body_json=lambda sid=sid: {"title": "t", "set": sid, "template": "what_if"}, send_json=lambda *a: a)
                make_web.handle(page, "POST", ["ai", "script"])
        self.assertEqual(got, [False, True, None])

    def test_what_it_is_told_to_say_really_happens(self):
        for line, kind in (("Something explodes!", "blast"), ("A meteor falls!", "meteor"), ("A giant wave comes!", "wave"),
                           ("The ground shakes!", "quake"), ("The lights go out!", "blackout")):
            self.assertEqual(direct(line, simple=True, beat_words=4)["shots"][0].get("big") or
                             next((s["big"] for s in direct(line, simple=True, beat_words=4)["shots"] if s.get("big")), None), kind, line)


if __name__ == "__main__":
    unittest.main()
