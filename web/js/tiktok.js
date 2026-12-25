"use strict";
/* Low Poly Studio - TikTok page: the drafts in your TikTok inbox, each with its caption to copy (TikTok takes none with a draft). */
async function pageTiktok() {
  drawTiktok((await api("GET", "/api/tiktok/drafts")).drafts);
}
PAGES.tiktok = pageTiktok;

function drawTiktok(all) {
  const waiting = all.filter((d) => !d.done), done = all.filter((d) => d.done);
  const row = (d) => `<div class="panel td-row" data-td="${esc(d.video)}">
    ${d.thumb ? `<img src="${esc(d.thumb)}" alt="" loading="lazy">` : ""}
    <div class="td-main"><b>${esc(d.title)}</b>
      <p class="muted small">Sent ${esc(ago(d.at))}${d.maybe ? " · not sure it arrived, look in TikTok" : ""}</p>
      <textarea rows="4" maxlength="2200" aria-label="Caption" placeholder="No caption yet">${esc(d.caption)}</textarea>
      <div class="btns"><button class="primary" data-tdcopy>📋 Copy caption</button>
        <button data-tdwrite ${d.caption ? "hidden" : ""}>🪄 Write one</button>
        <button data-tddone>${d.done ? "↩ Not posted yet" : "✅ I posted it"}</button></div></div></div>`;
  const list = (key, items) => { const pg = pageSlice(key, items, 10); return pg.items.map(row).join("") + pagerHtml(key, pg, items.length, true); };
  app.innerHTML = `<div class="assets-head"><div><h2>TikTok</h2>
      <p class="muted small">Drafts the studio sent to your TikTok inbox. Copy the caption here, open the draft in TikTok, paste it and post.</p></div></div>
    ${waiting.length ? list("ttwait", waiting) : '<p class="muted">No drafts waiting. Send one from Videos: 📤 Post, then TikTok.</p>'}
    ${done.length ? `<details class="td-done" ${PAGER.ttopen ? "open" : ""}><summary>Posted (${done.length})</summary>${list("ttdone", done)}</details>` : ""}`;
  const redraw = () => drawTiktok(all);
  bindPager("ttwait", redraw); bindPager("ttdone", redraw);
  if ($(".td-done")) $(".td-done").ontoggle = (e) => { PAGER.ttopen = e.target.open; };
  $$("[data-td]").forEach((el) => {
    const d = all.find((x) => x.video === el.dataset.td), text = $("textarea", el);
    const save = async (change) => { await api("POST", "/api/tiktok/drafts", { video: d.video, at: d.at, ...change }); Object.assign(d, change); };
    text.onchange = guard(() => save({ caption: text.value }));
    $("[data-tdcopy]", el).onclick = guard(async () => {
      if (!text.value.trim()) return toast("There's no caption yet - write one first", true);
      await copyText(text.value); toast("Caption copied ✓");
    });
    $("[data-tdwrite]", el).onclick = guard((e) => busy(e.currentTarget, "Writing…", async () => {
      const r = await api("POST", "/api/tiktok/prepare", { video: d.video });
      if (!r.caption) throw new Error(r.caption_error || "Couldn't write a caption");
      if (text.value.trim()) return;                       // (typed meanwhile: yours stays)
      text.value = r.caption; await save({ caption: r.caption });
    }));
    $("[data-tddone]", el).onclick = guard(async () => { await save({ done: !d.done }); redraw(); });
  });
}
