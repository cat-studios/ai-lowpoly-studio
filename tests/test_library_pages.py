"""The Library pages, Sets, Assets and Sound, run in Node with a stand-in page (skipped without it): every button there was is still
there, and long lists are drawn a page at a time. python -m unittest discover tests"""
import json
import re
import unittest
from pathlib import Path

from test_pages_js import NODE, js as page

JS = Path(__file__).resolve().parent.parent / "web" / "js"
# what the pages could ask the server before they were tidied (2026-12-31)
CALLS = """DELETE /api/actors/* DELETE /api/anims/* DELETE /api/assets/fx/* DELETE /api/home/souvenir/* DELETE /api/imported/model/* DELETE /api/imported/pack/*
DELETE /api/music/* DELETE /api/props/* DELETE /api/sets/* DELETE /api/sfx/* DELETE /api/sfx/*/custom GET /api/actors GET /api/anims GET
/api/anims/builtin GET /api/assets/fx GET /api/assets/props GET /api/assets/retry GET /api/assets/stock GET /api/comfy/status GET /api/home GET
/api/imported GET /api/imported/all GET /api/imported/duplicates GET /api/music GET /api/props GET /api/sets GET /api/sets/*/layout GET
/api/sets/missed GET /api/sfx GET /api/themes POST /api/actors POST /api/actors/*/clothes POST /api/actors/*/model POST /api/actors/say POST
/api/anims/builtin_gifs POST /api/anims/gifs POST /api/anims/make POST /api/anims/tidy POST /api/anims/trash_made POST /api/assets/fx/preview POST
/api/assets/props/*/redraw POST /api/home/ready POST /api/imported/category POST /api/imported/convert POST /api/imported/dedupe POST
/api/imported/delete POST /api/imported/rebuild POST /api/imported/upload POST /api/music POST /api/music/generate POST /api/sets/*/3d POST
/api/sets/*/preview POST /api/sets/*/regenerate POST /api/sets/from-image POST /api/sets/from-map POST /api/sets/generate POST /api/sets/missed/hide
POST /api/sets/pattern POST /api/sets/starter POST /api/sets/trash_made POST /api/sets/unhide POST /api/sfx/* POST /api/sfx/*/generate POST
/api/sfx/regenerate POST /api/sfx/slots PUT /api/actors/* PUT /api/anims/* PUT /api/assets/fx/* PUT /api/assets/props/* PUT /api/imported/model/* PUT
/api/sets/* PUT /api/sets/*/layout PUT /api/settings"""


class Calls(unittest.TestCase):
    def test_nothing_the_pages_could_do_is_gone(self):
        text = "".join((JS / f"{f}.js").read_text(encoding="utf-8") for f in ("sets", "assets", "imported", "actors", "sound"))
        now = {f"{m} {re.sub(r'[$][{][^}]*[}]?', '*', u).split('?')[0]}" for m, u in re.findall(r'api\("(\w+)",\s*[`"]([^`"]+)', text)}
        was = set(re.findall(r"(?:GET|PUT|POST|DELETE) \S+", CALLS))
        self.assertEqual(sorted(was - now), [])

    def test_this_page_picks_the_models_on_screen(self):
        """Turning a page doesn't draw the bar again: the models are looked up at the click (else Delete hit the page before)."""
        click = re.search(r'\$\("#imp-page"\)\.onclick = (.*)', (JS / "imported.js").read_text(encoding="utf-8"))[1]
        self.assertIn('pageSlice("imported", shown, IMP_PAGE).items', click)
        self.assertNotIn("onPage", click)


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


@unittest.skipUnless(NODE, "needs Node")
class Assets(unittest.TestCase):
    def test_a_long_list_is_drawn_a_page_at_a_time_and_searched_whole(self):
        got = page("""META = { settings: {}, catalog: {} }; const things = Array.from({ length: 1000 }, (_, i) => ({ id: "t" + i, name: i === 900 ? "Goose" : "Thing " + i, words: ["thing"], category: "All", variants: [], picture: "" }));
          assetsStock(el(), things); const list = $("#as-list"), cards = () => (list.innerHTML.match(/data-card=/g) || []).length, first = cards();
          $("#as-q").oninput({ target: { value: "goo" } }); return [first, cards(), list.innerHTML.includes("Goose"), $("#as-count").textContent];""", "sets.js", "assets.js")
        self.assertEqual(got, [60, 1, True, "1 of 1000"])

    def test_what_a_sound_offers(self):
        sound = {"slot": "boom", "label": "Boom", "kind": "oneshot", "words": "bang", "builtin": True, "has_builtin": True, "custom": False, "group": "effects"}
        for more, words in (({}, ["Make a new one", "Use my own file"]), ({"custom": True}, ["Make a new one", "Use my own file", "Back to the built-in one"]),
                            ({"builtin": False, "has_builtin": False, "custom": True}, ["Make a new one", "Use my own file", "Move to another group", "Delete"])):
            got = page(f"""let got; globalThis.openModal = async (o) => {{ got = o.body; }}; await soundMore({json.dumps({**sound, **more})}, (s) => s.label, () => {{}});
              return [...got.matchAll(/data-word="\\d+" class="\\w*">([^<]*)/g)].map((m) => m[1]);""", "sets.js", "assets.js", "sound.js")
            self.assertEqual(got, words)

    def test_a_made_animation_keeps_its_buttons(self):
        self.assertEqual(page("""let got; globalThis.openModal = async (o) => { got = o.buttons.map((b) => b.label); };
          await showAnim({ name: "salute", description: "", length: 1, checked: false }); const made = got; await showAnim({ name: "wave", description: "", words: [] }); return [made, got];""", "sets.js", "assets.js"),
                         [["🗑 Delete", "Rename", "It looks right, use it", "Close"], ["Close"]])


@unittest.skipUnless(NODE, "needs Node")
class Names(unittest.TestCase):
    def test_a_character_has_the_name_of_the_characters_page(self):
        self.assertEqual(page("""META = { names: { catgirl: "Anna", b: "Kim", c: "Kim" } }; const got = ["catgirl", "b", "old_man"].map(charName);
          META = {}; return [...got, charName("catgirl")];"""), ["Anna", "Kim (b)", "Old Man", "Catgirl"])


class Menu(unittest.TestCase):
    def test_the_status_popup_opens_before_the_studio_has_answered(self):
        boot = (Path(__file__).resolve().parent.parent / "web/js/boot.js").read_text(encoding="utf-8")
        opens = boot[boot.index("function openStatus()"):boot.index("// how high the bar on top")]
        self.assertNotIn("async function openStatus", boot)
        self.assertIn("show(m);", opens[opens.index("onOpen"):])

    def test_the_3d_picture_stands_right_under_the_bar_however_high_it_is(self):
        css, boot = ((Path(__file__).resolve().parent.parent / f).read_text(encoding="utf-8") for f in ("web/style.css", "web/js/boot.js"))
        self.assertEqual(set(re.findall(r"scroll-margin-top: ([^;]+);", css[css.index(".vt.s3-on { --h: calc"):].split("\n")[0])), {"var(--bar, 145px)"})
        self.assertIn("100dvh - var(--bar", css)
        self.assertIn("html:has(.vt.s3-on) { overflow-anchor: none; }", css)           # (the bar grows while a job runs)
        self.assertRegex(boot, r'ResizeObserver\(.*"--bar".*offsetHeight.*observe\(\$\("\.top"\)\)')

    def test_the_bar_with_the_menus_never_scrolls(self):
        """An iPhone cut the dropdowns off in a bar that scrolls sideways (the user, 2027-01-01)."""
        css = (Path(__file__).resolve().parent.parent / "web" / "style.css").read_text(encoding="utf-8")
        rules = re.findall(r"(?m)^\s*(?:\.top )?nav \{([^}]*)\}", css)
        self.assertEqual(len(rules), 2)                      # for the computer, for phones
        self.assertFalse([r for r in rules if "overflow" in r])


if __name__ == "__main__":
    unittest.main()
