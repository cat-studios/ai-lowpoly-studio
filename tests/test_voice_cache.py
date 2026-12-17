"""The voice cache only ever holds whole takes, and two voice jobs at once keep out of each other's files (code check
2026-12-17, findings 12 and 17).  python -m unittest discover tests"""
import json
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import run_episode as R  # noqa: E402

VOICE = {"engine": "edge", "name": "en-US-AnaNeural"}
LINE = "Would you sleep with a shark?"


def edge(chunks):
    """A fake edge_tts whose stream gives `chunks`; an exception among them is raised there."""
    class Communicate:
        def __init__(self, *a, **k):
            pass

        async def stream(self):
            for c in chunks:
                if isinstance(c, Exception):
                    raise c
                yield c
    return types.SimpleNamespace(Communicate=Communicate)


AUDIO = {"type": "audio", "data": b"whole take"}
WORD = {"type": "WordBoundary", "text": "Would", "offset": 0, "duration": 1e6}


class VoiceCache(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name) / "cache"
        self.dir.mkdir()
        self.key = R._cache_key(LINE, R._normalize_voice(VOICE))
        self.raw = self.dir / f"{self.key}.raw"
        self.encoded = []

    def say(self, chunks, voice=VOICE):
        def ffmpeg(cmd, **kw):
            self.encoded.append(Path(cmd[cmd.index("-i") + 1]).read_bytes())
            Path(cmd[-1]).write_bytes(b"wav of " + self.encoded[-1])
        with mock.patch.dict(sys.modules, {"edge_tts": edge(chunks)}), mock.patch.object(R, "wav_seconds", return_value=1.0), \
                mock.patch.object(R, "_trace"), mock.patch.object(R.subprocess, "run", ffmpeg):
            return R.tts(LINE, self.dir.parent / "line.wav", voice, "ffmpeg", self.dir)

    def test_a_failed_connection_leaves_nothing_and_the_next_try_works(self):
        for before in ([], [AUDIO, WORD]):                       # no sound at all, cut off halfway
            with self.assertRaises(OSError):
                self.say([*before, OSError("no internet")])
            self.assertEqual(list(self.dir.iterdir()), [])
        with self.assertRaises(RuntimeError):                    # an engine that ends without a sound
            self.say([])
        self.assertEqual(list(self.dir.iterdir()), [])
        self.say([AUDIO, WORD])
        self.assertEqual(sorted(p.name for p in self.dir.iterdir()), [f"{self.key}.wav", f"{self.key}.words.json"])

    def test_the_empty_files_already_there_heal(self):
        self.raw.write_bytes(b"")
        self.say([AUDIO, WORD])
        self.assertEqual(self.encoded, [b"whole take"])

    def test_a_half_edge_take_from_before_is_made_again(self):
        self.raw.write_bytes(b"whole t")                         # its word times were only written at the end
        self.say([AUDIO, WORD])
        self.assertEqual(self.encoded, [b"whole take"])

    def test_whole_takes_stay(self):
        self.raw.write_bytes(b"the old take")
        Path(str(self.raw) + ".words.json").write_text('[["Would", 0, 0.1]]')
        self.say([OSError("must not be asked")])
        self.assertEqual(self.encoded, [b"the old take"])
        self.say([OSError("must not be asked")])                 # now from the wav
        self.assertEqual(len(self.encoded), 1)

    def test_an_empty_raw_is_prefetched_again(self):
        voice = {"engine": "local"}
        got = []
        with mock.patch.object(R, "VOICE_PY", Path(__file__)), \
                mock.patch.dict(R.BATCHED, {"local": (lambda: Path(__file__), got.extend, "x")}):
            raw = self.dir / f"{R._cache_key(LINE, voice)}.raw"
            raw.write_bytes(b"")
            R.prefetch_local([(LINE, voice)], self.dir)
            self.assertEqual(len(got), 1)
            raw.write_bytes(b"whole")
            R.prefetch_local([(LINE, voice)], self.dir)
            self.assertEqual(len(got), 1)


class FileInUse(unittest.TestCase):
    """Windows won't replace or delete a file another process has open (a render reading a take while a voice test
    makes the same line)."""
    def test_busy_for_a_moment(self):
        with tempfile.TemporaryDirectory() as d:
            src, dst = Path(d) / "a", Path(d) / "b"
            src.write_text("new")
            real, busy = Path.replace, [PermissionError(), PermissionError()]
            def replace(self, target):
                if busy:
                    raise busy.pop()
                return real(self, target)
            with mock.patch.object(Path, "replace", replace), mock.patch.object(R.time, "sleep"):
                R._move(src, dst)
            self.assertEqual((dst.read_text(), src.exists()), ("new", False))

    def test_another_process_made_it_already(self):
        with tempfile.TemporaryDirectory() as d:
            src, dst = Path(d) / "a", Path(d) / "b"
            src.write_text("mine")
            dst.write_text("theirs")
            with mock.patch.object(Path, "replace", side_effect=PermissionError), \
                    mock.patch.object(Path, "unlink", side_effect=PermissionError), mock.patch.object(R.time, "sleep"):
                R._move(src, dst)                                  # no error: theirs is a whole take
                R._unlink(dst)                                     # a leftover is harmless
            self.assertEqual(dst.read_text(), "theirs")
            dst.unlink()
            with mock.patch.object(Path, "replace", side_effect=PermissionError), mock.patch.object(R.time, "sleep"):
                self.assertRaises(PermissionError, R._move, src, dst)    # nothing there: it is an error


class TwoAtOnce(unittest.TestCase):
    def batch(self, folder, text, meanwhile=None):
        """One local batch; its engine "speaks" what its job file says, after `meanwhile` ran."""
        class Proc:
            def __init__(self, cmd, **kw):
                if meanwhile:
                    meanwhile()
                for j in json.loads(Path(cmd[-1]).read_text(encoding="utf-8")):
                    Path(j["out"]).write_bytes(j["text"].encode())
                    Path(j["out"] + ".words.json").write_text("[]")
                self.stdout = iter([])

            def wait(self):
                return 0
        with mock.patch.object(R, "VOICE_PY", Path(__file__)), mock.patch.object(R.subprocess, "Popen", Proc):
            R._local_jobs([(text, folder / f"{text}.raw", {"engine": "local"})])

    def test_a_voice_test_during_a_render(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)

            def other():
                with mock.patch.object(os, "getpid", return_value=999999):
                    self.batch(d, "test")
                    self.batch(d, "render")                      # even the very same line
            self.batch(d, "render", other)
            self.assertEqual((d / "render.raw").read_bytes(), b"render")
            self.assertEqual((d / "test.raw").read_bytes(), b"test")
            self.assertEqual(sorted(p.name for p in d.iterdir()),
                             ["render.raw", "render.raw.words.json", "test.raw", "test.raw.words.json"])


class MadePlaces(unittest.TestCase):
    def test_a_made_place_goes_to_the_shots_that_asked_for_it(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "ep.json"
            ep = {"set": "cafe", "shots": [{"line": "a"}, {"line": "b", "set": "new:ice cave"}, {"line": "c", "set": "new:ice cave"}]}
            f.write_text(json.dumps(ep), encoding="utf-8")

            def make(idea, **kw):                                # meanwhile: a shot added in front, one moved elsewhere
                now = json.loads(f.read_text(encoding="utf-8"))
                now["shots"].insert(0, {"line": "new"})
                now["shots"][3]["set"] = "park"
                f.write_text(json.dumps(now), encoding="utf-8")
                return {"id": "ice_cave_1", "name": "Ice Cave"}
            with mock.patch.dict(sys.modules, {"make_set": types.SimpleNamespace(create_set=make)}), \
                    mock.patch.object(R, "set_exists", lambda s: not s.startswith("new:")), mock.patch.object(R, "report"):
                R.resolve_scenes(ep, f, log=lambda *a: None)
            self.assertEqual([s.get("set") for s in ep["shots"]], [None, "ice_cave_1", "ice_cave_1"])
            self.assertEqual([s.get("set") for s in json.loads(f.read_text(encoding="utf-8"))["shots"]],
                             [None, None, "ice_cave_1", "park"])

    def test_the_videos_own_place_too(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "ep.json"
            for now, want in (("new:ice cave", "ice_cave_1"), ("park", "park")):
                f.write_text(json.dumps({"set": now, "shots": []}), encoding="utf-8")
                with mock.patch.dict(sys.modules, {"make_set": types.SimpleNamespace(create_set=lambda *a, **k: {"id": "ice_cave_1"})}), \
                        mock.patch.object(R, "set_exists", lambda s: not s.startswith("new:")), mock.patch.object(R, "report"):
                    R.resolve_scenes({"set": "new:ice cave", "shots": []}, f, log=lambda *a: None)
                self.assertEqual(json.loads(f.read_text(encoding="utf-8"))["set"], want)


class NotAnAction(unittest.TestCase):
    def test_only_a_real_no_is_remembered(self):
        import animgen
        with tempfile.TemporaryDirectory() as d, mock.patch.object(animgen.animlib, "LIB", Path(d)), \
                mock.patch.object(animgen, "_ollama", return_value={"url": "", "model": ""}):
            nots = Path(d) / ".not_actions.json"
            for answer in (OSError("down"), {"description": "?"}):
                with mock.patch("llm.chat_json", side_effect=[answer]):
                    self.assertIsNone(animgen.ensure("zorbles", log=lambda *a: None))
                self.assertFalse(nots.exists())
            with mock.patch("llm.chat_json", return_value={"action": False}):
                self.assertIsNone(animgen.ensure("zorbles", log=lambda *a: None))
            self.assertEqual(json.loads(nots.read_text(encoding="utf-8")), ["zorbles"])


if __name__ == "__main__":
    unittest.main()
