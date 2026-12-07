"""Waist-up talking shots, framed pictures with a year plate, her cat in her room (2026-12-07)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import autodirect  # noqa: E402
import catalog  # noqa: E402
import direct_lines  # noqa: E402
import direct_story  # noqa: E402
import pet  # noqa: E402
import run_episode  # noqa: E402


class Waist(unittest.TestCase):
    def test_waist_is_a_camera_and_the_default_talking_shot(self):
        self.assertIn("waist", catalog.CAMERAS)
        shots = autodirect.direct("Hello there friends.\nI really think that today is going to be a lovely calm day "
                                  "for everyone.\nThat is all I wanted to say to you.", "cafe", beat_words=4,
                                  title="A calm day")["shots"]
        self.assertIn("waist", {s["camera"] for s in shots})


class Frames(unittest.TestCase):
    def test_bracket_word(self):
        d = direct_lines.parse_directions("[frame: the printing press / 1440] Here it is.", ["center"])[0]
        self.assertEqual(d.get("frame"), "the printing press / 1440")

    def test_a_year_line_gets_a_framed_cutaway(self):
        script = ("Cats ran the first printing press.\nNobody believes me.\n"
                  "In 1477 the first book in English was printed in London.\nAnd a cat signed it.")
        r = autodirect.direct(script, "cafe", beat_words=4, title="Did cats invent printing?")
        frames = {k: v for k, v in r["cast"].items() if v.get("frame")}
        self.assertEqual(len(frames), 1)
        info = next(iter(frames.values()))
        self.assertEqual(info["frame"]["plate"], "1477")
        self.assertNotIn("1477", info["frame"]["picture"])
        cut = [s for s in r["shots"] if s.get("cutaway", "").startswith("frame")]
        self.assertEqual(len(cut), 1)
        self.assertIn("1477", cut[0]["line"])

    def test_the_hook_never_gets_one(self):
        r = autodirect.direct("In 1969 we landed on the moon.\nIt was quiet.", "cafe", title="Moon")
        self.assertFalse(any(v.get("frame") for v in r["cast"].values()))

    def test_frame_def_has_a_picture_and_a_plate(self):
        d = run_episode.frame_def("frame_x", {"frame": {"picture": "a ship", "plate": "1840"}}, {"comfy": {"mode": "off"}})
        self.assertTrue(any(p.get("image") for p in d["parts"]))
        self.assertEqual(d["sign"]["text"], "1840")
        self.assertTrue((run_episode.ROOT / [p for p in d["parts"] if p.get("image")][0]["image"]).exists())

    def test_picture_words(self):
        self.assertEqual(direct_story.picture_words("Back in 1840 [happy] the first stamp was sold!"),
                         "the first stamp was sold")


def _ep(lines, sets=None):
    shots = []
    for i, line in enumerate(lines):
        s = {"line": line, "beat_group": i, "camera": "medium", "action": "idle"}
        if sets and sets[i]:
            s["set"] = sets[i]
        shots.append(s)
    return {"set": "home", "shots": shots, "cast": {}}


CFG = {"pet": {"on": True, "name": "Mochi", "chatty": "quiet"}}


class Pet(unittest.TestCase):
    def test_only_in_her_room(self):
        ep = _ep(["Hi.", "We go out.", "Park time."], [None, "park", None])
        pet.add_to_episode(ep, CFG)
        evs = [(i, e["do"]) for i, s in enumerate(ep["shots"]) for e in s.get("events") or []]
        self.assertEqual(evs, [(0, "appear")])
        ep2 = _ep(["Hi.", "Bye."])
        ep2["set"] = "park"
        self.assertEqual(pet.add_to_episode(ep2, CFG), 0)
        self.assertEqual(ep2["cast"], {})

    def test_off_and_opt_out(self):
        self.assertEqual(pet.add_to_episode(_ep(["Hi."]), {"pet": {"on": False}}), 0)
        ep = _ep(["Hi."])
        ep["pet"] = False
        self.assertEqual(pet.add_to_episode(ep, CFG), 0)

    def test_name_gives_it_a_shot_with_a_meow(self):
        ep = _ep(["Hello.", "Mochi, look at this!", "Anyway."])
        pet.add_to_episode(ep, CFG)
        self.assertEqual(ep["shots"][1]["cutaway"], "pet mochi")
        self.assertEqual(ep["shots"][1]["sfx"], "meow")
        self.assertIn({"who": "pet_mochi", "do": "appear"}, ep["shots"][2]["events"])

    def test_pick_up_and_put_down(self):
        ep = _ep(["Hello.", "[point] Let me pick up my cat.", "There."])
        ep["shots"][1]["action"] = "point"
        pet.add_to_episode(ep, CFG)
        self.assertIn({"who": "pet_mochi", "do": "hold"}, ep["shots"][1]["events"])
        self.assertEqual(ep["shots"][1]["action"], "idle")
        self.assertIn({"who": "pet_mochi", "do": "appear"}, ep["shots"][2]["events"])

    def test_pat_bounces(self):
        ep = _ep(["Hello.", "Good kitty, I pet you.", "Bye."])
        pet.add_to_episode(ep, CFG)
        self.assertIn({"who": "pet_mochi", "do": "bounce"}, ep["shots"][1]["events"])

    def test_reacts_to_her(self):
        ep = _ep(["Hello.", "Wait what?!", "Bye."])
        ep["shots"][1]["expression"] = "surprised"
        pet.add_to_episode(ep, CFG)
        self.assertIn({"who": "pet_mochi", "do": "bounce"}, ep["shots"][1]["events"])

    def test_catgirl_is_no_cat(self):
        ep = _ep(["Hello.", "Every catgirl knows this.", "Bye."])
        pet.add_to_episode(ep, CFG)
        self.assertNotIn("cutaway", ep["shots"][1])

    def test_patterns_and_size(self):
        for pat in pet.PATTERNS:
            d = pet.cat_def({"pattern": pat, "fur": "#333333"})
            self.assertTrue(d["parts"] and d["pet"])
        big, small = pet.cat_def({"size": 1.5}), pet.cat_def({"size": 0.7})
        self.assertGreater(big["height"], small["height"])
        self.assertEqual(pet.config({"pet": {"size": 9}})["size"], 1.6)

    def test_resolve_cast_builds_it(self):
        ep = {"shots": [{"line": "hi", "events": [{"who": "pet_mochi", "do": "appear"}]}],
              "cast": {"pet_mochi": {"type": "thing", "pet": True, "scale": 1.0}}}
        cfg = {"comfy": {"mode": "off"}, "pet": {"pattern": "calico"}}
        run_episode.resolve_cast(ep, cfg, log=lambda *a: None)
        self.assertTrue(ep["cast"]["pet_mochi"]["def"]["pet"])


if __name__ == "__main__":
    unittest.main()
