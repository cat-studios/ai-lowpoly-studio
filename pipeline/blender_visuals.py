"""Pictures on cue inside Blender: where a floating one hangs beside her, and its parts (a drawing, words, a number, bars).
bpy is only imported inside the functions that need it, so the tests can import this."""
import json
import math
import unicodedata
from pathlib import Path

import wall_pictures

PROJECT = Path(__file__).resolve().parent.parent
B = None                     # blender_build's helpers (set by build)

FRAME = 9 / 16               # the video's width : height
EDGE, GAP = 0.04, 0.02       # shares of the width: the strip kept free at the frame's edge, and round a face
BENT_EDGE = (0.13, 0.07)     # the same for a fisheye shot (width, height): run_episode bends it and cuts its edges off


def float_box(faces, aspect, smallest, side=None, edge=(EDGE, EDGE)):
    """(left, top, right, bottom) in shares of the frame for something `aspect` wide : high: beside or above the heads (not
    under a chin: she stands in front of it there), as big as fits (at least `smallest` wide), on the side with more room unless `side` ("left" / "right" of them)
    says; None = no room. faces: blender_faces' {who: [[frame, left, ear top, forehead top, right, chin], ...]}: pass only
    the frames it is shown in, each one's whole path is kept free."""
    heads = [(min(f[1] for f in pts) - GAP, min(f[2] for f in pts) - GAP * FRAME,
              max(f[4] for f in pts) + GAP, max(f[5] for f in pts) + GAP * FRAME) for pts in faces.values() if pts]
    left, right = min((h[0] for h in heads), default=0.5), max((h[2] for h in heads), default=0.5)
    floor = min([0.5, max((h[3] for h in heads), default=0.5)])
    middle, level = (left + right) / 2, sum((h[1] + h[3]) / 2 for h in heads) / len(heads) if heads else 0.3
    for at in [side] if side else ["left", "right"] if left > 1 - right + 0.02 else ["right", "left"]:      # (even = right)
        for k in range(round(80 * smallest), -1, -1):                 # from 1.8 times the smallest down, a hundredth at a time
            w = smallest + k / 100
            h = w / aspect * FRAME
            x0, x1, y0, y1 = edge[0], 1 - edge[0] - w, edge[1], floor - h
            if x1 < x0 or y1 < y0:
                continue
            if at == "left":
                want, x1 = (edge[0] + left - w) / 2, min(x1, max(x0, middle - w / 2))
            else:
                want, x0 = (right + 1 - edge[0] - w) / 2, max(x0, min(x1, middle - w / 2))
            xs = {min(max(x, x0), x1) for x in (want, x0, x1, *(v for a, _, b, _ in heads for v in (a - w, b)))}
            ys = {min(max(y, y0), y1) for y in (level - h / 2, y0, y1, *(v for _, a, _, b in heads for v in (a - h, b)))}
            free = [(x, y) for x in xs for y in ys
                    if not any(x < r - 1e-9 and x + w > l + 1e-9 and y < b - 1e-9 and y + h > t + 1e-9 for l, t, r, b in heads)]
            if free:
                x, y = min(free, key=lambda p: (abs(p[0] - want) + abs(p[1] + h / 2 - level), p))
                return x, y, x + w, y + h
    return None


POP, GROW, COUNT, COUNTS = 0.25, 0.5, 0.8, 12      # seconds: popping in, bars growing, counting up; numbers it counts through
BEHIND = 0.35                # metres it hangs behind her
DRAWN = {"icon": 1, "picture": 4 / 3}              # width : height of a drawing
SMALL, BIG = 0.22, 0.3       # the least width of a drawing; what words try first
LETTER = 0.03                # a capital's least height (share of the frame's): letter size 0.042, the captions' least
CAP = 0.515                  # a capital's height in Arial Black at Blender's text size 1
PAD, SPACE = 0.35, 0.4       # round and between the lines, in capitals' heights
WHITE, YELLOW, RED, DARK = "#ffffff", "#ffd23a", "#ff2e3a", "#101018"       # the captions' colours (run_episode, sentence_text)
BARS = ("#ff8fb8", "#8fe6ff", "#f0e060", "#ffffff")
INK = {     # on a board they're written with what belongs there: what each of the colours above becomes
    "chalk": {WHITE: "#f1f1e6", YELLOW: "#ffe27a", RED: "#ff6b60", BARS[0]: "#ffa3c0", BARS[1]: "#a5dff2", BARS[2]: "#f3e490"},
    "marker": {WHITE: "#23232c", YELLOW: "#1c56c8", RED: "#e0202e", BARS[0]: "#e0457f", BARS[1]: "#2b86dd", BARS[2]: "#e39a12"}}
SLIDE, TAPE, PAPER = "#1b1e46", "#e6cf8a", "#ffffff"       # behind writing on a white screen; a picture stuck on a whiteboard


def boxes(kinds, shots, side):
    """(side, the box (float_box) of one sentence's picture in each of its shots, None = no room). kinds: [(aspect, least width,
    letter size per width)], the biggest letters win; shots: [(faces or None = not measured, fisheye?)]. One side for the
    whole sentence, the other one only in a shot where it doesn't fit."""
    def best(faces, bent, at):
        got = [(float_box(faces, aspect, small, at, BENT_EDGE if bent else (EDGE, EDGE)), letters)
               for aspect, small, letters in kinds] if faces is not None else []
        return max((b for b in got if b[0]), key=lambda b: (b[0][2] - b[0][0]) * b[1], default=(None,))[0]
    fits = {at: [best(*shot, at) for shot in shots] for at in ("left", "right")}
    if not side:
        free = next((best(*shot, None) for shot in shots if best(*shot, None)), None)      # the first shot's roomier side...
        order = ("left", "right") if free in fits["left"] else ("right", "left")
        side = max(order, key=lambda at: sum(map(bool, fits[at])))                         # ...unless the other fits more shots
    return side, [a or b for a, b in zip(fits[side], fits["right" if side == "left" else "left"])]


def kept_side(old, ks):
    """The side a sentence (its shots' numbers ks) had in the timing of the render being carried on or partly redone."""
    seen = [(old[k] or {}).get("visual") or {} for k in ks if k < len(old)] if old else []
    return next((v["side"] for v in seen if v.get("side")), None)


def place(box, lens, depth, shift_y):
    """(x, y, width, height) in metres in the camera's own space, for a box of the frame that far from the lens."""
    high = 36 / lens * depth
    left, top, right, bottom = box
    return ((left + right) / 2 - 0.5) * high * FRAME, (0.5 - (top + bottom) / 2 + shift_y) * high, \
        (right - left) * high * FRAME, (bottom - top) * high


def frames(on, n, fps):
    """(first, last) frame of a shot of n frames in which its visual_on is seen, counted from 0."""
    last = min(n, max(1, round(on["t1"] * fps))) - 1
    return min(round(on["t0"] * fps), last), last


def pop(age):
    """Its size `age` seconds after it came: up with a small overshoot."""
    u = min(1.0, age / POP) - 1
    return 1 + 2.25 * u ** 3 + 1.25 * u ** 2


def bob(age):
    """How far it floats up or down (share of the frame's height)."""
    return 0.006 * math.sin(age * math.tau / 3)


def counted(value):
    """The numbers shown while it counts up to value, with as many decimals."""
    digits = len(str(value).partition(".")[2]) if isinstance(value, float) else 0
    steps = min(COUNTS - 1, max(1, round(abs(value) * 10 ** digits)))
    return list(dict.fromkeys(round(value * k / steps, digits or None) for k in range(steps + 1)))


def step_at(age, steps):
    return int(min(1.0, age / COUNT) * (steps - 1) + 1e-6)


def said_at(age, times):
    """Which number of somebody counting out loud is up: the last one said by now."""
    return max([i for i, t in enumerate(times) if t <= age], default=0)


def figure(value, unit=""):
    """(the number with its sign, the unit as words): 46 % -> "46%", 3 minutes -> "3" and "MINUTES"."""
    text = f"{value:,}" if abs(value) >= 10000 else str(value)                # (1601 may be a year)
    unit = "%" if unit.lower() in ("percent", "per cent") else unit
    if unit[:1] in tuple("$€£¥"):
        return ("-" if value < 0 else "") + unit + text.lstrip("-"), ""
    return (text, unit.upper()) if unit[:1].isalnum() else (text + unit, "")


def smallest(sheet):
    """The least width (share of the frame's) at which every letter can still be read."""
    return LETTER / min(r[3] for r in sheet["rows"]) * sheet["w"] / FRAME


def _accent(text):
    """The extra room a line needs under the one above it: its capitals' accents stick out."""
    return 0.3 if any(map(unicodedata.combining, unicodedata.normalize("NFD", text))) else 0


def sheets(visual, wide):
    """Every way to write a visual of words, a number or bars: {w, h, rows: [(text, x, baseline, size, colour, align)],
    bars: [(left, middle, length, height, colour)]}, y down, 1 = the height of a capital. wide(text) = its width."""
    if visual["kind"] == "bars":
        return [_bar_sheet(visual, wide, *way) for way in (("under", " "), ("beside", " "), ("beside", "\n"), ("row", " "))]
    if visual["kind"] == "number":
        text, unit = figure(visual["value"], visual.get("unit") or "")
        ways = [[(text, 1, YELLOW)] + ([(unit, max(0.5, min(1, wide(text) / wide(unit))), WHITE)] if unit else [])]
        ways += [[(f"{text} {unit}", 1, YELLOW)]] if unit else []          # one line, for the low strip over her head
    else:
        w = visual["text"].upper().split()
        cuts = [[" ".join(w)], w, [w[0], " ".join(w[1:])], [" ".join(w[:-1]), w[-1]]]
        ways = [[(t, 1, WHITE) for t in cut] for k, cut in enumerate(cuts) if all(cut) and cut not in cuts[:k]]
    out = []
    for way in ways:
        pad = PAD + (0.4 if visual.get("cross") and len(way) > 1 else 0)       # the X under a block of lines shows at its corners
        w, y, rows = max(wide(t) * size for t, size, _ in way) + 2 * pad, pad - SPACE, []
        for text, size, colour in way:
            y += SPACE + size + (_accent(text) * size if rows else 0)
            rows.append((text, w / 2, y, size, colour, "CENTER"))
        out.append({"w": w, "h": y + pad, "rows": rows, "bars": []})
    return out


def _bar_sheet(visual, wide, way, cut):
    """Each bar with its label over it, its number at its end (none when only more / less is known). way: one "under" the
    other, "beside" each other, or a "row" of label, bar, number: the low strip over her head only takes the last two.
    cut: where a label is cut into lines."""
    data = visual["bars"]
    values = ["" if visual.get("relation") else figure(b["value"])[0] for b in data]
    labels = [b["label"].upper().replace(" ", cut).split("\n") for b in data]
    room = max((wide(v) + PAD for v in values if v), default=0)
    inner = [max(2.5 + room, *map(wide, lines)) for lines in labels]
    # cut labels or more than two bars: closer together, or they don't fit beside or over her at the usual camera
    edge, gap, space = (0.15, 0.15, 0.15) if cut == "\n" or len(data) > 2 else (PAD, 0.2, SPACE)
    if way == "under":
        inner = [max(inner)] * len(data)
    long = min(inner) - room                                    # the longest bar, the same everywhere
    rows, bars, x, y, low = [], [], PAD, edge, 0
    for k, (bar, value, lines, w) in enumerate(zip(data, values, labels, inner)):
        left = x
        for n, line in enumerate(lines):
            y += 1 + _accent(line) + (gap if n else 0)
            rows.append((line, x, y, 1, WHITE, "LEFT"))
        if way == "row":
            left, long = PAD + max(wide(t) for t, *_ in labels) + PAD, 2.5
        else:
            y += gap + 1
        size = max(0.15, long * bar["value"] / max(b["value"] for b in data))
        bars.append((left, y - 0.5, size, 1, BARS[k % len(BARS)]))
        if value:
            rows.append((value, left + size + PAD, y, 1, WHITE, "LEFT"))
        low = max(low, y)
        if way == "beside":
            x, y = x + w + 2 * PAD, edge
        else:
            y += space
    w = {"under": max(inner) + 2 * PAD, "beside": x - PAD, "row": left + 2.5 + room + PAD}[way]
    return {"w": w, "h": low + edge, "rows": rows, "bars": bars}


HEAD, HIPS = 1.9, 0.85       # metres: the top of her ears and her hips when she stands
TOP = 0.05                   # a board's line of sight: share of the frame's height kept free over it


def local(surface, x, y):
    """(to the right, out of the face) in metres of a floor point, seen by someone looking straight at the surface."""
    dx, dy, c, s = x - surface["pos"][0], y - surface["pos"][1], math.cos(surface["rot"]), math.sin(surface["rot"])
    return dx * c + dy * s, dx * s - dy * c


def out_of(surface, u, n):
    """The floor point of local()'s numbers."""
    c, s = math.cos(surface["rot"]), math.sin(surface["rot"])
    return surface["pos"][0] + u * c + n * s, surface["pos"][1] + u * s - n * c


def _corners(part):
    """A prop part's 8 corners in its prop's space."""
    size, (rx, ry, rz) = part.get("size", (0.5, 0.5, 0.5)), (math.radians(v) for v in part.get("rot", (0, 0, 0)))
    for k in range(8):
        x, y, z = (s / 2 * (1 if k >> i & 1 else -1) for i, s in enumerate(size))
        for a, turn in ((rx, "x"), (ry, "y"), (rz, "z")):
            c, s = math.cos(a), math.sin(a)
            x, y, z = (x, y * c - z * s, y * s + z * c) if turn == "x" else (x * c + z * s, y, z * c - x * s) if turn == "y" \
                else (x * c - y * s, x * s + y * c, z)
        px, py, pz = part.get("pos", (0, 0, 0))
        yield x + px, y + py, z + pz


def things(recipe, surface):
    """The place's furniture in front of the surface (solids()), not what hangs on its own wall."""
    return [b for b in solids(recipe, surface) if b[3] > 0.3 and b[5] - b[4] > 0.02]


def solids(recipe, surface):
    """Everything in the place as boxes seen from the surface: [(left, right, nearest to it, farthest, bottom, top)]."""
    import setgen
    out, custom = [], recipe.get("custom_props") or {}
    for p in recipe.get("props") or []:
        d, k, z = custom.get(p["kind"]) or {}, float(p.get("scale") or 1), float(p.get("z") or 0)
        if p["kind"].startswith("base_") or p["kind"] == surface["hide"][0]:
            continue
        pts = [c for part in d.get("parts") or [] for c in _corners(part)]
        if not pts:                                      # a built-in prop or an imported model: its footprint
            r, high = float(d.get("radius") or setgen.PROPS.get(p["kind"]) or 0), float(d.get("height") or 2.0)
            pts = [(x, y, h) for x in (-r, r) for y in (-r, r) for h in (0, high)] if r else [(0, 0, 0)]
        c, s = math.cos(float(p.get("rot") or 0)) * k, math.sin(float(p.get("rot") or 0)) * k
        us, ns = zip(*(local(surface, p["pos"][0] + x * c - y * s, p["pos"][1] + x * s + y * c) for x, y, _ in pts))
        zs = [z + h * k for _, _, h in pts]
        out.append((min(us), max(us), min(ns), max(ns), min(zs), max(zs)))
    return out


def _cover(a, b):
    """The share of rectangle b (left, top, right, bottom) that a lies over."""
    over = max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))
    return over / max(1e-9, (b[2] - b[0]) * (b[3] - b[1]))


def _seen(cam, left, right, n, low, high):
    """(left, top, right, bottom) in the picture, in shares of it, of something that far out of the surface."""
    d, at, z, wide, up, side = cam
    s = wide * max(0.3, d - n) / d
    return 0.5 + side + (left - at) / s, (z - high) / s * FRAME + up, 0.5 + side + (right - at) / s, (z - low) / s * FRAME + up


def in_front(surface, x, y, radius, her):
    """Would someone at this floor point stand in front of a low board or screen with a picture on it, or, under a high one,
    where she or her pointing arm covers them? her: her own floor point."""
    if not surface:
        return False
    (u, n), (mine, d) = local(surface, x, y), local(surface, *her)
    if surface["pos"][2] - surface["h"] / 2 <= HEAD:
        return n > 0 and abs(u) < surface["w"] / 2 + radius
    lens = d + 2.4                                       # about where view() films her from, straight at the middle
    off = (u * (lens - d) / max(0.1, lens - n) - mine) * (-1 if mine > 0 else 1)         # > 0: where she points
    return 0 < n < lens and -0.5 < off < 1.1


def view(w, low, high, her, heads=(), blocks=(), far=11.0, other=None):
    """The camera for a surface w wide, from low to high, and whoever speaks: {u, n, z: where it is (local()), lens, shift and
    side: how far the picture is moved down and right in shares of the frame, score}, level and straight at the surface so
    nothing leans. All of the surface and her from head to hips are in the picture, her head beside or under it if that can be.
    her: (u, n, top of the head, hips); heads: the others' (u, n, top); blocks: things(); far: the farthest it may go; other:
    the u of a camera this one has to differ from."""
    u, n, top, hip = her
    least, most, found = n + 1.3, max(n + 1.3, min(far, n + 7)), []
    for step in range(12):
        d = least + (most - least) * step / 11
        k = (d - n) / d                                  # her frame against the surface's: the same picture, nearer the lens
        for share in (0.92, 0.86, 0.8, 0.74, 0.68, 0.62, 0.56, 0.5, 0.44, 0.38, 0.32, 0.26, 0.2):
            wide = w / share
            tall, lens = wide / FRAME, 36 * d * FRAME / wide
            if not 24 <= lens <= 90:
                continue
            spots = []
            # seen from the other side she's less in front of it
            for at in (u * f + e for f in (1, 0.5, 0, -0.5, -1, -1.5) for e in ((0,) if other is None else (-0.8, 0.8))):
                if other is not None and abs(at - other) < 0.5:
                    continue
                left, right = min((-w / 2 - 0.1 - at) / wide, (u - 0.3 - at) / wide / k), max((w / 2 + 0.1 - at) / wide, (u + 0.3 - at) / wide / k)
                if right - left <= 0.96 and abs(left + right) < 0.6:
                    spots.append((at, -(left + right) / 2))
            for z in (1.2, 1.4, 1.6, 1.8, 2.0, 2.3, 2.6, 3.0):
                up = TOP - min((z - high) / tall, (z - top) / (tall * k))
                if (z - hip) / (tall * k) + up > 0.94 or (z - low) / tall + up > 0.94:
                    continue
                # no more floor than down to her knees, but the surface and every chin stay over the captions
                chin = max((z - t + 0.5) * d / (tall * (d - m)) for _, m, t in (her[:3], *heads) if m < d - 0.3)
                up += max(0, min(0.62 - (z - low) / tall - up, 0.62 - chin - up, 0.94 - (z - 0.55 * hip) / (tall * k) - up))
                ys = ((z - high) / tall + up, (z - low) / tall + up)
                for at, side in spots:
                    cam, face = (d, at, z, wide, up, side), (0.5 + side - (w / 2 + at) / wide, ys[0], 0.5 + side + (w / 2 - at) / wide, ys[1])
                    head, body = _seen(cam, u - 0.2, u + 0.2, n, top - 0.5, top), _seen(cam, u - 0.25, u + 0.25, n, hip, top - 0.5)
                    others = [_seen(cam, q - 0.25, q + 0.25, m, t - 0.5, t) for q, m, t in heads if 0 < m < d - 0.3]
                    hit = [_cover(o, face) for o in others]
                    # or over whoever speaks
                    hit += [_cover(_seen(cam, q - 0.2, q + 0.2, m, 0.5, t), head) for q, m, t in heads if n < m < d - 0.3]
                    # half a face at the picture's edge, or only a head
                    cut = sum(0.02 < _cover((0, 0, 1, 1), _seen(cam, q - 0.25, q + 0.25, m, t - 1, t)) < 0.98 for q, m, t in heads if 0 < m < d - 0.3)
                    # a chin down at the captions, before any shift (someone nearer the lens, filmed from high up)
                    deep = sum(max(0, o[3] - 0.62) for o in (head, *others) if _cover((0, 0, 1, 1), o) > 0.02)
                    found.append((share + 4 * min(0.2, 0.45 / (tall * k)) - 0.4 * abs(z - 1.6) - max(0, z - 2)       # (from high up: the top of her head)
                                  - 0.1 * abs(head[0] + head[2] - 1) - 0.3 * abs(side)
                                  - 0.8 * cut - 15 * deep - sum(1.5 * (c > 0) + 4 * c for c in (_cover(head, face), *hit)) - 2 * _cover(body, face),
                                  cam, lens, face, (*head[:2], *body[2:])))
    best = None
    for score, cam, lens, face, body in sorted(found, reverse=True):
        if best and score <= best["score"]:
            break
        for a, b, n0, n1, z0, z1 in blocks:              # furniture between the lens and the surface, or the lens and her
            if n0 < cam[0]:
                near, off = _seen(cam, a, b, min(n1, cam[0] - 0.05), z0, z1), _seen(cam, a, b, n0, z0, z1)
                seen = [f(v) for f, v in zip((min, min, max, max), zip(near, off))]
                score -= 4 * _cover(seen, face) + (2 * _cover(seen, body) if n0 > n else 0)                     + (2 * _cover(seen, (0, 0, 1, 1)) if n1 > cam[0] - 1 else 0)          # (right at the lens)
        if not best or score > best["score"]:
            best = {"u": cam[1], "n": cam[0], "z": cam[2], "lens": lens, "shift": cam[4] - 0.5, "side": cam[5], "score": score}
    if best:
        return best
    # she is too far off for one picture of both (her own mark): the surface, and as much of her as goes with it
    d = min(far, max(n + 2.5, w / 0.6))
    return {"u": max(-w, min(w, u / 3)), "n": d, "z": 1.8, "lens": max(18, 36 * d * FRAME / (w / 0.6)), "shift": 0.0, "side": 0.0, "score": -9.0}


def stand(recipe, surface):
    """The floor point (x, y) from which she shows this surface best: under a high one, to one side of its middle; beside a low
    one as the camera sees it (nearer the lens that's less far out). Clear of the furniture; None = no room."""
    blocks, half, best = things(recipe, surface), surface["w"] / 2, None
    low, high = (surface["pos"][2] + s * surface["h"] / 2 for s in (-1, 1))
    hw, hd = (float(v) / 2 - 0.5 for v in recipe.get("room") or (40, 40))
    for u in [x for x in (0.3, 0.5, 0.7, 0.9) if x <= half] if low > HEAD else [half + x for x in (-0.75, -0.4, 0, 0.35, 0.6)]:
        for u, n in [(s * u, 0.9 + k * 0.4) for s in (1, -1) for k in range(7)]:
            x, y = out_of(surface, u, n)
            if abs(x) > hw or abs(y) > hd or any(
                    z0 < 1.5 and z1 > 0.08 and math.hypot(max(a - u, u - b, 0), max(n0 - n, n - n1, 0)) <= 0.3
                    for a, b, n0, n1, z0, z1 in blocks):
                continue
            score = view(surface["w"], low, high, (u, n, HEAD, HIPS), blocks=blocks)["score"]
            if best is None or score > best[0] + 1e-9:
                best = (score, [round(x, 2), round(y, 2)])
    return best[1] if best and best[0] > -9 else None


# ---------------------------------------------------------------------------- from here on only inside Blender
def _mat(colour=None, image=None, glow=False):
    """Its exact colours whatever the light: no shading, no fog. An image's see-through parts are cut out hard; glow = a
    disc fading out to its edge."""
    import bpy
    name = f"visual_{image or colour}{'_glow' if glow else ''}"
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    if m.node_tree is None:
        m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links
    N.clear()
    out, em = N.new("ShaderNodeOutputMaterial"), N.new("ShaderNodeEmission")
    shader, seen = em.outputs[0], None
    if image:
        tex = N.new("ShaderNodeTexImage")
        tex.image, tex.interpolation = bpy.data.images.load(image, check_existing=True), "Closest"
        L.new(tex.outputs["Color"], em.inputs["Color"])
        cut = N.new("ShaderNodeMath")
        cut.operation, cut.inputs[1].default_value = "GREATER_THAN", 0.5
        L.new(tex.outputs["Alpha"], cut.inputs[0])
        seen = cut.outputs[0]
    else:
        em.inputs["Color"].default_value = (*B.hexcol(colour), 1)
    if glow:
        uv, far, fade = N.new("ShaderNodeUVMap"), N.new("ShaderNodeVectorMath"), N.new("ShaderNodeMapRange")
        far.operation, far.inputs[1].default_value = "DISTANCE", (0.5, 0.5, 0)
        fade.interpolation_type = "SMOOTHSTEP"
        for key, v in (("From Min", 0.2), ("From Max", 0.5), ("To Min", 0.75), ("To Max", 0)):
            fade.inputs[key].default_value = v
        L.new(uv.outputs[0], far.inputs[0])
        L.new(far.outputs["Value"], fade.inputs["Value"])
        seen = fade.outputs["Result"]
        m.surface_render_method = "BLENDED"              # (dithered it would be speckles at 1-4 samples)
    if seen:
        mix = N.new("ShaderNodeMixShader")
        L.new(seen, mix.inputs[0])
        L.new(N.new("ShaderNodeBsdfTransparent").outputs[0], mix.inputs[1])
        L.new(shader, mix.inputs[2])
        shader = mix.outputs[0]
    L.new(shader, out.inputs["Surface"])
    return m


def _add(name, data, root, at, material):
    import bpy
    o = bpy.data.objects.new(name, data)
    B.scene.collection.objects.link(o)
    o.parent, o.location, o.visible_shadow = root, at, False
    data.materials.append(material)
    return o


def _plate(root, x, y, z, w, h, material, size=None):
    """A flat w x h piece, x = its left end, y = its middle (so a bar grows from its left). size: the image's, cropped to
    w x h."""
    import bpy
    me = bpy.data.meshes.new("visual_plate")
    me.from_pydata([(0, -0.5, 0), (1, -0.5, 0), (1, 0.5, 0), (0, 0.5, 0)], [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new()
    for loop in me.loops:
        u, v, _ = me.vertices[loop.vertex_index].co
        uv.data[loop.index].uv = wall_pictures.panel_uv(u * 2 - 1, v * 2, size, (w, h)) if size else (u, v + 0.5)
    o = _add("visual_plate", me, root, (x, y, z), material)
    o.scale = (w, h, 1)
    return o


def _text(root, text, x, y, z, size, colour, align):
    import blender_sets
    import bpy
    cu = bpy.data.curves.new("visual_text", "FONT")
    cu.body, cu.align_x, cu.size = text, align, size / CAP
    for path in blender_sets.SIGN_FONTS:
        try:
            cu.font = bpy.data.fonts.load(path, check_existing=True)
            break
        except Exception:
            continue                                     # no such font: Blender's own
    return _add("visual_text", cu, root, (x, y, z), _mat(colour))


def _wide(text):
    """A text's width for capitals 1 high, measured."""
    import bpy
    o = _text(None, text, 0, 0, 0, 1, WHITE, "LEFT")
    bpy.context.view_layer.update()                      # (its size is 0 before)
    w = o.dimensions.x
    bpy.data.objects.remove(o)
    return w


def group(visual, w, h, style="float"):
    """The visual as parts in a w x h box round an empty: x to the right, y up, facing +z, so it can hang
    anywhere. Only style "float" has the plates, edges and glow that keep it readable over any room."""
    root = B.empty("visual_root")
    loose, z = style == "float", 0.004 * max(w, h)       # z: what lies over what
    ink = lambda colour: INK.get(style, {}).get(colour, colour)                                  # noqa: E731
    if visual["kind"] in DRAWN:
        path = str(PROJECT / visual["file"])
        mat = _mat(image=path)
        size = next(n for n in mat.node_tree.nodes if n.type == "TEX_IMAGE").image.size
        if visual["kind"] == "icon":
            k = min(w / size[0], h / size[1]) * (0.94 if loose else 1)
            if loose:
                _plate(root, -w / 2, 0, 0, w, h, _mat("#fff6d8", glow=True))
            _plate(root, -size[0] * k / 2, 0, z, size[0] * k, size[1] * k, mat)
        else:
            edges = [(0, DARK), (0.025, WHITE), (0.05, None)] if loose else [(0, None)]
            for n, (e, colour) in enumerate(edges):
                e *= w
                _plate(root, e - w / 2, 0, n * z, w - 2 * e, h - 2 * e, _mat(colour) if colour else mat, None if colour else size)
    else:
        fit = lambda s: min(w / s["w"], h / s["h"])                                              # noqa: E731
        sheet = max(sheets(visual, _wide), key=lambda s: fit(s) * min(r[3] for r in s["rows"]))
        k = fit(sheet)
        x0, y0 = -sheet["w"] * k / 2, sheet["h"] * k / 2
        if loose and sheet["bars"]:
            _plate(root, x0, 0, 0, sheet["w"] * k, sheet["h"] * k, _mat(DARK))
        for x, y, long, high, colour in sheet["bars"]:
            _plate(root, x0 + x * k, y0 - y * k, z, long * k, high * k, _mat(ink(colour)))["grows"] = long * k
        steps = [n for _, n in visual.get("at") or []] or (counted(visual["value"]) if visual.get("count") and visual["kind"] == "number" else [])
        if visual.get("at"):
            root["at"] = [float(t) for t, _ in visual["at"]]
        root["steps"], unit = len(steps), visual.get("unit") or ""
        final = figure(visual["value"], unit)[0] if steps else ""
        for n, (text, x, y, size, colour, align) in enumerate(sheet["rows"]):
            for step, t in enumerate([figure(v, unit)[0] + text[len(final):] for v in steps] if steps and not n else [text]):
                at = (x0 + x * k, y0 - y * k)
                parts = [_text(root, t, *at, 2 * z, size * k, ink(colour), align)]
                if loose and not sheet["bars"]:          # its dark edge: 8 shifted copies (a font's own offset grew spikes)
                    parts.append(_text(root, t, *at, z, size * k, DARK, align))
                    for _ in range(7):
                        parts.append(parts[1].copy())
                        B.scene.collection.objects.link(parts[-1])
                    for i, o in enumerate(parts[1:]):
                        o.location.x += 0.14 * k * math.cos(i * math.tau / 8)
                        o.location.y += 0.14 * k * math.sin(i * math.tau / 8)
                for o in parts if steps and not n else []:
                    o["step"] = step
    if visual.get("cross"):
        # over a drawing thin, under letters (over bars) thick: either way what is crossed out can still be read
        drawn, on = visual["kind"] in DRAWN, {"icon": (4, 5), "picture": (4, 5), "bars": (1.2, 1.6)}.get(visual["kind"], (0.2, 0.6))
        thick = (0.07 if drawn else 0.12) * min(w, h)
        x, y = w / 2 - 0.8 * thick, h / 2 - 0.8 * thick          # its dark edge ends where the box does: a face may be next to it
        for layer, wider, colour in [(on[0], 1.6, DARK), (on[1], 1, RED)][0 if loose else 1:]:
            for s in (1, -1):
                more = thick * (wider - 1) / 2
                a = math.atan2(y * s, x)
                o = _plate(root, -x - more * math.cos(a), -y * s - more * math.sin(a), layer * z,
                           2 * math.hypot(x, y) + 2 * more, thick * wider, _mat(ink(colour)))
                o.rotation_euler.z = a
    return root


def _first_hit(graph, eye, way, long, skip=()):
    """How far along the way (a unit vector) the first thing is that shows in the picture, None = nothing within long. skip: the
    roots of people who don't count."""
    gone = 0.0
    for _ in range(30):
        hit, at_, normal, _, o, _ = B.scene.ray_cast(graph, eye + way * gone, way, distance=long - gone)
        if not hit:
            return None
        gone = (at_ - eye).length + 1e-3
        over, up = False, o
        while up is not None:
            over, up = over or up.name in skip, up.parent
        culled = normal.dot(way) > 0 and any(s.material and s.material.use_backface_culling for s in o.material_slots)
        if not (over or o.hide_render or culled or o.name.startswith("fx_")):       # (a flake or a spark is no scenery)
            return gone
    return None


def _nearer(cam, corners, depth, at, people):
    """The depth just before the nearest scenery that would cover the box, at most `depth`. She may stand in front of it."""
    import bpy
    for fr in at:
        B.scene.frame_set(fr)
        graph, eye = bpy.context.evaluated_depsgraph_get(), cam.matrix_world.translation.copy()
        for c in corners:
            way = cam.matrix_world @ (B.Vector(c) * depth) - eye
            gone = _first_hit(graph, eye, way.normalized(), way.length, people)
            if gone is not None:
                depth = min(depth, depth * gone / way.length * 0.97)
    return max(depth, cam.data.clip_start * 1.5)


def _hang(visual, box, cam, f0, a, b, start, depth, people):
    """One shot's copy on that shot's camera, keyed on every frame it's seen."""
    fps, lens = B.FPS, cam.data.lens
    unit = [place((x, y, x, y), lens, 1, cam.data.shift_y)[:2] for x in (box[0] + (box[2] - box[0]) * i / 24 for i in range(25))
            for y in (box[1] + (box[3] - box[1]) * i / 24 for i in range(25))]        # (3 x 3 missed a drone's thin arm)
    depth = _nearer(cam, [(x, y, -1) for x, y in unit], depth, sorted({f0 + a, f0 + (a + b) // 2, f0 + b}), people)
    root = group(visual, *place(box, lens, depth, 0)[2:])
    root.parent = cam
    for fr in {1, f0 + a - 1, f0 + b + 1} - {0}:         # any other camera could see it hang there
        if not f0 + a <= fr <= f0 + b:
            root.scale = (0, 0, 0)
            root.keyframe_insert("scale", frame=fr)
    for fr in range(f0 + a, f0 + b + 1):
        age = (fr - start + 1) / fps
        if cam.data.animation_data:                      # the POV camera's lens shift is keyed; any other stays (slow)
            B.scene.frame_set(fr)
        x, y, _, _ = place(box, lens, depth, cam.data.shift_y + bob(age))
        root.location, root.scale = (x, y, -depth), [pop(age)] * 3
        root.keyframe_insert("location", frame=fr)
        root.keyframe_insert("scale", frame=fr)
        _move(root, age, fr, fr == f0 + a)
    return root.name


def _move(root, age, fr, first):
    """Keys what moves in a group: bars grow, a number counts."""
    for o in root.children:
        if "grows" in o:
            o.scale.x = o["grows"] * max(0.01, B.smooth(age / GROW))
            o.keyframe_insert("scale", index=0, frame=fr)
        if "step" in o:
            hide = o["step"] != (said_at(age, root["at"]) if "at" in root else step_at(age, root["steps"]))
            if hide != o.hide_render or first:
                o.hide_render = hide
                o.keyframe_insert("hide_render", frame=fr)


def _on_board(visual, surface):
    """The group on a board or a screen, and its (width, height)."""
    import bpy
    w, h, style, drawn = surface["w"], surface["h"], surface["style"], visual["kind"] in DRAWN
    fill, stuck = False, False
    if drawn:
        img = bpy.data.images.load(str(PROJECT / visual["file"]), check_existing=True)
        loose, shape = visual["kind"] == "icon" and img.pixels[3] < 0.5, img.size[0] / img.size[1]       # cut out: see-through corner
        fill = not loose and abs(shape / (w / h) - 1) < 0.15 and (style != "marker" or visual["kind"] == "icon")
        stuck = not loose and not fill and style != "screen"
    k = 1 if fill or drawn and style == "screen" and not loose else 0.9
    iw, ih = (w * k, h * k) if not drawn or fill else (min(w * k, h * k * shape), min(h * k, w * k / shape))
    root = group(visual, iw, ih, style)
    z = 0.002 * max(w, h)
    if style == "screen" and not fill:
        _plate(root, surface["under"][0], 0, -z, surface["under"][1] - surface["under"][0], h, _mat(SLIDE))
    if stuck:
        edge = 0.03 * ih
        _plate(root, -iw / 2 - edge, 0, -z, iw + 2 * edge, ih + 2 * edge, _mat(PAPER))
        for s in (-1, 1):
            tape = _plate(root, s * iw / 2 - 0.1 * ih, ih / 2, 6 * z, 0.2 * ih, 0.07 * ih, _mat(TAPE))
            tape.rotation_euler.z = -0.6 * s
    root.location = B.Vector(surface["pos"]) + B.Vector((*(v - p for v, p in zip(out_of(surface, 0, 2 * z), surface["pos"])), 0))
    root.rotation_euler = (math.pi / 2, 0, surface["rot"])
    return root, iw, ih


def _show(visual, shots, cams, start):
    """One sentence's picture on the place's board or screen, keyed over the shots it's seen in; what can be seen of it goes into
    their timing."""
    import bpy
    from bpy_extras.object_utils import world_to_camera_view
    root, w, h = _on_board(visual, visual["surface"])
    seen = {fr for _, _, info, a, b, _ in shots for fr in range(info["f0"] + a, info["f0"] + b + 1)}
    for fr in sorted({1, *(f + s for f in seen for s in (-1, 1))} - seen):
        if fr > 0:
            root.scale = (0, 0, 0)
            root.keyframe_insert("scale", frame=fr)
    for fr in sorted(seen):
        root.scale = [min(1, pop((fr - start + 1) / B.FPS))] * 3       # (no overshoot: it would stick out over the board's edge)
        root.keyframe_insert("scale", frame=fr)
        _move(root, (fr - start + 1) / B.FPS, fr, fr == min(seen))
    mine = {o.name for o in (root, *root.children)}
    for k, on, info, a, b, _ in shots:
        cam, clear, box = cams[info["f0"]], [], None
        for fr in sorted({info["f0"] + (a + b) // 2, info["f0"] + b}):
            B.scene.frame_set(fr)
            root.scale = (1, 1, 1)                       # (it may still be popping in)
            bpy.context.view_layer.update()
            graph, eye = bpy.context.evaluated_depsgraph_get(), cam.matrix_world.translation.copy()
            for i in range(35):
                p = root.matrix_world @ B.Vector(((i % 7 / 6 - 0.5) * w * 0.94, (i // 7 / 4 - 0.5) * h * 0.94, 0.0))
                v = world_to_camera_view(B.scene, cam, p)
                clear.append(v.z > 0 and 0 <= v.x <= 1 and 0 <= v.y <= 1
                             and _first_hit(graph, eye, (p - eye).normalized(), (p - eye).length - 0.06, mine) is None)
            vs = [world_to_camera_view(B.scene, cam, root.matrix_world @ B.Vector((x * w / 2, y * h / 2, 0))) for x in (-1, 1) for y in (-1, 1)]
            if min(v.z for v in vs) > 0:
                box = [max(0, min(v.x for v in vs)), max(0, 1 - max(v.y for v in vs)), min(1, max(v.x for v in vs)), min(1, 1 - min(v.y for v in vs))]
        step = max(1, round(B.FPS / 12))
        info["visual"] = {"boxes": [[fr, *(round(v, 4) for v in box)] for fr in sorted({*range(a, b + 1, step), b})]
                          if box and box[0] < box[2] and box[1] < box[3] else [], "shown": round(sum(clear) / len(clear), 2)}
        print(f"[visuals] shot {k + 1}: {visual['kind']} on the {visual['surface']['style']} surface, {info['visual']['shown']:.0%} of it seen")
    return root.name


def by_shot(shot_cams, timing):
    """{shot's first frame: its camera}; a shot filmed by two (the Desk: her, then the monitor from the picture's frame on,
    blender_build.cam_spans) gets the last: the picture is only seen in that one."""
    return {next((i["f0"] for i in timing if i["f0"] <= f0 < i["f0"] + i["n"]), f0): cam for cam, f0, _ in shot_cams}


def build(helpers, shot_cams, timing, depths):
    """Hangs every visual of the episode (helpers.EP) beside her or on the place's board and writes into timing (blender_build's
    shot_info) where: "visual": {"boxes": [[frame in the shot, left, top, right, bottom], ...], "shown": 1 or 0 = it didn't fit
    (on a board: the share of it seen), "side"}.
    depths: what blender_faces.measure gave."""
    import bpy
    global B
    B = helpers
    cams, sentences, step = by_shot(shot_cams, timing), [], max(1, round(B.FPS / 12))
    people = {t["rig"].root.name for t in [*B.TRACKS.values(), *B.CAST_TRACKS.values()] if hasattr(t.get("rig"), "root")}
    if B.EP.get("cast"):
        people |= {root.name for root in B.blender_cast.FACES.values()}
    for k, (s, info) in enumerate(zip(B.EP["shots"], timing)):
        on = s.get("visual_on")
        if not on or B._is_cutaway(s):
            continue
        info["visual"] = {"boxes": [], "shown": 0}
        a, b = frames(on, info["n"], B.FPS)
        faces = {who: [p for p in pts if a - step <= p[0] <= b] for who, pts in info["face"].items()} if "face" in info else None
        if on["pop"] or not sentences:                   # (a sentence that goes on from another scene: long popped in)
            sentences.append((info["f0"] + a if on["pop"] else -999, []))
        sentences[-1][1].append((k, on, info, a, b, (faces, s.get("camera") == "fisheye")))
    old, done = None, set()
    if B.EP.get("_resume_frames"):                       # frames are kept: the new ones' floats must be on their side
        try:
            old = json.loads((Path(B.argv[0]).parent / "timing.json").read_text(encoding="utf-8"))["shots"]
        except (OSError, ValueError, KeyError):
            pass
    for start, shots in sentences:
        try:
            visual, kinds = shots[0][1], []
            if visual["place"] == "surface":
                done.add(_show(visual, shots, cams, start))
                continue
            if visual["kind"] in DRAWN:
                kinds = [(DRAWN[visual["kind"]], SMALL, 1)]
            else:
                for s in sheets(visual, _wide):
                    least = smallest(s)
                    kinds += [(s["w"] / s["h"], w, min(r[3] for r in s["rows"]) / s["w"]) for w in (least, max(BIG, least))]
            side, found = boxes(kinds, [x[5] for x in shots], visual.get("side") or kept_side(old, [x[0] for x in shots]))
            for (k, _, info, a, b, (faces, _)), box in zip(shots, found):
                if not box:
                    print(f"[visuals] shot {k + 1}: " + ("the faces weren't measured" if faces is None else "no room beside the faces"))
                    continue
                far = max(depths.get(info["f0"], {}).values(), default=3) + BEHIND
                done.add(_hang(visual, box, cams[info["f0"]], info["f0"], a, b, start, far, people))
                info["visual"] = {"boxes": [[fr, *(round(v, 4) for v in box)] for fr in sorted({*range(a, b + 1, step), b})],
                                  "shown": 1, "side": side}
                print(f"[visuals] shot {k + 1}: {visual['kind']} at {[round(v, 2) for v in box]}")
        except Exception as e:                           # an odd visual or a missing file never ends a render
            print(f"[visuals] shot {shots[0][0] + 1}: not shown: {e!r}")
            for root in [o for o in B.scene.objects if o.name.startswith("visual_root") and o.name not in done]:
                for o in [*root.children, root]:         # half built or half keyed, it would hang about in other shots
                    bpy.data.objects.remove(o)
    B.scene.frame_set(1)
