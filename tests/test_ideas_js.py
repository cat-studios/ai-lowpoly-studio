"""The All ideas page (web/js/ideas.js) run in Node with a stand-in page (skipped without it). python -m unittest discover tests"""
import unittest

from test_pages_js import NODE, js

PAGE = """globalThis.stripEmoji = (s) => s; location.hash = "#ideas"; META = { catalog: { templates: [] } }; const sent = [];
  const it = (id, more) => ({ id, topic: "Topic " + id, angle: "", source: "reddit", titles: [], used: [], hidden: false, starred: false, ...more });
  const d = { ideas: [it("a", { titles: ["A <title>"] }), it("b", { starred: true }), it("c", { hidden: true }), it("d", { used: ["v"] }), it("e", { source: "mine" })], fetched: NOW,
    sources: { reddit: "Reddit", youtube: "YouTube", mine: "Yours" }, regions: {}, source_state: { youtube: { needs: "a key" }, reddit: { on: false } } };
  api = async (how, url, body) => { sent.push([how, url]); return d; }; const list = () => $("#id-list").innerHTML, topics = () => (list().match(/Topic \\w/g) || []).map((x) => x.at(-1)).join("");
  const tap = (id, data, more = {}) => { const row = { dataset: { idea: id } }, b = { dataset: data, getAttribute: () => "false", ...more }; return ideaClick({ target: { closest: (q) => (q === "button" ? b : row) } }); };
  await pageIdeas();"""


@unittest.skipUnless(NODE, "needs Node")
class Ideas(unittest.TestCase):
    def test_the_lists(self):
        got = js(PAGE + """const out = {}; for (const f of Object.keys(IDEA_FILTERS)) { IDEA_FILTER = f; ideasAgain(); out[f] = topics(); } return out;""", "ideas.js")
        self.assertEqual(got, {"new": "abe", "starred": "b", "used": "d", "mine": "e", "hidden": "c", "all": "abcde"})

    def test_one_is_open_and_used_with_its_title(self):
        got = js(PAGE + """globalThis.startWith = (i, t) => sent.push([i.id, t]); const first = (list().match(/data-ia="use"/g) || []).length; sent.length = 0;
          await tap("a", { title: "0" }); await tap("a", { ia: "use" }); return [first, list().includes("A &lt;title&gt;"), sent, location.hash];""", "ideas.js")
        self.assertEqual(got, [1, True, [["a", "A <title>"], ["a", "Topic a"]], "#create"])      # (only the choice: nothing is made)

    def test_only_opening_the_page_may_start_a_fetch(self):
        got = js(PAGE.replace("await pageIdeas();", "") + """let there = false; const real = document.querySelector.bind(document); document.querySelector = (q) => (q === "#ideas" && !there ? null : real(q));
          await pageIdeas(); there = true; await pageIdeas(); return sent.map((x) => x[1]);""", "ideas.js")
        self.assertEqual(got, ["/api/ideas", "/api/ideas?look=1"])

    def test_every_source_can_still_be_pulled(self):
        one = js(PAGE + 'return $("#id-one").innerHTML;', "ideas.js")
        self.assertIn('data-fetch="reddit"', one)                    # switched off in Settings: by hand it still goes
        self.assertIn('data-goset="ideas"', one)                     # no key: to where it's added
        self.assertNotIn('data-fetch="youtube"', one)
        self.assertNotIn('data-fetch="mine"', one)


if __name__ == "__main__":
    unittest.main()
