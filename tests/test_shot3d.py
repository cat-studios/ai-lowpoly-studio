"""The editor's 3D view (pipeline/shot_export.py, web/shot3d_web.py), the part that needs no Blender: which scene is opened, when a
read-out is out of date, who waits for it, that three.js is the original. That it agrees with Blender: pipeline/shot_measure.py."""
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "pipeline"), str(ROOT / "web")]

import actors  # noqa: E402
import closet  # noqa: E402
import run_episode as R  # noqa: E402
import server as SV  # noqa: E402
import settings as S  # noqa: E402
import shot3d_web as W  # noqa: E402
import shot_export as X  # noqa: E402
import storage_web  # noqa: E402

THREE = {"three.module.js": "76dea8151bc9352a", "addons/loaders/GLTFLoader.js": "d073b438e6a07e13",
         "addons/utils/BufferGeometryUtils.js": "9be041e96308775d", "LICENSE": "852e0e8699169bf9"}      # of three 0.160.0 as published on npm


def video(**more):
    return {"title": "A test", "set": "cafe", "character": "nobody_here", "shots": [
        {"camera": "waist", "action": "idle", "line": "One."}, {"camera": "wide", "action": "wave", "line": "Two."}], **more}


class Outside(unittest.TestCase):
    def test_three_is_the_unchanged_original(self):
        for f, sha in THREE.items():
            raw = (ROOT / "web" / "three" / f).read_bytes().replace(b"\r\n", b"\n")
            self.assertEqual(hashlib.sha256(raw).hexdigest()[:16], sha, f)

    def test_nothing_comes_from_the_internet(self):
        for f in [ROOT / "web/viewer.html", ROOT / "web/index.html", *(ROOT / "web/js").glob("*.js")]:
            self.assertNotIn("unpkg.com", f.read_text(encoding="utf-8"), f.name)


class Files(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for d in ("episodes", "output", "build/a_test"):
            (self.root / d).mkdir(parents=True)
        self.profiles, self.actors, self.closet = {"cat": dict(S.CHARACTER_DEFAULTS, id="cat", name="Cat")}, [], {}
        for what in (mock.patch.object(X, "ROOT", self.root), mock.patch.object(closet, "CLOSET", self.root / "closet"),
                     mock.patch.object(S, "load_character", lambda cid: self.profiles.get(cid) or dict(S.CHARACTER_DEFAULTS, id=cid, name=cid)),
                     mock.patch.object(S, "load_settings", lambda: self.cfg), mock.patch.object(actors, "all_actors", lambda: self.actors),
                     mock.patch.object(closet, "_catalogue", lambda: self.closet), mock.patch.object(closet, "base_of", lambda p: (self.base(p), None))):
            what.start()
            self.addCleanup(what.stop)
        self.cfg = json.loads(json.dumps(S.DEFAULTS))
        self.base = lambda profile: False
        self.p = self.root / "episodes" / "a_test.json"
        self.save(video())

    def save(self, ep, when=0):
        self.p.write_text(json.dumps(ep), encoding="utf-8")
        os.utime(self.p, (time.time() + when - 100,) * 2)

    def render(self, shots, timing):
        b = self.root / "build" / "a_test"
        (b / "resolved.json").write_text(json.dumps({"shots": shots}), encoding="utf-8")
        (b / "timing.json").write_text(json.dumps({"fps": 30, "shots": timing}), encoding="utf-8")
        for t in timing:
            f = b / (f"scene{t['scene']}" if "scene" in t else "") / "scene.blend"
            f.parent.mkdir(exist_ok=True)
            f.write_bytes(b"x")
        (self.root / "output" / "a_test.mp4").write_bytes(b"x")


class Scene(Files):
    PLAIN = ([{}, {}], [{"f0": 1, "n": 60}, {"f0": 61, "n": 30}])

    def render(self, shots, timing, key=None):
        super().render(shots, timing)
        (self.root / "build" / "a_test" / "video.key").write_text(key or X.video_key(video()))

    def test_the_finished_video_s_own_scene(self):
        self.render(*self.PLAIN)
        blend, f0, n, number, fps = X.rendered(self.p, video(), 1)
        self.assertEqual((blend.name, f0, n, number, fps), ("scene.blend", 61, 30, 1, 30))
        self.assertTrue(X.rendered(self.p, video(captions={"style": "boxed"}), 1))         # (not in the picture)

    def test_her_room_at_the_ends_and_several_places(self):
        self.render([{"bookend": True}, {}, {}], [{"f0": 1, "n": 9, "scene": 0, "lf0": 1}, {"f0": 10, "n": 60, "scene": 1, "lf0": 1},
                                                  {"f0": 70, "n": 30, "scene": 1, "lf0": 61}])
        blend, f0, n, number, _ = X.rendered(self.p, video(), 1)
        self.assertEqual((blend.parent.name, f0, n, number), ("scene1", 61, 30, 1))

    def test_only_with_the_same_key(self):
        self.render(*self.PLAIN)
        ep = video(character=None)
        (self.root / "build/a_test/video.key").write_text(X.video_key(ep))
        self.assertTrue(X.rendered(self.p, ep, 0))
        self.cfg["active_character"] = "cat"
        self.assertIsNone(X.rendered(self.p, ep, 0))
        (self.root / "build/a_test/video.key").write_text(X.video_key(ep))
        with mock.patch.object(R, "place_recipe", lambda ep, sid: {"props": ["a new lamp"]}):       # the place was edited
            self.assertIsNone(X.rendered(self.p, ep, 0))
        with mock.patch.object(R, "_anim_files", lambda data, code: {Path(__file__)}):               # a made movement was changed
            self.assertIsNone(X.rendered(self.p, ep, 0))
        self.assertTrue(X.rendered(self.p, ep, 0))

    def test_a_scene_from_before_the_keys(self):
        self.render(*self.PLAIN)
        (self.root / "build/a_test/video.key").unlink()
        self.assertIsNone(X.rendered(self.p, video(), 0))

    def test_the_first_change_by_hand_opens_nothing_anew(self):
        import ready_sets
        ep = video(set="r_living_room")
        pinned = {**ep, "set_variants": {"r_living_room": ready_sets.variant_of(ep["title"], "r_living_room")}, "hand": {"v": 1, "places": {}}}
        self.assertEqual(X.video_key(pinned), X.video_key(ep))
        self.assertNotEqual(X.video_key({**pinned, "set_variants": {"r_living_room": pinned["set_variants"]["r_living_room"] ^ 1}}), X.video_key(ep))

    def test_never_rendered(self):
        self.assertIsNone(X.rendered(self.p, video(), 0))

    def test_the_key_a_render_leaves(self):
        asked = video(set="new:moon")
        done = {**json.loads(json.dumps(asked)), "set": "park", "outfits": {"cat": "dress"}}
        self.save(video(set="park", outfits={"cat": "dress"}))      # what the render itself wrote into the file
        self.assertEqual(X.key_at_render(self.p, asked, done), X.video_key(json.loads(self.p.read_text())))
        self.save(video(set="beach", outfits={"cat": "dress"}))     # somebody picked another place meanwhile
        self.assertEqual(X.key_at_render(self.p, asked, done), "")
        late = video(set="park")
        late["shots"][0]["camera"] = "closeup"
        self.save(late)                                             # ... or another camera
        self.assertEqual(X.key_at_render(self.p, asked, done), "")

    def test_changed_while_the_voices_were_made(self):
        asked, found = video(set="new:moon"), video(set="park", outfits={"cat": "dress"})
        done = json.loads(json.dumps(found))
        before = [(asked, X.video_key(asked)), (found, X.video_key(found))]
        self.save(found)
        key = X.key_at_render(self.p, asked, done, before)
        self.assertEqual(key, X.video_key(found))                   # (only what the render wrote itself is different)
        with mock.patch.object(R, "place_recipe", lambda ep, sid: {"props": ["a new lamp"]}):       # the place was edited
            self.assertEqual(X.key_at_render(self.p, asked, done, before), "")
        self.cfg["render"]["fps"] = 24                              # Settings
        self.assertEqual(X.key_at_render(self.p, asked, done, before), "")
        self.cfg["render"]["fps"] = 30
        self.assertEqual(X.key_at_render(self.p, asked, done, before), key)
        self.assertEqual(X.key_at_render(self.p, asked, done, [(asked, None)]), "")


class Clothes(Files):
    """A base model is never shown, also when the answer came after the read-out."""

    def setUp(self):
        super().setUp()
        self.model = self.root / "cat.blend"
        self.model.write_bytes(b"x")
        self.profiles["cat"] |= {"model": str(self.model), "clothes": True}
        self.base = lambda p: not p["clothes"] if isinstance(p.get("clothes"), bool) else None
        self.who = [{"model": str(self.model), "id": "cat"}]

    def test_every_answer_is_in_the_key(self):
        ep = video(character="cat", cast={"clerk": {"type": "person"}})
        seen = {X.video_key(ep)}

        def differs(what):
            k = X.video_key(ep)
            self.assertNotIn(k, seen, what)
            seen.add(k)
        self.profiles["cat"]["clothes"] = False
        differs("corrected to a base model")
        self.profiles["cat"]["camera_scale"] = 0.9
        differs("camera_scale")
        self.closet.update(dress={"version": 1}, plain={"version": 1})
        self.profiles["cat"]["outfit"] = "dress"
        differs("the usual outfit")
        self.closet["dress"]["version"] = 2
        differs("the outfit's version")
        self.actors.append({"id": "clerk", "name": "Clerk", "kind": "rigged", "model": "x/clerk.blend", "clothes": True})
        differs("an actor")
        self.actors[0]["clothes"] = False
        differs("an actor's answer")
        self.profiles["cat"]["about"] = self.actors[0]["history"] = "not in the picture"
        self.profiles["cat"] |= {"sheet": {"pronouns": "they/them"}, "voice": {"shift": 2}, "gender": "female"}
        self.assertIn(X.video_key(ep), seen)

    def test_who_may_be_shown(self):
        self.assertIsNone(X.undressed(self.who))
        self.profiles["cat"]["clothes"] = False
        self.assertEqual(X.undressed(self.who), "Cat")
        del self.profiles["cat"]["clothes"]                         # nobody can tell
        self.assertEqual(X.undressed(self.who), "Cat")
        self.assertIsNone(X.undressed([{"model": str(self.root / "closet/fitted/ab/dress-v1.blend"), "id": "cat"}, {"model": "placeholder", "id": "cat"}]))
        self.actors.append({"id": "clerk", "name": "Clerk", "clothes": False})
        self.assertEqual(X.undressed([{"model": str(self.model), "actor": "clerk"}]), "Clerk")

    def test_a_kept_read_out_is_asked_again(self):
        key = "a" * 20
        d = X.folder() / key
        d.mkdir(parents=True)
        (d / "shot.json").write_text("{}")
        self.assertFalse(X.usable(key))                             # (nobody knows who is in it)
        (d / "people.json").write_text(json.dumps(self.who))
        said = []
        h = types.SimpleNamespace(path="/", fail=lambda m, c=400: said.append(c), send_file=lambda f: said.append(f.name))
        W.handle(h, "GET", ["shot3d", key, "shot.bin"])
        self.profiles["cat"]["clothes"] = False
        for f in ("shot.bin", "shot.json"):
            W.handle(h, "GET", ["shot3d", key, f])
        self.assertEqual(said, ["shot.bin", 404, 404])

    def test_the_export_refuses(self):
        self.save(video(character="cat"))
        self.profiles["cat"]["clothes"] = False
        at = self.root / "build" / "a_test__3d"
        at.mkdir()
        (at / "resolved.json").write_text(json.dumps({"character": {"model": str(self.model), "id": "cat"}, "shots": [{}, {}]}))
        ran = []
        with mock.patch.object(R, "tool", lambda *a: "blender"), mock.patch.object(X, "built", lambda *a: ((at / "scene.blend", 1, 9, 0, 30), [])), \
                mock.patch.object(X, "run", lambda *a: ran.append(a)), mock.patch.object(X, "report", lambda *a: None):
            with self.assertRaisesRegex(X.Sorry, "Cat has no clothes"):
                X.export(self.p, 0)
        self.assertFalse(ran)


class Key(Files):
    def key(self, ep, shot=0):
        self.save(ep)
        return X.key_of(self.p, shot)

    def test_what_counts(self):
        same = self.key(video())
        self.assertEqual(self.key(video()), same)
        self.assertEqual(self.key(video(captions={"style": "boxed"}, music="x")), same)        # not in the picture
        for ep in (video(set="park"), video(set="new:moon"), video(look={"dof": True})):
            self.assertNotEqual(self.key(ep), same)
        self.cfg["render"]["fps"] = 24
        self.assertNotEqual(self.key(video()), same)
        self.cfg["render"]["fps"] = 30
        ep = video()
        ep["shots"][1]["camera"] = "closeup"                    # (another shot: what comes before or after moves with it)
        self.assertNotEqual(self.key(ep), same)
        self.assertNotEqual(self.key(video(), 1), same)

    def test_a_shot_that_is_gone(self):
        with self.assertRaises(X.Sorry):
            self.key(video(), 2)

    def test_our_files_are_in_no_video_s_key(self):
        self.assertFalse([f for f in (ROOT / "pipeline").glob("blender_*.py") if "shot" in f.name])
        self.assertFalse([f for f in R.PICTURE_CODE if f.startswith("shot_")])


class Waiting(Files):
    def setUp(self):
        super().setUp()
        self.sent, self.stopped = [], []
        W.WAITING.clear()

        def stop(job):
            self.stopped.append(job)
            job.status, job.stopped = "failed", True
        for what in (mock.patch.object(SV, "submit", lambda job: self.sent.append(job) or job), mock.patch.object(SV, "stop_job", stop),
                     mock.patch.object(W, "_watch", lambda key: None)):
            what.start()
            self.addCleanup(what.stop)

    def test_one_job_for_everybody_and_stopped_when_all_left(self):
        a, b = W.start(self.p, 0, "a"), W.start(self.p, 0, "b")
        self.assertEqual((len(self.sent), a["key"], a["ready"]), (1, b["key"], False))
        self.assertEqual(SV.lane_of(self.sent[0]), "scene")
        W.close(a["key"], "a")
        self.assertFalse(self.stopped)
        W.close(a["key"], "b")
        self.assertEqual(self.stopped, self.sent)
        self.assertIn("stopped", W.state(a["key"], "a")["error"])
        self.assertFalse(W.start(self.p, 0, "a")["ready"])      # opened again: a new one
        self.assertEqual(len(self.sent), 2)

    def test_ready(self):
        key = X.key_of(self.p, 0)
        (X.folder() / key).mkdir(parents=True)
        (X.folder() / key / "shot.json").write_text("{}")
        (X.folder() / key / "people.json").write_text("[]")
        self.assertEqual(W.start(self.p, 0, "a"), {"key": key, "ready": True})
        self.assertFalse(self.sent)
        self.assertEqual(W.state(key, "a"), {"ready": True})

    def test_what_went_wrong_in_plain_words(self):
        key = W.start(self.p, 0, "a")["key"]
        job = self.sent[0]
        job.status, job.log = "failed", ["Traceback", "SORRY Blender isn't found."]
        self.assertEqual(W.state(key, "a")["error"], "Blender isn't found.")
        job.log = ["Traceback"]
        self.assertIn("couldn't be built", W.state(key, "a")["error"])
        job.status = "done"                                    # the video was saved again meanwhile
        self.assertIn("changed", W.state(key, "a")["error"])
        self.assertIn("restarted", W.state("0" * 20, "a")["error"])

    def test_only_its_two_files_are_served(self):
        said = []
        (X.folder() / ("0" * 20)).mkdir(parents=True)
        for f in ("shot.json", "people.json"):
            (X.folder() / ("0" * 20) / f).write_text("[]")
        h = types.SimpleNamespace(path="/", fail=lambda m, c=400: said.append(c), send_file=lambda f: said.append(f.name), send_json=said.append)
        for parts in (["shot3d", "0" * 20, "shot.bin"], ["shot3d", "0" * 20, "people.json"], ["shot3d", "..", "shot.bin"], ["shot3d", "x" * 20, "shot.json"]):
            W.handle(h, "GET", parts)
        self.assertEqual(said, ["shot.bin", 404, 404, 404])


class Pin(unittest.TestCase):
    def test_the_models_are_behind_the_pin(self):
        import http.client
        import threading
        with mock.patch.object(SV, "current_pin", lambda: "4321"), mock.patch.object(SV.logs, "request", lambda *a: None), \
                mock.patch.object(SV.Handler, "address_string", lambda s: "192.168.1.9"):
            srv = SV.ThreadingHTTPServer(("127.0.0.1", 0), SV.Handler)
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            try:
                with mock.patch.object(SV.ThreadingHTTPServer, "finish_request", lambda s, r, a: SV.Handler(r, ("192.168.1.9", a[1]), s)):
                    c = http.client.HTTPConnection("127.0.0.1", srv.server_address[1], timeout=10)
                    c.request("GET", f"/api/shot3d/{'a' * 20}/shot.bin", headers={"Host": f"127.0.0.1:{srv.server_address[1]}"})
                    self.assertIn(c.getresponse().status, (401, 403))
            finally:
                srv.shutdown()
                srv.server_close()


class Space(Files):
    def test_free_up_disk_space_takes_them(self):
        d = self.root / "build" / "shot3d" / ("a" * 20)
        d.mkdir(parents=True)
        (d / "shot.bin").write_bytes(b"1234")
        self.assertNotIn(d, storage_web._leftover_paths(self.root))
        self.assertEqual(storage_web.clean(self.root, "frames")["freed"], 4)
        self.assertFalse(d.exists())

    def test_a_folder_windows_still_holds(self):
        part, out = X.folder() / "b.part", X.folder() / "b"
        for d, word in ((part, "new"), (out, "old")):
            d.mkdir(parents=True)
            (d / "shot.json").write_text(word)
        real, tries = Path.replace, []

        def held(p, to):
            tries.append(to)
            if len(tries) < 3:
                raise PermissionError(5, "Access is denied")
            return real(p, to)
        with mock.patch.object(Path, "replace", held), mock.patch.object(X.time, "sleep"):
            X.put(part, out)
        self.assertEqual(((out / "shot.json").read_text(), len(tries), part.exists()), ("new", 3, False))
        part.mkdir()
        with mock.patch.object(Path, "replace", side_effect=PermissionError), mock.patch.object(X.time, "sleep"), self.assertRaises(PermissionError):
            X.put(part, out)

    def test_only_the_last_ones_are_kept(self):
        for i in range(X.KEEP + 3):
            d = X.folder() / f"{i:020x}"
            d.mkdir(parents=True)
            os.utime(d, (1000 + i,) * 2)
        for i in range(5):
            d = self.root / "build" / f"v{i}__3d"
            d.mkdir()
            (d / "scene.blend").write_bytes(b"x")
            os.utime(d, (1000 + i,) * 2)
        X.tidy()
        self.assertEqual(sorted(p.name for p in (self.root / "build").glob("*__3d")), ["v2__3d", "v3__3d", "v4__3d"])
        self.assertTrue((self.root / "build" / "a_test").is_dir())        # (a render's own folder is never touched)
        self.assertEqual(sorted(p.name for p in X.folder().iterdir())[0], f"{3:020x}")


class Preview(unittest.TestCase):
    def test_makes_no_animation_and_says_so(self):
        import animgen
        ep = {"shots": [{"action": "no_such_movement"}, {"action": "idle", "want": "salute"}, {"action": "idle", "want": "my_own"}]}
        said = []
        lib = {"my_own": {"checked": True}}
        with mock.patch.dict(os.environ, STUDIO_PREVIEW="1"), mock.patch.object(animgen, "ensure", side_effect=AssertionError("made one")), \
                mock.patch("animlib.library", lambda: lib), mock.patch("animlib.aliases", lambda: {}):
            R.resolve_animations(ep, log=said.append)
        self.assertEqual([s["action"] for s in ep["shots"]], ["idle", "salute", "my_own"])       # (what is there plays)
        notes = [note for words, note in X.NOTES if X.re.search(words, "\n".join(said))]
        self.assertEqual(notes, ["This movement isn't made yet: the video will show it."])

    def test_a_stand_in_never_says_everything_is_the_same(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(X, "ROOT", Path(tmp)), mock.patch.object(X, "_where", lambda b, s: (b / "x", 1, 1, 0, 30)):
            at = Path(tmp) / "build" / "a__3d"
            at.mkdir(parents=True)
            for line, same in (("fine", True), ("  preview: the movement 'hug' isn't made yet", False)):
                with mock.patch.object(X, "run", lambda cmd, said, line=line: said.append(line) or 0):
                    notes = X.built(Path("a.json"), {}, 0, line)[1]
                self.assertEqual(X.SAME in notes, same)
                self.assertIn(X.GUESS, notes)


class DoubleClick(unittest.TestCase):
    def test_one_view(self):
        """in3d of vtimeline.js, run in node with a save that takes a while."""
        src = (ROOT / "web/js/vtimeline.js").read_text(encoding="utf-8")
        a = src.index("  const in3d = async")
        code = """const ep = {shots: [{}]}, T = {m: 1}, c = {id: "x", TL: {}, tile: () => "", save: () => new Promise((r) => setTimeout(r, 30))};
          let views = 0; const play = () => {}, unsaved = () => true, vtPicture = () => "", narrow = () => false, vtKey = (s) => (s._k ||= 1), undo = () => {}, scrollTo = () => {}, $ = () => 0, openShot3d = () => { views++; return {close() {}}; };
          """ + src[a:src.index("  const reload = async", a)] + """
          Promise.all([in3d(0), in3d(0)]).then(async () => { const first = views; c.save = () => Promise.reject(Error("no")); await in3d(0).catch(() => 0); c.save = () => 0; await in3d(0); console.log(first, views); });"""
        out = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=30)
        self.assertEqual(out.stdout.split(), ["1", "2"], out.stderr)       # (a save that fails doesn't lock it for good)


if __name__ == "__main__":
    unittest.main()
