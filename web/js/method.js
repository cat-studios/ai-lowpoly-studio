"use strict";
/* The method in the editor (pipeline/method.py, web/method_web.py): in every clip's panel what the method decided for its line
   (shot.job: yours to change when it's a number, comparison, thing, feeling or her), the video's staging (changing it directs
   the script again) and shape, the Void's quiet captions, and the "Good method video" button (3 approved: auto-make may use it).
   A Desk video also shows her mood (calm / gossip: the acting planned again), the ticker (as you type it), her label and
   the clip's fact card (Remove takes it off). A Case File (part 6: a mystery story or a yes-or-no question on the Stage)
   shows its number, the clip's chapter and a claim's two sign words; one that may be a Case File offers to make it one.
   Part 7: a prop that acts (pipeline/act.py: its cast member with "act", shot.act = what it shows on which word) and the things
   the room was dressed with (ep.dress): change what the prop shows, or remove either. First their plain functions
   (tests/test_act_edit.py runs them in Node); a save takes out what the render can't show (act.mend, dress.mend).
   Changes stay on the page until you save, like any other edit. */

const MP_STAGING = { stage: "Stage", on_location: "On location", face_to_face: "Face to face", together: "Together", desk: "Desk" };
const MP_SHAPE = { story: "a little story", explainer: "an explainer", list: "a list", conversation: "a chat between two", fakeout: "a fake-out" };
// the set the method picked itself (not yours): it goes when the staging changes, so the new staging picks its own place
const mpOwnSet = (ep, stagings) => !!ep.set && ep.staging !== "on_location" && !(stagings[ep.staging] || []).includes(ep.set);
const MP_CASE = { mystery: "a mystery story", claim: "a yes-or-no question" };
const MP_MOOD = { calm: "Calm, deadpan", gossip: "Gossipy: leans in, side-eye" };
const mpShots = (ep) => ep.shots.map(({ _tl, _k, ...x }) => vzShot(x));

// its states: a list to pick from, a share in percent, or the row's numbers
const ACT_PROPS = {
  balance_scale: { name: "Balance scale", states: { left: "Left side down", level: "Level", right: "Right side down" } },
  needle_gauge: { name: "Gauge", percent: "Needle at (%)" },
  thermometer: { name: "Thermometer", percent: "Filled up to (%)" },
  number_row: { name: "Numbered row" },
  act_globe: { name: "Globe", states: { spin: "Spins once" } },
};
const actWho = (ep) => Object.keys(ep.cast || {}).find((w) => ep.cast[w]?.act);
const castName = (ep, w) => ACT_PROPS[ep.cast?.[w]?.act]?.name || titleCase(w || "");
const actStem = (w) => String(w ?? "").toLowerCase().replace(/[^a-z0-9]+/g, "");
// does she say exactly it in this clip
const actSays = (s, word) => !!actStem(word) && (s.line_src || s.line || "").split(/\s+/).some((w) => actStem(w) === actStem(word));
// the word of the clip the render moves it on (blender_cast.move_frames, _word_match): that one, else a form of it ("dropped" for "drops")
const actCue = (s) => {
  const words = vzWords((s.line_src || s.line || "").split(/\s+/).join(" ")), w = actStem(s.act.word), k = Math.max(4, w.length - 2);
  return words.find((x) => w && actStem(x) === w) || words.map((x) => [x, actStem(x)]).find(([, x]) => x.length >= 4 && w.length >= 3
    && (x.startsWith(w.slice(0, k)) || w.startsWith(x.slice(0, k))))?.[0];
};
const actStill = (ep) => ep.shots.flatMap((s, i) => (s.act && !actCue(s) ? [i + 1] : []));      // the clips where it won't move
const actStates = (c) => ACT_PROPS[c.act]?.states || (c.act === "number_row"
  ? Object.fromEntries(Array.from({ length: c.count || 5 }, (_, k) => [String(k + 1), `Number ${k + 1}`])) : null);
const actText = (c, state) => actStates(c)?.[state] || `${Math.round(state * 1000) / 10} %`;

// off this clip: the picture it took the place of is back on its sentence
function actDrop(ep, s) {
  const v = s.act.visual, first = ep.shots[vzAt(ep.shots, ep.shots.indexOf(s))[0]];
  delete s.act;
  delete s.show;
  if (v && !first.visual) first.visual = v;
}
function actEvents(ep, who, verb) {        // taken out of the clips: how many there were
  let n = 0;
  for (const s of ep.shots) {
    if (!s.events) continue;
    const left = s.events.filter((e) => e.who !== who || (verb && e.do !== verb));
    n += s.events.length - left.length;
    if (left.length) s.events = left; else delete s.events;
  }
  return n;
}
function actOut(ep) {
  for (const s of ep.shots) if (s.act) actDrop(ep, s);
  for (let who; (who = actWho(ep));) {
    actEvents(ep, who);
    delete ep.cast[who];
    if (!Object.keys(ep.cast).length) delete ep.cast;
  }
}
const takenOff = (ep, what) => { ep.taken_off = [...new Set([...(ep.taken_off || []), what])]; };      // a remix leaves it out too (method.finish)
const actRemove = (ep) => { actOut(ep); takenOff(ep, "act"); };
function dressOff(ep, kind) {
  ep.dress = { ...ep.dress, things: ep.dress.things.filter((t) => t.kind !== kind) };
  if (!ep.dress.things.length) delete ep.dress;
  takenOff(ep, kind);
}
// what it shows in clip i: a state, or a percentage as typed. Throws what to fix
function actSet(ep, i, v) {
  const c = ep.cast[actWho(ep)], a = ep.shots[i].act, states = actStates(c);
  if (states) {
    if (!(v in states)) throw new Error("Pick one from the list");
    const other = c.act === "number_row" && ep.shots.find((s) => s.act && s.act.state === v);      // each number once: they swap
    if (other) other.act.state = a.state;
    a.state = v;
    return;
  }
  const n = String(v).trim() === "" ? NaN : Number(v);
  if (!(n >= 0 && n <= 100)) throw new Error("Type a number from 0 to 100");
  a.state = String(Math.round(n * 10) / 1000);
}
// a clip cut in two: the prop goes with its word
function actSplit(s, b) {
  delete b.act;
  if (s.act && !actSays(s, s.act.word) && actSays(b, s.act.word)) { b.act = s.act; b.show = s.show; delete s.act; delete s.show; }
}
// n joined to s: true when both moved it (the first stays)
function actMerge(s, n) {
  if (s.act || !n.act) return !!(s.act && n.act);
  s.act = n.act;
  s.show = n.show;
  return false;
}
// after every change (vtimeline.js refresh): it comes on by its first clip and goes after its last, all in one place; no clip
// left = it's gone. A sound video isn't touched. -> what to tell, or ""
function actTidy(ep) {
  const who = actWho(ep), place = (s) => s.set || ep.set;
  if (!who) return "";
  let said = "";
  const on = () => ep.shots.filter((s) => s.act), count = {};
  for (const s of on()) count[place(s)] = (count[place(s)] || 0) + 1;
  const home = Object.keys(count).reduce((a, b) => (count[b] > count[a] ? b : a), Object.keys(count)[0]);
  for (const s of on()) {
    if (place(s) !== home) { actDrop(ep, s); said = "The prop stands in another place, so it's off that shot. Undo brings it back"; }
    else if (s.visual) { s.act.visual ||= s.visual; delete s.visual; }           // one big thing a line
  }
  if (!on().length) { actOut(ep); return "The prop is gone: no shot is left where it moves. Undo brings it back"; }
  const at = (s) => ep.shots.indexOf(s), first = at(on()[0]), last = at(on().pop());
  const find = (verb) => ep.shots.flatMap((s, i) => (s.events || []).filter((e) => e.who === who && e.do === verb).map((e) => ({ s, i, e })));
  const came = find("appear"), went = find("vanish");
  if (came.length !== 1 || came[0].i > first || place(came[0].s) !== home) {
    const to = came.find((x) => place(x.s) === home)?.e.to;
    actEvents(ep, who, "appear");
    (ep.shots[first].events ||= []).push({ who, do: "appear", ...(to ? { to } : {}) });        // (without a place: act.stand)
  }
  if (went.length !== 1 || went[0].i <= last || place(went[0].s) !== home) {
    actEvents(ep, who, "vanish");
    const next = ep.shots.slice(last + 1, last + 3);
    if (next.length === 2 && next.every((s) => place(s) === home)) (next[1].events ||= []).unshift({ who, do: "vanish" });
  }
  return said;
}

/* o = {ep, root, id(), undoPoint(what), redraw(), redirect(point): the script directed again (point: it takes the undo point)} */
function methodPanel(o) {
  const ep = o.ep;
  let info = null;                                   // GET /api/method[/<id>]
  let serious = { key: null, on: false };            // a Desk video: is its topic serious (calm only)? asked once per title + lines
  let calmed = false;                                // it turned serious while gossipy: made calm by itself (said in the panel)
  const deskAsk = (more) => api("POST", "/api/method/desk", { shots: mpShots(ep), title: ep.title, source: ep.source || null,
    desk_news: ep.desk_news || {}, ...more });
  const askSerious = () => {
    const key = JSON.stringify([ep.title, ep.shots.map((s) => s.line || "")]);
    if (serious.key === key) return;
    serious = { key, on: false };
    deskAsk({}).then((r) => {
      if (serious.key !== key) return;
      serious.on = r.serious;
      if (r.serious && (ep.desk_news || {}).mood === "gossip") return calm();
      paint();
    }, () => {});
  };
  const calm = guard(async () => {                   // a serious topic is always told calm: the acting planned again
    const before = ep.shots.slice(), r = await deskAsk({ mood: "calm" });
    if (!same(before)) return;
    o.undoPoint("desk");
    applyMood(r, before);
    calmed = true;
    o.redraw();
    toast("The topic is serious now, so she tells it calm: full re-render");
  });
  const deskHtml = (i) => {
    if (ep.staging !== "desk") return "";
    askSerious();
    const n = ep.desk_news || {}, f = ep.shots[i].fact, english = (ep.language || "en") === "en";
    const moods = serious.on ? ["calm"] : ["calm", "gossip"];
    const ticker = (n.ticker || []).filter((p) => typeof p === "string");
    const paged = !!(ep.source && typeof ep.source.text === "string" && ep.source.text.trim());
    const unit = f && f.unit ? (f.unit === "%" ? "%" : ` ${f.unit}`).toUpperCase() : "";
    return `<div class="row"><label>Her mood<select data-mp="mood">${options(moods, n.mood || "calm", MP_MOOD)}</select></label></div>
      ${paged ? "" : '<p class="muted small mp-note">No page: no fact cards, only her label (and a ticker if you type one or the AI picked one). Give the script a page in ✍ Script and make the shots again for cards.</p>'}
      <p class="muted small mp-note">${calmed ? "The topic turned serious, so her mood was set to calm. " : serious.on ? "A serious topic is always told calm. " : ""}The mood changes how she acts and sounds, never her words: full re-render.
        ${n.label ? `Label: ${esc(n.label)} (from her Name box).` : "No label: her Name box is empty."}</p>
      <div class="mp-desk"><span>📰 Ticker: ${!english ? '<span class="muted">none in a translated video</span>'
        : ticker.length ? esc(ticker.join(" / ")) : '<span class="muted">none</span>'}</span>${english ? '<button data-mp="ticker">✏ Ticker</button>' : ""}</div>
      ${f && (f.values || []).length ? `<div class="mp-desk"><span>Fact card: <b>${esc(f.values.join(" / ") + unit)}</b>${f.means ? ` <span class="muted">${esc(f.means)}</span>` : ""}</span>
        <button class="danger" data-mp="fact" title="No fact card on this shot">🗑 Remove</button></div>` : ""}`;
  };
  let kase = { key: null, r: null };                 // POST /api/method/case for the video as it is now: {can, lines, choices}
  const caseAsk = (more) => api("POST", "/api/method/case", { shots: mpShots(ep), title: ep.title || "", shape: ep.shape || "",
    staging: ep.staging || "", idea: ep.idea || "", cta: ep.cta || null, case_file: ep.case_file || null, ...more });
  const caseNow = () => {
    const key = JSON.stringify([ep.title, ep.shape, ep.staging, ep.idea, ep.cta, ep.case_file, ep.shots.map((s) => [s.line || "", s.beat_group])]);
    if (kase.key !== key) {
      kase = { key, r: null };
      caseAsk({}).then((r) => { if (kase.key === key) { kase.r = r; paint(); } }, () => {});
    }
    return kase.r;
  };
  const caseHtml = (i) => {
    if (ep.staging === "desk") return "";
    const r = caseNow(), cf = ep.case_file;
    if (!cf) return r && r.can ? `<div class="mp-desk"><span>📁 Case File: off <span class="muted small">it may have one, as ${esc(MP_CASE[r.can])}</span></span>
      <button data-mp="case-on">📁 Make it a Case File</button></div>` : "";
    const line = r ? r.lines[i] : null, signs = cf.signs || [];
    return `<div class="mp-desk"><span>📁 Case File: ${esc(MP_CASE[cf.kind] || cf.kind)}</span><button data-mp="case-off">Take it off</button></div>
      <div class="row"><label>Case number<input type="number" data-mp="case-no" min="1" max="9999" step="1" value="${cf.no ?? ""}" placeholder="the next free one"></label>
        ${r && line !== null && line !== undefined ? `<label>Chapter of this line<select data-mp="case-chapter">${options(r.choices, (cf.chapters || [])[line] || r.choices[0])}</select></label>` : ""}</div>
      ${cf.kind === "claim" ? `<div class="mp-desk"><span>🪧 Signs: ${signs.length ? esc(signs.join(" / ")) : '<span class="muted">none, the question offers no two answers</span>'}${cf.ending === "keyword" ? ' <span class="muted small">(only in the copy without the keyword)</span>' : ""}</span>
        <button data-mp="case-signs">✏ Signs</button></div>` : ""}
      <p class="muted small mp-note">The band at the top: her name and case number, the chapter, the line count. ${cf.no ? "" : "An empty number gets the next free one at the first full render. "}Text only: quick.</p>`;
  };
  const setCase = async (more, el, said) => {
    const before = ep.shots.slice();
    if (el) el.disabled = true;
    try {
      const r = await caseAsk(more);
      if (!same(before)) return toast("The shots changed meanwhile, so nothing changed", true);
      o.undoPoint("case");
      ep.case_file = r.case_file;                    // (null: taken off, stays off when directed again)
      o.redraw();
      toast(said(r.case_file));
    } catch (e) { paint(); throw e; } finally { if (el) el.disabled = false; }
  };
  const editSigns = async () => {
    const [a = "", b = ""] = ep.case_file.signs || [];
    const got = await openModal({ title: "Signs",
      body: `<p class="muted small">The two answers that light up as she says them, 1 or 2 words each, letters only.</p>
        <label class="modal-field">Left sign<input type="text" maxlength="16" data-sa value="${esc(a)}"></label>
        <label class="modal-field">Right sign<input type="text" maxlength="16" data-sb value="${esc(b)}"></label>`,
      buttons: [{ label: "Cancel", value: null }, { label: "Save", primary: true,
        onClick: async (m) => (await caseAsk({ signs: [$("[data-sa]", m).value, $("[data-sb]", m).value] })).case_file }] });
    if (!got) return;
    o.undoPoint("case");
    ep.case_file = { ...ep.case_file, signs: got.signs };
    o.redraw();
    toast(`Signs: ${got.signs.join(" / ")}: quick`);
  };
  const actHtml = (i) => {
    const who = actWho(ep), c = who && ep.cast[who];
    if (!c) return "";
    const s = ep.shots[i], a = s.act, states = actStates(c), names = c.act === "balance_scale" && c.names ? ` ${c.names.join(" / ")}` : "";
    const clips = ep.shots.map((x, k) => (x.act ? `Shot ${k + 1}: ${actText(c, x.act.state)}` : "")).filter(Boolean).join(" · ");
    const words = vzWords(s.line_src || s.line || "").filter((w) => actSays(s, w)), cur = a && actCue(s);
    return `<div class="mp-desk"><span>⚖ Prop: <b>${esc(ACT_PROPS[c.act]?.name || c.act)}</b>${esc(names)}</span>
        <button class="danger" data-mp="act-off" title="Take the prop out of this video">🗑 Remove</button></div>
      ${a ? `<div class="row"><label>${states ? "What it shows here" : esc(ACT_PROPS[c.act].percent)}${states
        ? `<select data-mp="act-state">${options(Object.keys(states), a.state, states)}</select>`
        : `<input type="number" data-mp="act-state" min="0" max="100" step="1" value="${Math.round(a.state * 1000) / 10}">`}</label>
        <label>Moves on the word<select data-mp="act-word">${cur ? "" : '<option value="" selected>pick a word</option>'}${options(words, cur)}</select></label></div>
` : ""}
      <p class="muted small mp-note">${esc(clips)}. A change here is a full re-render.${a ? " A new job for this line takes the prop off it." : ""} Making the shots again may choose a prop again.</p>`;
  };
  const dressHtml = (i) => {
    const d = ep.dress, s = ep.shots[i];
    if (!d?.things?.length || (s.set || ep.set) !== d.place) return "";
    return `<div><b>🛋 In the room</b> <span class="muted small">things her lines name, behind her from the first shot</span></div>
      ${d.things.map((t) => `<div class="mp-desk"><span>${esc(titleCase(t.kind))}</span>
        <button class="danger" data-mp="dress-off" data-kind="${esc(t.kind)}" title="Take it out of the room">🗑 Remove</button></div>`).join("")}
      <p class="muted small mp-note">Removing one is a full re-render. Making the shots again may bring it back.</p>`;
  };
  const load = () => api("GET", o.id() ? `/api/method/${encodeURIComponent(o.id())}` : "/api/method").then((r) => { info = r; paint(); }, () => {});
  const inner = (i) => {
    const s = ep.shots[i];
    if (ep.template !== "method" || !s) return "";
    if (!info) return '<p class="muted small">🧭 The method…</p>';
    const label = (j) => info.jobs[j] || j;
    const job = s.job || "her", free = info.changeable.includes(job);
    const what = !(s.line || "").trim() ? '<span class="muted small">no words here</span>'
      : free ? `<select data-mp="job">${options(info.changeable, job, Object.fromEntries(info.changeable.map((j) => [j, label(j)])))}</select>`
      : `<span class="mp-fixed">${esc(label(job))}</span>`;
    const quiet = ep.shots.some((x) => x.void);
    const rendered = !!o.id();
    const good = !rendered ? '<span class="muted small">Save and render it to mark it as a good method video.</span>'
      : `<button data-mp="good" ${info.can ? "" : "disabled"} title="${esc(info.why || "Counts towards the method in auto-make")}">${info.ok ? "✅ Good method video (take it back)" : "✅ Good method video"}</button>`;
    return `<div class="row"><label>What it does${what}</label>
        <label>Staging<select data-mp="staging">${options(Object.keys(MP_STAGING), ep.staging || "", MP_STAGING)}${ep.staging in MP_STAGING ? "" : '<option value="" selected>not picked yet</option>'}</select></label></div>
      <p class="muted small mp-note">${ep.shape ? `Told as ${esc(MP_SHAPE[ep.shape] || ep.shape)}. ` : ""}A new staging makes the shots again: full re-render.${free ? " A new job changes this shot only." : ""}</p>
      ${deskHtml(i)}
      ${caseHtml(i)}
      ${actHtml(i)}
      ${dressHtml(i)}
      ${quiet ? '<p class="muted small">The Void: this video is quiet, with plain white captions and no pictures or extras. You can tick Big sentence text again in Text.</p>' : ""}
      <div class="btns mp-good">${good}${rendered ? `<span class="muted small">${info.approved} of ${info.needed} approved${info.ready ? ": auto-make may use the method" : ""}</span>` : ""}</div>
      ${info.why && rendered && !info.ok ? `<p class="muted small">${esc(info.why[0].toUpperCase() + info.why.slice(1))}.</p>` : ""}`;
  };
  const warning = (s) => (s?.act && !actCue(s) ? `She doesn't say “${s.act.word}” here any more, so the prop would stand still. Pick another word under The method.` : "");
  const paint = () => {
    $$("[data-mp-i]").forEach((el) => { el.innerHTML = inner(+el.dataset.mpI); });
    $$("[data-mp-warn]").forEach((el) => { el.textContent = warning(ep.shots[+el.dataset.mpWarn]); });
  };

  const setJob = async (i, el) => {
    const s = ep.shots[i], job = el.value, sent = mpShots(ep), { act, show, ...bare } = sent[i];
    if (act) sent[i] = { ...bare, ...(act.visual ? { visual: act.visual } : {}) };       // a job of its own: without the prop
    el.disabled = true;
    try {
      const r = await api("POST", "/api/method/job", { shots: sent, line: i, job, title: ep.title, captions: { ...META.settings.captions, ...ep.captions } });
      if (!ep.shots.includes(s)) return toast("That shot is gone, so nothing changed", true);
      const got = r.shots[0];
      o.undoPoint();
      if (s.act) { delete s.act; delete s.show; }
      if ("camera" in got && got.camera !== s.camera) delete s.zoom;       // (as videos.js shotChange)
      for (const k of ["job", "job_mine", "job_cam", "camera"]) if (k in got) s[k] = got[k]; else if (k !== "camera") delete s[k];
      if (!got.visual) delete s.visual;
      else if (!s.visual) s.visual = got.visual;     // (one you have stays as it is, a drawing on its way too)
      o.redraw();
      toast(r.note || `Shot ${i + 1}: ${info.jobs[got.job] || got.job}`, !!r.note);
    } finally { el.disabled = false; paint(); }
  };
  const setStaging = async (el) => {
    const was = { staging: ep.staging, set: ep.set, start: ep.start }, st = el.value;
    if (!st || st === ep.staging) return;
    if (!(await uiConfirm(`Film it ${MP_STAGING[st]}? The shots are made again from the script, with its own places and cameras. That means a full re-render. ↩ Undo brings the old shots back.`,
      { title: "Staging", ok: "🎬 Make the shots again" }))) { el.value = ep.staging || ""; return; }
    o.undoPoint("direct");                           // before anything changes: Undo brings the staging, place and shots back
    if (!mpOwnSet(ep, info.stagings)) { delete ep.set; delete ep.start; }
    ep.staging = st;
    el.disabled = true;
    try { await o.redirect(false); } catch (e) {
      for (const k of Object.keys(was)) if (was[k] === undefined) delete ep[k]; else ep[k] = was[k];
      throw e;
    } finally { el.disabled = false; paint(); }
  };
  const applyMood = (r, before) => {
    r.shots.forEach((got, k) => { for (const key of ["action", "expression", "voice"]) if (key in got) before[k][key] = got[key]; else delete before[k][key]; });
    ep.desk_news = r.desk_news;
  };
  const same = (before) => before.length === ep.shots.length && before.every((x, k) => x === ep.shots[k]);
  const setMood = async (el) => {
    const before = ep.shots.slice(), was = (ep.desk_news || {}).mood || "calm";
    el.disabled = true;
    try {
      const r = await deskAsk({ mood: el.value });
      if (!same(before)) return toast("The shots changed meanwhile, so nothing changed", true);
      o.undoPoint("desk");
      applyMood(r, before);
      calmed = false;
      o.redraw();
      toast(`${MP_MOOD[r.desk_news.mood]}: full re-render`);
    } catch (e) { el.value = was; throw e; } finally { el.disabled = false; paint(); }
  };
  const editTicker = async () => {
    const now = ((ep.desk_news || {}).ticker || []).join("\n");
    const got = await openModal({ title: "Ticker",
      body: `<label class="modal-field">One phrase a line, at most 5. Shown as you type them, in capitals. Empty: no ticker.
        <textarea rows="5" data-pv>${esc(now)}</textarea></label>`,
      buttons: [{ label: "Cancel", value: null }, { label: "Save", primary: true,
        onClick: async (m) => (await deskAsk({ ticker: $("[data-pv]", m).value.split("\n") })).desk_news }] });
    if (!got) return;
    o.undoPoint("desk");
    ep.desk_news = { ...(ep.desk_news || {}), ticker: got.ticker };
    o.redraw();
    toast(got.ticker.length ? "Ticker changed: quick" : "No ticker");
  };
  const good = async (b) => busy(b, "Saving…", async () => {
    info = await api("POST", "/api/method/approve", { id: o.id(), ok: !info.ok });
    toast(info.ok ? `Approved: ${info.approved} of ${info.needed}` : "Taken back");
  }).finally(paint);

  const pickCase = (i, el) => {
    if (el.dataset.mp === "case-chapter") return setCase({ chapter: { line: kase.r.lines[i], word: el.value } }, el, () => `Shot ${i + 1}: ${el.value}`);
    const no = el.value.trim() === "" ? null : Number(el.value);
    return setCase({ no }, el, (cf) => (cf.no ? `Case ${cf.no}: quick` : "The number is given at the first full render"));
  };
  const setAct = (i, el) => {
    const s = ep.shots[i];
    if (el.dataset.mp === "act-word" && !el.value) return;
    const was = JSON.stringify(s.act);
    o.undoPoint();                                   // (the shots only: the timeline took the same point as the field changed)
    try { if (el.dataset.mp === "act-word") s.act = { ...s.act, word: el.value }; else actSet(ep, i, el.value); } catch (e) { paint(); throw e; }
    o.redraw();
    if (JSON.stringify(s.act) !== was) toast(`Shot ${i + 1}: ${actText(ep.cast[actWho(ep)], s.act.state)} on “${s.act.word}”: full re-render`);
  };
  let working = false;                 // a change that asks the studio is running: no second one, from any shot
  const oneAtATime = (fn) => guard(async (i, el) => {
    if (working) { paint(); return toast("One moment, the last change is still being made", true); }
    working = true;
    try { await fn(i, el); } finally { working = false; }
  });
  const pick = oneAtATime(async (i, el) => (el.dataset.mp.startsWith("act-") ? setAct(i, el) : el.dataset.mp === "job" ? setJob(i, el) : el.dataset.mp === "mood" ? setMood(el)
    : el.dataset.mp.startsWith("case-") ? pickCase(i, el) : setStaging(el)));
  const click = oneAtATime(async (i, b) => {
    if (b.dataset.mp === "good") await good(b);
    else if (b.dataset.mp === "act-off") {
      o.undoPoint("act");
      actRemove(ep);
      o.redraw();
      $$("[data-act-ev]").forEach((x) => { x.closest(".tl-ev").hidden = true; });      // (the phone's popup isn't redrawn)
      toast("The prop is gone: full re-render (↩ Undo brings it back)");
    } else if (b.dataset.mp === "dress-off") {
      o.undoPoint("act");
      dressOff(ep, b.dataset.kind);
      o.redraw();
      toast(`${titleCase(b.dataset.kind)}: out of the room, full re-render (↩ Undo brings it back)`);
    }
    else if (b.dataset.mp === "ticker") await editTicker();
    else if (b.dataset.mp === "case-on") await setCase({ on: true }, b, (cf) => `A Case File${cf.no ? ` (case ${cf.no})` : ""}: quick`);
    else if (b.dataset.mp === "case-off") await setCase({ on: false }, b, () => "No Case File: quick (↩ Undo brings it back)");
    else if (b.dataset.mp === "case-signs") await editSigns();
    else if (b.dataset.mp === "fact" && ep.shots[i]) { o.undoPoint(); delete ep.shots[i].fact; o.redraw(); toast(`Shot ${i + 1}: no fact card`); }
  });
  load();
  // warn: outside the fold its block is in, so it's seen
  return { html: (i) => `<div class="mp" data-mp-i="${i}"></div>`, warn: (i) => `<p class="warn-text small mp-warned" data-mp-warn="${i}"></p>`, paint, pick, click, load };
}
