"use strict";
/* Low Poly Studio - Shared helpers: api, toasts, errors, job queue bar, voice editor, dialogs (openModal / uiConfirm / uiPrompt). */

const $ = (sel, el = document) => el.querySelector(sel);
const $$ = (sel, el = document) => [...el.querySelectorAll(sel)];
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const app = $("#app");
let META = null;
// where a post can be looked at: name, address
const SITES = { instagram: ["Instagram", "https://www.instagram.com/"], facebook: ["Facebook", "https://www.facebook.com/"], youtube: ["YouTube", "https://studio.youtube.com/"], tiktok: ["TikTok", "https://www.tiktok.com/"] };
const PAGES = {};          // page name -> function that draws it (each page file adds its own; web/js/boot.js routes)

// Long lists a page at a time (2026-12-04: 345 videos / 3,462 imported models drawn at once made the browser lag).
// 🎵 the song of an Instagram post: your list (Settings → Posting → 📸 Instagram), one by itself, or none
const igSongOptions = (songs, cur) => [["", "No song"], ...((songs || []).length ? [["auto", "Automatic - the one used longest ago"]] : []),
  ...(songs || []).map((s) => [s.id, `${s.title} - ${s.artist}`])].map(([v, l]) => `<option value="${esc(v)}" ${String(cur || "") === v ? "selected" : ""}>${esc(l)}</option>`).join("");

// pageSlice(key, list, size) -> {items, page, pages, from, to}; pagerHtml(key, pg, total) = the ⏴ 1 2 … ⏵ row;
// bindPager(key, redraw, root) wires its buttons. The page number is kept per list while the app is open.
const PAGER = {};
function pageSlice(key, list, size) {
  const pages = Math.max(1, Math.ceil(list.length / size));
  const page = Math.min(Math.max(1, PAGER[key] || 1), pages);
  PAGER[key] = page;
  const from = (page - 1) * size;
  return { items: list.slice(from, from + size), page, pages, from: from + 1, to: Math.min(list.length, from + size) };
}
function pagerHtml(key, pg, total, bottom = false) {
  if (pg.pages <= 1) return "";
  const nums = [...new Set([1, pg.page - 2, pg.page - 1, pg.page, pg.page + 1, pg.page + 2, pg.pages])]
    .filter((n) => n >= 1 && n <= pg.pages).sort((a, b) => a - b);
  const btn = (n, label, cls = "", say = "") => `<button class="chip-btn ${cls}" data-pager="${esc(key)}" data-pg="${n}"${say ? ` aria-label="${say}"` : ""}>${label}</button>`;
  let row = pg.page > 1 ? btn(pg.page - 1, "⏴", "", "Previous page") : "";
  nums.forEach((n, i) => { if (i && n - nums[i - 1] > 1) row += '<span class="muted">…</span>'; row += btn(n, n, n === pg.page ? "on" : ""); });
  if (pg.page < pg.pages) row += btn(pg.page + 1, "⏵", "", "Next page");
  return `<div class="pager"${bottom ? ' data-bottom="1"' : ""}>${row}<span class="muted small">${pg.from}-${pg.to} of ${total}</span></div>`;
}
function bindPager(key, redraw, root = document) {
  $$(`[data-pager="${key}"]`, root).forEach((b) => b.onclick = () => {
    PAGER[key] = +b.dataset.pg;
    const top = b.closest(".pager");
    const wasBottom = top && top.dataset.bottom;
    redraw();
    if (wasBottom) (document.querySelector(`[data-pager="${key}"]`) || app).scrollIntoView({ block: "start" });
  });
}

async function api(method, url, body, raw) {
  const opt = { method, headers: {} };
  if (raw) { opt.body = raw.body; opt.headers = raw.headers; }
  else if (body !== undefined) { opt.body = JSON.stringify(body); opt.headers["Content-Type"] = "application/json"; }
  const r = await fetch(url, opt);
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw Object.assign(new Error(data.error || r.statusText), { status: r.status });
  return data;
}
const refreshMeta = async () => { META = await api("GET", "/api/meta"); };

// act = {label, run}: a button in the message (Details). While an Undo stands there an ordinary message waits until it's gone
function toast(msg, error = false, act = null) {
  if (UNDOS.length && !error && !act) { toast.held = msg; return; }
  showToast(msg, error, act);
}
const UNDOS = [];              // the messages with Undo: each stands by itself, one above the other, #toast on top
function stackToasts() {
  let up = 0;
  for (const t of [...UNDOS, $("#toast")]) { t.style.marginBottom = `${up}px`; if (!t.hidden) up += t.offsetHeight + 8; }
}
const freeToast = () => { if (!UNDOS.length && $("#toast").hidden && toast.held) { const msg = toast.held; toast.held = null; showToast(msg); } };
function showToast(msg, error = false, act = null) {
  const t = $("#toast");
  t.textContent = msg;
  if (act) {
    const b = document.createElement("button");
    b.className = "linklike"; b.textContent = act.label;
    b.onclick = (e) => { e.stopPropagation(); t.hidden = true; act.run(); };      // (a click outside closes the job panel)
    t.append(b);
  }
  t.className = "toast" + (error ? " error" : "");
  t.hidden = false;
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => { t.hidden = true; freeToast(); }, act ? 10000 : error ? 6000 : 2500);
  stackToasts();
}
// something was deleted: a message with Undo. back = the server's "put back" -> what to say when it isn't simply back;
// it says no = its reason, and Undo again
function undoable(msg, back, error = false) {
  const t = document.createElement("div"), b = document.createElement("button");
  t.className = "toast" + (error ? " error" : ""); t.textContent = msg;
  b.className = "linklike"; b.textContent = "Undo";
  const end = () => { clearTimeout(timer); t.remove(); UNDOS.splice(UNDOS.indexOf(t), 1); stackToasts(); };
  const timer = setTimeout(() => { end(); freeToast(); }, 10000);
  b.onclick = async (e) => {
    e.stopPropagation();
    end();
    try { const said = await back(); showToast(said || "It's back", !!said); }
    catch (x) { if (isBug(x)) reportError(x); undoable(x.message, back, true); }
  };
  t.append(b);
  document.body.appendChild(t);
  UNDOS.push(t);
  stackToasts();
}
// a job didn't work: what happened, and Details opens its log
const showJob = (id) => { JOBUI.openLog = id; toggleJobPanel(true); };
const jobFailed = (j, msg) => (j.stopped ? toast("Stopped") : toast(msg, true, { label: "Details", run: () => showJob(j.id) }));
// the page's own errors go to the server log ("PAGE ERROR"), with the button pressed just before - so a bug like
// "e.currentTarget is null" is seen in logs/server-*.log without anyone having to report it
let LAST_ACTION = "";
document.addEventListener("click", (e) => {
  const b = e.target.closest && e.target.closest("button, a, [data-tab], .chip-btn");
  if (b) LAST_ACTION = (b.textContent || b.title || b.id || "").replace(/\s+/g, " ").trim().slice(0, 60);
}, true);
function reportError(e) {
  try {
    fetch("/api/client-error", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message: String((e && e.message) || e), stack: (e && e.stack) || "",
        page: location.hash.slice(1), action: LAST_ACTION }) }).catch(() => {});
  } catch { /* never let reporting break the page */ }
}
window.addEventListener("error", (ev) => reportError(ev.error || ev.message));
window.addEventListener("unhandledrejection", (ev) => reportError(ev.reason));
// a code bug (not a message from the server like "write the idea first") is also reported
const isBug = (e) => e instanceof TypeError || e instanceof ReferenceError || e instanceof RangeError || e instanceof SyntaxError;
const guard = (fn) => async (...a) => { try { await fn(...a); } catch (e) { if (isBug(e)) reportError(e); toast(e.message, true); } };
async function busy(btn, label, fn) {
  const old = btn.innerHTML; btn.disabled = true; btn.innerHTML = label;
  btn.dataset.busy = "";                                // (a redraw of the editor keeps it: vtimeline.js fill)
  try { return await fn(); } finally { delete btn.dataset.busy; btn.disabled = false; btn.innerHTML = old; }
}

function options(list, selected, labels = {}) {
  return list.map((v) => `<option value="${esc(v)}" ${String(v) === String(selected) ? "selected" : ""}>${esc(labels[v] ?? v)}</option>`).join("");
}
const ago = (t) => { const s = Date.now() / 1000 - t; return s < 60 ? "just now" : s < 3600 ? `${Math.floor(s / 60)} min ago` : s < 86400 ? `${Math.floor(s / 3600)} h ago` : new Date(t * 1000).toLocaleDateString(); };
const titleCase = (s) => s.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
// a character's name from the Characters page (anyone else: the word itself); two with the same name also show their id
const charName = (id) => { const all = META?.names || {}, name = all[id] || titleCase(id); return Object.values(all).filter((n) => n === name).length > 1 ? `${name} (${id})` : name; };

const WHERE = { "": "🎲 Inside or outside", inside: "Inside", outside: "Outside", air: "In the air (sky, space, sea)" };
const LIGHT = { "": "🎲 Any time", day: "Day", sunset: "Sunset", night: "Night" };
const LIGHT_ICON = { day: "☀", sunset: "🌅", night: "🌙" };
const COMFY_MODES = { required: "Required (always)", auto: "Only when needed", off: "Off" };

/* ------------------------------------------------------------------ leaving a page */
// a job can end long after its page was left: a page is only drawn again while it's the open one
const pageOpen = (name) => (location.hash || "#create").slice(1).split("/")[0] === name;
// (so every page stops after its first wait when it isn't the open one any more)
const redrawOpen = (name) => (pageOpen(name) ? PAGES[name]() : undefined);

// the open page's own check, true = something in it isn't saved (the editor, Settings); boot.js asks before another page opens
let UNSAVED = null;
const unsaved = () => !!(UNSAVED && UNSAVED());
window.addEventListener("beforeunload", (e) => { if (unsaved()) e.preventDefault(); });

// what differs between two versions of the settings: groups key by key, lists as a whole, null = the key is gone (settings.merge_patch)
function changesOf(old, now) {
  const out = {}, group = (x) => !!x && typeof x === "object" && !Array.isArray(x);
  for (const k of new Set([...Object.keys(old), ...Object.keys(now)])) {
    if (now[k] === undefined) { if (old[k] !== undefined) out[k] = null; }
    else if (group(old[k]) && group(now[k])) { const c = changesOf(old[k], now[k]); if (Object.keys(c).length) out[k] = c; }
    else if (JSON.stringify(old[k]) !== JSON.stringify(now[k])) out[k] = now[k];
  }
  return out;
}

/* ------------------------------------------------------------------ jobs */
// onGone: the server doesn't know it any more (a restart, or 50 newer jobs); without it onDone gets the job as failed, with `gone`
function watchJob(job, box, onDone, onGone) {
  // one status line where the job was started; its log lives in the job panel (the user, 2026-12-08: no little
  // terminal under every button - the panel already shows it)
  box = box || document.createElement("div");      // its page was left: keep following the job, show it nowhere
  box.innerHTML = `<div class="job-line"><span class="status ${job.status}">${job.status}</span> · ${esc(job.title)}
    <span class="muted small" data-jl></span> <button class="linklike" data-jopen title="The job panel: progress and the whole log">Details</button></div>`;
  const st = $(".status", box), line = $("[data-jl]", box);
  $("[data-jopen]", box).onclick = (e) => { e.stopPropagation(); showJob(job.id); };   // (a click outside closes the panel)
  let from = 0;
  const tick = async () => {
    let j;
    try { j = await api("GET", `/api/jobs/${job.id}?from=${from}`); } catch (e) {
      if (e.status !== 404) return setTimeout(tick, 2000);
      st.textContent = "stopped"; st.className = "status failed";
      line.textContent = "· The studio restarted, or finished this long ago";
      if (onGone) return onGone();
      if (onDone) await onDone({ ...job, status: "failed", stopped: true, gone: true });
      return toast(`The studio doesn't know this job any more (it restarted, or finished it long ago): ${job.title}`, true);
    }
    from = j.log_len;
    st.textContent = j.status; st.className = `status ${j.status}`;
    line.textContent = "· " + jobLine(j);
    updateQueue();
    if (j.status === "done" || j.status === "failed") { onDone && onDone(j); return; }
    setTimeout(tick, 1000);
  };
  tick();
}

/* ------------------------------------------------------------------ job progress (top-right bar + panel) */
// openLog = whose log is open, more = whose More, rest = every finished one
const JOBUI = { jobs: [], open: false, openLog: null, more: null, rest: false, logFrom: {}, logs: {}, timer: null, flash: null };
const JOB_ICON = { render: "🎬", set: "🏞", music: "🎵", sfx: "🔊", props: "🎨", fx: "✨", postiz: "📤", voice: "🗣", preview: "👀",
  instagram: "📸", facebook: "📘", youtube: "▶", tiktok: "🎵", gameplay: "🎮", skit: "🎭", skit_write: "🎭", ideas: "💡", cover: "🖼", visual: "🖼", gif: "🎞", batch: "🎬", stats: "📊", import: "📦", anim: "🕺" };
const jobName = (j) => j.title.replace(/^Render (?=.)/, "");          // (a video is called by its title: the icon says the rest)
const fmtDur = (s) => { s = Math.max(0, Math.round(s)); return s >= 3600 ? `${Math.floor(s / 3600)}h ${Math.floor(s % 3600 / 60)}m` : s >= 60 ? `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}` : `${s}s`; };
const fmtBytes = (b) => b >= 1e9 ? `${(b / 1e9).toFixed(1)} GB` : b >= 1e6 ? `${Math.round(b / 1e6)} MB` : `${Math.round(b / 1e3)} KB`;
// unix seconds -> the value of a datetime-local input, in this PC's time
function calLocal(ts) {
  const d = new Date(ts * 1000);
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
}

function jobEta(j) {
  if (j.status !== "running" || j.paused || !j.started || !(j.progress > 0.04) || j.progress >= 1) return null;
  const elapsed = Date.now() / 1000 - j.started - (j.paused_for || 0);     // time spent paused doesn't count
  return elapsed / j.progress * (1 - j.progress);
}
function jobPct(j) { return j.progress == null ? null : Math.round(j.progress * 100); }
function jobLine(j) {
  if (j.held) return "Waiting: gaming mode is on";
  if (j.status === "queued") return j.place > 1 ? `Waiting, number ${j.place} in line` : j.place ? "Waiting, it's the next one" : "Waiting in line…";
  if (j.look) return "It may already be there: no clear answer came back";
  if (j.stopped) return "Stopped";
  if (j.paused && j.paused_by === "game") return "⏸ Paused while you play · carries on by itself";
  if (j.paused) return `⏸ Paused${jobPct(j) != null ? ` at ${jobPct(j)}%` : ""}`;
  if (j.status === "done") return `Done${j.ended && j.started ? ` in ${fmtDur(j.ended - j.started)}` : ""}`;
  if (j.status === "failed") return j.last ? `Didn't work: ${j.last.replace(/^ERROR: /, "")}` : "Didn't work";
  const eta = jobEta(j);
  return [j.stage || j.last || "Working…", jobPct(j) != null ? `${jobPct(j)}%` : "", eta != null ? `about ${fmtDur(eta)} left` : ""].filter(Boolean).join(" · ");
}
function barHtml(j, cls = "") {
  const p = jobPct(j);
  const ind = j.status === "running" && p == null && !j.paused;
  const state = j.stopped ? "wait" : j.status === "failed" ? "bad" : j.status === "done" ? "good" : j.status === "queued" || j.paused ? "wait" : "";
  return `<span class="jb-track ${cls} ${state}"><span class="jb-fill ${ind ? "ind" : ""}" style="width:${ind ? 100 : j.status === "done" ? 100 : (p || 0)}%"></span></span>`;
}

async function updateQueue() {
  let jobs;
  try { jobs = await api("GET", "/api/jobs"); } catch { return scheduleQueue(5000); }
  const prev = JOBUI.jobs;
  JOBUI.jobs = jobs;
  // a job that just finished stays visible a few seconds with its result
  for (const j of jobs) {
    const before = prev.find((p) => p.id === j.id);
    if (before && (before.status === "running" || before.status === "queued") && (j.status === "done" || j.status === "failed")) {
      JOBUI.flash = { id: j.id, until: Date.now() + 8000 };
    }
  }
  drawQueue();
  if (JOBUI.open) drawJobPanel();
  scheduleQueue(jobs.some((j) => j.status === "running" || j.status === "queued") ? 1000 : 5000);
}
function scheduleQueue(ms) { clearTimeout(JOBUI.timer); JOBUI.timer = setTimeout(updateQueue, ms); }

function drawQueue() {
  const box = $("#queue");
  if (!box) return;
  const active = JOBUI.jobs.filter((j) => j.status === "running" || j.status === "queued");
  const flash = JOBUI.flash && Date.now() < JOBUI.flash.until ? JOBUI.jobs.find((j) => j.id === JOBUI.flash.id) : null;
  const j = active.find((x) => x.status === "running") || active.find((x) => x.place === 1) || active[0] || flash;
  if (!j) {
    box.innerHTML = JOBUI.jobs.length ? `<button class="jobbar idle" aria-label="Recent jobs" title="Recent jobs"><span class="jb-idle">✓ Idle</span></button>` : "";
  } else {
    const more = active.length - (active.includes(j) ? 1 : 0);
    box.innerHTML = `<button class="jobbar ${j.status}" aria-label="Jobs: ${esc(jobName(j))}">
      <span class="jb-ic">${JOB_ICON[j.kind] || "⚙"}</span>
      <span class="jb-text"><span class="jb-title">${esc(jobName(j))}</span><span class="jb-stage">${esc(jobLine(j))}</span>${barHtml(j)}</span>
      ${more > 0 ? `<span class="jb-badge" title="${more} more waiting">+${more}</span>` : ""}
    </button>`;
  }
  const btn = $(".jobbar", box);
  if (btn) btn.onclick = (e) => { e.stopPropagation(); toggleJobPanel(); };
}

function toggleJobPanel(force) {
  JOBUI.open = force ?? !JOBUI.open;
  let p = $("#jobpanel");
  if (!JOBUI.open) { if (p) p.remove(); JOBUI.openLog = JOBUI.more = null; JOBUI.rest = false; return; }
  if (!p) {
    p = document.createElement("div");
    p.id = "jobpanel";
    p.className = "jobpanel";
    p.setAttribute("role", "dialog");
    p.setAttribute("aria-label", "Jobs");
    document.body.appendChild(p);
    p.addEventListener("click", (e) => e.stopPropagation());
    p.onclick = guard((e) => { const b = e.target.closest("[data-do]"); if (b) return jobAct(b, JOBUI.jobs.find((j) => j.id === b.dataset.id)); });
  }
  drawJobPanel();
}
// a click outside closes it - not one in a popup it opened (Stop asks first)
document.addEventListener("click", (e) => { if (JOBUI.open && !e.target.closest?.(".modal-wrap")) toggleJobPanel(false); });
document.addEventListener("keydown", (e) => { if (e.key === "Escape" && JOBUI.open && !$(".modal-wrap")) toggleJobPanel(false); });

// a button of the panel; j = its job
async function jobAct(b, j) {
  const what = b.dataset.do;
  if (what === "close" || what === "everything") return toggleJobPanel(false);
  if (what === "rest") JOBUI.rest = !JOBUI.rest;
  if (what === "log") JOBUI.openLog = JOBUI.openLog === j.id ? null : j.id;
  if (what === "more") JOBUI.more = JOBUI.more === j.id ? null : j.id;
  if (["rest", "log", "more"].includes(what)) {
    await drawJobPanel();
    return what === "log" && j.status === "failed" && typeof refreshStatus === "function" ? refreshStatus() : undefined;      // (it's seen now)
  }
  if (what === "stop" && j.status === "running" && !await uiConfirm(`“${jobName(j)}”\nWhat it has done so far is thrown away. You can run it again from the beginning.`,
    { title: "Stop this job?", ok: "⏹ Stop", danger: true })) return;
  if (what === "retry" && SITES[j.kind] && !await uiConfirm(`“${jobName(j)}”\nIt goes out to ${SITES[j.kind][0]} straight away.`, { title: "Post it now?", ok: "Post now" })) return;
  b.disabled = true;
  try {
    if (["first", "up", "down"].includes(what)) await api("POST", `/api/jobs/${j.id}/move`, { to: what });
    else {
      const r = await api("POST", `/api/jobs/${j.id}/${what}`);
      toast(what === "stop" && !r.stopped ? "It had already finished" : { stop: j.status === "queued" ? "Taken out of the line" : "Stopped", pause: "Paused", resume: "Going on", retry: "Trying again" }[what]);
    }
  } finally { b.disabled = false; }
  updateQueue();
}

async function drawJobPanel() {
  const p = $("#jobpanel");
  if (!p) return;
  // what waits in its real order (lane by lane), what ended the newest first
  const LANE_ORDER = { render: 0, scene: 1, other: 2 }, is = (s) => JOBUI.jobs.filter((j) => j.status === s);
  const next = is("queued").sort((a, b) => (LANE_ORDER[a.lane] ?? 3) - (LANE_ORDER[b.lane] ?? 3) || (a.place || 0) - (b.place || 0));
  const past = JOBUI.jobs.filter((j) => j.status === "done" || j.status === "failed").sort((a, b) => (b.ended || 0) - (a.ended || 0));
  const all = JOBUI.rest || past.slice(5).some((j) => j.id === JOBUI.openLog);
  const btn = (j, what, label, cls = "", more = "") => `<button data-do="${what}" data-id="${esc(j.id)}" class="${cls}" ${more}>${label}</button>`;
  const acts = (j) => {
    if (j.status === "running") return (j.paused ? btn(j, "resume", "▶ Go on", "primary") : btn(j, "pause", "⏸ Pause")) + btn(j, "stop", "⏹ Stop");
    if (j.status === "queued") return btn(j, "more", "More", "ghost", `aria-expanded="${JOBUI.more === j.id}"`);
    if (j.status !== "failed") return "";
    return j.look ? `<a class="btn" href="${SITES[j.kind][1]}" target="_blank" rel="noopener">Look on ${SITES[j.kind][0]} first</a>` : btn(j, "retry", j.stopped ? "Run it again" : "Try again");
  };
  const more = (j) => {
    const first = (j.place || 1) <= 1, last = (j.place || 1) >= next.filter((x) => x.lane === j.lane).length;
    return `<div class="jp-more">${first ? "" : btn(j, "first", "Make it the next one") + btn(j, "up", "Earlier")}${last ? "" : btn(j, "down", "Later")}${btn(j, "stop", "Take it out", "danger")}</div>`;
  };
  const row = (j) => {
    const open = JOBUI.openLog === j.id;
    return `<div class="jp-job ${j.stopped ? "stopped" : j.status} ${open ? "open" : ""}"><span class="jb-ic">${JOB_ICON[j.kind] || "⚙"}</span>
        <div class="jp-main"><span class="jp-title">${esc(jobName(j))}</span><span class="jp-stage">${esc(jobLine(j))}</span>${j.status === "running" ? barHtml(j, "thin") : ""}</div>
        <div class="jp-acts">${acts(j)}${j.status === "queued" && !open ? "" : btn(j, "log", open ? "Hide details" : "Details", "ghost", `aria-expanded="${open}"`)}</div>
        ${j.status === "queued" && JOBUI.more === j.id ? more(j) : ""}${open ? `<div class="jp-open"><pre class="jp-log" data-id="${esc(j.id)}">${esc((JOBUI.logs[j.id] || []).join("\n")) || "Nothing to read yet."}</pre>
          <a href="#logs/job/${esc(j.id)}" data-do="everything">Everything about this job</a></div>` : ""}</div>`;
  };
  const part = (name, list, end = "") => (list.length ? `<section><h4>${name}</h4>${list.map(row).join("")}${end}</section>` : "");
  const html = `<div class="jp-head"><b>Jobs</b><button class="jp-x" data-do="close" aria-label="Close">✕</button></div>
    <div class="jp-list">${part("Making now", is("running"))}${part("Next", next)}${part("Finished", all ? past : past.slice(0, 5),
    past.length > 5 ? `<button class="ghost" data-do="rest">${all ? "Show fewer" : `Show ${past.length - 5} more`}</button>` : "")}
    ${JOBUI.jobs.length ? "" : '<p class="muted">Nothing yet. Videos, places, music and posts show up here while they are made.</p>'}</div>`;
  if (p.was !== html) {                                 // drawn every second: what you scrolled to and the button you are on stay
    const end = {}, list = $(".jp-list", p)?.scrollTop, on = p.contains?.(document.activeElement) && document.activeElement.dataset;
    $$(".jp-log", p).forEach((pre) => { end[pre.dataset.id] = pre.scrollTop + pre.clientHeight >= pre.scrollHeight - 24 ? "end" : pre.scrollTop; });
    p.innerHTML = p.was = html;
    if (list) $(".jp-list", p).scrollTop = list;
    if (on?.do) $(`[data-do="${on.do}"]${on.id ? `[data-id="${on.id}"]` : ""}`, p)?.focus({ preventScroll: true });
    const pre = $(".jp-log", p);
    if (pre) pre.scrollTop = [undefined, "end"].includes(end[pre.dataset.id]) ? pre.scrollHeight : end[pre.dataset.id];
  }
  const pre = $(".jp-log", p);
  if (pre) {
    const id = pre.dataset.id;
    // fetch new log lines for the open job
    try {
      const from = JOBUI.logFrom[id] || 0, j = await api("GET", `/api/jobs/${id}?open=1&from=${from}`);
      if (j.log.length && from === (JOBUI.logFrom[id] || 0)) {          // (else another draw brought these lines already)
        JOBUI.logs[id] = (JOBUI.logs[id] || []).concat(j.log).slice(-1500);
        JOBUI.logFrom[id] = j.log_len;
        const cur = $(`#jobpanel .jp-log[data-id="${id}"]`);
        if (cur) {
          const stick = cur.scrollTop + cur.clientHeight >= cur.scrollHeight - 24;
          cur.textContent = JOBUI.logs[id].join("\n");
          if (stick) cur.scrollTop = cur.scrollHeight;
        }
      }
    } catch { /* job gone */ }
  }
}

/* ------------------------------------------------------------------ voice editor (shared) */
const ENGINES = {
  local: "Local clone (free, Chatterbox)",
  edge: "Microsoft neural (free, online)",
  kokoro: "Kokoro (free, offline, light)",
  elevenlabs: "ElevenLabs (paid API)",
  windows: "Windows built-in (offline, robotic)",
};
// uploadUrl: where a reference voice goes (an actor's); charId = a character's (/api/characters/<id>/voice-ref)
// usual = what an empty field follows, as in settings.layered_voice: the voice in Settings, while it's the same kind of voice. The
// field shows that value and stays empty in the file (Settings' own box follows what the studio comes with)
const VOICE_PLAIN = { exaggeration: 0.5, rate: "+0%", pitch: "+0Hz", speed: 1, shift: 1 };
async function voiceEditor(box, voice, onChange, opts = {}) {
  const { charId, uploadUrl, noUpload } = opts;
  const upUrl = uploadUrl || (charId ? `/api/characters/${charId}/voice-ref` : "");
  const v = voice, all = opts.usual || META?.settings?.voice || {};
  v.engine = v.engine || all.engine || "edge";
  const usual = all.engine === v.engine ? all : {}, set = (k) => usual[k] != null && usual[k] !== "";
  const field = (k, label, type = "text", extra = "") =>
    `<label>${label}<input type="${type}" data-k="${k}" value="${esc(v[k] ?? "")}" ${extra}${k in VOICE_PLAIN
      ? ` placeholder="${esc(set(k) ? `${usual[k]}${opts.usual ? "" : " (from Settings)"}` : VOICE_PLAIN[k])}"` : ""}></label>`;
  let html = `<div class="row"><label>Kind of voice<select data-k="engine">${options(Object.keys(ENGINES), v.engine, ENGINES)}</select></label>`;
  let fine = "";                       // what few people touch: folded, unless something in it was changed
  if (v.engine === "local") {
    fine = field("exaggeration", "Emotion (0.25–1)", "number", 'step="0.05" min="0.25" max="1"');
    html += `</div><div class="help-box" style="margin-top:8px">Reference voice: <code>${esc(v.ref || (usual.ref ? `${usual.ref} (from Settings)` : "none (built-in voice)"))}</code>
      ${upUrl ? `<br><label style="margin-top:6px">Upload a new reference (10–30 s of clean speech you have rights to; wav/mp3/m4a)
      <input type="file" accept="audio/*" data-upload="voice"></label>` : noUpload ? `<br><span class="muted small">${esc(noUpload)}</span>` : ""}</div>`;
  } else if (v.engine === "edge") {
    v.name = v.name || usual.name || "en-US-AnaNeural";
    html += `<label>Voice<select data-k="name" data-edge><option value="${esc(v.name)}" selected>${esc(v.name)}</option></select></label>`;
    fine = field("rate", "Rate") + field("pitch", "Pitch");
    html += "</div>";
  } else if (v.engine === "kokoro") {
    v.name = v.name || usual.name || "af_heart";
    html += `<label>Voice<select data-k="name" data-kokoro><option value="${esc(v.name)}" selected>${esc(v.name)}</option></select></label>`;
    fine = field("speed", "Speed (1 = normal)", "number", 'step="0.05" min="0.5" max="2"');
    html += "</div>";
    html += `<div class="help-box" data-kokoro-state style="margin-top:8px">Checking Kokoro…</div>`;
  } else if (v.engine === "elevenlabs") {
    html += field("voice_id", "Voice ID") + field("model", "Model", "text", 'placeholder="eleven_multilingual_v2"') + "</div>";
    html += `<p class="help-box">Needs the <code>ELEVENLABS_API_KEY</code> environment variable set before starting the server.</p>`;
  } else html += "</div>";
  const tuned = ["exaggeration", "rate", "pitch", "speed", "shift"].some((k) => v[k] != null && v[k] !== "" && !(+v[k] === 1 && ["speed", "shift"].includes(k)));
  const from = opts.usual ? [] : Object.entries({ exaggeration: "emotion", rate: "rate", pitch: "pitch", speed: "speed", shift: "pitch shift" })
    .filter(([k]) => set(k) && (v[k] ?? "") === "" && String(usual[k]) !== String(VOICE_PLAIN[k]) && (k === "shift" || fine.includes(`data-k="${k}"`))).map(([k, l]) => `${l} ${usual[k]}`);
  html += `<details class="fine-tune" ${tuned || $(".fine-tune", box)?.open ? "open" : ""}><summary>Fine tuning${from.length ? ` <span class="muted small">- ${esc(from.join(", "))} from Settings</span>` : ""}</summary>
    <div class="row">${fine}${field("shift", "Extra pitch shift (1 = none)", "number", 'step="0.01" min="0.7" max="1.6"')}</div></details>`;
  box.innerHTML = html;
  $$("[data-k]", box).forEach((el) => el.addEventListener("change", () => {
    const k = el.dataset.k;
    let val = el.value;
    if (el.type === "number") val = val === "" ? undefined : Number(val);
    if (val === undefined || val === "") delete v[k]; else v[k] = val;
    if (k === "engine") { for (const key of Object.keys(v)) if (key !== "engine" && key !== "shift" && !(val === "local" && key === "ref")) delete v[key]; voiceEditor(box, v, onChange, opts); }
    onChange(v);
  }));
  const up = $("[data-upload=voice]", box);
  if (up) up.addEventListener("change", guard(async () => {
    const f = up.files[0]; if (!f) return;
    toast("Uploading reference voice…");
    const info = await api("POST", upUrl, undefined, { body: f, headers: { "X-Filename": encodeURIComponent(f.name) } });
    Object.assign(v, (info.profile || info).voice);
    toast("Reference voice saved");
    voiceEditor(box, v, onChange, opts);
    onChange(v);
  }));
  if (v.engine === "kokoro") {
    api("GET", "/api/voices/kokoro").then((k) => {
      const sel = $("[data-kokoro]", box), st = $("[data-kokoro-state]", box);
      if (sel) {
        const groups = { "American English": [], "British English": [] };
        k.voices.forEach((x) => groups[x.name[0] === "b" ? "British English" : "American English"].push(x));
        sel.innerHTML = Object.entries(groups).map(([g, xs]) => `<optgroup label="${g}">${xs.map((x) =>
          `<option value="${esc(x.name)}">${esc(x.label)}</option>`).join("")}</optgroup>`).join("");
        sel.value = v.name;
      }
      if (!st) return;
      if (k.installed) { st.textContent = "Runs on this PC's processor - no internet, no graphics card. No voice cloning (use Local clone for that)."; return; }
      st.innerHTML = `Kokoro isn't installed on this PC yet - until it is, videos use the Microsoft voice instead.
        <br><button type="button" data-kokoro-install style="margin-top:6px">⬇ Install Kokoro (about 1 GB download)</button><div data-kokoro-job></div>`;
      $("[data-kokoro-install]", st).onclick = guard(async () => {
        if (!await uiConfirm("Download and install Kokoro? It makes its own folder (tools/kokoro-venv) with PyTorch for the processor and the Kokoro voice model - about 1 GB from PyPI and Hugging Face. Your Local clone voices aren't touched.", { ok: "⬇ Install" })) return;
        const job = await api("POST", "/api/voices/kokoro/install");
        watchJob(job, $("[data-kokoro-job]", st), (j) => { if (j.status === "done") { toast("Kokoro installed"); voiceEditor(box, v, onChange, opts); } });
      });
    }).catch(() => {});
  }
  if (v.engine === "edge") {
    api("GET", "/api/voices/edge").then((list) => {      // a dropdown grouped by language, English first
      const sel = $("[data-edge]", box);
      if (!sel || !list.length) return;
      let lang;
      try { lang = new Intl.DisplayNames(["en"], { type: "language" }); } catch { lang = null; }
      const name = (loc) => { try { return lang ? lang.of(loc) : loc; } catch { return loc; } };
      const groups = {};
      for (const x of list) (groups[name(x.locale.split("-")[0])] ||= []).push(x);
      const order = Object.keys(groups).sort((a, b) => (b === "English") - (a === "English") || a.localeCompare(b));
      const short = (n) => n.replace(/^[a-z]{2,3}-[A-Z]{2,}-/, "").replace(/Neural$/, "");
      const known = list.some((x) => x.name === v.name);
      sel.innerHTML = (known ? "" : `<option value="${esc(v.name)}">${esc(v.name)}</option>`) + order.map((g) =>
        `<optgroup label="${esc(g)}">${groups[g].map((x) => `<option value="${esc(x.name)}" ${x.name === v.name ? "selected" : ""}>${esc(short(x.name))} · ${esc(x.gender)} · ${esc(name(x.locale))}</option>`).join("")}</optgroup>`).join("");
      sel.value = v.name;
    }).catch(() => {});
  }
}

/* ------------------------------------------------------------------ dialogs (used site-wide instead of prompt/confirm) */
// Closing a popup with something changed in it: a click beside it does nothing; ✕, Escape and a button that only closes ask
// first. Never asked: a primary button that only closes ("Done") = the changes count already; fields whose job was started.
// enter: false = Enter in a field presses nothing (what goes out needs a tap on the button that says so).
// changed: false = nothing to lose here; a function (touched) => bool for what isn't a field (a drawing, a picked card).
const fieldWas = (el) => (/^(checkbox|radio)$/.test(el.type) ? el.defaultChecked : el.options ? ([...el.options].find((o) => o.defaultSelected) || el.options[0])?.value ?? "" : el.defaultValue);
const fieldNow = (el) => (/^(checkbox|radio)$/.test(el.type) ? el.checked : el.value);
const fieldKept = (el) => el.type === "file" || "nosave" in el.dataset || /^\W*search/i.test(el.placeholder || "");      // (nothing of these is saved with the popup)
function openModal({ title, body = "", wide = false, buttons = [], onOpen, changed, enter = true } = {}) {
  return new Promise((resolve) => {
    const wrap = document.createElement("div");
    wrap.className = "modal-wrap";
    wrap.innerHTML = `<div class="modal ${wide ? "wide" : ""}" role="dialog" aria-modal="true" aria-label="${esc(title)}" tabindex="-1">
      <div class="modal-head"><h3>${esc(title)}</h3><button class="modal-x" aria-label="Close" title="Close (Esc)">✕</button></div>
      <div class="modal-body">${body}</div>
      <div class="modal-foot">${["left", "right"].map((side) => `<div class="foot-${side}">${buttons.map((b, i) => ((side === "left") === !!b.left)
        ? `<button data-mb="${i}" class="${b.primary && b.label !== "Close" ? "primary" : ""} ${b.danger ? "danger" : ""}">${b.label}</button>` : "").join("")}</div>`).join("")}</div></div>`;
    document.body.appendChild(wrap);
    document.body.classList.add("modal-open");
    const m = $(".modal", wrap);
    let done = false, asking = false;
    const touched = new Set(), inForce = buttons.some((b) => b.primary && !b.onClick);
    for (const kind of ["input", "change"]) m.addEventListener(kind, (e) => { if (!fieldKept(e.target)) touched.add(e.target); }, true);
    // shortcut: what is typed after a popup's job was started isn't asked about, until one popup starts several jobs
    const typed = () => [...touched].some((el) => fieldNow(el) !== fieldWas(el)) && !$(".inline-job .status:not(.failed)", m);
    const lose = () => (changed === undefined ? !inForce && typed() : changed && changed(typed));
    const leave = async (value) => {
      if (done || asking) return;
      if (lose()) {
        asking = true;
        const go = await uiConfirm("What you changed here isn't saved. If you close it now, it's gone.", { title: "Close without saving?", ok: "Close anyway", cancel: "Keep editing", danger: true });
        asking = false;
        if (!go) return;
      }
      close(value);
    };
    const onKey = (e) => {
      if ([...document.querySelectorAll(".modal-wrap")].pop() !== wrap) return;   // only the popup on top (a popup over the editor)
      if (e.key === "Escape") { e.preventDefault(); leave(null); }
      if (e.key === "Enter" && e.target.tagName === "INPUT" && e.target.type !== "range") {
        const p = enter ? buttons.findIndex((b) => b.primary) : -1;
        if (!enter) e.preventDefault();
        if (p >= 0) { e.preventDefault(); $(`[data-mb="${p}"]`, wrap).click(); }
      }
    };
    function close(value) {
      if (done) return;
      done = true;
      document.removeEventListener("keydown", onKey);
      wrap.classList.add("closing");
      setTimeout(() => { wrap.remove(); if (!$(".modal-wrap")) document.body.classList.remove("modal-open"); }, 140);
      resolve(value);
    }
    document.addEventListener("keydown", onKey);
    wrap.addEventListener("mousedown", (e) => { if (e.target === wrap && !lose()) close(null); });
    $(".modal-x", wrap).onclick = () => leave(null);
    buttons.forEach((b, i) => {
      $(`[data-mb="${i}"]`, wrap).onclick = async (ev) => {
        if (!b.onClick) return (b.primary ? close : leave)(b.value === undefined ? i : b.value);
        const btn = ev.currentTarget;
        btn.disabled = true;
        try {
          const r = await b.onClick(m, close);
          if (r !== false && !done && b.closes !== false) close(r === undefined ? (b.value === undefined ? i : b.value) : r);
        } catch (err) { toast(err.message, true); } finally { btn.disabled = false; }
      };
    });
    if (onOpen) onOpen(m, close);
    setTimeout(() => (m.querySelector("[autofocus]") || m.querySelector(".modal-body input:not([type=range]):not([type=color]), .modal-body textarea") || m.querySelector(".primary") || m).focus({ preventScroll: true }), 40);
  });
}
const uiConfirm = (message, { title = "Are you sure?", ok = "OK", cancel = "Cancel", danger = false } = {}) =>
  openModal({ title, body: `<p class="modal-msg">${esc(message).replace(/\n/g, "<br>")}</p>`,
    buttons: [{ label: cancel, value: false }, { label: ok, primary: !danger, danger, value: true }] }).then((v) => v === true);
const uiPrompt = (title, { label = "", value = "", placeholder = "", multiline = false, ok = "Save" } = {}) =>
  openModal({ title,
    body: `<label class="modal-field">${esc(label)}${multiline
      ? `<textarea rows="3" data-pv placeholder="${esc(placeholder)}">${esc(value)}</textarea>`
      : `<input type="text" data-pv value="${esc(value)}" placeholder="${esc(placeholder)}">`}</label>`,
    buttons: [{ label: "Cancel", value: null }, { label: ok, primary: true, onClick: (m) => $("[data-pv]", m).value.trim() || null }] });

// Copy text: navigator.clipboard only exists on https / localhost - the phone opens the studio over plain http on the LAN.
async function copyText(text) {
  if (navigator.clipboard && window.isSecureContext) return navigator.clipboard.writeText(text);
  const ta = document.createElement("textarea");
  ta.value = text; ta.setAttribute("readonly", ""); ta.style.position = "fixed"; ta.style.opacity = "0";
  document.body.appendChild(ta); ta.select();
  const ok = document.execCommand("copy");
  ta.remove();
  if (!ok) throw new Error("couldn't copy");
}
