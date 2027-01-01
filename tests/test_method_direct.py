"""The method, sub-part B: method videos are staged, filmed by their staging's cameras, and the camera drifts
(pipeline/method.py, web/make_web.py direct_script). Old kinds direct exactly as before.
python -m unittest discover tests"""
import contextlib
import hashlib
import io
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
import sfx  # noqa: E402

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


@contextlib.contextmanager
def moods_as_before():
    """Each mood its one move and face, as before 2026-12-28 (direct_story.vary_moves), and a meow for a word, as before
    2027-01-01: the snapshots pin everything else."""
    meow = list(sfx.SLOTS["meow"])
    meow[2] = "meow mew nya nyaa"
    with mock.patch("direct_story.vary_moves", lambda shots, *a, **k: [s.pop("_auto", None) for s in shots]), \
            mock.patch.dict(sfx.SLOTS, meow=tuple(meow)):
        yield


class OldKinds(unittest.TestCase):
    # taken before sub-part B (20a278b): three old kinds, Story mode on and off
    SNAPSHOT = {("mini_story", True): "0bdd2456e759b61a", ("mini_story", False): "0bdd2456e759b61a",
                ("top_five", True): "a5f5aa0b78393c88", ("top_five", False): "b7cddee7e5285c54",
                ("deep_theory", True): "bc60b30fa0b4b182", ("deep_theory", False): "c6f47882a46604a9"}

    def test_direct_unchanged(self):
        for (kind, simple), want in self.SNAPSHOT.items():
            with moods_as_before():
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

    def test_the_title_s_thing_is_shown_on_a_line_of_hers(self):
        def ai(url, model, system, user, *a, **k):
            if system == visuals.TOPIC:
                return {"thing": "keyboard", "picture": "a grey keyboard", "kind": "object"}
            return fake_ai(jobs=("her",) * 3, picks={})(url, model, system, user)
        script = "Hello you.\nMy keyboard is warm.\nI like it.\nGood night."
        res, _ = run(script, staging="stage", title="Why cats love a keyboard", ai=ai)
        self.assertEqual([(s["job"], (s.get("visual") or {}).get("subject")) for s in res["shots"][:3]],
                         [("her", None), ("thing", "a grey keyboard"), ("her", None)])

    def test_the_title_s_thing_leaves_a_comparison_and_a_number_alone(self):
        def direct(script, jobs, picks):
            def ai(url, model, system, user, *a, **k):
                if system == visuals.TOPIC:
                    return {"thing": "cats", "picture": "a fluffy cat", "kind": "animal"}
                return fake_ai(jobs=jobs, picks=picks)(url, model, system, user)
            return run(script, staging="stage", title="Why do cats purr?", ai=ai)[0]
        bars = {"2": {"kind": "bars", "word": "heavier", "relation": "more", "bars": [{"label": "cat"}, {"label": "mouse"}]}}
        for job in ("comparison", "her"):            # (also when the AI didn't see the comparison)
            res = direct("Hello there.\nA cat is heavier than a mouse.\nMy cat naps.", ("her", job, "her"), bars)
            two, three = res["shots"][1:3]
            self.assertEqual((two["act"]["state"], two["act"]["visual"]["kind"]), ("left", "bars"), job)
            self.assertEqual(res["cast"]["act_balance_scale"]["names"], ["cat", "mouse"])
            self.assertEqual((three["job"], three["visual"]["subject"]), ("thing", "a fluffy cat"))
        number = {"2": {"kind": "number", "word": "16", "value": 16, "unit": "hours"}}
        res = direct("Hello there.\nMy cat sleeps 16 hours.\nSo lazy.", ("her", "her"), number)
        self.assertEqual([(s.get("visual") or {}).get("kind") for s in res["shots"]], [None, "number", None])

    def test_a_picture_picked_for_a_line_of_hers_stays(self):
        ball = {"kind": "icon", "word": "ball", "subject": "a red ball"}
        picks = {"2": ball, "3": {**ball, "word": "hat", "subject": "a red hat"}}
        script = "Hello you.\nThe ball is red.\nI miss that hat.\nGood night."
        with contextlib.redirect_stdout(io.StringIO()) as said:
            res, _ = run(script, staging="stage", ai=fake_ai(jobs=("her", "her", "feeling", "her"), picks=picks))
        self.assertEqual([(s["job"], bool(s.get("visual"))) for s in res["shots"]],
                         [("her", False), ("thing", True), ("feeling", False), ("her", False)])
        self.assertIn("line 3: its picture is left out, it is a feeling", said.getvalue())
        mine = {"script": script, "set": "auto", "title": "x", "template": "method", "cast": {}, "mine": {"The ball is red.": "her"}}
        with mock.patch("llm.chat_json", fake_ai(jobs=("thing",) * 4, picks=picks)), mock.patch.object(method, "last_staging", return_value=""):
            shot = make_web.direct_script(mine, "reuse", True)[0]["shots"][1]
        self.assertEqual((shot["job"], shot.get("visual")), ("her", None))              # (a job you set by hand)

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
        for st, light in (("stage", "stage"), ("face_to_face", "sunset"), ("on_location", "sunset")):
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
        script = "I like rain.\nI read a lot.\nI hum songs.\n[hold: coffee] I drink my coffee.\nI sip it.\nI like books.\nI read more."
        res, _ = run(script, staging="face_to_face", ai=fake_ai(jobs=("her",) * 7))
        cams = [s["camera"] for s in res["shots"]]
        selfies = [k for k, c in enumerate(cams) if c == "selfie"]
        self.assertGreaterEqual(len(selfies), 2, cams)
        self.assertFalse({3, 4} & set(selfies), cams)                      # never while the coffee is in her hand
        self.assertFalse(any(b - a == 1 for a, b in zip(selfies, selfies[1:])), cams)
        self.assertTrue(any(e.get("do") == "hold" for e in res["shots"][3]["events"]))

    def test_the_hook_in_the_staging_s_first_view(self):
        for st in ("on_location", "face_to_face"):
            res, _ = run(staging=st)
            self.assertEqual(res["shots"][0]["camera"], method.STAGING_CAMS[st][0], st)
        for script in (SCRIPT, "[surprised] " + SCRIPT):                     # on stage: the hook close-up, pushing in
            res, _ = run(script, staging="stage")
            self.assertEqual((res["shots"][0]["camera"], res["shots"][0]["move"]), ("closeup", "push_in"), script)
            self.assertEqual(res["shots"][1]["move"], "glide")
        for first in ("[+rosie enter] Rosie: Hi there, nya.", "[+mom enter] Mom: Your cat is on the table.", "[wide, glide] My cat is a menace."):
            res, _ = run(first + "\n" + SCRIPT, staging="stage", ai=fake_ai(jobs=("her",) * 7))
            self.assertNotEqual(res["shots"][0].get("move"), "push_in", first)           # only the hook pushes in
            self.assertNotIn("_hook", res["shots"][0])
        res, _ = run(staging="together")                                     # alone yet: no profile two-shot
        self.assertEqual(res["shots"][0]["camera"], "medium")
        res, _ = run("[closeup] " + SCRIPT, staging="stage")
        self.assertEqual(res["shots"][0]["camera"], "closeup")              # your camera

    def test_two_feelings_in_a_row_are_not_the_same_close_up(self):
        res, _ = run(staging="stage", ai=fake_ai(jobs=("her", "feeling", "feeling")))
        self.assertEqual([s["camera"] for s in res["shots"][2:4]], ["closeup", "dramatic"])

    def test_on_location_starts_where_the_script_goes(self):
        script = "I lost my keys again.\nI looked everywhere.\n[@ park] Then I checked the park.\nThe squirrels had them."
        res, _ = run(script, staging="on_location", ai=fake_ai(jobs=("her",) * 4))
        self.assertEqual(res["set"], "park")

    def test_the_staging_s_cameras_win_over_a_line_s_mood(self):
        script = "I like my room.\nWhat a great happy day!\nI am so scared of spiders!\nThis makes me so angry!\nI am so sad and alone.\nI read a lot."
        moods = [autodirect.mood_of(ln) for ln in script.splitlines()]
        self.assertGreaterEqual(len(set(moods)), 4, moods)
        for st in ("stage", "on_location"):
            kw = method.direct_kwargs(st, "x")
            with mock.patch("llm.chat_json", side_effect=OSError("no AI")), mock.patch.object(autodirect, "eye_contact"):   # (its cap on side views stays)
                shots = autodirect.direct(script, "r_theatre_stage", None, {}, "reuse", title="x", **kw)["shots"]
                old = autodirect.direct(script, "r_theatre_stage", None, {}, "reuse", title="x", **{**kw, "cams_first": False})["shots"]
            cams = [s["camera"] for s in shots[1:]]
            self.assertEqual([c for c in cams if c not in kw["cams"]], [], (st, cams))
            self.assertNotEqual(cams, [s["camera"] for s in old[1:]])        # (a kind with cams of its own, Cosy explainer: as before)

    def test_a_wave_or_a_point_is_seen_from_the_front(self):
        for st in method.READY:
            for n in range(5):                  # wherever it falls in the cameras' turn
                script = "\n".join(["I like tea."] * (n + 1) + ["[point] Look at this one.", "[wave] Hello out there."])
                kw = method.direct_kwargs(st, "x")
                with mock.patch("llm.chat_json", side_effect=OSError("no AI")):
                    shots = autodirect.direct(script, "r_theatre_stage", None, {}, "reuse", title="x", **kw)["shots"]
                for s in shots[-2:]:
                    self.assertIn(s["action"], ("point", "wave"))
                    self.assertNotIn(s["camera"], autodirect.SHOW_NEVER, (st, n, s))

    def test_mostly_not_straight_on(self):
        duo = "[+mom enter] Mom: Your cat sleeps all day.\nShe sleeps 16 hours a day.\nMom: That is lazy.\nShe has a tiny red ball.\nBut then she sat on my keyboard.\nIs she smarter than me?"
        for st in ("stage", "on_location", "together"):
            res, _ = run(duo if st == "together" else SCRIPT, staging=st)
            n = sum(s["camera"] in STRAIGHT for s in res["shots"][st == "stage":])      # (the stage's hook is a close-up)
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
                        else "push_in" if s["job"] == "question" or st == "stage" and s is res["shots"][0] else None)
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


def ai_all(job):
    """Every line the AI labels gets this job."""
    def chat_json(url, model, system, user, *a, **k):
        if system == method.JOBS_ASK:
            return {"jobs": [job] * len([ln for ln in user.splitlines() if ln.strip()])}
        raise OSError("no AI in tests")
    return chat_json


# the checker's cases (2026-12-18): what the script or the director gave a camera that means something
NASTY = {
    "sit": ("[sit] I sit on my couch all day.\nNobody calls me anymore.\nMy plants are judging me.\nI water them sometimes.", "face_to_face", "her"),
    "trip_feeling": ("I walked into class so proud.\n[do: trip] And I fell flat on my face.\nEveryone saw it.\nI want to vanish.", "face_to_face", "feeling"),
    "trip_stage": ("I walked into class so proud.\n[do: trip] And I fell flat on my face.\nEveryone saw it.\nI want to vanish.", "stage", "her"),
    "walk": ("[walk_to door] I walk to the door slowly.\nSomeone is knocking.\nIt is very late.\nWho could it be?", "face_to_face", "feeling"),
    "hold": ("[hold: coffee] Coffee is my only friend.\nIt never lets me down.\nUnlike my alarm.\nWhy do I even sleep?", "face_to_face", "feeling"),
    "hug": ("I missed my mom so much.\n[hug mom] She finally came home.\nShe brought cookies.\nBest day ever.", "face_to_face", "feeling"),
    "quake": ("It was a calm morning.\nThen a huge earthquake shook the city.\nEverything fell down.\nI hid under the table.", "face_to_face", "feeling"),
    "blast": ("It was a calm morning.\nThen the old oven exploded.\nEverything burned.\nI hid under the table.", "face_to_face", "feeling"),
    "jump": ("[jump] I passed my exam!\nI studied for weeks.\nNo more books.\nParty time.", "face_to_face", "her"),
    "show": ("[show: engine] This is an engine.\nIt burns fuel.\nThe pistons go up.\nThat is all.", "face_to_face", "feeling"),
    "phone": ("[phone: lock] My phone lights up.\nIt is my ex.\nI ignore it.\nGood choice.", "face_to_face", "feeling"),
    "cutaway": ("[cutaway: a volcano] The volcano woke up.\nLava everywhere.\nI ran away.\nNever again.", "face_to_face", "feeling"),
}


class Nasty(unittest.TestCase):
    def shots(self, name, apply=True):
        script, st, job = NASTY[name]
        if apply:
            return run(script, staging=st, ai=ai_all(job))[0]["shots"]
        kw = method.direct_kwargs(st, "x")              # what the director alone gave
        with mock.patch("llm.chat_json", side_effect=OSError("no AI")):
            return autodirect.direct(script, method.STAGING_SETS[st][0], None, {}, "reuse", title="x", **kw)["shots"]

    def test_meaningful_cameras_stay(self):
        for name in NASTY:
            before, after = self.shots(name, False), self.shots(name)
            for b, a in zip(before, after):
                fixed = (a.get("big") or a.get("action") in ("trip", "sit", "jump", "walk_to", "hug") or a.get("show") or a.get("cutaway")
                         or a.get("phone") or a.get("hug") or a.get("seat"))
                if fixed:
                    self.assertEqual(a["camera"], b["camera"], (name, a))

    def test_falls_and_big_events_are_filmed_whole(self):
        for name in ("trip_feeling", "trip_stage"):
            fall = next(s for s in self.shots(name) if s.get("action") == "trip")
            self.assertEqual((fall["camera"] in ("wide", "medium"), fall["move"]), (True, "static"), name)
        for name in ("quake", "blast"):
            big = next(s for s in self.shots(name) if s.get("big"))
            self.assertNotIn(big["camera"], ("closeup", "dramatic", "selfie"), name)

    def test_no_selfie_where_it_needs_room(self):
        for name in NASTY:
            for s in self.shots(name):
                if s["camera"] == "selfie":
                    self.assertFalse(s.get("show") or s.get("action") in ("sit", "jump") or s.get("seat")
                                     or s.get("action") in __import__("direct_story").ROOMY, (name, s))

    def test_arrivals_are_not_profile_or_selfie(self):
        script = "I am waiting for my friend.\n[+rosie enter] Rosie: Sorry I am late!\nYou are always late.\nRosie: Coffee is on me."
        for st in (None, "together", "face_to_face"):
            s = run(script, staging=st, ai=ai_all("her"))[0]["shots"]
            first = next(k for k, x in enumerate(s) if any(e.get("who") == "rosie" for e in x.get("events") or []))
            for x in s[:first + 1]:
                self.assertNotIn(x["camera"], ("face_off", "selfie"), (st, x))


class TimeWords(unittest.TestCase):
    def test_not_a_place(self):
        for t in ("Today we talk about cats.", "I'll be back in a minute.", "Back in my room I sat down."):
            self.assertFalse(method.TIME_RX.search(t), t)
        for t in ("Yesterday I went out.", "Back in 1990 it was different.", "At midnight it moved.", "Last night I heard it."):
            self.assertTrue(method.TIME_RX.search(t), t)


class LastStaging(unittest.TestCase):
    def test_stops_at_the_newest_method_video_and_reads_few(self):
        import os
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            for n, ep in enumerate([{"template": "method", "staging": "stage"}, {"template": "method"}] + [{"title": "old"}] * 80):
                f = Path(d) / f"e{n:03}.json"
                f.write_text(json.dumps(ep), encoding="utf-8")
                os.utime(f, (1000 + n, 1000 + n))           # the first is the oldest
            opened = []
            real = Path.read_text
            with mock.patch.object(Path, "read_text", lambda self, *a, **k: opened.append(self) or real(self, *a, **k)):
                self.assertEqual(method.last_staging(d), "")   # 80 newer old videos: past the cap
            self.assertLessEqual(len(opened), method.LAST_SCAN)
            for n in range(2, 82):
                os.utime(Path(d) / f"e{n:03}.json", (10, 10))
            self.assertEqual(method.last_staging(d), "")        # the newest method video has no staging yet


class Skips(unittest.TestCase):
    def test_text_only_fields(self):
        self.assertIn("job", run_episode.SHOT_SKIP)
        self.assertTrue({"shape", "staging", "staging_scores"} <= run_episode.PICTURE_SKIP)
        self.assertNotIn("drift", run_episode.PICTURE_SKIP)


if __name__ == "__main__":
    unittest.main()
