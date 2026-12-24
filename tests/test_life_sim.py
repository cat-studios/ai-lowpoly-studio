"""The cosy life-sim round (2026-12-05, from a reference Reel): yellow game captions, HP bars / risk dials over a
head, the magnifying glass, silly hats, tilted / floor / top-down cameras, the Cosy explainer template, the Cosy Game
look, pickup rings - and the fixes from the "What if clouds could be milked?" render."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))

import autodirect  # noqa: E402
import catalog  # noqa: E402
import direct_lines  # noqa: E402
import direct_story  # noqa: E402
import llm_lines  # noqa: E402
import overlays  # noqa: E402
import run_episode  # noqa: E402
import settings  # noqa: E402
import stock_props  # noqa: E402
import templates  # noqa: E402
import visual_plan  # noqa: E402


class GameCaptions(unittest.TestCase):
    def test_style_exists(self):
        st = run_episode.CAPTION_STYLES["game"]
        self.assertEqual(st["group"], 1)
        self.assertTrue(st["mark_under"])
        self.assertGreaterEqual(len(st["vgrad"]), 2)

    def test_vgrad_bands_cover_the_frame(self):
        line = "Dialogue: 0,0:00:01.00,0:00:02.00,Cap,,0,0,0,,{\\an2}Hello, there"
        out = run_episode.vgrad_lines(line, 600, 40, ["#ffffff", "#ffcc00", "#ff8800"], (360, 640))
        self.assertEqual(len(out), 3)
        self.assertIn("\\clip(0,0,360,", out[0])          # the first band runs to the top
        self.assertIn(",360,640)", out[-1])                # the last to the bottom
        self.assertTrue(all(o.endswith("Hello, there") for o in out))     # the comma in the text is kept


class HeadHud(unittest.TestCase):
    def test_parse(self):
        items, _ = overlays.parse("hp: 100, risk: high")
        self.assertEqual([(i["kind"], i["value"]) for i in items], [("hp", 100.0), ("gauge", 80.0)])
        self.assertEqual(overlays.parse("hp: ratboy 40")[0][0]["who"], "ratboy")
        self.assertEqual(overlays.parse("gauge: fear 70")[0][0]["name"], "FEAR")
        self.assertIsNone(overlays.parse("hp: off")[0][0]["value"])

    def test_drawn_without_head_positions(self):
        timing = {"fps": 24, "shots": [{"f0": 1, "n": 48}]}
        lines = overlays.head_hud({("hp", "main"): [(0.0, 100.0, "HP")]}, timing, 360, 640, 2.0)
        self.assertTrue(lines)
        self.assertTrue(any("HP : 100" in ln for ln in lines))

    def test_follows_the_head(self):
        timing = {"fps": 24, "shots": [{"f0": 1, "n": 48, "head": {"main": [[0, 0.3, 0.4], [24, 0.6, 0.4]]}}]}
        self.assertEqual(overlays._head_at(timing, "main", 0.0), (0.3, 0.4))
        self.assertEqual(overlays._head_at(timing, "main", 1.1), (0.6, 0.4))
        self.assertIsNone(overlays._head_at(timing, "main", 9.0))

    def test_kinds_in_settings(self):
        for k in ("hp", "gauge", "pickup"):
            self.assertIn(k, settings.DEFAULTS["captions"]["hud_kinds"])
            self.assertIn(k, run_episode.HUD_KINDS)


class Magnifier(unittest.TestCase):
    def test_lens_words(self):
        self.assertEqual(direct_story.lens_of("Your bed is full of germs"), "germs")
        self.assertEqual(direct_story.lens_of("Tiny cells everywhere"), "cells")
        self.assertIsNone(direct_story.lens_of("Charge your cell phone"))
        self.assertIsNone(direct_story.lens_of("A sugar rush"))

    def test_asked_and_automatic(self):
        r = autodirect.direct("Hi friends.\nYour bed is full of germs.\n[magnify: atoms] Look.\n[magnify: off] Germs!",
                              set_name="cafe", title="t")
        held = [e["who"] for s in r["shots"] for e in s.get("events") or [] if e["do"] == "hold"]
        self.assertEqual(held, ["germs_magnifier", "atoms_magnifier"])
        self.assertEqual(r["cast"]["atoms_magnifier"]["magnifier"], "atoms")
        self.assertFalse(any("magnify" in s for s in r["shots"]))

    def test_story_mode_only_when_asked(self):
        r = autodirect.direct("Hi friends.\nYour bed is full of germs.\n[magnify: atoms] Look.", set_name="cafe", title="t", simple=True)
        held = [e["who"] for s in r["shots"] for e in s.get("events") or [] if e["do"] == "hold"]
        self.assertEqual(held, ["atoms_magnifier"])

    def test_not_the_hook_or_others(self):
        r = autodirect.direct("Germs are everywhere.\nMom: Germs on the table.", set_name="cafe", title="t",
                              speakers={"mom": "mom"})
        self.assertFalse(r["cast"].get("germs_magnifier"))

    def test_stock_variant_for_every_lens(self):
        import propgen
        for lens in direct_story.LENSES:
            d = propgen.stock_for(f"{lens}_magnifier", f"a magnifying glass, its lens showing {lens}", log=lambda *a: 0)
            self.assertEqual((d["stock"], d["variant"]), ("magnifying_glass", lens))
            self.assertTrue(any(p.get("image", "").endswith(f"lens_{lens}.png") for p in d["parts"]))

    def test_plain_has_no_picture(self):
        d = stock_props.stock_def("magnifying_glass", "magnifying glass", "", "plain")
        self.assertFalse(any(p.get("image") for p in d["parts"]))


class Hats(unittest.TestCase):
    def test_kinds(self):
        self.assertEqual(direct_story.hat_kind("propeller beanie"), "propeller")
        self.assertEqual(direct_story.hat_kind("a tiny crown"), "crown")
        self.assertEqual(direct_story.hat_kind("off"), "")
        self.assertIsNone(direct_story.hat_kind("banana"))

    def test_carried_on_until_off(self):
        r = autodirect.direct("[hat: propeller] Hi.\nStill on.\n[hat: wizard] Magic.\n[hat: off] Bye.",
                              set_name="cafe", title="t")
        self.assertEqual([s.get("hat") for s in r["shots"]], ["propeller", "propeller", "wizard", None])

    def test_every_hat_has_a_builder(self):
        import ast
        src = (Path(__file__).resolve().parent.parent / "pipeline" / "blender_hats.py").read_text(encoding="utf-8")
        hats = ast.literal_eval(src.split("HATS = ", 1)[1].split("\n", 1)[0])
        self.assertEqual(set(direct_story.HAT_WORDS.values()), set(hats))


class Cameras(unittest.TestCase):
    def test_new_cameras_and_words(self):
        for c in ("dutch", "worm", "top"):
            self.assertIn(c, catalog.CAMERAS)
            self.assertIn(c, run_episode.CLOSE_CAPTION_CAMS)
        self.assertEqual(direct_lines.CAM_WORDS["tilted"], "dutch")
        self.assertEqual(direct_lines.CAM_WORDS["worms_eye"], "worm")
        self.assertEqual(direct_lines.CAM_WORDS["top_down"], "top")

    def test_writer_cleanup_keeps_them(self):
        lines, _ = llm_lines.tidy_writer_lines(["[hat: propeller, hp: 100] Is it gross?",
                                                "[magnify: germs, worms_eye] Germs everywhere."], {"name": "Lav"})
        self.assertIn("hat: propeller", lines[0])
        self.assertIn("worm", lines[1])
        self.assertIn("magnify: germs", lines[1])


class Template(unittest.TestCase):
    def test_cosy_explainer(self):
        t = templates.get("cosy_explainer")
        self.assertEqual(t["caption_style"], "game")
        p = templates.pacing("cosy_explainer")
        self.assertTrue(all(c in catalog.CAMERAS for c in p["cams"]))
        self.assertIn("cams", templates.pacing("cosy_explainer", beats_on=False))

    def test_cams_drive_the_cycle(self):
        r = autodirect.direct("One.\nTwo.\nThree.\nFour.\nFive.", set_name="cafe", title="t",
                              cams=["dutch", "top"], opening="walk")
        self.assertTrue({s["camera"] for s in r["shots"][1:-1]} <= {"dutch", "top"})

    def test_look_preset(self):
        lp = settings.LOOK_PRESETS["Cosy Game"]
        self.assertTrue(lp["sharp_pixels"])
        self.assertEqual(lp["hd_res"], [360, 640])
        self.assertIn("blur", settings.LOOK_PRESETS["N64 Haze"])          # the default look is untouched


class CloudsVideoFixes(unittest.TestCase):
    def test_thing_names_keep_whole_words(self):
        self.assertEqual(visual_plan.thing_name("milk can with cloud shapes"), "milk_can")

    def test_asked_hold_uses_the_thing_name(self):
        r = autodirect.direct("Hi.\n[hold: milk can with cloud shapes] Look at this.", set_name="cafe", title="t")
        self.assertIn("milk_can", r["cast"])


if __name__ == "__main__":
    unittest.main()
