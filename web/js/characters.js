"use strict";
/* Low Poly Studio - Characters page. */

/* ------------------------------------------------------------------ CHARACTERS */
let CHAR_SEL = null;
const charTabs = (room) => `<div class="tabs"><a class="tab ${room ? "" : "on"}" href="#characters">Characters</a><a class="tab ${room ? "on" : ""}" href="#characters/room">Her room and cat</a></div>`;

// Her room and her cat: settings, the same for all characters (their rows live in settings.js: S_TABS.room)
async function pageRoom() {
  const st = await api("GET", "/api/settings");
  if (location.hash !== "#characters/room") return;
  app.innerHTML = `${charTabs(true)}<div class="room-page"><p class="muted">${esc(S_INFO.room)}</p><div class="panel" id="room-rows">${settingGroups(st, S_TABS.room[1])}</div>${SAVE_BAR}</div>`;
  bindSaveBar(st);
  bindSettings(st, $("#room-rows"));
}

async function pageCharacters() {
  if (location.hash === "#characters/room") return pageRoom();
  const chars = await api("GET", "/api/characters");
  if (location.hash !== "#characters") return;
  CHAR_SEL = CHAR_SEL && chars.some((c) => c.profile.id === CHAR_SEL) ? CHAR_SEL : (chars.find((c) => c.active) || chars[0])?.profile.id;
  app.innerHTML = `${charTabs()}<div class="grid2" style="grid-template-columns:260px 1fr">
    <div><div class="panel"><h3>Characters</h3><div class="chars">${chars.map((c) => `
      <button class="charbtn ${c.profile.id === CHAR_SEL ? "on" : ""}" data-id="${esc(c.profile.id)}">${esc(c.profile.name)}
        ${c.active ? '<span class="badge">ACTIVE</span>' : ""}<br><span class="muted small">${esc(c.profile.id)} · ${c.has_model ? "model ✓" : "placeholder"}</span></button>`).join("")}
      </div><div class="btns"><button id="new-char">+ New character</button></div></div></div>
    <div id="char-edit"></div></div>`;
  $$(".charbtn").forEach((b) => b.onclick = () => { CHAR_SEL = b.dataset.id; pageCharacters(); });
  $("#new-char").onclick = guard(async () => {
    const name = await uiPrompt("New character", { label: "Character name", placeholder: "e.g. Puppygirl", ok: "Create" });
    if (!name) return;
    const id = name.toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "");
    if (!id) return;
    if (chars.some((c) => c.profile.id === id)) throw new Error("That character already exists");
    await api("PUT", `/api/characters/${id}`, { name, about: "", voice: {}, tail: false, camera_scale: 0.72 });
    await refreshMeta();
    CHAR_SEL = id; pageCharacters();
  });
  if (CHAR_SEL) drawCharacter(chars.find((c) => c.profile.id === CHAR_SEL));
}

// a finished job never redraws Her room and cat: it may hold changes not saved yet
const redrawChars = () => (location.hash === "#characters" ? pageCharacters() : undefined);

function drawCharacter(info) {
  const p = JSON.parse(JSON.stringify(info.profile));
  p.voice = p.voice || {};
  const r = info.report;
  const box = $("#char-edit");
  box.innerHTML = `
    <div class="panel"><div class="row" style="align-items:center"><h2 style="flex:1;margin:0">${esc(p.name)}</h2>
      ${info.active ? '<span class="badge">ACTIVE</span>' : '<button id="activate">Make active</button>'}
      <button data-char-preview="${esc(p.id)}" ${info.has_model ? "" : "disabled"}>🖼 ${info.preview ? "Remake" : "Make"} preview</button>
      <button id="c-delete" class="danger" ${info.active ? 'disabled title="This is the active character - make another one active first"' : 'title="Move this character to the trash"'}>🗑 Delete</button></div>
      <div id="char-prev" style="margin:10px 0">${info.preview ? `<img src="${esc(info.preview)}?v=${Date.now()}" alt="${esc(p.name)} preview" style="max-width:216px;border-radius:8px;background:#000">`
        : `<p class="muted small">${info.has_model ? "No preview yet - make one to see the character here." : "Import a model first to make a preview."}</p>`}</div>
      <div class="inline-job" id="char-prev-job"></div>
      <div class="row" style="margin-top:12px"><label>Name<input type="text" id="c-name" value="${esc(p.name)}"></label>
        <label>ID<input type="text" value="${esc(p.id)}" disabled></label></div>
      <label style="margin-top:10px">About the character (personality, quirks, catchphrases - the AI script writer uses this)
        <textarea id="c-about" rows="4">${esc(p.about || "")}</textarea></label></div>

    <div class="panel"><h3>3D model</h3>
      ${info.has_model && r ? `<dl class="kv">
          <dt>Model</dt><dd class="mono">${esc(p.model)}</dd><dt>Imported from</dt><dd>${esc(r.source)}</dd>
          <dt>Height</dt><dd>${r.height_m} m</dd><dt>Triangles</dt><dd>${(r.tris || 0).toLocaleString()}</dd>
          <dt>Ear bones</dt><dd class="${r.ears.length ? "ok" : "warn"}">${r.ears.length ? esc(r.ears.join(", ")) : "none found (ears won't move)"}</dd>
          <dt>Tail bones</dt><dd>${r.tail_bones.length ? esc(r.tail_bones.join(", ")) : '<span class="muted">none (use the procedural tail below if wanted)</span>'}</dd>
          <dt>Face shapes</dt><dd class="${r.has_expressions ? "ok" : "warn"}">${r.face_shapes} ${r.has_expressions ? "(VRoid expressions ✓)" : "(no VRoid expressions found)"}</dd></dl>`
        : `<p class="warn">No model yet - episodes use the built-in placeholder.</p>`}
      <label style="margin-top:12px">Import / replace model (.vrm from VRoid Studio → Export → VRM)
        <input type="file" accept=".vrm" id="c-vrm"></label>
      <p class="help-box">The previous model and export are kept as timestamped backups. Command-line equivalent:<br>
        <code>blender -b --factory-startup --python pipeline/prepare_character.py -- assets/characters/${esc(p.id)}.vrm --out assets/characters/${esc(p.id)}.blend</code></p>
      <div id="c-import"></div></div>

    <div class="panel"><h3>Voice</h3><div id="c-voice"></div>
      <div class="row" style="margin-top:12px"><label style="flex:3">Test line<input type="text" id="c-say" value="Hi! I'm ${esc(p.name)}. Nice to meet you!"></label>
        <button id="c-test">🔊 Test voice</button></div>
      <div id="c-voice-job"></div></div>

    <div class="panel"><h3>Look &amp; framing</h3>
      <div class="row"><label class="check"><input type="checkbox" id="c-tail" ${p.tail ? "checked" : ""}> Add procedural tail</label>
        <label>Tail colour<input type="color" id="c-tailcol" value="${esc(p.tail_color || "#c9aed8")}"></label>
        <label class="check"><input type="checkbox" id="c-tailtip" ${p.tail_tip ? "checked" : ""}> White tail tip</label></div>
      <div class="row" style="margin-top:10px"><label>Camera distance (smaller = closer)
        <input type="number" id="c-cam" step="0.02" min="0.4" max="1.5" value="${esc(p.camera_scale ?? 0.72)}"></label></div></div>

    <div class="btns"><button class="primary" id="c-save">💾 Save character</button></div>`;

  voiceEditor($("#c-voice"), p.voice, () => {}, { charId: p.id });
  const collect = () => ({
    ...p, name: $("#c-name").value || p.id, about: $("#c-about").value, tail: $("#c-tail").checked,
    tail_color: $("#c-tailcol").value, tail_tip: $("#c-tailtip").checked, camera_scale: Number($("#c-cam").value) || 0.72,
  });
  const save = async () => { await api("PUT", `/api/characters/${p.id}`, collect()); };
  $("#c-save").onclick = guard(async () => { await save(); toast("Character saved"); pageCharacters(); });
  $("#c-delete").onclick = guard(async () => {
    if (!(await uiConfirm(`Delete ${p.name}? The profile, 3D model, preview, backups and reference voice move to assets/characters/.trash (nothing is destroyed). Videos already made keep their mp4; re-rendering one that used ${p.name} would use the active character instead.`,
      { title: "Delete character", ok: "🗑 Delete", danger: true }))) return;
    const r = await api("DELETE", `/api/characters/${p.id}`);
    await refreshMeta();
    CHAR_SEL = null;
    toast(`${p.name} moved to the trash (${r.moved.length} files)`);
    pageCharacters();
  });
  if ($("#activate")) $("#activate").onclick = guard(async () => { await save(); await api("POST", `/api/characters/${p.id}/activate`); await refreshMeta(); toast(`${p.name} is now the active character`); pageCharacters(); });
  $("#c-test").onclick = guard(async () => {
    await save();
    const job = await api("POST", `/api/characters/${p.id}/say`, { text: $("#c-say").value });
    watchJob(job, $("#c-voice-job"), (j) => {
      if (j.status === "done") $("#c-voice-job")?.insertAdjacentHTML("beforeend", `<audio controls autoplay src="${esc(j.result.audio)}" style="width:100%;margin-top:8px"></audio>`);
    });
  });
  $("#c-vrm").onchange = guard(async (e) => {
    const f = e.target.files[0]; if (!f) return;
    await save();
    toast(`Uploading ${f.name}…`);
    const job = await api("POST", `/api/characters/${p.id}/model`, undefined, { body: f, headers: { "X-Filename": encodeURIComponent(f.name) } });
    watchJob(job, $("#c-import"), (j) => {
      if (j.status === "done") { toast("Model imported"); redrawChars(); } else toast("Import failed - see the log", true);
    });
  });
}

// Characters page: make a still preview of the character (pipeline/character_preview.py)
document.addEventListener("click", guard(async (e) => {
  const b = e.target.closest && e.target.closest("[data-char-preview]");
  if (!b) return;
  const job = await api("POST", `/api/characters/${b.dataset.charPreview}/preview`);
  watchJob(job, $("#char-prev-job"), (j) => {
    if (j.status === "done") { toast("Preview ready ✓"); redrawChars(); }
    else toast("Preview failed - see the log", true);
  });
}));
