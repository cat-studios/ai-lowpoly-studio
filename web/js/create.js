"use strict";
/* Low Poly Studio - Create page: the four big buttons, Make a Series, the random-video cards. */

/* ------------------------------------------------------------------ CREATE */
let setsCache = [];
const blankEpisode = () => ({ title: "", set: "cafe", start: "door", shots: [] });
// the video being made: `ep` is the episode, `id` its file (empty = a new one), `keepId` = an existing video opened for
// editing keeps its file, `result` = the last finished video shown on the page
const CS = { id: "", ep: blankEpisode(), model: "", beats: true, keepId: false, result: null };
// caption looks: how many words show at once, the colour cycle, and the outline
const CAP_COLORS = ["#ffffff", "#f0e060", "#ff8fb8", "#8fe6ff"];
const CAP_STYLES = {
  "two-colour": { label: "Two words, each word a colour", caps: { group: 2, cycle: CAP_COLORS, outline: 0 } },
  "one-colour": { label: "One word, each word a colour", caps: { group: 1, cycle: CAP_COLORS, outline: 0 } },
  "one-white": { label: "One word, white with an outline", caps: { group: 1, cycle: [], outline: 2 } },
};
function capStyleOf() {
  const c = { ...(META?.settings?.captions || {}), ...(CS.ep.captions || {}) };
  if (Number(c.group) === 1) return (c.cycle || []).length ? "one-colour" : "one-white";
  return "two-colour";
}
const TONES = ["funny", "wholesome", "chaotic", "sarcastic", "dramatic", "spooky", "cute", "deadpan",
  "excited", "romantic", "nervous", "grumpy", "confused", "proud", "silly", "heartfelt", "mysterious", "motivational"];

// a new video's file name: the title + a short stamp (every new video is its own episode)
const episodeId = (title) => ((title || "episode").toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "").slice(0, 40) || "episode")
  + "_" + Date.now().toString(36).slice(-5);

const FACT_KINDS = new Set(["quick_facts", "myth_or_fact", "how_it_works", "deep_theory"]);   // factcheck.TEMPLATES
async function saveEpisode() {
  if (!CS.ep.shots.length) throw new Error("Add at least one shot (write a script and direct it)");
  if (!CS.id) CS.id = episodeId(CS.ep.title);
  await api("PUT", `/api/episodes/${CS.id}`, CS.ep);
  return CS.id;
}

// save, render, and show the video at the top of the Create page when it's done (resolves with the job)
async function renderEpisode({ fresh = false } = {}) {
  const id = await saveEpisode();
  const job = await api("POST", "/api/render", { id, fresh_voice: !!fresh, reuse_frames: false });
  return new Promise((resolve, reject) => watchJob(job, $("#job"), (j) => {
    if (j.status !== "done") { toast("Render failed - see the log", true); return reject(new Error("render failed - see the log")); }
    CS.result = { video: j.result.video + "?t=" + Date.now(), sheet: j.result.sheet + "?t=" + Date.now() };
    showResult(CS.result.video, CS.result.sheet);
    toast("Video ready");
    resolve(j);
  }));
}

// script -> shots for CS.ep (the AI adds the cast and the scene changes)
async function directEpisode(script) {
  if (!script.trim()) throw new Error("Write a script first");
  const r = await api("POST", "/api/autodirect", { script, set: CS.ep.set, start: CS.ep.start, cast: CS.ep.cast || {},
    co_stars: CS.ep.co_stars || [], beat_words: CS.beats === false ? 0 : 4, brainrot: brainrotOn(), beat_sets: [],
    cast_ai: true, character: CS.ep.character || "", scene_ai: true, title: CS.ep.title, scene_policy: "reuse",
    template: CS.ep.template || "" });
  CS.ep.shots = r.shots; CS.ep.start = r.start; CS.ep.script = script;
  if (r.co_stars && r.co_stars.length) CS.ep.co_stars = r.co_stars;   // your characters the script names
  if (r.set && r.set !== CS.ep.set) CS.ep.set = r.set;
  if (r.cast && Object.keys(r.cast).length) CS.ep.cast = r.cast; else delete CS.ep.cast;
  return r;
}

async function pageCreate() {
  const setsList = await api("GET", "/api/sets");
  setsCache = setsList;
  for (const s of setsList) if (META.catalog.sets[s.id]) META.catalog.sets[s.id].preview = s.preview;
  app.innerHTML = `
  <section class="panel create-hero">
    <div class="hero-head">
      <div><h2 class="hero-title page-title">Create</h2>
        <p class="hero-sub">The studio writes the script, builds the set, voices every line and renders a vertical Reel</p></div>
      <label class="check brainrot-check" title="Short chaotic lines, fast cuts, one word at a time, with the words from Settings → Brain rot mode">
        <input type="checkbox" id="br-on" ${brainrotOn() ? "checked" : ""}> Brain rot mode</label>
    </div>
    <div class="hero-btns">
      <button id="make-all" class="hero-btn hb-main" style="--d:0"><span class="hb-ico">${pixelIcon("die")}</span><b>Make a Random Video</b>
        <small>Pick a few cards, the studio does the rest</small></button>
      <button id="make-series" class="hero-btn" style="--d:1"><span class="hb-ico">${pixelIcon("tv")}</span><b>Make a Series</b>
        <small>One idea, 1-4 episodes, each made and rendered</small></button>
      <button id="make-batch" class="hero-btn" style="--d:2"><span class="hb-ico">${pixelIcon("clap")}</span><b>Make a Batch</b>
        <small>Several ideas at once, one video each</small></button>
      <button id="make-custom" class="hero-btn" style="--d:3"><span class="hb-ico">${pixelIcon("wand")}</span><b>Custom Video</b>
        <small>Step by step: idea, look, script, scenes, shots</small></button>
    </div>
    <div class="hero-foot"><span id="make-status" class="muted small"></span></div>
    <div class="make-bar"><i id="make-fill"></i></div>
    <div class="inline-job" id="make-job"></div>
    <div id="job"></div>
    <div id="result" class="hero-result"></div>
  </section>`;
  if (CS.result) showResult(CS.result.video, CS.result.sheet);

  const waitJob = (job, box) => new Promise((resolve, reject) => watchJob(job, box, (j) =>
    (j.status === "done" && j.result?.set ? resolve(j) : reject(new Error("the scene could not be made - see the log")))));
  $("#make-series").onclick = guard(() => openSeriesDialog());
  // the step-by-step popup fills CS in (episode, file, voice), then it's saved or rendered here
  $("#make-custom").onclick = guard(async () => {
    const r = await openCustomWizard();
    if (!r) return;
    if (r.how === "render") await renderEpisode({ fresh: r.fresh });
    else { await saveEpisode(); toast("Saved ✓"); }
  });
  $("#br-on").onchange = (e) => { localStorage.setItem("lp_brainrot", e.target.checked ? "1" : "0"); toast(e.target.checked ? "Brain rot mode on" : "Brain rot mode off"); };
  if (CS.openWiz) { CS.openWiz = false; $("#make-custom").click(); }     // "Open in Custom Video" from the Videos page
  $("#make-batch").onclick = guard(() => openBatchPicker());
  $("#make-all").onclick = guard(async (e) => {
    const btnEl = e.currentTarget;
    const picks = await openMakeWizard();        // the cards: place, topic, vibe, guest, time, length + a note
    if (!picks) return;
    const panel = btnEl.closest(".panel");
    panel.classList.add("making");
    $("#make-fill").style.width = "4%";
    try { await busy(btnEl, "🎲 Making…", async () => {
    // the status line and the bar move on together: step n of 5 fills (n - 1) fifths and a bit more
    // you may be on another page by now (the render takes minutes), so every element may be gone
    const status = (t) => {
      const st = $("#make-status"), fill = $("#make-fill");
      if (st) st.textContent = t;
      const n = Number((t.match(/^(\d)\/5/) || [])[1]);
      if (n && fill) fill.style.width = ((n - 1) * 20 + 10) + "%";
      if (t.startsWith("Done") && fill) fill.style.width = "100%";
    };
    const pick = (a) => a[Math.floor(Math.random() * a.length)];
    // a new video every time (the last one's file is never reused)
    CS.ep = blankEpisode(); CS.id = ""; CS.keepId = false;
    status("1/5 Thinking up an idea…");
    const kind = (META.catalog.templates || []).find((t) => `${t.icon} ${t.name}` === picks.kind);
    CS.ep.template = kind?.id || "what_if";
    const tr = await api("POST", "/api/ai/titles", { theme: picks.topic, character: "", model: CS.model, template: CS.ep.template });
    if (!tr.titles?.length) throw new Error("No idea came back - try again");
    CS.ep.title = pick(tr.titles);
    // the length card picks the number of lines; music, ambience and look use their defaults, not a random pick
    // lines -> seconds: each line is ~4-5 s once split into beats (a 12-line "medium" video ran 60 s)
    const [lo, hi] = picks.length.startsWith("short") ? [4, 5] : picks.length.startsWith("long") ? [10, 13] : [6, 8];
    const lines = lo + Math.floor(Math.random() * (hi - lo + 1));
    const guest = picks.guest.startsWith("nobody") ? "" : `${picks.guest} shows up and plays a part (bring them in with +name). `;
    const when = /turning into/.test(picks.time) ? `Time: ${picks.time} - change the light along the way with [sunset], [night] or [dawn]. ` : `Time: ${picks.time}. `;
    const extra = `Place: ${picks.scene}. ${guest}${when}${picks.note ? "Also: " + picks.note : ""}`.trim();
    if (picks.idea) CS.ep.idea = picks.idea;
    status("2/5 Writing the script…");
    // the script is written for the picked place (the set is made after it) - not for whatever set was selected
    CS.ep.brainrot = brainrotOn();
    const r = await api("POST", "/api/ai/script", { title: CS.ep.title, set: "new:" + picks.scene, scene_policy: "reuse", character: "",
      model: CS.model, lines, tone: picks.tone, extra, co_stars: [], template: CS.ep.template, brainrot: brainrotOn(),
      cta: "auto" });                                         // a comment keyword when Settings -> 📸 Instagram says so
    if (r.hook_style) CS.ep.hook_style = r.hook_style;
    if (r.cta) CS.ep.cta = r.cta; else delete CS.ep.cta;        // the opening the writer was asked for (📊 Stats)
    if (r.set && !String(r.set).startsWith("new:")) {
      // a ready-made place (or a game map) fits the picked place: no new set (the server matched it)
      status("3/5 Using a ready-made place…");
      CS.ep.set = r.set;
      CS.ep.start = "front";
    } else {
    // the scene comes from the title and the script, not the other way round
    const idea = `${picks.scene}. ${CS.ep.title}. ${(r.lines || []).slice(0, 2).join(" ")}`.slice(0, 300);
    const firstLight = picks.time.split(/\W+/).map((w) => MW_LIGHT[w]).find(Boolean);       // the first light word
    // the set style is a random pick of the three (A hand-built base / B palette / C judged against the Cafe / Park)
    const setStyle = ["base", "palette", "judged"][Math.floor(Math.random() * 3)];
    status(`3/5 Making a scene that fits the script - ${(META.catalog.set_styles || {})[setStyle] || setStyle} (a few minutes)…`);
    CS.ep.set_style = setStyle;
    const done = await waitJob(await api("POST", "/api/sets/generate", { idea, where: "", light: firstLight || "", style: setStyle }), $("#make-job"));
    await refreshMeta();
    CS.ep.set = done.result.set;
    CS.ep.start = "front";
    }
    status("4/5 Directing the shots…");
    await directEpisode(r.script);
    if (FACT_KINDS.has(CS.ep.template || "")) {
      // nobody reads the check before a random video renders: wrong facts are rewritten first (as in batches)
      status("4/5 Checking the facts on Wikipedia…");
      const id = await saveEpisode();
      const job = await api("POST", "/api/factcheck", { id, fix: true });
      const fj = await new Promise((res) => watchJob(job, $("#make-job"), (j) => res(j.status === "done" ? j : null)));
      if (fj && fj.result && fj.result.fixed) {
        status(`4/5 ${fj.result.fixed} wrong fact${fj.result.fixed > 1 ? "s" : ""} fixed - directing again…`);
        await directEpisode(fj.result.fixed_script);
      }
    }
    status("5/5 Rendering the video (a few minutes)…");
    await renderEpisode();
    status("Done - the video is ready below.");
    }); } finally { panel.classList.remove("making"); }
  });
}

/* ---- "Make a series": one idea -> 1-4 episodes, made and queued to render by a server job (pipeline/series.py),
   so it carries on with the phone locked. */
async function openSeriesDialog(preset = {}) {
  const tpls = META.catalog.templates || [];
  let ideaId = preset.idea_id || "";
  const v = await openModal({
    title: "📺 Make a series", wide: true,
    body: `<p class="muted small" style="margin-top:0">One idea, a few episodes: each gets its own question as the title, a script that knows the other episodes, its own scene and shots, and is rendered one after another. They appear on the Videos page as they finish.</p>
      <label>The idea<input type="text" id="se-idea" value="${esc(preset.idea || "")}" placeholder="e.g. how the human body works, life in the deep sea, what if cats ruled the world"></label>
      <div class="chips" id="se-trend" style="margin-top:6px"></div>
      <div class="row" style="margin-top:8px">
        <label>Episodes<select id="se-n">${[1, 2, 3, 4].map((n) => `<option ${n === 3 ? "selected" : ""}>${n}</option>`).join("")}</select></label>
        <label style="flex:2">Kind of video<select id="se-tpl">${tpls.map((t) => `<option value="${t.id}">${t.icon} ${esc(t.name)}</option>`).join("")}</select></label>
        <label>Length<select id="se-len"><option value="short">Short (~20 s)</option><option value="medium" selected>Medium (~40 s)</option><option value="long">Long (~1 min)</option></select></label></div>
      <p class="muted small" id="se-about"></p>
      <label>Anything else? (optional)<input type="text" id="se-note" placeholder="e.g. she's scared of spiders; keep it cosy"></label>`,
    onOpen: (m) => {
      const about = () => { const t = tpls.find((x) => x.id === $("#se-tpl", m).value); $("#se-about", m).textContent = t ? t.about : ""; };
      if (preset.template) $("#se-tpl", m).value = preset.template;
      $("#se-tpl", m).onchange = about; about();
      $("#se-idea", m).oninput = () => { ideaId = ""; };
      api("GET", "/api/ideas/fresh?n=5").then((r) => {             // 🔥 trending ideas to start from
        const list = r.ideas || [], tb = $("#se-trend", m);
        if (!tb || !list.length) return;
        tb.innerHTML = '<span class="muted small">🔥 Trending:</span> ' + list.map((it, k) => `<button class="chip-btn" data-st="${k}" title="${esc(it.angle || "")}">${esc(it.topic)}</button>`).join("");
        $$("[data-st]", tb).forEach((b) => b.onclick = () => {
          const it = list[Number(b.dataset.st)];
          $("#se-idea", m).value = it.topic + (it.angle ? ` - ${it.angle}` : "");
          $("#se-tpl", m).value = it.template || $("#se-tpl", m).value; about();
          ideaId = it.id;
        });
      }).catch(() => {});
      $("#se-idea", m).focus();
    },
    buttons: [{ label: "Cancel", left: true, value: null },
      { label: "📺 Make the series", primary: true, onClick: (m) => {
        const idea = $("#se-idea", m).value.trim();
        if (!idea) { toast("Give the series an idea", true); return false; }
        return { idea, count: Number($("#se-n", m).value), template: $("#se-tpl", m).value, length: $("#se-len", m).value,
          note: $("#se-note", m).value.trim(), idea_id: ideaId };
      } }],
  });
  if (!v) return;
  const job = await api("POST", "/api/series", { ...v, character: $("#ep-char")?.value || "", model: CS.model, brainrot: brainrotOn() });
  toast(`Series started: ${v.count} episode${v.count > 1 ? "s" : ""} - follow it in the queue (top right)`);
  watchJob(job, $("#make-job"), (j) => toast(j.status === "done" ? "Series planned - the episodes are rendering one by one" : "The series failed - see the log", j.status !== "done"));
}

/* ---- "Make a whole video" wizard: a little magic show between steps, three random cards per step (re-roll for three
   more), then an optional note. The picks steer the title, the scene, the script and the light. */
const MW_STEPS_BASE = [
  { key: "scene", q: "Where does it happen?", icon: "📍", cards: [
    "a cozy cafe", "a haunted library", "a candy factory", "a busy train station", "a tropical beach", "a snowy mountain cabin",
    "a space station", "a giant kitchen", "a neon arcade", "a misty forest", "an underwater city", "a rooftop at night",
    "a school classroom", "a farm with a red barn", "a desert canyon", "a cloud kingdom in the sky", "a toy shop",
    "a museum after closing", "a bakery at dawn", "a pirate ship", "a bubble bath", "a laundromat", "a volcano island",
    "a supermarket", "a park in autumn", "a hospital waiting room", "a castle courtyard", "a tiny dollhouse",
    "a camping site by a lake", "a city street in the rain", "a greenhouse full of plants", "a bowling alley",
    "an old lighthouse", "a submarine", "the moon", "a music studio", "a bedroom at 3 am", "a zoo",
    "a neon tunnel", "a swirling trippy pattern void", "a psychedelic rainbow dreamscape"] },
  { key: "topic", q: "What's it about?", icon: "💡", cards: [
    "gravity", "dreams", "black holes", "why cats purr", "the deepest ocean", "time travel", "volcanoes", "the human brain",
    "lightning", "dinosaurs", "how plants eat", "the speed of light", "money", "sleep", "ants", "chocolate",
    "the moon landing", "rainbows", "earthquakes", "memory", "yawning", "the internet", "bees", "ice ages", "magnets",
    "hiccups", "the pyramids", "octopuses", "snowflakes", "the sun", "hair", "sneezing", "coffee", "sharks", "clouds",
    "robots", "taste buds", "fireflies", "the north pole", "music"] },
  { key: "tone", q: "What's the vibe?", icon: "🎭", cards: [
    "funny", "wholesome", "chaotic", "dramatic", "spooky", "cute", "deadpan", "excited", "mysterious", "silly",
    "heartfelt", "sarcastic", "nervous", "proud", "motivational", "grumpy"] },
  { key: "guest", q: "Who drops in?", icon: "🚪", cards: [
    "nobody - just her", "a mischievous dog", "her mom", "a lost robot", "a tiny dragon", "a grumpy pigeon", "a talking cactus",
    "a confused tourist", "a ghost", "a delivery driver", "a giant snail", "a pirate", "a scientist", "a sleepy bear",
    "an alien", "a chef", "a cow", "a mail truck", "a rubber duck", "a wizard"] },
  { key: "time", q: "When?", icon: "🌗", cards: [
    "a sunny day", "a golden sunset", "a starry night", "day turning into night", "a rainy evening", "a snowy morning",
    "a foggy dawn", "a stormy night", "night turning into dawn"] },
  { key: "length", q: "How long?", icon: "⏱", cards: ["short (about 20 s)", "medium (about 40 s)", "long (about a minute)"] },
];
// 🧠 Brain rot mode: the checkmark on the Create page (kept in this browser). Its words and pacing: Settings → Brain rot mode
const brainrotOn = () => localStorage.getItem("lp_brainrot") === "1";

const MW_LIGHT = { day: "day", sunny: "day", morning: "day", sunset: "sunset", golden: "sunset", evening: "sunset",
  night: "night", starry: "night", stormy: "night", dawn: "sunset", foggy: "sunset", rainy: "sunset", snowy: "day" };

function mwPick(list, n, not = []) {
  const pool = list.filter((x) => !not.includes(x));
  const out = [];
  while (out.length < n && pool.length) out.push(pool.splice(Math.floor(Math.random() * pool.length), 1)[0]);
  return out;
}

function mwMagic(box, text) {        // a short pause with a working ring between the popup's steps
  return new Promise((res) => {
    box.innerHTML = `<div class="mw-magic"><div class="mw-orbit"></div><p>${esc(text)}</p></div>`;
    setTimeout(res, matchMedia("(prefers-reduced-motion: reduce)").matches ? 150 : 600);
  });
}

async function openMakeWizard() {
  const picks = {};
  // today's ideas (Reddit first) join the topic cards (two of each three shown, marked 🔥)
  const trend = ((await api("GET", "/api/ideas/fresh?n=12").catch(() => ({ ideas: [] }))).ideas || []);
  const trendCards = trend.map((it) => "🔥 " + it.topic);
  // the kind of video comes first (templates: pacing and content - the look is the same for all)
  const MW_STEPS = [{ key: "kind", q: "What kind of video?", icon: "🎬",
    cards: (META.catalog.templates || []).map((t) => `${t.icon} ${t.name}`) }, ...MW_STEPS_BASE];
  return openModal({
    title: "🎲 Make a whole video", wide: true,
    body: `<div id="mw-box" class="mw-box"></div>`,
    buttons: [{ label: "Cancel", left: true, value: null }],
    onOpen: async (m, close) => {
      const box = $("#mw-box", m);
      const showStep = async (i) => {
        if (i >= MW_STEPS.length) return lastStep();
        const st = MW_STEPS[i];
        await mwMagic(box, i === 0 ? "Picking ideas…" : ["Dealing three cards…", "Picking the next cards…"][i % 2]);
        const deal = (not = []) => (st.key === "topic" && trendCards.length
          ? [...mwPick(trendCards, 2, not), ...mwPick(st.cards, 1, not)].sort(() => Math.random() - 0.5) : mwPick(st.cards, 3, not));
        let shown = deal();
        const draw = () => {
          box.innerHTML = `<div class="mw-step">
            <div class="mw-dots">${MW_STEPS.map((_, k) => `<i class="${k < i ? "done" : k === i ? "on" : ""}"></i>`).join("")}<i class="${i >= MW_STEPS.length ? "on" : ""}"></i></div>
            <h3>${st.icon} ${esc(st.q)}</h3>
            <div class="mw-cards">${shown.map((c, k) => `<button class="mw-card" data-mw="${k}" style="--d:${k}">${esc(c)}</button>`).join("")}</div>
            <div class="btns" style="justify-content:center"><button id="mw-roll">🎲 Three more</button>
              ${i > 0 ? '<button id="mw-back">← Back</button>' : ""}</div></div>`;
          $$("[data-mw]", box).forEach((b) => b.onclick = () => { picks[st.key] = shown[Number(b.dataset.mw)]; showStep(i + 1); });
          $("#mw-roll", box).onclick = () => { shown = deal(shown); draw(); };
          if (i > 0) $("#mw-back", box).onclick = () => showStep(i - 1);
        };
        draw();
      };
      const lastStep = async () => {
        await mwMagic(box, "Last step…");
        box.innerHTML = `<div class="mw-step">
          <div class="mw-dots">${MW_STEPS.map(() => '<i class="done"></i>').join("")}<i class="on"></i></div>
          <h3>Anything else <span class="muted small">(optional)</span></h3>
          <p class="mw-sum">${MW_STEPS.map((s) => `<span>${s.icon} ${esc(picks[s.key] || "")}</span>`).join("")}</p>
          <textarea id="mw-note" rows="3" placeholder="e.g. she's scared of the dark; end with a twist - or leave it empty"></textarea>
          <div class="btns" style="justify-content:center"><button id="mw-back">← Back</button>
            <button class="primary" id="mw-go">✨ Make my video</button></div></div>`;
        $("#mw-note", box).focus();
        $("#mw-back", box).onclick = () => showStep(MW_STEPS.length - 1);
        $("#mw-go", box).onclick = () => {
              const t = trend.find((it) => "🔥 " + it.topic === picks.topic);     // a trending card: its idea is used
              close({ ...picks, topic: t ? t.topic + (t.angle ? ` - ${t.angle}` : "") : picks.topic, idea: t?.id || "",
                note: $("#mw-note", box).value.trim() });
            };
      };
      showStep(0);
    },
  });
}

// Pressed buttons used to throw a burst of stars; the popups still call this, it does nothing now (unslop, 2026-12-08)
function sparkle() {}

// The Create page's four buttons each carry one tiny pixel-art picture (12 x 12, drawn crisp) - the page's one bit of colour
const PIXEL_PAL = { L: "#c9aed8", D: "#2a2430", W: "#f3ead8", P: "#ffb3cf", Y: "#e8c06a", B: "#8fb8de" };
const PIXEL_ART = {
  die: [".LLLLLLLLLL.", "LWWWWWWWWWWL", "LWDDWWWWDDWL", "LWDDWWWWDDWL", "LWWWWWWWWWWL", "LWWWWDDWWWWL",
        "LWWWWDDWWWWL", "LWWWWWWWWWWL", "LWDDWWWWDDWL", "LWDDWWWWDDWL", "LWWWWWWWWWWL", ".LLLLLLLLLL."],
  tv: ["...L....L...", "....L..L....", ".....LL.....", "LLLLLLLLLLLL", "LDDDDDDDDLLL", "LDBBBBBBDLYL",
       "LDBWBBBBDLLL", "LDBBBBBBDLYL", "LDBBBBBPDLLL", "LDDDDDDDDLLL", "LLLLLLLLLLLL", ".D........D."],
  clap: ["DWWDDWWDDWWD", "DWWDDWWDDWWD", "............", "LLLLLLLLLLLL", "LWWWWWWWWWWL", "LWDDDDDDDDWL",
         "LWWWWWWWWWWL", "LWDDDDDWWWWL", "LWWWWWWWWWWL", "LWDDDDDDDWWL", "LWWWWWWWWWWL", "LLLLLLLLLLLL"],
  wand: [".........Y..", "........YYY.", ".........Y..", ".....P......", "....PPP.....", ".....P..L...",
         ".......LD...", "......LD....", ".....LD.....", "....LD......", "...LD.......", "..WD........"],
};
function pixelIcon(name) {
  const rows = PIXEL_ART[name] || [];
  let rects = "";
  rows.forEach((row, y) => [...row].forEach((c, x) => {
    if (PIXEL_PAL[c]) rects += `<rect x="${x}" y="${y}" width="1" height="1" fill="${PIXEL_PAL[c]}"/>`;
  }));
  return `<svg class="px" viewBox="0 0 12 12" aria-hidden="true">${rects}</svg>`;
}
