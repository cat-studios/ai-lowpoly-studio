"""At most half of the titles are questions (pipeline/title_forms.py).  python -m unittest discover tests"""
import random
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "pipeline"), str(ROOT / "web")]
import batch  # noqa: E402
import case_file  # noqa: E402
import igreply  # noqa: E402
import llm  # noqa: E402
import llm_writer as W  # noqa: E402
import stats  # noqa: E402
import story_editor  # noqa: E402
import templates  # noqa: E402
import title_forms as F  # noqa: E402

ASKED = ["Why do cats purr?"] * 10


_TMP = tempfile.TemporaryDirectory()
_MADE = mock.patch.object(F, "MADE", Path(_TMP.name) / "title_questions.json")       # never the studio's own list


def setUpModule():
    _MADE.start()


def tearDownModule():
    _MADE.stop(), _TMP.cleanup()


def answers(clause):
    """An AI that always says this."""
    return lambda system, user: user.split("Opener: ")[1] + " " + clause


def said(system, user):
    """An AI that does it right: the sentences below."""
    q, opener = user.split("\n")
    return opener.partition(": ")[2] + " " + {
        "Why is the sky blue?": "why the sky is blue.", "How does a toaster work?": "how a toaster works",
        "Can fish blink?": "if fish can blink", "Why does Mars look red?": "why mars looks red",
        "Why did dinosaurs die?": "why dinosaurs died"}[q.partition(": ")[2]]


class Forms(unittest.TestCase):
    def tail(self, title, chat=None):
        new = F.restate(title, [], chat, rng=random.Random(1))
        return new if new == title else new[len(F._opener(new)) + 1:]

    def test_the_rules_need_no_ai(self):
        chat = mock.Mock()
        for q, clause in (("Why do cats purr?", "why cats purr"), ("What if every ant vanished?", "what would happen if every ant vanished"),
                          ("How many bones do sharks have?", "how many bones sharks have"), ("How do you warm cold pizza?", "how you warm cold pizza"),
                          ("What happens if the Moon stops?", "what happens if the Moon stops"),
                          ("What's so special about octopuses?", "what's so special about octopuses")):
            self.assertEqual(self.tail(q, chat), clause)
        chat.assert_not_called()

    def test_what_is_inside_stays_in_order(self):
        self.assertEqual(F._clause("What is inside a camel's hump"), "what is inside a camel's hump")
        for q in ("What is the loudest animal", "What is inside my toaster and why does it glow", "What is inside a golf ball and is it safe",
                  "What is inside the box called", "What is inside a tennis ball made of", "What is under a volcano doing", "What is behind the wall for"):
            self.assertEqual(F._clause(q), "", q)                                 # (the verb has to move: the AI's)

    def test_the_ai_turns_the_others(self):
        for q, clause in (("Why is the sky blue?", "why the sky is blue"), ("How does a toaster work?", "how a toaster works"),
                          ("Can fish blink?", "whether fish can blink"), ("Why does Mars look red?", "why Mars looks red"),
                          ("Why did dinosaurs die?", "why dinosaurs died")):
            self.assertEqual(self.tail(q, said), clause)

    def test_a_wrong_answer_is_asked_once_more_then_the_question_stays(self):
        q = "Why is the sky blue?"
        for bad in ("why is the sky blue", "why the sky is blue because of 3 gases", "why the sea is blue", "why the sky is green", "why the sky is",
                    "why the sky is blue \U0001F600", "that the sky is blue", ""):
            chat = mock.Mock(side_effect=lambda s, u: u.split("Opener: ")[1] + " " + bad)
            self.assertEqual(F.restate(q, [], chat), q, bad)
            self.assertEqual(chat.call_count, 2)
        self.assertEqual(F.restate(q, [], lambda s, u: "Nobody knows why the sky is blue"), q)          # not the opener
        self.assertEqual(F.restate(q, [], mock.Mock(side_effect=ConnectionError)), q)
        self.assertEqual(F.restate(q, []), q)

    def test_the_ai_may_only_move_the_helping_verb(self):
        for q, clause in (("Why is the Sun hotter than the Moon?", "why the Sun is hotter than the Moon"),
                          ("Why can't we tickle ourselves?", "why we can't tickle ourselves"), ("Why does a cat have whiskers?", "why a cat has whiskers"),
                          ("Why does glass break?", "why glass breaks"), ("How did ships stop?", "how ships stopped"),
                          ("Is it true that fish blink?", "whether it is true that fish blink"), ("What does a fly carry?", "what a fly carries"),
                          ("What is the Fermi paradox?", "what the Fermi paradox is"), ("Who invented the traffic cone?", "who invented the traffic cone")):
            self.assertEqual(self.tail(q, answers(clause)), clause)
        for q, clause in (("Why is the Sun hotter than the Moon?", "why the Moon is hotter than the Sun"), ("Why do most cats rule Egypt?", "why most cats rules Egypt"),
                          ("Can cats outsmart dogs?", "whether dogs can outsmart cats"), ("Why does a toaster hum?", "why a toasters hum"),
                          ("Why does a cat purr?", "why a cat purr"), ("Why did ships stop?", "why ships stops"), ("Why does a cat purr?", "why a cat purred"),
                          ("Who invented the traffic cone?", "who the traffic cone invented"), ("What is the Fermi paradox?", "what is the Fermi paradox"),
                          ("Can fish blink?", "whether can fish blink"), ("Why can't we fly?", "why we can fly")):
            if F._clause(q.rstrip("?")):
                self.assertEqual(F._read(answers(clause)("", "Opener: Ask me"), "Ask me", q.rstrip("?")), "")
            else:
                self.assertEqual(self.tail(q, answers(clause)), q, clause)

    def test_a_what_if_only_in_a_clear_past(self):
        for ok in ("every ant vanished", "dogs could talk", "cats were kings", "the Moon wasn't there", "you never had to sleep", "you ate a star",
                   "someone deleted your memories", "your ex didn't text"):
            self.assertEqual(self.tail(f"What if {ok}?"), f"what would happen if {ok}")
        chat = mock.Mock()
        for bad in ("dogs can talk", "cats rule the world", "your toaster hates you", "tired people rule the world", "an old abandoned house talks",
                    "a crowded city sleeps", "we need sleep", "time is an illusion", "cats who were kings return", "we're in a dream", "red pandas rule",
                    "dogs can do what cats did", "cats rule because dogs were lazy", "toast burned toast"):
            self.assertEqual(F.restate(f"What if {bad}?", [], chat), f"What if {bad}?")
        chat.assert_not_called()

    def test_nothing_grim_becomes_a_joke(self):
        self.assertEqual(self.tail("What happens when you drown?"), "What happens when you drown?")

    def test_names_as_the_question_has_them(self):
        self.assertEqual(self.tail("Why is Mars so cold?", lambda s, u: u.split("Opener: ")[1] + " Why mars Is So Cold"), "why Mars is so cold")

    def test_what_has_to_stay_a_question(self):
        chat = mock.Mock()
        for t in ("Is a tomato a fruit or a vegetable?", "Tea vs coffee?", "Are you tired?", "What do you fear?", "How tired are you?",
                  "Can you keep a secret?", "Bored? Why is that?", "Why did the war start?", "A quiet night", "Feeling lonely?"):
            self.assertEqual(F.restate(t, [], chat), t)
        chat.assert_not_called()

    def test_never_too_long_and_never_a_refused_one(self):
        self.assertEqual(self.tail("What if " + "every ant " * 6 + "vanished?"), "What if " + "every ant " * 6 + "vanished?")
        self.assertEqual(F.restate("Why do cats purr?", [], ok=lambda t: False), "Why do cats purr?")

    def test_the_forms_take_turns(self):
        last = []
        for _ in F.FORM_OF:
            last.insert(0, F.restate("Why do cats purr?", last))
        self.assertEqual({F._opener(t) for t in last}, set(F.FORM_OF))
        for i in range(0, len(last), len(F.FORMS)):
            self.assertEqual({F.FORM_OF[F._opener(t)] for t in last[i:i + len(F.FORMS)]}, set(F.FORMS))

    def test_half_at_most_even_when_some_have_to_ask(self):
        self.assertFalse(F.wanted([]))
        rng, last = random.Random(3), list(ASKED)
        for _ in range(400):                         # a quarter has to ask, one in four of the others doesn't work out
            free = rng.random() > 0.25 and rng.random() > 0.25
            last.insert(0, "I never knew why cats purr" if F.wanted(last) and free else "Why do cats purr?")
        self.assertLessEqual(sum(map(F.is_question, last[:380])), 190)

    def test_only_our_own_titles_go_back_to_their_question(self):
        F.MADE.unlink(missing_ok=True)               # (other tests make the same titles)
        F.remember("I never knew whether fish can blink", "Can fish blink?")
        self.assertEqual(F.question("I never knew whether fish can blink"), "Can fish blink?")
        for t in ("I never knew what love was until I met toast", "I never knew whether to laugh or cry", "I never knew why cats purr",
                  "Why do cats purr?", "Ask me anything", "Ask me", "", None):
            self.assertEqual(F.question(t), t)
        with mock.patch.object(F, "KEPT", 2):
            for n in "abc":
                F.remember(f"Ask me why {n}", n)
        self.assertEqual([F.question(f"Ask me why {n}") for n in "abc"], ["Ask me why a", "b", "c"])

    def test_what_else_reads_a_title(self):
        for opener in F.FORM_OF:
            t = f"{opener} why cats purr"
            self.assertEqual(F.subject(t), "why cats purr")
            self.assertTrue(batch.title_fits(t, "Cats purr when they are happy."))
            self.assertFalse(W.names_someone(t), t)
            self.assertFalse(case_file._named(t), t)
            self.assertTrue(batch.title_ok(t, {}))
        for t in ("Ask me anything about cats", "Why do cats purr?", "", None):
            self.assertEqual(F.subject(t), t)

    def test_a_post_finds_its_own_video(self):
        for opener in F.FORM_OF:
            titles = {"moon": f"{opener} what would happen if you lived on the Moon", "sea": f"{opener} what would happen if you lived in the sea",
                      "ants": f"{opener} what would happen if every ant vanished", "cats": f"{opener} why cats purr"}
            for key, t in titles.items():
                self.assertEqual(stats.match({"caption": f"{t}! #reels"}, titles), key)
                self.assertEqual(igreply.video_for({"id": "1", "caption": t}, {k: ({"title": x}, {"word": "ZZZ"}) for k, x in titles.items()}, {}), key)
            self.assertIsNone(stats.match({"caption": f"{opener} what would happen if dogs could fly"}, titles))

    def test_titles_to_choose_from(self):
        got = F.mix(["Why do cats purr?", "Why do dogs bark?", "Why do owls hoot?", "Why is it cold?"], "quick_facts")
        self.assertEqual([F.is_question(t) for t in got], [True, False, True, True])
        self.assertEqual(F.question(got[1]), "Why do dogs bark?")
        self.assertEqual(F.mix(["Why do cats purr?"] * 2, "guess_what"), ["Why do cats purr?"] * 2)


class Asked(unittest.TestCase):
    """What the title prompts ask for."""

    def titles(self, starts, answer):
        with mock.patch.object(llm, "chat", return_value=answer) as chat, mock.patch.object(W, "rank_titles", side_effect=lambda u, m, t: t):
            return W.generate_titles("u", "m", {}, starts=starts), chat.call_args[0][2]

    def test_a_kind_whose_starts_do_not_ask(self):
        got, system = self.titles(templates.get("duo_vibe")["title_starts"], "When your bestie texts an ex?\nMe and my terrible idea")
        self.assertEqual(got, ["When your bestie texts an ex", "Me and my terrible idea"])
        self.assertIn("never a question", system)
        got, system = self.titles(None, "Why is it cold")
        self.assertEqual((got, "never a question" in system), (["Why is it cold?"], False))

    def test_the_starts_when_a_statement_is_due(self):
        for kind in templates.TEMPLATES:
            tpl = templates.get(kind)
            self.assertEqual(F.starts(tpl, []), tpl["title_starts"])
            due = F.starts(tpl, ASKED)
            self.assertTrue(due == tpl["title_starts"] or not any(F.ASKS.match(s) for s in due))
        self.assertIn("Let's play", F.starts(templates.get("talk_show"), ASKED))
        self.assertIn("Feeling", F.starts(templates.get("talk_to_you"), ASKED))


class Batch(unittest.TestCase):
    def make(self, idea=(), last=ASKED, direct=None, titles=("Why do cats purr?",), **spec):
        """-> (the saved episode, what the writer, the director and the fact check got as title)"""
        import json
        seen, saved = [], []

        def call(base, method, path, body=None, timeout=0):
            if path in ("/api/ai/script", "/api/autodirect"):
                seen.append(body["title"])
            if path == "/api/ai/script":
                return {"script": "Cats purr when they are happy.", "set": "cafe"}
            if path == "/api/autodirect":
                return {"set": "cafe", "start": "front", "shots": [{"line": "Cats purr."}], **(direct or {})}
            if path.startswith("/api/episodes/"):
                saved.append((path, body))
            return {"id": "job1"}

        def check(ep, build):
            seen.append(ep["title"])
            return {"claims": []}
        item = {"id": "a", "topic": "cats", "template": "quick_facts", "source": "reddit", "titles": [], **dict(idea)}
        cfg = {"ollama": {"url": "u", "model": "m"}, "active_character": "c", "facts": {"check": True}, "captions": {}}
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "spec.json"
            f.write_text(json.dumps({"base": "http://x", "ideas": [item], **spec}), encoding="utf-8")
            with mock.patch.object(batch, "call", call), mock.patch.object(batch, "report"), mock.patch("builtins.print"), \
                    mock.patch.object(batch, "last_titles", return_value=list(last)), \
                    mock.patch.object(batch.S, "load_settings", return_value=cfg), mock.patch.object(batch.S, "load_character", return_value={}), \
                    mock.patch.object(batch.FC, "check_episode", check), \
                    mock.patch.object(batch.llm, "generate_titles", return_value=list(titles)):
                batch.main(f)
        return saved[0], seen

    def test_only_the_saved_title_changes(self):
        (path, ep), seen = self.make()
        self.assertTrue(F._opener(ep["title"]) and ep["title"].endswith(" why cats purr"), ep["title"])
        self.assertEqual(set(seen), {"Why do cats purr?"})
        self.assertEqual(F.question(ep["title"]), "Why do cats purr?")            # directed again on the page: the same question
        self.assertIn(batch.slug(ep["title"])[:20], path)

    def test_who_keeps_the_question(self):
        q = "Why do cats purr?"
        for kw in ({"last": ()}, {"last": ["A quiet night"] * 7 + [q] * 3}, {"idea": {"titles": [q]}}, {"idea": {"source": "mine"}},
                   {"idea": {"template": "guess_what"}}, {"direct": {"case_file": {"kind": "claim"}}},
                   {"variation_of": {"id": "e", "title": "t", "mode": "part2"}}):
            self.assertEqual(self.make(**kw)[0][1]["title"], q, kw)

    def test_the_last_titles(self):
        import json
        with tempfile.TemporaryDirectory() as tmp:
            for name, ep in (("b_122810001", {"title": "New"}), ("a_122710001", {"title": "Old"}), ("c_122810002", {"shots": []})):
                (Path(tmp) / f"{name}.json").write_text(json.dumps(ep), encoding="utf-8")
            self.assertEqual(batch.last_titles(folder=Path(tmp)), ["New", "Old"])


if __name__ == "__main__":
    unittest.main()
