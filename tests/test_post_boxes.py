"""The Post popup and every platform's box (web/js/videos.js), run in Node on a small stand-in page (minidom.js) with made-up
answers (post_boxes_fake.js): nothing is posted. post_boxes.json = what the boxes sent before the popup was rebuilt, recorded
from commit 218b09c: each field of each platform, as it is and changed, now and at a time. It has to stay so.
python -m unittest discover tests"""
import json
import shutil
import subprocess
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
JS = HERE.parent / "web" / "js"
NODE = shutil.which("node")
BEFORE = json.loads((HERE / "post_boxes.json").read_text(encoding="utf-8"))
DRIVE = r"""
const top_ = () => $$(".modal-wrap:not(.closing) .modal").pop(), main = (m = top_()) => $(".modal-foot .primary", m), text = (m = top_()) => $(".modal-body", m).textContent.replace(/\s+/g, " ");
const row = (p, m = top_()) => $(`#pp-${p}`, m).closest(".post-row").textContent.replace(/\s+/g, " ").trim();
async function popup() { fresh(); document.body.insertAdjacentHTML("beforeend", '<div id="t"><button data-post="v"></button></div>'); bindVideoActs($("#t")); $("#t button").click(); await nap(); return top_(); }
const tick = (m, ps) => $$("[data-pp]", m).forEach((x) => { if (!x.disabled && x.checked !== ps.includes(x.dataset.pp)) x.click(); });
const at = (m, when) => { if (when) put($("[data-pawhen]", m), AT); else $('[name="pwhen"][value="now"]', m).click(); };
const open = async (m, p) => { $(`[data-pbox="${p}"]`, m).click(); await nap(); return top_(); };
async function box(what, change, when) {
  const direct = what === "direct", p = direct ? "tiktok" : what, m = await popup();
  if (p === "postiz") {
    $("[data-pz]", m).click(); await nap();
    if (change) type(top_(), p);
    put($("[data-pzwhen]", top_()), AT); main().click(); await nap();
    return sent();
  }
  const b = await open(m, p);
  if (direct) { $('[name="tthow"][value="direct"]', b).click(); await nap(); type(b, p, true, change); put($("[data-tdwhen]", b), AT); $(when ? "[data-tdsched]" : "[data-tdgo]", b).click(); await nap(); await yes(); await nap(); return sent(); }
  if (change) type(b, p, false, change);
  main(b).click(); await nap();
  tick(m, [p]); at(m, when); main(m).click(); await nap(); await yes(); await nap();
  return sent();
}
async function all(ticks, trial, when) {
  const m = await popup();
  tick(m, ticks);
  if (trial) $("[data-patrial]", m).click();
  at(m, when); main(m).click(); await nap(); await yes(); await nap();
  return sent();
}
"""


def run(code):
    src = "\n".join([(HERE / "minidom.js").read_text(encoding="utf-8"), *((JS / f).read_text(encoding="utf-8") for f in ("core.js", "videos.js")),
                     (HERE / "post_boxes_fake.js").read_text(encoding="utf-8"), DRIVE,
                     f'(async () => {{ {code} }})().then((r) => {{ console.log("@@" + JSON.stringify(r ?? null)); process.exit(0); }});'])
    r = subprocess.run([NODE, "-"], input=src, capture_output=True, text=True, encoding="utf-8", timeout=60)
    if "@@" not in r.stdout:
        raise AssertionError(r.stdout[-500:] + r.stderr[-1500:])
    return json.loads(r.stdout.split("@@")[1])


@unittest.skipUnless(NODE, "needs Node")
class SameAsBefore(unittest.TestCase):
    maxDiff = None

    def test_every_box_sends_what_it_sent(self):
        got = run("""const out = {};
          for (const p of ["instagram", "facebook", "youtube", "tiktok", "direct", "postiz"]) for (const change of [false, true]) for (const when of p === "postiz" ? [true] : [false, true])
            out[`${p} ${change ? "changed" : "as it is"} ${when ? "scheduled" : "now"}`] = await box(p, change, when);
          for (const p of ["instagram", "facebook", "youtube", "tiktok"]) for (const when of [false, true]) out[`${p} second ${when ? "scheduled" : "now"}`] = await box(p, "second", when);
          for (const [name, ticks, trial] of [["three", ["instagram", "facebook", "youtube"], false], ["with a trial reel", ["instagram", "facebook"], true], ["with tiktok", ["instagram", "tiktok"], false]]) for (const when of [false, true])
            out[`all: ${name} ${when ? "scheduled" : "now"}`] = await all(ticks, trial, when);
          return out;""")
        self.assertEqual(set(got), set(BEFORE))
        for name, sent in BEFORE.items():
            with self.subTest(name):
                self.assertEqual(got[name], sent)


@unittest.skipUnless(NODE, "needs Node")
class Popup(unittest.TestCase):
    def test_what_is_picked_beforehand(self):
        ticks, when, button = run("""const m = await popup();
          return [$$("[data-pp]:checked", m).map((x) => x.dataset.pp), $('[name="pwhen"]:checked', m).value, main(m).textContent];""")
        self.assertEqual((ticks, when), (["instagram", "facebook", "youtube"], "at"))      # TikTok only by hand
        self.assertTrue(button.startswith("Schedule for "), button)

    def test_the_button_says_what_it_does(self):
        self.assertEqual(run("""const m = await popup(), said = []; at(m, false); said.push(main(m).textContent); tick(m, ["youtube"]); said.push(main(m).textContent);
          tick(m, []); said.push(main(m).textContent, main(m).disabled); main(m).click(); await nap(); return [...said, sent().length];"""),
                         ["Post now to 3 places", "Post now to YouTube", "Tick a place first", True, 0])

    def test_now_asks_once_more_and_a_no_posts_nothing(self):
        asked, n, still = run("""const m = await popup(); tick(m, ["instagram", "tiktok"]); $("[data-patrial]", m).click(); at(m, false); main(m).click(); await nap();
          const q = text(); $('[data-mb="0"]', top_()).click(); await nap(200); return [q, sent().length, top_() === m];""")
        self.assertIn("Instagram (a trial reel), TikTok (a draft in your inbox)", asked)
        self.assertIn("live", asked)
        self.assertEqual((n, still), (0, True))

    def test_the_ticks_and_the_text_stay_after_a_box(self):
        got = run("""const m = await popup(); tick(m, ["facebook"]); let b = await open(m, "facebook"); put($("[data-fbcap]", b), "Mine"); main(b).click(); await nap(200);
          const after = [$$("[data-pp]:checked", m).map((x) => x.dataset.pp), row("facebook", m)];
          b = await open(m, "facebook"); const kept = $("[data-fbcap]", b).value; $('[data-mb="0"]', b).click(); await nap(200);
          return [...after, kept, row("facebook", m)];""")
        self.assertEqual(got[0], ["facebook"])
        self.assertIn("Your text", got[1])
        self.assertEqual(got[2], "Mine")
        self.assertNotIn("Your text", got[3])                      # (back to the studio's)

    def test_a_trial_reel_is_never_posted_as_a_normal_one(self):
        got = run("""let m = await popup(); $("[data-patrial]", m).click(); tick(m, ["instagram"]); EXTRA.instagram = { defaults: { trial: false, first_comment: true } };
          const b = await open(m, "instagram"), ticked = $("[data-igtrial]", b).checked; main(b).click(); await nap(200);
          const said = row("instagram", m); at(m, true); main(m).click(); await nap(); return [ticked, said, sent()[0][2].spec.trial];""")
        self.assertEqual(got[0], True)
        self.assertIn("trial reel", got[1])
        self.assertIs(got[2], True)

    def test_already_there_or_maybe_there(self):
        got = run("""PLAN.instagram = { go: false, why: "already posted" }; PLAN.facebook = { go: false, why: "maybe posted: Facebook gave no clear answer, so..." };
          PLAN.youtube = { go: false, why: "not connected (Settings -> Posting -> YouTube)" }; VIDEO.instagram = { permalink: "https://i/1" };
          const m = await popup(), first = [row("instagram", m), row("facebook", m), row("youtube", m), $$("[data-pp]:checked", m).length, $$("[data-again] button", m).map((b) => b.textContent)];
          const b = await open(m, "instagram"); main(b).click(); await nap(200); at(m, true); main(m).click(); await nap(); const before = sent().length, q = text(); await yes(); await nap(); return [...first, before, q, sent().map((x) => [x[1], x[2].platform, x[2].again])];""")
        self.assertIn("Already posted", got[0])
        self.assertIn("Open it", got[0])
        self.assertIn("Maybe posted: look there", got[1])
        self.assertIn("Not connected yet", got[2])
        self.assertEqual(got[3:6], [0, ["Post to Instagram again", "Post to Facebook again"], 0])
        self.assertIn("This makes a second post", got[6])
        self.assertEqual(got[7], [["/api/schedule", "instagram", True]])      # (the flag only after the question)

    def test_one_that_waits_keeps_its_own_text(self):
        """Its text is changed in the calendar's popup; here it only moves, through post_all, and never becomes a second post."""
        got = run("""PLAN.youtube = { item: "c1" }; EXTRA.items = [{ id: "c1", platform: "youtube", status: "waiting", at: 1, spec: {} }]; let opened = ""; globalThis.calItem = async (it) => { opened = it.id; };
          const m = await popup(), said = row("youtube", m), own = !!$('[data-pbox="youtube"]', m); $('[data-pitem="c1"]', m).click(); await nap(); tick(m, ["youtube"]); at(m, true); main(m).click(); await nap();
          return [said, own, opened, sent().map((x) => x[1])];""")
        self.assertIn("moves to this time", got[0])
        self.assertEqual(got[1:], [False, "c1", ["/api/schedule/postall"]])

    def test_what_fails_stays_and_what_worked_is_not_sent_again(self):
        got = run("""const m = await popup(); for (const p of ["instagram", "facebook"]) { main(await open(m, p)).click(); await nap(200); }
          tick(m, ["instagram", "facebook"]); at(m, false); EXTRA.fail = "/facebook/post"; main(m).click(); await nap(); await yes(); await nap(40);
          const first = [sent().map((x) => x[1]), top_() === m, $$("[data-pp]:checked", m).map((x) => x.dataset.pp), $("#toast").textContent];
          EXTRA.fail = ""; NOTED.length = 0; main(m).click(); await nap(); await yes(); await nap(40); return [...first, sent().map((x) => x[1])];""")
        self.assertEqual(got[0], ["/api/instagram/post", "/api/facebook/post"])
        self.assertEqual(got[1:3], [True, ["facebook"]])
        self.assertIn("Facebook: it said no", got[3])
        self.assertEqual(got[4], ["/api/facebook/post"])

    LOST = """const m = await popup(); main(await open(m, "instagram")).click(); await nap(200); tick(m, ["instagram"]); EXTRA.lost = "/api/"; """

    def test_a_lost_answer_is_not_sent_twice(self):
        """It was taken, its answer got lost: the place is on its way (or waits), so your text and its tick go, and a second press sends nothing."""
        for now, plan in ((True, {"go": False, "why": "being posted right now"}), (True, {"go": False, "why": "already posted"}), (True, {"go": False, "why": "maybe posted: x"}), (False, {"go": True, "item": "c1"})):
            got = run(self.LOST + f"""EXTRA.after = () => {{ PLAN.instagram = {json.dumps(plan)}; }}; at(m, {json.dumps(not now)}); main(m).click(); await nap(); await yes(); await nap(60);
              const n = sent().length; EXTRA.lost = ""; main(m).click(); await nap(); await yes(); await nap(60); return [n, sent().length, row("instagram", m), $("#pp-instagram", m).checked, $("#toast").textContent];""")
            with self.subTest(plan=plan):
                self.assertEqual((got[0], got[1], got[3]), (1, 1, False))
                self.assertNotIn("Your text", got[2])
                self.assertIn("no answer came back", got[4])

    def test_a_lost_answer_of_a_second_post(self):
        """It was there already, so the plan looks the same before and after: never offered as if nothing happened."""
        got = run("""PLAN.instagram = { go: false, why: "already posted" }; """ + self.LOST.replace('open(m, "instagram")', 'open(m, "instagram")') + """at(m, false); main(m).click(); await nap(); await yes(); await nap(60);
          EXTRA.lost = ""; main(m).click(); await nap(); await yes(); await nap(60); return [sent().length, sent()[0][2].again];""")
        self.assertEqual(got, [1, True])

    def test_one_press_during_a_slow_answer(self):
        got = run("""const m = await popup(); main(await open(m, "instagram")).click(); await nap(200); tick(m, ["instagram"]); at(m, true); EXTRA.slow = 60; main(m).click(); await nap(20);
          $("[data-patrial]", m).dispatchEvent({ type: "change" }); $('[name="pwhen"][value="at"]', m).dispatchEvent({ type: "change" }); const off = main(m).disabled; main(m).click(); await nap(200); return [off, sent().length];""")
        self.assertEqual(got, [True, 1])

    def test_enter_sends_nothing(self):
        got = run("""const m = await popup(), press = async (el) => { const e = { type: "keydown", key: "Enter" }; el.dispatchEvent(e); await nap(); return !!e.defaultPrevented; };
          const stopped = [await press($("#pp-instagram", m)), await press($("[data-pawhen]", m))]; const q = await uiAsk(); return [stopped, sent().length, top_() === m, q];
          async function uiAsk() { let done = null; uiPrompt("Name", { value: "x" }).then((v) => { done = v; }); await nap(); await press($("input", top_())); await nap(); return done; }""")
        self.assertEqual(got, [[True, True], 0, True, "x"])          # (in other popups Enter still presses the main button)

    def test_a_direct_tiktok_post_drops_the_draft(self):
        got = run("""const m = await popup(); main(await open(m, "tiktok")).click(); await nap(200); const drafted = row("tiktok", m); const b = await open(m, "tiktok");
          $('[name="tthow"][value="direct"]', b).click(); await nap(); type(b, "tiktok", true, true); $("[data-tdgo]", b).click(); await nap(); await yes(); await nap(); $(".modal-x", b).click(); await nap(200); await yes(); $('[data-mb="1"]', top_())?.click(); await nap(200);
          const after = [row("tiktok", m), $("#pp-tiktok", m).checked]; tick(m, ["instagram"]); return [drafted, ...after, sent().filter((x) => /tiktok/.test(x[1])).length];""")
        self.assertIn("Your text", got[0])
        self.assertNotIn("Your text", got[1])
        self.assertEqual(got[2:], [False, 1])

    def test_the_next_free_time_is_free_for_all_that_is_ticked(self):
        got = run("""const m = await popup(), first = EXTRA.asked.at(-1); tick(m, ["youtube"]); await nap(); const then = EXTRA.asked.at(-1), was = $("[data-pawhen]", m).value; EXTRA.slot = 1893600000;
          main(m).click(); await nap(40); const moved = [sent().length, $("[data-pawhen]", m).value !== was, $("#toast").textContent, main(m).disabled]; main(m).click(); await nap(40); const n = sent().length;
          return [first, then, moved, n];""")
        self.assertEqual(got[:2], ["instagram,facebook,youtube", "youtube"])
        self.assertEqual((got[2][0], got[2][1], got[2][3], got[3]), (0, True, False, 1))      # taken meanwhile: said, and it needs another press
        self.assertIn("That time is taken now", got[2][2])

    def test_a_time_of_your_own_is_not_moved(self):
        got = run("""const m = await popup(); at(m, true); tick(m, ["youtube"]); EXTRA.slot = 1893600000; await nap(); const v = $("[data-pawhen]", m).value; main(m).click(); await nap(40); return [v === AT, sent().length];""")
        self.assertEqual(got, [True, 1])

    def test_what_a_platform_would_refuse(self):
        got = run("""EXTRA.facebook = { problems: { video: [], reel: ["it is too long"] } }; EXTRA.youtube = { quota: { left_uploads: 0 } }; EXTRA.instagram = { ready: false };
          const m = await popup(); let b = await open(m, "facebook"); const fine = main(b).disabled; put($("[data-fbas]", b), "reel"); const reel = [main(b).disabled, text(b)]; put($("[data-fbas]", b), "video"); main(b).click(); await nap(200);
          b = await open(m, "instagram"); const ig = main(b).disabled; $(".modal-x", b).click(); await nap(200);
          b = await open(m, "youtube"); main(b).click(); await nap(200); tick(m, ["youtube"]); at(m, false); main(m).click(); await nap(); const none = [sent().length, $("#toast").textContent];
          $('[name="pwhen"][value="at"]', m).click(); at(m, true); main(m).click(); await nap(); return [fine, reel, ig, none, sent().map((x) => x[1])];""")
        self.assertEqual((got[0], got[1][0], got[2]), (False, True, True))
        self.assertIn("won't take it as a Reel: it is too long", got[1][1])
        self.assertEqual(got[3][0], 0)
        self.assertIn("used up", got[3][1])
        self.assertEqual(got[4], ["/api/schedule"])                # a time tomorrow is fine

    def test_nothing_is_picked_for_the_user_in_tiktoks_form(self):
        got = run("""const m = await popup(), b = await open(m, "tiktok"); $('[name="tthow"][value="direct"]', b).click(); await nap();
          const foot = $(".tt-foot", b), first = [$("[data-tdwho]", b).value, $$("[data-td]:checked", b).length, $("[data-tdgo]", b).disabled, $("[data-tdsched]", b).disabled, $('[data-td="duet"]', b).disabled, main(b).disabled];
          const kids = foot.children.map((e) => Object.keys(e.attrs).filter((k) => k.startsWith("data"))[0] || e.className); put($("[data-tdwho]", b), "PUBLIC_TO_EVERYONE");
          return [first, kids, $("[data-tdconsent]", b).textContent, $("[data-tdgo]", b).disabled];""")
        self.assertEqual(got[0], ["", 0, True, True, True, True])
        self.assertEqual(got[1], ["data-tdwhy", "data-tdconsent", "foot-right"])      # the consent right above the buttons
        self.assertEqual(got[2:], ["By posting...", False])

    def test_what_was_typed_is_not_lost(self):
        got = run("""const m = await popup(), b = await open(m, "youtube"); put($("[data-ytcap]", b), "Mine"); $(".modal-x", b).click(); await nap(); const q1 = $("h3", top_()).textContent; $('[data-mb="0"]', top_()).click(); await nap(200);
          main(b).click(); await nap(200); $(".modal-x", m).click(); await nap(); return [q1, $("h3", top_()).textContent];""")
        self.assertEqual(got, ["Close without saving?", "Close without saving?"])

    def test_an_earlier_version_only_goes_to_postiz(self):
        got = run("""VIDEO.previous = true; const m = await popup(); return [$$("[data-pp]", m).length, $$("[data-pz]", m).length, !!main(m)];""")
        self.assertEqual(got, [0, 1, False])


if __name__ == "__main__":
    unittest.main()
