"""🪄 Make it better: the script rewritten with your note (pipeline/script_fix.py)."""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import llm  # noqa: E402
import script_fix as SF  # noqa: E402

HER = {"id": "catgirl", "name": "Lavender", "about": "a catgirl"}
SCRIPT = ["[closeup, surprised] My toaster just hummed at me.",
          "[+fusion_reactor appear object, medium] So I plugged in a reactor.",
          "[juggle] Now it makes forty slices a second.",
          "Rosie: You built a sun for toast?",
          "It's a very small sun.",
          "Comment TOAST and I'll send you the wallpaper!"]
ROSIE = [{"name": "Rosie", "about": "a puppygirl", "aliases": ["rosie"]}]


def run(answer, note="the ending doesn't land", lines=SCRIPT, **kw):
    with mock.patch.object(llm, "chat", return_value=answer) as chat:
        out = SF.improve("u", "m", "Can toast be fusion?", lines, note, HER, ROSIE, log=lambda *_: None, **kw)
    return out, chat.call_args[0]


class Improve(unittest.TestCase):
    def test_kept_lines_brackets_and_keyword_line_come_back(self):
        seen = []

        def echo(url, model, system, user, *a, **k):            # the AI only changes the last line
            seen.append(system + user)
            body = user.split("The script:\n")[1].split("\n\nWhat's wrong")[0]
            return body.replace("It's a very small sun.", "And that's why the moon smells like toast.")
        with mock.patch.object(llm, "chat", side_effect=echo):
            out = SF.improve("u", "m", "t", SCRIPT, "less sun", HER, ROSIE, log=lambda *_: None)
        self.assertEqual([x for x in out if "Rosie" not in x],
                         SCRIPT[:3] + ["And that's why the moon smells like toast.", SCRIPT[5]])
        self.assertTrue(out[3].endswith("Rosie: You built a sun for toast?"))
        self.assertIn("less sun", seen[0])
        self.assertIn("Lavender", seen[0])
        self.assertNotIn("Comment TOAST", seen[0])

    def test_its_own_keyword_line_isnt_doubled(self):
        out, _ = run("\n".join(SCRIPT[:5] + ["Comment BREAD and I'll send you it!"]))
        self.assertEqual([x for x in out if "Comment" in x], [SCRIPT[5]])

    def test_empty_note_asks_the_script_editor(self):
        verdict = {"broken": [(3, "out of nowhere")], "lost": []}
        with mock.patch.object(SF.story_editor, "read", return_value=verdict) as read:
            _, args = run("\n".join(SCRIPT[:5]), note=" ", chain=False)
        self.assertEqual(read.call_args[0][3:], (SCRIPT[:5], False))
        self.assertIn("line 3: out of nowhere", args[3])
        with mock.patch.object(SF.story_editor, "read", return_value=None):
            _, args = run("\n".join(SCRIPT[:5]), note="")
        self.assertIn(SF.ANY, args[3])

    def test_a_case_file_mystery_keeps_its_rules_and_open_ending(self):      # (part 6: /api/ai/fix's "case")
        import method
        with mock.patch.object(SF.story_editor, "read", return_value=None) as read:
            _, args = run("\n".join(SCRIPT[:5]), note="", rules=method.CASE_RULES)
        self.assertEqual(read.call_args[1], {"open_end": True, "by_crew": True})
        self.assertIn(method.CASE_RULES, args[2])
        _, args = run("\n".join(SCRIPT[:5]))
        self.assertNotIn("story people tell", args[2])

    def test_her_bars_stay_and_the_model_adds_none(self):        # (2026-12-24: an HP bar only when it makes sense)
        mine = ["[hp: 100, happy] My fern drinks a lot.", "It looks a little yellow today.", "Now it swims in its own pot."]
        out, _ = run("\n".join(mine).replace("[hp: 100, happy]", "[hp: 100, risk: high, happy]"), lines=mine)
        self.assertEqual(out, mine)
        plain = [mine[0].replace("hp: 100, ", ""), *mine[1:]]
        self.assertEqual(run("\n".join(mine), lines=plain)[0], plain)
        self.assertEqual(run("\n".join(mine), "give her a health bar", lines=plain)[0], mine)
        for bar in ("meter: panic 80", "battery: you 20"):
            asked = [f"[{bar}, happy] My fern drinks a lot.", *mine[1:]]
            self.assertEqual(run("\n".join(asked), f"add a {bar.split(':')[0]}", lines=plain)[0], asked)

    def test_a_typed_bar_stays_when_the_model_loses_its_other_values(self):
        mine = ["[hp: 100] My fern drinks a lot.", "[hp: 30] It looks a little yellow today.", "Now it swims in its own pot."]
        self.assertEqual(run("\n".join(mine).replace("[hp: 30] ", ""), lines=mine)[0][0], mine[0])

    def test_too_short_an_answer_is_refused(self):
        with self.assertRaisesRegex(ValueError, "unchanged"):
            run("It's fine now.")

    def test_only_a_keyword_line_is_an_empty_script(self):
        with self.assertRaises(ValueError):
            run("x", lines=SCRIPT[5:])


# the user's own script and what gemma3:12b answered, word for word (production, 2026-12-16)
LONG_DAY = """[sad] You look so drained, nya.
[pat] Come here, you need a recharge.
[happy] I'm making you a cozy nest!
[point] It’s all your favourite things, see?
[surprised] Oh dear, it's overflowing with plushies!
[think] Maybe a little less… fluff?
[wide] I’ll shrink the nest down, just a bit.
[emote: sweat] Whoops, it got really small.
[happy] It’s… a tiny pillow for your nose!
[emote: heart] All better now, right?
[sad] You look so drained, nya.""".split("\n")
BARE = [ln.split("] ")[1].replace("nest", "pile") for ln in LONG_DAY]
NEST = "nest doesn't make sense and should be reworded. Think puppyboy what would a puppy want, not a nest of course"
MISSING = "that is good but it's missing brackets"
STAGED = ["[Start video, Lavender is building a pile of plushies]"] + BARE[:-1] + ["[End video, Lavender winks]"]
MOM = ["[wide] Who's at the door?", "[+mom enter] Oh no.", "[angry] Mom: You forgot your lunch!", "[sad] I'm thirty, mom."]
KEPT = SF.keep_brackets


def bare(lines):
    return [SF.re.sub(r"\[[^\]]*\]\s*", "", ln) for ln in lines]


class Brackets(unittest.TestCase):
    def test_the_users_script_keeps_its_directions(self):
        out, _ = run("\n".join(BARE), NEST, LONG_DAY)
        self.assertEqual(out, [ln.replace("nest", "pile") for ln in LONG_DAY])

    def test_missing_brackets_are_asked_for_and_added(self):
        words = {str(n): w for n, w in enumerate(["sad", "wave", "happy", "point", "surprised", "explodes", "", "walk_to"], 1)}
        with mock.patch.object(llm, "chat_json", return_value=words):
            out, args = run("\n".join(STAGED), MISSING, BARE)
        self.assertEqual(out, ["[sad] " + BARE[0], "[wave] " + BARE[1], "[happy] " + BARE[2], "[point] " + BARE[3],
                               "[surprised] " + BARE[4]] + BARE[5:-1])
        self.assertIn(SF.LW.STORY_WORDS, args[2])
        self.assertNotIn("No new kinds", args[2])

    def test_no_directions_at_all_leaves_the_script_alone(self):
        for answer in ({"return_value": {}}, {"side_effect": ValueError("no json")}):
            with mock.patch.object(llm, "chat_json", **answer), self.assertRaisesRegex(ValueError, "unchanged"):
                run("\n".join(STAGED), MISSING, BARE)

    def test_when_nobody_is_asked_again(self):
        with mock.patch.object(llm, "chat_json") as again:
            self.assertEqual(run("\n".join(LONG_DAY), MISSING, BARE)[0], LONG_DAY)
            for note in ("less camera moves", "make it funnier", "her emotions are unclear"):
                self.assertEqual(run("\n".join(BARE), note, BARE)[0], BARE)
            for note in ("put the brackets back", "don't remove the brackets", "I'm not happy with the ending"):
                self.assertEqual(run("\n".join(bare(LONG_DAY)), note, LONG_DAY)[0], LONG_DAY)
        again.assert_not_called()

    def test_an_answer_with_any_direction_isnt_filled_up(self):
        was = ["[sad] " + BARE[0], BARE[1], "[happy] " + BARE[2], BARE[3], BARE[4]]
        new = ["[scared] " + BARE[0]] + was[1:]
        with mock.patch.object(llm, "chat_json") as again:
            for note in ("change the bracket on line 1 to scared", "the bracket on line 1 is wrong", "add a camera to line 1",
                         "keep the brackets, change the ending", "the joke needs work, the actions are good"):
                self.assertEqual(run("\n".join(new), note, was)[0], new)
        again.assert_not_called()

    def test_a_rewrite_for_another_wish_is_kept_without_them(self):
        new = BARE[:-1] + ["Now give me the pillow back."]
        with mock.patch.object(llm, "chat_json", return_value={}):
            self.assertEqual(run("\n".join(new), "make the ending funnier and add brackets", BARE)[0], new)
            with self.assertRaisesRegex(ValueError, "unchanged"):
                run("\n".join(new), MISSING, BARE)

    def test_an_answer_with_directions_is_left_alone(self):
        for new in (["[scared] Who's at the door?", "[happy] Oh no."] + bare(MOM)[2:],
                    ["[wide] Who's at the door?", "Oh no.", "[angry] I forgot my lunch!", "I'm thirty."]):
            self.assertIs(KEPT(MOM, new), new)
        self.assertEqual(KEPT(MOM[:2], bare(MOM[:2])), bare(MOM[:2]))          # two lines aren't "wholesale"

    def test_what_the_note_takes_out_stays_out(self):
        old = ["[sad, texts: hey / u there] I keep texting you.", "[fire: kettle, scared] The kettle is burning.",
               "[hat: party, happy] It is my birthday.", "[emote: heart, wave] I love this day.",
               "[sfx: door creak, think] Somebody is coming in.", "[cutaway: cake, wide] The cake is huge."]
        for note, word in (("remove the texts", "texts:"), ("less fire please", "fire:"), ("lose the hat", "hat:"),
                           ("no emotes", "emote:"), ("remove the sound effects", "sfx:"), ("drop the cutaways", "cutaway:"),
                           ("take the party hat out", "hat:"), ("don't want the cake", "cutaway:"), ("stop waving", "wave"),
                           ("get rid of the [scared] face", "scared"), ("no wide shots", "wide"),
                           ("a wig instead of the hat", "hat:"), ("she shouldn't wave", "wave"), ("don't let her wave", "wave"),
                           ("there should not be a fire", "fire:")):
            out = "\n".join(KEPT(old, bare(old), note))
            self.assertNotIn(word, out, note)
            self.assertEqual(out.count("["), 6, note)
        for note in ("remove the brackets", "take the directions out"):
            self.assertEqual(KEPT(old, bare(old), note), bare(old))
        for note in ("less boring, happy ending", "I'm not happy with the ending", "why did you drop the texts?",
                     "you shouldn't remove the texts", "don't let the brackets disappear"):
            self.assertEqual(KEPT(old, bare(old), note), old)

    def test_a_rewritten_line_gets_a_mood_at_most(self):
        old = ["[happy] I made some tea.", "[fire: kettle, scared] The kettle is burning down the kitchen!", "[sad] I loved it."]
        hug = "Turns out it only wanted a hug."
        self.assertEqual(KEPT(old, ["I made some tea.", hug, "I loved it."]), [old[0], "[scared] " + hug, old[2]])
        self.assertEqual(KEPT(old, ["I made some tea.", hug, "Aww.", "I loved it."]), [old[0], hug, "Aww.", old[2]])

    def test_people(self):
        self.assertEqual(KEPT(MOM, bare(MOM)), MOM)
        unnamed = [b.replace("Mom: ", "") for b in bare(MOM)]
        self.assertEqual(KEPT(MOM, unnamed), MOM)                                       # "..., mom." still names her
        self.assertEqual(KEPT(MOM, unnamed, "give mom's line to Lavender")[2], unnamed[2])
        for note in ("Lavender says line 3", "Lavender should say line 3", "give line 3 to Lavender"):
            self.assertEqual(KEPT(MOM, unnamed, note, ("Lavender", "catgirl"))[2], unnamed[2], note)
        self.assertEqual(KEPT(MOM, unnamed, "Lavender is too calm", ("Lavender", "catgirl")), MOM)
        alone = ["Who's at the door?", "Oh no.", "You forgot your lunch!", "I'm thirty, duh."]
        self.assertEqual(KEPT(MOM, alone), ["[wide] " + alone[0], *alone[1:3], "[sad] " + alone[3]])
        # the cleanup brings a speaker on by itself: not twice, and not as someone solid
        ghost = ["[+past_self appear ghost, sad] Past Self: You left me.", "[scared] Oh.", "[sad] Sorry."]
        self.assertEqual(KEPT(ghost, ["[+past_self enter] Past Self: You left me.", "Oh.", "Sorry."]), ghost)
        self.assertEqual(KEPT(MOM, bare(MOM[:2]) + ["[+mom enter] Mom: You forgot your lunch!", "I'm thirty, mom."]), MOM)

    def test_a_thing_that_is_gone_stays_gone(self):
        old = ["[@ kitchen, happy] I am alone in the kitchen.", "[sad] Nobody is here.", "[wave] Oh, hello."]
        new = ["I am alone in the garden.", "Nobody is here.", "Oh, hello."]
        for note in ("garden instead of the kitchen", "use the garden"):
            self.assertEqual(KEPT(old, new, note), ["[happy] " + new[0], *old[1:]])
        self.assertEqual(KEPT(old, bare(old)), old)
        old = ["[+dragon enter, scared] A dragon landed here.", "[hold: cup] My cup is hot.", "[hug dragon] I like it here."]
        self.assertEqual(KEPT(old, ["A pigeon landed here.", "My tea is hot.", "I like it here."], "less dragon"),
                         ["[scared] A pigeon landed here.", "My tea is hot.", "I like it here."])


if __name__ == "__main__":
    unittest.main()
