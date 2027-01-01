"""The Skits page: its API (web/skits_web.py) over a real local server, no job is started; and what the page says (web/js/skits.js,
in Node). python -m unittest discover tests"""
import http.client
import json
import re
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "web"), str(ROOT / "pipeline"), str(ROOT / "tests")]
import llm  # noqa: E402
import persona  # noqa: E402
import server  # noqa: E402
import skits_web as W  # noqa: E402
import test_pages_js as P  # noqa: E402

STORY = json.loads((ROOT / "tests" / "data" / "skits" / "the_hole.json").read_text(encoding="utf-8"))
KEY = "skit_260101_120000"


class Api(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root, self.up, self.missing, self.logged = Path(tmp.name), True, {}, []
        (self.root / "output").mkdir()

        def player(id, cfg, outfits=None):
            if id in self.missing or id not in "one two":
                raise SystemExit(self.missing.get(id, "There is no such character."))
            return {"id": id, "name": id.title()}
        S = server.S
        for target, name, value in ((server, "ROOT", self.root), (server, "OUTPUT", self.root / "output"), (server, "JOBS", {}), (server, "JOB_ORDER", []),
                                    (server, "submit", lambda job: server.JOBS.setdefault(job.id, job)),      # (its workers would start it)
                                    (server, "current_pin", lambda: ""), (server.logs, "request", lambda *a: self.logged.append(a)),
                                    (server.logs, "event", lambda *a: self.logged.append(a)), (server.logs, "error", lambda *a: self.logged.append(a)),
                                    (S, "load_settings", lambda: {"active_character": "one"}), (S, "character_ids", lambda: ["one", "two"]),
                                    (S, "load_character", lambda id: {"id": id, "name": id.title()}), (W.skit, "player", player),
                                    (W.skit, "tools", lambda: None), (persona, "FILE", self.root / "relationships.json"), (llm, "writer_up", lambda: self.up)):
            p = mock.patch.object(target, name, value)
            p.start()
            self.addCleanup(p.stop)
        srv = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        self.port = srv.server_address[1]
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)

    def ask(self, method, path="", body=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        self.addCleanup(c.close)
        c.request(method, "/api/skits" + path, None if body is None else json.dumps(body), {"Content-Type": "application/json"})
        r = c.getresponse()
        return r.status, json.loads(r.read())

    def story(self, key=KEY, **more):
        file = self.root / "skits" / f"{key}.json"
        if more:
            server.S.write_json(file, {**STORY, "characters": ["one", "two"], "idea": "a hole", "read": True, **more})
        return json.loads(file.read_text(encoding="utf-8"))

    def test_the_button_starts_one_job_that_does_it_all(self):
        status, got = self.ask("POST", "", {"idea": "my secret  hole", "with": "two", "read": False})
        self.assertEqual(status, 200)
        job, story = server.JOBS[got["job"]["id"]], self.story(got["key"])
        self.assertEqual((job.kind, server.lane_of(job), job.cmd[-3:]), ("skit", "render", ["make", "--key", got["key"]]))
        self.assertEqual((story["idea"], story["characters"], "scenes" in story), ("my secret hole", ["one", "two"], False))
        self.assertGreater(story["seed"], 0)
        self.assertNotIn("secret", repr(self.logged) + job.title + repr(job.cmd))
        card = self.ask("GET")[1]["skits"][0]
        self.assertEqual((card["key"], card["written"], card["job"]["status"]), (got["key"], False, "queued"))

    def test_what_they_are_to_each_other_is_looked_up_and_stays_in_the_story(self):
        keys = []
        for who, bond in ((None, ("", False)), ("two", ("secret wives", True)), ("one", ("exes", False)), ("one", ("siblings", True))):
            if who:
                persona.set_bonds(who, {"one" if who == "two" else "two": {"is": bond[0], "kiss": bond[1]}})
            got = self.ask("POST", "", {"idea": "", "with": "two", "couple": True})[1]         # (an older page can't say it)
            keys.append(got["key"])
            self.assertNotIn(bond[0] or "wives", repr(self.logged) + repr(server.JOBS[got["job"]["id"]].cmd) + got["job"]["title"])
            server.JOBS.clear()
        self.assertEqual([(self.story(k)["relation"], self.story(k)["couple"]) for k in keys], [("", False), ("secret wives", True), ("exes", False), ("siblings", False)])
        self.assertEqual([c["bond"] for c in self.ask("GET")[1]["characters"]], [None, {"is": "siblings", "kiss": False}])
        self.story(couple=True)                                      # one from before
        self.ask("POST", f"/{KEY}/make", {"pictures": True})
        self.assertEqual((self.story()["couple"], "relation" in self.story()), (True, False))

    def test_a_kiss_is_told_to_who_reads_the_story(self):
        scenes = [*STORY["scenes"], {**STORY["scenes"][0], "lines": [], "things": [], "touch": {"do": "cheek_kiss", "by": "b"}}]
        self.story(seed=3, couple=True, scenes=scenes)
        d = self.ask("GET", f"/{KEY}")[1]
        self.assertEqual([s["touch"] for s in d["scenes"]], [*[""] * len(STORY["scenes"]), "Two kisses One on the cheek"])

    def test_that_they_text_goes_from_the_box_to_the_list(self):
        for box in (True, False):
            key = self.ask("POST", "", {"idea": "", "with": "two", "texts": box})[1]["key"]
            self.assertIs(self.story(key)["texts"], box)
            self.assertIs(self.ask("GET")[1]["skits"][0]["texts"], box)
            server.JOBS.clear()

    def test_a_request_cant_pass_as_auto_make(self):
        got = self.ask("POST", "", {"idea": "", "with": "two", "auto": True, "touch": "kiss"})[1]
        self.assertFalse({"auto", "touch"} & set(self.story(got["key"])))
        self.assertNotIn("auto", server.JOBS[got["job"]["id"]].result)

    def test_reading_first_only_writes(self):
        got = self.ask("POST", "", {"idea": "", "with": "two", "read": True})[1]
        job = server.JOBS[got["job"]["id"]]
        self.assertEqual((job.kind, server.lane_of(job), job.cmd[-3]), ("skit_write", "other", "write"))
        self.story(got["key"], seed=3)
        self.assertIn("being made", self.ask("POST", f"/{got['key']}/make", {})[1]["error"])
        job.status = "done"
        again = self.ask("POST", f"/{got['key']}/make", {})[1]
        self.assertEqual(again["job"]["kind"], "skit")

    def test_what_is_missing_is_said_and_nothing_is_written(self):
        self.up = False
        self.assertIn("No AI", self.ask("POST", "", {"idea": "", "with": "two"})[1]["error"])
        self.missing["two"] = "Two has no VRM."
        self.assertEqual(self.ask("POST", "", {"idea": "", "with": "two"}), (400, {"error": "Two has no VRM."}))
        self.assertEqual([c["why"] for c in self.ask("GET")[1]["characters"]], ["", "Two has no VRM."])
        self.assertEqual(self.ask("POST", "", {"idea": ""})[0], 400)
        self.assertFalse((self.root / "skits").exists() or server.JOBS)

    def test_a_new_skit_needs_two_different_ones(self):
        for other, says in (("", "Pick the second"), ("one", "two characters")):
            status, got = self.ask("POST", "", {"idea": "", "with": other})
            self.assertEqual(status, 400)
            self.assertIn(says, got["error"])
        self.assertFalse((self.root / "skits").exists() or server.JOBS)

    def test_a_story_with_one_character(self):
        scenes = [{**s, "b": None, "a": s["a"] or s["b"]} for s in STORY["scenes"]]
        scenes[0]["lines"] = [{"who": "b", "say": "That is {b}'s cup."}, {"who": "b", "say": "Hello, {b}!"}]                  # (written by hand, not looked at yet)
        self.story(seed=3, characters=["two"], scenes=scenes)
        card = self.ask("GET")[1]["skits"][0]
        self.assertEqual((card["second"], card["written"]), ("", True))
        d = self.ask("GET", f"/{KEY}")[1]
        self.assertEqual({x["name"] for s in d["scenes"] for x in s["lines"]}, {"Two"})
        self.assertEqual([x["say"] for x in d["scenes"][0]["lines"]], ["Hello!"])          # (as it is filmed)
        lines = [[x["say"] for x in s["lines"]] for s in d["scenes"]]
        lines[0][0] = "My own words."
        status, got = self.ask("PUT", f"/{KEY}", {"title": "Mine", "lines": lines})
        self.assertEqual((status, got["scenes"][0]["lines"]), (200, [{"name": "Two", "say": "My own words."}]))
        self.assertFalse([s for s in self.story()["scenes"] if s["b"]])
        self.assertEqual(self.ask("POST", f"/{KEY}/make", {"pictures": True})[0], 200)

    def test_other_pictures_are_the_same_story(self):
        self.story(seed=3)
        self.up = False                                 # (a written story needs no AI)
        self.assertEqual(self.ask("POST", f"/{KEY}/make", {"pictures": True})[0], 200)
        new = self.story()
        self.assertNotEqual(new.pop("seed"), 3)
        self.assertEqual(new["scenes"], STORY["scenes"])

    def test_the_users_words_stay(self):
        self.story(seed=3, weak=True, why="flat")
        d = self.ask("GET", f"/{KEY}")[1]
        lines = [[x["say"] for x in s["lines"]] for s in d["scenes"]]
        long = "Well, this is my very own line and it is a good deal longer than nine words!"
        lines[0][0], lines[0][1] = long, ""
        status, got = self.ask("PUT", f"/{KEY}", {"title": "Mine", "lines": lines})
        new = self.story()
        self.assertEqual((status, got["title"], got["scenes"][0]["lines"][0]["say"], len(got["scenes"][0]["lines"])), (200, "Mine", long, 1))
        self.assertEqual((new["typed"], new["weak"], new["idea"]), (True, False, "a hole"))
        self.assertEqual([[t["name"] for t in s["things"]] for s in new["scenes"]], [[t["name"] for t in s["things"]] for s in STORY["scenes"]])
        self.assertIn("Reload", self.ask("PUT", f"/{KEY}", {"title": "x", "lines": [["a"]]})[1]["error"])
        self.ask("POST", f"/{KEY}/make", {})
        self.assertIn("being made", self.ask("PUT", f"/{KEY}", {"title": "x", "lines": []})[1]["error"])
        self.assertIn("being made", self.ask("DELETE", f"/{KEY}")[1]["error"])

    def test_removed_is_in_the_trash(self):
        self.story(seed=3)
        self.assertEqual(self.ask("DELETE", f"/{KEY}")[0], 200)
        self.assertEqual(len(list((self.root / "skits" / ".trash").glob("*.json"))), 1)
        self.assertEqual(self.ask("GET", f"/{KEY}")[0], 404)

    def test_the_built_in_story_and_a_foreign_name_are_no_trouble(self):
        server.S.write_json(self.root / "skits" / "skit_cake_heist_1.json", {"title": "Cake", "shape": "cake_heist", "characters": ["one", "two"], "shots": []})
        self.assertEqual([(c["title"], c["written"]) for c in self.ask("GET")[1]["skits"]], [("Cake", False)])
        self.assertIn("command", self.ask("POST", "/skit_cake_heist_1/make", {})[1]["error"])
        self.assertEqual(self.ask("GET", "/..%2Fconfig")[0], 404)


@unittest.skipUnless(P.NODE, "needs Node")
class Page(unittest.TestCase):
    CHARS = '[{ id: "one", name: "One", why: "" }, { id: "two", name: "<Two>", why: "", played: true }]'

    def js(self, code):
        return P.js(f'SK.d = {{ main: "one", note: "", characters: {self.CHARS}, skits: [] }}; {code}', "skits.js")

    def test_each_missing_part_has_its_message(self):
        for change, says in (("", ""), ('SK.d.note = "no voice maker";', "no voice maker"), ("SK.d.characters.pop();", "needs two"),
                             ('SK.d.characters[1].why = "no VRM";', "None of your"), ('SK.d.characters[0].why = "no model";', "no model")):
            got = self.js(change + "return [skMissing(), skFormHtml()];")
            self.assertIn(says, got[0])
            self.assertEqual('id="sk-make" disabled' in got[1], bool(says))
        self.assertIn("&lt;Two&gt;", got[1])

    def test_what_the_two_are_and_what_they_do(self):
        got = self.js("""const out = []; for (const bond of [null, { is: "wives", kiss: true }, { is: "<exes>", kiss: false }, { is: "", kiss: true }]) { SK.d.characters[1].bond = bond; out.push(skFormHtml()); }
          return out;""")
        self.assertEqual([re.search(r'class="sk-bond">(.*?) <a href="#characters"', x)[1] for x in got], ["Friends", "Wives · they may kiss", "&lt;exes&gt;", "They may kiss"])
        self.assertNotIn("couple", got[0])
        scene = {"where": "garden, day", "things": "", "lines": []}
        html = self.js(f"return skStoryHtml({json.dumps({'title': 'T', 'scenes': [{**scene, 'touch': 'They <hug>'}, {**scene, 'touch': ''}]})});")
        self.assertIn(">They &lt;hug&gt;.<", html)
        self.assertEqual(html.count("Nobody says anything."), 1)

    def test_the_box_for_texting(self):
        got = self.js("""const html = [skFormHtml()]; SK.texts = true; html.push(skFormHtml());
          return html;""")
        self.assertEqual([re.search(r'id="sk-texts" ?(checked)?', x)[1] for x in got], [None, "checked"])

    def test_the_row_offers_what_can_be_done(self):
        def row(**s):
            html = self.js(f"return skRow({json.dumps({'key': KEY, 'title': 'T', 'idea': '', 'second': 'two', 'written': True, 'video': None, 'job': None, **s})});")
            return set(re.findall(r"data-sk(read|make|pictures|new|videos|del)\b", html)), html
        self.assertEqual(row()[0], {"read", "make", "new", "del"})
        self.assertEqual(row(video="/media/x.mp4")[0], {"pictures", "new", "videos", "del"})
        self.assertEqual(row(written=False, title="")[0], {"make", "del"})
        self.assertEqual(row(job={"status": "running"})[0], set())
        failed = row(written=False, title="", job={"status": "failed", "last": "No AI <here>"})
        self.assertIn("No AI &lt;here&gt;", failed[1])
        self.assertIn("The AI wasn't happy with this story: flat end", row(weak=True, why="flat end")[1])
        self.assertIn("This story may be weak: flat end", row(weak=True, why="flat end", second="")[1])


if __name__ == "__main__":
    unittest.main()
