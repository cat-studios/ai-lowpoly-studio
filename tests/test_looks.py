"""Look presets (2026-12-11): Classic = the old flat light, example pictures for every look, a random look from the
ones ticked in Settings.  python -m unittest discover tests"""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
sys.path.insert(0, str(ROOT / "web"))
import look_previews  # noqa: E402
import server  # noqa: E402
import settings as S  # noqa: E402


class Presets(unittest.TestCase):
    def test_classic_is_the_flat_light_and_the_rest_turn_it_back_on(self):
        self.assertFalse(S.LOOK_PRESETS["Classic"]["soft_light"])
        self.assertTrue(all(p["soft_light"] for k, p in S.LOOK_PRESETS.items() if k != "Classic"))

    def test_every_look_has_its_picture(self):
        for name in S.LOOK_PRESETS:
            self.assertTrue((ROOT / "web" / "looks" / f"{look_previews.slug(name)}.jpg").exists(), name)


class RandomLook(unittest.TestCase):
    def first_render(self, ep, pool):
        cfg = S.deep_merge(S.DEFAULTS, {"looks_random": pool})
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "e.json"
            p.write_text(json.dumps(ep), encoding="utf-8")
            with mock.patch.object(S, "load_settings", return_value=cfg):
                server.remember_look(p)
            return json.loads(p.read_text(encoding="utf-8"))

    def test_picks_one_of_the_ticked_looks(self):
        ep = self.first_render({"shots": []}, ["VHS Tape", "Toy Box", "gone"])
        self.assertIn(ep["look_preset"], ("VHS Tape", "Toy Box"))
        self.assertNotIn("look", ep)

    def test_none_ticked_or_my_usual_look_keeps_the_settings_look(self):
        self.assertIn("look", self.first_render({"shots": []}, []))
        ep = self.first_render({"shots": [], "look_usual": True}, ["VHS Tape"])
        self.assertNotIn("look_preset", ep)
        self.assertEqual(self.first_render({"shots": [], "look_preset": "Classic"}, ["VHS Tape"])["look_preset"],
                         "Classic")


if __name__ == "__main__":
    unittest.main()
