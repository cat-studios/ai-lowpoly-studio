"""Create starts with a choice: the addresses, the row above the pages, and an editor that stays one (web/js/create.js, videos.js,
run in Node; skipped without it). python -m unittest discover tests"""
import re
import unittest

from test_pages_js import js as page_js
from test_source_box import NODE, ROOT, js

PLACE = """globalThis.location = { hash: "" }; globalThis.pageOpen = (n) => (location.hash || "#create").slice(1).split("/")[0] === n;"""


@unittest.skipUnless(NODE, "needs Node")
class Start(unittest.TestCase):
    def test_the_addresses(self):
        got = js(PLACE + """return ["", "#create", "#create/new", "#create/~talk", "#create/~empty", "#create/empty", "#create/my_video_ab12c", "#skits", "#gameplay", "#videos"]
          .map((h) => { location.hash = h; return [pageOpen("create") ? createKind(createArg()) : "", makingNow()]; });""")
        self.assertEqual(got, [["cards", ""], ["cards", ""], ["talk", "talk"], ["talk", "talk"], ["empty", ""], ["video", ""], ["video", ""],
                               ["", "skits"], ["", "gameplay"], ["", ""]])

    def test_no_video_has_a_reserved_address(self):
        ids = re.compile(re.search(r'^ID_RE = re\.compile\(r"(.+)"\)', (ROOT / "web/server.py").read_text(encoding="utf-8"), re.M)[1])
        made = js("""return ["", "new", "~talk", "~empty", "Talk"].map(episodeId).map((id) => [id, createKind(id)]);""")
        self.assertTrue(all(ids.fullmatch(x) and kind == "video" for x, kind in made), made)
        self.assertFalse(ids.fullmatch("~talk") or ids.fullmatch("~empty"))

    def test_an_editor_stays_an_editor(self):
        page = (ROOT / "web/js/videos.js").read_text(encoding="utf-8")
        stage = page[page.index("  let starting = "):page.index("  const VZ = visualPanel(")]
        got = js(PLACE + """let on; const rows = [], makingRow = (x) => rows.push(x), $ = () => ({ classList: { toggle: (c, v) => { on = v; } } });
          const ep = { shots: [] }, root = { isConnected: true }, seen = [], look = () => { stage(); seen.push(on); };
          """ + stage + """
          look(); ep.shots = [{}]; look(); ep.shots = []; look();      // written, directed, undone
          location.hash = "#gameplay"; look();                         // (its row isn't drawn over another page)
          return [seen, rows];""")
        self.assertEqual(got, [[True, False, False, False], ["talk", "", ""]])

    def test_a_picked_place_is_kept_till_its_taken_off(self):
        got = js("""say["/api/ai/script"] = (b) => ({ script: "Hi", set: b.set });
          say["/api/autodirect"] = (b) => ({ shots: [{ line: "Hi" }], set: b.set === "auto" ? "park" : b.set });
          const sets = (url) => asked.filter((a) => a[0] === url).map((a) => a[1].set);
          const { ep, html, press } = panel({ set: "moon" }, { place: "moon" }), shown = [html().includes("Place: <b>moon")];
          await press("write"); await press("direct"); await press("write"); await press("direct"); shown.push(ep.set, html().includes("Place: <b>moon"));
          await press("noplace"); await press("direct"); shown.push(ep.set, html().includes("Place:"));
          return [shown, sets("/api/ai/script"), sets("/api/autodirect")];""")
        self.assertEqual(got, [[True, "moon", True, "park", False], ["moon", "moon"], ["moon", "moon", "auto"]])

    def test_a_place_taken_off_stays_off(self):
        got = js("""let bring = "beach"; say["/api/ai/script"] = (b) => ({ script: "Hi", set: bring || b.set });
          say["/api/autodirect"] = (b) => ({ shots: [{ line: "Hi" }], set: b.set === "auto" ? "park" : b.set });
          const sets = () => asked.filter((a) => a[0] === "/api/autodirect").map((a) => a[1].set), out = [];
          for (const shots of [[], [{ line: "Old" }]]) {
            const { ep, html, press } = panel({ set: "moon", script: "Hi", shots }, { place: "moon" });
            await press("noplace"); await press("direct"); ep.set = "moon"; ep.shots = shots; html();       // directed, then undone
            await press("direct"); out.push(sets().slice(-2));
          }
          const { press } = panel({ set: "moon", script: "Hi", shots: [{ line: "Old" }] }, { place: "moon" });
          await press("noplace"); await press("write"); await press("direct"); out.push(sets().at(-1));     // the writer's place
          return out;""")
        self.assertEqual(got, [["auto", "auto"], ["auto", "auto"], "beach"])

    def test_undo_shows_when_there_is_something_to_undo(self):
        got = js("""say["/api/ai/fix"] = { script: "Better" }; say["/api/ai/script"] = { script: "New" };
          const steps = [], { html, press } = panel({ script: "Hi" }, { undoPoint: () => steps.push(1), undo: () => steps.pop(), canUndo: () => steps.length > 0 });
          const seen = () => html().includes('data-sp="undo"'), out = [seen()];
          await press("fix"); await press("fix"); await press("write"); out.push(steps.length, seen());
          await press("undo"); await press("undo"); out.push(seen()); await press("undo"); out.push(seen());
          return out;""")
        self.assertEqual(got, [False, 3, True, True, False])

    def test_the_open_choice_is_no_link(self):
        got = (ROOT / "web/js/create.js").read_text(encoding="utf-8")
        self.assertIn('k === on ? `<span aria-current="page">', got)

    def test_a_slow_page_isnt_drawn_over_another(self):
        for page, name in (("Ideas", "ideas"), ("Sets", "sets"), ("Videos", "videos"), ("Assets", "assets"), ("Tiktok", "tiktok"), ("Gif", "gif"),
                           ("Logs", "logs"), ("Calendar", "calendar")):
            with self.subTest(page):
                files = ["videos.js"] * (name == "calendar") + [f"{name}.js"]
                got = page_js(f"""location.hash = "#{name}"; let go; const wait = new Promise((r) => {{ go = r; }});
                  globalThis.fetch = async () => {{ await wait; return {{ ok: true, json: async () => ({{}}) }}; }};
                  const drawn = page{page}(); location.hash = "#create"; app.innerHTML = "cards"; go(); await drawn; return app.innerHTML;""", *files)
                self.assertEqual(got, "cards")


if __name__ == "__main__":
    unittest.main()
