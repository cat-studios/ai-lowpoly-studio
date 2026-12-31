"""The Stats page (web/js/stats.js), run in Node with a stand-in page (skipped without it).  python -m unittest discover tests"""
import unittest

from test_pages_js import NODE, js

DATA = """globalThis.stripEmoji = (x) => x; META = { catalog: { templates: [], sets: { cafe: { name: "Cafe" } } } };
  const val = (value, lift, videos, avg) => ({ value, lift, videos, avg }), sure = (...a) => ({ ...val(...a), sure: true });
  const s = { connected: true, posts: [], covers: {}, youtube: {}, keyword: { asked: 0 },
    videos: [{ key: "a", title: "Zebra" }, { key: "b", title: "<b>Bold</b>" }, { key: "c", title: "Nothing" }, { key: "d", title: "Apple" }],
    rows: [{ key: "a", title: "a", views: 10, yt: { views: 5 } }, { key: "b", title: "b", views: null, fb: { views: 100 } },
      { key: "d", title: "d", yt: { id: "x" } }],
    learned: { on: true, active: true, videos: 9, explore: 30, min_videos: 6, waiting: 2, dims: [{ dim: "kind", label: "Kind",
      values: [val("k1", 1.4, 4, 300), val("two", 1.3, 2, 9), val("k2", 1.2, 3, 1), val("k3", 1.1, 3, 1), val("k4", 1.1, 3, 1),
        val("k5", 1, 3, 1), val("k6", 0.9, 3, 1), val("k7", 0.8, 3, 1), val("k8", 0.7, 3, 1)] },
      { dim: "cover", label: "Cover", values: [val("a", 1.1, 1, 5)] }] } };
  const draw = (keep) => { drawStats(s, keep); return $("#st-body").innerHTML; };
"""


def page(code):
    return js(DATA + code, "ideas.js", "stats.js", "method.js")


@unittest.skipUnless(NODE, "needs Node")
class StatsPage(unittest.TestCase):
    def test_totals_and_who_has_numbers(self):
        html, lists = page("return [draw(), ST.lists];")
        self.assertIn('All views</span><b>115</b><small class="muted">2 videos', html)
        self.assertEqual(lists, [["b", "a"], ["c", "d"]])        # an upload that was never fetched has no numbers yet
        self.assertIn("Show 2 videos without numbers", html)
        self.assertNotIn("<b>Bold", html)
        self.assertNotIn("Nothing</span>", html)

    def test_best_worst_and_the_rest(self):
        few, every = page("const few = draw(); ST.all = true; return [few, draw()];")
        best, worst = few.split("Works less well")
        self.assertIn("+40 %</b><small class=\"muted\">usually 300 views a post · 4 videos", best)
        self.assertNotIn(">two ", few)
        self.assertNotIn(">k6 ", few)
        self.assertTrue(">k7 " in worst and ">k8 " in worst)
        self.assertIn("Show all 9", few)
        self.assertIn("2 new videos wait until they are 3 days old", few)
        self.assertIn("Kinds with only 1 or 2 videos are left out.", few)
        self.assertNotIn("are left out", every)
        self.assertTrue(">two " in every and ">k6 " in every)

    def test_only_a_sure_value_is_a_finding(self):
        early, clear, more = page("""const early = draw(), was = ST.dim;
          s.learned.dims.push({ dim: "length", label: "Length", values: [val("h1", 1.9, 3, 1), val("h2", 1.8, 3, 1), val("h3", 1.7, 3, 1), val("h4", 1.6, 3, 1),
            val("h5", 1.5, 3, 1), val("luck", 1.4, 30, 1), sure("35-50 s", 1.1, 8, 1), sure("50 s +", 0.9, 9, 1), val("l1", 0.8, 3, 1), val("l2", 0.7, 3, 1)] });
          const clear = [was, ST.dim, draw(), ST.dim]; ST.dim = "kind"; ST.picked = true; draw(); clear.push(ST.dim);
          s.learned.dims[1].values = [sure("A", 0.7, 20, 5)]; s.learned.dims.push({ dim: "brainrot", label: "Brain rot", values: [sure("no", 1.2, 9, 1), val("yes", 0.9, 9, 1)] }); ST.dim = "more"; return [early, clear, draw()];""")
        self.assertIn("Too early to be sure: this can still be luck. More videos will tell.", early)
        self.assertIn("Early hint = it can still be luck.", early)
        self.assertEqual([clear[0], clear[1], clear[3], clear[4]], ["kind", "kind", "length", "kind"])     # opens on it, a pick stays
        self.assertIn("<b>35-50 s</b> does best so far. <b>50 s +</b> does worse.", clear[2])
        self.assertNotIn("Too early", clear[2])
        self.assertIn(">35-50 s</span>", clear[2])               # named = listed, and not a hint
        self.assertIn(">50 s +</span>", clear[2])
        self.assertIn('>h1 <em class="muted small">early hint', clear[2])
        self.assertIn("Not proven yet = it can still be luck.", more)
        self.assertIn("<b>Cover A</b> does worse than usual.", more)
        self.assertIn("<b>Without brain rot</b> does better than usual.", more)
        self.assertIn('>With brain rot <em class="muted small">not proven yet', more)
        self.assertNotIn("best so far", more)

    def test_new_numbers_are_the_next_step_only_when_old(self):
        got = page("""const lit = async (more) => { api = async () => ({ ...s, ...more }); location.hash = "#stats"; await pageStats(); return /id="st-fetch" class="primary"/.test(app.innerHTML); };
          const now = Date.now() / 1000; return [await lit({ fetched: now - 3600 }), await lit({ fetched: now - 90000 }), await lit({ fetched: 0 }), await lit({ connected: false }), app.innerHTML.includes('data-goset="instagram"')];""")
        self.assertEqual(got, [False, True, True, False, True])

    def test_a_failed_comparison_says_so(self):
        self.assertIn("Couldn't compare the videos.", page('s.learned = { error: "boom" }; return draw();'))

    def test_an_old_or_empty_answer_still_draws(self):
        early, more, none = page("""s.learned.dims[0].values = [{ value: "k1", lift: 1.2, videos: 1 }]; const early = draw(); ST.dim = "more"; ST.picked = true; const more = draw();
          delete s.learned; delete s.keyword; s.rows = []; s.videos.length = 1; return [early, more, draw()];""")
        self.assertIn("It is early", early)
        self.assertIn("+20 %</b><small class=\"muted\">1 video<", early)
        self.assertIn("Cover A", more)
        self.assertIn("No numbers yet", none)
        self.assertNotIn("undefined", early + more + none)

    def test_a_saved_number_does_not_move_its_row(self):
        self.assertEqual(page("""draw(); s.rows[0].views = 999; draw(true); const kept = [...ST.lists[0]]; draw(); return [kept, ST.lists[0]];"""),
                         [["b", "a"], ["a", "b"]])

    def test_an_open_row_has_the_details(self):
        html = page("""s.rows[1].permalink = "https://i/1"; s.posts = [{ id: "7", caption: "<i>hi" }]; ST.open.add("b"); return draw();""")
        for text in ('data-f="views"', 'data-f="ig_id"', 'href="https://i/1"', 'aria-expanded="true"', "&lt;i&gt;hi"):
            self.assertIn(text, html)


if __name__ == "__main__":
    unittest.main()
