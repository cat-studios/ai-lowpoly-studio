"""The 2026-12-03 reference Reels: POV card, battery meter, meters past 100 %, arrow labels, emotes over her head,
head pats, and the POV / Talk show / Walk and talk kinds.
python -m unittest discover tests"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import autodirect as AD  # noqa: E402
import catalog  # noqa: E402
import overlays as O  # noqa: E402
import run_episode as R  # noqa: E402
import settings as S  # noqa: E402
import templates as T  # noqa: E402

TIMING = {"fps": 24, "total_frames": 240, "shots": [{"f0": 1, "n": 120}, {"f0": 121, "n": 120}]}


class Overlays(unittest.TestCase):
    def test_parse(self):
        items, rest = O.parse("pov: you are a scared puppy / in a storm, battery: you 12, meter: fear 140, "
                              "arrow: Mika's house, happy")
        kinds = {i["kind"]: i for i in items}
        self.assertEqual((kinds["pov"]["text"], kinds["pov"]["sub"]), ("you are a scared puppy", "in a storm"))
        battery = next(i for i in items if i.get("look") == "battery")
        self.assertEqual((battery["name"], battery["value"]), ("YOU", 12.0))
        self.assertEqual(next(i for i in items if i["name" if "name" in i else "kind"] == "FEAR")["value"], 140.0)
        self.assertEqual(kinds["arrow"]["text"], "Mika's house")
        self.assertIn("happy", rest)

    def test_events(self):
        shots = [{"hud": O.parse("pov: your host / wants to play a game, battery: you 12, meter: fear 150")[0]},
                 {"hud": O.parse("battery: you 100, arrow: the house")[0]}]
        lines = "\n".join(O.events(shots, TIMING, [216, 384], 10.0, 10.0))
        self.assertIn("POV:", lines)
        self.assertIn("100%", lines)                          # the battery fills up
        self.assertIn("150%", lines)                          # past 100 % shows as it is
        self.assertIn("THE HOUSE", lines)

    def test_pov_replaces_the_title(self):
        shots = [{"line": "Hello guests", "talk": 2.0, "lead": 0.1, "hud": O.parse("pov: your host / wants a game")[0]},
                 {"line": "Nobody leave", "talk": 2.0, "lead": 0.1}]
        cap = S.deep_merge(S.DEFAULTS["captions"], {})
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "c.ass"
            R.write_captions(p, {"title": "THE TITLE"}, shots, TIMING, [216, 384], cap, {})
            text = p.read_text(encoding="utf-8")
        self.assertNotIn(",Title,", text.split("[Events]")[1])
        self.assertIn("POV:", text)


class Emotes(unittest.TestCase):
    def test_bracket(self):
        d, text = AD.parse_directions("[emote: sweat, closeup] Uh, hi.", [])
        self.assertEqual((d["emote"], d["camera"], text), ("sweat", "closeup", "Uh, hi."))
        self.assertEqual(AD.parse_directions("[emote: off] Hi.", [])[0]["emote"], "")

    def test_auto_and_spaced(self):
        r = AD.direct("Wait what?!\n[scared] Uh-oh.\nI love you, best puppy!\nHmm, let me think.\n"
                      "[emote: off, celebrate] Ta-da!\n[angry] No way!", "cafe", beat_words=0, topic=False)
        em = [s.get("emote") for s in r["shots"]]
        self.assertEqual(em[:3], ["exclaim", None, "heart"])
        self.assertIsNone(em[4])                              # switched off, and nothing left as ""
        self.assertFalse(any(k == "emote" and v == "" for s in r["shots"] for k, v in s.items()))
        self.assertTrue(all(e in AD.EMOTES for e in em if e))


class Kinds(unittest.TestCase):
    def test_vocabulary(self):
        self.assertIn("pov", catalog.CAMERAS)
        self.assertIn("stage", catalog.LIGHTS)
        self.assertIn("pat", catalog.ANIMS)
        for k in ("pov", "talk_show", "walk_talk"):
            self.assertIn(k, T.TEMPLATES)
            self.assertIn(T.TEMPLATES[k]["caption_style"], R.CAPTION_STYLES)

    def test_pov(self):
        r = AD.direct("[pov: you are tired / after a long day, battery: you 12] Long day, huh?\n"
                      "[do:pat] Come here, you did so well today.\nSee? Back to full.", "cafe", title="POV: a long day",
                      **T.pacing("pov"))
        self.assertEqual({s["camera"] for s in r["shots"]}, {"pov"})
        pats = [s for s in r["shots"] if s.get("line") and s.get("beat_group") == r["shots"][1].get("beat_group")]
        self.assertTrue(pats and all(s["action"] == "pat" for s in pats))     # the pat lasts the whole line

    def test_pov_never_leaves_your_eyes(self):
        """The user (2026-12-16): "should be in pov style but has the camera changing"."""
        script = ("[sad] You look so drained, nya.\n[wide] I'll shrink the pile down, just a bit.\n"
                  "[hold: mug] Here is a mug of cocoa, look at this mug.\n[trip] Whoops, I tripped over my own two feet!\n"
                  "[+mom enter] Look who came to see you.\n[jump] Yay, you smiled!\n"
                  "Boom, the whole oven exploded in the kitchen!\n[closeup, emote: heart] All better now, right?")
        for simple in (True, False):
            for shots in (AD.direct(script + extra, "home", title="POV: you had a long day", simple=simple,
                                    **T.pacing("pov"))["shots"] for extra in ("", "\n[cutaway: a pizza] I got a pizza.")):
                own = [s for s in shots if not s.get("cutaway")]
                self.assertEqual({s["camera"] for s in own}, {"pov"})
                self.assertFalse({"jump", *catalog.MOVE_ANIMS} & {s["action"] for s in own})
                self.assertTrue({s["move"] for s in own} <= {"static", "shake"})     # (the blast shakes)
                self.assertTrue(any(e["do"] == "hold" for s in own for e in s.get("events", [])))
                self.assertEqual(len(shots) - len(own) > 0, "pizza" in str(shots))   # only the cutaway it asks for

    def test_pov_at_the_render(self):
        import pet
        import review
        shots = [{"camera": "pov", "line": t, "action": "idle", "beat_group": i} for i, t in enumerate(
            ["Hi you.", "My cat missed you.", "Let me pick up my cat.", "Rest now."]) for _ in (0, 1)]
        ep = {"template": "pov", "set": "home", "shots": shots, "cast": {}}
        pet.add_to_episode(ep, {"pet": {"on": True, "name": "Mochi", "chatty": "lots"}}, log=lambda *a: None)
        self.assertEqual({(s["camera"], s.get("cutaway")) for s in shots}, {("pov", None)})
        self.assertEqual(review.fix_plan(ep, [{"kind": "empty", "shots": [1]}, {"kind": "hidden", "shots": [2]}]), {})
        self.assertEqual(R.home_bookends(dict(ep, set="cafe", home_bookend="both"), {}), 0)

    def test_a_mood_in_brackets_is_also_her_face(self):
        shots = AD.direct("[sad] You look so drained, nya.\nHi.\n[scared, happy] So cute!", "cafe", beat_words=0)["shots"]
        self.assertEqual([(s["action"], s["expression"]) for s in (shots[0], shots[2])],
                         [("sad", "sad"), ("scared", "happy")])      # a face the script names wins

    def test_the_end_card_keeps_off_her_face(self):
        face = lambda ears, chin: [(0.0, 9.0, 0.3, ears, ears + 0.02, 0.7, chin)]      # noqa: E731
        self.assertEqual(R.end_card_y("Follow me", [], 0.06, 7, 9), 0.5)
        self.assertEqual(R.end_card_y("Follow me", face(0.1, 0.3), 0.06, 7, 9), 0.5)
        for ears, chin in ((0.42, 0.56), (0.3, 0.53), (0.5, 0.75)):
            for text in ("Follow me", "Follow me\nCOMMENT LAVA"):
                y, half = R.end_card_y(text, face(ears, chin), 0.06, 7, 9), 0.03 * (1 + text.count("\n"))
                self.assertTrue(y + half <= ears or y - half >= chin, (ears, chin, y))
        self.assertEqual(R.end_card_y("Follow me", face(0.0, 1.0), 0.06, 7, 9), 0.5)      # an eye close-up: no room

    def test_talk_show(self):
        r = AD.direct("Hello guests!\nWhat do you call a fake noodle?\nAn impasta!\nNobody leave.", "cafe",
                      title="Can you not laugh?", **T.pacing("talk_show"))
        self.assertEqual(r["shots"][0].get("light"), "stage")
        self.assertEqual(AD.auto_set("anything", template="talk_show")[0], "r_talk_show")

    def test_walk_talk(self):
        r = AD.direct("Long ago, humans played games to learn to be good.\nTwin: Wait, really?\n"
                      "Yeah, the games kept a secret score.\nTwin: That's so fluff!", "park", title="Humans used to",
                      speakers={"twin": "twin"}, **T.pacing("walk_talk"))
        shots = r["shots"]
        self.assertTrue(all(s.get("stroll") for s in shots))
        self.assertFalse(any(s.get("action") in catalog.MOVE_ANIMS for s in shots))
        self.assertFalse([c for c in r["cast"].values() if c.get("demo")])
        self.assertTrue(any(s.get("speaker") == "twin" for s in shots))

    def test_pacing_keeps_stroll_with_beats_off(self):
        self.assertTrue(T.pacing("walk_talk", beats_on=False).get("stroll"))


if __name__ == "__main__":
    unittest.main()
