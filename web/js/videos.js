"use strict";
/* Low Poly Studio - Videos page, its dialogs (variation, remix, compare, guests, cover) and the video editor. */

// 🔁 a variation of a video: part 2 (new facts, it knows what part 1 said), or the same idea as another kind
function openVariation(episode, title) {
  const tpls = META.catalog.templates || [];
  openModal({
    title: `🔁 More like “${title}”`,
    body: `<label class="check"><input type="radio" name="vm" value="part2" checked> 📺 <b>Part 2</b> - new facts, a new twist, a nod to this one</label>
      <label class="check"><input type="radio" name="vm" value="kind"> 🔄 <b>The same idea as another kind of video</b></label>
      <label class="modal-field">Kind<select id="vk">${tpls.map((t) => `<option value="${esc(t.id)}">${esc(t.icon + " " + t.name)}</option>`).join("")}</select></label>
      <label class="modal-field">Length<select id="vl"><option value="short">Short</option><option value="medium" selected>Medium</option><option value="long">Long</option></select></label>
      <p class="muted small">It's written, directed and rendered like a video from the Ideas page - follow it at the top right.</p>`,
    buttons: [{ label: "Cancel", value: null }, { label: "🔁 Make it", primary: true, onClick: async (m) => {
      await api("POST", "/api/variation", { episode, mode: $("input[name=vm]:checked", m).value, template: $("#vk", m).value, length: $("#vl", m).value });
      toast("Making it - follow it at the top right ✓");
    } }],
  });
}

// 🎛 a remix: the same script in another set, look or language (up to 3), rendered for ⚖️ Compare
function openRemix(episode, title) {
  const sets = Object.entries(META.catalog.sets || {});
  const looks = Object.keys(META.presets || {});
  const langs = Object.entries(META.catalog.languages || {});
  const row = (n) => `<div class="row" style="gap:6px;align-items:end;margin-bottom:8px"><b style="flex:0 0 18px">${n}</b>
    <label style="flex:2">Set<select data-rs="${n}"><option value="">same</option>${sets.map(([id, s]) => `<option value="${esc(id)}">${esc(s.name || id)}</option>`).join("")}</select></label>
    <label style="flex:1">Look<select data-rl="${n}"><option value="">same</option>${looks.map((l) => `<option>${esc(l)}</option>`).join("")}</select></label>
    <label style="flex:1">Language<select data-rg="${n}"><option value="">same</option>${langs.map(([c, nm]) => `<option value="${esc(c)}">${esc(nm)}</option>`).join("")}</select></label></div>`;
  openModal({
    title: `🎛 Remix “${title}”`, wide: true,
    body: `<p class="muted small">Same script, something different - each row is one more video. Then ⚖️ Compare them side by side and keep the best.</p>${[1, 2, 3].map(row).join("")}`,
    buttons: [{ label: "Cancel", value: null }, { label: "🎛 Make the remixes", primary: true, onClick: async (m) => {
      const variants = [1, 2, 3].map((n) => ({ set: $(`[data-rs="${n}"]`, m).value, look_preset: $(`[data-rl="${n}"]`, m).value, language: $(`[data-rg="${n}"]`, m).value }))
        .filter((v) => v.set || v.look_preset || v.language);
      if (!variants.length) { toast("Change something in at least one row", true); return false; }
      const r = await api("POST", "/api/remix", { episode, variants });
      toast(`${r.jobs.length} remix${r.jobs.length > 1 ? "es" : ""} rendering - ⚖️ Compare when they're done${r.pictures_lost ? `. ${r.pictures_lost} picture${r.pictures_lost === 1 ? "" : "s"} left out: the line changed` : ""}`);
    } }],
  });
}

// ⚖️ the videos of one remix group side by side; ⭐ Keep marks the one you'll post
function openCompare(group, vids) {
  const list = vids.filter((v) => v.remix && v.remix.group === group && !v.previous);
  openModal({
    title: "⚖️ Compare the remixes", wide: true,
    body: `<div class="cmp-grid">${list.map((v) => `<div class="cmp-item"><video src="${esc(v.url)}" ${v.thumb ? `poster="${esc(v.thumb)}"` : ""} controls playsinline preload="none"></video>
      <div class="small"><b>${esc(v.remix.what || "")}</b>${v.remix.picked ? " ⭐" : ""}</div>
      <button class="small-btn" data-keep="${esc(v.episode)}">⭐ Keep this one</button></div>`).join("")}</div>
      <p class="muted small">Still rendering ones appear here when they're done. ⭐ marks the one you'll post (the others stay - delete them on the Videos page if you like).</p>`,
    buttons: [{ label: "Close" }],
    onOpen: (m) => $$("[data-keep]", m).forEach((b) => b.onclick = guard(async () => {
      await api("POST", "/api/remix/pick", { episode: b.dataset.keep });
      toast("Kept ⭐"); pageVideos();
    })),
  });
}

// 🎭 Guests: the people in a rendered video - keep one as a regular (Assets → Actors), same look and voice next time
async function openGuests(episode) {
  const r = await api("POST", "/api/actors/guests", { episode });
  if (!r.guests.length) { toast("Nobody else is in this video - only the main characters"); return; }
  openModal({
    title: "🎭 Keep a guest as a regular", changed: false,
    body: `<p class="muted small">A regular keeps the look, height and voice they had here. Pick them on the Create page (⭐ Regulars) and the script brings them back; edit them in Assets → Actors.</p>
      ${r.guests.map((g, k) => `<div class="row guest-row" style="align-items:flex-end;gap:8px;margin-bottom:8px">
        <label style="flex:1">Name<input type="text" data-gname="${k}" value="${esc(g.name)}"></label>
        <span class="muted small" style="flex:2">${esc(g.looks || "")}</span>
        ${g.kept ? `<span class="pill">⭐ a regular</span>` : `<button data-gkeep="${k}">⭐ Keep</button>`}</div>`).join("")}`,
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

// 🖼 Cover: the video's cover picture (made with every render), downloaded for posting, or picked again
function openCover(key, episode, img, title, imgB = "") {
  const one = (src, ab) => `<div class="cover-ab"><img src="${esc(src)}" alt="Cover ${ab}" class="cover-big">
    <button class="small-btn" data-posted="${ab}">📤 I posted ${ab.toUpperCase()}</button></div>`;
  const draw = (src) => src ? `<div class="cover-pair">${one(src, "a")}${imgB ? one(imgB, "b") : ""}</div>`
    : `<p class="muted">No cover yet - this video was made before covers existed.</p>`;
  openModal({
    title: `🖼 Cover - ${title}`, wide: !!imgB, changed: false,
    body: `<div class="cover-wrap">${draw(img)}</div>
      <p class="muted small">${episode ? "The best frame of the video (the picture model picks it) with the title on top, in the video's look. " : ""}Post it as the Reel's cover.</p>
      <div class="btns" style="align-items:center">
        ${img ? `<a class="btn" id="cv-dl" href="${esc(img.split("?")[0])}" download>⬇ Download</a>` : ""}
        ${episode ? `<button id="cv-again">🔄 Let the AI pick again</button>
        <label class="small" style="display:flex;gap:6px;align-items:center">or use shot <input id="cv-shot" type="number" min="1" style="width:64px"></label>
        <button id="cv-use">Use it</button>` : ""}</div>
      <div id="cv-job" class="inline-job"></div>`,
    buttons: [{ label: "Close" }],
    onOpen: (box) => {
      const run = (shot) => guard(async (e) => {
        const btnEl = e.currentTarget;
        btnEl.disabled = true;
        const job = await api("POST", `/api/videos/${encodeURIComponent(key)}/cover`, { episode, shot });
        watchJob(job, $("#cv-job", box), (j) => {
          btnEl.disabled = false;
          if (j.status !== "done") { toast("Couldn't make the cover - see the log", true); return; }
          toast("New cover ✓");
          if (!box.isConnected) {                 // the popup was closed while it worked: refresh the Videos page
            if (location.hash === "#videos") pageVideos();
            return;
          }
          $(".cover-wrap", box).innerHTML = draw(j.result.cover + "?t=" + Date.now());
          $("#cv-job", box).innerHTML = "";
        });
      });
      if ($("#cv-again", box)) $("#cv-again", box).onclick = run(0);
      const posted = () => $$("[data-posted]", box).forEach((b) => b.onclick = guard(async () => {     // A/B: which one went up
        await api("PUT", `/api/stats/${encodeURIComponent(key)}`, { posted_cover: b.dataset.posted });
        $$("[data-posted]", box).forEach((x) => x.classList.toggle("primary", x === b));
        toast(`Cover ${b.dataset.posted.toUpperCase()} noted - 📊 Stats compares them`);
      }));
      posted();
      api("GET", "/api/stats").then((s) => { const c = s.covers[key]; if (c) $(`[data-posted="${c}"]`, box)?.classList.add("primary"); }).catch(() => {});
      if ($("#cv-use", box)) $("#cv-use", box).onclick = (e) => {
        const n = Number($("#cv-shot", box).value);
        if (!n) { toast("Type a shot number (🎞 Shots shows them in order)", true); return; }
        run(n)(e);
      };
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
  toast(j.gone || rec?.maybe
    ? `No clear answer from ${name}: the video may already be there. Look before you post it again.` : `Posting to ${name} failed - see the log`, true);
}
const postWatch = (video, ...how) => [(j) => postEnded(j, video, ...how), () => postEnded({ gone: true }, video, ...how)];      // watchJob's onDone, onGone

const TT_WHO = { PUBLIC_TO_EVERYONE: "Everyone", FOLLOWER_OF_CREATOR: "Followers", MUTUAL_FOLLOW_FRIENDS: "Friends", SELF_ONLY: "Only me" };

// Videos page filters: where a video has gone (Postiz, Zipline) and what the check after the render said
const byClaude = (v) => v.name.startsWith("claude_") && !v.episode;      // made outside the studio (its files are named so); an episode is the studio's own
const VID_ON = { instagram: ["📸", "Instagram"], facebook: ["📘", "Facebook"], youtube: ["⏯", "YouTube"], tiktok: ["🎵", "TikTok"] };
const vidMaybe = (v) => Object.keys(VID_ON).filter((p) => v[p]?.maybe);
const vidSure = (v) => Object.keys(VID_ON).filter((p) => isOn(v[p]) && (p !== "tiktok" || v.tiktok.direct));      // (a TikTok draft isn't posted yet)
const vidIssues = (v) => (v.check || []).filter((i) => i.kind !== "pace");
const VID_FILTERS = [
  ["all", "All", () => true],
  ["unsent", "Not posted", (v) => ![v.postiz, v.instagram, v.facebook, v.youtube, v.tiktok].some(Boolean)],
  ["posted", "Posted", (v) => vidSure(v).length > 0 || Object.values(v.postiz || {}).includes("PUBLISHED")],
  ["look", "Needs a look", (v) => !!(v.failed?.length || vidMaybe(v).length || vidIssues(v).length)],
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
  for (const f of v.failed || []) out.push(`<button class="vid-say warn" data-vfail="${esc(f.id)}" data-key="${key}">⚠ ${f.status === "missed" ? `Missed its time for ${VID_ON[f.platform]?.[1] || esc(f.platform)}` : `Didn't post to ${VID_ON[f.platform]?.[1] || esc(f.platform)}`}</button>`);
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
  const facts = [["Made", esc(vidTime(v.updated))], ["Size", fmtBytes(v.size)], ["From", esc(from.join(". "))],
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
  $$("[data-check]", root).forEach((b) => b.onclick = () => {
    const v = VID_ALL.find((x) => x.key === b.dataset.check);
    openModal({
      title: `⚠️ ${v.title || v.name}`,
      body: `<p class="muted small">Checked automatically after the render - the things someone reviewing the video would look for. Shot numbers are in the order 🎞 Shots shows them.</p>
        <div class="check-list">${v.check.map((i) => `<div class="check-item ${i.level}">
          <div>${i.level === "warn" ? "⚠️" : "ℹ️"} ${esc(i.what)}${i.shots.length ? ` <span class="muted small">(shot${i.shots.length > 1 ? "s" : ""} ${esc(i.shots.join(", "))})</span>` : ""}</div>
          ${i.fix ? `<div class="muted small">→ ${esc(i.fix)}</div>` : ""}</div>`).join("")}</div>`,
      buttons: [...(v.sheet ? [{ label: "🎞 Show the shots", left: true, onClick: (m) => {
        if (!$(".sheet-strip", m)) $(".modal-body", m).insertAdjacentHTML("beforeend", `<div class="sheet-strip" style="overflow-x:auto;margin-top:8px;border-radius:8px;background:#000">
          <img src="${esc(v.sheet)}?v=${Date.now()}" alt="" style="height:220px;max-width:none;display:block;image-rendering:pixelated"></div>`);
        return false;
      } }] : []), { label: "Close" }],
    });
  });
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
  $$("[data-sheet]", root).forEach((b) => b.onclick = () => openModal({ title: "🎞 Shots", wide: true,
    body: `<div class="sheet-strip" style="overflow-x:auto;border-radius:8px;background:#000">
      <img src="${esc(b.dataset.sheet)}?v=${Date.now()}" alt="One frame from every shot" style="height:300px;max-width:none;display:block;image-rendering:pixelated"></div>`,
    buttons: [{ label: "Close", primary: true }] }));
  $$("[data-zip]", root).forEach((b) => b.onclick = guard(async (e) => busy(e.currentTarget, "🔗 Uploading…", async () => {
    const r = await api("POST", "/api/zipline/link", { video: b.dataset.zip });
    if (!r.ok) throw new Error(r.error);
    try { await copyText(r.url); toast("Link copied ✓"); }
    catch { await uiPrompt("Your link", { label: "Copy it from here", value: r.url, ok: "Done" }); }
  })));
  $$("[data-post]", root).forEach((b) => b.onclick = guard(async (e) => {
    const video = b.dataset.post, v = VID_ALL.find((x) => x.key === video) || {}, prev = !!v.previous;
    const names = { instagram: "📸 Instagram", facebook: "📘 Facebook", youtube: "▶ YouTube", tiktok: "🎵 TikTok" };
    const own = { instagram: "igpost", facebook: "fbpost", youtube: "ytpost", tiktok: "ttpost" };
    const [r, slot] = prev ? [{ plan: {} }, {}] : await busy(e.currentTarget, "📤 Checking…", () => Promise.all([
      api("GET", `/api/schedule/postall?all=1&video=${encodeURIComponent(video)}`),
      api("GET", "/api/schedule/slot?platform=instagram").catch(() => ({}))]));
    const plan = r.plan || {};
    const rows = Object.keys(plan).map((p) => {
      const x = plan[p];
      return `<div class="post-row ${x.go ? "" : "off"}">
        <label class="check"><input type="checkbox" data-pp="${p}" ${x.go && p !== "tiktok" ? "checked" : ""} ${x.go ? "" : "disabled"}> ${names[p] || esc(p)}</label>
        <span class="muted small">${x.go ? (x.item ? "waiting on the calendar - moves to this time" : p === "tiktok" ? "a draft in your TikTok inbox" : "ready") : esc(x.why)}</span>
        ${x.go || /^(already|maybe|a direct) post/.test(x.why) ? `<button data-${own[p]}="${esc(video)}" title="Write the caption yourself and see every option">✏️ Caption &amp; options</button>` : ""}</div>`;
    }).join("");
    const extra = [META.settings.postiz?.url ? `<button data-pz="${esc(video)}">📤 Postiz drafts</button>` : "",
      META.settings.zipline?.url ? `<button data-zip="${esc(video)}">🔗 Copy a Zipline link</button>` : ""].join("");
    let trial = false, chosen = [];
    const pick = (m) => {
      chosen = $$("[data-pp]:checked", m).map((x) => x.dataset.pp);
      if (!chosen.length) { toast("Tick at least one place to post"); return false; }
      return true;
    };
    const when = await openModal({ title: `📤 Post “${(v.title || v.name || video).slice(0, 40)}”`,
      body: prev ? `<p class="muted">This is an earlier version - it can only go to Postiz as a draft.</p>${extra ? `<div class="btns">${extra}</div>` : ""}`
        : `<p class="muted small" style="margin-top:0">Tick where it goes. Captions are written by the AI with your posting defaults (Settings) - ✏️ to write your own first.${v.nokw ? " Instagram gets the video with the comment keyword, the others the copy without it." : ""}</p>
        <div class="post-rows">${rows}</div>
        ${plan.instagram?.go && !plan.instagram.item ? `<label class="check"><input type="checkbox" data-patrial> 🧪 Instagram as a trial reel</label>` : ""}
        <label class="muted small">When (for 📅 Schedule - every ticked place at the same time)</label>
        <input type="datetime-local" data-pawhen value="${slot.at ? calLocal(slot.at) : ""}">
        ${extra ? `<div class="btns" style="margin-top:10px">${extra}</div>` : ""}`,
      onOpen: (m, close) => {
        bindVideoActs(m);
        const t = $("[data-patrial]", m);
        if (t) t.onchange = () => { trial = t.checked; };
        m.addEventListener("click", (ev) => { if (ev.target.closest("[data-igpost],[data-fbpost],[data-ytpost],[data-ttpost],[data-pz],[data-zip]")) setTimeout(() => close(null), 0); });
      },
      buttons: prev ? [{ label: "Close", primary: true, value: null }] : [{ label: "Cancel", value: null },
        { label: "📅 Schedule", onClick: (m) => {
          if (!pick(m)) return false;
          const val = $("[data-pawhen]", m).value;
          if (!val) { toast("Pick a day and time first"); return false; }
          const at = new Date(val).getTime() / 1000;
          if (at < Date.now() / 1000) { toast("That time has already passed"); return false; }
          return at;
        } },
        { label: "📤 Post now", primary: true, onClick: (m) => (pick(m) ? "now" : false) }] });
    if (!when) return;
    const where = chosen.map((p) => names[p]).join(", ");
    if (when === "now" && !await uiConfirm(`Post it now to ${where}? It goes live straight away${chosen.includes("tiktok") ? " (TikTok: a draft in your inbox)" : ""}.`, { ok: "📤 Post now" })) return;
    const p = await api("POST", "/api/schedule/postall", { video, at: when === "now" ? null : when, trial, platforms: chosen });
    if (!p.ok) throw new Error(p.error || "couldn't post");
    toast(when === "now"
      ? `📤 Posting to ${where} - the jobs start once the captions are written (see the job panel / 📅 Calendar)`
      : `📅 Scheduled for ${new Date(when * 1000).toLocaleString()} - see 📅 Calendar`);
  }));
  $$("[data-more]", root).forEach((b) => b.onclick = () => {
    const v = VID_ALL.find((x) => x.key === b.dataset.more);
    if (!v) return;
    const t = esc(v.title || v.name);
    openModal({ title: v.title || v.name,
      body: `<div class="more-grid">
        <a class="btn" href="${esc(v.url)}" download>⬇ Download</a>
        ${v.sheet ? `<button data-sheet="${esc(v.sheet)}" title="One frame from every shot">🎞 Shots</button>` : ""}
        ${!v.previous && (v.cover || v.episode) ? `<button data-cover="${esc(v.key)}" data-ep="${esc(v.episode || "")}" data-img="${esc(v.cover || "")}" data-imgb="${esc(v.cover_b || "")}" data-title="${t}" title="The cover pictures for posting (A and B)">🖼 Cover</button>` : ""}
        ${!v.previous && v.episode ? `<button data-guests="${esc(v.episode)}" title="Keep someone from this video as a regular">🎭 Guests</button>` : ""}
        ${!v.previous && v.episode ? `<button data-vary="${esc(v.episode)}" data-title="${t}" title="A part 2, or the same idea as another kind of video">🔁 Variation</button>` : ""}
        ${!v.previous && v.episode ? `<button data-remix="${esc(v.episode)}" data-title="${t}" title="The same script in another set, look or language">🎛 Remix</button>` : ""}
        ${v.remix ? `<button data-compare="${esc(v.remix.group)}" title="See the remixes side by side and pick one">⚖️ Compare</button>` : ""}
        ${!v.previous && v.method !== null && v.method !== undefined ? `<button data-mgood="${esc(v.episode)}" data-ok="${v.method ? "" : "1"}" title="Three good method videos and auto-make may use the method">${v.method ? "✅ Good method video (take it back)" : "✅ Good method video"}</button>` : ""}
        <button data-rename="${esc(v.key)}" data-title="${t}">✏️ Rename</button>
        <button data-delete="${esc(v.key)}" data-title="${t}" class="danger">🗑 Delete</button></div>${vidAbout(v)}`,
      buttons: [{ label: "Close", primary: true }],
      onOpen: (m, close) => {
        bindVideoActs(m);
        m.addEventListener("click", (ev) => { if (ev.target.closest(".more-grid button, .more-grid a")) setTimeout(() => close(null), 0); });
      } });
  });
  $$("[data-igpost]", root).forEach((b) => b.onclick = guard(async (e) => busy(e.currentTarget, "✍ Getting ready…", async () => {
    const video = b.dataset.igpost, box = vidBox(video, "📸 Instagram");
    const r = await api("POST", "/api/instagram/prepare", { video });
    const d = r.defaults || {};
    const warn = [];
    if (!r.ready) warn.push('Add your Instagram token and account id first: <a href="#settings" data-goset="instagram" data-gokey="instagram.user_id">Settings → Posting → 📸 Instagram</a>.');
    if (r.needs_zipline) warn.push("Instagram fetches the video from a public link - set up Zipline in Settings → Posting → 🔗 Zipline first.");
    for (const p of r.problems || []) warn.push(`Instagram won't take it as a Reel: ${esc(p)}.`);
    const prev = r.posted;
    box.innerHTML = `<div class="panel" style="margin-top:8px"><h4 style="margin:0 0 6px">📸 Post to Instagram <span class="muted small">— ${r.seconds ? r.seconds + " s · " : ""}edit anything, then post</span></h4>
      ${warn.map((w) => `<p class="small err" style="margin:0 0 6px">⚠ ${w}</p>`).join("")}
      ${postedBefore(prev, "Instagram", prev && `Already posted ${esc(new Date(prev.at * 1000).toLocaleString())}${prev.permalink ? ` - <a href="${esc(prev.permalink)}" target="_blank" rel="noopener">open it</a>` : ""}. Posting again makes a second post.`)}
      ${r.caption_error ? `<p class="muted small">The AI caption didn't work (${esc(r.caption_error)}) - write your own.</p>` : ""}
      <div class="pz-cap"><b>Caption</b><textarea rows="5" data-igcap maxlength="2200">${esc(r.caption || "")}</textarea>
        <label class="muted small">💬 First comment (empty = none)</label><input type="text" data-igcom value="${esc(d.first_comment ? (r.comment || "") : "")}" maxlength="300"></div>
      <div class="pz-cap"><label class="check"><input type="checkbox" data-igtrial ${d.trial ? "checked" : ""}> 🧪 Trial reel - shown to people who don't follow you first</label>
        <label class="small" data-iggrad ${d.trial ? "" : "hidden"}>When it does well <select data-iggradv>
          <option value="SS_PERFORMANCE" ${d.graduation !== "MANUAL" ? "selected" : ""}>Instagram shares it with my followers by itself</option>
          <option value="MANUAL" ${d.graduation === "MANUAL" ? "selected" : ""}>I'll share it myself in the Instagram app</option></select></label>
        <label class="check"><input type="checkbox" data-igfeed ${d.share_to_feed ? "checked" : ""}> Also show it on my profile grid</label>
        <label class="small">Cover <select data-igcover>${[["a", "Cover A (with the title)"], ["b", "Cover B"], ["frame", "Just its frame"], ["off", "The first frame"]].map(([k, l]) => `<option value="${k}" ${d.cover === k ? "selected" : ""}>${l}</option>`).join("")}</select></label>
        <label class="small">🎵 Song <select data-igmusic>${igSongOptions(r.songs, d.music)}</select>${(r.songs || []).length ? "" : ' <span class="muted">add some in Settings → Posting → 📸 Instagram</span>'}</label></div>
      <div class="pz-cap"><b>📅 When</b> <input type="datetime-local" data-igwhen style="max-width:240px"> <span class="muted small" data-igwhy>finding the next free time slot…</span></div>
      <div class="btns"><button class="primary" data-igsched ${r.ready && !r.needs_zipline && !(r.problems || []).length ? "" : "disabled"}>📅 Schedule</button><button data-iggo ${r.ready && !r.needs_zipline && !(r.problems || []).length ? "" : "disabled"}>📸 Post now</button><button data-igx>Cancel</button></div><div class="inline-job" data-igjob></div>
      <p class="muted small" style="margin:4px 0 0">📅 Schedule puts it on the <a href="#calendar">post calendar</a> - the studio posts it at that time (it has to be running then). 📸 Post now publishes straight away. Instagram allows 50 posts a day from apps; trial reels can be shared with your followers later in the Instagram app.</p></div>`;
    api("GET", "/api/schedule/slot?platform=instagram").then((s) => {
      if (!box.isConnected) return;
      $("[data-igwhen]", box).value = calLocal(s.at);
      $("[data-igwhy]", box).textContent = "the next free time slot (Settings → Posting → 📅 Times & hashtags)";
    }).catch(() => { $("[data-igwhy]", box).textContent = ""; });
    const igSpec = () => ({ caption: $("[data-igcap]", box).value, comment: $("[data-igcom]", box).value.trim(), trial: $("[data-igtrial]", box).checked,
      graduation: $("[data-iggradv]", box).value, share_to_feed: $("[data-igfeed]", box).checked, cover: $("[data-igcover]", box).value, music: $("[data-igmusic]", box).value });
    $("[data-igsched]", box).onclick = guard(async () => {
      const v = $("[data-igwhen]", box).value;
      if (!v) throw new Error("Pick a day and time first");
      const at = new Date(v).getTime() / 1000;
      const r2 = await api("POST", "/api/schedule", { video, platform: "instagram", at, spec: igSpec() });
      toast(`📅 Scheduled for ${new Date(r2.item.at * 1000).toLocaleString()}`);
      box.innerHTML = "";
      api("GET", "/api/videos").then((vv) => { VID_ALL = vv; drawVideos(); });
    });
    $("[data-igx]", box).onclick = () => { box.innerHTML = ""; };
    $("[data-igtrial]", box).onchange = (ev) => { $("[data-iggrad]", box).hidden = !ev.target.checked; };
    $("[data-iggo]", box).onclick = guard(async () => {
      const trial = $("[data-igtrial]", box).checked;
      if (!await uiConfirm(`Post this to Instagram now as a ${trial ? "trial reel" : "Reel"}? It goes live straight away.`, { title: "Post to Instagram", ok: "📸 Post now" })) return;
      const job = await api("POST", "/api/instagram/post", { video, ...igSpec() });
      $("[data-iggo]", box).disabled = true;
      watchJob(job, $("[data-igjob]", box), ...postWatch(video, "instagram", "Instagram", "Posted to Instagram ✓"));
    });
  })));
  $$("[data-fbpost]", root).forEach((b) => b.onclick = guard(async (e) => busy(e.currentTarget, "✍ Getting ready…", async () => {
    const video = b.dataset.fbpost, box = vidBox(video, "📘 Facebook");
    const r = await api("POST", "/api/facebook/prepare", { video });
    const d = r.defaults || {};
    const prev = r.posted;
    box.innerHTML = `<div class="panel" style="margin-top:8px"><h4 style="margin:0 0 6px">📘 Post to Facebook${r.page ? ` <span class="muted small">— ${esc(r.page)}</span>` : ""} <span class="muted small">— ${r.seconds ? r.seconds + " s · " : ""}edit anything, then post</span></h4>
      <div data-fbwarn></div>
      ${postedBefore(prev, "Facebook", prev && `Already posted ${esc(new Date(prev.at * 1000).toLocaleString())}${prev.permalink ? ` - <a href="${esc(prev.permalink)}" target="_blank" rel="noopener">open it</a>` : ""}. Posting again makes a second post.`)}
      ${r.caption_error ? `<p class="muted small">The AI text didn't work (${esc(r.caption_error)}) - write your own.</p>` : ""}
      <div class="pz-cap"><label class="small">Post it as <select data-fbas><option value="video" ${d.as !== "reel" ? "selected" : ""}>A video post (what Postiz did)</option><option value="reel" ${d.as === "reel" ? "selected" : ""}>A Reel</option></select></label>
        <b>Title</b><input type="text" data-fbtitle value="${esc(r.title || "")}" maxlength="255">
        <b>Text</b><textarea rows="5" data-fbcap maxlength="5000">${esc(r.caption || "")}</textarea>
        <label class="muted small">💬 First comment (empty = none)</label><input type="text" data-fbcom value="${esc(d.first_comment ? (r.comment || "") : "")}" maxlength="300">
        <label class="small">Cover <select data-fbcover>${[["a", "Cover A (with the title)"], ["b", "Cover B"], ["frame", "Just its frame"], ["off", "Facebook picks a frame"]].map(([k, l]) => `<option value="${k}" ${d.cover === k ? "selected" : ""}>${l}</option>`).join("")}</select></label></div>
      <div class="pz-cap"><b>📅 When</b> <input type="datetime-local" data-fbwhen style="max-width:240px"> <span class="muted small" data-fbwhy>finding the next free time slot…</span></div>
      <div class="btns"><button class="primary" data-fbsched>📅 Schedule</button><button data-fbgo>📘 Post now</button><button data-fbx>Cancel</button></div><div class="inline-job" data-fbjob></div>
      <p class="muted small" style="margin:4px 0 0">📅 Schedule puts it on the <a href="#calendar">post calendar</a> - the studio posts it at that time (it has to be running then). 📘 Post now publishes straight away.</p></div>`;
    const warnBox = $("[data-fbwarn]", box);
    const check = () => {
      const kind = $("[data-fbas]", box).value, warn = [];
      if (!r.ready) warn.push('Facebook needs your Facebook-login token (EAA...) with the Page permissions: <a href="#settings" data-goset="facebook">Settings → Posting → 📘 Facebook</a>.');
      for (const p of (r.problems || {})[kind] || []) warn.push(`Facebook won't take it as ${kind === "reel" ? "a Reel" : "a video post"}: ${esc(p)}.`);
      warnBox.innerHTML = warn.map((w) => `<p class="small err" style="margin:0 0 6px">⚠ ${w}</p>`).join("");
      const ok = !warn.length;
      $("[data-fbsched]", box).disabled = !ok; $("[data-fbgo]", box).disabled = !ok;
    };
    $("[data-fbas]", box).onchange = check;
    check();
    api("GET", "/api/schedule/slot?platform=facebook").then((s) => {
      if (!box.isConnected) return;
      $("[data-fbwhen]", box).value = calLocal(s.at);
      $("[data-fbwhy]", box).textContent = "the next free time slot (Settings → Posting → 📅 Times & hashtags)";
    }).catch(() => { $("[data-fbwhy]", box).textContent = ""; });
    const fbSpec = () => ({ as: $("[data-fbas]", box).value, title: $("[data-fbtitle]", box).value, caption: $("[data-fbcap]", box).value,
      comment: $("[data-fbcom]", box).value.trim(), cover: $("[data-fbcover]", box).value });
    $("[data-fbx]", box).onclick = () => { box.innerHTML = ""; };
    $("[data-fbsched]", box).onclick = guard(async () => {
      const v = $("[data-fbwhen]", box).value;
      if (!v) throw new Error("Pick a day and time first");
      const r2 = await api("POST", "/api/schedule", { video, platform: "facebook", at: new Date(v).getTime() / 1000, spec: fbSpec() });
      toast(`📅 Scheduled for ${new Date(r2.item.at * 1000).toLocaleString()}`);
      box.innerHTML = "";
      api("GET", "/api/videos").then((vv) => { VID_ALL = vv; drawVideos(); });
    });
    $("[data-fbgo]", box).onclick = guard(async () => {
      const reel = $("[data-fbas]", box).value === "reel";
      if (!await uiConfirm(`Post this to your Facebook Page now as ${reel ? "a Reel" : "a video"}? It goes live straight away.`, { title: "Post to Facebook", ok: "📘 Post now" })) return;
      const job = await api("POST", "/api/facebook/post", { video, ...fbSpec() });
      $("[data-fbgo]", box).disabled = true;
      watchJob(job, $("[data-fbjob]", box), ...postWatch(video, "facebook", "Facebook", "Posted to Facebook ✓"));
    });
  })));
  $$("[data-ytpost]", root).forEach((b) => b.onclick = guard(async (e) => busy(e.currentTarget, "✍ Getting ready…", async () => {
    const video = b.dataset.ytpost, box = vidBox(video, "▶ YouTube");
    const r = await api("POST", "/api/youtube/prepare", { video });
    const d = r.defaults || {}, q = r.quota || {};
    const warn = [];
    if (!r.ready) warn.push('Connect YouTube first: <a href="#settings" data-goset="youtube" data-gokey="youtube.client_id">Settings → Posting → ▶ YouTube → 🔑 Connect YouTube</a>.');
    for (const p of r.problems || []) warn.push(`YouTube won't take it: ${esc(p)}.`);
    const prev = r.posted;
    box.innerHTML = `<div class="panel" style="margin-top:8px"><h4 style="margin:0 0 6px">▶ Upload to YouTube${r.channel ? ` <span class="muted small">— ${esc(r.channel)}</span>` : ""} <span class="muted small">— ${r.seconds ? r.seconds + " s · " : ""}edit anything, then upload</span></h4>
      ${warn.map((w) => `<p class="small err" style="margin:0 0 6px">⚠ ${w}</p>`).join("")}
      ${(r.notes || []).map((n) => `<p class="small muted" style="margin:0 0 6px">ℹ ${esc(n)}.</p>`).join("")}
      ${r.ready && q.left_uploads <= 1 ? `<p class="small err" style="margin:0 0 6px">⚠ ${q.left_uploads ? "This is today's last upload" : "Today's uploads are used up"} (YouTube allows about 6 a day from apps; it starts again at midnight Pacific time). Scheduled ones wait for a day with room.</p>` : ""}
      ${postedBefore(prev, "YouTube", prev && `Already uploaded ${esc(new Date(prev.at * 1000).toLocaleString())}${prev.url ? ` - <a href="${esc(prev.url)}" target="_blank" rel="noopener">open it</a>` : ""}. Uploading again makes a second video.`)}
      ${r.caption_error ? `<p class="muted small">The AI text didn't work (${esc(r.caption_error)}) - write your own.</p>` : ""}
      <div class="pz-cap"><b>Title</b><input type="text" data-yttitle value="${esc(r.title || "")}" maxlength="100">
        <b>Description</b><textarea rows="5" data-ytcap maxlength="5000">${esc(r.caption || "")}</textarea>
        <label class="muted small">Tags (commas)</label><input type="text" data-yttags value="${esc((r.tags || []).join(", "))}">
        <label class="muted small">💬 First comment (empty = none)</label><input type="text" data-ytcom value="${esc(d.first_comment ? (r.comment || "") : "")}" maxlength="300"></div>
      ${r.discord_ready ? `<div class="pz-cap"><label class="check" title="After the upload - now, or when the calendar uploads it"><input type="checkbox" data-ytdc ${r.discord_on ? "checked" : ""}> 💬 Post the link on Discord</label>
        <textarea rows="2" data-ytdctext maxlength="1800" placeholder="The message - the YouTube link goes under it">${esc(r.discord || "New video: **{title}**")}</textarea></div>`
      : `<p class="muted small" style="margin:0 0 6px">💬 To post the link on Discord too, add a channel's webhook in <a href="#settings" data-goset="youtube" data-gokey="youtube.discord_webhook">Settings → Posting → ▶ YouTube</a>.</p>`}
      <div class="pz-cap"><label class="small">Who can see it <select data-ytpriv>${[["public", "Public"], ["unlisted", "Unlisted (only with the link)"], ["private", "Private (only me)"]].map(([k, l]) => `<option value="${k}" ${d.privacy === k ? "selected" : ""}>${l}</option>`).join("")}</select></label>
        <label class="check"><input type="checkbox" data-ytkids ${d.made_for_kids ? "checked" : ""}> Made for kids (YouTube's rule: turns comments off)</label>
        <label class="small">Category <select data-ytcat>${Object.entries(r.categories || {}).map(([k, l]) => `<option value="${k}" ${d.category === k ? "selected" : ""}>${esc(l)}</option>`).join("")}</select></label>
        <label class="small">Cover <select data-ytcover>${[["a", "Cover A (with the title)"], ["b", "Cover B"], ["off", "YouTube picks a frame"]].map(([k, l]) => `<option value="${k}" ${d.cover === k ? "selected" : ""}>${l}</option>`).join("")}</select></label></div>
      <div class="pz-cap"><b>📅 When</b> <input type="datetime-local" data-ytwhen style="max-width:240px"> <span class="muted small" data-ytwhy>finding the next free time slot…</span></div>
      <div class="btns"><button class="primary" data-ytsched ${r.ready && !(r.problems || []).length ? "" : "disabled"}>📅 Schedule</button><button data-ytgo ${r.ready && !(r.problems || []).length && q.left_uploads ? "" : "disabled"}>▶ Upload now</button><button data-ytx>Cancel</button></div><div class="inline-job" data-ytjob></div>
      <p class="muted small" style="margin:4px 0 0">📅 Schedule puts it on the <a href="#calendar">post calendar</a> - the studio uploads it at that time (it has to be running then). A vertical video up to 3 minutes becomes a Short by itself. Custom covers need a verified channel (youtube.com/verify).</p></div>`;
    api("GET", "/api/schedule/slot?platform=youtube").then((s) => {
      if (!box.isConnected) return;
      $("[data-ytwhen]", box).value = calLocal(s.at);
      $("[data-ytwhy]", box).textContent = "the next free time slot (Settings → Posting → 📅 Times & hashtags)";
    }).catch(() => { $("[data-ytwhy]", box).textContent = ""; });
    const ytSpec = () => ({ title: $("[data-yttitle]", box).value, caption: $("[data-ytcap]", box).value,
      tags: $("[data-yttags]", box).value.split(",").map((t) => t.trim()).filter(Boolean), comment: $("[data-ytcom]", box).value.trim(),
      privacy: $("[data-ytpriv]", box).value, made_for_kids: $("[data-ytkids]", box).checked, category: $("[data-ytcat]", box).value,
      cover: $("[data-ytcover]", box).value,
      discord: $("[data-ytdc]", box) && $("[data-ytdc]", box).checked ? ($("[data-ytdctext]", box).value.trim() || "New video: **{title}**") : "" });
    $("[data-ytx]", box).onclick = () => { box.innerHTML = ""; };
    $("[data-ytsched]", box).onclick = guard(async () => {
      const v = $("[data-ytwhen]", box).value;
      if (!v) throw new Error("Pick a day and time first");
      const r2 = await api("POST", "/api/schedule", { video, platform: "youtube", at: new Date(v).getTime() / 1000, spec: ytSpec() });
      toast(`📅 Scheduled for ${new Date(r2.item.at * 1000).toLocaleString()}`);
      box.innerHTML = "";
      api("GET", "/api/videos").then((vv) => { VID_ALL = vv; drawVideos(); });
    });
    $("[data-ytgo]", box).onclick = guard(async () => {
      const priv = $("[data-ytpriv]", box).value;
      if (!await uiConfirm(`Upload this to YouTube now (${priv})?${priv === "public" ? " It goes live straight away." : ""}`, { title: "Upload to YouTube", ok: "▶ Upload now" })) return;
      const job = await api("POST", "/api/youtube/post", { video, ...ytSpec() });
      $("[data-ytgo]", box).disabled = true;
      watchJob(job, $("[data-ytjob]", box), ...postWatch(video, "youtube", "YouTube", "Uploaded to YouTube ✓"));
    });
  })));
  $$("[data-ttpost]", root).forEach((b) => b.onclick = guard(async (e) => busy(e.currentTarget, "✍ Getting ready…", async () => {
    const video = b.dataset.ttpost, box = vidBox(video, "🎵 TikTok");
    const r = await api("POST", "/api/tiktok/prepare", { video });
    const warn = [];
    if (!r.ready) warn.push('Connect TikTok first: <a href="#settings" data-goset="tiktok" data-gokey="tiktok.client_key">Settings → Posting → 🎵 TikTok → 🔑 Connect TikTok</a>.');
    for (const p of r.problems || []) warn.push(`TikTok won't take it: ${esc(p)}.`);
    const prev = r.posted;
    box.innerHTML = `<div class="panel" style="margin-top:8px">${r.direct ? `<div class="tt-how" role="radiogroup" aria-label="How to send it">
        <label class="check"><input type="radio" name="tthow" value="draft" checked> Draft in my TikTok inbox</label>
        <label class="check"><input type="radio" name="tthow" value="direct"> Post directly</label></div>` : ""}
      <div data-ttdirect hidden></div><div data-ttdraft><h4 style="margin:0 0 6px">🎵 Send to TikTok as a draft${r.account ? ` <span class="muted small">— ${esc(r.account)}</span>` : ""}${r.seconds ? ` <span class="muted small">— ${r.seconds} s</span>` : ""}</h4>
      ${warn.map((w) => `<p class="small err" style="margin:0 0 6px">⚠ ${w}</p>`).join("")}
      ${r.ready && r.today >= r.pending_max ? `<p class="small err" style="margin:0 0 6px">⚠ ${r.today} drafts sent in the last 24 hours. TikTok lets ${r.pending_max} wait in your inbox - post or delete some in the app first.</p>` : ""}
      ${postedBefore(prev, "TikTok", prev && `Already ${prev.direct ? "posted" : "sent"} ${esc(new Date(prev.at * 1000).toLocaleString())}. ${prev.direct ? "Sending it now makes a draft of the same video." : "Sending again makes a second draft."}`)}
      <p class="small muted" style="margin:0 0 6px">The video lands in your TikTok inbox (a notification in the app). There you add the caption, pick a sound and post it - TikTok doesn't let apps fill in a draft's caption, so copy it from here.</p>
      ${r.caption_error ? `<p class="muted small">The AI text didn't work (${esc(r.caption_error)}) - write your own.</p>` : ""}
      <div class="pz-cap"><b>Caption to paste in TikTok</b><textarea rows="4" data-ttcap maxlength="2200">${esc(r.caption || "")}</textarea>
        <div class="btns" style="margin:4px 0 0"><button type="button" class="small" data-ttcopy>📋 Copy the caption</button></div></div>
      <div class="pz-cap"><b>📅 When</b> <input type="datetime-local" data-ttwhen style="max-width:240px"> <span class="muted small" data-ttwhy>finding the next free time slot…</span></div>
      <div class="btns"><button class="primary" data-ttgo ${r.ready && !(r.problems || []).length ? "" : "disabled"}>🎵 Send now</button><button data-ttsched ${r.ready && !(r.problems || []).length ? "" : "disabled"}>📅 Schedule</button><button data-ttx>Cancel</button></div><div class="inline-job" data-ttjob></div>
      <p class="muted small" style="margin:4px 0 0">📅 Schedule sends it to your inbox at that time (the studio has to be running then); the caption stays on the <a href="#calendar">calendar</a> to copy.</p></div></div>`;
    $$('[name="tthow"]', box).forEach((x) => x.onchange = guard(async () => {
      const direct = x.value === "direct";
      $("[data-ttdraft]", box).hidden = direct; $("[data-ttdirect]", box).hidden = !direct;
      if (direct) await ttDirect($("[data-ttdirect]", box), box, video, r);
    }));
    $("[data-ttcopy]", box).onclick = guard(async () => { await copyText($("[data-ttcap]", box).value); toast("Caption copied ✓"); });
    api("GET", "/api/schedule/slot?platform=tiktok").then((s) => {
      if (!box.isConnected) return;
      $("[data-ttwhen]", box).value = calLocal(s.at);
      $("[data-ttwhy]", box).textContent = "the next free time slot (Settings → Posting → 📅 Times & hashtags)";
    }).catch(() => { $("[data-ttwhy]", box).textContent = ""; });
    $("[data-ttx]", box).onclick = () => { box.innerHTML = ""; };
    $("[data-ttsched]", box).onclick = guard(async () => {
      const v = $("[data-ttwhen]", box).value;
      if (!v) throw new Error("Pick a day and time first");
      const r2 = await api("POST", "/api/schedule", { video, platform: "tiktok", at: new Date(v).getTime() / 1000, spec: { caption: $("[data-ttcap]", box).value } });
      toast(`📅 Scheduled for ${new Date(r2.item.at * 1000).toLocaleString()}`);
      box.innerHTML = "";
      api("GET", "/api/videos").then((vv) => { VID_ALL = vv; drawVideos(); });
    });
    $("[data-ttgo]", box).onclick = guard(async () => {
      const job = await api("POST", "/api/tiktok/post", { video, caption: $("[data-ttcap]", box).value });
      $("[data-ttgo]", box).disabled = true;
      watchJob(job, $("[data-ttjob]", box), ...postWatch(video, "tiktok", "TikTok", "In your TikTok inbox ✓ - open TikTok to post it"));
    });
  })));
  $$("[data-pz]", root).forEach((b) => b.onclick = guard(async (e) => busy(e.currentTarget, "✍ Writing captions…", async () => {
    const video = b.dataset.pz, box = vidBox(video, "📤 Postiz drafts");
    const r = await api("POST", "/api/postiz/captions", { video });
    if (!r.ok) throw new Error(r.error);
    const caps = r.captions;
    const fbHere = !!META.settings.facebook?.page_id;     // a Page picked in Settings → Posting → 📘 Facebook: the 📘 button posts it
    const ytHere = !!META.settings.youtube?.connected_as;
    const ttHere = !!META.settings.tiktok?.connected_as;  // TikTok connected in Settings → Posting → 🎵 TikTok: the 🎵 button sends the draft  // YouTube connected in Settings → Posting → ▶ YouTube: the ▶ button uploads it
    for (const [id, c] of Object.entries(caps)) if (c.platform === "instagram" || (fbHere && c.platform === "facebook") || (ytHere && c.platform === "youtube") || (ttHere && c.platform === "tiktok")) delete caps[id];   // the studio posts these itself
    if (!Object.keys(caps).length) throw new Error(`No channels ticked besides the ones the studio posts itself (Instagram${fbHere ? ", Facebook" : ""}${ytHere ? ", YouTube" : ""}${ttHere ? ", TikTok" : ""}) - use their buttons; choose others in Settings → Posting → 📤 Postiz`);
    const icon = { instagram: "📸", facebook: "📘", tiktok: "🎵", youtube: "▶", discord: "💬" };
    box.innerHTML = `<div class="panel" style="margin-top:8px"><h4 style="margin:0 0 6px">📤 Drafts for Postiz <span class="muted small">— edit anything, then send</span></h4>
      ${Object.entries(caps).map(([id, c]) => `<div class="pz-cap"><b>${icon[c.platform] || "•"} ${esc(c.name || c.platform)}</b>
        ${"title" in c ? `<input type="text" data-pt="${esc(id)}" value="${esc(c.title)}" maxlength="${c.platform === "tiktok" ? 90 : 100}" placeholder="Title">` : ""}
        <textarea rows="${c.platform === "discord" ? 2 : 4}" data-pc="${esc(id)}">${esc(c.content)}</textarea>
        ${"comment" in c ? `<label class="muted small">💬 First comment (empty = none)</label><input type="text" data-pcm="${esc(id)}" value="${esc(c.comment)}" maxlength="300">` : ""}</div>`).join("")}
      <div class="pz-cap"><b>🗓 When</b> <input type="datetime-local" data-pzwhen style="max-width:240px"> <span class="muted small" data-pzwhy>finding the next free time slot…</span></div>
      <div class="btns"><button class="primary" data-pzgo>📤 Create drafts</button><button data-pzx>Cancel</button></div><div class="inline-job" data-pzjob></div>
      <p class="muted small" style="margin:4px 0 0">They land in Postiz as drafts - nothing is posted until you schedule them there. Thumbnail: ${esc({ a: "cover A", b: "cover B", frame: "the cover's frame", off: "the platform picks" }[META.settings.postiz?.cover || "a"] || "cover A")} (Settings → Posting → 📤 Postiz).</p></div>`;
    $("[data-pzx]", box).onclick = () => { box.innerHTML = ""; };
    const whenIn = $("[data-pzwhen]", box), whenWhy = $("[data-pzwhy]", box);
    const localValue = (d) => new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 16);
    api("GET", "/api/postiz/slot").then((s) => {
      if (!box.contains(whenIn)) return;
      if (s.ok) { if (!whenIn.value) whenIn.value = localValue(new Date(s.date)); whenWhy.textContent = s.from === "slot" ? "the next free time slot - change it if you like" : "no time slots set in Postiz (a channel's ⋯ → Edit Time Slots) - tomorrow"; }
      else whenWhy.textContent = "couldn't ask Postiz - pick a time, or leave it empty for the next free slot";
    }).catch(() => { whenWhy.textContent = "leave it empty for the next free slot"; });
    $("[data-pzgo]", box).onclick = guard(async () => {
      $$("[data-pc]", box).forEach((t) => { caps[t.dataset.pc].content = t.value; });
      $$("[data-pt]", box).forEach((t) => { caps[t.dataset.pt].title = t.value; });
      $$("[data-pcm]", box).forEach((t) => { caps[t.dataset.pcm].comment = t.value; });
      const when = whenIn.value ? new Date(whenIn.value) : null;
      if (when && isNaN(when)) throw new Error("That date doesn't look right");
      const job = await api("POST", "/api/postiz/draft", { video, captions: caps, date: when ? when.toISOString() : "" });
      watchJob(job, $("[data-pzjob]", box), (j) => {
        if (j.status === "done") { toast("Drafts created in Postiz ✓"); box.innerHTML = `<p class="small" style="margin-top:6px"><span class="pill ok">drafts created</span> ${when ? "for " + esc(when.toLocaleString([], { weekday: "short", day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })) : "at the next free time slot"} - schedule them in Postiz.</p>`; }
        else toast("Postiz drafts failed - see the log", true);
      });
    });
  })));
}

/* 🎵 TikTok, posted directly. TikTok's rules for this form (developers.tiktok.com/doc/content-sharing-guidelines): the account
   asked for fresh, who can see it never pre-chosen, every tick off, the ad labels, the consent sentence above the button.
   The server checks all of it again (ttpost.direct_problem). */
async function ttDirect(el, box, video, r) {
  el.innerHTML = '<p class="muted">Asking TikTok about your account…</p>';
  const d = await api("POST", "/api/tiktok/creator", { video }).catch((e) => ({ ok: false, error: e.message }));
  if (!d.ok) {
    el.innerHTML = `<p class="small err">⚠ This account can't post straight to TikTok right now, so nothing was sent. Try again later.</p>
      <p class="small">${esc(d.error)}</p><div class="btns"><button data-tdagain>🔄 Try again</button></div>`;
    $("[data-tdagain]", el).onclick = guard(() => ttDirect(el, box, video, r));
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
      <div class="pz-cap"><label><b>Caption</b> <span class="muted small" data-tdcount></span><textarea rows="5" data-tdcap maxlength="2200">${esc($("[data-ttcap]", box).value)}</textarea></label></div>
      <div class="pz-cap"><label><b>Who can see this video</b><select data-tdwho><option value="" selected disabled>Choose…</option>${c.privacy.map((p) => `<option value="${esc(p)}">${esc(d.privacy[p] || p)}</option>`).join("")}</select></label>
        <p class="muted small" data-tdwhonote hidden>Branded content visibility cannot be set to private.</p></div>
      <div class="pz-cap"><b>Allow users to</b><div class="tt-ticks">${allow("comment", "Comment")}${allow("duet", "Duet")}${allow("stitch", "Stitch")}</div></div></div></div>
    <div class="pz-cap"><b>Content Disclosure Setting</b>${tick("disclose", "This video promotes a brand, product or service")}
      <div data-tdads hidden>${tick("brand", "Your brand")}<p class="muted small">You are promoting yourself or your own business.</p>
        ${tick("branded", "Branded content")}<p class="muted small">You are promoting another brand or a third party.</p>
        <p class="small" data-tdlabel></p></div></div>
    <div class="pz-cap"><b>AI-generated content</b>${tick("ai", "This video is AI-generated")}
      <p class="muted small">TikTok asks you to tick this when AI made realistic pictures, voices or video. The post then shows "Creator labeled as AI-generated".</p></div>
    <div class="pz-cap"><label><b>📅 When</b> <span class="muted small">(only for Schedule)</span><input type="datetime-local" data-tdwhen value="${esc($("[data-ttwhen]", box).value)}"></label></div>
    <p class="small" data-tdconsent></p>
    <div class="btns"><button class="primary" data-tdgo>🎵 Post to TikTok</button><button data-tdsched>📅 Schedule</button><button data-tdx>Cancel</button></div>
    <p class="small" data-tdwhy role="status"></p><div class="inline-job" data-tdjob></div>
    <p class="muted small">After you post, TikTok can take a few minutes to process the video before it shows on your profile. The job line here shows how far it is. A scheduled post goes out at its time with exactly these choices (the studio has to be running then).</p>
    <p class="muted small">Until TikTok has audited your app, it only takes direct posts from a private account, as "Only me".</p>`;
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
    $("[data-tdconsent]", el).innerHTML = links(s.consent);
    const why = sent ? "" : bad.length ? "This video can't be posted from this account." : !s.privacy ? "Choose who can see this video first."
      : s.disclose && !s.brand && !s.branded ? "You need to indicate if your content promotes yourself, a third party, or both." : "";
    $("[data-tdwhy]", el).textContent = why;
    for (const b of [$("[data-tdgo]", el), $("[data-tdsched]", el)]) { b.disabled = sent || !!why; b.title = why; }
  };
  el.oninput = el.onchange = draw;
  draw();
  $("[data-tdx]", el).onclick = () => { box.innerHTML = ""; };
  $("[data-tdgo]", el).onclick = guard(async () => {
    const s = spec();
    if (!await uiConfirm(`Post this video to TikTok now as ${c.nickname || c.username}? Who can see it: ${d.privacy[s.privacy]}.`, { title: "Post to TikTok", ok: "🎵 Post now" })) return;
    const job = await api("POST", "/api/tiktok/post", { video, ...s });
    sent = true; draw();
    watchJob(job, $("[data-tdjob]", el), ...postWatch(video, "tiktok", "TikTok", "Posted to TikTok ✓"));
  });
  $("[data-tdsched]", el).onclick = guard(async (e) => busy(e.currentTarget, "📅 Scheduling…", async () => {
    const v = $("[data-tdwhen]", el).value;
    if (!v) throw new Error("Pick a day and time first");
    const r2 = await api("POST", "/api/schedule", { video, platform: "tiktok", at: new Date(v).getTime() / 1000, spec: spec() });
    toast(`📅 Scheduled for ${new Date(r2.item.at * 1000).toLocaleString()}`);
    box.innerHTML = "";
    videosChanged();
  }));
}

const vidBack = async (videos) => {                    // ↩ Undo of a delete: what the server said to put back
  const r = await api("POST", "/api/videos/restore", { videos });
  await videosChanged();
  if (r.failed.length) throw new Error(`${r.restored} are back, ${r.failed.length} not: ${r.failed[0]}`);
};
const videosChanged = () => api("GET", "/api/videos").then((v) => { VID_ALL = v; if (pageOpen("videos")) drawVideos(); });

// A platform's posting box (📸 / 📘 / ▶ / 🎵 / 📤 Postiz) in its own popup: the handlers fill `box` as before, and
// emptying it (Cancel, or done) closes the popup
function vidBox(video, title) {
  let shut = null;
  openModal({ title, wide: true, body: `<div class="pz-box" id="pz-${esc(video)}"><p class="muted">Getting ready…</p></div>`,
    onOpen: (m, close) => {
      shut = close;
      m.addEventListener("click", (e) => {               // the box's own Cancel is the popup's ✕: it asks when something was typed
        if (e.target.closest("[data-igx],[data-fbx],[data-ytx],[data-ttx],[data-tdx],[data-pzx]")) { e.stopPropagation(); $(".modal-x", m).click(); }
      }, true);
    } });
  const box = [...document.querySelectorAll(".pz-box")].filter((x) => x.id === "pz-" + video).pop();
  new MutationObserver((_, o) => { if (!box.innerHTML.trim()) { o.disconnect(); shut && shut(null); } }).observe(box, { childList: true });
  return box;
}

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
      </div></div>`;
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
    if (k === "camera") delete s.zoom;               // (it belonged to the camera before: a wide view at a scare's zoom isn't wide)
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
      if (k >= 0) s.events.splice(k, 1);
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
        { label: "Done", primary: true }],
      onOpen: (pm) => bindFix($(".modal-body", pm), i),
    }).then(() => draw(m));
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
      <p class="muted small">Keep mine: your version is saved, the other one goes to episodes/.trash.<br>Open the other one: your changes here are gone.</p>`,
    buttons: [{ label: "Cancel", value: null }, { label: "Open the other one", danger: true, value: "other" }, { label: "Keep mine", primary: true, value: "mine" }] });
  // what the save had to take out of the file goes from the page too
  const takeOut = (mended) => {
    if (!Object.keys(mended || {}).length) return;
    same(() => { if (mended.act) actOut(ep); if (mended.dress) delete ep.dress; });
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
    const clean = cleanEp(), state = stateNow();
    if (!id) {                              // a new video: its own file from now on (title + a short stamp)
      id = episodeId(ep.title);
      const made = await api("PUT", `/api/episodes/${id}`, clean);
      known = JSON.parse(JSON.stringify(made.base || clean)); saved = state;
      startSaved(preset);                   // (its idea leaves the start page's box)
      takeOut(made.mended);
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
    takeOut(r.mended);
    return r;
  };
  let saving = Promise.resolve();
  const save = () => (saving = saving.catch(() => {}).then(write));        // one after the other: the second knows what the first wrote
  const savedOld = () => (ep.shots.some((s) => s.visual?._job && s.visual._prev) ? "Saved with the old picture. Save again when the new one is ready." : "");
  const generateScene = async (m, idx, idea) => {
    const own = new Set(idx.map((i) => vtKey(ep.shots[i])));       // (they may be moved or cut while it's made)
    const job = await api("POST", "/api/sets/generate", { idea });
    watchJob(job, $("#ve-job", m), async (j) => {
      if (j.status !== "done" || !j.result?.set) return toast("The new place wasn't made - see the log", true);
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
