"""Sentence captions ("build" style): which word goes where, when, how big and in what colour. Pure planning - the
drawing (ASS lines) comes after. Measured with the real font so a block never runs off the frame."""
import re

import fonts

STYLE = "build"
WORD = 0.052                 # a word's size, share of the frame height
BIG = 0.115                  # the big word's
LEADING = 1.12               # line height as a share of the size
STEP = 0.025                 # each text line starts this share of the width further right
LEFT, RIGHT = 0.06, 0.95     # share of the width the words may use
TOP, LOW_TOP = 0.075, 0.60   # where a block starts (share of the height); low = while a close camera is on
MAX_LINES = 4                # text lines in a block, the big word's line included
GREY, WHITE, RED = "#b9b4c6", "#ffffff", "#ff2e3a"
COLORS = ["#ff8ab4", "#ffd05a", "#36d6c3", "#8fb8ff"]
RED_WORDS = {"no", "not", "never", "wrong", "killed", "dead", "fake", "false", "lie", "lies"}
POWER = RED_WORDS | {"nothing", "half", "zero", "twist", "opposite"}
MAX_KEYS = 3
BREAKS = ",.!?;:"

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
            for i in range(len(words) - 1, max(len(words) - 4, -1), -1):
                if len(norm[i]) >= 4 and norm[i] not in small:
                    big = i
                    break
    keys = sorted((i for i, n in enumerate(norm) if i != big and out[i] != "small"
                   and (len(n) >= 4 or any(c.isdigit() for c in n))),
                  key=lambda i: (any(c.isdigit() for c in norm[i]), len(norm[i])), reverse=True)
    chosen = []
    for i in keys:
        if len(chosen) < MAX_KEYS and not {i - 1, i + 1} & set(chosen):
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
        words = [{"raw": w, "text": clean(w), "t": t0 + float(d)} for w, d in zip(raw, wt)]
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
