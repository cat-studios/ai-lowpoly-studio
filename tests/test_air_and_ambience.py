"""Guests walk in air places, and every place's ambience has a sound (code check 2026-12-17, findings 13 and 15).
python -m unittest discover tests"""
import ast
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
import ready_sets  # noqa: E402
import run_episode as R  # noqa: E402
import set_bases  # noqa: E402
import sfx  # noqa: E402


class AirPlaces(unittest.TestCase):
    def test_no_function_is_overwritten_by_a_number(self):
        """`_speed` was: the first guest to walk in the air stopped the render ('float' object is not callable)."""
        tree = ast.parse((ROOT / "pipeline" / "blender_build.py").read_text(encoding="utf-8"))
        defs, names = {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}, set()
        todo = list(tree.body)
        while todo:
            n = todo.pop()
            if isinstance(n, (ast.FunctionDef, ast.ClassDef, ast.Lambda, ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)):
                continue
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Store):
                names.add(n.id)
            todo += ast.iter_child_nodes(n)
        self.assertEqual(defs & names, set())


class Ambience(unittest.TestCase):
    def test_every_place_has_a_sound_that_exists(self):
        loops = {k for k, v in sfx.SLOTS.items() if v[1] == "ambience"} | {"", "auto", None}
        places = {p.name: json.loads(p.read_text(encoding="utf-8-sig")) for p in (ROOT / "assets" / "ready_sets").glob("*.json")}
        places.update({f"code {k}": v for k, v in ready_sets.PLACES.items()})
        places.update({f"base {k}": v for k, v in set_bases.BASES.items()})
        self.assertGreater(len(places), 200)
        bad = {k: v["ambience"] for k, v in places.items() if isinstance(v, dict) and v.get("ambience") not in loops}
        self.assertEqual(bad, {})
        self.assertLessEqual(set(sfx.THEME_AMBIENCE.values()) | set(sfx.OLD_AMBIENCE.values()), loops)

    def test_your_own_copy_with_the_old_name_is_heard_too(self):
        ep = {"set": "x", "set_recipe": {"ambience": "amb_jazz_clink"}}
        with mock.patch.object(sfx, "path_for", lambda s: Path("x") if s in sfx.SLOTS else None):
            self.assertEqual(R.ambience_slot(ep, {}), "amb_room")
        with mock.patch.object(sfx, "path_for", lambda s: Path("x")):          # a sound of your own by that name wins
            self.assertEqual(R.ambience_slot(ep, {}), "amb_jazz_clink")


if __name__ == "__main__":
    unittest.main()
