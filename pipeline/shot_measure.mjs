// The browser's half of shot_measure.py: opens each read-out with the page's own code (web/js/shot3d.js) and compares it with truth.json.
import { writeFileSync } from "node:fs";
import { join } from "node:path";
import { open } from "./test_browser.mjs";

const [url, work, ...cases] = process.argv.slice(2), MOST = 2, nap = (ms) => new Promise((r) => { setTimeout(r, ms); });
const { send, close } = await open();
const ev = async (f, ...a) => {
  const r = await send("Runtime.evaluate", { expression: `(${f})(${a.map((x) => JSON.stringify(x)).join()})`, awaitPromise: true, returnByValue: true });
  if (r.error) throw new Error(r.error.message);
  if (r.result.exceptionDetails) throw new Error(r.result.exceptionDetails.exception?.description || "page error");
  return r.result.result.value;
};

// in the page: each point as the graphics card would place it, from the arrays three.js was given
const compare = async (at) => {
  const THREE = window.__THREE || (window.__THREE = await import("/static/three/three.module.js")), get = (f) => fetch(`/case/${at}/${f}`);
  const meta = await (await get("shot.json")).json(), hand = await get("hand.json").then((r) => (r.ok ? r.json() : null)), truth = await (await get(hand ? "truth_hand.json" : "truth.json")).json(), S = shot3dScene(THREE, meta, await (await get("shot.bin")).arrayBuffer());
  const by = new Map(S.things.map((t) => [t.j, t])), out = { points: 0, most: 0, over: 0, lost: 0, worst: "", mm: 0, other: new Set(), things: new Set(), wrong: meta.wrong, frames: meta.frames }, v = new THREE.Vector3(), t = new THREE.Vector3(), M = new THREE.Matrix4();
  if (hand) {                                                // (and how far Blender itself moved something: 0 would prove nothing)
    meta.found = hand.found; S.setHand(hand.moves, hand.whole, hand.camera); const was = new Map((await (await get("truth.json")).json()).map((p) => [`${p.k} ${meta.objs[p.o]} ${p.i}`, p.w])), far = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
    out.cm = hand.cam_cm || 0; for (const p of truth) { p.o = meta.objs.indexOf(p.name); out.cm = Math.max(out.cm, 100 * far(p.w, was.get(`${p.k} ${p.name} ${p.i}`) || p.w)); } }
  // truth names Blender's vertex; the nearest of ours is the same one (a vertex is several corners here, all in one place)
  for (const k of new Set(truth.map((p) => p.k))) {
    S.show(k);
    if (hand?.seen) {                                        // (what one of the two shows and the other doesn't; pictures on cue are placed by the render)
      const there = new Set(hand.seen[k]), here = new Set(S.things.filter((t) => t.o.visible).map((t) => meta.objs[t.j])), ours = new Set(S.things.map((t) => meta.objs[t.j]));
      for (const x of [...[...there].filter((y) => ours.has(y) && !here.has(y)), ...[...here].filter((y) => !there.has(y))]) if (!x.startsWith("visual_")) out.other.add(x);
    }
    for (const p of truth.filter((x) => x.k === k)) {
      const o = by.get(p.o)?.o, w = new THREE.Vector3(...p.w);
      if (!o || !o.visible) { out.lost++; continue; }
      const g = o.geometry, pos = g.attributes.position, sk = o.isSkinnedMesh && o.skeleton.boneMatrices;
      const place = (i) => {
        v.fromBufferAttribute(pos, i);
        (g.morphAttributes.position || []).forEach((a, x) => { if (o.morphTargetInfluences[x]) v.addScaledVector(t.fromBufferAttribute(a, i), o.morphTargetInfluences[x]); });
        if (!sk) return v.clone().applyMatrix4(o.matrixWorld);
        const r = new THREE.Vector3();
        for (let c = 0; c < 4; c++) { const x = g.attributes.skinWeight.getComponent(i, c); if (x) r.addScaledVector(t.copy(v).applyMatrix4(M.fromArray(sk, g.attributes.skinIndex.getComponent(i, c) * 16)), x); }
        return r;
      };
      o.userData.i ||= {};                                    // found at its first moment, then followed: a point that slides off shows
      // (two that lie in one place at first, on different bones: all of them are followed until they part)
      const all = (o.userData.i[p.i] || Array.from({ length: pos.count }, (_, i) => i)).map((i) => [place(i).distanceTo(w), i]), best = all.reduce((a, x) => (x[0] < a[0] ? x : a));
      o.userData.i[p.i] = all.filter(([d]) => d < best[0] + 1e-4).map(([, i]) => i);
      const mine = place(best[1]), mm = mine.distanceTo(w) * 1000, q = mine.clone().applyMatrix4(S.camera.matrixWorldInverse).applyMatrix4(S.camera.projectionMatrix);
      const px = Math.hypot((q.x + 1) * 540 - p.px[0], (1 - q.y) * 960 - p.px[1]);
      out.points++; out.things.add(p.o); out.mm = Math.max(out.mm, mm);
      if (px > 2) out.over++;
      if (px > out.most) { out.most = px; out.worst = `${meta.objs[p.o]} at frame ${k}`; }
    }
  }
  S.dispose();
  return { ...out, things: out.things.size, other: [...out.other] };
};
const rows = [];
let bad = false;
try {
  await send("Page.enable");
  await send("Page.navigate", { url });
  for (let i = 0; i < 60 && !(await ev("() => typeof shot3dScene === 'function'").catch(() => 0)); i++) await nap(200);
  for (const c of cases) {
    const [at, name] = c.split("="), r = await ev(compare.toString(), at);
    rows.push({ shot: name, ...(r.cm === undefined ? {} : { "moved cm": Math.round(r.cm) }), points: r.points, things: r.things, "most px": +r.most.toFixed(3), "over 2 px": r.over, "not found": r.lost, "only one shows": r.other.slice(0, 3).join(", "), mm: +r.mm.toFixed(2), worst: r.worst, "said not exact": Object.keys(r.wrong).join(", ") });
    bad ||= r.most > MOST || r.lost > 0 || r.other.length > 0 || r.points < 200 || r.cm < 5;
  }
} catch (e) { console.log("FAILED", e.message); bad = true; } finally { await close(); }
console.table(rows);
writeFileSync(join(work, "result.json"), JSON.stringify(rows, null, 1));
process.exit(bad ? 1 : 0);
