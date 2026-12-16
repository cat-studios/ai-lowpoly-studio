"""2026-12-15: wall pictures (posters, signs, windows) keep their proportions, are looked at before they're used, and
a neon sign only hangs where one belongs."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))

import comfy  # noqa: E402
import llm  # noqa: E402
import propgen  # noqa: E402
import set_bases  # noqa: E402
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

    def test_panel_uv(self):
        (w, h), panel = (512, 512), WP.PANELS["neon_sign"][0]
        (u0, v0), (u1, v1) = WP.panel_uv(-1, -1, (w, h), panel), WP.panel_uv(1, 1, (w, h), panel)
        self.assertEqual(WP.panel_uv(0, 0, (w, h), panel), (0.5, 0.5))                     # cropped round the middle
        self.assertAlmostEqual((u1 - u0) * w / ((v1 - v0) * h), panel[0] / panel[1])      # the panel's proportions
        for c in (u0, v0, u1, v1):
            self.assertTrue(0 <= c <= 1)
        self.assertGreater(v1, v0)                                                         # the right way up

    def test_drawing_sizes(self):
        self.assertEqual(set(WP.PANELS), setgen.WALL_PROPS)
        for slot, ((pw, ph), (w, h)) in WP.PANELS.items():
            with self.subTest(slot):
                self.assertEqual((w % 64, h % 64), (0, 0))
                self.assertLess(abs((w / h) / (pw / ph) - 1), 0.08)
                self.assertLess(abs(w * h / 512 ** 2 - 1), 0.15)    # about as many pixels as before


SEEN = {"shows": "a red rocket", "writing": "", "copies": 1, "broken": False, "white_box": False}
FITS = {"subject": "same", "wall": "fits", "problem": ""}


class Checked(unittest.TestCase):
    white = True                        # what white_edge says

    def test_white_box_needs_a_white_edge(self):
        with tempfile.TemporaryDirectory() as d:
            for colour, white in (("white", True), ("0x2040c0", False), ("0xfff0c8", False)):      # cream = old paper
                pic = Path(d) / "a.png"
                subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"color={colour}:s=160x96",
                                "-vf", "drawbox=40:24:80:48:blue:fill", "-frames:v", "1", str(pic)], check=True)
                self.assertEqual(WP.white_edge(pic), white, colour)
        self.white = False
        self.assertIn("poster", self.run_set([{**SEEN, "white_box": True}, FITS]))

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
                mock.patch.object(WP, "white_edge", return_value=self.white), \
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
        self.assertIn("scale=iw*128/512:-1:flags=area", self.shrink.call_args.args[0])
        self.assertIn("shown once", self.draw.call_args.args[1])
        self.assertIn("portrait", self.draw.call_args.args[1])
        blind = self.ask.call_args_list[0]
        self.assertNotIn("rocket", str(blind.args))              # it isn't told what was asked
        self.assertTrue(blind.kwargs["images"])
        self.assertIn("Space Museum", str(self.ask.call_args_list[1].args))

    def test_second_try(self):
        tex = self.run_set([SEEN, {**FITS, "subject": "different", "problem": "it is a boat"}, SEEN, FITS])
        self.assertIn("poster", tex)
        self.assertEqual(self.draw.call_count, 2)
        asked = self.draw.call_args.args[1]
        self.assertNotIn("boat", asked)                          # a flaw named in the prompt comes back
        self.assertEqual(asked.count("a retro rocket"), 2)
        self.assertNotEqual(*(c.kwargs["seed"] for c in self.draw.call_args_list))
        self.assertEqual(self.files, ["poster_failed1.png", "poster_full.png"])

    def test_failing_twice_is_left_out(self):
        for bad in ({"writing": "OPEИ XQ"}, {"broken": True}, {"white_box": True}, {"copies": 2},
                    {"shows": "two identical rockets"}):
            with self.subTest(bad):
                self.assertEqual(self.run_set([{**SEEN, **bad}] * 2), {})
                self.assertEqual(self.files, ["poster_failed1.png", "poster_failed2.png"])
                again = self.draw.call_args.args[1]
                self.assertNotEqual(again, self.draw.call_args_list[0].args[1])
                for flaw in ("wrong", "avoid", "white", "letter", "melted", "identical"):
                    self.assertNotIn(flaw, again)
        self.assertEqual(self.run_set([SEEN, {**FITS, "wall": "clashes"}] * 2), {})

    def test_several_when_asked(self):
        for prompt in ("two red rockets", "a collage of rockets"):
            self.assertIn("poster", self.run_set([{**SEEN, "copies": 2}, FITS], prompt=prompt))
            self.assertNotIn("shown once", self.draw.call_args.args[1])
        self.assertEqual(self.run_set([{**SEEN, "copies": 2}] * 2, prompt="vintage maps of the world"), {})
        # a view has many trees
        self.assertIn("window", self.run_set([{**SEEN, "copies": 6}, FITS], "window", "a sunny street"))

    def test_asked_for_words_are_fine(self):
        self.assertIn("neon_sign", self.run_set([{**SEEN, "writing": "Open"}, FITS], "neon_sign", "a sign saying OPEN",
                                               name="Corner Bar"))
        self.assertIn("dark wall", self.draw.call_args.args[1])
        self.assertTrue(self.draw.call_args.kwargs["words"])
        self.assertIn("poster", self.run_set([{**SEEN, "writing": "none"}, FITS]))
        self.assertFalse(self.draw.call_args.kwargs["words"])
        self.assertIn("chalkboard", self.run_set([{**SEEN, "writing": "2+2=4"}, FITS], "chalkboard", "chalk doodles"))
        self.assertTrue(self.draw.call_args.kwargs["words"])

    def test_no_text_is_asked_for(self):
        def sent(kind, words):
            return str(comfy._graph({"name": "m", "kind": kind, "clip": "c", "vae": "v"}, "a sign", 64, 64, 8, 1, 1,
                                    words=words))
        self.assertIn("no text, no letters", sent("zimage", False))
        self.assertNotIn("no text", sent("zimage", True))
        self.assertIn("'text, ", sent("checkpoint", False))
        self.assertNotIn("'text, ", sent("checkpoint", True))

    def test_neon_sign_needs_its_place(self):
        neon = {"slot": "neon_sign", "prompt": "a sign saying OPEN"}
        self.assertEqual(self.run_set([], name="Busy Post Office", **neon), {})
        self.assertEqual(self.draw.call_count, 0)
        # the code decides about the place, not the model; the idea ("a casino") isn't in the recipe: its verdict is
        self.assertIn("neon_sign", self.run_set([SEEN, {**FITS, "wall": "clashes"}], name="Corner Bar", **neon))
        self.assertIn("neon_sign", self.run_set([SEEN, FITS], name="Late Place", neon=True, **neon))

    def test_no_vision_model(self):
        two = {"props": [{"kind": "poster"}, {"kind": "window"}],
               "texture_prompts": {"poster": "a rocket", "window": "a garden"}}
        for answers in ([OSError("off")], [SEEN, OSError("off")]):
            self.assertEqual(self.run_set(answers, **two), {})
            self.assertEqual(self.draw.call_count, 1)             # nobody there: no more pictures are drawn at all
        no_box = {k: v for k, v in SEEN.items() if k != "white_box"}
        for odd in ({}, no_box, {**SEEN, "broken": "no"}, {**SEEN, "copies": "?"}):      # no use: this one only
            self.assertEqual(set(self.run_set([odd, {**SEEN, "shows": "a garden"}, FITS], **two)), {"window"})
            self.assertIn("the view outside", self.ask.call_args.args[3])
            self.assertEqual(self.draw.call_count, 2)

    def test_a_timeout_counts_for_the_whole_job(self):
        self.addCleanup(setattr, comfy, "_too_slow", False)
        self.assertEqual(self.run_set([TimeoutError("timed out")]), {})
        self.assertEqual(self.run_set([]), {})                    # the same video's next new place: not asked again
        self.assertEqual(self.draw.call_count, 0)

    def test_check_has_a_time_limit(self):
        with mock.patch.object(llm, "_openrouter_for", return_value=None), \
                mock.patch.object(llm, "local_on", return_value=True), \
                mock.patch.object(llm, "_remote_for", return_value=None), \
                mock.patch.object(llm, "_chat_once", side_effect=TimeoutError) as once, \
                tempfile.TemporaryDirectory() as d:
            (Path(d) / "a.png").write_bytes(b"png")
            with self.assertRaises(OSError):
                WP.check(Path(d) / "a.png", "poster", "a map", "Office", {"url": "o", "model": "t"})
            self.assertEqual(once.call_args.kwargs["timeout"], 120)
            with self.assertRaises(OSError):
                llm.chat("o", "t", "", "")
            self.assertEqual(once.call_args.kwargs["timeout"], 300)

    def test_floor_and_walls_not_checked(self):
        tex = self.run_set([SEEN, FITS], mode="required", indoor=True, floor="planks")
        self.assertEqual(set(tex), {"poster", "floor", "walls"})
        self.assertEqual(self.ask.call_count, 2)


class NeonSigns(unittest.TestCase):
    def test_where(self):
        for place in ("Neon Arcade", "Corner Bar", "bookshop", "cosy cafés", "city street at night", "gen_retro_diner",
                      "Classic Diner", "old-school arcade"):
            self.assertTrue(WP.neon_fits(place), place)
        for place in ("Busy Post Office", "Classroom", "Workshop", "Red Barn", "city street", "Neon Attic", "",
                      "post office shop", "school bar", "Class Cafe", "bank vault bar", "medieval tavern",
                      "blacksmith shop", "library cafe", "hospital shop", "church club", "museum shop"):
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

    def test_hand_built_base(self):
        def walls(idea, base):
            with mock.patch.object(set_bases, "dress", return_value={"walls": ["neon", "clock"]}), \
                    mock.patch.object(propgen, "imported_def", return_value=None):
                rec = set_bases.create(idea, "inside", seed=3, ollama={"url": "o"}, log=QUIET, base_id=base)
            return {p["kind"] for p in rec["props"] if p["kind"].startswith("base_")}
        for idea, base, sign in (("a corner bar", "shop", True), ("a post office", "shop", False),
                                 ("a space station", "scifi", True)):
            with self.subTest(idea):
                self.assertEqual(any("neon" in k for k in walls(idea, base)), sign)

    def test_one_poster(self):
        """Every poster shows the set's one poster picture, so a second one would be the same again."""
        with mock.patch.object(propgen, "imported_def", return_value=None):
            rec = setgen.generate_from_plan({
                "name": "Office", "where": "inside", "props": [{"kind": "counter"}],
                "wall_pictures": [{"kind": "poster", "count": 3, "prompt": "a map"},
                                  {"kind": "poster", "prompt": "a cat"}],
                }, seed=3, log=QUIET, theme="random")
        self.assertEqual(sum(p["kind"] == "poster" for p in rec["props"]), 1)
        self.assertEqual(rec["texture_prompts"]["poster"], "a map")
        for seed in range(40):
            props = setgen.generate_random(seed, "inside", library=False)["props"]
            self.assertLess(sum(p["kind"] == "poster" for p in props), 2)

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
