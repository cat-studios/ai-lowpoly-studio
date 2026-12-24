"""The method in the editor (sub-part E): a clip's job changed by hand (method.apply_job), the "Good method video" approvals
(method.approve / approved / ready) and web/method_web.py over a real local server. No AI, no renders.
python -m unittest discover tests"""
import http.client
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "web"), str(ROOT / "pipeline")]
import method  # noqa: E402
import server  # noqa: E402


def shots():
    return [{"line": "Cats sleep a lot.", "camera": "side", "job": "her"},
            {"line": "That is 16 hours a day.", "camera": "waist", "job": "her"},
            {"line": "A cat beats a dog at napping.", "camera": "low", "job": "her",
             "visual": {"kind": "words", "word": "napping", "text": "napping", "where": "auto"}},
            {"line": "Honestly I am jealous.", "camera": "wide", "job": "her", "move": "glide"}]


NUM = {"kind": "number", "word": "16", "value": 16, "where": "auto"}


class ApplyJob(unittest.TestCase):
    def test_a_number_line_gets_its_picture_from_that_line_alone(self):
        sh, seen = shots(), []

        def choose(s, title, ollama=None, log=print, captions=None):
            seen.append(([x["line"] for x in s], captions))
            return {0: dict(NUM)}
        with mock.patch.object(method.visuals, "choose", choose):
            got, note = method.apply_job(sh, 1, "number", "Cats", {"style": "phrase"})
        self.assertEqual(seen, [(["That is 16 hours a day."], {"style": "build"})])   # (only the first line waits for the title)
        self.assertEqual(got, [sh[1]])
        self.assertEqual((sh[1]["job"], sh[1]["visual"]), ("number", NUM))
        self.assertEqual(note, "")
        self.assertEqual([s.get("job") for s in sh], ["her", "number", "her", "her"])

    def test_the_first_line_keeps_the_title_rule(self):
        sh, seen = shots(), []
        with mock.patch.object(method.visuals, "choose", lambda s, t, ollama=None, log=print, captions=None: seen.append(captions) or {}):
            _, note = method.apply_job(sh, 0, "thing", "Cats", {"style": "phrase"})
        self.assertEqual(seen, [{"style": "phrase"}])
        self.assertNotIn("visual", sh[0])
        self.assertIn("No picture", note)
        self.assertEqual(sh[0]["job"], "thing")

    def test_a_comparison_and_a_thing_choose_too_and_a_picture_you_have_stays(self):
        for job in ("comparison", "thing"):
            sh = shots()
            with mock.patch.object(method.visuals, "choose", side_effect=AssertionError("asked")):
                method.apply_job(sh, 2, job, "Cats")
            self.assertEqual(sh[2]["visual"]["text"], "napping")
            self.assertEqual(sh[2]["job"], job)
            sh = shots()
            with mock.patch.object(method.visuals, "choose", return_value={0: dict(NUM)}) as ch:
                method.apply_job(sh, 1, job, "Cats")
            ch.assert_called_once()
            self.assertEqual(sh[1]["visual"], NUM)

    def test_a_feeling_is_her_face_close_without_a_picture(self):
        sh = shots()
        got, _ = method.apply_job(sh, 2, "feeling", "Cats")
        self.assertEqual((got[0]["camera"], got[0]["job"]), ("closeup", "feeling"))
        self.assertNotIn("visual", sh[2])
        sh = shots()
        sh[3]["action"] = "trip"                        # a fall keeps its own camera
        method.apply_job(sh, 3, "feeling", "Cats")
        self.assertEqual(sh[3]["camera"], "wide")

    def test_leaving_a_feeling_gives_the_old_camera_back_and_yours_are_marked(self):
        sh = shots()
        method.apply_job(sh, 2, "feeling", "Cats")
        self.assertEqual((sh[2]["camera"], sh[2]["job_cam"], sh[2]["job_mine"]), ("closeup", "low", True))
        method.apply_job(sh, 2, "feeling", "Cats")              # (again: the first camera is kept)
        method.apply_job(sh, 2, "her", "Cats")
        self.assertEqual(sh[2]["camera"], "low")
        self.assertNotIn("job_cam", sh[2])
        import run_episode
        self.assertTrue({"job_mine", "job_cam"} <= run_episode.SHOT_SKIP)
        vt = (ROOT / "web/js/vtimeline.js").read_text(encoding="utf-8")
        self.assertIn('"job_mine", "job_cam"', vt)

    def test_jobs_you_set_survive_directing_again(self):
        sh = shots()
        jobs = ["her", "number", "comparison", "twist"]
        sh[3]["line"] = "But then it woke up."
        mine = {method._norm("A cat beats a dog at napping."): "her", method._norm("But then it woke up."): "thing",
                method._norm("Cats sleep a lot."): "talk"}
        got = method.mine_jobs(sh, jobs, mine)
        self.assertEqual(got, ["her", "number", "her", "twist"])     # (only a changeable job is replaced, only by one)
        self.assertTrue(sh[2]["job_mine"])
        self.assertNotIn("job_mine", sh[0])

    def test_her_takes_the_picture_away_and_keeps_the_camera(self):
        sh = shots()
        method.apply_job(sh, 2, "her", "Cats")
        self.assertNotIn("visual", sh[2])
        self.assertEqual((sh[2]["camera"], sh[2]["job"]), ("low", "her"))

    def test_the_jobs_code_decides_are_shown_not_offered(self):
        for job in ("talk", "place", "twist", "question", "nonsense", ""):
            with self.assertRaises(ValueError):
                method.apply_job(shots(), 1, job, "Cats")
        with self.assertRaises(ValueError):
            method.apply_job(shots(), 9, "her", "Cats")
        sh = shots()
        sh[1]["job"] = "twist"
        with self.assertRaises(ValueError):             # a twist line stays a twist
            method.apply_job(sh, 1, "her", "Cats")
        self.assertEqual(set(method.CHANGEABLE), {"number", "comparison", "thing", "feeling", "her"})

    def test_a_void_video_stays_quiet(self):
        sh = shots()
        sh[3]["void"] = {"share": 0.5}
        with mock.patch.object(method.visuals, "choose", side_effect=AssertionError("asked")):
            _, note = method.apply_job(sh, 1, "number", "Cats")
        self.assertNotIn("visual", sh[1])
        self.assertIn("Void", note)
        self.assertEqual(sh[1]["job"], "number")

    def test_the_ai_failing_is_no_crash(self):
        sh = shots()
        with mock.patch.object(method.visuals, "choose", side_effect=OSError("down")):
            _, note = method.apply_job(sh, 1, "number", "Cats")
        self.assertNotIn("visual", sh[1])
        self.assertIn("No picture", note)


class Approvals(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "output" / "method_ok.json"
        self.ep = {"template": "method", "title": "x", "staging": "stage"}
        for eid in "abc":
            (self.path.parent).mkdir(parents=True, exist_ok=True)
            (self.path.parent / f"{eid}.mp4").write_bytes(b"x")

    def test_counted_once_taken_back_and_ready_at_three(self):
        self.assertEqual(method.approved(self.path), [])
        since = json.loads(self.path.read_text(encoding="utf-8"))["since"]       # the first look starts the count
        later = since + 1
        self.assertEqual(method.approve("a", True, self.ep, later, self.path), ["a"])
        self.assertEqual(method.approve("a", True, self.ep, later, self.path), ["a"])
        self.assertFalse(method.ready(self.path))
        method.approve("b", True, self.ep, later, self.path)
        self.assertEqual(method.approve("a", False, None, None, self.path), ["b"])
        method.approve("a", True, self.ep, later, self.path)
        self.assertFalse(method.ready(self.path))
        method.approve("c", True, self.ep, later, self.path)
        self.assertTrue(method.ready(self.path))
        self.assertEqual(method.READY_AFTER, 3)

    def test_only_method_videos_made_from_now_on(self):
        since = (method.approved(self.path), json.loads(self.path.read_text(encoding="utf-8"))["since"])[1]
        for ep, made in (({"template": "top_five"}, since + 1), (self.ep, None), (self.ep, since - 60), (None, since + 1),
                         ({"template": "method"}, since + 1)):         # (switched to the method, never directed by it)
            with self.assertRaises(ValueError):
                method.approve("a", True, ep, made, self.path)
        self.assertEqual(method.approved(self.path), [])

    def test_a_deleted_video_no_longer_counts(self):
        later = (method.approved(self.path), json.loads(self.path.read_text(encoding="utf-8"))["since"])[1] + 1
        for eid in "abc":
            method.approve(eid, True, self.ep, later, self.path)
        self.assertTrue(method.ready(self.path))
        (self.path.parent / "b.mp4").unlink()                     # (to output/.trash: its approval waits, it isn't counted)
        self.assertEqual(method.approved(self.path), ["a", "c"])
        self.assertFalse(method.ready(self.path))
        self.assertEqual(json.loads(self.path.read_text(encoding="utf-8"))["ok"], ["a", "b", "c"])

    def test_a_broken_file_is_not_read_as_none(self):
        self.path.write_text("{oops", encoding="utf-8")
        with self.assertRaises(ValueError):
            method.approved(self.path)


class Web(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / "episodes").mkdir()
        (self.root / "output").mkdir()
        for target, name, value in ((server, "ROOT", self.root), (server, "EPISODES", self.root / "episodes"),
                                    (server, "OUTPUT", self.root / "output"), (server, "current_pin", lambda: ""),
                                    (server.logs, "request", lambda *a: None), (server.logs, "error", lambda *a: None)):
            p = mock.patch.object(target, name, value)
            p.start()
            self.addCleanup(p.stop)
        srv = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        self.port = srv.server_address[1]
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        self.addCleanup(srv.server_close)
        self.addCleanup(srv.shutdown)

    def ask(self, path, body=None, method_="POST"):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30)
        self.addCleanup(c.close)
        c.request(method_, path, json.dumps(body) if body is not None else None, {"Content-Type": "application/json"})
        r = c.getresponse()
        return r.status, json.loads(r.read())

    def episode(self, eid, template="method", video=True):
        (self.root / "episodes" / f"{eid}.json").write_text(json.dumps({"title": eid, "template": template, "shots": [],
                                                                        "staging": "stage"}),
                                                            encoding="utf-8")
        if video:
            (self.root / "output" / f"{server.slug(eid)}.mp4").write_bytes(b"x")

    def test_counts_and_one_video(self):
        status, got = self.ask("/api/method", method_="GET")
        self.assertEqual((status, got["approved"], got["needed"], got["ready"]), (200, 0, 3, False))
        self.assertEqual((got["jobs"], got["changeable"]), (method.JOB_TEXT, list(method.CHANGEABLE)))
        self.assertEqual(list(got["stagings"]), list(method.READY))
        time.sleep(0.05)
        self.episode("m1")
        self.episode("old", "top_five")
        self.episode("m2", video=False)
        self.assertEqual(self.ask("/api/method/m1", method_="GET")[1]["can"], True)
        self.assertEqual(self.ask("/api/method/old", method_="GET")[1]["can"], False)
        self.assertIn("render", self.ask("/api/method/m2", method_="GET")[1]["why"])

    def test_approve_and_take_back(self):
        self.ask("/api/method", method_="GET")
        time.sleep(0.05)
        self.episode("m1")
        self.episode("old", "top_five")
        status, got = self.ask("/api/method/approve", {"id": "m1", "ok": True})
        self.assertEqual((status, got["approved"], got["ok"]), (200, 1, True))
        self.assertEqual(self.ask("/api/method/m1", method_="GET")[1]["ok"], True)
        status, got = self.ask("/api/method/approve", {"id": "old", "ok": True})
        self.assertEqual(status, 400)
        self.assertEqual(self.ask("/api/method/approve", {"id": "../x", "ok": True})[0], 400)
        self.assertEqual(self.ask("/api/method/approve", {"id": "m1", "ok": "false"})[0], 400)       # only a real true / false
        self.assertEqual(self.ask("/api/method/m1", method_="GET")[1]["ok"], True)
        self.assertEqual(self.ask("/api/method/approve", {"id": "m1", "ok": False})[1]["approved"], 0)
        self.assertTrue((self.root / "output" / "method_ok.json").is_file())

    def test_the_videos_page_knows_method_videos(self):
        self.ask("/api/method", method_="GET")
        time.sleep(0.05)
        self.episode("m1")
        self.episode("old", "top_five")
        self.ask("/api/method/approve", {"id": "m1", "ok": True})
        self.episode("m2")
        got = {v["episode"]: v["method"] for v in self.ask("/api/videos", method_="GET")[1]}
        self.assertEqual(got, {"m1": True, "m2": False, "old": None})

    def test_a_job_changed_answers_that_line_only_and_writes_nothing(self):
        sh = shots()
        with mock.patch.object(method.visuals, "choose", return_value={0: dict(NUM)}):
            status, got = self.ask("/api/method/job", {"shots": sh, "line": 1, "job": "number", "title": "Cats"})
        self.assertEqual(status, 200)
        self.assertEqual(got["shots"], [{**sh[1], "job": "number", "job_mine": True, "visual": NUM}])
        self.assertEqual(os.listdir(self.root / "episodes"), [])
        self.assertEqual(self.ask("/api/method/job", {"shots": sh, "line": 1, "job": "twist", "title": "Cats"})[0], 400)
        self.assertEqual(self.ask("/api/method/job", {"shots": "x", "line": 1, "job": "her"})[0], 400)

    def test_desk_mood_and_ticker_write_nothing(self):
        sh = [{"line": "We have found 5,600 planets.", "job": "number", "seat": "desk",
               "fact": {"values": ["5,600"], "unit": "", "means": "", "source": "Wikipedia"}},
              {"line": "Some rain glass sideways.", "job": "thing", "seat": "desk"},
              {"line": "Nobody has been there.", "job": "her", "seat": "desk"}]
        news = {"mood": "calm", "ticker": ["found 5,600 planets"], "label": "MIKA NEWS"}
        body = {"shots": sh, "title": "Planets far away", "source": None, "desk_news": news}
        status, got = self.ask("/api/method/desk", body)                     # nothing asked: is the topic serious?
        self.assertEqual((status, got["serious"], got["desk_news"]), (200, False, news))
        status, got = self.ask("/api/method/desk", {**body, "mood": "gossip"})
        self.assertEqual((status, got["desk_news"]["mood"]), (200, "gossip"))
        self.assertEqual(got["shots"][2].get("action"), "gossip_lean")
        self.assertNotIn("voice", got["shots"][2])
        got = self.ask("/api/method/desk", {**body, "ticker": ["Glass rain", "5,600 worlds"]})[1]
        self.assertEqual(got["desk_news"]["ticker"], ["Glass rain", "5,600 worlds"])
        self.assertEqual(self.ask("/api/method/desk", {**body, "ticker": ["see [x]"]})[0], 400)
        status, got = self.ask("/api/method/desk", {**body, "title": "War on Mars", "mood": "gossip"})
        self.assertEqual(status, 400)                                         # a serious topic is always calm
        self.assertEqual(self.ask("/api/method/desk", {**body, "title": "War on Mars"})[1]["serious"], True)
        self.assertEqual(self.ask("/api/method/desk", {**body, "mood": "loud"})[0], 400)
        self.assertEqual(os.listdir(self.root / "episodes"), [])

    def test_case_file_on_off_number_chapters_and_signs_write_nothing(self):
        sh = [{"line": "Is coffee bad for you?"}, {"line": "Some say it dries you out."},
              {"line": "The catch: it barely does."}, {"line": "So yes or no?"}]
        body = {"shots": sh, "title": "Is coffee bad for you?", "shape": "explainer", "staging": "stage", "idea": "",
                "cta": None, "case_file": None}
        case = lambda more: self.ask("/api/method/case", {**body, **more})        # noqa: E731
        status, got = case({})                                               # nothing asked: may it be one?
        self.assertEqual((status, got["can"], got["case_file"], got["lines"]), (200, "claim", None, [0, 1, 2, 3]))
        status, got = case({"on": True})
        cf = got["case_file"]
        self.assertEqual((status, cf["kind"], cf["no"], cf["signs"], len(cf["chapters"])), (200, "claim", None, ["YES", "NO"], 4))
        self.assertEqual(got["choices"], ["THE CLAIM", "WHAT WE KNOW", "THE CATCH", "THE VERDICT"])
        self.assertEqual(case({"case_file": {**cf, "no": 7}, "on": True})[1]["case_file"]["no"], 7)    # (its number stays)
        self.assertEqual(case({"case_file": cf, "no": 40})[1]["case_file"]["no"], 40)
        self.assertIsNone(case({"case_file": {**cf, "no": 40}, "no": None})[1]["case_file"]["no"])    # (given at the render)
        for bad in (0, 10000, True, 3.5, "12"):                             # a whole number 1-9999
            self.assertEqual(case({"case_file": cf, "no": bad})[0], 400, bad)
        got = case({"case_file": cf, "chapter": {"line": 1, "word": "THE CATCH"}})[1]["case_file"]
        self.assertEqual(got["chapters"][1], "THE CATCH")
        for bad in ({"line": 1, "word": "THE TWIST"}, {"line": 9, "word": "THE CATCH"}, {"line": "1", "word": "THE CATCH"}):
            self.assertEqual(case({"case_file": cf, "chapter": bad})[0], 400, bad)
        self.assertEqual(case({"case_file": cf, "signs": ["Coffee", " tea "]})[1]["case_file"]["signs"], ["COFFEE", "TEA"])
        for bad in (["YES!", "NO"], ["one two three", "NO"], ["YES"], ["", "NO"], "YES NO", ["4", "NO"]):
            self.assertEqual(case({"case_file": cf, "signs": bad})[0], 400, bad)
        self.assertIsNone(case({"case_file": cf, "on": False})[1]["case_file"])
        self.assertEqual(case({"case_file": None, "on": True})[1]["case_file"]["kind"], "claim")   # (off: on again)
        self.assertEqual(case({"case_file": cf, "no": 5, "on": "yes"})[0], 400)
        self.assertEqual(case({"no": 5})[0], 400)                            # (no Case File to number)
        status, got = case({"staging": "desk", "on": True})                  # the Desk never gets one
        self.assertEqual((status, "Desk" in got.get("error", "")), (400, True))
        self.assertIsNone(case({"staging": "desk"})[1]["can"])
        self.assertEqual(case({"title": "Coffee facts", "on": True})[0], 400)  # not a yes-or-no question
        kw = sh + [{"line": "Comment COFFEE and I'll send you the list!"}, {"line": ""}]
        got = case({"shots": kw, "cta": {"word": "COFFEE"}, "on": True})[1]          # the keyword: no signs, no chapter
        self.assertEqual((got["lines"], got["case_file"]["ending"]), ([0, 1, 2, 3, None, None], "keyword"))
        self.assertEqual(os.listdir(self.root / "episodes"), [])

    def test_a_case_file_mystery_from_its_idea_and_its_signs_stay_off(self):
        import ideas
        sh = [{"line": "They say the lighthouse keeper never left."}, {"line": "The light still turns at night."},
              {"line": "But nobody lives there now..."}]
        idea = {"id": "i1", "topic": "Something under the lighthouse stairs", "angle": "", "where": "r/nosleep"}
        body = {"shots": sh, "title": "The lighthouse light", "shape": "story", "staging": "on_location", "idea": "i1",
                "cta": None, "case_file": None, "on": True}
        with mock.patch.object(ideas, "load", return_value={"ideas": [idea]}):
            status, got = self.ask("/api/method/case", body)
            self.assertEqual((status, got["case_file"]["kind"], got["case_file"]["signs"]), (200, "mystery", None))
            self.assertEqual(self.ask("/api/method/case", {**body, "case_file": got["case_file"],
                                                           "signs": ["YES", "NO"]})[0], 400)    # signs: claims only
            self.assertEqual(self.ask("/api/method/case", {**body, "idea": "none"})[0], 400)    # (without its idea: no mystery)

    def test_the_ideas_file_is_read_again_only_when_it_changed(self):
        import ideas
        import method_web as W
        db = self.root / "ideas.json"
        read = mock.Mock(wraps=ideas.load)
        with mock.patch.object(ideas, "DB", db), mock.patch.object(ideas, "load", read):
            db.write_text(json.dumps({"ideas": [{"id": "i1", "topic": "A"}]}), encoding="utf-8")
            self.assertEqual([W._idea("i1", W._ideas_stamp())["topic"] for _ in range(5)], ["A"] * 5)
            self.assertEqual(read.call_count, 1)
            db.write_text(json.dumps({"ideas": [{"id": "i1", "topic": "Another"}]}), encoding="utf-8")
            self.assertEqual(W._idea("i1", W._ideas_stamp())["topic"], "Another")
            db.unlink()
            self.assertIsNone(W._idea("i1", W._ideas_stamp()))


if __name__ == "__main__":
    unittest.main()
