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


class YearsDontCount(unittest.TestCase):
    def number(self, line, word, value):
        return visuals.clean({"kind": "number", "word": word, "value": value, "count": True, "where": "surface"}, line)

    def test_a_year_is_a_plain_number(self):
        for line, word in (("It wasn't recognized until 2016, though, nya!", "2016"), ("Noted in 1917!", "1917"),
                           ("Since 1995 we know more.", "1995"), ("By 2030 there may be more.", "2030"),
                           ("The class of 2016 was late.", "2016"), ("2016. What a year.", "2016")):
            v = self.number(line, word, int(word))
            self.assertEqual(v["value"], int(word), line)
            self.assertNotIn("count", v, line)

    def test_other_numbers_still_count(self):
        for line, word, value in (("We found 6,477 planets.", "6,477", 6477), ("About 2016 planets so far.", "2016", 2016),
                                  ("Some 500 of them.", "500", 500), ("Over 3000 stars.", "3000", 3000)):
            self.assertTrue(self.number(line, word, value).get("count"), line)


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
