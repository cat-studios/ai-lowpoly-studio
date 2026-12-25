"""Gaming mode (web/gaming.py) and time limits that stand still during a pause (pipeline/awake.py).
python -m unittest discover tests"""
import os
import subprocess
import sys
import threading
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "web"))
sys.path.insert(0, str(ROOT / "pipeline"))
import awake  # noqa: E402
import gaming  # noqa: E402
import llm  # noqa: E402
import proctree  # noqa: E402
import server  # noqa: E402

STEAM = "C:\\Steam\\steamapps\\common\\"


def running(kind="render"):
    job = server.Job(kind, kind, ["x"])
    job.status, job.proc = "running", types.SimpleNamespace(pid=1)
    return job


class Finding(unittest.TestCase):
    def test_games_and_what_only_looks_like_one(self):
        known = {"c:\\games\\roblox\\v1\\robloxplayerbeta.exe", "c:\\mc\\javaw.exe"}
        for path, name in ((STEAM + "Sable\\bin\\Sable-Win64.exe", "Sable"),
                           ("C:\\games\\roblox\\v2\\RobloxPlayerBeta.exe", "RobloxPlayerBeta"),     # updated: another folder
                           ("RobloxPlayerBeta.exe", "RobloxPlayerBeta"),                               # Windows gave only its name
                           ("C:\\mc\\javaw.exe", "javaw"), ("C:\\other\\javaw.exe", ""),
                           ("C:\\Program Files\\Epic Games\\Launcher\\Epic.exe", ""),
                           (STEAM + "BongoCat\\BongoCat.exe", ""), (STEAM + "Blender\\blender.exe", ""),
                           ("C:\\Windows\\explorer.exe", "")):
            self.assertEqual(gaming.game_in([path], known), name, path)
        self.assertEqual(gaming.game_in([STEAM + "MyTool\\t.exe"], set(), "Other, mytool"), "")
        self.assertEqual(gaming.game_in([STEAM + "MyTool\\t.exe"], set(), " , "), "MyTool")

    @unittest.skipUnless(proctree.WINDOWS, "Windows only")
    def test_only_programs_with_a_window(self):
        me = Path(sys.executable).name.lower()
        for shown, want in (({os.getpid()}, [me]), (set(), [])):
            with mock.patch.object(proctree, "with_window", return_value=shown):
                self.assertEqual([p.rsplit("\\", 1)[-1].lower() for p in proctree.programs()], want)
        proctree.with_window(), gaming.known()              # the real ones answer without an error


class Mode(unittest.TestCase):
    def setUp(self):
        self.game, self.cfg, self.did = "", {"auto": True}, []
        self.jobs = [running(), running("youtube"), running("batch")]
        for p in (mock.patch.object(server, "JOBS", {j.id: j for j in self.jobs}),
                  mock.patch.object(gaming, "STATE", {"force": None, "game": "", "seen": 0.0, "held": set()}),
                  mock.patch.object(gaming, "find_game", lambda ignore="": self.game),
                  mock.patch.object(gaming, "free_card"), mock.patch.object(gaming.logs, "event"),
                  mock.patch.object(gaming.S, "load_settings", lambda: {"gaming": self.cfg}),
                  mock.patch.object(proctree, "suspend", lambda pid: self.did.append("freeze")),
                  mock.patch.object(proctree, "resume", lambda pid: self.did.append("go"))):
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(gaming.FREE.set)

    def paused(self):
        return [j.paused_by if j.paused_at else None for j in self.jobs]

    def test_a_game_freezes_and_its_end_carries_on(self):
        gaming.look(100)
        self.assertFalse(gaming.active())
        self.game = "Sable"
        gaming.look(105)
        self.assertEqual(self.paused(), ["game", None, "game"])                 # the upload goes on
        self.game = ""
        gaming.look(105 + gaming.WAIT - 1)
        self.assertTrue(gaming.active())                                        # not yet: it may only be restarting
        gaming.look(105 + gaming.WAIT)
        self.assertEqual((gaming.active(), self.paused()), (False, [None] * 3))
        self.assertEqual(self.did, ["freeze", "freeze", "go", "go"])

    def test_your_own_pause_and_resume_win(self):
        server.pause_job(self.jobs[0], True)
        self.game = "Sable"
        gaming.look(1)
        server.pause_job(self.jobs[2], False)                                   # you want this one now
        gaming.look(2)
        self.assertEqual(self.paused(), [None] * 3)
        self.assertIsNotNone(self.jobs[0].paused_at)
        gaming.switch(False)
        self.assertIsNotNone(self.jobs[0].paused_at)                            # yours stays paused
        self.assertIsNone(self.jobs[2].paused_at)

    def test_the_switch(self):
        gaming.switch(True)
        gaming.look(1000)
        self.assertTrue(gaming.active())                                        # by hand: no game needed
        gaming.switch(False)
        self.assertFalse(gaming.active())
        self.game = "Sable"
        gaming.look(2000)
        gaming.switch(False)
        gaming.look(2005)
        self.assertFalse(gaming.active())                                       # off for this game...
        self.game = ""
        gaming.look(2100)
        self.game = "Sable"
        gaming.look(2105)
        self.assertTrue(gaming.active())                                        # ...not for the next
        self.cfg = {"auto": False}
        gaming.look(2106)
        self.assertFalse(gaming.active())

    def test_what_waits_meanwhile(self):
        a, b = server.Job("render", "a", ["x"]), server.Job("tiktok", "b", ["x"])
        with mock.patch.object(server, "LANES", {"other": [a], "post": [b]}):
            gaming.switch(True)
            self.assertEqual((server.lane_of(a), server.lane_of(b)), ("render", "post"))    # never behind a frozen job
            self.assertTrue(a.to_dict()["held"])
            self.assertIs(server.next_job("post"), b)
            self.assertIsNone(server.next_job("other"))
            self.assertEqual(server.idle_ready({"on": True}, [], 200.0), "gaming")
            gaming.switch(False)
            self.assertIs(server.next_job("other"), a)

    def test_auto_makes_ai_waits_yours_does_not(self):
        gaming.switch(True)
        asked = []

        def ask(hold):
            llm.HOLD.set(hold)
            llm._chat_routed("http://127.0.0.1:11434", {"model": "m"})
            asked.append(hold)
        with mock.patch.object(llm, "_openrouter_for", return_value=None), mock.patch.object(llm, "local_on", return_value=True), \
                mock.patch.object(llm, "_remote_for", return_value=None), mock.patch.object(llm, "_chat_once", return_value={}):
            for hold in (lambda: gaming.hold(self.jobs[2].id), None):
                t = threading.Thread(target=ask, args=(hold,), daemon=True)
                t.start()
                t.join(0.5)
                if hold:
                    batch = t
            self.assertEqual(asked, [None])
            server.pause_job(self.jobs[2], False)                               # you want this batch now
            batch.join(5)
        self.assertEqual(len(asked), 2)


    def test_a_stopped_batch_asks_the_ai_nothing_more(self):
        gaming.switch(True)
        self.jobs[2].status, self.jobs[2].paused_at = "failed", None
        with self.assertRaises(RuntimeError):
            gaming.hold(self.jobs[2].id)
        self.assertEqual(server.lane_of(server.Job("cover", "c", ["x"])), "post")      # a post waits for the cover before it


class Awake(unittest.TestCase):
    def test_a_long_gap_counts_little(self):
        now = [1000.0]
        with mock.patch.object(awake.time, "time", lambda: now[0]), mock.patch.dict(awake._T, last=None, total=0.0):
            t0 = awake.clock()
            now[0] += 20
            self.assertEqual(awake.clock() - t0, 20)
            now[0] += 5 * 3600                                                  # a game
            self.assertEqual(awake.clock() - t0, 20 + awake.GAP)

    def test_run(self):
        r = awake.run([sys.executable, "-c", "print('hi')"], timeout=60, text=True)
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "hi"))
        with self.assertRaises(subprocess.TimeoutExpired):
            awake.run([sys.executable, "-c", "import time; time.sleep(30)"], timeout=1)


if __name__ == "__main__":
    unittest.main()
