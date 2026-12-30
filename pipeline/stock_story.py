"""Stock props, part 16: the models of the handmade story videos (2026-12-30): little peg people, a shy ghost, a goose in a
top hat, a cloud with a face, the moon and the sun that rolled off a clock tower, the clock whose hand was stolen... Built
from the same numbers as in those videos: `ball`, `slab`, `tube` and `roof` take what their film scripts gave (a slab, tube
or roof stands on its point `at`). Rules: stock_props.py's docstring.
"""
import math
import random

from stock_props import _e, box, cyl, sph

INK, WHITE, WOOD, GOLD, SNOW, RED = "#363243", "#f4efe6", "#a8693f", "#f1c65b", "#e9f0ff", "#c23b4a"
FRONT = (90, 0, 0)                                           # a round thing that looks at the camera
SKINS = ("#f2c9a5", "#c98d62", "#8a5a3c", "#f6d9c0", "#a86f49")
BULBS = ("#ffd36b", "#ff8fb6", "#8fd0ff", "#b8f08a")


# --------------------------------------------------------------------------- shapes
def _up(at, h, rot):
    """The middle of a thing of height h that stands on `at` and is then turned."""
    rx, ry, rz = (math.radians(a) for a in rot)
    x, y, z = math.cos(rx) * math.sin(ry), -math.sin(rx), math.cos(rx) * math.cos(ry)
    x, y = x * math.cos(rz) - y * math.sin(rz), x * math.sin(rz) + y * math.cos(rz)
    return at[0] + x * h / 2, at[1] + y * h / 2, at[2] + z * h / 2


def ball(r, at, c, k=(1, 1, 1), **kw):
    return sph(*at, 2 * r * k[0], 2 * r * k[1], 2 * r * k[2], c, **kw)


def slab(w, d, h, at, c, rot=(0, 0, 0), **kw):
    return box(*_up(at, h, rot), w, d, h, c, rot=rot, **kw)


def roof(w, d, h, at, c, rot=(0, 0, 0), **kw):
    """A gable roof (its ridge runs from front to back), a wedge, a triangle."""
    return slab(w, d, h, at, c, rot, top=[0, 1], **kw)


def tube(r, h, at, c, r2=None, rot=(0, 0, 0), **kw):
    """Round, with r at its foot and r2 at its other end: a cup, a hat, a body. The wide end is always the part's foot, so
    its size is its real size."""
    mid, r2 = _up(at, h, rot), r if r2 is None else r2
    big, small = max(r, r2), min(r, r2)
    if small < big:
        kw["top"] = [round(small / big, 4)] * 2
    if r2 > r:
        rot = (rot[0] + 180, *rot[1:])
    return cyl(*mid, 2 * big, 2 * big, h, c, rot=rot, **kw)


def disc(r, h, at, c, r2=None, rot=(0, 0, 0), **kw):
    """A big round face, twelve sides: six slabs, each from one side to the opposite one. Standing up, or FRONT."""
    mid, r2 = _up(at, h, rot), r if r2 is None else r2
    big, small = max(r, r2), min(r, r2)
    if small < big:
        kw["top"] = [round(small / big, 4)] * 2
    out, tip = [], 180 if r2 > r else 0
    for a in range(0, 180, 30):                              # (cut = not measured: a turned box looks too big)
        out.append(box(*mid, 2 * big * math.cos(math.pi / 12), 2 * big * math.sin(math.pi / 12), h, c,
                       rot=(rot[0] + tip, a, 0) if rot[0] else (tip, 0, a), **kw, **({"cut": True} if a % 90 else {})))
    return out


def globe(r, at, c, low=None, **kw):
    """A big ball, rounder than one sphere: six rings. low = its colour at the bottom, for one that shines by itself."""
    out = []
    for i in range(6):
        a, b = math.pi * (i / 6 - .5), math.pi * ((i + 1) / 6 - .5)
        out += disc(r * math.cos(a), r * (math.sin(b) - math.sin(a)), (at[0], at[1], at[2] + r * math.sin(a)),
                    _mix(low, c, i / 5) if low else c, r * math.cos(b), **kw)
    return out


def _mix(a, b, k):
    a, b = ([int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in (a, b))
    return "#" + "".join(f"{round(x + (y - x) * k):02x}" for x, y in zip(a, b))


def put(parts, x=0, y=0, z=0, k=1.0):
    """The parts k times as big, moved."""
    return [dict(p, pos=[p["pos"][0] * k + x, p["pos"][1] * k + y, p["pos"][2] * k + z],
                 size=[s * k for s in p["size"]]) for p in parts]


BARS = {"0": "abcdef", "1": "bc", "2": "abged", "3": "abcdg", "4": "fgbc", "5": "afgcd", "6": "afgecd", "7": "abc",
        "8": "abcdefg", "9": "abcdfg"}


def digits(text, h, at, c, gap=1.28, th=.2):
    """Numbers built from bars, standing on `at` (their middle)."""
    w, b, out = h * .55, h * th, []
    for i, ch in enumerate(text):
        x = at[0] + (i - (len(text) - 1) / 2) * w * gap
        for q in BARS[ch]:
            if q in "agd":
                out.append(slab(w, b * .6, b, (x, at[1], at[2] + {"a": h - b, "g": (h - b) / 2, "d": 0}[q]), c, glow=True))
            else:
                out.append(slab(b, b * .6, h / 2, (x + (w - b) / 2 * (1 if q in "bc" else -1), at[1],
                                                   at[2] + (h / 2 if q in "bf" else 0)), c, glow=True))
    return out


def _hours(r, at, c, big, small, w, d):
    """The twelve marks of a clock face."""
    return [slab(w, d, small if i % 3 else big, (at[0] + r * math.sin(a), at[1], at[2] + r * math.cos(a)), c,
                 rot=(0, math.degrees(a), 0)) for i, a in ((i, i * math.pi / 6) for i in range(12))]


def _cup(c, k=1.0, coffee=True):
    out = [tube(.045 * k, .1 * k, (0, 0, 0), c, .062 * k)]
    if coffee:
        out.append(tube(.054 * k, .004 * k, (0, 0, .098 * k), "#5b3421"))
    return out + [slab(.034 * k, .016 * k, .014 * k, (.068 * k, 0, z * k), c) for z in (.022, .072)] \
        + [slab(.014 * k, .016 * k, .064 * k, (.086 * k, 0, .022 * k), c)]


# --------------------------------------------------------------------------- the peg people
def _peg(c, hat=None, hatc="#ffffff", skin=0, hands=True):
    """A little person: a cone, a round head at z .92, two hands. Their front is at y -.2."""
    sk, z = SKINS[skin], .92
    out = [tube(.27, .78, (0, 0, 0), c, .15, main=True), ball(.21, (0, 0, z), sk)]
    out += [ball(.026, (x, -.187, z + .02), "#2b2833") for x in (-.075, .075)]
    out += [ball(.03, (x, -.158, z - .05), "#ee9c90", (1, .5, .6)) for x in (-.12, .12)]
    if hands:
        out += [ball(.065, (x, -.27, .52), sk) for x in (-.17, .17)]
    if hat == "baker":
        out += [tube(.17, .1, (0, 0, z + .14), "#ffffff"), ball(.2, (0, 0, z + .3), "#ffffff", (1.1, 1.1, .75))]
    if hat == "top":
        out += [tube(.27, .03, (0, 0, z + .15), hatc), tube(.17, .3, (0, 0, z + .17), hatc, .19),
                tube(.182, .06, (0, 0, z + .19), "#d64545")]
    if hat in ("hair", "bun"):
        out.append(ball(.218, (0, .035, z + .04), hatc))
    if hat == "bun":
        out.append(ball(.1, (0, .04, z + .27), hatc))
    if hat == "winter":
        out += [tube(.215, .07, (0, 0, z + .07), "#ffffff"), tube(.2, .42, (0, 0, z + .12), hatc, .02, (0, 20, 0)),
                ball(.06, (.17, 0, z + .52), "#ffffff")]
    if hat == "sun":
        out += [tube(.36, .025, (0, 0, z + .12), hatc), tube(.19, .13, (0, 0, z + .13), hatc, .15)]
    return out


def b_peg_person(v):
    return _peg(*{"bun": ("#f2a7b8", "bun", "#c97b3d", 3), "sun_hat": ("#d9644f", "sun", "#f3c94b", 1),
                  "winter_hat": ("#7c5da6", "winter", "#c23b4a", 0), "top_hat": ("#e8a33c", "top", "#454a60", 1),
                  "black_hair": ("#6d9a52", "hair", "#2b2230", 2)}.get(v, ("#4f8f9c", "hair", "#6a4434", 0)))


def b_peg_mayor(v):
    out = _peg("#454a60", "top", "#454a60") + [ball(.07, (0, -.25, .32), "#f3c94b", (1, .4, 1))]
    out += [ball(.06, (x, -.2, .85), "#ffffff", (1.3, .5, .55)) for x in (-.06, .06)]
    if v == "teacup":                                        # (mayor_teacup) he carries his teacup on a stick on his hat
        out += [tube(.012, .22, (0, 0, 1.39), "#c98d5a"), tube(.1, .012, (0, 0, 1.61), "#ffffff")]
        out += put(_cup("#ffffff", 1.8), z=1.622)
    return out


CAKES = ("#f2a7b8", "#fbe3cf", "#a8d8c8", "#8a5a3c", "#f9dd94")


def _layers(n, at, turn=0):
    x, y, z = at
    out = [tube(.21, .105, (x, y, z + .105 * i), CAKES[i % 5], rot=(0, 0, i * 97 % 29 + turn)) for i in range(n)]
    return out + [ball(.045, (x, y, z + .105 * n + .035), "#d6283c")]


def b_peg_baker(v):
    out = _peg("#ffffff", "baker")
    return out + put(_layers(3, (0, 0, 0)), y=-.34, z=.52, k=.72) if v == "cake" else out


def b_peg_knight(v):
    return _peg("#8d93a6", skin=2 if v == "blue" else 0) + [
        tube(.222, .14, (0, 0, .98), "#b7bfc9", .16),
        tube(.02, .16, (0, .05, 1.1), "#5d6aa8" if v == "blue" else RED, .05)]


def b_peg_mailman(v):
    coat = v == "raincoat"                                   # his disguise
    out = _peg("#f1c340" if coat else "#4f7fb8", skin=1, hands=False)
    out += [ball(.065, at, SKINS[1]) for at in ((-.20, -.29, .62), (.17, -.27, .52))]
    if coat:
        out.append(tube(.29, .34, (0, .01, .95), "#f1c340", .03))
    else:
        out += [tube(.222, .10, (0, 0, 1.06), "#36598a", .2), slab(.26, .16, .02, (0, -.19, 1.07), "#2b3a5c"),
                ball(.028, (0, -.213, 1.12), GOLD)]
    return out + [slab(.22, .12, .20, (.26, -.05, .34), WOOD), slab(.17, .015, .11, (-.20, -.35, .62), WHITE),
                  ball(.018, (-.20, -.362, .675), "#d64545")]


def b_brain_worker(v):
    """The clerk in her head: big glasses and a tie. "going_home" = with his hat and briefcase."""
    home = v == "going_home"
    out = _peg("#5d6aa8", hands=False)[:2] + [ball(.03, (x, -.158, .87), "#ee9c90", (1, .5, .6)) for x in (-.12, .12)]
    out += [ball(.065, at, SKINS[0]) for at in ((-.21, -.14, .42), (.24 if home else .21, -.14, .42))]
    out.append(slab(.045, .02, .20, (0, -.205, .36), RED, rot=(-9, 0, 0)))
    for x in (-.075, .075):
        out += [tube(.048, .012, (x, -.200, .97), INK, rot=FRONT), tube(.036, .016, (x, -.204, .97), WHITE, rot=FRONT),
                ball(.018, (x, -.224, .97), INK)]
    if home:
        out += [tube(.27, .02, (0, 0, 1.09), "#8a5a3c"), tube(.17, .13, (0, 0, 1.10), "#8a5a3c", .14),
                slab(.24, .08, .17, (.24, -.14, .20), WOOD), slab(.09, .02, .03, (.24, -.14, .37), INK)]
    return out


def b_new_year_child(v):
    """The new year: tiny, cold, its number on its head."""
    out = _peg("#fff6ea", hands=False)[:2] + [ball(.03, (x, -.158, .87), "#ee9c90", (1, .5, .6)) for x in (-.12, .12)]
    out[1]["color"] = "#fadfcb"
    for x in (-.075, .075):
        out += [ball(.036, (x, -.184, .94), INK), ball(.012, (x + .012, -.217, .955), "#ffffff")]
    return out + [ball(.022, (0, -.196, .85), "#7a3b3b", (1.2, .6, .8)),
                  tube(.217, .045, (0, 0, .995), "#f59ac0", .205), tube(.20, .10, (0, 0, .69), "#d64545", .18),
                  slab(.09, .05, .26, (.09, -.2, .46), "#d64545")] \
        + [ball(.065, (x, -.25, .82), "#fadfcb") for x in (-.2, .2)] \
        + digits(v or "2027", .21, (0, -.02, 1.12), "#ffd36b", 1.25, .24)


# --------------------------------------------------------------------------- creatures
def b_shy_ghost(v):
    rings = ((0, .30), (.18, .30), (.5, .245), (.78, .225), (.94, .205), (1.05, .15), (1.10, .0))
    n = len(rings) - 1                                       # it shines: lighter at the top
    out = [tube(a, z1 - z0, (0, 0, z0), _mix("#e6edfd", "#ffffff", i / (n - 1)), b, glow=True, main=True)
           for i, ((z0, a), (z1, b)) in enumerate(zip(rings, rings[1:]))]
    out += [tube(.0, .16, (.165 * math.cos(a), .165 * math.sin(a), -.16), "#dfe8fc", .13, glow=True, main=True)   # the hem
            for a in (k * math.pi / 3 + .5 for k in range(6))]
    out += [ball(.036, (x, -.205, .84), INK, (1, .5, 1.35)) for x in (-.085, .085)]
    out += [ball(.055, (x, -.10, .48), "#d9e3fa", (1, 1, 2), glow=True, main=True) for x in (-.235, .235)]
    if v == "scared":
        return out + [ball(.034, (0, -.215, .725), INK, (1.1, .5, 1.6))]
    out.append(ball(.026, (0, -.218, .75), INK, (1, .5, 1)))
    if v != "plain":
        out += [ball(.032, (x, -.185, .775), "#ff9cb8", (1.2, .5, .7)) for x in (-.15, .15)]
    return out


def b_googly_vacuum(v):
    out = disc(.19, .065, (0, 0, .015), "#3a3f4d", main=True) + disc(.17, .012, (0, 0, .08), "#59607a") \
        + [tube(.05, .035, (0, .05, .09), "#3a3f4d")]
    if v == "plain":
        return out + [ball(.026, (0, -.185, .052), "#ff3b3b", (1.5, .6, .8), glow=True)]
    for x in (-.06, .06):
        out += [ball(.045, (x, -.12, .115), WHITE), ball(.024, (x + .006, -.152, .144), INK)]
    if v != "eyes":
        out += [tube(.03, .05, (q * .012, -.196, .04), "#ff7fae", .004, (0, -q * 90, 0)) for q in (-1, 1)]
    return out


def b_goose(v):
    w, o = "#fbfaf4", "#f09a3c"
    out = [ball(.24, (0, .05, .40), w, (1, 1.35, .9), main=True), tube(.065, .42, (0, -.18, .48), w, .055, main=True),
           ball(.095, (0, -.19, .93), w, main=True), tube(.045, .13, (0, -.26, .915), o, .015, FRONT)]
    out += [ball(.018, (x, -.262, .96), INK) for x in (-.05, .05)]
    for x in (-.09, .09):
        out += [tube(.018, .22, (x, .05, 0), o), slab(.09, .13, .015, (x, 0, 0), o)]
    if v == "top_hat":                                       # with a sash and a medal: he's somebody
        out += [tube(.14, .015, (0, -.19, 1.0), INK), tube(.085, .17, (0, -.19, 1.01), INK),
                tube(.09, .035, (0, -.19, 1.015), RED), slab(.055, .03, .40, (-.02, -.255, .24), "#5d6aa8", rot=(0, 31, 0)),
                tube(.055, .02, (.10, -.285, .36), "#ffd36b", rot=FRONT)]
    return out


def b_boxy_robot(v):
    c, red = "#b7bfc9" if v == "silver" else "#9aa3ad", "#ff4a4a"
    out = [slab(.42, .30, .55, (0, 0, .45), c, main=True), slab(.30, .02, .22, (0, -.16, .62), INK),
           slab(.36, .28, .27, (0, 0, 1.04), c, main=True), tube(.01, .12, (0, 0, 1.31), INK), ball(.03, (0, 0, 1.44), red, glow=True)]
    out += [ball(.024, (x, -.175, .73), BULBS[i], glow=True) for i, x in enumerate((-.08, 0, .08))]
    out += [ball(.045, (x, -.145, 1.18), red, glow=True) for x in (-.085, .085)]
    for s in (-1, 1):
        out += [tube(.055, .45, (s * .11, 0, 0), INK), tube(.04, .42, (s * .26, 0, .50), INK),
                ball(.065, (s * .26, 0, .48), c, main=True), ball(.085, (s * .225, 0, .92), c, main=True)]
    return out


def b_cloud_face(v):
    out = [ball(r, (x, y, z), "#ffffff" if z > 0 else "#fafbfe" if z == 0 else "#eef1f8", glow=True, main=True) for x, y, z, r in
           ((0, 0, 0, .21), (-.20, .02, -.04, .155), (.20, .02, -.04, .155), (-.10, .03, .12, .15), (.11, .03, .10, .165),
            (-.32, .03, -.07, .10), (.32, .03, -.07, .10))]
    eye = {"sleepy": .25, "worried": 1.6}.get(v, 1.4)
    out += [ball(.025, (x, -.192, .015), INK, (1.4 if v == "sleepy" else 1, .5, eye)) for x in (-.075, .075)]
    out.append(ball(.02, (0, -.202, -.045), INK, (1.6, .5, 1.9) if v == "worried" else (1.3, .5, .8)))
    return out + [ball(.03, (x, -.178, -.035), "#ff9cb8", (1.2, .5, .7)) for x in (-.135, .135)]


def b_yellow_bird(v):
    y = "#f3c94b"
    return [ball(.075, (0, 0, .07), y, (1, 1.15, 1), main=True), ball(.055, (0, -.05, .16), y, main=True),
            tube(.016, .045, (0, -.1, .155), "#d9644f", .002, FRONT)] \
        + [ball(.011, (x, -.094, .175), "#1d1a22") for x in (-.025, .025)] \
        + [ball(.05, (x, .01, .09), "#e0ae2f", (.35, 1.1, .8)) for x in (-.075, .075)]


def b_eyelid_duck(v):
    """Ducks have three eyelids: here they are, in three colours."""
    y = GOLD
    return [ball(.13, (0, 0, .117), y, (1.3, 1, .9), main=True), ball(.095, (.09, -.03, .277), y, main=True),
            slab(.09, .06, .03, (.19, -.05, .252), "#f08a3c"), ball(.022, (.10, -.118, .307), INK)] \
        + [slab(.085, .024, .021, (.10, -.133, .279 + .021 * i), c) for i, c in enumerate(("#7c5da6", "#ff8fb6", "#8fd0ff"))]


# --------------------------------------------------------------------------- the sky
def _moon(at, r):
    out, rnd = put(globe(1, (0, 0, 0), "#fff6b2", "#f4d692", glow=True), *at, k=r), random.Random(8)
    for _ in range(26):
        d = [rnd.gauss(0, 1) for _ in range(3)]
        q, n = rnd.uniform(.08, .21), math.sqrt(sum(a * a for a in d))
        x, y, z = (a / n for a in d)
        if y < .35:                                          # not the ones on its back
            rot = (math.degrees(-math.asin(y)), math.degrees(math.atan2(x, z)), 0)
            out.append(tube(q * r, .07 * r, [p + a * .925 * r for p, a in zip(at, (x, y, z))], "#dfc68c", rot=rot, cut=True, glow=True))
    return out


def b_crater_moon(v):
    return _moon((0, 0, 0), 1)


def b_sun_face(v):
    scared, c = v == "scared", "#3a2416"
    out = globe(1, (0, 0, 0), "#ffcb3c", "#f2a527", glow=True)
    out += [tube(.10, .26, (math.sin(a) * 1.0, .1, math.cos(a) * 1.0), "#ffdf58", .012, (0, math.degrees(a), 0), glow=True)
            for a in (i * math.pi / 7 for i in range(14))]

    def on(r, x, z, colour, k):
        return ball(r, (x, -.985 * math.sqrt(1 - x * x - z * z), z), colour, k)
    for s in (-1, 1):
        out += [on(.075, s * .2, .19 if scared else .14, c, (1.25, .6, 1.5) if scared else (1, .6, 1.15)),
                on(.10, s * .34, -.04, "#f27f4b", (1, .5, .6))]
    return out + [on(.045, 0, -.05, c, (.8, .6, 1.4) if scared else (1.3, .6, .5))]


# --------------------------------------------------------------------------- the town
HOUSES = {"mint": ("#a8d8c8", "#4f8f9c"), "yellow": ("#f9dd94", "#c97b3d"), "blue": ("#b9c8f0", "#5d6aa8"),
          "snowy": ("#d98d7e", SNOW), "night": ("#c9b3e6", "#7c5da6")}


def b_gable_house(v):
    c, rc = HOUSES.get(v, ("#f7b7a3", "#d9644f"))
    lit, w, d, h = v in ("snowy", "night"), 3.2, 3.0, 4.4
    f, pane = -d / 2 - .01, "#ffd98a" if lit else "#bfe3f2"
    out = [slab(w, d, h, (0, 0, 0), c, main=True), roof(w + .5, d + .5, w * .55, (0, 0, h - .02), rc),
           slab(.85, .08, 1.75, (0, f, 0), "#7a4a36"), ball(.05, (.28, f - .06, .9), "#f3c94b"),
           slab(1.1, .35, .1, (0, f - .12, 0), "#d8cbb8"), slab(.4, .4, 1.1, (w * .28, 0, h + w * .18), "#b9695a")]
    sill = "#b04d6a" if v == "snowy" else rc
    for x, z, ww, hh in ((-.27, 2.6, .8, .95), (.27, 2.6, .8, .95), (-.34, .75, .6, .8), (.34, .75, .6, .8)):
        out += [slab(ww, .1, hh, (x * w, f, z), "#ffffff"), slab(ww - .17, .12, hh - .17, (x * w, f - .01, z + .085), pane, glow=lit)]
        if z > 1:
            out.append(slab(.9, .22, .1, (x * w, f - .08, z - .1), sill))
    if v == "snowy":
        out.append(slab(.46, .46, .09, (w * .28, 0, h + w * .18 + 1.1), SNOW))
    return out


def b_moon_tower(v):
    """The clock tower with the flat top, on which the moon comes to sit."""
    t, dark = 11.0, "#39415a"
    out = [slab(3.4, 3.4, t - .35, (0, 0, 0), "#fbeedb", main=True), slab(3.9, 3.9, .35, (0, 0, t - .35), "#d9644f"),
           slab(1.1, .1, 2.1, (0, -1.72, 0), "#7a4a36")]
    out += [slab(3.6, 3.6, .22, (0, 0, z), "#e7b98f") for z in (3.2, 7.0)]
    out += disc(1.15, .12, (0, -1.7, 8.9), "#d9644f", rot=FRONT) + disc(1.0, .16, (0, -1.7, 8.9), "#ffffff", rot=FRONT)
    out += [slab(.08, .03, .18, (math.sin(a) * .8, -1.87, 8.9 + math.cos(a) * .8 - .08), dark)
            for a in (i * math.pi / 6 for i in range(12))]
    out += [slab(.09, .03, .7, (0, -1.9, 8.9), dark, rot=(0, 28.6, 0)), slab(.1, .03, .5, (0, -1.9, 8.9), dark, rot=(0, -68.8, 0))]
    return out


def b_tower_with_moon(v):
    return b_moon_tower(v) + _moon((0, 0, 13.05), 2.2)


def b_bubble_tree(v):
    c = {"dark": "#4f8f4f", "autumn": "#e0913f"}.get(v, "#5fae5b")
    return [tube(.12, 1.0, (0, 0, 0), "#8a5a3c"), ball(.75, (0, 0, 1.55), c, main=True), ball(.5, (.35, -.2, 2.1), c, main=True),
            ball(.45, (-.4, .1, 1.95), c, main=True)]


def b_globe_lamp(v):
    c = "#39415a"
    return [tube(.06, 2.6, (0, 0, 0), c), tube(.14, .2, (0, 0, 0), c),
            ball(.2, (0, 0, 2.75), "#bfe3f3" if v == "off" else "#ffd98a", glow=v != "off")]


def b_castle_gate(v):
    st, st2 = "#9c98a8", "#8a8698"
    out = [slab(3.0, 1.0, 5.4, (s * 3.0, 0, 0), st) for s in (-1, 1)] + [slab(3.1, 1.0, 1.7, (0, 0, 3.7), st)]
    out += [slab(.5, 1.1, .5, (-4.1 + i * .92, 0, 5.4), st) for i in range(10)]
    rnd = random.Random(5)
    out += [slab(rnd.uniform(.4, .7), .06, .26, (s * rnd.uniform(1.85, 3.3), -.51, .5 + .42 * i + rnd.uniform(0, .2)), st2)
            for i in range(10) for s in (-1, 1) if not (4 < i < 9)]
    for s in (-1, 1):
        out += [tube(1.0, 7.0, (s * 4.7, -.2, 0), st2), tube(1.3, 1.6, (s * 4.7, -.2, 7.0), "#b04d6a", .02),
                slab(.9, .05, 1.5, (s * 2.45, -.55, 2.6), "#7c5da6")]
    up = 2.6 if v == "open" else 0
    out += [slab(.13, .10, 3.7 - up, (-1.35 + .45 * i, -.3, up), "#6b4a35") for i in range(7)]
    return out + [slab(3.0, .08, .13, (0, -.33, .4 + .75 * i), "#5a3d2c") for i in range(5) if .4 + .75 * i > up]


# --------------------------------------------------------------------------- doors and furniture
def b_cosy_door(v):
    out = [slab(1.1, .08, 2.12, (0, 0, .12), WHITE), slab(.96, .08, 2.0, (0, -.02, .12), "#4f8f8a", main=True)]
    out += [slab(.30, .02, .58, (x, -.07, .12 + z), "#66aaa3") for x in (-.22, .22) for z in (.22, 1.1)]
    out += [ball(.038, (.39, -.08, 1.1), GOLD), slab(1.3, .5, .12, (0, -.15, 0), "#b9b4c0"),
            slab(1.5, .9, .12, (0, -.25, 2.42), "#b04d6a"), slab(.7, .3, .02, (0, -.24, .12), "#c96f62")]
    return out + [slab(1.56, .95, .07, (0, -.25, 2.54), SNOW)] if v == "snowy" else out


def b_space_airlock(v):
    w1, w2, orange = "#dfe5ee", "#b9c3d3", "#f1a648"
    out = [slab(.62, .14, 2.9, (s * .96, 0, 0), w1) for s in (-1, 1)] + [slab(1.4, .14, .75, (0, 0, 2.15), w1)]
    out += [slab(.10, .20, 2.2, (s * .68, -.06, 0), orange) for s in (-1, 1)] + [slab(1.46, .20, .10, (0, -.06, 2.15), orange)]
    for s in (-1, 1):
        x = s * (.86 if v == "open" else .33)                # open: slid behind the wall
        if v == "open":
            out.append(slab(.16, .07, 2.15, (s * .60, .02, 0), w2))
            continue
        out += [slab(.66, .07, 2.15, (x, .02, 0), w2), slab(.06, .09, 2.15, (x - s * .30, .02, 0), INK),
                tube(.13, .02, (x, -.03, 1.5), "#9fd8f5", rot=FRONT, glow=True)]
    out += [slab(.16, .06, .10, (s * .95, -.10, 2.25), "#ff4a4a", glow=True) for s in (-1, 1)]
    out.append(slab(.24, .05, .34, (1.0, -.09, 1.05), INK))
    return out + [ball(.022, (.94 + .06 * i, -.125, 1.28), BULBS[i], glow=True) for i in range(3)]


def b_boss_chair(v):
    c, d, w = "#a34f6a", "#7a3850", "#8a4f30"
    out = [slab(.78, .16, 1.0, (0, .2, .5), c, main=True), slab(.90, .20, .10, (0, .2, 1.5), w),
           slab(.78, .6, .16, (0, -.1, .38), c, main=True), slab(.90, .64, .08, (0, -.08, .30), w)]
    for s in (-1, 1):
        out += [slab(.08, .22, 1.2, (s * .42, .2, .3), w), slab(.09, .55, .07, (s * .42, -.1, .72), w),
                slab(.07, .07, .3, (s * .38, -.35, 0), w), slab(.07, .07, .3, (s * .38, .2, 0), w),
                slab(.07, .07, .3, (s * .42, -.34, .42), w)]
    return out + [ball(.032, (.18 * i, .115, z), d) for i in (-1, 0, 1) for z in (.92, 1.12, 1.32)]


def b_paper_desk(v):
    out = [slab(1.3, .55, .05, (0, 0, .52), WOOD), slab(.68, .03, .50, (0, -.05, 0), "#7d4c2c"),
           slab(.30, .05, .20, (.05, -.08, .60), INK), tube(.02, .05, (.05, -.05, .56), INK)]
    out += [slab(.30, .5, .52, (s * .48, 0, 0), "#9a6038") for s in (-1, 1)]
    rnd = random.Random(4)
    for x, n in ((-.47, 8), (.50, 12)):                      # paper: thin enough to count, thick enough to see
        out += [slab(.24, .30, .045, (x + rnd.uniform(-.03, .03), rnd.uniform(-.03, .03), .57 + .047 * i),
                     "#fffaf0" if i % 2 else "#e3d5bb", rot=(0, 0, rnd.uniform(-11, 11))) for i in range(n)]
    return out


def b_name_cabinet(v):
    ducks = v == "ducks"
    h = 1.6 if ducks else 1.35
    out = [slab(.52, .5, h, (0, 0, 0), "#8a7fb0" if ducks else "#7d8fb0", main=True)]
    for i in range(3):
        z = .08 + i * h / 3.2
        out += [slab(.46, .03, h / 3.6, (0, -.26, z), "#97a8c6"), slab(.14, .03, .03, (0, -.285, z + h / 7.5), INK)]
    return out + [slab(.50, .02, .17, (0, -.27, h + .02), WHITE, text="DUCKS" if ducks else "NAMES")]


def b_table_fort(v):
    t = "#b04d6a"
    out = [slab(1.5, .9, .06, (0, .05, 1.10), WOOD), slab(1.56, .02, .20, (0, -.42, .97), t), slab(1.56, .96, .02, (0, .05, 1.16), t),
           slab(.62, .2, .40, (0, -.46, 0), "#b9a5e6", rot=(7, 0, 0)), slab(1.5, .03, 1.1, (0, .5, 0), "#6a3550"),
           tube(.13, .02, (-.35, -.1, 1.18), WHITE, .16)] + put(_cup("#8fc7c0", 1.3), .34, -.12, 1.18)
    for e in (-1, 1):
        out += [slab(.03, .96, 1.12, (e * .76, .05, 0), t),
                slab(.36, .2, .34, (e * .52, -.34, 0), GOLD if e > 0 else "#8fc7c0", rot=(6, e * 8, 0))]
    return out + [ball(.028, (-.62 + i * .155, -.45, 1.0 - .05 * (i % 2)), BULBS[i % 4], glow=True) for i in range(9)]


def b_pink_cat_tower(v):
    f, g = "#d9849f", "#e9dcc6"
    out = [slab(.9, .6, .08, (0, 0, 0), f), tube(.25, .06, (-.3, 0, 1.03), f),
           tube(.27, .06, (.28, 0, 1.63), f), slab(.42, .4, .34, (.22, 0, .50), f)]
    for x, h in ((-.3, .95), (.28, 1.55)):
        out.append(tube(.06, h, (x, 0, .08), g))
        out += [tube(.066, .045, (x, 0, .16 + .19 * i), "#cdb892") for i in range(int(h / .19))]
    return out + disc(.12, .02, (.22, -.195, .68), INK, rot=FRONT) + [tube(.008, .25, (-.42, -.1, .78), INK),
                                                                     ball(.05, (-.42, -.1, .76), GOLD)]


# --------------------------------------------------------------------------- clocks and boards
def _clock_hand(at, a):
    x, y, z = at
    t = math.radians(a)
    return [slab(.030, .012, .22, at, "#e23b4e", rot=(0, a, 0)), tube(.024, .014, (x, y + .007, z), "#e23b4e", rot=FRONT),
            roof(.075, .012, .07, (x + .215 * math.sin(t), y, z + .215 * math.cos(t)), "#e23b4e", rot=(0, a, 0))]


def b_midnight_clock(v):
    """One minute to twelve for ever: "missing_hand" = somebody stole its red hand."""
    out = disc(.33, .06, (0, .0, 0), "#c96f62", rot=FRONT) + disc(.285, .02, (0, -.055, 0), WHITE, rot=FRONT)
    out += [slab(.028, .012, .055 if i % 3 == 0 else .032, (.225 * math.sin(a), -.08, .225 * math.cos(a)), INK, rot=(0, math.degrees(a), 0))
            for i, a in ((i, i * math.pi / 6) for i in range(12))]
    out += [slab(.028, .012, .15, (0, -.083, 0), INK, rot=(0, -1, 0)), ball(.024, (0, -.093, 0), INK)]
    return out if v == "missing_hand" else out + _clock_hand((0, -.100, 0), 0 if v == "twelve" else -6)


def b_clock_hand(v):
    return _clock_hand((0, 0, 0), 0)


def b_digital_clock(v):
    red, big = "#ff5a5a", .22
    h, m = {"midnight": ("0", "00"), "seven": ("7", "00")}.get(v, ("3", "00"))
    out = [slab(.62, .12, .34, (0, 0, 0), INK, main=True)]
    out += digits(h, big, (-.19, -.07, .06), red) + digits(m, big, (.12, -.07, .06), red)
    return out + [slab(.03, .03, .03, (-.07, -.07, z), red, glow=True) for z in (.11, .21)]


def b_scoreboard(v):
    a, b = {"tie": ("1", "1"), "zero": ("0", "0")}.get(v, ("217", "0"))
    big = len(a) > 1
    out = [slab(1.74, .03, .82, (0, .02, 0), WOOD), slab(1.66, .05, .74, (0, 0, .04), INK)]
    out += digits(a, .40, (-.36 if big else -.45, -.05, .21), "#ffd36b") + digits(b, .40, (.52 if big else .45, -.05, .21), "#8fd0ff")
    return out + [slab(.12, .03, .05, (.17 if big else 0, -.05, .39), "#ff8fb6", glow=True)]


def b_countdown_board(v):
    n = v or "3"
    return [slab(.12, .12, 2.1, (s * .55, 0, 0), INK) for s in (-1, 1)] + [
        slab(1.84, .12, 1.84, (0, .03, 1.98), GOLD), slab(1.7, .16, 1.7, (0, 0, 2.05), INK)] \
        + digits(n, 1.2, (0 if n != "1" else -.2, -.12, 2.30), "#b8f08a" if n == "0" else "#ff5a5f")


def b_boss_sign(v):
    return [slab(.56, .07, .17, (0, 0, 0), GOLD, text="BOSS", main=True)]


# --------------------------------------------------------------------------- food
def b_strawberry_slice(v):
    top = {"chocolate": "#7a4a36", "lemon": "#f9dd94"}.get(v, "#f59ac0")
    out = disc(.27, .02, (0, 0, 0), WHITE, .3)
    for z, h, c in ((0, .07, "#f6cf7f"), (.07, .025, "#fff6ea"), (.095, .07, "#f6cf7f"), (.165, .04, top)):
        out.append(roof(.36, h, .33, (0, .13, .02 + z + h / 2), c, rot=FRONT, main=z > .1 and h < .05))
    return out + [ball(.045, (0, .04, .26), "#e23b4e", (1, 1, 1.15)), slab(.03, .03, .015, (0, .04, .305), "#5d9e5a")]


def b_cake_tower(v):
    return disc(.27, .02, (0, 0, 0), WHITE, .3) + put(_layers(16, (0, 0, 0)), z=.02)


def b_cup_tower(v):
    out = []
    for i, c in enumerate(("#ffffff", "#f2a7b8", "#a8d8c8", "#f9dd94", "#b9c8f0", "#ffffff", "#d9644f", "#f9dd94")):
        out += put(_cup(c, 1.25, i == 7), z=.125 * i)
    return out


def b_story_bowl(v):
    if v == "cereal":
        rnd = random.Random(3)
        return [tube(.055, .07, (0, 0, 0), "#b9a5e6", .105, main=True), tube(.095, .005, (0, 0, .066), WHITE)] + [
            slab(.026, .026, .016, (rnd.uniform(-.055, .055), rnd.uniform(-.055, .055), .069), c, rot=(0, 0, 40 * i))
            for i, c in enumerate(("#f1a648", "#e8843c", "#f6cf7f") * 3)]
    return [tube(.06, .06, (0, 0, 0), "#d9849f", .10, main=True), tube(.086, .006, (0, 0, .057), "#f1a04a")]


def b_clay_cookie_jar(v):
    c, d = "#e8c48c", "#c96f62"
    return [tube(.12, .24, (0, 0, 0), c, .13, main=True), tube(.135, .04, (0, 0, .24), d), ball(.03, (0, 0, .295), d),
            slab(.13, .01, .08, (0, -.128, .09), WHITE), tube(.028, .012, (0, -.131, .13), WOOD, rot=FRONT)]


def b_jumping_toast(v):
    out = [slab(.34, .2, .22, (0, 0, 0), "#c9ccd6", main=True), slab(.03, .05, .03, (.185, 0, .13), INK)]
    out += [slab(.26, .03, .012, (0, y, .215), INK) for y in (-.045, .045)]
    for y, z, a in ((-.045, .30, -10), (.045, .38, 8)):      # caught in the air
        out += [slab(.17, .022, .17, (0, y, z), "#e0ad6a", rot=(0, a, 0)), slab(.13, .026, .13, (0, y, z + .02), "#f3d9a4", rot=(0, a, 0))]
    return out


# --------------------------------------------------------------------------- small things
def b_open_carton(v):
    w, d, h, c, n = .72, .6, .5, "#c99a66", "#b3834f"
    out = [slab(w, d, .02, (0, 0, 0), n)]
    for s in (-1, 1):
        out += [slab(w, .02, h, (0, s * d / 2, 0), c, main=True), slab(.02, d, h, (s * w / 2, 0, 0), n),
                slab(.02, d, .18, (s * w / 2, 0, h), c, rot=(0, s * 130, 0), main=True),
                slab(w, .02, .18, (0, s * d / 2, h), c, rot=(-s * 130, 0, 0), main=True)]
    return out + [slab(.2, .02, .16, (0, -d / 2 - .01, .16), INK)] if v == "window" else out


def b_box_house(v):
    """A house of moving boxes, from the town in the box."""
    out, z, w, d, h = [], 0, 1.7, 1.7, 1.25
    for i in range(5 if v == "tall" else 2):
        k = 1 - .08 * i
        out += [slab(w * k, d * k, h, (0, 0, z), "#c99a66" if i % 2 else "#d3a672"), slab(.09, d * k + .02, h + .006, (0, 0, z), "#e4c79a")]
        out += [slab(w * .2, .03, h * .34, (q * w * k, -d * k / 2, z + h * .42), INK if (i + s) % 3 == 1 else "#ffd98a", glow=(i + s) % 3 != 1)
                for s, q in enumerate((-.27, .27))]
        if i == 0:
            out.append(slab(w * .2, .03, h * .5, (0, -d / 2 - .01, 0), "#b3834f"))
        z += h
    return out + [slab(w * .5, d * .9, .02, (s * w * .38, 0, z + .10), "#b3834f", rot=(0, -s * 34, 0)) for s in (-1, 1)]


def b_blanket_nest(v):
    a, b = ("#d9849f", "#fff0e0") if v == "pink" else ("#5d6aa8", "#b9a5e6")

    def r(z):
        return .30 - .16 * z
    out = disc(r(0), .37, (0, 0, 0), a, r(.37))
    for z in (.05, .15, .25):
        out += disc(r(z) + .006, .05, (0, 0, z), b, r(z + .05) + .006)
    return out + [tube(.19, .012, (0, 0, .365), INK)]        # the hole somebody sits in


def b_wound_yarn(v):
    dark = "#b81f30"
    out = globe(.13, (0, 0, 0), "#e02a3a", main=True)
    out += [cyl(0, 0, 0, .28, .28, .014, dark, rot=(a * 40, a * 63, 0), cut=True) for a in range(5)]
    return out


def b_star_ball(v):
    red, r = "#4f7fb8" if v == "blue" else "#e0503c", .42
    out = globe(r, (0, 0, 0), red) + disc(r * 1.01, .13, (0, 0, -.065), "#fff0e0")
    out += [roof(.13, .012, .2, (0, -.435, 0), GOLD, rot=(0, 72 * i, 0)) for i in range(5)]
    return out + [cyl(0, -.435, 0, .13, .13, .013, GOLD, rot=FRONT)]


def b_horn_record_player(v):
    out = [slab(.66, .46, .07, (0, 0, 0), RED, main=True), tube(.07, .016, (-.04, 0, .077), GOLD),
           slab(.02, .22, .02, (.17, -.04, .095), WHITE, rot=(0, 0, 29)), tube(.035, .55, (.22, .14, .07), GOLD),
           tube(.05, .34, (.22, .12, .57), GOLD, .30, rot=(57, -29, 0)), tube(.0, .30, (.215, .105, .58), "#a8792a", .27, rot=(57, -29, 0))]
    return out + disc(.20, .012, (-.04, 0, .075), INK)


def b_open_umbrella(v):
    a, b = {"red": ("#c23b4a", "#fff0e0"), "yellow": ("#e9b44c", "#fff0e0")}.get(v, ("#7c5da6", "#b9a5e6"))
    out = [tube(.012, 1.0, (0, 0, .0), INK), tube(.022, .11, (0, 0, .0), WOOD)]
    for i in range(12):                                      # twelve panels, light and dark in turn
        t = math.radians(30 * i)
        out.append(roof(.315, .02, .60, (.56 * math.sin(t), -.56 * math.cos(t), .80), b if i % 2 else a, rot=(-64, 0, 30 * i)))
    return out


def b_striped_sock(v):
    a, b = ("#5d6aa8", "#b9a5e6") if v == "blue" else ("#d9849f", "#fff0e0")
    return [tube(.042, .045, (0, 0, .045 * i), a if i % 2 else b) for i in range(6)] + [tube(.042, .10, (0, 0, .04), a, rot=FRONT)]


def b_pink_sneaker(v):
    c = {"blue": "#4f7fb8", "black": "#3a3f4d"}.get(v, "#d9629a")
    return [slab(.10, .24, .03, (0, 0, 0), WHITE), slab(.095, .22, .05, (0, 0, .03), c, main=True),
            slab(.092, .12, .07, (0, .05, .075), c, main=True), ball(.05, (0, -.11, .04), WHITE, (1, .8, .7))] \
        + [slab(.07, .012, .012, (0, -.04 + .03 * i, .085 + .01 * i), WHITE) for i in range(3)]


def b_potted_daisy(v):
    out = [tube(.075, .15, (0, 0, 0), "#c9683f", .1), tube(.112, .035, (0, 0, .14), "#c9683f")]
    if v == "wilted":                                        # its head hangs since the sun is gone
        g = "#5b8a4a"
        a = _up((0, 0, .17), .42, (10, 28, 0))
        b = _up(a, .28, (30, 115, 0))
        out += [slab(.022, .022, .21, (0, 0, .17), g, rot=(10, 28, 0)), slab(.022, .022, .14, a, g, rot=(30, 115, 0))]
        out += [ball(.045, (b[0] + .02 + .025 * math.sin(k * math.pi / 3), b[1] - .02 + .06 * math.cos(k * math.pi / 3), b[2] - .02
                            - .06 * math.sin(k * math.pi / 3)), "#d9b23a", (.8, 1, 1)) for k in range(6)]
        return out + [ball(.05, (b[0] + .03, b[1] - .045, b[2] - .03), "#6b4326")]
    out.append(tube(.012, .22, (0, 0, .17), "#5fae5b"))
    out += [ball(.045, (math.cos(a) * .07, -.01, .42 + math.sin(a) * .07), "#ffffff", (1, .5, 1))
            for a in (i * math.pi / 3 for i in range(6))]
    return out + [ball(.045, (0, -.03, .42), "#f3c94b")]


def b_beret(v):
    c = {"black": "#3a3f4d", "blue": "#5d6aa8"}.get(v, RED)
    return [ball(.15, (0, 0, .05), c, (1, 1, .42), main=True), tube(.105, .03, (0, 0, 0), c, main=True), tube(.012, .04, (0, 0, .105), c, main=True)]


def b_woof_letter(v):
    """A dog's letter: all it says is woof."""
    red, x, z, h, b = "#d64545", -.125, .24, .075, .013
    out = [slab(.34, .012, .44, (0, 0, 0), "#fffaf0")]

    def bar(w, tall, dx, dz):
        out.append(slab(w, .012, tall, (x + dx, -.008, z + dz), red))
    for dx in (0, .026, .052):                               # w
        bar(b, h, dx, 0)
    bar(.065, b, .026, 0)
    for k in (.085, .150):                                   # o, o
        x += .085 if k == .085 else .065
        for dx in (0, .037):
            bar(b, h, dx, 0)
        for dz in (0, h - b):
            bar(.05, b, .0185, dz)
    x += .068                                                # f
    bar(b, h + .02, 0, 0)
    bar(.045, b, .016, h + .008)
    bar(.038, b, .012, .04)
    return out + [ball(.024, (s * .05, -.008, .12), "#ff7fae", (1, .5, 1)) for s in (-1, 1)]


# --------------------------------------------------------------------------- the catalogue
MORE = {
    "shy_ghost": _e("Shy ghost", ["ghost", "shy ghost", "house ghost", "friendly ghost"], 1.26, b_shy_ghost, "Spooky", "near", "floor",
                    ("shy", "plain", "scared"), ("town", "writer", "story", "light", "pepper", "ship", "car", "train", "hunter")),
    "googly_vacuum": _e("Robot vacuum with eyes", ["googly vacuum", "robot vacuum eyes", "vacuum eyes", "robot vacuum bow",
                                                   "pet vacuum", "dark robot vacuum"], .16, b_googly_vacuum, "Tech", "scatter", "floor",
                        ("bow", "eyes", "plain")),
    "goose": _e("Goose", ["goose", "white goose", "gentleman goose"], 1.03, b_goose, "Farm", "near", "floor", ("plain", "top_hat"),
                ("bumps", "bump", "egg", "feather", "neck", "down", "chase")),
    "boxy_robot": _e("Boxy robot", ["boxy robot", "red eyed robot", "robot butler", "robot uprising"], 1.47, b_boxy_robot, "Sci-fi",
                     "near", "floor", ("grey", "silver")),
    "cloud_face": _e("Cloud with a face", ["cloud face", "pet cloud", "stray cloud", "cute cloud", "happy cloud", "sad cloud"], .48, b_cloud_face, "Weather", "near", "floor",
                     ("happy", "worried", "sleepy"), ("computing", "storage")),
    "yellow_bird": _e("Little yellow bird", ["yellow bird", "little bird", "songbird", "canary"], .22, b_yellow_bird, "Pets",
                      "scatter", "table", (), ("cage", "house", "nest", "bath", "mine")),
    "eyelid_duck": _e("Duck with three eyelids", ["duck eyelids", "duck eyelid", "sleepy duck", "blinking duck"], .37, b_eyelid_duck,
                      "Farm", "near", "table"),
    "crater_moon": _e("Moon with craters", ["cratered moon", "moon ball", "round moon"], 2.0, b_crater_moon,
                      "Space", "far"),
    "sun_face": _e("Sun with a face", ["sun face", "smiling sun", "scared sun", "cute sun"], 2.5, b_sun_face, "Space", "far", "floor",
                   ("calm", "scared")),
    "peg_person": _e("Peg person", ["peg person", "peg people", "peg doll", "toy villager", "villager figure", "wooden villager"], 1.18,
                     b_peg_person, "Toys", "near", "floor", ("brown_hair", "bun", "sun_hat", "winter_hat", "top_hat", "black_hair")),
    "peg_mayor": _e("Peg mayor", ["peg mayor", "toy mayor", "mayor figure"], 1.39, b_peg_mayor, "Toys"),
    "mayor_teacup": _e("Mayor with a teacup on his hat", ["mayor teacup", "peg mayor teacup", "teacup hat"], 1.81,
                       lambda v: b_peg_mayor("teacup"), "Toys"),
    "peg_baker": _e("Peg baker", ["peg baker", "toy baker", "baker figure"], 1.37, b_peg_baker, "Toys", "near", "floor", ("plain", "cake")),
    "peg_knight": _e("Peg knight", ["peg knight", "toy knight", "knight figure"], 1.26, b_peg_knight, "Toys", "near", "floor", ("red", "blue")),
    "peg_mailman": _e("Peg mailman", ["peg mailman", "toy mailman", "mailman figure", "mailman raincoat", "peg postman", "toy postman"],
                      1.16, b_peg_mailman, "Toys", "near", "floor", ("cap", "raincoat")),
    "brain_worker": _e("Brain worker", ["brain worker", "brain clerk", "brain office worker", "toy clerk", "clerk figure"], 1.13,
                       b_brain_worker, "Toys", "near", "floor", ("at_work", "going_home")),
    "new_year_child": _e("New year child", ["new year child", "new year baby", "baby new year", "new year figure"], 1.33,
                         b_new_year_child, "Holidays", "near", "floor", ("2027", "2028", "2029", "2030")),
    "gable_house": _e("Town house", ["town house", "townhouse", "gable house", "pastel town house", "cosy house"], 6.14, b_gable_house,
                      "Buildings", "far", "floor", ("pink", "mint", "yellow", "blue", "snowy", "night"), ("doll", "dog")),
    "moon_tower": _e("Flat clock tower", ["flat clock tower", "town clock tower", "town tower"], 11.0, b_moon_tower,
                     "Buildings", "far"),
    "tower_with_moon": _e("Clock tower with the moon on it", ["clock tower moon", "moon tower", "tower moon"], 15.25, b_tower_with_moon,
                          "Buildings", "far"),
    "bubble_tree": _e("Round tree", ["round tree", "bubble tree", "cartoon tree", "round town tree"], 2.6, b_bubble_tree, "Trees",
                      "near", "floor", ("green", "dark", "autumn")),
    "globe_lamp": _e("Globe street lamp", ["globe lamp", "globe street lamp", "round street lamp"], 2.95, b_globe_lamp, "Street",
                     "near", "floor", ("lit", "off")),
    "castle_gate": _e("Castle gate", ["castle gate", "portcullis", "castle entrance", "castle wall gate"], 8.6, b_castle_gate, "Castle",
                      "far", "floor", ("closed", "open")),
    "cosy_door": _e("Green front door", ["green front door", "green door", "snowy front door", "snowy door", "cosy front door"], 2.54,
                    b_cosy_door, "Home", "wall", "floor", ("green", "snowy")),
    "space_airlock": _e("Spaceship airlock", ["space airlock", "spaceship airlock", "airlock door", "airlock alarm"], 2.9,
                        b_space_airlock, "Sci-fi", "wall", "floor", ("closed", "open")),
    "boss_chair": _e("Boss chair", ["boss chair", "boss's chair", "big red chair", "executive chair"], 1.6, b_boss_chair, "Office"),
    "paper_desk": _e("Desk full of paper", ["paper desk", "messy desk", "desk full of paper", "desk paper stacks", "overloaded desk"],
                     1.13, b_paper_desk, "Office"),
    "name_cabinet": _e("Labelled cabinet", ["name cabinet", "names cabinet", "duck cabinet", "ducks cabinet", "memory cabinet",
                                            "labelled cabinet", "labeled cabinet"], 1.54, b_name_cabinet, "Office", "wall", "floor",
                       ("names", "ducks")),
    "table_fort": _e("Pillow fort under a table", ["table fort", "cushion fort", "pillow fort table", "fort under the table"], 1.31,
                     b_table_fort, "Home"),
    "pink_cat_tower": _e("Pink cat tower", ["pink cat tower", "pink cat tree", "cat tower house", "cat castle"], 1.69,
                         b_pink_cat_tower, "Pets"),
    "midnight_clock": _e("Midnight clock", ["midnight clock", "clock midnight", "new year clock", "clock missing hand", "clock missing its hand",
                                            "clock without a hand"], .638, b_midnight_clock, "Holidays", "wall", "wall",
                         ("one_minute", "twelve", "missing_hand")),
    "clock_hand": _e("Clock hand", ["clock hand", "minute hand", "hand of the clock"], .309, b_clock_hand, "Home", "scatter", "table"),
    "digital_clock": _e("Digital clock", ["digital clock", "led clock", "red digital clock"], .34, b_digital_clock, "Home", "wall", "wall",
                        ("three", "midnight", "seven")),
    "scoreboard": _e("Scoreboard", ["scoreboard", "score board"], .82, b_scoreboard, "Sports", "wall", "wall", ("winning", "tie", "zero")),
    "countdown_board": _e("Countdown board", ["countdown", "countdown board", "countdown sign", "countdown screen"], 3.82,
                          b_countdown_board, "Holidays", "far", "floor", ("3", "2", "1", "0")),
    "boss_sign": _e("Boss sign", ["boss sign", "boss nameplate", "boss name plate", "boss plate"], .17, b_boss_sign, "Office", "scatter",
                    "table"),
    "strawberry_slice": _e("Slice of strawberry cake", ["strawberry cake slice", "slice of strawberry cake", "strawberry cake",
                                                        "pink cake slice"], .32, b_strawberry_slice, "Food", "scatter", "table",
                           ("strawberry", "chocolate", "lemon")),
    "cake_tower": _e("Cake tower", ["cake tower", "tower of cake", "very tall cake", "stack of cakes"], 1.78, b_cake_tower, "Food"),
    "cup_tower": _e("Tower of cups", ["cup tower", "tower of cups", "stack of cups", "stacked cups", "teacup tower", "stack of teacups"], 1.0,
                    b_cup_tower, "Kitchen", "near", "table"),
    "story_bowl": _e("Soup bowl", ["soup bowl", "cereal bowl"], .063, b_story_bowl, "Kitchen", "scatter", "table", ("soup", "cereal")),
    "clay_cookie_jar": _e("Clay cookie jar", ["clay cookie jar", "brown cookie jar"], .32, b_clay_cookie_jar, "Kitchen",
                          "scatter", "table"),
    "jumping_toast": _e("Toaster with jumping toast", ["jumping toast", "flying toast", "toaster jumping toast", "toaster flying toast",
                                                       "popping toaster"], .57, b_jumping_toast, "Kitchen", "scatter", "table"),
    "open_carton": _e("Open cardboard box", ["open box", "open cardboard box", "empty box", "empty cardboard box"], .5, b_open_carton, "Home", "near", "floor", ("plain", "window"),
                      ("gift", "pizza", "tool", "music", "lunch", "litter")),
    "box_house": _e("House of boxes", ["box house", "cardboard house"], 2.854, b_box_house, "Buildings", "far", "floor", (),
                    ("bird", "dog", "ginger", "doll")),
    "box_tower": _e("Tower of boxes", ["box tower", "cardboard tower", "cardboard skyscraper", "box skyscraper"], 6.604,
                    lambda v: b_box_house("tall"), "Buildings", "far"),
    "blanket_nest": _e("Striped blanket nest", ["blanket nest", "striped blanket", "blanket wrap", "wrapped blanket"], .38, b_blanket_nest,
                       "Home", "near", "floor", ("blue", "pink")),
    "wound_yarn": _e("Yarn ball", ["yarn ball", "wool ball", "red yarn ball"], .26, b_wound_yarn, "Pets", "scatter", "floor"),
    "star_ball": _e("Ball with a star", ["star ball", "ball star", "circus ball"], .84, b_star_ball, "Toys", "near", "floor", ("red", "blue")),
    "horn_record_player": _e("Record player with a horn", ["horn record player", "gramophone horn", "horn gramophone", "record player horn",
                                                           "red record player"], 1.1, b_horn_record_player, "Music", "near", "table"),
    "open_umbrella": _e("Open umbrella", ["open umbrella", "striped umbrella", "rain umbrella", "purple umbrella"], 1.07, b_open_umbrella,
                        "Weather", "near", "floor", ("purple", "red", "yellow"), ("stand", "beach", "cocktail", "tree")),
    "striped_sock": _e("Striped sock", ["striped sock", "single sock", "lost sock", "lonely sock"], .27, b_striped_sock, "Clothes", "scatter",
                       "floor", ("pink", "blue")),
    "pink_sneaker": _e("Sneaker", ["single shoe", "lost shoe", "pink shoe", "pink sneaker", "single sneaker"], .145, b_pink_sneaker,
                       "Clothes", "scatter", "floor", ("pink", "blue", "black")),
    "potted_daisy": _e("Potted daisy", ["potted daisy", "daisy pot", "flower pot", "potted flower", "wilted flower", "dying flower"], .53,
                       b_potted_daisy, "Plants", "scatter", "table", ("fresh", "wilted")),
    "beret": _e("Beret", ["beret", "french beret"], .158, b_beret, "Clothes", "scatter", "table", ("red", "black", "blue")),
    "woof_letter": _e("Letter from a dog", ["woof letter", "dog letter", "letter from a dog", "letter from my dog"], .44, b_woof_letter,
                      "Pets", "scatter", "table"),
}

import stock_props as _stock  # noqa: E402
_stock.add_more(MORE, __name__)
