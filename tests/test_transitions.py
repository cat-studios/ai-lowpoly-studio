import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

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

    def test_never_over_a_reaction(self):
        s, t = video(("a", 2, .15, 1.6, 0, "x"), ("b", 3, .70, 1.6, 1, "x"))
        s[1]["react_at"] = 0.05                                     # her gasp plays from here, the line waits for it
        self.assertLessEqual(TR.cuts(s, t, 24, 0.15)[0]["b"], 2.05 + 1e-6)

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
    W = [{"t": 1.0, "role": "key", "line": 0}, {"t": 1.5, "role": "big", "line": 0},
         {"t": 4.0, "role": "key", "line": 1}, {"t": 4.2, "role": "small", "line": 1}]

    def test_big_beats_key(self):
        self.assertEqual(ST.sparkles(self.W), [(1.5, 0.3), (4.0, 0.12)])

    def test_once_per_line(self):
        w = [{"t": t, "role": r, "line": n} for t, r, n in
             ((0, "key", 0), (2, "key", 0), (4, "key", 0), (6, "key", 1), (8, "stamp", 1), (10, "key", 1))]
        self.assertEqual(ST.sparkles(w), [(0, 0.12), (8, 0.3)])

    def test_the_gap_between_lines(self):
        w = [{"t": 1.0, "role": "key", "line": 0}, {"t": 2.0, "role": "big", "line": 1}]
        self.assertEqual(ST.sparkles(w), [(2.0, 0.3)])

    def test_modes(self):
        self.assertEqual(ST.sparkles(self.W, "big"), [(1.5, 0.3)])
        self.assertEqual(ST.sparkles(self.W, "off"), [])

    def test_a_line_whose_word_meets_another_sound_has_none(self):
        self.assertEqual(ST.sparkles(self.W, taken=[1.4]), [(4.0, 0.12)])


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

    def sounds(self, style, path=lambda slot: "x.wav"):
        s, t = video(("Your nose picks your perfect match", 2, .85, 1.0, 0, "x"),
                     ("Nobody ever told you about it", 2, .15, 1.6, 1, "y"))
        timing = {"fps": 24, "total_frames": 96, "shots": t}
        with mock.patch.object(R.sfxlib, "path_for", path):
            return [x[0] for x in R.episode_sounds({"shots": s, "set": "x"}, s, timing, [216, 384], S.deep_merge(
                S.DEFAULTS["captions"], {"style": style}), {}, dict(S.DEFAULTS["sfx"], auto=False))]

    def test_transitions_are_silent(self):
        self.assertIn("whoosh", self.sounds("phrase"))
        got = self.sounds("build")
        self.assertNotIn("whoosh", got)
        self.assertIn("cue_open", got)
        self.assertIn("cue_boom", got)

    def test_a_trigger_words_sparkle_is_the_lines_only_one(self):
        s, t = video(("Such a shiny thing", 2, .15, 1.8, 0, "x"),
                     ("that sparkles for nobody tonight", 4, 0, 3.0, 0, "x"),
                     ("Your nose picks your perfect match", 3, .15, 2.5, 1, "x"))
        s[0]["sfx"] = s[1]["sfx"] = "sparkle"
        with mock.patch.object(R.sfxlib, "path_for", lambda slot: "x.wav"):
            timing = {"fps": 24, "total_frames": 216, "shots": t}
            got = R.episode_sounds({"shots": s, "cues": False}, s, timing, [216, 384], S.deep_merge(
                S.DEFAULTS["captions"], {"style": "build"}), {}, S.DEFAULTS["sfx"])
        self.assertEqual([x[0] for x in got], ["sparkle", "sparkle"])
        self.assertTrue(got[0][1] < 2 and got[1][1] > 6, got)                    # one in each line
        self.assertTrue(all(x[2] <= 0.3 + 1e-6 for x in got), got)

    def test_sparkles_only_with_sentence_text_and_a_file(self):
        self.assertIn("sparkle", self.sounds("build"))
        self.assertNotIn("sparkle", self.sounds("phrase"))
        self.assertNotIn("sparkle", self.sounds("build", lambda slot: None if slot == "sparkle" else "x.wav"))


if __name__ == "__main__":
    unittest.main()
