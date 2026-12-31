"use strict";
/* Low Poly Studio - Sets page: list, edit, regenerate, layout editor, 3D view, her room, picture / pattern / map sets. */

/* ------------------------------------------------------------------ SETS */
// the theme picker: the options, then every theme (built-in and generated)
const themeOptions = (t, cur) => [...t.options, ...t.themes.map((x) => ({ id: x.id, name: x.name }))]
  .map((o) => `<option value="${esc(o.id)}" ${o.id === cur ? "selected" : ""}>${esc(o.name)}</option>`).join("");

const SETS_PAGE = 36;            // set cards per page
// the tabs (2026-12-05): ready-made places (hand-built, picked first), game maps (also picked first), pattern worlds,
// and the sets the studio generated
const SET_TABS = [["ready", "🏛", "Ready places"], ["map", "🗺", "Game maps"], ["pattern", "🌀", "Pattern worlds"], ["made", "🎲", "Made sets"]];
let SETS_TAB = localStorage.getItem("lp_settab") || "ready";
let SETS_CACHE = null;           // the lists already loaded: turning a page doesn't fetch them again
async function pageSets(cached = false) {
  const [allSets, props, themes] = cached && SETS_CACHE ? SETS_CACHE
    : await Promise.all([api("GET", "/api/sets"), api("GET", "/api/props"), api("GET", "/api/themes")]);
  SETS_CACHE = [allSets, props, themes];
  if (!pageOpen("sets")) return;
  // a map's spots side by side (where its newest one is), each card saying which spot of how many
  const byMap = {}, mapSpots = {};
  allSets.forEach((s) => { if (s.map) (byMap[s.map] = byMap[s.map] || []).push(s); });
  const counts = {};
  allSets.forEach((s) => { counts[s.kind || "made"] = (counts[s.kind || "made"] || 0) + 1; });
  if (!SET_TABS.some(([k]) => k === SETS_TAB)) SETS_TAB = "ready";
  const tab = SETS_TAB;
  const sets = [], seen = new Set();
  for (const s of allSets.filter((x) => (x.kind || "made") === tab)) {
    if (!s.map) { sets.push(s); continue; }
    if (seen.has(s.map)) continue;
    seen.add(s.map);
    byMap[s.map].forEach((x, k) => { mapSpots[x.id] = [k + 1, byMap[s.map].length]; sets.push(x); });
  }
  const mode = META.settings.comfy.mode;
  const pg = pageSlice("sets", sets, SETS_PAGE);
  const panels = { ready: `<div class="panel"><h3 style="margin-top:0">Ready-made places</h3>
      <p class="muted small" style="margin-top:0">Places built by hand for the vertical wide shot - the same every time, no AI. When a video needs a place,
        a ready place (or a game map) that fits is always used first; a new set is only made when none fits. ✏️ Edit and 🗺 Layout save your own copy
        (the original stays for updates); 🗑 hides a place.</p>
      <button id="rs-unhide" title="Show every hidden ready place, Cafe and Park again">👁 Show hidden places again</button>
      <button id="g-home" title="Her room (My Room): her home set that keeps a souvenir from every video">🏠 Her room &amp; souvenirs</button></div>
      <details class="panel" id="missed-box"><summary><b>📋 Places your videos wanted that no ready place fits</b></summary>
        <p class="muted small" style="margin:6px 0">Each time a video needs a place none of the ready places or maps fits, it's counted here (the
          sets the studio made before are counted too) - the top of the list is what's worth building next. 🎲 Make it = a new made set for it now.</p>
        <div id="missed-list" class="muted small">Loading…</div><div class="inline-job" id="missed-job"></div></details>`, map: `<div class="panel"><h3 style="margin-top:0">Set from a game map</h3>
      <p class="muted small" style="margin-top:0">Upload a Garry's Mod / Source engine map (<b>.bsp</b>) and pick a spot in it: a region round that spot becomes a set
        she can walk around in. Every surface gets one flat colour (the map's textures are never copied). <b>Only use maps you made yourself, or whose license allows reuse.</b></p>
      <button class="primary" id="mp-go">🗺 Choose a .bsp map…</button><input type="file" id="mp-file" accept=".bsp" hidden>
      <div class="inline-job" id="mp-job"></div></div>`, pattern: `<div class="panel"><h3 style="margin-top:0">Trippy pattern world</h3>
      <p class="muted small" style="margin-top:0">A dreamy void: floor and sky covered in a moving op-art pattern that changes every few lines (or on <code>[pattern: rings]</code> in a script). No props - the pattern is the place. Made in seconds, no AI.</p>
      <div class="row" style="align-items:end">
        <label>Pattern<select id="op-kind">${options(["swirl", "rings", "stripes", "checker", "zebra"], "swirl", { swirl: "Marble swirls", rings: "Rippling rings", stripes: "Wavy stripes", checker: "Warped checkerboard", zebra: "Zebra lines" })}</select></label>
        <label>Colours<select id="op-pal">${options(["mono", "candy", "toxic", "sunset", "ice", "lilac", "neon"], "mono", { mono: "Black & white", candy: "Candy pink", toxic: "Toxic green", sunset: "Sunset", ice: "Ice blue", lilac: "Lilac", neon: "Neon rainbow" })}</select></label>
        <label>Shape<select id="op-shape">${options(["dome", "tunnel"], "dome", { dome: "Open void (floor + sky)", tunnel: "Tunnel (a round corridor)" })}</select></label>
        <label>Changes every<select id="op-every">${options(["2", "4", "6", "0"], "4", { 2: "2 lines", 4: "4 lines", 6: "6 lines", 0: "never" })}</select></label>
        <label style="flex:2">Name (optional)<input type="text" id="op-name" placeholder="e.g. Marble Dream"></label>
        <button class="primary" id="op-go">🌀 Make it</button></div>
      <div class="inline-job" id="op-job"></div></div>`, made: `<div class="panel" style="border-color:var(--accent)"><h3 style="margin-top:0">Scene from a picture</h3>
      <p class="muted small" style="margin-top:0">Upload a picture of a place and the studio rebuilds it as a low-poly set: the same kind of place, its colours and light, and the things it shows
        (the closest ready-made props, or new ones). Positions are approximate - the set follows the picture's layout in broad strokes.</p>
      <div class="row" style="align-items:end"><label style="flex:2">Extra note (optional)<input type="text" id="sp-idea" placeholder="e.g. make it night, add a fountain"></label>
        <div><button class="primary" id="sp-go">🖼 Choose a picture…</button><input type="file" id="sp-file" accept="image/png,image/jpeg,image/webp" hidden></div></div>
      <div class="inline-job" id="sp-job"></div></div>
    <div class="panel"><p class="muted small" style="margin-top:0">Every new set is made from scratch. With <b>Ollama</b> on, the AI invents the place (name, mood, colours, props, pools of water/lava/slime, pictures, background sound) and designs brand-new 3D props when the place needs something we don't have yet - give it an idea or leave it empty to be surprised. With <b>Pure random</b>, everything is rolled by dice.</p>
      <label style="margin-bottom:8px">How it's made <span class="muted small">- 🏛 hand-built bases look like the Cafe / Park; the others are the free AI layout with extras</span>
        <select id="g-style">${options(Object.keys(META.catalog.set_styles || {}), META.settings.sets.style || "base", META.catalog.set_styles || {})}</select></label>
      <div class="row" style="align-items:end">
      <label style="flex:2">Idea (optional)<input type="text" id="g-idea" placeholder="e.g. haunted bakery, underwater office, cat café on the moon"></label>
      <label>Designer<select id="g-ai">${options(["auto", "off"], META.settings.sets.use_ollama ? "auto" : "off", { auto: "🤖 Ollama", off: "🎲 Pure random" })}</select></label>
      <label>Where<select id="g-where">${options(Object.keys(WHERE), "", WHERE)}</select></label>
      <label>Time<select id="g-light">${options(Object.keys(LIGHT), "", LIGHT)}</select></label></div>
      <div class="row" style="align-items:end;margin-top:8px">
      <label>Name (optional)<input type="text" id="g-name" placeholder="AI / random"></label>
      <label>Theme<select id="g-theme">${themeOptions(themes, "auto")}</select></label>
      <label>ComfyUI textures<select id="g-comfy">${options(["required", "auto", "off"], mode, COMFY_MODES)}</select></label>
      <button id="g-go" class="primary">🎲 Generate new set</button>
      <button id="g-starter">Generate 3 Starter Sets</button>
</div>
      <div class="inline-job" id="g-starter-job"></div>
      <p class="muted small" style="margin:8px 0 0">ComfyUI: <span id="g-comfy-st"><span class="pill">checking…</span></span>
        — <b>Required</b>: always textures the floor, walls or sky and every picture (fails if ComfyUI is off) ·
        <b>Only when needed</b>: just posters, signs, chalkboards and windows · <b>Off</b>: flat-colour art only.</p>
      <div id="g-job" class="inline-job"></div></div>
    <details class="panel" id="props-lib"><summary><b>🧱 ${props.length} AI-made props</b> <span class="muted small">— designed for earlier sets and reused by new ones</span></summary>
      ${props.length ? `<div class="chips">${props.map((p) => `<span class="chip" title="${esc(p.looks)} (${p.parts} parts, ${p.height} m tall)">${esc(p.kind.replace(/_/g, " "))}<button class="chip-x" data-pdel="${esc(p.kind)}" title="Remove from the library (sets that use it keep their copy)">✕</button></span>`).join("")}</div>`
        : `<p class="muted small">None yet - generate a set with Ollama and it will add props here.</p>`}</details>
    <div class="panel"><h3 style="margin-top:0">Clean up</h3>
      <p class="muted small" style="margin-top:0">Move every set the studio generated (this tab's ${counts.made || 0}) to the trash - ready places, game maps, pattern worlds and her room stay.
        Videos made in a removed set can't be rendered again.</p>
      <button class="danger" id="rs-trash" ${counts.made ? "" : "disabled"}>🧹 Move all ${counts.made || 0} made sets to the trash</button></div>` };
  app.innerHTML = `
    <nav class="atabs" role="tablist" aria-label="Kinds of set"><div class="atab-row">${SET_TABS.map(([k, ic, label]) => `<button role="tab" aria-selected="${k === tab}" class="atab ${k === tab ? "on" : ""}" data-settab="${k}"><span class="atab-ic">${ic}</span><span class="atab-txt">${label}</span><span class="seg-n">${counts[k] || 0}</span></button>`).join("")}</div></nav>
    ${panels[tab]}
    <h2 id="sets-top">${sets.length} ${{ ready: "ready places", map: "map sets", pattern: "pattern worlds", made: "made sets" }[tab]}</h2>${pagerHtml("sets", pg, sets.length)}
    <div class="setgrid">${pg.items.map((s) => `
      <div class="setcard">
        ${s.preview ? `<img src="${esc(s.preview)}" alt="" loading="lazy" decoding="async">` : `<div class="noimg">no preview</div>`}
        <div class="title">${esc(s.name)}</div>
        <div class="muted small">${s.ready ? (s.edited ? "✏️ your copy · " : "🏛 ready · ") : ""}${s.map ? `🗺 ${esc(s.map.replace(/\.bsp$/i, ""))}${mapSpots[s.id][1] > 1 ? ` · spot ${mapSpots[s.id][0]} of ${mapSpots[s.id][1]}` : ""} · ` : s.builtin ? "" : ({ base: "🏛 ", palette: "🎨 ", judged: "⚖️ " }[s.style] || "")}${LIGHT_ICON[s.light] || ""} ${esc(s.where)}${s.props ? ` · ${s.props} props` : ""}${s.textures.length ? " · 🖼 textured" : ""}</div>
        <div class="muted small" title="Places she can walk to">📍 ${esc(s.marks.join(", "))}</div>
        <div class="btns"><button data-use="${esc(s.id)}">Use</button><button data-prev="${esc(s.id)}">↻ Preview</button>
          ${s.builtin ? "" : `<button data-sedit="${esc(s.id)}" title="Name, description, light, sound">✏️ Edit</button>
          ${s.map ? `<button data-mregion="${esc(s.id)}" title="Move this set to another spot of ${esc(s.map)}">🗺 Move the spot</button>
          <button data-mspot="${esc(s.id)}" title="Make another set from a new spot of ${esc(s.map)}">➕ Another spot</button>`
            : `${s.ready ? "" : `<button data-regen="${esc(s.id)}" title="Build this set again with other settings">🔄 Regenerate</button>`}
          <button data-layout="${esc(s.id)}" title="Move the props around on a top-down map">🗺 Layout</button>`}
          <button data-view="${esc(s.id)}" title="Look around the scene in 3D">👁 3D view</button>`}
          <button data-del="${esc(s.id)}" title="Remove this set">🗑</button></div>
      </div>`).join("")}</div>${pagerHtml("sets", pg, sets.length, true)}`;
  bindPager("sets", () => pageSets(true));
  $$("[data-settab]").forEach((b) => b.onclick = () => { SETS_TAB = b.dataset.settab; localStorage.setItem("lp_settab", SETS_TAB); if (typeof PAGER === "object") delete PAGER.sets; pageSets(true); });
  if ($("#missed-box")) $("#missed-box").ontoggle = () => { if ($("#missed-box").open) drawMissed(); };
  if ($("#rs-unhide")) $("#rs-unhide").onclick = guard(async () => { await api("POST", "/api/sets/unhide"); await refreshMeta(); pageSets(); });
  if ($("#rs-trash")) $("#rs-trash").onclick = guard(async () => {
    if (!(await uiConfirm(`Move all ${counts.made} made sets to the trash? Ready places, game maps, pattern worlds and her room stay. Videos made in a removed set can't be rendered again.`, { title: "Clean up the made sets?", ok: "🧹 Move them", danger: true }))) return;
    const r = await api("POST", "/api/sets/trash_made", {});
    toast(`${r.moved} sets moved to the trash`); await refreshMeta(); pageSets();
  });
  api("GET", "/api/comfy/status").then((cs) => {
    const el = $("#g-comfy-st");
    if (el) el.innerHTML = cs.ok ? `<span class="pill ok">connected</span> ${esc((cs.checkpoints || []).join(", "))}` : `<span class="pill err">offline</span> ${esc(cs.error || "")}`;
  }).catch(() => {});
  if ($("#g-home")) $("#g-home").onclick = guard(() => openHome());
  if ($("#g-starter")) $("#g-starter").onclick = guard(async () => {
    const job = await api("POST", "/api/sets/starter", {});
    watchJob(job, $("#g-starter-job"), guard(async (j) => {
      if (j.status !== "done") return jobFailed(j, "The starter sets couldn't be made");
      await refreshMeta(); toast("3 starter sets ready"); redrawOpen("sets");
    }));
  });
  if ($("#g-go")) $("#g-go").onclick = guard(async () => {
    const job = await api("POST", "/api/sets/generate", { idea: $("#g-idea").value, ai: $("#g-ai").value, where: $("#g-where").value, light: $("#g-light").value, name: $("#g-name").value, comfy: $("#g-comfy").value, theme: $("#g-theme").value, style: $("#g-style").value });
    watchJob(job, $("#g-job"), guard(async (j) => {
      if (j.status !== "done") return jobFailed(j, "The set couldn't be made");
      await refreshMeta(); toast("New set ready"); redrawOpen("sets");
    }));
  });
  $$("[data-use]").forEach((b) => b.onclick = () => { CS.preset = { set: b.dataset.use, start: "front" }; location.hash = "#create/~talk"; });
  $$("[data-sedit]").forEach((b) => b.onclick = () => editSet(sets.find((s) => s.id === b.dataset.sedit)));
  $$("[data-mregion]").forEach((b) => b.onclick = guard(() => openMapRegion({ set: b.dataset.mregion })));
  $$("[data-mspot]").forEach((b) => b.onclick = guard(() => openMapRegion({ from_set: b.dataset.mspot })));
  $$("[data-pdel]").forEach((b) => b.onclick = guard(async () => {
    if (!(await uiConfirm(`Remove “${b.dataset.pdel.replace(/_/g, " ")}” from the prop library? It goes to the trash.`, { title: "Delete prop", ok: "🗑 Delete", danger: true }))) return;
    await api("DELETE", `/api/props/${b.dataset.pdel}`); await pageSets(); $("#props-lib").open = true;
  }));
  $$("[data-prev]").forEach((b) => b.onclick = guard(async () => {
    const job = await api("POST", `/api/sets/${b.dataset.prev}/preview`);
    watchJob(job, $("#g-job"), () => redrawOpen("sets"));
  }));
  $$("[data-del]").forEach((b) => b.onclick = guard(async () => {
    if (!(await uiConfirm("Videos made in it can't be rendered again without it. It goes to the trash.", { title: "Remove this set?", ok: "🗑 Remove", danger: true }))) return;
    await api("DELETE", `/api/sets/${b.dataset.del}`); await refreshMeta(); pageSets();
  }));
}

// ✏️ a set's details (the user, 2026-11-28): its name, the description the AI reads when it picks a set for a title
// or writes a script there, its light and its background sound. Props and layout: 🗺 Layout / 🔄 Regenerate.
function editSet(s) {
  if (!s) return;
  const loops = Object.keys(META.sfx || {}).filter((k) => META.sfx[k].kind !== "oneshot");
  return openModal({ title: `✏️ ${s.name}`, body: `
    <label class="modal-field">Name<input type="text" data-f="name" maxlength="60" value="${esc(s.name)}"></label>
    <label class="modal-field">Description <span class="muted">(what the place is - the AI reads it to pick this set for a video and to write about it)</span>
      <textarea rows="4" data-f="description" maxlength="400">${esc(s.description || "")}</textarea></label>
    <div class="row">
      <label class="modal-field">Light<select data-f="light">${options(["day", "sunset", "night"], s.light, { day: "☀ Day", sunset: "🌅 Sunset", night: "🌙 Night" })}</select></label>
      <label class="modal-field">Background sound<select data-f="ambience"><option value="" ${s.ambience ? "" : "selected"}>none</option>
        ${loops.map((k) => `<option value="${esc(k)}" ${k === s.ambience ? "selected" : ""}>${esc(META.sfx[k].label || k)}</option>`).join("")}</select></label>
    </div>
    <p class="muted small">ID <code>${esc(s.id)}</code> stays the same, so videos that use this set keep working. A new light shows after ↻ Preview.</p>`,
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

// 📋 the places videos asked for that no ready place / map fits (pipeline/missed_places.py), most asked first
async function drawMissed() {
  const box = $("#missed-list");
  if (!box) return;
  const r = await api("GET", "/api/sets/missed");
  if (!r.places.length) { box.innerHTML = "Nothing yet - every place your videos asked for had a ready place."; return; }
  const ago = (t) => { const d = Math.round((Date.now() / 1000 - t) / 86400); return d < 1 ? "today" : d === 1 ? "yesterday" : `${d} days ago`; };
  box.innerHTML = `<table class="st-table"><tr><th>Place</th><th>Asked</th><th>Last</th><th></th></tr>${r.places.map((p) => `
    <tr><td><b>${esc(p.place)}</b>${p.examples.length > 1 ? `<div class="muted small">${esc(p.examples.filter((x) => x !== p.place).slice(-3).join(" · "))}</div>` : ""}</td>
      <td>${p.count}×</td><td class="muted small">${ago(p.last || p.first)}</td>
      <td style="white-space:nowrap"><button data-mmake="${esc(p.place)}" title="Make a new set for this place now">🎲 Make it</button>
        <button data-mhide="${esc(p.key)}" title="Not worth a place - hide it from this list">🙈</button></td></tr>`).join("")}</table>`;
  $$("[data-mhide]", box).forEach((b) => b.onclick = guard(async () => { await api("POST", "/api/sets/missed/hide", { key: b.dataset.mhide }); drawMissed(); }));
  $$("[data-mmake]", box).forEach((b) => b.onclick = guard(async () => {
    const job = await api("POST", "/api/sets/generate", { idea: b.dataset.mmake, ai: "auto", where: "any", light: "", name: "", comfy: META.settings.comfy.mode, theme: "auto", style: (META.settings.sets || {}).style || "base" });
    toast(`Making a set for “${b.dataset.mmake}” - follow it at the top right`);
    watchJob(job, $("#missed-job"), guard(async (j) => { if (j.status === "done") { await refreshMeta(); toast("New set ready ✓ (Made sets tab)"); } else jobFailed(j, "The set couldn't be made"); }));
  }));
}

// 🏠 her room (pipeline/home.py): a hand-built ready place ("My Room") - see / remove the souvenirs it keeps from the videos
async function openHome() {
  const h = await api("GET", "/api/home");
  const souv = h.souvenirs.length
    ? `<div class="chips">${h.souvenirs.slice().reverse().map((s) => `<span class="chip" title="From: ${esc(s.from || "")}">${esc(s.kind.replace(/_/g, " "))}<button class="chip-x" data-souv="${esc(s.kind)}" title="Take it out of her room">✕</button></span>`).join("")}</div>`
    : '<p class="muted">No souvenirs yet - they arrive with your next videos.</p>';
  openModal({
    title: "🏠 Her room",
    body: `<p class="muted small">“My Room” is her home set, built by hand (on the Ready places tab) - a script saying “my room” or “at home” goes there. After every video she keeps one thing from it (a cutaway, something she held): the newest on her shelf, then along the walls, ${10} at most.${h.on ? "" : " <b>Collecting is off</b> (Characters → Her room and cat)."}${h.hidden ? " <b>It's hidden</b> - show it again on the Ready places tab." : ""}</p>
      ${h.old ? `<p><b>You still have the room the AI made earlier.</b> Switch to the hand-built one? The old room goes to the trash and its souvenirs move over.</p>` : ""}
      ${souv}`,
    buttons: [...(h.old ? [{ label: "🏠 Use the hand-built room", primary: true, onClick: guard(async () => {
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
    title: `🔄 Regenerate “${s.name}”`, wide: true, body,
    buttons: [
      { label: "Cancel", value: null },
      { label: "🔄 Regenerate", primary: true, closes: false, onClick: async (m) => {
        const val = (id) => $(`#${id}`, m).value;
        const job = await api("POST", `/api/sets/${s.id}/regenerate`, {
          idea: val("rg-idea"), name: val("rg-name"), where: val("rg-where"), room: val("rg-room"),
          floor: val("rg-floor"), theme: val("rg-theme"), light: val("rg-light"), ai: val("rg-ai"), comfy: val("rg-comfy"), seed: val("rg-seed"), style: val("rg-style") });
        watchJob(job, $("#rg-job", m), (j) => {
          if (j.status === "done") { toast("Set regenerated ✓"); redrawOpen("sets"); }
          else jobFailed(j, "The set couldn't be built again. The old one is in the trash");
        });
        return false;
      } },
    ],
  });
}
document.addEventListener("click", (e) => {
  const b = e.target.closest && e.target.closest("[data-regen]");
  if (!b) return;
  Promise.all([api("GET", "/api/sets"), api("GET", "/api/themes")]).then(([list, themes]) => {
    const set = list.find((x) => x.id === b.dataset.regen);
    if (set) openRegenerate(set, themes);
  }).catch((err) => toast(err.message, true));
});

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
      title: `🗺 Layout: ${L.name}`, wide: true, changed: () => JSON.stringify(st.props) !== was,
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
          $("#pk-grid", m).innerHTML = list.map((c) => `<div class="asset-card" tabindex="0" data-pk="${esc(c.key)}"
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
                  .map(([k, v]) => `<button class="chip-btn ${k === st.pg ? "on" : ""}" data-pg="${k}">${v}</button>`).join("")}</div>
                <span class="muted small" id="pk-count"></span></div>
              <div class="asset-grid" id="pk-grid" style="grid-template-columns:repeat(auto-fill,minmax(120px,1fr));gap:10px;max-height:420px;overflow:auto;padding:2px"></div></div>`;
            $("#pk-cancel", m).onclick = () => { st.pick = null; draw(); };
            $("#pk-q", m).oninput = (e) => { st.pq = e.target.value; pickCards(); };
            $$("[data-pg]", m).forEach((b) => b.onclick = () => { st.pg = b.dataset.pg; $$("[data-pg]", m).forEach((x) => x.classList.toggle("on", x === b)); pickCards(); });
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
document.addEventListener("click", (e) => {
  const b = e.target.closest && e.target.closest("[data-layout]");
  if (b) openLayoutEditor(b.dataset.layout);
});

// Sets page: look around the scene in 3D (web/viewer.html shows the exported scene, made by pipeline/set_export.py)
function openThreeD(s) {
  const frame = (id) => `<iframe src="/static/viewer.html?set=${encodeURIComponent(id)}&v=${Date.now()}" title="3D view"
    style="width:100%;height:520px;border:0;border-radius:10px;background:#1b1726"></iframe>`;
  openModal({
    title: `👁 3D view: ${s.name}`, wide: true,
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
document.addEventListener("click", (e) => {
  const b = e.target.closest && e.target.closest("[data-view]");
  if (!b) return;
  api("GET", "/api/sets").then((list) => {
    const s = list.find((x) => x.id === b.dataset.view);
    if (s) openThreeD(s);
  }).catch((err) => toast(err.message, true));
});

// Sets page: a scene copied from a picture (pipeline/make_set.py --image)
document.addEventListener("click", (e) => { if (e.target.closest && e.target.closest("#sp-go")) $("#sp-file")?.click(); });
document.addEventListener("change", guard(async (e) => {
  if (e.target.id !== "sp-file") return;
  const f = e.target.files[0];
  e.target.value = "";
  if (!f) return;
  const idea = ($("#sp-idea")?.value || "").trim();
  toast("Uploading picture…");
  const job = await api("POST", "/api/sets/from-image", undefined, { body: f, headers: {
    "X-Filename": encodeURIComponent(f.name), "X-Idea": encodeURIComponent(idea) } });
  watchJob(job, $("#sp-job"), (j) => {
    if (j.status === "done") { toast("Scene ready ✓"); redrawOpen("sets"); }
    else jobFailed(j, "The set couldn't be made from this picture");
  });
}));

// Sets page: a trippy pattern world (pipeline/opart_set.py)
document.addEventListener("click", guard(async (e) => {
  if (!(e.target.closest && e.target.closest("#op-go"))) return;
  const job = await api("POST", "/api/sets/pattern", { kind: $("#op-kind").value, palette: $("#op-pal").value,
    shape: $("#op-shape").value, change_every: +$("#op-every").value, name: ($("#op-name").value || "").trim() });
  watchJob(job, $("#op-job"), (j) => {
    if (j.status === "done") { toast("Pattern world ready ✓"); refreshMeta().then(() => redrawOpen("sets")); }
    else jobFailed(j, "The pattern world couldn't be made");
  });
}));

// Sets page: a set from a Source engine map (.bsp) - upload, pick a spot and a size (pipeline/bsp_set.py)
document.addEventListener("click", (e) => { if (e.target.closest && e.target.closest("#mp-go")) $("#mp-file")?.click(); });
document.addEventListener("change", guard(async (e) => {
  if (e.target.id !== "mp-file") return;
  const f = e.target.files[0];
  e.target.value = "";
  if (!f) return;
  toast("Uploading the map…");
  const data = await api("POST", "/api/sets/from-map", undefined, { body: f, headers: { "X-Filename": encodeURIComponent(f.name) } });
  openMapRegion(data);
}));

// openMapRegion (the spot picker: 2D map + 3D view) lives in web/mappick.js
