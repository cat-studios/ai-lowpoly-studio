"""The box "What is this based on?" on the Create page (web/js/create.js scriptPanel, run in Node; skipped without it) and the
fact check of shots that aren't saved (/api/factcheck).
python -m unittest discover tests"""
import contextlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "web"), str(ROOT / "pipeline")]
NODE = shutil.which("node")

# a panel without a page: `asked` = the calls, `api` answers from `say` (a value, or a promise the test settles itself)
PAGE = """
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const $ = () => null, $$ = () => [], guard = (f) => f, titleCase = (s) => s, vzRuns = () => [], vzCarry = () => 0, toasts = [];
const toast = (t) => toasts.push(t), busy = (b, l, f) => f(), uiConfirm = async () => true;
const localStorage = { getItem: () => null };
const META = { characters: ["a"], settings: { active_character: "a", facts: { check: true } },
  catalog: { templates: [], cameras: {}, moves: {}, anims: {}, expressions: [] } };
const asked = [], say = {};
const vzShot = (s) => s;                            // visuals.js
const api = async (m, url, body) => { asked.push([url, body]); const a = say[url]; return typeof a === "function" ? a(body) : a; };
let WATCH = (job, box, done) => done(job);
const watchJob = (...a) => WATCH(...a);
const $later = () => { let go; const p = new Promise((r) => { go = r; }); return Object.assign(p, { go }); };
say["/api/actors"] = { actors: [] };
say["/api/ai/source"] = ({ given }) => (given.includes("bad") ? { error: "No text there." } : given.startsWith("http")
  ? { url: given, title: "Page " + given.slice(-1), text: "Text of it." } : { url: "", title: "", text: given });
const panel = (ep, o = {}) => {
  ep = Object.assign({ title: "T", shots: [], template: "what_if" }, ep);
  const p = scriptPanel({ ep, root: { isConnected: true }, redraw() {}, undoPoint() {}, directed() {}, save: async () => {}, id: () => "x", ...o }), box = {};
  p.bind(box);
  return { ep, p, html: p.html, type: (value) => { const e = { target: { value, dataset: { sp: "source" } } }; box.oninput(e); box.onchange(e); return p.settled(); },
    kind: (value) => box.onchange({ target: { value, dataset: { sp: "kind" } } }),
    press: (sp) => box.onclick({ target: { closest: () => ({ dataset: { sp }, matches: () => false }) } }) };
};
"""


def js(code):
    src = PAGE + (ROOT / "web/js/create.js").read_text(encoding="utf-8").replace('"use strict";', "", 1) \
        + f"\n(async () => {{ {code} }})().then((v) => console.log(JSON.stringify(v ?? null)));"
    r = subprocess.run([NODE, "-"], input=src, capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        raise AssertionError(r.stderr[-1500:])
    return json.loads(r.stdout)


@unittest.skipUnless(NODE, "needs Node")
class Box(unittest.TestCase):
    def test_a_link_is_read_written_from_and_replaced(self):
        new, sent, used, old, gone = js("""
            say["/api/ai/script"] = (b) => ({ script: "Hi", source: b.source });
            const x = panel(), out = [];
            await x.type("https://a.b/1"); out.push([x.ep.source, x.html()]);
            await x.press("write"); out.push(asked.find((a) => a[0] === "/api/ai/script")[1].source, [x.ep.source, x.html()]);
            await x.type("https://a.b/2"); out.push([x.ep.source, x.html()]);
            await x.press("nosource"); out.push([x.ep.source, x.html()]);
            return out;""")
        self.assertEqual(new[0], {"url": "https://a.b/1", "title": "Page 1", "text": "Text of it.", "how": "new"})
        self.assertIn("Read: “Page 1” (a.b)", new[1])
        self.assertEqual(sent["url"], "https://a.b/1")
        self.assertIn("The script is based on “Page 1” (a.b)", used[1])
        self.assertEqual(old[0]["how"], "old")
        self.assertIn("Write it again to use this one.", old[1])
        self.assertNotIn("Page 1", old[1])
        self.assertEqual(gone[0], {"url": "", "title": "", "text": "", "how": "old"})
        self.assertIn("Write it again to leave it out.", gone[1])

    def test_an_unreadable_page_stops_the_writer(self):
        ep, calls, said, html = js("""
            const x = panel({ script: "Mine" }); await x.type("https://bad"); await x.press("write");
            return [x.ep, asked.map((a) => a[0]), toasts, x.html()];""")
        self.assertEqual((ep["script"], "source" in ep, said), ("Mine", False, ["No text there."]))
        self.assertNotIn("/api/ai/script", calls)
        self.assertIn("No text there.", html)

    def test_late_answers_never_replace_newer_ones(self):
        read, wrote = js("""
            const slow = $later(), fast = say["/api/ai/source"];
            say["/api/ai/source"] = (b) => (b.given.endsWith("1") ? slow : fast(b));
            const x = panel(); x.type("https://a.b/1"); const two = x.type("https://a.b/2");
            slow.go({ url: "https://a.b/1", title: "Old", text: "Old." }); await two;
            const read = x.ep.source.url;
            const s = $later(); say["/api/ai/script"] = (b) => s.then(() => ({ script: "Hi", source: b.source }));
            const w = x.press("write"); await new Promise((r) => setTimeout(r, 5));
            await x.type("https://a.b/3"); s.go(); await w;
            return [read, x.ep.source];""")
        self.assertEqual(read, "https://a.b/2")
        self.assertEqual((wrote["url"], wrote["how"]), ("https://a.b/3", "old"))

    def test_wikipedia_found_by_the_writer_is_not_the_users(self):
        html, sent, none = js("""
            const wiki = { url: "https://en.wikipedia.org/wiki/Cat", title: "Cat", text: "Cats." };
            say["/api/ai/script"] = { script: "Hi", source: wiki };
            let x = panel(); await x.press("write");
            x = panel(JSON.parse(JSON.stringify(x.ep)));               // a reload
            const html = x.html(); asked.length = 0;
            say["/api/ai/script"] = { script: "Hi", source: null }; await x.press("write");
            return [html, asked.find((a) => a[0] === "/api/ai/script")[1].source, [x.ep.source, x.html()]];""")
        self.assertIn("Wikipedia: Cat ↗", html)
        self.assertIn('placeholder="https://..."></textarea>', html)
        self.assertIsNone(sent)
        self.assertIsNone(none[0])
        self.assertIn("No source: told as a story", none[1])

    def test_a_page_the_studio_found_is_named_after_its_site(self):
        wiki, nasa, fake, untitled = js("""
            const pages = [["https://en.wikipedia.org/wiki/Cat", "Cat"], ["https://www.nasa.gov/moon", "Moon"], ["https://notwikipedia.org/a", "Cat"], ["https://a.b/1", ""]];
            return pages.map(([url, title]) => panel({ script: "Hi", source: { url, title, text: "Words.", how: "found" } }).html());""")
        self.assertIn(">Wikipedia: Cat ↗</a>", wiki)
        self.assertIn('href="https://www.nasa.gov/moon" target="_blank" rel="noopener">“Moon” (nasa.gov) ↗</a>', nasa)
        self.assertIn(">“Cat” (notwikipedia.org) ↗</a>", fake)
        self.assertIn(">a.b ↗</a>", untitled)

    def test_an_idea_brings_its_page(self):
        got = js("""
            const links = ["nasa", "hackernews", "wikipedia", "reddit", "mine"].map((source) => ideaPage({ source, url: "https://a.b/1" }));
            const x = panel(); x.p.useIdea({ id: "i", topic: "t", source: "nasa", url: "https://a.b/1" }); await x.p.settled();
            const first = x.ep.source.url;
            x.p.useIdea({ id: "j", topic: "t", source: "reddit", url: "https://a.b/2" }); await x.p.settled();
            const second = x.ep.source;
            x.p.useIdea({ id: "k", topic: "t", source: "nasa", url: "https://bad" }); await x.p.settled();
            const html = x.html();
            await x.type("My own words here."); x.p.useIdea({ id: "l", topic: "t", source: "nasa", url: "https://a.b/1" }); await x.p.settled();
            return [links.map(Boolean), first, second ?? null, html, x.ep.source.text];""")
        self.assertEqual(got[0], [True, True, True, False, False])
        self.assertEqual((got[1], got[2], got[4]), ("https://a.b/1", None, "My own words here."))
        self.assertIn("couldn&#39;t be read, so it isn&#39;t used", got[3])

    def test_an_ideas_wikipedia_page_is_the_english_one(self):
        got = js("""return ["https://en.wikipedia.org/wiki/X", "https://notwikipedia.org/x", "https://lt.wikipedia.org/wiki/X", "https://lt.m.wikipedia.org/wiki/X", "https://wikipedia.org/wiki/X"]
            .map((url) => !!ideaPage({ source: "wikipedia", url }));""")
        self.assertEqual(got, [True, True, False, False, False])

    def test_a_made_up_kind_isnt_written_from_an_ideas_page(self):
        idea, again, mine, fact = js("""
            META.catalog.templates = [{ id: "fake_lore", made_up: true }, { id: "what_if", made_up: false }];
            say["/api/ai/script"] = (b) => ({ script: "Hi", source: b.source });
            const sent = () => asked.filter((a) => a[0] === "/api/ai/script").at(-1)[1].source, it = { id: "i", topic: "t", source: "nasa", url: "https://a.b/1" }, out = [];
            let x = panel({ template: "fake_lore" }); x.p.useIdea(it); await x.p.settled(); await x.press("write"); out.push([sent(), x.ep.source, x.html()]);
            await x.type("https://a.b/1"); await x.press("write"); out.push([sent(), x.ep.source]);            // pasted: now it's theirs
            x = panel({ template: "fake_lore" }); await x.type("My own words."); await x.press("write"); out.push(sent());
            x = panel(); x.p.useIdea(it); await x.p.settled(); await x.press("write"); out.push([sent(), x.ep.source]);
            return out;""")
        page = {"url": "https://a.b/1", "title": "Page 1", "text": "Text of it."}
        self.assertEqual(idea[:2], [None, None])
        self.assertIn("made up, so the idea&#39;s page isn&#39;t used", idea[2])
        self.assertIn('placeholder="https://..."></textarea>', idea[2])                # the box doesn't show a link that isn't used
        self.assertEqual(again, [page, page])
        self.assertEqual(mine["text"], "My own words.")
        self.assertEqual(fact, [page, {**page, "idea": True}])

    def test_the_ideas_page_is_back_for_a_factual_kind(self):
        lore, fact, auto, directed, other, gone = js("""
            META.catalog.templates = [{ id: "fake_lore", made_up: true }, { id: "pov", made_up: true }, { id: "what_if", made_up: false }];
            say["/api/ai/script"] = (b) => ({ script: "Hi", source: b.source });
            const it = { id: "i", topic: "t", source: "nasa", url: "https://a.b/1" }, out = [];
            const sent = () => asked.filter((a) => a[0] === "/api/ai/script").at(-1)[1].source;
            const go = async () => { const x = panel({ template: "fake_lore" }); x.p.useIdea(it); await x.p.settled(); await x.press("write"); return x; };
            let x = await go(); x.kind("pov"); await x.press("write"); out.push([sent(), x.html()]);
            x.kind("what_if"); const html = x.html(), how = x.ep.source.how; await x.press("write"); out.push([html, how, sent(), x.ep.source, x.html()]);
            x = await go(); x.kind(""); await x.press("write"); out.push([sent(), x.ep.source, x.html()]);
            say["/api/autodirect"] = { shots: [{ line: "Hi" }], start: "front" };
            x = await go(); x.kind(""); await x.press("direct"); out.push([x.ep.template, x.html()]);
            x = await go(); await x.type("My own words."); x.kind("what_if"); out.push(x.ep.source.text);
            x = await go(); await x.press("noidea"); x.kind("what_if"); out.push([x.ep.source, x.html()]);
            return out;""")
        page = {"url": "https://a.b/1", "title": "Page 1", "text": "Text of it."}
        note = "made up, so the idea&#39;s page isn&#39;t used"
        self.assertIsNone(lore[0])
        self.assertIn(note, lore[1])                                                   # still true after a second made-up one
        self.assertIn(">https://a.b/1</textarea>", fact[0])
        self.assertIn("Read: “Page 1” (a.b)", fact[0])
        self.assertEqual(fact[1:4], ["new", page, {**page, "idea": True}])
        self.assertEqual(auto[:2], [page, {**page, "idea": True}])
        self.assertEqual(other, "My own words.")
        self.assertIsNone(gone[0])
        self.assertEqual(directed[0], "method")                                       # "" = the method (no AI asked)
        for html in (fact[0], fact[4], auto[2], directed[1], gone[1]):
            self.assertNotIn(note, html)

    def test_the_method_is_the_default_and_options_force_a_kind(self):
        new, old, back, sent = js("""
            META.catalog.templates = [{ id: "what_if", name: "What if" }, { id: "method", name: "The method" }];
            say["/api/ai/script"] = { script: "Hi" };
            const x = panel({ template: "" }), y = panel({ template: "what_if" }), out = [x.html(), y.html()];
            y.kind(""); out.push([y.ep.template, y.html()]);
            await x.press("write"); out.push([x.ep.template, asked.some((a) => a[0] === "/api/ai/kind"), asked.at(-1)[1].template]);
            return out;""")
        self.assertIn('data-sp-opts ><summary>Options ', new)                    # (folded: nothing in it was changed)
        self.assertIn('<option value="" selected>✨ The method - the script decides</option>', new)
        self.assertEqual(new.count("The method"), 1)                                   # (not twice: once as the default)
        self.assertIn('data-sp-opts open>', old)
        self.assertIn('<option value="what_if" selected>', old)
        self.assertEqual(back[0], "method")
        self.assertIn('data-sp-opts >', back[1])
        self.assertEqual(sent, ["method", False, "method"])

    def test_a_removed_page_pasted_again_is_the_users(self):
        got = js("""
            const out = [];
            for (const away of [(x) => x.press("nosource"), (x) => x.type("")]) {
              const x = panel(); x.p.useIdea({ id: "i", topic: "t", source: "nasa", url: "https://a.b/1" }); await x.p.settled();
              await away(x); await x.type("https://a.b/1"); out.push(x.ep.source);
            }
            return out;""")
        self.assertEqual(got, [{"url": "https://a.b/1", "title": "Page 1", "text": "Text of it.", "how": "new"}] * 2)

    def test_the_page_knows_the_made_up_kinds(self):
        import templates
        self.assertEqual({t["id"] for t in templates.as_list() if t["made_up"]}, templates.MADE_UP)

    def test_an_auto_made_videos_page_is_written_from_again(self):
        sent = js("""
            say["/api/ai/script"] = (b) => ({ script: "Hi", source: b.source });
            const x = panel({ script: "Old.", source: { url: "https://a.b/1", title: "Page 1", text: "Text of it.", idea: true } });
            await x.press("write"); return [asked.at(-1)[1].source.url, x.ep.source.idea, x.html().includes("based on “Page 1” (a.b)")];""")
        self.assertEqual(sent, ["https://a.b/1", True, True])

    def test_an_ideas_page_taken_out_and_pasted_again_is_yours(self):
        back, pasted = js("""
            const page = { url: "https://a.b/1", title: "Page 1", text: "Text of it.", idea: true }, x = panel({ script: "Old.", source: page });
            await x.type("https://a.b/2"); await x.type("https://a.b/1"); const back = x.ep.source;
            await x.press("nosource"); await x.type("https://a.b/1"); return [back, x.ep.source];""")
        page = {"url": "https://a.b/1", "title": "Page 1", "text": "Text of it."}
        self.assertEqual((back, pasted), ({**page, "idea": True}, page))

    def test_strangers_text_stays_text(self):
        html = js("""const s = { url: "javascript:alert(1)", title: "<script>x</script>", text: "t" };
            return panel({ source: s, script: "a" }).html() + panel({ source: { ...s, how: "found" }, script: "a" }).html();""")
        self.assertNotIn("<script>", html)
        self.assertNotIn("href=\"javascript", html)

    def test_directing_checks_once_and_saves_nothing(self):
        calls, saved, shown, off, plain = js("""
            let saved = 0;
            say["/api/autodirect"] = { shots: [{ line: "Cats sleep.", camera: "medium" }], start: "front" };
            const claim = { verdict: "supported", claim: "Cats sleep.", source: "", from: "yours" };
            say["/api/factcheck"] = { status: "done", result: { status: "done", claims: [claim] } };
            const go = async (ep) => { const x = panel(ep, { save: async () => { saved++; } }); await x.press("direct"); await new Promise((r) => setTimeout(r, 5)); return x; };
            const src = { url: "", title: "", text: "Cats sleep a lot." };
            const x = await go({ script: "Cats sleep.", source: src });
            const calls = asked.filter((a) => a[0] === "/api/factcheck").map((a) => a[1]);
            say["/api/factcheck"] = { status: "failed", result: {} };
            const off = await go({ script: "Cats sleep.", source: src });
            const n = asked.length; await go({ script: "Cats sleep." });
            return [calls, saved, x.html(), off.html(), asked.slice(n).map((a) => a[0])];""")
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0]["episode"]["shots"], [{"line": "Cats sleep."}])
        self.assertEqual(calls[0]["episode"]["source"]["text"], "Cats sleep a lot.")
        self.assertEqual(saved, 0)
        self.assertIn("checked against your text", shown)
        self.assertIn("couldn't be checked this time", off)
        self.assertNotIn("/api/factcheck", plain)


    CHECKED = """
        say["/api/autodirect"] = (b) => ({ shots: [{ line: b.script }], start: "front" });
        const result = (from, source, verdict) => ({ status: "done", result: { status: "done", fixed: 1, fixed_script: "Old fixed.",
          claims: [{ verdict, claim: "C.", source, from }] } });
        const tick = () => new Promise((r) => setTimeout(r, 5));
    """

    def test_a_check_belongs_to_the_script_it_started_with(self):
        for press in ("direct", "facts"):
            script, html, kept, refused, said = js(self.CHECKED + f"""
                const go = $later(); say["/api/factcheck"] = () => go.then(() => result("yours", "", "contradicted"));
                let x = panel({{ script: "Old.", template: "quick_facts", shots: [{{ line: "Old." }}] }});
                const p = x.press("{press}"); await tick(); x.ep.script = "Typed meanwhile."; go.go(); await p; await tick();
                const html = x.html();
                x = panel({{ script: "Old.", template: "quick_facts", shots: [{{ line: "Old." }}] }});
                await x.press("{press}"); await tick(); const kept = x.html();
                x.ep.script = "Typed after."; toasts.length = 0; await x.press("usefix");
                return ["", html, kept, x.ep.script, toasts];""")
            self.assertNotIn("Use the fixed lines", html, press)
            self.assertNotIn("waiting or running", html, press)
            self.assertIn("Use the fixed lines", kept, press)
            self.assertEqual(refused, "Typed after.", press)
            self.assertIn("has changed since this check", said[0], press)

    def test_the_result_says_only_what_was_checked(self):
        bad, unknown, good = js(self.CHECKED + """
            const out = [];
            for (const v of ["contradicted", "unknown", "supported"]) {
              say["/api/factcheck"] = result("yours", "", v); toasts.length = 0;
              const x = panel({ script: "Old.", template: "quick_facts" }); await x.press("direct"); await tick();
              out.push([x.html().includes("checked against your text"), toasts.some((t) => t.includes("1 fact may be wrong"))]);
            }
            return out;""")
        self.assertEqual((bad, unknown, good), ([True, True], [False, False], [True, False]))

    def test_directing_again_stops_only_its_own_check(self):
        stopped = js("""
            say["/api/autodirect"] = { shots: [{ line: "a" }], start: "front" };
            let n = 0; say["/api/factcheck"] = () => ({ id: "job" + ++n, status: "running" });
            const x = panel({ script: "Old.", template: "quick_facts" }), tick = () => new Promise((r) => setTimeout(r, 5));
            WATCH = () => {}; await x.press("direct"); await tick(); await x.press("direct"); await tick();
            return asked.map((a) => a[0]).filter((u) => u.includes("/stop"));""")
        self.assertEqual(stopped, ["/api/jobs/job1/stop"])

    def test_the_same_source_back_is_the_scripts_own(self):
        link, text, other = js("""
            say["/api/ai/script"] = (b) => ({ script: "Hi", source: b.source });
            const out = [];
            for (const a of ["https://a.b/1", "My own words."]) {
              let x = panel(); await x.type(a); await x.press("write");
              x = panel(JSON.parse(JSON.stringify(x.ep)));                  // a reload
              await x.type("https://a.b/2"); await x.type("https://bad"); await x.type(a); out.push(x.ep.source.how ?? "used");
              if (out.length === 2) { await x.type("Other words."); out.push(x.ep.source.how); }
            }
            return out;""")
        self.assertEqual((link, text, other), ("used", "used", "old"))

    def test_another_ideas_page_goes_after_a_reload_too(self):
        got = js("""
            say["/api/ai/script"] = (b) => ({ script: "Hi", source: b.source });
            const out = [], next = { id: "j", topic: "t", source: "wikipedia", url: "https://a.b/2" };
            for (const write of [false, true]) {
              let x = panel(); x.p.useIdea({ id: "i", topic: "t", source: "nasa", url: "https://a.b/1" }); await x.p.settled();
              if (write) await x.press("write");
              x = panel(JSON.parse(JSON.stringify(x.ep))); x.p.useIdea(next); await x.p.settled(); out.push(x.ep.source.url);
            }
            return out;""")
        self.assertEqual(got, ["https://a.b/2", "https://a.b/2"])

    def test_a_long_text_says_it_was_cut(self):
        import source
        texts = ["word " * 5000, "word " * 3999 + "end." + "[3]" * 10, "Short words here."]
        say = {t.strip(): source.read(t) for t in texts}
        got = js(f"""
            const say2 = {json.dumps(say)}, out = []; say["/api/ai/source"] = (b) => say2[b.given.trim()];
            for (const t of Object.keys(say2)) {{ const x = panel(); await x.type(t); out.push([x.html().includes("only the first part is used"), Object.keys(x.ep.source)]); }}
            return out;""")
        self.assertEqual([cut for cut, _ in got], [True, False, False])
        for _, keys in got:
            self.assertEqual(keys, ["url", "title", "text", "how"])       # (saved with the video)

    def test_make_it_better_sends_the_source_of_the_script(self):
        got = js("""
            META.catalog.templates = [{ id: "pov", made_up: true }, { id: "what_if" }];
            const wiki = { url: "https://en.wikipedia.org/wiki/Cat", title: "Cat", text: "Cats." }, out = [];
            say["/api/ai/fix"] = { script: "Better." };
            const go = async (x) => { asked.length = 0; await x.press("fix"); out.push(asked.find((a) => a[0] === "/api/ai/fix")[1].source?.url ?? null); };
            say["/api/ai/script"] = (b) => ({ script: "Hi", source: b.source });
            let x = panel(); await x.type("https://a.b/1"); await x.press("write"); await go(x);
            await x.type("https://a.b/2"); await go(x);                     // only stands in the box
            await x.press("nosource"); await go(x);
            x = panel({ script: "Mine" }); await go(x); await x.type("https://a.b/1"); await go(x);
            say["/api/ai/script"] = { script: "Hi", source: wiki };
            x = panel(); await x.press("write"); await go(x); x.ep.template = "pov"; await go(x);
            x = panel(JSON.parse(JSON.stringify(x.ep))); await go(x);       // a reload
            await go(panel({ template: "pov", script: "a", source: { ...wiki, idea: true } })); await go(panel({ template: "pov", script: "a", source: wiki }));
            return out;""")
        one, wiki = "https://a.b/1", "https://en.wikipedia.org/wiki/Cat"
        self.assertEqual(got, [one, one, one, None, None, wiki, None, None, None, wiki])

    def test_a_hand_edited_source(self):
        html = js("""return panel({ source: { url: { a: 1 }, title: ["x"], text: "Words." }, script: "a" }).html();""")
        self.assertNotIn("[object", html)
        self.assertIn("based on your text", html)

    def test_the_automatic_check_sends_a_clean_source(self):
        sent = js(self.CHECKED + """
            say["/api/factcheck"] = result("wikipedia", "", "supported");
            for (const source of ["https://x", ["x"], { url: 5, title: ["x"], text: "Words." }]) {
              await panel({ script: "Old.", template: "quick_facts", source }).press("direct"); await tick();
            }
            return asked.filter((a) => a[0] === "/api/factcheck").map((a) => a[1].episode.source);""")
        self.assertEqual(sent, [None, None, {"url": "", "title": "", "text": "Words."}])

    def test_the_button_stops_the_waiting_automatic_check(self):
        calls = js(self.CHECKED + """
            let n = 0; say["/api/factcheck"] = () => ({ id: "job" + ++n, status: "queued" }); WATCH = () => {};
            const x = panel({ script: "Old.", template: "quick_facts" });
            await x.press("direct"); await tick(); await x.press("facts"); await tick();
            return asked.map((a) => a[0]).filter((u) => /stop|factcheck/.test(u));""")
        self.assertEqual(calls, ["/api/factcheck", "/api/jobs/job1/stop", "/api/factcheck"])

    def editor(self):                # editorPage's own save
        page = (ROOT / "web/js/videos.js").read_text(encoding="utf-8")
        return "let known = null; const vtKey = (s) => s._k, preset = null, WR = { saved() {} }, castChoice = {}; " + page[page.index("  const cleanEp = "):page.index("  const savedOld = ")]

    def test_a_video_changed_elsewhere_is_asked_about(self):
        for pick, forced, err in (("mine", [False, True], None), ("other", [False], "the other version"), (None, [False], "Not saved")):
            sent, why, opened, dirty = js(f"""
                let id = "v", opened = 0, UNSAVED = () => true; const ep = {{ title: "T", shots: [{{ line: "a", _k: 3, _tl: {{}} }}] }}, root = {{ isConnected: true }};
                const SP = {{ settled: async () => {{}}, typed: () => [] }}, VZ = {{ settle() {{}} }}, openModal = async () => {json.dumps(pick)}, pageCreate = async () => {{ opened++; }};
                say["/api/episodes/v/apply"] = (b) => {{ if (!b.force) throw Object.assign(new Error("x"), {{ status: 409 }}); return {{ base: b.episode }}; }};
                {self.editor()}
                ep.title = "U"; let why = null;
                await save().catch((e) => {{ why = e.message; }});
                return [asked.map((a) => a[1]), why, opened, stateNow() !== saved];""")
            self.assertEqual([bool(b.get("force")) for b in sent], forced)
            self.assertEqual(sent[0]["episode"], {"title": "U", "shots": [{"line": "a"}]})
            self.assertEqual((why is None, opened, dirty), (err is None, int(pick == "other"), pick != "mine"))
            self.assertIn(err or "", why or "")

    def test_what_differs_in_the_settings(self):
        page = (ROOT / "web/js/core.js").read_text(encoding="utf-8")
        fn = page[page.index("function changesOf("):page.index("/* ------------------------------------------------------------------ jobs */")]
        old = {"a": {"b": 1, "c": [1, 2], "d": {"e": ""}}, "voice": {"engine": "edge", "name": "x"}, "l": [1]}
        new = {"a": {"b": 1, "c": [2], "d": {"e": "k", "f": {"g": True}}}, "voice": {"engine": "local"}, "l": []}
        self.assertEqual(js(f"{fn} return [changesOf({json.dumps(old)}, {json.dumps(new)}), changesOf({json.dumps(old)}, {json.dumps(old)})];"),
                         [{"a": {"c": [2], "d": {"e": "k", "f": {"g": True}}}, "voice": {"engine": "local", "name": None}, "l": []}, {}])

    def test_a_late_save_leaves_the_page_that_is_open_now_alone(self):
        save = self.editor()
        for here in (True, False):
            put, went, kept = js(f"""
                say["/api/episodes/new_id"] = {{ ok: true, mended: {{}} }}; let id = ""; const ep = {{ title: "T", shots: [] }}, root = {{}}, SP = {{ settled: async () => {{}}, typed: () => [] }}, VZ = {{ settle() {{}} }}, went = [], kept = [];
                const episodeId = () => "new_id", history = {{ replaceState: (a, b, url) => went.push(url) }};
                const document = {{ body: {{ contains: () => {json.dumps(here)} }} }}, localStorage = {{ setItem: (k, v) => kept.push(v) }};
                {save}
                await save(); return [asked.map((a) => a[0]), went, kept];""")
            self.assertEqual(put, ["/api/episodes/new_id"])
            self.assertEqual((went, kept), (["#create/new_id"], ["new_id"]) if here else ([], []))


class Route(unittest.TestCase):
    def ask(self, tmp, body):
        import make_web
        sv, h = mock.Mock(ROOT=Path(tmp), PIPE=ROOT / "pipeline"), mock.Mock()
        h.body_json.return_value = body
        with mock.patch.object(make_web, "SV", sv), mock.patch("factcheck.ROOT", Path(tmp)):
            make_web.handle(h, "POST", ["factcheck"])
        return sv

    def test_wrong_shapes_are_refused(self):
        ok = {"shots": [{"line": "Hi"}]}
        bad = ([], "x", {"episode": []}, {"episode": {}}, {"episode": {"shots": []}}, {"episode": {"shots": ["a"]}},
               {"episode": {"shots": [{"line": 5}]}}, {"episode": {**ok, "script": 5}}, {"episode": {**ok, "source": "x"}},
               {"episode": {**ok, "source": {"text": ["x"]}}}, {"episode": {"shots": [{"line": "x" * 600_000}]}})
        with tempfile.TemporaryDirectory() as tmp:
            for body in bad:
                with self.assertRaises(ValueError, msg=str(body)[:60]):
                    self.ask(tmp, body)
            self.assertEqual(list(Path(tmp).iterdir()), [])

    def test_a_check_leaves_nothing_however_it_ends(self):
        import server
        with tempfile.TemporaryDirectory() as tmp:
            build = Path(tmp) / "build"
            for name, own in (("facts_0123456789ab", True), ("facts_ba9876543210", False), ("facts_of_life", True)):
                (build / name).mkdir(parents=True)
                (build / name / (f"{name}.json" if own else "facts.json")).write_text("{}")
            around = self.ask(tmp, {"episode": {"shots": [{"line": "Hi"}]}}).Job.call_args.kwargs["around"]
            self.assertEqual(len(list(build.iterdir())), 3)                 # waiting in line: nothing on disk
            see = "import pathlib,sys; print(len(list(pathlib.Path(sys.argv[1]).glob('facts_*/facts_*.json')))); sys.exit(int(sys.argv[2]))"
            with mock.patch.object(server, "save_jobs"), mock.patch.object(server, "logs"):
                for code in "01":
                    job = server.Job("factcheck", "Fact check", [sys.executable, "-c", see, str(build), code], around=around)
                    server.run_job(job)
                    self.assertEqual((job.status, job.log), (("failed" if code == "1" else "done"), ["2"]))       # its own + facts_of_life
                job = server.Job("factcheck", "Fact check", ["no-such-program"], around=around)
                server.run_job(job)
                self.assertEqual(job.status, "failed")
            self.assertEqual(sorted(d.name for d in build.iterdir()), ["facts_ba9876543210", "facts_of_life"])

    def test_retry_makes_the_folder_again(self):
        import server
        old = server.Job("factcheck", "Fact check", ["x"], around=contextlib.nullcontext)
        old.status = "failed"
        with mock.patch.dict(server.JOBS, {old.id: old}), mock.patch.object(server, "submit") as submit:
            server.Handler.api(mock.Mock(), "POST", ["jobs", old.id, "retry"])
        self.assertIs(submit.call_args.args[0].around, contextlib.nullcontext)

    def test_a_check_of_unsaved_shots_is_not_offered_after_a_restart(self):
        import jobsave
        import server
        check = server.Job("factcheck", "Fact check", ["x"], around=contextlib.nullcontext)
        other = server.Job("factcheck", "Fact check", ["x"])
        with mock.patch.object(server, "JOBS", {j.id: j for j in (check, other)}), \
                mock.patch.object(server, "LANES", {"other": [check, other]}), mock.patch.object(jobsave, "save") as save:
            server.save_jobs()
        save.assert_called_once_with([other], {"other": [other]})

    def start(self, tmp):
        """server.main() without a port, threads or logs -> jobsave.recover's mock"""
        import jobsave
        import server
        import studiotrace
        import update_web
        with contextlib.ExitStack() as on, contextlib.redirect_stdout(io.StringIO()):
            for name in ("StudioServer", "logs", "watchdog", "threading", "submit"):
                on.enter_context(mock.patch.object(server, name))
            on.enter_context(mock.patch.object(server, "ROOT", Path(tmp)))
            on.enter_context(mock.patch.dict(server.SERVER_INFO))
            on.enter_context(mock.patch.dict("os.environ", {"LOWPOLY_LAN": ""}))
            on.enter_context(mock.patch.object(sys, "argv", ["server.py"]))
            on.enter_context(mock.patch.object(studiotrace, "prune"))
            on.enter_context(mock.patch.object(update_web, "remember"))
            recover = on.enter_context(mock.patch.object(jobsave, "recover", return_value=0))
            server.main()
        return recover

    def test_the_start_clears_checks_that_were_cut_off(self):
        with tempfile.TemporaryDirectory() as tmp:
            for name in ("facts_0123456789ab", "facts_of_life"):
                (Path(tmp) / "build" / name).mkdir(parents=True)
                (Path(tmp) / "build" / name / f"{name}.json").write_text("{}")
            self.start(tmp)
            self.assertEqual([d.name for d in (Path(tmp) / "build").iterdir()], ["facts_of_life"])

    def test_the_studio_starts_when_that_fails(self):
        import make_web
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(make_web, "drop_checks", side_effect=OSError("no")):
            self.start(tmp).assert_called_once()

    def test_unsaved_shots_are_checked_in_a_folder_of_their_own(self):
        with tempfile.TemporaryDirectory() as tmp:
            sv = self.ask(tmp, {"fix": True, "episode": {"shots": [{"line": "Hi"}]}})
            _, _, cmd, done = sv.Job.call_args.args
            ep, job = Path(cmd[3]), mock.Mock()
            with sv.Job.call_args.kwargs["around"]():
                self.assertEqual(json.loads(ep.read_text(encoding="utf-8"))["shots"], [{"line": "Hi"}])
                (ep.parent / "facts.json").write_text('{"status": "done", "claims": []}', encoding="utf-8")
                done(job)
            sv.episode_path.assert_not_called()
            self.assertEqual(job.result["status"], "done")
            self.assertEqual(list((Path(tmp) / "build").iterdir()), [])


if __name__ == "__main__":
    unittest.main()
