"""Pictures on cue inside Blender: the parts that are plain maths.  python -m unittest discover tests"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import blender_visuals as BV  # noqa: E402
import run_episode as R  # noqa: E402

BOX = (0.6, 0.1, 0.9, 0.3)
wide = lambda text: 1.2 * len(text)                                                    # noqa: E731


class Place(unittest.TestCase):
    def test_lands_on_its_box_at_any_depth(self):
        for lens, depth, shift in ((35, 3.0, 0.0), (26, 1.2, -0.07), (14, 0.9, 0.05)):
            x, y, w, h = BV.place(BOX, lens, depth, shift)
            high = 36 / lens * depth                                                    # what the camera sees at that depth
            see = lambda px, py: (0.5 + px / (high * 9 / 16), 0.5 - (py / high - shift))             # noqa: E731
            left, top = see(x - w / 2, y + h / 2)
            right, bottom = see(x + w / 2, y - h / 2)
            for got, want in zip((left, top, right, bottom), BOX):
                self.assertAlmostEqual(got, want, 6)

    def test_lens_shift_moves_it_along(self):
        self.assertAlmostEqual(BV.place(BOX, 36, 2.0, -0.07)[1] - BV.place(BOX, 36, 2.0, 0.0)[1], -0.14)


class Times(unittest.TestCase):
    def test_frames(self):
        self.assertEqual(BV.frames({"t0": 0.5, "t1": 2.0}, 60, 30), (15, 59))
        self.assertEqual(BV.frames({"t0": 0.0, "t1": 1.0}, 60, 30), (0, 29))
        self.assertEqual(BV.frames({"t0": 1.99, "t1": 2.0}, 60, 30), (59, 59))            # never past the shot's end
        self.assertEqual(BV.frames({"t0": 0.0, "t1": 9.0}, 1, 2), (0, 0))

    def test_pop(self):
        sizes = [BV.pop(k / 100) for k in range(26)]
        self.assertEqual((sizes[0], BV.pop(0.25), BV.pop(9)), (0, 1, 1))
        self.assertTrue(1.02 < max(sizes) < 1.07, max(sizes))                             # stays in the gap round a face

    def test_float_stays_in_the_gap(self):
        self.assertEqual(BV.bob(0), 0)
        self.assertLess(max(abs(BV.bob(k / 30)) for k in range(300)), BV.GAP * BV.FRAME)

    def test_count(self):
        self.assertEqual(BV.counted(3), [0, 1, 2, 3])
        big = BV.counted(1600)
        self.assertEqual((len(big), big[0], big[-1]), (24, 0, 1600))
        self.assertEqual(big, sorted(big))
        self.assertEqual(BV.counted(2.5)[-1], 2.5)
        self.assertTrue(all(round(v, 1) == v for v in BV.counted(2.5)))
        self.assertEqual(BV.counted(-4), [0, -1, -2, -3, -4])
        self.assertEqual(BV.counted(0), [0])
        self.assertEqual([BV.step_at(a, 24) for a in (0, 0.4, 0.8, 5)], [0, 11, 23, 23])


class Sheet(unittest.TestCase):
    """What is written, laid out in letter sizes."""
    def test_figures(self):
        for value, unit, want in ((46, "%", ("46%", "")), (5, "$", ("$5", "")), (1601, "", ("1601", "")), (2.5, "", ("2.5", "")),
                                  (25000, "people", ("25,000", "PEOPLE")), (3, "", ("3", "")), (40, "percent", ("40%", "")),
                                  (30, "°C", ("30°C", ""))):
            self.assertEqual(BV.figure(value, unit), want)

    def sheets(self, **visual):
        got = BV.sheets(visual, wide)
        for s in got:
            for text, x, y, size, _, align in s["rows"]:
                left = x - wide(text) * size / 2 if align == "CENTER" else x
                self.assertGreaterEqual(left, 0, s)
                self.assertLessEqual(left + wide(text) * size, s["w"] + 1e-6, s)
                self.assertTrue(0 < y - size and y < s["h"], s)
            for x, y, w, h, _ in s["bars"]:
                self.assertTrue(x > 0 and x + w < s["w"] and y - h / 2 > 0 and y + h / 2 < s["h"], s)
        return got

    def test_words(self):
        self.assertEqual([[r[0] for r in s["rows"]] for s in self.sheets(kind="words", text="The end")],
                         [["THE END"], ["THE", "END"]])
        self.assertEqual(len(self.sheets(kind="words", text="Not a pill")), 4)
        self.assertEqual(len(self.sheets(kind="words", text="Never")), 1)

    def test_number_and_unit(self):
        (s,) = self.sheets(kind="number", value=3, unit="minutes")
        self.assertEqual([r[0] for r in s["rows"]], ["3", "MINUTES"])
        self.assertGreater(s["rows"][0][3], s["rows"][1][3])

    def test_bars(self):
        bars = [{"label": "men", "value": 46}, {"label": "tall women", "value": 23}]
        s = self.sheets(kind="bars", bars=bars)[0]
        self.assertAlmostEqual(s["bars"][1][2], s["bars"][0][2] / 2)
        self.assertEqual([r[0] for r in s["rows"]], ["MEN", "46", "TALL WOMEN", "23"])
        for s in self.sheets(kind="bars", bars=[{"label": "a", "value": 1}, {"label": "b", "value": 0.6}], relation="more"):
            self.assertEqual([r[0] for r in s["rows"]], ["A", "B"])                        # nobody gave a figure
        self.sheets(kind="bars", bars=[{"label": "a", "value": 0}, {"label": "b", "value": 12000}])

    def test_letters_are_never_too_small(self):
        for visual in ({"kind": "words", "text": "not a pill"}, {"kind": "number", "value": 25000, "unit": "people"},
                       {"kind": "bars", "bars": [{"label": "men", "value": 46}, {"label": "women", "value": 44}]}):
            for s in self.sheets(**visual):
                least = min(r[3] for r in s["rows"])
                self.assertAlmostEqual(BV.smallest(s) / s["w"] * 9 / 16 * least, BV.LETTER)


class Side(unittest.TestCase):
    MIDDLE = {"main": [[0, 0.38, 0.25, 0.27, 0.66, 0.48]]}                                # more room on the left
    LEFT = {"main": [[0, 0.02, 0.05, 0.1, 0.5, 0.6]]}                                     # only the right is free
    ICON = [(1, 0.22, 0.22)]

    def boxes(self, faces, side=None, fisheye=()):
        return BV.boxes(self.ICON, [(f, k in fisheye) for k, f in enumerate(faces)], side)

    def test_one_side_a_sentence(self):
        a, b = self.boxes([self.MIDDLE, self.MIDDLE])
        self.assertEqual(a, b)
        self.assertLess(a[2], 0.4)
        a, b = self.boxes([self.MIDDLE, self.LEFT])                                       # the side that fits every shot
        self.assertTrue(a[0] > 0.45 and b[0] > 0.45, (a, b))

    def test_the_other_side_only_when_it_doesnt_fit(self):
        right = {"main": [[0, 0.5, 0.05, 0.1, 0.98, 0.6]]}
        a, b = self.boxes([self.LEFT, right])
        self.assertTrue(a[0] > 0.45 and b[2] < 0.55, (a, b))
        a, b = self.boxes([self.MIDDLE, self.LEFT], "left")
        self.assertTrue(a[2] < 0.4 and b[0] > 0.45, (a, b))

    def test_no_room_or_not_measured(self):
        full = {"main": [[0, 0.05, 0.0, 0.05, 0.95, 0.9]]}
        a, b, c = self.boxes([full, None, self.MIDDLE])
        self.assertTrue(a is None and b is None and c)

    def test_bent_by_the_fisheye(self):
        face = {"main": [[0, 0.33, 0.36, 0.4, 0.67, 0.6]]}
        (box,) = self.boxes([face], fisheye=(0,))
        pts = [R._bulge(box[0] + (box[2] - box[0]) * i / 8, box[1] + (box[3] - box[1]) * j / 8) for i in range(9) for j in range(9)]
        self.assertTrue(all(0 < x < 1 and 0 < y < 1 for x, y in pts), pts)
        _, l, ears, _, r, chin = face["main"][0]
        head = [R._bulge(l + (r - l) * i / 8, ears + (chin - ears) * j / 8) for i in range(9) for j in range(9)]
        clear = min(max(abs(a[0] - b[0]), abs(a[1] - b[1])) for a in pts for b in head)
        self.assertGreater(clear, 0.01)

    def test_the_bigger_letters_win(self):
        kinds = [(0.5, 0.22, 0.3), (6, 0.3, 0.1)]
        (box,) = BV.boxes(kinds, [(self.MIDDLE, False)], None)
        self.assertAlmostEqual((box[2] - box[0]) * 9 / ((box[3] - box[1]) * 16), 0.5)


if __name__ == "__main__":
    unittest.main()
