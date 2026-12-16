"use strict";
/* Low Poly Studio - Editing pieces shared by Custom Video and the video editor: cast and shot lists, actor / model pickers. */

// ---- the rest of the cast ("+name verb" in the script, or the 🎭 field on a shot)
const eventsText = (evs) => (evs || []).map((e) => [e.who, e.do, e.from ? "from_" + e.from : "", e.to || ""].filter(Boolean).join(" ")).join(", ");
function parseEvents(text, marks) {
  const cat = META.catalog, out = [];
  for (const part of String(text || "").split(",")) {
    const w = part.trim().toLowerCase().replace(/^\+/, "").split(/\s+/).filter(Boolean);
    if (!w.length) continue;
    const who = w[0].replace(/[^a-z0-9_]/g, "").slice(0, 24);
    if (!who) continue;
    const e = { who, do: "enter" };
    for (const t of w.slice(1)) {
      if (cat.cast_verbs[t] || cat.anims[t]) e.do = t;
      else if (t.startsWith("from_") && cat.from_sides.includes(t.slice(5))) e.from = t.slice(5);
      else if (marks.includes(t)) e.to = t;
    }
    out.push(e);
  }
  return out;
}
function syncCast(ep) {   // keep ep.cast in step with who appears in the shots
  const used = new Set(ep.shots.flatMap((s) => (s.events || []).map((e) => e.who)));
  ep.cast = ep.cast || {};
  for (const w of used) if (!ep.cast[w]) ep.cast[w] = { looks: w.replace(/_/g, " ") };
  for (const w of Object.keys(ep.cast)) if (!used.has(w)) delete ep.cast[w];
  if (!Object.keys(ep.cast).length) delete ep.cast;
}
function drawCast(box, ep, onChange) {
  if (!box) return;
  syncCast(ep);
  const cast = ep.cast || {};
  const names = Object.keys(cast);
  box.innerHTML = names.length ? `<div class="cast-panel"><h4>🎭 Cast <span class="muted small">— others in the scene (people speak lines written as “Name: …”)</span></h4>
    ${names.map((n) => `<div class="row cast-row" data-who="${esc(n)}">
      <label style="flex:0 0 120px">Name<input type="text" disabled value="${esc(n)}"></label>
      <label style="flex:0 0 130px">Is a<select data-c="type"><option value="">auto</option>${options(["person", "thing"], cast[n].type || "", { person: "🧍 person", thing: "📦 thing" })}</select></label>
      <label style="flex:3">Looks like<input type="text" data-c="looks" placeholder="e.g. tall man, grey hair, blue suit / small red car" value="${esc(cast[n].looks || "")}"></label></div>`).join("")}
    <p class="muted small" style="margin:4px 0 0">People get a simple low-poly body coloured from the description; things are designed by the AI prop maker when the video renders (and saved to the prop library).</p></div>` : "";
  $$(".cast-row", box).forEach((row) => $$("[data-c]", row).forEach((inp) => inp.addEventListener("change", () => {
    const c = cast[row.dataset.who];
    if (inp.value) c[inp.dataset.c] = inp.value; else delete c[inp.dataset.c];
    if (inp.dataset.c === "looks") delete c.def;   // re-design it from the new description
    onChange();
  })));
}

function sceneOptions(ep, cur) {
  const cat = META.catalog;
  const base = cat.sets[ep.set]?.name || ep.set;
  let html = `<option value="">Same as the video (${esc(base)})</option>`;
  if (cur && String(cur).startsWith("new:")) html += `<option value="${esc(cur)}" selected>✨ New: ${esc(cur.slice(4))}</option>`;
  html += Object.entries(cat.sets).map(([id, s]) => `<option value="${esc(id)}" ${id === cur ? "selected" : ""}>${esc(s.name)}</option>`).join("");
  return html + `<option value="__new">✨ Make a new set…</option>`;
}
function fxOptions(s) {
  const cat = META.catalog;
  const cur = Array.isArray(s.particles) ? s.particles : (s.particles ? [s.particles] : null);
  let html = `<option value="__auto" ${cur === null ? "selected" : ""}>from the set</option><option value="" ${cur && !cur.length ? "selected" : ""}>none</option>`;
  if (cur && cur.length > 1) html += `<option value="${esc(cur.join(","))}" selected>${esc(cur.join(" + "))}</option>`;
  return html + Object.entries(cat.particles || {}).map(([k, v]) => `<option value="${k}" ${cur && cur.length === 1 && cur[0] === k ? "selected" : ""}>✨ ${esc(v)}</option>`).join("");
}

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
function speakerPicker(ep, s) {
  const who = speakersOf(ep);
  if (who.length < 2) return "";
  return `<label>Says it<select data-k="speaker">${options(who, s.speaker || who[0], Object.fromEntries(who.map((c) => [c, titleCase(c)])))}</select></label>`;
}
// with more than one main character: what the others do while someone talks, and a two-shot of everyone
function othersPicker(ep, s, anims) {
  if (!(ep.co_stars || []).length) return "";
  const still = anims.filter((a) => !META.catalog.anims[a]?.moves && !["float_up", "land", "fall", "float"].includes(a));
  return `<div class="row"><label>The others while this is said<select data-k="listen">${options(["", ...still], s.listen || "",
      { "": "listen (idle, turned to the speaker)" })}</select></label>
    <label class="check" style="align-self:flex-end"><input type="checkbox" data-k="both" ${s.both ? "checked" : ""}> Everyone in the frame</label></div>`;
}

function drawShots(box, ep, marks, onChange) {
  const cat = META.catalog;
  const anims = Object.keys(cat.anims);
  box.innerHTML = ep.shots.map((s, i) => {
    const multi = Array.isArray(s.actions);
    const smarks = !s.set ? marks : (cat.sets[s.set]?.marks || ["center", "front", "left", "right", "back"]);
    const act = s.action || "idle";
    const moves = cat.anims[act]?.moves;
    const emo = s.voice?.exaggeration ?? "";
    return `<div class="shot" data-i="${i}">
      <div class="head"><span class="num">${i + 1}</span>
        <input type="text" data-k="line" placeholder="What she says (optional)" value="${esc(s.line || "")}">
        <div class="tools"><button data-do="up" title="Move up">↑</button><button data-do="down" title="Move down">↓</button>
        <button data-do="dup" title="Duplicate">⧉</button><button data-do="del" title="Delete">✕</button></div></div>
      <div class="row">
        <label>Camera<select data-k="camera">${options(Object.keys(cat.cameras), s.camera || "medium")}</select></label>
        <label>Camera move<select data-k="move">${options(Object.keys(cat.moves), s.move || "static")}</select></label>
        ${multi ? `<label>Action<input type="text" disabled value="${esc(s.actions.map((a) => a.anim).join(" → "))} (JSON)"></label>`
                : `<label>Action<select data-k="action">${options(anims, act)}</select></label>`}
        ${!multi && moves ? `<label>To<select data-k="to">${options(smarks, s.to || smarks[0])}</select></label>` : ""}
        ${speakerPicker(ep, s)}
        <label>Light<select data-k="light">${options(["", ...Object.keys(cat.lights || {})], s.light || "", { "": "no change", ...(cat.lights || {}) })}</select></label>
        <label>Scene<select data-k="set">${sceneOptions(ep, s.set || "")}</select></label>
        <label>Effects<select data-k="particles">${fxOptions(s)}</select></label>
        <label>Expression<select data-k="expression"><option value="">auto</option>${options(cat.expressions, s.expression || "")}</select></label>
        <label>Face<select data-k="face"><option value="">auto</option>${options(cat.facing, s.face || "")}</select></label>
        <label>Seconds<input type="number" data-k="duration" min="0.5" step="0.5" placeholder="auto" value="${esc(s.duration ?? "")}"></label>
        <label>Voice emotion<select data-k="emotion"><option value="">auto</option>${options(["0.3", "0.5", "0.7", "0.9", "1"], String(emo), { "0.3": "calm", "0.5": "normal", "0.7": "lively", "0.9": "intense", "1": "max" })}</select></label>
        <label>Sound effect<select data-k="sfx"><option value="__auto" ${"sfx" in s ? "" : "selected"}>auto</option><option value="" ${s.sfx === "" ? "selected" : ""}>none</option>${options(Object.keys(META.sfx).filter((k) => META.sfx[k].kind === "oneshot"), typeof s.sfx === "string" ? s.sfx : "", Object.fromEntries(Object.entries(META.sfx).map(([k, v]) => [k, "🔊 " + v.label])))}</select></label>
      </div>
      ${othersPicker(ep, s, anims)}
      <label class="others" title="Show something else instead of her - her line plays over it">📷 Cutaway <span class="muted small">(show this instead of her, e.g. "a plane flying past" - leave empty to show her)</span><input type="text" data-k="cutaway" placeholder="e.g. ants marching, a meteor falling" value="${esc(s.cutaway || "")}"></label>
      <label class="others" title="Who else is in this shot and what they do, e.g. mom enter, car crash_in from_left">🎭 Others in this shot <span class="muted small">(name + what they do: enter, exit, crash_in, fall, fly_by, appear, vanish, or an action like wave)</span><input type="text" data-k="events" placeholder="e.g. mom enter, car crash_in from_left" value="${esc(eventsText(s.events))}"></label></div>`;
  }).join("") || '<p class="muted">No shots yet - write or generate a script above and press “Direct shots”, or add one.</p>';

  $$(".shot", box).forEach((el) => {
    const i = +el.dataset.i, s = ep.shots[i];
    $$("[data-k]", el).forEach((inp) => inp.addEventListener("change", async () => {
      const k = inp.dataset.k, val = inp.value;
      if (k === "emotion") { s.voice = s.voice || {}; if (val) s.voice.exaggeration = Number(val); else delete s.voice.exaggeration; if (!Object.keys(s.voice).length) delete s.voice; }
      else if (k === "duration") { if (val) s.duration = Number(val); else delete s.duration; }
      else if (k === "sfx") { delete s.sfx_auto; if (val === "__auto") delete s.sfx; else s.sfx = val; }
      else if (k === "particles") { if (val === "__auto") delete s.particles; else s.particles = val ? val.split(",") : []; }
      else if (k === "set") {
        let v = val;
        if (v === "__new") { const idea = await uiPrompt("✨ New place for this shot", { label: "Describe the place - a new set is made for it when the video renders", placeholder: "e.g. falling through the clouds, on the moon", ok: "Use this place" }); v = idea ? "new:" + idea : (s.set || ""); }
        // the scene carries on to the following shots that were in the same place
        const old = s.set || "";
        for (let j = i; j < ep.shots.length; j++) { if (j > i && (ep.shots[j].set || "") !== old) break; if (v) ep.shots[j].set = v; else delete ep.shots[j].set; }
        drawShots(box, ep, marks, onChange); onChange(); return;
      }
      else if (k === "events") { const ev = parseEvents(val, marks); if (ev.length) s.events = ev; else delete s.events; syncCast(ep); }
      else if (k === "both") { if (inp.checked) s.both = true; else delete s.both; }
      else if (k === "speaker") { if (!val || val === mainId(ep)) delete s.speaker; else s.speaker = val; }
      else if (val === "") delete s[k];
      else s[k] = val;
      if (k === "action") { if (META.catalog.anims[val]?.moves) s.to = s.to || marks[0]; else delete s.to; drawShots(box, ep, marks, onChange); }
      onChange();
    }));
    $$("[data-do]", el).forEach((b) => b.addEventListener("click", () => {
      const d = b.dataset.do;
      if (d === "del") ep.shots.splice(i, 1);
      if (d === "dup") ep.shots.splice(i + 1, 0, JSON.parse(JSON.stringify(s)));
      if (d === "up" && i > 0) [ep.shots[i - 1], ep.shots[i]] = [ep.shots[i], ep.shots[i - 1]];
      if (d === "down" && i < ep.shots.length - 1) [ep.shots[i + 1], ep.shots[i]] = [ep.shots[i], ep.shots[i + 1]];
      drawShots(box, ep, marks, onChange); onChange();
    }));
  });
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

// pick one of the imported models (Custom Video's "who appears" cards): resolves to its id, or null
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
