"""Looped data animations vary from cycle to cycle (animlib.sample), the first cycle is the one that was checked."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import animlib  # noqa: E402

LOOP = {"name": "t", "length": 1.0, "loop": True,
        "keys": [{"t": 0.0, "R": "rest", "head": ""}, {"t": 0.5, "R": "wave_up", "head": "head_tilt"},
                 {"t": 1.0, "R": "rest"}],
        "shake": [{"channel": "turn", "amount": 0.1, "speed": 6}]}


def old_sample(a, t):
    return animlib.sample(dict(a, loop=False), t % a["length"])


class Loops(unittest.TestCase):
    def test_first_cycle_as_made(self):
        for t in (0.0, 0.2, 0.5, 0.9):
            self.assertEqual(animlib.sample(LOOP, t, seed=3), old_sample(LOOP, t))

    def test_later_cycles_not_exact_repeats(self):
        a = animlib.sample(LOOP, 0.3, seed=3)
        later = [animlib.sample(LOOP, 0.3 + n, seed=3) for n in range(1, 8)]
        self.assertTrue(any(x != a for x in later))

    def test_seed_changes_it_and_is_steady(self):
        self.assertEqual(animlib.sample(LOOP, 5.3, seed=1), animlib.sample(LOOP, 5.3, seed=1))
        self.assertNotEqual(animlib.sample(LOOP, 5.3, seed=1), animlib.sample(LOOP, 5.3, seed=2))

    def test_cycles_cover_time_smoothly(self):
        prev = None
        for i in range(400):                    # 20 s at 20 fps: inside a cycle time moves forward, a little
            n, u = animlib._cycle(LOOP, i / 20, 7)
            self.assertTrue(0.0 <= u <= LOOP["length"] + 1e-9)
            if prev and prev[0] == n:
                self.assertGreaterEqual(u, prev[1])
                self.assertLess(u - prev[1], 0.07)
            prev = (n, u)
        self.assertGreater(prev[0], 10)

    def test_arm_poses_kept(self):
        for n in range(1, 6):
            v = animlib.sample(LOOP, n + 0.5, seed=4)
            self.assertAlmostEqual(v["armR"], old_sample(LOOP, 0.5)["armR"], delta=0.5)

    def test_one_shot_untouched(self):
        a = dict(LOOP, loop=False)
        self.assertEqual(animlib.sample(a, 3.0, seed=9), animlib.sample(a, 3.0))


if __name__ == "__main__":
    unittest.main()
