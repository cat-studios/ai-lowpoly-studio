"""The quick dark flash between lines (2026-12-03)."""
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import run_episode as R   # noqa: E402


class Flash(unittest.TestCase):
    shots = [{"beat_group": 1}, {"beat_group": 1}, {"beat_group": 2}, {}, {"wipe": True}, {"beat_group": 3},
             {"beat_group": 3, "flash": True}, {"flash": False}]
    tshots = [{"f0": 1 + 24 * k} for k in range(8)]

    def test_only_new_lines(self):
        self.assertEqual(R.flash_times(self.shots, self.tshots, 24), [2.0, 3.0, 5.0, 6.0])

    def test_filters(self):
        self.assertEqual(R.flash_filters([], 24), [])
        f = R.flash_filters([2.0, 3.0], 24)
        self.assertEqual(len(f), 2)
        self.assertIn("between(t,1.906,2.052)", f[0])
        self.assertIn("between(t,1.948,2.010)", f[1])

    @unittest.skipUnless(shutil.which("ffmpeg"), "no ffmpeg")
    def test_ffmpeg_takes_it(self):
        chain = ",".join(R.flash_filters([0.5, 1.0], 24) + ["format=yuv420p"])
        r = subprocess.run(["ffmpeg", "-loglevel", "error", "-f", "lavfi", "-i",
                            "testsrc=s=108x192:d=1.5:r=24,format=gbrp", "-vf", chain, "-f", "null", "-"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)


if __name__ == "__main__":
    unittest.main()
