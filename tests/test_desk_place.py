"""Desk Corner (part 5, the Desk): a ready place with a desk she sits behind facing the room, a monitor at her side, a
night window with city lights; its words never take "desk", "office", "news" or "anchor" from the places they went to."""
import math
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))

import catalog  # noqa: E402
import direct_places as DP  # noqa: E402
import full_rooms  # noqa: E402
import ready_sets as RS  # noqa: E402

SEAT_AWAY = 0.35        # blender_build.SEAT_AWAY (that module needs Blender)
PID = "r_desk_corner"


def _sets(with_desk=True):
    out = {k: dict(v, kind="ready") for k, v in catalog.SETS.items()}
    for pid in RS.PLACES:
        if pid == PID and not with_desk:
            continue
        r = RS.recipe(pid)
        out[pid] = {"name": r["name"], "description": r["description"], "words": r["words"], "kind": "ready",
                    **({"weak": r["weak"]} if r.get("weak") else {})}
    return out


def _match(q, sets):
    # the desk corner used least lately: it would win every close tie
    others = [k for k in sets if k != PID]
    with mock.patch.object(DP, "recent_sets", lambda n=30: others), mock.patch("missed_places.record", lambda p: None):
        return DP.match_set(q, sets, "new")


class Place(unittest.TestCase):
    def setUp(self):
        self.rec = RS.recipe(PID)

    def props(self, kind):
        return [p for p in self.rec["props"] if p["kind"].split("__")[0] == f"st_{kind}"]

    def test_builds(self):
        self.assertEqual(self.rec["name"], "Desk Corner")
        self.assertTrue(self.rec["indoor"] and self.rec["night"])
        self.assertNotIn("neon_spot", RS.PLACES[PID])                 # a desk at home is no shop

    def test_a_seat_behind_the_desk_facing_the_room(self):
        desk, = self.props("desk")
        chair, = self.props("office_chair")
        self.assertGreaterEqual(math.cos(chair["rot"]), SEAT_AWAY)
        self.assertGreater(chair["pos"][1], desk["pos"][1])            # behind it, seen over it
        self.assertAlmostEqual(chair["pos"][0], desk["pos"][0], delta=0.1)
        self.assertLess(self.rec["marks"]["desk"][1], desk["pos"][1])  # the desk mark in front of it

    def test_monitor_at_her_side_turned_to_the_room(self):
        mon, = self.props("monitor")
        chair, = self.props("office_chair")
        self.assertGreater(abs(mon["pos"][0] - chair["pos"][0]), 0.35)
        self.assertGreaterEqual(math.cos(mon["rot"]), 0.8)             # visuals.surface_of's limit
        self.assertAlmostEqual(mon["scale"], 1.6)

    def defs(self, kind):
        return [d for k, d in self.rec["custom_props"].items() if k.split("__")[0] == f"st_{kind}"]

    def test_desk_closed_in_front(self):
        """A seated front camera looked under the desk at her legs: a front panel, only here."""
        for n in range(4):
            d, = [d for k, d in RS.vary(RS.recipe(PID), n)["custom_props"].items() if k.split("__")[0] == "st_desk"]
            front = min(p["pos"][1] - p["size"][1] / 2 for p in d["parts"])
            panel = [p for p in d["parts"] if p["pos"][1] - p["size"][1] / 2 < front + 0.05 and p["size"][2] > 0.5
                     and abs(p["pos"][0]) < p["size"][0] / 2]
            self.assertTrue(panel, n)
        import stock_props as SP
        plain = SP.stock_def("desk", "desk", "", "white")
        self.assertEqual(len(plain["parts"]), 5)                                  # other places: the open desk
        self.assertNotIn("white_panel", SP.STOCK["desk"]["variants"])           # never picked or cycled
        self.assertEqual(SP.pick_variant("desk", "desk", "white panel desk"), "white")

    def test_monitor_off_and_on_the_desk(self):
        mon, = self.props("monitor")
        desk, = self.props("desk")
        md, = self.defs("monitor")
        dd, = self.defs("desk")
        self.assertFalse(any(p.get("glow") for p in md["parts"]))               # a dark screen, not bright blue
        base = min(md["parts"], key=lambda p: p["pos"][2])
        reach = abs(mon["pos"][0] - desk["pos"][0]) + base["size"][0] / 2 * mon["scale"]
        self.assertLessEqual(reach, max(abs(p["pos"][0]) + p["size"][0] / 2 for p in dd["parts"]))
        import visuals
        s = visuals.surface_of(self.rec)
        self.assertEqual(s["hide"][0], mon["kind"])
        # a clear gap beside her (shoulder ~0.22 m) in the front view: the screen's near edge well out to the side
        self.assertGreaterEqual(abs(mon["pos"][0]) - s["w"] / 2 * math.cos(mon["rot"]), 0.45)

    def test_nothing_in_front_of_her(self):
        for k in ("mug", "desk_lamp", "notebook"):
            p, = self.props(k)
            self.assertGreaterEqual(abs(p["pos"][0]), 0.4, k)
            self.assertGreater(p["pos"][0] * self.props("monitor")[0]["pos"][0], 0, k)   # out of desk_close, the monitor shot sees them

    def test_desk_things(self):
        for k in ("keyboard", "mug", "notebook", "desk_lamp", "sticky_notes"):
            self.assertTrue(self.props(k), k)
        self.assertGreaterEqual(len(self.props("poster")), 2)

    def test_night_window_with_city_lights(self):
        win = [d for k, d in self.rec["custom_props"].items() if k.startswith("base_city_window_")]
        self.assertEqual(len(win), 1)
        self.assertGreaterEqual(sum(1 for q in win[0]["parts"] if q.get("glow")), 12)

    def test_a_study_round_it(self):
        self.assertEqual(full_rooms.kind_of(self.rec), "study")
        self.assertTrue(full_rooms.furnish(dict(self.rec)).get("surround", {}).get("props"))

    def test_weak_words_listed(self):
        self.assertEqual(catalog.all_sets()[PID].get("weak"), self.rec["weak"])


class Words(unittest.TestCase):
    def test_cosy_is_no_place_word(self):
        self.assertEqual(DP._words("cosy cozy"), set())

    def test_takes_nothing_from_other_places(self):
        before, after = _sets(False), _sets(True)
        queries = {"news", "anchor", "news anchor", "desk", "office", "my desk", "at my desk", "computer desk",
                   "study", "corner", "my office"}
        for pid, p in RS.PLACES.items():
            if pid != PID:
                queries |= set(p["words"].split()) | {p["name"].lower(), p["words"]}
        for q in sorted(queries):
            self.assertEqual(_match(q, after), _match(q, before), q)

    def test_named_ones(self):
        sets = _sets()
        for q in ("news", "anchor", "news anchor"):
            self.assertEqual(_match(q, sets), "r_newsroom", q)
        for q in ("desk", "office", "my desk"):
            self.assertEqual(_match(q, sets), "r_office", q)
        for q in ("desk corner", "desk nook", "newsdesk"):
            self.assertEqual(_match(q, sets), PID, q)


if __name__ == "__main__":
    unittest.main()
