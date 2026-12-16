"""Who says what (2026-12-16, the user: "co-actors and other characters are not talking and lavender is taking their
lines"). The lines are real ones from production's writer.
python -m unittest discover tests"""
import contextlib
import io
import math
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import actors  # noqa: E402
import autodirect  # noqa: E402
import llm_writer as W  # noqa: E402

HER = {"name": "Lavender", "id": "catgirl"}
ROSIE = {"name": "Rosie", "aliases": ["puppygirl", "Rosie"], "about": 'She makes a dog sound of "arrf" or "woof"'}
CAST_PY = (Path(__file__).resolve().parent.parent / "pipeline" / "blender_cast.py").read_text(encoding="utf-8")


def draft(answer, others=()):
    with mock.patch("llm.chat", lambda *a, **k: answer), contextlib.redirect_stdout(io.StringIO()):
        return W._draft("", "", "", "", 0, 12, list(others), HER)[0]


def says(line):
    m = re.match(r"(?:\[[^\]]*\]\s*)*(?:([A-Z][\w ]{0,30}):\s)?", line)
    return (m.group(1) or "").lower()


class GuestsSayTheirOwnLines(unittest.TestCase):
    def speakers(self, *lines):
        return [says(x) for x in draft("\n".join(lines))]

    def test_the_cheese_puff_friend(self):
        got = draft("I found the war letters, nya!\n[+friend enter] Seriously? Fighting over Cheese Puffs?\n"
                    "They had generals, nya.\nName: It's ridiculous! But... they did seem oddly dedicated.")
        self.assertEqual([says(x) for x in got], ["", "friend", "", "friend"])
        self.assertIn("ridiculous", got[3])

    def test_the_line_they_come_in_on(self):
        for who, line in (("mom", "[+mom enter] Honey, build it smaller!"),
                          ("tourist", "[+tourist enter] Excuse me, is this the dinosaur exhibit?"),
                          ("mark", "[+mark enter] \u201cSeriously? You thought I'd mind?\u201d"),
                          ("remy", "[+remy] \"Forever\" isn't a joke, Lavender.")):
            self.assertEqual(self.speakers("I built a server, nya!", line), ["", who], line)

    def test_two_people_in_one_line_and_a_told_quote(self):
        self.assertEqual(self.speakers("Glitter day, nya!", "[+grandma enter] Grandma! No glitter. Grandma: It's festive!"),
                         ["", "", "grandma"])
        self.assertEqual(self.speakers("Party, nya!", "[+uncle enter] \"Blast off!\" Uncle yells"), ["", "uncle"])

    def test_a_title_with_a_dot_and_a_plus_before_the_label(self):
        got = draft("Jokes, nya!\n[+dr enter] Dr. Anya: Focus is about expectation.\nDr. Anya: You're a conductor.")
        self.assertEqual([says(x) for x in got], ["", "dr anya", "dr anya"])
        self.assertEqual("\n".join(got).count("+"), 1)
        self.assertEqual(self.speakers("Robots, nya!", "+mom: Robotics is just helping."), ["", "mom"])

    def test_what_is_hers_stays_hers(self):
        for line in ("[+mom enter] Mom! I'm talking like a toddler, nya!", "[+uncle enter] Uncle, put the flamingo down!",
                     "[+friend enter] And now the laptop is gone.", "[+snail enter] Whoa! He likes it too, nya!",
                     "[+cow enter] Guess I'm free now!", "My boss said \"you are late\" again."):
            self.assertEqual(self.speakers("It began small, nya!", line), ["", ""], line)
        self.assertEqual(self.speakers("[+mom enter] Guess who found my server?", "It was loud, nya.")[0], "")

    def test_a_quote_is_theirs_and_her_reaction_is_hers(self):
        for who, line, words, hers in (
                ("merlin", '[+merlin appear] "Five, you say?" A wizard? Seriously?', "Five, you say?", "A wizard? Seriously?"),
                ("jasper", '[+jasper enter] "Lost it, fam!" \u2013 a bus ticket, just like that.', "Lost it, fam!",
                 "A bus ticket, just like that."),
                ("uncle", '[+uncle enter] "Just go with it, Lavender." Seriously?', "Just go with it, Lavender.", "Seriously?")):
            got = draft("Odd day, nya!\n" + line)
            self.assertEqual([says(x) for x in got], ["", who, ""], line)
            self.assertTrue(got[1].startswith("[+" + who) and words in got[1] and hers not in got[1], got)
            self.assertEqual(got[2], hers)

    def test_her_telling_who_came_is_hers(self):
        for line in ("[+friend enter] The front door burst open.", "[+mark enter] A stranger walked into my kitchen.",
                     "[+mom enter] Oh no, I forgot to hide the vodka!", "[+grandma enter] My whole family showed up.",
                     "[+robot enter] My stomach is screaming at \u2026 you, Robo-Bowl!"):
            self.assertEqual(self.speakers("Odd day, nya!", line), ["", ""], line)
        self.assertEqual(self.speakers("Odd day, nya!", '[+mom enter] "The soup is cold!"'), ["", "mom"])

    def test_no_kind_shows_a_name_label_to_copy(self):
        import templates
        self.assertNotIn("Name:", str(templates.TEMPLATES))

    def test_a_stage_note_is_nobodys_line(self):
        self.assertNotIn("second appearance", " ".join(draft("Hi, nya!\n[+mom enter] Mom: Dinner!\nName: (second appearance)")))

    def test_every_beat_of_their_line_is_theirs(self):
        script = "\n".join(draft("I built a server, nya!\n[+mom enter] Honey, build it smaller! It eats all of our power "
                                 "and the cat sleeps on it every single night!"))
        with contextlib.redirect_stdout(io.StringIO()):
            shots = autodirect.direct(script, "cafe", simple=True, beat_words=4)["shots"]
        theirs = [s for s in shots if re.search("Honey|smaller|power|sleeps|night", s.get("line") or "")]
        self.assertGreater(len(theirs), 1)
        self.assertEqual({s.get("speaker") for s in theirs}, {"mom"})


class CoStarsTalk(unittest.TestCase):
    def test_only_the_sound_itself_is_their_line(self):
        lines = "Fans mailed a cake, nya!\nArf! Woof!\nShe stared at me. Arf!\nIt started as bread, arf!"
        self.assertEqual([says(x) for x in draft(lines, [ROSIE])], ["", "rosie", "", ""])
        self.assertEqual([says(x) for x in draft(lines)], ["", "", "", ""])               # (she isn't in this one)

    def story(self, answers, edit):
        best = mock.Mock(side_effect=lambda u, m, t, outs, *a: outs[0])
        with mock.patch.object(W, "_draft", side_effect=[(a, 0) for a in answers]), mock.patch.object(W, "best_draft", best), \
                mock.patch("story_editor.plan", return_value=None), mock.patch("story_editor.edit", edit):
            W.story_script("", "", "Cake", HER, {}, 3, "", "", [ROSIE], "auto", "", "", set(), 0.8, drafts=2,
                           log=lambda *a: None)
        return best

    def test_a_draft_where_the_co_star_is_silent_loses(self):
        mute, good, got = ["One.", "Two.", "Three."], ["One.", "Rosie: Arf!", "Three."], []

        def edit(url, model, title, out, rewrite, *a):
            got.extend([out, rewrite(out, "")])
            return out, None
        self.story([mute, good, mute], edit)
        self.assertEqual(got, [good, []])                       # ... and a rewrite that loses their lines isn't taken


class SeenTalking(unittest.TestCase):
    def test_names_say_man_or_woman(self):
        self.assertFalse((actors.FEMALE_NAMES | actors.MALE_NAMES) & set("alex sam chris charlie kris max kim".split()))
        for who, sex in (("mark", "male"), ("noelle", "female"), ("brenda", "female"), ("jasper", "male")):
            self.assertEqual(actors.person_gender(who), sex, who)
        self.assertEqual(actors.person_gender("zorp", "a mark on the chin"), actors.person_gender("zorp"))

    def test_a_guest_turns_only_as_far_as_their_camera_sees_their_mouth(self):
        class V:
            def __init__(self, x, y, z=0.0):
                self.x, self.y = x, y
            length = property(lambda s: math.hypot(s.x, s.y))
            __sub__ = lambda s, o: V(s.x - o.x, s.y - o.y)       # noqa: E731
            __neg__ = lambda s: V(-s.x, -s.y)                    # noqa: E731
            angle = lambda s, o: math.acos(max(-1.0, min(1.0, (s.x * o.x + s.y * o.y) / (s.length * o.length))))  # noqa: E731

        build = (Path(__file__).resolve().parent.parent / "pipeline" / "blender_build.py").read_text(encoding="utf-8")
        ns = {}
        exec(re.search(r"def in_way\(.*?\n\n\n", build, re.S).group(0), ns)

        class B:
            TALK_TURN = 0.65
            in_way = staticmethod(ns["in_way"])
            lerp_angle = staticmethod(lambda a, b, k: a + (b - a) * k)
        ns.update(B=B, math=math, Vector=lambda t: V(*t), yaw_to=lambda a, b: math.atan2(b.x - a.x, -(b.y - a.y)))
        exec(re.search(r"def talk_share\(.*?\n\n\n", CAST_PY, re.S).group(0), ns)
        self.assertEqual(ns["talk_share"](V(0, 0), [V(3, 1)]), 0.65)                     # she's beside them: as before
        self.assertLess(ns["talk_share"](V(0, 0), [V(1.2, -0.9)]), 0.65)                 # in front: less of a turn


if __name__ == "__main__":
    unittest.main()
