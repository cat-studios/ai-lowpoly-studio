"use strict";
/* Low Poly Studio - Assets -> Imported: model packs. */

/* ------------------------------------------------------------------ IMPORTED real assets (free model packs)
   Added at the end: pipeline/imported.py does the work, web/imported_web.py is the API. */
JOB_ICON.import = "📦";
const IMP_FORMAT = { obj: "OBJ", fbx: "FBX", blend: "BLEND", mdl: "MDL" };

// Imported tab: search, one kind at a time (a fixed list you sort them into; new ones are Unknown, shown first), and Select to
// move or delete several at once. Deleted models' files move to assets/imported/packs/.trash.
const IMP = { cat: "all", select: false, picked: new Set() };

// why a model can't be used, in plain words (the user, 2026-11-28: "why have some failed... should I remove them?")
function impWhy(note) {
  const n = String(note || "");
  if (/ASCII FBX/i.test(n)) return ["Saved as a text FBX, which Blender doesn't read",
    "The model itself is fine: converting makes it one the studio can use."];
  if (/could not convert the text FBX|converted, but/i.test(n)) return ["A text FBX that couldn't be converted", "Safe to remove."];
  if (/needs conversion|mdl/i.test(n)) return ["An old game model (MDL) that couldn't be converted", "Safe to remove: the converter can't read it."];
  if (/could not be measured/i.test(n)) return ["Blender opened nothing in this file", "Usually an empty or broken file. Safe to remove."];
  return [n.split(/[\n:]/)[0].slice(0, 90) || "Blender couldn't open it", "Safe to remove if you don't know the file."];
}

const IMP_PAGE = 60;            // model cards per page (production has thousands: all at once made the page lag)
async function assetsImported(box, cached = false) {
  // coming back from a popup reuses the list already loaded (it's a few MB with thousands of models)
  const data = cached && IMP.data ? IMP.data : await api("GET", "/api/imported/all");
  IMP.data = data;
  if (!box.isConnected) return;
  const models = data.models, cats = {};
  models.forEach((m) => { cats[m.category] = (cats[m.category] || 0) + 1; });
  const catNames = Object.keys(cats).sort((a, b) => (b === "Unknown") - (a === "Unknown") || cats[b] - cats[a]);
  const rank = Object.fromEntries(catNames.map((c, i) => [c, i])), failed = models.filter((m) => m.status !== "ok");
  if (IMP.cat !== "all" && !(IMP.cat === "__failed" ? failed.length : cats[IMP.cat])) IMP.cat = "all";
  for (const id of [...IMP.picked]) if (!models.some((m) => m.id === id)) IMP.picked.delete(id);
  const again = () => (box.isConnected ? assetsImported(box) : undefined);      // (not when its page was left)
  box.innerHTML = `${asSearch("imported models", `<select id="imp-cat" aria-label="Kind of thing"><option value="all">Every kind</option>${catNames.map((c) => `<option value="${esc(c)}" ${c === IMP.cat ? "selected" : ""}>${esc(c)} (${cats[c]})</option>`).join("")}${failed.length ? `<option value="__failed" ${IMP.cat === "__failed" ? "selected" : ""}>Can't be used (${failed.length})</option>` : ""}</select>
      ${models.length ? `<button id="imp-sel" aria-pressed="${IMP.select}">${IMP.select ? "Done" : "Select"}</button>` : ""}`)}
    ${howHtml("<p>Models from packs you downloaded. When a line or a place needs a thing, these are looked at first: one named after it, or the closest there is (an ambulance for a mail van).</p><p>New ones are <b>Unknown</b> until you sort them: Select, tap them, then move them to a kind. Unknown and Building parts are only used when you pick them yourself.</p>")}
    <div id="as-list"></div><div id="imp-bar"></div>`;
  let shown = [];
  const draw = () => {
    shown = models.filter((m) => (IMP.cat === "all" || (IMP.cat === "__failed" ? m.status !== "ok" : m.category === IMP.cat)) && asHas(`${m.name} ${m.pack} ${m.category}`))
      .sort((a, b) => (rank[a.category] ?? 999) - (rank[b.category] ?? 999));                 // Unknown first, then the biggest kinds
    asGrid("imported", shown, models.length, (m) => {
      const on = IMP.picked.has(m.id), note = m.status !== "ok" ? impWhy(m.note)[0] : IMP.cat === "all" ? m.category : "";
      return asCard(m.id, m.name, m.preview && `${m.preview}?v=${m.preview_v || 1}`, note, IMP.select && on ? "Picked" : "").replace('class="asset-card"', `class="asset-card ${on ? "pick-on" : ""}"${IMP.select ? ` aria-pressed="${on}"` : ""}`);
    }, "No imported models yet.</p><p><button data-asnew>Import a pack</button>", (el) => asCards(el, (id) => {
      if (!IMP.select) return editImp(models.find((m) => m.id === id), data, again);
      IMP.picked[IMP.picked.has(id) ? "delete" : "add"](id);
      draw();
      $(`[data-card="${CSS.escape(id)}"]`)?.focus({ preventScroll: true });
    }), { size: IMP_PAGE });
    bar();
  };
  // Select: what is picked, and what to do with it
  const bar = () => {
    const at = $("#imp-bar"), n = IMP.picked.size;
    if (!IMP.select) { at.innerHTML = ""; return; }
    const onPage = pageSlice("imported", shown, IMP_PAGE).items;
    at.innerHTML = `<div class="s-savebar imp-bar"><span class="s-state">${n ? `${n} picked` : "Tap the models to pick"}</span>
      <button id="imp-page">This page</button>${shown.length > onPage.length ? `<button id="imp-all">All ${shown.length}</button>` : ""}${n ? '<button id="imp-none">None</button>' : ""}
      <select id="imp-move" aria-label="Move the picked models to" ${n ? "" : "disabled"}><option value="">Move to…</option>${data.categories.map((c) => `<option>${esc(c)}</option>`).join("")}</select>
      <button class="danger" id="imp-del" ${n ? "" : "disabled"}>🗑 Delete</button></div>`;
    $("#imp-page").onclick = () => { pageSlice("imported", shown, IMP_PAGE).items.forEach((m) => IMP.picked.add(m.id)); draw(); };      // (the page shown now: turning it doesn't draw this bar again)
    if ($("#imp-all")) $("#imp-all").onclick = () => { shown.forEach((m) => IMP.picked.add(m.id)); draw(); };
    if ($("#imp-none")) $("#imp-none").onclick = () => { IMP.picked.clear(); draw(); };
    $("#imp-move").onchange = guard(async (e) => {
      const category = e.target.value;
      if (!category) return;
      if (!(await uiConfirm(`You can sort them again any time.`, { title: `Move ${n} model${n > 1 ? "s" : ""} to ${category}?`, ok: "Move" }))) { e.target.value = ""; return; }      // (always asked: an arrow key changes the list too)
      const r = await api("POST", "/api/imported/category", { ids: [...IMP.picked], category });
      IMP.picked.clear();
      toast(`${r.moved} model${r.moved === 1 ? "" : "s"} moved to ${category}`);
      await again();                            // still picking, in the same kind: on to the next ones
    });
    $("#imp-del").onclick = guard(async () => {
      if (!(await uiConfirm("They go to the trash.", { title: `Delete ${n} model${n > 1 ? "s" : ""}?`, ok: "🗑 Delete", danger: true }))) return;
      const r = await api("POST", "/api/imported/delete", { ids: [...IMP.picked] });
      IMP.picked.clear(); IMP.select = false;
      toast(`${r.deleted} model${r.deleted === 1 ? "" : "s"} deleted`);
      await pageAssets("imported");
    });
  };
  const restart = () => { delete PAGER.imported; draw(); };
  $("#as-q").oninput = (e) => { AS_Q = e.target.value; clearTimeout(IMP.t); IMP.t = setTimeout(() => box.isConnected && restart(), 150); };
  $("#imp-cat").onchange = (e) => { IMP.cat = e.target.value; restart(); };
  if ($("#imp-sel")) $("#imp-sel").onclick = () => { IMP.select = !IMP.select; if (!IMP.select) IMP.picked.clear(); assetsImported(box, true); };
  draw();
  const impJob = async (start, done, bad) => watchJob(await start, $("#as-job"), (j) => { if (j.status === "done") toast(done); else jobFailed(j, bad); again(); });
  asDo([
    failed.length > 0 && [`${failed.length} model${failed.length === 1 ? "" : "s"} can't be used`, () => impFailed(failed, impJob, () => { IMP.cat = "__failed"; delete PAGER.imported; assetsImported(box, true); }), { note: "Why, and what to do" }],
    data.packs.length > 0 && ["Packs", () => impPacks(data)],
    models.length > 0 && ["Remove duplicates", impDuplicates, { note: "The same model twice: one stays" }],
    ["Find models that are missing here", async () => {
      if (!await uiConfirm("The list is made again from the pack folders on this PC. Names and kinds are kept where they are known; the rest are Unknown until you sort them. It takes a while with thousands of models. The list as it is now is saved first.", { title: "Make the list again?", ok: "Make it again" })) return;
      return impJob(api("POST", "/api/imported/rebuild", {}), "The list is made again", "The list couldn't be made again");
    }, { note: "When a pack is on this PC but not in the list" }],
  ], ["Import a pack", impUpload]);
}

function impUpload() {
  return openModal({ title: "Import a pack", body: `<p>Pick a .zip with OBJ, FBX, BLEND or MDL models. Folders in it are fine.</p>
      <details class="how"><summary>More</summary><div><label class="modal-field">Name<input type="text" id="ip-name" placeholder="Empty = the zip's name"></label>
        <label class="modal-field">Licence<input type="text" id="ip-lic" value="Free for commercial use"></label></div></details>`,
    buttons: [{ label: "Cancel", value: null }, { label: "Choose a .zip", primary: true, closes: false, onClick: (m, close) => {
      pickFile(".zip,application/zip", async (f) => {
        const name = $("#ip-name", m).value.trim(), lic = $("#ip-lic", m).value.trim();
        toast("Uploading the pack…");
        const job = await api("POST", "/api/imported/upload", undefined, { body: f, headers: { "X-Filename": encodeURIComponent(f.name), "X-Pack-Name": encodeURIComponent(name), "X-License": encodeURIComponent(lic) } });
        close(null);
        watchJob(job, $("#as-job"), async (j) => {
          if (j.status !== "done") return jobFailed(j, "The pack couldn't be imported");
          toast("The pack is in");
          if (assetsOpen("imported")) await pageAssets();
        });
      });
      return false;
    } }] });
}

// the ones that can't be used, by reason: what it means and what to do
function impFailed(failed, impJob, show) {
  const why = {}, text = failed.filter((m) => /ASCII FBX/i.test(m.note || "")).length;
  failed.forEach((m) => { const w = impWhy(m.note); (why[w[0]] ||= { fix: w[1], n: 0, packs: new Set() }).n++; why[w[0]].packs.add(m.pack); });
  return wordMenu(`${failed.length} can't be used`, [
    text > 0 && [`Convert the ${text} text FBX model${text === 1 ? "" : "s"}`, () => impJob(api("POST", "/api/imported/convert", {}), "The models are ready to use", "The models couldn't be converted"), { note: "Colours are kept, a few minutes for a few hundred" }],
    ["Show them", show],
    [`Move all ${failed.length} to the trash`, async () => {
      if (!await uiConfirm(`They are never picked for a video, so they do no harm either.`, { title: `Move ${failed.length} models to the trash?`, ok: "🗑 Move them", danger: true })) return;
      const r = await api("POST", "/api/imported/delete", { ids: failed.map((m) => m.id) });
      toast(`${r.deleted ?? failed.length} moved to the trash`);
      IMP.cat = "all";
      await pageAssets("imported");
    }, { danger: true }],
  ], Object.entries(why).map(([w, x]) => `<p><b>${x.n} ×</b> ${esc(w)} <span class="muted">(${esc([...x.packs].join(", "))})</span><br><span class="muted">${esc(x.fix)}</span></p>`).join(""));
}

function impPacks(data) {
  return openModal({ title: "Packs", wide: true, changed: false, body: data.packs.map((p) => `<div class="cl-row"><span>${esc(p.name)}<br><span class="muted small">${p.count} models from ${esc(p.source || "a zip")}, ${ago(p.added)}. ${esc(p.license || "")}</span></span><button class="danger" data-imp-pack="${esc(p.id)}">🗑 Remove</button></div>`).join(""),
    buttons: [{ label: "Close", value: null }],
    onOpen: (m, close) => $$("[data-imp-pack]", m).forEach((b) => b.onclick = guard(async () => {
      const p = data.packs.find((x) => x.id === b.dataset.impPack);
      if (!(await uiConfirm(`All its ${p.count} models go to the trash.`, { title: `Remove ${p.name}?`, ok: "🗑 Remove", danger: true }))) return;
      await api("DELETE", `/api/imported/pack/${p.id}`);
      toast(`${p.name} is in the trash`);
      close(null);
      await pageAssets("imported");
    })) });
}

async function impDuplicates() {
  const d = await api("GET", "/api/imported/duplicates");
  if (!d.extra) return toast("There are no duplicates");
  const ex = d.examples.slice(0, 4).map((g) => `${g[0].name} (${g.length}×)`).join(", ");
  if (!(await uiConfirm(`${d.groups} model${d.groups === 1 ? " is" : "s are"} here more than once, like ${ex}. One of each stays (OBJ when it came in several formats), the others go to the trash.`,
    { title: `Remove ${d.extra} duplicate${d.extra === 1 ? "" : "s"}?`, ok: "🗑 Remove", danger: true }))) return;
  const r = await api("POST", "/api/imported/dedupe", {});
  toast(`${r.removed} duplicate${r.removed === 1 ? "" : "s"} removed`);
  await pageAssets("imported");
}

// one model: your own name, description and kind; what it is; delete
function editImp(m, data, again) {
  const h = m.real_height || m.height;
  return openModal({ title: m.name, wide: true,
    body: `<div class="prop-edit"><div class="prop-big checker">${m.preview ? `<img src="${esc(m.preview)}?v=${m.preview_v || 1}" alt="">` : '<div class="asset-noimg"><small>No picture</small></div>'}</div>
      <div class="prop-form">
        ${m.status !== "ok" ? `<p class="warn">It can't be used: ${esc(impWhy(m.note)[0])}.</p><p class="muted small">${esc(impWhy(m.note)[1])}</p>` : ""}
        <label class="modal-field">Name <span class="muted">(what scripts find it by)</span><input type="text" data-ie="name" value="${esc(m.name)}"></label>
        <label class="modal-field">Description<textarea rows="3" data-ie="description">${esc(m.description || "")}</textarea></label>
        <label class="modal-field">Kind<select data-ie="category">${data.categories.map((c) => `<option ${c === m.category ? "selected" : ""}>${esc(c)}</option>`).join("")}</select></label>
        <p class="muted small">${h ? `${(+h).toFixed(h < 1 ? 2 : 1)} m tall. ` : ""}From ${esc(m.pack)}, the ${esc(IMP_FORMAT[m.format] || m.format)} file ${esc(m.original_name || m.name)}</p></div></div>`,
    buttons: [{ label: "🗑 Delete", danger: true, left: true, onClick: async () => {
      if (!(await uiConfirm("It goes to the trash.", { title: `Delete ${m.name}?`, ok: "🗑 Delete", danger: true }))) return false;
      await api("DELETE", `/api/imported/model/${encodeURIComponent(m.id)}`);
      toast(`${m.name} is in the trash`);
      await pageAssets("imported");
    } }, { label: "Cancel", value: null }, { label: "💾 Save", primary: true, onClick: async (mm) => {
      const v = Object.fromEntries($$("[data-ie]", mm).map((x) => [x.dataset.ie, x.value.trim()]));
      if (!v.name) { toast("A model needs a name", true); return false; }
      if (v.category === m.category) delete v.category;      // a rename can't undo a sorting done since the page loaded
      await api("PUT", `/api/imported/model/${encodeURIComponent(m.id)}`, v);
      toast(`Saved ${v.name}`);
      await again();
    } }] });
}
