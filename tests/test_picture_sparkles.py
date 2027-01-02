"""Squares and a sparkle as a picture on cue pops in.  python -m unittest discover tests"""
import copy
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import run_episode as R  # noqa: E402
import sentence_text as ST  # noqa: E402
import settings as S  # noqa: E402

BOX = [0.05, 0.15, 0.3, 0.3]


def video(pop=1.0, shown=1, sfx=None, sfx_at=None):
    """Two lines of 4 s at 24 fps; the first has a picture from `pop` on, None = no picture."""
    shots = [{"line": "Your nose picks your perfect match", "lead": .15, "talk": 3.5, "duration": 4.0, "beat_group": k, "sfx": ""} for k in (0, 1)]
    tms = [{"f0": 1 + 96 * k, "n": 96, "face": {"main": [[0, 0.35, 0.2, 0.22, 0.65, 0.45]]}} for k in (0, 1)]
    if pop is not None:
        shots[0]["visual_on"] = {"kind": "icon", "t0": pop, "t1": 4.0, "pop": True}
        tms[0]["visual"] = {"shown": shown, "side": "left", "boxes": [[f, *BOX] for f in range(int(pop * 24), 96, 2)] if shown else []}
    if sfx:
        shots[0].update(sfx=sfx, sfx_at=sfx_at)
    return {"title": "", "shots": shots, "cues": False}, {"fps": 24, "total_frames": 192, "shots": tms}


def cap(style):
    return S.deep_merge(S.DEFAULTS["captions"], {"style": style})


class PictureSparkles(unittest.TestCase):
    def sounds(self, style="phrase", path=lambda slot: "x.wav", sx=None, **more):
        ep, tm = video(**more)
        with mock.patch.object(R.sfxlib, "path_for", path):
            return R.episode_sounds(ep, ep["shots"], tm, (216, 384), cap(style), {}, {**S.DEFAULTS["sfx"], **(sx or {})})

    def test_none_in_a_scary_story(self):
        for kind, there in (("claim", True), ("mystery", False)):
            ep, tm = video()
            ep["case_file"] = {"kind": kind}
            ep["shots"][1].update(line="It was magic", sfx="sparkle", sfx_auto=True)            # (a word's own sparkle goes too)
            with mock.patch.object(R.sfxlib, "path_for", lambda slot: "x.wav"):
                got = lambda: [s for s, *_ in R.episode_sounds(ep, ep["shots"], tm, (216, 384), cap("phrase"), {}, S.DEFAULTS["sfx"])]      # noqa: E731
                self.assertEqual("sparkle" in got(), there, kind)
                self.assertEqual(bool(R.picture_pops(ep, ep["shots"], tm)[0]), there, kind)
                ep["shots"][1].pop("sfx_auto")                                                     # [sfx: sparkle] in the script stays
                self.assertIn("sparkle", got(), kind)

    def squares(self, style="phrase", res=(216, 384), **more):
        ep, tm = video(**more)
        with tempfile.TemporaryDirectory() as d:
            R.write_captions(Path(d) / "c.ass", ep, ep["shots"], tm, res, cap(style), {})
            text = (Path(d) / "c.ass").read_text(encoding="utf-8")
        return [ln for ln in text.splitlines() if ln.startswith("Dialogue: 23,") and ",Mark," in ln]

    def test_one_sparkle_as_it_pops_in(self):
        self.assertEqual([(s, round(t, 2), round(v, 2)) for s, t, v in self.sounds()], [("sparkle", 1.0, 0.3)])
        self.assertEqual(self.sounds(pop=None), [])
        self.assertEqual(self.sounds(shown=0), [])
        self.assertEqual(len(self.sounds(sx={"sparkle": "big"})), 1)
        self.assertEqual(self.sounds(sx={"sparkle": "off"}), [])
        self.assertEqual(self.sounds(path=lambda slot: None), [])
        self.assertAlmostEqual(self.sounds(sx={"volume": 0.275})[0][2], 0.15)

    def test_one_for_the_picture_and_the_text_together(self):
        got = [t for s, t, _ in self.sounds("build") if s == "sparkle"]
        self.assertEqual(len(got), 1)
        self.assertGreater(got[0], 4)                                     # no turn: the last one

    def test_beside_other_sounds(self):
        self.assertEqual([s for s, _, _ in self.sounds(sfx="coin", sfx_at=1.2)], ["coin"])
        self.assertEqual([s for s, _, _ in self.sounds(sfx="coin", sfx_at=2.0)], ["coin", "sparkle"])
        for style in ("phrase", "build"):                                 # one the user chose is the only one
            with self.subTest(style):
                got = [t for s, t, _ in self.sounds(style, sfx="sparkle", sfx_at=1.5) if s == "sparkle"]
                self.assertEqual(got, [1.5])

    def test_squares_fly_out_and_miss_her_face(self):
        for style in ("phrase", "build"):
            got = self.squares(style)
            self.assertEqual(len(got), 8)
            self.assertEqual(got, self.squares(style))                    # the same each time
            for ln in got:
                self.assertIn(",0:00:01.00,0:00:01.50,", ln)
                x0, y0, x1, y1 = map(float, re.search(r"move\(([^,]+),([^,]+),([^,]+),([^,]+)", ln).groups())
                self.assertTrue(0.05 * 216 <= x0 <= 0.3 * 216 and 0.15 * 384 <= y0 <= 0.3 * 384, ln)
                self.assertFalse(0.35 * 216 < x1 < 0.65 * 216 and 0.2 * 384 < y1 < 0.45 * 384, ln)
        self.assertEqual(self.squares(pop=None) + self.squares(shown=0), [])
        self.assertTrue(all("0:00:04.00" in ln for ln in self.squares(pop=3.8)))          # gone at the cut

    def test_one_carried_on_has_none(self):
        ep, tm = video()
        ep["shots"][0]["visual_on"]["pop"] = False
        self.assertEqual(R.picture_pops(ep, ep["shots"], tm), ([], []))


if __name__ == "__main__":
    unittest.main()
