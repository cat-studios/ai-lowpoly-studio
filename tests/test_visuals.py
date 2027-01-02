"""Pictures on cue: which sentence gets one and when it shows (pipeline/visuals.py).  python -m unittest discover tests"""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import blender_visuals  # noqa: E402
import visuals  # noqa: E402
from visuals import clean, spoken_numbers  # noqa: E402

AI = {"url": "http://x", "model": "m"}
BIG = {"style": "build"}
NOSE = "Forty six percent of men have a bigger nose."

ORDINARY = """a turkey|an apple|a jaguar|a shell|a blue whale|a robin|a white pill|a paper envelope|an erupting volcano|a red heart|a sleeping cat|
a puma in the grass|a mustang horse|a penguin with a pebble|a sea shell on sand|a bar of soap|a big nose|an old king with a crown|a pirate|
a wizard with a beard|a vampire|a knight on a horse|an astronaut on the moon|a scientist with wild hair|a fox|a mouse eating cheese|
a black bat|a spider in its web|a hedgehog|a gorilla|a red sports car|a smartphone|a cola bottle|a burger and fries|a hot chocolate|
a target with an arrow|a subway train|a window with rain|the planet mars|the planet saturn|the eiffel tower|a pyramid in the desert|
a roman emperor|a viking ship|a greek god with lightning|santa claus|a mermaid|a dragon|a snowman|a clown|a nurse|a chef with a pan|
a witch on a broom|a teddy bear|a rubber duck|a swift flying|a crow stealing a coin|a jar of peanut butter|a man sleeping on a sofa|
a woman drinking wine|a crowd of people|a statue of a lion|the ocean at night|a caesar salad|an iron pan beside a man"""


def beat(line, group=1, talk=1.0, lead=0.0, duration=None, **more):
    return {"line": line, "beat_group": group, "talk": talk, "lead": lead, "duration": duration or lead + talk, **more}


def shown(shots):
    """(start, seconds) of the visual within the shots given."""
    at, start, total = 0.0, None, 0.0
    for s in shots:
        on = s.get("visual_on")
        if on:
            start = at + on["t0"] if start is None else start
            total += on["t1"] - on["t0"]
        at += s["duration"]
    return start, total


class Lines(unittest.TestCase):
    def test_one_per_sentence(self):
        shots = [beat("One pill"), beat("a day."), {"line": "Short."}, {"line": ""}, {"line": "Last."}, beat("Same number."),
                 beat("x", line_src="Other one.", group=2)]
        self.assertEqual(visuals.lines(shots), [(0, 2, "One pill a day."), (2, 3, "Short."), (4, 5, "Last."),
                                                (5, 6, "Same number."), (6, 7, "Other one.")])


class Numbers(unittest.TestCase):
    def test_numbers(self):
        for text, want in {
            "About forty-six percent of 4,003 people, 1.5 times": {46, 4003, 1.5},
            "two hundred and five": {205},
            "46% in 1999.": {46, 1999},
            "one hundred and two hundred": {100, 200},
            "two thousand and three thousand": {2000, 3000},
            "two million three hundred thousand and six": {2300006},
            "a hundred, then 1.1 million": {100, 1100000},
            "one, two or five and six": {1, 2, 5, 6},
            "in 2020 two people": {2020, 2},
            "several hundred, half a million, hundreds": set(),
            "a 10k run, 1.5k likes, covid19": set(),
            "": set(),
            "-5 degrees, minus five or minus a hundred": {-5, -100},
            "It costs -$5 or $-6": {-5, -6},
            "ages 3-5, five minus three": {3, 5},
            "two and a half, two point five": {2.5},
            "2 and a half million": {2500000},
            "two million and a half": {2500000},
            "three point one four": {3.14},
            "two-thirds of it, open 24/7 at 3:30": set(),
            "the twenty-first, one half, three quarters, two dozen": set(),
            "two and a third, two and three quarters": set(),
            "one second, two months, two teeth": {1, 2},
            "nineteen ninety-nine": {1999},
            "twenty twenty-six or eighteen twelve": {2026, 1812},
            "fifteen twenty-minute naps": set(),
            "5 million 200 thousand": {5200000},
            "5 million 300 million": {5000000, 300000000},
            "two million, three hundred thousand gallons": {2300000},
            "5 million, 200 thousand, two cats": {5200000, 2},
            "two million, three people, a million, two hundred dogs": {2000000, 3, 1000000, 200},
            "one thousand, two thousand": {1000, 2000},
        }.items():
            self.assertEqual(spoken_numbers(text), want, text)


class Clean(unittest.TestCase):
    def test_clean(self):
        self.assertTrue(clean({"kind": "number", "value": 46, "unit": "%", "word": "percent"}, NOSE))
        self.assertIsNone(clean({"kind": "number", "value": 64, "word": "percent"}, NOSE))
        self.assertTrue(clean({"kind": "icon", "subject": "a nose", "word": "nose"}, NOSE))
        self.assertIsNone(clean({"kind": "icon", "subject": "a nose", "word": "ear"}, NOSE))
        self.assertIsNone(clean({"kind": "picture", "subject": "Pikachu", "word": "nose"}, NOSE))

    def test_word_is_whole_any_case_plural_or_not(self):
        ok = lambda word, line: bool(clean({"kind": "icon", "subject": "a thing", "word": word}, line))  # noqa: E731
        self.assertTrue(ok("NOSES", NOSE))
        self.assertTrue(ok("potato", "I love potatoes!"))
        self.assertFalse(ok("heart", "My heart-shaped box"))           # (a piece of it: 2027-01-01)
        self.assertTrue(ok("4003", "Over 4,003 of them"))
        self.assertFalse(ok("big", NOSE))
        self.assertFalse(ok("4", "Over 4,003 of them"))
        self.assertFalse(ok("", NOSE))
        self.assertFalse(ok("bigger nose", NOSE))

    def test_number(self):
        got = clean({"kind": "number", "value": "46%", "unit": "kg", "count": True, "word": "percent"}, NOSE)
        self.assertEqual(got, {"kind": "number", "word": "percent", "where": "auto", "value": 46, "count": True})
        for value in (None, True, "nan", [46], float("inf"), 10 ** 400):
            self.assertIsNone(clean({"kind": "number", "value": value, "word": "nose"}, NOSE))

    def test_an_entrys_number_is_its_own(self):       # "Number 2" had a big 1 beside it
        ok = lambda value, line: bool(clean({"kind": "number", "value": value, "word": line.split()[-1]}, line))  # noqa: E731
        sock = "Number 2: A rogue sock. Always one, always lost."
        self.assertEqual([ok(1, sock), ok(2, sock), ok(1, "Rule two: one sock."), ok(2, "Rule two: one sock."), ok(80, "3. 80 socks."), ok(1, "Always one.")],
                         [False, True, False, True, False, True])

    def test_unit_belongs_to_its_number(self):
        for line, value, unit, want in (
                ("5 sacks", 5, "k", None), ("1 man", 1, "m", None), ("5 men and 10 percent", 5, "%", None),
                ("5 men and 10 percent", 10, "%", "%"), ("5 men and 10%", 10, "percent", "percent"), ("5 men, $10", 5, "$", None),
                ("5 men, $10", 10, "$", "$"), ("five-year-old", 5, "years", "years"), ("5 men and 5 %", 5, "%", "%"),
                ("5. Men left", 5, "men", None), ("30 °C today", 30, "°C", "°C"), ("5 square miles", 5, "square mile", "square mile")):
            got = clean({"kind": "number", "value": value, "unit": unit, "word": line.split()[0]}, line)
            self.assertEqual(got.get("unit"), want, (line, value, unit))

    def test_bars_count_labels_and_swaps(self):
        def ok(line, *pairs):
            return bool(clean({"kind": "Bars", "word": line.split()[0], "bars": [{"label": a, "value": b} for a, b in pairs]}, line))
        self.assertTrue(ok("46 men and 44 women", ("men", 46), ("women", 44)))
        self.assertFalse(ok("46 men and 44 women", ("men", 44), ("women", 46)))
        self.assertTrue(ok("men 46, women 44", ("women", 44), ("men", 46)))
        self.assertFalse(ok("men 46, women 44", ("women", 46), ("men", 44)))
        self.assertTrue(ok("Of the men 46 did, women only 44", ("men", 46), ("women", 44)))
        self.assertFalse(ok("1 a 2 b 3 c 4 d 5 e", ("a", 1), ("b", 2), ("c", 3), ("d", 4), ("e", 5)))
        self.assertFalse(ok("46 men who like cats and 44 women", ("men who like cats", 46), ("women", 44)))
        self.assertFalse(ok("cats at -5 and dogs at 3", ("cats", -5), ("dogs", 3)))

    def test_bars(self):
        line = "Men got 46 and women 44."
        bars = lambda a, b, **more: clean({"kind": "bars", "word": "women", **more, "bars": [  # noqa: E731
            {"label": "men", "value": a}, {"label": "women", "value": b}]}, line)
        self.assertEqual(bars(46, 44, relation="more")["bars"], [{"label": "men", "value": 46}, {"label": "women", "value": 44}])
        self.assertNotIn("relation", bars(46, 44, relation="more"))
        self.assertIsNone(bars(46, 45))
        self.assertIsNone(bars(None, None))
        self.assertIsNone(bars(90, 10, relation="more"))
        for relation, heights in {"more": [1, 0.6], "less": [0.6, 1], "equal": [1, 0.95]}.items():
            got = bars(None, None, relation=relation)
            self.assertEqual(([b["value"] for b in got["bars"]], got["relation"]), (heights, relation))
            self.assertEqual(clean(got, line), got)                 # what was kept is still fine the next time
        self.assertIsNone(clean({"kind": "bars", "word": "women", "relation": "more",
                                 "bars": [{"label": "men"}, {"label": "dogs"}]}, line))
        for junk in (None, "men", ["men", "women"], [{"label": "men", "value": 46}]):
            self.assertIsNone(clean({"kind": "bars", "word": "women", "relation": ["more"], "bars": junk}, line))

    def test_words(self):
        self.assertEqual(clean({"kind": "words", "text": "BIGGER  NOSE", "word": "nose"}, NOSE)["text"], "BIGGER NOSE")
        for text in ("", "big ear", "men have a bigger", None, ["nose"]):
            self.assertIsNone(clean({"kind": "words", "text": text, "word": "nose"}, NOSE))

    def test_words_never_say_the_opposite(self):
        for line, text, want in (
                ("Can't learn it.", "LEARN IT", "CAN'T LEARN IT"), ("You can’t learn it", "learn it", "can’t learn it"),
                ("It is not a planet!", "a planet", "not a planet"), ("There is no cure.", "CURE", "NO CURE"), ("Never mix them.", "mix them", "Never mix them"),
                ("You can't just learn it.", "learn it", None), ("It isn't really round", "round", "isn't really round"),
                ("Without water you die", "water", "Without water"), ("Can't learn it.", "can't learn", "can't learn"),
                ("No, it's a planet.", "a planet", "a planet"), ("It's not magic, it's muscle", "muscle", "muscle"),
                ("It's not magic but muscle", "MUSCLE", "MUSCLE"), ("It's not magic — it's muscle", "muscle", "muscle"),
                ("You learn it, not me", "learn it", "learn it"), ("Nobody knows why", "knows why", "Nobody knows why"),
                ("A known knot", "known", "known"), ("A heart-shaped box, a heart", "heart", "heart"),
                ("It's not a planet, it's a star.", "a star", "a star"), ("It's not the sun, it's the moon.", "the moon", "the moon"),
                ("It's not your brain, it's your stomach.", "your stomach", "your stomach"), ("It never was a big red star", "big star", None)):
            got = clean({"kind": "words", "text": text, "word": text.split()[-1]}, line)
            self.assertEqual(got and got["text"], want, line)
            if got:
                self.assertEqual(clean(got, line), got)                 # what was kept is still fine the next time
        crossed = clean({"kind": "words", "text": "LEARN IT", "word": "learn", "cross": True}, "Can't learn it.")
        self.assertEqual(crossed["text"], "LEARN IT")

    def test_subjects_refused(self):
        line = "Yesterday my nose met Elon. The volcano erupted."
        ok = lambda subject: bool(clean({"kind": "icon", "subject": subject, "word": "nose"}, line))  # noqa: E731
        for subject in ("a nose", "a red heart", "rain", "an erupting volcano"):
            self.assertTrue(ok(subject), subject)
        for subject in ("elon with a hat", "two pokemon", "a tesla car", "a nude photo", "", None, ["nose"]):
            self.assertFalse(ok(subject), subject)

    def test_nobody_real_no_brand_no_character(self):
        ok = lambda subject, line=NOSE, word="nose": bool(clean({"kind": "icon", "subject": subject, "word": word}, line))  # noqa: E731
        self.assertFalse(ok("einstein asleep in a bed", "Einstein slept ten hours a night.", "slept"))
        for subject in ("elon musk with a rocket", "coca-cola", "a can of Coca Cola", "spider-man", "two spider-men", "hello kitty", "Hello  Kitty's bow",
                        "a pair of nikes", "julius caesar", "iron man flying", "harry potter's wand"):
            self.assertFalse(ok(subject), subject)
        for subject in " ".join(ORDINARY.split()).split("|"):
            self.assertTrue(ok(subject.strip(), f"{subject.strip().split()[1].capitalize()} facts for your nose."), subject)

    def test_only_known_fields_and_values(self):
        got = clean({"kind": "icon", "subject": "a nose", "word": "nose", "where": "sky", "side": "left", "cross": True,
                     "file": "../../secret.png", "junk": 1}, NOSE)
        self.assertEqual(got, {"kind": "icon", "subject": "a nose", "word": "nose", "where": "auto", "side": "left", "cross": True})
        self.assertEqual(clean({**got, "file": "assets/visuals/ab12.png"}, NOSE)["file"], "assets/visuals/ab12.png")
        for junk in (None, [], "icon", {}, {"kind": ["icon"], "word": "nose"}):
            self.assertIsNone(clean(junk, NOSE))


class Times(unittest.TestCase):
    def test_times_word_in_a_later_beat(self):
        shots = [beat("You take one", visual={"kind": "icon", "subject": "a pill", "word": "pill"}),
                 beat("white pill every", word_t=[0.05, 0.4, 0.7]), beat("single day.")]
        visuals.set_times(shots)
        self.assertNotIn("visual_on", shots[0])
        self.assertEqual(shots[1]["visual_on"], {"kind": "icon", "subject": "a pill", "word": "pill", "place": "float",
                                                 "t0": 0.4, "t1": 1.0, "pop": True})
        self.assertIs(shots[2]["visual_on"]["pop"], False)
        self.assertEqual((shots[2]["visual_on"]["t0"], shots[2]["visual_on"]["t1"]), (0, 1.0))

    def test_lead_counts_and_without_voice_times_the_word_length_does(self):
        shots = [beat("aa bb cc dd", talk=4.0, lead=0.5, visual={"word": "bb"})]
        visuals.set_times(shots)
        self.assertEqual(shots[0]["visual_on"]["t0"], 1.5)

    def test_last_word_still_shows_long_enough(self):
        for talks in ((2.0, 0.5, 0.4), (0.3, 0.3, 0.3)):
            shots = [beat("Before it.", group=0)] + [beat(x, talk=t) for x, t in zip(("It was", "only a", "pill."), talks)]
            shots[1]["visual"] = {"word": "pill"}
            visuals.set_times(shots)
            start, total = shown(shots[1:])
            self.assertAlmostEqual(total, min(1.2, sum(talks)))
            self.assertNotIn("visual_on", shots[0])
            self.assertEqual([bool(s.get("visual_on", {}).get("pop")) for s in shots].count(True), 1)

    def test_starts_no_earlier_than_needed(self):
        for last in range(5, 120):                                  # rounding once moved it a whole beat back
            shots = [beat("It was", talk=1.7, visual={"word": "pill"}), beat("only a", talk=0.9), beat("pill.", talk=last / 100)]
            visuals.set_times(shots)
            self.assertAlmostEqual(shown(shots)[1], 1.2, msg=last, delta=1 / 30)

    def test_pop_is_never_shorter_than_a_frame(self):
        shots = [beat("a pill", word_t=[0.0, 0.98], visual={"word": "pill"}), beat("again and again", talk=2.0)]
        visuals.set_times(shots)
        self.assertNotIn("visual_on", shots[0])
        self.assertEqual((shots[1]["visual_on"]["t0"], shots[1]["visual_on"]["pop"]), (0, True))
        shots = [beat("only a", visual={"word": "pill"}), beat("pill.", talk=1.19)]       # needed there for the 1.2 s
        visuals.set_times(shots)
        self.assertGreaterEqual(shown(shots)[1], 1.2)
        self.assertTrue(shots[0]["visual_on"]["pop"])

    def test_nothing_over_a_cutaway(self):
        shots = [beat("It was a", visual={"word": "pill"}), beat("white", talk=0.5), beat("pill.", cutaway="pill")]
        visuals.set_times(shots)
        self.assertNotIn("visual_on", shots[2])
        self.assertAlmostEqual(shown(shots)[1], 1.2)
        shots = [beat("pill", cutaway="pill", visual={"word": "pill"}), beat("again and again", talk=2.0)]
        visuals.set_times(shots)
        self.assertEqual((shots[1]["visual_on"]["t0"], shots[1]["visual_on"]["pop"]), (0, True))

    def test_translated_line_uses_line_src(self):
        shots = [beat("Kasdien geri viena", line_src="Every day you take", visual={"word": "pill"}),
                 beat("balta tablete ryte su vandeniu", line_src="one pill today", talk=3.0, word_t=[0.0, 0.5, 1.1, 1.6, 2.0])]
        visuals.set_times(shots)
        self.assertEqual(shots[1]["visual_on"]["t0"], 0.5)          # the 2nd of 3 words = a third in = the 2nd of 5

    def test_word_said_twice_uses_the_first(self):
        shots = [beat("A pill is", talk=2.0, word_t=[0.0, 0.3, 0.9], visual={"word": "pill"}), beat("a pill.", talk=2.0)]
        visuals.set_times(shots)
        self.assertEqual((shots[0]["visual_on"]["t0"], shots[1]["visual_on"]["pop"]), (0.3, False))

    def test_word_no_longer_said_shows_nothing(self):
        shots = [beat("Something else now.", visual={"word": "pill"}, visual_on={"t0": 0}), {"line": ""}]
        visuals.set_times(shots)
        self.assertNotIn("visual_on", shots[0])


class Choose(unittest.TestCase):
    def choose(self, shots, answer, **more):
        patched = {"side_effect": answer} if isinstance(answer, Exception) else {"return_value": answer}
        with mock.patch.object(visuals.llm, "chat_json", **patched):
            return visuals.choose(shots, "Noses", AI, log=lambda *a: None, **more)

    def offer(self, n):
        return {str(i + 1): {"kind": "icon", "subject": "a nose", "word": "nose", "file": "assets/visuals/a.png"} for i in range(n)}

    def test_choose_survives_garbage(self):
        shots = [{"line": NOSE}, {"line": None}, {"line": NOSE}]
        for answer in (None, [], ["x"], "text", {}, {"2": None}, {"2": "nose"}, {"2": ["nose"]}, {"2": {"kind": "icon"}},
                       {"2": {"kind": {}, "word": 4, "bars": 3}}, {"9": self.offer(1)["1"]}):
            self.assertEqual(self.choose(shots, answer), {}, answer)
        self.assertEqual(self.choose([], {}), {})

    def test_ai_off_code_alone(self):
        """Numbers, shares and strong words, under the same limits, and it says so."""
        for line, want in (
                (NOSE, {"kind": "number", "value": 46, "unit": "%", "word": "six"}),
                ("It cost $1,200 back then.", {"kind": "number", "value": 1200, "unit": "$", "word": "1,200"}),
                ("46% of men and 44% of the women agree.", {"kind": "bars", "word": "46", "bars": [
                    {"label": "men", "value": 46}, {"label": "women", "value": 44}]}),
                ("46% of them and 44% of women agree.", {"kind": "number", "value": 46, "unit": "%", "word": "46"}),
                ("46% of men, 44% of women, 1990.", {"kind": "number", "value": 46, "unit": "%", "word": "46"}),
                ("The photo was fake.", {"kind": "words", "text": "FAKE", "word": "fake"}),
                ("One day two cats came by.", None), ("No way, not him.", None)):
            got = self.choose([{"line": "Hello."}, {"line": line}], OSError("off"))
            self.assertEqual(got, {1: {**want, "where": "auto"}} if want else {}, line)
        said = []
        with mock.patch.object(visuals.llm, "chat_json", side_effect=ValueError("bad")):
            got = visuals.choose([{"line": NOSE} for _ in range(14)], "", AI, log=said.append)
        self.assertEqual(sorted(got), [1, 2, 4, 5, 7, 8, 10, 11])
        self.assertIn("didn't answer", said[0])

    def test_choose_limits(self):
        shots = [{"line": NOSE} for _ in range(14)]
        shots[3]["cutaway"] = "nose"
        got = self.choose(shots, self.offer(14))
        self.assertEqual(sorted(got), [1, 2, 4, 5, 7, 8, 10, 11])
        self.assertNotIn("file", got[1])                            # only a drawing or the user gives a file
        self.assertIn(0, self.choose(shots, self.offer(14), captions=BIG))

    def test_lines_that_show_something_already(self):
        for busy in ({"show": {"who": "x"}}, {"phone": "lock"}, {"texts": ["a"]}, {"hud": [{"kind": "label"}]},
                     {"events": [{"who": "x", "do": "hold"}]}, {"cutaway": "x"}):
            shots = [{"line": "Hello."}, beat("Forty six percent"), beat("have a nose.", **busy)]
            self.assertEqual(self.choose(shots, self.offer(2)), {}, busy)
        shots = [{"line": "Hello."}, beat("Forty six percent"), beat("have a nose.", events=[{"who": "x", "do": "enter"}])]
        self.assertEqual(list(self.choose(shots, self.offer(2))), [1])

    def test_a_phone_screen_carries_on(self):
        shots = [{"line": NOSE}, {"line": NOSE, "phone": "call"}, {"line": NOSE}, {"line": NOSE, "phone": ""}, {"line": NOSE}]
        self.assertEqual(list(self.choose(shots, self.offer(5))), [3, 4])

    def test_answers_written_a_little_differently(self):
        shots, pick = [{"line": "Hello."}, {"line": NOSE}], {"kind": "Icon", "subject": "a nose", "word": "nose"}
        for answer in ({"2.": pick}, {" 2 ": pick}, {"pictures": {"2": pick}}, {"note": "ok", "pictures": {"2.": pick}}):
            self.assertEqual(self.choose(shots, answer), {1: {"kind": "icon", "subject": "a nose", "word": "nose", "where": "auto"}})

    def test_says_when_nothing_was_usable(self):
        said = []
        with mock.patch.object(visuals.llm, "chat_json", return_value={"1": "x"}):
            visuals.choose([{"line": NOSE}], "", AI, log=said.append)
        self.assertIn("answered, 0 usable", said[0])

    def test_pictures_already_there_count(self):
        shots = [{"line": NOSE} for _ in range(20)]
        for k in (1, 2, 4, 6, 8, 10, 12):
            shots[k]["visual"] = {"word": "nose"}
        self.assertEqual(list(self.choose(shots, self.offer(20))), [13])


class AboutTheSentence(unittest.TestCase):
    """What the AI drew for ten test videos (2026-12-25): water for watermarks, an arrow for a push, a heart for soft."""
    def pick(self, line, subject, word, title="Why it works", auto=True, **more):
        with mock.patch.object(visuals.llm, "chat_json", return_value={"2": {"kind": "icon", "subject": subject, "word": word, **more}}):
            return visuals.choose([{"line": "Hello."}, {"line": line}], title, AI, log=lambda *a: None, auto=auto).get(1)

    def test_only_what_the_sentence_talks_about(self):
        for line, subject, word in (
                ("Like watermarks, magnetic ink, holograms - seriously!", "water", "watermarks"),
                ("Tidal forces push them away, or spiral them into the planet.", "an arrow", "push"),
                ("It is hard on the outside, soft on the inside.", "a heart", "soft"),
                ("What I know is, it looks exactly like a laptop engine.", "an engine", "looks"),
                ("My breasts look different now.", "breasts", "breasts")):
            self.assertIsNone(self.pick(line, subject, word), line)
        self.assertEqual(self.pick("Tidal forces push them into the planet.", "a big planet", "planet")["subject"], "a big planet")

    def test_a_right_drawing_passes(self):
        for line, subject, word in (
                ("I drink coffee every morning.", "a cup of coffee", "coffee"), ("Bees make honey.", "a jar of honey", "honey"),
                ("We ate pizza.", "a slice of pizza", "pizza"), ("I like pizza.", "a slice of pizza", "pizza"),
                ("I lost my keys.", "a set of keys", "keys"), ("They built pyramids.", "a pyramid in the desert", "pyramids"),
                ("Volcanoes blow ash.", "a volcano erupting", "Volcanoes"), ("The mice ran.", "a mouse", "mice"),
                ("Snakes smell with their tongue.", "a snake sticking its tongue out", "tongue"),
                ("Leaves turn red.", "a red leaf", "Leaves"), ("The glass broke.", "a glass", "glass"),
                ("I drink water.", "a glass of water", "water"), ("I drink coffee.", "a coffee mug", "coffee")):
            self.assertEqual((self.pick(line, subject, word) or {}).get("word"), word, (line, subject))
        got = self.pick("They hunt at night.", "a cat hunting", "hunt", "Why do cats purr?")
        self.assertEqual((got["subject"], got["word"]), ("a cat hunting", "hunt"))

    def test_half_a_hyphenated_word_is_no_word(self):
        """"SELF" beside "self-improvement" (the first video auto-make made alone, 2027-01-01)."""
        line = "It's about expectations of self-improvement, for John's well-fed cat."
        words = lambda text, word: visuals.clean({"kind": "words", "text": text, "word": word}, line)      # noqa: E731
        self.assertIsNone(words("SELF", "self"))
        self.assertIsNone(words("SELF", "expectations"))
        for text, word in (("Self-improvement", "self-improvement"), ("EXPECTATIONS", "expectations"), ("John's cat", "cat")):
            self.assertEqual(words(text, word)["text"], text)
        self.assertIsNone(self.pick("It is a heart-shaped box.", "a heart", "heart"))
        self.assertIsNone(self.pick("It is a cat-sized box.", "a cat", "box"))
        self.assertEqual(visuals.clean({"kind": "number", "value": 46, "word": "46"}, "A 46-year study.")["value"], 46)

    def test_another_thing_is_refused(self):
        for line, subject, word, title in (
                ("It was a loud locomotive.", "a brick", "loud", "How did the first train run?"),
                ("They hunt at night.", "an owl at night", "hunt", "Why do cats purr?"),
                ("Dogs bark.", "a cat", "bark", "Why do cats purr?"),
                ("It hums like a cat.", "a cat", "cat", "Why do cats purr?"),
                ("I love it.", "a symbol of love", "love", "Why it works"),
                ("The mouse is slow.", "a mouse", "mouse", "Why your computer lags")):
            self.assertIsNone(self.pick(line, subject, word, title), (line, subject))

    def test_what_a_person_asked_for_is_only_checked_for_private_and_wrong_senses(self):
        self.assertEqual(self.pick("It is soft on the inside.", "a pillow", "soft", auto=False)["subject"], "a pillow")
        self.assertIsNone(self.pick("They look different now.", "breasts", "look", auto=False))
        self.assertIsNone(self.pick("The mouse is slow.", "a mouse", "mouse", "Why your computer lags", auto=False))

    def test_the_cue_is_the_thing_s_own_word(self):
        self.assertEqual(self.pick("It was a loud locomotive - completely unsuccessful!", "a locomotive", "completely")["word"], "locomotive")
        self.assertEqual(self.pick("They are packed with secrets.", "", "They", kind="words", text="packed")["word"], "packed")

    def test_a_part_drawn_with_the_title_s_thing(self):
        got = self.pick("Everyone says these new chips are strong.", "a phone with a chip", "strong", "Why is your phone so powerful?")
        self.assertEqual((got["subject"], got["word"]), ("a phone with a chip", "chips"))


class Topic(unittest.TestCase):
    """The thing the title is about is seen, early, on a sentence that names it."""
    def topic(self, title, thing, picture, kind, lines, skip=(), **more):
        shots = [{"line": x} if isinstance(x, str) else x for x in lines]
        answer = {"side_effect": thing} if isinstance(thing, Exception) else {"return_value": {"thing": thing, "picture": picture, "kind": kind}}
        with mock.patch.object(visuals.llm, "chat_json", **answer):
            return visuals.topic(shots, title, AI, lambda *a: None, skip)

    TRAIN = ("How did the first underground train run?", "underground train", "a long metal train going through a dark tunnel", "vehicle")
    SAID = ["I am curious!", "How did the first train run?", "It was steam.", "They had two trains."]

    def test_the_first_sentence_that_names_it(self):
        want = {"kind": "picture", "word": "train", "where": "auto", "subject": self.TRAIN[2]}
        self.assertEqual(self.topic(*self.TRAIN, self.SAID), {1: want})
        self.assertEqual(list(self.topic(*self.TRAIN, self.SAID, skip=[1])), [3])
        shots = [self.SAID[0], {"line": self.SAID[1], "phone": "call"}, {"line": "The train."}]
        self.assertEqual(self.topic(*self.TRAIN, shots), {})                 # (a phone screen carries on)
        self.assertEqual(self.topic(*self.TRAIN, ["Hi.", {"line": "The train.", "visual": {"word": "train"}}]), {})      # yours stays

    def test_a_number_s_sentence_keeps_its_number(self):
        said = ["Hello.", "The train went 40 miles.", "It was a loud train."]
        self.assertEqual(list(self.topic(*self.TRAIN, said)), [2])
        for own in ("The train went 40 miles.", "A train is heavier than a car.", "A train is as loud as a plane.", "80% of trains are late.",
                    "The train goes around the world."):
            self.assertEqual(self.topic(*self.TRAIN, ["Hello.", own]), {}, own)          # nothing rather than instead of it
            self.assertEqual(list(self.topic(*self.TRAIN, ["What a train!", own])), [0], own)

    def test_the_opening_when_nothing_else_names_it_early(self):
        got = self.topic(*self.TRAIN, ["What a train!", "So loud.", "So old.", "So dark.", "I love trains."])
        self.assertEqual({k: v["where"] for k, v in got.items()}, {0: "float", 4: "auto"})        # (beside her: the hook's close-up stays)
        self.assertEqual(list(self.topic(*self.TRAIN, ["What a train!", "This train is loud."])), [1])

    def test_never_twice(self):
        for busy in ({"cutaway": "old train"}, {"events": [{"who": "steam_train", "do": "appear"}]}, {"show": {"who": "train"}}):
            self.assertEqual(self.topic(*self.TRAIN, [*self.SAID, {"line": "So.", **busy}]), {}, busy)

    def test_nothing_rather_than_something_wrong(self):
        for title, thing, picture, kind, line in (
                ("What is a Tsundere?", "Tsundere", "a person with a stern face", "person", "A tsundere is cold."),
                ("Can a room be too quiet?", "room", "a square room", "building", "This room is quiet."),
                ("Why do breasts change shape?", "breasts", "two round shapes", "body part", "My breasts changed."),
                ("Why do breasts change shape?", "breasts", "two round breasts", "object", "My breasts changed."),
                ("Is my iPhone listening?", "iPhone", "a phone", "object", "My iphone listens."),
                ("Why is Reddit down?", "Reddit", "a reddit screen", "object", "It is reddit again."),
                ("Why is the sky blue?", "sky", "a blue sky", "object", "Look at the sky."),
                ("Why do cats purr?", "dog", "a dog", "animal", "My dog purrs."),
                ("Why do cats purr?", "cats", "a fluffy cat", "animal", "It hums like a cat."),
                ("Why do cats purr?", "", "", "idea", "My cat purrs."), ("Why do cats purr?", None, 3, ["x"], "My cat purrs.")):
            self.assertEqual(self.topic(title, thing, picture, kind, ["Hi.", line]), {}, (title, thing))
        self.assertEqual(self.topic("Why do cats purr?", OSError("off"), "", "", ["Hi.", "My cat purrs."]), {})

    def test_drawn_under_its_name(self):
        for picture in ("a long tube with lenses", "a telescope beside a man", "a telescope with 7 mirrors"):
            got = self.topic("Why is a telescope round?", "telescope", picture, "object", ["Hi.", "Telescopes are for science."])
            self.assertEqual(got, {1: {"kind": "icon", "word": "Telescopes", "where": "auto", "subject": "a telescope"}}, picture)


class CountingOutLoud(unittest.TestCase):
    def number(self, value, word, line):
        return clean({"kind": "number", "word": word, "value": value, "count": True}, line)

    def test_it_counts_along(self):
        self.assertEqual(self.number(1, "one", "One\u2026 two\u2026 three\u2026 tap, tap, tap, nya!"),
                         {"kind": "number", "word": "one", "where": "auto", "value": 3, "aloud": True})
        self.assertEqual(self.number(3, "3", "3, 2, 1, go!")["value"], 1)
        self.assertIsNone(visuals.aloud("3,2,1, go!"))                             # one word: nobody knows when each is said
        for line in ("It takes 2 or 3 days.", "In 2018, 2019, 2020 it snowed.", "One, two.", "Three cats, two dogs and one bird.",
                     "It rose 1.5, 2.5, 3.5 degrees.", "$3, $4, $5!", "5%, 6%, 7%.", ""):
            self.assertIsNone(visuals.aloud(line), line)

    def shots(self, visual=None):
        return [{"line": "One\u2026 two\u2026", "duration": 2.0, "lead": 0.3, "talk": 1.5, "word_t": [0, 1.0], "beat_group": 1,
                 "visual": visual or visuals.aloud("One\u2026 two\u2026 three\u2026 tap, nya!")},
                {"line": "three\u2026 tap, nya!", "duration": 2.0, "lead": 0, "talk": 1.5, "word_t": [0.2, 0.8, 1.2], "beat_group": 1}]

    def test_each_number_comes_as_it_is_said(self):
        for old in (None, {"kind": "number", "word": "one", "where": "float", "value": 1, "count": True, "side": "left"}):     # (a video from before)
            shots = self.shots(old)
            visuals.set_times(shots)
            for s in shots:
                self.assertEqual(s["visual_on"]["at"], [[0.0, 1], [1.0, 2], [1.9, 3]])
            times = [t for t, _ in shots[0]["visual_on"]["at"]]
            self.assertEqual([blender_visuals.said_at(age, times) for age in (-1, 0, 0.99, 1.0, 1.89, 1.9, 9)], [0, 0, 0, 1, 1, 2, 2])
            self.assertEqual(shots[0]["visual_on"].get("side"), "left" if old else None)
            self.assertNotIn("at", shots[0]["visual"])                              # (the video's file stays as it was)

    def test_dashes_between_the_numbers(self):
        self.assertEqual(visuals._count_words("One \u2014 two \u2014 three!"), [(0, 1), (2, 2), (4, 3)])

    def test_it_waits_for_the_count(self):
        line = "No one knows. One, two, three!"
        shots = [{"line": line, "duration": 4.0, "lead": 0, "talk": 3.0, "word_t": [0, 0.3, 0.6, 1.5, 2.0, 2.5], "visual": visuals.aloud(line)}]
        visuals.set_times(shots)
        self.assertEqual((shots[0]["visual_on"]["t0"], shots[0]["visual_on"]["at"]), (1.5, [[0.0, 1], [0.5, 2], [1.0, 3]]))

    def test_a_number_set_by_hand_stays(self):
        mine = {"kind": "number", "word": "three", "where": "auto", "value": 3, "aloud": False}
        shots = self.shots(mine)
        visuals.set_times(shots)
        on = next(s["visual_on"] for s in shots if "visual_on" in s)
        self.assertEqual((on["value"], "at" in on), (3, False))

    def test_behind_the_title_it_starts_where_she_is(self):
        shots = self.shots()
        visuals.set_times(shots, title=(0, 1.5))
        times = [t for t, _ in shots[0]["visual_on"]["at"]]
        self.assertEqual(blender_visuals.said_at(0, times), 1)

    def test_a_changed_line_shows_nothing(self):
        shots, said = self.shots(), []
        shots[1]["line"] = "knocks, nya!"
        shots[1]["word_t"] = [0.2, 0.8]
        visuals.set_times(shots, log=said.append)
        self.assertFalse(any("visual_on" in s for s in shots))
        self.assertIn("nobody counts", said[0])

    def test_a_countdown_has_room_for_its_longest_number(self):
        line = "Ten, nine, eight, go!"
        shots = [{"line": line, "duration": 3.0, "lead": 0, "talk": 2.0, "word_t": [0, 0.5, 1, 1.5], "visual": visuals.aloud(line)}]
        visuals.set_times(shots)
        self.assertEqual((shots[0]["visual_on"]["value"], [n for _, n in shots[0]["visual_on"]["at"]]), (10, [10, 9, 8]))

    def test_it_is_chosen_without_the_ai(self):
        shots = [{"line": "I knock back."}, {"line": "One, two, three!"}]
        for answer in ({}, {"2": {"kind": "icon", "word": "three", "subject": "a door"}}):
            with mock.patch.object(visuals.llm, "chat_json", return_value=answer):
                self.assertTrue(visuals.choose([dict(s) for s in shots], ollama={"url": "u", "model": "m"}, log=lambda *a: None)[1]["aloud"])

    def test_other_numbers_stay(self):
        for value, word, line in ((4, "four", "But the house answered with four taps."), (2, "2", "It takes 2 or 3 days."),
                                  (3, "three", "Three cats, two dogs and one bird live here."),
                                  (12, "12", "One, two, three, and then 12 cats came in."),
                                  (2023, "2023", "2021, 2022, 2023 were the hottest years.")):
            self.assertEqual(self.number(value, word, line)["value"], value, line)


class RaisedDigits(unittest.TestCase):
    def test_a_raised_digit_is_no_number(self):
        """"10\u2076" in the Wikipedia article about toasters stopped the whole script (2027-01-01)."""
        for text, want in (("10\u2076 toasters a year", set()), ("about \u2076 units", set()), ("1.5 \u00d7 10\u2076 and 12 slices", {12.0}), ("x\u00b2 and 7", {7.0})):
            self.assertEqual({n for n in visuals.spoken_numbers(text)} - {1.5}, want, text)


if __name__ == "__main__":
    unittest.main()
