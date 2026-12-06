// 📅 Calendar page: posts waiting for their time on the post calendar (pipeline/schedule.py, web/schedule_web.py)
// and what was posted. Schedule a post from the Videos page (📸 Instagram / 📘 Facebook → 📅 Schedule).
const CAL = { year: null, month: null };
const CAL_DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const CAL_STATUS = { waiting: "📅 waiting", posting: "⏳ posting", posted: "✓ posted", failed: "⚠ failed",
  cancelled: "✕ cancelled", missed: "⚠ missed" };

function calLocal(ts) {
  const d = new Date(ts * 1000);
  return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
}

async function pageCalendar() {
  const now = new Date();
  if (CAL.year === null) { CAL.year = now.getFullYear(); CAL.month = now.getMonth() + 1; }
  app.innerHTML = `<h2>📅 Calendar</h2><p class="muted">Loading…</p>`;
  const [d, vids] = await Promise.all([api("GET", `/api/schedule?year=${CAL.year}&month=${CAL.month}`),
    VID_ALL.length ? Promise.resolve(VID_ALL) : api("GET", "/api/videos").catch(() => [])]);
  const titles = {};
  for (const v of vids || []) titles[v.key] = v.title || v.name;
  const plat = d.platforms || {};
  const icon = (it) => (plat[it.platform] || {}).icon || "📤";
  const name = (it) => titles[it.video] || it.video;
  const hm = (ts) => new Date(ts * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  const first = new Date(CAL.year, CAL.month - 1, 1);
  const lead = (first.getDay() + 6) % 7;                      // Monday first
  const days = new Date(CAL.year, CAL.month, 0).getDate();
  const byDay = {};
  for (const it of d.items || []) (byDay[new Date(it.at * 1000).getDate()] ||= []).push(it);
  const isToday = (n) => now.getFullYear() === CAL.year && now.getMonth() + 1 === CAL.month && now.getDate() === n;
  const cells = [];
  for (let i = 0; i < lead; i++) cells.push('<div class="cal-day cal-blank"></div>');
  for (let n = 1; n <= days; n++) {
    cells.push(`<div class="cal-day ${isToday(n) ? "today" : ""}"><div class="cal-n">${n}</div>${(byDay[n] || []).map((it) =>
      `<button class="cal-item st-${esc(it.status)}" data-cal="${esc(it.id)}" title="${esc(name(it))} - ${esc(CAL_STATUS[it.status] || it.status)}">${hm(it.at)} ${icon(it)} ${esc(name(it))}</button>`).join("")}</div>`);
  }
  const monthName = first.toLocaleDateString([], { month: "long", year: "numeric" });
  const up = d.upcoming || [];
  app.innerHTML = `<h2>📅 Calendar</h2>
    <p class="muted small">Posts the studio publishes by itself at their time (it has to be running then). Schedule one on the Videos page: 📸 Instagram or 📘 Facebook → 📅 Schedule. Time slots: ${esc((d.times || []).join(", "))} (Settings → 📸 Instagram → Post calendar). Postiz drafts keep their own calendar in Postiz.</p>
    <div class="cal-bar"><button data-calm="-1">◀</button><b>${esc(monthName)}</b><button data-calm="1">▶</button><button data-calm="0">Today</button></div>
    <div class="cal-grid">${CAL_DAYS.map((x) => `<div class="cal-head">${x}</div>`).join("")}${cells.join("")}</div>
    <div class="panel" style="margin-top:12px"><h4 style="margin:0 0 6px">Coming up</h4>${up.length ? up.map((it) =>
      `<div class="cal-row"><button class="cal-item st-${esc(it.status)}" data-cal="${esc(it.id)}">${esc(new Date(it.at * 1000).toLocaleString([], { weekday: "short", month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" }))} ${icon(it)} ${esc(name(it))}${it.spec?.trial ? " · 🧪 trial" : ""}</button>${it.status === "waiting" ? `<button class="cal-del" data-caldel="${esc(it.id)}" title="Delete this scheduled post">🗑</button>` : ""}</div>`).join("")
      : '<p class="muted small" style="margin:0">Nothing scheduled.</p>'}</div>`;
  $$("[data-calm]").forEach((b) => b.onclick = () => {
    const k = +b.dataset.calm;
    if (!k) { CAL.year = now.getFullYear(); CAL.month = now.getMonth() + 1; }
    else { const t = new Date(CAL.year, CAL.month - 1 + k, 1); CAL.year = t.getFullYear(); CAL.month = t.getMonth() + 1; }
    pageCalendar();
  });
  const all = Object.fromEntries([...(d.items || []), ...up].map((it) => [it.id, it]));
  $$("[data-caldel]").forEach((b) => b.onclick = guard(async () => {
    const it = (d.upcoming || []).find((x) => x.id === b.dataset.caldel);
    if (it && await calDelete(it)) pageCalendar();
  }));
  $$("[data-cal]").forEach((b) => b.onclick = guard(() => calItem(all[b.dataset.cal], name(all[b.dataset.cal]), plat)));
}

async function calDelete(it) {
  const msg = it.status === "posted"
    ? "Take this post off the calendar? It stays on the platform - only the calendar entry goes."
    : "Delete this scheduled post? It won't be posted. (The video stays.)";
  if (!await uiConfirm(msg, { ok: "🗑 Delete", danger: true })) return false;
  await api("POST", `/api/schedule/${it.id}/delete`); toast("Deleted from the calendar");
  return true;
}

async function calItem(it, title, plat) {
  if (!it) return;
  const p = plat[it.platform] || { label: it.platform, icon: "📤" };
  const open = ["waiting", "missed", "failed", "cancelled"].includes(it.status) && !it.direct;
  const body = `<p><b>${esc(title)}</b></p>
    <p class="small">${p.icon} ${esc(p.label)}${it.spec?.trial ? " · 🧪 trial reel" : ""} · ${esc(CAL_STATUS[it.status] || it.status)}${it.direct ? " (posted straight away)" : ""}</p>
    ${it.error ? `<p class="small err">${esc(it.error)}</p>` : ""}
    ${it.permalink ? `<p class="small"><a href="${esc(it.permalink)}" target="_blank" rel="noopener">Open the post</a></p>` : ""}
    ${it.spec?.caption ? `<label class="muted small">Caption</label><textarea rows="4" data-calcap ${open ? "" : "disabled"} maxlength="${it.platform === "facebook" ? 5000 : 2200}">${esc(it.spec.caption)}</textarea>` : ""}
    ${open ? `<label class="muted small">When</label><input type="datetime-local" data-calwhen value="${calLocal(it.at)}">`
      : `<p class="small">${esc(new Date(it.at * 1000).toLocaleString())}</p>`}`;
  const buttons = [{ label: "Close", value: null }];
  if (!it.direct && it.status !== "posting") buttons.unshift({ label: "🗑 Delete", danger: true, left: true, onClick: async () => {
    if (!await calDelete(it)) return false;
  } });
  if (open) {
    if (it.status === "waiting") buttons.unshift({ label: "✕ Cancel this post", danger: true, left: true, onClick: async () => {
      if (!await uiConfirm("Take this post off the calendar? (The video stays.)", { ok: "Cancel the post", danger: true })) return false;
      await api("DELETE", `/api/schedule/${it.id}`); toast("Taken off the calendar");
    } });
    buttons.push({ label: `${p.icon} Post now`, onClick: async () => {
      if (!await uiConfirm("Post it now? It goes live straight away.", { ok: "Post now" })) return false;
      await api("POST", `/api/schedule/${it.id}/now`); toast("Posting - see the job panel");
    } });
    buttons.push({ label: "💾 Save", primary: true, onClick: async (m) => {
      const v = $("[data-calwhen]", m).value;
      const cap = $("[data-calcap]", m);
      await api("PUT", `/api/schedule/${it.id}`, { at: v ? new Date(v).getTime() / 1000 : null, spec: cap ? { caption: cap.value } : null });
      toast("Saved ✓");
    } });
  }
  const r = await openModal({ title: "📅 Scheduled post", body, buttons });
  if (r !== null) pageCalendar();
}

PAGES.calendar = pageCalendar;
