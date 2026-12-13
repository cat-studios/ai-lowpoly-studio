"""Generic people (the studio body playing a cast person): each gets a gender from their words, else a fixed coin toss,
and their clothes, hair and voice all follow it (the user, 2026-12-14: they all sounded alike, many looked feminine).
python -m unittest discover tests"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import actors as A  # noqa: E402
import run_episode as R  # noqa: E402

NAMES = ["neighbour", "shopkeeper", "stranger", "guard", "teacher", "tourist", "fan", "judge", "pilot", "baker",
         "farmer", "chef_assistant", "mailman", "beach_dude", "mom", "grandma", "dad"]


def person(who, looks=""):
    look, _ = R.person_look(who, {"looks": looks})
    return look, A.role_voice(who, looks, None, look)


class GenericPeople(unittest.TestCase):
    def test_clothes_hair_and_voice_agree(self):
        for who in NAMES:
            look, voice = person(who)
            male = voice["name"] in A.ROLE_VOICES["male"] + A.ROLE_VOICES["old_male"]
            self.assertEqual("pants" in look, male, who)
            self.assertEqual(look.get("hair_style") == "short", male, who)

    def test_words_win(self):
        self.assertNotIn("pants", person("mom")[0])
        self.assertIn("pants", person("beach_dude")[0])
        self.assertIn(person("grandma")[1]["name"], A.ROLE_VOICES["old_female"])

    def test_they_sound_different_and_stay_the_same(self):
        voices = {tuple(sorted(person(w)[1].items())) for w in NAMES}
        self.assertGreater(len(voices), len(NAMES) * 0.8)
        self.assertEqual(person("neighbour"), person("neighbour"))

    def test_both_genders_turn_up(self):
        males = sum("pants" in person(w)[0] for w in NAMES[:12])
        self.assertTrue(2 <= males <= 10)

    def test_imported_and_own_voices_are_left_alone(self):
        own = {"engine": "edge", "name": "en-GB-SoniaNeural", "rate": "+0%", "pitch": "+0Hz"}
        self.assertEqual(A.role_voice("neighbour", "", own, {}), own)
        self.assertEqual(A.role_voice("construction_worker", "", A.ACTOR_VOICE), A.ACTOR_VOICE)   # no look: not guessed


if __name__ == "__main__":
    unittest.main()
