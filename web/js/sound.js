"use strict";
/* Low Poly Studio - Sound page: every sound and all music in five groups, one player, one search (free recordings only on a tap). */

const SND_GROUPS = { places: "Places", people: "People", things: "Things", effects: "Effects", music: "Music" };
const SND = { cls: "snd-list", size: 40 };
let SND_GROUP = "places", SND_LIST = [];
let SND_FREE = { q: "" };              // the free recordings on screen: {q, results, closed, busy, error}
const SND_URL = {};                    // recording id -> its address, once listened to

async function saveSettingsPatch(patch) {
  META.settings = await api("PUT", "/api/settings", patch);
}

/* ---- one sound plays at a time */
let SND_ON = null;                     // {row, audio}
function sndStop() {
  if (!SND_ON) return;
  const { row, audio } = SND_ON;
  SND_ON = null;
  audio.pause();
  sndButton(row, false);
}
function sndButton(row, on) {
  const b = $("[data-sndplay]", row);
  b.textContent = on ? "⏸" : "▶";
  b.setAttribute("aria-label", `${on ? "Stop" : "Play"} ${row.dataset.name}`);
  row.style.setProperty("--p", "0%");
}
// several takes play one after the other; the same button again stops it
function sndPlay(row, takes) {
  const was = SND_ON?.row;
  sndStop();
  if (was === row) return undefined;
  const audio = new Audio(), on = SND_ON = { row, audio };
  let i = 0;
  const go = () => { audio.src = takes[i]; return audio.play().catch((e) => { if (SND_ON !== on) return; sndStop(); throw e; }); };
  audio.ontimeupdate = () => {
    if (SND_ON !== on) return;
    if (!row.isConnected) return void sndStop();                // (another page, or the list was drawn again)
    row.style.setProperty("--p", `${Math.min(100, (i + audio.currentTime / (audio.duration || 1)) / takes.length * 100)}%`);
  };
  audio.onended = () => { if (SND_ON !== on) return; if (++i < takes.length) go().catch(() => {}); else sndStop(); };
  sndButton(row, true);
  return go().catch(() => { throw new Error("This sound can't be played here"); });
}

/* ---- the rows: {id, name, note, takes, wave, find, group, more} */
const sndCap = (s) => s.charAt(0).toUpperCase() + s.slice(1);
// one the studio made for a place is called after it: "Old castle and 2 more"
const sndMade = (s) => (s.made_for.length ? s.made_for[0] + (s.made_for.length > 1 ? ` and ${s.made_for.length - 1} more` : "") : sndCap(s.text));
const sndName = (s) => sndCap(s.label.replace(/^(Ambience|Cue): /, ""));
const sndUsed = (n) => (n ? `used in ${n} video${n > 1 ? "s" : ""}` : "");
const sndFrom = (s) => (s.credit ? "A free recording you kept" : s.generated ? "Made here" : s.custom ? "Yours" : s.has_builtin ? "Comes with the studio" : "Empty");
const sndWave = (url) => (url ? ` style="--w:url(&quot;${esc(url)}&quot;)"` : "");
const sndRow = (s) => `<div class="snd-row" data-snd="${esc(s.id)}" data-name="${esc(s.name)}">${s.takes.length || s.free ? `<button class="snd-play" data-sndplay aria-label="Play ${esc(s.name)}">▶</button>` : "<i></i>"}
    <div class="snd-name"><b>${esc(s.name)}</b><div class="muted small">${esc(s.note)}</div></div><span class="snd-wave"${sndWave(s.wave)}></span>${s.button || `<button data-sndmore aria-label="More about ${esc(s.name)}">More</button>`}</div>`;

function sndItems(lib, music, again) {
  return [...lib.map((s) => ({ id: `s:${s.slot}`, name: s.made_for ? sndMade(s) : sndCap(s.text.replace(/^Cue: /, "")), group: s.group, takes: s.takes, kept: s.credit?.id,
    find: [s.label, s.slot.replace(/_/g, " "), s.words, s.text, ...(s.made_for || [])].join(" "), made: s.made_for && (s.made_for.length ? 1 : 2),
    note: [s.made_for ? (s.made_for.length ? sndCap(s.text) : "No place uses it any more") : sndFrom(s), s.takes.length > 1 && `${s.takes.length} takes`, sndUsed(s.used)].filter(Boolean).join(", "),
    wave: s.takes.length && `/api/sfx/${s.slot}/wave?v=${encodeURIComponent(s.takes.map((t) => t.split("v=")[1]).join("-"))}`, more: () => soundMore(s, () => (s.made_for ? (s.made_for.length ? `The sound of ${sndMade(s)}` : sndCap(s.text)) : sndName(s)), again) })),
  ...music.map((m) => ({ id: `m:${m.path}`, name: m.name.replace(/\.\w+$/, ""), group: "music", takes: [m.url], find: m.name,
    note: [m.default ? "Plays when a video doesn't pick its own" : "Yours", sndUsed(m.used)].filter(Boolean).join(", "),
    wave: `/api/music/${encodeURIComponent(m.name)}/wave?v=${m.size}`, more: () => musicMore(m, again) }))]
    .sort((a, b) => (a.made || 0) - (b.made || 0) || a.name.localeCompare(b.name));
}

async function pageSound(group) {
  if (group) SND_GROUP = group;
  if (!pageOpen("sound")) return;
  if (group || !$("#snd-tabs")) AS_Q = "";                     // (the search field is shared with Assets)
  const [lib, music] = await Promise.all([api("GET", "/api/sfx"), api("GET", "/api/music")]);
  if (!pageOpen("sound")) return;
  const again = async () => { if (pageOpen("sound")) await pageSound(); };
  SND_LIST = sndItems(lib, music, again);
  const job = $("#as-job"), n = (g) => SND_LIST.filter((s) => s.group === g).length;
  app.innerHTML = `
    <div class="lib-head"><h2 class="page-title">Sound</h2><span id="as-do"></span></div>
    <div id="as-job" class="inline-job"></div>
    <div class="asset-toolbar"><div class="search"><span>🔍</span><input type="text" id="as-q" aria-label="Find a sound" placeholder="Find a sound, like door creak" maxlength="100" value="${esc(AS_Q)}"></div>
      <span class="muted small" id="as-count"></span><a class="snd-loud" href="#settings" data-goset="sound" data-gokey="sfx.volume">How loud everything is</a></div>
    <div class="lib-bar" id="snd-tabs"><div class="seg" role="tablist" aria-label="Kinds of sound">${Object.entries(SND_GROUPS).map(([k, label]) => `<button role="tab" class="seg-btn" data-sndtab="${k}">${label}<span class="seg-n">${n(k)}</span></button>`).join("")}</div></div>
    ${howHtml(`<p><b>Places</b> lie quietly under a whole video, whichever fits where it plays. The others play once: when a line has one of their words, when somebody jumps or cheers, or where a script says <code>[boom]</code>.</p>
      <p>A video has no <b>music</b> unless you pick some, or make a track the default. Only add music you may use: royalty-free, or licensed for social media.</p>
      <p>A free recording you keep is yours: scripts, and videos the studio makes by itself, use it too.</p>`)}
    <div id="as-list"></div><div id="snd-free"></div>`;
  if (job) $("#as-job").replaceWith(job);
  const restart = () => { delete PAGER.sound; drawSounds(); };
  $("#as-q").oninput = (e) => { AS_Q = e.target.value; restart(); };
  $$("[data-sndtab]").forEach((b) => b.onclick = () => { SND_GROUP = b.dataset.sndtab; AS_Q = $("#as-q").value = ""; restart(); });
  drawSounds();
}

// a search looks through all five groups
function drawSounds() {
  const q = AS_Q.trim(), list = SND_LIST.filter((s) => (q ? asHas(s.find) : s.group === SND_GROUP));
  $$("[data-sndtab]").forEach((b) => { const on = !q && b.dataset.sndtab === SND_GROUP; b.classList.toggle("on", on); b.setAttribute("aria-selected", on); });
  const head = (s) => (s.made && s === pageSlice("sound", list, SND.size).items.find((x) => x.made) ? '<h3 class="snd-head">Made for your places</h3>' : "");
  asGrid("sound", list, q ? SND_LIST.length : list.length, (s) => (q ? sndRow({ ...s, note: `${SND_GROUPS[s.group]}. ${s.note}` }) : head(s) + sndRow(s)),
    SND_GROUP === "music" ? "No music yet.</p><p><button data-asnew>Add music</button>" : "Nothing here yet.</p><p><button data-asnew>Add a sound</button>", (el) => $$("[data-snd]", el).forEach((row) => {
      const s = SND_LIST.find((x) => x.id === row.dataset.snd), play = $("[data-sndplay]", row);
      if (play) play.onclick = guard(() => sndPlay(row, s.takes));
      $("[data-sndmore]", row).onclick = guard(s.more);
    }), SND);
  drawFree();
  const again = () => pageSound();
  asDo([
    ["What plays under new videos", pickAmbience],
    ["Make the built-in sounds again", async () => watchJob(await api("POST", "/api/sfx/regenerate"), $("#as-job"), again)],
  ], !q && SND_GROUP === "music" ? ["Add music", () => addMusic(again)] : ["Add a sound", () => addSound(again)]);
}

/* ---- free recordings (pipeline/openverse.py): looked for on a tap only, listened to first, then kept */
const sndLong = (s) => (s >= 90 ? `${Math.round(s / 60)} minutes` : `${s < 10 ? s : Math.round(s)} seconds`);
function sndOpens(t) {
  const d = new Date(t * 1000), day = (x) => new Date(x).toDateString();
  return `${day(d) === day(Date.now()) ? "today" : day(d) === day(Date.now() + 864e5) ? "tomorrow" : d.toLocaleDateString()} at ${d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}`;
}
function drawFree() {
  const box = $("#snd-free"), q = AS_Q.trim(), f = SND_FREE.q === q ? SND_FREE : {}, res = f.results || [];
  if (q.length < 2) { box.innerHTML = '<p class="muted small">Not here? Type what you need, and look for a free recording of it.</p>'; return; }
  const kept = new Set(SND_LIST.map((s) => s.kept));
  box.innerHTML = `<h3>Free recordings</h3>${f.error ? `<p class="muted">${esc(f.error)}</p>` : f.closed ? `<p class="muted">The site with the free recordings only answers a few searches a day. You can look again ${esc(sndOpens(f.closed))}. Your own sounds work as always.</p>`
    : f.results && !res.length ? `<p class="muted">No free recording of “${esc(q)}”. Try another word.</p>` : ""}
    ${f.results ? "" : `<button id="snd-look" ${f.busy ? "disabled" : ""}>${f.busy ? "Looking…" : `🔍 Look for “${esc(q)}”`}</button>`}
    <div class="snd-list">${res.map((r) => sndRow({ id: `f:${r.id}`, free: true, takes: [], name: r.title, note: `${r.seconds ? `${sndLong(r.seconds)}, free` : "Free"} to use`, wave: SND_URL[r.id] && `${SND_URL[r.id]}/wave`,
      button: kept.has(r.id) ? '<span class="muted small">Kept</span>' : `<button data-sndkeep aria-label="Keep ${esc(r.title)}">Keep</button>` })).join("")}</div>`;
  const look = $("#snd-look");
  if (look) look.onclick = () => lookFree(q);
  $$("[data-snd]", box).forEach((row) => {
    const r = res.find((x) => `f:${x.id}` === row.dataset.snd), keep = $("[data-sndkeep]", row), play = $("[data-sndplay]", row);
    play.onclick = guard(async () => {
      if (!SND_URL[r.id]) {
        sndStop();
        SND_URL[r.id] = (await busy(play, "…", () => api("POST", "/api/sfx/free-recordings/listen", { q, id: r.id }))).url;
        if (!row.isConnected) return;
        $(".snd-wave", row).style.setProperty("--w", `url("${SND_URL[r.id]}/wave")`);
      }
      await sndPlay(row, [SND_URL[r.id]]);
    });
    if (keep) keep.onclick = () => keepFree(q, r);
  });
}
async function lookFree(q) {
  SND_FREE = { q, busy: true };
  drawFree();
  let got;
  try { got = await api("POST", "/api/sfx/free-recordings", { q, place: SND_GROUP === "places" }); } catch (e) { got = { error: e.message }; }
  SND_FREE = { q, ...got };
  if (pageOpen("sound") && $("#snd-free")) drawFree();
}
// what a sound is for; music is no sound
const sndGroupField = (cur, label) => `<label class="modal-field">${label}<select id="n-group">${options(["places", "people", "things", "effects"], cur === "music" ? "effects" : cur, { ...SND_GROUPS, places: "Places: lies under a whole video" })}</select></label>`;
function keepFree(q, r) {
  return openModal({ title: "Keep this sound", body: `
      <label class="modal-field">What is it called?<input type="text" id="n-label" autofocus maxlength="60" value="${esc(r.title.replace(/\.(wav|mp3|ogg|flac|aiff?)$/i, "").replace(/_/g, " "))}"></label>
      ${sndGroupField(SND_GROUP, "Where does it belong?")}
      <label class="modal-field">It plays at these words in a line (optional)<input type="text" id="n-words" placeholder="creak creaky"></label>
      <p class="muted small">Of a long recording, a place keeps the first 20 seconds and everything else the first 3.</p>`,
    buttons: [{ label: "Cancel", value: null }, { label: "Keep", primary: true, onClick: async (m) => {
      const v = (id) => $(`#${id}`, m).value, group = v("n-group");
      await busy(m.querySelector(".modal-foot .primary"), "Keeping it…", () => api("POST", "/api/sfx/free-recordings/keep", { q, id: r.id, label: v("n-label").trim() || q, group, words: v("n-words") }));
      await refreshMeta(); toast(`Kept. It's in ${SND_GROUPS[group]}`); await pageSound();
    } }] });
}

/* ---- one sound */
// it was replaced or removed: said, with Undo
function sndChanged(msg, slot, at, again) {
  undoable(msg, async () => { await api("POST", `/api/sfx/${slot}/restore`, { at }); await refreshMeta(); await again(); });
}
function soundMore(s, name, again) {
  const c = s.credit, link = c?.page && /^https:\/\//.test(c.page), place = s.kind === "ambience";
  const about = [s.words ? `Plays at the words: ${esc(s.words)}` : "", place ? "Lies under videos that play in such a place" : `In a script: <code>[${esc(s.slot)}]</code>`, s.description ? esc(s.description) : "",
    c ? `“${esc(c.title || "")}” by ${esc(c.creator || "?")}, ${esc(c.license || "CC0")}, ${link ? `<a href="${esc(c.page)}" target="_blank" rel="noopener">${esc(c.provider || "source")}</a>` : esc(c.provider || "")}` : ""].filter(Boolean);
  return wordMenu(name(s), [
    ["Make a new one", async () => {
      const desc = await uiPrompt("Make a new one", { label: "What should it sound like? The one there now goes to the trash.", value: s.description || s.text, multiline: true, ok: "Make it" });
      if (desc === null) return;
      toast("Making it…");
      const r = await api("POST", `/api/sfx/${s.slot}/generate`, { description: desc });
      sndChanged("The new sound is there", s.slot, r.undo, again); await again();
    }],
    ["Use my own file", () => pickFile("audio/*", async (f) => {
      const r = await api("POST", `/api/sfx/${s.slot}`, undefined, { body: f, headers: { "X-Filename": encodeURIComponent(f.name) } });
      sndChanged(`${name(s)} plays your file now`, s.slot, r.undo, again); await again();
    })],
    s.custom && s.has_builtin && ["Back to the built-in one", async () => { const r = await api("DELETE", `/api/sfx/${s.slot}/custom`); sndChanged("The built-in sound is back", s.slot, r.undo, again); await again(); }],
    !s.builtin && !place && ["Move to another group", () => wordMenu(`Where does ${name(s)} belong?`, ["people", "things", "effects"].filter((g) => g !== s.group).map((g) => [SND_GROUPS[g], async () => {
      await api("PUT", `/api/sfx/${s.slot}`, { group: g }); toast(`It's in ${SND_GROUPS[g]} now`); await again();
    }]))],
    !s.builtin && ["Delete", async () => {
      const quiet = s.made_for?.length ? `${sndMade(s)} ${s.made_for.length > 1 ? "stay, but have" : "stays, but has"} no background sound then. ` : "";
      if (!(await uiConfirm(quiet + (s.used ? `It's ${sndUsed(s.used)}. They stay as they are, but made again they'd be without it. It goes to the trash.` : "It goes to the trash."), { title: `Delete ${name(s).replace(/^The/, "the")}?`, ok: "🗑 Delete", danger: true }))) return;
      const r = await api("DELETE", `/api/sfx/${s.slot}`); await refreshMeta();
      sndChanged(`${name(s)} is in the trash`, s.slot, r.undo, again); await again();
    }, { danger: true }],
  ], `<p class="muted small">${about.join("<br>")}</p>`);
}

function pickAmbience() {
  const ambs = SND_LIST.filter((s) => s.group === "places").map((s) => [s.id.slice(2), s.name]);
  return openModal({ title: "What plays under new videos", body: `<label class="modal-field">Background sound<select id="x-amb">${options(["", "auto", ...ambs.map(([k]) => k)], META.settings.sfx.ambience, { "": "Nothing", auto: "What fits the place", ...Object.fromEntries(ambs.map(([k, name]) => [k, `Always: ${name}`])) })}</select></label>`,
    buttons: [{ label: "Cancel", value: null }, { label: "💾 Save", primary: true, onClick: async (m) => { await saveSettingsPatch({ sfx: { ambience: $("#x-amb", m).value } }); toast("Saved"); } }] });
}

function addSound(again) {
  const slot = (m, generate) => {
    const v = (id) => $(`#${id}`, m).value, group = v("n-group");
    return { name: v("n-label").slice(0, 24), label: (group === "places" ? "Ambience: " : "") + v("n-label"), words: group === "places" ? "" : v("n-words"), group, description: v("n-desc") || v("n-label"), generate };
  };
  return openModal({ title: "Add a sound", body: `
      <label class="modal-field">What is it called?<input type="text" id="n-label" autofocus maxlength="60" placeholder="e.g. Fireworks"></label>
      ${sndGroupField(SND_GROUP, "Where does it belong?")}
      <label class="modal-field">What should it sound like? <span class="muted">(when the studio makes it)</span><input type="text" id="n-desc" placeholder="fireworks whistling up, then crackling"></label>
      <label class="modal-field">It plays at these words in a line <span class="muted">(not for places)</span><input type="text" id="n-words" placeholder="fireworks sparkler celebration"></label>`,
    buttons: [{ label: "Cancel", value: null },
      { label: "Use my own file", closes: false, onClick: (m, close) => {
        pickFile("audio/*", async (f) => {
          if (!$("#n-label", m).value.trim()) $("#n-label", m).value = f.name.replace(/\.[^.]+$/, "");
          const r = await api("POST", "/api/sfx/slots", slot(m, false));
          await api("POST", `/api/sfx/${r.slot}`, undefined, { body: f, headers: { "X-Filename": encodeURIComponent(f.name) } });
          SND_GROUP = $("#n-group", m).value;
          close(null);
          await refreshMeta(); toast("The sound is added"); await again();
        });
        return false;
      } },
      { label: "Make it", primary: true, onClick: async (m) => {
        if (!$("#n-label", m).value.trim()) throw new Error("Give it a name first");
        await busy(m.querySelector(".modal-foot .primary"), "Making it…", () => api("POST", "/api/sfx/slots", slot(m, true)));
        SND_GROUP = $("#n-group", m).value;
        await refreshMeta(); toast("It's there: press play to hear it"); await again();
      } }] });
}

/* ---- music */
function musicMore(m, again) {
  return wordMenu(m.name, [
    m.default ? ["Not the default any more", async () => { await saveSettingsPatch({ audio: { default_music: "" } }); toast("No default music"); await again(); }]
      : ["Make it the default", async () => { await saveSettingsPatch({ audio: { default_music: m.path } }); toast(`${m.name} is the default`); await again(); }, { note: "It plays when a video doesn't pick its own" }],
    ["Delete", async () => {
      if (!(await uiConfirm(m.used ? `It's ${sndUsed(m.used)}. They stay as they are, but made again they'd be without it. It goes to the trash.` : "It goes to the trash.", { title: `Delete ${m.name}?`, ok: "🗑 Delete", danger: true }))) return;
      const r = await api("DELETE", `/api/music/${encodeURIComponent(m.name)}`);
      if (r.undo) undoable(`${m.name} is in the trash`, async () => { await api("POST", "/api/music/restore", r.undo); await again(); });
      await again();
    }, { danger: true }],
  ], `<p class="muted small">${(m.size / 1048576).toFixed(1)} MB</p>`);
}

function addMusic(again) {
  return wordMenu("Add music", [
    ["From a file", () => pickFile(".mp3,.wav,.ogg,.m4a,.flac,audio/*", async (first, all) => {
      for (const f of all) {
        toast(`Uploading ${f.name}…`);
        await api("POST", "/api/music", undefined, { body: f, headers: { "X-Filename": encodeURIComponent(f.name) } });
      }
      toast(all.length > 1 ? `${all.length} tracks added` : `${first.name} is added`);
      await again();
    }, true), { note: "One or more: mp3, wav, ogg, m4a or flac" }],
    ["Make a new track", () => makeMusic(again), { note: "Say the style, the studio composes it" }],
  ]);
}

const MUSIC_STYLES = ["cheerful retro chiptune, video game, cute, upbeat", "lofi chill hip hop, soft piano, relaxed", "spooky halloween, music box, eerie", "epic orchestral adventure, heroic", "cute kawaii pop, bubbly synths", "funky bass groove, comedic", "dreamy ambient synth pads, calm", "fast 8-bit boss battle, intense"];
function makeMusic(again) {
  return openModal({ title: "Make a new track", body: `
      <label class="modal-field">How does it sound?<input type="text" id="mg-style" autofocus value="${MUSIC_STYLES[0]}"></label>
      <div class="chips" id="mg-chips">${MUSIC_STYLES.map((s) => `<button type="button" class="chip">${esc(s)}</button>`).join("")}</div>
      <details class="how"><summary>More</summary><div><div class="row"><label>Length in seconds<input type="number" id="mg-sec" min="10" max="240" step="5" value="60"></label>
          <label>Made by<select id="mg-engine">${options(["auto", "ace", "synth"], "auto", { auto: "The best there is now", ace: "ComfyUI, real instruments", synth: "A simple 8-bit loop, at once" })}</select></label></div>
        <label class="modal-field">Name<input type="text" id="mg-name" placeholder="Empty = from the style"></label></div></details>`,
    buttons: [{ label: "Cancel", value: null }, { label: "Make it", primary: true, onClick: async (m) => {
      const v = (id) => $(`#${id}`, m).value;
      const job = await api("POST", "/api/music/generate", { style: v("mg-style"), seconds: Number(v("mg-sec")) || 60, engine: v("mg-engine"), name: v("mg-name") });
      watchJob(job, $("#as-job"), (j) => { if (j.status === "done") { toast("The new track is ready"); setTimeout(again, 600); } else jobFailed(j, "The music couldn't be made"); });
    } }],
    onOpen: (m) => $$("#mg-chips .chip", m).forEach((c) => c.onclick = () => { const i = $("#mg-style", m); i.value = c.textContent; i.dispatchEvent(new Event("input", { bubbles: true })); }) });
}
