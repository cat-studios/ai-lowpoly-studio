"""The check after a render: ordinary captions over a measured face (review.caption_issues).
python -m unittest discover tests"""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import review  # noqa: E402
import run_episode as R  # noqa: E402

RES, FPS, N = (216, 384), 24, 48                      # shots of two seconds
CAP = {"mode": "words", "font": "Arial Black", "size": 0.06, "position": 0.33, "title_size": 0.04, "style": "phrase",
       "color": "#ffffff"}
# "phrase" words sit 0.28 from the bottom: their letters are at about 0.68-0.71 of the height


def face(top, chin, left=0.35, right=0.65, frames=(0, N)):
    return [[f, left, top - 0.05, top, right, chin] for f in range(*frames, 2)]


class CaptionFaces(unittest.TestCase):
    def found(self, *faces, shots=None, cap=None, blank=False, ep=None):
        """The findings of a video with one shot a face ({who: samples}, None = not measured)."""
        shots = shots or [{"line": "We all fell down", "camera": "waist"} for _ in faces]
        for s in shots:
            s.setdefault("talk", 1.6)
        tms = [{"f0": 1 + N * k, "n": N, **({"face": f} if f is not None else {})} for k, f in enumerate(faces)]
        timing = {"fps": FPS, "total_frames": N * len(faces), "shots": tms}
        ep, out = {"title": "", "set": "cafe", "shots": shots, **(ep or {})}, []
        with tempfile.TemporaryDirectory() as d:
            if not blank:
                R.write_captions(Path(d) / "captions.ass", ep, shots, timing, RES, {**CAP, **(cap or {})}, {})
            review.caption_issues(ep, timing, Path(d), out)
        return out

    def test_covered_is_said_with_its_time_and_never_redone(self):
        out = self.found({"her": face(0.2, 0.4)}, {"her": face(0.55, 0.8)})
        self.assertEqual([(i["level"], i["shots"]) for i in out], [("warn", [2])])
        self.assertRegex(out[0]["what"], r"cover a face.*at 0:02")
        self.assertEqual(review.fix_plan({"shots": [{"camera": "waist"}] * 2}, out), {})     # the same words, the same place

    def test_someone_elses_face_counts(self):
        self.assertEqual(self.found({"her": face(0.2, 0.4), "mom": face(0.6, 0.78, 0.4, 0.6)})[0]["shots"], [1])

    def test_touching_or_only_the_chin_is_fine(self):
        self.assertEqual(self.found({"her": face(0.45, 0.68)}), [])            # the chin right on the letters' top
        self.assertEqual(self.found({"her": face(0.42, 0.71)}), [])            # under her mouth
        self.assertEqual(self.found({"her": face(0.6, 0.8, 0.85, 1.1)}), [])   # beside the words

    def test_a_flash_is_fine(self):
        self.assertEqual(self.found({"her": face(0.55, 0.8, frames=(20, 26))}), [])

    def test_nothing_measured_nothing_said(self):
        self.assertEqual(self.found(None), [])                                   # an old timing.json
        self.assertEqual(self.found({}), [])                                     # nobody on screen
        self.assertEqual(self.found({"her": face(0.55, 0.8)}, blank=True), [])   # no captions file
        self.assertEqual(self.found({"her": face(0.55, 0.8)}, cap={"mode": "off"}), [])

    def test_a_cutaway_and_the_back_of_her_head(self):
        self.assertEqual(self.found({}, shots=[{"line": "We all fell down", "cutaway": "bat"}]), [])
        self.assertEqual(self.found({"her": face(0.55, 0.8)}, shots=[{"line": "We all fell down", "camera": "back"}]), [])

    def test_big_sentence_text_is_left_alone(self):
        self.assertEqual(self.found({"her": face(0.55, 0.8)}, cap={"style": "build"}), [])

    def test_the_place_really_drawn_counts(self):
        close = [{"line": "We all fell down", "camera": "closeup"}]              # words lower on close shots
        self.assertEqual(self.found({"her": face(0.5, 0.75)}, shots=close), [])
        self.assertEqual(len(self.found({"her": face(0.75, 0.95)}, shots=close)), 1)
        call = [{"line": "We all fell down", "camera": "closeup", "phone": "call"}]      # a call screen: the usual height
        self.assertEqual(len(self.found({"her": face(0.55, 0.8)}, shots=call)), 1)

    def test_every_style_is_read(self):
        for style in ("pixel", "phrase", "boxed", "highlight", "gradient", "game", "desk"):
            with self.subTest(style):
                low = 1 - R.CAPTION_STYLES[style].get("position", CAP["position"])
                self.assertEqual(len(self.found({"her": face(low - 0.2, low + 0.1, 0.44, 0.56)}, cap={"style": style})), 1)
        self.assertEqual(len(self.found({"her": face(0.5, 0.8)}, cap={"mode": "line"})), 1)

    def test_the_check_runs_it(self):
        self.assertIn("caption_issues", review.check.__code__.co_names)


class CaptionBoxes(unittest.TestCase):
    def test_rows_and_sizes(self):
        head = ("PlayResX: 216\nPlayResY: 384\n"
                "Style: Caption,Arial Black,20,&H0,&H0,&H0,&H0,-1,0,0,0,100,100,1,0,1,1,0,2,6,6,100,1\n")
        line = "Dialogue: 0,0:00:01.00,0:00:02.50,Caption,,0,0,{},,{{\\fscy130\\t(0,120,\\fscy100)}}{}\n"
        one, = review.caption_boxes(head + line.format(0, "cat"))
        self.assertEqual(one[:2], (1.0, 2.5))
        self.assertAlmostEqual((one[2] + one[4]) / 2, 0.5, 2)
        self.assertAlmostEqual(one[5], (384 - 100 - 4) / 384, 2)
        big, = review.caption_boxes(head + line.format(0, "{\\fs40}cat{\\fs20}"))
        self.assertAlmostEqual((big[4] - big[2]) / (one[4] - one[2]), 2, 0)
        rows = review.caption_boxes(head + line.format(0, "a very long caption that has to wrap"))
        self.assertGreater(len(rows), 1)
        wide = [r[4] - r[2] for r in rows]
        self.assertLess(max(wide) - min(wide), 0.3)                          # about as long as each other
        self.assertAlmostEqual(rows[0][5], one[5], 2)                       # they grow upwards
        self.assertEqual(len(review.caption_boxes(head + line.format(0, "extraordinarily incomprehensible"))), 2)   # a word a row
        low, = review.caption_boxes(head + line.format(58, "cat"))
        self.assertGreater(low[5], one[5])
        copies = head + "".join(line.format(0, f"{{\\clip(0,{a},216,{a + 9})}}cat") for a in (0, 9, 18))
        self.assertEqual(len(review.caption_boxes(copies)), 1)               # the gradient's bands are one caption


if __name__ == "__main__":
    unittest.main()
