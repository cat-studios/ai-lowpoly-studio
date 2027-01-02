"use strict";
/* Low Poly Studio - The router and the start-up (loaded last), and the status dot. */

/* ------------------------------------------------------------------ router */
Object.assign(PAGES, { create: pageCreate, ideas: pageIdeas, sets: pageSets, assets: () => pageAssets(), sound: () => pageSound(), audio: () => { history.replaceState(null, "", "#sound"); return pageSound("music"); }, videos: pageVideos, stats: pageStats, characters: pageCharacters, settings: pageSettings });
async function route() {
  const at = location.hash, page = (location.hash || "#create").slice(1).split("/")[0];     // "#logs/job/<id>" -> logs
  const item = page === "audio" ? "sound" : ["skits", "gameplay", "ideas"].includes(page) ? "create" : page;      // the menu item it belongs to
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
  if (!jobs.length) { if (force) toast("Nothing was stopped"); return; }
  if (!force && jobs.every((j) => INTR_SEEN.has(j.id))) return;
  jobs.forEach((j) => INTR_SEEN.add(j.id));
  sessionStorage.setItem("lp_intr_seen", JSON.stringify([...INTR_SEEN]));
  INTR_OPEN = true;
  const when = (t) => new Date(t * 1000).toLocaleString([], { weekday: "short", hour: "2-digit", minute: "2-digit" }), some = jobs.some((j) => !j.look);
  const was = (j) => (j.status !== "running" ? "Was waiting" : `Was running${j.progress != null ? `, ${Math.round(j.progress * 100)} % done` : ""}`) + (j.stopped_at ? `, stopped ${when(j.stopped_at)}` : "");
  const body = `<p>${some ? "Go on with the ticked ones? A video keeps the pictures it has already." : "Look before you post again."}</p>
    <div class="intr-list">${jobs.map((j) => `<label class="intr-row">${j.look ? "<i></i>" : `<input type="checkbox" data-intr="${esc(j.id)}" ${j.tick ? "checked" : ""}>`}
      <span><b>${esc(jobName(j))}</b><span class="muted small">${esc(was(j))}</span>${j.why ? `<span class="small intr-why">${esc(j.why)}</span>` : ""}
      ${j.look ? `<a class="btn" href="${SITES[j.kind][1]}" target="_blank" rel="noopener">Look on ${SITES[j.kind][0]} first</a>` : ""}</span></label>`).join("")}</div>`;
  await openModal({ title: "The studio restarted and these stopped", body, changed: false, buttons: [
    { label: "Forget them", left: true, onClick: async () => {
      if (!await uiConfirm("They are taken off this list. Nothing is deleted, and you can start them again yourself.", { title: "Forget them?", ok: "Forget them" })) return false;
      await api("POST", "/api/jobs/interrupted/dismiss", {}); toast("Forgotten");
    } },
    { label: "Not now", value: null },
    ...(some ? [{ label: "Go on with these", primary: true, onClick: async (m) => {
      const ids = $$("[data-intr]", m).filter((c) => c.checked).map((c) => c.dataset.intr);
      if (!ids.length) { toast("Tick at least one, or press Not now", true); return false; }
      const x = await api("POST", "/api/jobs/interrupted/resume", { ids });
      const rest = jobs.length - ids.length;
      if (rest) await api("POST", "/api/jobs/interrupted/dismiss", { ids: jobs.map((j) => j.id).filter((i) => !ids.includes(i)) });
      toast(`Going on with ${x.jobs.length}${rest ? `, ${rest} left out` : ""}`);
      updateQueue();
    } }] : []),
  ] }).finally(() => { INTR_OPEN = false; });
}
setInterval(() => { if (!document.hidden) askInterrupted(); }, 30000);
document.addEventListener("visibilitychange", () => { if (!document.hidden) askInterrupted(); });

/* ---- the status dot (top bar): yellow or red only for what a video or a post needs (web/status_web.py) */
let STATUS = null;
async function refreshStatus() {
  try { STATUS = await api("GET", "/api/status"); } catch { return; }
  const dot = document.getElementById("status-dot");
  if (!dot) return;
  dot.className = "status-dot " + STATUS.level;
  dot.title = STATUS.checks.filter((c) => ["warn", "bad"].includes(c.level)).map((c) => c.detail).join("\n") || "Everything works";
  dot.setAttribute("aria-label", dot.title);
}
function statusHtml() {
  const of = (...l) => STATUS.checks.filter((c) => l.includes(c.level)), need = of("bad", "warn"), notes = of("note"), fine = of("ok");
  const row = (c) => `<div class="stt ${c.level}"><div><b>${esc(c.detail)}</b><span class="muted small">${esc(c.fix || c.name)}</span></div>
    ${c.go === "jobs" ? "<button data-jobs>Show them</button>" : c.go ? `<button data-goset="${esc(c.go)}">Open Settings</button>` : ""}</div>`;
  return `${need.length ? `<h4>⚠ ${need.length === 1 ? "One thing needs" : `${need.length} things need`} a look</h4>${need.map(row).join("")}` : '<p class="stt-good">✓ You can make and post videos.</p>'}
    ${notes.length ? `<h4>Good to know</h4>${notes.map(row).join("")}` : ""}
    <details class="stt-fine"><summary>${need.length || notes.length ? "Everything else is fine" : "What was checked"} (${fine.length})</summary>${fine.map((c) => `<p><span>${esc(c.name)}</span><span class="muted">${esc(c.detail)}</span></p>`).join("")}</details>`;
}
function openStatus() {
  const show = async (m) => { await refreshStatus(); $("#stt", m).innerHTML = STATUS ? statusHtml() : "<p>Couldn't ask the studio how it is.</p>"; };     // (the asking takes seconds)
  openModal({ title: "Does everything work?", body: `<div id="stt">${STATUS ? statusHtml() : '<p class="muted">Looking...</p>'}</div>`,
    onOpen: (m, close) => { show(m); m.addEventListener("click", (e) => { if (e.target.closest("[data-jobs]")) { close(null); toggleJobPanel(true); } }); },
    buttons: [{ label: "🔄 Check again", left: true, onClick: async (m) => { await show(m); return false; } }, { label: "Close" }] });
}
// how high the bar on top really is, for what has to stand right under it (it grows with a second row, and while a job runs)
new ResizeObserver(() => document.documentElement.style.setProperty("--bar", `${$(".top").offsetHeight}px`)).observe($(".top"));
document.getElementById("status-dot")?.addEventListener("click", () => openStatus());
refreshStatus();
setInterval(refreshStatus, 120000);
