"use strict";
/* The method in the editor (pipeline/method.py, web/method_web.py): in every clip's panel what the method decided for its line
   (shot.job: yours to change when it's a number, comparison, thing, feeling or her), the video's staging (changing it directs
   the script again) and shape, the Void's quiet captions, and the "Good method video" button (3 approved: auto-make may use it).
   A Desk video also shows her mood (calm / gossip: the acting planned again), the ticker (as you type it), her label and
   the clip's fact card (Remove takes it off). A Case File (part 6: a mystery story or a yes-or-no question on the Stage)
   shows its number, the clip's chapter and a claim's two sign words; one that may be a Case File offers to make it one.
   Changes stay on the page until you save, like any other edit. */

const MP_STAGING = { stage: "Stage", on_location: "On location", face_to_face: "Face to face", together: "Together", desk: "Desk" };
const MP_SHAPE = { story: "a little story", explainer: "an explainer", list: "a list", conversation: "a chat between two", fakeout: "a fake-out" };
// the set the method picked itself (not yours): it goes when the staging changes, so the new staging picks its own place
const mpOwnSet = (ep, stagings) => !!ep.set && ep.staging !== "on_location" && !(stagings[ep.staging] || []).includes(ep.set);
const MP_CASE = { mystery: "a mystery story", claim: "a yes-or-no question" };
const MP_MOOD = { calm: "Calm, deadpan", gossip: "Gossipy: leans in, side-eye" };
const mpShots = (ep) => ep.shots.map(({ _tl, _k, ...x }) => (x.visual ? { ...x, visual: vzSaved(x.visual) } : x));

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
      ${paged ? "" : '<p class="muted small mp-note">No page: no fact cards, only her label (and a ticker if you type one or the AI picked one). Give the script a page in ✍ Script and direct it again for cards.</p>'}
      <p class="muted small mp-note">${calmed ? "The topic turned serious, so her mood was set to calm. " : serious.on ? "A serious topic is always told calm. " : ""}The mood changes how she acts and sounds, never her words: full re-render.
        ${n.label ? `Label: ${esc(n.label)} (from her Name box).` : "No label: her Name box is empty."}</p>
      <div class="mp-desk"><span>📰 Ticker: ${!english ? '<span class="muted">none in a translated video</span>'
        : ticker.length ? esc(ticker.join(" / ")) : '<span class="muted">none</span>'}</span>${english ? '<button data-mp="ticker">✏ Ticker</button>' : ""}</div>
      ${f && (f.values || []).length ? `<div class="mp-desk"><span>Fact card: <b>${esc(f.values.join(" / ") + unit)}</b>${f.means ? ` <span class="muted">${esc(f.means)}</span>` : ""}</span>
        <button class="danger" data-mp="fact" title="No fact card on this clip">🗑 Remove</button></div>` : ""}`;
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
      if (!same(before)) return toast("The clips changed meanwhile, so nothing changed", true);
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
    return `<div><b>🧭 The method</b> <span class="muted small">what it decided for this line</span></div>
      <div class="row"><label>What it does${what}</label>
        <label>Staging<select data-mp="staging">${options(Object.keys(MP_STAGING), ep.staging || "", MP_STAGING)}${ep.staging in MP_STAGING ? "" : '<option value="" selected>not picked yet</option>'}</select></label></div>
      <p class="muted small mp-note">${ep.shape ? `Told as ${esc(MP_SHAPE[ep.shape] || ep.shape)}. ` : ""}A new staging makes the shots again: full re-render.${free ? " A new job changes this clip only." : ""}</p>
      ${deskHtml(i)}
      ${caseHtml(i)}
      ${quiet ? '<p class="muted small">The Void: this video is quiet, with plain white captions and no pictures or extras. You can tick Big sentence text again in Text.</p>' : ""}
      <div class="btns mp-good">${good}${rendered ? `<span class="muted small">${info.approved} of ${info.needed} approved${info.ready ? ": auto-make may use the method" : ""}</span>` : ""}</div>
      ${info.why && rendered && !info.ok ? `<p class="muted small">${esc(info.why[0].toUpperCase() + info.why.slice(1))}.</p>` : ""}`;
  };
  const paint = () => $$("[data-mp-i]").forEach((el) => { el.innerHTML = inner(+el.dataset.mpI); });

  const setJob = async (i, el) => {
    const s = ep.shots[i], job = el.value;
    el.disabled = true;
    try {
      const r = await api("POST", "/api/method/job", { shots: mpShots(ep), line: i, job, title: ep.title, captions: { ...META.settings.captions, ...ep.captions } });
      if (!ep.shots.includes(s)) return toast("That clip is gone, so nothing changed", true);
      const got = r.shots[0];
      o.undoPoint();
      for (const k of ["job", "job_mine", "job_cam", "camera"]) if (k in got) s[k] = got[k]; else if (k !== "camera") delete s[k];
      if (!got.visual) delete s.visual;
      else if (!s.visual) s.visual = got.visual;     // (one you have stays as it is, a drawing on its way too)
      o.redraw();
      toast(r.note || `Clip ${i + 1}: ${info.jobs[got.job] || got.job}`, !!r.note);
    } finally { el.disabled = false; paint(); }
  };
  const setStaging = async (el) => {
    const was = { staging: ep.staging, set: ep.set, start: ep.start }, st = el.value;
    if (!st || st === ep.staging) return;
    if (!(await uiConfirm(`Film it ${MP_STAGING[st]}? The shots are made again from the script, with its own places and cameras. That means a full re-render. ↩ Undo brings the old shots back.`,
      { title: "Staging", ok: "🎬 Direct it again" }))) { el.value = ep.staging || ""; return; }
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
      if (!same(before)) return toast("The clips changed meanwhile, so nothing changed", true);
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
    if (el.dataset.mp === "case-chapter") return setCase({ chapter: { line: kase.r.lines[i], word: el.value } }, el, () => `Clip ${i + 1}: ${el.value}`);
    const no = el.value.trim() === "" ? null : Number(el.value);
    return setCase({ no }, el, (cf) => (cf.no ? `Case ${cf.no}: quick` : "The number is given at the first full render"));
  };
  const pick = guard(async (i, el) => (el.dataset.mp === "job" ? setJob(i, el) : el.dataset.mp === "mood" ? setMood(el)
    : el.dataset.mp.startsWith("case-") ? pickCase(i, el) : setStaging(el)));
  const click = guard(async (i, b) => {
    if (b.dataset.mp === "good") await good(b);
    else if (b.dataset.mp === "ticker") await editTicker();
    else if (b.dataset.mp === "case-on") await setCase({ on: true }, b, (cf) => `A Case File${cf.no ? ` (case ${cf.no})` : ""}: quick`);
    else if (b.dataset.mp === "case-off") await setCase({ on: false }, b, () => "No Case File: quick (↩ Undo brings it back)");
    else if (b.dataset.mp === "case-signs") await editSigns();
    else if (b.dataset.mp === "fact" && ep.shots[i]) { o.undoPoint(); delete ep.shots[i].fact; o.redraw(); toast(`Clip ${i + 1}: no fact card`); }
  });
  load();
  return { html: (i) => `<div class="mp" data-mp-i="${i}"></div>`, paint, pick, click, load };
}
