"""A viewer (2026-12-03): "demonstrate the topic using objects or movements, and look at the camera". The director's
show_topic (a model of the thing beside her / a cutaway), gestures from words, eye_contact.
python -m unittest discover tests"""
import sys
import unittest
from unittest import mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import autodirect as AD  # noqa: E402
import catalog  # noqa: E402

MARS = """Mars has lines nobody can explain.
If they were drawn on purpose, everything we know changes.
So who would draw lines on a planet?
Scientists first thought the canals were built by Martians.
But actually, the lines are giant dust storms and old riverbeds.
A crater can be bigger than a whole country.
Tiny rovers have been driving there for years.
Imagine finding a fossil in that red dust!
No, we have not found aliens yet.
So maybe the lines are just Mars doodling."""
TITLE = "What if Mars drew lines on purpose?"


class Topic(unittest.TestCase):
    def test_thing_finder(self):
        self.assertEqual(AD.topic_thing("are just Mars doodling", TITLE)[1], "mars")
        self.assertEqual(AD.topic_thing("three giant volcanoes erupt")[2], "volcano")
        self.assertEqual(AD.topic_thing("Octopuses have three hearts", "Why do octopuses have three hearts?")[2], "octopus")
        self.assertEqual(AD.topic_thing("I found a red crystal")[0], "red crystal")
        for t in ("you rock at this", "my head hurts", "the windows are on fire", "time flies", "I lay on the bed"):
            self.assertIsNone(AD.topic_thing(t), t)
        self.assertIsNone(AD.topic_thing("a planet", "", taken=["planet", "planet"]))      # twice is enough

    def test_mars_video_shows_things(self):
        r = AD.direct(MARS, "cafe", beat_words=4, title=TITLE)
        shots, cast = r["shots"], r["cast"]
        demos = [w for w, c in cast.items() if c.get("demo")]
        cuts = [s["cutaway"] for s in shots if s.get("cutaway")]
        self.assertTrue(demos)                        # (3 things a video in all since 2026-12-10)
        self.assertTrue(cuts)
        self.assertLessEqual(len(demos) + len(set(cuts)), 3)
        for w in demos:
            first = next(k for k, s in enumerate(shots) if any(e["who"] == w and e["do"] == "appear"
                                                               for e in s.get("events") or []))
            s = shots[first]
            self.assertEqual((s["action"], s["camera"]), ("point", "medium"))   # she points at it, both in frame
            ev = next(e for e in s["events"] if e["who"] == w)
            self.assertEqual(s["at"], ev["to"])
            last_line = shots[first].get("beat_group") == shots[-1].get("beat_group")
            self.assertTrue(last_line or any(e["who"] == w and e["do"] == "vanish" for x in shots[first + 1:]
                                             for e in x.get("events") or []))
        self.assertFalse(any(k.startswith("_") for s in shots for k in s))       # helpers cleaned up
        self.assertFalse(shots[0].get("events"))                                 # the hook stays on her face

    def test_not_every_line(self):
        r = AD.direct(MARS, "cafe", beat_words=0, title=TITLE)
        lines = [s for s in r["shots"]]
        shown = [k for k, s in enumerate(lines) if s.get("cutaway")
                 or any(e["do"] == "appear" for e in s.get("events") or [])]
        self.assertTrue(all(b - a >= AD.DEMO_EVERY for a, b in zip(shown, shown[1:])), shown)

    def test_off_and_selfie(self):
        for kw in ({"topic": False}, {"camera": "selfie"}):
            r = AD.direct(MARS, "cafe", title=TITLE, **kw)
            self.assertFalse([c for c in r["cast"].values() if c.get("demo")], kw)

    def test_script_things_left_alone(self):
        r = AD.direct("Hi!\nHere's a planet.\n[+planet enter] Look, a planet!\nSo, a planet.", "cafe", title="planets")
        self.assertFalse(r["cast"]["planet"].get("demo"))


class Gestures(unittest.TestCase):
    def test_words(self):
        self.assertTrue({"show_big", "show_small", "count_off"} <= set(catalog.ANIMS))
        r = AD.direct("Hook!\nIt was huge, like really huge.\nAnd the seed is tiny.\nFirst, you dig.\n"
                      "No, that never works.", "cafe", topic=False)
        acts = [s["action"] for s in r["shots"]]
        self.assertEqual(acts[1:], ["show_big", "show_small", "count_off", "shake_head"])

    def test_big_gets_room(self):
        shots = [{"line": "it is gigantic", "action": "idle", "camera": "closeup"}]
        AD.gestures(shots)
        self.assertEqual((shots[0]["action"], shots[0]["camera"]), ("show_big", "medium"))

    def test_not_twice_in_a_row(self):
        shots = [{"line": "huge", "action": "idle"}, {"line": "so huge", "action": "idle"}]
        AD.gestures(shots)
        self.assertEqual([s["action"] for s in shots], ["show_big", "idle"])


class EyeContact(unittest.TestCase):
    def test_capped(self):
        shots = [{"camera": c, "action": "idle", "line": "x"} for c in ["side", "high", "tiny", "medium"] * 6]
        AD.eye_contact(shots)
        away = [k for k, s in enumerate(shots) if s["camera"] in AD.AWAY_CAMS]
        self.assertLessEqual(len(away), len(shots) // AD.AWAY_EVERY)
        self.assertTrue(all(b - a >= AD.AWAY_EVERY for a, b in zip(away, away[1:])))

    def test_kept(self):
        shots = [{"camera": "side", "action": "walk_to", "line": "x"}, {"camera": "side", "action": "point", "line": "x"},
                 {"camera": "high", "action": "idle", "line": "x", "_set_cam": True},
                 {"camera": "tiny", "action": "idle", "line": "x", "speaker": "mom"}]
        AD.eye_contact(shots)
        self.assertEqual([s["camera"] for s in shots], ["side", "side", "high", "tiny"])



class DescribingWords(unittest.TestCase):
    def test_every_single_time_is_no_thing(self):
        import direct_story
        with mock.patch.object(direct_story, "_imported_words", return_value={"single", "flower"}):
            self.assertIsNone(direct_story.topic_thing("Every single time.", "Why do cats knock things off tables?"))


if __name__ == "__main__":
    unittest.main()
