// 📅 Calendar page: what didn't go out, what goes out when (pipeline/schedule.py, web/schedule_web.py), and the month with what was
// posted. Nothing here posts without a question that says so. A post that may already be there is never offered "Try again".
const CAL = { year: null, month: null, open: null, look: 0 };           // open = is the month unfolded, null = as the page thinks best; look = the timer while something goes out
const CAL_DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const CAL_STATUS = { waiting: "📅 waiting", posting: "⏳ posting", posted: "✓ posted", failed: "⚠ failed",
  cancelled: "✕ cancelled", missed: "⚠ missed" };
const calMaybe = (it) => /^maybe posted/.test(it.error || "");      // (schedule.maybe)
const calStatus = (it) => (calMaybe(it) ? "⚠ maybe posted" : CAL_STATUS[it.status] || it.status);
const calName = (it, plat) => (plat[it.platform] || {}).label || it.platform;
// what happened, in one sentence; what the platform itself said is in the post's popup
function calWhy(it, plat) {
  const where = calName(it, plat);
  if (it.look) return calMaybe(it) ? `${where} gave no clear answer. It may already be there.` : /deleted/.test(it.error || "") ? `It was posted on ${where} meanwhile.` : `The studio stopped while it was posting. It may already be on ${where}.`;
  if (it.status === "missed") return /deleted/.test(it.error || "") ? "Its time passed while it was deleted." : "Its time passed while the studio was off.";
  return /^you looked/.test(it.error || "") ? `You looked: it isn't on ${where}.` : `${where} didn't take it.`;
}
const calTime = (ts, more = {}) => new Date(ts * 1000).toLocaleString([], { hour: "2-digit", minute: "2-digit", ...more });
// one video that goes out on several platforms at once is one line: [[posts], ...] in the order they came
function calGroups(items) {
  const out = new Map();
  for (const it of items) { const k = `${it.video} ${Math.floor(it.at / 60)}`; (out.get(k) || out.set(k, []).get(k)).push(it); }
  return [...out.values()];
}

async function pageCalendar() {
  if (!pageOpen("calendar")) return;                         // (a change saved after you left)
  const now = new Date();
  if (CAL.year === null) { CAL.year = now.getFullYear(); CAL.month = now.getMonth() + 1; }
  if (!$("#cal")) app.innerHTML = `<h2>Calendar</h2><p class="muted">Loading…</p>`;
  const asked = `${CAL.year}-${CAL.month}`;
  const [d, vids] = await Promise.all([api("GET", `/api/schedule?year=${CAL.year}&month=${CAL.month}`),
    VID_ALL.length ? Promise.resolve(VID_ALL) : api("GET", "/api/videos").catch(() => [])]);
  if (!pageOpen("calendar") || asked !== `${CAL.year}-${CAL.month}`) return;      // (an answer for the month before the last click)
  const titles = {};
  for (const v of vids || []) titles[v.key] = v.title || v.name;
  const plat = d.platforms || {}, wrong = d.wrong || [], up = d.upcoming || [];
  const near = wrong.filter((it) => Date.now() / 1000 - it.at < 7 * 86400), late = wrong.filter((it) => !near.slice(0, 4).includes(it));      // a week later nobody tries again: folded
  const icon = (it) => (plat[it.platform] || {}).icon || "📤";
  const name = (it) => titles[it.video] || it.video;
  const first = new Date(CAL.year, CAL.month - 1, 1);
  const lead = (first.getDay() + 6) % 7;                      // Monday first
  const days = new Date(CAL.year, CAL.month, 0).getDate();
  const byDay = {};
  for (const it of d.items || []) (byDay[new Date(it.at * 1000).getDate()] ||= []).push(it);
  const isToday = (n) => now.getFullYear() === CAL.year && now.getMonth() + 1 === CAL.month && now.getDate() === n;
  const ids = (g) => esc(g.map((it) => it.id).join(","));
  const worst = (g) => ["failed", "missed", "posting", "waiting", "posted", "cancelled"].find((s) => g.some((it) => it.status === s)) || g[0].status;
  const strip = (g) => `<button class="cal-item st-${esc(worst(g))}" data-cal="${ids(g)}" title="${esc(name(g[0]))} - ${esc(g.map((it) => `${calName(it, plat)}: ${stripEmoji(calStatus(it))}`).join(", "))}">${calTime(g[0].at)} ${g.map(icon).join(" ")} ${esc(name(g[0]))}</button>`;
  const cells = [];
  for (let i = 0; i < lead; i++) cells.push('<div class="cal-day cal-blank"></div>');
  for (let n = 1; n <= days; n++) {
    const g = calGroups(byDay[n] || []);
    cells.push(`<div class="cal-day ${isToday(n) ? "today" : ""}"><div class="cal-n">${n}</div>${g.map(strip).join("")}
      ${g.length ? `<button class="cal-dots" data-cal="${ids(g.flat())}" aria-label="${n}: ${g.length} video${g.length === 1 ? "" : "s"}">${g.slice(0, 4).map((x) => `<i class="st-${esc(worst(x))}"></i>`).join("")}</button>` : ""}</div>`);
  }
  const monthName = first.toLocaleDateString([], { month: "long", year: "numeric" });
  const gone = (it) => `<div class="cal-bad"><div class="cal-bad-t"><b>${esc(name(it))}</b><span>${icon(it)} ${esc(calWhy(it, plat))} <span class="muted small">${esc(calTime(it.at, { weekday: "short", month: "short", day: "numeric" }))}</span></span></div>
      <div class="btns">${it.look ? `<a class="btn" href="${esc(it.permalink || SITES[it.platform]?.[1] || "#videos")}" target="_blank" rel="noopener">Look on ${esc(calName(it, plat))} first</a><button data-calthere="${esc(it.id)}">It's there</button><button data-calnot="${esc(it.id)}">It isn't there</button>`
        : `<button data-calagain="${esc(it.id)}">Try again</button><button class="ghost" data-calnew="${esc(it.id)}">Pick another time</button>`}</div></div>`;
  const next = (g) => `<div class="cal-row"><span class="cal-when">${esc(calTime(g[0].at, { weekday: "short", month: "short", day: "numeric" }))}</span><b>${esc(name(g[0]))}</b>
      <span class="cal-to">${g.map((it) => `<button class="cal-plat" data-cal="${esc(it.id)}" title="Change this post">${icon(it)} ${esc(calName(it, plat))}${it.status === "posting" ? " · going out now" : it.spec?.trial ? " · trial" : ""}</button>`).join("")}</span></div>`;
  const spread = CAL.open ?? (!matchMedia("(max-width: 760px)").matches && !!(up.length || wrong.length || (d.items || []).length));
  app.innerHTML = `<div id="cal"><h2 class="page-title">Calendar</h2>
    ${wrong.length ? `<section class="panel ${near.length ? "cal-wrong" : ""}">${near.length ? `<h3>⚠ ${near.length === 1 ? "One post" : `${near.length} posts`} ${near.some((it) => it.look) ? (near.length === 1 ? "needs a look" : "need a look") : "didn't go out"}</h3>${near.slice(0, 4).map(gone).join("")}` : ""}
      ${late.length ? `<details class="cal-rest" ${CAL.rest ? "open" : ""}><summary>${late.length} ${near.length > 4 ? "more" : `older post${late.length === 1 ? "" : "s"} that didn't go out`}</summary>${late.map(gone).join("")}</details>` : ""}</section>` : ""}
    <section class="panel"><h3>Coming up</h3>${up.length ? calGroups(up).map(next).join("") : `<p class="muted">Nothing is planned. Pick a video and send it out, now or at a time you choose.</p><a class="btn cal-go" href="#videos">🎬 Pick a video</a>`}</section>
    <details class="cal-month" ${spread ? "open" : ""}><summary>The month</summary>
      <div class="cal-bar"><button data-calm="-1" aria-label="Month before">⏴</button><b>${esc(monthName)}</b><button data-calm="1" aria-label="Next month">⏵</button><button data-calm="0">Today</button></div>
      <div class="cal-grid">${CAL_DAYS.map((x) => `<div class="cal-head">${x}</div>`).join("")}${cells.join("")}</div></details>
    <p class="muted small">The studio posts by itself, so it has to be running at that time. Usual times: ${esc((d.times || []).join(", "))}. <button class="linklike" data-goset="when">Change them</button>. Postiz drafts have their own calendar, in Postiz.</p></div>`;
  $$("[data-calm]").forEach((b) => b.onclick = () => {
    const k = +b.dataset.calm;
    CAL.open = true;                                           // (an empty month stays open while you leaf through)
    if (!k) { CAL.year = now.getFullYear(); CAL.month = now.getMonth() + 1; }
    else { const x = new Date(CAL.year, CAL.month - 1 + k, 1); CAL.year = x.getFullYear(); CAL.month = x.getMonth() + 1; }
    pageCalendar();
  });
  const fold = $(".cal-month");
  if (fold) fold.ontoggle = () => { if (fold.open !== spread) CAL.open = fold.open; };
  const rest = $(".cal-rest");
  if (rest) rest.ontoggle = () => { CAL.rest = rest.open; };
  clearTimeout(CAL.look);
  if (up.some((it) => it.status === "posting")) CAL.look = setTimeout(() => { if (pageOpen("calendar")) pageCalendar().catch(() => {}); }, 5000);
  const all = Object.fromEntries([...(d.items || []), ...up, ...wrong].map((it) => [it.id, it]));
  const show = async (list) => {
    if (list.length === 1) return calItem(list[0], name(list[0]), plat);
    const id = await openModal({ title: new Set(list.map(name)).size === 1 ? name(list[0]) : new Date(list[0].at * 1000).toLocaleDateString([], { weekday: "long", month: "long", day: "numeric" }),
      body: `<div class="cal-list">${list.map((it) => `<button data-one="${esc(it.id)}"><b>${calTime(it.at)} ${icon(it)} ${esc(calName(it, plat))}</b><span>${esc(name(it))}</span><span class="muted small">${esc(calStatus(it))}</span></button>`).join("")}</div>`,
      buttons: [{ label: "Close", value: null }], onOpen: (m, close) => $$("[data-one]", m).forEach((b) => b.onclick = () => close(b.dataset.one)) });
    if (id) await calItem(all[id], name(all[id]), plat);
  };
  $$("[data-cal]").forEach((b) => b.onclick = guard(() => show(b.dataset.cal.split(",").map((id) => all[id]))));
  for (const [sel, there] of [["calthere", true], ["calnot", false]]) $$(`[data-${sel}]`).forEach((b) => b.onclick = guard(() => calAnswer(all[b.dataset[sel]], there, plat)));
  $$("[data-calnew]").forEach((b) => b.onclick = guard(() => show([all[b.dataset.calnew]])));
  $$("[data-calagain]").forEach((b) => b.onclick = guard(() => calAgain(all[b.dataset.calagain], name(all[b.dataset.calagain]), plat)));
}

// what the question before posting says: where, and that it's now
const calNow = (it, plat) => (it.platform === "tiktok" && !it.spec?.direct ? "It goes to your TikTok inbox as a draft, straight away." : `It goes live on ${calName(it, plat)} straight away.`);
// you looked: the list and the calendar say so from now on
async function calAnswer(it, there, plat) {
  let r;
  try { r = await api("POST", "/api/schedule/answer", { video: it.video, platform: it.platform, there, at: it.maybe_at ?? null }); } finally { pageCalendar(); }
  toast(there ? "Good, it counts as posted" : r.waits ? `Then it still goes out at its time: ${calTime(r.waits, { weekday: "short", month: "short", day: "numeric" })}` : it.direct ? "Then it isn't posted. You can send it from Videos" : "Then it isn't posted. You can try again");
}
async function calAgain(it, title, plat) {
  if (it.look) throw new Error(`Look on ${calName(it, plat)} first`);
  if (!await uiConfirm(`“${title}”\n${calNow(it, plat)}`, { title: "Post it now?", ok: "Post now" })) return;
  try { await api("POST", `/api/schedule/${it.id}/now`); } finally { pageCalendar(); }      // (refused = this page was old)
  toast("Posting. The job panel shows how it goes");
  updateQueue();
}

async function calDelete(it) {
  const msg = it.status === "posted" ? "It stays where it was posted. Only its place on the calendar goes." : "It won't be posted. The video stays.";
  if (!await uiConfirm(msg, { title: "Take it off the calendar?", ok: "Take it off", danger: true })) return false;
  await api("POST", `/api/schedule/${it.id}/delete`);
  undoable("Taken off the calendar", async () => {
    const { item } = await api("POST", `/api/schedule/${it.id}/restore`);
    redrawOpen("calendar");
    return item.status === "missed" ? `It's back, but ${item.error || "its time has passed - pick a new time"}.` : "";
  });
  return true;
}

// the post's own settings, as the Videos page's 📸 / 📘 / ▶ boxes ask them (schedule.update merges them into spec)
const CAL_COVER = [["a", "Cover A (with the title)"], ["b", "Cover B"], ["frame", "Just its frame"], ["off", "The first frame"]];
const CAL_OPTS = {
  instagram: [["trial", "check", "🧪 Trial reel (shown to non-followers first)"],
    ["graduation", [["SS_PERFORMANCE", "Instagram shares it with my followers by itself"], ["MANUAL", "I'll share it myself in the Instagram app"]], "If the trial does well"],
    ["share_to_feed", "check", "Also show it on my profile grid"], ["cover", CAL_COVER, "Cover"], ["music", "song", "🎵 Song"], ["comment", "text", "First comment"]],
  facebook: [["as", [["video", "A video post"], ["reel", "A Reel"]], "Post it as"], ["title", "line", "Title"],
    ["cover", CAL_COVER, "Cover"], ["comment", "text", "First comment"]],
  youtube: [["title", "line", "Title"], ["privacy", [["public", "Public"], ["unlisted", "Unlisted (only with the link)"], ["private", "Private (only me)"]], "Who can see it"],
    ["made_for_kids", "check", "Made for kids (YouTube's rule: turns comments off)"], ["cover", CAL_COVER, "Cover"], ["comment", "text", "First comment"]],
};
function calOptions(it, open, songs) {
  const dis = open ? "" : "disabled", sp = it.spec;
  return (CAL_OPTS[it.platform] || []).map(([k, kind, label]) => {
    if (kind === "check") return `<label class="check"><input type="checkbox" data-calopt="${k}" ${sp[k] ? "checked" : ""} ${dis}> ${esc(label)}</label>`;
    if (kind === "song") return `<label class="muted small">${esc(label)}</label><select data-calopt="${k}" ${dis}>${igSongOptions(songs, sp[k])}</select>`;
    if (kind === "line") return `<label class="muted small">${esc(label)}</label><input data-calopt="${k}" value="${esc(sp[k] || "")}" ${dis}>`;
    if (kind === "text") return `<label class="muted small">${esc(label)}</label><textarea rows="2" data-calopt="${k}" ${dis}>${esc(sp[k] || "")}</textarea>`;
    return `<label class="muted small">${esc(label)}</label><select data-calopt="${k}" ${dis}>${kind.map(([v, l]) => `<option value="${v}" ${sp[k] === v ? "selected" : ""}>${esc(l)}</option>`).join("")}</select>`;
  }).join("");
}

async function calItem(it, title, plat) {
  if (!it) return;
  const p = plat[it.platform] || { label: it.platform, icon: "📤" }, bad = ["failed", "missed"].includes(it.status);
  const open = ["waiting", "missed", "failed", "cancelled"].includes(it.status) && !it.direct && !it.look;
  const songs = it.platform === "instagram" && it.spec ? (await api("GET", "/api/instagram/songs").catch(() => ({}))).songs : [];
  const opts = it.spec && !it.direct ? calOptions(it, open, songs) : "";
  const body = `<p class="small">${p.icon} ${esc(p.label)}${it.spec?.trial ? " · 🧪 trial reel" : ""}${it.platform === "tiktok" ? (it.spec?.direct ? " · a direct post" : " · a draft for your inbox") : ""} · ${esc(calStatus(it))}</p>
    ${bad ? `<p class="warn">${esc(calWhy(it, plat))}</p>` : ""}
    ${it.permalink ? `<p class="small"><a href="${esc(it.permalink)}" target="_blank" rel="noopener">Open the post</a></p>` : ""}
    ${it.spec && (open || it.spec.caption) ? `<label class="muted small">Caption</label><textarea rows="4" data-calcap ${open ? "" : "disabled"} maxlength="${it.platform === "facebook" ? 5000 : 2200}">${esc(it.spec.caption || "")}</textarea>` : ""}
    ${open && it.platform === "tiktok" && it.spec?.direct ? `<p class="muted small">Goes to @${esc(it.spec.account)}, who can see it: ${esc(TT_WHO[it.spec.privacy] || "")}. To change that, take this post off the calendar and make it again in the TikTok box.</p>` : ""}
    ${open ? `<label class="muted small">When</label><input type="datetime-local" data-calwhen value="${calLocal(it.at)}">`
      : `<p class="small">${esc(new Date(it.at * 1000).toLocaleString())}</p>`}
    ${opts ? `<details class="cw-more"><summary>More <span class="muted small">- ${esc((CAL_OPTS[it.platform] || []).slice(0, 4).map(([, , l]) => stripEmoji(l).replace(/ \(.*/, "").toLowerCase()).join(", "))}</span></summary>${opts}</details>` : ""}
    ${it.error ? `<details class="cw-more"><summary>What exactly was said</summary><p class="small">${esc(it.error)}</p></details>` : ""}`;
  const buttons = [{ label: "Close", value: null }];
  if (!it.direct && it.status !== "posting") buttons.unshift({ label: "Take it off the calendar", danger: true, left: true, onClick: async () => {
    if (!await calDelete(it)) return false;
  } });
  if (it.look) for (const [label, there] of [["It isn't there", false], ["It's there", true]]) buttons.push({ label, onClick: () => calAnswer(it, there, plat) });
  if (open) {
    const typed = (m) => {                                   // what the popup says now, as the server keeps it
      const cap = $("[data-calcap]", m), spec = cap ? { caption: cap.value } : {};
      $$("[data-calopt]", m).forEach((el) => { spec[el.dataset.calopt] = el.type === "checkbox" ? el.checked : el.value; });
      return Object.keys(spec).length ? spec : null;
    };
    buttons.push({ label: "Post now", left: true, onClick: async (m) => {
      if (!await uiConfirm(calNow(it, plat), { title: "Post it now?", ok: "Post now" })) return false;
      await api("PUT", `/api/schedule/${it.id}`, { at: null, spec: typed(m) });      // (it fails = nothing is posted)
      try { await api("POST", `/api/schedule/${it.id}/now`); } catch (e) { pageCalendar(); throw e; }
      toast("Posting. The job panel shows how it goes"); updateQueue();
    } });
    buttons.push({ label: "💾 Save", primary: true, onClick: async (m) => {
      const v = $("[data-calwhen]", m).value;
      await api("PUT", `/api/schedule/${it.id}`, { at: v ? new Date(v).getTime() / 1000 : null, spec: typed(m) });
      toast("Saved ✓");
    } });
  }
  const r = await openModal({ title, body, buttons });
  if (r !== null) pageCalendar();
}

PAGES.calendar = pageCalendar;
