"""The stories for one character (pipeline/skit_solo.py): every word fits into every line, and the AI only chooses. No AI is asked."""
import collections
import random
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import skit  # noqa: E402
import skit_solo as W  # noqa: E402
import skit_story as S  # noqa: E402

FIND = skit.finder()[0]


def anything(name, looks=""):
    return {"name": name, "looks": looks, "face": [0, 0, 0, 1]}


def chance(pattern, **given):
    """A thing for every blank, as `chosen` gives them: nothing large where it is held or stands on a desk."""
    out = dict(given)
    for blank, kind in pattern["blanks"].items():
        out.setdefault(blank, next(x for x in W.WORDS[kind] if x not in out.values() and not (blank in pattern["small"] and x in W.BIG)))
    return out


class Words(unittest.TestCase):
    def test_every_thing_has_a_model(self):
        for name in {x for table in W.WORDS.values() for x in table}:
            self.assertTrue(FIND(name, ""), name)

    def test_every_word_fits_into_every_line(self):
        for name, p in W.PATTERNS.items():
            for blank, kind in p["blanks"].items():
                for thing in [x for x in W.WORDS[kind] if not (blank in p["small"] and x in W.BIG)]:
                    things = chance(p, **{blank: thing})
                    with self.subTest(name, things=things):
                        story, notes = S.mend({"title": "x", "seed": 1, "scenes": W.scenes_of(p, things, "Ada")}, ["a"], anything)
                        self.assertEqual(([n for n in notes if "seen from" not in n], story["weak"]), ([], False))       # filmed as it is written
                        said = [W.put(s[-1], p, things) for s in p["scenes"] if s[-1]]
                        self.assertEqual([x["say"] for s in story["scenes"] for x in s["lines"]], said)

    def test_every_blank_is_used_and_known(self):
        for name, p in W.PATTERNS.items():
            used = {m[1] for m in W.GAP.finditer(" ".join([p["title"], *(t for s in p["scenes"] for t in s)]))}
            self.assertEqual(used, set(p["blanks"]), name)
            self.assertIn(p["state"], ("on", "off"))
            self.assertLessEqual(set(p["blanks"].values()), set(W.WORDS))

    def test_the_sign_has_the_name(self):
        p = W.PATTERNS["museum"]

        def signs(name):
            return [t["text"] for s in W.scenes_of(p, chance(p), name) for t in s["things"] if t["text"]]
        self.assertEqual([signs(n) for n in ("Ada", "Bartholomea the Third", "")], [["MUSEUM", "ADA"], ["MUSEUM", "ME"], ["MUSEUM", "ME"]])


class Write(unittest.TestCase):
    def only(self, *names):
        return mock.patch.dict(W.PATTERNS, {n: {**p, "state": "on" if n in names else "off"} for n, p in W.PATTERNS.items()})

    def write(self, idea="", avoid=(), answer=None):
        """answer(system, user) stands in for the AI."""
        self.asked = []

        def ask(_, system, user, *rest, **more):
            self.asked.append(user)
            return answer(system, user)
        with mock.patch.object(W, "_ask", ask):
            return W.write(idea, "Ada", list(avoid), anything, lambda *_: None)

    def test_without_an_idea_no_ai_is_asked_and_all_take_turns(self):
        told = []
        for _ in range(40):
            told.append(self.write(avoid=told))
            self.assertEqual(self.asked, [])
        self.assertEqual(set(collections.Counter(x["pattern"] for x in told).values()), {10})
        for i in range(12, 40):
            before = {t for x in told[i - 12:i] for t in x["things"].values()}
            self.assertFalse(before & set(told[i]["things"].values()), "the same thing again so soon")

    def test_the_ai_chooses_what_suits_the_idea(self):
        def answer(system, user):
            names = {name.split(":")[0]: int(n) for n, name in re.findall(r"^(\d+)\. (.+)$", user, re.M)}
            return {"best": names["The museum of tomorrow"]} if system == W.FITS else {"things": [names[x] for x in ("yoga mat", "dumbbell") if x in names]}
        with mock.patch.object(W, "OFFER", 99):
            story = self.write("going to the gym", answer=answer)
        self.assertEqual((story["pattern"], {"yoga mat", "dumbbell"} - set(story["things"].values())), ("museum", set()))
        self.assertEqual(len(set(story["things"].values())), 3)
        self.assertIn("It has won every time.", [x["say"] for s in story["scenes"] for x in s["lines"]])
        self.assertTrue(all(s["b"] is None for s in story["scenes"]))

    def test_odd_answers_or_none_still_make_a_story(self):
        def silent(*_):
            raise W.NoStory("no AI")
        for odd in ({}, {"best": None, "things": None}, {"best": "x", "things": ["a", -3, 999, 1.5, None, {}]}, {"best": [1], "things": "12"}, {"best": 99, "things": [1] * 50}):
            self.assertFalse(self.write("an idea", answer=lambda *_, odd=odd: odd)["weak"], odd)
        self.assertFalse(self.write("an idea", answer=silent)["weak"])

    def test_a_pattern_that_is_off_is_never_told(self):
        with self.only("sleep"):
            self.assertEqual({self.write()["pattern"] for _ in range(10)}, {"sleep"})
            self.assertEqual(self.write("an idea", answer=lambda *_: {"things": [1]})["pattern"], "sleep")
        with self.only(), self.assertRaises(W.NoStory):
            self.write()

    def test_nothing_large_on_a_desk_and_no_joke_twice(self):
        for _ in range(300):
            with self.only("museum", "job"):
                things = self.write()["things"]
            self.assertFalse(W.BIG & {v for k, v in things.items() if k in ("two", "three", "lazy") and not (k == "two" and "lazy" in things)}, things)
            self.assertFalse(any(a <= set(things.values()) for a in W.ALIKE), things)

    def test_what_has_no_model_is_never_told(self):
        known = {"toaster", "radio", "laptop"}
        with self.only("job"):
            story = W.write("", "Ada", [], lambda name, looks="": anything(name) if name in known | {"suitcase", "candle", "sign"} else None, lambda *_: None)
        self.assertEqual(set(story["things"].values()), known)

        with self.only("job"), self.assertRaises(W.NoStory):
            W.write("", "Ada", [], lambda name, looks="": anything(name) if name in ("toaster", "radio") else None, lambda *_: None)

    def test_big_things_stand(self):
        for name, p in W.PATTERNS.items():
            for blank, kind in p["blanks"].items():
                for thing in W.BIG & set(W.WORDS[kind]) if blank not in p["small"] else ():
                    spots = {(t["size"], t["at"]) for s in W.scenes_of(p, chance(p, **{blank: thing})) for t in s["things"] if t["name"] == thing}
                    self.assertTrue(spots and all(size == "big" and at not in ("table", "hands", "floor") for size, at in spots), (name, thing, spots))

    def test_old_skits_in_the_list(self):
        for old in ({"things": ["cup"]}, {"things": "cup"}, {"things": None}, {"things": {"one": ["x"]}}, {"pattern": 3}, "a title"):
            self.assertFalse(self.write(avoid=[old])["weak"], old)

    def test_when_everything_was_told_the_oldest_comes_back(self):
        random.seed(1)
        with self.only("last"):
            old = [{"pattern": "last", "things": {"food": x, "suspect": y}} for x, y in zip(W.WORDS["food"], W.WORDS["suspect"])]
            with mock.patch.object(W, "AGAIN", 99):
                old += [{"pattern": "last", "things": {"food": x, "suspect": y}} for x, y in zip(reversed(W.WORDS["food"]), reversed(W.WORDS["suspect"]))]
                for _ in range(20):
                    self.assertNotIn(self.write(avoid=old)["things"]["food"], [x["things"]["food"] for x in old[-3:]])


if __name__ == "__main__":
    unittest.main()
