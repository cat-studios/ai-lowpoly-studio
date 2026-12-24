"""Meters, HP bars and risk dials that change (the user, 2026-12-24: "the meter and health bar most of the time don't change"):
the writer's later values were lost in the cleanup, and a bar that still shows one value the whole video goes."""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import autodirect
import llm
import llm_lines as LL
import llm_writer as LW
import templates

HER = {"id": "catgirl", "name": "Lavender"}


def draft(*text, lines=9):
    with mock.patch.object(llm, "chat", return_value="\n".join(text)):
        return LW._draft("u", "m", "", "", 0.5, lines, [], HER)[0]


def values(lines):
    return {name: v for (_, _, name), v in LL._bars(lines).items()}


class Kept(unittest.TestCase):
    def test_at_the_end_of_its_line(self):
        self.assertEqual(draft("[hat: propeller] [hp: 100] Is it bad to eat this?", "[risk: medium] It can block things, oh no! [hp: 70]",
                               "Now I feel strange.", "So, no, don't do it! [hp: 100]"),
                         ["[hat: propeller, hp: 100] Is it bad to eat this?", "[risk: medium, hp: 70] It can block things, oh no!",
                          "Now I feel strange.", "[hp: 100] So, no, don't do it!"])

    def test_the_whole_script_in_one_line_still_splits(self):
        self.assertEqual(draft("[hp: 100] It looks fine. [hp: 60] Now I feel sick. [happy, hp: 100] All good again."),
                         ["[hp: 100] It looks fine.", "[hp: 60] Now I feel sick.", "[happy, hp: 100] All good again."])

    def test_in_the_middle_alone_or_on_a_dropped_line(self):
        self.assertEqual(values(draft("[meter: calm 10] I can't sleep at all.", "It got [hp: 40] a lot worse tonight.",
                                      "Lavender spins around the room. [hp: 20]", "Then the rain started outside.", "[hp: 90]")),
                         {"CALM": [10], "HP": [40, 20, 90]})

    def test_the_prompts_marks_round_a_word(self):
        self.assertEqual(draft("[meter: <calm> <85>] You look so tired tonight."), ["[meter: calm 85] You look so tired tonight."])
        self.assertEqual(draft("[meter: <feeling> <number>] You look so tired tonight.", "Sit down here."), ["Sit down here."])

    def test_a_script_that_is_too_long(self):
        text = ["[meter: panic 90] The lights went out again."] + [f"Then door {w} opened slowly." for w in "one two three four five".split()]
        self.assertEqual(draft(*text, "[meter: panic 10] It was only the cat.", "Bye now.", lines=3)[-1],
                         "[meter: panic 10] It was only the cat.")
        self.assertEqual(draft(*text, "It was only the cat.", lines=3)[-1], "Then door four opened slowly.")      # as before

    def test_out_of_ten(self):
        self.assertEqual(LL.out_of_ten(["[meter: big_dread 8, sad] A.", "[meter: joy 40] B.", "[meter: big dread 2] C."]),
                         ["[meter: big_dread 80, sad] A.", "[meter: joy 40] B.", "[meter: big dread 20] C."])
        same = ["[meter: dread 80] A.", "[meter: dread 5] B.", "[hp: 9] C.", "[hp: 2] D."]
        self.assertEqual(LL.out_of_ten(same), same)


class Flat(unittest.TestCase):
    def test_one_value_goes(self):
        self.assertEqual(LL.drop_flat_bars(["[hp: 100, risk: low, happy] A.", "[risk: high] B.", "[hp: 100] C.", "[meter: joy 50] D.",
                                            "[meter: fear 50, @ a park] E.", "[meter: fear 60, label: X] F."]),
                         ["[risk: low, happy] A.", "[risk: high] B.", "C.", "D.", "[@ a park] E.", "[label: X] F."])

    def test_whose_bar(self):
        same = ["[hp: 100, hp: ratboy 100] A.", "[hp: ratboy 40] B."]
        self.assertEqual(LL.drop_flat_bars(same), ["[hp: ratboy 100] A.", same[1]])

    def test_a_battery_and_the_users_own_stay(self):
        lines = ["[battery: you 12] A.", "[hp: 100] B."]
        self.assertEqual(LL.drop_flat_bars(lines), [lines[0], "B."])
        self.assertEqual(LL.drop_flat_bars(lines, was=["[hp: 100] Mine."]), lines)

    def test_the_writers_script(self):
        from test_grounded import write
        rules, extras, tools = templates.for_writer("talk_to_you")
        text = ["[meter: dread 8] You look at the clock again.", "[meter: hope 30] Your tea went cold an hour ago.",
                "Put the phone under a pillow.", "[meter: dread 2] There, the room got quiet."]
        for story in (True, False):
            out, sent = write(story, "talk_to_you", "Feeling Sunday dread?", draft=text, extra=rules, extras=extras, story_tools=tools)
            self.assertEqual(values(out), {"DREAD": [80, 20]})
            if story:
                self.assertFalse(any("no meters" in s for s, _ in sent))


class Shots(unittest.TestCase):
    def test_limit_meters_keeps_the_change(self):
        for given, kept in (((90, 20, 90, 20, 90), 2), ((90, 90, 90, 10), 2), ((9, 6, 3, 1, 0), 3)):
            shots = [{"hud": [{"kind": "meter", "name": "X", "value": v}]} for v in given]
            autodirect.limit_meters(shots)
            left = [s["hud"][0]["value"] for s in shots if s.get("hud")]
            self.assertEqual((len(left), len(set(left))), (3, kept))

    def test_typed_by_hand_a_still_bar_stays(self):
        r = autodirect.direct("[hp: 100] One bar.\n[meter: calm 50] And a meter.", set_name="cafe", title="t",
                              **templates.pacing("cosy_explainer"))
        self.assertIn("hp", {h["kind"] for s in r["shots"] for h in s.get("hud") or []})


if __name__ == "__main__":
    unittest.main()
