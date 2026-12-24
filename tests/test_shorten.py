"""A script the writer made too long keeps its ending (2026-12-24: 1 finished script in 6 had lost it), and a
guest's entrance written without its brackets."""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import llm
import llm_lines as LL
import llm_writer as LW

HER = {"id": "catgirl", "name": "Lavender"}
STORY = [f"Then lamp {w} went dark." for w in "one two three four five six seven eight nine ten eleven".split()] + ["It was only the moth."]


def draft(text, lines, others=()):
    with mock.patch.object(llm, "chat", return_value="\n".join(text)):
        return LW._draft("u", "m", "", "", 0.5, lines, [{"name": o} for o in others], HER)[0]


class Shorten(unittest.TestCase):
    def test_start_and_ending_stay_with_one_gap(self):
        got = draft(STORY, 6)
        self.assertEqual(got, STORY[:5] + STORY[-3:])

    def test_a_script_that_fits_is_left_alone(self):
        self.assertEqual(draft(STORY, 10), STORY)
        self.assertEqual(draft(STORY[:4], 6), STORY[:4])

    def test_lines_without_words_dont_count(self):              # nothing to say = no reason to cut the last line
        self.assertEqual(draft([x for ln in STORY[-8:] for x in (ln, "[happy]")], 6), STORY[-8:])

    def test_a_question_keeps_its_answer(self):
        for at in range(1, 9):
            text = [*STORY[:at], "So who did it?", "The moth did it.", *STORY[at + 2:]]
            got = LL.shorten(text, 8)
            self.assertEqual("So who did it?" in got, "The moth did it." in got, at)
            self.assertEqual((len(got), got[-1]), (8, STORY[-1]))

    def test_a_numbered_list_loses_its_asides_only(self):
        text = ["Three lamps to fear.", "Number 3: the desk lamp.", "It hums at night.", "[sad] Number 2: the tall lamp.",
                "It leans on me.", "Number 1: the moon.", "Nobody one-ups the moon.", "Which one scares you?"]
        self.assertEqual(LL.shorten(text, 6), [*text[:2], *text[2:4], text[5], text[7]])
        self.assertEqual(LL.shorten(text, 3), [text[0], text[1], text[3], text[5], text[7]])      # longer, never without a number
        self.assertIsNone(LL.NUMBERED.match("No one believes me."))

    def test_the_place_and_the_guest_come_along(self):
        text = [*STORY[:5], "[@ attic, sad] Up here it is worse.", "[+old_moth appear ghost] Old Moth: Good evening.",
                *STORY[5:8], "Old Moth: I ate the light.", STORY[-1]]
        self.assertEqual(LL.shorten(text, 7)[-3:], [STORY[4], "[@ attic, +old_moth appear ghost] Old Moth: I ate the light.", STORY[-1]])

    def test_a_co_star_keeps_a_line(self):
        text = [*STORY[:6], "Rosie: Arf, a moth!", *STORY[6:]]
        self.assertIn("Rosie: Arf, a moth!", LL.shorten(text, 10, ["Rosie"]))

    def test_a_model_that_never_stopped(self):
        self.assertEqual(LL.shorten(STORY * 5, 8), STORY[:8])


class Entrance(unittest.TestCase):
    def test_without_its_brackets_it_is_not_read_out(self):
        self.assertEqual(draft(["Who is there?", "[happy] +beach_dude enter Beach Dude: Hey!", "+mom enter Mom: Dinner is ready.",
                                "+business_man Business Man: Prove it.",
                                "+old_owl enter Number 1: the moon.", "+Carl Linnaeus: It's a moth."], 6),
                         ["Who is there?", "[happy, +beach_dude enter] Beach Dude: Hey!", "[+mom enter] Mom: Dinner is ready.",
                          "[+business_man] Business Man: Prove it.", "[+old_owl enter] Number 1: the moon.", "[+carl] Carl: It's a moth."])


if __name__ == "__main__":
    unittest.main()
