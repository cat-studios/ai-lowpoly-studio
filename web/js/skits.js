"use strict";
/* Low Poly Studio - Skits page: an idea (or none) and a second character go in, a short joke story comes out as a finished video. */
JOB_ICON.skit = JOB_ICON.skit_write = "🎭";
PAGES.skits = pageSkits;

const SK = { idea: "", second: "", read: localStorage.getItem("lp_skits_read") === "1", texts: localStorage.getItem("lp_skits_texts") === "1", d: null, jobs: {}, mark: "", mine: new Set() };      // mine: written to be read, started in this window
const skBusy = (s) => !!s.job && s.job.status !== "failed";
const skOther = () => SK.d.characters.filter((c) => c.id !== SK.d.main);
// who is picked: the last choice, else who has played in a skit, else the first that can
const skSecond = () => { const can = skOther().filter((c) => !c.why); return can.find((c) => c.id === SK.second) || can.find((c) => c.played) || can[0]; };

/* ------------------------------------------------------------------ a new skit */
// what is missing for any skit at all, "" = nothing
function skMissing() {
  const main = SK.d.characters.find((c) => c.id === SK.d.main);
  if (SK.d.note) return SK.d.note;
  if (!main || main.why) return main?.why || "Pick a main character on the Characters page first.";
  if (!skOther().length) return "A skit needs two characters, and you have one. Add another on the Characters page, with its .vrm file from VRoid Studio.";
  return skSecond() ? "" : "None of your other characters can play in a skit yet. The reason is under each one.";
}
function skPeopleHtml() {
  const on = skSecond()?.id;
  return `<div class="asset-grid sk-people">${skOther().map((c) => `<button type="button" class="asset-card gp-card ${c.id === on ? "pick-on" : ""}" data-sksecond="${esc(c.id)}" aria-pressed="${c.id === on}" ${c.why ? "disabled" : ""}>
    <span class="asset-thumb">${c.picture ? `<img src="${esc(c.picture)}" alt="" loading="lazy">` : "🎭"}</span>
    <span class="asset-info"><span class="asset-name">${esc(c.name)}</span>
      ${c.why ? `<span class="muted small">${esc(c.why)}</span>` : c.played ? "" : `<span class="muted small">New in skits. Look the first video over: with some clothes skin shows through.</span>`}</span></button>`).join("")}</div>`;
}
// what the main character and the one picked are to each other, as the Characters page has it
function skBondHtml() {
  const c = skSecond(), b = c?.bond || {}, is = b.is || (b.kiss ? "" : "Friends"), says = [is, b.kiss ? "they may kiss" : ""].filter(Boolean).join(" · ");
  return c ? `<p class="sk-bond">${esc(says[0].toUpperCase() + says.slice(1))} <a href="#characters" id="sk-bond">Change</a></p>` : "";
}
function skFormHtml() {
  const missing = skMissing();
  return `<label>Idea (optional)<textarea id="sk-idea" rows="4" maxlength="300" placeholder="Leave it empty for a surprise, or write something like: an umbrella that is afraid of rain">${esc(SK.idea)}</textarea></label>
    ${skOther().length ? `<p class="sk-head">Second character</p>${skPeopleHtml()}${skBondHtml()}` : ""}
    ${missing ? `<p class="warn">${esc(missing)}</p>` : ""}
    <label class="check"><input type="checkbox" id="sk-texts" ${SK.texts ? "checked" : ""}> They text each other</label>
    <label class="check"><input type="checkbox" id="sk-read" ${SK.read ? "checked" : ""}> Let me read the story first</label>
    <div class="btns"><button class="primary" id="sk-make" ${missing ? "disabled" : ""}>🎬 Make a skit</button></div>`;
}
function skDrawForm() {
  const box = $("#sk-form");
  if (!box) return;
  box.innerHTML = skFormHtml();
  $("#sk-idea").oninput = (e) => { SK.idea = e.target.value; };
  $("#sk-read").onchange = (e) => { SK.read = e.target.checked; localStorage.setItem("lp_skits_read", SK.read ? "1" : ""); };
  if ($("#sk-bond")) $("#sk-bond").onclick = () => { CHAR_SEL = SK.d.main; };
  $("#sk-texts").onchange = (e) => { SK.texts = e.target.checked; localStorage.setItem("lp_skits_texts", SK.texts ? "1" : ""); };
  $$("[data-sksecond]", box).forEach((b) => { b.onclick = () => {
    SK.second = b.dataset.sksecond;
    localStorage.setItem("lp_skits_second", SK.second);
    skDrawForm();
    $(`[data-sksecond="${SK.second}"]`)?.focus();
  }; });
  $("#sk-make").onclick = guard((e) => busy(e.currentTarget, "Starting…", async () => {
    await skStart(SK.idea, skSecond().id, SK.read, SK.texts);
    SK.idea = $("#sk-idea") ? $("#sk-idea").value = "" : "";
  }));
}
async function skStart(idea, second, read, texts) {
  const r = await api("POST", "/api/skits", { idea, with: second, read, texts });
  if (read) SK.mine.add(r.key);
  toast(read ? "Writing the story. You can read it here when it's done." : "Making the skit. You can leave this page.");
  updateQueue();
  await skReload();
}
async function skMake(key, more = {}) {
  await api("POST", `/api/skits/${key}/make`, more);
  toast("Started. You can leave this page.");
  updateQueue();
  await skReload();
}

/* ------------------------------------------------------------------ the story to read */
const skStoryHtml = (d) => `<label>Title<input type="text" data-sktitle maxlength="60" value="${esc(d.title)}"></label>
  <p class="muted small">Change any line. Short ones work best, up to 9 words. An empty line is left out.</p>
  ${d.scenes.map((s, i) => `<div class="sk-scene" data-skscene><p class="muted small"><b>${i + 1}</b> · ${esc([s.where, s.things].filter(Boolean).join(" · "))}</p>
    ${s.lines.map((x) => `<label>${esc(x.name)}<textarea rows="1" maxlength="200" data-skline>${esc(x.say)}</textarea></label>`).join("") || `<p class="small">${esc(s.touch || "Nobody says anything")}.</p>`}</div>`).join("")}`;
async function skRead(key) {
  const d = await api("GET", `/api/skits/${key}`);
  const save = async (m) => {
    const now = { title: $("[data-sktitle]", m).value, lines: $$("[data-skscene]", m).map((s) => $$("[data-skline]", s).map((x) => x.value)) };
    if (now.title !== d.title || JSON.stringify(now.lines) !== JSON.stringify(d.scenes.map((s) => s.lines.map((x) => x.say)))) await api("PUT", `/api/skits/${key}`, now);
  };
  return openModal({ title: "The story", wide: true, body: skStoryHtml(d), buttons: [{ label: "Cancel", left: true, value: null },
    { label: "Save", onClick: async (m) => { await save(m); toast("Saved"); await skReload(); } },
    { label: "🎬 Make this one", primary: true, onClick: async (m) => { await save(m); await skMake(key); } }] });
}

/* ------------------------------------------------------------------ the skits made here */
function skRow(s) {
  const working = skBusy(s), failed = s.job && !working, stopped = failed && s.job.stopped;
  const state = working ? "" : failed ? (stopped ? "Stopped." : `It didn't work: ${s.job.last || "see Details"}`)
    : s.video ? "" : s.written ? (s.read ? "The story is ready to read." : "The story is written, the video isn't made yet.") : "Not finished.";
  const go = s.written ? `<button class="primary" data-skread>📖 Read the story</button><button data-skmake>🎬 ${failed && !s.read ? "Go on" : "Make this one"}</button>`
    : `<button class="primary" data-skmake>🔄 Try again</button>`;
  return `${s.video ? `<video src="${esc(s.video)}" ${s.cover ? `poster="${esc(s.cover)}"` : ""} controls preload="${s.cover ? "none" : "metadata"}" playsinline></video>` : ""}
    <div class="td-main"><b>${esc(s.title || "A new story")}</b>
      ${s.idea ? `<p class="muted small">Idea: ${esc(s.idea)}</p>` : ""}
      ${s.weak ? `<p class="small warn">⚠ ${s.second ? "The AI wasn't happy with this story" : "This story may be weak"}: ${esc(s.why || "no reason given")}</p>` : ""}
      ${state ? `<p class="small ${failed && !stopped ? "err" : ""}">${esc(state)}</p>` : ""}
      ${working ? "" : `<div class="btns">${s.video && !failed ? "" : s.video ? `<button class="primary" data-skmake>🔄 Try again</button>` : go}
        ${s.video && s.written ? `<button data-skpictures title="The same story and voices, with other rooms, colours and music">🎨 Other pictures</button>` : ""}
        ${s.title && s.second ? `<button data-sknew title="Another story from the same idea. This one stays.">✨ New story</button>` : ""}
        ${s.video ? `<a class="btn" href="#videos" data-skvideos>Open on the Videos page</a>` : ""}
        <button class="danger" data-skdel title="Remove this skit" aria-label="Remove this skit">🗑</button></div>`}
      <div data-skjob></div></div>`;
}
function skBind(el, s) {
  const on = (sel, fn) => { const b = $(sel, el); if (b) b.onclick = fn; };
  const start = (fn) => guard((e) => busy(e.currentTarget, "Starting…", fn));
  on("[data-skread]", guard(() => skRead(s.key)));
  on("[data-skmake]", start(() => skMake(s.key)));
  on("[data-skpictures]", start(() => skMake(s.key, { pictures: true })));
  on("[data-sknew]", start(() => skStart(s.idea, s.second, s.read, s.texts)));
  on("[data-skvideos]", () => { VID_FILTER = "all"; PAGER.videos = 1; });      // the newest are on its first page
  on("[data-skdel]", guard(async () => {
    if (!await uiConfirm(s.video ? `Remove “${s.title}”? The video and its story move to the trash.` : `Remove “${s.title || "this skit"}”? Its story moves to the trash.`,
      { title: "Remove this skit?", ok: "🗑 Remove", danger: true })) return;
    await api("DELETE", `/api/skits/${s.key}`);
    toast("Moved to the trash");
    await skReload();
  }));
}

// one watcher a job, however often the page is opened: its line moves along
function skJobLine(s) {
  if (!SK.jobs[s.job.id]) {
    const live = skBusy(s);
    watchJob(s.job, SK.jobs[s.job.id] = document.createElement("div"), async (j) => {
      const written = j.kind === "skit_write", done = j.status === "done";
      if (live) toast(done ? (written ? "Your story is ready to read ✓" : "Your skit is ready ✓") : j.stopped ? "Stopped" : written ? "The story couldn't be written" : "The skit couldn't be made", !done && !j.stopped);
      await skReload();
      if (written && done && SK.mine.delete(s.key) && pageOpen("skits") && !$(".modal-wrap")) await skRead(s.key);
    });
  }
  return SK.jobs[s.job.id];
}

// only what changed is drawn again: a video that plays goes on
function skDrawList() {
  const box = $("#sk-list");
  if (!box) return;
  const pg = pageSlice("skits", SK.d.skits, 10), old = new Map([...box.children].map((el) => [el.dataset.sk, el]));
  const rows = pg.items.map((s) => {
    const html = skRow(s);
    let el = old.get(s.key);
    if (!el || el.skHtml !== html) {
      const fresh = document.createElement("div");
      fresh.className = "panel td-row gp-row";
      Object.assign(fresh, { innerHTML: html, skHtml: html });
      fresh.dataset.sk = s.key;
      if (el) el.replaceWith(fresh);
      el = fresh;
    }
    skBind(el, s);
    const line = s.job && skJobLine(s), slot = $("[data-skjob]", el);
    if (line && line.parentNode !== slot) slot.replaceChildren(line);
    else if (!line) slot.replaceChildren();
    return el;
  });
  [...box.children].forEach((el) => { if (!rows.includes(el)) el.remove(); });
  rows.forEach((el, i) => { if (box.children[i] !== el) box.insertBefore(el, box.children[i] || null); });
  $("#sk-pager").innerHTML = pagerHtml("skits", pg, SK.d.skits.length);
  bindPager("skits", skDrawList);
  $("#sk-made").hidden = !SK.d.skits.length;
}
async function skReload() {
  if (!pageOpen("skits")) return;
  const d = await api("GET", "/api/skits").catch(() => null);
  if (!d || !pageOpen("skits") || !$("#sk-list")) return;
  SK.d = d;
  skDrawList();
}

// a job started elsewhere (the job panel, Resume after a restart, the phone), or a story that has its title now
function skLook() {
  const mark = JOBUI.jobs.filter((j) => j.kind.startsWith("skit")).map((j) => `${j.id} ${j.status} ${j.title}`).join("|");
  if (mark !== SK.mark && pageOpen("skits") && SK.d) { SK.mark = mark; skReload(); }
}
setInterval(skLook, 2000);

async function pageSkits() {
  SK.second ||= localStorage.getItem("lp_skits_second") || "";
  app.innerHTML = `<h2>Skits</h2><p class="muted">A short funny story with two of your characters. The studio writes it, records the voices and films it.</p>
    <div class="panel" id="sk-form"><p class="muted">Loading…</p></div>
    <div id="sk-made" hidden><h3>Your skits</h3></div><div id="sk-list"></div><div id="sk-pager"></div>`;
  const d = await api("GET", "/api/skits");
  if (!pageOpen("skits") || !$("#sk-form")) return;
  SK.d = d;
  skDrawForm();
  skDrawList();
}
