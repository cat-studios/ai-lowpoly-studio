"""🪄 Make it better: the script rewritten with your note (pipeline/script_fix.py)."""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import llm  # noqa: E402
import script_fix as SF  # noqa: E402

HER = {"id": "catgirl", "name": "Lavender", "about": "a catgirl"}
SCRIPT = ["[closeup, surprised] My toaster just hummed at me.",
          "[+fusion_reactor appear object, medium] So I plugged in a reactor.",
          "[juggle] Now it makes forty slices a second.",
          "Rosie: You built a sun for toast?",
          "It's a very small sun.",
          "Comment TOAST and I'll send you the wallpaper!"]
ROSIE = [{"name": "Rosie", "about": "a puppygirl", "aliases": ["rosie"]}]


def run(answer, note="the ending doesn't land", lines=SCRIPT, **kw):
    with mock.patch.object(llm, "chat", return_value=answer) as chat:
        out = SF.improve("u", "m", "Can toast be fusion?", lines, note, HER, ROSIE, log=lambda *_: None, **kw)
    return out, chat.call_args[0]


class Improve(unittest.TestCase):
    def test_kept_lines_brackets_and_keyword_line_come_back(self):
        seen = []

        def echo(url, model, system, user, *a, **k):            # the AI only changes the last line
            seen.append(system + user)
            body = user.split("The script:\n")[1].split("\n\nWhat's wrong")[0]
            return body.replace("It's a very small sun.", "And that's why the moon smells like toast.")
        with mock.patch.object(llm, "chat", side_effect=echo):
            out = SF.improve("u", "m", "t", SCRIPT, "less sun", HER, ROSIE, log=lambda *_: None)
        self.assertEqual([x for x in out if "Rosie" not in x],
                         SCRIPT[:3] + ["And that's why the moon smells like toast.", SCRIPT[5]])
        self.assertTrue(out[3].endswith("Rosie: You built a sun for toast?"))
        self.assertIn("less sun", seen[0])
        self.assertIn("Lavender", seen[0])
        self.assertNotIn("Comment TOAST", seen[0])

    def test_its_own_keyword_line_isnt_doubled(self):
        out, _ = run("\n".join(SCRIPT[:5] + ["Comment BREAD and I'll send you it!"]))
        self.assertEqual([x for x in out if "Comment" in x], [SCRIPT[5]])

    def test_empty_note_asks_the_script_editor(self):
        verdict = {"broken": [(3, "out of nowhere")], "lost": []}
        with mock.patch.object(SF.story_editor, "read", return_value=verdict) as read:
            _, args = run("\n".join(SCRIPT[:5]), note=" ", chain=False)
        self.assertEqual(read.call_args[0][3:], (SCRIPT[:5], False))
        self.assertIn("line 3: out of nowhere", args[3])
        with mock.patch.object(SF.story_editor, "read", return_value=None):
            _, args = run("\n".join(SCRIPT[:5]), note="")
        self.assertIn(SF.ANY, args[3])

    def test_too_short_an_answer_is_refused(self):
        with self.assertRaisesRegex(RuntimeError, "unchanged"):
            run("It's fine now.")

    def test_only_a_keyword_line_is_an_empty_script(self):
        with self.assertRaises(ValueError):
            run("x", lines=SCRIPT[5:])


if __name__ == "__main__":
    unittest.main()
