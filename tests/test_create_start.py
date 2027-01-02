"""Create starts with a choice: the addresses, the row above the pages, and an editor that stays one (web/js/create.js, videos.js,
run in Node; skipped without it). python -m unittest discover tests"""
import json
import re
import unittest
from unittest import mock

from test_pages_js import js as page_js
from test_source_box import NODE, ROOT, js

NAMES = (ROOT / "web/js/names.js").read_text(encoding="utf-8").replace('"use strict";', "", 1)
PLACE = """globalThis.location = { hash: "" }; globalThis.pageOpen = (n) => (location.hash || "#create").slice(1).split("/")[0] === n;"""


@unittest.skipUnless(NODE, "needs Node")
class Start(unittest.TestCase):
    def test_the_addresses(self):
        got = js(PLACE + """return ["", "#create", "#create/new", "#create/~talk", "#create/~empty", "#create/empty", "#create/my_video_ab12c", "#skits", "#gameplay", "#ideas", "#videos"]
          .map((h) => { location.hash = h; return [pageOpen("create") ? createKind(createArg()) : "", makingNow()]; });""")
        self.assertEqual(got, [["cards", ""], ["cards", ""], ["talk", "talk"], ["talk", "talk"], ["empty", ""], ["video", ""], ["video", ""],
                               ["", "skits"], ["", "gameplay"], ["", "ideas"], ["", ""]])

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

    def test_every_panel_has_a_tool(self):
        page = (ROOT / "web/js/videos.js").read_text(encoding="utf-8")
        tools = page[page.index("const VE_TOOLS = "):page.index("const VE_GRID")]
        got = js(tools + "return VE_TOOLS.flatMap(([, , , tabs]) => tabs.map(([k]) => k));")
        drawn = re.findall(r"(\w+):", re.search(r"const DRAW = \{(.+?)\};", page)[1])
        self.assertEqual(sorted(got), sorted(drawn))
        self.assertEqual(sorted(got), ["brand", "cast", "look", "scenes", "script", "sound", "text"])

    def test_more_names_what_is_set(self):
        page = (ROOT / "web/js/videos.js").read_text(encoding="utf-8")
        got = js(NAMES + page[page.index("  const moreOf = "):page.index("  const shotRow = ")] + """
          return [{}, { move: "static", events: [], duration: null }, { move: "push_in", events: [{}] }, { sfx: "pop", sfx_auto: true }, { sfx: "" }, { light: "night", duration: 3, both: true }]
            .map((s) => [moreOf(s).map(([n]) => n), moreOf(s).some(([, , opens]) => opens)]);""")
        self.assertEqual(got, [[[], False], [[], False], [["camera: moves closer", "who comes on"], False], [[], False], [["no sound"], True], [["3 seconds", "light: Night", "the others"], True]])

    def test_a_videos_own_settings_are_the_rows_of_settings(self):
        import settings
        page, st = [(ROOT / "web/js" / f).read_text(encoding="utf-8") for f in ("videos.js", "settings.js")]
        rows = st[st.index("const S_TABS = "):st.index("// the six sections:")] + st[st.index("function settingRow("):st.index("const settingGroups")]
        own = page[page.index("  const usual = "):page.index("  // what is set in a shot's More:")]
        got = js(f"const DEF = {json.dumps({k: settings.DEFAULTS[k] for k in ('look', 'captions', 'branding')})};" + """
          const D = DEF, ep = { look_preset: "Haze", look: { grain: 9, blur: 1 } }, fontNames = ["Arial"], getPath = (o, k) => k.split(".").reduce((a, x) => a?.[x], o);
          META.settings = { look: { ...D.look, grain: 9, blur: 2 }, captions: { ...D.captions, size: 0.07 }, branding: D.branding }; META.presets = { Haze: { grain: 3 } }; META.tints = ["none"]; META.effects = ["pop"];
          const options = () => "", CAL_CHOICES = [];
          """ + rows + own + """
          const keys = (obj) => ownGroups(obj).flatMap(([, r]) => r.map(([k]) => k.split(".")[1])), out = [["look", "captions", "branding"].map((o) => Object.keys(D[o]).filter((k) => !keys(o).includes(k)))];
          const back = (obj) => [...ownRows(obj).matchAll(/data-act="usual" data-obj="\\w+" data-k="(\\w+)">([^<]+)/g)].map((m) => [m[1], m[2]]);
          out.push(back("look"), back("captions")); backToUsual("look", "grain"); out.push(back("look"), { ...ep.look });      // (the picked look's grain is 3, Settings' blur 2)
          setOwn({ dataset: { key: "look.black", idx: "1" }, type: "number", value: "0.4", closest: () => null }); out.push(ep.look.black);
          setOwn({ dataset: { key: "captions.uppercase" }, type: "checkbox", checked: false, closest: () => null }); out.push(back("captions")); backToUsual("captions", "uppercase"); out.push("captions" in ep);
          return out;""")
        self.assertEqual(got[0], [[], ["cycle", "stickers", "hud_kinds"], []])      # (the last two have ticks of their own above the rows)
        self.assertEqual(got[1:], [[["blur", "↩ Back to 2"], ["grain", "↩ Back to 3"]], [], [["blur", "↩ Back to 2"]], {"blur": 1}, [0.18, 0.4, 0.21],
                                   [["uppercase", "↩ Back to on"]], False])

    def test_an_old_video_keeps_its_own_copy(self):
        page = (ROOT / "web/js/videos.js").read_text(encoding="utf-8")
        got = js("""const D = { look: { a: 1, b: 1, c: 1, d: 1 }, captions: { cycle: ["#fff"] } }, isOwn = () => false; META.settings = { look: { a: 2, b: 2, c: 2, d: 2 }, captions: D.captions }; META.presets = {}; let ep;
          const setObj = (obj, k, v) => { ep[obj] = ep[obj] || {}; ep[obj][k] = v; };
          """ + page[page.index("  const usual = "):page.index("  const isOwn = ")] + page[page.index("  const hasCopy = "):page.index("  // what is set in a shot's More:")] + """
          const run = (x, k = "a", obj = "look") => { ep = x; backToUsual(obj, k); return ep; };
          return [run({ look: { a: 9, b: 1, c: 1, d: 1 } }), run({ look: { a: 9, b: 1 } }), run({ look: { a: 9 } }), run({ look: { a: 9 }, look_preset: "X" }),
            [[0.1, 0.2, 0.3], ["#fff", "#000"], undefined].map((cycle) => { ep = { captions: { cycle } }; return badCycle(); })];""")
        # a full copy gets today's value; a video without one follows Settings again, and no look by chance is picked for it
        self.assertEqual(got, [{"look": {"a": 2, "b": 1, "c": 1, "d": 1}}, {"look": {"b": 1}}, {"look_usual": True}, {"look_preset": "X"}, [True, False, False]])

    def test_clothes_are_only_proposed(self):
        got = js("let VT_USUAL = {}, VT_CLOSET = null;" + (ROOT / "web/js/wears.js").read_text(encoding="utf-8").replace('"use strict";', "", 1) + """
          globalThis.mainId = (ep) => ep.character; const pic = { front: "/closetimg/x/front.png" }; globalThis.$ = () => null;
          say["/api/closet"] = { ok: true, characters: [{ id: "a", name: "A", base: true, outfit: "t1" }, { id: "b", name: "B", base: false }, { id: "c", name: "C", base: null }], outfits: [{ id: "t1", name: "T1", tried: { a: pic } }, { id: "t2", name: "T2", tried: { a: pic } }] };
          say["/api/closet/propose"] = { outfit: "t2", name: "T2", why: "It rains" };
          const ep = { character: "a", co_stars: ["b", "c"], shots: [] }, w = wearPanel({ ep, root: { isConnected: true }, clean: () => ep, id: () => "v", undoPoint() {}, redraw() {}, loaded() {} });
          await new Promise((r) => setTimeout(r)); const press = (data) => w.click({ target: { closest: () => ({ dataset: data }) } }), n = () => asked.filter((x) => x[0].endsWith("propose")).length;
          const out = [["a", "b", "c", "nobody"].map((c) => w.html(c) !== ""), VT_USUAL, n()];
          await w.suggest(); await w.suggest(); out.push(n(), ep.outfits ?? null); await press({ wearYes: "a" }); out.push(ep.outfits, w.html("a").includes("in this video"));
          const mine = { character: "a", outfits: { a: "t1" }, shots: [] }, w2 = wearPanel({ ep: mine, root: { isConnected: true }, clean: () => mine, id: () => "w", undoPoint() {}, redraw() {}, loaded() {} });
          await new Promise((r) => setTimeout(r)); await w2.suggest(); out.push(n(), mine.outfits); return out;""".replace("globalThis.$ = () => null;", ""))
        self.assertEqual(got, [[True, False, False, False], {"a": "t1"}, 0, 1, None, {"a": "t2"}, True, 1, {"a": "t1"}])      # (a choice of your own: not even asked)

    def test_no_thanks_and_as_usual_are_answers(self):
        src = (ROOT / "web/js/wears.js").read_text(encoding="utf-8").replace('"use strict";', "", 1)
        got = js("let VT_USUAL = {}, VT_CLOSET = null;" + src.replace("$(", "find(") + """
          globalThis.mainId = (ep) => ep.character; const pic = { front: "/closetimg/x/front.png" }, bar = {}; globalThis.find = (q) => (q === "#ve-wear" ? bar : null);
          const kept = {}; localStorage.getItem = (k) => kept[k] ?? null; localStorage.setItem = (k, v) => { kept[k] = v; };
          say["/api/closet"] = { ok: true, characters: ["a", "b"].map((id) => ({ id, name: id, base: true, outfit: "t1" })), outfits: ["t1", "t2"].map((id) => ({ id, name: id, tried: { a: pic, b: pic } })) };
          say["/api/closet/propose"] = { outfit: "t2", name: "T2", why: "It rains" }; let pick = ""; globalThis.openModal = async () => pick;
          const n = () => asked.filter((x) => x[0].endsWith("propose")).length, out = [], open = async (id, ep) => { const o = { id, ep, w: null };
            o.w = wearPanel({ ep, root: { isConnected: true }, clean: () => ep, id: () => o.id, undoPoint() {}, redraw() {}, loaded() {} }); o.press = (data) => o.w.click({ target: { closest: () => ({ dataset: data }) } });
            await new Promise((r) => setTimeout(r)); return o; };
          let v = await open("v", { character: "a" }); await v.w.suggest(); out.push(bar.innerHTML.includes("data-wear-yes")); await v.press({ wearNo: "a" }); out.push(bar.innerHTML, n());
          v = await open("v", { character: "a" }); await v.w.suggest(); out.push(n());                            // after a reload
          v = await open("x", { character: "a" }); await v.w.suggest(); await v.press({ wear: "a" }); out.push(bar.innerHTML, v.ep.outfits ?? null); await v.w.suggest(); out.push(n());      // As usual, by hand
          v = await open("", { character: "b" }); await v.w.suggest(); v.ep.character = "a"; v.w.line(); out.push(bar.innerHTML); v.ep.character = "b"; v.w.line(); out.push(bar.innerHTML !== "");      // somebody else stars
          await v.press({ wearNo: "b" }); out.push(Object.keys(JSON.parse(kept.lp_wear_no))); v.id = "y"; v.w.saved(); out.push(JSON.parse(kept.lp_wear_no)); return out;""")
        self.assertEqual(got, [True, "", 1, 1, "", None, 2, "", True, ["v", "x"], {"v": ["a"], "x": ["a"], "y": ["b"]}])

    def test_a_new_script_and_new_shots_never_cross(self):
        got = js("""const wait = $later(), calls = () => asked.map((a) => a[0]).filter((u) => /script|fix|autodirect/.test(u)), why = [], no = (p) => p.catch((e) => why.push(e.message));
          say["/api/autodirect"] = async () => { await wait; return { shots: [{ line: "Hi" }] }; }; say["/api/ai/script"] = say["/api/ai/fix"] = { script: "New" };
          const { ep, press } = panel({ script: "Hi", shots: [{ line: "Hi" }] }), first = press("direct"); await new Promise((r) => setTimeout(r));
          await no(press("write")); await no(press("fix")); const n = calls().length; wait.go(); await first;
          const slow = $later(); say["/api/ai/script"] = async () => { await slow; return { script: "New" }; }; const second = press("write"); await new Promise((r) => setTimeout(r));
          await no(press("direct")); await no(press("fix")); slow.go(); await second; await press("fix");
          return [n, why, calls(), ep.script];""")
        self.assertEqual(got, [1, ["The shots are being made, one moment"] * 2 + ["The script is being written, one moment"] * 2,
                               ["/api/autodirect", "/api/ai/script", "/api/ai/fix", "/api/autodirect"], "New"])

    def test_a_scary_video_opened_again_stays_scary(self):
        got = js("""say["/api/ai/script"] = { script: "New" }; const scary = () => ({ script: "Hi", shots: [{ line: "Hi" }], case_file: { kind: "mystery" } });
          const sent = async (ep, o) => { await panel(ep, o).press("write"); return asked.filter((a) => a[0] === "/api/ai/script").pop()[1].case; };
          return [await sent(scary()), await sent(scary(), { topic: "My lazy cat" }), await sent({ script: "Hi" })];""")
        self.assertEqual(got, ["mystery", "", ""])                  # (a new idea decides for itself)

    def test_the_script_comes_first_once_there_are_shots(self):
        got = js("""const seen = (shots) => { const h = panel({ script: "Hi", shots }).html(); return ['data-sp="script"', 'data-sp="fix"', 'data-sp="direct"', "data-sp-new", 'data-sp="source"', 'data-sp="write"'].map((x) => h.indexOf(x)); };
          return [seen([{ line: "Hi" }]), seen([])];""")
        self.assertEqual(got[0], sorted(got[0]))
        self.assertTrue(got[1][4] < got[1][5] < got[1][0] < got[1][1] < got[1][2] and got[1][3] == -1, got[1])

    def test_every_word_of_a_shot_has_a_name(self):
        import catalog
        cat = catalog.as_dict()
        words = {"camera": list(cat["cameras"]), "move": list(cat["moves"]), "expression": list(cat["expressions"]), "light": list(cat["lights"]), "event": list(cat["cast_verbs"]),
                 "action": [k for k in cat["anims"] if k in catalog.BUILTIN_ANIMS]}
        got = js(NAMES + f"const words = {json.dumps(words)};" + """
          const values = (html) => [...html.matchAll(/value="([^"]*)" title="([^"]*)"/g)].map((m) => m[1] === m[2] ? m[1] : "?"), out = {};
          for (const [kind, list] of Object.entries(words)) out[kind] = { bare: list.filter((w) => !SHOT_NAMES[kind][w]), old: Object.keys(SHOT_NAMES[kind]).filter((w) => !list.includes(w)),
            twice: list.length - new Set(list.map((w) => SHOT_NAMES[kind][w])).size, values: values(kind === "action" ? actionOptions(list, "wave") : wordOptions(kind, list, list[0])) };
          const made = actionOptions(["idle", "juggle_cats"], "gone_word"), set = wordOptions("camera", ["wide"], "my_cam");
          return [out, nameOfWord("action", "juggle_cats"), nameOfWord("event", "wave"), values(made), made.includes('title="gone_word" selected>gone word<'), set.includes('selected>my cam<'), (actionOptions(words.action, "wave").match(/ selected/g) || []).length];""")
        for kind, list_ in words.items():
            with self.subTest(kind):
                self.assertEqual([got[0][kind]["bare"], got[0][kind]["old"], got[0][kind]["twice"]], [[], [], 0])
                self.assertEqual(sorted(got[0][kind]["values"]), sorted(list_))              # (each once, the stored words as they are)
        self.assertEqual(got[1:], ["juggle cats", "waves", ["idle", "juggle_cats", "gone_word"], True, True, 1])

    def test_shots_are_made_one_at_a_time(self):
        got = js("""const wait = $later(); say["/api/autodirect"] = async (b) => { await wait; return { shots: [{ line: "Hi" }], set: b.set }; };
          const { p, press } = panel({ script: "Hi", set: "moon" }), first = press("direct"); let why = ""; await new Promise((r) => setTimeout(r));
          await p.redirect(false).catch((e) => { why = e.message; }); wait.go(); await first; await p.redirect(false);
          return [why, asked.filter((a) => a[0] === "/api/autodirect").length];""")
        self.assertEqual(got, ["The shots are being made already", 2])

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
          const u = panel({ set: "moon", script: "Hi", shots: [{ line: "Old" }] }, { place: "moon" });
          await u.press("noplace"); await u.press("write"); u.ep.set = "moon"; u.html(); await u.press("direct"); out.push(sets().at(-1));      // written, undone
          return out;""")
        self.assertEqual(got, [["auto", "auto"], ["auto", "auto"], "beach", "auto"])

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

    def idea(self, code):
        ideas = (ROOT / "web/js/ideas.js").read_text(encoding="utf-8")
        return js(PLACE + 'globalThis.SK = { idea: "" }; globalThis.ideaPreset = ' + ideas.split("const ideaPreset = ")[1].split("\n")[0] + """
          const go = (page) => { location.hash = "#" + page; startRoute(page); }, box = () => [START.text, START.idea?.id ?? null];
          const it = { id: "i1", topic: "Boxes", angle: "warm", source: "nasa", url: "https://nasa.gov/x", where: "" }; go("create");
          """ + code)

    def test_an_idea_goes_to_she_talks(self):
        got = self.idea("""const out = [talkPreset()];                          // nothing in the box
          startWith(null, "  my\\n own "); out.push(talkPreset());
          startWith(it, "Why boxes?"); out.push(talkPreset());
          CS.preset = { set: "park" }; out.push(talkPreset().set, talkPreset().idea);
          CS.preset = { title: "", idea: "i2" }; out.push(talkPreset()); CS.preset = null;      // (the Ideas page's own button)
          startSaved({ title: "Another" }); out.push(box()); SK.idea = "x"; startSaved(START.sent); out.push(box(), SK.idea);
          return out;""")
        self.assertEqual(got, [None, {"title": "my own"}, {"title": "Why boxes?", "topic": "Boxes - warm", "idea": "i1", "link": "https://nasa.gov/x", "where": ""},
                               "park", "i1", {"title": "", "idea": "i2"}, ["Why boxes?", "i1"], ["", None], ""])

    def test_the_box_and_the_skits_field_are_one_idea(self):
        got = self.idea("""const out = [];
          startWith(it, "Boxes"); go("skits"); out.push(SK.idea); go("gameplay"); out.push(box());      // untouched: still the picked one
          go("skits"); SK.idea = "Boxes that bite"; go("create"); out.push(box()); go("skits"); out.push(SK.idea);      // changed there
          go("create"); startWith(null, ""); go("skits"); out.push(SK.idea);                            // cleared on the start page
          go("create"); startWith(it, "Boxes"); go("skits"); SK.idea = ""; go("create"); out.push(box());      // its skit was started
          startWith(null, "next"); SK.idea = ""; go("videos"); go("create"); out.push(box()); go("skits"); out.push(SK.idea);
          go("create"); startWith(it, "x".repeat(400)); go("skits"); out.push(SK.idea.length); go("create"); out.push(START.idea.id);
          return out;""")
        self.assertEqual(got, ["Boxes", ["Boxes", "i1"], ["Boxes that bite", None], "Boxes that bite", "", ["", None], ["next", None], "next", 300, "i1"])

    def test_the_start_page_starts_no_fetch(self):
        import ideas
        import ideas_web
        for path, started in (("/api/ideas?look=1", 0), ("/api/ideas", 1)):                       # looking again while new ones come in
            h, submit = mock.Mock(path=path), mock.Mock()
            with mock.patch.object(ideas, "load", return_value={"ideas": []}):
                ideas_web.handle(h, "GET", [], submit=submit, Job=mock.Mock(), root=ROOT, jobs={})
            self.assertEqual(submit.call_count, started)
        for path, started in (("/api/ideas/fresh?n=5&look=1", 0), ("/api/ideas/fresh?n=5", 1)):
            h, submit = mock.Mock(path=path), mock.Mock()
            with mock.patch.object(ideas, "load", return_value={"ideas": []}):               # (never fetched: stale)
                ideas_web.handle(h, "GET", ["fresh"], submit=submit, Job=mock.Mock(), root=ROOT, jobs={})
            self.assertEqual(submit.call_count, started)
            self.assertEqual(h.send_json.call_args[0][0]["ideas"], [])

    def test_a_slow_page_isnt_drawn_over_another(self):
        for page, name in (("Ideas", "ideas"), ("Sets", "sets"), ("Videos", "videos"), ("Assets", "assets"), ("Sound", "sound"), ("Tiktok", "tiktok"), ("Gif", "gif"),
                           ("Logs", "logs"), ("Calendar", "calendar")):
            with self.subTest(page):
                files = ["videos.js"] * (name == "calendar") + [f"{name}.js"]
                got = page_js(f"""location.hash = "#{name}"; let go; const wait = new Promise((r) => {{ go = r; }});
                  globalThis.fetch = async () => {{ await wait; return {{ ok: true, json: async () => ({{}}) }}; }};
                  const drawn = page{page}(); location.hash = "#create"; app.innerHTML = "cards"; go(); await drawn; return app.innerHTML;""", *files)
                self.assertEqual(got, "cards")


if __name__ == "__main__":
    unittest.main()
