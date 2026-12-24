"""Made 3D models (model3d.py): blocky, looked at before they're used, and able to move. No ComfyUI, Blender or AI here.
python -m unittest discover tests"""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import imported  # noqa: E402
import model3d  # noqa: E402
import propgen  # noqa: E402
import run_episode  # noqa: E402
import settings  # noqa: E402

QUIET = {"log": lambda *a: None}


class Motion(unittest.TestCase):
    def test_by_name(self):
        for kind, want in {"pigeon": "flyer", "bat": "flyer", "butterfly": "flyer", "red_dragon": "flyer",
                           "goldfish": "swimmer", "whale": "swimmer", "dog": "", "toaster": "", "bird_house": "",
                           "butterflies": "flyer", "penguin": "", "ostrich": "", "emu": "",
                           "kiwi": "",
                           "chicken_nugget": "", "baseball_bat": "", "rubber_duck": "", "shrimp": ""}.items():
            self.assertEqual(model3d.motion(kind), want, kind)

    def test_the_description_counts_too(self):
        self.assertEqual(model3d.motion("fish", "grilled fish on a plate"), "")
        self.assertEqual(model3d.motion("bat", "a wooden baseball bat"), "")
        self.assertFalse(model3d.flies("bat", "a wooden baseball bat flying through the air", ["fly_by"]))
        self.assertTrue(model3d.flies("pigeon", "a pigeon flying over a wooden fence"))      # the fence is wooden

    def test_the_flying_version_only_when_it_flies(self):
        self.assertTrue(model3d.flies("pigeon", "", ["fly_by"]))
        self.assertTrue(model3d.flies("pigeon", "a pigeon flying over the town", ["appear"]))
        self.assertFalse(model3d.flies("pigeon", "a grey pigeon", ["appear"]))
        self.assertFalse(model3d.flies("toaster", "a flying toaster", ["fly_by"]))


class Faces(unittest.TestCase):
    def faces(self, saved):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "settings.json"
            f.write_text(json.dumps({"model3d": saved}), encoding="utf-8")
            with mock.patch.object(settings, "SETTINGS_FILE", f):
                return settings.load_settings()["model3d"]["faces"]

    def test_the_old_default_counts_as_the_new_one(self):
        self.assertEqual(self.faces({"on": True, "faces": 3000}), 500)
        self.assertEqual(self.faces({"on": True, "faces": 6000}), 6000)
        self.assertEqual(self.faces({"on": True, "faces": 3000, "faces_v": 2}), 3000)     # picked since then


class Make(unittest.TestCase):
    """model3d.make with everything that needs ComfyUI, Blender or an AI replaced; verdicts = what each look says."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for p in (mock.patch.object(imported, "LIB", Path(tmp.name)),
                  mock.patch.object(propgen, "MAKING", {"refused": 0, "secs": 0.0, "off": ""})):
            p.start()
            self.addCleanup(p.stop)

    def make(self, verdicts, kind="lamp", how=None, moves="", looks=True, run=None, add=None):
        self.prompts = []
        S = {"model3d": {"on": True, "faces": 500}, "comfy": {"mode": "auto"}, "ollama": {}}

        def txt2img(url, prompt, *a, seed=None, **k):
            self.prompts.append((prompt, seed))
            return b"png"
        with mock.patch.object(model3d, "ready", return_value=("u", "")), \
                mock.patch.object(model3d.comfy, "status", return_value={"ok": True, "models": [{"name": "z"}]}), \
                mock.patch.object(model3d.comfy, "txt2img", txt2img), \
                mock.patch.object(model3d, "run", side_effect=run) as self.run3d, \
                mock.patch.object(model3d, "can_look", return_value=looks), \
                mock.patch.object(model3d, "blocky", return_value=moves), \
                mock.patch.object(model3d, "judge", side_effect=[(v, "a big shade") for v in verdicts]), \
                mock.patch.object(settings, "load_settings", return_value=S), \
                mock.patch.object(propgen, "_preview", return_value=False), \
                mock.patch.object(propgen, "_save"), \
                mock.patch.object(propgen, "library", return_value={"lamp": {"kind": "lamp", "parts": [1]}}), \
                mock.patch.object(propgen, "imported_def", return_value=None), \
                mock.patch.object(imported, "packs", return_value=[{"id": "made_3d", "models": []}]), \
                mock.patch.object(imported, "match_model", return_value={"name": kind, "pack": "", "height": 1}), \
                mock.patch.object(imported, "model_def", return_value={"name": kind, "pack": "", "height": 1}), \
                mock.patch.object(imported, "add_made", side_effect=add,
                                  return_value={"id": "m1", "checked": verdicts and verdicts[-1]}) as add:
            got = (how or (lambda: propgen.made_3d(kind, "", S["comfy"], **QUIET)))()
        return got, add

    def test_not_recognised_twice_is_not_added(self):
        got, add = self.make([False, False])
        self.assertIsNone(got)
        add.assert_not_called()

    def test_the_second_drawing_is_another_one_and_is_added_once(self):
        _, add = self.make([False, True])
        add.assert_called_once()
        self.assertTrue(add.call_args.kwargs["checked"])
        (first, seed1), (second, seed2) = self.prompts
        self.assertNotEqual(seed1, seed2)
        self.assertNotIn("a big shade", first)
        self.assertIn("a big shade", second)

    def test_nobody_could_look(self):
        _, add = self.make([None])
        add.assert_not_called()
        got, add = self.make([None], how=lambda: propgen.make_real("lamp", **QUIET))      # your own button
        self.assertTrue(got)
        add.assert_called_once()

    def test_the_button_drops_a_failed_one_too(self):
        got, add = self.make([False, False], how=lambda: propgen.make_real("lamp", **QUIET))
        self.assertFalse(got)
        add.assert_not_called()

    def test_nothing_that_goes_wrong_ends_the_render(self):
        for bad in (SystemExit("Blender couldn't measure"), OSError("disk full"), imported.IndexBroken("x")):
            self.assertIsNone(self.make([True], add=bad)[0])

    def test_a_refused_name_is_remembered_until_you_ask(self):
        self.make([False, False])
        self.assertIn("lamp", propgen.refused())
        got, _ = self.make([])                                   # no picture is drawn for it again
        self.assertEqual((got, self.prompts), (None, []))
        got, _ = self.make([True], how=lambda: propgen.make_real("lamp", **QUIET))
        self.assertTrue(got)
        self.assertNotIn("lamp", propgen.refused())

    def test_two_refusals_are_enough_for_one_render(self):
        for kind in ("lamp", "vase"):
            self.make([False, False], kind)
        self.make([], "pigeon")
        self.assertEqual(self.prompts, [])

    def test_a_hanging_comfyui_costs_one_timeout(self):
        self.make([], run=TimeoutError("TRELLIS 2 took too long"))
        self.assertEqual(self.run3d.call_count, 1)
        self.assertEqual(propgen.refused(), {})                  # its fault, not the lamp's
        self.make([], "pigeon")
        self.assertEqual(self.prompts, [])

    def test_one_slow_drawing_is_not_the_end(self):
        slow = model3d.SlowDrawing("ComfyUI took too long")
        self.make([], run=slow)
        self.assertTrue(self.make([True], "pigeon")[0])
        self.make([], "vase", run=slow)
        self.make([], "cup")
        self.assertEqual(self.prompts, [])

    def test_nothing_is_drawn_when_nobody_can_look(self):
        self.make([], looks=False)
        self.assertEqual(self.prompts, [])
        self.assertTrue(self.make([None], looks=False, how=lambda: propgen.make_real("lamp", **QUIET))[0])

    def test_without_the_blocky_step_the_plain_model_is_marked(self):
        _, add = self.make([True], moves=None)
        self.assertEqual(self.run3d.call_args.kwargs["faces"], model3d.PLAIN)
        self.assertTrue(add.call_args.kwargs["plain"])

    def test_flying_version_is_its_own_record(self):
        fly = lambda: propgen.flying_def("pigeon", "", {"mode": "auto"}, **QUIET)      # noqa: E731
        got, add = self.make([True], "pigeon", fly, moves="flyer")
        self.assertEqual(add.call_args.args[0], "flying_pigeon")
        self.assertIn("wings stretched", self.prompts[0][0])
        self.assertTrue(got["made_3d"])
        got, add = self.make([True], "pigeon", fly, moves="")         # no wings to beat: not used
        self.assertIsNone(got)
        self.make([True], "pigeon")                                   # a standing bird keeps its wings folded
        self.assertNotIn("wings stretched", self.prompts[0][0])


class Judge(unittest.TestCase):
    def judge(self, answers):
        asked = []

        def chat(url, model, system, user, *a, **k):
            asked.append(user)
            return answers[len(asked) - 1]
        with tempfile.TemporaryDirectory() as tmp, mock.patch("llm.chat_json", chat), \
                mock.patch.object(model3d, "_blender", lambda s, i, out: (out / "x.look.png").write_bytes(b"p")):
            return model3d.judge(Path(tmp) / "x.glb", "garage_door_opener", {"url": "u", "model": "m"}, **QUIET), asked

    def test_blind_then_compared(self):
        got, asked = self.judge([{"thing": "a box"}, {"verdict": "different", "show": "two buttons"}])
        self.assertEqual(got, (False, "two buttons"))
        self.assertNotIn("garage", asked[0])
        self.assertIn("garage door opener", asked[1])
        self.assertTrue(self.judge([{"thing": "a remote"}, {"verdict": "same"}])[0][0])

    def test_an_answer_that_names_nothing_is_refused(self):
        same = {"verdict": "same", "show": "a button"}
        for saw, fine in (("a toy or game piece", False), ("a toy snail", True)):
            self.assertIs(self.judge([{"thing": saw, "readable": "clear"}, same])[0][0], fine, saw)

    def test_a_shapeless_lump_is_refused_whatever_the_names_say(self):
        seen = {"thing": "a remote", "or": ["a box"], "readable": "shapeless"}
        self.assertIs(self.judge([seen, {"verdict": "same"}])[0][0], False)

    def test_other_guesses_count_only_when_it_is_clear(self):
        seen = {"thing": "a box", "or": ["a remote"], "readable": "clear"}
        got, asked = self.judge([seen, {"verdict": "different"}, {"verdict": "same"}])
        self.assertTrue(got[0])
        self.assertNotIn("a remote", asked[1])
        got, asked = self.judge([dict(seen, readable="shapeless"), {"verdict": "different"}])
        self.assertEqual((got[0], len(asked)), (False, 2))

    def test_no_answer_is_no_verdict(self):
        self.assertIsNone(self.judge([{}])[0][0])


class Cast(unittest.TestCase):
    """resolve_cast asks for the flying version only for a thing that flies; your imported models stay as they are."""

    def cast(self, *verbs, real=None, name="pigeon", is_real=True):
        self.ep = {"set": "park", "cast": {name: {"type": "thing", "looks": f"a grey {name}"}},
                   "shots": [{"line": "", "events": [{"who": name, "do": v}]} for v in verbs]}
        with mock.patch.object(propgen, "flying_def", return_value={"name": "flying pigeon"}) as fly, \
                mock.patch.object(propgen, "imported_def", return_value=real), \
                mock.patch.object(propgen, "is_real", return_value=is_real), \
                mock.patch.object(propgen, "design", return_value={"name": "standing"}):
            run_episode.resolve_cast(self.ep, {"comfy": {"mode": "auto"}, "ollama": {}}, **QUIET)
        return self.ep["cast"][name]["def"].get("name"), fly.called

    def test_flying_version(self):
        self.assertEqual(self.cast("fly_by"), ("flying pigeon", True))
        self.assertEqual(self.cast("appear"), ("standing", False))
        pack = {"name": "Pigeon", "model": {"id": "birds_pigeon_1"}}
        self.assertEqual(self.cast("fly_by", real=pack), ("Pigeon", False))
        self.assertEqual(self.cast("fly_by", real=dict(pack, model={"id": "made_3d_pigeon_1"}))[0], "flying pigeon")

    def test_no_flying_flock_or_franchise(self):
        self.assertFalse(self.cast("fly_by", name="flock_of_birds")[1])
        self.assertFalse(self.cast("fly_by", name="charizard_dragon", is_real=False)[1])

    def test_it_stands_flies_and_stands_again(self):
        self.assertEqual(self.cast("appear", "fly_by", "appear"), ("standing", True))
        self.assertEqual(self.ep["cast"]["pigeon_flying"]["def"]["name"], "flying pigeon")
        ev = [[(e["who"], e["do"]) for e in s["events"]] for s in self.ep["shots"]]
        self.assertEqual(ev, [[("pigeon", "appear")], [("pigeon", "vanish"), ("pigeon_flying", "fly_by")],
                              [("pigeon", "appear")]])

    def test_a_bird_that_flies_by_first_only_stands_where_it_lands(self):
        """Anything but an arrival as the standing one's first event = "already there": beside her from frame 1."""
        fly, there = ("pigeon_flying", "fly_by"), ("pigeon", "appear")
        for verbs, want in ((("fly_by", "appear"), [fly, there]),
                            (("fly_by", "vanish", "appear"), [fly, there]),
                            (("fly_by", "bounce"), [fly, there, ("pigeon", "bounce")]),
                            (("fly_by", "appear", "fly_by"), [fly, there, ("pigeon", "vanish"), fly])):
            self.cast(*verbs)
            self.assertEqual([(e["who"], e["do"]) for s in self.ep["shots"] for e in s["events"]], want)
        ep = {"cast": {}, "shots": [{"events": [{"who": "pigeon", "do": "fly_by"}]}]}
        run_episode.flying_copy(ep, "pigeon", {"start": "center"}, {})         # it stood there from the start
        self.assertEqual([e["do"] for e in ep["shots"][0]["events"]], ["vanish", "fly_by"])


class SamePicture(unittest.TestCase):
    def test_passes_over_a_finished_render_make_no_new_models(self):
        """They're processes of their own: a new model would be in the redone shots only."""
        class Stop(Exception):
            pass
        with tempfile.TemporaryDirectory() as tmp:
            ep = Path(tmp) / "x.json"
            ep.write_text("{}", encoding="utf-8")
            for more, off in (([], False), (["--redo-shots", "1:medium"], True), (["--no-keyword"], True),
                              (["--no-render"], True)):
                with mock.patch.dict(propgen.MAKING, {"off": ""}), mock.patch("sfx.generate_builtin"), \
                        mock.patch.object(run_episode, "tool", side_effect=["ffmpeg", Stop]), \
                        mock.patch("sys.argv", ["run_episode.py", str(ep), *more]):
                    self.assertRaises(Stop, run_episode.main)
                    self.assertEqual(bool(propgen.MAKING["off"]), off, more)


class OneBird(unittest.TestCase):
    """The bird in the air is the bird on the ground: a golden one flew past a grey one in production."""

    def fly(self, like=None, **stand):
        recs = [{"id": "s", "name": "pigeon", "status": "ok", "file": "stand.glb", "motion": "", **stand},
                {"id": "f", "name": "flying pigeon", "status": "ok", "file": "fly.glb", "motion": "flyer"}]
        with mock.patch.object(imported, "packs", return_value=[{"id": imported.MADE_PACK, "models": recs}]), \
                mock.patch.object(imported, "model_def", side_effect=lambda i, *a: {"model": {"id": i}}), \
                mock.patch.object(propgen, "_real_size", side_effect=lambda d, *a: d):
            return propgen.flying_def("pigeon", "", None, like=like, **QUIET)

    def test_it_takes_the_standing_ones_colours(self):
        self.assertEqual(self.fly({"model": {"id": "s"}})["colours_of"], "stand.glb")
        self.assertEqual(self.fly()["colours_of"], "stand.glb")      # only flying here, standing in another video

    def test_never_beside_another_looking_bird(self):
        self.assertIsNone(self.fly({"kind": "pigeon", "parts": [1]}))        # the standing one is simple shapes
        self.assertIsNone(self.fly({"model": {"id": "s"}}, plain=True))      # ... or has no flat colours to take
        self.assertNotIn("colours_of", self.fly(plain=True))

    def test_colours_go_to_the_same_part_of_the_other_bird(self):
        grey, light, pink, black = (.5, .52, .58), (.8, .8, .82), (.9, .5, .5), (.05, .05, .05)
        theirs = [(grey, .5), (light, .4), (pink, .06), (black, .04)]
        gold, pale = (.85, .6, .4), (1, .85, .5)            # gold is near the pink beak, but a body is never beak-coloured
        mine = [(gold, .5), (pale, .4), ((.88, .55, .5), .06), ((.2, .18, .1), .04), ((.75, .45, .3), .05)]
        self.assertEqual(model3d.like_colours(mine, theirs), [grey, light, pink, black, grey])


class Drawing(unittest.TestCase):
    def prompt(self, name, looks):
        with mock.patch.object(model3d.comfy, "status", return_value={"ok": True, "models": [{"name": "z"}]}), \
                mock.patch.object(model3d.comfy, "txt2img", side_effect=lambda u, p, *a, **k: p):
            return model3d.draw("u", name, looks, {})

    def test_natural_colours_unless_the_looks_name_one(self):
        self.assertIn("real-life colors of a pigeon", self.prompt("pigeon", "pigeon"))
        self.assertIn("colors named", self.prompt("rooster", "a rooster with a red comb"))
        self.assertIn("everything else", self.prompt("rooster", "a rooster with a red comb"))
        for name, looks in (("pigeon", "a purple pigeon"), ("purple_pigeon", ""), ("pigeon", "a purple fluffy pigeon")):
            self.assertIn("entirely purple from head to toe", self.prompt(name, looks))
        self.assertIn("in the colors named, everything else", self.prompt("rooster", "a white rooster"))
        self.assertIn("real-life", self.prompt("pigeon", "a purple pigeon with orange feet"))
        self.assertNotIn("toe", self.prompt("toaster", "a pink toaster"))
        self.assertIn("real-life", self.prompt("traffic_light", "a traffic light"))

    def test_a_colour_in_an_animals_name_is_no_order(self):
        for name, looks in (("blue_whale", ""), ("whale", "a giant blue whale"), ("red_panda", "a red panda"),
                            ("blue_jay", ""), ("black_widow", "a spider"), ("great_white_shark", "")):
            p = self.prompt(name, looks)
            self.assertIn("in the most typical", p)
            self.assertNotIn("colors named", p)
            self.assertNotIn("entirely", p)
        self.assertIn("entirely purple from head to toe", self.prompt("fox", "a purple red fox"))
        self.assertIn("colors of a black bear", self.prompt("bear", "a black bear"))
        for name in ("pink_whale", "blue_fish", "purple_snake"):
            p = self.prompt(name, "")
            self.assertIn("entirely", p)
            self.assertNotIn("feet", p)                             # nothing to put them on

    def test_the_card_is_freed_only_on_this_pc(self):
        calls = []

        def req(url, path, payload=None, timeout=0):
            calls.append((path, payload))
            return {"models": [{"name": "gemma"}]}
        with mock.patch("llm._req", req):
            model3d.free_card({"url": "http://10.0.0.9:11434"})
            self.assertEqual(calls, [])
            model3d.free_card({"url": "http://127.0.0.1:11434"})
        self.assertEqual(calls[1], ("/api/generate", {"model": "gemma", "keep_alive": 0}))


class FromAScript(unittest.TestCase):
    def test_it_comes_back_after_flying_past(self):
        import autodirect
        got = autodirect.direct("[+pigeon appear object] This pigeon owes me money.\nLook at this pigeon.\n"
                                "[+pigeon fly_by] Hey! The pigeon is flying away!\n"
                                "[+pigeon appear object] Oh. The pigeon came back for more bread.", "park", simple=True)
        self.assertEqual([e["do"] for s in got["shots"] for e in s.get("events") or []], ["appear", "fly_by", "appear"])

    def test_people_are_unchanged(self):
        from direct_places import tidy_events
        shots = [{"events": [{"who": "mom", "do": d}]} for d in ("enter", "fly_by", "enter")]
        tidy_events(shots, {"mom": {"type": "person"}})
        self.assertEqual([len(s.get("events") or []) for s in shots], [1, 1, 0])


class AskedAgain(unittest.TestCase):
    """Shapes made because 3D couldn't be made just then are no life sentence: two later videos ask for 3D again."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.made = None                                            # what made_3d answers
        raw = {"parts": [{"shape": "box", "pos": [0, 0, z], "size": [.3, .3, .3]} for z in (.15, .45)]}
        for p in (mock.patch.object(imported, "LIB", Path(tmp.name)),
                  mock.patch.object(propgen, "LIB", Path(tmp.name) / "p"),
                  mock.patch.object(propgen, "MAKING", {"refused": 0, "secs": 0.0, "off": ""}),
                  mock.patch.object(propgen, "_make_3d_on", side_effect=lambda c: bool(c)),
                  mock.patch.object(propgen, "_preview", return_value=False),
                  mock.patch.object(propgen, "_prop_check_on", return_value=False),
                  mock.patch.object(propgen, "is_real", return_value=True),
                  mock.patch.object(propgen, "imported_def", return_value=None),
                  mock.patch.object(propgen, "stock_for", return_value=None), mock.patch.object(propgen, "real_size"),
                  mock.patch.object(propgen, "design_call", side_effect=lambda *a, **k: raw),
                  mock.patch.object(model3d, "ready", return_value=("u", "")),
                  mock.patch.object(model3d, "can_look", return_value=True),
                  mock.patch.object(imported, "model_def", side_effect=lambda i, *a: {"model": {"id": i}, "height": 1})):
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch.object(propgen, "made_3d", side_effect=lambda *a, **k: self.made)
        self.ask = p.start()
        self.addCleanup(p.stop)

    def video(self, cfg=True, **lib):
        """One render that needs the thing; lib = changes made to the library's prop before it."""
        if lib:
            propgen._save({**self.prop(), **lib})
        n = self.ask.call_count
        got = propgen.design("widget_lamp", "a lamp", ollama={"url": "u", "model": "m"}, comfy_cfg=cfg, **QUIET)
        return got, self.ask.call_count - n

    def prop(self):
        return propgen.library()["widget_lamp"]

    def left(self):
        return propgen._notes("want_3d.json").get("widget_lamp")

    def meanwhile(self, change):
        """The next video makes a model, and the library's prop is changed while it's being made."""
        def make(*a, **k):
            change()
            return {"model": {"id": "made_3d_x"}}
        self.ask.side_effect = make
        return self.video()[0]

    def test_two_more_tries_then_the_shapes_stay(self):
        self.assertEqual((self.video()[1], self.left()), (1, 2))
        self.assertEqual([self.video()[1] for _ in range(4)], [1, 1, 0, 0])

    def test_once_it_works_the_shapes_stay_behind_it(self):
        self.video()
        self.made = {"model": {"id": "made_3d_x"}}
        got, _ = self.video()
        d = self.prop()
        self.assertEqual((got["model"]["id"], d["made"]["id"]), ("made_3d_x", "made_3d_x"))
        self.assertTrue(d["parts"])
        self.assertIsNone(self.left())

    def test_never_flagged(self):
        self.video(cfg=None)                                        # 3D is off
        self.assertIsNone(self.left())
        self.assertEqual(self.video()[1], 0)                        # ... and a prop that exists already isn't asked for
        self.ask.side_effect = lambda k, *a, **kw: propgen._refuse(k)
        (propgen.LIB / "widget_lamp.json").unlink()
        self.video()
        self.assertIsNone(self.left())                    # refused: Assets -> Props has the button

    def test_a_refusal_on_a_later_try_ends_it(self):
        self.video()
        self.ask.side_effect = lambda k, *a, **kw: propgen._refuse(k)
        self.video()
        self.assertIsNone(self.left())

    def test_what_uses_up_no_try(self):
        self.video()
        with mock.patch.object(propgen, "_preview", return_value=True):
            self.assertEqual(self.video()[1], 0)
        with mock.patch.dict(propgen.MAKING, {"off": "this pass only repeats a finished render"}):
            self.assertEqual(self.video()[1], 0)                    # also an exhausted cap
        with mock.patch.dict(propgen.MAKING, {"tried": {"widget_lamp"}}):
            self.assertEqual(self.video()[1], 0)                    # once a render
        with mock.patch.object(model3d, "ready", return_value=(None, "ComfyUI isn't running")):
            self.assertEqual(self.video()[1], 0)
        propgen.MAKING.pop("looks", None)
        with mock.patch.object(model3d, "can_look", return_value=False), \
                mock.patch.dict(propgen.MAKING, {}):
            self.assertEqual(self.video()[1], 0)                    # nobody could check it
        self.assertEqual(self.left(), 2)

    def test_your_choice_is_never_replaced(self):
        self.video()
        for yours in ({"verified": True}, {"form": "3d"}, {"form": "sprite"}, {"made": {"id": "gone"}}):
            with mock.patch.object(propgen, "made_def", return_value=None), self.subTest(yours):
                self.assertEqual(self.video(**{"verified": None, "form": None, "made": None, **yours})[1], 0)

    def test_use_the_shapes_again_is_a_choice(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web"))
        import assets_web
        self.video()
        propgen._save({**self.prop(), "made": {"id": "made_3d_x"}})
        h = mock.Mock(**{"body_json.return_value": {"form": "shapes"}})
        assets_web.assets_api(h, "PUT", "props", ["widget_lamp"])
        self.assertNotIn("made", self.prop())
        self.assertEqual(self.video()[1], 0)

    def test_what_you_did_meanwhile_stays(self):
        self.video()
        self.meanwhile(lambda: propgen._save({**self.prop(), "height": 1.23}))
        self.assertEqual((self.prop()["height"], self.prop()["made"]["id"]), (1.23, "made_3d_x"))

    def test_a_choice_made_meanwhile_wins(self):
        for yours in ({"verified": True}, {"form": "sprite"}, {"made": {"id": "other"}}):
            with self.subTest(yours):
                propgen._save({"kind": "widget_lamp", "parts": [1], "height": 1, "size_checked": True})
                propgen._note("want_3d.json", "widget_lamp", 2)
                got = self.meanwhile(lambda: propgen._save({**self.prop(), **yours}))
                self.assertEqual({k: self.prop().get(k) for k in ("verified", "form", "made")},
                                 {"verified": None, "form": None, "made": None, **yours})
                self.assertEqual((got.get("model") or {}).get("id"), (yours.get("made") or {}).get("id"))

    def test_deleted_meanwhile_stays_deleted(self):
        self.video()
        self.assertTrue(self.meanwhile((propgen.LIB / "widget_lamp.json").unlink)["parts"])
        self.assertEqual(propgen.library(), {})

    def test_the_button_keeps_what_you_did_meanwhile(self):
        self.video()

        def make(*a, **k):
            propgen._save({**self.prop(), "height": 1.23})
            return {"id": "made_3d_x", "checked": True}
        with mock.patch.object(propgen, "_make_model", side_effect=make):
            self.assertTrue(propgen.make_real("widget_lamp", **QUIET))
        self.assertEqual((self.prop()["height"], self.prop()["made"]["id"]), (1.23, "made_3d_x"))

    def test_a_notes_file_that_cant_be_written_costs_nothing(self):
        with mock.patch.object(settings, "write_json", side_effect=PermissionError("locked")):
            self.assertTrue(self.video()[0]["parts"])
            self.assertTrue(self.prop()["parts"])
            propgen._refuse("widget_lamp")
        with mock.patch.object(propgen, "_note", side_effect=KeyboardInterrupt):      # stopped right there
            (propgen.LIB / "widget_lamp.json").unlink()
            self.assertRaises(KeyboardInterrupt, self.video)
        self.assertTrue(self.prop()["parts"])                       # the prop was saved first

    def test_a_notes_file_of_the_wrong_kind_is_empty(self):
        for text in ("[]", "null", "3", '"x"', "{"):
            (imported.LIB / "want_3d.json").write_text(text, encoding="utf-8")
            self.assertEqual(propgen._notes("want_3d.json"), {})
        self.video()
        (imported.LIB / "want_3d.json").write_text('{"widget_lamp": "x", "other": 2}', encoding="utf-8")
        self.assertEqual(self.video()[1], 0)
        self.assertEqual(propgen._notes("want_3d.json"), {"other": 2})

    def test_the_tries_are_not_in_the_prop(self):
        """The prop is in the picture's key: a try used up there rendered every frame again."""
        self.video()
        before = self.prop()
        self.video()
        self.assertEqual((self.prop(), self.left()), (before, 1))


class Retry(unittest.TestCase):
    def test_a_prop_made_plain_points_at_its_new_model(self):
        d = {"kind": "lamp", "parts": [1], "made": {"id": "old"}}
        pack = {"id": imported.MADE_PACK, "models": [{"id": "old", "name": "lamp", "plain": True}]}
        with mock.patch.object(propgen, "library", return_value={"lamp": d}), \
                mock.patch.object(propgen, "_save"), mock.patch.object(imported, "packs", return_value=[pack]), \
                mock.patch.object(propgen, "_make_model", return_value={"id": "new", "checked": True}), \
                mock.patch.object(imported, "delete_models") as gone:
            self.assertTrue(propgen.retry_model("lamp", **QUIET))
        self.assertEqual(d["made"]["id"], "new")
        gone.assert_called_once_with(["old"])


class TwoNames(unittest.TestCase):
    """"+flying_pigeon" and "+pigeon" in one script are one bird."""

    def cast(self, fly):
        ep = {"set": "park", "cast": {w: {"type": "thing", "looks": ""} for w in ("flying_pigeon", "pigeon")},
              "shots": [{"events": [{"who": "flying_pigeon", "do": "fly_by"}, {"who": "pigeon", "do": "appear"}]}]}
        with mock.patch.object(propgen, "flying_def", return_value=fly) as ask, \
                mock.patch.object(propgen, "imported_def", return_value=None), \
                mock.patch.object(propgen, "is_real", return_value=True), \
                mock.patch.object(propgen, "design", side_effect=lambda k, *a, **kw: {"name": k}):
            run_episode.resolve_cast(ep, {"comfy": {"mode": "auto"}, "ollama": {}}, **QUIET)
        self.assertEqual(ask.call_args.kwargs["like"], {"name": "pigeon"})
        self.assertEqual(list(ep["cast"]), ["flying_pigeon", "pigeon"])
        return [ep["cast"][w]["def"]["name"] for w in ("flying_pigeon", "pigeon")]

    def test_one_bird(self):
        self.assertEqual(self.cast({"name": "winged"}), ["winged", "pigeon"])
        self.assertEqual(self.cast(None), ["pigeon", "pigeon"])


class Record(unittest.TestCase):
    def test_a_made_model_is_found_again_by_its_own_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            (tmp / "x.glb").write_bytes(b"glb")
            idx = {"packs": []}
            with mock.patch.object(imported, "ROOT", tmp), mock.patch.object(imported, "PACKS", tmp / "packs"), \
                    mock.patch.object(imported, "_probe", lambda m, log: {str(m[0][0]): {
                        "ok": True, "height": 1.0, "width": 1.0, "depth": 1.0}}), \
                    mock.patch.object(imported, "make_previews"), mock.patch.object(imported, "save_index"), \
                    mock.patch.object(imported, "load_index", return_value=idx), \
                    mock.patch.object(imported, "packs", lambda: idx["packs"]):
                for kind, motion in (("flying_pigeon", "flyer"), ("pigeon", ""), ("garage_door_opener", "")):
                    imported.add_made(kind, tmp / "x.glb", "grey, red feet, by a tree", motion=motion, **QUIET)
                recs = {m["name"]: m for m in idx["packs"][0]["models"]}
                self.assertEqual({n: m["category"] for n, m in recs.items()},
                                 {"flying pigeon": "Animals", "pigeon": "Animals", "garage door opener": "Furniture"})
                d = imported.match("pigeon", "a pigeon")
                self.assertEqual((d["name"], "motion" in d), ("pigeon", False))        # standing: never the flying one
                self.assertEqual(imported.model_def(recs["flying pigeon"]["id"])["motion"], "flyer")


class YourShapes(unittest.TestCase):
    """After ✅ or "Use the shapes again" the model is still in the Made 3D pack, where imported.match found it first."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        rec = {"status": "ok", "file": "x.glb", "format": "glb", "height": 1, "width": 1, "depth": 1, "motion": ""}
        self.pack = {"id": imported.MADE_PACK, "name": "Made 3D", "models": [
            {**rec, "id": "made_3d_pigeon", "name": "pigeon", "tags": ["pigeon"]},
            {**rec, "id": "made_3d_fly", "name": "flying pigeon", "tags": ["flying", "pigeon"], "motion": "flyer"}]}
        for p in (mock.patch.object(propgen, "LIB", Path(tmp.name)),
                  mock.patch.object(imported, "packs", side_effect=lambda: [self.pack]),
                  mock.patch.object(imported, "category_map", side_effect=lambda: {
                      m["id"]: "Animals" for m in self.pack["models"]}),
                  mock.patch.object(propgen, "_real_size", side_effect=lambda d, *a: d),
                  mock.patch.object(propgen, "_make_3d_on", return_value=False),
                  mock.patch.object(propgen, "is_real", return_value=True),
                  mock.patch.object(propgen, "template_for", return_value=None),
                  mock.patch.object(propgen, "stock_for", return_value=None),
                  mock.patch("stock_props.find", return_value=None)):
            p.start()
            self.addCleanup(p.stop)

    def prop(self, **more):
        propgen._save({"kind": "pigeon", "name": "pigeon", "parts": [{"shape": "box"}], "height": .3, "width": .3,
                       "size_checked": True, "checked": True, "check_v": propgen.CHECK_V, **more})

    def cast(self, shot, who="pigeon"):
        ep = {"set": "park", "cast": {}, "shots": [{"line": "A pigeon!", **shot}]}
        if not shot.get("cutaway"):
            ep["cast"][who] = {"type": "thing", "looks": ""}
        run_episode.resolve_cutaways(ep, **QUIET)
        run_episode.resolve_cast(ep, {"comfy": {"mode": "off"}, "ollama": {}}, **QUIET)
        return ep["cast"][who]["def"]

    def everywhere(self):
        """The pigeon's def by every road to it."""
        import set_bases
        return {"name": propgen.imported_def("pigeon", **QUIET) or propgen.library()["pigeon"],
                "cast": self.cast({"events": [{"who": "pigeon", "do": "appear"}]}),
                "cutaway": self.cast({"cutaway": "a pigeon"}),
                "in the air": self.cast({"events": [{"who": "pigeon", "do": "fly_by"}]}),
                "flying_pigeon": self.cast({"events": [{"who": "flying_pigeon", "do": "fly_by"}]}, "flying_pigeon"),
                "new set": set_bases._Picker({}, "a park", None, QUIET["log"], None).get("pigeon")[1]}

    def test_your_choice_wins_by_every_road(self):
        import castcards
        for yours in ({"verified": True}, {"form": "3d"}):
            self.prop(**yours)
            for road, d in self.everywhere().items():
                with self.subTest(road, **yours):
                    self.assertTrue(d["parts"])
                    self.assertNotIn("model", d)
            self.assertEqual(castcards.card_for("pigeon", {"type": "thing"})["source"], "library")

    def test_otherwise_the_model_plays(self):
        import castcards
        for more in ({}, {"verified": True, "made": {"id": "made_3d_pigeon"}}):
            self.prop(**more)
            for road, d in self.everywhere().items():
                with self.subTest(road, **more):
                    self.assertTrue(d["model"]["id"].startswith("made_3d"))
            self.assertEqual(castcards.card_for("pigeon", {"type": "thing"})["source"], "imported")

    def test_shown_planned_and_in_a_sets_row(self):
        """[show: pigeon], the story's one object, and a set's small things (no new designs) use your shapes too."""
        import set_bases
        import story_editor

        def roads():
            with mock.patch.object(propgen, "design_explainer", return_value={"checked": False}) as new:
                d = propgen.show_def("pigeon", **QUIET)
            picker = set_bases._Picker({}, "a park", None, QUIET["log"], None)
            return bool(d.get("parts")), new.called, story_editor.in_library("pigeon"), \
                bool((picker.get("pigeon", design=False)[1] or {}).get("parts"))
        for yours in ({"verified": True}, {"form": "3d"}):
            self.prop(**yours)
            self.assertEqual(roads(), (True, False, "pigeon", True))
        self.pack["models"] = []
        self.prop()                                                 # no say of yours: as before
        self.assertEqual(roads(), (False, True, "", False))

    def test_your_imported_models_are_not_touched(self):
        self.pack = {**self.pack, "id": "birds", "models": [{**self.pack["models"][0], "id": "birds_pigeon"}]}
        self.prop(form="3d")
        self.assertEqual(propgen.imported_def("pigeon", **QUIET)["model"]["id"], "birds_pigeon")


if __name__ == "__main__":
    unittest.main()
