"""Visual-first planning: the plan's show / do / shot written into the script as director words, the recap cutaways
and plan objects staying things."""
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))

import autodirect  # noqa: E402
import llm  # noqa: E402
import llm_writer  # noqa: E402
import visual_plan as V  # noqa: E402

QUIET = dict(log=lambda *a: None)


class Names(unittest.TestCase):
    def test_thing_name(self):
        self.assertEqual(V.thing_name("a giant wireless charging bed"), "wireless_charging_bed")
        self.assertEqual(V.thing_name("a bed with wheels"), "bed_with_wheels")
        self.assertEqual(V.thing_name("the red mug"), "mug")
        self.assertLessEqual(len(V.thing_name("an extremely long industrial cooling tower made of glass")), 24)
        for show, want in (("the cable stretched to its limit", "cable"), ("a tangled mess of wires", "wires"),
                           ("an outlet robot that drives to you", "outlet_robot"), ("the black cord again", "cord"),
                           ("a sinking memory foam pillow", "memory_foam_pillow"), ("a measuring tape", "measuring_tape")):
            self.assertEqual(V.thing_name(show), want, show)

    def test_her_body_is_not_a_thing(self):
        out = V.apply(["Look."], ["Look."], [{"show": "her giant paw", "do": "", "shot": "thing"}], **QUIET)
        self.assertNotIn("paw", out[0])

    def test_do_words(self):
        self.assertEqual(V._do_word("points at it"), ("point", False))
        self.assertEqual(V._do_word("lies on the bed"), ("lie_down bed", False))
        self.assertEqual(V._do_word("holds it up"), (None, False))
        self.assertEqual(V._do_word("talks"), (None, False))
        self.assertEqual(V._do_word("juggles"), ("do:juggles", True))


class Apply(unittest.TestCase):
    def run_it(self, lines, vis):
        return V.apply(lines, lines, vis, **QUIET)

    def test_hold_and_appear(self):
        out = self.run_it(["Look at my mug.", "Now a whole fridge."],
                          [{"show": "a mug", "do": "holds it up", "shot": "thing"},
                           {"show": "a fridge", "do": "points", "shot": "thing"}])
        self.assertIn("hold: mug", out[0])
        self.assertIn("+fridge appear object", out[1])
        self.assertIn("medium", out[1])
        self.assertIn("point", out[1])

    def test_stage_limit(self):
        vis = [{"show": s, "do": "points", "shot": "thing"} for s in ("a fridge", "a piano", "a car")]
        out = self.run_it(["My fridge.", "A piano.", "A car."], vis)
        self.assertIn("+fridge vanish", out[2])
        self.assertIn("+car appear object", out[2])

    def test_same_thing_stays(self):
        vis = [{"show": "a fridge", "do": "", "shot": "thing"}, {"show": "the big fridge", "do": "", "shot": "thing"}]
        out = self.run_it(["One.", "Two."], vis)
        self.assertNotIn("appear", out[1])

    def test_own_brackets_win(self):
        out = self.run_it(["[closeup, laugh] Ha.", "[cutaway: a volcano] Boom."],
                          [{"show": "", "do": "points", "shot": "wide"},
                           {"show": "a fridge", "do": "", "shot": "thing"}])
        self.assertEqual(out[0], "[closeup, laugh] Ha.")
        self.assertNotIn("fridge", out[1])

    def test_not_a_thing_and_new_do_cap(self):
        vis = [{"show": "", "do": "waves", "shot": "high"}, {"show": "rain", "do": "juggles", "shot": "her"},
               {"show": "", "do": "juggles", "shot": "her"}, {"show": "", "do": "yodels", "shot": "her"},
               {"show": "", "do": "moonwalks", "shot": "her"}]
        out = self.run_it(["Hook.", "Rain.", "One.", "Two.", "Three."], vis)
        self.assertEqual(out[0], "Hook.")             # the hook keeps the director's close-up push-in
        self.assertEqual(out[1], "Rain.")             # not a thing - and its action goes with it
        self.assertIn("do:juggles", out[2])
        self.assertIn("do:yodels", out[3])
        self.assertNotIn("do:", out[4])

    def test_a_new_place_clears_the_stage(self):
        vis = [{"show": "a fridge", "do": "", "shot": "thing"}, {"show": "a piano", "do": "", "shot": "thing"},
               {"show": "a car", "do": "", "shot": "thing"}]
        out = self.run_it(["One.", "Two.", "[@ street] Three."], vis)
        self.assertNotIn("vanish", out[2])


class Plan(unittest.TestCase):
    def test_dict_and_string_beats(self):
        answer = {"answer": "x", "punchline": "y", "beats": [
            {"say": "Your charger is short.", "show": "phone charger", "do": "lies in bed", "shot": "top"},
            "A plain beat.", {"say": "Buy a cable.", "show": "usb cable", "do": "holds it", "shot": "thing"}]}
        with mock.patch.object(llm, "chat_json", return_value=answer):
            p = llm_writer.plan_script("u", "m", "Why is my charger short?", {"name": "Lila"}, 3, "fun")
        self.assertEqual(p["beats"][0], "Your charger is short.")
        self.assertEqual(p["visuals"][0]["show"], "phone charger")
        self.assertEqual(p["visuals"][0]["shot"], "top")
        self.assertEqual(p["visuals"][1].get("show") or "", "")


class Recap(unittest.TestCase):
    def test_recap_line_cuts_to_each_thing(self):
        lines = ["Why does your charger never reach your bed?", "Let's fix that: a three metre cable.",
                 "So clip it to the headboard with a binder clip.", "Better: an outlet robot that drives to you.",
                 "So the bed gets wheels and drives to the wall!",
                 "A longer cable, a binder clip, an outlet robot, a bed with wheels. Solved."]
        vis = [{"show": "", "do": "lies in bed", "shot": "top"},      # (3 things a video since 2026-12-07)
               {"show": "a long usb cable", "do": "holds it up", "shot": "thing"},
               {"show": "binder clip", "do": "points", "shot": "thing"},
               {"show": "outlet robot", "do": "points at it", "shot": "thing"},
               {"show": "a giant bed with wheels", "do": "celebrates", "shot": "wide"}, {"show": "", "do": "", "shot": "her"}]
        out = V.apply(lines, lines, vis, **QUIET)
        r = autodirect.direct("\n".join(out), "cafe", beat_words=4)
        last = max(s.get("beat_group", 0) for s in r["shots"])
        cuts = [s.get("cutaway") for s in r["shots"] if s.get("beat_group") == last and s.get("cutaway")]
        self.assertGreaterEqual(len(cuts), 3)
        self.assertLessEqual(len([w for w, c in r["cast"].items() if c.get("type") == "thing"]), 3)   # a video's cap
        self.assertEqual(r["cast"]["outlet_robot"]["type"], "thing")      # a robot gadget, not a person

    def test_first_thing_only_and_medium_on_arrival(self):
        self.assertEqual(V.thing_name("candle, then bag"), "candle")
        self.assertEqual(V.thing_name("a mug and a spoon"), "mug")
        vis = [{"show": "", "do": "", "shot": "her"}, {"show": "a fridge", "do": "", "shot": "thing"},
               {"show": "the fridge", "do": "", "shot": "thing"}]
        lines = ["Hook.", "One fridge here.", "Two here."]
        out = V.apply(lines, lines, vis, **QUIET)
        self.assertIn("medium", out[1])
        self.assertEqual(out[2], "Two here.")

    def test_planned_objects_stand_beside_her_demo_sized(self):
        r = autodirect.direct("[+fridge appear object] My fridge.\n[+piano appear object] A piano.", "cafe")
        evs = {e["who"]: e for s in r["shots"] for e in s.get("events", []) if e.get("do") == "appear"}
        self.assertTrue(r["cast"]["fridge"]["demo"] and r["cast"]["piano"]["demo"])
        self.assertEqual(len(evs["fridge"]["to"]), 2)
        self.assertNotEqual(evs["fridge"]["to"][0] > 0, evs["piano"]["to"][0] > 0)     # her two sides

    def test_object_word_keeps_a_thing(self):
        r = autodirect.direct("[+robot appear object] Meet my robot.", "cafe")
        self.assertEqual(r["cast"]["robot"]["type"], "thing")


if __name__ == "__main__":
    unittest.main()
