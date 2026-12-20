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

# tests never read your "Good method video" approvals (output/method_ok.json): a file that isn't there
_NO_OK = mock.patch.object(method, "OK_FILE", Path(__file__).resolve().parent / "_none" / "method_ok.json")
setUpModule, tearDownModule = _NO_OK.start, _NO_OK.stop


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

    def test_a_mystery_idea_is_never_an_explainer(self):
        def pick(ans, mystery=True):
            with mock.patch.object(method.llm, "chat_json", return_value={"shape": ans}):
                return method.pick_shape("What does the radio want?", [], None, "u", "m", log=lambda *a: None,
                                         mystery=mystery)
        self.assertEqual(pick("explainer"), "story")
        self.assertEqual(pick("explainer", mystery=False), "explainer")
        self.assertEqual(pick("fakeout"), "fakeout")                              # the AI's other picks stay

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


def label(lines, speakers=(), answer=None):
    """(the jobs, the lines sent to the AI)"""
    sent = []

    def chat_json(url, model, system, user, *a, **k):
        sent.append(user)
        if isinstance(answer, BaseException):
            raise answer
        return answer(user) if callable(answer) else answer
    with mock.patch.object(method.llm, "chat_json", chat_json):
        got = method.label(list(lines), set(speakers), "u", "m", log=lambda *a: None)
    return got, sent


class Jobs(unittest.TestCase):
    LINES = ["My cat sleeps 16 hours a day.",                   # number
             "Rosie: That is lazy.",                            # talk
             "[@ park] We took her to the park.",               # place
             "Yesterday she ignored a pigeon.",                 # place (a time word)
             "But then she caught a leaf.",                     # twist
             "She looked so proud of it.",                      # AI
             "Is she smarter than us?"]                         # question

    def test_code_first_then_one_ai_call_for_the_rest(self):
        got, sent = label(self.LINES, {"rosie"}, {"jobs": ["feeling"]})
        self.assertEqual(got, ["number", "talk", "place", "place", "twist", "feeling", "question"])
        self.assertEqual(len(sent), 1)
        self.assertIn("proud", sent[0])
        for said in ("16 hours", "lazy", "park", "pigeon", "leaf", "smarter"):
            self.assertNotIn(said, sent[0])                    # lines code labelled are never sent

    def test_talk_only_when_she_speaks_too(self):
        got, _ = label(["Rosie: Hi.", "Rosie: Bye."], {"rosie"}, {"jobs": ["her", "her"]})
        self.assertNotIn("talk", got)

    def test_a_list_number_is_no_figure(self):
        got, _ = label(["Number 3: a cat in a box.", "One day I sat down."], (), {"jobs": ["thing", "her"]})
        self.assertEqual(got, ["thing", "her"])

    def test_the_question_is_only_the_last_line(self):
        got, _ = label(["Why is the sky blue?", "Nobody knows."], (), {"jobs": ["her", "her"]})
        self.assertEqual(got, ["her", "her"])

    def test_nothing_sent_when_code_knows_all(self):
        got, sent = label(["It took 300 years.", "Is that long?"], answer=AssertionError("asked"))
        self.assertEqual((got, sent), (["number", "question"], []))

    def test_a_bad_answer_makes_her(self):
        lines = ["A cat sat.", "It was a box.", "Bigger than a car."]
        for ans in ({"jobs": "thing"}, {"jobs": ["thing"]}, {"jobs": ["thing", "x", "comparison", "her"]}, None, "thing",
                    OSError("down"), TimeoutError(), {"job": ["thing", "thing", "thing"]}):
            self.assertEqual(label(lines, answer=ans)[0], ["her"] * 3, ans)
        self.assertEqual(label(lines, answer={"jobs": ["thing", "sandwich", " Comparison "]})[0], ["thing", "her", "comparison"])

    def test_every_job_has_a_label(self):
        self.assertEqual(set(method.JOB_TEXT), set(method.JOBS))
        self.assertEqual(method.JOB_TEXT["number"], "a number: number on screen")


class Staging(unittest.TestCase):
    def test_weights_and_score(self):
        self.assertEqual(method.READY, ("stage", "on_location", "face_to_face", "together", "desk"))
        sc = method.score(["number", "thing", "place", "her"], "story")
        self.assertEqual(sc, {"stage": 4, "on_location": 5, "face_to_face": 1, "together": 0, "desk": 0})   # (no cards: tests/test_desk.py)
        self.assertEqual(method.score([], "fakeout")["face_to_face"], 4)

    def test_pick(self):
        sc = {"stage": 4, "on_location": 5, "face_to_face": 1, "together": 0, "desk": 0}
        self.assertEqual(method.pick_staging(sc, "", 1), "on_location")          # the desk only with cards (part 5)
        self.assertEqual(method.pick_staging(sc, "on_location", 1), "stage")     # not twice in a row
        # not twice in a row: one speaker's script can always be told on the stage or on location
        self.assertEqual(method.pick_staging({**sc, "stage": 0, "face_to_face": 0}, "on_location", 1), "stage")
        self.assertEqual(method.pick_staging({"face_to_face": 5}, "face_to_face", 1), "stage")
        self.assertEqual(method.pick_staging(sc, "", 2), "together")
        self.assertEqual(method.pick_staging(dict.fromkeys(sc, 0), "", 1), "face_to_face")
        self.assertEqual(method.pick_staging(dict.fromkeys(sc, 0), "face_to_face", 1), "stage")
        self.assertEqual(method.pick_staging(sc, "together", 2), "together")      # two speakers: nothing else

    def test_last_staging(self):
        import json
        import os
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(method.last_staging(d), "")
            for n, (name, ep) in enumerate((("a", {"staging": "stage"}), ("b", {"staging": "together"}), ("c", {"title": "old"}))):
                f = Path(d) / f"{name}.json"
                f.write_text(json.dumps(ep), encoding="utf-8")
                os.utime(f, (1000 + n, 1000 + n))
            (Path(d) / "d.json").write_text("{broken", encoding="utf-8")
            self.assertEqual(method.last_staging(d), "together")


class Measure(unittest.TestCase):
    def ep(self, staging, cams, scores=None):
        return {"staging": staging, "staging_scores": scores or {}, "shots": [{"camera": c} for c in cams]}

    def test_measure(self):
        eps = [self.ep("stage", ["side", "waist", "low", "wide"]),
               self.ep("stage", ["closeup", "medium"], {"stage": 4, "face_to_face": 1}),          # face to face fitted too
               self.ep("together", ["face_off", "side"]),
               self.ep("together", ["medium", "side"], {"together": 0}),                          # nothing else fitted
               {"title": "old", "shots": [{"camera": "waist"}, {"camera": "wide", "cutaway": "x"}]}]
        self.assertEqual(method.measure(eps), {"straight": 0.455, "stagings": 2, "repeats": 1})

    def test_empty(self):
        self.assertEqual(method.measure([]), {"straight": 0.0, "stagings": 0, "repeats": 0})


if __name__ == "__main__":
    unittest.main()
