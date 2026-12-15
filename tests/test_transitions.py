import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import run_episode as R  # noqa: E402
import sentence_text as ST  # noqa: E402
import settings as S  # noqa: E402
import transitions as TR  # noqa: E402


def video(*shots):
    """(line, seconds, lead, talk, group, set) -> shots, tshots at 24 fps."""
    out, ts, f = [], [], 1
    for line, sec, lead, talk, group, sid in shots:
        out.append({"line": line, "lead": lead, "talk": talk, "beat_group": group, "set": sid})
        ts.append({"f0": f, "n": round(sec * 24)})
        f += round(sec * 24)
    return out, ts


class Cuts(unittest.TestCase):
    def test_only_between_lines(self):
        s, t = video(("a", 2, .15, 1.6, 0, "x"), ("b", 2, 0, 1.6, 0, "x"), ("c", 2, .15, 1.6, 1, "x"))
        c = TR.cuts(s, t, 24, 0.15)
        self.assertEqual([round(x["t"], 3) for x in c], [4.0])
        self.assertEqual(c[0]["kind"], "smear")

    def test_a_new_place_is_blocks(self):
        s, t = video(("a", 2, .15, 1.6, 0, "x"), ("b", 2, .15, 1.6, 1, "y"))
        self.assertEqual(TR.cuts(s, t, 24, 0.15)[0]["kind"], "blocks")

    def test_a_shot_without_a_set_is_in_the_episodes(self):
        s, t = video(("a", 2, .15, 1.6, 0, None), ("b", 2, .15, 1.6, 1, "x"), ("c", 2, .15, 1.6, 2, None))
        self.assertEqual([c["kind"] for c in TR.cuts(s, t, 24, 0.15, "x")], ["smear", "smear"])

    def test_never_over_speech(self):
        s, t = video(("a", 2, .15, 1.80, 0, "x"), ("b", 2, .10, 1.6, 1, "x"))
        c = TR.cuts(s, t, 24, 0.15)[0]
        self.assertGreaterEqual(c["a"], 1.95 - 1e-6)
        self.assertLessEqual(c["b"], 2.10 + 1e-6)

    def test_no_pause_no_effect(self):
        s, t = video(("a", 2, .15, 1.85, 0, "x"), ("b", 2, .02, 1.6, 1, "x"))
        self.assertEqual(TR.cuts(s, t, 24, 0.15), [])

    def test_words_running_over_the_cut(self):
        s, t = video(("a", 2, .15, 1.95, 0, "x"), ("b", 2, .15, 1.6, 1, "x"))
        self.assertEqual(TR.cuts(s, t, 24, 0.15), [])

    def test_one_line_and_silent_shots(self):
        s, t = video(("a", 2, .15, 1.6, None, "x"))
        self.assertEqual(TR.cuts(s, t, 24, 0.15), [])
        s, t = video(("", 1, 0, 0, None, "x"), ("b", 2, .15, 1.6, None, "x"))
        self.assertEqual(len(TR.cuts(s, t, 24, 0.15)), 1)


class Effects(unittest.TestCase):
    CUT = {"t": 2.0, "a": 1.85, "b": 2.15}

    def test_smear_is_horizontal_and_bounded(self):
        f = TR.smear_filters([dict(self.CUT, kind="smear")], 24)
        self.assertTrue(any(x.startswith("gblur") and "sigmaV=0" in x for x in f))
        self.assertTrue(all("enable=" in x for x in f))
        self.assertEqual(TR.smear_filters([dict(self.CUT, kind="blocks")], 24), [])

    def test_ffmpeg_accepts_it(self):
        f = TR.smear_filters([dict(self.CUT, kind="smear")], 24)
        r = subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=216x384:r=24:d=3",
                            "-vf", ",".join(f), "-f", "null", "-"], capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stderr.strip()), (0, ""))

    def test_blocks_stay_in_their_time(self):
        ls = TR.block_lines([dict(self.CUT, kind="blocks")], [216, 384], 24)
        self.assertTrue(ls)
        self.assertEqual(ls, TR.block_lines([dict(self.CUT, kind="blocks")], [216, 384], 24))
        self.assertEqual(TR.block_lines([dict(self.CUT, kind="smear")], [216, 384], 24), [])

    def test_no_frame_outlives_the_pause(self):
        for a, b in ((1.85, 2.15), (1.95, 2.10), (2.0, 2.15), (1.85, 2.0)):
            fr = TR._frames({"t": 2.0, "a": a, "b": b}, 24)
            self.assertTrue(fr)
            for f, _ in fr:
                self.assertGreaterEqual(f / 24, a - 1e-6)
                self.assertLessEqual((f + 1) / 24, b + 1e-6)

    def test_a_pause_shorter_than_a_frame_each_side(self):
        for kind in ("smear", "blocks"):
            c = [{"t": 2.0, "a": 1.96, "b": 2.04, "kind": kind}]
            self.assertEqual(TR.smear_filters(c, 24) + TR.block_lines(c, [216, 384], 24), [])

    def test_the_blocks_cover_the_frame_at_the_cut(self):
        def seen(ls, at):
            out = set()
            for ln in ls:
                a, b = (float(x.split(":")[2]) for x in ln.split(",")[1:3])
                if a <= at < b:
                    out.add(re.search(r"\\pos\((\d+),(\d+)\)", ln).groups())
            return len(out)
        for W, H in ((216, 384), (540, 960)):
            ls = TR.block_lines([dict(self.CUT, kind="blocks")], [W, H], 24)
            n = [seen(ls, f / 24) for f in range(44, 52)]
            full = 12 * -(-H // (W // 12))
            self.assertEqual((n[3], n[4]), (full, full))             # the last frame before the cut, the first after it
            self.assertEqual((n[0], n[-1]), (0, 0))
            self.assertTrue(0 < n[1] < n[2] < full and full > n[5] > n[6] > 0)


class Sparkle(unittest.TestCase):
    W = [{"t": 1.0, "role": "key"}, {"t": 1.5, "role": "big"}, {"t": 4.0, "role": "key"}, {"t": 4.2, "role": "small"}]

    def test_big_beats_key_and_gap(self):
        self.assertEqual(ST.sparkles(self.W), [(1.5, 0.5), (4.0, 0.18)])

    def test_modes(self):
        self.assertEqual(ST.sparkles(self.W, "big"), [(1.5, 0.5)])
        self.assertEqual(ST.sparkles(self.W, "off"), [])

    def test_not_on_another_sound(self):
        self.assertEqual(ST.sparkles(self.W, taken=[1.4]), [(1.0, 0.18), (4.0, 0.18)])


class Wired(unittest.TestCase):
    def ass(self, style):
        s, t = video(("One two three four", 2, .15, 1.6, 0, "x"), ("Five six seven eight", 2, .15, 1.6, 1, "y"))
        timing = {"fps": 24, "total_frames": 96, "shots": t}
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "c.ass"
            R.write_captions(p, {"shots": s, "set": "x"}, s, timing, [216, 384],
                             S.deep_merge(S.DEFAULTS["captions"], {"style": style}), {})
            return p.read_text(encoding="utf-8")

    def test_blocks_only_with_sentence_text(self):
        self.assertIn("Dialogue: 60,", self.ass("build"))
        self.assertNotIn("Dialogue: 60,", self.ass("phrase"))


if __name__ == "__main__":
    unittest.main()
