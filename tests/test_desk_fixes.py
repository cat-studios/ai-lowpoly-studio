"""Part 5 Desk, after the first real Desk video (2026-12-19): the monitor only from the picture's word on, years never count
up, the cover finds her at the desk.
python -m unittest discover tests"""
import contextlib
import copy
import io
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
sys.path.insert(0, str(ROOT / "tests"))
import blender_visuals  # noqa: E402
import cover  # noqa: E402
import run_episode as R  # noqa: E402
import visuals  # noqa: E402
from test_desk_seat import blender  # noqa: E402

ALARM = {"kind": "icon", "word": "alarm", "where": "auto", "subject": "alarm"}


def directed(line, duration, visual, camera="desk_front", move="glide"):
    shots = [{"line": line, "camera": camera, "move": move, "beat_group": 1, "action": "idle", "seat": "desk", "lead": 0.0,
              "talk": duration - 0.3, "duration": duration, "visual": dict(visual)}]
    ep = {"title": "", "set": "r_desk_corner", "set_variant": 0, "start": "center", "shots": copy.deepcopy(shots)}
    with contextlib.redirect_stdout(io.StringIO()):
        R.embed_set(ep)
        R.make_visuals(ep, log=lambda m: None)
    return ep["shots"][0]


class MonitorFromItsWord(unittest.TestCase):
    """One shot a line (a method video): on her until the picture comes, then the monitor alone."""

    def test_late_word_stays_on_her_first(self):
        s = directed("Like that potential planet around Barnard's Star? False alarm.", 5.3, ALARM)
        self.assertEqual((s["camera"], s["move"], s["monitor"]), ("desk_front", "glide", True))
        self.assertGreaterEqual(s["visual_on"]["t0"], visuals.MONITOR_AFTER)
        self.assertGreaterEqual(s["duration"] - s["visual_on"]["t0"], visuals.MIN_SHOWN - 1e-6)    # the hold kept

    def test_early_word_the_whole_line(self):
        s = directed("Alarm bells everywhere today.", 2.0, ALARM)
        self.assertEqual((s["camera"], s["move"], s["monitor"]), ("screen", "static", True))

    def spans(self, shots, ns_info):
        ns = blender({"cam_spans"}, SHOTS=shots, shot_info=ns_info, FPS=30, blender_visuals=blender_visuals)
        return [(si, s.get("camera"), s.get("move"), bool(s.get("monitor")), f0, n) for si, s, f0, n in ns["cam_spans"]()]

    def test_blender_cuts_at_the_pictures_frame(self):
        late = {"camera": "desk_front", "move": "glide", "monitor": True, "visual_on": {"t0": 4.07, "t1": 5.27, "pop": True}}
        whole = {"camera": "screen", "move": "static", "monitor": True, "visual_on": {"t0": 0.2, "t1": 2.0, "pop": True}}
        info = [{"f0": 1, "n": 60}, {"f0": 61, "n": 158}, {"f0": 219, "n": 60}]
        got = self.spans([{"camera": "waist"}, late, whole], info)
        self.assertEqual(got, [(0, "waist", None, False, 1, 60),
                               (1, "desk_front", "glide", False, 61, 122), (1, "screen", "static", True, 183, 36),
                               (2, "screen", "static", True, 219, 60)])
        a, _ = blender_visuals.frames(late["visual_on"], 158, 30)
        self.assertEqual(a, 122)                                      # the picture pops on the cut's first frame

    def test_the_picture_is_framed_by_the_monitor_camera(self):
        info = [{"f0": 1, "n": 60}, {"f0": 61, "n": 158}]
        self.assertEqual(blender_visuals.by_shot([("a", 1, 60), ("her", 61, 182), ("monitor", 183, 218)], info),
                         {1: "a", 61: "monitor"})
        self.assertEqual(blender_visuals.by_shot([("a", 1, 60), ("b", 61, 218)], info), {1: "a", 61: "b"})     # as it was

    def test_old_shots_one_span_each_and_untouched(self):
        shots = [{"camera": c} for c in ("waist", "closeup", "screen")]
        before = copy.deepcopy(shots)
        info = [{"f0": 1 + 10 * k, "n": 10} for k in range(3)]
        got = self.spans(shots, info)
        self.assertEqual([g[0] for g in got], [0, 1, 2])
        self.assertEqual(shots, before)


class YearsDontCount(unittest.TestCase):
    def number(self, line, word, value):
        return visuals.clean({"kind": "number", "word": word, "value": value, "count": True, "where": "surface"}, line)

    def test_a_year_is_a_plain_number(self):
        for line, word in (("In 2016 scientists found it.", "2016"), ("Until 2016 nobody knew.", "2016"),
                           ("In 1610 Galileo saw it.", "1610"), ("From 1990 to 2000 it grew.", "1990"),
                           ("From 1990 to 2000 it grew.", "2000"), ("2016 was wild.", "2016"), ("Noted in 1917!", "1917"),
                           ("It wasn't recognized until 2016, though, nya!", "2016"), ("Since 1995 we know more.", "1995"),
                           ("By 2030 there may be more.", "2030"), ("The class of 2016 was late.", "2016"),
                           ("2016. What a year.", "2016")):
            v = self.number(line, word, int(word))
            self.assertEqual(v["value"], int(word), line)
            self.assertNotIn("count", v, line)

    def test_other_numbers_still_count(self):
        for line, word, value in (("We found 6,477 planets.", "6,477", 6477), ("About 2016 planets so far.", "2016", 2016),
                                  ("Some 500 of them.", "500", 500), ("Over 3000 stars.", "3000", 3000),
                                  ("A total of 2016 planets.", "2016", 2016), ("2016 planets.", "2016", 2016),
                                  ("Seen by 2000 people.", "2000", 2000)):
            self.assertTrue(self.number(line, word, value).get("count"), line)


class ReviewHerPart(unittest.TestCase):
    def test_a_late_monitor_cut_checks_her_part(self):
        import review
        tm = {"f0": 615, "n": 158}
        self.assertEqual(review.her_frames({"monitor": True, "camera": "desk_front", "visual_on": {"t0": 4.07}}, tm, 30), 122)
        self.assertEqual(review.her_frames({"monitor": True, "camera": "screen", "visual_on": {"t0": 0.2}}, tm, 30), 0)
        self.assertEqual(review.her_frames({"camera": "waist"}, tm, 30), 158)


class CoverAtTheDesk(unittest.TestCase):
    def test_desk_cameras_are_clear_shots_the_monitor_isnt(self):
        with tempfile.TemporaryDirectory() as tmp:
            frames = Path(tmp)
            for f in range(1, 41):
                (frames / f"f_{f:04d}.png").write_bytes(b"x")
            shots = [{"camera": "desk_front", "seat": "desk"}, {"camera": "desk_close", "seat": "desk"},
                     {"camera": "screen", "monitor": True}, {"camera": "desk_front", "monitor": True}]
            timing = {"shots": [{"f0": 1 + 10 * i, "n": 10} for i in range(4)]}
            self.assertEqual([c[0] for c in cover.candidates({"shots": shots}, timing, frames)], [0, 1])

    def test_old_cameras_as_they_were(self):
        self.assertEqual(cover.GOOD_CAMS, {"closeup": 3, "medium": 3, "dramatic": 2, "low": 2, "high": 1, "side": 1, "wide": 1,
                                           "desk_close": 3, "desk_front": 3})


if __name__ == "__main__":
    unittest.main()
