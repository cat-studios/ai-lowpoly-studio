"""Review of the 2026-12-07 production videos: things flashing on and off, unasked hugs, places as props."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))

import direct_story  # noqa: E402
import visual_plan as V  # noqa: E402


def shot(g, *events):
    s = {"line": f"line {g}", "beat_group": g}
    if events:
        s["events"] = list(events)
    return s


class SettleThings(unittest.TestCase):
    def test_held_then_brought_on_is_not_a_flash(self):
        # the memories video: [hold: watch], then "+watch appear" + its put-away on the same shot
        shots = [shot(1, {"who": "watch", "do": "hold"}), shot(1),
                 shot(2, {"who": "watch", "do": "appear", "kind": "thing", "to": [1, 0]}, {"who": "watch", "do": "vanish"})]
        cast = {"watch": {"type": "thing", "held": True, "demo": True}}
        direct_story.settle_things(shots, cast)
        self.assertEqual([e["do"] for e in shots[2]["events"]], ["appear"])

    def test_gone_and_back_soon_just_stays(self):
        dog = {"type": "thing", "demo": True}
        shots = [shot(1, {"who": "dog", "do": "appear", "to": [1, 0]}), shot(2), shot(3),
                 shot(4, {"who": "dog", "do": "vanish"}), shot(5, {"who": "dog", "do": "appear", "to": [1, 0]}),
                 shot(6), shot(7, {"who": "dog", "do": "vanish"})]
        direct_story.settle_things(shots, {"dog": dog})
        evs = [(i, e["do"]) for i, s in enumerate(shots) for e in s.get("events") or []]
        self.assertEqual(evs, [(0, "appear"), (6, "vanish")])

    def test_a_shown_thing_stays_two_lines(self):
        shots = [shot(1, {"who": "dog", "do": "appear", "to": [1, 0]}), shot(1), shot(2, {"who": "dog", "do": "vanish"}),
                 shot(3), shot(4)]
        direct_story.settle_things(shots, {"dog": {"type": "thing", "demo": True}})
        self.assertNotIn("events", shots[2])
        self.assertEqual(shots[3]["events"], [{"who": "dog", "do": "vanish"}])

    def test_short_stay_at_the_end_stays_to_the_end(self):
        shots = [shot(1), shot(2, {"who": "dog", "do": "appear", "to": [1, 0]}), shot(3, {"who": "dog", "do": "vanish"})]
        direct_story.settle_things(shots, {"dog": {"type": "thing", "demo": True}})
        self.assertNotIn("events", shots[2])

    def test_the_scripts_own_things_and_people_are_left_alone(self):
        shots = [shot(1, {"who": "van", "do": "crash_in"}, {"who": "mom", "do": "enter"}),
                 shot(2, {"who": "van", "do": "vanish"}, {"who": "mom", "do": "exit"})]
        direct_story.settle_things(shots, {"van": {"type": "thing"}, "mom": {"type": "person"}})
        self.assertEqual(len(shots[1]["events"]), 2)

    def test_signs_keep_their_own_timing(self):
        shots = [shot(1, {"who": "sign_x", "do": "appear", "to": [1, 0]}), shot(2, {"who": "sign_x", "do": "vanish"})]
        direct_story.settle_things(shots, {"sign_x": {"type": "thing", "demo": True, "place_sign": True}})
        self.assertEqual(shots[1]["events"], [{"who": "sign_x", "do": "vanish"}])

    def test_three_things_a_video(self):
        self.assertEqual(direct_story.MAX_VIDEO_THINGS, 3)
        self.assertEqual(V.MAX_THINGS, 3)


class NoUnaskedHugs(unittest.TestCase):
    def apply(self, line, do):
        return V.apply([line], [line], [{"show": "", "do": do, "shot": "her"}], log=lambda *a: None)[0]

    def test_plan_hug_on_a_line_without_one_is_dropped(self):
        self.assertNotIn("hug", self.apply("Every hallway memory gone before search teams arrive.", "hugs her friend"))

    def test_plan_hug_when_the_line_says_it(self):
        self.assertIn("hug", self.apply("Come here, I need a hug!", "hugs her friend"))

    def test_pat_is_not_path(self):
        self.assertFalse(V.SOCIAL_SAID.search("The path to the patio"))
        self.assertTrue(V.SOCIAL_SAID.search("Let me pat your head"))


class PlacesAreNotProps(unittest.TestCase):
    def test_rooms(self):
        for n in ("school hallway", "classroom", "school_library", "train station"):
            self.assertTrue(V.is_junk(n), n)
        for n in ("school building model", "volcano", "little house", "fire alarm", "mars"):
            self.assertFalse(V.is_junk(n), n)


if __name__ == "__main__":
    unittest.main()
