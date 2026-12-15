"""Someone between the camera and the speaker (2026-12-15: Rosie covered Mom on Mom's lines).
python -m unittest discover tests"""
import re
import unittest
from pathlib import Path

_src = (Path(__file__).resolve().parent.parent / "pipeline" / "blender_build.py").read_text(encoding="utf-8")


class Vec:
    def __init__(self, x, y):
        self.x, self.y = x, y

    @property
    def length(self):
        return (self.x ** 2 + self.y ** 2) ** 0.5

    def angle(self, o):
        import math
        return math.acos(max(-1.0, min(1.0, (self.x * o.x + self.y * o.y) / (self.length * o.length))))


_ns = {}
exec(re.search(r"def in_way\(.*?\n\n\n", _src, re.S).group(0), _ns)


class InTheWay(unittest.TestCase):
    def test_someone_nearer_on_the_sight_line_covers_the_speaker(self):
        # production: Rosie 1.1 m in front of Mom, same line from the low camera
        self.assertTrue(_ns["in_way"](Vec(0.4, 2.9), Vec(0.6, 1.8), 0.36))

    def test_someone_off_to_the_side_or_behind_does_not(self):
        self.assertFalse(_ns["in_way"](Vec(0.0, 3.0), Vec(2.0, 2.0), 0.36))
        self.assertFalse(_ns["in_way"](Vec(0.0, 3.0), Vec(0.1, 4.0), 0.36))

    def test_everyone_else_is_checked_and_a_guest_joins_two_shots(self):
        self.assertIn("list(TRACKS.values()) + list(CAST_TRACKS.values())", _src)
        self.assertIn("mids.append(SP[\"loc\"][mid_f].copy())", _src)
        self.assertIn("IN_SHOT[:] = [Vector((m_.x, m_.y, 0.0)) for m_ in mids] if both else []", _src)


if __name__ == "__main__":
    unittest.main()
