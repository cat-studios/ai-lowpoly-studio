"""Invented gadgets ("SAUCE-O-MATIC 3000") get a stock machine beside her instead of nothing.
python -m unittest discover tests"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import autodirect as A  # noqa: E402
import stock_props as S  # noqa: E402


class Names(unittest.TestCase):
    def test_invented_machines_get_one(self):
        for k in ("fusion_o_matic", "SAUCE-O-MATIC 3000", "moo_3000", "feelings_machine", "braidomatic", "power_siphon",
                  "mood_o_matic_device", "time_freezer_3000", "gps_3k"):
            self.assertIn(S.match(k), S.STOCK, k)
        self.assertEqual(S.match("fusion_o_matic"), "energy_core")
        self.assertEqual(S.match("moo_o_matic"), S.match("moo_o_matic_3000"))

    def test_real_things_keep_their_own(self):
        self.assertEqual(S.match("washing_machine"), "washing_machine")
        for k in ("automatic_door", "machine_gun", "episodes_seen_65", "sign_park_3024", "diplomat", "year_2000", "count_files_1000", "robot_dinosaur"):
            self.assertIsNone(S.gadget(k), k)


class OnStage(unittest.TestCase):
    def direct(self, script):
        return A.direct(script, "cafe", beat_words=0, title="x")

    def test_brought_on_or_only_named_on_a_sign(self):
        d = self.direct("Stop paying!\n[+sauce_o_matic, label: SAUCE-O-MATIC 3000] The thing ate my face!\n"
                        "[label: Moo-3000] And this one moos.\n[label: Moo-3000] Moo.")
        ev = [[(e["who"], e["do"]) for e in s.get("events") or []] for s in d["shots"]]
        self.assertEqual(ev, [[], [("sauce_o_matic", "appear")], [("sauce_o_matic", "vanish"), ("moo_3000", "appear")], []])
        self.assertTrue(d["cast"]["moo_3000"]["demo"])
        self.assertTrue(all(e.get("to") for s in d["shots"] for e in s.get("events") or [] if e["do"] == "appear"))

    def test_a_normal_label_brings_nothing(self):
        d = self.direct("Hi there.\n[label: Best Seat] Look at this view.")
        self.assertFalse(any(s.get("events") for s in d["shots"]))


if __name__ == "__main__":
    unittest.main()
