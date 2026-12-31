"use strict";
/* Low Poly Studio - the Closet (Characters → Closet): try outfits on, pick the one for videos, sort, delete and put back.
   Every picture comes from the studio's closet folder: a base model is never shown without clothes. */

/* ------------------------------------------------------------------ shared with characters.js */
const CHAR_PAGES = [["#characters", "Characters"], ["#characters/closet", "Closet"], ["#characters/room", "Her room and cat"]];
const charTabs = () => `<div class="tabs cl-tabs">${CHAR_PAGES.map(([at, name]) => `<a class="tab ${location.hash === at ? "on" : ""}" href="${at}" ${location.hash === at ? 'aria-current="page"' : ""}>${name}</a>`).join("")}</div>`;
let CHAR_SEL = null;                 // the character both tabs show
const faceHtml = (c) => (c.face ? `<img class="cl-face" src="${esc(c.face)}" alt="">` : `<span class="cl-face">${esc((c.name || "?")[0].toUpperCase())}</span>`);
const whoHtml = (chars, main) => `<div class="cl-who">${[...chars].sort((a, b) => (b.id === main) - (a.id === main)).map((c) => `<button type="button" data-who="${esc(c.id)}" aria-pressed="${c.id === CHAR_SEL}">${faceHtml(c)}<span>${esc(c.name)}</span>${c.id === main ? '<span class="muted small">main</span>' : ""}</button>`).join("")}</div>`;
// what stands there instead of a picture
const standIn = (c) => (c.fitting ? "Fitting the clothes…" : c.base ? "Base model, needs an outfit" : c.has_model === false ? "No model yet" : "No picture yet");
const stageHtml = (c, pic, alt) => `<div class="cl-stage">${pic ? `<img src="${esc(pic)}" alt="${esc(alt)}">` : `<p>${standIn(c)}</p>`}</div>`;
// a new drawing of the page keeps the keyboard where it was
function keepFocus(draw) {
  const at = document.activeElement?.closest?.("[data-focus]")?.dataset.focus;
  draw();
  if (at) $(`[data-focus="${CSS.escape(at)}"]`)?.focus({ preventScroll: true });
}
// a base nobody has seen dressed yet: the one thing to press first (Characters and Closet)
const dressHtml = (c, attr) => (c.fitting ? '<button type="button" class="primary cl-wide" disabled>Fitting…</button><p class="muted">The picture appears here by itself.</p>'
  : `<button type="button" class="primary cl-wide" ${attr}>Dress them</button><p class="muted">Fits their outfit on ${esc(c.name)} and takes pictures. It takes a few minutes.</p>`);
const FITS = new Set();              // fitting jobs this page follows already
function followFit(job, redraw) {
  if (FITS.has(job.id)) return;
  FITS.add(job.id);
  const over = () => { FITS.delete(job.id); redraw(); };
  watchJob(job, null, (j) => {
    if (j.status !== "done" && !j.gone) toast(j.stopped ? "Stopped. Nothing changed." : j.last || "That didn't work. The job panel says why.", true);
    else if (j.status === "done") toast(`${job.title}: ready`);
    over();
  });
}

/* ------------------------------------------------------------------ the page */
const CL = { d: null, on: null, view: "front", group: "", word: "", all: false, pick: null };      // on = the outfit being tried, pick = the ones ticked to delete
const closetOpen = () => location.hash === "#characters/closet";

async function pageCloset() {
  const d = await api("GET", "/api/closet");
  if (!closetOpen()) return;
  CL.d = d;
  if (!d.characters.some((c) => c.id === CHAR_SEL)) CHAR_SEL = (d.characters.find((c) => c.id === META.settings.active_character) || d.characters[0])?.id;
  app.innerHTML = `${charTabs()}<div id="closet"></div>`;
  if (!d.ok) { $("#closet").innerHTML = '<p class="muted">The closet isn\'t there yet.</p>'; return; }
  if (!d.characters.length) { $("#closet").innerHTML = '<p class="muted">Make a character first.</p>'; return; }
  drawCloset();
}
const redrawCloset = () => (closetOpen() ? pageCloset() : undefined);

const clWho = () => CL.d.characters.find((c) => c.id === CHAR_SEL);
const clOutfit = (id) => CL.d.outfits.find((o) => o.id === id);
// what the shelf holds: by default only what this character has tried on
const clShelf = () => CL.d.outfits.filter((o) => (CL.all || o.tried[CHAR_SEL]) && (!CL.group || o.group === CL.group));
function clWords(shelf) {
  const n = {};
  for (const o of shelf) for (const w of o.words) n[w] = (n[w] || 0) + 1;
  return Object.keys(n).sort((a, b) => n[b] - n[a] || a.localeCompare(b)).slice(0, 12);
}

function drawCloset() {
  const c = clWho(), shelf = clShelf(), words = clWords(shelf);
  if (CL.word && !words.includes(CL.word)) CL.word = "";
  if (!clOutfit(CL.on)?.tried[CHAR_SEL]) CL.on = c.outfit;                 // they start in what they wear
  const cards = CL.word ? shelf.filter((o) => o.words.includes(CL.word)) : shelf;
  const seg = (on, key, name) => `<button type="button" class="seg-btn ${on ? "on" : ""}" ${key} data-focus="${esc(key)}" aria-pressed="${on}">${esc(name)}</button>`;
  keepFocus(() => {
    $("#closet").innerHTML = `<div class="cl-cols"><div class="cl-left">${whoHtml(CL.d.characters, META.settings.active_character)}${clStand(c)}</div>
      <div><div class="cl-bar">
          <div class="cl-chips">${seg(!CL.group, 'data-group=""', "All")}${seg(CL.group === "women", 'data-group="women"', "Women")}${seg(CL.group === "men", 'data-group="men"', "Men")}</div>
          <label class="switch sm"><input type="checkbox" id="cl-all" data-focus="all" ${CL.all ? "checked" : ""}><span class="sw"></span><span>Show all</span></label>
          <button type="button" id="cl-pick" data-focus="pick" aria-pressed="${!!CL.pick}">${CL.pick ? "Cancel" : "Select"}</button>
          <button type="button" id="cl-trash" data-focus="trash">🗑 Trash</button></div>
        ${words.length ? `<div class="cl-chips cl-words">${seg(!CL.word, 'data-word=""', "Any kind")}${words.map((w) => seg(CL.word === w, `data-word="${esc(w)}"`, w[0].toUpperCase() + w.slice(1))).join("")}</div>` : ""}
        <div class="cl-grid">${cards.map((o) => clCard(o, c)).join("")}</div>
        ${cards.length ? "" : `<p class="muted">${CL.d.outfits.length ? CL.group || CL.word ? "Nothing like that here. Turn on Show all to see the rest." : c.base && c.outfit && !c.picture ? `Nothing has been fitted on ${esc(c.name)} yet. Press Dress them to start, or turn on Show all to pick something else.` : `Nothing tried on ${esc(c.name)} yet. Turn on Show all to see the rest.` : "The closet is empty."}</p>`}
        ${CL.pick ? `<div class="s-savebar cl-del"><span class="s-state">${CL.pick.size ? `${CL.pick.size} selected` : "Tap the outfits to delete"}</span><button type="button" id="cl-del" class="danger" ${CL.pick.size ? "" : "disabled"}>🗑 Delete</button></div>` : ""}
      </div></div>`;
  });
  bindCloset(c);
  CL.d.fitting.forEach((f) => followFit(f, redrawCloset));
}

// the character on the stand, and the one button that counts
function clStand(c) {
  if (c.base === null) return `${stageHtml(c, null)}<p class="muted">I can't tell whether this model wears clothes. <a href="#characters">Say it on the Characters tab</a>.</p>`;
  if (!c.base) return `${stageHtml(c, c.picture, c.name)}<p class="muted">${esc(c.name)}'s clothes are part of their model. To dress them from the closet, <a href="#characters">give them a base model</a>.</p>`;
  const o = clOutfit(CL.on), pics = o?.tried[c.id];
  if (!pics) {
    const wears = clOutfit(c.outfit);
    return `${stageHtml({ ...c, fitting: wears && clFitting(wears, c) }, null)}${wears ? dressHtml({ ...c, fitting: clFitting(wears, c) }, `data-fit="${esc(wears.id)}" data-focus="dress"`) : ""}`;
  }
  const views = [["front", "Front"], ["back", "Back"], ["close", "Close"]].filter(([v]) => pics[v]);
  const view = pics[CL.view] ? CL.view : views[0][0], worn = o.id === c.outfit;
  return `${stageHtml(c, pics[view], `${c.name} in ${o.name}, ${view}`)}
    <div class="cl-chips cl-turn" role="group" aria-label="Turn around">${views.map(([v, name]) => `<button type="button" class="seg-btn ${v === view ? "on" : ""}" data-view="${v}" data-focus="view-${v}" aria-pressed="${v === view}">${name}</button>`).join("")}</div>
    <div class="cl-now"><div><span class="muted small">${worn ? "Wearing" : "Trying on"}</span><b>${esc(o.name)}</b></div><button type="button" id="cl-edit" data-focus="edit">✏ Edit</button></div>
    ${worn ? `<p class="cl-worn">✓ ${esc(c.name)} wears this in videos</p>` : '<button type="button" class="primary cl-wide" id="cl-wear" data-focus="wear">Wear this in videos</button>'}`;
}
const clFitting = (o, c) => CL.d.fitting.some((f) => f.outfit === o.id && f.character === c.id);
const fitBtn = (o, c, cls = "") => (clFitting(o, c) ? `<button type="button" class="${cls}" disabled>Fitting…</button>`
  : `<button type="button" class="${cls}" data-fit="${esc(o.id)}" data-focus="fit-${esc(o.id)}">Fit it</button>`);

function clCard(o, c) {
  const mine = o.tried[c.id], others = CL.d.characters.filter((x) => o.tried[x.id]);
  const pics = mine || o.tried[others[0]?.id] || {}, pic = pics.close || pics.front, ticked = CL.pick?.has(o.id);
  const img = pic ? `<img src="${esc(pic)}" alt="" loading="lazy">` : '<span class="cl-none">No picture yet</span>';
  const note = CL.pick ? (ticked ? "selected" : "") : o.id === c.outfit ? "in videos" : o.id === CL.on ? "trying on" : "";
  const text = `<span class="cl-name"><b>${esc(o.name)}</b>${note ? `<small>${note}</small>` : ""}</span>`;
  const on = CL.pick ? ticked : mine && o.id === CL.on;
  if (mine || CL.pick) return `<button type="button" class="cl-card ${on ? "on" : ""}" data-on="${esc(o.id)}" data-focus="on-${esc(o.id)}" aria-pressed="${!!on}">${img}${text}</button>`;
  return `<div class="cl-card cl-new">${img}${text}<div class="cl-fit">${c.base ? `<span class="muted small">Not tried on ${esc(c.name)} yet</span>` : ""}
    ${others.length ? `<span class="cl-fits" title="Fits ${esc(others.map((x) => x.name).join(", "))}">${others.slice(0, 3).map(faceHtml).join("")}</span>` : ""}
    ${c.base ? fitBtn(o, c) : ""}</div></div>`;
}

function bindCloset(c) {
  const box = $("#closet"), again = (more) => { Object.assign(CL, more); drawCloset(); };
  $$("[data-who]", box).forEach((b) => b.onclick = () => { CHAR_SEL = b.dataset.who; again({ on: null, view: "front" }); });
  $$("[data-group]", box).forEach((b) => b.onclick = () => again({ group: b.dataset.group }));
  $$("[data-word]", box).forEach((b) => b.onclick = () => again({ word: b.dataset.word }));
  $$("[data-view]", box).forEach((b) => b.onclick = () => again({ view: b.dataset.view }));
  $("#cl-all").onchange = (e) => again({ all: e.target.checked });
  $("#cl-pick").onclick = () => again({ pick: CL.pick ? null : new Set() });
  $("#cl-trash").onclick = guard(openClosetTrash);
  $$("[data-on]", box).forEach((b) => b.onclick = () => {
    if (CL.pick) { CL.pick[CL.pick.has(b.dataset.on) ? "delete" : "add"](b.dataset.on); return drawCloset(); }
    again({ on: b.dataset.on });
    const stage = $(".cl-stage");                          // on a phone the stand is above the shelf: show it
    if (stage && stage.getBoundingClientRect().bottom < 200) window.scrollTo({ top: stage.getBoundingClientRect().top + scrollY - $(".top").offsetHeight - 12, behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth" });
  });
  $$("[data-fit]", box).forEach((b) => b.onclick = guard(async () => {
    b.disabled = true;
    const job = await api("POST", "/api/closet/fit", { outfit: b.dataset.fit, character: c.id }).catch((e) => { b.disabled = false; throw e; });
    toast("Fitting it. The picture appears here when it's ready.");
    updateQueue();
    CL.d.fitting.push({ id: job.id, title: job.title, status: job.status, outfit: b.dataset.fit, character: c.id });
    if (closetOpen()) drawCloset();
  }));
  if ($("#cl-wear")) $("#cl-wear").onclick = guard(async () => {
    const o = clOutfit(CL.on);
    await api("POST", "/api/closet/wear", { character: c.id, outfit: o.id });
    toast(`${c.name} wears ${o.name} in new videos`);
    await redrawCloset();
  });
  if ($("#cl-edit")) $("#cl-edit").onclick = () => editOutfit(clOutfit(CL.on));
  if ($("#cl-del")) $("#cl-del").onclick = guard(deleteOutfits);
}

function editOutfit(o) {
  return openModal({ title: "Edit outfit", body: `<label class="modal-field">Name<input type="text" data-n maxlength="60" value="${esc(o.name)}"></label>
      <label class="modal-field">Words, with commas between<input type="text" data-w value="${esc(o.words.join(", "))}" placeholder="rain, cosy, party"></label>
      <p class="muted small">When it fits: the weather, the place, the mood. The studio picks clothes for a video by them.</p>
      <label class="modal-field">For<select data-g>${options(["women", "men"], o.group, { women: "Women", men: "Men" })}</select></label>`,
    buttons: [{ label: "Cancel", value: null }, { label: "💾 Save", primary: true, onClick: async (m) => {
      await api("PUT", `/api/closet/${encodeURIComponent(o.id)}`, { name: $("[data-n]", m).value, words: $("[data-w]", m).value.split(","), group: $("[data-g]", m).value });
      toast("Saved");
      redrawCloset();
    } }] });
}

const clList = (names) => (names.length > 3 ? `${names.slice(0, 3).join(", ")} and ${names.length - 3} more` : names.join(", "));
async function deleteOutfits() {
  const picked = [...CL.pick].map(clOutfit).filter(Boolean);
  const worn = picked.flatMap((o) => o.worn_by.map((id) => CL.d.characters.find((c) => c.id === id)).map((c) => (c.chosen === o.id
    ? `${c.name} wears ${o.name} now and goes back to their default outfit.` : `${o.name} is ${c.name}'s default outfit, so it stays.`)));
  const videos = [...new Set(picked.flatMap((o) => o.videos))];
  const text = [`${clList(picked.map((o) => o.name))} ${picked.length > 1 ? "go" : "goes"} to the closet's trash. You can put ${picked.length > 1 ? "them" : "it"} back from there.`, ...worn,
    videos.length ? `Used in ${clList(videos)}. Finished videos stay as they are.` : ""].filter(Boolean).join("\n\n");
  if (!(await uiConfirm(text, { title: picked.length > 1 ? `Delete ${picked.length} outfits?` : "Delete this outfit?", ok: "🗑 Delete", danger: true }))) return;
  const r = await api("POST", "/api/closet/delete", { ids: picked.map((o) => o.id) });
  CL.pick = null;
  toast([r.deleted.length ? `${r.deleted.length} moved to the trash.` : "", ...r.kept.map((k) => `${clOutfit(k.id).name} stays: ${k.why}`)].filter(Boolean).join(" "), !!r.kept.length);
  await redrawCloset();
}

async function openClosetTrash() {
  const list = await api("GET", "/api/closet/trash");
  let back = false;
  const rows = () => list.map((o) => `<div class="cl-row"><span><b>${esc(o.name || o.id)}</b> <span class="muted small">${/^\d{8}-\d{6}$/.test(o.when) ? esc(stampText(o.when)) : ""}</span></span><button type="button" data-back="${esc(o.id)}">↩ Put back</button></div>`).join("") || '<p class="muted">The trash is empty.</p>';
  await openModal({ title: "The closet's trash", body: `<div data-list>${rows()}</div>`, buttons: [{ label: "Close", value: null }], onOpen: (m) => {
    const box = $("[data-list]", m);
    box.onclick = guard(async (e) => {
      const b = e.target.closest("[data-back]");
      if (!b) return;
      b.disabled = true;
      try { await api("POST", "/api/closet/restore", { outfit: b.dataset.back }); } catch (x) { b.disabled = false; throw x; }
      const o = list.splice(list.findIndex((x) => x.id === b.dataset.back), 1)[0];
      back = true;
      box.innerHTML = rows();
      toast(`${o.name || o.id} is back in the closet`);
    });
  } });
  if (back) redrawCloset();
}
