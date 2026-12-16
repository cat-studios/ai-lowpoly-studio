"""Videos made without you: an even spread of kinds that fit the topic, Big sentence text for about half, explainers that
name their 3D model (2026-12-16).  python -m unittest discover tests"""
import json
import random
import re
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
import overlays  # noqa: E402
import sentence_text  # noqa: E402
import server  # noqa: E402
import settings as S  # noqa: E402
import templates  # noqa: E402

OFF = ({}, 0, False)            # learning has no say


def item(topic, angle="", template="quick_facts", **kw):
    return {"topic": topic, "angle": angle, "template": template, **kw}


class Fits(unittest.TestCase):
    def fits(self, *a, **k):
        return set(autopick.fitting_kinds(item(*a, **k)))

    def test_the_topic_decides(self):
        black = self.fits("Black hole pair orbit", "How do supermassive black holes form such close orbits?", "how_it_works")
        self.assertLessEqual({"how_it_works", "deep_theory", "quick_facts"}, black)
        self.assertFalse(black & {"cosy_explainer", "party", "couch_date", "fake_lore", "talk_to_you", "desktop"})
        self.assertIn("party", self.fits("Panini sandwiches", "Trace the history of this Italian food."))
        self.assertIn("desktop", self.fits("Minecraft Life", template="what_if"))
        self.assertNotIn("quick_facts", self.fits("Minecraft Life", template="what_if"))       # made up: no facts in it

    def test_countries_never_become_fake_lore(self):            # (2026-12-11)
        self.assertNotIn("fake_lore", self.fits("Top 5 countries", template="top_five"))

    def test_serious_topics_get_no_jokes(self):
        got = self.fits("Romanian Revolution", "Explain how protests can spark change.", "how_it_works")
        self.assertLessEqual(got, {"how_it_works", "quick_facts", "myth_or_fact", "deep_theory"})
        self.assertEqual(self.fits("War story", template="mini_story"), {"quick_facts"})

    def test_company_is_needed(self):
        love = ("A romance", "two friends in love")
        self.assertFalse(self.fits(*love, "mini_story") & {"couch_date", "duo_vibe", "conversation"})
        self.assertLessEqual({"couch_date", "duo_vibe", "conversation"}, self.fits(*love, "mini_story", co_stars=["rat"]))
        self.assertEqual(self.fits(*love, "mini_story", regulars=["mom"]) & {"couch_date", "duo_vibe", "conversation"},
                         {"conversation"})

    def test_your_own_kind_stays(self):
        for mine in ({"source": "mine"}, {"titles": ["Why cats rule"]}):
            it = item("cats", template="deep_theory", **mine)
            autopick.spread_kinds([it], ["deep_theory"] * 9)
            self.assertEqual(it["template"], "deep_theory")


class Spread(unittest.TestCase):
    def test_a_batch_is_spread_within_itself(self):
        items = [item(f"space rock {i}") for i in range(6)]
        with mock.patch.object(learn, "model", return_value=OFF):
            autopick.spread_kinds(items, ["talk_show"], random.Random(1))
        kinds = [i["template"] for i in items]
        self.assertEqual(len(set(kinds)), 6)
        self.assertNotIn("talk_show", kinds[:5])

    def test_the_idle_round_and_the_weekly_plan_use_it(self):
        ideas = [{"id": f"i{n}", "topic": f"space rock {n}", "angle": "", "template": "quick_facts", "source": "reddit",
                  "added": 99 - n} for n in range(8)] + [{"id": "my", "topic": "my own", "template": "couch_date",
                                                         "source": "mine", "starred": True, "added": 1}]
        cfg = S.deep_merge(S.load_settings(), {"plan": {"count": 4}})
        with tempfile.TemporaryDirectory() as d, mock.patch.object(server, "ROOT", Path(d)), \
                mock.patch("ideas.load", return_value={"fetched": 9e12, "ideas": ideas}), \
                mock.patch.object(server, "submit", side_effect=lambda j: j), mock.patch.object(server, "Job"), mock.patch.object(server.logs, "event"), \
                mock.patch.object(autopick, "recent_kinds", return_value=["quick_facts"] * 5), \
                mock.patch.object(S, "load_settings", return_value=cfg), \
                mock.patch.object(learn, "model", return_value=OFF), mock.patch.object(autopick, "co_star_ids", return_value=[]):
            server.run_idle_batch({"count": 1, "random_chance": 100, "guest_chance": 0})
            server.run_weekly_plan(mark=False)
            specs = [json.loads(f.read_text()) for f in sorted((Path(d) / "build" / "series").glob("*.json"))]
        self.assertEqual(len(specs), 2)
        for spec in specs:
            kinds = [i["template"] for i in spec["ideas"]]
            self.assertEqual(kinds[0], "couch_date")                # your own idea: your kind
            self.assertNotIn("random", spec["ideas"][0])
            self.assertEqual(len(set(kinds[1:6])), len(kinds[1:6]))
            self.assertNotIn("quick_facts", kinds[1:6])

    def test_the_rendered_one_is_the_kind_made_least(self):
        v = lambda t, k, **r: {"title": t, "tpl_id": k, "idea": {}, "r": {"script": t, **r}}     # noqa: E731
        written = [v("a", "mini_story"), v("b", "talk_show"), v("c", "party", weak=True), v("d", "mini_story")]
        with mock.patch.object(batch.story_editor, "best_of", return_value=0), mock.patch("builtins.print"):
            got = batch.choose(written, 3, "b", {"url": "u"}, "m", ["mini_story", "mini_story"])
        self.assertEqual([g["title"] for g in got], ["b", "a", "d"])          # (a weak one is never made)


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


class Simulation(unittest.TestCase):
    def test_forty_videos(self):
        topics = [("Black hole pair orbit", "How do black holes orbit?", "how_it_works"), ("Cute bunny", "Why bunnies are adorable", "quick_facts"),
                  ("Christmas traditions", "Unusual customs", "top_five"), ("Gaming frustration loops", "Recurring problems in games", "mini_story"),
                  ("Millionaire roommate", "What if a gamer got a benefactor?", "what_if"), ("Vitamin supplements", "Debunk common myths", "myth_or_fact"),
                  ("Solar Energy", "How solar energy works", "how_it_works"), ("Guilty dog's reaction", "The psychology of canine guilt", "quick_facts")]
        rng, kinds = random.Random(4), []
        with mock.patch.object(learn, "model", return_value=OFF):
            for n in range(40):
                three = [item(*rng.choice(topics)) for _ in range(3)]
                autopick.spread_kinds(three, kinds, rng)
                kinds.insert(0, min((i["template"] for i in three), key=kinds.count))
        self.assertGreaterEqual(len(set(kinds)), 14)
        self.assertLessEqual(max(Counter(kinds).values()), 5)


if __name__ == "__main__":
    unittest.main()
