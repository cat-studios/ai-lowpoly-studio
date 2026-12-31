"""Varied drafts (story.varied): a plan for every draft, a copy written once more, marks instead of pairs. No AI is asked."""
import itertools
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web"))
import llm  # noqa: E402
import llm_writer as W  # noqa: E402
import method  # noqa: E402
import story_editor as SE  # noqa: E402

QUIET = lambda *a: None  # noqa: E731
TEXTS = (["The cat stole my left sock.", "Now it guards the laundry basket.", "I offered tuna as ransom.", "It laughed at me.", "So I hired a mouse.", "They run the house now."],
         ["My window hums at midnight.", "Something outside hums back.", "Neighbours pretend nothing happens.", "I joined in, badly.", "Everybody applauded from the street.", "We tour in spring."],
         ["Breakfast asked for a holiday.", "Toast packed its own suitcase.", "Butter cried at the station.", "I waved a spoon.", "Lunch looks nervous today.", "Dinner already left town."],
         ["This elevator only goes sideways.", "Floor three is somebody's kitchen.", "They gave me soup.", "Button seven is just screaming.", "I live here since Tuesday.", "Rent is surprisingly fair."])


def text(k):
    return list(TEXTS[k])


class Varied(unittest.TestCase):
    def setUp(self):
        self.asked, self.plans, self.drafts, self.marks = [], [{"problem": f"problem {k}", "worse": "w", "turn": "t", "ending": f"ending {k}", "objects": []}
                                                               for k in range(4)], [text(k) for k in range(4)], {}

        def chat_json(url, model, system, user, temperature=0, images=None, max_tokens=None):
            if system.startswith(SE.PLAN[:60]):
                many = '"plans"' in system
                self.asked.append("plans" if many else "plan")
                self.sizes.append(max_tokens)
                return {"plans": self.plans} if many else {"problem": "shared problem", "worse": "w", "turn": "t", "ending": "e", "objects": []}
            if system.endswith(W.MARK):
                self.asked.append("mark")
                self.judges.append(model)
                return self.marks.get(user.split("\n")[2], dict.fromkeys(W.MARKS, 5))
            if system == W.JUDGE:
                self.asked.append("pair")
                return {"better": 2}
            self.asked.append("read")
            return {"about": "a", "problem": "p", "ending": "e", "lines": self.verdict}

        def draft(url, model, system, user, temperature, *a):
            self.prompts.append(user)
            return list(self.drafts[min(len(self.prompts), len(self.drafts)) - 1]), 0
        self.prompts, self.verdict, self.sizes, self.judges = [], [1] * 6, [], []
        for p in (mock.patch.object(llm, "chat_json", chat_json), mock.patch.object(W, "_draft", draft)):
            p.start()
            self.addCleanup(p.stop)

    def write(self, varied=True, kind="what_if", extra="", drafts=4, others=()):
        with mock.patch.object(SE, "stage", lambda lines, name, *a: self.staged.append(name) or lines):
            self.staged = []
            return W.story_script("u", "w", "Cats", {"name": "Kit"}, {}, 6, "", extra, list(others), "auto", "", "", set(), 0.8, log=QUIET, kind=kind,
                                  drafts=drafts, varied=varied)

    def mark(self, k, **more):
        self.marks[self.drafts[k][0]] = {**dict.fromkeys(W.MARKS, 5), **more}

    def test_off_asks_what_it_always_did(self):
        self.write(varied=False)
        self.assertEqual(self.asked, ["plan", "pair", "pair", "pair", "read"])
        self.assertEqual(len(set(self.prompts)), 1)

    def test_every_draft_has_its_own_plan(self):
        self.mark(2, funny=9)
        self.assertEqual(self.write(), text(2))
        self.assertEqual(self.asked, ["plans"] + ["mark"] * 4 + ["read"])
        self.assertEqual(self.sizes, [1600])                # four plans need the room of four
        for k, p in enumerate(self.prompts):
            self.assertIn(f"problem {k}", p)
            self.assertEqual(p.count("- the problem:"), 1)

    def test_missing_or_broken_plans_share_one_as_today(self):
        for bad in ([{"problem": "only"}], ["no"], [None]):
            self.asked.clear()
            self.prompts.clear()
            self.plans = [{"problem": "problem 0", "ending": "e"}, *bad]
            self.write()
            self.assertEqual(self.asked[:2], ["plans", "plan"])
            self.assertEqual([("problem 0" in p, "shared problem" in p) for p in self.prompts], [(True, False)] + [(False, True)] * 3)
        self.plans = "four"
        self.prompts.clear()
        self.write()
        self.assertTrue(all("shared problem" in p for p in self.prompts))

    def test_the_winners_object_and_plan_go_on(self):
        for k, thing in enumerate(("lamp", "teapot", "clock", "umbrella")):
            self.plans[k].update(problem=f"The {thing} is broken, problem {k}", objects=[thing])
        self.mark(1, ending=10)
        self.verdict = [0] * 6                              # weak: rewritten with the winner's prompt
        self.write()
        self.assertEqual(self.staged, [SE.in_library("teapot")])
        self.assertTrue(len(self.prompts) > 4 and all("problem 1" in p and "problem 3" not in p for p in self.prompts[4:]))

    def test_a_copy_is_written_once_more_and_then_left_out(self):
        self.drafts = [text(0), text(0), text(1), text(0), text(2)]
        self.write()
        self.assertEqual(len(self.prompts), 5)
        self.assertIn(text(0)[-1], self.prompts[2])
        self.assertEqual(self.asked.count("mark"), 3)          # 0, the new 1, 2; the second copy is gone
        self.drafts, self.prompts = [text(0)] * 5, []
        self.asked.clear()
        self.assertEqual(self.write(), text(0))
        self.assertNotIn("mark", self.asked)

    def test_the_order_never_decides(self):
        for marks in ({}, {0: 9}, {1: 9, 2: 9}):
            self.marks.clear()
            for k, v in marks.items():
                self.mark(k, funny=v)
            got = {tuple(W.best_marked("u", "w", "Cats", list(p), 6, QUIET)) for p in itertools.permutations(self.drafts)}
            self.assertEqual(len(got), 1)

    def test_marks_that_cannot_be_read(self):
        self.mark(0, funny="very funny")
        self.mark(1, funny=99)
        self.mark(3, ending=6)
        self.assertEqual(W.best_marked("u", "w", "Cats", self.drafts, 6, QUIET), text(3))
        for k in range(4):
            self.marks[self.drafts[k][0]] = {}
        self.asked.clear()
        self.assertEqual(W.best_marked("u", "w", "Cats", self.drafts, 6, QUIET), text(3))
        self.assertEqual(self.asked, ["mark"] * 4 + ["pair"] * 3)

    def test_a_list_kind_has_no_plan_but_marks(self):
        self.write(kind="this_or_that")
        self.assertEqual(self.asked, ["mark"] * 4 + ["read"])

    def test_a_claim_keeps_its_question(self):
        ask = lambda k: text(k)[:-1] + ["Would you open it, yes or no?"]  # noqa: E731
        self.assertTrue(method.asks(ask(1)) and not method.asks(text(0)))
        self.drafts = [text(0), ask(1), text(2), text(3)]
        self.mark(0, funny=10)
        self.assertEqual(self.write(extra=method.CLAIM_RULE)[-1], "Would you open it, yes or no?")
        self.drafts, self.prompts = [ask(1), ask(1), ask(2), ask(3)], []
        self.write(extra=method.CLAIM_RULE)
        self.assertNotIn("end it in another way", self.prompts[2])

    def test_a_copy_that_has_what_the_first_one_forgot_stays(self):
        ask = text(0)[:-1] + ["Would you open it, yes or no?"]
        self.drafts = [text(0), ask, ask, ask, ask]
        self.assertTrue(W.alike(text(0), ask))
        self.assertEqual(self.write(extra=method.CLAIM_RULE)[-1], ask[-1])
        self.prompts.clear()
        bob = text(0)[:-1] + ["Bob: They run the house now."]
        self.drafts = [text(0), bob, bob, bob, bob]
        self.assertEqual(self.write(others=[{"name": "Bob"}])[-1], bob[-1])

    def test_two_plans_the_same_are_two_drafts(self):
        self.plans = [self.plans[0], self.plans[0], *self.plans[2:]]
        self.write()
        self.assertEqual((len(self.prompts), self.prompts[0] == self.prompts[1]), (4, True))

    def test_the_critic_gives_the_marks(self):
        with mock.patch("crew.critic", lambda url, writer: "judge:8b"), mock.patch("crew.brief", lambda role, used="": f"[{role} {used}]" if role == "critic" else ""):
            self.write()
        self.assertEqual(self.judges, ["judge:8b"] * 4)

    def test_the_switch_reaches_the_writer(self):
        for on in (True, False):
            self.asked.clear()
            with mock.patch.object(W, "research", lambda *a, **k: (None, "")):
                W.generate_script("u", "w", "Cats", {"name": "Kit"}, {}, lines=6, story=True, kind="pov", facts_first=False, varied=on, log=QUIET)
            self.assertEqual("plans" in self.asked, on)

    def test_the_page_hands_the_switch_on(self):
        import make_web
        import settings as S
        for on in (True, False):
            cfg = S.deep_merge(S.DEFAULTS, {"story": {"varied": on}})
            h, got = mock.Mock(), []
            h.body_json = lambda: {"title": "Cats", "template": "pov", "set": "cafe"}
            with mock.patch.object(S, "load_settings", lambda: cfg), \
                    mock.patch.object(llm, "generate_script", lambda *a, **k: got.append(k["varied"]) or ["One."]):
                make_web.handle(h, "POST", ["ai", "script"])
            self.assertEqual(got, [on])

    def test_one_draft_is_as_today(self):
        self.write(drafts=1)
        self.assertEqual(self.asked, ["plan", "read"])


if __name__ == "__main__":
    unittest.main()
