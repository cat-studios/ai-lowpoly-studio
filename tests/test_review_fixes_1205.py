"""Fixes after the production feature-test renders (2026-12-05): hearts from "the heart of a volcano", the horse that
never came, the animals never shown in the Top 3 (a "lays egg" pebble instead), the header left on over the closing
question, a cloud model measured 2 cm tall.
python -m unittest discover tests"""
import sys
import unittest
from unittest import mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import autodirect as AD  # noqa: E402
import direct_story  # noqa: E402
import feature_tests  # noqa: E402
import imported  # noqa: E402


def directed(name):
    t = feature_tests.TESTS[name]
    with mock.patch.object(direct_story, "_imported_words", return_value=set()):
        return AD.direct(t["script"], "park", beat_words=4, title=t["title"])


def appeared(r):
    return [e["who"] for s in r["shots"] for e in s.get("events") or [] if e["do"] == "appear"]


class Hearts(unittest.TestCase):
    def test_heart_of_a_volcano_is_no_love(self):
        self.assertNotIn("hearts", AD.particles_for("A volcano is a mountain with a hot heart of melted rock."))
        self.assertIn("hearts", AD.particles_for("I think I'm in love"))
        r = directed("show_it")
        self.assertFalse([s for s in r["shots"] if "hearts" in (s.get("particles") or [])])


class Animals(unittest.TestCase):
    def test_topic_thing(self):
        with mock.patch.object(direct_story, "_imported_words", return_value=set()):
            tt = direct_story.topic_thing
            self.assertEqual(tt("Number 3: the axolotl, a salamander that never grows up.")[2], "axolotl")
            self.assertEqual(tt("Number 2: the platypus, a mammal that lays eggs.")[2], "platypus")
            self.assertIn("shrimp", tt("Number 1: the mantis shrimp, it punches like a bullet.")[0])
            self.assertEqual(tt("So I bowed to a horse. It bowed back.")[2], "horse")

    def test_top_three_shows_the_animals(self):
        r = directed("headers")
        shown = " ".join(appeared(r) + [s["cutaway"] for s in r["shots"] if s.get("cutaway")])
        for a in ("axolotl", "platypus", "shrimp"):
            self.assertIn(a, shown)
        self.assertNotIn("lays", shown)

    def test_horse_after_the_scripts_own_things(self):
        r = directed("signs")
        shown = appeared(r) + [s["cutaway"] for s in r["shots"] if s.get("cutaway")]
        self.assertTrue(any("horse" in w for w in shown), shown)


class Headers(unittest.TestCase):
    def test_off_for_the_closing_question(self):
        lines = ["Hook.", "[header: Number 1 / the axolotl] It is pink.", "Which one would you keep as a pet?"]
        out = direct_story.end_headers(lines)
        self.assertTrue(out[2].startswith("[header: off]"))
        lines2 = ["Hook.", "[header: A / b] x.", "[happy] Which one?"]
        self.assertTrue(direct_story.end_headers(lines2)[2].startswith("[header: off, happy]"))
        self.assertEqual(direct_story.end_headers(["No headers?", "None."]), ["No headers?", "None."])

    def test_top_three_last_line(self):
        r = directed("headers")
        first_of_last = next(s for s in r["shots"] if s["line"].startswith("Which"))
        self.assertIn({"kind": "header", "text": "off", "sub": ""}, first_of_last.get("hud") or [])


class TinyHeights(unittest.TestCase):
    def test_two_cm_cloud_ignored(self):
        self.assertEqual(imported.real_height({"name": "Cloud5", "real_height": 0.02}), 2.5)
        self.assertIsNone(imported.real_height({"name": "Blob", "real_height": 0.02}))
        self.assertEqual(imported.real_height({"name": "Coin", "real_height": 0.06}), 0.06)


if __name__ == "__main__":
    unittest.main()
