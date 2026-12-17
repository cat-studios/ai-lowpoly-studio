"""The feature tests of pictures on cue, directed as the studio does it.  python -m unittest discover tests"""
import contextlib
import copy
import io
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "pipeline"), str(ROOT / "tests")]
import autodirect  # noqa: E402
import feature_tests as FT  # noqa: E402
import run_episode as R  # noqa: E402
import sentence_text as ST  # noqa: E402
import templates  # noqa: E402
import visuals  # noqa: E402

PLACE = {"pictures": "float", "board": "surface", "stage": "surface"}


def saved(name):
    """(id, episode) as feature_tests saves it, without a studio: nothing is sent, Story mode's directing."""
    put = []

    def call(base, method, path, body=None, **k):
        if path == "/api/autodirect":
            pace = {**templates.pacing(body["template"], beats_on=True), "simple": True, "teaser": False, "deadpan": False, "move_every": 0}
            return {"set": body["set"], **autodirect.direct(body["script"], body["set"], body["start"], {}, "reuse", speakers={},
                                                            title=body["title"], **pace)}
        if method == "PUT":
            put.append((path.rsplit("/", 1)[1], copy.deepcopy(body)))
        return []
    with mock.patch.object(FT, "call", call), contextlib.redirect_stdout(io.StringIO()):
        FT.make(name, FT.TESTS[name], "", None, (None, None), render=False)
    return put[0]


class FeatureVisuals(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.eps = {name: saved(name) for name in PLACE}

    def test_every_picture_is_in_its_sentence(self):
        for name, (eid, ep) in self.eps.items():
            self.assertEqual(eid, f"zz_test_{name}")
            texts = [t for _, _, t in visuals.lines(ep["shots"])]
            self.assertEqual(len(texts), len(FT.TESTS[name]["script"].splitlines()), name)
            self.assertEqual(sum("visual" in s for s in ep["shots"]), len(FT.TESTS[name]["visuals"]))
            for a, b, text in visuals.lines(ep["shots"]):
                v = ep["shots"][a].get("visual")
                if v:
                    with self.subTest(name, line=text):
                        self.assertEqual(visuals.clean(v, text), v)        # only words and numbers she says
                        self.assertFalse(any(map(visuals._busy, ep["shots"][a:b])))      # no card or thing in it too

    def test_what_they_are_there_for(self):
        kinds = {n: [v["kind"] for v in FT.TESTS[n]["visuals"].values()] for n in PLACE}
        self.assertEqual(set(kinds["pictures"]), set(visuals.KINDS))
        self.assertTrue(any(v.get("cross") for v in FT.TESTS["pictures"]["visuals"].values()))
        self.assertEqual([FT.TESTS[n]["set"] for n in ("board", "stage")], ["r_classroom", "r_theatre_stage"])
        self.assertEqual([ST.is_on(ep["captions"]) for _, ep in self.eps.values()], [False, False, True])
        shots = self.eps["stage"][1]["shots"]
        big = [any(r in ("big", "stamp") for r in ST.roles(t.split(), R.FILLER)) for a, _, t in visuals.lines(shots)
               if not shots[a].get("visual")]
        self.assertTrue(any(big))

    def test_each_one_shows_on_its_word_where_the_test_is_for(self):
        for name, (_, ep) in self.eps.items():
            ep = copy.deepcopy(ep)
            for s in ep["shots"]:
                n = len((s.get("line") or "").split())
                s.update(lead=0.0, talk=n * 0.4, word_t=[k * 0.4 for k in range(n)], duration=n * 0.4 + 0.25)
            with mock.patch.object(visuals, "draw", return_value="assets/visuals/x.png"), contextlib.redirect_stdout(io.StringIO()):
                R.embed_set(ep)
                R.make_visuals(ep)
            for a, b, text in visuals.lines(ep["shots"]):
                v = ep["shots"][a].get("visual")
                if not v:
                    continue
                with self.subTest(name, line=text):
                    on = [s for s in ep["shots"][a:b] if s.get("visual_on")]
                    self.assertTrue(on)
                    self.assertEqual({s["visual_on"]["place"] for s in on}, {PLACE[name]})
                    k = next(k for k, w in enumerate(on[0]["line"].split()) if visuals._said(v["word"], w))
                    self.assertLessEqual(on[0]["visual_on"]["t0"], on[0]["word_t"][k] + 0.001)
                    self.assertGreaterEqual(sum(s["visual_on"]["t1"] - s["visual_on"]["t0"] for s in on), 1.19)
                    if PLACE[name] == "surface":
                        self.assertEqual({s["camera"] for s in on}, {"screen"})


if __name__ == "__main__":
    unittest.main()
