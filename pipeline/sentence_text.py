"""Sentence captions ("build" style): which word goes where, when, how big and in what colour (plan), and their ASS
lines (ass_lines). Measured with the real font so a block never runs off the frame."""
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
TOP, LOW_TOP = 0.06, 0.58    # where a block starts (share of the height); low = while a close camera is on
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


def _lines(items, W, H, font):
    """Lay a block's words out: [[(index, x, size)]] per text line. The big word is alone on its line; a word too
    wide for the space left of RIGHT gets a smaller size."""
    lines, cur, x = [], [], 0.0
    for i, it in enumerate(items):
        big = it["role"] in ("big", "stamp")
        size = (BIG if big else WORD) * H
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


def _blocks(items, W, H, font):
    """Split a script line's words into blocks of at most MAX_LINES text lines, breaking after punctuation if possible."""
    blocks, cur = [], []
    for it in items:
        if len(_lines(cur + [it], W, H, font)) <= MAX_LINES:
            cur.append(it)
            continue
        first = _lines(cur, W, H, font)[-1][0][0]
        cut = max((j for j in range(first, len(cur)) if cur[j]["raw"][-1:] in BREAKS), default=len(cur) - 1)
        blocks.append(cur[:cut + 1])
        cur = cur[cut + 1:] + [it]
    return blocks + ([cur] if cur else [])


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
        wt = s.get("word_t")
        if not (isinstance(wt, list) and len(wt) == len(raw)):
            weights = [len(w) + 2 for w in raw]
            wt, acc = [], 0.0
            for w in weights:
                wt.append(acc / sum(weights) * talk)
                acc += w
        words = [{"raw": w, "text": _drawable(clean(w)), "t": t0 + float(d)} for w, d in zip(raw, wt)]
        g = s.get("beat_group")
        if out and g is not None and out[-1]["group"] == g and out[-1]["shots"][1] == k - 1:
            out[-1]["shots"] = (out[-1]["shots"][0], k)
            out[-1]["words"] += words
        else:
            out.append({"group": g, "shots": (k, k), "words": words})
    for ln in out:
        ln["text"] = " ".join(w["raw"] for w in ln["words"])
    return out


def plan(shots, timing, res, font, small, lead_default, low_cams, low_shots=(), clean=lambda w: w):
    """One dict a word: text, t (said), end (its block leaves), x, y (top left, \\an7), size, role, color, line, block, low."""
    W, H = res
    fps = float(timing["fps"])
    lines = _script_lines(shots, timing, lead_default, clean)
    turn = turn_line(lines)

    def shot_span(k):
        t = timing["shots"][k]
        return (t["f0"] - 1) / fps, (t["f0"] - 1 + t["n"]) / fps

    out, block_no, color_no, last_big = [], 0, 0, False
    for n, ln in enumerate(lines):
        items = [w for w in ln["words"] if w["text"]]          # an emptied word keeps its time slot but isn't drawn
        if not items:
            continue
        is_turn = n == turn
        rs = roles([w["text"] for w in items], small, turn=is_turn,
                   allow_big=is_turn or not (last_big and len(items) < 6))
        last_big = any(r in ("big", "stamp") for r in rs)
        for w, r in zip(items, rs):
            w["role"] = r
        line_end = shot_span(ln["shots"][1])[1]
        blocks = _blocks(items, W, H, font)
        for bi, blk in enumerate(blocks):
            end = blocks[bi + 1][0]["t"] if bi + 1 < len(blocks) else line_end
            span = [k for k in range(len(timing["shots"]))
                    if shot_span(k)[0] < end and shot_span(k)[1] > blk[0]["t"]]
            low = any(shots[k].get("camera") in low_cams or k in low_shots for k in span)
            y = (LOW_TOP if low else TOP) * H
            for row in _lines(blk, W, H, font):
                for i, x, size in row:
                    w = blk[i]
                    if w["role"] in ("small", "plain"):
                        color = GREY if w["role"] == "small" else WHITE
                    elif w["role"] == "stamp" or _norm(w["text"]) in RED_WORDS:
                        color = RED
                    else:
                        color = COLORS[color_no % len(COLORS)]
                        color_no += 1
                    out.append({"text": w["text"], "t": w["t"], "end": end, "x": x, "y": y, "size": size,
                                "role": w["role"], "color": color, "line": n, "block": block_no, "low": low})
                y += max(s for _, _, s in row) * LEADING
            block_no += 1
    return out


def sparkles(words, mode="all", taken=()):
    """[(seconds, volume)]: one sparkle a script line at most, as its big word lands, else (quieter) its first coloured
    one. Never two within SPARKLE_GAP (a big word wins), never on another sound (taken = their times)."""
    if mode == "off":
        return []
    pick = {}                                                   # line -> (volume, seconds)
    for w in words:
        if w["role"] in ("big", "stamp"):
            pick[w["line"]] = (SPARKLE_BIG, w["t"])
        elif w["role"] == "key" and mode != "big":
            pick.setdefault(w["line"], (0.12, w["t"]))
    out = []
    for volume, t in sorted(pick.values(), key=lambda x: (-x[0], x[1])):
        if all(abs(t - o) >= SPARKLE_GAP for o, _ in out) and all(abs(t - o) >= 0.35 for o in taken):
            out.append((t, volume))
    return sorted(out)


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
        if w["role"] not in ("big", "stamp"):
            add(22, a, b, rf"\pos({w['x']:.1f},{w['y']:.1f}){look}{focus}", text)
            continue
        wide = fonts.text_width(text, font, size)
        cx, cy = w["x"] + wide / 2, w["y"] + size / 2
        if w["role"] == "stamp":
            pop = rf"\an5\pos({cx:.1f},{cy:.1f})\frz4\fscx160\fscy160\t(0,120,\fscx100\fscy100)"
            add(22, a, b, pop + look + focus, text)
            W, H, e = round(wide) + 10, round(size * 0.86), 2        # the frame: a rectangle with a hole in it
            hole = f"m {e} {e} l {e} {H - e} {W - e} {H - e} {W - e} {e}"
            add(21, a, b, pop + look + focus + r"\p1", f"{_rect(W, H)} {hole}")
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
