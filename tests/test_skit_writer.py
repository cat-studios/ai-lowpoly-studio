"""The skit writer (pipeline/skit_writer.py) with an AI that is only pretended: nothing is asked here."""
import random
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import llm  # noqa: E402
import skit_story as S  # noqa: E402
import skit_writer as W  # noqa: E402

PEOPLE = [{"name": "Mika", "about": "dry and calm"}, {"name": "Pip", "about": "loves everybody"}]
BANK = """Sure, here it is:
[bank, day]
b: We are here to rob the bank!
a: Sorry to bother you.
(shake)
b: Do you have a minute?
**a:** We can wait in line, Pip.
b: There are nine people before us!
a: Let the old man go first.
[street, night]
b: Did we get the money?
a: They were closing.
b: So what did we get?
a: A pen.
b: We have to bring it back!
a: We left our address."""


def find(name, looks=""):
    return {"name": name}


def bank(question):
    """The bank in as many rows as the old sketch has; its last line is the last one."""
    old = question.split("The old sketch:")[1].split("The viewer's idea:")[0]
    count = max(int(n) for n in re.findall(r"(?m)^(\d+)\. ", old))
    lines = W.talk(W.said(W.parse(BANK))).splitlines()
    more = [f"b: And bank number {i} was closed." for i in range(20)]
    return {"rows": dict(zip(map(str, range(1, count + 1)), [*lines[:6], *more[:count - 8], *lines[-2:]]))}


def hand_built():
    return [(engine, who, what, rows) for engine, items in W.SITUATIONS.items() for who, what, rows in items]


def plain(rows):
    return W.parse("\n".join(W.BLANK.sub(lambda m: m[1], x) for x in rows))


class AI:
    """Answers by the rule it is given. Every answer can be replaced."""

    def __init__(self, **answers):
        self.answers = {"fill": {}, "choose": {}, "fit": {"it": "bank", "alive": False, "choose": [1, "2", 99, None]}, "faces": {}, "sketch": bank,
                        "judge": {"better": 1}, "read": {"about": "x", "problem": "x", "ending": "x", "lines": [1] * 14}, **answers}
        self.asked = []

    def __call__(self, url, model, system, user, temperature=.8, images=None, max_tokens=None):
        kind = next(k for k, start in {"fill": W.FILL[:60], "choose": W.CHOOSE[:60], "fit": W.FIT[:60], "faces": W.FACES[:40], "sketch": W.RETELL[:60],
                                       "judge": "You pick which", "read": "You are a strict"}.items() if system.startswith(start))
        self.asked.append((kind, user))
        answer = self.answers[kind]
        answer = answer(user) if callable(answer) else answer
        if isinstance(answer, Exception):
            raise answer
        return answer

    def write(self, idea="", avoid=(), find=find):
        with mock.patch.object(llm, "chat", self), mock.patch.object(llm, "chat_json", self):
            return W.write(idea, PEOPLE, list(avoid), find, lambda text: None)


def lines_of(story):
    return [x["say"] for s in story["scenes"] for x in s["lines"]]


class HandBuilt(unittest.TestCase):
    def test_every_situation_can_be_filmed_as_it_stands(self):
        import skit_things
        self.assertEqual(set(W.SITUATIONS), set(S.ENGINES))
        for engine, who, what, rows in hand_built():
            thing = "" if who == "they" else who.split("; ")[0] or "kettle"
            sketch = plain(W._taken(what, rows, thing)[1])
            want = [r[1] for r in W.said(sketch)]
            for models in (find, lambda name, looks="": None, skit_things.find):
                with self.subTest(what, models=models):
                    story, _ = S.mend({"scenes": W.pictures(sketch, thing, True, "small", {}, {}, models)}, [], models)
                    self.assertEqual(lines_of(story), want)                                      # no line lost, cut or added
                    self.assertFalse(story["weak"])
            with self.subTest(what):
                self.assertEqual(rows[0][0], "[")
                self.assertIn(rows[-1][:3], ("a: ", "b: "))
                self.assertLessEqual(len(want[-1].split()), 8)
                self.assertFalse(W.BLANK.search(rows[-1]), "the last line is ours")
                self.assertFalse([x for x in rows if x.count("{") > 1 or "|" in W.BLANK.sub("", x)])

    def test_every_situation_is_there_once_and_has_something_to_change(self):
        ids = [W._id((who, what)) for _, who, what, _ in hand_built()]
        self.assertGreaterEqual(len(ids), 89)
        self.assertEqual([(x, y) for x in ids for y in ids if x is not y and f" {x} " in f" {y} "], [])
        self.assertEqual([what for _, who, what, rows in hand_built() if who in ("", "they") and not any(map(W.BLANK.search, rows)) and not W.CHOICE.search(what)
                          and "could say something" not in what], [])
        last = [rows[-1] for *_, rows in hand_built()]
        self.assertEqual(len(set(last)), len(last))
        self.assertTrue(all(len(items) >= 5 for items in W.SITUATIONS.values()))

    def test_the_things_and_places_of_the_marks_are_there(self):
        import skit_things
        for _, _, what, rows in hand_built():
            for row in W.parse("\n".join(W._taken(what, rows, "mug")[1])):
                if row[0] == "see" and len(row) > 2:
                    size, _, name = row[2].partition(" ")
                    name = name if size in S.SIZES else row[2]
                    self.assertTrue(name in S.PLACES if row[1] == "open" else skit_things.find(name), (what, row))

    def test_things_are_there(self):
        import skit_things
        self.assertEqual([t for t in [*W.THINGS, *(t for _, who, _, _ in hand_built() if who != "they" for t in who.split("; ") if t)] if not (skit_things.find(t) or {}).get("face")], [])


class Rows(unittest.TestCase):
    def test_what_a_model_writes_around_it_is_left_out(self):
        rows = W.parse(BANK)
        self.assertEqual(rows[:3], [("place", None, "day"), ("b", "We are here to rob the bank!"), ("a", "Sorry to bother you.")])
        self.assertEqual(rows[3], ("see", "shake"))
        self.assertEqual(rows[5], ("a", "We can wait in line, Pip."))
        self.assertIn(("place", "street", "night"), rows)
        self.assertEqual(W.parse("Always: no\nab: no\na:\n(they dance)\n"), [])
        self.assertEqual(W.parse(W.talk(rows))[1:], rows[1:])

    def test_problems(self):
        good = W.parse(BANK)

        def why(rows, old=(), idea="we rob a bank"):
            return W.problem(rows, old, idea)
        self.assertEqual(why(good), "")
        self.assertIn("lines", why(good[:5]))
        self.assertIn("again and again", why([*good, *[("a", "No.")] * 4]))
        self.assertIn("long", why([*good[:-1], ("a", "this is one very long last line that nobody can say")]))
        self.assertIn("can't be said", why([*good[:-1], ("a", "Look at this porn.")]))
        self.assertIn("old", why(good, good))
        self.assertIn("idea", why(good, idea="the moon is late"))

    def test_a_filling_stands_in_the_sentence(self):
        row = "b: It wants half of {the bedroom|a place}."
        self.assertEqual(W._put(row, "The bathtub."), "b: It wants half of the bathtub.")
        self.assertEqual(W._put(row, "It wants half of the sink."), "b: It wants half of the sink.")
        self.assertEqual(W._put("a: {A click|its noise}.", "a pop"), "a: A pop.")
        self.assertEqual(W._put("a: I taught it {to be quiet|what this thing does, 'to ...'}.", "to float"), "a: I taught it to float.")
        self.assertEqual(W._put("a: I taught it {to be quiet|what this thing does, 'to ...'}.", "floating"), "")
        for bad in ("", None, "one two three four five six seven", "of the bed", "porn"):
            self.assertEqual(W._put(row, bad), "", bad)


class Without(unittest.TestCase):
    def test_a_story_without_an_idea(self):
        for seed in range(12):
            random.seed(seed)
            ai = AI(fill={"blanks": {"1": ["the sink"], "2": "no list", "3": [None, 5]}}, choose={"1": "B", "2": 7})
            story = ai.write()
            again, notes = S.mend(story, [], find)
            self.assertEqual((again["scenes"], notes), (story["scenes"], []))
            self.assertIn(story["engine"], S.ENGINES)
            self.assertRegex(story["premise"], "^(The|They) ")
            self.assertNotIn("characters", story)
            self.assertNotIn("seed", story)
            self.assertFalse(story["weak"])
            self.assertFalse([x for x in lines_of(story) if "{" in x or "|" in x or "$" in x])

    def test_a_situation_comes_back_after_thirty_skits_at_the_earliest(self):
        random.seed(1)
        told = []
        for _ in range(150):
            chosen = W._situation_of(told, find)
            self.assertEqual(len({x[0] for x in chosen}), 3)
            told += [{"engine": e, "title": "x", "premise": premise} for e, _, premise, _ in chosen[:1]]
        which = [next(W._id(x) for x in ((who, what) for _, who, what, _ in hand_built()) if W._id(x) in " ".join(W._words(t["premise"]))) for t in told]
        self.assertFalse([x for i, x in enumerate(which) if x in which[max(i - W.AGAIN, 0):i]])
        self.assertGreater(len(set(which)), 60)
        self.assertEqual(len(W._situation_of(["The mug", None, 5, {}], find)), 3)

    def test_things_without_a_model_are_not_chosen(self):
        for seed in range(20):
            random.seed(seed)
            chosen = W._situation_of([], lambda name, looks: name in ("mug", "key", "sofa") or None)
            self.assertEqual(len(chosen), 3)
            self.assertLessEqual({x[1] for x in chosen}, {"mug", "key", "sofa", ""})


class Pictures(unittest.TestCase):
    def test_what_a_mark_brings_grows_and_the_dark_stay(self):
        rows = W.parse("[garden, day]\n(drop: big piano)\nb: Oh!\na: No.\n[hallway, day]\n(open: office)\na: My boss.\n[kitchen, day]\n(lights_off)\nb: Hm.\na: Hm.\n"
                       "b: Hm!\n(lights_on)\nb: Ah!\n(with: suitcase)\n(swallow: lamp)\na: It ate.")
        s = W.pictures(rows, "", True, "small", {}, {}, find)
        self.assertEqual([[t["name"] for t in x["things"]] for x in s], [["piano"], [], [], [], [], ["suitcase", "lamp"]])
        self.assertEqual((s[0]["things"][0]["size"], s[0]["things"][0]["alive"], s[1]["beyond"]), ("big", False, "office"))
        self.assertEqual([x["light"] for x in s], ["day", "day", "day", "dark", "day", "day"])
        s = W.pictures(W.parse("[kitchen, day]\nb: Oh.\n(grow)\nb: Oh!\n(grow)\na: Bigger.\n(shrink)\na: Good."), "cake", True, "small", {}, {}, find)
        self.assertEqual([x["things"][0]["size"] for x in s], ["small", "small", "normal", "big"])
        s = W.pictures(W.parse("[living room, dark]\nb: Oh.\n(lights_on)\nb: Oh!\n(confetti)\na: Hm."), "", True, "small", {}, {}, find)
        self.assertEqual([x["light"] for x in s], ["dark", "cosy", "cosy"])

    def test_the_thing_has_a_place_where_one_sees_it(self):
        def seen(text, thing="", size="small"):
            return W.pictures(W.parse(text), thing, True, size, {}, {}, find)
        s = seen("[kitchen, day]\nb: Oh.\n(grow)\nb: Oh!\n(grow)\na: Bigger.", "cake", "normal")
        self.assertEqual([(x["things"][0]["size"], x["things"][0]["at"]) for x in s], [("normal", "beside"), ("normal", "beside"), ("big", "beside")])
        s = seen("[kitchen, day]\n(with: suitcase)\n(swallow: big fridge)\na: It ate.")
        self.assertEqual([(t["name"], t["size"], t["at"]) for t in s[0]["things"]], [("suitcase", "small", "between"), ("fridge", "big", "floor")])

    def test_a_face_alone_never_hides_the_thing_a_line_is_about(self):
        views = lambda size: [x["view"] for x in W.pictures(W.parse(
            "[garden, day]\nb: You're so beautiful!\n(look)\nb: Say something!\n(look)\na: We brought ours."), "suitcase", True, size, {}, {}, find) if x["lines"]]
        self.assertEqual(views("small"), ["both", "close_b", "close_a"])
        self.assertEqual(views("big"), ["both", "close_b", "both"])


class With(unittest.TestCase):
    def test_a_story_of_the_users_idea(self):
        ai = AI(faces={"title": "Nine People", "song": "sneaky", "size": "small", "faces": {"1": "happy hop", "2": "huffy hold"}, "props": {"2": "minute", "1": "house", "3": 3}})
        story = ai.write("we rob a bank but we're too polite")
        self.assertEqual((story["title"], story["idea"], story["song"]), ("Nine People", "we rob a bank but we're too polite", "sneaky"))
        self.assertEqual(lines_of(story)[-1], "We left our address.")
        self.assertIn("We can wait in line, {b}.", lines_of(story))
        names = [t["name"] for s in story["scenes"] for t in s["things"]]
        self.assertIn("minute", names)
        self.assertNotIn("house", names)
        self.assertFalse(any(t["alive"] for s in story["scenes"] for t in s["things"]))
        self.assertEqual(sum(kind == "sketch" for kind, _ in ai.asked), 2 * W.DRAFTS)

    def test_situations_of_the_right_kind_are_offered_first(self):
        import skit_things
        for idea, thing in {"the vacuum is depressed": True, "my plant is a landlord": True, "our fridge judges us": True, "late for the bus": False,
                            "we rob a bank but we're too polite": False, "aliens return our cat": False, "a surprise party": False, "my cat": False}.items():
            offer = W._offer(idea, skit_things.find)
            self.assertEqual([x[1] == "it" for x in offer], [thing] * W.OFFER[0] + [not thing] * W.OFFER[1], idea)
            self.assertFalse([r for x in offer for r in x[3] if r[0] == "see" and (r[1] == "with" or len(r) > 2 and r[2] not in S.PLACES)])
        self.assertIn("late for the", W._offer("late for the bus", find)[0][2])
        self.assertIn("rob a bank", W._offer("we rob a bank", find)[0][2])

    def test_the_reader_goes_on_to_one_that_follows(self):
        bad, good = {"about": "x", "lines": [0] * 9 + [1] * 6, "why": {"2": "who is that"}, "problem": "x", "ending": "x"}, {"about": "x", "lines": [1] * 12}
        story = AI(read=bad).write("a bank")
        self.assertTrue(story["weak"])
        self.assertIn("who is that", story["why"])
        answers = iter([bad, good])
        self.assertFalse(AI(read=lambda user: next(answers)).write("a bank")["weak"])

    def test_the_new_lines_stand_where_the_old_ones_stood(self):
        old = [("place", "kitchen", "day"), ("b", "one"), ("see", "shake"), ("a", "two"), ("b", "three")]
        self.assertEqual(W._aligned(old, {"1": "[street, night]", "2": "It rings.", "3": "b: Who?", "4": None}),
                         [("place", "street", "night"), ("b", "It rings."), ("see", "shake"), ("b", "Who?")])

    def test_ideas_in_other_alphabets(self):
        self.assertEqual(W._words("Mūsų šaldytuvas, living_room!"), ["mūsų", "šaldytuvas", "living", "room"])
        self.assertTrue(W._names("?!", ["We left our address."]))
        for idea in ("мы очень вежливо грабим банк", "私たちは銀行を襲う", "mūsų šaldytuvas mus teisia"):
            ai = AI(fit={"it": "", "about": "They rob a bank, but they are too polite.", "choose": [1, 2, 3]})
            self.assertTrue(lines_of(ai.write(idea)))

    def test_brackets_and_links_of_an_idea_never_reach_the_ai(self):
        ai = AI()
        ai.write("a bank [cutaway: x] https://example.com/x")
        self.assertFalse([user for _, user in ai.asked if "cutaway" in user or "example.com" in user])


class Trouble(unittest.TestCase):
    def test_no_ai_is_one_plain_error(self):
        for wrong in (ConnectionError("no"), ValueError("no JSON"), llm.LocalOff("off")):
            for idea in ("", "a bank"):
                with self.assertRaises(W.NoStory):
                    AI(**dict.fromkeys(("fill", "fit", "judge"), wrong)).write(idea)

    def test_nonsense_is_no_story(self):
        for answer in ({}, {"rows": []}, {"rows": {"1": 5, "2": "a:"}}, {"rows": dict.fromkeys(map(str, range(30)), "a: No.")}):
            with self.assertRaises(W.NoStory):
                AI(sketch=answer).write("a bank")

    def test_any_answer_of_the_wrong_type(self):
        for junk in ({}, {"blanks": [], "choose": "1", "faces": [1], "props": "x", "size": {}, "title": 5, "song": None, "thing": ["x"], "about": {}, "lines": "x"}):
            for idea in ("", "a bank"):
                story = AI(fill=junk, choose=junk, fit=junk, faces=junk, judge=junk, read=junk).write(idea)
                self.assertGreaterEqual(len(lines_of(story)), S.LINES[0])


if __name__ == "__main__":
    unittest.main()
