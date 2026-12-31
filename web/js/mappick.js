// Sets page: the map spot picker (2026-12-03, the user: "manually set the point on the map where the video takes
// place ... some maps are big and I'd like to use multiple spots", "both [2D and 3D] but can swap between").
// A Source map (.bsp) drawn from above (floors, walls, one level at a time) or in 3D (three.js from unpkg, roof cut
// away); click to put a spot, drag its arrow (or ⟲ ⟳) to turn which way the camera looks. Each spot becomes its own
// set (pipeline/bsp_set.py --center "x,y,z,yaw" in Hammer units); spots of sets already made from the map show as
// grey pins. Data: GET /api/sets/mapview?file= (an upload) or /api/sets/<id>/mapview (pipeline/bsp_view.py).
// Loaded after app.js (uses $, esc, api, openModal, watchJob, toast, refreshMeta, pageSets, options).

const MP_CAM_BACK = 6.0;            // the wide camera stands 6 m behind her (blender_build CAMS)
const MP_CONE = 0.33;               // ~ half the 9:16 wide shot's width, radians
const MP_SPAN = 2.6;                // a level shows floors up to this far above it

// openMapRegion(data): data = an upload's {file, name} (POST /api/sets/from-map), {set} = move that set's spot,
// {from_set} = another spot (a new set) of the map that set came from
async function openMapRegion(data) {
  const q = data.file ? `/api/sets/mapview?file=${encodeURIComponent(data.file)}`
    : `/api/sets/${encodeURIComponent(data.set || data.from_set)}/mapview`;
  toast("Reading the map…");
  const d = await api("GET", q);
  const mode = data.set ? "move" : "add";
  const mapName = (d.source || data.name || "map").replace(/\.bsp$/i, "");
  const U = d.unit || 0.01905;
  const st = { d, mode, spots: [], active: -1, view: "2d", lvl: 0, light: "day", props: true,
    cam: { cx: 0, cy: 0, s: 10 }, three: null };
  const pins = (d.pins || []).filter((p) => !(mode === "move" && p.set === data.set));
  const mine = mode === "move" ? (d.pins || []).find((p) => p.set === data.set) : null;
  const nearestLevel = (z) => d.levels.reduce((best, L, i) => Math.abs(L - z) < Math.abs(d.levels[best] - z) ? i : best, 0);

  // ---------------------------------------------------------------- geometry helpers (map metres, z up)
  const inPoly = (x, y, pts) => {
    let inside = false;
    for (let i = 0, j = pts.length - 1; i < pts.length; j = i++) {
      const [xi, yi] = pts[i], [xj, yj] = pts[j];
      if ((yi > y) !== (yj > y) && x < (xj - xi) * (y - yi) / ((yj - yi) || 1e-12) + xi) inside = !inside;
    }
    return inside;
  };
  const level = () => d.levels[st.lvl] ?? 0;
  const floorAt = (x, y, L = level()) => {      // the highest floor under (x, y) on this level
    let best = null;
    for (const f of d.floors) if (f.z >= L - 0.6 && f.z <= L + MP_SPAN && (best === null || f.z > best) && inPoly(x, y, f.p)) best = f.z;
    return best;
  };
  const wallsAt = (z) => d.walls.filter((w) => w[4] < z + 1.8 && w[5] > z + 0.3);
  const freeDist = (x, y, z, deg, max = 20, walls = wallsAt(z)) => {   // how far a ray goes before a wall
    const a = deg * Math.PI / 180, dx = Math.cos(a), dy = Math.sin(a);
    let best = max;
    for (const [x1, y1, x2, y2] of walls) {
      const ex = x2 - x1, ey = y2 - y1, den = dx * ey - dy * ex;
      if (Math.abs(den) < 1e-9) continue;
      const t = ((x1 - x) * ey - (y1 - y) * ex) / den, u = ((x1 - x) * dy - (y1 - y) * dx) / den;
      if (t > 0.05 && u >= 0 && u <= 1 && t < best) best = t;
    }
    return best;
  };
  const fitRadius = (s) => {                      // the room round the spot: most directions' free distance
    const walls = wallsAt(s.z), ds = [];
    for (let k = 0; k < 24; k++) ds.push(freeDist(s.x, s.y, s.z, k * 15, 20, walls));
    ds.sort((a, b) => a - b);
    return Math.max(4, Math.min(20, Math.round(ds[Math.floor(ds.length * 0.75)] + 0.5)));
  };
  const camRoom = (s) => freeDist(s.x, s.y, s.z, s.yaw + 180, 12);
  const roomNote = (s) => {
    const b = camRoom(s);
    if (b >= MP_CAM_BACK) return `<span class="mp-ok">✓ room behind the camera for every shot</span>`;
    if (b >= 2.5) return `<span class="mp-warn">⚠ a wall ${b.toFixed(1)} m behind the camera: wide shots move in to it</span>`;
    return `<span class="mp-bad">✗ only ${b.toFixed(1)} m behind the camera: turn the spot or move it into the room</span>`;
  };
  const newSpot = (x, y, z, yaw) => {
    const s = { x, y, z, yaw: ((yaw % 360) + 360) % 360, radius: 8, height: 8, auto: true,
      name: `${titleCase(mapName.replace(/[_-]+/g, " "))} - spot ${st.spots.length + pins.length + 1}`.slice(0, 40) };
    s.radius = fitRadius(s);
    return s;
  };
  const centreOf = (s) => `${(s.x / U).toFixed(1)},${(s.y / U).toFixed(1)},${(s.z / U + 8).toFixed(1)},${s.yaw.toFixed(1)}`;

  // the first spot: the set's own (moving it), else the player start
  if (mine) {
    st.spots.push({ ...mine, height: 8, auto: false, name: mine.name || mapName });
  } else if (!pins.length) {                    // a new map: start at the player start (another spot: you click)
    const sp = d.spots.find((s) => s.spawn) || d.spots[0];
    if (sp) st.spots.push(newSpot(sp.origin[0], sp.origin[1], sp.z ?? sp.origin[2], sp.yaw || 90));
  }
  st.active = st.spots.length ? 0 : -1;
  if (st.spots[0] || pins[0]) st.lvl = nearestLevel((st.spots[0] || pins[0]).z);
  const [bx0, by0, , bx1, by1] = d.bounds;

  // ---------------------------------------------------------------- the dialog
  const body = `
    <p class="muted small" style="margin-top:0">${esc(mapName)}.bsp · ${d.info.faces} faces${d.mesh.dropped ? ` (3D view: the ${d.mesh.dropped} smallest left out)` : ""}.
      <b>Click</b> to put the spot where she stands, <b>drag its arrow</b> to turn the way the camera looks. The square around it becomes the set.
      ${mode === "add" ? "Several spots = several sets from this map (a script moves between them with <code>[@ name]</code>)." : ""}</p>
    <div class="mp-bar">
      <div class="seg" role="tablist"><button class="seg-btn on" data-mpview="2d">🗺 Map</button><button class="seg-btn" data-mpview="3d">🧊 3D</button></div>
      ${d.levels.length > 1 ? `<label class="mp-lvl">Floor <select id="mp-lvl">${d.levels.map((L, i) => `<option value="${i}" ${i === st.lvl ? "selected" : ""}>${i + 1} · ${L.toFixed(1)} m</option>`).join("")}</select></label>` : ""}
      <label class="check mp-3donly" hidden><input type="checkbox" id="mp-roof" checked> Cut the roof off</label>
      <button class="mp-3donly" id="mp-camview" hidden title="Look from where the wide shot's camera stands">🎥 Camera's view</button>
      <span class="muted small" id="mp-hint">Drag to move · wheel / pinch to zoom</span>
    </div>
    <div class="mp-stage"><canvas id="mp-2d"></canvas><div id="mp-3d" hidden></div></div>
    <div id="mp-spots"></div>
    <div class="row" style="align-items:end;margin-top:8px">
      ${mode === "add" ? `<button id="mp-add" title="Another spot - then click on the map">➕ Another spot</button>` : ""}
      <label>Time<select id="mp-light">${options(["day", "sunset", "night"], "day", { day: "☀️ Day", sunset: "🌇 Sunset", night: "🌙 Night" })}</select></label>
      <label class="check"><input type="checkbox" id="mp-props" checked> Static props packed in the map</label></div>`;
  const was = JSON.stringify(st.spots);
  openModal({
    changed: () => JSON.stringify(st.spots) !== was,
    title: mode === "move" ? `🗺 Move the spot of ${mine?.name || "this set"}` : `🗺 Spots on ${mapName}`, wide: true, body,
    buttons: [{ label: "Cancel" }, { label: mode === "move" ? "🗺 Cut it here" : "🗺 Make the sets", primary: true, onClick: (m) => make(m) }],
    onOpen: (m, close) => setup(m, close),
  });

  async function make(m) {
    if (!st.spots.length) { toast("Click on the map to put a spot first", true); return false; }
    const box = $("#mp-job") || document.createElement("div");
    let left = st.spots.length;
    for (const s of st.spots) {
      const bodyJ = { name: (s.name || mapName).trim().slice(0, 40), center: centreOf(s), radius: s.radius, height: s.height, turn: 0,
        light: $("#mp-light", m).value, props: $("#mp-props", m).checked,
        ...(data.file ? { file: data.file } : data.set ? { set: data.set } : { from_set: data.from_set }) };
      const job = await api("POST", "/api/sets/from-map-make", bodyJ);
      const one = document.createElement("div");
      box.appendChild(one);
      watchJob(job, one, (j) => {
        if (j.status !== "done") jobFailed(j, `“${bodyJ.name}” couldn't be made`);
        if (--left === 0) { toast("Map sets ready ✓"); refreshMeta().then(() => redrawOpen("sets")); }
      });
    }
    st.stop3d?.();
    toast(st.spots.length > 1 ? `Making ${st.spots.length} sets…` : "Making the set…");
  }

  // ---------------------------------------------------------------- wiring
  function setup(m, close) {
    const cv = $("#mp-2d", m), stage = $(".mp-stage", m);
    const ctx = cv.getContext("2d");
    const pal = d.palette;
    // fit the spot (or the whole map) in view
    const fitView = () => {
      const r = stage.getBoundingClientRect();
      cv.width = Math.round(r.width * devicePixelRatio);
      cv.height = Math.round(r.height * devicePixelRatio);
      const s0 = st.spots[st.active];
      const f0 = s0 || pins[0];                      // the spot, else a set already made here
      if (f0) { st.cam = { cx: f0.x, cy: f0.y, s: Math.min(cv.width, cv.height) / (f0.radius * 3.2) }; return; }
      st.cam = { cx: (bx0 + bx1) / 2, cy: (by0 + by1) / 2, s: Math.min(cv.width / ((bx1 - bx0) || 1), cv.height / ((by1 - by0) || 1)) * 0.9 };
    };
    const toScr = (x, y) => [(x - st.cam.cx) * st.cam.s + cv.width / 2, cv.height / 2 - (y - st.cam.cy) * st.cam.s];
    const toMap = (px, py) => [(px - cv.width / 2) / st.cam.s + st.cam.cx, st.cam.cy - (py - cv.height / 2) / st.cam.s];
    const evPt = (e) => { const r = cv.getBoundingClientRect(); return [(e.clientX - r.left) * devicePixelRatio, (e.clientY - r.top) * devicePixelRatio]; };
    const dirOf = (s) => [Math.cos(s.yaw * Math.PI / 180), Math.sin(s.yaw * Math.PI / 180)];
    const tipOf = (s) => { const [fx, fy] = dirOf(s); return [s.x + fx * Math.max(1.2, s.radius * 0.55), s.y + fy * Math.max(1.2, s.radius * 0.55)]; };

    function draw() {
      if (st.view !== "2d") return;
      const L = level(), W = cv.width, H = cv.height, k = devicePixelRatio;
      ctx.fillStyle = "#14141c"; ctx.fillRect(0, 0, W, H);
      // floors: lower levels faint, this level solid, higher ones hidden
      const fl = d.floors.filter((f) => f.z <= L + MP_SPAN).sort((a, b) => a.z - b.z);
      for (const f of fl) {
        ctx.globalAlpha = f.z < L - 0.6 ? 0.22 : 1;
        ctx.fillStyle = pal[f.c] || "#777";
        ctx.beginPath();
        f.p.forEach(([x, y], i) => { const [px, py] = toScr(x, y); i ? ctx.lineTo(px, py) : ctx.moveTo(px, py); });
        ctx.closePath(); ctx.fill();
      }
      ctx.globalAlpha = 1;
      ctx.strokeStyle = "#0a0a10"; ctx.lineWidth = Math.max(1.5, 2 * k);
      ctx.beginPath();
      for (const w of d.walls) {
        if (!(w[4] < L + 2.0 && w[5] > L + 0.2)) continue;
        const [ax, ay] = toScr(w[0], w[1]), [bx, by] = toScr(w[2], w[3]);
        ctx.moveTo(ax, ay); ctx.lineTo(bx, by);
      }
      ctx.stroke();
      // player starts and named places
      ctx.font = `${12 * k}px system-ui, sans-serif`;
      for (const s of d.spots) {
        if (Math.abs((s.z ?? s.origin[2]) - L) > MP_SPAN) continue;
        const [px, py] = toScr(s.origin[0], s.origin[1]);
        ctx.fillText(s.spawn ? "🧍" : "📍", px - 7 * k, py + 5 * k);
      }
      for (const p of pins) drawSpot(p, false, true);
      st.spots.forEach((s, i) => drawSpot(s, i === st.active, false));
    }
    function drawSpot(s, on, pin) {
      if (Math.abs(s.z - level()) > MP_SPAN) return;
      const k = devicePixelRatio, [fx, fy] = dirOf(s), rx = fy, ry = -fx, r = s.radius;
      const corner = (a, b) => toScr(s.x + fx * r * a + rx * r * b, s.y + fy * r * a + ry * r * b);
      ctx.lineWidth = (on ? 2.5 : 1.5) * k;
      ctx.strokeStyle = pin ? "rgba(200,200,210,.7)" : on ? "#ffd84a" : "#c9a7ff";
      ctx.fillStyle = pin ? "rgba(200,200,210,.08)" : on ? "rgba(255,216,74,.12)" : "rgba(201,167,255,.1)";
      ctx.beginPath();
      [[1, 1], [1, -1], [-1, -1], [-1, 1]].forEach(([a, b], i) => { const [px, py] = corner(a, b); i ? ctx.lineTo(px, py) : ctx.moveTo(px, py); });
      ctx.closePath(); ctx.fill(); ctx.stroke();
      const [cx, cy] = toScr(s.x, s.y);
      if (!pin) {                                   // the wide shot: camera behind her, looking her way
        const back = Math.min(MP_CAM_BACK, camRoom(s)), camx = s.x - fx * back, camy = s.y - fy * back;
        const reach = back + Math.min(14, r * 1.6);
        const side = (sgn) => toScr(camx + (fx * Math.cos(MP_CONE) - sgn * fy * Math.sin(MP_CONE)) * reach,
          camy + (fy * Math.cos(MP_CONE) + sgn * fx * Math.sin(MP_CONE)) * reach);
        const [qx, qy] = toScr(camx, camy), [lx, ly] = side(1), [gx, gy] = side(-1);
        ctx.fillStyle = camRoom(s) >= MP_CAM_BACK ? "rgba(120,220,160,.12)" : "rgba(255,110,110,.16)";
        ctx.beginPath(); ctx.moveTo(qx, qy); ctx.lineTo(lx, ly); ctx.lineTo(gx, gy); ctx.closePath(); ctx.fill();
        ctx.font = `${15 * k}px system-ui, sans-serif`;
        ctx.fillText("🎥", qx - 9 * k, qy + 6 * k);
        const [tx, ty] = toScr(...tipOf(s));            // the arrow: drag its head to turn
        ctx.strokeStyle = on ? "#ffd84a" : "#c9a7ff"; ctx.lineWidth = 3 * k;
        ctx.beginPath(); ctx.moveTo(cx, cy); ctx.lineTo(tx, ty); ctx.stroke();
        ctx.fillStyle = ctx.strokeStyle;
        ctx.beginPath(); ctx.arc(tx, ty, 7 * k, 0, Math.PI * 2); ctx.fill();
      }
      ctx.fillStyle = pin ? "#ccc" : on ? "#ffd84a" : "#c9a7ff";
      ctx.beginPath(); ctx.arc(cx, cy, (pin ? 4 : 6) * k, 0, Math.PI * 2); ctx.fill();
      ctx.font = `${11 * k}px system-ui, sans-serif`;
      ctx.fillText(s.name || "", cx + 9 * k, cy - 9 * k);
    }

    // ---- the spot list
    const list = () => {
      $("#mp-spots", m).innerHTML = st.spots.map((s, i) => `<div class="mp-spot ${i === st.active ? "on" : ""}" data-mpi="${i}">
        <input type="text" data-mpf="name" value="${esc(s.name || "")}" maxlength="40" title="The set's name">
        <label title="Metres each way from her spot">Size <input type="number" data-mpf="radius" value="${s.radius}" min="3" max="40" step="1"></label>
        <label title="Metres above the floor">Height <input type="number" data-mpf="height" value="${s.height}" min="3" max="40" step="1"></label>
        <button data-mpturn="-15" title="Turn left">⟲</button><button data-mpturn="15" title="Turn right">⟳</button>
        <button data-mpfit title="Size it to the room around the spot">📐 Fit</button>
        ${st.spots.length > 1 ? `<button data-mpdel title="Remove this spot">🗑</button>` : ""}
        <div class="small mp-note">${roomNote(s)}</div></div>`).join("")
        || `<p class="muted small">Click on the map to put a spot.</p>`;
      $$("[data-mpi]", m).forEach((row) => {
        const i = +row.dataset.mpi, s = st.spots[i];
        row.onpointerdown = () => { if (st.active !== i) { st.active = i; refresh(false); } };
        $$("[data-mpf]", row).forEach((inp) => inp.onchange = () => {
          const f = inp.dataset.mpf;
          s[f] = f === "name" ? inp.value : Math.max(3, Math.min(40, +inp.value || 8));
          if (f === "radius") s.auto = false;
          refresh(false);
        });
        $$("[data-mpturn]", row).forEach((b) => b.onclick = () => { s.yaw = (s.yaw + +b.dataset.mpturn + 360) % 360; refresh(); });
        $("[data-mpfit]", row).onclick = () => { s.radius = fitRadius(s); s.auto = true; refresh(); };
        const del = $("[data-mpdel]", row);
        if (del) del.onclick = () => { st.spots.splice(i, 1); st.active = Math.min(st.active, st.spots.length - 1); refresh(); };
      });
    };
    const refresh = (rows = true) => { if (rows) list(); else $$("[data-mpi]", m).forEach((r) => r.classList.toggle("on", +r.dataset.mpi === st.active)); draw(); sync3d(); };
    const place = (x, y, z) => {
      let s = st.spots[st.active];
      if (!s || st.adding) {
        s = newSpot(x, y, z, st.spots[st.active]?.yaw ?? 90);
        st.spots.push(s); st.active = st.spots.length - 1; st.adding = false;
      } else {
        Object.assign(s, { x, y, z });
        if (s.auto) s.radius = fitRadius(s);
      }
      refresh();
    };

    // ---- 2D: pan, zoom, pinch, click to place, drag the arrow to turn
    const ptrs = new Map();
    let drag = null;
    cv.onpointerdown = (e) => {
      cv.setPointerCapture(e.pointerId);
      ptrs.set(e.pointerId, evPt(e));
      if (ptrs.size === 2) { drag = { pinch: true, d0: dist2(), s0: st.cam.s }; return; }
      const [px, py] = evPt(e), k = devicePixelRatio;
      const hit = st.spots.findIndex((s) => { const [tx, ty] = toScr(...tipOf(s)); return Math.hypot(tx - px, ty - py) < 14 * k; });
      drag = hit >= 0 ? { turn: hit } : { pan: true, x: px, y: py, cx: st.cam.cx, cy: st.cam.cy, moved: 0 };
      if (hit >= 0) { st.active = hit; refresh(false); }
    };
    const dist2 = () => { const [a, b] = [...ptrs.values()]; return Math.hypot(a[0] - b[0], a[1] - b[1]); };
    cv.onpointermove = (e) => {
      if (!ptrs.has(e.pointerId)) return;
      ptrs.set(e.pointerId, evPt(e));
      if (!drag) return;
      if (drag.pinch && ptrs.size === 2) { st.cam.s = Math.max(1, Math.min(400, drag.s0 * dist2() / drag.d0)); draw(); return; }
      const [px, py] = evPt(e);
      if (drag.turn !== undefined) {
        const s = st.spots[drag.turn], [mx, my] = toMap(px, py);
        s.yaw = (Math.atan2(my - s.y, mx - s.x) * 180 / Math.PI + 360) % 360;
        draw(); $$(".mp-note", m)[drag.turn].innerHTML = roomNote(s);
      } else if (drag.pan) {
        drag.moved = Math.max(drag.moved, Math.hypot(px - drag.x, py - drag.y));
        st.cam.cx = drag.cx - (px - drag.x) / st.cam.s; st.cam.cy = drag.cy + (py - drag.y) / st.cam.s;
        draw();
      }
    };
    cv.onpointerup = (e) => {
      const was = drag;
      ptrs.delete(e.pointerId);
      if (ptrs.size) return;
      drag = null;
      if (was?.turn !== undefined) { refresh(); return; }
      if (was?.pan && was.moved < 6 * devicePixelRatio) {          // a click: put the spot there
        const [mx, my] = toMap(...evPt(e));
        const z = floorAt(mx, my);
        if (z === null) { toast("No floor there on this level - pick a spot on a floor", true); return; }
        place(mx, my, z);
      }
    };
    cv.onwheel = (e) => {
      e.preventDefault();
      const [px, py] = evPt(e), [mx, my] = toMap(px, py);
      st.cam.s = Math.max(1, Math.min(400, st.cam.s * Math.exp(-e.deltaY * 0.0015)));
      const [nx, ny] = toMap(px, py);
      st.cam.cx += mx - nx; st.cam.cy += my - ny;
      draw();
    };

    // ---- 3D (three.js, loaded the first time it's shown)
    async function show3d() {
      const host = $("#mp-3d", m);
      if (!st.three) {
        host.innerHTML = `<p class="muted small" style="padding:12px">Loading the 3D view…</p>`;
        let THREE;
        try { THREE = window.__THREE || (window.__THREE = await import("https://unpkg.com/three@0.160.0/build/three.module.js")); }
        catch (err) { host.innerHTML = `<p class="muted small" style="padding:12px">The 3D view needs the internet (three.js from unpkg.com): ${esc(err.message)}</p>`; return; }
        st.three = make3d(THREE, host);
      }
      st.three.start();
      sync3d();
    }
    function make3d(THREE, host) {
      host.innerHTML = "";
      const r = stage.getBoundingClientRect();
      const ren = new THREE.WebGLRenderer({ antialias: true });
      ren.setPixelRatio(devicePixelRatio);
      ren.setSize(r.width, r.height);
      ren.localClippingEnabled = true;
      host.appendChild(ren.domElement);
      const scene = new THREE.Scene();
      scene.background = new THREE.Color("#14141c");
      const cam = new THREE.PerspectiveCamera(55, r.width / r.height, 0.05, 2000);
      scene.add(new THREE.HemisphereLight("#ffffff", "#555566", 1.6));
      const sun = new THREE.DirectionalLight("#ffffff", 1.2); sun.position.set(0.4, 1, 0.3); scene.add(sun);
      // map metres (x, y, z up) -> three (x, z, -y)
      const t = d.mesh.tri, n = t.length / 3, pos = new Float32Array(t.length), col = new Float32Array(t.length);
      const pc = pal.map((h) => new THREE.Color(h));
      for (let v = 0; v < n; v++) {
        pos[v * 3] = t[v * 3] / 100; pos[v * 3 + 1] = t[v * 3 + 2] / 100; pos[v * 3 + 2] = -t[v * 3 + 1] / 100;
        const c = pc[d.mesh.col[Math.floor(v / 3)]] || pc[0];
        col[v * 3] = c.r; col[v * 3 + 1] = c.g; col[v * 3 + 2] = c.b;
      }
      const g = new THREE.BufferGeometry();
      g.setAttribute("position", new THREE.BufferAttribute(pos, 3));
      g.setAttribute("color", new THREE.BufferAttribute(col, 3));
      g.computeVertexNormals();
      const roof = new THREE.Plane(new THREE.Vector3(0, -1, 0), 0);
      const mat = new THREE.MeshLambertMaterial({ vertexColors: true, side: THREE.DoubleSide, clippingPlanes: [roof] });
      const mesh = new THREE.Mesh(g, mat);
      scene.add(mesh);
      const marks = new THREE.Group(); scene.add(marks);
      // orbit: target + distance + angles; drag = orbit, right / two-finger / shift drag = pan, wheel / pinch = zoom
      const o = { tx: 0, ty: 0, tz: 0, dist: 20, yaw: -0.6, pitch: 0.75, free: false };
      const apply = () => {
        if (o.free) return;
        o.pitch = Math.max(0.05, Math.min(1.5, o.pitch));
        cam.position.set(o.tx + o.dist * Math.cos(o.pitch) * Math.sin(o.yaw), o.ty + o.dist * Math.sin(o.pitch), o.tz + o.dist * Math.cos(o.pitch) * Math.cos(o.yaw));
        cam.lookAt(o.tx, o.ty, o.tz);
      };
      const focus = (s) => { o.tx = s.x; o.ty = s.z; o.tz = -s.y; o.dist = Math.max(8, s.radius * 2.6); o.free = false; apply(); };
      const ray = new THREE.Raycaster(), ndc = new THREE.Vector2();
      const ps = new Map();
      let dr = null;
      const el = ren.domElement;
      el.style.touchAction = "none";
      el.oncontextmenu = (e) => e.preventDefault();
      el.onpointerdown = (e) => {
        el.setPointerCapture(e.pointerId); ps.set(e.pointerId, [e.clientX, e.clientY]);
        dr = ps.size === 2 ? { pinch: Math.hypot(...[...ps.values()].reduce((a, b) => [a[0] - b[0], a[1] - b[1]])), d0: o.dist, moved: 99 }
          : { x: e.clientX, y: e.clientY, pan: e.button === 2 || e.shiftKey, moved: 0 };
      };
      el.onpointermove = (e) => {
        if (!ps.has(e.pointerId) || !dr) return;
        const [px, py] = ps.get(e.pointerId);
        ps.set(e.pointerId, [e.clientX, e.clientY]);
        if (ps.size === 2 && dr.pinch) {
          const dd = Math.hypot(...[...ps.values()].reduce((a, b) => [a[0] - b[0], a[1] - b[1]]));
          o.dist = Math.max(2, Math.min(800, dr.d0 * dr.pinch / dd)); o.free = false; apply(); return;
        }
        const dx = e.clientX - px, dy = e.clientY - py;
        dr.moved += Math.abs(dx) + Math.abs(dy);
        o.free = false;
        if (dr.pan) {
          const sp = o.dist * 0.0016;
          o.tx -= (Math.cos(o.yaw) * dx) * sp; o.tz += (Math.sin(o.yaw) * dx) * sp; o.ty += dy * sp;
        } else { o.yaw -= dx * 0.008; o.pitch += dy * 0.006; }
        apply();
      };
      el.onpointerup = (e) => {
        ps.delete(e.pointerId);
        const was = dr;
        if (ps.size) return;
        dr = null;
        if (!was || was.moved > 6) return;
        const b = el.getBoundingClientRect();
        ndc.set(((e.clientX - b.left) / b.width) * 2 - 1, -((e.clientY - b.top) / b.height) * 2 + 1);
        ray.setFromCamera(ndc, cam);
        const hit = ray.intersectObject(mesh, false).find((h) => !roofOn() || h.point.y <= roof.constant);
        if (!hit) return;
        const nrm = hit.face.normal.clone();
        if (Math.abs(nrm.y) < 0.6) { toast("That's a wall - click on a floor", true); return; }
        const x = hit.point.x, y = -hit.point.z, z = hit.point.y;
        st.lvl = nearestLevel(z);
        const sel = $("#mp-lvl", m); if (sel) sel.value = String(st.lvl);
        place(x, y, z);
      };
      el.onwheel = (e) => { e.preventDefault(); o.dist = Math.max(2, Math.min(800, o.dist * Math.exp(e.deltaY * 0.0012))); o.free = false; apply(); };
      const roofOn = () => $("#mp-roof", m)?.checked;
      let raf = 0, live = false;
      const loop = () => { if (!live) return; ren.render(scene, cam); raf = requestAnimationFrame(loop); };
      const s0 = st.spots[st.active];
      if (s0) focus(s0); else { o.tx = (bx0 + bx1) / 2; o.tz = -(by0 + by1) / 2; o.dist = Math.max(bx1 - bx0, by1 - by0); apply(); }
      return {
        start() {
          const rr = stage.getBoundingClientRect();
          ren.setSize(rr.width, rr.height); cam.aspect = rr.width / rr.height; cam.updateProjectionMatrix();
          if (!live) { live = true; loop(); }
        },
        stop() { live = false; cancelAnimationFrame(raf); },
        dispose() { this.stop(); g.dispose(); mat.dispose(); ren.dispose(); },
        focus,
        camView(s) {                                  // stand where the wide shot's camera stands
          const back = Math.min(MP_CAM_BACK, camRoom(s)), a = s.yaw * Math.PI / 180;
          o.free = true;
          cam.position.set(s.x - Math.cos(a) * back, s.z + 2.3, -(s.y - Math.sin(a) * back));
          cam.lookAt(s.x, s.z + 0.9, -s.y);
        },
        sync() {
          if (o.free && st.spots[st.active]) this.camView(st.spots[st.active]);   // the camera's view follows the spot
          roof.constant = level() + 3.2;
          mat.clippingPlanes = roofOn() ? [roof] : [];
          mat.needsUpdate = true;
          marks.clear();
          const all = [...pins.map((p) => [p, false, true]), ...st.spots.map((s, i) => [s, i === st.active, false])];
          for (const [s, on, pin] of all) {
            const c = pin ? "#bbbbcc" : on ? "#ffd84a" : "#c9a7ff";
            const box = new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.BoxGeometry(s.radius * 2, s.height || 8, s.radius * 2)),
              new THREE.LineBasicMaterial({ color: c }));
            box.position.set(s.x, s.z + (s.height || 8) / 2, -s.y);
            box.rotation.y = s.yaw * Math.PI / 180 - Math.PI / 2;
            marks.add(box);
            const her = new THREE.Mesh(new THREE.CylinderGeometry(0.25, 0.25, 1.6, 12), new THREE.MeshBasicMaterial({ color: c }));
            her.position.set(s.x, s.z + 0.8, -s.y); marks.add(her);
            if (!pin) {
              const a = s.yaw * Math.PI / 180;
              const arrow = new THREE.ArrowHelper(new THREE.Vector3(Math.cos(a), 0, -Math.sin(a)), new THREE.Vector3(s.x, s.z + 0.1, -s.y), Math.max(1.5, s.radius * 0.6), c, 0.6, 0.4);
              marks.add(arrow);
              const back = Math.min(MP_CAM_BACK, camRoom(s));
              const camM = new THREE.Mesh(new THREE.BoxGeometry(0.5, 0.35, 0.35), new THREE.MeshBasicMaterial({ color: camRoom(s) >= MP_CAM_BACK ? "#7be0a0" : "#ff7070" }));
              camM.position.set(s.x - Math.cos(a) * back, s.z + 2.3, -(s.y - Math.sin(a) * back)); marks.add(camM);
            }
          }
        },
      };
    }
    function sync3d() { if (st.three && st.view === "3d") st.three.sync(); }
    function stop3d() { if (st.three) st.three.dispose(); st.three = null; }
    st.stop3d = stop3d;

    // ---- the bar
    $$("[data-mpview]", m).forEach((b) => b.onclick = guard(async () => {
      st.view = b.dataset.mpview;
      $$("[data-mpview]", m).forEach((x) => x.classList.toggle("on", x === b));
      const three = st.view === "3d";
      cv.hidden = three; $("#mp-3d", m).hidden = !three;
      $$(".mp-3donly", m).forEach((x) => { x.hidden = !three; });
      $("#mp-hint", m).textContent = three ? "Drag to turn · right-drag / shift-drag to move · wheel / pinch to zoom · click a floor to put the spot"
        : "Drag to move · wheel / pinch to zoom";
      if (three) await show3d(); else { st.three?.stop(); fitCanvas(); draw(); }
    }));
    const sel = $("#mp-lvl", m);
    if (sel) sel.onchange = () => { st.lvl = +sel.value; draw(); sync3d(); };
    $("#mp-roof", m).onchange = () => sync3d();
    $("#mp-camview", m).onclick = () => { const s = st.spots[st.active]; if (s && st.three) st.three.camView(s); };
    const add = $("#mp-add", m);
    if (add) add.onclick = () => { st.adding = true; toast(st.view === "3d" ? "Click a floor in the 3D view" : "Click on the map for the new spot"); };
    const fitCanvas = () => { const r = stage.getBoundingClientRect(); cv.width = Math.round(r.width * devicePixelRatio); cv.height = Math.round(r.height * devicePixelRatio); };
    const ro = new ResizeObserver(() => { fitCanvas(); draw(); if (st.three && st.view === "3d") st.three.start(); });
    ro.observe(stage);
    // the dialog closing: stop the 3D loop and the observer
    const mo = new MutationObserver(() => { if (!document.body.contains(m)) { ro.disconnect(); stop3d(); mo.disconnect(); } });
    mo.observe(document.body, { childList: true });
    fitView();
    list();
    draw();
  }
}

// a map set's card: "➕ Another spot" (app.js pageSets wires data-mspot / data-mregion to openMapRegion)
