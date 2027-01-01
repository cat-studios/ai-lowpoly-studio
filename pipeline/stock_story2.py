"""Stock props, part 17: more models of the handmade story videos (2027-01-01): the plush shark, a cardboard box that is a
horse, a beetle that plays the drums, a bathtub that travels in time, cutlery with a face... Built from the same numbers as in
those videos, with stock_story.py's shapes. Rules: stock_props.py's docstring.
"""
import math

from stock_props import _e
from stock_story import FRONT, GOLD, INK, WHITE, WOOD, _peg, ball, digits, disc, put, roof, slab, tube

STEEL, BUBBLE, CHEEK = "#c3cbd8", "#fff6e6", "#ff8fa6"


def squash(p, x=1, y=1):
    """A part made narrower along its own sides: a fin is a flat cone."""
    return dict(p, size=[p["size"][0] * x, p["size"][1] * y, p["size"][2]])


def _bow(c, r, at):
    x, y, z = at
    return [tube(r * .25, r, at, c, r * .75, (0, s * 90, 0)) for s in (-1, 1)] + [ball(r * .36, at, c)]


def _lathe(c, rings, at=(0, 0, 0), **kw):
    """A round body from its outline, [(height, radius), ...] upwards: an egg, a hat, half a shell."""
    x, y, z = at
    return [tube(a, z1 - z0, (x, y, z + z0), c, b, **kw) for (z0, a), (z1, b) in zip(rings, rings[1:])]


def _stroke(a, b, y, w, c, **kw):
    """A bar from a to b, both (x, z), seen from the front: a letter's stroke, a wire."""
    dx, dz = b[0] - a[0], b[1] - a[1]
    return slab(w, w, math.hypot(dx, dz), (a[0], y, a[1]), c, (0, math.degrees(math.atan2(dx, dz)), 0), **kw)


def _heart(r, at, c, **kw):
    x, y, z = at
    return [ball(r * .62, (x + s * r * .45, y, z + r * .30), c, (1, .55, 1), **kw) for s in (-1, 1)] \
        + [squash(tube(0, r * 1.25, (x, y, z - r * 1.05), c, r * .98, **kw), y=.5)]


def _lean(parts, deg, at):
    """Parts with no turn about z, leaned sideways about the point `at`."""
    a, out = math.radians(deg), []
    for p in parts:
        x, y, z = p["pos"]
        x, z = x - at[0], z - at[2]
        out.append(dict(p, pos=[at[0] + x * math.cos(a) + z * math.sin(a), y, at[2] - x * math.sin(a) + z * math.cos(a)],
                        rot=[p["rot"][0], p["rot"][1] + deg, p["rot"][2]]))
    return out


def _face(y, z, k=1.0, sad=False):
    """Eyes, brows, cheeks and a mouth on the front of something."""
    out = [ball(.026, (x, 0, .03), INK, (1, .5, 1.3)) for x in (-.07, .07)]
    out += [slab(.05, .012, .014, (q * .07, -.004, .085), INK, (0, q * 29 if sad else 0, 0)) for q in (-1, 1)]
    out += [ball(.024, (x, 0, -.015), "#ff8f8f", (1.2, .4, .7)) for x in (-.125, .125)]
    out += [slab(.040, .012, .013, (q * .017, -.002, -.040), INK, (0, q * 29 if sad else -q * 29, 0)) for q in (-1, 1)]
    return put(out, y=y, z=z, k=k)


# --------------------------------------------------------------------------- soft toys
def b_shark_plush(v):
    """Lies on its belly, its nose to the left. "bow" = the one from the story."""
    c, white = "#6fa8dc", "#f7f4ee"
    out = [ball(.16, (0, 0, 0), c, (1.75, .85, .92), main=True), ball(.145, (-.02, -.012, -.03), white, (1.70, .95, .80)),
           squash(tube(.075, .17, (.03, 0, .11), c, .005, (0, 26, 0), main=True), y=.28),
           tube(.085, .18, (.22, 0, 0), c, .02, (0, 90, 0), main=True)]
    out += [squash(tube(.055, .17, (.37, 0, 0), c, .004, (0, a, 0), main=True), y=.3) for a in (29, 151)]
    out += [squash(tube(.06, .16, (-.04, q * .10, -.05), c, .004, (-q * 120, 29, 0), main=True), x=.8) for q in (-1, 1)]
    for q in (-1, 1):
        out += [ball(.027, (-.165, q * .100, .045), INK, (1, .7, 1.1)), ball(.009, (-.172, q * .120, .058), "#ffffff"),
                ball(.024, (-.125, q * .122, .002), "#ff8fa6", (1, .5, .7))]
        out += [slab(.042, .014, .012, (x, q * y, -.030), INK, (0, a, -q * 30)) for x, y, a in ((-.205, .092, 28), (-.170, .110, -20))]
    return out + (_bow("#ff7fb0", .09, (-.12, -.02, .16)) if v == "bow" else [])


# --------------------------------------------------------------------------- creatures
def b_box_horse(v):
    """A cardboard box with a horse's head, a tail and its name. "real" = the posh one: a ribbon, two medals, a pale coat."""
    real = v == "real"
    w, d, h, card, dark = .61, .5, .60 if real else .46, "#c99a66", "#b3834f"
    out = [slab(w, d, .02, (0, 0, .005), dark)] + [slab(w, .02, h, (0, s * d / 2, 0), card, main=True) for s in (-1, 1)]
    out += [slab(.02, d, h, (s * w / 2, 0, 0), dark) for s in (-1, 1)]
    out += [slab(.02, d, .16, (s * (w / 2 + .03), 0, h - .13), card, (0, s * -20, 0), main=True) for s in (-1, 1)]
    out += [slab(w - .1, .006, .15, (0, -d / 2 - .012, h * .22), card, text="REAL HORSE" if real else "HORSE")]
    out += [ball(.032 - .003 * i, (w / 2 + .05 + .018 * i, d / 2 - .1, h * .62 - .055 * i), "#8f5fa8" if real else "#4a3328") for i in range(5)]
    if real:
        out += [slab(w, .024, .05, (0, -d / 2 - .004, h - .07), "#d9504f")]
        out += [tube(.036, .012, (s * .27, -d / 2 - .01, h * .16), "#e8b53c", rot=FRONT) for s in (-1, 1)]
    coat, mane = ("#d8d2dc", "#8f5fa8") if real else ("#a8693f", "#4a3328")
    e = [slab(.12, .07, .26, (0, .03, -.10), coat), slab(.14, .16, .15, (0, -.03, .13), coat), slab(.115, .10, .10, (0, -.14, .10), "#e3b98c")]
    for s in (-1, 1):
        e += [tube(.012, .012, (s * .03, -.190, .155), INK, rot=FRONT), tube(.030, .014, (s * .045, -.108, .235), "#fffaf0", rot=FRONT),
              ball(.014, (s * .045, -.126, .235), INK), tube(.028, .08, (s * .05, 0, .27), coat, .006)]
    e += [ball(.036, (.018 * (-1) ** i, .02 + .025 * i, .33 - .055 * i), mane) for i in range(5)] + [ball(.034, (0, -.10, .31), mane)]
    return out + put(e, .18, -.34 if real else -.32, .50 if real else .36, 1.05 if real else .9)


FEET = ((-.45, -.10), (-.15, -.16), (.15, -.16), (.45, -.10), (-.31, .18), (.31, .18))


def _beetle():
    navy, out = "#3a3f5c", [ball(.42, (0, 0, .52), "#e9c46a", (1, .75, 1.1)), ball(.31, (0, 0, 1.22), "#3a3f5c", (1.05, .85, .9))]
    for q in (-1, 1):
        out += [ball(.44, (q * .20, .20, .62), "#3f9e7a" if q > 0 else "#2c6f63", (.85, .7, 1.2)), ball(.115, (q * .12, -.22, 1.28), WHITE),
                ball(.055, (q * .115, -.32, 1.27), INK), ball(.045, (q * .24, -.22, 1.13), "#ff9aa8"),
                tube(.04, .13, (q * .07, -.27, 1.08), navy, .005, (29, -q * 29, 0)), tube(.018, .34, (q * .14, -.02, 1.46), navy, rot=(0, q * 43, 0)),
                ball(.05, (q * .385, -.02, 1.715), "#ff8fb6")]
    return out


def b_beetle(v):
    """"drummer": a mop of hair, drumsticks in his feelers, six big feet. "socks": the front ones are warm."""
    out, navy = _beetle(), "#3a3f5c"
    if v not in ("drummer", "socks"):
        return out + [tube(.030, .34, (s * .34, -.12, z), navy, rot=(0, s * a, 0)) for z, a in ((.72, 57), (.48, 77), (.26, 100)) for s in (-1, 1)]
    out += [ball(.34, (0, .045, 1.285), "#4a3328"), slab(.527, .05, .075, (0, -.252, 1.363), "#4a3328")]
    for q in (-1, 1):
        out += [tube(.018, .62, (q * .385, -.05, 1.68), "#d9a86c", .012, (20, -q * 24, 0)),
                slab(.05, .012, .016, (q * .022, -.300, 1.155), WHITE, (0, -q * 26, 0))]
    out = put(out, z=.16)
    for i, (x, y) in enumerate(FEET):
        out.append(tube(.032, .50, (x, y + .045, .08), navy, rot=(0, -math.copysign(20 * min(1, abs(x) / .3), x), 0)))
        if v == "socks" and i < 4:
            out += [ball(.125, (x, y - .02, .070), "#ffd34d", (.95, 1.42, .66)), tube(.072, .11, (x, y + .045, .09), "#fff6e0"),
                    tube(.074, .05, (x, y + .045, .14), "#ffd34d"), tube(.082, .03, (x, y + .045, .22), "#f08a3c")]
        else:
            out += [ball(.10, (x, y, .060), "#8f9be0", (.95, 1.30, .62))] + [ball(.040, (x + t, y - .115, .040), "#8f9be0") for t in (-.06, 0, .06)]
    return out


def b_little_monster(v):
    """A bean with an eggshell for a hat. "nap" sleeps under a long nightcap, "salad" grows leaves, "jog" runs."""
    c, r, nap = {"nap": "#b39ae0", "salad": "#7ccf7a", "jog": "#ff9a76"}.get(v, "#6fb7e8"), .24, v == "nap"
    out = [ball(r, (0, 0, .88 * r), c, (1, .86, .95), main=True)]
    for q in (-1, 1):
        out += [ball(.20 * r, (q * .93 * r, -.25 * r, .75 * r), c, (.7, .8, 1.2), main=True),
                ball(.11 * r, (q * .55 * r, -.74 * r, .88 * r), CHEEK, (1, .4, .6))]
        out.append(slab(.42 * r, .72 * r, .26 * r, (q * .42 * r, -.45 * r, 0), "#f4f7ff") if v == "jog" else
                   ball(.24 * r, (q * .42 * r, -.45 * r, .14 * r), c, (1, 1.3, .6), main=True))
        out += [slab(.17 * r, .05 * r, .06 * r, (q * .33 * r + w * .07 * r, -.84 * r, 1.04 * r), INK, (0, w * 26, 0)) for w in (-1, 1)] if nap \
            else [ball(.13 * r, (q * .33 * r, -.82 * r, 1.10 * r), INK, (1, .5, 1.25))]
    out.append(slab(.18 * r, .05 * r, .05 * r, (0, -.88 * r, .80 * r), INK))
    top = 1.42 * r
    if nap:
        out.append(tube(.90 * r, .22 * r, (0, 0, top - .16 * r), "#fff3dc"))
        x, z, a = 0, top + .05 * r, 0
        for i in range(4):
            big, h = .84 * r * (1 - i / 4), .30 * r
            out.append(tube(big, h, (x, 0, z), "#ffe08a" if i % 2 else "#5d6aa8", .86 * r * (1 - (i + 1) / 4), (0, math.degrees(a), 0)))
            x, z, a = x + .28 * r * math.sin(a), z + .28 * r * math.cos(a), a + .42
        return out + [ball(.19 * r, (x, 0, z), "#fff3dc")]
    if v == "salad":
        out += [ball(.36 * r, (.34 * r * math.cos(k * 1.257), .30 * r * math.sin(k * 1.257), top + .34 * r), "#5fae5b" if k % 2 else "#8fd06a",
                     (.6, .6, 1.3)) for k in range(5)]
        return out + [ball(.20 * r, (.10 * r, -.42 * r, top + .30 * r), "#e8504f")]
    if v == "jog":
        out.append(squash(tube(.90 * r, .20 * r, (0, 0, 1.26 * r), "#e8504f", .80 * r), y=.88))
    return out + put(_shell(.66 * r), z=top)


def _shell(R, c="#fff3dc"):
    """The top half of a broken egg: a dome with a zigzag edge."""
    out = _lathe(c, ((0, R), (.5 * R, .87 * R), (.85 * R, .5 * R), (R, .1 * R)))
    return out + [tube(0, .26 * R, (.86 * R * math.cos(a), .86 * R * math.sin(a), -.24 * R), c, .30 * R) for a in (k * math.pi / 4 for k in range(8))]


def b_eggshell(v):
    """Something has hatched: the cup stands, its lid lies beside it."""
    R, c, out = .115, "#fbeedd", []
    out += _lathe(c, ((0, .04), (.03, .085), (.08, R), (.14, R)))
    out += [tube(.034, .045, (.095 * math.cos(a), .095 * math.sin(a), .135), c, 0) for a in (k * math.pi / 4 for k in range(8))]
    out += [tube(.095, .006, (0, 0, .137), "#d9bfa4")]
    lid = _lathe(c, ((0, R), (.06, .1), (.12, .06), (.15, .01)))
    return out + put(lid, .30, -.05) + [tube(.03, .04, (.30 + .1 * math.cos(a), -.05 + .1 * math.sin(a), .0), c, 0, (0, 90, math.degrees(a)))
                                                                   for a in (k * math.pi / 3 + .3 for k in range(6))]


def b_egg_face(v):
    c = "#fbeedd"
    out = _lathe(c, ((0, .045), (.03, .085), (.09, .113), (.16, .115), (.22, .095), (.27, .06), (.305, .015)), main=True)
    out += [ball(.017, (rr * math.sin(a), -rr * math.cos(a), z), "#e8c9b0") for a, z, rr in ((-.75, .215, .092), (.9, .20, .098), (.95, .07, .096), (-.9, .055, .09))]
    out += [ball(.015, (x, -.112, .155), INK, (1, .6, 1.25)) for x in (-.035, .035)] + [slab(.030, .012, .008, (0, -.116, .116), INK)]
    out += [ball(.017, (x, -.100, .125), CHEEK, (1.2, .5, .7)) for x in (-.063, .063)]
    if v == "tie":
        out += [slab(.026, .014, .018, (0, -.117, .090), "#4f6fb0"), slab(.040, .012, .055, (0, -.103, .037), "#4f6fb0", (14, 0, 0))]
    if v == "bow":
        out += _bow("#ff7fb0", .075, (.03, -.05, .29))
    if v == "cracked":
        p = [(-.085 + .034 * i, .20 + .022 * (i % 2)) for i in range(6)]
        out += [_stroke(a, b, -.1 - .012 * (2 - abs(i - 2)), .009, INK) for i, (a, b) in enumerate(zip(p, p[1:]))]
    return out


def b_chick(v):
    y = "#ffd95a"
    out = [ball(.10, (0, 0, .09), y, main=True), ball(.082, (0, 0, .20), y, main=True), tube(.022, .05, (0, -.07, .19), "#f09a3c", .003, FRONT)]
    for q in (-1, 1):
        out += [ball(.014, (q * .034, -.074, .222), INK), ball(.016, (q * .05, -.066, .188), CHEEK, (1.2, .5, .7)),
                ball(.045, (q * .10, 0, .10), "#ffcf3f", (.4, 1, 1)), slab(.035, .05, .012, (q * .035, -.07, 0), "#f09a3c")]
    return out + (_bow("#ff7fb0", .065, (.035, -.03, .285)) if v == "bow" else [])


def b_cartoon_bear(v):
    """On its hind legs. "roaring" has its paws up, "sad" has just read something."""
    f, b, up = "#8a5a3c", "#d9a878", v == "roaring"
    out = [ball(.42, (0, 0, .62), f, (1, .85, 1.25), main=True), ball(.30, (0, -.17, .58), b, (1, .7, 1.15)), ball(.29, (0, 0, 1.32), f, main=True),
           ball(.13, (0, -.24, 1.27), b, (1.1, .8, .85)), ball(.045, (0, -.36, 1.31), INK, (1.3, .8, .9))]
    for q in (-1, 1):
        out += [ball(.032, (q * .10, -.262, 1.41), INK), ball(.10, (q * .21, .02, 1.56), f, (1, .6, 1), main=True),
                ball(.17, (q * .20, -.12, .13), f, (1, 1.3, .8), main=True),
                slab(.09, .02, .022, (q * .10, -.275, 1.475), INK, (0, q * (26 if v == "sad" else -26 if up else 0), 0)),
                dict(ball(.12, (q * (.50 if up else .42), -.12, 1.15 if up else .85), f, (1, 1, 2), main=True), rot=[0, q * 30 if up else 0, 0])]
    return out + ([ball(.05, (0, -.33, 1.20), "#7a2a32", (1.1, .6, 1))] if up else [])


def b_pizza_buddy(v):
    out = [roof(.36, .06, .39, (0, 0, .46), "#f6cf5a", (180, 0, 0)), slab(.42, .09, .075, (0, 0, .44), "#c98645")]
    out += [tube(.034, .012, (x, -.030, z + .10), "#cf4a3a", rot=FRONT) for x, z in ((-.10, .30), (.10, .29), (0, .09))]
    for q in (-1, 1):
        out += [ball(.019, (q * .045, -.036, .335), INK, (1, .5, 1.2)), slab(.018, .018, .14, (q * .03, 0, 0), INK), slab(.05, .07, .025, (q * .035, -.02, 0), INK)]
    return out + [slab(.045, .012, .013, (0, -.036, .275), INK)]


# --------------------------------------------------------------------------- cutlery that wants a job
def _arms(z, c, w=.115):
    return [ball(.05, (s * w, -.10, z), c, (1, 1, 1.1)) for s in (-1, 1)]


def b_spoon_face(v):
    c = "#d39a5c"
    return [tube(.06, 1.15, (0, 0, 0), c, .05), ball(.30, (0, 0, 1.42), c, (.92, .40, 1.18)), ball(.25, (0, -.045, 1.42), "#b87f45", (.90, .34, 1.15))] \
        + _face(-.135, 1.45, 1.25, v == "sad") + _arms(.88, c, .14)


def b_fork_face(v):
    out = [tube(.055, 1.05, (0, 0, 0), STEEL, .045), slab(.34, .07, .30, (0, 0, 1.02), STEEL)]
    for i in range(4):
        out += [slab(.055, .06, .34, (-.142 + .095 * i, 0, 1.30), STEEL), tube(.028, .07, (-.142 + .095 * i, 0, 1.64), STEEL, .002)]
    return out + _face(-.045, 1.17, .95, v == "sad") + _arms(.80, STEEL)


def b_whisk_face(v):
    red, out = "#d9484f", [tube(.06, .95, (0, 0, 0), "#d9484f", .05, main=True), ball(.12, (0, 0, 1.32), "#fff3e0")]
    p = [(.21 * math.sin(math.pi * min(1, .08 + .92 * i / 5)), .93 + .78 * (1 - math.cos(math.pi * i / 5)) / 2) for i in range(6)]
    for turn in range(0, 360, 60):                           # six wires
        a = math.radians(turn)
        for (r0, z0), (r1, z1) in zip(p, p[1:]):
            out.append(slab(.018, .018, math.hypot(r1 - r0, z1 - z0) + .008, (r0 * math.cos(a), r0 * math.sin(a), z0), STEEL,
                            (0, math.degrees(math.atan2(r1 - r0, z1 - z0)), turn)))
    sad = v != "happy"                                       # it always cries a little
    out += _face(-.125, 1.32, .85, sad) + _arms(.72, red)
    return out + ([ball(.022, (s * .10, -.20, z), "#8fdcff", (1, 1, 1.4)) for s, z in ((-1, 1.24), (1, 1.15), (-1, 1.02))] if sad else [])


# --------------------------------------------------------------------------- more peg people
def _tie(c, z=.42):
    return slab(.045, .02, .18, (0, -.215, z), c, (-8, 0, 0))


def _glasses():
    return [q for x in (-.075, .075) for q in (tube(.056, .012, (x, -.205, .94), INK, rot=FRONT), tube(.043, .014, (x, -.212, .94), "#dff3ff", rot=FRONT),
                                               ball(.015, (x, -.226, .94), INK))]


def b_peg_police(v):
    return _peg("#4a5fa8", "hair", "#2b2230", 2) + [tube(.22, .07, (0, 0, 1.05), "#2f3d78"), tube(.20, .10, (0, 0, 1.12), "#3d4f94", .27),
                                                    slab(.24, .14, .02, (0, -.22, 1.05), INK), ball(.035, (0, -.24, 1.17), "#ffd36b"),
                                                    ball(.04, (-.09, -.225, .50), "#ffd36b", (1, .5, 1))]


def b_peg_villain(v):
    return _peg("#4a2f6a", "top", "#241f3d") + [tube(.33, .80, (0, .07, 0), "#a02f46", .17), tube(.24, .12, (0, .05, .70), "#a02f46", .30)] \
        + [slab(.09, .02, .024, (q * .075, -.205, .985), INK, (0, q * 22, 0)) for q in (-1, 1)] \
        + [_stroke((0, .885), (q * .085, .91), -.212, .022, "#241f3d") for q in (-1, 1)]


def b_peg_taxman(v):
    """A top hat and a briefcase; "accountant" = a green eyeshade and a pencil."""
    if v == "accountant":
        return _peg("#6a7a9a", "hair", "#c9ccd6", 3) + _glasses() + [_tie("#c23b4a"), tube(.235, .03, (0, -.03, 1.02), "#3f9e7a"),
                                                                     tube(.012, .20, (.17, -.33, .50), "#f2c94c", rot=(20, 20, 0))]
    return _peg("#59607a", "top", "#2f3450", 3) + _glasses() + [_tie("#c23b4a"), slab(.30, .10, .22, (-.30, -.28, .26), "#7a4a36"),
                                                                slab(.10, .03, .03, (-.30, -.28, .48), INK), slab(.20, .012, .26, (.19, -.34, .50), WHITE)] \
        + [slab(.14, .008, .012, (.19, -.350, .71 - .045 * i), "#9aa3b5") for i in range(4)]


def b_peg_guitarist(v):
    suit, hair, c = "#4a5068", "#3a2620", {"white": "#f4efe6", "blue": "#4f8fd0"}.get(v, "#e0503c")
    out = _peg(suit) + [ball(.235, (0, .045, .985), hair), slab(.364, .05, .075, (0, -.174, 1.019), hair), slab(.10, .02, .18, (0, -.175, .53), WHITE, (-8, 0, 0)),
                        slab(.03, .02, .17, (0, -.195, .53), INK, (-8, 0, 0))]
    g = [ball(.15, (-.10, -.30, .44), c, (1, .3, 1), main=True), ball(.11, (.06, -.30, .46), c, (1, .3, 1), main=True),
         slab(.46, .03, .045, (.28, -.33, .43), "#7a4a36"), slab(.10, .035, .07, (.54, -.33, .42), INK), tube(.04, .01, (-.02, -.35, .45), INK, rot=FRONT)]
    return out + _lean(g, -20, (0, -.30, .44))


# --------------------------------------------------------------------------- machines and big things
def _wide(p):
    return squash(p, 1.22, .95)


def b_time_tub(v):
    """A bathtub on an oven: a toaster to steer, a hairdryer to push, the year in red. "flying" = its flames are on."""
    steel = "#aab6c6"
    out = [slab(.86, .74, .50, (0, 0, 0), "#dfe6ee"), slab(.70, .03, .32, (0, -.375, .05), steel), slab(.52, .02, .19, (0, -.395, .10), "#ff9a3c", glow=True),
           slab(.60, .04, .03, (0, -.41, .325), INK)]
    out += [tube(.030, .03, (x, -.37, .435), c, rot=FRONT) for x, c in ((-.30, "#e0503c"), (-.18, GOLD), (.18, "#59b07a"), (.30, "#4f8fd0"))]
    out += [_wide(tube(.46, .46, (0, 0, .50), "#f4efe6", .58)), _wide(tube(.62, .05, (0, 0, .96), "#ffffff")), _wide(tube(.55, .006, (0, 0, 1.008), "#8fa0b5"))]
    out += [slab(.50, .10, .24, (0, -.57, .66), INK)] + digits("2026", .15, (0, -.635, .705), "#ff5a5a", 1.45)
    out += [slab(.30, .18, .19, (0, -.50, 1.01), "#e0503c"), slab(.31, .19, .03, (0, -.50, 1.01), INK), slab(.07, .05, .035, (.17, -.53, 1.13), INK)]
    out += [slab(.17, .025, .15, (0, y, 1.13), "#b8743a") for y in (-.54, -.46)]
    out += [tube(.055, .24, (.41, -.56, .80), "#ff6fa5", .075, (0, 90, 0)), tube(.045, .06, (.64, -.56, .80), INK, rot=(0, 90, 0)), slab(.05, .05, .17, (.45, -.56, .60), "#d94f86")]
    out += [tube(.018, .62, (-.72, .12, .95), steel), tube(.05, .12, (-.72, .10, 1.56), steel, .20, (52, 0, 0)), ball(.035, (-.72, -.04, 1.68), "#ff5a5a", glow=True)]
    bulbs = ("#ffd36b", "#ff8fb6", "#8fd0ff", "#b8f08a")
    for i in range(12):
        a = math.pi * (i + .5) / 12
        if abs(math.cos(a)) > .3:
            out.append(ball(.032, (.76 * math.cos(a), -.585 * math.sin(a), .965), bulbs[i % 4], glow=True))
    if v != "flying":
        return out
    out = put(out, z=.5) + [tube(.13 if x else .15, .46 if x else .5, (x, 0, .5), c, .01, (180, 0, 0), glow=True) for x, c in ((-.28, "#ff8a3c"), (0, "#ffd36b"), (.28, "#ff8a3c"))]
    return out + [tube(.05, .36, (.70, -.56, 1.30), "#8fd0ff", .005, (0, 90, 0), glow=True)]


def b_convertible(v):
    c = {"blue": "#7fb4e6", "white": "#f2efe8"}.get(v, "#e87a9a")
    out = [slab(1.5, 1.3, .34, (0, -.55, .30), c, main=True), slab(1.5, .10, .30, (0, .12, .60), c, main=True), slab(1.5, .2, .55, (0, 1.5, .35), c, main=True),
           slab(1.3, 1.4, .10, (0, .8, .32), INK), slab(1.3, .03, .03, (0, .02, 1.18), INK), slab(.62, .04, .12, (0, -1.21, .36), INK)]
    for s in (-1, 1):
        out += [slab(.10, 1.5, .30, (s * .70, .75, .60), c, main=True), slab(.03, .03, .32, (s * .64, .05, .88), INK),
                tube(.12, .04, (s * .52, -1.20, .46), "#fff3c4", rot=FRONT, glow=True), slab(.50, .14, .55, (s * .33, 1.05, .42), "#f4efe6")]
        out += [tube(.24, .16, (s * .70 - .08, y, .24), INK, rot=(0, 90, 0)) for y in (-.7, 1.1)]
        out += [tube(.10, .17, (s * .70 - .085, y, .24), "#c4d2dd", rot=(0, 90, 0)) for y in (-.7, 1.1)]
    return out


def b_finish_arch(v):
    out = [tube(.03, 2.25, (s * .86, 0, 0), WHITE) for s in (-1, 1)]
    out += [slab(1.80, .03, .30, (0, 0, 1.95), "#d9504f", main=True), slab(1.5, .01, .24, (0, -.017, 1.98), "#fff6e6", text="START" if v == "start" else "FINISH")]
    for i in range(18):
        out.append(slab(.10, .032, .09, (-.85 + .1 * i, 0, 1.86 - .09 * (i % 2)), INK))
    return out + [slab(1.80, .03, .18, (0, .001, 1.77), WHITE), slab(1.9, .30, .012, (0, 0, 0), WHITE)] \
        + [slab(.095, .15, .016, (-.9025 + .095 * i, -.075 + .15 * (i % 2), 0), INK) for i in range(20)]


def b_time_bomb(v):
    out = [q for i in range(5) for q in (tube(.055, .34, (-.20 + .10 * i, .06, 0), "#d9484f", main=True), tube(.056, .03, (-.20 + .10 * i, .06, .25), "#a83a36"))]
    out += [slab(.46, .20, .22, (0, -.04, 0), INK)] + digits("0", .14, (-.14, -.145, .04), "#ff5a5a") + digits("03", .14, (.07, -.145, .04), "#ff5a5a")
    out += [slab(.022, .016, .022, (-.065, -.145, z), "#ff5a5a", glow=True) for z in (.07, .125)]
    for s, c in ((1, "#ff5a5a"), (-1, "#5a9aff")):
        out += [tube(.010, .16, (-s * .08, -.08, .21), c, rot=(0, -s * 25, 0)), tube(.010, .13, (-s * .148, -.08, .352), c, rot=(-70, 0, 0))]
    return out


def b_gold_cat(v):
    g = "#e8b53c"
    out = [tube(.52, .34, (0, 0, 0), WHITE), tube(.44, .10, (0, 0, .34), WHITE), tube(.27, .80, (0, 0, .44), g, .13), ball(.27, (0, 0, 1.40), g, (1, .95, 1)),
           slab(.05, .02, .016, (0, -.262, 1.31), INK)]
    for s in (-1, 1):
        out += [tube(.10, .20, (s * .15, .02, 1.58), g, .004, (0, s * 16, 0)), slab(.075, .02, .022, (s * .095, -.255, 1.40), INK),
                ball(.075, (s * .19, -.17, .92), g), tube(.06, .55, (s * .22, .05, .95), g, .085)]
    return out


def b_sock_exhibit(v):
    sock, pale = "#c9547a", "#fff0e6"
    s = [slab(.10, .09, .20, (.03, 0, .05), sock, main=True), slab(.17, .09, .085, (-.005, 0, 0), sock, main=True), slab(.105, .095, .035, (.03, 0, .22), pale),
         slab(.045, .094, .089, (-.085, 0, -.002), pale), slab(.104, .094, .03, (.03, 0, .15), pale), slab(.104, .094, .03, (.03, 0, .09), pale)]
    return [tube(.24, .80, (0, 0, 0), WHITE), tube(.28, .07, (0, 0, .80), "#e8b53c"), slab(.32, .02, .14, (0, -.25, .60), "#f4d58a", text="SOCK")] + put(s, z=.872, k=1.7)


# --------------------------------------------------------------------------- small things
def b_carrot_bucket(v):
    out = [tube(.15, .26, (0, 0, 0), "#9fb3c4", .19, main=True), tube(.205, .025, (0, 0, .245), "#c4d2dd"), tube(.17, .01, (0, 0, .262), "#5a4632")]
    for i in range(9):
        a, k = i * .785, 0 if i == 8 else .10
        x, y, lean = k * math.cos(a), k * math.sin(a), (-math.sin(a) * 14 * (k > 0), math.cos(a) * 14 * (k > 0), 0)
        out.append(tube(.012, .20, (x, y, .22 + .03 * (i % 3)), "#f08a3c", .042, lean))
        z = .43 + .03 * (i % 3)
        out += [ball(.022, (x * 1.5 + q * .014, y * 1.5, z), "#5fae5b", (.7, .7, 2.2)) for q in (-1, 1)]
    return out


def b_snare_cymbal(v):
    steel = "#9fb3c4"
    out = [tube(.016, .92, (.10 * math.cos(a), .10 * math.sin(a), 0), steel) for a in (.5, 2.6, 4.7)]
    out += disc(.19, .15, (0, 0, .90), "#d9504f", main=True) + disc(.197, .022, (0, 0, .90), "#c4d2dd") + disc(.197, .022, (0, 0, 1.03), "#c4d2dd")
    out += disc(.18, .008, (0, 0, 1.052), WHITE) + [tube(.014, 1.12, (.44, .04, 0), steel), ball(.035, (.44, .03, 1.145), "#e8b53c")]
    out += [tube(.20, .014, (.44, .04, 1.12), "#e8b53c", rot=(18, 0, 0))]
    out += [slab(.24, .016, .016, (.44, .04, z), steel, (0, a, 0)) for z, a in ((.02, 20), (.02, -20))]
    return out + [tube(.014, .44, (s * .05 - s * .16, -.16, 1.075), "#d9a86c", .010, (-60, s * 24, 0)) for s in (-1, 1)]


def b_great_sword(v):
    blade = "#cfd6e4"
    return [slab(.14, .03, 1.25, (0, 0, .36), blade), slab(.03, .036, 1.2, (0, 0, .38), "#eef3fb"), roof(.14, .03, .16, (0, 0, 1.61), blade),
            slab(.42, .07, .06, (0, 0, .30), "#e0bd74"), tube(.026, .26, (0, 0, .04), "#7a4a36", main=True), ball(.05, (0, 0, .03), "#d9484f"),
            ball(.03, (0, -.035, .33), "#d9484f")]


def b_long_list(v):
    out = [slab(.34, .012, 1.50, (0, 0, .10), "#fffaf0"), tube(.045, .40, (-.20, 0, 1.60), WOOD, rot=(0, 90, 0)), tube(.055, .36, (-.18, -.03, .06), "#fffaf0", rot=(0, 90, 0))]
    out += [slab(.34, .30, .012, (0, -.20, .004), "#fffaf0")]
    for i in range(17):                                      # wavy handwriting, and a red tick here and there
        out.append(slab((.19, .15, .21, .17)[i % 4], .008, .018, (.02 - .01 * (i % 3), -.008, 1.48 - .083 * i), "#5a5f8a"))
        out.append(slab(.022, .008, .022, (-.135, -.008, 1.478 - .083 * i), "#d9484f" if i % 3 == 0 else "#5a5f8a"))
    return out


def b_soap_bar(v):
    c, c2 = {"pink": ("#f2a7c0", "#c0507a"), "green": ("#a9dcb0", "#3f8a55")}.get(v, ("#c3a4ee", "#6a3fa8"))
    return [slab(.26, .075, .15, (0, 0, 0), c, main=True), slab(.22, .085, .11, (0, 0, .02), c, main=True), slab(.20, .012, .075, (0, -.044, .0375), WHITE, text="SOAP")] \
        + [ball(r, at, "#eef6ff") for r, at in ((.030, (-.10, -.03, .165)), (.022, (-.055, -.03, .17)), (.018, (.10, -.05, .15)), (.016, (.13, -.03, .11)))]


def b_heart_box(v):
    c = {"blue": "#8fd0ff", "purple": "#b98af0"}.get(v, "#ff8fb6")
    return [dict(p, main=True) for p in _heart(.075, (0, 0, .079), c)] + [tube(.028, .012, (0, -.038, .088), WHITE, rot=FRONT)] \
        + [slab(.032, .006, .010, (0, -.050, .083), "#d9484f"), slab(.010, .006, .032, (0, -.050, .072), "#d9484f")]


def b_speech_bubble(v):
    """"locked" = a grey face behind a padlock."""
    out = [slab(.62, .03, .44, (0, 0, .12), BUBBLE), slab(.56, .03, .50, (0, 0, .09), BUBBLE), squash(tube(.07, .16, (-.18, 0, .13), BUBBLE, .002, (180, -14, 0)), y=.4)]
    if v == "heart":
        return out + _heart(.13, (0, -.03, .33), "#ff5f8f")
    if v == "locked":
        g = "#a7a3b5"
        out += [ball(.14, (-.02, -.02, .35), g, (1, .35, 1)), slab(.13, .05, .10, (.12, -.09, .17), "#e8b53c"), slab(.10, .03, .02, (.12, -.09, .325), INK)]
        out += [slab(.02, .03, .07, (.12 + s * .04, -.09, .26), INK) for s in (-1, 1)] + [slab(.022, .02, .05, (-.02 + s * .05, -.065, .345), INK) for s in (-1, 1)]
        return out + [slab(.05, .02, .016, (-.02, -.060, .283), INK)] + [_stroke((-.02 + s * .024, .291), (-.02 + s * .050, .310), -.060, .018, INK) for s in (-1, 1)]
    return out + [ball(.05, (x, -.02, .34), INK, (1, .4, 1)) for x in (-.16, 0, .16)]


def b_smiley(v):
    cat, c = v == "cat", "#c9a2f0" if v == "cat" else "#ffd34d"
    out = disc(.14, .05, (0, .025, .14), c, .12, FRONT, main=True) + disc(.14, .03, (0, .05, .14), c, rot=FRONT, main=True)
    if cat:
        out += [tube(.05, .11, (s * .085, .03, .225), c, .004, (0, s * 17, 0), main=True) for s in (-1, 1)]
    out += [slab(.024, .02, .055, (s * .05, -.03, .145), INK) for s in (-1, 1)]
    return out + [slab(.05, .02, .018, (0, -.03, .075), INK)] + [_stroke((s * .024, .084), (s * .055, .108), -.03, .020, INK) for s in (-1, 1)]


def b_cold_pillow(v):
    c, f = "#dff2ff", "#4aa8f0"
    out = [ball(.30, (0, 0, .25), c, (1.36, .42, .92), main=True), slab(.70, .08, .40, (0, 0, .05), c, main=True)]
    out += [squash(tube(.10, .17, (x * .29, 0, .25 + z * .14), c, .03, (0, 90 + x * z * -38 if x > 0 else -90 + z * 38, 0), main=True), y=.6) for x in (-1, 1) for z in (-1, 1)]
    for a in range(0, 180, 60):
        t = math.radians(a)
        out.append(_stroke((-.15 * math.sin(t), .25 - .15 * math.cos(t)), (.15 * math.sin(t), .25 + .15 * math.cos(t)), -.135, .030, f, glow=True))
    for a in range(0, 360, 60):
        t = math.radians(a)
        x, z = .10 * math.sin(t), .25 + .10 * math.cos(t)
        out += [_stroke((x, z), (x + .05 * math.sin(t + q), z + .05 * math.cos(t + q)), -.135, .020, f, glow=True) for q in (-.9, .9)]
    return out


STROKES = {"M": ((0, 0, 0, 1), (0, 1, .5, .4), (.5, .4, 1, 1), (1, 1, 1, 0)), "E": ((0, 0, 0, 1), (0, 1, 1, 1), (0, .5, .8, .5), (0, 0, 1, 0)),
           "O": ((0, 0, 0, 1), (0, 1, 1, 1), (1, 1, 1, 0), (1, 0, 0, 0)), "W": ((0, 1, .2, 0), (.2, 0, .5, .6), (.5, .6, .8, 0), (.8, 0, 1, 1)),
           "P": ((0, 0, 0, 1), (0, 1, 1, 1), (1, 1, 1, .5), (1, .5, 0, .5)), "N": ((0, 0, 0, 1), (0, 1, 1, 0), (1, 0, 1, 1))}


def b_neon_sign(v):
    word, c, c2 = ("OPEN", "#4fe3f0", "#ff5fa8") if v == "open" else ("MEOW", "#ff5fa8", "#4fe3f0")
    out = [slab(1.0, .10, .50, (0, 0, 0), "#241f3d")]
    out += [slab(.94, .03, .03, (0, -.06, z), c2, glow=True) for z in (.03, .44)] + [slab(.03, .03, .44, (x, -.06, .03), c2, glow=True) for x in (-.455, .455)]
    for i, ch in enumerate(word):
        x = -.37 + .20 * i
        out += [_stroke((x + .14 * a, .13 + .24 * b), (x + .14 * p, .13 + .24 * q), -.07, .028, c, glow=True) for a, b, p, q in STROKES[ch]]
    return out


def b_ring_box(v):
    red, lid = {"blue": ("#4a6fb0", "#3a5a96"), "black": ("#3a3a44", "#2b2b34")}.get(v, ("#c23b4a", "#a02f3d"))
    return [slab(.10, .08, .05, (0, 0, 0), red, main=True), slab(.085, .065, .006, (0, 0, .048), "#f4efe6"), slab(.10, .02, .08, (0, .045, .045), lid, (-8, 0, 0)),
            tube(.027, .008, (0, -.005, .072), "#ffd36b", rot=FRONT), tube(.019, .002, (0, -.013, .072), lid, rot=FRONT),
            tube(.003, .012, (0, -.010, .096), "#bfe9ff", .014, glow=True), tube(.014, .006, (0, -.010, .108), "#eafaff", .009, glow=True)]


def b_flower_crown(v):
    cs, out = ("#ffffff", "#ff8fb6", "#ffd36b"), []
    for i in range(11):
        a = 2 * math.pi * i / 11
        x, y = .098 * math.cos(a), .098 * math.sin(a)
        out += [ball(.027, (x, y, .030), cs[i % 3]), ball(.010, (x * 1.22, y * 1.22, .034), "#f2a03c"), ball(.026, (x * .96, y * .96, .014), "#5fae5b", (1, 1, .55))]
    return out


def b_music_note(v):
    c = {"pink": "#ff8fb6", "blue": "#8fd0ff", "black": INK}.get(v, "#ffd36b")
    return [ball(.045, (0, 0, .041), c, (1.2, .6, .9), main=True), slab(.014, .014, .17, (.047, 0, .045), c, main=True),
            slab(.07, .014, .035, (.072, 0, .185), c, (0, 20, 0), main=True)]


def b_moving_box(v):
    """Everything she owns: a heart on the box, a plant and a lamp look out."""
    w, d, h, c, n = .46, .34, .30, "#c99a66", "#b3834f"
    out = [slab(w, d, .02, (0, 0, 0), n)]
    for s in (-1, 1):
        out += [slab(w, .02, h, (0, s * d / 2, 0), c, main=True), slab(.02, d, h, (s * w / 2, 0, 0), n),
                slab(.02, d, .15, (s * w / 2, 0, h), c, (0, s * 141, 0), main=True), slab(w, .02, .15, (0, s * d / 2, h), c, (-141 if s > 0 else 95, 0, 0), main=True)]
    out += _heart(.07, (0, -d / 2 - .02, .11), "#ff5f8f") + [tube(.06, .22, (-.10, 0, .08), "#c9735a", .075)]
    out += [squash(tube(.05, .26, (-.10, 0, .28), g, .004, (rx, ry, 0)), y=.6) for g, rx, ry in (("#5fae5b", 0, 0), ("#6fbd63", 0, 34), ("#4f9a4c", 0, -34), ("#6fbd63", 24, 12))]
    return out + [tube(.014, .30, (.12, 0, .1), INK), tube(.10, .13, (.12, 0, .38), "#ffd98a", .055, glow=True)]


def b_tea_cozy(v):
    """A teapot in its knitted hat."""
    c, c2 = ("#8fb4d8", "#f4f7ff") if v == "blue" else ("#f19ab8", "#fff0f4")
    out = _lathe(c, ((0, .145), (.07, .155), (.14, .13), (.19, .08), (.215, .02)), main=True)
    out += [tube(r, .02, (0, 0, z), c2, r - .002) for z, r in ((.03, .155), (.09, .156))]
    return out + [ball(.040, (0, 0, .235), "#7fc49a"), tube(.030, .13, (-.13, 0, .06), "#fffaf0", .018, (0, -48, 0)),
                  slab(.07, .022, .022, (.17, 0, .13), "#fffaf0"), slab(.022, .022, .09, (.20, 0, .055), "#fffaf0"), slab(.07, .022, .022, (.17, 0, .045), "#fffaf0")]


def b_bobble_hat(v):
    c = {"red": "#d9504f", "green": "#6cbf5a", "pink": "#f19ab8"}.get(v, "#5d8fc4")
    out = _lathe(c, ((.04, .135), (.10, .132), (.16, .10), (.20, .055), (.215, .02)), main=True)
    out += [tube(.150, .055, (0, 0, 0), "#e9f0ff"), ball(.050, (0, 0, .245), WHITE)]
    return out + [slab(.022, .012, .058, (.147 * math.sin(a), -.147 * math.cos(a), -.001), "#c9d4ea", (0, 0, math.degrees(a))) for a in (-.9, -.45, 0, .45, .9)]


# --------------------------------------------------------------------------- the catalogue
MORE = {
    # ("bl haj" is what a file name leaves of it)
    "shark_plush": _e("Shark plush", ["shark plush", "plush shark", "shark plushie", "plushie shark", "toy shark", "shark toy",
                                      "stuffed shark", "shark stuffed animal", "cuddly shark", "fluffy shark", "blahaj",
                                      "blahaj plush", "blahaj plushie", "blahaj shark", "bl haj"], .42, b_shark_plush, "Toys",
                      "near", "floor", ("plain", "bow")),
    "box_horse": _e("Cardboard box horse", ["cardboard horse", "box horse", "horse box", "horse cardboard box", "horse made of cardboard",
        "cardboard box horse"], 0.689, b_box_horse, "Toys", "near", "floor", ("plain", "real"), ("trailer", "race")),
    "beetle_drummer": _e("Beetle drummer", ["beetle drummer", "drumming beetle", "drummer beetle", "beetle drumsticks"], 2.387, lambda v:
        b_beetle(v or "drummer"), "Toys", "near", "floor", ("drummer", "socks")),
    "cartoon_beetle": _e("Cartoon beetle", ["cartoon beetle", "cute beetle", "friendly beetle", "big beetle", "giant beetle"], 1.707,
        lambda v: b_beetle("plain"), "Toys", "near", "floor", (), ("car",)),
    "little_monster": _e("Little monster in an eggshell", ["little monster", "cute monster", "friendly monster", "baby monster",
        "bean monster", "egg monster", "nap monster", "sleepy monster", "salad monster"], 0.516, b_little_monster, "Toys", "near",
        "floor", ("plain", "nap", "salad", "jog"), ("truck", "energy", "drink", "can", "cookie", "loch", "ness")),
    "eggshell": _e("Hatched eggshell", ["eggshell", "egg shell", "hatched egg", "broken eggshell", "empty egg"], 0.21, b_eggshell, "Farm",
        "scatter", "table"),
    "egg_face": _e("Egg with a face", ["egg face", "cute egg", "egg bow", "egg tie", "hatching egg", "cracking egg"], 0.305, b_egg_face,
        "Food", "scatter", "table", ("plain", "tie", "bow", "cracked")),
    "chick": _e("Chick", ["chick", "baby chick", "yellow chick", "baby chicken"], 0.292, b_chick, "Farm", "scatter", "table", ("plain",
        "bow"), ("flick",)),
    "cartoon_bear": _e("Cartoon bear", ["cartoon bear", "standing bear", "roaring bear", "sad bear", "friendly bear", "grizzly bear",
        "grizzly"], 1.666, b_cartoon_bear, "Toys", "near", "floor", ("plain", "roaring", "sad"), ("teddy", "plush", "stuffed", "gummy",
        "trap", "market")),
    "pizza_buddy": _e("Pizza slice with a face", ["pizza face", "pizza slice face", "walking pizza", "pizza legs", "happy pizza slice"],
        0.515, b_pizza_buddy, "Food", "scatter", "table"),
    "spoon_face": _e("Wooden spoon with a face", ["spoon face", "giant spoon", "big spoon", "giant wooden spoon", "big wooden spoon",
        "talking spoon", "sad spoon"], 1.774, b_spoon_face, "Kitchen", "near", "floor", ("happy", "sad")),
    "fork_face": _e("Fork with a face", ["fork face", "giant fork", "big fork", "talking fork", "sad fork"], 1.71, b_fork_face, "Kitchen",
        "near", "floor", ("happy", "sad"), ("road", "lift")),
    "whisk_face": _e("Whisk with a face", ["whisk face", "giant whisk", "big whisk", "crying whisk", "sad whisk", "happy whisk"], 1.722,
        b_whisk_face, "Kitchen", "near", "floor", ("sad", "happy")),
    "peg_police": _e("Peg police officer", ["peg police officer", "toy police officer", "toy policeman", "police officer figure",
        "policeman figure"], 1.22, b_peg_police, "Toys", "near", "floor"),
    "peg_villain": _e("Peg villain", ["peg villain", "toy villain", "villain figure", "cartoon villain"], 1.39, b_peg_villain, "Toys",
        "near", "floor"),
    "peg_taxman": _e("Peg taxman", ["peg taxman", "toy taxman", "taxman figure", "peg accountant", "toy accountant", "accountant figure"],
        1.39, b_peg_taxman, "Toys", "near", "floor", ("taxman", "accountant")),
    "peg_guitarist": _e("Peg guitarist", ["peg guitarist", "toy guitarist", "guitarist figure", "peg musician", "toy musician"], 1.22,
        b_peg_guitarist, "Toys", "near", "floor", ("red", "white", "blue")),
    "time_tub": _e("Bathtub time machine", ["bathtub time machine", "time machine bathtub", "time travel bathtub", "flying bathtub",
        "time machine tub"], 1.791, b_time_tub, "Sci-fi", "near", "floor", ("standing", "flying")),
    "convertible": _e("Convertible car", ["convertible", "convertible car", "open car", "cabriolet", "pink convertible"], 1.21,
        b_convertible, "Vehicles", "far", "floor", ("pink", "blue", "white")),
    "finish_arch": _e("Finish line", ["finish line", "finish line arch", "finish arch", "start line", "starting line", "race arch",
        "race banner"], 2.25, b_finish_arch, "Sports", "far", "floor", ("finish", "start")),
    "time_bomb": _e("Time bomb", ["time bomb", "ticking bomb", "ticking time bomb", "dynamite", "bomb timer", "bomb clock"], 0.406,
        b_time_bomb, "Adventure", "scatter", "floor"),
    "gold_cat": _e("Golden cat statue", ["golden cat statue", "gold cat statue", "cat statue", "statue of a cat", "statue of the cat",
        "golden statue", "gold statue"], 1.8, b_gold_cat, "Museum", "near", "floor"),
    "sock_exhibit": _e("Sock on display", ["sock exhibit", "sock museum exhibit", "museum sock", "sock pedestal", "sock display"], 1.305,
        b_sock_exhibit, "Museum", "near", "floor"),
    "carrot_bucket": _e("Bucket of carrots", ["bucket of carrots", "carrot bucket", "carrots bucket"], 0.538, b_carrot_bucket, "Farm",
        "scatter", "floor"),
    "snare_cymbal": _e("Snare drum and cymbal", ["snare", "cymbal", "cymbals", "drum and cymbal", "snare drum and cymbal"], 1.314,
        b_snare_cymbal, "Music", "near", "floor"),
    "great_sword": _e("Greatsword", ["greatsword", "great sword", "giant sword", "huge sword", "broadsword", "two handed sword"], 1.79,
        b_great_sword, "Adventure", "near", "floor", (), ("fish",)),
    "long_list": _e("Very long list", ["long list", "endless list", "very long list", "long to do list", "long petition", "petition"],
        1.641, b_long_list, "Office", "near", "floor"),
    "soap_bar": _e("Bar of soap", ["bar of soap", "soap bar", "piece of soap"], 0.195, b_soap_bar, "Bathroom", "scatter", "table",
        ("purple", "pink", "green")),
    "heart_box": _e("Heart-shaped pill box", ["heart box", "pill box", "heart pill box", "heart shaped box", "heart shaped pill box"],
        0.148, b_heart_box, "Body", "scatter", "table", ("pink", "blue", "purple"), ("gift", "music")),
    "speech_bubble": _e("Speech bubble", ["speech bubble", "chat bubble", "message bubble", "locked emoji", "typing bubble"], 0.632,
        b_speech_bubble, "Symbols", "near", "table", ("typing", "heart", "locked")),
    "smiley": _e("Smiley", ["smiley", "smiley face", "happy face", "emoji", "emoticon", "cat emoji", "smile emoji"], 0.27, b_smiley,
        "Symbols", "scatter", "table", ("smile", "cat"), ("locked",)),
    "cold_pillow": _e("Cold pillow", ["cold pillow", "cool pillow", "cold side of the pillow", "cool side of the pillow",
        "pillow snowflake", "ice cold pillow"], 0.647, b_cold_pillow, "Home", "scatter", "floor"),
    "neon_sign": _e("Neon sign", ["neon sign", "neon meow sign", "neon open sign", "neon shop sign"], 0.5, b_neon_sign, "Street", "wall",
        "wall", ("meow", "open")),
    "ring_box": _e("Ring in a box", ["ring box", "engagement ring", "wedding ring", "diamond ring", "proposal ring"], 0.126, b_ring_box,
        "Party", "scatter", "table", ("red", "blue", "black")),
    "flower_crown": _e("Flower crown", ["flower crown", "crown of flowers", "flower wreath crown"], 0.057, b_flower_crown, "Clothes",
        "scatter", "table"),
    "music_note": _e("Music note", ["music note", "musical note", "note of music", "song note"], 0.229, b_music_note, "Music", "scatter",
        "table", ("yellow", "pink", "blue", "black")),
    "moving_box": _e("Moving box", ["packed moving box", "box of belongings", "packed box", "moving out box"], 0.54, b_moving_box, "Home",
        "scatter", "floor", (), ("gift",)),
    "tea_cozy": _e("Teapot in a tea cozy", ["tea cozy", "tea cosy", "teapot cozy", "teapot cosy", "knitted teapot"], 0.275, b_tea_cozy,
        "Kitchen", "scatter", "table", ("pink", "blue")),
    "bobble_hat": _e("Bobble hat", ["bobble hat", "woolly hat", "wooly hat", "beanie", "winter hat", "knitted hat", "pom pom hat"], 0.296,
        b_bobble_hat, "Clothes", "scatter", "table", ("blue", "red", "green", "pink"), ("propeller",)),
}

import stock_props as _stock  # noqa: E402
_stock.add_more(MORE, __name__)
