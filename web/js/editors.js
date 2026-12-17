"use strict";
/* Low Poly Studio - Editing pieces shared by the Create page and the video editor: actor / model pickers. */

const langName = (code) => (META.catalog.languages || {})[code || "en"] || code || "English";
// every translated line next to its English; your fixes are saved in the episode (ep.translations) and used at render
async function checkTranslation(ep, btn, onSaved) {
  const lang = ep.language || META.settings.language || "en";
  if (lang === "en") throw new Error("The video is in English - pick another language first");
  if (!ep.shots?.length) throw new Error("Direct the shots first");
  const r = await busy(btn, "🌐 Translating…", () => api("POST", "/api/translate", { episode: ep, language: lang }));
  const saved = await openModal({ title: `🌐 ${langName(lang)} - check the translation`, wide: true,
    body: `<p class="muted small" style="margin-top:0">The AI translated these. Fix anything that's wrong - what you save here is exactly what's said and shown.</p>
      ${r.lines.map((l, i) => `<label class="modal-field"><span class="muted small">${esc(l.en)}</span>
        <textarea rows="2" data-tr="${i}">${esc(l.out)}</textarea></label>`).join("")}`,
    buttons: [{ label: "Cancel", value: null },
      { label: "💾 Save translation", primary: true, onClick: (m) => Object.fromEntries(r.lines.map((l, i) => [l.en, $(`[data-tr="${i}"]`, m).value.trim() || l.out])) }] });
  if (!saved) return;
  ep.translations = { ...(ep.translations || {}), [lang]: saved };
  onSaved && onSaved();
  toast("Translation saved with this video");
}

// who can say a shot's line: the video's character, its co-stars and the people in its cast
const mainId = (ep) => (typeof ep.character === "string" && ep.character) || META.settings.active_character;
function speakersOf(ep) {
  const people = Object.entries(ep.cast || {}).filter(([, c]) => c && c.type !== "thing").map(([k]) => k);
  return [mainId(ep), ...(ep.co_stars || []), ...people.filter((p) => !(ep.co_stars || []).includes(p))];
}
// pick one of your actors (a speaking person on the "who appears" cards): resolves to its id, or null
async function pickActor(current = "") {
  const acts = (await api("GET", "/api/actors")).actors.filter((a) => !a.builtin);
  if (!acts.length) { toast("No actors yet - add some on Assets → Actors", true); return null; }
  let picked = current || null;
  return openModal({
    title: "🧍 Who plays them?",
    body: `<div class="asset-grid" style="grid-template-columns:repeat(auto-fill,minmax(110px,1fr))">${acts.map((a) => `<div class="asset-card ${a.id === picked ? "pick-on" : ""}" tabindex="0" data-pa="${esc(a.id)}">
      <div class="asset-thumb checker">${a.picture ? `<img src="${esc(a.picture)}" alt="" loading="lazy">` : `<div class="asset-noimg"><span>🧍</span></div>`}</div>
      <div class="asset-info"><div class="asset-name">${esc(a.name)}${a.regular ? " ⭐" : ""}</div><div class="muted small">${esc(a.role || "")}</div></div></div>`).join("")}</div>`,
    buttons: [{ label: "Cancel", value: null }, { label: "Use them", primary: true, onClick: () => picked || (toast("Tap an actor first", true), false) }],
    onOpen: (m) => $$("[data-pa]", m).forEach((c) => c.onclick = () => { picked = c.dataset.pa; $$("[data-pa]", m).forEach((x) => x.classList.toggle("pick-on", x === c)); }),
  });
}

// pick one of the imported models (the "who appears" cards): resolves to its id, or null
async function pickImportedModel(startCat = "", query = "") {
  const all = (await api("GET", "/api/actors")).models.imported;
  const counts = {};
  all.forEach((x) => { counts[x.category] = (counts[x.category] || 0) + 1; });
  const cats = Object.keys(counts).sort((a, b) => counts[b] - counts[a]);
  let cat = counts[startCat] ? startCat : "", shown = 120, picked = null;
  // the name as a first search only when it finds something ("mailman" found nothing and hid the People list)
  const words = String(query).toLowerCase().split(/\s+/).filter((w) => w.length > 2);
  if (!all.some((x) => words.some((w) => `${x.name} ${x.category}`.toLowerCase().includes(w)))) query = "";
  return openModal({
    title: "📦 Pick one of your models", wide: true,
    body: `<input type="text" id="pm-q" placeholder="Search all ${all.length} models…" value="${esc(query)}" style="margin-bottom:8px">
      <div class="chips-row" style="flex-wrap:wrap;margin-bottom:8px"><button class="chip-btn" data-pmcat="">All <span class="seg-n">${all.length}</span></button>${cats.map((c) =>
        `<button class="chip-btn" data-pmcat="${esc(c)}">${esc(c)} <span class="seg-n">${counts[c]}</span></button>`).join("")}</div>
      <div class="asset-grid" id="pm-grid" style="grid-template-columns:repeat(auto-fill,minmax(110px,1fr));max-height:50vh;overflow:auto"></div>
      <div class="muted small" id="pm-more" style="margin-top:6px"></div>`,
    buttons: [{ label: "Cancel", value: null }, { label: "Use it", primary: true, onClick: () => picked || (toast("Tap a model first", true), false) }],
    onOpen: (m) => {
      const draw = () => {
        const q = $("#pm-q", m).value.trim().toLowerCase();
        $$("[data-pmcat]", m).forEach((b) => b.classList.toggle("on", !q && b.dataset.pmcat === cat));
        let list = all.filter((x) => q ? `${x.name} ${x.pack} ${x.category}`.toLowerCase().includes(q) : (!cat || x.category === cat));
        if (q && !list.length) list = all.filter((x) => q.split(/\s+/).some((w) => w.length > 2 && x.name.toLowerCase().includes(w)));
        $("#pm-grid", m).innerHTML = list.slice(0, shown).map((x) => `<div class="asset-card ${x.id === picked ? "pick-on" : ""}" tabindex="0" data-pm="${esc(x.id)}">
          <div class="asset-thumb checker">${x.preview ? `<img src="${esc(x.preview)}" alt="" loading="lazy">` : `<div class="asset-noimg"><span>📦</span></div>`}</div>
          <div class="asset-info"><div class="asset-name">${esc(x.name)}</div><div class="muted small">${esc(x.pack)}</div></div></div>`).join("")
          || '<div class="empty"><p>No models match.</p></div>';
        $("#pm-more", m).innerHTML = list.length > shown ? `Showing ${shown} of ${list.length} <button class="small-btn" id="pm-show">Show more</button>` : `${list.length} model${list.length === 1 ? "" : "s"}`;
        if ($("#pm-show", m)) $("#pm-show", m).onclick = () => { shown += 120; draw(); };
        $$("[data-pm]", m).forEach((c) => c.onclick = () => { picked = c.dataset.pm; $$("[data-pm]", m).forEach((x) => x.classList.toggle("pick-on", x === c)); });
      };
      $$("[data-pmcat]", m).forEach((b) => b.onclick = () => { cat = b.dataset.pmcat; shown = 120; $("#pm-q", m).value = ""; draw(); });
      $("#pm-q", m).oninput = () => { shown = 120; draw(); };
      draw();
    },
  });
}
