"""Couch date (2026-12-04, from a cosy duo Reel): two on a sofa, touches, a kiss from several angles, a tag scene;
the cartoon smoke puff; the Dreamy Pink look."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
import autodirect      # noqa: E402
import blender_puff    # noqa: E402
import catalog         # noqa: E402
import direct_story    # noqa: E402
import ideas           # noqa: E402
import randomvid       # noqa: E402
import run_episode     # noqa: E402
import settings        # noqa: E402
import templates       # noqa: E402

SCRIPT = """You know, humans love a thing called sleepy math.
Twin: Boop! Your turn.
Good girl, nap champion.
Twin: Come here, you're so warm.
[kiss] There's a ghost in the fridge, and he hates romance.
Twin: Wow. My brain is soup now.
[@ cafe] I want tea. And a cigarette.
I'll get the ghost a cup too."""


def direct(script=SCRIPT, speakers=None):
    return autodirect.direct(script, "park", speakers={"twin": "twin"} if speakers is None else speakers,
                             **templates.pacing("couch_date"))["shots"]


class Template(unittest.TestCase):
    def test_wired_in(self):
        t = templates.get("couch_date")
        self.assertEqual(t["name"], "Couch date")
        self.assertTrue(templates.pacing("couch_date")["couch"])
        self.assertTrue(templates.pacing("couch_date", beats_on=False)["couch"])     # a mood key: kept
        self.assertFalse(templates.wants_facts("couch_date"))
        self.assertIn("couch_date", ideas.TEMPLATE_IDS)
        self.assertIn("couch_date", randomvid.NEEDS_CO_STAR)
        self.assertIn("[kiss]", t["script"])
        for a in ("kiss", "poke", "cuddle", "arm_around", "lap_sit"):
            self.assertIn(a, catalog.ANIMS)
            self.assertNotIn(a, catalog.MOVE_ANIMS)


class Director(unittest.TestCase):
    def setUp(self):
        self.shots = direct()
        self.tag = [s for s in self.shots if s.get("set") == "cafe"]
        self.couch = [s for s in self.shots if s.get("set") != "cafe"]

    def test_everyone_sits_until_the_tag_scene(self):
        self.assertTrue(self.couch and all(s.get("seat") for s in self.couch))
        self.assertTrue(self.tag and not any(s.get("seat") for s in self.tag))
        self.assertFalse(any(s.get("action") in catalog.MOVE_ANIMS for s in self.couch))

    def test_touch_words(self):
        by_line = {}
        for s in self.couch:
            if s.get("touch"):
                by_line.setdefault(s["touch"]["do"], s["touch"])
        self.assertEqual(by_line["poke"], {"do": "poke", "by": "twin", "to": "main"})      # "Boop!"
        self.assertEqual(by_line["pat"], {"do": "pat", "by": "main", "to": "twin"})        # "Good girl"
        self.assertEqual(by_line["cuddle"]["by"], "twin")                                  # "Come here"
        poked = next(s for s in self.couch if (s.get("touch") or {}).get("do") == "poke")
        self.assertEqual(poked.get("emote"), "heart")                                      # she's the one poked
        self.assertTrue(all(s.get("both") for s in self.couch if s.get("touch") and s["camera"] == "medium"))

    def test_kiss_montage(self):
        kisses = [s for s in self.shots if s.get("kiss")]
        self.assertEqual(len(kisses), len(direct_story.KISS_CAMS))
        self.assertTrue(all(s["kiss"] == "twin" and not s["line"] and s["sfx"] == "" for s in kisses))
        self.assertEqual([s["camera"] for s in kisses], [c for c, _ in direct_story.KISS_CAMS])
        first = self.shots.index(kisses[0])
        before = self.shots[first - 1]
        self.assertIn("romance", before["line"])                 # the [kiss] line is said first, to her
        self.assertEqual(before.get("talk_to"), "twin")
        self.assertNotEqual(before.get("action"), "kiss")

    def test_tag_scene_smoke_puff(self):
        smoking = [s for s in self.tag if "smoke" in (s.get("particles") or [])]
        self.assertTrue(smoking)
        self.assertTrue(smoking[-1].get("puff"))

    def test_alone_she_blows_a_kiss(self):
        sh = direct("Hi.\n[kiss] Mwah, for you.\nBye.", speakers={})
        self.assertFalse(any(s.get("kiss") or s.get("touch") for s in sh))
        self.assertIn("blow_kiss", [s.get("action") for s in sh])
        self.assertTrue(all(s.get("seat") for s in sh))

    def test_hug_becomes_a_cuddle(self):
        sh = direct("Hi there.\nTwin: [hug] I missed you.", speakers={"twin": "twin"})
        t = [s["touch"] for s in sh if s.get("touch")]
        self.assertTrue(t and t[0]["do"] == "cuddle")
        self.assertFalse(any(s.get("hug") or s.get("action") == "hug" for s in sh))


class Puff(unittest.TestCase):
    def test_frames(self):
        shots = [{"line": "a"}, {"line": "b", "puff": True}, {"line": "c", "puff": True, "cutaway": "x"}]
        info = [{"f0": 1, "n": 24}, {"f0": 25, "n": 48}, {"f0": 73, "n": 24}]
        (si, f0, f1), = blender_puff.puff_frames(shots, info, 24)
        self.assertEqual(si, 1)
        self.assertEqual(f0, 25 + int(48 * blender_puff.PUFF_AT))
        self.assertEqual(f1 - f0, round(blender_puff.PUFF_SECONDS * 24))


class Look(unittest.TestCase):
    def test_dreamy_pink(self):
        p = settings.LOOK_PRESETS["Dreamy Pink"]
        self.assertEqual(p["tint"], "pink")
        self.assertIn("pink", settings.TINTS)
        self.assertIn("pink", run_episode.TINT_FILTERS)
        self.assertEqual(p["hd_res"], [540, 960])


if __name__ == "__main__":
    unittest.main()
