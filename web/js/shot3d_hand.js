// 🧊 Moving people and things by hand in the 3D view (shot3d.js opens it, byhand.js is the sum). Drag a name or the figure: it slides over
// the floor; a handle turns, one lifts; the arrow keys move the picked one in small steps. What holds: nobody ends in furniture, in
// somebody else or in a wall, at any moment of the shot (also in the other shots, for furniture moved in the whole video); what stands on
// something goes along with it, whoever sits on it too; what is in a hand follows the hand.
// v = { box, view, cam(), size() -> [width, height], k(), draw(), tell(text, warn), stop() = pause, changed() = its pictures are old,
//       around() = is somebody looking around?, look(on), seek(k),
//       o: { hand() -> {moves, whole, camera} or null (the shot is gone), write(moves, whole, camera), next() -> [the shots right after that go on here] } }
// The camera has its own file: shot3d_cam.js.
const S3_WAYS = [["video", "The whole video"], ["all", "The whole shot"], ["now", "This moment"], ["soft", "Softly around it"], ["on", "From here to the end"]];
const S3_BODY = 0.22, S3_SMALL = 0.05, S3_FLAT = 0.08;         // m: half a person's width, a step of the arrow keys, what nobody trips over
const S3_GAP = 0.12;                            // m: the studio's places put a mug up to 7 cm over its table: it still stands on it

function shot3dHand(S, THREE, v) {
  const { who, P, meta, T } = S, { add, rot, rotZ } = byhand, N = S.frames, many = meta.objs.length, o = v.o;
  const list = who.map((x, i) => i), copy = (x) => JSON.parse(JSON.stringify(x)), at = (sel) => $(sel, v.box);
  let pick = -1, mode = "all", scope = "", drag = null, hand = { moves: [], whole: [], camera: null }, sig = "", over = -1, mouse = null, asking = false, tap = null;
  const parts = who.map((x) => S.things.filter((t) => String(t.j) in x.objs));
  const seen = (i, k) => parts[i].some((t) => T.vis[k * many + t.j] > 0), holder = (i, k) => T.inhand[k * who.length + i] - 1;
  const spot = (i, k) => { const r = P[i].root[k], m = S.at(i, k); return { p: m ? add(r, m.by) : r.slice(0, 3), yaw: r[3] + (m?.turn || 0), lift: m ? m.by[2] : 0 }; };
  const person = (i) => who[i].kind === "person", name = (i) => who[i].label;
  const inTheWay = (i) => (person(i) ? `${name(i)} is in the way` : `In the way: ${name(i)}`);          // ("Plants is" is no English)

  // ---- how big everything is: its box, in the way it faces
  S.setHand();
  const boxes = list.map((i) => {
    if (person(i)) return null;
    let k = 0;
    while (k < N - 1 && !(seen(i, k) && holder(i, k) < 0)) k++;
    S.show(k);
    const r = P[i].root[k], back = rotZ(-r[3]), b = [1e9, 1e9, 1e9, -1e9, -1e9, -1e9], q = new THREE.Vector3();
    for (const { o: m } of parts[i]) {
      const pos = m.geometry.attributes.position;
      for (let n = 0; n < pos.count; n++) {
        const p = rot(back, add(q.fromBufferAttribute(pos, n).applyMatrix4(m.matrixWorld).toArray(), r, -1));
        for (let a = 0; a < 3; a++) { b[a] = Math.min(b[a], p[a]); b[a + 3] = Math.max(b[a + 3], p[a]); }
      }
    }
    return b[0] > b[3] ? null : b;
  });
  const shape = (i, k) => {                                    // what it takes up at frame k, null = it isn't there
    if (!seen(i, k) || holder(i, k) >= 0) return null;
    const { p, yaw } = spot(i, k), b = boxes[i];
    if (person(i)) return { c: p, r: S3_BODY, z0: p[2], z1: p[2] + 1.6 };
    if (!b) return null;
    const c = add(p, rot(rotZ(yaw), [(b[0] + b[3]) / 2, (b[1] + b[4]) / 2, 0]));
    return { c, hx: (b[3] - b[0]) / 2, hy: (b[4] - b[1]) / 2, yaw, z0: p[2] + b[2], z1: p[2] + b[5] };
  };
  const into = (s, p) => rot(rotZ(-s.yaw), [p[0] - s.c[0], p[1] - s.c[1], 0]), corners = (s) => [[1, 1], [1, -1], [-1, 1], [-1, -1]].map(([a, b]) => add(s.c, rot(rotZ(s.yaw), [a * s.hx, b * s.hy, 0])));
  const inside = (s, p, more = 0) => { const q = into(s, p); return Math.abs(q[0]) < s.hx + more && Math.abs(q[1]) < s.hy + more; };
  const flat = (s) => s.z1 - s.z0 < S3_FLAT;
  const deep = (a, b) => {                                      // how far two are in each other, 0 = not
    if (flat(a) || flat(b) || Math.min(a.z1, b.z1) - Math.max(a.z0, b.z0) < 0.03) return 0;
    if (a.r && b.r) return Math.max(0, a.r + b.r - Math.hypot(a.c[0] - b.c[0], a.c[1] - b.c[1]));
    if (a.r || b.r) {
      const [s, c] = a.r ? [b, a] : [a, b], q = into(s, c.c), x = Math.abs(q[0]) - s.hx, y = Math.abs(q[1]) - s.hy;
      return Math.max(0, x <= 0 && y <= 0 ? c.r - Math.max(x, y) : c.r - Math.hypot(Math.max(x, 0), Math.max(y, 0)));
    }
    let least = 1e9;
    for (const yaw of [a.yaw, b.yaw]) for (const w of [[Math.cos(yaw), Math.sin(yaw)], [-Math.sin(yaw), Math.cos(yaw)]]) {
      const side = (s) => { const d = corners(s).map((p) => p[0] * w[0] + p[1] * w[1]); return [Math.min(...d), Math.max(...d)]; }, [a0, a1] = side(a), [b0, b1] = side(b);
      least = Math.min(least, a1 - b0, b1 - a0);
    }
    return Math.max(0, least);
  };
  const outside = (s) => {                                      // how far through a wall
    const room = meta.room;
    if (!room || room[1][0] - room[0][0] < 1 || room[1][1] - room[0][1] < 1) return 0;
    const ps = s.r ? [[s.c[0] - s.r, s.c[1] - s.r], [s.c[0] + s.r, s.c[1] + s.r]] : corners(s);
    return Math.max(0, ...ps.flatMap((p) => [room[0][0] - p[0], p[0] - room[1][0], room[0][1] - p[1], p[1] - room[1][1]]));
  };

  // ---- what stands on what, and who sits on it
  const ray = new THREE.Raycaster();
  const under = (i, p, not) => {                                // the height of what is right below p (the floor: 0) and whose it is
    ray.set(new THREE.Vector3(...p), new THREE.Vector3(0, 0, -1));
    let best = [0, -1];
    for (const j of list) if (!not.includes(j) && !person(j) && boxes[j] && seen(j, S.k) && holder(j, S.k) < 0) {
      const s = shape(j, S.k);
      if (!inside(s, p, 0.05)) continue;
      for (const t of parts[j]) if (t.o.visible) for (const h of ray.intersectObject(t.o, false)) if (h.point.z > best[0]) best = [h.point.z, j];
    }
    return best;
  };
  const middle = (i, k, up = 0.04) => { const s = shape(i, k); return s && [s.c[0], s.c[1], s.z0 + up]; };
  S.show(0);
  const stands = list.map((i) => { const p = !person(i) && middle(i, 0); return p && p[2] > 0.09 ? under(i, p, [i]) : [0, -1]; });
  // what hangs (a picture, a lamp from the ceiling) has nothing under it: it stays where it is
  const hangs = list.map((i) => who[i].kind === "set" && (!boxes[i] || (boxes[i][2] + P[i].root[0][2] > 0.25 && boxes[i][2] + P[i].root[0][2] - stands[i][0] > S3_GAP)));
  const sits = (i, k) => { const L = person(i) && P[i].legs?.[k]; return !!L && Math.min(L[0][2] - L[2][2], L[3][2] - L[5][2]) < 0.7 * P[i].leg; };
  const seatOf = (i, k) => (sits(i, k) ? list.find((j) => { const s = who[j].kind === "set" && shape(j, k); return s && s.z0 < 0.3 && s.z1 - s.z0 > 0.2 && s.z1 < 1.7 && inside(s, spot(i, k).p, 0.1); }) ?? -1 : -1);
  const group = (i) => {                                        // what goes along when it is moved: { main, all, seat }
    const k = v.k(), main = person(i) && seatOf(i, k) >= 0 ? seatOf(i, k) : i, all = [main];
    for (let n = 0; n < all.length; n++) for (const j of list) {
      if (all.includes(j) || !seen(j, k) || person(all[n])) continue;
      if (person(j) ? seatOf(j, k) === all[n] : boxes[j] && !hangs[j] && middle(j, k)?.[2] > 0.09 && ((h) => h[1] === all[n] && Math.abs(h[0] - shape(j, k).z0) < S3_GAP)(under(j, middle(j, k), all.concat(j).filter((x) => x !== all[n])))) all.push(j);
    }
    return { main, all, seat: all.some(person) && !person(main) };
  };
  const small = (i) => !person(i) && boxes[i] && Math.max(boxes[i][3] - boxes[i][0], boxes[i][4] - boxes[i][1]) < 0.7 && (stands[i][1] >= 0 || who[i].kind === "thing");

  // ---- the changes as numbers
  const time = (how, k) => (how === "all" || (how === "on" && k === 0) ? { at: 0, how: "on" } : { at: +(k / Math.max(1, N - 1)).toFixed(5), how, ...(how === "soft" ? { s: 0.6 } : {}) });
  const wayOf = (m) => (m.how === "on" ? (m.at ? "on" : "all") : m.how);
  const gather = (moves, m) => {                                // the same moment again: one change, not two
    const i = moves.findIndex((x) => x.who === m.who && x.how === m.how && x.at === m.at && !x.cut === !m.cut), x = i < 0 ? { ...m, by: [0, 0, 0], turn: 0 } : moves[i];
    const new_ = { ...x, by: add(x.by, m.by).map((n) => +n.toFixed(4)), turn: +((x.turn || 0) + (m.turn || 0)).toFixed(4) }, none = !new_.turn && new_.by.every((n) => Math.abs(n) < 5e-4);
    if (i < 0) { if (!none) moves.push(new_); } else if (none) moves.splice(i, 1); else moves[i] = new_;
  };
  // the changes of `from` with the group g moved by d = { by, turn } at frame k, counting for `way`
  const moved = (from, g, d, way, k) => {
    const { moves, whole } = copy(from), R = rotZ(d.turn), c = g.at[g.main];
    for (const b of g.all) {
      const off = add(g.at[b], c, -1), by = add(add(d.by, rot(R, off)), off, -1);
      if (way === "video" && who[b].kind === "set") gather(whole, { who: who[b].who, by, turn: d.turn });
      else gather(moves, { who: who[b].who, part: "all", by, turn: d.turn, ...time(way === "video" ? "all" : way, k) });
    }
    return { moves, whole };
  };
  const lensOf = (h) => ("camera" in h ? h.camera : hand.camera), use = (h) => S.setHand(h.moves, h.whole, lensOf(h));
  const lastOf = (i, h = hand) => {                              // the last change of its own: [which list, the change]
    const own = h.moves.filter((m) => m.who === who[i].who), all = h.whole.find((m) => m.who === who[i].who);
    return own.length ? ["moves", own[own.length - 1]] : all ? ["whole", all] : null;
  };

  // ---- is something in the way?
  const frames = () => [...new Set([v.k(), ...Array.from({ length: 25 }, (_, n) => Math.round(n / 24 * (N - 1)))])];
  const clashes = (g, video) => {                                // [[how deep, what to say, a name for the pair]]
    const out = [];
    for (const k of frames()) for (const b of g.all) {
      const s = shape(b, k);
      if (!s) continue;
      const wall = outside(s);
      if (wall) out.push([wall, "The wall is there", `${k} ${b} wall`]);
      for (const c of list) {
        if (g.all.includes(c)) continue;
        const t = shape(c, k), d = t && deep(s, t);
        if (d) out.push([d, `${inTheWay(c)}${k === v.k() ? "" : ` at ${(k / S.fps).toFixed(1)} s`}`, `${k} ${b} ${c}`]);
      }
    }
    if (video) (meta.place?.shots || []).forEach((x, n) => {     // furniture in the whole video: nobody stands in it in the other shots
      const no = meta.numbers?.[n];
      if (no === undefined || no === o.shot) return;
      for (const b of g.all) {
        const s = !person(b) && shape(b, 0);
        if (!s || flat(s) || s.z0 > 1.6) continue;
        for (const [id, path] of Object.entries(x.people)) path.forEach((p, q) => {
          const d = deep(s, { c: p, r: S3_BODY, z0: 0, z1: 1.6 });
          if (d) out.push([d, `In shot ${no === null ? "her room" : no + 1} ${who.find((w) => w.who === id)?.label || "somebody"} is in the way`, `shot ${n} ${b} ${id} ${q}`]);
        });
      }
    });
    return out;
  };
  const trouble = (g, was, video) => clashes(g, video).find(([d, , pair]) => d > (was.get(pair) || 0) + 0.005);
  const before = (g, video) => new Map(clashes(g, video).map(([d, , pair]) => [pair, d]));
  const seatElsewhere = (g) => (meta.place?.shots || []).findIndex((x, n) => x.seat && meta.numbers?.[n] !== o.shot && g.all.some((b) => who[b].kind === "set" && ((s) => s && inside(s, x.seat, 0.1) && s.z1 < 1.7)(shape(b, 0))));

  // ---- on the picture
  const px = (p) => {
    const q = new THREE.Vector3(...p).applyMatrix4(v.cam().matrixWorldInverse), deepness = -q.z, [w, h] = v.size();
    q.applyMatrix4(v.cam().projectionMatrix);
    return [(q.x + 1) / 2 * w, (1 - q.y) / 2 * h, deepness];
  };
  const through = (x, y) => {                                   // the line from the eye through that point of the picture
    const [w, h] = v.size(), a = new THREE.Vector3().setFromMatrixPosition(v.cam().matrixWorld);
    ray.set(a, new THREE.Vector3(x / w * 2 - 1, 1 - y / h * 2, 0.5).applyMatrix4(v.cam().projectionMatrixInverse).applyMatrix4(v.cam().matrixWorld).sub(a).normalize());
    return ray.ray;
  };
  const onFloor = (x, y, z) => { const r = through(x, y), t = (z - r.origin.z) / r.direction.z; return t > 0 && t < 60 ? r.at(t, new THREE.Vector3()).toArray() : null; };
  const points = (i) => {                                       // points all over it, in the world: for its name and for a finger on it
    const k = S.k, m = S.now[i], rig = who[i].rig;
    if (!person(i) || rig < 0) {
      const s = shape(i, k);
      if (s && !s.r) return corners(s).flatMap((c) => [[c[0], c[1], s.z0], [c[0], c[1], s.z1]]);
      const q = spot(i, k).p, L = P[i].legs?.[k], top = L ? 2 * L[6][2] - L[0][2] + 0.1 : 1.6;
      return [[q[0] - 0.25, q[1], q[2]], [q[0] + 0.25, q[1], q[2]], [q[0], q[1], top + (m?.by[2] || 0)]];
    }
    const n = S.rigs[rig].bones.length, heads = T[`heads${rig}`], B = S.rigs[rig].boneMatrices, M = new THREE.Matrix4(), out = [];
    for (let b = 0; b < n; b++) out.push(new THREE.Vector3().fromArray(heads, b * 3).applyMatrix4(M.fromArray(B, b * 16)).toArray());
    return out;
  };
  const figure = (x, y) => {                                    // who is under this point of the picture, -1 = nobody
    const r = through(x, y), hits = [];
    for (const t of S.things) if (t.o.visible && !t.o.isSkinnedMesh) for (const h of ray.intersectObject(t.o, false)) hits.push([h.distance, list.find((i) => parts[i].includes(t)) ?? -1]);
    const near = Math.min(1e9, ...hits.map((h) => h[0]));
    for (const i of list) if (person(i) && who[i].rig >= 0 && seen(i, S.k)) {
      const q = points(i).map(px).filter((p) => p[2] > 0.05), xs = q.map((p) => p[0]), ys = q.map((p) => p[1]), far = Math.hypot(...add(spot(i, S.k).p, r.origin.toArray(), -1));
      if (q.length && x > Math.min(...xs) - 8 && x < Math.max(...xs) + 8 && y > Math.min(...ys) - 8 && y < Math.max(...ys) + 8 && far < near + 0.5) hits.push([far - 0.5, i]);
    }
    return hits.sort((a, b) => a[0] - b[0])[0]?.[1] ?? -1;
  };
  const tags = at(".s3-tags"), tag = list.map((i) => {
    const b = document.createElement("button");
    b.className = "s3-tag";
    b.textContent = name(i);
    b.dataset.who = i;
    b.hidden = true;
    b.title = "Drag it over the floor. The arrow keys move it in small steps";
    tags.append(b);
    return b;
  });
  const turnB = at(".s3-turn"), liftB = at(".s3-lift");
  const movable = (i) => i >= 0 && !hangs[i] && who[i].known !== false && seen(i, S.k) && holder(i, S.k) < 0;
  const place = () => {                                          // the names and the two handles, where their figures are now
    const [w, h] = v.size(), show = !v.playing();
    let hands = false;
    list.forEach((i) => {
      const b = tag[i], on = show && movable(i) && (i === pick || i === over || who[i].kind !== "set");
      b.hidden = !on;
      if (!on) return;
      const ps = points(i), top = Math.max(...ps.map((p) => p[2])), q = ps.map(px).filter((p) => p[2] > 0.1), mid = q.reduce((a, p) => a + p[0], 0) / (q.length || 1);
      const y = q.length ? Math.min(...q.map((p) => p[1])) - (top > 0.3 ? 14 : 6) : -99, off = !q.length || mid < 10 || mid > w - 10 || y > h + 20;
      b.hidden = off && i !== pick;
      const x = Math.max(b.offsetWidth / 2 + 4, Math.min(w - b.offsetWidth / 2 - 4, mid)), yy = Math.max(64, Math.min(h - 12, y));
      b.style.transform = `translate(${x.toFixed(1)}px, ${yy.toFixed(1)}px) translate(-50%, -100%)`;
      b.classList.toggle("on", i === pick);
      if (i !== pick) return;
      hands = true;
      const wide = Math.max(b.offsetWidth / 2 + 28, 62);
      turnB.style.transform = `translate(${Math.min(w - 24, x + wide).toFixed(1)}px, ${yy.toFixed(1)}px) translate(-50%, -100%)`;
      liftB.style.transform = `translate(${Math.max(24, x - wide).toFixed(1)}px, ${yy.toFixed(1)}px) translate(-50%, -100%)`;
    });
    turnB.hidden = liftB.hidden = !hands;
  };

  // ---- the line under the picture: what is picked, and what its change counts for
  const wayNow = (i) => { const l = lastOf(i); return l ? (l[0] === "whole" ? "video" : wayOf(l[1])) : who[i].kind === "set" ? scope || "video" : "all"; };
  const lifted = (i) => {                                        // how high it is over what is below it
    const s = shape(i, S.k);
    if (!s) return 0;
    return person(i) ? spot(i, S.k).lift : s.z0 - under(i, middle(i, S.k), group(i).all)[0] - (stands[i][1] < 0 ? boxes[i][2] + P[i].root[0][2] : 0);
  };
  const here = (i) => byhand.shotOnly(S.at(i, N - 1), hand.whole.find((m) => m.who === who[i].who));      // where this shot's own changes leave it at the end
  const row = () => {
    const box = at(".s3-hand"), mine = hand.moves.length, x = who[pick];
    if (!x) {
      box.innerHTML = `${v.around() ? "" : "<span>Drag a name to move somebody or something.</span>"}${lens.html()}<span class="vt-gap"></span>${mine && !v.around() ? '<button data-s3="own-shot" title="Everybody, everything and the camera in this shot back to where the studio had them">This shot as the studio made it</button>' : ""}`;
      return mark();
    }
    const g = group(pick), sit = g.seat, last = g.all.some((i) => lastOf(i)), end = here(pick), next = end && (Math.hypot(...end.by) > 0.01 || Math.abs(end.turn) > 0.01) && mode !== "video" && o.next().length;
    box.innerHTML = `<b>${esc(x.label)}</b><label>The change counts for <select data-s3="way" ${sit ? 'disabled title="They move together, so it counts for the whole shot"' : ""}>${S3_WAYS
      .filter(([w]) => w !== "video" || x.kind === "set").map(([w, l]) => `<option value="${w}" ${w === (sit ? "all" : mode) ? "selected" : ""}>${l}</option>`).join("")}</select></label>
      ${lifted(pick) > 0.02 ? '<button data-s3="down">⬇ Put down</button>' : ""}
      ${last ? '<button data-s3="own" title="Back to where the studio had it">Back to the studio\'s own</button>' : ""}
      ${next ? `<button data-s3="next" title="In the next shot ${esc(x.label)} stands at the old place again. This moves it there too">➡ In the next shot too</button>` : ""}`;
    mark();
  };
  const mark = () => {                                           // where in the shot a change counts, under the small pictures
    const bar = at(".s3-span"), which = pick >= 0 ? [pick] : list, n = 80;
    const on = Array.from({ length: n }, (_, x) => { const k = Math.round(x / (n - 1) * (N - 1)); return which.some((i) => hand.whole.some((m) => m.who === who[i].who) || (person(i) ? S.plan(i).some(([m, walks]) => (walks ? byhand.share(walks, k)[0] : byhand.weight(m, k, N, S.fps)) > 0.01)
      : hand.moves.some((m) => m.who === who[i].who && byhand.weight(m, k, N, S.fps) > 0.01))); });
    const cut = [];
    on.forEach((a, x) => { if (!x || a !== on[x - 1]) cut.push([a, x, x + 1]); else cut[cut.length - 1][2] = x + 1; });
    bar.innerHTML = on.some(Boolean) ? cut.filter((c) => c[0]).map(([, a, b]) => `<i style="left:${a / n * 100}%;width:${(b - a) / n * 100}%"></i>`).join("") : "";
    bar.title = on.some(Boolean) ? "Here a change by hand counts" : "";
  };
  const choose = (i) => { if (i === pick) return; pick = i; if (i >= 0) mode = wayNow(i); row(); v.draw(); };

  // ---- keeping a change
  let mine = false;                                             // (else it's an undo: what was said isn't true any more)
  const keep = (h, same) => { mine = true; o.write(h.moves, h.whole, lensOf(h), same, meta.own_place === false ? undefined : meta.place?.variant); mine = false; v.changed(); };
  const tellHow = (i, d) => {
    const far = Math.round(Math.hypot(d.by[0], d.by[1]) * 100), up = Math.round(d.by[2] * 100), deg = Math.round(Math.abs(d.turn) * 57.3);
    const plan = person(i) ? S.plan(i).slice(-1)[0] : null, walks = plan?.[1], m = plan?.[0];
    if (S.up > 0.01) return ["The camera goes up a little: it never looks up a skirt", true];
    if (far && walks) return [walks[0][3] ? `${name(i)} walks there` : `No time to walk there, so ${name(i)} stands there from the start`];
    if (far && m && m.how !== "now" && m.at && Math.hypot(m.by[0], m.by[1]) >= byhand.WALK) return [`${name(i)} can't walk here, so this would slide. "The whole shot" looks better`, true];
    return [`${name(i)} ${[far ? `moved ${far} cm` : "", up ? `${up > 0 ? "up" : "down"} ${Math.abs(up)} cm` : "", deg ? `turned ${deg}°` : ""].filter(Boolean).join(", ") || "stays"}`];
  };
  const start = (i) => {
    const g = group(i), k = v.k();
    g.at = Object.fromEntries(g.all.map((b) => [b, spot(b, k).p]));
    return { i, g, k, from: copy(hand), was: before(g, false), ok: { by: [0, 0, 0], turn: 0 }, way: g.seat ? "all" : mode === "video" ? "all" : mode, video: !g.seat && mode === "video" };
  };
  const tryIt = (D, d) => { use(moved(D.from, D.g, d, D.way, D.k)); return trouble(D.g, D.was); };
  // as near to d as it gets: straight there, else up to what is in the way and along its edge
  const reach = (D, d) => {
    let bad = tryIt(D, d);
    if (!bad) { D.ok = d; return null; }
    const mix = (a, b, t) => ({ by: a.by.map((x, n) => x + (b.by[n] - x) * t), turn: a.turn + (b.turn - a.turn) * t }), go = (to) => {
      let lo = 0, hi = 1;
      for (let n = 0; n < 6; n++) { const t = (lo + hi) / 2; if (tryIt(D, mix(D.ok, to, t))) hi = t; else lo = t; }
      D.ok = mix(D.ok, to, lo);
    };
    go(d);
    for (const a of [0, 1]) { const to = copy(D.ok); to.by[a] = d.by[a]; if (!tryIt(D, to)) D.ok = to; else go(to); }
    tryIt(D, D.ok);
    return bad;
  };
  const settle = (D, d) => {                                     // a small thing stands on whatever is under it
    if (!small(D.g.main)) return d;
    const s = shape(D.g.main, D.k), c = add(D.g.at[D.g.main], d.by), low = boxes[D.g.main][2], top = under(D.g.main, [c[0], c[1], D.g.at[D.g.main][2] + low + 0.5], D.g.all)[0];
    return s ? { ...d, by: [d.by[0], d.by[1], top - (D.g.at[D.g.main][2] + low)] } : d;
  };
  const finish = async (D) => {
    const d = D.ok, none = !d.turn && Math.hypot(...d.by) < 0.005, set = who[D.g.main].kind === "set";
    if (none) { use(hand); return v.draw(); }
    let way = D.video ? "video" : D.way, said = null;
    const others = (meta.numbers || []).filter((n) => n !== null && n !== o.shot).length;
    if (set && !D.g.seat && !scope && others && !lastOf(D.g.main) && (way === "video" || way === "all") && meta.own_place !== false) {       // the first piece of furniture: for how long?
      asking = true;
      const a = await openModal({ title: `Move the ${name(D.g.main).toLowerCase()}`, body: '<p class="modal-msg">Should it stand there in the whole video, or only in this shot?</p>',
        buttons: [{ label: "Only this shot", value: "all" }, { label: "The whole video", value: "video", primary: true }] });
      asking = false;
      if (!v.alive()) return;
      if (!a) { use(hand); return v.draw(); }
      scope = mode = way = a;
    } else if (set && way === "video" && !others) way = mode = "all";
    if (way === "video") {                                      // somebody is there in another shot: only here then
      use(hand);
      const seat = seatElsewhere(D.g), was = before(D.g, true);
      use(moved(D.from, D.g, d, "video", D.k));
      const bad = trouble(D.g, was, true);
      if (seat >= 0 || bad) {
        way = mode = "all";
        said = [`${seat >= 0 ? `Somebody sits on it in shot ${(meta.numbers[seat] ?? 0) + 1}` : bad[1]}, so it only moves in this shot`, true];
      }
    }
    const h = moved(D.from, D.g, d, way, D.k);
    keep(h, D.same);
    const jumps = lens.leaps();                                  // (moved into the way of the camera by hand)
    v.tell(...(jumps ? [`${jumps}. Place it again, or Undo`, true] : said || tellHow(D.i, d)));
  };
  let steps = ["", 0];                                         // (after the last step: how everything stood, and when)
  const nudge = (d) => {                                         // the arrow keys: one step
    if (pick < 0 || asking || !movable(pick)) return;
    const D = start(pick), bad = reach(D, settle(D, d)), step = `${sig} ${pick}`;
    D.same = step === steps[0] && performance.now() - steps[1] < 1500;
    if (bad && Math.hypot(...D.ok.by) < 0.005) { use(hand); return v.tell(bad[1], true); }
    return finish(D).then(() => { steps = [`${sig} ${pick}`, performance.now()]; });
  };

  // ---- mouse, finger, keys
  const pos = (e) => { const r = v.view.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; };
  const locked = (i) => (who[i].kind === "set" && meta.own_place === false ? "This place isn't made yet, so its furniture can't be moved yet" : "");
  const lens = shot3dCam(S, v, { camera: () => hand.camera, use: (camera) => use({ ...hand, camera }), keep: (camera) => keep({ ...hand, camera }), spot, name, seen, people: list.filter(person) });
  const H = {
    get pick() { return pick; },
    unpick: () => { pick = -1; row(); },
    get busy() { return !!drag || asking; },
    place, row,
    sync: () => {                                                // the video's own numbers again (an undo, a save that took something out)
      const h = o.hand();
      if (!h) return false;
      const now = JSON.stringify(h);
      if (now === sig) return true;
      if (sig && !mine) { v.tell(""); v.changed(); }
      sig = now;
      hand = copy(h);
      use(hand);
      S.show(v.k());
      if (pick >= 0) mode = wayNow(pick);
      if (S.lost) v.tell(lens.lost(), true);
      o.lost?.(!!S.lost);
      row();
      v.draw();
      return true;
    },
    down: (e) => {                                                // true = it took it
      if (asking) return true;
      if (drag) return true;                                     // (a second finger)
      const b = e.target.closest(".s3-tag, .s3-turn, .s3-lift"), [x, y] = pos(e);
      let i = b?.dataset.who !== undefined ? +b.dataset.who : b ? pick : figure(x, y);
      if (i >= 0 && holder(i, S.k) >= 0) { v.tell(`${name(i)} is in ${name(holder(i, S.k))}'s hand: move ${name(holder(i, S.k))} instead`); i = holder(i, S.k); }
      tap = null;
      if (!b && i !== pick && v.around()) {                      // (looking around a drag turns the view, whatever is under it: a tap picks)
        tap = { id: e.pointerId, x, y, i: movable(i) ? i : -1 };
        return false;
      }
      if (!movable(i)) { if (!b) choose(-1); return false; }
      v.stop();
      choose(i);
      if (locked(i)) { v.tell(locked(i), true); return true; }
      const D = drag = start(i), c = D.g.at[D.g.main];
      Object.assign(D, { id: e.pointerId, x, y, kind: b?.classList.contains("s3-turn") ? "turn" : b?.classList.contains("s3-lift") ? "lift" : "move", p0: px(c), c, high: lifted(D.g.main) });
      return true;
    },
    move: (e) => {
      if (drag && e.pointerId === drag.id) { if (e.pointerType === "mouse" && !e.buttons) H.up(e); else drag.now = pos(e); }      // (let go where nobody heard it)
      else if (!drag && e.pointerType === "mouse" && !e.buttons) mouse = e.target.closest(".s3-tag, .s3-turn, .s3-lift") ? null : pos(e);
    },
    tick: () => {                                                // one picture a frame, however fast the mouse is
      if (mouse && !v.playing()) {
        const i = figure(...mouse);
        mouse = null;
        if (i !== over) { over = i; v.view.style.cursor = movable(i) ? "grab" : ""; place(); }
      }
      if (!drag?.now) return;
      const D = drag, [x, y] = D.now, dx = x - D.x, dy = y - D.y;
      D.now = null;
      if (!D.on && Math.hypot(dx, dy) < 4) return;               // (a tap picks, it doesn't move)
      D.on = true;
      let d;
      if (D.kind === "turn") d = { by: [0, 0, 0], turn: dx * 0.012 };
      else if (D.kind === "lift") {
        const up = Math.max(-D.high, -dy * D.p0[2] * 2 / (v.cam().projectionMatrix.elements[5] * v.size()[1]));
        d = { by: [0, 0, D.high + up < 0.03 ? -D.high : up], turn: 0 };
      } else {
        const g = onFloor(D.p0[0] + dx, D.p0[1] + dy, D.c[2]);
        if (!g) return;
        const by = add(g, D.c, -1), far = Math.hypot(by[0], by[1]), most = Math.min(1, 8 / Math.max(1e-6, far));
        d = settle(D, { by: [by[0] * most, by[1] * most, 0], turn: 0 });
      }
      const bad = reach(D, d);
      v.tell(bad ? bad[1] : tellHow(D.i, D.ok)[0], !!bad || S.up > 0.01);
      v.draw();
    },
    up: (e) => {
      if (tap?.id === e.pointerId) {
        const t = tap, [x, y] = pos(e);
        tap = null;
        if (e.type === "pointerup" && Math.hypot(x - t.x, y - t.y) < 4) { choose(t.i); if (t.i >= 0 && locked(t.i)) v.tell(locked(t.i), true); }
      }
      if (!drag || e.pointerId !== drag.id) return;
      if (drag.now) H.tick();
      const D = drag;
      drag = null;
      if (e.type === "pointercancel") { use(hand); return v.draw(); }
      if (D.on) finish(D); else v.draw();
    },
    key: (e) => {                                                // true = it took it
      const way = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, 1], ArrowDown: [0, -1] }[e.key];
      if (pick < 0 || !way) return false;
      const M = v.cam().matrixWorld.elements, flatten = (x, y) => { const d = Math.hypot(x, y) || 1; return [x / d, y / d]; }, r = flatten(M[0], M[1]), f = [-r[1], r[0]];
      if (locked(pick)) v.tell(locked(pick), true);
      else nudge({ by: [0, 1].map((n) => (r[n] * way[0] + f[n] * way[1]) * S3_SMALL).concat(0), turn: 0 });
      return true;
    },
    focus: (i) => { if (!drag) choose(i); },                     // (a name reached with Tab)
    escape: () => { if (drag) { drag = null; use(hand); v.tell(""); v.draw(); return true; } if (pick < 0) return false; choose(-1); return true; },
    why: lens.why,
    act: (a, b) => {
      if (asking) return;
      if (a === "own-shot") { keep({ moves: [], whole: hand.whole, camera: null }); v.tell(hand.whole.length ? "This shot is the studio's own again. What you moved in the whole video stays" : "This shot is the studio's own again"); }
      if (a.startsWith("cam-")) return lens.act(a, b);
      if (pick < 0) return;
      const g = group(pick), ids = g.all.map((i) => who[i].who);
      if (a === "own") { keep({ moves: hand.moves.filter((m) => !ids.includes(m.who)), whole: hand.whole.filter((m) => !ids.includes(m.who)) }); v.tell(`${name(pick)} is back where the studio had it`); }
      if (a === "down") {
        const D = start(pick);
        D.ok = { by: [0, 0, -lifted(g.main)], turn: 0 };
        finish(D);
      }
      if (a === "next") {
        const blocked = [], gone = [];
        for (const i of g.all) {
          const e = here(i);
          if (!e || S.P[i].legs && Math.hypot(e.by[0], e.by[1]) < 1e-3 && !e.turn) continue;
          const way = { who: who[i].who, part: "all", by: e.by.map((x) => +x.toFixed(4)), turn: +e.turn.toFixed(4), at: 0, how: "on" };
          for (const n of o.next()) {
            const path = (meta.place?.shots || [])[(meta.numbers || []).indexOf(n)]?.people[who[i].who];
            const hit = person(i) && (path || []).map((p) => list.filter((j) => !person(j) && !g.all.includes(j)).find((j) => { const s = shape(j, N - 1); return s && deep(s, { c: add([...p, 0], e.by), r: S3_BODY, z0: 0, z1: 1.6 }) > deep(s, { c: p, r: S3_BODY, z0: 0, z1: 1.6 }) + 0.005; })).find((j) => j !== undefined);
            if (person(i) && !path) gone.push(n);
            else if (hit !== undefined && hit !== false) blocked.push([n, hit]);
            else o.writeNext(n, way);
          }
        }
        o.done();
        if (blocked.length) v.tell(`${inTheWay(blocked[0][1])} in shot ${blocked[0][0] + 1}, so nothing moves there`, true);
        else if (gone.length) v.tell(`${name(pick)} isn't in the next shot`, true);
        else v.tell(`${name(pick)} stands there in the next shot too`);
      }
    },
    way: (to) => {                                               // the last change counts for something else from now on
      const g = group(pick), k = v.k(), last = lastOf(pick), was = mode;
      mode = to;
      if (who[pick].kind === "set") scope = to === "video" ? "video" : scope || "all";
      if (!last) return;
      const h = copy(hand), key = JSON.stringify([last[1].at, last[1].how]), out = [];
      for (const i of g.all) {
        const l = lastOf(i, h);
        if (!l || l[0] !== last[0] || (l[0] === "moves" && JSON.stringify([l[1].at, l[1].how]) !== key)) continue;
        h[l[0]].splice(h[l[0]].indexOf(l[1]), 1);
        out.push([i, l[1]]);
      }
      use(h);
      const old = before(g, to === "video");
      for (const [i, m] of out) {
        if (to === "video" && who[i].kind === "set") gather(h.whole, { who: m.who, by: m.by, turn: m.turn });
        else gather(h.moves, { who: m.who, part: "all", by: m.by, turn: m.turn || 0, ...time(to === "video" ? "all" : to, k) });
      }
      use(h);
      const seat = to === "video" ? seatElsewhere(g) : -1, bad = trouble(g, old, to === "video");
      if (bad || seat >= 0) { use(hand); mode = was; row(); v.draw(); return v.tell(`${bad ? bad[1] : "Somebody sits on it in another shot"}, so that doesn't work here`, true); }
      keep(h);
      v.tell(to === "on" && !k ? "This is the start, so it counts for the whole shot" : tellHow(pick, { by: out[0]?.[1].by || [0, 0, 0], turn: out[0]?.[1].turn || 0 })[0]);
    },
    spot: (id) => { const i = who.findIndex((x) => x.who === id), r = v.view.getBoundingClientRect(), q = px(add(spot(i, S.k).p, [0, 0, 0.3])); return [r.left + q[0], r.top + q[1]]; },
  };
  S.show(v.k());
  return H;
}
