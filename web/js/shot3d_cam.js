// 🧊 The camera by hand in the 3D view (shot3d.js opens it): look around, then "Starts here" and "Ends here"; nearer, further; along with
// somebody who walks. byhand.js `way` is the sum and the limits, pipeline/byhand.py films the same.
// v = as in shot3d_hand.js, h = { camera() = the shot's own by hand or null, use(camera) shows it, keep(camera) keeps it (one Undo),
//     spot(i, k) -> {p} where somebody is, name(i), seen(i, k), people = the numbers of those who can walk }
const S3_WALKS = 0.5;                            // m: who goes further than this in a shot can be followed

function shot3dCam(S, v, h) {
  const { who, frames: N } = S, { add } = byhand, last = N - 1, far = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]);
  const flat = (i, k) => { const p = h.spot(i, k).p; return [p[0], p[1], 0]; };
  const tidy = (x) => x.map((n) => +n.toFixed(4)), shift = (e, p, s) => ({ pos: tidy(add(e.pos, p, s)), look: tidy(add(e.look, p, s)) });
  const walkers = () => h.people.filter((i) => who[i].known !== false && h.seen(i, 0) && h.seen(i, last) && [0.25, 0.5, 0.75, 1].some((u) => far(flat(i, Math.round(u * last)), flat(i, 0)) > S3_WALKS));
  // from and to as places in the room, and who it goes along with (-1 = nobody): its own, or the studio's way as two ends
  const own = () => (S.lost ? null : h.camera());       // the shot's own as long as it can be filmed
  const lost = () => { const id = h.camera()?.follow || "", it = who.find((x) => x.who === id)?.label || titleCase(id);
    return S.lost === "broken" ? "Your camera can't be read, so the studio's own films this shot" : `${it} isn't in this shot, so the studio's own camera films it, not yours`; };
  const ends = () => {
    const C = own();
    if (C) {
      const i = C.follow ? who.findIndex((x) => x.who === C.follow) : -1, put = (e, k) => (i < 0 ? e : shift(e, flat(i, k), 1));
      return { from: put(C.from, 0), to: put(C.to || C.from, last), still: !C.to, i, part: C.part };
    }
    const from = S.view(0), to = S.view(last), d = add(to.pos, from.pos, -1);
    const i = walkers().find((n) => { const w = add(flat(n, last), flat(n, 0), -1); return far(add(w, d, -1), [0, 0, 0]) < 0.35 * Math.hypot(...w); }) ?? -1;       // (the studio's goes along with them)
    return { from, to, still: i >= 0 || far(from.pos, to.pos) + far(from.look, to.look) < 0.02, i };
  };
  const made = ({ from, to, still, i, part }) => {
    const back = (e, k) => shift(e, i < 0 ? [0, 0, 0] : flat(i, k), -1);
    return { ...(part && !still && h.camera()?.up ? { up: h.camera().up, cut: true } : {}), from: back(from, 0), ...(still ? {} : { to: back(to, last) }), ...(i < 0 ? {} : { follow: who[i].who }), ...(part && !still ? { part } : {}) };
  };
  // one that was cut from a longer shot: this shot's own ends, before one of them is changed
  const whole = (e) => { if (!e.part || e.still) return e; const a = S.view(0), b = S.view(last); return { from: a, to: b, still: false, i: e.i }; };      // (from and to are those of the longer shot: nobody here knows where anybody was then)

  const why = (x) => (x === "wall" ? "The wall is there" : x === "skirt" ? "Not lower: the camera never looks up her skirt" : `${who[S.meta.below[x]]?.label || "Somebody"} is in the way`);
  const held = () => {                           // what a limit does to it, at any moment of the shot
    const k = S.way?.findIndex((x) => x.why !== "") ?? -1;
    return k < 0 ? "" : why(S.way[k].why) + (k ? ` at ${(k / S.fps).toFixed(1)} s` : "");
  };
  // through a wall of a game map or through somebody: the limits would throw it round them. -> what to say, "" = a calm way
  const leaps = () => {
    const P = S.way || [], k = P.findIndex((x, n) => n && far(x.pos, P[n - 1].pos) > far(x.want, P[n - 1].want) + 2 / S.fps), x = k < 0 ? "" : P[k].why !== "" ? P[k].why : P[k - 1].why;
    return k < 0 ? "" : x === "wall" ? "A wall is in between: the camera can't go through it" : `${who[S.meta.below[x]]?.label || "Somebody"} is in between: the camera would have to jump round them`;
  };
  const put = (e, said) => {
    if (S.meta.own_place === false) { v.tell("This place isn't made yet, so the camera can't be placed yet", true); return false; }
    const C = made(e);
    h.use(C);
    const no_ = leaps();
    if (no_) { h.use(h.camera()); v.draw(); v.tell(no_, true); return false; }
    const no = held();
    const up = S.told.map((x) => +x.toFixed(4));
    if (!C.part && Math.max(...up) > 0.001) C.up = up;      // (for when the shot is cut: then neither half knows the other's limits)
    h.keep(C);
    v.tell(no || said, !!no);
    return true;
  };
  const here = () => {                           // where you are while looking around
    const M = v.cam().matrixWorld.elements, pos = [M[12], M[13], M[14]], to = v.around().to.toArray();
    return { pos: tidy(pos), look: tidy(to) };
  };
  const nearer = (e, by) => { const d = far(e.pos, e.look), want = Math.max(S3_NEAREST, d * by); return { pos: tidy(add(e.look, add(e.pos, e.look, -1), want / d)), look: e.look }; };

  const H = {
    why,
    lost,
    leaps,
    html: () => {
      const C = own(), b = (a, label, title, more = "") => `<button data-s3="cam-${a}" title="${esc(title)}" ${more}>${esc(label)}</button>`;
      const steps = b("nearer", "Nearer", v.around() ? "Come nearer" : "The camera comes nearer in the whole shot") + b("further", "Further", v.around() ? "Go further away" : "The camera goes further away in the whole shot");
      if (v.around()) return `<span class="s3-cam"><b>Camera</b><span>Look around, then tap:</span>${b("from", "Starts here", "In this shot the camera starts where you are now")}${b("to", "Ends here", "In this shot the camera ends where you are now")}${steps}</span>`;
      return `<span class="s3-cam"><b>Camera</b>${S.lost ? `<span class="warn-text">${esc(lost())}</span>` : ""}${S.found ? `<span>In the video it stands ${[S.found.up ? `${Math.round(S.found.up * 100)} cm higher` : "", S.found.aside ? "a little to the side" : ""].filter(Boolean).join(" and ")} here, so nothing under a skirt shows. You see it that way.</span>` : ""}${steps}${walkers().slice(0, 3).map((i) => { const on = C?.follow === who[i].who; return b("follow", `${on ? "Following" : "Follow"} ${h.name(i)}`, on ? "Let the camera stay where it is" : `The camera goes along with ${h.name(i)}`, `data-i="${i}" aria-pressed="${on}"`); }).join("")}
        ${C && v.o.next().length ? b("next", "In the next shot too", "In the next shot the camera stays where it ends here") : ""}${C || S.lost ? b("own", S.lost ? "Take mine off" : "The studio's own", "Back to the studio's own camera in this shot") : ""}</span>`;
    },
    act: (a, b) => {
      const e = ends(), was = own();
      if (a === "cam-nearer" || a === "cam-further") {
        const by = a === "cam-nearer" ? 0.85 : 1 / 0.85;
        if (v.around()) return v.near(by);
        if (by < 1 && Math.min(far(e.from.pos, e.from.look), far(e.to.pos, e.to.look)) <= S3_NEAREST + 0.001) return v.tell("It doesn't go nearer", true);
        const next = { ...e, from: nearer(e.from, by), to: nearer(e.to, by) }, old = [S.view(0).pos, S.view(last).pos];
        h.use(made(next));                       // (held by a wall at both ends: nothing to keep; at one: it stays there, not behind it)
        if (!next.part) for (const [end, k] of [["from", 0], ["to", last]]) if (S.way[k].why === "wall") next[end] = { ...next[end], pos: tidy(S.way[k].pos) };
        const stuck = far(old[0], S.view(0).pos) + far(old[1], S.view(last).pos) < 0.02, no = held();
        h.use(h.camera());
        if (stuck) return v.tell(no || "It doesn't go further", true);
        return put(next, `The camera is ${by < 1 ? "nearer" : "further away"}`);
      }
      if (a === "cam-from") {
        const x = whole(e), to = was ? x.to : null;
        if (put({ ...x, from: here(), to: to || here(), still: !to || x.still }, x.still || !to ? "The camera stands here. Look around for its end and tap Ends here, or leave it still" : "The camera starts here")) v.seek(1);
      }
      if (a === "cam-to" && put({ ...whole(e), to: here(), still: false }, "The camera goes there by the end. Play shows its way")) { v.look(false); v.seek(0); }
      if (a === "cam-follow") {
        const i = +b.dataset.i, on = e.i !== i || !was;
        put(on ? { ...whole(e), i, still: e.still || !was } : { ...whole(e), i: -1 }, on ? `The camera goes along with ${h.name(i)}` : "The camera stays in its place");
      }
      if (a === "cam-own") { h.keep(null); v.tell("The studio's own camera again"); }
      if (a === "cam-next") {
        const end = S.view(last), shots = (S.meta.place?.shots || []), there = (n) => e.i >= 0 && shots[(S.meta.numbers || []).indexOf(n)]?.people[who[e.i].who];
        for (const n of v.o.next()) v.o.filmNext(n, { from: shift(end, there(n) ? flat(e.i, last) : [0, 0, 0], -1), ...(there(n) ? { follow: who[e.i].who } : {}) });
        v.o.done();
        v.tell("In the next shot the camera stays there too");
      }
    },
  };
  return H;
}
