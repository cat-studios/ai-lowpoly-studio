"""The pages' shared job line and log, and what the video cards say about a post, run in Node with a stand-in page
(skipped without it). python -m unittest discover tests"""
import json
import shutil
import subprocess
import unittest
from pathlib import Path

JS = Path(__file__).resolve().parent.parent / "web" / "js"
NODE = shutil.which("node")
PAGE = """
const el = () => ({ dataset: {}, style: {}, classList: { toggle() {}, add() {}, remove() {} }, addEventListener() {}, setAttribute() {},
  querySelector(q) { return (this.kids ||= {})[q] ||= el(); }, querySelectorAll: () => [], innerHTML: "", textContent: "",
  scrollTop: 0, clientHeight: 0, scrollHeight: 0 });
const document = Object.assign(el(), { body: el(), createElement: el }), window = { addEventListener() {} };
const location = { hash: "#videos" }, localStorage = { getItem: () => null, setItem() {} };
const NOW = 1790000000;
"""


def js(code, *files):
    """What the async JS `code` returns, with the page's scripts in scope."""
    src = PAGE + "\n".join((JS / f).read_text(encoding="utf-8") for f in ("core.js", *files))
    src += f"\n(async () => {{ {code} }})().then((r) => {{ console.log(JSON.stringify(r ?? null)); process.exit(0); }});"
    r = subprocess.run([NODE, "-"], input=src, capture_output=True, text=True, encoding="utf-8", timeout=60)
    if r.returncode:
        raise AssertionError(r.stderr[-1500:])
    return json.loads(r.stdout)


@unittest.skipUnless(NODE, "needs Node")
class Jobs(unittest.TestCase):
    GONE = """globalThis.fetch = async () => ({ ok: false, status: 404, statusText: "x", json: async () => ({ error: "no such job" }) });
      const box = el(), said = [], job = { id: "a", title: "Facts", status: "running" }, nap = () => new Promise((r) => setTimeout(r, 50));"""

    def test_a_restart_ends_the_line(self):
        got = js(self.GONE + """watchJob(job, box, (j) => said.push(j.status, j.gone)); await nap();
          return [said, box.kids[".status"].textContent, box.kids["[data-jl]"].textContent, $("#toast").textContent];""")
        self.assertEqual(got[0], ["failed", True])
        self.assertEqual(got[1], "stopped")
        self.assertIn("restart", got[2])
        self.assertIn("restart", got[3])

    def test_who_handles_a_restart_itself_still_does(self):
        self.assertEqual(js(self.GONE + """watchJob(job, box, () => said.push("done"), () => said.push("gone")); await nap(); return said;"""), ["gone"])

    def test_a_lost_connection_keeps_waiting(self):
        self.assertEqual(js(self.GONE + """globalThis.fetch = async () => { throw new TypeError("offline"); };
          watchJob(job, box, () => said.push("done")); await nap(); return [said, box.kids[".status"].textContent || job.status];"""), [[], "running"])

    def test_two_draws_at_once_show_a_line_once(self):
        got = js("""const log = ["one", "two"];
          globalThis.fetch = async (url) => { const from = +url.split("from=")[1]; await new Promise((r) => setTimeout(r, 20));
            return { ok: true, json: async () => ({ log: log.slice(from), log_len: log.length }) }; };
          $("#jobpanel").querySelector(".jp-log").dataset.id = "a"; JOBUI.openLog = "a";
          await Promise.all([drawJobPanel(), drawJobPanel()]); log.push("three"); await drawJobPanel();
          return JOBUI.logs.a;""")
        self.assertEqual(got, ["one", "two", "three"])

    PANEL = """const j = (id, status, more) => ({ id, kind: "render", title: "Render " + id, status, lane: "render", last: "", ended: +id.slice(1) || 1, ...more });
      const panel = async (...jobs) => { JOBUI.jobs = jobs; await drawJobPanel(); return $("#jobpanel").innerHTML; };"""

    def test_the_panel_in_three_parts(self):
        got = js(self.PANEL + """const done = [1, 2, 3, 4, 5, 6, 7].map((n) => j("f" + n, "done")); const h = await panel(j("q2", "queued", { place: 2 }), j("q1", "queued", { place: 1 }), j("r", "running"), ...done);
          const at = (x) => h.indexOf(x), inOrder = ["Making now", ">r<", ">Next<", ">q1<", ">q2<", "Finished", ">f7<", ">f3<"].map(at);
          JOBUI.rest = true; return [inOrder.every((x, i) => x > (inOrder[i - 1] ?? 0)), at(">f2<"), h.includes("Show 2 more"), (await panel(...done)).includes(">f1<")];""")
        self.assertEqual(got, [True, -1, True, True])

    def test_a_post_that_may_be_there_is_never_offered_again(self):
        got = js(self.PANEL + """const post = (look) => panel(j("p", "failed", { kind: "instagram", title: "Reel", last: "ERROR: x", look })), sure = await post(false), maybe = await post(true);
          return [sure.includes('data-do="retry"'), maybe.includes('data-do="retry"'), maybe.includes("Look on Instagram first"), jobLine({ status: "failed", last: "ERROR: no space left" })];""")
        self.assertEqual(got, [True, False, True, "Didn't work: no space left"])

    def test_posting_again_asks(self):
        got = js("""const sent = []; let yes = false; api = async (how, url) => { sent.push(url); return {}; }; openModal = async () => yes; updateQueue = () => {};
          const b = { dataset: { do: "retry" } }, post = { id: "p", kind: "youtube", title: "A video", status: "failed" };
          await jobAct(b, post); const no = sent.length; yes = true; await jobAct(b, post); yes = false; await jobAct(b, { ...post, id: "r", kind: "render" }); return [no, sent];""")
        self.assertEqual(got, [0, ["/api/jobs/p/retry", "/api/jobs/r/retry"]])


@unittest.skipUnless(NODE, "needs Node")
class Cards(unittest.TestCase):
    def test_a_maybe_is_never_called_posted(self):
        for where, sure in (("instagram", "posted"), ("facebook", "posted"), ("youtube", "posted"), ("tiktok", "in inbox")):
            for maybe in (True, False):
                got = js(f"""VID_ALL = [{{ key: "a", name: "a", url: "/media/a.mp4", size: 1, updated: NOW,
                  {where}: {{ at: NOW, maybe: {str(maybe).lower()} }} }}];
                  drawVideos(); return [app.innerHTML, VID_FILTERS.filter(([id, , f]) => id !== "all" && id !== "unsent" && f(VID_ALL[0])).map(([id]) => id)];""", "videos.js")
                with self.subTest(where=where, maybe=maybe):
                    chip = [x for x in got[0].split("check-chip")[1:]][0].split(">")[1]
                    self.assertTrue(chip.split("<")[0].endswith(" maybe posted" if maybe else f" {sure}"), chip)
                    self.assertEqual(got[1], ["maybe"] if maybe else [where] if where == "tiktok" else ["posted", where])

    def test_a_video_made_by_claude_has_its_tag(self):
        for name, episode, tagged in (("claude_a_1", None, True), ("claude_monet_1", "claude_monet_1", False), ("skit_1", None, False)):
            got = js(f"""VID_ALL = [{{ key: "previous/{name}", name: "{name}", episode: {json.dumps(episode)}, url: "/media/a.mp4", size: 1, updated: NOW }}];
              drawVideos(); return [app.innerHTML.includes("✨ Claude</span>"), VID_FILTERS.find(([id]) => id === "claude")[2](VID_ALL[0])];""", "videos.js")
            with self.subTest(name):
                self.assertEqual(got, [tagged, tagged])

    def test_a_direct_tiktok_post_is_not_a_draft(self):
        for link, tag in (("https://t/1", "<a"), ("", "<span")):
            got = js(f"""VID_ALL = [{{ key: "a", name: "a", url: "/media/a.mp4", size: 1, updated: NOW,
              tiktok: {{ at: NOW, direct: true, privacy: "SELF_ONLY", permalink: "{link}" }} }}]; drawVideos(); return app.innerHTML;""", "videos.js")
            self.assertIn("🎵 posted</", got)
            self.assertNotIn("in inbox", got)
            self.assertIn(f'{tag} {"href" if link else "class"}=', got.split("🎵 posted")[0][-260:])

    def test_a_post_with_a_lost_answer_is_never_called_failed(self):
        for gone, maybe, said in ((True, False, "may already be there"), (False, True, "may already be there"), (False, False, "failed")):
            got = js(f"""globalThis.fetch = async () => ({{ ok: true, json: async () => [{{ key: "a", facebook: {{ at: NOW, maybe: {str(maybe).lower()} }} }}] }});
              location.hash = "#stats";
              await postEnded({{ status: "failed", gone: {str(gone).lower()} }}, "a", "facebook", "Facebook", "Posted"); return $("#toast").textContent;""", "videos.js")
            with self.subTest(gone=gone, maybe=maybe):
                self.assertIn(said, got)

    def test_a_post_stopped_after_it_was_there_is_posted(self):
        got = js("""globalThis.fetch = async () => ({ ok: true, json: async () => [{ key: "a", tiktok: { at: 200 } }] });
          location.hash = "#stats"; const said = [];
          for (const created of [100, 300]) { await postEnded({ status: "failed", created }, "a", "tiktok", "TikTok", "Posted"); said.push($("#toast").textContent); }
          return said;""", "videos.js")
        self.assertEqual(got[0], "Posted")
        self.assertIn("failed", got[1])

    def test_the_calendar(self):
        got = js("""return [calStatus({ status: "failed", error: "maybe posted: Instagram gave no clear answer" }),
          calStatus({ status: "failed", error: "no" }), calStatus({ status: "posted" })];""", "calendar.js")
        self.assertEqual(got, ["⚠ maybe posted", "⚠ failed", "✓ posted"])


if __name__ == "__main__":
    unittest.main()
