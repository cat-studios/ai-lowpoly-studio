"use strict";
/* Low Poly Studio - Create page: first an idea and what to make of it, then the video editor (web/js/videos.js editorPage,
   web/js/vtimeline.js) on a new or saved video, and its ✍ Script panel: the idea, the kind, who's in it, the AI writer, directing the shots, the fact check.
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
const FACT_SHAPES = new Set(["list", "explainer"]);                                            // factcheck.METHOD_SHAPES

// an idea's own page, when it's a kind of page with facts on it; the others' links are posts, videos or empty pages
// (Wikipedia: only the English one, as in pipeline/batch.py)
const OTHER_WIKI = /^https?:\/\/(?!en\.wikipedia\.org\b)([\w.-]+\.)?wikipedia\.org(?![\w.-])/i;
const ideaPage = (it) => (["nasa", "hackernews", "wikipedia"].includes(it.source) && !OTHER_WIKI.test(it.url) && it.url) || "";

// 💬 the comment keyword (pipeline/igreply.py answers it on Instagram): the title's longest real word, in capitals
const CTA_GIFTS = { text: "my message, or a little secret", facts: "the facts with sources", wallpaper: "a phone wallpaper (the cover)", gif: "the video as a GIF" };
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

// what the "text" keyword's DM tells: a little secret about this video (pipeline/dm_secret.py), yours to change
// cta.ai = the studio's own words: a new script drops them, your own text stays
function ctaForget(ep) {
  if (!ep.cta?.ai) return;
  delete ep.cta.ai;
  ep.cta.message = "";
  const box = $('textarea[data-act="cta"]');
  if (box) box.value = "";
}
async function ctaSecret(ep, again) {
  const c = ep.cta;
  if (!c?.word || (c.gift || "text") !== "text" || !(ep.script || "").trim() || (c.message && !again)) return;
  const had = c.message || "", script = ep.script;
  const r = await api("POST", "/api/ai/secret", { title: ep.title, script, character: ep.character || "", language: ep.language || "",
    template: ep.template || "", cast: ep.cast || {}, source: !!ep.source?.text });
  const box = $('textarea[data-act="cta"]');
  if (ep.cta !== c || (c.message || "") !== had || ep.script !== script || (c.gift || "text") !== "text"
    || (box && box.value.trim() !== had.trim())) return;       // changed by hand meanwhile (or being typed right now)
  c.message = r.message; c.ai = true;
  if (box) box.value = c.message;
}

/* ------------------------------------------------------------------ CREATE
   #create = the start page, #create/~talk = She talks (CS.preset fills it in; #create/new is its old address), #create/~empty = Empty,
   #create/<id> = that video. A video's id never has a "~" (server.ID_RE). */
const MAKE = [["skits", "#skits", "🎭", "Skit", "Two characters, a joke story"], ["talk", "#create/~talk", "💬", "She talks", "She tells it, you can edit everything"],
  ["gameplay", "#gameplay", "🎮", "Gameplay", "Drop in a recording"], ["empty", "#create/~empty", "➕", "Empty", "Build it shot by shot"]];
const createArg = () => decodeURIComponent(location.hash.split("/")[1] || "");
const createKind = (arg) => (!arg ? "cards" : arg === "~talk" || arg === "new" ? "talk" : arg === "~empty" ? "empty" : "video");
// which of the four the address is ("ideas": the row, none of them marked), "" = no row above the page (a saved video without shots asks for it itself: editorPage)
const makingNow = () => (pageOpen("skits") ? "skits" : pageOpen("gameplay") ? "gameplay" : pageOpen("ideas") ? "ideas" : pageOpen("create") && createKind(createArg()) === "talk" ? "talk" : "");
// the slim row with the four choices, outside #app: the pages under it draw themselves over everything in there
function makingRow(on) {
  const row = $("#making");
  row.hidden = !on;
  row.innerHTML = on ? MAKE.map(([k, to, icon, name]) => (k === on ? `<span aria-current="page">${icon} ${name}</span>` : `<a href="${to}">${icon} ${name}</a>`)).join("") : "";
}
async function pageCreate() {
  const arg = createArg(), kind = createKind(arg), preset = kind === "talk" ? talkPreset() : kind === "empty" ? { shots: [emptyShot()] } : null;
  CS.preset = null;
  if (kind === "cards") return drawCards();
  app.innerHTML = '<div id="create-ed"><p class="muted">Opening…</p></div>';
  scrollTo(0, 0);                             // (else it opens where the page before was scrolled to)
  await editorPage(kind === "video" ? arg : "", $("#create-ed"), preset);
}
// the start page's box: text = what it says, idea = the picked one (null = typed by you), at = the first of the five shown.
// It is ONE idea with the field on the Skits page (SK.idea): startRoute carries it there and back. sent = what She talks got of it
const START = { text: "", idea: null, at: 0, sent: null, page: "" };
const startWith = (idea, text) => Object.assign(START, { idea, text, sent: null });
const startText = () => START.text.replace(/\s+/g, " ").trim();
const skitText = () => startText().slice(0, 300);            // (the Skits field takes 300)
function startRoute(page) {
  if (START.page === "skits" && page !== "skits" && SK.idea !== skitText()) startWith(null, SK.idea);      // changed there, or emptied: its skit was started
  if (page === "skits" && START.page !== "skits") SK.idea = skitText();
  START.page = page;
}
// what a new She talks starts with: the box's idea, and a picked set. An idea that comes with its own (Ideas page) leaves the box alone
function talkPreset() {
  const text = startText(), own = CS.preset;
  if (!text || own?.idea) return own;
  return START.sent = { ...(START.idea ? ideaPreset(START.idea, text) : { title: text }), ...own };
}
function startSaved(preset) {
  if (!preset || preset !== START.sent) return;
  startWith(null, "");
  if (!pageOpen("skits")) SK.idea = "";
}
async function drawCards() {
  app.innerHTML = `<div class="mk-start"><h2 class="page-title">What do you want to make?</h2>
    <div class="mk-box"><textarea id="mk-q" rows="1" maxlength="300" aria-label="What is it about?" placeholder="Type an idea, or pick one below"></textarea><button class="ghost" id="mk-x">Clear</button></div>
    <p class="mk-ask" id="mk-ask" role="status"></p>
    <div class="mk-cards">${MAKE.map(([k, to, icon, name, about]) => `<a class="mk-card" data-make="${k}" href="${to}"><span class="mk-icon">${icon}</span><b>${name}</b><span class="mk-about">${about}</span></a>`).join("")}</div>
    <div class="btns"><a class="btn" id="mk-last" hidden></a><button id="mk-open">📂 Open</button></div>
    <div class="mk-head"><h3>Fresh ideas</h3><button class="ghost" id="mk-others" hidden>Show others</button><a class="btn" href="#ideas">All ideas</a></div>
    <div id="mk-ideas"><p class="muted">Loading…</p></div></div>`;
  scrollTo(0, 0);
  const q = $("#mk-q");
  const paint = () => {
    const on = !!startText();
    if (q.value !== START.text) q.value = START.text;
    $(".mk-start").classList.toggle("has", on);
    q.style.height = "auto"; q.style.height = q.scrollHeight + 2 + "px";                     // a long idea wraps
    $("#mk-x").hidden = !START.text;
    if ($("#mk-ask").textContent !== (on ? "Make it as" : "Then choose how")) $("#mk-ask").textContent = on ? "Make it as" : "Then choose how";
    $$(".mk-idea").forEach((b) => b.setAttribute("aria-pressed", b.dataset.id === START.idea?.id));
  };
  q.oninput = () => { startWith(null, q.value); paint(); };
  q.onkeydown = (e) => { if (e.key === "Enter" && !e.isComposing) { e.preventDefault(); $(".mk-card").focus(); } };      // (one line: on to the choice)
  $("#mk-x").onclick = () => { startWith(null, ""); paint(); q.focus(); };
  $("#mk-open").onclick = guard(() => openEpisodePicker());
  paint();
  drawFresh($("#mk-ideas"), paint);
  const last = localStorage.getItem("lp_edit"), link = $("#mk-last");
  const ep = last && await api("GET", `/api/episodes/${last}`).catch(() => null);      // (it may be deleted by now)
  if (!ep) return;
  link.href = "#create/" + encodeURIComponent(last);
  link.textContent = `Go on with ${ep.title || "your last video"}`;
  link.hidden = false;
}
// five ideas from the list that is there; showing them never starts a fetch (look=1)
async function drawFresh(box, paint) {
  const d = await api("GET", "/api/ideas/fresh?n=30&look=1").catch(() => ({ ideas: [] }));
  if (!box.isConnected) return;
  const others = $("#mk-others"), from = (it) => stripEmoji((d.sources || {})[it.source === "calendar" ? "holidays" : it.source] || it.source || "").split(":")[0];
  others.hidden = d.ideas.length <= 5;
  if (!d.ideas.length) {
    box.innerHTML = d.fetching ? `<p class="muted">Getting ideas, about a minute…</p>`
      : `<p class="muted">No fresh ideas right now.</p><button id="mk-get">Get ideas</button><div class="inline-job" id="mk-job"></div>`;
    if (d.fetching) return void setTimeout(() => box.isConnected && drawFresh(box, paint), 8000);
    $("#mk-get").onclick = guard(async (e) => {
      e.currentTarget.disabled = true;
      const job = await api("POST", "/api/ideas/fetch", {}).catch((err) => { $("#mk-get").disabled = false; throw err; });
      watchJob(job, $("#mk-job"), (j) => {
        if (j.status === "done") toast("New ideas are in"); else jobFailed(j, "Couldn't get new ideas");
        if (box.isConnected) drawFresh(box, paint);
      });
    });
    return;
  }
  const show = () => {
    if (START.at >= d.ideas.length) START.at = 0;
    box.innerHTML = d.ideas.slice(START.at, START.at + 5).map((it) => `<button class="mk-idea" data-id="${esc(it.id)}" aria-pressed="false"><span class="mk-from">${esc(from(it))}</span><span class="mk-topic">${esc(it.topic)}</span><span class="mk-on" aria-hidden="true">picked</span></button>`).join("");
    paint();
  };
  box.onclick = (e) => {
    const b = e.target.closest(".mk-idea"), it = b && d.ideas.find((x) => x.id === b.dataset.id);
    if (!it) return;
    if (START.idea?.id === it.id) startWith(null, ""); else startWith(it, it.topic);        // (tapped again: not this one)
    paint();
    scrollTo({ top: 0, behavior: "smooth" });                    // the box and the cards, on a phone
  };
  others.onclick = () => { START.at += 5; show(); };
  show();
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

/* ---- ✍ Script panel: o = {ep, root, isNew, save, id(), redraw, undoPoint, undo, canUndo() = no toolbar yet and something to undo, more() = settings under Options, directed, topic, link, place} */
const SP_LEN = { short: ["Short", "about 20 s", 4, 5], medium: ["Medium", "the kind's usual length"], long: ["Long", "about a minute", 10, 13] };
const SP_PLACES = { auto: "Let the AI decide", stay: "One place", move: "A little journey (1-3 places)" };
function scriptPanel(o) {
  const ep = o.ep;
  // autoKind = the method (the default, Q1 of the method plan): the script decides the style; Options can force one of the old kinds
  const S = { autoKind: !ep.template || ep.template === "method", topic: o.topic || "", where: o.where || "", length: "medium", tone: "", places: "auto",
    place: o.place || "", off: "",      // the set you picked, kept by ✨ Write and 🎬 Direct; the one you took off, which ↩ Undo may put back in the file
    fresh: false,                    // an idea was just picked: "Write a new one" stands open
    note: "", regulars: [], regs: null, facts: null, fix: "",
    check: null,                     // the fact check whose answer is still wanted
    checked: "", autoJob: null,      // the script S.facts is about; the automatic check that is waiting or running
    wrote: null, cut: false,         // the source the script was written from; pasted text that was too long
    given: "", read: "", reading: null, readError: "", readNote: "", turn: 0, ideaUrl: "", kept: null };      // the box "What is this based on?"
  const tpls = () => META.catalog.templates || [];
  const tpl = () => tpls().find((t) => t.id === ep.template) || {};
  const opts = (pairs, cur) => pairs.map(([v, l]) => `<option value="${esc(v)}" ${String(v) === String(cur) ? "selected" : ""}>${esc(l)}</option>`).join("");
  const star = () => ep.character || META.settings.active_character;
  const titleBox = () => $("#ve-title", o.root);
  const setTitle = (t) => { ep.title = t; if (titleBox()) titleBox().value = t; };

  // 📎 ep.source = {url, title, text, how}. how: "new" = yours, the script isn't written from it yet; "old" = the script was
  // written from an earlier one (no text: that one was removed); "found" = a page the writer found (Wikipedia), never in the box;
  // none = yours, the script is written from it. null = the script was written without a source.
  const str = (v) => (typeof v === "string" ? v : "");         // (a hand-edited file may hold anything)
  const source = () => (typeof ep.source?.text === "string" ? { ...ep.source, url: str(ep.source.url), title: str(ep.source.title) } : null);
  const yours = () => (source()?.text && source().how !== "found" ? source() : null);
  const checkable = () => FACT_KINDS.has(ep.template) || !!source()?.text
    || (ep.template === "method" && FACT_SHAPES.has(ep.shape));                   // = factcheck.applies
  // S.kept = the idea's page a made-up kind isn't written from: out of the box till the kind is a factual one
  let known;                         // ep.source as this panel left it
  const setSource = (v) => { if (v === undefined) delete ep.source; else ep.source = v; known = ep.source; };
  const usedNow = () => (source()?.text && !["new", "old"].includes(source().how) ? source() : null);
  const fillBox = () => {
    known = ep.source; S.given = yours()?.url || yours()?.text || ""; S.read = S.given.trim();
    S.ideaUrl = yours()?.idea ? S.read : ""; S.wrote = usedNow(); S.cut = false; S.kept = null;
  };
  fillBox();
  const webLink = (url, label) => (/^https?:\/\//i.test(url || "") ? `<a href="${esc(url)}" target="_blank" rel="noopener">${esc(label)} ↗</a>` : "");
  const sourceHtml = () => {
    const s = source(), script = (ep.script || "").trim();
    const x = '<button class="ghost small-btn" data-sp="nosource" title="Remove it" aria-label="Remove it">✕</button>';
    const see = '<button class="small-btn" data-sp="seesource">See the text</button>';
    if (S.reading) return `<p class="muted small">${/\s/.test(S.read) ? "Reading your text…" : "Reading the page…"}</p>`;
    if (S.readError) return `<p class="small"><span class="warn-text">✗ ${esc(S.readError)}</span> ${x}</p>`;
    const note = S.kept && tpl().made_up ? "This kind of video is made up, so the idea's page isn't used. Paste its link to use it anyway." : S.readNote;
    let line = note && `<p class="muted small">${esc(note)}</p>`;
    let host = "";
    try { host = new URL(s.url).hostname.replace(/^www\./, ""); } catch { /* pasted text */ }
    const page = s?.title ? `“${s.title}” (${host})` : host;
    if (s?.how === "found") {
      const label = /(^|\.)wikipedia\.org$/.test(host) ? `Wikipedia: ${s.title}` : page;
      line = `<p class="small">✓ The script is based on ${webLink(s.url, label) || "a page"} ${see}</p>`;
    } else if (s?.text) {
      const name = s.url ? page : "your text";
      line = `<p class="small">✓ ${s.how || !script ? "Read:" : "The script is based on"} ${esc(name)} ${see} ${x}</p>`;
      if (S.cut) line += '<p class="muted small">This text is very long, so only the first part is used.</p>';
    } else if (ep.source === null && script) line += '<p class="muted small">No source: told as a story</p>';
    return line + (s?.how === "old" && script
      ? `<p class="small">The script was written from the old source. Write it again to ${s.text ? "use this one" : "leave it out"}.</p>` : "");
  };
  const paint = (sel, html) => { const el = $(sel, o.root); if (el) el.innerHTML = html; };     // (a redraw would take the focus away)
  const paintSource = () => {
    paint("[data-sp-source]", sourceHtml());
    paint("#sp-facts", factsHtml());
    const box = $('[data-sp="source"]', o.root), b = $('[data-sp="facts"]', o.root);
    if (box && box.value !== S.given) box.value = S.given;
    if (b) b.hidden = !checkable();
  };
  // what's in the box is the source from now on ("" = none); an answer for something older is dropped
  const readSource = (given) => {
    const s = source();
    S.given = given; S.read = given.trim(); S.turn++; S.kept = null;
    if (!S.read) S.ideaUrl = "";                // taken out: the same link pasted again is yours
    S.reading = null; S.readError = S.readNote = ""; S.facts = S.check = null; S.cut = false;
    S.wrote = usedNow() || S.wrote;
    setSource(s && s.how !== "new" ? { url: "", title: "", text: "", how: "old" } : undefined);
    if (S.read) {
      const run = S.reading = api("POST", "/api/ai/source", { given })
        .catch(() => ({ error: "That couldn't be read just now. Try again, or paste the text." })).then((r) => {
          if (S.reading !== run) return;
          S.reading = null;
          if (!r.error) {
            const { cut, ...src } = r, w = S.wrote, idea = S.read === S.ideaUrl ? { idea: true } : {};
            S.cut = !!cut;                                        // (only said here, never saved)
            if (source() && w && r.url === w.url && (r.url || r.text === w.text)) { const { how, idea: _, ...same } = w; setSource({ ...same, ...idea }); }      // back to the script's own
            else setSource({ ...src, ...idea, how: source() ? "old" : "new" });
          }
          else if (S.read !== S.ideaUrl) S.readError = r.error;
          else { S.given = S.read = ""; S.readNote = "The idea's own page couldn't be read, so it isn't used."; }
          paintSource();
        });
    }
    paintSource();
  };
  const settled = async (retry) => {          // the box is read; retry: a page that failed is tried once more
    if (S.given.trim() !== S.read || (retry && S.readError)) readSource(S.given);
    while (S.reading) await S.reading;
  };
  const useIdeaPage = (url) => {              // your own link or text stays; another idea's page goes
    if (S.read && S.read !== S.ideaUrl) return;
    S.ideaUrl = url; S.kept = null;
    if (S.read !== url) readSource(url);
  };
  const pageBack = () => {
    if (!S.kept || tpl().made_up) return;
    S.given = S.read = S.ideaUrl = S.kept.url;
    setSource({ ...S.kept, how: "new" });
    S.kept = S.facts = S.check = null; S.turn++;
  };

  const factsHtml = () => {
    const r = S.facts;
    if (!r) return "";
    if (r.status === "running") return '<p class="muted small">🔎 The fact check is waiting or running…</p>';
    if (r.status === "off") return '<p class="muted small">The facts couldn\'t be checked this time. 🔎 Check facts tries again.</p>';
    if (r.status !== "done") return `<p class="muted small">The check couldn't run: ${esc(r.error || r.status)}</p>`;
    if (!r.claims.length) return '<p class="muted small">No checkable facts in this script.</p>';
    const bad = r.claims.filter((c) => c.verdict === "contradicted").length;
    const icon = { supported: "✅", contradicted: "❌", unknown: "❔" };
    return `<p class="small"><b>${bad ? `❌ ${bad} may be wrong` : "✅ Nothing contradicted"}</b> - ${r.claims.length} checked.</p>
      ${r.fixed ? `<button data-sp="usefix" class="small-btn primary">✏ Use the fixed lines (${r.fixed})</button>` : ""}
      <ul class="small sp-facts">${r.claims.map((c) => `<li>${icon[c.verdict] || "❔"} ${esc(c.claim)}${c.note ? `<div class="muted">${esc(c.note)}</div>` : ""} ${c.from === "yours" && !c.source && c.verdict !== "unknown" ? '<span class="muted">checked against your text</span>' : webLink(c.source, "source")}</li>`).join("")}</ul>`;
  };

  const word = (kind, c) => `<code title="${esc(nameOfWord(kind, c))}">${c}</code>`;
  const html = () => {
    if (ep.source !== known) { fillBox(); S.turn++; S.reading = S.facts = S.check = null; S.readError = S.readNote = ""; }      // ↩ Undo
    if (S.off && ep.set === S.off && !ep.shots.length) ep.set = "auto";
    const cat = META.catalog, others = META.characters.filter((c) => c !== star());
    const kinds = [["", "✨ The method - the script decides"], ...tpls().filter((t) => t.id !== "method").map((t) => [t.id, `${t.icon || ""} ${t.name}`])];
    const script = (ep.script || "").trim(), was = $("[data-sp-opts]", o.root);
    const open = was ? was.open : !S.autoKind || S.length !== "medium" || S.places !== "auto" || S.tone || brainrotOn() || ep.character || ep.co_stars?.length || S.regulars.length;
    const fresh = `${S.topic ? `<p class="sp-idea small">💡 From the idea: <b>${esc(S.topic)}</b> <span class="muted">- the script follows it</span>
        <button class="ghost small-btn" data-sp="noidea" title="Don't use this idea" aria-label="Don't use this idea">✕</button></p>` : ""}
      ${S.place ? `<p class="sp-idea small">🗺 Place: <b>${esc(cat.sets?.[S.place]?.name || S.place)}</b>
        <button class="ghost small-btn" data-sp="noplace" title="Let the studio pick the place" aria-label="Let the studio pick the place">✕</button></p>` : ""}
      <h3 class="sp-step">2. The script</h3>
      <label class="sp-l"><span>What is this based on? <span class="muted small">- a link or text, or leave it empty</span></span>
        <textarea data-sp="source" rows="2" placeholder="https://...">${esc(S.given)}</textarea></label>
      <div class="sp-source ${S.given.trim() ? "room" : ""}" data-sp-source aria-live="polite">${sourceHtml()}</div>
      <label class="sp-l"><span>Anything the AI should know? <span class="muted small">- or leave it empty</span></span> <input type="text" data-sp="note" placeholder="e.g. she's afraid of cucumbers" value="${esc(S.note)}"></label>
      <details class="sp-opts" data-sp-opts ${open ? "open" : ""}><summary>Options <span class="muted small">- who is in it, length, places, style</span></summary><div class="sp">
      ${META.characters.length > 1 ? `<label class="sp-l">Starring <select data-sp="star">${opts(META.characters.map((c) => [c, titleCase(c)]), star())}</select></label>` : ""}
      ${others.length ? `<p class="sp-h">Also in it <span class="muted small">- they talk too</span></p><div class="chips">${others.map((c) =>
        `<button class="chip-btn ${(ep.co_stars || []).includes(c) ? "on" : ""}" data-sp-co="${esc(c)}">${esc(titleCase(c))}</button>`).join("")}</div>` : ""}
      ${S.regs && S.regs.length ? `<p class="sp-h">⭐ Regulars <span class="muted small">- they come in and say their own lines</span></p><div class="chips">${S.regs.map((a) =>
        `<button class="chip-btn ${S.regulars.includes(a.id) ? "on" : ""}" data-sp-reg="${esc(a.id)}">${esc(a.name)}</button>`).join("")}</div>` : ""}
      <div class="sp-grid">
        <label class="sp-l">Length <select data-sp="length">${opts(Object.entries(SP_LEN).map(([k, v]) => [k, `${v[0]} - ${v[1]}`]), S.length)}</select></label>
        <label class="sp-l">Places <select data-sp="places">${opts(Object.entries(SP_PLACES), S.places)}</select></label>
        <label class="sp-l">Vibe <select data-sp="tone">${opts([["", `The kind's own (${tpl().tone || "funny"})`], ...TONES.map((t) => [t, t])], S.tone)}</select></label></div>
      <label class="check"><input type="checkbox" data-sp="brainrot" ${brainrotOn() ? "checked" : ""}> 🧠 Brain rot mode - slang, faster cuts, one word per caption</label>
      <label class="sp-l">Force a kind of video <select data-sp="kind">${opts(kinds, S.autoKind ? "" : ep.template)}</select></label></div></details>
      ${o.more?.() || ""}
      <div class="btns"><button data-sp="write" class="${script ? "" : "primary"}">✨ Write the script</button></div>`;
    const text = `<label class="sp-l"><span>Script <span class="muted small">- one line per moment; <code>[brackets]</code> are directions</span></span>
        <textarea data-sp="script" rows="10" placeholder="The script comes here. Or type your own">${esc(ep.script || "")}</textarea></label>`;
    const fix = `<div data-sp-fix ${script ? "" : "hidden"}><label class="sp-l">What's wrong with it?
        <input type="text" data-sp="fixnote" placeholder="e.g. the ending doesn't land, less dragon - or empty: fix what doesn't follow" value="${esc(S.fix)}"></label>
        <div class="btns" style="margin-top:8px"><button data-sp="fix">🪄 Make it better</button></div></div>`;
    const words = `<details class="cw-more"><summary>📖 Words you can use in [brackets]</summary><div class="help-box small">
        <b>Camera:</b> ${Object.keys(cat.cameras).map((c) => word("camera", c)).join(" ")}<br>
        <b>Move:</b> ${Object.keys(cat.moves).map((c) => word("move", c)).join(" ")}<br>
        <b>Action:</b> ${Object.keys(cat.anims).map((c) => word("action", c)).join(" ")} - or any verb as <code>do:salute</code><br>
        <b>Expression:</b> ${cat.expressions.map((c) => word("expression", c)).join(" ")}<br>
        <b>Light</b> (from this line on): ${Object.keys(cat.lights || {}).map((c) => word("light", c)).join(" ")}<br>
        <b>Who says it:</b> start the line with a name - <code>Mom: Lunch!</code> for someone brought in with <code>+mom</code>.<br>
        <b>New place:</b> <code>[@ on the moon]</code> - lasts until the next <code>@</code>.<br>
        <b>Cutaway:</b> <code>[cutaway: a plane flying past]</code> · <b>Model:</b> <code>[show: volcano]</code> <code>[show: volcano open]</code><br>
        <b>Effects:</b> ${Object.keys(cat.particles || {}).map((c) => `<code>${c}</code>`).join(" ")}<br>
        <b>Others:</b> <code>[+mom enter]</code> <code>[+car crash_in from_left]</code> - ${Object.keys(cat.cast_verbs || {}).map((c) => `<code>${c}</code>`).join(" ")}</div></details>`;
    const make = `<div class="btns"><button data-sp="direct" class="${script && !ep.shots.length ? "primary" : ""}" ${script ? "" : "disabled"}>🎬 Make the shots${ep.shots.length ? " again" : ""}</button>
        <button data-sp="facts" ${checkable() ? "" : "hidden"}>🔎 Check facts</button>${o.canUndo?.() ? '<button data-sp="undo">↩ Undo</button>' : ""}</div>
      ${ep.shots.length ? `<p class="muted small">Making them again replaces the ${ep.shots.length} shots - ↩ Undo brings them back.</p>` : ""}
      <div class="inline-job" id="sp-job"></div><div id="sp-facts">${factsHtml()}</div>`;
    // once there are shots the script is the first thing here, and a new one is folded away
    if (ep.shots.length) return `<div class="sp">${text}${words}
      <h4 class="sp-part">Change it</h4>${fix}${make}
      <details class="cw-more" data-sp-new ${$("[data-sp-new]", o.root)?.open || S.fresh ? "open" : ""}><summary>Write a new one <span class="muted small">- another idea, source or length</span></summary><div class="sp">${fresh}</div></details></div>`;
    return `<div class="sp">${fresh}
      ${text}${fix}${words}
      <h3 class="sp-step">3. The shots <span class="muted small">- then you can change everything</span></h3>
      ${make}</div>`;
  };

  const kindFromTitle = async () => {        // the method unless a kind is forced (it picks its own shape from the title)
    if (S.autoKind) ep.template = "method";
  };
  const needTitle = () => {
    ep.title = (titleBox()?.value || ep.title || "").trim();
    if (ep.title) return true;
    toast("Give the video a title first - the box at the top (✨ Ideas helps)", true);
    titleBox()?.focus();
    return false;
  };
  let making = false, writing = false;
  const free = () => {                                // a new script and new shots never cross: the shots would be the old script's
    if (making) throw new Error("The shots are being made, one moment");
    if (writing) throw new Error("The script is being written, one moment");
  };
  const alone = async (fn) => { writing = true; try { return await fn(); } finally { writing = false; } };
  const makeShots = async (point) => {                // one at a time: Make the shots, Make it better and a new staging all come here
    if (making) throw new Error("The shots are being made already");
    free();
    making = true;
    try { return await shotsFrom(point); } finally { making = false; }
  };
  const handGoes = () => { const n = ep.shots.filter((s) => s.hand).length; return n ? `This removes your changes by hand in ${n} shot${n === 1 ? "" : "s"}. Undo brings them back.` : ""; };
  const mayGo = async () => !handGoes() || uiConfirm(handGoes(), { title: "Make the shots again", ok: "🎬 Make them again" });      // (asked before anything changes)
  const shotsFrom = async (point = true) => {       // the script -> shots; point = false: the caller took the undo point
    const r = await api("POST", "/api/autodirect", { script: ep.script, set: (ep.set !== S.off && ep.set) || "auto", start: ep.start, cast: {},
      co_stars: ep.co_stars || [], beat_words: 4, brainrot: brainrotOn(), beat_sets: [], cast_ai: true, character: ep.character || "",
      scene_ai: true, title: ep.title, scene_policy: "reuse", template: ep.template || "", shape: ep.shape || "", staging: ep.staging || "",
      language: ep.language || "", source: source(), source_idea: !!(source() && (source().idea || source().how === "found")),   // (a method video: its numbers may bring the desk)
      mine: Object.fromEntries(ep.shots.filter((s) => s.job_mine && s.line).map((s) => [s.line, s.job])),   // jobs you set by hand stay (method.mine_jobs)
      act_pics: Object.fromEntries(ep.shots.filter((s) => s.act?.visual).map((s) => [s.line, s.act.visual])),   // under a prop that acts (act.put_on)
      idea: S.topic, idea_where: S.where, cta: ep.cta || null, case_file: ep.case_file === null ? false : ep.case_file || null });   // (false: taken off, stays off)   // a Case File (case_file.kind_of)
    if (point) o.undoPoint("direct");
    // the captions before the desk: kept while it's a Desk video (desk_news.style_was), given back when it leaves the desk
    const styleWas = (ep.captions || {}).style === "desk" ? (ep.desk_news || {}).style_was : (ep.captions || {}).style;
    const old = ep.shots, had = vzRuns(old).filter(([a]) => old[a].visual).length;
    ep.shots = r.shots; ep.start = r.start;
    const lost = had - vzCarry(old, ep.shots);                         // pictures stay with the lines that stayed the same
    if (ep.template === "method") for (const s of ep.shots) {         // ...when the line's job still shows one
      if (s.visual && !s.visual.aloud && s.job && !["number", "comparison", "thing"].includes(s.job)) delete s.visual;
      if (s.visual && s.act) { s.act.visual = s.visual; delete s.visual; }     // its prop shows it now (act.py): one big thing a line
    }
    if (r.set) ep.set = r.set;
    S.fresh = false;
    if (r.co_stars && r.co_stars.length) ep.co_stars = r.co_stars;      // your characters the script names
    const cast = r.cast || {};
    for (const id of S.regulars) if (cast[id]) Object.assign(cast[id], { type: "person", actor: id });   // played by their own actor
    if (Object.keys(cast).length) ep.cast = cast; else delete ep.cast;
    if (brainrotOn() && r.case_file?.kind !== "mystery") ep.brainrot = true; else delete ep.brainrot;   // a mystery is quiet (Decision 4)
    for (const k of ["staging", "staging_scores", "drift", "dress", "neon", "desk_news", "case_file"]) if (r[k] !== undefined) ep[k] = r[k]; else delete ep[k];   // a method video's (method.py)
    delete ep.taken_off;                                               // directed again: a prop or thing you removed may be chosen anew
    if (r.captions) ep.captions = { ...((META.settings || {}).captions || {}), ...(ep.captions || {}), ...r.captions };   // (all of them: remember_look keeps a video's own) the Void's quiet captions, the Desk's
    else if (ep.staging !== "desk" && ep.captions?.style === "desk") {     // away from the desk: its earlier captions, else Settings'
      const usual = [styleWas, ((META.settings || {}).captions || {}).style].find((x) => x && x !== "desk");
      ep.captions = { ...ep.captions, style: usual || "phrase" };
    }
    if (ep.staging === "desk" && ep.desk_news && styleWas && styleWas !== "desk") ep.desk_news.style_was = styleWas;
    o.directed();
    ctaSecret(ep).catch(() => {});                          // (without it: written at the first comment)
    autoCheck();
    const style = (r.captions || {}).style;
    toast(`${style === "phrase" ? "The Void: plain white captions, no pictures or extras. " : style === "desk" ? `The Desk: she tells it from her desk${source()?.text ? ", with fact cards" : ". No page = no fact cards, only her label"} and her own captions. ` : ""}${ep.shots.length} shots - 👀 Preview for a quick look, 🎬 Render when it's right${lost ? `. ${lost} picture${lost === 1 ? "" : "s"} left out: the line changed` : ""}`);
  };
  const stopAuto = (job = S.autoJob) => { if (job) api("POST", `/api/jobs/${job.id}/stop`).catch(() => {}); S.autoJob = null; };
  // a directed video that states facts is checked by itself, in the background: the shots as they are now, nothing is saved
  const autoCheck = async () => {
    stopAuto();
    S.facts = S.check = null;
    await settled();
    const run = S.check = {}, script = S.checked = ep.script;
    if (!checkable() || META.settings.facts?.check === false) return;
    const show = (r) => {
      if (S.check !== run) return;
      S.facts = ep.script === script ? r : null;            // another script by now: this isn't about it
      paint("#sp-facts", factsHtml());
      const bad = (S.facts?.claims || []).filter((c) => c.verdict === "contradicted").length;
      if (bad && o.root.isConnected) toast(`${bad} fact${bad === 1 ? "" : "s"} may be wrong - see ✍ Script`);
    };
    show({ status: "running" });
    const off = () => show({ status: "off" });
    try {
      const job = await api("POST", "/api/factcheck", { fix: true, episode: { title: ep.title, template: ep.template, script: ep.script,
        source: source(), shots: ep.shots.map(({ line, line_src }) => ({ line, line_src })) } });
      if (S.check !== run) return stopAuto(job);            // directed again meanwhile
      S.autoJob = job;
      const over = () => { if (S.autoJob === job) S.autoJob = null; };
      watchJob(job, null, (j) => { over(); if (j.status === "done" && j.result?.status === "done") show(j.result); else off(); }, () => { over(); off(); });
    } catch { off(); }
  };
  const act = {
    noidea: async () => { S.topic = S.where = ""; delete ep.idea; useIdeaPage(""); o.redraw(); },
    noplace: async () => { S.off = S.place; S.place = ""; if (!ep.shots.length) ep.set = "auto"; o.redraw(); },      // (shots stand in it till it's directed again)
    undo: async () => o.undo(),
    nosource: async (b) => {
      const keys = b.matches(":focus-visible");             // pressed by keyboard: its focus goes to the box (a tap would open the phone's keyboard)
      readSource("");
      $("[data-sp-source]", o.root)?.classList.remove("room");
      if (keys) $('[data-sp="source"]', o.root)?.focus();
    },
    seesource: async () => openModal({ title: source().title || "Your text", wide: true,
      body: `<div class="lg-block"><pre data-noicon>${esc(source().text)}</pre></div>`, buttons: [{ label: "Close", value: null, primary: true }] }),
    write: async (b) => {
      free();
      if (!needTitle()) return;
      await busy(b, "Reading…", () => settled(true));
      if (S.readError) return toast(S.readError, true);
      if ((ep.script || "").trim() && !(await uiConfirm("Write a new script? The one in the box is replaced.", { title: "New script", ok: "✨ Write a new one" }))) return;
      free();                                // (asked again: the questions took a while)
      await busy(b, "✨ Writing… (about half a minute)", () => alone(async () => {
        let turn = S.turn, given = yours();
        await kindFromTitle();
        if (S.kept && S.turn === turn) { pageBack(); turn = S.turn; given = yours(); }
        const { how, idea, ...mine } = given || {};
        const t = tpl(), unused = idea && t.made_up, sent = mine.text && !unused ? mine : null;      // = batch.page_of
        const L = SP_LEN[S.length], [lo, hi] = L[2] ? L.slice(2) : (t.lines || [6, 8]);
        const r = await api("POST", "/api/ai/script", { title: ep.title, set: S.place || "auto", scene_policy: "reuse", character: ep.character || "",
          model: CS.model, lines: lo + Math.floor(Math.random() * (hi - lo + 1)), tone: S.tone || t.tone || "funny",
          extra: [S.topic && `The video's angle: ${S.topic}.`, S.note].filter(Boolean).join(" "),   // the idea it came from
          co_stars: ep.co_stars || [], regulars: S.regulars, template: ep.template, scenes: S.places, brainrot: brainrotOn(), source: sent, source_idea: !!idea, caption_style: (ep.captions || {}).style || "",
          idea: S.topic, idea_where: S.where, case: S.topic ? "" : ep.case_file?.kind || "",       // a mystery (case: opened again, its idea is forgotten): told as a story, the idea's names taken out (llm_writer)
          cta: ep.cta ? { word: ep.cta.word, gift: ep.cta.gift, message: ep.cta.message } : null });
        if ((ep.script || "").trim()) o.undoPoint(true);       // ↩ Undo brings the replaced one back
        ep.script = r.script; ctaForget(ep);
        const now = source();                // what it was really written from; another one given meanwhile stays
        const used = r.source ? { ...r.source, ...(!sent || sent.url !== r.source.url ? { how: "found" } : idea ? { idea } : {}) } : null;
        if (S.turn === turn) setSource(used);
        else if (r.source) setSource({ url: "", title: "", text: "", ...now, how: "old" });
        else setSource(now?.text ? { ...now, how: "new" } : undefined);
        S.wrote = used;
        if (r.set) { ep.set = r.set; if (S.place) S.place = r.set; }
        if (r.hook_style) ep.hook_style = r.hook_style;              // the opening the writer was asked for (📊 Stats)
        if (r.shape) ep.shape = r.shape; else delete ep.shape;       // a method video's shape (method.py)
        delete ep.staging;                                            // a new script: its staging is picked again
        if (r.cta && ep.cta) ep.cta.word = r.cta.word;
        S.facts = S.check = null; S.readNote = "";
        if ((unused || (idea && sent && !r.source)) && S.turn === turn) {      // (a method story isn't written from the idea's page)
          S.given = S.read = S.ideaUrl = "";
          S.kept = { ...mine, idea };
        }
        o.redraw();
        $('[data-sp="direct"]', o.root)?.scrollIntoView({ block: "nearest", behavior: "smooth" });      // the script and the next step
      }));
    },
    direct: async (b) => {
      free();
      if (!needTitle()) return;
      if (!(ep.script || "").trim()) return toast("Write the script first - ✨ Write the script does it for you", true);
      if (!(await mayGo())) return;
      await busy(b, "🎬 Making the shots…", async () => {
        await kindFromTitle();
        await makeShots();
      });
    },
    fix: async (b) => {                       // 🪄 the script rewritten with your note, then the shots again
      free();
      if (!needTitle()) return;
      if (!(await mayGo())) return;
      const w = S.wrote, used = w && !(tpl().made_up && (w.idea || w.how === "found")) ? w : null;       // (not one that only stands in the box)
      await busy(b, "🪄 Rewriting…", async () => {
        const r = await alone(() => api("POST", "/api/ai/fix", { title: ep.title, script: ep.script, note: S.fix, character: ep.character || "",
          co_stars: ep.co_stars || [], model: CS.model, template: ep.template || "", source: used,
          shape: ep.shape || "", source_idea: !!(used && (used.idea || used.how === "found")), case: ep.case_file?.kind || "" }));   // (a mystery: method.CASE_RULES)
        o.undoPoint(true);
        ep.script = r.script; ctaForget(ep); S.facts = S.check = null; S.fix = "";
        if (ep.shots.length) {
          const box = $('[data-sp="script"]', o.root);
          if (box) box.value = ep.script;
          b.innerHTML = "🎬 Making the shots…";
          try { await makeShots(false); } catch (e) { o.redraw(); throw e; }
          o.stay?.();                        // with the new script (a phone closes it when the shots are made)
        } else { o.redraw(); toast("Rewritten - ↩ Undo brings the old script back"); }
      });
    },
    facts: async (b) => {
      if (!ep.shots.length) return toast("Make the shots first - the check reads them", true);
      const working = (on) => { b.disabled = on; for (const el of [b, $("#sp-job", o.root)]) if (el) { if (on) el.dataset.busy = ""; else delete el.dataset.busy; } };
      working(true);
      try {
        await o.save();
        stopAuto();
        const run = S.check = {}, script = S.checked = ep.script;
        S.facts = null; paint("#sp-facts", "");
        const job = await api("POST", "/api/factcheck", { id: o.id(), fix: true });
        watchJob(job, $("#sp-job", o.root), (j) => {
          working(false);
          if (S.check !== run || ep.script !== script) {
            return o.root.isConnected && toast("The script or its source changed during the check, so the result isn't shown.", true);
          }
          S.facts = j.status === "done" ? j.result : { status: "error", error: j.gone ? "a restart of the studio stopped it, check again" : "Details shows why", claims: [] };
          o.redraw();
        });
      } catch (err) { working(false); throw err; }
    },
    usefix: async () => {
      free();
      if (ep.script !== S.checked) return toast("The script has changed since this check, so the fixed lines don't fit it. Make the shots again, then check the facts.", true);
      o.undoPoint(true);
      ep.script = S.facts.fixed_script; ctaForget(ep); S.facts = null;
      toast("Fixed lines in - check them, then 🎬 Make the shots again");
      o.redraw();
    },
  };

  const hasScript = (box) => {               // the accent goes to the next thing to do, without a redraw while you type
    const on = !!ep.script.trim();
    $("[data-sp-fix]", box).hidden = !on;
    $('[data-sp="write"]', box).classList.toggle("primary", !on);
    const go = $('[data-sp="direct"]', box);
    go.classList.toggle("primary", on && !ep.shots.length);
    go.disabled = !on;
  };
  const bind = (box) => {
    if (S.regs === null) api("GET", "/api/actors").then((r) => { S.regs = r.actors.filter((a) => a.regular); }, () => { S.regs = []; }).then(o.redraw);
    box.oninput = (e) => {
      const k = e.target.dataset.sp;
      if (k === "script") { ep.script = e.target.value; ctaForget(ep); hasScript(box); }
      else if (k === "fixnote") S.fix = e.target.value;
      else if (k === "source") { S.given = e.target.value; $("[data-sp-source]", box)?.classList.add("room"); }
      else if (k === "note") S.note = e.target.value;
    };
    box.onchange = (e) => {
      const el = e.target, k = el.dataset.sp;
      if (k === "kind") { S.autoKind = !el.value; ep.template = el.value || "method"; pageBack(); o.redraw(); }
      else if (k === "star") { if (el.value === META.settings.active_character) delete ep.character; else ep.character = el.value;
        ep.co_stars = (ep.co_stars || []).filter((c) => c !== el.value); o.redraw(); }
      else if (k === "source") { if (el.value.trim() !== S.read) readSource(el.value); }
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
  // an idea picked for this video (the 🎲 by the title): its topic (not its kind: the method is the default), marked used on save
  const useIdea = (it) => {
    S.topic = it.topic + (it.angle ? ` - ${it.angle}` : "");
    S.where = it.where || "";                // its subreddit: a horror one may make it a Case File mystery (case_file.kind_of)
    ep.idea = it.id;
    S.fresh = true;
    useIdeaPage(ideaPage(it));
    if (!ep.shots.length) return o.redraw();
    const fold = $("[data-sp-new]", o.root);
    if (fold) fold.open = true;
    o.stay?.();                               // the idea is for a new script: its place, open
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
  if (o.link) useIdeaPage(o.link);
  // typed here, but not (yet) in the video itself
  const typed = () => [S.note, S.fix, S.given.trim() === S.ideaUrl ? "" : S.given];
  return { html, bind, useIdea, suggest, settled, typed, redirect: (point) => makeShots(point) };
}
