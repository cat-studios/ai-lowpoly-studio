"""The little secret of a comment keyword (pipeline/dm_secret.py, igreply.secret_message): one per video, the same for
everybody, yours to change. Everything mocked, nothing is sent.  python -m unittest discover tests"""
import copy
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock
from urllib.error import HTTPError

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "pipeline"), str(ROOT / "web"), str(ROOT / "tests")]
import catalog  # noqa: E402
import dm_secret as D  # noqa: E402
import episode_edit  # noqa: E402
import igreply  # noqa: E402
import run_episode  # noqa: E402
from test_visuals_js import NODE, js  # noqa: E402

GOOD = "I hid the last lantern under my bed and blamed the owl for it. Now the owl wants a key to my room."
SCRIPT = "[happy] Who took the lantern?\nOwl: Not me!\nComment LANTERN and I'll send you a little secret!"
EP = {"title": "Who took the lantern?", "template": "mini_story", "script": SCRIPT, "shots": [{"line": "Who took the lantern?"}],
      "cta": {"word": "LANTERN", "gift": "text", "message": ""}}


class Reply(unittest.TestCase):
    """run_once over a real episode file."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "episodes").mkdir()
        (self.root / "output").mkdir()
        (self.root / "output" / "lantern_1.mp4").write_bytes(b"x")
        self.path = self.root / "episodes" / "lantern_1.json"
        self.stamp = time.strftime("%Y-%m-%dT%H:%M:%S+0000", time.gmtime(time.time() - 3600))
        self.cfg, self.dms, self.lines, self.fans = {"token": "t", "user_id": "u"}, [], [], ["c1", "c2"]
        self.asked = []
        for p in (mock.patch.object(igreply, "ROOT", self.root), mock.patch.object(igreply, "STORE", self.root / "replies.json"),
                  mock.patch.object(igreply, "cfg", side_effect=lambda: self.cfg), mock.patch.object(igreply, "_call", side_effect=self.call),
                  mock.patch.object(igreply, "_json_call", side_effect=lambda path, tok, body: self.dms.append(body["message"]["text"]) or {}),
                  mock.patch.object(igreply, "GAP", 0), mock.patch("stats.load", return_value={"videos": {}}),
                  mock.patch("llm.chat_json", side_effect=self.ai)):
            p.start()
            self.addCleanup(p.stop)
        self.answer = {"secrets": [GOOD]}
        self.save(EP)

    def save(self, ep):
        self.path.write_text(json.dumps(ep), encoding="utf-8")
        os.utime(self.path, (1_700_000_000, 1_700_000_000))

    def disk(self):
        return json.loads(self.path.read_text(encoding="utf-8"))

    def ai(self, *a, **k):
        self.asked.append(" ".join(str(x) for x in a))
        if isinstance(self.answer, BaseException):
            raise self.answer
        return self.answer

    def call(self, method, path, token, **p):
        if path.endswith("/media"):
            return {"data": [{"id": "p1", "caption": "Comment LANTERN", "timestamp": self.stamp}]}
        if path.endswith("/comments"):
            return {"data": [{"id": c, "text": "lantern, says Zorblax", "timestamp": self.stamp, "username": f"fan_{c}"} for c in self.fans]}
        return {}

    def run_once(self, **k):
        return igreply.run_once(log=self.lines.append, **k)

    def test_an_old_video_gets_one_secret_for_everybody(self):
        self.run_once()
        self.fans.append("c3")
        self.answer = {"secrets": ["I am another secret about the lantern, and I would never be told to anybody at all, ever."]}
        self.run_once()
        self.assertEqual(self.dms, [D.LEAD + GOOD] * 3)
        self.assertEqual(self.disk(), {**EP, "cta": {**EP["cta"], "message": D.LEAD + GOOD, "ai": True}})
        self.assertEqual(len(self.asked), 1)
        self.assertEqual(self.path.stat().st_mtime, 1_700_000_000)          # the video isn't out of date

    def test_nothing_of_the_viewer_goes_to_the_ai(self):
        self.run_once()
        self.assertNotIn("fan_", self.asked[0])
        self.assertNotIn("Zorblax", self.asked[0])

    def test_no_ai_still_tells_a_secret_and_the_same_one(self):
        for wrong in (OSError("off"), SystemExit("no"), TimeoutError(), KeyError("x"), ValueError("bad json")):
            with self.subTest(repr(wrong)):
                self.save(EP)
                (self.root / "replies.json").unlink(missing_ok=True)
                self.dms.clear()
                self.answer = wrong
                self.assertEqual(self.run_once()["replied"], 2)
                self.assertEqual(self.dms, [D.LEAD + D.fallback("lantern_1")] * 2)
                self.assertEqual(self.disk()["cta"]["message"], self.dms[0])

    def test_your_own_message_and_your_settings_message_win(self):
        self.save({**EP, "cta": {**EP["cta"], "message": "Mine"}})
        self.run_once()
        self.assertEqual(self.dms, ["Mine"] * 2)
        self.save(EP)
        self.cfg["cta_message"] = "Thanks for {word} on {title}"
        self.fans[:] = ["c8"]
        self.run_once()
        self.assertEqual(self.dms[2:], ["Thanks for LANTERN on Who took the lantern?"])
        self.assertEqual((self.asked, self.disk()), ([], EP))

    def test_one_typed_during_the_run_wins(self):
        def typed(*a, **k):
            self.save({**EP, "cta": {**EP["cta"], "message": "Typed just now"}})
            return self.answer
        with mock.patch("llm.chat_json", side_effect=typed):
            self.run_once()
        self.assertEqual(self.dms, ["Typed just now"] * 2)

    def test_the_other_gifts_stay_as_they_were(self):
        with mock.patch.object(igreply, "facts_text", return_value="The facts"):
            self.save({**EP, "cta": {**EP["cta"], "gift": "facts"}})
            self.run_once()
        self.assertEqual((self.dms, self.asked), (["The facts"] * 2, []))

    def test_a_dry_run_asks_and_saves_nothing(self):
        self.run_once(dry=True)
        self.assertEqual((self.dms, self.asked, self.disk()), ([], [], EP))
        self.assertFalse((self.root / "replies.json").exists())

    def test_a_slow_ai_holds_up_one_video_a_run_not_the_others(self):
        for key, word in (("owl_1", "OWL"), ("moon_1", "MOON")):
            (self.root / "output" / f"{key}.mp4").write_bytes(b"x")
            (self.root / "episodes" / f"{key}.json").write_text(json.dumps({**EP, "cta": {"word": word, "gift": "text", "message": "Mine" if word == "MOON" else ""}}),
                                                                encoding="utf-8")

        def call(method, path, token, **p):
            if path.endswith("/media"):
                return {"data": [{"id": w, "caption": f"Comment {w}", "timestamp": self.stamp} for w in ("LANTERN", "OWL", "MOON")]}
            return {"data": [{"id": f"c{path}", "text": path.split("/")[0], "timestamp": self.stamp, "username": "x"}]} if path.endswith("/comments") else {}
        clock = [0.0]

        def slow(*a, **k):
            clock[0] += igreply.SECRET_TIME + 1
            return self.answer
        with mock.patch.object(igreply, "_call", side_effect=call), mock.patch("llm.chat_json", side_effect=slow) as ai, \
                mock.patch.object(igreply.time, "monotonic", side_effect=lambda: clock[0]):
            self.run_once()
            self.assertEqual((self.dms, ai.call_count), ([D.LEAD + GOOD, "Mine"], 1))
            self.run_once()
        self.assertEqual(self.dms, [D.LEAD + GOOD, "Mine", D.LEAD + GOOD])

    def test_another_run_that_answered_during_the_wait_counts(self):
        def other(*a, **k):
            igreply.save({"replied": {"c1": {"at": time.time(), "ok": True, "dm": True}}})
            return self.answer
        with mock.patch("llm.chat_json", side_effect=other):
            self.run_once()
        self.assertEqual(len(self.dms), 1)                      # c2 only
        self.assertTrue(igreply.load()["replied"]["c1"]["dm"])

    def test_a_save_by_a_render_in_between_isnt_lost(self):
        real, once = json.loads, []

        def loads(text, *a, **k):
            got = real(text, *a, **k)
            if isinstance(got, dict) and "shots" in got and not once:
                once.append(1)
                self.path.write_text(json.dumps({**EP, "set": "r_attic"}), encoding="utf-8")
            return got
        with mock.patch.object(igreply.json, "loads", side_effect=loads):
            self.assertEqual(igreply.save_message("lantern_1", GOOD), GOOD)
        self.assertEqual((self.disk()["set"], self.disk()["cta"]["message"]), ("r_attic", GOOD))
        self.assertGreater(self.path.stat().st_mtime, 1_700_000_000)          # its new time stays

    def test_a_long_message_never_cuts_the_link(self):
        link = "https://files.example/abc"
        for msg in ("word " * 178, "\U0001f43e" * 400, "\u0117" * 900):
            with mock.patch.object(igreply, "_link", return_value=link), mock.patch.object(igreply, "make_gif"):
                got = igreply.gift_text("k", EP, {"word": "A", "gift": "gif", "message": msg.strip()})
            self.assertTrue(got.endswith(link), got[-60:])
            self.assertLessEqual(len(got.encode()), igreply.DM_BYTES)
            self.assertLessEqual(len(igreply.gift_text("k", EP, {"word": "A", "gift": "text", "message": msg}).encode()), igreply.DM_BYTES)

    def test_a_gift_that_exits_doesnt_stop_the_replies(self):
        self.save({**EP, "cta": {**EP["cta"], "gift": "gif"}})
        with mock.patch.object(igreply, "make_gif", side_effect=SystemExit("no ffmpeg")):
            self.assertEqual(self.run_once()["replied"], 2)

    def test_a_file_that_cant_be_saved_doesnt_stop_the_dm(self):
        with mock.patch.object(igreply, "save_message", side_effect=PermissionError):
            self.run_once()
        self.assertEqual(self.dms, [D.LEAD + GOOD] * 2)


class Words(unittest.TestCase):
    def ask(self, *answers, **ep):
        with mock.patch("llm.chat_json", side_effect=list(answers)) as m:
            return D.write({**EP, **ep}, "k", log=lambda *_: None), m

    def test_bad_answers(self):
        for bad in (["not", "a", "dict"], {}, {"secrets": "text"}, {"secrets": [None, 5, {}]}, {"secrets": ["I lied."]},
                    {"secrets": [GOOD + " See https://x.com"]}, {"secrets": [GOOD + " [laughs]"]},
                    {"secrets": ["I read a study about lanterns, and 80% of them are owls. I put it on my wall."]},
                    {"secrets": [GOOD + " I'll tell you more in the next video."]}, {"secrets": [GOOD + " Then I sold my iPhone."]},
                    {"secrets": [GOOD + " Heil Hitler."]}, {"secrets": [GOOD + " I sent him nudes."]}, {"secrets": [GOOD * 4]},
                    {"secrets": ["The owl took the lantern. " + GOOD]}):
            with self.subTest(str(bad)[:60]):
                self.assertEqual(self.ask(bad, bad)[0], D.LEAD + D.fallback("k"))
                self.assertEqual(self.ask(bad, {"secrets": [GOOD]})[0], D.LEAD + GOOD)      # a second try
        self.assertEqual(self.ask({"secrets": ["I lied.", '"' + GOOD.replace("hid", "*hid*")[:-1] + ', nya!"']}, {})[0], D.LEAD + GOOD[:-1] + "!")

    def test_what_never_goes_into_a_strangers_inbox(self):
        for bad in ("My parents are helping me choose a colour for my bedroom. I told them the lantern picked it.",
                    "I took the lantern to school and my teacher kept it. Now I read in the dark.",
                    "I hid the lantern so I wouldn't have to clean my room. Now the owl lives in it.",
                    "I stole that lantern when I was little. Now it follows me home.",
                    "I kept my dead uncle's ashes in the lantern. Now it smells of him.",
                    "I took two pills for the lantern headache. Now I see four lanterns.",
                    "I got the lantern from lantern-shop.store. Now I own nine of them.",
                    "I got the lantern on t.me/lanterns and I regret it. Now I own nine of them.",
                    "I hid the lantern, so visit my website to find it. Now the owl does too.",
                    "I hid the lantern and you should buy one as well. The owl gets a share.",
                    "I hid the lantern. DM me and use the code LANTERN for a discount.",
                    "I hid the lantern at lanterns\uff0ecom because the owl asked. Now it glows there.",
                    "I hid the lantern\u200b under my bed again. Now the owl wants a key to my room.",
                    "I hid the lantern and it got into my hair. Now I glow a little at night."):
            with self.subTest(bad):
                self.assertEqual(self.ask({"secrets": [bad]}, {})[0], D.LEAD + D.fallback("k"))
        for good in ("I hid the lantern on Tuesday and forgot where. Now the owl has to walk me home.",):
            self.assertEqual(self.ask({"secrets": [good]})[0], D.LEAD + good)

    def test_a_real_persons_video_gets_a_built_in_one(self):
        for title, script in (("What's Inside the Mind of Toby Fox?", "The answer isn't me, but a ghost named Toby Fox himself."),
                              ("How Can Paul Twist So Far?", "He turns his whole back."),
                              ("Who drew the big eyes?", "It started with Osamu Tezuka, long ago."),
                              ("Who drew the big eyes?", "Osamu Tezuka did it first."),
                              ("Who scores the most?", "I watched Kylian Mbapp\u00e9 all night."),
                              ("Who scores the most?", "I asked Emma Watson about it."),
                              ("Who scores the most?", "I asked Dr. Panksepp about it."),
                              ("Who sings it?", "Everybody knows it is beyonc\u00e9 again."),
                              ("Would you ask Taylor Swift out?", "Rosie: I would.")):
            with self.subTest(title + " " + script):
                text, m = self.ask({"secrets": [GOOD]}, title=title, script=script)
                self.assertEqual((text, m.call_count), (D.LEAD + D.fallback("k"), 0))

    def test_the_videos_own_people_still_get_one(self):
        for title, script, more in (("Who took the lantern?", "Emma Frost: Not me!\nI asked Emma Frost twice.", {}),
                                    ("Who took the lantern?", "I asked Beach Dude about it.", {"cast": {"beach_dude": {"type": "person"}}}),
                                    ("What Happens If You Lose A Lantern?", "Will it come back? Mark my words.", {}),
                                    ("Who took the lantern?", "I built the Lantern-Finder and it beeped on Tuesday.", {})):
            with self.subTest(script):
                self.assertEqual(self.ask({"secrets": [GOOD]}, title=title, script=script, **more)[0], D.LEAD + GOOD)

    def test_nobody_unknown_is_meant_by_he(self):
        his = "I wanted to know what he was thinking, so I hid his lantern. Now I can't look at it."
        self.assertEqual(self.ask({"secrets": [his]}, {}, script="There's a theory from Panksepp about lanterns.")[0], D.LEAD + D.fallback("k"))
        self.assertEqual(self.ask({"secrets": [his]}, script="The owl has a lantern.")[0], D.LEAD + his)

    def test_a_slow_ai_isnt_asked_twice(self):
        clock = iter([0, 1, D.LIMIT + 5])
        with mock.patch.object(D.time, "monotonic", side_effect=lambda: next(clock)):
            text, m = self.ask(ValueError("slow and broken"), {"secrets": [GOOD]})
        self.assertEqual((text, m.call_count), (D.LEAD + D.fallback("k"), 1))

    def test_a_busy_ai_is_asked_once_more_a_missing_one_not(self):
        for wrong in (ValueError("bad json"), HTTPError("u", 500, "busy", {}, None)):
            self.assertEqual(self.ask(wrong, {"secrets": [GOOD]})[0], D.LEAD + GOOD)
        text, m = self.ask(TimeoutError(), {"secrets": [GOOD]})
        self.assertEqual((text, m.call_count), (D.LEAD + D.fallback("k"), 1))

    def test_a_fact_video_stays_true(self):
        bad = "I made that whole lantern history up because the page was too long. Now the owl quotes me."
        for facts in ({"template": "quick_facts"}, {"source": {"url": "", "title": "", "text": "Lanterns are old."}}, {"source": True}):
            self.assertEqual(self.ask({"secrets": [bad]}, {}, **facts)[0], D.LEAD + D.fallback("k"))
        self.assertEqual(self.ask({"secrets": [bad]}, {})[0], D.LEAD + bad)
        bad = "I only wanted to know it because of Alexander Williamson. Now I sleep next to a lantern."      # maybe a real person
        for text in ("Bj\u00f6rk's lantern gave me the idea, so I built my own. Now it hums at night.",
                     "Mozart kept a lantern, so I got myself one too. Now it hums at night."):
            script = "Mozart had a lantern.\nEven Mozart was scared of it."
            self.assertEqual(self.ask({"secrets": [text]}, {}, template="quick_facts", script=script)[0], D.LEAD + D.fallback("k"), text)
        for kind in ("quick_facts", "mini_story"):
            self.assertEqual(self.ask({"secrets": [bad]}, {}, template=kind)[0], D.LEAD + D.fallback("k"))
        said = "I asked the question because the Owl dared me to. Now I owe the Owl a lantern and breakfast."
        self.assertEqual(self.ask({"secrets": [said]}, template="quick_facts")[0], D.LEAD + said)

    def test_what_the_ai_reads(self):
        got = self.ask({"secrets": [GOOD]})[1].call_args.args
        self.assertIn("Owl: Not me!", got[3])
        self.assertNotIn("[happy]", got[3])
        self.assertNotIn("Comment LANTERN", got[3])
        with mock.patch.dict(catalog.LANGUAGES, {"xx": {"name": "Martian"}}):
            text, m = self.ask({"secrets": [GOOD.replace("I ", "Aš ").replace(" my ", " mano ")]}, language="xx")
        self.assertIn("Write it in Martian", m.call_args.args[2])
        self.assertTrue(text.startswith("🤫 Aš hid"))

    def test_the_built_in_ones(self):
        self.assertGreaterEqual(len(D.SECRETS), 20)
        self.assertEqual(len(set(D.SECRETS)), len(D.SECRETS))
        for s in D.SECRETS:
            self.assertEqual(D.problem(s, english=False), "", s)
        self.assertGreater(len({D.fallback(f"video_{n}") for n in range(200)}), 15)


class NoRender(unittest.TestCase):
    def test_the_message_is_no_reason_to_render(self):
        new = copy.deepcopy(EP)
        new["cta"].update(message=GOOD, ai=True)
        self.assertEqual(run_episode.picture_data(EP), {k: v for k, v in EP.items() if k != "script"})    # as before the secrets
        self.assertEqual(run_episode.picture_data(new), run_episode.picture_data(EP))
        new["cta"]["word"] = "OWL"
        self.assertNotEqual(run_episode.picture_data(new), run_episode.picture_data(EP))

    @unittest.skipUnless(NODE, "no node")
    def test_the_editor_knows_it_too(self):
        new = copy.deepcopy(EP)
        new["cta"].update(message=GOOD, ai=True)
        self.assertTrue(js("return vtPicture($v.a) === vtPicture($v.b)", a=EP, b=new))

    @unittest.skipUnless(NODE, "no node")
    def test_a_new_script_drops_the_studios_secret_never_your_own_words(self):
        got = js("""globalThis.$ = () => null;
            const run = (cta) => { const ep = { cta }; ctaForget(ep); return ep.cta; };
            return [run({ word: "A", gift: "text", message: "x", ai: true }), run({ word: "A", gift: "text", message: "mine" }), run(undefined) ?? null];""")
        self.assertEqual(got, [{"word": "A", "gift": "text", "message": ""}, {"word": "A", "gift": "text", "message": "mine"}, None])

    @unittest.skipUnless(NODE, "no node")
    def test_an_answer_that_comes_too_late_changes_nothing(self):
        run = """const box = { value: "" }; globalThis.$ = () => box;
            const ep = { title: "T", script: "S", cta: { word: "A", gift: "text", message: "" } };
            globalThis.api = () => ({ then: (ok) => { %s; ok({ message: "secret" }); } });
            const p = ctaSecret(ep); let out; p.then(() => { console.log(JSON.stringify(ep.cta)); process.exit(0); }); return undefined;"""
        for meanwhile, want in (("", {"message": "secret", "ai": True}), ("box.value = 'typing'", {"message": ""}), ("ep.script = 'other'", {"message": ""}),
                                ("ep.cta.gift = 'gif'", {"message": "", "gift": "gif"}), ("ep.cta.message = 'mine'", {"message": "mine"})):
            with self.subTest(meanwhile):
                files = "\n".join((ROOT / "web" / "js" / f).read_text(encoding="utf-8") for f in ("create.js",))
                r = subprocess.run([NODE, "-"], input=files + "\n(() => {" + run % meanwhile + "})()", capture_output=True, text=True, encoding="utf-8")
                self.assertEqual(json.loads(r.stdout or "null"), {"word": "A", "gift": "text", **want}, r.stderr[-800:])

    def test_a_secret_written_while_the_editor_is_open(self):
        disk = copy.deepcopy(EP)
        disk["cta"].update(message=GOOD, ai=True)
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "v.json"

            def save(cta):
                p.write_text(json.dumps(disk), encoding="utf-8")
                ep = {**copy.deepcopy(EP), "title": "Edited", "cta": cta}
                if cta is None:
                    ep.pop("cta")
                r = episode_edit.apply(p, {"episode": ep, "base": copy.deepcopy(EP)})
                return r["base"], json.loads(p.read_text(encoding="utf-8"))
            known, got = save(dict(EP["cta"]))
            self.assertEqual((got["cta"]["message"], got["title"], known["cta"]["message"]), (GOOD, "Edited", ""))
            self.assertTrue(got["cta"]["ai"])
            p.write_text(json.dumps(disk), encoding="utf-8")                        # a new script here: not the old one's secret
            episode_edit.apply(p, {"episode": {**copy.deepcopy(EP), "script": "Another story."}, "base": copy.deepcopy(EP)})
            self.assertEqual(json.loads(p.read_text(encoding="utf-8"))["cta"]["message"], "")
            known, _ = save(dict(EP["cta"]))
            again = episode_edit.apply(p, {"episode": copy.deepcopy(known), "base": known})                 # that page saves once more
            self.assertEqual((json.loads(p.read_text(encoding="utf-8"))["cta"]["message"], again["ok"]), (GOOD, True))
            self.assertNotIn("cta", save(None)[1])                                  # the keyword was taken off
            self.assertEqual(save({**EP["cta"], "gift": "gif"})[1]["cta"]["message"], "")
            for cta, title, same in (({**EP["cta"], "message": "Mine"}, EP["title"], True), (EP["cta"], "Edited", False)):
                p.write_text(json.dumps(EP), encoding="utf-8")
                os.utime(p, (1_700_000_000, 1_700_000_000))
                episode_edit.apply(p, {"episode": {**copy.deepcopy(EP), "title": title, "cta": dict(cta)}, "base": copy.deepcopy(EP)})
                self.assertEqual(p.stat().st_mtime == 1_700_000_000, same)            # (videos_web.timeline: stale)
            with self.assertRaises(episode_edit.Changed):                           # both wrote one: the page asks
                save({**EP["cta"], "message": "My own"})


if __name__ == "__main__":
    unittest.main()
