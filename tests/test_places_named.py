"""A "[@ ...]" that names no place changes nothing; a place is matched by what it is, not by one word that goes with it
(ten method videos, 2026-12-25: "[@ place, phone: call]" made a place called "place", "NASA HQ" was the moon, the first
underground train ran through a science lab)."""
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))

import autodirect  # noqa: E402
import catalog  # noqa: E402
import direct_lines as DL  # noqa: E402
import direct_places as DP  # noqa: E402

READY = {k: v for k, v in catalog.all_sets().items() if v.get("kind") == "ready"}


class NoPlace(unittest.TestCase):
    def test_prompt_words_marks_and_people_are_no_place(self):
        for word in ("place", "dad", "somewhere", "here", "location", "the same place", "place: here", "new place", "front", "mom",
                     "new:place", "Location:", "..."):
            d, text = DL.parse_directions(f"[@ {word}, phone: call] It gets hot.", [])
            self.assertNotIn("scene", d, word)
            self.assertEqual((d.get("phone"), text), ("call", "It gets hot."), word)

    def test_who_works_there_is_a_place(self):
        for said in ("dentist", "the dentist", "mechanic", "doctor", "the police"):
            self.assertEqual(DL.parse_directions(f"[@ {said}] Hi.", [])[0].get("scene"), said)

    def test_a_label_is_only_a_label(self):
        for said, want in (("place: dusty library", "dusty library"), ("Location: NASA HQ - a clean", "NASA HQ - a clean"),
                           ("a kitchen", "a kitchen"), ("new:rooftop terrace", "new:rooftop terrace"), ("police station", "police station"),
                           ("the place under the stairs", "the place under the stairs"), ("virtuvė", "virtuvė")):
            self.assertEqual(DL.parse_directions(f"[@ {said}, happy] Hi.", [])[0].get("scene"), want, said)

    def test_the_video_stays_where_it_is(self):
        shots = autodirect.direct("[happy] Hello there.\n[@ kitchen] Now I cook.\n[@ place, phone: call] It gets hot.\nReally hot.",
                                  "cafe", None, {}, "reuse", simple=True, title="x")["shots"]
        self.assertEqual({s.get("set") for s in shots if s.get("line") in ("It gets hot.", "Really hot.")}, {"r_kitchen"})
        self.assertTrue(any(s.get("phone") == "call" for s in shots))


class WhatItIs(unittest.TestCase):
    def match(self, place, sets=None):
        with mock.patch.object(DP, "recent_sets", return_value=[]), mock.patch("missed_places.record", lambda p: None):
            return DP.match_set(place, sets or READY, "new")

    def test_one_word_that_goes_with_a_place_is_not_the_place(self):
        for place in ("NASA HQ", "NASA HQ - a clean", "place: NASA HQ", "rocket factory", "NASA headquarters"):
            self.assertTrue(self.match(place).startswith("new:"), place)

    def test_what_the_place_is_wins_a_tie(self):
        for place, want in (("a dusty kitchen", "r_kitchen"), ("a sunny sidewalk", "r_city_street"), ("NASA office", "r_office")):
            self.assertEqual(self.match(place), want, place)

    def test_places_found_as_before(self):
        for place, want in (("quiet attic floor", "r_attic"), ("a kitchen counter", "r_kitchen"), ("hospital waiting area", "r_hospital"),
                            ("a cosy tea room", "cafe"), ("street with heavy objects", "r_city_street"), ("on the moon", "r_moon"),
                            ("bottom of the ocean", "r_beach"), ("under the stairs", "r_tiled_stairwell"), ("mars", "r_moon"),
                            ("dentist", "r_hospital"), ("the dentist", "r_hospital"), ("doctor", "r_hospital"), ("mechanic", "r_garage_workshop"),
                            ("castle hall", "r_castle"), ("car wash", "r_city_street"), ("barista counter", "cafe"),
                            ("hacker den", "r_control_room"), ("front porch", "r_suburb_street"), ("queen's chamber", "r_castle"),
                            ("astronaut quarters", "r_moon"), ("wedding venue", "r_flower_shop"), ("traffic jam", "r_city_street"),
                            ("a rocket", "r_moon"), ("bus station", "r_city_street"), ("fishing village", "r_harbour"),
                            ("dentist's waiting room", "r_hospital"), ("lighthouse stairs", "r_lighthouse")):
            self.assertEqual(self.match(place), want, place)


class NoAI(unittest.TestCase):
    def test_the_title_s_words_find_a_place_as_before(self):
        with mock.patch("llm.place_for_title", side_effect=OSError("off")), mock.patch.object(DP, "recent_sets", return_value=[]), \
                mock.patch("missed_places.record", lambda p: None):
            for title, want in (("Does my cat sleep 16 hours?", "r_bedroom"), ("What if you woke up getting out of bed?", "r_bedroom")):
                self.assertEqual(DP.auto_set(title, "reuse", {"url": "http://x", "model": "m"}, log=lambda *a: None)[0], want, title)


class OfTheTitle(unittest.TestCase):
    def test_the_place_a_title_names(self):
        for title, want in (("How did the first underground train run?", ("r_train_platform", "r_train")),
                            ("What is inside a volcano?", ("r_volcano",)), ("How does a bank turn money into loans?", ("r_bank",)),
                            ("Which is deeper, the Mariana Trench or a swimming pool?", ("r_swimming_pool",)),
                            ("Why is the Moon so dusty?", ("r_moon",)), ("What happens in a hospital at night?", ("r_hospital",)),
                            ("What if the moon disappeared?", ("r_moon",)), ("Who lives in a lighthouse?", ("r_lighthouse",)),
                            ("What was in the Pharaoh\u2019s tomb?", ("r_tomb",)), ("What hides in the forest?", ("r_forest_clearing",))):
            with mock.patch.object(DP, "recent_sets", return_value=[]):
                self.assertIn(DP.ready_for_title(title), want, title)

    def test_what_stands_in_the_place(self):
        with mock.patch.object(DP, "recent_sets", return_value=[]):
            for title, want in (("What's hidden under the library chair?", "r_library"), ("Who sleeps in the hospital bed?", "r_hospital"),
                                ("What is behind the attic door?", "r_attic"), ("What lives on the forest floor?", "r_forest_clearing"),
                                ("What is a coffee table?", None), ("What is under the garden chair?", None), ("What is a flower bed?", None),
                                ("What is a pool table?", None), ("What is a kitchen floor plan?", None)):
                self.assertEqual(DP.ready_for_title(title), want, title)

    def test_the_least_used_of_two(self):
        with mock.patch.object(DP, "recent_sets", return_value=["r_train"]):
            self.assertEqual(DP.ready_for_title("Why did this train disappear?"), "r_train_platform")

    def test_half_a_name_a_verb_or_a_saying_is_not_the_place(self):
        for title in ("Why do bridges sway?", "How does a dentist bridge work?", "How do you train a cat?", "Can you train your brain?",
                      "Why do river banks flood?", "What is a power bank?", "What is a bank holiday?", "How does birth control work?",
                      "What is remote control lag?", "Why do cats control you?", "What does a school of fish do?", "What is a gene pool?",
                      "What is a castle in chess?", "How do sand castles stay up?", "What is a hospital pass?", "What is a phone farm?",
                      "What is a pet rock?", "What is a mountain dew?", "What makes a garden snail slow?", "Why are clouds white?",
                      "How a jungle gym got its name", "Why do dogs howl at the moon?", "Why do we say over the moon?",
                      "Why does the kitchen sink smell?", "How does a witch fly?"):
            self.assertIsNone(DP.ready_for_title(title), title)

    def test_a_shared_word_is_not_the_place(self):
        for title in ("Does ice float?", "What if cats could talk?", "Why are flamingos pink?", "Why is your phone so powerful?",
                      "What is a Tsundere?", "What if a house changed every day?", "How do gas prices change so fast?", "", None):
            self.assertIsNone(DP.ready_for_title(title), title)


if __name__ == "__main__":
    unittest.main()
