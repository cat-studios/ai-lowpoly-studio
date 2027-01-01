"""More models of the handmade story videos (stock_story2.py): the plush shark's words, the pudding, every word and picture."""
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))

import imported  # noqa: E402
import propwords as PW  # noqa: E402
import stock_props as SP  # noqa: E402
import stock_story2 as ST  # noqa: E402


class SharkAndPudding(unittest.TestCase):
    def test_the_plush_shark_by_all_its_names(self):
        for name in ("shark plush", "a plush shark", "toy shark", "stuffed shark", "shark plushie", "shark plush toy", "shark soft toy",
                     "shark stuffed animal", "BLAHAJ", "Blåhaj", "blåhaj plush", "BLÅHAJ shark", "bl_haj", "giant blahaj"):
            self.assertEqual(SP.match(name), "shark_plush", name)

    def test_a_real_shark_is_no_toy(self):
        for name in ("shark", "sharks", "a great white shark", "shark fin", "shark mask", "robot shark", "shark plush backpack"):
            self.assertNotEqual(SP.match(name), "shark_plush", name)
        for name, sid in (("teddy bear", "teddy_bear"), ("plush toy", "teddy_bear"), ("plushies", "plush_pile"), ("plush cat", "plush_cat")):
            self.assertEqual(SP.match(name), sid, name)

    def test_it_is_as_big_as_asked(self):                    # "toy" is its name, not a size
        for name in ("shark plush", "toy shark", "blahaj"):
            self.assertAlmostEqual(SP.find(name)["height"], .42, 2, name)
        self.assertLess(SP.find("toy knight")["height"], .5)                       # a peg person is as tall as a child, a toy one is a toy

    def test_your_imported_shark_is_only_the_real_one(self):
        m = {"id": "s", "name": "Shark", "file": "s.obj", "format": "obj", "tags": ["shark"], "status": "ok", "height": 1, "width": 3,
             "depth": 1, "category": "Animals"}
        with mock.patch.object(imported, "packs", lambda: [{"id": "p", "name": "p", "models": [m]}]), \
                mock.patch.object(imported, "category_map", lambda: {"s": "Animals"}):
            self.assertEqual(imported.match("shark")["name"], "Shark")
            for name in ("toy shark", "plush shark", "blahaj shark"):
                self.assertIsNone(imported.match(name), name)

    def test_accents(self):
        self.assertEqual(PW.words("Blåhaj_crème"), ["blahaj", "creme"])

    def test_pudding(self):
        for name in ("pudding", "flan", "custard", "jelly", "jello", "creme caramel", "crème caramel"):
            self.assertEqual(SP.match(name), "pudding", name)
        self.assertEqual(SP.find("pudding")["variant"], "caramel")
        self.assertEqual(SP.find("chocolate_pudding")["variant"], "chocolate")
        d = SP.find("pudding")
        self.assertAlmostEqual(d["height"], .1, 2)
        self.assertGreater(d["width"], d["height"])
        self.assertFalse([p for p in d["parts"] if p["shape"] in ("cone", "pyramid")])      # no bell


class Words(unittest.TestCase):
    def test_every_word_finds_its_own_prop(self):
        for sid, e in ST.MORE.items():
            self.assertIn(sid, SP.STOCK)
            for w in e["words"]:
                self.assertEqual(SP.match(" ".join(w)), sid, w)

    def test_no_word_is_taken_from_another_prop(self):
        old = {tuple(sorted(w)): sid for sid, e in SP.STOCK.items() if sid not in ST.MORE for w in e["words"]}
        for sid, e in ST.MORE.items():
            for w in e["words"]:
                self.assertNotIn(tuple(sorted(w)), old, sid)

    def test_parts_and_pictures(self):
        for sid, e in ST.MORE.items():
            for i, v in enumerate(e["variants"] or [None]):
                self.assertLessEqual(len(e["build"](v)), 90, sid)
                name = f"{sid}__{v}" if i else sid
                self.assertTrue((ROOT / "assets" / "stock" / "previews" / f"{name}.png").is_file(), name)


if __name__ == "__main__":
    unittest.main()
