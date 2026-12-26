"""Fewer, better things per video and sitting / lying on real furniture (production review, 2026-12-06).
python -m unittest discover tests"""
import ast
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
import direct_lines  # noqa: E402
import direct_story  # noqa: E402
import run_episode  # noqa: E402
import visual_plan as V  # noqa: E402


class ThingNames(unittest.TestCase):
    def test_what_happens_to_it_is_not_its_name(self):
        self.assertEqual(V.thing_name("snowflake flickers off"), "snowflake")
        self.assertEqual(V.thing_name("the snowflake melts"), "snowflake")
        self.assertEqual(V.thing_name("snowflakes glow softly"), "snowflakes")
        self.assertEqual(V.thing_name("controller with five"), "controller")
        self.assertEqual(V.thing_name("a bed with a speaker"), "bed_with_speaker")
        self.assertEqual(V.key_of("bed_with_speaker"), "bed")             # matched as a bed (was a speaker)
        self.assertEqual(V.key_of("globe_with_moon"), "globe")            # (was the moon)
        import propwords
        self.assertEqual(propwords.head("globe with moon"), "globe")

    def test_size_words_alone_are_nothing(self):
        self.assertEqual(V.thing_name("tiny"), "")
        self.assertEqual(V.thing_name("something small"), "")

    def test_junk(self):
        for n in ("tiny", "meter_stress_9", "counter_reads_6", "five_tools", "bag_contents", "keep", "dot",
                  "grimy_pub", "model"):
            self.assertTrue(V.is_junk(n), n)
        for n in ("snowflake", "rubber_duck", "lemon", "globe", "volcano", "firefly_jar"):
            self.assertFalse(V.is_junk(n), n)
        self.assertFalse(V.is_junk("hole", "What happens if you fall into a black hole?"))   # the title's thing

    def test_same_thing(self):
        self.assertEqual(V.key_of("snowflakes_glow_softly"), V.key_of("snowflake_melts"))
        self.assertEqual(V.key_of("nose_snowflake"), "snowflake")

    def test_a_bed_with_wheels_is_not_the_sets_bed(self):
        self.assertTrue(V.is_furniture("bed"))
        self.assertFalse(V.is_furniture("bed_with_wheels"))


def appear(who, **kw):
    return {"who": who, "do": "appear", "kind": "thing", **kw}


class LimitThings(unittest.TestCase):
    def test_keeps_three_real_different_things(self):
        names = ["snowflake", "snowflake_flickers_off", "counter_reads_6", "tiny", "moon", "lemon", "rubber_duck",
                 "globe", "volcano"]
        shots = [{"line": f"look, the {n.replace('_', ' ')}", "events": [appear(n)]} for i, n in enumerate(names)]
        shots[4]["action"], shots[4]["at"] = "point", "moon"
        cast = {n: {"type": "thing", "looks": n} for n in names}
        cast["mom"] = {"type": "person"}
        drop = dict(direct_story.limit_things(shots, cast))
        self.assertEqual([w for w in cast if w != "mom"], ["snowflake", "moon", "lemon"])   # 3 a video (2026-12-07)
        self.assertIn("same thing", drop["snowflake_flickers_off"])
        self.assertIn("says nothing", drop["tiny"])
        self.assertIn("already", drop["globe"])
        self.assertIn("already", drop["rubber_duck"])
        self.assertFalse(any(e["who"] in drop for s in shots for e in s.get("events") or []))
        self.assertEqual(shots[4]["action"], "point")                   # the kept moon is still pointed at

    def test_balloons_signs_and_drinks_stay(self):
        shots = [{"events": [{"who": w, "do": "hold"}]} for w in ("balloons", "beer", "tiny")]
        cast = {"balloons": {"type": "thing", "held": True}, "beer": {"type": "thing", "held": True, "vice": "drink"},
                "tiny": {"type": "thing", "held": True}}
        direct_story.limit_things(shots, cast)
        self.assertEqual(set(cast), {"balloons", "beer"})


class Sitting(unittest.TestCase):
    def test_tired_and_rest_are_not_sitting(self):
        self.assertIsNone(direct_lines.action_of("I spent the rest of the day there"))
        self.assertNotEqual(direct_lines.action_of("I'm so tired."), "sit")
        self.assertEqual(direct_lines.action_of("Let me sit down"), "sit")

    def run_on(self, furniture, shots, couch_ok=True):
        ep = {"set": "s1", "shots": shots}
        with mock.patch.object(run_episode, "set_furniture", side_effect=lambda sid: furniture.get(sid, set())), \
                mock.patch.object(run_episode, "set_exists", return_value=couch_ok), \
                mock.patch.object(run_episode, "embed_set"):
            run_episode.furniture_poses(ep, log=lambda *a: None)
        return ep

    def test_on_the_sets_furniture_or_standing(self):
        shots = [{"line": "Let me sit", "action": "sit", "beat_group": 0},
                 {"line": "Time to sleep", "action": "lie_down", "beat_group": 1},
                 {"line": "lying on the grass", "action": "lie_down", "beat_group": 2, "set": "s2"},
                 {"line": "sit down", "action": "sit", "beat_group": 3, "set": "s2"}]
        self.run_on({"s1": {"office", "chair", "bed"}, "s2": set()}, shots)
        self.assertEqual((shots[0]["action"], shots[0]["on"]), ("sit", "chair"))
        self.assertEqual((shots[1]["action"], shots[1]["on"]), ("lie_down", "bed"))
        self.assertEqual(shots[2]["action"], "lie_down")                # the line asks for the floor
        self.assertNotIn("on", shots[2])
        self.assertEqual(shots[3]["action"], "idle")                    # nothing to sit on: she stands

    def test_a_work_bench_is_no_seat(self):
        import stock_props
        seats = {k for k in stock_props.STOCK if set(run_episode.SIT_FURNITURE) & set(k.split("_")) and not run_episode.NOT_SEAT & set(k.split("_"))}
        self.assertFalse(seats & {"lab_bench", "judge_bench", "greenhouse_bench"})
        self.assertLessEqual({"entry_bench", "office_chair", "bar_stool", "armchair", "couch", "hospital_bed"}, seats)
        self.assertNotIn("bench", run_episode.set_furniture("r_lab"))
        src = (Path(run_episode.__file__).parent / "blender_build.py").read_text(encoding="utf-8")
        self.assertEqual(ast.literal_eval(re.search(r"^NOT_SEAT = (\{.*?\})", src, re.M | re.S)[1]), run_episode.NOT_SEAT)

    def test_couch_date_without_a_sofa_moves(self):
        shots = [{"line": "hi", "seat": "sofa", "beat_group": 0}, {"line": "tea", "set": "s2", "beat_group": 1}]
        ep = self.run_on({"s1": {"shelf"}, "s2": set()}, shots)
        self.assertEqual(shots[0]["set"], run_episode.COUCH_SET)
        self.assertEqual(ep["set"], run_episode.COUCH_SET)
        self.assertEqual(shots[1]["set"], "s2")

    def test_pet_beds_are_not_hers(self):
        with mock.patch.object(run_episode, "embed_set",
                               side_effect=lambda sub: sub.update(set_recipe={"props": [{"kind": "st_cat_bed__pink"},
                                                                                        {"kind": "st_office_chair"}]})):
            f = run_episode.set_furniture("x")
        self.assertNotIn("bed", f)
        self.assertIn("chair", f)


if __name__ == "__main__":
    unittest.main()


class FranchiseThings(unittest.TestCase):
    def test_franchise_things_are_never_built(self):
        import propwords
        for k in ("pikachu", "minecraft_creeper", "Hogwarts castle"):
            self.assertTrue(propwords.not_a_thing(k), k)
        for k in ("pickaxe", "castle", "sonic screwdriver"):
            self.assertFalse(propwords.not_a_thing(k), k)


class RealThingsOnly(unittest.TestCase):
    def test_only_real_things_get_a_model(self):
        import tempfile
        import propgen
        with tempfile.TemporaryDirectory() as tmp, \
                mock.patch.object(propgen, "REAL_CACHE", Path(tmp) / "real.json"), \
                mock.patch("llm.chat_json", side_effect=lambda *a, **k: {"real": "console" in a[3]}) as cj:
            o = {"url": "x", "model": "m"}
            self.assertFalse(propgen.is_real("pikachu", "", o))            # a franchise: no AI needed
            self.assertEqual(cj.call_count, 0)
            self.assertFalse(propgen.is_real("pokemon_platinum_game", "", o))   # a franchise word too
            self.assertTrue(propgen.is_real("game_console", "", o))
            self.assertTrue(propgen.is_real("game_console", "", o))         # cached
            self.assertEqual(cj.call_count, 1)
            self.assertFalse(propgen.is_real("the_meaning_of_life", "", o))  # the AI says no
            self.assertTrue(propgen.is_real("idea", "", None))             # no AI: shown as before
            d = propgen.design("pokemon_platinum_game", "", ollama=o, save=False, use_imported=False)
            self.assertTrue(d.get("nothing"))


class NamedThingsOnly(unittest.TestCase):
    def test_a_planned_thing_its_line_never_names_stays_off(self):
        self.assertTrue(direct_story.named_in("game_console", "my old consoles"))
        self.assertTrue(direct_story.named_in("mail_van", "the van!"))
        self.assertFalse(direct_story.named_in("game_console", "Pikachu lives in a game"))
        shots = [{"line": "Pikachu is the cutest", "beat_group": 0, "events": [appear("game_console")]},
                 {"line": "and the fridge hums", "beat_group": 1, "events": [appear("fridge")]},
                 {"line": "watch out", "beat_group": 2, "events": [{"who": "lamp", "do": "enter"}]}]
        cast = {w: {"type": "thing", "looks": w} for w in ("game_console", "fridge", "lamp")}
        drop = dict(direct_story.limit_things(shots, cast))
        self.assertIn("doesn't name", drop["game_console"])
        self.assertEqual(sorted(cast), ["fridge", "lamp"])        # the script's own "+lamp enter" stays

    def test_the_next_line_may_name_it(self):
        shots = [{"line": "Wait for it", "beat_group": 0, "events": [appear("piano")]},
                 {"line": "a whole piano", "beat_group": 1}]
        cast = {"piano": {"type": "thing", "looks": "piano"}}
        self.assertEqual(direct_story.limit_things(shots, cast), [])

    def test_the_ai_cast_step_brings_on_only_named_things(self):
        import direct_places
        res = {"shots": [{"line": "Pikachu is the cutest", "beat_group": 0}, {"line": "my toaster agrees", "beat_group": 1}],
               "cast": {}}
        plan = {"cast": {"console": {"type": "thing"}, "toaster": {"type": "thing"}},
                "events": [{"line": 0, "who": "console", "do": "appear"}, {"line": 1, "who": "toaster", "do": "appear"}]}
        out = direct_places.add_cast_plan(res, plan)
        self.assertEqual(sorted(out["cast"]), ["toaster"])
