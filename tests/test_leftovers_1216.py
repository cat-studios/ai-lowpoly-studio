"""The small leftovers of part 1 (2026-12-16).  python -m unittest discover tests"""
import json
import os
import re
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "pipeline"), str(ROOT / "web")]
import autodirect  # noqa: E402
import blender_faces  # noqa: E402
import feature_tests  # noqa: E402
import imported  # noqa: E402
import llm_writer as LW  # noqa: E402
import propgen  # noqa: E402
import run_episode as R  # noqa: E402
import server as SV  # noqa: E402
import studiotrace  # noqa: E402
import videos_web  # noqa: E402


class JobNames(unittest.TestCase):
    """The user, 2026-12-16: "renders are showing as zz_test_pov"."""
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        for obj, name, val in ((SV, "EPISODES", self.dir), (videos_web, "LABELS_FILE", self.dir / "labels.txt")):
            p = mock.patch.object(obj, name, val)
            p.start()
            self.addCleanup(p.stop)
        self.ep = self.dir / "zz_test_pov.json"
        self.ep.write_text(json.dumps({"title": "POV: you had a long day"}), encoding="utf-8")

    def test_the_scripts_title_then_your_own_name(self):
        self.assertEqual(videos_web.video_title("zz_test_pov"), "POV: you had a long day")
        self.assertEqual(videos_web.video_title("previous/zz_test_pov-20261216-101500"), "POV: you had a long day")
        self.assertEqual(videos_web.video_title("gone_script"), "gone_script")
        videos_web.LABELS_FILE.write_text(json.dumps({"zz_test_pov": "Long day"}), encoding="utf-8")
        self.assertEqual(videos_web.video_title("zz_test_pov"), "Long day")

    def test_the_render_job(self):
        with mock.patch.object(SV, "remember_look"), mock.patch.object(SV, "submit", side_effect=lambda j: j), \
                mock.patch.object(SV, "OUTPUT", self.dir), mock.patch.object(SV.logs, "job_created"):
            job = SV.queue_render(self.ep, reuse_frames=True)
        self.assertEqual(job.title, "Render POV: you had a long day (look only)")
        self.assertEqual(job.result["episode"], "zz_test_pov")


class FeatureTests(unittest.TestCase):
    def test_an_earlier_test_is_never_overwritten(self):
        put = []

        def call(base, method, path, body=None, timeout=0):
            if method == "GET":
                return [{"id": "zz_test_pov"}, {"id": "zz_test_pov_2"}]
            if method == "PUT":
                put.append(path)
            return {"set": "home", "start": "front", "shots": []}
        with mock.patch.object(feature_tests, "call", call):
            feature_tests.make("pov", feature_tests.TESTS["pov"], "", None, (None, None), render=False)
            feature_tests.make("hug", dict(feature_tests.TESTS["hug"], co_star=False), "", None, (None, None), render=False)
        self.assertEqual(put, ["/api/episodes/zz_test_pov_3", "/api/episodes/zz_test_hug"])


class Prune(unittest.TestCase):
    def test_only_its_own_old_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp) / "trace"
            old = time.time() - 40 * 86400
            files = {"trace/app-2026-01-01.jsonl": 0, "trace/jobs/a.jsonl": 0, "trace/img/a.png": 0,
                     "trace/notes.txt": 1, "server-2026-01-01.log": 1, "jobs/a.log": 1}
            for f in files:
                (Path(tmp) / f).parent.mkdir(parents=True, exist_ok=True)
                (Path(tmp) / f).write_text("x")
                os.utime(Path(tmp) / f, (old, old))
            (d / "jobs" / "new.jsonl").write_text("x")
            with mock.patch.object(studiotrace, "DIR", d), mock.patch.object(studiotrace, "IMG", d / "img"):
                self.assertEqual(studiotrace.prune(), 3)
            self.assertEqual({f: int((Path(tmp) / f).exists()) for f in files}, files)
            self.assertTrue((d / "jobs" / "new.jsonl").exists())


class SheIsSomeoneElse(unittest.TestCase):
    def same(self, *lines):
        self.assertEqual(LW.first_person(list(lines), "Lavender"), list(lines))

    def test_someone_else_stays_she(self):
        self.same("She texted me.", "So she calls me back.")
        self.same("She is my boss, and she texted me.")
        self.same("My boss is a vampire.", "So she sleeps all day.", "Then she yells.")     # this line or the last, and on
        self.same("Anna texted.", "She was mad.")
        self.same("I met Anna today.", "Then she left.")
        self.same("Mom: You forgot lunch.", "So she drove back.")
        self.same("[do:taps] [+pip enter] Pip: Because she is a mess of fur!")               # two brackets before a name
        self.assertEqual(LW.third_person_lines(["She texted me."]), [])                       # costs a draft nothing

    def test_she_herself_still_becomes_i(self):
        self.assertEqual(LW.first_person(["But the goo dragged on, so she invented a sled for her paws!", "I love it.",
                                          "She's been ready since noon.", "She hasn't moved.",
                                          "Lavender is tired, and she sleeps."], "Lavender"),
                         ["But the goo dragged on, so I invented a sled for my paws!", "I love it.",
                          "I've been ready since noon.", "I haven't moved.", "Lavender is tired, and I sleep."])


class Cast(unittest.TestCase):
    def play(self, lib, kind="toaster"):
        ep = {"set": "park", "shots": [{"line": "Look.", "events": [{"who": kind, "do": "appear"}]}],
              "cast": {kind: {"type": "thing"}}}
        with mock.patch.object(propgen, "library", return_value=lib), mock.patch.object(propgen, "imported_def", return_value=None), \
                mock.patch.object(propgen, "_save"):
            R.resolve_cast(ep, {"comfy": {"mode": "off"}}, log=lambda *a: None)
        return ep["cast"][kind]

    def test_your_verified_prop_beats_the_stock_one(self):
        for kind in ("toaster", "tree"):                     # a stock prop, a set's built-in kind
            mine = {"kind": kind, "name": "Mine", "parts": [{"shape": "box", "size": [1, 1, 1]}], "height": 1.0,
                    "verified": True, "checked": True, "size_checked": True, "check_v": 99}
            self.assertEqual((self.play({kind: mine}, kind).get("def") or {}).get("name"), "Mine", kind)
        self.assertTrue(self.play({"toaster": dict(mine, kind="toaster", verified=False)})["def"].get("stock"))

    def test_a_dress_is_not_the_woman_in_it(self):
        pack = {"id": "p", "name": "P", "models": [{"id": "1", "name": "Female Dress", "folder": "Woman in Dress", "file": "a",
                                                    "format": "glb", "status": "ok", "category": "People",
                                                    "tags": ["dress", "female", "woman"]}]}
        with mock.patch.object(imported, "packs", return_value=[pack]):
            self.assertIsNone(imported.match("dress"))
            self.assertIsNone(imported.match("red_dresses"))
            pack["models"][0]["name"] = "Woman"
            self.assertIsNotNone(imported.match("woman"))


class Pointing(unittest.TestCase):
    def shots(self, *later):
        d = autodirect.direct("I found something.\n[+cactus appear object] Look, a cactus!\n" + "\n".join(later), set_name="park",
                              title="t", beat_words=0, simple=True)
        to = next(e["to"] for s in d["shots"] for e in s.get("events") or [] if e["who"] == "cactus")
        return to, [s for s in d["shots"] if s.get("action") == "point" and any(s["line"] in ln for ln in later)]

    def test_she_points_at_the_thing_on_stage(self):
        to, pts = self.shots("[point] That cactus judges me.", "[point] And it never blinks.")
        self.assertEqual([s.get("at") for s in pts], [to, to])

    def test_not_at_it_when_it_is_gone_or_not_meant(self):
        self.assertEqual([s.get("at") for s in self.shots("[point] You know who you are.")[1]], [None])
        self.assertEqual([s.get("at") for s in self.shots("Bye cactus, I said.", "So long to you.",
                                                          "[+cactus vanish, point] It was nice.")[1]], [None])


class GrowingIn(unittest.TestCase):
    def test_only_the_samples_of_someone_popping_up_are_left_out(self):
        g = blender_faces._growing
        self.assertEqual(g([0, 0, 0.2, 0.7, 1.1, 1.0, 1.0]), 4)      # pops up mid-shot, a little too big at first
        self.assertEqual(g([0.1, 0.6, 1.0, 1.0]), 2)                 # ... right at the cut
        self.assertEqual(g([1.0, 1.0, 1.0, 0.5, 0.0]), 0)            # there, then gone
        self.assertEqual(g([1.0, 1.0, 1.5, 2.0]), 0)                 # there, then grows (a ghost, "it grows")
        self.assertEqual(g([0.0, 0.0]), 0)
        self.assertEqual(g([1.0]), 0)


class InBlender(unittest.TestCase):
    """blender_build can't be imported here: one function by itself, the rest was looked at in built scenes."""
    def test_a_camera_is_behind_neither_the_seat_nor_the_fall(self):
        from types import SimpleNamespace as V
        src = (ROOT / "pipeline" / "blender_build.py").read_text(encoding="utf-8")
        ns = {}
        exec(re.search(r"def _behind_seat\(.*?\n\n\n", src, re.S).group(0), ns)
        seat, fall = V(x=0, y=-1), V(x=1, y=0)
        self.assertFalse(ns["_behind_seat"](V(x=2, y=2), []))
        self.assertTrue(ns["_behind_seat"](V(x=2, y=2), [seat, fall]))        # behind her seat
        self.assertTrue(ns["_behind_seat"](V(x=-2, y=-2), [seat, fall]))      # at the faller's feet
        self.assertFalse(ns["_behind_seat"](V(x=2, y=-2), [seat, fall]))

    def test_nothing_is_placed_by_a_hash_that_changes_every_run(self):
        for f in (ROOT / "pipeline").glob("blender_*.py"):
            self.assertIsNone(re.search(r"(?<![\w.])hash\((?!\) )", f.read_text(encoding="utf-8")), f.name)


class CallScreen(unittest.TestCase):
    def test_captions_stay_above_the_is_speaking_band(self):
        import settings as S
        shots = [{"line": "Hello there", "talk": 1.5, "lead": 0.1, "camera": "closeup", "phone": "call"}]
        timing = {"fps": 30, "total_frames": 60, "shots": [{"f0": 1, "n": 60}]}
        margins = {}
        for style in R.CAPTION_STYLES:
            with tempfile.TemporaryDirectory() as d:
                p = Path(d) / "c.ass"
                R.write_captions(p, {"title": ""}, shots, timing, [216, 384],
                                 S.deep_merge(S.DEFAULTS["captions"], {"style": style}), {})
                text = p.read_text(encoding="utf-8")
            margins[style] = {r.split(",")[7] for r in text.splitlines() if r.startswith("Dialogue:") and ",Caption," in r}
        self.assertEqual(margins["gradient"], {"65"})            # 0.17 of 384: the band is 0.15
        self.assertEqual((margins["phrase"], margins["boxed"]), ({"0"}, {"0"}))      # already higher: as they were


if __name__ == "__main__":
    unittest.main()
