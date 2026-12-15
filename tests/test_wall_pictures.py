"""2026-12-15: wall pictures (posters, signs, windows) keep their proportions, are looked at before they're used, and
a neon sign only hangs where one belongs."""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))

import comfy  # noqa: E402
import llm  # noqa: E402
import propgen  # noqa: E402
import setgen  # noqa: E402
import wall_pictures as WP  # noqa: E402

QUIET = lambda *a: None  # noqa: E731


class Shapes(unittest.TestCase):
    def test_crop(self):
        def near(got, want):
            for g, w in zip(got, want, strict=True):
                self.assertAlmostEqual(g, w)
        near(WP.crop((512, 512), (1.0, 0.35)), (1, 0.35))          # wide panel: a band across the middle
        near(WP.crop((512, 512), (0.45, 0.6)), (0.75, 1))          # tall panel: the sides go
        near(WP.crop((512, 512), (0.5, 0.5)), (1, 1))
        near(WP.crop((900, 1200), (0.45, 0.6)), (1, 1))            # already the right shape
        near(WP.crop((1024, 512), (0.5, 0.5)), (0.5, 1))           # a wide picture on a square panel

    def test_drawing_sizes(self):
        self.assertEqual(set(WP.PANELS), setgen.WALL_PROPS)
        for slot, ((pw, ph), (w, h)) in WP.PANELS.items():
            with self.subTest(slot):
                self.assertEqual((w % 64, h % 64), (0, 0))
                self.assertLess(abs((w / h) / (pw / ph) - 1), 0.08)
                self.assertLess(abs(w * h / 512 ** 2 - 1), 0.15)    # about as many pixels as before


SEEN = {"shows": "a red rocket", "writing": "", "broken": False, "white_box": False}
FITS = {"subject": "same", "wall": "fits", "problem": ""}


class Checked(unittest.TestCase):
    def run_set(self, answers, slot="poster", prompt="a retro rocket", mode="auto", **recipe):
        """texture_set on one picture; answers = what the vision / text model say in turn (an Exception = offline)."""
        rec = {"id": "zz", "name": "Space Museum", "description": "Old rockets", "seed": 5,
               "props": [{"kind": slot}], "texture_prompts": {slot: prompt}, "textures": {}, **recipe}
        self.log = []
        with tempfile.TemporaryDirectory() as d, mock.patch.object(comfy, "ROOT", Path(d)), \
                mock.patch.object(comfy, "status", return_value={"ok": True, "url": "u", "models": [
                    {"name": "z", "kind": "zimage"}]}), \
                mock.patch.object(comfy, "txt2img", return_value=b"png") as self.draw, \
                mock.patch.object(comfy.subprocess, "run") as self.shrink, \
                mock.patch.object(llm, "chat_json", side_effect=answers) as self.ask:
            made = comfy.texture_set(rec, {}, {"url": "o", "model": "t", "vision_model": "v"}, log=self.log.append,
                                     mode=mode)
            self.files = sorted(p.name for p in (Path(d) / "sets" / "zz").iterdir())
        self.assertEqual(sorted(made), sorted(rec["textures"]))
        return rec["textures"]

    def test_good_picture_used(self):
        self.assertEqual(self.run_set([SEEN, FITS]), {"poster": "sets/zz/poster.png"})
        self.assertEqual((self.draw.call_args.kwargs["width"], self.draw.call_args.kwargs["height"]),
                         WP.PANELS["poster"][1])
        blind = self.ask.call_args_list[0]
        self.assertNotIn("rocket", str(blind.args))              # it isn't told what was asked
        self.assertTrue(blind.kwargs["images"])
        self.assertIn("Space Museum", str(self.ask.call_args_list[1].args))

    def test_second_try(self):
        tex = self.run_set([SEEN, {**FITS, "subject": "different", "problem": "it is a boat"}, SEEN, FITS])
        self.assertIn("poster", tex)
        self.assertEqual(self.draw.call_count, 2)
        self.assertIn("it is a boat", self.draw.call_args.args[1])
        self.assertNotEqual(*(c.kwargs["seed"] for c in self.draw.call_args_list))
        self.assertEqual(self.files, ["poster_failed1.png", "poster_full.png"])

    def test_failing_twice_is_left_out(self):
        for bad in ({"writing": "OPEИ XQ"}, {"broken": True}, {"white_box": True}):
            with self.subTest(bad):
                self.assertEqual(self.run_set([{**SEEN, **bad}] * 2), {})
                self.assertEqual(self.files, ["poster_failed1.png", "poster_failed2.png"])
        self.assertEqual(self.run_set([SEEN, {**FITS, "wall": "clashes"}] * 2), {})

    def test_asked_for_words_are_fine(self):
        self.assertIn("neon_sign", self.run_set([{**SEEN, "writing": "Open"}, FITS], "neon_sign", "a sign saying OPEN"))
        self.assertIn("dark wall", self.draw.call_args.args[1])
        self.assertIn("poster", self.run_set([{**SEEN, "writing": "none"}, FITS]))

    def test_no_vision_model(self):
        for answers in ([OSError("off")], [{}], [SEEN, OSError("off")]):
            self.assertEqual(self.run_set(answers), {})
            self.assertEqual(self.draw.call_count, 1)             # nothing to learn from a second one

    def test_floor_and_walls_not_checked(self):
        tex = self.run_set([SEEN, FITS], mode="required", indoor=True, floor="planks")
        self.assertEqual(set(tex), {"poster", "floor", "walls"})
        self.assertEqual(self.ask.call_count, 2)


class NeonSigns(unittest.TestCase):
    def test_where(self):
        for place in ("Neon Arcade", "Corner Bar", "bookshop", "cosy cafés", "city street at night", "gen_retro_diner"):
            self.assertTrue(WP.neon_fits(place), place)
        for place in ("Busy Post Office", "Classroom", "Workshop", "Red Barn", "city street", "Neon Attic", ""):
            self.assertFalse(WP.neon_fits(place), place)
        self.assertTrue(WP.neon_fits("back alley", night=True))

    def plan_kinds(self, name, theme="random", **plan):
        with mock.patch.object(propgen, "imported_def", return_value=None):
            rec = setgen.generate_from_plan({
                "name": name, "where": "inside", "props": [{"kind": "counter", "count": 1}],
                "wall_pictures": [{"kind": "neon_sign", "prompt": "a star"}, {"kind": "poster", "prompt": "a map"}],
                **plan}, seed=3, log=QUIET, theme=theme)
        return {p["kind"] for p in rec["props"]}

    def test_ai_plan(self):
        for name, sign in (("Neon Arcade", True), ("Corner Bar", True), ("Busy Post Office", False),
                           ("Classroom", False)):
            with self.subTest(name):
                kinds = self.plan_kinds(name)
                self.assertIn("poster", kinds)
                self.assertEqual("neon_sign" in kinds, sign)
        self.assertIn("neon_sign", self.plan_kinds("Pixel Paradise", theme="arcade"))
        self.assertIn("neon_sign", self.plan_kinds("Late Place", _idea="a casino"))

    def test_unusable_plan_takes_no_sign_from_the_random_set(self):
        base = setgen.generate_random(3, "inside", name="Corner Bar", library=False)
        base["props"] = [{"kind": "neon_sign", "pos": [0.0, 4.0], "rot": 0.0, "z": 2.0, "scale": 1.0}]
        for name, sign in (("Classroom", False), ("Corner Bar", True)):
            with mock.patch.object(setgen, "generate_random", return_value=dict(base)):
                self.assertEqual("neon_sign" in self.plan_kinds(name, props=[], wall_pictures=[]), sign)

    def test_random_filler(self):
        def signs(name):
            return sum(p["kind"] == "neon_sign" for seed in range(40)
                       for p in setgen.generate_random(seed, "inside", name=name, library=False)["props"])
        self.assertGreater(signs("Corner Bar"), 0)
        self.assertEqual(signs("Classroom"), 0)
        for seed in range(40):
            rec = setgen.generate_random(seed, "inside", name="Classroom", library=False)
            self.assertNotIn("neon", rec["description"])


if __name__ == "__main__":
    unittest.main()
