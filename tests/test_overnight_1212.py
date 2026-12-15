"""Fixes from the overnight auto-made videos of 2026-12-12."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import actors as AC          # noqa: E402
import direct_story as D     # noqa: E402
import llm_lines as L        # noqa: E402
import llm_writer as W       # noqa: E402


class WriterSlips(unittest.TestCase):
    def test_plan_notes_are_not_said(self):
        lines, _ = L.tidy_writer_lines(["[hold: trophy] Zero hits. (on screen: a silver trophy)",
                                        "Pip: (on screen: her nose on the glass)"], {"name": "Lavender"})
        self.assertEqual(lines, ["[hold: trophy] Zero hits."])

    def test_spoken_phrases_are_no_people(self):
        self.assertEqual(L.fix_label("[+think_about_it enter] Think about it: Every song.", {"lavender"}),
                         "Think about it, every song.")
        self.assertNotIn("+enter_my_ledger", L.fix_label("[+enter_my_ledger enter] Enter my ledger: A beast!"))
        self.assertEqual(L.fix_label("Mom: Hi honey"), "Mom: Hi honey")

    def test_no_example_objects_to_copy(self):
        for word in ("binder clip", "phone charger", "bed with wheels"):
            self.assertNotIn(word, W.SHOW_RULE)


class Smoking(unittest.TestCase):
    def test_a_thing_smoking_is_not_her(self):
        self.assertEqual(D.vice_of("Wait. Why is my card smoking?!"), (None, False))
        self.assertEqual(D.vice_of("My bedroom smells like smoke tonight."), (None, False))
        self.assertEqual(D.vice_of("I smoke when I'm stressed.")[0], "cigarette")
        self.assertEqual(D.vice_of("Time for a smoke break.")[0], "cigarette")


class Actors(unittest.TestCase):
    def test_a_thing_is_not_an_actor_by_a_side_word(self):
        dude = {"id": "beach_dude", "name": "Beach Dude", "role": "surfer at the beach", "kind": "generic"}
        old = AC.all_actors
        AC.all_actors = lambda: [dude]
        try:
            self.assertIsNone(AC.pick("beach_towel"))
            self.assertEqual(AC.pick("beach_dude")["id"], "beach_dude")
        finally:
            AC.all_actors = old


class StoryMode(unittest.TestCase):
    def test_on_by_default(self):
        import settings as S
        self.assertTrue(S.DEFAULTS["story"]["simple"])

    def test_director_adds_no_extras(self):
        import autodirect
        script = ("Wait, my shadow just blinked on its own?\n[surprised] I waved, and it waved a cup of coffee back.\n"
                  "So I asked my shadow nicely, like a grown-up.\n[sad] It just shrugged and walked off the wall.\n"
                  "[happy] Now I have the whole floor to myself, nya.")
        r = autodirect.direct(script, "home", title="What if your shadow stopped copying you?", simple=True,
                              teaser=False, deadpan=False)
        for s in r["shots"]:
            for k in ("emote", "react", "teaser", "deadpan", "hud", "cutaway"):
                self.assertNotIn(k, s)
        self.assertFalse([w for w, c in r["cast"].items() if c.get("demo")])

    def test_a_hold_the_script_asks_for_is_kept(self):
        # "[hold: toaster]" was dropped in Story mode: a toaster video without a toaster (production, 2026-12-15)
        import autodirect
        r = autodirect.direct("Why does it burn one side?\n[hold: toaster] [angry] This toaster is so dramatic!\n"
                              "I poured coffee in my lucky cup.", "r_kitchen", title="Why does my toaster burn one side?",
                              simple=True, teaser=False, deadpan=False)
        events = [(e["who"], e["do"]) for s in r["shots"] for e in s.get("events") or []]
        self.assertEqual(events, [("toaster", "hold"), ("toaster", "vanish")])     # and no cup of its own

    def test_a_label_for_someone_brought_on_is_them(self):
        import autodirect
        r = autodirect.direct("[+past_self appear ghost] Past Lavender: You did.\nPast Lavender: Some memories burn.",
                              "home")
        self.assertEqual(list(r["cast"]), ["past_self"])


if __name__ == "__main__":
    unittest.main()
