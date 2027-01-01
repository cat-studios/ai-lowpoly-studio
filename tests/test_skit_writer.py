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
    return {"rows": dict(zip(map(str, range(1, count + 1)), ["[office, day]", *lines[:6], *more[:count - 9], *lines[-2:]]))}


def hand_built():
    return [(engine, who, what, rows) for engine, items in W.SITUATIONS.items() for who, what, rows in items]


def plain(rows):
    return W.parse("\n".join(W.BLANK.sub(lambda m: m[1], x) for x in rows))


class AI:
    """Answers by the rule it is given. Every answer can be replaced."""

    def __init__(self, **answers):
        self.answers = {"fill": {}, "choose": {}, "fit": {"it": "bank", "alive": False, "choose": [1, "2", 99, None]}, "faces": {}, "sketch": bank, "steps": {}, "plan": {}, "tell": {}, "spoken": {}, "last": {},
                        "judge": {"better": 1}, "read": {"about": "They rob a bank, but they are too polite.", "problem": "x", "ending": "x", "lines": [1] * 14}, **answers}
        self.asked = []

    def __call__(self, url, model, system, user, temperature=.8, images=None, max_tokens=None):
        kind = next(k for k, start in {"fill": W.FILL[:60], "choose": W.CHOOSE[:60], "fit": W.FIT[:60], "faces": W.FACES[:40], "sketch": W.RETELL[:55],
                                       "steps": W.STEPS[:40], "plan": W.PLAN[:30], "tell": W.TELL[:60], "spoken": W.SPOKEN[:60], "last": W.LAST[:60],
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
            touch = sketch.pop() if sketch[-1][0] == "touch" else None
            rows = rows[:-1] if touch else rows
            self.assertTrue(not touch or touch[1] in S.TOUCHES and touch[2] in ("a", "b"), touch)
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
        last = [W.said(plain(rows))[-1] for *_, rows in hand_built()]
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


class Touches(unittest.TestCase):
    def named(self, idea):
        import skit_things
        return W._touch(idea, PEOPLE, lambda name, looks="": None if name in ("mika", "pip") else skit_things.find(name))

    def test_a_touch_of_the_two_in_the_idea(self):
        a, b = (p["name"] for p in PEOPLE)
        for idea, touch in {"They hug at the end": ("hug", ""), f"{a} opens the door and hugs {b}": ("hug", "a"), f"{b} gives {a} a big hug": ("hug", "b"),
                            "at the end they kiss.": ("kiss", ""), f"{b} kisses {a} on the cheek": ("cheek_kiss", "b"), f"{a} pats {b} on the head": ("pat", "a"),
                            f"{a} gets a pat on the head from {b}": ("pat", "b"), f"{a} boops {b}'s nose": ("boop", "a"), "they walk home hand in hand": ("hold_hands", ""),
                            "they give each other a high five": ("high_five", ""), "the two of them cuddle on the couch": ("lean", "")}.items():
            self.assertEqual(self.named(idea), touch, idea)

    def test_a_thing_that_is_hugged_isnt_one_of_them(self):
        a, b = (p["name"] for p in PEOPLE)
        for idea in (f"{a} hugs a cactus", f"{a} hugs her cactus", "the cactus wants a hug", f"{a} gives the cactus a hug", f"{a} is hugged by the snowman", "a huge storm",
                     f"{a}'s cactus hugs {b}", f"{a} pats {b} on the back", "we rob a bank",
                     f"zombies kiss {b}", "strangers kiss them", f"{b} gives a chef's kiss"):
            self.assertEqual(self.named(idea), ("", ""), idea)

    def test_an_idea_that_says_no_to_it(self):
        for idea in ("they never kiss", "one of them hates hugs", "she doesn't want a hug", "the ghost refuses to hug them", "they stop hugging", "a day without a kiss", "she is scared of hugs", "they almost kiss",
                     "too shy to kiss", "she tries to kiss her but she ducks", "hugs are banned", "they dont kiss"):
            self.assertIsNone(self.named(idea), idea)

    def test_the_story_ends_with_it(self):
        def last(idea, couple=False, people=PEOPLE, **faces):
            ai = AI(faces=faces)
            with mock.patch.object(llm, "chat", ai), mock.patch.object(llm, "chat_json", ai):
                story = W.write(idea, people, [], find, lambda text: None, couple=couple)
            self.assertEqual(lines_of(story)[-1], "We left our address.")
            self.assertFalse([s for s in story["scenes"][:-1] if "touch" in s])
            return (story["scenes"][-1].get("touch") or {}).get("do"), story.get("couple", False)
        bank = "we rob a bank but we're too polite"
        sister = [PEOPLE[0], {**PEOPLE[1], "about": "her little sister"}]
        self.assertEqual(last(f"{bank}, they are little kids and they kiss", True)[0], "hug")
        self.assertEqual(last(f"{bank}, and they hug"), ("hug", False))
        self.assertEqual(last(f"{bank}, and they kiss"), ("kiss", True))              # as if the box was ticked
        self.assertEqual(last(f"{bank}, and they kiss", True, sister), ("hug", False))
        aunt = [{**PEOPLE[0], "about": "raised by her aunt", "related": False}, PEOPLE[1]]
        self.assertEqual(last(f"{bank}, and they kiss", True, aunt), ("kiss", True))   # not each other's
        self.assertEqual(last(f"{bank}, and they kiss", True, [{**aunt[0], "related": True}, PEOPLE[1]]), ("hug", False))
        self.assertEqual(last(f"{bank}, and they never hug", True, touch="hug"), (None, True))
        self.assertEqual(last(bank, touch="boop"), ("boop", False))                   # the AI's answer
        self.assertEqual(last(bank, touch="kiss"), ("hug", False))
        self.assertEqual(last(bank, True, touch="kiss"), ("kiss", True))
        for wrong in ("none", "tickle", None, 3, ["hug"] * 0):
            self.assertEqual(last(bank, touch=wrong)[0], None)
        self.assertEqual(last(bank, touch="hug", faces={str(n): "a huffy talk" for n in range(1, 19)})[0], None)

    def test_only_a_couple_is_offered_a_kiss_and_a_joke_without_an_idea_has_its_own(self):
        asked = []

        class Asks(AI):
            def __call__(self, url, model, system, user, *more, **kw):
                if system.startswith(W.FACES[:40]):
                    asked.append(system)
                return super().__call__(url, model, system, user, *more, **kw)
        for idea, couple in (("we rob a bank", False), ("we rob a bank", True), ("", True)):
            ai = Asks()
            with mock.patch.object(llm, "chat", ai), mock.patch.object(llm, "chat_json", ai):
                W.write(idea, PEOPLE, [], find, lambda text: None, couple=couple)
        self.assertEqual([("\"touch\"" in x, "cheek_kiss" in x) for x in asked], [(True, False), (True, True), (False, False)])

    def test_a_touch_that_is_asked_for(self):
        def last(end, joke="two dots", couple=False, idea="", **faces):
            ai = AI(faces=faces)
            with mock.patch.object(W, "SITUATIONS", {e: [x for x in items if (joke in x[1]) == bool(joke)] for e, items in W.SITUATIONS.items() if any(joke in x[1] for x in items)}), \
                    mock.patch.object(llm, "chat", ai), mock.patch.object(llm, "chat_json", ai):
                story = W.write(idea, PEOPLE, [], find, lambda text: None, couple=couple, end=end)
            return (story["scenes"][-1].get("touch") or {}).get("do")
        plain_one = next(x[1] for items in W.SITUATIONS.values() for x in items if plain(x[2])[-1][0] != "touch" and plain(x[2])[-1][0] in "ab")
        self.assertEqual([last(e, plain_one) for e in ("", "pat", "kiss")], [None, "pat", "hug"])
        self.assertEqual(last("kiss", plain_one, True), "kiss")
        self.assertEqual(last("pat", "can fly"), "hug")                                # the joke's own
        self.assertEqual(last("pat", plain_one, touch="boop"), "pat")                  # nobody else is asked
        self.assertEqual(last("pat", plain_one, faces={str(n): "a huffy talk" for n in range(1, 19)}), None)

    def test_marks_of_hand_built_jokes(self):
        rows = W.parse("a: Hello.\n(hug)\nb: Oh.\n(shake)\nb: You.\n(pat: b)")
        self.assertEqual(rows, [("a", "Hello."), ("b", "Oh."), ("see", "shake"), ("b", "You."), ("touch", "pat", "b")])
        self.assertEqual(W.parse(W.talk(rows)), rows)
        self.assertGreaterEqual(sum(plain(rows)[-1][0] == "touch" for *_, rows in hand_built()), 9)
        wish = next(x for x in W.SITUATIONS["possibility"] if "can fly" in x[1])
        with mock.patch.object(W, "SITUATIONS", {"possibility": [wish]}):
            story = AI().write()
        self.assertEqual(story["scenes"][-1]["touch"]["do"], "hug")
        self.assertFalse([r for x in W._offer("we fly", find) for r in x[3] if r[0] == "touch"])          # the user's idea gets its own


class Texting(unittest.TestCase):
    def test_every_joke_can_be_filmed_as_it_stands(self):
        import skit_things
        jokes = [x for items in W.TEXTS.values() for x in items]
        self.assertEqual(len(jokes), 8)
        self.assertGreaterEqual(len(W.TEXTS), W.ENGINES)
        ids = {W._id(x) for x in jokes}
        self.assertEqual(len(ids | {W._id((who, what)) for _, who, what, _ in hand_built()}), 8 + len(hand_built()))
        for who, what, rows in jokes:
            sketch = plain(W._taken(what, rows)[1])
            touch = sketch.pop() if sketch[-1][0] == "touch" else None
            with self.subTest(what):
                scenes = W.texted(sketch, "", True, "small", {}, {}, skit_things.find)
                if touch:
                    scenes.append({**S._after(scenes[-1]), "touch": dict(zip(("do", "by"), touch[1:]))})
                story, notes = S.mend({"texts": True, "scenes": scenes}, [], skit_things.find)
                self.assertEqual((len(story["scenes"]), notes, story["weak"]), (len(scenes), [], False))       # nothing added, nothing out
                self.assertEqual(lines_of(story), [r[1] for r in W.said(sketch)])
                self.assertEqual("touch" in story["scenes"][-1], bool(touch))
                chats = [g["scene"].get("chat") for g in S.shape_of(story)["gags"]]
                self.assertIn("dots", chats)
                self.assertTrue(S.texting(story["scenes"][0]) and all(story["scenes"][-1][p] for p in "ab"))
                self.assertEqual(story["scenes"][chats.index(None)]["view"], "both")                          # one sees at once that they are together
                self.assertEqual(sum(map(bool, map(W.BLANK.search, rows))) + bool(W.CHOICE.search(what)) > 0, True)
                self.assertFalse(W.BLANK.search([x for x in rows if x[0] != "("][-1]))

    def story(self, idea="", texts=False, avoid=(), ai=None):
        ai = ai or AI()
        with mock.patch.object(llm, "chat", ai), mock.patch.object(llm, "chat_json", ai):
            return W.write(idea, PEOPLE, list(avoid), find, lambda text: None, texts=texts)

    def test_only_with_the_box_or_an_idea_that_says_so(self):
        for seed in range(8):
            random.seed(seed)
            self.assertNotIn("texts", self.story())
            story = self.story(texts=True)
            self.assertTrue(story["texts"] and S.texting(story["scenes"][0]))
            self.assertIn(re.sub("^They ", "", story["premise"]).split(" over a ")[0].rstrip("."), " | ".join(what for items in W.TEXTS.values() for _, what, _ in items))
        self.assertEqual([bool(W.TEXTING.search(x)) for x in ("they text all night", "a wrong message", "they are texting in bed", "a textbook", "a message in a bottle", "we rob a bank",
                                                               "a chat with the neighbours", "a message on the fridge", "text on a sign", "no more texting")],
                         [True] * 3 + [False] * 7)

    def test_the_last_ones_dont_come_back_at_once(self):
        random.seed(2)
        told = []
        for _ in range(20):
            chosen = W._situation_of(told, find, True)
            self.assertFalse({x[2] for x in chosen[:1]} & {x["premise"] for x in told[-3:]})
            told.append({"texts": True, "engine": chosen[0][0], "premise": chosen[0][2]})

    def test_an_idea_is_told_in_messages(self):
        steps = {"scenes": [{"what": f"They text about the bank {i}.", "from": ("they", "each other", "")[i], "here": here, "place": place, "light": "night", "happens": "none"}
                            for i, (here, place) in enumerate((("Mika", "office"), ("Pip", "street"), ("both", "kitchen")))]}
        asked = []

        def tell(user):
            asked.append(user)
            return {"lines": {str(i): f"The bank has {word} doors." for i, word in enumerate("no one two three four five six seven eight nine ten".split(), 1)}}
        for idea, texts in (("they text each other about a bank", False), ("they rob each other and a bank", True)):
            story = self.story(idea, texts, ai=AI(steps=steps, tell=tell, read={"about": "bank", "problem": "x", "ending": "bank", "lines": [1] * 14}))
            self.assertEqual((story["engine"], story["texts"], len(lines_of(story))), ("own", True, 11))
            self.assertEqual([(s["place"], s["view"]) for s in story["scenes"][:2]], [("street", "one_b"), ("office", "one_a")])
            self.assertEqual((story["scenes"][-1]["place"], sum(map(S.texting, story["scenes"]))), ("kitchen", 9))
        self.assertIn("The lines 1 to 8 are text messages", asked[-1])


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


    def test_what_a_marked_blank_names_is_seen_in_that_picture(self):
        picnic = next((e, "", what, rows) for e, who, what, rows in hand_built() if what.startswith("have a picnic"))
        for filling, seen in (("blankets", "blankets"), ("hot dogs", None), ("weather", None)):
            ai = AI(fill={"blanks": {"1": [filling, filling]}}, choose=lambda question, f=filling: {"1": next(x[0] for x in question.splitlines() if x[1:2] == ")" and f in x)})
            models = lambda name, looks="": {"parts": []} if name in ("basket", "blankets", "dogs") else None
            with self.subTest(filling), mock.patch.object(W, "_situation_of", lambda *_: [picnic]):
                scenes = ai.write(find=models)["scenes"]
                line = next(s for s in scenes if any("Maybe it's" in x["say"] for x in s["lines"]))
                self.assertEqual([t["name"] for t in line["things"]], ["basket", *filter(None, [seen])])
                self.assertFalse(any(t["name"] in ("blankets", "dogs") for s in scenes if s is not line for t in s["things"]))
                self.assertNotIn("= +", next(user for kind, user in ai.asked if kind == "fill"))


    def test_where_a_named_thing_goes(self):
        """The user's skit: BLAHAJ is in the pudding, and the pudding stands on the counter, not on the floor."""
        def models(name, looks=""):
            return {"hold": name != "bike"} if name in ("pudding", "blahaj", "mug", "bike", "milk", "fridge", "cake", "box", "hole", "sock", "cookie", "cushion") else None

        def things(place, line, prop=""):
            rows = W.parse(f"[{place}, day]\nb: Hello!\na: {line}\nb: Well.")
            return [[(t["name"], t["at"]) for t in s["things"]] for s in W.pictures(rows, "", True, "small", {}, {"2": prop}, models) if any(x["say"] == line for x in s["lines"])][0]
        self.assertEqual(things("kitchen", "BLAHAJ is in the pudding!", "pudding"), [("pudding", "table"), ("blahaj", "in")])
        self.assertEqual(things("garden", "BLAHAJ is swimming in our pudding!"), [("pudding", "between"), ("blahaj", "in")])
        self.assertEqual(things("kitchen", "Who ate the pudding?", "pudding"), [("pudding", "table")])
        self.assertEqual(things("garden", "Who ate the pudding?", "pudding"), [("pudding", "floor")])
        self.assertEqual(things("hallway", "My bike!", "bike"), [("bike", "floor")])
        for line in ("The mug is in the kitchen.", "We live in a pudding.", "The mug is in the mug.", "Put it in the mug!", "The milk is in the fridge.", "There is no cake in the box.",
                     "The cake isn't in the box.", "There is a hole in my box."):
            self.assertNotIn("in", [at for _, at in things("kitchen", line)], line)
        for event in ("look", "vanish"):                     # the one the joke is about stays, and what happens happens to it
            rows = W.parse(f"[living room, day]\na: It's alive.\n({event})\nb: The cookie is in the box!\na: Well.")
            scene = next(s for s in W.pictures(rows, "cushion", True, "small", {}, {}, models) if s["things"] and (event == "look" or s["event"] == event))
            self.assertEqual(scene["things"][0]["name"], "cushion")
        rows = W.parse("[living room, day]\na: It's alive.\nb: The cookie is in the box!\na: Well.")
        scene = next(s for s in W.pictures(rows, "box", True, "normal", {}, {}, models) if len(s["things"]) == 2)
        self.assertEqual([(t["name"], t["size"], t["alive"]) for t in scene["things"]], [("box", "normal", True), ("cookie", "small", False)])        # it keeps its face and its size


class With(unittest.TestCase):
    def test_a_story_of_the_users_idea(self):
        ai = AI(faces={"title": "Nine People", "song": "sneaky", "size": "small", "faces": {"1": "happy hop", "2": "huffy hold"}, "props": {"3": "minute", "1": "house", "2": 3}})
        story = ai.write("we rob a bank but we're too polite")
        self.assertEqual((story["title"], story["idea"], story["song"]), ("Nine People", "we rob a bank but we're too polite", "sneaky"))
        self.assertEqual(lines_of(story)[-1], "We left our address.")
        self.assertIn("We can wait in line, {b}.", lines_of(story))
        names = [t["name"] for s in story["scenes"] for t in s["things"]]
        self.assertIn("minute", names)
        self.assertNotIn("house", names)
        self.assertFalse(any(t["alive"] for s in story["scenes"] for t in s["things"]))
        self.assertEqual(sum(kind == "sketch" for kind, _ in ai.asked), 2 * W.DRAFTS)

    def test_names_and_noises_in_a_joke_that_is_told_again(self):
        def rows(question):
            answer = bank(question)
            answer["rows"]["3"] = "a: Is there a bank in Poppy, orrk?"
            answer["rows"]["4"] = "b: Close the door."
            return answer
        props = {"1": "bank", "2": "Poppy", "3": "door"}
        ai = AI(sketch=rows, faces={"props": props}, fit={"it": "Poppy", "choose": [1]})
        with mock.patch.object(llm, "chat", ai), mock.patch.object(llm, "chat_json", ai):
            story = W.write("we rob a bank but we're too polite", PLANTS, [], find, lambda text: None)
        self.assertIn("Is there a bank in {a}?", lines_of(story))
        self.assertEqual({t["name"] for s in story["scenes"] for t in s["things"]}, {"bank"})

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
        bad, good = {"about": "a bank", "lines": [0] * 9 + [1] * 6, "why": {"2": "who is that"}, "problem": "x", "ending": "x"}, {"about": "a bank", "lines": [1] * 12}
        story = AI(read=bad).write("a bank")
        self.assertTrue(story["weak"])
        self.assertIn("who is that", story["why"])
        answers = iter([bad] * 5 + [good])                  # four for what they are about
        self.assertFalse(AI(read=lambda user: next(answers)).write("a bank")["weak"])

    def test_a_joke_that_a_cold_reader_takes_for_something_else_is_out(self):
        ai = AI(read={"about": "Two people hide a suitcase at the bank.", "problem": "x", "ending": "x", "lines": [1] * 14})
        with self.assertRaises(W.NoStory):                  # (and there are no scenes for a story of its own)
            ai.write("we rob a bank but we're too polite")
        self.assertIn("steps", [kind for kind, _ in ai.asked])
        self.assertTrue(W._names("we rob a bank", ["A bank robbery."]))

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


PLANTS = [{"name": "Poppy", "about": "Bored easily. Ends sentences with 'meep' when excited."}, {"name": "Basil Reed", "about": 'loud, makes a noise like "orrk" or "honk"'}]
ALONE = "Poppy is lonely and bored at home all day with nobody to talk to, then at bedtime Basil comes home and cheers her up"
SCENES = [{"what": "Poppy is bored and talks to the lamp.", "here": "Poppy", "place": "living_room", "light": "day"},
          {"what": "Poppy is still bored.", "here": "a", "place": "kitchen", "light": "evening", "happens": "lights_off"},
          {"what": "Poppy gets ready for bed.", "here": "a", "place": "bedroom", "light": "night"},
          {"what": "Basil comes home.", "here": "both", "place": "bedroom", "light": "night", "happens": "confetti"}]
COURSE = {"thing": "Poppy", "scenes": [{**s, "from": x} for s, x in zip(SCENES, ("lonely and bored at home all day", "nobody to talk to", "", "at bedtime Basil comes home"))]}
OWN = ["I'm bored. It's only nine.", "Lamp, tell me something.", "The lamp is lonely too, honk.", "Kettle, you talk now.", "Fork, sit up straight.", "It's dark. Who won?", "Good night, spoon.", "I'm home! Orrk!", "You're late. We had a meeting.", "Who is we?", "The lamp votes against you, orrk.", "I brought cake!"]


class Own(unittest.TestCase):
    """An idea with a course of its own, and two characters whose names are plants."""

    def ai(self, **more):
        return AI(**{"steps": COURSE, "tell": {"lines": dict(zip(map(str, range(1, 20)), OWN))}, "last": {"last": ["It is over.", "The fork wants to stay.", 5, None]}, "choose": {"1": "A"}, **more})

    def write(self, ai, idea=ALONE):
        with mock.patch.object(llm, "chat", ai), mock.patch.object(llm, "chat_json", ai):
            return W.write(idea, PLANTS, [], find, lambda text: None)

    def test_the_idea_is_told_in_its_own_order(self):
        ai = self.ai()
        story = self.write(ai)
        self.assertEqual(story["engine"], "own")
        self.assertNotIn("sketch", [kind for kind, _ in ai.asked])
        scenes = story["scenes"]
        first = next(i for i, s in enumerate(scenes) if s["b"])
        self.assertEqual(scenes[first]["b"]["act"], "walk_in")
        self.assertEqual((scenes[first]["view"], scenes[first]["lines"][0]), ("both", {"who": "b", "say": "I'm home! Orrk!"}))
        self.assertTrue(all(s["a"] and not s["b"] for s in scenes[:first]) and all(s["a"] and s["b"] for s in scenes[first:]))
        self.assertEqual({x["who"] for s in scenes[:first] for x in s["lines"]}, {"a"})
        self.assertEqual(list(dict.fromkeys(s["place"] for s in scenes)), ["living_room", "kitchen", "bedroom"])
        self.assertEqual([s["light"] for s in scenes if s["place"] == "bedroom"], ["night"] * sum(s["place"] == "bedroom" for s in scenes))
        self.assertGreaterEqual(len(scenes), S.SCENES[0])
        self.assertFalse(any(x == y == z for x, y, z in zip(*([s["view"] for s in scenes[i:]] for i in range(3)))))
        self.assertEqual(S.mend(story, [], find)[1], [])

    def test_names_are_no_things_and_sounds_stay_with_who_makes_them(self):
        story = self.write(self.ai(faces={"props": {"1": "Poppy", "9": "Basil", "2": "lamp"}}))
        self.assertLessEqual({t["name"] for s in story["scenes"] for t in s["things"]}, {"lamp"})
        lines = lines_of(story)
        self.assertIn("The lamp is lonely too.", lines)
        self.assertIn("I'm home! Orrk!", lines)
        self.assertEqual(W._middle("Poppy's", ALONE, {"poppy", "basil"}), "")
        self.assertEqual(W._middle("a poppy plant", ALONE, {"poppy"}), "")
        self.assertEqual(W._middle("Poppy's lamp", "the lamp of Poppy", {"poppy"}), "lamp")
        self.assertEqual(W._nameless("Poppy's diary and REED, poppyseed", {"poppy", "reed"}), "diary and , poppyseed")

    def test_lines_are_spoken_not_told(self):
        told = {str(i): x for i, x in enumerate(["Poppy is bored.", "Poppy looks at the lamp.", "I'm softly humming.", *OWN[3:]], 1)}
        with self.assertRaises(W.NoStory):
            self.write(self.ai(tell={"lines": told}))
        frame = [("place", "kitchen", "day"), ("a", ""), ("see", "none"), ("b", ""), ("see", "none"), ("a", "")]
        self.assertEqual(W._written(frame, {"1": 'a: "Hello, you", 2. "Who?"', "2": "(waves) Me.", "3": None}),
                         [("place", "kitchen", "day"), ("a", "Hello, you"), ("see", "none"), ("b", "Me.")])

    def test_sounds(self):
        self.assertEqual([W._sounds(p["about"]) for p in PLANTS], [{"meep"}, {"orrk", "honk"}])
        self.assertEqual(W._sounds("It's Poppy's wife, she isn't 'quiet at all'"), set())
        for say, want in {"I'm home, meep!": "I'm home!", "Meep, look. It rains, meep": "Look. It rains", "Meeep! No.": "No.", "It said, meep!": "It said, meep!", "I'm home, meep meep!": "I'm home!",
                          "Meep meep, hello.": "Hello.", "It rains meep.": "It rains meep.", "I heard a meep.": "I heard a meep.",
                          "A deep sleep.": "A deep sleep.", "Meep!": ""}.items():
            self.assertEqual(W._silent(say, {"meep"}), want)
        for sound, lines in {"mew": ["Give it to, me.", "Me!"], "hey": ["Who are, they?", "They!"], "hiss": ["Is it, his?", "His."], "moo": ["Look, moon!"], "growl": ["We, grow."], "quack": ["Come, quick!"], "psst": ["That is, past."], "inn": ["Come, in."]}.items():
            for say in lines:
                self.assertEqual(W._silent(say, {sound}), say)
        self.assertEqual(W._silent("Hello, orruk. Yes, ork!", {"orrk"}), "Hello. Yes!")
        self.assertEqual(W._sounds("Hates the word 'no', says 'yes', 'up' and 'please', and 'mip~', 'zup zup' and 'Blib!'"), {"mip", "zup", "blib"})
        self.assertEqual(W._in_character([("a", "Hi, moo."), ("b", "Hi, moo.")], ({"moo"}, {"moo"})), [("a", "Hi, moo."), ("b", "Hi, moo.")])

    def test_a_joke_with_only_a_name_and_noises_in_it_is_the_old_one(self):
        engine, who, what, rows = next(x for x in hand_built() if "special day" in x[2])
        old = plain(rows)
        new = [(r[0], f"{r[1][:-1]}, {'meep' if r[0] == 'a' else 'orrk'}{r[1][-1]}") if r[0] in "ab" else r for r in old]
        i = next(i for i, r in enumerate(new) if r[0] == "b")
        new[i] = ("b", "Can we use the Poppy today, orrk?")
        new[i + 4] = ("b", "Poppy is lonely at home all day, honk!")
        self.assertIn("old sketch", W.problem(new, old, ALONE, {"poppy", "basil", "reed"}, [W._sounds(p["about"]) for p in PLANTS]))
        self.assertEqual(W.problem(W.parse(BANK), old, "Poppy is at the bank all day", {"poppy"}), "")
        self.assertIn("about the idea", W.problem(W.parse(BANK), old, "Mika waits at home all day before the big wedding", {"mika"}))

    def test_half_of_the_lines_may_stay_and_no_more(self):
        old = [("b", x) for x in (
            "The spoon sleeps.", "The fork dances.", "The kettle sings.", "The carpet flies.", "The teapot cries.", "The candle laughs.")]
        new = [("a", f"{x} rob banks.") for x in ("Pirates", "Dentists", "Farmers", "Nurses", "Sailors", "Painters", "Bakers", "Clowns")]
        sounds = ({"meep"}, {"orrk"})
        # an old line with a name, a noise or an ordinary word more is an old line
        kept = [("a", "Now the spoon sleeps again."), ("b", "The fork dances meep."), ("a", "Poppy, the kettle sings."), ("b", "The carpet flies, orrk!"), ("a", "The teapot cries."), ("b", "The candle laughs.")]
        self.assertEqual(W.problem(new[:5] + kept[:5], old, "rob a bank", {"poppy"}, sounds), "")
        for i in range(6):
            self.assertIn("still the old sketch, 6", W.problem(new[:4] + kept[i:] + kept[:i], old, "rob a bank", {"poppy"}, sounds))
        self.assertIn("6 of", W.problem(new[:4] + kept, [*old[:2], ("b", "Poppy, the kettle sings."), *old[3:]], "rob a bank", {"poppy"}, sounds))

    def test_a_story_that_isnt_the_idea_is_weak(self):
        soup = {"about": "Two people cook soup.", "problem": "It burns.", "ending": "Dessert.", "lines": [1] * 14}
        story = self.write(self.ai(read=soup))
        self.assertTrue(story["weak"])
        self.assertIn("idea", story["why"])
        answers = iter([soup, {**soup, "about": "Somebody is bored until a friend comes."}])
        ai = self.ai(read=lambda user: next(answers))
        self.assertFalse(self.write(ai)["weak"])
        self.assertFalse([user for kind, user in ai.asked if kind == "read" and ALONE in user])        # nobody told the reader
        self.assertFalse(self.write(self.ai(read={"lines": [1] * 14}))["weak"])                       # it can't say
        one = {**COURSE, "scenes": [{**s, "from": "bank"} for s in SCENES]}
        with self.assertRaises(W.NoStory):                  # the word comes from the plan of the AI, not from the idea
            self.write(self.ai(steps=one, sketch={}, plan={"matter": "Poppy is bored"}), "we rob a bank")
        self.assertTrue(self.write(self.ai(steps=one, sketch={}, plan={"matter": "Poppy is bored"}, read={**soup, "about": "Somebody is bored."}), "Поппи грустит дома"))

    def test_an_idea_in_another_language_without_special_letters(self):
        about = {"about": "Somebody is bored.", "lines": [1] * 14}
        for idea in ("Poppy sitzt den ganzen Tag allein herum und abends kommt Basil nach Hause", "Poppy nuobodziauja visa diena o vakare grizta Basil"):
            story = self.write(self.ai(sketch={}, plan={"matter": "Poppy is lonely at home"}, read=about), idea)
            self.assertEqual((story["engine"], story["weak"]), ("own", False))
        self.assertTrue(W._english("our caf\u00e9 is closed", set(), []))
        self.assertFalse(W._english("Poppy sitzt allein", {"poppy"}, [("kitchen", "day", "a", "Poppy sits alone.", "none")]))

    def steps(self, heres, people=PLANTS, froms=("lonely", "bedtime", "home")):
        raw = {"scenes": [{"what": "Something.", "here": h, "from": f} for h, f in zip(heres, [*froms, *[""] * 9])]}
        names = {w for p in people for w in W._words(p["name"])}
        with mock.patch.object(llm, "chat_json", AI(steps=raw)):
            course, _, steps = W._steps(ALONE, people, names, lambda text: None)
        return course, [x[2] for x in steps]

    def test_who_is_there(self):
        for here, want in {"Poppy": "a", "Basil": "b", "Basil Reed": "b", "a": "a", "only b": "b", "a, b": "ab", "Poppy & Basil": "ab", "both": "ab", "Poppy, a bit tired": "a",
                           "Basil and a cake": "b", "Poppy without Basil": "a", "Poppy (Basil comes later)": "a", "": "ab", 5: "ab"}.items():
            self.assertEqual(self.steps([here, "Poppy", "both"])[1][0], want, here)
        self.assertEqual(self.steps([["Poppy"], ["Poppy", "Basil"], None])[1], ["a", "ab", "ab"])
        self.assertEqual(self.steps(["Poppy", "nobody", "both", "neither"])[1], ["a", "a", "ab", "ab"])
        reeds = [{"name": "Poppy Reed"}, {"name": "Basil Reed"}]
        self.assertEqual(self.steps(["Poppy Reed", "Basil Reed", "both"], reeds)[1], ["a", "b", "ab"])
        for people in ([{"name": ""}, {"name": ""}], [{"name": "Poppy"}, {"name": "Poppy"}], [{"name": "Poppy"}, {"name": "Poppy Reed"}]):
            self.assertEqual(self.steps(["the first one", "the other one", "both"], people)[1], ["a", "b", "ab"])

    def test_who_stays_alone_has_a_story_alone(self):
        self.assertEqual(self.steps(["Basil"] * 3, froms=("lonely",)), (True, ["b"] * 3))
        self.assertEqual(self.steps(["both"] * 3, froms=("lonely",))[0], False)
        self.assertEqual(self.steps(["Poppy", "both", "both"], froms=("lonely",)), (False, ["ab"] * 3))         # the model made up that somebody comes
        story = self.write(self.ai(steps={"scenes": [{**s, "here": "Poppy"} for s in SCENES]}, read={"about": "She is lonely.", "lines": [1] * 12}), "Poppy is lonely at home")
        self.assertEqual((story["engine"], [s["b"] for s in story["scenes"]]), ("own", [None] * len(story["scenes"])))

    def test_an_idea_that_names_only_one_is_still_for_both(self):
        people, scenes = [{"name": "Poppy"}, {"name": "Basil"}], {"scenes": [{**s, "here": "Basil"} for s in SCENES]}
        for there, ideas in {"ab": ("Basil picks a scary movie and hides under the blanket", "Basil missed the bus", "Nobody believes that Basil saw the moon", "Basil is not alone with the ghost"),
                             "b": ("Basil is alone and picks a scary movie", "Basil bakes a cake while Poppy sleeps", "Basil waits for Poppy to come home", "Basil has the house to herself",
                                   "Basil ist allein zu Hause und spricht mit der Lampe", "Basil viena namuose žiūri filmą",
                                   "Basil viena grizta is darbo ir kalbasi su lempa", "Nobody is home and Basil dances")}.items():
            for idea in ideas:
                with mock.patch.object(W.llm, "chat_json", lambda *a, **k: scenes):
                    steps = W._steps(idea, people, {"poppy", "basil"}, lambda text: None)[2]
                self.assertEqual({x[2] for x in steps}, {there}, idea)
        reeds = [{"name": "Poppy Reed"}, {"name": "Basil Reed"}]
        with mock.patch.object(W.llm, "chat_json", lambda *a, **k: scenes):
            self.assertEqual({x[2] for x in W._steps("Basil Reed picks the movie", reeds, {"poppy", "basil", "reed"}, lambda text: None)[2]}, {"ab"})

    def test_who_is_on_the_couch_sits(self):
        scenes = {"scenes": [{**s, "here": "both", "place": "living_room", "light": x} for s, x in zip(SCENES, ("cosy", "dark", "night"))]}
        for idea, lights in (("Movie night on the couch", ["evening", "evening", "night"]), ("Movie night", ["cosy", "dark", "night"])):
            with mock.patch.object(W.llm, "chat_json", lambda *a, **k: scenes):
                self.assertEqual([x[1] for x in W._steps(idea, PLANTS, {"poppy", "basil"}, lambda text: None)[2]], lights)

    def test_no_pile_of_blankets_in_an_own_story(self):
        for it, place, under, there in (("blanket", "", "", False), ("blankets", "", "", False), ("blanket", "street", "", True), ("blanket", "street", " and hides under it", False),
                                        ("lamp", "", "", True)):
            told = [x.replace("The lamp", f"The {it}").replace("Lamp,", f"{it.title()},") for x in OWN]
            scenes = [{**s, "place": place or s["place"]} for s in COURSE["scenes"]]
            ai = self.ai(steps={"thing": it, "scenes": scenes}, tell={"lines": dict(zip(map(str, range(1, 20)), told))}, faces={"props": {"2": it}})
            story = self.write(ai, ALONE + f" with the {it}{under}")
            self.assertEqual(story["engine"], "own")
            self.assertEqual(any(x["name"] == it for s in story["scenes"] for x in s["things"]), there, it)

    def test_what_somebody_does_is_said_or_left_out(self):
        own, place = {"a": "Poppy", "b": "Basil"}, ("place", "kitchen", "day")
        rows = [place, ("b", "The landlord wants rent!"), ("a", "Basil propped the letter with a pillow."), ("b", "Poppy, look at this!"), ("a", "Poppy hugged Basil tightly."),
                (*place, "a"), ("a", "Basil ate my soup."), ("a", "Poppy sings loudly.")]
        ai = AI(spoken={"lines": {"2": "Is that my pillow?", "4": "Basil takes a bow.", "6": "Too many words for one single line in such a little sketch."}})
        with mock.patch.object(llm, "chat_json", ai):
            got = W._spoken(rows, own, lambda text: None)
        self.assertEqual(W.said(got), [("b", "The landlord wants rent!"), ("a", "Is that my pillow?"), ("b", "Poppy, look at this!"), ("a", "Basil ate my soup.")])
        self.assertIn("Not spoken: 2, 4, 6", ai.asked[0][1])
        with mock.patch.object(llm, "chat_json", AI()) as quiet:                # nothing to ask when everybody talks
            self.assertEqual(W._spoken(got, own, lambda text: None), got)
        self.assertEqual(quiet.asked, [])

    def test_a_sound_is_heard_twice_at_most(self):
        sounds = {"meep"}, {"zup"}
        rows = [("a", "Hello, meep."), ("b", "We're doomed, zup!"), ("a", "Sell something, meep."), ("see", "hearts"), ("a", "Meep!"), ("a", "Meep is a good word."), ("a", "Very official, meep!")]
        got = W._rare(rows, sounds)
        self.assertEqual(got, [("a", "Hello."), ("b", "We're doomed, zup!"), ("a", "Sell something, meep."), ("see", "hearts"), ("a", "Meep!"), ("a", "Meep is a good word."),
                               ("a", "Very official, meep!")])

    def test_what_people_say_is_no_telling(self):
        for x in ("I'm the king.", "I am nothing.", "I'm bringing cake!", "I'm going home.", "I'm a king.", "I like singing.", "I said, nothing.", "I'm still coming.",
                  "She wants the rent!", "It looked better yesterday.", "They never answer.", "He has a key.", "It shakes!", "They look at me!"):
            self.assertFalse(W._tells(x, "Poppy"), x)
        for x in ("I'm softly humming.", "I am brushing my teeth.", "Poppy looks at the lamp.", "Poppy is bored.", "Poppy hugged the lamp tightly.", "Poppy took it.",
                  "She hides her eyes with a pillow!", "She dramatically covers her face!"):
            self.assertTrue(W._tells(x, "Poppy"), x)
        for x, name in (("Will you talk?", "Will"), ("Will this work?", "Will"), ("The lamp will not answer.", "Will"), ("May I come in?", "May"), ("Hope so.", "Hope")):
            self.assertFalse(W._tells(x, name), x)
        self.assertTrue(W._tells("Basil Reed comes home.", "Basil Reed"))

    def test_the_last_line_brings_something_back(self):
        rows = W._written([(k, "") for k in "aaaaaabababa"], {str(i): x for i, x in enumerate(OWN, 1)})

        def end(**more):
            ai = self.ai(**more)
            with mock.patch.object(llm, "chat_json", ai):
                return W._landed(("own", "", ALONE, rows), [{"meep"}, {"orrk"}], lambda text: None)[3][-1][1], [k for k, _ in ai.asked]
        self.assertEqual(end()[0], "The fork wants to stay.")
        for bad in ("It is over.", "Good night, SPOON!", "Look at this lamp porn.", "The fork wants to stay with us for the whole long winter", ""):
            self.assertEqual(end(last={"last": [bad]})[0], OWN[-1], bad)
        best, asked = end(last={"last": ["The fork, orrk.", "The spoon won.", "The lamp won."]}, choose={"1": "Z"})
        self.assertIn(best, ("The fork, orrk.", "The fork.", "The spoon won.", "The lamp won."))
        self.assertEqual(asked, ["last", "choose"])
        self.assertEqual(lines_of(self.write(self.ai()))[-1], "The fork wants to stay.")

    def test_nothing_of_the_story_is_in_the_new_log(self):
        logs = []
        ai = self.ai(plan={"matter": "Poppy is bored", "first": "She asks the lamp."})
        with mock.patch.object(llm, "chat", ai), mock.patch.object(llm, "chat_json", ai):
            W.write(ALONE, PLANTS, [], find, logs.append)
        self.assertFalse([x for x in logs if x.startswith("  [skit]") and any(w in x.lower() for w in ("poppy", "lamp", "fork", "lonely", "bored"))])

    def test_when_no_joke_fits_the_idea_is_told_as_it_is(self):
        one = {**COURSE, "scenes": [{**s, "from": ALONE} for s in SCENES]}
        ai = self.ai(steps=one, sketch={"rows": {}})
        self.assertEqual(self.write(ai)["engine"], "own")
        self.assertIn("sketch", [kind for kind, _ in ai.asked])
        for bad in ({}, {"scenes": "x"}, {**COURSE, "scenes": [None, 5, {"what": ["x"]}, {}]}):
            with self.assertRaises(W.NoStory):
                self.write(self.ai(steps=bad, sketch={}))
        with self.assertRaises(W.NoStory):
            self.write(self.ai(tell={"lines": ["a: No."] * 20}))

    def test_every_frame_can_be_filmed(self):
        import itertools
        for n in (3, 4, 5):
            for who in itertools.product(("a", "b", "ab"), repeat=n):
                steps = [(p, "night", here, "x", e) for p, here, e in zip(("bedroom", "garden", "kitchen", "living_room", "hallway"), who, ("none", "rain", "lights_off", "hearts", "none"))]
                rows, jobs = W._frame(steps, dict.fromkeys(("first", "further", "end"), "x"), "x")
                said = W.said(rows)
                self.assertEqual(len(said), len(jobs))
                self.assertTrue(S.LINES[0] <= len(said) <= S.LINES[1], who)
                rows = W._written(rows, {str(i): f"Line number {i} is said." for i in range(1, 20)})
                story, _ = S.mend({"scenes": W.pictures(rows, "", True, "small", {}, {}, find)}, [], find)
                self.assertEqual(lines_of(story), [r[1] for r in W.said(rows)], who)
                for s in story["scenes"]:
                    self.assertTrue(all(s[p] for p in S.seen(s)))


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
