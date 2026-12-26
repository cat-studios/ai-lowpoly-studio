"""Pictures on cue: drawn, checked, kept (pipeline/visuals.py, comfy.cut).  python -m unittest discover tests"""
import contextlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))

import comfy  # noqa: E402
import llm  # noqa: E402
import model3d  # noqa: E402
import propgen  # noqa: E402
import visuals  # noqa: E402

LINE = "The volcano never sleeps."
BLIND = {"shows": "a volcano with red lava", "copies": 1, "writing": "", "extra": False, "broken": False, "rude": False, "known": ""}
SAME = {"verdict": "same"}
NOBODY = {"names": "", "what": "none"}
SMALL = {"readable": True, "photo": False, "stray": "", "sentence": "fits"}
MORE = {"shows": "red lava flows down a steep brown volcano"}
GOOD = [BLIND, SMALL, MORE, SAME, NOBODY]
OTHER = [{**BLIND, "shows": "a green boat"}, SMALL, MORE, {"verdict": "different"}]
CUT = {"w": 200, "h": 180, "aspect": 1.111, "coverage": 0.4, "touches_edge": False}
PNG, CUT_PNG = b"\x89PNG whole IEND", b"\x89PNG cut IEND"
STATUS = {"ok": True, "url": "u", "models": [{"name": "z", "kind": "zimage"}]}


def pic(kind="picture", **more):
    return {"kind": kind, "subject": "a volcano", "word": "volcano", "where": "auto", **more}


class Studio(unittest.TestCase):
    """ComfyUI, Ollama and ffmpeg patched; a folder of its own."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root, self.logged = Path(tmp.name), []
        self.cfg = {"comfy": {"mode": "auto", "url": "u"}, "ollama": {"url": "o", "model": "t", "vision_model": "v"}}
        for target, name, value in (
                (visuals, "ROOT", self.root), (visuals, "INDEX", self.root / "assets/visuals/index.json"),
                (visuals, "MAKING", {"secs": 0.0, "failed": 0, "off": ""}), (visuals, "_png", lambda *a: "cGlj"),
                (visuals.S, "load_settings", lambda: self.cfg), (model3d, "free_card", lambda o: None),
                (comfy, "VENV_PY", self.root), (propgen, "MAKING", {"off": ""})):
            self.patch(target, name, value)
        self.draws = self.patch(comfy, "txt2img", mock.Mock(return_value=PNG))
        self.status = self.patch(comfy, "status", mock.Mock(return_value=STATUS))
        self.asks = self.patch(llm, "chat_json", mock.Mock())
        self.cuts = self.patch(comfy, "cut", mock.Mock(side_effect=self.cut))
        env = mock.patch.dict("os.environ")
        env.start()
        self.addCleanup(env.stop)
        visuals.os.environ.pop("STUDIO_PREVIEW", None)

    def patch(self, target, name, value):
        p = mock.patch.object(target, name, value)
        self.addCleanup(p.stop)
        return p.start()

    def cut(self, src, out, max_px, log=print):
        Path(out).write_bytes(CUT_PNG)
        return CUT

    def draw(self, visual=None, answers=(), shape=(4, 3), style="float", line=LINE, **more):
        self.asks.reset_mock()
        self.asks.side_effect = list(answers)
        return visuals.draw(visual or pic(), line, shape, style, self.logged.append, **more)

    def index(self):
        return json.loads(visuals.INDEX.read_text(encoding="utf-8")) if visuals.INDEX.exists() else {}


class Draw(Studio):
    def test_checked_and_kept(self):
        file = self.draw(answers=GOOD)
        self.assertRegex(file, r"^assets/visuals/\w+\.png$")
        self.assertEqual((self.root / file).read_bytes(), PNG)
        self.assertEqual(visuals.clean(pic(file=file), LINE)["file"], file)
        self.assertNotIn("volcano", str(self.asks.call_args_list[0].args).lower())     # blind: it isn't told
        self.assertTrue(self.asks.call_args_list[0].kwargs["images"])
        self.assertIn(LINE, str(self.asks.call_args_list[1].args))
        self.assertEqual(self.draw({**pic(), "subject": "The  Volcano"}), file)        # kept: nobody is asked again
        self.assertEqual(self.draws.call_count, 1)
        (self.root / file).unlink()                                                    # gone from the disk: a new one
        self.assertNotEqual(self.draw(answers=GOOD), file)

    def test_kept_for_its_place_and_kind_only(self):
        files = {self.draw(pic(kind), GOOD, shape, style) for kind, shape, style in (
            ("picture", (4, 3), "float"), ("picture", (3, 1), "float"), ("picture", (4, 3), "marker"),
            ("icon", (4, 3), "marker"), ("picture", (4, 3), "chalk"))}
        self.assertEqual(len(files), 5)
        self.assertIn(self.draw(shape=(2, 1.5)), files)                                # same proportions

    def test_wrong_thing_redrawn_once_then_remembered(self):
        self.assertIsNone(self.draw(answers=OTHER * 2))
        first, second = (c.args[1] for c in self.draws.call_args_list)
        self.assertNotEqual(first, second)
        self.assertNotIn("boat", second)                                               # a flaw named comes back
        self.assertIsNone(self.draw())                                                 # refused: no render tries again
        self.assertEqual(self.draws.call_count, 2)
        file = self.draw(answers=GOOD, again=True)                                     # the editor's Change does
        self.assertTrue(file)
        self.assertIsNone(self.draw(answers=OTHER * 2, again=True))
        self.assertEqual(self.draw(), file)                                            # the good one isn't forgotten
        self.assertEqual(len(list(visuals.INDEX.parent.glob("*.png"))), 1)

    def test_every_flaw_is_refused_and_the_second_drawing_may_pass(self):
        flaws = [[{**BLIND, **bad}] for bad in ({"writing": "OPEИ"}, {"broken": True}, {"extra": True}, {"copies": 2}, {"rude": True}, {"shows": "spider-man jumping"})]
        flaws += [[{**BLIND, "known": "Mario"}, {"what": "character"}]]
        flaws += [OTHER] + [[BLIND, {**SMALL, **bad}] for bad in (
            {"photo": True}, {"stray": "an OPEN sign"}, {"sentence": "clashes"})]
        flaws += [[BLIND, {**SMALL, "readable": False}, MORE, {"shows": "a brown blob"}, SAME, OTHER[-1]]]
        for n, bad in enumerate(flaws):
            with self.subTest(bad[-1]):
                self.draws.reset_mock()
                self.assertTrue(self.draw({**pic(), "subject": f"volcano {'abcdefghijklm'[n]}x"}, bad + GOOD))
                first, again = (c.args[1] for c in self.draws.call_args_list)
                self.assertNotEqual(first, again)
                for flaw in ("OPEN", "melted", "extra", "letter", "photo", "Mario", "spider"):
                    self.assertNotIn(flaw, again)

    def test_small_but_still_named_is_readable(self):
        """It said "can't tell" 3 of 3 times to a clear man asleep at his desk, and then named him."""
        self.assertTrue(self.draw(answers=[BLIND, {**SMALL, "readable": False}, MORE, {"shows": "a small volcano"}, SAME, SAME, NOBODY]))
        self.assertEqual(self.draws.call_count, 1)
        self.assertIn(MORE["shows"], str(self.asks.call_args_list[4].args))             # the details count too
        self.assertIn("a small volcano", str(self.asks.call_args_list[5].args))
        self.assertIsNone(self.draw({**pic(), "subject": "a hill"}, [BLIND, {**SMALL, "readable": False}, MORE, {}] * 2))   # half an answer

    def test_a_missing_word_for_its_looks_is_no_other_thing(self):
        """"old" for a clock, "snow" for a snowy mountain: refused every time, though nobody would miss it."""
        for subject, missing, fine in (("an old volcano", "old", True), ("a snowy volcano", "the snow", True),
                                       ("an old snowy volcano", "old, snowy", True), ("an old volcano", "volcano", False),
                                       ("an old volcano", "old, volcano", False), ("an erupting volcano", "erupting", False),
                                       ("an old volcano", "", False), ("an old volcano", "none", False), ("an old volcano", None, False),
                                       ("a volcano", "old", False), ("a snow volcano", "snow", False),
                                       ("a snowy forest", "snow", False)):              # (a mountain was drawn)
            with self.subTest(subject=subject, missing=missing):
                answers = [BLIND, SMALL, MORE, {"verdict": "different", "missing": missing}]
                self.assertIs(bool(self.draw({**pic(), "subject": subject}, (answers + [NOBODY] * fine) * 2, again=True)), fine)

    def test_the_thing_itself_passes_without_what_was_added_to_it(self):
        chair, line = "a wooden chair with a high back, in a library", "They say the old library chair moves."
        for subject, shows, said, fine in (
                (chair, "a low-poly wooden chair", line, True), (chair, "a brown wooden table", line, False),
                ("a small silicon chip with wires", "a green computer chip with pins", "They copy the chip.", True),
                ("a small silicon chip with wires", "a stack of colored shapes", "They copy the chip.", False),
                ("a chair with a broken leg", "a wooden chair", "My chair fell over.", False),            # what happened to it
                ("a chair with a high back", "a wooden chair", "Its back is so high!", False),            # the sentence's own part
                ("a red ball", "a blue ball", "I lost my ball.", False), ("a red ball", "a big ball", "The red ball!", False),
                ("a dog with no tail", "a brown dog", "My dog is odd.", False), ("a car with a flat tire", "a car", "It stopped.", False),
                ("a cat asleep on a sofa", "a cat sitting on a sofa", "My cat naps.", False), ("a house on fire", "a red house", "It went up.", False)):
            with self.subTest(subject=subject, shows=shows):
                answers = [{**BLIND, "shows": shows}, SMALL, {"shows": shows}, {"verdict": "different", "missing": "x"}]
                self.assertIs(bool(self.draw({**pic(), "subject": subject}, (answers + [NOBODY] * fine) * 2, line=said, again=True)), fine)
                self.assertIs(visuals._only_details(subject, shows, f"{shows}. {shows}", said), fine)      # (a wrong yes ran out of answers above)

    def test_an_animal_without_a_name_is_nobody_known(self):
        """One text model's answer for an elephant, a plant and the moon: no drawing of them was ever used."""
        for said, fine in (({"names": "", "what": "animal"}, True), ({"names": "", "what": "person"}, False),
                           ({"names": "Dumbo", "what": "animal"}, False), ({"names": "", "what": ""}, False),
                           ({"names": "", "what": None}, False), ({"what": "animal"}, False)):
            with self.subTest(said):
                self.assertIs(bool(self.draw(answers=[BLIND, SMALL, MORE, SAME, said] * 2, again=True)), fine)

    def test_a_crowd_may_repeat(self):
        self.assertTrue(self.draw({**pic(), "subject": "a crowd of people"}, [{**BLIND, "copies": 9}, SMALL, MORE, SAME, NOBODY]))

    def test_nobody_looked(self):
        for answers in ([OSError("off")], [BLIND, OSError("off")], [BLIND, SMALL, TimeoutError()]):
            self.draws.reset_mock()
            visuals.MAKING["off"] = ""
            self.assertIsNone(self.draw(answers=answers))
            self.assertEqual(self.draws.call_count, 1)
            self.assertIsNone(self.draw())                                             # no more drawings for nothing
            self.assertEqual(self.draws.call_count, 1)
        visuals.MAKING["off"] = ""
        for odd in ([{}], [{**BLIND, "broken": "no"}], [BLIND, {"readable": True}], [BLIND, SMALL, {}], [BLIND, SMALL, MORE, {}]):
            self.assertIsNone(self.draw(answers=odd))
        self.assertEqual(self.index(), {})                                             # NOT remembered

    def test_half_an_answer_is_not_used_nor_remembered(self):
        def less(answer, key):
            return {k: v for k, v in answer.items() if k != key}
        for odd in ([less(BLIND, "writing")], [{**BLIND, "writing": False}], [BLIND, less(SMALL, "stray")],
                    [BLIND, {**SMALL, "stray": ["a cup"]}], [BLIND, SMALL, MORE, {"verdict": "maybe"}], [BLIND, SMALL, MORE, SAME, {"what": "a man"}], [less(BLIND, "known")]):
            with self.subTest(odd):
                self.assertIsNone(self.draw(answers=odd + GOOD[len(odd):] + GOOD))     # (good ones after it)
        self.assertEqual(self.index(), {})

    def test_harmless_answers_are_no_flaw(self):
        answers = [[{**BLIND, "writing": w}, SMALL, MORE, SAME, NOBODY] for w in (
            "N/A", "n/a", "none visible", "no letters", "No.", "no", "None", "There is no text in the picture", None, "NO TEXT")]
        answers += [[BLIND, {**SMALL, "stray": s}, MORE, SAME, NOBODY] for s in (
            "N/A", "there is nothing", "none visible", "the volcano", "Volcano", None, "nothing else",
            "no stray elements", "nothing stray", "nothing unrelated", "None of it", "NO", "volcanoes")]
        for a in answers + [[BLIND, SMALL, MORE, {"verdict": " Same"}, {"what": "None"}], [{**BLIND, "known": "Volcano"}, SMALL, MORE, SAME, NOBODY],
                              [{**BLIND, "known": "Austrian flag"}, NOBODY, SMALL, MORE, SAME, NOBODY]]:
            with self.subTest(a):
                self.assertTrue(self.draw(answers=a, again=True))

    def test_writing_and_strays_are_still_flaws(self):
        def wrong(*answers):
            self.asks.side_effect = answers
            return visuals._check("x.png", "a volcano", LINE, self.cfg["ollama"])[0]
        for w in ("NO", "the word NO", 'a sign with "no"', "A", "TEXT", "no parking", "THE END"):
            with self.subTest(w):
                self.assertEqual(wrong({**BLIND, "writing": w}), visuals.WP.LETTERS)
        for s in ("a cup", "letters", "a volcano and a boat", "text"):
            with self.subTest(s):
                self.assertEqual(wrong(BLIND, {**SMALL, "stray": s}), visuals.STRAY)

    def test_an_order_for_somebody_known_is_drawn_once(self):
        self.assertIsNone(self.draw(answers=[BLIND, SMALL, MORE, SAME, {"names": "quentin tarantino", "what": "person"}]))
        self.assertEqual(self.draws.call_count, 1)
        self.assertIn(visuals.NAMED, self.logged[-1])
        self.assertIsNone(self.draw())                                                 # remembered
        self.assertEqual(self.draws.call_count, 1)

    def test_a_refusal_blocks_only_its_own_line(self):
        self.assertIsNone(self.draw(answers=OTHER * 2))
        self.assertIsNone(self.draw(line="the volcano never  sleeps"))                 # the same line
        self.assertEqual(self.draws.call_count, 2)
        other = "A volcano is a hole in the ground."
        file = self.draw(answers=GOOD, line=other)
        self.assertTrue(file)
        self.assertIsNone(self.draw())                                                 # refused for this one all the same
        self.assertEqual(self.draw(line=other), file)
        mine = self.draw(answers=GOOD, again=True)                                     # until Change finds one
        self.assertEqual(self.draw(), mine)

    def test_an_empty_file_and_an_odd_index(self):
        file = self.draw(answers=GOOD)
        (self.root / file).write_bytes(PNG[:-4])                              # half of one: Blender couldn't show it
        self.assertFalse(visuals._there(file))
        (self.root / file).write_bytes(b"")
        self.assertNotEqual(self.draw(answers=GOOD), file)
        key = next(iter(self.index()))
        for odd in ([], None, "x", {key: None}, {key: ["a"]}):
            with self.subTest(odd):
                visuals.S.write_json(visuals.INDEX, odd)
                self.assertTrue(self.draw(answers=GOOD))
                self.assertTrue(self.index()[key]["file"])

    def test_cut_cannot_start(self):
        self.cuts.side_effect = OSError("blocked")
        icon = pic("icon")
        self.assertTrue(self.draw(icon, GOOD, (1, 1)))
        self.assertEqual((icon["kind"], visuals.MAKING["off"]), ("picture", ""))

    def test_repeated_singular_things(self):
        for subject in ("a bus", "a cactus", "a virus", "an octopus", "a glass", "an iris", "a tennis racket"):
            self.assertFalse(visuals.CROWD.search(subject), subject)
        for subject in ("cats", "a bowl of cherries", "two dice", "buses", "skis", "yellow taxis", "menus"):
            self.assertTrue(visuals.CROWD.search(subject), subject)

    def test_words_and_numbers_are_never_drawn(self):
        for subject in ("a sign that says open", "the number 42", "the number seven", "the word love", "a page of text",
                        "the letter q", "42", "a door with 42", "candles spelling love", "stones that spell out help",
                        "a birthday cake with a 7 on it", "a 7 on balloons", "a woman in a size 8 dress", "a 50% sale tag",
                        "a sign that spells danger", "letters that spell love"):
            with self.subTest(subject):
                self.assertIsNone(self.draw({**pic(), "subject": subject}))
        for subject in ("a love letter", "a number of birds", "a 3d printer", "a stop sign", "a man reading a book",
                        "a witch casting a spell", "a magic spell book", "2 pills", "3 small boats", "1,000 birds"):
            self.assertTrue(visuals._subject_ok(subject, LINE), subject)
        self.draws.assert_not_called()

    def test_icon_is_cut_out(self):
        icon = pic("icon")
        file = self.draw(icon, GOOD, (1, 1))
        self.assertEqual(((self.root / file).read_bytes(), icon["kind"]), (CUT_PNG, "icon"))
        self.assertIn("magenta", self.draws.call_args.args[1])
        self.assertEqual(self.cuts.call_args.args[2], 256)

    def test_icon_becomes_a_picture(self):
        self.cuts.side_effect = None
        self.cuts.return_value = None
        icon = pic("icon")
        self.assertTrue(self.draw(icon, GOOD, (1, 1)))                                 # no clean cut
        self.assertEqual((icon["kind"], self.draws.call_count), ("picture", 2))
        self.assertNotIn("magenta", self.draws.call_args.args[1])
        self.draw(icon := pic("icon"), (), (1, 1))                                     # from the index: the same
        self.assertEqual(icon["kind"], "picture")
        self.patch(comfy, "VENV_PY", self.root / "none")
        self.draws.reset_mock()
        self.assertTrue(self.draw(icon := {**pic("icon"), "subject": "lava"}, GOOD, (1, 1)))
        self.assertEqual((icon["kind"], self.draws.call_count), ("picture", 1))

    def test_a_rude_icon_gets_a_face_round_it(self):
        icon = {**pic("icon"), "subject": "a big nose"}
        self.assertTrue(self.draw(icon, [{**BLIND, "rude": True}] + GOOD, (1, 1)))
        self.assertEqual(icon["kind"], "picture")
        self.assertIn("smiling face", self.draws.call_args.args[1])
        rocket = {**pic("icon"), "subject": "a rocket"}                                # no face on that
        self.assertTrue(self.draw(rocket, [{**BLIND, "rude": True}] + GOOD, (1, 1)))
        self.assertEqual(rocket["kind"], "icon")
        self.assertNotIn("face", self.draws.call_args.args[1])
        self.assertIn("a rocket, seen from above", self.draws.call_args.args[1])
        self.draw(icon, [{**BLIND, "rude": True}] + GOOD, (1, 1), again=True)
        self.assertNotIn("magenta", self.draws.call_args.args[1])

    def test_marker_and_chalk(self):
        marker = pic("icon")
        self.draw(marker, GOOD, (2, 1), "marker")
        self.assertIn("felt-tip", self.draws.call_args.args[1])
        self.assertEqual(marker["kind"], "icon")
        self.draw(pic(), GOOD, (2, 1), "marker")                                       # taped up: an illustration
        self.assertNotIn("felt-tip", self.draws.call_args.args[1])
        for kind in ("icon", "picture"):
            self.draw(pic(kind), GOOD, (2, 1), "chalk")
            self.assertIn("chalk", self.draws.call_args.args[1])
        self.cuts.assert_not_called()

    def test_size(self):
        for shape in ((1, 1), (4, 3), (2.4, 1.2), (3.8, 1.6), (0.9, 1.6), (3.7, 2.08), (6, 1)):
            with self.subTest(shape):
                w, h = visuals._size(shape)
                self.assertEqual((w % 64, h % 64), (0, 0))
                self.assertLessEqual(abs(w / h / (shape[0] / shape[1]) - 1), 0.05)
                self.assertTrue(300_000 < w * h <= 1024 ** 2)

    def test_off(self):
        self.cfg["comfy"]["mode"] = "off"
        self.assertIsNone(self.draw())
        self.cfg["comfy"]["mode"] = "auto"
        propgen.MAKING["repeat"] = True                                                # --no-render, --redo-shots...
        self.assertIsNone(self.draw())
        propgen.MAKING.clear()
        visuals.os.environ["STUDIO_PREVIEW"] = "1"
        self.assertIsNone(self.draw())
        self.status.assert_not_called()
        del visuals.os.environ["STUDIO_PREVIEW"]
        file = self.draw(answers=GOOD)
        visuals.os.environ["STUDIO_PREVIEW"] = "1"
        self.assertEqual(self.draw(), file)                                            # what exists is shown

    def test_names_are_never_drawn(self):
        self.assertIsNone(self.draw({**pic(), "subject": "super mario"}))
        self.assertIsNone(self.draw({**pic(), "subject": None}))
        self.draws.assert_not_called()

    def test_comfy_fails_twice_in_a_row(self):
        self.draws.side_effect = [RuntimeError("no"), PNG, TimeoutError("slow"), OSError("gone")]
        self.assertIsNone(self.draw())
        self.assertTrue(self.draw(answers=GOOD))                                       # one failure isn't remembered
        for subject in ("lava", "ash", "a rock"):
            self.assertIsNone(self.draw({**pic(), "subject": subject}))
        self.assertEqual(self.draws.call_count, 4)                                     # the last one wasn't tried
        self.assertEqual(len(self.index()), 1)

    def test_ten_minutes_a_render(self):
        visuals.MAKING["secs"] = 590.0
        self.draw(answers=GOOD)
        self.assertLessEqual(self.draws.call_args.kwargs["timeout"], 10)
        visuals.MAKING["secs"] = 600.0
        self.assertIsNone(self.draw({**pic(), "subject": "lava"}))
        self.assertEqual(self.draws.call_count, 1)

    def test_two_writers_keep_both(self):
        def other(*a, **k):                          # another process keeps one while this one is drawing
            visuals.S.write_json(visuals.INDEX, {"theirs": {"file": "assets/visuals/t.png"}})
            return PNG
        self.draws.side_effect = other
        self.assertTrue(self.draw(answers=GOOD))
        self.assertEqual(len(self.index()), 2)
        self.assertIn("theirs", self.index())

    def test_a_broken_index_is_never_overwritten(self):
        visuals.INDEX.parent.mkdir(parents=True)
        visuals.INDEX.write_text("{half", encoding="utf-8")
        self.assertTrue(self.draw(answers=GOOD))
        self.assertEqual(visuals.INDEX.read_text(encoding="utf-8"), "{half")


class Prepare(Studio):
    def run_it(self, *shots, answers=()):
        self.asks.side_effect = list(answers)
        ep = {"shots": list(shots)}
        visuals.prepare(ep, self.logged.append)
        return [s.get("visual") for s in ep["shots"]]

    def test_gets_its_file(self):
        number = {"kind": "number", "value": 4, "word": "four"}
        got = self.run_it({"line": "The volcano", "beat_group": 1, "visual": pic()}, {"line": "never sleeps.", "beat_group": 1},
                          {"line": "Four of them.", "visual": number}, answers=GOOD)
        self.assertTrue((self.root / got[0]["file"]).is_file())
        self.assertEqual(got[2], {"kind": "number", "value": 4, "word": "four"})
        self.assertIn(LINE, str(self.asks.call_args_list[1].args))                     # the whole sentence
        self.assertEqual(self.draws.call_args.kwargs["width"] * 3, self.draws.call_args.kwargs["height"] * 4)
        self.assertEqual(self.run_it({"line": LINE, "visual": got[0]}), [got[0]])      # it has one
        self.assertEqual(self.draws.call_count, 1)

    def test_comfy_off_gives_words(self):
        self.status.return_value = {"ok": False, "error": "not reachable"}
        got = self.run_it({"line": LINE, "visual": pic(side="left", cross=True, file="assets/visuals/gone.png")},
                          {"line": "The sea is calm.", "visual": {**pic("icon"), "subject": "a sea", "word": "sea"}},
                          {"line": "El volcán.", "line_src": LINE, "visual": pic()})
        self.assertEqual(got, [{"kind": "words", "word": "volcano", "text": "VOLCANO", "where": "auto", "side": "left",
                                "cross": True}, None, None])          # too short a word; an English word in another language
        self.assertTrue(any("not reachable" in x for x in self.logged))
        self.assertTrue(any("VOLCANO" in x for x in self.logged))

    def test_a_render_never_ends_over_a_picture(self):
        self.patch(visuals, "draw", mock.Mock(side_effect=SystemExit("x")))
        self.assertEqual(self.run_it({"line": LINE, "visual": pic()})[0]["kind"], "words")


class Cli(Studio):
    def run_it(self, answers):
        self.asks.side_effect = list(answers)
        f = self.root / "in.json"
        f.write_text(json.dumps({"visual": pic(), "line": LINE, "shape": [2, 1], "style": "chalk"}), encoding="utf-8-sig")
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            visuals.main(["draw", str(f)])
        return out.getvalue()

    def test_draw(self):
        out = self.run_it(GOOD)
        self.assertIn("PROGRESS ", out)
        got = json.loads(next(x for x in out.splitlines() if x.startswith("VISUAL="))[7:])
        self.assertTrue((self.root / got["file"]).is_file())
        self.assertIn("chalk", self.draws.call_args.args[1])
        self.run_it(GOOD)                                                              # Change = a new drawing
        self.assertEqual(self.draws.call_count, 2)
        with self.assertRaises(SystemExit):
            self.run_it(OTHER * 2)


    def test_odd_jobs_end_with_a_message(self):
        f = self.root / "in.json"
        for job in (None, [], {"visual": None, "line": LINE}, {"visual": pic()}, {"visual": pic("words"), "line": LINE}):
            with self.subTest(job), self.assertRaises(SystemExit) as end:
                f.write_text(json.dumps(job), encoding="utf-8")
                visuals.main(["draw", str(f)])
            self.assertIsInstance(end.exception.code, str)
        self.draws.assert_not_called()


class Poll(unittest.TestCase):
    """ComfyUI answers nobody while it loads a model."""

    def run_it(self, polls, timeout=300):
        clock = [0.0]

        def ask(url, path, payload=None, timeout=10):
            if path == "/prompt":
                return {"prompt_id": "p"}
            clock[0] += 30
            got = polls.pop(0) if polls else TimeoutError("timed out")
            if isinstance(got, Exception):
                raise got
            return got
        with mock.patch.object(comfy, "_json", ask), mock.patch.object(comfy, "_get", return_value=b"png"), \
                mock.patch.object(comfy.time, "sleep"), mock.patch.object(comfy.time, "time", lambda: clock[0]), \
                mock.patch.object(comfy, "cancel") as self.cancel:
            return comfy.txt2img("u", "x", "m", seed=1, timeout=timeout)

    def test_goes_on_until_the_limit(self):
        done = {"p": {"outputs": {"7": {"images": [{"filename": "a.png"}]}}}}
        self.assertEqual(self.run_it([TimeoutError(), urllib.error.URLError(TimeoutError()), {}, done]), b"png")
        self.cancel.assert_not_called()
        with self.assertRaises(TimeoutError):
            self.run_it([])
        self.cancel.assert_called_once()
        with self.assertRaises(urllib.error.URLError):           # gone, not busy
            self.run_it([urllib.error.URLError(ConnectionRefusedError())])


class Cut(unittest.TestCase):
    def test_cut_and_object_sprite(self):
        def ran(info):
            return mock.Mock(stdout=info if isinstance(info, str) else "x\n" + json.dumps(info), stderr="")
        for info, good in ((CUT, True), ({**CUT, "coverage": 0.9}, False), ({**CUT, "touches_edge": True}, False),
                           ({"error": "nothing left"}, False), ("", False)):
            with self.subTest(info), tempfile.TemporaryDirectory() as d, mock.patch.object(comfy, "VENV_PY", Path(d)), \
                    mock.patch.object(comfy.subprocess, "run", return_value=ran(info)) as run, \
                    mock.patch.object(comfy, "status", return_value=STATUS), \
                    mock.patch.object(comfy, "txt2img", return_value=b"png") as draw:
                quiet = lambda *a: None  # noqa: E731
                self.assertEqual(comfy.cut("a.png", "b.png", 64, quiet), CUT if good else None)
                self.assertEqual(run.call_args.args[0][2:], ["a.png", "b.png", "64"])
                self.assertEqual(comfy.object_sprite("mug", "red", Path(d) / "m.png", {}, log=quiet), CUT if good else None)
                self.assertEqual(draw.call_count, 1 if good else 4)
        with mock.patch.object(comfy, "VENV_PY", Path("none")):
            self.assertIsNone(comfy.cut("a.png", "b.png", 64, quiet))


class Picture(unittest.TestCase):
    def test_png_small_and_flattened(self):
        """What the check is shown: a cut-out on a plain ground (a see-through one came out black), small when asked."""
        import base64
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "a.png"
            subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "color=red@0.0:s=256x128,format=rgba",
                            "-frames:v", "1", str(f)], check=True)
            small = base64.b64decode(visuals._png(f, 128))
            self.assertEqual((small[16:24]), (128).to_bytes(4) + (64).to_bytes(4))
            px = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", "-", "-f", "rawvideo", "-pix_fmt", "rgba", "-"],
                                input=small, capture_output=True, check=True).stdout[:4]
            self.assertEqual(px[3], 255)
            self.assertGreater(min(px[:3]), 60)
            self.assertEqual(base64.b64decode(visuals._png(f))[16:24], (256).to_bytes(4) + (128).to_bytes(4))


if __name__ == "__main__":
    unittest.main()
