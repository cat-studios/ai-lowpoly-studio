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

W = "https://en.wikipedia.org/wiki/Prize"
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
    res.pop("dress", None)                                         # (nor by part 7's things in the room: test_dress.py)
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

    def test_a_number_in_a_name_or_a_date_counts_nothing(self):
        text = ("The Orbit 8 Pro Max Gen 7 has 8 cores. It came out on June 5. In 1969 it began, and in June 1969 it flew. Only 12 people "
                "came. A Model 3 costs 500 dollars. In winter 40 people left. Some 40 Americans stayed. The jPhone 17 has 7 fans.")
        for line, want in (("The Orbit 8 Pro Max Gen 7 is out!", []), ("The 8 Pro is hot.", []), ("Gen 7 has 8 cores.", [8]),
                           ("The Gen 7 has 7 fans.", [7]), ("jPhone 17 is out.", []), ("It was June 5.", []), ("In June 1969 it flew.", [1969]),
                           ("In 1969 it began.", [1969]), ("Wow! Only 12 people came.", [12]), ("It's 12 people!", [12]),
                           ("Model 3 costs 500 dollars.", [500]), ("In Paris 40 people left.", [40]), ("40 Americans stayed.", [40])):
            self.assertEqual(desk.backed(line, text), want, line)
        shot = {"line": "The Gen 7 has 7 fans, the Orbit 8 Pro 8 cores.", "fact": {"values": ["7"]}}
        self.assertEqual(desk.card_of({"source": {"text": text}}, shot)[0]["values"], ["7", "8"])
        shot["line"] = "The Orbit 8 Pro has 7 fans and 8 cores."                   # the fans first, not the name's 8
        self.assertEqual(desk.card_of({"source": {"text": text}}, shot)[0]["values"], ["7", "8"])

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
                "face_to_face|story": "bb928a0dd0c8e0b9", "face_to_face|explainer": "3faf5c3b80376c80",
                "together|story": "1cc2e2874b229145", "together|explainer": "2ef4a3b223845e01"}
    PICKED = {("story", ""): "stage", ("story", "stage"): "on_location", ("explainer", ""): "stage",
              ("explainer", "stage"): "face_to_face"}

    def test_other_stagings_same(self):
        for key, want in self.SNAPSHOT.items():
            st, shape = key.split("|")
            for src in (None, SRC):
                with TD.moods_as_before():
                    res = run(DUO if st == "together" else TD.SCRIPT, staging=st, src=src, shape=shape)
                self.assertEqual(digest(res), want, (key, bool(src)))

    def test_no_source_picks_as_before(self):
        for (shape, last), want in self.PICKED.items():
            with TD.moods_as_before():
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
    def asks(self, sourced, n=40):
        rng = random.Random(3)
        with mock.patch.object(learn, "model", return_value=({}, 0, False)):
            got, recent = [], []
            for _ in range(n):
                st = autopick.next_staging(recent, rng, sourced=sourced)
                got.append(st)
                recent.insert(0, st)
        return Counter(got)

    def test_desk_only_for_ideas_with_a_page(self):
        n = self.asks(True)
        self.assertEqual(set(n), {"stage", "on_location", "face_to_face", "desk"})
        self.assertLessEqual(max(n.values()), 2 * min(n.values()))
        n = self.asks(False, 60)
        self.assertEqual(set(n), {"stage", "on_location", "face_to_face"})
        self.assertLessEqual(max(n.values()) - min(n.values()), 3, n)

    def test_weekly_asks_desk_for_page_ideas_only(self):
        import weekly
        ideas = {"ideas": [{"id": f"i{k}", "topic": f"topic {k}", "source": "wikipedia", "url": f"https://en.wikipedia.org/wiki/T{k}"}
                           for k in range(30)]}
        old = [k for k in __import__("templates").TEMPLATES if k not in __import__("templates").INTERNAL]
        with mock.patch.object(method, "ready", return_value=True), mock.patch.object(learn, "model", return_value=({}, 0, False)), \
                mock.patch.object(autopick, "recent_stagings", return_value=[]):
            got = weekly.pick(ideas, 12, [], old, rng=random.Random(1), stagings=[], made=[])
        st = [i["staging"] for i in got if i["template"] == "method"]
        self.assertIn("desk", st)

    def test_page_and_batch_send_the_source(self):
        js = (ROOT / "web" / "js" / "create.js").read_text(encoding="utf-8")
        start = js.index("const shotsFrom")
        self.assertIn("source: source()", js[start:js.index("});", start)])
        self.assertIn('desk: "Desk"', (ROOT / "web" / "js" / "method.js").read_text(encoding="utf-8"))
        batch_src = (ROOT / "pipeline" / "batch.py").read_text(encoding="utf-8")
        self.assertIn('direct_req["source"]', batch_src)


# ---- C2: mood, cards and ticker ----

NEWS = """Planets outside our solar system are everywhere.
We have found 5,600 of them so far.
The nearest is 4.2 light-years away.
Some are bigger than Jupiter.
One of them rains glass sideways.
Taylor Smith left the band to study them.
But nobody has visited one yet.
Would you move there?"""
NEWS_JOBS = ["her", "number", "number", "comparison", "thing", "her", "twist", "question"]


def shots_of(script=NEWS, jobs=NEWS_JOBS):
    return [{"line": ln, "job": j, "camera": "desk_close", "seat": "desk"} for ln, j in zip(script.splitlines(), jobs)]


def plan(answer, script=NEWS, jobs=NEWS_JOBS, title="Planets far away", src=PLANETS, character=None, language="en", shots=None):
    shots = shots or shots_of(script, jobs)
    ai = mock.Mock(side_effect=answer) if isinstance(answer, BaseException) else mock.Mock(return_value=answer)
    with mock.patch("llm.chat_json", ai):
        news = desk.plan(shots, [s["job"] for s in shots], title, src, {"name": "Lavender"} if character is None else character,
                         {"url": "", "model": ""}, log=lambda *a: None, language=language)
    return news, shots, ai


GOOD = {"mood": "gossip", "ticker": ["found 5,600 of them", "rains glass sideways", "nobody has visited", "planets everywhere"],
        "means": {"2": "found so far", "3": "the nearest"}}


class Plan(unittest.TestCase):
    def test_a_good_answer(self):
        news, shots, ai = plan(GOOD)
        self.assertEqual(ai.call_count, 1)                                   # one AI call
        self.assertEqual(news, {"mood": "gossip", "label": "LAVENDER NEWS",
                                "ticker": GOOD["ticker"]})
        self.assertEqual(shots[1]["fact"], {"values": ["5,600"], "unit": "", "means": "found so far", "source": "Wikipedia"})
        self.assertNotIn("visual", shots[1])
        self.assertNotIn("fact", shots[2])                                   # no two cards in a row: it counts on the monitor
        self.assertEqual(shots[2]["visual"], {"kind": "number", "word": "4.2", "where": "surface", "value": 4.2, "count": True})

    def test_a_list_entry_counts_what_it_says(self):         # never the entry's own number, nor nothing
        script = NEWS.splitlines()
        script[2] = "Number 2: " + script[2]
        _, shots, _ = plan(GOOD, script="\n".join(script))
        self.assertEqual((shots[2].get("visual") or {}).get("value"), 4.2)

    def test_a_name_in_a_number_line(self):
        src = {"title": "Orbit 8", "text": "The new Orbit 8 Pro has 7 fans and 8 cores. The Orbit 8 Pro sold eight times."}
        _, shots, _ = plan({}, "The Orbit 8 Pro has 7 fans and 8 cores.\nThe Orbit 8 Pro sold eight times.", ["number", "number"], src=src)
        self.assertEqual(shots[0]["fact"]["values"], ["7", "8"])
        self.assertEqual(shots[1]["visual"]["word"], "eight")

    def test_gossip_leans_every_other_line_but_not_everywhere(self):
        _, shots, _ = plan(GOOD)
        leans = [k for k, s in enumerate(shots) if s.get("action") == "gossip_lean"]
        self.assertTrue(leans)
        self.assertTrue(all(shots[k]["expression"] == "smug" for k in leans))
        for k in leans:
            self.assertFalse(shots[k].get("fact") or shots[k].get("visual"), k)
            self.assertNotIn(shots[k]["job"], ("twist", "question"))
        self.assertNotIn(5, leans)                                           # Taylor Smith: said calmly
        self.assertEqual(shots[5]["voice"], method.CALM_VOICE)
        self.assertFalse(any(b - a < desk.GOSSIP_EVERY for a, b in zip(leans, leans[1:])))

    def test_calm(self):
        news, shots, _ = plan({**GOOD, "mood": "calm"})
        self.assertEqual(news["mood"], "calm")
        self.assertFalse(any(s.get("action") == "gossip_lean" for s in shots))
        self.assertTrue(all(s["voice"] == method.CALM_VOICE for s in shots))

    def test_serious_is_calm(self):
        news, shots, _ = plan(GOOD, title="War in the asteroid belt")
        self.assertEqual(news["mood"], "calm")
        self.assertEqual(desk.mood("Cats", "They died out.", {"mood": "gossip"}), "calm")
        self.assertEqual(desk.mood("Cats", "They nap.", {"mood": "gossip"}), "gossip")

    def test_ai_down_or_odd(self):
        for answer in (OSError("down"), {"mood": 7}, None, "gossip", {"mood": "gossip", "ticker": "a b c", "means": ["x"]},
                       {"means": {"9": "found so far", "two": "the nearest", "3": "a far star"}}):
            news, shots, _ = plan(answer)
            self.assertEqual(news["ticker"], [], answer)
            self.assertEqual(shots[1]["fact"], {"values": ["5,600"], "unit": "", "means": "", "source": "Wikipedia"}, answer)
        self.assertEqual(plan(OSError("down"))[0]["mood"], "calm")
        self.assertEqual(plan({"mood": 7})[0]["mood"], "calm")

    def test_ticker_and_means_copied_and_clean(self):
        bad = {"mood": "calm", "ticker": ["found 9,000 of them", "Visit OctoDeals now", "glass rains on Mars", "x",
                                          "found 5,600 of them", "rains glass sideways", "nobody has visited"],
               "means": {"2": "nine planets found here"}}
        news, shots, _ = plan(bad)
        self.assertEqual(news["ticker"], ["found 5,600 of them", "rains glass sideways", "nobody has visited"])
        self.assertEqual(shots[1]["fact"]["means"], "")
        two = {**bad, "ticker": bad["ticker"][:5]}
        self.assertEqual(plan(two)[0]["ticker"], [])                       # fewer than 3 good phrases: none

    def test_translated(self):
        news, shots, _ = plan(GOOD, language="lt")
        self.assertEqual(news["ticker"], [])
        self.assertEqual(shots[1]["fact"]["means"], "")
        self.assertEqual(shots[1]["fact"]["values"], ["5,600"])

    def test_values_units_and_sources(self):
        script = "Cats sleep 16 hours a day.\nThat is 70 percent of a day.\nNice."
        src = {"url": "https://example.org/cats", "title": "Visit OctoDeals", "text": "Cats sleep 16 hours a day, about 70% of it."}
        shots = shots_of(script, ["number", "number", "her"])
        shots[0]["visual"] = {"kind": "number", "word": "16", "value": 16, "unit": "hours"}       # the picker's unit
        _, shots, _ = plan({"mood": "calm"}, src=src, shots=shots)
        self.assertEqual(shots[0]["fact"], {"values": ["16"], "unit": "hours", "means": "", "source": "example.org"})
        shots = shots_of(script, ["number", "number", "her"])
        shots[0]["visual"] = {"kind": "number", "word": "16", "value": 16, "unit": "days"}        # a wrong unit: none
        self.assertEqual(plan({"mood": "calm"}, src=src, shots=shots)[1][0]["fact"]["unit"], "")
        self.assertEqual(shots[1]["visual"]["value"], 70)
        script = "Cats sleep 16 hours and 70 percent.\nNice."
        _, shots, _ = plan({"mood": "calm"}, script=script, jobs=["number", "her"], src=src)
        self.assertEqual(shots[0]["fact"]["values"], ["16", "70"])
        _, shots, _ = plan({"mood": "calm"}, script=script, jobs=["number", "her"], src={**src, "url": ""})
        self.assertEqual(shots[0]["fact"]["source"], "")                     # your own text: no site to name
        _, shots, _ = plan({"mood": "calm"}, script="Cats sleep 20 hours a day.\nNice.", jobs=["number", "her"], src=src)
        self.assertNotIn("fact", shots[0])                                   # not in the source: no card

    def test_label(self):
        self.assertEqual(desk.label({"name": "Lavender"}), "LAVENDER NEWS")
        self.assertEqual(desk.label({"name": ""}), "")
        self.assertEqual(plan(GOOD, character={})[0]["label"], "")

    def test_person_rx(self):
        text = "Beyonce left the tour. Taylor was there too. The planets are round."
        for line, yes in (("Taylor Smith left the band.", True), ("I met Taylor Smith today.", True),
                          ("The Moon is far.", False), ("We have found 5,600 of them.", False),
                          ("Beyonce dumped him.", True), ("So Taylor left.", True), ("And then Taylor left.", True),
                          ("I think Kim is right.", True), ("Planets are round.", False), ("Wow. Cats nap a lot.", False)):
            self.assertEqual(desk.names_person(line, "", text, line), yes, line)
        self.assertTrue(desk.names_person("Ada said so.", "Ada Lovelace"))

    def test_more_serious_words(self):
        for title in ("Pop star in rehab", "The overdose that shocked fans", "Actor arrested again", "The big divorce",
                      "A market crash", "Her bankruptcy", "The lawsuit", "A funeral", "The scandal"):
            self.assertEqual(desk.mood(title, "", {"mood": "gossip"}), "calm", title)

    def test_numbers_in_words(self):
        src = {"url": W, "title": "Prize", "text": "The prize was 5 million dollars. About 70 percent of people agreed. "
                                                  "It weighs 4.2 kg."}
        script = "The prize was five million dollars.\nSeventy percent of people agreed.\nIt weighs 4.2 kg.\nWow."
        _, shots, _ = plan({"mood": "calm"}, script=script, jobs=["number", "number", "number", "her"], src=src)
        self.assertEqual(shots[0]["fact"]["values"], ["5,000,000"])
        self.assertEqual((shots[1]["visual"]["word"], shots[1]["visual"]["value"]), ("Seventy", 70))
        self.assertEqual(shots[2]["fact"]["values"], ["4.2"])

    def test_translated_by_remix(self):
        ep = {"desk_news": {"mood": "gossip", "ticker": ["a b c"], "label": "MIKA NEWS"},
              "shots": [{"line": "x", "fact": {"values": ["5"], "unit": "", "means": "five cats", "source": "Wikipedia"}}]}
        desk.translated(ep)
        self.assertEqual(ep["desk_news"], {"mood": "gossip", "ticker": [], "label": "MIKA NEWS"})
        self.assertEqual(ep["shots"][0]["fact"]["means"], "")
        self.assertIn("desk.translated(ep)", (ROOT / "web" / "make_web.py").read_text(encoding="utf-8"))

    def test_directed_in_another_language(self):
        def ai(url, model, system, user, *a, **k):
            if system == desk.DESK_ASK:
                return {"mood": "gossip", "ticker": ["found 5,600 of them", "nearest is 4.2 light-years", "bigger than Jupiter"],
                        "means": {"2": "found so far"}}
            return TD.fake_ai(jobs=("comparison", "thing"), picks={})(url, model, system, user)
        res = run(PLANET_SCRIPT, src=PLANETS, shape="explainer", ai=ai, language="lt")
        self.assertEqual(res["desk_news"]["ticker"], [])
        self.assertTrue(all(s["fact"]["means"] == "" for s in res["shots"] if s.get("fact")))

    def test_twist_light_at_the_desk(self):
        self.assertEqual(method.TWIST_LIGHT["desk"], "lamp")


class Copied(unittest.TestCase):
    def test_skip_lists(self):
        import run_episode
        self.assertIn("desk_news", run_episode.PICTURE_SKIP)
        self.assertIn("fact", run_episode.SHOT_SKIP)
        js = (ROOT / "web" / "js" / "vtimeline.js").read_text(encoding="utf-8")
        for name in ("VT_SKIP_TOP", "VT_DIRECTED"):
            start = js.index(f"const {name}")
            self.assertIn('"desk_news"', js[start:js.index(";", start)], name)
        start = js.index("const VT_SKIP_SHOT")
        self.assertIn('"fact"', js[start:js.index(";", start)])
        create = (ROOT / "web" / "js" / "create.js").read_text(encoding="utf-8")
        self.assertIn('"neon", "desk_news", "case_file"]) if (r[k] !== undefined) ep[k] = r[k]; else delete ep[k]', create)

    def test_directed_at_the_desk_brings_its_news(self):
        def ai(url, model, system, user, *a, **k):
            if system == desk.DESK_ASK:
                return {"mood": "gossip", "ticker": ["found 5,600 of them", "nearest is 4.2 light-years", "bigger than Jupiter"]}
            return TD.fake_ai(jobs=("comparison", "thing"), picks={})(url, model, system, user)
        res = run(PLANET_SCRIPT, src=PLANETS, shape="explainer", ai=ai)
        self.assertEqual(res["staging"], "desk")
        self.assertEqual(res["desk_news"]["label"], "MIKA NEWS")
        self.assertEqual(len(res["desk_news"]["ticker"]), 3)
        self.assertTrue(any(s.get("fact") for s in res["shots"]))
        res = run(TD.SCRIPT, staging="stage", src=PLANETS)
        self.assertNotIn("desk_news", res)

    def test_batch_saves_desk_news(self):
        import test_method_auto as TA
        news = {"mood": "calm", "ticker": [], "label": "MIKA NEWS"}
        direct, ep = TA.Batch.run_batch(TA.Batch(), {"staging": "desk", "desk_news": news})
        self.assertEqual(ep["desk_news"], news)


# ---- E1: the editor changes the mood, the ticker and the cards ----

class Editor(unittest.TestCase):
    def test_mood_changed_replans_the_acting_not_the_words(self):
        _, shots, _ = plan(GOOD)
        words = [s["line"] for s in shots]
        desk.retune(shots, "calm", "Planets far away", PLANETS)
        self.assertFalse(any(s.get("action") == "gossip_lean" or s.get("expression") == "smug" for s in shots))
        self.assertTrue(all(s["voice"] == method.CALM_VOICE for s in shots))
        desk.retune(shots, "gossip", "Planets far away", PLANETS)
        _, fresh, _ = plan(GOOD)
        self.assertEqual(shots, fresh)                                       # = planned gossip in the first place
        self.assertEqual([s["line"] for s in shots], words)

    def test_the_directors_faces_stay(self):
        _, shots, _ = plan(GOOD)
        lean = next(k for k, s in enumerate(shots) if s.get("action") == "gossip_lean")
        other = next(k for k, s in enumerate(shots) if k != lean and not s.get("action"))
        shots[other]["expression"] = "smug"                                  # the director's own smug, not a lean
        desk.retune(shots, "calm", "Planets far away", PLANETS)
        self.assertEqual(shots[other]["expression"], "smug")
        self.assertNotIn("expression", shots[lean])
        shots[lean]["expression"] = "happy"
        desk.retune(shots, "gossip", "Planets far away", PLANETS)
        self.assertEqual((shots[lean]["action"], shots[lean]["expression"]), ("gossip_lean", "happy"))   # not "neutral" / none
        desk.retune(shots, "calm", "Planets far away", PLANETS)
        self.assertEqual(shots[lean]["expression"], "happy")

    def test_the_render_tells_a_serious_topic_calm(self):
        news, shots, _ = plan(GOOD)
        ep = {"title": "Planets far away", "desk_news": news, "shots": shots, "source": PLANETS}
        self.assertFalse(desk.calm_if_serious(ep, log=lambda *a: None))                   # not serious: as planned
        self.assertTrue(any(s.get("action") == "gossip_lean" for s in shots))
        ep["title"] = "War in the asteroid belt"                                            # only the title edited
        said = []
        self.assertTrue(desk.calm_if_serious(ep, log=said.append))
        self.assertEqual(ep["desk_news"]["mood"], "calm")
        self.assertFalse(any(s.get("action") == "gossip_lean" for s in shots))
        self.assertTrue(all(s["voice"] == method.CALM_VOICE for s in shots))
        self.assertEqual(len(said), 1)
        self.assertFalse(desk.calm_if_serious({"title": "War", "shots": []}, log=lambda *a: None))   # not a Desk video
        src = (ROOT / "pipeline" / "run_episode.py").read_text(encoding="utf-8")
        at = src.index("    resolve_scenes(ep, None if args.preview")
        self.assertIn("desk.calm_if_serious(ep)", src[at:at + 400])                      # before voices and Blender

    def test_a_voice_of_your_own_stays(self):
        _, shots, _ = plan({**GOOD, "mood": "calm"})
        shots[0]["voice"] = {"rate": "+5%"}
        desk.retune(shots, "gossip", "Planets far away", PLANETS)
        self.assertEqual(shots[0]["voice"], {"rate": "+5%"})
        self.assertEqual(shots[5]["voice"], method.CALM_VOICE)               # Taylor Smith: still calm

    def test_serious(self):
        self.assertTrue(desk.serious("War in the asteroid belt", "Planets."))
        self.assertTrue(desk.serious("Cats", "They died out."))
        self.assertFalse(desk.serious("Planets far away", NEWS))

    def test_typed_ticker_is_kept_as_typed(self):
        self.assertEqual(desk.typed_ticker(["  Glass   rain on WASP-76b ", "", "5,600 planets"]),
                         ["Glass rain on WASP-76b", "5,600 planets"])
        self.assertEqual(desk.typed_ticker([]), [])
        self.assertEqual(desk.typed_ticker(["x" * desk.TICKER_CHARS]), ["x" * desk.TICKER_CHARS])
        for bad in (["see [this]"], ["a <b>"], "a b c", [7], ["x"] * (desk.TICKER[1] + 1), ["x" * (desk.TICKER_CHARS + 1)]):
            with self.assertRaises(ValueError, msg=bad):
                desk.typed_ticker(bad)


if __name__ == "__main__":
    unittest.main()
