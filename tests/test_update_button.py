"""⬇ Update and restart (web/update_web.py, POST /api/server/update): real git repos in a temp folder, no network, the
restart mocked.  python -m unittest discover tests"""
import subprocess
import sys
import tempfile
import threading
import time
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
        for name in ("RUNNING", "PULLED"):           # what this process remembers
            p = mock.patch.object(update_web, name, "")
            p.start()
            self.addCleanup(p.stop)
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
        with mock.patch.dict(server.ASKED, {1: time.monotonic() - 60}):     # somebody has a script written: no job
            self.assertEqual(self.call()[0], 409)
        server.JOBS["x"] = types.SimpleNamespace(status="running")
        status, answer = self.call()
        self.assertEqual(status, 409)
        self.assertIn("Restart anyway?", answer["error"])
        self.assertFalse(self.restarted.wait(0.2))
        self.assertEqual(self.call(body={"force": True})[1]["updated"], 1)
        self.assertTrue(self.restarted.wait(5))

    def test_never_writes_over_a_file_of_yours(self):
        """git pull replaces an ignored file without a word when the new version brings one at that path."""
        with open(self.app / ".git" / "info" / "exclude", "a", encoding="utf-8") as fh:
            fh.write("\nsets/\n")
        for repo, text in ((self.dev, "theirs"), (self.app, "mine")):
            (repo / "sets").mkdir()
            (repo / "sets" / "x.json").write_text(text, encoding="utf-8")
        git(self.dev, "mv", "a.txt", "moved.txt")                        # a rename brings a new path too
        git(self.dev, "add", "sets/x.json")
        git(self.dev, "commit", "-m", "adds both")
        git(self.dev, "push", "origin", "main")
        (self.app / "moved.txt").write_text("mine", encoding="utf-8")
        self.refused("sets/x.json", "moved.txt")
        for f in ("sets/x.json", "moved.txt"):
            self.assertEqual((self.app / f).read_text(encoding="utf-8"), "mine")

    def test_pull_fails_no_restart(self):
        self.publish("second")
        (self.app / ".git" / "index.lock").touch()                       # another git is busy: pull stops at once
        status, answer = self.call()
        self.assertEqual(status, 400)
        self.assertIn("as it was", answer["error"])
        self.assertFalse(self.restarted.wait(0.2))
        self.assertNotIn("halfway", answer["error"])                     # git refused before touching anything
        self.assertNotIn("halfway", self.call("GET")[1]["reason"])

    @unittest.skipUnless(sys.platform == "win32", "only Windows keeps an open file from being replaced")
    def test_pull_stops_halfway(self):
        commit(self.dev, "b.txt", "one", "b")
        git(self.dev, "push", "origin", "main")
        git(self.app, "pull", "origin", "main")
        commit(self.dev, "a.txt", "new", "a and b")
        commit(self.dev, "a_new.txt", "new", "a new file")
        commit(self.dev, "b.txt", "new", "b too")
        git(self.dev, "push", "origin", "main")
        with open(self.app / "b.txt", encoding="utf-8"):
            status, answer = self.call()
        self.assertEqual(status, 400)
        for words in ("halfway", "a.txt", "a_new.txt", "git reset --hard origin/main", "Restart the app", "start-studio.bat"):
            self.assertIn(words, answer["error"])
        self.assertNotIn("as it was", answer["error"])
        self.assertFalse(self.restarted.wait(0.2))
        self.assertEqual((self.app / "a.txt").read_text(encoding="utf-8"), "new")      # nothing put back by itself
        self.refused("halfway", "git reset --hard origin/main")                       # remembered, not "you changed files"
        git(self.app, "reset", "--hard", "origin/main")                               # the steps the message gives
        st = self.call("GET")[1]
        self.assertEqual((st["reason"], st["behind"]), ("", 0))
        (self.app / "a.txt").write_text("mine", encoding="utf-8")
        self.assertIn("were changed", self.call("GET")[1]["reason"])                  # forgotten once repaired

    def test_leftover_lock_is_halfway(self):
        self.publish("second")
        real = update_web._git

        def killed(root, *args, **kw):
            if args[0] == "pull":
                (root / ".git" / "index.lock").touch()
                raise ValueError("git pull took longer than 120 seconds.")
            return real(root, *args, **kw)
        with mock.patch.object(update_web, "_git", killed):
            answer = self.call()[1]
        self.assertIn("halfway", answer["error"])
        self.assertIn("index.lock", answer["error"])

    def test_browser_gone_still_restarts(self):
        self.publish("second")
        h = types.SimpleNamespace(body_json=dict, wfile=mock.Mock(), fail=mock.Mock(),
                                  send_json=mock.Mock(side_effect=ConnectionAbortedError))
        with self.assertRaises(ConnectionAbortedError):
            server.Handler.api(h, "POST", ["server", "update"])
        self.assertTrue(self.restarted.wait(5))

    def test_job_starting_during_the_fetch(self):
        self.publish("second")
        before = git(self.app, "rev-parse", "HEAD")
        real = update_web._git

        def slow(root, *args, **kw):
            if args[0] == "fetch":
                server.JOBS["late"] = types.SimpleNamespace(status="queued")
            return real(root, *args, **kw)
        with mock.patch.object(update_web, "_git", slow):
            self.assertEqual(self.call()[0], 409)
        self.assertEqual(git(self.app, "rev-parse", "HEAD"), before)
        self.assertFalse(self.restarted.wait(0.2))

    def test_jobs_dont_matter_with_nothing_new(self):
        server.JOBS["x"] = types.SimpleNamespace(status="queued")
        self.assertEqual(self.call()[0], 200)
        self.assertFalse(self.restarted.wait(0.2))

    def test_second_click_while_restarting(self):
        self.publish("second")
        self.assertEqual(self.call()[1]["updated"], 1)
        self.assertTrue(self.restarted.wait(5))
        self.restarted.clear()
        self.assertTrue(self.call()[1]["restarting"])
        self.assertFalse(self.restarted.wait(0.2))                       # one restart, not two

    def test_pulled_by_hand_needs_a_restart(self):
        update_web.remember(self.app)
        self.assertFalse(self.call("GET")[1]["restart"])
        self.publish("second")
        git(self.app, "pull", "origin", "main")
        st = self.call("GET")[1]
        self.assertEqual((st["behind"], st["restart"]), (0, True))

    def test_origin_out_of_reach(self):
        (self.tmp / "origin.git").rename(self.tmp / "gone.git")
        self.refused("from GitHub")


if __name__ == "__main__":
    unittest.main()
