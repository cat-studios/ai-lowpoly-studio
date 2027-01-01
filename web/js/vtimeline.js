// ▶ The video editor's body: tools on the left (Script, Add, Look: c.tools), the video in the middle, the picked shot on the
// right, the toolbar and the timeline below - tracks laid out in seconds under one playhead: shots, voice (with word ticks),
// on-screen text, cast, sound + ambience. Edits on the timeline: drag a shot to reorder it, drag its right edge to trim, split,
// merge with the next, delete, undo. Each shot carries `_tl` (its timing in the render it was tagged from; dropped on save); a
// shot without fresh timing is estimated from its words.
// The tool and the picked shot are two boxes with a state of their own (T.panel, T.sel): a tap on a shot never closes a tool.
// Between 760 and 1100 px there is room for one of them (T.side), on a phone the shot opens in a popup.

// what the 3D frames depend on = run_episode.picture_key minus PICTURE_SKIP / SHOT_SKIP (keep these in step)
const VT_SKIP_TOP = ["captions", "branding", "look", "look_preset", "look_usual", "music", "ambience", "translations", "hook_style",
  "brainrot", "idea", "series", "batch", "remix", "variation_of", "script", "source", "shape",
  "staging", "staging_scores", "desk_news", "case_file", "taken_off"];
const VT_SKIP_SHOT = ["sfx", "sfx_auto", "sfx_at", "sfx_volume", "hud", "phone", "texts", "job", "job_mine", "job_cam", "fact", "_tl", "_k"];
const VT_DIRECTED = ["set", "start", "co_stars", "brainrot", "captions", "staging", "staging_scores", "drift", "dress", "neon", "desk_news", "case_file", "taken_off"];    // what directing sets besides the shots
let VT_N = 0;
const vtKey = (s) => (s._k ||= ++VT_N);      // a shot's own number while the page is open: it stays with it through moves, cuts and undo
const emptyShot = () => ({ action: "idle", camera: "medium", move: "static", expression: "neutral", line: "" });
// what of the look is in the frames themselves, not only in the last pass (run_episode: render_res, samples, dof, glide, soft_light)
function vtLook(ep) {
  if (typeof META === "undefined") return null;
  const l = { ...META.settings?.look, ...META.presets?.[ep.look_preset], ...ep.look };
  return [...["dof", "glide", "soft_light"].map((k) => !!l[k]), l.hd_res || null, l.samples || (l.hd_res ? 8 : l.sharp_pixels ? 1 : 4)];
}
// {character: what they wear when the video doesn't say}, from the closet (wears.js); a render writes it into the video (run_episode.keep_outfits)
// (drawn: the video as it was rendered: it keeps an outfit that was deleted since, which now counts as usual)
let VT_USUAL = {}, VT_CLOSET = null;            // VT_CLOSET = the outfits there are, null = not known yet
function vtOutfits(ep, drawn) {
  const cast = Object.keys(VT_USUAL).length ? [mainId(ep), ...(ep.co_stars || []).map((c) => c?.id || c)] : [];
  return Object.entries({ ...Object.fromEntries(cast.filter((c) => VT_USUAL[c]).map((c) => [c, VT_USUAL[c]])),
    ...Object.fromEntries(Object.entries(ep.outfits || {}).filter(([, id]) => drawn || !VT_CLOSET || VT_CLOSET.has(id))) }).sort(([a], [b]) => (a < b ? -1 : 1));
}
function vtPicture(ep, drawn) {
  const top = Object.fromEntries(Object.entries({ ...ep, outfits: vtOutfits(ep, drawn) }).filter(([k]) => !VT_SKIP_TOP.includes(k) && k !== "shots")
    .sort(([a], [b]) => (a < b ? -1 : 1)));                    // (undo puts a removed one back at the end)
  top.shots = (ep.shots || []).map((s) => Object.fromEntries(Object.entries(s).filter(([k]) => !VT_SKIP_SHOT.includes(k))));
  top._look = vtLook(ep);
  if (top.cta) top.cta = { ...top.cta, message: "", ai: undefined };          // (the DM's message is never in the picture)
  return JSON.stringify(top, (k, v) => (k === "_job" || k === "_prev" || k === "_fail" ? undefined : v));      // (visuals.js's own notes)
}
const vtClock = (t) => `${Math.floor(t / 60)}:${(t % 60).toFixed(1).padStart(4, "0")}`;

// c = { ep, TL (mutable), tile(t), fixBody(i, extra), bindFix(root, i, after), issues(i), main, runs(), openShotFix(i, m), save(m), id,
//       tools: [[key, icon, label, [[panel, label]]]], panel (the one open at first, "" = none), panelHtml(key), panelBind(key, box), changed(),
//       pictures(button) = Choose pictures }
// The editor lives on the Create page (#create/<id>); `c.id` is read each time (a new video gets its id on its first save).
function veTimeline(c) {
  const { ep } = c;
  const T = { z: 0, sel: ep.shots.length === 1 ? 0 : null, t: 0, undo: [], playing: false, raf: 0, m: null, lost: new Map(), panel: c.panel || "", side: "tool", tab: {} };
  const narrow = () => matchMedia("(max-width: 760px)").matches;
  // the times of a render belong to the shots as they were sent to it (T.sent): each finds its own, wherever it is now
  const says = (s) => JSON.stringify([s.line || "", s.speaker || "", s.beat_group ?? null]);
  const order = () => ep.shots.map((s) => ({ k: vtKey(s), says: says(s), duration: s.duration }));
  T.sent = { render: order(), preview: order() };
  const tag = () => {
    ep.shots.forEach((s) => delete s._tl);
    const sent = T.sent[c.TL.src === "render" ? "render" : "preview"], now = new Map(ep.shots.map((s) => [vtKey(s), s]));
    for (const r of c.TL.shots || []) {
      const was = sent[r.shot], s = was && now.get(was.k);
      if (s) s._tl = { ...r, ...(says(s) !== was.says ? { edited: true } : {}), ...(s.duration !== was.duration ? { trimmed: true } : {}) };
    }
  };
  tag();

  // timing: the render's own, else run_episode's rule (max(duration, lead + speech + tail)) with ~0.38 s a word
  const words = (s) => (s.line || "").split(/\s+/).filter(Boolean);
  const fresh = (s) => s._tl && !s._tl.edited;
  const leadOf = (s, i) => (fresh(s) ? s._tl.lead : i ? 0.15 : 0.85);
  const talkOf = (s) => (fresh(s) ? s._tl.talk : words(s).length * 0.38);
  const minLen = (s, i) => Math.round((leadOf(s, i) + talkOf(s) + 0.25) * 10) / 10;
  const lenOf = (s, i) => (fresh(s) && !s._tl.trimmed ? s._tl.end - s._tl.start
    : Math.max(s.duration || (words(s).length ? 0 : 2), minLen(s, i)));
  const lay = () => {
    let t = 0;
    const st = ep.shots.map((s, i) => { const a = t; t += lenOf(s, i); return a; });
    return { st, total: t };
  };
  const shotAt = (t, L) => { let i = L.st.length - 1; while (i > 0 && L.st[i] > t) i--; return i; };
  const spk = (s) => s.speaker || c.main;

  // undo: snapshots of the shots and cast before each change
  // (withScript: 🪄 Make it better changes the script too, and a script goes with its source; other edits leave it out, so undoing a trim keeps typed text)
  // (directing, withScript "direct" or true: also what directing sets on the video - its staging, place, start...)
  // ("wear": only the clothes)
  const filmedBy = (s) => JSON.stringify([s.hand?.camera, s.events, ep.cast]);      // (T.lost is true only as long as this is)
  const point = (now) => { if (T.undo[T.undo.length - 1] !== now) T.undo.push(now); if (T.undo.length > 60) T.undo.shift(); };      // (the field's own undo point may be there already)
  const shotsNow = () => ({ shots: ep.shots, cast: ep.cast, hand: ep.hand || null, set_variants: ep.set_variants || null }), snap = () => JSON.stringify(shotsNow());
  // a shot's fields, beside the video or in the phone's popup: every change is one undo, typed words as one (a field tells each letter first)
  const fields = (el) => {
    el.addEventListener("input", () => { T.pend ??= snap(); }, true);
    el.addEventListener("change", () => { point(T.pend ?? snap()); T.pend = null; }, true);
  };
  const settle = () => { if (T.pend && T.pend !== snap()) point(T.pend); T.pend = null; };      // (typed, and the field was never left)
  const push = (withScript) => {
    settle();
    point(JSON.stringify(withScript === "wear" ? { outfits: ep.outfits || null } : { ...shotsNow(), ...(withScript === true ? { script: ep.script || "", source: ep.source } : {}),
      ...(withScript ? { top: Object.fromEntries(VT_DIRECTED.map((k) => [k, ep[k]])) } : {}) }));
  };
  const undo = () => {
    settle();
    const u = T.undo.pop();
    if (!u) return toast("Nothing to undo");
    const v = JSON.parse(u);
    if ("outfits" in v) { if (v.outfits) ep.outfits = v.outfits; else delete ep.outfits; }
    else { ep.shots = v.shots; if (v.cast) ep.cast = v.cast; else delete ep.cast; if (v.hand) ep.hand = v.hand; else if ("hand" in v) delete ep.hand; if (v.set_variants) ep.set_variants = v.set_variants; else if ("set_variants" in v) delete ep.set_variants; }
    if (v.top) for (const k of VT_DIRECTED) { if (k in v.top) ep[k] = v.top[k]; else delete ep[k]; }
    if ("script" in v) {
      if (ep.script !== v.script) ctaForget(ep);       // (its secret was about the script that goes)
      ep.script = v.script;
      if (JSON.stringify(ep.source) !== JSON.stringify(v.source)) { if ("source" in v) ep.source = v.source; else delete ep.source; }
    }
    if (c.TL.shots?.length) tag();           // a preview may have come in since that step
    T.sel = T.sel !== null && T.sel < ep.shots.length ? T.sel : null;
    toast("Undone");                         // (over what the undone step said)
    refresh();
  };

  const html = () => `<div class="vt">
    <div class="vt-top">
      <div class="vt-rail">${c.tools.map(([k, ic, l]) => `<button data-tool="${k}" aria-controls="vt-tool">${ic}<span>${esc(l)}</span></button>`).join("")}</div>
      <div class="vt-insp vt-tool" id="vt-tool"></div>
      <div class="vt-stage"><div class="vt-mon"></div></div>
      <div class="vt-insp vt-pick"></div>
    </div>
    <div class="vt-bar">
      <button data-vt="play" title="Play / pause (Space)">▶</button>
      <span class="vt-time mono"></span>
      <span class="vt-src muted small"></span>
      <span class="vt-gap"></span>
      <button data-vt="undo" title="Undo (Ctrl+Z)">↩ Undo</button>
      <button data-vt="add" title="A new shot after the one under the playhead">➕ Shot</button>
      <button data-vt="split" data-need title="Cut the picked shot in two, at the playhead when it's in there (S: the shot under the playhead)">✂ Split</button>
      <button data-vt="merge" data-need title="Join the picked shot with the next one">🔗 Merge</button>
      <button data-vt="del" data-need title="Delete the picked shot (Delete)">🗑 Delete</button>
      <button data-vt="d3" data-need title="The picked shot in 3D: play it, look around in it">🧊 3D</button>
      <span class="vt-zoom"><button data-vt="zout" title="Zoom out" aria-label="Zoom out">−</button><button data-vt="zin" title="Zoom in" aria-label="Zoom in">+</button></span>
      <details class="vt-menu"><summary class="btn">👀 Preview</summary><div>
        <button data-vt="storyboard"><b>👀 Storyboard</b><span>A picture of every shot</span></button>
        <button data-vt="rough"><b>🎞 Rough preview</b><span>A quick video, not pretty</span></button>
        <button data-vt="pictures"><b>🖼 Choose pictures</b><span>The AI adds pictures to what she says</span></button></div></details>
    </div>
    <div class="vt-tracks"></div>
    <p class="muted small vt-tip">Drag a shot to move it, drag its right edge to make it longer. Space plays.</p>
  </div>`;

  // ---- tracks ----
  const tracksHtml = () => {
    const L = lay(), z = T.z, W = Math.max(L.total * z + 40, 200);
    const px = (t) => (t * z).toFixed(1);
    const cell = (i, inner) => `<div class="vt-cell" data-i="${i}" style="left:${px(L.st[i])}px;width:${px(lenOf(ep.shots[i], i))}px">${inner}</div>`;
    const pic = (s) => {
      if (!s._tl) return "";
      const st = c.TL.pics ? `background-image:url('${c.TL.pics[s._tl.tile]}');background-size:cover;background-position:center` : c.tile(s._tl.tile);
      return st ? `<span class="vt-pic" style="${st}"></span>` : "";
    };
    const shots = ep.shots.map((s, i) => {
      const bad = c.issues(i);
      return `<div class="vt-clip vt-shot ${fresh(s) ? "" : "est"} ${T.sel === i ? "on" : ""} ${bad.some((x) => x.level === "warn") ? "warn" : ""}"
        data-i="${i}" style="left:${px(L.st[i])}px;width:${px(lenOf(s, i))}px" title="${esc(bad.map((x) => x.what).join("\n") || s.line || "")}">
        ${pic(s)}<span class="vt-lab"><b class="mono">${i + 1}</b> ${s.hand?.camera && T.lost.get(s._k) !== filmedBy(s) ? "By hand" : esc(nameOfWord("camera", s.camera || "medium"))}${s.light ? ` · ${esc(nameOfWord("light", s.light))}` : ""}${bad.length ? " ⚠" : ""}
          ${s.cutaway ? `<br>📷 ${esc(s.cutaway)}` : ""}${s.visual ? `<br>🖼 ${esc(s.visual.word)}` : ""}</span>
        <span class="vt-trim" data-trim="${i}" title="Drag to make it longer or shorter"></span></div>`;
    }).join("");
    // one voice clip per script line (shots of one beat group are voiced as one take)
    const voice = [];
    ep.shots.forEach((s, i) => {
      if (!s.line) return;
      const a = L.st[i] + leadOf(s, i), b = a + Math.max(0.2, talkOf(s)), g = s.beat_group, last = voice[voice.length - 1];
      const ticks = fresh(s) ? (s._tl.word_t || []).map((w) => a + w) : [];
      if (last && g !== undefined && g !== null && last.g === g && last.who === spk(s) && last.end === i - 1) {
        Object.assign(last, { b, end: i, text: last.text + " " + s.line, ticks: last.ticks.concat(ticks) });
      } else voice.push({ i, end: i, a, b, g, who: spk(s), text: s.line, ticks });
    });
    const voiceHtml = voice.map((v) => `<div class="vt-clip vt-voice ${v.who === c.main ? "main" : ""} ${T.sel !== null && T.sel >= v.i && T.sel <= v.end ? "on" : ""}"
        data-i="${v.i}" style="left:${px(v.a)}px;width:${px(Math.max(v.b - v.a, 0.2))}px" title="${esc(v.text)}">
        ${v.ticks.map((t) => `<i class="vt-tick" style="left:${px(t - v.a)}px"></i>`).join("")}
        <span class="vt-lab">${v.who !== c.main ? `<b>${esc(titleCase(v.who))}:</b> ` : ""}${esc(v.text)}</span></div>`).join("");
    const chips = (list) => list.map((x) => `<span class="vt-chip ${x[1] || ""}" title="${esc(x[0])}">${esc(x[0])}</span>`).join("");
    const hudText = (h) => h.text || h.name || (h.parts || []).join(" / ");
    const text = ep.shots.map((s, i) => (s.hud || []).length ? cell(i, chips(s.hud.map((h) =>
      [`${nameOfWord("hud", h.kind)}${hudText(h) ? ": " + hudText(h) : ""}${h.value !== undefined && h.value !== null ? " " + h.value : ""}`])))
      : "").join("");
    const cast = ep.shots.map((s, i) => (s.events || []).length ? cell(i, chips(s.events.map((e) => [`${castName(ep, e.who)} ${nameOfWord("event", e.do)}`]))) : "").join("");
    const sound = ep.shots.map((s, i) => {
      const own = "sfx" in s ? [].concat(s.sfx).filter(Boolean).map((x) => [soundName(x)]) : [].concat(s._tl?.sfx || []).filter(Boolean).map((x) => [soundName(x), "faint"]);
      return own.length ? cell(i, chips(own)) : "";
    }).join("");
    const amb = c.runs().map((r) => {
      const a = L.st[r.idx[0]], b = L.st[r.idx[r.idx.length - 1]] + lenOf(ep.shots[r.idx[r.idx.length - 1]], r.idx[r.idx.length - 1]);
      const name = ep.ambience === "" ? "no background sound" : ep.ambience && ep.ambience !== "auto" ? soundName(ep.ambience) : "";
      return `<div class="vt-amb" data-panel="scenes" style="left:${px(a)}px;width:${px(b - a)}px" title="${esc(r.sid)}">${esc(placeName(r.sid))}${name ? ` · ${esc(name)}` : ""}</div>`;
    }).join("");
    const step = z >= 60 ? 1 : z >= 25 ? 2 : 5;
    const ruler = Array.from({ length: Math.floor(L.total / step) + 1 }, (_, k) => k * step)
      .map((t) => `<span class="vt-sec" style="left:${px(t)}px">${vtClock(t).replace(/\.0$/, "")}</span>`).join("");
    const row = (lab, cls, inner, panel) => `<div class="vt-row ${cls}">${panel
      ? `<button class="vt-name" data-panel="${panel}" title="Open ${esc(nameOf(panel))}">${lab}</button>` : `<span class="vt-name">${lab}</span>`}
      <div class="vt-lane" style="width:${W}px">${inner}</div></div>`;
    return `<div class="vt-scroll"><div class="vt-inner" style="width:${W + 74}px">
      ${row("", "vt-ruler", ruler)}
      ${row("🎞 Shots", "r-shots", shots, "scenes")}
      ${row("🎙 Voice", "r-voice", voiceHtml)}
      ${row("🔤 Text", "r-text", text, "text")}
      ${row("👥 Cast", "r-cast", cast, "cast")}
      ${row("🔊 Sound", "r-sound", sound + amb, "sound")}
      <div class="vt-head" style="left:${74 + T.t * z}px"></div>
    </div></div>`;
  };

  // ---- monitor + playhead ----
  const vid = () => $(".vt-video", T.m);
  const showAt = (t) => {        // the playhead's time on the timeline -> the picture / the video's time
    const L = lay(), i = shotAt(t, L), s = ep.shots[i];
    $(".vt-time", T.m).textContent = `${vtClock(t)} / ${vtClock(L.total)}${s ? ` · shot ${i + 1}` : ""}`;
    const head = $(".vt-head", T.m);
    if (head) head.style.left = `${74 + t * T.z}px`;
    const none = $(".vt-none", T.m), img = $(".vt-img", T.m);
    if (img) {
      const p = s && s._tl && c.TL.pics ? c.TL.pics[s._tl.tile] : "";
      img.hidden = !p;
      if (p && img.getAttribute("src") !== p) img.src = p;
      none.textContent = p ? "" : c.TL.shots?.length ? "This shot isn't in the preview. Make a new one with 👀 Preview" : "No video yet. 👀 Preview shows it before you render";
    }
    return { L, i, s };
  };
  const seek = (t) => {
    const L = lay();
    T.t = Math.max(0, Math.min(t, L.total));
    const { i, s } = showAt(T.t);
    const v = vid();
    if (v && s && s._tl) v.currentTime = s._tl.start + Math.min(T.t - L.st[i], s._tl.end - s._tl.start - 0.02);
  };
  const follow = () => {        // the video plays -> the playhead follows (the render's order, so it jumps after a reorder)
    const v = vid();
    if (!v) return;
    const L = lay(), vt = v.currentTime;
    const i = ep.shots.findIndex((s) => s._tl && vt >= s._tl.start && vt < s._tl.end);
    if (i >= 0) { T.t = L.st[i] + (vt - ep.shots[i]._tl.start); showAt(T.t); }
  };
  const play = (on) => {
    if (on) T.d3?.close();                 // (the video would play behind it)
    T.playing = on;
    const b = $('[data-vt="play"]', T.m);
    if (b) b.textContent = on ? "⏸" : "▶";
    cancelAnimationFrame(T.raf);
    const v = vid();
    if (v) { if (on) v.play().catch(() => play(false)); else v.pause(); }
    if (!on) return;
    let last = performance.now();
    const tick = (now) => {
      if (!T.playing || !document.body.contains(T.m)) return;
      if (v) { follow(); if (v.ended) return play(false); }
      else {                     // no video: step the pictures along
        T.t += (now - last) / 1000;
        if (T.t >= lay().total) { T.t = 0; showAt(0); return play(false); }
        showAt(T.t);
      }
      last = now;
      T.raf = requestAnimationFrame(tick);
    };
    T.raf = requestAnimationFrame(tick);
  };

  // ---- the two boxes: a tool on the left, the picked shot on the right ----
  const groupOf = (k) => c.tools.find(([, , , tabs]) => tabs.some(([p]) => p === k));
  const nameOf = (k) => groupOf(k)[3].find(([p]) => p === k)[1];
  const sideNow = () => (T.panel && T.side === "tool" ? "tool" : "clip");
  // Redrawing a box. It is left alone while its content is the same, and while a field in it is being typed in or picked from (it's
  // drawn once you leave the field). A redraw keeps its place, what is folded open, the field you are in (found again by its
  // data-... names) and what a running job said on its button or line (data-busy), also while another tool was open.
  const held = {};                                                      // what a box showed -> its busy buttons and lines
  const spotOf = (el) => el.tagName + [...el.attributes].filter((x) => x.name.startsWith("data-") && x.name !== "data-busy").map((x) => `[${x.name}=${JSON.stringify(x.value)}]`).join("");
  const hold = (box) => { held[box.dataset.what] = $$("[data-busy]", box); };
  const inUse = (box) => {
    const el = document.activeElement;
    return box.contains(el) && (el === T.open || (/^(INPUT|TEXTAREA)$/.test(el.tagName) && !/checkbox|radio/.test(el.type) && el.value !== el.defaultValue));
  };
  const fill = (box, what, html, bind) => {
    const same = box.dataset.what === what, top = box.scrollTop, folds = $$("details", box).map((d) => d.open);
    if (same && inUse(box)) { T.wait = true; return; }
    const at = same && box.contains(document.activeElement) ? document.activeElement : null, a = at?.selectionStart, b = at?.selectionEnd;
    const spot = at && spotOf(at), nth = at ? $$(spot, box).indexOf(at) : -1;
    if (!same || box.vtHtml !== html) {
      hold(box);
      box.onchange = box.oninput = box.onclick = null;                  // the last content's own handlers (bindFix, the Script panel)
      box.innerHTML = box.vtHtml = html;
      box.dataset.what = what;
      for (const old of held[what] || []) {
        const el = "busy" in old.dataset && (old.id ? $("#" + old.id, box) : $(spotOf(old), box));
        if (el) { old.className = el.className; old.hidden = el.hidden; el.replaceWith(old); }
      }
    }
    if (bind) bind();
    const now = $$("details", box);
    if (same && now.length === folds.length) now.forEach((d, k) => { d.open = folds[k]; });
    box.scrollTop = same ? top : 0;
    const el = nth >= 0 && $$(spot, box)[nth];
    if (!el || el === document.activeElement) return;
    el.focus({ preventScroll: true });
    if (typeof a === "number") el.setSelectionRange(a, b);
  };
  const drawTool = () => {
    const box = $(".vt-tool", T.m), k = T.panel;
    if (!k) return fill(box, "", "");
    const [, , name, tabs] = groupOf(k), html = `<div class="vt-ihead">${tabs.length > 1 ? tabs.map(([p, l]) => `<button class="chip-btn ${p === k ? "on" : ""}" data-panel="${p}" aria-pressed="${p === k}">${esc(l)}</button>`).join("") : `<b>${esc(name)}</b>`}
      <span class="vt-gap"></span><button class="ghost" data-panel="" title="Close" aria-label="Close">✕</button></div>${c.panelHtml(k)}`;
    fill(box, k, html, () => c.panelBind && c.panelBind(k, box));
  };
  const drawPick = () => {
    const box = $(".vt-pick", T.m), i = T.sel, s = ep.shots[i];
    if (narrow()) return fill(box, "", "");                               // (the popup has it)
    if (!s) return fill(box, "", `<p class="vt-hint">${ep.shots.length ? "Tap a shot below to change it." : "No shots yet. Make them from the script, or add one with ➕ Shot."}</p>`);
    fill(box, "shot" + vtKey(s), `<div class="vt-ihead"><b>Shot ${i + 1}</b> <span class="muted small">${fresh(s) ? "" : "about "}${lenOf(s, i).toFixed(1)} seconds</span>
        <span class="vt-gap"></span>
        <button data-vt="left" title="Move this shot earlier" aria-label="Move this shot earlier" ${i ? "" : "disabled"}>←</button><button data-vt="right" title="Move this shot later" aria-label="Move this shot later" ${i < ep.shots.length - 1 ? "" : "disabled"}>→</button>
        <button class="ghost" data-vt="unpick" title="Close" aria-label="Close">✕</button></div>
      ${c.fixBody(i, `<div class="btns"><button data-vt="d3" title="Play it and look around in it, here">🧊 See it in 3D</button><button data-vt="blender" title="Build this video's scene (no render) and open it at this shot in the Blender that's open on the studio PC">🧊 Open in Blender</button></div>`)}`,
      () => c.bindFix(box, i, () => { refresh(); }));
  };
  // a field that changed is being left: the boxes wait until the click or Tab that left it has landed, else its target is gone
  let down = false, late = false;
  const WATCH = ["pointerdown", "pointermove", "pointerup", "pointercancel", "keydown", "input", "change", "focusout"], phone = matchMedia("(max-width: 760px)");
  const watch = (e) => {
    if (!T.m || !document.body.contains(T.m)) { phone.removeEventListener("change", turned); return WATCH.forEach((n) => document.removeEventListener(n, watch, true)); }
    const el = e.target, box = el.closest?.(".vt-insp"), menu = el.tagName === "SELECT";
    if (e.type === "pointerdown") down = !menu;                          // (a list that opens may keep the release to itself)
    else if (e.type.startsWith("pointer")) { if (!e.buttons) down = false; }
    if (menu && (e.type === "pointerdown" || e.type === "keydown")) T.open = el;      // its list may be open: until a choice, or it's left
    if (e.type === "change" || e.type === "focusout") { if (T.open === el) T.open = null; if (T.wait) soon(); }
    if (box && (e.type === "input" || e.type === "change")) box.vtHtml = null;         // it shows something else than was drawn
    if (e.type === "change" && /^(INPUT|TEXTAREA)$/.test(el.tagName)) el.defaultValue = el.value;      // (taken in: no longer being typed)
  };
  const turned = () => { if (T.m && document.body.contains(T.m) && $(".vt", T.m)) refresh(); };      // (a tablet turned: the shot has a box, or none)
  WATCH.forEach((n) => document.addEventListener(n, watch, true));
  phone.addEventListener("change", turned);
  const soon = () => {
    if (late) return;
    late = true;
    const go = () => { if (down) return setTimeout(go, 30); late = false; if (document.body.contains(T.m) && $(".vt", T.m)) inspect(); };
    setTimeout(go);
  };
  const inspect = () => {
    if (window.event?.type === "change") return soon();
    T.wait = false;
    const vt = $(".vt", T.m), on = T.panel && groupOf(T.panel)[0];
    vt.dataset.tool = T.panel;
    vt.dataset.side = sideNow();
    $$("[data-tool]", vt).forEach((b) => { b.classList.toggle("on", b.dataset.tool === on); b.setAttribute("aria-expanded", b.dataset.tool === on); });
    $$("[data-need]", vt).forEach((b) => { b.disabled = !ep.shots[T.sel]; });
    drawTool();
    drawPick();
  };
  // k = a tool's panel, "" = close the tool, "clip" = to the picked shot (a phone has no room for a tool beside it)
  const panel = (k) => {
    if (k === "clip") { T.side = "clip"; if (narrow()) T.panel = ""; }
    else { T.panel = k; T.side = "tool"; if (k) T.tab[groupOf(k)[0]] = k; }
    inspect();
    if (narrow() && k && k !== "clip") $(".vt-tool", T.m).scrollIntoView({ block: "start", behavior: "smooth" });
  };
  const tool = (g) => {                                                   // a button on the left: opens its tool, or closes it
    const open = T.panel && groupOf(T.panel)[0] === g && $(".vt-tool", T.m).getClientRects().length;
    panel(open ? "" : T.tab[g] || c.tools.find(([k]) => k === g)[3][0][0]);
  };
  const pick = (i) => {
    T.sel = i;
    T.side = "clip";
    if (narrow()) { c.openShotFix(i, T.m); return; }
    refresh();
  };

  // ---- edits ----
  const groupNext = () => Math.max(0, ...ep.shots.map((s) => +s.beat_group || 0)) + 1;
  const edited = (s) => { if (s._tl) s._tl.edited = true; };
  const unpair = (i) => {        // a shot moved away from the rest of its line is voiced on its own
    const s = ep.shots[i], g = s.beat_group;
    if (g === undefined || g === null) return;
    if (ep.shots[i - 1]?.beat_group !== g && ep.shots[i + 1]?.beat_group !== g) { delete s.beat_group; edited(s); }
  };
  const move = (from, to) => {
    if (to === from || to < 0 || to >= ep.shots.length) return;
    push();
    vzKeep(ep.shots, () => {
      const [s] = ep.shots.splice(from, 1);
      ep.shots.splice(to, 0, s);
      unpair(to);
      if (ep.shots[from]) unpair(Math.min(from, ep.shots.length - 1));
    });
    T.sel = to;
    refresh();
  };
  const add = () => {            // a new standing shot after the one under the playhead, in its place
    const i = ep.shots.length ? shotAt(T.t, lay()) : -1, prev = ep.shots[i] || {};
    push();
    vzKeep(ep.shots, () => { ep.shots.splice(i + 1, 0, { ...emptyShot(), ...(prev.set ? { set: prev.set } : {}) }); });
    T.sel = i + 1;
    T.side = "clip";
    refresh();
    seek(lay().st[i + 1] + 0.01);
    if (narrow()) c.openShotFix(i + 1, T.m);
  };
  const split = (i) => {          // i = the picked shot (the button), none = the one under the playhead (S)
    const L = lay(), own = i !== undefined;
    if (!own) i = shotAt(T.t, L);
    const s = ep.shots[i], len = lenOf(s, i), out = (x) => x < 0.2 || x > len - 0.2;
    let off = T.t - L.st[i];
    if (own && out(off)) off = len / 2;                                   // (the playhead is elsewhere: in the middle)
    if (out(off)) return toast(own ? "This shot is too short to split" : "Put the playhead inside a shot, away from its ends", true);
    const w = words(s);
    const b = JSON.parse(JSON.stringify(s));
    for (const k of ["events", "arrive", "sfx", "sfx_auto", "sfx_at", "cutaway", "hud", "show", "to", "visual", "_k"]) delete b[k];      // (act: actSplit, hand: byhand.split)
    if (w.length > 1) {          // cut the line at the word being said (word times from the render, else by position)
      const wt = fresh(s) ? s._tl.word_t || [] : [];
      let k = wt.length === w.length ? wt.filter((x) => s._tl.lead + x < off).length : Math.round(w.length * off / len);
      k = Math.max(1, Math.min(w.length - 1, k));
      push();
      s.line = w.slice(0, k).join(" "); b.line = w.slice(k).join(" ");
      s.beat_group = b.beat_group = s.beat_group ?? groupNext();    // still one take: the voice is split by word weight
      delete s.duration; delete b.duration;
    } else {
      push();
      s.duration = Math.round(off * 10) / 10; b.duration = Math.round((len - off) * 10) / 10;
      if (w.length) delete b.line;
    }
    if (b.action && META.catalog.anims[b.action]?.moves) b.action = "idle";
    actSplit(s, b);
    byhand.split(s, b, off / len, len);
    edited(s); edited(b);
    ep.shots.splice(i + 1, 0, b);
    T.sel = i + 1;
    refresh();
    toast(`Shot ${i + 1} split in two`);
  };
  const merge = () => {
    const i = T.sel, s = ep.shots[i], n = ep.shots[i + 1];
    if (!s) return toast("Pick a shot first", true);
    if (!n) return toast("That's the last shot - nothing to join it with", true);
    if (s.line && n.line && spk(s) !== spk(n)) return toast("They're said by different people - can't join them", true);
    push();
    let still = false, lens = false;
    const lost = vzKeep(ep.shots, () => {
      still = actMerge(s, n);
      lens = byhand.merge(s, n, lenOf(s, i), lenOf(n, i + 1));
      if (n.line) s.line = s.line ? `${s.line} ${n.line}` : n.line;
      if (n.speaker && !s.speaker) s.speaker = n.speaker;
      for (const k of ["events", "arrive", "hud"]) if (n[k]?.length) s[k] = (s[k] || []).concat(n[k]);
      if (!("sfx" in s) && "sfx" in n) { s.sfx = n.sfx; s.sfx_auto = n.sfx_auto; }
      if (!s.cutaway && n.cutaway) { s.cutaway = n.cutaway; if (n.cut_close) s.cut_close = true; }
      if (s.duration || n.duration) s.duration = Math.round((lenOf(s, i) + lenOf(n, i + 1)) * 10) / 10;
      edited(s);
      ep.shots.splice(i + 1, 1);
      return [n, s];
    });
    refresh();
    toast(still ? "A shot moves its prop once: what it did in the second one was taken off. Undo brings it back" : lens ? "The second camera was taken off. Undo brings it back" : lost ? "One sentence has one picture: the second was taken off. Undo brings it back" : `Shots ${i + 1} and ${i + 2} joined`);
  };
  const del = () => {
    const i = T.sel;
    if (ep.shots[i] === undefined) return toast("Pick a shot first", true);
    if (ep.shots.length < 2) return toast("A video needs at least one shot", true);
    push();
    vzKeep(ep.shots, () => { ep.shots.splice(i, 1); });
    T.sel = Math.min(i, ep.shots.length - 1);
    refresh();
    toast(`Shot ${i + 1} deleted - ↩ Undo brings it back`);
  };
  const preview = async (kind) => {
    play(false);
    await c.save(T.m);
    const sent = order(), job = await api("POST", "/api/preview", { id: c.id, kind });
    watchJob(job, $("#ve-job", T.m), async (j) => {
      if (j.status !== "done") return toast("The preview didn't finish - Details shows why", true);
      await reload("preview", sent);
      toast(kind === "rough" ? "Rough preview ready" : "Storyboard ready");
    });
  };
  const inBlender = async (i) => {         // 🧊 the shot, built (not rendered), opened in the studio PC's Blender
    play(false);
    await c.save(T.m);
    const job = await api("POST", "/api/preview", { id: c.id, kind: "blender", shot: i });
    watchJob(job, $("#ve-job", T.m), (j) => j.status === "done"
      ? toast(`Shot ${i + 1} is open in Blender`) : toast("It didn't open - Details shows why (is Blender open with Start MCP Server?)", true));
  };
  const in3d = async (i) => {              // 🧊 the shot in the big middle place (shot3d.js)
    const s = ep.shots[i];
    if (!s || T.opening) return;           // (a double click while it saves: one view, not two)
    play(false);
    T.d3?.close();
    T.opening = true;
    try { if (!c.id || unsaved()) await c.save(T.m); } finally { T.opening = false; }
    // (what is moved by hand comes on top in the view itself, so it makes nothing old)
    const made = () => vtPicture({ ...ep, hand: undefined, set_variants: undefined, shots: ep.shots.map(({ hand, ...x }) => x) }), key = vtKey(s), here = () => ep.shots.find((x) => x._k === key);
    const place = (x) => x.set || ep.set || "cafe", own = (n) => ep.shots[n].hand || {};
    let point = false;                     // (several shots in one go: one undo)
    const was = made(), p = s._tl && c.TL.pics ? c.TL.pics[s._tl.tile] : "";
    const d3 = T.d3 = openShot3d({ host: $(".vt-stage", T.m), id: c.id, shot: i, picture: p ? `background-image:url('${p}')` : s._tl ? c.tile(s._tl.tile) : "",
      changed: () => made() !== was, undo, canUndo: () => T.undo.length > 0,
      hand: () => { const x = here(); return x && { moves: x.hand?.moves || [], whole: ep.hand?.places?.[place(x)] || [], camera: x.hand?.camera || null }; },
      write: (moves, whole, camera, same, variant) => {      // same = the step before went the same way (arrow keys): one Undo for all of them
        const x = here(), places = { ...ep.hand?.places, [place(x)]: whole };
        if (!same) push();
        byhand.keep(x, moves, camera && { ...camera, place: place(x) });
        if (!whole.length) delete places[place(x)];
        if (Object.keys(places).length) ep.hand = { v: 1, places }; else delete ep.hand;
        byhand.pin(ep, place(x), variant);
        refresh();
      },
      next: () => {                        // the shots right after it that go on in the same place: the next one, and the rest of its sentence
        const a = ep.shots.indexOf(here()) + 1, out = [];
        for (let n = a; ep.shots[n] && place(ep.shots[n]) === place(here()) && !ep.shots[n].cutaway && (n === a || (ep.shots[n].beat_group ?? -1) === (ep.shots[a].beat_group ?? -2)); n++) out.push(n);
        return out;
      },
      writeNext: (n, m) => {
        if (!point) push();
        point = true;
        byhand.keep(ep.shots[n], [...(own(n).moves || []).filter((x) => x.who !== m.who || x.at > 0), m], own(n).camera);
      },
      filmNext: (n, camera) => {
        if (!point) push();
        point = true;
        byhand.keep(ep.shots[n], own(n).moves, { ...camera, place: place(ep.shots[n]) });
      },
      done: () => { point = false; refresh(); },
      lost: (is) => {                      // (who it follows isn't in the shot: the studio's own camera films it)
        const x = here(), was_ = T.lost.get(key);
        if (!x) return;
        if (is) T.lost.set(key, filmedBy(x)); else T.lost.delete(key);
        if (T.lost.get(key) !== was_) refresh();
      },
      again: () => in3d(Math.max(0, ep.shots.indexOf(here()))).catch((err) => toast(err.message, true)),
      closed: () => { if (T.d3 === d3) T.d3 = null; } });
    if (narrow()) $(".vt-stage", T.m).scrollIntoView({ block: "start" }); else scrollTo({ top: 0 });      // (the title, Save and Render stay in reach)
  };
  const reload = async (src, sent) => {    // show another source (a preview, or the render again); sent = the order() it was made from
    const nt = await api("GET", `/api/episodes/${c.id}/timeline${src ? "?src=" + src : ""}`);
    for (const k of Object.keys(c.TL)) delete c.TL[k];
    Object.assign(c.TL, nt);
    if (sent) T.sent[src ? "preview" : "render"] = sent;
    tag();
    if (T.playing) play(false);
    screen();                              // (only the video: what you are typing beside it stays)
    refresh();
  };

  // ---- drawing + events ----
  const refresh = (dragging) => {
    if (!T.m) return;
    if (!ep.shots[T.sel]) T.sel = null;
    const off = actTidy(ep);                 // a prop that acts stays sound, whatever moved, was cut or deleted
    if (off) toast(off);
    if (ep.set_variants) byhand.unpin(ep);
    ep.shots.forEach(vtKey);
    const sc = $(".vt-scroll", T.m), x = sc ? sc.scrollLeft : 0;
    $(".vt-tracks", T.m).innerHTML = tracksHtml();
    $(".vt-scroll", T.m).scrollLeft = x;
    const src = c.TL.src === "render" ? "" : c.TL.src === "rough" ? "the rough preview" : c.TL.src ? "the storyboard" : "";
    $(".vt-src", T.m).innerHTML = (src ? `showing ${src}` : "") + (c.TL.rendered && c.TL.src !== "render" ? ` · <a href="#" data-vt="render">the last render</a>` : "")
      + (c.TL.stale ? ` · <span class="warn-text">changed since</span>` : "");
    if (dragging !== true) inspect();
    showAt(T.t);
    T.d3?.check();
    c.changed?.();
  };
  const screen = () => {                   // the video, or the pictures of a preview
    $(".vt-mon", T.m).innerHTML = c.TL.video ? `<video class="vt-video" src="${esc(c.TL.video)}" playsinline preload="metadata"${c.TL.cover ? ` poster="${esc(c.TL.cover)}"` : ""}></video>`
      : `<img class="vt-img" alt="" hidden><span class="vt-none muted small"></span>`;
    const v = vid();
    if (!v) return;
    v.addEventListener("timeupdate", () => { if (!T.playing) follow(); });
    v.addEventListener("loadedmetadata", () => { if (T.t) seek(T.t); }, { once: true });      // (at the start the cover stays: videos fade in from black, and any seek takes it away)
  };
  const mount = (m, box) => {
    T.m = m;
    if ($(".vt-tool", box)) hold($(".vt-tool", box));
    box.innerHTML = html();
    screen();
    if (!T.z) T.z = Math.max(narrow() ? 28 : 36, Math.min(120, (box.clientWidth - 90) / Math.max(lay().total, 1)));
    refresh();
    const tracks = $(".vt-tracks", m);
    const timeOf = (e) => { const r = $(".vt-inner", m).getBoundingClientRect(); return (e.clientX - r.left - 74) / T.z; };
    let drag = null;
    tracks.addEventListener("pointerdown", (e) => {
      T.ptr = e.pointerType;
      document.activeElement?.blur();        // a field tells its new value as it's left (preventDefault below would keep it there)
      if (e.target.closest("[data-panel]")) return;
      const tr = e.target.closest("[data-trim]"), clip = e.target.closest(".vt-shot"), any = e.target.closest("[data-i]");
      if (tr) {                      // trim: the shot's length (never shorter than its line takes to say)
        const i = +tr.dataset.trim;
        push();
        drag = { kind: "trim", i, x0: e.clientX, len0: lenOf(ep.shots[i], i) };
      } else if (clip && e.pointerType !== "touch") drag = { kind: "move", i: +clip.dataset.i, x0: e.clientX, on: false };
      else if (any) { drag = null; return; }
      else { drag = { kind: "scrub" }; seek(timeOf(e)); }
      try { tracks.setPointerCapture(e.pointerId); } catch { /* a pointer the page never saw */ }
      e.preventDefault();
    });
    tracks.addEventListener("pointermove", (e) => {
      if (!drag) return;
      if (drag.kind === "scrub") return seek(timeOf(e));
      if (drag.kind === "trim") {
        const s = ep.shots[drag.i], n = Math.max(minLen(s, drag.i), Math.round((drag.len0 + (e.clientX - drag.x0) / T.z) * 10) / 10);
        if (n === lenOf(s, drag.i)) return;
        s.duration = n;
        if (s._tl) s._tl.trimmed = true;
        return refresh(true);
      }
      if (!drag.on && Math.abs(e.clientX - drag.x0) < 6) return;
      drag.on = true;
      const el = $(`.vt-shot[data-i="${drag.i}"]`, m);
      if (el) { el.classList.add("drag"); el.style.transform = `translateX(${e.clientX - drag.x0}px)`; }
    });
    const end = (e) => {
      const d = drag;
      drag = null;
      if (!d) return;
      if (d.kind === "trim") { if (lenOf(ep.shots[d.i], d.i) === d.len0) T.undo.pop(); else inspect(); }      // (the same length: nothing to undo)
      if (d.kind === "move") {
        if (!d.on) { seek(lay().st[d.i] + 0.01); return pick(d.i); }
        const L = lay(), t = timeOf(e);
        let to = L.st.filter((a, k) => a + lenOf(ep.shots[k], k) / 2 < t).length;
        if (to > d.i) to--;
        if (to === d.i) refresh(); else move(d.i, to);
      }
    };
    tracks.addEventListener("pointerup", end);
    tracks.addEventListener("pointercancel", () => { drag = null; refresh(); });
    tracks.addEventListener("click", (e) => {     // other clips (and shots on a touch screen) open in the inspector
      const pb = e.target.closest("[data-panel]");
      if (pb) return panel(pb.dataset.panel);
      const el = e.target.closest("[data-i]");
      if (!el || e.target.closest("[data-trim]")) return;
      if (el.classList.contains("vt-shot") && T.ptr !== "touch") return;   // a mouse click on a shot is done on pointerup
      seek(lay().st[+el.dataset.i] + 0.01);
      pick(+el.dataset.i);
    });
    $(".vt-bar", m).onclick = (e) => {
      const b = e.target.closest("[data-vt]");
      if (!b) return;
      const a = b.dataset.vt;
      if (a === "play") play(!T.playing);
      if (a === "add") add();
      if (a === "split") split(T.sel);
      if (a === "merge") merge();
      if (a === "del") del();
      if (a === "d3") in3d(T.sel).catch((err) => toast(err.message, true));
      if (a === "undo") undo();
      const menu = b.closest("details");
      if (a === "pictures") Promise.resolve(c.pictures(b)).finally(() => { menu.open = false; });      // (its label says it's busy)
      else if (menu) menu.open = false;
      if (a === "zin" || a === "zout") { T.z = Math.max(12, Math.min(240, T.z * (a === "zin" ? 1.5 : 1 / 1.5))); refresh(); }
      if (a === "storyboard" || a === "rough") preview(a).catch((err) => toast(err.message, true));
      if (a === "render") { e.preventDefault(); reload("").catch((err) => toast(err.message, true)); }
    };
    $(".vt-rail", m).onclick = (e) => { const b = e.target.closest("[data-tool]"); if (b) tool(b.dataset.tool); };
    $(".vt-tool", m).addEventListener("click", (e) => { const b = e.target.closest("[data-panel]"); if (b) panel(b.dataset.panel); });
    $(".vt-pick", m).addEventListener("click", (e) => {
      const b = e.target.closest("[data-vt]");
      if (!b || T.sel === null) return;
      if (b.dataset.vt === "unpick") { T.sel = null; T.side = "tool"; return refresh(); }
      if (b.dataset.vt === "d3") return in3d(T.sel).catch((err) => toast(err.message, true));
      if (b.dataset.vt === "blender") return inBlender(T.sel).catch((err) => toast(err.message, true));
      move(T.sel, T.sel + (b.dataset.vt === "left" ? -1 : 1));
    });
    fields($(".vt-pick", m));
  };
  const key = (e) => {
    if (!T.m || !document.body.contains(T.m) || !$(".vt", T.m)) return document.removeEventListener("keydown", key);
    const ctrl = e.ctrlKey || e.metaKey;
    if (ctrl && !e.altKey && e.key.toLowerCase() === "s") {         // also while typing; never the browser's own Save page
      e.preventDefault();
      if (document.querySelector(".modal")) return;
      const at = document.activeElement;
      at.blur();                                                    // a field tells its new value as it's left
      if (at.isConnected) at.focus({ preventScroll: true });
      return $("#ve-save", T.m).click();
    }
    if (/INPUT|SELECT|TEXTAREA/.test(e.target.tagName) || e.target.closest?.(".top") || document.querySelector(".modal")) return;   // typing, in the menu, or a popup is open
    if (ctrl && e.key.toLowerCase() === "z") { e.preventDefault(); undo(); }
    else if (ctrl || e.altKey || !ep.shots.length) return;         // (no shots: the timeline may be out of sight)
    else if (e.key === " ") { if (e.target.closest?.("button, summary, a")) return; e.preventDefault(); play(!T.playing); }      // (there it presses)
    else if (e.key === "s" || e.key === "S") split();
    else if (e.key === "Delete") del();
  };
  document.addEventListener("keydown", key);
  return { mount, refresh, push, undo, fields, settle, canUndo: () => T.undo.length > 0, reload, order, panel, in3d, stop: () => { play(false); T.d3?.close(); } };
}
