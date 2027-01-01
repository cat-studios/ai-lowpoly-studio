"""Each kind's home places (2026-12-10; the title-based Auto kind went with the method, 2026-12-18)."""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import autodirect  # noqa: E402
import autopick  # noqa: E402
import templates  # noqa: E402


class Homes(unittest.TestCase):
    def test_auto_set_uses_a_home(self):
        sid, _ = autodirect.auto_set("Top 5 weirdest animals", template="top_five")
        self.assertIn(sid, templates.HOMES["top_five"])

    def test_least_used_home_first(self):
        with mock.patch("direct_places.homes_used", return_value=["r_lab", "r_lab", "r_classroom"]):
            self.assertEqual(autodirect.auto_set("Why?", template="quick_facts")[0], "r_museum")

    def test_every_home_is_a_place_and_gets_its_turn(self):
        import catalog
        sets = catalog.all_sets()
        for kind, homes in templates.HOMES.items():
            self.assertFalse([h for h in homes if h not in sets], kind)
            self.assertEqual(len(set(homes)), len(homes), kind)

    def test_each_kind_goes_round_its_own_places(self):
        """10 videos of every kind in turn, as auto-make makes them: counted over all kinds together the harbour never came."""
        import json
        import os
        import tempfile
        from collections import Counter
        import direct_places
        with tempfile.TemporaryDirectory() as tmp:
            came, real = {k: Counter() for k in templates.HOMES}, direct_places.homes_used
            with mock.patch("direct_places.homes_used", lambda kind, homes: real(kind, homes, Path(tmp))):
                for n in range(10):
                    for i, kind in enumerate(templates.HOMES):
                        sid = autodirect.auto_set("Why?", template=kind)[0]
                        came[kind][sid] += 1
                        f = Path(tmp) / f"v{n}_{i}.json"
                        f.write_text(json.dumps({"template": kind, "set": sid}), encoding="utf-8")
                        os.utime(f, (1e9 + n * 100 + i,) * 2)
        for kind, homes in templates.HOMES.items():
            self.assertEqual(set(came[kind]), set(homes), kind)
            self.assertLessEqual(max(came[kind].values()) - min(came[kind].values()), 1, kind)

    def test_no_rain_and_no_wave_on_the_moon(self):
        pace = {**templates.pacing("deep_theory"), "simple": True}
        script = "What if nothing is real?\nA giant wave comes!\nThink about it.\nGood night."
        for place, wet in (("r_city_street", True), ("r_campsite", False), ("r_moon", False)):
            shots = autodirect.direct(script, place, title="t", **pace)["shots"]
            self.assertEqual(any("rain" in (s.get("particles") or []) for s in shots), wet, place)
        for place, big in (("r_campsite", "wave"), ("r_moon", None)):
            shots = autodirect.direct("Okay.\nA giant wave comes!", place, title="t", simple=True)["shots"]
            self.assertEqual(next((s["big"] for s in shots if s.get("big")), None), big, place)


if __name__ == "__main__":
    unittest.main()
