"use strict";
/* Low Poly Studio - Characters page: who they are (this file), what they wear (closet.js), her room and her cat (pageRoom). */

/* ------------------------------------------------------------------ CHARACTERS */
// Her room and her cat: settings, the same for all characters (their rows live in settings.js: S_TABS.room)
async function pageRoom() {
  const st = await api("GET", "/api/settings");
  if (location.hash !== "#characters/room") return;
  app.innerHTML = `${charTabs()}<div class="room-page"><p class="muted">${esc(S_INFO.room)}</p><div class="panel" id="room-rows">${settingGroups(st, S_TABS.room[1])}</div>${SAVE_BAR}</div>`;
  bindSaveBar(st);
  bindSettings(st, $("#room-rows"));
}

async function pageCharacters() {
  if (location.hash === "#characters/room") return pageRoom();
  if (location.hash === "#characters/closet") return pageCloset();
  const chars = (await api("GET", "/api/characters")).map((c) => ({ ...c, id: c.profile.id, name: c.profile.name }));
  if (location.hash !== "#characters") return;
  CHAR_NEWS = false;
  CHAR_SEL = CHAR_SEL && chars.some((c) => c.id === CHAR_SEL) ? CHAR_SEL : (chars.find((c) => c.active) || chars[0])?.id;
  const c = chars.find((x) => x.id === CHAR_SEL);
  app.innerHTML = `${charTabs()}<div class="cl-cols"><div class="cl-left">${whoHtml(chars, chars.find((x) => x.active)?.id)}
      ${c ? stageHtml(c, c.picture, c.name) : '<p class="muted">Make your first character, then give them a model from VRoid Studio.</p>'}
      ${c?.base && c.outfit && !c.picture ? dressHtml(c, "data-dress") : ""}
      <div class="btns">${c && !c.active ? '<button id="activate">Make them the main character</button>' : ""}<button id="new-char">➕ New character</button></div></div>
    <div id="char-edit"></div></div>`;
  $$("[data-who]").forEach((b) => b.onclick = async () => {
    if (b.dataset.who === CHAR_SEL || (unsaved() && !(await uiConfirm("You have changes that aren't saved. If you leave now, they're gone.", { title: "Leave without saving?", ok: "Leave anyway", danger: true })))) return;
    CHAR_SEL = b.dataset.who; pageCharacters();
  });
  $("#new-char").onclick = guard(async () => {
    const name = await uiPrompt("New character", { label: "Character name", placeholder: "e.g. Puppygirl", ok: "Create" });
    if (!name) return;
    const id = name.toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "");
    if (!id) return;
    if (chars.some((x) => x.id === id)) throw new Error("That character already exists");
    if (c && unsaved()) await c.save();
    await api("PUT", `/api/characters/${id}`, { name, about: "", voice: {}, tail: false, camera_scale: 0.72 });
    await refreshMeta();
    CHAR_SEL = id; redrawChars();
  });
  if (c) drawCharacter(c);
  if ($("[data-dress]")) $("[data-dress]").onclick = guard(async (e) => {
    const b = e.currentTarget;
    await c.save();
    await busy(b, "Fitting…", () => api("POST", `/api/characters/${c.id}/preview`));
    redrawChars();
  });
}

// a finished job never redraws the other tabs: they may hold changes not saved yet
const redrawChars = () => (location.hash === "#characters" ? pageCharacters() : undefined);
// ...nor this one while something is typed: what's new shows after the next Save
let CHAR_NEWS = false;               // something new waits behind unsaved changes: the Save bar says so
const redrawCharsCalmly = () => {
  if (!unsaved()) return redrawChars();
  CHAR_NEWS = true;
  unsaved();                         // (writes the bar's line again)
};

function modelDetails(info) {
  const r = info.report;
  if (!info.has_model || !r) return `<p class="muted small">${info.has_model ? "No details kept for this model." : "No model yet."}</p>`;
  return `<dl class="kv"><dt>Made from</dt><dd>${esc(r.source)}</dd><dt>File</dt><dd class="mono">${esc(info.profile.model)}</dd>
    <dt>Height</dt><dd>${r.height_m} m</dd><dt>Triangles</dt><dd>${(r.tris || 0).toLocaleString()}</dd>
    <dt>Ear bones</dt><dd class="${r.ears.length ? "" : "warn"}">${r.ears.length ? esc(r.ears.join(", ")) : "none, so the ears won't move"}</dd>
    <dt>Tail bones</dt><dd>${r.tail_bones.length ? esc(r.tail_bones.join(", ")) : "none"}</dd>
    <dt>Faces</dt><dd class="${r.has_expressions ? "" : "warn"}">${r.has_expressions ? `${r.face_shapes} shapes` : `${r.face_shapes} shapes, but none of VRoid's expressions`}</dd></dl>`;
}
const stampText = (s) => new Date(+s.slice(0, 4), s.slice(4, 6) - 1, +s.slice(6, 8), +s.slice(9, 11), +s.slice(11, 13)).toLocaleString([], { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });

// only the user can say it: asked once for a model, the profile keeps the answer
const askHtml = `<p class="muted small">A base is a body without clothes. It is never shown like that: the Closet dresses it.</p>
  <div class="btns"><button type="button" data-clothes="1">It has clothes</button><button type="button" data-clothes="">It's a base</button></div>`;
function clothesHtml(info, name) {
  if (!info.closet) return '<p class="muted">The closet isn\'t there yet.</p>';
  if (!info.has_model) return `<p class="muted">${name} needs a model first: see Body.</p>`;
  if (info.base === null) return `<p class="muted">I can't tell whether this model wears clothes.</p>${info.ask ? askHtml : ""}`;
  if (!info.base) return `<p class="muted">They are part of ${name}'s model. With a base model you can change them in the Closet.</p>`;
  return `<div class="cl-row"><span id="c-wears">${info.outfit ? "" : "Base model, needs an outfit"}</span><a class="btn" href="#characters/closet">Change clothes</a></div>`;
}

// a new model that waits: seen dressed first, then used or not
function newModelHtml(info, name) {
  const n = info.new;
  if (!n) return "";
  const keep = '<button type="button" data-new="keep">Keep the old one</button>';
  return `<section class="cl-sec cl-newbody"><h3>New model for ${name}</h3>
    ${n.state === "ready" ? `<div class="cl-stage"><img src="${esc(n.picture)}" alt="${name} with the new model"></div>
        <p class="muted">Videos use the old one until you choose.</p><div class="btns"><button type="button" class="primary" data-new="use">Use this one</button>${keep}</div>`
      : n.state === "ask" ? `<p>I can't tell whether this model wears clothes.</p>${askHtml}<div class="btns">${keep}</div>`
      : n.state === "drawing" ? `<p class="muted">${n.base ? "Dressing it and taking a picture…" : "Taking a picture…"} Videos use the old one meanwhile.</p>`
      : `<p class="warn">It couldn't be shown${n.why ? `: ${esc(n.why)}` : "."}</p><div class="btns"><button type="button" data-new="again">Try again</button>${keep}</div>`}</section>`;
}

function drawCharacter(info) {
  const p = JSON.parse(JSON.stringify(info.profile)), name = esc(p.name);
  p.voice = p.voice || {};
  const box = $("#char-edit"), noPreview = !info.has_model || info.base === null || (info.base && !info.outfit);
  box.innerHTML = `${newModelHtml(info, name)}
    <section class="cl-sec"><h3>Clothes</h3>${clothesHtml(info, name)}</section>
    <section class="cl-sec"><h3>About</h3>
      <label>Name<input type="text" id="c-name" value="${name}"></label>
      <label>What ${name} is like. The writer reads this.<textarea id="c-about" rows="4" placeholder="Personality, habits, favourite words">${esc(p.about || "")}</textarea></label></section>
    <section class="cl-sec"><h3>Voice</h3><div id="c-voice"></div>
      <div class="cl-say"><label>Say something<input type="text" id="c-say" value="Hi! I'm ${name}. Nice to meet you!"></label><button id="c-test">🔊 Listen</button></div>
      <div id="c-voice-job"></div></section>
    <section class="cl-sec"><h3>Body</h3>
      <div class="cl-row"><span>${!info.has_model ? "No model yet. Videos use a simple stand-in." : info.base ? "Base model, always dressed from the closet" : info.base === false ? "Model with its own clothes" : "Has a model"}</span>
        ${info.closet ? `<label class="btn cl-file"><input type="file" accept=".vrm" id="c-vrm">${info.has_model ? "Replace model" : "Add a model"}</label>` : ""}</div>
      <p class="muted small">${!info.closet ? "Models can be added once the closet is there: until then the studio can't tell whether one has clothes."
        : `A .vrm file from VRoid Studio (Export → VRM).${info.has_model ? " You see the new one first, and the one from before is kept." : ""}`}</p>
      <div id="c-import"></div>
      ${info.earlier.length ? `<details class="cl-more"><summary>Put an earlier model back</summary>${info.earlier.map((s) => `<div class="cl-row"><span>Used until ${esc(stampText(s))}</span><button type="button" data-earlier="${esc(s)}">↩ Put back</button></div>`).join("")}</details>` : ""}</section>
    <details class="cl-more cl-sec"><summary>More: camera distance, tail, picture, model details, delete</summary>
      <label>Camera distance (smaller = closer)<input type="number" id="c-cam" step="0.02" min="0.4" max="1.5" value="${esc(p.camera_scale ?? 0.72)}"></label>
      <div class="row"><label class="check"><input type="checkbox" id="c-tail" ${p.tail ? "checked" : ""}> Add a simple tail</label>
        <label class="check"><input type="checkbox" id="c-tailtip" ${p.tail_tip ? "checked" : ""}> White tip</label>
        <label>Tail colour<input type="color" id="c-tailcol" value="${esc(p.tail_color || "#c9aed8")}"></label></div>
      <h4>Picture</h4>
      <div class="cl-row"><span class="muted">${noPreview ? (!info.has_model ? "Needs a model first" : info.base ? "Base model, needs an outfit" : "I can't tell whether this model wears clothes.") : info.base ? `Fits what ${name} wears again and takes new pictures.` : "The picture of them in the studio."}</span>
        <button type="button" data-char-preview="${esc(p.id)}" ${noPreview ? "disabled" : ""}>🖼 ${info.picture ? "Make a new one" : "Make one"}</button></div>
      <div id="char-prev-job"></div>
      <h4>Model details</h4>${modelDetails(info)}
      <h4>Delete</h4>
      <div class="cl-row"><span class="muted">${info.active ? "This is the main character. Make another one the main character first." : `Moves ${name} to the trash.`}</span>
        <button id="c-delete" class="danger" ${info.active ? "disabled" : ""}>🗑 Delete</button></div></details>
    <div class="s-savebar" id="c-bar"><span class="s-state" id="c-state"></span><button class="primary" id="c-save">💾 Save</button></div>`;

  if (info.base && info.outfit) api("GET", "/api/closet").then((d) => { const el = $("#c-wears", box); if (el) el.textContent = d.outfits.find((o) => o.id === info.outfit)?.name || "Base model, needs an outfit"; }, () => {});
  const collect = () => ({
    ...p, name: $("#c-name", box).value.trim() || p.id, about: $("#c-about", box).value, tail: $("#c-tail", box).checked,
    tail_color: $("#c-tailcol", box).value, tail_tip: $("#c-tailtip", box).checked, camera_scale: Number($("#c-cam", box).value) || 0.72,
  });
  let was;
  const state = () => {
    const on = JSON.stringify(collect()) !== was;
    $("#c-bar", box).classList.toggle("dirty", on);
    $("#c-state", box).textContent = on ? (CHAR_NEWS ? "● Unsaved changes. Save to see what's new" : "● Unsaved changes") : "✓ All changes saved";
    return on;
  };
  voiceEditor($("#c-voice"), p.voice, () => state(), { charId: p.id });
  was = JSON.stringify(collect());                 // (after the voice box filled in its defaults)
  state();
  UNSAVED = () => $("#c-bar") && box.isConnected && state();
  box.addEventListener("input", state);
  box.addEventListener("change", state);
  const save = info.save = async () => { const now = collect(); await api("PUT", `/api/characters/${p.id}`, now); was = JSON.stringify(now); if (box.isConnected) state(); };
  $("#c-save").onclick = guard(async () => { await save(); await refreshMeta(); toast("Character saved"); redrawCharsCalmly(); });
  $("#c-delete").onclick = guard(async () => {
    if (!(await uiConfirm(`${p.name}, their model, pictures, earlier models and voice move to the trash folder (assets/characters/.trash). Finished videos stay. A video made again without them uses the main character.`,
      { title: `Delete ${p.name}?`, ok: "🗑 Delete", danger: true }))) return;
    const r = await api("DELETE", `/api/characters/${p.id}`);
    await refreshMeta();
    CHAR_SEL = null;
    toast(`${p.name} moved to the trash (${r.moved.length} files)`);
    redrawChars();
  });
  if ($("#activate")) $("#activate").onclick = guard(async () => { await save(); await api("POST", `/api/characters/${p.id}/activate`); await refreshMeta(); toast(`${p.name} is the main character now`); redrawChars(); });
  $("#c-test").onclick = guard(async () => {
    await save();
    const job = await api("POST", `/api/characters/${p.id}/say`, { text: $("#c-say").value });
    watchJob(job, $("#c-voice-job"), (j) => {
      if (j.status === "done") $("#c-voice-job")?.insertAdjacentHTML("beforeend", `<audio controls autoplay src="${esc(j.result.audio)}" style="width:100%;margin-top:8px"></audio>`);
    });
  });
  for (const job of [info.new?.job, info.fitting]) if (job) followFit(job, redrawCharsCalmly);
  $$("[data-clothes]", box).forEach((b) => b.onclick = guard(async () => {
    await save();
    await busy(b, "One moment…", () => api("POST", `/api/characters/${p.id}/clothes`, { clothes: !!b.dataset.clothes }));
    redrawChars();
  }));
  $$("[data-new]", box).forEach((b) => b.onclick = guard(async () => {
    await save();
    await busy(b, "One moment…", () => api("POST", `/api/characters/${p.id}/new`, { do: b.dataset.new }));
    if (b.dataset.new !== "again") toast(b.dataset.new === "use" ? `${p.name} has the new model. The old one is under Body.` : "The old model stays");
    redrawChars();
  }));
  if ($("#c-vrm")) $("#c-vrm").onchange = guard(async (e) => {
    const f = e.target.files[0]; if (!f) return;
    e.target.value = "";                            // the same file can be picked again
    await save();
    toast(`Uploading ${f.name}…`);
    const job = await api("POST", `/api/characters/${p.id}/model`, undefined, { body: f, headers: { "X-Filename": encodeURIComponent(f.name) } });
    watchJob(job, $("#c-import"), (j) => {
      if (j.status === "done") { toast(j.result?.waits ? "The new model is in. You see it here first" : "Model added"); redrawCharsCalmly(); }
      else toast("The model couldn't be added. The one from before is still in use.", true);
    });
  });
  $$("[data-earlier]", box).forEach((b) => b.onclick = guard(async () => {
    await save();
    await busy(b, "Putting back…", () => api("POST", `/api/characters/${p.id}/earlier`, { stamp: b.dataset.earlier }));
    toast("The earlier model is back. The one you had is in this list now.");
    redrawChars();
  }));
}

// More → Picture: a still of the character (pipeline/character_preview.py), or for a base the pictures of what they wear
document.addEventListener("click", guard(async (e) => {
  const b = e.target.closest && e.target.closest("[data-char-preview]");
  if (!b) return;
  const job = await api("POST", `/api/characters/${b.dataset.charPreview}/preview`);
  watchJob(job, $("#char-prev-job"), (j) => {
    if (j.status === "done") { toast("The picture is ready"); redrawCharsCalmly(); }
    else toast("No new picture. The job panel says why.", true);
  });
}));
