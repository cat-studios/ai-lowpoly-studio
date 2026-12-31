"""Closing a popup that has something changed in it, the messages with a button, and the arrows, run in Node with a stand-in
page (skipped without it). python -m unittest discover tests"""
import json
import re
import unittest

from test_pages_js import JS, NODE, js

# elements that keep their listeners; `gone` = what isn't on the page; every popup that opens lands in `open`
SETUP = """
const open = [], node = (gone = []) => { const e = el(), on = {}, find = e.querySelector; return Object.assign(e, { on,
  addEventListener: (k, f) => (on[k] ||= []).push(f), removeEventListener: (k, f) => { on[k] = (on[k] || []).filter((x) => x !== f); },
  querySelector(q) { return gone.some((g) => q.includes(g)) ? null : find.call(this, q); }, focus(o) { e.focused = o; },
  remove() { open.splice(open.indexOf(this), 1); } }); };
let noJob = ".status:not", sent;
document.createElement = () => { const w = node(), m = node([noJob, "[autofocus]", ".modal-body", ".primary"]); w.kids = { ".modal": m }; w.m = m; return w; };
document.body.appendChild = (w) => open.push(w);
document.querySelectorAll = () => open.slice();
const keys = {}; document.addEventListener = (k, f) => (keys[k] ||= []).push(f); document.removeEventListener = (k, f) => { keys[k] = keys[k].filter((x) => x !== f); };
const nap = (ms = 5) => new Promise((r) => setTimeout(r, ms));
const press = (key) => [...(keys.keydown || [])].forEach((f) => f({ key, preventDefault() {}, target: {} }));
const type = (w, f) => (w.m.on.input || []).forEach((g) => g({ target: { type: "text", dataset: {}, defaultValue: "", placeholder: "", value: "mine", ...f } }));
const beside = (w) => w.on.mousedown.forEach((f) => f({ target: w }));
const x = (w) => w.querySelector(".modal-x").onclick(), button = (w, i) => w.querySelector(`[data-mb="${i}"]`).onclick({ currentTarget: {} });
const NO = { label: "Cancel", value: null }, SAVE = { label: "Save", primary: true, onClick: () => "saved" };
const popup = (o = {}) => { let got = "open"; openModal({ title: "t", buttons: [NO, SAVE], ...o }).then((v) => { got = v; }); return { w: open.at(-1), got: () => got }; };
"""


def run(code):
    return js(SETUP + code)


@unittest.skipUnless(NODE, "needs Node")
class Popups(unittest.TestCase):
    def test_nothing_changed_closes_at_once(self):
        for how in ("beside(p.w)", "x(p.w)", 'press("Escape")', "button(p.w, 0)"):
            self.assertEqual(run(f"const p = popup(); {how}; await nap(); return [p.got(), open.length];"), [None, 1], how)

    def test_a_click_beside_keeps_what_was_typed(self):
        self.assertEqual(run("const p = popup(); type(p.w); beside(p.w); await nap(); return [p.got(), open.length];"), ["open", 1])

    def test_the_other_ways_out_ask_first(self):
        for how in ("x(p.w)", 'press("Escape")', "button(p.w, 0)"):
            ask = f"const p = popup(); type(p.w); {how}; await nap(); const n = open.length, before = p.got();"
            self.assertEqual(run(ask + "button(open[1], 0); await nap(); return [n, before, p.got()];"), [2, "open", "open"], how)
            self.assertEqual(run(ask + "button(open[1], 1); await nap(); return [n, before, p.got()];"), [2, "open", None], how)

    def test_it_is_asked_once(self):
        self.assertEqual(run('const p = popup(); type(p.w); x(p.w); x(p.w); await nap(); return open.length;'), 2)

    def test_escape_on_the_question_keeps_the_popup(self):
        self.assertEqual(run('const p = popup(); type(p.w); x(p.w); await nap(); press("Escape"); await nap(); return p.got();'), "open")

    def test_saving_never_asks(self):
        self.assertEqual(run("const p = popup(); type(p.w); await button(p.w, 1); await nap(); return p.got();"), "saved")

    def test_what_is_no_loss(self):
        for f in ('{ value: "" }', '{ placeholder: "Search titles" }', '{ placeholder: "🔎 Search titles" }', '{ type: "file" }', '{ dataset: { nosave: "" } }',
                  '{ type: "checkbox", checked: true, defaultChecked: true }',
                  '{ type: "select-one", value: "b", options: [{ value: "a" }, { value: "b", defaultSelected: true }] }',
                  '{ type: "select-one", value: "a", options: [{ value: "a" }, { value: "b" }] }'):
            self.assertIsNone(run(f"const p = popup(); type(p.w, {f}); beside(p.w); await nap(); return p.got();"), f)
        for f in ('{ type: "checkbox", checked: false, defaultChecked: true }', '{ type: "select-one", value: "a", options: [{ value: "a" }, { value: "b", defaultSelected: true }] }'):
            self.assertEqual(run(f"const p = popup(); type(p.w, {f}); beside(p.w); await nap(); return p.got();"), "open", f)

    def test_a_popup_whose_changes_count_already(self):
        self.assertIsNone(run('const p = popup({ buttons: [{ label: "Done", primary: true }] }); type(p.w); beside(p.w); await nap(); return p.got();'))
        self.assertIsNone(run("const p = popup({ changed: false }); type(p.w); beside(p.w); await nap(); return p.got();"))

    def test_a_popup_that_knows_itself(self):
        self.assertEqual(run("const p = popup({ changed: () => true }); beside(p.w); await nap(); return p.got();"), "open")
        self.assertIsNone(run("const p = popup({ changed: () => false }); type(p.w); beside(p.w); await nap(); return p.got();"))
        self.assertEqual(run("const p = popup({ changed: (typed) => typed() }); type(p.w); beside(p.w); await nap(); return p.got();"), "open")

    def test_a_started_job_took_what_was_typed(self):
        self.assertIsNone(run('noJob = "nothing"; const p = popup(); type(p.w); beside(p.w); await nap(); return p.got();'))

    def test_the_focus_moves_nothing(self):
        self.assertEqual(run("const p = popup(); await nap(60); return p.w.m.focused;"), {"preventScroll": True})

    def test_close_is_no_main_button(self):
        got = run('popup({ buttons: [{ label: "Close", primary: true }, { label: "Go", primary: true, onClick() {} }] }); return open[0].innerHTML;')
        self.assertNotRegex(got, r'data-mb="0" class="primary')
        self.assertRegex(got, r'data-mb="1" class="primary')


@unittest.skipUnless(NODE, "needs Node")
class Messages(unittest.TestCase):
    BAR = """const said = []; $('#toast').append = (b) => said.push(b); $('#toast').hidden = true;
      globalThis.fetch = async () => ({ ok: true, json: async () => ({ log: [], log_len: 0 }) });
      const undos = []; document.createElement = () => { const e = node(); e.append = (b) => { e.b = b; }; e.remove = () => { e.off = true; }; return e; };
      document.body.appendChild = (e) => undos.push(e); const undo = (i = 0) => undos[i].b.onclick({ stopPropagation() {} }), bar = () => ($("#toast").hidden ? "" : $("#toast").textContent);"""

    def test_undo(self):
        self.assertEqual(run(self.BAR + """let n = 0; undoable("Gone", async () => { n++; }); const first = [undos[0].textContent, undos[0].b.textContent];
          undo(); await nap(); return [first, n, undos[0].off, bar()];"""), [["Gone", "Undo"], 1, True, "It's back"])

    def test_undo_says_how_it_came_back(self):
        self.assertEqual(run(self.BAR + """undoable("Gone", async () => "It's back, but late."); undo(); await nap(); return bar();"""), "It's back, but late.")

    def test_undo_that_cannot_says_why_and_stays(self):
        self.assertEqual(run(self.BAR + """let no = true; undoable("Gone", async () => { if (no) throw new Error("being posted"); }); undo(); await nap();
          const why = [undos[1].textContent, undos[1].b.textContent]; no = false; undo(1); await nap(); return [why, bar()];"""), [["being posted", "Undo"], "It's back"])

    def test_no_message_takes_the_undo_away(self):
        self.assertEqual(run(self.BAR + """undoable("One", async () => {}); undoable("Two", async () => {}); toast("Saved"); const waits = bar(); toast("Broken", true);
          return [waits, bar(), undos.map((u) => !u.off), undos.map((u) => u.style.marginBottom)];""")[:3], ["", "Broken", [True, True]])

    def test_what_waited_comes_after_the_undo(self):
        self.assertEqual(run("const real = setTimeout; globalThis.setTimeout = (f, ms) => real(f, ms / 100);" + self.BAR + """undoable("One", async () => {}); toast("Saved");
          await new Promise((r) => real(r, 110)); return [undos[0].off, bar()];"""), [True, "Saved"])

    def test_a_job_that_failed_opens_from_its_message(self):
        self.assertEqual(run(self.BAR + """jobFailed({ id: "a" }, "The GIF couldn't be made"); const t = $("#toast").textContent, b = said[0];
          b.onclick({ stopPropagation() {} }); return [t, b.textContent, JOBUI.openLog, JOBUI.open];"""), ["The GIF couldn't be made", "Details", "a", True])
        self.assertEqual(run(self.BAR + 'jobFailed({ id: "a", stopped: true }, "No"); return [$("#toast").textContent, said.length];'), ["Stopped", 0])


@unittest.skipUnless(NODE, "needs Node")
class Calendar(unittest.TestCase):
    ASK = """const asked = []; let fail = ""; META = { settings: {} };
      api = async (how, url, body) => { asked.push([how, url, body]); if (fail && how === "PUT") throw new Error(fail); return { item: back }; };
      pageCalendar = () => {}; VID_ALL = [];
      let back = {}, buttons; openModal = async (o) => { if (!o.title.includes('Scheduled')) return true; buttons = o.buttons; return null; };      // (every question: yes)
      const it = { id: "p1", platform: "facebook", status: "waiting", at: NOW, video: "v", spec: { caption: "old" } }, m = el();
      m.kids = { "[data-calcap]": { value: "typed" } }; m.querySelectorAll = () => [{ dataset: { calopt: "title" }, value: "T" }];
      await calItem(it, "V", {}); const post = buttons.find((b) => /Post now/.test(b.label)), save = buttons.find((b) => /Save/.test(b.label));"""

    def test_post_now_sends_what_was_typed(self):
        spec = {"at": None, "spec": {"caption": "typed", "title": "T"}}
        self.assertEqual(js(self.ASK + "await post.onClick(m); return asked.map(([h, u, b]) => [h, u, b ?? null]);", "videos.js", "calendar.js"),
                         [["PUT", "/api/schedule/p1", spec], ["POST", "/api/schedule/p1/now", None]])

    def test_what_cannot_be_saved_is_not_posted(self):
        self.assertEqual(js(self.ASK + """fail = "too long"; const e = await post.onClick(m).catch((x) => x.message); return [e, asked.length];""", "videos.js", "calendar.js"), ["too long", 1])

    def test_undo_says_when_it_came_back_as_missed(self):
        for item, want in (({"status": "missed", "error": "its time passed while it was deleted - pick a new time"}, "It's back, but its time passed while it was deleted - pick a new time."),
                           ({"status": "waiting"}, "")):
            self.assertEqual(js(self.ASK + f"let undo; undoable = (msg, f) => {{ undo = f; }}; back = {json.dumps(item)}; await calDelete(it); return await undo();", "videos.js", "calendar.js"), want)


class Words(unittest.TestCase):
    def test_no_folder_names_and_no_see_the_log(self):
        for f in ("actors", "assets", "calendar", "core", "gameplay", "gif", "ideas", "imported", "mappick", "sets", "stats"):
            text = re.sub(r"(?m)^\s*//.*$", "", (JS / f"{f}.js").read_text(encoding="utf-8"))
            self.assertNotRegex(text, r"\.trash|trash folder|see (the|its) log", f)

    def test_turning_a_page_is_no_play_button(self):
        for f in ("core", "calendar"):
            text = (JS / f"{f}.js").read_text(encoding="utf-8")
            self.assertIn("⏴", text)
            self.assertNotIn("◀", text)
        icons = (JS / "icons_data.js").read_text(encoding="utf-8")
        for mark, name in (("⏴", "chevron-left"), ("⏵", "chevron-right")):
            self.assertIn(f'"{mark}": "{name}"', icons)
            self.assertIn(f'"{name}": "<path', icons)


if __name__ == "__main__":
    unittest.main()
