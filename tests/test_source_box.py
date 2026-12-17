"""The box "What is this based on?" on the Create page (web/js/create.js scriptPanel, run in Node; skipped without it) and the
fact check of shots that aren't saved (/api/factcheck).
python -m unittest discover tests"""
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
const api = async (m, url, body) => { asked.push([url, body]); const a = say[url]; return typeof a === "function" ? a(body) : a; };
const watchJob = (job, box, done) => done(job);
const $later = () => { let go; const p = new Promise((r) => { go = r; }); return Object.assign(p, { go }); };
say["/api/actors"] = { actors: [] };
say["/api/ai/source"] = ({ given }) => (given.includes("bad") ? { error: "No text there." } : given.startsWith("http")
  ? { url: given, title: "Page " + given.slice(-1), text: "Text of it." } : { url: "", title: "", text: given });
const panel = (ep, o = {}) => {
  ep = Object.assign({ title: "T", shots: [], template: "what_if" }, ep);
  const p = scriptPanel({ ep, root: {}, redraw() {}, undoPoint() {}, directed() {}, save: async () => {}, id: () => "x", ...o }), box = {};
  p.bind(box);
  return { ep, p, html: p.html, type: (value) => { const e = { target: { value, dataset: { sp: "source" } } }; box.oninput(e); box.onchange(e); return p.settled(); },
    press: (sp) => box.onclick({ target: { closest: () => ({ dataset: { sp } }) } }) };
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


class Route(unittest.TestCase):
    def test_unsaved_shots_are_checked_in_a_folder_of_their_own(self):
        import make_web
        with tempfile.TemporaryDirectory() as tmp:
            sv, h = mock.Mock(ROOT=Path(tmp), PIPE=ROOT / "pipeline"), mock.Mock()
            h.body_json.return_value = {"fix": True, "episode": {"shots": [{"line": "Hi"}]}}
            with mock.patch.object(make_web, "SV", sv), mock.patch("factcheck.ROOT", Path(tmp)):
                make_web.handle(h, "POST", ["factcheck"])
                _, _, cmd, done = sv.Job.call_args.args
                ep = Path(cmd[3])
                self.assertEqual(json.loads(ep.read_text(encoding="utf-8"))["shots"], [{"line": "Hi"}])
                (ep.parent / "facts.json").write_text('{"status": "done", "claims": []}', encoding="utf-8")
                job = mock.Mock()
                done(job)
            sv.episode_path.assert_not_called()
            self.assertEqual(job.result["status"], "done")
            self.assertEqual(list((Path(tmp) / "build").iterdir()), [])


if __name__ == "__main__":
    unittest.main()
