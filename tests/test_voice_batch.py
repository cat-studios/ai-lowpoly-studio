"""The local voice batch with the same line twice (Deep theory's last line repeats the first): one take, no crash
(production zz_test_deep_theory, 2026-11-27: FileNotFoundError moving the second copy).  python -m unittest"""
import contextlib
import io
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import run_episode as R  # noqa: E402


class FakeProc:
    def __init__(self, cmd, **kw):
        jobs = json.loads(Path(cmd[-1]).read_text(encoding="utf-8"))
        FakeProc.n = len(jobs)
        for j in jobs:
            Path(j["out"]).write_bytes(b"RIFF")
        self.stdout = iter([])

    def wait(self):
        return 0


class VoiceBatch(unittest.TestCase):
    def test_same_line_twice(self):
        with tempfile.TemporaryDirectory() as d, \
                mock.patch.object(R, "VOICE_PY", Path(__file__)), \
                mock.patch.object(R.subprocess, "Popen", FakeProc):
            v = {"engine": "local", "exaggeration": 0.3}
            line = "I feel like I am seeing my future right now."
            R.prefetch_local([(line, v), ("Another line.", v), (line, v)], Path(d))
            raws = sorted(p.name for p in Path(d).glob("*.raw"))
            self.assertEqual(len(raws), 2)
            self.assertEqual(FakeProc.n, 2)

    def batch(self, folder, code, **made):
        """The engine leaves `made` {line: bytes} and ends with this exit code -> what the batch raised."""
        class Proc:
            def __init__(self, cmd, **kw):
                for j in json.loads(Path(cmd[-1]).read_text(encoding="utf-8")):
                    if j["text"] in made:
                        Path(j["out"] + ".words.json").write_text("[]")
                        Path(j["out"]).write_bytes(made[j["text"]])
                    else:
                        Path(j["out"] + ".take.wav").write_bytes(b"half a ta")
                self.stdout = iter(())

            def wait(self):
                return code
        with mock.patch.object(R, "VOICE_PY", Path(__file__)), mock.patch.object(R.subprocess, "Popen", Proc):
            try:
                R._local_jobs([(t, folder / f"{t}.raw", {"engine": "local"}) for t in ("a", "b", "c")])
            except (SystemExit, RuntimeError) as exc:
                return exc

    def test_whole_takes_survive_a_line_that_fails(self):
        for code, error in ((1, "Local voice generation failed."), (0, "the voice engine gave no sound")):
            with tempfile.TemporaryDirectory() as d:
                exc = self.batch(Path(d), code, a=b"RIFF", b=b"")
                self.assertEqual((str(exc), type(exc)), (error, SystemExit if code else RuntimeError))
                self.assertEqual(sorted(p.name for p in Path(d).iterdir()), ["a.raw", "a.raw.words.json"])


class Engines(unittest.TestCase):
    """The two scripts in their own venvs, with made-up models: a line that raises is left out, the exit code says so."""
    def jobs(self, folder):
        jobs = [{"text": t, "out": str(folder / f"{t}.wav")} for t in ("one", "bad", "cut", "two")]
        (folder / "jobs.json").write_text(json.dumps(jobs), encoding="utf-8")
        return str(folder / "jobs.json")

    @staticmethod
    def save(path, data):
        Path(path).write_bytes(b"half")
        if data == "cut":
            raise OSError("disk full")
        Path(path).write_bytes(b"whole " + data.encode())

    def left(self, folder):
        self.assertEqual({p.name: p.read_bytes()[:5] for p in folder.glob("???.wav")}, {"one.wav": b"whole", "two.wav": b"whole"})

    def test_chatterbox(self):
        def generate(text, **kw):
            if text == "bad":
                raise ValueError("no")
            return types.SimpleNamespace(cpu=lambda: text)
        model = types.SimpleNamespace(generate=generate, sr=24000)
        torch = types.SimpleNamespace(cuda=types.SimpleNamespace(is_available=lambda: False), manual_seed=lambda n: None)
        fake = {"torch": torch, "torchaudio": types.SimpleNamespace(save=lambda path, wav, sr: self.save(path, wav)),
                "chatterbox": types.ModuleType("chatterbox"), "faster_whisper": None,
                "chatterbox.tts": types.SimpleNamespace(ChatterboxTTS=types.SimpleNamespace(from_pretrained=lambda device: model))}
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(sys.modules, fake), contextlib.redirect_stdout(io.StringIO()):
            sys.modules.pop("local_tts", None)
            import local_tts
            with mock.patch.object(sys, "argv", ["x", self.jobs(Path(d))]), self.assertRaises(SystemExit) as got:
                local_tts.main()
            sys.modules.pop("local_tts")
            self.assertTrue(got.exception.code)
            self.left(Path(d))

    def test_kokoro(self):
        import kokoro_tts

        class Audio(str):
            __len__ = lambda self: 24000                                                         # noqa: E731

        def pipe(text, **kw):
            return [] if text == "bad" else [types.SimpleNamespace(audio=text, tokens=[types.SimpleNamespace(text="x", start_ts=0, end_ts=1)])]
        fake = {"numpy": types.SimpleNamespace(asarray=Audio, concatenate=lambda parts: str.__str__(parts[0])),
                "soundfile": types.SimpleNamespace(write=lambda path, data, rate: self.save(path, data)),
                "kokoro": types.SimpleNamespace(KPipeline=lambda **kw: pipe)}
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(sys.modules, fake), contextlib.redirect_stdout(io.StringIO()):
            with self.assertRaises(SystemExit) as got:
                kokoro_tts.main(self.jobs(Path(d)))
            self.assertTrue(got.exception.code)
            self.left(Path(d))


if __name__ == "__main__":
    unittest.main()
