"use strict";
/* Low Poly Studio - Assets page: props, sprites, animations, effects, music and sounds. */

/* ------------------------------------------------------------------ AUDIO (music + sound effects) */
let A_TAB = "music";
async function pageAudio() {
  return pageAssets(A_TAB === "sfx" ? "sfx" : "music");
}

async function saveSettingsPatch(patch) {
  META.settings = await api("PUT", "/api/settings", patch);
}
// the Assets page is open on this tab
const assetsOpen = (tab) => (pageOpen("assets") || pageOpen("audio")) && AS_TAB === tab;

async function audioMusic(box) {
  const music = await api("GET", "/api/music");
  if (!box.isConnected) return;
  const st = META.settings;
  box.innerHTML = `
    <div class="panel"><h3>Add royalty-free music</h3>
      <div class="row"><label style="flex:2">Upload tracks (mp3, wav, ogg, m4a, flac) - they stay here for every episode
        <input type="file" id="m-up" accept=".mp3,.wav,.ogg,.m4a,.flac,audio/*" multiple></label></div>
      <div class="setting" style="margin-top:10px"><label style="color:var(--text)">Music volume</label>
        <input type="range" id="m-vol" min="0" max="0.5" step="0.01" value="${st.audio.music_volume}"><span class="val mono" id="m-volv">${Math.round(st.audio.music_volume * 100)}%</span>
        <div class="help muted small">Quiet background bed under the voice (5% recommended). Fades in and out automatically.</div></div>
      <p class="muted small" style="margin:8px 0 0">Only use music you have the rights to (royalty-free / licensed for social media).</p></div>
    <div class="panel"><h3>Generate music</h3>
      <label>Style (genre, mood, instruments)<input type="text" id="mg-style" value="cheerful retro chiptune, video game, cute, upbeat"></label>
      <div class="chips" id="mg-chips">${["cheerful retro chiptune, video game, cute, upbeat", "lofi chill hip hop, soft piano, relaxed", "spooky halloween, music box, eerie", "epic orchestral adventure, heroic", "cute kawaii pop, bubbly synths", "funky bass groove, comedic", "dreamy ambient synth pads, calm", "fast 8-bit boss battle, intense"].map((s) => `<span class="chip">${esc(s)}</span>`).join("")}</div>
      <div class="row" style="margin-top:10px">
        <label>Length (seconds)<input type="number" id="mg-sec" min="10" max="240" step="5" value="60"></label>
        <label>Engine<select id="mg-engine">${options(["auto", "ace", "synth"], "auto", { auto: "Auto (ACE-Step if available)", ace: "ACE-Step via ComfyUI", synth: "Retro chiptune synth (instant)" })}</select></label>
        <label>Name (optional)<input type="text" id="mg-name" placeholder="from style"></label>
        <button id="mg-go" class="primary">✨ Generate music</button></div>
      <p class="muted small">ACE-Step (in your ComfyUI) composes real instrumental music in ~20 s per 30 s of audio. The synth makes a simple 8-bit loop instantly and needs nothing.</p>
      <div id="mg-job" class="inline-job"></div></div>
    <div class="panel"><h3>${music.length} track${music.length === 1 ? "" : "s"}</h3>
      ${music.length ? music.map((m) => `
        <div class="row" style="align-items:center;padding:6px 0;border-bottom:1px dashed var(--line)">
          <div style="flex:2;min-width:180px">${m.default ? '<span class="badge">DEFAULT</span> ' : ""}${esc(m.name)}<div class="muted small">${(m.size / 1048576).toFixed(1)} MB</div></div>
          <audio controls preload="none" src="${esc(m.url)}" style="flex:3;min-width:220px"></audio>
          <button data-def="${esc(m.path)}" ${m.default ? "disabled" : ""}>★ Make default</button>
          <button data-del="${esc(m.name)}" title="Remove this track">🗑</button></div>`).join("")
        : '<p class="muted">No music yet - upload some tracks above.</p>'}
      ${music.some((m) => m.default) ? '<div class="btns"><button id="m-nodef">No default music</button></div>' : ""}</div>`;
  $("#m-up").onchange = guard(async (e) => {
    for (const f of e.target.files) {
      toast(`Uploading ${f.name}…`);
      await api("POST", "/api/music", undefined, { body: f, headers: { "X-Filename": encodeURIComponent(f.name) } });
    }
    toast("Music added"); audioMusic(box);
  });
  $$("#mg-chips .chip", box).forEach((c) => c.onclick = () => { $("#mg-style").value = c.textContent; });
  $("#mg-go").onclick = guard(async () => {
    const job = await api("POST", "/api/music/generate", { style: $("#mg-style").value, seconds: Number($("#mg-sec").value) || 60,
      engine: $("#mg-engine").value, name: $("#mg-name").value });
    watchJob(job, $("#mg-job"), (j) => {
      if (j.status === "done") { toast("New track added to the library"); setTimeout(() => box.isConnected && audioMusic(box), 600); }
      else jobFailed(j, "The music couldn't be made");
    });
  });
  const vol = $("#m-vol");
  vol.oninput = () => { $("#m-volv").textContent = Math.round(vol.value * 100) + "%"; };
  vol.onchange = guard(async () => { await saveSettingsPatch({ audio: { music_volume: Number(vol.value) } }); toast("Music volume saved"); });
  $$("[data-def]", box).forEach((b) => b.onclick = guard(async () => { await saveSettingsPatch({ audio: { default_music: b.dataset.def } }); toast("Default music set"); audioMusic(box); }));
  if ($("#m-nodef")) $("#m-nodef").onclick = guard(async () => { await saveSettingsPatch({ audio: { default_music: "" } }); audioMusic(box); });
  $$("[data-del]", box).forEach((b) => b.onclick = guard(async () => {
    if (!(await uiConfirm(`Remove ${b.dataset.del} from the library? It goes to the trash.`, { title: "Remove track", ok: "🗑 Remove", danger: true }))) return;
    await api("DELETE", `/api/music/${encodeURIComponent(b.dataset.del)}`); audioMusic(box);
  }));
}

async function audioSfx(box) {
  const lib = await api("GET", "/api/sfx");
  if (!box.isConnected) return;
  const st = META.settings;
  const ambs = lib.filter((s) => s.kind === "ambience");
  const row = (s) => `
    <div class="row" style="align-items:center;padding:6px 0;border-bottom:1px dashed var(--line)">
      <div style="flex:2;min-width:200px"><b>${esc(s.label)}</b> <code class="small">${esc(s.slot)}</code>
        ${s.credit ? `<span class="pill ok" title="${esc(s.description)}">recorded · CC0</span>` : s.generated ? `<span class="pill ok" title="${esc(s.description)}">generated</span>` : s.custom ? '<span class="pill ok">your upload</span>' : s.has_builtin ? '<span class="pill">built-in</span>' : '<span class="pill err">empty</span>'}
        ${s.words ? `<div class="muted small">triggers: ${esc(s.words)}</div>` : ""}
        ${s.credit ? `<div class="muted small">“${esc(s.credit.title || "")}” by ${esc(s.credit.creator || "?")} · ${esc(s.credit.license || "CC0")} · ${s.credit.page && /^https:\/\//.test(s.credit.page) ? `<a href="${esc(s.credit.page)}" target="_blank" rel="noopener">${esc(s.credit.provider || "source")}</a>` : esc(s.credit.provider || "")}</div>` : ""}</div>
      ${s.url ? `<audio controls preload="none" src="${esc(s.url)}?v=${Date.now()}" style="flex:2;min-width:200px"></audio>` : '<span style="flex:2"></span>'}
      <button data-gen="${esc(s.slot)}" data-desc="${esc(s.description || s.label.replace("Ambience: ", ""))}" title="Make a new version from a description">✨ Generate</button>
      <label class="btn" style="cursor:pointer">⬆ Upload<input type="file" accept="audio/*" data-up="${esc(s.slot)}" hidden></label>
      ${s.custom && s.has_builtin ? `<button data-reset="${esc(s.slot)}" title="Use the built-in sound again">↺ Built-in</button>` : ""}
      ${s.builtin ? "" : `<button data-rm="${esc(s.slot)}" title="Remove this sound">🗑</button>`}</div>`;
  box.innerHTML = `
    <div class="grid2"><div>
      <div class="panel"><h3>Sound effects</h3>
        <p class="muted small" style="margin-top:0">Built-in sounds are synthesised retro effects. Upload your own file to any slot to replace it. ✨ Generate looks for a free CC0 recording on Openverse first (Settings → Sound &amp; voice), else synthesises one.
          Effects are added automatically when a line contains a trigger word (or for jumps, surprises, celebrations), and you can pick or remove them per shot on the Create page - or write <code>[boom]</code> in the script.</p>
        ${lib.filter((s) => s.kind === "oneshot").map(row).join("")}</div>
      <div class="panel"><div class="row" style="align-items:center"><h3 style="margin:0;flex:1">Background ambience</h3>
          <button id="amb-new">✨ Generate new ambience</button></div>
        <p class="muted small">A quiet loop under the whole video, chosen to fit the set (arcade bleeps, waves, birds, wind…).</p>
        ${ambs.map(row).join("")}</div>
    </div><div class="side">
      <div class="panel"><h3>Mix</h3>
        <label class="check"><input type="checkbox" id="x-auto" ${st.sfx.auto ? "checked" : ""}> Add effects automatically</label>
        <div class="setting"><label style="color:var(--text)">Effects volume</label><input type="range" id="x-vol" min="0" max="1" step="0.05" value="${st.sfx.volume}"><span class="val mono">${Math.round(st.sfx.volume * 100)}%</span></div>
        <div class="setting"><label style="color:var(--text)">Ambience</label><select id="x-amb"><option value="">Off</option><option value="auto" ${st.sfx.ambience === "auto" ? "selected" : ""}>Auto from set theme</option>${options(ambs.map((a) => a.slot), st.sfx.ambience, Object.fromEntries(ambs.map((a) => [a.slot, a.label])))}</select><span></span></div>
        <div class="setting"><label style="color:var(--text)">Ambience volume</label><input type="range" id="x-avol" min="0" max="1" step="0.05" value="${st.sfx.ambience_volume}"><span class="val mono">${Math.round(st.sfx.ambience_volume * 100)}%</span></div>
        <div class="btns"><button class="primary" id="x-save">💾 Save mix</button></div></div>
      <div class="panel"><h3>Add new sound effects</h3>
        <label>Name<input type="text" id="n-label" placeholder="e.g. Fireworks"></label>
        <label style="margin-top:8px">Describe the sound (for generating)<input type="text" id="n-desc" placeholder="fireworks whistling up then crackling"></label>
        <label style="margin-top:8px">Trigger words in scripts (space separated)<input type="text" id="n-words" placeholder="fireworks sparkler celebration"></label>
        <div class="row" style="margin-top:8px"><label>Type<select id="n-kind"><option value="oneshot">Sound effect</option><option value="ambience">Ambience loop</option></select></label></div>
        <div class="btns"><button id="n-gen" class="primary">✨ Generate it</button>
          <label class="btn" style="cursor:pointer">⬆ Upload a file instead<input type="file" id="n-file" accept="audio/*" hidden></label></div>
        <p class="muted small">Generating uses Ollama (if enabled in Settings → Making videos → 🏠 Sets & props) to design the sound, then synthesises it. You can regenerate or replace it any time from the list.</p></div>
      <div class="panel"><h3>Built-in sounds</h3><button id="x-regen">↻ Regenerate built-in sounds</button><div id="x-job" class="inline-job"></div></div>
    </div></div>`;
  $$("[data-up]", box).forEach((inp) => inp.onchange = guard(async () => {
    const f = inp.files[0]; if (!f) return;
    await api("POST", `/api/sfx/${inp.dataset.up}`, undefined, { body: f, headers: { "X-Filename": encodeURIComponent(f.name) } });
    toast(`Saved your sound for '${inp.dataset.up}'`); audioSfx(box);
  }));
  $$("[data-reset]", box).forEach((b) => b.onclick = guard(async () => { await api("DELETE", `/api/sfx/${b.dataset.reset}/custom`); audioSfx(box); }));
  $$("[data-rm]", box).forEach((b) => b.onclick = guard(async () => {
    if (!(await uiConfirm(`Remove the sound “${b.dataset.rm}”? It goes to the trash.`, { title: "Remove sound", ok: "🗑 Remove", danger: true }))) return;
    await api("DELETE", `/api/sfx/${b.dataset.rm}`); await refreshMeta(); audioSfx(box);
  }));
  $$("#x-vol, #x-avol", box).forEach((r) => r.oninput = () => { r.nextElementSibling.textContent = Math.round(r.value * 100) + "%"; });
  $("#x-save").onclick = guard(async () => {
    await saveSettingsPatch({ sfx: { auto: $("#x-auto").checked, volume: Number($("#x-vol").value), ambience: $("#x-amb").value, ambience_volume: Number($("#x-avol").value) } });
    toast("Mix saved");
  });
  const newSlot = (generate) => ({ name: $("#n-label").value, label: $("#n-label").value, words: $("#n-words").value,
    kind: $("#n-kind").value, description: $("#n-desc").value || $("#n-label").value, generate });
  $("#n-gen").onclick = guard(async (e) => busy(e.currentTarget, "✨ Generating…", async () => {
    if (!$("#n-label").value.trim()) throw new Error("Give the sound a name first");
    const r = await api("POST", "/api/sfx/slots", newSlot(true));
    await refreshMeta(); toast(`Made '${r.slot}' - press play to hear it`); audioSfx(box);
  }));
  $("#n-file").onchange = guard(async (e) => {
    const f = e.target.files[0]; if (!f) return;
    if (!$("#n-label").value.trim()) $("#n-label").value = f.name.replace(/\.[^.]+$/, "");
    const r = await api("POST", "/api/sfx/slots", newSlot(false));
    await api("POST", `/api/sfx/${r.slot}`, undefined, { body: f, headers: { "X-Filename": encodeURIComponent(f.name) } });
    await refreshMeta(); toast(`Added '${r.slot}'`); audioSfx(box);
  });
  $$("[data-gen]", box).forEach((b) => b.onclick = guard(async () => {
    const desc = await uiPrompt("✨ Generate a new sound", { label: "Describe the sound you want - a new version is made and the current one goes to the trash", value: b.dataset.desc, multiline: true, ok: "✨ Generate" });
    if (desc === null) return;
    await busy(b, "✨ …", () => api("POST", `/api/sfx/${b.dataset.gen}/generate`, { description: desc }));
    toast("New sound generated"); audioSfx(box);
  }));
  $("#amb-new").onclick = guard(async (e) => {
    const btn = e.currentTarget;             // gone from the event after the await
    const desc = await uiPrompt("✨ New background ambience", { label: "Describe the ambience", placeholder: "e.g. busy café chatter, rain on a tin roof, spaceship engine hum", ok: "✨ Generate" });
    if (!desc) return;
    const name = desc.toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "").slice(0, 22) || "ambience";
    await busy(btn, "✨ Generating…", async () => {
      await api("POST", "/api/sfx/slots", { name, label: "Ambience: " + desc.slice(0, 40), words: "", kind: "ambience", description: desc, generate: true });
    });
    await refreshMeta(); toast("New ambience added"); audioSfx(box);
  });
  $("#x-regen").onclick = guard(async () => {
    const job = await api("POST", "/api/sfx/regenerate");
    watchJob(job, $("#x-job"), () => box.isConnected && audioSfx(box));
  });
}

/* ------------------------------------------------------------------ ASSETS */
let AS_TAB = "stock", AS_Q = "", AS_FILTER = "all";      // the open tab, its search, and "not in a set" on Props
const ON_ICON = { floor: "🧍 floor", table: "🍽 table", wall: "🖼 wall" };

async function pageAssets(tab) {
  if (tab) AS_TAB = tab;
  const [props, fx, music, imp, actors, anims, stock] = await Promise.all([api("GET", "/api/assets/props"), api("GET", "/api/assets/fx"), api("GET", "/api/music"), api("GET", "/api/imported"), api("GET", "/api/actors"), api("GET", "/api/anims"), api("GET", "/api/assets/stock")]);
  if (!pageOpen("assets") && !pageOpen("audio")) return;
  const nSfx = Object.keys(META.sfx || {}).length;
  const nImp = imp.packs.reduce((n, p) => n + p.models.length, 0);
  // a made prop is a 3D model OR a 2D sprite, never both (propgen.shown_as_sprite): two tabs
  const props3d = props.filter((p) => p.form === "3d"), sprites = props.filter((p) => p.form === "sprite");
  const tabs = [["stock", "Stock props", stock.length], ["props", "Props", props3d.length], ["sprites", "Sprites", sprites.length], ["imported", "Imported", nImp],
    ["actors", "Actors", actors.actors.length], ["anims", "Animations", anims.filter((a) => !a.builtin).length + ((META.catalog && META.catalog.builtin_anims) || 0)],
    ["fx", "Effects", fx.length], ["music", "Music", music.length], ["sfx", "Sounds", nSfx]]
    .filter(([k, , n]) => k !== "sprites" || n || AS_TAB === "sprites");      // sprites are phased out
  const job = $("#as-job");                                 // a job's line stays when the page is drawn again
  app.innerHTML = `
    <div class="lib-head"><h2 class="page-title">Assets</h2><span id="as-do"></span></div>
    <div class="lib-bar as-tabs"><div class="seg" role="tablist" aria-label="Kinds of asset">${tabs.map(([k, label, n]) => `<button role="tab" aria-selected="${k === AS_TAB}" class="seg-btn ${k === AS_TAB ? "on" : ""}" data-astab="${k}">${label}<span class="seg-n">${n}</span></button>`).join("")}</div>
      <select id="as-pick" aria-label="Kind of asset">${tabs.map(([k, label, n]) => `<option value="${k}" ${k === AS_TAB ? "selected" : ""}>${label} (${n})</option>`).join("")}</select></div>
    <div id="as-job" class="inline-job"></div><div id="as-body"></div>`;
  if (job) $("#as-job").replaceWith(job);
  const open = (k) => { if (k !== AS_TAB) AS_Q = ""; AS_TAB = k; if (location.hash !== "#assets") history.replaceState(null, "", "#assets"); pageAssets(); };
  $$("[data-astab]").forEach((x) => x.onclick = () => open(x.dataset.astab));
  $("#as-pick").onchange = (e) => open(e.target.value);
  const body = $("#as-body");
  if (AS_TAB === "stock") return assetsStock(body, stock);
  if (AS_TAB === "props") return assetsProps(body, props3d, "3d");
  if (AS_TAB === "sprites") return assetsProps(body, sprites, "sprite");
  if (AS_TAB === "imported") return assetsImported(body);
  if (AS_TAB === "actors") return assetsActors(body, actors);
  if (AS_TAB === "anims") return assetsAnims(body, anims);
  if (AS_TAB === "fx") return assetsFx(body, fx);
  A_TAB = AS_TAB === "sfx" ? "sfx" : "music";
  return A_TAB === "music" ? audioMusic(body) : audioSfx(body);
}

// the page's buttons, top right: More (a list of words, [label, run, {note, danger}]) and the one thing to do on this tab, [label, run]
function asDo(more, primary) {
  const at = $("#as-do"), list = (more || []).filter(Boolean);
  at.innerHTML = (list.length ? '<button class="ghost" id="as-more">More</button>' : "") + (primary ? `<button class="primary" id="as-new">${esc(primary[0])}</button>` : "");
  if (list.length) $("#as-more", at).onclick = () => wordMenu("More", list);
  if (primary) $("#as-new", at).onclick = guard(primary[1]);
}
// the search field and, beside it, what else narrows the list; `draw` gets called with every change
const asSearch = (what, extra = "") => `<div class="asset-toolbar"><div class="search"><span>🔍</span><input type="text" id="as-q" aria-label="Search ${what}" placeholder="Search ${what}…" value="${esc(AS_Q)}"></div>${extra}<span class="muted small" id="as-count"></span></div>`;
const asHas = (text) => AS_Q.toLowerCase().split(/\s+/).every((w) => text.toLowerCase().includes(w));
// a long list, a page of cards at a time: the search and the count are over all of it
function asGrid(key, list, total, card, none, bind, size = 60) {
  const pg = pageSlice(key, list, size), box = $("#as-list");
  $("#as-count").textContent = list.length === total ? "" : `${list.length} of ${total}`;
  box.innerHTML = `${pagerHtml(key, pg, list.length)}<div class="asset-grid">${pg.items.map(card).join("") || `<div class="empty"><p>${total ? "Nothing matches." : none}</p></div>`}</div>${pagerHtml(key, pg, list.length, true)}`;
  bindPager(key, () => asGrid(key, list, total, card, none, bind, size), box);
  bind(box);
}
const asCards = (box, open) => $$("[data-card]", box).forEach((c) => { c.onclick = () => open(c.dataset.card); c.onkeydown = (e) => { if (e.key === "Enter" && e.target === c) open(c.dataset.card); }; });
const asCard = (id, name, pic, note = "", mark = "") => `<div class="asset-card" data-card="${esc(id)}" tabindex="0" role="button"><div class="asset-thumb checker">${pic ? `<img src="${esc(pic)}" alt="" loading="lazy">` : '<div class="asset-noimg"><small>No picture yet</small></div>'}${mark ? `<span class="badge-corner">${esc(mark)}</span>` : ""}</div>
    <div class="asset-info"><div class="asset-name">${esc(name)}</div>${note ? `<div class="muted small">${esc(note)}</div>` : ""}</div></div>`;

/* ---- animations (pipeline/animlib.py + animgen.py): made by the AI when a script asks for one, or here */
JOB_ICON.anim = "🕺";
let AN_TAB = "builtin";
async function assetsAnims(box, anims) {
  const own = anims.filter((a) => !a.builtin);
  const built = await api("GET", "/api/anims/builtin");
  if (!box.isConnected) return;
  const made = AN_TAB === "made", list = made ? own : built;
  const noGif = made ? own.filter((a) => !a.gif && !a.made_up) : built.filter((a) => a.needs_gif && !a.gif), madeUp = own.filter((a) => a.made_up);
  box.innerHTML = `${asSearch("animations", `<div class="seg as-seg">${[["builtin", "Built in", built.length], ["made", "Made for videos", own.length]].map(([k, label, n]) => `<button class="seg-btn ${AN_TAB === k ? "on" : ""}" data-antab="${k}" aria-pressed="${AN_TAB === k}">${label}<span class="seg-n">${n}</span></button>`).join("")}</div>`)}
    ${howHtml(made ? "<p>When a script asks for an action no built-in gesture covers, like <code>[salute]</code>, the AI makes it from poses that look right, and it's looked at before a video uses it. One to two minutes, then every video can use it again.</p><p>What the check didn't like isn't used, unless you say it looks right.</p>"
      : "<p>Scripts use a gesture by its name, <code>[shrug]</code>, or by another word for it. The studio also picks them from what she says. A new one is only made when none of these fits.</p>")}
    <div id="as-list"></div>`;
  $$("[data-antab]", box).forEach((x) => x.onclick = () => { AN_TAB = x.dataset.antab; assetsAnims(box, anims); });
  const state = (a) => (a.made_up ? "Never used: not an action" : a.verified ? "Looks right to you" : a.checked === false ? "Not used: the check didn't like it" : a.checked ? "" : "Not checked yet");
  const draw = () => asGrid("anims-" + AN_TAB, list.filter((a) => asHas(`${a.name.replace(/_/g, " ")} ${a.description} ${(a.words || []).join(" ")}`)), list.length,
    (a) => asCard(a.name, a.name.replace(/_/g, " "), a.gif || a.picture, made ? state(a) : ""), "None yet. They appear here when a script asks for one.",
    (el) => asCards(el, (name) => showAnim(list.find((a) => a.name === name))), 40);
  $("#as-q").oninput = (e) => { AS_Q = e.target.value; delete PAGER["anims-" + AN_TAB]; draw(); };
  draw();
  const back = (done, failed) => async (j) => {
    if (j.status === "done") toast(done); else jobFailed(j, failed);
    if (assetsOpen("anims")) await pageAssets();
  };
  asDo([
    noGif.length > 0 && [`Make the ${noGif.length} missing moving pictures`, async () => watchJob(await (made ? api("POST", "/api/anims/gifs", {}) : api("POST", "/api/anims/builtin_gifs", {})), $("#as-job"), back("The moving pictures are ready", "Not every moving picture could be made")), { note: "A few minutes" }],
    made && madeUp.length > 0 && [`Move ${madeUp.length} that aren't actions to the trash`, async () => {
      const r = await api("POST", "/api/anims/tidy", {});
      toast(`${r.moved.length} moved to the trash`);
      await pageAssets("anims");
    }, { note: madeUp.map((a) => a.name.replace(/_/g, " ")).join(", ") }],
    made && own.length > 0 && [`Move all ${own.length} made ones to the trash`, async () => {
      if (!(await uiConfirm("Built-in gestures are used first. One is made again only when nothing built in fits.", { title: `Move all ${own.length} made animations to the trash?`, ok: "🗑 Move them", danger: true }))) return;
      const r = await api("POST", "/api/anims/trash_made", {});
      toast(`${r.moved.length} moved to the trash`);
      await pageAssets("anims");
    }, { danger: true }],
  ], ["Make an animation", makeAnim]);
}

function makeAnim() {
  return openModal({ title: "Make an animation", body: `
      <label class="modal-field">What is it called?<input type="text" id="an-name" autofocus placeholder="e.g. salute"></label>
      <label class="modal-field">What does she do? (optional)<input type="text" id="an-desc" placeholder="e.g. salutes like a soldier, right hand to the forehead"></label>
      <p class="muted small">One to two minutes. Then a script can say it: <code>[salute]</code></p>`,
    buttons: [{ label: "Cancel", value: null }, { label: "Make it", primary: true, onClick: async (m) => {
      const name = $("#an-name", m).value.trim();
      if (!name) throw new Error("Give it a name first");
      const job = await api("POST", "/api/anims/make", { name, description: $("#an-desc", m).value.trim() });
      AN_TAB = "made";
      watchJob(job, $("#as-job"), async (j) => {
        if (j.status !== "done") return jobFailed(j, "The animation couldn't be made");
        toast("The animation is ready");
        if (assetsOpen("anims")) await pageAssets();
      });
    } }] });
}

// one animation: what it is, how a script says it; a made one can be renamed, judged and deleted
function showAnim(a) {
  const name = a.name.replace(/_/g, " "), again = () => pageAssets("anims");
  const about = a.builtin || !("checked" in a) ? "" : [a.made_up ? "It was made from a word that isn't an action, so it's never used." : a.verified ? "It looks right to you, so videos use it." : a.checked === false ? `Videos don't use it. The check said: ${(a.problem || "not sure").replace(/[.]?$/, ".")}` : a.checked ? "Checked, videos use it." : "Not checked yet.",
    a.score ? `The check gave it ${a.score} of 10.` : "", `${a.length} seconds${a.loop ? ", goes round and round" : ""}.`].filter(Boolean).join(" ");
  const own = "checked" in a && !a.builtin;
  return openModal({ title: name, wide: true, changed: false, body: `<div class="prop-edit"><div class="prop-big checker ${a.gif ? "fx-big" : ""}">${a.gif || a.picture ? `<img src="${esc(a.gif || a.picture)}" alt="">` : `<div class="asset-noimg"><small>${a.needs_gif === false ? "It moves her, or needs somebody beside her" : "No picture yet"}</small></div>`}</div>
      <div class="prop-form"><p>${esc(a.description || "")}</p><p>In a script: <code>[${esc(a.name)}]</code></p>${(a.words || []).length ? `<p class="muted">Also: ${a.words.map(esc).join(", ")}</p>` : ""}${about ? `<p class="muted">${esc(about)}</p>` : ""}
        ${a.gif && a.picture ? `<p><a href="${esc(a.picture)}" target="_blank">The picture that was checked</a></p>` : ""}</div></div>`,
    buttons: [...(own ? [
      { label: "🗑 Delete", danger: true, left: true, onClick: async () => {
        if (!(await uiConfirm("It goes to the trash.", { title: `Delete ${name}?`, ok: "🗑 Delete", danger: true }))) return false;
        await api("DELETE", `/api/anims/${encodeURIComponent(a.name)}`);
        toast(`${name} is in the trash`);
        await again();
      } },
      { label: "Rename", left: true, onClick: async () => {
        const next = await uiPrompt("Rename animation", { label: `The word scripts use for “${name}”. The old word keeps working.`, value: name, ok: "Rename" });
        if (!next || !next.trim()) return false;
        const r = await api("PUT", `/api/anims/${encodeURIComponent(a.name)}`, { rename: next.trim() });
        toast(`Scripts can say [${r.name}] now`);
        await again();
      } },
      { label: a.verified ? "Let the check decide again" : "It looks right, use it", left: true, onClick: async () => {
        await api("PUT", `/api/anims/${encodeURIComponent(a.name)}`, { verified: !a.verified });
        toast(a.verified ? "The check decides again" : "Videos use it now");
        await again();
      } }] : []), { label: "Close", value: null }] });
}

/* ---- props */
const propPic = (p) => p.made || (p.form === "sprite" ? p.sprite : p.preview3d);

// 🧊 Make it real 3D (propgen.make_real: a drawing -> TRELLIS 2 in ComfyUI -> the Made 3D pack); kinds = one prop or "all"
async function makeReal(p) {
  const all = !p, tab = AS_TAB;
  const job = await api("POST", all ? "/api/assets/props/make3d_all" : p.again ? `/api/assets/retry/${p.kind}` : `/api/assets/props/${p.kind}/make3d`, {});
  await openModal({ title: all ? "Making props real 3D…" : `Making ${titleCase(p.name)} real 3D…`,
    body: `<p class="muted small" style="margin-top:0">Each one is drawn, then made into a 3D model by TRELLIS 2 on your graphics card (about a minute each). You can close this - it carries on in the background.</p><div class="inline-job" data-mj></div>`,
    buttons: [{ label: "Close", primary: true }],
    onOpen: (m, close) => watchJob(job, $("[data-mj]", m), (j) => {
      if (j.status !== "done") jobFailed(j, all ? "Not every prop could be made real 3D" : `${titleCase(p.name)} couldn't be made real 3D`);
      else { toast(all ? "Props made real 3D" : `${titleCase(p.name)} is real 3D now`); close(); if (assetsOpen(tab)) pageAssets("props"); }
    }) });
}
function propCard(p) {
  const used = p.used_in.length;
  return `<div class="asset-card" data-prop="${esc(p.kind)}" tabindex="0" title="${esc(p.looks)}">
    <div class="asset-thumb checker">${propPic(p) ? `<img src="${esc(propPic(p))}" alt="${esc(p.name)}" loading="lazy">`
      : `<div class="asset-noimg"><span>${p.form === "3d" ? "🧊" : "🖼"}</span><small>${p.form === "3d" ? "3D model - picture after its next look check" : "not drawn yet"}</small></div>`}</div>
    <div class="asset-info">
      <div class="asset-name">${esc(titleCase(p.name))}</div>
      <div class="asset-meta">
        ${p.height ? `<span class="chip">↕ ${(+p.height).toFixed(p.height < 1 ? 2 : 1)} m</span>` : ""}
        <span class="chip">${ON_ICON[p.on] || p.on}</span>
        ${p.made ? `<span class="chip good" title="Made by TRELLIS 2 - in Assets → Imported → Made 3D">🧊 real 3D${p.made_unchecked ? " · not checked" : ""}</span>` : ""}
        ${p.verified ? `<span class="chip good" title="You checked it yourself - the AI's score doesn't count">✅ verified${p.look_score ? ` (AI: ${p.look_score}/10)` : ""}</span>`
          : p.look_score ? `<span class="chip ${p.checked === false ? "warn" : ""}" title="The picture model's look score">${p.checked === false ? "⚠" : "✓"} ${p.look_score}/10</span>` : ""}
        ${used ? `<span class="chip good">in ${used} set${used > 1 ? "s" : ""}</span>` : `<span class="chip dim">not in a set</span>`}
      </div>
    </div>
    <div class="asset-actions">
      <button data-pa="ver" data-on="${p.verified ? 1 : 0}" title="${p.verified ? "Undo: let the AI's look score decide again" : "It looks right to you: count it as passed whatever the AI scored"}">${p.verified ? "↩" : "✅"}</button>
      <button data-pa="edit" title="View & edit">✏️</button>
      ${p.form === "sprite" ? '<button data-pa="redraw" title="Draw it again">🎨</button>' : ""}
      ${p.can_make_real ? '<button data-pa="real" title="Make it a real 3D model (TRELLIS 2)">🧊</button>' : ""}
      <button data-pa="del" class="danger" title="Delete">🗑</button>
    </div></div>`;
}

/* ---- stock props (pipeline/stock_props.py): low-poly things built by hand in code for this studio - never made or
   changed by the AI or ComfyUI. Used with your imported models, before anything is made on demand. */
let ST_CAT = "all";
function assetsStock(box, stock) {
  const cats = [...new Set(stock.map((s) => s.category))].sort();
  if (ST_CAT !== "all" && !cats.includes(ST_CAT)) ST_CAT = "all";
  const nVar = stock.reduce((n, s) => n + Math.max(1, s.variants.length), 0);
  box.innerHTML = `${asSearch("stock props", `<select id="st-cat" aria-label="Kind of thing">${options(["all", ...cats], ST_CAT, { all: "Every kind" })}</select>`)}
    ${howHtml(`<p>${stock.length} low-poly things (${nVar} with their variants), built by hand for the studio. They come with it, and no AI changes them.</p><p>A line that names one brings it on: "a shiny old red alarm clock" is the alarm clock, in red. A colour word colours it, tiny, small and giant change its size, and other words pick a variant ("a sunset painting").</p>`)}
    <div id="as-list"></div>`;
  const draw = () => asGrid("stock", stock.filter((s) => (ST_CAT === "all" || s.category === ST_CAT) && asHas(`${s.name} ${s.words.join(" ")} ${s.category} ${s.variants.join(" ")}`)), stock.length,
    (s) => asCard(s.id, s.name, s.picture), "", (el) => asCards(el, (id) => showStock(stock.find((s) => s.id === id))));
  const again = () => { delete PAGER.stock; draw(); };
  $("#as-q").oninput = (e) => { AS_Q = e.target.value; again(); };
  $("#st-cat").onchange = (e) => { ST_CAT = e.target.value; again(); };
  draw();
}

function showStock(s) {
  const vs = s.variant_pictures.length ? s.variant_pictures : [{ name: "", picture: s.picture }];
  return openModal({ title: s.name, wide: vs.length > 3, buttons: [{ label: "Close", value: null }],
    body: `<p>Say it in a line: ${s.words.map((w) => `<b>${esc(w)}</b>`).join(", ")}.</p>
      <p class="muted small">${esc(s.category)}, ${(+s.height).toFixed(s.height < 1 ? 2 : 1)} m tall, stands on the ${esc(s.on)}. "A blue ${esc(s.words[0])}" makes it blue; tiny, small or giant changes its size.</p>
      ${vs.length > 1 ? `<p class="muted small">It has ${vs.length} variants. A word for one picks it ("${esc(vs[1].name.replace(/_/g, " "))} ${esc(s.words[0])}"), else the name decides, always the same way.</p>` : ""}
      <div class="asset-grid" style="margin-top:10px">${vs.map((v) => `<div class="asset-card"><div class="asset-thumb checker">${v.picture ? `<img src="${esc(v.picture)}" alt="${esc(v.name)}" loading="lazy">` : ""}</div>
        <div class="asset-info"><div class="asset-name">${esc(v.name ? v.name.replace(/_/g, " ") : s.name)}</div></div></div>`).join("")}</div>` });
}

function assetsProps(box, props, form) {
  const filters = { all: "All", unused: "Not in a set" };
  if (!filters[AS_FILTER]) AS_FILTER = "all";
  const keep = (p) => (!AS_Q || `${p.kind} ${p.looks}`.toLowerCase().includes(AS_Q.toLowerCase()))
    && (AS_FILTER === "all" || (AS_FILTER === "unused" && !p.used_in.length));
  const shapes = form === "3d" ? props.filter((p) => p.can_make_real).length : 0;
  box.innerHTML = `
    ${shapes ? `<div class="panel" style="display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-bottom:10px">
      <span style="flex:1">${shapes} prop${shapes > 1 ? "s are" : " is"} still built from simple shapes. TRELLIS 2 can make ${shapes > 1 ? "them" : "it"} real 3D models (about a minute each) - every set using ${shapes > 1 ? "them" : "it"} gets the new model.</span>
      <button class="primary" id="pr-real">🧊 Make ${shapes > 1 ? `all ${shapes}` : "it"} real 3D</button></div>` : ""}
    <div id="pr-again"></div>
    <div class="asset-toolbar">
      <div class="search"><span>🔍</span><input type="text" id="as-q" placeholder="Search ${form === "3d" ? "props" : "sprites"}…" value="${esc(AS_Q)}"></div>
      <div class="chips-row">${Object.entries(filters).map(([k, v]) => `<button class="chip-btn ${k === AS_FILTER ? "on" : ""}" data-af="${k}">${v}</button>`).join("")}</div>
      <span class="muted small" id="as-count"></span>
    </div>
    <div id="as-pager"></div><div class="asset-grid" id="as-grid"></div><div id="as-pager2"></div>
    <p class="muted small asset-foot">${form === "3d"
      ? "These props were made on demand when a set or script needed something your imported models and the stock props don't have, then reused. Each is looked at by the picture model."
      : "Sprites are flat 2D pictures drawn by ComfyUI. They're being phased out: nothing new is drawn unless you ask for it here."} Edits here apply to every set that uses it on its next render.</p>`;
  if (form === "3d") api("GET", "/api/assets/retry").then((names) => {       // models the picture model refused
    const at = $("#pr-again", box);
    if (!at || !names.length) return;
    at.innerHTML = `<div class="panel" style="margin-bottom:10px"><p class="muted small" style="margin-top:0">These 3D models didn't turn out recognisable, so videos use a simpler stand-in, or nothing when there is none. Tap one to try it again.</p>
      <div class="chips-row">${names.map((n) => `<button class="chip-btn" data-again="${esc(n)}">🧊 ${esc(titleCase(n.replace(/_/g, " ")))}</button>`).join("")}</div></div>`;
    $$("[data-again]", at).forEach((b) => { b.onclick = guard(() => makeReal({ kind: b.dataset.again, name: b.dataset.again.replace(/_/g, " "), again: true })); });
  }).catch(() => {});
  const draw = () => {
    const list = props.filter(keep);
    const pg = pageSlice("props-" + form, list, 60);        // 60 cards a page (production has hundreds)
    $("#as-count").textContent = `${list.length} of ${props.length}`;
    $("#as-pager").innerHTML = pagerHtml("props-" + form, pg, list.length);
    $("#as-pager2").innerHTML = pagerHtml("props-" + form, pg, list.length, true);
    bindPager("props-" + form, draw, box);
    $("#as-grid").innerHTML = pg.items.map(propCard).join("") || `<div class="empty"><div class="empty-ic">${form === "3d" ? "🧊" : "🖼"}</div><p>${props.length ? "Nothing matches."
      : form === "3d" ? "No 3D props yet - generate a set with an idea, or bring something into a script with +name." : "No sprites - every made prop is a 3D model so far."}</p></div>`;
    $$(".asset-card", $("#as-grid")).forEach((card) => {
      const p = props.find((x) => x.kind === card.dataset.prop);
      card.onclick = (e) => { if (!e.target.closest("button")) editProp(p); };
      card.onkeydown = (e) => { if (e.key === "Enter") editProp(p); };
      $("[data-pa=edit]", card).onclick = () => editProp(p);
      $("[data-pa=ver]", card).onclick = guard(async () => {
        const on = !p.verified;
        await api("PUT", `/api/assets/props/${encodeURIComponent(p.kind)}`, { verified: on });
        toast(on ? "Verified ✓ - it counts as looking right" : "Back to the AI's score");
        pageAssets(form === "sprite" ? "sprites" : "props");
      });
      if ($("[data-pa=redraw]", card)) $("[data-pa=redraw]", card).onclick = () => redrawProp(p);
      if ($("[data-pa=real]", card)) $("[data-pa=real]", card).onclick = guard(() => makeReal(p));
      $("[data-pa=del]", card).onclick = guard(() => deleteProp(p));
    });
  };
  if ($("#pr-real")) $("#pr-real").onclick = guard(async () => {
    if (!(await uiConfirm(`Make ${shapes} prop${shapes > 1 ? "s" : ""} real 3D? It runs in the background on your graphics card - about ${Math.max(1, Math.round(shapes * 1.3))} minute${shapes > 1 ? "s" : ""} in all. Each keeps its shapes, so you can switch one back.`, { title: "Make props real 3D", ok: "🧊 Make them" }))) return false;
    return makeReal(null);
  });
  $("#as-q").oninput = (e) => { AS_Q = e.target.value; PAGER["props-" + form] = 1; draw(); };
  $$("[data-af]").forEach((b) => b.onclick = () => { AS_FILTER = b.dataset.af; PAGER["props-" + form] = 1; $$("[data-af]").forEach((x) => x.classList.toggle("on", x === b)); draw(); });
  draw();
}

async function deleteProp(p) {
  const msg = p.used_in.length
    ? `“${titleCase(p.name)}” is used in ${p.used_in.length} set(s): ${p.used_in.map((s) => s.name).join(", ")}.\nThose sets keep their own copy, but new sets won't reuse it. It goes to the trash.`
    : `Remove “${titleCase(p.name)}” from the prop library? It goes to the trash.`;
  if (!(await uiConfirm(msg, { title: "Delete prop", ok: "🗑 Delete", danger: true }))) return false;
  await api("DELETE", `/api/props/${p.kind}`);
  toast(`Deleted ${titleCase(p.name)}`);
  pageAssets();
}

async function redrawProp(p, looks) {
  const desc = looks ?? await uiPrompt(`Redraw “${titleCase(p.name)}”`, { label: "Describe how it should look", value: p.looks, multiline: true, ok: "🎨 Redraw" });
  if (!desc) return false;
  const tab = AS_TAB;
  const job = await api("POST", `/api/assets/props/${p.kind}/redraw`, { looks: desc });
  await openModal({ title: `Drawing ${titleCase(p.name)}…`, body: `<div class="inline-job" data-rj></div>`,
    buttons: [{ label: "Close", primary: true }],
    onOpen: (m, close) => watchJob(job, $("[data-rj]", m), (j) => {
      if (j.status !== "done") jobFailed(j, `${titleCase(p.name)} couldn't be drawn again`);
      else { toast(`${titleCase(p.name)} redrawn`); close(); if (assetsOpen(tab)) pageAssets("sprites"); }      // a drawing makes it a 2D sprite
    }) });
}

function editProp(p) {
  const used = p.used_in.length ? p.used_in.map((s) => `<span class="chip">${esc(s.name)}</span>`).join("") : `<span class="muted small">Not used in a saved set yet.</span>`;
  return openModal({ title: titleCase(p.name), wide: true,
    body: `<div class="prop-edit">
      <div class="prop-big checker">${propPic(p) ? `<img src="${esc(propPic(p))}" alt="">` : `<div class="asset-noimg"><span>${p.form === "3d" ? "🧊" : "🖼"}</span><small>${p.form === "3d" ? "A 3D model built from shapes - its picture appears after its next look check." : "Not drawn yet - press 🎨 Redraw."}</small></div>`}</div>
      <div class="prop-form">
        <label class="modal-field">Name <span class="muted">(how it's shown here - sets that use it keep working)</span>
          <input type="text" data-f="name" maxlength="60" value="${esc(titleCase(p.name))}"></label>
        <label class="modal-field">Description <span class="muted">(what it looks like - used when it's drawn)</span>
          <textarea rows="3" data-f="looks">${esc(p.looks)}</textarea></label>
        <div class="row">
          <label class="modal-field">Height (m)<input type="number" step="0.05" min="0.05" max="12" data-f="height" value="${esc(p.height ?? "")}"></label>
          <label class="modal-field">Width (m)<input type="number" step="0.05" min="0.03" max="15" data-f="width" value="${esc(p.width ?? "")}" placeholder="auto"></label>
          <label class="modal-field">Sits on<select data-f="on">${options(["floor", "table", "wall"], p.on, ON_ICON)}</select></label>
        </div>
        <div class="modal-field"><span class="label">Used in</span><div class="chips-row">${used}</div></div>
        <p class="muted small">ID <code>${esc(p.kind)}</code> · ${p.form === "sprite" ? "🖼 2D sprite" : "🧊 3D model"} · ${p.parts} shape parts${p.created ? " · made " + ago(p.created) : ""}</p>
      </div></div>`,
    buttons: [
      { label: "🗑 Delete", danger: true, left: true, onClick: () => deleteProp(p) },
      ...(p.can_make_real ? [{ label: "🧊 Make it real 3D", left: true, onClick: () => makeReal(p) }] : []),
      ...(p.made ? [{ label: "↩ Use the shapes again", left: true, onClick: async () => {
        await api("PUT", `/api/assets/props/${p.kind}`, { form: "shapes" });
        toast(`${titleCase(p.name)} uses its shapes again (the real model stays in Made 3D)`); pageAssets("props"); } }] : []),
      ...(p.form === "sprite" ? [{ label: "🎨 Redraw", left: true, onClick: (m) => redrawProp(p, $("[data-f=looks]", m).value.trim() || p.looks) }] : []),
      ...(p.form === "sprite" && p.parts ? [{ label: "🧊 Use the 3D model", left: true, onClick: async () => {
        await api("PUT", `/api/assets/props/${p.kind}`, { form: "3d" });
        toast(`${titleCase(p.name)} is a 3D prop again`); pageAssets("props"); } }] : []),
      ...(p.form === "3d" && !p.explainer ? [{ label: "🖼 Make it a sprite", left: true, onClick: async (m) => {
        if (!(await uiConfirm("Draw it as a flat 2D picture instead of its 3D shapes? You can switch back any time.", { title: "Make it a sprite", ok: "🖼 Draw it" }))) return false;
        return redrawProp(p, $("[data-f=looks]", m).value.trim() || p.looks); } }] : []),
      { label: "Cancel", value: null },
      { label: "💾 Save", primary: true, onClick: async (m) => {
          const val = (k) => $(`[data-f=${k}]`, m).value;
          await api("PUT", `/api/assets/props/${p.kind}`, { name: val("name"), looks: val("looks"), height: val("height"), width: val("width"), on: val("on") });
          toast(`Saved ${titleCase(p.name)}`);
          pageAssets();
        } },
    ] });
}

/* ---- effects */
function fxCard(f) {
  return `<div class="asset-card fx-card" data-fx="${esc(f.name)}" tabindex="0">
    <div class="asset-thumb fx-thumb">${f.video ? `<video src="${esc(f.video)}" poster="${esc(f.poster || "")}" muted loop playsinline preload="none"></video>`
      : `<div class="asset-noimg"><span>✨</span><small>no preview yet</small></div>`}
      ${f.edited ? `<span class="badge-corner">edited</span>` : ""}</div>
    <div class="asset-info">
      <div class="asset-name">${esc(f.label)}</div>
      <div class="asset-meta"><span class="swatches">${f.colors.map((c) => `<i style="background:${esc(c)}"></i>`).join("")}</span>
        <span class="chip">${f.count} bits</span>${f.stale ? `<span class="chip warn" title="Changed since the preview was made">preview outdated</span>` : ""}</div>
      <div class="muted small mono">${esc(f.name)}</div>
    </div>
    <div class="asset-actions"><button data-fa="edit" title="Edit">✏️</button></div></div>`;
}

function assetsFx(box, fx) {
  const missing = fx.filter((f) => !f.video || f.stale).map((f) => f.name);
  box.innerHTML = `
    <div class="asset-toolbar">
      <p class="muted small" style="margin:0;flex:1">Effects play in shots that ask for them (<code>[rain]</code>, the shot's Effects picker) or by default in some sets. Tweak colours, amount, speed and size - every video uses your version.</p>
      <button id="fx-all">🎬 ${missing.length ? `Render ${missing.length} missing preview${missing.length > 1 ? "s" : ""}` : "Re-render all previews"}</button>
    </div>
    <div class="inline-job" id="fx-job"></div>
    <div class="asset-grid fx-grid">${fx.map(fxCard).join("")}</div>`;
  $$(".fx-card", box).forEach((card) => {
    const f = fx.find((x) => x.name === card.dataset.fx);
    const v = $("video", card);
    if (v) {
      card.onmouseenter = () => v.play().catch(() => {});
      card.onmouseleave = () => { v.pause(); };
    }
    card.onclick = (e) => { if (!e.target.closest("button") || e.target.closest("[data-fa]")) editFx(f); };
    card.onkeydown = (e) => { if (e.key === "Enter") editFx(f); };
  });
  // on phones there's no hover: play the clips that are on screen
  if ("IntersectionObserver" in window && matchMedia("(hover: none)").matches) {
    const io = new IntersectionObserver((es) => es.forEach((e) => e.isIntersecting ? e.target.play().catch(() => {}) : e.target.pause()), { threshold: 0.6 });
    $$(".fx-card video", box).forEach((v) => io.observe(v));
  }
  $("#fx-all").onclick = guard(async () => {
    const job = await api("POST", "/api/assets/fx/preview", { names: missing.length ? missing : [] });
    watchJob(job, $("#fx-job"), (j) => { if (j.status !== "done") return jobFailed(j, "The previews couldn't be made"); toast("Previews ready"); if (assetsOpen("fx")) pageAssets(); });
  });
}

function editFx(f) {
  const st = { colors: [...f.colors], amount: f.amount, speed: f.speed, size: f.size }, was = JSON.stringify(st);
  const slider = (k, label, help) => `<label class="modal-field">${label} <b class="mono" data-v="${k}">${(+st[k]).toFixed(2)}×</b>
      <input type="range" min="0.25" max="3" step="0.05" data-s="${k}" value="${st[k]}"><span class="muted small">${help}</span></label>`;
  const save = async (m, render) => {
    await api("PUT", `/api/assets/fx/${f.name}`, st);
    if (render) {
      const job = await api("POST", "/api/assets/fx/preview", { names: [f.name] });
      toast(`Saved - rendering a new ${f.label.toLowerCase()} preview`);
      AS_TAB = "fx"; await pageAssets();
      watchJob(job, $("#fx-job"), (j) => { if (j.status === "done" && assetsOpen("fx")) pageAssets(); });
    } else { toast(`Saved ${f.label}`); pageAssets(); }
  };
  return openModal({ title: `✨ ${f.label}`, wide: true, changed: () => JSON.stringify(st) !== was,
    body: `<div class="prop-edit">
      <div class="prop-big fx-big">${f.video ? `<video src="${esc(f.video)}" poster="${esc(f.poster || "")}" autoplay muted loop playsinline></video>` : `<div class="asset-noimg"><span>✨</span><small>No preview yet</small></div>`}</div>
      <div class="prop-form">
        <div class="modal-field"><span class="label">Colours</span><div class="color-list" data-colors></div></div>
        ${slider("amount", "Amount", "How many bits are in the air")}
        ${slider("speed", "Speed", "How fast they fall, rise or drift")}
        ${slider("size", "Size", "How big each bit is")}
        <p class="muted small">Previews show the saved version - use <b>Save &amp; preview</b> to see your change.</p>
      </div></div>`,
    buttons: [
      { label: "↺ Reset to default", left: true, onClick: async () => { await api("DELETE", `/api/assets/fx/${f.name}`); toast(`${f.label} reset`); pageAssets(); } },
      { label: "Cancel", value: null },
      { label: "💾 Save", onClick: (m) => save(m, false) },
      { label: "🎬 Save & preview", primary: true, onClick: (m) => save(m, true) },
    ],
    onOpen: (m) => {
      const drawColors = () => {
        const box = $("[data-colors]", m);
        box.innerHTML = st.colors.map((c, i) => `<span class="color-pill"><input type="color" value="${esc(c)}" data-ci="${i}"><button data-cx="${i}" title="Remove" ${st.colors.length < 2 ? "disabled" : ""}>✕</button></span>`).join("")
          + (st.colors.length < 8 ? `<button class="color-add" data-cadd title="Add a colour">＋</button>` : "");
        $$("[data-ci]", box).forEach((inp) => inp.oninput = () => { st.colors[+inp.dataset.ci] = inp.value; });
        $$("[data-cx]", box).forEach((b) => b.onclick = () => { st.colors.splice(+b.dataset.cx, 1); drawColors(); });
        const add = $("[data-cadd]", box);
        if (add) add.onclick = () => { st.colors.push(st.colors[st.colors.length - 1] || "#ffffff"); drawColors(); };
      };
      drawColors();
      $$("[data-s]", m).forEach((r) => r.oninput = () => { st[r.dataset.s] = +r.value; $(`[data-v=${r.dataset.s}]`, m).textContent = (+r.value).toFixed(2) + "×"; });
    } });
}

