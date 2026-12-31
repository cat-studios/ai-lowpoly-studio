"use strict";
/* Low Poly Studio - The router and the start-up (loaded last), and the status dot. */

/* ------------------------------------------------------------------ router */
Object.assign(PAGES, { create: pageCreate, ideas: pageIdeas, sets: pageSets, assets: () => pageAssets(), audio: pageAudio, videos: pageVideos, stats: pageStats, characters: pageCharacters, settings: pageSettings });
async function route() {
  const at = location.hash, page = (location.hash || "#create").slice(1).split("/")[0];     // "#logs/job/<id>" -> logs
  const item = page === "audio" ? "assets" : ["skits", "gameplay", "ideas"].includes(page) ? "create" : page;      // the menu item it belongs to
  $$(".top nav a").forEach((a) => a.classList.toggle("on", a.dataset.page === item));
  $$(".top nav details").forEach((d) => { d.open = false; d.classList.toggle("on", !!$("a.on", d)); });
  try { startRoute(page); makingRow(makingNow()); await (PAGES[page] || pageCreate)(); } catch (e) { if (location.hash === at) app.innerHTML = `<p class="err">${esc(e.message)}</p>`; }      // (else another page is open by now)
}
// the menu's dropdowns, and the editor's Preview: one open at a time; a choice, a tap outside or Escape closes it
// (pointerdown, caught first: the job bar keeps its clicks to itself, and an iPhone sends none for an empty spot)
const closeMenus = (e) => { $$(".top nav details[open], .vt-menu[open]").forEach((d) => { if (!d.contains(e.target) || (e.type === "click" && e.target.closest("a"))) d.open = false; }); };
document.addEventListener("pointerdown", closeMenus, true);
document.addEventListener("click", closeMenus, true);
document.addEventListener("keydown", (e) => {
  const d = e.key === "Escape" && $(".top nav details[open], .vt-menu[open]");
  if (d) { d.open = false; $("summary", d).focus(); }
});
let ASKING = false;
window.addEventListener("hashchange", async (e) => {
  if (!ASKING && !unsaved()) return route();
  const to = location.hash;
  // shortcut: the address is put back by overwriting the step just taken, so after Cancel on the browser's back button that step is gone from its history
  history.replaceState(null, "", e.oldURL);
  if (ASKING) return;
  ASKING = true;
  const go = await uiConfirm("You have changes that aren't saved. If you leave now, they're gone.", { title: "Leave without saving?", ok: "Leave anyway", danger: true });
  ASKING = false;
  if (!go) return;
  UNSAVED = null;
  history.replaceState(null, "", to);
  route();
});
(async () => {
  try { await refreshMeta(); } catch (e) { app.innerHTML = `<p class="err">Can't reach the server: ${esc(e.message)}</p>`; return; }
  route();
  updateQueue();          // reschedules itself: every second while something runs, every 5 s when idle
  askInterrupted();
})();

/* ---- 🔁 jobs a restart / reboot stopped (web/jobsave.py): offered again, ticked = resume. Checked when the page
   opens, every 30 s and when you come back to the tab - a tab left open over a reboot (the phone) asks too; it used to
   ask once a tab, ever (the user, 2026-12-14: "isn't always popping up"). Later = not again for those jobs in this tab,
   but jobs a NEW restart stopped are asked about. */
const INTR_SEEN = new Set(JSON.parse(sessionStorage.getItem("lp_intr_seen") || "[]"));
let INTR_OPEN = false;
async function askInterrupted(force) {
  if (INTR_OPEN || (!force && document.querySelector(".modal-wrap"))) return;   // never over another popup: next check
  let r;
  try { r = await api("GET", "/api/jobs/interrupted"); } catch { return; }
  const jobs = r.jobs || [];
  if (!jobs.length) { if (force) toast("Nothing was stopped by a restart"); return; }
  if (!force && jobs.every((j) => INTR_SEEN.has(j.id))) return;
  jobs.forEach((j) => INTR_SEEN.add(j.id));
  sessionStorage.setItem("lp_intr_seen", JSON.stringify([...INTR_SEEN]));
  INTR_OPEN = true;
  const when = (t) => t ? new Date(t * 1000).toLocaleString([], { weekday: "short", hour: "2-digit", minute: "2-digit" }) : "";
  const body = `<p class="small">The studio was restarted while ${jobs.length === 1 ? "this job was" : "these jobs were"} waiting or running. Tick the ones to start again - a render keeps the frames it had already made.</p>
    <div class="intr-list">${jobs.map((j) => `<label class="check intr-row"><input type="checkbox" data-intr="${esc(j.id)}" ${j.tick ? "checked" : ""}>
      <span><b>${esc(j.title)}</b><br><span class="muted small">${j.status === "running" ? `was running${j.progress != null ? ` (${Math.round(j.progress * 100)} %${j.stage ? " · " + esc(j.stage) : ""})` : ""}` : "was waiting"}${j.stopped_at ? " · stopped around " + esc(when(j.stopped_at)) : ""}</span>
      ${j.why ? `<br><span class="small err">⚠ ${esc(j.why)}</span>` : ""}</span></label>`).join("")}</div>`;
  const ticked = (m) => $$("[data-intr]", m).filter((c) => c.checked).map((c) => c.dataset.intr);
  await openModal({ title: "🔁 Jobs stopped by a restart", body, changed: false, buttons: [
    { label: "Dismiss all", danger: true, left: true, onClick: async () => {
      if (!await uiConfirm("Forget all of these? (Nothing is deleted - you can start them again yourself.)", { ok: "Dismiss" })) return false;
      await api("POST", "/api/jobs/interrupted/dismiss", {}); toast("Dismissed");
    } },
    { label: "Later", value: null },
    { label: "▶ Resume ticked", primary: true, onClick: async (m) => {
      const ids = ticked(m);
      if (!ids.length) { toast("Tick at least one, or press Later", true); return false; }
      const x = await api("POST", "/api/jobs/interrupted/resume", { ids });
      const rest = jobs.length - ids.length;
      if (rest) await api("POST", "/api/jobs/interrupted/dismiss", { ids: jobs.map((j) => j.id).filter((i) => !ids.includes(i)) });
      toast(`▶ ${x.jobs.length} job(s) started again${rest ? ` - ${rest} left out` : ""}`);
      updateQueue();
    } },
  ] }).finally(() => { INTR_OPEN = false; });
}
setInterval(() => { if (!document.hidden) askInterrupted(); }, 30000);
document.addEventListener("visibilitychange", () => { if (!document.hidden) askInterrupted(); });

/* ---- the status dot (top bar): every service the studio needs, green / amber / red (web/status_web.py) */
const STATUS_ICON = { ok: "🟢", warn: "🟡", bad: "🔴" };
let STATUS = null;
async function refreshStatus() {
  try { STATUS = await api("GET", "/api/status"); } catch { return; }
  const dot = document.getElementById("status-dot");
  if (!dot) return;
  dot.className = "status-dot " + STATUS.level;
  const bad = STATUS.checks.filter((c) => c.level !== "ok").map((c) => c.name);
  dot.title = bad.length ? "Needs a look: " + bad.join(", ") : "Everything is running";
}
async function openStatus() {
  await refreshStatus();
  if (!STATUS) return toast("Couldn't ask the studio for its status", true);
  openModal({ title: "Studio status", wide: true,
    body: `<div class="status-list">${STATUS.checks.map((c) => `<div class="status-row ${c.level}">
      <span class="status-ic">${STATUS_ICON[c.level]}</span><b>${esc(c.name)}</b>
      <span class="muted small">${esc(c.detail)}</span>${c.fix ? `<span class="status-fix small">→ ${esc(c.fix)}</span>` : ""}</div>`).join("")}</div>
      <p class="muted small" style="margin:10px 0 0">Checked ${new Date(STATUS.time * 1000).toLocaleTimeString()}.</p>`,
    buttons: [{ label: "🔄 Check again", onClick: async (m) => { await refreshStatus(); $(".modal-x", m.parentElement)?.click(); setTimeout(openStatus, 200); return false; } },
      { label: "Close", primary: true }] });
}
document.getElementById("status-dot")?.addEventListener("click", () => openStatus());
refreshStatus();
setInterval(refreshStatus, 120000);
