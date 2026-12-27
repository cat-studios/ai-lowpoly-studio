"""Gameplay part 2: what the character says over the video (pipeline/commentary.py). No AI is ever really asked here.
python -m unittest discover tests"""
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

for _d in ("pipeline", "web", "tests"):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / _d))
import catalog  # noqa: E402
import commentary as C  # noqa: E402
import gameplay as G  # noqa: E402
import llm  # noqa: E402
import studiotrace  # noqa: E402
from gamemedia import ff  # noqa: E402

CFG = {"url": "http://127.0.0.1:11434", "model": "writer", "vision_model": "eyes"}
WORDS = "door shop walk farm grass sun gate path fence cow tree sky rain bird wall".split()


def part(start, end, whole=False):
    return {"start": start, "end": end, "crop": 0.5, "whole": whole}


def looks(*ats, screen="a farm with a locked shop"):
    """Looks of 5 s with these middles, as watch gives them."""
    return [{"at": at, "begin": at - 2.5, "done": at + 1.88, "part": 0, "seen": {"screen": screen, "changed": "she walks to the door", "result": "playing", "exciting": 1,
                                           "scoreboard": False}} for at in ats]


def every5(total):
    return looks(*[k + 2.5 for k in range(0, int(total), 5)])


class Case(unittest.TestCase):
    """self.line(k) = what every draft says at moment k (1...), self.verdict(line) = what the check says about it."""

    def setUp(self):
        self.asked, self.sent, self.best = [], [], 1
        self.line = lambda k: f"nice {WORDS[k - 1]}, me."
        self.verdict = lambda line: {"name": False, "backed": True, "clean": True, "speaker": True}
        for p in (mock.patch.object(C, "EVERY", 6), mock.patch.object(llm, "_chat_routed", self.routed),       # (the seconds here are for that)
                  mock.patch("builtins.print"), mock.patch.object(studiotrace, "event")):
            self.last = p.start()
            self.addCleanup(p.stop)
            if p.attribute == "print":
                self.said = self.last
        self.event = self.last

    def answer(self, system, user):
        if system == C.JUDGE:
            return {"best": self.best}
        if system.startswith("You check one line"):
            return self.verdict(user.rsplit("The line: ", 1)[1])
        return {"lines": [{"moment": k, "feeling": "smug", "line": self.line(k)} for k in range(1, len(re.findall(r"^\d+\. \(at", user, re.M)) + 1)]}

    def routed(self, url, payload, has_images=False):
        self.assertTrue(llm._stays_here())
        system, user = (m["content"] for m in payload["messages"])
        self.asked.append(system)
        self.sent.append(payload)
        got = self.answer(system, user)
        if isinstance(got, Exception):
            raise got
        return {"message": {"content": got if isinstance(got, str) else json.dumps(got)}}

    def write(self, total=30, seen=None, mode="player", game="", hint="", character=None):
        return C.write(every5(total) if seen is None else seen, total, mode, character or {"about": ""}, game, hint, CFG)

    def told(self, what):
        """What the AI was sent, of the calls whose rules begin like this."""
        return [p["messages"][1]["content"] for p in self.sent if p["messages"][0]["content"].startswith(what)]

    def drafts(self):
        return sum(s.startswith("You write") for s in self.asked)


class Lines(Case):
    def test_as_many_as_fit(self):
        for total, n in ((5, 1), (9, 2), (15, 3), (30, 5), (60, 10), (89.97, 15)):
            got, how = self.write(total)
            self.assertEqual((len(got), how), (n, "ai"), total)
            self.assertLessEqual(got[0]["at"], 2)
            self.assertLessEqual(got[-1]["at"], max(1, total - 3))
            for a, b in zip(got, got[1:]):
                self.assertGreaterEqual(b["at"] - a["at"], C.APART)
            self.assertTrue(all(g["feeling"] == "smug" and g["line"].endswith(", me.") for g in got))
        self.assertEqual({p["options"]["num_predict"] for p in self.sent if p["messages"][0]["content"].startswith("You write")}, {1500})
        self.assertEqual({p["model"] for p in self.sent}, {"writer"})

    def test_the_last_one_is_about_the_last_thing_seen(self):
        seen = every5(30)
        seen[-1]["seen"]["screen"] = "a sunset"
        self.write(30, seen)
        user = self.sent[0]["messages"][1]["content"]
        self.assertIn("a sunset", user.splitlines()[-1])
        self.assertIn("(at 27 s)", user.splitlines()[-1])

    def test_little_was_seen(self):
        got, _ = self.write(60, looks(2.5, 7.5))                    # the AI had no time for the rest: she isn't done after 10 s
        self.assertEqual(got[-1]["at"], 57)
        self.assertGreaterEqual(len(got), 8)
        self.assertIn("Not seen.", self.sent[0]["messages"][1]["content"].splitlines()[-1])

    def test_a_line_that_is_not_sure_becomes_a_reaction(self):
        for bad in ({"backed": False}, {"name": True}, {"speaker": False}, {"clean": False}, {"clean": None}, {"backed": "maybe"}, {"name": None}, {"speaker": "yes"}):
            self.verdict = lambda line, bad=bad: {"name": False, "backed": True, "clean": True, "speaker": True, **(bad if "farm" in line else {})}
            got, how = self.write(30)
            self.assertEqual(how, "ai")
            self.assertEqual([k for k, g in enumerate(got) if g["line"] in C.REACTIONS["player"]], [3], bad)
        self.verdict = lambda line: {}
        self.assertEqual(self.write(30)[1], "reactions")

    def test_what_is_never_said(self):
        for bad in ("Marko got me again.", "Well, Marko got me.", "xx_marko got me", "marko99 got me", "Žygis got me", "oh, MARKO", "Seriously?", "oh come on",
                    "you will not replace us", "nice nudes", "one two three four five six seven eight nine ten eleven twelve thirteen", "", None, 7,
                    ["a"], "retard moment", "that's so gay", "suck my dick", "what a cunt", "nice european looks", "[waves] hi", "*sighs* fine", "...", "Minecraft is calm.", "No line", "(no line)", "no line needed.", "None", "null", "N/A", "Not seen."):
            self.line = lambda k, bad=bad: bad if k == 2 else f"nice {WORDS[k - 1]}"
            got, how = self.write(30)
            self.assertEqual(how, "ai", bad)
            self.assertEqual([k for k, g in enumerate(got) if g["line"] in C.REACTIONS["player"]], [1], bad)

    def test_a_name_in_small_letters(self):
        self.line = lambda k: "marko got me" if k == 1 else f"nice {WORDS[k - 1]}"
        self.verdict = lambda line: {"name": "marko" in line, "backed": True, "clean": True, "speaker": True}
        self.assertIn(self.write(30)[0][0]["line"], C.REACTIONS["player"])

    def test_ordinary_lines_pass(self):
        for line in ("Locked. Of course.", "I've never liked doors. I'm fine.", "WAIT. It's closed?", "Don't.", "They'll love my Stardew era.",
                     "The door's closed. Cool.", "Nailed it.", "Flawless.", "Potatoes again? Rude.", "Watering plants. Living the dream.", "Majestic.",
                     "Betrayed by a fence.", "Suspiciously quiet out here.", "Gnomes. It's always gnomes.", "Fences are a government plot.",
                     "Oh no. Feelings.", "Cozy. Too cozy.", "Crops don't judge me.", "Tactical nap.", "Panic is a strategy.", "Delicious.",
                     "Magnificent.", "Boldest walk of my life.", "2nd try. Fine.", "3 cows. Nice.", "100% on purpose.", "It's 3D.", "Damn, that's a shitty door.", "Only 2 left.",
                     "Level 3 just started.", "Day 1 again. Great.", "I have a niggling feeling.", "Cock the gun already.", "Holy hell, a cow.",
                     "Son of a bitch.", "Bitch, please.", "Headshot. Wait, whose?", "Critical hit. To my ego.", "Three lives left. Rich.", "Suck it, gravity.",
                     "Grinding all day.", "5000 gold. Mine."):
            self.assertEqual(C._line(line, "Stardew Valley"), line)
        self.assertEqual(C._line("My Stardew era.", ""), "")

    def test_names_do_not(self):
        for line in ("Marko got me.", "River got me.", "Sky is dead.", "Rain killed me.", "Buddy got me.", "Don got me.", "Kelly got me.", "Emily, no.",
                     "Sterling got me.", "Fred. Again.", "Chris again.", "oh, Majesting got me", "1337 got me.", "killed by 1337", "Mar-ko died.", "m4rko died",
                     "Sterling. Again.", "Shadowking got me.", "Oh no. Reckless just killed me.", "Wells got me.", "oh no, Wells again", "Well, Potatoes, hi", "42 stole it.",
                     "\u30de\u30eb\u30b3 got me", "\u041c\u0430\u0440\u043a\u043e got me", "\u043c\u0430\u0440\u043a\u043e got me"):
            self.assertEqual(C._line(line, ""), "", line)

    def test_words_of_the_picture_may_start_a_line(self):
        self.assertEqual(C._line("Turnips. My turnips.", ""), "")
        self.line = lambda k: "Turnips. My turnips." if k == 2 else f"nice {WORDS[k - 1]}"
        self.assertEqual(self.write(30, looks(*[k + 2.5 for k in range(0, 30, 5)], screen="rows of turnips"))[0][1]["line"], "Turnips. My turnips.")
        self.assertIn(self.write(30, hint="playing with my friend turnips")[0][1]["line"], C.REACTIONS["player"])      # a name in small letters

    def test_signs(self):
        for raw, line in (("\u201cWait \u2014 what\u2019s that?\u201d \U0001f600", "Wait, what's that?"), ("10/10. Nice.", "10 out of 10. Nice."),
                          ("Okay\u2026fine.", "Okay... fine."), ("Wait\u2026?", "Wait...?"), ("door/wall", "door wall"),
                          ("I'm just *so* fast. *That's* skill.", ""), ("I'm just *so* fast, oh *that's* skill.", "I'm just so fast, oh that's skill."),
                          ("oh fine *sighs*", ""), ("oh fine *sigh*", ""), ("well *gasp* a door", ""), ("okay *laughing* sure", ""), ("fine. *giggle*", ""),
                          ("okay *giggling* sure", ""), ("okay *nodding* sure", ""), ("okay *eyeroll* sure", ""), ("okay *cries* sure", "")):
            self.assertEqual(C._line(raw, ""), line)

    def test_the_same_line_twice(self):
        self.line = lambda k: ("nice door.", "Nice, door!", "nice... door")[k % 3]
        got, _ = self.write(60)
        self.assertEqual(sum(C._same(g["line"]) == "nicedoor" for g in got), 1)
        self.assertEqual(len({g["line"] for g in got}), 10)

    def test_the_judge_picks(self):
        tries = iter(["one", "two", "three"] * 2)

        def answer(system, user, plain=self.answer):
            if system.startswith("You write"):
                self.line = lambda k, word=next(tries): f"{word} {WORDS[k - 1]}"
            return plain(system, user)
        self.answer, self.best = answer, "2"
        self.assertTrue(all(g["line"].startswith("two ") for g in self.write(30)[0]))
        self.best = "none"
        self.assertTrue(all(g["line"].startswith("one ") for g in self.write(30)[0]))

    def test_a_thin_draft_is_no_choice(self):
        tries = iter((5, 2, 3))

        def answer(system, user, plain=self.answer):
            if system.startswith("You write"):
                n = next(tries)
                self.line = lambda k: f"try{'abcdef'[n]} {WORDS[k - 1]}" if k <= n else None
            return plain(system, user)
        self.answer, self.best = answer, 2
        self.write(30)
        judged = self.told("You get several sets")[0]
        self.assertEqual([x in judged for x in ("tryf", "tryc", "tryd")], [True, False, True])      # 2 of 5 is under 60 %, 3 isn't

    def test_the_check_knows_the_past_only(self):
        seen = every5(60)
        for k, m in enumerate(seen):
            m["seen"].update(screen=f"screen{k:02}", changed=f"change{k:02}")
        seen[5]["seen"].update(result="died", exciting=9)
        got, _ = self.write(60, seen, hint="a hint", game="Farming")
        checks = self.told("You check")
        self.assertEqual(len(checks), 10)
        for g, user in zip(got, checks):
            for k, m in enumerate(seen):
                self.assertEqual(f"change{k:02}" in user, m["done"] <= g["at"], (g, k))
                self.assertFalse(f"screen{k:02}" in user and m["begin"] > g["at"], (g, k))
            self.assertIn("a hint", user)
            self.assertIn("The game is Farming.", user)
            self.assertEqual(g["line"], user.rsplit("The line: ", 1)[1])
            self.assertNotIn(g["line"], user.rsplit("The line: ", 1)[0])
        self.assertIn("screen00", checks[0])                        # the first line: what is on screen, not what comes of it
        self.assertEqual(checks[-1].count("died"), 1)
        for user in self.told("You write"):
            self.assertTrue(all(f"change{k:02}" in user for k in range(11)))        # looks without a line are told too
            self.assertIn("Before: On screen", user)
            self.assertEqual(len(re.findall(r"(?m)^.*\(at", user)), len(got))    # one row for each line, none for the others
            self.assertNotIn("no line", (C.DRAFT + user).lower())    # (it said that)
            self.assertNotIn("change11", user)                      # it ends after her last line has begun

    def test_a_death_gets_a_line(self):
        for k in range(1, 11):
            seen = every5(60)
            seen[k]["seen"].update(result="died", exciting=1)
            for m in seen:
                m["seen"]["exciting"] = m["seen"]["exciting"] if m is seen[k] else 8
            got, _ = self.write(60, seen)
            if k < 10:                                              # (the last but one is within 3 s of her last line)
                self.assertIn(seen[k]["done"], [g["at"] for g in got])
            self.assertIn("Result: died", self.told("You write")[-1])

    def test_never_more_than_fit(self):
        for total in (45, 60, 90):
            for a in range(total // 5):
                for b in range(a):
                    seen = every5(total)
                    seen[a]["seen"]["result"] = seen[b]["seen"]["result"] = "died"
                    ats = [s["at"] for s in C._slots(seen, total)[0]]
                    self.assertLessEqual(len(ats), round(total / 6), (total, a, b))
                    self.assertLessEqual(max(y - x for x, y in zip(ats, ats[1:])), 11, (total, a, b))

    def test_a_joke_may_be_new(self):
        self.assertIn("a joke, an absurd excuse or theory, also one she made before, is fine", C.CHECK)

    def test_the_more_exciting_one(self):
        seen = every5(60)
        self.assertNotIn(seen[0]["done"], [g["at"] for g in self.write(60, seen)[0]])
        seen[0]["seen"]["exciting"] = 5
        self.assertIn(seen[0]["done"], [g["at"] for g in self.write(60, seen)[0]])

    def test_never_before_it_has_happened(self):
        seen = every5(60)
        got, _ = self.write(60, seen)
        self.assertEqual((got[0]["at"], got[0]["from"]), (1.0, 0.0))
        for g in got[1:-1]:
            self.assertIn(g["from"], [m["done"] for m in seen])
            self.assertEqual(g["from"], g["at"])
        self.assertEqual((got[-1]["at"], got[-1]["from"]), (57, 55))        # only the screen is told, which is there from 55 s on
        self.verdict = lambda line: {}
        self.assertEqual({g["from"] for g in self.write(60, seen)[0]}, {0.0})       # reactions are true at any time

    def test_the_joke_so_far(self):
        self.verdict = lambda line: {"name": False, "backed": "shop" not in line, "clean": True, "speaker": True}
        self.write(30)
        checks = self.told("You check")
        self.assertNotIn("She said before", checks[0])
        self.assertIn("She said before (her jokes, not facts): nice door, me. / nice walk, me.", checks[3])
        self.assertNotIn("shop", checks[-1].replace("locked shop", ""))              # what was thrown out was never said

    def test_another_try_for_a_refused_line(self):
        tries = iter(["one", "two", "three"])

        def answer(system, user, plain=self.answer):
            if system.startswith("You write"):
                self.line = lambda k, word=next(tries): "same thing." if word == "two" and k == 3 else f"{word} {WORDS[k - 1]}"
            return plain(system, user)
        self.answer = answer
        self.verdict = lambda line: {"name": False, "backed": line not in ("one walk", "one farm", "two farm", "three farm"), "clean": True, "speaker": True}
        got = [g["line"] for g in self.write(30)[0]]
        self.assertEqual(got[:3] + got[4:], ["one door", "one shop", "same thing.", "one grass"])
        self.assertIn(got[3], C.REACTIONS["player"])                # all three were refused
        self.assertEqual(len(self.told("You check")), 1 + 1 + 2 + 3 + 1)

    def test_the_best_try_goes_first(self):
        tries = iter(["one", "two", "three"])

        def answer(system, user, plain=self.answer):
            if system.startswith("You write"):
                word = next(tries)                                  # the second try says the first one's last line at moment 2
                self.line = lambda k: "the punchline." if (word, k) in (("one", 5), ("two", 2)) else f"{word} {WORDS[k - 1]}"
            return plain(system, user)
        self.answer = answer
        self.verdict = lambda line: {"name": False, "backed": line != "one shop", "clean": True, "speaker": True}
        with mock.patch.object(C, "DRAFTS", 2):
            got = [g["line"] for g in self.write(30)[0]]
        self.assertEqual((got[0], got[-1]), ("one door", "the punchline."))
        self.assertIn(got[1], C.REACTIONS["player"])

    def test_a_broken_answer_is_not_the_end(self):
        tries = iter(["one", "two", "three"])

        def answer(system, user, plain=self.answer):
            if system.startswith("You write"):
                self.line = lambda k, word=next(tries): f"{word} {WORDS[k - 1]}"
            return "broken" if user.endswith("The line: one walk") else plain(system, user)
        self.answer = answer
        self.assertEqual([g["line"] for g in self.write(30)[0]], ["one door", "one shop", "two walk", "one farm", "one grass"])

    def test_not_for_ever(self):
        now = [0]

        def answer(system, user, plain=self.answer):
            now[0] += 100
            return plain(system, user)
        self.answer = answer
        with mock.patch.object(C.awake, "clock", lambda: now[0]), mock.patch.object(C, "DRAFTS", 9):
            self.write(90)
        self.assertEqual((self.drafts(), len(self.told("You check"))), (4, 2))

    def test_any_character(self):
        for who in (None, {}, {"about": None}, "id"):
            self.assertEqual(len(C.write(every5(30), 30, "player", who, "", None, CFG)[0]), 5)

    def test_no_answer(self):
        half = '{"lines": [{"moment": 1, "line": "nice do'
        for raw in (OSError("off"), llm.LocalOff("off"), TimeoutError("slow"), "", half, "[]", {"lines": None}, {"lines": [1, {"moment": "x"}, None]}, {}):
            self.answer = lambda system, user, raw=raw: raw
            got, how = self.write(30)
            self.assertEqual(how, "reactions", raw)
            self.assertEqual(len({g["line"] for g in got}), 5)
            self.assertTrue(all(g["line"] in C.REACTIONS["player"] for g in got))

    def test_nothing_seen(self):
        got, how = self.write(90, [], "teasing")
        self.assertEqual((len(got), how, self.asked), (15, "reactions", []))
        self.assertTrue(all(C.REACTIONS["teasing"][g["line"]] == g["feeling"] for g in got))

    def test_half_a_draft(self):
        self.line = lambda k: f"nice {WORDS[k - 1]}" if k < 3 else None
        got, how = self.write(30)
        self.assertEqual((how, [g["line"] in C.REACTIONS["player"] for g in got]), ("ai", [False, False, True, True, True]))

    def test_only_this_mode_is_told(self):
        for mode, other in (("player", "teasing"), ("teasing", "player")):
            self.asked.clear()
            self.write(30, mode=mode)
            self.assertEqual(self.drafts(), 3)
            self.assertIn(C.ROLE[mode], self.asked[0])
            self.assertIn(C.SPEAKER[mode], self.asked[-1])
            self.assertNotIn(C.ROLE[other], str(self.asked))

    def test_nothing_personal_is_kept(self):
        self.line = lambda k: f"nice {WORDS[k - 1]} secretline"
        for broken in (False, True):
            self.event.reset_mock()
            if broken:
                self.answer = lambda system, user: ValueError("secretline")
            self.write(30, looks(2.5, 7.5, 27.5, screen="a secretplace"), hint="my secrethint", game="Secretgame", character={"about": "a secretperson"})
            sent = self.sent[-1 if broken else 0]["messages"][1]["content"]
            for word in ("secretplace", "secrethint", "Secretgame", "secretperson"):
                self.assertIn(word, sent)
            self.assertTrue(self.event.call_count)
            self.assertNotIn("secret", (str(self.event.call_args_list) + str(self.said.call_args_list)).lower())
            self.assertIn("commentary", str(self.event.call_args_list))

    def test_other_calls_are_kept_as_before(self):
        llm._trace_ai({"model": "m", "messages": [{"role": "user", "content": "hello"}]}, "x", False, 0, False, answer="yes", error="E: why")
        kw = self.event.call_args.kwargs
        self.assertEqual((kw["messages"][0]["content"], kw["answer"], kw["error"]), ("hello", "yes", "E: why"))


class Watch(Case):
    def setUp(self):
        super().setUp()
        self.stills = []
        p = mock.patch.object(G, "_still", lambda path, t, chain="": self.stills.append(t) or "cGlj")
        p.start()
        self.addCleanup(p.stop)
        self.answer = lambda system, user: {"screen": "a secretfarm", "changed": "", "result": "playing", "exciting": 2}

    def test_every_look_stays_inside_a_part(self):
        parts = [part(10, 18), part(50, 53.1), part(60, 70, whole=True), part(100, 112)]
        got = C.watch("x.mp4", parts, "", CFG)
        self.assertEqual([m["part"] for m in got], [0, 0, 1, 3, 3])
        self.assertEqual([m["at"] for m in got], [2, 6, 9.55, 23.35, 27.85])
        self.assertEqual([(m["begin"], m["done"]) for m in got[:3]], [(0, 3.5), (4, 7.5), (8, 10.72)])
        self.assertEqual(got[0]["seen"]["screen"], "a secretfarm")
        edges = [(0, 8), (8, 11.1), (21.1, 33.1)]
        for k in range(0, len(self.stills), C.PICS):
            self.assertTrue(any(a < min(four) and max(four) < b for four in [self.stills[k:k + C.PICS]] for a, b in edges), k)
        users = [p["messages"][1]["content"] for p in self.sent]
        self.assertIn("about 1.0 seconds apart", users[0])
        self.assertIn("about 1.1 seconds apart", users[-1])
        self.assertEqual({p["model"] for p in self.sent}, {"eyes"})
        self.assertIn("Big blocks", C.LOOK)
        self.assertNotIn("secret", (str(self.event.call_args_list) + str(self.said.call_args_list)).lower())

    def test_the_ending_is_told(self):
        for parts in ([part(0, 30)], [part(0, 60)], [part(0, 23), part(50, 57)], [part(0, 25), part(50, 55)]):
            total = sum(p["end"] - p["start"] for p in parts)
            for result in ("won", "died"):
                self.stills.clear()
                self.sent.clear()
                self.answer = lambda system, user: {"screen": "a farm", "changed": "", "result": result if self.stills[-1] > total - 5 else "playing"}
                seen = C.watch("x.mp4", parts, "", CFG)
                self.assertEqual(seen[-1]["seen"]["result"], result)
                self.assertLessEqual(max(self.stills), total - 3)
                begins = total - parts[-1]["end"] + parts[-1]["start"]
                self.assertTrue(all(t > begins for t in self.stills[-C.PICS:]))
                self.answer = lambda system, user: Case.answer(self, system, user)
                got, _ = self.write(total, seen)
                last = got[-1]
                self.assertEqual(last["at"], last["from"])
                self.assertGreaterEqual(last["from"], self.stills[-1])
                self.assertLessEqual(last["at"], total - 3)
                self.assertIn(f"Result: {result}.", self.told("You write")[0].splitlines()[-1])
                self.assertIn(f"Result: {result}.", self.told("You check")[-1].split("She said before")[0].splitlines()[-1])

    def test_a_short_last_part(self):
        for length in (3, 4.9):                     # under 2 s would be left for a look: all of it is looked at
            self.stills.clear()
            got = C.watch("x.mp4", [part(0, 10), part(50, 50 + length)], "", CFG)
            self.assertEqual((got[-1]["begin"], got[-1]["at"]), (10, 10 + length / 2))
            self.assertAlmostEqual(self.stills[-1], 10 + length * 0.875)

    def test_whole_frames(self):
        got = C.watch("x.mp4", [part(k * 9, k * 9 + 3.117) for k in range(20)], "", CFG)      # 3.117 s = 94 frames = 3.1333 s in the cut
        self.assertEqual(got[-1]["begin"], C._up(19 * 94 / 30))
        for k, t in enumerate(self.stills):
            self.assertAlmostEqual(t, (k // C.PICS + (k % C.PICS + 0.5) / C.PICS) * 94 / 30)

    def test_not_for_ever(self):
        now = [0]

        def answer(system, user):
            now[0] += 100
            return {"screen": "a farm"}
        self.answer = answer
        with mock.patch.object(C.awake, "clock", lambda: now[0]):
            self.assertEqual(len(C.watch("x.mp4", [part(0, 90)], "", CFG)), 4)

    def test_the_ai_is_off(self):
        self.answer = lambda system, user: OSError("off")
        self.assertEqual(C.watch("x.mp4", [part(0, 30)], "", CFG), [])
        self.assertEqual(len(self.asked), 2)


class RealStill(unittest.TestCase):
    def test_a_real_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            ff("-f", "lavfi", "-i", "testsrc2=s=108x192:r=30:d=4", "-pix_fmt", "yuv420p", Path(tmp) / "cut.mp4")
            seen = []

            def ask(url, model, system, user, temperature, images=None, max_tokens=None):
                seen.append((len(images), len(set(images)), max_tokens))
                return {"screen": "a test"}
            with mock.patch.object(llm, "chat_json", ask):
                got = C.watch(Path(tmp) / "cut.mp4", [part(5, 9)], "", CFG)
        self.assertEqual((seen, [m["at"] for m in got]), ([(4, 4, 600)], [2]))


class Often(unittest.TestCase):
    def test_she_talks_a_lot(self):
        """A line about every 4 s: nowhere long silences, whatever the exciting looks are, and never two within 3 s."""
        for total, least in ((10, 2), (15, 3), (17, 3), (20, 4), (30, 6), (45, 9), (60, 12), (90, 19)):
            looks_ = max(1, round((total - C.LAST) / C.LOOK_EVERY))
            span = (total - C.LAST) / looks_
            for big in range(looks_):
                seen = [{"at": (k + 0.5) * span, "begin": k * span, "done": C._up((k + 0.875) * span), "part": 0, "seen": {
                    "screen": "x", "changed": "", "result": "died" if k == big else "playing", "exciting": k * 7 % 10}} for k in range(looks_)]
                ats = [s["at"] for s in C._slots(seen, total)[0]]
                gaps = [b - a for a, b in zip(ats, ats[1:])]
                self.assertGreaterEqual(len(ats), least, (total, big))
                self.assertLessEqual(len(ats), total / 4 + 0.5)
                self.assertGreaterEqual(min(gaps), C.APART)
                self.assertLessEqual(max(gaps), 8.2, (total, big))


class Lists(unittest.TestCase):
    def test_reactions(self):
        for mode, bank in C.REACTIONS.items():
            self.assertGreaterEqual(len(bank), 25)
            for line, feeling in bank.items():
                self.assertEqual(C._line(line, ""), line)
                self.assertIn(feeling, C.FEELINGS)
                if mode == "player":
                    self.assertNotRegex(line.lower(), r"\byou")

    def test_gestures(self):
        self.assertEqual(set(C.FEELINGS), set(catalog.EXPRESSIONS))
        moving = {name for name, (_, moves) in catalog.ANIMS.items() if moves}
        for names in C.FEELINGS.values():
            self.assertGreaterEqual(len(names), 3)
            for name in names:
                self.assertIn(name, catalog.BUILTIN_ANIMS)
                self.assertNotIn(name, moving | {"sit", "lie_down", "fall", "trip", "spin", "jog", "kneel", "swoon", "facepalm", "peekaboo", "sob"})
        feelings = ["smug", "angry", "neutral", "wink", "smug", "smug", "smug", "eyeroll", "sad"] * 3
        got = C.gestures(feelings)
        self.assertTrue(all(g in C.FEELINGS[f] for g, f in zip(got, feelings)))
        self.assertFalse([1 for a, b in zip(got, got[1:]) if a == b])
        self.assertEqual(got, C.gestures(feelings))


if __name__ == "__main__":
    unittest.main()
