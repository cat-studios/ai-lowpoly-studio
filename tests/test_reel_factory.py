import pathlib
"""Ideas from the reel-factory guide (2026-12-08, the user picked parts 1-3): the writer plans one game with the
ending first and an over-the-top middle, a cold read before the review, people-like lines; the pace check after a
render; structural sound cues (hit, whoosh, riser, boom).
python -m unittest discover tests"""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import llm  # noqa: E402
import review  # noqa: E402
import run_episode as RE  # noqa: E402
import settings as S  # noqa: E402
import sfx  # noqa: E402
import templates  # noqa: E402


class Writer(unittest.TestCase):
    def test_game_rule_and_middle(self):
        self.assertEqual(llm.middle_beats(5), (2, 3))
        self.assertEqual(llm.middle_beats(10), (4, 6))
        r = llm.game_rule(8)
        for w in ("game", "story", "ending", "middle", "'so' and 'but'", "LAST line FIRST"):
            self.assertIn(w, r)
        self.assertIn("<a small", r)                      # a placeholder example, never a real one to copy
        self.assertIn("over-the-top middle", llm.loop_rule(8, game=True))
        self.assertNotIn("over-the-top", llm.loop_rule(8))

    def test_plan_asks_ending_before_beats_and_keeps_the_game(self):
        seen = {}
        answer = {"answer": "a", "game": "everyone treats a crumb like a crime scene", "ending": "Case closed. Nom.",
                  "story": ["The crumb appears,", "so she calls it in."], "middle": {"what": "crime tape on a crumb"},
                  "beats": ["one", "two", "three", "four", "five"], "punchline": "p"}

        def fake(url, model, system, user, *a, **k):
            seen["system"] = system
            return answer
        with mock.patch.object(llm, "chat_json", fake):
            plan = llm.plan_script("u", "m", "Who ate the cookie?", {"name": "Lavender"}, 5, "funny")
        self.assertLess(seen["system"].index('"ending"'), seen["system"].index('"beats"'))
        self.assertEqual(plan["game"], "everyone treats a crumb like a crime scene")
        self.assertEqual(plan["story"], "The crumb appears, so she calls it in.")
        self.assertEqual(plan["middle"], "crime tape on a crumb")
        with mock.patch.object(llm, "chat_json", fake):
            plain = llm.plan_script("u", "m", "Top 5 cookies", {"name": "Lavender"}, 5, "funny", game=False)
        self.assertNotIn("game", plain)
        self.assertNotIn('"game"', seen["system"])

    def test_list_kinds_have_no_game(self):
        self.assertFalse(templates.wants_game("top_five"))
        self.assertFalse(templates.wants_game("quick_facts"))
        self.assertTrue(templates.wants_game("what_if"))
        self.assertTrue(templates.wants_game(None))

    def test_stiff_lines_and_score(self):
        lines = ["I do not know where they are.", "Dunno where they went.", "Mom: You are late again.",
                 "Wait. Where's the cake?"]
        self.assertEqual(llm.stiff_lines(lines), [0, 2])
        human = ["Wait. Where's the cake?", "You checked the fridge?", "It's gone. Like, gone.", "Nope."]
        stiff = ["I do not know where the cake is.", "Did you check the fridge?", "It is not here.", "No."]
        self.assertGreater(llm.score_script(human, 0, "cake", want=4), llm.score_script(stiff, 0, "cake", want=4))

    def test_speech_rule_in_the_prompt(self):
        self.assertIn("HOW PEOPLE TALK", llm.writer_system("Why is the sky blue?"))

    def test_cold_read_and_notes(self):
        ans = {"retell": "A fridge talks.", "joke": "the fridge is needy", "lost": [3, "9", 0, "x"], "stiff": [2],
               "off": [4], "surprise": 0}
        with mock.patch.object(llm, "chat_json", lambda *a, **k: ans):
            cr = llm.cold_read("u", "m", "t", ["[happy] One.", "Two.", "Ethan: Three.", "Four."])
        self.assertEqual(cr["lost"], [3])                # out of range / junk numbers dropped
        notes = llm.cold_notes(cr, "everyone treats a crumb like a crime", stiff=[0, 1])
        self.assertIn("retold it as", notes)
        self.assertIn("the game is", notes)
        self.assertIn("got lost at line(s) 3", notes)
        self.assertIn("line(s) 1", notes)                 # code-found stiff line 1 (0-based 0); 2 is already listed
        self.assertIn("Nothing surprised them", notes)
        with mock.patch.object(llm, "chat_json", mock.Mock(side_effect=ConnectionError)):
            self.assertIsNone(llm.cold_read("u", "m", "t", ["One."]))
        self.assertEqual(llm.cold_notes(None), "")

    def test_review_is_told_the_game_and_notes(self):
        seen = {}

        def fake(url, model, system, user, *a, **k):
            seen["user"], seen["system"] = user, system
            return {"fixes": [{"n": 2, "line": "Wait. It's gone?"}]}
        with mock.patch.object(llm, "chat_json", fake):
            out, n = llm.review_script("u", "m", "t", ["One.", "I do not know."], game="G", notes="N")
        self.assertEqual((out[1], n), ("Wait. It's gone?", 1))
        self.assertIn("game (every line is a step of it): G", seen["user"])
        self.assertIn("Notes from a viewer", seen["user"])
        self.assertIn("step of the video's game", seen["system"])


def episode():
    """Five lines, the third a turn, a place change on line 4; 1 s per shot at 10 fps, 0.85 s lead on line 1."""
    shots = [{"line": "Wait, why is the fridge yelling?", "lead": 0.85, "talk": 1.6, "camera": "closeup"},
             {"line": "It wants the wrapper too.", "lead": 0.15, "talk": 1.3, "camera": "medium"},
             {"line": "But actually it just wants a friend.", "lead": 0.15, "talk": 1.7, "camera": "medium",
              "beat_group": 7},
             {"line": "and that's sweet", "lead": 0.0, "talk": 0.6, "camera": "medium", "beat_group": 7},
             {"line": "So I moved in with it.", "lead": 0.15, "talk": 1.2, "camera": "wide", "set": "park"},
             {"line": "Now we share snacks.", "lead": 0.15, "talk": 1.0, "camera": "closeup", "set": "park"}]
    timing = {"fps": 10, "shots": []}
    f0 = 1
    for s in shots:
        n = int(round((s["lead"] + s["talk"] + (0.6 if s.get("beat_group") is None or s["lead"] == 0 else 0)) * 10))
        timing["shots"].append({"f0": f0, "n": n})
        f0 += n
    return {"set": "cafe", "shots": shots}, timing


class Cues(unittest.TestCase):
    def test_new_sounds_and_settings(self):
        for slot in ("cue_open", "riser", "cue_boom"):
            self.assertIn(slot, sfx.SLOTS)
            self.assertEqual(sfx.SLOTS[slot][2], "")      # no trigger words: placed by the video's shape
        self.assertEqual(S.DEFAULTS["sfx"]["cues"], {"hook": True, "place": True, "turn": True, "punch": True})

    def test_speech_spans_join_beats(self):
        ep, tm = episode()
        sp = RE.speech_spans(ep, tm)
        self.assertEqual(len(sp), 5)
        self.assertEqual((sp[2]["k0"], sp[2]["k1"]), (2, 3))
        self.assertIn("sweet", sp[2]["text"])
        self.assertAlmostEqual(sp[0]["start"], 0.85)

    def test_turn_line(self):
        ep, tm = episode()
        sp = RE.speech_spans(ep, tm)
        self.assertEqual(RE.turn_line(sp), 2)
        self.assertIsNone(RE.turn_line(sp[:2]))
        self.assertFalse(RE.TURN_RX.search("Nobody wanted butter here"))

    def test_cue_events(self):
        ep, tm = episode()
        with mock.patch.object(RE.sfxlib, "path_for", lambda slot: "x.wav"):
            cues = RE.cue_events(ep, tm, {"volume": 0.5, "cues": {}})
            slots = [c[0] for c in cues]
            self.assertEqual(slots, ["cue_open", "riser", "cue_boom", "whoosh"])
            sp = RE.speech_spans(ep, tm)
            at = dict((c[0], c[1]) for c in cues)
            self.assertLess(at["cue_open"], sp[0]["start"])
            self.assertAlmostEqual(at["riser"], sp[2]["start"] - RE.RISER_S, places=2)
            self.assertGreater(at["cue_boom"], sp[-1]["end"])
            self.assertAlmostEqual(at["whoosh"], (tm["shots"][4]["f0"] - 1) / 10 - 0.3, places=2)
            # switched off one by one / the episode says no / another sound already there
            off = RE.cue_events(ep, tm, {"cues": {"hook": False, "place": False}})
            self.assertEqual([c[0] for c in off], ["riser", "cue_boom"])
            self.assertEqual(RE.cue_events(dict(ep, cues=False), tm, {"cues": {}}), [])
            busy = RE.cue_events(ep, tm, {"cues": {}}, others=[("pop", 0.1, 0.5)])
            self.assertNotIn("cue_open", [c[0] for c in busy])
            # an intro of 0 s: the hit would land on her first word - none
            ep["shots"][0]["lead"] = 0.15
            self.assertNotIn("cue_open", [c[0] for c in RE.cue_events(ep, tm, {"cues": {}})])

    def test_no_boom_on_the_keyword_line(self):
        ep, tm = episode()
        ep["cta"] = {"word": "SNACK"}
        ep["shots"][5]["line"] = "Comment SNACK and I'll send you one!"
        with mock.patch.object(RE.sfxlib, "path_for", lambda slot: "x.wav"):
            cues = dict((c[0], c[1]) for c in RE.cue_events(ep, tm, {"cues": {}}))
        sp = RE.speech_spans(ep, tm)
        self.assertLess(cues["cue_boom"], sp[-1]["start"])      # after the line before it


class Pace(unittest.TestCase):
    def test_pace_numbers_and_issues(self):
        ep, tm = episode()
        cfg = {"sfx": {"auto": False, "cues": {"hook": False, "place": False, "turn": False, "punch": False}}}
        p = review.pace(ep, tm, cfg)
        self.assertAlmostEqual(p["first_word"], 0.85)
        self.assertEqual(p["cuts"], 5)
        self.assertEqual(p["real_cuts"], 3)              # same camera on the next beat / line = no new picture
        self.assertGreater(p["gaps_over"], 0)
        out, res = [], {}
        review.pace_issues(ep, tm, cfg, out, res)
        self.assertIn("pace", res)
        self.assertTrue(any(i["what"].startswith("Pace: first word") for i in out))
        self.assertTrue(all(i["level"] == "info" for i in out))

    def test_quiet_and_long(self):
        ep, tm = episode()
        for s in ep["shots"]:
            s["camera"] = "medium"
            s.pop("set", None)
        ep["shots"][1]["talk"] = 8.0
        tm["shots"][1]["n"] = 90
        f0 = 1
        for t in tm["shots"]:
            t["f0"] = f0
            f0 += t["n"]
        p = review.pace(ep, tm, {"sfx": {"auto": False, "cues": {k: False for k in ("hook", "place", "turn", "punch")}}})
        self.assertEqual(p["real_cuts"], 0)
        self.assertTrue(p["quiet"])
        self.assertIn(1, p["long_shots"])                # the first picture runs on for most of the video


class PauseDefault(unittest.TestCase):
    def _load(self, stored):
        import json, tempfile, settings as S
        from unittest import mock
        with tempfile.TemporaryDirectory() as d:
            f = pathlib.Path(d) / "s.json"
            f.write_text(json.dumps(stored), encoding="utf-8")
            with mock.patch.object(S, "SETTINGS_FILE", f):
                return S.load_settings()["audio"]["tail_pad"]

    def test_old_default_moves(self):
        self.assertEqual(self._load({"audio": {"tail_pad": 0.6}}), 0.25)
        self.assertEqual(self._load({}), 0.25)

    def test_picked_value_stays(self):
        self.assertEqual(self._load({"audio": {"tail_pad": 0.4}}), 0.4)
        self.assertEqual(self._load({"audio": {"tail_pad": 0.6, "pause_v": 2}}), 0.6)


if __name__ == "__main__":
    unittest.main()
