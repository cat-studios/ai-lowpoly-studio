"""How it works always shows its thing (2027-01-01): 7 of 16 finished ones had nothing on screen, because their topics were login tokens,
immigration or a text editor. python -m unittest discover tests"""
import random
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "web"), str(ROOT / "pipeline")]
import autopick      # noqa: E402
import make_web      # noqa: E402
import propgen       # noqa: E402
import randomvid     # noqa: E402
import templates     # noqa: E402
import weekly        # noqa: E402

QUIET = lambda *a, **k: None       # noqa: E731
MINE = randomvid.KIND_TOPICS["how_it_works"]


class Topics(unittest.TestCase):
    def test_every_topic_has_its_model(self):
        for t in MINE:
            thing = propgen.thing_of(t)
            self.assertEqual(thing, re.match(r"how an? (.+) works$", t)[1].lower().replace(" ", "_"), t)
            self.assertFalse(propgen.ready_model(thing, log=QUIET).get("nothing"), t)
        self.assertEqual(len(set(MINE)), len(MINE))

    def test_an_idea_never_becomes_one_by_itself(self):
        idea = {"topic": "a toaster", "angle": "", "template": "how_it_works"}
        self.assertNotIn("how_it_works", autopick.fitting_kinds(idea))
        self.assertTrue(autopick.fitting_kinds(idea))
        self.assertIn("how_it_works", autopick.fitting_kinds({**idea, "topic": "How a toaster works", "starred": True}))     # you starred it
        self.assertNotIn("how_it_works", autopick.fitting_kinds({**idea, "topic": "How a login token works", "starred": True}))
        self.assertEqual(autopick.fitting_kinds({**idea, "source": "mine"}) if autopick.by_hand({**idea, "source": "mine"}) else ["how_it_works"], ["how_it_works"])

    def test_auto_make_takes_one_of_them(self):
        db = {"ideas": [{"id": "x", "topic": "Burp Suite for web security", "angle": "", "template": "how_it_works"}]}
        got = weekly.pick(db, 1, kinds=["how_it_works"], rng=random.Random(2))
        self.assertIn(got[0]["topic"], MINE)
        for seed in range(6):
            self.assertIn(randomvid.item(random.Random(seed), ["how_it_works"])["topic"], MINE)

    def test_a_new_one_from_the_ai_needs_a_model_too(self):
        new = [{"topic": "how a login token works"}, {"topic": "how an anchor works"}]
        with mock.patch("ideas.invent", return_value=new):
            self.assertEqual(randomvid.topic_for("how_it_works", MINE), "how an anchor works")


class ThingOf(unittest.TestCase):
    def test_what_a_title_is_about(self):
        for title, thing in (("How does a washing machine work?", "washing_machine"), ("How does a toaster know when to pop?", "toaster"),
                             ("What happens inside a volcano?", "volcano"), ("How do hot air balloons stay up?", "hot_air_balloons"),
                             ("How can a helicopter fly?", "helicopter"), ("How does a fridge keep food cold?", "refrigerator"), ("How does a PC work?", "computer"),
                             ("What happens inside your brain while you dream?", "brain")):
            self.assertEqual(propgen.thing_of(title), thing, title)

    def test_nothing_rather_than_a_wrong_one(self):
        for title in ("How do card readers work?", "How does web security work?", "How does a graphics card work?", "How does immigration work?",
                      "How do JWT tokens work?", "How does the internet work?", "How do banks make money?", "How does a token work?", "How does a bat see?", "How do cranes lift?", "How does a tuba work?", "How does a music box play?",
                      "How does a rainbow form?", "How does this machine cook so fast?",
                      "What happens inside a ship's barrels?", "", None):
            self.assertIsNone(propgen.thing_of(title), title)

    def test_the_writer_hears_its_exact_name(self):
        rules, _, _ = templates.for_writer("how_it_works", "How does a washing machine work?")
        self.assertIn("start with [show: washing_machine]", rules)
        self.assertEqual(templates.for_writer("how_it_works", "How does immigration work?")[0], templates.get("how_it_works")["script"])
        self.assertIn("[show: kettle]", templates.for_writer("how_it_works", "Why does it whistle?", "how a kettle works")[0])


class WithoutAModel(unittest.TestCase):
    def test_the_writers_empty_shows_go(self):
        self.assertEqual(propgen.only_ready_shows(["Hi!", "[show: glacier] Ice.", "[show: glacier inside, happy] Blue.", "[show: off] Bye."]),
                         ["Hi!", "Ice.", "[happy] Blue.", "Bye."])
        mixed = ["[show: toaster] Hot.", "[show: login_token] Hm.", "[show: toaster open] Wires.", "[show: off] Bye."]
        self.assertEqual(propgen.only_ready_shows(mixed), [mixed[0], "Hm.", *mixed[2:]])

    def test_what_the_director_understands_stays(self):
        good = ["[show: big toaster] Hot.", "[show: thing slot] In here.", "[show: it open] Wires.", "[show: toaster_inside] Coils."]
        self.assertEqual(propgen.only_ready_shows(good), good)
        self.assertEqual(propgen.only_ready_shows(["[show: washing machine open, happy] Round."]), ["[show: washing_machine open, happy] Round."])
        self.assertEqual(propgen.only_ready_shows(["[show: thing open] Hm."]), ["Hm."])

    def direct(self, script, title, found):
        with mock.patch.object(make_web.visuals, "topic_of", found):
            return make_web.direct_script({"script": script, "title": title, "template": "how_it_works", "set": "r_lab"}, "reuse", True)[0]

    def test_then_a_picture_of_the_titles_thing(self):
        got = self.direct("Okay, listen!\nA glacier is a river of ice.\nInside it is blue.\nIt moves.", "How do glaciers move?",
                          lambda *a: ("glacier", "a blue glacier"))
        self.assertEqual([s["visual"]["subject"] for s in got["shots"] if s.get("visual")], ["a blue glacier"])

    def test_what_you_typed_stays(self):
        def never(*a):
            raise AssertionError("asked for a picture")
        for thing in ("glacier", "toaster"):
            got = self.direct(f"Okay!\n[show: {thing}] It is a {thing}.", "How does it work?", never)
            self.assertTrue([s for s in got["shots"] if s.get("show")], thing)

    def test_no_ai_no_picture(self):
        def off(*a):
            raise OSError("no AI")
        for found in (off, lambda *a: None):
            self.assertFalse([s for s in self.direct("Okay!\nA glacier is ice.", "How do glaciers move?", found)["shots"] if s.get("visual")])


class SlipsOfTheFirstRealOne(unittest.TestCase):
    """The first script after the repair, about a hot air balloon (2027-01-01)."""
    def test_brackets_in_brackets(self):
        import llm_lines
        for line, want in (("[show: toaster [hold: bread] ] So all I needed was heat?", "[show: toaster, hold: bread] So all I needed was heat?"),
                           ("[happy [wave]] Hi there.", "[happy, wave] Hi there."), ("[+mom enter] [wide] Oh!", "[+mom enter, wide] Oh!")):
            got = llm_lines.tidy_writer_lines([line])[0][0]
            self.assertEqual(got.replace("] [", ", "), want)

    def test_a_hot_air_balloon_is_none_to_hold(self):
        import autodirect
        held = lambda line: [e for s in autodirect.direct(f"Okay.\n{line}", "park", title="t", simple=True)["shots"] for e in s.get("events") or []  # noqa: E731
                             if e["who"] == "balloons"]
        self.assertFalse(held("Hot air balloons float because of heat."))
        self.assertTrue(held("Look at all my balloons!"))


if __name__ == "__main__":
    unittest.main()
