"""Her room (pipeline/home.py): a hand-built ready place that always exists, souvenirs written into your copy, the
hand-built room refreshed under them, an older AI-made room kept until you switch.  python -m unittest discover tests"""
import json
import math
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import direct_places as DP  # noqa: E402
import home  # noqa: E402

EP = {"title": "Top 5 fast animals", "set": "r_park", "cast": {
    "mom": {"type": "person"},
    "cup": {"type": "thing", "def": {"parts": [1], "height": 0.2}},
    "cheetah": {"type": "thing", "def": {"parts": [1], "height": 0.9}}},
    "shots": [{"events": [{"who": "mom", "do": "enter"}, {"who": "cup", "do": "hold"}]},
              {"events": [{"who": "cheetah", "do": "appear", "cutaway": True}]}]}


class Room(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "sets").mkdir()
        self.p = self.root / "sets" / "home.json"
        self.patches = [mock.patch.object(home, "path", lambda: self.p), mock.patch.object(home, "ROOT", self.root),
                        mock.patch.object(home, "on", lambda: True)]
        for m in self.patches:
            m.start()

    def tearDown(self):
        for m in self.patches:
            m.stop()
        self.tmp.cleanup()

    def test_the_hand_built_room_is_always_there(self):
        self.assertTrue(home.exists())
        rec = home.load()
        self.assertTrue(rec["ready"] and rec["home"])
        self.assertEqual(rec["name"], "My Room")
        self.assertEqual(rec["souvenirs"], [])
        self.assertFalse(self.p.exists())                       # nothing written until a souvenir comes

    def test_a_cutaway_goes_on_her_shelf(self):
        sv = home.collect(EP, log=lambda m: None)
        self.assertEqual(sv["kind"], "cheetah")
        rec = json.loads(self.p.read_text(encoding="utf-8"))
        self.assertTrue(rec["souvenirs_only"])
        souv = [x for x in rec["props"] if x.get("souvenir") and not x["kind"].startswith("souvlabel_")]
        self.assertEqual(len(souv), 1)
        self.assertEqual(souv[0]["z"], home.SHELF_Z)              # on the shelf
        self.assertAlmostEqual(souv[0]["scale"], home.SHELF_H / 0.9, places=2)
        self.assertIn("souv_cheetah", rec["custom_props"])

    def test_test_videos_leave_no_souvenir(self):
        self.assertIsNone(home.collect(dict(EP, feature_test="look for x"), log=lambda m: None))

    def test_floor_souvenirs_face_the_middle_and_stay_in_the_wide_shot(self):
        rec = home.load()
        rec["souvenirs"] = [{"kind": f"t{i}", "def": {"parts": [1], "height": 0.5}, "time": i} for i in range(10)]
        home.place(rec)
        souv = [x for x in rec["props"] if x.get("souvenir") and not x["kind"].startswith("souvlabel_")]
        self.assertEqual(len(souv), 10)
        for s in souv:
            x, y = s["pos"]
            self.assertLess(abs(x), 0.36 * (y + 6), s)
            if s["z"] == 0 and y > 1:                           # looks along (-x, -y): rot 0 faces -y
                fx, fy = math.sin(s["rot"]), -math.cos(s["rot"])
                self.assertGreater(fx * -x + fy * -y, 0, s)
        self.assertEqual(len({tuple(s["pos"]) for s in souv}), 10)

    def test_the_room_is_refreshed_under_the_souvenirs(self):
        home.collect(EP, log=lambda m: None)
        rec = json.loads(self.p.read_text(encoding="utf-8"))
        rec["props"] = [p for p in rec["props"] if p.get("souvenir")]      # an old copy of the room
        self.p.write_text(json.dumps(rec), encoding="utf-8")
        now = home.load()
        self.assertGreater(len(now["props"]), 10)                            # the hand-built room again
        self.assertEqual([s["kind"] for s in now["souvenirs"]], ["cheetah"])

    def test_an_edited_room_is_kept(self):
        home.collect(EP, log=lambda m: None)
        rec = json.loads(self.p.read_text(encoding="utf-8"))
        rec.pop("souvenirs_only")
        rec["name"] = "Lavender's Den"
        self.p.write_text(json.dumps(rec), encoding="utf-8")
        self.assertEqual(home.load()["name"], "Lavender's Den")

    def test_an_old_ai_room_stays_until_switched(self):
        self.p.write_text(json.dumps({"name": "My Room", "props": [], "souvenirs": [
            {"kind": "duck", "prop": "barrel", "time": 1}]}), encoding="utf-8")
        (self.root / "sets" / "home.png").write_bytes(b"png")
        self.assertTrue(home.old_room())
        self.assertEqual([p for p in home.load()["props"] if not p.get("souvenir")], [])   # no season things either
        rec = home.use_ready(log=lambda m: None)
        self.assertFalse(home.old_room())
        self.assertTrue(rec["ready"])
        self.assertEqual([s["kind"] for s in rec["souvenirs"]], ["duck"])
        trash = list((self.root / "sets" / ".trash").glob("home-ai-*"))
        self.assertEqual(len(trash), 1)
        self.assertTrue((trash[0] / "home.json").exists() and (trash[0] / "home.png").exists())

    def test_people_are_not_souvenirs(self):
        ep = {"cast": {"mom": {"type": "person"}}, "shots": [{"events": [{"who": "mom", "do": "enter"}]}]}
        self.assertIsNone(home.souvenir_from(ep))


class Matching(unittest.TestCase):
    SETS = {"home": {"name": "My Room", "kind": "ready", "words": "her room my room"},
            "r_bedroom": {"name": "Bedroom", "kind": "ready", "words": "bedroom bed sleep"}}

    def test_her_room(self):
        self.assertEqual(DP.match_set("my room", self.SETS), "home")
        self.assertEqual(DP.match_set("at home on the couch", self.SETS, "new"), "home")

    def test_a_bedroom_is_the_bedroom(self):
        self.assertEqual(DP.match_set("a bedroom", self.SETS), "r_bedroom")


if __name__ == "__main__":
    unittest.main()
