"use strict";
/* Low Poly Studio - Gameplay page: a recording of a game goes in, a vertical video of its best parts comes out. */
JOB_ICON.gameplay = "🎮";
PAGES.gameplay = pageGameplay;

const GP_PIECE = 16 << 20;
const GP_TRIES = 20;
const GP_LENGTHS = { "15-30": "15-30 seconds", "30-60": "30-60 seconds", "60-90": "60-90 seconds" };
const GP_SOUNDS = { on: "On", quiet: "Quiet", off: "Off" };
const GP_MODES = { player: "Plays the game", teasing: "Teases you" };
const GP_SIDES = { right: "Right", left: "Left" };
const GP_SIZES = { normal: "Normal", small: "Small" };

function gpLast() {
  let kept = {};
  try { kept = JSON.parse(localStorage.getItem("lp_gameplay")) || {}; } catch { /* the usual ones */ }
  const one = (key, list, usual) => (list[kept[key]] ? kept[key] : usual);
  return { length: one("length", GP_LENGTHS, "30-60"), sound: one("sound", GP_SOUNDS, "on"), character: typeof kept.character === "string" ? kept.character : "",
    mode: one("mode", GP_MODES, "player"), side: one("side", GP_SIDES, "right"), size: one("size", GP_SIZES, "normal") };
}
// up = {file, have, id, error}: the upload of this window; it lives here, so the other pages don't stop it
const GP = { up: null, game: "", hint: "", ...gpLast(), tracks: {}, jobs: {}, all: [] };
const gpKeep = () => localStorage.setItem("lp_gameplay", JSON.stringify(Object.fromEntries(["length", "sound", "character", "mode", "side", "size"].map((k) => [k, GP[k]]))));
// who speaks: the last choice, else (never chosen, or deleted since) the active character
const gpWho = () => [GP.character, META.settings.active_character, ...META.characters].find((c) => c === "none" || META.characters.includes(c)) || "none";
const gpSending = () => !!GP.up && !GP.up.error;
window.addEventListener("beforeunload", (e) => { if (gpSending()) e.preventDefault(); });

/* ------------------------------------------------------------------ sending a file */
// piece by piece; after any trouble the studio is asked where it stands, so nothing is sent twice. -> the recording's id
async function gpUpload(file, { onProgress = () => {} } = {}) {
  let have = 0, fails = 0, now = null;
  for (;;) {
    try {
      now ||= await api("POST", "/api/gameplay/upload", { name: file.name, size: file.size, modified: Math.trunc(file.lastModified) });
      if (!now.id) throw new Error("no answer");
      if (now.have < have) throw Object.assign(new Error("This recording was removed."), { status: 404 });
      if (now.have > have) fails = 0;
      have = now.have;
      onProgress(have, now.id);
      if (now.ready) return now.id;
      now = await api("PUT", `/api/gameplay/upload/${now.id}?at=${have}`, undefined, { body: file.slice(have, have + GP_PIECE), headers: {} });
    } catch (e) {
      if (e.status < 500 && e.status !== 409) throw e;      // the studio said no: asking again changes nothing
      now = null;
      if (++fails >= GP_TRIES) throw new Error("Lost the connection to the studio. What was sent is kept.");
      await new Promise((r) => setTimeout(r, Math.min(fails, 15) * 1000));
    }
  }
}

// a file, sent and made into a video by itself
async function gpSend(file) {
  if (gpSending()) return toast("One recording at a time: this one is still being sent", true);
  const up = GP.up = { file, have: 0 };
  gpDrawUp();
  try {
    const id = await gpUpload(file, { onProgress: (have, id) => {
      const first = !up.id;
      Object.assign(up, { have, id });
      gpDrawUp();
      if (first) gpReload();
    } });
    GP.up = null;
    await gpMake(id);
  } catch (e) {
    if (isBug(e)) reportError(e);
    if (GP.up) GP.up = e.status === 404 ? null : { ...up, error: e.message };
    toast(e.status === 404 ? "The upload was removed" : e.message, e.status !== 404);
  }
  gpDrawUp();
  gpReload();
}

async function gpMake(id, steam) {
  const r = await api("POST", "/api/gameplay/make", { id, steam, game: GP.game, length: GP.length, sound: GP.sound, tracks: GP.tracks[id],
    character: gpWho(), mode: GP.mode, side: GP.side, size: GP.size, hint: gpSending() ? "" : GP.hint });      // (typed for the file on its way)
  if (!gpSending()) {                              // (what was typed for a file still on its way stays)
    GP.game = GP.hint = "";                        // the next recording may be another game
    if (pageOpen("gameplay") && $("#gp-game")) $("#gp-game").value = $("#gp-hint").value = "";
  }
  toast(r.note || "Making the video. You can leave this page.");
  updateQueue();
}

/* ------------------------------------------------------------------ Steam's own recordings */
function gpSteamHtml(d) {
  const settings = `<a href="#settings" data-goset="gameplay">Settings</a>`;
  const note = d.note ? `<p class="small warn" style="margin-top:0">${esc(d.note)}</p>` : "";
  if (!d.items.length) return `${note}<p class="modal-msg">${d.found ? `No Steam recordings yet. Switch on Game Recording in Steam, or set another folder in ${settings}.`
    : `Steam's recordings weren't found on the studio's PC. You can set their folder in ${settings}.`}</p>`;
  const pg = pageSlice("gpsteam", d.items, 24);
  return `${note}<p class="muted small" style="margin-top:0">Tap one and the video is made by itself.</p>
    <div class="asset-grid">${pg.items.map((r) => `<button type="button" class="asset-card gp-card" data-gpsteam="${esc(r.id)}">
      <span class="asset-thumb"><img src="/api/gameplay/steam/${encodeURIComponent(r.id)}/picture" alt="" loading="lazy"></span>
      <span class="asset-info"><span class="asset-name">${esc(r.game || "Unknown game")}</span>
        <span class="muted small">${esc(new Date(r.at * 1000).toLocaleString([], { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" }))}</span>
        <span class="muted small">${r.kind === "clip" ? "Clip · " : ""}${fmtDur(r.seconds)}</span></span></button>`).join("")}</div>
    <div>${pagerHtml("gpsteam", pg, d.items.length)}</div>`;
}
function gpSteam() {
  PAGER.gpsteam = 1;
  return openModal({ title: "Pick a Steam recording", wide: true, body: `<div id="gp-steam"></div>`, buttons: [{ label: "Close", value: null }], onOpen: (m, close) => {
    const box = $("#gp-steam", m);
    const load = async () => {
      box.innerHTML = `<p class="modal-msg">Looking for your recordings…</p>`;
      try { draw(await api("GET", "/api/gameplay/steam")); } catch (e) { box.innerHTML = `<p class="modal-msg err">${esc(e.message)}</p>`; }
    };
    const draw = (d) => {
      box.innerHTML = gpSteamHtml(d);
      bindPager("gpsteam", () => draw(d), box);
      $$("img", box).forEach((i) => { i.onerror = () => i.remove(); });
      $$("[data-gpsteam]", box).forEach((c) => { c.onclick = guard(async () => {
        box.inert = true;
        $$("img", box).forEach((i) => { if (!i.complete) i.remove(); });      // (pictures still on their way would hold the answer up)
        $(".asset-name", c).textContent = "Starting…";
        try { await gpMake(undefined, c.dataset.gpsteam); close(null); gpReload(); } catch (e) {
          if (e.status === 404) load(); else draw(d);
          throw e;
        } finally { box.inert = false; }
      }); });
    };
    load();
  } });
}

/* ------------------------------------------------------------------ where a game shows other players' names */
const GP_MOST = 12;                                 // as gamenames.MOST
// the box between two corners, in shares of the picture; never too thin to be one
function gpBox(a, b) {
  const side = (p, q) => {
    const [low, high] = [p, q].map((v) => Math.min(1, Math.max(0, v))).sort((x, y) => x - y), long = Math.max(0.01, high - low);
    return [Math.min(low, 1 - long), long];
  };
  const [x, w] = side(a.x, b.x), [y, h] = side(a.y, b.y);
  return { x, y, w, h };
}
const gpMarkHtml = (b, k) => `<button type="button" class="gp-mark" data-gpmark="${k}" aria-label="Place ${k + 1}: remove" style="left:${b.x * 100}%;top:${b.y * 100}%;width:${b.w * 100}%;height:${b.h * 100}%"></button>`;

async function gpBoxes(r) {
  const game = GP.game.trim() || r.game || await uiPrompt("Which game is this?", { label: "The marks are kept for this game", ok: "Next" });
  if (!game) return;
  const d = await api("GET", `/api/gameplay/boxes?game=${encodeURIComponent(game)}`);
  let boxes = d.boxes, timer = 0, draw;
  const was = JSON.stringify(boxes);
  return openModal({ title: `Names in ${game}`, wide: true, changed: () => JSON.stringify(boxes) !== was, body: `
    <p class="muted small" style="margin-top:0">Draw a box over each place where other players' names show up. Tap a box to remove it.</p>
    <div class="gp-pad" style="aspect-ratio:${r.w}/${r.h};width:min(100%, ${(55 * r.w / r.h).toFixed(2)}vh)"><img alt="A picture of the recording" draggable="false"><div data-gpmarks></div></div>
    <div class="gp-time"><button type="button" data-gpstep="-5" aria-label="5 seconds back">−5 s</button>
      <input type="range" min="0" max="${Math.floor(r.seconds)}" value="${Math.floor(r.seconds / 2)}" aria-label="Moment of the recording">
      <button type="button" data-gpstep="5" aria-label="5 seconds on">+5 s</button><span class="muted small" data-gpat></span></div>`,
    buttons: [{ label: "Usual places", left: true, onClick: () => { boxes = d.usual; draw(); return false; } }, { label: "Cancel", value: null },
      { label: "Save", primary: true, onClick: async () => {
        if (!boxes.length && !await uiConfirm(`No place is marked, so other players' names stay readable in videos of ${game}.`, { title: "Blur nothing?", ok: "Blur nothing", danger: true })) return false;
        await api("PUT", "/api/gameplay/boxes", { game, boxes, id: r.id });
        toast("Saved for every new video of this game. For this recording, make the video again.");
        gpReload();
      } }],
    onOpen: (m) => {
      const pad = $(".gp-pad", m), img = $("img", pad), time = $("input[type=range]", m), at = $("[data-gpat]", m);
      const show = () => { img.src = `/api/gameplay/${r.id}/still?at=${time.value}`; };
      const moved = () => { at.textContent = fmtDur(+time.value); clearTimeout(timer); timer = setTimeout(show, 250); };
      img.onerror = () => { at.textContent = "No picture of this moment. Try another."; };
      time.oninput = moved;
      $$("[data-gpstep]", m).forEach((b) => { b.onclick = () => { time.value = +time.value + +b.dataset.gpstep; moved(); }; });
      at.textContent = fmtDur(+time.value);
      show();

      draw = (more) => { $("[data-gpmarks]", pad).innerHTML = [...boxes, ...(more ? [more] : [])].map(gpMarkHtml).join(""); };
      const remove = (k, byKey) => {
        boxes = boxes.filter((_, i) => i !== k);
        draw();
        if (byKey) ($$(".gp-mark", pad)[Math.min(k, boxes.length - 1)] || $(".primary", m)).focus();
      };
      const spot = (e) => { const f = pad.getBoundingClientRect(); return { x: (e.clientX - f.left) / f.width, y: (e.clientY - f.top) / f.height, px: e.clientX, py: e.clientY }; };
      let from = null, drew = false;                // drew: the click that ends a drag removes nothing
      pad.onpointerdown = (e) => { if (e.isPrimary && !e.button) { from = spot(e); drew = false; } };
      pad.onpointermove = (e) => {
        if (!from || !e.isPrimary) return;
        const to = spot(e);
        if (!drew && Math.hypot(to.px - from.px, to.py - from.py) < 8) return;      // a finger is never quite still
        if (!drew) pad.setPointerCapture(e.pointerId);
        drew = true;
        draw(gpBox(from, to));
      };
      pad.onpointerup = (e) => {
        if (!from || !e.isPrimary) return;
        if (drew && boxes.length >= GP_MOST) toast(`At most ${GP_MOST} places`, true);
        else if (drew) boxes = [...boxes, gpBox(from, spot(e))];
        from = null;
        if (drew) draw();
      };
      pad.onpointercancel = () => { from = null; draw(); };
      pad.onclick = (e) => {
        const mark = e.target.closest("[data-gpmark]");
        if (mark && !(drew && e.detail)) remove(+mark.dataset.gpmark, !e.detail);      // (detail 0 = Enter or space)
      };
      pad.onkeydown = (e) => {
        if (!["Delete", "Backspace"].includes(e.key) || !e.target.dataset.gpmark) return;
        e.preventDefault();
        remove(+e.target.dataset.gpmark, true);
      };
      draw();
    } });
}

/* ------------------------------------------------------------------ the page */
function gpUpHtml() {
  const up = GP.up;
  if (!up) return `<p class="gp-word">Drop a recording here, or</p><div class="btns" style="margin:0;justify-content:center"><button class="primary" id="gp-pick">📂 Choose a recording</button><button id="gp-steam-pick">🎮 Pick a Steam recording</button></div>
    <p class="muted small">Any size. The video is made by itself, with the choices above.</p>`;
  const pct = Math.floor(up.have / up.file.size * 100);
  return `<p><b>${esc(up.file.name)}</b></p>
    <p class="${up.error ? "err" : "muted small"}">${up.error ? esc(up.error) : `Sending: ${pct}% of ${fmtBytes(up.file.size)}`}</p>
    <span class="jb-track" style="width:min(100%, 360px)"><span class="jb-fill" style="width:${pct}%"></span></span>
    ${up.error ? `<div class="btns" style="margin:0"><button class="primary" data-gpgo>🔄 Try again</button><button data-gpno>✕ Another file</button></div>`
      : `<p class="muted small">Keep the studio open until it's sent, on a phone the screen too. Its other pages are fine.</p>`}`;
}
function gpDrawUp() {
  const box = pageOpen("gameplay") && $("#gp-drop");
  if (!box) return;
  box.innerHTML = gpUpHtml();
  if ($("#gp-pick")) $("#gp-pick").onclick = () => $("#gp-file").click();
  if ($("#gp-steam-pick")) $("#gp-steam-pick").onclick = gpSteam;
  if ($("[data-gpgo]", box)) $("[data-gpgo]", box).onclick = () => gpSend(GP.up.file);
  if ($("[data-gpno]", box)) $("[data-gpno]", box).onclick = () => { GP.up = null; gpDrawUp(); };
}

const gpBusy = (r) => !!r.job && r.job.status !== "failed";
function gpRow(r) {
  const video = r.videos.at(-1), mine = GP.tracks[r.id] || [0];
  const facts = [new Date(r.added * 1000).toLocaleDateString([], { day: "numeric", month: "short", year: "numeric" }),
    r.seconds ? fmtDur(r.seconds) : "", fmtBytes(r.size), r.game ? r.name : ""].filter(Boolean);
  const bin = '<button class="danger" data-gpdel>🗑 Remove this recording</button>';
  return `${video ? `<video src="/media/${esc(video)}.mp4#t=0.5" controls preload="metadata" playsinline></video>` : ""}
    <div class="td-main"><b>${esc(r.game || r.name)}</b>
      <p class="muted small">${esc(facts.join(" · "))}</p>
      ${r.note ? `<p class="small warn">${esc(r.note)}</p>` : ""}
      ${r.seconds ? `${r.tracks.length > 1 && !gpBusy(r) ? `<div role="group" aria-label="Sound tracks"><p class="muted small">Sound tracks in the video</p>${r.tracks.map((t) =>
        `<label class="check"><input type="checkbox" data-gptrack="${t.index}"${mine.includes(t.index) ? " checked" : ""}> ${esc(t.title || `Track ${t.index + 1}`)}</label>`).join("")}</div>` : ""}
      ${gpBusy(r) ? "" : `<div class="btns"><button class="${video ? "" : "primary"}" data-gpmake>🎬 Make ${video ? "another" : "a"} video</button>
        <button data-gpnames>🙈 Hide players' names</button>
        ${video ? `<a class="btn" href="#videos" data-gpvideos>Open on the Videos page</a>` : ""}</div><p class="muted small" data-gpwith></p>
        <details class="gp-more"><summary>More</summary>${bin}</details>`}`
      : r.steam ? (gpBusy(r) ? "" : `<p class="small">Not copied from Steam yet.</p><div class="btns"><button class="primary" data-gpmake>🎬 Make a video</button></div><p class="muted small" data-gpwith></p><details class="gp-more"><summary>More</summary>${bin}</details>`)
      : `<p class="small">${GP.up?.id === r.id ? "Not all here yet." : `${Math.floor(r.have / r.size * 100)}% is here. Choose the same file again and it goes on.`}</p><div class="btns">${bin}</div>`}
      <div data-gpjob></div></div>`;
}

function gpBind(el, r) {
  const on = (sel, fn) => { const b = $(sel, el); if (b) b.onclick = fn; };
  $$("[data-gptrack]", el).forEach((c) => c.onchange = () => { GP.tracks[r.id] = $$("[data-gptrack]:checked", el).map((x) => +x.dataset.gptrack); });
  on("[data-gpmake]", guard((e) => busy(e.currentTarget, "Starting…", async () => { await gpMake(r.id); await gpReload(); })));
  on("[data-gpnames]", guard(() => gpBoxes(r)));
  on("[data-gpvideos]",() => { VID_FILTER = "all"; PAGER.videos = 1; });      // the newest are on its first page
  on("[data-gpdel]", guard(async () => {
    if (!await uiConfirm(`Remove “${r.name}”? It goes to the trash.${r.videos.length ? " Its videos stay." : ""}`, { title: "Remove this recording?", ok: "🗑 Remove", danger: true })) return;
    await api("DELETE", `/api/gameplay/${r.id}`);
    toast("Moved to the trash");
    await gpReload();
  }));
}

// one watcher a job, however often the page is opened: its line moves along
function gpJobLine(r) {
  if (!GP.jobs[r.job.id]) {
    const live = gpBusy(r);
    watchJob(r.job, GP.jobs[r.job.id] = document.createElement("div"), (j) => {
      if (live) { if (j.status === "done") toast("Your gameplay video is ready ✓"); else jobFailed(j, "The gameplay video couldn't be made"); }
      return gpReload();
    });
  }
  return GP.jobs[r.job.id];
}

// a job started elsewhere (Retry in the job panel, Resume after a restart, the phone) shows up on the open page too
const gpLook = () => { if (JOBUI.jobs.some((j) => j.kind === "gameplay" && ["queued", "running"].includes(j.status) && !GP.jobs[j.id])) gpReload(); };
setInterval(gpLook, 2000);

// only what changed is drawn again: a video that plays goes on
function gpDrawList() {
  const box = $("#gp-list");
  if (!box) return;
  const pg = pageSlice("gameplay", GP.all, 10), old = new Map([...box.children].map((el) => [el.dataset.gp, el]));
  const rows = pg.items.map((r) => {
    const html = gpRow(r);
    let el = old.get(r.id);
    if (!el || el.gpHtml !== html) {
      const fresh = document.createElement("div");
      fresh.className = "panel td-row gp-row";
      Object.assign(fresh, { innerHTML: html, gpHtml: html });
      fresh.dataset.gp = r.id;
      if (el) el.replaceWith(fresh);
      el = fresh;
    }
    gpBind(el, r);
    const line = r.job && gpJobLine(r), slot = $("[data-gpjob]", el);
    if (line && line.parentNode !== slot) slot.replaceChildren(line);
    return el;
  });
  [...box.children].forEach((el) => { if (!rows.includes(el)) el.remove(); });
  rows.forEach((el, i) => { if (box.children[i] !== el) box.insertBefore(el, box.children[i] || null); });
  $("#gp-pager").innerHTML = pagerHtml("gameplay", pg, GP.all.length);
  bindPager("gameplay", gpDrawList);
  $("#gp-head").hidden = !GP.all.length;
  gpHost();
}
async function gpReload() {
  if (!pageOpen("gameplay")) return;
  const d = await api("GET", "/api/gameplay").catch(() => null);
  if (!d || !pageOpen("gameplay") || !$("#gp-list")) return;
  GP.all = d.recordings;
  $("#gp-games").innerHTML = d.games.map((g) => `<option value="${esc(g)}"></option>`).join("");
  $("#gp-free").textContent = `${fmtBytes(d.free)} free on this PC.`;
  gpDrawList();
}

// {id: the name from the Characters page}; two with the same name also show their id
function gpNames(chars) {
  const known = Object.fromEntries(chars.map((c) => [c.profile.id, c.profile.name])), all = Object.values(known);
  return Object.fromEntries(META.characters.map((id) => {
    const name = known[id] || titleCase(id);
    return [id, all.filter((n) => n === name).length > 1 ? `${name} (${id})` : name];
  }));
}
// "No one" has no mode, side or size; beside each Make button stands what it will use (outside the row's html: a video that plays goes on)
function gpHost() {
  $$("[data-gphost]").forEach((el) => { el.style.display = gpWho() === "none" ? "none" : ""; });
  const who = gpWho() === "none" ? "no character" : (GP.names || {})[gpWho()] || titleCase(gpWho());
  $$("[data-gpwith]").forEach((el) => { el.textContent = `As chosen above: ${who}, ${GP_LENGTHS[GP.length]}, game sound ${GP_SOUNDS[GP.sound].toLowerCase()}.`; });
}

async function pageGameplay() {
  const names = GP.names = gpNames(await api("GET", "/api/characters").catch(() => []));
  if (!pageOpen("gameplay")) return;
  app.innerHTML = `<h2>Gameplay</h2>
    <div class="panel gp-form">
      <div class="row" style="margin-bottom:12px">
        <label>Character<select id="gp-character">${options([...META.characters, "none"], gpWho(), { ...names, none: "No one" })}</select></label>
        <label data-gphost>What the character does<select id="gp-mode">${options(Object.keys(GP_MODES), GP.mode, GP_MODES)}</select></label>
      </div>
      <div class="row">
        <label style="flex:2 1 200px">Game (optional)<input type="text" id="gp-game" list="gp-games" maxlength="80" autocomplete="off" value="${esc(GP.game)}"></label>
        <datalist id="gp-games"></datalist>
        <label>Length<select id="gp-length">${options(Object.keys(GP_LENGTHS), GP.length, GP_LENGTHS)}</select></label>
        <label>Game sound<select id="gp-sound">${options(Object.keys(GP_SOUNDS), GP.sound, GP_SOUNDS)}</select></label>
      </div>
      <details class="cw-more" data-gphost><summary>More</summary><div class="row">
        <label style="flex:2 1 200px">Hint (optional)<input type="text" id="gp-hint" maxlength="300" autocomplete="off" placeholder="Worth a comment, e.g. my first try" value="${esc(GP.hint)}"></label>
        <label>Side<select id="gp-side">${options(Object.keys(GP_SIDES), GP.side, GP_SIDES)}</select></label>
        <label>Size<select id="gp-size">${options(Object.keys(GP_SIZES), GP.size, GP_SIZES)}</select></label>
      </div></details>
      <div class="gp-drop" id="gp-drop"></div>
      <input type="file" id="gp-file" accept="video/*,.mp4,.mov,.m4v,.mkv,.webm,.avi,.flv" hidden></div>
    <div id="gp-head" hidden><h3>Your recordings</h3><p class="muted small" id="gp-free"></p></div>
    <div id="gp-list"></div><div id="gp-pager"></div>`;
  gpDrawUp();
  $("#gp-file").onchange = (e) => { const f = e.target.files[0]; e.target.value = ""; if (f) gpSend(f); };
  $("#gp-game").oninput = (e) => { GP.game = e.target.value; };
  $("#gp-hint").oninput = (e) => { GP.hint = e.target.value; };
  for (const k of ["length", "sound", "character", "mode", "side", "size"]) $(`#gp-${k}`).onchange = (e) => { GP[k] = e.target.value; gpKeep(); gpHost(); };
  gpHost();
  await gpReload();
}

// anywhere on the page: a file dropped beside the field would open in the browser and end the studio's page
for (const kind of ["dragover", "dragleave", "drop"]) document.addEventListener(kind, (e) => {
  if (!pageOpen("gameplay") || !e.dataTransfer?.types.includes("Files")) return;
  e.preventDefault();
  $("#gp-drop")?.classList.toggle("over", kind === "dragover");
  if (kind !== "drop") return;
  if (e.dataTransfer.files.length > 1) return toast("One recording at a time", true);
  if (e.dataTransfer.files[0]) gpSend(e.dataTransfer.files[0]);
});
