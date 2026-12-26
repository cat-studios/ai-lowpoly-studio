"""Props she holds (autodirect.held_things).  python -m unittest discover tests"""
import ast
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
import autodirect as A  # noqa: E402


def direct(script):
    return A.direct(script, "cafe", beat_words=0)


class Holding(unittest.TestCase):
    def test_she_holds_it_for_the_line_and_puts_it_away(self):
        r = direct("Look at this cup I found!\nIt is so shiny.\nThis is my lucky coin!")
        s = r["shots"]
        self.assertIn({"who": "cup", "do": "hold"}, s[0]["events"])
        self.assertIn({"who": "cup", "do": "vanish"}, s[1]["events"])
        self.assertEqual(s[0]["action"], "idle")              # "look at" was a point with the cup hand
        self.assertIn({"who": "coin", "do": "hold"}, s[2]["events"])
        self.assertTrue(r["cast"]["cup"]["held"])

    def test_not_without_a_cue_or_on_someone_elses_line(self):
        self.assertFalse(direct("I like to read a book.")["cast"])
        r = direct("[+mom enter] Mom: Look at my cup!")
        self.assertNotIn("cup", r["cast"])

    def test_a_big_box_sits_lower_in_her_hand(self):
        tree, ns = ast.parse((ROOT / "pipeline" / "blender_cast.py").read_text(encoding="utf-8")), {}
        body = [n for n in tree.body if getattr(n, "name", "") == "hold_sink" or isinstance(n, ast.Assign) and ast.unparse(n.targets[0]).strip("(").startswith("HOLD_")]
        exec(compile(ast.Module(body, []), "blender_cast", "exec"), ns)
        for tall, half in ((0.11, 0.06), (0.15, 0.04), (0.3, 0.05), (0.05, 0.15)):          # a cup, a phone, a bottle, a pizza box
            self.assertEqual(ns["hold_sink"](tall, half), 0.0)
        self.assertAlmostEqual(0.28 - ns["hold_sink"](0.28, 0.1), 0.15)                     # what's left above her palm
        self.assertAlmostEqual(0.3 - ns["hold_sink"](0.3, 0.21), 0.07)                      # a wide card reaches under her chin


if __name__ == "__main__":
    unittest.main()
