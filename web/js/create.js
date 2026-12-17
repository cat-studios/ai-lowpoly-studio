"use strict";
/* Low Poly Studio - Create page = the video editor (web/js/videos.js editorPage, web/js/vtimeline.js) on a new or saved
   video, and its ✍ Script panel: the idea, the kind, who's in it, the AI writer, directing the shots, the fact check.
   Random videos and batches are made by 🌙 Auto-make (Settings) and the Ideas page; series were removed 2026-12-13. */

// `model` = the AI model asked for (empty = Settings'), `preset` = fields for the next new video (Ideas / Sets pages)
const CS = { model: "", preset: null };
const blankEpisode = () => ({ title: "", set: "auto", start: "front", shots: [], music: "" });   // no music: the platform's own is added when posting
const TONES = ["funny", "wholesome", "chaotic", "sarcastic", "dramatic", "spooky", "cute", "deadpan",
  "excited", "romantic", "nervous", "grumpy", "confused", "proud", "silly", "heartfelt", "mysterious", "motivational"];
const brainrotOn = () => localStorage.getItem("lp_brainrot") === "1";
// a new video's file name: the title + a short stamp (every new video is its own episode)
const episodeId = (title) => ((title || "episode").toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "").slice(0, 40) || "episode")
  + "_" + Date.now().toString(36).slice(-5);
const FACT_KINDS = new Set(["quick_facts", "myth_or_fact", "how_it_works", "deep_theory"]);   // factcheck.TEMPLATES

// Pressed buttons used to throw a burst of stars; some pages still call this, it does nothing now (unslop, 2026-12-08)
function sparkle() {}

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

/* ------------------------------------------------------------------ CREATE
   #create/<id> = that video, #create/new = a new one (CS.preset fills it in), #create = the last one you had open. */
async function pageCreate() {
  const arg = decodeURIComponent(location.hash.split("/")[1] || "");
  let id = arg === "new" ? "" : arg;
  if (!arg) {
    const last = localStorage.getItem("lp_edit");
    if (last && await api("GET", `/api/episodes/${last}`).then(() => true, () => false)) {
      id = last;
      history.replaceState(null, "", "#create/" + encodeURIComponent(id));
    }
  }
  const preset = arg === "new" && CS.preset ? CS.preset : null;
  CS.preset = null;
  app.innerHTML = '<div id="create-ed"></div>';
  await editorPage(id, $("#create-ed"), preset);
}

// 📂 Open: your videos and drafts, newest first
async function openEpisodePicker() {
  const list = await api("GET", "/api/episodes");
  const row = (e) => `<button class="ep-pick" data-ep="${esc(e.id)}"><b>${esc(e.title || e.id)}</b>
    <span class="muted small">${e.video ? "🎬 rendered" : "draft"} · ${e.shots} shot${e.shots === 1 ? "" : "s"} · ${esc(new Date(e.updated * 1000).toLocaleDateString())}</span></button>`;
  return openModal({
    title: "📂 Open a video", wide: true,
    body: `<input type="text" id="ep-q" placeholder="🔎 Search titles">
      <div class="chips" style="margin:8px 0"><button class="chip-btn on" data-epf="all">All</button><button class="chip-btn" data-epf="draft">Drafts</button><button class="chip-btn" data-epf="video">Rendered</button></div>
      <div id="ep-list" class="ep-list"></div>`,
    buttons: [{ label: "Close", value: null }],
    onOpen: (m, close) => {
      let f = "all";
      const draw = () => {
        const q = $("#ep-q", m).value.trim().toLowerCase();
        const shown = list.filter((e) => (f === "all" || (f === "video") === !!e.video) && (!q || `${e.title} ${e.id}`.toLowerCase().includes(q)));
        $("#ep-list", m).innerHTML = shown.slice(0, 150).map(row).join("") || '<p class="muted small">Nothing here.</p>';
        $$("[data-ep]", m).forEach((b) => b.onclick = () => { close(null); location.hash = "#create/" + encodeURIComponent(b.dataset.ep); });
      };
      $("#ep-q", m).oninput = draw;
      $$("[data-epf]", m).forEach((b) => b.onclick = () => { f = b.dataset.epf; $$("[data-epf]", m).forEach((x) => x.classList.toggle("on", x === b)); draw(); });
      draw();
      $("#ep-q", m).focus();
    },
  });
}

/* ---- ✍ Script panel: o = {ep, root, isNew, save, id(), redraw, undoPoint, directed, topic} */
const SP_LEN = { short: ["Short", "about 20 s", 4, 5], medium: ["Medium", "the kind's usual length"], long: ["Long", "about a minute", 10, 13] };
const SP_PLACES = { auto: "Let the AI decide", stay: "One place", move: "A little journey (1-3 places)" };
function scriptPanel(o) {
  const ep = o.ep;
  const S = { autoKind: !ep.template, kindWhy: "", topic: o.topic || "", length: "medium", tone: "", places: "auto",
    note: "", regulars: [], regs: null, facts: null, fix: "" };
  const tpls = () => META.catalog.templates || [];
  const tpl = () => tpls().find((t) => t.id === ep.template) || {};
  const opts = (pairs, cur) => pairs.map(([v, l]) => `<option value="${esc(v)}" ${String(v) === String(cur) ? "selected" : ""}>${esc(l)}</option>`).join("");
  const star = () => ep.character || META.settings.active_character;
  const titleBox = () => $("#ve-title", o.root);
  const setTitle = (t) => { ep.title = t; if (titleBox()) titleBox().value = t; };

  const factsHtml = () => {
    const r = S.facts;
    if (!r) return "";
    if (r.status !== "done") return `<p class="muted small">The check couldn't run: ${esc(r.error || r.status)}</p>`;
    if (!r.claims.length) return '<p class="muted small">No checkable facts in this script.</p>';
    const bad = r.claims.filter((c) => c.verdict === "contradicted").length;
    const icon = { supported: "✅", contradicted: "❌", unknown: "❔" };
    return `<p class="small"><b>${bad ? `❌ ${bad} may be wrong` : "✅ Nothing contradicted"}</b> - ${r.claims.length} checked.</p>
      ${r.fixed ? `<button data-sp="usefix" class="small-btn primary">✏ Use the fixed lines (${r.fixed})</button>` : ""}
      <ul class="small sp-facts">${r.claims.map((c) => `<li>${icon[c.verdict] || "❔"} ${esc(c.claim)}${c.note ? `<div class="muted">${esc(c.note)}</div>` : ""}${c.source ? ` <a href="${esc(c.source)}" target="_blank" rel="noopener">source ↗</a>` : ""}</li>`).join("")}</ul>`;
  };

  const html = () => {
    const cat = META.catalog, others = META.characters.filter((c) => c !== star());
    const kinds = [["", "✨ Auto - picked from the title"], ...tpls().map((t) => [t.id, `${t.icon || ""} ${t.name}`])];
    return `<div class="sp">
      <label class="sp-l">Kind of video <select data-sp="kind">${opts(kinds, S.autoKind ? "" : ep.template)}</select></label>
      ${S.autoKind && ep.template ? `<p class="muted small sp-why">✨ ${esc(`${tpl().icon || ""} ${tpl().name || ep.template}`)} - ${esc(S.kindWhy || "picked from the title")}</p>` : ""}
      ${S.topic ? `<p class="sp-idea small">💡 From the idea: <b>${esc(S.topic)}</b> <span class="muted">- the script follows it</span>
        <button class="ghost small-btn" data-sp="noidea" title="Don't use this idea">✕</button></p>` : ""}
      ${META.characters.length > 1 ? `<label class="sp-l">Starring <select data-sp="star">${opts(META.characters.map((c) => [c, titleCase(c)]), star())}</select></label>` : ""}
      ${others.length ? `<p class="sp-h">Also in it <span class="muted small">- they talk too</span></p><div class="chips">${others.map((c) =>
        `<button class="chip-btn ${(ep.co_stars || []).includes(c) ? "on" : ""}" data-sp-co="${esc(c)}">${esc(titleCase(c))}</button>`).join("")}</div>` : ""}
      ${S.regs && S.regs.length ? `<p class="sp-h">⭐ Regulars <span class="muted small">- they come in and say their own lines</span></p><div class="chips">${S.regs.map((a) =>
        `<button class="chip-btn ${S.regulars.includes(a.id) ? "on" : ""}" data-sp-reg="${esc(a.id)}">${esc(a.name)}</button>`).join("")}</div>` : ""}
      <div class="sp-grid">
        <label class="sp-l">Length <select data-sp="length">${opts(Object.entries(SP_LEN).map(([k, v]) => [k, `${v[0]} - ${v[1]}`]), S.length)}</select></label>
        <label class="sp-l">Places <select data-sp="places">${opts(Object.entries(SP_PLACES), S.places)}</select></label>
        <label class="sp-l">Vibe <select data-sp="tone">${opts([["", `The kind's own (${tpl().tone || "funny"})`], ...TONES.map((t) => [t, t])], S.tone)}</select></label></div>
      <label class="sp-l">Anything the AI should know? <input type="text" data-sp="note" placeholder="e.g. she's afraid of cucumbers" value="${esc(S.note)}"></label>
      <label class="check"><input type="checkbox" data-sp="brainrot" ${brainrotOn() ? "checked" : ""}> 🧠 Brain rot mode - slang, faster cuts, one word per caption</label>
      <div class="btns"><button data-sp="write" class="primary">✨ Write the script</button></div>
      <label class="sp-l">Script <span class="muted small">- one line per moment; <code>[brackets]</code> are directions</span>
        <textarea data-sp="script" rows="10" placeholder="Write it yourself, or ✨ Write the script">${esc(ep.script || "")}</textarea></label>
      <div data-sp-fix ${(ep.script || "").trim() ? "" : "hidden"}><label class="sp-l">What's wrong with it?
        <input type="text" data-sp="fixnote" placeholder="e.g. the ending doesn't land, less dragon - or empty: fix what doesn't follow" value="${esc(S.fix)}"></label>
        <div class="btns" style="margin-top:8px"><button data-sp="fix">🪄 Make it better</button></div></div>
      <details class="cw-more"><summary>📖 Words you can use in [brackets]</summary><div class="help-box small">
        <b>Camera:</b> ${Object.keys(cat.cameras).map((c) => `<code>${c}</code>`).join(" ")}<br>
        <b>Move:</b> ${Object.keys(cat.moves).map((c) => `<code>${c}</code>`).join(" ")}<br>
        <b>Action:</b> ${Object.keys(cat.anims).map((c) => `<code>${c}</code>`).join(" ")} - or any verb as <code>do:salute</code><br>
        <b>Expression:</b> ${cat.expressions.map((c) => `<code>${c}</code>`).join(" ")}<br>
        <b>Light</b> (from this line on): ${Object.keys(cat.lights || {}).map((c) => `<code>${c}</code>`).join(" ")}<br>
        <b>Who says it:</b> start the line with a name - <code>Mom: Lunch!</code> for someone brought in with <code>+mom</code>.<br>
        <b>New place:</b> <code>[@ on the moon]</code> - lasts until the next <code>@</code>.<br>
        <b>Cutaway:</b> <code>[cutaway: a plane flying past]</code> · <b>Model:</b> <code>[show: volcano]</code> <code>[show: volcano open]</code><br>
        <b>Effects:</b> ${Object.keys(cat.particles || {}).map((c) => `<code>${c}</code>`).join(" ")}<br>
        <b>Others:</b> <code>[+mom enter]</code> <code>[+car crash_in from_left]</code> - ${Object.keys(cat.cast_verbs || {}).map((c) => `<code>${c}</code>`).join(" ")}</div></details>
      <div class="btns"><button data-sp="direct" class="primary">🎬 Direct it - make the shots</button>
        ${FACT_KINDS.has(ep.template) ? '<button data-sp="facts">🔎 Check facts</button>' : ""}</div>
      ${ep.shots.length ? `<p class="muted small">Directing again replaces the ${ep.shots.length} shots - ↩ Undo brings them back.</p>` : ""}
      <div class="inline-job" id="sp-job"></div><div id="sp-facts">${factsHtml()}</div></div>`;
  };

  const kindFromTitle = async () => {        // ✨ Auto: the kind from the title (rules first, then the AI)
    if (!S.autoKind) return;
    const r = await api("POST", "/api/ai/kind", { title: ep.title, co_stars: ep.co_stars || [] });
    ep.template = r.template; S.kindWhy = r.why;
  };
  const needTitle = () => {
    ep.title = (titleBox()?.value || ep.title || "").trim();
    if (ep.title) return true;
    toast("Give the video a title first - the box at the top (✨ Ideas helps)", true);
    titleBox()?.focus();
    return false;
  };
  const makeShots = async (point = true) => {       // the script -> shots; point = false: the caller took the undo point
    const r = await api("POST", "/api/autodirect", { script: ep.script, set: ep.set || "auto", start: ep.start, cast: {},
      co_stars: ep.co_stars || [], beat_words: 4, brainrot: brainrotOn(), beat_sets: [], cast_ai: true, character: ep.character || "",
      scene_ai: true, title: ep.title, scene_policy: "reuse", template: ep.template || "" });
    if (point) o.undoPoint();
    const old = ep.shots, had = vzRuns(old).filter(([a]) => old[a].visual).length;
    ep.shots = r.shots; ep.start = r.start;
    const lost = had - vzCarry(old, ep.shots);                         // pictures stay with the lines that stayed the same
    if (r.set) ep.set = r.set;
    if (r.co_stars && r.co_stars.length) ep.co_stars = r.co_stars;      // your characters the script names
    const cast = r.cast || {};
    for (const id of S.regulars) if (cast[id]) Object.assign(cast[id], { type: "person", actor: id });   // played by their own actor
    if (Object.keys(cast).length) ep.cast = cast; else delete ep.cast;
    if (brainrotOn()) ep.brainrot = true; else delete ep.brainrot;
    o.directed();
    toast(`${ep.shots.length} shots - 👀 Storyboard for a quick look, 🎬 Render when it's right${lost ? `. ${lost} picture${lost === 1 ? "" : "s"} left out: the line changed` : ""}`);
  };
  const act = {
    noidea: async () => { S.topic = ""; delete ep.idea; o.redraw(); },
    write: async (b) => {
      if (!needTitle()) return;
      if ((ep.script || "").trim() && !(await uiConfirm("Write a new script? The one in the box is replaced.", { title: "New script", ok: "✨ Write a new one" }))) return;
      await busy(b, "✨ Writing… (about half a minute)", async () => {
        await kindFromTitle();
        const t = tpl(), L = SP_LEN[S.length], [lo, hi] = L[2] ? L.slice(2) : (t.lines || [6, 8]);
        const r = await api("POST", "/api/ai/script", { title: ep.title, set: "auto", scene_policy: "reuse", character: ep.character || "",
          model: CS.model, lines: lo + Math.floor(Math.random() * (hi - lo + 1)), tone: S.tone || t.tone || "funny",
          extra: [S.topic && `The video's angle: ${S.topic}.`, S.note].filter(Boolean).join(" "),   // the idea it came from
          co_stars: ep.co_stars || [], regulars: S.regulars, template: ep.template, scenes: S.places, brainrot: brainrotOn(),
          cta: ep.cta ? { word: ep.cta.word, gift: ep.cta.gift, message: ep.cta.message } : null });
        ep.script = r.script;
        if (r.set) ep.set = r.set;
        if (r.hook_style) ep.hook_style = r.hook_style;              // the opening the writer was asked for (📊 Stats)
        if (r.cta && ep.cta) ep.cta.word = r.cta.word;
        S.facts = null; o.redraw();
      });
    },
    direct: async (b) => {
      if (!needTitle()) return;
      if (!(ep.script || "").trim()) return toast("Write the script first - ✨ Write the script does it for you", true);
      await busy(b, "🎬 Directing…", async () => {
        await kindFromTitle();
        await makeShots();
      });
    },
    fix: async (b) => {                       // 🪄 the script rewritten with your note, then the shots again
      if (!needTitle()) return;
      await busy(b, "🪄 Rewriting…", async () => {
        const r = await api("POST", "/api/ai/fix", { title: ep.title, script: ep.script, note: S.fix, character: ep.character || "",
          co_stars: ep.co_stars || [], model: CS.model, template: ep.template || "" });
        o.undoPoint(true);
        ep.script = r.script; S.facts = null; S.fix = "";
        if (ep.shots.length) {
          const box = $('[data-sp="script"]', o.root);
          if (box) box.value = ep.script;
          b.innerHTML = "🎬 Directing…";
          try { await makeShots(false); } catch (e) { o.redraw(); throw e; }
          $('.vt-rail [data-panel="script"]', o.root)?.click();      // stay with the new script (directing opens ✏ Clip)
        } else { o.redraw(); toast("Rewritten - ↩ Undo brings the old script back"); }
      });
    },
    facts: async (b) => {
      if (!ep.shots.length) return toast("Direct it first - the check reads the shots", true);
      b.disabled = true;
      try {
        await o.save();
        const job = await api("POST", "/api/factcheck", { id: o.id(), fix: true });
        watchJob(job, $("#sp-job", o.root), (j) => {
          b.disabled = false;
          S.facts = j.status === "done" ? j.result : { status: "error", error: "Details shows why", claims: [] };
          o.redraw();
        });
      } catch (err) { b.disabled = false; throw err; }
    },
    usefix: async () => {
      ep.script = S.facts.fixed_script; S.facts = null;
      toast("Fixed lines in - check them, then 🎬 Direct it again");
      o.redraw();
    },
  };

  const bind = (box) => {
    if (S.regs === null) api("GET", "/api/actors").then((r) => { S.regs = r.actors.filter((a) => a.regular); }, () => { S.regs = []; }).then(o.redraw);
    box.oninput = (e) => {
      const k = e.target.dataset.sp;
      if (k === "script") { ep.script = e.target.value; $("[data-sp-fix]", box).hidden = !ep.script.trim(); }
      else if (k === "fixnote") S.fix = e.target.value;
      else if (k === "note") S.note = e.target.value;
    };
    box.onchange = (e) => {
      const el = e.target, k = el.dataset.sp;
      if (k === "kind") { S.autoKind = !el.value; if (el.value) ep.template = el.value; o.redraw(); }
      else if (k === "star") { if (el.value === META.settings.active_character) delete ep.character; else ep.character = el.value;
        ep.co_stars = (ep.co_stars || []).filter((c) => c !== el.value); o.redraw(); }
      else if (k === "length" || k === "places" || k === "tone") S[k] = el.value;
      else if (k === "brainrot") localStorage.setItem("lp_brainrot", el.checked ? "1" : "0");
    };
    box.onclick = guard(async (e) => {
      const b = e.target.closest("button");
      if (!b) return;
      if (b.dataset.spCo) {
        const c = b.dataset.spCo, l = ep.co_stars || [];
        ep.co_stars = l.includes(c) ? l.filter((x) => x !== c) : [...l, c];
        if (!ep.co_stars.length) delete ep.co_stars;
        return b.classList.toggle("on");
      }
      if (b.dataset.spReg) {
        const id = b.dataset.spReg;
        S.regulars = S.regulars.includes(id) ? S.regulars.filter((x) => x !== id) : [...S.regulars, id];
        return b.classList.toggle("on");
      }
      if (act[b.dataset.sp]) await act[b.dataset.sp](b);
    });
  };
  // an idea picked for this video (the 🎲 by the title): its topic, its kind, and it's marked used on save
  const useIdea = (it) => {
    S.topic = it.topic + (it.angle ? ` - ${it.angle}` : "");
    if (it.template && S.autoKind) { S.autoKind = false; ep.template = it.template; }
    ep.idea = it.id;
    o.redraw();
  };
  // ✨ Titles (beside the title box): ideas about the idea it came from, else what's in the box, else anything
  const suggest = async (btn) => busy(btn, "✨ Thinking…", async () => {
    const r = await api("POST", "/api/ai/titles", { theme: S.topic || (titleBox()?.value || "").trim(), character: ep.character || "",
      model: CS.model, template: S.autoKind ? "" : ep.template });
    const box = $("#ve-sugg", o.root);
    box.innerHTML = `<span class="muted small">Pick a title:</span>${(r.titles || []).map((t) => `<button class="chip-btn">${esc(t)}</button>`).join("")}
      <button class="ghost small-btn" title="Hide these">✕</button>`;
    box.hidden = false;
    $$("button", box).forEach((b) => b.onclick = () => { if (b.classList.contains("chip-btn")) setTitle(b.textContent); box.hidden = true; });
  });
  return { html, bind, useIdea, suggest };
}
