"""The small leftovers of part 1 (2026-12-16).  python -m unittest discover tests"""
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "pipeline"), str(ROOT / "web")]
import feature_tests  # noqa: E402
import llm_writer as LW  # noqa: E402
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


if __name__ == "__main__":
    unittest.main()
