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
