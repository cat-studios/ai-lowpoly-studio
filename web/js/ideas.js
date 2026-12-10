"use strict";
/* Low Poly Studio - Ideas page (trending topics), the weekly plan, batches. */

/* ------------------------------------------------------------------ VIDEOS */
/* ---- Ideas: trending topics (pipeline/ideas.py) turned into video ideas, plus your own. Never deleted - hidden. */
const IDEA_SRC = { reddit: "👽 Reddit", google: "🔥 Google Trends", wikipedia: "📖 Wikipedia", onthisday: "📅 On this day",
  calendar: "🎉 Coming up", mine: "✍ Yours" };
const IDEA_FILTERS = { new: "New", starred: "⭐ Starred", used: "Used", mine: "Yours", hidden: "Hidden", all: "All" };
let IDEA_FILTER = "new", IDEA_REGION = "", IDEA_SOURCE = "";
let IDEA_PICK = null;            // a Set of idea ids while "☑ Pick several" is on (Batch from Ideas)
const ideaSrc = (it) => (it.source === "calendar" ? "holidays" : it.source);      // older ideas said "calendar"
const tplOf = (id) => (META.catalog.templates || []).find((t) => t.id === id) || {};
// start the Custom Video popup from an idea (and maybe one of its titles)
function customFromIdea(it, title) {
  CS.wiz = null;
  CS.wizPreset = { title: title || "", template: it.template || "what_if", topic: it.topic, idea: it.id };
  CS.openWiz = true;
  if (location.hash === "#create") pageCreate(); else location.hash = "#create";
}

async function pageIdeas() {
  const d = await api("GET", "/api/ideas");
  const regions = d.regions || {};
  const keep = (it) => (IDEA_FILTER === "all" || (IDEA_FILTER === "new" && !it.hidden && !it.used.length)
      || (IDEA_FILTER === "starred" && it.starred) || (IDEA_FILTER === "used" && it.used.length)
      || (IDEA_FILTER === "mine" && it.source === "mine") || (IDEA_FILTER === "hidden" && it.hidden))
    && (IDEA_FILTER === "hidden" || IDEA_FILTER === "all" || !it.hidden)
    && (!IDEA_REGION || it.region === IDEA_REGION || it.source === "mine")
    && (!IDEA_SOURCE || ideaSrc(it) === IDEA_SOURCE);
  const srcLabel = (it) => (d.sources || {})[ideaSrc(it)] || IDEA_SRC[it.source] || it.source;
  const srcCount = {};
  d.ideas.forEach((it) => { if (!it.hidden) srcCount[ideaSrc(it)] = (srcCount[ideaSrc(it)] || 0) + 1; });
  app.innerHTML = `
    <div class="assets-head"><div><h2>Ideas</h2>
      <p class="muted small">What's trending today - Google Trends and News, Wikipedia, NASA, holidays, Reddit, Bluesky,
        Hacker News and YouTube - turned into video ideas by your AI, plus your own. Tap a title to make it a Custom Video.
        Hide the ones you don't want; 🗑 Clear all empties the list (a copy is kept).</p></div></div>
    <div class="id-top">
      <div class="panel id-trend"><h3>Trending now</h3>
        <div class="id-trend-main"><button id="id-fetch" class="primary">🔄 Get everything trending</button>
          <span class="muted small" id="id-status">${d.fetching ? "🔄 Getting trending ideas (about a minute)…"
            : d.fetched ? `Everything last updated ${ago(d.fetched)}.` : "No trending ideas yet."}</span></div>
        <div class="muted small" style="margin:10px 0 6px">Or pull just one place:</div>
        <div class="id-src-btns">${Object.entries(d.sources || {}).filter(([k]) => k !== "mine").map(([k, v]) => {
          const s = (d.source_state || {})[k] || {}, busy = (d.fetching_sources || []).includes(k);
          const when = (d.pulled || {})[k];
          const tip = s.needs ? `Needs ${s.needs}` : `${s.on === false ? "Switched off in Settings (this button still pulls it). " : ""}${when ? "Last pulled " + ago(when) : "Never pulled yet"}`;
          return `<button class="id-src ${s.on === false ? "off" : ""}" data-fetch="${k}" title="${esc(tip)}" ${s.needs || busy ? "disabled" : ""}>
            <span>${esc(v)}</span><small>${busy ? "pulling…" : s.needs ? "needs a key" : when ? ago(when) : "never"}</small></button>`;
        }).join("")}</div>
        <div class="inline-job" id="id-job"></div></div>
      <div class="panel id-own"><h3>Your own idea</h3>
        <div class="row" style="align-items:end;margin:0">
          <label style="flex:1">Idea<input type="text" id="id-new" placeholder="e.g. why cats knead blankets"></label>
          <button id="id-add">➕ Add</button></div>
        <p class="muted small" style="margin:8px 0 0">Sources are switched on or off in Settings → 💡 Ideas & fact check.</p></div>
    </div>
    <div class="asset-toolbar">
      <div class="chips-row">${Object.entries(IDEA_FILTERS).map(([k, v]) => `<button class="chip-btn ${k === IDEA_FILTER ? "on" : ""}" data-if="${k}">${v}</button>`).join("")}</div>
      <div class="chips-row"><button class="chip-btn ${IDEA_REGION ? "" : "on"}" data-ir="">🌍 Everywhere</button>${Object.entries(regions).map(([k, v]) =>
        `<button class="chip-btn ${k === IDEA_REGION ? "on" : ""}" data-ir="${k}">${esc(v)}</button>`).join("")}</div>
      <span class="muted small" id="id-count"></span>
      <button id="id-pick" class="${IDEA_PICK ? "primary" : ""}" title="Tick several ideas and make one video from each">☑ ${IDEA_PICK ? "Done picking" : "Pick several"}</button>
      <button id="id-plan" title="Fresh ideas → videos → Postiz drafts, every week">📅 Weekly plan</button>
      <button id="id-clear" title="Every idea out of the list (kept in assets/ideas/.trash)">🗑 Clear all</button></div>
    ${IDEA_PICK ? `<div class="panel id-batch"><b>🎬 Batch:</b> <span id="id-picked">${IDEA_PICK.size}</span> picked (up to 10) - one video each, in its own kind of video, queued to render one after another.
      <button id="id-batch" class="primary" ${IDEA_PICK.size ? "" : "disabled"}>🎬 Make the videos</button></div>` : ""}
    <div class="chips-row id-sources"><span class="muted small">Source:</span>
      <button class="chip-btn ${IDEA_SOURCE ? "" : "on"}" data-isrc="">All</button>${Object.entries(d.sources || {}).map(([k, v]) =>
        `<button class="chip-btn ${k === IDEA_SOURCE ? "on" : ""} ${srcCount[k] ? "" : "src-empty"}" data-isrc="${k}" ${srcCount[k] ? "" : ' title="No ideas from it yet - switched off in Settings, unreachable, or nothing family-friendly there today"'}>${esc(v)} <span class="seg-n">${srcCount[k] || 0}</span></button>`).join("")}</div>
    <div class="idea-grid" id="id-grid"></div>`;
  const list = d.ideas.filter(keep);
  $("#id-count").textContent = `${list.length} of ${d.ideas.length}`;
  const card = (it) => {
    const t = tplOf(it.template);
    return `<div class="idea-card ${IDEA_PICK && IDEA_PICK.has(it.id) ? "picked" : ""}" data-idea="${esc(it.id)}">
      ${IDEA_PICK ? `<label class="idea-tick"><input type="checkbox" data-pick ${IDEA_PICK.has(it.id) ? "checked" : ""}> pick</label>` : ""}
      <div class="idea-top"><span>${esc(srcLabel(it))}${it.where ? " · " + esc(it.where) : ""}${it.region && it.source !== "mine" && it.region !== "WW" ? " · " + esc(it.region === "GB" ? "UK" : it.region) : ""}</span>
        <span title="${esc(t.name || "")}">${t.icon || ""}</span></div>
      <h4>${it.starred ? "⭐ " : ""}${esc(it.topic)}</h4>
      ${it.angle ? `<p class="muted small">${esc(it.angle)}</p>` : ""}
      ${it.trend && it.trend.toLowerCase() !== it.topic.toLowerCase() ? `<p class="idea-trend">trending: ${esc(it.trend)}</p>` : ""}
      <div class="chips idea-titles">${(it.titles || []).map((x, k) => `<button class="chip-btn" data-title="${k}" title="Make this as a Custom Video">${esc(x)}</button>`).join("")}</div>
      ${it.used.length ? `<span class="pill ok">used in ${it.used.length} video${it.used.length > 1 ? "s" : ""}</span>` : ""}
      <div class="btns">
        <button data-ia="titles">✨ ${(it.titles || []).length ? "New titles" : "Titles"}</button>
        <button data-ia="custom" title="Custom Video from this idea">🪄</button>
        <button data-ia="series" title="A series about this idea">📺</button>
        <button data-ia="star" title="${it.starred ? "Unstar" : "Star"}">${it.starred ? "★" : "☆"}</button>
        <button data-ia="hide" title="${it.hidden ? "Show again" : "Hide"}">${it.hidden ? "👁" : "🙈"}</button></div></div>`;
  };
  $("#id-grid").innerHTML = list.map(card).join("") || `<div class="empty"><div class="empty-ic">💡</div><p>${d.ideas.length
    ? "Nothing here - try another filter." : d.fetching ? "Getting today's ideas…" : "No ideas yet - press 🔄 Get what's trending now, or add your own."}</p></div>`;
  $$("[data-if]").forEach((b) => b.onclick = () => { IDEA_FILTER = b.dataset.if; pageIdeas(); });
  $("#id-pick").onclick = () => { IDEA_PICK = IDEA_PICK ? null : new Set(); pageIdeas(); };
  $("#id-plan").onclick = guard(() => openPlan());
  $$("[data-pick]").forEach((cb) => cb.onchange = () => {
    const id = cb.closest(".idea-card").dataset.idea;
    if (cb.checked && IDEA_PICK.size >= 10) { cb.checked = false; toast("Up to 10 at a time", true); return; }
    if (cb.checked) IDEA_PICK.add(id); else IDEA_PICK.delete(id);
    cb.closest(".idea-card").classList.toggle("picked", cb.checked);
    $("#id-picked").textContent = IDEA_PICK.size;
    $("#id-batch").disabled = !IDEA_PICK.size;
  });
  if ($("#id-batch")) $("#id-batch").onclick = guard(() => openBatchDialog([...IDEA_PICK], d.ideas));
  $$("[data-ir]").forEach((b) => b.onclick = () => { IDEA_REGION = b.dataset.ir; pageIdeas(); });
  $$("[data-isrc]").forEach((b) => b.onclick = () => { IDEA_SOURCE = b.dataset.isrc; pageIdeas(); });
  $("#id-add").onclick = guard(async () => {
    const topic = $("#id-new").value.trim();
    if (!topic) return toast("Write the idea first", true);
    await api("POST", "/api/ideas", { topic });
    toast("Idea added"); IDEA_FILTER = "new"; pageIdeas();
  });
  $("#id-new").onkeydown = (e) => { if (e.key === "Enter") $("#id-add").click(); };
  const pull = (source) => guard(async (e) => {
    const btn = e.currentTarget;             // gone from the event after the await
    btn.disabled = true;
    const name = source ? (d.sources || {})[source] || source : "";
    const job = await api("POST", "/api/ideas/fetch", source ? { source } : {});
    watchJob(job, $("#id-job"), (j) => {
      toast(j.status === "done" ? (name ? `New ideas from ${name} are in` : "New ideas are in") : "Couldn't get the trends - see the log", j.status !== "done");
      if (location.hash === "#ideas") pageIdeas();
    });
  });
  $("#id-fetch").onclick = pull("");
  $("#id-clear").onclick = guard(async () => {
    if (!await uiConfirm(`Clear all ${d.ideas.length} ideas? Starred and used ones go too. A copy is kept in assets/ideas/.trash.`, { title: "Clear all ideas?", ok: "🗑 Clear all", danger: true })) return;
    const r = await api("POST", "/api/ideas/clear");
    toast(`Cleared ${r.cleared} ideas`);
    pageIdeas();
  });
  $$("[data-fetch]").forEach((b) => b.onclick = pull(b.dataset.fetch));
  if (d.fetching) {                         // started by this visit (the ideas were old): look again shortly
    setTimeout(async () => { if (location.hash !== "#ideas") return; const n = await api("GET", "/api/ideas"); if (!n.fetching) pageIdeas(); else $("#id-status") && ($("#id-status").textContent += " ."); }, 8000);
  }
  $$(".idea-card").forEach((c) => {
    const it = d.ideas.find((x) => x.id === c.dataset.idea);
    $$("[data-title]", c).forEach((b) => b.onclick = (ev) => { sparkle(b, ev); customFromIdea(it, it.titles[Number(b.dataset.title)]); });
    $("[data-ia=titles]", c).onclick = guard(async (e) => busy(e.currentTarget, "✨ Thinking…", async () => {
      await api("POST", `/api/ideas/${encodeURIComponent(it.id)}/titles`, { model: CS.model });
      pageIdeas();
    }));
    $("[data-ia=custom]", c).onclick = () => customFromIdea(it, "");
    $("[data-ia=series]", c).onclick = guard(() => openSeriesDialog({ idea: it.topic + (it.angle ? ` - ${it.angle}` : ""), template: it.template, idea_id: it.id }));
    $("[data-ia=star]", c).onclick = guard(async () => { await api("PUT", `/api/ideas/${encodeURIComponent(it.id)}`, { starred: !it.starred }); pageIdeas(); });
    $("[data-ia=hide]", c).onclick = guard(async () => { await api("PUT", `/api/ideas/${encodeURIComponent(it.id)}`, { hidden: !it.hidden }); pageIdeas(); });
  });
}

// 📅 the weekly plan (pipeline/weekly.py): its settings in short, when it last ran, ▶ run it now
async function openPlan() {
  const st = await api("GET", "/api/plan");
  const p = st.plan || {};
  const days = { mon: "Monday", tue: "Tuesday", wed: "Wednesday", thu: "Thursday", fri: "Friday", sat: "Saturday", sun: "Sunday" };
  openModal({
    title: "📅 Weekly plan",
    body: `<p>${p.on ? `<b>On</b>: every <b>${days[p.day] || p.day}</b> from <b>${p.hour}:00</b>, ${p.count} ${p.length} videos from fresh ideas${p.drafts ? ", each left as a Postiz draft" : ""}.`
        : "<b>Off.</b> Turn it on in Settings → 🌙 Auto-make."}</p>
      <p class="muted small">${st.last_run ? `Last ran ${ago(st.last_run)} (${esc(st.last_week || "")}).` : "Hasn't run yet."} It picks never-used ideas, starred first, a mix of kinds - and drafts are only drafts: you post them yourself.</p>`,
    buttons: [{ label: "▶ Run it now", primary: true, onClick: async () => {
      const r = await api("POST", "/api/plan/run");
      if (r.error) { toast(r.error, true); return false; }
      toast("This week's videos are on their way - follow them at the top right ✓");
    } }, { label: "Close" }],
  });
}

// 🎬 Make a Batch (Create page): tick ideas (fresh ones first, starred on top) and/or type your own topics, then the
// same batch dialog as the Ideas page's "Pick several"
async function openBatchPicker() {
  const d = await api("GET", "/api/ideas");
  const list = d.ideas.filter((it) => !it.hidden && !it.used.length)
    .sort((a, b) => (b.starred - a.starred) || (b.added || 0) - (a.added || 0)).slice(0, 60);
  const picked = new Set();
  const ok = await openModal({
    title: "🎬 Make a Batch", wide: true,
    body: `<p class="muted small" style="margin-top:0">Pick up to 10 - each becomes its own video (its own kind, title, script and scene).</p>
      <label class="modal-field">Your own topics <span class="muted">(optional, one per line)</span>
        <textarea id="bp-own" rows="3" placeholder="why cats knock things off tables&#10;what if it rained candy"></textarea></label>
      <p class="cw-label">💡 From your ideas <span class="muted small" id="bp-n"></span></p>
      <div class="batch-pick">${list.map((it) => `<label class="check bp-item"><input type="checkbox" data-bp="${esc(it.id)}">
        ${it.starred ? "⭐ " : ""}${tplOf(it.template).icon || "💭"} <b>${esc(it.topic)}</b>
        <span class="muted small">${esc(it.angle || "")}</span></label>`).join("")
        || '<div class="empty"><p>No fresh ideas yet - type your own above, or fetch some on the 💡 Ideas page.</p></div>'}</div>`,
    buttons: [{ label: "Cancel", value: null }, { label: "Next →", primary: true, onClick: async (m) => {
      const own = $("#bp-own", m).value.split(/\r?\n/).map((s) => s.trim()).filter(Boolean);
      if (own.length + picked.size > 10) { toast("Up to 10 videos in one batch", true); return false; }
      for (const topic of own) {
        const it = await api("POST", "/api/ideas", { topic });
        picked.add(it.id);
        if (!d.ideas.find((x) => x.id === it.id)) d.ideas.push(it);
      }
      if (!picked.size) { toast("Pick an idea or type a topic first", true); return false; }
      return true;
    } }],
    onOpen: (m) => {
      const count = () => { $("#bp-n", m).textContent = picked.size ? `- ${picked.size} picked` : ""; };
      $$("[data-bp]", m).forEach((c) => c.onchange = () => {
        if (c.checked && picked.size >= 10) { c.checked = false; toast("Up to 10 videos in one batch", true); return; }
        if (c.checked) picked.add(c.dataset.bp); else picked.delete(c.dataset.bp);
        count();
      });
    },
  });
  if (ok) await openBatchDialog([...picked], d.ideas);
}

// 🎬 Batch from Ideas: the picked ideas -> one video each (pipeline/batch.py, through the studio's own API)
async function openBatchDialog(ids, all) {
  const picked = ids.map((id) => all.find((x) => x.id === id)).filter(Boolean);
  const regs = await api("GET", "/api/actors").then((r) => r.actors.filter((a) => a.regular)).catch(() => []);
  const chosen = new Set();
  await openModal({
    title: `🎬 Make ${picked.length} video${picked.length > 1 ? "s" : ""}`,
    body: `<div class="batch-list">${picked.map((it) => `<div>${tplOf(it.template).icon || "💭"} <b>${esc(it.topic)}</b>
        <span class="muted small">${esc((it.titles || [])[0] || "a title is picked for it")}</span></div>`).join("")}</div>
      <label class="modal-field">Length<select id="bt-len"><option value="short">Short (4-5 lines)</option>
        <option value="medium" selected>Medium (each kind's own)</option><option value="long">Long (10-13 lines)</option></select></label>
      ${regs.length ? `<p class="cw-label">⭐ Regulars in every video <span class="muted small">(optional)</span></p>
        <div class="chips">${regs.map((a) => `<button class="chip-btn" data-breg="${esc(a.id)}">${esc(a.name)}</button>`).join("")}</div>` : ""}
      <label class="modal-field">A note for every script <span class="muted">(optional)</span><input type="text" id="bt-note" placeholder="e.g. end with a question for the viewers"></label>
      <p class="muted small">Each idea gets its own title, script, scene and shots, then waits in the render queue - follow them at the top right. New places are built as hand-built sets.</p>`,
    buttons: [{ label: "Cancel", value: null }, { label: "🎬 Make them", primary: true, onClick: async (m) => {
      const job = await api("POST", "/api/batch", { ideas: picked.map((it) => it.id), length: $("#bt-len", m).value, brainrot: brainrotOn(),
        note: $("#bt-note", m).value.trim(), regulars: [...chosen], model: CS.model });
      IDEA_PICK = null;
      toast(`Making ${picked.length} video${picked.length > 1 ? "s" : ""} - follow it at the top right ✓`);
      watchJob(job, null, (j) => toast(j.status === "done" ? "All batch videos are queued to render" : "The batch had a problem - see its log", j.status !== "done"));
      if (location.hash.startsWith("#ideas")) pageIdeas();
    } }],
    onOpen: (m) => $$("[data-breg]", m).forEach((b) => b.onclick = () => {
      if (chosen.has(b.dataset.breg)) chosen.delete(b.dataset.breg); else chosen.add(b.dataset.breg);
      b.classList.toggle("on", chosen.has(b.dataset.breg));
    }),
  });
}
