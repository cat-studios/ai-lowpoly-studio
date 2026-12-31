"use strict";
/* Low Poly Studio - TikTok page: the drafts in your TikTok inbox, each with its caption to copy (TikTok takes none with a draft). */
async function pageTiktok() {
  const d = await api("GET", "/api/tiktok/drafts");
  if (pageOpen("tiktok")) drawTiktok(d.drafts);
}
PAGES.tiktok = pageTiktok;
let TD_ALL = null;             // the list last drawn
let TD_MOVED = 0;              // when the rows last moved up: a double tap must not tick the next draft

function drawTiktok(all) {
  TD_ALL = all;
  const waiting = all.filter((d) => !d.done), done = all.filter((d) => d.done);
  const row = (d) => `<div class="panel td-row" data-td="${esc(d.video)}">
    ${d.thumb ? `<img src="${esc(d.thumb)}" alt="" loading="lazy">` : ""}
    <div class="td-main"><b>${esc(d.title)}</b>
      <p class="muted small">Sent ${esc(ago(d.at))}${d.maybe ? " · still sending, or not sure it arrived" : ""}</p>
      <textarea rows="4" maxlength="2200" aria-label="Caption" placeholder="No caption yet">${esc(d.caption)}</textarea>
      <div class="btns"><button data-tdcopy>📋 Copy caption</button>
        <button data-tdwrite ${d.caption.trim() ? "hidden" : ""}>🪄 Write one</button>
        <button data-tddone>${d.done ? "↩ Not posted yet" : "✅ I posted it"}</button></div></div></div>`;
  const list = (key, items) => { const pg = pageSlice(key, items, 10); return pg.items.map(row).join("") + pagerHtml(key, pg, items.length, true); };
  app.innerHTML = `<div class="assets-head"><div><h2>TikTok drafts</h2>
      <p class="muted small">Drafts the studio sent to your TikTok inbox. Copy the caption here, open the draft in TikTok, paste it and post.</p></div></div>
    ${waiting.length ? list("ttwait", waiting) : '<div class="panel"><p>No drafts are waiting. Pick a video, press Post and tick TikTok.</p><a class="btn" href="#videos">🎬 Pick a video</a></div>'}
    ${done.length ? `<details class="td-done" ${PAGER.ttopen ? "open" : ""}><summary>Posted (${done.length})</summary>${list("ttdone", done)}</details>` : ""}`;
  const redraw = () => drawTiktok(all);
  bindPager("ttwait", redraw); bindPager("ttdone", redraw);
  if ($(".td-done")) $(".td-done").ontoggle = (e) => { PAGER.ttopen = e.target.open; };
  $$("[data-td]").forEach((el) => {
    const d = all.find((x) => x.video === el.dataset.td), text = $("textarea", el);
    const save = async (change) => { await api("POST", "/api/tiktok/drafts", { video: d.video, at: d.at, ...change }); Object.assign(d, change); };
    // lavender = the next step: write one, copy it, then say that it's posted
    const next = () => {
      const step = d.done ? "" : !text.value.trim() ? "write" : d.copied === text.value ? "done" : "copy";
      for (const b of ["write", "copy", "done"]) $(`[data-td${b}]`, el).classList.toggle("primary", b === step);
      $("[data-tdwrite]", el).hidden = !!text.value.trim();
    };
    next();
    text.oninput = () => { d.caption = text.value; next(); };      // (a redraw keeps it)
    text.onchange = guard(() => save({ caption: text.value }));
    $("[data-tdcopy]", el).onclick = guard(async () => {
      if (!text.value.trim()) return toast("There's no caption yet. Write one first", true);
      await copyText(text.value); d.copied = text.value; next(); toast("Copied. Paste it in TikTok");
    });
    $("[data-tdwrite]", el).onclick = guard((e) => busy(e.currentTarget, "Writing…", async () => {
      const r = await api("POST", "/api/tiktok/prepare", { video: d.video });
      if (!r.caption) throw new Error(r.caption_error || "Couldn't write a caption");
      if (all !== TD_ALL || d.caption.trim()) return;      // (typed meanwhile, or the page opened anew: yours stays)
      await save({ caption: r.caption });
      if (text.isConnected) { text.value = r.caption; next(); } else if (pageOpen("tiktok")) redraw();
    }));
    $("[data-tddone]", el).onclick = guard(async () => {
      if (Date.now() - TD_MOVED < 600) return;
      TD_MOVED = Date.now();
      await save({ caption: text.value, done: !d.done });
      TD_MOVED = Date.now();
      if (pageOpen("tiktok")) redraw();
    });
  });
}
