"""
The rest of the cast: other people and things that show up in a scene. Imported by blender_build.py after the
main character is animated (it needs her per-frame position), with blender_build's globals passed in as B.

Episode data (filled in by autodirect + run_episode.resolve_cast):
    "cast": {"mom": {"type": "person", "look": {...}, "height": 1.1},
             "car": {"type": "thing", "def": {<propgen definition>}, "radius": 1.8}}
    shot "events": [{"who": "car", "do": "crash_in", "from": "left", "at": 0.1, "to": "<mark>"}]

Everything runs on one global timeline: an event starts at its shot's first frame + "at" seconds and simply
plays out, even across a cut. People reuse the main character's animations (walk, wave, angry...); things
move by keyframing their root (enter, crash_in, fall, fly_by, appear, vanish, exit, bounce, spin, shake).
"""
import math
import random
import re
import zlib

import blender_keys
import blender_visuals
import catalog
import blender_people
from mathutils import Vector

B = None
AWAY = Vector((0.0, -300.0, -60.0))     # where cast members wait when they're not in the scene
OFF = 5.5                               # how far to the side "offstage" is (just outside the shot)


def her(fr):
    fr = max(1, min(B.TOTAL, fr))
    v = B.char_loc[fr].copy()
    v.z = 0.0
    return v


def ease_out(u):
    return 1 - (1 - u) ** 2


def lerp(a, b, u):
    return a + (b - a) * u


def ease_in(u):
    return u * u


def yaw_to(a, b, cur=0.0):
    d = b - a
    return math.atan2(d.x, -d.y) if d.length > 1e-3 else cur


def grow_mult(grows, fr):
    """How much bigger a cast member is at frame fr after its grow / shrink events [(frame, frames, factor)]:
    "his shadow grows" now really grows it (it didn't - production, 2026-12-11)."""
    m = 1.0
    for f0, n, fac in grows:
        if fr >= f0 + n:
            m *= fac
        elif fr >= f0:
            m *= fac ** B.smooth((fr - f0) / max(1, n))
    return m


def grow_factor(e):
    return float(e.get("factor") or (1.8 if e["do"] == "grow" else 0.5))


def growth(evs):
    """The grow / shrink events of event_frames() as [(frame, frames, factor)]."""
    return [(f, dur_frames(e, e["do"]), grow_factor(e))
            for f, e in evs if e.get("do") in ("grow", "shrink")]


def event_frames(who):
    """[(start_frame, event)] for one cast member, in time order."""
    out = []
    for si, shot in enumerate(B.SHOTS):
        f0 = B.shot_info[si]["f0"]
        for e in shot.get("events", []) or []:
            if e.get("who") != who:
                continue
            verb = e.get("do", "enter")
            default_at = 0.1 if verb in ("crash_in", "fall", "fly_by") else 0.0
            at = float(e.get("at", default_at))
            e = dict(e, _si=si, _end=f0 + B.shot_info[si]["n"] - 1)
            out.append((f0 + round(at * B.FPS), e))
    out.sort(key=lambda x: x[0])
    # a cutaway subject disappears when its shot ends - it stands where SHE stands (she's hidden for that shot), so
    # staying on put it inside her for the next shots. Only when its next event starts right then does it stay
    # (a later cutaway or move brings it back: an event always shows it). It used to vanish only when it was never
    # used again: a horse with a second cutaway stood inside her for four shots and inside the car's cutaway.
    base = list(out)
    for k, (f, e) in enumerate(base):
        if not e.get("cutaway"):
            continue
        nxt = next((f2 for f2, _ in base[k + 1:] if f2 > f), None)
        if nxt is None or nxt > e["_end"] + 1:
            out.append((e["_end"] + 1, {"who": who, "do": "vanish", "duration": 1.0 / B.FPS, "_si": e["_si"],
                                        "_end": e["_end"] + 1}))
    return sorted(out, key=lambda x: x[0])


def dur_frames(e, verb, dist=None):
    if "duration" in e:
        return max(1, round(float(e["duration"]) * B.FPS))
    if verb in catalog.CAST_VERBS:
        sec = catalog.CAST_VERBS[verb][2]
        if verb in ("enter", "exit") and dist:
            sec = max(sec, dist / 2.6)        # walking pace
        return max(1, round(sec * B.FPS))
    return max(1, round(1.8 * B.FPS))        # a person's animation (wave, angry...)


FACES = {}      # who -> root of people played by an imported model (blender_faces)
TAKEN = []      # (position, radius) of cast members that have already landed somewhere
CUT = {}        # shot index -> cutaway subject {target, center, h, r, moving} (blender_build points a camera at it)
DEMO_H = 0.9    # a demo model's height beside her at most (she is ~1.66 m)
DEMO_MIN = 0.42  # ...and at least (a bee, a coin)
DEMO_GROW = 2.0  # a small thing is shown this much bigger than it is, between the two (2026-12-05: a tiny can was a
                 # 0.9 m barrel - production "What if clouds could be milked?")
ANIMAL_MIN, ANIMAL_GROW = 0.3, 1.1    # a real animal is shown about life-size (a 0.3 m pigeon came up over her knee,
                 # 2026-12-16), a tiny one as big as still reads on a phone
STOOD = {}      # who -> (position, yaw and scale per frame, size): where a thing's flying copy takes off from
ACT_R = 0.6     # a prop that acts takes no more room than this: a row of numbers slants away from her, its circle is mostly empty
SILENT = {}     # who -> {loc, rig}: posed people without a line, not in CAST_TRACKS (blender_hems: no camera looks up their skirt)
FOCUS = {}      # shot index -> where something arrives in that shot (cameras frame her and it together)
DEMO_ON = {}    # shot index -> the frame the demo thing framed in it arrived (demo_focus: the newest one wins)
ACTS = []       # props that act: (root, first frame, the frame it's gone), for act_boxes
LIVE = []       # demo things beside her: (position, radius, first frame, last frame) while they're on stage
PERSON_R = 0.45  # a main character's own room on the floor (a thing comes no closer than this + its radius)
HOLD_MIN = 0.12          # a held thing's biggest side at least (a coin is still seen)...
HOLD_MAX = 0.3           # ...and at most - her hand is ~0.18 m (picked from storyboards 2026-12-07: 0.25 / 0.3 / 0.4 / 0.5)
HOLD_TALL, HOLD_SLIM = 0.18, 0.07  # a held thing taller than this and wider than twice that reached her mouth and eyes, so...
HOLD_UP = (0.15, 0.07)   # ...it stands only this far above her palm (the second: wider than twice HOLD_WIDE, it's under her chin)
HOLD_WIDE = 0.12
HOLD_AHEAD = 0.06        # ...and its back this far in front of her palm: her fingers came through it
PET_HELD = 0.8           # her cat in her arms: a little smaller than on the floor (it filled half a waist shot)
HOLD_MAX_WRITING = 0.42  # paper / a sign / a magnifier's lens: big enough to read


def hidden(c, radius, h):
    """Would something at c be mostly hidden behind her or another cast member, seen from a camera in front?"""
    cam = h + Vector((0.0, -5.0, 0.0))
    dc = c - cam
    # furniture only hides someone standing right behind it (a table 2 m in front still shows them waist up)
    props = [(Vector((ox, oy, 0.0)), r * 0.8) for ox, oy, r in B.OBST if math.hypot(c.x - ox, c.y - oy) < r + 1.2]
    for p, r in TAKEN + [(h, 0.35)] + props:
        dp = p - cam
        if dp.y >= dc.y - 0.2:        # only things in front of it can hide it
            continue
        sx_c, sx_p = dc.x / max(dc.y, 0.5), dp.x / max(dp.y, 0.5)
        if abs(sx_c - sx_p) < (0.6 * radius) / max(dc.y, 0.5) + r / max(dp.y, 0.5):
            return True
    return False


def _gap(c, h, radius, mains=()):
    """Clear space between a spot c (for something of `radius`) and everyone already placed, and her (and the
    co-stars, `mains`)."""
    gaps = [(c - p).length - r - radius for p, r in TAKEN]
    gaps += [(c - p).length - radius - PERSON_R for p in mains]
    gaps += [math.hypot(c.x - ox, c.y - oy) - r - radius - 0.1 for ox, oy, r in B.OBST]   # furniture too
    return min(gaps + [(c - h).length - radius - 0.45])


def _roomiest(h, radius, x0, x1, y0, y1, mains=()):
    """The point in the set's area with the most clear space around it, preferring spots in the shot."""
    best, best_score = None, -1e9
    steps = int(round((x1 - x0) / 0.25)) + 1
    for i in range(steps + 1):
        for j in range(int(round((y1 - y0) / 0.25)) + 1):
            c = Vector((x0 + i * 0.25, y0 + j * 0.25, 0.0))
            in_shot = abs(c.x - h.x) - radius * 0.8 <= 0.34 * (c.y - h.y + 4)
            score = min(1.5, _gap(c, h, radius, mains)) - (0.0 if in_shot else 1.0)     # 1.5 m of room is enough
            far = (c - h).length
            if far > 3.5:
                # with Mom and a worker already beside her, a neighbour went 9.7 m back - a speck, and the arrival
                # shot swung behind her to fit both: further away scores lower, unless nothing nearer has room
                score -= (far - 3.5) * 0.8
            if c.y < h.y - 0.3:
                # in front of her = between her and the camera: a kudu landed 2.8 m in front, filled the reveal
                # shot as a grey blur and was out of every later shot - only when nothing else has any room
                score -= 2.0 + (h.y - c.y)
            if blender_visuals.in_front(B.BOARD, c.x, c.y, radius, (h.x, h.y)):
                score -= 5.0
            if score > best_score:
                best, best_score = c, score
    return best


def spot(e, fr, side, radius, claim=True):
    """Where a cast member ends up: a named mark, or next to her - on the side towards the middle of the set,
    inside the walkable area (marks), and not on top of anyone else."""
    to = e.get("to")
    if isinstance(to, str) and to in B.MARKS:
        return Vector((*B.MARKS[to], 0.0))
    if isinstance(to, (list, tuple)) and len(to) >= 2:      # a spot the director chose ([show: ...] objects)
        c = Vector((float(to[0]), float(to[1]), 0.0))
        if claim:
            TAKEN.append((c.copy(), radius))
        return c
    if e.get("cutaway"):
        return her(fr) + Vector((0.0, 0.6, 0.0))
    h = her(fr)
    # the co-stars too (production 2026-12-07: guests landed on / walked through puppygirl - only her spot counted)
    mains = [p for p in _people(fr, min(getattr(B, "TOTAL", fr), fr + 2 * B.FPS)) if (p - h).length > 0.3]
    mains += _falls(fr, getattr(B, "TOTAL", fr))               # they stay: not where she falls later on
    xs = [m[0] for m in B.MARKS.values()] + [0.0]
    ys = [m[1] for m in B.MARKS.values()] + [0.0]
    x0, x1, y0, y1 = min(xs) - 0.3, max(xs) + 0.3, min(ys) - 0.3, max(ys) + 0.8
    inward = (-1 if h.x > 0 else 1) if abs(h.x) > 1.0 else side
    a = 0.25 + radius + room_for(radius)
    # beside her first, then further back (a 9:16 medium shot only sees about |dx| < 0.34 * (dy + 4))
    cands = [(a, 0.5), (a, 1.5), (-a, 0.5), (-a, 1.5), (a * 0.7, 2.6), (-a * 0.7, 2.6), (a * 1.3, 2.8),
             (-a * 1.3, 2.8), (a, 3.6), (-a, 3.6), (a * 1.3, 4.6), (-a * 1.3, 4.6)]
    if radius < 1.2:
        cands.insert(8, (0.0, 2.2 + radius))
    else:                 # something big straight behind her fills the background of every later shot: last resort
        cands.append((0.0, 2.2 + radius))
    best, why = None, {}
    for dx, dy in cands:
        if abs(dx) - radius * 0.8 > 0.34 * (dy + 4):      # most of it must be in shot
            continue
        c = h + Vector((inward * dx, dy, 0.0))
        if not (x0 <= c.x <= x1 and y0 <= c.y <= y1):
            reason = "outside the set's places"
        elif not (all((c - p).length > r + radius + 0.25 for p, r in TAKEN) and (c - h).length > radius + room_for(radius)
                  and all((c - p).length > radius + room_for(radius) for p in mains)):
            reason = "someone is there"
        elif not all(math.hypot(c.x - ox, c.y - oy) > r + radius + 0.15 for ox, oy, r in B.OBST):
            reason = "furniture"
        elif hidden(c, radius, h):
            reason = "hidden from the camera"
        elif blender_visuals.in_front(B.BOARD, c.x, c.y, radius, (h.x, h.y)):
            reason = "in front of the screen or behind her arm"
        else:
            best = c
            break
        why[reason] = why.get(reason, 0) + 1
    if best is None:     # no clean spot beside her: search the whole area for the roomiest one
        best = _roomiest(h, radius, x0, x1, y0, y1, mains)
        if claim:                        # a peek (claim=False) is followed by the real call: warn once
            print(f"[cast] warning: no free spot beside her at ({h.x:.1f}, {h.y:.1f}) for a {radius:.2f} m cast "
                  f"member ({', '.join(f'{n}x {k}' for k, n in why.items())}) - moved to ({best.x:.1f}, "
                  f"{best.y:.1f}), clearance {_gap(best, h, radius, mains):.2f} m")
    if claim:
        TAKEN.append((best.copy(), radius))
    return best


def _people(f0, f1, late=True):
    """Where the main characters stand from frame f0 to f1: her every half second, co-stars at both ends of every
    move of theirs in that time (only the shot starts were counted: a co-star who walked over mid-shot ended up
    standing inside a 1.1 m basket for the rest of a video - production, 2026-12-08). late: a co-star who comes on later
    already has their way in and their spot (nobody settles there)."""
    pts = [her(f) for f in range(f0, f1 + 1, max(1, B.FPS // 2))] + [her(f1)]
    tracks = getattr(B, "TRACKS", {}) or {}
    for who, t in tracks.items():
        if who == getattr(B, "PRIMARY", None):
            continue
        for sg in t.get("segs", []):
            if sg.get("_away"):
                come = next((x["shot"] for x in t["segs"] if not x.get("_away")), None)
                if late and sg["f0"] <= f1 and sg["f0"] + sg["n"] > f0:
                    pts += [Vector((*x["p0"].lerp(x["p1"], k)[:2], 0.0)) for x in t["segs"] if x["shot"] == come and not x.get("_away")
                            for k in (0.0, 0.25, 0.5, 0.75, 1.0)]
                continue
            if sg["f0"] > f1 or sg["f0"] + sg["n"] <= f0:
                continue
            for k in (0.0, 0.25, 0.5, 0.75, 1.0):       # along the walk too, not only its two ends
                p = sg["p0"].lerp(sg["p1"], k)
                pts.append(Vector((p.x, p.y, 0.0)))
    return pts + _falls(f0, f1)


def _falls(f0, f1):
    """The floor under a main character who falls flat between f0 and f1."""
    return [Vector((x, y, 0.0)) for t in (getattr(B, "TRACKS", {}) or {}).values() for sg in t.get("segs", [])
            if sg.get("_trip") and sg["f0"] <= f1 and sg["f0"] + sg["n"] > f0 for x, y in sg["_trip"][2]]


def room_for(r):
    """Clear space a thing of radius r keeps from a character: more for big things (a 2.2 m dragon stood with its
    wing through Pip - production "Why is he called a femboy?", 2026-12-11)."""
    return PERSON_R + min(1.0, 0.4 * r)


def _clash(c, r, f0, f1, people, mine):
    """Why a demo thing of radius r can't stand at c from f0 to f1 ("" = free): on someone, in the set's furniture,
    or on another thing that is there at the same time (things that left already don't count)."""
    if any((c - p).length < r + room_for(r) for p in people):
        return "on a character"
    if any(math.hypot(c.x - ox, c.y - oy) < r + orad + 0.1 for ox, oy, orad in B.OBST):
        return "in the set's furniture"
    if any((c - p).length < r + r2 + 0.25 for p, r2, a, b in LIVE if a <= f1 and f0 <= b):
        return "on another thing"
    if any((c - p).length < r + r2 + 0.25 for p, r2 in TAKEN if (p, r2) not in mine):
        return "on a cast member"
    return ""


def act_to(shots, si):
    """Where the prop that acts in shot si (its "act") was put as it came on ("to"), or None."""
    who = (shots[si].get("show") or {}).get("who") if shots[si].get("act") else None
    return next((e["to"] for s in shots[si::-1] for e in s.get("events") or []
                 if who and e.get("who") == who and e.get("do") == "appear" and e.get("to")), None)


def _beside_her(asked, h, r):
    """The spots beside her (at h) for a thing of radius r, those on the side of `asked` first, most of it in a medium shot."""
    s = 1.0 if asked.x >= h.x else -1.0
    a = 0.3 + r + room_for(r)
    cands = [(s * a, 0.3), (s * a, 1.0), (-s * a, 0.3), (-s * a, 1.0), (s * (a + 0.6), 0.6),
             (-s * (a + 0.6), 0.6), (s * a * 0.8, 1.8), (-s * a * 0.8, 1.8), (s * (a + 1.2), 1.2),
             (-s * (a + 1.2), 1.2), (0.0, 1.7 + r)]
    return [h + Vector((dx, dy, 0.0)) for dx, dy in cands if abs(dx) - r * 0.8 <= 0.34 * (dy + 4)]


def act_r(info):
    """The room a prop that acts takes, known before it's built."""
    return min(ACT_R, float((info.get("def") or {}).get("radius", ACT_R)) * float(info.get("scale") or 1))


def mates(tracks, primary):
    """Where the co-stars ever stand or walk, for act_spot."""
    return [Vector((*s["p0"].lerp(s["p1"], k)[:2], 0.0)) for w, t in tracks.items() if w != primary for s in t["segs"]
            if not s.get("_away") for k in (0.0, 0.25, 0.5, 0.75, 1.0)]


def act_spot(to, h, r, obst, board=None, people=()):
    """Where a prop that acts really stands: at `to`, else beside her (at h), clear of furniture, of a board with a
    picture and of the co-stars (people: mates). Known before anybody is animated, so she turns to the right side
    (blender_build.build_track); demo_spot starts from it, and guests settle after it (build)."""
    c = Vector((float(to[0]), float(to[1]), 0.0))
    if (c - h).length > 2.2:                         # a mirrored place turned her mark round: beside where she really is
        c = h + Vector((-1.5 if h.x > 0.3 else 1.5, 0.4, 0.0))

    def free(q):
        return all((q - p).length >= r + room_for(r) for p in (h, *people)) and all(math.hypot(q.x - ox, q.y - oy) >= r + orad + 0.1 for ox, oy, orad in obst) \
            and not blender_visuals.in_front(board, q.x, q.y, r, (h.x, h.y))

    def room(q):                                     # (none is free: the roomiest, as demo_spot takes)
        return min([(q - p).length - r - room_for(r) for p in (h, *people)] + [math.hypot(q.x - ox, q.y - oy) - r - orad for ox, oy, orad in obst])
    spots = _beside_her(c, h, r)
    return c if free(c) else next(filter(free, spots), None) or max(spots, key=room)


def demo_spot(who, e, f0, f1, r, act=False):
    """Where a demo thing stands (show_topic / place_objects chose a spot beside her, `to`): that spot when it's
    free for as long as the thing is on stage, else the nearest free one beside her, in the shot. Production
    2026-12-05 ("Guess how many ideas are in one essay"): a talk show desk landed on her - she stood inside it for
    five shots - and beach balls / a scarecrow / a scoreboard stood on top of each other at the same two spots.
    act: a prop that acts (act.py) also keeps off the front of a board or screen with a picture on it."""
    to = e["to"]
    asked = Vector((float(to[0]), float(to[1]), 0.0))
    if act:
        r = min(r, ACT_R)
    h = her(f0)
    if act:
        asked = act_spot(to, h, r, B.OBST, B.BOARD, mates(B.TRACKS, B.PRIMARY))
    people = _people(f0, f1)
    mine = [(p, r2) for p, r2, a, b in LIVE]

    def clash(c):
        return _clash(c, r, f0, f1, people, mine) or (
            "in front of the screen" if act and blender_visuals.in_front(B.BOARD, c.x, c.y, r, (h.x, h.y)) else "")
    why = clash(asked)
    best = asked
    if why:
        best, room, fallback = None, -1e9, asked
        for c in _beside_her(asked, h, r):
            if not clash(c):
                best = c
                break
            gap = min([(c - p).length - r - room_for(r) for p in people] +
                      [math.hypot(c.x - ox, c.y - oy) - r - orad for ox, oy, orad in B.OBST] +
                      [(c - p).length - r - r2 for p, r2, a2, b2 in LIVE if a2 <= f1 and f0 <= b2] + [9.0])
            if gap > room:
                fallback, room = c, gap
        if best is None:
            best = fallback
        print(f"[cast] {who}: its spot beside her was {why} - moved to ({best.x:.1f}, {best.y:.1f})")
    LIVE.append((best.copy(), r, f0, f1))
    TAKEN.append((best.copy(), r))
    return best


CROSS_GAP = 0.9            # an arrival's path never comes closer to her than its size + this (metres)


def _seg_dist(p, a, b):
    """Distance from p to the segment a-b on the floor."""
    a2, b2, p2 = Vector((a.x, a.y, 0)), Vector((b.x, b.y, 0)), Vector((p.x, p.y, 0))
    ab = b2 - a2
    u = 0.0 if ab.length_squared < 1e-9 else max(0.0, min(1.0, (p2 - a2).dot(ab) / ab.length_squared))
    return (a2 + ab * u - p2).length


def offstage(target, e, side, fr=None, radius=0.4):
    """Where an arrival starts (or an exit ends), off the side of the frame. With `fr`, the straight path is checked
    against where she stands then: one that would go through her (production: an ambulance standing in for a mail
    truck drove in from the right to a spot on her left, straight over her) starts from the side away from her."""
    frm = e.get("from") or ("right" if side > 0 else "left")
    start = target + {"left": Vector((-OFF, 0, 0)), "right": Vector((OFF, 0, 0)), "back": Vector((0, OFF * 1.8, 0)),
                      "top": Vector((0, 0, 9.0))}.get(frm, Vector((side * OFF, 0, 0)))
    if fr is None or frm == "top":
        return start
    h = her(fr)
    if _seg_dist(h, start, target) >= radius + CROSS_GAP:
        return start
    away = Vector((target.x - h.x, target.y - h.y, 0.0))
    if away.length < 0.2:                            # right on her spot (a cutaway): along its own side
        away = Vector((1.0 if side >= 0 else -1.0, 0.0, 0.0))
    away.normalize()
    sideways = Vector((OFF if away.x >= 0 else -OFF, 0.0, 0.0))     # off the frame's edge on its own side...
    cand = target + sideways
    if _seg_dist(h, cand, target) >= radius + CROSS_GAP:
        return cand
    return target + away * OFF                       # ... else straight out, away from her


def detour(p0, p1, f0, n, radius=0.3):
    """Points a walk p0 -> p1 goes through so it never passes through a main character (her or a co-star) standing
    there meanwhile: [p0, ..., p1]. Someone right at either end (a hug, standing beside them) doesn't count."""
    clear = radius + PERSON_R + 0.2
    pts = [p for p in _people(f0, f0 + max(1, n), late=False) if (p - p0).length > clear and (p - p1).length > clear]
    path = [p0.copy(), p1.copy()]
    for _ in range(3):
        hit = None
        for i in range(len(path) - 1):
            a, b = path[i], path[i + 1]
            ab = Vector((b.x - a.x, b.y - a.y, 0.0))
            if ab.length < 1e-3:
                continue
            for p in pts:
                if _seg_dist(p, a, b) < clear - 0.05:
                    u = max(0.0, min(1.0, Vector((p.x - a.x, p.y - a.y, 0.0)).dot(ab) / ab.length_squared))
                    if hit is None or (i, u) < (hit[0], hit[1]):
                        hit = (i, u, p, ab)
        if hit is None:
            break
        i, u, p, ab = hit
        nrm = Vector((-ab.y, ab.x, 0.0)).normalized()
        off = nrm.dot(Vector((p.x - path[i].x, p.y - path[i].y, 0.0)))
        if abs(off) < 0.25:
            if nrm.y < 0:
                nrm = -nrm                           # right on the line: behind them (not between them and the lens)
        elif off > 0:
            nrm = -nrm                               # else round the side of them the walk is already on
        w = Vector((p.x, p.y, 0.0)) + nrm * (clear + 0.1)
        w = Vector((*B._clear_of((w.x, w.y)), 0.0))
        path.insert(i + 1, w)
    return path


def split_walks(segs, radius=0.3):
    """Each walk of a cast person cut into legs round the main characters (detour)."""
    out = []
    for s in segs:
        if s["anim"] not in B.MOVE_ANIMS or (s["p1"] - s["p0"]).length < 0.3:
            out.append(s)
            continue
        path = detour(s["p0"], s["p1"], s["f0"], s["n"], radius)
        if len(path) < 3:
            out.append(s)
            continue
        lens = [(path[i + 1] - path[i]).length for i in range(len(path) - 1)]
        tot = sum(lens) or 1.0
        cuts = [0] + [round(s["n"] * sum(lens[:i + 1]) / tot) for i in range(len(lens))]
        cuts[-1] = s["n"]
        if min(cuts[i + 1] - cuts[i] for i in range(len(lens))) < 1:
            out.append(s)
            continue
        print(f"[cast] a walk goes round someone standing in its way: "
              f"{' -> '.join(f'({q.x:.1f}, {q.y:.1f})' for q in path)}")
        for i in range(len(lens)):
            out.append(dict(s, f0=s["f0"] + cuts[i], n=cuts[i + 1] - cuts[i], p0=path[i].copy(), p1=path[i + 1].copy(),
                            gone_after=s.get("gone_after") and i == len(lens) - 1, _mid=i < len(lens) - 1))
    return out


# --------------------------------------------------------------------------- people
def line_at(fr):
    """(seconds into its line, shot) while someone is saying this frame's shot's line, else (None, None)."""
    for si, shot in enumerate(B.SHOTS):
        f0 = B.shot_info[si]["f0"]
        if not (f0 <= fr < f0 + B.shot_info[si]["n"]) or not shot.get("line"):
            continue
        ts = (fr - f0) / B.FPS - float(shot.get("lead", B.AUDIO_LEAD))
        return (ts, shot) if 0 <= ts <= float(shot.get("talk", 0.0)) else (None, None)
    return None, None


def spans_of(shot):
    if shot.get("_spans") is None:
        shot["_spans"] = B.word_spans(shot) or False
    return shot["_spans"] or None


PARTY_DANCES = ("dance", "groove", "shimmy", "disco", "raise_roof", "hula", "penguin", "macarena")
TIP_DOWN = 1.45                                    # radians: a tipped-over thing lies (almost) on its side
GUEST_SKIP = {"sit", "lie_down", "kneel", "kneel_place", "jump", "spin", "dance", "fall", "float", "float_up", "land",
              "bow", "hug", "hug_you", "point",      # need a seat / partner / target, or move them about...
              "finger_poke", "loser_l"}                # ...or fingers
PERSON_VERBS = {"enter", "exit", "walk_to", "run_to", "sneak_to", "appear", "vanish", "hug", "trip", "fling", "grow",
                "shrink"}                          # what animate_person does itself
HUG_OFF, HUG_OFF_S = 0.75, 0.5                     # metres from her (x their size) after a hug, seconds for the step there
ARRIVE_EARLY = 0.25                                # seconds: a guest stands still this long before their first word
WALK_MAX = 4.0                                     # m/s: the fastest a late arrival is hurried in (a run)


def line_acts(who, f0, n, pos, present):
    """A guest's idle stretch cut at their own lines: each line plays its shot's action (laugh, think, a gesture...)
    and face, as hers does - before, a guest only moved on their events and stood idle through every line."""
    out, cur, end = [], f0, f0 + n

    def wait(a, b):                    # between their lines: idle - or, at a party, a dance a shot
        for si, shot in enumerate(B.SHOTS):
            s0, s1 = max(a, B.shot_info[si]["f0"]), min(b, B.shot_info[si]["f0"] + B.shot_info[si]["n"])
            if s1 > s0 and shot.get("party"):
                dance = PARTY_DANCES[(si + sum(map(ord, who))) % len(PARTY_DANCES)]   # each guest their own moves
                out.append(dict(f0=s0, n=s1 - s0, anim=dance if dance in B.ANIMS else "idle", p0=pos.copy(),
                                p1=pos.copy(), present=present))
                a = s1
        if b > a:
            out.append(dict(f0=a, n=b - a, anim="idle", p0=pos.copy(), p1=pos.copy(), present=present))

    for si, shot in enumerate(B.SHOTS):
        a0, a1 = B.shot_info[si]["f0"], B.shot_info[si]["f0"] + B.shot_info[si]["n"]
        if B.speaker_of(shot) != who or a1 <= cur or a0 >= end or shot.get("cutaway"):
            continue
        anim = shot.get("action", "idle")
        if anim not in B.ANIMS or anim in B.MOVE_ANIMS or anim in GUEST_SKIP:
            anim = "idle"
        a0, a1 = max(a0, cur), min(a1, end)
        if a0 > cur:
            wait(cur, a0)
        out.append(dict(f0=a0, n=a1 - a0, anim=anim, p0=pos.copy(), p1=pos.copy(), present=present, shot=si,
                        a={k: shot[k] for k in ("times",) if k in shot}, expr=shot.get("expression")))
        cur = a1
    if cur < end:
        wait(cur, end)
    return out


def first_word(who, f):
    """The first frame at or after f where `who` starts speaking (their shot's start + its lead), else None."""
    starts = [B.shot_info[si]["f0"] + round(float(s.get("lead", B.AUDIO_LEAD)) * B.FPS)
              for si, s in enumerate(B.SHOTS) if B.speaker_of(s) == who and s.get("line")]
    return min((x for x in starts if x >= f), default=None)


def talk_share(at, others):
    """How much of the way to her a guest turns while they talk: as much as still leaves a camera that sees their mouth.
    Someone at the front right of them, between them and that camera, sent it round to the back of their cheek (28 of 50
    guest shots of 2026-12-16 over 60 degrees from the lens: they didn't seem to say a word)."""
    for share in (B.TALK_TURN, 0.45, 0.25, 0.05, -0.15):
        yaw = B.lerp_angle(0.0, yaw_to(at, others[0]), share)
        for da in (0.0, 0.5, -0.5):                          # blender_build's cameras: 4 m away is "medium"
            cam = Vector((4.0 * math.sin(yaw + da), -4.0 * math.cos(yaw + da), 0.0))
            if not any(B.in_way(-cam, q - at - cam, 0.36) for q in others):
                return share
    return B.TALK_TURN


def facing(at, fr, share=None):
    """The way someone standing at `at` faces: turned part of the way from the camera to her."""
    return B.lerp_angle(0.0, yaw_to(at, her(fr)), B.TALK_TURN if share is None else share)


def off_her(was, at, f0, f1, gap, mine):
    """Where a guest steps to after a hug: `gap` from her on the side they're on (`at`), as near as it can be to the way they
    came from (`was`). In front of a picture or behind her only when nothing else is free; None when every way is blocked."""
    h = her(f0)
    others = [p for p in _people(f0, f1) if (p - h).length > 0.3]
    d, shown = was - h if (was - h).dot(at - h) > 0 else at - h, None
    for turn in (0.0, 0.4, -0.4, 0.8, -0.8, 1.3, -1.3):
        a = math.atan2(d.y, d.x) + turn
        q = h + Vector((math.cos(a), math.sin(a), 0.0)) * gap
        hid = abs(q.x - h.x) < 0.6 * gap
        if (q - h).dot(at - h) <= 0 or (hid and q.y < h.y) or _clash(q, 0.3, f0, f1, others, mine):
            continue                                 # through her to the other side, between her and the camera, taken
        if not hid and not blender_visuals.in_front(B.BOARD, q.x, q.y, 0.3, (h.x, h.y)):
            return q
        shown = shown or q
    return shown


def animate_person(who, info, side, model=None):
    """model: an imported person's (root, skeleton, bones_of() it, height in metres, size)."""
    look = dict(info.get("look") or {})
    if info.get("actor_model"):                      # a rigged actor: their own .blend, animated like a character
        from pathlib import Path
        R = B.VRoidRig(Path(info["actor_model"]), {"tail": False})   # no procedural tail (the model has its own, or none)
        print(f"[cast] {who}: rigged actor {Path(info['actor_model']).name}")
    elif model:
        R = B.ModelRig(*model[:4])
        print(f"[cast] {who}: an imported person, moved like everyone else")
    else:
        R = B.build_catgirl(look, cat=False)
    h = model[4] if model else max(0.5, min(1.6, float(info.get("height", 1.0))))
    R.shadow["r"] = 0.34 * h
    evs = event_frames(who)
    grows = growth(evs)
    first = evs[0][1].get("do") if evs else None
    present = not (first in ("enter", "appear") or (not evs and not info.get("start")))
    start, placed = info.get("start"), len(TAKEN)
    pos = Vector((*B.MARKS[start], 0.0)) if start in B.MARKS else spot({}, 1, side, 0.3, claim=False)
    if not present and first == "enter":
        # only a peek (claim=False): the enter event below picks - and claims - the same spot. Claiming here made
        # every arriving person collide with their own reservation and fall back to "no free spot".
        pos = offstage(spot(evs[0][1], evs[0][0], side, 0.3, claim=False), evs[0][1], side, evs[0][0], 0.3)
    yaw = yaw_to(pos, her(1))
    # segments: (f0, n, anim, p0, p1, y0, y1, extra) - gaps are idle, facing her
    segs, cur, scale_ev = [], 1, []
    for k, (f, e) in enumerate(evs):
        verb = e.get("do", "enter")
        f = max(f, cur)
        f_asked = f
        moving = verb in ("enter", "walk_to", "run_to", "sneak_to", "exit")
        if moving:
            if verb == "enter":
                p1 = spot(e, f, side, 0.3)
                p0 = pos if present else offstage(p1, e, side, f, 0.3)
            elif verb == "exit":
                p0, p1 = pos.copy(), offstage(pos, e, side, f, 0.3)
            else:
                p0, p1 = pos.copy(), spot(e, f, side, 0.3)
            anim = verb if verb in B.MOVE_ANIMS else ("run_to" if e.get("run") else "walk_to")
            dist = (p1 - p0).length
            n = dur_frames(e, verb, dist)
            talk = first_word(who, f) if verb != "exit" else None
            if talk is not None and f + n > talk - round(ARRIVE_EARLY * B.FPS):
                # still walking when their line starts = filmed from behind on their own words (production
                # 2026-12-10): set off earlier, then hurry, so they stand facing her by their first word
                deadline = talk - round(ARRIVE_EARLY * B.FPS)
                f = max(cur, deadline - n)
                n = max(deadline - f, round(dist / WALK_MAX * B.FPS), 1)
                if dist / (n / B.FPS) > 2.4 and anim == "walk_to":
                    anim = "run_to"
        if f > cur:
            segs += line_acts(who, cur, f - cur, pos, present)
            cur = f
        if moving:
            segs.append(dict(f0=f, n=n, anim=anim, p0=p0, p1=p1, present=True, gone_after=verb == "exit"))
            if verb == "enter":
                note_focus(f_asked, p1)
            pos, present = p1, verb != "exit"
        elif verb == "hug":
            # (blender_build HUG_*) to her screen-right side, then the hug until the end of that shot
            to = Vector((*B._clear_of((her(f).x + B.HUG_GAP, her(f).y + 0.08)), 0.0))
            si = next((i for i, x in enumerate(B.shot_info) if x["f0"] <= f < x["f0"] + x["n"]), None)
            while si is not None and si + 1 < len(B.SHOTS) and B.SHOTS[si + 1].get("hug") == who and not any(
                    x.get("who") == who for x in B.SHOTS[si + 1].get("events") or []):
                si += 1                            # she hugs to the end of her line: so do they
            end = B.shot_info[si]["f0"] + B.shot_info[si]["n"] if si is not None else f + 2 * B.FPS
            was = pos
            if (to - pos).length > 0.25:
                n = max(6, min((end - f) // 2, round((to - pos).length / 1.4 * B.FPS)))
                segs.append(dict(f0=f, n=n, anim="walk_to", p0=pos.copy(), p1=to, present=True))
                f, pos = f + n, to
            segs.append(dict(f0=f, n=max(1, end - f), anim="hug", p0=pos.copy(), p1=pos.copy(), present=True, a=e,
                             hug_yaw=-B.HUG_YAW))
            present = True
            # nobody walked them out again: a big head stayed in her face for as long as they stood there (2026-12-17)
            n = round(HUG_OFF_S * B.FPS)
            if end + n <= min(B.TOTAL, evs[k + 1][0] if k + 1 < len(evs) else B.TOTAL):
                to = off_her(was, pos, end, end + n, HUG_OFF * max(1.0, h), TAKEN[placed:])
                if to:
                    segs.append(dict(f0=end, n=n, anim="walk_to", p0=pos.copy(), p1=to, present=True, aside=True,
                                     expr=B.speaker_of(B.SHOTS[si + 1]) == who and B.SHOTS[si + 1].get("expression")))
                    TAKEN.append((to.copy(), 0.3))
                    pos = to
        elif verb == "trip":                      # flat on their face until the line ends, like her
            si = e["_si"]
            while si + 1 < len(B.SHOTS) and B.SHOTS[si].get("beat_group") is not None \
                    and B.SHOTS[si + 1].get("beat_group") == B.SHOTS[si]["beat_group"]:
                si += 1
            end = max(f + 1, B.shot_info[si]["f0"] + B.shot_info[si]["n"])
            segs.append(dict(f0=f, n=end - f, anim="trip", p0=pos.copy(), p1=pos.copy(), present=present, a=e,
                             expr=e.get("expression")))
        elif verb == "fling":                     # thrown across the room past her, flailing, and gone (Party chaos)
            n = dur_frames(e, verb)
            sgn = -1 if (e.get("from") or ("left" if side > 0 else "right")) == "left" else 1
            p0 = pos.copy() if present else her(f) + Vector((sgn * (OFF + 2.5), 0.8, 0.0))
            p1 = her(f) + Vector((-sgn * (OFF + 2.5), 1.6, 0.0))
            segs.append(dict(f0=f, n=n, anim="fall", p0=p0, p1=p1, present=True, gone_after=True, fling=True))
            pos, present = p1, False
        elif verb in ("appear", "vanish"):
            n = dur_frames(e, verb)
            if verb == "appear":
                pos = spot(e, f, side, 0.3) if not present else pos
            scale_ev.append((f, n, verb))
            segs.append(dict(f0=f, n=n, anim="idle", p0=pos.copy(), p1=pos.copy(), present=True,
                             gone_after=verb == "vanish"))
            present = verb == "appear"
        else:
            anim = verb if verb in B.ANIMS else "idle"
            n = dur_frames(e, verb)
            segs.append(dict(f0=f, n=n, anim=anim, p0=pos.copy(), p1=pos.copy(), present=present, a=e,
                             expr=e.get("expression")))
        cur = segs[-1]["f0"] + segs[-1]["n"]
    if cur <= B.TOTAL:
        segs += line_acts(who, cur, B.TOTAL - cur + 1, pos, present)
    segs = split_walks(segs)                      # round her and the co-stars, never through them
    for i, s in enumerate(segs):
        s.setdefault("a", {})
        s["prev_same"] = i > 0                 # the Smoother blends between actions
        s["next_same"] = i + 1 < len(segs)
        s["y0"] = yaw
        if s["anim"] in B.MOVE_ANIMS:
            yaw = yaw_to(s["p0"], s["p1"], yaw)
        if "hug_yaw" in s:
            yaw = s["hug_yaw"]
        s["y1"] = yaw
    B.carry_on([s for s in segs if "shot" in s])  # one line's action over its beats plays once
    B.set_falls(segs, lambda s: list(B.OBST) + [(p.x, p.y, 0.3) for p in _people(s["f0"], s["f0"] + s["n"])]
                + [(p.x, p.y, r_) for p, r_ in TAKEN if (p - s["p0"]).length > 0.3],
                lambda s: -1 if s["p0"].x > her(s["f0"]).x else 1)        # towards her: in the frame with her
    B.note_landings(segs, lambda s: s["present"])
    for s in segs:
        if s["anim"] == "trip" and "shot" not in s:
            note_focus(s["f0"], Vector((*(s["_trip"][2][3] if s["_trip"] else s["p0"][:2]), 0.0)))
    sm, was_down, fell = B.Smoother(), False, {}
    front = B.FRONT if isinstance(R, B.VRoidRig) else B.FRONT_BODY
    track = {}                                    # frame -> where they stand (the camera follows a speaking actor)
    yaws = {}                                     # frame -> which way they face (so the camera films their face)
    cuts = {i["f0"] for i in B.shot_info}
    turn, phase = blender_people.Turn(B.FPS), zlib.crc32(who.encode()) % 97 / 10      # (no two guests breathe in step)
    turned = True                                 # the first frame, and after a fall that ends with its shot
    for s in segs:
        if model:
            swap = {**blender_people.SWAP_ALL, **(blender_people.SWAP if R.high_head else {})}
            s["anim"] = swap.get(s["anim"], s["anim"])
        T = s["n"] / B.FPS
        settled = turned or not s["present"]
        turned = s["anim"] == "trip" or not s["present"] or s.get("gone_after")
        if s["anim"] in B.MOVE_ANIMS:
            s["y0"] = s["y1"]                     # (the walk's own turn took 0.25 s, half a circle too: Turn does it)
        share = B.TALK_TURN
        if "shot" in s:
            mid = s["f0"] + s["n"] // 2
            share = talk_share(s["p0"], [her(mid)] + [Vector((t_["loc"][mid].x, t_["loc"][mid].y, 0.0))
                               for w, t_ in B.TRACKS.items() if w != B.PRIMARY and mid in t_.get("loc", {})])
        for k in range(s["n"]):
            fr = s["f0"] + k
            if fr > B.TOTAL:
                break
            t = k / B.FPS
            p = B.default_pose()
            p["loc"] = s["p0"].copy()
            # turned only part of the way to her, like a co-star (B.TALK_TURN): facing her fully, their own camera had
            # her in its sight line and swung round to their back / a wall (production 2026-12-10)
            face = s["hug_yaw"] if "hug_yaw" in s else facing(s["p0"], fr, share)
            shot = next((x for x, i in zip(B.SHOTS, B.shot_info) if i["f0"] <= fr < i["f0"] + i["n"]), {})
            if B.speaker_of(shot) == who and shot.get("camera") == "pov" and "hug_yaw" not in s:
                face = yaw_to(s["p0"], B.pov_eyes(her(fr)), s["y0"])       # a POV video: they talk to you
            elif B.speaker_of(shot) == who and shot.get("camera") == "screen" and "hug_yaw" not in s:
                face = facing(s["p0"], fr, share / 2)      # the board's camera stays where it is: their face to it
            p["yaw"] = s["y0"] if s["anim"] in B.MOVE_ANIMS else face
            B.ANIMS[s["anim"]](p, t + s.get("_t0", 0.0), s.get("_T", T), s)
            if s.get("aside"):                    # a step back, not a walk: they keep facing her
                p["yaw"] = face
            B.windup(p, t, s)
            if model and s["anim"] == "hug":      # these people are taller than her: round her shoulders, not her face
                for c in ("raiseL", "raiseR", "rotL", "rotR", "elbowL", "elbowR"):
                    p[c] *= 0.5
            if model and s["anim"] == "think":    # ... and their heads smaller: her chin's height is their eyes'
                p["armR"] *= 0.56
                p["elbowR"] *= 0.9
            if s.get("fling"):                    # a high arc, spinning and rolling, flailing (a_fall's arms)
                u = min(1.0, t / max(T, 1e-3))
                p["loc"] = s["p0"].lerp(s["p1"], u) + Vector((0, 0, 1.3 * math.sin(u * math.pi)))
                p["yaw"] = s["y0"] + math.tau * 1.5 * u
                p["roll"] = 1.2 * math.sin(u * math.tau)
            # every beat used to start again from the way they last walked: 47-66 degrees back at each cut (2026-12-16)
            p["yaw"] = turn.step(p["yaw"], k == 0 or fr in cuts, settled and k == 0)
            B.apply_expression(p, s.get("expr") or B.ANIM_EXPR.get(s["anim"], "neutral"))
            B.line_hands(p, s)
            ts, ln = line_at(fr)
            mine = ln is not None and B.speaker_of(ln) == who
            # their mouth follows the real words too (it flapped on a steady rhythm), and while someone else talks
            # they look at them and nod now and then
            B.secondary(p, (fr - 1) / B.FPS + 1.7 + phase, ts if mine else None, spans_of(ln) if mine else None,
                        ln.get("mouth") if mine else None)
            B.glances(p, (fr - 1) / B.FPS, who, mine)
            if ln is not None and not mine:
                sp = B.TRACKS.get(B.speaker_of(ln), {}).get("loc", {}).get(fr)
                if sp is not None and s["anim"] not in B.MOVE_ANIMS and not p.get("pitch"):
                    B.look_toward(p, B.rel_angle(p, p["loc"], sp))
                if not p.get("pitch"):                    # (face down they don't nod along)
                    B.listening(p, ts, spans_of(ln), who)
            g = h * grow_mult(grows, fr)
            for f0, n, verb in scale_ev:
                if f0 <= fr < f0 + n:
                    u = (fr - f0) / n
                    # a vanish is counted from 1 (as for things): a one-frame vanish at a cutaway's end is gone on
                    # that frame instead of standing full size inside her
                    g = h * grow_mult(grows, fr) * (B.smooth(u) * (1 + 0.25 * math.sin(math.pi * u)) if verb == "appear"
                             else 1 - B.smooth(min(1.0, (fr - f0 + 1) / n)))
            if was_down and not p.get("pitch"):
                sm = B.Smoother()                 # on their feet at the cut, like her
            was_down = bool(p.get("pitch"))
            sm.apply(p, s)
            p["front"] = front * g
            visible = s["present"] or (s.get("gone_after") and k < s["n"] - 1)
            if not visible:
                p["loc"], g = AWAY.copy(), 0.0
            if isinstance(R, B.VRoidRig):
                B.hand_shapes(p, s["anim"], False)
                R.write(p, fr)
            else:
                B.write_pose(R, p, fr)
            track[fr] = p["loc"].copy()
            yaws[fr] = p.get("cam_yaw", p["yaw"])
            if "fall" in p and visible:
                fell[fr] = p["fall"]
            R.root.scale = (max(g, 1e-4),) * 3
            R.root.keyframe_insert("scale", frame=fr)
            R.shadow["r"] = 0.34 * max(g, 1e-4)
            if s["anim"] in B.MOVE_ANIMS and not visible:
                pass
    blender_keys.flush()
    if model:
        # (the beats of one line are one take, mostly with one camera: no cut)
        R.ease_hands({i["f0"] for was, x, i in zip([{}, *B.SHOTS], B.SHOTS, B.shot_info)
                      if x.get("beat_group") is None or x["beat_group"] != was.get("beat_group")}, B.TOTAL)
    for f, e in evs:
        if e.get("cutaway"):
            tgt = B.empty(f"cut_target_{who}", R.root, (0, 0, 1.0))
            CUT[e["_si"]] = {"target": tgt, "center": spot(e, f, side, 0.3, claim=False), "h": 1.6 * h, "r": 0.4,
                             "moving": e.get("do") in ("enter", "exit", "walk_to", "run_to")}
    last = AWAY.copy()                            # fill every frame so the camera can always find them
    for fr in range(1, B.TOTAL + 1):
        last = track.get(fr, last)
        track[fr] = last.copy()
    # the studio body has a big cartoon head (about twice hers): head shots pull back further so it fits the frame
    big_head = not isinstance(R, B.VRoidRig)
    B.CAST_TRACKS[who] = {"loc": track, "yaw": yaws, "fall": fell, "rig": R,
                          "cam_scale": model[3] * h / 1.55 if model else h if big_head else 1.0,
                          "head_dist": 1.6 if big_head else 1.0}
    print(f"[cast] {who}: person, {len(evs)} events, height {h:.2f}")


# --------------------------------------------------------------------------- an imported model's own animations
# what a verb / action plays from a rigged model's own clips (Quaternius "Animated Women Pack": Female_Idle,
# Female_Walk...; "Ultimate Modular Men": Idle, Walk, Wave, Interact...) - the first clip name that matches wins
CLIPS = {
    "idle": ["idle", "idle_neutral", "standing", "breathing"],
    "walk": ["walk", "walking"], "run": ["run", "running"],
    "wave": ["wave", "waving"], "clap": ["clapping", "clap"], "jump": ["jump"], "sit": ["sitting", "sit"],
    "angry": ["punch", "punch_right", "punch_left"], "point": ["interact", "idle_gun_pointing"],
    "celebrate": ["clapping", "wave", "jump"], "dance": ["clapping", "wave"], "laugh": ["clapping"],
    "talk": ["interact", "idle"],
}
MOVING = {"enter": "walk", "exit": "walk", "walk_to": "walk", "sneak_to": "walk", "run_to": "run", "crash_in": "run"}


def _clip_names(root):
    """{"idle": action, "walk": action...} - only the clips that came in with this model (p_model's "clips")."""
    names = next((list(o["clips"]) for o in [root] + list(root.children_recursive) if "clips" in o.keys()), [])
    out = {}
    for n in names:
        a = B.bpy.data.actions.get(n)
        if not a:
            continue
        key = n.split("|")[-1].lower()
        for pre in ("female_", "male_", "woman_", "man_", "character_", "armature_"):
            key = key[len(pre):] if key.startswith(pre) else key
        out.setdefault(key, a)
    return out


def play_clips(root, who, plan, seen_at):
    """A rigged imported model (an animated pack's person) plays its own clips: Idle when standing, Walk / Run
    while it moves, Wave / Clapping / Jump / Sitting... on those verbs - each clip repeated to fill exactly its frames
    (NLA strips). Without this Blender showed the file's first clip all video long (Mom clapping, the worker
    lying dead). Nothing happens for a model without a skeleton or clips."""
    arms = [o for o in root.children_recursive if o.type == "ARMATURE"]
    if not arms:
        return
    arm = arms[0]
    clips = _clip_names(root)
    if not clips:
        return

    def find(kind):
        for name in CLIPS.get(kind, []):
            if name in clips:
                return clips[name]
        return None
    idle = find("idle") or next(iter(clips.values()))
    want = {}                                        # frame -> clip
    for fr in range(1, B.TOTAL + 1):
        want[fr] = idle
    for si, shot in enumerate(B.SHOTS):              # they speak: a little "talking" clip if it has one
        if B.speaker_of(shot) == who and shot.get("line") and find("talk") not in (None, idle):
            f0 = B.shot_info[si]["f0"]
            for fr in range(f0, f0 + B.shot_info[si]["n"]):
                want[fr] = find("talk")
    for f, n, verb, p0, p1 in plan:                 # the verbs and actions given to them
        kind = MOVING.get(verb) or verb
        c = find(kind)
        if c:
            for fr in range(f, min(B.TOTAL, f + max(n, 1)) + 1):
                want[fr] = c
    prev = None
    for fr in range(2, B.TOTAL + 1):                # moving across the ground = walking, whatever the verb
        a, b_ = seen_at.get(fr - 1), seen_at.get(fr)
        if a is not None and b_ is not None and (a - b_).length * B.FPS > 0.4 and want[fr] is idle:
            want[fr] = find("walk") or idle
        prev = fr
    ad = arm.animation_data or arm.animation_data_create()
    ad.action = None
    for t in list(ad.nla_tracks):
        ad.nla_tracks.remove(t)
    track = ad.nla_tracks.new()
    runs, start = [], 1
    for fr in range(2, B.TOTAL + 2):
        if fr > B.TOTAL or want[fr] is not want[start]:
            runs.append((start, fr - 1, want[start]))
            start = fr
    for i, (a0, a1, act) in enumerate(runs):
        lo_, hi_ = act.frame_range
        clip_len = max(1.0, hi_ - lo_)
        try:
            st = track.strips.new(f"{who}_{i}", int(a0), act)
        except RuntimeError:
            continue
        try:
            if hasattr(st, "action_slot") and getattr(act, "slots", None) and st.action_slot is None:
                st.action_slot = act.slots[0]
        except Exception:
            pass
        st.repeat = max(0.05, (a1 - a0 + 1) / clip_len)
        st.extrapolation = "HOLD_FORWARD" if i == len(runs) - 1 else "NOTHING"
    print(f"[cast] {who}: plays its own clips ({', '.join(sorted({r[2].name.split('|')[-1] for r in runs}))})")


# --------------------------------------------------------------------------- a made model's own body motion
RISE = 0.8          # m: "it's rising!": still beside her in a medium shot
HOVER = 1.2         # a flying version that isn't crossing the sky (it appears, it comes in) stays this high up


def body_motion(root, d, tall, hover=HOVER, who=""):
    """What a Made 3D model that can move (def "motion", blocky_model.py's shape keys) does at a frame, or None:
    move(fr, loc) keys it and returns where the body is. A flyer's wings beat (about 3 times a second for a small
    bird, slower the bigger it is; the body sinks as they rise), a swimmer's tail sways."""
    flyer = (d or {}).get("motion") == "flyer"
    names = ("up", "down") if flyer else ("left", "right")
    keys = [o.data.shape_keys.key_blocks for o in root.children_recursive if o.type == "MESH" and o.data.shape_keys]
    keys = [k for k in keys if names[0] in k and names[1] in k]
    if not (d or {}).get("motion") or not keys:
        return None
    rate = max(0.7, (3.0 if flyer else 1.5) * min(1.0, 0.45 / max(tall, 0.01)) ** 0.5)

    phase = zlib.crc32(who.encode()) % 100 / 100 * math.tau      # two birds never beat in step

    def move(fr, loc):
        beat = math.sin((fr - 1) / B.FPS * rate * math.tau + phase)
        for kb in keys:
            for name, v in zip(names, ((1 + beat) / 2, (1 - beat) / 2)):
                kb[name].value = v
                kb[name].keyframe_insert("value", frame=fr)
        return Vector((loc.x, loc.y, max(0.0, max(hover, loc.z) - 0.08 * tall * beat))) if flyer else loc
    return move


# --------------------------------------------------------------------------- things
def debris(name, at, colors, f_hit, count=12):
    """Bits flying out where something crashes in (incl. glass)."""
    rng = random.Random(name)            # (hash() differs from run to run: a redone shot must match)
    for i in range(count):
        col = rng.choice(colors + ["#cfe8ff", "#cfe8ff"])
        s = rng.uniform(0.05, 0.14)
        o = B.prim("cube", f"debris_{name}{i}", tuple(AWAY), (s, s * rng.uniform(0.3, 1), s), color=col,
                   unlit=col == "#cfe8ff")
        v = Vector((rng.uniform(-3.5, 3.5), rng.uniform(-3.0, 0.5), rng.uniform(1.5, 4.5)))
        spin = Vector((rng.uniform(-9, 9), rng.uniform(-9, 9), rng.uniform(-9, 9)))
        start = at + Vector((rng.uniform(-0.4, 0.4), rng.uniform(-0.4, 0.2), rng.uniform(0.3, 1.0)))
        for fr in range(max(1, f_hit - 1), min(B.TOTAL, f_hit + round(1.6 * B.FPS)) + 1):
            t = (fr - f_hit) / B.FPS
            if t < 0:
                o.location, o.scale = AWAY, (1e-4,) * 3
            else:
                pz = start.z + v.z * t - 4.9 * t * t
                if pz < s:          # landed: stop where it hit the floor
                    t_land = (v.z + math.sqrt(max(0.0, v.z ** 2 + 19.6 * (start.z - s)))) / 9.8
                    t = t_land
                    pz = s
                o.location = (start.x + v.x * t, start.y + v.y * t, pz)
                o.rotation_euler = tuple(spin * t)
                o.scale = (s, s, s)
            o.keyframe_insert("location", frame=fr)
            o.keyframe_insert("rotation_euler", frame=fr)
            o.keyframe_insert("scale", frame=fr)


def measured(root):
    """(height, radius) of what was really built under `root` (at scale 1) - an imported / Made 3D model's listed
    width can be far off (a snow globe listed 5 cm tall and 30 cm wide got a 1.8 m black shadow at x6). None when
    nothing has geometry."""
    B.bpy.context.view_layer.update()
    inv = root.matrix_world.inverted()
    lo, hi = [1e9] * 3, [-1e9] * 3
    for o in root.children_recursive:
        if o.type != "MESH" or not o.data.vertices:
            continue
        m = inv @ o.matrix_world
        for c in o.bound_box:
            p = m @ Vector(c)
            for i in range(3):
                lo[i], hi[i] = min(lo[i], p[i]), max(hi[i], p[i])
    if hi[2] <= lo[2]:
        return None
    return hi[2] - max(0.0, lo[2]), max(0.05, max(abs(lo[0]), abs(hi[0]), abs(lo[1]), abs(hi[1])))


FLAT_W = 0.9


def front_spot(f, radius):
    """Where a thing that tips over stands: in front of her to the side, where nobody covers it, or None (also for a big one:
    half of it would be out of the picture). Her right first: it falls that way, so not onto her."""
    h = her(f)
    for dx in (1, -1) if radius <= 0.6 else ():
        c = h + Vector((dx * (0.3 + radius), -0.6, 0.0))      # (near her: it rolls on by about a metre)
        if all((c - p).length > r + radius + 0.1 for p, r in TAKEN) and all(math.hypot(c.x - x, c.y - y) > r + radius for x, y, r in B.OBST):
            TAKEN.append((c.copy(), radius))
            return c
    return None


def thing_size(who, info, height, radius, held, log=print):
    """How much bigger or smaller than its own `height` x `radius` (m) a thing is shown."""
    d = info.get("def")
    size = float(info.get("scale", 0) or 0) or min(1.0, 2.2 / max(radius, 0.01), 3.5 / max(height, 0.01))
    if not info.get("scale") and height * size < 0.55:     # tiny things (a pizza, a phone) are shown bigger
        # by its height alone a flat thing grew as wide as a table (a cake 1.5 m, 2027-01-01): at most FLAT_W wide
        size = max(size, min(0.55 / max(height, 0.01), FLAT_W / 2 / max(radius, 0.01)))
    strings = "balloon" in f"{who} {info.get('prop', '')}"      # balloons float above her hand on strings: full size
    if held and not info.get("scale") and not strings:
        # in her hand ("look at this cup"): hand-sized - the "show tiny things bigger" rule made it 5.5x. Measured on
        # its BIGGEST side (a wide globe, a long sign), and never the demo size: production 2026-12-07 had her hold a
        # 0.9 m "school building model" (held AND brought on beside her: the demo size won). The user: "catgirl
        # should not hold large objects ever"
        big = max(height, 2 * radius, 0.01)
        cap = HOLD_MAX_WRITING if (d or {}).get("sign") or info.get("magnifier") else HOLD_MAX
        size = min(cap, max(HOLD_MIN, big)) / big
        log(f"[cast] {who}: held - {big:.2f} m on its biggest side, shown at {big * size:.2f} m")
    if info.get("demo") and not info.get("scale") and not held:
        # a model of the thing she's talking about, beside her (a planet, a volcano, a bee): DEMO_H tall, whatever
        # its real size - a 1:1 Mars would fill the set, a 1:1 bee would be a speck
        import propgen
        least, grow = (ANIMAL_MIN, ANIMAL_GROW) if propgen.real_animal(d or {}) else (DEMO_MIN, DEMO_GROW)
        want = max(least, min(DEMO_H, height * grow))
        # (the floor was 0.2: a 15 m apartment block, the writer's "tiny apartment", stood 3 m tall in a hospital, 2026-12-08)
        size = max(0.03, min(6.0, want / max(height, 0.01), 0.6 / max(radius, 0.01) if height * 1.5 < radius else 99))
    if d and d.get("explainer") and not info.get("scale"):
        # an explainer object is a demonstration model beside her: about her height, whatever its real size
        size = max(0.25, min(4.0, 1.5 / max(height, 0.01), 1.3 / max(radius, 0.01)))
    return size


def mid_height(shots, cast, si, at):
    """How high the middle of the thing standing at the spot `at` ([x, y]) is in shot si (she points at it), or None:
    no thing there, a person, or no known size."""
    who = None
    for k, s in enumerate(shots[:si + 1]):
        for e in s.get("events") or []:
            if e.get("to") == at and e.get("do") in ("appear", "enter", "crash_in", "fall"):
                who = e.get("who")
            elif e.get("who") == who and k < si and (e.get("to") or e.get("do") in (
                    "vanish", "exit", "fly_by", "fling", "hold")):
                who = None
    info = cast.get(who) or {}
    d = info.get("def") or {}
    if info.get("type") == "person" or info.get("actor") or d.get("person") or d.get("nothing") or not d.get("height"):
        return None
    held = info.get("held") or any(e.get("who") == who and e.get("do") == "hold" for s in shots for e in s.get("events") or [])
    h = float(d["height"])
    up = HOVER if d.get("motion") == "flyer" else 0.0
    h *= math.prod(grow_factor(e) for s in shots[:si + 1] for e in s.get("events") or []
                   if e.get("who") == who and e.get("do") in ("grow", "shrink"))
    return up + h / 2 * thing_size(who, info, float(d["height"]), float(d.get("radius", 0.8)), held, log=lambda *_: None)


def take_off(p0, f, n, r, cam):
    """Where a thing that stands at p0 flies off to: up and out of the picture on its own side of her, clear of everyone
    and of the camera."""
    sgn = 1 if p0.x >= her(f).x else -1
    ways = [p0 + Vector((sgn * x, y, 3.0)) for x, y in ((OFF + 3, 1.5), (OFF, OFF), (1.5, OFF + 3), (OFF + 3, -1.5))]
    busy = _people(f, min(B.TOTAL, f + n))
    if cam in B.LENS_LOOK:                       # (the other cameras stand straight in front of her)
        busy.append(her(f) + Vector((*B.LENS_LOOK[cam][0], 0.0)) * B.TRACKS[B.PRIMARY]["cam_scale"])
    return next((p for p in ways if all(_seg_dist(q, p0, p) > r + PERSON_R for q in busy)), ways[0])


THING_TURNS = {"enter", "walk_to", "run_to", "sneak_to", "exit", "crash_in", "fly_by", "fling", "spin"}      # verbs with a direction of their own


def whole_body(who, fr, walking):
    """(lean forward, roll sideways, height x) of a person without a skeleton: they breathe and shift their weight, rock
    from foot to foot as they walk, and lean into the words they stress when it's their line."""
    t = (fr - 1) / B.FPS + zlib.crc32(who.encode()) % 97 / 7
    if walking:
        return 0.04, 0.06 * math.sin(t * 9.0), 1 - 0.012 * abs(math.sin(t * 9.0))
    lean, (ts, shot) = 0.012 * B.wob(t, 0.8), line_at(fr)
    if shot is not None and B.speaker_of(shot) == who:
        lean += 0.05 * B.beat_at(B.stress_beats(spans_of(shot) or ()), ts) + 0.015 * math.sin(ts * 7)
    return lean, 0.018 * B.wob(t, 0.6, 1.0), 1 + 0.006 * math.sin(t * 2.3)


def animate_thing(who, info, side):
    d = info.get("def")
    if d and d.get("nothing"):
        # "not one real thing" (propwords.not_a_thing / propgen.is_real): nothing is shown. It used to get
        # make_thing's 1 m stand-in cube, and its 0 m height made it x55: a 55 m purple-and-green slab over the park
        # for the rest of the video (production, 2026-12-15, "+tiny enter")
        print(f"[cast] {who}: nothing to show")
        return
    root = B.blender_sets.make_thing(who, info.get("prop", who), d, B.types.SimpleNamespace(
        prim=B.prim, empty=B.empty, mat=B.mat, add_fog=B.add_fog, hexcol=B.hexcol, FOG=B.FOG,
        setup_world=B.setup_world, add_sun=B.add_sun, scene=B.scene))
    radius = float((d or {}).get("radius", 0.8))
    height = float((d or {}).get("height", 1.0))
    try:
        got = measured(root) if d and (d.get("model") or d.get("parts")) else None
    except Exception:
        got = None
    if got and got[0] > 0.01:
        height, radius = got
    held_ever = info.get("held") or any(e.get("do") == "hold" for _f, e in event_frames(who))
    strings = "balloon" in f"{who} {info.get('prop', '')}"      # balloons float above her hand on strings: full size
    if (d or {}).get("person"):
        FACES[who] = root
    if (d or {}).get("person") or info.get("actor"):
        info.pop("demo", None)              # a person played by a model is never a demo thing: a speaking business
        #                                     man came out 0.9 m tall in the background (production, 2026-12-07)
    off = next((e["takes_off"] for _f, e in event_frames(who) if e.get("takes_off") in STOOD), None)
    size = STOOD[off][3] if off else thing_size(who, info, height, radius, held_ever)     # (no jump in size as it takes off)
    r = radius * size
    person = bool((d or {}).get("person") or info.get("actor")) and not (d or {}).get("still")
    arm = next((o for o in root.children_recursive if o.type == "ARMATURE"), None) if person else None
    bones = blender_people.bones_of(arm.data.bones.keys()) if arm else None
    if bones and all(e.get("do", "enter") in PERSON_VERBS or e["do"] in B.ANIMS for _f, e in event_frames(who)):
        return animate_person(who, info, side, (root, arm, bones, height, size))
    shadow = B.make_shadow(max(0.2, r * 0.8), f"shadow_{who}")
    colors = [p.get("color", "#888888") for p in (d or {}).get("parts", [])][:4] or ["#888888"]
    evs = event_frames(who)
    grows = growth(evs)
    first = evs[0][1].get("do") if evs else None
    start = info.get("start")
    present = bool(start) or (evs and first not in ("enter", "crash_in", "fall", "fly_by", "fling", "appear", "hold"))
    first_at = Vector((*B.MARKS[start], 0.0)) if start in B.MARKS else (first == "tip_over" and front_spot(1, r)) or spot({}, 1, side, r, claim=False)
    pos = first_at.copy()
    yaw = 0.0
    # build a per-frame track: (loc, yaw, tilt, scale)
    cur = 1
    plan, cut_plan, holds, drops, took = [], [], [], set(), {}       # took: the frames it takes off at -> its yaw, how grown
    there = set()                         # from these frames on a mystery's object or a building has its own shot (cut_close): it stands there, no pop-in
    for f, e in evs:
        verb = e.get("do", "enter")
        f = max(f, cur)
        ahead = front_spot(f, r) if verb in ("appear", "enter", "crash_in", "fall") and not e.get("cutaway") and any(
            e2.get("do") == "tip_over" for f2, e2 in evs if f2 > f) else None
        if ahead is not None:                     # it tips over later on: where that is seen
            tgt = ahead
        elif verb in ("appear", "enter", "crash_in", "fall") and isinstance(e.get("to"), (list, tuple)) \
                and len(e["to"]) >= 2:
            # a spot the director chose is checked for everything, not only demo things: an actor's dragon (not a
            # demo) took its spot 1.15 m beside her unchecked, with a 2.2 m radius
            f_end = next((f2 for f2, e2 in evs if f2 > f and e2.get("do") in ("vanish", "exit", "hold", "fly_by")), B.TOTAL)
            tgt = demo_spot(who, e, f, f_end, act_r(info) if info.get("act") else r, bool(info.get("act")))
        else:
            tgt = spot(e, f, side, r) if (verb in ("enter", "crash_in", "fall", "appear") or e.get("to"))                 else pos.copy()
        at, yaw0, scales, _s = STOOD.get(e.get("takes_off")) or ({}, {}, {}, 0)
        while scales.get(f, 0) > 1e-3 and f < B.TOTAL:       # the standing one is still arriving: never two at once
            f += 1
        at = at.get(max(1, f - 1)) or (pos if present and not (plan and plan[-1][2] == "hold") else None)
        if verb == "fly_by" and at and at.z > -10 and not e.get("cutaway"):     # (AWAY is far below the floor)
            # it stands on stage: it flies up from there (it vanished, and half a second later crossed from the other side)
            p0, took[f] = at.copy(), (yaw0.get(max(1, f - 1)), scales.get(max(1, f - 1), size) / size)
            p1 = take_off(p0, f, dur_frames(e, verb), r, B.SHOTS[e["_si"]].get("camera"))
        elif verb == "fling":                     # thrown from beside her across the room (Party chaos); physics
            frm = e.get("from") or ("left" if side > 0 else "right")      # (blender_physics) takes it from there
            sgn = -1 if frm == "left" else 1
            p0 = her(f) + Vector((sgn * 0.9, 0.3, 1.1))
            p1 = her(f) + Vector((-sgn * 3.5, 1.4, 0.8))
        elif verb == "fly_by":
            frm = e.get("from") or ("left" if side > 0 else "right")
            sgn = -1 if frm == "left" else 1
            p0 = her(f) + Vector((sgn * (OFF + 3), 2.5, 2.4))
            p1 = her(f) + Vector((-sgn * (OFF + 3), 2.5, 2.4))
            if e.get("cutaway"):     # the whole shot is about it: a short pass the camera can follow up close
                p0 = her(f) + Vector((sgn * 2.2, 1.0, 1.7))
                p1 = her(f) + Vector((-sgn * 2.2, 1.0, 1.7))
        elif verb in ("enter", "crash_in"):
            p0 = offstage(tgt, e, side, f, r) if not present else pos.copy()
            if verb == "crash_in" and not present:
                p0 = tgt + (offstage(tgt, e, side, f, r) - tgt) * 1.6 + Vector((0, 0, 0.6))
            p1 = tgt
        elif verb == "fall":
            p0, p1 = tgt + Vector((0, 0, 9.0)), tgt
            if e.get("dropped"):                # out of her right hand as she trips (blender_build._drop_held)
                p0 = her(f) + Vector((-0.3, -0.35, 0.9))
                drops.add(f)
        elif verb == "rise":                    # lifts off and stays up there
            p0, p1 = pos.copy(), Vector((pos.x, pos.y, max(pos.z, RISE)))
        elif verb == "exit":
            p0, p1 = pos.copy(), offstage(pos, e, side, f, r)
        elif verb == "hold":                    # in her hand from now on (a constraint does the following)
            p0 = p1 = pos.copy()
            holds.append(f)
        else:
            p0, p1 = pos.copy(), tgt
        n = dur_frames(e, verb, (p1 - p0).length)
        if verb == "hold":
            n = 1
        if e.get("cutaway") and verb in ("appear", "show"):
            n = max(1, round(0.3 * B.FPS))
            if B.SHOTS[e["_si"]].get("cut_close"):
                there.add(f)
        if e.get("cutaway") and verb == "fly_by":       # take the whole shot to cross
            n = max(n, e["_end"] - f + 1)
        plan.append((f, n, verb, p0, p1))
        if e.get("cutaway"):
            cut_plan.append((e["_si"], verb, p0, p1))
        cur = f + n
        pos = p1
        present = verb not in ("vanish", "exit", "fly_by", "fling")
    # walk the timeline
    pos, present, yaw = first_at.copy(), \
        bool(start) or (evs and first not in ("enter", "crash_in", "fall", "fly_by", "fling", "appear", "hold")), 0.0
    pi = 0
    down = 0.0                            # tipped over (tip_over): it stays lying on its side
    seen_at, seen_yaw, seen_size = {}, {}, {}        # where it is each frame (a speaking imported person needs a camera track)
    # (a cutaway's camera frames the spot itself: no hovering out of it)
    move = body_motion(root, d, height * size, 0.0 if any(c[1] != "fly_by" for c in cut_plan) or any(
                           e.get("takes_off") for _f, e in evs) else HOVER,
                       who)
    turn, cuts, was = blender_people.Turn(B.FPS), {i["f0"] for i in B.shot_info}, None
    for fr in range(1, B.TOTAL + 1):
        while pi < len(plan) and fr >= plan[pi][0] + plan[pi][1] + (round(0.6 * B.FPS) if plan[pi][2] == "crash_in" else 0):
            f, n, verb, p0, p1 = plan[pi]
            pos = p1.copy()
            if verb in ("enter", "crash_in", "fly_by", "exit") and (p1 - p0).length > 1e-3:
                yaw = yaw_to(p0, p1, yaw)
            present = verb not in ("vanish", "exit", "fly_by", "fling")
            if verb == "tip_over":
                down = TIP_DOWN
            pi += 1
        loc, sc, tilt, ry = pos.copy(), 1.0, 0.0, yaw
        roll = down
        vis = present
        if pi < len(plan) and fr >= plan[pi][0]:
            f, n, verb, p0, p1 = plan[pi]
            u = min(1.0, (fr - f) / n)
            vis = True
            travel = yaw_to(p0, p1, yaw) if (p1 - p0).length > 1e-3 else yaw
            if verb in ("enter", "walk_to", "run_to", "sneak_to"):
                loc, ry = p0.lerp(p1, ease_out(u)), travel
            elif verb == "rise":
                loc = p0.lerp(p1, B.smooth(u))
            elif verb == "exit":
                loc, ry = p0.lerp(p1, ease_in(u)), travel
            elif verb == "crash_in":
                if fr < f + n:
                    loc, ry = p0.lerp(p1, u ** 1.3), travel
                    loc.z = p0.z * (1 - u)
                else:          # skid, rock and settle after the hit
                    w = (fr - f - n) / B.FPS
                    loc, ry = p1.copy(), travel + 0.35 * math.exp(-4 * w) * math.sin(w * 18)
                    tilt = 0.25 * math.exp(-5 * w) * math.sin(w * 22)
            elif verb == "fall":
                loc = p0.lerp(p1, ease_in(u))
                if u >= 1:
                    loc = p1.copy()
            elif verb == "fling":           # a high arc, tumbling end over end
                loc, ry = p0.lerp(p1, u), travel + math.tau * 1.5 * u
                loc.z += 1.1 * math.sin(u * math.pi)
                tilt = math.tau * 2.0 * u
            elif verb == "tip_over":        # falls onto its side, bounces once, stays down
                roll = TIP_DOWN * (ease_in(min(1.0, u / 0.75)) if u < 0.75 else 1 - 0.12 * math.sin((u - 0.75) / 0.25 * math.pi))
            elif verb == "fly_by" and f in took:       # up first, then away faster and faster, turning as it goes
                a, go, sc = yaw if took[f][0] is None else took[f][0], ease_in(u), took[f][1]
                loc = Vector((lerp(p0.x, p1.x, go), lerp(p0.y, p1.y, go), lerp(p0.z, p1.z, ease_out(u))))
                ry = a + ((travel - a + math.pi) % math.tau - math.pi) * B.smooth(min(1.0, u / 0.25))
                tilt = -0.25 * math.sin(u * math.pi)
            elif verb == "fly_by":
                loc, ry = p0.lerp(p1, u), travel
                loc.z += 0.3 * math.sin(u * math.pi * 4)
                tilt = 0.15 * math.sin(u * math.pi * 2)
            elif verb == "appear":
                loc = p1.copy()
                sc = 1.0 if f in there else B.smooth(u) * (1 + 0.3 * math.sin(math.pi * u))
            elif verb == "vanish":      # counted from 1: a one-frame vanish (a cutaway's end) is gone on that frame,
                sc = 1 - B.smooth(min(1.0, (fr - f + 1) / n))      # not drawn full size inside her for one frame
            elif verb == "bounce":
                loc.z += abs(math.sin(u * math.pi * 3)) * 0.6 * (1 - u)
            elif verb == "spin":
                ry = yaw + math.tau * B.smooth(u)
            elif verb == "shake":
                loc.x += 0.06 * math.sin(u * 90) * (1 - u)
                tilt = 0.08 * math.sin(u * 70) * (1 - u)
            elif verb in B.ANIMS:      # a person's verb given to a thing: just wobble a little
                tilt = 0.1 * math.sin(u * math.pi * 4) * (1 - u)
        sc *= grow_mult(grows, fr)
        alive = 1.0
        if person and vis:
            now = (pi, pi < len(plan) and fr >= plan[pi][0])
            if not (now[1] and plan[pi][2] in THING_TURNS):         # they stood the way they had walked in, side-on
                ry = facing(loc, fr)
            ry = turn.step(ry, now != was or fr in cuts, was is None)
            was = now
            if not arm:                    # no skeleton (a statue of a person): only the whole body can move
                lean, roll_, alive = whole_body(who, fr, now[1] and (p1 - p0).length > 0.3)
                tilt, roll = tilt + lean, roll + roll_
        elif not vis:
            was = None
        if not vis:
            loc, sc = AWAY.copy(), 0.0
        elif move:
            loc = move(fr, loc)
        root.location = loc
        root.rotation_euler = (tilt, roll, ry)
        root.scale = (max(sc * size, 1e-4),) * 2 + (max(sc * size * alive, 1e-4),)
        seen_at[fr], seen_yaw[fr], seen_size[fr] = loc.copy(), ry, sc * size
        for path in ("location", "rotation_euler", "scale"):
            root.keyframe_insert(path, frame=fr)
        shadow["r"] = max(0.2, r * 0.8) * max(sc, 1e-4)
        B.write_shadow(shadow, loc if vis else AWAY, fr, base_z=0.0 if vis else AWAY.z)
    STOOD[who] = (seen_at, seen_yaw, seen_size, size)
    # what it really looks like on screen: a sprite's drawn height and width, else the shape's size
    if d and d.get("sprite") and (not d.get("parts") or d.get("complex")):     # shown as its 2D sprite
        asp = float(d.get("sprite_aspect", 1.0))
        hs = max(0.2, min(6.0, height))
        if d.get("width"):
            hs = max(0.2, min(hs, float(d["width"]) * 1.15 / asp))
        vis_h, vis_w = hs * size, hs * asp * size
    else:
        vis_h, vis_w = height * size, 2 * r
    for k, (f, n, verb, p0, p1) in enumerate(plan):      # 🎳 thrown / knocked over: Blender's own physics finishes it
        if verb in ("fling", "tip_over"):
            import blender_physics
            hold = (plan[k + 1][0] - 1) if k + 1 < len(plan) else B.TOTAL
            blender_physics.add(root, f, hold, B.FPS, (size,) * 3, shadow, B.write_shadow,
                                launch_at=f + max(blender_physics.LAUNCH, round(0.62 * n)) if verb == "tip_over" else None)   # past ~55°: a box falls over (at 30° it rocked back up)
    if holds:
        pet = (d or {}).get("pet")
        attach_to_hand(root, shadow, holds, [f for f, e in evs if e.get("do") != "hold"],
                       1.0 if strings else size * (PET_HELD if pet else 1.0),
                       sink=0.55 * height * size if pet else 0.0 if strings or info.get("magnifier") else hold_sink(height * size, r),
                       ahead=None if pet else back_of(root) * size + HOLD_AHEAD, yaws=seen_yaw)
    play_clips(root, who, plan, seen_at)
    if any(B.speaker_of(sh) == who and sh.get("line") for sh in B.SHOTS):
        # a person played by an imported model (it moves as a whole) who has lines: the camera frames them when
        # they speak, like a cast person with the studio body (it stayed on her - the speaker was cut off)
        h_vis = max(0.3, height * size)
        aims = B.types.SimpleNamespace(aim_head=B.empty(f"aim_head_{who}", root, (0, 0, h_vis * 0.9 / size)),
                                       aim_body=B.empty(f"aim_body_{who}", root, (0, 0, h_vis * 0.55 / size)),
                                       # the waist-up talking shot aims here (without it the camera fell back to the
                                       # head and centred it: half the frame empty sky above a worker, 2026-12-08)
                                       aim_chest=B.empty(f"aim_chest_{who}", root, (0, 0, h_vis * 0.72 / size)))
        B.CAST_TRACKS[who] = {"loc": seen_at, "yaw": seen_yaw, "rig": aims, "cam_scale": h_vis / 1.55,
                              "head_dist": 1.0}
        print(f"[cast] {who}: the camera frames them when they speak")
    elif info.get("type") == "person" or (d or {}).get("person"):
        SILENT[who] = {"loc": seen_at, "rig": B.types.SimpleNamespace(aim_body=B.empty(f"aim_body_{who}", root, (0, 0, height * 0.55)))}
    for si, verb, p0, p1 in cut_plan:
        tgt = B.empty(f"cut_target_{who}", root, (0, 0, max(0.05, vis_h / size / 2)))
        CUT[si] = {"target": tgt, "center": (p0 + p1) / 2 if verb == "fly_by" else p1.copy(),
                   "h": vis_h, "w": vis_w, "r": r, "verb": verb,
                   "moving": verb in ("fly_by", "fall", "crash_in", "enter")}
    if d and d.get("explainer"):
        explain_moves(who, root, d, size, plan)
    if info.get("demo") or info.get("place_sign"):      # a demo model / a place sign: framed with her
        demo_focus(plan)
    if info.get("demo") and B.EP.get("pickup_rings") and not info.get("place_sign") and not info.get("act") and not holds:
        # (never on something she holds: the ring and its name tag sat round her head in a close-up)
        try:
            pickup_ring(who, info, root, radius, size)
        except Exception as ex:
            print(f"[cast] {who}: no pickup ring ({ex})")
    for f, n, verb, p0, p1 in plan:
        if verb == "crash_in":
            debris(who, p1, colors, f + n)
        if verb in ("enter", "crash_in", "fall", "appear", "bounce", "spin", "shake") and f not in drops:
            note_focus(f, p1)
    print(f"[cast] {who}: thing ({'AI prop' if d else info.get('prop', '?')}), {len(evs)} events, size x{size:.2f}")


# --------------------------------------------------------------------------- explainer objects
def _stem(w):
    return re.sub(r"[^a-z0-9]+", "", str(w).lower())


def _word_match(spoken, want):
    """'lifts' ~ 'lift', 'flaps' ~ 'flap', 'filling' ~ 'fill' (not 'a' ~ 'an')."""
    if not spoken or not want:
        return False
    if spoken == want:
        return True
    k = max(4, len(want) - 2)
    return len(spoken) >= 4 and len(want) >= 3 and (spoken.startswith(want[:k]) or want.startswith(spoken[:k]))


def word_frames(si):
    """[(word, frame)] for a shot's English words, at the moment each is said (shot "word_t" from the voice's word
    times; a translated video spreads the English words over the speech, since only it was timed)."""
    shot = B.SHOTS[si]
    f0, n = B.shot_info[si]["f0"], B.shot_info[si]["n"]
    lead, talk = float(shot.get("lead", 0) or 0), float(shot.get("talk", 0) or 0)
    words = str(shot.get("line_src") or shot.get("line") or "").split()
    if not words:
        return []
    wt = shot.get("word_t")
    if shot.get("line_src") or not (isinstance(wt, list) and len(wt) == len(words)):
        wt = [talk * k / len(words) for k in range(len(words))]
    return [(_stem(w), min(f0 + n - 1, f0 + round((lead + float(t)) * B.FPS))) for w, t in zip(words, wt)]


def move_frames(moves, said, t_on, spare):
    """[(frame, move)] in time order: when each move starts, from the words `said` [(stem, frame, shot index)]. A move with
    a "shot" listens only in that shot, a "strict" one whose word is never said doesn't play (the next turn of its part
    makes up for it, else the scale would tip 32 degrees from level); any other plays at `spare`, one after another."""
    sched, owed = [], {}
    for mv in moves:
        word, shot, part = _stem(mv.get("word", "")), mv.get("shot"), mv.get("part")
        here = [(w, fr) for w, fr, si in said if shot in (None, si) and _word_match(w, word)]
        # (a strict one is a word of the line itself: "thirty" isn't the "thirsty" before it)
        hit = next((fr for w, fr in here if mv.get("strict") and w == word), here[0][1] if here else None)
        if hit is None and mv.get("strict"):
            if mv["do"] == "turn":
                owed[part] = owed.get(part, 0) + mv["amount"]
            continue
        if hit is None:
            hit = spare
            spare += round(0.8 * B.FPS)
        if part in owed and mv["do"] == "turn":
            mv = dict(mv, amount=mv["amount"] + owed.pop(part))
        sched.append((max(hit, t_on + 1), mv))
    return sorted(sched, key=lambda x: x[0])


def explain_moves(who, root, d, size, plan):
    """Animate an explainer object's parts (blender_sets.p_explainer): each move plays when its word is said while
    the object is on stage (moves whose word never comes play one after another in its first shot), and the part
    stays where the move left it. The cover comes off at the first shot that shows it open. Also tells the cameras
    what to frame: the object beside her (FOCUS), or one part close up (CUT)."""
    info = B.blender_sets.EXPLAIN.get(root.name)
    if not info:
        return
    on = [(f, f + n) for f, n, verb, p0, p1 in plan if verb in ("appear", "enter", "fall", "crash_in")]
    off = [f for f, n, verb, p0, p1 in plan if verb in ("vanish", "exit")]
    if not on:
        return
    t_on = on[0][0]
    t_off = min([f for f in off if f > t_on] + [B.TOTAL + 1])
    where = next(p1 for f, n, verb, p0, p1 in plan if verb in ("appear", "enter", "fall", "crash_in"))
    shown = [si for si, s in enumerate(B.SHOTS) if (s.get("show") or {}).get("who") == who
             and t_on <= B.shot_info[si]["f0"] + B.shot_info[si]["n"] - 1 and B.shot_info[si]["f0"] < t_off]
    # when each move starts
    said = [(w, fr, si) for si in range(len(B.SHOTS)) for w, fr in word_frames(si) if t_on <= fr < t_off]
    first = shown[0] if shown else None
    spare = (B.shot_info[first]["f0"] + round(float(B.SHOTS[first].get("lead", 0) or 0) * B.FPS)) if first is not None \
        else t_on + 2
    moves = [mv for mv in d.get("moves") or [] if mv.get("part") in info["groups"]]
    sched = move_frames(moves, said, t_on, spare)
    for k in {mv["shot"] for mv in moves if mv.get("strict") and mv["shot"] >= 0}:      # (review.act_issues)
        B.shot_info[k]["act"] = any(mv.get("shot") == k for _, mv in sched)
    if ((B.EP.get("cast") or {}).get(who) or {}).get("act"):
        ACTS.append((root, t_on, t_off))
    if d.get("stock") in ("number_row", "shirt_row") and where.x < her(t_on).x:       # it runs away from her on her left too
        for e, _ in info["groups"].values():
            e.location.x = -e.location.x
        if "body" in info["groups"]:                                   # (the rail slants the other way)
            info["groups"]["body"][0].scale.x = -1
    dur = max(2, round(0.7 * B.FPS))
    # the cut-open view: the cover comes away at the first shot that asks for it open
    opens = [B.shot_info[si]["f0"] for si in shown if (B.SHOTS[si].get("show") or {}).get("open")]
    t_open = opens[0] if opens else None
    for name, (e, box) in info["groups"].items():
        mine = [(t0, mv) for t0, mv in sched if mv["part"] == name]
        planned = [mv for _, mv in mine] or [mv for mv in moves if mv["part"] == name]   # (none played: it rests at its start)
        if not planned:
            continue
        base_loc = e.location.copy()
        lv = [mv for mv in planned if mv.get("do") in ("fill", "drain")]
        level0 = lv[0].get("start", 0.15 if lv[0]["do"] == "fill" else 1.0) if lv else 1.0
        for fr in range(1, B.TOTAL + 1):
            rot, offv, sc, level = [0.0, 0.0, 0.0], Vector((0.0, 0.0, 0.0)), 1.0, level0
            for t0, mv in mine:
                if fr < t0:
                    break
                do, amt = mv.get("do"), float(mv.get("amount", 0) or 0)
                ax = "xyz".index(mv.get("axis", "z")) if mv.get("axis", "z") in "xyz" else 2
                u = min(1.0, (fr - t0) / dur)
                ease = B.smooth(u)
                if do == "turn":
                    rot[ax] += math.radians(amt) * ease
                elif do == "slide":
                    dv = mv.get("dir") or [0, 0, 1]
                    offv += Vector((float(dv[0]), float(dv[1]), float(dv[2]))) * ease
                elif do == "spin":
                    secs = min(fr - t0, round(float(mv.get("seconds", 2.5)) * B.FPS)) / B.FPS
                    rot[ax] += math.tau * (amt or 1.0) * secs
                elif do in ("fill", "drain"):
                    level = level + (max(0.02, min(1.0, amt)) - level) * ease
                elif do == "pulse":
                    times = max(1, int(mv.get("times", 2) or 2))
                    span = dur * times
                    if fr - t0 < span:
                        sc *= 1.0 + 0.22 * math.sin(math.pi * ((fr - t0) % dur) / dur)
                elif do == "shake":
                    if fr - t0 < dur * 2:
                        offv.x += 0.03 * math.sin((fr - t0) * 2.3) * (1 - (fr - t0) / (dur * 2))
            e.location = base_loc + offv
            e.rotation_euler = rot
            e.scale = (sc, sc, max(1e-3, sc * level))
            for path in ("location", "rotation_euler", "scale"):
                e.keyframe_insert(path, frame=fr)
    if info["cover"] and t_open:
        ce, _ = info["cover"]
        base = ce.location.copy()
        n_open = max(2, round(0.5 * B.FPS))
        for fr in (1, t_open - 1, *range(t_open, t_open + n_open + 1)):
            if fr < 1:
                continue
            u = min(1.0, max(0.0, (fr - t_open) / n_open))
            ce.location = base + Vector((0.0, -0.6 * B.smooth(u), 0.15 * math.sin(math.pi * u)))
            ce.scale = (max(1e-3, 1 - B.smooth(u)),) * 3
            ce.keyframe_insert("location", frame=fr)
            ce.keyframe_insert("scale", frame=fr)
    # a drawn picture while it's closed: it swaps for the cut-away model when it opens (never opened = the picture)
    if info.get("closed") is not None:
        pic, dia = info["closed"], info["diagram"]
        n_sw = max(2, round(0.35 * B.FPS))
        keys = [(1, 1.0)]
        if t_open:
            keys += [(t_open - 1, 1.0)] + [(t_open + k, 1.0 - k / n_sw) for k in range(1, n_sw + 1)]
        for fr, v in keys:
            if fr < 1:
                continue
            pic.scale = (max(1e-3, v),) * 3
            dia.scale = (max(1e-3, 1.0 - v),) * 3
            pic.keyframe_insert("scale", frame=fr)
            dia.keyframe_insert("scale", frame=fr)
    # cameras: the object beside her, or a part close up
    for si in shown:
        part = (B.SHOTS[si].get("show") or {}).get("part")
        if part and part in info["groups"]:
            lo, hi = info["groups"][part][1]
            mid = Vector([(a + b) / 2 for a, b in zip(lo, hi)])
            tgt = B.empty(f"part_target_{who}_{si}", root, tuple(mid))
            ext = max(hi[0] - lo[0], hi[1] - lo[1])
            CUT[si] = {"target": tgt, "center": where + Vector((mid.x * size, mid.y * size, 0.0)),
                       "z": mid.z * size, "h": max(0.25, (hi[2] - lo[2]) * size * 1.6),
                       "w": max(0.25, ext * size * 1.6), "r": ext * size / 2, "verb": "show", "moving": False,
                       "part": True}
        else:
            FOCUS.setdefault(si, where.copy())
    print(f"[cast] {who}: explainer - {len(sched)} moves"
          + (f", opens at frame {t_open}" if t_open else "") + f", shown in {len(shown)} shots")


def hold_sink(tall, half):
    """How far below her palm a held thing (its height, half its width) starts, so it stays under her mouth: 0 = it stands on it."""
    return tall - HOLD_UP[half > HOLD_WIDE] if tall > HOLD_TALL and half > HOLD_SLIM else 0.0


def back_of(root):
    """How far a thing reaches behind its own middle (at scale 1)."""
    inv = root.matrix_world.inverted()
    return max([(inv @ o.matrix_world @ Vector(c)).y for o in root.children_recursive if o.type == "MESH" for c in o.bound_box] + [0.0])


def attach_to_hand(root, shadow, starts, others, size=1.0, sink=0.0, ahead=None, yaws=None):
    """From each "hold" until the cast member's next event, it follows her right hand (strings stay upright), at
    its held size (it was keyed to scale 1 here - the held-size rule never showed: a 1.2 m "school building model"
    in her hand, production 2026-12-07)."""
    obj, sub = getattr(B.RIG, "hand", (None, ""))
    if obj is None:
        return
    con = root.constraints.new("COPY_LOCATION")
    con.target = obj
    if sub:
        con.subtarget = sub
    if sink:                            # held round its middle (her cat in her arms), not standing on her palm
        con.use_offset = True
    try:
        B.bpy.context.preferences.edit.keyframe_new_interpolation_type = "CONSTANT"
    except Exception:
        pass
    keys = {1: 0.0}                     # hold the value flat between keys (Blender would ease 1 -> 0 otherwise)
    held_to = 0
    for f in sorted(starts):
        if f < held_to:                 # held again while still in her hand: a 0 key before it slid the toaster out of
            continue                    # her hand over two lines and back (production, 2026-12-15)
        end = held_to = min([o for o in others if o > f] + [B.TOTAL + 1])
        keys[max(1, f) - 1] = keys.get(max(1, f) - 1, 0.0) if f > 1 else 1.0
        keys[max(1, f)] = 1.0
        keys[min(end, B.TOTAL + 1) - 1] = 1.0
        keys[min(end, B.TOTAL + 1)] = 0.0
        for fr in range(max(1, f), min(end, B.TOTAL + 1)):
            root.scale = (max(size, 1e-4),) * 3
            root.keyframe_insert("scale", frame=fr)
            if sink:
                if ahead is None:           # her cat
                    root.location, root.rotation_euler = (0.0, -0.06, -sink), (0.0, 0.0, 0.0)
                else:                       # in front of her hand, whichever way it faces
                    root.location, root.rotation_euler = B.turn_z((0.0, -ahead, -sink), yaws[fr]), (0.0, 0.0, yaws[fr])
                root.keyframe_insert("location", frame=fr)
                root.keyframe_insert("rotation_euler", frame=fr)
            shadow.hide_render = True
    for fr, v in sorted(keys.items()):
        if fr >= 1:
            con.influence = v
            con.keyframe_insert("influence", frame=fr)



# ------------------------------------------------------------------ pickup rings (2026-12-05)
# From a cosy life-sim Reel: things on the floor sit in a glowing game "pickup" ring with their name on a dark tag
# under them. Demo things beside her (show_topic, place_objects) get one when the episode has "pickup_rings"
# (run_episode: Settings captions.hud_kinds.pickup). Parented to the thing, so they pop in / vanish with it.
PICKUP_COLOR = "#ffe24a"
PICKUP_TAG = 0.1            # the name's letter height, metres


def pickup_name(who, info):
    n = str(info.get("pickup_name") or who).replace("_", " ").strip()
    n = " ".join(w for w in n.split() if not w.isdigit()) or n
    return (n[:18].rstrip() + "…" if len(n) > 19 else n).title()


def faint_glow(name, colour, alpha):
    """An unlit colour you can see through (alpha), blended - the ring's inner glow."""
    import bpy
    m = bpy.data.materials.new(name)
    if m.node_tree is None:
        m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links
    N.clear()
    out, em, tr, mix = (N.new(t) for t in ("ShaderNodeOutputMaterial", "ShaderNodeEmission",
                                            "ShaderNodeBsdfTransparent", "ShaderNodeMixShader"))
    em.inputs["Color"].default_value = (*B.hexcol(colour)[:3], 1.0)
    mix.inputs["Fac"].default_value = alpha
    L.new(tr.outputs[0], mix.inputs[1])
    L.new(em.outputs[0], mix.inputs[2])
    L.new(mix.outputs[0], out.inputs["Surface"])
    for attr, v in (("surface_render_method", "BLENDED"), ("blend_method", "BLEND")):
        try:
            setattr(m, attr, v)
        except Exception:
            pass
    return m


def pickup_ring(who, info, root, radius, size):
    import bpy
    inv = 1.0 / max(size, 1e-4)
    R = max(0.28, min(1.1, radius * size * 1.15))            # world metres
    glow = B.mat(PICKUP_COLOR, unlit=True)                   # bright and unlit, like a game marker
    bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=0.028, major_segments=28, minor_segments=4)
    ring = bpy.context.active_object
    ring.name = f"pickup_ring_{who}"
    ring.data.materials.clear()
    ring.data.materials.append(glow)
    ring.parent = root
    ring.location = (0, 0, 0.03 * inv)
    ring.scale = (inv, inv, inv * 0.35)
    bpy.ops.mesh.primitive_circle_add(vertices=28, radius=R * 0.97, fill_type="NGON")
    disc = bpy.context.active_object                         # a faint glow inside the ring
    disc.name = f"pickup_disc_{who}"
    disc.data.materials.append(faint_glow(f"pickup_glow_{who}", PICKUP_COLOR, 0.25))
    disc.parent = root
    disc.location = (0, 0, 0.02 * inv)
    disc.scale = (inv, inv, inv)
    try:
        disc.visible_shadow = ring.visible_shadow = False
    except Exception:
        pass
    # the name on a dark tag, in front of the ring, always turned to the camera (blender_build's billboards)
    cu = bpy.data.curves.new(f"pickup_name_{who}", "FONT")
    cu.body = pickup_name(who, info)
    cu.align_x, cu.align_y = "CENTER", "CENTER"
    cu.size = PICKUP_TAG
    try:
        cu.font = bpy.data.fonts.load("C:/Windows/Fonts/ariblk.ttf", check_existing=True)
    except Exception:
        pass
    txt = bpy.data.objects.new(f"pickup_name_{who}", cu)
    B.scene.collection.objects.link(txt)
    txt.data.materials.append(B.mat("#ffffff"))
    txt.parent = root
    txt.location = (0, -R * inv, 0.16 * inv)
    txt.rotation_euler = (math.radians(90), 0.0, 0.0)
    txt.scale = (inv, inv, inv)
    txt["billboard"] = True
    w = len(cu.body) * PICKUP_TAG * 0.78 + 0.07             # (a text's dimensions are 0 until it's drawn)
    bpy.ops.mesh.primitive_plane_add(size=1.0)
    tag = bpy.context.active_object                          # the dark tag, just behind the letters
    tag.name = f"pickup_tag_{who}"
    tag.data.materials.append(B.mat("#1a1530"))
    tag.parent = txt
    tag.location = (0, 0, -0.004)
    tag.scale = (w, PICKUP_TAG * 1.7, 1)
    return ring


def demo_focus(plan):
    """A demo model beside her (autodirect.show_topic, the viewer's "demonstrate it with objects", 2026-12-03): every
    shot it stands in frames her and it together, not just the shot it appears in."""
    stay = [(f, p1) for f, n, verb, p0, p1 in plan if verb == "appear"]
    gone = [f for f, n, verb, p0, p1 in plan if verb in ("vanish", "exit", "fly_by")]
    reading = written_in_hand()
    for t_on, where in stay:
        t_off = min([f for f in gone if f > t_on] + [B.TOTAL + 1])
        for si, info in enumerate(B.shot_info):
            if info["f0"] + info["n"] > t_on and info["f0"] < t_off and not B._is_cutaway(B.SHOTS[si]) \
                    and si not in reading:
                # the newest thing on stage wins: a cactus still standing there kept the trophy that had just
                # arrived out of frame (2026-12-06). Other framing (arrivals, explainers) still comes first.
                if si not in FOCUS or DEMO_ON.get(si, -1) < t_on <= info["f0"] + info["n"] and si in DEMO_ON:
                    FOCUS[si] = where.copy()
                    DEMO_ON[si] = t_on


def act_boxes(shot_cams):
    """Where a prop that acts is seen, for run_episode.text_boxes: the shot's "act_box" [left, top, right, bottom] in shares
    of the frame, over its middle and its end (a drift moves it a little)."""
    import bpy
    from bpy_extras.object_utils import world_to_camera_view
    for root, t_on, t_off in ACTS:
        parts = [o for o in root.children_recursive if o.type == "MESH"]
        for cam, f0, f1 in shot_cams:
            k = next((k for k, i in enumerate(B.shot_info) if i["f0"] <= f0 < i["f0"] + i["n"]), None)
            if k is None or f1 < t_on or f0 >= t_off or B._is_cutaway(B.SHOTS[k]):
                continue
            seen = []
            for fr in {max(t_on, (f0 + f1) // 2), min(f1, t_off - 1)}:
                B.scene.frame_set(fr)
                bpy.context.view_layer.update()
                seen += [world_to_camera_view(B.scene, cam, o.matrix_world @ Vector(c)) for o in parts for c in o.bound_box]
            seen = [v for v in seen if v.z > 0]
            box = seen and [max(0, min(v.x for v in seen)), max(0, 1 - max(v.y for v in seen)),
                            min(1, max(v.x for v in seen)), min(1, 1 - min(v.y for v in seen))]
            if box and box[0] < box[2] and box[1] < box[3]:
                B.shot_info[k]["act_box"] = [round(v, 4) for v in box]


def written_in_hand():
    """Shots where she holds something with writing on it ("[hold: paper "ETIQUETTE"]"): the camera stays on her
    and it - a sign beside her pulled the frame back until the word was unreadable (2026-12-05)."""
    cast = B.EP.get("cast") or {}
    out, active = set(), set()
    for k, s in enumerate(B.SHOTS):
        for e in s.get("events") or []:
            info = cast.get(e.get("who")) or {}
            written = info.get("label") or (info.get("def") or {}).get("sign")
            if e.get("do") == "hold" and written:
                active.add(e.get("who"))
            elif e.get("who") in active:
                active.discard(e.get("who"))
        if active:
            out.add(k)
    return out


def note_focus(f, where):
    for si, info in enumerate(B.shot_info):
        if info["f0"] <= f < info["f0"] + info["n"]:
            FOCUS.setdefault(si, where.copy())
            return


STYLES = {
    # pale, glowing, half see-through - spirits, memories, other versions of you; no shadow on the ground
    "ghost": {"color": (0.86, 0.9, 1.0), "glow": 0.9, "alpha": 0.42, "ground_shadow": False},
    # a flat near-black silhouette - faceless strangers, "them"; it stands on the ground like anyone
    "shadow": {"color": (0.035, 0.035, 0.05), "glow": 0.0, "alpha": 0.94, "ground_shadow": True},
}


def styled(who, objs, style):
    """Ghost / shadow people (autodirect.cast_style): one flat material over every mesh of this cast member (the studio
    body, a VRoid actor, an imported model or a crowd - the silhouette is what reads), see-through where it asks."""
    bpy = B.bpy
    spec = STYLES[style]
    m = bpy.data.materials.new(f"{style}_{who}")
    try:
        m.use_nodes = True
    except Exception:
        pass
    bsdf = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    col = (*spec["color"], 1.0)
    if bsdf:
        bsdf.inputs["Base Color"].default_value = col
        for name, v in (("Roughness", 1.0), ("Specular IOR Level", 0.0), ("Alpha", spec["alpha"]),
                        ("Emission Strength", spec["glow"])):
            if name in bsdf.inputs:
                bsdf.inputs[name].default_value = v
        em = bsdf.inputs.get("Emission Color") or bsdf.inputs.get("Emission")
        if em is not None:
            em.default_value = col
    if spec["alpha"] < 1.0:
        # blended, not dithered: the studio renders 1 EEVEE sample, and dithered see-through was a speckle of dots
        for attr, val in (("surface_render_method", "BLENDED"), ("blend_method", "BLEND")):
            try:
                setattr(m, attr, val)
            except Exception:
                pass
        for attr in ("use_transparency_overlap", "show_transparent_back"):
            try:
                setattr(m, attr, False)            # one clean layer, no tangle of inside faces showing through
            except Exception:
                pass
    n = 0
    for o in objs:
        blob = o.name.startswith(("blob_shadow", "shadow_", "sprite_shadow"))
        if blob:
            if not spec["ground_shadow"]:
                o.hide_render = True              # a ghost leaves no shadow on the ground
            continue
        if o.type != "MESH":
            continue
        me = o.data
        me.materials.clear()
        me.materials.append(m)
        if not spec["ground_shadow"]:
            try:
                o.visible_shadow = False
            except Exception:
                pass
        n += 1
    print(f"[cast] {who}: {style} ({n} meshes)")


def build(ns):
    global B
    B = ns
    cast = B.EP.get("cast") or {}
    side = 1
    for who, info in sorted(cast.items(), key=lambda c: not c[1].get("act")):      # (a prop that acts first: she points to its spot)
        if not event_frames(who) and not info.get("start"):
            continue                  # never shows up
        info = info if isinstance(info, dict) else {}
        if info.get("type") != "person" and not (info.get("def") or {}).get("person") and any(B.speaker_of(s) == who for s in B.SHOTS):
            print(f"[cast] warning: {who} has lines but is a thing - things have no mouth, so it won't look like it talks")
        before = set(B.bpy.data.objects.keys()) if info.get("style") in STYLES else None
        if info.get("type") == "person":
            animate_person(who, info, side)
        else:
            animate_thing(who, info, side)
        if before is not None:                 # 👻 ghost / shadow person: everything just built for them
            styled(who, [o for o in B.bpy.data.objects if o.name not in before], info["style"])
        side = -side
    import blender_physics
    blender_physics.run(B.scene)               # every fling / tip-over in one simulation
