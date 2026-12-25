"""Pictures on cue: which sentence gets one and when it shows (pipeline/visuals.py).  python -m unittest discover tests"""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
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
        self.assertTrue(ok("heart", "My heart-shaped box"))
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


class CountingOutLoud(unittest.TestCase):
    def number(self, value, word, line):
        return clean({"kind": "number", "word": word, "value": value, "count": True}, line)

    def test_no_number_picture_for_counting(self):
        self.assertIsNone(self.number(1, "one", "One\u2026 two\u2026 three\u2026 tap, tap, tap, nya!"))
        self.assertIsNone(self.number(3, "3", "3, 2, 1, go!"))

    def test_other_numbers_stay(self):
        for value, word, line in ((4, "four", "But the house answered with four taps."), (2, "2", "It takes 2 or 3 days."),
                                  (3, "three", "Three cats, two dogs and one bird live here."),
                                  (12, "12", "One, two, three, and then 12 cats came in."),
                                  (2023, "2023", "2021, 2022, 2023 were the hottest years.")):
            self.assertEqual(self.number(value, word, line)["value"], value, line)


if __name__ == "__main__":
    unittest.main()
