// 🧊 One shot in 3D, in the editor's big middle place (vtimeline.js opens it). Two parts:
//   shot3dScene(three, meta, bin) puts everything where Blender had it (pipeline/shot_read.py): shapes once, places per frame, z up,
//   nothing worked out here, never between two frames. show(k) is all there is to it; setHand() puts what was moved by hand on top (byhand.js).
//   openShot3d(o) is the page's part: the picture while it opens, Play, the strip of pictures, Look around. Moving people and things:
//   shot3d_hand.js.
// Checked against Blender in pixels by pipeline/shot_measure.py: run it after changing anything in shot3dScene.
const S3_ABOVE = 0.35, S3_CLOSE = 2.4;             // looking around: never steeper up at a hem than byhand.hem, and beside her 35 cm above it, less and less up to 2.4 m away
const S3_NEAREST = 0.6;                                                  // m: no nearer to what you walk round

function shot3dScene(THREE, meta, bin) {
  const T = {}, kind = { f4: Float32Array, u1: Uint8Array, u2: Uint16Array, u4: Uint32Array };
  Object.assign(byhand.hem, meta.hem);
  for (const [name, [at, shape, type]] of Object.entries(meta.parts)) T[name] = new kind[type](bin, at, shape.reduce((a, b) => a * b, 1));
  const scene = new THREE.Scene(), many = meta.objs.length, place = new Map(meta.moving.map((j, i) => [j, i])), things = [];
  scene.matrixWorldAutoUpdate = false;
  const still = (o) => { o.matrixAutoUpdate = o.matrixWorldAutoUpdate = false; return o; };
  const put = (M, a, at) => M.set(a[at], a[at + 1], a[at + 2], a[at + 3], a[at + 4], a[at + 5], a[at + 6], a[at + 7], a[at + 8], a[at + 9], a[at + 10], a[at + 11], 0, 0, 0, 1);

  // ---- how things look (simpler than the video: its light without shadows, no VHS)
  const images = meta.images.map((im, i) => {
    const t = new THREE.DataTexture(T[`img${i}`], im.w, im.h);
    t.wrapS = t.wrapT = THREE.RepeatWrapping;
    t.colorSpace = im.srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace;
    t.minFilter = t.magFilter = THREE.LinearFilter;
    t.needsUpdate = true;
    return t;
  });
  const disc = new THREE.DataTexture(new Uint8Array(64 * 64 * 4).map((_, i) => {        // blender_sets.contact_material: dark, fading out to the rim
    const x = ((i >> 2) % 64 - 31.5) / 32, y = ((i >> 8) - 31.5) / 32;
    return i % 4 === 3 ? 255 * 0.45 * Math.min(1, Math.max(0, 3 * (1 - Math.hypot(x, y)))) : 0;
  }), 64, 64);
  disc.needsUpdate = true;
  const haze = { value: new THREE.Color() };
  const looks = meta.looks.map((l) => {
    const map = l.disc ? disc : l.img === undefined ? null : images[l.img], col = new THREE.Color(...l.col);
    if (l.near && map) map.minFilter = map.magFilter = THREE.NearestFilter;
    const m = new (l.unlit ? THREE.MeshBasicMaterial : THREE.MeshLambertMaterial)({ color: col, map, vertexColors: l.paint !== undefined,
      side: l.cull ? THREE.FrontSide : THREE.DoubleSide, alphaTest: l.cut ? 0.5 : 0, transparent: !!l.disc || l.see !== undefined,
      opacity: l.see ?? 1, depthWrite: !l.disc && l.see === undefined });
    if (l.glow && !l.unlit) { m.emissive = col.clone().multiplyScalar(l.glow); m.emissiveMap = map; }
    m.onBeforeCompile = (sh) => {
      if (l.paint !== undefined) sh.fragmentShader = sh.fragmentShader.replace("#include <emissivemap_fragment>", "#include <emissivemap_fragment>\ntotalEmissiveRadiance *= vColor;");
      if (!l.fog) return;                    // blender_build.add_fog: by the distance to the lens, for each pixel (a ground is one big square)
      sh.uniforms.s3Fog = haze;
      sh.vertexShader = sh.vertexShader.replace("#include <common>", "#include <common>\nvarying vec3 s3At;").replace("#include <fog_vertex>", "#include <fog_vertex>\ns3At = mvPosition.xyz;");
      sh.fragmentShader = sh.fragmentShader.replace("#include <common>", "#include <common>\nvarying vec3 s3At;\nuniform vec3 s3Fog;")
        .replace("#include <opaque_fragment>", `#include <opaque_fragment>\ngl_FragColor.rgb = mix(gl_FragColor.rgb, s3Fog, clamp((length(s3At) - ${l.fog[0].toFixed(4)}) / ${Math.max(0.01, l.fog[1] - l.fog[0]).toFixed(4)}, 0., 1.));`);
    };
    m.customProgramCacheKey = () => `s3 ${l.paint !== undefined} ${l.fog}`;
    return m;
  });

  // ---- the shapes
  const rigs = [];
  for (let i = 0; T[`bones${i}`]; i++) {
    const n = meta.parts[`bones${i}`][1][1], bones = Array.from({ length: n }, () => still(new THREE.Bone())), sk = new THREE.Skeleton(bones, bones.map(() => new THREE.Matrix4()));
    sk.update = () => { if (sk.boneTexture) sk.boneTexture.needsUpdate = true; };       // (its matrices are written by show)
    rigs.push(sk);
  }
  for (const g of meta.shapes) {
    const j = g.o, geo = new THREE.BufferGeometry(), at = (name, size, C = THREE.BufferAttribute) => new C(T[name + j], size);
    geo.setAttribute("position", at("pos", 3));
    geo.setAttribute("normal", at("nor", 3));
    geo.setAttribute("uv", at("uv", 2));
    if (T[`col${j}`]) geo.setAttribute("color", at("col", 3));
    geo.setIndex(at("idx", 1));
    g.groups.forEach(([first, n], i) => geo.addGroup(first, n, i));
    if (g.keys?.length) { geo.morphAttributes.position = g.keys.map((b) => new THREE.BufferAttribute(T[`key${j}_${b}`], 3)); geo.morphTargetsRelative = true; }
    const mats = g.groups.map(([, , l]) => looks[l]);
    let o;
    if (g.rig !== undefined) {
      geo.setAttribute("skinIndex", at("who", 4));
      geo.setAttribute("skinWeight", at("how", 4));
      o = still(new THREE.SkinnedMesh(geo, mats));
      o.bindMode = "detached";
      o.bind(rigs[g.rig], new THREE.Matrix4());
    } else o = still(new THREE.Mesh(geo, mats));
    if (g.rig !== undefined || g.keys?.length) o.frustumCulled = false;                  // (they leave the box they were measured in)
    scene.add(o);
    things.push({ j, g, o });
  }

  // ---- its light: the sun, the light from everywhere, the lamps (watts as Blender counts them)
  const soft = still(new THREE.AmbientLight()), sky = new THREE.Color(), lamps = meta.lamps.map((l) => {
    const o = l.type === "SUN" ? new THREE.DirectionalLight() : l.type === "POINT" ? new THREE.PointLight(0, 1, 0, 2)
      : new THREE.SpotLight(0, 1, 0, l.type === "SPOT" ? l.cone / 2 : Math.PI / 2 - 0.01, l.type === "SPOT" ? l.soft : 1, 2);
    if (o.target) scene.add(still(o.target));
    scene.add(still(o));
    return { o, share: l.type === "SUN" ? 1 : l.type === "AREA" ? 1 / Math.PI : 1 / (4 * Math.PI) };
  });
  scene.add(soft);
  scene.background = sky;

  // ---- what was moved by hand, on top of it: everybody's own way first (byhand.js works with plain numbers)
  const who = meta.who || [], W = who.length, N = meta.frames, belongs = new Map(), shade = new Map(), facing = new Map((meta.facing || []).map((j, i) => [j, i]));
  who.forEach((x, i) => { for (const [j, hang] of Object.entries(x.objs)) belongs.set(+j, [i, hang]); for (const j of x.shade) shade.set(j, i); });
  const HANG = ["all", "legL", "kneeL", "footL", "legR", "kneeR", "footR", "armL", "armR"], row = (a, at, n) => Array.from(a.subarray(at, at + n));
  const P = who.map((x, i) => {
    const p = { n: N, fps: meta.fps, root: Array.from({ length: N }, (_, k) => row(T.roots, (k * W + i) * 4, 4)), legs: null, hold: [] }, all = x.legs < 0 ? 0 : meta.parts.legs[1][1];
    if (!all) return p;
    p.legs = Array.from({ length: N }, (_, k) => Array.from({ length: 8 }, (_, j) => { const q = row(T.legs, ((k * all + x.legs) * 8 + j) * 3, 3); return Number.isNaN(q[0]) ? null : q; }));
    const far = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]), L = p.legs[0];
    p.leg = L[1] ? far(L[0], L[1]) + far(L[1], L[2]) : far(L[0], L[2]);
    p.hold = Array.from({ length: N }, (_, k) => who.some((_, t) => T.inhand[k * W + t] === i + 1));
    return p;
  });
  const STAYS = { all: [1, 0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0] };
  let plans = [], always = [], own = [], inShot = false, lens = null, path = null, shown = null, rise = null, told = [], found = null;      // lens = the camera by hand, path = where it is at every frame, shown = what it hides
  const change = new THREE.Matrix4(), put2 = (X, a, at, M) => {        // a place with the change M on top
    put(X, a, at);
    return M ? X.premultiply(change.set(M[0], M[1], M[2], M[9], M[3], M[4], M[5], M[10], M[6], M[7], M[8], M[11], 0, 0, 0, 1)) : X;
  };
  // {by, turn, all ...} of who no. i at frame k (byhand.build does the same); null = as the studio made it
  const at = (i, k) => {
    const held = T.inhand[k * W + i];
    if (held) { const H = at(held - 1, k); return H && { by: H.by, turn: H.turn, all: H.all }; }
    if (!own[i]?.length && !always[i]) return null;
    if (who[i].kind === "person") return byhand.person(P[i], plans[i], k);
    const m = byhand.thing(own[i], k, N, meta.fps), by = always[i] ? byhand.add(m.by, always[i].by) : m.by, turn = m.turn + (always[i]?.turn || 0), r = P[i].root[k];
    return { by, turn, all: byhand.about(byhand.rotZ(turn), r, byhand.add(r, by)) };
  };
  // everybody a camera must not look under: [x, y, hem, seat, the hem's points], moved = with what was moved by hand
  const people = (k, now) => Array.from({ length: meta.parts.people[1][1] }, (_, j) => {
    const p = row(T.people, (k * meta.parts.people[1][1] + j) * 6, 6), m = meta.below && now[meta.below[j]];
    const hang = meta.hem_hang[j], most = meta.parts.hems[1][2], points = hang.map((_, h) => row(T.hems, ((k * meta.parts.people[1][1] + j) * most + h) * 6, 6));
    const rim = byhand.rimNow(m || STAYS, points, hang);
    return [...(m ? byhand.atPoint(m.all, p) : p).slice(0, 2), m ? Math.max(...rim.map((h) => h[2])) : p[2], m ? byhand.least(p[3], p[4] + m.by[2], p[5]) : p[3], ...(meta.stands_out[j] === null ? [] : [rim, meta.stands_out[j]])];
  });

  const near = T.walls ? byhand.nearIn(T.walls) : null, studio = (k) => { const c = T.cam.subarray(k * 32, k * 32 + 12); return [c[3], c[7], c[11]]; };
  const byCamera = new Map();                // what a camera by hand hides or shows by where it stands: thing -> which of meta.around, -1 = a ceiling lamp
  (meta.lamps_up || []).forEach((j) => byCamera.set(j, -1));
  (meta.around || []).forEach((a, i) => a.objs.forEach((j) => byCamera.set(j, i)));
  const hangs = new Set(meta.on_camera);
  const everyone = (k) => who.map((_, i) => at(i, k));
  // where the camera by hand is, worked out once for each change: [{pos, look, up, why}], null = the studio's own
  const goes = () => who.findIndex((x, i) => x.who === lens?.follow && P[i].root.every((r) => r[2] > -10));       // (who waits off stage is far below it)
  const lost = () => (!lens ? "" : !byhand.okCamera(lens) ? "broken" : lens.follow && goes() < 0 ? "gone" : "");      // why the studio's own camera films it after all
  const filmed = () => {
    if (!lens || path || lost()) return path;
    const all = Array.from({ length: N }, (_, k) => everyone(k)), i = goes();
    path = byhand.way(lens, N, i < 0 ? [] : all.map((now, k) => byhand.add(row(T.roots, (k * W + i) * 4, 3), now[i]?.by || [0, 0, 0])), Array.from({ length: N }, (_, k) => studio(k)),
      all.map((now, k) => people(k, now)), meta.room, near, told);
    if (found) for (const x of path) { x.pos = byhand.lifted(x.pos, x.look, null, found.up, found.aside)[0]; x.up += found.up; }
    // (blender_rooms.hide: nearer than what it looks at, at the start, in the middle or at the end = not there)
    const views = [0, (N - 1) >> 1, N - 1].map((k) => { const { pos, look } = path[k], d = byhand.add(look, pos, -1), far = Math.hypot(...d); return [pos, d.map((x) => x / far), far]; });
    shown = { lamps: !meta.cut && byhand.lampsSeen(path), around: (meta.around || []).map((a) => !views.some(([p, d, far]) => a.corners.some((c) => byhand.add(c, p, -1).reduce((s, x, n) => s + x * d[n], 0) < far))) };
    return path;
  };

  // the studio's own goes up when somebody was moved so near that it would look up a skirt: one height for the whole shot
  const risen = () => (rise ??= inShot ? byhand.lifts(Array.from({ length: N }, (_, k) => { const now = everyone(k); return byhand.raised(studio(k), people(k, now), null, (meta.below || []).map((i) => !!now[i])); }))[0] : 0);

  const camera = still(new THREE.PerspectiveCamera());
  const S = { meta, T, scene, camera, things, rigs, frames: meta.frames, fps: meta.fps, k: -1, who, P, at, now: [], up: 0,
    plan: (i) => plans[i] || [],
    // moves = this shot's, whole = the furniture moved in the whole video, camera = the shot's camera by hand
    setHand: (moves = [], whole = [], camera_ = null) => {
      lens = camera_;
      path = rise = null;
      found = meta.found && byhand.same(meta.found.for, { moves, whole, camera: camera_ }) ? meta.found : null;      // (what Blender's rays found for exactly these changes)
      own = who.map((x) => moves.filter((m) => m.who === x.who));
      always = who.map((x) => whole.find((m) => m.who === x.who));
      plans = who.map((x, i) => (x.kind === "person" ? byhand.plan(P[i], own[i]) : []));
      inShot = own.some((m) => m.length);
    },
    aim: (k) => new THREE.Vector3(...S.view(k).look),
    get way() { return filmed(); },
    get told() { filmed(); return told; },
    get lost() { return lost(); },
    get found() { return lost() ? null : found; },
    // where the camera stands at frame k and what it looks at (on the line through the middle, as far off as what it aims at)
    view: (k) => {
      const w = filmed()?.[k], c = T.cam.subarray(k * 32, k * 32 + 12), pos = studio(k), far = Math.hypot(...byhand.add(row(T.aim, k * 3, 3), pos, -1));
      return w ? { pos: w.pos, look: w.look } : { pos, look: byhand.add(pos, [c[2], c[6], c[10]], -far) };
    },
    // p out of bodies and off the walls: [p, what was in the way]
    clear: (p, k) => byhand.clear(p, people(k, S.now), meta.room, near),
    // the lowest a camera may be at p while looking around: seated and jumping people as in the video, a hem never from below
    floor: (p, k) => {
      let low = 0.1;
      for (const q of people(k, S.now)) {
        const d = Math.hypot(p.x - q[0], p.y - q[1]), [rim, out] = byhand.rimOf(q), above = S3_ABOVE * Math.max(0, 1 - d / S3_CLOSE);
        low = Math.max(low, d < 3.6 ? Math.abs(q[3]) : 0, ...rim.map((h) => h[2] + above - Math.max(0, Math.hypot(p.x - h[0], p.y - h[1]) - out) * byhand.hem.tilt));
      }
      return low;
    },
    show: (k) => {
      S.k = k;
      const now = S.now = everyone(k), c = T.cam.subarray(k * 32, k * 32 + 32), w = filmed()?.[k];
      const own_ = new THREE.Matrix4().set(...c.subarray(0, 16)), R = w && byhand.facing(w.pos, w.look);      // (the studio's own way doesn't swing along with who was moved)
      S.up = w ? w.up : risen() + (found?.up || 0);
      if (w) camera.matrixWorld.set(R[0], R[1], R[2], w.pos[0], R[3], R[4], R[5], w.pos[1], R[6], R[7], R[8], w.pos[2], 0, 0, 0, 1);
      else {
        const o = studio(k), up = [o[0], o[1], o[2] + risen()], [to, R] = byhand.lifted(up, S.view(k).look, o, found?.up || 0, found?.aside);
        camera.matrixWorld.copy(own_);
        if (S.up || found) { const M = byhand.about(R, o, to); camera.matrixWorld.premultiply(change.set(M[0], M[1], M[2], M[9], M[3], M[4], M[5], M[10], M[6], M[7], M[8], M[11], 0, 0, 0, 1)); }
      }
      const along = w || S.up || found ? camera.matrixWorld.clone().multiply(own_.clone().invert()) : null, eye = camera.matrixWorld.elements;
      for (const { j, g, o } of things) {
        const b = w ? byCamera.get(j) : undefined;
        o.visible = (b === undefined ? T.vis[k * many + j] : T.could[k * many + j] && (b < 0 ? shown.lamps : shown.around[b])) > 0;
        if (!o.visible) continue;
        if (g.rig === undefined) {
          const a = place.has(j) ? T.move : T.still, from = place.has(j) ? (k * place.size + place.get(j)) * 12 : j * 12, [i, hang] = belongs.get(j) || [], s = shade.get(j), m = now[i ?? s];
          if (along && hangs.has(j)) { put(o.matrixWorld, a, from); o.matrixWorld.premultiply(along); }
          else if (facing.has(j) && (m || w)) {           // it turns to the camera by itself, from where it is now
            const x = (k * facing.size + facing.get(j)) * 2, p = [T.facing[x], T.facing[x + 1], 0], q = m ? byhand.atPoint(m.all, p) : p, way = (v, e) => Math.atan2(e[1] - v[1], e[0] - v[0]);
            put2(o.matrixWorld, a, from, byhand.about(byhand.rotZ(way(q, [eye[12], eye[13]]) - way(p, [c[3], c[7]])), p, q));
          } else if (!m) put(o.matrixWorld, a, from);
          else if (s !== undefined) {                      // a soft shadow: on the floor under it, smaller the higher it is
            const p = [a[from + 3], a[from + 7], a[from + 11]], f = byhand.shadow(P[s].root[k][2], m.by[2]), R = byhand.rotZ(m.turn), q = byhand.atPoint(m.all, p);
            put2(o.matrixWorld, a, from, byhand.about([R[0] * f, R[1] * f, 0, R[3] * f, R[4] * f, 0, 0, 0, 1], p, [q[0], q[1], p[2]]));
          } else put2(o.matrixWorld, a, from, m[HANG[hang]] || m.all);
        }
        if (g.keys) { const n = meta.parts[`keys${g.keyed}`][1][1]; g.keys.forEach((b, i) => { o.morphTargetInfluences[i] = T[`keys${g.keyed}`][k * n + b]; }); }
      }
      const M = new THREE.Matrix4();
      rigs.forEach((sk, i) => {
        const n = sk.bones.length, m = now[who.findIndex((x) => x.rig === i)];
        for (let b = 0; b < n; b++) put2(M, T[`bones${i}`], (k * n + b) * 12, m && (m[HANG[T[`hang${i}`][b]]] || m.all)).toArray(sk.boneMatrices, b * 16);
      });
      const s = T.sky.subarray(k * 9, k * 9 + 9);
      soft.color.setRGB(s[0], s[1], s[2]).multiplyScalar(Math.PI);
      sky.setRGB(s[3], s[4], s[5]);
      haze.value.setRGB(s[6], s[7], s[8]);
      lamps.forEach(({ o, share }, i) => {
        const l = row(T.lamps, (k * lamps.length + i) * 9, 9), m = now[meta.lamp_of?.[i]];
        if (m) l.splice(0, 3, ...byhand.atPoint(m.all, l));
        o.matrixWorld.setPosition(l[0], l[1], l[2]);
        o.target?.matrixWorld.setPosition(l[0] - l[3], l[1] - l[4], l[2] - l[5]);
        o.color.setRGB(l[6], l[7], l[8]).multiplyScalar(share);
      });
      camera.matrixWorldInverse.copy(camera.matrixWorld).invert();
      camera.projectionMatrix.set(...c.subarray(16));
      camera.projectionMatrixInverse.copy(camera.projectionMatrix).invert();
    },
    dispose: () => { things.forEach(({ o }) => o.geometry.dispose()); looks.forEach((m) => m.dispose()); [...images, disc].forEach((t) => t.dispose()); rigs.forEach((sk) => sk.dispose()); },
  };
  return S;
}

const s3Three = () => (window.__THREE ? Promise.resolve(window.__THREE) : import("/static/three/three.module.js").then((t) => (window.__THREE = t)));

// o = { host (the editor's big place), id, shot (0-based), picture (css of the picture the timeline has, "" = none),
//       changed() -> was the video changed since (but by hand here)?, again() -> open it anew, closed(), undo(),
//       hand(), write(moves, whole, camera), next(), writeNext(shot, move), filmNext(shot, camera), lost(is), done() (shot3d_hand.js) }  ->  { close, check }
function openShot3d(o) {
  const who = Math.random().toString(36).slice(2), vt = o.host.closest(".vt"), box = document.createElement("div");
  let S = null, R = null, THREE = null, k = 0, playing = false, last = 0, over = false, key = "", around = null, size = [0, 0, 0], raf = 0, job = "", strip = 0, hand = null, said = 0;
  box.className = "s3";
  box.tabIndex = -1;
  box.setAttribute("role", "region");
  box.setAttribute("aria-label", `Shot ${o.shot + 1} in 3D`);
  box.innerHTML = `<div class="s3-top"><b>Shot ${o.shot + 1} in 3D</b><details class="s3-notes" hidden><summary>Good to know</summary><ul></ul></details><span class="vt-gap"></span>
      <button data-s3="undo" disabled title="Undo (Ctrl+Z)">↩ Undo</button><button data-s3="look" disabled title="Walk round in the shot">👀 Look around</button><button class="ghost" data-s3="close" title="Close (Escape)" aria-label="Close the 3D view">✕</button></div>
    <div class="s3-view"><div class="s3-pic" style="${esc(o.picture)}"></div><i class="s3-side"></i><i class="s3-side"></i>
      <div class="s3-tags"><button class="s3-turn" hidden title="Drag sideways to turn" aria-label="Turn: drag sideways">↻</button><button class="s3-lift" hidden title="Drag up or down to lift" aria-label="Lift: drag up or down">↕</button></div>
      <p class="s3-say" role="status"><span>Opening in 3D…</span></p></div>
    <div class="s3-hand"></div>
    <p class="s3-old warn-text" hidden>Changed since. <button data-s3="again">🔄 Open again</button></p>
    <div class="s3-bar"><button data-s3="play" disabled title="Play / pause (Space)" aria-label="Play">▶</button>
      <input type="range" min="0" max="0" value="0" disabled aria-label="Moment of the shot"><span class="s3-time mono"></span></div>
    <div class="s3-times"><div class="s3-strip" aria-label="Pictures of the shot"></div><div class="s3-span"></div></div>`;
  o.host.append(box);
  vt?.classList.add("s3-on");                // (the boxes beside it and the timeline make room)
  const roomy = () => { if (vt) vt.style.setProperty("--s3h", `${Math.max(380, innerHeight - o.host.getBoundingClientRect().top - scrollY - 14)}px`); };
  roomy();
  addEventListener("resize", roomy);
  const at = (sel) => $(sel, box), view = at(".s3-view"), say = (text, bad) => {
    const p = at(".s3-say");
    p.hidden = !text;
    p.classList.toggle("bad", !!bad);
    p.innerHTML = `<span>${esc(text)}</span>${bad ? `<span class="btns"><button data-s3="again">🔄 Open again</button>${job ? '<button class="linklike" data-s3="details">Details</button>' : ""}</span>` : ""}`;
  };

  const tell = (text, warn, ms = 4500) => {
    clearTimeout(said);
    say(text);
    at(".s3-say").classList.toggle("warn", !!warn);
    said = setTimeout(() => { if (!over && S) say(""); }, ms);
  };

  // ---- the picture
  const cam = () => S.look;
  const measure = () => {
    const w = view.clientWidth, h = view.clientHeight;
    if (!w || !h || (w === size[0] && h === size[1])) return;
    size = [w, h, Math.min(w, h * 9 / 16)];
    R.setPixelRatio(Math.min(2, devicePixelRatio));
    R.setSize(w, h);
    $$(".s3-side", box).forEach((x) => { x.style.width = `${(w - size[2]) / 2}px`; });
  };
  // the shot's own camera on a wider canvas: its 9:16 picture stays in the middle, what is beside it is seen too
  const through = (w, h, frame) => {
    const c = cam(), tall = Math.min(1, frame * 16 / 9 / h);
    c.matrixWorld.copy(S.camera.matrixWorld);
    c.projectionMatrix.makeScale(frame / w, tall, 1).multiply(S.camera.projectionMatrix);
  };
  // looking around: the same lens, so the bright middle is what the video would show from there
  const walking = () => {
    const a = around, eye = a.eye(), [p, why] = S.clear([eye.x, eye.y, Math.min(eye.z, 40)], k), low = S.floor({ x: p[0], y: p[1] }, k);
    a.held = why !== "" ? why : low > Math.max(0.11, p[2] + 0.02) ? "skirt" : "";
    p[2] = Math.max(low, p[2]);
    const R = byhand.facing(p, a.to.toArray());
    cam().matrixWorld.set(R[0], R[1], R[2], p[0], R[3], R[4], R[5], p[1], R[6], R[7], R[8], p[2], 0, 0, 0, 1);
  };
  const paint = () => {
    if (over || !S) return;
    measure();
    S.show(k);
    through(size[0], size[1], size[2]);
    if (around) walking();
    cam().matrixWorldInverse.copy(cam().matrixWorld).invert();
    cam().projectionMatrixInverse.copy(cam().projectionMatrix).invert();
    R.render(S.scene, cam());
    if (!strip) hand?.place();
    at("input").value = k;
    at(".s3-time").textContent = `${(k / S.fps).toFixed(1)} of ${(S.frames / S.fps).toFixed(1)} s`;
    const marks = $$(".s3-strip button", box), on = Math.round(k / Math.max(1, S.frames - 1) * (marks.length - 1));
    marks.forEach((b, i) => b.classList.toggle("on", i === on));
  };
  let wanted = false;
  const draw = () => { wanted = true; };
  const tick = (now) => {
    if (over) return;
    if (!box.isConnected) return close();
    raf = requestAnimationFrame(tick);
    if (!S) return;
    if (playing && now - last >= 1000 / S.fps - 2) {
      const n = last ? Math.min(5, Math.max(1, Math.round((now - last) * S.fps / 1000))) : 1;      // (a slow device leaves pictures out, it isn't slower)
      last = now;
      k = Math.min(S.frames - 1, k + n);
      if (k === S.frames - 1) play(false);
      wanted = true;
    }
    hand?.tick();
    if (strip && !playing && !hand?.busy) return thumb();
    if (wanted) { wanted = false; paint(); }
  };
  // the strip, one picture a tick: drawn by the same canvas, small
  const thumb = () => {
    const all = $$(".s3-strip canvas", box), i = all.length - strip, c = all[i], was = around, keepK = k;
    strip--;
    around = null;
    k = Math.round(i / Math.max(1, all.length - 1) * (S.frames - 1));
    paint();
    const d = R.getPixelRatio(), h = size[2] * 16 / 9;
    c.getContext("2d").drawImage(R.domElement, (size[0] - size[2]) / 2 * d, ((size[1] - h) / 2 + h * 0.14) * d, size[2] * d, size[2] * d, 0, 0, c.width, c.height);      // (a square: their heads)
    around = was;
    k = keepK;
    paint();
  };

  // ---- what you can do
  const play = (on) => {
    if (!S) return;
    if (on && k >= S.frames - 1) k = 0;
    playing = on;
    last = 0;
    const b = at('[data-s3="play"]');
    b.textContent = on ? "⏸" : "▶";
    b.setAttribute("aria-label", on ? "Pause" : "Play");
    draw();
    hand?.place();
  };
  const step = (n) => { if (!S) return; play(false); k = Math.max(0, Math.min(S.frames - 1, k + n)); draw(); };
  const look = (on) => {
    const b = at('[data-s3="look"]');
    b.textContent = on ? "🎥 Through the camera" : "👀 Look around";
    b.title = on ? "Back to what the video shows" : "Walk round in the shot";
    box.classList.toggle("around", on);
    if (!on) { around = null; hand?.unpick(); return draw(); }
    const p = new THREE.Vector3().setFromMatrixPosition(S.camera.matrixWorld), to = S.aim(k), d = p.clone().sub(to);
    around = { to, dist: Math.max(S3_NEAREST, d.length()), turn: Math.atan2(d.y, d.x), up: Math.asin(Math.max(-1, Math.min(1, d.z / (d.length() || 1)))),
      eye() { return new THREE.Vector3(Math.cos(this.up) * Math.cos(this.turn), Math.cos(this.up) * Math.sin(this.turn), Math.sin(this.up)).multiplyScalar(this.dist).add(this.to); } };
    hand.unpick();
    tell("Drag to walk round, scroll or pinch to come nearer. Tap somebody or something to move it.", false, 3500);
    draw();
  };
  const fingers = new Map();
  view.addEventListener("pointerdown", (e) => {
    if (!S || e.target.closest("[data-s3]")) return;
    const took = hand?.down(e);
    if (took || around) e.preventDefault();      // (else the page's text is picked out, and dragged instead)
    if (took) { try { view.setPointerCapture(e.pointerId); } catch { /* a pointer the page never saw */ } box.focus({ preventScroll: true }); return; }
    if (!around) return;
    fingers.set(e.pointerId, [e.clientX, e.clientY]);
    try { view.setPointerCapture(e.pointerId); } catch { /* a pointer the page never saw */ }
  });
  view.addEventListener("pointermove", (e) => {
    hand?.move(e);
    const was = fingers.get(e.pointerId);
    if (!was || !around) return;
    const other = [...fingers].find(([id]) => id !== e.pointerId)?.[1], now = [e.clientX, e.clientY], dx = now[0] - was[0], dy = now[1] - was[1];
    const slide = (x, y) => {                 // two fingers or the right button: the whole view along
      const m = around.dist / size[1], s = Math.sin(around.turn), c = Math.cos(around.turn), room = S.meta.room;
      around.to.add(new THREE.Vector3(s * x * m, -c * x * m, y * m));
      around.to.z = Math.max(0.2, Math.min(3, around.to.z));
      if (room) for (const [i, a] of [[0, "x"], [1, "y"]]) around.to[a] = Math.max(room[0][i], Math.min(room[1][i], around.to[a]));
    };
    if (other) {
      const before = Math.hypot(was[0] - other[0], was[1] - other[1]), after = Math.hypot(now[0] - other[0], now[1] - other[1]);
      if (before > 10 && after > 10) near(before / after);
      slide(dx / 2, dy / 2);
    } else if (e.buttons === 2) slide(dx, dy);
    else { around.turn -= dx * 0.007; around.up = Math.max(-0.5, Math.min(1.45, around.up + dy * 0.006)); }
    fingers.set(e.pointerId, now);
    draw();
    heldBack();
  });
  const near = (by) => { around.dist = Math.max(S3_NEAREST, Math.min(25, around.dist * by)); draw(); heldBack(); };
  let heldBy = "";
  const heldBack = () => {                    // why the view doesn't go on, said once
    const why = around?.held ?? "";
    if (why !== heldBy && why !== "") tell(hand.why(why), true);
    heldBy = why;
  };
  for (const n of ["pointerup", "pointercancel", "lostpointercapture"]) view.addEventListener(n, (e) => { fingers.delete(e.pointerId); hand?.up(e); });
  view.addEventListener("wheel", (e) => { if (!around) return; e.preventDefault(); near(Math.exp(e.deltaY * 0.001)); }, { passive: false });
  for (const n of ["contextmenu", "dragstart"]) view.addEventListener(n, (e) => e.preventDefault());
  at("input").oninput = (e) => { play(false); k = +e.target.value; draw(); };
  box.addEventListener("click", (e) => {
    const b = e.target.closest("[data-s3]"), pic = e.target.closest(".s3-strip button");
    if (pic) { play(false); k = +pic.dataset.k; return draw(); }
    const a = b?.dataset.s3;
    if (a === "close") close();
    if (a === "again") { close(); o.again(); }
    if (a === "play") play(!playing);
    if (a === "look") look(!around);
    if (a === "undo") o.undo();
    if (["own", "own-shot", "down", "next"].includes(a) || a?.startsWith("cam-")) { play(false); hand?.act(a, b); }
    if (a === "details") { e.stopPropagation(); showJob(job); }
  });
  box.addEventListener("change", (e) => { e.stopPropagation(); if (e.target.dataset.s3 === "way") { play(false); hand?.way(e.target.value); box.focus({ preventScroll: true }); } });
  box.addEventListener("focusin", (e) => { const t = e.target.closest?.(".s3-tag"); if (t && !hand?.busy) hand?.focus(+t.dataset.who); });
  // while it's open Space, Escape and the arrows are the 3D view's, not the timeline's (caught before it hears them)
  const keys = (e) => {
    if (over) return;
    if (!box.isConnected) return close();
    if (document.querySelector(".modal")) return;
    const el = e.target;
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "z" && box.contains(el)) { e.preventDefault(); e.stopImmediatePropagation(); return o.undo(); }      // (on the slider too)
    if (e.ctrlKey || e.altKey || e.metaKey || (el.tagName === "SELECT" && box.contains(el) && e.key !== "Escape")) return;
    const typing = /INPUT|SELECT|TEXTAREA/.test(el.tagName) && !box.contains(el);
    const mine = e.key === "Escape" ? () => hand?.escape() || close() : e.key === " " ? () => play(!playing) : e.key === "ArrowRight" ? () => step(1) : e.key === "ArrowLeft" ? () => step(-1) : /^Arrow(Up|Down)$/.test(e.key) && hand?.pick >= 0 ? () => {} : null;
    if (!mine || typing || el.closest?.(".top, .jobs, .vt-insp") || (e.key === " " && el.closest?.("button, summary, a"))) return;
    e.preventDefault();
    e.stopImmediatePropagation();
    if (el.type !== "range" && e.key.startsWith("Arrow") && hand?.key(e)) return;
    mine();
  };
  document.addEventListener("keydown", keys, true);
  const watch = new ResizeObserver(() => { if (S) { size = [0, 0, 0]; paint(); } });
  watch.observe(view);

  // ---- opening and closing
  const close = () => {
    if (over) return;
    over = true;
    cancelAnimationFrame(raf);
    clearTimeout(said);
    watch.disconnect();
    removeEventListener("resize", roomy);
    document.removeEventListener("keydown", keys, true);
    if (key && !S) api("POST", `/api/shot3d/${key}/close`, { who }).catch(() => {});       // (nobody waits: the building stops)
    S?.dispose();
    R?.dispose();
    R?.forceContextLoss();                    // (a browser keeps only so many of these)
    box.remove();
    vt?.classList.remove("s3-on");
    o.closed?.();
  };
  const check = () => {                       // the video changed (here, by an undo, by a save): is it still this shot, and as it was?
    if (over) return;
    at(".s3-old").hidden = !o.changed();
    if (hand && !hand.sync()) return close();
    at('[data-s3="undo"]').disabled = !S || !o.canUndo();
  };
  const thumbs = () => { if (S) strip = $$(".s3-strip canvas", box).length; };
  const show = async () => {
    const base = `/api/shot3d/${key}/`, get = async (f) => { const r = await fetch(base + f); if (!r.ok) throw new Error("The shot is gone. Open it again."); return r; };
    say("Opening in 3D…");
    const [three, meta, bin] = await Promise.all([s3Three(), get("shot.json").then((r) => r.json()), get("shot.bin").then((r) => r.arrayBuffer())]);
    if (over) return;
    if (Object.keys(meta.wrong || {}).length) {
      at(".s3-say").classList.add("bad");
      at(".s3-say").innerHTML = "<span>This shot can't be shown exactly yet, so it isn't shown in 3D. The video itself is fine.</span>";
      return;
    }
    THREE = three;
    try { R = new THREE.WebGLRenderer({ antialias: true }); } catch { throw new Error("This browser can't show 3D here. Try another browser, or this computer's graphics settings."); }
    S = shot3dScene(THREE, meta, bin);
    S.look = Object.assign(new THREE.PerspectiveCamera(), { matrixAutoUpdate: false, matrixWorldAutoUpdate: false });
    view.prepend(R.domElement);
    hand = shot3dHand(S, THREE, { box, view, cam, size: () => size, k: () => k, draw, tell, stop: () => play(false), playing: () => playing, alive: () => !over, changed: thumbs, o,
      around: () => around, look, near, seek: (to) => { k = Math.round(to * (S.frames - 1)); draw(); } });
    at("input").max = S.frames - 1;
    paint();
    at(".s3-pic").remove();
    say("");
    for (const x of $$("[disabled]", box)) x.disabled = false;
    hand.sync();
    const n = Math.min(S.frames, box.clientWidth < 420 ? 7 : 12);
    at(".s3-strip").innerHTML = Array.from({ length: n }, (_, i) => Math.round(i / Math.max(1, n - 1) * (S.frames - 1)))
      .map((f) => `<button data-k="${f}" aria-label="At ${(f / S.fps).toFixed(1)} seconds"><canvas width="96" height="96"></canvas></button>`).join("");
    strip = n;
    at(".s3-notes ul").innerHTML = (meta.notes || []).map((t) => `<li>${esc(t)}</li>`).join("");
    at(".s3-notes").hidden = false;
    check();
  };
  const open = async () => {
    const r = await api("POST", "/api/shot3d", { id: o.id, shot: o.shot, who });
    key = r.key;
    job = r.job || "";
    if (over) return api("POST", `/api/shot3d/${key}/close`, { who }).catch(() => {});
    for (let lost = 0; !r.ready && !over;) {
      await new Promise((done) => { setTimeout(done, 1000); });
      if (over) return;
      let j;
      try { j = await api("GET", `/api/shot3d/${key}?who=${who}`); lost = 0; } catch (e) { if (e.status || ++lost > 60) throw e; say("The studio doesn't answer. Trying again…"); continue; }
      job = j.job || job;
      if (j.error) throw new Error(j.error);
      if (j.ready) break;
      say(j.paused ? "Waiting while you play" : j.place ? `Waiting its turn${j.place > 1 ? `, ${j.place - 1} before it` : ""}…` : `Opening in 3D… ${j.stage || ""}`);
    }
    if (!over) await show();
  };
  box.focus({ preventScroll: true });
  raf = requestAnimationFrame(tick);
  open().catch((e) => { if (over) return; if (isBug(e)) reportError(e); say(e.message, true); });
  return { close, check, shot: o.shot, get scene() { return S; }, get around() { return around; }, get hand() { return hand; } };
}
