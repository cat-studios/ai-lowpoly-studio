"""More on the Videos page and the popups behind it (web/js/videos.js), run in Node on the stand-in page of test_post_boxes.
python -m unittest discover tests"""
import unittest

from test_post_boxes import NODE, run

FULL = r"""Object.assign(VIDEO, { sheet: "/media/v_shots.png", cover: "/c.jpg", cover_b: "/b.jpg", remix: { group: "g", what: "Airport" }, method: false, check: [] });
  META.catalog = { sets: { a: { name: "A" } }, languages: { lt: "Lithuanian" }, templates: [{ id: "pov", icon: "", name: "POV" }] }; META.presets = { VHS: {} };
  const more = async () => { fresh(); openMore(VIDEO); await nap(); return top_(); };"""


@unittest.skipUnless(NODE, "needs Node")
class More(unittest.TestCase):
    def test_everything_the_old_more_had(self):
        full, skit, old = run(FULL + r"""
          const have = (m) => ["vary", "remix", "compare", "mgood", "cover", "sheet", "guests", "rename", "delete"].filter((k) => $(`.vid-line[data-${k}]`, m)).concat($(".vid-line[download]", m) ? ["download"] : []);
          const full = have(await more());
          Object.assign(VIDEO, { episode: null, remix: null, method: null }); const skit = have(await more());
          Object.assign(VIDEO, { previous: true, episode: "v", cover: null }); return [full, skit, have(await more())];""")
        self.assertEqual(full, ["vary", "remix", "compare", "mgood", "cover", "sheet", "guests", "rename", "delete", "download"])
        self.assertEqual(skit, ["cover", "sheet", "rename", "delete", "download"])
        self.assertEqual(old, ["sheet", "rename", "delete", "download"])

    def test_the_size_stands_at_download(self):
        self.assertEqual(run(FULL + r"""VIDEO.size = 5e6; return $(".vid-line[download]", await more()).textContent;"""), "Download5 MB")

    def test_a_part_2_or_another_kind(self):
        got = run(FULL + r"""openVariation("v", "T"); await nap(); const m = top_(), hid = [$("[data-vkind]", m).hidden];
          $('[value="kind"]', m).click(); hid.push($("[data-vkind]", m).hidden); put($("#vl", m), "long"); main(m).click(); await nap(); return [hid, sent()[0]];""")
        self.assertEqual(got, [[True, False], ["POST", "/api/variation", {"episode": "v", "mode": "kind", "template": "pov", "length": "long"}]])

    def test_up_to_three_remixes_and_empty_rows_are_left_out(self):
        got = run(FULL + r"""openRemix("v", "T"); await nap(); const m = top_(); main(m).click(); await nap(); const none = NOTED.length;
          $("[data-add]", m).click(); $("[data-add]", m).click(); const rows = [$$(".remix-row", m).length, $("[data-add]", m).hidden];
          put($$("[data-rs]", m)[0], "a"); put($$("[data-rg]", m)[2], "lt"); main(m).click(); await nap(); return [none, rows, sent()[0][2]];""")
        self.assertEqual(got, [0, [3, True], {"episode": "v", "variants": [{"set": "a", "look_preset": "", "language": ""}, {"set": "", "look_preset": "", "language": "lt"}]}])

    def test_a_cover_from_a_shot(self):
        got = run(FULL + r"""ANSWERS.unshift([/timeline/, () => EXTRA.line], [/api\/stats$/, () => ({ covers: { v: "b" } })]);
          const out = [];
          for (const line of [{ sheet: "/s.png", tiles: 3 }, { sheet: null, tiles: 0 }]) {
            fresh(); EXTRA.line = line; openCover("v", "v", "/c.jpg", "T", "/b.jpg"); await nap();
            const m = top_(), online = $$("[data-posted]", m).map((b) => b.textContent);
            $("#cv-pick", m).click(); await nap(); const n = $$("[data-shot]", m).length;
            if (n) $('[data-shot="2"]', m).click(); else { put($("#cv-shot", m), "4"); $("#cv-use", m).click(); }
            await nap(); out.push([online, n, sent()[0]]);
          }
          return out;""")
        self.assertEqual(got[0], [["This one went online", "✓ This one is online"], 3, ["POST", "/api/videos/v/cover", {"episode": "v", "shot": 2}]])
        self.assertEqual(got[1][1:], [0, ["POST", "/api/videos/v/cover", {"episode": "v", "shot": 4}]])      # the render's pictures are gone: by its number

    def test_what_the_check_found(self):
        got = run(FULL + r"""VIDEO.check = [{ level: "warn", what: "Covered", shots: [4], fix: "Move it" }, { level: "info", what: "Slow", shots: [], kind: "pace" }];
          openCheck(VIDEO); await nap(); const m = top_(), out = [$("h3", m).textContent, main(m).textContent, text(m)]; main(m).click(); await nap(200); out.push(location.hash);
          VIDEO.check.shift(); openCheck(VIDEO); await nap(); return [...out, $("h3", top_()).textContent];""")
        self.assertEqual((got[0], got[1], got[3], got[4]), ("1 thing to check", "Open the editor", "#create/v", "Notes on the pace"))
        self.assertIn("Covered (shot 4)", got[2])


if __name__ == "__main__":
    unittest.main()
