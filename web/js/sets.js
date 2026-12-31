"use strict";
/* Low Poly Studio - Sets page: list, make a set (idea, picture, map, pattern), edit, build again, layout editor, 3D view, her room. */

/* ------------------------------------------------------------------ SETS */
// the theme picker: the options, then every theme (built-in and generated)
const themeOptions = (t, cur) => [...t.options, ...t.themes.map((x) => ({ id: x.id, name: x.name }))]
  .map((o) => `<option value="${esc(o.id)}" ${o.id === cur ? "selected" : ""}>${esc(o.name)}</option>`).join("");

const SETS_PAGE = 36;            // set cards per page
// ready places (hand-built, picked first), sets the studio made, game maps (also picked first), pattern worlds
const SET_TABS = [["ready", "Ready places"], ["made", "Made"], ["map", "Game maps"], ["pattern", "Patterns"]];
let SETS_TAB = localStorage.getItem("lp_settab") || "ready";
let SETS_CACHE = null;           // the list already loaded: turning a page doesn't fetch it again

// A popup with a list of things to do, each said in words. items: [label, run, {note, danger}]; false ones are left out.
// `run` starts when the popup is closed (it may open one of its own).
function wordMenu(title, items, head = "") {
  const list = items.filter(Boolean);
  return openModal({ title, changed: false, body: `${head}<div class="word-menu">${list.map(([label, , o = {}], i) => `<button type="button" data-word="${i}" class="${o.danger ? "danger" : ""}">${esc(label)}${o.note ? `<small>${esc(o.note)}</small>` : ""}</button>`).join("")}</div>`,
    buttons: [{ label: "Close", value: null }],
    onOpen: (m, close) => $$("[data-word]", m).forEach((b) => b.onclick = () => close(list[+b.dataset.word][1])) })
    .then((run) => (typeof run === "function" ? guard(run)() : undefined));
}
const howHtml = (html) => `<details class="how"><summary>How this works</summary><div>${html}</div></details>`;

const SETS_HOW = {
  ready: "<p>Places built by hand for the tall picture, the same every time. When a video needs a place, a ready place or a game map that fits is used first; a new set is only made when none fits.</p><p>Changing one saves your own copy, the original stays. Removing one only hides it.</p>",
  made: "<p>Sets the studio made from an idea or a picture. A video that needs a place nobody has gets one by itself.</p>",
  map: "<p>A spot of a Garry's Mod or Source map as a set to walk around in. Every surface gets one flat colour; the map's own pictures are never copied. Only use maps you made yourself, or that may be reused.</p>",
  pattern: "<p>A dreamy void: floor and sky move in a pattern that changes every few lines, or where a script says <code>[pattern: rings]</code>. No things in it, the pattern is the place.</p>",
};
const SETS_NONE = { made: "No made sets yet.", map: "No game maps yet.", pattern: "No patterns yet.", ready: "Every ready place is hidden. More → Show hidden places brings them back." };

async function pageSets(cached = false) {
  const allSets = cached && SETS_CACHE ? SETS_CACHE : await api("GET", "/api/sets");
  SETS_CACHE = allSets;
  if (!pageOpen("sets")) return;
  // a map's spots side by side (where its newest one is), each card saying which spot of how many
  const byMap = {}, spotOf = {}, counts = {};
  allSets.forEach((s) => { if (s.map) (byMap[s.map] ||= []).push(s); counts[s.kind || "made"] = (counts[s.kind || "made"] || 0) + 1; });
  if (!SET_TABS.some(([k]) => k === SETS_TAB)) SETS_TAB = "ready";
  const tab = SETS_TAB, sets = [], seen = new Set();
  for (const s of allSets.filter((x) => (x.kind || "made") === tab)) {
    if (!s.map) { sets.push(s); continue; }
    if (seen.has(s.map)) continue;
    seen.add(s.map);
    byMap[s.map].forEach((x, k) => { spotOf[x.id] = [k + 1, byMap[s.map].length]; sets.push(x); });
  }
  const pg = pageSlice("sets", sets, SETS_PAGE);
  const line = (s) => [esc(WHERE[s.where] || s.where), LIGHT[s.light]?.toLowerCase()].filter(Boolean).join(", ")
    + (s.map ? `<br>${esc(s.map.replace(/\.bsp$/i, ""))}${spotOf[s.id][1] > 1 ? `, spot ${spotOf[s.id][0]} of ${spotOf[s.id][1]}` : ""}` : s.edited ? "<br>Your copy" : "");
  const job = $("#g-job");                                  // a job's line stays where it is when the page is drawn again
  app.innerHTML = `
    <div class="lib-head"><h2 class="page-title">Sets</h2><button class="ghost" id="set-more">More</button><button class="primary" id="set-make">Make a set</button></div>
    <div class="lib-bar"><div class="seg" role="tablist" aria-label="Kinds of set">${SET_TABS.map(([k, label]) => `<button role="tab" aria-selected="${k === tab}" class="seg-btn ${k === tab ? "on" : ""}" data-settab="${k}">${label}<span class="seg-n">${counts[k] || 0}</span></button>`).join("")}</div></div>
    ${howHtml(SETS_HOW[tab])}<div id="g-job" class="inline-job"></div>
    ${pagerHtml("sets", pg, sets.length)}
    <div class="setgrid">${pg.items.map((s) => `<div class="setcard">
        ${s.preview ? `<img src="${esc(s.preview)}" alt="" loading="lazy" decoding="async">` : `<div class="noimg">No picture yet</div>`}
        <div class="title">${esc(s.name)}</div><div class="muted small">${line(s)}</div>
        <div class="btns"><button data-use="${esc(s.id)}">Use</button><button data-smore="${esc(s.id)}" aria-label="More about ${esc(s.name)}">More</button></div></div>`).join("")}</div>
    ${sets.length ? "" : `<div class="empty"><p>${SETS_NONE[tab]}</p>${tab === "ready" ? "" : '<button class="primary" id="set-make2">Make one</button>'}</div>`}
    ${pagerHtml("sets", pg, sets.length, true)}`;
  if (job) $("#g-job").replaceWith(job);
  bindPager("sets", () => pageSets(true));
  $$("[data-settab]").forEach((b) => b.onclick = () => { SETS_TAB = b.dataset.settab; localStorage.setItem("lp_settab", SETS_TAB); delete PAGER.sets; pageSets(true); });
  $("#set-make").onclick = () => makeSet();
  if ($("#set-make2")) $("#set-make2").onclick = () => makeSet({ map: "map", pattern: "pattern" }[tab]);
  $("#set-more").onclick = () => setsMore(counts.made || 0);
  $$("[data-use]").forEach((b) => b.onclick = () => { CS.preset = { set: b.dataset.use, start: "front" }; location.hash = "#create/~talk"; });
  $$("[data-smore]").forEach((b) => b.onclick = () => setMore(sets.find((s) => s.id === b.dataset.smore)));
}

// a job of this page: one line under the tabs, also after the popup that started it is closed
const setJob = (job, done, failed) => watchJob(job, $("#g-job"), guard(async (j) => {
  if (j.status !== "done") return jobFailed(j, failed);
  await refreshMeta();
  toast(done);
  redrawOpen("sets");
}));

// everything else for one set
function setMore(s) {
  const about = [s.ready ? (s.edited ? "Your copy of a ready place" : "Ready place") : "", s.style && !s.ready ? (META.catalog.set_styles || {})[s.style] : "", s.props ? `${s.props} things in it` : "",
    s.textures.length ? "with drawn pictures" : "", s.marks.length ? `Spots to walk to: ${s.marks.join(", ")}` : ""].filter(Boolean);
  return wordMenu(s.name, [
    !s.builtin && ["Name, light and sound", () => editSet(s)],
    !s.builtin && !s.map && ["Move the things in it", () => openLayoutEditor(s.id)],
    !s.builtin && ["Look around in 3D", () => openThreeD(s)],
    ["New picture", async () => setJob(await api("POST", `/api/sets/${s.id}/preview`), "New picture ready", "The picture couldn't be made")],
    s.map && !s.builtin && ["Move to another spot of the map", () => openMapRegion({ set: s.id })],
    s.map && !s.builtin && ["Another set from this map", () => openMapRegion({ from_set: s.id })],
    !s.builtin && !s.map && !s.ready && ["Build it again", async () => openRegenerate(s, await api("GET", "/api/themes")), { note: "With another idea, light or size" }],
    [s.ready || s.builtin ? "Hide this place" : "Delete", () => removeSet(s), { danger: true }],
  ], about.length ? `<p class="muted small">${esc(about.join(". "))}.</p>` : "");
}
async function removeSet(s) {
  const hide = s.ready || s.builtin;
  if (!(await uiConfirm(hide ? `It isn't used in new videos then. More → Show hidden places brings it back${s.edited ? " as it came with the studio: your own changes to it go to the trash" : ""}.` : "It goes to the trash. Videos made in it can't be rendered again without it.",
    { title: hide ? `Hide ${s.name}?` : `Delete ${s.name}?`, ok: hide ? "Hide it" : "🗑 Delete", danger: true }))) return;
  await api("DELETE", `/api/sets/${s.id}`);
  toast(hide ? `${s.name} is hidden` : `${s.name} is in the trash`);
  await refreshMeta();
  redrawOpen("sets");
}

// everything else for the page
function setsMore(made) {
  return wordMenu("More", [
    ["Show hidden places", async () => { await api("POST", "/api/sets/unhide"); await refreshMeta(); toast("Every ready place is back"); redrawOpen("sets"); }],
    ["Her room and its souvenirs", openHome],
    ["Places your videos wanted", openMissed, { note: "What no ready place fitted: worth making" }],
    ["Things made for sets", openMadeThings],
    ["Three sets to start with", async () => setJob(await api("POST", "/api/sets/starter", {}), "3 sets ready", "The sets couldn't be made")],
    made > 0 && [`Move all ${made} made sets to the trash`, async () => {
      if (!(await uiConfirm(`Ready places, game maps, patterns and her room stay. Videos made in a removed set can't be rendered again.`, { title: `Move all ${made} made sets to the trash?`, ok: "🗑 Move them", danger: true }))) return;
      const r = await api("POST", "/api/sets/trash_made", {});
      toast(`${r.moved} sets moved to the trash`);
      await refreshMeta();
      redrawOpen("sets");
    }, { danger: true }],
  ]);
}

// the things the AI made for earlier sets; new sets use them again
async function openMadeThings() {
  const props = await api("GET", "/api/props");
  return openModal({ title: "Things made for sets", changed: false, body: `<p class="muted small">Made for a set that needed them, and used again by new ones. Tap ✕ to throw one away; sets that use it keep their copy.</p>
      <div class="chips" data-things>${props.map((p) => `<span class="chip" title="${esc(p.looks)}">${esc(p.kind.replace(/_/g, " "))}<button class="chip-x" data-pdel="${esc(p.kind)}" aria-label="Throw away ${esc(p.kind.replace(/_/g, " "))}">✕</button></span>`).join("") || '<p class="muted">None yet.</p>'}</div>`,
    buttons: [{ label: "Close", value: null }],
    onOpen: (m) => $$("[data-pdel]", m).forEach((b) => b.onclick = guard(async () => {
      if (!(await uiConfirm("It goes to the trash.", { title: `Throw away ${b.dataset.pdel.replace(/_/g, " ")}?`, ok: "🗑 Delete", danger: true }))) return;
      await api("DELETE", `/api/props/${b.dataset.pdel}`);
      b.closest(".chip").remove();
    })) });
}

/* ---- Make a set: one question first, then only what that way needs */
const MAKE_SET = { idea: ["From an idea", "Say what the place is"], picture: ["From a picture", "The same kind of place, colours and things"],
  map: ["From a game map", "Pick a spot of a .bsp map"], pattern: ["A moving pattern", "Swirls, rings or stripes all around"] };
async function makeSet(way) {
  if (!way) return wordMenu("Make a set", Object.entries(MAKE_SET).map(([k, [label, note]]) => [label, () => makeSet(k), { note }]));
  if (way === "map") return pickFile(".bsp", async (f) => {
    toast("Uploading the map…");
    openMapRegion(await api("POST", "/api/sets/from-map", undefined, { body: f, headers: { "X-Filename": encodeURIComponent(f.name) } }));
  });
  if (way === "picture") return makeFromPicture();
  if (way === "pattern") return makePattern();
  return makeFromIdea();
}
function pickFile(accept, run, several = false) {      // run(the first file, all of them)
  const input = document.createElement("input");
  input.type = "file"; input.accept = accept; input.multiple = several;
  input.onchange = guard(async () => { if (input.files[0]) await run(input.files[0], [...input.files]); });
  input.click();
}
async function makeFromIdea() {
  const themes = await api("GET", "/api/themes"), sets = META.settings.sets;
  return openModal({ title: "Make a set from an idea", body: `
      <label class="modal-field">What is the place?<input type="text" id="g-idea" autofocus placeholder="e.g. haunted bakery, cat café on the moon"></label>
      <p class="muted small">Empty = a surprise. It takes a few minutes.</p>
      <details class="how"><summary>More</summary><div>
        <div class="row"><label>Where<select id="g-where">${options(Object.keys(WHERE), "", WHERE)}</select></label>
          <label>Time<select id="g-light">${options(Object.keys(LIGHT), "", LIGHT)}</select></label></div>
        <label class="modal-field">Name<input type="text" id="g-name" placeholder="Empty = one that fits"></label>
        <label class="modal-field">How it's built<select id="g-style">${options(Object.keys(META.catalog.set_styles || {}), sets.style || "base", META.catalog.set_styles || {})}</select></label>
        <div class="row"><label>Theme<select id="g-theme">${themeOptions(themes, "auto")}</select></label>
          <label>Who invents it<select id="g-ai">${options(["auto", "off"], sets.use_ollama ? "auto" : "off", { auto: "The AI", off: "Nobody, all by chance" })}</select></label></div>
        <label class="modal-field">Drawn floors, walls and pictures<select id="g-comfy">${options(["required", "auto", "off"], META.settings.comfy.mode, { required: "Always (stops when ComfyUI is off)", auto: "Only posters, signs and windows", off: "None, flat colours" })}</select></label>
        <p class="muted small">ComfyUI: <span id="g-comfy-st">checking…</span></p></div></details>`,
    buttons: [{ label: "Cancel", value: null }, { label: "Make it", primary: true, onClick: async (m) => {
      const v = (id) => $(`#${id}`, m).value;
      const job = await api("POST", "/api/sets/generate", { idea: v("g-idea"), ai: v("g-ai"), where: v("g-where"), light: v("g-light"), name: v("g-name"), comfy: v("g-comfy"), theme: v("g-theme"), style: v("g-style") });
      setJob(job, "New set ready, under Made", "The set couldn't be made");
    } }],
    onOpen: (m) => api("GET", "/api/comfy/status").then((cs) => {
      $("#g-comfy-st", m).innerHTML = cs.ok ? `<span class="ok">connected</span> ${esc((cs.checkpoints || []).join(", "))}` : `<span class="err">off</span> ${esc(cs.error || "")}`;
    }).catch(() => {}) });
}
function makeFromPicture() {
  return openModal({ title: "Make a set from a picture", body: `
      <p class="muted small">The set follows the picture in broad strokes: the same kind of place, its colours and light, and the things in it.</p>
      <label class="modal-field">Anything else? (optional)<input type="text" id="sp-idea" placeholder="e.g. make it night, add a fountain"></label>`,
    buttons: [{ label: "Cancel", value: null }, { label: "Choose a picture", primary: true, closes: false, onClick: (m, close) => {
      pickFile("image/png,image/jpeg,image/webp", async (f) => {
        const idea = $("#sp-idea", m).value.trim();
        toast("Uploading the picture…");
        const job = await api("POST", "/api/sets/from-image", undefined, { body: f, headers: { "X-Filename": encodeURIComponent(f.name), "X-Idea": encodeURIComponent(idea) } });
        close(null);
        setJob(job, "New set ready, under Made", "The set couldn't be made from this picture");
      });
      return false;
    } }] });
}
function makePattern() {
  return openModal({ title: "Make a pattern", body: `
      <div class="row"><label>Pattern<select id="op-kind">${options(["swirl", "rings", "stripes", "checker", "zebra"], "swirl", { swirl: "Marble swirls", rings: "Rippling rings", stripes: "Wavy stripes", checker: "Warped checkerboard", zebra: "Zebra lines" })}</select></label>
        <label>Colours<select id="op-pal">${options(["mono", "candy", "toxic", "sunset", "ice", "lilac", "neon"], "mono", { mono: "Black & white", candy: "Candy pink", toxic: "Toxic green", sunset: "Sunset", ice: "Ice blue", lilac: "Lilac", neon: "Neon rainbow" })}</select></label></div>
      <details class="how"><summary>More</summary><div><div class="row">
        <label>Shape<select id="op-shape">${options(["dome", "tunnel"], "dome", { dome: "Open, floor and sky", tunnel: "A round tunnel" })}</select></label>
        <label>Changes<select id="op-every">${options(["2", "4", "6", "0"], "4", { 2: "Every 2 lines", 4: "Every 4 lines", 6: "Every 6 lines", 0: "Never" })}</select></label></div>
        <label class="modal-field">Name<input type="text" id="op-name" placeholder="e.g. Marble Dream"></label></div></details>`,
    buttons: [{ label: "Cancel", value: null }, { label: "Make it", primary: true, onClick: async (m) => {
      const v = (id) => $(`#${id}`, m).value;
      const job = await api("POST", "/api/sets/pattern", { kind: v("op-kind"), palette: v("op-pal"), shape: v("op-shape"), change_every: +v("op-every"), name: v("op-name").trim() });
      setJob(job, "New pattern ready, under Patterns", "The pattern couldn't be made");
    } }] });
}

// ✏️ a set's details (the user, 2026-11-28): its name, the description the AI reads when it picks a set for a title
// or writes a script there, its light and its background sound. What stands in it: the layout editor, or build it again.
function editSet(s) {
  if (!s) return;
  const loops = Object.keys(META.sfx || {}).filter((k) => META.sfx[k].kind !== "oneshot");
  return openModal({ title: s.name, body: `
    <label class="modal-field">Name<input type="text" data-f="name" maxlength="60" value="${esc(s.name)}"></label>
    <label class="modal-field">Description <span class="muted">(what the place is: the AI picks it for a video by this)</span>
      <textarea rows="4" data-f="description" maxlength="400">${esc(s.description || "")}</textarea></label>
    <div class="row">
      <label class="modal-field">Light<select data-f="light">${options(["day", "sunset", "night"], s.light, { day: "☀ Day", sunset: "🌅 Sunset", night: "🌙 Night" })}</select></label>
      <label class="modal-field">Background sound<select data-f="ambience"><option value="" ${s.ambience ? "" : "selected"}>none</option>
        ${loops.map((k) => `<option value="${esc(k)}" ${k === s.ambience ? "selected" : ""}>${esc(META.sfx[k].label || k)}</option>`).join("")}</select></label>
    </div>
    <p class="muted small">Videos that use this set keep working. A new light shows after More → New picture. In scripts: <code>[@ ${esc(s.id)}]</code></p>`,
    buttons: [{ label: "Cancel", value: null },
      { label: "💾 Save", primary: true, onClick: async (m) => {
        const v = (k) => $(`[data-f=${k}]`, m).value;
        if (!v("name").trim()) { toast("Give it a name", true); return false; }
        await api("PUT", `/api/sets/${encodeURIComponent(s.id)}`, { name: v("name"), description: v("description"), light: v("light"), ambience: v("ambience") });
        toast("Saved ✓");
        await refreshMeta();
        pageSets();
      } }] });
}

// the places videos asked for that no ready place / map fits (pipeline/missed_places.py), most asked first
function openMissed() {
  return openModal({ title: "Places your videos wanted", wide: true, changed: false, body: `<p class="muted small">Each time a video needs a place that no ready place or map fits, it's counted here. The top of the list is worth making next.</p>
      <div id="missed-list" class="muted small">Loading…</div>`, buttons: [{ label: "Close", value: null }], onOpen: () => guard(drawMissed)() });
}
async function drawMissed() {
  const box = $("#missed-list");
  const r = await api("GET", "/api/sets/missed");
  if (!box.isConnected) return;
  if (!r.places.length) { box.innerHTML = "Nothing yet - every place your videos asked for had a ready place."; return; }
  const ago = (t) => { const d = Math.round((Date.now() / 1000 - t) / 86400); return d < 1 ? "today" : d === 1 ? "yesterday" : `${d} days ago`; };
  box.innerHTML = `<table class="st-table"><tr><th>Place</th><th>Asked</th><th>Last</th><th></th></tr>${r.places.map((p) => `
    <tr><td><b>${esc(p.place)}</b>${p.examples.length > 1 ? `<div class="muted small">${esc(p.examples.filter((x) => x !== p.place).slice(-3).join(" · "))}</div>` : ""}</td>
      <td>${p.count}×</td><td class="muted small">${ago(p.last || p.first)}</td>
      <td style="white-space:nowrap"><button data-mmake="${esc(p.place)}" title="Make a new set for this place now">Make it</button>
        <button data-mhide="${esc(p.key)}" title="Not worth a place: take it off this list">Hide</button></td></tr>`).join("")}</table>`;
  $$("[data-mhide]", box).forEach((b) => b.onclick = guard(async () => { await api("POST", "/api/sets/missed/hide", { key: b.dataset.mhide }); drawMissed(); }));
  $$("[data-mmake]", box).forEach((b) => b.onclick = guard(async () => {
    const job = await api("POST", "/api/sets/generate", { idea: b.dataset.mmake, ai: "auto", where: "any", light: "", name: "", comfy: META.settings.comfy.mode, theme: "auto", style: (META.settings.sets || {}).style || "base" });
    toast(`Making a set for “${b.dataset.mmake}”`);
    setJob(job, "New set ready, under Made", "The set couldn't be made");
  }));
}

// 🏠 her room (pipeline/home.py): a hand-built ready place ("My Room") - see / remove the souvenirs it keeps from the videos
async function openHome() {
  const h = await api("GET", "/api/home");
  const souv = h.souvenirs.length
    ? `<div class="chips">${h.souvenirs.slice().reverse().map((s) => `<span class="chip" title="From: ${esc(s.from || "")}">${esc(s.kind.replace(/_/g, " "))}<button class="chip-x" data-souv="${esc(s.kind)}" title="Take it out of her room">✕</button></span>`).join("")}</div>`
    : '<p class="muted">No souvenirs yet - they arrive with your next videos.</p>';
  openModal({
    title: "Her room", changed: false,
    body: `<p class="muted small">A script that says “my room” or “at home” goes there. After every video she keeps one thing from it, ${10} at most.${h.on ? "" : " <b>Collecting is off</b> (Characters → Her room and cat)."}${h.hidden ? " <b>It's hidden</b> - More → Show hidden places brings it back." : ""}</p>
      ${h.old ? `<p><b>You still have the room the AI made earlier.</b> Switch to the hand-built one? The old room goes to the trash and its souvenirs move over.</p>` : ""}
      ${souv}`,
    buttons: [...(h.old ? [{ label: "Use the hand-built room", primary: true, onClick: guard(async () => {
      const r = await api("POST", "/api/home/ready");
      toast(`Her room is the hand-built one now ✓ (${r.souvenirs} souvenir${r.souvenirs === 1 ? "" : "s"} kept)`);
      if (location.hash === "#sets") pageSets();
    }) }] : []), { label: "Close" }],
    onOpen: (m, close) => $$("[data-souv]", m).forEach((b) => b.onclick = guard(async () => {
      await api("DELETE", `/api/home/souvenir/${encodeURIComponent(b.dataset.souv)}`);
      b.closest(".chip").remove();
      toast("Taken out of her room");
    })),
  });
}

// Sets page: regenerate a set with other settings (the old files are backed up first)
function openRegenerate(s, themes) {
  const opt = (pairs, cur) => pairs.map(([v, l]) => `<option value="${esc(v)}" ${v === cur ? "selected" : ""}>${esc(l)}</option>`).join("");
  const body = `
    <label>How it's made<select id="rg-style">${options(Object.keys(META.catalog.set_styles || {}), s.style || META.settings.sets.style || "base", META.catalog.set_styles || {})}</select></label>
    <label>Describe the place<textarea id="rg-idea" rows="3" placeholder="e.g. a cosy cafe with wooden tables and a counter">${esc(s.description || "")}</textarea></label>
    <div class="row">
      <label>Name<input type="text" id="rg-name" value="${esc(s.name)}"></label>
      <label>Inside or outside<select id="rg-where">${opt([["any", "Let the AI decide"], ["inside", "Inside"], ["outside", "Outside"], ["air", "In the air"]], "any")}</select></label>
    </div>
    <div class="row">
      <label>Theme<select id="rg-theme">${themeOptions(themes, s.theme || "auto")}</select></label>
      <label>Room size (inside)<select id="rg-room">${opt([["auto-room", "Let the AI decide"], ["small", "Small (bathroom, closet)"], ["medium", "Medium (bedroom, kitchen)"], ["large", "Large (hall, living room)"]], "auto-room")}</select></label>
      <label>Ground (outside)<select id="rg-floor">${opt([["", "Let the AI decide"], ["grass", "Grass"], ["sand", "Sand"], ["snow", "Snow"], ["road", "Road"], ["stone", "Stone"], ["dirt", "Dirt"]], "")}</select></label>
    </div>
    <div class="row">
      <label>Light<select id="rg-light">${opt([["any", "Let the AI decide"], ["day", "Day"], ["sunset", "Sunset"], ["night", "Night"]], "any")}</select></label>
      <label>Built with the AI<select id="rg-ai">${opt([["auto", "Yes (Ollama)"], ["off", "No - random"]], "auto")}</select></label>
      <label>Textures (ComfyUI)<select id="rg-comfy">${opt([["auto", "When available"], ["off", "Off - flat colours"], ["required", "Required"]], "auto")}</select></label>
    </div>
    <label>Seed (optional - the same seed gives the same layout)<input type="number" id="rg-seed" placeholder="random"></label>
    <p class="muted small">The old set goes to the trash, so it isn't lost if the new one isn't right.</p>
    <div class="inline-job" id="rg-job"></div>`;
  openModal({
    title: `Build ${s.name} again`, wide: true, body,
    buttons: [
      { label: "Cancel", value: null },
      { label: "Build it again", primary: true, closes: false, onClick: async (m) => {
        const val = (id) => $(`#${id}`, m).value;
        const job = await api("POST", `/api/sets/${s.id}/regenerate`, {
          idea: val("rg-idea"), name: val("rg-name"), where: val("rg-where"), room: val("rg-room"),
          floor: val("rg-floor"), theme: val("rg-theme"), light: val("rg-light"), ai: val("rg-ai"), comfy: val("rg-comfy"), seed: val("rg-seed"), style: val("rg-style") });
        watchJob(job, $("#rg-job", m), (j) => {
          if (j.status === "done") { toast("The set is built again"); redrawOpen("sets"); }
          else jobFailed(j, "The set couldn't be built again. The old one is in the trash");
        });
        return false;
      } },
    ],
  });
}
// Sets page: a top-down map of the scene. Drag props, turn and scale them, add or delete; then save and preview.
const LAY_S = 520;                                    // the map is 520 px square
const LAY_GROUP = { "built-in": "Shape", made: "Made", imported: "Imported" };
function openLayoutEditor(sid) {
  Promise.all([api("GET", `/api/sets/${sid}/layout`), api("GET", "/api/sets")]).then(([L, sets]) => {
    const st = { props: L.props.map((p) => ({ ...p, pos: [...p.pos] })), sel: null, drag: null,
                 pick: null, pq: "", pg: "all" };          // pick = {title, onPick} while the prop picker is open
    let was = JSON.stringify(st.props);                       // as it is saved
    const labelOf = (p) => p.label || p.kind.replace(/_/g, " ");
    const bounds = L.indoor && L.room
      ? { x0: -L.room[0] / 2 - 1, x1: L.room[0] / 2 + 1, y0: -L.room[1] / 2 - 2, y1: L.room[1] / 2 + 1 }
      : { x0: -12, x1: 12, y0: -12, y1: 12 };
    const toPx = (x, y) => [(x - bounds.x0) / (bounds.x1 - bounds.x0) * LAY_S, LAY_S - (y - bounds.y0) / (bounds.y1 - bounds.y0) * LAY_S];
    const perM = LAY_S / (bounds.x1 - bounds.x0);
    const save = async () => {
      const body = { props: st.props.map((p) => ({ i: p.i, kind: p.kind, pos: p.pos, rot: p.rot, scale: p.scale })) };
      await api("PUT", `/api/sets/${sid}/layout`, body);
      was = JSON.stringify(st.props);
    };
    openModal({
      title: `${L.name}: move the things in it`, wide: true, changed: () => JSON.stringify(st.props) !== was,
      body: `<div style="display:flex;flex-wrap:wrap;gap:14px;align-items:flex-start">
        <div style="flex:1 1 300px;max-width:${LAY_S}px"><svg id="lay-svg" width="${LAY_S}" height="${LAY_S}" viewBox="0 0 ${LAY_S} ${LAY_S}" style="width:100%;max-width:${LAY_S}px;background:${L.indoor ? "#f3ead8" : "#9fcf7a"};border-radius:10px;touch-action:none;user-select:none"></svg>
          <p class="muted small" style="margin:6px 0 0">Top-down: the bottom of the map is the camera side. Drag a prop to move it.</p></div>
        <div id="lay-side" style="flex:1 1 220px;min-width:220px"></div></div>
        <div class="inline-job" id="lay-job"></div>`,
      buttons: [
        { label: "Cancel", value: null },
        { label: "💾 Save layout", onClick: async (m) => { await save(m); toast("Layout saved"); } },
        { label: "💾 Save & preview", primary: true, closes: false, onClick: async (m) => {
          await save(m);
          const job = await api("POST", `/api/sets/${sid}/preview`, {});
          watchJob(job, $("#lay-job", m), (j) => {
            if (j.status === "done") toast("Preview updated ✓"); else jobFailed(j, "The layout is saved, but its picture couldn't be made");
            if (j.status === "done") $("#lay-job", m).innerHTML = `<img src="/setimg/${sid}.png?v=${Date.now()}" alt="" style="max-width:216px;border-radius:8px;margin-top:8px">`;
          });
          return false;
        } },
      ],
      onOpen: (m) => {
        const svg = $("#lay-svg", m);
        const draw = () => {
          svg.innerHTML = st.props.map((p, i) => {
            const [px, py] = toPx(p.pos[0], p.pos[1]);
            const r = Math.max(7, p.radius * p.scale * perM);
            const a = p.rot;
            const sel = st.sel === i;
            // a picture of the prop stands on its spot, scaled to its real height (the circle is the grab area)
            const h = p.preview && !p.liquid ? Math.max(16, (p.height || 1) * p.scale * perM) : 0;
            const pic = h ? `<image href="${esc(p.preview)}" x="${px - h / 2}" y="${py - h}" width="${h}" height="${h}" preserveAspectRatio="xMidYMax meet" style="image-rendering:pixelated;pointer-events:none"/>` : "";
            return `<g data-i="${i}" style="cursor:grab">
              <circle cx="${px}" cy="${py}" r="${r}" fill="${p.liquid ? "#7fd0ff" : "#fff"}" fill-opacity="${h ? 0.25 : 0.85}" stroke="${sel ? "#ff3b4e" : "#333"}" stroke-width="${sel ? 3 : 1.2}"/>
              ${pic}
              <line x1="${px}" y1="${py}" x2="${px + Math.cos(a) * r}" y2="${py - Math.sin(a) * r}" stroke="#333" stroke-width="2"/>
              <text x="${px}" y="${py + r + 11}" font-size="11" text-anchor="middle" fill="#222" paint-order="stroke" stroke="#fff" stroke-width="3">${esc(labelOf(p))}</text></g>`;
          }).join("") + Object.entries(L.marks || {}).map(([k, v]) => {
            const [mx, my] = toPx(v[0], v[1]);
            return `<text x="${mx}" y="${my}" font-size="10" text-anchor="middle" fill="#3a3a3a" opacity="0.7">✕ ${esc(k)}</text>`;
          }).join("");
          side();
        };
        // the prop picker: thumbnails, search and groups, shown in the side panel (same cards as the Assets page)
        const pickCards = () => {
          const list = L.choices.filter((c) => (st.pg === "all" || c.group === st.pg)
            && (!st.pq || `${c.label} ${c.pack}`.toLowerCase().includes(st.pq.toLowerCase())));
          $("#pk-count", m).textContent = `${list.length} of ${L.choices.length}`;
          const pg = pageSlice("lay-pick", list, 48);                  // (thousands of imported models)
          $("#pk-pages", m).innerHTML = pagerHtml("lay-pick", pg, list.length);
          bindPager("lay-pick", pickCards, m);
          $("#pk-grid", m).innerHTML = pg.items.map((c) => `<div class="asset-card" tabindex="0" data-pk="${esc(c.key)}"
              title="${esc(c.pack ? `${c.label} · ${c.pack}` : c.label)}">
              <div class="asset-thumb checker">${c.preview ? `<img src="${esc(c.preview)}" alt="" loading="lazy">`
                : `<div class="asset-noimg"><span>${c.group === "built-in" ? "◻️" : "🧱"}</span><small>${c.group === "built-in" ? "shape" : "shapes only"}</small></div>`}</div>
              <div class="asset-info"><div class="asset-name">${esc(c.label)}</div>
                <div class="asset-meta">${c.height ? `<span class="chip">↕ ${(+c.height).toFixed(c.height < 1 ? 2 : 1)} m</span>` : ""}
                  <span class="chip">${esc(LAY_GROUP[c.group] || c.group)}</span></div>${c.pack ? `<div class="muted small">${esc(c.pack)}</div>` : ""}</div></div>`).join("")
            || `<div class="empty" style="grid-column:1/-1"><p>${L.choices.length ? "Nothing matches." : "No props yet."}</p></div>`;
          $$("[data-pk]", m).forEach((card) => {
            const pick = () => {
              const c = L.choices.find((x) => x.key === card.dataset.pk);
              const onPick = st.pick.onPick;
              st.pick = null;
              if (c) onPick(c);
              draw();
            };
            card.onclick = pick;
            card.onkeydown = (e) => { if (e.key === "Enter") pick(); };
          });
        };
        const side = () => {
          const el = $("#lay-side", m);
          if (st.pick) {
            el.innerHTML = `<div class="panel">
              <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap"><b style="flex:1">${esc(st.pick.title)}</b>
                <button id="pk-cancel">✕ Cancel</button></div>
              <div class="asset-toolbar" style="margin:10px 0 6px">
                <div class="search"><span>🔍</span><input type="text" id="pk-q" placeholder="Search props…" value="${esc(st.pq)}"></div>
                <div class="chips-row">${Object.entries({ all: "All", "built-in": "Shapes", made: "Made", imported: "Imported" })
                  .map(([k, v]) => `<button class="chip-btn ${k === st.pg ? "on" : ""}" data-lpg="${k}">${v}</button>`).join("")}</div>
                <span class="muted small" id="pk-count"></span></div>
              <div class="asset-grid" id="pk-grid" style="grid-template-columns:repeat(auto-fill,minmax(120px,1fr));gap:10px;max-height:420px;overflow:auto;padding:2px"></div><div id="pk-pages"></div></div>`;
            $("#pk-cancel", m).onclick = () => { st.pick = null; draw(); };
            $("#pk-q", m).oninput = (e) => { st.pq = e.target.value; delete PAGER["lay-pick"]; pickCards(); };
            $$("[data-lpg]", m).forEach((b) => b.onclick = () => { st.pg = b.dataset.lpg; delete PAGER["lay-pick"]; $$("[data-lpg]", m).forEach((x) => x.classList.toggle("on", x === b)); pickCards(); });
            pickCards();
            return;
          }
          const p = st.sel !== null ? st.props[st.sel] : null;
          el.innerHTML = `
            ${p ? `<div class="panel" style="margin-bottom:10px">
              <div style="display:flex;gap:10px;align-items:center">
                <div class="asset-thumb checker" style="width:76px;flex:none;border-radius:10px">${p.preview ? `<img src="${esc(p.preview)}" alt="">`
                  : `<div class="asset-noimg"><span>🧱</span></div>`}</div>
                <div style="min-width:0;flex:1"><b style="display:block;overflow-wrap:anywhere">${esc(labelOf(p))}</b>
                  <span class="muted small">${esc(LAY_GROUP[p.group] || "Shape")}${p.height ? ` · ↕ ${(+p.height).toFixed(p.height < 1 ? 2 : 1)} m` : ""}</span></div></div>
              <label style="margin-top:10px">Turn: <span id="lay-rot-v">${Math.round(p.rot * 180 / Math.PI)}</span>°<input type="range" id="lay-rot" min="0" max="360" value="${Math.round(((p.rot * 180 / Math.PI) % 360 + 360) % 360)}"></label>
              <label>Size: <span id="lay-sc-v">${p.scale.toFixed(2)}</span>×<input type="range" id="lay-sc" min="0.3" max="2.5" step="0.05" value="${p.scale}"></label>
              <div class="btns"><button id="lay-swap" ${p.liquid ? "disabled" : ""}>🔁 Swap…</button><button class="danger" id="lay-del">🗑 Remove</button></div></div>`
              : '<p class="muted small">Click a prop on the map to select it, then turn, size, swap or remove it.</p>'}
            <div class="panel"><b>Add a prop</b>
              <p class="muted small" style="margin:4px 0 8px">Shapes, the props you made and the imported models. New props appear at the centre of the map.</p>
              <button class="primary" id="lay-add-go" style="width:100%">＋ Add a prop…</button></div>`;
          if (p) {
            $("#lay-rot", m).oninput = (e) => { p.rot = Number(e.target.value) * Math.PI / 180; $("#lay-rot-v", m).textContent = e.target.value; draw(); };
            $("#lay-sc", m).oninput = (e) => { p.scale = Number(e.target.value); $("#lay-sc-v", m).textContent = p.scale.toFixed(2); draw(); };
            $("#lay-del", m).onclick = () => { st.props.splice(st.sel, 1); st.sel = null; draw(); };
            if (!p.liquid) $("#lay-swap", m).onclick = () => {
              st.pq = ""; st.pg = "all";
              st.pick = { title: `Swap “${labelOf(p)}” for…`, onPick: (c) => Object.assign(p, { kind: c.key, label: c.label, preview: c.preview,
                height: c.height, radius: c.radius, group: c.group }) };
              draw();
            };
          }
          $("#lay-add-go", m).onclick = () => {
            st.pq = ""; st.pg = "all";
            st.pick = { title: "Add a prop", onPick: (c) => {
              st.props.push({ i: null, kind: c.key, label: c.label, pos: [0, 0], rot: 0, scale: 1, radius: c.radius, liquid: false,
                preview: c.preview, height: c.height, group: c.group });
              st.sel = st.props.length - 1;
            } };
            draw();
          };
        };
        const toWorld = (e) => {
          const r = svg.getBoundingClientRect();
          const px = (e.clientX - r.left) * (LAY_S / r.width), py = (e.clientY - r.top) * (LAY_S / r.height);
          return [bounds.x0 + px / LAY_S * (bounds.x1 - bounds.x0), bounds.y0 + (LAY_S - py) / LAY_S * (bounds.y1 - bounds.y0)];
        };
        svg.addEventListener("pointerdown", (e) => {
          const g = e.target.closest("g[data-i]");
          if (!g) { st.sel = null; draw(); return; }
          st.sel = Number(g.dataset.i); st.drag = st.sel;
          svg.setPointerCapture(e.pointerId); draw();
        });
        svg.addEventListener("pointermove", (e) => {
          if (st.drag === null) return;
          const [x, y] = toWorld(e), p = st.props[st.drag];
          p.pos = [Math.max(-30, Math.min(30, x)), Math.max(-30, Math.min(30, y))];
          draw();
        });
        svg.addEventListener("pointerup", () => { st.drag = null; });
        draw();
      },
    });
  }).catch((err) => toast(err.message, true));
}
// Sets page: look around the scene in 3D (web/viewer.html shows the exported scene, made by pipeline/set_export.py)
function openThreeD(s) {
  const frame = (id) => `<iframe src="/static/viewer.html?set=${encodeURIComponent(id)}&v=${Date.now()}" title="3D view"
    style="width:100%;height:520px;border:0;border-radius:10px;background:#1b1726"></iframe>`;
  openModal({
    title: `${s.name} in 3D`, wide: true,
    body: `<div id="v3-box">${s.has_3d ? frame(s.id)
      : '<p class="muted">The 3D view isn\'t made yet. Drag to look around and scroll to zoom once it is. Making it takes about a minute.</p>'}</div>
      <div class="inline-job" id="v3-job"></div>`,
    buttons: [
      { label: "Close", value: null },
      { label: s.has_3d ? "🔄 Remake 3D view" : "👁 Make 3D view", primary: true, closes: false, onClick: async (m) => {
        const job = await api("POST", `/api/sets/${s.id}/3d`, {});
        watchJob(job, $("#v3-job", m), (j) => {
          if (j.status === "done") { $("#v3-box", m).innerHTML = frame(s.id); $("[data-mb=\"1\"]", m).textContent = "🔄 Remake 3D view"; toast("3D view ready ✓"); redrawOpen("sets"); }
          else jobFailed(j, "The 3D view couldn't be made");
        });
        return false;
      } },
    ],
  });
}

// openMapRegion (the spot picker: 2D map + 3D view) lives in web/mappick.js
