/* Assets, actors: the extra people for scenes (pipeline/actors.py, web/actors_web.py).
   Main characters are not here - they live on the Characters page. Loaded after app.js (uses its helpers). */
const ACT_KIND = { generic: "The studio's own body", rigged: "A VRoid model", imported: "An imported model" };
const ACT_LOOK = [["hair", "Hair"], ["skin", "Skin"], ["dress", "Top"], ["pants", "Trousers"], ["shoes", "Shoes"]];
const ACT_DEFAULT_LOOK = { hair: "#3a2d2a", skin: "#ffdcc6", dress: "#4a6fa5", pants: "#2b2f3a", shoes: "#2a2226" };
const ACT_ROLES = ["store clerk", "customer", "waiter", "teacher", "office worker", "police officer", "doctor",
  "chef", "delivery driver", "passer-by", "neighbour", "security guard"];
let AC_FILTER = "all";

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
  box.innerHTML = `${asSearch("actors", `<select id="ac-kind" aria-label="Which ones">${options(["all", "generic", "rigged", "imported"], AC_FILTER, { all: "All of them", generic: "The studio's bodies", rigged: "VRoid models", imported: "Imported models" })}</select>`)}
    ${howHtml("<p>Actors play the extra people: a store clerk, a customer, a passer-by. A script that brings one on (<code>+clerk</code>) gets the actor whose role fits.</p><p>Whoever no role fits is played by Generic male or Generic female, with a random look and voice each time. Your imported people only play people who don't speak. Main characters are on the Characters page.</p>")}
    <div id="as-list"></div>`;
  const note = (a) => (a.builtin ? "A random look each time" : [a.role || "No role yet", a.regular ? "regular" : ""].filter(Boolean).join(", "));
  const card = (a) => `<div class="asset-card" data-card="${esc(a.id)}" tabindex="0" role="button"><div class="asset-thumb checker">${actorPicture(a)}</div>
      <div class="asset-info"><div class="asset-name">${esc(a.name)}</div><div class="muted small">${esc(note(a))}</div>${actorAsk(a)}</div></div>`;
  const draw = () => {
    // whoever needs an answer first, then your own, then the studio's two
    const list = data.actors.filter((a) => (AC_FILTER === "all" || a.kind === AC_FILTER) && asHas(`${a.name} ${a.role} ${a.description}`)).sort((a, b) => !!b.ask - !!a.ask || !!a.builtin - !!b.builtin);
    asGrid("actors", list, data.actors.length, card, "No actors yet.", (el) => {
      asCards(el, (id) => actorEditor(data.actors.find((a) => a.id === id), data));
      $$("[data-card]", el).forEach((c) => bindActorAsk(c, data.actors.find((a) => a.id === c.dataset.card), () => pageAssets("actors")));
    });
  };
  $("#as-q").oninput = (e) => { AS_Q = e.target.value; delete PAGER.actors; draw(); };
  $("#ac-kind").onchange = (e) => { AC_FILTER = e.target.value; delete PAGER.actors; draw(); };
  draw();
  asDo([], ["New actor", () => actorEditor(null, data)]);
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
        <label class="modal-field">Role <span class="muted">(what they are: a script finds them by it)</span>
          <input type="text" id="ae-role" list="ae-roles" value="${esc(cur.role)}" placeholder="store clerk">
          <datalist id="ae-roles">${ACT_ROLES.map((r) => `<option value="${esc(r)}">`).join("")}</datalist></label>
        <label class="modal-field">About <span class="muted">(how they look and act: the writer reads it)</span>
          <textarea rows="2" id="ae-desc">${esc(cur.description)}</textarea></label>
        <details class="how" ${cur.personality || cur.catchphrase || cur.gag || (cur.history || []).length ? "open" : ""}><summary>What they are like</summary><div>
        <label class="modal-field">Personality <span class="muted">(how they talk and act)</span>
          <input type="text" id="ae-pers" value="${esc(cur.personality || "")}" placeholder="cheerful, always hungry"></label>
        <label class="modal-field">Catchphrase <span class="muted">(said once in each video they're in)</span>
          <input type="text" id="ae-catch" value="${esc(cur.catchphrase || "")}" placeholder="Back in my day..."></label>
        <label class="modal-field">Running gag <span class="muted">(the writer works it in)</span>
          <input type="text" id="ae-gag" value="${esc(cur.gag || "")}" placeholder="always losing her glasses"></label>
        ${(cur.history || []).length ? `<details class="small"><summary>What they said last (the writer can come back to it)</summary>${cur.history.slice().reverse().map((h) =>
          `<div class="muted small"><b>${esc(h.title || "")}</b>: “${esc((h.lines || []).join(" / "))}”</div>`).join("")}</details>` : ""}
        </div></details>
        ${a && a.builtin ? "" : `<label class="check"><input type="checkbox" id="ae-reg" ${cur.regular ? "checked" : ""}> Regular: offered in Create, and the writer brings them back</label>`}
        <div class="modal-field"><b>Voice</b>
          <label class="check"><input type="checkbox" id="ae-ownvoice" ${ownVoice ? "checked" : ""}> Choose their voice myself</label>
          <p class="muted small" id="ae-autovoice" ${ownVoice ? "hidden" : ""}>Automatic: a man's, woman's, child's or older voice picked from their name and role.</p>
          <div id="ae-voice" ${ownVoice ? "" : "hidden"}></div>
          <div class="row" style="margin-top:6px"><input type="text" id="ae-say" data-nosave value="Hi! This is how I sound." style="flex:1">
            <button id="ae-test" type="button">🔊 Listen</button></div>
          <div id="ae-voicejob"></div></div>
        <label class="modal-field">Played by<select id="ae-kind">${Object.entries(ACT_KIND).map(([k, v]) =>
          `<option value="${k}" ${k === cur.kind ? "selected" : ""}>${v}</option>`).join("")}</select></label>
      </div></div>
    <div id="ae-box" style="margin-top:12px"></div>`;
  openModal({
    title: a ? a.name : "New actor", wide: true, body, changed: (typed) => typed() || model !== firstModel,
    buttons: [
      { label: "Cancel", value: null },
      ...(a && !a.builtin ? [{ label: "🗑 Delete", danger: true, closes: false, left: true, onClick: async (m, close) => {
        if (!(await uiConfirm("It goes to the trash.", { title: `Delete ${a.name}?`, ok: "🗑 Delete", danger: true }))) return false;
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
            <p class="muted small">The studio's own body in these colours. A role like "chef" or "police" adds its outfit when no colour is set.</p>`;
          $("#ae-height", m).oninput = (e) => { $("#ae-h-v", m).textContent = Number(e.target.value).toFixed(2); };
          $$("input[type=color]", el).forEach((i) => i.oninput = pic);
        } else if (k === "rigged") {
          const asked = data.actors.find((x) => x.id === madeId && x.model === model);
          el.innerHTML = `<p class="muted small" style="margin:0 0 8px">A VRoid model like the main characters. It walks, talks and makes faces, with the voice of this actor.</p>
            <div class="row" style="gap:8px;align-items:center;margin-bottom:8px;flex-wrap:wrap">
              <label class="small-btn" style="cursor:pointer">📤 Upload a VRoid model (.vrm)<input type="file" id="ae-vrm" accept=".vrm" hidden></label>
              <span class="muted small">Exported from VRoid Studio. It takes a minute or two.</span></div>
            <div id="ae-vrm-job"></div>${asked ? actorAsk(asked) : ""}
            <div class="asset-grid" style="grid-template-columns:repeat(auto-fill,minmax(120px,1fr));max-height:300px;overflow:auto">${data.models.rigs.map((r) =>
              `<div class="asset-card ${r.path === model ? "pick-on" : ""}" tabindex="0" data-pick="${esc(r.path)}">${r.preview ? `<div class="asset-thumb checker"><img src="${esc(r.preview)}" alt="" loading="lazy"></div>` : ""}<div class="asset-info">
                <div class="asset-name">${esc(r.name)}</div><div class="asset-meta"><span class="chip">${esc(r.source)}</span></div></div></div>`).join("")
              || '<div class="empty"><p>No VRoid models yet. Upload one above.</p></div>'}</div>`;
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
