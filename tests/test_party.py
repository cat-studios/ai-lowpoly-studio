"""Party chaos (2026-12-12/13, from an eggnog Reel the user sent): everyone dances, chaos verbs, facts as big text."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import autodirect as A       # noqa: E402
import catalog               # noqa: E402
import direct_story as DS    # noqa: E402
import llm_lines as L        # noqa: E402
import llm_writer as W       # noqa: E402
import overlays as O         # noqa: E402
import templates as T        # noqa: E402

SCRIPT = ("[+aunt enter] Everyone's here for eggnog night!\n[header: RAW EGGS + SUGAR] Raw eggs and sugar.\n"
          "Aunt: Just drink it!\n[+chicken flung] A chicken just flew past!\n[+tree tips_over] And the tree goes down.")


class Party(unittest.TestCase):
    def direct(self):
        pace = T.pacing("party")
        pace.update(simple=True, teaser=False, deadpan=False, move_every=0)
        return A.direct(SCRIPT, "home", title="What is eggnog?", **pace)

    def test_chaos_verbs_on_anything(self):
        evs = [e for s in self.direct()["shots"] for e in s.get("events") or []]
        self.assertIn({"who": "chicken", "do": "fling"}, evs)
        self.assertIn({"who": "tree", "do": "tip_over"}, evs)
        self.assertIn("fling", catalog.CAST_VERBS)

    def test_everyone_dances(self):
        shots = self.direct()["shots"]
        self.assertTrue(all(s.get("party") for s in shots))
        self.assertTrue(all(s.get("listen") in catalog.ANIMS for s in shots))
        self.assertTrue(any(s.get("action") in ("dance", "groove", "shimmy", "disco", "raise_roof", "hula",
                                                "penguin", "macarena") for s in shots[1:]))
        tip = next(s for s in shots if any(e["do"] == "tip_over" for e in s.get("events") or []))
        self.assertEqual(tip["camera"], "wide")

    def test_facts_and_search_show_with_extras_off(self):
        self.assertEqual(T.TEMPLATES["party"]["hud_always"], ("header", "search"))
        items, _ = O.parse("search: what is eggnog actually made of")
        self.assertEqual(items[0]["text"], "what is eggnog actually made of")
        self.assertTrue(O._search("what is eggnog", 216, 384, 1.0, 3.0))

    def test_story_mode_writer_may_use_the_kinds_tools(self):
        self.assertIn("Nothing else in brackets - no meters", W.STORY_RULES)
        self.assertTrue(T.TEMPLATES["party"]["story_tools"])
        self.assertIn("aunt", catalog.PERSON_WORDS)


class RealThrows(unittest.TestCase):
    """12 of 14 party videos threw "anything", the instructions' own word, so nothing flew (2027-01-01)."""
    def named(self, line):
        return DS.name_thrown([line])[0]

    def test_the_line_says_what_flies(self):
        for said, who in (("Someone just flung a chicken wing!", "chicken_wing"), ("Uh oh! Someone just flung eggs!", "eggs"),
                          ("A rogue cupcake just flew across the room!", "cupcake"), ("Whoa! Cake\u2019s flying everywhere!", "cake"),
                          ("I just tripped over a chicken, nya!", "chicken"), ("Pip: Squeak! Apples, nuts, dates!", "apples"),
                          ("Aaaah! A rocket just took out the bicycle!", "rocket"), ("There goes the chair!", "chair"),
                          ("The cake is going down!", "cake"), ("THE TOASTER IS AIRBORNE!", "toaster")):
            self.assertEqual(self.named(f"[+anything fling] {said}"), f"[+{who} fling] {said}")
        self.assertEqual(self.named("[angry, +thing tips_over] And the cake stand\u2019s next!"),
                         "[angry, +cake_stand tip_over] And the cake stand\u2019s next!")
        self.assertEqual(self.named("[+thing tip_over] The flour bin just tipped over!"), "[+bin tip_over] The flour bin just tipped over!")

    def test_nothing_rather_than_something_wrong(self):
        for said in ("Oh no! Kulfi just flew across the room!", "Whoa!", "He recorded it on 8-tracks, you know!",
                     "Uncle just lost his mind!", "It hit me like a rocket!", "My aunt and the whole family scream."):
            self.assertEqual(self.named(f"[+anything fling] {said}"), said)
        self.assertEqual(self.named("[+grandma enter, +anything fling] Oh, no! Not the barley!"), "[+grandma enter] Oh, no! Not the barley!")

    def test_only_what_something_happens_to(self):
        for said in ("They're celebrating fixing a broken pump?", "Nobody brought a cake.", "Piece of cake!", "It's as light as a feather.",
                     "The sink is leaking.", "My phone says it's late.", "That's ten dollars a bottle.", "What a sugar rush!",
                     "Uncle just flew into the cake!", "Aunt flew over the piano!", "Uncle hits the piano!", "Nobody threw the cake!",
                     "The next recipe calls for milk!"):
            self.assertEqual(self.named(f"[+anything fling] {said}"), said)
        self.assertEqual(self.named("[+anything fling] Cookie: Hey!"), "Cookie: Hey!")          # a name, not a cookie

    def test_what_flies_comes_before_what_it_hits(self):
        self.assertEqual(self.named("[+anything fling] The chicken hit the lamp!"), "[+chicken fling] The chicken hit the lamp!")
        self.assertEqual(self.named("[+cupcake fling, +thing tip_over] The cupcake hit the candles!"),
                         "[+cupcake fling, +candles tip_over] The cupcake hit the candles!")

    def test_a_name_filled_into_the_placeholder(self):
        self.assertEqual(self.named("[+<grandma> fling] Grandma flew past the cake!"), "[+grandma fling] Grandma flew past the cake!")
        self.assertEqual(self.named("[+<chicken> fling] There it goes!"), "[+chicken fling] There it goes!")
        self.assertEqual(self.named("[+<a chicken> fling] There it goes!"), "[+chicken fling] There it goes!")
        for copied in ("thing", "name", "object name", "that object", "their name", "who or what this line names"):
            self.assertEqual(self.named(f"[+<{copied}> fling] The cake flew!"), "[+cake fling] The cake flew!")

    def test_directions_on_a_line_of_their_own(self):
        lines, _ = L.tidy_writer_lines(["[+anything fling]", "The cupcake just flew!"])
        self.assertEqual(lines, ["[+cupcake fling] The cupcake just flew!"])

    def test_knocked_over_is_no_place(self):
        said = "Someone knocked over the cake stand!"
        self.assertEqual(self.named(f"[+thing tip_over] {said}"), f"[+cake_stand tip_over] {said}")

    def test_two_in_one_line_are_two_things(self):
        self.assertEqual(self.named("[+anything fling, +thing tip_over] The cupcake hit the candles!"),
                         "[+cupcake fling, +candles tip_over] The cupcake hit the candles!")
        self.assertEqual(self.named("[+anything fling, +thing tip_over] The cupcake!"), "[+cupcake fling] The cupcake!")

    def test_what_has_a_name_stays(self):
        for line in ("[+uncle fling] Uncle flew past a cake!", "[+chicken fling, +rosie enter] Rosie: Arf!", "[+thing appear shadow] A cake?",
                     "[+someone fling] Cake!", "No brackets, a cake."):
            self.assertEqual(self.named(line), line)

    def test_the_director_and_the_writers_cleanup_use_it(self):
        script = "[+aunt enter] It's party time!\n[+anything fling] A rogue cupcake just flew across the room!\n[+thing tip_over] Whoa!"
        out = A.direct(script, "home", title="What is a cupcake?", **{**T.pacing("party"), "simple": True})
        evs = [e for s in out["shots"] for e in s.get("events") or []]
        self.assertIn({"who": "cupcake", "do": "fling"}, evs)
        self.assertFalse({"anything", "thing"} & ({e["who"] for e in evs} | set(out["cast"])))
        lines, _ = L.tidy_writer_lines(["[+<name of that thing> fling] The cupcake flew!", "[+anything fling] Whoa!"])
        self.assertEqual(lines, ["[+cupcake fling] The cupcake flew!", "Whoa!"])

    def test_the_writer_gets_no_word_to_copy(self):
        self.assertNotRegex(T.TEMPLATES["party"]["story_tools"] + T.TEMPLATES["party"]["script"], r"\+(?:any)?thing\b")


class Copied(unittest.TestCase):
    def test_no_fact_to_copy(self):
        """"WEST POINT 1826" stood over a video about birthday candles (2027-01-01)."""
        self.assertNotRegex(T.TEMPLATES["party"]["script"] + T.TEMPLATES["party"]["story_tools"], r"\[header: [A-Z0-9 +]{6,}\]")

    def test_candles_on_a_cake_are_no_grave(self):
        from direct_lines import pose_of
        for line in ("They put candles on cakes.", "Why do we put candles on birthday cakes?", "I put flowers in my hair."):
            self.assertIsNone(pose_of(line), line)
        for line in ("I put flowers on her grave.", "She placed some candles.", "I placed the flowers there."):
            self.assertEqual(pose_of(line), "kneel_place", line)


class SeatedMacro(unittest.TestCase):
    def test_no_macro_while_sitting(self):
        import run_episode as R
        ep = {"set": "zz_none", "shots": [{"action": "sit", "camera": "macro", "line": "x"},
                                          {"action": "idle", "camera": "macro", "line": "y"}]}
        R.furniture_poses(ep, log=lambda *a: None)
        self.assertEqual(ep["shots"][0]["camera"], "closeup")
        self.assertEqual(ep["shots"][1]["camera"], "macro")


if __name__ == "__main__":
    unittest.main()
