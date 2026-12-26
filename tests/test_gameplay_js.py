"""The Gameplay page (web/js/gameplay.js), run in Node with a stand-in page (skipped without it).
python -m unittest discover tests"""
import unittest

from test_pages_js import NODE, js as page

# a small studio: it keeps what is sent; `bad` holds what goes wrong at the n-th piece
STUDIO = """
globalThis.setTimeout = (f, ms) => { naps.push(ms); queueMicrotask(f); };
const naps = [], calls = [], bad = {}, disk = { have: 0, size: 0, on: true };
let pieces = 0;
const answer = (status, d) => ({ ok: status < 400, status, statusText: "x", json: async () => d });
const stands = () => answer(200, { id: "a_1", have: disk.have, ready: disk.have === disk.size });
globalThis.fetch = async (url, o) => {
  if (!disk.on) throw new TypeError("Failed to fetch");
  if (o.method === "POST" && url === "/api/gameplay/upload") { calls.push("ask"); disk.size = JSON.parse(o.body).size; disk.asked = JSON.parse(o.body); return stands(); }
  if (o.method !== "PUT") { calls.push([o.method, url, o.body && JSON.parse(o.body)]); return answer(200, { job: { id: "j1", title: "t", status: "queued" }, note: "", recordings: [], games: [], free: 9e9 }); }
  const at = +url.split("at=")[1], wrong = bad[++pieces];
  calls.push([at, o.body.size]);
  if (wrong) return wrong(at);
  if (at !== disk.have) return answer(409, { error: "elsewhere" });
  disk.have += o.body.size;
  return stands();
};
const MB = 1 << 20, file = (mb, name = "run.mp4") => ({ name, size: mb * MB, lastModified: 5.5, slice: (a, b) => ({ size: Math.min(b, mb * MB) - a }) });
const REC = { id: "a_1", name: "run.mp4", size: 5e9, added: NOW, seconds: 750, game: "", silent: false, note: "", tracks: [{ index: 0, title: "" }], videos: [], job: null };
"""


def js(code):
    return page(STUDIO + code, "gameplay.js")


@unittest.skipUnless(NODE, "needs Node")
class Upload(unittest.TestCase):
    def test_goes_on_where_the_studio_stands(self):
        got = js("""const seen = [];
          bad[3] = () => { disk.have += 5 * MB; throw new TypeError("Failed to fetch"); };
          const id = await gpUpload(file(50), { onProgress: (have) => seen.push(have / MB) });
          return [id, calls.map((c) => c === "ask" ? c : c.map((n) => n / MB)), seen, disk.asked];""")
        self.assertEqual(got[0], "a_1")
        self.assertEqual(got[1], ["ask", [0, 16], [16, 16], [32, 16], "ask", [37, 13]])
        self.assertEqual(got[2], [0, 16, 32, 37, 50])
        self.assertEqual(got[3], {"name": "run.mp4", "size": 50 << 20, "modified": 5})

    def test_another_place_is_asked_for(self):
        got = js("""bad[2] = () => { disk.have = 40 * MB; return answer(409, { error: "elsewhere" }); };
          return [await gpUpload(file(50)), calls.length];""")
        self.assertEqual(got, ["a_1", 5])

    def test_an_answer_that_got_lost(self):
        got = js("bad[1] = () => { disk.have = disk.size; throw new TypeError('x'); }; return [await gpUpload(file(3)), calls];")
        self.assertEqual(got, ["a_1", ["ask", [0, 3 << 20], "ask"]])

    def test_gives_up_after_20_failures_in_a_row(self):
        got = js("""const over = await gpUpload(file(50), { onProgress: () => { disk.on = false; } }).catch((e) => e.message);
          return [over, naps.length, Math.max(...naps)];""")
        self.assertIn("Lost the connection", got[0])
        self.assertEqual(got[1], 19)
        self.assertLessEqual(got[2], 15000)

    def test_a_refusal_is_final(self):
        for code in (400, 401, 404):
            got = js(f"""bad[2] = () => answer({code}, {{ error: "Not enough room" }});
              return [await gpUpload(file(50)).catch((e) => e.message), pieces];""")
            self.assertEqual(got, ["Not enough room", 2])

    def test_taken_away_is_never_sent_all_over(self):
        got = js("""bad[2] = () => { disk.have = 0; throw new TypeError("Failed to fetch"); };
          return [await gpUpload(file(50)).catch((e) => e.status), pieces];""")
        self.assertEqual(got, [404, 2])


@unittest.skipUnless(NODE, "needs Node")
class Page(unittest.TestCase):
    def test_a_sent_recording_becomes_a_video_with_the_last_choices(self):
        got = js("""location.hash = "#videos"; GP.game = "Some Game"; GP.length = "15-30"; GP.sound = "quiet";
          const warned = () => GP.up && !GP.up.error; let during;
          bad[2] = (at) => { during = !!warned(); disk.have += 1; return stands(); };
          await gpSend(file(20)); return [calls.filter((c) => c[0] === "POST"), during, !!warned(), GP.game];""")
        self.assertEqual(got[0], [["POST", "/api/gameplay/make", {"id": "a_1", "game": "Some Game", "length": "15-30", "sound": "quiet"}]])
        self.assertEqual(got[1:], [True, False, ""])

    def test_a_failed_upload_can_go_on(self):
        got = js("""bad[1] = () => answer(400, { error: "Not enough <room>" }); await gpSend(file(5)); const html = gpUpHtml();
          delete bad[1]; return [GP.up.error, html, GP.up.file.name];""")
        self.assertEqual(got[0], "Not enough <room>")
        self.assertIn("Not enough &lt;room&gt;", got[1])
        self.assertIn("data-gpgo", got[1])

    def test_the_game_typed_for_an_upload_stays(self):
        got = js("""GP.game = "Some Game"; GP.up = { file: file(20), have: 0 };
          await gpMake("b_2");
          const during = GP.game; GP.up = null;
          await gpMake("a_1");
          return [during, GP.game];""")
        self.assertEqual(got, ["Some Game", ""])

    def test_one_at_a_time(self):
        got = js("""GP.up = { file: file(5), have: 0 }; await gpSend(file(6)); return [calls, $("#toast").textContent];""")
        self.assertEqual(got[0], [])
        self.assertIn("One recording at a time", got[1])

    def test_names_are_escaped(self):
        bad = "<img src=x onerror=1>"
        got = js(f"""const x = "{bad}";
          GP.up = {{ file: file(5, x), have: 0 }};
          return [gpUpHtml(), gpRow({{ ...REC, name: x, game: x, note: x, videos: [x], tracks: [{{ index: 0, title: x }}, {{ index: 1, title: "" }}] }}),
            gpRow({{ ...REC, name: x, seconds: undefined, have: 5 }})];""")
        for html in got:
            self.assertNotIn("<img", html)
            self.assertIn("&lt;img", html)

    def test_rows(self):
        got = js("""return [gpRow(REC), gpRow({ ...REC, videos: ["one", "two"], note: "No sound here.", tracks: [{ index: 0, title: "" }, { index: 1, title: "Mic" }] }),
          gpRow({ ...REC, seconds: undefined, have: 2.5e9 }), gpRow({ ...REC, job: { id: "j", status: "running" } })];""")
        plain, made, half, busy = got
        self.assertIn("12:30", plain)
        self.assertNotIn("checkbox", plain)
        self.assertNotIn("<video", plain)
        self.assertIn("/media/two.mp4", made)
        self.assertNotIn("/media/one.mp4", made)
        self.assertIn("No sound here.", made)
        self.assertEqual((made.count("checkbox"), made.count(" checked")), (2, 1))
        self.assertIn("50%", half)
        self.assertNotIn("data-gpmake", half)
        self.assertIn("data-gpdel", half)
        self.assertNotIn("data-gpmake", busy)
        self.assertNotIn("data-gpdel", busy)

    def test_a_job_started_elsewhere_shows_up(self):
        got = js("""location.hash = "#gameplay"; globalThis.fetch = async (url) => { calls.push(["GET", url]); return answer(500, {}); }; const asked = () => calls.filter((c) => c[1] === "/api/gameplay").length;
          const rest = () => new Promise((r) => setImmediate(r)), all = [];
          for (const [status, known] of [["queued", false], ["queued", true], ["failed", false]]) {
            GP.jobs = known ? { r1: {} } : {}; JOBUI.jobs = [{ id: "r1", kind: "gameplay", status }]; const was = asked();
            gpLook(); await rest(); all.push(asked() - was);
          } return all;""")
        self.assertEqual(got, [1, 0, 0])

    def test_steam_cards(self):
        bad = "<img src=x onerror=1>"
        got = js(f"""const one = {{ id: "bg_111_20261225_235102", kind: "recording", game: "Some Game", at: NOW, seconds: 6367, size: 5 }};
          return [gpSteamHtml({{ found: true, items: [one, {{ ...one, id: "b", kind: "clip", game: "" }}, {{ ...one, game: "{bad}", id: '"{bad}' }}] }}),
            gpSteamHtml({{ found: true, items: [] }}), gpSteamHtml({{ found: false, items: [] }}),
            gpSteamHtml({{ found: true, items: Array.from({{ length: 60 }}, (_, k) => ({{ ...one, id: `r${{k}}` }})) }})];""")
        cards, none, missing, many = got
        for want in ("Some Game", "1h 46m", "Unknown game", "Clip", 'loading="lazy"', "/api/gameplay/steam/bg_111_20261225_235102/picture",
                     'data-gpsteam="bg_111_20261225_235102"'):
            self.assertIn(want, cards)
        self.assertNotIn(bad, cards)
        self.assertNotIn("data-gpsteam", none)
        self.assertIn("Game Recording", none)
        self.assertIn("Settings", missing)
        self.assertNotEqual(none, missing)
        self.assertEqual(many.count("data-gpsteam"), 24)

    def test_a_picked_one_becomes_a_video(self):
        got = js("""GP.game = "Mine"; GP.length = "15-30"; await gpMake(undefined, "bg_1"); return [calls.filter((c) => c[0] === "POST"), GP.game];""")
        self.assertEqual(got, [[["POST", "/api/gameplay/make", {"steam": "bg_1", "game": "Mine", "length": "15-30", "sound": "on"}]], ""])

    def test_a_steam_row_before_it_is_copied(self):
        got = js("""const r = { ...REC, steam: "bg_1", seconds: undefined, have: 5, tracks: undefined };
          return [gpRow(r), gpRow({ ...r, job: { id: "j", status: "running" } })];""")
        self.assertIn("data-gpmake", got[0])
        self.assertIn("data-gpdel", got[0])
        self.assertNotIn("same file", got[0] + got[1])
        self.assertNotIn("data-gpmake", got[1])
        self.assertNotIn("data-gpdel", got[1])

    def test_a_box_is_the_same_from_every_corner(self):
        got = js("""const a = { x: .25, y: .5 }, b = { x: .75, y: 1 };
          return [gpBox(a, b), gpBox(b, a), gpBox({ x: .25, y: 1 }, { x: .75, y: .5 }), gpBox({ x: .75, y: .5 }, { x: .25, y: 1 }),
            gpBox({ x: -3, y: .5 }, { x: 9, y: .5 }), gpBox({ x: 1.2, y: 1 }, { x: 1.4, y: 1 })];""")
        self.assertEqual(got[:4], [{"x": .25, "y": .5, "w": .5, "h": .5}] * 4)
        self.assertEqual(got[4], {"x": 0, "y": .5, "w": 1, "h": .01})
        self.assertEqual(got[5], {"x": .99, "y": .99, "w": .01, "h": .01})

    def test_the_names_button(self):
        got = js("""return [gpRow(REC), gpRow({ ...REC, seconds: undefined, have: 5 }), gpRow({ ...REC, job: { id: "j", status: "running" } })];""")
        self.assertIn("Names</button>", got[0])                         # the check's text tells the user to press it
        self.assertNotIn("data-gpnames", got[1] + got[2])

    def test_a_note_about_the_steam_folder(self):
        got = js("""const d = { items: [], found: false, note: "On <another> computer." };
          return [gpSteamHtml(d), gpSteamHtml({ ...d, items: [{ id: "b", game: "", at: NOW, seconds: 60 }] })];""")
        for html in got:
            self.assertIn("On &lt;another&gt; computer.", html)

    def test_a_popup_takes_the_focus(self):
        got = js("""const on = []; globalThis.setTimeout = (f) => f();
          const box = Object.assign(el(), { focus() { on.push("popup"); }, querySelector: () => null }), wrap = el(), made = document.createElement;
          wrap.kids = { ".modal": box }; document.createElement = () => wrap; document.body.appendChild = () => {};
          openModal({ title: "x" }); document.createElement = made; return on;""")
        self.assertEqual(got, ["popup"])

    def test_the_last_choices_come_back(self):
        got = js("""const kept = {}; localStorage.setItem = (k, v) => { kept[k] = v; }; GP.length = "60-90"; GP.sound = "off"; gpKeep();
          const back = (v) => { localStorage.getItem = () => v; return gpLast(); };
          return [Object.keys(kept), back(kept.lp_gameplay), back(null), back("{broken"), back('{"length":"9","sound":"loud"}'), back("null")];""")
        self.assertEqual(got[0], ["lp_gameplay"])
        self.assertEqual(got[1], {"length": "60-90", "sound": "off"})
        self.assertEqual(got[2:], [{"length": "30-60", "sound": "on"}] * 4)


if __name__ == "__main__":
    unittest.main()
