"""Auto-make's plan (pipeline/automake.py): three videos ahead, the new She talks style and the old kinds in turn, each with a
true reason, and one video a round.  python -m unittest discover tests"""
import contextlib
import io
import json
import random
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
sys.path.insert(0, str(ROOT / "web"))
import automake  # noqa: E402
import autopick  # noqa: E402
import learn  # noqa: E402
import randomvid  # noqa: E402
import server  # noqa: E402
import settings as S  # noqa: E402
import weekly  # noqa: E402

PLAN = {"random_chance": 0, "guest_chance": 0, "co_star_chance": 100, "new_set_chance": 0, "brainrot_chance": 0}


def idea(iid, **more):
    name = iid.translate({48 + n: 97 + n for n in range(10)})        # (a digit would read as a model number: ideas.name_problem)
    return {"id": iid, "topic": f"space rock {name}", "angle": "", "template": "quick_facts", "source": "reddit", "added": 1, **more}


def many(n=40):
    return [idea(f"i{k}", added=k) for k in range(n)]


class Base(unittest.TestCase):
    """Nothing of this PC: no episodes, characters, actors, numbers or approvals, and an AI that isn't there."""
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir = Path(d.name)
        self.videos, self.co, self.regs = [], ["rat"], []            # videos made without you: (kind, Big sentence text), newest first
        for p in (mock.patch.object(automake, "FILE", self.dir / "automake.json"),
                  mock.patch.object(autopick, "recent_videos", side_effect=lambda *a, **k: list(self.videos)),
                  mock.patch.object(autopick, "recent_stagings", return_value=[]), mock.patch.object(autopick, "used_topics", return_value=[]),
                  mock.patch.object(autopick, "co_star_ids", side_effect=lambda *a: list(self.co)),
                  mock.patch.object(weekly, "regulars", side_effect=lambda: list(self.regs)),
                  mock.patch.object(learn, "model", return_value=({}, 0, False)), mock.patch("method.ready", return_value=False),
                  mock.patch("ideas.invent", side_effect=OSError("no AI")), mock.patch.object(S, "load_settings", return_value=S.DEFAULTS)):
            p.start()
            self.addCleanup(p.stop)
        random.seed(5)

    def fill(self, ideas=(), st=None, **plan):
        st = st or automake.load()
        automake.fill(st, {"ideas": list(ideas)}, {**PLAN, **plan})
        return st

    def items(self, st):
        return [i for s in st["next"] for i in s["items"]]


class Turns(Base):
    def test_they_alternate_also_when_nothing_gets_finished(self):
        st, styles = self.fill(many()), []
        for n in range(8):                                           # (self.videos stays empty: every round's scripts were weak)
            styles.append(st["next"][0]["style"])
            automake.take(st, f"j{n}")
            st = self.fill(many(), automake.load())
            self.assertEqual(len(st["next"]), 3)
        self.assertEqual(styles, ["method", "old"] * 4)
        self.assertEqual((st["turns"], st["now"]["job"]), (styles[::-1], "j7"))

    def test_the_first_turn_comes_from_the_videos_there_are(self):
        for kind, first in (("method", "old"), ("pov", "method")):
            self.videos = [(kind, False)]
            automake.FILE.unlink(missing_ok=True)
            self.assertEqual([s["style"] for s in self.fill(many())["next"]][:2], [first, "old" if first == "method" else "method"])

    def test_the_kinds_belong_to_the_style_without_any_approval(self):
        for s in self.fill(many())["next"]:
            self.assertEqual(len(s["items"]), 3)
            for i in s["items"]:
                self.assertEqual((i["template"] == "method", "staging" in i), (s["style"] == "method",) * 2)


class Ideas(Base):
    def test_nothing_comes_twice(self):
        for ideas in (many(), []):                                   # from ideas, or the kinds' own topics
            self.videos = [("pov", False)]                           # method, old, method; then old, method, old
            for _ in range(2):
                st = self.fill(ideas)
                made = [*(st["now"] or {"items": []})["items"], *self.items(st)]
                self.assertEqual(len({i["topic"] for i in made}), len(made))
                old = [i["template"] for i in made if i["template"] != "method"]
                self.assertEqual(len(set(old)), len(old))
                staged = [i["staging"] for i in self.items(st) if i["template"] == "method"]
                self.assertGreaterEqual(len(set(staged)), 3)         # (one method slot has three already)
                automake.take(st, "j")

    def test_a_new_idea_of_yours_doesnt_wait_behind_the_plan(self):
        self.videos, ideas = [("method", False)], many()             # old, method, old
        before = self.fill(ideas)["next"]
        for new in (idea("mine", source="mine", template="pov"), idea("star", starred=True)):
            st = self.fill([*ideas, new], automake.load())
            self.assertEqual(st["next"][0]["items"][0]["id"], new["id"])
            self.assertEqual([s["items"] for s in st["next"][1:]], [s["items"] for s in before[1:]])      # the rest stays
            self.assertEqual(self.fill([*ideas, new], automake.load())["next"], st["next"])               # and it isn't planned again and again
            automake.FILE.unlink()
            random.seed(5)
            before = self.fill(ideas)["next"]

    def test_starred_ideas_dont_hold_yours_back(self):
        self.videos = [("method", False)]
        stars = [idea(f"s{n}", starred=True, added=9) for n in range(6)]
        self.assertEqual(self.fill([*stars, idea("mine", source="mine")])["next"][0]["items"][0]["id"], "mine")
        self.assertEqual(weekly.pick({"ideas": [idea("mine", source="mine"), *stars]}, 1)[0]["id"], "s0")      # the weekly plan: as before

    def test_yours_stands_first_when_it_fills_a_gap(self):
        self.videos, ideas = [("method", False)], [*many(), idea("mine", source="mine")]
        mine, other, last = self.fill(ideas)["next"][0]["items"]
        ideas = [i for i in ideas if other["id"] is None or i["id"] != other["id"]] + [idea("star", starred=True)]
        with mock.patch.object(autopick, "used_topics", return_value=[(other["template"], other["topic"])]):
            got = self.fill(ideas, automake.load())["next"][0]["items"]
        self.assertEqual([i["topic"] for i in got], [mine["topic"], idea("star")["topic"], last["topic"]])

    def test_an_idea_of_yours_that_cant_be_made_changes_nothing(self):
        self.videos, ideas = [("method", False)], many()
        before = self.fill(ideas)["next"]
        same = idea("mine", source="mine", topic=before[1]["items"][0]["topic"])
        with mock.patch("ideas.name_problem", side_effect=lambda t, *a, **k: "a brand" if "brand" in t else ""):
            st = self.fill([*ideas, same, idea("b", source="mine", topic="a brand")], automake.load())
        self.assertEqual(st["next"], before)

    def test_the_stagings_of_the_plan_count(self):
        planned = [{"id": None, "topic": "a", "template": "method", "staging": s} for s in ("stage", "on_location")]
        self.assertEqual(weekly.pick({"ideas": []}, 1, style="method", planned=planned)[0]["staging"], "face_to_face")

    def test_yours_come_first_and_only_in_the_old_style(self):
        yours = [idea("mine", source="mine", template="pov"), idea("star", starred=True), idea("titles", titles=["Why?"], template="fake_lore")]
        st = self.fill(many() + yours)
        for s in st["next"]:
            got = [i["id"] for i in s["items"]]
            self.assertEqual(set(got) & {"mine", "star", "titles"}, set() if s["style"] == "method" else set(got))
        kinds = {i["id"]: i["template"] for i in self.items(st)}
        self.assertEqual((kinds["mine"], kinds["titles"]), ("pov", "fake_lore"))

    def test_without_a_style_the_weekly_plan_is_as_before(self):
        self.assertNotIn("method", {i["template"] for i in weekly.pick({"ideas": many()}, 10)})


class Stale(Base):
    def test_what_changed_meanwhile_goes(self):
        for change in ({"hidden": True}, {"used": ["ep"]}, {"starred": True}, {"titles": ["Why?"]}, None):
            ideas = many()
            automake.FILE.unlink(missing_ok=True)
            st = self.fill(ideas)
            gone = st["next"][0]["items"][0]["id"]                   # a method slot
            ideas = [i if i["id"] != gone else {**i, **change} for i in ideas if change or i["id"] != gone]
            st = self.fill(ideas, automake.load())
            self.assertEqual(len(st["next"][0]["items"]), 3)          # something else took its place
            self.assertNotIn(gone, [i["id"] for i in st["next"][0]["items"]])

    def test_an_empty_slot_is_planned_again_in_its_turn(self):
        ideas = many()
        st = self.fill(ideas)
        gone = {i["id"] for i in st["next"][1]["items"]} - {None}
        for i in st["next"][1]["items"]:
            i["co_stars"] = ["nobody"]
        st = self.fill([i for i in ideas if i["id"] not in gone], st)
        self.assertEqual([s["style"] for s in st["next"]], ["method", "old", "method"])
        self.assertTrue(all(len(s["items"]) == 3 for s in st["next"]))

    def test_a_star_given_later_is_seen(self):
        item = {**idea("a"), "template": "pov", "new_set": False}
        got = automake._today(item, "old", {"a": idea("a", starred=True)}, [], [], set())
        self.assertEqual((got["starred"], got["template"], got["new_set"]), (True, "pov", False))      # (batch.choose never hides a starred one)

    def test_what_was_switched_off_goes(self):
        self.regs, self.videos = [{"id": "dude", "name": "Beach Dude", "role": "space rock"}], [("method", False)]
        on = {"random_chance": 100, "brainrot_chance": 100, "guest_chance": 100}
        st = self.fill(many(), **on)
        for key in ("random", "brainrot", "regulars"):
            self.assertTrue(any(i.get(key) for i in self.items(st)), key)
        st = self.fill(many(), automake.load(), **{k: 0 for k in on})
        self.assertFalse([i for i in self.items(st) if i.get("random") or i.get("brainrot") or i.get("regulars")])
        self.assertEqual([len(s["items"]) for s in st["next"]], [3, 3, 3])

    def test_a_topic_made_meanwhile_goes(self):
        made = self.fill()["next"][0]["items"][0]
        with mock.patch.object(autopick, "used_topics", return_value=[(made["template"], made["topic"])]):
            self.assertNotIn(made["topic"], [i["topic"] for i in self.items(self.fill((), automake.load()))])

    def test_company(self):
        base = {"id": None, "topic": "a date", "template": "couch_date"}
        mom = {"id": "mom", "name": "Mom"}

        def stays(item, co=(), regs=()):
            alone = set() if co else randomvid.NEEDS_CO_STAR - ({"conversation"} if regs else set())
            ideas = {"my": {**idea("my", source="mine", template="couch_date")}}
            return automake._today(item, "old", ideas, list(regs), list(co), alone) is not None
        self.assertTrue(stays({**base, "co_stars": ["rat"]}, ["rat"]))
        self.assertFalse(stays({**base, "co_stars": ["rat"]}, ["dog"]))
        self.assertFalse(stays(base))
        self.assertTrue(stays({**base, "template": "conversation", "regulars": ["mom"]}, regs=[mom]))
        self.assertFalse(stays({**base, "template": "pov", "regulars": ["mom"]}))
        self.assertTrue(stays({**idea("my", source="mine"), "template": "couch_date"}))      # your own: made as today

    def test_your_own_pair_idea_without_company_doesnt_block(self):
        self.co, self.videos = [], [("method", False)]
        ideas = [idea("my", source="mine", template="couch_date")]
        first = self.fill(ideas)["next"][0]["items"]
        self.assertEqual(self.fill(ideas, automake.load())["next"][0]["items"], first)

    def test_a_damaged_or_old_file_is_planned_anew(self):
        slot = {"style": "old", "items": [{"topic": "a", "template": "pov"}]}
        for text in ("{oops", "[]", "", json.dumps({"next": 5, "now": "x", "turns": {"a": 1}}),
                     json.dumps({"next": [None, 3, {}, {"style": "skit"}, {"style": ["old"], "items": []}, {"style": "old", "items": "abc"},
                                          {"style": "old", "items": [{"topic": "a", "template": "gone"}]},
                                          {"style": "method", "items": slot["items"]},
                                          {"style": "old", "items": [{**slot["items"][0], "co_stars": 4}]},
                                          {"style": "old", "items": [{**slot["items"][0], "id": {}}]}],
                                 "now": {"style": "old"}, "turns": [1, None, ["old"], "gone"]})):
            automake.FILE.write_text(text, encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                st = automake.load()
                self.assertEqual(st, {"next": [], "now": None, "turns": []}, text)
                self.assertEqual(len(self.fill(many(), st)["next"]), 3)
        automake.FILE.write_text(json.dumps({"next": [slot], "turns": ["old", "gone"]}), encoding="utf-8")
        self.assertEqual(automake.load(), {"next": [slot], "now": None, "turns": ["old"]})      # what is whole stays


class Why(Base):
    def why(self, style, *items, lately=()):
        return automake.why({"style": style, "items": [{"topic": "x", "template": "method" if style == "method" else "pov", **i} for i in items]},
                            set(lately))

    def test_each_reason(self):
        mine, star, titles = {"source": "mine"}, {"starred": True}, {"titles": ["Why?"]}
        self.assertEqual(self.why("old", mine, mine), "Made from your own idea")
        self.assertEqual(self.why("old", mine, {}), "It tries your own idea first")
        self.assertEqual(self.why("old", star), "Made from an idea you starred")
        self.assertEqual(self.why("old", titles), "Made from an idea you had titles written for")
        self.assertEqual(self.why("old", {}, {}, lately=["party"]), "Auto-make hasn't made this kind for a while")
        self.assertEqual(self.why("old", {}, {"template": "desktop"}, lately=["party"]), "Auto-make hasn't made these kinds for a while")
        self.assertEqual(self.why("old", {}, lately=["pov"]), "The two styles take turns: this is the old style")
        self.assertEqual(self.why("method", {}, lately=["pov"]), "The two styles take turns: this is the new She talks style")

    def test_a_kind_made_lately_isnt_called_long_ago(self):
        self.videos = [("method", False)]
        kinds = [i["template"] for i in self.fill(many())["next"][0]["items"]]
        for made in (kinds[:1], []):
            with mock.patch.object(autopick, "recent_kinds", return_value=["party"] * 9 + made if "party" not in kinds else ["pov"] * 9 + made):
                said = self.fill(many(), automake.load())["next"][0]["why"]
            self.assertEqual("for a while" in said, not made, said)
        st = automake.load()
        st["now"] = st["next"][0]                                    # being made right now counts as well
        with mock.patch.object(autopick, "recent_kinds", return_value=["gone"]):
            self.assertNotIn("for a while", self.fill(many(), st)["next"][0]["why"])

    def test_it_follows_the_slot(self):
        """Your idea hidden after it was planned: the reason isn't your idea any more."""
        self.videos, ideas = [("method", False)], many() + [idea("my", source="mine", template="pov")]
        self.assertEqual(self.fill(ideas)["next"][0]["why"], "It tries your own idea first")
        ideas[-1]["hidden"] = True
        self.assertNotIn("your own", self.fill(ideas, automake.load())["next"][0]["why"])


class Round(Base):
    def setUp(self):
        super().setUp()
        self.cfg = S.deep_merge(S.DEFAULTS, {"idle": {**PLAN, "on": True, "count": 3}, "plan": {"length": "short"}})
        self.jobs, self.sent, self.db = {}, [], {"fetched": 9e12, "ideas": many()}
        for p in (mock.patch.object(S, "load_settings", lambda: self.cfg), mock.patch.object(server, "JOBS", self.jobs),
                  mock.patch.object(server, "ROOT", self.dir), mock.patch.object(server, "submit", side_effect=self.submit),
                  mock.patch.object(server.logs, "job_created"), mock.patch.object(server.gaming, "active", return_value=False),
                  mock.patch.object(server.shutil, "disk_usage", return_value=mock.Mock(free=500e9)),
                  mock.patch.object(server, "IDLE", {"ai": True, "said": ""}), mock.patch("llm.writer_up", return_value=True),
                  mock.patch("ideas.load", side_effect=lambda: self.db)):
            p.start()
            self.addCleanup(p.stop)
        event = mock.patch.object(server.logs, "event")
        self.event = event.start()
        self.addCleanup(event.stop)

    def submit(self, job):
        self.sent.append(job)
        job.status = "done"
        return job

    def specs(self):
        return [json.loads(Path(j.cmd[-1]).read_text(encoding="utf-8")) for j in self.sent if j.kind == "batch"]

    def test_one_video_a_round_and_three_planned(self):
        for n in range(4):
            with mock.patch.object(server, "stamp", return_value=f"s{n}"):
                server.idle_round()
            st = automake.load()
            self.assertEqual((len(st["next"]), st["now"]["job"]), (3, self.sent[-1].id))
        specs = self.specs()
        self.assertEqual([(s["best"], len(s["ideas"]), s["length"], s["drafts"]) for s in specs], [(1, 3, "short", False)] * 4)
        self.assertEqual([s["ideas"][0]["template"] == "method" for s in specs], [True, False, True, False])
        self.assertTrue(all(j.title.startswith("Idle auto-make") for j in self.sent))

    def test_the_calendar_and_length_are_read_when_it_is_made(self):
        automake.fill(automake.load(), self.db, self.cfg["idle"])
        self.cfg = S.deep_merge(self.cfg, {"idle": {"calendar": "instagram"}, "plan": {"length": "long"}})
        server.idle_round()
        self.assertEqual([(s["calendar"], s["length"]) for s in self.specs()], [("instagram", "long")])

    def test_the_log_has_kinds_and_reasons_but_no_ideas(self):
        server.idle_round()
        line = self.event.call_args[0][0]
        self.assertIn("IDLE AUTO-MAKE started: The method (The two styles take turns: this is the new She talks style)", line)
        self.assertIn("Next: ", line)
        self.assertNotIn("space rock", line)

    def test_nothing_starts_when_it_changed_while_planning(self):
        def off():
            self.cfg = S.deep_merge(self.cfg, {"idle": {"on": False}})
        real = weekly.choose
        for change in (off, lambda: self.jobs.update(a=mock.Mock(status="queued"))):
            self.cfg = S.deep_merge(self.cfg, {"idle": {"on": True}})
            automake.FILE.unlink(missing_ok=True)
            with mock.patch.object(weekly, "choose", side_effect=lambda *a: (change(), real(*a))[1]):
                server.idle_round()
            self.assertEqual(self.sent, [])
            st = automake.load()
            self.assertEqual((len(st["next"]), st["now"]), (3, None))       # the plan is kept, no turn is used up

    def test_old_ideas_are_fetched_first(self):
        self.db["fetched"] = 0
        server.idle_round()
        self.assertEqual([j.kind for j in self.sent], ["ideas", "batch"])

    def test_switched_off_while_they_are_fetched_asks_no_ai(self):
        self.db["fetched"] = 0

        def submit(job):
            self.cfg = S.deep_merge(self.cfg, {"idle": {"on": False}})
            return self.submit(job)
        with mock.patch.object(server, "submit", side_effect=submit), mock.patch.object(automake, "fill") as fill:
            server.idle_round()
        fill.assert_not_called()
        self.assertEqual([j.kind for j in self.sent], ["ideas"])


if __name__ == "__main__":
    unittest.main()
