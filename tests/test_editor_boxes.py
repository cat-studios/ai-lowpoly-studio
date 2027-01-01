"""The editor's two boxes and its Split button (web/js/vtimeline.js, parts of it run in Node with a stand-in page; skipped without it).
python -m unittest discover tests"""
import json
import subprocess
import unittest

from test_source_box import NODE, ROOT

VT = (ROOT / "web/js/vtimeline.js").read_text(encoding="utf-8")
# a box remembers how often it was drawn; `parts` = what a selector finds in it
PAGE = """
const listeners = {}, T = { m: {}, open: null, wait: false }, turnedOn = {};
const element = (o = {}) => ({ tagName: "BUTTON", attributes: [], dataset: {}, className: "", hidden: false, value: "", defaultValue: "", type: "",
  replaceWith(x) { this.now = x; }, focus() { document.activeElement = this; }, closest() { return null; }, ...o });
const document = { activeElement: null, body: { contains: () => true }, addEventListener: (n, f) => { listeners[n] = f; }, removeEventListener() {} };
const matchMedia = () => ({ addEventListener: (n, f) => { turnedOn[n] = f; }, removeEventListener() {} });
const boxOf = (parts = {}) => ({ dataset: {}, drawn: 0, scrollTop: 0, parts, get innerHTML() { return this.html; }, set innerHTML(v) { this.html = v; this.drawn++; },
  contains(el) { return !!el && Object.values(this.parts).flat().includes(el); } });
const $$ = (q, box) => box.parts?.[q] || [], $ = (q, box) => (box.parts?.[q] || [])[0] || (q === ".vt" ? {} : null);
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
"""


def part(start, end):
    return VT[VT.index(start):VT.index(end, VT.index(start))]


def js(code):
    r = subprocess.run([NODE, "-"], input=PAGE + f"(async () => {{ {code} }})().then((v) => console.log(JSON.stringify(v ?? null)));",
                       capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        raise AssertionError(r.stderr[-1500:])
    return json.loads(r.stdout)


FILL = part("  const held = {};", "  const drawTool = ")
SOON = part("  let down = false, late = false;", "  const inspect = ")
SPLIT = part("  const split = (i) => {", "  const merge = ")


@unittest.skipUnless(NODE, "needs Node")
class Boxes(unittest.TestCase):
    def test_the_same_content_isnt_drawn_again(self):
        self.assertEqual(js(FILL + """const b = boxOf(); let bound = 0; const go = (html) => { fill(b, "script", html, () => { bound++; }); return b.drawn; };
          const out = [go("a"), go("a"), go("b")]; b.vtHtml = null; out.push(go("b"), bound); return out;"""), [1, 1, 2, 3, 4])

    def test_a_field_in_use_is_left_alone(self):
        got = js(FILL + """const field = element({ tagName: "INPUT", type: "number", value: "4", defaultValue: "" }), menu = element({ tagName: "SELECT" }), out = [];
          const b = boxOf({ fields: [field, menu] }), go = (what, html) => { T.wait = false; fill(b, what, html); out.push([b.drawn, T.wait]); };
          go("shot1", "a"); document.activeElement = field; go("shot1", "b"); go("shot2", "b");       // typed; another shot is drawn all the same
          field.defaultValue = "4"; go("shot2", "c");                                                 // taken in
          document.activeElement = T.open = menu; go("shot2", "d"); T.open = null; go("shot2", "d"); return out;""")
        self.assertEqual(got, [[1, False], [1, True], [2, False], [3, False], [3, True], [4, False]])

    def test_a_busy_button_stays_busy(self):
        got = js(FILL + """const old = element({ dataset: { sp: "write", busy: "" }, attributes: [{ name: "data-sp", value: "write" }, { name: "data-busy", value: "" }], className: "primary", label: "Writing" });
          const key = 'BUTTON[data-sp="write"]', b = boxOf({ "[data-busy]": [old] }), next = (what) => { const el = element(); b.parts[key] = [el]; fill(b, what, what + Math.random()); b.parts["[data-busy]"] = el.now ? [el.now] : []; return el.now?.label || null; };
          b.dataset.what = "script"; const out = [next("script"), next("look")]; b.parts["[data-busy]"] = []; out.push(next("script"), old.className);
          delete old.dataset.busy; out.push(next("script")); return out;""")
        self.assertEqual(got, ["Writing", None, "Writing", "", None])      # (redrawn, another tool, back again, done)

    def test_a_redraw_waits_for_the_click_that_left_the_field(self):
        got = js("""let drawn = 0, refresh = () => {}; const inspect = () => { drawn++; T.wait = false; };""" + SOON + """
          const ev = (type, target = element(), more = {}) => listeners[type]({ type, target, buttons: 0, ...more }), out = [], menu = element({ tagName: "SELECT" });
          ev("pointerdown"); soon(); soon(); await wait(50); out.push(drawn); ev("pointerup"); await wait(60); out.push(drawn);      // once, after the release
          ev("pointerdown"); soon(); ev("pointermove"); await wait(60); out.push(drawn);                         // released outside the page
          ev("pointerdown", menu); out.push(T.open === menu); soon(); await wait(40); out.push(drawn);           // a list keeps its release
          T.wait = true; ev("change", menu); await wait(40); out.push(T.open, drawn);
          T.wait = true; ev("focusout"); await wait(40); out.push(drawn);
          const field = element({ tagName: "INPUT", value: "7" }); ev("change", field); out.push(field.defaultValue); return out;""")
        self.assertEqual(got, [0, 1, 2, True, 3, None, 4, 5, "7"])

    def test_undoing_clothes_takes_back_nothing_else(self):
        undo = part("  const push = (withScript) => {", "  const html = () =>")
        got = js("T.undo = []; T.sel = null; const VT_DIRECTED = [\"set\"], refresh = () => {}, tag = () => {}, toast = () => {}, c = { TL: {} };" + undo + """
          const ep = { shots: [{ line: "a" }], set: "x", outfits: { a: "t1" } };
          push("wear"); ep.outfits = { a: "t2" }; ep.set = "y"; ep.shots[0].line = "b"; ep.captions = { size: 1 }; undo(); const out = [JSON.stringify(ep)];
          delete ep.outfits; push("wear"); ep.outfits = { a: "t3" }; undo(); out.push(ep.outfits ?? null);
          push("direct"); ep.outfits = { a: "t4" }; ep.set = "z"; undo(); out.push(ep.set, ep.outfits); return out;""")
        self.assertEqual(json.loads(got[0]), {"shots": [{"line": "b"}], "set": "y", "outfits": {"a": "t1"}, "captions": {"size": 1}})
        self.assertEqual(got[1:], [None, "y", {"a": "t4"}])

    def test_split_cuts_the_picked_shot(self):
        got = js("""const said = [], toast = (t, bad) => said.push(!!bad), push = () => {}, refresh = () => {}, actSplit = () => {}, byhand = { split: () => {} }, edited = () => {}, fresh = () => false, groupNext = () => 1, META = { catalog: { anims: {} } };
          let ep; const words = (s) => (s.line || "").split(/\\s+/).filter(Boolean), lenOf = (s) => s.duration, lay = () => { let t = 0; return { st: ep.shots.map((s) => (t += s.duration) - s.duration) }; };
          const shotAt = (t, L) => { let i = L.st.length - 1; while (i > 0 && L.st[i] > t) i--; return i; };""" + SPLIT + """
          const cut = (t, i, shots = [{ duration: 4 }, { duration: 2 }]) => { ep = { shots }; T.t = t; split(i); return ep.shots.map((s) => s.duration); };
          return [cut(1, 0), cut(5, 0), cut(0, 0), cut(5), cut(4), cut(0, 0, [{ duration: 0.3 }]), said];""")
        # inside: at the playhead; elsewhere or at its edge: in the middle; S = the shot under the playhead; at an edge or too short: no
        self.assertEqual(got, [[1, 3, 2], [2, 2, 2], [2, 2, 2], [4, 1, 1], [4, 2], [0.3], [False, False, False, False, True, True]])


if __name__ == "__main__":
    unittest.main()
