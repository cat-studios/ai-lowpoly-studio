"""The Library pages, Sets and Assets, run in Node with a stand-in page (skipped without it): every button there was is still
there, and long lists are drawn a page at a time. python -m unittest discover tests"""
import json
import re
import unittest
from pathlib import Path

from test_pages_js import NODE, js as page

JS = Path(__file__).resolve().parent.parent / "web" / "js"
# what the pages could ask the server before they were tidied (2026-12-31)
CALLS = """DELETE /api/actors/* DELETE /api/anims/* DELETE /api/home/souvenir/* DELETE /api/imported/model/* DELETE /api/imported/pack/* DELETE /api/music/*
DELETE /api/props/* DELETE /api/sets/* DELETE /api/sfx/* DELETE /api/sfx/*/custom GET /api/sets/*/layout GET /api/sets/missed POST /api/actors/*/clothes POST /api/actors/*/model
POST /api/actors/say POST /api/anims/builtin_gifs POST /api/anims/gifs POST /api/anims/make POST /api/anims/tidy POST /api/anims/trash_made POST /api/assets/props/*/redraw
POST /api/home/ready POST /api/imported/category POST /api/imported/convert POST /api/imported/dedupe POST /api/imported/delete POST /api/imported/rebuild POST /api/imported/upload
POST /api/music POST /api/music/generate POST /api/sets/*/3d POST /api/sets/*/preview POST /api/sets/*/regenerate POST /api/sets/from-image POST /api/sets/from-map
POST /api/sets/generate POST /api/sets/missed/hide POST /api/sets/pattern POST /api/sets/starter POST /api/sets/trash_made POST /api/sets/unhide POST /api/sfx/*
POST /api/sfx/*/generate POST /api/sfx/regenerate POST /api/sfx/slots PUT /api/actors/* PUT /api/anims/* PUT /api/assets/props/* PUT /api/imported/model/*
PUT /api/sets/* PUT /api/sets/*/layout PUT /api/settings"""


class Calls(unittest.TestCase):
    def test_nothing_the_pages_could_do_is_gone(self):
        text = "".join((JS / f"{f}.js").read_text(encoding="utf-8") for f in ("sets", "assets", "imported", "actors"))
        now = {f"{m} {re.sub(r'[$][{][^}]*[}]', '*', u).split('?')[0]}" for m, u in re.findall(r'api\("(\w+)",\s*[`"]([^`"]+)', text)}
        was = set(re.findall(r"(?:GET|PUT|POST|DELETE) \S+", CALLS))
        self.assertEqual(sorted(was - now), [])


@unittest.skipUnless(NODE, "needs Node")
class Sets(unittest.TestCase):
    SET = {"id": "x", "name": "X", "marks": ["center"], "textures": [], "props": 3, "style": "base", "map": "", "ready": False, "builtin": False}

    def words(self, **more):
        return page(f"""META = {{ catalog: {{}} }}; let got; globalThis.openModal = async (o) => {{ got = o.body; }};
          await setMore({json.dumps({**self.SET, **more})}); return [...got.matchAll(/data-word="\\d+" class="\\w*">([^<]*)/g)].map((m) => m[1]);""", "sets.js")

    def test_what_a_set_offers(self):
        all_ = ["Name, light and sound", "Move the things in it", "Look around in 3D", "New picture", "Build it again", "Delete"]
        self.assertEqual(self.words(), all_)
        self.assertEqual(self.words(ready=True), [*all_[:4], "Hide this place"])
        self.assertEqual(self.words(builtin=True), ["New picture", "Hide this place"])
        self.assertEqual(self.words(map="a.bsp"), ["Name, light and sound", "Look around in 3D", "New picture", "Move to another spot of the map", "Another set from this map", "Delete"])


if __name__ == "__main__":
    unittest.main()
