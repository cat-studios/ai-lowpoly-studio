"""Reusing the last render's frames when only sound or text changed (run_episode.picture_key).
python -m unittest discover tests"""
import copy
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import run_episode as R  # noqa: E402

EP = {"title": "T", "set": "cafe", "fps": 24, "render_res": [216, 384], "music": "a.mp3", "look_preset": "N64 Haze",
      "captions": {"group": 2}, "shots": [{"line": "Hello there", "camera": "medium", "duration": 2.0, "sfx": "pop"},
                                          {"line": "Bye", "camera": "closeup", "duration": 1.5}]}


class PictureKey(unittest.TestCase):
    def test_sound_and_text_changes_keep_the_picture(self):
        k = R.picture_key(EP)
        ep = copy.deepcopy(EP)
        ep.update(music="b.mp3", look_preset="VHS Tape", captions={"group": 1}, brainrot=True, hook_style="question",
                  branding={"watermark": "@me"}, translations={"lt": {}},
                  source={"url": "", "title": "", "text": "What it's based on."})
        ep["shots"][0]["sfx"] = "boing"
        self.assertEqual(R.picture_key(ep), k)

    def test_the_editor_skips_the_same_things(self):
        js = (R.ROOT / "web" / "js" / "vtimeline.js").read_text(encoding="utf-8")
        for name, skip in (("VT_SKIP_TOP", R.PICTURE_SKIP), ("VT_SKIP_SHOT", R.SHOT_SKIP | {"_tl", "_k"})):
            self.assertEqual(set(json.loads(re.search(rf"const {name} = (\[.*?\]);", js, re.S).group(1))), skip)

    @unittest.skipUnless(shutil.which("node"), "needs Node")
    def test_the_look_in_the_frames_counts_in_the_editor(self):
        """dof, glide, soft light and an HD look's size are filmed: run_episode puts them into the episode, the editor compares them."""
        js = (R.ROOT / "web" / "js" / "vtimeline.js").read_text(encoding="utf-8")
        run = (R.ROOT / "pipeline" / "run_episode.py").read_text(encoding="utf-8")
        filmed = re.search(r'for k in \(("dof".*?)\):', run)[1]
        self.assertIn(f"[{filmed}]", js)
        code = js + """
          globalThis.META = { settings: { look: { dof: false, soft_light: true, grain: 7 } }, presets: { HD: { hd_res: [540, 960] }, Soft: { grain: 2 }, Flat: { soft_light: false } } };
          const key = (x) => vtPicture({ shots: [], ...x }), was = key({});
          console.log(JSON.stringify([{ look: { grain: 9 } }, { look_preset: "Soft" }, { look: { dof: false } }, { look_usual: true }, { look: { dof: true } }, { look: { glide: true } }, { look_preset: "Flat" },
            { look_preset: "HD" }, { look: { sharp_pixels: true } }, { outfits: { a: "b" } }].map((x) => key(x) === was)));"""
        got = subprocess.run([shutil.which("node"), "-"], input=code, capture_output=True, text=True, encoding="utf-8", check=True).stdout
        self.assertEqual(json.loads(got), [True] * 4 + [False] * 6)

    @unittest.skipUnless(shutil.which("node"), "needs Node")
    def test_clothes_are_in_the_picture(self):
        """As usual and the outfit that is usual = one picture, on the page (vtOutfits) and at the render (keep_outfits)."""
        def key(outfits=None, wears="plain"):
            ep = {**copy.deepcopy(EP), "character": {"id": "a", "outfit": (outfits or {}).get("a", wears), "dressed": True}, "co_stars": [], **({"outfits": outfits} if outfits else {})}
            R.keep_outfits(ep)
            return R.picture_key(ep)
        self.assertEqual(key(), key({"a": "plain"}))
        self.assertNotEqual(key(), key({"a": "other"}))
        js = (R.ROOT / "web" / "js" / "vtimeline.js").read_text(encoding="utf-8")
        code = js + """
          const mainId = (ep) => ep.character || "a", key = (x) => vtPicture({ title: "T", shots: [], ...x }), was = () => key({});
          const none = key({ outfits: { a: "plain" } }) === was(); VT_USUAL = { a: "plain", b: "plain", c: "plain" };
          console.log(JSON.stringify([none, key({ outfits: { a: "plain" } }) === was(), key({ outfits: { a: "other" } }) === was(), key({ co_stars: ["b"] }) === key({ co_stars: ["b"], outfits: { b: "plain" } }),
            key({ co_stars: ["b"] }) === key({ co_stars: ["b"], outfits: { b: "other" } }),
            (VT_CLOSET = new Set(["plain"]), key({ outfits: { a: "gone" } }) === was()), key({ outfits: { a: "gone" } }) === vtPicture({ title: "T", shots: [], outfits: { a: "gone" } }, true)]));"""
        got = subprocess.run([shutil.which("node"), "-"], input=code, capture_output=True, text=True, encoding="utf-8", check=True).stdout
        self.assertEqual(json.loads(got), [False, True, False, True, False, True, False])      # (a deleted one counts as usual now, but it was filmed)

    def test_picture_changes_need_a_new_render(self):
        k = R.picture_key(EP)
        for change in (lambda e: e["shots"][1].update(camera="wide"),          # a camera
                       lambda e: e["shots"][0].update(duration=2.4),           # timing (a new voice take)
                       lambda e: e["shots"][0].update(line="Hello you"),       # lip-sync / word timing
                       lambda e: e.update(set="park"),
                       lambda e: e.update(render_res=[270, 480])):
            ep = copy.deepcopy(EP)
            change(ep)
            self.assertNotEqual(R.picture_key(ep), k)

    def test_a_changed_model_file_needs_a_new_render(self):
        with tempfile.TemporaryDirectory() as tmp:
            model = Path(tmp) / "her.blend"
            model.write_bytes(b"v1")
            ep = {**copy.deepcopy(EP), "character": {"model": str(model)}}
            k = R.picture_key(ep)
            model.write_bytes(b"version 2")
            os.utime(model, (time.time() + 5, time.time() + 5))
            self.assertNotEqual(R.picture_key(ep), k)

    def test_every_place_it_goes_to_counts(self):
        """Only the video's own place is in the resolved episode: a change to the second one was never seen."""
        ep = {**copy.deepcopy(EP), "set": "a"}
        ep["shots"][1]["set"] = "b"
        rooms = {"a": {"light": "day"}, "b": {"light": "day"}}
        with mock.patch.object(R, "embed_set", lambda e: e.update(set_recipe=rooms[e["set"]])):
            k = R.picture_key(ep)
            self.assertEqual(R.picture_key(ep), k)
            rooms["b"] = {"light": "night"}
            self.assertNotEqual(R.picture_key(ep), k)

    def test_her_room_growing_by_itself_keeps_the_picture(self):
        """Every video adds a souvenir to her room and the room dresses for the season: a caption fix on a video set
        there must still reuse its frames. Her furniture moved by hand is a new picture."""
        import home
        day = lambda m, d: time.struct_time((2026, m, d, 0, 0, 0, 0, 1, 0))       # noqa: E731
        def room(sv, today):
            with mock.patch.object(home, "path", return_value=Path(tmp) / "none.json"), \
                    mock.patch.object(home, "seasons_on", return_value=True):
                rec = home.ready_recipe()
                rec.update(home=True, souvenirs=sv, souvenirs_only=True)
                return home.place(home.decorate(rec, today))
        sv = lambda k: {"kind": k, "from": f"video {k}", "time": len(k), "def": {"parts": [], "height": 0.4,    # noqa: E731
                                                                                    "model": f"assets/{k}.glb"}}
        with tempfile.TemporaryDirectory() as tmp:
            keys = []
            for where in ("main", "second"):
                for souvenirs, today in (([sv("cup")], day(9, 1)), ([sv("cup"), sv("crown")], day(12, 5)),
                                         ([], day(10, 20))):
                    ep = {**copy.deepcopy(EP), "set": "home" if where == "main" else "cafe"}
                    ep["shots"][1]["set"] = "home"
                    rec = room(souvenirs, today)
                    ep["set_recipe"] = rec if where == "main" else None
                    with mock.patch.object(R, "embed_set", lambda e: e.update(set_recipe=copy.deepcopy(rec)
                                                                              if e["set"] == "home" else None)):
                        keys.append(R.picture_key(ep))
                        rec["props"][0]["pos"] = [9, 9]                    # her furniture, moved on the Sets page
                        moved = R.picture_key(ep)
                self.assertEqual(len(set(keys)), 1, where)
                self.assertNotEqual(moved, keys[0])
                keys = []

    def test_a_rebuilt_prop_with_a_new_date_keeps_the_picture(self):
        """propgen stamps "created" each time it rebuilds a prop (fix_def): 24 production videos never matched."""
        ep = copy.deepcopy(EP)
        ep["set_recipe"] = {"custom_props": {"roof": {"parts": [1], "created": 1.0}}}
        k = R.picture_key(ep)
        ep["set_recipe"]["custom_props"]["roof"]["created"] = 2.0
        self.assertEqual(R.picture_key(ep), k)

    def test_only_animations_it_can_play_count(self):
        ep = copy.deepcopy(EP)
        ep["shots"][0]["action"] = "zorbles"
        ep["cast"] = {"man": {"type": "person"}}
        ep["shots"][1]["events"] = [{"who": "man", "do": "wibbles"}]
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(R, "ROOT", Path(tmp)):
            lib = Path(tmp) / "assets" / "anims"
            lib.mkdir(parents=True)
            (Path(tmp) / "pipeline").mkdir()
            (Path(tmp) / "pipeline" / "blender_x.py").write_text("fallback = 'flumps'")
            k = R.picture_key(ep)
            (lib / ".not_actions.json").write_text('["messy"]')
            (lib / "other.json").write_text('{"name": "other"}')             # made for another video
            self.assertEqual(R.picture_key(ep), k)
            for f, text in (("zorbles", '{"name": "zorbles"}'), ("wibbles", "{}"), ("flumps", '{"name": "flumps"}'),
                            ("old_file", '{"name": "zorbles"}'), ("broken", "{")):
                (lib / f"{f}.json").write_text(text)
                now = R.picture_key(ep)
                self.assertNotEqual(now, k, f)
                k = now

    def test_frames_must_all_be_there(self):
        with tempfile.TemporaryDirectory() as tmp:
            build = Path(tmp)
            frames = build / "frames"
            frames.mkdir()
            (build / "timing.json").write_text(json.dumps({"total_frames": 3, "fps": 24, "shots": []}))
            for i in (1, 2):
                (frames / f"f_{i:04d}.png").write_bytes(b"x")
            self.assertFalse(R.frames_complete(build, frames))
            (frames / "f_0003.png").write_bytes(b"x")
            self.assertTrue(R.frames_complete(build, frames))


if __name__ == "__main__":
    unittest.main()
