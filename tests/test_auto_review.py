"""Fixes from the review of ~160 auto-made videos (2026-12-03): guests, kinds, sets, labels that became cast, "nya" on
every line, titles with brands / about herself, wrong facts, shapeless cutaways. python -m unittest discover tests"""
import random
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import autodirect as AD  # noqa: E402
import autopick  # noqa: E402
import factcheck as FC  # noqa: E402
import ideas as IDB  # noqa: E402
import llm  # noqa: E402

REGULARS = [{"id": "business_man", "name": "Business Man", "role": "business, man, suit"},
            {"id": "beach_dude", "name": "Beach Dude", "role": "beach, surfer"},
            {"id": "construction_worker", "name": "Construction Worker", "role": "Construction Worker"},
            {"id": "silly_dragon", "name": "Silly Dragon", "role": "dragon, creature, monster"},
            {"id": "adventure_man", "name": "Adventure Man", "role": "adventure"},
            {"id": "mom", "name": "lavender catgirl's mom", "role": "Mom"}]


class Guests(unittest.TestCase):
    def test_the_regular_who_fits(self):
        fit = lambda t: (autopick.guest_fit(t, REGULARS) or {}).get("id")  # noqa: E731
        self.assertEqual(fit("Why does one investor's stock choice outlast the market?"), "business_man")
        self.assertEqual(fit("How deep is the deepest ocean trench?"), "beach_dude")
        self.assertEqual(fit("How tall were the pyramids originally?"), "construction_worker")
        self.assertEqual(fit("What if a dragon guarded your fridge?"), "silly_dragon")
        self.assertEqual(fit("What lies at the bottom of the deepest cave?"), "adventure_man")
        self.assertIsNone(fit("What lies under the surface of the Moon?"))      # only clearly related topics (2026-12-14)
        self.assertIsNone(fit("What if cats ran the post office?"))
        self.assertEqual(fit("What if a cat hosted the whole Christmas dinner?"), "mom")
        self.assertIsNone(fit("Why do we yawn?"))

    def test_chance(self):
        self.assertIsNone(autopick.pick_guest("stock market", REGULARS, 0))
        self.assertEqual(autopick.pick_guest("stock market", REGULARS, 100)["id"], "business_man")
        self.assertIsNone(autopick.pick_guest("yawning", REGULARS, 100, random.Random(2)))   # no fit: nobody (2026-12-14)
        self.assertIsNone(autopick.pick_guest("stock market", [], 100))

    def test_items(self):
        items = [{"topic": "the stock market"}, {"topic": "x", "random": {"scene": "a tropical beach", "guest": "a cow"}}]
        autopick.plan_items(items, REGULARS, 100, 0)
        self.assertEqual(items[0]["regulars"], ["business_man"])
        self.assertEqual(items[1]["regulars"], ["beach_dude"])
        self.assertTrue(items[1]["random"]["guest"].startswith("nobody"))     # not a second, random guest too
        self.assertFalse(items[0]["new_set"])


class Kinds(unittest.TestCase):
    def test_least_used_first(self):
        recent = ["what_if", "what_if", "quick_facts", "what_if", "mini_story"]
        order = autopick.kind_order(["what_if", "quick_facts", "mini_story", "top_five"], recent)
        self.assertEqual(order[0], "top_five")                   # never used lately
        self.assertEqual(order[-1], "what_if")
        self.assertNotEqual(autopick.next_kind(["what_if", "top_five", "guess_what"], recent * 3), "what_if")


class Sets(unittest.TestCase):
    SETS = {"cozy_cafe_12": {"name": "Cozy Cafe", "description": "a warm cafe with tables"},
            "beach_7": {"name": "Sunny Beach", "description": "sand and sea"}}

    def test_loose_reuses_a_partial_fit(self):
        self.assertTrue(AD.match_set("a cafe on a pirate ship deck with cannons", self.SETS, "reuse").startswith("new:"))
        self.assertEqual(AD.match_set("a cafe on a pirate ship deck with cannons", self.SETS, "loose"), "cozy_cafe_12")

    def test_camera_words_are_no_place(self):
        self.assertEqual(AD.match_set("cutaway at sunset", {}, "new"), "new:at sunset")


class Labels(unittest.TestCase):
    MAIN = {"lavender", "catgirl"}

    def fix(self, line):
        return llm.fix_label(line, self.MAIN)

    def test_list_and_sequence_labels_are_said(self):
        self.assertEqual(self.fix("[+speed_round enter] Speed round: slow"), "Speed round: slow")
        self.assertEqual(self.fix("[+first enter] First: I built it."), "First, I built it.")
        self.assertEqual(self.fix("So: that's it."), "So, that's it.")
        self.assertEqual(self.fix("Then she notices: the cat is gone."), "the cat is gone.")

    def test_name_and_verb(self):
        self.assertEqual(self.fix("[+lavender_shrugs enter] Lavender shrugs: so what?"), "so what?")
        self.assertEqual(self.fix("Manager says: closed."), "Manager: closed.")
        self.assertEqual(self.fix("The answer is: 42."), "42.")

    def test_cutaway_label(self):
        self.assertEqual(self.fix("[+cutaway enter] Cutaway: the Step Pyramid of Djoser, six tiers."),
                         "[cutaway: the Step Pyramid of Djoser] the Step Pyramid of Djoser, six tiers.")

    def test_real_people_untouched(self):
        for l in ("Business Man: I run the kitchen.", "Mom: Dinner!", "Number 5: big ones", "[+mom enter] Mom: hi"):
            self.assertEqual(self.fix(l), l)

    def test_director_brings_nobody_in(self):
        shots = AD.direct("[+speed_round enter] Speed round: slow\n[+first enter] First: I built it\nThen chaos: boom",
                          "cafe")["shots"]
        self.assertFalse([e for s in shots for e in s.get("events") or []])


class Nya(unittest.TestCase):
    def test_two_at_most(self):
        lines = ["Why, nya?", "[cutaway: nose] Dry nose, nya!", "Nya, everyone stays in!", "Mom: Paper, nya.",
                 "So that's why, nya!"]
        out = llm.limit_nya(lines)
        self.assertEqual(sum(l.lower().count("nya") for l in out), 2)
        self.assertEqual(out[0], "Why, nya?")
        self.assertEqual(out[1], "[cutaway: nose] Dry nose!")
        self.assertEqual(out[2], "Everyone stays in!")
        self.assertEqual(out[3], "Mom: Paper.")
        self.assertEqual(out[-1], "So that's why, nya!")
        self.assertEqual(llm.limit_nya(["a nya", "b"]), ["a nya", "b"])

    def test_narration_mid_line(self):
        out, _ = llm.tidy_writer_lines(["And Bunbun says, 'You're the best.' Lavender turns red, tears in her eyes."],
                                       {"name": "Lavender"})
        self.assertEqual(out, ["And Bunbun says, 'You're the best.'"])


class Titles(unittest.TestCase):
    def test_problems(self):
        bad = ["What if every 76ers player left the building?",
               "What would happen if Fate/Apocrypha swapped every character's gender?",
               "Why would Lithuania date a catgirl?", "What if the Boeing 787 forgets where it's going?"]
        for t in bad:
            self.assertTrue(IDB.name_problem(t), t)
        # pop culture is a fine topic, and Title Case words from the post are no names (2026-12-11)
        for t, trend in [("What if you lived in Minecraft for a year?", ""), ("Why do anime eyes look so big?", ""),
                         ("The Best Doctor", "The Best Doctor Ever"), ("Green Flash", "Green Flash At Sunset"),
                         ("Japan in WWI", "Japan In WWI")]:
            self.assertEqual(IDB.name_problem(t, trend), "", t)
        self.assertTrue(IDB.blocked({"text": "Denver Body Dump"}))
        good = ["What if a catgirl's tail could talk?"]           # (about herself: still skipped)
        self.assertTrue(IDB.name_problem(good[0]))
        for t in ["What if a Kuiper Belt visitor wrecked into Uranus?", "What if a storm came back every 405,000 years?",
                  "Which is deeper, the Mariana Trench or Mount Everest?", "What if your 25th birthday was a lie?",
                  "Why does flu travel faster in winter?"]:
            self.assertEqual(IDB.name_problem(t, "Uranus's rings"), "", t)

    def test_same_sides(self):
        self.assertTrue(IDB.same_sides("Which is better, a magnet or a magnet?"))
        self.assertFalse(IDB.same_sides("A time machine or a phone?"))
        self.assertFalse(IDB.same_sides("Nightmare vs. lucid dream: who wins?"))


class Facts(unittest.TestCase):
    def test_wrong_line_rewritten(self):
        script = "Why do singers wear mics, nya?\n[closeup] Bell's first mic held a drop of acid!\nSo sing loud!"
        res = {"claims": [{"verdict": "contradicted", "line": "Bell's first mic held a drop of acid!",
                           "claim": "Bell's mic held acid", "note": "it used mercury"}]}
        with mock.patch.object(FC.llm, "chat_json", lambda *a, **k: {"line": "Bell's early mic used a cup of water!"}):
            out, n = FC.fix_lines(script, res, {"url": "x"}, "m", log=lambda *a: None)
        self.assertEqual(n, 1)
        self.assertEqual(out.split("\n")[1], "[closeup] Bell's early mic used a cup of water!")

    def test_cant_fix_left_out(self):
        script = "Hook line!\nThe moon is cheese.\nBye!"
        res = {"claims": [{"verdict": "contradicted", "line": "The moon is cheese.", "claim": "moon is cheese",
                           "note": "rock"}]}
        with mock.patch.object(FC.llm, "chat_json", lambda *a, **k: {"line": ""}):
            out, n = FC.fix_lines(script, res, {"url": "x"}, "m", log=lambda *a: None)
        self.assertEqual(out, "Hook line!\nBye!")


class Cutaways(unittest.TestCase):
    def test_abstract(self):
        for t in (["cold", "air"], ["sunlight"], ["immune", "system"], ["words"], ["ai", "answer"]):
            self.assertTrue(AD.is_abstract(t), t)
        for t in (["nose"], ["virus", "particles"], ["time", "machine"], ["a", "cold", "drink"], ["pyramid"]):
            self.assertFalse(AD.is_abstract(t), t)

    def test_show_skips_shapeless(self):
        res = AD.direct("[show: words] First I read your words.\n[show: toilet] This is a toilet.", "cafe")
        self.assertNotIn("words", res.get("cast") or {})
        self.assertIn("toilet", res.get("cast") or {})


if __name__ == "__main__":
    unittest.main()
