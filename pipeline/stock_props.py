"""Stock props: low-poly objects built by hand in code (original designs made for this studio), part of the studio
like the set bases. No AI and no ComfyUI ever touches them: no redesign, no look check, no sprite, no "make it real
3D". They rank with your imported models - imported / stock first, then on-demand props (designed or made when a
video needs them).

Each entry: name, words (what it's called - phrases; the thing's own word must be one of them), height (real metres,
the parts are scaled to it), place / on (floor | table | wall), category, and `build(variant)` -> parts (the
propgen format: shape box|cylinder|cone|pyramid|sphere|rock, pos = CENTRE, size = full size, rot in degrees, color,
glow; `main: True` = takes a colour named in the looks: "a blue mug"; `image` = a picture on its face, a plane
facing -y, see stock_art.py). Front faces -y (the camera). Variants: `variants` = names; the looks pick one ("a
sunset painting"), else the thing's name picks one the same way every time (another painting gets another design).

Style rules (every prop): chunky readable shapes, few parts (props 4-20), 8-sided cylinders / 8x5 spheres (the
renderer's), flat colours from PAL, no tiny details that vanish at 216x384.
"""
import hashlib
import math
import re

import propwords as PW

# one palette for every stock prop: soft N64 colours that sit together in any set
PAL = {
    "wood": "#a8744a", "wood_d": "#6e4a2e", "cream": "#efe3c8", "white": "#f2efe8", "paper": "#f6f0dc",
    "red": "#d9524a", "red_d": "#a83a36", "pink": "#f08fb0", "pink_l": "#f7c1d2", "orange": "#ef9440",
    "yellow": "#f2c94c", "gold": "#e8b83a", "gold_d": "#b88a22", "green": "#6cbf5a", "green_d": "#3f8a45",
    "teal": "#3fb0a8", "sky": "#8fcbea", "blue": "#4a86d9", "blue_d": "#2e5aa0", "navy": "#2e3e6b",
    "purple": "#8a63c9", "lilac": "#c3a6e8", "grey": "#9aa0a8", "grey_d": "#5d636e", "dark": "#3a3a44",
    "black": "#24242c", "metal": "#b8c0c8", "tan": "#d9a764", "tan_d": "#b07a3e", "brown": "#8a5a3a",
    "choc": "#5a3424", "glass": "#bfe6f5", "screen": "#7ac8ff", "flame": "#ffb040", "glowy": "#ffe680",
}
P = PAL

# colour words in the looks -> the `main` parts ("a green mug")
COLOUR_WORDS = {"red": "#d9524a", "orange": "#ef9440", "yellow": "#f2c94c", "green": "#6cbf5a", "blue": "#4a86d9",
                "purple": "#8a63c9", "violet": "#8a63c9", "pink": "#f08fb0", "brown": "#8a5a3a", "black": "#2a2a32",
                "white": "#f2efe8", "grey": "#9aa0a8", "gray": "#9aa0a8", "gold": "#e8b83a", "golden": "#e8b83a",
                "silver": "#c8d0d8", "teal": "#3fb0a8", "turquoise": "#3fc0c0", "navy": "#2e3e6b",
                "cream": "#efe3c8", "lilac": "#c3a6e8", "lavender": "#c3a6e8", "mint": "#9fe0c0",
                "beige": "#d8c8a8", "cyan": "#5fd0e8", "magenta": "#d050a8", "maroon": "#7a2a32"}


def _p(shape, x, y, z, w, d, h, c, rot=(0, 0, 0), glow=False, main=False, **kw):
    part = {"shape": shape, "pos": [x, y, z], "size": [w, d, h], "rot": list(rot), "color": c, "glow": glow}
    if main:
        part["main"] = True
    part.update(kw)
    return part


def box(*a, **k):
    return _p("box", *a, **k)


def cyl(*a, **k):
    return _p("cylinder", *a, **k)


def sph(*a, **k):
    return _p("sphere", *a, **k)


def cone(*a, **k):
    return _p("cone", *a, **k)


def pyr(*a, **k):
    return _p("pyramid", *a, **k)


def rock(*a, **k):
    return _p("rock", *a, **k)


def pic(x, y, z, w, h, image):
    """A picture on a face: a flat plane looking at the camera (-y), the image fills it."""
    return {"shape": "box", "pos": [x, y, z], "size": [w, 0.004, h], "rot": [0, 0, 0], "color": "#ffffff",
            "glow": False, "image": f"assets/stock/art/{image}.png"}


def ring(n, r, z, make):
    """n parts round a circle (radius r) in the front plane (x-z): make(x, z, angle_deg) -> part."""
    return [make(r * math.cos(math.radians(a)), z + r * math.sin(math.radians(a)), a)
            for a in (360.0 * k / n + 90 for k in range(n))]


def tilt(parts, deg):
    """Lean a flat thing towards the camera (about x): positions turned, rot x added (parts with only x rotation)."""
    t = math.radians(deg)
    out = []
    for p in parts:
        x, y, z = p["pos"]
        q = dict(p, pos=[x, y * math.cos(t) - z * math.sin(t), y * math.sin(t) + z * math.cos(t)],
                 rot=[p["rot"][0] + deg, p["rot"][1], p["rot"][2]])
        out.append(q)
    return out


# --------------------------------------------------------------------------- the props
# Each build(v) gets the variant name (or None) and returns parts in any units - stock_def scales to `height`.

def b_apple(v):
    c = {"green": P["green"], "yellow": P["yellow"]}.get(v, P["red"])
    return [sph(0, 0, .045, .095, .09, .085, c, main=True), cyl(0, 0, .095, .008, .008, .025, P["brown"]),
            box(.014, 0, .1, .03, .006, .014, P["green_d"], rot=(0, -30, 0))]


def b_banana(v):
    y = P["yellow"]
    return [cyl(-.055, 0, .032, .036, .036, .07, y, rot=(0, 60, 0), main=True),
            cyl(0, 0, .018, .038, .038, .07, y, rot=(0, 90, 0), main=True),
            cyl(.055, 0, .032, .036, .036, .07, y, rot=(0, 120, 0), main=True),
            sph(-.088, 0, .052, .018, .018, .018, P["brown"]), sph(.088, 0, .052, .018, .018, .018, P["brown"])]


def b_pizza(v):
    out = [cyl(0, 0, .01, .36, .36, .02, P["tan"]), cyl(0, 0, .022, .32, .32, .008, P["yellow"], main=True)]
    for k in range(7):
        a, r = k * 2.4, .06 + (k % 3) * .035
        out.append(cyl(r * math.cos(a), r * math.sin(a), .028, .05, .05, .006, P["red"]))
    return out


def b_pizza_slice(v):
    return [pyr(0, -.01, .012, .2, .022, .24, "#f2b84a", rot=(90, 0, 0), main=True),
            cyl(0, .11, .016, .032, .032, .2, P["tan_d"], rot=(0, 90, 0)),
            cyl(-.03, .03, .025, .045, .045, .006, P["red"]), cyl(.035, .05, .025, .045, .045, .006, P["red"]),
            cyl(.0, -.04, .025, .035, .035, .006, P["red"])]


def b_burger(v):
    return [cyl(0, 0, .015, .12, .12, .03, P["tan"]), cyl(0, 0, .042, .125, .125, .026, P["choc"], main=True),
            box(0, 0, .058, .115, .115, .008, P["yellow"], rot=(0, 0, 45)),
            cyl(0, 0, .066, .132, .132, .01, P["green"]), sph(0, 0, .09, .122, .122, .075, P["tan"])]


def b_donut(v):
    icing = {"chocolate": P["choc"], "plain": P["tan"]}.get(v, P["pink"])
    out = [sph(.05 * math.cos(math.radians(a)), .05 * math.sin(math.radians(a)), .022, .05, .05, .044, P["tan"])
           for a in range(0, 360, 45)]
    out += [sph(.05 * math.cos(math.radians(a)), .05 * math.sin(math.radians(a)), .034, .046, .046, .03, icing,
                main=True) for a in range(0, 360, 45)]
    return out


def b_cake(v):
    out = [cyl(0, 0, .06, .3, .3, .12, P["cream"]), cyl(0, 0, .13, .305, .305, .03, P["pink"], main=True),
           cyl(0, 0, .005, .36, .36, .01, P["white"])]
    out += [sph(.1 * math.cos(math.radians(a)), .1 * math.sin(math.radians(a)), .155, .04, .04, .04, P["red"])
            for a in range(0, 360, 72)]
    out += [cyl(0, 0, .19, .016, .016, .07, P["sky"]), cone(0, 0, .24, .022, .022, .035, P["flame"], glow=True)]
    return out


def b_cupcake(v):
    return [cyl(0, 0, .03, .07, .07, .06, P["pink"], main=True), sph(0, 0, .072, .085, .085, .06, P["cream"]),
            sph(0, 0, .1, .055, .055, .04, P["cream"]), sph(0, 0, .126, .024, .024, .024, P["red"])]


def b_ice_cream(v):
    scoop = {"chocolate": P["choc"], "mint": "#9fe0c0", "vanilla": P["cream"]}.get(v, P["pink"])
    return [cone(0, 0, .07, .075, .075, .14, P["tan"], rot=(180, 0, 0)),
            sph(0, 0, .155, .085, .085, .075, scoop, main=True), sph(0, 0, .2, .05, .05, .04, scoop, main=True)]


def b_cookie(v):
    out = [cyl(0, 0, .009, .11, .11, .018, P["tan"], main=True)]
    out += [box(x, y, .02, .014, .014, .008, P["choc"]) for x, y in ((-.025, .02), (.03, .01), (0, -.03), (.02, -.02),
                                                                      (-.03, -.015))]
    return tilt(out, 55)


def b_cheese(v):
    return [box(0, 0, .035, .15, .1, .07, P["yellow"], main=True),
            cyl(-.04, -.051, .04, .025, .025, .004, "#d8a82a", rot=(90, 0, 0)),
            cyl(.03, -.051, .02, .02, .02, .004, "#d8a82a", rot=(90, 0, 0)),
            cyl(.045, -.051, .052, .015, .015, .004, "#d8a82a", rot=(90, 0, 0))]


def b_egg(v):
    return [sph(0, 0, .04, .058, .058, .08, "#f4ecd8", main=True)]


def b_carrot(v):
    return [cone(.02, 0, .025, .05, .05, .2, P["orange"], rot=(0, -90, 0), main=True),
            box(.13, 0, .035, .05, .01, .012, P["green"], rot=(0, -25, 0)),
            box(.13, 0, .025, .05, .01, .012, P["green"], rot=(0, 10, 0)),
            box(.125, 0, .045, .045, .01, .012, P["green_d"], rot=(0, -50, 0))]


def b_bread(v):
    return [box(0, 0, .04, .28, .14, .08, P["tan"], main=True),
            cyl(0, 0, .08, .14, .14, .28, P["tan_d"], rot=(0, 90, 0))]


def b_hot_dog(v):
    return [sph(0, .022, .03, .22, .05, .05, P["tan"]), sph(0, -.022, .03, .22, .05, .05, P["tan"]),
            cyl(0, 0, .05, .04, .04, .24, "#c0503a", rot=(0, 90, 0), main=True),
            box(0, 0, .072, .17, .012, .006, P["yellow"], rot=(0, 0, 8))]


def b_strawberry(v):
    return [cone(0, 0, .045, .075, .075, .09, P["red"], rot=(180, 0, 0), main=True),
            sph(0, 0, .085, .075, .075, .03, P["red"]),
            cone(0, 0, .1, .06, .06, .02, P["green"]), cyl(0, 0, .112, .008, .008, .02, P["green_d"])]


def b_popcorn(v):
    out = [cyl(0, 0, .1, .18, .18, .2, P["white"]), cyl(0, 0, .1, .185, .185, .2, P["red"], main=True)]
    out = [out[0]] + [box(x, -.085 if abs(x) < .01 else -.06, .1, .03, .03, .2, P["white"])
                      for x in (-.06, 0, .06)] + [out[1]]
    out += [sph(.05 * math.cos(a), .05 * math.sin(a), .215 + (k % 2) * .015, .05, .05, .045, P["cream"])
            for k, a in enumerate(i * 1.05 for i in range(6))] + [sph(0, 0, .24, .055, .055, .05, P["cream"])]
    return out


def b_mug(v):
    c = {"blue": P["blue"], "green": P["green"], "yellow": P["yellow"], "white": P["white"]}.get(v, "#e87a5a")
    return [cyl(0, 0, .05, .09, .09, .1, c, main=True), cyl(0, 0, .096, .074, .074, .006, P["choc"]),
            box(.062, 0, .05, .012, .016, .06, c, main=True), box(.052, 0, .078, .022, .016, .012, c, main=True),
            box(.052, 0, .022, .022, .016, .012, c, main=True)]


def b_coffee_cup(v):
    return [cyl(0, 0, .07, .08, .08, .14, P["white"]), cyl(0, 0, .06, .084, .084, .05, P["tan_d"], main=True),
            cyl(0, 0, .145, .088, .088, .014, P["dark"]), cyl(0, 0, .156, .05, .05, .01, P["dark"])]


def b_bottle(v):
    c = {"green": "#5fae6a", "brown": "#8a5a3a", "clear": P["glass"]}.get(v, P["teal"])
    return [cyl(0, 0, .075, .07, .07, .15, c, main=True), sph(0, 0, .15, .07, .07, .05, c, main=True),
            cyl(0, 0, .19, .028, .028, .05, c, main=True), cyl(0, 0, .22, .032, .032, .015, P["red"]),
            cyl(0, 0, .065, .072, .072, .05, P["white"])]


def b_soda_can(v):
    c = {"blue": P["blue"], "green": P["green"], "orange": P["orange"]}.get(v, P["red"])
    return [cyl(0, 0, .06, .066, .066, .11, c, main=True), cyl(0, 0, .118, .06, .06, .008, P["metal"]),
            cyl(0, 0, .004, .06, .06, .008, P["metal"]), cyl(0, 0, .065, .067, .067, .025, P["white"])]


def b_teapot(v):
    c = {"white": P["white"], "pink": P["pink"]}.get(v, "#8fc6e8")
    return [sph(0, 0, .065, .18, .16, .13, c, main=True), cyl(0, 0, .13, .07, .07, .02, c, main=True),
            sph(0, 0, .148, .03, .03, .03, c, main=True),
            cone(-.12, 0, .09, .035, .035, .1, c, rot=(0, -55, 0), main=True),
            box(.1, 0, .1, .02, .02, .07, c, main=True), box(.085, 0, .132, .04, .02, .016, c, main=True),
            box(.085, 0, .068, .04, .02, .016, c, main=True)]


def b_bowl(v):
    food = {"soup": "#e0903a", "salad": P["green"], "empty": "#ffffff"}.get(v, P["cream"])
    return [cyl(0, 0, .008, .09, .09, .016, P["white"], main=True),
            cyl(0, 0, .03, .14, .14, .03, P["white"], main=True), cyl(0, 0, .06, .19, .19, .035, P["white"], main=True),
            cyl(0, 0, .079, .175, .175, .004, food), cyl(0, -.094, .06, .02, .006, .035, P["sky"])]


def b_plate(v):
    return tilt([cyl(0, 0, .007, .24, .24, .014, P["white"], main=True),
                 cyl(0, 0, .016, .17, .17, .004, P["cream"])], 40)


def b_frying_pan(v):
    return [cyl(0, 0, .02, .26, .26, .04, P["dark"], main=True), cyl(0, 0, .041, .22, .22, .004, "#4a4a55"),
            box(.23, 0, .035, .22, .032, .022, P["black"])]


def b_pot(v):
    c = P["metal"] if v != "red" else P["red"]
    return [cyl(0, 0, .1, .26, .26, .2, c, main=True), cyl(0, 0, .2, .28, .28, .02, c, main=True),
            sph(0, 0, .215, .26, .26, .05, P["grey_d"]), sph(0, 0, .24, .04, .04, .03, P["black"]),
            box(.16, 0, .16, .06, .03, .025, P["black"]), box(-.16, 0, .16, .06, .03, .025, P["black"])]


def b_cauldron(v):
    brew = {"purple": P["purple"], "orange": P["orange"]}.get(v, "#7ef08a")
    out = [sph(0, 0, .26, .5, .5, .42, P["black"], main=True), cyl(0, 0, .42, .42, .42, .04, P["dark"]),
           cyl(0, 0, .435, .38, .38, .012, brew, glow=True)]
    out += [cyl(.15 * math.cos(a), .15 * math.sin(a), .04, .05, .05, .08, P["black"]) for a in (0.5, 2.6, 4.7)]
    out += [sph(.07, -.05, .45, .07, .07, .05, brew, glow=True), sph(-.06, .04, .455, .05, .05, .04, brew, glow=True)]
    return out


def b_kettle(v):
    c = {"red": P["red"], "white": P["white"], "metal": P["metal"]}.get(v, P["red"])
    return [cyl(0, 0, .08, .16, .16, .16, c, main=True), sph(0, 0, .16, .16, .16, .08, c, main=True),
            box(0, 0, .25, .12, .022, .022, P["black"]), box(-.05, 0, .215, .02, .02, .07, P["black"]),
            box(.05, 0, .215, .02, .02, .07, P["black"]), cone(-.1, -.02, .12, .035, .035, .1, c, rot=(0, -60, 0),
                                                                main=True)]


def b_toaster(v):
    return [box(0, 0, .09, .26, .16, .18, P["metal"], main=True), box(0, 0, .002, .27, .17, .004, P["dark"]),
            box(-.05, 0, .19, .07, .12, .06, P["tan"]), box(.05, 0, .19, .07, .12, .06, P["tan"]),
            box(-.05, 0, .181, .085, .13, .004, P["dark"]), box(.05, 0, .181, .085, .13, .004, P["dark"]),
            box(.137, 0, .12, .014, .03, .03, P["black"])]


def b_microwave(v):
    return [box(0, 0, .14, .48, .34, .28, P["white"], main=True),
            box(-.06, -.171, .14, .3, .01, .2, P["dark"]), box(-.06, -.172, .14, .25, .01, .15, "#5a7080"),
            box(.17, -.171, .14, .1, .01, .22, P["grey"]),
            cyl(.17, -.18, .19, .03, .03, .015, P["black"], rot=(90, 0, 0)),
            box(.17, -.177, .1, .06, .006, .03, P["screen"], glow=True)]


def b_espresso_machine(v):
    return [box(0, 0, .21, .36, .3, .42, P["metal"], main=True), box(0, 0, .44, .37, .31, .04, P["dark"]),
            box(0, -.17, .33, .22, .05, .08, P["dark"]), cyl(0, -.18, .27, .07, .07, .05, P["black"]),
            box(0, -.17, .03, .26, .06, .02, P["black"]), cyl(0, -.17, .07, .06, .06, .06, P["white"]),
            cyl(-.12, -.151, .36, .04, .04, .01, P["red"], rot=(90, 0, 0)),
            cyl(.12, -.151, .36, .04, .04, .01, P["green"], rot=(90, 0, 0))]


def b_table_lamp(v):
    shade = {"green": "#7fc08a", "pink": P["pink_l"], "blue": "#a8c8f0"}.get(v, P["cream"])
    return [cyl(0, 0, .015, .16, .16, .03, P["dark"]), cyl(0, 0, .16, .025, .025, .28, P["gold"]),
            cyl(0, 0, .34, .26, .26, .18, shade, main=True), sph(0, 0, .26, .07, .07, .06, P["glowy"], glow=True)]


def b_desk_lamp(v):
    c = {"red": P["red"], "black": P["black"]}.get(v, P["blue"])
    return [cyl(0, 0, .012, .14, .14, .025, c, main=True),
            cyl(.06, 0, .16, .025, .025, .3, P["metal"], rot=(0, 23.6, 0)),
            sph(.12, 0, .3, .04, .04, .04, c, main=True),
            cyl(.04, 0, .36, .025, .025, .2, P["metal"], rot=(0, -53, 0)),
            cone(-.08, 0, .37, .15, .15, .13, c, rot=(0, 35, 0), main=True),
            sph(-.11, 0, .33, .055, .055, .055, P["glowy"], glow=True)]


def b_lantern(v):
    return [box(0, 0, .02, .16, .16, .04, P["black"]), box(0, 0, .14, .13, .13, .2, P["glowy"], glow=True),
            box(0, 0, .14, .16, .02, .2, P["black"]), box(0, 0, .14, .02, .16, .2, P["black"]),
            pyr(0, 0, .29, .2, .2, .1, P["black"], rot=(0, 0, 45), main=True),
            box(0, 0, .36, .1, .015, .015, P["black"]), sph(0, 0, .14, .05, .05, .07, P["flame"], glow=True)]


def b_candle(v):
    c = {"red": P["red"], "pink": P["pink"], "white": P["white"]}.get(v, P["cream"])
    return [cyl(0, 0, .008, .1, .1, .016, P["gold"]), cyl(0, 0, .09, .06, .06, .15, c, main=True),
            cyl(0, 0, .17, .006, .006, .015, P["black"]), cone(0, 0, .2, .03, .03, .055, P["flame"], glow=True),
            sph(0, 0, .19, .018, .018, .025, P["glowy"], glow=True)]


def b_alarm_clock(v):
    c = {"blue": P["blue"], "green": P["green"], "yellow": P["yellow"]}.get(v, P["red"])
    return [cyl(0, 0, .09, .15, .15, .06, c, rot=(90, 0, 0), main=True),
            cyl(0, -.031, .09, .12, .12, .006, P["white"], rot=(90, 0, 0)),
            box(0, -.036, .11, .008, .004, .045, P["black"]), box(.015, -.036, .09, .035, .004, .008, P["black"]),
            sph(-.05, 0, .165, .05, .05, .035, P["metal"]), sph(.05, 0, .165, .05, .05, .035, P["metal"]),
            box(0, 0, .175, .02, .02, .02, P["metal"]),
            cyl(-.04, 0, .01, .02, .02, .02, P["dark"]), cyl(.04, 0, .01, .02, .02, .02, P["dark"])]


def b_wall_clock(v):
    c = {"red": P["red"], "black": P["black"], "white": P["white"]}.get(v, P["wood"])
    out = [cyl(0, 0, .2, .4, .4, .05, c, rot=(90, 0, 0), main=True),
           cyl(0, -.026, .2, .34, .34, .006, P["cream"], rot=(90, 0, 0)),
           box(0, -.031, .25, .014, .004, .1, P["black"]), box(.04, -.031, .2, .08, .004, .014, P["black"]),
           cyl(0, -.033, .2, .025, .025, .006, P["red"], rot=(90, 0, 0))]
    out += [box(.14 * math.cos(math.radians(a)), -.03, .2 + .14 * math.sin(math.radians(a)), .02, .004, .02,
                P["dark"]) for a in range(0, 360, 30)]
    return out


def b_book(v):
    c = {"red": P["red"], "green": P["green_d"], "purple": P["purple"], "brown": P["brown"]}.get(v, P["blue_d"])
    return [box(0, 0, .105, .15, .04, .21, c, main=True), box(.004, 0, .105, .145, .032, .2, P["paper"]),
            box(0, -.0205, .15, .09, .003, .025, P["gold"]), box(0, -.0205, .12, .06, .003, .01, P["gold"]),
            box(-.0745, 0, .105, .004, .041, .21, c, main=True)]


def b_book_stack(v):
    out, z = [], 0.0
    for k, (c, w, rz) in enumerate(((P["red"], .24, 0), (P["blue_d"], .22, 8), (P["green_d"], .23, -6),
                                    (P["purple"], .2, 12))):
        h = .04 + (k % 2) * .01
        out += [box(0, 0, z + h / 2, w, .16, h, c, rot=(0, 0, rz)),
                box(.004, -.004, z + h / 2, w - .012, .155, h - .012, P["paper"], rot=(0, 0, rz))]
        z += h
    return out


def b_pillow(v):
    c = {"blue": "#a8c8f0", "yellow": "#f6e08a", "purple": P["lilac"]}.get(v, P["pink_l"])
    return [box(0, 0, .07, .44, .3, .1, c, main=True), sph(0, 0, .07, .5, .34, .14, c, main=True)] + [
        sph(x, y, .07, .1, .1, .09, c, main=True) for x in (-.23, .23) for y in (-.15, .15)] + [
        box(0, -.17, .07, .44, .01, .015, "#ffffff")]


def b_gift_box(v):
    c, rb = {"blue": (P["blue"], P["yellow"]), "green": (P["green"], P["red"]),
             "purple": (P["purple"], P["gold"])}.get(v, (P["red"], P["gold"]))
    return [box(0, 0, .125, .3, .3, .25, c, main=True), box(0, 0, .126, .31, .06, .255, rb),
            box(0, 0, .126, .06, .31, .255, rb), sph(-.045, 0, .27, .09, .04, .05, rb, rot=(0, 25, 0)),
            sph(.045, 0, .27, .09, .04, .05, rb, rot=(0, -25, 0)), sph(0, 0, .265, .035, .035, .035, rb)]


def b_vase_flowers(v):
    out = [cyl(0, 0, .09, .12, .12, .18, P["teal"], main=True), cyl(0, 0, .2, .07, .07, .05, P["teal"], main=True),
           cyl(-.03, 0, .3, .012, .012, .2, P["green_d"], rot=(0, -12, 0)),
           cyl(.03, 0, .31, .012, .012, .22, P["green_d"], rot=(0, 14, 0)),
           cyl(0, 0, .34, .012, .012, .26, P["green_d"])]
    for x, z, c in ((-.055, .4, P["pink"]), (.06, .42, P["yellow"]), (0, .47, P["white"])):
        out += [sph(x, 0, z, .08, .05, .08, c), sph(x, -.02, z, .03, .02, .03, P["orange"])]
    return out


def b_flower(v):
    c = {"red": P["red"], "yellow": P["yellow"], "white": P["white"], "purple": P["purple"]}.get(v, P["pink"])
    out = [cyl(0, 0, .15, .014, .014, .3, P["green_d"]),
           box(-.03, 0, .12, .06, .008, .022, P["green"], rot=(0, 30, 0)),
           box(.03, 0, .18, .06, .008, .022, P["green"], rot=(0, -30, 0))]
    out += ring(6, .042, .32, lambda x, z, a: sph(x, 0, z, .05, .02, .05, c, main=True))
    out += [sph(0, -.012, .32, .04, .03, .04, P["yellow"] if v != "yellow" else P["orange"])]
    return out


def b_trash_can(v):
    c = {"blue": P["blue"], "black": P["black"]}.get(v, "#6e8a6a")
    return [cyl(0, 0, .3, .4, .4, .6, c, main=True), cyl(0, 0, .2, .41, .41, .03, P["grey_d"]),
            cyl(0, 0, .42, .41, .41, .03, P["grey_d"]), sph(0, 0, .62, .44, .44, .1, P["grey_d"]),
            box(0, 0, .68, .14, .04, .03, P["black"])]


def b_cardboard_box(v):
    return [box(0, 0, .15, .4, .3, .3, "#c8975a", main=True), box(0, 0, .301, .06, .305, .004, "#e8d8a8"),
            box(0, -.151, .27, .06, .004, .06, "#e8d8a8"), box(-.12, -.151, .1, .07, .004, .05, "#8a6a3a")]


def b_suitcase(v):
    c = {"blue": P["blue"], "red": P["red"], "black": P["dark"], "green": P["green_d"]}.get(v, P["purple"])
    return [box(0, 0, .33, .45, .2, .58, c, main=True), box(-.12, 0, .33, .04, .21, .58, P["dark"]),
            box(.12, 0, .33, .04, .21, .58, P["dark"]), box(0, 0, .67, .12, .03, .025, P["black"]),
            box(-.05, 0, .645, .02, .03, .04, P["black"]), box(.05, 0, .645, .02, .03, .04, P["black"]),
            cyl(-.17, .06, .025, .05, .05, .03, P["black"], rot=(0, 90, 0)),
            cyl(.17, .06, .025, .05, .05, .03, P["black"], rot=(0, 90, 0))]


def b_backpack(v):
    c = {"blue": P["blue"], "red": P["red"], "pink": P["pink"], "yellow": P["yellow"]}.get(v, P["green"])
    return [box(0, 0, .19, .3, .18, .34, c, main=True), sph(0, 0, .36, .3, .18, .14, c, main=True),
            box(0, -.1, .14, .22, .04, .16, P["dark"]), box(0, -.122, .2, .16, .004, .012, P["gold"]),
            box(0, 0, .44, .1, .03, .03, P["dark"])]


def b_bucket(v):
    c = {"red": P["red"], "yellow": P["yellow"], "metal": P["metal"]}.get(v, P["blue"])
    return [cyl(0, 0, .13, .28, .28, .26, c, main=True), cyl(0, 0, .26, .3, .3, .02, c, main=True),
            box(0, 0, .33, .26, .02, .015, P["dark"]), box(-.13, 0, .295, .015, .02, .07, P["dark"]),
            box(.13, 0, .295, .015, .02, .07, P["dark"])]


def b_washing_machine(v):
    return [box(0, 0, .42, .6, .6, .84, P["white"], main=True), box(0, -.302, .76, .6, .01, .14, P["grey"]),
            cyl(0, -.31, .4, .44, .44, .03, P["metal"], rot=(90, 0, 0)),
            cyl(0, -.32, .4, .34, .34, .02, "#6ab0d8", rot=(90, 0, 0)),
            cyl(.2, -.315, .76, .06, .06, .02, P["dark"], rot=(90, 0, 0)),
            box(-.15, -.31, .76, .14, .006, .05, P["screen"], glow=True)]


def b_fan(v):
    c = {"white": P["white"], "green": P["green"]}.get(v, P["blue"])
    out = [cyl(0, 0, .015, .2, .2, .03, c, main=True), cyl(0, 0, .17, .03, .03, .3, P["metal"]),
           sph(0, .05, .33, .1, .12, .1, c, main=True), cyl(0, -.02, .33, .34, .34, .03, "#dfe6ec", rot=(90, 0, 0)),
           sph(0, -.05, .33, .05, .03, .05, c, main=True)]
    out += [box(.075 * math.cos(math.radians(a)), -.04, .33 + .075 * math.sin(math.radians(a)), .13, .01, .06, c,
                rot=(0, -a, 0), main=True) for a in (90, 210, 330)]
    return out


def b_phone(v):
    c = {"pink": P["pink"], "white": P["white"], "blue": P["blue"]}.get(v, P["dark"])
    return [box(0, 0, .075, .075, .01, .15, c, main=True),
            box(0, -.0055, .076, .066, .002, .132, P["screen"], glow=True),
            box(0, -.0065, .14, .02, .002, .004, P["black"]), cyl(0, -.0065, .012, .012, .012, .002, P["grey"],
                                                                   rot=(90, 0, 0))]


def b_laptop(v):
    c = {"silver": P["metal"], "pink": P["pink_l"], "black": P["dark"]}.get(v, P["grey"])
    return [box(0, 0, .009, .34, .24, .018, c, main=True), box(0, .01, .0185, .3, .12, .002, P["dark"]),
            box(0, -.08, .0185, .09, .05, .002, P["grey_d"]),
            box(0, .148, .124, .34, .012, .22, c, rot=(-15, 0, 0), main=True),
            box(0, .141, .126, .3, .002, .19, P["screen"], rot=(-15, 0, 0), glow=True)]


def b_computer(v):
    return [box(0, .05, .008, .2, .14, .015, P["dark"]), box(0, .06, .07, .04, .03, .12, P["dark"]),
            box(0, .04, .28, .5, .04, .32, P["dark"], main=True),
            box(0, .019, .29, .45, .005, .27, P["screen"], glow=True),
            box(0, -.17, .012, .42, .13, .024, P["grey"]), box(.29, -.16, .012, .06, .1, .024, P["grey"])]


def b_radio(v):
    c = {"blue": P["blue"], "silver": P["metal"], "black": P["dark"]}.get(v, P["orange"])
    return [box(0, 0, .11, .42, .14, .22, c, main=True),
            cyl(-.13, -.071, .1, .13, .13, .02, P["dark"], rot=(90, 0, 0)),
            cyl(.13, -.071, .1, .13, .13, .02, P["dark"], rot=(90, 0, 0)),
            cyl(-.13, -.082, .1, .05, .05, .01, P["grey"], rot=(90, 0, 0)),
            cyl(.13, -.082, .1, .05, .05, .01, P["grey"], rot=(90, 0, 0)),
            box(0, -.072, .15, .1, .01, .05, P["screen"], glow=True), box(0, 0, .25, .32, .03, .025, P["dark"]),
            cyl(.16, 0, .36, .01, .01, .26, P["metal"], rot=(0, 20, 0))]


def b_microphone(v):
    return [cyl(0, 0, .02, .34, .34, .04, P["black"]), cyl(0, 0, .6, .06, .06, 1.16, P["dark"]),
            box(0, -.05, 1.2, .05, .14, .05, P["dark"], rot=(-30, 0, 0)),
            cyl(0, -.12, 1.28, .1, .1, .18, P["black"], rot=(-30, 0, 0), main=True),
            sph(0, -.17, 1.37, .15, .15, .16, P["metal"])]


def b_headphones(v):
    c = {"black": P["dark"], "blue": P["blue"], "white": P["white"]}.get(v, P["pink"])
    return [box(0, 0, .22, .14, .03, .028, P["dark"]), box(-.09, 0, .19, .05, .03, .028, P["dark"], rot=(0, 45, 0)),
            box(.09, 0, .19, .05, .03, .028, P["dark"], rot=(0, -45, 0)),
            box(-.11, 0, .13, .025, .03, .1, P["dark"]), box(.11, 0, .13, .025, .03, .1, P["dark"]),
            cyl(-.1, 0, .07, .09, .09, .05, c, rot=(0, 90, 0), main=True),
            cyl(.1, 0, .07, .09, .09, .05, c, rot=(0, 90, 0), main=True)]


def b_camera(v):
    return [box(0, 0, .05, .16, .08, .1, P["black"], main=True), box(-.03, 0, .108, .05, .06, .02, P["dark"]),
            cyl(0, -.06, .05, .075, .075, .05, P["metal"], rot=(90, 0, 0)),
            cyl(0, -.088, .05, .055, .055, .008, "#2a3a6a", rot=(90, 0, 0)),
            box(.05, -.041, .085, .03, .004, .015, P["white"]), cyl(.055, 0, .105, .02, .02, .012, P["red"])]


def b_controller(v):
    c = {"black": P["dark"], "white": P["white"], "red": P["red"]}.get(v, P["purple"])
    out = [box(0, 0, .015, .16, .06, .03, c, main=True), sph(-.075, .015, .012, .07, .09, .045, c, main=True),
           sph(.075, .015, .012, .07, .09, .045, c, main=True),
           box(-.05, -.005, .033, .036, .012, .006, P["black"]), box(-.05, -.005, .033, .012, .036, .006, P["black"])]
    out += [sph(.05 + dx, -.005 + dy, .034, .014, .014, .01, col)
            for dx, dy, col in ((.016, 0, P["red"]), (-.016, 0, P["blue"]), (0, .016, P["green"]),
                                (0, -.016, P["yellow"]))]
    return tilt(out, 60)


def b_light_bulb(v):
    return [sph(0, 0, .12, .1, .1, .11, P["glowy"], glow=True), cyl(0, 0, .065, .05, .05, .03, "#fff2b0", glow=True),
            cyl(0, 0, .03, .045, .045, .05, P["metal"]), cyl(0, 0, .02, .047, .047, .008, P["grey_d"]),
            cyl(0, 0, .036, .047, .047, .008, P["grey_d"]), cyl(0, 0, .003, .02, .02, .008, P["dark"])]


def b_battery(v):
    return [cyl(0, 0, .065, .06, .06, .13, P["dark"], main=True), cyl(0, 0, .14, .061, .061, .03, P["orange"]),
            cyl(0, 0, .16, .022, .022, .012, P["metal"]), box(0, -.031, .1, .03, .004, .008, P["white"]),
            box(0, -.031, .1, .008, .004, .03, P["white"])]


def b_robot(v):
    c = {"red": "#d07060", "gold": P["gold"], "white": P["white"]}.get(v, "#9fb4c8")
    return [box(0, 0, .35, .3, .22, .3, c, main=True), box(0, 0, .61, .22, .2, .17, c, main=True),
            cyl(-.05, -.101, .63, .05, .05, .01, "#6ff0ff", rot=(90, 0, 0), glow=True),
            cyl(.05, -.101, .63, .05, .05, .01, "#6ff0ff", rot=(90, 0, 0), glow=True),
            box(0, -.101, .575, .1, .006, .02, P["dark"]), cyl(0, 0, .74, .015, .015, .1, P["metal"]),
            sph(0, 0, .8, .04, .04, .04, P["red"], glow=True), box(0, -.111, .37, .12, .006, .08, P["screen"],
                                                                   glow=True),
            box(-.19, 0, .33, .06, .07, .24, P["grey_d"]), box(.19, 0, .33, .06, .07, .24, P["grey_d"]),
            box(-.08, 0, .1, .09, .11, .2, P["grey_d"]), box(.08, 0, .1, .09, .11, .2, P["grey_d"])]


def b_coin(v):
    return [cyl(0, 0, .03, .06, .06, .009, P["gold"], rot=(90, 0, 0), main=True),
            cyl(0, -.005, .03, .045, .045, .004, P["gold_d"], rot=(90, 0, 0)),
            box(0, -.0075, .03, .008, .002, .024, P["yellow"])]


def b_coin_stack(v):
    out = []
    for x, y, n in ((-.035, 0, 6), (.03, .01, 4), (0, .045, 8)):
        out += [cyl(x, y, .004 + k * .0085, .05, .05, .008, P["gold"] if k % 2 else P["gold_d"]) for k in range(n)]
    out += [cyl(.04, -.04, .025, .05, .05, .008, P["gold"], rot=(70, 0, 0))]
    return out


def b_cash(v):
    out = []
    for k, (x, y, rz) in enumerate(((0, 0, 0), (.02, .02, 10), (-.01, -.01, -6))):
        z = .012 + k * .022
        out += [box(x, y, z, .16, .07, .02, "#6fae5a", rot=(0, 0, rz), main=True),
                box(x, y, z, .03, .072, .021, P["cream"], rot=(0, 0, rz))]
    return out


def b_treasure_chest(v):
    return [box(0, 0, .16, .6, .4, .32, P["wood"], main=True),
            cyl(0, 0, .32, .4, .4, .6, P["wood_d"], rot=(0, 90, 0), main=True),
            box(-.2, 0, .16, .05, .41, .33, P["gold"]), box(.2, 0, .16, .05, .41, .33, P["gold"]),
            cyl(-.2, 0, .32, .42, .42, .05, P["gold"], rot=(0, 90, 0)),
            cyl(.2, 0, .32, .42, .42, .05, P["gold"], rot=(0, 90, 0)),
            box(0, -.205, .3, .08, .03, .1, P["gold"]), box(0, -.222, .29, .02, .006, .03, P["black"])]


def b_trophy(v):
    c = {"silver": P["metal"], "bronze": "#c07a3a"}.get(v, P["gold"])
    return [box(0, 0, .03, .16, .16, .06, P["wood_d"]), box(0, -.081, .03, .1, .003, .025, P["gold"]),
            cyl(0, 0, .1, .04, .04, .08, c, main=True), cyl(0, 0, .15, .08, .08, .03, c, main=True),
            cyl(0, 0, .22, .17, .17, .13, c, main=True),
            box(-.11, 0, .23, .03, .025, .08, c, main=True), box(.11, 0, .23, .03, .025, .08, c, main=True),
            cyl(0, 0, .284, .14, .14, .004, P["gold_d"])]


def b_crown(v):
    out = [cyl(0, 0, .04, .2, .2, .08, P["gold"], main=True)]
    out += [cone(.09 * math.cos(math.radians(a)), .09 * math.sin(math.radians(a)), .11, .05, .05, .07, P["gold"],
                 main=True) for a in range(-90, 270, 72)]
    out += [sph(.09 * math.cos(math.radians(a)), .09 * math.sin(math.radians(a)), .15, .025, .025, .025, P["red"])
            for a in range(-90, 270, 72)]
    out += [sph(0, -.1, .04, .035, .02, .035, P["blue"]), sph(-.06, -.08, .04, .025, .02, .025, P["green"]),
            sph(.06, -.08, .04, .025, .02, .025, P["green"])]
    return out


def b_gem(v):
    c = {"red": "#e8506a", "green": "#5fd89a", "purple": "#b07ae8"}.get(v, "#7fd6f2")
    return [cone(0, 0, .07, .2, .2, .14, c, rot=(180, 0, 0), main=True), cyl(0, 0, .15, .2, .2, .02, c, main=True),
            cyl(0, 0, .175, .14, .14, .03, c, main=True), sph(-.03, -.07, .16, .03, .01, .015, P["white"],
                                                               glow=True)]


def b_gold_bar(v):
    out = []
    for x, z in ((-.1, 0), (.1, 0), (0, .065)):
        out += [box(x, 0, z + .03, .19, .09, .06, P["gold"], main=True),
                box(x, 0, z + .061, .16, .07, .004, P["yellow"])]
    return out


def b_piggy_bank(v):
    c = {"blue": "#8fb8e8", "gold": P["gold"]}.get(v, P["pink"])
    out = [sph(0, 0, .14, .3, .22, .22, c, main=True), cyl(0, -.13, .15, .08, .08, .04, c, rot=(90, 0, 0), main=True),
           cyl(-.015, -.151, .15, .015, .015, .004, P["dark"], rot=(90, 0, 0)),
           cyl(.015, -.151, .15, .015, .015, .004, P["dark"], rot=(90, 0, 0)),
           sph(-.05, -.09, .2, .025, .025, .025, P["black"]), sph(.05, -.09, .2, .025, .025, .025, P["black"]),
           cone(-.06, -.04, .26, .05, .03, .06, c, main=True), cone(.06, -.04, .26, .05, .03, .06, c, main=True),
           box(0, .02, .252, .08, .012, .006, P["dark"])]
    out += [cyl(x, y, .03, .05, .05, .06, c, main=True) for x in (-.08, .08) for y in (-.05, .06)]
    return out


def b_key(v):
    return [cyl(0, 0, .2, .08, .08, .014, P["gold"], rot=(90, 0, 0), main=True),
            cyl(0, -.004, .2, .035, .035, .008, P["dark"], rot=(90, 0, 0)),
            box(0, 0, .1, .018, .014, .15, P["gold"], main=True), box(.022, 0, .04, .028, .014, .016, P["gold"]),
            box(.018, 0, .075, .02, .014, .014, P["gold"])]


def b_beach_ball(v):
    return [sph(0, 0, .15, .3, .3, .3, P["white"]),
            cyl(0, 0, .15, .306, .306, .07, P["red"], rot=(0, 90, 0)),
            cyl(0, 0, .15, .306, .306, .07, P["yellow"], rot=(0, 90, 60)),
            cyl(0, 0, .15, .306, .306, .07, P["blue"], rot=(0, 90, -60)),
            sph(0, 0, .298, .06, .06, .012, P["white"])]


def b_soccer_ball(v):
    out = [sph(0, 0, .11, .22, .22, .22, P["white"], main=True)]
    for dx, dy, dz in ((0, -1, 0), (0, 0, 1), (.87, -.3, .35), (-.87, -.3, .35), (.6, -.5, -.6), (-.6, -.5, -.6)):
        out.append(sph(dx * .105, dy * .105, .11 + dz * .105, .06, .06, .06, P["black"]))
    return out


def b_basketball(v):
    return [sph(0, 0, .12, .24, .24, .24, P["orange"], main=True),
            cyl(0, 0, .12, .244, .244, .012, P["black"], rot=(0, 90, 0)),
            cyl(0, 0, .12, .244, .244, .012, P["black"]),
            cyl(0, 0, .12, .244, .244, .012, P["black"], rot=(90, 0, 0))]


def b_teddy_bear(v):
    c = {"white": P["cream"], "pink": P["pink_l"], "blue": "#a8c8f0"}.get(v, "#a8784e")
    return [sph(0, 0, .16, .26, .22, .28, c, main=True), sph(0, -.01, .38, .24, .2, .22, c, main=True),
            sph(-.09, 0, .48, .08, .05, .08, c, main=True), sph(.09, 0, .48, .08, .05, .08, c, main=True),
            sph(0, -.1, .35, .1, .07, .07, P["cream"]), sph(0, -.135, .37, .035, .025, .025, P["black"]),
            sph(-.05, -.1, .41, .03, .02, .03, P["black"]), sph(.05, -.1, .41, .03, .02, .03, P["black"]),
            sph(-.15, -.02, .2, .08, .08, .16, c, rot=(0, 25, 0), main=True),
            sph(.15, -.02, .2, .08, .08, .16, c, rot=(0, -25, 0), main=True),
            sph(-.08, -.1, .05, .1, .16, .1, c, main=True), sph(.08, -.1, .05, .1, .16, .1, c, main=True),
            sph(0, -.11, .14, .1, .02, .1, P["red"])]


def b_rubber_duck(v):
    return [sph(0, .02, .08, .26, .3, .16, P["yellow"], main=True), sph(0, -.08, .2, .16, .15, .15, P["yellow"],
                                                                         main=True),
            box(0, -.17, .19, .08, .07, .03, P["orange"]), sph(-.045, -.14, .23, .03, .02, .03, P["black"]),
            sph(.045, -.14, .23, .03, .02, .03, P["black"]), cone(0, .17, .14, .06, .05, .08, P["yellow"],
                                                                     rot=(-40, 0, 0), main=True),
            sph(-.12, .03, .1, .04, .14, .08, P["yellow"], main=True),
            sph(.12, .03, .1, .04, .14, .08, P["yellow"], main=True)]


def b_balloon(v):
    c = {"blue": P["blue"], "yellow": P["yellow"], "pink": P["pink"], "green": P["green"]}.get(v, P["red"])
    return [sph(0, 0, .55, .3, .3, .36, c, main=True), cone(0, 0, .36, .04, .04, .04, c, rot=(180, 0, 0), main=True),
            cyl(0, 0, .17, .006, .006, .34, P["white"])]


def b_kite(v):
    c = {"blue": P["blue"], "green": P["green"], "yellow": P["yellow"]}.get(v, P["red"])
    return [pyr(0, 0, 1.0, .6, .8, .03, c, rot=(90, 0, 0), main=True),
            box(0, -.02, 1.0, .03, .01, .78, P["wood_d"]), box(0, -.02, 1.06, .56, .01, .03, P["wood_d"]),
            cyl(.03, 0, .42, .015, .015, .42, P["white"], rot=(0, 10, 0)),
            box(.06, 0, .48, .12, .02, .07, P["yellow"], rot=(0, 30, 0)),
            box(.01, 0, .3, .12, .02, .07, P["blue"], rot=(0, -30, 0))]


def b_dice(v):
    out = [box(0, 0, .05, .1, .1, .1, P["white"], main=True)]
    out += [sph(x, -.051, .05 + z, .018, .006, .018, P["red"])
            for x, z in ((-.025, .025), (.025, .025), (0, 0), (-.025, -.025), (.025, -.025))]
    out += [sph(x, y, .101, .018, .018, .006, P["black"]) for x, y in ((-.025, .025), (.025, -.025))]
    return out


def b_rocket(v):
    c = {"red": P["red"], "blue": P["blue"]}.get(v, P["white"])
    out = [cyl(0, 0, .7, .3, .3, .9, c, main=True), cone(0, 0, 1.32, .3, .3, .35, P["red"]),
           cyl(0, -.15, .9, .14, .14, .02, P["metal"], rot=(90, 0, 0)),
           cyl(0, -.158, .9, .1, .1, .02, P["sky"], rot=(90, 0, 0), glow=True),
           cyl(0, 0, .2, .18, .18, .1, P["dark"]), cone(0, 0, .08, .14, .14, .16, P["flame"], rot=(180, 0, 0),
                                                         glow=True)]
    out += [box(.2 * math.cos(math.radians(a)), .2 * math.sin(math.radians(a)), .35, .14, .04, .3, P["red"],
                rot=(0, 0, a)) for a in (-90 + 120, -90 + 240, 90)]
    return out


def b_guitar(v):
    c = {"red": P["red"], "black": P["dark"], "blue": P["blue"]}.get(v, P["wood"])
    return [sph(0, 0, .2, .38, .1, .32, c, main=True), sph(0, 0, .44, .3, .1, .24, c, main=True),
            cyl(0, -.051, .34, .09, .09, .006, P["choc"], rot=(90, 0, 0)), box(0, -.052, .14, .1, .006, .025,
                                                                                  P["choc"]),
            box(0, 0, .74, .06, .04, .44, P["wood_d"]), box(0, 0, 1.0, .08, .04, .12, P["choc"]),
            box(0, -.021, .62, .03, .004, .72, P["cream"])]


def b_drum(v):
    c = {"blue": P["blue"], "green": P["green"]}.get(v, P["red"])
    return [cyl(0, 0, .15, .4, .4, .3, c, main=True), cyl(0, 0, .305, .41, .41, .015, P["cream"]),
            cyl(0, 0, .29, .415, .415, .02, P["gold"]), cyl(0, 0, .01, .415, .415, .02, P["gold"]),
            cyl(-.05, 0, .33, .02, .02, .36, P["wood"], rot=(0, 70, 25)),
            cyl(.05, 0, .33, .02, .02, .36, P["wood"], rot=(0, -70, -25))]


def b_hammer(v):
    return [box(0, 0, .15, .035, .035, .3, P["wood"]), box(0, 0, .31, .16, .045, .055, P["metal"], main=True),
            box(-.09, 0, .3, .04, .04, .035, P["metal"], rot=(0, 25, 0))]


def b_wrench(v):
    return [box(0, 0, .12, .03, .012, .18, P["metal"], main=True),
            cyl(0, 0, .23, .075, .075, .012, P["metal"], rot=(90, 0, 0), main=True),
            box(0, -.001, .25, .03, .016, .04, P["dark"]),
            cyl(0, 0, .03, .06, .06, .012, P["metal"], rot=(90, 0, 0), main=True),
            cyl(0, -.004, .03, .028, .028, .008, P["dark"], rot=(90, 0, 0))]


def b_magnet(v):
    return [cyl(0, 0, .085, .17, .17, .05, P["red"], rot=(90, 0, 0), main=True),
            box(-.06, 0, .17, .05, .05, .17, P["red"], main=True), box(.06, 0, .17, .05, .05, .17, P["red"],
                                                                       main=True),
            box(-.06, 0, .27, .05, .05, .04, P["metal"]), box(.06, 0, .27, .05, .05, .04, P["metal"])]


LENSES = ("plain", "germs", "cells", "atoms", "bugs", "crystals")     # what the magnifier's lens shows


def b_magnifying_glass(v):
    out = [cyl(0, 0, .25, .17, .17, .025, P["black"], rot=(90, 0, 0)),
           cyl(0, -.002, .25, .13, .13, .028, "#cfeeff", rot=(90, 0, 0), glow=True),
           cyl(.07, 0, .1, .03, .03, .17, P["wood_d"], rot=(0, -35, 0), main=True)]
    if v in LENSES[1:]:          # the lens full of germs / cells / atoms... (stock_art lens_<v>), round and bright
        out.append(dict(pic(0, -.018, .25, .15, .15, f"lens_{v}"), round=True, glow=True))
    return out


def b_ladder(v):
    c = {"metal": P["metal"], "wood": P["wood"]}.get(v, "#d9a24a")
    out = [box(-.24, 0, 1.0, .09, .08, 2.0, c, main=True), box(.24, 0, 1.0, .09, .08, 2.0, c, main=True)]
    out += [box(0, 0, z, .44, .06, .06, c, main=True) for z in (.3, .7, 1.1, 1.5, 1.9)]
    return out


def b_toolbox(v):
    c = {"blue": P["blue"], "yellow": P["yellow"], "green": P["green_d"]}.get(v, P["red"])
    return [box(0, 0, .09, .45, .22, .18, c, main=True), box(0, 0, .2, .46, .23, .045, P["red_d"]),
            box(0, 0, .27, .2, .03, .025, P["metal"]), box(-.09, 0, .245, .025, .03, .05, P["metal"]),
            box(.09, 0, .245, .025, .03, .05, P["metal"]), box(0, -.117, .17, .06, .01, .04, P["metal"])]


def b_traffic_cone(v):
    return [box(0, 0, .015, .36, .36, .03, P["orange"]), cone(0, 0, .38, .28, .28, .7, P["orange"], main=True),
            cyl(0, 0, .3, .18, .18, .06, P["white"]), cyl(0, 0, .5, .1, .1, .05, P["white"])]


def b_flashlight(v):
    c = {"red": P["red"], "blue": P["blue"]}.get(v, P["yellow"])
    return [cyl(.02, 0, .025, .045, .045, .18, c, rot=(0, 90, 0), main=True),
            cyl(-.09, 0, .033, .066, .066, .05, P["dark"], rot=(0, 90, 0)),
            cyl(-.117, 0, .033, .056, .056, .006, P["glowy"], rot=(0, 90, 0), glow=True),
            box(.03, 0, .05, .02, .015, .012, P["black"])]


def b_sun(v):
    out = [sph(0, 0, .8, .8, .8, .8, P["yellow"], glow=True, main=True)]
    out += ring(8, .58, .8, lambda x, z, a: cone(x, 0, z, .2, .12, .28, P["orange"], rot=(0, 90 - a, 0), glow=True))
    return out


def b_moon(v):
    out = [sph(0, 0, .5, 1.0, 1.0, 1.0, "#f2eec0", glow=True, main=True)]
    out += [sph(x, -.43, .5 + z, s, .08, s, "#d8d2a0", glow=True)
            for x, z, s in ((-.18, .15, .2), (.2, -.12, .26), (.05, .28, .12), (-.1, -.25, .14))]
    return out


def b_planet(v):
    c = {"blue": "#5a8ad8", "purple": P["purple"], "green": "#6ac08a"}.get(v, "#e8a35a")
    return [sph(0, 0, .6, .9, .9, .9, c, main=True), cyl(0, 0, .6, .91, .91, .1, "#c88a4a", rot=(18, 0, -14)),
            cyl(0, 0, .6, 1.6, 1.6, .02, "#f2d49a", rot=(18, 0, -14))]


def b_earth(v):
    out = [sph(0, 0, .5, 1.0, 1.0, 1.0, "#3f7fd0", main=True)]
    out += [rock(x, -.4, .5 + z, w, .2, h, P["green"]) for x, z, w, h in ((-.18, .18, .32, .3), (.2, -.05, .26, .38),
                                                                           (-.05, -.28, .2, .16))]
    out += [sph(0, 0, .98, .3, .3, .06, P["white"]), sph(.3, -.3, .75, .18, .12, .06, P["white"])]
    return out


def b_globe(v):
    return [box(0, 0, .015, .2, .2, .03, P["wood_d"]), cyl(0, 0, .08, .03, .03, .12, P["gold"])] + \
        [dict(p, pos=[p["pos"][0] * .35, p["pos"][1] * .35, .3 + (p["pos"][2] - .5) * .35],
              size=[s * .35 for s in p["size"]]) for p in b_earth(v)] + \
        [cyl(0, 0, .3, .4, .4, .02, P["gold"], rot=(0, 90, 20))]


def b_star(v):
    c = {"silver": P["metal"], "pink": P["pink"]}.get(v, P["yellow"])
    out = [cyl(0, 0, .5, .38, .38, .12, c, rot=(90, 0, 0), glow=True, main=True)]
    out += ring(5, .26, .5, lambda x, z, a: cone(x, 0, z, .22, .1, .3, c, rot=(0, 90 - a, 0), glow=True, main=True))
    return out


def b_lightning(v):
    y = P["yellow"]
    return [box(.06, 0, .78, .14, .05, .42, y, rot=(0, 22, 0), glow=True, main=True),
            box(0, 0, .55, .34, .05, .1, y, rot=(0, -12, 0), glow=True, main=True),
            box(-.04, 0, .34, .12, .05, .36, y, rot=(0, 22, 0), glow=True, main=True),
            cone(-.1, 0, .1, .14, .05, .22, y, rot=(0, 160, 0), glow=True, main=True)]


def b_snowflake(v):
    c = "#dff2ff"
    out = [box(0, 0, .5, .06, .03, .9, c, rot=(0, a, 0), glow=True, main=True) for a in (0, 60, 120)]
    out += ring(6, .45, .5, lambda x, z, a: sph(x, 0, z, .08, .03, .08, c, glow=True))
    out += ring(6, .27, .5, lambda x, z, a: box(x, 0, z, .18, .025, .04, c, rot=(0, -a + 90, 0), glow=True))
    out += [cyl(0, 0, .5, .16, .16, .04, c, rot=(90, 0, 0), glow=True)]
    return out


def b_heart(v):
    c = {"pink": P["pink"], "purple": P["purple"]}.get(v, P["red"])
    return [sph(-.12, 0, .36, .32, .28, .3, c, main=True), sph(.12, 0, .36, .32, .28, .3, c, main=True),
            cone(0, 0, .17, .55, .28, .36, c, rot=(180, 0, 0), main=True)]


def b_brain(v):
    c = "#f0a0b0"
    return [rock(-.08, 0, .2, .2, .36, .26, c, main=True), rock(.08, 0, .2, .2, .36, .26, c, main=True),
            rock(-.08, -.05, .3, .14, .18, .1, c, main=True), rock(.09, .07, .3, .14, .18, .1, c, main=True),
            rock(-.07, .1, .24, .12, .14, .12, c, main=True), rock(.07, -.11, .24, .12, .14, .12, c, main=True),
            box(0, 0, .22, .012, .36, .22, "#c07080"), cyl(0, .08, .06, .06, .06, .12, "#e090a0", rot=(20, 0, 0))]


def b_tooth(v):
    return [sph(0, 0, .2, .2, .15, .16, P["white"], main=True), sph(-.05, 0, .25, .08, .1, .07, P["white"]),
            sph(.05, 0, .25, .08, .1, .07, P["white"]),
            cone(-.045, 0, .07, .07, .08, .14, P["white"], rot=(180, 0, 8)),
            cone(.045, 0, .07, .07, .08, .14, P["white"], rot=(180, 0, -8))]


def b_bone(v):
    out = [cyl(0, 0, .05, .05, .05, .3, P["cream"], rot=(0, 90, 0), main=True)]
    out += [sph(x, 0, z, .07, .06, .07, P["cream"], main=True) for x in (-.16, .16) for z in (.025, .075)]
    return out


def b_skull(v):
    return [sph(0, 0, .14, .2, .2, .18, P["cream"], main=True), box(0, -.02, .05, .13, .14, .07, P["cream"]),
            sph(-.045, -.09, .14, .055, .03, .055, P["black"]), sph(.045, -.09, .14, .055, .03, .055, P["black"]),
            pyr(0, -.09, .085, .03, .02, .03, P["black"]),
            box(0, -.091, .035, .08, .006, .012, P["dark"])]


def b_mailbox(v):
    c = {"red": P["red"], "blue": P["blue"], "green": P["green_d"]}.get(v, "#5a6a8a")
    return [box(0, 0, .5, .08, .08, 1.0, P["wood"]), box(0, 0, 1.08, .24, .46, .16, c, main=True),
            cyl(0, 0, 1.16, .24, .24, .46, c, rot=(90, 0, 0), main=True),
            cyl(0, -.232, 1.1, .2, .2, .006, P["grey_d"], rot=(90, 0, 0)),
            box(.13, .06, 1.22, .015, .04, .2, P["red"]), box(.13, .1, 1.3, .015, .1, .06, P["red"])]


def b_fire_hydrant(v):
    c = {"yellow": P["yellow"], "blue": P["blue"]}.get(v, P["red"])
    return [cyl(0, 0, .03, .3, .3, .06, c, main=True), cyl(0, 0, .28, .22, .22, .46, c, main=True),
            sph(0, 0, .52, .22, .22, .14, c, main=True), cyl(0, 0, .6, .06, .06, .06, P["metal"]),
            cyl(0, 0, .34, .08, .08, .38, c, rot=(0, 90, 0), main=True),
            cyl(-.19, 0, .34, .09, .09, .02, P["metal"], rot=(0, 90, 0)),
            cyl(.19, 0, .34, .09, .09, .02, P["metal"], rot=(0, 90, 0)),
            cyl(0, -.13, .3, .11, .11, .08, P["metal"], rot=(90, 0, 0))]


def b_traffic_light(v):
    out = [cyl(0, 0, .04, .4, .4, .08, P["grey_d"]), cyl(0, 0, 1.1, .16, .16, 2.2, P["dark"]),
           box(0, 0, 2.55, .44, .3, 1.0, "#2a2a30", main=True)]
    for z, c, lit in ((2.86, P["red"], True), (2.55, P["yellow"], False), (2.24, P["green"], False)):
        out += [cyl(0, -.16, z, .26, .26, .04, c if lit else "#4a4a40", rot=(90, 0, 0), glow=lit),
                box(0, -.21, z + .13, .32, .12, .03, P["black"])]
    return out


def b_tent(v):
    c = {"blue": P["blue"], "green": P["green"], "red": P["red"]}.get(v, P["orange"])
    return [pyr(0, 0, .75, 2.0, 2.0, 1.5, c, rot=(0, 0, 45), main=True),
            box(0, -.53, .42, .5, .01, .86, P["dark"], rot=(-25, 0, 0)),   # the door, leaning back on the front
            box(0, -.55, .42, .04, .01, .86, c, rot=(-25, 0, 0)),          # face, split by a zip
            cyl(0, 0, 1.55, .03, .03, .2, P["wood_d"])]


def b_flag(v):
    c = {"blue": P["blue"], "green": P["green"], "yellow": P["yellow"], "white": P["white"]}.get(v, P["red"])
    return [cyl(0, 0, .03, .3, .3, .06, P["grey_d"]), cyl(0, 0, .9, .07, .07, 1.8, P["metal"]),
            sph(0, 0, 1.83, .12, .12, .12, P["gold"]),
            box(.25, 0, 1.5, .46, .04, .56, c, rot=(0, 0, 6), main=True),
            box(.68, -.02, 1.47, .42, .04, .56, c, rot=(0, 0, -6), main=True)]


def b_hat(v):
    c = {"red": P["red"], "blue": P["navy"], "purple": P["purple"], "brown": P["brown"]}.get(v, P["black"])
    return [cyl(0, 0, .01, .32, .32, .02, c, main=True), cyl(0, 0, .11, .2, .2, .18, c, main=True),
            cyl(0, 0, .04, .205, .205, .035, P["red"] if v != "red" else P["black"])]


def b_glasses(v):
    c = {"red": P["red"], "pink": P["pink"]}.get(v, P["black"])
    lens = "#2a3a5a" if v != "clear" else P["glass"]
    return [cyl(-.035, 0, .03, .055, .055, .01, c, rot=(90, 0, 0), main=True),
            cyl(.035, 0, .03, .055, .055, .01, c, rot=(90, 0, 0), main=True),
            cyl(-.035, -.003, .03, .045, .045, .008, lens, rot=(90, 0, 0)),
            cyl(.035, -.003, .03, .045, .045, .008, lens, rot=(90, 0, 0)),
            box(0, 0, .035, .02, .008, .008, c), box(-.066, .05, .035, .006, .1, .008, c),
            box(.066, .05, .035, .006, .1, .008, c)]


def b_envelope(v):
    return [box(0, 0, .07, .22, .01, .14, P["paper"], main=True),
            box(-.055, -.006, .1, .13, .003, .008, "#c8bca0", rot=(0, -32, 0)),
            box(.055, -.006, .1, .13, .003, .008, "#c8bca0", rot=(0, 32, 0)),
            sph(0, -.008, .065, .035, .01, .035, P["red"])]


def b_pencil(v):
    c = {"red": P["red"], "blue": P["blue"]}.get(v, P["yellow"])
    return [cyl(0, 0, .03, .022, .022, .05, P["pink"]), cyl(0, 0, .065, .023, .023, .02, P["metal"]),
            cyl(0, 0, .14, .022, .022, .13, c, main=True), cone(0, 0, .225, .022, .022, .04, P["tan"]),
            cone(0, 0, .243, .008, .008, .012, P["dark"])]


def b_flask(v):
    c = {"purple": "#b07ae8", "blue": "#6fb8ff", "red": "#ff6a7a", "pink": "#ff8fd0"}.get(v, "#7ef08a")
    return [cone(0, 0, .09, .17, .17, .22, c, glow=True, main=True), cyl(0, 0, .2, .05, .05, .09, P["glass"]),
            cyl(0, 0, .25, .045, .045, .03, P["wood"]), sph(.03, -.04, .06, .03, .02, .03, P["white"], glow=True)]


def b_microscope(v):
    return [box(0, 0, .02, .22, .18, .04, P["dark"]), box(0, .06, .15, .05, .05, .24, P["dark"]),
            box(0, -.01, .13, .14, .1, .015, P["grey"]),
            cyl(0, 0, .28, .06, .06, .24, P["white"], rot=(-20, 0, 0), main=True),
            cyl(0, .055, .41, .04, .04, .06, P["black"], rot=(-20, 0, 0)),
            cyl(0, -.04, .17, .035, .035, .06, P["metal"], rot=(-20, 0, 0))]


def b_sword(v):
    return [box(0, 0, .5, .05, .012, .6, P["metal"], main=True),
            pyr(0, 0, .84, .05, .012, .08, P["metal"]), box(0, 0, .19, .2, .035, .035, P["gold"]),
            cyl(0, 0, .11, .03, .03, .13, P["brown"]), sph(0, 0, .035, .045, .045, .045, P["gold"])]


def b_shield(v):
    c = {"blue": P["blue"], "green": P["green_d"]}.get(v, P["red"])
    return [cyl(0, .01, .28, .56, .56, .04, P["metal"], rot=(90, 0, 0)),
            cyl(0, 0, .28, .5, .5, .06, c, rot=(90, 0, 0), main=True),
            box(0, -.031, .28, .06, .006, .46, P["gold"]), box(0, -.031, .28, .46, .006, .06, P["gold"]),
            sph(0, -.04, .28, .1, .06, .1, P["metal"])]


def b_wand(v):
    return [cyl(0, 0, .14, .018, .018, .28, P["black"]), cyl(0, 0, .02, .02, .02, .04, P["white"])] + \
        [dict(p, pos=[p["pos"][0] * .12, p["pos"][1] * .12, .3 + (p["pos"][2] - .5) * .12],
              size=[s * .12 for s in p["size"]]) for p in b_star(v)]


def b_hourglass(v):
    return [cyl(0, 0, .01, .16, .16, .02, P["wood_d"]), cyl(0, 0, .29, .16, .16, .02, P["wood_d"]),
            cone(0, 0, .21, .12, .12, .14, P["glass"], rot=(180, 0, 0)), cone(0, 0, .09, .12, .12, .14, P["glass"]),
            cone(0, 0, .055, .1, .1, .07, P["yellow"], main=True),
            cone(0, 0, .2, .07, .07, .05, P["yellow"], rot=(180, 0, 0), main=True)] + \
        [cyl(.065 * math.cos(a), .065 * math.sin(a), .15, .018, .018, .27, P["wood_d"]) for a in (1.57, 3.67, 5.76)]


def b_bomb(v):
    return [sph(0, 0, .14, .28, .28, .28, P["black"], main=True), cyl(0, 0, .29, .07, .07, .04, P["grey_d"]),
            cyl(.03, 0, .34, .015, .015, .08, P["tan"], rot=(0, 25, 0)), sph(.05, 0, .385, .04, .04, .04, P["flame"],
                                                                            glow=True),
            sph(-.06, -.12, .2, .05, .02, .05, P["grey"], glow=True)]


def b_pill(v):
    c = {"blue": P["blue"], "green": P["green"]}.get(v, P["red"])
    return tilt([cyl(-.02, 0, .02, .04, .04, .04, c, rot=(0, 90, 0), main=True),
                 sph(-.04, 0, .02, .04, .04, .04, c, main=True),
                 cyl(.02, 0, .02, .04, .04, .04, P["white"], rot=(0, 90, 0)),
                 sph(.04, 0, .02, .04, .04, .04, P["white"])], 0)


def b_germ(v):
    c = {"purple": P["purple"], "red": "#e06070", "blue": "#5aa0e0"}.get(v, "#7ed05a")
    out = [rock(0, 0, .35, .4, .4, .4, c, main=True)]
    for dx, dy, dz in ((1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1), (.7, -.7, 0), (-.7, -.7, 0), (0, -.7, .7),
                       (0, -.7, -.7)):
        out += [cyl(dx * .24, dy * .24, .35 + dz * .24, .025, .025, .12, c, main=True,
                    rot=(math.degrees(math.atan2(-dy, dz)) if dx == 0 else 0,
                         math.degrees(math.atan2(dx, dz)) if dy == 0 else (45 if dx > 0 else -45), 0)),
                sph(dx * .31, dy * .31, .35 + dz * .31, .05, .05, .05, P["yellow"])]
    out += [sph(-.07, -.17, .4, .07, .03, .08, P["white"]), sph(.07, -.17, .4, .07, .03, .08, P["white"]),
            sph(-.07, -.19, .39, .035, .02, .04, P["black"]), sph(.07, -.19, .39, .035, .02, .04, P["black"])]
    return out


def b_pumpkin(v):
    return [sph(0, 0, .15, .42, .38, .3, P["orange"], main=True), sph(0, 0, .15, .3, .42, .31, P["orange"],
                                                                       main=True),
            sph(0, 0, .15, .36, .36, .32, "#e08030"), cyl(0, 0, .32, .04, .04, .07, P["green_d"], rot=(0, 12, 0))]


def b_painting(v):
    """A framed picture: the frame from shapes, the picture a texture made by stock_art.py (a design per variant)."""
    frame = P["gold"] if v in ("sunset_sea", "night_town", "flowers", "cat_portrait") else P["wood_d"]
    # Blender builds every part at least 2 cm thick, so the mat is 2.4 cm deep and the picture sits just in front
    return [box(0, 0, .3, .5, .04, .6, frame, main=True), box(0, -.012, .3, .44, .024, .54, P["cream"]),
            pic(0, -.03, .3, .4, .5, f"painting_{v or 'hills'}")]


# --------------------------------------------------------------------------- the catalogue
def _e(name, words, height, build, category, place="near", on="floor", variants=(), not_words=()):
    return {"name": name, "words": [w.split() for w in words], "height": height, "build": build,
            "category": category, "place": place, "on": on, "variants": list(variants), "not": set(not_words)}


PAINTINGS = ("hills", "sunset_sea", "night_town", "flowers", "cat_portrait", "abstract", "mountain", "fish_bowl")

STOCK = {
    # food and drink
    "apple": _e("Apple", ["apple"], .09, b_apple, "Food", "scatter", "table", ("red", "green", "yellow"),
                ("pie", "tree", "juice", "watch", "laptop", "phone", "computer")),
    "banana": _e("Banana", ["banana"], .07, b_banana, "Food", "scatter", "table", (), ("boat", "split", "peel")),
    "pizza": _e("Pizza", ["pizza", "whole pizza"], .03, b_pizza, "Food", "scatter", "table", (),
                ("oven", "box", "slice", "cutter", "shop", "place", "delivery")),
    "pizza_slice": _e("Pizza slice", ["pizza slice", "slice of pizza", "slice"], .03, b_pizza_slice, "Food", "scatter",
                      "table", (), ("cake", "bread", "lemon", "watermelon", "apple")),
    "burger": _e("Burger", ["burger", "hamburger", "cheeseburger"], .13, b_burger, "Food", "scatter", "table", (),
                 ("shop", "stand", "joint", "van", "truck", "king")),
    "donut": _e("Donut", ["donut", "doughnut"], .045, b_donut, "Food", "scatter", "table", ("pink", "chocolate", "plain"),
                ("shop", "box")),
    "cake": _e("Cake", ["cake", "birthday cake"], .26, b_cake, "Food", "near", "table", (),
               ("cup", "pan", "slice", "fish")),
    "cupcake": _e("Cupcake", ["cupcake"], .14, b_cupcake, "Food", "scatter", "table"),
    "ice_cream": _e("Ice cream", ["ice cream", "ice cream cone", "gelato", "icecream"], .22, b_ice_cream, "Food",
                    "scatter", "table", ("strawberry", "chocolate", "mint", "vanilla"),
                    ("truck", "van", "shop", "parlor", "parlour", "machine", "stand", "cart")),
    "cookie": _e("Cookie", ["cookie", "biscuit", "cracker"], .1, b_cookie, "Food", "scatter", "table", (),
                 ("jar", "monster", "cutter")),
    "cheese": _e("Cheese", ["cheese", "cheese block", "cheese wedge"], .07, b_cheese, "Food", "scatter", "table", (),
                 ("grater", "board", "burger", "cake", "pizza")),
    "egg": _e("Egg", ["egg"], .08, b_egg, "Food", "scatter", "table", (),
              ("easter", "dragon", "dinosaur", "carton", "timer", "cup", "nest", "fried", "golden")),
    "carrot": _e("Carrot", ["carrot"], .05, b_carrot, "Food", "scatter", "table", (), ("cake", "stick")),
    "bread": _e("Bread", ["bread", "loaf", "loaf of bread"], .16, b_bread, "Food", "scatter", "table", (),
                ("crumb", "bowl", "box", "maker", "basket")),
    "hot_dog": _e("Hot dog", ["hot dog", "hotdog"], .08, b_hot_dog, "Food", "scatter", "table", (),
                  ("stand", "cart", "van", "truck")),
    "strawberry": _e("Strawberry", ["strawberry"], .12, b_strawberry, "Food", "scatter", "table", (),
                     ("milkshake", "cake", "field", "jam")),
    "popcorn": _e("Popcorn", ["popcorn", "popcorn bucket", "bucket of popcorn"], .26, b_popcorn, "Food", "scatter",
                  "table", (), ("machine", "maker", "kernel")),
    "mug": _e("Mug", ["mug", "cup", "coffee mug", "coffee"], .1,
              b_mug, "Kitchen", "scatter", "table", ("coral", "blue", "green", "yellow", "white"),
              ("world", "cake", "cup_holder", "holder", "machine", "maker", "bean", "shop", "table", "plant", "pot",
               "trophy", "suction", "measuring", "paper", "plastic", "takeaway", "bag", "leaf", "kettle")),
    "coffee_cup": _e("Takeaway coffee", ["takeaway coffee", "coffee to go", "paper cup", "latte", "takeout coffee",
                                        "iced coffee", "to go cup", "plastic cup"], .17, b_coffee_cup, "Kitchen",
                     "scatter", "table", (), ("machine", "shop")),
    "bottle": _e("Bottle", ["bottle"], .23, b_bottle, "Kitchen",
                 "scatter", "table", ("teal", "green", "brown", "clear"),
                 ("wine", "beer", "champagne", "whiskey", "potion", "message", "cap", "opener", "baby", "hot")),
    "soda_can": _e("Soda can", ["soda can", "soda", "cola", "pop can", "soft drink", "fizzy drink"], .12, b_soda_can,
                   "Kitchen", "scatter", "table", ("red", "blue", "green", "orange"), ("machine", "fountain")),
    "teapot": _e("Teapot", ["teapot", "tea pot"], .16, b_teapot, "Kitchen", "scatter", "table",
                 ("blue", "white", "pink")),
    "bowl": _e("Bowl", ["bowl", "bowl of cereal", "bowl of soup", "salad"], .075,
               b_bowl, "Kitchen", "scatter", "table", ("cereal", "soup", "salad", "empty"),
               ("bowling", "fish", "water", "dog", "cat", "pet", "toilet", "dust", "super")),
    "plate": _e("Plate", ["plate", "dish"], .12, b_plate, "Kitchen", "scatter", "table", (),
                ("tectonic", "licence", "license", "number", "armor", "armour", "satellite", "petri")),
    "frying_pan": _e("Frying pan", ["frying pan", "pan", "skillet"], .05, b_frying_pan, "Kitchen", "scatter", "table",
                     (), ("cake", "dust", "peter", "flute", "solar")),
    "pot": _e("Cooking pot", ["pot"], .26, b_pot, "Kitchen",
              "scatter", "table", ("metal", "red"), ("plant", "flower", "coffee", "tea", "honey", "gold", "melting",
                                                     "chamber", "pot_of_gold")),
    "cauldron": _e("Cauldron", ["cauldron", "witch pot", "potion pot"], .46, b_cauldron, "Magic", "near", "floor",
                   ("green", "purple", "orange")),
    "kettle": _e("Kettle", ["kettle", "tea kettle"], .27, b_kettle, "Kitchen", "scatter", "table",
                 ("red", "white", "metal"), ("drum",)),
    "toaster": _e("Toaster", ["toaster"], .22, b_toaster, "Kitchen", "scatter", "table", (), ("oven", "strudel")),
    "microwave": _e("Microwave", ["microwave", "microwave oven"], .28, b_microwave, "Kitchen", "near", "table", (),
                    ("background", "radiation")),
    "espresso_machine": _e("Espresso machine", ["espresso machine", "coffee machine", "espresso"], .46,
                           b_espresso_machine, "Kitchen", "near", "table"),
    # home
    "table_lamp": _e("Table lamp", ["table lamp", "lamp", "bedside lamp", "night lamp", "lampshade"], .43,
                     b_table_lamp, "Home", "near", "table", ("cream", "green", "pink", "blue"),
                     ("floor", "street", "lava", "oil", "magic", "genie", "post", "desk", "lamppost", "standing")),
    "desk_lamp": _e("Desk lamp", ["desk lamp", "reading lamp", "work lamp", "anglepoise"], .45, b_desk_lamp, "Home",
                    "near", "table", ("blue", "red", "black")),
    "lantern": _e("Lantern", ["lantern", "oil lamp", "camping lantern"], .37, b_lantern, "Home", "scatter", "table", (),
                  ("paper", "chinese", "sky", "jack", "fish")),
    "candle": _e("Candle", ["candle"], .23, b_candle, "Home", "scatter", "table", ("cream", "red", "pink", "white"),
                 ("holder", "stick", "light", "wax")),
    "alarm_clock": _e("Alarm clock", ["alarm clock", "alarm", "clock radio", "bedside clock"], .19, b_alarm_clock,
                      "Home", "scatter", "table", ("red", "blue", "green", "yellow"),
                      ("fire", "car", "smoke", "burglar", "system")),
    "wall_clock": _e("Wall clock", ["wall clock", "clock", "kitchen clock"], .4, b_wall_clock, "Home", "wall", "wall",
                     ("wood", "red", "black", "white"), ("tower", "grandfather", "cuckoo", "doomsday", "work", "biological",
                                                        "body", "speed", "time", "alarm")),
    "book": _e("Book", ["book", "novel", "textbook"], .21,
               b_book, "Home", "scatter", "table", ("blue", "red", "green", "purple", "brown"),
               ("shelf", "case", "bookshelf", "bookcase", "store", "shop", "club", "worm", "end", "face", "mark")),
    "book_stack": _e("Stack of books", ["books", "stack of books", "pile of books", "book stack", "book pile"], .18,
                     b_book_stack, "Home", "scatter", "table", (), ("shelf", "case", "store", "shop")),
    "pillow": _e("Pillow", ["pillow", "cushion"], .14, b_pillow, "Home", "scatter", "floor",
                 ("pink", "blue", "yellow", "purple"), ("fort", "fight", "case", "talk", "whoopee", "whoopie")),
    "gift_box": _e("Gift box", ["gift", "present", "gift box", "birthday present", "christmas present", "giftbox"], .28,
                   b_gift_box, "Home", "scatter", "floor", ("red", "blue", "green", "purple"),
                   ("shop", "card", "wrap", "wrapping")),
    "vase_flowers": _e("Vase of flowers", ["vase", "flowers", "bouquet", "vase of flowers", "flower vase"], .5,
                       b_vase_flowers, "Home", "scatter", "table", (), ("bed", "shop", "field", "garden", "crown")),
    "flower": _e("Flower", ["flower", "tulip", "single flower"], .38, b_flower, "Plants", "scatter",
                 "floor", ("pink", "red", "yellow", "white", "purple"),
                 ("bed", "pot", "shop", "field", "garden", "power", "crown", "child", "sun")),
    "trash_can": _e("Trash can", ["trash can", "bin", "garbage can", "dustbin", "rubbish bin", "trash", "garbage",
                                 "waste bin", "litter bin"], .67, b_trash_can, "Street", "near", "floor",
                    ("green", "blue", "black"), ("bag", "truck", "panda", "compactor", "island", "patch")),
    "cardboard_box": _e("Cardboard box", ["cardboard box", "box", "moving box", "shipping box",
                                         "delivery box", "crate"], .3, b_cardboard_box, "Home", "scatter", "floor", (),
                        ("gift", "lunch", "music", "jack", "pizza", "post", "mail", "juke", "tool", "shoe", "sand",
                         "litter", "match", "pandora", "black", "fuse", "tissue", "cereal", "loot", "x", "toy", "ice",
                         "letter", "phone", "jewelry", "jewellery", "treasure", "money", "voice", "chatter")),
    "suitcase": _e("Suitcase", ["suitcase", "luggage", "travel bag", "trolley case"], .68, b_suitcase, "Travel", "near",
                   "floor", ("purple", "blue", "red", "black", "green")),
    "backpack": _e("Backpack", ["backpack", "rucksack", "school bag", "schoolbag", "bookbag"], .43, b_backpack, "Travel",
                   "scatter", "floor", ("green", "blue", "red", "pink", "yellow"), ("jet",)),
    "bucket": _e("Bucket", ["bucket", "pail"], .34, b_bucket, "Home", "scatter", "floor", ("blue", "red", "yellow", "metal"),
                 ("list", "hat", "popcorn", "chicken", "ice")),
    "washing_machine": _e("Washing machine", ["washing machine", "washer", "laundry machine", "dryer", "tumble dryer"],
                          .84, b_washing_machine, "Home", "wall", "floor", (), ("pressure", "window", "dish")),
    "fan": _e("Desk fan", ["fan", "desk fan", "electric fan"], .5, b_fan, "Home", "scatter", "table",
              ("blue", "white", "green"), ("ceiling", "club", "base", "fiction", "art", "anime", "sports", "football")),
    # tech
    "phone": _e("Smartphone", ["phone", "smartphone", "cellphone", "cell phone", "mobile phone", "mobile", "iphone",
                              "android phone"], .15, b_phone, "Tech", "scatter", "table", ("black", "pink", "white", "blue"),
                ("booth", "box", "call", "case", "charger", "line", "book", "home", "rotary", "pay", "tin", "can")),
    "laptop": _e("Laptop", ["laptop", "notebook computer", "macbook", "chromebook"], .23, b_laptop, "Tech", "scatter",
                 "table", ("grey", "silver", "pink", "black"), ("bag", "case", "stand")),
    "computer": _e("Computer", ["computer", "pc", "desktop computer", "monitor", "computer screen", "gaming pc"], .45,
                   b_computer, "Tech", "near", "table", (), ("virus", "mouse", "chip", "game", "lab", "program",
                                                            "baby", "heart", "lizard", "room", "class")),
    "radio": _e("Radio", ["radio", "cassette player"], .36, b_radio, "Tech",
                "scatter", "table", ("orange", "blue", "silver", "black"), ("wave", "telescope", "station", "tower",
                                                                           "host", "show", "silence", "signal")),
    "microphone": _e("Microphone", ["microphone", "mic", "microphone stand", "mic stand"], 1.4, b_microphone, "Music",
                     "near", "floor", (), ("drop",)),
    "headphones": _e("Headphones", ["headphones", "headset", "earphones", "headphone"], .25, b_headphones, "Tech",
                     "scatter", "table", ("pink", "black", "blue", "white")),
    "camera": _e("Camera", ["camera", "photo camera", "digital camera", "polaroid"], .12, b_camera, "Tech", "scatter",
                 "table", (), ("lens", "security", "cctv", "speed", "traffic", "doorbell", "web", "dash", "body",
                               "man", "crew", "trap", "obscura", "roll", "film", "phone")),
    "controller": _e("Game controller", ["controller", "game controller", "gamepad", "joystick", "joypad"], .1,
                     b_controller, "Tech", "scatter", "table", ("purple", "black", "white", "red"),
                     ("air", "traffic", "flight", "mission", "remote")),
    "light_bulb": _e("Light bulb", ["light bulb", "lightbulb", "bulb", "idea"], .18, b_light_bulb, "Tech", "scatter",
                     "table", (), ("flower", "tulip", "onion", "garlic", "bad", "moment")),
    "battery": _e("Battery", ["battery", "batteries", "aa battery"], .17, b_battery, "Tech", "scatter", "table", (),
                  ("social", "low", "car", "phone", "pack", "charger", "life")),
    "robot": _e("Toy robot", ["robot", "toy robot", "droid", "android", "bot", "robo"], .82, b_robot, "Toys", "near",
                "floor", ("grey", "red", "gold", "white"), ("vacuum", "arm", "chat", "dog", "cat", "lawn", "army",
                                                          "factory", "suit", "giant", "mech", "chicken")),
    # money and treasure
    "coin": _e("Coin", ["coin", "gold coin", "penny", "quarter", "token"], .06, b_coin, "Money", "scatter", "table",
               (), ("purse", "slot", "machine", "toss", "flip", "stack", "pile", "jar", "bitcoin", "crypto")),
    "coin_stack": _e("Stack of coins", ["coins", "stack of coins", "pile of coins", "coin stack", "coin pile",
                                       "pile of gold", "gold coins", "change"], .07, b_coin_stack, "Money", "scatter",
                     "table", (), ("jar", "purse", "machine", "climate", "room")),
    "cash": _e("Cash", ["cash", "money", "banknote", "bank note", "bill", "dollar", "dollars", "stack of cash",
                       "wad of cash", "stack of money", "bundle of cash", "dollar note", "pound note", "euro note", "yen note",
                       "currency note", "cash note", "money note", "money stack", "euro", "euros"], .07,
               b_cash, "Money", "scatter", "table", (), ("register", "machine", "bag", "tree", "box", "printer",
                                                        "sign", "board", "fold", "gun", "clip", "bird", "duck",
                                                        "music", "post", "it", "sticky", "lab", "pay", "brain")),
    "treasure_chest": _e("Treasure chest", ["treasure chest", "chest", "treasure", "loot chest", "pirate chest"], .52,
                         b_treasure_chest, "Treasure", "near", "floor", (),
                         ("drawer", "hair", "pain", "x-ray", "xray", "ice", "medicine", "tool", "map", "hunt",
                          "island", "hunter")),
    "trophy": _e("Trophy", ["trophy", "cup trophy", "award", "prize", "winner's cup", "trophy cup", "gold cup"], .3,
                 b_trophy, "Treasure", "scatter", "table", ("gold", "silver", "bronze"),
                 ("wife", "husband", "case", "hunter", "room")),
    "crown": _e("Crown", ["crown", "tiara", "royal crown", "king's crown", "queen's crown"], .15, b_crown, "Treasure",
                "scatter", "table", (), ("jewels", "molding", "moulding", "tooth", "prince", "court", "flower")),
    "gem": _e("Gem", ["gem", "diamond", "jewel", "gemstone", "ruby", "emerald", "sapphire", "precious stone"], .19,
              b_gem, "Treasure", "scatter", "table", ("blue", "red", "green", "purple"),
              ("mine", "ring", "necklace", "cutter", "shape", "baseball", "pattern", "hands", "plate", "shop")),
    "gold_bar": _e("Gold bars", ["gold bar", "gold bars", "ingot", "gold ingot", "bar of gold", "bullion"], .13,
                   b_gold_bar, "Treasure", "scatter", "table"),
    "piggy_bank": _e("Piggy bank", ["piggy bank", "piggybank", "money box", "savings jar"], .29, b_piggy_bank, "Money",
                     "scatter", "table", ("pink", "blue", "gold")),
    "key": _e("Key", ["key", "golden key", "house key", "door key", "skeleton key", "keys"], .25, b_key, "Home",
              "scatter", "table", (), ("board", "keyboard", "card", "hole", "chain", "lime", "low", "west", "monkey",
                                       "turkey", "donkey", "jockey", "hockey", "whiskey", "piano", "signature",
                                       "major", "minor", "point", "player", "word", "stone", "frame")),
    # toys and fun
    "beach_ball": _e("Beach ball", ["beach ball", "ball", "beachball", "bouncy ball", "rubber ball", "toy ball"], .3,
                     b_beach_ball, "Toys", "scatter", "floor", (),
                     ("bowling", "crystal", "disco", "snow", "tennis", "golf", "eye", "fire", "basket", "foot", "soccer",
                      "base", "cotton", "wrecking", "meat", "masquerade", "gown", "room", "pit", "hair", "dust", "yarn",
                      "cannon", "pinball", "paint", "gumball", "dodge", "volley", "rugby", "pool", "billiard", "golf",
                      "plasma", "ping", "pong", "tumble", "dragon", "hamster", "magic", "wool")),
    "soccer_ball": _e("Football", ["soccer ball", "football", "soccer"], .22, b_soccer_ball, "Toys", "scatter", "floor",
                      (), ("american", "field", "pitch", "stadium", "player", "team", "match", "game", "boot", "shoe",
                           "fan", "helmet", "club")),
    "basketball": _e("Basketball", ["basketball", "basket ball"], .24, b_basketball, "Toys", "scatter", "floor", (),
                     ("court", "hoop", "net", "player", "team", "game", "match", "shoe")),
    "teddy_bear": _e("Teddy bear", ["teddy bear", "teddy", "plush", "plushie", "stuffed animal", "plush bear",
                                   "stuffed bear", "plush toy", "soft toy", "cuddly toy"], .5, b_teddy_bear, "Toys",
                     "scatter", "floor", ("brown", "white", "pink", "blue"), ("shark",)),
    "rubber_duck": _e("Rubber duck", ["rubber duck", "rubber ducky", "bath duck", "toy duck", "rubber duckie"], .25,
                      b_rubber_duck, "Toys", "scatter", "table"),
    "balloon": _e("Balloon", ["balloon", "party balloon", "helium balloon"], .73, b_balloon, "Party", "scatter", "floor",
                  ("red", "blue", "yellow", "pink", "green"), ("hot", "air", "animal", "water", "dog", "speech",
                                                              "weather", "angioplasty")),
    "kite": _e("Kite", ["kite"], 1.35, b_kite, "Toys", "near", "floor", ("red", "blue", "green", "yellow"),
               ("surfing", "surf", "bird", "runner")),
    "dice": _e("Dice", ["dice", "die", "game dice", "d6"], .1, b_dice, "Toys", "scatter", "table", (), ("hard", "cut")),
    "rocket": _e("Toy rocket", ["rocket", "toy rocket", "spaceship", "space ship", "rocket ship", "spacecraft"], 1.5,
                 b_rocket, "Space", "near", "floor", ("white", "red", "blue"),
                 ("launcher", "launch", "pad", "league", "fuel", "science", "scientist", "engine", "salad", "pocket",
                  "bottle", "boot", "propelled")),
    "guitar": _e("Guitar", ["guitar", "acoustic guitar", "electric guitar", "bass guitar"], 1.06, b_guitar,
                 "Music", "near", "floor", ("wood", "red", "black", "blue"), ("hero", "pick", "case", "string", "amp",
                                                                            "player", "lesson", "air")),
    "drum": _e("Drum", ["drum", "snare drum", "bongo", "drums", "tom drum"], .36, b_drum, "Music", "near", "floor",
               ("red", "blue", "green"), ("roll", "kit", "set", "stick", "solo", "oil", "brake", "ear", "washing",
                                         "machine", "kettle", "beat", "major", "line")),
    # tools
    "hammer": _e("Hammer", ["hammer", "mallet"], .34, b_hammer, "Tools", "scatter", "table", (),
                 ("head", "shark", "time", "throw", "toe", "sledge", "ban", "judge")),
    "wrench": _e("Wrench", ["wrench", "spanner"], .27, b_wrench, "Tools", "scatter", "table", (), ("monkey",)),
    "magnet": _e("Magnet", ["magnet", "horseshoe magnet", "fridge magnet"], .29, b_magnet, "Science", "scatter", "table",
                 (), ("chick", "field", "school", "fishing", "electro", "neodymium", "babe")),
    "magnifying_glass": _e("Magnifying glass", ["magnifying glass", "magnifier", "loupe", "magnifying lens"], .35,
                           b_magnifying_glass, "Science", "scatter", "table", LENSES),
    "ladder": _e("Ladder", ["ladder", "step ladder", "stepladder"], 2.0, b_ladder, "Tools", "near", "floor",
                 ("yellow", "metal", "wood"), ("career", "rope", "fish", "social", "corporate", "snake")),
    "toolbox": _e("Toolbox", ["toolbox", "tool box", "toolkit", "tool kit", "tools"], .28, b_toolbox, "Tools", "scatter",
                  "floor", ("red", "blue", "yellow", "green"), ("power", "machine", "garden", "dev", "ai")),
    "traffic_cone": _e("Traffic cone", ["traffic cone", "cone", "road cone", "safety cone", "construction cone",
                                       "pylon"], .73, b_traffic_cone, "Street", "scatter", "floor", (),
                       ("pine", "ice", "cream", "waffle", "snow", "pinecone", "volcano", "sugar", "nose", "cell",
                        "eye", "dunce", "party", "shame", "speaker")),
    "flashlight": _e("Flashlight", ["flashlight", "torch light", "electric torch", "pocket torch"], .07, b_flashlight,
                     "Tools", "scatter", "table", ("yellow", "red", "blue")),
    # nature and space
    "sun": _e("Sun", ["sun", "the sun", "sunshine", "star sun"], 1.6, b_sun, "Space", "far", "floor", (),
              ("flower", "glass", "glasses", "screen", "cream", "burn", "hat", "lounger", "dial", "beam", "light",
               "ray", "rays", "set", "rise", "bed", "tan", "spot", "flare", "day", "block", "dress", "roof", "visor")),
    "moon": _e("Moon", ["moon", "full moon", "the moon"], 1.0, b_moon, "Space", "far", "floor", (),
               ("rock", "pie", "cake", "base", "boot", "shoe", "walk", "landing", "light", "beam", "shine", "lander",
                "cheese", "crescent", "half", "honey", "face", "phase", "dust", "buggy", "rover", "jump")),
    "planet": _e("Planet", ["planet", "saturn", "ringed planet", "gas giant", "jupiter", "mars", "alien planet",
                           "exoplanet", "neptune", "uranus"], 1.0, b_planet, "Space", "far", "floor",
                 ("orange", "blue", "purple", "green"), ("earth", "dwarf", "rover", "bar", "hollywood", "fitness",
                                                        "rock", "candy", "lander", "attack", "chocolate")),
    "earth": _e("Earth", ["earth", "planet earth", "the earth", "world", "the world", "our planet"], 1.0, b_earth,
                "Space", "far", "floor", (), ("worm", "quake", "day", "hour", "mover", "flat", "wind", "warming",
                                              "map", "record", "cup", "war", "tour", "series", "leader", "champion",
                                              "domination", "peace", "end", "hello", "of")),
    "globe": _e("Globe", ["globe", "desk globe", "world globe"], .5, b_globe, "School", "scatter", "table", (),
                ("snow", "golden", "eye", "trotter", "theatre", "theater")),
    "star": _e("Star", ["star", "gold star", "shooting star", "lucky star", "star shape"], 1.0, b_star, "Space", "far",
               "floor", ("yellow", "silver", "pink"), ("fish", "movie", "film", "pop", "rock", "neutron", "death",
                                                      "dwarf", "giant", "fruit", "wars", "trek", "light", "dust",
                                                      "sign", "map", "chart", "anise", "ship", "struck", "gazing",
                                                      "system", "cluster", "formation", "sea", "rating", "student",
                                                      "player", "athlete", "chef", "hotel", "power", "child", "nose")),
    "lightning": _e("Lightning bolt", ["lightning", "lightning bolt", "thunderbolt", "zap", "electric bolt"], .9,
                    b_lightning, "Weather", "far", "floor", (), ("rod", "bug", "storm", "mcqueen", "speed")),
    "snowflake": _e("Snowflake", ["snowflake", "snow flake", "ice crystal"], 1.0, b_snowflake, "Weather", "far",
                    "floor", (), ("generation", "obsidian", "special")),
    "heart": _e("Heart", ["heart", "love heart", "heart shape", "red heart"], .55, b_heart, "Symbols", "scatter", "floor",
                ("red", "pink", "purple"), ("attack", "rate", "beat", "beats", "surgery", "transplant", "disease",
                                           "monitor", "human", "real", "anatomical", "organ", "pumping", "of", "break",
                                           "broken", "throb", "card", "locket", "pounding")),
    "brain": _e("Brain", ["brain", "human brain", "mind"], .26, b_brain, "Body", "scatter", "table", (),
                ("freeze", "storm", "rot", "fog", "teaser", "wash", "chip", "child", "dead", "power", "cell", "wave",
                 "game", "computer", "bug", "set", "of", "space")),
    "tooth": _e("Tooth", ["tooth", "molar", "teeth", "baby tooth"], .27, b_tooth, "Body", "scatter", "table", (),
                ("brush", "paste", "fairy", "sweet", "pick", "ache", "saw", "shark", "dragon", "comb", "gear")),
    "bone": _e("Bone", ["bone", "dog bone", "dog treat"], .1, b_bone, "Body", "scatter", "floor", (),
               ("dinosaur", "fish", "skeleton", "marrow", "china", "density", "dry", "funny", "lazy", "chill", "wish",
                "cheek", "jaw", "back", "collar")),
    "skull": _e("Skull", ["skull", "cranium"], .23, b_skull, "Halloween", "scatter", "table", (),
                ("cap", "crossbones", "island", "candy", "duggery")),
    "pumpkin": _e("Pumpkin", ["pumpkin", "jack o lantern", "jack-o-lantern", "jack o' lantern", "gourd", "squash"], .35,
                  b_pumpkin, "Halloween", "scatter", "floor", (), ("pie", "spice", "latte", "patch", "seed", "soup",
                                                                 "carriage", "king")),
    # street and outdoors
    "mailbox": _e("Mailbox", ["mailbox", "letterbox", "letter box", "post box", "postbox", "mail box"], 1.39, b_mailbox,
                  "Street", "near", "floor", ("navy", "red", "blue", "green"), ("email", "voice", "inbox")),
    "fire_hydrant": _e("Fire hydrant", ["fire hydrant", "hydrant", "fireplug"], .63, b_fire_hydrant, "Street", "near",
                       "floor", ("red", "yellow", "blue")),
    "traffic_light": _e("Traffic light", ["traffic light", "traffic lights", "stoplight", "stop light", "traffic signal"],
                        2.97, b_traffic_light, "Street", "far", "floor", (), ("controller",)),
    "tent": _e("Tent", ["tent", "camping tent"], 1.65, b_tent, "Outdoors", "near", "floor",
               ("orange", "blue", "green", "red"), ("circus", "big", "oxygen", "revival", "tent_pole", "pole", "peg",
                                                   "pegs", "caterpillar")),
    "flag": _e("Flag", ["flag", "banner flag", "pennant", "racing flag"], 1.85, b_flag,
               "Outdoors", "near", "floor", ("red", "blue", "green", "yellow", "white"),
               ("red", "white", "football", "checkered", "chequered", "pirate", "jolly", "rainbow", "pride", "national",
                "country", "american", "british", "french", "german", "lithuanian", "us", "uk", "eu", "state",
                "ship")),
    # wearables and small things
    "hat": _e("Top hat", ["hat", "top hat", "tophat", "magician hat", "magician's hat", "fancy hat"], .2, b_hat,
              "Clothes", "scatter", "table", ("black", "red", "blue", "purple", "brown"),
              ("hard", "witch", "wizard", "party", "cowboy", "sun", "baseball", "bucket", "chef", "santa", "trick",
               "black", "white", "red", "straw", "cat", "mad", "hatter", "tin", "foil", "bowler", "beanie", "cap",
               "sombrero", "fedora", "beret", "pirate", "sorting", "graduation")),
    "glasses": _e("Glasses", ["glasses", "sunglasses", "spectacles", "shades", "eyeglasses", "goggles"], .06,
                  b_glasses, "Clothes", "scatter", "table", ("black", "red", "pink", "clear"),
                  ("wine", "drinking", "shot", "water", "beer", "magnifying", "hour", "ski", "swim", "swimming",
                   "safety", "vr", "night", "vision", "x-ray", "3d")),
    "envelope": _e("Envelope", ["envelope", "letter", "love letter", "mail", "post", "invitation", "card"], .14,
                   b_envelope, "Home", "scatter", "table", (),
                   ("box", "truck", "van", "man", "carrier", "office", "bag", "slot", "chain", "e", "email",
                    "credit", "debit", "id", "business", "playing", "birthday", "trading", "report", "red", "yellow",
                    "green", "sd", "graphics", "sim", "gift", "key", "wild", "score", "game", "board", "post-it",
                    "sticky", "fence", "goal", "lamp", "office", "pole")),
    "pencil": _e("Pencil", ["pencil", "pen", "marker pen", "colored pencil", "coloured pencil"], .25,
                 b_pencil, "School", "scatter", "table", ("yellow", "red", "blue"),
                 ("case", "sharpener", "skirt", "pig", "play", "fountain", "pal", "name", "test", "holder", "drawing")),
    "flask": _e("Potion flask", ["flask", "beaker", "chemical", "lab flask",
                                "erlenmeyer flask", "test tube"], .27, b_flask,
                "Science", "scatter", "table", ("green", "purple", "blue", "red", "pink"),
                ("hip", "thermos", "vacuum", "web", "app", "plant", "spill", "warfare", "weapon", "engineer")),
    "microscope": _e("Microscope", ["microscope"], .44, b_microscope, "Science", "scatter", "table", (),
                     ("electron", "image", "view", "slide", "under")),
    "sword": _e("Sword", ["sword", "blade", "katana", "sabre", "saber", "longsword"], .87, b_sword, "Adventure",
                "scatter", "floor", (), ("fish", "swallower", "fight", "dance", "art", "light", "lightsaber",
                                        "razor", "grass", "shoulder", "wind", "fan", "roller", "skate", "runner")),
    "shield": _e("Shield", ["shield", "knight's shield", "wooden shield"], .56, b_shield, "Adventure", "scatter", "floor",
                 ("red", "blue", "green"), ("heat", "wind", "windshield", "force", "dome", "sun", "face", "riot",
                                           "energy", "magnetic", "plasma", "law", "volcano")),
    "wand": _e("Magic wand", ["wand", "magic wand", "fairy wand", "star wand", "wizard wand"], .36, b_wand, "Magic",
               "scatter", "table", ("yellow", "pink", "silver")),
    "hourglass": _e("Hourglass", ["hourglass", "hour glass", "sand timer", "egg timer"], .3, b_hourglass, "Home",
                    "scatter", "table", (), ("figure", "body", "shape", "dress")),
    "bomb": _e("Cartoon bomb", ["bomb", "cartoon bomb", "cherry bomb"], .43, b_bomb, "Adventure", "scatter", "floor",
               (), ("bath", "photo", "atom", "atomic", "nuclear", "h", "hydrogen", "time", "cyclone", "carpet",
                    "shell", "car", "squad", "threat", "dot", "f", "love", "seed", "stink", "stinky", "smoke",
                    "water", "truth", "box-office", "box", "office", "drop", "dad", "dive")),
    "pill": _e("Pill", ["pill", "capsule", "medicine", "vitamin", "painkiller", "pills"], .08, b_pill, "Body",
               "scatter", "table", ("red", "blue", "green"), ("time", "space", "bottle", "box", "red", "blue",
                                                             "poison", "cabinet", "ball", "drawing", "computer",
                                                             "ipad", "stone", "hotel", "coffee")),
    "germ": _e("Germ", ["germ", "virus", "bacteria", "bacterium", "microbe", "bug", "cold virus", "flu virus",
                       "pathogen", "infection"], .67, b_germ, "Body", "scatter", "floor", ("green", "purple", "red",
                                                                                          "blue"),
               ("computer", "bed", "lady", "stomach", "water", "june", "fire", "big", "fixing", "software", "spray",
                "report", "bounty", "repellent", "zapper", "jar", "net", "bear", "lightning", "spirit", "bunny",
                "feature", "patch", "killer", "rewards")),
    "painting": _e("Painting", ["painting", "picture", "artwork", "portrait", "framed painting", "art", "masterpiece", "landscape painting", "framed art",
                               "frame", "photo", "photograph"], .6,
                   b_painting, "Home", "wall", "wall", PAINTINGS,
                   ("gallery", "museum", "class", "lesson", "brush", "easel", "show", "studio", "room", "contest",
                    "phone", "camera", "booth", "album", "film", "frame_rate", "rate", "wire", "bed", "door",
                    "bicycle", "bike", "window", "work", "picture_book", "book", "big", "perfect", "car", "climbing",
                    "martial", "pop", "nail", "deco", "attack", "street", "clip", "piece", "dealer", "thief",
                    "heist", "fair", "tattoo", "school")),
}

# the painting designs' words: "a sunset painting", "a portrait of a cat"
VARIANT_WORDS = {
    "sunset_sea": {"sunset", "sea", "ocean", "beach", "dusk", "evening", "wave", "waves", "seascape"},
    "night_town": {"night", "town", "city", "moon", "starry", "stars", "midnight", "village"},
    "flowers": {"flower", "flowers", "still", "life", "bouquet", "vase", "rose", "roses", "garden"},
    "cat_portrait": {"cat", "kitty", "portrait", "pet", "kitten", "self", "selfie", "her", "me", "catgirl"},
    "abstract": {"abstract", "modern", "shapes", "geometric", "weird", "pattern", "colorful", "colourful"},
    "mountain": {"mountain", "mountains", "snow", "peak", "alps", "lake", "forest", "landscape"},
    "fish_bowl": {"fish", "aquarium", "underwater", "goldfish", "bowl"},
    "hills": {"hills", "field", "meadow", "countryside", "farm", "green", "valley", "sky", "cloud", "clouds"},
}


def add_more(more, mod=""):
    """Adds another stock file's props (safe to call twice with the same dict)."""
    for sid, e in more.items():
        if STOCK.get(sid, e) is not e:
            raise ValueError(f"stock prop id {sid} is in {mod} and already in the catalogue")
        STOCK[sid] = e


def _merge_more():
    """The other stock files (2026-12-05: home, town, nature, fantasy) add their props here. They import this module
    for the helpers; one imported first is still loading here (no MORE yet) and adds itself at its end (add_more)."""
    import importlib
    for mod in ("stock_home", "stock_town", "stock_nature", "stock_fantasy", "stock_more",
                "stock_food", "stock_house", "stock_work", "stock_street", "stock_wild", "stock_play", "stock_myth", "stock_dream",
                "stock_act", "stock_story", "stock_story2"):
        try:
            more = getattr(importlib.import_module(mod), "MORE", None)
        except ModuleNotFoundError as exc:
            if exc.name != mod:
                raise
            continue
        if more is not None:
            add_more(more, mod)


_merge_more()


def match(kind, looks=""):
    """The stock prop id for a thing's name, or None. The thing's OWN word (propwords.head: the last word, or the
    one before "of") must be in one of the entry's phrases, and every word of that phrase must be in the name -
    describing words don't matter ("a shiny old red alarm clock" -> alarm_clock). A NOT word in the name ("pizza
    oven", "phone booth") rules an entry out. The longest phrase wins."""
    ws = PW.words(kind)
    if not ws:
        return None
    core = set(PW.core_words(kind)) | {PW.singular(w) for w in ws}
    allw = set(ws) | core
    hd = PW.head(kind)
    slug = "_".join(ws)
    best, best_n = None, 0
    for sid, e in STOCK.items():
        if allw & e["not"] or slug in e["not"]:
            continue
        for ph in e["words"]:
            phs = [PW.singular(w) for w in ph]
            if hd not in phs and hd not in ph:
                continue
            if all(w in allw or PW.singular(w) in allw for w in ph):
                n = len(ph) + 0.5 * all(w in ws for w in ph)       # "coins" as written beats "coin"
                if n > best_n:
                    best, best_n = sid, n
    return best or gadget(kind)


# Machines a script makes up ("SAUCE-O-MATIC 3000", "feelings machine"): no model has such a name, so the "is it real?"
# check left them out and she talked about an empty floor (the Mr. Fusion video, 2026-12-15). One of these stands in.
GADGET_RX = re.compile(r"(?:^|_)(?:[a-z]*matic(?:_(?:machine|device|v?\d+k?))*|[a-z]+inator|gadget|gizmo|contraption|device|"
                       r"invention|[a-z]+_(?:machine|reactor|generator|siphon)|[a-z][a-z_]*_(?:[1-9]000|[1-9]k))$")
GADGET_BY_WORD = (({"fusion", "power", "energy", "reactor", "nuclear", "glow"}, "energy_core"),
                  ({"zap", "electric", "lightning", "shock", "generator"}, "tesla_coil"),
                  ({"time", "clone", "portal", "shrink", "freezer"}, "teleporter"),
                  ({"sauce", "juice", "fuel", "gas", "water", "siphon"}, "fuel_tank"),
                  ({"hand", "arm", "grab", "pat", "poke", "picker", "squeeze"}, "robot_arm"),
                  ({"snack", "coffee", "food", "cookie", "chef", "cook"}, "coffee_machine_big"))
GADGETS = ("control_console", "centrifuge", "energy_core", "tesla_coil", "fuel_tank", "teleporter", "robot_arm",
           "coffee_machine_big")


def gadget(kind):
    """The stock machine that plays an invented gadget, None when the name isn't one. The same name, the same machine."""
    k = re.sub(r"[^a-z0-9]+", "_", str(kind).lower()).strip("_")
    if not GADGET_RX.search(k) or re.search(r"(?:^|_)(?:automatic|machine_gun|sign|bag|year|count)(?:_|$)", k):
        return None
    ws = set(k.split("_"))
    name = re.sub(r"_(?:v?\d+k?|machine|device)\b", "", k)     # "moo_o_matic" and "moo_o_matic_3000" are one machine
    return next((sid for words, sid in GADGET_BY_WORD if ws & words),
                GADGETS[int(hashlib.md5(name.encode()).hexdigest(), 16) % len(GADGETS)])


def pick_variant(sid, kind, looks=""):
    """The variant for this thing: a variant's name / words in the name or looks, else one picked by the name (the
    same thing always gets the same one, another thing another one)."""
    e = STOCK[sid]
    vs = e["variants"]
    if not vs:
        return None
    ws = set(PW.words(f"{kind} {looks}"))
    for v in vs:
        if v in ws or ws & VARIANT_WORDS.get(v, set()) or set(v.split("_")) <= ws:
            return v
    if sid == "painting":
        return vs[int(hashlib.md5(f"{kind}|{looks}".encode()).hexdigest(), 16) % len(vs)]
    return vs[0]


def _measure(parts):
    def ext(p):
        """The part's box corners turned like Blender turns it (XYZ Euler = Rz.Ry.Rx)."""
        (x, y, z), (w, d, h) = p["pos"], p["size"]
        rx, ry, rz = (math.radians(a) for a in p.get("rot", (0, 0, 0)))
        pts = []
        for cx in (-w / 2, w / 2):
            for cy in (-d / 2, d / 2):
                for cz in (-h / 2, h / 2):
                    a, b, c = cx, cy * math.cos(rx) - cz * math.sin(rx), cy * math.sin(rx) + cz * math.cos(rx)
                    a, c = a * math.cos(ry) + c * math.sin(ry), -a * math.sin(ry) + c * math.cos(ry)
                    a, b = a * math.cos(rz) - b * math.sin(rz), a * math.sin(rz) + b * math.cos(rz)
                    pts.append((x + a, y + b, z + c))
        return (min(q[0] for q in pts), max(q[0] for q in pts), min(q[1] for q in pts), max(q[1] for q in pts),
                min(q[2] for q in pts), max(q[2] for q in pts))
    es = [ext(p) for p in parts if not p.get("cut")] or [ext(p) for p in parts]   # cut: half under the ground
    return (min(e[0] for e in es), max(e[1] for e in es), min(e[2] for e in es), max(e[3] for e in es),
            min(e[4] for e in es), max(e[5] for e in es))


# soft things (2026-12-05): their upholstery / bedding (the `main` parts - every part of a rug or towel) get the
# code-made fabric weave in Blender (blender_detail, part "mat")
SOFT = {"pillow", "armchair", "couch", "bean_bag", "ottoman", "cat_bed", "double_bed", "bunk_bed", "plush_pile",
        "window_curtains", "snowman_plush", "hospital_bed", "sleeping_bag", "sofa", "futon"}
ALL_FABRIC = {"rug_round", "rug_long", "picnic_blanket", "beach_towel"}


# variants only a ready place asks for by name (the Desk Corner): never picked by a name or looks, never cycled by vary()
PLACE_ONLY = {"desk": ("white_panel",), "monitor": ("off",)}


def stock_def(sid, kind=None, looks="", variant=None):
    """The prop definition (propgen's format) of a stock prop: its parts scaled to the real height, standing on z=0,
    centred, a colour from the looks on its `main` parts, size words (tiny / giant) applied."""
    e = STOCK[sid]
    kind = kind or sid
    v = variant if variant in e["variants"] or variant in PLACE_ONLY.get(sid, ()) else pick_variant(sid, kind, looks)
    parts = [dict(p, pos=list(p["pos"]), size=list(p["size"]), rot=list(p.get("rot", (0, 0, 0))))
             for p in e["build"](v)]
    ws = set(PW.words(f"{kind} {looks}"))
    colour = next((COLOUR_WORDS[w] for w in PW.words(f"{kind} {looks}") if w in COLOUR_WORDS), None)
    if colour and not (v and v in COLOUR_WORDS):
        for p in parts:
            if p.get("main"):
                p["color"] = colour
    x0, x1, y0, y1, z0, z1 = _measure(parts)
    f = e["height"] / max(1e-6, z1 - z0)
    if not sid.startswith("peg_"):                       # (a "toy knight" is a small one of these)
        ws -= {w for ph in e["words"] for w in ph} | set(sid.split("_"))   # its own name: "toy blocks"
    tiny = {"tiny", "mini", "miniature", "pocket"} | (set() if sid in ("robot", "rocket") else {"toy"})
    f *=0.25 if ws & tiny else \
        0.55 if ws & {"small", "little"} else 1.8 if ws & {"giant", "huge", "enormous", "massive"} else 1.0
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    for p in parts:
        x, y, z = p["pos"]
        p["pos"] = [round((x - cx) * f, 4), round((y - cy) * f, 4), round((z - z0) * f, 4)]
        p["size"] = [round(max(0.002, s * f), 4) for s in p["size"]]
        if (sid in SOFT and p.get("main")) or sid in ALL_FABRIC:
            p["mat"] = "fabric"
        p.pop("main", None)
    radius = max(math.hypot(abs(p["pos"][0]) + p["size"][0] / 2, abs(p["pos"][1]) + p["size"][1] / 2) for p in parts)
    return {"kind": kind, "name": e["name"] + (f" ({v.replace('_', ' ')})" if v and sid == "painting" else ""),
            "looks": str(looks)[:200], "place": e["place"], "on": e["on"], "radius": round(radius, 3),
            "height": round((z1 - z0) * f, 3), "width": round((x1 - x0) * f, 3), "parts": parts, "complex": False,
            "by": "stock", "source": "stock", "stock": sid, "variant": v, "category": e["category"], "exact": True,
            "checked": True, "size_checked": True}


def find(kind, looks=""):
    """stock_def for a thing's name, or None (see match)."""
    sid = match(kind, looks)
    return stock_def(sid, kind, looks) if sid else None


def refresh(d):
    """A stock prop embedded in an older set / episode, built again from today's code (same variant and kind)."""
    sid = (d or {}).get("stock")
    if sid not in STOCK:
        return d
    nd = stock_def(sid, d.get("kind"), d.get("looks", ""), d.get("variant"))
    if d.get("height") and abs(float(d["height"]) - nd["height"]) > 1e-3 and d.get("height_set"):
        return d
    return nd


def catalogue():
    """For the Assets page: every stock prop with its category, words, height and variants."""
    return [{"id": sid, "name": e["name"], "category": e["category"], "words": [" ".join(w) for w in e["words"]],
             "height": e["height"], "on": e["on"], "variants": e["variants"]} for sid, e in STOCK.items()]


BLENDER = r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"

if __name__ == "__main__":
    # python pipeline/stock_props.py previews [id ...]   - the Assets pictures again (Blender, ~40 s for all)
    # python pipeline/stock_props.py art                 - the paintings' pictures again (stock_art.py)
    # python pipeline/stock_props.py match "<name>" [looks]
    import json
    import subprocess
    import sys
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    cmd = sys.argv[1] if len(sys.argv) > 1 else "list"
    if cmd == "previews":
        subprocess.run([BLENDER, "-b", "--factory-startup", "--python", str(root / "pipeline" / "stock_preview.py"),
                        "--", str(root / "assets" / "stock" / "previews"), *sys.argv[2:], "--size", "200"], check=True)
    elif cmd == "art":
        import stock_art
        print("\n".join(stock_art.make_all()))
    elif cmd == "match":
        sid = match(sys.argv[2], " ".join(sys.argv[3:]))
        print(json.dumps(stock_def(sid, sys.argv[2], " ".join(sys.argv[3:])) if sid else None, indent=1))
    else:
        for e in catalogue():
            print(f"{e['id']:20} {e['category']:10} {e['height']:5} m  {', '.join(e['variants'])}")
