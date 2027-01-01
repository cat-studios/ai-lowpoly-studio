"""Videos made without you: an even spread of kinds that fit the topic, Big sentence text for about half, explainers that
name their 3D model (2026-12-16).  python -m unittest discover tests"""
import json
import os
import random
import re
import sys
import tempfile
import time
import unittest
from collections import Counter
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
sys.path.insert(0, str(ROOT / "web"))
import automake  # noqa: E402
import autopick  # noqa: E402
import batch  # noqa: E402
import learn  # noqa: E402
import overlays  # noqa: E402
import propgen  # noqa: E402
import randomvid  # noqa: E402
import sentence_text  # noqa: E402
import server  # noqa: E402
import settings as S  # noqa: E402
import templates  # noqa: E402
import weekly  # noqa: E402
import method  # noqa: E402

# tests never read your "Good method video" approvals (output/method_ok.json): a file that isn't there
_NO_OK = mock.patch.object(method, "OK_FILE", Path(__file__).resolve().parent / "_none" / "method_ok.json")
setUpModule, tearDownModule = _NO_OK.start, _NO_OK.stop


OFF = ({}, 0, False)            # learning has no say


def item(topic, angle="", template="quick_facts", **kw):
    return {"topic": topic, "angle": angle, "template": template, **kw}


class Fits(unittest.TestCase):
    def fits(self, *a, **k):
        return set(autopick.fitting_kinds(item(*a, **k)))

    def test_the_topic_decides(self):
        black = self.fits("Black hole pair orbit", "How do supermassive black holes form such close orbits?", "how_it_works")
        self.assertLessEqual({"deep_theory", "quick_facts"}, black)
        self.assertNotIn("how_it_works", black)          # (only things it has a model of: test_how_it_works)
        self.assertNotIn("top_five", black)
        self.assertFalse(black & {"cosy_explainer", "party", "couch_date", "fake_lore", "talk_to_you", "desktop"})
        self.assertIn("party", self.fits("Panini sandwiches", "Trace the history of this Italian food."))
        self.assertIn("desktop", self.fits("Minecraft Life", template="what_if"))
        self.assertNotIn("quick_facts", self.fits("Minecraft Life", template="what_if"))       # made up: no facts in it

    def test_the_silly_matches_of_the_review(self):
        comedy = {"talk_show", "what_if", "mini_story", "pov", "party", "conversation", "fake_lore", "talk_to_you", "guess_what", "top_five",
                  "walk_talk", "couch_date", "gadget_story", "cosy_explainer", "desktop", "duo_vibe"}
        for topic, angle, kind, never in (
                ("Chernobyl Reactor", "The mechanics of shutting down the world's most dangerous beast", "how_it_works", comedy),
                ("Anastasia Impostor", "The fascinating story of someone claiming to be a lost royal.", "mini_story", comedy),
                ("Women in Print", "How feminist publishers rediscovered forgotten voices.", "quick_facts", {"talk_show"}),
                ("The Carina Nebula", "why webb sees heavyweight stars as misty ghosts", "how_it_works", {"talk_show"}),
                ("Great Egret Flight", "How a big white bird stays up", "quick_facts", {"talk_show"}),
                ("AI planet discovery", "How AI found a planet", "quick_facts", {"desktop"}),
                ("IPL auction", "How the cricket auction works", "how_it_works", {"walk_talk"}),
                ("Venus soft landing", "a human-sized craft", "how_it_works", {"walk_talk"}),
                ("Silksong release", "the food in the game", "quick_facts", {"cosy_explainer"}),
                ("Guilty dog's reaction", "The psychology of canine guilt", "quick_facts", {"talk_to_you"}),
                ("Solar Energy", "How solar energy works", "how_it_works", {"top_five"}),
                ("Boston Tea Party", "What happened in the harbour", "quick_facts", {"party"}),
                ("Gundam SEED IMAX", "why giant robots look better there", "cosy_explainer", {"cosy_explainer"})):
            self.assertFalse(self.fits(topic, angle, kind, co_stars=["rat"]) & never, topic)

    def test_light_topics_still_reach_the_talk_show_and_the_top_5(self):
        self.assertIn("talk_show", self.fits("Cute bunny", "Why bunnies are adorable"))
        self.assertIn("top_five", self.fits("Christmas traditions", "Unusual customs"))

    def test_countries_never_become_fake_lore(self):            # (2026-12-11)
        self.assertNotIn("fake_lore", self.fits("Top 5 countries", template="top_five"))

    def test_serious_topics_get_no_jokes(self):
        got = self.fits("Romanian Revolution", "Explain how protests can spark change.", "how_it_works")
        self.assertLessEqual(got, {"how_it_works", "quick_facts", "myth_or_fact", "deep_theory"})
        self.assertEqual(self.fits("War story", template="mini_story"), {"quick_facts"})

    def test_company_is_needed(self):
        love = ("Best friends in love", "a romance")
        self.assertFalse(self.fits(*love, "mini_story") & {"couch_date", "duo_vibe", "conversation"})
        self.assertLessEqual({"couch_date", "duo_vibe", "conversation"}, self.fits(*love, "mini_story", co_stars=["rat"]))
        self.assertEqual(self.fits(*love, "mini_story", regulars=["mom"]) & {"couch_date", "duo_vibe", "conversation"},
                         {"conversation"})

    def test_your_own_kind_stays(self):
        for mine in ({"source": "mine"}, {"titles": ["Why cats rule"]}):
            it = item("cats", template="deep_theory", id="my", **mine)
            got = weekly.pick({"ideas": [it]}, 3, ["deep_theory"] * 9)
            self.assertEqual((got[0]["id"], got[0]["template"]), ("my", "deep_theory"))


class Spread(unittest.TestCase):
    def test_the_kind_comes_first_then_a_topic_that_suits_it(self):
        ideas = [{"id": "sofa", **item("Cuddling couples", template="mini_story")}, {"id": "rock", **item("space rock")},
                 {"id": "war", **item("War story", template="mini_story")}]
        made = [k for k in templates.TEMPLATES if k not in ("couch_date", "duo_vibe", "how_it_works", "quick_facts", *templates.INTERNAL)] * 2
        with mock.patch.object(learn, "model", return_value=OFF):
            got = {i["template"]: i for i in weekly.pick({"ideas": ideas}, 4, made, rng=random.Random(1))}
        self.assertEqual(set(got), {"couch_date", "duo_vibe", "how_it_works", "quick_facts"})     # the four never made
        self.assertEqual(got["couch_date"]["id"], "sofa")
        self.assertIn(got["duo_vibe"]["topic"], randomvid.KIND_TOPICS["duo_vibe"])                # no idea suits it: its own
        self.assertIn(got["quick_facts"]["id"], ("rock", "war"))                                  # nothing funny about a war

    def test_the_kinds_own_topics(self):
        for kind, topics in randomvid.KIND_TOPICS.items():
            self.assertIn(kind, templates.TEMPLATES)
            self.assertFalse([t for t in topics if autopick.SERIOUS.search(t)])
        self.assertFalse(set(autopick.KIND_WORDS) - set(randomvid.KIND_TOPICS) - {"top_five"})    # picky = has its own

    def test_an_own_topic_comes_back_only_when_the_others_are_used(self):
        mine = randomvid.KIND_TOPICS["duo_vibe"]
        with mock.patch("ideas.invent", side_effect=OSError("no AI")):
            self.assertEqual(randomvid.topic_for("duo_vibe", mine[1:]), mine[0])
            self.assertEqual(randomvid.topic_for("duo_vibe", mine), mine[-1])               # newest first: the last one is oldest
        with mock.patch("ideas.invent", return_value=[{"topic": mine[3].upper()}, {"topic": "a murder"}, {"topic": "matching socks"}]):
            self.assertEqual(randomvid.topic_for("duo_vibe", mine), "matching socks")       # the list is used up: a new one

    def test_used_topics_come_from_the_episodes(self):
        with tempfile.TemporaryDirectory() as d:
            for name, topic in (("a_121508001", "one more drink"), ("b_121609001", "a dare gone wrong")):
                (Path(d) / f"{name}.json").write_text(json.dumps({"template": "duo_vibe", "batch": {"topic": topic}}))
            (Path(d) / "c_121610001.json").write_text(json.dumps({"template": "duo_vibe", "batch": {}}))
            self.assertEqual(autopick.used_topics(Path(d)), [("duo_vibe", "a dare gone wrong"), ("duo_vibe", "one more drink")])

    def test_a_place_that_suits_a_guest_counts(self):
        surfer = {"id": "dude", "name": "Beach Dude", "role": "beach"}
        card = {"random": {"scene": "a tropical beach", "guest": "a cow"}}
        with mock.patch.object(autopick, "co_star_ids", return_value=[]), mock.patch.object(weekly, "regulars", return_value=[surfer]), \
                mock.patch.object(learn, "model", return_value=OFF), mock.patch.object(randomvid, "item", side_effect=lambda: json.loads(json.dumps(card))):
            got = weekly.spec_for({"count": 1, "guest_chance": 100, "random_chance": 100}, {"ideas": [{"id": 1, **item("space rock")}]}, "b", False,
                                  recent=[k for k in templates.TEMPLATES if k in autopick.KIND_WORDS or k == "conversation"])["ideas"]
        self.assertEqual([i.get("regulars") for i in got], [["dude"]] * 3)
        self.assertEqual({i["random"]["guest"] for i in got}, {"nobody - just her"})

    def test_the_weekly_plan_waits_for_disk_space_and_an_ai(self):
        class Stop(BaseException):
            pass
        for free, ai, runs in ((5e9, True, 0), (500e9, False, 0), (500e9, True, 1)):
            with mock.patch.object(server.time, "sleep", side_effect=[None, None, Stop]), mock.patch("weekly.due", return_value=True), \
                    mock.patch.object(server.shutil, "disk_usage", return_value=mock.Mock(free=free)), mock.patch.object(server.logs, "event") as log, \
                    mock.patch("ideas.load", return_value={"fetched": 9e12}), mock.patch("llm.writer_up", return_value=ai), \
                    mock.patch.object(server, "run_weekly_plan") as run:
                self.assertRaises(Stop, server.plan_loop)
            self.assertEqual(run.call_count, 2 * runs)
            self.assertEqual(log.call_count, 1 - runs)                    # said once, not every 5 minutes

    def test_company_needs_its_switch(self):
        def kinds(ids, **plan):
            with mock.patch.object(autopick, "co_star_ids", return_value=ids), mock.patch.object(weekly, "regulars", return_value=[]), \
                    mock.patch.object(learn, "model", return_value=OFF):
                made = [k for k in templates.TEMPLATES if k not in randomvid.NEEDS_CO_STAR | templates.INTERNAL]
                return weekly.spec_for({"count": 1, **plan}, {"ideas": []}, "b", False, recent=made)["ideas"]
        got = kinds(["rat"])
        self.assertEqual({i["template"] for i in got}, randomvid.NEEDS_CO_STAR)
        self.assertEqual([i["co_stars"] for i in got], [["rat"]] * 3)
        for alone in (kinds([]), kinds(["rat"], co_star_chance=0)):
            self.assertFalse({i["template"] for i in alone} & randomvid.NEEDS_CO_STAR)

    def test_the_idle_round_and_the_weekly_plan_use_it(self):
        ideas = [{"id": f"i{n}", "topic": f"space rock {n}", "angle": "", "template": "quick_facts", "source": "reddit",
                  "added": 99 - n} for n in range(8)] + [{"id": "my", "topic": "my own", "template": "couch_date",
                                                         "source": "mine", "starred": True, "added": 1}]
        idle = {"on": True, "random_chance": 100, "guest_chance": 0}
        cfg = S.deep_merge(S.load_settings(), {"plan": {"count": 4}, "idle": idle})
        with tempfile.TemporaryDirectory() as d, mock.patch.object(server, "ROOT", Path(d)), \
                mock.patch("ideas.load", return_value={"fetched": 9e12, "ideas": ideas}), \
                mock.patch.object(server, "submit", side_effect=lambda j: j), mock.patch.object(server, "Job", return_value=mock.Mock(id="j")), \
                mock.patch.object(server.logs, "event"), mock.patch.object(server, "JOBS", {}), mock.patch.object(server, "idle_ready", return_value=""), \
                mock.patch.object(automake, "FILE", Path(d) / "automake.json"), \
                mock.patch.object(autopick, "recent_videos", return_value=[("method", False)]), \
                mock.patch.object(autopick, "recent_kinds", return_value=["quick_facts"] * 5), \
                mock.patch.object(S, "load_settings", return_value=cfg), \
                mock.patch.object(learn, "model", return_value=OFF), mock.patch.object(autopick, "co_star_ids", return_value=[]), \
                mock.patch("weekly.regulars", return_value=[]):      # (not this PC's actors)
            server.run_idle_batch(idle)
            server.run_weekly_plan(mark=False)
            specs = [json.loads(f.read_text()) for f in sorted((Path(d) / "build" / "series").glob("*.json"))]
        self.assertEqual(len(specs), 2)
        for spec in specs:
            kinds = [i["template"] for i in spec["ideas"]]
            self.assertEqual(kinds[0], "couch_date")                # your own idea: your kind
            self.assertNotIn("random", spec["ideas"][0])
            self.assertEqual(len(set(kinds)), len(kinds))           # a batch is spread within itself
            self.assertFalse(set(kinds[1:]) & randomvid.NEEDS_CO_STAR)
            self.assertNotIn("quick_facts", kinds[1:6])

    def chosen(self, judge, read=True):
        """The one rendered of a much-made mini story (a), a never-made talk show (b) and a weak one (c)."""
        v = lambda t, k, **r: {"title": t, "tpl_id": k, "idea": {}, "r": {"script": t, "read": read, **r}}     # noqa: E731

        def chat(url, model, system, user, *a, **k):
            return {"better": judge(*re.findall(r"^Video \d: (\w)", user, re.M))}
        with mock.patch.object(batch.story_editor.llm, "chat_json", chat), mock.patch("builtins.print"):
            got = batch.choose([v("a", "mini_story"), v("b", "talk_show"), v("c", "party", weak=True)], 1, "b", {"url": "u"}, "m",
                               ["mini_story"] * 2)
        return got[0]["title"]

    def test_the_judge_decides_and_the_kind_only_between_equals(self):
        self.assertEqual(self.chosen(lambda one, two: 1 if one == "a" else 2), "a")     # the better story, whatever its kind
        self.assertEqual(self.chosen(lambda one, two: 1), "b")                          # can't tell: the kind made least
        self.assertEqual(self.chosen(lambda one, two: 2), "b")
        self.assertEqual(self.chosen(lambda one, two: 1, read=False), "a")              # the editor gave no verdict: the judge alone

    def test_between_equals_of_one_kind_the_more_playful(self):
        dry = "[think] Everyone thinks fear is silly.\nI bet it’s about pressure.\nMy verdict? It's feeling not ready."
        fun = "[happy] I’m building a pyramid of plushies.\nIt fell on my bed!\nDon't tell anyone."
        self.assertEqual(batch.playful(dry), 0)
        self.assertAlmostEqual(batch.playful(fun), 2 / 3)
        self.assertEqual(batch.playful(None), 0)
        v = lambda s: {"title": s, "tpl_id": "method", "idea": {}, "r": {"script": s, "read": True}}       # noqa: E731
        for better, want in ((1, fun), (None, fun)):             # the same number both ways round = can't tell
            with mock.patch.object(batch.story_editor.llm, "chat_json", return_value={"better": better}), mock.patch("builtins.print"):
                got = batch.choose([v(dry), v(fun)], 1, "b", {"url": "u"}, "m", ["method"])
            self.assertEqual(got[0]["title"], want)

    def test_the_editor_says_whether_it_read_it(self):
        SE = batch.story_editor
        for verdict in (None, {"weak": False, "about": "cats", "share": 0, "broken": []}):
            with mock.patch.object(SE, "read", return_value=verdict):
                SE.edit("u", "m", "Cats", ["Cats purr."], lambda *a: [], log=lambda *a: None)
            self.assertEqual(SE.LAST.read, bool(verdict))

    def test_newest_by_when_it_was_made_not_the_files_date(self):
        with tempfile.TemporaryDirectory() as d:
            def save(name, kind, at, **batch_):
                f = Path(d) / f"{name}.json"
                f.write_text(json.dumps({"template": kind, "captions": {"style": "build"}, "batch": {"id": "x", **batch_}}))
                os.utime(f, (at, at))
            now = time.mktime((2026, 12, 16, 12, 0, 0, 0, 0, -1))
            save("old_121508001", "party", now, auto=True)                   # saved again today
            save("new_121609001", "pov", now - 3600, auto=True)
            save("mine_121610001", "top_five", now - 7200)                   # ideas you picked
            folder = Path(d)
            self.assertEqual(autopick.recent_kinds(folder=folder), ["top_five", "pov", "party"])
            self.assertEqual([k for k, _ in autopick.recent_videos(folder=folder, auto=True)], ["pov", "party"])


class Sentences(unittest.TestCase):
    def test_no_kind_loses_the_text_its_script_is_built_on(self):
        for kind, t in templates.TEMPLATES.items():
            asked = {overlays.KINDS[w] for w in re.findall(r"\[(\w+):", t["script"]) if w in overlays.KINDS}
            if asked - sentence_text.HUD_OK:
                self.assertIn(kind, autopick.NO_SENTENCES)

    def test_every_second_one(self):
        recent = []
        for _ in range(20):
            recent.insert(0, ("what_if", autopick.wants_sentences("what_if", recent)))
        self.assertIn(sum(b for _, b in recent), (9, 10, 11))
        self.assertFalse(autopick.wants_sentences("pov", []))
        self.assertTrue(autopick.wants_sentences("cosy_explainer", []) and autopick.wants_sentences("desktop", []))
        # a kind with captions of its own takes turns with them, whatever the others had
        self.assertTrue(autopick.wants_sentences("fake_lore", [("what_if", True)] * 5 + [("fake_lore", False)]))
        self.assertFalse(autopick.wants_sentences("fake_lore", [("what_if", False)] * 5 + [("fake_lore", True)]))

    def episode(self, **spec):
        calls = []

        def call(base, method, path, body=None, timeout=0):
            calls.append((method, body))
            return {"script": "Cats purr.", "set": "cafe", "start": "front", "shots": [{"line": "Cats purr."}], "id": "j"}
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "s.json"
            f.write_text(json.dumps({"base": "b", "ideas": [item("cats", titles=["Why do cats purr?"])], **spec}))
            with mock.patch.object(batch, "call", call), mock.patch.object(batch, "title_fits", return_value=True), \
                    mock.patch.object(batch, "report"), mock.patch.object(batch.FC, "applies", return_value=False), \
                    mock.patch.object(autopick, "recent_videos", return_value=[]), mock.patch("builtins.print"):
                batch.main(str(f))
        return next(b for m, b in calls if m == "PUT")

    def test_only_videos_made_without_you(self):
        self.assertNotIn("captions", self.episode())                          # ideas you picked
        self.assertNotIn("captions", self.episode(best=1, brainrot=True))     # one-word captions
        ep = self.episode(best=1)
        self.assertEqual(ep["batch"]["topic"], "cats")
        self.assertEqual(ep["captions"], {**S.load_settings()["captions"], "style": "build"})

    def test_the_first_render_keeps_it(self):
        ep = {"template": "fake_lore", "captions": self.episode(best=1)["captions"]}
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "e.json"
            f.write_text(json.dumps(ep), encoding="utf-8")
            server.remember_look(f)
            self.assertEqual(json.loads(f.read_text(encoding="utf-8"))["captions"], ep["captions"])
            f.rename(Path(d) / "x.json")
            (Path(d) / "x.json").write_text(json.dumps({**ep, "batch": {}, "idle": 1}), encoding="utf-8")
            self.assertEqual(autopick.recent_videos(folder=Path(d)), [("fake_lore", True)])


class Explainers(unittest.TestCase):
    def test_the_writer_is_never_given_a_placeholder_to_copy(self):
        """5 of 5 Story mode explainers wrote "[show: thing]" like the prompt did, so no model came (2026-12-16)."""
        import autodirect
        text = templates.TEMPLATES["how_it_works"]["script"]
        self.assertIn("[show: <", text)
        self.assertFalse([w for w in re.findall(r"\[show: (\w+)", text) if w in autodirect.SHOW_PLACEHOLDERS])

    def show(self, kind, imported=None, made=None):
        """What "[show: kind]" shows when the opened-up design fails its check."""
        with mock.patch.object(propgen, "library", return_value={}), mock.patch.object(propgen, "imported_def", return_value=imported), \
                mock.patch.object(propgen, "design_explainer", return_value={"name": "bad", "checked": False}), \
                mock.patch.object(propgen, "made_3d", return_value=made) as m:
            return propgen.show_def(kind, title=kind.replace("_", " "), log=lambda *a: None), m.called

    def test_a_failed_design_becomes_a_whole_3d_model_or_nothing(self):
        self.assertEqual(self.show("firefly", made={"name": "Firefly"}), ({"name": "Firefly"}, True))
        got, tried = self.show("firefly")
        self.assertTrue(got.get("nothing") and tried)

    def test_the_stock_brain_heart_and_battery_are_shown(self):
        for kind in ("brain", "heart", "battery"):
            self.assertEqual(self.show(kind)[0].get("stock"), kind)
        self.assertTrue(self.show("finger")[0].get("nothing"))

    def test_a_real_thing_the_script_asks_for_is_tried(self):
        """cog, prism, lockpick: words the studio has no model for were refused as junk; words that are no thing still are."""
        real = lambda kind, *a: kind not in ("ideal", "promise")      # noqa: E731
        for kind, want in (("cog", True), ("prism", True), ("lockpick", True), ("promise", False), ("next", False)):
            with mock.patch.object(propgen, "library", return_value={}), mock.patch.object(propgen, "imported_def", return_value=None), \
                    mock.patch.object(propgen, "design_explainer", return_value={"checked": False}), \
                    mock.patch.object(propgen, "is_real", real), mock.patch.object(propgen, "_make_3d_on", return_value=True), \
                    mock.patch("imported.packs", return_value=[]), mock.patch.object(propgen, "_make_model", return_value=None) as make:
                propgen.show_def(kind, title="Can light be frozen?", ollama={"url": "u", "model": "m"}, comfy_cfg={"url": "c"},
                                 log=lambda *a: None)
            self.assertEqual(make.called, want, kind)

    def test_a_design_nobody_looked_at_has_not_passed(self):
        d = {"parts": [{"name": n} for n in "abc"], "moves": []}
        for check_on, score, passed in ((True, None, False), (True, 8, True), (True, 3, False), (False, None, True)):
            with mock.patch.object(propgen, "library", return_value={}), mock.patch.object(propgen, "_preview", return_value=False), \
                    mock.patch.object(propgen, "design_call", return_value="x"), mock.patch.object(propgen, "_explainer_clean", lambda *a: dict(d)), \
                    mock.patch.object(propgen, "_prop_check_on", return_value=check_on), \
                    mock.patch.object(propgen, "look_score", return_value=(score, "")), mock.patch.object(propgen, "_save") as save:
                got = propgen.design_explainer("cog", ollama={"url": "u", "model": "m"}, log=lambda *a: None)
            self.assertEqual(got["checked"], passed)
            self.assertEqual(save.called, not (check_on and score is None))

    def test_a_wrong_model_is_worse_than_none(self):
        for kind, near in (("graphics_card", None), ("ice_cream_machine", None), ("chip", {"name": "Chips"}),
                           ("processor", {"name": "Food processor"})):
            got, tried = self.show(kind, imported=near)
            self.assertTrue(got.get("nothing") and tried, (kind, got.get("name")))
        self.assertEqual(self.show("sandwich", imported={"name": "Sandwich"})[0]["name"], "Sandwich")


class Simulation(unittest.TestCase):
    def test_forty_videos(self):
        """Every kind comes up, none more than twice, with a handful of news topics that suit few of them."""
        topics = [("Black hole pair orbit", "how_it_works"), ("Cute bunny", "quick_facts"), ("Christmas traditions", "top_five"),
                  ("Gaming frustration loops", "mini_story"), ("Solar Energy", "how_it_works"), ("Romanian Revolution", "quick_facts")]
        db = {"ideas": [{"id": n, "added": n, **item(*topics[n % 6][:1], template=topics[n % 6][1])} for n in range(60)]}
        rng, kinds = random.Random(4), []
        with mock.patch.object(learn, "model", return_value=OFF):
            while len(kinds) < 40:
                kinds.insert(0, rng.choice(weekly.pick(db, 3, kinds, rng=rng))["template"])      # one of three is rendered
        self.assertGreaterEqual(len(set(kinds)), 20)
        self.assertLessEqual(max(Counter(kinds).values()), 3)


if __name__ == "__main__":
    unittest.main()
