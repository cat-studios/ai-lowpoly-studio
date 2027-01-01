"""The local crew (pipeline/crew.py): the critic's own model, the texts before the prompts, the notes. No AI is asked."""
import contextlib
import copy
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "web"))
import animgen  # noqa: E402
import crew  # noqa: E402
import llm  # noqa: E402
import llm_writer  # noqa: E402
import method  # noqa: E402
import propgen  # noqa: E402
import settings as S  # noqa: E402
import story_editor as SE  # noqa: E402

A, B = ["One cat.", "Two cats.", "Three cats."], ["One dog.", "Two dogs.", "Three dogs."]


class Crew(unittest.TestCase):
    def setUp(self):
        self.cfg = copy.deepcopy(S.DEFAULTS)
        self.calls, self.dir = [], tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        for box in (crew._SAID, crew._MODELS, crew._FOUND, crew._FAR):
            box.clear()

        def answer(url, model, system, user, *a, **k):
            self.calls.append((model, system))
            return {"better": 2, "about": "x", "problem": "p", "ending": "e", "lines": [1, 1, 1], "jobs": []}
        for p in (mock.patch.object(S, "load_settings", lambda: self.cfg), mock.patch.object(llm, "chat_json", answer),
                  mock.patch.object(llm, "list_models", lambda url: [{"name": "judge:8b"}, {"name": "far:cloud"}, {"name": "alias:latest"}]),
                  mock.patch.object(llm, "_req", lambda url, path, body=None, timeout=0: {"remote_host": "x"} if "alias" in body["model"] or "cloud" in body["model"] else {}),
                  mock.patch.object(crew, "FILE", Path(self.dir.name) / "crew" / "notes.json")):
            p.start()
            self.addCleanup(p.stop)

    def judge(self):
        """Every question the critic is asked -> [(model, system)]."""
        self.calls.clear()
        quiet = lambda *a: None  # noqa: E731
        llm_writer.judge_pair("http://localhost:1", "w", "t", A, B, quiet)
        SE.best_of("http://localhost:1", "w", [("a", "x"), ("b", "y")], quiet, by_crew=True)
        SE.read("http://localhost:1", "w", "t", A, by_crew=True)
        return list(self.calls)

    def test_nothing_changes_by_default(self):
        self.assertEqual(self.judge(), [("w", llm_writer.JUDGE), ("w", SE.WATCH), ("w", SE.EDITOR)])
        self.assertEqual([crew.brief(r) for r in crew.ROLES], [""] * 5)

    def test_the_critic_judges_and_only_that(self):
        self.cfg["ollama"]["critic_model"] = "judge:8b"
        self.assertEqual([m for m, _ in self.judge()], ["judge:8b"] * 3)
        self.cfg["ollama"]["critic_model"] = "Judge:8B"
        self.assertEqual([m for m, _ in self.judge()], ["judge:8b"] * 3)
        self.calls.clear()
        SE.plan("http://localhost:1", "w", "Cats", log=lambda *a: None)
        method.pick_shape("Cats", [], None, "http://localhost:1", "w", lambda *a: None)
        self.assertEqual([m for m, _ in self.calls], ["w", "w"])

    def test_a_missing_or_online_model_falls_back_and_says_so_once(self):
        for name in ("gone:1b", "far:cloud", "alias"):
            self.cfg["ollama"]["critic_model"] = name
            with contextlib.redirect_stdout(io.StringIO()) as said:
                self.assertEqual([m for m, _ in self.judge() + self.judge()], ["w"] * 6)
            self.assertEqual(said.getvalue().count(name), 1)

    def test_no_ollama_means_the_writers_model(self):
        self.cfg["ollama"]["critic_model"] = "judge:8b"
        with mock.patch.object(llm, "list_models", side_effect=OSError):
            self.assertEqual(crew.critic("http://localhost:1", "w"), "w")

    def test_all_drafts_are_written_before_the_critic_is_asked(self):
        self.cfg["ollama"]["critic_model"] = "judge:8b"
        order = []
        with mock.patch.object(llm_writer, "_draft", lambda *a: (order.append("draft"), (["A cat sat down."] * 3, 0))[1]), \
                mock.patch.object(llm_writer, "judge_pair", lambda *a: order.append("judge") or 0):
            llm_writer.story_script("http://localhost:1", "w", "Cats", {"name": "Kit"}, {}, 3, "", "", [], "auto", "", "", set(), 0.8,
                                    log=lambda *a: None)
        self.assertEqual(order[:5], ["draft"] * 4 + ["judge"])

    def test_the_brief_and_the_notes(self):
        self.cfg["crew"]["on"] = True
        with mock.patch.object(crew, "_find", lambda role: [f"note [{n}]\n x" for n in range(8)]):
            text = crew.brief("critic")
            self.assertIn("Whiskers", text)
            self.assertEqual(text.count("- note"), crew.MOST)
            self.assertNotIn("[", text)
            self.assertTrue(all(s.startswith(text) for _, s in self.judge()))
            self.assertEqual(crew.brief("checker"), "")
            crew.remove("critic", crew.key("note 0 x"))
            self.assertNotIn("note 0 x", crew.brief("critic"))
            self.assertIn("note 0 x", crew.brief("writer"))
            with self.assertRaises(ValueError):
                crew.remove("critic", crew.key("note 0 x"))
            with self.assertRaises(ValueError):
                crew.remove("nobody", crew.key("note 1 x"))

    def test_the_makers_get_theirs(self):
        self.cfg["crew"]["on"] = True
        quiet, o = lambda *a: None, self.cfg["ollama"]  # noqa: E731
        with mock.patch.object(crew, "_find", lambda role: []), contextlib.redirect_stdout(io.StringIO()):
            with contextlib.suppress(Exception):            # (the answer is no animation: only the question counts)
                animgen.write("wave", "she waves", o, log=quiet)
            method.pick_shape("Cats", [], None, "http://localhost:1", "w", quiet)
        self.assertTrue(self.calls[0][1].startswith("You are Domino") and self.calls[0][1].endswith(animgen.GUIDE))
        self.assertTrue(self.calls[-1][1].startswith("You are Tango") and self.calls[-1][1].endswith(method.PICK))

    def test_notes_never_leave_this_pc(self):
        self.cfg["crew"]["on"] = True
        with mock.patch.object(crew, "_find", lambda role: ["secret taste"]):
            self.assertIn("secret taste", crew.brief("props"))
            self.cfg["ollama"].update(design_url="http://10.0.0.9:1", big_server=True)
            self.assertNotIn("secret taste", crew.brief("props"))
            self.assertIn("secret taste", crew.brief("writer"))
            self.cfg["ollama"]["design_scope"] = "text"
            self.assertNotIn("secret taste", crew.brief("writer"))
            self.cfg["ollama"]["design_url"] = ""
            self.cfg["ai"]["cloud"] = True
            self.assertNotIn("secret taste", crew.brief("writer"))

    def test_an_online_model_under_any_name_gets_no_notes(self):
        self.cfg["crew"]["on"] = True
        with mock.patch.object(crew, "_find", lambda role: ["secret taste"]):
            for name in ("big:120b-cloud", "alias"):
                self.cfg["ollama"]["model"] = name
                self.assertNotIn("secret taste", crew.brief("writer"))
            self.cfg["ollama"]["model"] = "w"
            self.assertIn("secret taste", crew.brief("writer", "w"))
            self.assertNotIn("secret taste", crew.brief("writer", "alias"))
            with mock.patch.object(llm, "_req", side_effect=OSError):
                self.assertNotIn("secret taste", crew.brief("writer", "unknown"))

    def test_notes_stay_out_of_the_trace(self):
        kept = []
        with mock.patch("studiotrace.event", lambda *a, **k: kept.append(repr((a, k)))):
            llm._trace_ai({"model": "w", "messages": [{"role": "system", "content": f"You are Whiskers.\n{crew.NOTES}- secret taste\n- more taste\n\nThe rules."},
                                                      {"role": "user", "content": "Hi"}]}, "x", False, 0, False, answer="ok")
        self.assertIn("The rules.", kept[0])
        self.assertIn("notes not kept", kept[0])
        self.assertNotIn("taste\\n", kept[0].replace("their taste", ""))
        self.assertNotIn("secret", kept[0])

    def test_skits_get_no_crew(self):
        self.cfg["crew"]["on"], self.cfg["ollama"]["critic_model"] = True, "judge:8b"
        SE.read("http://localhost:1", "w", "t", A)
        SE.best_of("http://localhost:1", "w", [("a", "x"), ("b", "y")], lambda *a: None)
        self.assertEqual(self.calls, [("w", SE.EDITOR), ("w", SE.WATCH)])

    def test_an_unreadable_file_of_removed_notes_means_no_notes(self):
        self.cfg["crew"]["on"] = True
        with mock.patch.object(crew, "_find", lambda role: ["a note"]), contextlib.redirect_stdout(io.StringIO()):
            with mock.patch.object(S, "read_json", side_effect=PermissionError):
                self.assertNotIn("a note", crew.brief("writer"))
            crew.FILE.parent.mkdir(parents=True)
            crew.FILE.write_text("{broken", encoding="utf-8")
            self.assertNotIn("a note", crew.brief("writer"))

    def test_notes_come_from_what_the_user_did(self):
        found = {"hook_style": {"question": {"sure": True, "lift": 1.5}, "shout": {"sure": False, "lift": 2}}}
        with mock.patch.object(crew, "_approved", lambda: [{"title": "The sock", "staging": "on_location"}]), \
                mock.patch("learn.model", lambda: (found, 20, True)), \
                mock.patch.object(propgen, "LIB", Path(self.dir.name)):
            for n, name in enumerate(("lamp", "tea_cup", "blob")):
                f = Path(self.dir.name) / f"{name}.json"
                f.write_text(json.dumps({"kind": name, "verified": name != "blob"}), encoding="utf-8")
                os.utime(f, (n, n))
            self.assertEqual(crew.notes("writer"), ['They approved the video "The sock"', 'Hook style "question" does better than their usual video'])
            self.assertEqual(crew.notes("director"), ["They approved a video staged as on location"])
            self.assertEqual(crew.notes("props"), ['They ticked the prop "tea cup" as good', 'They ticked the prop "lamp" as good'])
            with mock.patch("learn.model", lambda: (found, 20, False)):
                self.assertEqual(crew._proven("writer"), [])

    def test_a_broken_source_or_file_gives_no_notes(self):
        with mock.patch.object(crew, "_approved", side_effect=ValueError), mock.patch("learn.model", side_effect=SystemExit), \
                contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(crew.notes("writer"), [])

    def test_who_is_working(self):
        said = []
        tok = crew.TELL.set(said.append)
        self.addCleanup(crew.TELL.reset, tok)
        llm_writer.best_draft("u", "w", "t", [A, B], 3, lambda *a: None)
        self.assertEqual(said, ["Whiskers (the critic) is reading 2 drafts"])

    def test_the_settings_page_reads_and_removes(self):
        import crew_web
        h = mock.Mock()
        h.send_json, h.fail = lambda d: d, lambda msg, code: code
        with mock.patch.object(crew, "_find", lambda role: ["a note"] if role == "critic" else []):
            olive = next(c for c in crew_web.handle(h, "GET", ["crew"])["crew"] if c["role"] == "critic")
            self.assertEqual([n["text"] for n in olive["notes"]], ["a note"])
            h.body_json = lambda: {"role": "critic", "id": olive["notes"][0]["id"]}
            self.assertFalse(any(c["notes"] for c in crew_web.handle(h, "DELETE", ["crew"])["crew"]))
            self.assertRaises(ValueError, crew_web.handle, h, "DELETE", ["crew"])
        self.assertEqual(crew_web.handle(h, "POST", ["crew"]), 404)

    def test_a_batch_shows_who_is_working_in_its_job(self):
        import server
        job, h = mock.Mock(stage=""), mock.Mock(path="/api/x", client_address=("127.0.0.1", 1), headers={"X-Studio-Batch": "job1"}, rfile=io.BytesIO())
        h.refused.return_value = "no"                      # (the route ends right after who is asking was noted)
        self.addCleanup(crew.TELL.set, None)
        with mock.patch.dict(server.JOBS, {"job1": job}):
            server.Handler.route(h, "GET")
            crew.working("writer", "writing 4 drafts")
            self.assertEqual(job.stage, "Inky (the writer) is writing 4 drafts")
            h.headers = {}
            server.Handler.route(h, "GET")
            crew.working("critic", "reading 4 drafts")
        self.assertEqual(job.stage, "Inky (the writer) is writing 4 drafts")

    def test_something_marked_just_now_is_on_the_page(self):
        found = []
        with mock.patch.object(crew, "_find", lambda role: list(found)):
            self.assertFalse(any(p["notes"] for p in crew.people()))
            found.append("a new note")
            self.assertTrue(all(p["notes"] for p in crew.people()))

    def test_the_page_says_where_notes_come_from(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import test_pages_js as pages
        if not pages.NODE:
            self.skipTest("needs Node")
        said = pages.js("""const box = { isConnected: true, innerHTML: "", querySelectorAll: () => [] }, c = (notes) => [{ role: "props", name: "Domino", does: "x", model: "m", notes }];
          await crewList(box, c([])); const none = box.innerHTML; await crewList(box, c([{ id: "1", text: "They ticked <b>" }])); return [none, box.innerHTML];""", "crew.js")
        self.assertIn("Nothing to remember yet", said[0])
        self.assertNotIn("Nothing to remember yet", said[1])
        self.assertIn("You ticked &lt;b&gt;", said[1])

    def test_people(self):
        self.cfg["ollama"].update(critic_model="judge:8b", design_model="builder:1b")
        with mock.patch.object(crew, "_find", lambda role: []):
            got = {p["role"]: p["model"] for p in crew.people()}
        o = self.cfg["ollama"]
        self.assertEqual(got, {"writer": o["model"], "critic": "judge:8b", "props": "builder:1b", "director": o["model"], "checker": o["vision_model"]})


if __name__ == "__main__":
    unittest.main()
