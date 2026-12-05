"""The pictures on stock props (paintings): small pixel-art images drawn here in code - original, the same every
time, never made by ComfyUI. `python pipeline/stock_art.py` writes them to assets/stock/art/<name>.png (they're in
the repo; run it again after changing a design). Stdlib only (zlib PNG writer).

Each design is a function (w, h) -> rows of (r, g, b): sky bands, hills, the sun... in a few flat colours, like the
studio's look. 48 x 60 pixels: Blender shows them with sharp pixels.
"""
import math
import random
import struct
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "stock" / "art"
W, H = 48, 60


def hexrgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def canvas(c):
    return [[hexrgb(c)] * W for _ in range(H)]


def put(px, x, y, c):
    if 0 <= x < W and 0 <= y < H:
        px[y][x] = hexrgb(c) if isinstance(c, str) else c


def disc(px, cx, cy, r, c):
    for y in range(int(cy - r) - 1, int(cy + r) + 2):
        for x in range(int(cx - r) - 1, int(cx + r) + 2):
            if (x - cx) ** 2 + (y - cy) ** 2 <= r * r:
                put(px, x, y, c)


def rect(px, x0, y0, x1, y1, c):
    for y in range(y0, y1):
        for x in range(x0, x1):
            put(px, x, y, c)


def bands(px, cols, y0=0, y1=H):
    n = len(cols)
    for y in range(y0, y1):
        c = cols[min(n - 1, (y - y0) * n // max(1, y1 - y0))]
        for x in range(W):
            put(px, x, y, c)


def hill(px, base, amp, freq, phase, c, y_end=H):
    for x in range(W):
        top = int(base - amp * math.sin(x * freq + phase))
        for y in range(top, y_end):
            put(px, x, y, c)


def d_hills():
    px = canvas("#8fcbea")
    bands(px, ["#7dbfe8", "#8fcbea", "#a8d8f0", "#c4e6f5"], 0, 36)
    disc(px, 36, 11, 5, "#fff2a0")
    for cx, cy in ((10, 9), (16, 8), (22, 10)):
        disc(px, cx, cy, 3.5, "#ffffff")
    hill(px, 38, 4, .18, 0, "#8ccf6a")
    hill(px, 45, 3, .25, 2, "#6cbf5a")
    hill(px, 52, 2, .3, 1, "#4f9f48")
    for x in (8, 30):                                   # two little trees
        rect(px, x, 40, x + 1, 45, "#6e4a2e")
        disc(px, x, 38, 3, "#3f8a45")
    return px


def d_sunset_sea():
    px = canvas("#f08f70")
    bands(px, ["#6a4a9a", "#b05a90", "#ef8070", "#f6b062", "#f8d080"], 0, 34)
    disc(px, 24, 33, 8, "#ffe48a")
    bands(px, ["#3a5a9a", "#2e4a8a", "#24407a", "#1e3468"], 34, H)
    for y in range(35, 52, 3):                          # the sun's path on the water
        w = 7 - (y - 35) // 4
        rect(px, 24 - w, y, 24 + w, y + 1, "#f8c070")
    rect(px, 0, 52, W, H, "#e8c890")                    # sand
    return px


def d_night_town():
    px = canvas("#1e2450")
    bands(px, ["#141a3e", "#1e2450", "#2a3064", "#3a3a74"], 0, 44)
    rng = random.Random(7)
    for _ in range(22):
        put(px, rng.randrange(W), rng.randrange(30), "#fff6c0")
    disc(px, 37, 10, 5, "#f6f0c0")
    disc(px, 39, 9, 4, "#1e2450")                       # a crescent
    x = 0
    for w, h in ((7, 14), (6, 20), (8, 11), (5, 17), (7, 22), (6, 13), (9, 16)):
        rect(px, x, H - 12 - h, x + w, H, "#2a2440")
        for wy in range(H - 10 - h, H - 4, 4):
            for wx in range(x + 1, x + w - 1, 2):
                if rng.random() < .5:
                    put(px, wx, wy, "#ffd060")
        x += w
    rect(px, 0, H - 6, W, H, "#1a1630")
    return px


def d_flowers():
    px = canvas("#e8d8b8")
    bands(px, ["#d8c4a0", "#e8d8b8"], 0, 40)
    rect(px, 0, 44, W, H, "#a8744a")                    # the table
    rect(px, 0, 44, W, 46, "#c08a5a")
    rect(px, 18, 30, 30, 46, "#3fb0a8")                 # the vase
    rect(px, 20, 27, 28, 30, "#3fb0a8")
    for sx, sy, c in ((17, 14, "#f08fb0"), (30, 12, "#f2c94c"), (24, 8, "#ffffff"), (13, 22, "#d9524a"),
                      (34, 21, "#8a63c9")):
        for t in range(0, 12):                          # stems
            put(px, int(24 + (sx - 24) * t / 12), int(28 + (sy - 28) * t / 12), "#3f8a45")
        disc(px, sx, sy, 3.6, c)
        disc(px, sx, sy, 1.2, "#ef9440")
    return px


def d_cat_portrait():
    px = canvas("#c3a6e8")
    bands(px, ["#b896e0", "#c3a6e8", "#d0b6f0"], 0, H)
    disc(px, 24, 46, 16, "#3a3a44")                     # shoulders
    disc(px, 24, 28, 12, "#f4d8c8")                     # face
    for sx in (-1, 1):                                  # ears
        for t in range(9):
            rect(px, 24 + sx * (5 + t // 2) - (1 if sx < 0 else 0), 13 + t, 24 + sx * (11 - t // 3) + 1, 14 + t,
                 "#e8a0c8")
    rect(px, 12, 16, 37, 24, "#e8a0c8")                 # hair fringe
    for sx in (19, 29):
        disc(px, sx, 29, 2.2, "#5a3a7a")                # eyes
        put(px, sx - 1, 28, "#ffffff")
    rect(px, 23, 34, 26, 35, "#c0606a")                 # mouth
    disc(px, 15, 33, 1.5, "#f6a0b0")
    disc(px, 33, 33, 1.5, "#f6a0b0")
    return px


def d_abstract():
    px = canvas("#f2efe8")
    rng = random.Random(3)
    cols = ["#d9524a", "#f2c94c", "#4a86d9", "#3fb0a8", "#f08fb0", "#24242c"]
    for _ in range(9):
        x0, y0 = rng.randrange(-4, W - 6), rng.randrange(-4, H - 6)
        rect(px, x0, y0, x0 + rng.randrange(6, 20), y0 + rng.randrange(6, 22), rng.choice(cols))
    for _ in range(4):
        disc(px, rng.randrange(W), rng.randrange(H), rng.randrange(3, 8), rng.choice(cols))
    for x in range(W):                                  # one bold line across
        put(px, x, int(30 + 8 * math.sin(x * .2)), "#24242c")
        put(px, x, int(31 + 8 * math.sin(x * .2)), "#24242c")
    return px


def d_mountain():
    px = canvas("#a8d8f0")
    bands(px, ["#8cc4ea", "#a8d8f0", "#c4e6f5"], 0, 40)
    for cx, peak, c, snow in ((14, 14, "#7a7aa0", True), (34, 10, "#6a6a90", True), (44, 24, "#8a8ab0", False)):
        for y in range(peak, 46):
            half = (y - peak) * .9
            rect(px, int(cx - half), y, int(cx + half) + 1, y + 1,
                 "#ffffff" if snow and y < peak + 5 else c)
    rect(px, 0, 44, W, 50, "#4f9f48")
    bands(px, ["#5aa0d0", "#4a90c8", "#3a80b8"], 50, H)  # the lake
    for x in range(3, W, 7):
        rect(px, x, 41, x + 1, 46, "#2e6a3a")
        disc(px, x, 40, 2, "#2e6a3a")
    return px


def d_fish_bowl():
    px = canvas("#f6e8c8")
    rect(px, 0, 48, W, H, "#c08a5a")
    disc(px, 24, 32, 15, "#bfe6f5")
    rect(px, 9, 17, 40, 22, "#f6e8c8")                  # the bowl's open top
    rect(px, 13, 21, 36, 23, "#8fcbea")
    for y in range(24, 47):
        for x in range(W):
            if px[y][x] == hexrgb("#bfe6f5"):
                put(px, x, y, "#7ab8e0")                 # water
    disc(px, 22, 34, 4.5, "#ef9440")                    # the fish
    for t in range(5):
        rect(px, 26 + t, 32 - t // 2, 27 + t, 36 + t // 2, "#ef9440")
    put(px, 20, 33, "#24242c")
    for bx, by in ((18, 27), (16, 24), (19, 22)):
        put(px, bx, by, "#ffffff")
    rect(px, 14, 44, 34, 47, "#d8c090")                 # gravel
    return px


DESIGNS = {"painting_hills": d_hills, "painting_sunset_sea": d_sunset_sea, "painting_night_town": d_night_town,
           "painting_flowers": d_flowers, "painting_cat_portrait": d_cat_portrait, "painting_abstract": d_abstract,
           "painting_mountain": d_mountain, "painting_fish_bowl": d_fish_bowl}


# --------------------------------------------------------------------------- magnifier lenses (2026-12-05)
# What a magnifying glass shows (stock prop magnifying_glass, variants): a round picture, L x L, bright - from a
# cosy life-sim Reel where a magnifier full of colourful germs is held up to a sleeping cat
L = 40


def lens_canvas(c):
    return [[hexrgb(c)] * L for _ in range(L)]


def _blob(px, rng, cx, cy, r, c, dark, spikes=0):
    disc(px, cx, cy, r, c)
    disc(px, cx - r * 0.3, cy - r * 0.3, max(1, r * 0.35), "#ffffff" if r > 2 else c)    # a shine
    for k in range(spikes):
        a = k * math.tau / spikes + rng.uniform(-0.2, 0.2)
        for d in (r + 0.6, r + 1.4):
            put(px, round(cx + math.cos(a) * d), round(cy + math.sin(a) * d), dark)
    put(px, round(cx + r * 0.3), round(cy + r * 0.2), dark)


def d_lens_germs():
    import random
    rng = random.Random(4)
    px = lens_canvas("#dff6ea")
    cols = [("#7be04f", "#2f7a1c"), ("#c86bff", "#5b1f8a"), ("#ff6fae", "#8a1f4e"), ("#ffd23f", "#8a6a10"),
            ("#4fd0ff", "#1c5a7a"), ("#ff8a3d", "#8a3a10")]
    spots = [(10, 10, 5), (27, 9, 4), (19, 20, 6), (8, 27, 4), (30, 25, 5), (20, 33, 3), (33, 14, 2), (14, 35, 2),
             (4, 17, 2), (26, 34, 3)]
    for i, (x, y, r) in enumerate(spots):
        c, d = cols[i % len(cols)]
        _blob(px, rng, x, y, r, c, d, spikes=6 if r >= 4 else 0)
    return px


def d_lens_cells():
    import random
    rng = random.Random(7)
    px = lens_canvas("#ffe4ea")
    for x, y, r in ((11, 12, 7), (28, 11, 6), (19, 27, 8), (34, 30, 5), (5, 30, 5)):
        disc(px, x, y, r, "#ff9fb2")
        disc(px, x, y, r - 1.2, "#ffc2cf")
        disc(px, x + rng.uniform(-1.5, 1.5), y + rng.uniform(-1.5, 1.5), max(1.5, r * 0.32), "#b04a8a")
    return px


def d_lens_atoms():
    px = lens_canvas("#17204a")
    for cx, cy in ((13, 14), (28, 27)):
        for k in range(28):                                       # three orbit rings
            for tilt in (0.0, 1.05, 2.1):
                a = k * math.tau / 28
                x, y = 9 * math.cos(a), 3.2 * math.sin(a)
                put(px, round(cx + x * math.cos(tilt) - y * math.sin(tilt)),
                    round(cy + x * math.sin(tilt) + y * math.cos(tilt)), "#6fb8ff")
        disc(px, cx, cy, 2.2, "#ff5a5a")
        disc(px, cx + 1, cy, 1.2, "#ffd23f")
        for a in (0.4, 2.5, 4.4):                                 # electrons
            disc(px, round(cx + 9 * math.cos(a)), round(cy + 3.2 * math.sin(a)), 1.0, "#ffffff")
    return px


def d_lens_bugs():
    px = lens_canvas("#efe2c4")
    for x, y, s in ((12, 12, 1.0), (27, 17, 1.3), (15, 29, 1.1), (31, 31, 0.8)):
        disc(px, x, y, 3.2 * s, "#8a7a66")
        disc(px, x + 3 * s, y - 1, 1.6 * s, "#6a5a48")
        for k in (-1, 0, 1):                                      # legs
            for d in (1, 2, 3):
                put(px, round(x - 1 + k * 2), round(y - 3 * s - d * 0.8), "#4a3a2a")
                put(px, round(x - 1 + k * 2), round(y + 3 * s + d * 0.8), "#4a3a2a")
        put(px, round(x + 3.6 * s), round(y - 1.5), "#ffffff")
    return px


def d_lens_crystals():
    px = lens_canvas("#bfe6ff")
    for x, y, r, c in ((12, 13, 7, "#ffffff"), (28, 12, 5, "#e2f6ff"), (20, 28, 8, "#f4fbff"), (34, 30, 4, "#ffffff")):
        for k in range(6):                                        # a six-armed flake / crystal
            a = k * math.tau / 6
            for d in range(int(r) + 1):
                put(px, round(x + d * math.cos(a)), round(y + d * math.sin(a)), c)
                if d == int(r * 0.6):
                    put(px, round(x + d * math.cos(a + 0.5)), round(y + d * math.sin(a + 0.5)), c)
        disc(px, x, y, 1.2, "#8fd0ff")
    return px


LENSES = {"lens_germs": d_lens_germs, "lens_cells": d_lens_cells, "lens_atoms": d_lens_atoms, "lens_bugs": d_lens_bugs,
          "lens_crystals": d_lens_crystals}
DESIGNS.update(LENSES)


def write_png(path, px):
    raw = b"".join(b"\x00" + bytes(v for p in row for v in p) for row in px)
    chunk = lambda t, d: struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xffffffff)
    data = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", len(px[0]), len(px), 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))
    Path(path).write_bytes(data)


def make_all():
    OUT.mkdir(parents=True, exist_ok=True)
    for name, fn in DESIGNS.items():
        write_png(OUT / f"{name}.png", fn())
    return sorted(DESIGNS)


if __name__ == "__main__":
    print("\n".join(make_all()))
