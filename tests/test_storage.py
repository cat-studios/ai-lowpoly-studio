"""Settings -> Free up disk space (web/storage_web.py): what it counts and what its buttons remove.
python -m unittest discover tests"""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "web"))
import storage_web as W  # noqa: E402

FILES = {"build/a/frames/0001.png": 10, "build/a/frames/sub/0002.png": 5, "build/a/scene1/frames/0001.png": 7,
         "build/a/scene.blend": 100, "build/a/timing.json": 3, "build/tts_cache/x.wav": 40, "build/igpost/a.mp4": 9,
         "output/a.mp4": 50, "output/a_cover.jpg": 2, "output/previous/a-1.mp4": 20, "output/.trash/old.mp4": 30,
         "sets/s.json": 4, "sets/s.png": 6, "sets/.hidden.json": 1, "sets/.trash/t.json": 8, "assets/props/p.json": 2}


class Disk(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for name, size in FILES.items():
            p = self.root / name
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b"x" * size)

    def left(self):
        return {p.relative_to(self.root).as_posix() for p in self.root.rglob("*") if p.is_file()}

    def test_sizes(self):
        r = W.report(self.root)
        self.assertEqual({g["key"]: (g["bytes"], g["files"]) for g in r["groups"]},
                         {"frames": (122, 4), "previous": (20, 1), "trash": (38, 2), "generated": (12, 3), "tts": (40, 1), "videos": (50, 1)})
        self.assertEqual(r["total"], 282)
        self.assertEqual(W.group(self.root, "trash")["parts"], [{"path": "output/.trash", "bytes": 30, "files": 1},
                                                                 {"path": "sets/.trash", "bytes": 8, "files": 1}])
        self.assertEqual(self.left(), set(FILES))                    # looking removes nothing
        with tempfile.TemporaryDirectory() as empty:
            self.assertEqual(W.report(empty)["total"], 0)

    def test_the_buttons(self):
        self.assertEqual(W.clean(self.root, "frames")["freed"], 122)
        now = {n for n in FILES if "frames" not in n and "scene.blend" not in n}
        self.assertEqual(self.left(), now)
        self.assertEqual(W.clean(self.root, "previous")["freed"], 0)
        self.assertEqual(len(list((self.root / "output/.trash").glob("a-1-trashed-*.mp4"))), 1)
        self.assertEqual(W.clean(self.root, "trash")["freed"], 58)
        self.assertEqual(self.left(), {n for n in now if ".trash" not in n and "previous" not in n})
        for bad in ("tts", "videos", "", "igpost"):
            with self.assertRaises(ValueError):
                W.clean(self.root, bad)


if __name__ == "__main__":
    unittest.main()
