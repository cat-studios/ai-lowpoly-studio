"""Pictures on cue in the render: places, the file written back, the text beside them.  python -m unittest discover tests"""
import contextlib
import copy
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import blender_visuals as BV  # noqa: E402
import review  # noqa: E402
import run_episode as R  # noqa: E402
import visuals  # noqa: E402
from test_sentence_text import RES, SMALL, shots_of, tops  # noqa: E402
import sentence_text as ST  # noqa: E402

MEDIUM = {"main": [[0, 0.35, 0.25, 0.27, 0.65, 0.48], [8, 0.36, 0.24, 0.26, 0.66, 0.47]]}


def pic(**more):
    return {"kind": "picture", "subject": "a volcano", "word": "volcano", "where": "auto", **more}


class FloatBox(unittest.TestCase):
    def box(self, faces, aspect=1.0, smallest=0.22, side=None):
        got = BV.float_box(faces, aspect, smallest, side)
        if got:
            left, top, right, bottom = got
            self.assertGreaterEqual(right - left, smallest - 1e-6)
            self.assertAlmostEqual((right - left) * 9 / ((bottom - top) * 16), aspect, 5)       # never stretched
            self.assertTrue(0 < left and right < 1 and 0 < top and bottom <= 0.5 + 1e-9, got)
            for pts in faces.values():
                for _, l, ears, _, r, chin in pts:
                    self.assertFalse(left < r and right > l and top < chin and bottom > ears, got)
        return got

    def test_one_face(self):
        for aspect, smallest in ((1, 0.22), (4 / 3, 0.22), (0.5, 0.22), (3, 0.4), (1.6, 0.4)):
            with self.subTest(aspect):
                self.assertTrue(self.box(MEDIUM, aspect, smallest))
        self.assertTrue(self.box({}))                                                   # nobody in the picture

    def test_the_side_with_more_room(self):
        left = {"main": [[0, 0.1, 0.2, 0.22, 0.4, 0.45]]}
        right = {"main": [[0, 0.6, 0.2, 0.22, 0.9, 0.45]]}
        self.assertGreater(self.box(left)[0], 0.4)
        self.assertLess(self.box(right)[2], 0.6)

    def test_forced_side(self):
        for faces in (MEDIUM, {"main": [[0, 0.3, 0.2, 0.22, 0.6, 0.45]]}, {"main": [[0, 0.1, 0.35, 0.37, 0.4, 0.6]]}):
            a, b = self.box(faces, side="left"), self.box(faces, side="right")
            self.assertLess(a[0] + a[2], b[0] + b[2])
        self.assertLessEqual(sum(self.box(MEDIUM, side="left")[::2]) / 2, 0.51)

    def test_a_guest(self):
        both = {"main": [[0, 0.1, 0.3, 0.32, 0.35, 0.5]], "Tom": [[0, 0.65, 0.25, 0.27, 0.9, 0.5]]}
        self.assertTrue(self.box(both))
        self.assertTrue(self.box({**both, "Ann": []}))

    def test_every_measured_frame_counts(self):
        walk = {"main": [[f, 0.05 + f / 20, 0.3, 0.32, 0.25 + f / 20, 0.5] for f in range(14)]}
        self.assertLessEqual(self.box(walk)[3], 0.3)                                     # she crosses: above her

    def test_smaller_until_it_fits_then_nothing(self):
        far, near = self.box({"main": [[0, 0.45, 0.3, 0.3, 0.55, 0.4]]}), self.box({"main": [[0, 0.3, 0.02, 0.1, 0.7, 0.6]]})
        self.assertGreater(far[2] - far[0], near[2] - near[0])
        self.assertIsNone(BV.float_box({"main": [[0, 0.1, 0.0, 0.05, 0.9, 0.8]]}, 1, 0.22))
        self.assertIsNone(BV.float_box({"main": [[0, 0.3, 0.02, 0.1, 0.7, 0.6]]}, 3, 0.4))


class WriteBack(unittest.TestCase):
    FILE = "assets/visuals/abc.png"

    def run_it(self, disk, meanwhile=None, bookend=False, kind="picture", give=None, write=True):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(visuals, "draw") as draw:
            path = Path(d) / "ep.json"
            path.write_text(json.dumps(disk), encoding="utf-8-sig")
            ep = copy.deepcopy(disk)
            if bookend:
                ep["shots"].insert(0, {"line": "", "bookend": True, "duration": 1.3})

            def drawn(visual, line, *a, **k):
                if meanwhile:
                    path.write_text(json.dumps(meanwhile), encoding="utf-8")
                visual["kind"] = kind
                return give(line) if give else self.FILE
            draw.side_effect = drawn
            with contextlib.redirect_stdout(io.StringIO()):
                R.make_visuals(ep, path if write else None)
            return ep, json.loads(path.read_text(encoding="utf-8-sig"))

    def test_lands_on_its_own_shot_past_a_bookend(self):
        disk = {"shots": [{"line": "Hi there."}, {"line": "A volcano sleeps.", "visual": pic()}, {"line": "Bye."}]}
        ep, got = self.run_it(disk, bookend=True)
        self.assertEqual(ep["shots"][2]["visual"]["file"], self.FILE)
        self.assertTrue(ep["shots"][2]["visual_on"]["pop"])
        self.assertEqual(got, {"shots": [disk["shots"][0], {**disk["shots"][1], "visual": pic(file=self.FILE)}, disk["shots"][2]]})

    def test_the_new_kind_goes_along(self):
        got = self.run_it({"shots": [{"line": "A volcano sleeps.", "visual": pic(kind="icon")}]})[1]
        self.assertEqual(got["shots"][0]["visual"], pic(file=self.FILE))

    def test_an_edit_made_meanwhile_is_kept(self):
        disk = {"title": "a", "shots": [{"line": "A volcano sleeps.", "visual": pic()}, {"line": "The volcano woke.",
                                                                                          "visual": pic(subject="lava")}]}
        now = {"title": "b", "shots": [{"line": "New."}, {"line": "The volcano woke.", "visual": pic(subject="ash")},
                                       {"line": "A volcano sleeps.", "visual": pic(side="left")}]}
        got = self.run_it(disk, now)[1]
        now["shots"][2]["visual"]["file"] = self.FILE
        self.assertEqual(got, now)
        mine = {"shots": [{"line": "A volcano sleeps.", "visual": pic(file="assets/visuals/mine.png")}]}        # uploaded meanwhile
        self.assertEqual(self.run_it(disk, mine)[1], mine)

    def test_words_and_removals_stay_out(self):
        for subject, word in (("a volcano", "volcano"), ("a sea", "sea")):
            disk = {"shots": [{"line": f"The {word} is calm.", "visual": pic(subject=subject, word=word)}]}
            ep, got = self.run_it(disk, give=lambda line: None)
            self.assertEqual(got, disk)
            self.assertNotEqual(ep["shots"][0].get("visual"), disk["shots"][0]["visual"])

    def test_one_refused_for_its_sentence_isnt_given_the_others_file(self):
        disk = {"shots": [{"line": "A volcano sleeps.", "visual": pic()}, {"line": "No volcano here.", "visual": pic()}]}
        got = self.run_it(disk, give=lambda line: None if "No" in line else self.FILE)[1]
        self.assertNotIn("file", got["shots"][1]["visual"])

    def test_not_in_a_preview(self):
        disk = {"shots": [{"line": "A volcano sleeps.", "visual": pic()}]}
        ep, got = self.run_it(disk, write=False)
        self.assertEqual((got, ep["shots"][0]["visual"]["file"]), (disk, self.FILE))

    def test_odd_visuals_and_a_broken_file_never_end_a_render(self):
        for odd in ("x", [1], None, {}, pic(kind=["icon"]), pic(kind="number", file=["a"], word="none")):
            self.assertNotIn("visual_on", self.run_it({"shots": [{"line": "A volcano.", "visual": odd}]})[0]["shots"][0])
        ep = {"shots": [{"line": "A volcano.", "visual": pic()}]}
        with tempfile.TemporaryDirectory() as d, mock.patch.object(visuals, "draw", return_value=self.FILE), \
                contextlib.redirect_stdout(io.StringIO()):
            (Path(d) / "e.json").write_text("{half", encoding="utf-8")
            R.make_visuals(ep, Path(d) / "e.json")
            self.assertEqual((Path(d) / "e.json").read_text(encoding="utf-8"), "{half")
        self.assertIn("visual_on", ep["shots"][0])

    def test_timing_that_fails_shows_nothing(self):
        def half(shots):
            shots[0]["visual_on"] = {}
            raise TypeError("odd")
        with mock.patch.object(visuals, "set_times", half):
            ep, got = self.run_it({"shots": [{"line": "A volcano sleeps.", "visual": pic()}]})
        self.assertNotIn("visual_on", ep["shots"][0])
        self.assertEqual(got["shots"][0]["visual"]["file"], self.FILE)

    def test_an_old_visual_on_goes(self):
        ep = {"shots": [{"line": "Hi.", "visual_on": {"t0": 0}}]}
        R.make_visuals(ep)
        self.assertEqual(ep, {"shots": [{"line": "Hi."}]})

    def test_without_a_visual_nothing_changes(self):
        ep = {"shots": [{"line": "Hi there.", "duration": 2.0}, {"line": "", "duration": 1.0}]}
        was = copy.deepcopy(ep)
        R.make_visuals(ep, "nowhere.json")
        self.assertEqual(ep, was)


class Text(unittest.TestCase):
    def words(self, shots, timing, boxes=()):
        return ST.plan(shots, timing, RES, "Arial Black", SMALL, 0.15, boxes)

    def test_no_big_word_and_no_stamp_beside_a_picture(self):
        s, t = shots_of("The volcano sleeps under seven frozen mountains.", "But nothing there is ever asleep.",
                        "It wakes every single morning hungry.")
        roles = lambda: {n: {w["role"] for w in self.words(s, t) if w["line"] == n} for n in range(3)}     # noqa: E731
        self.assertIn("big", roles()[0])
        self.assertIn("stamp", roles()[1])
        for k in range(3):
            s[k]["visual_on"] = {}
            self.assertTrue(roles()[k] & {"big", "stamp"})
            s[k]["visual_on"] = {"t0": 1}
        self.assertFalse(set().union(*roles().values()) & {"big", "stamp"})

    def test_any_shot_of_the_sentence_counts(self):
        s, t = shots_of("The volcano sleeps under", "seven frozen mountains.")
        s[0]["beat_group"] = s[1]["beat_group"] = 1
        self.assertIn("big", {w["role"] for w in self.words(s, t)})
        s[1]["visual_on"] = {"t0": 0}
        self.assertNotIn("big", {w["role"] for w in self.words(s, t)})
        s, t = shots_of("The volcano sleeps under seven frozen mountains.", "")          # a silent last beat
        s[0]["beat_group"] = s[1]["beat_group"] = 1
        s[1]["visual_on"] = {"t0": 0}
        self.assertNotIn("big", {w["role"] for w in self.words(s, t)})

    def boxes(self, visual, camera="medium", **more):
        s, t = shots_of("The volcano sleeps.", camera=camera)
        s[0].update(more)
        t["shots"][0].update(face={}, visual={"shown": 1, "boxes": visual})
        return R.text_boxes({"shots": s}, s, t), s, t

    def test_text_keeps_off_the_box(self):
        got, s, t = self.boxes([[0, 0.1, 0.35, 0.9, 0.5], [12, 0.1, 0.35, 0.9, 0.55]])
        self.assertEqual(got[-1][1], 2.5)                                                # to the shot's end
        self.assertTrue(got[-1][0] <= 0.5 and got[-1][6] > 0.55 and got[-1][3] < 0.35)
        free, words = tops(self.words(s, t)), self.words(s, t, got)
        self.assertNotEqual(free, tops(words))
        self.assertTrue(all(w["y"] >= 0.55 * RES[1] or w["y"] + w["size"] <= 0.35 * RES[1] for w in words))

    def test_a_small_box_is_no_head(self):
        """A head filmed from afar sends the words over it; a picture doesn't."""
        got = self.boxes([[0, 0.1, 0.45, 0.9, 0.5]])[0]
        self.assertTrue(all(ears == top for _, _, _, ears, top, _, _ in got))

    def test_bent_with_the_fisheye(self):
        box = [[0, 0.1, 0.1, 0.3, 0.2]]
        flat, bent = self.boxes(box)[0][0], self.boxes(box, "fisheye")[0][0]
        self.assertNotAlmostEqual(flat[2], bent[2], 2)
        self.assertAlmostEqual(bent[2] + R.FACE_GAP[0], min(R._bulge(0.1, y)[0] for y in (0.1, 0.15, 0.2)))
        self.assertEqual(bent[3], bent[4])

    def test_an_hp_bar_grows_heads_only(self):
        flat, hp = self.boxes([[0, 0.1, 0.3, 0.4, 0.4]])[0][0], self.boxes([[0, 0.1, 0.3, 0.4, 0.4]], hud=[{"kind": "hp"}])[0][0]
        self.assertEqual(flat, hp)


class After(unittest.TestCase):
    def test_scenes_put_together_keep_it(self):
        tm = {"f0": 5, "n": 9, "cam": "x", "visual": {"shown": 1, "boxes": []}, "face": {}}
        self.assertEqual(R.measured(tm), {"visual": tm["visual"], "face": {}})

    def still(self, on, n=10):
        with tempfile.TemporaryDirectory() as d:
            frames = Path(d) / "frames"
            frames.mkdir()
            for f in range(1, 31):
                (frames / f"f_{f:04d}.png").write_text(str(f))
            shot = {"line": "x", **({"visual_on": on} if on else {})}
            R.write_storyboard({"shots": [{"line": "a"}, shot]}, {"fps": 2, "shots": [{"f0": 1, "n": 4}, {"f0": 5, "n": n}]},
                               frames, Path(d) / "out")
            return int((Path(d) / "out" / "shot_02.png").read_text()) - 5

    def test_storyboard_waits_for_the_picture(self):
        self.assertEqual(self.still(None), 5)
        self.assertEqual(self.still({"t0": 1.0, "pop": True}), 5)
        self.assertEqual(self.still({"t0": 3.1, "pop": True}), 7)                        # 3.35 s = the 8th frame
        self.assertEqual(self.still({"t0": 4.9, "pop": True}), 9)                        # its last one at the latest

    def issues(self, *shown):
        ep = {"shots": [{"visual_on": {"t0": 0, "t1": 1}} for _ in shown] + [{}]}
        timing = {"shots": [{"f0": 1, "n": 9, **({} if s is None else {"visual": {"shown": s, "boxes": []}})} for s in shown] + [None]}
        out = []
        review.visual_issues(ep, timing, out)
        return ep, out

    def test_a_hidden_picture_is_a_warning_without_a_redo(self):
        ep, out = self.issues(1, 0.49, 0.5, None, 0)
        self.assertEqual([(i["level"], i["shots"]) for i in out], [("warn", [2, 5])])
        self.assertEqual(review.fix_plan(ep, out), {})
        self.assertEqual(self.issues(1, 1)[1], [])

    def test_part_of_the_check(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(review, "visual_issues", wraps=review.visual_issues) as v, \
                contextlib.redirect_stdout(io.StringIO()):
            review.check({"shots": []}, {"fps": 24, "shots": [], "total_frames": 0}, d, Path(d) / "x.mp4", {})
            v.assert_called_once()


if __name__ == "__main__":
    unittest.main()
