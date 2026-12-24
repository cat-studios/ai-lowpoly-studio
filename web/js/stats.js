"use strict";
/* Low Poly Studio - Stats page. */

// 📊 Stats (pipeline/stats.py): how posted videos did, next to their kind, length, cover and set
// 🧠 what the studio learned from the numbers (pipeline/learn.py) and whether auto-make uses it
function learnedPanel(L, name) {
  if (!L || L.error) return "";
  const state = !L.on ? "Switched off (Settings → 🌙 Auto-make → Learning)."
    : L.active ? `Auto-made videos lean towards the ones doing better - ${L.explore} % of picks still try anything, so new ideas get a chance.`
    : `Learning starts when ${L.min_videos} videos have numbers (now ${L.videos}). Until then auto-make picks for variety.`;
  const bar = (e) => {
    const pct = Math.round((e.lift - 1) * 100);
    const w = Math.min(100, Math.round(e.lift / 2.5 * 100));
    return `<div class="st-bar learn"><span>${esc(name(e.dim, e.value))}</span><i style="width:${w}%" class="${pct > 5 ? "up" : pct < -5 ? "down" : ""}"></i>
      <b>${pct > 0 ? "+" : ""}${pct} %</b> <span class="muted small">${e.videos} video${e.videos === 1 ? "" : "s"}</span></div>`;
  };
  return `<div class="panel"><h4>🧠 What works on your account</h4>
    <p class="muted small" style="margin:0 0 8px">${esc(state)} Each video is scored by how its views rank among yours, plus likes, comments, shares and saves per view; a trait with few videos stays near 0 % until there's more to go on.</p>
    ${(L.dims || []).map((d) => `<details ${d.dim === "kind" || d.dim === "hook_style" ? "open" : ""}><summary><b>${esc(d.label)}</b></summary>${d.values.map((e) => bar({ ...e, dim: d.dim })).join("")}</details>`).join("")
      || '<p class="muted small">No videos with numbers yet - press 🔄 Get the numbers.</p>'}</div>`;
}

async function pageStats() {
  drawStats(await api("GET", "/api/stats"));
}
function drawStats(s) {
  const pg = pageSlice("stats", s.videos, 30), rowOf = new Map(s.rows.map((r) => [r.key, r]));      // each row has a menu of 50 posts
  const num = (x) => x == null ? "-" : Number(x).toLocaleString();
  const dims = { kind: "Kind of video", hook: "Hook style (the first line)", length: "Length", cover: "Cover posted", set: "Set", brainrot: "🧠 Brain rot mode", staging: "Staging (the method)" };
  const tplName = (id) => { const t = tplOf(id); return t.name ? `${t.icon} ${t.name}` : id; };
  const HOOK_NAMES = { number: "🔢 A surprising number", question: "❓ A bold question", wait_what: "😳 Wait, what?",
    myth_buster: "🙅 Most people are wrong", confession: "🤫 A confession", "?": "Not recorded (older videos)" };
  const stagingName = (v) => v === "-" ? "Not a method video" : MP_STAGING[v] || v;
  const valueName = (d, v) => d === "kind" ? tplName(v) : d === "hook" ? (HOOK_NAMES[v] || v) : d === "set" ? (META.catalog.sets[v]?.name || v) : d === "staging" ? stagingName(v) : v;
  const ytTable = (rows, head, name) => rows.length ? `<table class="st-table"><tr><th>${head}</th><th>Videos</th><th>Avg views</th><th>Avg % watched</th><th>Avg seconds watched</th><th>Subscribers gained</th></tr>
    ${rows.map((e) => `<tr><td>${esc(name(e.value))}</td><td>${e.videos}</td><td>${num(e.avg_views)}</td><td>${e.avg_view_pct == null ? "-" : e.avg_view_pct + "%"}</td><td>${num(e.avg_view_secs)}</td><td>${num(e.subs)}</td></tr>`).join("")}</table>` : "";
  app.innerHTML = `<div class="assets-head"><div><h2>Stats</h2>
      <p class="muted small">How your posted videos did, next to what they were - to see which kinds work. Numbers come from Postiz (the videos you
        sent there, once posted - Instagram, Facebook, YouTube), Instagram and YouTube (Settings → ▶ YouTube), or you type the views in. Which cover you posted is noted on 🖼 Cover.</p></div></div>
    <div class="panel"><div class="row" style="align-items:center;gap:10px">
      <button id="st-fetch" class="primary" ${s.connected ? "" : "disabled"}>🔄 Get the numbers</button>
      <span class="muted small">${s.connected ? (s.fetched ? `Last fetched ${ago(s.fetched)}.` : "Not fetched yet.") : "Not connected - set up Postiz (Settings → 📤 Postiz), or Instagram (Settings → 📸 Instagram) / YouTube (Settings → ▶ YouTube)."}</span></div>
      <div class="inline-job" id="st-job"></div></div>
    ${learnedPanel(s.learned, (d, v) => d === "kind" ? tplName(v) : d === "hook_style" ? (HOOK_NAMES[v] || v) : d === "staging" ? stagingName(v) : v === "yes" ? "Yes" : v === "no" ? "No" : v)}
    ${s.keyword && s.keyword.asked ? `<div class="panel"><h4>💬 Comment keywords</h4>
      <p><b>${num(s.keyword.asked)}</b> people commented a keyword, <b>${num(s.keyword.sent)}</b> got their DM.</p>
      ${s.keyword.top.map((e) => `<div class="st-bar"><span>${esc(e.title)}</span><b>${num(e.asked)}</b> <span class="muted small">comments · ${e.sent} DMs</span></div>`).join("")}</div>` : ""}
    ${s.youtube && s.youtube.channel ? `<div class="panel"><h4>▶ YouTube</h4>
      <p><b>${s.youtube.subscribers == null ? "Subscribers hidden" : Number(s.youtube.subscribers).toLocaleString() + " subscribers"}</b>
      ${(() => { const h = s.youtube.history || []; if (h.length < 2) return ""; const d = h[h.length - 1][1] - h[0][1]; return ` <span class="muted small">${d >= 0 ? "+" : ""}${d} since ${ago(h[0][0])}</span>`; })()}</p>
      ${(s.yt_by || []).length ? ytTable(s.yt_by, "Kind of video", tplName) + ytTable(s.yt_by_hook || [], "Hook style", (v) => HOOK_NAMES[v] || v)
        : '<p class="muted small">Matched uploads show here after a fetch.</p>'}
    </div>` : ""}
    ${s.rows.length ? `<div class="stats-by">${Object.entries(dims).map(([d, label]) => (s.by[d] || []).length ? `<div class="panel"><h4>${label}</h4>
      ${(s.by[d] || []).map((e) => `<div class="st-bar"><span>${esc(valueName(d, e.value))}</span><b>${num(e.avg)}</b> <span class="muted small">avg · ${e.videos} video${e.videos > 1 ? "s" : ""}</span></div>`).join("")}</div>` : "").join("")}</div>`
      : '<p class="muted">No numbers yet - fetch them, or type a video\'s views below.</p>'}
    <div class="panel"><h4>Videos</h4>${pagerHtml("stats", pg, s.videos.length)}<table class="st-table"><tr><th>Video</th><th>Instagram views</th><th>Likes</th><th>Saves</th><th>Instagram post</th><th>YouTube views</th><th>% watched</th><th>YouTube</th><th>Facebook views</th><th>Likes</th></tr>
      ${pg.items.map((v) => { const r = rowOf.get(v.key) || {};
        return `<tr data-key="${esc(v.key)}"><td>${esc(v.title)}<div class="muted small">${esc(r.template ? tplName(r.template) : "")}${r.seconds ? ` · ${r.seconds} s` : ""}${s.covers[v.key] ? ` · cover ${s.covers[v.key].toUpperCase()}` : ""}</div></td>
          <td><input type="number" min="0" data-f="views" value="${r.views ?? ""}" style="width:90px"></td><td>${num(r.likes)}</td><td>${num(r.saved)}</td>
          <td><select data-f="ig_id"><option value="">-</option>${s.posts.map((p) => `<option value="${esc(p.id)}" ${r.ig_id === p.id ? "selected" : ""}>${esc((p.timestamp || "").slice(0, 10) + " " + (p.caption || "").slice(0, 40))}</option>`).join("")}</select>
            ${r.permalink ? `<a href="${esc(r.permalink)}" target="_blank" rel="noopener">↗</a>` : ""}</td>
          <td>${num((r.yt || {}).views)}</td><td>${(r.yt || {}).avg_view_pct == null ? "-" : r.yt.avg_view_pct + "%"}</td>
          <td>${(r.yt || {}).id ? `<a href="https://youtu.be/${esc(r.yt.id)}" target="_blank" rel="noopener">↗</a>` : (r.yt || {}).url ? `<a href="${esc(r.yt.url)}" target="_blank" rel="noopener">↗</a>` : "-"}</td>
          <td>${num((r.fb || {}).views)}${(r.fb || {}).url ? ` <a href="${esc(r.fb.url)}" target="_blank" rel="noopener">↗</a>` : ""}</td><td>${num((r.fb || {}).likes)}</td></tr>`; }).join("")}</table>${pagerHtml("stats", pg, s.videos.length, true)}</div>`;
  bindPager("stats", () => drawStats(s));
  $("#st-fetch").onclick = guard(async (e) => {
    const btn = e.currentTarget; btn.disabled = true;
    const job = await api("POST", "/api/stats/fetch");
    watchJob(job, $("#st-job"), (j) => { btn.disabled = false; toast(j.status === "done" ? "Numbers updated" : "Couldn't get them - see the log", j.status !== "done"); if (location.hash === "#stats") pageStats(); });
  });
  $$(".st-table [data-f]").forEach((inp) => inp.onchange = guard(async () => {
    await api("PUT", `/api/stats/${encodeURIComponent(inp.closest("tr").dataset.key)}`, { [inp.dataset.f]: inp.value });
    toast("Saved"); pageStats();
  }));
}
