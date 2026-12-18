"""One problem, one main object, the script editor, and only the best of several auto-made scripts rendered (2026-12-15).
python -m unittest discover tests"""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import batch  # noqa: E402
import llm  # noqa: E402
import llm_lines  # noqa: E402
import story_editor as E  # noqa: E402
import method  # noqa: E402

# tests never read your "Good method video" approvals (output/method_ok.json): a file that isn't there
_NO_OK = mock.patch.object(method, "OK_FILE", Path(__file__).resolve().parent / "_none" / "method_ok.json")
setUpModule, tearDownModule = _NO_OK.start, _NO_OK.stop


quiet = lambda *_: None  # noqa: E731
LINES = ["My toaster hates me.", "So I bought it flowers.", "The toaster burned them.", "Now we're in therapy."]


class Plan(unittest.TestCase):
    def ask(self, objects, **k):
        ans = {"objects": objects, "problem": "The toaster hates her sofa.", "worse": "w", "turn": "t", "ending": "e"}
        with mock.patch.object(llm, "chat_json", return_value=ans):
            return E.plan("u", "m", "t", log=quiet, **k)

    def test_only_an_object_the_studio_has(self):
        self.assertEqual(self.ask(["anxiety", "sofa", "toaster"])["object"], "toaster")     # an idea, furniture: no
        self.assertEqual(self.ask([])["object"], "")
        self.assertEqual(self.ask(["bucket"])["object"], "")                          # not in the story
        self.assertEqual(self.ask(["toaster"], with_object=False)["object"], "")

    def test_no_plan_is_not_an_error(self):
        with mock.patch.object(llm, "chat_json", side_effect=ValueError("x")):
            self.assertIsNone(E.plan("u", "m", "t", log=quiet))
        self.assertEqual(E.note(None), "")


class Stage(unittest.TestCase):
    def test_comes_on_where_its_named_not_on_the_hook_and_other_holds_go(self):
        out = E.stage(["My washing machine hates me.", "[sad, hold: an invisible air, +washing_machine enter] It growled.",
                       "So I hugged the washing machine."], "washing_machine", log=quiet)
        self.assertNotIn("+", out[0])
        self.assertEqual(out[1], "[sad] It growled.")
        self.assertIn("+washing_machine appear object", out[2])


class Editor(unittest.TestCase):
    def verdicts(self, *marks):
        return mock.patch.object(llm, "chat_json", side_effect=[
            {"about": "a", "problem": "p", "ending": "none", "lines": m, "why": {"2": "jumps"}} for m in marks])

    def test_a_good_script_is_left_alone(self):
        with self.verdicts([1, 1, 0, 1]):                     # one in four: fine, whatever it says about the ending
            lines, v = E.edit("u", "m", "t", LINES, lambda *_: self.fail("no rewrite"), log=quiet)
        self.assertEqual((lines, v["weak"]), (LINES, False))

    def test_a_broken_one_is_rewritten_and_the_better_kept(self):
        new, asked = ["x"] * 4, []
        with self.verdicts([1, 0, 0, 0], [1, 1, 1, 1]):
            lines, v = E.edit("u", "m", "t", LINES, lambda now, n: asked.append(n) or new, log=quiet)
        self.assertEqual((lines, v["weak"]), (new, False))
        self.assertIn("line 2: jumps", asked[0])
        with self.verdicts([1, 1, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]):       # worse rewrites: the first one stays
            lines, v = E.edit("u", "m", "t", LINES, lambda *_: new, log=quiet)
        self.assertEqual((lines, v["weak"]), (LINES, True))

    def test_no_answer_changes_nothing(self):
        with mock.patch.object(llm, "chat_json", side_effect=OSError("off")):
            self.assertEqual(E.edit("u", "m", "t", LINES, None, log=quiet), (LINES, None))


class Best(unittest.TestCase):
    def test_batch_renders_only_the_best_and_hides_weak_ideas(self):
        calls = []

        def call(base, method, path, body=None, timeout=0):
            calls.append((method, path, body))
            if path == "/api/ai/script":
                return {"script": f"Line about {body['title']}", "set": "cafe", "lines": [],
                        **({"weak": True, "why": "x"} if "weak" in body["title"] else {})}
            if path == "/api/autodirect":
                return {"set": "cafe", "start": "front", "shots": [{}], "cast": {}}
            return {"id": "j1"}

        ideas = [{"id": n, "topic": n, "template": "what_if", "titles": [f"What if {n}?"]} for n in ("weak_one", "two", "three")]
        ideas.append({"id": "weak_star", "topic": "weak_star", "titles": ["What if weak_star?"], "starred": True})
        with tempfile.TemporaryDirectory() as d:
            spec = Path(d) / "s.json"
            spec.write_text(json.dumps({"base": "b", "ideas": ideas, "best": 1, "length": "short"}))
            with mock.patch.object(batch, "call", call), mock.patch.object(batch, "title_fits", return_value=True), \
                    mock.patch.object(batch, "title_ok", return_value=True), mock.patch("builtins.print"), \
                    mock.patch.object(llm, "chat_json", return_value={"better": 2, "why": "funnier"}):
                batch.main(str(spec))
        self.assertEqual(sum(p == "/api/render" for _, p, _ in calls), 1)
        ep = next(b for m, p, b in calls if m == "PUT" and "/episodes/" in p)
        self.assertEqual((ep["title"], ep["batch"]["part"], ep["batch"]["of"]), ("What if three?", 1, 1))
        self.assertEqual([p for m, p, _ in calls if "/api/ideas/" in p], ["/api/ideas/weak_one"])


class Preamble(unittest.TestCase):
    def test_here_comes_is_a_line(self):
        self.assertEqual(llm_lines._clean_lines("Here's the script:\nHere comes the goose.\nSure, I'll wait."),
                         ["Here comes the goose.", "Sure, I'll wait."])


if __name__ == "__main__":
    unittest.main()
