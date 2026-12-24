"""Sentence captions ("build" style): which word goes where, when, how big and in what colour (plan), and their ASS
lines (ass_lines). Measured with the real font so a block never runs off the frame, and placed as near the middle as it
gets without ever covering a face (_spot)."""
import math
import random
import re

import fonts
from desktop import _c, _esc, _rect, _t

STYLE = "build"
WORD = 0.052                 # a word's size, share of the frame height
BIG = 0.115                  # the big word's
LEADING = 1.0                # line height as a share of the size
STEP = 0.025                 # each text line starts this share of the width further right
LEFT, RIGHT = 0.06, 0.95     # share of the width the words may use
TOP, BOTTOM = 0.06, 0.86     # share of the height the words may use
EDGE = 0.935                 # the last resort's BOTTOM: right above the watermark
# (word, big word) as a share of the height; smaller only when there's no room. 0.042 = the smallest that reads on a phone
SIZES = ((WORD, BIG), (0.047, 0.104), (0.042, 0.093))
SMALL_HEAD = 0.15            # a head shorter than this is filmed from afar: words under it would hide all of her
LOW = 0.3                    # a block starting below this share leaves the top to a status tag
MAX_LINES = 4                # text lines in a block, the big word's line included
GREY, WHITE, RED = "#c8c4d4", "#ffffff", "#ff2e3a"
COLORS = ["#ff8ab4", "#ffd05a", "#36d6c3", "#8fb8ff"]
RED_WORDS = {"no", "not", "never", "wrong", "killed", "dead", "fake", "false", "lie", "lies"}
POWER = RED_WORDS | {"nothing", "half", "zero", "twist", "opposite"}
# words that carry nothing: never coloured, and big only when a line has nothing better
DULL = set("""come comes came go goes going went get gets got make makes made wore said says asked take takes took
several whole really thing things people same some many much into only than then they them have has had been were with
when from about""".split())
EMOJI = re.compile("[\u200d\u20e3\u2300-\u23ff\u2600-\u27bf\u2b00-\u2bff\ufe0f\U0001f000-\U0001faff]")
BREAKS = ",.!?;:"
CYAN = "#22e6ff"             # the big word's split: a red copy left, a cyan one right
SPARKLE_GAP = 1.2            # seconds between two sparkles
SPARKLE_BIG = 0.3            # a sparkle's volume on the big word: the loudest one in these videos
HUD_OK = {"label", "card", "dialog", "hp", "gauge", "arrow", "status"}     # overlays that may stay beside this text

TURN_RX = re.compile(r"(?i)^\W*(?:[\w']+\W+){0,3}?(but|actually|except|turns out|instead|plot twist|nope|wrong|"
                     r"the truth|the real|the catch|here's the thing)\b")


def turn_line(spans):
    """Which spoken line is the turn: the first from a third of the way in (never the last) that opens with a turn
    word ("But...", "Actually...", "Turns out..."); None when none does."""
    n = len(spans)
    for i in range(max(1, int(n * 0.35)), n - 1):
        if TURN_RX.search(re.sub(r"\[[^\]]*\]", "", spans[i]["text"])):
            return i
    return None


def is_on(cap):
    return (cap or {}).get("style") == STYLE


def _drawable(w):
    """The word without emoji (the font has none); "" when no letter or digit is left."""
    w = EMOJI.sub("", w)
    return w if any(c.isalnum() for c in w) else ""


def _norm(w):
    return re.sub(r"[^\w']", "", w.lower())


def roles(words, small, turn=False, allow_big=True):
    """One role a word: small (grey filler), plain, key (coloured), big (the line's one big word), stamp (a turn's big)."""
    norm = [_norm(w) for w in words]
    out = ["small" if n in small else "plain" for n in norm]
    big = None
    if allow_big and len(words) >= 4:
        for i, n in enumerate(norm):
            if n in POWER or any(c.isdigit() for c in n):
                big = i
        if big is None:
            last = [i for i in range(len(words) - 4, len(words)) if len(norm[i]) >= 4 and norm[i] not in small]
            big = max([i for i in last if norm[i] not in DULL] or last, default=None)
    strong = [n in RED_WORDS or any(c.isdigit() for c in n) for n in norm]
    keys = sorted((i for i, n in enumerate(norm) if i != big and out[i] != "small"
                   and (strong[i] or (len(n) >= 4 and n not in DULL))),
                  key=lambda i: (strong[i], len(norm[i])), reverse=True)
    most = 1 if len(words) <= 6 else 2 if len(words) <= 12 else 3
    chosen = []
    for i in keys:
        if len(chosen) < most and not {i - 1, i + 1} & set(chosen):
            chosen.append(i)
    for i in chosen:
        out[i] = "key"
    if big is not None:
        out[big] = "stamp" if turn else "big"
    return out


def _lines(items, W, H, font, sizes=SIZES[0]):
    """Lay a block's words out: [[(index, x, size)]] per text line. The big word is alone on its line; a word too
    wide for the space left of RIGHT gets a smaller size."""
    lines, cur, x = [], [], 0.0
    for i, it in enumerate(items):
        big = it["role"] in ("big", "stamp")
        size = sizes[big] * H
        if big and cur:
            lines.append(cur)
            cur = []
        xs = x if cur else LEFT * W + STEP * W * len(lines)
        w = fonts.text_width(it["text"], font, size)
        if cur and xs + w > RIGHT * W:
            lines.append(cur)
            cur = []
            xs = LEFT * W + STEP * W * len(lines)
        if xs + w > RIGHT * W:
            size *= (RIGHT * W - xs) / w * 0.999
            w = fonts.text_width(it["text"], font, size)
        cur.append((i, xs, size))
        x = xs + w + fonts.text_width(" ", font, size)
        if big:
            lines.append(cur)
            cur = []
    return lines + ([cur] if cur else [])


def _blocks(items, W, H, font, sizes=SIZES[0], rows=MAX_LINES):
    """Split a script line's words into blocks of at most `rows` text lines, breaking after punctuation if possible."""
    blocks, cur = [], []
    for it in items:
        if not cur or len(_lines(cur + [it], W, H, font, sizes)) <= rows:
            cur.append(it)
            continue
        first = _lines(cur, W, H, font, sizes)[-1][0][0]
        cut = max((j for j in range(first, len(cur)) if cur[j]["raw"][-1:] in BREAKS and rows > 1), default=len(cur) - 1)
        blocks.append(cur[:cut + 1])
        cur = cur[cut + 1:] + [it]
    if rows > 1 and blocks and len(cur) == 1 and cur[0].get("role") in ("big", "stamp") \
            and len(blocks[-1]) > 1 and blocks[-1][-1]["raw"][-1:] not in BREAKS:
        cur.insert(0, blocks[-1].pop())                       # a lone big word brings the one before it along
    return blocks + ([cur] if cur else [])


def _reach(w, size, wide):
    """How far a word gets past its own box while it lands (the pop, the stamp's frame tilted at 160 %), outline included."""
    if w["role"] == "stamp":
        tilt = math.sin(math.radians(4))
        return 0.8 * (wide + 10 + size * tilt) - wide / 2, 0.8 * (size + (wide + 10) * tilt) - size / 2
    over = 0.06 if w["role"] == "big" else 0
    return over * wide + 3, over * size + 2


def _layout(blk, W, H, font, sizes):
    """(the block's words with their place in it, its height): every text line centred, each a step further right."""
    out, y, lines = [], 0.0, _lines(blk, W, H, font, sizes)
    for n, row in enumerate(lines):
        wides = [fonts.text_width(blk[i]["text"], font, size) for i, _, size in row]
        width = row[-1][1] + wides[-1] - row[0][1]
        left = (W - width) / 2 + STEP * W * (n - (len(lines) - 1) / 2)
        dx = max(LEFT * W, min(RIGHT * W - width, left)) - row[0][1]
        for (i, x, size), wide in zip(row, wides):
            rx, ry = _reach(blk[i], size, wide)
            out.append({**blk[i], "x": x + dx, "dy": y, "size": size, "x0": x + dx - rx, "x1": x + dx + wide + rx,
                        "y0": y - ry, "y1": y + size + ry})
        y += max(size for _, _, size in row) * LEADING
    return out, y


def _spot(parts, boxes, W, H, hair, bottom=BOTTOM):
    """The top (pixels) nearest the middle where no word of `parts` [(words, height, from, to)] touches a box while it's
    shown; None = there is none. hair: keep clear of her ears and hair too, not only the face."""
    words = [(w, max(a, w["t"]), b) for ws, _, a, b in parts for w in ws if w["t"] < b]
    x0, x1 = min(w["x0"] for w, _, _ in words), max(w["x1"] for w, _, _ in words)
    height = max(p[1] for p in parts)
    taken, over = set(), []
    for t0, t1, left, ears, top, right, chin in boxes:
        if left * W >= x1 or right * W <= x0:
            continue
        for w, a, b in words:
            if a < t1 and b > t0:
                taken.add(((ears if hair else top) * H - w["y1"], chin * H - w["y0"]))
                if 0 < chin - ears < SMALL_HEAD and ears < top:
                    over.append(chin * H)
    lo, hi = TOP * H, bottom * H - height
    mid = (H - height) / 2
    free = [y for y in {min(max(mid, lo), hi), lo, hi, *(v for iv in taken for v in iv)}
            if lo <= y <= hi and not any(a + 1e-6 < y < b - 1e-6 for a, b in taken)]
    # filmed from afar the words go over her head: under it they'd hide all of her
    return min(free, key=lambda y: (abs(y - mid) + (0.3 * H if over and y >= min(over) - 1 else 0), y), default=None)


def _moves(words, height, a, b, cuts, boxes, W, H, hair, bottom):
    """[(from, to, top)] with as few moves as possible, only ever at a camera cut; top None = no room in that shot."""
    at, out = [a, *(c for c in cuts if a < c < b), b], []
    while len(at) > 1:
        for j in range(len(at) - 1, 0, -1):
            y = _spot([(words, height, at[0], at[j])], boxes, W, H, hair, bottom)
            if y is not None or j == 1:
                out.append((at[0], at[j], y))
                at = at[j:]
                break
    return out


MIN_SHOWN = 0.12       # seconds a caption group is on screen at least
SAY_CHAR = 0.06        # seconds one letter takes to say, about: how long a group stays whose own time is missing


def chunk_starts(starts, weights, end):
    """When each caption group of a line comes on, so that no two are ever drawn over each other: one said faster than
    MIN_SHOWN keeps the next one waiting that long, one without a time of its own (Whisper missed "See?" and gave
    "Already" its start) gets its share by word length, and none comes on too late to be seen before the shot's `end`.
    Every other start is left alone."""
    n = len(starts)
    said = [min(s, max(0.0, end - MIN_SHOWN * (n - k))) for k, s in enumerate(starts)]
    t, i = list(said), 0
    while i < n:
        j = i + 1                                      # i .. j - 1 share the time up to the next good start
        while j < n and t[j] - t[i] < MIN_SHOWN * (j - i) - 1e-6:
            j += 1
        for k in range(i, j - 1):
            rem, left = (t[j] if j < n else end) - t[k], j - k
            low = min(MIN_SHOWN, rem / left)
            share = min(weights[k] * SAY_CHAR, rem * weights[k] / sum(weights[k:j])) if said[k + 1] - said[k] < 0.04 else 0.0
            t[k + 1] = t[k] + min(max(low, share, said[k + 1] - t[k]), rem - low * (left - 1))
        i = j
    return t


def _timed(blocks, end):
    """Blocks that leave the moment they come on (Whisper gave "Number" and "2:" one time) get a moment of their own."""
    starts = [b[0]["t"] for b in blocks]
    if all(a < b for a, b in zip(starts, starts[1:] + [end])):
        return blocks
    on = chunk_starts([t - starts[0] for t in starts], [sum(len(w["text"]) + 2 for w in b) for b in blocks], end - starts[0])
    return [[{**w, "t": max(w["t"], starts[0] + t) if k else starts[0] + t} for k, w in enumerate(b)]
            for b, t in zip(blocks, on)]


def _place(items, end, cuts, boxes, W, H, font):
    """A script line's blocks and where they sit: [(words, [(from, to, top)])]. The whole line keeps one place; without
    one each block gets its own; then a block may move at a camera cut; then fewer words at once."""
    tries = [(how, rows, hair, sizes, BOTTOM) for how, rows, all_sizes in
             (("line", MAX_LINES, SIZES), ("block", MAX_LINES, SIZES), ("cut", MAX_LINES, SIZES), ("cut", 2, SIZES[-1:]))
             for hair in (True, False) for sizes in all_sizes]
    tries.append(("cut", 1, False, (SIZES[-1][0],) * 2, EDGE))          # eyes only: one plain row, under her chin
    for how, rows, hair, sizes, bottom in tries:
        blocks = _blocks(items, W, H, font, sizes, rows)
        if how != "line":
            blocks = _timed(blocks, end)
        ends = [b[0]["t"] for b in blocks[1:]] + [end]
        parts = [(*_layout(b, W, H, font, sizes), b[0]["t"], e) for b, e in zip(blocks, ends)]
        if how == "line":
            y = _spot(parts, boxes, W, H, hair)
            out = [(ws, [(a, b, y)]) for ws, _, a, b in parts]
        else:
            out = [(ws, _moves(ws, h, a, b, cuts if how == "cut" else (), boxes, W, H, hair, bottom))
                   for ws, h, a, b in parts]
        if all(y is not None for _, spots in out for _, _, y in spots):
            return out
    print("  (sentence text: a face fills the whole frame - those words aren't drawn there)")
    return out


def word_times(shot, count):
    """When each word is said, from the voice; None when they don't fit the line (then: spread by length)."""
    wt = shot.get("word_t")
    return wt if isinstance(wt, list) and len(wt) == count and all(isinstance(t, (int, float)) for t in wt) else None


def same_line(shots, group, last, k):
    """Shot k carries on the script line that shot `last` ended: one beat group all the way (silent shots too)."""
    return group is not None and all(s.get("beat_group") == group for s in shots[last + 1:k + 1])


def _script_lines(shots, timing, lead_default, clean):
    """[{shots: (k0, k1), words: [{raw, text, t}], end, text}] - consecutive shots sharing a beat_group are one line."""
    fps = float(timing["fps"])
    out = []
    for k, (s, t) in enumerate(zip(shots, timing["shots"])):
        raw = re.sub(r"\[[^\]]*\]", "", str(s.get("line") or "")).split()
        talk = float(s.get("talk") or 0.0)
        if not t or not raw or talk <= 0:
            continue
        t0 = (t["f0"] - 1) / fps + float(s.get("lead", lead_default))
        wt = word_times(s, len(raw))
        if not wt:
            weights = [len(w) + 2 for w in raw]
            wt, acc = [], 0.0
            for w in weights:
                wt.append(acc / sum(weights) * talk)
                acc += w
        words = [{"raw": w, "text": _drawable(clean(w)), "t": t0 + float(d)} for w, d in zip(raw, wt)]
        g = s.get("beat_group")
        if out and out[-1]["group"] == g and same_line(shots, g, out[-1]["shots"][1], k):
            out[-1]["shots"] = (out[-1]["shots"][0], k)
            out[-1]["words"] += words
        else:
            out.append({"group": g, "shots": (k, k), "words": words})
    for ln in out:
        ln["text"] = " ".join(w["raw"] for w in ln["words"])
    return out


def plan(shots, timing, res, font, small, lead_default, boxes=(), clean=lambda w: w):
    """One dict a word: text, t (said), end (its block leaves), x, y (top left, \\an7), size, role, color, line, block, low
    (the top of the frame is free). still: the same word again in another place after a cut.
    boxes: [(from, to, left, ear top, forehead top, right, chin)] in seconds and shares of the frame - the faces, and
    anything else with a place of its own (ear top = its top)."""
    W, H = res
    fps = float(timing["fps"])
    lines = _script_lines(shots, timing, lead_default, clean)
    turn = turn_line(lines)
    cuts = [(t["f0"] - 1) / fps for t in timing["shots"]]
    out, block_no, color_no, last_big = [], 0, 0, False
    for n, ln in enumerate(lines):
        items = [w for w in ln["words"] if w["text"]]          # an emptied word keeps its time slot but isn't drawn
        if not items:
            continue
        is_turn = n == turn
        pictured = any(s.get("visual_on") or s.get("act") for k, s in enumerate(shots) if ln["shots"][0] <= k <= ln["shots"][1]
                       or ln["group"] is not None and s.get("beat_group") == ln["group"])       # a picture is its big thing
        rs = roles([w["text"] for w in items], small, turn=is_turn,
                   allow_big=not pictured and (is_turn or not (last_big and len(items) < 6)))
        last_big = any(r in ("big", "stamp") for r in rs)
        for w, r in zip(items, rs):
            w["role"] = r
            if r in ("small", "plain"):
                w["color"] = GREY if r == "small" else WHITE
            elif r == "stamp" or _norm(w["text"]) in RED_WORDS:
                w["color"] = RED
            else:
                w["color"] = COLORS[color_no % len(COLORS)]
                color_no += 1
        last = timing["shots"][ln["shots"][1]]
        for words, spots in _place(items, (last["f0"] - 1 + last["n"]) / fps, cuts, boxes, W, H, font):
            shown = set()
            for a, b, y in spots:
                for k, w in enumerate(words):
                    if y is None or w["t"] >= b:
                        continue
                    out.append({"text": w["text"], "t": max(a, w["t"]), "end": b, "x": w["x"], "y": y + w["dy"],
                                "size": w["size"], "role": w["role"], "color": w["color"], "line": n, "block": block_no,
                                "low": y >= LOW * H, "still": k in shown})
                    shown.add(k)
                block_no += 1
    return out


def sparkles(words, mode="all", taken=()):
    """[(seconds, volume)]: one sparkle a script line at most, as its big word lands, else (quieter) its first coloured
    one. Never two within SPARKLE_GAP (a big word wins), never on another sound (taken = their times)."""
    if mode == "off":
        return []
    pick = {}                                                   # line -> (volume, seconds)
    for w in words:
        if w.get("still"):
            continue
        if w["role"] in ("big", "stamp"):
            pick[w["line"]] = (SPARKLE_BIG, w["t"])
        elif w["role"] == "key" and mode != "big":
            pick.setdefault(w["line"], (0.12, w["t"]))
    out = []
    for volume, t in sorted(pick.values(), key=lambda x: (-x[0], x[1])):
        if all(abs(t - o) >= SPARKLE_GAP for o, _ in out) and all(abs(t - o) >= 0.35 for o in taken):
            out.append((t, volume))
    return sorted(out)


def picture_sparkles(pops, heads, res, seed=0):
    """Dialogue lines: squares fly out around each picture on cue as it pops in, like the big word's. pops: [(from, to, left,
    top, right, bottom)], heads: [(from, to, left, top, right, bottom)] in seconds and shares of the frame: none crosses one."""
    W, H = res
    out = []
    for n, (a, b, l, top, r, bottom) in enumerate(pops):
        rnd = random.Random(seed * 1000 + n)                         # the same video draws the same squares
        cx, cy, reach = (l + r) / 2 * W, (top + bottom) / 2 * H, 0.1 * W
        near = [(x0 * W, y0 * H, x1 * W, y1 * H) for t0, t1, x0, y0, x1, y1 in heads if t0 < b and t1 > a]
        spots = []
        for k in range(48):                                          # (a blocked one tries again elsewhere)
            way = (k + rnd.uniform(-0.4, 0.4)) * math.tau / 8
            dx, dy, far = math.cos(way), math.sin(way), rnd.uniform(0.6, 1.3) * reach
            w, h = (r - l) * W / 2, (bottom - top) * H / 2
            path = [(cx + dx * (w * s + far * e), cy + dy * (h * s + far * e)) for s, e in ((0.7, 0), (0.85, 0.5), (1, 1))]
            if not any(x0 < x < x1 and y0 < y < y1 for x, y in path for x0, y0, x1, y1 in near):
                spots.append((path[0], path[-1]))
            if len(spots) == 8:
                break
        for k, ((x0, y0), (x1, y1)) in enumerate(spots):
            px = round((5 if k < 6 else 4) * W / 216)         # (a dark edge: on a pale wall they were gone)
            out.append(rf"Dialogue: 23,{_t(a)},{_t(b)},Mark,,0,0,0,,{{\an5\move({x0:.1f},{y0:.1f},{x1:.1f},{y1:.1f},0,500)"
                       rf"\bord{round(W / 216)}\shad0\1a&H00&\3a&H00&\3c{_c('#101018')}&\c{_c(COLORS[k % len(COLORS)])}&\fad(0,250)\p1}}{_rect(px, px)}")
    return out


def styles(font):
    """The ASS style. Not bold: the words are placed by the regular face's widths."""
    return [f"Style: Build,{font},20,&H00FFFFFF,&H00FFFFFF,{_c('#101018')},{_c('#101018')},"
            "0,0,0,0,100,100,0,0,1,1,0,7,0,0,0,1"]


def ass_lines(words, res, font, seed=0):
    """Dialogue lines (layers 20-29) for plan()'s words. The big word and the stamp scale from their middle (\\an5)."""
    out = []

    def add(layer, a, b, tags, text):
        out.append(f"Dialogue: {layer},{_t(a)},{_t(b)},Build,,0,0,0,,{{{tags}}}{text}")

    focus = r"\blur3\alpha&HFF&\t(0,140,\blur0\alpha&H00&)"
    for n, w in enumerate(words):
        # 10 ms early: rounded to ASS's hundredths, a word stayed on for a frame after the cut
        text, a, b, size = _esc(w["text"]), w["t"], w["end"] - 0.01, round(w["size"])
        if not text:
            continue
        look = rf"\fs{size}\c{_c(w['color'])}&"
        land = "" if w.get("still") else focus                      # moved at a cut: simply there, not landing again
        if w["role"] not in ("big", "stamp"):
            add(22, a, b, rf"\pos({w['x']:.1f},{w['y']:.1f}){look}{land}", text)
            continue
        wide = fonts.text_width(text, font, size)
        cx, cy = w["x"] + wide / 2, w["y"] + size / 2
        if w["role"] == "stamp":
            pop = rf"\an5\pos({cx:.1f},{cy:.1f})\frz4" + (r"\fscx160\fscy160\t(0,120,\fscx100\fscy100)" if land else "")
            add(22, a, b, pop + look + land, text)
            W, H, e = round(wide) + 10, round(size * 0.86), 2        # the frame: a rectangle with a hole in it
            hole = f"m {e} {e} l {e} {H - e} {W - e} {H - e} {W - e} {e}"
            add(21, a, b, pop + look + land + r"\p1", f"{_rect(W, H)} {hole}")
            continue
        if not land:
            add(22, a, b, rf"\an5\pos({cx:.1f},{cy:.1f}){look}", text)
            continue
        pop = r"\fscx60\fscy60\t(0,140,\fscx112\fscy112)\t(140,240,\fscx100\fscy100)"
        for color, side in ((RED, -1), (CYAN, 1)):
            add(20, a, min(b, a + 0.18), rf"\an5\move({cx + 2 * side:.1f},{cy:.1f},{cx + side:.1f},{cy:.1f},0,180)"
                rf"\bord0\fs{size}\c{_c(color)}&{pop}", text)
        add(22, a, b, rf"\an5\pos({cx:.1f},{cy:.1f}){look}{pop}{focus}", text)
        rnd = random.Random(seed + n)                                # the same video draws the same sparkles
        for k in range(8):
            px = 4 if k < 6 else 3
            dx, dy = rnd.choice((-1, 1)) * rnd.uniform(0.2, 1), rnd.choice((-1, 1)) * rnd.uniform(0.6, 1.2)
            add(23, a, min(b, a + 0.5), rf"\an5\move({cx:.1f},{cy:.1f},{cx + dx * (wide + 24):.1f},"
                rf"{cy + dy * size * 2:.1f},0,500)\bord0\c{_c(w['color'])}&\fad(0,250)\p1", _rect(px, px))
    return out
