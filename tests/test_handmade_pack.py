"""The imported pack of the handmade story videos: one of its models is only picked when its whole name is meant."""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import imported as I  # noqa: E402


def model(name, category):
    return {"id": name.replace(" ", "_"), "name": name, "tags": sorted(I.words(name)), "category": category, "status": "ok", "file": f"{name}.glb", "format": "glb", "height": 1, "width": 1, "depth": 1}


class Handmade(unittest.TestCase):
    def test_only_its_whole_name(self):
        pack = {"id": I.HANDMADE, "name": "Handmade", "models": [model("tax man", "People"), model("cartoon moon", "Nature"), model("music note", "Shapes"), model("bucket of carrots", "Food")]}
        with mock.patch.object(I, "packs", lambda: [pack]), mock.patch.object(I, "category_map", lambda: {m["id"]: m["category"] for m in pack["models"]}):
            got = {k: (I.match(k) or {}).get("model", {}).get("id") for k in ("a man", "evil man", "tax man", "moon", "cartoon moon", "sticky note", "music note", "carrots", "bucket of carrots")}
        self.assertEqual(got, {"a man": None, "evil man": None, "tax man": "tax_man", "moon": None, "cartoon moon": "cartoon_moon", "sticky note": None, "music note": "music_note",
                               "carrots": None, "bucket of carrots": "bucket_of_carrots"})

    def test_a_toy_is_no_real_animal(self):
        pack = {"id": "farm", "name": "Farm", "models": [model("horse", "Animals"), model("dog", "Animals")]}
        with mock.patch.object(I, "packs", lambda: [pack]), mock.patch.object(I, "category_map", lambda: {m["id"]: m["category"] for m in pack["models"]}):
            for name in ("toy horse", "toy dog", "plush dog", "stuffed horse"):
                self.assertIsNone(I.match(name), name)
            self.assertEqual(I.match("horse")["model"]["id"], "horse")


if __name__ == "__main__":
    unittest.main()
