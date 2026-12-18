"""The method's writer (pipeline/method.py + llm_writer.generate_script): the script in its shape, its facts, its brackets.
No real AI: llm.chat / chat_json are patched.  python -m unittest discover tests"""
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "pipeline"), str(ROOT / "web")]
import autodirect  # noqa: E402
import examples  # noqa: E402
import factcheck  # noqa: E402
import grounded  # noqa: E402
import llm_lines  # noqa: E402
import llm_writer as W  # noqa: E402
import method  # noqa: E402
import story_editor  # noqa: E402
import templates  # noqa: E402

DRAFT = ["[closeup] Cats purr all night.", "Mine sounds like a tractor.", "The neighbours called about it.",
         "So the sofa shook.", "Then the lamp fell.", "Now everybody purrs."]
PLAN = {"problem": "the purring shakes the house", "worse": "the lamp falls", "turn": "she purrs too", "ending": "all purr",
        "objects": [], "answer": "it calms them", "game": "louder and louder", "story": "so it shook", "middle": "the lamp",
        "beats": DRAFT}


def write(title, shape=None, kind="method", draft=DRAFT, src=None, off=(), story=True, **kw):
    """(the script, every [system, user] sent, the report) of one generate_script; shape = what the AI picks."""
    sent = []

    def chat(url, model, system, user, temperature=0.8, max_tokens=None):
        sent.append([system, user])
        return "\n".join(draft)

    def chat_json(url, model, system, user, temperature=0.9, images=None, max_tokens=None):
        sent.append([system, user])
        return {"shape": shape} if system == method.PICK else dict(PLAN)
    report = {}
    with mock.patch.object(W.llm, "chat", chat), mock.patch.object(W.llm, "chat_json", chat_json), \
            mock.patch.object(W, "off_overlays", return_value=set(off)), \
            mock.patch.object(W, "research", return_value=(None, "")) as research, \
            mock.patch.object(story_editor, "in_library", return_value=""):
        out = W.generate_script("u", "m", title, {"name": "Lavender", "about": "a catgirl"}, {"name": "Cafe"},
                                extra=templates.get(kind)["script"], hook_style="question", kind=kind, story=story,
                                log=lambda *a: None, facts_first=templates.wants_facts(kind), game=templates.wants_game(kind),
                                extras=templates.extras(kind), scenes=str(templates.get(kind).get("scenes") or "auto"),
                                source=src, report=report, **kw)
    write.looked_up = research.called
    return out, sent, report


def systems(sent):
    return "\n".join(s for s, _ in sent)


class Shapes(unittest.TestCase):
    def test_a_list_without_a_page(self):
        with mock.patch.object(grounded, "fix", side_effect=lambda url, model, lines, text, *a, **k: (lines, 0)) as fix, \
                mock.patch.object(W, "story_script", wraps=W.story_script) as story:
            out, sent, report = write("Top 5 weirdest cat facts")
        said = "\n".join(s + u for s, u in sent)
        self.assertEqual(report["shape"], "list")
        self.assertIn(method.SHAPE_RULES["list"], said)
        self.assertIn(grounded.LIST_NO_SOURCE, said)
        self.assertNotIn(grounded.NO_FACTS, said)
        self.assertEqual(fix.call_args[0][3], " ")              # studies (and numbers) held against nothing
        self.assertEqual(story.call_args.kwargs["kind"], "top_five")
        self.assertEqual(story.call_args.kwargs["example_kind"], "list")

    def test_an_explainer_with_nothing_found_is_a_guess(self):
        out, sent, report = write("Why is the sky blue?", "explainer")
        said = "\n".join(s + u for s, u in sent)
        self.assertEqual(report["shape"], "explainer")
        self.assertIn(grounded.GUESS, said)
        self.assertNotIn(method.SHAPE_RULES["explainer"], said)
        self.assertNotIn("[show:", systems(sent))                    # a guess has no model and no verdict examples
        with mock.patch.object(examples, "note", return_value="") as note:
            write("Why is the sky blue?", "explainer")
        self.assertEqual(note.call_args[0][0], "mini_story")

    def test_the_ideas_page_only_for_facts(self):
        src = {"url": "", "title": "Beach", "text": "Beaches have sand. Gulls steal chips."}
        for shape, idea, used in (("story", True, False), ("fakeout", True, False), ("story", False, True),
                                  ("explainer", True, True), ("list", True, True)):
            title = "Top 3 beach mistakes" if shape == "list" else "A day at the beach"
            out, sent, report = write(title, shape, src=src, source_idea=idea)
            self.assertEqual(report["source"] is not None, used, (shape, idea))
            self.assertEqual("Gulls steal chips" in "\n".join(u for _, u in sent), used, (shape, idea))

    def test_a_story_is_made_up(self):
        for shape in ("story", "fakeout"):
            out, sent, report = write("A day at the beach", shape)
            self.assertEqual(report["shape"], shape)
            self.assertNotIn(grounded.NO_FACTS, "\n".join(u for _, u in sent))
            self.assertFalse(write.looked_up)
        write("Why is the sky blue?", "explainer")
        self.assertTrue(write.looked_up)

    def test_a_fakeout_gets_its_examples_and_walks_off(self):
        draft = DRAFT[:4] + ["[walk_off, sad] Hang on.", "[closeup] That was not me."]
        with mock.patch.object(examples, "note", return_value="") as note:
            out, sent, report = write("A sweet note for you", "fakeout", draft=draft)
        self.assertEqual(note.call_args[0][0], "fakeout")
        self.assertIn("[walk_off, sad] Hang on.", out)
        self.assertIn("[walk_off]", systems(sent))
        d, _ = autodirect.parse_directions("[walk_off, sad] Hang on.", ["center"])
        self.assertTrue(d["walk_off"])
        self.assertEqual(d["expression"] if "expression" in d else d.get("action"), "sad")

    def test_walk_off_is_a_known_word_others_still_go(self):
        lines = ["[walk_off] Back in a sec.", "[runaway_off, happy] Hi there."]
        out, _ = llm_lines.tidy_writer_lines(lines, {"name": "Lavender"}, bare=("walk_off",))
        self.assertEqual(out, ["[walk_off] Back in a sec.", "[happy] Hi there."])
        self.assertEqual(llm_lines.tidy_writer_lines(lines, {"name": "Lavender"})[0], ["Back in a sec.", "[happy] Hi there."])

    def test_old_kinds_never_see_a_walk_off(self):
        draft = DRAFT[:5] + ["[walk_off] That was not me."]
        out, sent, _ = write("A day at the beach", kind="mini_story", draft=draft)
        self.assertNotIn("walk_off", "\n".join(s + u for s, u in sent))          # (the judge and editor never see it)
        import make_web
        shots = lambda tpl: make_web.direct_script({"script": "[walk_off] Bye.\nHi.", "set": "cafe", "template": tpl}, "reuse", True)[0]["shots"]  # noqa: E731
        self.assertTrue(any(s.get("walk_off") for s in shots("method")))
        self.assertFalse(any("walk_off" in s for s in shots("mini_story")))

    def test_make_it_better_without_the_ideas_page(self):
        import make_web
        src = {"url": "", "title": "Beach", "text": "Gulls steal chips."}
        for shape, idea, want in (("story", True, ""), ("story", False, "Gulls steal chips."), ("list", True, "Gulls steal chips.")):
            h = mock.Mock(**{"body_json.return_value": {"title": "A day", "script": "Hi.", "template": "method", "shape": shape,
                                                        "source": src, "source_idea": idea}})
            with mock.patch("script_fix.improve", return_value=["Hi."]) as imp, \
                    mock.patch.object(make_web.S, "load_character", return_value={"name": "Lavender"}):
                make_web.handle(h, "POST", ["ai", "fix"])
            self.assertEqual(imp.call_args.kwargs["source"], want, (shape, idea))

    def test_make_it_better_keeps_a_fakeouts_walk_off(self):
        import script_fix
        lines = ["[closeup] Hi there you.", "[sad] Sleep well...", "[walk_off] Hang on a sec.", "[happy] Oops, sorry."]
        for bare, kept in (((), False), (("walk_off",), True)):
            with mock.patch.object(W.llm, "chat", return_value="\n".join(lines)), \
                    mock.patch.object(script_fix.story_editor, "read", return_value=None):
                out = script_fix.improve("u", "m", "A note", lines, "shorter", {"name": "Lavender"}, bare=bare)
            self.assertEqual(any("walk_off" in ln for ln in out), kept)

    def test_walk_off_only_in_a_fakeout(self):
        draft = DRAFT[:5] + ["[walk_off] That was not me."]
        for title, shape, kind in (("A day at the beach", "story", "method"), ("A day at the beach", None, "mini_story")):
            out, _, _ = write(title, shape, kind=kind, draft=draft)
            self.assertIn("That was not me.", out)
            self.assertFalse([ln for ln in out if "walk_off" in ln], (shape, kind))

    def test_an_explainer_keeps_a_model_the_studio_has(self):
        draft = ["[show: toaster] My toaster is plotting.", "[show: flux_gizmo] And this thing too.", *DRAFT[2:]]
        src = {"url": "", "title": "", "text": "A toaster heats bread. Cats purr. Lamps fall. Sofas shake."}
        known = lambda name: "toaster" if name == "toaster" else ""          # noqa: E731
        with mock.patch.object(story_editor, "in_library", side_effect=known):
            out = method.keep_shows(draft, story_editor.in_library)
        self.assertEqual(out[:2], ["[show: toaster] My toaster is plotting.", "And this thing too."])
        self.assertEqual(method.keep_shows(["[show: toaster open, happy] Inside."], known), ["[show: toaster open, happy] Inside."])
        self.assertEqual(story_editor.stage(["[show: toaster] My toaster is plotting."], ""), ["[show: toaster] My toaster is plotting."])
        out, sent, _ = write("How does a toaster work?", "explainer", draft=draft, src=src)
        self.assertIn("[show:", systems(sent))
        self.assertFalse([ln for ln in out if "show:" in ln])                # (nothing is in the library here)

    def test_the_method_facts_check(self):
        self.assertTrue(factcheck.applies({"template": "method", "shape": "list"}))
        self.assertTrue(factcheck.applies({"template": "method", "shape": "explainer"}))
        self.assertFalse(factcheck.applies({"template": "method", "shape": "story"}))
        self.assertFalse(factcheck.applies({"template": "mini_story", "shape": "list"}))

    def test_places_at_most_twice(self):
        lines = ["Hi.", "[@ the roof] Up here.", "[@ the park, happy] Down here.", "[@ the moon] Far.", "[sad] Home."]
        self.assertEqual(method.cap_places(lines, 2), lines[:3] + ["Far.", "[sad] Home."])
        out, sent, _ = write("A day at the beach", "story", draft=lines + ["One more.", "[@ a cave] Dark."])
        self.assertEqual(sum("@" in ln for ln in out), 2)
        self.assertIn("may move to one other place", "\n".join(u for _, u in sent))          # (scenes "move")
        out, _, _ = write("A day at the beach", kind="mini_story", draft=lines + ["One more."])
        self.assertFalse([ln for ln in out if "@" in ln])                                    # an old kind stays put

    def test_ingredients_by_title_and_shape(self):
        for title, shape, want in (("Why my phone keeps texting my ex", "story", "[phone:"),
                                   ("My laptop has feelings", "story", "[desktop:"),
                                   ("A sweet note for you", "fakeout", "[emote:"),
                                   ("Who ate the cookie?", "conversation", "[emote:")):
            others = [{"name": "Rosie"}] if shape == "conversation" else None
            out, sent, report = write(title, shape, others=others)
            self.assertEqual(report["shape"], shape)
            self.assertIn(want, systems(sent), title)
        out, sent, _ = write("A day at the beach", "story")
        self.assertIn("Nothing else in brackets - no meters", systems(sent))
        self.assertEqual(method.tools_for("A day at the beach", "story"), "")

    def test_old_kinds_never_see_the_method(self):
        for kind in ("mini_story", "top_five", "how_it_works"):
            for story in (True, False):
                out, sent, report = write("Top 5 weirdest cat facts", kind=kind, story=story, sentences=True)
                said = "\n".join(s + u for s, u in sent)
                self.assertNotIn("shape", report)
                for text in (*filter(None, method.SHAPE_RULES.values()), grounded.LIST_NO_SOURCE, llm_lines.STATUS_NOTE,
                             method.PICK):
                    self.assertNotIn(text, said, (kind, story))
        for kind in templates.TEMPLATES:
            for co in (False, True):
                self.assertFalse([e for e in examples.pick(kind, "Top 3 worst signs your toast lands", 9, co)
                                  if e.get("kind") in ("explainer", "list", "fakeout")], kind)
        self.assertEqual({e["id"] for e in examples.pick("list", "Top 3 naps", 2)}, {"worst_naps", "roommate_leftovers"})


class Status(unittest.TestCase):
    TAG = "[status: <WORD> 1 ok / <WORD> 2 ok]"

    def test_with_big_sentence_text(self):
        draft = ["[status: NAP 1 ok, status: NAP 2 ok] Number 3: the bathtub.", *DRAFT[1:]]
        out, sent, _ = write("Top 3 worst places to nap", draft=draft, sentences=True)
        self.assertIn(self.TAG, systems(sent))
        self.assertEqual(out[0], "[status: NAP 1 ok] Number 3: the bathtub.")          # one a line

    def test_without_it_or_switched_off(self):
        draft = ["[status: NAP 1 ok, happy] Number 3: the bathtub.", *DRAFT[1:]]
        for kw, off in (({}, ()), ({"sentences": True}, ("status",))):
            out, sent, _ = write("Top 3 worst places to nap", draft=draft, off=off, **kw)
            asked = [s + u for s, u in sent if s.startswith("You write short scripts")]        # (not the drafts judged)
            self.assertTrue(asked)
            self.assertNotIn(self.TAG, "\n".join(asked))
            if not off:                    # (switched off in Settings: listed with the others never to write, as always)
                self.assertNotIn("status", "\n".join(asked).lower())
            self.assertEqual(out[0], "[happy] Number 3: the bathtub.")


class Asked(unittest.TestCase):
    def test_the_page_gets_the_shape(self):
        import make_web

        def gen(*a, report, kind, sentences, **k):
            report["shape"] = "list" if kind == "method" else None
            gen.sentences = sentences
            return ["Hi."]
        for style, build in (("build", True), ("phrase", False)):
            h = mock.Mock(**{"body_json.return_value": {"title": "Top 3 naps", "set": "cafe", "template": "method",
                                                        "caption_style": style}})
            with mock.patch.object(make_web.llm, "generate_script", side_effect=gen), \
                    mock.patch.object(make_web.S, "load_character", return_value={"name": "Lavender"}):
                make_web.handle(h, "POST", ["ai", "script"])
            self.assertEqual(h.send_json.call_args[0][0]["shape"], "list")
            self.assertEqual(gen.sentences, build)


if __name__ == "__main__":
    unittest.main()
