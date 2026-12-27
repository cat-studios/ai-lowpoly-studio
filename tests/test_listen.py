"""Gameplay: what is said around the moments counts (pipeline/listen.py, gameplay.heard). Whisper is never really started here."""
import json
import subprocess
import sys
import tempfile
import types
import unittest
import wave
from pathlib import Path
from unittest import mock

for _d in ("pipeline", "web", "tests"):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / _d))
import gamemedia  # noqa: E402
import gameplay as G  # noqa: E402
import listen  # noqa: E402
import llm  # noqa: E402
import run_episode as R  # noqa: E402
import studiotrace  # noqa: E402

RUN = G.awake.run


class Heard(unittest.TestCase):
    INFO = {"seconds": 600, "silent": False, "tracks": [{"index": 0, "title": ""}]}

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.work, self.calls, self.says, self.end = self.tmp / "listen", [], [], 0        # end = how the voice-venv ends
        self.cuts = []                                                     # how the cuts end, in turn: a code or an error (then 0)
        self.py = self.tmp / "python.exe"
        self.py.touch()
        for p in (mock.patch.object(R, "VOICE_PY", self.py), mock.patch.object(G.awake, "run", self.run_), mock.patch("builtins.print")):
            self.said = p.start()
            self.addCleanup(p.stop)

    def run_(self, args, timeout, **kw):
        self.calls.append((args, timeout))
        if args[0] == "ffmpeg":
            Path(args[-1]).write_bytes(b"sound")
            end = self.cuts.pop(0) if self.cuts else 0
            if isinstance(end, BaseException):
                raise end
            return subprocess.CompletedProcess(args, end, b"", b"")
        self.jobs = json.loads(Path(args[-1]).read_text(encoding="utf-8"))
        for job, text in zip(self.jobs, self.says):
            self.assertTrue(Path(job["wav"]).exists())
            Path(job["out"]).write_text(text if text.startswith("{") else json.dumps({"text": text}), encoding="utf-8")
        if isinstance(self.end, BaseException):
            raise self.end
        return subprocess.CompletedProcess(args, self.end, "", "Traceback:\nRuntimeError: he said Secret Name" if self.end else "")

    def heard(self, moments, **info):
        out = G.heard("x.mp4", moments, {**self.INFO, **info}, self.work)
        self.assertFalse(self.work.exists())
        self.assertNotIn("Secret", str(self.said.call_args_list))
        return out

    @staticmethod
    def moments(*scores):
        return [{"at": 100 * (k + 1), "score": s} for k, s in enumerate(scores)]

    def test_excited_words_count(self):
        for text, more in (("No way!", 1), ("Yes, yes. NO WAY, oh no", 1), ("Let’s go", 1), ("lets go", 1), ("Holy smoke", 1), ("we ride to Holyrood", 0),
                           ("a casino wayside", 0), ("nothing here, Secret Name", 0), ("", 0)):
            self.says = [text]
            self.assertEqual(self.heard(self.moments(3.0)), [{"at": 100, "score": 3.0 + more, "said": text}], text)
        for text in ("no way", "Oh my God", "what the", "Let's go!", "holy", "oh, no", "come on", "yes! yes"):
            self.says = [text]
            self.assertEqual(self.heard(self.moments(3.0))[0]["score"], 4.0, text)
        self.says = ["a " * 300 + "oh my god"]
        got = self.heard(self.moments(3.0))[0]
        self.assertEqual((got["score"], len(got["said"]) <= 200), (4.0, True))

    def test_the_best_is_first_again_and_achievements_stay_in_front(self):
        self.says = ["", "", "oh no"]
        got = self.heard([{"at": 50, "score": 0, "achievement": "A"}, *self.moments(3.0, 2.5)])
        self.assertEqual([m["at"] for m in got], [50, 200, 100])

    def test_not_listened_to_twice(self):
        self.says = ["no way", ""]
        once = self.heard(self.moments(3.0, 2.0))
        self.calls.clear()
        self.assertEqual(self.heard(json.loads(json.dumps(once))), once)
        self.assertEqual(self.calls, [])

    def test_nothing_to_listen_to_or_with(self):
        want = self.moments(3.0)
        self.assertEqual(self.heard(self.moments(3.0), silent=True), want)
        self.assertEqual(self.heard(self.moments(3.0), tracks=[]), want)
        self.py.unlink()
        self.work.mkdir()                                                  # what a stopped job left goes also then
        (self.work / "0.wav").touch()
        self.assertEqual(self.heard(self.moments(3.0)), want)
        self.assertEqual(self.calls, [])

    def test_a_crash_or_a_time_out_keeps_what_was_heard(self):
        for self.end in (1, subprocess.TimeoutExpired("x", 300), OSError("blocked")):
            self.says = []
            self.assertEqual(self.heard(self.moments(3.0, 2.0)), self.moments(3.0, 2.0))
            self.says = ["no way", '{"text": "ha']                         # stopped while it wrote the second
            self.assertEqual(self.heard(self.moments(3.0, 2.0)), [{"at": 100, "score": 4.0, "said": "no way"}, {"at": 200, "score": 2.0}])
        self.assertEqual(self.calls[-1][1], 300)

    def test_where_it_is_cut(self):
        self.heard([{"at": 1, "score": 2}, {"at": 100, "score": 1}])
        self.assertEqual([a[a.index("-ss") + 1:a.index("-ss") + 4] for a, _ in self.calls[:2]], [["0.000", "-t", "8"], ["97.000", "-t", "8"]])

    def test_a_cut_that_hangs_ends_only_the_cutting(self):
        self.cuts, self.says = [0, subprocess.TimeoutExpired("ffmpeg", 60)], ["no way"]
        self.assertEqual(self.heard(self.moments(3.0, 2.0, 1.0)), [{"at": 100, "score": 4.0, "said": "no way"}, *self.moments(3.0, 2.0, 1.0)[1:]])
        self.assertEqual(([a[0] for a, _ in self.calls], len(self.jobs)), (["ffmpeg", "ffmpeg", str(self.py)], 1))

    def test_no_cut_at_all_starts_no_whisper(self):
        for self.cuts in ([subprocess.TimeoutExpired("ffmpeg", 60)], [1, 1]):
            self.calls.clear()
            self.said.reset_mock()
            self.assertEqual(self.heard(self.moments(3.0, 2.0)), self.moments(3.0, 2.0))
            self.assertEqual(({a[0] for a, _ in self.calls}, self.said.call_count), ({"ffmpeg"}, 1))

    def test_a_failed_cut_is_not_listened_to(self):
        self.cuts, self.says = [1], ["oh no"]
        self.assertEqual(self.heard(self.moments(3.0, 2.5)), [{"at": 200, "score": 3.5, "said": "oh no"}, {"at": 100, "score": 3.0}])
        self.assertEqual([Path(j["wav"]).name for j in self.jobs], ["1.wav"])

    def test_cutting_does_not_take_forever(self):
        with mock.patch.object(G.awake, "clock", side_effect=[0, 1, 2, G.LISTEN_MOST + 1]):
            self.heard(self.moments(5, 4, 3, 2))
        self.assertEqual(len(self.jobs), 2)

    def test_stopped_leaves_no_sound(self):
        self.end = KeyboardInterrupt()
        with self.assertRaises(KeyboardInterrupt):
            self.heard(self.moments(3.0))
        self.assertFalse(self.work.exists())

    def test_which_track_has_the_voice(self):
        def used(*titles):
            self.calls.clear()
            self.heard(self.moments(3.0), tracks=[{"index": k, "title": t} for k, t in enumerate(titles)])
            chain = self.calls[0][0][self.calls[0][0].index("-filter_complex") + 1]
            return [k for k in range(len(titles)) if f"[0:a:{k}]" in chain]
        self.assertEqual(used("Game", "Mic"), [1])
        self.assertEqual(used("Game", "Microphone (USB)", "Voice chat"), [1])
        self.assertEqual(used("Game", "Microsoft Edge"), [0, 1])
        self.assertEqual(used("Game", "Voice"), [1])
        for title in ("no mic", "No microphone", "Game (no-mic)", "voice-chat", "Voice Chat", "voicechat", "voice_chat"):
            self.assertEqual(used("Game", title), [0, 1], title)
        self.assertEqual(used("", ""), [0, 1])

    def test_the_sound_is_what_whisper_reads(self):
        src, seen = gamemedia.clip(self.tmp / "a.mkv", seconds=6, burst=(1, 5), tracks=2), []

        def run(args, timeout, **kw):
            if args[0] != str(self.py):
                return RUN(args, timeout, **kw)
            for job in json.loads(Path(args[-1]).read_text(encoding="utf-8")):
                with wave.open(job["wav"]) as w:
                    seen.append((w.getframerate(), w.getnchannels(), round(w.getnframes() / 16000), any(w.readframes(48000))))
            return subprocess.CompletedProcess(args, 0, "", "")
        with mock.patch.object(G.awake, "run", run):
            G.heard(src, [{"at": 1, "score": 1}], {**G.probe(src), "silent": False}, self.work)
        self.assertEqual(seen, [(16000, 1, 8, True)])


class Told(unittest.TestCase):
    """What was said reaches this PC's AI and nothing else."""
    SAID = 'no way, "Secret Name" lives in Vilnius'

    def moments(self):
        seen = {"screen": "a cave", "changed": "dark", "result": "won", "exciting": 8, "scoreboard": False}
        return [{"at": at, "score": 3, "seen": seen, "said": self.SAID if at == 100 else ""} for at in (100, 200, 300)]

    def choose(self, answer):
        cfg, sent = {"url": "http://127.0.0.1:11434", "model": "m"}, []

        def routed(url, payload, has_images=False):
            self.assertTrue(llm._stays_here())
            sent.append(payload["messages"][-1]["content"])
            return {"message": {"content": answer}}
        with mock.patch.object(llm, "_chat_routed", routed), mock.patch.object(studiotrace, "event") as event, mock.patch("builtins.print") as said:
            parts, how = G.choose(self.moments(), "15-30", 600, "", cfg)
        self.assertEqual(sent[0].count("Said:"), 1)
        self.assertIn(self.SAID, sent[0])
        self.assertNotIn("Secret", str(said.call_args_list) + str(parts))
        event.assert_called_once()
        self.assertNotIn("a cave", str(event.call_args))                   # nor what was seen: only that it was asked, and how
        self.assertIn("You edit a short video", str(event.call_args))
        self.assertNotIn("Secret", str(event.call_args))
        self.assertNotIn("Vilnius", str(event.call_args))
        return how

    def test_the_answer_is_only_hidden_when_speech_was_sent(self):
        for text, kept in (("1. a cave", "it says 1"), (f"1. a cave Said: {self.SAID}", "[not kept]")):
            with mock.patch.object(studiotrace, "event") as event:
                llm._trace_ai({"model": "m", "messages": [{"role": "user", "content": text}]}, "x", False, 0, True, answer="it says 1")
            self.assertEqual(event.call_args.kwargs["answer"], kept)

    def test_not_in_the_trace_or_the_log(self):
        self.assertEqual(self.choose('{"parts": [1, 2], "why": "Secret Name"}'), "ai")
        self.assertEqual(self.choose("Secret Name says hi"), "measured")

    def test_the_job(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            folder = root / "recordings" / "r1"
            G.S.write_json(folder / "recording.json", {"id": "r1", "name": "r", "size": 0, "added": 1, "file": "source.mp4", "silent": False, "videos": [],
                                                       "game": "", "steam": "", "seconds": 600, "w": 1920, "h": 1080, "tracks": []})
            G.S.write_json(folder / "found.json", {"tracks": [0], "game": "", "moments": [{"at": 100, "score": 3}]})

            def heard(path, moments, info, work):
                self.assertEqual((path, work.parent), (folder / "source.mp4", folder))
                return [{**m, "said": self.SAID} for m in moments]
            with mock.patch.object(G, "heard", heard), mock.patch.object(G, "look", side_effect=KeyboardInterrupt), \
                    mock.patch("builtins.print"), self.assertRaises(KeyboardInterrupt):
                G.make("r1", "k", root=root)                               # stopped right after listening: kept
            self.assertEqual(G.S.read_json(folder / "found.json", {})["moments"][0]["said"], self.SAID)
            with mock.patch.object(G, "heard", heard), mock.patch.object(G, "look"), mock.patch.object(G, "cut"), \
                    mock.patch.object(G, "crop_x", return_value=0.5), mock.patch("builtins.print") as said:
                G.make("r1", "k", root=root)
            self.assertNotIn("Secret", str(said.call_args_list))
            for f in root.rglob("*"):
                if f.is_file() and f.name != "found.json":
                    self.assertNotIn(b"Secret", f.read_bytes(), f.name)
            import gameplay_web as W
            with mock.patch.object(W.SV, "ROOT", root), mock.patch.object(W.SV, "OUTPUT", root / "output"):
                got = W.listing()
            self.assertEqual(len(got["recordings"]), 1)
            self.assertNotIn("Secret", json.dumps(got))


class Whisper(unittest.TestCase):
    """listen.py itself, with a made-up Whisper."""

    def listen(self, *segments, cuda=False):
        def seg(text, log=-0.3, quiet=0.1, ratio=1.0):
            return types.SimpleNamespace(text=text, avg_logprob=log, no_speech_prob=quiet, compression_ratio=ratio)
        model = mock.Mock()
        model.return_value.transcribe.return_value = (iter([seg(*s) for s in segments]), None)
        torch = types.SimpleNamespace(cuda=types.SimpleNamespace(is_available=lambda: cuda))
        with tempfile.TemporaryDirectory() as tmp:
            jobs, out = Path(tmp) / "jobs.json", Path(tmp) / "0.json"
            jobs.write_text(json.dumps([{"wav": "0.wav", "out": str(out)}]), encoding="utf-8")
            with mock.patch.dict(sys.modules, {"torch": torch, "faster_whisper": types.SimpleNamespace(WhisperModel=model)}), \
                    mock.patch("builtins.print") as said:
                listen.main(str(jobs))
            said.assert_not_called()
            self.model = model
            return json.loads(out.read_text(encoding="utf-8"))["text"]

    def test_never_downloads(self):
        for cuda, device in ((False, "cpu"), (True, "cuda")):
            self.assertEqual(self.listen((" No way.",), (" Look at this.",), cuda=cuda), "No way. Look at this.")
            self.assertEqual((self.model.call_args.args, self.model.call_args.kwargs["device"]), (("base.en",), device))
            self.assertIs(self.model.call_args.kwargs["local_files_only"], True)

    def test_made_up_text_is_left_out(self):
        self.assertEqual(self.listen(("Thank you for watching!",), ("Thanks for watching.",), ("Please subscribe to my channel",), ("Oh no.",)), "Oh no.")
        self.assertEqual(self.listen(("another language", -1.1), ("only noise", -0.3, 0.9), ("la la la la", -0.3, 0.1, 3.0)), "")


if __name__ == "__main__":
    unittest.main()
