"""The job panel's controls (2026-12-04): move a waiting job, take it out of line, pause / resume / stop a running one
(its whole process tree - a render's Blender and ffmpeg are children of the job's Python)."""
import os
import subprocess
import sys
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "web"))
import logs      # noqa: E402
import proctree  # noqa: E402
import server    # noqa: E402

logs.setup()     # a fresh clone has no logs/jobs yet (the server makes it at its start)

# a job printing a number every 50 ms, through a child process (so a tree of two)
CHILD = "import time\nfor i in range(400):\n    print(i, flush=True)\n    time.sleep(0.05)\n"
PARENT = f"import subprocess, sys\nsubprocess.run([sys.executable, '-c', {CHILD!r}])\n"


def alive(pid):
    if os.name == "nt":
        out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True).stdout
        return str(pid) in out
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


class Line(unittest.TestCase):
    """A lane no worker watches, so jobs stay in line while we move them."""
    def setUp(self):
        self.lane = []
        server.LANES["test"] = self.lane
        p = mock.patch.object(server, "lane_of", lambda job: "test")
        p.start()
        self.addCleanup(p.stop)
        self.addCleanup(server.LANES.pop, "test", None)
        self.jobs = [server.Job("other", f"job {i}", ["x"]) for i in range(4)]
        self.lane.extend(self.jobs)

    def titles(self):
        return [j.title for j in self.lane]

    def test_move(self):
        a, b, c, d = self.jobs
        self.assertEqual(server.queue_place(c), 3)
        server.move_job(c, "first")
        self.assertEqual(self.titles(), ["job 2", "job 0", "job 1", "job 3"])
        server.move_job(c, "up")                             # already first: stays
        server.move_job(a, "down")
        self.assertEqual(self.titles(), ["job 2", "job 1", "job 0", "job 3"])
        server.move_job(b, "last")
        self.assertEqual(self.titles(), ["job 2", "job 0", "job 3", "job 1"])
        with self.assertRaises(ValueError):
            server.move_job(a, "sideways")

    def test_remove_from_line(self):
        b = self.jobs[1]
        server.stop_job(b)
        self.assertNotIn(b, self.lane)
        self.assertEqual((b.status, b.stopped), ("failed", True))   # failed, so batch / series waiting on it move on
        self.assertIsNone(server.queue_place(b))
        with self.assertRaises(ValueError):
            server.move_job(b, "first")
        d = b.to_dict()
        self.assertTrue(d["stopped"])
        self.assertIsNone(d["place"])


class Tree(unittest.TestCase):
    def test_tree_from_pairs(self):
        pairs = [(10, 1), (11, 10), (12, 11), (13, 10), (20, 1), (0, 0)]
        self.assertEqual(proctree.tree(10, pairs), [10, 11, 13, 12])


@unittest.skipUnless(os.name == "nt", "the job tree controls are for Windows (where the studio runs)")
class Running(unittest.TestCase):
    def start(self):
        job = server.Job("other", "counting", [sys.executable, "-c", PARENT])
        t = threading.Thread(target=server.run_job, args=(job,), daemon=True)
        t.start()
        for _ in range(100):
            if len(job.log) > 3:
                break
            time.sleep(0.05)
        self.assertGreater(len(job.log), 3, "the job never printed")
        return job, t

    def test_pause_resume_stop(self):
        job, t = self.start()
        kids = proctree.tree(job.proc.pid)
        self.assertGreaterEqual(len(kids), 2)                  # the job and the child it started
        server.pause_job(job, True)
        time.sleep(0.3)
        n = len(job.log)
        time.sleep(0.5)
        self.assertEqual(len(job.log), n)                      # paused: the child prints nothing
        self.assertTrue(job.to_dict()["paused"])
        server.pause_job(job, False)
        time.sleep(0.5)
        self.assertGreater(len(job.log), n + 2)                # carries on
        d = job.to_dict()
        self.assertFalse(d["paused"])
        self.assertGreater(d["paused_for"], 0.4)
        server.pause_job(job, True)                            # stopping a paused job works too
        server.stop_job(job)
        t.join(10)
        self.assertFalse(t.is_alive())
        self.assertEqual((job.status, job.stopped), ("failed", True))
        time.sleep(0.3)
        self.assertFalse(any(alive(p) for p in kids), "a process of the job survived the stop")

    def test_pause_needs_running(self):
        with self.assertRaises(ValueError):
            server.pause_job(server.Job("other", "waiting", ["x"]), True)


if __name__ == "__main__":
    unittest.main()
