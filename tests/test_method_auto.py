"""The method in videos made without you (sub-part F): only after three approved method videos, then about half of
them, spread over the stagings; Stats and learning count stagings like kinds.  python -m unittest discover tests"""
import json
import random
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
sys.path.insert(0, str(ROOT / "web"))
import autopick  # noqa: E402
import batch  # noqa: E402
import learn  # noqa: E402
import method  # noqa: E402
import templates  # noqa: E402
import weekly  # noqa: E402

# tests never read your "Good method video" approvals (output/method_ok.json): a file that isn't there
_NO_OK = mock.patch.object(method, "OK_FILE", Path(__file__).resolve().parent / "_none" / "method_ok.json")
setUpModule, tearDownModule = _NO_OK.start, _NO_OK.stop


OFF = ({}, 0, False)            # learning has no say
OLD = [k for k in templates.TEMPLATES if k not in templates.INTERNAL]


def ready(yes):
    return mock.patch.object(method, "ready", return_value=yes)


def picks(n, recent, rng, stagings=()):
    """n picks one after another, as rounds of auto-make make them (each round sees the ones before)."""
    recent, stagings, out = list(recent), list(stagings), []
    for _ in range(n):
        it = weekly.pick({"ideas": []}, 1, recent, OLD, rng=rng, stagings=stagings, made=recent)[0]
        out.append(it)
        recent.insert(0, it["template"])
        if it.get("staging"):
            stagings.insert(0, it["staging"])
    return out


class Gate(unittest.TestCase):
    def test_ready_without_the_file_writes_nothing(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "method_ok.json"
            self.assertFalse(method.ready(p))
            self.assertFalse(p.exists())

    def test_wants_method(self):
        three = ["method"] * 3 + ["what_if"] * 7
        five = ["method"] * 5 + ["what_if"] * 5
        with ready(True):
            self.assertTrue(autopick.wants_method(three))
            self.assertFalse(autopick.wants_method(five))
            self.assertTrue(autopick.wants_method([]))
        with ready(False):
            self.assertFalse(autopick.wants_method(three))
            self.assertFalse(autopick.wants_method([]))

    def test_not_ready_picks_as_before(self):
        with ready(False), mock.patch.object(learn, "model", return_value=OFF):
            got = picks(30, [], random.Random(4))
        self.assertNotIn("method", {i["template"] for i in got})
        self.assertFalse(any("staging" in i for i in got))

    def test_ready_half_and_half(self):
        with ready(True), mock.patch.object(learn, "model", return_value=OFF), \
                mock.patch.object(autopick, "recent_stagings", return_value=[]):
            got = picks(40, OLD[:10], random.Random(2))
            self.assertEqual(weekly.pick({"ideas": []}, 1, [], OLD, made=["method"] * 3 + OLD[:7])[0]["template"], "method")
            self.assertNotEqual(weekly.pick({"ideas": []}, 1, [], OLD, made=["method"] * 5 + OLD[:5])[0]["template"], "method")
        kinds = Counter(i["template"] for i in got)
        self.assertEqual(kinds["method"], 20)
        old = [c for k, c in kinds.items() if k != "method"]
        self.assertLessEqual(max(old), 2 * min(old))                      # the old half: today's even mix
        st = Counter(i["staging"] for i in got if i["template"] == "method")
        self.assertEqual(set(st), {"stage", "on_location", "face_to_face", "desk"})  # together comes with a co-star
        # (a desk wish without a source is dropped by method.stage: tests/test_desk.py)
        self.assertLessEqual(max(st.values()), 2 * min(st.values()))
        self.assertFalse(any("staging" in i for i in got if i["template"] != "method"))

    def test_the_half_counts_only_videos_made_without_you(self):
        auto = [("pov", False)] * 5 + [("method", False)] * 5      # newest first
        with ready(True), mock.patch.object(learn, "model", return_value=OFF), \
                mock.patch.object(autopick, "recent_stagings", return_value=[]), \
                mock.patch.object(autopick, "recent_videos", return_value=auto) as rv:
            got = weekly.pick({"ideas": []}, 4, ["what_if"] * 10, OLD)        # (recent: hand-picked ideas too)
        rv.assert_called_once_with(auto=True)
        self.assertEqual([i["template"] == "method" for i in got], [False, True, True, True])

    def test_no_brain_rot_on_method_videos(self):
        got = weekly.roll_brainrot([{"template": "method"}, {"template": "pov"}], 100)
        self.assertEqual([bool(i.get("brainrot")) for i in got], [False, True])

    def test_your_ideas_keep_their_kind(self):
        db = {"ideas": [{"id": "a", "topic": "cats", "template": "pov", "source": "mine"}]}
        with ready(True), mock.patch.object(learn, "model", return_value=OFF):
            self.assertEqual(weekly.pick(db, 1, [], OLD, stagings=[])[0]["template"], "pov")

    def test_no_random_card_for_method_videos(self):
        with ready(True), mock.patch.object(learn, "model", return_value=OFF), \
                mock.patch.object(autopick, "recent_stagings", return_value=[]), \
                mock.patch.object(autopick, "co_star_ids", return_value=[]), mock.patch.object(weekly, "regulars", return_value=[]):
            spec = weekly.spec_for({"count": 3, "random_chance": 100}, {"ideas": []}, "b", False, recent=["what_if"] * 10)
        meth = [i for i in spec["ideas"] if i["template"] == "method"]
        self.assertTrue(meth)
        self.assertFalse(any(i.get("random") for i in meth))

    def test_recent_stagings(self):
        with tempfile.TemporaryDirectory() as d:
            for name, ep in (("a_120101011", {"template": "method", "staging": "stage", "idle": True}),
                             ("b_120101021", {"template": "method", "staging": "together", "batch": {"auto": True}}),
                             ("c_120101031", {"template": "pov", "idle": True}),
                             ("d_120101041", {"template": "method", "staging": "on_location"})):      # made by hand
                (Path(d) / f"{name}.json").write_text(json.dumps(ep), encoding="utf-8")
            self.assertEqual(autopick.recent_stagings(folder=Path(d)), ["together", "stage"])

    def test_settings_says_so(self):
        js = (ROOT / "web" / "js" / "settings.js").read_text(encoding="utf-8")
        self.assertIn("Uses the method after", js)
        self.assertIn('"/api/method"', js)


class Wish(unittest.TestCase):
    """method.stage takes auto-make's staging when it fits; yours, two speakers and the last one's rule still win."""
    def stage(self, jobs, want, last="", script="One.\nTwo.\nThree."):
        b = {"script": script, "set": "cafe", "title": "Cats", "template": "method", "shape": "story"}
        if want:
            b["want_staging"] = want
        with mock.patch.object(method, "label", return_value=list(jobs)), \
                mock.patch.object(method, "last_staging", return_value=last):
            return method.stage(b, {}, {"url": "", "model": ""}, log=lambda *a: None)["staging"]

    def test_wish_taken_when_it_fits(self):
        self.assertEqual(self.stage(["her", "thing", "her"], "stage"), "stage")
        self.assertEqual(self.stage(["her", "thing", "her"], "face_to_face"), "face_to_face")

    def test_wish_not_taken_when_it_doesnt(self):
        plain = self.stage(["her", "her", "her"], None)
        self.assertEqual(self.stage(["her", "her", "her"], "stage"), plain)        # nothing for the stage: score 0
        self.assertEqual(self.stage(["her", "thing", "her"], "stage", last="stage"),
                         self.stage(["her", "thing", "her"], None, last="stage"))  # never twice in a row
        self.assertEqual(self.stage(["her"] * 3, "together"), plain)              # together needs two speakers
        self.assertEqual(self.stage(["her", "talk"], "stage", script="Ann: Hi.\nYes [+ann enter]."),
                         self.stage(["her", "talk"], None, script="Ann: Hi.\nYes [+ann enter]."))

    def test_kept_staging_wins(self):
        b = {"script": "One.", "set": "cafe", "title": "Cats", "template": "method", "staging": "on_location",
             "want_staging": "stage"}
        with mock.patch.object(method, "label", return_value=["thing"]), mock.patch.object(method, "last_staging", return_value=""):
            self.assertEqual(method.stage(b, {}, {"url": "", "model": ""}, log=lambda *a: None)["staging"], "on_location")


class Batch(unittest.TestCase):
    def run_batch(self, d_extra=None, build=True):
        calls = []

        def fake_call(base, verb, path, body=None, timeout=0):
            calls.append((verb, path, body))
            if path == "/api/ai/script":
                return {"script": "A gear turns. [show: gear]\nThat's it.", "set": "auto", "shape": "explainer"}
            if path == "/api/autodirect":
                return {"set": "r_lab", "start": "front", "shots": [{"line": "A gear turns.", "show": "gear"}],
                        "shape": "explainer", "staging": "stage", "staging_scores": {"stage": 2}, "drift": True, **(d_extra or {})}
            return {"id": "job1"}

        ideas = [{"id": "a", "topic": "gears", "template": "method", "staging": "stage", "titles": ["How do gears work?"]}]
        with tempfile.TemporaryDirectory() as tmp:
            spec = Path(tmp) / "spec.json"
            spec.write_text(json.dumps({"base": "http://x", "ideas": ideas, "best": 1}), encoding="utf-8")
            with mock.patch.object(batch, "call", fake_call), mock.patch.object(batch, "report", lambda *a: None), \
                    mock.patch.object(batch, "choose", lambda written, *a, **k: written), \
                    mock.patch.object(batch.FC, "applies", return_value=False), \
                    mock.patch.object(batch.llm, "title_tells", return_value=False), \
                    mock.patch.object(batch, "title_fits", return_value=True), \
                    mock.patch.object(autopick, "wants_sentences", return_value=build), mock.patch("builtins.print"):
                batch.main(spec)
        direct = next(c[2] for c in calls if c[1] == "/api/autodirect")
        ep = next(c[2] for c in calls if c[0] == "PUT")
        return direct, ep

    def test_a_method_item(self):
        direct, ep = self.run_batch()
        self.assertEqual((direct["template"], direct["shape"], direct["want_staging"]), ("method", "explainer", "stage"))
        self.assertIn("[show: gear]", direct["script"])                        # the explainer keeps its 3D model
        self.assertEqual(ep["shots"][0]["show"], "gear")
        self.assertEqual((ep["template"], ep["staging"], ep["shape"]), ("method", "stage", "explainer"))
        self.assertEqual(ep["captions"]["style"], "build")                    # Big sentence text for about half

    def test_the_void_stays_quiet(self):
        _, ep = self.run_batch({"captions": {"style": "phrase"}})
        self.assertEqual(ep["captions"]["style"], "phrase")

    def test_old_items_ask_for_no_staging(self):
        calls = []

        def fake_call(base, verb, path, body=None, timeout=0):
            calls.append((verb, path, body))
            if path == "/api/ai/script":
                return {"script": "Hook line here.", "set": "cafe"}
            if path == "/api/autodirect":
                return {"set": "cafe", "start": "front", "shots": [{"line": "Hook line here."}]}
            return {"id": "job1"}

        with tempfile.TemporaryDirectory() as tmp:
            spec = Path(tmp) / "spec.json"
            spec.write_text(json.dumps({"base": "http://x", "ideas": [
                {"id": "b", "topic": "moon", "template": "top_five", "titles": ["What are the 5 oddest moons?"]}]}), encoding="utf-8")
            with mock.patch.object(batch, "call", fake_call), mock.patch.object(batch, "report", lambda *a: None), \
                    mock.patch("builtins.print"):
                batch.main(spec)
        self.assertNotIn("want_staging", next(c[2] for c in calls if c[1] == "/api/autodirect"))


if __name__ == "__main__":
    unittest.main()
