"""The status dot (web/status_web.py): only what making or posting a video needs, and is switched on, turns it yellow. Nothing real is asked.
python -m unittest discover tests"""
import copy
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "pipeline"), str(ROOT / "web")]
import comfy  # noqa: E402
import ideas  # noqa: E402
import igreply  # noqa: E402
import llm  # noqa: E402
import settings as S  # noqa: E402
import status_web  # noqa: E402


class Dot(unittest.TestCase):
    def ask(self, writer=True, models=("gemma3:12b", "qwen3.5:4b"), comfy_ok=False, jobs=(), token="", warning="", **cfg):
        def listed(url):
            if models is None:
                raise OSError("off")
            return [{"name": m} for m in models]
        disk = SimpleNamespace(free=500e9)
        with tempfile.TemporaryDirectory() as d, mock.patch.object(S, "load_settings", lambda: S.deep_merge(copy.deepcopy(S.DEFAULTS), cfg)), \
                mock.patch.object(S, "load_character", lambda c: {"voice": {}}), mock.patch.object(llm, "list_models", listed), mock.patch.object(llm, "writer_up", lambda: writer), \
                mock.patch.object(comfy, "status", lambda *a, **k: {"ok": comfy_ok}), mock.patch.object(ideas, "load", lambda: {"ideas": []}), \
                mock.patch.object(igreply, "creds", lambda: (token, "")), mock.patch.object(igreply, "token_state", lambda t: {}), mock.patch.object(igreply, "token_warning", lambda s: warning), \
                mock.patch.object(status_web.shutil, "which", lambda x: "x"), mock.patch.object(status_web.shutil, "disk_usage", lambda p: disk), \
                mock.patch.dict(status_web.os.environ, {"BLENDER": __file__}):
            got = status_web.checks(d, {str(i): j for i, j in enumerate(jobs)})
        return got["level"], {c["name"].split(" (")[0]: c for c in got["checks"]}

    def test_optional_things_that_are_off_leave_it_green(self):
        failed = SimpleNamespace(status="failed", stopped=False, ended=9e12)
        level, by = self.ask(jobs=[failed])
        self.assertEqual(level, "ok")
        self.assertEqual({n: c["level"] for n, c in by.items() if c["level"] != "ok"}, {"Pictures and music": "note", "Jobs": "note"})
        self.assertEqual(self.ask(comfy={"mode": "off"})[1]["Pictures and music"]["level"], "ok")

    def test_an_ai_counts_only_when_no_other_writes(self):
        for writer, want in ((True, "ok"), (False, "warn")):
            level, by = self.ask(writer=writer, models=None)
            self.assertEqual(level, want)
            self.assertEqual("New scripts can't be written" in by["AI on this PC"]["detail"], not writer)
        self.assertEqual(self.ask(writer=False, models=None, ai={"local": False})[0], "ok")      # switched off
        self.assertEqual(self.ask(models=None, ollama={"design_url": "http://big"})[1]["Big AI server"]["level"], "note")

    def test_what_a_video_or_a_post_needs(self):
        self.assertEqual(self.ask(comfy={"mode": "required"})[0], "warn")
        self.assertEqual(self.ask(voice={"engine": "local"})[0], "warn")
        self.assertEqual(self.ask(token="t", warning="The Instagram token runs out in 3 day(s) - add your app id.")[0], "warn")
        level, by = self.ask(token="t", warning="The Instagram token has run out - make a new one.")
        self.assertEqual((level, by["Instagram"]["go"], by["Instagram"]["detail"]), ("bad", "instagram", "The Instagram token has run out."))
        with mock.patch.object(status_web.Path, "exists", lambda p: False):
            self.assertEqual(self.ask()[1]["Blender"]["level"], "bad")


if __name__ == "__main__":
    unittest.main()
