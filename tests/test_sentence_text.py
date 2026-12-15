import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import fonts  # noqa: E402
import sentence_text as ST  # noqa: E402

SMALL = {"the", "a", "is", "of", "your", "that's", "only", "for", "and"}
RES = [216, 384]


def shots_of(*lines, camera="medium", talk=2.0):
    """One shot per line, 2.5 s each at 24 fps."""
    s = [{"line": ln, "talk": talk, "lead": 0.15, "camera": camera} for ln in lines]
    t = {"fps": 24, "total_frames": 60 * len(s), "shots": [{"f0": 1 + 60 * i, "n": 60} for i in range(len(s))]}
    return s, t


def plan(*lines, **kw):
    s, t = shots_of(*lines, **kw)
    return ST.plan(s, t, RES, "Arial Black", SMALL, 0.15, ("closeup",))


class Width(unittest.TestCase):
    def test_wider_text_is_wider(self):
        self.assertGreater(fonts.text_width("WWWW", "Arial Black", 20), fonts.text_width("iiii", "Arial Black", 20) * 2)

    def test_scales_with_size(self):
        a, b = (fonts.text_width("Hello", "Arial Black", s) for s in (10, 20))
        self.assertAlmostEqual(b, 2 * a, places=3)

    def test_unknown_font_falls_back(self):
        self.assertAlmostEqual(fonts.text_width("abcd", "No Such Font", 10), 0.68 * 10 * 4)


class Roles(unittest.TestCase):
    def test_power_word_wins(self):
        self.assertEqual(ST.roles("That's only half true".split(), SMALL)[2], "big")

    def test_number_wins(self):
        self.assertEqual(ST.roles("Only 46 percent kissed romantically".split(), SMALL)[1], "big")

    def test_last_strong_word(self):
        self.assertEqual(ST.roles("Your nose picks your perfect match".split(), SMALL)[-1], "big")

    def test_short_line_has_none(self):
        self.assertNotIn("big", ST.roles("Smell still matters".split(), SMALL))

    def test_turn_is_a_stamp(self):
        self.assertIn("stamp", ST.roles("But here comes the twist".split(), SMALL, turn=True))

    def test_small_words(self):
        self.assertEqual(ST.roles("the nose of a catgirl smells trouble".split(), SMALL)[0], "small")

    def test_no_big_when_not_allowed(self):
        self.assertNotIn("big", ST.roles("Your nose picks your perfect match".split(), SMALL, allow_big=False))


class Plan(unittest.TestCase):
    def test_words_in_order_inside_the_line(self):
        w = plan("Your nose picks your perfect match", "Men wore the same shirt for two nights")
        self.assertEqual([x["t"] for x in w], sorted(x["t"] for x in w))
        self.assertTrue(all(x["t"] < x["end"] for x in w))

    def test_everything_fits_the_frame(self):
        w = plan("Supercalifragilisticexpialidocious nonsense happens because nobody measured SUPERCALIFRAGILISTIC")
        for x in w:
            self.assertLessEqual(x["x"] + fonts.text_width(x["text"], "Arial Black", x["size"]), 216 * 0.95 + 1, x)

    def test_long_line_makes_blocks_of_four_lines(self):
        w = plan("Security researchers gave several agents two whole hours to break into a fake cloud "
                 "setup they built to be hacked by everyone", talk=8.0)
        blocks = {}
        for x in w:
            blocks.setdefault(x["block"], set()).add(x["y"])
        self.assertGreater(len(blocks), 1)
        self.assertTrue(all(len(ys) <= 4 for ys in blocks.values()))

    def test_close_shot_in_the_middle_keeps_one_place(self):
        s, t = shots_of("Your nose picks", "your perfect", "match today")
        for x, cam in zip(s, ("medium", "closeup", "medium")):
            x.update(beat_group=1, camera=cam)
        w = ST.plan(s, t, RES, "Arial Black", SMALL, 0.15, ("closeup",))
        self.assertEqual({x["low"] for x in w if x["block"] == w[0]["block"]}, {True})

    def test_word_times_from_the_voice(self):
        s, t = shots_of("Your nose picks your match")
        s[0]["word_t"] = [0.0, 0.3, 0.9, 1.2, 1.5]
        w = ST.plan(s, t, RES, "Arial Black", SMALL, 0.15, ())
        self.assertAlmostEqual(w[2]["t"], 0.15 + 0.9, places=3)
        s[0]["word_t"] = [0.0, 0.3]                      # the wrong number: spread by length
        w = ST.plan(s, t, RES, "Arial Black", SMALL, 0.15, ())
        self.assertEqual(len(w), 5)
        self.assertLess(w[-1]["t"], 0.15 + 2.0)

    def test_no_big_word_twice_in_a_row_on_short_lines(self):
        w = plan("Nobody expected this strange result today", "That is completely wrong again")
        self.assertEqual({x["line"] for x in w if x["role"] in ("big", "stamp")}, {0})

    def test_silent_shots_and_nothing(self):
        self.assertEqual(plan("", ""), [])
        s, t = shots_of("— hello there everybody listening")
        w = ST.plan(s, t, RES, "Arial Black", SMALL, 0.15, (), clean=lambda x: x.replace("—", ""))
        self.assertEqual(w[0]["text"], "hello")

    def test_the_turn_line_keeps_its_stamp(self):
        w = plan("Birds are weird", "Nobody knows why they sing", "But here comes the twist", "So now you know")
        self.assertIn(2, {x["line"] for x in w if x["role"] == "stamp"})


if __name__ == "__main__":
    unittest.main()
