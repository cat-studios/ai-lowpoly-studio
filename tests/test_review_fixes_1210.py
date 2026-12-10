"""Fixes from the 2026-12-10 review of the feature tests and the auto-made videos."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))

import autodirect  # noqa: E402
import direct_lines  # noqa: E402
import direct_story  # noqa: E402
import llm_lines  # noqa: E402
import settings as S  # noqa: E402
import visual_plan  # noqa: E402


class Fixes(unittest.TestCase):
    def test_two_cutaways_keep_the_named_one(self):
        d, _ = direct_lines.parse_directions(
            "[cutaway: a tiebreaker sign, cutaway: a judge's gavel] Number 2: The judge's vote.", [])
        self.assertEqual(d.get("cutaway"), "a judge's gavel")
        self.assertNotIn("want", d)

    def test_second_name_label_goes(self):
        self.assertEqual(llm_lines.fix_label("Pip: Lavender: That's real.", ["lavender"]), "Pip: That's real.")
        self.assertEqual(llm_lines.fix_label("Speed round: Cats: yes.", ["lavender"]), "Speed round: Cats: yes.")

    def test_thing_names(self):
        self.assertEqual(visual_plan.thing_name("résumés"), "resumes")
        self.assertEqual(visual_plan.thing_name("coin tower taller than her"), "coin_tower")
        self.assertEqual(visual_plan.thing_name("padlocks side by side"), "padlocks")
        self.assertEqual(visual_plan.thing_name("folder icon with catgirl"), "folder_icon")
        self.assertTrue(visual_plan.is_vague("row"))

    def test_package_label_stops(self):
        self.assertEqual(direct_story.package_of("A bag of sugar, with a very serious label."), ("sugar_bag", "SUGAR"))
        self.assertEqual(direct_story.package_of("Look. NUT bag"), ("nut_bag", "NUT"))

    def test_lighter_is_not_smoking(self):
        line = "the pack gets lighter per watt!"
        self.assertTrue(direct_story.NOT_SMOKING.search(line))

    def test_bye_waves(self):
        r = autodirect.direct("Welcome to my room!\nOkay, that is the tour, nya!\nBye!", "park")
        self.assertEqual(r["shots"][-1]["action"], "wave")

    def test_no_far_camera_two_lines_running(self):
        r = autodirect.direct("Ever wondered what is inside a volcano?\n"
                              "A volcano is a mountain with a hot heart of melted rock.\n"
                              "First, the magma sits deep down in a huge chamber.\n"
                              "Second, the pressure builds and builds like a shaken soda.", "park", beat_words=4)
        far = set(direct_story.LINE_START_ONLY)
        groups = []
        for s in r["shots"]:
            if not groups or groups[-1][0] != s.get("beat_group"):
                groups.append((s.get("beat_group"), s.get("camera")))
        for (_, a), (_, b) in zip(groups, groups[1:]):
            self.assertFalse(a in far and b in far, groups)

    def test_characters_named_become_co_stars(self):
        old = S.character_ids, S.load_character
        S.character_ids = lambda: ["catgirl", "puppygirl"]
        S.load_character = lambda c: {"name": "Rosie" if c == "puppygirl" else "Lavender"}
        try:
            script = "Hi!\n[+rosie enter] Rosie: The law says barley."
            self.assertEqual(autodirect.characters_named(script, "catgirl"), ["puppygirl"])
            self.assertEqual(autodirect.characters_named("I met rosie today", "catgirl"), [])
        finally:
            S.character_ids, S.load_character = old

    def test_repeats_dropped(self):
        import llm_writer
        out = llm_writer.drop_repeats(["Five tiny rituals from a film. Which one first?", "Number 5: a navel.",
                                       "Five tiny rituals, one big choice. Which one first?", "Bye!"])
        self.assertEqual(len(out), 3)
        self.assertEqual(llm_writer.drop_repeats(["Cats are liquid.", "Dogs bark.", "Cats are liquid, really."])[-1],
                         "Cats are liquid, really.")      # the last line may echo the first

    def test_cloud_asks_for_no_thinking(self):
        import llm
        self.assertEqual(llm.openrouter_payload({"messages": []}, "m")["reasoning"], {"enabled": False})

    def test_sit_lasts_the_line(self):
        for end in ("\nOkay, up.", ""):          # also as the last line
            r = autodirect.direct("Hi.\nI sit down on my chair and stare at the wall." + end, "park", beat_words=4)
            self.assertTrue(all(s["action"] == "sit" for s in r["shots"] if s.get("beat_group") == 1))

    def test_every_year_framed_after_the_line(self):
        r = autodirect.direct("Some inventions changed everything.\nAround 1440 books could be copied fast.\n"
                              "In 1876 the first telephone call was made.\nAnd in 1969 people walked on the moon.",
                              "park", beat_words=4, title="Three inventions that changed everything")
        self.assertIn("frame_telephone_call", r["cast"])
        self.assertEqual(sum(k.startswith("frame_") for k in r["cast"]), 3)

    def test_software_is_not_a_thing(self):
        import propwords
        self.assertTrue(propwords.not_a_thing("git"))
        self.assertFalse(propwords.not_a_thing("laptop"))

    def test_cat_skips_lines_about_something_else(self):
        import pet
        self.assertTrue(pet.POINTS.search("That's my desk where the magic happens"))


    def test_computer_words_are_not_props(self):
        import visual_plan as V
        self.assertTrue(V.wrong_sense("second shell", "How does Ubuntu boot?"))
        self.assertTrue(V.is_junk("text line", "How does Linux boot?"))
        self.assertFalse(V.wrong_sense("shell", "A day at the beach"))
        self.assertFalse(V.wrong_sense("sea shell", "Linux shells"))

    def test_one_thing_budget(self):
        r = autodirect.direct("Volcanoes are wild.\n[+robot appear object] A robot checks it.\nA volcano erupts.\n"
                              "Then a meteor lands.\nAnd a dinosaur runs.\nA comet passes.\nA rocket flies.\n"
                              "A dragon wakes.\nThe end.", "park", beat_words=4, title="Volcanoes")
        shown = {k for k, v in r["cast"].items() if v.get("type") != "person"}
        shown |= {s["cutaway"] for s in r["shots"] if s.get("cutaway")}
        self.assertLessEqual(len(shown), 3)

if __name__ == "__main__":
    unittest.main()
