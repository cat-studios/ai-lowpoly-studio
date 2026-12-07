"""Production review 2026-12-07: a camera per line, not per 2-word beat; wrong models; on-screen words as things."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))

import autodirect  # noqa: E402
import direct_story  # noqa: E402
import imported  # noqa: E402
import visual_plan as V  # noqa: E402

SAUCE = """Why does her sauce taste better than mine? nya!
puppygirl: Mine's bussin, lowkey.
Then why does HER sauce taste better than mine?
puppygirl: Because I'm your girl, not a chef.
So who's actually in charge here?
puppygirl: Me, obviously. I'm the main character.
But the ladle's been empty all week.
puppygirl: I made it for you! It's your recipe, nya!"""


class SteadyCameras(unittest.TestCase):
    def setUp(self):
        self.shots = autodirect.direct(SAUCE, "cafe", beat_words=2, move_every=2, title="Sauce",
                                       speakers={"puppygirl": "puppygirl"})["shots"]

    def lines(self):
        out = {}
        for s in self.shots:
            out.setdefault(s["beat_group"], []).append(s)
        return out

    def test_far_angles_only_where_a_line_starts(self):
        for g, ss in self.lines().items():
            for a, s in zip(ss, ss[1:]):          # mid-line: the same camera carries on, or a punch in / out
                if not direct_story._special_cam(s) and s["camera"] != a["camera"]                         and s.get("action") not in direct_story.ROOMY:     # (a wave pulls back to medium)
                    self.assertIn(s["camera"], direct_story.PUNCH, (g, s["line"], s["camera"]))

    def test_a_camera_holds_a_few_words(self):
        changes = sum(1 for a, b in zip(self.shots, self.shots[1:])
                      if a["beat_group"] == b["beat_group"] and a["camera"] != b["camera"])
        words = sum(len(s["line"].split()) for s in self.shots)
        self.assertLess(changes, words / direct_story.HOLD_WORDS)

    def test_no_orbit_restarting_mid_line(self):
        for ss in self.lines().values():
            for s in ss[1:]:
                if not direct_story._special_cam(s):
                    self.assertIn(s.get("move"), ("static", "push_in"))


class Models(unittest.TestCase):
    def test_a_watchtower_is_not_a_watch(self):
        pack = {"id": "pirate", "models": [
            {"id": "tw", "status": "ok", "name": "tower-watch", "tags": ["tower", "watch"]}]}
        with mock.patch.object(imported, "packs", return_value=[pack]), \
                mock.patch.object(imported, "category_map", return_value={}), \
                mock.patch.object(imported, "match_model", side_effect=lambda p, m, *a: {"model": m}):
            self.assertIsNone(imported.match("watch"))
            self.assertEqual(imported.match("watch tower")["model"]["id"], "tw")


class Junk(unittest.TestCase):
    def test_screen_words_are_not_things(self):
        for n in ("pov you are curious", "POV: you are curious", "header", "battery meter"):
            self.assertTrue(V.is_junk(n), n)
        self.assertFalse(V.is_junk("bee"))


class SpeakersAreNotDemos(unittest.TestCase):
    def test_a_regular_brought_on_as_an_object_keeps_their_size(self):
        shots = [{"line": "Hi", "beat_group": 0, "events": [{"who": "business_man", "do": "appear", "kind": "thing"}]},
                 {"line": "Money!", "beat_group": 1, "speaker": "business_man"}]
        cast = {"business_man": {"type": "thing", "looks": "business man"}}
        direct_story.place_objects(shots, cast)
        self.assertFalse(cast["business_man"].get("demo"))


if __name__ == "__main__":
    unittest.main()
