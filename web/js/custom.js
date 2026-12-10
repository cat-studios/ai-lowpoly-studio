"use strict";
/* Low Poly Studio - Create page: the Custom Video popup (idea -> look -> music -> captions -> script -> scenes -> shots). */

/* ---- "Custom video": the whole Create page as a step-by-step popup, in the same card style as the random one.
   Order: idea → look & language → music & ambience → captions → script → scenes → shots → summary & render.
   The script comes before the scenes on purpose: it says where the story goes ([@ place]), the Scenes step
   reuses or makes those sets, and the shots are directed last, in the real sets (walks to their own places).
   The picks live in CS.wiz, so closing the popup and opening it again carries on where you were. */
const CW_STEPS = [
  { icon: "💡", name: "Idea" }, { icon: "🎨", name: "Look" }, { icon: "🎵", name: "Sound" }, { icon: "💬", name: "Captions" },
  { icon: "✍️", name: "Script" }, { icon: "🗺", name: "Scenes" }, { icon: "🎬", name: "Shots" }, { icon: "🚀", name: "Render" },
];
const CW_LEN = { short: ["⚡ Short", "about 20 seconds", 4, 5], medium: ["🎬 Medium", "about 40 seconds", 6, 8],
  long: ["🍿 Long", "about a minute", 10, 13] };
const CW_PLACES = { stay: ["📍 One place", "the whole video happens in one spot"],
  move: ["🗺 A little journey", "the story travels to 1-3 new places"], auto: ["🤖 Let the AI decide", "it moves only if the story needs it"] };
const CW_MOVE = new Set(["walk_to", "run_to", "sneak_to"]);

// what the shots were directed from - unchanged = the shots (and your edits to them) are kept
// 💬 the comment keyword (pipeline/igreply.py answers it on Instagram): the title's longest real word, in capitals
const CTA_GIFTS = { text: "only my message", facts: "the facts with sources", wallpaper: "a phone wallpaper (the cover)", gif: "the video as a GIF" };
const CTA_STOP = new Set("the a an and or of to in on at for with is are was were be you your my me i we it this that what why how when where who which do does did can could would should will if than then so just not no yes".split(" "));
function ctaWord(title) {
  const ws = (String(title || "").match(/[A-Za-z]+/g) || []).filter((w) => w.length >= 3 && !CTA_STOP.has(w.toLowerCase()));
  if (!ws.length) return "CAT";
  return ws.reduce((a, b) => (Math.min(b.length, 10) > Math.min(a.length, 10) ? b : a)).toUpperCase().slice(0, 16);
}
function ctaDefault() {
  const ig = (META.settings || {}).instagram || {};
  return { on: !!ig.cta_auto && Number(ig.cta_chance ?? 30) >= 100, word: "", gift: ig.cta_gift || "text", message: ig.cta_message || "" };
}
const cwKey = (W) => JSON.stringify([W.directScript, W.set, W.beats, W.template, W.castAI, W.co_stars, W.character]);
// an existing video opened from the Videos page: every step filled in, starting on the last one; it keeps its file
function cwFromEpisode(ep, id) {
  const caps = ep.captions || {};
  const W = { step: 7, max: 7, editId: id, template: ep.template || "what_if", title: ep.title || "", topic: "", ideas: [],
    character: typeof ep.character === "string" ? ep.character : "", co_stars: (ep.co_stars || []).map((c) => (typeof c === "string" ? c : c.id)),
    look: ep.look_preset || "", language: ep.language || "",
    music: ep.music === undefined ? "__default" : (ep.music || "__none"),
    ambience: ep.ambience === undefined ? "__default" : (ep.ambience || "__none"),
    cap: Number(caps.group) === 1 ? ((caps.cycle || []).length ? "one-colour" : "one-white") : "two-colour",
    beats: ep.shots.some((s) => s.beat_group != null), length: "medium", tone: "", places: "auto", note: "",
    script: ep.script || ep.shots.map((s) => s.line || "").join("\n"), start: ep.set, castAI: true, fresh: false,
    set: ep.set, shots: ep.shots, cast: ep.cast || {}, translations: ep.translations, scenes: null,
    setStyle: ep.set_style || META.settings.sets.style || "base",
    cta: ep.cta ? { on: true, word: ep.cta.word || "", gift: ep.cta.gift || "text", message: ep.cta.message || "" } : null };
  W.directScript = W.script;
  W.shotsFor = cwKey(W);
  return W;
}

function cwCards(list, cur, attr, cls = "") {   // list: [{v, label, sub, html}] -> tappable cards, the current one lit
  return `<div class="mw-cards cw-cards ${cls}">${list.map((c, k) => `<button class="mw-card cw-card ${String(c.v) === String(cur) ? "on" : ""}"
    data-${attr}="${esc(c.v)}" style="--d:${k}">${c.html || ""}<b>${esc(c.label)}</b>${c.sub ? `<small>${esc(c.sub)}</small>` : ""}</button>`).join("")}</div>`;
}

async function openCustomWizard() {
  const cat = META.catalog, tpls = cat.templates || [];
  const [music, sets] = await Promise.all([api("GET", "/api/music").catch(() => []), api("GET", "/api/sets").catch(() => setsCache)]);
  setsCache = sets;
  const setInfo = (id) => sets.find((s) => s.id === id) || { id, name: cat.sets[id]?.name || id };
  const fresh = () => ({ step: 0, max: 0, template: "what_if", autoKind: true, title: "", topic: "", ideas: [], character: "", co_stars: [], regulars: [],
    look: "", language: "", music: "__default", ambience: "__default", cap: capStyleOf(), beats: true, length: "medium",
    tone: "", places: "auto", note: "", script: "", start: "auto", castAI: true, fresh: false,
    setStyle: META.settings.sets.style || "base" });
  if (!CS.wiz) CS.wiz = fresh();
  if (CS.wizPreset) {                      // started from the Ideas page
    Object.assign(CS.wiz, fresh(), { template: CS.wizPreset.template, autoKind: !CS.wizPreset.template, title: CS.wizPreset.title, topic: CS.wizPreset.topic,
      idea: CS.wizPreset.idea });
    CS.wizPreset = null;
  }
  const W = CS.wiz;
  const tpl = () => tpls.find((t) => t.id === W.template) || tpls[0] || { tone: "funny", lines: [6, 8] };

  return openModal({
    title: "🪄 Make your own video", wide: true,
    body: `<div id="cw-box" class="mw-box cw-box"></div>`,
    buttons: [{ label: "Close (your picks are kept)", left: true, value: null }],
    onOpen: (m, close) => {
      const box = $("#cw-box", m);
      const frame = (q, inner, next = "Next →") => `<div class="mw-step cw-step">
        <div class="cw-trail">${CW_STEPS.map((s, k) => `<button class="cw-crumb ${k < W.step ? "done" : k === W.step ? "on" : ""}" data-goto="${k}"
          ${k > W.max ? "disabled" : ""} title="${esc(s.name)}"><span>${k < W.step ? "🐾" : s.icon}</span><em>${esc(s.name)}</em></button>`).join("")}</div>
        <h3><span class="cw-hi">${CW_STEPS[W.step].icon}</span> ${q}</h3>${inner}
        <div class="btns cw-nav">${W.step > 0 ? '<button id="cw-back">← Back</button>' : ""}
          ${next ? `<button class="primary" id="cw-next">${next}</button>` : ""}</div></div>`;
      const go = async (k) => { W.step = k; W.max = Math.max(W.max, k); m.querySelector(".modal-body").scrollTop = 0; await STEPS[k](); };
      const wire = (onNext) => {
        $$("[data-goto]", box).forEach((b) => b.onclick = () => go(Number(b.dataset.goto)));
        if ($("#cw-back", box)) $("#cw-back", box).onclick = () => go(W.step - 1);
        if ($("#cw-next", box)) $("#cw-next", box).onclick = guard(async (ev) => {
          const btn = ev.currentTarget;          // gone from the event after the first await
          if (onNext && (await onNext()) === false) return;
          sparkle(btn, ev);
          await go(W.step + 1);
        });
        $$(".cw-card, .chip-btn", box).forEach((b) => b.addEventListener("click", (ev) => sparkle(b, ev)));
      };
      const pick = (attr, fn) => $$(`[data-${attr}]`, box).forEach((b) => b.onclick = () => {
        $$(`[data-${attr}]`, box).forEach((x) => x.classList.toggle("on", x === b));
        fn(b.dataset[attr.replace(/-(\w)/g, (_, c) => c.toUpperCase())], b);
      });

      const STEPS = [
        // 1 - the idea: kind of video, title (or ideas), who's in it
        async () => {
          const others = META.characters.filter((c) => c !== (W.character || META.settings.active_character));
          W.regulars = W.regulars || [];
          const regs = await api("GET", "/api/actors").then((r) => r.actors.filter((a) => a.regular)).catch(() => []);
          W.regulars = W.regulars.filter((id) => regs.some((a) => a.id === id));      // one deleted since
          box.innerHTML = frame("What's your video about?", `
            <p class="cw-label">Kind of video</p>
            ${cwCards([{ v: "auto", label: "✨ Auto", sub: "picks the kind from your title - you can change it later" }], W.autoKind ? "auto" : "", "tpl", "four")}
            <details class="cw-more" ${W.autoKind ? "" : "open"}><summary>Pick it myself</summary>
            ${cwCards(tpls.map((t) => ({ v: t.id, label: `${t.icon} ${t.name}`, sub: t.about })), W.autoKind ? "" : W.template, "tpl", "four")}</details>
            <p class="cw-label">🔥 Trending ideas <span class="muted small">- tap one for titles about it (<a href="#ideas">all ideas</a>)</span></p>
            <div class="chips cw-trend" id="cw-trend"><span class="muted small">Looking…</span></div>
            <p class="cw-label">Title <span class="muted small">- the question at the top of the video</span></p>
            <input type="text" id="cw-title" class="cw-big" placeholder="What if a catgirl ran a bakery?" value="${esc(W.title)}">
            <div class="cw-row"><input type="text" id="cw-topic" placeholder="Stuck? A topic for ideas (optional): space, cooking…" value="${esc(W.topic)}">
              <button id="cw-ideas">✨ Give me ideas</button></div>
            <div class="chips cw-ideas" id="cw-chips">${W.ideas.map((t, k) => `<button class="chip-btn" data-idea="${k}" style="--d:${k}">${esc(t)}</button>`).join("")}</div>
            ${META.characters.length > 1 ? `<p class="cw-label">Starring</p><div class="chips">${META.characters.map((c) =>
              `<button class="chip-btn ${c === (W.character || META.settings.active_character) ? "on" : ""}" data-star="${esc(c)}">${esc(titleCase(c))}</button>`).join("")}</div>
              ${others.length ? `<p class="cw-label">Also in it <span class="muted small">- they talk too</span></p><div class="chips">${others.map((c) =>
              `<button class="chip-btn ${W.co_stars.includes(c) ? "on" : ""}" data-co="${esc(c)}">${esc(titleCase(c))}</button>`).join("")}</div>` : ""}` : ""}
            ${regs.length ? `<p class="cw-label">⭐ Regulars <span class="muted small">- people who come back: the script brings them in and they say their own lines - edit them in Assets → Actors</span></p>
              <div class="chips">${regs.map((a) => `<button class="chip-btn ${W.regulars.includes(a.id) ? "on" : ""}" data-reg="${esc(a.id)}" title="${esc([a.role, a.personality].filter(Boolean).join(" - "))}">${esc(a.name)}</button>`).join("")}</div>` : ""}
            ${W.max > 0 || W.title ? '<p style="text-align:right;margin:10px 0 0"><button id="cw-reset" class="ghost small-btn">↺ Start over</button></p>' : ""}`);
          if ($("#cw-reset", box)) $("#cw-reset", box).onclick = guard(async () => {
            if (!(await uiConfirm("Clear every pick and start a new video?", { title: "Start over", ok: "↺ Start over" }))) return;
            Object.assign(W, fresh()); W.scenes = W.shots = null; STEPS[0]();
          });
          wire(async () => {
            W.title = $("#cw-title", box).value.trim();
            if (!W.title) { toast("Give your video a title - or press ✨ Give me ideas", true); $("#cw-title", box).focus(); return false; }
            const key = JSON.stringify([W.title, W.co_stars.length > 0]);
            if (W.autoKind && W.kindFor !== key) {      // ✨ Auto: the kind from the title (rules first, then the AI)
              const r = await api("POST", "/api/ai/kind", { title: W.title, co_stars: W.co_stars });
              Object.assign(W, { template: r.template, kindWhy: r.why, kindFor: key, tone: "" });
            }
          });
          $("#cw-title", box).oninput = (e) => { W.title = e.target.value; };
          $("#cw-topic", box).oninput = (e) => { W.topic = e.target.value; };
          pick("tpl", (v) => { W.autoKind = v === "auto"; W.kindFor = ""; if (!W.autoKind) W.template = v; W.tone = ""; });
          const bindIdeas = () => $$("[data-idea]", box).forEach((b) => b.onclick = (ev) => {
            W.title = W.ideas[Number(b.dataset.idea)]; $("#cw-title", box).value = W.title; sparkle(b, ev);
          });
          bindIdeas();
          $("#cw-ideas", box).onclick = guard(async (e) => busy(e.currentTarget, "✨ Thinking…", async () => {
            const r = await api("POST", "/api/ai/titles", { theme: W.topic, character: W.character, model: CS.model, template: W.autoKind ? "" : W.template });
            W.ideas = r.titles || [];
            $("#cw-chips", box).innerHTML = W.ideas.map((t, k) => `<button class="chip-btn cw-deal" data-idea="${k}" style="--d:${k}">${esc(t)}</button>`).join("");
            bindIdeas();
          }));
          api("GET", "/api/ideas/fresh?n=6").then((r) => {           // today's trending ideas as cards
            const tb = $("#cw-trend", box);
            if (!tb) return;
            const list = r.ideas || [];
            tb.innerHTML = list.map((it, k) => `<button class="chip-btn cw-deal ${W.idea === it.id ? "on" : ""}" data-tidea="${k}" style="--d:${k}" title="${esc(it.angle || "")}">${tplOf(it.template).icon || "🔥"} ${esc(it.topic)}</button>`).join("")
              || '<span class="muted small">None yet - they arrive within a minute (or add your own on the Ideas page).</span>';
            $$("[data-tidea]", tb).forEach((b) => b.onclick = (ev) => {
              const it = list[Number(b.dataset.tidea)];
              sparkle(b, ev);
              Object.assign(W, { topic: it.topic + (it.angle ? ` - ${it.angle}` : ""), template: it.template || W.template, autoKind: W.autoKind && !it.template, idea: it.id });
              STEPS[0]().then(() => $("#cw-ideas", box)?.click());
            });
          }).catch(() => { const tb = $("#cw-trend", box); if (tb) tb.innerHTML = ""; });
          $$("[data-star]", box).forEach((b) => b.onclick = () => {
            W.character = b.dataset.star === META.settings.active_character ? "" : b.dataset.star;
            W.co_stars = W.co_stars.filter((c) => c !== b.dataset.star);
            STEPS[0]();
          });
          $$("[data-reg]", box).forEach((b) => b.onclick = () => {
            const id = b.dataset.reg;
            W.regulars = W.regulars.includes(id) ? W.regulars.filter((x) => x !== id) : [...W.regulars, id];
            b.classList.toggle("on", W.regulars.includes(id));
          });
          $$("[data-co]", box).forEach((b) => b.onclick = () => {
            const c = b.dataset.co;
            W.co_stars = W.co_stars.includes(c) ? W.co_stars.filter((x) => x !== c) : [...W.co_stars, c];
            b.classList.toggle("on", W.co_stars.includes(c));
          });
          if (!W.title) $("#cw-title", box).focus();
        },
        // 2 - look (the filter on top) and the language it's spoken in
        async () => {
          const langs = cat.languages || {};
          box.innerHTML = frame("How should it look?", `
            <p class="cw-label">Look <span class="muted small">- the retro filter over the whole video</span></p>
            ${cwCards([{ v: "", label: "⭐ My usual look", sub: META.settings.look_preset || "from Settings" },
              ...Object.keys(META.presets).map((p) => ({ v: p, label: "🎞 " + p }))], W.look, "look", "four")}
            <p class="cw-label">Language <span class="muted small">- write in English, the video is voiced and captioned in this</span></p>
            ${cwCards([{ v: "", label: "🌐 My usual", sub: langName(META.settings.language) },
              ...Object.entries(langs).map(([k, v]) => ({ v: k, label: v }))], W.language, "lang", "four")}`);
          wire();
          pick("look", (v) => { W.look = v; });
          pick("lang", (v) => { W.language = v; });
        },
        // 3 - music and the background sound of the place
        async () => {
          const amb = Object.keys(META.sfx).filter((k) => META.sfx[k].kind === "ambience");
          const dm = META.settings.audio.default_music;
          box.innerHTML = frame("What does it sound like?", `
            <p class="cw-label">Music <span class="muted small">- quiet, under her voice</span></p>
            ${cwCards([{ v: "__default", label: "⭐ My usual", sub: dm ? dm.split("/").pop() : "no music" }, { v: "__none", label: "🔇 No music" },
              ...music.map((t) => ({ v: t.path, label: "🎵 " + t.name.replace(/\.\w+$/, "").replace(/[-_]+/g, " "),
                html: `<span class="cw-play" data-play="${esc(t.url)}" title="Listen">▶</span>` }))], W.music, "music", "four")}
            <p class="cw-label">Ambience <span class="muted small">- the sound of the place (birds, rain, a busy cafe…)</span></p>
            ${cwCards([{ v: "__default", label: "⭐ My usual", sub: META.settings.sfx.ambience || "off" }, { v: "auto", label: "🗺 Match each scene" },
              { v: "__none", label: "🔇 None" }, ...amb.map((k) => ({ v: k, label: "🌿 " + META.sfx[k].label.replace("Ambience: ", "") }))], W.ambience, "amb", "four")}
            <audio id="cw-audio" hidden></audio>`);
          wire(() => { $("#cw-audio", box).pause(); });
          pick("music", (v) => { W.music = v; });
          pick("amb", (v) => { W.ambience = v; });
          $$("[data-play]", box).forEach((p) => p.onclick = (ev) => {
            ev.stopPropagation();
            const a = $("#cw-audio", box);
            if (!a.paused && a.dataset.src === p.dataset.play) { a.pause(); p.textContent = "▶"; return; }
            $$("[data-play]", box).forEach((x) => { x.textContent = "▶"; });
            a.src = p.dataset.play; a.dataset.src = p.dataset.play; a.play().catch(() => {}); p.textContent = "⏸";
          });
        },
        // 4 - captions, shown as they'll look
        async () => {
          const demo = (k) => { const s = CAP_STYLES[k].caps, words = ["WHAT", "IF", "CATS"];
            return `<span class="cw-capdemo">${words.slice(0, s.group === 1 ? 1 : 2).map((w, i) =>
              `<span style="color:${(s.cycle || [])[i] || "#fff"};${s.outline ? "text-shadow:0 0 2px #000,0 0 2px #000,0 0 3px #000" : ""}">${w}</span>`).join(" ")}</span>`; };
          box.innerHTML = frame("How do the words appear?", `
            <p class="cw-label">Caption style</p>
            ${cwCards(Object.entries(CAP_STYLES).map(([k, v]) => ({ v: k, label: v.label, html: demo(k) })), W.cap, "cap")}
            <p class="cw-label">Pace</p>
            ${cwCards([{ v: "1", label: "⚡ Quick cuts", sub: "a new camera angle every few words (like most Reels)" },
              { v: "0", label: "🎥 One shot per line", sub: "calmer, longer shots" }], W.beats ? "1" : "0", "beats")}`);
          wire();
          pick("cap", (v) => { W.cap = v; });
          pick("beats", (v) => { W.beats = v === "1"; });
        },
        // 5 - the script: written by the AI (and editable) or typed by you; it also says where the story goes
        async () => {
          const t = tpl(), tone = W.tone || t.tone || "funny";
          box.innerHTML = frame("Let's write the script", `
            <p class="muted small">Kind of video: <b>${esc(`${t.icon || ""} ${t.name || W.template}`)}</b>${W.autoKind ? ` (✨ picked - ${esc(W.kindWhy || "from the title")})` : ""}
              <button class="ghost small-btn" id="cw-kind">Change</button></p>
            <div class="cw-two">
              <div><p class="cw-label">Length</p>${cwCards(Object.entries(CW_LEN).map(([k, v]) => ({ v: k, label: v[0], sub: v[1] })), W.length, "len", "three")}</div>
              <div><p class="cw-label">Places</p>${cwCards(Object.entries(CW_PLACES).map(([k, v]) => ({ v: k, label: v[0], sub: v[1] })), W.places, "places", "three")}</div></div>
            <p class="cw-label">Vibe</p>
            <div class="chips">${[tone, ...TONES.filter((x) => x !== tone)].slice(0, 12).map((x) => `<button class="chip-btn ${x === tone ? "on" : ""}" data-tone="${esc(x)}">${esc(x)}</button>`).join("")}</div>
            <p class="cw-label">Anything the AI should know? <span class="muted small">(optional)</span></p>
            <input type="text" id="cw-note" placeholder="e.g. she's afraid of cucumbers; end with a twist" value="${esc(W.note)}">
            <details class="cw-more" ${W.cta && W.cta.on ? "open" : ""}><summary>💬 Comment keyword (Instagram auto-reply)</summary><div class="help-box">
              <label class="check"><input type="checkbox" id="cw-cta-on" ${W.cta && W.cta.on ? "checked" : ""}> End with "Comment <b>WORD</b> and I'll send you…" - everyone who comments the word gets a DM</label>
              <div class="row" style="margin:6px 0 0">
                <label style="flex:1">Word<input type="text" id="cw-cta-word" maxlength="16" placeholder="${esc(ctaWord(W.title))}" value="${esc((W.cta && W.cta.word) || "")}"></label>
                <label style="flex:1">They get<select id="cw-cta-gift">${Object.entries(CTA_GIFTS).map(([k, v]) => `<option value="${k}" ${(W.cta && W.cta.gift) === k ? "selected" : ""}>${esc(v)}</option>`).join("")}</select></label></div>
              <label>Your message in the DM <span class="muted small">(optional)</span><input type="text" id="cw-cta-msg" value="${esc((W.cta && W.cta.message) || "")}" placeholder="e.g. Here you go! Thanks for watching 🐾"></label>
              <p class="muted small" style="margin:4px 0 0">The wallpaper and GIF are sent as Zipline links (Settings → 📮 Posting). The end card shows COMMENT WORD too.</p></div></details>
            <div class="btns" style="justify-content:center;margin:12px 0 4px"><button id="cw-write" class="cw-magic-btn">✨ Write my script</button></div>
            <div id="cw-script-wrap" ${W.script ? "" : "hidden"}>
              <p class="cw-label">Your script <span class="muted small">- one line per moment. Change anything you like.
                <code>[brackets]</code> are directions, <code>[@ a place]</code> moves the story somewhere new.</span></p>
              <textarea id="cw-script" rows="9">${esc(W.script)}</textarea>
              <details class="cw-more"><summary>📖 Words you can use in [brackets]</summary><div class="help-box">
                <b>Camera:</b> ${Object.keys(cat.cameras).map((c) => `<code>${c}</code>`).join(" ")}<br>
                <b>Move:</b> ${Object.keys(cat.moves).map((c) => `<code>${c}</code>`).join(" ")}<br>
                <b>Action:</b> ${Object.keys(cat.anims).map((c) => `<code>${c}</code>`).join(" ")} - or any verb as <code>do:salute</code><br>
                <b>Expression:</b> ${cat.expressions.map((c) => `<code>${c}</code>`).join(" ")}<br>
                <b>Light</b> (from this line on): ${Object.keys(cat.lights || {}).map((c) => `<code>${c}</code>`).join(" ")}<br>
                <b>Who says it:</b> start the line with a name - <code>Mom: Lunch!</code> for someone brought in with <code>+mom</code>.<br>
                <b>New place:</b> <code>[@ on the moon]</code> - lasts until the next <code>@</code>. You choose the set for it in the next step.<br>
                <b>Cutaway</b> (show something while she talks): <code>[cutaway: a plane flying past]</code><br>
                <b>Show a model of something:</b> <code>[show: volcano]</code> <code>[show: volcano open]</code> <code>[show: off]</code><br>
                <b>Effects:</b> ${Object.keys(cat.particles || {}).map((c) => `<code>${c}</code>`).join(" ")}<br>
                <b>Others in the scene:</b> <code>[+mom enter]</code> <code>[+car crash_in from_left]</code> - verbs:
                  ${Object.keys(cat.cast_verbs || {}).map((c) => `<code>${c}</code>`).join(" ")}</div></details></div>
            <p class="muted small" id="cw-own" ${W.script ? "hidden" : ""}><a href="#" id="cw-self">…or write it yourself</a></p>`, "Next: the scenes →");
          const showBox = () => { $("#cw-script-wrap", box).hidden = false; $("#cw-own", box).hidden = true; };
          wire(() => {
            W.script = $("#cw-script", box).value.trim();
            if (!W.script) { toast("Write the script first - ✨ Write my script does it for you", true); return false; }
          });
          $("#cw-kind", box).onclick = () => go(0);
          pick("len", (v) => { W.length = v; });
          pick("places", (v) => { W.places = v; });
          pick("tone", (v) => { W.tone = v; });
          $("#cw-note", box).oninput = (e) => { W.note = e.target.value; };
          if (!W.cta) W.cta = ctaDefault();
          const ctaRead = () => { W.cta = { on: $("#cw-cta-on", box).checked, word: $("#cw-cta-word", box).value.trim().toUpperCase().replace(/[^A-Z0-9]/g, ""),
            gift: $("#cw-cta-gift", box).value, message: $("#cw-cta-msg", box).value.trim() }; };
          ["#cw-cta-on", "#cw-cta-word", "#cw-cta-gift", "#cw-cta-msg"].forEach((s) => { $(s, box).onchange = ctaRead; $(s, box).oninput = ctaRead; });
          $("#cw-script", box).oninput = (e) => { W.script = e.target.value; };
          $("#cw-self", box).onclick = (e) => { e.preventDefault(); showBox(); $("#cw-script", box).focus(); };
          $("#cw-write", box).onclick = guard(async (e) => {
            const btn = e.currentTarget;
            if (W.script.trim() && !(await uiConfirm("Write a new script? The one in the box is replaced.", { title: "New script", ok: "✨ Write a new one" }))) return;
            sparkle(btn, e);
            await busy(btn,"🪄 Writing… (about half a minute)", async () => {
              const [lo, hi] = CW_LEN[W.length].slice(2);
              const r = await api("POST", "/api/ai/script", { title: W.title, set: "auto", scene_policy: "reuse", character: W.character,
                model: CS.model, lines: lo + Math.floor(Math.random() * (hi - lo + 1)), tone: W.tone || tpl().tone, extra: W.note,
                co_stars: W.co_stars, regulars: W.regulars || [], template: W.template, scenes: W.places, brainrot: brainrotOn(),
                cta: W.cta && W.cta.on ? { word: W.cta.word, gift: W.cta.gift, message: W.cta.message } : null });
              W.script = r.script; W.start = r.set || "auto"; W.hookStyle = r.hook_style || "";
              if (r.cta) { W.cta.word = r.cta.word; $("#cw-cta-word", box).value = r.cta.word; }
              $("#cw-script", box).value = W.script; showBox();
              $("#cw-script", box).classList.add("cw-deal");
            });
          });
        },
        // 6 - scenes: every place the script needs, matched to your sets or made new
        async () => {
          if (!W.scenes || W.scenesFor !== W.script) {
            await mwMagic(box, "Finding the places in your script…");
            const r = await api("POST", "/api/scenes/plan", { script: W.script, set: W.start || "auto", title: W.title, template: W.template });
            W.scenes = r.scenes.map((s) => ({ ...s, choice: s.pick, idea: s.place }));
            W.scenesFor = W.script;
          }
          W.making = W.making || {};
          const card = (sc, i, id) => {
            const s = setInfo(id);
            return `<button class="mw-card cw-card cw-set ${sc.choice === id ? "on" : ""}" data-scene="${i}" data-set="${esc(id)}">
              ${s.preview ? `<img src="${esc(s.preview)}" alt="" loading="lazy">` : '<span class="cw-noimg">🏞</span>'}<b>${esc(s.name)}</b></button>`;
          };
          box.innerHTML = frame(W.scenes.length > 1 ? `Your story has ${W.scenes.length} places` : "Where does it happen?", `
            <p class="muted small" style="margin-top:-6px">Pick one of your sets for each place, or make a brand-new one.</p>
            ${W.scenes.some((sc) => String(sc.choice).startsWith("new:")) ? `<p class="cw-label">How new places are made</p>
              ${cwCards(Object.entries(META.catalog.set_styles || {}).map(([k, v]) => ({ v: k, label: v.split(" ")[0] + " " + ({ base: "Hand-built", palette: "Palette", judged: "Judged", classic: "Classic" }[k] || k),
                sub: v.split(" ").slice(1).join(" ") })), W.setStyle, "sstyle", "four")}` : ""}
            ${W.scenes.map((sc, i) => {
              const isNew = String(sc.choice).startsWith("new:"), line = (W.script.split("\n")[sc.line] || "").replace(/\[[^\]]*\]\s*/g, "");
              return `<div class="cw-scene" style="--d:${i}">
                <div class="cw-scene-h"><b>${i === 0 ? "🎬 It starts in" : `➡ Then, scene ${i + 1}`}</b> <span>“${esc(sc.place)}”</span>
                  ${i > 0 && line ? `<em class="muted small">at “${esc(line.slice(0, 60))}${line.length > 60 ? "…" : ""}”</em>` : ""}</div>
                <div class="cw-sets">${sc.options.map((id) => card(sc, i, id)).join("")}
                  <button class="mw-card cw-card cw-set cw-newset ${isNew ? "on" : ""}" data-scene="${i}" data-set="new"><span class="cw-noimg">✨</span><b>Make a new one</b></button></div>
                <div class="cw-row"><select data-other="${i}"><option value="">📚 …or pick any of my sets</option>${options(sets.map((s) => s.id), "", Object.fromEntries(sets.map((s) => [s.id, s.name])))}</select></div>
                ${isNew ? `<div class="cw-new"><label>Describe the new place<input type="text" data-idea-of="${i}" value="${esc(sc.idea)}"></label>
                  <div class="cw-row"><button data-make="${i}" ${W.making[i] ? "disabled" : ""}>${W.making[i] ? "🪄 Making it…" : "🪄 Make it now (a few minutes)"}</button>
                    <span class="muted small">or leave it - it's made when the video renders</span></div>
                  <div class="inline-job" id="cw-job${i}"></div></div>` : ""}</div>`;
            }).join("")}`, "Next: direct the shots →");
          wire(() => {
            if (Object.values(W.making).some(Boolean)) { toast("A new set is still being made - wait for it to finish (or pick another set)", true); return false; }
            // the script now names the exact sets: "[@ on the moon]" -> "[@ moon_base_1234]" / "[@ new:on the moon]"
            const lines = W.script.split("\n");
            for (const sc of W.scenes.slice(1)) {
              lines[sc.line] = lines[sc.line].replace(/^(\s*\[[^\]]*?)@\s*[^,\]]+/, (_, h) => `${h}@ ${sc.choice}`);
            }
            W.directScript = lines.join("\n");
            W.set = W.scenes[0].choice;
          });
          pick("sstyle", (v) => { W.setStyle = v; });
          $$("[data-set]", box).forEach((b) => b.onclick = () => {
            const sc = W.scenes[Number(b.dataset.scene)];
            sc.choice = b.dataset.set === "new" ? "new:" + (sc.idea || sc.place) : b.dataset.set;
            STEPS[5]();
          });
          $$("[data-other]", box).forEach((s) => s.onchange = () => {
            if (!s.value) return;
            const sc = W.scenes[Number(s.dataset.other)];
            if (!sc.options.includes(s.value)) sc.options = [s.value, ...sc.options].slice(0, 3);
            sc.choice = s.value; STEPS[5]();
          });
          $$("[data-idea-of]", box).forEach((inp) => inp.oninput = () => {
            const sc = W.scenes[Number(inp.dataset.ideaOf)];
            sc.idea = inp.value; sc.choice = "new:" + (inp.value.trim() || sc.place);
          });
          $$("[data-make]", box).forEach((b) => b.onclick = guard(async () => {
            const i = Number(b.dataset.make), sc = W.scenes[i];
            W.making[i] = true; b.disabled = true; b.textContent = "🪄 Making it…";
            const job = await api("POST", "/api/sets/generate", { idea: `${sc.idea || sc.place}. ${W.title}`.slice(0, 300), where: "", light: "", style: W.setStyle });
            watchJob(job, $(`#cw-job${i}`, box), guard(async (j) => {
              W.making[i] = false;
              if (j.status !== "done" || !j.result?.set) { toast("The set couldn't be made - see the log", true); if (W.step === 5) STEPS[5](); return; }
              await refreshMeta();
              const fresh = await api("GET", "/api/sets");
              sets.splice(0, sets.length, ...fresh); setsCache = sets;
              sc.options = [j.result.set, ...sc.options.filter((x) => x !== j.result.set)].slice(0, 3);
              sc.choice = j.result.set;
              toast(`✨ New set ready: ${setInfo(j.result.set).name}`);
              if (W.step === 5) STEPS[5]();
            }));
          }));
        },
        // 7 - the shots, directed in the chosen sets; camera and action can be changed per shot
        async () => {
          const key = cwKey(W);
          if (!W.shots || W.shotsFor !== key) {
            await mwMagic(box, "Directing your shots…");
            const r = await api("POST", "/api/autodirect", { script: W.directScript, set: W.set, cast: {}, co_stars: W.co_stars,
              beat_words: W.beats ? 4 : 0, brainrot: brainrotOn(), cast_ai: W.castAI, character: W.character, scene_ai: false, title: W.title, template: W.template });
            W.shots = r.shots; W.start = r.start; W.cast = r.cast || {};
            if (r.co_stars) W.co_stars = r.co_stars;         // your characters the script names ("Rosie: ...")
            W.shotsFor = cwKey(W);
            for (const id of W.regulars || []) if (W.cast[id]) Object.assign(W.cast[id], { type: "person", actor: id });   // played by their own actor
            if (r.set) W.set = r.set;
          }
          // a guess before the voice exists: ~2.6 words a second plus a little air per shot
          const secs = Math.round(W.shots.reduce((a, s) => a + (s.duration || String(s.line || "").split(/\s+/).filter(Boolean).length / 2.6 + 0.5), 0));
          const cast = Object.keys(W.cast || {});
          let lastSet = null;
          box.innerHTML = frame(`${W.shots.length} shots, ready to roll`, `
            <p class="muted small" style="margin-top:-6px">About ${secs} s · ${new Set(W.shots.map((s) => s.set || W.set)).size} scene(s)
              ${cast.length ? ` · 🎭 also in it: ${cast.map((c) => esc(titleCase(c))).join(", ")}` : ""} - change any camera or action, or just carry on.</p>
            <div class="cw-shots">${W.shots.map((s, k) => {
              const sid = s.set || W.set, head = sid !== lastSet ? `<div class="cw-shot-set">🗺 ${esc(String(sid).startsWith("new:") ? "✨ " + sid.slice(4) : setInfo(sid).name)}</div>` : "";
              lastSet = sid;
              const anims = Object.keys(cat.anims).filter((a) => !CW_MOVE.has(a) || a === s.action);
              return `${head}<div class="cw-shot" style="--d:${Math.min(k, 12)}"><span class="cw-n">${k + 1}</span>
                <span class="cw-line">${s.cutaway ? `📷 <em>${esc(s.cutaway)}</em> - ` : ""}${esc(s.line || "…")}</span>
                <select data-cam="${k}" title="Camera">${options(Object.keys(cat.cameras), s.camera, Object.fromEntries(Object.keys(cat.cameras).map((c) => [c, "🎥 " + c])))}</select>
                <select data-act="${k}" title="What she does">${options(anims, s.action, Object.fromEntries(anims.map((a) => [a, "🏃 " + a.replace(/_/g, " ")])))}</select></div>`;
            }).join("")}</div>
            <details class="cw-more" id="cw-full"><summary>🔧 Fine-tune every detail - lines, moves, places, sounds, effects, light, who's in it</summary>
              <div id="cw-shots-full"></div><div id="cw-cast-full"></div>
              <div class="btns"><button id="cw-add-shot">+ Add a shot</button></div></details>
            <div class="cw-row" style="justify-content:center">
              <label class="check"><input type="checkbox" id="cw-cast" ${W.castAI ? "checked" : ""}> 🎭 Let the AI bring in people &amp; things the script mentions</label>
              <button id="cw-redirect">🔁 Direct again</button></div>`, "Next: check & render →");
          wire();
          // the full shot editor (the same one the old Create page had), working on the popup's own shots
          const tmp = { title: W.title, set: W.set, start: W.start, shots: W.shots, cast: W.cast, co_stars: W.co_stars,
            ...(W.character ? { character: W.character } : {}) };
          const drawFull = () => {
            const marks = cat.sets[W.set]?.marks || ["center", "front", "left", "right", "back"];
            const sync = () => { W.cast = tmp.cast || {}; drawCast($("#cw-cast-full", box), tmp, () => { W.cast = tmp.cast || {}; }); };
            drawShots($("#cw-shots-full", box), tmp, marks, sync);
            sync();
          };
          $("#cw-full", box).ontoggle = (e) => {
            $(".cw-shots", box).hidden = e.target.open;          // one editor at a time, so they can't disagree
            if (e.target.open) drawFull(); else STEPS[6]();
          };
          $("#cw-add-shot", box).onclick = () => { W.shots.push({ camera: "medium", action: "idle", expression: "neutral", line: "" }); drawFull(); };
          $$("[data-cam]", box).forEach((s) => s.onchange = () => { W.shots[Number(s.dataset.cam)].camera = s.value; });
          $$("[data-act]", box).forEach((s) => s.onchange = () => { const sh = W.shots[Number(s.dataset.act)]; sh.action = s.value; if (!CW_MOVE.has(s.value)) delete sh.to; });
          $("#cw-cast", box).onchange = (e) => { W.castAI = e.target.checked; };
          $("#cw-redirect", box).onclick = guard(async () => { W.shots = null; await STEPS[6](); });
        },
        // 8 - everything at a glance, then go
        async () => {
          const t = tpl(), scenes = W.scenes || [...new Set(W.shots.map((s) => s.set || W.set))].map((choice) => ({ choice }));
          const pill = (k, txt) => `<button class="cw-pill" data-goto="${k}">${txt}</button>`;
          const mus = W.music === "__default" ? "my usual music" : W.music === "__none" ? "no music" : W.music.split("/").pop();
          const amb = W.ambience === "__default" ? "usual ambience" : W.ambience === "__none" ? "no ambience" : W.ambience === "auto" ? "ambience per scene" : W.ambience;
          box.innerHTML = frame("Ready to render", `
            <div class="cw-sum-title">“${esc(W.title)}”</div>
            <div class="mw-sum cw-sum">
              ${pill(0, `${t.icon || "🎬"} ${esc(t.name || "")}`)}${pill(0, `⭐ ${esc(titleCase(W.character || META.settings.active_character))}${W.co_stars.length ? " + " + esc(W.co_stars.map(titleCase).join(", ")) : ""}${(W.regulars || []).length ? " + " + esc(W.regulars.map(titleCase).join(", ")) : ""}`)}
              ${pill(1, `🎨 ${esc(W.look || "usual look")}`)}${pill(1, `🌐 ${esc(langName(W.language || META.settings.language))}`)}
              ${pill(2, `🎵 ${esc(mus)}`)}${pill(2, `🌿 ${esc(amb)}`)}
              ${pill(3, `💬 ${esc(CAP_STYLES[W.cap]?.label || "")}`)}
              ${pill(4, `✍️ ${W.script.split("\n").filter((l) => l.trim()).length} lines`)}
              ${pill(5, `🗺 ${scenes.map((s) => esc(String(s.choice).startsWith("new:") ? "✨ " + s.choice.slice(4) : setInfo(s.choice).name)).join(" → ")}`)}
              ${pill(6, `🎬 ${W.shots.length} shots`)}</div>
            <p class="muted small" style="text-align:center">Tap anything above to change it. Rendering takes a few minutes${scenes.some((s) => String(s.choice).startsWith("new:")) ? " (plus a few for each new set)" : ""} - follow it at the top right.</p>
            <div class="cw-extras">
              <label class="check"><input type="checkbox" id="cw-fresh" ${W.fresh ? "checked" : ""}> 🎙 Record the voice lines again (new takes)</label>
              ${(W.language || META.settings.language || "en") !== "en" ? `<button id="cw-trans" class="small-btn">🌐 Check the ${esc(langName(W.language || META.settings.language))} translation</button>` : ""}</div>
            <div class="cw-who"><p class="cw-label">🎭 Who and what appears <span class="muted small">- what will play each one. Swap anything that won't look right before you render.</span></p>
              <div id="cw-cards" class="cw-cards"><span class="muted small">Looking…</span></div></div>
            <div class="cw-preview">
              <div class="muted small">Have a quick look first? Nothing new is made for these (new sets, props and moves show as stand-ins).</div>
              <div class="btns" style="justify-content:center">
                <button id="cw-sb" class="small-btn" title="One picture per shot, no voice - about a minute">👀 Storyboard</button>
                <button id="cw-rough" class="small-btn" title="A small moving video with the voice and captions, plain look - a few minutes">🎞 Rough preview</button></div>
              <div id="cw-prev-job"></div><div id="cw-prev"></div></div>
            <div class="cw-preview">
              <div class="muted small">Does it state facts? Check them on Wikipedia before you render (about half a minute per fact). The render reuses the result while the script stays the same.</div>
              <div class="btns" style="justify-content:center"><button id="cw-facts-go" class="small-btn">🔎 Check facts</button></div>
              <div id="cw-facts-job"></div><div id="cw-facts"></div></div>
            <div class="cw-go">
              <button id="cw-render" class="primary cw-render">▶ ${W.editId ? "Render again" : "Render the video"}</button>
              <div class="btns" style="justify-content:center"><button id="cw-save">💾 Save without rendering</button></div></div>`, "");
          wire();
          $("#cw-fresh", box).onchange = (e) => { W.fresh = e.target.checked; };
          const build = () => {
            const ep = { title: W.title, set: W.set, start: W.start, shots: W.shots, script: W.directScript, template: W.template,
              captions: { ...(CS.ep.captions || {}), ...CAP_STYLES[W.cap].caps } };
            if (W.character) ep.character = W.character;
            if (W.co_stars.length) ep.co_stars = W.co_stars;
            if (W.look) ep.look_preset = W.look; else ep.look_usual = true;   // "My usual look": no random look
            if (W.language) ep.language = W.language;
            if (brainrotOn()) ep.brainrot = true;               // 🧠 one word per caption at render
            if (W.hookStyle) ep.hook_style = W.hookStyle;        // the opening the writer was asked for (📊 Stats)
            if (W.cta && W.cta.on) ep.cta = { word: W.cta.word || ctaWord(W.title), gift: W.cta.gift || "text", message: W.cta.message || "" };
            if (W.music !== "__default") ep.music = W.music === "__none" ? "" : W.music;
            if (W.ambience !== "__default") ep.ambience = W.ambience === "__none" ? "" : W.ambience;
            const cast = JSON.parse(JSON.stringify(W.cast || {}));
            for (const [who, pick] of Object.entries(W.castPick || {})) {        // swaps from the "who appears" cards
              const base = cast[who] || { type: "thing", looks: pick.looks || who.replace(/_/g, " ") };
              delete base.model_id; delete base.form; delete base.generated;
              cast[who] = { ...base, ...pick.set };
              delete cast[who].looks_hint;
            }
            if (Object.keys(cast).length) ep.cast = cast;
            if (W.translations) ep.translations = W.translations;
            if (W.idea) ep.idea = W.idea;            // marks the idea used (Ideas page)
            if ((W.scenes || []).some((sc) => String(sc.choice).startsWith("new:"))) ep.set_style = W.setStyle;   // made at render
            return ep;
          };
          // a preview or a fact check saves the video first (the same file the real render then uses)
          const saveForCheck = async () => {
            if (!W.previewId && !W.editId) W.previewId = ((W.title || "episode").toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "").slice(0, 40) || "episode")
              + "_" + Date.now().toString(36).slice(-5);
            const id = W.editId || W.previewId;
            await api("PUT", `/api/episodes/${id}`, build());
            return id;
          };
          // 🔎 Check facts (pipeline/factcheck.py): each fact the video states, against Wikipedia
          const FACT_ICON = { supported: "✅", contradicted: "❌", unknown: "❔" };
          const factsHtml = (res) => {
            if (res.status !== "done") return `<p class="muted small">The check couldn't run: ${esc(res.error || res.status)}</p>`;
            if (!res.claims.length) return '<p class="muted small">No checkable facts in this script.</p>';
            const bad = res.claims.filter((c) => c.verdict === "contradicted").length;
            const fixBtn = res.fixed ? `<div class="btns" style="justify-content:center"><button id="cw-facts-fix" class="small-btn primary">✏ Use the fixed lines (${res.fixed})</button></div>` : "";
            return `<p class="small"><b>${bad ? `❌ ${bad} may be wrong` : "✅ Nothing contradicted"}</b> - ${res.claims.length} fact${res.claims.length > 1 ? "s" : ""} checked.${bad ? (res.fixed ? " The AI rewrote the wrong lines from Wikipedia - use them, or fix them yourself in the Script step." : " Fix a line in the Script step and check again.") : ""}</p>${fixBtn}
              <ul class="small" style="text-align:left;margin:4px 0;padding-left:18px">${res.claims.map((c) => `<li>${FACT_ICON[c.verdict] || "❔"} ${c.shot ? `<span class="muted">shot ${c.shot}:</span> ` : ""}${esc(c.claim)}
                ${c.note ? `<div class="muted">${esc(c.note)}</div>` : ""}${c.source ? `<a href="${esc(c.source)}" target="_blank" rel="noopener">source ↗</a>` : ""}</li>`).join("")}</ul>`;
          };
          const checkFacts = guard(async (e) => {
            const btnEl = e.currentTarget;
            btnEl.disabled = true;
            try {
              const id = await saveForCheck();
              const job = await api("POST", "/api/factcheck", { id, fix: true });
              $("#cw-facts", box).innerHTML = "";
              watchJob(job, $("#cw-facts-job", box), (j) => {
                btnEl.disabled = false;
                const out = $("#cw-facts", box);
                if (!out) return;                        // the popup moved on
                $("#cw-facts-job", box).innerHTML = "";
                out.innerHTML = factsHtml(j.status === "done" ? j.result : { status: "error", error: "see the log", claims: [] });
                const fb = $("#cw-facts-fix", box);
                if (fb) fb.onclick = () => {             // the fixed script; the shots are directed again from it
                  W.script = j.result.fixed_script;
                  toast("Fixed lines in - check the script, then go on as before");
                  go(CW_STEPS.findIndex((s) => s.name === "Script"));
                };
              });
            } catch (err) { btnEl.disabled = false; throw err; }
          });
          const preview = (kind) => guard(async (e) => {
            const btnEl = e.currentTarget;
            btnEl.disabled = true;
            try {
              const id = await saveForCheck();
              const job = await api("POST", "/api/preview", { id, kind });
              $("#cw-prev", box).innerHTML = "";
              watchJob(job, $("#cw-prev-job", box), async (j) => {
                btnEl.disabled = false;
                const out = $("#cw-prev", box);
                if (!out) return;                        // the popup moved on
                if (j.status !== "done") { toast("The preview failed - see the log", true); return; }
                $("#cw-prev-job", box).innerHTML = "";
                const t = "?t=" + Date.now();
                if (j.result.video) {
                  out.innerHTML = `<video class="cw-rough" src="${esc(j.result.video + t)}" controls playsinline autoplay></video>`;
                  return;
                }
                const sb = await api("GET", j.result.storyboard + t);
                out.innerHTML = `<div class="cw-board">${sb.shots.map((sh) => `<figure>
                  ${sh.image ? `<img src="${esc(j.result.base + sh.image + t)}" alt="Shot ${sh.n}" loading="lazy">` : `<div class="cw-noimg">?</div>`}
                  <figcaption><b>${sh.n}</b> <span class="muted">${esc([sh.camera, sh.action !== "idle" ? sh.action : "", sh.speaker].filter(Boolean).join(" · "))}</span><br>${esc(sh.line || (sh.cutaway ? "📷 " + sh.cutaway : "…"))}</figcaption></figure>`).join("")}</div>`;
              });
            } catch (err) { btnEl.disabled = false; throw err; }
          });
          // 🎭 the cards: what plays each cast member and cutaway (castcards.py), with swaps kept in W.castPick
          W.castPick = W.castPick || {};
          const drawCards = async () => {
            const el = $("#cw-cards", box);
            if (!el) return;
            let r;
            try { r = await api("POST", "/api/castcards", { episode: build() }); }
            catch (err) { el.innerHTML = `<span class="muted small">Couldn't look: ${esc(err.message)}</span>`; return; }
            if (!$("#cw-cards", box)) return;                       // the popup moved on
            if (!r.cards.length) { el.innerHTML = `<span class="muted small">Only ${esc(titleCase(W.character || META.settings.active_character))} - nobody and nothing else appears.</span>`; return; }
            const icon = { imported: "📦", actor: "🧍", body: "🧍", builtin: "🧱", library: "🧊", new: "✨", "?": "❔" };
            el.innerHTML = r.cards.map((c, k) => {
              const weak = c.score != null && c.score < 5;
              return `<div class="cw-whocard ${weak ? "weak" : ""}" data-k="${k}">
                <div class="cw-whopic checker">${c.picture ? `<img src="${esc(c.picture)}" alt="" loading="lazy">` : `<span>${icon[c.source] || "❔"}</span>`}</div>
                <div class="cw-whoinfo"><b>${esc(c.who.replace(/_/g, " "))}</b> ${c.cutaway ? '<span class="pill">📷 cutaway</span>' : ""}
                  <div class="small">${esc(c.label)}${c.score != null ? ` <span class="pill ${weak ? "bad" : "ok"}" title="How much it looked like itself in its check">${c.score}/10</span>` : ""}</div>
                  <div class="muted small">shot${c.shots.length === 1 ? "" : "s"} ${esc(c.shots.join(", ") || "-")}</div>
                  <div class="btns small-btns">
                    ${c.speaks && c.type === "person" ? `<button class="small-btn" data-cact="actor" title="Speaking people are played by your actors">🧍 One of my actors</button>`
                      : `<button class="small-btn" data-cact="model">📦 One of my models</button>`}
                    ${c.type !== "person" ? `<button class="small-btn" data-cact="new" title="The studio designs its own 3D model">🧊 Make a new 3D one</button>` : ""}
                    ${W.castPick[c.who] ? `<button class="small-btn ghost" data-cact="reset">↺ Let the studio choose</button>` : ""}</div></div></div>`;
            }).join("");
            $$(".cw-whocard", el).forEach((cardEl) => {
              const c = r.cards[Number(cardEl.dataset.k)];
              const setPick = (set) => { W.castPick[c.who] = { looks: c.looks, set }; drawCards(); };
              $$("[data-cact]", cardEl).forEach((btn) => btn.onclick = guard(async () => {
                const a = btn.dataset.cact;
                if (a === "reset") { delete W.castPick[c.who]; drawCards(); return; }
                if (a === "sprite") return setPick({ form: "sprite" });
                if (a === "new") return setPick({ generated: true });
                if (a === "actor") {
                  const id = await pickActor(c.actor);
                  if (id) setPick({ actor: id, type: "person" });
                  return;
                }
                const mid = await pickImportedModel(c.type === "person" ? "People" : "", c.who.replace(/_/g, " "));
                if (mid) setPick({ model_id: mid });
              }));
            });
          };
          drawCards();
          $("#cw-sb", box).onclick = preview("storyboard");
          $("#cw-rough", box).onclick = preview("rough");
          $("#cw-facts-go", box).onclick = checkFacts;
          const finish = (how) => {
            Object.assign(CS, { ep: build(), id: W.editId || W.previewId || "", keepId: !!W.editId,
              beats: W.beats, wiz: null });
            close({ how, fresh: W.fresh });
          };
          if ($("#cw-trans", box)) $("#cw-trans", box).onclick = guard(async (e) => {
            const ep = build();
            await checkTranslation(ep, e.currentTarget, () => { W.translations = ep.translations; });
          });
          $("#cw-render", box).onclick = (e) => { sparkle(e.currentTarget, e); setTimeout(() => finish("render"), 250); };
          $("#cw-save", box).onclick = () => finish("save");
        },
      ];
      go(Math.min(W.step, W.max));
    },
  });
}

function showResult(video, sheet) {
  const box = $("#result");
  if (!box) return;
  if (!video) { box.innerHTML = ""; return; }
  box.innerHTML = `<video class="preview" src="${esc(video)}" controls playsinline></video>
    <div class="btns"><a class="btn" href="${esc(video.split("?")[0])}" download>⬇ Download mp4</a></div>
    ${sheet ? `<img class="sheet" src="${esc(sheet)}" alt="Shot sheet">` : ""}`;
}
