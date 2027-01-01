"""The editor's 3D view (pipeline/shot_export.py, web/shot3d_web.py), the part that needs no Blender: which scene is opened, when a
read-out is out of date, who waits for it, that three.js is the original. That it agrees with Blender: pipeline/shot_measure.py."""
import hashlib
import json
import os
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "pipeline"), str(ROOT / "web")]

import run_episode as R  # noqa: E402
import server as SV  # noqa: E402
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
        for what in (mock.patch.object(X, "ROOT", self.root), mock.patch.object(X, "_code", lambda: self.code),
                     mock.patch.object(X, "_models", lambda ep: [])):
            what.start()
            self.addCleanup(what.stop)
        self.code = []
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

    def test_the_finished_video_s_own_scene(self):
        self.render(*self.PLAIN)
        blend, f0, n, number, fps = X.rendered(self.p, video(), 1)
        self.assertEqual((blend.name, f0, n, number, fps), ("scene.blend", 61, 30, 1, 30))

    def test_her_room_at_the_ends_and_several_places(self):
        self.render([{"bookend": True}, {}, {}], [{"f0": 1, "n": 9, "scene": 0, "lf0": 1}, {"f0": 10, "n": 60, "scene": 1, "lf0": 1},
                                                  {"f0": 70, "n": 30, "scene": 1, "lf0": 61}])
        blend, f0, n, number, _ = X.rendered(self.p, video(), 1)
        self.assertEqual((blend.parent.name, f0, n, number), ("scene1", 61, 30, 1))

    def test_not_when_something_changed_since(self):
        self.render(*self.PLAIN)
        self.save(video(), when=200)
        self.assertIsNone(X.rendered(self.p, video(), 0))
        self.save(video())
        self.code = [self.root / "blender_new.py"]
        self.code[0].write_text("")
        os.utime(self.code[0], (time.time() + 60,) * 2)
        self.assertIsNone(X.rendered(self.p, video(), 0))

    def test_never_rendered(self):
        self.assertIsNone(X.rendered(self.p, video(), 0))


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
        h = types.SimpleNamespace(path="/", fail=lambda m, c=400: said.append(c), send_file=lambda f: said.append(f.name), send_json=said.append)
        for parts in (["shot3d", "0" * 20, "shot.bin"], ["shot3d", "0" * 20, "truth.json"], ["shot3d", "..", "shot.bin"], ["shot3d", "x" * 20, "shot.json"]):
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

    def test_only_the_last_ones_are_kept(self):
        for i in range(X.KEEP + 3):
            d = X.folder() / f"{i:020x}"
            d.mkdir(parents=True)
            os.utime(d, (1000 + i,) * 2)
        X.tidy()
        self.assertEqual(sorted(p.name for p in X.folder().iterdir())[0], f"{3:020x}")


class Preview(unittest.TestCase):
    def test_makes_no_animation(self):
        ep = {"shots": [{"action": "no_such_movement"}]}
        with mock.patch.dict(os.environ, STUDIO_PREVIEW="1"), mock.patch.dict(sys.modules, animgen=None):
            R.resolve_animations(ep, log=lambda m: None)
        self.assertEqual(ep["shots"][0]["action"], "idle")


if __name__ == "__main__":
    unittest.main()
