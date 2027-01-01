"""Which outfit fits a video (pipeline/outfit_pick.py): clear cases get one with its reason, unclear ones none. python -m unittest discover tests"""
import datetime
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import outfit_pick as P  # noqa: E402

CLOSET = [{"id": f"test_{n}", "words": w.split()} for n, w in {"rain": "rain", "cosy": "cosy everyday", "sleep": "sleep cosy", "party": "party", "snow": "winter", "plain": "everyday"}.items()]
SPRING = datetime.date(2026, 4, 1)


def video(*lines, set="cafe", **shot):
    return {"set": set, "shots": [{"line": x, **shot} for x in lines or ("Hello.", "Listen.", "Bye.")]}


def pick(ep, closet=CLOSET, **more):
    got = P.propose(ep, closet, today=SPRING, **more)
    return got and (got["outfit"], got["why"])


class Pick(unittest.TestCase):
    def test_clear(self):
        for name, ep, want in (
                ("weather", video(particles="rain"), ("test_rain", "It rains in this story")),
                ("several at once", video(particles=["snow", "stars"]), ("test_snow", "It's cold in this story")),
                ("a place and a line", video("So much snow.", "Listen.", "Bye.", set="r_snowy_village"), ("test_snow", "It's cold in this story")),
                ("a party", video("It's my birthday.", "Listen.", "Bye.", set="r_party"), ("test_party", "There is a party in this story")),
                ("two lines say it", video("It was raining.", "My umbrella broke.", "Bye."), ("test_rain", "It rains in this story")),
                ("a bedroom at night", video("Time to sleep.", "Listen.", "Bye.", set="r_bedroom", light="night"), ("test_sleep", "It's bedtime in this story")),
                ("not directed yet", {"script": "[@ park, rain] So.\n[rain] It pours."}, ("test_rain", "It rains in this story"))):
            with self.subTest(name):
                self.assertEqual(pick(ep), want)

    def test_unclear_is_nothing(self):
        for name, ep in (("nothing said", video()), ("one word in passing", video("It rained money.", "I bought a boat.", "Bye.")), ("night alone", video(light="night")),
                         ("empty", {}), ("no lines", {"shots": []}),
                         ("a place alone", video(set="r_snowy_village")), ("a bedroom at night", video("I am so awake.", set="r_bedroom", light="night")),
                         ("not there", video("I did not go to the party.", "There was never a party.", "The party isn't mine.", set="r_party")),
                         ("ice cream", video("I love ice cream.", "Ice cream again.", "Ice.", set="r_ice_cream_parlour")),
                         ("snow and a party", video("Snow!", "More snow.", "My party.", "A birthday."))):
            with self.subTest(name):
                self.assertIsNone(pick(ep))

    def test_a_place_counts_by_its_whole_name(self):
        work = [{"id": "test_work", "words": ["office"]}]
        lines = ("My boss is here.", "Listen.", "Bye.")
        self.assertIsNone(pick(video(*lines, set="r_post_office"), work))
        self.assertEqual(pick(video(*lines, set="r_office"), work)[0], "test_work")

    def test_a_short_shower_isnt_the_weather(self):
        ep = video(*["Something else."] * 9)
        ep["shots"][0]["particles"] = "rain"
        self.assertIsNone(pick(ep))

    def test_no_raincoat_for_rain_nobody_sees(self):
        inside = {"cafe": True, "park": False}.get                         # (a mystery has rain on every shot, in a dungeon too)
        self.assertIsNone(pick(video(particles=["rain"], set="cafe"), indoor=inside))
        self.assertEqual(pick(video(particles=["rain"], set="park"), indoor=inside)[0], "test_rain")
        self.assertEqual(pick(video(particles=["rain"], set="new:somewhere"), indoor=inside)[0], "test_rain")          # not known
        self.assertEqual(pick(video("It was raining.", "My umbrella broke.", "Bye.", set="cafe"), indoor=inside)[0], "test_rain")

    def test_beats_of_one_line_count_once(self):
        ep = video("When it", "rains the rain", "is rain", "Bye.")
        for s in ep["shots"][:3]:
            s["beat_group"] = 1
        self.assertIsNone(pick(ep))

    def test_the_season_alone_never_picks(self):
        for month in range(1, 13):
            self.assertIsNone(P.propose(video(), CLOSET, today=datetime.date(2026, month, 1)))

    def test_nothing_in_the_closet_for_it(self):
        self.assertIsNone(pick(video(particles="rain"), [{"id": "test_plain", "words": ["everyday"]}, {"id": "test_none"}]))
        self.assertIsNone(pick(video(particles="rain"), []))

    def test_two_that_fit_the_same(self):
        two = [{"id": "test_b", "words": ["rain"]}, {"id": "test_a", "words": ["rain"]}]
        self.assertEqual(pick(video(particles="rain"), two)[0], "test_a")
        self.assertEqual(pick(video(particles="rain"), two, worn="test_b")[0], "test_b")            # what they wear anyway

    def test_a_translated_video_is_read_in_english(self):
        ep = video("Lyja.", "Mano skėtis.", "Iki.")
        ep["shots"][0]["line_src"], ep["shots"][1]["line_src"] = "It's raining.", "My umbrella."
        self.assertEqual(pick(ep)[0], "test_rain")



class ForStory(unittest.TestCase):
    """A skit of auto-make's: what the story calls for, else the everyday ones in turn."""
    OUTFITS = [{"id": f"test_{n}", "words": w.split()} for n, w in
               {"a": "everyday", "b": "everyday summer", "c": "cute everyday", "costume": "jungle", "swim": "swimming", "rain": "rain", "night": "sleep"}.items()]

    def story(self, *events, place="garden", says=("Hello.", "Listen.")):
        return {"scenes": [{"place": place, "event": e, "lines": [{"who": "a", "say": x} for x in says]} for e in [*events, *["none"] * (12 - len(events))]]}

    def wear(self, story=None, worn=(), outfits=None, seed=1, **more):
        import random
        return P.for_story(story or self.story(), self.OUTFITS if outfits is None else outfits, list(worn), today=SPRING, rng=random.Random(seed), **more)

    def test_the_everyday_ones_take_turns(self):
        worn = []
        for n in range(30):
            worn.insert(0, self.wear(worn=worn, seed=n))
        self.assertEqual({x: worn.count(x) for x in worn}, {"test_a": 10, "test_b": 10, "test_c": 10})
        self.assertTrue(all(len(set(worn[n:n + 3])) == 3 for n in range(28)))

    def test_two_wet_scenes_make_a_rain_story(self):
        self.assertEqual(self.wear(self.story("rain", "rain", "snow")), "test_rain")
        self.assertNotEqual(self.wear(self.story("rain")), "test_rain")
        short = {"scenes": self.story("rain")["scenes"][:3]}                 # one of three: still one alone
        self.assertNotEqual(self.wear(short), "test_rain")
        self.assertNotEqual(self.wear(self.story("rain", "rain", place="kitchen"), indoor=lambda p: p == "kitchen"), "test_rain")
        self.assertEqual(self.wear(self.story(says=("Time to sleep.", "Good night.", "I was asleep."), place="bedroom")), "test_night")

    def test_a_word_alone_isnt_enough(self):
        """Nobody looks at this choice: what belongs to a place needs half of the skit there."""
        outfits = [*self.OUTFITS, {"id": "test_suit", "words": ["office"]}, {"id": "test_cosy", "words": ["cosy"]}, {"id": "test_party", "words": ["party"]}]
        slept, boss, couch = ("You were asleep!", "I was asleep."), ("The boss!", "My boss is here."), ("My couch.", "The blanket is mine.", "Cosy.")
        for says, place, theirs in ((slept, "bedroom", "test_night"), (boss, "office", "test_suit")):
            self.assertEqual(self.wear(self.story(says=says, place=place), outfits=outfits), theirs)
            self.assertIn(self.wear(self.story(says=says, place="living_room"), outfits=outfits), ("test_a", "test_b", "test_c"))
        self.assertIn(self.wear(self.story(says=couch, place="living_room"), outfits=outfits), ("test_a", "test_b", "test_c"))
        self.assertEqual(self.wear(self.story(says=("A party!", "The party is over."), place="living_room"), outfits=outfits), "test_party")

    def test_a_film_marathon_is_no_sport(self):
        outfits = [*self.OUTFITS, {"id": "test_sport", "words": ["sport"]}, {"id": "test_school", "words": ["school"]}]
        for says in (("A film marathon.", "Another marathon?"), ("My homework!", "The teacher.")):
            self.assertIn(self.wear(self.story(says=says, place="living_room"), outfits=outfits), ("test_a", "test_b", "test_c"))

    def test_the_title_counts_like_a_line(self):
        outfits = [*self.OUTFITS, {"id": "test_xmas", "words": ["christmas"]}]
        story = self.story("none", says=("Hello.",))
        story["scenes"][0]["lines"][0]["say"] = "Christmas wishes, everyone!"
        self.assertNotEqual(self.wear(story, outfits=outfits), "test_xmas")
        self.assertEqual(self.wear({**story, "title": "Christmas wishes"}, outfits=outfits), "test_xmas")

    def test_what_fits_equally_well_takes_turns(self):
        outfits, worn = [*self.OUTFITS, {"id": "test_rain2", "words": ["rain"]}], []
        for n in range(6):
            worn.insert(0, self.wear(self.story("rain", "rain"), worn, outfits, seed=n))
        self.assertEqual({x: worn.count(x) for x in worn}, {"test_rain": 3, "test_rain2": 3})

    def test_the_rule_of_two_scenes_is_only_for_skits(self):
        """`propose` stays as it was: two wet shots of twelve are a short shower in an episode."""
        ep = {"set": "garden", "shots": [{"line": "Hello.", "particles": "rain" if n < 2 else ""} for n in range(12)]}
        self.assertIsNone(P.propose(ep, self.OUTFITS, today=SPRING))

    def test_nothing_everyday_is_no_choice(self):
        self.assertIsNone(self.wear(outfits=[o for o in self.OUTFITS if "everyday" not in o["words"]]))
        self.assertIsNone(self.wear(outfits=[]))


if __name__ == "__main__":
    unittest.main()
