"""Fixes from two batch videos (2026-12-13): words kept round mid-line directions, name-only lines, looks/origin."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import ideas            # noqa: E402
import llm_lines as L   # noqa: E402

CH = {"name": "Lavender", "id": "catgirl"}


def tidy(lines):
    return L.tidy_writer_lines(lines, CH)[0]


class Cleanup(unittest.TestCase):
    def test_mid_line_name_and_label_keep_their_words(self):
        out = tidy(["I need a +Mooch appear to fix this mess.", "Second gadget: +Gizmo enter with a [label: Steam-Puff 9000]."])
        self.assertEqual(out[0], "[+mooch appear] I need a Mooch to fix this mess.")
        self.assertIn("with a Steam-Puff 9000.", out[1])
        self.assertEqual(tidy(["+mail_truck crash_in Whoa there!"]), ["[+mail_truck crash_in] Whoa there!"])

    def test_name_only_line_goes(self):
        out = tidy(["Hi.", "Beach Dude: [+beach_dude enter] Beach Dude: +beach_dude enter",
                    "Beach Dude: [low] I'd pick this dark."])
        self.assertEqual(out, ["Hi.", "[+beach_dude enter, low] Beach Dude: I'd pick this dark."])


class LooksOrigin(unittest.TestCase):
    def test_dropped(self):
        self.assertTrue(ideas.name_problem("Does your face give away your nationality?"))
        self.assertTrue(ideas.blocked({"text": "People say I have european looks", "source": "reddit"}))
        self.assertFalse(ideas.name_problem("Why do cats purr?"))
        self.assertIsNone(ideas.blocked({"text": "Why do onions make you cry", "source": "reddit"}))


if __name__ == "__main__":
    unittest.main()
