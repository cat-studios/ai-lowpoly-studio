"""The one reader of the studio's own JSON lists (settings.read_json): a busy file is never "empty", a broken one is
kept.  python -m unittest discover tests"""
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
sys.path.insert(0, str(ROOT / "web"))
import ideas  # noqa: E402
import igpost  # noqa: E402
import igreply  # noqa: E402
import schedule  # noqa: E402
import settings as S  # noqa: E402
import stats  # noqa: E402


class Reader(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.f = Path(self.tmp.name) / "list.json"

    def test_missing_is_the_default_and_never_shared(self):
        default = {"a": []}
        S.read_json(self.f, default)["a"].append(1)
        self.assertEqual(S.read_json(self.f, default), {"a": []})

    def test_a_busy_file_is_read_again(self):
        self.f.write_text('{"a": [1]}', encoding="utf-8")
        real, tries = Path.read_bytes, []

        def busy(path, *a, **k):
            tries.append(1)
            if len(tries) < 4:
                raise PermissionError("in use")
            return real(path, *a, **k)
        with mock.patch.object(Path, "read_bytes", busy), mock.patch.object(S.time, "sleep"):
            self.assertEqual(S.read_json(self.f, {}), {"a": [1]})

    def test_always_busy_is_an_error_not_empty(self):
        self.f.write_text("{}", encoding="utf-8")
        with mock.patch.object(Path, "read_bytes", side_effect=PermissionError("in use")), mock.patch.object(S.time, "sleep"):
            with self.assertRaises(PermissionError):
                S.read_json(self.f, {})

    def test_a_broken_file_is_kept_once(self):
        for bad in ('{"a": [1', "[]", ""):
            with self.subTest(bad), mock.patch("builtins.print"):
                self.f.write_text(bad, encoding="utf-8")
                for _ in range(3):
                    self.assertEqual(S.read_json(self.f, {"a": []}), {"a": []})
                with self.assertRaises(S.BrokenFile):
                    S.read_json(self.f, {}, must=True)
                kept = list(self.f.parent.glob("list.broken-*.json"))
                self.assertEqual([k.read_text(encoding="utf-8") for k in kept], [bad])
                kept[0].unlink()


class Stores(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.f = Path(self.tmp.name) / "x.json"
        self.f.write_text('{"half', encoding="utf-8")

    def test_lists_that_stop_a_second_post_refuse_to_look_empty(self):
        for mod in (igreply, igpost, schedule):
            with self.subTest(mod.__name__), mock.patch.object(mod, "STORE", self.f), mock.patch("builtins.print"):
                with self.assertRaises(S.BrokenFile):
                    mod.load()
        self.assertEqual(self.f.read_text(encoding="utf-8"), '{"half')

    def test_stats_and_ideas_go_on_with_a_copy_kept(self):
        with mock.patch.object(stats, "STORE", self.f), mock.patch.object(ideas, "DB", self.f), mock.patch("builtins.print"):
            self.assertEqual(stats.load()["videos"], {})
            self.assertEqual(ideas.load()["ideas"], [])
            stats.update("v", {"views": 5})
        self.assertEqual([k.read_text(encoding="utf-8") for k in self.f.parent.glob("x.broken-*.json")], ['{"half'])


class SlowWork(unittest.TestCase):
    """What changes while the AI or Postiz takes its time stays."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        for obj, name, f in ((stats, "STORE", "s.json"), (ideas, "DB", "i.json"), (ideas, "DIR", "")):
            p = mock.patch.object(obj, name, Path(self.tmp.name) / f)
            p.start()
            self.addCleanup(p.stop)

    def test_facebook_numbers(self):
        import fbpost

        def call(method, path, token, **k):
            stats.update("other", {"views": 7})               # typed in meanwhile
            return {"likes": {"summary": {"total_count": 3}}}
        with mock.patch.object(fbpost, "load", return_value={"v": [{"video_id": "V"}]}), \
                mock.patch.object(fbpost, "page_token", return_value=("P", "Page", "t")), \
                mock.patch.object(fbpost, "call", side_effect=call):
            stats.fetch_facebook(log=lambda *a: None)
        v = stats.load()["videos"]
        self.assertEqual((v["other"]["views"], v["v"]["fb"]["likes"]), (7, 3))

    def test_postiz_numbers(self):
        import postiz
        stats.save({"videos": {"v": {"pz": {"facebook": {"post": "p1"}}}}, "posts": []})

        def req(method, path, **k):
            if path.startswith("/posts"):
                return {"posts": [{"id": "p1", "state": "PUBLISHED", "releaseURL": "u"}]}
            stats.update("other", {"views": 7})
            return [{"label": "Likes", "total": 4}]
        with mock.patch.object(postiz, "_req", side_effect=req), mock.patch.object(stats, "_video_titles", return_value={}):
            self.assertEqual(stats.fetch_postiz(log=lambda *a: None), 1)
        v = stats.load()["videos"]
        self.assertEqual((v["other"]["views"], v["v"]["fb"]["likes"], v["v"]["pz"]["facebook"]["state"]), (7, 4, "PUBLISHED"))

    def ask(self, parts, body, **kw):
        import ideas_web
        h = mock.Mock(body_json=lambda: body, send_json=lambda d, s=200: d)
        return ideas_web.handle(h, "POST", parts, submit=None, Job=None, root=None, jobs={})

    def test_titles_and_made_up_ideas(self):
        db = {"fetched": 1, "ideas": []}
        it = ideas.add(db, {"topic": "Volcano"})
        ideas.save(db)

        def slow(*a, **k):
            ideas.mark_used(it["id"], "ep1")
            return ["A title"]
        with mock.patch("llm.generate_titles", side_effect=slow), mock.patch.object(S, "load_character", return_value={}):
            self.ask([it["id"], "titles"], {})
        got = ideas.load()["ideas"][0]
        self.assertEqual((got["used"], got["titles"]), (["ep1"], ["A title"]))

        def invent(*a, **k):
            ideas.mark_used(it["id"], "ep2")
            return [{"topic": "Cheese"}]
        with mock.patch.object(ideas, "invent", side_effect=invent):
            self.ask(["generate"], {})
        self.assertEqual({i["topic"]: i["used"] for i in ideas.load()["ideas"]}, {"Volcano": ["ep1", "ep2"], "Cheese": []})


if __name__ == "__main__":
    unittest.main()
