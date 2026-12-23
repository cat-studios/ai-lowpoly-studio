"""Idle auto-make (web/server.py idle_ready): no daily limit since 2026-11-27 (a cap of 3 stopped it at 3 overnight),
a pause on low disk or while no AI answers, and a browser that hangs up.  python -m unittest discover tests"""
import contextlib
import socket
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "web"))
sys.path.insert(0, str(ROOT / "pipeline"))
import llm  # noqa: E402
import server  # noqa: E402
import settings as S  # noqa: E402

ON = {"on": True}
NOW = 1_000_000.0


def job(status, ended=None):
    return types.SimpleNamespace(status=status, ended=ended)


class IdleReady(unittest.TestCase):
    def test_on_and_free_makes_a_batch_any_number_of_times(self):
        done = [job("done", NOW - 3600) for _ in range(40)]          # 40 earlier batches today: no limit
        self.assertEqual(server.idle_ready(ON, done, 200.0), "")

    def test_waits_only_while_something_runs(self):
        self.assertEqual(server.idle_ready(ON, [job("running")], 200.0), "busy")
        self.assertEqual(server.idle_ready(ON, [job("done", NOW - 1)], 200.0), "")   # no quiet wait

    def test_off_and_low_disk(self):
        self.assertEqual(server.idle_ready({"on": False}, [], 200.0), "off")
        self.assertEqual(server.idle_ready(ON, [], server.IDLE_MIN_FREE_GB - 1), "low disk")

    def test_state_starts_at_once(self):
        st = server.idle_state(ON, [], 200.0)          # no wait
        self.assertEqual((st["why"], st["on"]), ("", True))
        self.assertEqual(server.idle_state({"on": False}, [], 200.0)["on"], False)

    def test_no_ai_comes_last(self):
        self.assertEqual(server.idle_ready(ON, [], 200.0, ai=False), "no AI")
        self.assertEqual(server.idle_ready({"on": False}, [], 200.0, ai=False), "off")
        self.assertEqual(server.idle_ready(ON, [job("running")], 200.0, ai=False), "busy")
        self.assertEqual(server.idle_ready(ON, [], 1.0, ai=False), "low disk")


class IdleRound(unittest.TestCase):
    def setUp(self):
        self.cfg, self.jobs = {"idle": {"on": True}}, {}
        self.up = mock.Mock(return_value=False)
        for p in (mock.patch.object(S, "load_settings", lambda: self.cfg), mock.patch.object(server, "JOBS", self.jobs),
                  mock.patch.object(server.shutil, "disk_usage", return_value=mock.Mock(free=500e9)),
                  mock.patch.object(server, "IDLE", {"ai": True, "said": ""}), mock.patch("llm.writer_up", self.up),
                  mock.patch("weekly.state", return_value={}), mock.patch("weekly.save_state")):
            p.start()
            self.addCleanup(p.stop)
        self.run_batch = mock.patch.object(server, "run_idle_batch").start()
        self.event = mock.patch.object(server.logs, "event").start()
        self.addCleanup(mock.patch.stopall)

    def why(self):
        calls = self.up.call_count
        why = server.idle_info()["why"]
        self.assertEqual(self.up.call_count, calls)        # the page never waits for the network
        return why

    def test_switched_off_while_the_ai_is_asked(self):
        def off():
            self.cfg = {"idle": {"on": False}}
            return True
        self.up.side_effect = off
        server.idle_round()
        self.run_batch.assert_not_called()

    def test_no_ai_pauses_once_and_goes_on_by_itself(self):
        self.assertEqual(self.why(), "")                   # just started: not known yet
        for _ in range(3):
            server.idle_round()
        self.run_batch.assert_not_called()
        self.assertEqual(self.event.call_count, 1)
        self.assertIn("start Ollama", self.event.call_args[0][0])
        self.assertEqual(self.why(), "no AI")
        self.up.return_value = True
        server.idle_round()
        self.assertEqual((self.run_batch.call_count, self.why()), (1, ""))
        self.up.return_value = False                       # a new pause is said again
        server.idle_round()
        self.assertEqual(self.event.call_count, 2)

    def test_an_old_answer_is_forgotten(self):
        for on, jobs in ((False, {}), (True, {"a": job("running")})):
            self.cfg["idle"]["on"] = True
            self.jobs.clear()
            server.idle_round()
            self.assertEqual(self.why(), "no AI")
            self.cfg["idle"]["on"] = on
            self.jobs.update(jobs)
            asked = self.up.call_count
            server.idle_round()
            self.assertEqual(self.up.call_count, asked)    # only asked when a round would start
            self.cfg["idle"]["on"] = True
            self.jobs.clear()
            self.assertEqual(self.why(), "")
        self.assertEqual(self.event.call_count, 1)


class WriterUp(unittest.TestCase):
    def up(self, local=True, cloud=None, big=None, models=()):
        """(can it write, was this PC's Ollama asked)"""
        here = mock.Mock(side_effect=models if isinstance(models, Exception) else [models])
        with mock.patch.object(S, "load_settings", return_value={"ai": {"local": local}, "ollama": {"url": "http://main", "model": "m"}}), \
                mock.patch.object(llm, "_openrouter_for", return_value=cloud), \
                mock.patch.object(llm, "_remote_for", return_value=big), mock.patch.object(llm, "list_models", here):
            return llm.writer_up(), here.called

    def test_the_four_ways(self):
        self.assertEqual(self.up(cloud=("key", "m"), local=False), (True, False))
        self.assertEqual(self.up(local=False, models=[{"name": "m"}]), (False, False))
        self.assertEqual(self.up(big=("http://big", "m")), (True, False))
        self.assertEqual(self.up(models=[{"name": "m"}]), (True, True))
        self.assertEqual(self.up(models=OSError("refused")), (False, True))
        self.assertEqual(self.up(models=[]), (False, True))           # it answers, but nothing can write
        self.assertEqual(self.up(models=[{"name": "other:4b"}]), (False, True))      # the writer's model is missing
        self.assertEqual(self.up(models=[{"name": "m:latest"}]), (True, True))


class HangUp(unittest.TestCase):
    def ask(self, api, gone):
        """One request through the real Handler; gone: every write to the client fails. -> (logs mock, the answer)"""
        ours, theirs = socket.socketpair()
        real = server.Handler.setup

        def setup(h):
            with mock.patch("socketserver._SocketWriter.write", side_effect=ConnectionAbortedError(10053, "gone")) if gone \
                    else contextlib.nullcontext():
                real(h)
        with ours, theirs, mock.patch.object(server.Handler, "api", api), mock.patch.object(server.Handler, "setup", setup), \
                mock.patch.object(server, "current_pin", return_value=""), mock.patch.object(server, "logs") as log:
            theirs.sendall(b"GET /api/x HTTP/1.0\r\nHost: localhost\r\n\r\n")
            server.Handler(ours, ("127.0.0.1", 5), None)
            ours.close()
            return log, b"" if gone else theirs.recv(65536)

    def test_a_browser_that_hung_up_is_one_quiet_line(self):
        for api in (lambda h, *a: h.send_json({"ok": True}), lambda h, *a: h.fail("no"), mock.Mock(side_effect=ValueError("bad"))):
            log, _ = self.ask(api, gone=True)
            log.error.assert_not_called()
            self.assertEqual(log.event.call_count, 1)

    def test_our_own_call_that_failed_is_an_error(self):
        for exc in (ConnectionResetError(10054, "Ollama"), ConnectionAbortedError(10053, "ComfyUI")):
            log, answer = self.ask(mock.Mock(side_effect=exc), gone=False)
            self.assertEqual((log.error.call_count, log.event.call_count), (1, 0))
            self.assertIn(b" 500 ", answer.split(b"\r\n")[0])


if __name__ == "__main__":
    unittest.main()
