"""2026-11-28 review of the overnight videos: the writer's prompt (only the tools a video needs), the cleanup of its
slips, titles that keep their idea, and overlay kinds switched on/off (the "BOSS: ME" corner tag is off).
python -m unittest discover tests"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import batch  # noqa: E402
import llm  # noqa: E402
import run_episode as R  # noqa: E402
import templates  # noqa: E402

CHAR = {"id": "catgirl", "name": "Lavender"}


class Prompt(unittest.TestCase):
    def test_only_what_the_video_needs(self):
        p = llm.writer_system("What happens when your fur gets wet?", "funny", "", "stay", False, [], "question")
        for word in ("float_up", "ghost after the verb", "meter:", "[@ ", "cameras:", "sunset"):
            self.assertNotIn(word, p)
        self.assertIn("Every single line is about the title", p)
        p = llm.writer_system("What if your past self haunted you at night?", "eerie", "", "auto", False, [], "number")
        self.assertIn("ghost", p)
        self.assertIn("night", p)

    def test_no_corner_tag(self):
        self.assertNotIn("[tag:", templates.get("gadget_story")["script"])
        p = llm.writer_system("What if you built a gadget?", "funny", templates.get("gadget_story")["script"])
        self.assertIn("[label:", p)
        self.assertNotIn("[tag:", p)


class Tidy(unittest.TestCase):
    def test_production_slips(self):
        lines = ["[closet, excited] And you can sleep in the dark nya!",
                 "[hight, float_up] Oh no, I'm floating away!",
                 "[macro, sweat_drip] Why does he look more stressed than me?",
                 "[fanum tax: Lavender 20] OHIO! The sun just ate it all!",
                 "[closeup, surprised] +captain crash_in hot! The driver yelled at me!",
                 "[+pigeon float_up, smug] He knows my favorite snack!\" the smug pigeon claims.",
                 "[mid, excited] Lavender zooms over to the nurse's station!",
                 "[day, +lamp_crash_in]",
                 "Huss,\" my lava hair is starting to melt!",
                 "+scientist bow: You look great now!",
                 "[cutaway: the thing, wide] A SPARKY BEE!",
                 "[do:point] Clouds are mostly water.",
                 "[closerup, smug twist] Oh no... wait for it... do:facepalm!"]
        out, bad = llm.tidy_writer_lines(lines, CHAR)
        text = "\n".join(out)
        self.assertTrue(out[0].startswith("[closeup, happy]"))
        self.assertTrue(out[1].startswith("[high, float_up]"))
        self.assertNotIn("sweat_drip", text)
        self.assertNotIn("fanum", text)
        self.assertNotIn("crash_in hot", text)
        self.assertIn("+captain crash_in", text)
        self.assertNotIn("claims", text)
        self.assertNotIn("zooms over", text)
        self.assertIn("[+lamp crash_in] Huss, my lava hair", text)        # the empty line's cast moves on
        self.assertIn("[+scientist bow] Scientist: You look great now!", text)
        self.assertNotIn("cutaway: the thing", text)
        self.assertIn("[point] Clouds", text)
        self.assertNotIn("do:facepalm", text)
        self.assertGreater(bad, 8)

    def test_production_slips_round_2(self):
        # from the 12 videos of 2026-11-28 evening
        out, _ = llm.tidy_writer_lines([
            "[+Globber enters holding his first invention proudly, label: Octo-Spin 1000] Look at my arm spinner!",
            "[+ghost appear ghost Lavender I was freezing to death nya] Number 4: Giant animals roamed!",
            "[sunset] Here comes +robot_hiccup to help me out.",
            "Lavender spins I'd pick the calm one to actually bowl!",
            "[smug] Lavender found a perfect straight line!",
            "+Cloud-O-Matic appears holding up its sign [label: Cloud-O-Matic].",
            "The machine breathes in air and chugs away!",
            "+Ghost appear ghost [sad] Why is it so cold in here?"], CHAR)
        self.assertEqual(out[0], "[+globber enter, label: Octo-Spin 1000] Look at my arm spinner!")
        self.assertEqual(out[1], "[+ghost appear ghost] Number 4: Giant animals roamed!")
        self.assertEqual(out[2], "[sunset, +robot_hiccup enter] Here comes robot hiccup to help me out.")
        self.assertEqual(out[3], "I'd pick the calm one to actually bowl!")
        self.assertTrue(out[4].startswith("[+cloud_o_matic appear, label: Cloud-O-Matic]"))   # "found a line" gone
        self.assertIn("chugs away", out[4])
        self.assertEqual(out[5], "[+ghost appear ghost] Why is it so cold in here?")

    def test_intro_and_cut_off_lines(self):
        out, _ = llm.tidy_writer_lines(["I'm Lavender, and I finally figured out this digital mess!",
                                        "[+dehydrator enter, label: DRY-O-MATIC 5000] Dehydrator crashes in with",
                                        "[smug] I've got zero humidity... or so I thought."], CHAR)
        self.assertEqual(out[0], "I finally figured out this digital mess!")
        self.assertEqual(out[1], "[+dehydrator enter, label: DRY-O-MATIC 5000, smug] I've got zero humidity... or so I thought.")

    def test_random_topic_titles(self):
        self.assertEqual(batch.idea_title({"topic": "octopuses"}, {}), "What's so special about octopuses?")

    def test_plan_words_and_bare_place(self):
        out, _ = llm.tidy_writer_lines(["[+punchline enter] Punchline: Plants are sun-powered sugar factories!",
                                        "@ quiet park bench This happens to those who think too much."], CHAR)
        self.assertEqual(out[0], "Plants are sun-powered sugar factories!")
        self.assertEqual(out[1], "[@ quiet park bench] This happens to those who think too much.")

    def test_draft_scoring(self):
        beats = ["clouds are water droplets", "the droplets weigh a lot", "air holds them up"]
        good = ["A cloud is made of water droplets!", "Those droplets weigh a lot together.", "Warm air holds them up."]
        bad = ["Hello friends!", "Hello friends!", "My tail is fluffy."]
        self.assertGreater(llm.score_script(good, 0, "How heavy is a cloud?", beats, 3),
                           llm.score_script(bad, 0, "How heavy is a cloud?", beats, 3))

    def test_review_fixes_only_named_lines(self):
        from unittest import mock
        lines = ["[surprised] Clouds weigh tons!", "My tail is fluffy.", "Air holds them up."]
        with mock.patch.object(llm, "chat_json", return_value={"fixes": [{"n": 2, "why": "off topic",
                                                                         "line": "The drops add up to tons."}]}):
            out, n = llm.review_script("u", "m", "How heavy is a cloud?", lines)
        self.assertEqual(n, 1)
        self.assertEqual(out, ["[surprised] Clouds weigh tons!", "The drops add up to tons.", "Air holds them up."])

    def test_clean_script_untouched(self):
        lines = ["Wait... clouds weigh more than elephants?", "[surprised] A cloud holds tiny drops of water."]
        self.assertEqual(llm.tidy_writer_lines(lines, CHAR), (lines, 0))


class CastVerbs(unittest.TestCase):
    def test_other_verb_forms(self):
        import autodirect as A
        r = A.direct("[medium] Hi.\n[+mail_truck crashes_in splashing mud] Rain!\n[+mail_truck shakes] Wow.\n"
                     "[+bird flies_by] Look.\n[+bird disappears] Gone.", "park")
        got = [e["do"] for s in r["shots"] for e in s.get("events") or []]
        self.assertEqual(got, ["crash_in", "shake", "fly_by", "vanish"])


class Titles(unittest.TestCase):
    def test_on_topic(self):
        th = "Exoplanet Atmosphere - a giant hydrogen bubble floating in space"
        self.assertFalse(batch.on_topic("What happens when your fur gets wet?", th))
        self.assertTrue(batch.on_topic("What if you lived inside a hydrogen bubble?", th))
        self.assertTrue(batch.on_topic("What if you parked by the Sun?", "A spaceship too close to the Sun"))
        self.assertEqual(batch.idea_title({"topic": "Exoplanet Atmosphere", "angle": "Why is it pink?"}, {}),
                         "Why is it pink?")


class Overlays(unittest.TestCase):
    def test_kinds_switched_off(self):
        shots = [{"hud": [{"kind": "tag", "text": "BOSS: ME"}, {"kind": "meter", "name": "x", "value": 5}]}, {}]
        got = R.hud_shots(shots, {})
        self.assertEqual([h["kind"] for h in got[0]["hud"]], ["meter"])       # the tag is off by default
        got = R.hud_shots(shots, {"hud_kinds": {"tag": True, "meter": False}})
        self.assertEqual([h["kind"] for h in got[0]["hud"]], ["tag"])


if __name__ == "__main__":
    unittest.main()
