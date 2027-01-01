"""
Changes made by hand in the editor's 3D view (web/js/shot3d.js): where somebody or something goes instead.

In the episode, missing = untouched:
  a shot's  hand = {v, moves: [{who, part: "all", by: [x, y, z], turn, at, how, s?, cut?}]}     metres, radians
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

TAGS = 2                   # what build() writes into a scene for the 3D view: a scene with another number is built again
RAMP, BLINK, SOFT = 0.3, 0.2, 0.6        # s: how long it takes to get there, how long "this moment" is, how far "softly" reaches
WALK, STEP, PACE, HURRY = 0.3, 0.5, 0.42, 0.24     # m: from here on they walk, one step; s: a step takes, and at the least
HEM_TILT, HEM_NEAR = math.tan(math.radians(8)), 0.2     # a lens never looks more than 8 degrees up at a hem; it stands out this far (m)
SEAT_LOW, AIR_LOW, LOW_NEAR = 1.15, 2.2, 3.6     # m: blender_build's SEAT_CAM_Z / JUMP_CAM_Z, for cameras nearer than this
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


def steep(at, p):
    """How steeply a lens at `at` looks up at the hem of p = [x, y, hem, seat]: metres up a metre."""
    return (p[2] - at[2]) / max(0.05, math.hypot(at[0] - p[0], at[1] - p[1]) - HEM_NEAR)


def hem_now(S, points, hang):
    """How high the hem is with the change S (what person() says)."""
    return min((at_point(S.get(a) or S["all"], p[:3])[2] + at_point(S.get(b) or S["all"], p[3:])[2]) / 2 for p, (a, b) in zip(points, hang))


def raised(at, before, now):
    """How much higher the studio's camera has to be because somebody was moved: it looks up at a hem by HEM_TILT at the most, or as steeply
    as the studio's own did at that very person in this frame. before, now = the same people in the same order, [[x, y, hem, seat]]."""
    up = 0.0
    for was, p in zip(before, now):
        far = math.hypot(at[0] - p[0], at[1] - p[1])
        low = p[2] - max(0.05, far - HEM_NEAR) * max(HEM_TILT, steep(at, was))
        if far < LOW_NEAR and not (math.hypot(at[0] - was[0], at[1] - was[1]) < LOW_NEAR and at[2] < was[3]):
            low = max(low, p[3])
        up = max(up, low - at[2])
    return up if up > 1e-6 else 0.0


# ---------------------------------------------------------------------------- what stays true when the video changes
def moves_of(ep):
    """Is anything in this video changed by hand?"""
    return bool(held_in(ep, "places")) or any(held_in(s, "moves") for s in ep.get("shots") or [])


def held_in(x, what):
    """What is in the field `hand` of a shot ("moves") or the video ("places"), whatever somebody wrote there."""
    hand = x.get("hand") if isinstance(x, dict) else None
    got, kind = hand.get(what) if isinstance(hand, dict) else None, dict if what == "places" else list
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
            moves = kept(held_in(s, "moves"), s.get("set") or ep.get("set", "cafe"), True)
            if moves:
                s["hand"] = {"v": 1, "moves": moves}
            else:
                del s["hand"]
    if "set_variants" in ep:                # (a place stands as it did only while something in it is moved)
        pins, moved = ep["set_variants"], {*held_in(ep, "places"), *(s.get("set") or ep.get("set", "cafe") for s in ep["shots"] if "hand" in s)}
        ep["set_variants"] = {sid: n for sid, n in pins.items() if sid in moved} if isinstance(pins, dict) else {}
        if not ep["set_variants"]:
            del ep["set_variants"]
    return " ".join([*(f"{said}: its change by hand was removed." for said in dict.fromkeys(gone.values())), *dict.fromkeys(many)])


# ---------------------------------------------------------------------------- in Blender
def people_below(rigs):
    """Skeletons with a skirt or thighs a camera could look under: [(rig, hips, hem bones, thighs, feet, size)]."""
    out = []
    for r in rigs:
        names = r.data.bones.keys()
        hips = next((n for n in names if n.endswith("_C_Hips")), None)
        thigh = [n for n in names if re.search(r"_[LR]_UpperLeg$", n)]
        if hips and len(thigh) == 2:
            hem = [n for n in names if re.search(r"(Skirt|TopsUpperLeg)", n) and n.endswith("_end")]
            out.append((r, hips, hem, thigh, [n for n in names if re.search(r"_[LR]_Foot$", n)], r.data.bones[hips].head_local.z / 0.915))
    return out


def hangs_on(bone, J):
    """Which joint a bone hangs on ("legL" ...), "all" = the body."""
    names = {b: j for j, b in J.items()}
    while bone:
        if bone.name in names:
            return names[bone.name]
        bone = bone.parent
    return "all"


def hem_hang(someone, J):
    """For each of hem_points: what its two halves hang on (some hem bones hang on the thighs: a step lifts them)."""
    r, hips, hem, thigh, *_ = someone
    at = lambda n: hangs_on(r.pose.bones[n], J)        # noqa: E731
    return [[at(n), at(n)] for n in hem] or [[at(hips), at(n)] for n in thigh]


def hem_points(someone):
    """What the hem's height is worked out from: [[x, y, z, x, y, z]], the middle of the two. Without a skirt: hips and knee."""
    from mathutils import Vector
    r, hips, hem, thigh, *_ = someone
    at = lambda n, y=0.0: list(r.matrix_world @ (r.pose.bones[n].matrix @ Vector((0, y, 0))))        # noqa: E731
    return [at(n) * 2 for n in hem] or [at(hips) + at(n, r.pose.bones[n].length) for n in thigh]


def below(someone):
    """x, y, the hem's height, and the lowest a camera near them may be at this frame (seated, off the ground)."""
    from mathutils import Vector
    r, hips, hem, thigh, feet, size = someone
    where = lambda n: (r.matrix_world @ r.pose.bones[n].matrix).translation        # noqa: E731
    c = where(hips)
    knee = [(r.matrix_world @ r.pose.bones[n].matrix @ Vector((0, r.pose.bones[n].length, 0))) for n in thigh]
    low = min([where(n).z for n in hem] or [(c.z + k.z) / 2 for k in knee])
    seated = min((c - k).normalized().z for k in knee) < 0.6
    air = min(where(n).z for n in feet) > 0.3 * size if feet else False
    return [c.x, c.y, low, AIR_LOW * size if air else SEAT_LOW * size if seated else 0.0]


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
        x["root"]["hand"] = json.dumps({"who": name, "label": x["label"], "kind": x["kind"], "joints": joints_of(x["rig"]) if x["rig"] else {}})
        if x["shadow"]:
            x["shadow"]["hand_shadow"] = name
    shots = []
    for si, i in enumerate(B.shot_info):           # where everybody is in every shot: furniture moved in the whole video gets in nobody's way
        frames = [*range(i["f0"], i["f0"] + i["n"], max(1, B.FPS // 5)), i["f0"] + i["n"] - 1]
        paths = {n: [[round(p.x, 2), round(p.y, 2)] for f in frames if (p := x["track"]["loc"].get(f)) is not None and p.z > -10]
                 for n, x in who.items() if x["track"] and not B._is_cutaway(B.SHOTS[si])}
        seat = B.SEATS.get(si)
        shots.append({"people": {n: p for n, p in paths.items() if p}, **({"seat": [round(seat[0].x, 2), round(seat[0].y, 2)]} if seat else {})})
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
    """The changes go into the built scene: after its own movement and its cameras, before whatever goes by where people are (smoke, hidden
    walls, lights, faces, pictures). The studio's camera keeps the way it had."""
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
    if not whole and not shots:
        return
    import blender_keys
    from mathutils import Vector
    blender_keys.flush()                    # (frames are looked at from here on: nobody's keys may still be waiting)
    B.bpy.context.view_layer.update()
    held = _held(who)
    below_ = {x["rig"].arm.name: (n, p) for n, x in who.items() if x["rig"] and getattr(x["rig"], "arm", None) for p in people_below([x["rig"].arm])}
    # ---- read all of it first: a key written changes what is read
    read = {}
    for si, moves in shots.items():
        f0, n = B.shot_info[si]["f0"], B.shot_info[si]["n"]
        names = sorted(dict.fromkeys(m["who"] for m in moves), key=lambda w: w in held)       # (whoever holds it is worked out first)
        names += [t for t, (_, by) in held.items() if by in names and t not in names]
        R = read[si] = {"names": names, "root": {w: [] for w in names}, "legs": {w: [] for w in names}, "held": [], "cams": [], "below": [], "hem": [], "arm": {}, "pose": {}, "shadow": {}}
        J = {w: joints_of(who[w]["rig"]) if who[w]["rig"] else {} for w in names}
        for k in range(n):
            scene.frame_set(f0 + k)
            cam = next((c for c, a, b in B.SHOT_CAMS if a <= f0 + k <= b), None)
            aim = next((c.target for c in cam.constraints if c.target), None) if cam else None
            R["cams"].append((cam, cam.matrix_world.copy() if cam else None, aim.matrix_world.translation.copy() if aim else None))
            R["below"].append([(w, below(p)) for w, p in below_.values()])
            R["hem"].append({w: hem_points(p) for w, p in below_.values() if w in names})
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
            x, mine, always = who[w], [m for m in shots[si] if m["who"] == w], whole.get(w)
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
                    now[k][w] = [*at_point(M, b[:3])[:2], hem_now({**S, "all": M}, R["hem"][k][w], hang[w]), b[3]]
                if "legL" in S and w not in R["held"][k]:
                    _limbs(B, x, R, w, k, S, fr)
        last = aim = None
        for k, (cam, M, looked) in enumerate(R["cams"]):
            if not cam:
                continue
            if cam != last:
                aim = B.empty(f"hand_aim{si}", None, (0, 0, 0))
                for c in cam.constraints:           # (kept: blender_rooms.hide asks it how far to look. The same camera hides the same things)
                    c.mute, c.target = True, aim
                cam.animation_data_clear()
                cam.rotation_mode, last = "QUATERNION", cam
            up = raised(list(M.translation), [b for _, b in R["below"][k]], list(now[k].values()))
            loc, q, _ = M.decompose()
            loc.z += up
            _key(cam, "location", loc, f0 + k)
            _key(cam, "rotation_quaternion", q, f0 + k)
            if looked:
                _key(aim, "location", looked, f0 + k)
            if f0 + k in B.CAM_POS:
                B.CAM_POS[f0 + k] = loc.copy()
    _write()
    scene.frame_set(1)
    B.bpy.context.view_layer.update()
    print(f"[hand] changed by hand: {len(whole)} thing(s) in the whole video, {sum(map(len, shots.values()))} change(s) in {len(shots)} shot(s)")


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
