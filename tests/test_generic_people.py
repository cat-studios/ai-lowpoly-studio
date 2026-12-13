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

    def test_man_and_woman_inside_a_word(self):
        self.assertEqual(A.person_gender("mailman"), "male")
        self.assertEqual(A.person_gender("policewoman"), "female")
        self.assertEqual(A.side_character("fireman")["id"], A.GENERIC_MALE)
        self.assertEqual(A.person_gender("human"), A.person_gender("human"))   # not a man's word: the coin toss

    def test_both_genders_turn_up(self):
        males = sum("pants" in person(w)[0] for w in NAMES[:12])
        self.assertTrue(2 <= males <= 10)

    def test_imported_and_own_voices_are_left_alone(self):
        own = {"engine": "edge", "name": "en-GB-SoniaNeural", "rate": "+0%", "pitch": "+0Hz"}
        self.assertEqual(A.role_voice("neighbour", "", own, {}), own)
        self.assertEqual(A.role_voice("construction_worker", "", A.ACTOR_VOICE), A.ACTOR_VOICE)   # no look: not guessed


class ModelsOnlyForTheirRole(unittest.TestCase):
    """Your models (Assets -> Actors) play only people their role is about; everyone else is a generic actor."""
    ACTORS = [{"id": "harry", "name": "Harry", "role": "Construction", "kind": "imported"},
              {"id": "paul", "name": "Paul", "role": "business, man, suit", "kind": "imported"},
              {"id": "mathew", "name": "Mathew", "role": "beach, surfer", "kind": "imported"}]

    def pick(self, who):
        from unittest import mock
        with mock.patch.object(A, "all_actors", return_value=self.ACTORS):
            return (A.pick(who) or {}).get("id")

    def test_role_and_its_other_words(self):
        self.assertEqual(self.pick("construction_worker"), "harry")
        self.assertEqual(self.pick("builder"), "harry")
        self.assertEqual(self.pick("business_man"), "paul")
        self.assertEqual(self.pick("sailor"), "mathew")

    def test_plain_people_words_are_not_enough(self):
        for who in ("old_man", "worker", "guy", "stranger", "factory_worker", "beach_towel"):
            self.assertIsNone(self.pick(who), who)


if __name__ == "__main__":
    unittest.main()
