// The studio's answers for the Post boxes, made up; what the page sends is noted. Nothing leaves this file.
const nap = (ms = 12) => new Promise((r) => setTimeout(r, ms));
const AT = "2030-03-04T15:06";                       // typed into every time field
const NOTED = [], PLAN = { instagram: {}, facebook: {}, youtube: {}, tiktok: {} }, EXTRA = {};
META = { settings: { postiz: { url: "x" }, zipline: { url: "x" }, facebook: {}, youtube: {}, tiktok: {} }, catalog: { sets: {} } };
const VIDEO = { key: "v", name: "v", title: "A title", episode: "v", url: "/media/v.mp4", size: 1, updated: 1 };
const BASE = { ok: true, ready: true, needs_zipline: false, problems: [], seconds: 31, caption: "The studio's text", comment: "A question?", posted: null };
const ANSWERS = [
  [/^\/api\/videos$/, () => [VIDEO]],
  [/^\/api\/schedule\/postall\?/, () => ({ plan: Object.fromEntries(Object.entries(PLAN).map(([p, x]) => [p, { go: true, why: "", item: null, ...x }])) })],
  [/^\/api\/schedule\/slot/, (url) => { (EXTRA.asked ||= []).push(url.split("platform=")[1]); return { at: EXTRA.slot || 1893500000 }; }],
  [/^\/api\/schedule\/video\//, () => ({ items: EXTRA.items || [] })],
  [/^\/api\/instagram\/prepare/, () => ({ ...BASE, songs: [{ id: "77", title: "S", artist: "A" }], defaults: { trial: true, graduation: "SS_PERFORMANCE", share_to_feed: true, first_comment: true, cover: "a", music: "auto" }, ...EXTRA.instagram })],
  [/^\/api\/instagram\/songs/, () => ({ songs: [] })],
  [/^\/api\/facebook\/prepare/, () => ({ ...BASE, page: "P", title: "T", problems: { video: [], reel: [] }, defaults: { as: "video", cover: "a", first_comment: true }, ...EXTRA.facebook })],
  [/^\/api\/youtube\/prepare/, () => ({ ...BASE, channel: "C", title: "T", tags: ["one", "two"], quota: { left_uploads: 5 }, categories: { 24: "Entertainment", 28: "Science" }, discord_ready: true, discord_on: true, discord: "New: **{title}**",
    defaults: { privacy: "public", made_for_kids: false, first_comment: true, category: "24", cover: "a" }, ...EXTRA.youtube })],
  [/^\/api\/tiktok\/prepare/, () => ({ ...BASE, account: "@me", today: 0, pending_max: 5, direct: true, ...EXTRA.tiktok })],
  [/^\/api\/tiktok\/creator/, () => ({ ok: true, film: "F", url: "/media/v.mp4", privacy: { PUBLIC_TO_EVERYONE: "Everyone", SELF_ONLY: "Only me" }, consent: "By posting...", consent_branded: "By posting (branded)...",
    creator: { nickname: "Me", username: "me", avatar: "", privacy: ["PUBLIC_TO_EVERYONE", "SELF_ONLY"], off: ["duet"], max_s: 600 } })],
  [/^\/api\/postiz\/captions/, () => ({ ok: true, captions: { d: { platform: "discord", name: "D", content: "Hi" }, b: { platform: "bluesky", name: "B", title: "BT", content: "Bc", comment: "Bq" }, i: { platform: "instagram", content: "x" } } })],
  [/^\/api\/postiz\/slot/, () => ({ ok: true, date: "2030-01-01T10:00:00Z", from: "slot" })],
];
globalThis.fetch = async (url, o = {}) => {
  const J = (d, ok = true) => ({ ok, status: ok ? 200 : 400, json: async () => JSON.parse(JSON.stringify(d)) });
  const hit = ANSWERS.find(([re]) => re.test(url));
  if (hit) return J(hit[1](url));
  if (/^\/api\/jobs/.test(url)) return J(/\/jobs$/.test(url) ? [] : { id: "j", status: "running", log: [], log_len: 0 });
  NOTED.push([o.method, url, o.body ? JSON.parse(o.body) : null]);
  if (EXTRA.slow) await nap(EXTRA.slow);
  if (EXTRA.lost && url.includes(EXTRA.lost)) { EXTRA.after?.(); throw new TypeError("Failed to fetch"); }      // it arrived, its answer didn't
  if (EXTRA.fail && url.includes(EXTRA.fail)) return J({ error: "it said no" }, false);
  return J({ ok: true, id: "j", status: "queued", title: "x", item: { id: "n", at: 1893500000 }, jobs: [], plan: {} });
};
function fresh() {
  document.body.innerHTML = '<main id="app"></main><div id="toast" hidden></div>';
  NOTED.length = 0; VID_ALL = [VIDEO];
}
// a time as it was typed, whatever the clock of this PC
const local = (v) => { const d = new Date(typeof v === "number" ? v * 1000 : v); return new Date(d - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16); };
const sent = () => NOTED.map(([how, url, b]) => [how, url, b && { ...b, ...(b.at ? { at: local(b.at) } : {}), ...(b.date ? { date: local(b.date) } : {}) }]);
// the question before something goes live: yes
const yes = async () => { const m = $$(".modal-wrap:not(.closing) .modal").pop(); if (m && $(".modal-msg", m)) $('[data-mb="1"]', m).click(); };
// every field of a box, changed to something else
const OTHER = { instagram: { igcap: "Mine", igcom: "Q", igtrial: false, iggradv: "MANUAL", igfeed: false, igcover: "b", igmusic: "77" },
  facebook: { fbas: "reel", fbtitle: "Mine", fbcap: "Mine", fbcom: "Q", fbcover: "frame" },
  youtube: { yttitle: "Mine", ytcap: "Mine", yttags: "a, b ,, c", ytcom: "", ytdc: true, ytdctext: "Look", ytpriv: "private", ytkids: true, ytcat: "28", ytcover: "off" },
  tiktok: { ttcap: "Mine" }, postiz: { pc: "Mine", pt: "Mine", pcm: "Q" } };
// and another set, none of them the usual one
const SECOND = { instagram: { igcap: "Second", igcom: "", igtrial: true, iggradv: "MANUAL", igfeed: true, igcover: "b", igmusic: "77" },
  facebook: { fbas: "video", fbtitle: "", fbcap: "Second", fbcom: "", fbcover: "b" },
  youtube: { yttitle: "Second", ytcap: "Second", yttags: "", ytcom: "", ytdc: true, ytdctext: "Second {title}", ytpriv: "private", ytkids: false, ytcat: "24", ytcover: "b" }, tiktok: { ttcap: "Second" } };
function put(el, v) { if (typeof v === "boolean") el.checked = v; else el.value = v; el.dispatchEvent({ type: "input" }); el.dispatchEvent({ type: "change" }); }
function type(m, p, direct, change) {
  if (!direct) return Object.entries((change === "second" ? SECOND : OTHER)[p]).forEach(([k, v]) => { const els = $$(`[data-${k}]`, m); if (!els.length) throw new Error("no field " + k); els.forEach((el) => put(el, v)); });
  put($("[data-tdwho]", m), "PUBLIC_TO_EVERYONE");              // (nothing is picked for the user: without it nothing goes)
  if (change) { put($("[data-tdcap]", m), "Mine"); for (const k of ["comment", "stitch", "disclose", "brand", "ai"]) put($(`[data-td="${k}"]`, m), true); }
}
