/* Assets, actors: the extra people for scenes (pipeline/actors.py, web/actors_web.py).
   Main characters are not here - they live on the Characters page. Loaded after app.js (uses its helpers). */
const ACT_KIND = { generic: "Body (the studio's own)", rigged: "Rigged model", imported: "Imported model" };
const ACT_KIND_SHORT = { generic: "Body", rigged: "Rigged", imported: "Imported" };
const ACT_LOOK = [["hair", "Hair"], ["skin", "Skin"], ["dress", "Top"], ["pants", "Trousers"], ["shoes", "Shoes"]];
const ACT_DEFAULT_LOOK = { hair: "#3a2d2a", skin: "#ffdcc6", dress: "#4a6fa5", pants: "#2b2f3a", shoes: "#2a2226" };
const ACT_ROLES = ["store clerk", "customer", "waiter", "teacher", "office worker", "police officer", "doctor",
  "chef", "delivery driver", "passer-by", "neighbour", "security guard"];
let AC_Q = "", AC_FILTER = "all";

// a simple standing figure in the actor's colours - the picture of a generic body
function actorFigure(look) {
  const L = { ...ACT_DEFAULT_LOOK, ...(look || {}) };
  return `<svg viewBox="0 0 60 120" width="84" height="168" aria-hidden="true" style="filter:drop-shadow(0 6px 8px rgba(0,0,0,.35))">
    <ellipse cx="30" cy="114" rx="16" ry="3.5" fill="#000" opacity=".25"/>
    ${L.skirt ? `<rect x="23" y="60" width="5" height="44" rx="2.5" fill="${esc(L.skin)}"/><rect x="32" y="60" width="5" height="44" rx="2.5" fill="${esc(L.skin)}"/>
    <path d="M17 56 L43 56 L48 80 L12 80Z" fill="${esc(L.dress)}"/>` : `<rect x="22" y="58" width="7" height="46" rx="3" fill="${esc(L.pants)}"/>
    <rect x="31" y="58" width="7" height="46" rx="3" fill="${esc(L.pants)}"/>`}
    <ellipse cx="25.5" cy="106" rx="5" ry="3" fill="${esc(L.shoes)}"/>
    <ellipse cx="34.5" cy="106" rx="5" ry="3" fill="${esc(L.shoes)}"/>
    <rect x="16" y="34" width="28" height="30" rx="8" fill="${esc(L.dress)}"/>
    <rect x="9" y="36" width="8" height="26" rx="4" fill="${esc(L.dress)}"/>
    <rect x="43" y="36" width="8" height="26" rx="4" fill="${esc(L.dress)}"/>
    <circle cx="13" cy="64" r="3.5" fill="${esc(L.skin)}"/>
    <circle cx="47" cy="64" r="3.5" fill="${esc(L.skin)}"/>
    <rect x="26" y="26" width="8" height="10" fill="${esc(L.skin)}"/>
    <circle cx="30" cy="18" r="13" fill="${esc(L.skin)}"/>
    ${L.skirt ? `<path d="M15 34 Q12 6 30 4 Q48 6 45 34 L41 34 Q42 12 30 10 Q18 12 19 34Z" fill="${esc(L.hair)}"/>` : `<path d="M16 18 Q16 3 30 4 Q44 3 44 18 Q40 9 30 9 Q20 9 16 18Z" fill="${esc(L.hair)}"/>`}
  </svg>`;
}

function actorPicture(a) {
  if (a.kind === "generic" || !a.picture) return actorFigure(a.card_look || a.look);
  return `<img src="${esc(a.picture)}" alt="" loading="lazy">`;
}

// a rigged model nobody can tell about: a stand-in plays in videos until the user says it (the same question as on Characters)
const actorAsk = (a) => (a?.ask ? `<div class="ac-ask"><p class="muted">I can't tell whether this model wears clothes. Until you say it, a stand-in plays.</p>${askHtml}</div>` : "");
const bindActorAsk = (root, a, after) => $$("[data-clothes]", root).forEach((b) => {
  b.onkeydown = (e) => e.stopPropagation();               // (the card around it opens on Enter)
  b.onclick = guard(async (e) => {
    e.stopPropagation();
    await busy(b, "One moment…", () => api("POST", `/api/actors/${a.id}/clothes`, { clothes: !!b.dataset.clothes }));
    toast(b.dataset.clothes ? "Saved. The picture follows in a minute" : "Saved. It is dressed from the closet in videos");
    await after();
  });
});

function assetsActors(box, data) {
  const filters = { all: "All", generic: "Bodies", rigged: "Rigged", imported: "Imported" };
  const keep = (a) => (!AC_Q || `${a.name} ${a.role} ${a.description}`.toLowerCase().includes(AC_Q.toLowerCase()))
    && (AC_FILTER === "all" || a.kind === AC_FILTER);
  box.innerHTML = `
    <div class="asset-toolbar">
      <div class="search"><span>🔍</span><input type="text" id="ac-q" placeholder="Search actors…" value="${esc(AC_Q)}"></div>
      <div class="chips-row">${Object.entries(filters).map(([k, v]) => `<button class="chip-btn ${k === AC_FILTER ? "on" : ""}" data-af="${k}">${v}</button>`).join("")}</div>
      <button class="primary" id="ac-new">＋ New actor</button>
      <span class="muted small" id="ac-count"></span>
    </div>
    <p class="muted small" style="margin:0 0 10px">Actors play the extra people in scenes: a store clerk behind the counter, a customer, a passer-by.
      A scene that names one (<code>+clerk</code>, <code>+store clerk</code>) gets the actor whose role matches. Anyone no role fits is played by
      <b>Generic male</b> or <b>Generic female</b> in a random look and voice of their own; your imported people only play people who don't speak. Main characters live on the Characters page.</p>
    <div id="ac-grid"></div>`;
  const draw = () => {
    const list = data.actors.filter(keep);
    $("#ac-count").textContent = `${list.length} of ${data.actors.length}`;
    const card = (a) => `<div class="asset-card" tabindex="0" data-ac="${esc(a.id)}" title="${esc(a.description)}">
        <div class="asset-thumb checker">${actorPicture(a)}</div>
        <div class="asset-info"><div class="asset-name">${esc(a.name)}</div>
          <div class="asset-meta">${a.regular ? '<span class="chip" title="A regular: offered on the Create page">⭐</span>' : ""}<span class="chip">${esc(a.builtin ? "random look" : a.role || "no role")}</span><span class="chip dim">${a.builtin ? "Built in" : ACT_KIND_SHORT[a.kind] || a.kind}</span></div></div></div>`;
    // generic actors (the studio body in any colours) first, in their own group - they stand in when no role fits
    const generic = list.filter((a) => a.kind === "generic"), others = list.filter((a) => a.kind !== "generic");
    const group = (title, sub, items) => items.length ? `<h4 class="ac-group">${title} <span class="muted small">${sub}</span></h4><div class="asset-grid">${items.map(card).join("")}</div>` : "";
    $("#ac-grid").innerHTML = (group("🧍 Generic actors", "- the studio's body; Generic male / female play anyone no role fits, each in a random look", generic)
      + group("🎭 Your models", "- rigged and imported characters", others))
      || `<div class="empty"><div class="empty-ic">🧍</div><p>${data.actors.length ? "Nothing matches." : "No actors yet."}</p></div>`;
    $$("[data-ac]", $("#ac-grid")).forEach((card) => {
      const who = data.actors.find((x) => x.id === card.dataset.ac), open = () => actorEditor(who, data);
      if (who.ask) $(".asset-info", card).insertAdjacentHTML("beforeend", actorAsk(who));
      bindActorAsk(card, who, () => pageAssets("actors"));
      card.onclick = open;
      card.onkeydown = (e) => { if (e.key === "Enter") open(); };
    });
  };
  $("#ac-q").oninput = (e) => { AC_Q = e.target.value; draw(); };
  $("#ac-new").onclick = () => actorEditor(null, data);
  $$("[data-af]", box).forEach((b) => b.onclick = () => { AC_FILTER = b.dataset.af; $$("[data-af]", box).forEach((x) => x.classList.toggle("on", x === b)); draw(); });
  draw();
}

// the create / edit dialog: name, role, description, and what the body is made of
function actorEditor(a, data) {
  const cur = a ? { ...a } : { name: "", role: "", description: "", personality: "", regular: true, kind: "generic", height: 1.0, look: {} };
  const look = { ...ACT_DEFAULT_LOOK, ...(cur.look || {}) };
  let model = cur.kind === "rigged" ? cur.model : cur.kind === "imported" ? cur.model_id : "";
  const firstModel = model;
  let madeId = a && !a.builtin ? a.id : null;     // a new actor is saved before its VRoid upload
  // the default voice (Eric) = automatic; shortcut: picking exactly that voice by hand also reads as automatic
  const AUTO_VOICE = "en-US-EricNeural";
  const vIn = cur.voice || {};
  const ownVoice = !!vIn.engine && !(vIn.engine === "edge" && vIn.name === AUTO_VOICE && (vIn.rate || "+0%") === "+0%"
    && (vIn.pitch || "+0Hz") === "+0Hz" && !vIn.shift);
  const voice = ownVoice ? { ...vIn } : { engine: "edge", name: "en-US-JennyNeural" };
  const voiceOut = (m) => $("#ae-ownvoice", m).checked ? voice : { engine: "edge", name: AUTO_VOICE, rate: "+0%", pitch: "+0Hz" };
  const kindOf = () => $("#ae-kind").value;
  const body = `<div style="display:flex;gap:16px;flex-wrap:wrap;align-items:flex-start">
      <div style="flex:0 0 150px"><div id="ae-pic" class="asset-thumb checker" style="width:150px;border-radius:12px"></div></div>
      <div style="flex:1 1 280px;min-width:240px">
        <label class="modal-field">Name<input type="text" id="ae-name" value="${esc(cur.name)}" placeholder="Store clerk"></label>
        <label class="modal-field">Role <span class="muted">(what they are - cast names are matched against it)</span>
          <input type="text" id="ae-role" list="ae-roles" value="${esc(cur.role)}" placeholder="store clerk">
          <datalist id="ae-roles">${ACT_ROLES.map((r) => `<option value="${esc(r)}">`).join("")}</datalist></label>
        <label class="modal-field">About <span class="muted">(how they look and act - the script AI reads this)</span>
          <textarea rows="2" id="ae-desc">${esc(cur.description)}</textarea></label>
        <label class="modal-field">Personality <span class="muted">(how they talk and act - e.g. grumpy, says "back in my day")</span>
          <input type="text" id="ae-pers" value="${esc(cur.personality || "")}" placeholder="cheerful, always hungry"></label>
        <label class="modal-field">Catchphrase <span class="muted">(said once in each video they're in)</span>
          <input type="text" id="ae-catch" value="${esc(cur.catchphrase || "")}" placeholder="Back in my day..."></label>
        <label class="modal-field">Running gag <span class="muted">(the writer works it in)</span>
          <input type="text" id="ae-gag" value="${esc(cur.gag || "")}" placeholder="always losing her glasses"></label>
        ${(cur.history || []).length ? `<details class="small"><summary>💬 What they said last (the writer can call back to it)</summary>${cur.history.slice().reverse().map((h) =>
          `<div class="muted small"><b>${esc(h.title || "")}</b>: “${esc((h.lines || []).join(" / "))}”</div>`).join("")}</details>` : ""}
        ${a && a.builtin ? "" : `<label class="check"><input type="checkbox" id="ae-reg" ${cur.regular ? "checked" : ""}> ⭐ Regular - offered on the Create page, and the script writer brings them back</label>`}
        <div class="modal-field"><b>🎙 Voice</b>
          <label class="check"><input type="checkbox" id="ae-ownvoice" ${ownVoice ? "checked" : ""}> Choose their voice myself</label>
          <p class="muted small" id="ae-autovoice" ${ownVoice ? "hidden" : ""}>Automatic: a man's, woman's, child's or older voice picked from their name and role.</p>
          <div id="ae-voice" ${ownVoice ? "" : "hidden"}></div>
          <div class="row" style="margin-top:6px"><input type="text" id="ae-say" data-nosave value="Hi! This is how I sound." style="flex:1">
            <button id="ae-test" type="button">🔊 Test voice</button></div>
          <div id="ae-voicejob"></div></div>
        <label class="modal-field">Kind<select id="ae-kind">${Object.entries(ACT_KIND).map(([k, v]) =>
          `<option value="${k}" ${k === cur.kind ? "selected" : ""}>${v}</option>`).join("")}</select></label>
      </div></div>
    <div id="ae-box" style="margin-top:12px"></div>`;
  openModal({
    title: a ? `🧍 ${a.name}` : "🧍 New actor", wide: true, body, changed: (typed) => typed() || model !== firstModel,
    buttons: [
      { label: "Cancel", value: null },
      ...(a && !a.builtin ? [{ label: "🗑 Delete", danger: true, closes: false, left: true, onClick: async (m, close) => {
        if (!(await uiConfirm(`Delete the actor “${a.name}”? It goes to the trash.`, { title: "Delete actor", ok: "🗑 Delete", danger: true }))) return false;
        await api("DELETE", `/api/actors/${a.id}`);
        toast("Actor deleted");
        close(null);
        pageAssets("actors");
        return false;
      } }] : []),
      { label: "💾 Save", primary: true, onClick: async (m) => {
        const val = (id) => ($(`#${id}`, m)?.value ?? "").trim();
        const kind = kindOf();
        const payload = { name: val("ae-name"), role: val("ae-role"), description: val("ae-desc"), kind,
          personality: val("ae-pers"), regular: !!$("#ae-reg", m)?.checked, catchphrase: val("ae-catch"), gag: val("ae-gag"),
          height: kind === "generic" ? Number(val("ae-height") || 1) : (cur.height || 1), look: {}, voice: voiceOut(m) };
        if (kind === "generic") ACT_LOOK.forEach(([k]) => { payload.look[k] = val(`ae-c-${k}`); });
        if (kind === "rigged") payload.model = model;
        if (kind === "imported") payload.model_id = model;
        const saved = madeId ? await api("PUT", `/api/actors/${madeId}`, payload) : await api("POST", "/api/actors", payload);
        toast(`Saved ${saved.name} ✓`);
        pageAssets("actors");
        return true;
      } },
    ],
    onOpen: (m) => {
      voiceEditor($("#ae-voice", m), voice, () => {}, madeId ? { uploadUrl: `/api/actors/${madeId}/voice-ref` }
        : { noUpload: "Save the actor first, then open it again to upload a reference voice." });
      $("#ae-ownvoice", m).onchange = (e) => { $("#ae-voice", m).hidden = !e.target.checked; $("#ae-autovoice", m).hidden = e.target.checked; };
      $("#ae-test", m).onclick = guard(async () => {
        const look2 = {};
        ACT_LOOK.forEach(([k]) => { look2[k] = $(`#ae-c-${k}`, m)?.value || look[k]; });
        const job = await api("POST", "/api/actors/say", { text: $("#ae-say", m).value, voice: voiceOut(m),
          name: $("#ae-name", m).value, role: $("#ae-role", m).value, kind: kindOf(), look: look2 });
        watchJob(job, $("#ae-voicejob", m), (j) => {
          if (j.status === "done") $("#ae-voicejob", m).insertAdjacentHTML("beforeend",
            `<audio controls autoplay src="${esc(j.result.audio)}" style="width:100%;margin-top:6px"></audio>`
            + (j.result.voice?.name ? `<div class="muted small">${esc(j.result.voice.name)} ${esc(j.result.voice.pitch || "")} ${esc(j.result.voice.rate || "")}</div>` : ""));
        });
      });
      const pic = () => {
        if (kindOf() === "generic") {
          const look2 = {};
          ACT_LOOK.forEach(([k]) => { look2[k] = $(`#ae-c-${k}`, m)?.value || look[k]; });
          $("#ae-pic", m).innerHTML = actorFigure(look2);
        } else if (kindOf() === "imported") {
          const it = data.models.imported.find((x) => x.id === model);
          $("#ae-pic", m).innerHTML = it?.preview ? `<img src="${esc(it.preview)}" alt="">` : `<div class="asset-noimg"><span>📦</span><small>pick a model</small></div>`;
        } else {
          const r = data.models.rigs.find((x) => x.path === model);
          $("#ae-pic", m).innerHTML = r?.preview ? `<img src="${esc(r.preview)}" alt="">` : `<div class="asset-noimg"><span>🧍</span><small>${r ? esc(r.name) : "pick a rig"}</small></div>`;
        }
      };
      const box = () => {
        const k = kindOf();
        const el = $("#ae-box", m);
        if (k === "generic") {
          el.innerHTML = `<div class="row" style="flex-wrap:wrap;gap:10px">${ACT_LOOK.map(([key, label]) =>
              `<label style="flex:1 1 120px">${label}<input type="color" id="ae-c-${key}" value="${esc(look[key])}"></label>`).join("")}</div>
            <label style="display:block;margin-top:10px">Height: <span id="ae-h-v">${(cur.height || 1).toFixed(2)}</span>×
              <input type="range" id="ae-height" min="0.8" max="1.25" step="0.01" value="${cur.height || 1}"></label>
            <p class="muted small">Drawn by the studio's own body: she's the same build as the catgirl, dressed in these colours. A role like "chef" or "police" adds its outfit when no colour is set.</p>`;
          $("#ae-height", m).oninput = (e) => { $("#ae-h-v", m).textContent = Number(e.target.value).toFixed(2); };
          $$("input[type=color]", el).forEach((i) => i.oninput = pic);
        } else if (k === "rigged") {
          const asked = data.actors.find((x) => x.id === madeId && x.model === model);
          el.innerHTML = `<p class="muted small" style="margin:0 0 8px">A rigged model - a VRoid character like the main ones. It walks, talks (mouth, faces) and poses like a main character, with the voice set for this actor.</p>
            <div class="row" style="gap:8px;align-items:center;margin-bottom:8px;flex-wrap:wrap">
              <label class="small-btn" style="cursor:pointer">📤 Upload a VRoid model (.vrm)<input type="file" id="ae-vrm" accept=".vrm" hidden></label>
              <span class="muted small">Exported from VRoid Studio - made ready the same way as a main character (a minute or two).</span></div>
            <div id="ae-vrm-job"></div>${asked ? actorAsk(asked) : ""}
            <div class="asset-grid" style="grid-template-columns:repeat(auto-fill,minmax(120px,1fr));max-height:300px;overflow:auto">${data.models.rigs.map((r) =>
              `<div class="asset-card ${r.path === model ? "pick-on" : ""}" tabindex="0" data-pick="${esc(r.path)}">${r.preview ? `<div class="asset-thumb checker"><img src="${esc(r.preview)}" alt="" loading="lazy"></div>` : ""}<div class="asset-info">
                <div class="asset-name">${esc(r.name)}</div><div class="asset-meta"><span class="chip">${esc(r.source)}</span></div></div></div>`).join("")
              || '<div class="empty"><p>No rigged models yet - upload a VRoid .vrm above.</p></div>'}</div>`;
          bindPick(el);
          bindActorAsk(el, asked, async () => { Object.assign(data, await api("GET", "/api/actors")); box(); });
          $("#ae-vrm", el).onchange = guard(async (e) => {
            const f = e.target.files[0]; if (!f) return;
            if (!madeId) {          // a new actor: save it first (as a body) so the model has someone to belong to
              const name = ($("#ae-name", m).value || "").trim() || f.name.replace(/\.vrm$/i, "");
              $("#ae-name", m).value = name;
              const made = await api("POST", "/api/actors", { name, role: $("#ae-role", m).value.trim(),
                description: $("#ae-desc", m).value.trim(), kind: "generic", regular: !!$("#ae-reg", m)?.checked });
              madeId = made.id;
            }
            toast(`Uploading ${f.name}…`);
            const job = await api("POST", `/api/actors/${madeId}/model`, undefined, { body: f, headers: { "X-Filename": encodeURIComponent(f.name) } });
            watchJob(job, $("#ae-vrm-job", m), async (j) => {
              if (j.status !== "done") { jobFailed(j, "The model couldn't be imported"); return; }
              const fresh = await api("GET", "/api/actors");
              Object.assign(data, fresh);
              model = j.result.model;
              toast(fresh.actors.find((x) => x.id === madeId)?.ask ? "Model imported. One question about it is below" : "Model imported ✓");
              box();
            });
          });
        } else {
          // every imported model (production has ~3000 - the old list stopped at 200): category chips like Assets ->
          // Imported (People first - actors are people), search across all of them, and "Show more" in pages
          const all = data.models.imported;
          const counts = {};
          all.forEach((x) => { counts[x.category] = (counts[x.category] || 0) + 1; });
          const cats = Object.keys(counts).sort((a, b) => (b === "People") - (a === "People") || counts[b] - counts[a]);
          const cur0 = all.find((x) => x.id === model);
          let cat = cur0 ? cur0.category : counts.People ? "People" : "", shown = 120;
          el.innerHTML = `<input type="text" id="ae-search" placeholder="Search all ${all.length} imported models…" style="margin-bottom:8px">
            <div class="chips-row" id="ae-cats" style="margin-bottom:8px;flex-wrap:wrap"><button class="chip-btn" data-cat="">All <span class="seg-n">${all.length}</span></button>${cats.map((c) =>
              `<button class="chip-btn" data-cat="${esc(c)}">${esc(c)} <span class="seg-n">${counts[c]}</span></button>`).join("")}</div>
            <div class="asset-grid" id="ae-models" style="grid-template-columns:repeat(auto-fill,minmax(120px,1fr));max-height:340px;overflow:auto"></div>
            <div class="muted small" id="ae-more-row" style="margin-top:6px"></div>`;
          const draw = () => {
            const q = $("#ae-search", m).value.toLowerCase();
            $$("[data-cat]", m).forEach((b) => b.classList.toggle("on", !q && b.dataset.cat === cat));
            const list = all.filter((x) => q ? `${x.name} ${x.pack} ${x.category}`.toLowerCase().includes(q) : (!cat || x.category === cat));
            $("#ae-models", m).innerHTML = list.slice(0, shown).map((x) => `<div class="asset-card ${x.id === model ? "pick-on" : ""}" tabindex="0" data-pick="${esc(x.id)}">
              <div class="asset-thumb checker">${x.preview ? `<img src="${esc(x.preview)}" alt="" loading="lazy">` : `<div class="asset-noimg"><span>📦</span></div>`}</div>
              <div class="asset-info"><div class="asset-name">${esc(x.name)}</div><div class="muted small">${esc(x.pack)}</div></div></div>`).join("")
              || '<div class="empty"><p>No imported models match.</p></div>';
            $("#ae-more-row", m).innerHTML = list.length > shown
              ? `Showing ${shown} of ${list.length} <button class="small-btn" id="ae-more">Show more</button>` : `${list.length} model${list.length === 1 ? "" : "s"}`;
            if ($("#ae-more", m)) $("#ae-more", m).onclick = () => { shown += 120; draw(); };
            bindPick(el);
          };
          $$("[data-cat]", m).forEach((b) => b.onclick = () => { cat = b.dataset.cat; shown = 120; $("#ae-search", m).value = ""; draw(); });
          $("#ae-search", m).oninput = () => { shown = 120; draw(); };
          draw();
        }
        pic();
      };
      // clicking a card picks it (rigs and imported models)
      const bindPick = (root) => $$("[data-pick]", root).forEach((c) => {
        const pick = () => { model = c.dataset.pick; $$("[data-pick]", root).forEach((x) => x.classList.toggle("pick-on", x === c)); pic(); };
        c.onclick = pick;
        c.onkeydown = (e) => { if (e.key === "Enter") pick(); };
      });
      $("#ae-kind", m).onchange = () => { model = ""; box(); };
      box();
    },
  });
}
