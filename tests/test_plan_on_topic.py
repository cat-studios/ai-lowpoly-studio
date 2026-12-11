"""The Lennon fake lore (2026-12-12): the plan left the topic (a jar of his nose), knew nothing about him, and the
what-if game shape made it 'a missing body part'."""
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))
import llm_writer as W  # noqa: E402
import templates  # noqa: E402

NOSE = ["Did John Lennon never exist?", "If he vanished, who would blow a kiss?", "The elders say the nose is gone.",
        "So I bought this jar", "Why does this plastic fit my face?", "I tried to sniff it",
        "So I shoved the whole jar up my nostril.", "Now every breath is a trumpet!", "The world thinks he's dead",
        "I wear the nose on my face"]
GOOD = ["No Lennon means no Beatles.", "Liverpool never hears them play.", "So pop music stays polite.",
        "Ed Sullivan books a juggler instead.", "They never write Imagine.", "Teens scream at accountants.",
        "The sixties are quiet.", "Lennon would hate this.", "I hum his songs anyway.", "Nobody knows the tune."]


class OnTopic(unittest.TestCase):
    def test_share(self):
        t = "What if John Lennon never existed?"
        self.assertLess(W.topic_share({"beats": NOSE}, t), W.OFF_TOPIC)
        self.assertGreaterEqual(W.topic_share({"beats": GOOD}, t, "The Beatles were formed in Liverpool."), W.OFF_TOPIC)

    def test_off_topic_plan_is_planned_again(self):
        plans = [{"answer": "a nose", "beats": NOSE, "visuals": []}, {"answer": "no Beatles", "beats": GOOD, "visuals": []}]
        with mock.patch.object(W, "research", return_value=(None, "")), \
                mock.patch.object(W, "plan_script", side_effect=plans) as ps, \
                mock.patch.object(W, "_draft", side_effect=RuntimeError("stop here")):
            with self.assertRaises(RuntimeError):
                W.generate_script("u", "m", "What if John Lennon never existed?", {"name": "Lavender"}, {}, lines=10,
                                  facts_first=False, log=lambda m: None)
        self.assertEqual(ps.call_count, 2)
        self.assertIn("left the topic", ps.call_args_list[1][0][6])

    def test_named_titles_are_looked_up(self):
        self.assertTrue(W.names_someone("What if John Lennon never existed?"))
        self.assertTrue(W.names_someone("What If The Beatles Never Met?"))
        self.assertFalse(W.names_someone("Why does your phone charger never reach your bed?"))
        self.assertTrue(W.named_in_title("John Lennon", "What if John Lennon never existed?"))
        self.assertFalse(W.named_in_title("Imagine (song)", "What if John Lennon never existed?"))

    def test_what_if_game_and_fake_lore_hold(self):
        self.assertIn("REAL consequence", W.game_rule(8, what_if=True))
        self.assertNotIn("REAL consequence", W.game_rule(8))
        self.assertIn("hold nothing", templates.get("fake_lore")["script"])


class StepNames(unittest.TestCase):
    def test_step_names_said_out_loud_are_caught(self):
        lines = ["Lavender: Your name can vanish from a bill!", "Pip: So what's the big question here?",
                 "Lavender: Here's the head fake.", "Pip: Wait, who types the name in?"]
        self.assertEqual(W.role_lines(lines), [1, 2])
        self.assertLess(W.score_script(lines, 0, "How does your name disappear from a bill?", [], 4),
                        W.score_script([lines[0], lines[3]] * 2, 0, "How does your name disappear from a bill?", [], 4))

    def test_prompts_say_it(self):
        with mock.patch("llm.chat_json", return_value={}) as cj:
            W.plan_script("u", "m", "A title", {"name": "Lavender"}, 6, "funny")
        self.assertIn("Never say the plan's step names", cj.call_args[0][2])


class JealousThoughts(unittest.TestCase):
    """2026-12-12: a doe from "does", symbol props with their actions left behind, a jump to the Vending Hall."""

    def test_does_is_no_doe(self):
        import direct_story
        self.assertIsNone(direct_story.topic_thing("So why does a thought with no real threat feel like an emergency?"))

    def test_unnamed_symbols_and_their_actions_go(self):
        import visual_plan
        lines = ["Jealous thoughts feel like a fire.", "You'd think it's just anger.", "Grab the phone charger now."]
        vis = [{"show": "", "do": "", "shot": "her"},
               {"show": "a cracked cup on a table", "do": "touches the cup", "shot": "thing"},
               {"show": "a phone charger", "do": "holds it up", "shot": "thing"}]
        out = visual_plan.apply(lines, lines, vis, log=lambda m: None)
        self.assertEqual(out[1], lines[1])                       # no cup, no "touches", no camera for it
        self.assertIn("phone charger", out[2])

    def test_deep_theory_stays_put(self):
        self.assertEqual(templates.get("deep_theory").get("scenes"), "stay")
        self.assertEqual(W.stay_put(["[@ a quiet room] Yet it fires.", "[sad, @ park] Hi."]), ["Yet it fires.", "[sad] Hi."])
