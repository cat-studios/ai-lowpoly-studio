"""↩ Undo after deleting: a video, a calendar post, the list of ideas. Only what is in the trash, never over what is there now.
python -m unittest discover tests"""
import json
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
for p in ("web", "pipeline"):
    sys.path.insert(0, str(ROOT / p))
import ideas  # noqa: E402
import schedule  # noqa: E402
import schedule_web  # noqa: E402
import server as SV  # noqa: E402
import settings as S  # noqa: E402
import videos_web as W  # noqa: E402

AT = "20261231-120000"


class Case(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)
        self.out = self.root / "output"
        self.out.mkdir()

    def patch(self, *what):
        for args in what:
            p = mock.patch.object(*args)
            p.start()
            self.addCleanup(p.stop)


class Videos(Case):
    def setUp(self):
        super().setUp()
        self.patch((SV, "ROOT", self.root), (SV, "OUTPUT", self.out), (W, "LABELS_FILE", self.out / "labels.json"))
        for n in ("a.mp4", "a_shots.png", "a_cover.jpg", "a_cover_b.jpg", "a_check.json", "a_nokw.mp4"):
            (self.out / n).write_text(n)
        S.write_json(self.out / "labels.json", {"a": "My name", "b": "Other"})

    def here(self):
        return {p.relative_to(self.root).as_posix(): p.read_text() for p in self.root.rglob("*") if p.is_file() and not p.name.endswith(".lock")}

    def test_all_of_it_comes_back(self):
        (self.root / "skits").mkdir()
        (self.root / "skits" / "a.json").write_text("story")
        was = self.here()
        at = W.delete_video("a")
        self.assertFalse((self.out / "a.mp4").exists())
        self.assertEqual(W.load_labels(), {"b": "Other"})
        W.put_back("a", at)
        self.assertEqual(json.loads(self.here().pop("output/labels.json")), {"a": "My name", "b": "Other"})
        self.assertEqual({k: v for k, v in self.here().items() if "labels" not in k}, {k: v for k, v in was.items() if "labels" not in k})

    def test_one_time_stamp_for_all_its_files(self):
        with mock.patch.object(SV, "stamp", side_effect=[AT, "20261231-120001", "20261231-120002"]):
            self.assertEqual(W.delete_video("a"), AT)
        self.assertTrue(all(AT in p.name for p in (self.out / ".trash").iterdir()))

    def test_an_earlier_version(self):
        (self.out / "previous").mkdir()
        for n in ("a-20261230-130000.mp4", "a_shots-20261230-130000.png"):
            (self.out / "previous" / n).write_text(n)
        key = "previous/a-20261230-130000"
        W.put_back(key, W.delete_video(key))
        self.assertEqual(len(list((self.out / "previous").iterdir())), 2)
        self.assertTrue((self.out / "a.mp4").exists())

    def test_never_over_what_is_there_now(self):
        for new in ("a.mp4", "a_cover.jpg"):
            at = W.delete_video("a")
            (self.out / new).write_text("new")
            with self.assertRaises(ValueError):
                W.put_back("a", at)
            self.assertEqual((self.out / new).read_text(), "new")
            self.assertTrue((self.out / ".trash" / f"a-{at}.mp4").exists())
            (self.out / new).unlink()
            W.put_back("a", at)

    def test_a_newer_name_stays(self):
        at = W.delete_video("a")
        S.write_json(self.out / "labels.json", {"a": "Newer"})
        W.put_back("a", at)
        self.assertEqual(W.load_labels()["a"], "Newer")

    def test_a_file_in_use_leaves_it_whole_in_the_trash(self):
        at, real = W.delete_video("a"), Path.rename

        def rename(p, to):
            if "_cover" in p.name and ".trash" in str(p):
                raise PermissionError("in use")
            return real(p, to)
        with mock.patch.object(Path, "rename", rename), self.assertRaises(ValueError):
            W.put_back("a", at)
        self.assertFalse((self.out / "a.mp4").exists())
        W.put_back("a", at)
        self.assertTrue((self.out / "a.mp4").exists())

    def test_a_file_in_use_keeps_the_whole_video(self):
        (self.root / "skits").mkdir()
        (self.root / "skits" / "a.json").write_text("story")
        was, real = self.here(), Path.rename
        for part in ("a_cover.jpg", "a_nokw.mp4", "a.json"):
            def rename(p, to, part=part):
                if p.name == part:
                    raise PermissionError("in use")
                return real(p, to)
            with mock.patch.object(Path, "rename", rename), self.assertRaises(ValueError):
                W.delete_video("a")
            self.assertEqual(self.here(), was, part)               # the video, its files and its name are where they were

    def test_only_names_from_the_trash(self):
        at = W.delete_video("a")
        for key, when in (("a", "../../x"), ("a", ""), ("../a", at), ("a", AT), ("b", at), ("a/../b", at)):
            with self.assertRaises(ValueError):
                W.put_back(key, when)

    def test_the_page_gets_what_undo_needs(self):
        def ask(method, parts, body=None):
            h = mock.Mock()
            h.body_json.return_value = body
            W.handle(h, method, parts)
            return h.send_json.call_args.args[0]
        r = ask("DELETE", ["videos", "a"])
        self.assertEqual(ask("POST", ["videos", "restore"], {"videos": r["undo"]}), {"restored": 1, "failed": []})
        r = ask("POST", ["videos", "delete"], {"keys": ["a", "nope"]})
        self.assertEqual((r["deleted"], len(r["failed"]), [u["key"] for u in r["undo"]]), (1, 1, ["a"]))
        self.assertEqual(ask("POST", ["videos", "restore"], {"videos": r["undo"]})["restored"], 1)
        with self.assertRaises(ValueError):                       # pressed twice
            ask("POST", ["videos", "restore"], {"videos": r["undo"]})


class NotOut(unittest.TestCase):
    def test_what_the_card_says_did_not_go_out(self):
        def item(status, at=100, platform="instagram", **more):
            return {"id": f"{status}{at}", "platform": platform, "at": at, "status": status, **more}
        failed = item("failed")
        for items, posts, want in (
                ([failed], [], ["failed100"]), ([item("missed")], [], ["missed100"]),
                ([failed], [{"at": 150}], []),                                   # posted since, from its own box
                ([failed], [{"at": 50}], ["failed100"]),                         # an older post of it is no answer to this one
                ([failed], [{"at": 150, "maybe": True}], []),                    # said as maybe, never as failed
                ([item("failed", error="maybe posted: no clear answer")], [], []),
                ([failed, item("waiting", 200)], [], []), ([failed, item("posted", 200)], [], []),
                ([failed, item("cancelled", 200)], [], ["failed100"]),
                ([failed, item("posted", 200, "youtube")], [], ["failed100"]), ([item("waiting"), item("cancelled", 300)], [], [])):
            with self.subTest(items=items, posts=posts):
                self.assertEqual([x["id"] for x in W._not_out(items, {"instagram": posts, "youtube": None})], want)


    def test_a_studio_that_stopped_while_posting_is_a_maybe(self):
        stopped = "the studio restarted while it was posting - check Instagram before posting it again"
        it = {"id": "a", "platform": "instagram", "at": 100, "made": 50, "status": "failed", "error": stopped}
        self.assertEqual([x["look"] for x in W._not_out([it], {})], [True])
        self.assertEqual([x["look"] for x in W._not_out([{**it, "error": "the posting job failed"}], {})], [False])
        self.assertEqual(W._not_out([{**it, "status": "missed", "error": ""}], {"instagram": [{"at": 80}]}), [])      # by hand, before its time


class OwnBox(Case):
    """Post now and Schedule in a place's own box: the studio decides, not the page."""
    ROUTES = {"instagram": "igpost", "facebook": "fbpost", "youtube": "ytpost", "tiktok": "ttpost"}

    def setUp(self):
        super().setUp()
        self.jobs = {}
        self.patch((SV, "ROOT", self.root), (SV, "OUTPUT", self.out), (SV, "JOBS", self.jobs), (schedule, "ROOT", self.root), (schedule, "STORE", self.out / "schedule.json"),
                   (SV, "Job", lambda kind, title, cmd: mock.Mock(kind=kind, title=title, cmd=cmd, status="queued", id=f"j{len(self.jobs)}", to_dict=lambda: {"id": "x"})),
                   (SV, "submit", lambda j: self.assertTrue(schedule_web._PREP_LOCK.locked()) or self.jobs.__setitem__(j.id, j) or j))
        (self.out / "v.mp4").write_bytes(b"v")

    def post(self, platform, **more):
        h = mock.Mock()
        h.body_json.return_value = {"video": "v", "caption": "mine", **more}
        W.handle(h, "POST", [platform, "post"])

    def plan(self, platform, **more):
        h = mock.Mock(path="/api/schedule")
        h.body_json.return_value = {"video": "v", "platform": platform, "at": time.time() + 9999, "spec": {"caption": "mine"}, **more}
        schedule_web.handle(h, "POST", [])

    def reset(self, platform, recs=()):
        self.jobs.clear()
        schedule.save({"items": []})
        S.write_json(self.out / f"{platform}.json", {"v": list(recs)} if recs else {})

    def test_not_twice_and_not_while_it_waits(self):
        for p, script in self.ROUTES.items():
            for first in (self.post, self.plan):
                for second in (self.post, self.plan):
                    with self.subTest(p=p, first=first.__name__, second=second.__name__):
                        self.reset(p)
                        first(p)
                        for more in ({}, {"again": True}):                    # (a yes to "post it again?" is no yes to this)
                            with self.assertRaises(ValueError):
                                second(p, **more)
                        self.assertEqual((len(self.jobs), len(schedule.items())), (1 if first == self.post else 0, 1))
            self.reset(p)
            self.post(p)
            self.assertEqual([Path(j.cmd[2]).name for j in self.jobs.values()], [f"{script}.py"])
            self.reset(p)
            with mock.patch.object(schedule_web, "PREPARING", {"v"}), self.assertRaises(ValueError):
                self.post(p)

    def test_again_only_after_the_question(self):
        for p in self.ROUTES:
            for rec in ({"at": 5}, {"at": 5, "maybe": True}):
                for send in (self.post, self.plan):
                    with self.subTest(p=p, rec=rec, send=send.__name__):
                        self.reset(p, [rec])
                        for wrong in ({}, {"again": "yes"}):
                            with self.assertRaises(ValueError):
                                send(p, **wrong)
                        self.assertEqual(schedule.items(), [])
                        send(p, again=True)
                        self.assertNotIn("again", schedule.items()[0]["spec"])

    def test_one_that_fails_is_on_the_card_with_its_text(self):
        for end, recs, look in (("failed", [], False), ("gone", [], True), ("done", None, None)):
            self.reset("instagram")
            self.post("instagram", trial=True)
            card = lambda: next(v for v in W.list_videos() if v["key"] == "v")      # noqa: E731
            self.assertEqual([s["status"] for s in card()["scheduled"]], ["posting"])
            if end == "gone":
                self.jobs.clear()
            else:
                self.jobs["j0"].status = end
            got, it = card(), schedule.items()[0]
            self.assertIsNone(got["scheduled"])
            self.assertEqual([(f["platform"], f["look"]) for f in got["failed"] or []], [] if look is None else [("instagram", look)], end)
            self.assertEqual((it["spec"]["caption"], it["spec"]["trial"], it["status"]), ("mine", True, "posted" if end == "done" else "failed"))

    def test_the_popup_knows_while_the_captions_are_written(self):
        h = mock.Mock(path="/api/schedule/postall?all=1&video=v")
        with mock.patch.object(schedule_web, "PREPARING", {"v"}):
            schedule_web.handle(h, "GET", ["postall"])
        self.assertEqual({p["go"] for p in h.send_json.call_args.args[0]["plan"].values()}, {False})


class Posts(Case):
    def setUp(self):
        super().setUp()
        self.patch((schedule, "ROOT", self.root), (schedule, "STORE", self.out / "schedule.json"))

    def gone(self, status="waiting", at=None, **more):
        i = {"id": "p1", "video": "v", "platform": "instagram", "at": at or time.time() + 3600, "status": status, "made": 1, "spec": {"caption": "hi"}, **more}
        schedule.save({"items": [i]})
        schedule.delete("p1")
        return i

    def test_it_comes_back_as_it_was(self):
        for status in ("waiting", "missed", "failed", "cancelled", "posted"):
            i = self.gone(status, error="x")
            schedule.put_back("p1")
            self.assertEqual(schedule.load(), {"items": [i], "deleted": []}, status)
            with self.assertRaises(ValueError):
                schedule.put_back("p1")

    def test_one_whose_time_passed_never_goes_out(self):
        self.gone(at=time.time() - 60)
        self.assertEqual(schedule.put_back("p1")["status"], "missed")
        start = mock.Mock()
        schedule.tick(start, mock.Mock())
        start.assert_not_called()

    def test_no_second_post(self):
        self.gone()
        db = schedule.load()
        db["items"].append({"id": "p2", "video": "v", "platform": "instagram", "at": time.time() + 99, "status": "waiting", "spec": {}})
        schedule.save(db)
        with self.assertRaises(ValueError):
            schedule.put_back("p1")
        self.assertEqual(len(schedule.load()["deleted"]), 1)
        self.gone()
        S.write_json(self.out / "instagram.json", {"v": [{"at": time.time() + 1}]})      # posted after it was deleted
        self.assertEqual(schedule.put_back("p1")["status"], "missed")

    def test_not_while_it_is_being_posted(self):
        """Post now in a platform's own box is a job, and Post everywhere writes captions first: neither is on the calendar yet."""
        def job(video="v", kind="tiktok", status="running"):
            return {"j": mock.Mock(kind=kind, status=status, cmd=["py", "-u", "ttpost.py", video])}
        self.gone(platform="tiktok", spec={"direct": True})
        for status in ("queued", "running"):
            with mock.patch.object(SV, "JOBS", job(status=status)), self.assertRaises(ValueError):
                schedule_web.put_back("p1")
        with mock.patch.object(schedule_web, "PREPARING", {"v"}), self.assertRaises(ValueError):
            schedule_web.put_back("p1")
        self.assertEqual(schedule.items(), [])
        for other in (job("w"), job(kind="youtube"), job(status="done")):
            with mock.patch.object(SV, "JOBS", other):
                self.assertEqual(schedule_web.put_back("p1")["status"], "waiting")
            schedule.delete("p1")

    def failed(self, recs=(), **more):
        i = {"id": "p1", "video": "v", "platform": "instagram", "at": time.time() - 900, "status": "failed", "made": time.time() - 5000, "spec": {}, "error": "x", **more}
        schedule.save({"items": [i]})
        S.write_json(self.out / "instagram.json", {"v": list(recs)} if recs else {})
        return i

    def test_try_again_is_decided_by_the_studio(self):
        """An old page: meanwhile it was posted from another window, may be there, or is on its way. Nothing starts."""
        now, start = time.time(), mock.Mock(return_value="j")
        self.patch((schedule_web, "_start", start))
        for more, recs in (({}, [{"at": now}]), ({}, [{"at": now, "maybe": True}]), ({"error": schedule.maybe("instagram")}, []), ({"status": "posting", "job": "j"}, [])):
            self.failed(recs, **more)
            with mock.patch.object(schedule_web, "_state", return_value=None), self.assertRaises(ValueError):
                schedule_web.post_now("p1")
        self.failed()
        with mock.patch.object(schedule_web, "PREPARING", {"v"}), self.assertRaises(ValueError):
            schedule_web.post_now("p1")
        with mock.patch.object(SV, "JOBS", {"j": mock.Mock(kind="instagram", status="queued", cmd=["py", "-u", "igpost.py", "v"])}), self.assertRaises(ValueError):
            schedule_web.post_now("p1")
        self.failed(error=schedule.maybe("instagram"))
        h = mock.Mock(path="/api/schedule/p1")
        h.body_json.return_value = {"at": now + 999}
        with self.assertRaises(ValueError):                          # nor at another time, before you looked
            schedule_web.handle(h, "PUT", ["p1"])
        start.assert_not_called()
        self.failed([{"at": now - 9000}])                            # (posted long before you asked for this one)
        schedule_web.post_now("p1")
        start.assert_called_once()

    def test_you_looked(self):
        """It's there = posted, in the studio's list too. It isn't there = failed, and Try again is allowed."""
        rec, store = {"at": time.time() - 100, "permalink": "https://i/1", "maybe": True}, self.out / "instagram.json"
        for there, status, left in ((True, "posted", {"v": [{"at": rec["at"], "permalink": "https://i/1"}]}), (False, "failed", {})):
            self.failed([rec])
            for old in (None, rec["at"] - 50):                       # a page from before this try
                with self.assertRaises(ValueError):
                    schedule_web.answer("v", "instagram", there, old)
            schedule_web.answer("v", "instagram", there, schedule.wrong()[0]["maybe_at"])
            self.assertEqual((schedule.items()[0]["status"], json.loads(store.read_text())), (status, left))
            self.assertEqual(schedule.why_not("p1"), "")
            with self.assertRaises(ValueError):                      # answered already
                schedule_web.answer("v", "instagram", not there)
        self.failed(error="the studio restarted while it was posting - check Instagram before posting it again")     # (no record)
        schedule_web.answer("v", "instagram", True)
        self.assertEqual(schedule.items()[0]["status"], "posted")

    def test_an_answer_and_one_that_still_waits(self):
        """Planned for 18:00, posted by hand at 15:00 without a clear answer."""
        now, start = time.time(), mock.Mock(return_value="j")
        for there in (True, False):
            for asked, posts in ((now - 5000, not there), (now - 1, True)):           # (asked for after that try: its own post)
                start.reset_mock()
                S.write_json(self.out / "instagram.json", {"v": [{"at": now - 100, "maybe": True}]})
                schedule.save({"items": [{"id": "p1", "video": "v", "platform": "instagram", "at": now + 900, "status": "waiting", "made": now - 9000, "asked": asked, "spec": {}}]})
                waits = schedule_web.answer("v", "instagram", there, now - 100)
                self.assertEqual(waits, now + 900 if not there and asked < now - 100 else None)
                schedule.tick(start, mock.Mock(return_value=None), now=now + 1000)
                self.assertEqual(start.called, posts, (there, asked))

    def test_another_time_on_an_old_page(self):
        now = time.time()
        h = mock.Mock(path="/api/schedule/p1")
        h.body_json.return_value = {"at": now + 999}
        for status in ("failed", "missed"):
            self.failed([{"at": now}], status=status)               # posted by hand since
            with self.assertRaises(ValueError):
                schedule_web.handle(h, "PUT", ["p1"])
            self.assertEqual(schedule.items()[0]["status"], status)
        for status, recs in (("waiting", [{"at": now}]), ("failed", [])):      # (moving one that waits stays yours)
            self.failed(recs, status=status)
            schedule_web.handle(h, "PUT", ["p1"])
            self.assertEqual(schedule.items()[0]["at"], now + 999)

    def test_no_answer_while_it_is_being_posted(self):
        self.failed([{"at": time.time(), "maybe": True}])
        with mock.patch.object(SV, "JOBS", {"j": mock.Mock(kind="instagram", status="running", cmd=["py", "-u", "igpost.py", "v"])}), self.assertRaises(ValueError):
            schedule_web.answer("v", "instagram", False)
        self.assertTrue(json.loads((self.out / "instagram.json").read_text())["v"][0]["maybe"])
        with self.assertRaises(ValueError):
            schedule_web.answer("v", "../x", True)

    def test_the_check_and_the_put_back_are_one(self):
        self.gone()
        seen = []
        with mock.patch.object(schedule, "put_back", side_effect=lambda i: seen.append(schedule_web._PREP_LOCK.locked())), \
                mock.patch.object(schedule_web, "_job_for", side_effect=lambda *a: seen.append(schedule_web._PREP_LOCK.locked())):
            schedule_web.put_back("p1")
        self.assertEqual(seen, [True, True])
        self.assertFalse(schedule_web._PREP_LOCK.locked())

    def test_a_direct_post_sees_the_one_that_came_back(self):
        import ttpost
        self.patch((SV, "ROOT", self.root), (SV, "OUTPUT", self.out), (SV, "JOBS", {}), (schedule, "sending", mock.Mock()), (ttpost, "approved", lambda key, b: {"direct": True}))
        (self.out / "v.mp4").write_bytes(b"v")
        self.gone(platform="tiktok", spec={"direct": True})
        h = mock.Mock()
        h.body_json.return_value = {"video": "v", "direct": True}
        with mock.patch.object(SV, "submit", side_effect=lambda j: self.assertTrue(schedule_web._PREP_LOCK.locked()) or j) as submit, \
                mock.patch.object(SV, "Job"):
            W.handle(h, "POST", ["tiktok", "post"])
            submit.assert_called_once()
            schedule_web.put_back("p1")
            with self.assertRaises(ValueError):
                W.handle(h, "POST", ["tiktok", "post"])
            submit.assert_called_once()

    def test_only_a_deleted_one(self):
        schedule.save({"items": []})
        with self.assertRaises(ValueError):
            schedule.put_back("p1")


class Ideas(Case):
    def setUp(self):
        super().setUp()
        self.patch((ideas, "DIR", self.root), (ideas, "DB", self.root / "ideas.json"))
        ideas.save({"fetched": 5, "ideas": [{"id": "a", "starred": True}, {"id": "b"}]})

    def test_they_come_back_under_the_new_ones(self):
        n, name = ideas.clear()
        ideas.save({"fetched": 9, "ideas": [{"id": "new"}, {"id": "b", "hidden": True}]})
        self.assertEqual((n, ideas.put_back(name)), (2, 1))
        db = ideas.load()
        self.assertEqual((db["fetched"], db["ideas"]), (9, [{"id": "new"}, {"id": "b", "hidden": True}, {"id": "a", "starred": True}]))
        self.assertEqual(ideas.put_back(name), 0)                 # pressed twice

    def test_an_empty_list_takes_no_place_in_the_trash(self):
        ideas.clear()
        self.assertEqual(ideas.clear(), (0, ""))
        self.assertEqual(len(list((self.root / ".trash").iterdir())), 1)

    def test_only_a_list_from_the_trash(self):
        ideas.clear()
        (self.root / "ideas-20261231-120000.json").write_text("{}")
        for name in ("", "../ideas.json", "ideas-20261231-120000.json", "../ideas-20261231-120000.json"):
            with self.assertRaises(ValueError):
                ideas.put_back(name)


if __name__ == "__main__":
    unittest.main()
