"""Focus + hook + silly (2026-12-10): two on-screen extras a kind of video (templates.EXTRAS), the cold open
(direct_story.teaser), the deadpan beat, her running bits.  python -m unittest discover tests"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import autodirect  # noqa: E402
import direct_story  # noqa: E402
import llm_writer  # noqa: E402
import templates  # noqa: E402

SCRIPT = ("Your cat is plotting something.\n"
          "[meter: chaos 90] It knocks a cup off the table.\n"
          "[header: Step 1 / the cup] Then it stares at you.\n"
          "[cutaway: a giant cardboard box] It moves into a giant cardboard box!\n"
          "[surprised] And now it owns the whole house!\n"
          "It even pays the rent.\n"
          "So be nice to your cat, nya.")


def run(kind):
    return autodirect.direct(SCRIPT, "park", title="What if your cat ran the house?", **templates.pacing(kind))


class Extras(unittest.TestCase):
    def test_every_kind_has_two_at_most(self):
        for k in templates.TEMPLATES:
            self.assertLessEqual(len(templates.extras(k)), 2, k)

    def test_other_hud_kinds_stay_out(self):
        huds = lambda r: {h["kind"] for s in r["shots"] for h in s.get("hud") or []}   # noqa: E731
        self.assertEqual(huds(run("what_if")), set())
        self.assertEqual(huds(run("talk_to_you")), {"meter"})
        self.assertIn("header", huds(run("top_five")))

    def test_no_kind_keeps_everything(self):
        r = autodirect.direct(SCRIPT, "park", title="x")
        self.assertTrue(any(s.get("hud") for s in r["shots"]))
        self.assertFalse(r["shots"][0].get("teaser"))


class ColdOpen(unittest.TestCase):
    def test_absurd_moment_first_then_the_aside(self):
        s = run("what_if")["shots"]
        self.assertTrue(s[0]["teaser"])
        self.assertTrue(s[0]["cutaway"])                        # a cutaway beats a plain reaction
        self.assertEqual((s[0]["line"], s[0]["duration"]), ("", direct_story.TEASER_S))
        self.assertIn(s[0]["cutaway"].split()[-1], s[0]["teaser_of"])   # the render checks the cutaway against this
        self.assertTrue(s[1]["aside"])
        self.assertIn(s[1]["line"], direct_story.ASIDES)

    def test_desktop_and_calm_kinds_have_none(self):
        self.assertFalse(run("desktop")["shots"][0].get("teaser"))
        self.assertFalse(run("deep_theory")["shots"][0].get("teaser"))

    def test_a_shrug_is_no_cold_open(self):
        shots = [{"line": f"line {i}", "action": "shrug" if i == 4 else "idle", "beat_group": i} for i in range(8)]
        self.assertFalse(direct_story.teaser(shots, "t"))

    def test_a_reaction_alone_is_no_cold_open(self):
        shots = [{"line": f"line {i}", "action": "celebrate" if i == 4 else "idle", "beat_group": i} for i in range(8)]
        self.assertFalse(direct_story.teaser(shots, "t"))

    def test_keeps_the_opening_light(self):
        shots = [{"line": f"line {i}", "beat_group": i, "light": "stage" if i == 0 else None,
                  "cutaway": "a dragon" if i == 4 else None} for i in range(8)]
        self.assertTrue(direct_story.teaser(shots, "t"))
        self.assertEqual((shots[0]["light"], shots[1]["light"]), ("stage", "stage"))


class Deadpan(unittest.TestCase):
    def test_after_a_loud_line_only(self):
        s = run("what_if")["shots"]
        k = next(i for i, x in enumerate(s) if x.get("deadpan"))
        self.assertIn("!", s[k - 1]["line"])
        self.assertEqual((s[k]["line"], s[k]["camera"]), ("", "closeup"))
        quiet = [{"line": f"line {i}.", "beat_group": i} for i in range(8)]
        self.assertFalse(direct_story.deadpan(quiet))


class Bits(unittest.TestCase):
    def test_cat_gets_her_bits_others_none(self):
        self.assertIn("Mondays", llm_writer.bits_note({"id": "catgirl", "name": "Lavender"}))
        self.assertEqual(llm_writer.bits_note({"id": "puppygirl", "name": "Rosie"}), "")
        self.assertIn("sneezes", llm_writer.bits_note({"name": "Rosie", "bits": ["sneezes at bad news"]}))


if __name__ == "__main__":
    unittest.main()
