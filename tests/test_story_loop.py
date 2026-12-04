"""The story loop (stakes -> big question -> head fake -> re-hook) in the writer, and section headers
([header: STEP 2 / The big question]) - from a storytelling Reel the user liked (2026-12-03).
python -m unittest discover tests"""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import autodirect as AD  # noqa: E402
import llm  # noqa: E402
import overlays  # noqa: E402
import run_episode as RE  # noqa: E402


class Writer(unittest.TestCase):
    def test_loop_rule(self):
        short, long = llm.loop_rule(5), llm.loop_rule(10)
        for r in (short, long):
            for w in ("HOOK", "STAKES", "BIG QUESTION", "HEAD FAKE"):
                self.assertIn(w, r)
        self.assertNotIn("RE-HOOK", short)
        self.assertIn("RE-HOOK", long)
        self.assertIn("share a beat", short)

    def test_plan_keeps_the_spine_and_cleans_roles(self):
        answer = {"answer": "a", "stakes": "you'd lose your snacks", "question": "where do they go?",
                  "head_fake": "not the cat - the fridge", "punchline": "p",
                  "beats": ["Hook: snacks vanish", "Stakes: you'd go hungry", "Big question: where?",
                            "Head fake: the fridge eats them", "The cat did it after all"]}
        with mock.patch.object(llm, "chat_json", lambda *a, **k: answer):
            plan = llm.plan_script("u", "m", "Where do snacks go?", {"name": "Lavender"}, 5, "funny")
        self.assertEqual(plan["stakes"], "you'd lose your snacks")
        self.assertEqual(plan["head_fake"], "not the cat - the fridge")
        self.assertEqual(plan["beats"][:4], ["snacks vanish", "you'd go hungry", "where?", "the fridge eats them"])

    def test_score_likes_a_question_and_a_turn(self):
        flat = ["Snacks vanish.", "They go away.", "They are gone.", "Snacks are gone."]
        loop = ["Snacks vanish.", "Where do they go?", "Actually, the fridge eats them.", "Snacks are gone."]
        self.assertGreater(llm.score_script(loop, 0, "snacks", want=4), llm.score_script(flat, 0, "snacks", want=4))

    def test_plan_words_copied_as_labels(self):
        her = {"lavender"}
        self.assertEqual(llm.fix_label("Stakes: you'd lose your house.", her), "you'd lose your house.")
        self.assertEqual(llm.fix_label("[closeup] The head fake: it was the cat!", her), "[closeup] it was the cat!")
        self.assertEqual(llm.fix_label("Re-hook: but why?", her), "but why?")
        self.assertEqual(llm.fix_label("Step 2: the big question", her), "Step 2: the big question")   # said aloud
        # after a speaker's name (production "What did a time traveler actually eat in Rome?", 2026-12-04)
        self.assertEqual(llm.fix_label("[+adventure_man enter] Adventure Man: Re-hook: if you ate like a Roman?", her),
                         "[+adventure_man enter] Adventure Man: if you ate like a Roman?")
        self.assertEqual(llm.fix_label("puppygirl: The punchline: you'd be full!", her), "puppygirl: you'd be full!")
        self.assertEqual(llm.fix_label("The hook: Rome had fast food.", her), "Rome had fast food.")
        self.assertEqual(llm.fix_label("Captain Hook: ahoy", her), "Captain Hook: ahoy")
        self.assertEqual(llm.fix_label("Lavender: Hook, line and sinker!", her), "Lavender: Hook, line and sinker!")

    def test_writer_told_about_headers_only_for_parts(self):
        import templates
        self.assertIn("[header:", llm.writer_system("x", "funny", templates.get("top_five")["script"]))
        self.assertNotIn("[header:", llm.writer_system("What if cats ruled?", "funny", ""))
        self.assertTrue(llm._bracket_ok("header: Step 2 / The big question", {}))


class Headers(unittest.TestCase):
    def test_parse(self):
        p = lambda s: overlays.parse(s)[0]  # noqa: E731
        self.assertEqual(p("header: Step 2 / The big question"),
                         [{"kind": "header", "text": "Step 2", "sub": "The big question"}])
        self.assertEqual(p("closeup, section: Number 5: blue whale")[0]["sub"], "blue whale")
        self.assertEqual(p("header: Chapter one")[0], {"kind": "header", "text": "Chapter one", "sub": ""})
        self.assertEqual(p("heading: off")[0]["text"], "off")

    def _timing(self, n, secs=2.0, fps=24):
        f = int(secs * fps)
        return {"fps": fps, "shots": [{"f0": 1 + i * f, "n": f} for i in range(n)], "total_frames": n * f}

    def test_events(self):
        shots = [{"hud": [{"kind": "header", "text": "Step 1", "sub": "The stakes"}]}, {},
                 {"hud": [{"kind": "header", "text": "Step 2", "sub": "The big question"}]},
                 {"hud": [{"kind": "header", "text": "off", "sub": ""}]}]
        ev = [l for l in overlays.events(shots, self._timing(4), (216, 384), 8.0, 8.0, title_end=1.0,
                                         header_colors=("#ffffff", "#ff0000"))
              if ",Header," in l]
        self.assertEqual(len(ev), 2)
        self.assertTrue(ev[0].startswith("Dialogue: 6,0:00:01.00,0:00:04.15,"))   # after the title, to the next
        self.assertIn("STEP 1", ev[0])
        self.assertIn("\\N", ev[0])
        self.assertIn("&H000000FF&}THE STAKES", ev[0])                             # the second colour (BGR)
        self.assertTrue(ev[1].split(",")[2] == "0:00:06.15")                        # "off" ends it

    def test_long_text_shrinks(self):
        shots = [{"hud": [{"kind": "header", "text": "Number 5", "sub": "the extremely long thing"}]}]
        ev = [l for l in overlays.events(shots, self._timing(1), (216, 384), 2.0, 2.0) if ",Header," in l]
        self.assertIn("\\fs", ev[0].split("\\N")[1].split("}")[0].replace("\\fs16", "", 1))

    def test_switch(self):
        shots = [{"hud": [{"kind": "header", "text": "A", "sub": ""}]}]
        self.assertEqual(RE.hud_shots(shots, {"hud_kinds": {"header": False}})[0]["hud"], [])
        self.assertTrue(RE.hud_shots(shots, {})[0]["hud"])


class AutoHeader(unittest.TestCase):
    def test_labels(self):
        self.assertEqual(AD.auto_header("Number 5: the blue whale, bigger than a bus!"),
                         "[header: Number 5 / the blue whale] Number 5: the blue whale, bigger than a bus!")
        self.assertEqual(AD.auto_header("[closeup, happy] Step 2: I think it's magic."),
                         "[header: Step 2, closeup, happy] Step 2: I think it's magic.")
        self.assertEqual(AD.auto_header("Myth: you only use ten percent of your brain"),
                         "[header: Myth] Myth: you only use ten percent of your brain")
        for l in ("So: that's it.", "Mom: Dinner!", "[header: Top / five] Number 1: cats", "Hello there"):
            self.assertEqual(AD.auto_header(l), l)

    def test_direct(self):
        shots = AD.direct("Which animals are the biggest?\nNumber 2: the giraffe, so tall.\nNumber 1: the blue whale!",
                          "cafe")["shots"]
        heads = [h for s in shots for h in s.get("hud") or [] if h["kind"] == "header"]
        self.assertEqual([(h["text"], h["sub"]) for h in heads], [("Number 2", "the giraffe"), ("Number 1", "the blue whale")])
        spoken = " ".join(s.get("line", "") for s in shots)
        self.assertIn("Number 2", spoken)
        self.assertNotIn("header", spoken)


if __name__ == "__main__":
    unittest.main()
