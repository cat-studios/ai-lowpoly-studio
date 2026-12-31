// The browser's half of shot_measure.py: opens each read-out with the page's own code (web/js/shot3d.js) and compares it with truth.json.
import { spawn } from "node:child_process";
import { mkdtempSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const [url, work, ...cases] = process.argv.slice(2), MOST = 2, nap = (ms) => new Promise((r) => { setTimeout(r, ms); });
const home = mkdtempSync(join(tmpdir(), "studio-3d-")), port = 9300 + Math.floor(Math.random() * 600);
const edge = spawn(process.env.EDGE || "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
  ["--headless=new", `--remote-debugging-port=${port}`, `--user-data-dir=${home}`, "--no-first-run", "--ignore-gpu-blocklist", "about:blank"], { stdio: "ignore" });
let tabs;
for (let i = 0; i < 100 && !tabs; i++) { await nap(300); tabs = await fetch(`http://127.0.0.1:${port}/json`).then((r) => r.json()).catch(() => 0); }
const ws = new WebSocket(tabs.find((t) => t.type === "page").webSocketDebuggerUrl);
await new Promise((r) => { ws.onopen = r; });
let n = 0;
const wait = {}, send = (method, params = {}) => new Promise((r) => { wait[++n] = r; ws.send(JSON.stringify({ id: n, method, params })); });
ws.onmessage = (m) => { const d = JSON.parse(m.data); if (d.id) wait[d.id](d); };
const ev = async (f, ...a) => {
  const r = await send("Runtime.evaluate", { expression: `(${f})(${a.map((x) => JSON.stringify(x)).join()})`, awaitPromise: true, returnByValue: true });
  if (r.result.exceptionDetails) throw new Error(r.result.exceptionDetails.exception?.description || "page error");
  return r.result.result.value;
};
await send("Page.enable");
await send("Page.navigate", { url });
for (let i = 0; i < 60 && !(await ev("() => typeof shot3dScene === 'function'").catch(() => 0)); i++) await nap(200);

// in the page: each point as the graphics card would place it, from the arrays three.js was given
const compare = async (at) => {
  const THREE = window.__THREE || (window.__THREE = await import("/static/three/three.module.js")), get = (f) => fetch(`/case/${at}/${f}`);
  const meta = await (await get("shot.json")).json(), truth = await (await get("truth.json")).json(), S = shot3dScene(THREE, meta, await (await get("shot.bin")).arrayBuffer());
  const by = new Map(S.things.map((t) => [t.j, t])), out = { points: 0, most: 0, over: 0, lost: 0, worst: "", mm: 0, things: new Set(), wrong: meta.wrong, frames: meta.frames }, v = new THREE.Vector3(), t = new THREE.Vector3(), M = new THREE.Matrix4();
  // truth names Blender's vertex; the nearest of ours is the same one (a vertex is several corners here, all in one place)
  for (const k of new Set(truth.map((p) => p.k))) {
    S.show(k);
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
      if (o.userData.i[p.i] === undefined) { let best = 1e9; for (let i = 0; i < pos.count; i++) { const d = place(i).distanceToSquared(w); if (d < best) { best = d; o.userData.i[p.i] = i; } } }
      const mine = place(o.userData.i[p.i]), mm = mine.distanceTo(w) * 1000, q = mine.clone().applyMatrix4(S.camera.matrixWorldInverse).applyMatrix4(S.camera.projectionMatrix);
      const px = Math.hypot((q.x + 1) * 540 - p.px[0], (1 - q.y) * 960 - p.px[1]);
      out.points++; out.things.add(p.o); out.mm = Math.max(out.mm, mm);
      if (px > 2) out.over++;
      if (px > out.most) { out.most = px; out.worst = `${meta.objs[p.o]} at frame ${k}`; }
    }
  }
  S.dispose();
  return { ...out, things: out.things.size };
};
const rows = [];
let bad = false;
try {
  for (const c of cases) {
    const [at, name] = c.split("="), r = await ev(compare.toString(), at);
    rows.push({ shot: name, points: r.points, things: r.things, "most px": +r.most.toFixed(3), "over 2 px": r.over, "not found": r.lost, mm: +r.mm.toFixed(2), worst: r.worst, "said not exact": Object.keys(r.wrong).join(", ") });
    bad ||= r.most > MOST || r.lost > 0 || r.points < 200;
  }
} catch (e) { console.log("FAILED", e.message); bad = true; }
console.table(rows);
writeFileSync(join(work, "result.json"), JSON.stringify(rows, null, 1));
await Promise.race([send("Browser.close"), nap(3000)]);
edge.kill();
for (let i = 0; i < 20; i++) { await nap(500); try { rmSync(home, { recursive: true, force: true }); break; } catch { /* Edge lets go of it a little later */ } }
process.exit(bad ? 1 : 0);
