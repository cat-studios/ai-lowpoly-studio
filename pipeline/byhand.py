"""
Changes made by hand in the editor's 3D view (web/js/shot3d.js): where somebody or something goes instead.

In the episode, missing = untouched:
  a shot's  hand = {v, moves: [{who, part: "all", by: [x, y, z], turn, at, how, s?, cut?}], camera}     metres, radians
  camera = {from: {pos, look}, to?: {pos, look}, follow?, place?, part?}      instead of the studio's own way: from the shot's start to its end, no
            `to` = it stands still. follow = who it goes along with: x and y count from where they are then. place = the set it was put in.
            part = [0.4, 1]: the shot was cut from a longer one, this is its share of the way. up = what the limits asked of that whole way
            (way's `told`); it counts once the shot is cut (cut: true), so that both halves stand equally high
  the video's  hand = {v, places: {<set id>: [{who, by, turn}]}}        furniture moved in the whole video: once, here, in no shot
  the video's  set_variants = {<set id>: n}      which way round a ready place stood when something was first moved in it: a new title
                                                 would mirror it else (ready_sets.vary) and every change point the wrong way
who = "main", a co-star's id, a cast name, or "set:<kind>:<its number in the place>". at = the moment, a share of the shot.
how = "now" (this moment: BLINK seconds), "soft" (there and back, s seconds on both sides) or "on" (from here to the end; at 0 = the whole
shot). Several add up. Somebody who goes WALK metres or further in the middle of a shot walks there. cut = the shot was cut from a longer
one: the way there may begin before it or end after it.

The sum (above "in Blender") exists twice: here and in web/js/byhand.js. The browser shows it at once, Blender films it; tests/test_byhand.py
compares both with stored numbers, pipeline/shot_measure.py in pixels. Change both or neither.
blender_build calls build() and lamps() between two marks that run_episode.picture_key leaves out, so the videos without `hand` keep their key.
"""
import json
import math
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import blender_hems  # noqa: E402

TAGS = 6                   # what build() writes into a scene for the 3D view: a scene with another number is built again
RAMP, BLINK, SOFT = 0.3, 0.2, 0.6        # s: how long it takes to get there, how long "this moment" is, how far "softly" reaches
WALK, STEP, PACE, HURRY = 0.3, 0.5, 0.42, 0.24     # m: from here on they walk, one step; s: a step takes, and at the least
# a lens never looks more than 8 degrees up at any point of a hem. HEM_NEAR: how far (m) one stands out of whom it isn't known where it is (no
# sewn skirt). Both stand in blender_hems.py alone, for every camera: shot_read.py tells the page.
HEM_TILT, HEM_NEAR = blender_hems.TILT, blender_hems.NEAR
# m: blender_build's SEAT_CAM_Z / JUMP_CAM_Z, for cameras nearer than LOW_NEAR: a seated skirt is open to the front, and under one in the air a
# lens sees more than the angle to its hem says. AIR_LOW counts by the height of the hips: 2.0 x 1.1 = JUMP_CAM_Z's 2.2 m for the catgirl. Rays from
# the lens see shorts below 2.0 m (jumps) and above 2.3 m (falls), none between.
SEAT_LOW, AIR_LOW, LOW_NEAR = 1.15, 2.0, 3.6
WALL_OFF, BODY_OFF, FLOOR_OFF = 0.35, 0.35, 0.1     # m: a camera by hand keeps this far from a wall, from somebody's middle, from the floor
LAMPS_FAR, LAMPS_DOWN = 4.3, 0.5     # ceiling lamps are in the picture of a camera this far off (m) or looking down this steeply
MOST = 300                 # changes in one shot or place
FIXED = re.compile(r"^base_|window|door|curtain|wall|stairs|pillar|column|fence|ground|hill|water|cloud|building|liquid", re.I)


# ---------------------------------------------------------------------------- the sum (= web/js/byhand.js)
def rnd(x):
    return math.floor(x + 0.5)


def smooth(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def ease(u):
    """Setting off and stopping within a quarter of the way, even in between."""
    return u * u / 0.375 if u < 0.25 else 1 - (1 - u) * (1 - u) / 0.375 if u > 0.75 else (u - 0.125) / 0.75


def wrap(a):
    return a - 2 * math.pi * rnd(a / (2 * math.pi))


def rot_z(a):
    c, s = math.cos(a), math.sin(a)
    return [c, -s, 0.0, s, c, 0.0, 0.0, 0.0, 1.0]


def rot(R, v):
    return [R[0] * v[0] + R[1] * v[1] + R[2] * v[2], R[3] * v[0] + R[4] * v[1] + R[5] * v[2], R[6] * v[0] + R[7] * v[1] + R[8] * v[2]]


def times(A, B):
    return [A[i] * B[j] + A[i + 1] * B[j + 3] + A[i + 2] * B[j + 6] for i in (0, 3, 6) for j in (0, 1, 2)]


def add(a, b, k=1.0):
    return [a[0] + b[0] * k, a[1] + b[1] * k, a[2] + b[2] * k]


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def unit(a):
    d = math.sqrt(dot(a, a)) or 1.0
    return [a[0] / d, a[1] / d, a[2] / d]


def arc(a, b):
    """The smallest turn from direction a to b."""
    a, b = unit(a), unit(b)
    x, y, z = a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]
    k = 1 / max(1e-6, 1 + dot(a, b))
    return [1 - k * (y * y + z * z), k * x * y - z, k * x * z + y, k * x * y + z, 1 - k * (x * x + z * z), k * y * z - x,
            k * x * z - y, k * y * z + x, 1 - k * (x * x + y * y)]


def about(R, p, q):
    """[turn (9), shift (3)]: turned by R, point p comes to lie on q."""
    return [*R, *add(q, rot(R, p), -1.0)]


def after(M, N):
    """First N, then M."""
    return [*times(M, N), *add(rot(M, N[9:12]), M[9:12])]


def at_point(M, p):
    return add(rot(M, p), M[9:12])


def weight(m, k, n, fps):
    """How much of a change counts at frame k of a shot of n frames, when nobody walks."""
    a = rnd((m.get("at") or 0) * (n - 1))
    if m.get("how") == "now":
        long = max(1, rnd(BLINK * fps))
        a = a if m.get("cut") else max(0, min(a, n - long))
        return 1.0 if a <= k < a + long else 0.0
    if m.get("how") == "on":
        return 1.0 if k >= a else smooth(1 - (a - k) / max(1, rnd(RAMP * fps)))
    return smooth(1 - abs(k - a) / max(1, rnd((m.get("s") or SOFT) * fps)))


def standing(P, a, b):
    """On straight legs on the floor and not walking already, from frame a to b."""
    n, r0 = P["n"], P["root"][min(P["n"] - 1, max(0, a))]
    for k in range(max(0, a), min(n - 1, b) + 1):
        r, L = P["root"][k], P["legs"][k]
        if math.hypot(r[0] - r0[0], r[1] - r0[1]) > 0.1 or r[2] > 0.05:
            return False
        for i in (0, 3):
            if L[i][2] - L[i + 2][2] < 0.85 * P["leg"] or L[i + 2][2] - r[2] > 0.25 * P["leg"]:
                return False
    return True


def spans(m, P):
    """The walks of a change: [(first frame, last, 1 = there / -1 = back, steps)]; (.., 0) = they are there already (no time to walk).
    None = nobody walks: weight()."""
    d, n, fps = math.hypot(m["by"][0], m["by"][1]), P["n"], P["fps"]
    a = rnd((m.get("at") or 0) * (n - 1))
    if not P.get("legs") or d < WALK or m.get("how") == "now" or m.get("how") == "on" and a <= 0:
        return None
    steps = max(1, math.ceil(d / (STEP * P["leg"] / 0.8) - 1e-9))
    need, least = rnd(max(0.8, PACE * (steps + 1)) * fps), rnd(max(0.6, HURRY * (steps + 1)) * fps)
    if m.get("how") == "on":
        out = [(a - need, a, 1)]
    else:
        long = max(need, rnd((m.get("s") or SOFT) * fps))
        out = [(a - long, a, 1), (a + rnd(0.3 * fps), a + rnd(0.3 * fps) + long, -1)]
    done = []
    for k0, k1, way in out:
        if not m.get("cut"):
            k0, k1 = max(0, k0), min(n - 1, k1) if way < 0 else k1
        if k1 - k0 < least:
            done.append((k0, k1, way, 0))
        elif not standing(P, k0, k1):
            return None
        else:
            done.append((k0, k1, way, steps))
    return done


def plan(P, moves):
    return [(m, spans(m, P)) for m in moves]


def share(walks, k):
    """(how far along they are at frame k, the walk they are on or None)."""
    at = 0.0
    for k0, k1, way, steps in walks:
        if k <= k0 and (way < 0 or steps):
            return (1.0 if way < 0 else 0.0), None
        if not steps:                       # no time to walk: there from the start, or until the end
            at = 1.0
        elif k >= k1:
            at = 1.0 if way > 0 else 0.0
        elif k > k0:
            u = (k - k0) / (k1 - k0)
            return (ease(u) if way > 0 else 1 - ease(u)), (k0, k1, way, steps, u)
    return at, None


def thing(moves, k, n, fps):
    """(by, turn) of something without legs."""
    by, turn = [0.0, 0.0, 0.0], 0.0
    for m in moves:
        w = weight(m, k, n, fps)
        by, turn = add(by, m["by"], w), turn + (m.get("turn") or 0) * w
    return by, turn


def person(P, planned, k):
    """{by, turn, all: [turn, shift] for everything of theirs, and while they walk also legL, kneeL, footL, armL ...: what hangs on that joint}.
    P = {n, fps, leg: its length, root: [x, y, z, yaw] a frame, legs: [hip, knee or None, ankle of the left, of the right leg, both
    shoulders] a frame (None = no legs), hold: is something in the right hand}."""
    by, turn, walk = [0.0, 0.0, 0.0], 0.0, None
    for m, walks in planned:
        t = m.get("turn") or 0
        if walks is None:
            w = weight(m, k, P["n"], P["fps"])
            by, turn = add(by, m["by"], w), turn + t * w
            continue
        w, on = share(walks, k)
        if on:
            if walk:                        # (two walks at once: the later one has the legs)
                turn += (walk[0].get("turn") or 0) * walk[1]
            walk = (m, w, on)
        else:
            turn += t * w
        by = add(by, m["by"], w)
    root = P["root"][k][:3]
    if not walk:
        return {"by": by, "turn": turn, "all": about(rot_z(turn), root, add(root, by))}
    m, w, (k0, k1, way, steps, u) = walk
    d, yaw, was = math.hypot(m["by"][0], m["by"][1]), P["root"][k][3], P["root"][max(0, k0)][3]
    ahead, mine = math.atan2(m["by"][0] * way, -m["by"][1] * way), m.get("turn") or 0
    edge = min(RAMP * P["fps"], (k1 - k0) / 2)           # they face the way they go, and turn back as they arrive
    q = smooth(min(k - k0, k1 - k) / edge)
    first = wrap(ahead - was - turn - (0 if way > 0 else mine))
    own = (mine if way < 0 else 0) if u < 0.5 else (mine if way > 0 else 0)
    turn += own + q * (wrap(ahead - was - turn - own) + was - yaw)
    R, L = rot_z(turn), P["legs"][k]
    # the feet: one swings while the other stays where it was put; every landing is a step further, the last two side by side
    x = ease(u) * steps + 0.5
    j = min(steps, math.floor(x))
    f = smooth((x - 0.5) * 2 if j == 0 else (x - steps) * 2 if j == steps else x - j)
    lands = lambda i: min(1.0, max(0.0, (i + 1) / steps))        # noqa: E731
    low = 1 if first >= 0 else 0            # the foot on the side they turn to goes first: 1 = the left one on even steps
    goal, drop = [], 0.0
    for i in (0, 3):
        even = (i == 0) == bool(low)
        swings = (j % 2 == 0) == even
        g = (lands(j - 2) + (lands(j) - lands(j - 2)) * f) if swings else lands(j - 1)
        lift = 0.07 * P["leg"] / 0.8 * math.sin(math.pi * f) if swings else 0.0
        to = add(add(root, rot(R, add(L[i + 2], root, -1.0))), by)
        to = add(to, m["by"], (g if way > 0 else 1 - g) - w)
        to[2] += lift
        hip = add(add(root, rot(R, add(L[i], root, -1.0))), by)
        long = math.sqrt(dot(add(L[i + 2], L[i], -1.0), add(L[i + 2], L[i], -1.0)))
        if L[i + 1]:
            long = max(long, 0.995 * P["leg"])
        drop = max(drop, hip[2] - to[2] - math.sqrt(max(0.0, long * long - (to[0] - hip[0]) ** 2 - (to[1] - hip[1]) ** 2)))
        goal.append(to)
    by = [by[0], by[1], by[2] - drop]
    M = about(R, root, add(root, by))
    out = {"by": by, "turn": turn, "all": M}
    way_ahead = [math.sin(yaw + turn), -math.cos(yaw + turn), 0.0]
    for i, side, to in ((0, "L", goal[0]), (3, "R", goal[1])):
        hip, foot = at_point(M, L[i]), at_point(M, L[i + 2])
        if not L[i + 1]:                    # a leg without a knee
            out["leg" + side] = after(about(arc(add(foot, hip, -1.0), add(to, hip, -1.0)), hip, hip), M)
            continue
        knee = at_point(M, L[i + 1])
        a, b = (math.sqrt(dot(v, v)) for v in (add(knee, hip, -1.0), add(foot, knee, -1.0)))
        v = add(to, hip, -1.0)
        far = min(max(math.sqrt(dot(v, v)), abs(a - b) + 0.02), a + b - 1e-5)
        v = unit(v)
        swing = arc(add(foot, hip, -1.0), v)
        e = rot(swing, add(knee, hip, -1.0))
        out_ = add(add(e, v, -dot(e, v)), add(way_ahead, v, -dot(way_ahead, v)), 0.03)      # (a straight leg bends forward)
        along = (a * a - b * b + far * far) / (2 * far)
        e2 = add(add([0.0, 0.0, 0.0], v, along), unit(out_), math.sqrt(max(0.0, a * a - along * along)))
        up, lo = times(arc(e, e2), swing), rot(swing, add(foot, knee, -1.0))
        out["leg" + side] = after(about(up, hip, hip), M)
        out["knee" + side] = after(about(times(arc(lo, add(add([0.0, 0.0, 0.0], v, far), e2, -1.0)), swing), knee, add(hip, e2)), M)
        out["foot" + side] = after([1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0, *add(to, foot, -1.0)], M)
    c = -math.cos(math.pi * f) * (1 if (j % 2 == 0) == bool(low) else -1) * 0.25 * q      # the arms swing against the legs
    for i, side, a in ((6, "L", c), (7, "R", -c)):
        if L[i] and not (side == "R" and any(P["hold"][max(0, k0):k1 + 1])):
            s, co, h = math.sin(a), math.cos(a), yaw + turn
            A = times(rot_z(h), times([1.0, 0.0, 0.0, 0.0, co, -s, 0.0, s, co], rot_z(-h)))
            p = at_point(M, L[i])
            out["arm" + side] = after(about(A, p, p), M)
    return out


def shadow(z, up):
    """How much smaller the soft shadow gets, `up` metres higher than z (as blender_build.write_shadow)."""
    return (1 + 0.8 * max(0.0, z)) / (1 + 0.8 * max(0.0, z + up))


def rim_of(p):
    """(the points of the hem of p = [x, y, hem, seat] or [.., points, out], how much nearer than they are it may be)."""
    return (p[4], p[5]) if len(p) > 4 else ([p[:3]], HEM_NEAR)


def steep(at, p):
    """How steeply a lens at `at` looks up at somebody's hem, at its steepest: metres up a metre."""
    rim, out = rim_of(p)
    return max((h[2] - at[2]) / max(0.05, math.hypot(at[0] - h[0], at[1] - h[1]) - out) for h in rim)


def rim_now(S, points, hang):
    """Where the hem's points are with the change S (what person() says)."""
    return [[u * w + v * (1 - w) for u, v in zip(at_point(S.get(a) or S["all"], p[:3]), at_point(S.get(b) or S["all"], p[3:]))]
            for p, (a, b, w) in zip(points, hang)]


STILL = {"all": [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0]}        # (nobody moved)


def least(seat, feet, size):
    """How low a camera near somebody may be: `seat` while they sit, below 0 (raised) when their feet are off the ground, also lifted by hand."""
    return -AIR_LOW * size if feet > 0.3 * size else max(0.0, seat)


def raised(at, now, own=None, moved=None):
    """How much higher a camera at `at` has to be so that it looks up at nobody's hem by more than HEM_TILT, and isn't lower than somebody seated
    allows (or than the studio's own camera `own` is there, None = this is it) or somebody off the ground. now = everybody, as rim_of has
    them: below 0 their "seat" is how high it has to be while they are in the air. moved = who was moved: over the others the studio's own
    camera stays as it is in the air, None = everybody counts."""
    up = 0.0
    for j, p in enumerate(now):
        rim, out = rim_of(p)
        low = max(h[2] - max(0.05, math.hypot(at[0] - h[0], at[1] - h[1]) - out) * HEM_TILT for h in rim)
        if math.hypot(at[0] - p[0], at[1] - p[1]) < LOW_NEAR:
            low = max(low, min(p[3], (own or at)[2]) if p[3] >= 0 else -p[3] if moved is None or moved[j] else low)
        up = max(up, low - at[2])
    return up if up > 1e-6 else 0.0


def lifts(need, along=None):
    """How much higher a camera goes at every frame so that it is high enough at each, and stays calm: one height for the whole shot. Or, when it
    is on its way from one place to another (along = how far it is, 0 to 1), one for each end and evenly between, as low as that gets."""
    top = max(need, default=0.0)
    if top <= 0 or not along:
        return [top] * len(need)
    best = None
    for i in range(21):
        a = top * i / 20
        b = max([0.0] + [(x - a * (1 - u)) / u for x, u in zip(need, along) if u > 1e-6])
        if all(a >= x - 1e-9 for x, u in zip(need, along) if u <= 1e-6) and (best is None or a + b < best[0] - 1e-9):
            best = a + b, a, b
    return [best[1] + (best[2] - best[1]) * u for u in along]


# ---- the camera by hand
def between(a, b, u):
    """(pos, look) on the way from a to b: round what they look at when that's about the same spot, straight on when it isn't."""
    p, q = add(a["pos"], a["look"], -1.0), add(b["pos"], b["look"], -1.0)
    far, look = add(b["look"], a["look"], -1.0), add(a["look"], add(b["look"], a["look"], -1.0), u)
    line = add(a["pos"], add(b["pos"], a["pos"], -1.0), u)
    r0, r1 = math.hypot(p[0], p[1]), math.hypot(q[0], q[1])
    if min(r0, r1) < 0.05:
        return line, look
    w = smooth(1 - math.sqrt(dot(far, far)) / (0.5 * math.sqrt(min(dot(p, p), dot(q, q)))))
    a0 = math.atan2(p[1], p[0])
    ang, r = a0 + wrap(math.atan2(q[1], q[0]) - a0) * u, r0 + (r1 - r0) * u
    circle = add(look, [math.cos(ang) * r, math.sin(ang) * r, p[2] + (q[2] - p[2]) * u])
    return add(line, add(circle, line, -1.0), w), look


def on_triangle(p, t):
    """The point of the triangle t (9 numbers) nearest to p."""
    a, b, c = t[0:3], t[3:6], t[6:9]
    ab, ac, ap = add(b, a, -1.0), add(c, a, -1.0), add(p, a, -1.0)
    d1, d2 = dot(ab, ap), dot(ac, ap)
    if d1 <= 0 and d2 <= 0:
        return a
    bp = add(p, b, -1.0)
    d3, d4 = dot(ab, bp), dot(ac, bp)
    if d3 >= 0 and d4 <= d3:
        return b
    vc = d1 * d4 - d3 * d2
    if vc <= 0 and d1 >= 0 and d3 <= 0:
        return add(a, ab, d1 / (d1 - d3))
    cp = add(p, c, -1.0)
    d5, d6 = dot(ab, cp), dot(ac, cp)
    if d6 >= 0 and d5 <= d6:
        return c
    vb = d5 * d2 - d1 * d6
    if vb <= 0 and d2 >= 0 and d6 <= 0:
        return add(a, ac, d2 / (d2 - d6))
    va = d3 * d6 - d5 * d4
    if va <= 0 and d4 - d3 >= 0 and d5 - d6 >= 0:
        return add(b, add(c, b, -1.0), (d4 - d3) / (d4 - d3 + d5 - d6))
    k = 1 / (va + vb + vc)
    return add(add(a, ab, vb * k), ac, vc * k)


def nearest(p, tris):
    """Every triangle that is as near to p as the nearest one: [triangle]."""
    got = [(math.dist(p, on_triangle(p, t)), t) for t in tris]
    least = min((d for d, _ in got), default=0.0) + 1e-4
    return [t for d, t in got if d <= least]


def off_wall(p, tris):
    """p, WALL_OFF in front of the nearest wall of a game map (tris = what nearest() says). They only have the side that is seen: behind
    it is outside. At an edge the wall that faces p most decides."""
    best = None
    for t in tris:
        c = on_triangle(p, t)
        a, b = add(t[3:6], t[0:3], -1.0), add(t[6:9], t[0:3], -1.0)
        face = unit([a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]])
        side = dot(face, add(p, c, -1.0))
        if best is None or abs(side) > abs(best[2]) + 1e-5:
            best = c, face, side
    if best is None:
        return p
    c, face, side = best
    far = math.dist(p, c)
    if side > -1e-6 and far >= WALL_OFF:
        return p
    return add(c, unit(add(p, c, -1.0)) if side > 1e-6 else face, WALL_OFF)


def clear(p, people, room, near):
    """(p, why): out of somebody's body, off the walls and the floor. room = [lowest, highest corner] of its inside or None, near(p) = the
    triangles of a map's walls round p or None. why = "" | "wall" | the number of the one in the way."""
    why = ""
    for _ in range(3):
        was = p
        for j, x in enumerate(people):
            d = math.hypot(p[0] - x[0], p[1] - x[1])
            if d < BODY_OFF - 1e-6 and x[2] - 1 < p[2] < x[2] + 1.1:
                to = [(p[0] - x[0]) / d, (p[1] - x[1]) / d] if d > 1e-4 else [0.0, -1.0]
                p, why = [x[0] + to[0] * BODY_OFF, x[1] + to[1] * BODY_OFF, p[2]], j
        q = p
        if room:
            q = [min(room[1][i] - WALL_OFF, max(room[0][i] + WALL_OFF, p[i])) for i in (0, 1)] + [min(room[1][2] - WALL_OFF, p[2])]
        if near:
            q = off_wall(q, near(q))
        if math.dist(p, q) > 0.02:
            why = "wall"
        p = [q[0], q[1], max(FLOOR_OFF, q[2])]
        if math.dist(p, was) < 1e-6:
            break
    return p, why


def way(C, n, spots, own, now, room=None, near=None, told=None):
    """The camera by hand at every frame: [{pos, look, up: how much a hem lifts it, want: where it was put, why}]. spots = where the one it follows is ([x, y] a frame),
    own = where the studio's own camera is, now = everybody (as in raised). told = a list that gets [how much higher at the start, at the end, and how
    high at least all the way, because somebody near it is off the ground at some moment]."""
    a, b, part = C["from"], C.get("to") or C["from"], C.get("part") or [0.0, 1.0]
    out, need, high, on = [], [], 0.0, [smooth(part[0] + (part[1] - part[0]) * k / max(1, n - 1)) for k in range(n)]
    for k in range(n):
        pos, look = between(a, b, on[k])
        if C.get("follow"):
            pos, look = add(pos, [*spots[k][:2], 0.0]), add(look, [*spots[k][:2], 0.0])
        want = pos
        pos, why = clear(pos, now[k], room, near)
        out.append({"pos": pos, "look": look, "up": 0.0, "want": want, "why": why})
        need.append(raised(pos, now[k], own[k], [False] * len(now[k])))
        high = max([high] + [-p[3] for p in now[k] if p[3] < 0 and math.hypot(pos[0] - p[0], pos[1] - p[1]) < LOW_NEAR])
    ups = lifts(need, [(u - on[0]) / max(1e-9, on[-1] - on[0]) for u in on] if C.get("to") else None)
    if told is not None:
        told[:] = [ups[0], ups[-1], high]
    if C.get("cut") and C.get("up"):
        a, b, c = C["up"]
        ups, high = [max(up, a + (b - a) * u) for up, u in zip(ups, on)], max(high, c)
    ups = [max(up, high - x["pos"][2]) for up, x in zip(ups, out)]
    for k, (x, up) in enumerate(zip(out, ups)):
        if up > 0:
            p, _ = clear(add(x["pos"], [0.0, 0.0, up]), now[k], room, near)
            p = add(p, [0.0, 0.0, raised(p, now[k], own[k])])           # (the hem has the last word)
            x["up"], x["pos"] = p[2] - x["pos"][2], p
            if x["up"] > 0.02 and (need[k] > 0.02 or high > x["want"][2]):
                x["why"] = "skirt"
    return out


def facing(pos, look):
    """The camera's turn (9 numbers): it looks at `look`, the horizon level."""
    f = unit(add(look, pos, -1.0))
    r = unit([f[1], -f[0], 0.0]) if math.hypot(f[0], f[1]) > 1e-4 else [1.0, 0.0, 0.0]
    return [r[0], r[1] * f[2] - r[2] * f[1], -f[0], r[1], r[2] * f[0] - r[0] * f[2], -f[1], r[2], r[0] * f[1] - r[1] * f[0], -f[2]]


def lamps_seen(path):
    """Are the ceiling lamps in the picture? Only from far off or from above, else one dangles into it (blender_build.LAMP_CAMS)."""
    return all((d := math.dist(x["pos"], x["look"])) >= LAMPS_FAR or x["pos"][2] - x["look"][2] >= LAMPS_DOWN * d
               for x in (path[0], path[(len(path) - 1) // 2], path[-1]))


# ---------------------------------------------------------------------------- what stays true when the video changes
def moves_of(ep):
    """Is anything in this video changed by hand?"""
    return bool(held_in(ep, "places")) or any(held_in(s, "moves") or held_in(s, "camera") for s in ep.get("shots") or [])


def held_in(x, what):
    """What is in the field `hand` of a shot ("moves", "camera") or the video ("places"), whatever somebody wrote there."""
    hand = x.get("hand") if isinstance(x, dict) else None
    got, kind = hand.get(what) if isinstance(hand, dict) else None, list if what == "moves" else dict
    return got if isinstance(got, kind) else kind()


def without(ep):
    """The video as the studio made it, for the 3D view (the changes come on top there)."""
    return {**{k: v for k, v in ep.items() if k != "hand"}, "shots": [{k: v for k, v in s.items() if k != "hand"} for s in ep.get("shots") or []]}


def kind_of(kind):
    return str(kind).split("__")[0]


def name_of(kind):
    """"st_coffee_table__wood" -> "Coffee table"."""
    words = re.sub(r"^(st|imp|base|souv)_", "", kind_of(kind)).replace("_", " ").strip()
    return re.sub(r"\btv\b", "TV", re.sub(r"\s+\d+$", "", words).capitalize(), flags=re.I) or "Thing"


def sound(m, shot=True):
    """A change as it may be, None = it's none."""
    def num(x, most):
        if not math.isfinite(float(x)):
            raise ValueError(x)
        return max(-most, min(most, float(x)))
    try:
        by, turn = [num(x, 30) for x in m["by"]], num(m.get("turn") or 0, 50)
        if len(by) != 3 or not isinstance(m["who"], str):
            return None
        out = {"who": m["who"], **({"part": "all"} if shot else {}), "by": by, "turn": turn}
        if shot:
            if m.get("part", "all") != "all" or m.get("how") not in ("now", "soft", "on"):
                return None
            out |= {"at": num(m.get("at") or 0, 50), "how": m["how"]}
            if m.get("s"):
                out["s"] = max(0.05, num(m["s"], 20))
            if m.get("cut"):
                out["cut"] = True
        return out if any(abs(x) > 1e-4 for x in (*by, turn)) else None
    except (KeyError, TypeError, ValueError, OverflowError):
        return None


def sound_camera(C):
    """A camera by hand as it may be, None = it's none."""
    def view(x):
        out = {k: [max(-90.0, min(90.0, float(v))) for v in x[k]] for k in ("pos", "look")}
        if any(len(v) != 3 or not all(map(math.isfinite, x[k])) for k, v in out.items()) or math.dist(out["pos"], out["look"]) < 0.05:
            raise ValueError(x)
        return out
    try:
        out = {"from": view(C["from"]), **({"to": view(C["to"])} if C.get("to") else {})}
        out |= {k: C[k] for k in ("follow", "place") if isinstance(C.get(k), str) and C[k]}
        if C.get("part"):
            a, b = map(float, C["part"])
            if not 0 <= a < b <= 1:
                return None
            out["part"] = [a, b]
        if C.get("up"):
            a, b, c = map(float, C["up"])
            out["up"] = [max(0.0, min(5.0, v)) for v in (a, b, c)]
        if C.get("cut"):
            out["cut"] = True
        return out
    except (KeyError, TypeError, ValueError, OverflowError, AttributeError):
        return None


def known(ep, who):
    """Is this person or thing in the saved video? (A render brings on more: her cat, what flies, what a cutaway shows.)"""
    cast = ep.get("cast") or {}
    if who == "main" or who in cast or who in [c if isinstance(c, str) else (c or {}).get("id") for c in ep.get("co_stars") or []]:
        return True
    if who.endswith("_flying") and who[:-7] in cast:
        return True
    if who.startswith("pet_") and ep.get("pet") is not False and any((s.get("set") or ep.get("set")) == "home" for s in ep["shots"]):
        import pet
        import settings
        return who == pet.who_of(settings.load_settings())
    return False


def mend(ep, recipe=None):
    """Takes out the changes of people and things that aren't there any more -> what to tell, "" = nothing."""
    if "hand" not in ep and "set_variants" not in ep and not any("hand" in s for s in ep["shots"]):
        return ""
    if recipe is None:
        import contextlib
        import io

        import run_episode

        def recipe(sid):
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    return run_episode.place_recipe(ep, sid)
            except (SystemExit, Exception):        # not made yet
                return None
    props, gone, many = {}, {}, []

    def there(who, sid):
        if not who.startswith("set:"):
            return known(ep, who)
        if sid not in props:
            props[sid] = [kind_of(p.get("kind")) for p in (recipe(sid) or {}).get("props") or []]
        _, kind, no = (who.split(":") + ["", ""])[:3]
        return no.isascii() and no.isdigit() and len(no) < 6 and int(no) < len(props[sid]) and props[sid][int(no)] == kind

    def kept(moves, sid, shot):
        out = []
        if isinstance(moves, list) and len(moves) > MOST:
            many.append(f"Only the first {MOST} changes by hand in one {'shot' if shot else 'place'} can be kept: the others were removed.")
        for m in moves[:MOST] if isinstance(moves, list) else []:
            m = sound(m, shot) if isinstance(m, dict) else None
            if m and there(m["who"], sid):
                out.append(m)
            elif m:
                who = m["who"]
                gone[who] = f"The {name_of(who.split(':')[1]).lower()} isn't in this place" if who.startswith("set:") else f"{who[:1].upper()}{who[1:]} isn't in this video"
        return out
    top = ep.get("hand")
    if top is not None:
        used = {s.get("set") or ep.get("set", "cafe") for s in ep["shots"]}       # (a place it left keeps its furniture, for when it comes back)
        places = {sid: new for sid, moves in held_in(ep, "places").items() if (new := kept(moves, sid, False) if sid in used else moves)}
        if places:
            ep["hand"] = {"v": 1, "places": places}
        else:
            del ep["hand"]
    for s in ep["shots"]:
        if "hand" in s:
            sid = s.get("set") or ep.get("set", "cafe")
            moves, C = kept(held_in(s, "moves"), sid, True), sound_camera(held_in(s, "camera"))
            if C and C.get("place", sid) != sid:
                many.append("The shot is in another place now: its camera by hand was removed.")
                C = None
            elif not C and held_in(s, "camera"):
                many.append("A camera by hand couldn't be read: it was removed.")
            elif C and "follow" in C and not known(ep, C["follow"]):
                gone[C["follow"]] = f"{C['follow'][:1].upper()}{C['follow'][1:]} isn't in this video"
                C = None
            if moves or C:
                s["hand"] = {"v": 1, **({"moves": moves} if moves else {}), **({"camera": C} if C else {})}
            else:
                del s["hand"]
    if "set_variants" in ep:                # (a place stands as it did only while something in it is moved)
        pins, moved = ep["set_variants"], {*held_in(ep, "places"), *(s.get("set") or ep.get("set", "cafe") for s in ep["shots"] if "hand" in s)}
        ep["set_variants"] = {sid: n for sid, n in pins.items() if sid in moved} if isinstance(pins, dict) else {}
        if not ep["set_variants"]:
            del ep["set_variants"]
    return " ".join([*(f"{said}: its change by hand was removed." for said in dict.fromkeys(gone.values())), *dict.fromkeys(many)])


# ---------------------------------------------------------------------------- in Blender
class Hem(blender_hems.Edge):
    """Somebody's sewn hem (blender_hems: all its points, from the bones), each in two parts: what hangs on one joint and what hangs on another, so
    that a step or a pose moves it as the cloth would."""

    def __init__(self, arm, hips):
        super().__init__(arm, hips)
        self.arm, self.J, self.hang = arm, None, None

    def on(self, J):
        """What the two parts of each point hang on, and how much the first one counts: [[joint, joint, share]]."""
        import numpy as np
        if self.J != J:
            of = [hangs_on(self.arm.pose.bones[n], J) for n in self.bones]
            names = sorted(set(of))
            each = np.array([self.share[:, [k for k, j in enumerate(of) if j == name]].sum(axis=1) for name in names]).T
            order = np.argsort(-each, axis=1)
            second = [names[o[1]] if len(names) > 1 and each[k, o[1]] > 1e-6 else None for k, o in enumerate(order)]
            b = np.array([[j == two for j in of] for two in second]) * self.share
            self.J, self.parts, rest = J, (self.share - b, b), 1 - b.sum(axis=1)
            self.hang = [[names[o[0]], two or names[o[0]], float(w)] for o, two, w in zip(order, second, rest)]
        return self.hang

    def points(self, J):
        """[x, y, z, x, y, z] of the two parts of every point in this frame."""
        import bpy
        import numpy as np
        self.on(J)
        arm = self.arm.evaluated_get(bpy.context.evaluated_depsgraph_get())
        moved = np.array(arm.matrix_world) @ np.array([arm.pose.bones[n].matrix for n in self.bones]) @ self.rest
        a, b = (np.einsum("pb,bij,pj->pi", part, moved, self.co)[:, :3] / np.maximum(part.sum(axis=1), 1e-9)[:, None] for part in self.parts)
        alone = self.parts[1].sum(axis=1) < 1e-6
        b[alone] = a[alone]
        return np.hstack([a, b]).tolist()


def people_below(rigs):
    """Skeletons with a skirt or thighs a camera could look under: [(rig, hips, their Hem or None, thighs, feet, size)]."""
    out = []
    for r in rigs:
        names = r.data.bones.keys()
        hips = next((n for n in names if n.endswith("_C_Hips")), None)
        thigh = [n for n in names if re.search(r"_[LR]_UpperLeg$", n)]
        if hips and len(thigh) == 2:
            hem = Hem(r, hips)
            out.append((r, hips, hem if hem.bones else None, thigh, [n for n in names if re.search(r"_[LR]_Foot$", n)], r.data.bones[hips].head_local.z / 0.915))
    return out


class Plain:
    """Somebody without a VRoid skeleton (a drawn body, an imported person): a hem is taken to be halfway down the thigh."""

    def __init__(self, root, joints, tall):
        self.root, self.J, self.tall = root, joints, tall
        self.arm = next((o for o in root.children_recursive if o.type == "ARMATURE" and joints.get("legL") in o.pose.bones), None)
        self.hang = [["all", "leg" + s, 0.5] for s in "LR"] if joints else [["all", "all", 1.0]]
        self.out = 0.32 if joints and not self.arm else None      # (a drawn skirt is a cone, as in blender_hems)

    def points(self):
        if not self.J:                          # (moves as a whole)
            p = list(self.root.matrix_world.translation)
            return [[p[0], p[1], p[2] + 0.55 * blender_hems.LOWER * self.tall] * 2]
        import bpy
        L = legs_now(self.arm, self.J, bpy.data.objects)
        return [L[i] + (L[i + 1] or [a + 0.88 * (b - a) for a, b in zip(L[i], L[i + 2])]) for i in (0, 3)]      # (a drawn skirt ends 24 cm below the hips)

    def feet(self):
        if not self.J:
            return self.root.matrix_world.translation.z, self.tall / 1.55
        import bpy
        L = legs_now(self.arm, self.J, bpy.data.objects)
        return min(L[2][2], L[5][2]), leg_long(L[:3]) / 0.8

    def below(self):
        ps = self.points()
        hip, knee = ([sum(p[i + n] for p in ps) / len(ps) for i in range(3)] for n in (0, 3))
        low, (feet, size) = max((p[2] + p[5]) / 2 for p in ps), self.feet()
        seated = self.J and min(unit(add(p[:3], p[3:], -1.0))[2] for p in ps) < 0.6
        return [hip[0], hip[1], low, least(SEAT_LOW * size if seated else 0.0, feet, size), *([[[(a + b) / 2 for a, b in zip(p[:3], p[3:])] for p in ps], self.out] if self.out else [])]


def plain_people(objects, have):
    """Plain for everybody tag() named a person who is in none of `have` (what people_below said): [Plain]."""
    got = {o for r, *_ in have for o in _up(r)}
    return [Plain(o, x["joints"], x.get("tall") or 1.6) for o in objects if o.get("hand") and o not in got and (x := json.loads(o["hand"]))["kind"] == "person"]


def _up(o):
    while o:
        yield o
        o = o.parent


def hangs_on(bone, J):
    """Which joint a bone hangs on ("legL" ...), "all" = the body."""
    names = {b: j for j, b in J.items()}
    while bone:
        if bone.name in names:
            return names[bone.name]
        bone = bone.parent
    return "all"


def hem_hang(someone, J):
    """For each of hem_points: what its two parts hang on and how much the first counts (some of a hem hangs on the thighs: a step lifts it)."""
    if isinstance(someone, Plain):
        return someone.hang
    r, hips, hem, thigh, *_ = someone
    return hem.on(J) if hem else [[hangs_on(r.pose.bones[hips], J), hangs_on(r.pose.bones[n], J), 0.5] for n in thigh]


def hem_points(someone, J):
    """Where the hem is, in two parts (hem_hang): [[x, y, z, x, y, z]]. Without a skirt: hips and knee, where the
    shortest ones end."""
    from mathutils import Vector
    if isinstance(someone, Plain):
        return someone.points()
    r, hips, hem, thigh, *_ = someone
    at = lambda n, y=0.0: list(r.matrix_world @ (r.pose.bones[n].matrix @ Vector((0, y, 0))))        # noqa: E731
    if hem:
        return hem.points(J)
    return [at(hips) + at(n, r.pose.bones[n].length) for n in thigh]


def feet_of(someone):
    """(how high their lower foot is, how big they are: 1 = a hip 0.915 m up)."""
    if isinstance(someone, Plain):
        return someone.feet()
    r, *_, feet, size = someone
    return min((float((r.matrix_world @ r.pose.bones[n].matrix).translation.z) for n in feet), default=0.0), float(size)


def below(someone, J):
    """Somebody as rim_of has them: [x, y, the hem's height, the lowest a camera near them may be at this frame (seated; below 0: off the ground, raised)] and, when it's known
    where the hem is, its points and how far it stands out of them."""
    from mathutils import Vector
    if isinstance(someone, Plain):
        return someone.below()
    r, hips, hem, thigh, _feet, size = someone
    where = lambda n: (r.matrix_world @ r.pose.bones[n].matrix).translation        # noqa: E731
    c = where(hips)
    knee = [(r.matrix_world @ r.pose.bones[n].matrix @ Vector((0, r.pose.bones[n].length, 0))) for n in thigh]
    rim = rim_now(STILL, hem_points(someone, J), hem_hang(someone, J))
    seated = min((c - k).normalized().z for k in knee) < 0.6
    return [c.x, c.y, max(p[2] for p in rim), least(SEAT_LOW * size if seated else 0.0, *feet_of(someone)), *([rim, 0.0] if hem else [])]


def joints_of(rig):
    """The joints a walk needs: {legL, kneeL, footL, ..., armR: name}, {} = none; "" in rig = they are objects, not bones."""
    pb = getattr(rig, "pb", None)
    if pb:
        out = {k + s: pb[k + s].name for s in "LR" for k in ("leg", "knee", "foot", "arm") if k + s in pb}
        for s in "LR":
            if "foot" + s not in out and f"J_Bip_{s}_Foot" in rig.arm.pose.bones:
                out["foot" + s] = f"J_Bip_{s}_Foot"
        return out if all(k + s in out for s in "LR" for k in ("leg", "knee", "foot")) else {}
    if getattr(rig, "legs", None):
        return {**{"leg" + s: o.name for s, o in zip("LR", rig.legs)}, **{"arm" + s: o.name for s, o in zip("LR", rig.arms)}}
    return {}


FOOT_DOWN = 0.54           # m below the hip of a drawn body's leg (blender_build.build_catgirl)


def legs_now(arm, J, objects):
    """[hip, knee, ankle left; right; both shoulders] in the world at this frame (Blender's own numbers)."""
    from mathutils import Vector
    if arm:
        where = lambda n: list((arm.matrix_world @ arm.pose.bones[n].matrix).translation)        # noqa: E731
        return [where(J[k + s]) for s in "LR" for k in ("leg", "knee", "foot")] + [where(J["arm" + s]) if "arm" + s in J else None for s in "LR"]
    leg = {s: objects[J["leg" + s]].matrix_world for s in "LR"}
    return [p for s in "LR" for p in (list(leg[s].translation), None, list(leg[s] @ Vector((0, 0, -FOOT_DOWN))))] + \
        [list(objects[J["arm" + s]].matrix_world.translation) for s in "LR"]


def root_now(o):
    m = o.matrix_world
    return [*m.translation, math.atan2(m[1][0], m[0][0])]


def leg_long(L):
    far = lambda a, b: math.dist(a, b)        # noqa: E731
    return far(L[0], L[1]) + far(L[1], L[2]) if L[1] else far(L[0], L[2])


def walls_of(objects):
    """(the inside of a room as [lowest, highest corner] or None, the walls of a game map as triangles of 9 numbers)."""
    from mathutils import Vector
    W, tris = {}, []
    for o in objects:
        if o.type == "MESH" and o.name in ("wall_back", "wall_left", "wall_right", "wall_front"):
            c = [o.matrix_world @ Vector(p) for p in o.bound_box]
            W[o.name[5:]] = [[f(p[i] for p in c) for i in range(3)] for f in (min, max)]
        elif o.type == "MESH" and o.get("map_mesh"):
            at = [[float(x) for x in o.matrix_world @ v.co] for v in o.data.vertices]
            o.data.calc_loop_triangles()
            for t in o.data.loop_triangles:
                if t.area > 1e-9:
                    tris.append([x for i in t.vertices for x in at[i]])
    if "back" not in W or "left" not in W:
        return None, tris
    back, left = W["back"], W["left"]
    return [[left[1][0], W["front"][0][1] if "front" in W else left[0][1], 0.0],
            [W["right"][0][0] if "right" in W else back[1][0], back[0][1], back[1][2]]], tris


def near_in(tris):
    """nearest() for many triangles."""
    if not tris:
        return None
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    tree = BVHTree.FromPolygons([Vector(t[i:i + 3]) for t in tris for i in (0, 3, 6)], [(i, i + 1, i + 2) for i in range(0, 3 * len(tris), 3)])

    def near(p):
        far = tree.find_nearest(Vector(p))[3]
        return nearest(p, [tris[i] for _, _, i, _ in tree.find_nearest_range(Vector(p), far + 1e-3)])
    return near


CEILING = re.compile(r"base_lamps_|(lamp|cord)\d+$")        # (as blender_build's ceiling lamps)


def everybody(B):
    """Who and what can be moved: {who: {root, label, kind, shadow, rig, track}}."""
    out, objs = {}, B.bpy.data.objects

    def put(who, root, label, kind, shadow=None, rig=None, track=None):
        if root is not None and who not in out:
            out[who] = {"root": root, "label": label, "kind": kind, "shadow": shadow, "rig": rig, "track": track}
    names = {"main": (B.EP.get("character") or {}).get("name") if isinstance(B.EP.get("character"), dict) else None,
             **{c["id"]: c.get("name") for c in B.CO_STARS}}
    for who, tr in B.TRACKS.items():
        put(who, tr["rig"].root, names.get(who) or ("Her" if who == "main" else who), "person", tr["rig"].shadow, tr["rig"], tr)
    for who, tr in B.CAST_TRACKS.items():
        put(who, tr["rig"].root, name_of(who), "person", tr["rig"].shadow, tr["rig"], tr)
    for who, info in (B.EP.get("cast") or {}).items():
        someone = isinstance(info, dict) and (info.get("type") == "person" or (info.get("def") or {}).get("person"))
        put(who, objs.get(f"cast_{who}"), name_of(who), "person" if someone else "thing", objs.get(f"shadow_{who}"))
    for i, p in enumerate((B.EP.get("set_recipe") or {}).get("props") or []):
        if p.get("kind") and not FIXED.search(p["kind"]) and not (B.EP["set_recipe"].get("air")):
            put(f"set:{kind_of(p['kind'])}:{i}", objs.get(f"{p['kind']}{i}"), name_of(p["kind"]), "set", objs.get(f"contact_{p['kind']}{i}"))
    return out


def tag(B, who):
    """Writes down who is who, for the 3D view (pipeline/shot_read.py)."""
    for name, x in who.items():
        tall = 1.55 * (x["track"] or {}).get("cam_scale", 1.03)
        x["root"]["hand"] = json.dumps({"who": name, "label": x["label"], "kind": x["kind"], "joints": joints_of(x["rig"]) if x["rig"] else {}, "tall": tall})
        if x["shadow"]:
            x["shadow"]["hand_shadow"] = name
    shots = []
    for si, i in enumerate(B.shot_info):           # where everybody is in every shot: furniture moved in the whole video gets in nobody's way
        frames = [*range(i["f0"], i["f0"] + i["n"], max(1, B.FPS // 5)), i["f0"] + i["n"] - 1]
        paths = {n: [[round(p.x, 2), round(p.y, 2)] for f in frames if (p := x["track"]["loc"].get(f)) is not None and p.z > -10]
                 for n, x in who.items() if x["track"] and not B._is_cutaway(B.SHOTS[si])}
        seat = B.SEATS.get(si)
        shots.append({"people": {n: p for n, p in paths.items() if p}, **({"cut": True} if B._is_cutaway(B.SHOTS[si]) else {}), **({"seat": [round(seat[0].x, 2), round(seat[0].y, 2)]} if seat else {})})
    import blender_rooms
    for r in blender_rooms.ROOTS:                  # (hidden by size in the shots that look in through them: this is how big they are)
        r["hand_around"] = list(r.scale)
    B.scene["hand"] = json.dumps({"place": B.EP.get("set", "cafe"), "variant": (B.EP.get("set_recipe") or {}).get("variant", 0), "shots": shots})


def _mat(M):
    from mathutils import Matrix
    return Matrix(((*M[:3], M[9]), (*M[3:6], M[10]), (*M[6:9], M[11]), (0, 0, 0, 1)))


def _key(o, path, value, frame):
    """A key that waits with the others (blender_keys): build() writes them all at its end."""
    import blender_keys
    setattr(o, path, value)
    blender_keys.key(o, path, frame)


def _write():
    """Writes the keys that wait, each held until the next one: Blender would glide from shot to shot else. Said key by key, because
    keyframe_insert doesn't ask the preferences for it (every key came out BEZIER)."""
    import blender_keys
    from bpy_extras.anim_utils import action_get_channelbag_for_slot
    mine = [(thing, path, set(keys)) for thing, path, keys in blender_keys.WAITING.values()]
    blender_keys.flush()
    curves = {}
    for thing, path, frames in mine:
        owner = thing.id_data
        if owner not in curves:
            ad = owner.animation_data
            curves[owner] = {}
            for c in action_get_channelbag_for_slot(ad.action, ad.action_slot).fcurves:
                curves[owner].setdefault(c.data_path, []).append(c)
        for c in curves[owner][path if thing == owner else thing.path_from_id(path)]:
            for p in c.keyframe_points:
                if round(p.co.x) in frames:
                    p.interpolation = "CONSTANT"


def _held(who):
    """Things that follow a hand: {who of the thing: (constraint, who holds it)}."""
    of = {}
    for n, x in who.items():
        if getattr(x["rig"], "hand", None):
            of[x["rig"].hand[0].name] = n
    return {n: (c, of[c.target.name]) for n, x in who.items() for c in x["root"].constraints
            if c.type == "COPY_LOCATION" and c.target and c.target.name in of}


def build(B):
    """The changes go into the built scene: after its own movement and its cameras, before whatever goes by where people and cameras are (smoke,
    hidden walls, lights, faces, pictures). The studio's camera keeps the way it had, unless there is one by hand."""
    WAYS.clear()
    try:
        who = everybody(B)
        tag(B, who)
    except Exception as exc:                # a video nobody changed by hand never stops here
        if moves_of(B.EP):
            raise
        return print(f"[hand] no names for the 3D view: {exc!r}")
    place = B.EP.get("set", "cafe")
    objs, scene = B.bpy.data.objects, B.scene
    whole = held_in(B.EP, "places").get(place)
    whole = [ok for m in (whole if isinstance(whole, list) else [])[:MOST] if (ok := sound(m, False))]
    shots = {si: [ok for m in held_in(s, "moves")[:MOST] if (ok := sound(m))] for si, s in enumerate(B.SHOTS)}
    for m in [*whole, *(m for ms in shots.values() for m in ms)]:
        if m["who"] not in who:
            print(f"[hand] {m['who']} isn't here: its change is left out")
    whole = {m["who"]: m for m in whole if m["who"] in who}
    shots = {si: new for si, ms in shots.items() if (new := [m for m in ms if m["who"] in who])}
    cams = {si: C for si, s in enumerate(B.SHOTS) if (C := sound_camera(held_in(s, "camera")))}

    def lost(si, C):                        # review.py tells it after the render
        print(f"[hand] {C['follow']} isn't in shot {si + 1}: the studio's own camera films it")
        B.shot_info[si]["camera_lost"] = C["follow"]
    for si in [si for si, C in cams.items() if "follow" in C and C["follow"] not in who]:
        lost(si, cams.pop(si))
    if not whole and not shots and not cams:
        return
    import blender_keys
    from mathutils import Vector
    blender_keys.flush()                    # (frames are looked at from here on: nobody's keys may still be waiting)
    B.bpy.context.view_layer.update()
    held = _held(who)
    below_ = {x["rig"].arm.name: (n, p) for n, x in who.items() if x["rig"] and getattr(x["rig"], "arm", None) for p in people_below([x["rig"].arm])}
    by_root = {x["root"]: n for n, x in who.items()}
    below_ |= {p.root.name: (by_root[p.root], p) for p in plain_people(by_root, [p for _, p in below_.values()])}
    room, tris = walls_of(scene.objects) if cams else (None, [])
    near = near_in(tris)
    # ---- read all of it first: a key written changes what is read
    read = {}
    for si in sorted({*shots, *cams}):
        f0, n, moves, goes = B.shot_info[si]["f0"], B.shot_info[si]["n"], shots.get(si, []), cams.get(si, {}).get("follow")
        names = sorted(dict.fromkeys(m["who"] for m in moves), key=lambda w: w in held)       # (whoever holds it is worked out first)
        names += [t for t, (_, by) in held.items() if by in names and t not in names]
        R = read[si] = {"names": names, "root": {w: [] for w in names}, "legs": {w: [] for w in names}, "held": [], "cams": [], "below": [], "hem": [], "feet": [], "arm": {}, "pose": {}, "shadow": {}, "spot": []}
        J = {w: joints_of(who[w]["rig"]) if who[w]["rig"] else {} for w in {*names, *(w for w, _ in below_.values())}}
        for k in range(n):
            scene.frame_set(f0 + k)
            cam = next((c for c, a, b in B.SHOT_CAMS if a <= f0 + k <= b), None)
            aim = next((c.target for c in cam.constraints if c.target), None) if cam else None
            R["cams"].append((cam, cam.matrix_world.copy() if cam else None, aim.matrix_world.translation.copy() if aim else None))
            R["below"].append([(w, below(p, J[w])) for w, p in below_.values()])
            R["feet"].append({w: feet_of(p) for w, p in below_.values() if w in names})
            R["spot"].append(root_now(who[goes]["root"])[:3] if goes else None)
            R["hem"].append({w: hem_points(p, J[w]) for w, p in below_.values() if w in names})
            R["held"].append({t: (by, list(who[t]["root"].location) if c.use_offset else [0.0] * 3) for t, (c, by) in held.items() if c.influence > 0.5})
            for w in names:
                x, arm = who[w], getattr(who[w]["rig"], "arm", None)
                R["root"][w].append(root_now(x["root"]))
                if x["shadow"]:
                    R["shadow"].setdefault(w, []).append(x["shadow"].matrix_world.translation.copy())
                if J[w]:
                    R["legs"][w].append(legs_now(arm, J[w], objs))
                    if arm:
                        R["arm"].setdefault(w, []).append(arm.matrix_world.copy())
                        R["pose"].setdefault(w, []).append({pb.name: pb.matrix.copy() for pb in _chain(arm, J[w])})
                    else:
                        R["pose"].setdefault(w, []).append({j: (objs[j].matrix_world.copy(), objs[j].parent.matrix_world.copy()) for j in J[w].values()})
        R["joints"] = J
    fixed = {w: (root_now(who[w]["root"]), who[w]["shadow"].matrix_world.translation.copy() if who[w]["shadow"] else None) for w in whole}

    def shade(root, at, by, turn):
        """Where its soft shadow goes: under it, smaller the higher it is."""
        p, s = at_point(about(rot_z(turn), root[:3], add(root[:3], by)), list(at)), shadow(root[2], by[2])
        return (p[0] - at.x, p[1] - at.y, 0.0), (0.0, 0.0, turn), (s, s, 1.0)
    for w, m in whole.items():
        x, (r, at) = who[w], fixed[w]
        x["root"].delta_location, x["root"].delta_rotation_euler = m["by"], (0.0, 0.0, m["turn"])
        if at:
            x["shadow"].delta_location, x["shadow"].delta_rotation_euler, x["shadow"].delta_scale = shade(r, at, m["by"], m["turn"])
    moved = {w for R in read.values() for w in R["names"]}
    rest = {}                 # what each keeps outside the shots it is moved in
    for w in moved:
        for o in (who[w]["root"], who[w]["shadow"]):
            if o:
                rest[o.name] = [(p, tuple(getattr(o, p))) for p in ("delta_location", "delta_rotation_euler", "delta_scale")]
    for si, R in read.items():
        f0, n = B.shot_info[si]["f0"], B.shot_info[si]["n"]
        for w in R["names"]:
            for o in (who[w]["root"], who[w]["shadow"]):
                for f in (1, f0 + n) if o else ():
                    if f <= B.TOTAL and not any(B.shot_info[s]["f0"] <= f < B.shot_info[s]["f0"] + B.shot_info[s]["n"] and w in read[s]["names"] for s in read):
                        for p, v in rest[o.name]:
                            _key(o, p, v, f)
    for si, R in read.items():
        f0, n = B.shot_info[si]["f0"], B.shot_info[si]["n"]
        hang = {w: hem_hang(p, R["joints"][w]) for w, p in below_.values() if w in R["names"]}
        now, sums = [dict(R["below"][k]) for k in range(n)], {}
        for w in R["names"]:
            x, mine, always = who[w], [m for m in shots.get(si, []) if m["who"] == w], whole.get(w)
            P = {"n": n, "fps": B.FPS, "root": R["root"][w], "legs": R["legs"][w] or None, "hold": [any(by == w for by, _ in h.values()) for h in R["held"]]}
            if P["legs"]:
                P["leg"] = leg_long(P["legs"][0])
            planned = plan(P, mine) if x["kind"] == "person" else None
            for k in range(n):
                fr, r = f0 + k, R["root"][w][k]
                if planned is not None:
                    S = person(P, planned, k)
                else:
                    by, turn = thing(mine, k, n, B.FPS)
                    S = {"by": by, "turn": turn}
                by, turn = S["by"], S["turn"]
                if always:
                    by, turn = add(by, always["by"]), turn + always["turn"]
                sums[w, k] = S
                own = by
                if w in R["held"][k]:       # it follows the hand by itself: only what it is off it turns with them
                    holder, off = R["held"][k][w]
                    H = sums.get((holder, k)) or {"by": [0.0] * 3, "turn": 0.0}
                    by, turn = H["by"], H["turn"]
                    own = add(rot(rot_z(turn), off), off, -1.0)
                _key(x["root"], "delta_location", own, fr)
                _key(x["root"], "delta_rotation_euler", (0.0, 0.0, turn), fr)
                M = about(rot_z(turn), r[:3], add(r[:3], by))
                if x["shadow"]:
                    for p, v in zip(("delta_location", "delta_rotation_euler", "delta_scale"), shade(r, R["shadow"][w][k], by, turn)):
                        _key(x["shadow"], p, v, fr)
                if x["track"]:
                    if fr in x["track"]["loc"]:
                        x["track"]["loc"][fr] = x["track"]["loc"][fr] + Vector(by)
                    if fr in x["track"]["yaw"]:
                        x["track"]["yaw"][fr] += turn
                if w in now[k]:
                    b = now[k][w]
                    rim = rim_now({**S, "all": M}, R["hem"][k][w], hang[w])
                    feet, size = R["feet"][k][w]
                    now[k][w] = [*at_point(M, b[:3])[:2], max(p[2] for p in rim), least(b[3], feet + by[2], size), *([rim, b[5]] if len(b) > 4 else [])]
                if "legL" in S and w not in R["held"][k]:
                    _limbs(B, x, R, w, k, S, fr)
        last, aim, C = None, None, cams.get(si)
        if C and "follow" in C and min(p[2] for p in R["spot"]) <= -10:
            C = lost(si, C)                 # (they wait off stage, far below it)
        if C:
            spots = [add(p, sums[C["follow"], k]["by"]) if (C.get("follow"), k) in sums else p for k, p in enumerate(R["spot"])]
            WAYS[si] = way(C, n, spots, [list(M.translation) if M else [0.0, 0.0, 99.0] for _, M, _ in R["cams"]],
                           [list(x.values()) for x in now], room, near)
        ups = [0.0] * n if C else lifts([raised(list(M.translation), list(now[k].values()), None, [w in R["names"] for w in now[k]]) if M else 0.0 for k, (_, M, _) in enumerate(R["cams"])])
        for k, (cam, M, looked) in enumerate(R["cams"]):
            if not cam:
                continue
            if cam != last:
                aim = B.empty(f"hand_aim{si}", None, (0, 0, 0))
                for c in cam.constraints:           # (kept: blender_rooms.hide asks it how far to look. The same camera hides the same things)
                    c.mute, c.target = True, aim
                cam.animation_data_clear()
                cam.rotation_mode, last = "QUATERNION", cam
                if C and cam.data.dof.use_dof:
                    cam.data.dof.focus_object = aim
            if C:
                x = WAYS[si][k]
                M, looked = _mat([*facing(x["pos"], x["look"]), *x["pos"]]), Vector(x["look"])
            loc, q, _ = M.decompose()
            loc.z += ups[k]
            _key(cam, "location", loc, f0 + k)
            _key(cam, "rotation_quaternion", q, f0 + k)
            if looked:
                _key(aim, "location", looked, f0 + k)
            if f0 + k in B.CAM_POS:
                B.CAM_POS[f0 + k] = loc.copy()
    _write()
    views = {si: (read[si]["cams"], [(x["pos"], x["look"], None) for x in WAYS[si]] if si in WAYS else
                  [(list(B.CAM_POS[B.shot_info[si]["f0"] + k]), list(M @ Vector((0, 0, -(looked - M.translation).length))), list(M.translation)) if M and looked else None for k, (_, M, looked) in enumerate(read[si]["cams"])]) for si in read}
    for si, (up, aside) in higher(B, views, [(p[0], p[1], p[2]) for _, p in below_.values() if not isinstance(p, Plain) and p[2]], walls_of(scene.objects)[0], near or near_in(tris)).items():
        for k, (cam, _, _) in enumerate(read[si]["cams"]):
            if views[si][1][k]:
                pos, turn = lifted(*views[si][1][k], up, aside)
                fr = B.shot_info[si]["f0"] + k
                q = _mat([*facing(pos, views[si][1][k][1]), *pos]) if si in WAYS else _mat([*turn, 0, 0, 0]) @ read[si]["cams"][k][1]
                _key(cam, "location", pos, fr)
                _key(cam, "rotation_quaternion", q.to_quaternion(), fr)
                B.CAM_POS[fr] = Vector(pos)
                if si in WAYS:
                    WAYS[si][k]["pos"] = pos
        held_ = B.SHOTS[si]["hand"]             # for the 3D view, which can't shoot rays: what was found, and for which changes
        B.shot_info[si]["hand_up"] = {"up": up, "aside": aside, "for": {"moves": held_.get("moves") or [], "whole": held_in(B.EP, "places").get(place) or [], "camera": held_.get("camera")}}
    _write()
    scene.frame_set(1)
    B.bpy.context.view_layer.update()
    print(f"[hand] changed by hand: {len(whole)} thing(s) in the whole video, {sum(map(len, shots.values()))} change(s) in {len(shots)} shot(s), {len(cams)} camera(s)")


def higher(B, views, skirts, room, near):
    """The last word on the cameras of the shots changed by hand: {shot: (how many m higher all the way, how far (rad) round what it looks at)}, only where shorts would be seen else. The
    angle to a hem doesn't say that for somebody who spins or falls, so rays do (blender_hems: the same rule as for the studio's own cameras, which
    blender_hems.lift saw to before anything was moved). Higher, and only when no height helps a little aside too: how near and who it follows stay.
    views = {shot: (its cameras as build() read them, [(pos, look, the studio's own place or None)] a frame)}, skirts = [(armature, hips, Hem)]."""
    H, out, made = blender_hems, {}, {}
    from mathutils import Vector
    for si, (cams, way_) in views.items():
        f0, nows, edges = B.shot_info[si]["f0"], [], []
        for k, (cam, _, _) in enumerate(cams):
            B.scene.frame_set(f0 + k)
            now = B.bpy.context.evaluated_depsgraph_get()
            nows.append([])
            edges.append(None)
            if not (cam and way_[k] and skirts):
                continue
            d = cam.evaluated_get(now).data
            roll = 0.3 * 18 / d.lens if any(c.type == "DAMPED_TRACK" for c in cam.constraints) and si not in WAYS else 0.0
            wide, tall, shift = 10.125 / d.lens + 0.01 + roll, 18 / d.lens + 0.01 + roll, d.shift_y * 36 / d.lens
            edges[k] = -wide, wide, shift - tall, shift + tall
            for arm, hips, hem in skirts:
                at = arm.evaluated_get(now).matrix_world
                if at.translation.z > -10 and at.to_scale().x > 0.01:
                    if arm.name not in made:
                        made[arm.name] = H.Under(arm, hips, hem)
                    nows[k].append(made[arm.name].now(arm.evaluated_get(now)))
        order = [k for k, x in enumerate(nows) if x]

        def view(k, up, aside=0.0):
            """(where, which way, the picture's edges) as look_under takes it. (Not the camera itself: the scene's picture size isn't set yet.)"""
            pos, turn = lifted(*way_[k], up, aside)
            return Vector(pos), Vector(add(way_[k][1], pos, -1.0) if way_[k][2] is None else rot(turn, add(way_[k][1], way_[k][2], -1.0))), edges[k]      # noqa: B023

        def seen(k, up, aside=0.0, rough=1):
            at = view(k, up, aside)
            return sum(len(x.seen(at[0], H.picture(*at), rough)) for x in nows[k])      # noqa: B023

        def shows(up, aside=0.0):
            for rough in (7, 1):
                for n, k in enumerate(order):
                    if seen(k, up, aside, rough):
                        order.insert(0, order.pop(n))               # (asked first the next time)
                        return True
            return False

        def really():
            """With everything that stands in the way there."""
            for k in [k for k in sorted(order) if seen(k, 0.0)]:
                B.scene.frame_set(f0 + k)
                if H.look_under(B.scene, view(k, 0.0), [s[0] for s in skirts], made):
                    return True
            return False
        if not shows(0.0) or not really():
            continue
        steep_ = lambda up: max(math.atan2(p[2] + up - look[2], math.hypot(p[0] - look[0], p[1] - look[1])) for p, look, _ in filter(None, way_))        # noqa: B023, E731
        top = min([3.0] + [room[1][2] - WALL_OFF - p[2] for p, *_ in filter(None, way_)] if room else [3.0])
        if B.MAP_BVH:
            top = min([top] + [hit[3] - WALL_OFF for p, *_ in filter(None, way_) for hit in [B.MAP_BVH.ray_cast(Vector(p), Vector((0, 0, 1)), top + WALL_OFF)] if hit[0]])
        ways = [(u, a) for u, a, *_ in sorted(H.ways_out(3.0, far=(1.0,), still=(False,)), key=lambda x: x[1] != 0) if u <= top and steep_(u) <= max(H.DOWN, steep_(0.0))]
        some = [k for k in (0, len(way_) // 2, len(way_) - 1) if way_[k]]

        def stands(up, aside):
            """Is there room for it a little aside, and nothing in front?"""
            for k in some if aside else ():
                p, now = lifted(*way_[k], up, aside)[0], lifted(*way_[k], up)[0]       # noqa: B023
                if math.dist(clear(p, [], room, near)[0], p) > 0.01 or B._view_blocked(Vector(p), Vector(way_[k][1]), f0 + k) and not B._view_blocked(Vector(now), Vector(way_[k][1]), f0 + k):      # noqa: B023
                    return False
            return True
        best = next(((u, a) for u, a in ways if not shows(u - H.SPARE, a) and not shows(u, a) and stands(u, a)), None)
        if best is None:
            many = {(u, a): sum(seen(k, u, a) for k in order) for u, a in ways if (u, a) == (0.0, 0.0) or round(u, 2) in (0.2, 0.4, 0.8, 1.2, 2.0) and stands(u, a)}
            best = min(many, key=lambda w: (many[w], w[0] + abs(w[1])))
            print(f"[hand] shot {si + 1}: STILL shows something under a skirt: {many[best]} places instead of {many[0.0, 0.0]}")
        if best != (0.0, 0.0):
            out[si] = round(best[0], 4), best[1]
            print(f"[hand] shot {si + 1}: {best[0] * 100:.0f} cm higher, {math.degrees(best[1]):.0f} degrees aside, or something under a skirt would be seen")
    return out


def lifted(pos, look, own, up, aside=0.0):
    """A camera `up` m higher and `aside` (rad) round what it looks at, still looking at the same point: (where, its turn on top of the one it had). own = where the studio's own camera was
    before it went up for somebody who was moved: it kept its direction then, so what it looks at went up with it. None = it looks at `look`."""
    was = add(look, pos if own is None else own, -1.0)
    to = add(add(add(pos, was), rot(rot_z(aside), was), -1.0), [0.0, 0.0, up])
    return to, arc(was, add(add(pos, was), to, -1.0))


WAYS = {}                  # shot -> way() of its camera by hand


def ceiling(B):
    """The ceiling lamps in the shots with a camera by hand: by where it stands, not by the name of the studio's camera there."""
    for si, path in WAYS.items():
        for o in B.bpy.data.objects:
            if o.type == "MESH" and CEILING.match(o.name):
                o.hide_render = not lamps_seen(path) or B._is_cutaway(B.SHOTS[si])
                o.keyframe_insert("hide_render", frame=B.shot_info[si]["f0"])


def _chain(arm, J):
    """The joints' bones and everything above them."""
    out = []
    for name in J.values():
        b = arm.pose.bones[name]
        while b and b not in out:
            out.append(b)
            b = b.parent
    return out


def _limbs(B, x, R, w, k, S, fr):
    """Legs and arms of somebody who walks: each joint turned as the sum says, keyed in its own space."""
    J, arm, was = R["joints"][w], getattr(x["rig"], "arm", None), R["pose"][w][k]
    body = _mat(S["all"])
    if not arm:
        for j, name in J.items():
            if j in S:
                o = B.bpy.data.objects[name]
                o_, p_ = was[name]
                m = (body @ p_ @ o.matrix_parent_inverse).inverted() @ _mat(S[j]) @ o_
                _key(o, "rotation_euler", m.to_euler(o.rotation_mode if len(o.rotation_mode) == 3 else "XYZ"), fr)
        return
    aw = R["arm"][w][k]
    back = aw.inverted() @ body.inverted()
    new = {J[j]: back @ _mat(S[j]) @ aw @ was[J[j]] for j in J if j in S}

    def now(b):                             # a bone's new place in the skeleton
        if b.name in new:
            return new[b.name]
        return now(b.parent) @ was[b.parent.name].inverted() @ was[b.name] if b.parent else was[b.name]
    for name in list(new):
        b = arm.pose.bones[name]
        rest = b.bone.matrix_local
        if b.parent:
            rest = now(b.parent) @ b.parent.bone.matrix_local.inverted() @ rest
        loc, q, _ = (rest.inverted() @ new[name]).decompose()
        b.rotation_mode = "QUATERNION"
        _key(b, "rotation_quaternion", q, fr)
        if name in (J["footL"], J["footR"]) and not b.bone.use_connect:       # (an imported person's feet don't hang on the shins)
            _key(b, "location", loc, fr)


def lamps(B):
    """At night a lamp's light stands where the lamp was found: in a video changed by hand it goes along with it."""
    if "hand" not in B.scene:
        return
    B.bpy.context.view_layer.update()
    roots = [o for o in B.scene.objects if o.get("hand") and '"kind": "set"' in o["hand"]]
    for o in B.scene.objects:
        if o.type != "LIGHT" or not o.name.startswith("night_lamp"):
            continue
        at = o.matrix_world.translation
        near = min(((min((c.matrix_world.translation - at).length for c in r.children_recursive), i) for i, r in enumerate(roots) if r.children_recursive), default=(1, 0))
        if near[0] < 0.01:
            root = roots[near[1]]
            o["hand_lamp"] = json.loads(root["hand"])["who"]
            if moves_of(B.EP):
                o.parent, o.matrix_parent_inverse = root, root.matrix_world.inverted()
