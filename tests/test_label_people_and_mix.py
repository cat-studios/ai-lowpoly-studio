"""A "Name:" person who was never brought in (Tubby Custard's Business Man) and the sound mix in its own pass
(the cat treaty video went silent at 4.5 s). python -m unittest discover tests"""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import autodirect as AD  # noqa: E402
import llm  # noqa: E402
import run_episode as R  # noqa: E402

SCRIPT = """So who's the boss of a custard, nya?
Business Man: I run the whole kitchen, man.
Business Man: Eggs are the star, obviously.
Eggs? They're just... eggs, nya!
Business Man: Milk's just the milk, Lavender."""


class Writer(unittest.TestCase):
    def test_bracket_after_label_kept(self):
        out, _ = llm.tidy_writer_lines(["Business Man: [+business_man enter] I run the whole kitchen, man."],
                                       {"name": "Lavender"})
        self.assertEqual(out, ["[+business_man enter] Business Man: I run the whole kitchen, man."])

    def test_mid_line_entrance_kept(self):
        out, _ = llm.tidy_writer_lines(["Wait [+mom enter, angry] what is this?"], {"name": "Lavender"})
        self.assertEqual(out, ["[+mom enter] Wait what is this?"])


class Director(unittest.TestCase):
    def test_label_brings_them_in(self):
        shots = AD.direct(SCRIPT, "cafe", beat_words=4)["shots"]
        self.assertTrue(any(e.get("who") == "business_man" and e.get("do") == "enter"
                            for s in shots for e in s.get("events") or []))
        said = [s for s in shots if s.get("speaker") == "business_man"]
        self.assertTrue(said)
        self.assertFalse(any("Business Man:" in s["line"] for s in shots))     # she doesn't read the label

    def test_list_labels_left_alone(self):
        lines = ["Number 5: big ones", "Myth: cats hate water", "Clue 2: it purrs"]
        self.assertEqual(AD.bring_labelled(lines, {}), lines)
        self.assertEqual(AD.bring_labelled(["Mom: hi"], {}), ["[+mom enter] Mom: hi"])
        self.assertEqual(AD.bring_labelled(["Ethan: hi"], {"ethan": "ethan"}), ["Ethan: hi"])


class Mix(unittest.TestCase):
    ERR = ("[silencedetect @ 0] silence_start: 4.468231\n"
           "[silencedetect @ 0] silence_end: 51.032993 | silence_duration: 46.56\n")

    def test_dead_air(self):
        with mock.patch.object(R.subprocess, "run", return_value=mock.Mock(stderr=self.ERR)):
            self.assertEqual(R.dead_air("x.mp4", 42.5), (4.468231, 51.032993))
            self.assertIsNone(R.dead_air("x.mp4", 4.0))       # quiet only after the last line: the outro


if __name__ == "__main__":
    unittest.main()
