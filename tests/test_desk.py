"""Part 5 Desk, sub-part C: the method picks Desk (a script from a source, with numbers she says that are in it), seats her at
Desk Corner, plans her mood, the fact cards and the ticker. The other four stagings and old videos don't change.
python -m unittest discover tests"""
import hashlib
import json
import random
import sys
import unittest
from collections import Counter
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "pipeline"), str(ROOT / "web"), str(ROOT / "tests")]
import autopick  # noqa: E402
import catalog  # noqa: E402
import desk  # noqa: E402
import learn  # noqa: E402
import make_web  # noqa: E402
import method  # noqa: E402
import test_method_direct as TD  # noqa: E402

_NO_OK = mock.patch.object(method, "OK_FILE", Path(__file__).resolve().parent / "_none" / "method_ok.json")
setUpModule, tearDownModule = _NO_OK.start, _NO_OK.stop

SRC = {"url": "https://en.wikipedia.org/wiki/Cat", "title": "Cat",
       "text": "Cats sleep 16 hours a day. A ball is bigger than a grape. Cats are small."}
DUO = ("[+mom enter] Mom: Your cat sleeps all day.\nShe sleeps 16 hours a day.\nMom: That is lazy.\n"
                     "She has a tiny red ball.\nBut then she sat on my keyboard.\nIs she smarter than me?")
PLANETS = {"url": "https://en.wikipedia.org/wiki/Exoplanet", "title": "Exoplanet",
           "text": "As of 2024 there are 5,600 confirmed exoplanets. About 1 in 5 Sun-like stars has an Earth-sized planet "
                   "in its habitable zone. The nearest one is 4.2 light-years away."}
PLANET_SCRIPT = """Planets outside our solar system are everywhere.
We have found 5,600 of them so far.
About 1 in 5 stars like the Sun has an Earth-sized one.
Some are bigger than Jupiter.
One is made of diamond.
The nearest is 4.2 light-years away.
Would you move there?"""
PLANET_JOBS = ["her", "number", "number", "comparison", "thing", "number", "question"]


def run(script=TD.SCRIPT, staging=None, src=None, shape="story", last="", ai=None, set_id="auto", **extra):
    b = {"script": script, "set": set_id, "title": "My lazy cat", "template": "method", "shape": shape, "cast": {}, **extra}
    if src:
        b["source"] = src
    pick = mock.patch.object(method, "pick_staging", return_value=staging) if staging else mock.patch.object(method, "JOBS", method.JOBS)
    with mock.patch("llm.chat_json", ai or TD.fake_ai()), mock.patch.object(method, "last_staging", return_value=last), \
            mock.patch.object(make_web.S, "load_character", return_value={"name": "Mika"}), pick, mock.patch("builtins.print"):
        res, _, _ = make_web.direct_script(b, "reuse", True)
    return res


def digest(res):
    res = json.loads(json.dumps(res))
    (res.get("staging_scores") or {}).pop("desk", None)            # (desk's own score is new: the rest must not move)
    return hashlib.sha256(json.dumps(res, sort_keys=True).encode()).hexdigest()[:16]


class Backed(unittest.TestCase):
    def test_numbers_said_and_in_the_source(self):
        text = PLANETS["text"]
        self.assertEqual(desk.backed("We have found 5,600 of them so far.", text, "Exoplanets"), [5600])
        self.assertEqual(desk.backed("The nearest is 4.2 light-years away.", text), [4.2])
        self.assertEqual(desk.backed("We have found 7,000 of them.", text), [])           # not in the source
        self.assertEqual(desk.backed("We found 5,600 and 9,000 more.", text), [])         # one is wrong: the line fails
        self.assertEqual(desk.backed("Planets are everywhere.", text), [])
        self.assertEqual(desk.backed("We have found 5,600 of them.", ""), [])             # no source, no card
        self.assertEqual(desk.backed("[closeup] We have found 5,600 of them.", text), [5600])

    def test_cards_counts_lines(self):
        self.assertEqual(desk.cards(PLANET_SCRIPT.splitlines(), PLANETS["text"], "Exoplanets"), 3)
        self.assertEqual(desk.cards(PLANET_SCRIPT.splitlines(), "", "Exoplanets"), 0)


class Scoring(unittest.TestCase):
    def test_others_unchanged_by_cards(self):
        rng = random.Random(5)
        for _ in range(20):
            jobs = [rng.choice(method.JOBS) for _ in range(rng.randint(0, 8))]
            shape = rng.choice(method.SHAPES)
            base = method.score(jobs, shape)
            for cards in (0, 1, 3):
                got = method.score(jobs, shape, cards)
                self.assertEqual({k: v for k, v in got.items() if k != "desk"}, {k: v for k, v in base.items() if k != "desk"})

    def test_desk_score(self):
        self.assertEqual(method.score(["number"] * 3, "explainer")["desk"], 0)                 # no cards: never
        self.assertEqual(method.score(["number", "number", "thing", "thing"], "explainer", 2)["desk"], 9)
        self.assertEqual(method.score(["number", "number", "thing", "thing"], "explainer", 2)["stage"], 8)
        sc = method.score(["number", "thing", "thing", "thing"], "explainer", 1)
        self.assertEqual((sc["desk"], sc["stage"]), (6, 8))
        self.assertEqual(method.pick_staging(sc, "", 1), "stage")
        sc = method.score(["number", "number", "thing", "thing"], "explainer", 2)
        self.assertEqual(method.pick_staging(sc, "", 1), "desk")
        self.assertEqual(method.pick_staging(sc, "desk", 1), "stage")                         # never twice in a row
        self.assertEqual(method.pick_staging(sc, "", 2), "together")                          # two speakers
        self.assertIn("desk", method.READY)

    def test_staged_from_the_source(self):
        jobs = mock.patch.object(method, "label", return_value=list(PLANET_JOBS))
        b = {"script": PLANET_SCRIPT, "set": "auto", "title": "Exoplanets", "template": "method", "shape": "explainer"}
        with jobs, mock.patch.object(method, "last_staging", return_value=""):
            got = method.stage(b, {}, {"url": "", "model": ""}, log=lambda *a: None, source=PLANETS)
            self.assertEqual((got["staging"], got["set"]), ("desk", "r_desk_corner"))
            self.assertEqual(got["scores"]["desk"], 3 * 3 + 1 + 2)
            for src in (None, {**PLANETS, "text": "Planets are round."}):                     # no source, none of its numbers
                got = method.stage(b, {}, {"url": "", "model": ""}, log=lambda *a: None, source=src)
                self.assertEqual(got["scores"]["desk"], 0)
                self.assertNotEqual(got["staging"], "desk")
            got = method.stage({**b, "set": "park"}, {}, {"url": "", "model": ""}, log=lambda *a: None, source=PLANETS)
            self.assertEqual(got["scores"]["desk"], 0)                                        # your own place: no desk there
            for want in ("desk", "stage"):                                                    # auto-make's wish
                got = method.stage({**b, "want_staging": want}, {}, {"url": "", "model": ""}, log=lambda *a: None, source=None)
                self.assertNotEqual(got["staging"], "desk", want)
            got = method.stage({**b, "want_staging": "desk"}, {}, {"url": "", "model": ""}, log=lambda *a: None, source=PLANETS)
            self.assertEqual(got["staging"], "desk")


class Directed(unittest.TestCase):
    def ai(self):
        return TD.fake_ai(jobs=("comparison", "thing"), picks={})

    def test_desk_from_the_source(self):
        res = run(PLANET_SCRIPT, src=PLANETS, shape="explainer", ai=self.ai())
        self.assertEqual((res["staging"], res["set"]), ("desk", "r_desk_corner"))
        for s in res["shots"]:
            self.assertEqual(s.get("seat"), "desk", s)
            self.assertIn(s["camera"], method.STAGING_CAMS["desk"], s)
            self.assertFalse(s.get("set") or s.get("to"), s)
        self.assertEqual(res["shots"][0]["camera"], "desk_close")
        self.assertEqual((res["shots"][-1]["camera"], res["shots"][-1]["move"]), ("desk_close", "push_in"))
        self.assertTrue(all(s["move"] in method.DRIFTS["desk"] for s in res["shots"]))

    def test_an_idea_page_of_a_story_is_no_source(self):
        res = run(PLANET_SCRIPT, src=PLANETS, shape="story", ai=self.ai(), source_idea=True)
        self.assertNotEqual(res["staging"], "desk")
        self.assertEqual(res["staging_scores"]["desk"], 0)

    def test_no_walks_no_place_changes_holds_wider(self):
        script = ("[@ park] We have found 5,600 of them so far.\n[closeup] The nearest is 4.2 light-years away.\n"
                  "[walk_to front] I would go there now.\n[hold: coffee] I drink to that.")
        res = run(script, staging="desk", src=PLANETS, ai=self.ai())
        self.assertEqual(res["set"], "r_desk_corner")
        for s in res["shots"]:
            self.assertEqual(s.get("seat"), "desk")
            self.assertNotIn(s.get("action"), catalog.MOVE_ANIMS)
            self.assertFalse(s.get("set") or s.get("to"), s)
        held = next(s for s in res["shots"] if any(e.get("do") == "hold" for e in s.get("events") or []))
        self.assertEqual(held["camera"], "desk_front")                                       # frame_holds: wider
        self.assertEqual(res["shots"][1]["camera"], "desk_close")                            # her close-up, at the desk
        self.assertEqual(res["shots"][2]["action"], "idle")

    def test_a_cutaway_stays_a_cutaway(self):
        script = "We have found 5,600 of them so far.\n[cutaway: telescope] A telescope found them.\nWould you move there?"
        res = run(script, staging="desk", src=PLANETS, ai=self.ai())
        cut = [s for s in res["shots"] if s.get("cutaway")]
        self.assertTrue(cut)
        self.assertFalse(any(s.get("seat") for s in cut))


class Unchanged(unittest.TestCase):
    # method directing of the other stagings, taken before sub-part C (b4e4e56): the same with or without a source
    SNAPSHOT = {"stage|story": "6c2521bb61d70ca8", "stage|explainer": "ddd2528d9c2099b6",
                "on_location|story": "21b87128fd9e2520", "on_location|explainer": "b19c587c6b8dff50",
                "face_to_face|story": "1d7c5842641aab85", "face_to_face|explainer": "bbdb9717b4572c52",
                "together|story": "1cc2e2874b229145", "together|explainer": "2ef4a3b223845e01"}
    PICKED = {("story", ""): "stage", ("story", "stage"): "on_location", ("explainer", ""): "stage",
              ("explainer", "stage"): "face_to_face"}

    def test_other_stagings_same(self):
        for key, want in self.SNAPSHOT.items():
            st, shape = key.split("|")
            for src in (None, SRC):
                res = run(DUO if st == "together" else TD.SCRIPT, staging=st, src=src, shape=shape)
                self.assertEqual(digest(res), want, (key, bool(src)))

    def test_no_source_picks_as_before(self):
        for (shape, last), want in self.PICKED.items():
            res = run(TD.SCRIPT, shape=shape, last=last)
            self.assertEqual(res["staging"], want)
            self.assertEqual(digest(res), self.SNAPSHOT[f"{want}|{shape}"])
            self.assertEqual(res["staging_scores"]["desk"], 0)

    def test_old_kinds_send_and_get_nothing_new(self):
        with mock.patch("llm.chat_json", TD.fake_ai()), mock.patch.object(make_web.S, "load_character", return_value={}):
            res, _, _ = make_web.direct_script({"script": TD.SCRIPT, "set": "cafe", "title": "x", "template": "mini_story",
                                                "cast": {}, "source": SRC}, "reuse", True)
        self.assertFalse({"staging", "desk_news"} & set(res))
        self.assertFalse(any("seat" in s or "fact" in s for s in res["shots"]))


class Measure(unittest.TestCase):
    def test_desk_is_front_on_by_design(self):
        eps = [{"staging": "stage", "shots": [{"camera": "side"}, {"camera": "waist"}]},
               {"staging": "desk", "shots": [{"camera": "desk_close"}, {"camera": "desk_front"}, {"camera": "screen"}]}]
        self.assertEqual(method.measure(eps)["straight"], 0.5)
        self.assertEqual(method.measure(eps)["stagings"], 2)
        self.assertIn("desk_close", method.STRAIGHT)


class AutoMake(unittest.TestCase):
    def test_desk_is_asked_for_too(self):
        rng = random.Random(3)
        with mock.patch.object(learn, "model", return_value=({}, 0, False)):
            got, recent = [], []
            for _ in range(40):
                st = autopick.next_staging(recent, rng)
                got.append(st)
                recent.insert(0, st)
        n = Counter(got)
        self.assertEqual(set(n), {"stage", "on_location", "face_to_face", "desk"})
        self.assertLessEqual(max(n.values()), 2 * min(n.values()))

    def test_page_and_batch_send_the_source(self):
        js = (ROOT / "web" / "js" / "create.js").read_text(encoding="utf-8")
        start = js.index("const makeShots")
        self.assertIn("source: source()", js[start:js.index("});", start)])
        self.assertIn('desk: "Desk"', (ROOT / "web" / "js" / "method.js").read_text(encoding="utf-8"))
        batch_src = (ROOT / "pipeline" / "batch.py").read_text(encoding="utf-8")
        self.assertIn('direct_req["source"]', batch_src)


if __name__ == "__main__":
    unittest.main()
