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
                           "chicken_nugget": "", "baseball_bat": "", "rubber_duck": "", "shrimp": ""}.items():
            self.assertEqual(model3d.motion(kind), want, kind)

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

    def make(self, verdicts, kind="lamp", how=None, flying=False, moves=""):
        self.prompts = []
        S = {"model3d": {"on": True, "faces": 500}, "comfy": {"mode": "auto"}, "ollama": {}}

        def txt2img(url, prompt, *a, seed=None, **k):
            self.prompts.append((prompt, seed))
            return b"png"
        with mock.patch.object(model3d, "ready", return_value=("u", "")), \
                mock.patch.object(model3d.comfy, "status", return_value={"ok": True, "models": [{"name": "z"}]}), \
                mock.patch.object(model3d.comfy, "txt2img", txt2img), mock.patch.object(model3d, "run"), \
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
                mock.patch.object(imported, "add_made", return_value={"id": "m1", "checked": verdicts[-1]}) as add:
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

    def test_no_answer_is_no_verdict(self):
        self.assertIsNone(self.judge([{}])[0][0])


class Cast(unittest.TestCase):
    """resolve_cast asks for the flying version only for a thing that flies; your imported models stay as they are."""

    def cast(self, do, real=None):
        ep = {"set": "park", "cast": {"pigeon": {"type": "thing", "looks": "a grey pigeon"}},
              "shots": [{"line": "", "events": [{"who": "pigeon", "do": do}]}]}
        with mock.patch.object(propgen, "flying_def", return_value={"name": "flying pigeon"}) as fly, \
                mock.patch.object(propgen, "imported_def", return_value=real), \
                mock.patch.object(propgen, "is_real", return_value=True), \
                mock.patch.object(propgen, "design", return_value={"name": "standing"}):
            run_episode.resolve_cast(ep, {"comfy": {"mode": "auto"}, "ollama": {}}, **QUIET)
        return ep["cast"]["pigeon"]["def"]["name"], fly.called

    def test_flying_version(self):
        self.assertEqual(self.cast("fly_by"), ("flying pigeon", True))
        self.assertEqual(self.cast("appear"), ("standing", False))
        pack = {"name": "Pigeon", "model": {"id": "birds_pigeon_1"}}
        self.assertEqual(self.cast("fly_by", pack), ("Pigeon", False))
        self.assertEqual(self.cast("fly_by", dict(pack, model={"id": "made_3d_pigeon_1"}))[0], "flying pigeon")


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


if __name__ == "__main__":
    unittest.main()
