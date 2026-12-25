"""The length and the example scripts of a video made without you, from the numbers (2026-12-25). Made-up videos only."""
import json
import random
import re
import sys
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import autopick  # noqa: E402
import batch  # noqa: E402
import examples  # noqa: E402
import learn  # noqa: E402
import llm_writer as W  # noqa: E402
import method  # noqa: E402
import stats  # noqa: E402
import story_editor  # noqa: E402

CFG = {"on": True, "explore": 0, "min_videos": 6}
OFF = ({}, 0, False)
WORSE, BETTER = {"lift": 0.6, "videos": 30, "sure": True}, {"lift": 1.5, "videos": 30, "sure": True}
ON = ({"length": {"50 s +": WORSE, "20-35 s": {"lift": 1.4, "videos": 5, "sure": False}}}, 40, True)
STARTERS = [{"id": "s1", "kind": "what_if", "title": "Starter one", "script": "One."},
            {"id": "s2", "kind": "what_if", "title": "Starter two", "script": "Two."}]


def patched(m=ON, **cfg):
    return (mock.patch.object(learn, "model", return_value=m), mock.patch.object(learn, "cfg", return_value={**CFG, **cfg}))


class Length(unittest.TestCase):
    def got(self, kind, lines, co=False, m=ON, seed=1, **cfg):
        a, b = patched(m, **cfg)
        with a, b:
            return autopick.learned_lines(kind, lines, co, random.Random(seed))

    def test_a_proven_worse_length_gives_way_to_the_nearest(self):
        self.assertEqual(self.got("what_if", 13), (10, "shorter than planned: your videos over 50 s do worse"))
        self.assertEqual(self.got("top_five", 11), (8, "shorter than planned: your videos over 50 s do worse"))
        for n in (4, 6, 8, 11):
            self.assertIsNone(self.got("what_if", n))                       # nothing against those
        both = {"50 s +": WORSE, "35-50 s": WORSE}
        self.assertEqual(self.got("what_if", 13, m=({"length": both}, 40, True))[0], 6)
        self.assertIsNone(self.got("top_five", 11, m=({"length": both}, 40, True)))      # a Top 5 can't be that short

    def test_a_proven_better_length_the_kind_can_carry(self):
        m = ({"length": {"20-35 s": BETTER}}, 40, True)
        self.assertEqual(self.got("what_if", 10, m=m), (6, "shorter than planned: your videos of 20-35 s do better"))
        self.assertIsNone(self.got("what_if", 6, m=m))
        self.assertIsNone(self.got("top_five", 8, m=m))
        self.assertEqual(self.got("what_if", 6, m=({"length": {"50 s +": BETTER}}, 40, True))[1], "longer than planned: your videos over 50 s do better")

    def test_nothing_proven_exploring_or_off(self):
        unsure = {k: {**v, "sure": False} for k, v in ON[0]["length"].items()}
        for m in (({"length": unsure}, 40, True), ({}, 40, True), (ON[0], 40, False)):
            self.assertIsNone(self.got("what_if", 13, m=m))
        self.assertIsNone(self.got("what_if", 13, explore=100))
        some = [self.got("what_if", 13, seed=i, explore=30) for i in range(300)]
        self.assertTrue(60 < some.count(None) < 120)

    def test_the_real_switch(self):
        rows = [{"views": 100 + i % 7, "likes": 1, "seconds": 60 if i % 2 else 40, "template": "what_if"} for i in range(40)]
        for r in rows[1::2]:
            r["views"] //= 9
        for on in (True, False):
            learn._CACHE.clear() if on else None                             # (off: at once, with the numbers still kept)
            with mock.patch.object(learn, "cfg", return_value={**CFG, "on": on}), mock.patch.object(stats, "summary", return_value={"rows": rows}):
                self.assertEqual(bool(autopick.learned_lines("what_if", 13)), on)
        learn._CACHE.clear()

    def test_every_kind_keeps_room_for_its_form(self):
        import templates
        for kind, t in templates.TEMPLATES.items():
            for co in (False, True):
                for value in ("20-35 s", "35-50 s", "50 s +"):
                    got = self.got(kind, 9, co, ({"length": {value: BETTER}}, 40, True))
                    if got:
                        self.assertLessEqual(got[0], max(13, t["lines"][1]))
                        self.assertGreaterEqual(got[0], t["lines"][0] if kind in templates.LIST_KINDS | {"method"} else 5, kind)


class InABatch(unittest.TestCase):
    def run_batch(self, idea=(), learned=(5, "shorter than planned: x"), answer=(), **spec):
        sent, said, self.saved = [], [], None

        def call(base, method_, path, body=None, timeout=0):
            if path == "/api/ai/script":
                sent.append(body)
                return {"script": "Clouds are heavy.", "set": "cafe", **dict(answer)}
            if path.startswith("/api/episodes/"):
                self.saved = body
            return {"set": "cafe", "start": "front", "shots": [], "id": "j"}
        item = {"id": "a", "topic": "clouds", "template": "what_if", "titles": ["What if clouds fell?"], **dict(idea)}
        pick = mock.Mock(side_effect=learned) if isinstance(learned, Exception) else mock.Mock(return_value=learned)
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "s.json"
            f.write_text(json.dumps({"base": "http://x", "ideas": [item], "render": False, **spec}), encoding="utf-8")
            with mock.patch.object(batch, "call", call), mock.patch.object(batch, "report"), \
                    mock.patch.object(autopick, "learned_lines", pick), mock.patch.object(autopick, "recent_kinds", return_value=[]), \
                    mock.patch.object(autopick, "wants_sentences", return_value=False), mock.patch.object(batch.story_editor, "best_of", return_value=0), \
                    mock.patch("builtins.print", lambda *a, **k: said.append(" ".join(map(str, a)))):
                batch.main(f)
        self.pick = pick
        return sent[0], "\n".join(said)

    def test_made_without_you(self):
        body, said = self.run_batch(best=1, length="long", answer={"examples": ["My frog"]})
        self.assertEqual((body["lines"], body["learn"]), (5, True))
        self.assertIn(self.pick.call_args[0][1], range(10, 14))              # (the plan's own length is what it starts from)
        self.assertIn("[learn] shorter than planned: x\n", said)
        self.assertIn("[learn] examples: My frog\n", said)
        self.assertEqual(self.saved["batch"]["examples"], ["My frog"])
        self.assertNotIn("examples", self.run_batch(best=1) and self.saved["batch"])

    def test_nothing_proven_is_the_plans_length(self):
        for length, lines in (("long", range(10, 14)), ("medium", range(6, 9)), ("short", (4, 5))):
            body, said = self.run_batch(learned=None, best=1, length=length)
            self.assertIn(body["lines"], lines)
            self.assertNotIn("[learn]", said)

    def test_what_you_asked_for_stays_exactly(self):
        for spec in ({}, {"length": "short"}, {"variation_of": {"id": "e", "title": "T", "mode": "part2"}}):
            body, said = self.run_batch(**spec)
            self.assertNotIn("learn", body)
            self.assertIn(body["lines"], (4, 5) if spec.get("length") else (6, 7, 8))
            self.assertNotIn("[learn]", said)
            self.pick.assert_not_called()

    def test_an_error_says_why(self):
        body, said = self.run_batch(learned=ValueError("broken numbers"), best=1)
        self.assertIn(body["lines"], (6, 7, 8))
        self.assertIn("ValueError: broken numbers", said)

    def test_a_mystery_keeps_its_own(self):
        idea = {"topic": "haunted lighthouse", "angle": "a ghost", "template": "method", "titles": ["The haunted lighthouse"], "where": "r/nosleep"}
        self.assertIn(self.run_batch(idea, best=1)[0]["lines"], (6, 7, 8))
        self.pick.assert_not_called()


class TheServer(unittest.TestCase):
    def test_learn_reaches_the_writer_only_when_sent(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web"))
        import make_web
        for body, want in (({}, False), ({"learn": True}, True)):
            h = mock.Mock()
            h.body_json.return_value = {"title": "T", "set": "cafe", "template": "what_if", **body}
            with mock.patch.object(make_web.S, "load_character", return_value={"name": "Nia"}), \
                    mock.patch.object(make_web.llm, "generate_script", return_value=["Hi."]) as got:
                make_web.handle(h, "POST", ["ai", "script"])
            self.assertIs(got.call_args[1]["learned"], want)


GOOD = ["[happy] My frog opened a bank today.", "He only takes flies as money.", "I had none, so he frowned.",
        "[sad] My loan was refused on the spot.", "Now I catch flies for a frog."]


class Examples(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir, self.scored = Path(tmp.name), []
        self.weak, self.reads, self.down = set(), [], False
        examples._READ.clear()
        for p in (*patched(), mock.patch.object(examples, "MINE", self.dir / "mine.json"),
                  mock.patch.object(examples, "load", return_value=STARTERS),
                  mock.patch.object(stats, "summary", side_effect=lambda: {"rows": [r for r, _ in self.scored]}),
                  mock.patch.object(stats, "_scripts", side_effect=lambda: {p.stem: p for p in self.dir.glob("*.json")}),
                  mock.patch.object(learn, "scores", side_effect=lambda rows: self.scored),
                  mock.patch.object(story_editor, "read", side_effect=self.read)):
            p.start()
            self.addCleanup(p.stop)

    def read(self, u, m, title, *a, **k):
        self.reads.append(title)
        return None if self.down else {"weak": title in self.weak, "about": "", "broken": []}

    def pool(self, n=4, **kw):
        for i, thing in enumerate(("spoons", "doors", "lamps", "chairs", "pens", "boats")[:n]):
            self.add(f"v{i}", f"What if {thing} sang?", **{"lines": [f"[happy] {thing} it is."] + GOOD, **kw})

    def add(self, key, title, score=0.5, lines=GOOD, row=(), **ep):
        self.scored.append(({"key": key, "language": "en", "views": 9, "yt": {"views": 9}, **dict(row)}, score))
        (self.dir / f"{key}.json").write_text(json.dumps(
            {"title": title, "template": "what_if", "script": "\n".join(lines), "shots": [{"line": "x"}], **ep}), encoding="utf-8")

    def one(self, *a, **k):
        """What best() gives when one fitting script were enough."""
        with mock.patch.object(examples, "ENOUGH", 1):
            return self.best(*a, **k)

    def best(self, title="What if clouds fell?", kind="what_if", co=(), seed=1, **kw):
        return [e["title"] for e in examples.best(kind, title, co, rng=random.Random(seed), **kw)]

    def test_only_the_clearly_better_ones_that_fit(self):
        self.add("ok", "What if my frog had a bank?")
        self.add("low", "What if spoons sang?", 0.1)
        self.add("lt", "What if doors slept?", row={"language": "lt"})
        self.add("rot", "What if chairs ran?", row={"brainrot": True})
        self.add("kind", "What if lamps cried?", template="pov")
        self.add("old", "What if shoes flew?", lines=["[do:licks] A line."] + GOOD)
        self.add("short", "What if pens talked?", lines=GOOD[:3])
        self.add("case", "What if walls watched?", case_file={"kind": "mystery"})
        self.add("guest", "What if soup laughed?", shots=[{"line": "Hi", "speaker": "aunt"}])
        self.add("zz_test_x", "What if hats sneezed?", feature_test="look at it")
        self.add("made", "What if cups danced?", batch={"auto": True, "examples": ["Another"]})
        self.add("star", "What if Zorbo Blim ate soup?")
        self.add("star2", "What if soup was sad?", lines=GOOD + ["Even Zorbo Blim cried about it."])
        self.add("weak", "What if socks voted?", lines=["Socks vote now."] + GOOD)
        self.weak = {"What if socks voted?"}
        self.scored.append(({"key": "gone", "language": "en"}, 0.9))
        for seed in range(20):
            self.assertEqual(self.one(seed=seed), ["What if my frog had a bank?"])

    def test_a_day_or_a_place_is_nobody(self):
        self.add("a", "What if my frog had a bank?", lines=GOOD + ["It has been closed since Tuesday in Britain."])
        self.assertEqual(self.one(), ["What if my frog had a bank?"])

    def test_remixes_of_one_video_count_once(self):
        for i in range(4):
            self.add(f"r{i}", "What if my frog had a bank?")
        self.add("same", "What if a toad had a bank?")                        # another title, the same script
        self.assertEqual((self.best(), len(self.one())), ([], 1))

    def test_never_the_same_topic(self):
        self.add("a", "What if my frog had a bank?")
        self.assertEqual(self.one("What if every frog vanished?"), [])
        self.assertEqual(self.one("What if it rained?", idea="frogs - they fall"), [])
        self.assertEqual(self.one("Is a loan paid in flies?"), [])            # (said in its lines, not in its title)

    def test_variety_two_platforms_first_and_explore(self):
        self.pool(4)
        self.add("one", "What if clocks talked?", row={"yt": None})
        got = Counter(t for s in range(200) for t in self.best(seed=s))
        self.assertEqual(len(got), 4)                                        # the one-platform video waits
        self.assertGreater(min(got.values()), 60)
        with mock.patch.object(learn, "cfg", return_value={**CFG, "explore": 100}):
            self.assertEqual(self.best(), [])

    def test_under_four_that_fit_is_as_always(self):
        self.pool(3)
        self.assertEqual((self.best(), self.reads), ([], []))
        self.add("four", "What if clocks talked?")
        self.assertEqual(len(self.best()), 2)

    def test_few_editor_reads(self):
        self.pool(6)
        self.weak = {r["key"] and f"What if {x} sang?" for r, _ in self.scored for x in ("spoons", "doors", "lamps", "chairs", "pens", "boats")}
        self.assertEqual((self.best(), len(self.reads)), ([], 4))
        examples._READ.clear()
        self.reads, self.down = [], True
        self.assertEqual((self.best(), len(self.reads)), ([], 1))

    def test_keyword_line_and_repeats_go(self):
        self.add("a", "What if my frog had a bank?", lines=GOOD + [GOOD[1], "Comment FROG and I'll send you a little secret!", "And that is my whole career now."])
        text = self.text()
        self.assertNotIn("Comment", text)
        self.assertEqual(text.count("flies as money"), 1)

    def test_the_same_co_star_or_nobody(self):
        self.add("duo", "What if my frog had a bank?", co_stars=["robot"], shots=[{"line": "Hi", "speaker": "robot"}])
        with mock.patch("settings.load_character", return_value={"name": "Bolt"}):
            self.assertEqual(self.one(), [])
            self.assertEqual(self.one(co=["Mia"]), [])
            self.assertEqual(self.one(co=["Bolt"]), ["What if my frog had a bank?"])

    def test_a_methods_shape(self):
        self.add("m", "What if my frog had a bank?", template="method", shape="list")
        self.add("s", "What if lamps cried?", template="mini_story")
        self.assertEqual(self.one(kind="list"), ["What if my frog had a bank?"])
        self.assertEqual(self.one(kind="story"), ["What if lamps cried?"])
        self.assertEqual(self.one(kind="top_five"), [])

    def text(self):
        with mock.patch.object(examples, "ENOUGH", 1):
            return examples.best("what_if", "What if clouds fell?", rng=random.Random(1))[0]["script"]

    def test_yours_by_hand_then_the_best_then_the_starters(self):
        own = [{"title": "Best", "script": "Yes."}]
        titles = lambda: re.findall(r'--- "(.*)"', examples.note("what_if", "x", own=own))  # noqa: E731
        self.assertEqual(titles(), ["Best", "Starter one"])
        self.pool(4)
        examples.MINE.write_text("[]", encoding="utf-8")
        self.assertEqual(self.best(), [])                                    # two of yours for this kind: nothing to fill
        self.assertEqual(titles(), ["Starter one", "Starter two"])
        with mock.patch.object(examples, "load", return_value=[STARTERS[0], {**STARTERS[1], "kind": "pov"}]):
            self.assertEqual(len(self.best()), 1)
            self.assertEqual(titles(), ["Starter one", "Best"])              # yours for another kind doesn't count

    def test_never_the_same_script_twice(self):
        self.pool(4)
        self.add("frog_1", "What if my frog had a bank?")
        for same in ({"title": "what if my frog had a bank?"}, {"title": "Polished", "from": "x_9 + frog_1"}):
            with mock.patch.object(examples, "load", return_value=[{**STARTERS[0], **same}]):
                self.assertNotIn("What if my frog had a bank?", {t for s in range(30) for t in self.best(seed=s)})

    def test_a_copied_line_goes_but_never_the_ending(self):
        own, new = [{"script": "\n".join(GOOD)}], ["Clouds fell on my roof.", "He only takes flies as money.", "[sad] The roof gave up.", GOOD[4]]
        self.assertEqual(W.drop_repeats(new, own=own), [new[0], new[2], new[3]])
        self.assertEqual(W.drop_repeats(new), new)
        for keep in ([GOOD[1], "The sky is next."], ["Hello clouds.", "He takes flies.", "The sky is next."]):      # a set opening, a short line
            self.assertEqual(W.drop_repeats(keep, own=own), keep)

    def test_off_reads_nothing(self):
        with mock.patch.object(learn, "model", return_value=OFF), mock.patch.object(stats, "summary", side_effect=AssertionError("read")):
            self.assertEqual(self.one(), [])

    # ---- in the writer ----
    def prompts(self, learned, title="What if clouds fell?", **kw):
        sent, report = [], {}

        def chat(u, m, system, user, *a, **k):
            sent.append(system + user)
            return "\n".join(GOOD)
        with mock.patch.object(W.llm, "chat", chat), mock.patch.object(W.llm, "chat_json", return_value={}), \
                mock.patch.object(W, "research", return_value=(None, "")), mock.patch.object(W, "off_overlays", return_value=set()):
            W.generate_script("u", "m", title, {"name": "Nia"}, {}, story=True, facts_first=False, hook_style="question", drafts=1,
                              log=lambda *_: None, report=report, learned=learned, **{"kind": "what_if", **kw})
        return sent, report

    def test_the_writer_sees_them_only_when_learned(self):
        before = self.prompts(False)
        self.assertEqual(self.prompts(True), before)                        # none fits: as always
        self.pool(4)
        self.assertEqual(self.prompts(False), before)                       # by hand
        sent, report = self.prompts(True)
        self.assertEqual(sent[0].count('--- "What if '), 2)
        self.assertIn("Never reuse their topic, jokes or lines", sent[0])
        self.assertEqual(len(report["examples"]), 2)
        with mock.patch.object(learn, "model", return_value=OFF):
            self.assertEqual(self.prompts(True), before)
        with mock.patch.object(stats, "summary", side_effect=OSError("locked")):
            self.assertEqual(self.prompts(True), before)

    def test_a_mystery_never(self):
        with mock.patch.object(examples, "best", return_value=[]) as got, mock.patch.object(method, "pick_shape", return_value="story"):
            self.prompts(True, "The haunted lighthouse", kind="method", idea="haunted lighthouse - a ghost", idea_where="r/nosleep")
            got.assert_not_called()
            self.prompts(True, kind="method")
            self.assertEqual(got.call_args[0][0], "story")


if __name__ == "__main__":
    unittest.main()
