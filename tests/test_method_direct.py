"""The method, sub-part B: method videos are staged, filmed by their staging's cameras, and the camera drifts
(pipeline/method.py, web/make_web.py direct_script). Old kinds direct exactly as before.
python -m unittest discover tests"""
import hashlib
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "pipeline"), str(ROOT / "web")]
import autodirect  # noqa: E402
import catalog  # noqa: E402
import make_web  # noqa: E402
import method  # noqa: E402
import run_episode  # noqa: E402
import templates  # noqa: E402
import visuals  # noqa: E402

OLD_SCRIPT = """Did you know my cat sleeps 16 hours a day?
[closeup] That is more than I sleep.
[@ park] Yesterday I took her to the park.
But she refused to walk, nya.
[hold: coffee] So I drank coffee instead.
Is she smarter than me?"""


def old_direct(kind, simple):
    pace = templates.pacing(kind)
    if simple:
        pace.update(simple=True, teaser=False, deadpan=False, move_every=0)
    with mock.patch("llm.chat_json", side_effect=OSError("no AI in tests")):
        res = autodirect.direct(OLD_SCRIPT, "cafe", None, {}, "reuse", title="My lazy cat", **pace)
    return hashlib.sha256(json.dumps(res, sort_keys=True).encode()).hexdigest()[:16]


class OldKinds(unittest.TestCase):
    # taken before sub-part B (20a278b): three old kinds, Story mode on and off
    SNAPSHOT = {("mini_story", True): "0bdd2456e759b61a", ("mini_story", False): "0bdd2456e759b61a",
                ("top_five", True): "a5f5aa0b78393c88", ("top_five", False): "b7cddee7e5285c54",
                ("deep_theory", True): "bc60b30fa0b4b182", ("deep_theory", False): "c6f47882a46604a9"}

    def test_direct_unchanged(self):
        for (kind, simple), want in self.SNAPSHOT.items():
            self.assertEqual(old_direct(kind, simple), want, (kind, simple))


STRAIGHT = {"waist", "medium", "closeup"}
SCRIPT = """My cat is a tiny menace, nya.
She sleeps 16 hours a day.
She has a tiny red ball she loves.
It is bigger than a grape and smaller than an apple.
But then she sat on my keyboard.
Is she smarter than me?"""
JOBS = ["her", "number", "thing", "comparison", "twist", "question"]


def fake_ai(jobs=("her", "thing", "comparison"), picks=None):
    """llm.chat_json for the method: its jobs, visuals.choose's picks, anything else down."""
    def chat_json(url, model, system, user, *a, **k):
        if system == method.JOBS_ASK:
            return {"jobs": list(jobs)}
        if system == visuals.SYSTEM:
            return picks if picks is not None else {
                "2": {"kind": "number", "word": "16", "value": 16, "unit": "hours"},
                "3": {"kind": "icon", "word": "ball", "subject": "a red ball"},
                "6": {"kind": "words", "word": "smarter", "text": "smarter"}}
        raise OSError("no AI in tests")
    return chat_json


def run(script=SCRIPT, staging=None, set_id="auto", title="My lazy cat", shape="story", ai=None, last=""):
    """Directed the first time; staging = the one the method picks."""
    b = {"script": script, "set": set_id, "title": title, "template": "method", "shape": shape, "cast": {}}
    pick = mock.patch.object(method, "pick_staging", return_value=staging) if staging else mock.patch.object(method, "JOBS", method.JOBS)
    with mock.patch("llm.chat_json", ai or fake_ai()), mock.patch.object(method, "last_staging", return_value=last), \
            mock.patch.object(make_web.S, "load_character", return_value={"name": "Mika"}), pick:
        res, pace, _ = make_web.direct_script(b, "reuse", True)
    return res, pace


class Kwargs(unittest.TestCase):
    def test_direct_kwargs(self):
        for st in method.READY:
            kw = method.direct_kwargs(st, "Why cats nap")
            self.assertEqual((kw["beat_words"], kw["simple"]), (0, True))
            self.assertEqual(kw["cams"], [c for c in method.STAGING_CAMS[st] if c != "selfie"])     # (apply puts the selfie on)
            self.assertFalse(kw.get("calm") or kw.get("weather"))
        kw = method.direct_kwargs("on_location", "The deadly flood of 1910")
        self.assertEqual((kw["calm"], kw["line_voice"], kw["weather"]),
                         (True, templates.TEMPLATES["deep_theory"]["direct"]["line_voice"], ["rain"]))
        kw = method.direct_kwargs("stage", "The deadly flood of 1910")
        self.assertTrue(kw["calm"])
        self.assertNotIn("weather", kw)                            # indoors: no rain

    def test_stage_sets_have_a_board(self):
        for sid in method.STAGING_SETS["stage"]:
            ep = {"set": sid, "title": "x"}
            run_episode.embed_set(ep)
            self.assertTrue(visuals.surface_of(ep.get("set_recipe")), sid)
        for sids in method.STAGING_SETS.values():
            self.assertTrue(all(s in catalog.all_sets() for s in sids), sids)


class Directed(unittest.TestCase):
    def test_one_shot_a_line_each_with_its_job(self):
        res, _ = run(staging="stage")
        self.assertEqual([s["job"] for s in res["shots"]], JOBS)
        self.assertEqual((res["staging"], res["shape"]), ("stage", "story"))
        self.assertEqual(set(res["staging_scores"]), set(method.STAGINGS))
        self.assertIn(res["set"], method.STAGING_SETS["stage"])

    def test_pictures_only_for_numbers_comparisons_and_things(self):
        res, _ = run(staging="stage")
        shown = {s["job"]: s["visual"]["kind"] for s in res["shots"] if s.get("visual")}
        self.assertEqual(shown, {"number": "number", "thing": "icon"})     # (the question: nothing)

    def test_directed_again_no_new_pictures(self):
        res, _ = run(staging="stage")
        first = [s.get("visual") for s in res["shots"]]
        b = {"script": SCRIPT, "set": res["set"], "title": "My lazy cat", "template": "method", "shape": "story",
             "staging": res["staging"], "cast": {}}
        with mock.patch("llm.chat_json", fake_ai()), mock.patch.object(make_web.S, "load_character", return_value={}):
            again = make_web.direct_script(b, "reuse", True)[0]
        self.assertTrue(any(first))
        self.assertFalse(any(s.get("visual") for s in again["shots"]))       # the page carries yours over
        self.assertEqual(again["staging"], "stage")

    def test_feelings_and_the_question_are_close(self):
        res, _ = run(staging="stage", ai=fake_ai(jobs=("her", "feeling", "comparison")))
        s = res["shots"]
        self.assertEqual(s[2]["camera"], "closeup")
        self.assertEqual((s[-1]["camera"], s[-1]["move"]), ("closeup", "push_in"))

    def test_the_twist_changes_the_light_and_the_next_line_goes_back(self):
        for st, light in (("stage", "stage"), ("face_to_face", "stage"), ("on_location", "sunset")):
            res, _ = run(staging=st)
            s = res["shots"]
            self.assertEqual((s[4]["light"], s[5]["light"]), (light, "lights_on"), st)

    def test_a_held_thing_is_waist_or_wider(self):
        for n in range(4):                  # wherever it falls in the cameras' turn
            script = "\n".join(["I wake up.", "I yawn.", "I stretch.", "I sigh."][:n] + ["[hold: coffee] I drink my coffee."])
            res, _ = run(script, staging="face_to_face", ai=fake_ai(jobs=("feeling",) * (n + 1)))
            s = res["shots"][-1]
            self.assertTrue(any(e.get("do") == "hold" for e in s.get("events") or []), s)
            self.assertNotIn(s["camera"], ("closeup", "dramatic", "macro"), (n, s))

    def test_face_to_face_selfies_never_while_holding(self):
        script = "I wake up.\nI yawn.\nI stretch.\n[hold: coffee] I drink my coffee.\nI sip it.\nI sigh.\nI yawn again."
        res, _ = run(script, staging="face_to_face", ai=fake_ai(jobs=("her",) * 7))
        cams = [s["camera"] for s in res["shots"]]
        self.assertEqual([k for k, c in enumerate(cams) if c == "selfie"], [0, 2, 6], cams)   # never while the coffee is in her hand
        self.assertTrue(any(e.get("do") == "hold" for e in res["shots"][3]["events"]))

    def test_the_hook_in_the_staging_s_first_view(self):
        for st in method.READY:
            res, _ = run(staging=st)
            self.assertEqual(res["shots"][0]["camera"], method.STAGING_CAMS[st][0], st)
        res, _ = run("[closeup] " + SCRIPT, staging="stage")
        self.assertEqual(res["shots"][0]["camera"], "closeup")              # your camera

    def test_two_feelings_in_a_row_are_not_the_same_close_up(self):
        res, _ = run(staging="stage", ai=fake_ai(jobs=("her", "feeling", "feeling")))
        self.assertEqual([s["camera"] for s in res["shots"][2:4]], ["closeup", "dramatic"])

    def test_on_location_starts_where_the_script_goes(self):
        script = "I lost my keys again.\nI looked everywhere.\n[@ park] Then I checked the park.\nThe squirrels had them."
        res, _ = run(script, staging="on_location", ai=fake_ai(jobs=("her",) * 4))
        self.assertEqual(res["set"], "park")

    def test_mostly_not_straight_on(self):
        for st in ("stage", "on_location", "together"):
            res, _ = run(staging=st)
            n = sum(s["camera"] in STRAIGHT for s in res["shots"])
            self.assertLess(n, len(res["shots"]) / 2, (st, [s["camera"] for s in res["shots"]]))

    def test_talk_is_a_two_shot(self):
        script = "[+mom enter] Mom: Why is the cat on the table?\nShe thinks she is a lamp.\nMom: That is not a lamp.\nIt is now, nya."
        res, _ = run(script, ai=fake_ai(jobs=("her", "feeling")))
        self.assertEqual(res["staging"], "together")
        talk = [s for s in res["shots"] if s["job"] == "talk"]
        self.assertEqual(len(talk), 2)
        self.assertTrue(all(s.get("both") and s["camera"] in ("face_off", "medium", "wide") for s in talk), talk)

    def test_your_set_and_your_cameras_win(self):
        res, _ = run(SCRIPT.replace("She has", "[low] She has").replace("She sleeps", "[low] She sleeps"), staging="face_to_face", set_id="park")
        self.assertEqual(res["set"], "park")
        self.assertEqual(res["shots"][2]["camera"], "low")

    def test_on_location_follows_the_script_places(self):
        script = "[@ park] I took my cat out.\nShe hated the grass.\n[@ cafe] So we went for a coffee.\nShe liked it there."
        res, _ = run(script, staging="on_location", ai=fake_ai(jobs=("feeling", "her")))
        self.assertEqual(res["set"], "park")
        self.assertEqual([s.get("set") for s in res["shots"]], [None, None, "cafe", "cafe"])

    def test_a_staging_is_picked_when_none_is_given(self):
        res, _ = run(last="on_location")
        self.assertIn(res["staging"], method.READY)
        self.assertEqual(res["staging"], method.pick_staging(res["staging_scores"], "on_location", 1))

    def test_ai_down(self):
        res, _ = run(ai=mock.Mock(side_effect=OSError("down")))
        self.assertEqual([s["job"] for s in res["shots"]], ["her", "number", "her", "her", "twist", "question"])
        self.assertIn(res["staging"], method.READY)

    def test_old_kinds_get_nothing_new(self):
        with mock.patch("llm.chat_json", fake_ai()), mock.patch.object(make_web.S, "load_character", return_value={"name": "Mika"}):
            res, _, _ = make_web.direct_script({"script": SCRIPT, "set": "cafe", "title": "x", "template": "mini_story",
                                                "cast": {}}, "reuse", True)
        self.assertFalse({"staging", "staging_scores", "shape", "drift"} & set(res))
        self.assertFalse(any("job" in s or "visual" in s for s in res["shots"]))


class Drift(unittest.TestCase):
    def test_one_slow_move_a_line(self):
        script = SCRIPT.replace("She has a tiny", "[walk_to] She has a tiny").replace("But then", "[trip] But then")
        for st in method.READY:
            res, _ = run(script, staging=st)
            self.assertIs(res["drift"], True)
            for s in res["shots"]:
                want = ("static" if s.get("action") == "trip" else "follow" if s.get("action") == "walk_to"
                        else "push_in" if s["job"] == "question" else None)
                if want:
                    self.assertEqual(s["move"], want, (st, s))
                else:
                    self.assertIn(s["move"], method.DRIFTS[st], (st, s))
            moves = [s["move"] for s in res["shots"] if s["job"] in ("her", "number", "thing", "comparison")]
            self.assertNotIn("static", moves)
            self.assertNotIn("shake", moves)

    def test_in_turn(self):
        shots = [{"line": "a"}, {"line": "b", "cutaway": "a cat"}, {"line": "c"}, {"line": "d"}]
        method.drift(shots, "on_location")
        self.assertEqual([s.get("move") for s in shots], ["orbit", None, "glide", "follow"])
        method.drift(shots, "on_location", calm=True)              # a serious video: no orbiting
        self.assertEqual([s.get("move") for s in shots], ["glide", None, "follow", "glide"])

    def test_a_quake_still_shakes(self):
        shots = [{"line": "a", "move": "shake", "big": "quake"}, {"line": "b", "move": "shake"}]
        method.drift(shots, "stage")
        self.assertEqual([s["move"] for s in shots], ["shake", "glide"])

    def test_old_videos_have_no_drift(self):
        with mock.patch("llm.chat_json", fake_ai()), mock.patch.object(make_web.S, "load_character", return_value={}):
            res = make_web.direct_script({"script": SCRIPT, "set": "cafe", "title": "x", "template": "what_if"}, "reuse", True)[0]
        self.assertNotIn("drift", res)

    def test_blender_reads_it(self):
        code = (ROOT / "pipeline" / "blender_build.py").read_text(encoding="utf-8")
        self.assertTrue('DRIFT = bool(EP.get("drift"))' in code and "DRIFT_SOFT = 0.5" in code)


class Skips(unittest.TestCase):
    def test_text_only_fields(self):
        self.assertIn("job", run_episode.SHOT_SKIP)
        self.assertTrue({"shape", "staging", "staging_scores"} <= run_episode.PICTURE_SKIP)
        self.assertNotIn("drift", run_episode.PICTURE_SKIP)


if __name__ == "__main__":
    unittest.main()
