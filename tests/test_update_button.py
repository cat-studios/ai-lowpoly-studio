"""⬇ Update and restart (web/update_web.py, POST /api/server/update): real git repos in a temp folder, no network, the
restart mocked.  python -m unittest discover tests"""
import subprocess
import sys
import tempfile
import threading
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "web"))
sys.path.insert(0, str(ROOT / "pipeline"))
import server  # noqa: E402
import update_web  # noqa: E402


def git(folder, *args):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false",
                           *args], cwd=folder, check=True, capture_output=True, text=True).stdout.strip()


def commit(folder, name, text, subject):
    (folder / name).write_text(text, encoding="utf-8")
    git(folder, "add", name)
    git(folder, "commit", "-m", subject)


class Update(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.dev, self.app = self.tmp / "dev", self.tmp / "app"
        git(self.tmp, "init", "--bare", "-b", "main", "origin.git")
        git(self.tmp, "clone", "origin.git", "dev")
        git(self.dev, "checkout", "-B", "main")
        (self.dev / ".gitignore").write_text("config/\n", encoding="utf-8")
        git(self.dev, "add", ".gitignore")
        commit(self.dev, "a.txt", "one", "first")
        git(self.dev, "push", "origin", "main")
        git(self.tmp, "clone", "origin.git", "app")
        self.restarted = threading.Event()
        for name, value in (("ROOT", self.app), ("JOBS", {}), ("restart_app", self.restarted.set)):
            p = mock.patch.object(server, name, value)
            p.start()
            self.addCleanup(p.stop)

    def publish(self, *subjects):
        for s in subjects:
            commit(self.dev, "a.txt", s, s)
        git(self.dev, "push", "origin", "main")

    def call(self, method="POST", body=None):
        """(status, answer) of /api/server/update."""
        got = []
        h = types.SimpleNamespace(body_json=lambda: body or {}, wfile=mock.Mock(),
                                  send_json=lambda data, status=200: got.append((status, data)),
                                  fail=lambda msg, status=400: got.append((status, {"error": msg})))
        try:
            server.Handler.api(h, method, ["server", "update"])
        except ValueError as exc:                    # Handler.route answers these with fail()
            h.fail(str(exc))
        self.assertEqual(len(got), 1)
        return got[0]

    def refused(self, *words):
        """GET gives the reason, POST refuses with it; nothing moved, no restart."""
        before = git(self.app, "rev-parse", "HEAD")
        reason = self.call("GET")[1]["reason"]
        status, answer = self.call()
        self.assertEqual(status, 400)
        for w in words:
            self.assertIn(w, reason)
            self.assertIn(w, answer["error"])
        self.assertEqual(git(self.app, "rev-parse", "HEAD"), before)
        self.assertFalse(self.restarted.wait(0.2))

    def test_behind_by_two_lists_both_and_pulls(self):
        self.publish("second", "third")
        _, st = self.call("GET")
        self.assertEqual((st["branch"], st["behind"], st["changes"], st["reason"]), ("main", 2, ["third", "second"], ""))
        self.assertEqual(git(self.app, "rev-parse", "--short", "HEAD"), st["commit"])
        status, answer = self.call()
        self.assertEqual((status, answer["updated"]), (200, 2))
        self.assertEqual((self.app / "a.txt").read_text(encoding="utf-8"), "third")
        self.assertTrue(self.restarted.wait(5))

    def test_at_most_15_subjects(self):
        self.publish(*[f"c{i}" for i in range(17)])
        st = self.call("GET")[1]
        self.assertEqual((st["behind"], len(st["changes"]), st["changes"][0]), (17, 15, "c16"))

    def test_up_to_date_no_restart(self):
        self.assertEqual(self.call("GET")[1]["behind"], 0)
        status, answer = self.call()
        self.assertEqual((status, answer["updated"]), (200, 0))
        self.assertFalse(self.restarted.wait(0.2))

    def test_changed_tracked_file_is_named(self):
        self.publish("second")
        (self.app / "a.txt").write_text("mine", encoding="utf-8")
        self.refused("a.txt")
        self.assertEqual((self.app / "a.txt").read_text(encoding="utf-8"), "mine")

    def test_untracked_and_ignored_files_are_fine(self):
        self.publish("second")
        (self.app / "config").mkdir()
        (self.app / "config" / "settings.json").write_text("{}", encoding="utf-8")
        (self.app / "notes.txt").write_text("mine", encoding="utf-8")
        self.assertEqual(self.call()[1]["updated"], 1)
        self.assertTrue((self.app / "config" / "settings.json").exists() and (self.app / "notes.txt").exists())

    def test_local_commit_refused(self):
        self.publish("second")
        commit(self.app, "b.txt", "b", "my own")
        self.refused("1 commit")

    def test_wrong_branch_refused(self):
        self.publish("second")
        git(self.app, "checkout", "-b", "other")
        self.refused("other", "main")

    def test_not_a_checkout_or_no_git(self):
        with mock.patch.object(server, "ROOT", self.tmp):
            self.assertIn("git clone", self.call("GET")[1]["reason"])
            self.assertEqual(self.call()[0], 400)
        with mock.patch.object(update_web.subprocess, "Popen", side_effect=FileNotFoundError):
            self.assertIn("installed", self.call("GET")[1]["reason"])

    def test_jobs_running_need_force(self):
        self.publish("second")
        server.JOBS["x"] = types.SimpleNamespace(status="running")
        status, answer = self.call()
        self.assertEqual(status, 409)
        self.assertIn("Restart anyway?", answer["error"])
        self.assertFalse(self.restarted.wait(0.2))
        self.assertEqual(self.call(body={"force": True})[1]["updated"], 1)
        self.assertTrue(self.restarted.wait(5))

    def test_pull_fails_no_restart(self):
        commit(self.dev, "new.txt", "theirs", "adds new.txt")
        git(self.dev, "push", "origin", "main")
        (self.app / "new.txt").write_text("mine", encoding="utf-8")      # untracked: git won't write over it
        status, answer = self.call()
        self.assertEqual(status, 400)
        self.assertIn("new.txt", answer["error"])
        self.assertEqual((self.app / "new.txt").read_text(encoding="utf-8"), "mine")
        self.assertFalse(self.restarted.wait(0.2))

    def test_origin_out_of_reach(self):
        (self.tmp / "origin.git").rename(self.tmp / "gone.git")
        self.refused("from GitHub")


if __name__ == "__main__":
    unittest.main()
