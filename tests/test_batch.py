"""Batch from Ideas (pipeline/batch.py) with the studio's API faked.  python -m unittest discover tests"""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web"))
import batch  # noqa: E402
import method  # noqa: E402

# tests never read your "Good method video" approvals (output/method_ok.json): a file that isn't there
_NO_OK = mock.patch.object(method, "OK_FILE", Path(__file__).resolve().parent / "_none" / "method_ok.json")
_NO_TITLES = mock.patch.object(batch, "last_titles", return_value=[])        # nor your episodes: they decide what a title looks like


def setUpModule():
    _NO_OK.start(), _NO_TITLES.start()


def tearDownModule():
    _NO_OK.stop(), _NO_TITLES.stop()



class Batch(unittest.TestCase):
    def test_one_video_per_idea_and_a_failure_doesnt_stop_the_rest(self):
        calls = []

        def fake_call(base, method, path, body=None, timeout=0):
            calls.append((method, path, body))
            if path == "/api/ai/script":
                if body["title"].startswith("Why do volcanoes"):
                    raise OSError("the writer fell over")
                return {"script": "Hook line here.", "set": "cafe"}
            if path == "/api/autodirect":
                return {"set": "cafe", "start": "front", "shots": [{"line": "Hook line here."}],
                        "cast": {"mom": {"looks": "mom"}}}
            return {"id": "job1"}

        ideas = [{"id": "a", "topic": "volcanoes", "template": "quick_facts", "titles": ["Why do volcanoes erupt?"]},
                 {"id": "b", "topic": "moon", "template": "top_five", "titles": ["What are the 5 oddest moons?"]}]
        with tempfile.TemporaryDirectory() as tmp:
            spec = Path(tmp) / "spec.json"
            spec.write_text(json.dumps({"base": "http://x", "ideas": ideas, "regulars": ["mom"]}), encoding="utf-8")
            with mock.patch.object(batch, "call", fake_call), mock.patch.object(batch, "report", lambda *a: None):
                batch.main(spec)
        puts = [c for c in calls if c[0] == "PUT"]
        self.assertEqual(len(puts), 1)                               # the moon video, though volcanoes failed
        ep = puts[0][2]
        self.assertEqual((ep["idea"], ep["template"], ep["title"]), ("b", "top_five", "What are the 5 oddest moons?"))
        self.assertEqual(ep["cast"]["mom"]["actor"], "mom")          # a regular is played by their own actor
        self.assertEqual(sum(1 for c in calls if c[1] == "/api/render"), 1)


class Variation(unittest.TestCase):
    def test_part_2_is_marked_and_has_no_idea(self):
        calls = []

        def fake_call(base, method, path, body=None, timeout=0):
            calls.append((method, path, body))
            if path == "/api/ai/script":
                return {"script": "A new twist.", "set": "cafe"}
            if path == "/api/autodirect":
                return {"set": "cafe", "start": "front", "shots": [{"line": "A new twist."}]}
            return {"id": "job1"}

        spec = {"base": "http://x", "note": "This is PART 2", "variation_of": {"id": "ep1", "title": "T", "mode": "part2"},
                "ideas": [{"id": None, "topic": "T", "template": "what_if", "titles": ["T, part 2?"]}]}
        with tempfile.TemporaryDirectory() as tmp:
            sp = Path(tmp) / "spec.json"
            sp.write_text(json.dumps(spec), encoding="utf-8")
            with mock.patch.object(batch, "call", fake_call), mock.patch.object(batch, "report", lambda *a: None):
                batch.main(sp)
        ep = next(c[2] for c in calls if c[0] == "PUT")
        self.assertEqual(ep["variation_of"]["id"], "ep1")
        self.assertNotIn("idea", ep)
        self.assertNotIn("batch", ep)
        self.assertIn("PART 2", next(c[2] for c in calls if c[1] == "/api/ai/script")["extra"])


PAGE = {"url": "https://a.org/x", "title": "Octopuses", "text": "An octopus has 3 hearts."}
WIKI = {"url": "https://en.wikipedia.org/wiki/Octopus", "title": "Octopus", "text": "An octopus has 3 hearts."}
TITLE = "Why do octopuses need so many hearts?"


class Sources(unittest.TestCase):
    """What a video made without the user is written from."""

    def make(self, idea=(), page=PAGE, wrote="sent", script="Octopuses have many hearts.", claims=(), on=True, **spec):
        """-> (the saved episode, every call, what was printed). wrote: the source the writer says it used."""
        calls, said = [], []
        self.checked, self.fixed = [], []

        def call(base, method, path, body=None, timeout=0):
            calls.append((path, body))
            if path == "/api/ai/source":
                if isinstance(page, Exception):
                    raise page
                return page
            if path == "/api/ai/script":
                return {"script": script, "set": "cafe", "source": body["source"] if wrote == "sent" else wrote}
            if path == "/api/autodirect":
                return {"set": "cafe", "start": "front", "shots": [{"line": body["script"]}]}
            return {"id": "job1"}

        def check(ep, build):
            self.checked.append(ep)
            return {"claims": list(claims)}

        def fix(script, res, o, model, ep=None):
            self.fixed.append(ep)
            return script, 0
        item = {"id": "a", "topic": "octopuses", "template": "what_if", "titles": [TITLE], "source": "nasa", "url": "https://a.org/x", **dict(idea)}
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "spec.json"
            f.write_text(json.dumps({"base": "http://x", "ideas": [item], **spec}), encoding="utf-8")
            cfg = {"ollama": {"url": "u", "model": "m"}, "active_character": "c", "facts": {"check": on}, "captions": {}}
            with mock.patch.object(batch, "call", call), mock.patch.object(batch, "report"), \
                    mock.patch.object(batch.S, "load_settings", return_value=cfg), mock.patch.object(batch.S, "load_character", return_value={}), \
                    mock.patch.object(batch.FC, "check_episode", check), mock.patch.object(batch.FC, "fix_lines", fix), \
                    mock.patch("builtins.print", lambda *a, **k: said.append(" ".join(map(str, a)))):
                batch.main(f)
        return next((b for p, b in calls if p.startswith("/api/episodes/")), None), calls, said

    def test_a_line_no_page_backs_is_directed_again_as_a_guess(self):
        with mock.patch.object(batch.FC, "guess_lines", lambda script, *a: ("I bet " + script, 1)):
            ep, calls, _ = self.make()
        self.assertEqual((ep["script"], sum(p == "/api/autodirect" for p, _ in calls)), ("I bet Octopuses have many hearts.", 2))

    def test_an_ideas_own_page(self):
        for src in batch.IDEA_PAGES:
            ep, calls, _ = self.make({"source": src}, page={**PAGE, "cut": True})       # (only what a source is gets saved)
            self.assertEqual([b for p, b in calls if p == "/api/ai/source"], [{"given": "https://a.org/x"}])
            self.assertEqual(ep["source"], {**PAGE, "idea": True})                    # as the editor marks one

    def test_a_made_up_kind_only_has_a_source_the_user_gave(self):
        mine = {"url": "", "title": "", "text": "An octopus has 3 hearts."}
        for kind in ("fake_lore", "pov"):
            ep, calls, _ = self.make({"template": kind})
            self.assertNotIn("/api/ai/source", [p for p, _ in calls])
            self.assertNotIn("source", ep)
            for found in ({**WIKI, "how": "found"}, {**PAGE, "idea": True}):
                self.assertNotIn("source", self.make({"template": kind, "given": found})[0])
            for given in (mine, PAGE):
                self.assertEqual(self.make({"template": kind, "given": given})[0]["source"], given)

    def test_wikipedia_in_another_language(self):
        for url in ("https://lt.wikipedia.org/wiki/X", "http://LT.wikipedia.org", "https://lt.m.wikipedia.org/wiki/X", "https://wikipedia.org/wiki/X"):
            for src in ("wikipedia", "hackernews"):
                ep, calls, _ = self.make({"source": src, "url": url})
                self.assertNotIn("/api/ai/source", [p for p, _ in calls], url)
                self.assertNotIn("source", ep)
        for url in ("https://en.wikipedia.org/wiki/X", "https://notwikipedia.org/x", "https://a.org/lt.wikipedia.org"):
            self.assertIn("source", self.make({"url": url})[0], url)

    def test_other_links_never_go_out(self):
        for idea in ([{"source": s} for s in ("news", "reddit", "youtube", "bluesky", "mine", None)] + [{"url": None}, {"url": ""}]):
            ep, calls, _ = self.make(idea)
            self.assertNotIn("/api/ai/source", [p for p, _ in calls], idea)
            self.assertNotIn("https://a.org/x", json.dumps(calls), idea)
            self.assertNotIn("source", ep)

    def test_a_page_that_cant_be_read(self):
        for page in ({"error": "Paste the text instead."}, OSError("down")):
            ep, calls, said = self.make(page=page)
            self.assertIsNone(next(b for p, b in calls if p == "/api/ai/script")["source"])
            self.assertNotIn("source", ep)
            self.assertEqual(len([x for x in said if "couldn't be read" in x]), 1)

    def test_the_source_that_was_really_used_is_saved(self):
        self.assertEqual(self.make({"source": "reddit"}, wrote=WIKI)[0]["source"], {**WIKI, "how": "found"})
        self.assertNotIn("source", self.make(wrote=None)[0])
        mine = {"url": "", "title": "", "text": "An octopus has 3 hearts."}
        part2 = {"variation_of": {"id": "e", "title": "t", "mode": "part2"}}
        ep, calls, _ = self.make({"source": None, "url": None, "given": {**mine, "idea": True}}, **part2)
        self.assertEqual(ep["source"], {**mine, "idea": True})                        # the user's: as it says about itself
        self.assertNotIn("/api/ai/source", [p for p, _ in calls])
        self.assertEqual(self.make({"given": {**WIKI, "how": "found"}}, **part2)[0]["source"], {**WIKI, "how": "found"})
        self.assertEqual(self.make({"given": mine}, wrote=WIKI, **part2)[0]["source"], {**WIKI, "how": "found"})

    def test_the_fact_check_gets_the_source(self):
        ep, _, _ = self.make()                                                        # a what-if: checked because of its source
        self.assertEqual(self.checked, [{"title": ep["title"], "shots": ep["shots"], "source": ep["source"]}])
        self.assertEqual(self.fixed, [{"title": ep["title"], "source": ep["source"]}])
        self.make({"url": None})
        self.make(on=False)
        self.assertEqual(self.checked, [])

    def test_a_new_title_brings_no_number_of_its_own(self):
        off = "Is the sofa on the moon today?"                                       # doesn't fit the script: a new title is asked for
        with mock.patch.object(batch.llm, "title_from_script", return_value="Why do octopuses have 9 hearts?"):
            self.assertEqual(self.make({"titles": [off]})[0]["title"], off)
            self.assertEqual(self.make({"titles": [off], "url": None})[0]["title"], "Why do octopuses have 9 hearts?")     # as before
        with mock.patch.object(batch.llm, "title_from_script", return_value="Why do octopuses have 3 hearts?"):
            self.assertEqual(self.make({"titles": [off]})[0]["title"], "Why do octopuses have 3 hearts?")
        with mock.patch.object(batch.llm, "generate_titles", return_value=["Do octopuses have 9 hearts?", TITLE]):
            self.assertEqual(self.make({"titles": []})[0]["title"], TITLE)
        with mock.patch.object(batch.llm, "generate_titles", side_effect=[[], ["Do octopuses have 9 hearts?", TITLE]]):
            self.assertEqual(self.make({"titles": []})[0]["title"], TITLE)            # the second round of titles too

    def test_an_ideas_own_number_is_no_premise(self):
        line = "Octopuses have 9 hearts!"
        for kind in ("quick_facts", "what_if"):
            for own in ({"topic": "octopuses with 9 hearts"}, {"angle": "nine hearts"}, {"angle": "Do octopuses have nine hearts?"}):
                for made, title in ((["Why do octopuses have 9 hearts?", TITLE], TITLE), (["Why do octopuses have 9 hearts?"], None)):
                    with mock.patch.object(batch.llm, "generate_titles", return_value=made), \
                            mock.patch.object(batch.llm, "title_from_script", return_value=""):
                        ep, calls, _ = self.make({"titles": [], "template": kind, **own}, script=line)
                    asked = next(b for p, b in calls if p == "/api/ai/script")
                    self.assertEqual(ep["title"], title or ep["title"])
                    for t in (asked["title"], ep["title"]):
                        self.assertEqual(batch.grounded.problems([t], PAGE["text"]), [], t)
                    # so the writer's own check finds the line
                    self.assertTrue(batch.grounded.problems([line], asked["source"]["text"], asked["title"]))
        with mock.patch.object(batch.llm, "generate_titles", return_value=[]):                  # without a source: as before
            self.assertEqual(self.make({"titles": [], "url": None, "angle": "Do octopuses have nine hearts?"})[0]["title"],
                             "Do octopuses have nine hearts?")

    def test_the_old_titles_number_stays_the_premise(self):
        script = ("Could anyone sleep for 100 hours?\nAn octopus tried it in the sink.\nI brought a blanket for 100 hours.\nIt snored all week.\n"
                  "Then somebody knocked on the door.\nIt turns out his name is Nacho!")
        ask = lambda new, script=script: (mock.patch.object(batch.llm, "title_from_script", return_value=new),  # noqa: E731
                                          mock.patch.object(batch.llm, "chat_json", side_effect=AssertionError("the script is finished")))
        for was, new in (("What if you slept 100 hours and met Nacho?", "What if you slept 100 hours?"),         # it told the ending
                         ("Is a sofa 100 today?", "What if an octopus had a blanket?")):                          # it didn't fit
            title, ai = ask(new)
            with title, ai:
                ep = self.make({"titles": [was]}, script=script)[0]
            self.assertEqual((ep["title"], ep["script"]), (new, script))

    def test_a_plain_title_brings_no_number_of_its_own(self):
        script = ("Do octopuses have 9 hearts?\nOr do they have 3 hearts?\nI brought a blanket along.\nIt snored all week.\n"
                  "Then somebody knocked on the door.\nIt turns out his name is Nacho!")
        with mock.patch.object(batch.llm, "title_from_script", return_value=""):
            self.assertEqual(self.make({"titles": ["Is Nacho an octopus?"]}, script=script)[0]["title"], "Or do they have 3 hearts?")

    def test_the_create_page_has_the_same_list(self):
        page = (Path(__file__).resolve().parent.parent / "web" / "js" / "create.js").read_text(encoding="utf-8")
        self.assertIn(f"{json.dumps(list(batch.IDEA_PAGES))}.includes(it.source)", page)


class Handed(unittest.TestCase):
    """An idea's link and a video's source reach batch.py."""

    def post(self, parts, body, ep=None, ideas=()):
        """-> (the batch's spec, the new episodes a remix wrote)"""
        import make_web
        with tempfile.TemporaryDirectory() as tmp:
            eps = Path(tmp) / "episodes"
            eps.mkdir()
            (eps / "ep1.json").write_text(json.dumps(ep or {}), encoding="utf-8")
            sv = mock.Mock(ROOT=Path(tmp), PIPE=Path(tmp), EPISODES=eps, SERVER_INFO={})
            sv.stamp.return_value = "20261217-120000"
            sv.episode_path.return_value = eps / "ep1.json"
            sv.queue_render.return_value.to_dict.return_value = {}
            h = mock.Mock(**{"body_json.return_value": body})
            with mock.patch.object(make_web, "SV", sv), mock.patch("ideas.load", return_value={"ideas": list(ideas)}):
                make_web.handle(h, "POST", parts)
            specs = [json.loads(f.read_text(encoding="utf-8")) for f in Path(tmp).glob("build/series/*.json")]
            return (specs or [None])[0], [json.loads(f.read_text(encoding="utf-8")) for f in eps.glob("ep1_rmx*.json")]

    def test_ideas_picked_on_the_page_and_by_auto_make(self):
        import weekly
        idea = {"id": "a", "topic": "octopuses", "template": "what_if", "titles": [TITLE], "source": "nasa", "url": "https://a.org/x"}
        for got in (self.post(["batch"], {"ideas": ["a"]}, ideas=[idea])[0]["ideas"][0], weekly.pick({"ideas": [idea]}, 1)[0]):
            self.assertEqual((got["source"], got["url"]), ("nasa", "https://a.org/x"))

    def test_a_part_2_and_another_kind_get_the_videos_source(self):
        ep = {"title": "T", "template": "what_if", "shots": [{"line": "Hi."}]}
        for mode in ("part2", "kind"):
            ask = lambda src: self.post(["variation"], {"episode": "ep1", "mode": mode, "template": "top_five"},  # noqa: E731
                                        {**ep, "source": src})[0]["ideas"][0]["given"]
            for src in (PAGE, {**PAGE, "idea": True}, {**WIKI, "how": "found"}):
                self.assertEqual(ask(src), src)
            self.assertEqual(ask({**PAGE, "how": "new"}), PAGE)        # the new script is written from it
            for src in (None, "x", {"url": "", "title": "", "text": "", "how": "old"}):
                self.assertIsNone(ask(src))

    def test_a_remix_keeps_the_source(self):
        ep = {"title": "T", "template": "what_if", "shots": [{"line": "Hi."}], "source": {**PAGE, "idea": True}}
        made = self.post(["remix"], {"episode": "ep1", "variants": [{"look_preset": "ps1"}]}, ep)[1]
        self.assertEqual([e["source"] for e in made], [ep["source"]])


if __name__ == "__main__":
    unittest.main()
