"use strict";
/* Low Poly Studio - Videos page, its dialogs (variation, remix, compare, guests, cover) and the video editor. */

// 🔁 a variation of a video: part 2 (new facts, it knows what part 1 said), or the same idea as another kind
function openVariation(episode, title) {
  const tpls = META.catalog.templates || [];
  openModal({
    title: `More like “${title}”`,
    body: `<label class="check"><input type="radio" name="vm" value="part2" checked> Part 2: new facts, a new twist, a nod to this one</label>
      <label class="check"><input type="radio" name="vm" value="kind"> The same idea as another kind of video</label>
      <label class="modal-field" data-vkind hidden>Kind<select id="vk">${tpls.map((t) => `<option value="${esc(t.id)}">${esc(t.icon + " " + t.name)}</option>`).join("")}</select></label>
      <label class="modal-field">Length<select id="vl"><option value="short">Short</option><option value="medium" selected>Medium</option><option value="long">Long</option></select></label>
      <p class="muted small">It's written and rendered by itself, like a video from an idea.</p>`,
    onOpen: (m) => $$("input[name=vm]", m).forEach((x) => { x.onchange = () => { $("[data-vkind]", m).hidden = $("input[name=vm]:checked", m).value !== "kind"; }; }),
    buttons: [{ label: "Cancel", value: null }, { label: "Make it", primary: true, onClick: async (m) => {
      await api("POST", "/api/variation", { episode, mode: $("input[name=vm]:checked", m).value, template: $("#vk", m).value, length: $("#vl", m).value });
      toast("Making it. The job list at the top right shows how far it is.");
    } }],
  });
}

// 🎛 a remix: the same script in another set, look or language (up to 3), rendered for ⚖️ Compare
const REMIXES = 3;
function openRemix(episode, title) {
  const sets = Object.entries(META.catalog.sets || {}), looks = Object.keys(META.presets || {}), langs = Object.entries(META.catalog.languages || {});
  const pick = (key, label, pairs) => `<label>${label}<select data-${key}><option value="">As it is</option>${pairs.map(([v, l]) => `<option value="${esc(v)}">${esc(l)}</option>`).join("")}</select></label>`;
  const row = () => `<div class="row remix-row">${pick("rs", "Place", sets.map(([id, x]) => [id, x.name || id]))}${pick("rl", "Look", looks.map((l) => [l, l]))}${pick("rg", "Language", langs)}</div>`;
  openModal({
    title: `Another place, look or language for “${title}”`, wide: true,
    body: `<p class="muted small">The same script, something different. Each row becomes a video of its own; then compare them side by side.</p><div data-rows>${row()}</div><button data-add>Add another</button>`,
    onOpen: (m) => { $("[data-add]", m).onclick = () => { $("[data-rows]", m).insertAdjacentHTML("beforeend", row()); $("[data-add]", m).hidden = $$(".remix-row", m).length >= REMIXES; }; },
    buttons: [{ label: "Cancel", value: null }, { label: "Make it", primary: true, onClick: async (m) => {
      const variants = $$(".remix-row", m).map((r) => ({ set: $("[data-rs]", r).value, look_preset: $("[data-rl]", r).value, language: $("[data-rg]", r).value })).filter((v) => v.set || v.look_preset || v.language);
      if (!variants.length) { toast("Change something in at least one row", true); return false; }
      const r = await api("POST", "/api/remix", { episode, variants }), n = r.pictures_lost;
      toast(`Rendering ${r.jobs.length} video${r.jobs.length > 1 ? "s" : ""}. When ${r.jobs.length > 1 ? "they are" : "it is"} done: More, then Compare the versions${n ? `. ${n} picture${n === 1 ? "" : "s"} left out: the line changed` : ""}.`);
    } }],
  });
}

// ⚖️ the videos of one remix group side by side; ⭐ Keep marks the one you'll post
function openCompare(group, vids) {
  const list = vids.filter((v) => v.remix && v.remix.group === group && !v.previous);
  openModal({
    title: "Compare the versions", wide: true,
    body: `<div class="cmp-grid">${list.map((v) => `<div class="cmp-item"><video src="${esc(v.url)}" ${v.thumb ? `poster="${esc(v.thumb)}"` : ""} controls playsinline preload="none"></video>
      <div class="small"><b>${esc(v.remix.what || "")}</b>${v.remix.picked ? ", the one you kept" : ""}</div>
      <button class="small-btn" data-keep="${esc(v.episode)}">Keep this one</button></div>`).join("")}</div>
      <p class="muted small">One that is still rendering appears here when it's done. The others stay until you delete them.</p>`,
    buttons: [{ label: "Close" }],
    onOpen: (m) => $$("[data-keep]", m).forEach((b) => b.onclick = guard(async () => {
      await api("POST", "/api/remix/pick", { episode: b.dataset.keep });
      toast("Kept"); pageVideos();
    })),
  });
}

// 🎭 Guests: the people in a rendered video - keep one as a regular (Assets → Actors), same look and voice next time
async function openGuests(episode) {
  const r = await api("POST", "/api/actors/guests", { episode });
  if (!r.guests.length) { toast("Nobody else is in this video - only the main characters"); return; }
  openModal({
    title: "Keep somebody from this video", changed: false,
    body: `<p class="muted small">A regular keeps the look, height and voice they had here. Pick them on the Create page (⭐ Regulars) and the script brings them back; edit them in Assets → Actors.</p>
      ${r.guests.map((g, k) => `<div class="guest-row">
        <label>Name<input type="text" data-gname="${k}" value="${esc(g.name)}"></label>
                ${g.kept ? `<span class="pill">⭐ a regular</span>` : `<button data-gkeep="${k}">Keep</button>`}
        <span class="muted small">${esc(g.looks || "")}</span></div>`).join("")}`,
    buttons: [{ label: "Close" }],
    onOpen: (m) => $$("[data-gkeep]", m).forEach((b) => b.onclick = guard(async (e) => {
      const btnEl = e.currentTarget, g = r.guests[Number(btnEl.dataset.gkeep)];
      const name = $(`[data-gname="${btnEl.dataset.gkeep}"]`, m).value.trim();
      btnEl.disabled = true;
      try {
        const a = await api("POST", "/api/actors/keep", { episode, who: g.who, name });
        btnEl.outerHTML = `<span class="pill">⭐ ${esc(a.name)} is a regular</span>`;
        toast(`${a.name} will come back ✓`);
      } catch (err) { btnEl.disabled = false; throw err; }
    })),
  });
}

// 🖼 Cover: the video's cover pictures (made with every render), downloaded for posting, or picked again
function openCover(key, episode, img, title, imgB = "") {
  const one = (src, ab) => `<div class="cover-ab"><img src="${esc(src)}" alt="Cover ${ab.toUpperCase()}" class="cover-big">
    <button class="small-btn" data-posted="${ab}" aria-pressed="false">This one went online</button></div>`;
  const draw = (src) => src ? `<div class="cover-pair">${one(src, "a")}${imgB ? one(imgB, "b") : ""}</div>`
    : `<p class="muted">No cover yet: this video was made before covers existed.</p>`;
  openModal({
    title: `Cover of “${title}”`, wide: !!imgB, changed: false,
    body: `<div class="cover-wrap">${draw(img)}</div>
      <p class="muted small">Say which one you posted, and Stats compares them.</p>
      <div class="btns">${img ? `<a class="btn" id="cv-dl" href="${esc(img.split("?")[0])}" download>⬇ Download</a>` : ""}
        ${episode ? '<button id="cv-again">🔄 Let the AI pick again</button><button id="cv-pick">Pick a shot myself</button>' : ""}</div>
      <div id="cv-shots" hidden></div><div id="cv-job" class="inline-job"></div>`,
    buttons: [{ label: "Close" }],
    onOpen: (box) => {
      const mark = (ab) => $$("[data-posted]", box).forEach((x) => { const on = x.dataset.posted === ab; x.classList.toggle("on", on); x.setAttribute("aria-pressed", on); x.textContent = on ? "✓ This one is online" : "This one went online"; });
      const posted = () => $$("[data-posted]", box).forEach((b) => b.onclick = guard(async () => {     // A/B: which one went up
        await api("PUT", `/api/stats/${encodeURIComponent(key)}`, { posted_cover: b.dataset.posted });
        mark(b.dataset.posted);
        toast("Noted. Stats compares the two.");
      }));
      const run = async (shot) => {
        const job = await api("POST", `/api/videos/${encodeURIComponent(key)}/cover`, { episode, shot });
        $$("#cv-again, #cv-pick, [data-shot]", box).forEach((b) => { b.disabled = true; });
        watchJob(job, $("#cv-job", box), (j) => {
          $$("#cv-again, #cv-pick, [data-shot]", box).forEach((b) => { b.disabled = false; });
          if (j.status !== "done") return jobFailed(j, "The cover couldn't be made");
          toast("New cover ✓");
          if (!box.isConnected) {                 // the popup was closed while it worked: refresh the Videos page
            if (location.hash === "#videos") pageVideos();
            return;
          }
          $(".cover-wrap", box).innerHTML = draw(j.result.cover + "?t=" + Date.now());
          $("#cv-job", box).innerHTML = "";
          posted();
        });
      };
      posted();
      api("GET", "/api/stats").then((s) => { if (s.covers[key]) mark(s.covers[key]); }).catch(() => {});
      if (!episode) return;
      $("#cv-again", box).onclick = guard(() => run(0));
      // the last render's pictures in one strip, a button on each (as 🎞 every shot shows them); none = its number
      $("#cv-pick", box).onclick = guard(async () => {
        const at = $("#cv-shots", box), t = await api("GET", `/api/episodes/${encodeURIComponent(episode)}/timeline`);
        at.hidden = false;
        if (t.sheet && t.tiles) {
          at.innerHTML = `<p class="muted small">Tap the shot for the cover.</p><div class="sheet-strip"><div class="shot-pick"><img src="${esc(t.sheet)}" alt="">${Array.from({ length: t.tiles }, (_, i) =>
            `<button data-shot="${i + 1}" aria-label="Shot ${i + 1}" style="left:${100 * i / t.tiles}%;width:${100 / t.tiles}%"><span>${i + 1}</span></button>`).join("")}</div></div>`;
        } else at.innerHTML = '<div class="row"><label>Number of the shot<input id="cv-shot" type="number" min="1" value="1"></label><button id="cv-use">Use it</button></div>';
        at.scrollIntoView({ block: "nearest" });
        $$("[data-shot]", at).forEach((b) => b.onclick = guard(() => run(+b.dataset.shot)));
        if ($("#cv-use", at)) $("#cv-use", at).onclick = guard(async () => { const n = +$("#cv-shot", at).value; if (!(n >= 1)) throw new Error("Type the number of a shot"); await run(n); });
      });
    },
  });
}

// a post whose answer got lost (igpost.publish) is `maybe`: it may be there, so nothing here calls it posted
const isOn = (rec) => !!rec && !rec.maybe;
// the Post boxes' line about the last post of this video; `sure` = what they say when it's known to be there
const postedBefore = (prev, name, sure) => !prev ? "" : `<p class="small" style="margin:0 0 6px">${prev.maybe
  ? `Maybe posted ${esc(new Date(prev.at * 1000).toLocaleString())}: ${name} gave no clear answer, so it may already be there. Look before you post it again.` : sure}</p>`;

// how a post from a Post box ended. No clear answer, or a job the studio lost sight of (a restart), is never called failed:
// it may be there, and posting it again would make a second one
async function postEnded(j, video, where, name, ok) {
  if (j.status === "done") { toast(ok); return videosChanged(); }
  await videosChanged().catch(() => {});
  const rec = VID_ALL.find((v) => v.key === video)?.[where];
  if (isOn(rec) && rec.at > j.created) return toast(ok);        // it was there already when the job was stopped
  if (j.gone || rec?.maybe) toast(`No clear answer from ${name}: the video may already be there. Look before you post it again.`, true);
  else jobFailed(j, `The video wasn't posted to ${name}`);
}
const postWatch = (video, ...how) => [(j) => postEnded(j, video, ...how), () => postEnded({ gone: true }, video, ...how)];      // watchJob's onDone, onGone

const TT_WHO = { PUBLIC_TO_EVERYONE: "Everyone", FOLLOWER_OF_CREATOR: "Followers", MUTUAL_FOLLOW_FRIENDS: "Friends", SELF_ONLY: "Only me" };

// Videos page filters: where a video has gone (Postiz, Zipline) and what the check after the render said
const byClaude = (v) => v.name.startsWith("claude_") && !v.episode;      // made outside the studio (its files are named so); an episode is the studio's own
const VID_ON = { instagram: ["📸", "Instagram"], facebook: ["📘", "Facebook"], youtube: ["⏯", "YouTube"], tiktok: ["🎵", "TikTok"] };
const vidMaybe = (v) => Object.keys(VID_ON).filter((p) => v[p]?.maybe && !v.scheduled?.some((s) => s.platform === p && s.status === "posting"));      // (while it is sent it says so already)
const vidSure = (v) => Object.keys(VID_ON).filter((p) => isOn(v[p]) && (p !== "tiktok" || v.tiktok.direct));      // (a TikTok draft isn't posted yet)
const vidIssues = (v) => (v.check || []).filter((i) => i.kind !== "pace");
// what is still worth a look: a check of a video that went out, or one nobody touched for two weeks, isn't (it was 290 of 504)
const vidFresh = (v) => !vidSure(v).length && Date.now() / 1000 - v.updated < 14 * 86400;
const VID_FILTERS = [
  ["all", "All", () => true],
  ["unsent", "Not posted", (v) => ![v.postiz, v.instagram, v.facebook, v.youtube, v.tiktok].some(Boolean)],
  ["posted", "Posted", (v) => vidSure(v).length > 0 || Object.values(v.postiz || {}).includes("PUBLISHED")],
  ["look", "Needs a look", (v) => !!(v.failed?.length || vidMaybe(v).length || (vidIssues(v).length && vidFresh(v)))],
  // the rest is in the dropdown
  ["instagram", "On Instagram", (v) => isOn(v.instagram)],
  ["facebook", "On Facebook", (v) => isOn(v.facebook)],
  ["youtube", "On YouTube", (v) => isOn(v.youtube)],
  ["tiktok", "Sent to TikTok", (v) => isOn(v.tiktok)],
  ["maybe", "Maybe posted", (v) => vidMaybe(v).length > 0],
  ["postiz", "Sent to Postiz", (v) => !!v.postiz],
  ["zipline", "On Zipline", (v) => !!v.zipline],
  ["clean", "Checked, all fine", (v) => Array.isArray(v.check) && !v.check.length],
  ["issues", "The check found something", (v) => Array.isArray(v.check) && v.check.length > 0],
  ["claude", "Made by Claude", byClaude],
];
const VID_FIRST = 4;           // so many as buttons
let VID_FILTER = localStorage.getItem("lp_vidfilter") || "all";
const VID_PAGE = 24;                                   // cards per page (each has a video + a cover picture)
let VID_ALL = [];
const VID_SEL = { on: false, picked: new Set() };       // ☑ Select: videos picked to delete together
async function pageVideos() {
  VID_ALL = await api("GET", "/api/videos");
  if (pageOpen("videos")) drawVideos();
}
function drawVideos() {
  const all = VID_ALL;
  if (!VID_FILTERS.some(([id]) => id === VID_FILTER)) VID_FILTER = "all";
  const vids = all.filter(VID_FILTERS.find(([id]) => id === VID_FILTER)[2]);
  for (const k of [...VID_SEL.picked]) if (!all.some((v) => v.key === k)) VID_SEL.picked.delete(k);
  const pg = pageSlice("videos", vids, VID_PAGE);
  const sel = VID_SEL.on, picked = VID_SEL.picked;
  const n = Object.fromEntries(VID_FILTERS.map(([id, , f]) => [id, all.filter(f).length]));
  const tools = sel ? `<div class="vid-tools"><button id="vid-page">Pick this page (${pg.items.length})</button>
      ${vids.length > pg.items.length ? `<button id="vid-all">Pick all ${vids.length} shown</button>` : ""}
      <button id="vid-none" ${picked.size ? "" : "disabled"}>Clear</button>
      <button class="danger" id="vid-del" ${picked.size ? "" : "disabled"}>🗑 Delete ${picked.size || ""} picked</button>
      <span class="muted small">Tap videos to pick them.</span></div>` : "";
  const rest = VID_FILTERS.slice(VID_FIRST), mine = rest.some(([id]) => id === VID_FILTER);
  const bar = `<div class="vid-bar"><h2>Videos</h2>${all.length ? `
    <div class="seg" role="group" aria-label="Which videos">${VID_FILTERS.slice(0, VID_FIRST).map(([id, label]) => `<button class="seg-btn ${id === VID_FILTER ? "on" : ""}" data-vf="${id}" aria-pressed="${id === VID_FILTER}">${label} <span class="seg-n">${n[id]}</span></button>`).join("")}</div>
    <select id="vid-more" class="${mine ? "on" : ""}" aria-label="More filters"><option value="${mine ? "all" : ""}">${mine ? "Show all again" : "More filters"}</option>${rest.map(([id, label]) =>
      `<option value="${id}" ${id === VID_FILTER ? "selected" : ""} ${n[id] || id === VID_FILTER ? "" : "disabled"}>${label} (${n[id]})</option>`).join("")}</select>
    ${vids.length || sel ? `<button class="ghost" id="vid-sel">${sel ? "Done" : "Select several"}</button>` : ""}` : ""}</div>`;
  app.innerHTML = bar + tools + (vids.length ? `${pagerHtml("videos", pg, vids.length)}<div class="cards">${pg.items.map(vidCard).join("")}</div>${pagerHtml("videos", pg, vids.length, true)}`
    : all.length ? '<div class="empty"><p>No videos like that.</p><button data-vf="all">Show all</button></div>'
      : '<div class="empty"><p>No videos yet.</p><a class="btn primary" href="#create">Make a video</a></div>');
  bindPager("videos", drawVideos);
  const show = (id) => { VID_FILTER = id; localStorage.setItem("lp_vidfilter", id); PAGER.videos = 1; drawVideos(); };
  $$("[data-vf]").forEach((b) => b.onclick = () => show(b.dataset.vf));
  if ($("#vid-more")) $("#vid-more").onchange = (e) => show(e.target.value);
  if ($("#vid-sel")) $("#vid-sel").onclick = () => { VID_SEL.on = !VID_SEL.on; if (!VID_SEL.on) picked.clear(); drawVideos(); };
  if (sel) {
    $("#vid-page").onclick = () => { pg.items.forEach((v) => picked.add(v.key)); drawVideos(); };
    if ($("#vid-all")) $("#vid-all").onclick = () => { vids.forEach((v) => picked.add(v.key)); drawVideos(); };
    $("#vid-none").onclick = () => { picked.clear(); drawVideos(); };
    $$(".card[data-vkey]").forEach((c) => c.addEventListener("click", (e) => {
      if (e.target.closest("button, a, .pz-box")) return;
      e.preventDefault();
      const k = c.dataset.vkey;
      if (picked.has(k)) picked.delete(k); else picked.add(k);
      drawVideos();
    }));
    $("#vid-del").onclick = guard(async () => {
      const keys = [...picked];
      const names = keys.map((k) => { const v = all.find((x) => x.key === k); return v ? v.title || v.name : k; });
      const list = names.slice(0, 8).map((n) => "• " + n).join("\n") + (names.length > 8 ? `\n… and ${names.length - 8} more` : "");
      if (!(await uiConfirm(`Delete ${keys.length} video${keys.length > 1 ? "s" : ""}? They go to the trash. Their scripts stay, so you can render them again.\n\n${list}`,
        { title: "Delete videos", ok: `🗑 Delete ${keys.length}`, danger: true }))) return;
      const r = await api("POST", "/api/videos/delete", { keys });
      picked.clear();
      VID_SEL.on = false;
      const bad = r.failed || [];
      const said = bad.length ? `Moved ${r.deleted} to the trash - ${bad.length} couldn't be: ${bad[0].error}` : `Moved ${r.deleted} video${r.deleted === 1 ? "" : "s"} to the trash`;
      if (r.deleted) undoable(said, () => vidBack(r.undo), !!bad.length); else toast(said, true);
      await pageVideos();
    });
  }
  bindVideoActs(app);
}

/* ---- one card: the video, its name, what is going on with it in words, and Post / Edit / More */
const vidDay = (t) => new Date(t * 1000).toLocaleDateString([], { day: "numeric", month: "short", ...(Math.abs(Date.now() / 1000 - t) < 180 * 86400 ? {} : { year: "numeric" }) });
const vidTime = (t) => `${vidDay(t)}, ${new Date(t * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}`;
// the platforms as small pictures, each a link to the post when it is known
const vidWhere = (v, list) => list.map((p) => {
  const [icon, name] = VID_ON[p], rec = v[p] || {}, url = rec.permalink || rec.url;
  const say = `${name}${rec.trial ? ", a trial reel" : ""}${p === "youtube" && rec.privacy && rec.privacy !== "public" ? `, ${rec.privacy}` : ""}${p === "tiktok" && rec.privacy ? `, ${TT_WHO[rec.privacy] || ""}` : ""}`;
  return url ? `<a href="${esc(url)}" target="_blank" rel="noopener" title="Open it on ${esc(say)}" aria-label="Open it on ${esc(say)}">${icon}</a>` : `<span title="${esc(say)}" aria-label="${esc(say)}" role="img">${icon}</span>`;
}).join("");
function vidLines(v) {
  const out = [], sure = vidSure(v), times = {}, key = esc(v.key);
  for (const f of v.failed || []) out.push(`<button class="vid-say warn" data-vfail="${esc(f.id)}" data-key="${key}">⚠ ${f.look ? `Maybe posted to ${VID_ON[f.platform]?.[1] || esc(f.platform)}` : f.status === "missed" ? `Missed its time for ${VID_ON[f.platform]?.[1] || esc(f.platform)}` : `Didn't post to ${VID_ON[f.platform]?.[1] || esc(f.platform)}`}</button>`);
  for (const p of vidMaybe(v)) out.push(`<button class="vid-say warn" data-vmaybe="${p}" data-key="${key}">⚠ Maybe posted to ${VID_ON[p][1]}</button>`);
  const issues = vidIssues(v).length;
  if (issues) out.push(`<button class="vid-say warn" data-check="${key}">⚠ ${issues} thing${issues === 1 ? "" : "s"} to check</button>`);
  for (const it of v.scheduled || []) (times[it.status === "posting" ? 0 : it.at] ||= []).push(it.platform);
  for (const [at, list] of Object.entries(times)) out.push(`<a class="vid-say" href="#calendar">📅 ${+at ? `Goes out ${vidTime(+at)}` : "Being posted now"} ${vidWhere({}, list)}</a>`);
  if (sure.length) {
    const odd = [v.instagram?.trial && sure.includes("instagram") ? "trial reel" : "", v.youtube?.privacy && v.youtube.privacy !== "public" && sure.includes("youtube") ? `YouTube: ${esc(v.youtube.privacy)}` : ""].filter(Boolean);
    out.push(`<p class="vid-say good">✓ Posted ${vidDay(Math.max(...sure.map((p) => v[p].at)))} ${vidWhere(v, sure)}${odd.length ? `<small>${odd.join(", ")}</small>` : ""}</p>`);
  }
  if (isOn(v.tiktok) && !v.tiktok.direct) out.push('<a class="vid-say" href="#tiktok">🎵 In your TikTok inbox</a>');
  if (v.postiz) { const s = Object.values(v.postiz); out.push(`<p class="vid-say ${s.includes("PUBLISHED") ? "good" : ""}">${s.includes("PUBLISHED") ? "✓ Posted with Postiz" : s.includes("QUEUE") ? "📅 Waits in Postiz" : "Draft in Postiz"}</p>`); }
  if (!out.length || (out.length === 1 && issues)) out.push(`<p class="vid-say">${v.previous ? "Earlier version, " : "Made "}${Date.now() / 1000 - v.updated < 86400 ? ago(v.updated) : vidDay(v.updated)}</p>`);
  if (v.remix) out.push(`<p class="vid-say">${esc(v.remix.what || "Remix")}${v.remix.picked ? ", the one you kept" : ""}</p>`);      // (a remix has its first one's name)
  return out.join("");
}
const vidNew = (v) => !v.previous && !v.scheduled?.length && !v.failed?.length && VID_FILTERS[1][2](v);      // nothing done with it yet
function vidCard(v) {
  const sel = VID_SEL.on, on = VID_SEL.picked.has(v.key), key = esc(v.key);
  return `<div class="card ${sel ? "pickable" : ""} ${on ? "picked" : ""}" data-vkey="${key}">${sel ? `<input type="checkbox" class="vid-pick" tabindex="-1" ${on ? "checked" : ""}>` : ""}
    <video src="${esc(v.url)}" ${v.thumb ? `poster="${esc(v.thumb)}"` : ""} controls preload="none" playsinline></video>
    <div class="title">${esc(v.title || v.name)}</div><div class="vid-now">${vidLines(v)}</div>
    <div class="btns"><button data-post="${key}" class="${vidNew(v) ? "primary" : ""}">Post</button>${v.episode ? `<button data-redit="${esc(v.episode)}">Edit</button>` : ""}<button data-more="${key}">More</button></div></div>`;
}
// what used to stand on the card: under More
function vidAbout(v) {
  const from = [byClaude(v) ? "Made by Claude, outside the studio" : "", v.series ? `Part ${v.series.part} of ${v.series.of}: ${v.series.idea || ""}` : "", v.batch ? `Video ${v.batch.part} of ${v.batch.of} made together` : "",
    v.variation ? `${v.variation.mode === "part2" ? "Part 2 of" : "Another kind of"} “${v.variation.title || ""}”` : ""].filter(Boolean);
  const facts = [["Made", esc(vidTime(v.updated))], ["From", esc(from.join(". "))],
    ["Check", !Array.isArray(v.check) || vidIssues(v).length ? "" : v.check.length ? `Nothing wrong. <button class="linklike" data-check="${esc(v.key)}">Notes on the pace</button>` : "Nothing wrong"],
    ["Without the comment word", v.nokw ? `<a href="${esc(v.nokw)}" target="_blank" rel="noopener">This copy</a> goes everywhere but Instagram` : ""],
    ["Postiz", v.postiz ? esc(Object.entries(v.postiz).map(([p, s]) => `${p} ${s.toLowerCase()}`).join(", ")) : ""],
    ["Zipline", v.zipline ? `<a href="${esc(v.zipline)}" target="_blank" rel="noopener">Open the link</a>` : ""]].filter(([, x]) => x);
  return `<dl class="kv vid-about">${facts.map(([k, x]) => `<dt>${k}</dt><dd>${x}</dd>`).join("")}</dl>`;
}
// a post that didn't go out: the calendar's own popup, with what went wrong, its text and its time
async function openPosting(v, id) {
  const d = await api("GET", `/api/schedule/video/${encodeURIComponent(v.key)}`), it = d.items.find((x) => x.id === id);
  if (!it) { videosChanged(); throw new Error("This post isn't on the calendar any more"); }
  await calItem(it, v.title || v.name, d.platforms);
  videosChanged();
}
function openMaybe(v, p) {
  const name = VID_ON[p][1], url = v[p].permalink || v[p].url;
  return openModal({ title: `Maybe posted to ${name}`, body: `<p class="modal-msg">${name} gave no clear answer on ${esc(vidTime(v[p].at))}, so the video may already be there. Look on ${name} before you post it again.</p>
    ${url ? `<p><a href="${esc(url)}" target="_blank" rel="noopener">Look on ${name}</a></p>` : ""}`, buttons: [{ label: "Close", value: null }] });
}

// the card's actions - on the page, and again inside the 📤 Post / More popups that hold the buttons now
function bindVideoActs(root) {
  $$("[data-cover]", root).forEach((b) => b.onclick = () => openCover(b.dataset.cover, b.dataset.ep, b.dataset.img, b.dataset.title, b.dataset.imgb));
  $$("[data-check]", root).forEach((b) => b.onclick = () => openCheck(VID_ALL.find((x) => x.key === b.dataset.check)));
  $$("[data-vfail]", root).forEach((b) => b.onclick = guard(() => openPosting(VID_ALL.find((x) => x.key === b.dataset.key), b.dataset.vfail)));
  $$("[data-vmaybe]", root).forEach((b) => b.onclick = () => openMaybe(VID_ALL.find((x) => x.key === b.dataset.key), b.dataset.vmaybe));
  $$("[data-guests]", root).forEach((b) => b.onclick = guard(() => openGuests(b.dataset.guests)));
  $$("[data-vary]", root).forEach((b) => b.onclick = () => openVariation(b.dataset.vary, b.dataset.title));
  $$("[data-remix]", root).forEach((b) => b.onclick = () => openRemix(b.dataset.remix, b.dataset.title));
  $$("[data-compare]", root).forEach((b) => b.onclick = () => openCompare(b.dataset.compare, VID_ALL));
  $$("[data-mgood]", root).forEach((b) => b.onclick = guard(async () => {        // your own click: method.approve
    const r = await api("POST", "/api/method/approve", { id: b.dataset.mgood, ok: !!b.dataset.ok });
    toast(r.ok ? `Approved: ${r.approved} of ${r.needed} good method videos` : "Taken back");
    VID_ALL = await api("GET", "/api/videos");
    drawVideos();
  }));
  $$("[data-sheet]", root).forEach((b) => b.onclick = () => openModal({ title: "Every shot", wide: true, body: sheetStrip(b.dataset.sheet), buttons: [{ label: "Close", value: null }] }));
  $$("[data-zip]", root).forEach((b) => b.onclick = guard(async (e) => busy(e.currentTarget, "🔗 Uploading…", async () => {
    const r = await api("POST", "/api/zipline/link", { video: b.dataset.zip });
    if (!r.ok) throw new Error(r.error);
    try { await copyText(r.url); toast("Link copied ✓"); }
    catch { await uiPrompt("Your link", { label: "Copy it from here", value: r.url, ok: "Done" }); }
  })));
  $$("[data-post]", root).forEach((b) => b.onclick = guard(async () => { b.disabled = true; try { await openPost(b.dataset.post); } finally { b.disabled = false; } }));
  $$("[data-more]", root).forEach((b) => b.onclick = () => openMore(VID_ALL.find((x) => x.key === b.dataset.more)));
}

const sheetStrip = (sheet) => `<div class="sheet-strip"><img src="${esc(sheet)}?v=${Date.now()}" alt="One picture of every shot, in order"></div>`;
// what the check after the render found; only notes on the pace = nothing is wrong
function openCheck(v) {
  const n = vidIssues(v).length;
  return openModal({ title: n ? `${n} thing${n === 1 ? "" : "s"} to check` : "Notes on the pace",
    body: `<p class="muted small">${n ? "The studio looked the video over after the render." : "Nothing is wrong. These are tips, not rules."} Shots are counted from the first.</p>
      <div class="check-list">${v.check.map((i) => `<div class="check-item ${i.level}">
        <div>${i.level === "warn" ? "⚠ " : ""}${esc(i.what)}${i.shots.length ? ` <span class="muted small">(shot${i.shots.length > 1 ? "s" : ""} ${esc(i.shots.join(", "))})</span>` : ""}</div>
        ${i.fix ? `<div class="muted small">${esc(i.fix)}</div>` : ""}</div>`).join("")}</div>`,
    buttons: [...(v.sheet ? [{ label: "Show the shots", left: true, onClick: (m) => {
      if (!$(".sheet-strip", m)) $(".modal-body", m).insertAdjacentHTML("beforeend", sheetStrip(v.sheet));
      return false;
    } }] : []), { label: "Close", value: null }, ...(v.episode ? [{ label: "Open the editor", primary: true, onClick: () => openVideoEditor(v.episode) }] : [])] });
}

// More: what can be made of it, looked at, and done with the file; then what is known about it
function openMore(v) {
  if (!v) return;
  const t = esc(v.title || v.name), key = esc(v.key), ep = !v.previous && v.episode ? esc(v.episode) : "";
  const line = (attrs, label, hint = "") => `<button class="vid-line" ${attrs} data-title="${t}">${label}${hint ? `<span>${hint}</span>` : ""}</button>`;
  const groups = [["Make more of it", [ep && line(`data-vary="${ep}"`, "A part 2, or another kind of video"), ep && line(`data-remix="${ep}"`, "Another place, look or language"),
      v.remix && line(`data-compare="${esc(v.remix.group)}"`, "Compare the versions"),
      ep && v.method !== null && v.method !== undefined && line(`data-mgood="${ep}" data-ok="${v.method ? "" : "1"}"`, v.method ? "Not a good method video after all" : "This is a good method video", "Auto-make learns from it")]],
    ["Look closer", [!v.previous && (v.cover || v.episode) && line(`data-cover="${key}" data-ep="${esc(v.episode || "")}" data-img="${esc(v.cover || "")}" data-imgb="${esc(v.cover_b || "")}"`, "Cover pictures", v.cover_b ? "A and B" : ""),
      v.sheet && line(`data-sheet="${esc(v.sheet)}"`, "One picture of every shot"), ep && line(`data-guests="${ep}"`, "Keep somebody from this video", "for later videos")]],
    ["The file", [`<a class="vid-line" href="${esc(v.url)}" download>Download<span>${fmtBytes(v.size)}</span></a>`, line(`data-rename="${key}"`, "Rename", "only its name here"),
      `<button class="vid-line danger" data-delete="${key}" data-title="${t}">Delete<span>to the trash</span></button>`]]];
  return openModal({ title: v.title || v.name, buttons: [{ label: "Close", value: null }],
    body: groups.map(([g, lines]) => [g, lines.filter(Boolean)]).filter(([, l]) => l.length).map(([g, l]) => `<div class="vid-group"><h4>${g}</h4>${l.join("")}</div>`).join("") + vidAbout(v),
    onOpen: (m, close) => {
      bindVideoActs(m);
      m.addEventListener("click", (ev) => { if (ev.target.closest(".vid-line, [data-check]")) setTimeout(() => close(null), 0); });
    } });
}

/* ---- 📤 Post: tick the places, now or at a time, one button. "Change the text" opens a place's own box and hands back a
   `spec` = exactly what that place gets; a place without one gets the AI's text and the usual choices (schedule_web.post_all) */
const COVERS = [["a", "Cover A (with the title)"], ["b", "Cover B"], ["frame", "Just its frame"]];
const PRIVACY = [["public", "Public"], ["unlisted", "Unlisted (only with the link)"], ["private", "Private (only me)"]];
const boxPick = (key, label, pairs, cur) => `<label class="small">${label} <select data-${key}>${pairs.map(([k, l]) => `<option value="${esc(k)}" ${cur === k ? "selected" : ""}>${esc(l)}</option>`).join("")}</select></label>`;
const boxTick = (key, label, on) => `<label class="check"><input type="checkbox" data-${key} ${on ? "checked" : ""}> ${label}</label>`;
const boxLine = (key, label, value, max) => `<label class="small">${label}<input type="text" data-${key} value="${esc(value)}" maxlength="${max}"></label>`;
const boxText = (key, label, value, max, rows = 5) => `<label class="small">${label}<textarea rows="${rows}" data-${key} maxlength="${max}">${esc(value)}</textarea></label>`;
const boxMore = (html) => `<details class="fold"><summary>More</summary><div>${html}</div></details>`;
const FIRST_COMMENT = "First comment (empty = none)";
const goSettings = (part, label, key) => `<a href="#settings" data-goset="${part}"${key ? ` data-gokey="${key}"` : ""}>${label}</a>`;
const again = (r, name, verb = "posted", more = "Posting again makes a second post.") => postedBefore(r.posted, name, r.posted && `Already ${verb} ${esc(new Date(r.posted.at * 1000).toLocaleString())}${r.posted.permalink || r.posted.url
  ? ` - <a href="${esc(r.posted.permalink || r.posted.url)}" target="_blank" rel="noopener">open it</a>` : ""}. ${more}`);

// start = the usual choices, html = the fields, read = the fields as the platform's script takes them, bad = why it can't go
// there (r = what the server prepared), notNow = why not right now
const POST_BOX = {
  instagram: {
    done: "Posted to Instagram ✓",
    start: (r, trial) => { const d = r.defaults || {}; return { caption: r.caption || "", comment: d.first_comment ? r.comment || "" : "", trial: !!(trial || d.trial), graduation: d.graduation, share_to_feed: d.share_to_feed, cover: d.cover, music: d.music }; },
    bad: (r) => [r.ready ? "" : `Add your Instagram token and account id first: ${goSettings("instagram", "Settings", "instagram.user_id")}.`,
      r.needs_zipline ? `Instagram fetches the video from a public link. Set up Zipline first: ${goSettings("zipline", "Settings")}.` : "", ...(r.problems || []).map((p) => `Instagram won't take it as a Reel: ${esc(p)}.`)],
    html: (s, r) => `${again(r, "Instagram")}${boxText("igcap", "Text", s.caption, 2200)}${boxLine("igcom", FIRST_COMMENT, s.comment, 300)}
      ${boxTick("igtrial", "Trial reel: people who don't follow you see it first", s.trial)}
      <div data-iggrad ${s.trial ? "" : "hidden"}>${boxPick("iggradv", "When it does well", [["SS_PERFORMANCE", "Instagram shares it with my followers by itself"], ["MANUAL", "I'll share it myself in the Instagram app"]], s.graduation === "MANUAL" ? "MANUAL" : "SS_PERFORMANCE")}</div>
      ${boxMore(`${boxTick("igfeed", "Also show it on my profile grid", s.share_to_feed)}${boxPick("igcover", "Cover", [...COVERS, ["off", "The first frame"]], s.cover)}
        <label class="small">Song <select data-igmusic>${igSongOptions(r.songs, s.music)}</select></label>${(r.songs || []).length ? "" : `<p class="muted small">Add songs in ${goSettings("instagram", "Settings")}.</p>`}`)}`,
    bind: (m) => { $("[data-igtrial]", m).onchange = (e) => { $("[data-iggrad]", m).hidden = !e.target.checked; }; },
    read: (m) => ({ caption: $("[data-igcap]", m).value, comment: $("[data-igcom]", m).value.trim(), trial: $("[data-igtrial]", m).checked, graduation: $("[data-iggradv]", m).value,
      share_to_feed: $("[data-igfeed]", m).checked, cover: $("[data-igcover]", m).value, music: $("[data-igmusic]", m).value }),
    say: (s) => (s.trial ? "a trial reel" : ""),
  },
  facebook: {
    done: "Posted to Facebook ✓",
    start: (r) => { const d = r.defaults || {}; return { as: d.as === "reel" ? "reel" : "video", title: r.title || "", caption: r.caption || "", comment: d.first_comment ? r.comment || "" : "", cover: d.cover }; },
    bad: (r, m) => { const as = $("[data-fbas]", m)?.value || "video"; return [r.ready ? "" : `Facebook needs your Facebook-login token (EAA...) with the Page permissions: ${goSettings("facebook", "Settings")}.`,
      ...((r.problems || {})[as] || []).map((p) => `Facebook won't take it as ${as === "reel" ? "a Reel" : "a video post"}: ${esc(p)}.`)]; },
    html: (s, r) => `${again(r, "Facebook")}${boxLine("fbtitle", "Title", s.title, 255)}${boxText("fbcap", "Text", s.caption, 5000)}${boxLine("fbcom", FIRST_COMMENT, s.comment, 300)}
      ${boxPick("fbas", "Post it as", [["video", "A video post"], ["reel", "A Reel"]], s.as)}
      ${boxMore(boxPick("fbcover", "Cover", [...COVERS, ["off", "Facebook picks a frame"]], s.cover))}`,
    read: (m) => ({ as: $("[data-fbas]", m).value, title: $("[data-fbtitle]", m).value, caption: $("[data-fbcap]", m).value, comment: $("[data-fbcom]", m).value.trim(), cover: $("[data-fbcover]", m).value }),
    say: (s) => (s.as === "reel" ? "a Reel" : ""),
  },
  youtube: {
    done: "Uploaded to YouTube ✓",
    start: (r) => { const d = r.defaults || {}; return { title: r.title || "", caption: r.caption || "", tags: r.tags || [], comment: d.first_comment ? r.comment || "" : "", privacy: d.privacy, made_for_kids: d.made_for_kids,
      category: d.category, cover: d.cover, discord: r.discord_on ? r.discord || "New video: **{title}**" : "" }; },
    bad: (r) => [r.ready ? "" : `Connect YouTube first: ${goSettings("youtube", "Settings", "youtube.client_id")}.`, ...(r.problems || []).map((p) => `YouTube won't take it: ${esc(p)}.`)],
    notNow: (r) => (r.quota?.left_uploads ? "" : "Today's YouTube uploads are used up. Pick a time tomorrow."),
    html: (s, r) => { const left = r.quota?.left_uploads; return `${(r.notes || []).map((n) => `<p class="small muted">${esc(n)}.</p>`).join("")}
      ${r.ready && left <= 1 ? `<p class="small warn">${left ? "This is today's last upload" : "Today's uploads are used up"} (YouTube allows about 6 a day from apps; it starts again at midnight Pacific time). Scheduled ones wait for a day with room.</p>` : ""}
      ${again(r, "YouTube", "uploaded", "Uploading again makes a second video.")}${boxLine("yttitle", "Title", s.title, 100)}${boxText("ytcap", "Description", s.caption, 5000)}${boxLine("ytcom", FIRST_COMMENT, s.comment, 300)}
      ${boxPick("ytpriv", "Who can see it", PRIVACY, s.privacy)}
      ${boxMore(`${boxLine("yttags", "Tags (commas)", s.tags.join(", "), 5000)}${boxPick("ytcat", "Category", Object.entries(r.categories || {}), s.category)}${boxPick("ytcover", "Cover", [...COVERS.slice(0, 2), ["off", "YouTube picks a frame"]], s.cover)}
        <p class="muted small">An own cover needs a verified channel (youtube.com/verify). Up to 3 minutes it becomes a Short by itself.</p>
        ${boxTick("ytkids", "Made for kids (YouTube's rule: turns comments off)", s.made_for_kids)}
        ${r.discord_ready ? `${boxTick("ytdc", "Post the link on Discord after the upload", s.discord)}<textarea rows="2" data-ytdctext maxlength="1800" aria-label="The message on Discord" placeholder="The message - the YouTube link goes under it">${esc(s.discord || r.discord || "New video: **{title}**")}</textarea>`
          : `<p class="muted small">To post the link on Discord too, add a channel's webhook in ${goSettings("youtube", "Settings", "youtube.discord_webhook")}.</p>`}`)}`; },
    read: (m) => ({ title: $("[data-yttitle]", m).value, caption: $("[data-ytcap]", m).value, tags: $("[data-yttags]", m).value.split(",").map((t) => t.trim()).filter(Boolean), comment: $("[data-ytcom]", m).value.trim(),
      privacy: $("[data-ytpriv]", m).value, made_for_kids: $("[data-ytkids]", m).checked, category: $("[data-ytcat]", m).value, cover: $("[data-ytcover]", m).value,
      discord: $("[data-ytdc]", m)?.checked ? $("[data-ytdctext]", m).value.trim() || "New video: **{title}**" : "" }),
    say: (s) => (s.privacy === "public" ? "" : s.privacy),
  },
  tiktok: {
    done: "In your TikTok inbox ✓ - open TikTok to post it",
    start: (r) => ({ caption: r.caption || "" }),
    bad: (r) => [r.ready ? "" : `Connect TikTok first: ${goSettings("tiktok", "Settings", "tiktok.client_key")}.`, ...(r.problems || []).map((p) => `TikTok won't take it: ${esc(p)}.`)],
    html: (s, r) => `${r.direct ? `<div class="tt-how" role="radiogroup" aria-label="How to send it">
        <label class="check"><input type="radio" name="tthow" value="draft" data-nosave checked> Draft in my TikTok inbox</label>
        <label class="check"><input type="radio" name="tthow" value="direct" data-nosave> Post directly</label></div>` : ""}
      <div data-ttdirect hidden></div><div data-ttdraft>
      ${r.ready && r.today >= r.pending_max ? `<p class="small warn">${r.today} drafts sent in the last 24 hours. TikTok lets ${r.pending_max} wait in your inbox: post or delete some in the app first.</p>` : ""}
      ${postedBefore(r.posted, "TikTok", r.posted && `Already ${r.posted.direct ? "posted" : "sent"} ${esc(new Date(r.posted.at * 1000).toLocaleString())}. ${r.posted.direct ? "Sending it now makes a draft of the same video." : "Sending again makes a second draft."}`)}
      <p class="small muted">The video lands in your TikTok inbox${r.account ? ` (${esc(r.account)})` : ""}. There you paste the text, pick a sound and post it. The text also waits on the page TikTok drafts.</p>
      ${boxText("ttcap", "Text to paste in TikTok", s.caption, 2200)}<div class="btns"><button type="button" data-ttcopy>📋 Copy the text</button></div></div>`,
    bind: (m, r, video, close) => {
      $("[data-ttcopy]", m).onclick = guard(async () => { await copyText($("[data-ttcap]", m).value); toast("Copied ✓"); });
      const ok = $(".modal-foot .primary", m), usual = $$(".modal-foot > div", m), foot = document.createElement("div");
      foot.className = "tt-foot"; foot.hidden = true;
      $(".modal-foot", m).append(foot);
      $$('[name="tthow"]', m).forEach((x) => x.onchange = guard(async () => {
        const direct = x.value === "direct";
        $("[data-ttdraft]", m).hidden = direct; $("[data-ttdirect]", m).hidden = foot.hidden = !direct;
        usual.forEach((d) => { d.hidden = direct; }); $("[data-postbad]", m).hidden = direct;
        ok.disabled = direct || POST_BOX.tiktok.bad(r).some(Boolean);      // (Enter in a field must not press what isn't seen)
        if (direct) await ttDirect($("[data-ttdirect]", m), foot, $("[data-ttcap]", m).value, video, r, close);
      }));
    },
    read: (m) => ({ caption: $("[data-ttcap]", m).value }),
    say: () => "a draft in your inbox",
  },
};

// a place's own box -> {spec, r, notNow}, "usual" (back to the studio's text), or null. was = what it gave back before
function postBox(p, video, was, trial) {
  const box = POST_BOX[p], name = VID_ON[p][1];
  let r = was?.r;
  return openModal({ title: `${name}: text and choices`, wide: true, body: `<p class="muted">Writing the text…</p>`,
    buttons: [...(was ? [{ label: "Back to the studio's text", left: true, value: "usual" }] : []), { label: "Cancel", value: null },
      { label: "Use this", primary: true, onClick: (m) => ({ spec: box.read(m), r, notNow: box.notNow?.(r) || "" }) }],
    onOpen: async (m, close) => {
      const body = $(".modal-body", m), ok = $(".modal-foot .primary", m);
      ok.disabled = true;
      try {
        r ||= await api("POST", `/api/${p}/prepare`, { video });
      } catch (e) { body.innerHTML = `<p class="err">${esc(e.message)}</p>`; return; }
      if (!m.isConnected) return;
      body.innerHTML = `<div data-postbad></div>${r.caption_error ? `<p class="muted small">The AI couldn't write the text (${esc(r.caption_error)}). Write your own.</p>` : ""}<div class="post-box">${box.html(was?.spec || box.start(r, trial), r)}</div>`;
      const check = () => {
        const bad = box.bad(r, m).filter(Boolean);
        $("[data-postbad]", m).innerHTML = bad.map((w) => `<p class="small err">⚠ ${w}</p>`).join("");
        ok.disabled = bad.length > 0;
      };
      box.bind?.(m, r, video, close);
      if ($("[data-fbas]", m)) $("[data-fbas]", m).onchange = check;
      check();
    } });
}

async function openPost(video) {
  const v = VID_ALL.find((x) => x.key === video) || {}, title = `Post “${(v.title || v.name || video).slice(0, 40)}”`;
  const other = [META.settings.postiz?.url ? `<button data-pz="${esc(video)}">Drafts in Postiz</button>` : "", META.settings.zipline?.url ? `<button data-zip="${esc(video)}">Copy a link to the video</button>` : ""].join("");
  const bindOther = (m) => { $$("[data-pz]", m).forEach((b) => b.onclick = () => openPostiz(video)); bindVideoActs(m); };
  if (v.previous) return openModal({ title, body: `<p class="modal-msg">This is an earlier version. It can only go to Postiz, as a draft.</p>${other ? `<div class="btns">${other}</div>` : ""}`, onOpen: bindOther, buttons: [{ label: "Close", value: null }] });

  const own = {};                                           // {place: what its box gave back, again = it's there already and you want it once more}
  const ticks = new Set();
  let plan, slot = "", asked = 0, sending = false, trial = false, m;
  const posted = (p) => /^(already|maybe) /.test(plan[p].why);
  // your text for a place goes when that place is taken meanwhile: a post whose answer got lost is on its way
  const load = async () => {
    plan = (await api("GET", `/api/schedule/postall?all=1&video=${encodeURIComponent(video)}`)).plan || {};
    for (const p of Object.keys(own)) if (plan[p].item || (!plan[p].go && !(own[p].again && posted(p)))) { delete own[p]; ticks.delete(p); }
  };
  // the next time that is free for all the ticked places
  const nextFree = async (list) => calLocal((await api("GET", `/api/schedule/slot?platform=${(list.length ? list : ["instagram"]).join()}`)).at);
  await load();
  const places = Object.keys(VID_ON).filter((p) => plan[p]), can = (p) => plan[p].go || !!own[p];
  places.filter((p) => plan[p].go && p !== "tiktok").forEach((p) => ticks.add(p));      // (TikTok only when it's ticked by hand)
  const chosen = () => places.filter((p) => ticks.has(p) && can(p)), isNow = () => $('[name="pwhen"]:checked', m).value === "now", time = () => $("[data-pawhen]", m).value;
  const trialToo = () => !!(trial && plan.instagram?.go && !plan.instagram.item && !own.instagram);
  const how = (p) => (own[p] ? POST_BOX[p].say(own[p].spec) : p === "tiktok" ? "a draft in your inbox" : p === "instagram" && trialToo() ? "a trial reel" : "");
  const newSlot = async () => {
    const mine = ++asked, s = await nextFree(chosen()).catch(() => "");
    if (!s || mine !== asked) return;
    if (!time() || time() === slot) $("[data-pawhen]", m).value = s;      // (a time of your own stays)
    slot = s;
    label();
  };
  slot = await nextFree([...ticks]).catch(() => "");

  const row = (p) => {
    const x = plan[p], [icon, name] = VID_ON[p], url = v[p]?.permalink || v[p]?.url, set = /^(not set up|not connected|needs Zipline)/.exec(x.why || "");
    const note = own[p] ? ["Your text", how(p)].filter(Boolean).join(", ") : x.go ? (x.item ? "On the calendar, moves to this time with its own text" : how(p) ? `As ${how(p)}` : "")
      : /^maybe/.test(x.why) ? "Maybe posted: look there before you post it again" : set ? (set[1] === "needs Zipline" ? "Needs Zipline" : "Not connected yet") : x.why;
    const act = x.item && !own[p] ? `<button class="linklike" data-pitem="${esc(x.item)}">${x.go ? "Change the text" : "See it"}</button>` : can(p) ? `<button class="linklike" data-pbox="${p}">Change the text</button>`
      : set ? goSettings(set[1] === "needs Zipline" ? "zipline" : p, "Set it up") : url ? `<a href="${esc(url)}" target="_blank" rel="noopener">Open it</a>` : "";
    return `<div class="post-row ${can(p) ? "" : "off"}"><input type="checkbox" id="pp-${p}" data-pp="${p}" ${ticks.has(p) && can(p) ? "checked" : ""} ${can(p) ? "" : "disabled"}>
      <label for="pp-${p}"><b>${icon} ${name}</b>${note ? `<span class="small muted">${esc(note[0].toUpperCase() + note.slice(1))}</span>` : ""}</label>${act}</div>`;
  };
  const draw = () => {
    for (const p of [...ticks]) if (!can(p)) ticks.delete(p);
    $("[data-rows]", m).innerHTML = places.map(row).join("");
    $("[data-again]", m).innerHTML = places.filter((p) => !plan[p].go && !own[p] && (posted(p) || /^a direct post/.test(plan[p].why))).map((p) => `<button data-pbox="${p}">Post to ${VID_ON[p][1]} again</button>`).join("");
    $("[data-ptrial]", m).hidden = !plan.instagram?.go || !!plan.instagram.item || !!own.instagram;
    $$("[data-pbox]", m).forEach((b) => b.onclick = guard(() => change(b.dataset.pbox)));
    $$("[data-pitem]", m).forEach((b) => b.onclick = guard(async () => { await openPosting(v, b.dataset.pitem); await load(); draw(); }));
    $$("[data-pp]", m).forEach((x) => x.onchange = () => { ticks[x.checked ? "add" : "delete"](x.dataset.pp); label(); newSlot(); });
    label();
  };
  // the one button says what it does
  const label = () => {
    const go = $(".modal-foot .primary", m), list = chosen(), now = isNow(), at = time() && new Date(time());
    $("[data-pat]", m).textContent = time() && time() === slot ? "At the next free time" : "At this time";
    $("[data-pawhen]", m).hidden = now;
    go.disabled = sending || !list.length || (!now && !at);
    go.textContent = !list.length ? "Tick a place first" : now ? `Post now to ${list.length === 1 ? VID_ON[list[0]][1] : `${list.length} places`}`
      : at ? `Schedule for ${at.toLocaleString([], { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })}` : "Pick a day and time";
  };
  const change = async (p) => {
    const there = posted(p), got = await postBox(p, video, own[p], p === "instagram" && trial);
    if (got === "usual") delete own[p];
    else if (!got && own[p]?.r?.sent) { delete own[p]; ticks.delete(p); }      // (TikTok's box posted it by itself)
    else if (got) { own[p] = { ...got, again: there || !!got.r?.posted }; ticks.add(p); }
    await load();
    draw(); newSlot();
  };
  // -> true when everything is on its way; what didn't work stays in the popup, what did is unticked
  const send = async (list, at) => {
    const failed = [], ok = (p) => { ticks.delete(p); delete own[p]; }, rest = list.filter((p) => !own[p]);
    for (const p of list.filter((x) => own[x])) {
      const again = own[p].again ? { again: true } : {};      // (only after the question in go)
      try {
        if (at) await api("POST", "/api/schedule", { video, platform: p, at, spec: own[p].spec, ...again });
        else watchJob(await api("POST", `/api/${p}/post`, { video, ...own[p].spec, ...again }), null, ...postWatch(video, p, VID_ON[p][1], POST_BOX[p].done));
        ok(p);
      } catch (e) {
        failed.push(`${VID_ON[p][1]}: ${e.status ? e.message : "no answer came back. Look at the job list before you try again"}`);
        if (!e.status && own[p].again) ok(p);                 // (it was there already, so the plan can't tell if this one went)
      }
    }
    if (rest.length) {
      try {
        const r = await api("POST", "/api/schedule/postall", { video, at, trial: trialToo(), platforms: rest });
        if (!r.ok) throw new Error(r.error || "that didn't work");
        rest.forEach(ok);
      } catch (e) { failed.push(`${rest.map((p) => VID_ON[p][1]).join(", ")}: ${e.message}`); }
    }
    videosChanged();
    if (!failed.length) return true;
    await load(); draw();
    toast(failed.join(" "), true);
    return false;
  };
  const go = async () => {
    if (sending) return false;
    sending = true; label();
    try { return await out(); } finally { sending = false; label(); }
  };
  const out = async () => {
    const list = chosen(), names = list.map((p) => VID_ON[p][1]).join(", "), twice = list.filter((p) => own[p]?.again).map((p) => VID_ON[p][1]).join(", ");
    if (!list.length) return false;
    if (!isNow()) {
      if (time() === slot) {                                  // somebody may have taken that time since
        const s = await nextFree(list).catch(() => slot);
        if (s !== slot) {
          slot = $("[data-pawhen]", m).value = s; label();
          toast(`That time is taken now. The next free one is ${vidTime(new Date(s).getTime() / 1000)}. Press the button again.`, true);
          return false;
        }
      }
      const at = new Date(time()).getTime() / 1000;
      if (!(at > Date.now() / 1000)) { toast("That time has already passed", true); return false; }
      if (twice && !await uiConfirm(`This video is on ${twice} already, or may be. This makes a second post.`, { title: "Post it again?", ok: "Schedule it again" })) return false;
      if (!await send(list, at)) return false;
      return toast(`Goes out ${vidTime(at)}: ${names}. It's on the Calendar.`);
    }
    const no = list.map((p) => own[p]?.notNow).find(Boolean);
    if (no) { toast(no, true); return false; }
    const live = list.some((p) => p !== "tiktok"), said = list.map((p) => VID_ON[p][1] + (how(p) ? ` (${how(p)})` : "")).join(", ");
    if (!await uiConfirm(`Post it now to ${said}?${live ? " It goes live straight away." : ""}${twice ? ` It is on ${twice} already, or may be: this makes a second post.` : ""}`, { title: "Post now?", ok: "Post now" })) return false;
    if (!await send(list, null)) return false;
    return toast(`On its way to ${names}. The job list shows how far it is.`);
  };
  return openModal({ title, enter: false, changed: () => Object.keys(own).length > 0,
    body: `<div data-rows></div>${v.nokw ? '<p class="muted small">Instagram gets the video with the comment word, the others the copy without it.</p>' : ""}
      <div class="post-when"><label class="check"><input type="radio" name="pwhen" value="at" checked> <span data-pat></span></label><input type="datetime-local" data-pawhen aria-label="Day and time" value="${slot}">
        <label class="check"><input type="radio" name="pwhen" value="now"> Now</label></div>
      ${boxMore(`<label class="check" data-ptrial><input type="checkbox" data-patrial> Instagram as a trial reel: people who don't follow you see it first</label><div class="btns"><span data-again></span>${other}</div>`)}`,
    buttons: [{ label: "Cancel", value: null }, { label: "Schedule", primary: true, onClick: go }],
    onOpen: (el) => {
      m = el;
      bindOther(m);
      $$('[name="pwhen"], [data-pawhen]', m).forEach((x) => { x.onchange = x.oninput = label; });
      $("[data-patrial]", m).onchange = (e) => { trial = e.target.checked; draw(); };
      draw();
    } });
}

/* 📤 Drafts in Postiz: every channel the studio doesn't post to itself */
function openPostiz(video) {
  let caps;
  return openModal({ title: "Drafts in Postiz", wide: true, body: '<p class="muted">Writing the texts…</p>', buttons: [{ label: "Cancel", value: null }, { label: "Create the drafts", primary: true, closes: false, onClick: async (m) => {
    $$("[data-pc]", m).forEach((t) => { caps[t.dataset.pc].content = t.value; });
    $$("[data-pt]", m).forEach((t) => { caps[t.dataset.pt].title = t.value; });
    $$("[data-pcm]", m).forEach((t) => { caps[t.dataset.pcm].comment = t.value; });
    const val = $("[data-pzwhen]", m).value, when = val ? new Date(val) : null;
    if (when && isNaN(when)) throw new Error("That date doesn't look right");
    const job = await api("POST", "/api/postiz/draft", { video, captions: caps, date: when ? when.toISOString() : "" });
    watchJob(job, $("[data-pzjob]", m), (j) => {
      if (j.status !== "done") return jobFailed(j, "The drafts couldn't be made in Postiz");
      toast("Drafts created in Postiz ✓"); videosChanged();
      $(".modal-body", m).innerHTML = `<p class="modal-msg">The drafts are in Postiz, ${when ? `for ${esc(vidTime(when / 1000))}` : "at the next free time"}. Schedule them there.</p>`;
      $(".modal-foot .primary", m).hidden = true;
    });
  } }], onOpen: async (m) => {
    const body = $(".modal-body", m), ok = $(".modal-foot .primary", m);
    ok.disabled = true;
    try {
      const r = await api("POST", "/api/postiz/captions", { video });
      if (!r.ok) throw new Error(r.error);
      caps = r.captions;
      // the studio posts to these itself: Instagram, a Page picked in Settings, a connected YouTube and TikTok
      const here = { instagram: true, facebook: !!META.settings.facebook?.page_id, youtube: !!META.settings.youtube?.connected_as, tiktok: !!META.settings.tiktok?.connected_as };
      for (const [id, c] of Object.entries(caps)) if (here[c.platform]) delete caps[id];
      if (!Object.keys(caps).length) throw new Error(`No other channels are picked in Settings. The studio posts to ${Object.keys(here).filter((p) => here[p]).map((p) => VID_ON[p][1]).join(", ")} itself.`);
    } catch (e) { body.innerHTML = `<p class="err">${esc(e.message)}</p>`; return; }
    if (!m.isConnected) return;
    const icon = { instagram: "📸", facebook: "📘", tiktok: "🎵", youtube: "⏯", discord: "💬" };
    body.innerHTML = `<p class="muted small">They land in Postiz as drafts: nothing is posted until you schedule them there. Picture: ${esc({ a: "cover A", b: "cover B", frame: "the cover's frame", off: "the platform picks" }[META.settings.postiz?.cover || "a"] || "cover A")}.</p>
      <div class="post-box">${Object.entries(caps).map(([id, c]) => `<div class="pz-cap"><b>${icon[c.platform] || ""} ${esc(c.name || c.platform)}</b>
        ${"title" in c ? `<input type="text" data-pt="${esc(id)}" value="${esc(c.title)}" maxlength="${c.platform === "tiktok" ? 90 : 100}" placeholder="Title" aria-label="Title">` : ""}
        <textarea rows="${c.platform === "discord" ? 2 : 4}" data-pc="${esc(id)}" aria-label="Text">${esc(c.content)}</textarea>
        ${"comment" in c ? `<label class="small">${FIRST_COMMENT}<input type="text" data-pcm="${esc(id)}" value="${esc(c.comment)}" maxlength="300"></label>` : ""}</div>`).join("")}
      <label class="small">When <span data-pzwhy></span><input type="datetime-local" data-pzwhen></label></div><div class="inline-job" data-pzjob></div>`;
    ok.disabled = false;
    const whenIn = $("[data-pzwhen]", m), why = $("[data-pzwhy]", m);
    api("GET", "/api/postiz/slot").then((s) => {
      if (s.ok && !whenIn.value) whenIn.value = calLocal(new Date(s.date) / 1000);
      why.textContent = !s.ok ? "(Postiz didn't answer: pick a time, or leave it empty for the next free one)" : s.from === "slot" ? "(the next free time)" : "(no times are set in Postiz: tomorrow)";
    }).catch(() => { why.textContent = "(leave it empty for the next free time)"; });
  } });
}

/* 🎵 TikTok, posted directly. TikTok's rules for this form (developers.tiktok.com/doc/content-sharing-guidelines): the account
   asked for fresh, who can see it never pre-chosen, every tick off, the ad labels, the consent sentence above the button.
   The server checks all of it again (ttpost.direct_problem). It sends by itself: foot = the popup's own, with the consent sentence
   right above the buttons. */
async function ttDirect(el, foot, caption, video, r, close) {
  foot.innerHTML = "";
  el.innerHTML = '<p class="muted">Asking TikTok about your account…</p>';
  const d = await api("POST", "/api/tiktok/creator", { video }).catch((e) => ({ ok: false, error: e.message }));
  if (!d.ok) {
    el.innerHTML = `<p class="small err">⚠ This account can't post straight to TikTok right now, so nothing was sent. Try again later.</p>
      <p class="small">${esc(d.error)}</p><div class="btns"><button data-tdagain>🔄 Try again</button></div>`;
    $("[data-tdagain]", el).onclick = guard(() => ttDirect(el, foot, caption, video, r, close));
    return;
  }
  const c = d.creator, prev = r.posted, tooLong = c.max_s && r.seconds > c.max_s;
  const bad = [...(r.problems || []), ...(tooLong ? [`it is ${r.seconds} seconds long and this account may post ${c.max_s} at most`] : [])];
  const links = (s) => esc(s).replace("Music Usage Confirmation", '<a href="https://www.tiktok.com/legal/page/global/music-usage-confirmation/en" target="_blank" rel="noopener">$&</a>')
    .replace("Branded Content Policy", '<a href="https://www.tiktok.com/legal/page/global/bc-policy/en" target="_blank" rel="noopener">$&</a>');
  const tick = (k, label, extra = "") => `<label class="check"><input type="checkbox" data-td="${k}" ${extra}> ${label}</label>`;
  const allow = (k, label) => { const off = c.off.includes(k);
    return `<span class="${off ? "tt-off" : ""}" ${off ? 'title="Switched off in your TikTok settings"' : ""}>${tick(k, label + (off ? " (off in your TikTok settings)" : ""), off ? "disabled" : "")}</span>`; };
  el.innerHTML = `<h4 class="tt-who">${c.avatar ? `<img src="${esc(c.avatar)}" alt="" referrerpolicy="no-referrer" width="36" height="36">` : ""}<span>Post to TikTok as ${esc(c.nickname || c.username)} <span class="muted small">@${esc(c.username)}</span></span></h4>
    ${bad.map((p) => `<p class="small err">⚠ TikTok won't take it: ${esc(p)}.</p>`).join("")}
    ${postedBefore(prev, "TikTok", prev && (prev.direct ? `Already posted ${esc(new Date(prev.at * 1000).toLocaleString())}${prev.permalink ? ` - <a href="${esc(prev.permalink)}" target="_blank" rel="noopener">open it</a>` : ""}. Posting again makes a second post.`
      : `Already sent to your inbox as a draft ${esc(new Date(prev.at * 1000).toLocaleString())}. If you posted that draft, this makes a second post.`))}
    <div class="tt-form"><video src="${esc(d.url)}" controls playsinline preload="metadata" aria-label="Preview of the video that will be posted"></video><div>
      <div class="pz-cap"><label><b>Caption</b> <span class="muted small" data-tdcount></span><textarea rows="5" data-tdcap maxlength="2200">${esc(caption)}</textarea></label></div>
      <div class="pz-cap"><label><b>Who can see this video</b><select data-tdwho><option value="" selected disabled>Choose…</option>${c.privacy.map((p) => `<option value="${esc(p)}">${esc(d.privacy[p] || p)}</option>`).join("")}</select></label>
        <p class="muted small" data-tdwhonote hidden>Branded content visibility cannot be set to private.</p></div>
      <div class="pz-cap"><b>Allow users to</b><div class="tt-ticks">${allow("comment", "Comment")}${allow("duet", "Duet")}${allow("stitch", "Stitch")}</div></div></div></div>
    <div class="pz-cap"><b>Content Disclosure Setting</b>${tick("disclose", "This video promotes a brand, product or service")}
      <div data-tdads hidden>${tick("brand", "Your brand")}<p class="muted small">You are promoting yourself or your own business.</p>
        ${tick("branded", "Branded content")}<p class="muted small">You are promoting another brand or a third party.</p>
        <p class="small" data-tdlabel></p></div></div>
    <div class="pz-cap"><b>AI-generated content</b>${tick("ai", "This video is AI-generated")}
      <p class="muted small">TikTok asks you to tick this when AI made realistic pictures, voices or video. The post then shows "Creator labeled as AI-generated".</p></div>
    <div class="pz-cap"><label><b>📅 When</b> <span class="muted small">(only for Schedule)</span><input type="datetime-local" data-tdwhen></label></div>
    <div class="inline-job" data-tdjob></div>
    <p class="muted small">After you post, TikTok can take a few minutes to process the video before it shows on your profile. The job line here shows how far it is. A scheduled post goes out at its time with exactly these choices (the studio has to be running then).</p>
    <p class="muted small">Until TikTok has audited your app, it only takes direct posts from a private account, as "Only me".</p>`;
  foot.innerHTML = `<p class="small" data-tdwhy role="status"></p><p class="small" data-tdconsent></p>
    <div class="foot-right"><button data-tdx>Cancel</button><button data-tdsched>Schedule</button><button class="primary" data-tdgo>Post to TikTok</button></div>`;
  api("GET", "/api/schedule/slot?platform=tiktok").then((x) => { const w = $("[data-tdwhen]", el); if (w && !w.value) w.value = calLocal(x.at); }).catch(() => {});
  const on = (k) => $(`[data-td="${k}"]`, el), who = $("[data-tdwho]", el), cap = $("[data-tdcap]", el);
  const spec = () => ({ direct: true, caption: cap.value, privacy: who.value, account: c.username, film: d.film,
    consent: on("branded").checked ? d.consent_branded : d.consent,
    ...Object.fromEntries($$("[data-td]", el).map((x) => [x.dataset.td, x.checked])) });
  let sent = false;
  const draw = () => {
    if (!on("disclose").checked) on("brand").checked = on("branded").checked = false;
    const s = spec(), onlyMe = [...who.options].find((o) => o.value === "SELF_ONLY");
    $("[data-tdads]", el).hidden = !s.disclose;
    if (onlyMe) { onlyMe.disabled = s.branded; onlyMe.title = s.branded ? "Branded content visibility cannot be set to private." : ""; }
    on("branded").disabled = s.privacy === "SELF_ONLY";
    on("branded").parentElement.title = s.privacy === "SELF_ONLY" ? "Branded content visibility cannot be set to private." : "";
    $("[data-tdwhonote]", el).hidden = !(s.branded || (s.disclose && s.privacy === "SELF_ONLY"));
    $("[data-tdlabel]", el).textContent = s.branded ? "Your photo/video will be labeled as 'Paid partnership'" : s.brand ? "Your photo/video will be labeled as 'Promotional content'" : "";
    $("[data-tdcount]", el).textContent = `${cap.value.length} / 2200`;
    $("[data-tdconsent]", foot).innerHTML = links(s.consent);
    const why = sent ? "" : bad.length ? "This video can't be posted from this account." : !s.privacy ? "Choose who can see this video first."
      : s.disclose && !s.brand && !s.branded ? "You need to indicate if your content promotes yourself, a third party, or both." : "";
    $("[data-tdwhy]", foot).textContent = why;
    for (const b of [$("[data-tdgo]", foot), $("[data-tdsched]", foot)]) { b.disabled = sent || !!why; b.title = why; }
  };
  el.oninput = el.onchange = draw;
  draw();
  $("[data-tdx]", foot).onclick = () => $(".modal-x", foot.closest(".modal")).click();      // (it asks when something was typed)
  $("[data-tdgo]", foot).onclick = guard(async () => {
    const s = spec();
    if (!await uiConfirm(`Post this video to TikTok now as ${c.nickname || c.username}? Who can see it: ${d.privacy[s.privacy]}.${prev ? " It was sent to TikTok before, so this can make a second post." : ""}`, { title: "Post to TikTok", ok: "🎵 Post now" })) return;
    const job = await api("POST", "/api/tiktok/post", { video, ...s, ...(prev ? { again: true } : {}) });
    sent = r.sent = true; draw();
    watchJob(job, $("[data-tdjob]", el), ...postWatch(video, "tiktok", "TikTok", "Posted to TikTok ✓"));
  });
  $("[data-tdsched]", foot).onclick = guard(async (e) => busy(e.currentTarget, "📅 Scheduling…", async () => {
    const v = $("[data-tdwhen]", el).value;
    if (!v) throw new Error("Pick a day and time first");
    if (prev && !await uiConfirm("It was sent to TikTok before, so this can make a second post.", { title: "Post it again?", ok: "Schedule it again" })) return;
    const r2 = await api("POST", "/api/schedule", { video, platform: "tiktok", at: new Date(v).getTime() / 1000, spec: spec(), ...(prev ? { again: true } : {}) });
    r.sent = true;
    close(null);
    toast(`Goes out ${vidTime(r2.item.at)}: TikTok. It's on the Calendar.`);
    videosChanged();
  }));
}

const vidBack = async (videos) => {                    // ↩ Undo of a delete: what the server said to put back
  const r = await api("POST", "/api/videos/restore", { videos });
  await videosChanged();
  if (r.failed.length) throw new Error(`${r.restored} are back, ${r.failed.length} not: ${r.failed[0]}`);
};
const videosChanged = () => api("GET", "/api/videos").then((v) => { VID_ALL = v; if (pageOpen("videos")) drawVideos(); });

/* ------------------------------------------------------------------ VIDEO EDITOR = the Create page (#create/<id>)
   One place to make or change a video: the script, scenes, shots, look & filters, text, watermark, sound, cast.
   Saves the episode (web/episode_edit.py) and renders it. The video being replaced is kept in output/previous/. */
document.addEventListener("click", (e) => {
  const b = e.target.closest && e.target.closest("[data-redit]");
  if (!b) return;
  document.querySelectorAll(".modal-wrap").forEach((w) => w.remove());   // a More / Post popup it was opened from
  openVideoEditor(b.dataset.redit);
});

// Videos page: rename (the name in the list only) and delete (moves the file to output/.trash, keeps the script)
document.addEventListener("click", async (e) => {
  const rn = e.target.closest && e.target.closest("[data-rename]");
  const del = e.target.closest && e.target.closest("[data-delete]");
  if (rn) {
    const title = await uiPrompt("Rename video", { label: "The name shown in the Videos list (the video itself is not changed)",
      value: rn.dataset.title || "", ok: "Rename" });
    if (!title || !title.trim()) return;
    try { await api("PUT", `/api/videos/${encodeURIComponent(rn.dataset.rename)}`,{ title: title.trim() }); }
    catch (err) { return toast(err.message, true); }
    toast("Renamed ✓");
    pageVideos();
  }
  if (del) {
    const name = del.dataset.title || del.dataset.delete;
    const kind = !VID_ALL.find((v) => v.key === del.dataset.delete)?.episode && /^(gameplay|skit)_/.exec(del.dataset.delete)?.[1];
    if (!(await uiConfirm(`Delete "${name}"? It goes to the trash. Its ${kind === "gameplay" ? "recording stays" : kind ? "lines go with it" : "script stays, so you can render it again"}.`,
      { title: "Delete video", ok: "Delete", danger: true }))) return;
    let r;
    try { r = await api("DELETE", `/api/videos/${encodeURIComponent(del.dataset.delete)}`); }
    catch (err) { return toast(err.message, true); }
    undoable("Video moved to the trash", () => vidBack(r.undo));
    pageVideos();
  }
});

// the editor's tools beside the video (web/js/vtimeline.js), each with its panels
const VE_TOOLS = [["script", "✍", "Script", [["script", "Script"]]], ["add", "➕", "Add", [["cast", "Cast"], ["scenes", "Places"], ["sound", "Sound"], ["text", "Text"]]],
  ["look", "🎨", "Look", [["look", "Look"], ["brand", "Watermark"]]]];
const VE_GRID = "display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:10px";

function openVideoEditor(id) { location.hash = "#create/" + encodeURIComponent(id); }

// the editor drawn into `root` (the Create page); id "" = a new video, saved under a new id the first time
async function editorPage(id, root, preset) {
  const { topic = "", link = "", where = "", ...presetEp } = preset || {};           // the Ideas page's topic and page are for the Script panel, not the file
  // the episode is needed; the lists fall back to empty so one failing request can't stop the editor opening
  const soft = (p, fallback) => p.catch(() => fallback);
  const [ep, models, music, fonts, TL] = await Promise.all([
    id ? api("GET", `/api/episodes/${id}`) : Promise.resolve({ ...blankEpisode(), ...presetEp }),
    soft(api("GET", "/api/imported/models"), []),
    soft(api("GET", "/api/music"), []), soft(api("GET", "/api/fonts"), []),
    id ? soft(api("GET", `/api/episodes/${id}/timeline`), {}) : Promise.resolve({})]);
  if (!root.isConnected || !pageOpen("create")) return;
  const isNew = !id;
  let known = id ? JSON.parse(JSON.stringify(ep)) : null;     // the file as this page knows it: a save says so when it was changed elsewhere
  const D = META.defaults;
  const setsNow = () => META.catalog.sets;
  const sfxKind = (kind) => Object.keys(META.sfx).filter((k) => META.sfx[k].kind === kind);
  const fontNames = (fonts || []).map((f) => (typeof f === "string" ? f : f.name)).filter(Boolean);
  const sceneOf = (s) => s.set || ep.set;
  const marksOf = (sid) => setsNow()[sid]?.marks || ["center"];
  const pairOpts = (pairs, cur) => pairs.map(([v, l]) => `<option value="${esc(v)}" ${String(v) === String(cur) ? "selected" : ""}>${esc(l)}</option>`).join("");
  const sceneOpts = (cur, blank) => {
    const sets = setsNow(), ids = Object.keys(sets);
    if (cur && !sets[cur]) ids.unshift(cur);                  // e.g. a "new:..." scene that isn't in the list yet
    return pairOpts([...(blank !== undefined ? [["", blank]] : []), ...ids.map((k) => [k, placeName(k)])], cur);
  };
  const castChoice = {};                                      // thing name -> "imp:<id>" | "generate"

  // runs of shots in the same place = scenes
  const runs = () => {
    const out = [];
    ep.shots.forEach((s, i) => {
      const sid = sceneOf(s), last = out[out.length - 1];
      if (last && last.sid === sid) last.idx.push(i); else out.push({ sid, idx: [i] });
    });
    return out;
  };

  // Look, Watermark and Text: the rows of the same options in Settings (S_TABS: names, order, helps), for this video.
  // What a video doesn't say itself follows Settings, or the look picked for it
  const usual = (obj) => ({ ...D[obj], ...META.settings[obj], ...(obj === "look" ? META.presets[ep.look_preset] : {}) });
  const isOwn = (obj, k) => k in (ep[obj] || {}) && JSON.stringify(ep[obj][k]) !== JSON.stringify(usual(obj)[k]);
  const styles = () => ({ ...S_TABS.captions[1][0][1][0][3].labels, build: "Big sentence text", ...(ep.staging === "desk" ? { desk: "The desk's own" } : {}) });      // desk: a Desk video's own (run_episode CAPTION_STYLES)
  const RARE = ["Rarely needed", [["captions.title_outline", "Title outline", "range", { min: 0, max: 3, step: 1 }], ["captions.group", "Words shown together", "range", { min: 1, max: 6, step: 1 }, "Only in the Pixel look."]]];      // (not in Settings)
  const ownGroups = (obj) => (obj === "captions" ? [...S_TABS.captions[1], ["Texts over the picture", S_TABS.overlays[1].flatMap(([, rows]) => rows).filter(([key]) => key === "captions.hud")], RARE] : S_TABS[obj][1])
    .map(([g, rows]) => [g, rows.filter(([key]) => key.startsWith(obj + "."))]).filter(([, rows]) => rows.length);
  const shownAs = ([key, , type, o = {}]) => {      // the usual setting in words, for the way back
    const [obj, k] = key.split("."), v = usual(obj)[k], label = (k === "style" ? styles() : o.labels || {})[v];
    return type === "bool" ? (v ? "on" : "off") : label ? label.split(" - ")[0] : [].concat(v).join(", ") || "empty";
  };
  const ownRow = (st) => (row) => {
    const [key, label, type, o = {}, help = ""] = row, [obj, k] = key.split(".");
    const mine = key === "captions.style" ? { options: Object.keys(styles()), labels: styles() } : type === "font" && fontNames.length ? { options: fontNames } : null;
    const list = mine ? mine.options : typeof o.options === "function" ? o.options() : o.options, v = st[obj][k];      // (what is stored is always in the list, e.g. a font that isn't installed)
    const has = type === "select" || mine ? { ...o, ...mine, options: list.map(String).includes(String(v)) ? list : [...list, v] } : o;
    const said = help.split(/(?<=\.) /).filter((x) => !/per video|Create page/.test(x)).join(" ");                  // (that's here)
    return `<div class="ve-own ${isOwn(obj, k) ? "on" : ""}">${settingRow(st, [key, label, mine ? "select" : type, has, said])}
      ${isOwn(obj, k) ? `<p class="ve-only"><b>Only this video</b><button class="small-btn" data-act="usual" data-obj="${obj}" data-k="${k}">↩ Back to ${esc(shownAs(row))}</button></p>` : ""}</div>`;
  };
  const ownRows = (obj) => {
    const st = { [obj]: { ...usual(obj), ...ep[obj] } }, groups = ownGroups(obj), n = (rows) => rows.filter(([key]) => isOwn(obj, key.split(".")[1])).length;
    const all = groups.reduce((a, [, rows]) => a + n(rows), 0), row = ownRow(st);
    return `<p class="muted small">What you change here is only for this video. The rest is as in Settings${obj === "look" && ep.look_preset ? ", with the look you picked" : ""}.</p>
      ${all > 1 || (obj === "captions" && badCycle()) ? `<div class="btns"><button data-act="usual-all" data-obj="${obj}">↩ Everything back to usual</button></div>` : ""}
      ${groups.length === 1 ? groups[0][1].map(row).join("") : groups.map(([g, rows]) => `<details class="cw-more"><summary>${esc(g)}${n(rows) ? ` <span class="ve-n">- ${n(rows)} only in this video</span>` : ""}</summary>${rows.map(row).join("")}</details>`).join("")}`;
  };
  const setOwn = (el) => {
    const [obj, k] = el.dataset.key.split("."), t = el.type;
    let v = t === "checkbox" ? el.checked : t === "range" || t === "number" ? Number(el.value) : el.value;
    if (el.dataset.idx) { const rgb = [...(ep[obj]?.[k] || usual(obj)[k])]; rgb[+el.dataset.idx] = v; v = rgb; }
    setObj(obj, k, v);
    const word = el.closest(".srow")?.querySelector(".val, .sw-word");
    if (word) word.textContent = t === "checkbox" ? (v ? "ON" : "OFF") : el.value;
  };
  const setObj = (obj, k, v) => { ep[obj] = ep[obj] || {}; ep[obj][k] = v; };
  // a walk goes to a mark of its place: another one when the new place doesn't have it ([x, y] is a spot, it stays)
  const walkFix = (s) => {
    const marks = setsNow()[sceneOf(s)]?.marks;
    for (const a of [s, ...(Array.isArray(s.actions) ? s.actions : [])]) if (typeof a.to === "string" && marks?.length && !marks.includes(a.to)) a.to = marks[0];
    for (const e of s.events || []) if (ep.cast?.[e.who]?.act) delete e.to;      // the render finds it a place beside her there
  };
  // a video that was rendered has a copy of (nearly) all of them, so that Settings never change it: there today's usual value is written in
  const hasCopy = (obj) => { const keys = Object.keys(D[obj]); return keys.filter((k) => !(k in (ep[obj] || {}))).length <= keys.length / 4; };
  const backToUsual = (obj, k) => {
    if (!ep[obj]) return;
    if (hasCopy(obj)) return setObj(obj, k, JSON.parse(JSON.stringify(usual(obj)[k])));
    delete ep[obj][k];
    if (Object.keys(ep[obj]).length) return;
    delete ep[obj];
    if (obj === "look" && !ep.look_preset) ep.look_usual = true;      // else its first render may pick one of the looks ticked in Settings (server.remember_look)
  };
  // the colour field this page once had saved three numbers there, and the render stops at them
  const badCycle = () => { const c = ep.captions?.cycle; return c !== undefined && !(Array.isArray(c) && c.every((x) => /^#/.test(x))); };

  // what is set in a shot's More: [what it says, is it set, does that open it]. The studio itself sets the last two on many shots
  const moreOf = (s) => [[`${s.duration} seconds`, s.duration !== undefined && s.duration !== null, true], [[].concat(s.sfx || []).length ? `sound: ${[].concat(s.sfx).map(soundName).join(" + ")}` : "no sound", "sfx" in s && !s.sfx_auto, true],
    [`light: ${nameOfWord("light", s.light)}`, !!s.light, true], [`shows ${s.cutaway}`, !!s.cutaway, true], ["the others", !!s.listen || !!s.both, true],
    [`camera: ${nameOfWord("move", s.move).toLowerCase()}`, (s.move || "static") !== "static"], ["who comes on", !!(s.events || []).length]].filter(([, on]) => on);
  const shotRow = (s, i) => {
    const multi = Array.isArray(s.actions);
    return `<div data-i="${i}"><label class="vt-say">What ${esc(!s.speaker || s.speaker === mainId(ep) ? "she" : titleCase(s.speaker))} says<textarea data-act="shot" data-k="line" rows="2" placeholder="Empty = nothing is said">${esc(s.line || "")}</textarea></label>
      <div class="row">
        ${speakersOf(ep).length > 1 ? `<label>Who says it<select data-act="shot" data-k="speaker">${pairOpts(speakersOf(ep).map((c) => [c, titleCase(c)]), s.speaker || mainId(ep))}</select></label>` : ""}
        <label>Place<select data-act="shot" data-k="set">${sceneOpts(s.set || "", setsNow()[ep.set] ? `${placeName(ep.set)}, as the video` : "As the video")}</select></label>
        <label>Camera<select data-act="shot" data-k="camera">${wordOptions("camera", Object.keys(cat().cameras), s.camera || "medium")}</select></label>
        ${multi ? `<label>Action<input type="text" disabled value="several, from the script"></label>`
          : `<div class="vt-act"><label>Action<select data-act="shot" data-k="action">${actionOptions(Object.keys(cat().anims), s.action || "idle")}</select></label><button data-find title="Search all actions" aria-label="Search all actions">🔎</button></div>`}
        <label>Face<select data-act="shot" data-k="expression">${wordOptions("expression", keysOf(cat().expressions), s.expression || "neutral")}</select></label>
      </div>${s.hand?.camera ? '<p class="muted small" style="margin:6px 0 0">You placed this camera by hand in 3D. Picking another one here takes that off.</p>' : ""}</div>`;
  };
  const shotMore = (s, i, extra) => {
    const set = moreOf(s), on = s.events || [];
    return `<details class="cw-more" ${set.some(([, , opens]) => opens) ? "open" : ""}><summary>More${set.length ? ` - ${esc(set.map(([n]) => n).join(", "))}` : ` <span class="muted small">- length, sound, light, camera move</span>`}</summary>
      <div class="row" data-i="${i}">
        <label>Length in seconds<input type="number" data-act="shot" data-k="duration" min="0.5" step="0.5" placeholder="as long as she talks" value="${esc(s.duration ?? "")}"></label>
        <label>Sound effect<select data-act="shot" data-k="sfx"><option value="__auto" ${"sfx" in s ? "" : "selected"}>The studio picks</option>
          <option value="" ${s.sfx === "" ? "selected" : ""}>None</option>${pairOpts(sfxKind("oneshot").map((k) => [k, META.sfx[k].label]), typeof s.sfx === "string" ? s.sfx : "")}</select></label>
        <label>Light<select data-act="shot" data-k="light"><option value="">As before</option>${wordOptions("light", Object.keys(cat().lights || {}), s.light || "")}</select></label>
        <label>Camera move<select data-act="shot" data-k="move">${wordOptions("move", keysOf(cat().moves), s.move || "static")}</select></label>
        <label class="vt-wide">Show this instead of her<input type="text" data-act="shot" data-k="cutaway" value="${esc(s.cutaway || "")}" placeholder="nothing, she stays in the picture"></label>
        ${(ep.co_stars || []).length ? `<label class="vt-wide">The others while this is said<select data-act="shot" data-k="listen"><option value="">Listen, turned to who speaks</option>${actionOptions(Object.keys(cat().anims).filter((a) => !cat().anims[a].moves && !["float_up", "land", "fall", "float"].includes(a)), s.listen || "")}</select></label>
        <label class="check vt-wide"><input type="checkbox" data-act="shot" data-k="both" ${s.both ? "checked" : ""}> Everyone in the frame</label>` : ""}</div>
      ${on.length ? `<h4 style="margin:12px 0 4px">Comes on or goes in this shot</h4>${on.map((e) => `<div class="tl-ev">
          <span>${esc(castName(ep, e.who))} <span class="muted small" title="${esc(e.do || "")}">${esc(nameOfWord("event", e.do))}</span></span>
          ${ep.cast?.[e.who]?.act ? '<span class="muted small" data-act-ev>set by its shots</span>' : `<button class="danger" data-ev data-who="${esc(e.who || "")}" data-do="${esc(e.do || "")}" title="Take this out of the shot">🗑</button>`}</div>`).join("")}
        <p class="muted small" style="margin:6px 0 0">Who or what plays them: ➕ Add, then Cast.</p>` : ""}
      ${extra || ""}</details>`;
  };
  const cat = () => META.catalog;

  const drawScenes = () => {
    const rs = runs();
    const cards = rs.map((r, n) => `<div class="panel" style="margin-bottom:10px">
        <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap">
          <b>Scene ${n + 1}</b><span class="muted small">shots ${r.idx[0] + 1}${r.idx.length > 1 ? "–" + (r.idx[r.idx.length - 1] + 1) : ""} (${r.idx.length})</span>
          <select data-act="run-scene" data-run="${n}" style="flex:1;min-width:170px">${sceneOpts(r.sid)}</select>
          <button data-act="run-gen" data-run="${n}">✨ Make a new place for these shots</button></div>
        <ul class="small" style="margin:8px 0 0;padding-left:18px">${r.idx.map((i) => `<li>${i + 1}. ${esc(ep.shots[i].line || "(no line)")}</li>`).join("")}</ul></div>`).join("");
    return `<p class="muted small" style="margin-top:0">Each card is one scene: the shots in the same place. Change the place for a whole card, or make a new place
        from a description (it's made now and shown here). Tap a shot to give only that one another place.</p>
      ${cards || '<p class="muted">No shots yet - ➕ Shot under the video adds one.</p>'}`;
  };
  // look presets as picture cards (web/looks/<slug>.jpg, made by pipeline/look_previews.py)
  const lookSlug = (p) => p.toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "");
  const drawLook = () => `<div class="look-cards ve-looks">
      <button class="look-card ${ep.look_preset ? "" : "on"}" data-act="look-card" data-v=""><span class="ve-look-none">As in Settings</span><b>Your usual look</b></button>
      ${Object.keys(META.presets).map((p) => `<button class="look-card ${ep.look_preset === p ? "on" : ""}" data-act="look-card" data-v="${esc(p)}">
        <img src="/static/looks/${lookSlug(p)}.jpg" alt="" loading="lazy"><b>${esc(p)}</b></button>`).join("")}</div>
    ${ownRows("look")}`;
  const drawText = (few) => `<label>Video language<select data-act="lang">${pairOpts([["", `As in Settings (${langName(META.settings.language)})`],
      ...Object.entries(cat().languages || {})], ep.language || "")}</select></label>
    ${(ep.language || META.settings.language || "en") !== "en" ? `<div class="btns"><button data-act="trans">🌐 Check translation</button></div>` : ""}
    ${few ? `<label style="margin-top:10px">Caption style<select data-act="cap-style">${pairOpts([["", `As in Settings (${(styles()[usual("captions").style] || usual("captions").style).split(" - ")[0]})`],
      ...Object.entries(styles())], (ep.captions || {}).style || "")}</select></label>${drawCta()}` : `<label>A shot in her room (🏠 My Room)<select data-act="bookend">${pairOpts([["__default", `As in Settings (${({ "": "no", end: "end", start: "start", both: "start and end" })[(META.settings.home || {}).bookend || ""]})`],
      ["", "No"], ["end", "At the end - she waves bye"], ["start", "At the start"], ["both", "Start and end"]], ep.home_bookend === undefined ? "__default" : ep.home_bookend)}</select></label>
    ${drawBuild()}
    ${drawExtras()}
    ${drawCta()}
    <h4 style="margin:16px 0 4px">Captions and title</h4>
    ${ownRows("captions")}`}`;
  // Big sentence text = captions.style "build"; the style it replaces comes back when it's unticked (this session)
  let oldStyle;                                                // (a new video has no id to keep it under yet)
  const oldStyleKey = () => "lp_oldstyle_" + id;
  // before there are shots: only what ✨ Write and 🎬 Direct use; the rest of the Text panel comes with the editor
  const drawMore = () => `<details class="sp-opts" data-more ${$("[data-more]", root)?.open ? "open" : ""}><summary>More <span class="muted small">- language, captions, comment keyword</span></summary>${drawText(true)}</details>`;
  const drawBuild = () => `<div class="panel" style="margin:10px 0">
      <label class="check"><input type="checkbox" data-act="build" ${(ep.captions || {}).style === "build" ? "checked" : ""}> <b>Big sentence text</b></label>
      <p class="muted small" style="margin:4px 0 0">Whole sentences that build up word by word, a big last word, a transition after every sentence.
        The title card, sound words and most on-screen extras are left out.</p></div>`;
  // on-screen extras in THIS video (the user, 2026-11-28: switch off the ones that don't make sense, then re-render)
  const EXTRAS = [["meter", "📊 Meters"], ["count", "🔢 Counters"], ["label", "🪧 Name signs"], ["bubble", "💬 Speech bubbles"],
    ["header", "📑 Section headers"], ["arrow", "⬇️ Arrow labels"], ["pov", "🎴 POV card"], ["dialog", "🗔 Dialog boxes"], ["card", "🟥 Title cards (one big word)"], ["tag", "🏷 Corner tag (BOSS: ME)"],
    ["hp", "💚 HP bars"], ["gauge", "🎛 Risk dials"], ["status", "🏷 Status tags (with Big sentence text)"], ["pickup", "💫 Pickup rings under things (rendering takes longer)"]];
  const drawExtras = () => {
    const used = new Set(ep.shots.flatMap((s) => (s.hud || []).map((h) => h.kind)));
    if (Object.values(ep.cast || {}).some((c) => c && c.demo && !c.act)) used.add("pickup");
    const set = usual("captions"), kinds = { ...set.hud_kinds, ...((ep.captions || {}).hud_kinds || {}) };
    // pickup rings: the video's own choice (ep.rings), else only Cosy explainer videos with the Settings switch on
    kinds.pickup = ep.rings !== undefined ? ep.rings : (ep.template === "cosy_explainer" && set.hud_kinds.pickup !== false);
    const stick = (ep.captions || {}).stickers ?? set.stickers;
    const rows = EXTRAS.filter(([k]) => used.has(k)).map(([k, l]) =>
      `<label class="check"><input type="checkbox" data-act="extra" data-k="${k}" ${kinds[k] !== false ? "checked" : ""}> ${l}</label>`);
    rows.push(`<label class="check"><input type="checkbox" data-act="extra" data-k="stickers" ${stick ? "checked" : ""}> 💥 Sound words (BOOM!, POP!)</label>`);
    return `<div class="panel" style="margin:10px 0"><b>On-screen extras in this video</b>
      <p class="muted small" style="margin:4px 0 6px">Untick what doesn't make sense, then press 🎬 Render. That one is quick.</p>
      <div style="display:flex;flex-wrap:wrap;gap:6px 16px">${rows.join("")}</div></div>`;
  };
  // the Instagram comment keyword (igreply answers "Comment WORD" with a DM); shown on the end card
  const drawCta = () => {
    const c = ep.cta || {};
    const gifts = Object.entries(CTA_GIFTS).map(([k, l]) => [k, l]);
    return `<div class="panel" style="margin:10px 0"><b>💬 Comment keyword (Instagram auto-reply)</b>
      <p class="muted small" style="margin:4px 0 6px">People who comment this word get a DM. It goes on the end card. Rendering again for it is quick.</p>
      <label class="check"><input type="checkbox" data-act="cta-on" ${c.word ? "checked" : ""}> Use a keyword in this video</label>
      ${c.word ? `<div style="${VE_GRID}">
        <label>Keyword<input type="text" data-act="cta" data-k="word" value="${esc(c.word)}" maxlength="16"></label>
        <label>They get<select data-act="cta" data-k="gift">${pairOpts(gifts, c.gift || "text")}</select></label>
        <label style="grid-column:1/-1">The DM's message<textarea data-act="cta" data-k="message" rows="3" maxlength="900" placeholder="${(c.gift || "text") === "text" ? "Empty = a little secret about this video, written at the first comment" : "Empty = only what they asked for"}">${esc(c.message || "")}</textarea></label></div>
        ${(c.gift || "text") === "text" ? `<button data-act="cta-secret" style="margin-top:8px" title="The AI writes a little secret about this video. You can change it">✨ Write ${c.message ? "another" : "a"} secret</button>` : ""}` : ""}</div>`;
  };
  const drawBrand = () => ownRows("branding");
  const drawSound = () => {
    const musicCur = ep.music === undefined ? "__default" : ep.music;
    const track = music.find((t) => t.path === ep.music);
    const ambCur = ep.ambience === undefined ? "auto" : ep.ambience;
    return `<h4 style="margin:0 0 4px">Background music</h4>
      <select data-act="music">${pairOpts([["__default", "Default music (from your settings)"], ["", "No music"],
        ...music.map((t) => [t.path, t.name])], musicCur)}</select>
      ${track ? `<audio controls src="${esc(track.url)}" style="width:100%;margin-top:6px"></audio>` : ""}
      <h4 style="margin:16px 0 4px">Background sound</h4>
      <select data-act="ambience">${pairOpts([["auto", "Automatic (by place)"], ["", "No background sound"],
        ...sfxKind("ambience").map((k) => [k, META.sfx[k].label])], ambCur)}</select>
      <p class="muted small">Each shot has its own sound effect: tap the shot to change it.</p>`;
  };
  // 👥 who and what appears (the user, 2026-11-28: "a bystander spawns in and I want to remove it, or change its
  // model"): every person / thing with 🗑 remove, 📦 a model of yours, 🧍 an actor (people), ✨ its own (things);
  // and the cutaways, each removable. Removed people's lines go to her.
  const modelName = (mid) => (models.find((m) => m.id === mid) || {}).name || mid;
  const castNow = (name, info) => {
    if (castChoice[name] === "generate" || info.generated) return "✨ made by the AI for this video";
    const imp = (castChoice[name] || "").startsWith("imp:") ? castChoice[name].slice(4) : (info.model_id || (info.def?.by === "imported" && info.def.model?.id));
    if (imp) return `📦 ${modelName(imp)}`;
    if (info.actor) return `🧍 actor: ${info.actor}`;
    return info.type === "person" ? "🧍 picked at render (an actor of yours, or a generic person)" : "picked at render (your models first)";
  };
  const drawThings = () => {
    const cast = Object.entries(ep.cast || {}).filter(([, info]) => info);
    const cuts = ep.shots.map((s, i) => [s, i]).filter(([s]) => s.cutaway);
    const rows = cast.map(([name, info]) => {
      if (info.act) return `<div class="panel" style="margin-bottom:8px;display:flex;gap:10px;align-items:center;flex-wrap:wrap">
        <div style="flex:1;min-width:180px"><b>${esc(ACT_PROPS[info.act]?.name || info.act)}</b> <span class="muted small">prop</span>
          <div class="muted small">It moves on her words. Tap a shot it's in to change what it shows, under The method.</div></div>
        <button class="danger" data-act="cast-rm" data-name="${esc(name)}" title="Take it out of this video">🗑 Remove</button></div>`;
      const lines = ep.shots.filter((s) => s.speaker === name && s.line).length;
      const enters = ep.shots.filter((s) => (s.events || []).some((e) => e.who === name)).length;
      return `<div class="panel" style="margin-bottom:8px;display:flex;gap:10px;align-items:center;flex-wrap:wrap">
        <div style="flex:1;min-width:180px"><b>${esc(titleCase(name))}</b> <span class="muted small">${info.type === "person" ? "person" : "thing"}${info.style ? " · " + esc(info.style) : ""}
          · in ${enters} shot${enters === 1 ? "" : "s"}${lines ? ` · says ${lines} line${lines === 1 ? "" : "s"}` : ""}</span>
          <div class="muted small">${esc(castNow(name, info))}${info.looks ? ` · “${esc(String(info.looks).slice(0, 60))}”` : ""}</div></div>
        <button data-act="cast-model" data-name="${esc(name)}" title="One of your imported models plays it">📦 My model</button>
        ${info.type === "person" ? `<button data-act="cast-actor" data-name="${esc(name)}" title="One of your actors plays them">🧍 Actor</button>`
          : `<button data-act="cast-gen" data-name="${esc(name)}" title="The AI makes its own for this video">✨ Make its own</button>`}
        <button data-act="cast-auto" data-name="${esc(name)}" title="Let the studio pick again at render">↩ Auto</button>
        <button class="danger" data-act="cast-rm" data-name="${esc(name)}" title="Take it out of this video">🗑 Remove</button>${(ep.co_stars || []).includes(name) ? WR.html(name) : ""}</div>`;
    }).join("");
    const cutRows = cuts.map(([s, i]) => `<div style="display:flex;gap:8px;align-items:center;margin-bottom:6px">
        <span style="flex:1"><span class="muted small">shot ${i + 1} · “${esc((s.line || "").slice(0, 40))}”</span> → 📷 ${esc(s.cutaway)}</span>
        <button class="danger" data-act="cut-rm" data-i="${i}" title="No cutaway on this shot (she says the line on camera)">🗑</button></div>`).join("");
    const said = (who) => ep.shots.filter((s) => s.line && (s.speaker || mainId(ep)) === who).length;
    const stars = [mainId(ep), ...(ep.co_stars || []).filter((who) => !ep.cast?.[who])].map((who, k) => `<div class="panel" data-star="${esc(who)}" style="margin-bottom:8px"><b>${esc(titleCase(who))}</b>
        <span class="muted small">${k ? "also in it" : "main character"} · says ${said(who)} line${said(who) === 1 ? "" : "s"}</span>${WR.html(who)}</div>`).join("");
    return `<p class="muted small" style="margin-top:0">Everyone and everything in this video. You see a change in the video after the next 🎬 Render.</p>
      ${stars}${rows}
      ${cuts.length ? `<h3 style="margin:14px 0 6px">Cutaways</h3>${cutRows}` : ""}`;
  };
  const castAct = async (act, name, m) => {
    const info = (ep.cast || {})[name];
    if (!info) return;
    if (act === "cast-rm" && info.act) {
      if (!(await uiConfirm(`Take the ${ACT_PROPS[info.act]?.name.toLowerCase() || "prop"} out of this video? The pictures it took the place of come back.`, { title: "Remove", ok: "🗑 Remove", danger: true }))) return;
      VT.push("act");
      actRemove(ep);
    } else if (act === "cast-rm") {
      const lines = ep.shots.filter((s) => s.speaker === name && s.line).length;
      if (!(await uiConfirm(`Take ${titleCase(name)} out of this video?${lines ? ` Their ${lines} line${lines === 1 ? "" : "s"} will be said by her instead.` : ""}`, { title: "Remove", ok: "🗑 Remove", danger: true }))) return;
      delete ep.cast[name];
      delete castChoice[name];
      for (const s of ep.shots) {
        if (s.events) { s.events = s.events.filter((e) => e.who !== name); if (!s.events.length) delete s.events; }
        if (s.speaker === name) delete s.speaker;
        if (s.show?.who === name) delete s.show;
      }
    } else if (act === "cast-model") {
      const mid = await pickImportedModel(info.type === "person" ? "People" : "", name.replace(/_/g, " "));
      if (!mid) return;
      if (info.type === "person") {
        if (ep.shots.some((s) => s.speaker === name && s.line)) { toast("They speak, so one of your actors plays them - use 🧍 Actor", true); return; }
        info.model_id = mid; delete info.actor; delete info.def;
      } else { castChoice[name] = "imp:" + mid; delete info.generated; }
    } else if (act === "cast-actor") {
      const aid = await pickActor(info.actor || "");
      if (!aid) return;
      info.actor = aid; info.type = "person"; delete info.model_id; delete info.def;
    } else if (act === "cast-gen") {
      castChoice[name] = "generate";
    } else if (act === "cast-auto") {
      delete castChoice[name]; delete info.model_id; delete info.actor; delete info.generated;
      if (info.def && (info.def.by === "imported" || info.def.source === "imported")) delete info.def;
    }
    draw(m);
  };
  const shotChange = (el) => {
    const i = +el.closest("[data-i]").dataset.i, s = ep.shots[i], k = el.dataset.k, v = el.value;
    if (k === "duration") { if (v) s.duration = +v; else delete s.duration; }
    else if (k === "set") { if (v) s.set = v; else delete s.set; }
    else if (k === "sfx") { delete s.sfx_auto; if (v === "__auto") delete s.sfx; else s.sfx = v; }
    else if (k === "both") { if (el.checked) s.both = true; else delete s.both; }
    else if (k === "speaker") { if (!v || v === mainId(ep)) delete s.speaker; else s.speaker = v; }
    else if (k === "line") { const said = v.replace(/\s*\n\s*/g, " "); if (said) s.line = said; else delete s.line; }      // (one line a shot)
    else if (v === "") delete s[k];
    else s[k] = v;
    if ((k === "camera" || k === "move") && s.hand?.camera) { byhand.keep(s, s.hand.moves); toast("The camera by hand was taken off. Undo brings it back"); }
    if (k === "camera") delete s.zoom, delete s.see_fire;               // (it belonged to the camera before: a wide view at a scare's zoom isn't wide)
    if (k === "action") { if (cat().anims[v]?.moves) s.to = s.to || marksOf(sceneOf(s))[0]; else delete s.to; }
    if (k === "set") walkFix(s);
  };

  // ▶ Timeline (web/js/vtimeline.js): player, tracks, inspector. The check's findings sit on their shots.
  const tlIssues = (i) => (TL.issues || []).filter((x) => (x.shots || []).some((n) => (ep.shots[i]?._tl || {}).tile === n - 1));
  const tile = (t) => TL.sheet && TL.tiles
    ? `background-image:url('${TL.sheet}');background-size:${TL.tiles * 100}% 100%;background-position:${TL.tiles > 1 ? (t / (TL.tiles - 1)) * 100 : 0}% 0` : "";
  const keysOf = (x) => (Array.isArray(x) ? x : Object.keys(x || {}));    // catalog lists come as lists or dicts
  // one shot's fields: the timeline's inspector and the phone's shot popup
  const fixBody = (i, extra) => {          // the first things first, the rest folded (extra = what only the panel has, for More)
    const s = ep.shots[i], bad = tlIssues(i);
    return `${bad.length ? `<div class="check-list" style="margin-bottom:8px">${bad.map((x) => `<div class="check-item ${x.level}">${x.level === "warn" ? "⚠️" : "ℹ️"} ${esc(x.what)}${x.fix ? `<div class="muted small">→ ${esc(x.fix)}</div>` : ""}</div>`).join("")}</div>` : ""}
        ${shotRow(s, i)}
        ${VZ.html(i)}
        ${shotMore(s, i, extra)}
        ${ep.template === "method" ? `${MP.warn(i)}<details class="cw-more" ${s.act && !actCue(s) ? "open" : ""}><summary>🧭 The method <span class="muted small">- what it decided for this line</span></summary>${MP.html(i)}</details>` : ""}`;
  };
  const bindFix = (root, i, after) => {
    const s = ep.shots[i];
    root.onchange = (e) => {
      e.stopPropagation();
      if (e.target.dataset.vz) return VZ.pick(i, e.target);
      if (e.target.dataset.mp) return MP.pick(i, e.target);
      if (e.target.dataset.act === "shot") { shotChange(e.target); if (after) after(); else { VZ.paint(); MP.paint(); } }
    };
    root.oninput = (e) => { e.stopPropagation(); if (e.target.dataset.act === "shot" && e.target.dataset.k === "line") shotChange(e.target); };
    root.onclick = (e) => {
      const z = e.target.closest("button[data-vz]");
      if (z) return VZ.click(i, z);
      const p = e.target.closest("button[data-mp]");
      if (p) return MP.click(i, p);
      if (e.target.closest("[data-find]")) return pickAction(Object.keys(cat().anims), s.action || "idle").then((v) => {
        const el = v && $('[data-k="action"]', root);
        if (el) { el.focus(); el.value = v; el.dispatchEvent(new Event("change", { bubbles: true })); }      // (as if picked in the list, with its undo point)
      });
      const b = e.target.closest("[data-ev]");
      if (!b) return;
      const k = (s.events || []).findIndex((x) => (x.who || "") === b.dataset.who && (x.do || "") === b.dataset.do);      // (its place moves when a prop is removed)
      if (k >= 0) { VT.push(); s.events.splice(k, 1); }
      if (!s.events?.length) delete s.events;
      if (after) return after();
      b.closest(".tl-ev").hidden = true;
    };
    VZ.paint();
    MP.paint();
  };
  const openShotFix = (i, m) => {
    const s = ep.shots[i];
    if (!s) return;
    openModal({
      title: `Shot ${i + 1}`, wide: true, body: fixBody(i),
      buttons: [{ label: "🗑 Delete this shot", left: true, danger: true, onClick: async () => {
          if (!(await uiConfirm(`Delete shot ${i + 1}${s.line ? ` (“${s.line.slice(0, 50)}”)` : ""}?`, { title: "Delete shot", ok: "🗑 Delete", danger: true }))) return false;
          VT.push();
          vzKeep(ep.shots, () => { ep.shots.splice(ep.shots.indexOf(s), 1); });
        } },
        { label: "🧊 See it in 3D", value: "3d" }, { label: "Done", primary: true }],
      onOpen: (pm) => { const body = $(".modal-body", pm); VT.fields(body); bindFix(body, i); },
    }).then((v) => { VT.settle(); draw(m); if (v === "3d") return VT.in3d(ep.shots.indexOf(s)); }).catch((err) => toast(err.message, true));
  };
  // what saving costs: a re-encode when only sound / text / look changed, else every 3D frame again
  let base = JSON.stringify(ep), baseKey = vtPicture(ep, true);      // the video as the last render drew it (its key again once it's known what they usually wear)
  const showCost = (m) => {
    const el = $("#ve-cost", m);
    if (!el) return;
    const quick = TL.src === "render" && TL.video && !TL.stale && vtPicture(ep) === baseKey;
    el.innerHTML = quick ? "⚡ <b>Rendering is quick</b>: only sound, text or the look changed."
      : "🎬 <b>Rendering takes longer</b>: the shots changed, so every picture is made again. The video you have now is kept.";
  };
  let VT = null;
  // before there are shots only the title and the Script panel show. Once the editor is open it stays: ↩ Undo of the first 🎬 Direct is in it
  let starting = !ep.shots.length;
  const stage = () => {
    starting &&= !ep.shots.length;
    $(".ve-page", root).classList.toggle("ve-start", starting);
    if (root.isConnected && pageOpen("create")) makingRow(starting ? "talk" : "");      // (another page may be open by now)
  };
  const VZ = visualPanel({ ep, root, same: (fn) => same(fn), redraw: () => draw(root), undoPoint: () => VT.push(), cost: () => showCost(root) });
  const MP = methodPanel({ ep, root, id: () => id, undoPoint: (w) => VT.push(w), redraw: () => draw(root), redirect: (point) => SP.redirect(point) });
  const WR = wearPanel({ ep, root, clean: () => cleanEp(), undoPoint: () => VT.push("wear"), redraw: () => draw(root),
    id: () => id, loaded: () => { baseKey = vtPicture(JSON.parse(base), true); if (VT) same(() => draw(root)); } });
  const SP = scriptPanel({ ep, root, isNew, topic, link, where, place: !ep.shots.length && ep.set !== "auto" ? ep.set : "", undo: () => VT.undo(), stay: () => VT.panel("script"), canUndo: () => starting && VT.canUndo(), more: () => (starting ? drawMore() : ""), save: () => save(), id: () => id, redraw: () => draw(root), undoPoint: (withScript) => VT && VT.push(withScript),
    directed: () => {                     // new shots: the old render's times no longer belong to them
      for (const k of Object.keys(TL)) delete TL[k];
      VT.mount(root, $("#ve-body", root)); VT.panel("clip"); showCost(root);
      WR.suggest();
    } });
  const DRAW = { script: SP.html, scenes: drawScenes, look: drawLook, text: drawText, brand: drawBrand, sound: drawSound, cast: drawThings };
  // one screen: the timeline is always there; a change elsewhere redraws its tracks and the open panel
  const draw = (m) => {
    WR.line();                               // (somebody else may star now)
    if (VT) VT.refresh();
    else {
      VT = veTimeline({ ep, TL, tile, fixBody, bindFix, issues: tlIssues, main: mainId(ep), runs, openShotFix, get id() { return id; },
        tools: VE_TOOLS, panel: ep.shots.length ? "" : "script", panelHtml: (k) => DRAW[k](),
        panelBind: (k, box) => { if (k === "script") SP.bind(box); }, save: () => save(), changed: () => { showCost(m); stage(); },
        pictures: VZ.choose });
      VT.mount(m, $("#ve-body", m));
    }
    showCost(m);
  };

  // what a save writes: without the timeline's own notes (vtimeline.js)
  const cleanEp = () => ({ ...ep, shots: ep.shots.map(({ _tl, _k, ...s }) => vzShot(s)) });
  // everything you can change here, as text; an idea's own page is read by itself, so it doesn't count
  const stateNow = () => JSON.stringify([Object.entries({ ...cleanEp(), script: ep.script || undefined, source: ep.source?.idea ? undefined : ep.source })
    .sort(([a], [b]) => (a < b ? -1 : 1)), castChoice, SP.typed()]);
  let saved = stateNow();
  const same = (fn) => { const clean = stateNow() === saved; fn(); if (clean) saved = stateNow(); };      // the studio's own change
  const askChanged = () => openModal({ title: "This video was changed somewhere else",
    body: `<p class="modal-msg">It was saved in another window or on another device after you opened it here. Which one do you want to keep?</p>
      <p class="muted small">Keep mine: your version is saved, the other one goes to the trash.<br>Open the other one: your changes here are gone.</p>`,
    buttons: [{ label: "Cancel", value: null }, { label: "Open the other one", danger: true, value: "other" }, { label: "Keep mine", primary: true, value: "mine" }] });
  // what the save had to take out of the file goes from the page too
  const takeOut = (mended, sent, keys) => {
    if (!Object.keys(mended || {}).length) return;
    same(() => { if (mended.act) actOut(ep); if (mended.dress) delete ep.dress;
      if (mended.hand) {                    // (what was moved by hand and isn't there any more)
        byhand.takeOut(ep, sent, known, keys, (k) => ep.shots.find((s) => s._k === k));
      } });
    if (root.isConnected) draw(root);
  };
  // what the first render wrote into the file and this page never had (what they wore, the look): else the next save would take it out again
  const keepCopies = (sent) => same(() => {
    const was = JSON.stringify(ep);
    const copy = (k) => JSON.parse(JSON.stringify(known[k]));
    for (const k of ["captions", "branding"]) if (known[k]) ep[k] = { ...copy(k), ...ep[k] };
    if (ep.look_preset === sent.look_preset && ep.look_usual === sent.look_usual) {      // (not when another look was picked during the save)
      if (known.look) ep.look = { ...copy("look"), ...ep.look };
      if (known.look_preset) ep.look_preset = known.look_preset;
    }
    for (const [cid, id] of Object.entries(known.outfits || {})) if (!sent.outfits?.[cid] && !ep.outfits?.[cid]) ep.outfits = { ...ep.outfits, [cid]: id };
    if (root.isConnected && JSON.stringify(ep) !== was) draw(root);
  });
  const saidOf = (r) => {                   // what to tell after a save, "" = nothing special
    const out = Object.values(r.mended || {}).join(" "), still = actStill(ep);
    return out || savedOld() || (r.moved_marks?.length ? `Saved - shot ${r.moved_marks.join(", ")} moved to the scene's first place` : "")
      || (still.length ? `Saved. The prop stands still in shot ${still.join(", ")}: she doesn't say its word there. Pick another under The method` : "");
  };
  const write = async () => {
    await SP.settled();                     // a link still being read belongs to the video too
    VZ.settle();
    const clean = cleanEp(), keys = ep.shots.map(vtKey), state = stateNow();
    if (!id) {                              // a new video: its own file from now on (title + a short stamp)
      id = episodeId(ep.title);
      const made = await api("PUT", `/api/episodes/${id}`, clean);
      known = JSON.parse(JSON.stringify(made.base || clean)); saved = state;
      startSaved(preset);                   // (its idea leaves the start page's box)
      takeOut(made.mended, clean, keys);
      if (document.body.contains(root)) {     // (a slow link: another page may be open by now)
        history.replaceState(null, "", "#create/" + encodeURIComponent(id));
        localStorage.setItem("lp_edit", id);
      }
      WR.saved();
      return made;
    }
    const models = { ...castChoice };
    const send = (force) => api("POST", `/api/episodes/${id}/apply`, { episode: clean, cast_models: models, base: known, ...(force ? { force } : {}) });
    const r = await send().catch(async (e) => {
      if (e.status !== 409) throw e;
      const pick = await askChanged();
      if (pick === "mine") return send(true);
      if (pick !== "other") throw new Error("Not saved");
      UNSAVED = null;
      if (root.isConnected) await pageCreate(); else openVideoEditor(id);
      throw new Error("This is the other version now. Yours wasn't saved");
    });
    known = r.base; saved = state;
    keepCopies(clean);
    takeOut(r.mended, clean, keys);
    return r;
  };
  let saving = Promise.resolve();
  const save = () => (saving = saving.catch(() => {}).then(write));        // one after the other: the second knows what the first wrote
  const savedOld = () => (ep.shots.some((s) => s.visual?._job && s.visual._prev) ? "Saved with the old picture. Save again when the new one is ready." : "");
  const generateScene = async (m, idx, idea) => {
    const own = new Set(idx.map((i) => vtKey(ep.shots[i])));       // (they may be moved or cut while it's made)
    const job = await api("POST", "/api/sets/generate", { idea });
    watchJob(job, $("#ve-job", m), async (j) => {
      if (j.status !== "done" || !j.result?.set) return jobFailed(j, "The new place couldn't be made");
      await refreshMeta();                                   // the new place is now in the scene lists
      for (const s of ep.shots) if (own.has(s._k)) { s.set = j.result.set; walkFix(s); }
      toast("New place ready ✓");
      draw(m);
    });
  };

  // the page: the title like a project name, the file buttons, then the editor
  const m = root;
  const state = () => {
    const el = $("#ve-state", m);
    if (el) el.textContent = !id ? "not saved yet" : TL.rendered ? "rendered" : "saved, not rendered";
  };
  m.innerHTML = `<div class="ve-page">
    <h3 class="sp-step">1. What is your video about?</h3>
    <div class="ve-pagehead">
      <input type="text" id="ve-title" class="ve-title" aria-label="Title" placeholder="A title, e.g. Why do cats love boxes?" value="${esc(ep.title || "")}">
      <button id="ve-dice" title="A random idea from your list, with a title for it">🎲 Surprise me</button>
      <button id="ve-ideas" title="Title ideas - about the idea you started from, or what's in the box">✨ Titles</button>
      <span class="muted small" id="ve-state"></span>
      <div class="btns ve-filebtns">
        <button id="ve-new" title="Start a new video">＋ New</button>
        <button id="ve-open" title="Open one of your videos or drafts">📂 Open</button>
        <button id="ve-save">💾 Save</button>
        <button id="ve-render" class="primary">🎬 Render</button></div></div>
    <div id="ve-sugg" class="chips ve-sugg" hidden></div>
    <div class="inline-job" id="ve-job"></div>
    <div id="ve-wear" role="status"></div>
    <div id="ve-body" class="ve-body"></div>
    <p class="muted small" id="ve-cost" style="margin-top:10px"></p></div>`;
  state();
  if (id) localStorage.setItem("lp_edit", id);
  $("#ve-new", m).onclick = () => { location.hash = "#create"; };
  $("#ve-open", m).onclick = guard(() => openEpisodePicker());
  $("#ve-ideas", m).onclick = guard((e) => SP.suggest(e.currentTarget));
  $("#ve-dice", m).onclick = guard(async (e) => busy(e.currentTarget, "🎲", async () => {   // a random idea -> a title
    const list = (await api("GET", "/api/ideas/fresh?n=30")).ideas || [];
    if (!list.length) return toast("No fresh ideas yet - get some on the 💡 Ideas page", true);
    const it = list[Math.floor(Math.random() * list.length)];
    let titles = it.titles || [];
    if (!titles.length) titles = await api("POST", `/api/ideas/${encodeURIComponent(it.id)}/titles`, { model: CS.model })
      .then((r) => r.titles || [], () => []);
    if (!titles.length) titles = [it.topic];             // no AI: the topic itself
    ep.title = titles[Math.floor(Math.random() * titles.length)];
    $("#ve-title", m).value = ep.title;
    SP.useIdea(it);
    toast(`🎲 ${it.topic}`);
  }));
  $("#ve-save", m).onclick = guard(async (e) => {
    await busy(e.currentTarget, "Reading…", () => SP.settled());
    const r = await save();
    state();
    toast(saidOf(r) || "Saved", !!Object.keys(r.mended || {}).length);
  });
  $("#ve-render", m).onclick = guard(async (e) => {
    if (!ep.shots.length) { VT.panel("script"); return toast("Write a script and make the shots first (✍ Script)", true); }
    await busy(e.currentTarget, "Reading…", () => SP.settled());
    const r = await save();
    state();
    if (saidOf(r)) toast(saidOf(r), !!Object.keys(r.mended || {}).length);
    const order = VT.order(), sentEp = JSON.stringify(ep), sent = vtPicture(ep), job = await api("POST", "/api/render", { id, fresh_voice: false });
    watchJob(job, $("#ve-job", m), async (j) => {
      toast(j.status === "done" ? "Video ready ✓" : "Render failed - Details shows why", j.status !== "done");
      if (j.status === "done" && document.body.contains(m) && location.hash.endsWith(encodeURIComponent(id))) {
        const edited = vtPicture(ep) !== sent;      // while it rendered
        await VZ.fromDisk(id);
        base = edited ? sentEp : JSON.stringify(ep);
        baseKey = vtPicture(JSON.parse(base), true);
        MP.load();
        await VT.reload("", order);         // the new render in the player
        showCost(m);
        state();
      }
    });
  });
  m.addEventListener("change", () => showCost(m));
  m.addEventListener("input", () => showCost(m));
  $("#ve-title", m).oninput = (e) => { ep.title = e.target.value; };
  $("#ve-wear", m).onclick = WR.click;
  const box = $("#ve-body", m);
  box.addEventListener("click", WR.click);
  box.addEventListener("click", async (e) => {
    const b = e.target.closest("button");
    if (!b) return;
    if (b.dataset.act === "trans") { await checkTranslation(ep, b).catch((err) => toast(err.message, true)); return; }
    if ((b.dataset.act || "").startsWith("cast-")) { await castAct(b.dataset.act, b.dataset.name, m).catch((err) => toast(err.message, true)); return; }
    if (b.dataset.act === "cta-secret") {
      if (!(ep.script || "").trim()) return toast("Write the script first: the secret is about its story", true);
      if (ep.cta.message && !ep.cta.ai && !(await uiConfirm("Replace your own message with a secret the AI writes?", { title: "Write a secret", ok: "✨ Write it" }))) return;
      await busy(b, "✨ Writing…", () => ctaSecret(ep, true)).catch((err) => toast(err.message, true));
      return;
    }
    if (b.dataset.act === "cut-rm") { delete ep.shots[+b.dataset.i].cutaway; toast("Cutaway removed"); draw(m); return; }
    if (b.dataset.act === "look-card") {    // the saved copy of the look would hide the preset completely
      if (b.dataset.v) { ep.look_preset = b.dataset.v; delete ep.look_usual; } else { delete ep.look_preset; ep.look_usual = true; }
      delete ep.look; return draw(m);
    }
    if (b.dataset.act === "usual") { backToUsual(b.dataset.obj, b.dataset.k); return draw(m); }
    if (b.dataset.act === "usual-all") {
      const obj = b.dataset.obj;
      if (obj === "captions" && badCycle()) backToUsual(obj, "cycle");
      for (const [, rows] of ownGroups(obj)) for (const [key] of rows) if (isOwn(obj, key.split(".")[1])) backToUsual(obj, key.split(".")[1]);
      return draw(m);
    }
    if (b.dataset.act === "run-gen") {
      const r = runs()[+b.dataset.run];
      const idea = await uiPrompt("✨ A new place for these shots", { label: "Describe the place - it's made now (it can take a few minutes)",
        placeholder: "e.g. a rainy rooftop at night, a candy shop, the moon", ok: "Make it" });
      if (idea) await generateScene(m, r.idx, idea);
      return;
    }
  });
  box.addEventListener("change", (e) => {
    const el = e.target, act = el.dataset.act;
    if (act === "shot") { shotChange(el); return draw(m); }
    if (act === "run-scene") {
      const r = runs()[+el.dataset.run];
      for (const i of r.idx) { if (el.value === ep.set) delete ep.shots[i].set; else ep.shots[i].set = el.value; walkFix(ep.shots[i]); }
      return draw(m);
    }
    if (el.dataset.key) { setOwn(el); return draw(m); }
    if (act === "build") {
      if (el.checked) {
        oldStyle = (ep.captions || {}).style || "";
        if (id) sessionStorage.setItem(oldStyleKey(), oldStyle);
        setObj("captions", "style", "build");
      } else {
        const old = oldStyle ?? sessionStorage.getItem(oldStyleKey());
        if (old) setObj("captions", "style", old); else backToUsual("captions", "style");     // "" = as in Settings
      }
      return draw(m);
    }
    if (act === "cap-style") { if (el.value) setObj("captions", "style", el.value); else backToUsual("captions", "style"); return; }
    if (act === "lang") { if (el.value) ep.language = el.value; else delete ep.language; ctaForget(ep); return draw(m); }      // (a secret in the old language)
    if (act === "bookend") { if (el.value === "__default") delete ep.home_bookend; else ep.home_bookend = el.value; return; }
    if (act === "cta-on") {
      if (el.checked) { const d = ctaDefault(); ep.cta = { word: ctaWord(ep.title), gift: d.gift, message: d.message }; ctaSecret(ep).catch(() => {}); }
      else delete ep.cta;
      return draw(m);
    }
    if (act === "cta") {
      ep.cta = ep.cta || {};
      const v = el.dataset.k === "word" ? el.value.toUpperCase().replace(/[^A-Z0-9]/g, "").slice(0, 16) : el.value.trim();
      if (el.dataset.k === "word" && !v) { delete ep.cta; return draw(m); }
      ep.cta[el.dataset.k] = v;
      if (el.dataset.k === "message") delete ep.cta.ai;       // your own words from now on
      if (el.dataset.k === "word") el.value = v;
      if (el.dataset.k === "gift") return draw(m);            // the hint and the button go with it
      return;
    }
    if (act === "extra") {               // on-screen extras for this video only (captions.hud_kinds / stickers)
      ep.captions = ep.captions || {};
      if (el.dataset.k === "stickers") ep.captions.stickers = el.checked;
      else if (el.dataset.k === "pickup") ep.rings = el.checked;
      else ep.captions.hud_kinds = { ...usual("captions").hud_kinds, ...(ep.captions.hud_kinds || {}), [el.dataset.k]: el.checked };
      return;
    }
    if (act === "music") { if (el.value === "__default") delete ep.music; else ep.music = el.value; return draw(m); }
    if (act === "ambience") { ep.ambience = el.value; return; }
  });
  box.addEventListener("input", (e) => {
    const el = e.target;
    if (el.dataset.act === "shot" && el.dataset.k === "line") {
      const s = ep.shots[+el.closest(".shot").dataset.i];
      if (el.value) s.line = el.value; else delete s.line;
    }
    if (el.dataset.key && (el.type === "text" || el.type === "range")) setOwn(el);
  });
  if (starting && !ep.title && matchMedia("(hover: hover)").matches) $("#ve-title", m).focus({ preventScroll: true });      // the first thing to do (a phone would open its keyboard)
  same(() => draw(m));                       // (the timeline tidies the prop: opening a video is no change of yours)
  if (root.isConnected) UNSAVED = () => root.isConnected && stateNow() !== saved;
}
