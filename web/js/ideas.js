"use strict";
/* Low Poly Studio - All ideas (Create → All ideas): the list to pick from, your own and made-up ones, the weekly plan, batches. */

/* ------------------------------------------------------------------ IDEAS */
/* ---- trending topics (pipeline/ideas.py) turned into video ideas, plus your own. Never deleted - hidden. */
const IDEA_SRC = { reddit: "👽 Reddit", google: "🔥 Google Trends", wikipedia: "📖 Wikipedia", onthisday: "📅 On this day",
  calendar: "🎉 Coming up", mine: "✍ Yours" };
const IDEA_FILTERS = { new: "New", starred: "Starred", used: "Used", mine: "Yours", hidden: "Hidden", all: "All" };
let IDEA_FILTER = "new", IDEA_REGION = "", IDEA_SOURCE = "";
let IDEA_TRUTH = "";             // what the AI said about your statement (kept over redraws)
let IDEA_PICK = null;            // a Set of idea ids while "Pick several" is on (Batch from Ideas)
let IDEA_OPEN;                   // the unfolded idea's id; undefined = the first one, null = none
let IDEAS = null, IDEA_LOOK = 0;      // the server's last answer; the timer that looks again while new ones are fetched
const IDEA_TYPED = { new: "", guide: "", state: "" };      // what you typed is there again when you come back
const ideaSrc = (it) => (it.source === "calendar" ? "holidays" : it.source);      // older ideas said "calendar"
const tplOf = (id) => (META.catalog.templates || []).find((t) => t.id === id) || {};
// a new video in the editor (Create page) from an idea (and maybe one of its titles)
const ideaPreset = (it, title) => ({ title: title || "", topic: it.topic + (it.angle ? ` - ${it.angle}` : ""), idea: it.id, link: ideaPage(it), where: it.where || "" });
const ideaLabel = (k) => stripEmoji((IDEAS?.sources || {})[k] || IDEA_SRC[k] || k);
const ideaFits = (it) => (IDEA_FILTER === "all" || (IDEA_FILTER === "new" && !it.hidden && !it.used.length) || (IDEA_FILTER === "starred" && it.starred)
    || (IDEA_FILTER === "used" && it.used.length) || (IDEA_FILTER === "mine" && it.source === "mine") || (IDEA_FILTER === "hidden" && it.hidden))
  && (IDEA_FILTER === "hidden" || IDEA_FILTER === "all" || !it.hidden)
  && (!IDEA_REGION || it.region === IDEA_REGION || it.source === "mine")
  && (!IDEA_SOURCE || ideaSrc(it) === IDEA_SOURCE);

async function pageIdeas() {
  const d = await api("GET", $("#ideas") ? "/api/ideas?look=1" : "/api/ideas");      // only opening the page gets new ones by itself, not looking again
  if (!pageOpen("ideas")) return;
  IDEAS = d;
  if (!$("#ideas")) ideasFrame();
  drawIdeas();
  clearTimeout(IDEA_LOOK);                  // a fetch (also one started by this visit, because the ideas were old): look again shortly
  if (d.fetching) IDEA_LOOK = setTimeout(() => { if (pageOpen("ideas")) pageIdeas().catch(() => {}); }, 8000);
}

// what stays while the list changes: the fields you type in are never drawn again under your hands
function ideasFrame() {
  app.innerHTML = `<div id="ideas">
    <div class="id-head"><h2 class="page-title">All ideas</h2><span class="muted small" id="id-status" role="status"></span><button id="id-fetch">🔄 Get new ones</button></div>
    <div class="inline-job" id="id-job"></div>
    <div class="id-bar"><div class="seg" id="id-seg"></div>
      <label><span class="sr">Where from</span><select id="id-src"></select></label><label><span class="sr">Country</span><select id="id-reg"></select></label>
      <button id="id-pick" class="ghost"></button></div>
    <div id="id-batchbar"></div>
    <div id="id-list"></div>
    <details class="panel id-fold"><summary>Add your own, or let the AI make some up</summary>
      <div class="id-add"><label>Your own idea<input type="text" id="id-new" placeholder="e.g. why cats knead blankets"></label><button id="id-add">➕ Add</button></div>
      <div class="id-add"><label>Let the AI make up 8 ideas <span class="muted small">- about this, or leave it empty</span><input type="text" id="id-guide" placeholder="e.g. spooky ocean stuff, 90s nostalgia, weird food facts"></label>
        <button id="id-gen">✨ Make up ideas</button></div>
      <label>Turn something you heard into 5 whole video ideas
        <textarea id="id-state" rows="3" maxlength="500" placeholder="e.g. Mr. Fusion from Back to the Future is possible in real life because of deuterium-deuterium fusion"></textarea></label>
      <div class="btns"><button id="id-state-go">✨ Make video ideas</button></div>
      <p class="small" id="id-truth"></p></details>
    <details class="panel id-fold"><summary>Get ideas from one place only</summary><div class="id-src-btns" id="id-one"></div></details>
    <details class="panel id-fold"><summary>More</summary><div class="btns"><button id="id-plan">📅 Weekly plan</button><button data-goset="ideas">Where ideas come from</button><button id="id-clear" class="danger">🗑 Clear all</button></div></details></div>`;
  for (const [k, sel] of [["new", "#id-new"], ["guide", "#id-guide"], ["state", "#id-state"]]) {
    $(sel).value = IDEA_TYPED[k];
    $(sel).oninput = (e) => { IDEA_TYPED[k] = e.target.value; };
  }
  $("#id-src").onchange = (e) => { IDEA_SOURCE = e.target.value; ideasAgain(); };
  $("#id-reg").onchange = (e) => { IDEA_REGION = e.target.value; ideasAgain(); };
  $("#id-seg").onclick = (e) => { const b = e.target.closest("[data-if]"); if (b) { IDEA_FILTER = b.dataset.if; ideasAgain(); } };
  $("#id-pick").onclick = () => { IDEA_PICK = IDEA_PICK ? null : new Set(); drawIdeas(); };
  $("#id-plan").onclick = guard(() => openPlan());
  $("#id-add").onclick = guard(async () => {
    const topic = $("#id-new").value.trim();
    if (!topic) return toast("Write the idea first", true);
    await api("POST", "/api/ideas", { topic });
    $("#id-new").value = IDEA_TYPED.new = "";
    toast("Idea added"); await ideasNew();
  });
  $("#id-gen").onclick = guard(async (e) => busy(e.currentTarget, "✨ Thinking…", async () => {
    const r = await api("POST", "/api/ideas/generate", { theme: $("#id-guide").value.trim(), count: 8, model: CS.model });
    toast(r.ideas.length ? `${r.ideas.length} new idea${r.ideas.length > 1 ? "s" : ""}, first in the list` : "The AI had nothing new. Try again", !r.ideas.length);
    if (r.ideas.length) await ideasNew();
  }));
  $("#id-state-go").onclick = guard(async (e) => {
    const statement = IDEA_TYPED.state.trim();
    if (!statement) return toast("Write down what you heard first", true);
    await busy(e.currentTarget, "✨ Thinking…", async () => {
      const r = await api("POST", "/api/ideas/generate", { statement, count: 5 });
      toast(r.ideas.length ? `${r.ideas.length} video idea${r.ideas.length > 1 ? "s" : ""}, first in the list` : "The AI gave no usable ideas. Try again", !r.ideas.length);
      IDEA_TRUTH = r.truth || "";
      await ideasNew();
    });
  });
  $("#id-guide").onkeydown = (e) => { if (e.key === "Enter") $("#id-gen").click(); };
  $("#id-new").onkeydown = (e) => { if (e.key === "Enter") $("#id-add").click(); };
  $("#id-fetch").onclick = guard((e) => ideasPull("", e.currentTarget));
  $("#id-one").onclick = guard(async (e) => { const b = e.target.closest("[data-fetch]"); if (b) await ideasPull(b.dataset.fetch, b); });
  $("#id-clear").onclick = guard(async () => {
    if (!await uiConfirm(`Clear all ${IDEAS.ideas.length} ideas? Starred and used ones go too. They go to the trash.`, { title: "Clear all ideas?", ok: "🗑 Clear all", danger: true })) return;
    const r = await api("POST", "/api/ideas/clear");
    undoable(`Cleared ${r.cleared} ideas`, async () => { await api("POST", "/api/ideas/restore", { list: r.undo }); redrawOpen("ideas"); });
    redrawOpen("ideas");
  });
  $("#id-list").onclick = guard(ideaClick);
  $("#id-list").onchange = (e) => {
    const cb = e.target.closest("[data-pick]");
    if (!cb) return;
    if (cb.checked && IDEA_PICK.size >= 10) { cb.checked = false; toast("Up to 10 at a time", true); return; }
    if (cb.checked) IDEA_PICK.add(cb.value); else IDEA_PICK.delete(cb.value);
    drawBatchBar();
  };
}
const ideasAgain = () => { PAGER.ideas = 1; IDEA_OPEN = undefined; drawIdeas(); };          // another filter: from the top
const ideasNew = () => { IDEA_FILTER = "new"; IDEA_SOURCE = IDEA_REGION = ""; IDEA_OPEN = undefined; PAGER.ideas = 1; return redrawOpen("ideas"); };
async function ideasPull(source, btn) {
  btn.disabled = true;
  const job = await api("POST", "/api/ideas/fetch", source ? { source } : {}).catch((x) => { btn.disabled = false; throw x; });
  watchJob(job, $("#id-job"), (j) => {
    if (j.status === "done") toast(source ? `New ideas from ${ideaLabel(source)} are in` : "New ideas are in"); else jobFailed(j, "Couldn't get new ideas");
    if ($("#id-job")) $("#id-job").innerHTML = "";
    redrawOpen("ideas");
  });
  redrawOpen("ideas");
}

const fillOnce = (el, html) => { if (el.idHtml !== html) el.innerHTML = el.idHtml = html; };      // (a list you have open stays open)
function drawIdeas() {
  const d = IDEAS, count = {}, one = Object.entries(d.sources || {}).filter(([k]) => k !== "mine" && k !== "ai");
  d.ideas.forEach((it) => { if (!it.hidden) count[ideaSrc(it)] = (count[ideaSrc(it)] || 0) + 1; });
  $("#id-status").textContent = d.fetching ? "Getting new ones, about a minute…" : d.fetched ? `Updated ${ago(d.fetched)}` : "";
  $("#id-fetch").disabled = !!d.fetching;
  $("#id-fetch").classList.toggle("primary", !d.ideas.length);
  fillOnce($("#id-seg"), Object.entries(IDEA_FILTERS).map(([k, v]) => `<button class="seg-btn ${k === IDEA_FILTER ? "on" : ""}" data-if="${k}" aria-pressed="${k === IDEA_FILTER}">${v}</button>`).join(""));
  fillOnce($("#id-src"), `<option value="">From everywhere</option>${Object.keys(d.sources || {}).map((k) => `<option value="${esc(k)}">${esc(ideaLabel(k))} (${count[k] || 0})</option>`).join("")}`);
  fillOnce($("#id-reg"), `<option value="">Every country</option>${Object.entries(d.regions || {}).map(([k, v]) => `<option value="${esc(k)}">${esc(v)}</option>`).join("")}`);
  $("#id-src").value = IDEA_SOURCE; $("#id-reg").value = IDEA_REGION;
  $("#id-pick").textContent = IDEA_PICK ? "Stop picking" : "Pick several";
  fillOnce($("#id-one"), one.map(([k, v]) => {
    const s = (d.source_state || {})[k] || {}, now = (d.fetching_sources || []).some((x) => x === k || x === ""), when = (d.pulled || {})[k];
    if (s.needs) return `<button class="id-src" data-goset="ideas" data-gokey="ideas.youtube_key"><span>${esc(v)}</span><small>needs a key, add it in Settings</small></button>`;
    return `<button class="id-src" data-fetch="${esc(k)}" ${now ? "disabled" : ""}><span>${esc(v)}</span>
      <small>${now ? "getting them…" : `${when ? "last " + ago(when) : "not yet"}${s.on === false ? " · off in Settings" : ""}`}</small></button>`;
  }).join(""));
  $("#id-truth").innerHTML = IDEA_TRUTH ? `<b>Is it true?</b> ${esc(IDEA_TRUTH)} <span class="muted">(the AI's view, check it)</span>` : "";
  drawBatchBar();
  const list = d.ideas.filter(ideaFits), pg = pageSlice("ideas", list, 30);
  const open = IDEA_PICK ? null : IDEA_OPEN === undefined ? pg.items[0]?.id : IDEA_OPEN;
  fillOnce($("#id-list"), pg.items.map((it) => ideaRow(it, it.id === open)).join("") + pagerHtml("ideas", pg, list.length, true)
    || `<div class="empty"><p>${d.ideas.length ? "No ideas here. Pick another list above." : d.fetching ? "Getting today's ideas…" : "No ideas yet. Get new ones, or add your own below."}</p></div>`);
  bindPager("ideas", () => { IDEA_OPEN = undefined; drawIdeas(); });
}
function drawBatchBar() {
  const n = IDEA_PICK?.size || 0;
  $("#id-batchbar").innerHTML = IDEA_PICK ? `<div class="id-batch"><span>${n ? `${n} picked. Each becomes its own video.` : "Tick up to 10 ideas. Each becomes its own video."}</span>
    <button id="id-batch" class="primary" ${n ? "" : "disabled"}>🎬 Make ${n > 1 ? `${n} videos` : "the video"}</button></div>` : "";
  if ($("#id-batch")) $("#id-batch").onclick = guard(() => openBatchDialog([...IDEA_PICK], IDEAS.ideas));
}
// the angle's own words ("Opens with: … Then: … Ends with: …") a line each
const ideaAngle = (s) => esc(s.replace(/ Keep it honest: .*/s, "").replace(/^(Opens with: .*?) (?=Then: )/s, "$1\n").replace(/; /g, "\n· ").replace(/ (?=Ends with: ")/, "\n"));
function ideaRow(it, open) {
  const from = `${ideaLabel(ideaSrc(it)).split(":")[0]}${it.region && it.source !== "mine" && it.region !== "WW" ? ` · ${it.region === "GB" ? "UK" : it.region}` : ""}`, id = esc(it.id), many = (it.titles || []).length;
  const head = `<span class="mk-from">${esc(from)}</span><span class="mk-topic">${esc(it.topic)}${it.used.length ? ` <span class="muted small">used in ${it.used.length} video${it.used.length > 1 ? "s" : ""}</span>` : ""}</span>${it.starred ? '<span class="ir-star" title="Starred">⭐</span>' : ""}`;
  if (IDEA_PICK) return `<label class="ir ir-head"><input type="checkbox" data-pick value="${id}" ${IDEA_PICK.has(it.id) ? "checked" : ""}>${head}</label>`;
  return `<div class="ir ${open ? "on" : ""}" data-idea="${id}"><button class="ir-head" data-open aria-expanded="${open}">${head}<span class="ir-chev" aria-hidden="true"></span></button>
    ${open ? `<div class="ir-body">${it.angle ? `<p>${ideaAngle(it.angle)}</p>` : ""}${it.trend && it.trend.toLowerCase() !== it.topic.toLowerCase() ? `<p class="muted small">Trending: ${esc(it.trend)}</p>` : ""}
      <p class="muted small">${esc([it.where, tplOf(it.template).name && `Fits as: ${tplOf(it.template).name}`].filter(Boolean).join(" · "))}</p>
      ${many ? `<p class="muted small">With one of these titles:</p><div class="chips">${it.titles.map((x, k) => `<button class="chip-btn" data-title="${k}">${esc(x)}</button>`).join("")}</div>` : ""}
      <div class="btns"><button class="primary" data-ia="use">Use this idea</button><button data-ia="titles">✨ ${many ? "Other titles" : "Suggest titles"}</button>
        <button data-ia="star">${it.starred ? "Remove the star" : "Star"}</button><button data-ia="hide">${it.hidden ? "Show it again" : "Hide"}</button></div></div>` : ""}</div>`;
}
async function ideaClick(e) {
  const row = e.target.closest("[data-idea]"), b = e.target.closest("button"), it = row && IDEAS.ideas.find((x) => x.id === row.dataset.idea);
  if (!it || !b) return;
  const change = async (what) => { await api("PUT", `/api/ideas/${encodeURIComponent(it.id)}`, what); Object.assign(it, what); if (pageOpen("ideas")) drawIdeas(); };
  if ("open" in b.dataset) {
    IDEA_OPEN = b.getAttribute("aria-expanded") === "true" ? null : it.id;
    drawIdeas();
    return $(`[data-idea="${CSS.escape(it.id)}"] .ir-head`)?.focus({ preventScroll: true });
  }
  if (b.dataset.title || b.dataset.ia === "use") { startWith(it, b.dataset.title ? it.titles[+b.dataset.title] : it.topic); location.hash = "#create"; return; }      // on to the choice, with this idea in the box
  IDEA_OPEN = it.id;
  if (b.dataset.ia === "star") return change({ starred: !it.starred });
  if (b.dataset.ia === "hide") {
    const was = it.hidden;
    IDEA_OPEN = undefined;
    await change({ hidden: !was });
    return was ? undefined : undoable("Hidden", async () => { await api("PUT", `/api/ideas/${encodeURIComponent(it.id)}`, { hidden: false }); redrawOpen("ideas"); });
  }
  if (b.dataset.ia === "titles") await busy(b, "✨ Thinking…", async () => {
    await api("POST", `/api/ideas/${encodeURIComponent(it.id)}/titles`, { model: CS.model });
    await redrawOpen("ideas");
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
        : '<b>Off.</b> <button class="linklike" data-goset="auto">Turn it on in Settings</button>'}</p>
      <p class="muted small">${st.last_run ? `Last ran ${ago(st.last_run)} (${esc(st.last_week || "")}).` : "Hasn't run yet."} It picks never-used ideas, starred first, a mix of kinds - and drafts are only drafts: you post them yourself.</p>`,
    buttons: [{ label: "▶ Run it now", primary: true, onClick: async () => {
      const r = await api("POST", "/api/plan/run");
      if (r.error) { toast(r.error, true); return false; }
      toast("This week's videos are on their way - follow them at the top right ✓");
    } }, { label: "Close" }],
  });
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
      <p class="muted small">Each idea gets its own title, script and shots, then they are made one after another. The bar at the top right shows how it goes.</p>`,
    buttons: [{ label: "Cancel", value: null }, { label: "🎬 Make them", primary: true, onClick: async (m) => {
      const job = await api("POST", "/api/batch", { ideas: picked.map((it) => it.id), length: $("#bt-len", m).value, brainrot: brainrotOn(),
        note: $("#bt-note", m).value.trim(), regulars: [...chosen], model: CS.model });
      IDEA_PICK = null;
      toast(`Making ${picked.length} video${picked.length > 1 ? "s" : ""} - follow it at the top right ✓`);
      watchJob(job, null, (j) => (j.status === "done" ? toast("All batch videos are queued to render") : jobFailed(j, "Not every video of the batch could be made")));
      redrawOpen("ideas");
    } }],
    onOpen: (m) => $$("[data-breg]", m).forEach((b) => b.onclick = () => {
      if (chosen.has(b.dataset.breg)) chosen.delete(b.dataset.breg); else chosen.add(b.dataset.breg);
      b.classList.toggle("on", chosen.has(b.dataset.breg));
    }),
  });
}
