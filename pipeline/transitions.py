"""Silent transitions between script lines ("build" captions): a quick sideways smear through dark, or a fall of pixel
blocks when the place changes. Drawn at render resolution, so they get the same chunky pixels as the picture."""
import math
import random

from desktop import _c, _rect, _t

REACH = 0.15                 # seconds each side of the cut at most
SHORTEST = 0.08              # a pause shorter than this gets no effect
BLURS = (4, 12, 28)          # sideways blur (px), weakest first: the strongest is at the cut
DARKS = (0.1, 0.35, 0.6)     # and how dark the picture is with each (darker hid the streaks: it read as a blink)
COLS = 12
BLOCKS = ("#000000", "#e3201b", "#f2ede2")
RAGGED = 6                   # rows the falling edge is uneven by


def cuts(shots, tshots, fps, lead_default, first_set=""):
    """[{t, a, b, kind}] for every cut where a new script line starts: the effect runs a..b, inside the pause between
    the words before and after it. kind = "blocks" when the place changes there, else "smear"."""
    said = []                                                  # (start, end) of each shot's voice
    for s, tm in zip(shots, tshots):
        talk = float(s.get("talk") or 0.0)
        if tm and talk > 0:
            t0, lead = (tm["f0"] - 1) / fps, float(s.get("lead", lead_default))
            said.append((t0 + float(s.get("react_at", lead)), t0 + lead + talk))     # her gasp comes before the words
    out = []
    for prev, s, tm in zip(shots, shots[1:], tshots[1:]):
        g = s.get("beat_group")
        if not tm or (g is not None and g == prev.get("beat_group")):
            continue
        t = (tm["f0"] - 1) / fps
        a = max([t - REACH] + [end for start, end in said if start < t])
        b = min([t + REACH] + [start for start, _ in said if start >= t])
        if a > t or b - a < SHORTEST:
            continue
        moved = (s.get("set") or first_set) != (prev.get("set") or first_set)
        out.append({"t": t, "a": a, "b": b, "kind": "blocks" if moved else "smear"})
    return out


def _frames(cut, fps):
    """[(frame, strength 0..1)] of one effect: whole frames inside a..b, strongest (1) on each side of the cut."""
    t = round(cut["t"] * fps)
    before = range(t - 1, math.ceil(cut["a"] * fps - 1e-6) - 1, -1)
    after = range(t, math.floor(cut["b"] * fps + 1e-6))
    return sorted((f, 1 - j / len(side)) for side in (before, after) for j, f in enumerate(side))


def smear_filters(cuts, fps):
    """ffmpeg filters for the smear cuts: a sideways blur and a black box per strength, each on for its own frames."""
    on = [[] for _ in BLURS]
    for c in cuts:
        if c["kind"] == "smear":
            for f, s in _frames(c, fps):
                level = math.ceil(s * len(BLURS) - 1e-6) - 1
                on[level].append(f"between(t,{(f - 0.25) / fps:.3f},{(f + 0.25) / fps:.3f})")
    out = []
    for sigma, dark, times in zip(BLURS, DARKS, on):
        if times:
            when = f"enable='{'+'.join(times)}'"
            out += [f"gblur=sigma={sigma}:sigmaV=0:steps=2:{when}",
                    f"drawbox=x=0:y=0:w=iw:h=ih:t=fill:color=black@{dark}:{when}"]
    return out


def block_lines(cuts, res, fps, seed=0):
    """ASS lines for the place changes: squares fill the frame from the top, cover it at the cut, clear from the top."""
    W, H = res
    size = W // COLS
    rows = math.ceil(H / size)
    rnd = random.Random(seed)
    out = []
    for c in cuts:
        frames, cut = _frames(c, fps), round(c["t"] * fps)
        if c["kind"] != "blocks" or not frames:                # (a pause can be too short for one whole frame)
            continue
        for row in range(rows):
            for col in range(math.ceil(W / size)):
                turn = (row + rnd.uniform(0, RAGGED)) / (rows + RAGGED)      # when this square lands: 0 first, 1 last
                shown = [f for f, s in frames if (turn < s if f < cut else turn >= 1 - s)]
                # 10 ms early, so rounding to ASS's hundredths never loses a frame
                a, b = shown[0] / fps - 0.01, (shown[-1] + 1) / fps - 0.01
                out.append(f"Dialogue: 60,{_t(a)},{_t(b)},Build,,0,0,0,,{{\\an7\\pos({col * size},{row * size})\\bord0"
                           f"\\c{_c(rnd.choice(BLOCKS))}&\\p1}}{_rect(size, size)}")
    return out
