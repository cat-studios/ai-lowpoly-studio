"""Skits: a story of known words, always filmable (pipeline/skit_story.py). The two stories in tests/data/skits were written by hand."""
import copy
import json
import random
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
import skit_beats as B  # noqa: E402
import skit_air as A  # noqa: E402
import skit_story as S  # noqa: E402

HAND = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted((ROOT / "tests" / "data" / "skits").glob("*.json"))}
EXAMPLES = json.loads((ROOT / "assets" / "examples" / "skits.json").read_text(encoding="utf-8"))["stories"]
STORIES = [*HAND.values(), *(x["story"] for x in EXAMPLES)]


def anything(name, looks):
    return {"name": name}


def nothing(name, looks):
    return None


def mended(story, find=anything):
    return S.mend(story, [], find)[0]


def hole(**scene):
    """The story of the hole; its third scene (both, two lines) with these changes."""
    story = copy.deepcopy(HAND["the_hole"])
    story["scenes"][2].update(scene)
    return story


def shots_of(story):
    return S._shots(story["scenes"])


def texts(story):
    return [line["say"] for s in story["scenes"] for line in s["lines"]]


# ---- what an AI may send
SAID = ["Hello there.", "Look! (laughs) A 🐌 snail!", "[waves] Hi {b}!", "{{a}} and {c}", "see https://example.com/x now", "", "   ", "...", "🎉🎉",
        "one two three four five six seven eight nine ten eleven", "Yes. " * 12, "a: b: Really?", "It's " + "extraordinarily " * 7, "Heil Hitler!",
        "nude photos", "((a) b", "*sighs* No — never…", "\u0000\ufeff\ud800", "Ką tu darai?", "x" * 300, None, 7, True, ["no"], {"say": "x"}]
JUNK = [None, "", 0, -3, 2.5, True, "banana", [], {}, [1], {"a": 1}, float("nan")]


def broken(rnd):
    """A story in which anything may be wrong."""
    def one(*good):
        return rnd.choice(good) if rnd.random() < .85 else rnd.choice(JUNK)

    def person():
        return rnd.choice([None, {"pose": one(*S.POSES), "mood": one(*S.MOODS), "act": one(*S.ACTS)}])

    def thing():
        return {"name": one("ball", "The Snail", "hat", "ghost", "[x] cup", "1488"), "looks": one("red", "blue", ""), "size": one(*S.SIZES),
                "alive": one(True, False, "true"), "at": one(*S.SPOTS), "text": one("", "HI", "HAPPY BIRTHDAY", "ABCDEFGHIJKLMN")}

    def scene():
        s = {"place": one(*S.PLACES), "light": one(*S.LIGHTS), "view": one(*S.VIEWS), "a": one(person()), "b": one(person()),
             "things": one([thing() for _ in range(rnd.randrange(4))]), "event": one(*S.EVENTS), "beyond": one(*S.PLACES),
             "lines": one([one({"who": one("a", "b", "A"), "say": rnd.choice(SAID[:14] + SAID)}) for _ in range(rnd.randrange(5))])}
        for key in rnd.sample(sorted(s), rnd.choice([0, 0, 0, 2])):
            del s[key]
        if rnd.random() < .15:
            s["touch"] = one({"do": one(*S.TOUCHES), "by": one("a", "b")})
            s["lines"] = [] if rnd.random() < .7 else s.get("lines")
        return s
    if rnd.random() < .3:               # all scenes alike: the same view, the same talk
        s = scene()
        return {"scenes": [copy.deepcopy(s) for _ in range(rnd.randrange(18))]}
    return {"title": one("A title", "Heil Hitler"), "idea": one("an idea"), "song": one(*S.SONGS), "seed": one(5), "cover": one(1, 4, 99),
            "scenes": one([one(scene()) for _ in range(rnd.randrange(20))]), "why": one("x"), "weak": one(True, False), "extra": 1, "couple": one(True, False)}


def find_most(name, looks):
    return None if name == "ghost" else {"face": None} if name == "hat" else {}


class Promises(unittest.TestCase):
    def filmable(self, story):
        """What holds for every story, also for one with the user's own words."""
        scenes = story["scenes"]
        self.assertEqual(set(story) - {"typed", "couple", "texts"}, {"title", "idea", "song", "seed", "characters", "cover", "scenes", "weak", "why"})
        self.assertTrue(S.SCENES[0] <= len(scenes) <= S.SCENES[1])
        self.assertTrue(1 <= story["cover"] <= len(scenes))
        self.assertTrue(story["title"])
        self.assertLessEqual(len({s["place"] for s in scenes}), S.MANY_PLACES)
        if not story.get("texts"):
            self.assertGreaterEqual(sum(s["event"] != "none" or "touch" in s for s in scenes), 1 if any("touch" in s for s in scenes) else 2)
            self.assertNotIn("text", [s[p]["act"] for s in scenes for p in "ab" if s[p]])
        alone = [bool(s["a"]) != bool(s["b"]) for s in scenes] if story.get("texts") else []
        self.assertEqual(alone, sorted(alone, reverse=True))            # once they are together they stay it
        for s in scenes[:sum(alone)]:
            who = "a" if s["a"] else "b"
            self.assertEqual((s["view"], s[who]["act"], "touch" in s), (f"one_{who}", "text", False))
        touched = [s for s in scenes if "touch" in s]
        self.assertLessEqual(len(touched), 1)
        for s in touched:
            self.assertEqual((s["view"], s["lines"], s["things"], s["a"]["act"], s["b"]["act"]), ("both", [], [], "talk", "talk"))
            self.assertIn(s["touch"]["do"], set(S.TOUCHES) - (set() if story.get("couple") else S.KISSES))
            self.assertIn(s["touch"]["by"], ("a", "b"))
            self.assertEqual(s["event"], "hearts" if s["touch"]["do"] in S.WARM else "none")
            self.assertNotIn("asleep", (s["a"]["mood"], s["b"]["mood"]))
            self.assertEqual({s["a"]["pose"], s["b"]["pose"]} - {"stand"}, {"sit"} & {s["a"]["pose"]} if s["touch"]["do"] == "lean" else set())
        alive, looks = set(), {}
        for s in scenes:
            self.assertEqual(set(s) - {"touch"}, {"place", "light", "view", "a", "b", "things", "event", "beyond", "lines"})
            place, there = S.PLACES[s["place"]], [p for p in "ab" if s[p]]
            self.assertIn(s["light"], S.LIGHTS)
            self.assertIn(s["event"], S.EVENTS)
            if s["view"] == "thing":
                self.assertTrue(s["things"])
                self.assertEqual(there, [])
            else:
                self.assertTrue(S.seen(s))
                self.assertLessEqual({x["who"] for x in s["lines"]}, set(S.seen(s)))
                if s["view"] == "both":
                    self.assertEqual(there, ["a", "b"])
            for p in there:
                self.assertIn(s[p]["pose"], place["poses"])
                self.assertIn(s[p]["act"], S.CAN[s[p]["pose"]]["acts"])
                self.assertIn(s["view"], S.CAN[s[p]["pose"]]["views"])
                self.assertIn(s[p]["mood"], S.MOODS)
            for p in S.seen(s):
                self.assertFalse(s["view"].startswith("close") and s[p]["act"] in S.WIDE_ACTS)
            holds = [p for p in there if s[p]["act"] == "hold"]
            self.assertLessEqual(len(holds), 1)
            self.assertEqual([t["at"] == "hands" for t in s["things"]], [bool(holds) and i == 0 for i in range(len(s["things"]))])
            self.assertLessEqual(len(s["things"]), 2)
            self.assertEqual(len({t["at"] for t in s["things"]}), len(s["things"]))
            for t in s["things"]:
                self.assertTrue(t["name"] and len(t["text"]) <= S.TEXT)
                self.assertNotEqual(t["name"], "ghost")
                if t["at"] == "hands":
                    self.assertIn(t["size"], ("hand", "small"))
                if t["at"] in ("table", "window"):
                    self.assertTrue(place["inside"])
                if t["alive"]:
                    alive.add(t["name"])
                self.assertEqual(t["alive"], t["name"] in alive)
                self.assertEqual(t["looks"], looks.setdefault(t["name"], t["looks"]))
            if s["event"] in S.THING_EVENTS | S.DOOR_EVENTS:
                self.assertFalse(s["view"].startswith("close"))
            if s["event"] in S.THING_EVENTS:
                self.assertGreaterEqual(len(s["things"]), 2 if s["event"] == "swallow" else 1)
            if s["event"] in S.WEATHER:
                self.assertIn(s["place"], ("street", "garden"))
            self.assertEqual(s["beyond"] is not None, s["event"] in S.DOOR_EVENTS)
            if s["beyond"]:
                self.assertEqual(s["place"], "hallway")
            for line in s["lines"]:
                left = line["say"].replace("{a}", "").replace("{b}", "")
                self.assertTrue(any(c.isalnum() for c in line["say"]))
                self.assertIsNone(re.search(r"[\[\](){}<>*🐌🎉]|https?:|hitler|nude", left, re.I), line)

    def counted(self, story):
        """What only holds when nobody has typed into it."""
        scenes = story["scenes"]
        views = [s["view"] for s in scenes]
        free = [i if "touch" in s or S.texting(s) else v for i, (s, v) in enumerate(zip(scenes, views))]
        self.assertFalse([v for v in zip(free, free[1:], free[2:]) if len(set(v)) == 1])
        said = texts(story)
        self.assertTrue(S.LINES[0] <= len(said) <= S.LINES[1], len(said))
        self.assertTrue(all(len(x.split()) <= S.WORDS for x in said))
        self.assertGreaterEqual(sum(not s["lines"] for s in scenes), 2)
        shape = S.shape_of(story)
        length = sum(x["dur"] for x in B.clock(shape, {k: S.guess_seconds(x["say"]) for k, x in shape["lines"].items()}))
        self.assertTrue(S.SECONDS[0] <= length <= S.SECONDS[1], length)

    def test_any_broken_story_becomes_filmable(self):
        rnd = random.Random(7)
        for n in range(400):
            raw = broken(rnd)
            with self.subTest(n):
                kept = repr(raw)
                story, notes = S.mend(raw, ["x", "y"], find_most)
                self.assertEqual(repr(raw), kept)                       # pure
                self.filmable(story)
                self.counted(story)
                self.assertEqual(S.mend(story, ["x", "y"], find_most), (story, []))
                json.dumps(story)

    def test_a_broken_story_with_typed_words_too(self):
        rnd = random.Random(8)
        for n in range(200):
            with self.subTest(n):
                raw = {**broken(rnd), "typed": True}
                story, _ = S.mend(raw, [], find_most)
                self.filmable(story)
                self.assertFalse(set(texts(story)) & {x for xs in S.FILLERS.values() for x in xs} - set(SAID[:1]) - {"Really?"})
                self.assertEqual(S.mend(story, [], find_most), (story, []))

    def test_any_broken_story_in_which_they_text(self):
        rnd = random.Random(9)
        for n in range(300):
            with self.subTest(n):
                raw = {**broken(rnd), "texts": True, "typed": n % 3 == 0}
                story, _ = S.mend(raw, [], find_most)
                self.filmable(story)
                if n % 3:
                    self.counted(story)
                self.assertEqual(S.mend(story, [], find_most), (story, []))

    def test_no_story_at_all(self):
        for raw in (None, [], "x", 3, {}, {"scenes": None}, {"scenes": [None] * 30}):
            story = mended(raw, nothing)
            self.filmable(story)
            self.counted(story)
            self.assertTrue(story["weak"] and story["why"])


class Examples(unittest.TestCase):
    def test_hand_written_stories_stay_as_they_are(self):
        self.assertEqual((len(HAND), len(EXAMPLES)), (2, 8))
        for story in STORIES:
            with self.subTest(story["title"]):
                self.assertEqual(S.mend(story, [], anything), (story, []))

    def test_every_engine_has_an_example_and_the_same_jobs(self):
        self.assertEqual({x["engine"] for x in EXAMPLES}, set(S.ENGINES))
        self.assertTrue(all(x["premise"] for x in EXAMPLES))
        for engine in S.ENGINES.values():
            self.assertEqual(list(engine["jobs"]), ["setup", "step_1", "step_2", "step_3", "turn", "flip"])

    def test_a_thing_nobody_knows_is_left_out_and_noted(self):
        story, notes = S.mend(HAND["the_hole"], [], lambda name, looks: None if name == "hole" else {})
        self.assertNotIn("hole", [t["name"] for s in story["scenes"] for t in s["things"]])
        self.assertIn("there is no 'hole' to show", notes)
        self.assertEqual(texts(story), texts(HAND["the_hole"]))


class Touching(unittest.TestCase):
    """A touch is a scene of its own: two who touch after the last line."""

    def told(self, do="hug", by="b", couple=True, **scene):
        story = copy.deepcopy(HAND["the_hole"])
        last = {**copy.deepcopy(story["scenes"][-1]), "lines": [], "things": [], "event": "none", "touch": {"do": do, "by": by}, **scene}
        for p in "ab":
            last[p] = last[p] or {"pose": "stand", "mood": "soft", "act": "talk"}
        return {**story, "couple": couple, "scenes": [*story["scenes"], last]}

    def test_every_touch_is_the_last_scene_and_changes_nothing_else(self):
        for do in S.TOUCHES:
            with self.subTest(do):
                story, notes = S.mend(self.told(do), [], anything)
                self.assertEqual(story["scenes"][-1]["touch"], {"do": do, "by": "b"})
                self.assertEqual((texts(story), notes), (texts(HAND["the_hole"]), []))
                self.assertEqual(S.mend(story, [], anything), (story, []))
                self.assertTrue(S.TOUCHES[do].format(by="One", other="Two"))

    def test_better_none_than_a_wrong_one(self):
        self.assertEqual([mended(self.told(do, couple=False))["scenes"][-1]["touch"]["do"] for do in ("kiss", "cheek_kiss", "lean")], ["hug", "hug", "lean"])
        self.assertNotIn("couple", mended(self.told(couple=False)))
        asleep = {"pose": "stand", "mood": "asleep", "act": "talk"}
        for wrong in (self.told(a=asleep), self.told("tickle"), self.told(lines=[{"who": "a", "say": "Wait for me."}])):
            story = mended(wrong)
            self.assertFalse([s for s in story["scenes"] if "touch" in s])
        self.assertIn("Wait for me.", texts(story))                      # the touch goes, not the line
        twice = self.told()
        twice["scenes"].insert(4, copy.deepcopy(twice["scenes"][-1]))
        self.assertEqual(["touch" in s for s in mended(twice)["scenes"]].count(True), 1)

    def test_only_two_who_sit_lean_on_each_other_there(self):
        sit = {"pose": "sit", "mood": "soft", "act": "talk"}
        for do, pose in (("lean", "sit"), ("hug", "stand")):
            last = mended(self.told(do, place="living_room", a=sit, b=sit))["scenes"][-1]
            self.assertEqual((last["a"]["pose"], last["b"]["pose"]), (pose, pose))

    def test_a_story_too_long_or_too_short_keeps_it(self):
        long, short = self.told(), self.told()
        long["scenes"][3:3] = copy.deepcopy(long["scenes"][1:7])
        del short["scenes"][3:-1]
        for story in (long, short):
            *_, joke, touch = mended(story)["scenes"]
            self.assertEqual(touch.get("touch"), {"do": "hug", "by": "b"})
            self.assertTrue(joke["lines"])                              # nothing between the joke and it

    def test_the_clock_the_hearts_and_the_sound_wait_for_it(self):
        shot = shots_of(mended(self.told()))[-1]
        self.assertEqual(shot["dur"], 3.5)
        m = S.moments(shot, {})
        self.assertEqual((m["touch"], m["event"], m["event_end"]), (1.2, 1.2, 3.5))
        sounds = {do: {c["sound"] for c in S.scene_cues(shots_of(mended(self.told(do)))[-1], {})} for do in S.TOUCHES}
        for do, sound in {"hug": "cloth", "kiss": "s_kiss", "cheek_kiss": "s_kiss", "boop": "s_boop", "high_five": "s_clap"}.items():
            self.assertIn(sound, sounds[do])
        early = self.told()
        early["scenes"].insert(6, early["scenes"].pop())
        shot, = [x for x in shots_of(mended(early)) if "touch" in x["scene"]]
        self.assertEqual(shot["dur"], 3)


class Solo(unittest.TestCase):
    """A story with one character: nobody and nothing is invented."""

    def test_any_broken_story_stays_with_one(self):
        rnd, fillers = random.Random(11), {x for xs in S.FILLERS.values() for x in xs} - {"Really?"}         # (that one is in SAID)
        for n in range(600):
            with self.subTest(n):
                raw = {**broken(rnd), "typed": n % 3 == 0, "texts": n % 5 == 0}
                kept = repr(raw)
                story, _ = S.mend(raw, ["x"], find_most)
                scenes, said = story["scenes"], texts(story)
                self.assertEqual(repr(raw), kept)
                self.assertEqual(S.mend(story, ["x"], find_most), (story, []))
                self.assertFalse({"couple", "texts"} & set(story))
                self.assertTrue(S.SCENES[0] <= len(scenes) <= S.SCENES[1])
                self.assertFalse(fillers & set(said))
                self.assertNotIn("{b}", " ".join(said))
                for s in scenes:
                    self.assertIsNone(s["b"])
                    self.assertIn(s["view"], ("one_a", "close_a", "thing"))
                    self.assertEqual({x["who"] for x in s["lines"]} - {"a"}, set())
                    self.assertTrue("touch" not in s and (s["things"] if s["view"] == "thing" else s["a"] and s["a"]["act"] != "text"))
                for three in zip(scenes, scenes[1:], scenes[2:]):       # a third time only where no other view shows what happens
                    if len({s["view"] for s in three}) == 1:
                        self.assertTrue(three[2]["event"] in S.DOOR_EVENTS or three[2]["a"]["act"] in ("walk_in", "walk_off"), three[2])
                if n % 3:
                    self.assertGreaterEqual(sum(not s["lines"] for s in scenes), 2)
                    self.assertLessEqual(len(said), S.LINES[1])
                    self.assertEqual(story["weak"], raw.get("weak") is True or len(said) < S.LINES[0])
                    self.assertTrue(story["why"] or len(said) >= S.LINES[0])
                shape = S.shape_of(story)
                self.assertGreaterEqual(sum(x["dur"] for x in B.clock(shape, {k: S.guess_seconds(x["say"]) for k, x in shape["lines"].items()})), S.SECONDS[0])

    def test_a_good_one_stays_as_it_is(self):
        """Alone in bed is seen whole, and who isn't there has no lines and no name."""
        def scene(view, say="", **more):
            return {"place": "bedroom", "light": "night", "view": view, "a": None if view == "thing" else {"pose": "bed", "mood": "flat", "act": "talk"}, "b": None,
                    "things": [{"name": "penguin", "looks": "", "size": "small", "alive": True, "at": "between", "text": ""}], "event": "none", "beyond": None,
                    "lines": [{"who": "a", "say": say}] if say else [], **more}
        scenes = [scene(v, f"This is line number {n}." if n not in (3, 7) else "", event="shake" if v == "thing" else "none")
                  for n, v in enumerate(("one_a", "one_a", "thing", "close_a") * 3)]
        story, notes = S.mend({"scenes": scenes}, ["x"], anything)
        self.assertEqual((story["scenes"], notes, story["weak"]), (scenes, [], False))
        scenes[0].update(view="both", b=scenes[0]["a"], lines=[{"who": "b", "say": "Hello, {b}!"}])
        first = S.mend({"scenes": scenes}, ["x"], anything)[0]["scenes"][0]
        self.assertEqual((first["view"], first["b"], first["lines"]), ("one_a", None, [{"who": "a", "say": "Hello!"}]))

    def test_every_place_has_a_sound(self):
        self.assertEqual({k.removesuffix(" at night") for k in A.BACKGROUNDS}, {*S.PLACES, "rain", "snow"})
        for name in A.BACKGROUNDS.values():
            self.assertTrue((ROOT / "assets" / "sfx" / "real" / f"{name}.ogg").is_file(), name)
        self.assertTrue(all(S.PLACES[k]["inside"] for k, name in A.BACKGROUNDS.items() if name == "amb_room" and k in S.PLACES))

    def test_the_sound_follows_the_places(self):
        scenes = [("kitchen", "day", "none"), ("garden", "day", "none"), ("garden", "night", "none"), ("garden", "dark", "rain"), ("garden", "day", "none"),
                  ("garden", "day", "hearts"), ("garden", "day", "none"), ("street", "day", "rain"), ("hallway", "day", "open"), ("street", "night", "none"),
                  ("garden", "dark", "snow"), ("garden", "night", "none"), ("garden", "dark", "hearts"), ("garden", "day", "rain"), ("kitchen", "day", "none")]
        shots = [{"start": 2.5 * n, "dur": 2.5, "scene": dict(zip(("place", "light", "event"), s))} for n, s in enumerate(scenes)]
        got = A.backgrounds(shots)
        self.assertEqual([x[0] for x in got], ["amb_kitchen", "amb_trees", "amb_crickets", "amb_rain", "amb_rain", "amb_trees", "amb_trees", "amb_rain", "amb_room", "amb_street",
                                                "amb_room", "amb_room", "amb_crickets", "amb_rain", "amb_kitchen"])
        self.assertEqual([x[1:] for x in got], [[2.5 * n, 2.5 * n + 2.5] for n in range(len(scenes))])

    def test_a_line_about_somebody_who_isnt_there(self):
        for line, left in {"{b}, look!": "Look!", "Good night, {b}.": "Good night.", "{b}! Come here.": "Come here.", "No name.": "No name.",
                           "That is {b}'s cup.": "", "I love {b}.": "", "{b}": "", "{b}, where is {b}?": ""}.items():
            self.assertEqual(S.said_alone(line), left, line)
        story, notes = S.mend({"typed": True, "scenes": [{"lines": [{"who": "b", "say": "That is {b}'s cup."}, {"who": "a", "say": "Mine."}]}]}, ["x"], anything)
        self.assertEqual(texts(story), ["Mine."])
        self.assertIn("Scene 1: a line about somebody who isn't there is out", notes)

    def test_too_few_lines_are_counted_anew(self):
        def mend(count, **more):
            lines = [{"who": "a", "say": f"This is line number {n}."} for n in range(count)]
            return S.mend({"scenes": [{"lines": lines[n:n + 1]} for n in range(12)], **more}, ["x"], anything)[0]
        nine = mend(9)
        self.assertEqual((nine["weak"], nine["why"]), (True, "The story has too few lines: 9, and it needs at least 10."))
        ten = mend(10, weak=nine["weak"], why=nine["why"])
        self.assertEqual((ten["weak"], ten["why"]), (False, ""))
        for count in (9, 10):                                           # another reason stays
            flat = mend(count, weak=True, why="The end is flat.")
            self.assertEqual((flat["weak"], flat["why"]), (True, "The end is flat."))
        typed = mend(3, typed=True, weak=nine["weak"], why=nine["why"])      # the user's own words: as long as they want
        self.assertEqual((typed["weak"], typed["why"], len(texts(typed))), (False, "", 3))


class Texting(unittest.TestCase):
    """They text each other from two rooms, until it comes out that they were close all along."""

    def told(self, *who, **more):
        """who: "a" or "b" writes, "a-" or "b-" waits; then both of them talk."""
        person = {"pose": "sit", "mood": "flat", "act": "text"}
        scene = {"place": "living_room", "light": "evening", "a": None, "b": None, "things": [], "event": "none", "beyond": None}
        scenes = [{**scene, "view": f"one_{w[0]}", w[0]: person, "lines": [] if w[1:] else [{"who": w, "say": f"This is message number {i}."}]} for i, w in enumerate(who)]
        end = {**scene, "view": "both", "a": {**person, "act": "talk"}, "b": {**person, "act": "talk"}}
        return {"texts": True, "typed": True, "scenes": [*scenes, {**end, "lines": [{"who": "a", "say": "Hello."}, {"who": "b", "say": "Oh, you."}]}], **more}

    def chats(self, story):
        return [g["scene"].get("chat") for g in S.shape_of(story)["gags"]]

    def test_the_other_one_is_never_put_into_the_room(self):
        story, notes = S.mend(self.told("b", "a", "b", "a", "a-", "b", "a", "a", "a", "a-"), [], anything)
        self.assertEqual([s["view"][-1] for s in story["scenes"][:-1]], list("babaabaaaa"))
        self.assertEqual((notes, story["cover"]), ([], 1))              # the end isn't given away
        self.assertEqual(S.mend(self.told("b", "a", texts=False), [], anything)[0].get("texts"), None)

        for scene in mended(self.told("b", "a", "b"))["scenes"][:-1]:       # too short: the scenes that were added are of one too
            self.assertEqual([bool(scene[p]) for p in "ab"].count(True), 1)

    def test_two_who_write_in_one_scene_get_one_each(self):
        told = self.told("b", "a", "b", "a", "a-", "b", "a", "b-")
        told["scenes"][0]["lines"].append({"who": "a", "say": "And this is the answer."})
        story = mended(told)
        self.assertEqual([[x["who"] for x in s["lines"]] for s in story["scenes"][:3]], [["b"], ["a"], ["a"]])
        self.assertIn("And this is the answer.", texts(story))

    def test_dots_before_an_answer_and_seen_when_there_is_none(self):
        self.assertEqual(self.chats(mended(self.told("b", "b-", "a", "b", "a", "a-", "b", "b-", "a", "a-"))),
                         ["", "dots", "", "", "", "dots", "", "", "", "seen", None])       # twice at most

    def test_a_sound_for_each_message_and_none_when_they_talk(self):
        shots = shots_of(mended(self.told("b", "a", "b", "a", "a-", "b", "a", "b", "b-")))
        self.assertEqual([[c["sound"] for c in S.scene_cues(x, {})].count("s_text") for x in shots], [1, 1, 1, 1, 0, 1, 1, 1, 0, 0])
        self.assertAlmostEqual(S.scene_cues(shots[0], {})[0]["t"], shots[0]["v"][0][0] - B.BUBBLE_EARLY)
        self.assertEqual(S.scene_cuts(shots[0], {}), [])


class Mending(unittest.TestCase):
    def test_words_only(self):
        for raw, good in {"Look! (laughs) A 🐌 snail!": "Look! A snail!", "[waves [a] lot] Hi {b}!": "Hi {b}!", "see www.x.com now": "see now",
                          "{{a}}, no": "{a}, no", "Ką tu\ndarai?": "Ką tu darai?", "It’s…": "It's...", "❤️ 1️⃣ ok": "1 ok", "...": ""}.items():
            self.assertEqual(S.clean(raw), good)

    def test_a_long_line_ends_with_a_sentence(self):
        story = mended(hole(lines=[{"who": "a", "say": "How deep is it? I only ask because I dropped my other shoe."},
                                   {"who": "b", "say": "one two three four five six seven eight nine ten"}]))
        self.assertEqual([x["say"] for x in story["scenes"][2]["lines"]], ["How deep is it?"])

    def test_typed_words_stay(self):
        long = "How deep is it, and before you answer, please think of my shoes."
        story = hole(lines=[{"who": "a", "say": long}, {"who": "b", "say": "Oh [sigh] no 🎉"}])
        out = mended({**story, "typed": True})
        self.assertEqual([x["say"] for x in out["scenes"][2]["lines"]], [long, "Oh no"])
        self.assertTrue(out["typed"])
        for s in story["scenes"][3:]:
            s["lines"] = []                                             # the user took lines out: none is invented
        self.assertEqual(len(texts(mended({**story, "typed": True}))), 5)

    def test_who_is_alone_stays_alone_in_a_pause(self):
        person = {"pose": "stand", "mood": "flat", "act": "talk"}
        for view, want in (("one_a", "close_a"), ("close_a", "one_a")):
            pause = S._pause({"a": person, "b": None, "view": view, "event": "none", "light": "day", "things": [], "lines": []})
            self.assertEqual((pause["b"], pause["view"]), (None, want))

    def test_one_who_speaks_alone_stays_a_third_time(self):
        s = {**mended({"scenes": []})["scenes"][0], "view": "both", "event": "none", "lines": [{"who": "b", "say": "Hello!"}]}
        scenes = [{**s, "lines": list(s["lines"])} for _ in range(3)]
        with mock.patch.object(S, "_allowed", lambda *_: ["both"]):
            S._views(scenes, False, lambda *a: None)
        self.assertEqual([(x["view"], len(x["lines"])) for x in scenes], [("both", 1)] * 3)

    def test_who_speaks_is_seen(self):
        both = HAND["the_hole"]["scenes"][2]["lines"]
        self.assertEqual(mended(hole(view="close_b", lines=both))["scenes"][2]["view"], "both")
        scene = mended(hole(view="close_b", b=None, lines=both[1:]))["scenes"][2]
        self.assertEqual((scene["view"], scene["b"]["act"]), ("close_b", "talk"))

    def test_an_event_is_seen(self):
        scene = mended(hole(view="close_b", event="shake", lines=[]))["scenes"][2]
        self.assertFalse(scene["view"].startswith("close"))

    def test_only_what_is_there_can_happen(self):
        for change in ({"event": "open"}, {"event": "lights_off"}, {"event": "swallow"}, {"event": "grow", "things": []}):
            self.assertEqual(mended(hole(**change))["scenes"][2]["event"], "none", change)
        self.assertEqual(mended(hole(place="space", event="rain"))["scenes"][2]["event"], "none")

    def test_only_small_things_are_held(self):
        def held(size, event="none"):
            thing = {"name": "ball", "looks": "", "size": size, "alive": False, "at": "beside", "text": ""}
            s = mended(hole(b={"pose": "stand", "mood": "flat", "act": "hold"}, things=[thing], event=event))["scenes"][2]
            return s["b"]["act"], s["things"][0]["at"]
        self.assertEqual(held("small"), ("hold", "hands"))
        self.assertEqual(held("small", "grow"), ("talk", "beside"))
        self.assertEqual(held("big"), ("talk", "beside"))

    def test_alive_goes_forward_only(self):
        story = copy.deepcopy(HAND["the_hole"])
        story["scenes"][3]["things"][0]["alive"] = True
        alive = [t["alive"] for s in mended(story)["scenes"] for t in s["things"] if t["name"] == "hole"]
        self.assertEqual(alive, [False] * 3 + [True] * (len(alive) - 3))
        self.assertFalse(any(t["alive"] for s in mended(story, lambda n, k: {"face": None})["scenes"] for t in s["things"]))

    def test_the_last_line_survives_a_story_that_is_too_long(self):
        story = copy.deepcopy(HAND["the_hole"])
        story["scenes"][5:5] = copy.deepcopy(story["scenes"][:9]) * 2
        self.assertEqual(texts(mended(story))[-1], "Then who is up there?")

    def test_the_cover_follows_its_scene(self):
        story = hole()
        story["cover"] = 11
        story["scenes"][3]["lines"] = [{"who": "a", "say": "No."}]      # now one quiet scene is missing: another one comes in
        out = mended(story)
        self.assertEqual((len(out["scenes"]), out["cover"]), (12, 12))


class Film(unittest.TestCase):
    def test_a_story_goes_through_the_engine_of_part_1(self):
        for story in STORIES:
            shape = S.shape_of(story)
            filled = B.filled(shape, {"a": "Somebody", "b": "Else"})
            seconds = {k: S.guess_seconds(x["say"]) for k, x in filled["lines"].items()}
            at = {k: B.pieces_at(x["show"], None, seconds[k]) for k, x in filled["lines"].items()}
            shots = B.clock(filled, seconds)
            captions = B.ass(shots, filled, at, seconds, "", {"a": "#ffffff", "b": "#ffffff"}).count("\nDialogue: 0")
            self.assertEqual(captions, sum(len(x["show"]) for x in filled["lines"].values()))
            self.assertEqual([len(s["keys"]) for s in shots], [len(s["lines"]) for s in story["scenes"]])
            self.assertTrue(all(len(p) <= B.PIECE and not set(p) & set(".,") for x in shape["lines"].values() for p in x["show"]))
            gag, second = shape["cover"]
            self.assertTrue(0 < second < next(s["dur"] for s in shots if s["id"] == gag))
            self.assertEqual([g["scene"]["last"] for g in shape["gags"]], [False] * (len(shots) - 1) + [True])

    def test_captions(self):
        self.assertEqual(S._show("Relax. I'm a professional."), ["Relax", "I'm a professional"])
        self.assertEqual(S._show("I've worked there six years."), ["I've worked", "there six years"])

    def test_events_begin_in_silence(self):
        rnd = random.Random(9)
        for story in STORIES + [mended(broken(rnd)) for _ in range(60)]:
            for shot in shots_of(story):
                m, event = S.moments(shot, {}), shot["scene"]["event"]
                self.assertEqual(m["event"] is None, event == "none")
                if event != "none" and event not in S.WEATHER:
                    self.assertFalse(any(a <= m["event"] <= z for a, z in shot["v"]))
                    self.assertTrue(0 < m["event"] < m["event_end"] <= shot["dur"])
                    self.assertTrue(event in S.TO_THE_END or not any(a < m["event_end"] and m["event"] < z for a, z in shot["v"]))
                for c in S.scene_cues(shot, {}):
                    self.assertIn(c["sound"], {**S.STORY_SOUNDS, **S.RECORDED})
                    self.assertTrue(0 <= c["t"] < shot["dur"] and c["loud"] > 0 and -1 <= c["side"] <= 1)
                    self.assertTrue(0 < c.get("long", 1) <= shot["dur"])

    def shot(self, event="none", act="talk", lines=2, **scene):
        person = {"pose": "stand", "mood": "flat", "act": "talk"}
        said = [{"who": "a", "say": "One."}, {"who": "b", "say": "Two."}][:lines]
        scene = {"place": "hallway", "light": "day", "view": "both", "a": person, "b": {**person, "act": act}, "event": event, "beyond": None,
                 "things": [{"name": "ball"}], "lines": said, **scene}
        return S._shots([scene, scene])[0]

    def test_what_arrives_comes_before_the_line_the_rest_after_the_first(self):
        early, late = self.shot("pop_up"), self.shot("vanish")
        self.assertLess(S.moments(early, {})["event_end"], early["v"][0][0])
        self.assertTrue(late["v"][0][1] < S.moments(late, {})["event"] < late["v"][1][0])

    def test_acts(self):
        for act, sounds in {"hop": ["s_hop", "s_land"], "walk_in": ["step_wood"] * 4, "wave": [], "talk": [], "nod": []}.items():
            shot = self.shot(act=act)
            self.assertEqual([c["sound"] for c in S.scene_cues(shot, {}) if c["sound"] != "s_end"], sounds)
        start, end = self.shot(act="walk_in"), self.shot(act="walk_off")
        self.assertEqual(S.moments(start, {})["act"], 0)
        self.assertGreater(start["v"][0][0], S.WALK)
        self.assertTrue(end["v"][-1][1] < S.moments(end, {})["act"] <= end["dur"] - S.WALK)
        up = self.shot(act="hands_up")
        self.assertAlmostEqual(S.moments(up, {"b1": [0, .5]})["act"], up["v"][1][0] + .38)

    def test_a_hand_makes_a_sound_only_in_silence(self):
        sounds = lambda **scene: [c["sound"] for c in S.scene_cues(self.shot(act="wave", **scene), {}) if c["sound"] != "s_end"]           # noqa: E731
        self.assertEqual((sounds(), sounds(lines=0)), ([], ["s_wave"]))

    def two(self, *scenes):
        """The clock of some scenes, each {} or what is different in it."""
        raw = [{**self.shot()["scene"], **x} for x in scenes]
        for x in raw:
            x.pop("last", None)
        return shots_of({"scenes": raw})

    def test_steps_from_one_place_to_the_next(self):
        shots = self.two({"place": "garden"}, {"place": "hallway"}, {"place": "hallway"}, {"place": "street"})
        steps = S.passages(shots, {})
        self.assertTrue(4 <= len(steps) <= 8)
        for c in steps:
            self.assertFalse(any(x["start"] + a - .1 < c["t"] < x["start"] + z + .09 for x in shots for a, z in x["v"]), c)
            x = next(x for x in shots if x["start"] <= c["t"] < x["start"] + x["dur"])
            self.assertEqual(c["sound"], {"garden": "step_grass", "hallway": "step_wood", "street": "step_stone"}[x["scene"]["place"]])
        alone = {"place": "garden", "view": "one_a", "b": None}
        self.assertEqual(S.passages(self.two(alone, {"place": "hallway", "view": "one_b", "a": None}), {}), [])        # two who text
        walks = {"place": "street", "a": {"pose": "stand", "mood": "flat", "act": "walk_in"}}
        self.assertEqual(S.passages(self.two({"place": "garden"}, walks), {}), [])
        self.assertEqual(S.passages(self.two({"place": "garden"}, {"place": "hallway", "light": "night"}), {}), [])          # time has passed

    def test_steps_keep_away_from_other_sounds(self):
        for event in S.EVENTS:
            for lines in (0, 1, 2):
                shots = self.two({"place": "garden"}, {"place": "hallway", "event": event, "lines": self.shot(lines=lines)["scene"]["lines"]})
                steps, others = S.passages(shots, {}), [c["t"] for c in S.story_cues(shots, {}) if "step" not in c["sound"] and "amb_" not in c["sound"]]
                self.assertFalse([1 for c in steps for t in others if abs(c["t"] - t) < .099], (event, lines))

    def test_rain_is_heard_as_long_as_it_falls(self):
        shots = self.two({"place": "garden", "event": "rain"}, {"place": "garden"}, {"place": "garden", "event": "vanish"}, {"place": "garden", "event": "snow"})
        rain, = [c for c in S.story_cues(shots, {}) if c["sound"] == "amb_rain"]
        self.assertAlmostEqual(rain["long"], shots[0]["dur"] + shots[1]["dur"], places=2)
        self.assertEqual(rain["t"], 0)
        self.assertEqual([c["t"] for c in S.story_cues(shots, {}) if c["sound"] == "amb_gale"], [round(shots[3]["start"], 3)])

    def test_sudden_pictures_are_cuts(self):
        for event in S.EVENTS:
            shot = self.shot(event)
            self.assertEqual(S.scene_cuts(shot, {}), [S.moments(shot, {})["event"]] if event in ("pop_up", "vanish", "lights_off", "lights_on") else [])

    def test_the_song_turns_once_in_the_second_half(self):
        self.assertIsNone(S.turn_of([{"id": "clock", "start": 0, "dur": 3}]))
        for story in STORIES:
            shots = shots_of(story)
            total = shots[-1]["start"] + shots[-1]["dur"]
            self.assertTrue(total / 2 <= S.turn_of(shots) < total)


if __name__ == "__main__":
    unittest.main()
