"""Stock props, part 7: food, drink and kitchen things (2026-12-08, the 1,000-prop round).
Rules: stock_props.py's docstring. Loaded by stock_props._merge_more - import stock_props, not this.
"""
import math
from stock_props import P, _e, box, cone, cyl, pyr, rock, sph  # noqa: F401

LEAF = "#5aa84a"


# --------------------------------------------------------------------------- families
def _round(col, w=1.0, d=1.0, h=1.0, stem=P["wood_d"], leaf=None):
    """A round fruit / vegetable: body, a stem, maybe a leaf."""
    def b(v):
        out = [sph(0, 0, h / 2, w, d, h, col, main=True), cyl(0, 0, h * 1.02, .06, .06, .16, stem)]
        if leaf:
            out.append(sph(.1, 0, h * 1.02, .22, .08, .1, leaf, rot=(0, -25, 0)))
        return out
    return b


def _bottle(body, cap, label=None, h=1.0, w=.32, neck=.12, glass=False):
    def b(v):
        out = [cyl(0, 0, h * .35, w, w, h * .7, body, main=True), cone(0, 0, h * .76, w, w, h * .14, body),
               cyl(0, 0, h * .88, neck, neck, h * .16, body), cyl(0, 0, h * .97, neck * 1.15, neck * 1.15, h * .06, cap)]
        if label:
            out.append(cyl(0, 0, h * .35, w * 1.03, w * 1.03, h * .3, label))
        return out
    return b


def _pack(col, w, d, h, label=P["white"], top=None):
    """A box / carton: body, a label on the front, maybe a top."""
    def b(v):
        out = [box(0, 0, h / 2, w, d, h, col, main=True), box(0, -d / 2 - .002, h * .55, w * .7, .004, h * .4, label)]
        if top:
            out.append(pyr(0, 0, h + .06, w, d, .12, top))
        return out
    return b


def _dish(food, dish=P["white"], w=.6, h=.12, heap=.14, bowl=True):
    """Food in a bowl / on a plate."""
    def b(v):
        if bowl:
            out = [cyl(0, 0, h / 2, w * .6, w * .6, h, dish), cyl(0, 0, h * .8, w, w, h * .6, dish, main=True)]
        else:
            out = [cyl(0, 0, .015, w, w, .03, dish, main=True)]
        out.append(sph(0, 0, h + heap * .2 if bowl else heap / 2 + .02, w * .82, w * .82, heap, food))
        return out
    return b


def _glass(drink, h=.5, w=.26, top=None, straw=None):
    def b(v):
        out = [cyl(0, 0, h / 2, w, w, h, P["glass"]), cyl(0, 0, h * .42, w * .9, w * .9, h * .8, drink, main=True)]
        if top:
            out.append(sph(0, 0, h * .9, w * .95, w * .95, h * .3, top))
        if straw:
            out.append(cyl(.05, 0, h * 1.05, .03, .03, h * .6, straw, rot=(0, 12, 0)))
        return out
    return b


def _bag(col, w=.5, d=.18, h=.62, label=P["white"]):
    def b(v):
        return [box(0, 0, h / 2, w, d, h, col, main=True), box(0, 0, h + .02, w * .96, d * .4, .05, col),
                sph(0, -d / 2, h * .5, w * .5, .02, h * .35, label)]
    return b


# --------------------------------------------------------------------------- one-offs
def b_watermelon(v):
    return [sph(0, 0, .45, 1.3, 1.0, .9, P["green_d"], main=True), sph(0, -.05, .5, 1.2, .9, .84, P["green"]),
            sph(0, 0, .45, 1.32, .7, .92, P["green_d"]), sph(-.35, 0, .45, .3, 1.02, .9, P["green_d"]),
            sph(.35, 0, .45, .3, 1.02, .9, P["green_d"])]



def b_watermelon_slice(v):
    return [pyr(0, 0, .3, .8, .16, .6, P["red"], main=True, rot=(180, 0, 0)), box(0, 0, .62, .82, .17, .06, P["green_d"]),
            box(0, 0, .58, .8, .165, .03, P["cream"]), sph(-.12, -.08, .42, .04, .02, .05, P["black"]),
            sph(.12, -.08, .42, .04, .02, .05, P["black"]), sph(0, -.08, .28, .04, .02, .05, P["black"])]



def b_pineapple(v):
    out = [sph(0, 0, .45, .6, .6, .9, P["yellow"], main=True)]
    out += [cone(0, 0, 1.0 + k * .08, .3 - k * .06, .3 - k * .06, .4, P["green_d"] if k % 2 else P["green"],
                 rot=(0, (k - 1) * 18, k * 60)) for k in range(3)]
    out += [box(0, -.29, .45, .5, .01, .04, P["tan_d"], rot=(0, 30, 0)), box(0, -.29, .45, .5, .01, .04, P["tan_d"],
                                                                              rot=(0, -30, 0))]
    return out


def b_grapes(v):
    c = {"green": "#a8d06a"}.get(v, P["purple"])
    out = [cyl(0, 0, 1.0, .04, .04, .2, P["wood_d"]), sph(.12, 0, 1.0, .25, .06, .14, LEAF)]
    for row, n in enumerate((4, 3, 3, 2, 1)):
        for k in range(n):
            out.append(sph((k - (n - 1) / 2) * .2, 0 if k % 2 else -.06, .85 - row * .18, .2, .2, .2, c, main=True))
    return out


def b_cherries(v):
    return [sph(-.15, 0, .12, .24, .24, .24, P["red"], main=True), sph(.15, 0, .12, .24, .24, .24, P["red"], main=True),
            cyl(-.08, 0, .42, .03, .03, .5, P["green_d"], rot=(0, 15, 0)),
            cyl(.08, 0, .42, .03, .03, .5, P["green_d"], rot=(0, -15, 0)), sph(.08, 0, .7, .2, .06, .1, LEAF)]


def b_banana_bunch(v):
    out = [box(0, 0, .62, .12, .12, .12, P["wood_d"])]
    for k in (-1, 0, 1):
        out += [sph(k * .16, -.02, .5, .14, .14, .3, P["yellow"], main=True, rot=(0, k * 25, 0)),
                sph(k * .22, -.06, .25, .14, .14, .3, P["yellow"], rot=(0, k * 10, 0)),
                sph(k * .2, -.1, .06, .1, .1, .16, P["yellow"], rot=(0, -k * 20, 0)),
                sph(k * .18, -.12, -.02, .05, .05, .05, P["choc"])]
    return out



def b_corn(v):
    return [cyl(0, 0, .4, .28, .28, .8, P["yellow"], main=True), cone(0, 0, .86, .28, .28, .16, P["yellow"]),
            cone(-.12, 0, .35, .14, .1, .8, P["green"], rot=(0, -12, 0)),
            cone(.12, 0, .35, .14, .1, .8, P["green"], rot=(0, 12, 0))]


def b_broccoli(v):
    return [cyl(0, 0, .25, .2, .2, .5, "#8ac86a"), sph(0, 0, .6, .55, .5, .35, P["green_d"], main=True),
            sph(-.2, 0, .55, .3, .3, .3, P["green_d"]), sph(.2, 0, .55, .3, .3, .3, P["green_d"])]


def b_carrot_bunch(v):
    return [cone(-.15 + k * .15, 0, .35, .12, .12, .7, P["orange"], rot=(180, 0, (k - 1) * 15), main=True)
            for k in range(3)] + [sph(-.15 + k * .15, 0, .8, .1, .06, .25, LEAF) for k in range(3)]


def b_eggplant(v):
    return [sph(0, 0, .25, .4, .4, .5, P["purple"], main=True), sph(0, 0, .55, .3, .3, .4, P["purple"]),
            cone(0, 0, .8, .2, .2, .12, P["green_d"]), cyl(0, 0, .9, .05, .05, .12, P["green_d"])]


def b_bell_pepper(v):
    c = {"green": P["green"], "yellow": P["yellow"]}.get(v, P["red"])
    return [sph(-.08, 0, .25, .3, .4, .5, c, main=True), sph(.08, 0, .25, .3, .4, .5, c, main=True),
            cyl(0, 0, .55, .06, .06, .1, P["green_d"])]


def b_chili(v):
    return [cone(0, 0, .3, .16, .16, .6, P["red"], rot=(180, 0, 20), main=True), cyl(.06, 0, .64, .05, .05, .1,
                                                                                   P["green_d"])]


def b_lettuce(v):
    return [sph(0, 0, .3, .7, .7, .55, "#8ac86a", main=True), sph(-.2, -.1, .3, .4, .3, .5, LEAF),
            sph(.2, -.1, .3, .4, .3, .5, LEAF), sph(0, .15, .35, .4, .3, .5, P["green"])]


def b_mushroom_food(v):
    return [cyl(0, 0, .15, .2, .2, .3, P["cream"]), sph(0, 0, .35, .55, .55, .3, P["tan"], main=True)]


def b_potato(v):
    return [rock(0, 0, .2, .55, .4, .38, P["tan_d"], main=True)]


def b_garlic(v):
    return [sph(0, 0, .2, .4, .4, .38, P["white"], main=True), cone(0, 0, .45, .12, .12, .16, P["cream"])]


def b_onion(v):
    return [sph(0, 0, .25, .45, .45, .45, "#b07a5a", main=True), cone(0, 0, .55, .12, .12, .2, "#b07a5a")]


def b_cucumber(v):
    return [cyl(0, 0, .1, .2, .2, .8, P["green_d"], rot=(0, 90, 0), main=True)]


def b_coconut(v):
    return [sph(0, 0, .25, .5, .5, .48, P["brown"], main=True), sph(0, -.2, .3, .06, .02, .06, P["choc"])]


def b_avocado(v):
    return [sph(-.16, 0, .25, .3, .2, .5, P["green_d"], main=True), sph(.16, 0, .25, .3, .2, .5, P["green_d"]),
            sph(.16, -.1, .25, .24, .02, .42, "#d8e8a0"), sph(.16, -.12, .24, .12, .04, .14, P["brown"])]


def b_croissant(v):
    return [cyl(0, 0, .12, .25, .25, .55, P["tan"], rot=(0, 90, 0), main=True),
            cone(-.36, .05, .12, .18, .18, .25, P["tan"], rot=(0, -80, 20)),
            cone(.36, .05, .12, .18, .18, .25, P["tan"], rot=(0, 80, -20))]


def b_baguette(v):
    return [cyl(0, 0, .06, .12, .12, .9, P["tan"], rot=(0, 90, 0), main=True)] + \
        [box(-.25 + k * .25, 0, .12, .1, .08, .02, P["cream"], rot=(0, 0, 30)) for k in range(3)]


def _rope(pts, y, col, r=.095, per=6, **k):
    """Short overlapping cylinders along a Catmull-Rom path through pts (x, z) in the front plane."""
    q = [pts[0]] + pts + [pts[-1]]
    path = []
    for i in range(1, len(q) - 2):
        for s in range(per):
            t = s / per
            path.append(tuple(.5 * (2 * q[i][c] + (-q[i - 1][c] + q[i + 1][c]) * t
                                    + (2 * q[i - 1][c] - 5 * q[i][c] + 4 * q[i + 1][c] - q[i + 2][c]) * t * t
                                    + (-q[i - 1][c] + 3 * q[i][c] - 3 * q[i + 1][c] + q[i + 2][c]) * t ** 3)
                              for c in (0, 1)))
    path.append(q[-2])
    out = []
    for (x0, z0), (x1, z1) in zip(path, path[1:]):
        ln = math.hypot(x1 - x0, z1 - z0)
        out.append(cyl((x0 + x1) / 2, y, (z0 + z1) / 2, r * 2, r * 2, ln * 1.35, col,
                       rot=(0, math.degrees(math.atan2(x1 - x0, z1 - z0)), 0), **k))
    return out


def b_pretzel(v):
    # the bottom bowl, then each arm crosses the middle, loops over a top lobe and ends on the bowl
    bowl = [(.46 * math.cos(math.radians(a)), .42 + .36 * math.sin(math.radians(a)))
            for a in range(200, 341, 10)]
    left = [(-.44, .3), (-.3, .52), (-.05, .62), (.2, .82), (.4, .95), (.54, .85), (.52, .66), (.4, .42)]
    right = [(-x, z) for x, z in left]
    out = _rope(bowl, 0, P["tan_d"], per=1, main=True) + _rope(right, .01, P["tan_d"]) + _rope(left, -.05, P["tan_d"])
    out.append(box(0, -.1, .08, .3, .04, .07, P["cream"]))
    out += [box(x, -.14, z, .035, .02, .02, P["white"], rot=(0, a, 0)) for x, z, a in
            [(-.32, .55, 20), (-.1, .64, 70), (.16, .84, 40), (.42, .96, 10), (.1, .08, 50), (-.34, .22, 80)]]
    return out


def b_bagel(v):
    return [cyl(0, 0, .06, .4, .4, .12, P["tan"], main=True), cyl(0, 0, .07, .14, .14, .14, P["cream"])]


def b_muffin(v):
    c = {"choc": P["choc"]}.get(v, "#c88a4a")
    return [cyl(0, 0, .15, .32, .32, .3, P["pink_l"]), sph(0, 0, .36, .42, .42, .28, c, main=True)]


def b_pie(v):
    return [cyl(0, 0, .08, .8, .8, .16, P["tan"], main=True), cyl(0, 0, .17, .72, .72, .03, P["tan_d"])] + \
        [box(0, 0, .19, .7, .06, .02, P["tan"], rot=(0, 0, k * 45)) for k in range(4)]


def b_pancakes(v):
    out = [cyl(0, 0, .02, .7, .7, .04, P["white"])]
    out += [cyl(0, 0, .07 + k * .07, .55, .55, .06, "#d8a050", main=True) for k in range(4)]
    out += [box(0, 0, .37, .14, .14, .05, P["yellow"]), cyl(0, 0, .35, .5, .5, .02, "#a0541c")]
    return out


def b_waffle(v):
    out = [box(0, 0, .04, .6, .6, .08, P["gold"], main=True)]
    out += [box(-.2 + k * .2, 0, .09, .03, .58, .02, P["gold_d"]) for k in range(3)]
    out += [box(0, -.2 + k * .2, .09, .58, .03, .02, P["gold_d"]) for k in range(3)]
    return out + [sph(.1, .1, .12, .15, .15, .08, P["white"]), sph(-.1, -.12, .12, .1, .1, .06, P["red"])]


def b_toast(v):
    return [box(0, 0, .25, .5, .1, .5, P["tan"], main=True), sph(0, 0, .5, .5, .1, .2, P["tan"]),
            box(0, -.052, .25, .42, .01, .4, "#f0d090")]


def b_fried_egg(v):
    return [cyl(0, 0, .02, .5, .4, .04, P["white"], main=True), sph(.04, 0, .05, .18, .18, .08, P["yellow"])]


def b_bacon(v):
    return [box(0, -.08 + k * .16, .02, .7, .1, .03, P["red_d"], main=True, rot=(0, 6 * (-1) ** k, 0)) for k in range(2)] + \
        [box(0, -.08 + k * .16, .04, .7, .03, .01, P["pink_l"]) for k in range(2)]


def b_sushi(v):
    out = [box(0, 0, .02, .9, .35, .04, P["wood_d"])]
    for k, top in enumerate((P["orange"], P["red"], P["cream"])):
        x = -.28 + k * .28
        out += [box(x, 0, .1, .2, .14, .1, P["white"], main=True), box(x, 0, .17, .22, .15, .04, top)]
    return out


def b_sushi_roll(v):
    return [cyl(0, 0, .1, .3, .3, .2, P["black"], main=True), cyl(0, 0, .11, .24, .24, .2, P["white"]),
            cyl(0, 0, .12, .1, .1, .2, P["orange"])]


def b_onigiri(v):
    return [pyr(0, 0, .2, .45, .2, .4, P["white"], main=True), box(0, -.1, .08, .2, .02, .16, P["black"])]


def b_ramen(v):
    out = _dish("#e8c070", P["red"], .7, .25, .1)(v)
    out += [cyl(-.12, 0, .32, .18, .18, .03, P["pink_l"]), sph(.12, -.05, .32, .14, .14, .08, P["white"]),
            sph(.12, -.05, .34, .07, .07, .05, P["yellow"]), box(.05, .1, .33, .2, .04, .01, LEAF),
            cyl(.2, .15, .4, .02, .02, .5, P["wood"], rot=(0, 40, 0)), cyl(.24, .15, .4, .02, .02, .5, P["wood"],
                                                                         rot=(0, 40, 0))]
    return out


def b_dumplings(v):
    out = [cyl(0, 0, .08, .6, .6, .16, P["wood"]), cyl(0, 0, .17, .56, .56, .02, P["tan_d"])]
    out += [sph(-.15 + (k % 3) * .15, -.08 + (k // 3) * .16, .22, .14, .12, .1, P["cream"], main=True)
            for k in range(6)]
    return out


def b_taco(v):
    return [sph(0, 0, .22, .6, .2, .44, P["yellow"], main=True), sph(0, 0, .4, .5, .16, .14, P["brown"]),
            sph(-.12, 0, .44, .22, .14, .08, LEAF), sph(.12, 0, .44, .16, .14, .08, P["red"]),
            sph(0, 0, .46, .16, .12, .06, P["yellow"]), box(0, 0, .02, .5, .14, .04, P["yellow"])]



def b_burrito(v):
    return [cyl(0, 0, .14, .28, .28, .7, "#f0e0b0", rot=(0, 90, 0), main=True),
            cyl(.3, 0, .14, .24, .24, .02, P["brown"], rot=(0, 90, 0))]


def b_nachos(v):
    out = [cyl(0, 0, .03, .7, .7, .06, P["white"])]
    out += [pyr(-.2 + (k % 3) * .2, -.15 + (k // 3) * .2, .12, .2, .04, .18, P["gold"], main=True,
                rot=(70, 0, k * 40)) for k in range(6)]
    return out + [sph(0, 0, .14, .4, .4, .08, P["yellow"]), sph(.1, .05, .18, .1, .1, .06, P["red"])]


def b_drumstick(v):
    return [sph(0, 0, .14, .3, .45, .28, P["tan_d"], main=True), cyl(0, .3, .12, .06, .06, .3, P["white"],
                                                                      rot=(90, 0, 0)),
            sph(-.03, .45, .12, .1, .08, .1, P["white"]), sph(.03, .45, .12, .1, .08, .1, P["white"])]


def b_roast_chicken(v):
    return [cyl(0, 0, .02, .9, .7, .04, P["white"]), sph(0, 0, .22, .6, .45, .36, "#c8803a", main=True),
            sph(-.3, -.15, .15, .2, .25, .2, "#c8803a"), sph(.3, -.15, .15, .2, .25, .2, "#c8803a"),
            cyl(-.38, -.3, .14, .04, .04, .12, P["white"], rot=(90, 0, 0)),
            cyl(.38, -.3, .14, .04, .04, .12, P["white"], rot=(90, 0, 0))]


def b_steak(v):
    return [cyl(0, 0, .02, .8, .6, .04, P["white"]), rock(0, 0, .08, .5, .36, .1, P["choc"], main=True),
            box(-.05, -.02, .14, .4, .03, .01, P["black"], rot=(0, 0, 30)), sph(.28, .15, .08, .12, .12, .08, LEAF)]


def b_spaghetti(v):
    out = [cyl(0, 0, .02, .7, .7, .04, P["white"]), sph(0, 0, .1, .5, .5, .16, "#f0d880", main=True),
           sph(0, 0, .17, .3, .3, .08, P["red"])]
    out += [sph(-.1 + k * .1, -.05 + (k % 2) * .1, .2, .1, .1, .1, P["brown"]) for k in range(3)]
    return out


def b_sausage(v):
    return [cyl(0, -.06 + k * .12, .05, .1, .1, .5, "#b0583a", rot=(0, 90, 0), main=True) for k in range(2)]


def b_cotton_candy(v):
    c = {"blue": P["sky"]}.get(v, P["pink"])
    return [cyl(0, 0, .3, .05, .05, .6, P["white"]), sph(0, 0, .8, .55, .55, .6, c, main=True)]


def b_ice_pop(v):
    c = {"blue": P["sky"], "orange": P["orange"]}.get(v, P["red"])
    return [cyl(0, 0, .12, .05, .03, .25, P["tan"]), box(0, 0, .5, .22, .1, .5, c, main=True),
            sph(0, 0, .75, .22, .1, .1, c)]


def b_candy_apple(v):
    return [sph(0, 0, .2, .4, .4, .38, P["red"], main=True), cyl(0, 0, .55, .04, .04, .5, P["tan"])]


def b_gummy_bear(v):
    c = {"green": P["green"], "yellow": P["yellow"], "orange": P["orange"]}.get(v, P["red"])
    return [sph(0, 0, .25, .4, .3, .5, c, main=True), sph(0, 0, .62, .32, .28, .3, c),
            sph(-.12, 0, .78, .1, .1, .1, c), sph(.12, 0, .78, .1, .1, .1, c), sph(-.18, 0, .35, .14, .14, .2, c),
            sph(.18, 0, .35, .14, .14, .2, c), sph(-.1, 0, .06, .16, .16, .14, c), sph(.1, 0, .06, .16, .16, .14, c)]


def b_macaron(v):
    c = {"green": "#a8d890", "yellow": "#f8e08a", "blue": "#a8d0f0"}.get(v, P["pink_l"])
    return [cyl(0, 0, .06, .4, .4, .12, c, main=True), cyl(0, 0, .15, .36, .36, .06, P["cream"]),
            cyl(0, 0, .24, .4, .4, .12, c)]


def b_cinnamon_roll(v):
    return [cyl(0, 0, .1, .5, .5, .2, "#c88a4a", main=True), cyl(0, 0, .21, .4, .4, .02, P["white"]),
            cyl(0, 0, .22, .2, .2, .02, P["tan_d"])]


def b_cake_slice(v):
    c = {"choc": P["choc"], "strawberry": P["pink_l"]}.get(v, P["cream"])
    return [cyl(0, 0, .01, .6, .6, .02, P["white"]), box(0, 0, .12, .3, .45, .2, c, main=True),
            box(0, 0, .12, .31, .46, .03, P["pink"]), box(0, 0, .24, .31, .46, .04, P["white"]),
            sph(0, .1, .3, .08, .08, .08, P["red"])]



def b_pudding(v):
    """Turned out of a ribbed mould: wide and low, a flat top, sauce that runs down the ribs at uneven lengths."""
    body, rib, sauce, shine = ("#6e4430", "#7d5038", "#3c2018", "#8a5a44") if v == "chocolate" else \
        ("#f6dc8e", "#fae7a8", "#9a4a1c", "#d98a48")
    h, r0, r1, lean = .25, .235, .165, math.degrees(math.atan2(.07, .25))
    out = [cyl(0, 0, .015, .8, .8, .03, P["white"]), cyl(.01, -.02, .034, .62, .62, .012, sauce),
           cyl(0, 0, .035 + h / 2, 2 * r0, 2 * r0, h, body, main=True, top=[r1 / r0] * 2)]
    drips = (.11, .2, .07, .15, .09, .21, .08, .13, .18, .1)
    for i, d in enumerate(drips):
        a = math.radians(i * 36 + 18)
        x, y = math.cos(a), math.sin(a)
        mid = (r0 + r1) / 2
        out.append(cyl(mid * x, mid * y, .035 + h / 2, .13, .13, h + .01, rib, rot=(0, -lean, i * 36 + 18), main=True,
                       top=[.72, .72]))
        r = r1 + .07 * d / 2 / h + .045                       # the drip lies on its rib
        out.append(sph(r * x, r * y, .045 + h - d / 2, .055, .09, d + .07, sauce, rot=(0, -lean, i * 36 + 18)))
    out += [cyl(0, 0, .035 + h + .012, .43, .43, .036, sauce, top=[.9, .9]), box(-.1, -.1, .035 + h + .031, .12, .03, .004, shine, rot=(0, 0, -35))]
    return out + [sph(0, 0, .035 + h + .04, .17, .17, .07, "#fffaf0"), sph(0, 0, .035 + h + .09, .085, .085, .085, P["red"])]


def b_honey_jar(v):
    return [cyl(0, 0, .25, .45, .45, .5, P["gold"], main=True), cyl(0, 0, .55, .48, .48, .1, P["red"]),
            cyl(0, -.2, .25, .2, .02, .2, P["cream"])]


def b_jam_jar(v):
    c = {"orange": P["orange"]}.get(v, P["red_d"])
    return [cyl(0, 0, .22, .4, .4, .44, c, main=True), cyl(0, 0, .48, .44, .44, .08, P["white"]),
            cone(0, 0, .55, .5, .5, .1, "#e8a0a0")]


def b_salt_pepper(v):
    return [cyl(-.12, 0, .2, .16, .16, .4, P["white"], main=True), sph(-.12, 0, .42, .16, .16, .1, P["metal"]),
            cyl(.12, 0, .2, .16, .16, .4, P["dark"]), sph(.12, 0, .42, .16, .16, .1, P["metal"])]


def b_saucepan(v):
    c = {"red": P["red"], "copper": "#c87a4a"}.get(v, P["metal"])
    return [cyl(0, 0, .15, .5, .5, .3, c, main=True), box(.45, 0, .26, .45, .07, .05, P["black"])]


def b_stock_pot(v):
    return [cyl(0, 0, .3, .7, .7, .6, P["metal"], main=True), cyl(0, 0, .62, .72, .72, .04, P["grey"]),
            sph(0, 0, .66, .12, .12, .06, P["black"]), box(-.4, 0, .5, .1, .08, .06, P["black"]),
            box(.4, 0, .5, .1, .08, .06, P["black"])]


def b_wok(v):
    return [sph(0, 0, .12, .7, .7, .24, P["dark"], main=True), cyl(.5, 0, .2, .4, .06, .06, P["wood"],
                                                                   rot=(0, -15, 0)),
            sph(0, 0, .22, .4, .4, .08, "#d8a050"), sph(.1, .05, .26, .1, .1, .06, P["green"])]


def b_rolling_pin(v):
    return [cyl(0, 0, .08, .16, .16, .5, P["wood"], rot=(0, 90, 0), main=True),
            cyl(-.33, 0, .08, .08, .08, .16, P["wood_d"], rot=(0, 90, 0)),
            cyl(.33, 0, .08, .08, .08, .16, P["wood_d"], rot=(0, 90, 0))]


def b_mixing_bowl(v):
    c = {"blue": P["sky"], "red": P["red"]}.get(v, P["cream"])
    return [cyl(0, 0, .06, .3, .3, .12, c), cyl(0, 0, .2, .6, .6, .26, c, main=True),
            sph(0, 0, .3, .5, .5, .1, P["white"]), cyl(.15, 0, .42, .04, .04, .4, P["metal"], rot=(0, 20, 0))]


def b_whisk(v):
    return [cyl(0, 0, .15, .05, .05, .3, P["black"], main=True), sph(0, 0, .45, .16, .16, .35, P["metal"])]


def b_utensil_jar(v):
    return [cyl(0, 0, .2, .3, .3, .4, P["white"], main=True), box(-.06, 0, .55, .08, .02, .4, P["wood"],
                                                                  rot=(0, -10, 0)),
            sph(.06, 0, .7, .12, .04, .1, P["metal"]), cyl(.06, 0, .5, .03, .03, .35, P["metal"], rot=(0, 8, 0)),
            box(0, .05, .6, .06, .02, .4, P["black"])]


def b_oven_mitt(v):
    c = {"blue": P["blue"], "green": P["green"]}.get(v, P["red"])
    return [box(0, 0, .3, .3, .1, .55, c, main=True), sph(0, 0, .6, .3, .1, .2, c), sph(-.19, 0, .4, .12, .1, .22, c),
            box(0, 0, .04, .32, .11, .08, P["white"])]


def b_colander(v):
    out = [cyl(0, 0, .15, .6, .6, .3, P["red"], main=True), cyl(0, 0, .02, .3, .3, .04, P["red"])]
    out += [sph(.2 * (k - 1), -.3, .18, .04, .02, .04, P["white"]) for k in range(3)]
    return out


def b_plate_stack(v):
    return [cyl(0, 0, .02 + k * .035, .6, .6, .03, P["white"] if k % 2 == 0 else P["cream"], main=True)
            for k in range(6)]


def b_cutlery(v):
    return [box(-.1, 0, .01, .04, .5, .01, P["metal"], main=True), box(-.1, -.27, .01, .08, .1, .01, P["metal"]),
            box(.1, 0, .01, .04, .5, .01, P["metal"]), box(.1, -.27, .01, .07, .14, .01, P["metal"]),
            box(0, 0, .005, .3, .6, .01, P["red"])]


def b_chopsticks(v):
    return [box(-.03, 0, .02, .03, .6, .03, P["wood"], main=True), box(.03, 0, .02, .03, .6, .03, P["wood"]),
            box(0, .2, .01, .14, .06, .02, P["red"])]


def b_wine_glass(v):
    c = {"white": "#f0e8a0"}.get(v, "#8a1a3a")
    return [cyl(0, 0, .01, .24, .24, .02, P["glass"]), cyl(0, 0, .2, .04, .04, .4, P["glass"]),
            cone(0, 0, .48, .3, .3, .3, P["glass"], rot=(180, 0, 0)), cone(0, 0, .44, .22, .22, .16, c,
                                                                           rot=(180, 0, 0), main=True)]


def b_teacup(v):
    c = {"blue": P["sky"], "pink": P["pink_l"]}.get(v, P["white"])
    return [cyl(0, 0, .015, .4, .4, .03, c), cyl(0, 0, .14, .3, .3, .22, c, main=True),
            cyl(0, 0, .24, .26, .26, .02, P["tan_d"]), cyl(.2, 0, .14, .1, .1, .03, c, rot=(90, 0, 0))]


def b_paper_towel(v):
    return [cyl(0, 0, .02, .26, .26, .04, P["wood"]), cyl(0, 0, .25, .24, .24, .42, P["white"], main=True),
            cyl(0, 0, .3, .04, .04, .56, P["wood"])]


def b_dish_soap(v):
    return [cyl(0, 0, .2, .2, .14, .4, P["green"], main=True), cone(0, 0, .45, .12, .1, .1, P["green"]),
            box(.1, 0, .14, .14, .1, .08, P["yellow"])]


def b_takeout_box(v):
    return [box(0, 0, .2, .42, .34, .4, P["white"], main=True), box(0, -.1, .44, .42, .14, .04, P["white"], rot=(-25, 0, 0)),
            box(0, .1, .44, .42, .14, .04, P["white"], rot=(25, 0, 0)), cyl(0, 0, .55, .24, .02, .2, P["metal"],
                                                                              rot=(90, 0, 0)),
            box(0, -.172, .2, .16, .01, .14, P["red"])]



def b_pizza_box(v):
    return [box(0, 0, .04 + k * .085, .7, .7, .08, P["tan"], main=True) for k in range(3)] + \
        [box(0, -.352, .3, .3, .005, .05, P["red"])]


def b_boba_tea(v):
    c = {"taro": P["lilac"], "matcha": "#a8d08a"}.get(v, "#d8b890")
    return [cone(0, 0, .3, .32, .32, .6, P["glass"], rot=(180, 0, 0)), cone(0, 0, .28, .3, .3, .54, c,
                                                                            rot=(180, 0, 0), main=True),
            cyl(0, 0, .62, .34, .34, .04, P["white"]), cyl(.04, 0, .8, .05, .05, .4, P["pink"])] + \
        [sph(-.06 + k * .06, -.06, .08, .06, .06, .06, P["choc"]) for k in range(3)]


def b_hot_chocolate(v):
    return [cyl(0, 0, .2, .36, .36, .4, P["red"], main=True), cyl(0, 0, .41, .3, .3, .02, P["choc"]),
            sph(-.05, 0, .44, .1, .1, .07, P["white"]), sph(.06, .04, .44, .1, .1, .07, P["white"]),
            cyl(.22, 0, .22, .16, .16, .04, P["red"], rot=(90, 0, 0))]


def b_milkshake(v):
    c = {"choc": P["choc"], "vanilla": P["cream"]}.get(v, P["pink_l"])
    return _glass(c, .7, .32, P["white"], P["red"])(v) + [sph(0, 0, .82, .1, .1, .1, P["red"])]


def b_smoothie(v):
    c = {"green": "#8ac86a", "orange": P["orange"]}.get(v, "#d85a8a")
    return _glass(c, .6, .3, None, P["yellow"])(v) + [box(.14, 0, .62, .12, .03, .08, P["yellow"])]


B = {
    "orange": _round(P["orange"], leaf=LEAF), "lemon": _round(P["yellow"], 1.0, .8, .8, leaf=None),
    "lime": _round("#8ac84a", .8, .8, .75), "peach": _round("#f6a880", leaf=LEAF),
    "plum": _round(P["purple"], .9, .9, .9), "tomato": _round(P["red"], 1.0, 1.0, .85, stem=LEAF, leaf=LEAF),
    "pear": lambda v: [sph(0, 0, .35, .9, .9, .7, "#c8d860", main=True), sph(0, 0, .85, .55, .55, .6, "#c8d860"),
                       cyl(0, 0, 1.2, .05, .05, .2, P["wood_d"])],
    "pomegranate": _round(P["red_d"], 1.0, 1.0, .95, stem=P["red_d"]),
    "kiwi": lambda v: [sph(0, 0, .3, .8, .7, .6, P["brown"], main=True), cyl(.35, 0, .3, .5, .5, .04, "#8ac84a",
                                                                               rot=(0, 90, 0)),
                       cyl(.37, 0, .3, .12, .12, .04, P["cream"], rot=(0, 90, 0))],
    "mango": _round("#f2a640", 1.0, .75, .8, leaf=LEAF),
    "melon": _round("#d8e0a0", 1.0, 1.0, .9, stem=P["tan_d"]),
}

MORE = {
    "orange": _e("Orange", ["orange", "oranges", "tangerine", "mandarin"], .08, B["orange"], "Food", "scatter", "table",
                 (), ("juice", "cone", "traffic", "jacket", "shirt", "hair", "cat", "sky", "light")),
    "lemon": _e("Lemon", ["lemon", "lemons"], .08, B["lemon"], "Food", "scatter", "table", (), ("tree", "juice", "car")),
    "lime": _e("Lime", ["lime", "limes"], .06, B["lime"], "Food", "scatter", "table", (), ("stone", "light", "green")),
    "peach": _e("Peach", ["peach", "peaches", "apricot", "nectarine"], .08, B["peach"], "Food", "scatter", "table"),
    "plum": _e("Plum", ["plum", "plums"], .06, B["plum"], "Food", "scatter", "table"),
    "tomato": _e("Tomato", ["tomato", "tomatoes"], .08, B["tomato"], "Food", "scatter", "table", (),
                 ("sauce", "soup", "ketchup", "plant")),
    "pear": _e("Pear", ["pear", "pears"], .11, B["pear"], "Food", "scatter", "table"),
    "pomegranate": _e("Pomegranate", ["pomegranate"], .09, B["pomegranate"], "Food", "scatter", "table"),
    "kiwi": _e("Kiwi fruit", ["kiwi", "kiwi fruit"], .06, B["kiwi"], "Food", "scatter", "table", (), ("bird",)),
    "mango": _e("Mango", ["mango", "mangoes"], .1, B["mango"], "Food", "scatter", "table"),
    "melon": _e("Melon", ["melon", "honeydew", "cantaloupe"], .18, B["melon"], "Food", "scatter", "table"),
    "watermelon": _e("Watermelon", ["watermelon"], .3, b_watermelon, "Food", "scatter", "floor", (), ("slice",)),
    "watermelon_slice": _e("Watermelon slice", ["watermelon slice", "slice of watermelon"], .18, b_watermelon_slice,
                           "Food", "scatter", "table"),
    "pineapple": _e("Pineapple", ["pineapple"], .3, b_pineapple, "Food", "scatter", "table", (), ("pizza", "house")),
    "grapes": _e("Grapes", ["grapes", "bunch of grapes", "grape"], .2, b_grapes, "Food", "scatter", "table",
                 ("purple", "green"), ("vine", "juice", "wine")),
    "cherries": _e("Cherries", ["cherries", "cherry"], .07, b_cherries, "Food", "scatter", "table", (),
                   ("tree", "blossom", "cake", "pie")),
    "banana_bunch": _e("Bunch of bananas", ["bunch of bananas", "bananas"], .2, b_banana_bunch, "Food", "scatter",
                       "table"),
    "corn": _e("Corn cob", ["corn", "corn cob", "corn on the cob", "maize"], .25, b_corn, "Food", "scatter", "table", (),
               ("pop", "popcorn", "field", "flakes", "dog")),
    "broccoli": _e("Broccoli", ["broccoli"], .18, b_broccoli, "Food", "scatter", "table"),
    "carrot_bunch": _e("Bunch of carrots", ["bunch of carrots", "carrots"], .3, b_carrot_bunch, "Food", "scatter",
                       "table", (), ("cake",)),
    "eggplant": _e("Eggplant", ["eggplant", "aubergine"], .22, b_eggplant, "Food", "scatter", "table"),
    "bell_pepper": _e("Bell pepper", ["bell pepper", "pepper", "capsicum", "paprika"], .1, b_bell_pepper, "Food",
                      "scatter", "table", ("red", "green", "yellow"), ("mill", "salt", "spray", "chili", "shaker")),
    "chili": _e("Chili pepper", ["chili", "chili pepper", "chilli", "hot pepper", "jalapeno"], .08, b_chili, "Food",
                "scatter", "table", (), ("con", "sauce", "bowl")),
    "lettuce": _e("Lettuce", ["lettuce", "cabbage", "salad head"], .16, b_lettuce, "Food", "scatter", "table"),
    "mushroom_food": _e("Mushroom", ["button mushroom", "cooking mushroom", "champignon"], .06, b_mushroom_food,
                        "Food", "scatter", "table"),
    "potato": _e("Potato", ["potato", "potatoes"], .08, b_potato, "Food", "scatter", "table", (),
                 ("chips", "fries", "mashed", "couch", "sack", "salad")),
    "garlic": _e("Garlic", ["garlic", "garlic bulb"], .06, b_garlic, "Food", "scatter", "table", (), ("bread",)),
    "onion": _e("Onion", ["onion", "onions"], .08, b_onion, "Food", "scatter", "table", (), ("ring", "rings")),
    "cucumber": _e("Cucumber", ["cucumber", "pickle", "zucchini", "courgette"], .05, b_cucumber, "Food", "scatter",
                   "table", (), ("jar", "rick")),
    "coconut": _e("Coconut", ["coconut", "coconuts"], .13, b_coconut, "Food", "scatter", "table", (), ("tree", "palm")),
    "avocado": _e("Avocado", ["avocado", "avocados", "guacamole"], .1, b_avocado, "Food", "scatter", "table", (),
                  ("toast",)),
    "croissant": _e("Croissant", ["croissant", "croissants"], .06, b_croissant, "Food", "scatter", "table"),
    "baguette": _e("Baguette", ["baguette", "french bread", "loaf of french bread"], .07, b_baguette, "Food",
                   "scatter", "table"),
    "pretzel": _e("Pretzel", ["pretzel", "pretzels"], .03, b_pretzel, "Food", "scatter", "table"),
    "bagel": _e("Bagel", ["bagel", "bagels"], .04, b_bagel, "Food", "scatter", "table"),
    "muffin": _e("Muffin", ["muffin", "muffins", "blueberry muffin"], .09, b_muffin, "Food", "scatter", "table",
                 ("plain", "choc")),
    "pie": _e("Pie", ["pie", "apple pie", "cherry pie", "pumpkin pie", "tart"], .06, b_pie, "Food", "scatter", "table",
              (), ("chart", "pi", "eating", "magpie")),
    "pancakes": _e("Stack of pancakes", ["pancakes", "pancake", "stack of pancakes", "hotcakes"], .12, b_pancakes,
                   "Food", "scatter", "table"),
    "waffle": _e("Waffle", ["waffle", "waffles"], .04, b_waffle, "Food", "scatter", "table", (), ("iron", "cone")),
    "toast": _e("Toast", ["toast", "slice of toast", "slice of bread"], .12, b_toast, "Food", "scatter", "table", (),
                ("raise", "make a", "speech", "avocado")),
    "fried_egg": _e("Fried egg", ["fried egg", "sunny side up", "eggs and bacon"], .02, b_fried_egg, "Food",
                    "scatter", "table"),
    "bacon": _e("Bacon", ["bacon", "strips of bacon"], .02, b_bacon, "Food", "scatter", "table"),
    "sushi": _e("Sushi platter", ["sushi", "sushi platter", "nigiri", "sashimi"], .06, b_sushi, "Food", "scatter",
                "table", (), ("roll", "bar", "chef")),
    "sushi_roll": _e("Sushi roll", ["sushi roll", "maki", "maki roll"], .04, b_sushi_roll, "Food", "scatter", "table"),
    "onigiri": _e("Rice ball", ["onigiri", "rice ball"], .08, b_onigiri, "Food", "scatter", "table"),
    "ramen": _e("Bowl of ramen", ["ramen", "bowl of ramen", "noodle soup", "noodles", "bowl of noodles", "pho"], .2,
                b_ramen, "Food", "scatter", "table", (), ("instant", "cup", "pool")),
    "dumplings": _e("Dumplings", ["dumplings", "dim sum", "gyoza", "dumpling", "bao"], .1, b_dumplings, "Food",
                    "scatter", "table"),
    "taco": _e("Taco", ["taco", "tacos"], .1, b_taco, "Food", "scatter", "table", (), ("truck", "bell", "tuesday")),
    "burrito": _e("Burrito", ["burrito", "wrap", "burritos"], .07, b_burrito, "Food", "scatter", "table", (),
                  ("gift", "bubble", "plastic", "paper")),
    "nachos": _e("Nachos", ["nachos", "tortilla chips", "plate of nachos"], .08, b_nachos, "Food", "scatter", "table"),
    "drumstick": _e("Chicken drumstick", ["drumstick", "chicken leg", "chicken wing", "fried chicken",
                                          "turkey leg"], .07, b_drumstick, "Food", "scatter", "table", (), ("drum",)),
    "roast_chicken": _e("Roast chicken", ["roast chicken", "roast turkey", "thanksgiving turkey", "roast",
                                          "cooked turkey"], .22, b_roast_chicken, "Food", "scatter", "table"),
    "steak": _e("Steak", ["steak", "steak dinner", "meat", "beef"], .06, b_steak, "Food", "scatter", "table", (),
                ("ball", "house", "stake")),
    "spaghetti": _e("Spaghetti", ["spaghetti", "pasta", "plate of pasta", "spaghetti and meatballs", "meatballs"],
                    .08, b_spaghetti, "Food", "scatter", "table", (), ("code", "monster")),
    "sausage": _e("Sausages", ["sausage", "sausages", "bratwurst", "frankfurter"], .03, b_sausage, "Food", "scatter",
                  "table", (), ("dog", "roll")),
    "cotton_candy": _e("Cotton candy", ["cotton candy", "candy floss", "fairy floss"], .35, b_cotton_candy, "Candy",
                       "scatter", "table", ("pink", "blue")),
    "ice_pop": _e("Ice pop", ["ice pop", "popsicle", "ice lolly", "freeze pop"], .18, b_ice_pop, "Candy", "scatter",
                  "table", ("red", "blue", "orange")),
    "candy_apple": _e("Candy apple", ["candy apple", "toffee apple", "caramel apple"], .2, b_candy_apple, "Candy",
                      "scatter", "table"),
    "gummy_bear": _e("Gummy bear", ["gummy bear", "gummy bears", "gummies", "gummy", "jelly bear"], .1, b_gummy_bear,
                     "Candy", "scatter", "table", ("red", "green", "yellow", "orange")),
    "macaron": _e("Macaron", ["macaron", "macarons", "macaroon"], .04, b_macaron, "Food", "scatter", "table",
                  ("pink", "green", "yellow", "blue")),
    "cinnamon_roll": _e("Cinnamon roll", ["cinnamon roll", "cinnamon bun", "sticky bun"], .06, b_cinnamon_roll,
                        "Food", "scatter", "table"),
    "cake_slice": _e("Slice of cake", ["slice of cake", "cake slice", "piece of cake", "cheesecake"], .1, b_cake_slice,
                     "Food", "scatter", "table", ("vanilla", "choc", "strawberry")),
    "pudding": _e("Pudding", ["pudding", "flan", "custard", "jelly", "jello", "creme caramel"], .1, b_pudding, "Food",
                  "scatter", "table", ("caramel", "chocolate"), ("jellyfish", "bean")),
    "honey_jar": _e("Honey jar", ["honey", "honey jar", "jar of honey", "honey pot"], .12, b_honey_jar, "Kitchen",
                    "scatter", "table", (), ("bee", "badger")),
    "jam_jar": _e("Jam jar", ["jam", "jam jar", "jar of jam", "jelly jar", "marmalade", "preserves"], .12, b_jam_jar,
                  "Kitchen", "scatter", "table", ("red", "orange"), ("traffic", "session", "door")),
    "salt_pepper": _e("Salt and pepper", ["salt and pepper", "salt shaker", "pepper shaker", "salt", "shakers"], .1,
                      b_salt_pepper, "Kitchen", "scatter", "table", (), ("sea", "water", "lamp", "mine", "rock")),
    "saucepan": _e("Saucepan", ["saucepan", "sauce pan", "cooking pot"], .14, b_saucepan, "Kitchen", "scatter",
                   "table", ("metal", "red", "copper"), ("frying", "pan flute", "peter", "dust", "bed", "solar")),
    "stock_pot": _e("Stock pot", ["stock pot", "big pot", "soup pot", "pot of soup", "stew", "soup"], .3,
                    b_stock_pot, "Kitchen", "scatter", "table", (),
                    ("flower", "plant", "honey", "gold", "jack", "melting", "tea", "coffee", "luck")),
    "wok": _e("Wok", ["wok", "stir fry"], .12, b_wok, "Kitchen", "scatter", "table"),
    "rolling_pin": _e("Rolling pin", ["rolling pin"], .06, b_rolling_pin, "Kitchen", "scatter", "table"),
    "mixing_bowl": _e("Mixing bowl", ["mixing bowl", "batter", "cake batter", "dough"], .2, b_mixing_bowl, "Kitchen",
                      "scatter", "table", ("cream", "blue", "red")),
    "whisk": _e("Whisk", ["whisk", "egg beater"], .3, b_whisk, "Kitchen", "scatter", "table"),
    "utensil_jar": _e("Jar of kitchen utensils", ["utensils", "kitchen utensils", "spatula", "ladle", "wooden spoon",
                                                  "utensil holder"], .35, b_utensil_jar, "Kitchen", "scatter",
                      "table"),
    "oven_mitt": _e("Oven mitt", ["oven mitt", "oven glove", "pot holder"], .3, b_oven_mitt, "Kitchen", "scatter",
                    "table", ("red", "blue", "green")),
    "colander": _e("Colander", ["colander", "strainer", "sieve"], .14, b_colander, "Kitchen", "scatter", "table"),
    "plate_stack": _e("Stack of plates", ["stack of plates", "plates", "dishes", "pile of dishes", "dirty dishes"],
                      .1, b_plate_stack, "Kitchen", "scatter", "table", (), ("license", "satellite", "tectonic")),
    "cutlery": _e("Knife and fork", ["knife and fork", "cutlery", "silverware", "fork", "table setting"], .02,
                  b_cutlery, "Kitchen", "scatter", "table", (), ("road", "pitch", "tuning", "fork lift", "forklift")),
    "chopsticks": _e("Chopsticks", ["chopsticks"], .02, b_chopsticks, "Kitchen", "scatter", "table"),
    "wine_glass": _e("Wine glass", ["wine glass", "glass of wine", "wine"], .2, b_wine_glass, "Kitchen", "scatter",
                     "table", ("red", "white"), ("bottle", "cellar", "barrel", "grape", "rack")),
    "teacup": _e("Teacup", ["teacup", "tea cup", "cup of tea", "tea"], .08, b_teacup, "Kitchen", "scatter", "table",
                 ("white", "blue", "pink"), ("pot", "kettle", "party", "bag", "tree", "box", "leaves", "time")),
    "paper_towel": _e("Paper towel roll", ["paper towel", "paper towels", "kitchen roll", "paper towel roll"], .3,
                      b_paper_towel, "Kitchen", "scatter", "table"),
    "dish_soap": _e("Dish soap", ["dish soap", "washing up liquid", "dishwashing liquid", "sponge"], .2, b_dish_soap,
                    "Kitchen", "scatter", "table", (), ("bob", "cake")),
    "takeout_box": _e("Takeout box", ["takeout", "takeout box", "take away", "takeaway", "chinese food",
                                      "noodle box", "leftovers"], .14, b_takeout_box, "Food", "scatter", "table"),
    "pizza_box": _e("Pizza boxes", ["pizza box", "pizza boxes", "pizza delivery"], .26, b_pizza_box, "Food",
                    "scatter", "table"),
    "boba_tea": _e("Bubble tea", ["bubble tea", "boba", "boba tea", "milk tea", "pearl tea"], .2, b_boba_tea, "Food",
                   "scatter", "table", ("classic", "taro", "matcha")),
    "hot_chocolate": _e("Hot chocolate", ["hot chocolate", "cocoa", "hot cocoa", "mug of cocoa"], .12,
                        b_hot_chocolate, "Food", "scatter", "table"),
    "milkshake": _e("Milkshake", ["milkshake", "shake", "milk shake", "malt"], .25, b_milkshake, "Food", "scatter",
                    "table", ("strawberry", "choc", "vanilla"), ("hand", "earthquake", "protein")),
    "smoothie": _e("Smoothie", ["smoothie", "juice", "glass of juice", "orange juice", "lemonade"], .18, b_smoothie,
                   "Food", "scatter", "table", ("berry", "green", "orange"), ("box", "bottle", "carton")),
    "wine_bottle": _e("Wine bottle", ["wine bottle", "bottle of wine", "red wine", "white wine"], .32,
                      _bottle("#3a1a2a", P["red_d"], P["cream"], 1.0, .26, .09), "Kitchen", "scatter", "table"),
    "beer_bottle": _e("Beer bottle", ["beer bottle", "bottle of beer", "brown bottle"], .24,
                      _bottle("#6a3a1a", P["gold"], P["cream"], 1.0, .24, .09), "Kitchen", "scatter", "table"),
    "soda_bottle": _e("Soda bottle", ["soda bottle", "cola bottle", "bottle of soda", "pop bottle"], .3,
                      _bottle("#3a1a14", P["red"], P["red"], 1.0, .3, .1), "Kitchen", "scatter", "table"),
    "water_bottle": _e("Water bottle", ["water bottle", "bottle of water", "plastic bottle", "reusable bottle"], .25,
                       _bottle("#bfe6f5", P["blue"], P["sky"], 1.0, .28, .12), "Kitchen", "scatter", "table", (),
                       ("hot", "spray")),
    "milk_bottle": _e("Milk bottle", ["milk bottle", "bottle of milk", "milk"], .24,
                      _bottle(P["white"], P["blue"], P["sky"], 1.0, .32, .16), "Kitchen", "scatter", "table", (),
                      ("shake", "way", "tea", "carton", "chocolate")),
    "ketchup": _e("Ketchup", ["ketchup", "ketchup bottle", "tomato sauce", "catsup"], .2,
                  _bottle(P["red"], P["white"], P["white"], 1.0, .3, .12), "Kitchen", "scatter", "table"),
    "mustard": _e("Mustard", ["mustard", "mustard bottle"], .2, _bottle(P["yellow"], P["red"], P["white"], 1.0, .3, .1),
                  "Kitchen", "scatter", "table"),
    "hot_sauce": _e("Hot sauce", ["hot sauce", "chili sauce", "sriracha", "tabasco"], .18,
                    _bottle(P["red_d"], P["green"], P["cream"], 1.0, .26, .1), "Kitchen", "scatter", "table"),
    "olive_oil": _e("Olive oil", ["olive oil", "cooking oil", "oil bottle", "vinegar"], .3,
                    _bottle("#a8b03a", P["black"], P["cream"], 1.0, .24, .08), "Kitchen", "scatter", "table", (),
                    ("crude", "motor", "engine", "painting", "lamp")),
    "soy_sauce": _e("Soy sauce", ["soy sauce"], .18, _bottle(P["black"], P["red"], P["white"], 1.0, .28, .1), "Kitchen",
                    "scatter", "table"),
    "syrup": _e("Maple syrup", ["maple syrup", "syrup", "pancake syrup"], .22,
                _bottle("#a0541c", P["red"], P["cream"], 1.0, .3, .1), "Kitchen", "scatter", "table", (), ("cough",)),
    "juice_bottle": _e("Juice bottle", ["juice bottle", "bottle of juice", "orange juice bottle"], .26,
                       _bottle(P["orange"], P["green"], P["yellow"], 1.0, .3, .14), "Kitchen", "scatter", "table"),
    "cereal_box": _e("Cereal box", ["cereal", "cereal box", "box of cereal", "cornflakes", "breakfast cereal"], .3,
                     _pack(P["yellow"], .7, .25, 1.0, P["red"]), "Kitchen", "scatter", "table", (), ("killer",)),
    "milk_carton": _e("Milk carton", ["milk carton", "carton of milk", "carton"], .24,
                      _pack(P["white"], .4, .4, 1.0, P["sky"], P["white"]), "Kitchen", "scatter", "table", (),
                      ("egg", "juice", "cigarettes")),
    "juice_box": _e("Juice box", ["juice box", "juice carton", "orange juice carton"], .12,
                    lambda v: _pack(P["orange"], .5, .3, 1.0, P["green"])(v) + [cyl(.12, 0, 1.15, .04, .04, .35,
                                                                                    P["white"])],
                    "Kitchen", "scatter", "table"),
    "egg_carton": _e("Egg carton", ["egg carton", "eggs", "dozen eggs", "box of eggs"], .07,
                     lambda v: [box(0, 0, .1, 1.2, .5, .2, P["grey"], main=True)] +
                     [sph(-.45 + (k % 4) * .3, -.12 + (k // 4) * .24, .24, .2, .2, .22, P["cream"]) for k in range(8)],
                     "Kitchen", "scatter", "table", (), ("easter", "dragon", "golden")),
    "flour_sack": _e("Flour sack", ["flour", "flour sack", "bag of flour", "sugar bag", "sack of flour"], .35,
                     _bag(P["cream"], .5, .3, .7, P["tan"]), "Kitchen", "scatter", "floor"),
    "chips_bag": _e("Bag of chips", ["bag of chips", "chips", "crisps", "potato chips", "snack bag", "bag of crisps"],
                    .25, _bag(P["red"], .5, .14, .62, P["yellow"]), "Food", "scatter", "table",
                    (), ("fish and", "poker", "micro", "computer", "chocolate chip")),
    "candy_jar": _e("Jar of jelly beans", ["jar of sweets", "candy jar", "sweets jar", "jar of candy"],
                    .25, lambda v: [cyl(0, 0, .4, .6, .6, .8, P["glass"]), cyl(0, 0, .86, .5, .5, .1, P["red"])] +
                    [sph(-.15 + (k % 3) * .15, -.2 + (k // 3 % 2) * .05, .15 + (k // 6) * .18, .14, .14, .14,
                         (P["red"], P["yellow"], P["green"], P["pink"], P["orange"], P["purple"])[k % 6],
                         main=(k == 0)) for k in range(18)], "Candy", "scatter", "table"),
}

import stock_props as _stock  # noqa: E402
_stock.add_more(MORE, __name__)
