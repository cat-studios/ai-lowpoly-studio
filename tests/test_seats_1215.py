"""Sitting on things (2026-12-15, the user: characters sat inside the couch; she sat backwards in a desk chair).
python -m unittest discover tests"""
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
import autodirect  # noqa: E402
import stock_props  # noqa: E402

_src = (ROOT / "pipeline" / "blender_build.py").read_text(encoding="utf-8")
_ns = {"SEAT_FRONT": 0.05}
for rx in (r"def seat_top.*?return max\(tops\) \* scale if tops else None\n",
           r"KNEE_PAST = .*?\n", r"def seat_edge.*?return max\(fronts\) \* scale if fronts else None\n",
           r"def seat_fwd.*?return max\(SEAT_FRONT, edge - KNEE_PAST\) if edge else SEAT_FRONT\n"):
    exec(re.search(rx, _src, re.S).group(0), _ns)


def stock(k):
    return stock_props.stock_def(k, k.replace("_", " "), "")


class SeatHeight(unittest.TestCase):
    def test_couch_cushions_not_the_gap_between(self):
        self.assertGreater(_ns["seat_top"](stock("couch")), 0.45)      # the cushions (0.49), not the base (0.36)

    def test_others_unchanged(self):
        self.assertAlmostEqual(_ns["seat_top"](stock("hospital_bed")), 0.77, places=2)
        self.assertAlmostEqual(_ns["seat_top"](stock("office_chair")), 0.53, places=2)


class SeatDepth(unittest.TestCase):
    def test_deep_seats_bring_the_hips_forward(self):
        fwd = lambda k: _ns["seat_fwd"]((None, 0, 0, 0, _ns["seat_edge"](stock(k))))
        self.assertGreater(fwd("armchair"), 0.1)            # the knees reach past its front, shins hang free
        self.assertGreater(fwd("double_bed"), 0.6)          # on the edge of the bed, not its middle
        self.assertAlmostEqual(fwd("office_chair"), 0.05)   # a chair: as before
        self.assertLess(fwd("throne"), 0.25)                # its platform isn't the seat

    def test_no_edge_is_the_old_spot(self):
        self.assertEqual(_ns["seat_fwd"]((None, 0, 0, 0)), 0.05)
        self.assertEqual(_ns["seat_fwd"]((None, 0, 0, 0, None)), 0.05)


class SwivelAndCameras(unittest.TestCase):
    def test_turned_away_seat_swivels(self):
        self.assertIn("SWIVEL[si] = (root[0], yw_, root[1])", _src)
        self.assertIn("swivel_seats()", _src)

    def test_seated_cameras_stay_in_front(self):
        self.assertIn("_behind_seat(o, seat_front)", _src)


class BlastCamera(unittest.TestCase):
    def test_blast_line_is_wide(self):
        shots = autodirect.direct("[scared] Oh no, it blows up!", set_name="park", title="t", beat_words=0)["shots"]
        self.assertTrue(any(s.get("big") == "blast" and s.get("camera") == "wide" for s in shots))


if __name__ == "__main__":
    unittest.main()
