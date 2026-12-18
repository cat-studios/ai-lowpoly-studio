"use strict";
/* The method in the editor (pipeline/method.py, web/method_web.py): in every clip's panel what the method decided for its line
   (shot.job: yours to change when it's a number, comparison, thing, feeling or her), the video's staging (changing it directs
   the script again) and shape, the Void's quiet captions, and the "Good method video" button (3 approved: auto-make may use it).
   Changes stay on the page until you save, like any other edit. */

const MP_STAGING = { stage: "Stage", on_location: "On location", face_to_face: "Face to face", together: "Together", desk: "Desk" };
const MP_SHAPE = { story: "a little story", explainer: "an explainer", list: "a list", conversation: "a chat between two", fakeout: "a fake-out" };
// the set the method picked itself (not yours): it goes when the staging changes, so the new staging picks its own place
const mpOwnSet = (ep, stagings) => !!ep.set && ep.staging !== "on_location" && !(stagings[ep.staging] || []).includes(ep.set);

/* o = {ep, root, id(), undoPoint(what), redraw(), redirect(point): the script directed again (point: it takes the undo point)} */
function methodPanel(o) {
  const ep = o.ep;
  let info = null;                                   // GET /api/method[/<id>]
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
      ${quiet ? '<p class="muted small">The Void: this video is quiet, with plain white captions and no pictures or extras. You can tick Big sentence text again in Text.</p>' : ""}
      <div class="btns mp-good">${good}${rendered ? `<span class="muted small">${info.approved} of ${info.needed} approved${info.ready ? ": auto-make may use the method" : ""}</span>` : ""}</div>
      ${info.why && rendered && !info.ok ? `<p class="muted small">${esc(info.why[0].toUpperCase() + info.why.slice(1))}.</p>` : ""}`;
  };
  const paint = () => $$("[data-mp-i]").forEach((el) => { el.innerHTML = inner(+el.dataset.mpI); });

  const setJob = async (i, el) => {
    const s = ep.shots[i], job = el.value;
    el.disabled = true;
    try {
      const shots = ep.shots.map(({ _tl, _k, ...x }) => (x.visual ? { ...x, visual: vzSaved(x.visual) } : x));
      const r = await api("POST", "/api/method/job", { shots, line: i, job, title: ep.title, captions: { ...META.settings.captions, ...ep.captions } });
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
  const good = async (b) => busy(b, "Saving…", async () => {
    info = await api("POST", "/api/method/approve", { id: o.id(), ok: !info.ok });
    toast(info.ok ? `Approved: ${info.approved} of ${info.needed}` : "Taken back");
  }).finally(paint);

  const pick = guard(async (i, el) => (el.dataset.mp === "job" ? setJob(i, el) : setStaging(el)));
  const click = guard(async (i, b) => { if (b.dataset.mp === "good") await good(b); });
  load();
  return { html: (i) => `<div class="mp" data-mp-i="${i}"></div>`, paint, pick, click, load };
}
