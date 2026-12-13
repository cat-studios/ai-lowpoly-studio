"""The video editor's timeline data (web/videos_web.py timeline): the render's per-shot timing, else the newest
storyboard / rough preview from build/<name>__preview.  python -m unittest discover tests"""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "web"))
sys.path.insert(0, str(ROOT / "pipeline"))
import server  # noqa: E402,F401
import videos_web  # noqa: E402


def write(p, obj):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj), encoding="utf-8")


class Timeline(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.ep = root / "episodes" / "demo.json"
        write(self.ep, {"shots": [{"line": "Hi there"}, {"line": "Bye"}]})
        self.out = root / "output"
        self.out.mkdir()
        sv = videos_web.SV
        self.patch = mock.patch.multiple(sv, ROOT=root, OUTPUT=self.out)
        self.patch.start()
        self.root = root

    def tearDown(self):
        self.patch.stop()
        self.tmp.cleanup()

    def build(self, folder):
        write(folder / "timing.json", {"fps": 10, "shots": [{"f0": 1, "n": 20}, {"f0": 21, "n": 10}]})
        write(folder / "resolved.json", {"shots": [{"lead": 0.85, "talk": 0.9, "word_t": [0, 0.4], "sfx": "pop"}, {"lead": 0.15, "talk": 0.3}]})

    def test_nothing_made_yet(self):
        t = videos_web.timeline(self.ep)
        self.assertEqual((t["video"], t["shots"], t["rendered"]), (None, [], False))

    def test_storyboard_when_there_is_no_render(self):
        self.build(self.root / "build" / "demo__preview")
        write(self.out / "previews" / "demo" / "storyboard.json", {"shots": [{"image": "shot_01.png"}, {"image": "shot_02.png"}]})
        t = videos_web.timeline(self.ep)
        self.assertEqual(t["src"], "storyboard")
        self.assertIsNone(t["video"])
        self.assertTrue(t["pics"][1].startswith("/media/previews/demo/shot_02.png"))
        self.assertEqual(t["shots"][0], {"shot": 0, "tile": 0, "start": 0.0, "end": 2.0, "lead": 0.85, "talk": 0.9,
                                         "word_t": [0, 0.4], "sfx": "pop"})
        self.assertEqual(t["shots"][1]["start"], 2.0)

    def test_render_first_and_preview_on_request(self):
        self.build(self.root / "build" / "demo")
        (self.out / "demo.mp4").write_bytes(b"x")
        self.build(self.root / "build" / "demo__preview")
        (self.out / "previews").mkdir()
        (self.out / "previews" / "demo_rough.mp4").write_bytes(b"x")
        t = videos_web.timeline(self.ep)
        self.assertEqual((t["src"], t["rendered"]), ("render", True))
        self.assertTrue(t["video"].startswith("/media/demo.mp4"))
        r = videos_web.timeline(self.ep, "preview")
        self.assertEqual(r["src"], "rough")
        self.assertTrue(r["video"].startswith("/media/previews/demo_rough.mp4"))


if __name__ == "__main__":
    unittest.main()
