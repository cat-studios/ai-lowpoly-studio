"""Fake lore and the cinematic duo Reel ideas (2026-12-03): labelled packages in her hand, the one-word title card,
the cold open, a new place + mood light every line, the fisheye and profile two-shot cameras, the neon tunnel.
    python -m unittest discover tests"""
import random
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import autodirect  # noqa: E402
import blender_lights  # noqa: E402
import catalog  # noqa: E402
import direct_story  # noqa: E402
import opart_set  # noqa: E402
import overlays  # noqa: E402
import run_episode as R  # noqa: E402
import templates  # noqa: E402


class Packages(unittest.TestCase):
    def test_phrases(self):
        self.assertEqual(direct_story.package_of("a bag of nuts"), ("nuts_bag", "NUTS"))
        self.assertEqual(direct_story.package_of("NUT bag"), ("nut_bag", "NUT"))
        self.assertEqual(direct_story.package_of("jar of the pickles"), ("pickles_jar", "PICKLES"))
        self.assertIsNone(direct_story.package_of("can see it"))
        self.assertIsNone(direct_story.package_of("a teapot"))

    def test_held_up_from_the_words_and_from_a_bracket(self):
        r = autodirect.direct("Wait... a bag of nuts?!\nAncient scholars feared it.\nOkay.", "cafe")
        self.assertEqual(r["cast"]["nuts_bag"]["label"], "NUTS")
        self.assertIn({"who": "nuts_bag", "do": "hold"}, r["shots"][0]["events"])
        r = autodirect.direct("[hold: box of cereal, surprised] Look what I found.\nIt was cursed.", "cafe")
        self.assertEqual(r["cast"]["cereal_box"]["label"], "CEREAL")
        self.assertTrue(all("hold_thing" not in s for s in r["shots"]))

    def test_built_with_its_label(self):
        for kind in ("bag", "box", "can", "jar", "bottle"):
            d = R.package_def(f"nuts_{kind}", kind, "NUTS")
            self.assertEqual(d["sign"]["text"], "NUTS")
            self.assertTrue(0.15 <= d["height"] <= 0.35)
            self.assertLess(d["sign"]["y"], 0)                     # on the front, facing the camera


class TitleCard(unittest.TestCase):
    def test_parse_and_draw(self):
        items, rest = overlays.parse("card: NOVEMBER, surprised")
        self.assertEqual(items, [{"kind": "card", "text": "NOVEMBER"}])
        lines = overlays._card("November", 216, 384, 2.0, 3.1, random.Random(1))
        self.assertTrue(lines[0].startswith("Dialogue: 40,0:00:02.00,0:00:03.10"))
        self.assertIn("\\p1}m 0 0 l 216 0 216 384", lines[0])     # black over the whole frame
        self.assertTrue(any("NOVEMBER" in l and "\\fnImpact" in l for l in lines))
        self.assertNotIn("\x07", "".join(lines))                    # no broken escapes ("\a")

    def test_writer_keeps_it(self):
        import llm
        self.assertIn("card", llm.KEYED)
        self.assertIn("hold", llm.KEYED)


class ColdOpen(unittest.TestCase):
    def test_title_after_the_first_line(self):
        shots = [{"line": "a", "beat_group": 0}, {"line": "b", "beat_group": 0}, {"line": "c", "beat_group": 1}]
        timing = {"fps": 10, "shots": [{"f0": 1, "n": 10}, {"f0": 11, "n": 15}, {"f0": 26, "n": 10}]}
        self.assertAlmostEqual(R.cold_open_at({}, shots, timing), 2.5)
        self.assertTrue(R.cold_open({"template": "fake_lore"}))
        self.assertFalse(R.cold_open({"template": "fake_lore", "cold_open": False}))
        self.assertFalse(R.cold_open({"template": "what_if"}))


class Cameras(unittest.TestCase):
    def test_new_cameras_and_words(self):
        self.assertIn("fisheye", catalog.CAMERAS)
        self.assertIn("face_off", catalog.CAMERAS)
        sh = autodirect.direct("[profile] Hi.\n[fish_eye, wink] Bye.", "cafe")["shots"]
        self.assertEqual(sh[0]["camera"], "face_off")
        self.assertEqual(sh[1]["camera"], "fisheye")

    def test_fisheye_spans_and_filters(self):
        shots = [{"camera": "fisheye"}, {"camera": "fisheye"}, {"camera": "wide"}, {"camera": "fisheye"}]
        timing = {"fps": 10, "shots": [{"f0": 1, "n": 10}, {"f0": 11, "n": 10}, {"f0": 21, "n": 10},
                                       {"f0": 31, "n": 5}]}
        sp = R.fisheye_spans(shots, timing)
        self.assertEqual(sp, [(0.0, 2.0), (3.0, 3.5)])
        f = R.fisheye_filters(sp, 216, 384, "[0:v]", "[fe]")
        self.assertTrue(f[-1].endswith("[fe]") and "lenscorrection" in f[1])

    def test_duo_vibe_uses_them(self):
        sc = "\n".join(["Look at us.", "Twin: Stop it.", "No you stop.", "Twin: Never.", "Cheers then."] * 2)
        sh = autodirect.direct(sc, "cafe", speakers={"twin": "twin"}, **templates.pacing("duo_vibe"))["shots"]
        cams = {s["camera"] for s in sh}
        self.assertIn("face_off", cams)
        self.assertIn("fisheye", cams)


class Places(unittest.TestCase):
    def test_a_new_place_and_light_every_line(self):
        pl = [["cafe", "lamp"], ["park", "rays"]]
        sh = autodirect.direct("One.\nTwo.\nThree.", "cafe", places=pl, light="lamp")["shots"]
        self.assertEqual(sh[0].get("light"), "lamp")
        self.assertEqual(sh[1].get("set"), "park")
        self.assertEqual(sh[1].get("light"), "rays")
        self.assertIn("dust", sh[1].get("particles") or [])           # sun shafts come with dust
        self.assertNotEqual(sh[2].get("set"), "park")
        self.assertEqual(sh[2].get("light"), "lamp")

    def test_mood_light_kept_without_time_words(self):
        sh = autodirect.direct("Hi.\n[backstage] The curtain rises.", "cafe")["shots"]
        self.assertEqual(sh[-1].get("light"), "backstage")

    def test_lights_carry_on(self):
        shots = [{"light": "lamp"}, {}, {"light": "rays"}, {}]
        self.assertEqual(blender_lights.current_lights(shots, ("lamp", "rays")), ["lamp", "lamp", "rays", "rays"])
        self.assertTrue({"lamp", "rays", "backstage", "stage"} <= set(blender_lights.PRACTICALS) | {"rays"})


class FakeLore(unittest.TestCase):
    def test_template(self):
        t = templates.TEMPLATES["fake_lore"]
        self.assertTrue(t["cold_open"])
        self.assertFalse(templates.wants_facts("fake_lore"))
        p = templates.pacing("fake_lore", beats_on=False)
        self.assertTrue(p["fisheye"] and len(p["places"]) >= 3)
        self.assertIn("[card:", t["script"])
        self.assertIn("[hold:", t["script"])
        self.assertTrue(opart_set.wants_pattern(p["places"][-1][0]))


class NeonTunnel(unittest.TestCase):
    def test_recipe(self):
        r = opart_set.recipe("Tube", "swirl", "neon", shape="tunnel", seed=3)
        self.assertEqual(r["pattern"]["shape"], "tunnel")
        self.assertGreater(len(r["pattern"]["colors"]), 2)
        self.assertIn("tunnel", r["description"])
        self.assertEqual(opart_set.recipe("Old", seed=3)["pattern"]["shape"], "dome")


if __name__ == "__main__":
    unittest.main()
