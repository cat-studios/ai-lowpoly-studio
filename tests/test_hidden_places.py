"""A place you hid leaves sets/.hidden.json, a list between the sets: what reads that folder steps over it.
python -m unittest discover tests"""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "pipeline"), str(ROOT / "web")]
import server as SV  # noqa: E402
import assets_web  # noqa: E402
import fx_preview  # noqa: E402
import propgen  # noqa: E402


class Hidden(unittest.TestCase):
    def test_the_assets_page_and_the_effects_still_work(self):
        with tempfile.TemporaryDirectory() as d:
            sets = Path(d) / "sets"
            sets.mkdir()
            (sets / ".hidden.json").write_text('["cafe"]', encoding="utf-8")
            (sets / "moon.json").write_text(json.dumps({"id": "moon", "name": "Moon", "night": True, "props": [{"kind": "rock"}], "custom_props": {"rock": {}}}), encoding="utf-8")
            with mock.patch.object(SV, "SETS_DIR", sets), mock.patch.object(fx_preview, "ROOT", Path(d)), mock.patch.object(propgen, "library", lambda: {"rock": {}}):
                self.assertEqual([[s["id"] for s in p["used_in"]] for p in assets_web.list_props()], [["moon"]])
                self.assertEqual(fx_preview.night_set(), "moon")


if __name__ == "__main__":
    unittest.main()
