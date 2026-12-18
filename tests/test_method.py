"""The method (part 4 of "one method"): a script picks its own shape (pipeline/method.py).
python -m unittest discover tests"""
import random
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "pipeline"), str(ROOT / "web")]
import autopick  # noqa: E402
import learn  # noqa: E402
import method  # noqa: E402
import templates  # noqa: E402
import weekly  # noqa: E402

OFF = ({}, 0, False)            # learning has no say


def shape(title, others=(), answer=None):
    """(the shape, how many AI calls)"""
    calls = []

    def chat_json(*a, **k):
        calls.append(a)
        if isinstance(answer, BaseException):
            raise answer
        return answer
    with mock.patch.object(method.llm, "chat_json", chat_json):
        got = method.pick_shape(title, list(others), None, "u", "m", log=lambda *a: None)
    return got, len(calls)


class Shapes(unittest.TestCase):
    def test_a_numbered_title_is_a_list_without_the_ai(self):
        for t in ("Top 5 weirdest cat facts", "7 signs your cat is plotting something", "The 3 worst places to nap",
                  "Top ten snacks for a rainy day", "Top 25 snacks", "5 reasons to never trust a goose", "10 mistakes I made",
                  "The 3 worst naps", "The 5 weirdest neighbours", "The 4 biggest lies about cats"):
            self.assertEqual(shape(t, answer=AssertionError("asked the AI")), ("list", 0), t)

    def test_a_number_that_is_not_a_count_is_not_a_list(self):
        for t in ("100 years of sleeping cats", "3 am thoughts about the fridge", "Three Little Pigs retold", "12 Angry Men",
                  "8 Mile", "3 Body Problem", "13 ghosts", "9 lives explained", "2 cats 1 box", "Seven Wonders of the world", "1 weird trick",
                  "1 thing I hate", "The 1 rule", "Top 1 snack", "The 1 best day"):
            self.assertEqual(shape(t, answer={"shape": "story"})[1], 1, t)

    def test_a_co_star_makes_a_conversation(self):
        self.assertEqual(shape("Who ate the last cookie?", [{"name": "Rosie"}], AssertionError("asked")), ("conversation", 0))

    def test_otherwise_one_ai_call(self):
        for ans in ("explainer", "fakeout", "story", "list", " Fakeout. "):
            self.assertEqual(shape("Why is the sky blue?", answer={"shape": ans}), (ans.strip(" .").lower(), 1))

    def test_anything_else_is_a_story(self):
        for ans in ({"shape": "musical"}, {"shape": ["list"]}, {"jobs": "thing"}, "list", None, OSError("down"),
                    TimeoutError(), {"shape": "conversation"}):        # (a chat needs someone to talk with)
            self.assertEqual(shape("Why is the sky blue?", answer=ans), ("story", 1), ans)

    def test_every_shape_has_a_kind_and_rules(self):
        self.assertEqual(set(method.SHAPE_KIND), set(method.SHAPES))
        self.assertEqual(set(method.SHAPE_RULES), set(method.SHAPES))
        self.assertTrue(all(k in templates.TEMPLATES for k in method.SHAPE_KIND.values()))
        self.assertEqual(method.SHAPE_RULES["story"], "")
        self.assertIn("[walk_off]", method.SHAPE_RULES["fakeout"])


class InternalKind(unittest.TestCase):
    def test_the_method_is_a_kind(self):
        self.assertIn("method", templates.TEMPLATES)
        self.assertEqual(templates.INTERNAL, {"method"})
        self.assertEqual(templates.get("method")["name"], "The method")

    def test_auto_make_never_picks_it(self):
        made = [k for k in templates.TEMPLATES if k != "method"] * 3            # everything made lately but the method
        with mock.patch.object(learn, "model", return_value=OFF):
            got = weekly.pick({"ideas": []}, 10, made, rng=random.Random(1))
            self.assertNotIn("method", {i["template"] for i in got})
            with mock.patch.object(autopick, "co_star_ids", return_value=[]), mock.patch.object(weekly, "regulars", return_value=[]):
                spec = weekly.spec_for({"count": 3}, {"ideas": []}, "b", False, recent=made)
        self.assertNotIn("method", {i["template"] for i in spec["ideas"]})

    def test_no_topic_fits_it(self):
        for it in ({"topic": "cats"}, {"topic": "cats", "template": "method"}, {"topic": "cats", "template": "method", "source": "mine"}):
            self.assertNotIn("method", autopick.fitting_kinds(it))


if __name__ == "__main__":
    unittest.main()
