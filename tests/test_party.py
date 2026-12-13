"""Party chaos (2026-12-12/13, from an eggnog Reel the user sent): everyone dances, chaos verbs, facts as big text."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import autodirect as A       # noqa: E402
import catalog               # noqa: E402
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
