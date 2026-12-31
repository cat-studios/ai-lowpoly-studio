"use strict";
/* Low Poly Studio - Stats page. */

// 📊 Stats (pipeline/stats.py): the views per platform, what works best (pipeline/learn.py), and every video's numbers
const HOOK_NAMES = { number: "🔢 A surprising number", question: "❓ A bold question", wait_what: "😳 Wait, what?",
  myth_buster: "🙅 Most people are wrong", confession: "🤫 A confession", "?": "Not recorded (older videos)" };
const ST_DIMS = { kind: ["Kind", "Kinds"], hook_style: ["First line", "First lines"], length: ["Length", "Lengths"], set: ["Place", "Places"] };   // every other trait is under More
const ST_OLD = 86400;                                                // numbers older than a day: getting new ones is the next step
const ST_BEST = 5, ST_WORST = 2, ST_ENOUGH = 3, ST_EARLY = 8;       // rows shown; videos a row needs to be listed, and to be more than an early hint
// what is open or picked; `lists` = the two video lists in the order last asked for (a saved number must not move its row)
const ST_YES_NO = { brainrot: "brain rot", keyword: "a comment keyword", guest: "someone else in it" };
const ST = { dim: "kind", picked: false, all: false, order: "views", blank: false, open: new Set(), more: new Set(), lists: null };

const stNum = (x) => x == null ? "-" : Number(x).toLocaleString();
const stMany = (n, word) => `${stNum(n)} ${word}${Number(n) === 1 ? "" : "s"}`;
const stKind = (id) => { const t = tplOf(id); return t.name ? `${t.icon} ${t.name}` : id === "gameplay" ? "🎮 Gameplay" : id === "skit" ? "🎭 Skit" : id; };
const stSum = (xs) => { const have = xs.filter((x) => x != null); return have.length ? have.reduce((a, b) => a + b, 0) : null; };
const stTotal = (v) => stSum([v.views, v.yt?.views, v.fb?.views]);
const stHasNumbers = (v) => [v, v.yt || {}, v.fb || {}].some((p) => ["views", "likes", "comments", "shares", "saved", "reach"].some((k) => p[k] != null));
function stName(dim, v) {
  if (dim === "kind") return stKind(v);
  if (dim === "hook_style") return HOOK_NAMES[v] || v;
  if (dim === "set") return META.catalog.sets[v]?.name || v;
  if (dim === "staging") return v === "-" ? "Not a method video" : MP_STAGING[v] || v;
  if (dim === "cover") return `Cover ${String(v).toUpperCase()}`;
  return ST_YES_NO[dim] ? `${v === "yes" ? "With" : "Without"} ${ST_YES_NO[dim]}` : v;
}

/* ---- What works best: every trait against your usual video */
const stPct = (e) => Math.round((e.lift - 1) * 100);
// the best and the worst of the values that are more than luck (`sure`: learn.py works it out)
function stFound(d) {
  const sure = d.values.filter((e) => e.sure);
  return { up: sure.find((e) => e.lift > 1), down: sure.filter((e) => e.lift < 1).pop() };
}
const stClear = (d) => { const { up, down } = stFound(d); return !!(up || down); };
function stSay(d) {
  const { up, down } = stFound(d), name = (e) => `<b>${esc(stripEmoji(stName(d.dim, e.value)))}</b>`;
  const text = up && down ? `${name(up)} does best so far. ${name(down)} does worse.` : up ? `${name(up)} does better than usual.` : down ? `${name(down)} does worse than usual.` : "";
  return text && `<p class="st-say">${text}</p>`;
}
function stBars(d, values) {
  const most = Math.max(50, ...d.values.map((e) => Math.abs(stPct(e))));
  return values.map((e) => { const p = stPct(e), w = Math.abs(p) / most * 50, hint = e.sure ? "" : e.videos < ST_EARLY ? "early hint" : "not proven yet";
    return `<div class="st-bar ${hint ? "hint" : ""}"><span>${esc(stName(d.dim, e.value))}${hint ? ` <em class="muted small">${hint}</em>` : ""}</span><i aria-hidden="true"><u class="${p > 0 ? "up" : ""}" style="left:${p > 0 ? 50 : 50 - w}%;width:${w}%"></u></i>
      <b>${p > 0 ? "+" : ""}${p} %</b><small class="muted">${e.avg == null ? "" : `usually ${stMany(Math.round(e.avg), "view")} a post · `}${stMany(e.videos, "video")}</small></div>`; }).join("");
}
const stDims = (L) => (L.dims || []).filter((d) => (d.values || []).length);
const stOf = (L, choice) => stDims(L).filter((d) => choice === "more" ? !ST_DIMS[d.dim] : d.dim === choice);
const ST_UNCLEAR = '<p class="st-say">Too early to be sure: this can still be luck. More videos will tell.</p>';
function stWorks(L) {
  if (L.error) return '<p class="muted">Couldn\'t compare the videos. The reason is on the <a href="#logs">Logs page</a>.</p>';
  const [d, ...rest] = stOf(L, ST.dim);
  if (!d) return '<p class="muted">Nothing to compare here yet.</p>';
  if (ST.dim === "more") return ([d, ...rest].some(stClear) ? "" : ST_UNCLEAR) + [d, ...rest].map((x) => `<h5>${esc(x.label)}</h5>${stSay(x)}${stBars(x, x.values)}`).join("");
  const enough = d.values.filter((e) => e.videos >= ST_ENOUGH), best = (enough.length ? enough : d.values).slice(0, ST_BEST);
  const { up, down } = stFound(d);
  if (up && !best.includes(up)) best.splice(-1, 1, up);                    // what the sentence names is always in the list
  const less = enough.filter((e) => e.lift < 1 && !best.includes(e)), worst = less.slice(-ST_WORST);
  if (less.includes(down) && !worst.includes(down)) worst.splice(0, 1, down);
  return `${stSay(d) || ST_UNCLEAR}${stBars(d, ST.all ? d.values : best)}
    ${!ST.all && worst.length ? `<h5>Works less well</h5>${stBars(d, worst)}` : ""}
    ${d.values.length > best.length + worst.length ? `<button id="st-all">${ST.all ? "Show fewer" : `Show all ${d.values.length}`}</button>` : ""}`;
}
function stLeft(L) {                                       // what the bars leave out
  const d = ST.dim !== "more" && stOf(L, ST.dim)[0], enough = d ? d.values.filter((e) => e.videos >= ST_ENOUGH).length : 0;
  return !d || ST.all || enough === d.values.length ? "" : enough ? `${ST_DIMS[d.dim][1]} with only 1 or 2 videos are left out.` : `It is early: nothing here has ${ST_ENOUGH} videos yet.`;
}
function stLearning(L) {                                   // do auto-made videos use it?
  if (!L.dims) return "";
  const text = !L.on ? "Auto-made videos don't use this: learning is off."
    : L.active ? `Auto-made videos lean towards what works. ${L.explore} % of the picks still try anything.`
    : `Auto-made videos will use this once ${L.min_videos} videos have numbers (now ${L.videos}).`;
  return `<p class="muted small">${esc(text)} <a href="#settings" data-goset="auto" data-gokey="learn.on">Settings</a></p>`;
}
const stMore = (id, title, body) => body ? `<details id="${id}" ${ST.more.has(id) ? "open" : ""}><summary>${title}</summary>${body}</details>` : "";
function stWatched(s) {                                    // YouTube: how much of a video people watch, by kind or first line
  const rows = (ST.dim === "kind" ? s.yt_by : ST.dim === "hook_style" ? s.yt_by_hook : null) || [];
  if (!rows.length) return ST.dim === "kind" && s.youtube?.channel ? '<p class="muted small">Your YouTube videos show here after "Get the numbers".</p>' : "";
  return `<table class="st-table"><tr><th>${ST_DIMS[ST.dim][0]}</th><th>Videos</th><th>Average views</th><th>Watched</th><th>Seconds watched</th><th>New subscribers</th></tr>
    ${rows.map((e) => `<tr><td>${esc(stName(ST.dim, e.value))}</td><td>${e.videos}</td><td>${stNum(e.avg_views)}</td><td>${e.avg_view_pct == null ? "-" : e.avg_view_pct + " %"}</td><td>${stNum(e.avg_view_secs)}</td><td>${stNum(e.subs)}</td></tr>`).join("")}</table>`;
}
function stKeywords(k) {
  return k?.asked ? `<p>${stNum(k.asked)} people commented a keyword, ${stNum(k.sent)} got their DM.</p>
    ${(k.top || []).map((e) => `<div class="st-key"><span>${esc(e.title)}</span><span class="muted small">${stMany(e.asked, "comment")} · ${stMany(e.sent, "DM")}</span></div>`).join("")}` : "";
}

/* ---- Your videos: one line each, a click opens the rest */
function stRow(v, s) {
  const open = ST.open.has(v.key), cells = [["YouTube", v.yt?.views], ["Facebook", v.fb?.views], ["Instagram", v.views]], all = stNum(stTotal(v));
  return `<div class="st-vid" data-key="${esc(v.key)}"><button class="st-row" id="st-r-${esc(v.key)}" aria-expanded="${open}" aria-controls="st-d-${esc(v.key)}"
      aria-label="${esc(`${v.title}: all ${all}, ${cells.map(([p, n]) => `${p} ${stNum(n)}`).join(", ")}`)}">
      <span class="st-title">${esc(v.title)}</span><b>${all}</b><span class="st-plat">${cells.map(([p, n]) => `<span data-p="${p}">${stNum(n)}</span>`).join("")}</span><span class="jp-chev">▾</span></button>
    <div class="st-more" id="st-d-${esc(v.key)}" ${open ? "" : "hidden"}>${open ? stDetails(v, s) : ""}</div></div>`;
}
function stDetails(v, s) {
  const yt = v.yt || {}, fb = v.fb || {}, ytUrl = yt.id ? `https://youtu.be/${yt.id}` : yt.url;
  const line = (p) => [["views", "view"], ["likes", "like"], ["comments", "comment"], ["shares", "share"], ["saved", "save"]]
    .filter(([k]) => p[k] != null).map(([k, word]) => stMany(p[k], word))
    .concat(p.reach == null ? [] : `reached ${stNum(p.reach)}`, p.avg_view_pct == null ? [] : `${p.avg_view_pct} % watched`,
      p.avg_view_secs == null ? [] : `${stMany(p.avg_view_secs, "second")} watched`, p.subs_gained == null ? [] : stMany(p.subs_gained, "new subscriber")).join(" · ");
  const facts = [["Kind", v.template && stKind(v.template)], ["Length", v.seconds && `${v.seconds} s`],
    ["Cover", s.covers[v.key] && s.covers[v.key].toUpperCase()], ["YouTube", line(yt)], ["Facebook", line(fb)], ["Instagram", line(v)]].filter(([, x]) => x);
  const links = [["YouTube", ytUrl], ["Facebook", fb.url], ["Instagram", v.permalink]].filter(([, u]) => u);
  return `${facts.length ? `<dl class="kv">${facts.map(([k, x]) => `<dt>${k}</dt><dd>${esc(x)}</dd>`).join("")}</dl>` : ""}
    ${links.length ? `<div class="btns">${links.map(([p, u]) => `<a class="btn" href="${esc(u)}" target="_blank" rel="noopener">Open on ${p}</a>`).join("")}</div>` : ""}
    <div class="row"><label>Type the views (Instagram)<input type="number" min="0" data-f="views" id="st-v-${esc(v.key)}" value="${esc(v.views ?? "")}"></label>
      <label>Linked Instagram post<select data-f="ig_id" id="st-p-${esc(v.key)}"><option value="">-</option>${s.posts.map((p) => `<option value="${esc(p.id)}" ${v.ig_id === p.id ? "selected" : ""}>${esc((p.timestamp || "").slice(0, 10) + " " + (p.caption || "").slice(0, 40))}</option>`).join("")}</select></label></div>`;
}

async function pageStats() {
  const s = await api("GET", "/api/stats");
  if (!pageOpen("stats")) return;
  app.innerHTML = `<div class="st-page"><div class="assets-head st-head"><h2>Stats</h2>
      <span class="muted small">${s.connected ? (s.fetched ? `Updated ${ago(s.fetched)}` : "Not updated yet") : '<button class="linklike" data-goset="instagram">Connect Instagram, Facebook or YouTube first</button>'}</span>
      <button id="st-fetch" class="${s.connected && Date.now() / 1000 - (s.fetched || 0) > ST_OLD ? "primary" : ""}" ${s.connected ? "" : "disabled"}>🔄 Get the numbers</button></div>
    <div class="inline-job" id="st-job"></div><div id="st-body"></div></div>`;
  $("#st-fetch").onclick = guard(async (e) => {
    const btn = e.currentTarget; btn.disabled = true;
    const job = await api("POST", "/api/stats/fetch").catch((x) => { btn.disabled = false; throw x; });
    watchJob(job, $("#st-job"), (j) => { btn.disabled = false; if (j.status === "done") toast("Numbers updated"); else jobFailed(j, "Couldn't get the numbers"); if (location.hash === "#stats") pageStats(); });
  });
  drawStats(s);
}
// keep = the lists stay in the order they have (a click, a saved number)
function drawStats(s, keep = false) {
  const box = $("#st-body"), was = document.activeElement, had = was?.id, paged = was?.dataset?.pager;
  if (!box) return;                                        // the page was left while a number was saved
  const vids = new Map(s.videos.map((v, at) => [v.key, { ...v, at }]));      // (newest first)
  s.rows.forEach((r) => { const v = vids.get(r.key); vids.set(r.key, { ...r, title: v?.title || r.title, at: v?.at ?? 1e9 }); });
  if (!keep || !ST.lists) {
    const by = { views: (a, b) => (stTotal(b) ?? -1) - (stTotal(a) ?? -1), newest: (a, b) => a.at - b.at, title: (a, b) => a.title.localeCompare(b.title) }[ST.order];
    const all = [...vids.values()].sort(by);
    ST.lists = [all.filter(stHasNumbers), all.filter((v) => !stHasNumbers(v))].map((l) => l.map((v) => v.key));
  }
  const [counted, blank] = ST.lists.map((l) => l.filter((k) => vids.has(k)).map((k) => vids.get(k)));
  const L = s.learned || {}, waiting = L.waiting || 0, yt = s.youtube || {}, h = yt.history || [], grown = h.length > 1 ? h[h.length - 1][1] - h[0][1] : null;
  if (!ST.picked && !keep) ST.dim = [...Object.keys(ST_DIMS), "more"].find((c) => stOf(L, c).some(stClear)) || "kind";      // opens on the clearest evidence
  const works = stWorks(L), seen = (f) => s.rows.filter((r) => f(r) != null), posts = (n) => n ? stMany(n, "video") : "";
  const tile = (name, f, sub) => { const n = seen(f); return `<div class="panel"><span class="muted">${name}</span><b>${stNum(stSum(n.map(f)))}</b><small class="muted">${sub || posts(n.length)}</small></div>`; };
  const list = (key, items) => { const pg = pageSlice(key, items, 20);
    return `${pagerHtml(key, pg, items.length)}<div class="st-row st-cols" aria-hidden="true"><span>Video</span><b>All</b><span class="st-plat"><span>YouTube</span><span>Facebook</span><span>Instagram</span></span><span></span></div>
      ${pg.items.map((v) => stRow(v, s)).join("")}${pagerHtml(key, pg, items.length, true)}`; };
  box.innerHTML = `<div class="st-tiles">
      ${tile("All views", stTotal)}
      ${tile("YouTube", (r) => r.yt?.views, yt.channel ? `${yt.subscribers == null ? "Subscribers hidden" : stMany(yt.subscribers, "subscriber")}${grown == null ? "" : ` (${grown >= 0 ? "+" : ""}${grown} since ${ago(h[0][0])})`}` : "")}
      ${tile("Facebook", (r) => r.fb?.views)}
      ${tile("Instagram", (r) => r.views, s.keyword?.asked ? stMany(s.keyword.asked, "keyword comment") : "")}</div>
    <div class="panel"><h4>What works best</h4>
      <div class="seg">${[...Object.entries(ST_DIMS).map(([d, [name]]) => [d, name]), ["more", "More"]].map(([d, name]) =>
        `<button class="seg-btn ${d === ST.dim ? "on" : ""}" id="st-by-${d}" data-by="${d}" aria-pressed="${d === ST.dim}">${name}</button>`).join("")}</div>
      ${works}
      ${L.error ? "" : stMore("st-how", "How this is worked out", `<p class="muted small">Compared with your usual video: views on every platform, how much people watch, likes and shares.${works.includes("not proven yet") ? " Not proven yet = it can still be luck." : works.includes("early hint") ? " Early hint = it can still be luck." : ""}${waiting ? ` ${stNum(waiting)} new video${waiting === 1 ? " waits until it is" : "s wait until they are"} 3 days old.` : ""} ${stLeft(L)}</p>${stLearning(L)}`)}
      ${stMore("st-watched", "How much people watch on YouTube", stWatched(s))}
      ${stMore("st-keys", "Keyword comments per video", stKeywords(s.keyword))}</div>
    <div class="panel"><div class="st-listhead"><h4>Your videos</h4><label>Order <select id="st-order">${options(["views", "newest", "title"], ST.order, { views: "Most views", newest: "Newest", title: "Title" })}</select></label></div>
      ${counted.length ? list("stats", counted) : `<p class="muted">${blank.length ? 'No numbers yet. Press "Get the numbers", or open a video below and type its views.' : 'No videos yet. <a href="#create">Make one</a>'}</p>`}
      ${blank.length ? `<button id="st-blank" aria-expanded="${ST.blank}">${ST.blank ? "Hide" : "Show"} ${stMany(blank.length, "video")} without numbers</button>${ST.blank ? list("stats-blank", blank) : ""}` : ""}
      <p class="muted small">TikTok's numbers aren't here yet. Which cover you posted is noted on 🖼 Cover.</p></div>`;
  if (had) document.getElementById(had)?.focus({ preventScroll: true });      // the keyboard stays where it was
  if (paged) $(`[data-pager="${paged}"].on`, box)?.focus({ preventScroll: true });
  const again = () => drawStats(s, true), on = (sel, f) => { const el = $(sel, box); if (el) el.onclick = () => { f(); again(); }; };
  bindPager("stats", again); bindPager("stats-blank", again);
  on("#st-all", () => ST.all = !ST.all);
  on("#st-blank", () => ST.blank = !ST.blank);
  $$("[data-by]", box).forEach((b) => b.onclick = () => { ST.dim = b.dataset.by; ST.picked = true; ST.all = false; again(); });
  $$("details", box).forEach((d) => d.ontoggle = () => ST.more[d.open ? "add" : "delete"](d.id));
  $("#st-order", box).onchange = (e) => { ST.order = e.target.value; PAGER.stats = PAGER["stats-blank"] = 1; drawStats(s); };
  $$(".st-vid > button", box).forEach((b) => b.onclick = () => { const k = b.parentNode.dataset.key; ST.open[ST.open.has(k) ? "delete" : "add"](k); again(); });
  $$("[data-f]", box).forEach((inp) => inp.onchange = guard(async () => {
    await api("PUT", `/api/stats/${encodeURIComponent(inp.closest("[data-key]").dataset.key)}`, { [inp.dataset.f]: inp.value });
    toast("Saved"); drawStats(await api("GET", "/api/stats"), true);
  }));
}
