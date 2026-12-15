"""Fixes from the review of 20 auto-made production videos (2026-12-08).
python -m unittest discover tests"""
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
import factcheck  # noqa: E402
import imported  # noqa: E402
import llm  # noqa: E402
import review  # noqa: E402
import stock_props  # noqa: E402

_src = (ROOT / "pipeline" / "blender_build.py").read_text(encoding="utf-8")
_ns = {}
exec(re.search(r"def seat_top.*?return max\(tops\) \* scale if tops else None\n", _src, re.S).group(0), _ns)
seat_top = _ns["seat_top"]


class Fixes(unittest.TestCase):
    def test_repeated_cutaway_kept_twice(self):
        out = llm.limit_cutaways(["[cutaway: tiny rubber duck] a", "[do:tilts] [cutaway: tiny rubber duck] b",
                                  "[nod, cutaway: Tiny rubber duck] c", "[cutaway: tiny rubber duck] d", "e"])
        self.assertEqual(out, ["[cutaway: tiny rubber duck] a", "[do:tilts] [cutaway: tiny rubber duck] b",
                               "[nod] c", "d", "e"])

    def test_bed_height_from_its_parts(self):
        bed = stock_props.stock_def("hospital_bed", "hospital bed", "")
        self.assertAlmostEqual(seat_top(bed), 0.77, places=2)       # the mattress, not the usual 0.6 m
        self.assertAlmostEqual(seat_top(bed, 2.0), 1.54, places=2)
        self.assertIsNone(seat_top({"parts": []}))

    def test_tv_pages_are_no_source(self):
        R = factcheck.NOT_A_SUBJECT_PAGE
        self.assertTrue(R.search("The Big Bang Theory is an American television sitcom created by"))
        self.assertFalse(R.search("The Big Bang is a physical theory that describes"))
        self.assertFalse(R.search("A Fibonacci sequence is a series of numbers"))

    def test_pace_aims_follow_settings(self):
        first, gap = review.aims({"audio": {"intro": 0.7, "lead": 0.15, "tail_pad": 0.25}})
        self.assertGreater(first, 0.85)
        self.assertGreater(gap, 0.4)
        self.assertEqual(review.aims({}), (review.FIRST_WORD, review.LINE_GAP))

    def test_chicken_coop_is_not_a_chicken(self):
        def model(mid, name):
            return {"id": mid, "name": name, "status": "ok", "tags": imported.words(re.sub(r"([a-z])([A-Z])", r"\1 \2", name)),
                    "file": f"x/{name}.obj", "format": "obj", "height": 1.0, "width": 1.0}
        pack = {"id": "p", "name": "p", "models": [model("coop", "ChickenCoop")]}
        with mock.patch.object(imported, "packs", return_value=[pack]), \
                mock.patch.object(imported, "category_map", return_value={}):
            self.assertIsNone(imported.match("chicken", "golden, roasted"))
            pack["models"].append(model("leg", "ChickenLeg"))
            got = imported.match("chicken", "golden, roasted")
            self.assertEqual((got or {}).get("name"), "ChickenLeg")
            # 2026-12-15: a sorted drumstick only where it's eaten; elsewhere the bird
            with mock.patch.object(imported, "category_map", return_value={"leg": "Food", "hen": "Animals"}):
                name = lambda *a: (imported.match(*a) or {}).get("name")            # noqa: E731
                for ask in (("chicken",), ("chicken", "white feathers", "farm"), ("chickens",)):
                    self.assertIsNone(name(*ask), ask)
                for ask in (("chicken", "", "a kitchen"), ("chicken leg",), ("chicken", "roasted")):
                    self.assertEqual(name(*ask), "ChickenLeg", ask)
                self.assertIsNone(imported.crowd_def("flock of chickens", "", "a kitchen"))
                pack["models"].append(model("hen", "Chicken"))
                self.assertEqual(name("chicken", "", "farm"), "Chicken")
                self.assertEqual(imported.crowd_def("flock of chickens")["crowd"][0]["name"], "Chicken")


if __name__ == "__main__":
    unittest.main()
