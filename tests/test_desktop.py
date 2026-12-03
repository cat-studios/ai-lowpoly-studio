"""Desktop meme style (2026-12-03): her video in a window on a made-up desktop (PurrOS)."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import autodirect as AD   # noqa: E402
import desktop            # noqa: E402
import overlays           # noqa: E402
import templates          # noqa: E402

TIMING = [{"f0": 1 + 24 * k, "n": 24} for k in range(5)]


class Desktop(unittest.TestCase):
    def test_brackets(self):
        p = lambda s: AD.parse_directions(s, ["front"])[0]   # noqa: E731
        self.assertEqual(p("[step_out, blush] Hi")["desk"], False)
        self.assertEqual(p("[step out of the window] Hi")["desk"], False)
        self.assertEqual(p("[desktop: on] Hi")["desk"], True)
        self.assertTrue(p("[drag, angry] Hey")["drag"])
        hud = p("[dialog: Shut down? / All open windows will be closed., scared] No")["hud"]
        self.assertEqual(hud, [{"kind": "dialog", "text": "Shut down?", "sub": "All open windows will be closed."}])

    def test_spans_carry_and_merge(self):
        shots = [{}, {"drag": True, "beat_group": 1}, {"drag": True, "beat_group": 1}, {"desk": False}, {}]
        sp = desktop.spans(shots, TIMING, 24, True)
        self.assertEqual(len(sp), 2)                       # the drag's two beats = one drag; out after shot 3
        self.assertEqual((sp[1]["a"], sp[1]["b"], sp[1]["drag"]), (1.0, 3.0, True))
        self.assertEqual(desktop.spans(shots, TIMING, 24, False), [])
        self.assertTrue(desktop.is_on({"template": "desktop"}, templates.get("desktop")))
        self.assertFalse(desktop.is_on({"desktop": False}, templates.get("desktop")))

    def test_director_carries_drag(self):
        r = AD.direct("[drag, angry] Hey, stop dragging my little window around right now!", "park", title="x",
                      topic=False, beat_words=3)
        self.assertGreater(len(r["shots"]), 1)
        self.assertTrue(all(s.get("drag") for s in r["shots"]))

    def test_ass(self):
        sp = desktop.spans([{}, {"drag": True}], TIMING, 24, True)
        lines = desktop.ass_lines(sp, 216, 384)
        self.assertTrue(any("PurrOS" in x for x in lines))
        self.assertTrue(any(r"\move(" in x for x in lines))          # the chrome follows the drag
        d = overlays.events([{"hud": [{"kind": "dialog", "text": "Shut down?", "sub": "All windows close."}]}],
                            {"fps": 24, "shots": TIMING[:1], "total_frames": 24}, (216, 384), 1.0, 1.0)
        self.assertTrue(any("Shut down?" in x for x in d) and any("Cancel" in x for x in d))

    @unittest.skipUnless(shutil.which("ffmpeg"), "no ffmpeg")
    def test_ffmpeg_takes_it(self):
        sp = desktop.spans([{}, {"drag": True}, {"desk": False}], TIMING, 24, True)
        with tempfile.TemporaryDirectory() as tmp:
            wall = Path(tmp) / "w.png"
            subprocess.run(desktop.wallpaper_cmd("ffmpeg", 216, 384, wall), check=True)
            fc = ";".join(desktop.filters(sp, 216, 384, "[0:v]", "[1:v]", "[out]"))
            r = subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=s=216x384:d=3:r=24",
                                "-loop", "1", "-t", "3.5", "-i", str(wall), "-filter_complex", fc, "-map", "[out]",
                                "-f", "null", "-"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == "__main__":
    unittest.main()
