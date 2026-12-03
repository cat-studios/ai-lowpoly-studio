"""A hug between two characters (2026-12-03): the director picks who, Blender walks them over."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import animlib      # noqa: E402
import autodirect as AD   # noqa: E402


def shots_of(script, **kw):
    return AD.direct(script, "park", title="Hugs", topic=False, **kw)


class Hug(unittest.TestCase):
    def test_bracket_word(self):
        self.assertEqual(AD.parse_directions("[hug mom, happy] hi", ["front"])[0].get("action"), "hug")
        self.assertNotEqual(AD.parse_directions("[huge, wide] hi", ["front"])[0].get("action"), "hug")
        self.assertNotEqual(AD.parse_directions("[hug_self] hi", ["front"])[0].get("action"), "hug")

    def test_cast_person_gets_an_event(self):
        r = shots_of("[+mom enter] Mom: I'm home!\nI missed you so much, come here for a hug!\nMom: Aww.")
        hug = r["shots"][1]
        self.assertEqual((hug["action"], hug.get("hug"), hug["camera"]), ("hug", "mom", "medium"))
        self.assertIn({"who": "mom", "do": "hug"}, hug.get("events") or [])

    def test_co_star_is_the_speaker_nearby(self):
        r = shots_of("Twin: I'm back!\n[hug] I missed you!\nTwin: Me too.", speakers={"twin": "twin"})
        self.assertEqual(r["shots"][1].get("hug"), "twin")
        self.assertFalse(r["shots"][1].get("events"))

    def test_nobody_hugs_the_camera(self):
        r = shots_of("You look sad.\n[hug] A big hug for you!\nFeel better?")
        self.assertEqual(r["shots"][1]["action"], "hug")
        self.assertNotIn("hug", r["shots"][1])

    def test_whole_line(self):
        r = shots_of("Twin: Hi!\n[hug] I missed you so so much, my dear old friend!", speakers={"twin": "twin"},
                     beat_words=3)
        mine = [s for s in r["shots"] if not s.get("speaker")]
        self.assertGreater(len(mine), 1)
        self.assertTrue(all(s["action"] == "hug" for s in mine))

    def test_animations_valid(self):
        lib = animlib.library()
        for name in ("hug", "hug_you"):
            self.assertIn(name, lib)
            self.assertTrue(animlib.validate(lib[name]))


if __name__ == "__main__":
    unittest.main()
