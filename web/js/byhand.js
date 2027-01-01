// Changes made by hand in the 3D view: where somebody or something goes instead. The same sum as the first half of pipeline/byhand.py (what
// the fields mean stands there): this one shows it while you drag, that one goes into the video. tests/test_byhand.py runs both on
// tests/byhand_cases.json, pipeline/shot_measure.py compares them in pixels. Change both or neither.
// Metres and radians, z up. A turn is 9 numbers (rows), a place change 12: the turn, then the shift.
const byhand = (() => {
  const RAMP = 0.3, BLINK = 0.2, SOFT = 0.6, WALK = 0.3, STEP = 0.5, PACE = 0.42, HURRY = 0.24;
  const LOW_NEAR = 3.6, hem = { tilt: 0, near: 0, air: 0 };      // (hem: byhand.py's HEM_TILT, HEM_NEAR and AIR_LOW, set from the read-out)
  const WALL_OFF = 0.35, BODY_OFF = 0.35, FLOOR_OFF = 0.1, LAMPS_FAR = 4.3, LAMPS_DOWN = 0.5;
  const rnd = (x) => Math.floor(x + 0.5);
  const smooth = (x) => { const c = Math.min(1, Math.max(0, x)); return c * c * (3 - 2 * c); };
  const ease = (u) => (u < 0.25 ? u * u / 0.375 : u > 0.75 ? 1 - (1 - u) * (1 - u) / 0.375 : (u - 0.125) / 0.75);
  const wrap = (a) => a - 2 * Math.PI * rnd(a / (2 * Math.PI));
  const rotZ = (a) => { const c = Math.cos(a), s = Math.sin(a); return [c, -s, 0, s, c, 0, 0, 0, 1]; };
  const rot = (R, v) => [R[0] * v[0] + R[1] * v[1] + R[2] * v[2], R[3] * v[0] + R[4] * v[1] + R[5] * v[2], R[6] * v[0] + R[7] * v[1] + R[8] * v[2]];
  const times = (A, B) => [0, 3, 6].flatMap((i) => [0, 1, 2].map((j) => A[i] * B[j] + A[i + 1] * B[j + 3] + A[i + 2] * B[j + 6]));
  const add = (a, b, k = 1) => [a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k];
  const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  const unit = (a) => { const d = Math.sqrt(dot(a, a)) || 1; return [a[0] / d, a[1] / d, a[2] / d]; };
  const arc = (p, q) => {                       // the smallest turn from direction p to q
    const a = unit(p), b = unit(q), x = a[1] * b[2] - a[2] * b[1], y = a[2] * b[0] - a[0] * b[2], z = a[0] * b[1] - a[1] * b[0], k = 1 / Math.max(1e-6, 1 + dot(a, b));
    return [1 - k * (y * y + z * z), k * x * y - z, k * x * z + y, k * x * y + z, 1 - k * (x * x + z * z), k * y * z - x, k * x * z - y, k * y * z + x, 1 - k * (x * x + y * y)];
  };
  const about = (R, p, q) => [...R, ...add(q, rot(R, p), -1)];          // turned by R, point p comes to lie on q
  const after = (M, N) => [...times(M, N), ...add(rot(M, N.slice(9)), M.slice(9))];      // first N, then M
  const atPoint = (M, p) => add(rot(M, p), M.slice(9));

  // how much of a change counts at frame k of n, when nobody walks
  const weight = (m, k, n, fps) => {
    let a = rnd((m.at || 0) * (n - 1));
    if (m.how === "now") {
      const long = Math.max(1, rnd(BLINK * fps));
      if (!m.cut) a = Math.max(0, Math.min(a, n - long));
      return a <= k && k < a + long ? 1 : 0;
    }
    if (m.how === "on") return k >= a ? 1 : smooth(1 - (a - k) / Math.max(1, rnd(RAMP * fps)));
    return smooth(1 - Math.abs(k - a) / Math.max(1, rnd((m.s || SOFT) * fps)));
  };
  // on straight legs on the floor and not walking already, from frame a to b
  const standing = (P, a, b) => {
    const r0 = P.root[Math.min(P.n - 1, Math.max(0, a))];
    for (let k = Math.max(0, a); k <= Math.min(P.n - 1, b); k++) {
      const r = P.root[k], L = P.legs[k];
      if (Math.hypot(r[0] - r0[0], r[1] - r0[1]) > 0.1 || r[2] > 0.05) return false;
      for (const i of [0, 3]) if (L[i][2] - L[i + 2][2] < 0.85 * P.leg || L[i + 2][2] - r[2] > 0.25 * P.leg) return false;
    }
    return true;
  };
  // the walks of a change: [first frame, last, 1 = there / -1 = back, steps (0 = no time to walk: there already)], null = nobody walks
  const spans = (m, P) => {
    const d = Math.hypot(m.by[0], m.by[1]), { n, fps } = P, a = rnd((m.at || 0) * (n - 1));
    if (!P.legs || d < WALK || m.how === "now" || (m.how === "on" && a <= 0)) return null;
    const steps = Math.max(1, Math.ceil(d / (STEP * P.leg / 0.8) - 1e-9)), need = rnd(Math.max(0.8, PACE * (steps + 1)) * fps), least = rnd(Math.max(0.6, HURRY * (steps + 1)) * fps);
    const long = Math.max(need, rnd((m.s || SOFT) * fps)), back = a + rnd(0.3 * fps), done = [];
    for (let [k0, k1, way] of m.how === "on" ? [[a - need, a, 1]] : [[a - long, a, 1], [back, back + long, -1]]) {
      if (!m.cut) { k0 = Math.max(0, k0); if (way < 0) k1 = Math.min(n - 1, k1); }
      if (k1 - k0 < least) done.push([k0, k1, way, 0]);
      else if (!standing(P, k0, k1)) return null;
      else done.push([k0, k1, way, steps]);
    }
    return done;
  };
  const plan = (P, moves) => moves.map((m) => [m, spans(m, P)]);
  // [how far along they are at frame k, the walk they are on or null]
  const share = (walks, k) => {
    let at = 0;
    for (const [k0, k1, way, steps] of walks) {
      if (k <= k0 && (way < 0 || steps)) return [way < 0 ? 1 : 0, null];
      if (!steps) at = 1;
      else if (k >= k1) at = way > 0 ? 1 : 0;
      else if (k > k0) { const u = (k - k0) / (k1 - k0); return [way > 0 ? ease(u) : 1 - ease(u), [k0, k1, way, steps, u]]; }
    }
    return [at, null];
  };

  // { by, turn } of something without legs
  const thing = (moves, k, n, fps) => {
    let by = [0, 0, 0], turn = 0;
    for (const m of moves) { const w = weight(m, k, n, fps); by = add(by, m.by, w); turn += (m.turn || 0) * w; }
    return { by, turn };
  };
  // { by, turn, all, and while they walk legL, kneeL, footL, armL ... } (P and the rest: byhand.py person)
  const person = (P, planned, k) => {
    let by = [0, 0, 0], turn = 0, walk = null;
    for (const [m, walks] of planned) {
      const t = m.turn || 0;
      if (!walks) { const w = weight(m, k, P.n, P.fps); by = add(by, m.by, w); turn += t * w; continue; }
      const [w, on] = share(walks, k);
      if (on) {
        if (walk) turn += (walk[0].turn || 0) * walk[1];      // (two walks at once: the later one has the legs)
        walk = [m, w, on];
      } else turn += t * w;
      by = add(by, m.by, w);
    }
    const root = P.root[k].slice(0, 3);
    if (!walk) return { by, turn, all: about(rotZ(turn), root, add(root, by)) };
    const [m, w, [k0, k1, way, steps, u]] = walk, yaw = P.root[k][3], was = P.root[Math.max(0, k0)][3];
    const ahead = Math.atan2(m.by[0] * way, -m.by[1] * way), mine = m.turn || 0, edge = Math.min(RAMP * P.fps, (k1 - k0) / 2);
    const q = smooth(Math.min(k - k0, k1 - k) / edge), first = wrap(ahead - was - turn - (way > 0 ? 0 : mine));      // (they face the way they go)
    const own = u < 0.5 ? (way < 0 ? mine : 0) : (way > 0 ? mine : 0);
    turn += own + q * (wrap(ahead - was - turn - own) + was - yaw);
    const R = rotZ(turn), L = P.legs[k];
    // the feet: one swings while the other stays where it was put; every landing is a step further, the last two side by side
    const x = ease(u) * steps + 0.5, j = Math.min(steps, Math.floor(x)), f = smooth(j === 0 ? (x - 0.5) * 2 : j === steps ? (x - steps) * 2 : x - j);
    const lands = (i) => Math.min(1, Math.max(0, (i + 1) / steps)), low = first >= 0, goal = [];      // (the foot on the side they turn to goes first)
    let drop = 0;
    for (const i of [0, 3]) {
      const swings = (j % 2 === 0) === ((i === 0) === low), g = swings ? lands(j - 2) + (lands(j) - lands(j - 2)) * f : lands(j - 1);
      const lift = swings ? 0.07 * P.leg / 0.8 * Math.sin(Math.PI * f) : 0, place = (p) => add(add(root, rot(R, add(p, root, -1))), by);
      const to = add(place(L[i + 2]), m.by, (way > 0 ? g : 1 - g) - w), hip = place(L[i]), v = add(L[i + 2], L[i], -1);
      to[2] += lift;
      const long = L[i + 1] ? Math.max(Math.sqrt(dot(v, v)), 0.995 * P.leg) : Math.sqrt(dot(v, v));
      drop = Math.max(drop, hip[2] - to[2] - Math.sqrt(Math.max(0, long * long - (to[0] - hip[0]) ** 2 - (to[1] - hip[1]) ** 2)));
      goal.push(to);
    }
    by = [by[0], by[1], by[2] - drop];
    const M = about(R, root, add(root, by)), out = { by, turn, all: M }, wayAhead = [Math.sin(yaw + turn), -Math.cos(yaw + turn), 0];
    for (const [i, side, to] of [[0, "L", goal[0]], [3, "R", goal[1]]]) {
      const hip = atPoint(M, L[i]), foot = atPoint(M, L[i + 2]);
      if (!L[i + 1]) { out["leg" + side] = after(about(arc(add(foot, hip, -1), add(to, hip, -1)), hip, hip), M); continue; }      // a leg without a knee
      const knee = atPoint(M, L[i + 1]), ka = add(knee, hip, -1), kb = add(foot, knee, -1), a = Math.sqrt(dot(ka, ka)), b = Math.sqrt(dot(kb, kb)), t = add(to, hip, -1);
      const far = Math.min(Math.max(Math.sqrt(dot(t, t)), Math.abs(a - b) + 0.02), a + b - 1e-5), v = unit(t), swing = arc(add(foot, hip, -1), v), e = rot(swing, ka);
      const bend = add(add(e, v, -dot(e, v)), add(wayAhead, v, -dot(wayAhead, v)), 0.03);      // (a straight leg bends forward)
      const along = (a * a - b * b + far * far) / (2 * far), e2 = add(add([0, 0, 0], v, along), unit(bend), Math.sqrt(Math.max(0, a * a - along * along)));
      out["leg" + side] = after(about(times(arc(e, e2), swing), hip, hip), M);
      out["knee" + side] = after(about(times(arc(rot(swing, kb), add(add([0, 0, 0], v, far), e2, -1)), swing), knee, add(hip, e2)), M);
      out["foot" + side] = after([1, 0, 0, 0, 1, 0, 0, 0, 1, ...add(to, foot, -1)], M);
    }
    const c = -Math.cos(Math.PI * f) * ((j % 2 === 0) === low ? 1 : -1) * 0.25 * q;      // the arms swing against the legs
    for (const [i, side, a] of [[6, "L", c], [7, "R", -c]]) {
      if (!L[i] || (side === "R" && P.hold.slice(Math.max(0, k0), k1 + 1).some(Boolean))) continue;
      const s = Math.sin(a), co = Math.cos(a), h = yaw + turn, p = atPoint(M, L[i]);
      out["arm" + side] = after(about(times(rotZ(h), times([1, 0, 0, 0, co, -s, 0, s, co], rotZ(-h))), p, p), M);
    }
    return out;
  };

  const shadow = (z, up) => (1 + 0.8 * Math.max(0, z)) / (1 + 0.8 * Math.max(0, z + up));
  // where the hem's points are with the change S: points = [[x, y, z, x, y, z]], hang = what the two parts hang on and how much the first counts
  const rimNow = (S, points, hang) => points.map((p, i) => { const a = atPoint(S[hang[i][0]] || S.all, p.slice(0, 3)), b = atPoint(S[hang[i][1]] || S.all, p.slice(3)); const w = hang[i][2]; return [a[0] * w + b[0] * (1 - w), a[1] * w + b[1] * (1 - w), a[2] * w + b[2] * (1 - w)]; });
  const rimOf = (p) => (p[4] ? [p[4], p[5]] : [[p], hem.near]);      // (somebody = [x, y, hem, seat] or [.., the hem's points, how much nearer it may be])
  const least = (seat, feet, size) => (feet > 0.3 * size ? -hem.air * size : Math.max(0, seat));
  const raised = (at, now, own, moved) => {
    let up = 0;
    now.forEach((p, j) => {
      const [rim, out] = rimOf(p);
      let low = rim.reduce((s, h) => Math.max(s, h[2] - Math.max(0.05, Math.hypot(at[0] - h[0], at[1] - h[1]) - out) * hem.tilt), -Infinity);
      if (Math.hypot(at[0] - p[0], at[1] - p[1]) < LOW_NEAR) low = Math.max(low, p[3] >= 0 ? Math.min(p[3], (own || at)[2]) : !moved || moved[j] ? -p[3] : low);
      up = Math.max(up, low - at[2]);
    });
    return up > 1e-6 ? up : 0;
  };
  const lifts = (need, along) => {               // one height for the whole shot, or one for each end of its way
    const top = Math.max(0, ...need);
    if (top <= 0 || !along) return need.map(() => top);
    let best = null;
    for (let i = 0; i < 21; i++) {
      const a = top * i / 20, b = need.reduce((m, x, k) => (along[k] > 1e-6 ? Math.max(m, (x - a * (1 - along[k])) / along[k]) : m), 0);
      if (need.every((x, k) => along[k] > 1e-6 || a >= x - 1e-9) && (!best || a + b < best[0] - 1e-9)) best = [a + b, a, b];
    }
    return along.map((u) => best[1] + (best[2] - best[1]) * u);
  };

  // ---- the camera by hand (what each does stands in byhand.py)
  const far3 = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
  const between = (a, b, u) => {
    const p = add(a.pos, a.look, -1), q = add(b.pos, b.look, -1), off = add(b.look, a.look, -1), look = add(a.look, off, u), line = add(a.pos, add(b.pos, a.pos, -1), u);
    const r0 = Math.hypot(p[0], p[1]), r1 = Math.hypot(q[0], q[1]);
    if (Math.min(r0, r1) < 0.05) return [line, look];
    const w = smooth(1 - Math.sqrt(dot(off, off)) / (0.5 * Math.sqrt(Math.min(dot(p, p), dot(q, q))))), a0 = Math.atan2(p[1], p[0]);
    const ang = a0 + wrap(Math.atan2(q[1], q[0]) - a0) * u, r = r0 + (r1 - r0) * u, circle = add(look, [Math.cos(ang) * r, Math.sin(ang) * r, p[2] + (q[2] - p[2]) * u]);
    return [add(line, add(circle, line, -1), w), look];
  };
  const onTriangle = (p, t) => {
    const a = t.slice(0, 3), b = t.slice(3, 6), c = t.slice(6, 9), ab = add(b, a, -1), ac = add(c, a, -1), ap = add(p, a, -1), d1 = dot(ab, ap), d2 = dot(ac, ap);
    if (d1 <= 0 && d2 <= 0) return a;
    const bp = add(p, b, -1), d3 = dot(ab, bp), d4 = dot(ac, bp);
    if (d3 >= 0 && d4 <= d3) return b;
    const vc = d1 * d4 - d3 * d2;
    if (vc <= 0 && d1 >= 0 && d3 <= 0) return add(a, ab, d1 / (d1 - d3));
    const cp = add(p, c, -1), d5 = dot(ab, cp), d6 = dot(ac, cp);
    if (d6 >= 0 && d5 <= d6) return c;
    const vb = d5 * d2 - d1 * d6;
    if (vb <= 0 && d2 >= 0 && d6 <= 0) return add(a, ac, d2 / (d2 - d6));
    const va = d3 * d6 - d5 * d4;
    if (va <= 0 && d4 - d3 >= 0 && d5 - d6 >= 0) return add(b, add(c, b, -1), (d4 - d3) / (d4 - d3 + d5 - d6));
    const k = 1 / (va + vb + vc);
    return add(add(a, ab, vb * k), ac, vc * k);
  };
  const nearest = (p, tris) => {
    const got = tris.map((t) => [far3(p, onTriangle(p, t)), t]), least = Math.min(...got.map(([d]) => d)) + 1e-4;
    return got.filter(([d]) => d <= least).map(([, t]) => t);
  };
  // nearest() for many triangles, 9 numbers each: most are ruled out by the ball round them
  const nearIn = (all) => {
    const n = all.length / 9, balls = new Float64Array(n * 4);
    if (!n) return null;
    for (let i = 0; i < n; i++) {
      const t = all.subarray(i * 9, i * 9 + 9), c = [0, 1, 2].map((x) => (t[x] + t[x + 3] + t[x + 6]) / 3);
      balls.set([...c, Math.max(...[0, 3, 6].map((x) => Math.hypot(t[x] - c[0], t[x + 1] - c[1], t[x + 2] - c[2])))], i * 4);
    }
    const low = new Float64Array(n);
    return (p) => {
      let most = Infinity;                       // no nearer than the ball's near side, no further than its middle + its size
      for (let i = 0, j = 0; i < n; i++, j += 4) {
        const d = Math.sqrt((p[0] - balls[j]) ** 2 + (p[1] - balls[j + 1]) ** 2 + (p[2] - balls[j + 2]) ** 2), r = balls[j + 3];
        low[i] = d - r;
        if (d < most) most = d;                  // (its middle is a point of it)
      }
      const some = [];
      for (let i = 0; i < n; i++) if (low[i] <= most + 2e-4) some.push(Array.from(all.subarray(i * 9, i * 9 + 9)));
      return nearest(p, some);
    };
  };
  const offWall = (p, tris) => {
    let best = null;
    for (const t of tris) {
      const c = onTriangle(p, t), a = [t[3] - t[0], t[4] - t[1], t[5] - t[2]], b = [t[6] - t[0], t[7] - t[1], t[8] - t[2]];
      const face = unit([a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]), side = dot(face, add(p, c, -1));
      if (!best || Math.abs(side) > Math.abs(best[2]) + 1e-5) best = [c, face, side];
    }
    if (!best) return p;
    const [c, face, side] = best;
    if (side > -1e-6 && far3(p, c) >= WALL_OFF) return p;
    return add(c, side > 1e-6 ? unit(add(p, c, -1)) : face, WALL_OFF);
  };
  // [p, why]: why = "" | "wall" | the number of the one in the way
  const clear = (p, people, room, near) => {
    let why = "";
    for (let n = 0; n < 3; n++) {
      const was = p;
      people.forEach((x, j) => {
        const d = Math.hypot(p[0] - x[0], p[1] - x[1]);
        if (!(d < BODY_OFF - 1e-6 && x[2] - 1 < p[2] && p[2] < x[2] + 1.1)) return;
        const to = d > 1e-4 ? [(p[0] - x[0]) / d, (p[1] - x[1]) / d] : [0, -1];
        p = [x[0] + to[0] * BODY_OFF, x[1] + to[1] * BODY_OFF, p[2]];
        why = j;
      });
      let q = p;
      if (room) q = [...[0, 1].map((i) => Math.min(room[1][i] - WALL_OFF, Math.max(room[0][i] + WALL_OFF, p[i]))), Math.min(room[1][2] - WALL_OFF, p[2])];
      if (near) q = offWall(q, near(q));
      if (far3(p, q) > 0.02) why = "wall";
      p = [q[0], q[1], Math.max(FLOOR_OFF, q[2])];
      if (far3(p, was) < 1e-6) break;
    }
    return [p, why];
  };
  const way = (C, n, spots, own, now, room, near, told) => {
    const a = C.from, b = C.to || C.from, part = C.part || [0, 1], out = [], need = [], on = Array.from({ length: n }, (_, k) => smooth(part[0] + (part[1] - part[0]) * k / Math.max(1, n - 1)));
    let high = 0;
    for (let k = 0; k < n; k++) {
      let [pos, look] = between(a, b, on[k]), why;
      if (C.follow) { const s = [spots[k][0], spots[k][1], 0]; pos = add(pos, s); look = add(look, s); }
      const want = pos;
      [pos, why] = clear(pos, now[k], room, near);
      out.push({ pos, look, up: 0, want, why });
      need.push(raised(pos, now[k], own[k], now[k].map(() => false)));
      for (const p of now[k]) if (p[3] < 0 && Math.hypot(pos[0] - p[0], pos[1] - p[1]) < LOW_NEAR) high = Math.max(high, -p[3]);
    }
    let ups = lifts(need, C.to && on.map((u) => (u - on[0]) / Math.max(1e-9, on[n - 1] - on[0])));
    told?.splice(0, 3, ups[0], ups[n - 1], high);
    if (C.cut && C.up) { const [c, d, e] = C.up; ups = ups.map((up, k) => Math.max(up, c + (d - c) * on[k])); high = Math.max(high, e); }
    ups = ups.map((up, k) => Math.max(up, high - out[k].pos[2]));
    out.forEach((x, k) => {
      const up = ups[k];
      if (!(up > 0)) return;
      let [p] = clear(add(x.pos, [0, 0, up]), now[k], room, near);
      p = add(p, [0, 0, raised(p, now[k], own[k])]);        // (the hem has the last word)
      x.up = p[2] - x.pos[2];
      x.pos = p;
      if (x.up > 0.02 && (need[k] > 0.02 || high > x.want[2])) x.why = "skirt";
    });
    return out;
  };
  // a camera `up` m higher that still looks at the same point and `aside` round it (own = the studio's own place before it went up for somebody who was moved) -> [where, its turn on top]
  const lifted = (pos, look, own, up, aside = 0) => { const was = add(look, own || pos, -1), to = add(add(add(pos, was), rot(rotZ(aside), was), -1), [0, 0, up]); return [to, arc(was, add(add(pos, was), to, -1))]; };
  // do two changes say the same? (whatever order their fields are in)
  const same = (a, b) => {
    if (typeof a !== "object" || typeof b !== "object" || !a || !b) return (a ?? null) === (b ?? null);
    return Array.isArray(a) === Array.isArray(b) && [...new Set([...Object.keys(a), ...Object.keys(b)])].every((k) => same(a[k], b[k]));
  };
  // can this be filmed? (byhand.py sound_camera: what can't be read, the studio's own camera films)
  const okCamera = (C) => {
    const view = (x) => ["pos", "look"].every((k) => Array.isArray(x?.[k]) && x[k].length === 3 && x[k].every(Number.isFinite)) && far3(x.pos, x.look) >= 0.05;
    return !!C && view(C.from) && (!C.to || view(C.to)) && (!C.part || (Array.isArray(C.part) && C.part.length === 2 && C.part[0] >= 0 && C.part[0] < C.part[1] && C.part[1] <= 1)) && (!C.up || (Array.isArray(C.up) && C.up.length === 3 && C.up.every(Number.isFinite)));
  };
  const partOf = (C) => (okCamera(C) && C.part) || [0, 1];
  const facing = (pos, look) => {                // right, up and back as columns
    const f = unit(add(look, pos, -1)), r = Math.hypot(f[0], f[1]) > 1e-4 ? unit([f[1], -f[0], 0]) : [1, 0, 0];
    return [r[0], r[1] * f[2] - r[2] * f[1], -f[0], r[1], r[2] * f[0] - r[0] * f[2], -f[1], r[2], r[0] * f[1] - r[1] * f[0], -f[2]];
  };
  const lampsSeen = (path) => [path[0], path[(path.length - 1) >> 1], path[path.length - 1]].every((x) => { const d = far3(x.pos, x.look); return d >= LAMPS_FAR || x.pos[2] - x.look[2] >= LAMPS_DOWN * d; });

  // ---- what stays true when shots are cut and joined (the moments are shares of their shot)
  const whole = (m) => m.how === "on" && !(m.at > 0);
  // what a shot has by hand, written back: nothing left = no field
  const keep = (s, moves, camera) => {
    if (moves?.length || camera) s.hand = { v: 1, ...(moves?.length ? { moves } : {}), ...(camera ? { camera } : {}) };
    else delete s.hand;
  };
  // shot s was cut: s is the first part now, b the second; c = where (share), len = how long it was (s)
  const reach = (m) => Math.max(m.s || SOFT, Math.hypot(m.by[0], m.by[1]) < WALK ? 0 : PACE * (Math.ceil(Math.hypot(m.by[0], m.by[1]) / STEP) + 1)) + 0.3;      // s
  const split = (s, b, c, len) => {
    const moves = s.hand?.moves || [], cam = s.hand?.camera, [t0, t1] = partOf(cam), at = +(t0 + (t1 - t0) * c).toFixed(5);
    const half = (part) => cam && { ...cam, ...(cam.to ? { part } : {}), ...(cam.up ? { cut: true } : {}) };      // (one that stands still, or only goes along, has no way to cut)
    delete b.hand;
    const first = [], second = [], near = (m) => m.how !== "now" && Math.abs(m.at - c) * len < reach(m);      // (further off nothing of it is left)
    for (const m of moves) {
      if (whole(m) || (m.how === "on" && m.at <= 0)) { first.push(m); second.push({ ...m }); continue; }
      const to = (at) => +at.toFixed(5), a = { ...m, at: to(m.at / c), cut: true }, z = { ...m, at: to((m.at - c) / (1 - c)), cut: true };
      if (m.at <= c || near(m)) first.push(a);
      if (m.how === "on" && m.at <= c) second.push({ ...m, at: 0 });
      else if (m.at > c || near(m)) second.push(z);
    }
    keep(s, first, half([t0, at]));
    keep(b, second, half([at, t1]));
  };
  // shot n goes into s: the changes of s stay, those of n come behind them (len = how long each was). One shot has one camera: that of s.
  // -> true when n had its own, which is gone now
  const merge = (s, n, lenS, lenN) => {
    const all = lenS + lenN, c = lenS / all, old = s.hand?.moves || [], out = old.map((m) => (whole(m) ? m : { ...m, at: +(m.at * c).toFixed(5) })), had = {};
    for (const m of old) if (m.how === "on") { const h = (had[m.who] ||= { by: [0, 0, 0], turn: 0 }); h.by = add(h.by, m.by); h.turn += m.turn || 0; }      // (where the first one left everybody)
    const moves = n.hand?.moves || [], start = {};
    for (const m of moves) if (whole(m)) { const h = (start[m.who] ||= { ...m, by: [0, 0, 0], turn: 0 }); h.by = add(h.by, m.by); h.turn += m.turn || 0; }
    for (const [who, m] of Object.entries(start)) {
      const h = had[who] || { by: [0, 0, 0], turn: 0 }, by = add(m.by, h.by, -1).map((x) => +x.toFixed(4)), turn = +(m.turn - h.turn).toFixed(4);
      if (Math.hypot(...by) > 0.01 || Math.abs(turn) > 0.01) out.push({ ...m, by, turn, at: +c.toFixed(5) });
    }
    for (const m of moves) if (!whole(m)) out.push({ ...m, at: +(c + m.at * (1 - c)).toFixed(5) });
    const a = s.hand?.camera, b = n.hand?.camera, [t0, t1] = partOf(a), [t2, t3] = partOf(b), same = (x) => JSON.stringify({ ...x, part: 0 });
    const one = a && b && same(a) === same(b) && (!a.to || t1 === t2);       // (two halves of one way, side by side again)
    const { part, cut, ...whole_ } = a || {}, all_ = one && (!a.to || (t0 === 0 && t3 === 1));
    keep(s, out, a && { ...whole_, ...(all_ ? {} : { ...(cut ? { cut } : {}), ...(one ? { part: [t0, t3] } : part ? { part } : {}) }) });
    return !!b && !one;
  };
  // a save took the changes of some people or things out (sent -> kept): out of the open video too, and nothing else of it, which may have
  // changed meanwhile. keys = which shots were sent, shotOf(key) = that shot as it is now
  const takeOut = (ep, sent, kept, keys, shotOf) => {
    const names = (list) => new Set((list || []).map((m) => m.who)), gone = (a, b) => { const left = names(b); return new Set([...names(a)].filter((w) => !left.has(w))); };
    const without = (list, out) => (list || []).filter((m) => !out.has(m.who));
    sent.shots.forEach((s, i) => {
      const left = kept.shots[i]?.hand?.moves || [], had = s.hand?.moves || [], out = gone(had, left), many = had.length > left.length, cam = s.hand?.camera, lost = cam && !kept.shots[i]?.hand?.camera;
      const now = (many || lost) && shotOf(keys[i]);
      if (!now?.hand) return;
      const mine = now.hand.moves || [], moves = !many ? mine : out.size ? without(mine, out) : mine.slice(0, left.length);      // (the same people, fewer changes: there were too many)
      keep(now, moves, lost && JSON.stringify(now.hand.camera) === JSON.stringify(cam) ? null : now.hand.camera);
    });
    for (const [sid, list] of Object.entries(sent.hand?.places || {})) {
      const out = gone(list, kept.hand?.places?.[sid]), now = ep.hand?.places?.[sid];
      if (!out.size || !now) continue;
      const moves = without(now, out), { [sid]: _, ...places } = ep.hand.places;
      if (moves.length) places[sid] = moves;
      if (Object.keys(places).length) ep.hand = { ...ep.hand, places }; else delete ep.hand;
    }
  };
  // which way round a place stands is kept as long as something in it is moved by hand (byhand.py: set_variants); n = undefined: nothing new
  const pin = (ep, sid, n) => {
    const here = ep.hand?.places?.[sid]?.length || ep.shots.some((s) => (s.set || ep.set || "cafe") === sid && (s.hand?.moves?.length || s.hand?.camera)), { [sid]: was, ...rest } = ep.set_variants || {};
    if (here && (was ?? n) !== undefined) rest[sid] = was ?? n;
    if (Object.keys(rest).length) ep.set_variants = rest; else delete ep.set_variants;
  };
  // where something is (at) without its change for the whole video, which counts in every shot by itself
  const shotOnly = (at, all) => (at && all ? { by: add(at.by, all.by, -1), turn: at.turn - (all.turn || 0) } : at);
  const unpin = (ep) => { for (const sid of Object.keys(ep.set_variants || {})) pin(ep, sid); };      // (its last changed shot may be gone)
  return { hem, between, nearest, nearIn, clear, way, facing, lampsSeen, okCamera, keep, split, merge, shotOnly, unpin, takeOut, pin, WALK, rnd, rotZ, rot, add, about, after, atPoint, weight, spans, plan, share, thing, person, shadow, rimNow, rimOf, least, raised, lifts, lifted, same };
})();
