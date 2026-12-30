"""Skits: the clock on the beat, the first shape, its captions and its sound cues (pipeline/skit_beats.py)."""
import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import skit_beats as B  # noqa: E402

SHAPE = B.SHAPES["cake_heist"]
COLOURS = {"a": "#d2a8ff", "b": "#ff8fd0"}
# the video made by hand: how long its lines are, when their second caption comes, and the plan that came out
SECONDS = {"a1": 2.5686167800453514, "b1": 1.434331065759637, "a2": 1.6859410430839001, "b2": 1.250453514739229,
           "a3": 1.0096825396825397, "b3": 1.4979591836734694, "a4": 2.360657596371882, "b4": 1.2195691609977324,
           "a5": 2.129455782312925, "a6": 2.3260997732426305, "b6": 1.8811111111111112, "b7": 3.01718820861678,
           "a7": 1.5136281179138322, "a8": 1.8911111111111112, "b8": 1.3970521541950114}
AT = {"a1": [0, 1.52], "b1": [0, .72], "a2": [0], "b2": [0, .94], "a3": [0], "b3": [0, .7], "a4": [0, 1.26], "b4": [0], "a5": [0, .98],
      "a6": [0, 1.22], "b6": [0, .72], "b7": [0, 1.94], "a7": [0, .78], "a8": [0, .54], "b8": [0, .66]}
PLAN = [("clock", 0, 4, [[.5, 3.069]], ["a1"]), ("peek", 4, 3, [[.9, 2.334]], ["b1"]), ("ask", 7, 2.5, [[.35, 2.036]], ["a2"]),
        ("me", 9.5, 2, [[.15, 1.4]], ["b2"]), ("can", 11.5, 1.5, [[.25, 1.26]], ["a3"]), ("yes", 13, 2.5, [[.1, 1.598]], ["b3"]),
        ("laser", 15.5, 5.5, [[.3, 2.661]], ["a4"]), ("dot", 21, 5.5, [[1.2, 2.42], [2.82, 4.949]], ["b4", "a5"]),
        ("pounce", 26.5, 3, [], []), ("pointer", 29.5, 2, [], []),
        ("fridge", 31.5, 8, [[1.6, 3.926], [4.726, 6.607]], ["a6", "b6"]),
        ("lights", 39.5, 7, [[1.2, 4.217], [4.717, 6.231]], ["b7", "a7"]),
        ("cereal", 46.5, 6, [[.7, 2.591], [2.941, 4.338]], ["a8", "b8"])]
SHOTS = B.clock(SHAPE, SECONDS)


def every(seconds):
    return {k: seconds for k in SHAPE["lines"]}


def captions(shape=SHAPE, shots=SHOTS, at=AT, seconds=SECONDS, watermark="@somebody"):
    """[(start, end, text)] in seconds, of the captions in the subtitle file."""
    def sec(x):
        h, m, s = x.split(":")
        return int(h) * 3600 + int(m) * 60 + float(s)
    rows = [r.split(",", 9) for r in B.ass(shots, shape, at, seconds, watermark, COLOURS).splitlines() if r.startswith("Dialogue: 0")]
    return [(sec(r[1]), sec(r[2]), r[9]) for r in rows]


class Clock(unittest.TestCase):
    def test_every_shot_lies_on_the_beat(self):
        for s in B.clock(SHAPE, every(1.83)):
            self.assertAlmostEqual(s["start"] / B.BEAT, round(s["start"] / B.BEAT))
            self.assertAlmostEqual(s["dur"] / B.BEAT, round(s["dur"] / B.BEAT))

    def test_a_long_line_makes_its_shot_longer(self):
        short, long = B.clock(SHAPE, every(1.0)), B.clock(SHAPE, every(6.0))
        for a, b in zip(short, long):
            self.assertGreaterEqual(b["dur"], a["dur"])
            for start, end in b["v"]:
                self.assertLessEqual(end, b["dur"])

    def test_the_handmade_lines_give_the_handmade_plan(self):
        self.assertEqual([(s["id"], s["start"], s["dur"], s["v"], s["keys"]) for s in SHOTS], PLAN)

    def test_a_shot_that_ends_right_on_a_beat_gets_no_extra_one(self):
        shape = {"gags": [{"id": "x", "lines": [("a1", .1)], "tail": .2, "least": 0}]}      # .1 + .7 + .2 is a hair under or over 1
        self.assertEqual(B.clock(shape, {"a1": .7})[0]["dur"], 1)
        self.assertEqual(B.clock(shape, {"a1": 1.2000000000000002})[0]["dur"], 1.5)

    def test_the_song_turns_when_the_light_goes_on(self):
        self.assertEqual(B.turn(SHOTS), 39.5 + B.LIGHT_AT)


class Shape(unittest.TestCase):
    def test_every_line_is_said_once_and_has_its_words_in_the_captions(self):
        self.assertEqual(sorted(k for g in SHAPE["gags"] for k, _ in g["lines"]), sorted(SHAPE["lines"]))
        for key, line in SHAPE["lines"].items():
            self.assertIn(key[0], SHAPE["roles"])
            self.assertEqual(len(line["say"].split()), len(" ".join(line["show"]).split()), key)      # else no word times

    def test_captions_are_short_and_plain(self):
        for names in ({"a": "Marmalade", "b": "Bartholomew"}, {"a": "Dr. Marmalade Montgomery", "b": "Bart, the Third"}):
            for line in B.filled(SHAPE, names)["lines"].values():
                for p in line["show"]:
                    self.assertLessEqual(len(p), 20)
                    self.assertNotRegex(p, r"[,.{}]")

    def test_names_go_in_and_the_shape_stays_as_it_was(self):
        before = copy.deepcopy(SHAPE)
        lines = B.filled(SHAPE, {"a": "Marmalade", "b": "Bart"})["lines"]
        self.assertEqual((lines["b4"]["say"], lines["b4"]["show"]), ("Marmalade, don't.", ["Marmalade don't"]))
        self.assertEqual((lines["a6"]["say"], lines["a6"]["show"]), ("Bart. Where is the cake?", ["Bart", "Where is the cake?"]))
        self.assertEqual(SHAPE, before)


class Pieces(unittest.TestCase):
    def test_pieces_follow_the_voice(self):
        self.assertEqual(B.pieces_at(["Three in the morning", "One target"], [0, .2, .3, .5, 1.52, 1.8], 2.57), [0, 1.52])

    def test_a_piece_never_only_flashes(self):
        self.assertGreater(B.pieces_at(["Just one", "Me!"], [0, .002, .004], 1.25)[1], .3)

    def test_the_takes_picked_by_hand(self):
        seeds = {k: line["seed"] for k, line in SHAPE["lines"].items() if line["seed"] != 1}
        self.assertEqual(seeds, {"b1": 3, "b4": 3, "b7": 3, "b6": 2, "a3": 2})

    def test_a_piece_begins_with_its_sound_after_a_pause(self):
        two = ["Relax", "I'm a professional"]
        self.assertEqual(B.pieces_at(two, [0, 1.3, 1.5, 1.54], 2.1, [(0, 0), (1.06, .45)]), [0, 1.06])       # late
        self.assertEqual(B.pieces_at(two, [0, .66, .9, 1.1], 1.9, [(0, 0), (.83, .17), (1.5, .08)]), [0, .83])        # early
        self.assertEqual(B.pieces_at(["Any guard dogs?"], [0, .6, .9], 1.7, [(.34, .34), (1.38, .09)]), [.34])

    def test_a_tiny_pause_in_a_word_or_one_far_away_moves_nothing(self):
        words = [0, .12, .38, .7, .94]
        for sound in ((.93, .07), (1.2, .5)):
            self.assertEqual(B.pieces_at(["The last slice", "of cake!"], words, 1.5, [(0, 0), sound]), [0, .7])

    def test_pieces_without_word_times_share_the_line_by_letters(self):
        a = B.pieces_at(["Yes!", "With cake!"], None, 1.4)
        self.assertEqual(a[0], 0)
        self.assertTrue(.3 < a[1] < .6)

    def test_wrong_number_of_word_times_never_breaks_the_order(self):
        a = B.pieces_at(["Just one", "Me!"], [0.0], 1.25)
        self.assertEqual(a, sorted(a))
        self.assertLess(a[1], 1.25)

    def test_word_times_that_make_no_sense_are_not_used(self):
        for starts in ([0, 0, 0], [.4, .9, 0], [0, .4, 3.0]):      # all at once, backwards, after the line
            a = B.pieces_at(["Just one", "Me!"], starts, 1.25)
            self.assertTrue(0 == a[0] < a[1] < 1.25, (starts, a))


class Cues(unittest.TestCase):
    def test_every_cue_is_inside_its_shot(self):
        for seconds in (.6, 1.8, 6.0):
            at = {k: [0, seconds / 2][:len(p["show"])] for k, p in SHAPE["lines"].items()}
            for s in B.clock(SHAPE, every(seconds)):
                for c in B.cues(s, at):
                    self.assertTrue(0 <= c["t"] < s["dur"], (s["id"], c))

    def test_lines_of_one_piece_have_their_cues_too(self):
        for start in (0, .34):
            for s in SHOTS:
                for c in B.cues(s, {k: [start] for k in SHAPE["lines"]}):
                    self.assertTrue(0 <= c["t"] < s["dur"], (s["id"], c))

    def test_every_sound_is_described_and_every_described_one_is_used(self):
        self.assertEqual({c["sound"] for s in SHOTS for c in B.cues(s, AT)}, set(B.SOUNDS))

    def test_the_moments_of_the_handmade_sound(self):
        got = {s["id"]: [(c["sound"], c["t"], c["loud"], c["side"]) for c in B.cues(s, AT)] for s in SHOTS}
        self.assertEqual({k: len(v) for k, v in got.items()}, {"clock": 9, "peek": 2, "ask": 0, "me": 1, "can": 0, "yes": 0, "laser": 13, "dot": 1,
                                                               "pounce": 18, "pointer": 2, "fridge": 9, "lights": 2, "cereal": 11})
        for gag, cue in (("clock", ("tock", 1.5, .22, 0)), ("clock", ("target_thud", 1.94, .5, 0)), ("me", ("hand_up", .97, .10, .2)),
                         ("laser", ("hop_land", 2.22, .4, .2)), ("laser", ("step_high", 4.55, .13, -.2)), ("pounce", ("pounce_land", 2.77, .55, 0)),
                         ("pointer", ("pointer_click", 1.1, .35, 0)), ("fridge", ("oh_no_3", 1.3, .11, 0)), ("lights", ("click_high", .5, .8, 0)),
                         ("lights", ("click_low", .53, .4, 0)), ("cereal", ("rattle_2", 5.728, .06, 0)), ("peek", ("popup_high", .65, .10, 0)),
                         ("dot", ("dot_in", .05, .06, .4)), ("fridge", ("glow_1", .3, .09, 0)), ("cereal", ("sweet_1", 4.588, .09, 0))):
            self.assertIn(cue, got[gag])

    def test_only_the_hums_last(self):
        long = [(s["id"], c["sound"], c["t"], c["long"]) for s in SHOTS for c in B.cues(s, AT) if "long" in c]
        self.assertEqual(long, [("laser", "hum", 0, 5.5), ("fridge", "hum", .4, 7.6)])


class Ass(unittest.TestCase):
    def test_no_watermark_set_means_none_drawn(self):
        self.assertNotIn("Mark,,", B.ass(SHOTS, SHAPE, AT, SECONDS, "", COLOURS))

    def test_the_watermark_stays_from_the_first_to_the_last_second(self):
        self.assertIn("Dialogue: 2,0:00:00.00,0:00:52.50,Mark,,0,0,0,,@somebody\n", B.ass(SHOTS, SHAPE, AT, SECONDS, "@somebody", COLOURS))

    def test_captions_stay_a_moment_and_never_go_into_the_next_shot(self):
        self.assertEqual([c[:2] for c in captions()][:2], [(.5, 2.02), (2.02, 3.27)])
        tight = [{**s, "dur": 1.3} if s["id"] == "can" else s for s in SHOTS]      # a cut .04 s after the voice
        self.assertIn((11.75, 12.8), [c[:2] for c in captions(shots=tight)])

    def test_the_second_piece_has_the_speakers_colour(self):
        text = [c[2] for c in captions()]
        self.assertTrue(text[0].endswith("}Three in the morning") and "\\c&" not in text[0])
        self.assertTrue(text[1].endswith("{\\c&HFFA8D2&}One target"))
        self.assertTrue(text[3].endswith("{\\c&HD08FFF&}of cake!"))

    def test_a_name_cannot_change_the_subtitle_file(self):
        shape = B.filled(SHAPE, {"a": "{\\fs90}Eve\nDialogue: 9", "b": "Bart"})
        text = B.ass(SHOTS, shape, {k: B.pieces_at(p["show"], None, SECONDS[k]) for k, p in shape["lines"].items()}, SECONDS, "", COLOURS)
        self.assertNotIn("\\fs90}", text)
        self.assertNotIn("\nDialogue: 9", text)


if __name__ == "__main__":
    unittest.main()
