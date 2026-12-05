"""Phone mode ([phone: lock|home|call|off]) and her texts ([texts: a / b / c])."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "pipeline"))

import autodirect  # noqa: E402
import direct_lines  # noqa: E402
import llm  # noqa: E402
import phone  # noqa: E402
import run_episode  # noqa: E402

FPS = 24


def timing(n, secs=2.0):
    f = round(secs * FPS)
    return [{"f0": 1 + k * f, "n": f} for k in range(n)]


class ParseTest(unittest.TestCase):
    def test_screen_words(self):
        self.assertEqual(phone.screen_word("lockscreen"), "lock")
        self.assertEqual(phone.screen_word("apps"), "home")
        self.assertEqual(phone.screen_word("facetime"), "call")
        self.assertEqual(phone.screen_word("off"), "")
        self.assertIsNone(phone.screen_word("banana"))

    def test_split_texts(self):
        self.assertEqual(phone.split_texts('"hello??" / are u mad at me? | ok'), ["hello??", "are u mad at me?", "ok"])
        self.assertEqual(len(phone.split_texts(" / ".join(str(k) for k in range(30)))), 12)

    def test_brackets(self):
        d, _ = direct_lines.parse_directions(
            "[phone: lock, closeup, texts: hello?? / hey, are u mad at me? / i saw the green dot :)] I saw it.", {})
        self.assertEqual(d["phone"], "lock")
        self.assertEqual(d["camera"], "closeup")
        self.assertEqual(d["texts"], ["hello??", "hey, are u mad at me?", "i saw the green dot :)"])

    def test_smiley_not_a_typo(self):
        # the "[ ... )" typo fix must not eat a smiley inside the texts bracket
        line = direct_lines.tidy_line("[texts: miss u :)] Where are you?")
        self.assertIn(":)]", line)


class DirectorTest(unittest.TestCase):
    SCRIPT = ("Hey. Why haven't you texted me in twelve minutes?\n"
              "[phone: lock, texts: hello?? / are u mad at me?] I saw your little green dot.\n"
              "[phone: home] Maybe your notifications are broken.\n"
              "[phone: call, wide] There you are. See? That wasn't so hard.\n"
              "[phone: off] Now tell me about your day.")

    def setUp(self):
        self.shots = autodirect.direct(self.SCRIPT, set_name="park", title="You didn't text her back")["shots"]

    def test_carry_and_call_camera(self):
        scr = phone.screen_of(self.shots)
        self.assertEqual([x for x in scr if x][:1], ["lock"])
        self.assertIn("home", scr)
        calls = [s for s, x in zip(self.shots, scr) if x == "call"]
        self.assertTrue(calls)
        # the script chose wide - kept; the rest of the call is close
        for s in calls:
            self.assertNotIn(s.get("action"), ("walk_to", "run_to", "sneak_to"))
        self.assertEqual(scr[-1], "")

    def test_no_demo_on_phone_lines(self):
        texts = [s for s in self.shots if s.get("texts")]
        self.assertEqual(texts[0]["texts"], ["hello??", "are u mad at me?"])
        for s in self.shots:
            for e in s.get("events") or []:
                self.assertNotEqual(e.get("who"), "green")


class TimingTest(unittest.TestCase):
    def test_spans(self):
        shots = [{"line": "a"}, {"line": "b", "phone": "lock"}, {"line": "c"}, {"line": "d", "phone": "call"},
                 {"line": "e", "phone": ""}]
        sp = phone.spans(shots, timing(5), FPS)
        self.assertEqual([s["screen"] for s in sp], ["lock", "call"])
        self.assertAlmostEqual(sp[0]["a"], 2.0)
        self.assertAlmostEqual(sp[0]["b"], 6.0)          # carried over shot 3 and joined

    def test_texts_over_the_whole_line(self):
        shots = [{"line": "one two", "beat_group": 0, "texts": ["a", "b", "c"]},
                 {"line": "three four", "beat_group": 0}]
        tt = phone.text_times(shots, timing(2), FPS)
        self.assertEqual([m for _, m in tt], ["a", "b", "c"])
        self.assertGreater(tt[-1][0], 2.0)              # the last one arrives in the line's second beat
        for (t1, _), (t2, _) in zip(tt, tt[1:]):
            self.assertGreaterEqual(t2 - t1, phone.TEXT_GAP - 1e-6)


class DrawTest(unittest.TestCase):
    def test_filters(self):
        lock = [{"a": 0, "b": 2, "screen": "lock"}]
        f = phone.filters(lock, 216, 384, "[v]", None, "[ph]")
        self.assertTrue(f[-1].endswith("[ph]"))
        self.assertIn("boxblur", " ".join(f))
        home = [{"a": 0, "b": 2, "screen": "home"}]
        f = phone.filters(home, 216, 384, "[v]", "[3:v]", "[ph]")
        self.assertIn("[3:v]", f[0])
        self.assertTrue(f[-1].endswith("[ph]"))
        self.assertEqual(phone.filters([{"a": 0, "b": 2, "screen": "call"}], 216, 384, "[v]", None, "[ph]"),
                         ["[v]null[ph]"])

    def test_lock_stack_scrolls(self):
        sp = [{"a": 0.0, "b": 20.0, "screen": "lock"}]
        n = phone.STACK_MAX + 2
        texts = [(1.0 + k, f"msg{k}") for k in range(n)]
        lines = phone.ass_lines(sp, texts, 216, 384, date="Friday, December 4")
        last = [l for l in lines if l.startswith(f"Dialogue: 8,0:00:{n:02d}")]
        shown = {k for k in range(n) for l in last if l.endswith(f"msg{k}")}
        self.assertEqual(len(shown), phone.STACK_MAX)
        self.assertNotIn(0, shown)                      # the oldest scrolled away

    def test_banner_off_the_lock_screen(self):
        sp = [{"a": 0.0, "b": 10.0, "screen": "home"}]
        lines = phone.ass_lines(sp, [(3.0, "u there?")], 216, 384, date="x")
        self.assertTrue(any(l.startswith("Dialogue: 12,") and l.endswith("u there?") for l in lines))

    def test_shot_skip(self):
        self.assertIn("phone", run_episode.SHOT_SKIP)
        self.assertIn("texts", run_episode.SHOT_SKIP)


class WriterTest(unittest.TestCase):
    def test_writer_keeps_the_texts_bracket(self):
        lines = llm.tidy_writer_lines(["[phone: lock, texts: hello?? / hey, are u mad at me?] Pick up."], {"name": "Lavender"})
        self.assertIn("texts: hello?? / hey, are u mad at me?", " ".join(lines[0]) if isinstance(lines[0], list) else lines[0])

    def test_writer_told_on_phone_titles(self):
        self.assertIn("[phone: lock]", llm.writer_system("POV: you didn't text her back", "funny", ""))
        self.assertNotIn("[phone: lock]", llm.writer_system("Why is the sky blue?", "funny", ""))


class LockOpening(unittest.TestCase):
    def test_no_title_over_the_clock(self):
        import run_episode
        self.assertTrue(run_episode.opens_on_lock([{"phone": "lock"}, {"line": "x"}]))
        self.assertFalse(run_episode.opens_on_lock([{"line": "x"}, {"phone": "lock"}]))
        self.assertFalse(run_episode.opens_on_lock([]))


class FeatureTestCaptions(unittest.TestCase):
    def test_overlays_on_whatever_the_settings(self):
        from unittest import mock
        import feature_tests
        with mock.patch.object(feature_tests.S, "load_settings",
                               return_value={"captions": {"hud": False, "hud_kinds": {"meter": False}, "size": 7}}):
            c = feature_tests.test_captions({"template": "pov"})
        self.assertTrue(c["hud"])
        self.assertTrue(all(c["hud_kinds"].values()))
        self.assertIn("dialog", c["hud_kinds"])
        self.assertEqual(c["size"], 7)
        self.assertEqual(c["style"], "highlight")


if __name__ == "__main__":
    unittest.main()
