"""Create starts with a choice: the addresses, the row above the pages, and an editor that stays one (web/js/create.js, videos.js,
run in Node; skipped without it). python -m unittest discover tests"""
import re
import unittest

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


if __name__ == "__main__":
    unittest.main()
