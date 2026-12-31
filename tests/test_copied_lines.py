"""The writer may not hand an example script back as its own (llm_writer.copied, _own_words). No AI is asked."""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import examples  # noqa: E402
import llm  # noqa: E402
import llm_writer as W  # noqa: E402

QUIET = lambda *a: None  # noqa: E731
COFFEE = next(e for e in examples.load() if e["kind"] == "pov")
OWN = ["[surprised] The elevator stopped between two floors.", "A fern in the corner coughed politely.", "It asked whether I take the stairs often.",
       "I lied to a houseplant.", "It has seen my step counter.", "[smug] We're both staying here now."]


class Copied(unittest.TestCase):
    def test_what_counts_as_copied(self):
        shown = examples.note("pov", "x")
        theirs = COFFEE["script"].splitlines()
        self.assertGreater(len(W.copied(theirs, shown)), 5)
        self.assertEqual(W.copied(OWN, shown), [])
        line = next(ln for ln in theirs if len(W._bare(ln).split()) > 5)
        self.assertTrue(W.copied(["[angry] Mom: " + W._bare(line).upper() + "!!"], shown))       # another mood, speaker or spelling is still a copy
        self.assertEqual(W.copied([line], shown, title=W._bare(line)), [])                        # the title may be said
        self.assertEqual(W.copied(["Wait, what?", "", "[hop]"], "Wait, what?\n[hop]\n"), [])      # short ones are everybody's
        self.assertEqual(W.copied(OWN, ""), [])

    def test_the_limits(self):
        shown = "Why does my cat hate me today?\nWait, what now?\nWhich one of these would you pick for yourself?\n"
        self.assertTrue(W.copied(["Why does my dog hate me today?"], shown))            # one word away: 0.9
        self.assertEqual(W.copied(["Which one would you pick?"], shown), [])            # 0.7: only alike
        self.assertEqual(W.copied(["Wait, what now?"], shown), [])                      # 3 words
        self.assertEqual(W.copied(["Wait, what now, Kit?"], "Wait, what now?"), [])     # (the example's line is too short)
        self.assertEqual(W.copied(["Wait, what now?"], "Wait, what now, Kit?"), [])     # (the draft's is)

    def test_a_claims_question_is_no_copy(self):
        line = "Did you believe that before this video, yes or no?"
        self.assertEqual(W.copied([line], line), [])

    def test_no_example_copies_another(self):
        every = examples.load()
        for e in every:
            others = "\n".join(x["script"] for x in every if x is not e)
            self.assertEqual(W.copied(e["script"].splitlines(), others, e["title"]), [], e["title"])

    def run_writer(self, story, answers, **kw):
        asked = []

        def draft(url, model, system, user, *a):
            asked.append(user)
            return list(answers[min(len(asked), len(answers)) - 1]), 0
        with mock.patch.object(W, "_draft", draft), mock.patch.object(W, "research", lambda *a, **k: (None, "")), \
                mock.patch.object(llm, "chat_json", side_effect=ValueError):
            out = W.generate_script("u", "w", "You're stuck in an elevator with a talking plant", {"name": "Kit"}, {}, lines=6, story=story, kind="pov",
                                    facts_first=False, polish=False, log=QUIET, **kw)
        return out, ["Scripts from this channel" in u for u in asked]

    def test_a_copied_draft_is_written_again_without_the_examples(self):
        theirs = COFFEE["script"].splitlines()
        for story in (True, False):
            with self.subTest(story=story):
                out, shown = self.run_writer(story, [theirs, OWN])
                self.assertEqual(shown[:2], [True, False])
                self.assertFalse(any(shown[2:]))                # once is enough: the later drafts don't see them either
                self.assertEqual(W.copied(out, COFFEE["script"]), [])
                self.assertIn("fern", " ".join(out))

    def test_one_extra_draft_at_most(self):
        theirs = COFFEE["script"].splitlines()
        self.assertEqual(len(self.run_writer(True, [OWN])[1]) + 1, len(self.run_writer(True, [theirs, OWN])[1]))

    def test_an_honest_draft_is_left_alone(self):
        for story in (True, False):
            self.assertTrue(all(self.run_writer(story, [OWN])[1]))

    def test_the_retry_for_a_short_draft(self):
        theirs = COFFEE["script"].splitlines()
        for story, short in ((True, [OWN[:2], theirs, OWN]), (False, [OWN[:2], OWN[:2], theirs, OWN])):
            with self.subTest(story=story):
                out, shown = self.run_writer(story, short, **({"drafts": 1} if story else {}))
                self.assertEqual(shown[:len(short)], [True] * (len(short) - 1) + [False])
                self.assertEqual(W.copied(out, COFFEE["script"]), [])

    def test_varied_drafts_have_it_too(self):
        theirs, more = COFFEE["script"].splitlines(), ["My window hums at midnight.", "Something outside hums right back.", "The neighbours pretend nothing happens.",
                                                       "I joined in, quite badly.", "Somebody applauded from the street.", "We go on tour in spring."]
        out, shown = self.run_writer(True, [OWN, OWN, theirs, more, more, more], varied=True)
        self.assertEqual(shown[:4], [True, True, True, False])          # draft, a copy of it, its second try took an example's lines, once more
        self.assertEqual(W.copied(out, COFFEE["script"]), [])

    def test_your_own_best_scripts_count(self):
        mine = {"title": "My chair", "script": "\n".join(["The chair moved while I was asleep.", "It wanted to sit by the window.", "I sat on the floor all week."]), "kind": "pov"}
        asked = []
        with mock.patch.object(W, "_draft", lambda url, model, system, user, *a: asked.append(user) or ((mine["script"].splitlines() * 2, OWN)[len(asked) > 1], 0)), \
                mock.patch.object(llm, "chat_json", side_effect=ValueError):
            W.story_script("u", "w", "A talking plant", {"name": "Kit"}, {}, 6, "", "", [], "auto", "", "", set(), .8, log=QUIET, kind="pov", drafts=1, own=[mine])
        self.assertEqual([mine["script"] in u for u in asked[:2]], [True, False])

    def test_a_copy_in_the_editors_rewrite(self):
        theirs, weak = COFFEE["script"].splitlines(), {"lines": [0] * 6, "about": "a", "problem": "p", "ending": "e"}
        asked, answers = [], [OWN, theirs, OWN]

        def draft(url, model, system, user, *a):
            asked.append(user)
            return list(answers[min(len(asked), 3) - 1]), 0
        with mock.patch.object(W, "_draft", draft), mock.patch.object(llm, "chat_json", lambda *a, **k: weak):
            W.story_script("u", "w", "A talking plant", {"name": "Kit"}, {}, 6, "", "", [], "auto", "", "", set(), .8, log=QUIET, kind="pov", drafts=1)
        self.assertEqual(["Scripts from this channel" in u for u in asked[:3]], [True, True, False])
        self.assertIn("Your last draft", asked[2])


if __name__ == "__main__":
    unittest.main()
