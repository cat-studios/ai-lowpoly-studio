"""Adult videos and the duo vibe kind (2026-12-03): the writer's audience, bleeps, smoking / drinks in her hand,
cheek kisses, pattern sets, gradient captions, the end montage, the HD look.  python -m unittest discover tests"""
import random
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import autodirect  # noqa: E402
import ideas  # noqa: E402
import llm  # noqa: E402
import opart_set  # noqa: E402
import randomvid  # noqa: E402
import run_episode as R  # noqa: E402
import settings as S  # noqa: E402
import templates  # noqa: E402


class Audience(unittest.TestCase):
    def test_the_writer_writes_for_adults(self):
        sys_prompt = llm.writer_system("Why do we get hangovers?")
        self.assertIn(llm.AUDIENCE_RULE, sys_prompt)
        self.assertNotIn("family-friendly", sys_prompt)
        self.assertIn("innuendo", llm.AUDIENCE_RULE)

    def test_ideas_are_for_adults_too(self):
        self.assertNotIn("family-friendly", ideas.PICK)
        self.assertIn("duo_vibe", ideas.TEMPLATE_IDS)


class Bleep(unittest.TestCase):
    def test_swear_words_found_and_starred(self):
        self.assertEqual(R.swear_at("Well, fuck. That's some bullshit, damn it."), [1, 4])
        self.assertEqual(R.censor("Oh shit, you ASSHOLE!"), "Oh s***, you A******!")
        self.assertEqual(R.censor("Assess the class, Dickens."), "Assess the class, Dickens.")

    def test_spans_cover_each_swear_word(self):
        with tempfile.TemporaryDirectory() as d:
            wav = Path(d) / "x.wav"          # no word times: spread by word length
            spans = R.bleep_spans("oh fuck that hurt", wav, 2.0)
        self.assertEqual(len(spans), 1)
        a, b = spans[0]
        self.assertTrue(0.1 < a < 0.8 and 0.15 <= b - a <= 0.8)

    def test_off_by_default(self):
        self.assertIs(S.DEFAULTS["audio"]["bleep"], False)


class Vices(unittest.TestCase):
    def test_a_cigarette_in_her_hand_with_smoke(self):
        r = autodirect.direct("Okay, real talk. I need a cigarette.\nSmoking is my cardio.\nAnyway, hi.", "cafe")
        sh = r["shots"]
        self.assertIn("cigarette", r["cast"])
        self.assertTrue(r["cast"]["cigarette"]["held"])
        self.assertEqual(sh[0]["events"][0], {"who": "cigarette", "do": "hold"})
        self.assertIn("smoke", sh[0]["particles"])
        self.assertIn("smoke", sh[1]["particles"])
        self.assertNotIn("events", sh[1])                   # still in her hand: no second hold
        self.assertIn({"who": "cigarette", "do": "vanish"}, sh[2]["events"])

    def test_drinks_and_what_is_not_one(self):
        from direct_story import vice_of
        self.assertEqual(vice_of("One martini, please")[0], "cocktail")
        self.assertEqual(vice_of("Grab me a beer")[0], "beer")
        self.assertEqual(vice_of("I vape now")[0], "vape")
        self.assertEqual(vice_of("The smoke alarm went off")[0], None)
        self.assertEqual(vice_of("Drink water, stay pretty")[0], None)

    def test_built_props(self):
        self.assertEqual(R.vice_kind("beer_bottle"), "beer")
        self.assertEqual(R.vice_kind("cigarette"), "cigarette")
        self.assertIsNone(R.vice_kind("teapot"))
        d = R.vice_def("cigarette", "cigarette")
        self.assertTrue(0.15 <= d["height"] <= 0.25)
        self.assertTrue(any(p.get("glow") for p in d["parts"]))       # the lit tip
        for p in d["parts"]:                                          # middles, inside the height
            self.assertLessEqual(p["pos"][2] + p["size"][2] / 2, d["height"] + 1e-6)


class Kiss(unittest.TestCase):
    def test_cheek_kiss_with_a_co_star_and_alone(self):
        sh = autodirect.direct("Twin: Come here, you.\nGive me a kiss on the cheek.", "cafe",
                               speakers={"twin": "twin"})["shots"]
        self.assertEqual(sh[1]["action"], "hug")
        self.assertEqual(sh[1]["hug"], "twin")
        self.assertEqual(sh[1]["expression"], "blush")
        self.assertEqual(sh[1]["emote"], "heart")
        alone = autodirect.direct("Hi.\nI'll blow you a kiss.", "cafe")["shots"]
        self.assertEqual(alone[1]["action"], "blow_kiss")


class Patterns(unittest.TestCase):
    def test_recipe_and_words(self):
        r = opart_set.recipe("Test", "rings", "candy", change_every=3, seed=7)
        self.assertEqual(r["theme"], "opart")
        self.assertEqual(r["pattern"]["kinds"][0], "rings")
        self.assertEqual(len(set(r["pattern"]["kinds"])), 3)
        self.assertEqual(r["pattern"]["colors"], opart_set.PALETTES["candy"])
        self.assertTrue(opart_set.wants_pattern("a trippy swirling op-art pattern void"))
        self.assertFalse(opart_set.wants_pattern("a cozy cafe"))

    def test_save_never_overwrites(self):
        with tempfile.TemporaryDirectory() as d:
            r = opart_set.recipe("Same", seed=5)
            a = opart_set.save(dict(r), d)
            b = opart_set.save(dict(r), d)
        self.assertNotEqual(a, b)

    def test_bracket_word(self):
        sh = autodirect.direct("[pattern: rings] The floor is breathing.\nOkay.", "cafe")["shots"]
        self.assertEqual(sh[0].get("pattern"), "rings")

    def test_pattern_per_shot(self):
        sys.modules.setdefault("bpy", type(sys)("bpy"))     # blender_opart imports bpy at the top
        import blender_opart as BO
        shots = [{"line": "a"}, {"line": "b"}, {"line": "c", "pattern": "checker"}, {"line": "d"}, {"line": "e"}]
        got = BO.kinds_per_shot(shots, {"kinds": ["swirl", "rings"], "change_every": 1})
        self.assertEqual(got, ["swirl", "rings", "checker", "checker", "checker"])
        got = BO.kinds_per_shot([{"line": "a"}, {"line": "b"}, {"line": "c"}], {"kinds": ["swirl", "rings"],
                                                                               "change_every": 2})
        self.assertEqual(got, ["swirl", "swirl", "rings"])


class Captions(unittest.TestCase):
    def test_gradient_letters(self):
        t = R.gradient_text("Hi you", ["#000000", "#ffffff"])
        self.assertTrue(t.startswith("{\\c&H000000&}H"))
        self.assertIn("{\\c&HFFFFFF&}u", t)
        self.assertEqual(t.count("\\c"), 5)                  # spaces get no colour
        self.assertIn("gradient", R.CAPTION_STYLES)


class DuoVibe(unittest.TestCase):
    def test_template(self):
        t = templates.TEMPLATES["duo_vibe"]
        self.assertEqual(t["caption_style"], "gradient")
        self.assertTrue(opart_set.wants_pattern(t["place"]))
        self.assertTrue(templates.pacing("duo_vibe", beats_on=False).get("montage_end"))
        it = randomvid.item(random.Random(1), template_ids=["duo_vibe"])
        self.assertNotEqual(it["template"], "duo_vibe")        # needs a co-star

    def test_moves_and_montage(self):
        sc = "Why are you staring?\nTwin: Your hair is melting.\nDeal. Cheers to bad ideas tonight!"
        sh = autodirect.direct(sc, "cafe", speakers={"twin": "twin"}, **templates.pacing("duo_vibe"))["shots"]
        last = [s for s in sh if s.get("beat_group") == sh[-1].get("beat_group")]
        self.assertGreaterEqual(len(last), 5)                 # one shot per word
        self.assertEqual(len({s["camera"] for s in last}), len(last))
        self.assertTrue(all(s.get("flash") for s in last[1:]))
        self.assertTrue(all(s.get("camera") in ("medium", "wide") for s in sh if s.get("both")))
        self.assertTrue(any(s.get("action") == "dance" for s in sh))


class FromTheFirstTest(unittest.TestCase):
    """Production test (2026-12-03): an album's sales figures, a co-star who never spoke, barrels and drawers popping
    in, a sound on every shot, the pair far apart, 549000."""

    def test_made_up_kinds_skip_wikipedia(self):
        self.assertFalse(templates.wants_facts("duo_vibe"))
        self.assertFalse(templates.wants_facts("mini_story"))
        self.assertTrue(templates.wants_facts("quick_facts"))
        self.assertTrue(templates.wants_facts(""))
        self.assertTrue(set(templates.MADE_UP) <= set(templates.TEMPLATES))

    def test_the_plan_shares_the_lines(self):
        import llm_writer
        seen = {}

        def fake(url, model, system, user, temperature):
            seen["system"] = system
            return {"answer": "x", "beats": ["Lavender: a", "Puppygirl: b", "Lavender: c", "Puppygirl: d"]}
        old = llm.chat_json
        llm.chat_json = fake
        try:
            plan = llm_writer.plan_script("u", "m", "Us when", {"name": "Lavender"}, 4, "chill",
                                          others=[{"name": "Puppygirl"}])
        finally:
            llm.chat_json = old
        self.assertIn("Puppygirl", seen["system"])
        self.assertNotIn("one animated character", seen["system"])
        self.assertEqual(len(plan["beats"]), 4)

    def test_no_demo_objects_and_few_sounds(self):
        sc = "The dark one came after the album.\nTwin: It was in a drawer, babe.\nKaboom, we're done here, cheers!"
        r = autodirect.direct(sc, "cafe", speakers={"twin": "twin"}, **templates.pacing("duo_vibe"))
        self.assertFalse(any(c.get("demo") for c in r["cast"].values()))
        sh = r["shots"]
        self.assertTrue(all(s.get("pair") for s in sh))
        self.assertTrue(all(s.get("sfx") in ("", "explosion", "boom") or not s.get("flash") for s in sh))
        self.assertTrue(all(s["sfx"] == "" for s in sh if s.get("flash")))      # montage words: silent
        self.assertTrue(any(s.get("sfx") for s in sh))                           # "Kaboom" keeps its sound

    def test_numbers_keep_their_commas(self):
        self.assertEqual(R.cap_word("549,000"), "549,000")
        self.assertEqual(R.cap_word("sold,"), "sold")


class HdLook(unittest.TestCase):
    def test_preset(self):
        p = S.LOOK_PRESETS["HD Anime"]
        self.assertEqual(p["hd_res"], [540, 960])
        self.assertGreater(p["samples"], 1)


if __name__ == "__main__":
    unittest.main()
