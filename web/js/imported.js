"use strict";
/* Low Poly Studio - Assets -> Imported: model packs. */

/* ------------------------------------------------------------------ IMPORTED real assets (free model packs)
   Added at the end: pipeline/imported.py does the work, web/imported_web.py is the API. */
JOB_ICON.import = "📦";
const IMP_FORMAT = { obj: "OBJ", fbx: "FBX", blend: "BLEND", mdl: "MDL" };
const IMP_STATUS = { ok: ["ok", "ready"], needs_conversion: ["err", "needs conversion"], failed: ["err", "failed"] };


// Imported tab: models grouped by a category made from their own names (not by the zip they came in), with
// search, category chips, a delete button on each card and "Select" mode to delete several at once.
// Deleted models' files move to assets/imported/packs/.trash (nothing is deleted for good).
const IMP = { cat: "all", q: "", select: false, picked: new Set() };

// why a model can't be used, in plain words (the user, 2026-11-28: "why have some failed... should I remove them?")
function impWhy(note) {
  const n = String(note || "");
  if (/ASCII FBX/i.test(n)) return ["Saved as a text (ASCII) FBX - Blender only reads binary FBX",
    "The model itself is fine: 🔧 Convert them turns them into OBJ models the studio can use (colours kept, a few minutes for a few hundred)."];
  if (/could not convert the text FBX|converted, but/i.test(n)) return ["A text FBX that couldn't be converted", "Safe to remove."];
  if (/needs conversion|mdl/i.test(n)) return ["An old game model (MDL) that couldn't be converted", "Remove it - the converter can't read this one."];
  if (/could not be measured/i.test(n)) return ["Blender opened nothing in this file", "Usually an empty or broken file - safe to remove."];
  return [n.split(/[\n:]/)[0].slice(0, 90) || "Blender couldn't open it", "Safe to remove if you don't know the file."];
}

function impModelCard(m) {
  const [cls, label] = IMP_STATUS[m.status] || ["err", m.status];
  const hh = m.real_height || m.height;
  const h = hh ? `↕ ${(+hh).toFixed(hh < 1 ? 2 : 1)} m` : "";
  const on = IMP.picked.has(m.id);
  return `<div class="asset-card ${on ? "pick-on" : ""}" data-imp-card="${esc(m.id)}" title="${esc(m.pack)} · ${esc(m.folder || "")}">
    <div class="asset-thumb checker">${m.preview ? `<img src="${esc(m.preview)}?v=${m.preview_v || 1}" alt="${esc(m.name)}" loading="lazy">`
      : `<div class="asset-noimg"><span>📦</span><small>no picture</small></div>`}
      ${IMP.select ? `<span class="badge-corner" style="background:${on ? "var(--accent)" : "rgba(23,20,31,.85)"};color:${on ? "#1b1524" : "var(--muted)"}">${on ? "✓ picked" : "pick"}</span>` : ""}</div>
    ${IMP.select ? "" : `<div class="asset-actions"><button data-imp-edit="${esc(m.id)}" title="Name, description, category">✏️</button><button data-imp-rm="${esc(m.id)}" title="Delete this model">🗑</button></div>`}
    <div class="asset-info"><div class="asset-name">${esc(m.name)}</div>
      <div class="asset-meta"><span class="chip">${esc(IMP_FORMAT[m.format] || m.format)}</span>${h ? `<span class="chip">${h}</span>` : ""}
        <span class="pill ${cls}" title="${esc(m.note || "")}">${label}</span></div>
      ${m.status !== "ok" ? `<div class="muted small" title="${esc(m.note || "")}">⚠ ${esc(impWhy(m.note)[0])}</div>` : ""}
      ${m.description ? `<div class="muted small" title="was: ${esc(m.original_name || "")}">${esc(m.description)}</div>` : ""}
      <div class="muted small">${esc(m.pack)}</div></div></div>`;
}

const IMP_PAGE = 60;            // model cards per page (production has thousands: all at once made the page lag)
async function assetsImported(box, cached = false) {
  // paging, searching and the category chips reuse the list already loaded (it's a few MB with thousands of models)
  const data = cached && IMP.data ? IMP.data : await api("GET", "/api/imported/all");
  IMP.data = data;
  const models = data.models;
  const cats = {};
  models.forEach((m) => { cats[m.category] = (cats[m.category] || 0) + 1; });
  const catNames = Object.keys(cats).sort((a, b) => cats[b] - cats[a]);
  const failed = models.filter((m) => m.status !== "ok");
  if (IMP.cat === "__failed" && !failed.length) IMP.cat = "all";
  if (IMP.cat !== "all" && IMP.cat !== "__failed" && !cats[IMP.cat]) IMP.cat = "all";
  const q = IMP.q.trim().toLowerCase();
  const shown = models.filter((m) => (IMP.cat === "all" || (IMP.cat === "__failed" ? m.status !== "ok" : m.category === IMP.cat))
    && (!q || `${m.name} ${m.pack} ${m.category}`.toLowerCase().includes(q)));
  for (const id of [...IMP.picked]) if (!models.some((m) => m.id === id)) IMP.picked.delete(id);
  // grouped by category (biggest first), then a page of them; each page shows the headers of what's on it
  const rank = Object.fromEntries(catNames.map((c, i) => [c, i]));
  const ordered = [...shown].sort((a, b) => (rank[a.category] ?? 999) - (rank[b.category] ?? 999));
  const pg = pageSlice("imported", ordered, IMP_PAGE);
  const groups = catNames.filter((c) => pg.items.some((m) => m.category === c));
  // the failed ones, by reason: what it means and what to do
  const why = {};
  failed.forEach((m) => { const w = impWhy(m.note); (why[w[0]] = why[w[0]] || { fix: w[1], n: 0, packs: new Set() }).n++; why[w[0]].packs.add(m.pack); });
  const failedPanel = failed.length ? `<div class="panel" style="margin-top:12px;border-color:#7a5a2a">
      <b>⚠ ${failed.length} model${failed.length === 1 ? "" : "s"} can't be used</b>
      <span class="muted small">- they're never picked for a video, so they do no harm; they just fill the list.</span>
      ${Object.entries(why).map(([w, x]) => `<p class="small" style="margin:8px 0 0"><b>${x.n} ×</b> ${esc(w)} <span class="muted">(${esc([...x.packs].join(", "))})</span><br>
        <span class="muted">${esc(x.fix)}</span></p>`).join("")}
      <div class="btns" style="margin-top:8px">${failed.some((m) => /ASCII FBX/i.test(m.note || "")) ? `<button class="primary" id="imp-convert">🔧 Convert the ${failed.filter((m) => /ASCII FBX/i.test(m.note || "")).length} text FBX models</button>` : ""}
        <button data-imp-cat="__failed">Show them</button>
        <button class="danger" id="imp-rm-failed">🗑 Move all ${failed.length} to the trash</button></div></div>` : "";
  box.innerHTML = `
    <div class="asset-toolbar">
      <p class="muted small" style="margin:0;flex:1">Real models from packs you downloaded, sorted by what they are. When a scene or script needs a prop, the studio checks these <b>first</b> -
        a model named after the thing, or the closest one there is (an ambulance for a mail van). Only when nothing fits does the studio make its own.</p>
    </div>
    <div class="panel">
      <h3 style="margin-top:0">Import a pack</h3>
      <p class="muted small" style="margin-top:0">A .zip with OBJ, FBX, BLEND or MDL models. Folders inside the zip are fine; textures are kept next to their models. Anything else in the zip is ignored.</p>
      <div class="row" style="align-items:end">
        <label style="flex:2">Pack name (optional)<input type="text" id="ip-name" placeholder="defaults to the zip's name"></label>
        <label style="flex:2">License<input type="text" id="ip-lic" value="Free for commercial use"></label>
      </div>
      <div class="btns"><button class="primary" id="ip-go">📦 Choose a .zip and import</button>
        <input type="file" id="ip-file" accept=".zip,application/zip" hidden></div>
      <div class="inline-job" id="ip-job"></div>
    </div>
    ${models.length ? `
    <div class="panel" style="margin-top:12px">
      <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">
        <label class="search" style="flex:1;min-width:180px">🔎<input type="text" id="imp-q" placeholder="Search ${models.length} models" value="${esc(IMP.q)}"></label>
        <button id="imp-cat" title="Let the AI sort models whose names the studio doesn't recognise (also happens on every import)">🏷 Categorize</button>
        <button id="imp-name" title="The picture model looks at each model and gives it a clear name and a description (a generic 'fence' becomes 'Wooden Farm Fence')">✏️ Name &amp; describe</button>
        <button id="imp-dupes" title="Models imported twice, or the same model saved in several formats: keep one">🧹 Remove duplicates</button>
        <button id="imp-sel">${IMP.select ? "Done" : "☑ Select"}</button>
        ${IMP.select ? `<button id="imp-page">Pick this page (${pg.items.length})</button>${shown.length > pg.items.length ? `<button id="imp-all">Pick all ${shown.length} shown</button>` : ""}<button id="imp-none">Clear</button>
          <button class="danger" id="imp-del" ${IMP.picked.size ? "" : "disabled"}>🗑 Delete ${IMP.picked.size || ""} picked</button>` : ""}
      </div>
      <div class="chips-row" style="margin-top:10px">
        <button class="chip-btn ${IMP.cat === "all" ? "on" : ""}" data-imp-cat="all">All · ${models.length}</button>
        ${catNames.map((c) => `<button class="chip-btn ${IMP.cat === c ? "on" : ""}" data-imp-cat="${esc(c)}">${esc(c)} · ${cats[c]}</button>`).join("")}
        ${failed.length ? `<button class="chip-btn ${IMP.cat === "__failed" ? "on" : ""}" data-imp-cat="__failed">⚠ Can't be used · ${failed.length}</button>` : ""}
      </div>
    </div>
    ${failedPanel}
    ${pagerHtml("imported", pg, ordered.length)}
    ${groups.map((c) => `<h3 style="margin:18px 0 8px">${esc(c)} <span class="muted small">${shown.filter((m) => m.category === c).length}</span></h3>
      <div class="asset-grid">${pg.items.filter((m) => m.category === c).map(impModelCard).join("")}</div>`).join("")
      || '<p class="muted" style="margin-top:12px">No models match.</p>'}
    ${pagerHtml("imported", pg, ordered.length, true)}
    <details class="panel" style="margin-top:18px"><summary><b>Packs</b> <span class="muted small">(${data.packs.length} - where the models came from)</span></summary>
      <p class="small" style="margin:8px 0">Models missing from this page although their pack is on disk?
        <button id="imp-rebuild">🛠 Rebuild the list from the pack folders</button>
        <span class="muted">- every model gets its old id back (pictures and videos keep working); sizes are measured again in Blender (a while for thousands).</span></p>
      ${data.packs.map((p) => `<div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin-top:8px">
        <span style="flex:1">${esc(p.name)} <span class="muted small">· ${p.count} models · from ${esc(p.source || "")} · ${ago(p.added)}</span></span>
        <span class="pill ok">${esc(p.license || "")}</span><button class="danger" data-imp-pack="${esc(p.id)}">Remove pack</button></div>`).join("")}
    </details>` : '<p class="muted" style="margin-top:12px">No imported packs yet. Packs on disk but not listed? <button id="imp-rebuild">🛠 Rebuild the list from the pack folders</button></p>'}`;

  const redraw = () => assetsImported(box);
  bindPager("imported", () => assetsImported(box, true), box);
  $("#ip-go").onclick = () => $("#ip-file").click();
  $("#ip-file").onchange = guard(async () => {
    const f = $("#ip-file").files[0];
    if (!f) return;
    const name = $("#ip-name").value.trim(), lic = $("#ip-lic").value.trim();
    toast("Uploading pack…");
    const job = await api("POST", "/api/imported/upload", undefined, { body: f, headers: {
      "X-Filename": encodeURIComponent(f.name), "X-Pack-Name": encodeURIComponent(name), "X-License": encodeURIComponent(lic) } });
    watchJob(job, $("#ip-job"), async (j) => {
      if (j.status !== "done") return toast("Import failed - see the log", true);
      toast("Pack imported ✓");
      await pageAssets("imported");
    });
  });
  if ($("#imp-rebuild")) $("#imp-rebuild").onclick = guard(async () => {
    if (!await uiConfirm("Rebuild the model list from the pack folders? The current list is saved beside it first. Names and categories are kept where any copy of the list still has them; the rest are measured and sorted again.", { title: "Rebuild the list", ok: "🛠 Rebuild" })) return;
    const job = await api("POST", "/api/imported/rebuild", {});
    toast("Rebuilding - the progress is in the jobs panel (top right)");
    watchJob(job, null, (j) => { toast(j.status === "done" ? "List rebuilt ✓" : "Rebuild failed - see the log", j.status !== "done"); redraw(); });
  });
  if (!models.length) return;
  const qBox = $("#imp-q");
  qBox.oninput = () => { IMP.q = qBox.value; PAGER.imported = 1; clearTimeout(IMP.t); IMP.t = setTimeout(async () => {
    await assetsImported(box, true); const nq = $("#imp-q"); nq.focus(); nq.setSelectionRange(nq.value.length, nq.value.length); }, 250); };
  $$("[data-imp-cat]").forEach((b) => b.onclick = () => { IMP.cat = b.dataset.impCat; PAGER.imported = 1; assetsImported(box, true); });
  if ($("#imp-convert")) $("#imp-convert").onclick = guard(async () => {
    const job = await api("POST", "/api/imported/convert", {});
    toast("Converting - the progress is in the jobs panel (top right)");
    watchJob(job, null, (j) => { toast(j.status === "done" ? "Converted ✓ - the models are ready to use" : "Conversion failed - see the log", j.status !== "done"); redraw(); });
  });
  const rmFailed = $("#imp-rm-failed");
  if (rmFailed) rmFailed.onclick = guard(async () => {
    if (!await uiConfirm(`Move the ${failed.length} models that can't be used to the trash? Their files go to assets/imported/packs/.trash (nothing is deleted for good).`)) return;
    const r = await api("POST", "/api/imported/delete", { ids: failed.map((m) => m.id) });
    toast(`Moved ${r.deleted ?? failed.length} to the trash ✓`);
    IMP.cat = "all";
    redraw();
  });
  $("#imp-cat").onclick = guard(async () => {
    const job = await api("POST", "/api/imported/categorize", {});
    toast("Sorting models into categories…");
    watchJob(job, $("#ip-job"), async (j) => {
      if (j.status !== "done") return toast("Sorting failed - see the log (is Ollama running?)", true);
      toast("Categories updated ✓");
      await pageAssets("imported");
    });
  });
  $("#imp-name").onclick = guard(async () => {
    const todo = models.filter((m) => m.status === "ok" && !m.description).length;
    if (!(await uiConfirm(`Name and describe ${todo} model${todo === 1 ? "" : "s"} from their pictures? It runs in the background, a few seconds per model (${Math.max(1, Math.round(todo * 4 / 60))} min or so). Their file names are kept as "original name".`,
      { title: "Name & describe", ok: "Start" }))) return;
    const job = await api("POST", "/api/imported/describe", {});
    watchJob(job, $("#ip-job"), async (j) => {
      if (j.status !== "done") return toast("Naming stopped - see the log (is Ollama running?)", true);
      toast("Models named ✓");
      await pageAssets("imported");
    });
  });
  $("#imp-dupes").onclick = guard(async () => {
    const d = await api("GET", "/api/imported/duplicates");
    if (!d.extra) return toast("No duplicates found ✓");
    const ex = d.examples.slice(0, 4).map((g) => `${g[0].name} (${g.length}×)`).join(", ");
    if (!(await uiConfirm(`${d.extra} duplicate cop${d.extra === 1 ? "y" : "ies"} of ${d.groups} model${d.groups === 1 ? "" : "s"} - e.g. ${ex}. Keep one of each (OBJ when the same model came in several formats) and move the others to the trash folder?`,
      { title: "Remove duplicates", ok: `Remove ${d.extra}`, danger: true }))) return;
    const r = await api("POST", "/api/imported/dedupe", {});
    toast(`${r.removed} duplicate${r.removed === 1 ? "" : "s"} removed`);
    await pageAssets("imported");
  });
  $("#imp-sel").onclick = () => { IMP.select = !IMP.select; if (!IMP.select) IMP.picked.clear(); assetsImported(box, true); };
  if (IMP.select) {
    $("#imp-page").onclick = () => { pg.items.forEach((m) => IMP.picked.add(m.id)); assetsImported(box, true); };
    if ($("#imp-all")) $("#imp-all").onclick = () => { shown.forEach((m) => IMP.picked.add(m.id)); assetsImported(box, true); };
    $("#imp-none").onclick = () => { IMP.picked.clear(); assetsImported(box, true); };
    $("#imp-del").onclick = guard(async () => {
      const n = IMP.picked.size;
      if (!n || !(await uiConfirm(`Delete ${n} model${n > 1 ? "s" : ""}? Their files move to the imported trash folder - nothing is deleted for good.`,
        { title: "Delete models", ok: `Delete ${n}`, danger: true }))) return;
      const r = await api("POST", "/api/imported/delete", { ids: [...IMP.picked] });
      IMP.picked.clear(); IMP.select = false;
      toast(`${r.deleted} model${r.deleted === 1 ? "" : "s"} deleted`);
      await pageAssets("imported");
    });
    $$("[data-imp-card]").forEach((c) => c.onclick = () => {
      const id = c.dataset.impCard;
      if (IMP.picked.has(id)) IMP.picked.delete(id); else IMP.picked.add(id);
      assetsImported(box, true);
    });
  }
  // your own name, description and category (they win over the file name, the picture model and the AI)
  const editImp = async (m) => {
    const cats = [...new Set(models.map((x) => x.category).filter(Boolean))].sort();
    const v = await openModal({ title: `✏️ ${m.name}`, wide: true,
      body: `<div class="prop-edit"><div class="prop-big checker">${m.preview ? `<img src="${esc(m.preview)}?v=${m.preview_v || 1}" alt="">` : ""}</div>
        <div class="prop-form">
          <label class="modal-field">Name <span class="muted">(what scenes and scripts find it by)</span><input type="text" data-ie="name" value="${esc(m.name)}"></label>
          <label class="modal-field">Description<textarea rows="3" data-ie="description">${esc(m.description || "")}</textarea></label>
          <label class="modal-field">Category <span class="muted">(pick or type a new one; empty = automatic)</span>
            <input type="text" data-ie="category" list="imp-cats" value="${esc(m.category || "")}"><datalist id="imp-cats">${cats.map((c) => `<option value="${esc(c)}">`).join("")}</datalist></label>
          <p class="muted small">File: ${esc(m.original_name || m.name)} · ${esc(m.pack)}</p></div></div>`,
      buttons: [{ label: "Cancel", value: null }, { label: "💾 Save", primary: true, onClick: (mm) =>
        Object.fromEntries($$("[data-ie]", mm).map((x) => [x.dataset.ie, x.value.trim()])) }] });
    if (!v) return;
    if (!v.name) return toast("A model needs a name", true);
    await api("PUT", `/api/imported/model/${encodeURIComponent(m.id)}`, v);
    toast(`Saved ${v.name}`);
    await pageAssets("imported");
  };
  $$("[data-imp-edit]").forEach((b) => b.onclick = guard(async (e) => { e.stopPropagation(); await editImp(models.find((x) => x.id === b.dataset.impEdit)); }));
  if (!IMP.select) $$("[data-imp-card]").forEach((c) => c.onclick = guard(async (e) => {
    if (!e.target.closest("button")) await editImp(models.find((x) => x.id === c.dataset.impCard));
  }));
  $$("[data-imp-rm]").forEach((b) => b.onclick = guard(async (e) => {
    e.stopPropagation();
    const m = models.find((x) => x.id === b.dataset.impRm);
    if (!(await uiConfirm(`Delete "${m.name}"? Its files move to the imported trash folder - nothing is deleted for good.`,
      { title: "Delete model", ok: "Delete", danger: true }))) return;
    await api("DELETE", `/api/imported/model/${encodeURIComponent(m.id)}`);
    toast(`"${m.name}" deleted`);
    await pageAssets("imported");
  }));
  $$("[data-imp-pack]").forEach((b) => b.onclick = guard(async () => {
    const p = data.packs.find((x) => x.id === b.dataset.impPack);
    if (!(await uiConfirm(`Remove the whole "${p.name}" pack (${p.count} models)? Its files move to the pack trash folder - nothing is deleted for good.`,
      { title: "Remove pack", ok: "Remove", danger: true }))) return;
    await api("DELETE", `/api/imported/pack/${p.id}`);
    toast("Pack removed");
    await pageAssets("imported");
  }));
}
