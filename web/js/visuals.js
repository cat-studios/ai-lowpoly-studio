"use strict";
/* Pictures on cue in the editor: the picture, words, number or bars of a sentence = shot.visual on its first beat
   (pipeline/visuals.py, web/visuals_web.py). First the plain functions on shots (tests/test_visuals_js.py runs them in Node),
   then visualPanel: the block in every clip's panel and the Choose pictures button.
   `_job` (being drawn), `_prev` (the one with a file it replaces) and `_fail` (why it wasn't drawn) are the page's own: vzSaved. */

const vzParts = (t) => String(t || "").toLowerCase().replace(/’/g, "'").match(/[\p{L}\p{N}]+(?:'[\p{L}\p{N}]+)*/gu) || [];
const vzForms = (w) => { w = w.replace(/'s$/, ""); return w.length > 3 ? [w, w.replace(/s$/, ""), w.replace(/es$/, "")] : [w]; };
const vzSays = (text, word) => {       // as visuals._said: one or many of it
  const have = new Set(vzParts(text).flatMap(vzForms)), p = vzParts(word);
  return p.length > 0 && p.every((w) => vzForms(w).some((f) => have.has(f)));
};
const vzText = (beats) => beats.map((s) => s.line_src || s.line || "").join(" ").split(/\s+/).filter(Boolean).join(" ");
const vzBare = ({ _job, _prev, _fail, ...v }) => v;
// an older picture back in v's place: the word and the place may have been changed while v was drawn
const vzBack = ({ side, ...old }, v) => ({ ...old, word: v.word, where: v.where, ...(v.side ? { side: v.side } : {}) });
// what a save writes: until the new drawing is there the old picture, it may fail
const vzSaved = (v) => (v._job && v._prev ? vzBack(v._prev, v) : vzBare(v));

// a shot as a save writes it: also the picture that waits under a prop that acts (method.js)
const vzShot = (s) => ({ ...s, ...(s.visual ? { visual: vzSaved(s.visual) } : {}), ...(s.act?.visual ? { act: { ...s.act, visual: vzSaved(s.act.visual) } } : {}) });

// the sentences: [first shot, end shot] of shots side by side that share a beat_group
function vzRuns(shots) {
  const out = [];
  shots.forEach((s, i) => {
    const g = s.beat_group;
    if (i && g !== undefined && g !== null && g === shots[i - 1].beat_group) out[out.length - 1][1] = i + 1;
    else out.push([i, i + 1]);
  });
  return out;
}
const vzAt = (shots, i) => vzRuns(shots).find(([, b]) => i < b);

// the words a picture can wait for, each once (it comes the first time she says it)
function vzWords(text) {
  const seen = new Set();
  return text.split(" ").map((w) => w.replace(/^[^\p{L}\p{N}]+|[^\p{L}\p{N}]+$/gu, ""))
    .filter((w) => w && !seen.has(w.toLowerCase()) && seen.add(w.toLowerCase()));
}
const vzWord = (text) => {             // the one a new picture starts on: the longest with a meaning
  const all = vzWords(text), real = all.filter((w) => !CTA_STOP.has(w.toLowerCase()));
  return (real.length ? real : all).reduce((a, b) => (b.length > a.length ? b : a), "");
};

// op() cuts, moves or joins shots: each picture then goes to the first beat of the sentence with its word, or else of the first
// one left of its own. op returns [gone, into] when it joined two shots. Two in one sentence: the first stays. -> how many were
// taken off for that.
function vzKeep(shots, op) {
  const held = vzRuns(shots).filter(([a]) => shots[a].visual).map(([a, b]) => ({ v: shots[a].visual, beats: shots.slice(a, b) }));
  const joined = op(), home = new Map();
  let lost = 0;
  for (const { v, beats } of held) {
    const own = beats.map((s) => (joined && s === joined[0] ? joined[1] : s));
    const left = vzRuns(shots).map(([a, b]) => shots.slice(a, b)).filter((r) => r.some((s) => own.includes(s)));
    const run = left.find((r) => vzSays(vzText(r), v.word)) || left[0];
    if (run && home.has(run[0])) lost++;
    else if (run) home.set(run[0], v);
  }
  for (const s of shots) { if (home.has(s)) s.visual = home.get(s); else delete s.visual; }
  return lost;
}

// the pictures of `from` given to the sentences of `to` with the same text that have none; how many found a place
function vzCarry(from, to) {
  const key = (shots, [a, b]) => vzParts(vzText(shots.slice(a, b))).join(" "), had = {};
  let n = 0;
  for (const r of vzRuns(from)) (had[key(from, r)] ||= []).push(from[r[0]].visual);
  for (const r of vzRuns(to)) {
    const v = key(to, r) && (had[key(to, r)] || []).shift();
    if (v && !to[r[0]].visual) { to[r[0]].visual = v; n++; }
  }
  return n;
}

// finished drawings go to the visual that still waits for them, wherever it is now; a failed one gives the old picture back.
// done = {job: {visual} or {why, prev} or {job: its new id after a restart}}
function vzSettle(shots, done) {
  for (const s of shots) {
    while (s.visual && done[s.visual._job]) {
      const d = done[s.visual._job], v = vzBare(s.visual);
      if (d.job) { s.visual = { ...s.visual, _job: d.job }; continue; }
      s.visual = d.visual ? { ...v, kind: d.visual.kind, file: d.visual.file }
        : { ...vzBack(d.prev || v, v), _fail: d.why };
    }
  }
}

const VZ_KINDS = [["icon", "One thing, no background"], ["picture", "A whole picture"], ["words", "Words"], ["number", "A number"], ["bars", "Bars to compare"]];
const vzDrawn = (kind) => kind === "icon" || kind === "picture";
const vzDigits = (t) => {              // 1,200 is twelve hundred, 3,5 is three and a half
  const s = String(t ?? "").replace(/%\s*$/, "").trim();
  return Number(s.replace(/,/g, /^-?[1-9]\d{0,2}(,\d{3})+(\.\d+)?$/.test(s) ? "" : ".") || NaN);
};
const vzNumber = (t, what) => {
  const n = vzDigits(t);
  if (!Number.isFinite(n)) throw new Error(what);
  return n;
};
const VZ_ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(" ");
const VZ_TENS = "twenty thirty forty fifty sixty seventy eighty ninety".split(" ");
const vzSpoken = (w) => {              // one word of hers as a number: 1,200, three, twenty-five
  const [a, b] = w.toLowerCase().split("-"), one = VZ_ONES.indexOf(a), ten = VZ_TENS.indexOf(a);
  return ten >= 0 ? 20 + 10 * ten + (b ? VZ_ONES.indexOf(b) : 0) : one >= 0 && !b ? one : vzDigits(w);
};
// the word of the sentence that belongs to new words or a new number, "" if she says none
const vzOwn = (v, text) => vzWord(vzWords(text).filter((w) => (v.kind === "words" ? v.text.split(" ").some((t) => vzSays(w, t)) : v.kind === "number" && vzSpoken(w) === v.value)).join(" "));
// the Change popup's fields f -> a visual for the sentence; its word, its place and a drawn or uploaded file stay. Throws what to fix.
function vzBuild(old, kind, f, sentence) {
  const keep = old, out = { kind, word: keep.word || vzWord(sentence), where: keep.where || "auto" }, text = (k) => String(f[k] || "").split(/\s+/).filter(Boolean).join(" ");
  if (keep.side) out.side = keep.side;
  if (vzDrawn(kind)) {
    out.subject = text("subject");
    if (!out.subject) throw new Error("Say what the picture shows");
    if (keep.file) out.file = keep.file;
  } else if (kind === "words") {
    out.text = text("text");
    if (!out.text || out.text.split(" ").length > 3) throw new Error("Write one to three words");
  } else if (kind === "number") {
    out.value = vzNumber(f.value, "Type the number in digits");
    if (text("unit")) out.unit = text("unit");
    out.aloud = !!keep.aloud && keep.value === out.value && !f.count;              // it counts along with her: kept while the number is; false = by hand
    if (f.count) out.count = true;
  } else {
    const rows = [0, 1, 2, 3].map((k) => ({ label: text("label" + k), value: String(f["value" + k] ?? "").trim() })).filter((r) => r.label || r.value);
    if (rows.length < 2 || rows.some((r) => !r.label || r.label.split(" ").length > 3)) throw new Error("Name at least two bars, in one to three words each");
    if (keep.relation && rows.length === 2 && rows.every((r) => !r.value)) {       // "more" / "less": no figures were said
      out.relation = keep.relation;
      out.bars = rows.map((r, k) => ({ label: r.label, value: keep.bars[k].value }));
    } else {
      out.bars = rows.map((r) => ({ label: r.label, value: vzNumber(r.value, "Give every bar a number") }));
      if (out.bars.some((b) => b.value < 0) || !out.bars.some((b) => b.value)) throw new Error("The bars need numbers above zero");
    }
  }
  if (f.cross) out.cross = true;
  if (keep.kind !== kind) out.word = vzOwn(out, sentence) || out.word;
  return out;
}
// why a drawing failed, from its job's log (a full stop is put behind it)
const VZ_WHY = { "it can't be read small": "it was too hard to recognise at that size. Try something simpler", "it doesn't suit the sentence": "it didn't match what she says" };
function vzWhy(j) {
  if (j.stopped) return "it was stopped";
  const said = (j.log || []).map((x) => /^\s*\[pictures\] (?:no picture of '.*?': |'.* - not used, )(.+)$/.exec(x)).filter(Boolean).pop();
  if (said && said[1].startsWith("ComfyUI: ")) return "ComfyUI didn't answer. Try again";
  return said ? VZ_WHY[said[1]] || said[1].replace(/ \(\w+\)$/, "") : "something went wrong. Try again";
}

/* o = {ep, root, redraw(), undoPoint(), cost(), same(fn): fn changes the video, but nothing the user has to save} */
const VZ_MOST = 8;                     // a video, what the studio picks itself (MAX_PICTURES in pipeline/visuals.py); by hand there can be more
function visualPanel(o) {
  const ep = o.ep, DONE = {}, STOPPED = {}, LINE = {};             // per drawing job: its outcome, its status line (moved along when the block is redrawn)
  const here = () => document.body.contains(o.root);
  const at = (i) => { const [a, b] = vzAt(ep.shots, i); return { a, b, first: ep.shots[a], text: vzText(ep.shots.slice(a, b)) }; };
  const settle = () => vzSettle(ep.shots, DONE);
  const opts = (pairs, cur) => options(pairs.map(([k]) => k), cur, Object.fromEntries(pairs));
  const whereOf = (v) => (v.where === "float" ? v.side || "float" : v.where === "surface" ? "surface" : "auto");

  const shown = (v) => {
    if (vzDrawn(v.kind)) return v.file ? `<img class="vz-pic" src="/visualimg/${encodeURIComponent(v.file.split("/").pop())}" alt="${esc(v.subject)}">` : `<span class="vz-chip">${esc(v.subject)}</span>`;
    const unit = v.unit || "", money = /^[$€£¥]/.test(unit);
    const text = v.kind === "words" ? v.text : v.kind === "number" ? `${money ? unit : ""}${v.value}${money ? "" : /^[\p{L}\p{N}]/u.test(unit) ? " " + unit : unit}`
      : (v.bars || []).map((b) => (v.relation ? b.label : `${b.label} ${b.value}`)).join(v.relation === "more" ? " > " : v.relation === "less" ? " < " : v.relation ? " = " : " · ");
    return `<span class="vz-chip">${esc(text)}</span>`;
  };
  const inner = (i) => {
    if (!ep.shots[i]) return "";
    const { a, b, first, text } = at(i), v = first.visual;
    if (!text && !v || !v && ep.shots.some((s) => s.void)) return "";        // (a Void video is quiet: no pictures)
    const head = `<div><b>🖼 Picture</b> <span class="muted small">${b - a > 1 ? `one for shots ${a + 1}-${b}, they're one sentence` : "for this sentence"}</span></div>`;
    if (!v && ep.shots.slice(a, b).some((s) => s.act)) return `${head}<p class="muted small">The prop shows this sentence. Remove it under The method to use a picture instead.</p>`;
    if (!v) return `${head}<div class="btns"><button data-vz="change">➕ Add a picture</button><button data-vz="upload">⬆ Upload my own</button></div>`;
    const words = vzWords(text), lost = !vzSays(text, v.word), cur = words.find((w) => w.toLowerCase() === String(v.word).toLowerCase()) || words.find((w) => vzSays(w, v.word));
    const wait = STOPPED[v._job] ? '<p class="small">A restart stopped this drawing. Resume it when the studio asks, or press Change to draw it again.</p>'
      : v._job ? `<p class="small">🎨 Being drawn now. It can take some minutes - you can go on editing.</p><div data-vz-job="${esc(v._job)}"></div>`
      : vzDrawn(v.kind) && !v.file && !v._fail ? '<p class="muted small">The studio tries to draw it when you render. Change can do it now.</p>' : "";
    return `${head}<div class="vz-now">${shown(v)}${v.cross ? '<span class="muted small">with a red X</span>' : ""}</div>${wait}
      ${v._fail ? `<p class="warn-text small">It couldn't be drawn: ${esc(v._fail)}.${v.file ? " The old picture is back." : " Change it or upload your own, or the video may show the word instead."}</p>` : ""}
      ${lost ? `<p class="warn-text small">She doesn't say “${esc(v.word)}” here, so it won't show up. Pick another word.</p>` : ""}
      <div class="row"><label>Appears on the word<select data-vz="word">${lost ? '<option value="" selected>pick a word</option>' : ""}${options(words, cur)}</select></label>
        <label>Where<select data-vz="where">${opts([["auto", "Let the studio pick"], ...(whereOf(v) === "float" ? [["float", "Beside her"]] : []), ["left", "Left of her"], ["right", "Right of her"],
          ["surface", "Board or screen, if there is one"]], whereOf(v))}</select></label></div>
      <div class="btns"><button data-vz="change">✏ Change</button><button data-vz="upload">⬆ Upload my own</button><button data-vz="remove">🗑 Remove</button></div>`;
  };
  // every open block: the timeline's panel and the phone's popup
  const paint = () => {
    settle();
    $$("[data-vz-i]").forEach((el) => {
      el.innerHTML = inner(+el.dataset.vzI);
      const line = $("[data-vz-job]", el);
      if (line && LINE[line.dataset.vzJob]) line.append(LINE[line.dataset.vzJob]);
    });
  };
  const put = (first, v) => {
    o.undoPoint();
    if (v) first.visual = v; else delete first.visual;
    o.redraw();
    paint();
  };
  // a popup took a while: the sentence it was opened for, also after an undo made new shots of them all
  const still = (first, text) => {
    const run = ep.shots.includes(first) ? [first] : vzRuns(ep.shots).map(([a, b]) => ep.shots.slice(a, b)).find((r) => vzText(r) === text);
    if (!run) throw new Error("That sentence is gone, so the picture wasn't used");
    return run[0];
  };

  const follow = (job, prev) => {
    LINE[job.id] = document.createElement("div");
    watchJob(job, LINE[job.id], async (j) => {
      const full = await api("GET", `/api/jobs/${job.id}`).catch(() => j);
      const said = (full.log || []).filter((x) => x.startsWith("VISUAL=")).pop();       // a job resumed after a restart has no result
      const visual = j.status !== "done" ? null : full.result?.visual || (said ? JSON.parse(said.slice(7)) : null);
      DONE[job.id] = visual ? { visual } : { why: vzWhy(full), prev };
      if (!here() || !ep.shots.some((s) => s.visual?._job === job.id)) return;          // left, or something newer was chosen
      if (prev) paint(); else o.same(paint);         // (without an old picture the next render finds the drawing by itself)
      o.cost();
      toast(visual ? "Picture ready ✓" : "The picture couldn't be drawn - its shot says why", !visual);
    }, () => gone(job, prev));
  };
  const bare = (j) => j.title.replace(/ \(resumed\)$/, "");
  // a restart: the studio asks what to do with its stopped jobs, and a resumed one gets a new id
  const gone = async (job, prev, missed = 0) => {
    if (!here()) return;
    const asks = await api("GET", "/api/jobs/interrupted").catch(() => null), jobs = await api("GET", "/api/jobs").catch(() => null);
    const next = jobs?.find((j) => j.kind === "visual" && j.result?.line === job.result.line && bare(j) === bare(job));
    if (next) { DONE[job.id] = { job: next.id }; follow(next, prev); }
    else if (!asks || !jobs || asks.jobs.some((j) => j.id === job.id) || missed < 2) {         // (it starts a moment after the answer)
      STOPPED[job.id] = true;
      setTimeout(gone, 2000, job, prev, asks?.jobs.some((j) => j.id === job.id) ? 0 : missed + 1);
    } else DONE[job.id] = { why: "a restart stopped it", prev };
    paint();
  };
  // the page was left or reloaded while a saved picture was being drawn: carry on waiting for it
  const resume = async () => {
    const open = vzRuns(ep.shots).map(([a]) => a).filter((a) => { const v = ep.shots[a].visual; return v && vzDrawn(v.kind) && !v.file; });
    if (!open.length) return;
    const jobs = await api("GET", "/api/jobs").catch(() => []);
    for (const a of open) {
      const v = ep.shots[a]?.visual, text = v && at(a).text;
      const job = v && !v.file && !v._job && jobs.find((j) => j.kind === "visual" && j.status !== "failed" && j.result?.line === text
        && bare(j) === `Picture: ${v.subject.slice(0, 60)}`);
      if (job) { v._job = job.id; follow(job, null); }
    }
    if (here()) paint();
  };
  // after a render: the files it drew are in the saved video, not yet on this page
  const fromDisk = async (id) => {
    const disk = (await api("GET", `/api/episodes/${id}`)).shots.filter((s) => s.visual?.file);
    o.same(() => {
      for (const s of ep.shots) {
        const v = s.visual, d = v && !v.file && !v._job && disk.find((x) => x.line === s.line && x.visual.subject === v.subject && x.visual.word === v.word);
        if (d) Object.assign(v, { kind: d.visual.kind, file: d.visual.file });
      }
    });
    paint();
  };

  const change = (i) => {
    const { first, text } = at(i), v = first.visual;
    const f = { subject: v?.subject || "", text: v?.text || "", value: v?.kind === "number" ? v.value : "", unit: v?.unit || "", count: v?.count, cross: v?.cross };
    (v?.bars || []).forEach((b, k) => { f["label" + k] = b.label; f["value" + k] = v.relation ? "" : b.value; });
    let kind = v?.kind || "icon";
    const input = (k, label, more = "") => `<label class="modal-field">${label}<input type="text" data-f="${k}" value="${esc(f[k] ?? "")}" ${more}></label>`;
    const tick = (k, label) => `<label class="check"><input type="checkbox" data-f="${k}" ${f[k] ? "checked" : ""}> ${label}</label>`;
    const fields = () => (vzDrawn(kind) ? input("subject", "What does it show?", 'placeholder="e.g. a white pill" maxlength="120"')
        + `<p class="muted small">A few plain words in English, no names or brands. Drawing takes some minutes; you can go on editing.${v?.file ? " Save keeps the picture you have." : ""}</p>`
      : kind === "words" ? input("text", "Which words? One to three", 'maxlength="40"')
      : kind === "number" ? `<div class="row">${input("value", "Number", 'inputmode="decimal"')}${input("unit", "Unit", 'placeholder="%, $, years - or empty" maxlength="20"')}</div>${tick("count", "Count up to it")}`
      : [0, 1, 2, 3].map((k) => `<div class="row">${input("label" + k, `Name of bar ${k + 1}${k > 1 ? " (or empty)" : ""}`, 'maxlength="30"')}${input("value" + k, "Its number", 'inputmode="decimal"')}</div>`).join(""))
      + tick("cross", "A red X over it");
    const made = (file) => {
      const old = vzBare(first.visual || {});
      if (!vzSays(text, old.word)) delete old.word;
      const r = vzBuild(old, kind, f, text);
      if (!file) delete r.file;
      return r;
    };
    openModal({
      title: v ? "Change the picture" : "Add a picture",
      body: `<label class="modal-field">Kind<select data-kind>${opts(VZ_KINDS, kind)}</select></label><div data-fields></div>`,
      buttons: [{ label: "Draw it later", onClick: () => { const r = made(true); put(still(first, text), r); } },
        { label: "Use it", primary: true, onClick: async () => {
          if (!vzDrawn(kind)) { const r = made(); put(still(first, text), r); return; }
          const ask = made(), job = await api("POST", "/api/visuals/draw", { visual: ask, line: text, set: first.set || ep.set, title: ep.title,
            ...((n) => (n === undefined ? {} : { set_variant: n }))(ep.set_variant ?? ep.set_variants?.[first.set || ep.set]) });
          const s = still(first, text), prev = s.visual;
          follow(job, prev);
          const had = prev?.file ? vzBare(prev) : prev?._prev;
          put(s, { ...ask, _job: job.id, ...(had ? { _prev: had } : {}) });
        } }],
      onOpen: (m) => {
        const draw = () => {
          $("[data-fields]", m).innerHTML = fields();
          $('[data-mb="0"]', m).style.display = vzDrawn(kind) ? "" : "none";
          $('[data-mb="0"]', m).textContent = v?.file ? "Save" : "Draw it later";
          $('[data-mb="1"]', m).textContent = vzDrawn(kind) ? "🎨 Draw it now" : "Use it";
        };
        $(".modal-body", m).oninput = (e) => { const k = e.target.dataset.f; if (k) f[k] = e.target.type === "checkbox" ? e.target.checked : e.target.value; };
        $("[data-kind]", m).onchange = (e) => { kind = e.target.value; draw(); };
        draw();
      },
    });
  };

  // a cut-out is known by its see-through bottom left corner, as in blender_visuals
  const kindOf = (img) => {
    const c = document.createElement("canvas");
    c.width = c.height = 1;
    const x = c.getContext("2d");
    x.drawImage(img, 0, 1 - img.naturalHeight);
    return x.getImageData(0, 0, 1, 1).data[3] < 128 ? "icon" : "picture";
  };
  let picker = null;                                 // kept: a file input nobody holds may never report back
  const upload = (i) => {
    const { first, text } = at(i), v = first.visual, word = v && vzSays(text, v.word) ? v.word : vzWord(text), known = v && vzDrawn(v.kind) && v.subject;
    let got = null, kind = "picture";
    const use = (subject) => put(still(first, text), { kind, word, where: v?.where || "auto", ...(v?.side ? { side: v.side } : {}), subject: subject || word,
      ...(v?.cross ? { cross: true } : {}), file: got.file });
    picker = document.createElement("input");
    picker.type = "file";
    picker.accept = "image/png,image/jpeg";
    picker.onchange = () => {
      const file = picker.files[0];
      if (!file) return;
      openModal({
        title: "Upload my own", body: '<div data-up><p class="muted">Uploading…</p></div>',
        buttons: [{ label: "Cancel", value: null }, { label: "Use this picture", primary: true, onClick: (m) => use($("[data-what]", m)?.value.trim() || known) }],
        onOpen: async (m, close) => {
          const box = $("[data-up]", m), ok = $('[data-mb="1"]', m);
          ok.disabled = true;
          try {
            got = await api("POST", "/api/visuals/upload", undefined, { body: file, headers: { "X-Filename": encodeURIComponent(file.name) } });
            const img = new Image();
            img.src = "/visualimg/" + got.file.split("/").pop();
            await img.decode();
            kind = kindOf(img);
            if (!document.body.contains(m) || m.parentElement.classList.contains("closing")) return;      // cancelled meanwhile
            if (known && !got.note) { use(known); return close(null); }
            box.innerHTML = `<div class="vz-now"><img class="vz-pic" src="${esc(img.src)}" alt=""></div>${got.note ? `<p class="warn-text small">${esc(got.note)}</p>` : ""}
              ${known ? "" : `<label class="modal-field">What is it?<input type="text" data-what value="${esc(word)}" maxlength="120"></label>`}`;
            ok.disabled = false;
          } catch (e) { box.innerHTML = `<p class="warn-text">It couldn't be uploaded: ${esc(e.message)}.</p>`; }
        },
      });
    };
    picker.click();
  };

  const click = guard(async (i, b) => {
    if (b.dataset.vz === "change") change(i);
    if (b.dataset.vz === "upload") upload(i);
    if (b.dataset.vz === "remove") { put(at(i).first, null); toast("Picture removed - ↩ Undo brings it back"); }
  });
  const pick = (i, el) => {                          // the two menus
    const { first } = at(i), v = { ...first.visual };
    if (el.dataset.vz === "word") { if (!el.value) return; v.word = el.value; }
    else {
      delete v.side;
      v.where = ["left", "right"].includes(el.value) ? "float" : el.value;
      if (v.where !== el.value) v.side = el.value;
    }
    put(first, v);
  };
  // the toolbar's button: pictures for the sentences without one
  const choose = guard(async (b) => {
    if (!ep.shots.some((s) => s.line)) return toast("Make the shots first (✍ Script)", true);
    const have = ep.shots.filter((s) => s.visual).length;
    if (have >= VZ_MOST) return toast(`There are ${have} pictures already, so the studio adds none. You can still add more by hand.`, true);
    await busy(b, "🖼 Choosing…", async () => {
      const sent = JSON.parse(JSON.stringify(ep.shots));
      const r = await api("POST", "/api/visuals/choose", { title: ep.title, shots: sent, captions: { ...META.settings.captions, ...ep.captions } });
      if (!here()) return;
      sent.forEach((s, k) => { if (r.visuals[k]) s.visual = r.visuals[k]; else delete s.visual; });
      let n = 0;
      if (Object.keys(r.visuals).length) { o.undoPoint(); n = vzCarry(sent, ep.shots); o.redraw(); paint(); }
      const off = /didn't answer/.test(r.note), got = `${n} picture${n === 1 ? "" : "s"} chosen - tap a shot with one to see or change it.`;
      toast(off ? `The AI is off, so only numbers, bars and strong words were looked for: ${n ? got : "nothing found."}`
        : n ? got : "No sentence needs a new picture. You can add one to any shot.", off);
    });
  });
  resume();
  return { html: (i) => `<div class="vz" data-vz-i="${i}"></div>`, paint, settle, click, pick, choose, fromDisk };
}
