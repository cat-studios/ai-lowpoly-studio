"""Stock props, part 4: nature and outdoors - trees, plants, rocks, farm, playground, beach, snow, desert, water
(2026-12-05). Rules: stock_props.py's docstring. Loaded by stock_props._merge_more - import stock_props, not this.
"""
import math

from stock_props import P, _e, box, cone, cyl, pyr, rock, sph  # noqa: F401


def _c(v, opts, default):
    return opts.get(v, default)


def _ring(n, r, f):
    return [f(r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n), k) for k in range(n)]


# --------------------------------------------------------------------------- trees
def b_oak_tree(v):
    leaf = _c(v, {"autumn": P["orange"], "red": P["red"], "yellow": P["yellow"]}, P["green"])
    dark = _c(v, {"autumn": P["red_d"], "red": P["red_d"], "yellow": P["orange"]}, P["green_d"])
    return [cyl(0, 0, .9, .4, .4, 1.8, P["brown"]), cyl(.25, 0, 1.7, .14, .14, .7, P["brown"], rot=(0, 35, 0)),
            sph(0, 0, 2.7, 2.4, 2.2, 1.8, leaf, main=True), sph(.8, -.3, 2.3, 1.4, 1.3, 1.2, dark),
            sph(-.8, .2, 2.4, 1.5, 1.4, 1.2, dark), sph(.1, -.4, 3.3, 1.4, 1.3, 1.1, leaf, main=True)]


def b_birch_tree(v):
    out = [cyl(0, 0, 1.6, .22, .22, 3.2, P["white"])]
    out += [box(0, -.11, .5 + k * .5, .1, .01, .04, P["dark"], rot=(0, 15 * (-1) ** k, 0)) for k in range(6)]
    out += [sph(0, 0, 3.4, 1.4, 1.3, 1.6, "#9fd46a", main=True), sph(.5, -.2, 2.9, .9, .9, .9, P["green"]),
            sph(-.5, .1, 3.0, .9, .9, .9, P["green"])]
    return out


def b_willow(v):
    out = [cyl(0, 0, 1.0, .45, .45, 2.0, P["brown"]), sph(0, 0, 2.6, 2.6, 2.6, 1.4, P["green"], main=True)]
    out += _ring(10, 1.15, lambda x, y, k: box(x, y, 1.6, .35, .35, 1.6, P["green_d"] if k % 2 else P["green"],
                                               rot=(0, 0, k * 36)))
    return out


def b_cherry_tree(v):
    pink = _c(v, {"white": P["white"]}, P["pink_l"])
    return [cyl(0, 0, .9, .32, .32, 1.8, P["choc"]), cyl(-.3, 0, 1.6, .14, .14, .8, P["choc"], rot=(0, -40, 0)),
            cyl(.3, 0, 1.6, .14, .14, .8, P["choc"], rot=(0, 40, 0)), sph(0, 0, 2.5, 2.4, 2.0, 1.4, pink, main=True),
            sph(-.9, -.2, 2.2, 1.2, 1.1, 1.0, P["pink"]), sph(.9, .1, 2.3, 1.3, 1.1, 1.0, P["pink"]),
            sph(.2, -.4, 2.9, 1.1, 1.0, .9, pink, main=True)]


def b_pine_tree(v):
    c = _c(v, {"snowy": "#5a8a6a"}, P["green_d"])
    out = [cyl(0, 0, .4, .3, .3, .8, P["brown"])]
    for k, (z, w) in enumerate(((1.2, 2.2), (2.1, 1.7), (2.9, 1.2), (3.6, .7))):
        out.append(cone(0, 0, z, w, w, 1.2, c, main=True))
        if v == "snowy":
            out.append(cone(0, 0, z + .3, w * .55, w * .55, .6, P["white"]))
    return out


def b_fruit_tree(v):
    fruit = _c(v, {"orange": P["orange"], "lemon": P["yellow"], "pear": "#c8d84a"}, P["red"])
    out = [cyl(0, 0, .8, .3, .3, 1.6, P["brown"]), sph(0, 0, 2.3, 2.0, 1.9, 1.6, P["green"], main=True)]
    out += [sph(.75 * math.cos(a), -.75 * abs(math.sin(a)) - .1, 2.1 + .5 * math.sin(a * 2), .2, .2, .2, fruit)
            for a in (0.2, 1.0, 1.9, 2.6, 3.3, 4.4, 5.3)]
    return out


def b_dead_tree_stock(v):
    out = [cyl(0, 0, 1.0, .35, .35, 2.0, "#6a5a4a", main=True)]
    for a, z, t in ((0, 1.8, 40), (120, 1.5, 50), (240, 2.0, 35), (60, 2.3, 20)):
        out.append(cyl(.35 * math.cos(math.radians(a)), .35 * math.sin(math.radians(a)), z + .3, .1, .1, 1.0,
                       "#6a5a4a", rot=(0, t, a)))
    return out


def b_palm_tree(v):
    out = [cyl(.05 * k, 0, .35 + k * .6, .32 - k * .02, .32 - k * .02, .65, P["tan_d"], rot=(0, 4 * k, 0))
           for k in range(6)]
    out += [box(.3 + .9 * math.cos(math.radians(a)), .9 * math.sin(math.radians(a)), 3.4, 1.8, .45, .06, P["green"],
                rot=(0, 25, a), main=True) for a in range(0, 360, 60)]
    out += [sph(.35 + dx, dy, 3.3, .2, .2, .2, P["brown"]) for dx, dy in ((.1, 0), (-.08, .1), (0, -.12))]
    return out


# --------------------------------------------------------------------------- plants
def b_round_bush(v):
    c = _c(v, {"dark": P["green_d"]}, P["green"])
    return [sph(0, 0, .45, 1.2, 1.1, .9, c, main=True), sph(.5, -.1, .35, .7, .7, .6, P["green_d"]),
            sph(-.5, .1, .38, .7, .7, .6, P["green_d"])]


def b_flower_bush(v):
    f = _c(v, {"red": P["red"], "yellow": P["yellow"], "white": P["white"], "purple": P["lilac"]}, P["pink"])
    out = [sph(0, 0, .45, 1.2, 1.1, .9, P["green"]), sph(.45, -.1, .35, .7, .7, .6, P["green_d"])]
    out += [sph(.45 * math.cos(a), -.42 * abs(math.sin(a)) - .05, .4 + .35 * math.sin(a * 1.7) ** 2, .16, .1, .16, f,
                main=True) for a in (0.3, .9, 1.5, 2.1, 2.7, 3.4, 4.1, 4.9, 5.6)]
    return out


def b_hedge(v):
    return [box(0, 0, .5, 2.4, .7, 1.0, P["green_d"], main=True), box(0, 0, 1.02, 2.3, .6, .08, P["green"]),
            sph(-.8, -.36, .6, .4, .1, .4, P["green"]), sph(.5, -.36, .4, .4, .1, .4, P["green"])]


def b_tall_grass(v):
    c = _c(v, {"dry": "#c8b86a"}, P["green"])
    return [cone(-.2 + .1 * k, .05 * (k % 3 - 1), .3 + .05 * (k % 2), .08, .08, .6 + .1 * (k % 3), c,
                 rot=(0, 10 * (k - 2), 0), main=True) for k in range(5)]


def b_reeds(v):
    out = [cyl(-.2 + .1 * k, .03 * (k % 2), .6, .03, .03, 1.2 + .1 * (k % 3), P["green_d"], rot=(0, 5 * (k - 2), 0))
           for k in range(5)]
    out += [cyl(-.2 + .1 * k + .06 * (k - 2) * .5, .03 * (k % 2), 1.25 + .05 * (k % 3), .07, .07, .24, P["brown"],
                main=True) for k in (0, 2, 4)]
    return out


def b_fern(v):
    return _ring(7, .3, lambda x, y, k: box(x, y, .3, .7, .2, .03, P["green"] if k % 2 else P["green_d"],
                                            rot=(0, -35, math.degrees(math.atan2(y, x))), main=True)) + \
        [sph(0, 0, .1, .2, .2, .14, P["green_d"])]


def b_sunflower(v):
    out = [cyl(0, 0, .8, .05, .05, 1.6, P["green_d"]), box(.12, 0, .8, .28, .03, .14, P["green"], rot=(0, -30, 0)),
           box(-.12, 0, 1.1, .28, .03, .14, P["green"], rot=(0, 30, 0)),
           cyl(0, -.04, 1.7, .22, .22, .06, P["choc"], rot=(80, 0, 0))]
    out += _ring(10, .2, lambda x, z, k: box(x, -.03, 1.7 + z, .16, .02, .08, P["yellow"],
                                             rot=(0, -math.degrees(math.atan2(z, x)), 0), main=True))
    return out


def b_tulips(v):
    cols = [P["red"], P["yellow"], P["pink"], P["purple"], P["orange"]]
    out = [box(0, 0, .03, 1.0, .4, .06, P["choc"])]
    for k in range(7):
        x, y = -.42 + k * .14, .08 * ((k % 3) - 1)
        out += [cyl(x, y, .22, .02, .02, .36, P["green_d"]), sph(x, y, .44, .09, .09, .13, cols[k % 5], main=True)]
    return out


def b_lily_pads(v):
    out = [cyl(x, y, .01, d, d, .02, P["green"], main=True) for x, y, d in ((0, 0, .6), (.6, .3, .45),
                                                                           (-.5, .35, .4))]
    return out + [sph(.05, .05, .06, .14, .14, .1, P["pink"]), sph(.6, .3, .05, .1, .1, .08, P["white"])]


def b_mushroom_big(v):
    cap = _c(v, {"brown": P["brown"], "purple": P["purple"], "blue": P["blue"]}, P["red"])
    out = [cyl(0, 0, .4, .3, .3, .8, P["cream"]), sph(0, 0, .85, 1.0, 1.0, .6, cap, main=True)]
    out += [sph(.35 * math.cos(a), -.35 * abs(math.sin(a)) - .1, .98 + .05 * math.sin(a), .14, .14, .06, P["white"])
            for a in (0.4, 1.4, 2.4, 3.0)]
    return out + [sph(0, -.05, 1.15, .18, .18, .06, P["white"])]


def b_vegetable_patch(v):
    out = [box(0, 0, .1, 2.0, 1.2, .2, P["wood"], main=True), box(0, 0, .2, 1.9, 1.1, .04, P["choc"])]
    for k in range(4):
        x = -.7 + k * .47
        out += [cone(x, -.25, .32, .16, .16, .22, P["green"]), cone(x, .25, .32, .16, .16, .22, P["green"])]
        if k % 2:
            out += [sph(x, -.25, .24, .12, .12, .1, P["orange"])]
        else:
            out += [sph(x, .25, .28, .22, .22, .18, P["green_d"])]
    return out


def b_pumpkin_patch(v):
    return [box(0, 0, .02, 1.6, 1.0, .04, P["choc"])] + \
        [sph(x, y, .15, s, s, s * .75, P["orange"], main=True) for x, y, s in ((-.5, 0, .4), (.1, .2, .5),
                                                                                (.55, -.15, .35))] + \
        [cyl(x, y, .35, .04, .04, .1, P["green_d"]) for x, y in ((-.5, 0), (.1, .2), (.55, -.15))]


# --------------------------------------------------------------------------- rocks, wood
def b_boulder(v):
    c = _c(v, {"red": "#b8705a", "dark": P["grey_d"], "sand": P["tan"]}, P["grey"])
    return [rock(0, 0, .5, 1.6, 1.3, 1.0, c, main=True), rock(.7, -.3, .25, .6, .6, .5, c, main=True)]


def b_pebbles(v):
    return [rock(-.3 + .12 * k, .1 * ((k * 3) % 3 - 1), .04, .14 + .03 * (k % 3), .12, .08, [P["grey"], "#b8b0a0",
                                                                                         P["grey_d"]][k % 3],
                 main=True) for k in range(6)]


def b_log(v):
    return [cyl(0, 0, .25, .5, .5, 1.8, P["brown"], rot=(0, 90, 0), main=True),
            cyl(.91, 0, .25, .42, .42, .02, P["tan"], rot=(0, 90, 0)),
            cyl(-.91, 0, .25, .42, .42, .02, P["tan"], rot=(0, 90, 0)),
            sph(.3, -.2, .45, .16, .16, .1, P["green"])]


def b_stump(v):
    return [cyl(0, 0, .25, .7, .7, .5, P["brown"], main=True), cyl(0, 0, .51, .62, .62, .02, P["tan"]),
            cyl(0, 0, .52, .3, .3, .01, P["tan_d"]), sph(.3, -.2, .12, .2, .2, .2, P["green"]),
            cyl(-.15, -.3, .35, .1, .1, .03, P["red"]), cyl(-.15, -.3, .3, .03, .03, .1, P["cream"])]


def b_firewood(v):
    out = []
    for row, n in enumerate((3, 2, 1)):
        for k in range(n):
            out.append(cyl((k - (n - 1) / 2) * .26, 0, .12 + row * .22, .24, .24, .9, P["brown"], rot=(90, 0, 0),
                           main=True))
            out.append(cyl((k - (n - 1) / 2) * .26, -.46, .12 + row * .22, .2, .2, .01, P["tan"], rot=(90, 0, 0)))
    return out


def b_campfire_ring(v):
    out = _ring(8, .5, lambda x, y, k: rock(x, y, .1, .26, .22, .2, P["grey"]))
    out += [cyl(-.1, 0, .12, .1, .1, .7, P["brown"], rot=(0, 70, 30)), cyl(.1, 0, .12, .1, .1, .7, P["brown"],
                                                                         rot=(0, -70, -30)),
            cone(0, 0, .35, .4, .4, .5, P["orange"], glow=True), cone(0, -.05, .32, .24, .24, .34, P["yellow"],
                                                                      glow=True)]
    return out


# --------------------------------------------------------------------------- fences, farm, garden
def b_picket_fence(v):
    c = _c(v, {"wood": P["wood"]}, P["white"])
    out = [box(0, 0, .35, 2.0, .04, .08, c), box(0, 0, .75, 2.0, .04, .08, c)]
    for k in range(9):
        x = -.88 + k * .22
        out += [box(x, -.03, .5, .12, .03, .9, c, main=True), pyr(x, -.03, 1.0, .12, .03, .1, c)]
    return out


def b_wood_fence(v):
    out = [box(x, 0, .55, .14, .14, 1.1, P["wood_d"]) for x in (-1.0, 0, 1.0)]
    return out + [box(0, 0, z, 2.1, .06, .14, P["wood"], main=True) for z in (.35, .8)]


def b_garden_gate(v):
    return [box(-.7, 0, .7, .16, .16, 1.4, P["wood_d"]), box(.7, 0, .7, .16, .16, 1.4, P["wood_d"]),
            sph(-.7, 0, 1.45, .16, .16, .16, P["wood_d"]), sph(.7, 0, 1.45, .16, .16, .16, P["wood_d"])] + \
        [box(-.48 + k * .16, -.02, .6, .1, .03, 1.0, P["wood"], main=True) for k in range(7)] + \
        [box(0, -.04, z, 1.2, .03, .1, P["wood_d"]) for z in (.3, .9)] + [box(0, -.05, .6, 1.3, .03, .1,
                                                                              P["wood_d"], rot=(0, -26, 0))]


def b_signpost(v):
    return [cyl(0, 0, .9, .1, .1, 1.8, P["wood_d"]), box(.32, -.05, 1.55, .7, .05, .2, P["wood"], main=True),
            pyr(.7, -.05, 1.55, .2, .05, .2, P["wood"], rot=(0, 90, 0)),
            box(-.3, -.05, 1.25, .6, .05, .2, P["wood"], main=True),
            pyr(-.64, -.05, 1.25, .2, .05, .2, P["wood"], rot=(0, -90, 0))]


def b_well(v):
    out = [cyl(0, 0, .4, 1.2, 1.2, .8, "#a8a29a", main=True), cyl(0, 0, .81, .9, .9, .02, "#2a4a6a"),
           box(-.55, 0, 1.3, .1, .1, 1.1, P["wood_d"]), box(.55, 0, 1.3, .1, .1, 1.1, P["wood_d"]),
           pyr(0, 0, 2.05, 1.5, 1.2, .5, P["red_d"]), cyl(0, 0, 1.4, .1, .1, 1.0, P["wood"], rot=(0, 90, 0)),
           cyl(0, 0, 1.1, .02, .02, .5, P["tan"]), cyl(0, 0, .9, .2, .2, .2, P["wood"])]
    return out


def b_wheelbarrow(v):
    c = _c(v, {"green": P["green"], "blue": P["blue"]}, P["red"])
    return [box(0, 0, .5, .6, .9, .3, c, main=True, rot=(8, 0, 0)), box(0, 0, .55, .5, .8, .24, P["choc"]),
            cyl(0, -.55, .2, .4, .4, .08, P["black"], rot=(0, 90, 0)),
            box(-.22, .5, .55, .04, .9, .04, P["wood"], rot=(-15, 0, 0)), box(.22, .5, .55, .04, .9, .04, P["wood"],
                                                                             rot=(-15, 0, 0)),
            box(-.2, .2, .2, .04, .04, .4, P["metal"]), box(.2, .2, .2, .04, .04, .4, P["metal"])]


def b_hay_bale(v):
    return [box(0, 0, .3, 1.0, .6, .6, "#e8c870", main=True), box(-.25, -.302, .3, .04, .01, .6, "#b8984a"),
            box(.25, -.302, .3, .04, .01, .6, "#b8984a"), box(0, 0, .601, .9, .5, .01, "#f2d88a")]


def b_barn(v):
    c = _c(v, {"blue": P["blue"], "green": P["green_d"]}, P["red_d"])
    return [box(0, 0, 1.6, 4.0, 5.0, 3.2, c, main=True), pyr(0, 0, 4.0, 4.4, 5.4, 1.6, P["dark"]),
            box(0, -2.52, 1.2, 1.8, .04, 2.4, P["white"]), box(0, -2.55, 1.2, 1.6, .04, 2.2, c),
            box(0, -2.57, 1.2, 1.8, .03, .1, P["white"], rot=(0, 52, 0)),
            box(0, -2.57, 1.2, 1.8, .03, .1, P["white"], rot=(0, -52, 0)),
            box(0, -2.52, 3.3, .8, .04, .6, P["white"]), box(0, -2.55, 3.3, .6, .03, .45, P["dark"])]


def b_windmill(v):
    out = [cone(0, 0, 2.2, 2.0, 2.0, 4.4, P["white"], main=True), cone(0, 0, 4.7, 1.3, 1.3, .9, P["red_d"]),
           box(0, -.86, .7, .6, .04, 1.2, P["wood_d"]), cyl(0, -.7, 4.2, .2, .2, .4, P["dark"], rot=(90, 0, 0))]
    out += [box(1.2 * math.cos(math.radians(a)), -.95, 4.2 + 1.2 * math.sin(math.radians(a)), 2.4, .04, .5,
                P["wood"], rot=(0, -a, 0)) for a in (20, 110, 200, 290)]
    return out


def b_scarecrow(v):
    return [cyl(0, 0, .9, .08, .08, 1.8, P["wood_d"]), box(0, 0, 1.4, 1.4, .08, .08, P["wood_d"]),
            box(0, 0, 1.25, .5, .3, .6, P["blue"], main=True), box(-.45, 0, 1.4, .5, .2, .18, P["red"]),
            box(.45, 0, 1.4, .5, .2, .18, P["red"]), sph(0, 0, 1.8, .36, .32, .36, "#e8c870"),
            cyl(0, 0, 2.0, .6, .6, .04, P["tan_d"]), cone(0, 0, 2.12, .34, .34, .24, P["tan_d"]),
            box(-.08, -.16, 1.84, .05, .01, .05, P["black"]), box(.08, -.16, 1.84, .05, .01, .05, P["black"]),
            box(0, -.16, 1.72, .14, .01, .02, P["black"])]


def b_water_trough(v):
    return [box(0, 0, .3, 1.6, .6, .6, P["wood"], main=True), box(0, 0, .58, 1.5, .5, .04, "#5aa0d0"),
            box(-.7, 0, .15, .1, .6, .3, P["wood_d"]), box(.7, 0, .15, .1, .6, .3, P["wood_d"])]


def b_tractor(v):
    c = _c(v, {"red": P["red"], "blue": P["blue"]}, P["green"])
    return [box(0, -.3, .9, 1.0, 1.6, .7, c, main=True), box(0, .6, 1.5, 1.1, .9, 1.0, c, main=True),
            box(0, .6, 1.5, 1.0, .8, .8, "#bfe6f5"), box(0, .6, 2.05, 1.2, 1.0, .08, c, main=True),
            cyl(0, -.7, 1.5, .1, .1, .6, P["dark"]), cyl(-.65, .7, .7, 1.4, 1.4, .4, P["black"], rot=(0, 90, 0)),
            cyl(.65, .7, .7, 1.4, 1.4, .4, P["black"], rot=(0, 90, 0)), cyl(-.55, -.8, .4, .8, .8, .3, P["black"],
                                                                         rot=(0, 90, 0)),
            cyl(.55, -.8, .4, .8, .8, .3, P["black"], rot=(0, 90, 0)), cyl(-.65, .7, .7, .6, .6, .42, P["yellow"],
                                                                           rot=(0, 90, 0)),
            cyl(.65, .7, .7, .6, .6, .42, P["yellow"], rot=(0, 90, 0))]


def b_chicken_coop(v):
    return [box(0, 0, .9, 1.4, 1.0, .8, P["wood"], main=True), pyr(0, 0, 1.55, 1.6, 1.2, .5, P["red_d"]),
            box(0, -.51, .9, .4, .02, .5, P["dark"]), box(0, -.75, .3, .3, .7, .04, P["wood_d"], rot=(-40, 0, 0))] + \
        [box(sx * .6, sy * .4, .25, .1, .1, .5, P["wood_d"]) for sx in (-1, 1) for sy in (-1, 1)]


def b_beehive(v):
    out = [box(0, 0, .2, .6, .5, .4, P["wood_d"])]
    for k in range(3):
        out.append(box(0, 0, .48 + k * .26, .55, .48, .24, P["yellow"] if k % 2 else "#e8b83a", main=True))
    return out + [box(0, 0, 1.25, .66, .56, .08, P["white"]), box(0, -.25, .42, .2, .02, .04, P["dark"])]


def b_birdhouse(v):
    c = _c(v, {"blue": P["sky"], "red": P["red"], "yellow": P["yellow"]}, P["teal"])
    return [cyl(0, 0, .7, .06, .06, 1.4, P["wood_d"]), box(0, 0, 1.6, .36, .32, .4, c, main=True),
            pyr(0, 0, 1.92, .46, .4, .24, P["red_d"]), cyl(0, -.17, 1.64, .1, .1, .02, P["black"], rot=(90, 0, 0)),
            cyl(0, -.2, 1.52, .02, .02, .1, P["wood_d"], rot=(90, 0, 0))]


def b_bird_bath(v):
    return [cyl(0, 0, .04, .4, .4, .08, "#c8c0b4"), cyl(0, 0, .4, .14, .14, .7, "#c8c0b4"),
            cyl(0, 0, .8, .8, .8, .12, "#c8c0b4", main=True), cyl(0, 0, .85, .68, .68, .04, "#8fd4ee")]


def b_garden_gnome(v):
    hat = _c(v, {"blue": P["blue"], "green": P["green"]}, P["red"])
    return [cyl(0, 0, .12, .2, .2, .24, P["blue"]), sph(0, 0, .3, .2, .18, .14, P["skin"] if "skin" in P else
                                                     "#f2c8a0"),
            cone(0, -.06, .22, .16, .1, .16, P["white"], rot=(180, 0, 0)), cone(0, 0, .48, .2, .2, .3, hat,
                                                                                main=True),
            sph(0, -.1, .3, .05, .04, .05, P["pink"])]


def b_swing_set(v):
    c = _c(v, {"blue": P["blue"], "green": P["green"]}, P["red"])
    out = [box(0, 0, 2.0, 2.6, .1, .1, c, main=True)]
    out += [box(sx * 1.25, sy * .4, 1.0, .08, .08, 2.1, c, rot=(sy * 12, 0, 0), main=True)
            for sx in (-1, 1) for sy in (-1, 1)]
    for x in (-.55, .55):
        out += [cyl(x - .18, 0, 1.3, .015, .015, 1.4, P["grey"]), cyl(x + .18, 0, 1.3, .015, .015, 1.4, P["grey"]),
                box(x, 0, .58, .5, .2, .04, P["yellow"])]
    return out


def b_slide(v):
    c = _c(v, {"blue": P["blue"], "yellow": P["yellow"]}, P["red"])
    return [box(0, .6, .7, .7, .7, .06, P["wood"]), box(0, .6, 1.0, .7, .04, .6, c, main=True)] + \
        [cyl(sx * .32, .6 + sy * .32, .35, .06, .06, .7, P["grey_d"]) for sx in (-1, 1) for sy in (-1, 1)] + \
        [box(0, -.35, .37, .6, 1.6, .05, c, rot=(28, 0, 0), main=True), box(-.3, -.35, .44, .04, 1.6, .14, c,
                                                                            rot=(28, 0, 0)),
         box(.3, -.35, .44, .04, 1.6, .14, c, rot=(28, 0, 0))] + \
        [box(0, 1.0 + k * .02, .12 + k * .18, .5, .04, .04, P["grey"]) for k in range(4)]


def b_seesaw(v):
    c = _c(v, {"blue": P["blue"], "green": P["green"]}, P["yellow"])
    return [pyr(0, 0, .25, .3, .4, .5, P["grey_d"]), box(0, 0, .52, 2.6, .3, .06, c, main=True, rot=(0, 10, 0)),
            box(-1.1, 0, .45, .06, .3, .25, P["red"], rot=(0, 10, 0)), box(1.1, 0, .75, .06, .3, .25, P["red"],
                                                                           rot=(0, 10, 0))]


def b_sandbox(v):
    return [box(0, 0, .15, 1.8, 1.8, .3, P["wood"], main=True), box(0, 0, .26, 1.7, 1.7, .06, "#f2dca0"),
            cone(.3, .2, .38, .4, .4, .24, "#e8d090"), box(-.4, -.3, .34, .2, .14, .14, P["red"]),
            box(-.2, .3, .33, .26, .06, .03, P["blue"])]


def b_picnic_blanket(v):
    c = _c(v, {"blue": P["blue"], "green": P["green"]}, P["red"])
    out = [box(0, 0, .005, 1.8, 1.4, .01, P["white"])]
    out += [box(-.75 + k * .3, 0, .011, .15, 1.4, .006, c, main=True) for k in range(6)]
    out += [box(0, -.55 + k * .3, .012, 1.8, .15, .006, c, main=True) for k in range(5)]
    out += [box(.4, .2, .14, .44, .3, .26, P["tan_d"]), box(.4, .2, .32, .3, .04, .1, P["tan_d"]),
            cyl(-.3, -.1, .03, .26, .26, .02, P["white"]), sph(-.3, -.1, .07, .1, .1, .06, P["red"])]
    return out


def b_sleeping_bag(v):
    c = _c(v, {"blue": P["blue"], "red": P["red"]}, P["green"])
    return [box(0, 0, .1, .8, 2.0, .2, c, main=True), sph(0, .8, .14, .7, .4, .2, P["yellow"]),
            box(.38, 0, .1, .03, 1.8, .16, P["grey"])]


# --------------------------------------------------------------------------- beach, water
def b_beach_chair(v):
    c = _c(v, {"blue": P["blue"], "yellow": P["yellow"], "green": P["green"]}, P["red"])
    out = [box(0, 0, .25, .6, .8, .04, P["white"], rot=(0, 0, 0))]
    out += [box(-.24 + k * .16, 0, .26, .08, .78, .02, c if k % 2 else P["white"], main=True) for k in range(4)]
    out += [box(0, .5, .6, .6, .04, .7, c, rot=(-25, 0, 0), main=True)]
    out += [box(sx * .28, sy * .3, .12, .04, .04, .26, P["wood"]) for sx in (-1, 1) for sy in (-1, 1)]
    return out


def b_surfboard(v):
    c = _c(v, {"red": P["red"], "yellow": P["yellow"], "green": P["green"]}, P["sky"])
    return [sph(0, 0, .9, .5, .1, 1.8, c, main=True, rot=(0, 8, 0)), box(0, -.051, .9, .06, .01, 1.6, P["white"],
                                                                         rot=(0, 8, 0)),
            pyr(-.02, .05, .3, .05, .1, .2, P["dark"])]


def b_lifeguard_tower(v):
    out = [box(0, 0, 2.2, 1.6, 1.4, 1.0, P["white"], main=True), box(0, -.71, 2.2, 1.0, .02, .5, "#bfe6f5"),
           pyr(0, 0, 3.0, 2.0, 1.8, .6, P["red"]), box(0, -.72, 1.7, 1.2, .03, .2, P["red"]),
           box(0, -1.1, .85, .8, 1.6, .04, P["wood"], rot=(55, 0, 0))]
    out += [box(sx * .7, sy * .6, .85, .12, .12, 1.7, P["wood_d"]) for sx in (-1, 1) for sy in (-1, 1)]
    return out


def b_sandcastle(v):
    s = "#e8cc8a"
    return [box(0, 0, .15, 1.0, .8, .3, s, main=True), cyl(-.35, -.25, .45, .3, .3, .6, s),
            cyl(.35, -.25, .45, .3, .3, .6, s), cyl(0, .15, .55, .4, .4, .8, s),
            cone(-.35, -.25, .85, .32, .32, .2, s), cone(.35, -.25, .85, .32, .32, .2, s), cone(0, .15, 1.05, .42, .42,
                                                                                                .2, s),
            box(0, -.41, .14, .2, .02, .24, P["tan_d"]), box(0, .15, 1.3, .02, .02, .3, P["wood_d"]),
            box(.07, .15, 1.38, .14, .01, .1, P["red"])]


def b_beach_towel(v):
    c = _c(v, {"pink": P["pink"], "yellow": P["yellow"], "green": P["green"]}, P["blue"])
    out = [box(0, 0, .005, .9, 1.8, .01, P["white"])]
    out += [box(0, -.75 + k * .3, .012, .9, .15, .006, c, main=True) for k in range(6)]
    return out


def b_seashells(v):
    return [cone(-.1, 0, .03, .12, .1, .08, P["pink_l"], rot=(0, 90, 0), main=True),
            sph(.08, .04, .025, .1, .12, .04, P["white"]), pyr(0, -.08, .015, .1, .1, .03, P["orange"], rot=(0, 0, 36))]


def b_starfish(v):
    c = _c(v, {"red": P["red"], "pink": P["pink"]}, P["orange"])
    return [sph(0, 0, .02, .08, .08, .04, c, main=True)] + _ring(
        5, .07, lambda x, y, k: box(x, y, .02, .14, .05, .03, c, rot=(0, 0, math.degrees(math.atan2(y, x))),
                                    main=True))


def b_cooler_box(v):
    c = _c(v, {"red": P["red"], "green": P["green"]}, P["blue"])
    return [box(0, 0, .2, .6, .4, .4, c, main=True), box(0, 0, .43, .62, .42, .06, P["white"]),
            box(0, 0, .5, .34, .06, .04, P["white"])]


def b_tiki_hut(v):
    out = [pyr(0, 0, 2.7, 3.0, 3.0, 1.0, "#d8b870", rot=(0, 0, 45), main=True)]
    out += [cyl(sx * .9, sy * .9, 1.1, .16, .16, 2.2, P["wood_d"]) for sx in (-1, 1) for sy in (-1, 1)]
    out += [box(0, -.4, 1.0, 2.0, .6, .1, P["wood"]), box(0, -.4, .5, 2.0, .1, 1.0, P["wood_d"])]
    out += [cone(-.6 + k * .3, -1.0, 2.15, .12, .12, .4, "#c8a860", rot=(180, 0, 0)) for k in range(5)]
    return out


def b_rowboat(v):
    c = _c(v, {"red": P["red"], "blue": P["blue"], "green": P["green"]}, P["white"])
    return [box(0, .2, .3, 1.2, 2.4, .4, c, main=True), box(0, -1.0, .3, .85, .85, .4, c, rot=(0, 0, 45), main=True),
            box(0, .2, .36, 1.04, 2.24, .34, P["wood"]), box(0, -.85, .36, .6, .6, .34, P["wood"], rot=(0, 0, 45)),
            box(0, .5, .44, 1.1, .3, .05, P["wood_d"]), box(0, -.2, .44, 1.1, .3, .05, P["wood_d"]),
            box(-.72, .3, .55, .06, 1.6, .06, P["wood_d"], rot=(0, 0, 25)),
            box(.72, .3, .55, .06, 1.6, .06, P["wood_d"], rot=(0, 0, -25))]


def b_dock(v):
    out = [box(0, 0, .5, 2.0, 5.0, .1, P["wood"], main=True)]
    out += [box(0, -2.3 + k * .5, .555, 2.0, .02, .01, P["wood_d"]) for k in range(10)]
    out += [cyl(sx * .95, -2.3 + k * 1.5, .3, .16, .16, 1.2, P["wood_d"]) for sx in (-1, 1) for k in range(4)]
    return out


def b_lighthouse(v):
    out = [cone(0, 0, 3.0, 2.2, 2.2, 6.0, P["white"], main=True)]
    out += [cone(0, 0, .75 + k * 1.5, 2.3 - k * .3, 2.3 - k * .3, .5, P["red"]) for k in range(4)]
    out += [cyl(0, 0, 6.2, 1.2, 1.2, .3, P["dark"]), cyl(0, 0, 6.8, 1.0, 1.0, .9, P["glowy"], glow=True),
            cone(0, 0, 7.6, 1.3, 1.3, .7, P["red"]), box(0, -1.0, .6, .6, .1, 1.2, P["wood_d"])]
    return out


def b_buoy(v):
    c = _c(v, {"red": P["red"], "green": P["green"]}, P["orange"])
    return [cyl(0, 0, .3, .8, .8, .6, c, main=True), cone(0, 0, .9, .5, .5, .6, c, main=True),
            box(0, 0, .3, .82, .82, .1, P["white"]) | {"shape": "cylinder"}, sph(0, 0, 1.25, .15, .15, .15,
                                                                                 P["glowy"], glow=True)]


def b_pond(v):
    return [cyl(0, 0, .01, 3.0, 2.2, .02, "#5aa8d0", main=True), cyl(0, 0, .005, 3.3, 2.5, .01, P["tan"])] + \
        _ring(9, 1.55, lambda x, y, k: rock(x, y * .75, .05, .3, .25, .14, P["grey"])) + \
        [cyl(.6, .2, .025, .4, .4, .01, P["green"]), sph(.65, .2, .05, .1, .1, .06, P["pink"])]


def b_fountain(v):
    st = "#d8d0c4"
    return [cyl(0, 0, .25, 2.4, 2.4, .5, st, main=True), cyl(0, 0, .48, 2.1, 2.1, .04, "#8fd4ee"),
            cyl(0, 0, .9, .3, .3, .9, st), cyl(0, 0, 1.4, 1.1, 1.1, .2, st), cyl(0, 0, 1.52, .9, .9, .03, "#8fd4ee"),
            cyl(0, 0, 1.75, .15, .15, .5, st), sph(0, 0, 2.05, .3, .3, .4, "#bfe6f5", glow=True),
            cone(0, 0, 1.0, 1.6, 1.6, .9, "#bfe6f5", glow=False)]


# --------------------------------------------------------------------------- snow, desert
def b_sled(v):
    c = _c(v, {"blue": P["blue"], "wood": P["wood"]}, P["red"])
    return [box(0, 0, .25, .5, 1.1, .06, c, main=True), box(-.22, 0, .08, .04, 1.2, .04, P["metal"]),
            box(.22, 0, .08, .04, 1.2, .04, P["metal"]), box(-.22, -.62, .14, .04, .1, .15, P["metal"],
                                                             rot=(40, 0, 0)),
            box(.22, -.62, .14, .04, .1, .15, P["metal"], rot=(40, 0, 0))] + \
        [box(sx * .2, sy * .4, .16, .04, .04, .14, P["metal"]) for sx in (-1, 1) for sy in (-1, 1)]


def b_igloo(v):
    out = [sph(0, 0, 0, 3.0, 3.0, 3.0, "#f2f6fa", main=True, cut=True), cyl(0, -1.4, .5, 1.0, 1.2, 1.0, "#f2f6fa",
                                                                           rot=(90, 0, 0)),
           box(0, -2.0, .45, .6, .02, .8, P["navy"])]
    for k, z in enumerate((.35, .75, 1.1)):        # the snow-brick rings round the dome
        r = 2 * math.sqrt(max(.05, 1.5 ** 2 - z ** 2)) + .03
        out.append(cyl(0, 0, z, r, r, .03, "#c8d4e0"))
    return out


def b_ice_block(v):
    return [box(0, 0, .4, .9, .8, .8, "#bfe6f5", main=True, rot=(0, 0, 10)), box(.1, -.3, .7, .3, .01, .1, P["white"],
                                                                               glow=True)]


def b_skis(v):
    c = _c(v, {"blue": P["blue"], "yellow": P["yellow"]}, P["red"])
    return [box(-.1, 0, .85, .08, .04, 1.7, c, main=True, rot=(0, -5, 0)), box(.1, 0, .85, .08, .04, 1.7, c,
                                                                               main=True, rot=(0, 5, 0)),
            cyl(-.3, .1, .65, .02, .02, 1.3, P["metal"], rot=(0, -8, 0)), cyl(.3, .1, .65, .02, .02, 1.3, P["metal"],
                                                                          rot=(0, 8, 0))]


def b_snowy_rock(v):
    return [rock(0, 0, .4, 1.4, 1.1, .8, P["grey"], main=True), rock(0, 0, .72, 1.1, .9, .3, P["white"])]


def b_pyramid(v):
    s = "#e0c088"
    out = [pyr(0, 0, 2.5, 7.0, 7.0, 5.0, s, main=True)]
    out += [pyr(0, -.02, .25 + k * .9, 7.0 - k * 1.26, 7.02 - k * 1.26, .04, "#c8a870") for k in range(5)]
    return out + [box(0, -2.8, .6, .6, .4, 1.0, P["dark"], rot=(-35, 0, 0))]


def b_obelisk(v):
    return [box(0, 0, .15, 1.0, 1.0, .3, "#c8b88a"), box(0, 0, 2.1, .6, .6, 3.6, "#e0c088", main=True),
            pyr(0, 0, 4.1, .6, .6, .4, P["gold"])] + \
        [box(0, -.305, 1.2 + k * .5, .2, .01, .08, "#a8885a") for k in range(5)]


def b_sphinx(v):
    s = "#e0c088"
    return [box(0, 0, .4, 1.4, 3.4, .8, s, main=True), box(0, 1.1, 1.0, 1.4, 1.4, 1.2, s), box(0, -1.1, 1.0, 1.3,
                                                                                                 1.0, 1.0, s),
            box(0, -1.2, 1.8, .9, .8, .9, s, main=True), box(0, -1.0, 2.0, 1.5, .6, 1.2, "#3a6aa0"),
            box(0, -1.61, 1.85, .6, .02, .5, "#d0b078"), box(-.5, -2.2, .25, .4, 1.0, .5, s),
            box(.5, -2.2, .25, .4, 1.0, .5, s)]


def b_dune(v):
    return [sph(0, 0, 0, 6.0, 4.0, 2.4, "#e8cc8a", main=True, cut=True), sph(1.2, .6, 0, 3.0, 2.2, 1.6, "#d8b878",
                                                                            cut=True)]


def b_desert_skull(v):
    return [sph(0, 0, .2, .5, .7, .36, "#efe6d0", main=True), cone(-.4, -.1, .38, .1, .1, .5, "#efe6d0",
                                                                    rot=(0, -60, 0)),
            cone(.4, -.1, .38, .1, .1, .5, "#efe6d0", rot=(0, 60, 0)), sph(-.1, -.3, .24, .1, .04, .08, P["dark"]),
            sph(.1, -.3, .24, .1, .04, .08, P["dark"])]


def b_barrel_cactus(v):
    return [sph(0, 0, .3, .7, .7, .6, P["green"], main=True)] + \
        _ring(8, .34, lambda x, y, k: box(x, y, .3, .04, .04, .5, P["green_d"])) + \
        [sph(0, 0, .62, .2, .2, .12, P["pink"])]


def b_saguaro(v):
    return [cyl(0, 0, 1.4, .5, .5, 2.8, P["green"], main=True), sph(0, 0, 2.8, .5, .5, .3, P["green"]),
            cyl(.42, 0, 1.3, .3, .3, .3, P["green"], rot=(0, 90, 0)), cyl(.58, 0, 1.75, .3, .3, 1.0, P["green"]),
            sph(.58, 0, 2.25, .3, .3, .2, P["green"]), cyl(-.42, 0, 1.0, .3, .3, .3, P["green"], rot=(0, 90, 0)),
            cyl(-.58, 0, 1.35, .3, .3, .8, P["green"]), sph(-.58, 0, 1.75, .3, .3, .2, P["green"])]


# --------------------------------------------------------------------------- the catalogue
MORE = {
    "oak_tree": _e("Oak tree", ["oak tree", "oak", "big tree", "leafy tree", "autumn tree", "shade tree",
                                "maple tree"], 4.0, b_oak_tree, "Trees", "near", "floor", ("green", "autumn", "red",
                                                                                         "yellow"),
                   ("family", "christmas", "house", "palm", "pine", "money", "decision", "skill", "phone")),
    "birch_tree": _e("Birch tree", ["birch tree", "birch", "silver birch", "aspen"], 4.2, b_birch_tree, "Trees", "near"),
    "willow": _e("Willow tree", ["willow", "willow tree", "weeping willow"], 3.3, b_willow, "Trees", "near"),
    "cherry_tree": _e("Cherry blossom tree", ["cherry tree", "cherry blossom", "sakura", "blossom tree",
                                              "cherry blossom tree"], 3.6, b_cherry_tree, "Trees", "near", "floor",
                      ("pink", "white")),
    "pine_tree": _e("Pine tree", ["pine tree", "fir tree", "evergreen", "spruce", "conifer", "snowy pine"], 4.3,
                    b_pine_tree, "Trees", "near", "floor", ("green", "snowy"), ("cone", "needle", "apple")),
    "fruit_tree": _e("Fruit tree", ["fruit tree", "apple tree", "orange tree", "lemon tree", "pear tree"], 3.2,
                     b_fruit_tree, "Trees", "near", "floor", ("apple", "orange", "lemon", "pear")),
    "dead_tree_stock": _e("Bare tree", ["bare tree", "dead tree", "leafless tree", "spooky tree", "winter tree"], 3.0,
                          b_dead_tree_stock, "Trees", "near"),
    "palm_tree": _e("Palm tree", ["palm tree", "palm", "coconut tree", "coconut palm"], 3.7, b_palm_tree, "Trees",
                    "near", "floor", (), ("hand", "reading", "oil", "sunday", "face", "pilot", "facepalm")),
    "round_bush": _e("Bush", ["bush", "shrub", "round bush", "hedge bush", "topiary"], .95, b_round_bush, "Plants",
                     "near", "floor", ("green", "dark"), ("fire", "burning", "tucker", "beat", "baby")),
    "flower_bush": _e("Flower bush", ["flower bush", "flowering bush", "rose bush", "hydrangea", "azalea"], 1.0,
                      b_flower_bush, "Plants", "near", "floor", ("pink", "red", "yellow", "white", "purple")),
    "hedge": _e("Hedge", ["hedge", "hedgerow", "box hedge"], 1.06, b_hedge, "Plants", "near", "floor", (),
                ("fund", "hog", "hedgehog", "maze")),
    "tall_grass": _e("Tall grass", ["tall grass", "long grass", "grass tuft", "weeds", "grass"], .75, b_tall_grass,
                     "Plants", "scatter", "floor", ("green", "dry"), ("hopper", "snake", "touch", "roots", "field",
                                                                     "lawn", "mower", "skirt", "land")),
    "reeds": _e("Reeds", ["reeds", "cattails", "bulrushes", "rushes"], 1.4, b_reeds, "Plants", "near"),
    "fern": _e("Fern", ["fern", "ferns", "bracken", "jungle plant"], .55, b_fern, "Plants", "scatter"),
    "sunflower": _e("Sunflower", ["sunflower", "sun flower"], 1.85, b_sunflower, "Plants", "near", "floor", (),
                    ("seed", "seeds", "oil", "field")),
    "tulips": _e("Tulips", ["tulips", "tulip", "flowers", "flower patch", "daisies", "flowerbed of tulips"], .52,
                 b_tulips, "Plants", "scatter", "floor", (),
                 ("vase", "bouquet", "pot", "crown", "dress", "shop", "field", "power", "wild", "bunch")),
    "lily_pads": _e("Lily pads", ["lily pads", "lily pad", "water lily", "waterlily"], .1, b_lily_pads, "Plants",
                    "scatter"),
    "mushroom_big": _e("Giant mushroom", ["giant mushroom", "toadstool", "big mushroom", "magic mushroom",
                                          "fairy mushroom"], 1.2, b_mushroom_big, "Plants", "near", "floor",
                       ("red", "brown", "purple", "blue")),
    "vegetable_patch": _e("Vegetable patch", ["vegetable patch", "vegetable garden", "veggie patch", "garden bed",
                                              "allotment", "crops"], .5, b_vegetable_patch, "Farm", "near"),
    "pumpkin_patch": _e("Pumpkin patch", ["pumpkin patch", "pumpkins", "gourds"], .55, b_pumpkin_patch, "Farm",
                        "near", "floor", (), ("spice", "pie", "latte", "carved", "jack")),
    "boulder": _e("Boulder", ["boulder", "big rock", "large rock", "rock", "stone", "rocks"], 1.0, b_boulder, "Nature",
                  "near", "floor", ("grey", "red", "dark", "sand"),
                  ("music", "band", "star", "paper", "scissors", "pop", "kidney", "gall", "rolling", "the", "sling",
                   "lobster", "stepping", "gem", "moon", "space", "throwing", "pet", "age", "hard", "candy",
                   "stone age", "grave", "tomb", "key", "corner", "philosopher", "milestone", "rosetta", "stone wall",
                   "bed", "climbing")),
    "pebbles": _e("Pebbles", ["pebbles", "pebble", "small stones", "gravel"], .1, b_pebbles, "Nature", "scatter"),
    "log": _e("Log", ["log", "fallen log", "tree trunk", "timber"], .5, b_log, "Nature", "near", "floor", (),
              ("in", "book", "captain", "file", "data", "cabin", "blog", "web", "out", "chat", "activity",
               "log in", "error", "event")),
    "stump": _e("Tree stump", ["stump", "tree stump", "chopping block"], .55, b_stump, "Nature", "near"),
    "firewood": _e("Firewood", ["firewood", "log pile", "woodpile", "stack of logs", "wood pile"], .6, b_firewood,
                   "Nature", "near"),
    "campfire_ring": _e("Campfire", ["campfire", "camp fire", "bonfire", "fire pit", "firepit"], .6, b_campfire_ring,
                        "Nature", "near", "floor", (), ("story", "stories", "song", "songs")),
    "picket_fence": _e("Picket fence", ["picket fence", "white fence", "garden fence", "fence"], 1.05, b_picket_fence,
                       "Garden", "near", "floor", ("white", "wood"), ("electric", "sitting", "chain", "barbed", "laser",
                                                                      "sword", "fencing")),
    "wood_fence": _e("Wooden fence", ["wooden fence", "rail fence", "farm fence", "ranch fence"], 1.1, b_wood_fence,
                     "Garden", "near"),
    "garden_gate": _e("Garden gate", ["gate", "garden gate", "wooden gate", "farm gate"], 1.55, b_garden_gate,
                      "Garden", "near", "floor", (), ("water", "golden", "bill", "stargate", "star", "heaven", "pearly",
                                                     "airport", "logic", "time", "portal", "flood", "castle")),
    "signpost": _e("Signpost", ["signpost", "sign post", "direction sign", "wooden sign", "trail sign",
                                "fingerpost"], 1.85, b_signpost, "Garden", "near"),
    "well": _e("Wishing well", ["wishing well", "well", "water well", "stone well"], 2.3, b_well, "Garden", "near",
               "floor", (), ("being", "done", "known", "oil", "health", "wellness", "as", "very", "pretty", "so",
                             "hell", "inkwell", "gravity")),
    "wheelbarrow": _e("Wheelbarrow", ["wheelbarrow", "wheel barrow", "barrow"], .75, b_wheelbarrow, "Garden", "near",
                      "floor", ("red", "green", "blue")),
    "hay_bale": _e("Hay bale", ["hay bale", "hay", "haystack", "straw bale", "bale of hay"], .6, b_hay_bale, "Farm",
                   "near", "floor", (), ("fever", "needle")),
    "barn": _e("Barn", ["barn", "farmhouse barn", "red barn", "stable", "shed"], 4.8, b_barn, "Farm", "near", "floor",
               ("red", "blue", "green"), ("owl", "dance", "door", "swallow", "storming")),
    "windmill": _e("Windmill", ["windmill", "wind mill", "mill"], 5.1, b_windmill, "Farm", "near", "floor", (),
                   ("pepper", "saw", "paper", "flour", "water", "steel", "rumor", "rumour", "grist")),
    "scarecrow": _e("Scarecrow", ["scarecrow", "scare crow"], 2.25, b_scarecrow, "Farm", "near"),
    "water_trough": _e("Water trough", ["water trough", "trough", "feeding trough", "horse trough"], .6,
                       b_water_trough, "Farm", "near"),
    "tractor": _e("Tractor", ["tractor", "farm tractor"], 2.1, b_tractor, "Farm", "near", "floor",
                  ("green", "red", "blue"), ("beam", "toy")),
    "chicken_coop": _e("Chicken coop", ["chicken coop", "hen house", "henhouse", "coop", "chicken house"], 1.8,
                       b_chicken_coop, "Farm", "near"),
    "beehive": _e("Beehive", ["beehive", "bee hive", "hive", "bee box"], 1.3, b_beehive, "Farm", "near", "floor", (),
                  ("mind", "hairstyle", "hair")),
    "birdhouse": _e("Birdhouse", ["birdhouse", "bird house", "nest box", "bird feeder"], 2.04, b_birdhouse, "Garden",
                    "near", "floor", ("teal", "blue", "red", "yellow")),
    "bird_bath": _e("Bird bath", ["bird bath", "birdbath"], .9, b_bird_bath, "Garden", "near"),
    "garden_gnome": _e("Garden gnome", ["garden gnome", "gnome", "lawn gnome"], .65, b_garden_gnome, "Garden",
                       "scatter", "floor", ("red", "blue", "green")),
    "swing_set": _e("Swing set", ["swing set", "swings", "swing", "playground swing"], 2.1, b_swing_set, "Playground",
                    "near", "floor", ("red", "blue", "green"), ("mood", "golf", "music", "state", "dance", "porch",
                                                                "voter", "swinging")),
    "slide": _e("Playground slide", ["slide", "playground slide", "slippery slide", "water slide"], 1.35, b_slide,
                "Playground", "near", "floor", ("red", "blue", "yellow"),
                ("powerpoint", "presentation", "slideshow", "microscope", "land", "glass", "hair", "into", "dms",
                 "sliding", "door")),
    "seesaw": _e("Seesaw", ["seesaw", "see-saw", "teeter totter", "teeter-totter"], .85, b_seesaw, "Playground",
                 "near", "floor", ("yellow", "blue", "green")),
    "sandbox": _e("Sandbox", ["sandbox", "sandpit", "sand pit", "sand box"], .5, b_sandbox, "Playground", "near",
                  "floor", (), ("game", "mode", "testing", "video")),
    "picnic_blanket": _e("Picnic blanket", ["picnic blanket", "picnic", "picnic rug", "picnic basket"], .42,
                         b_picnic_blanket, "Garden", "near", "floor", ("red", "blue", "green"), ("table", "bench")),
    "sleeping_bag": _e("Sleeping bag", ["sleeping bag", "bedroll"], .22, b_sleeping_bag, "Nature", "near", "floor",
                       ("green", "blue", "red")),
    "beach_chair": _e("Beach chair", ["beach chair", "deck chair", "deckchair", "sun lounger", "lounger",
                                      "lawn chair"], .95, b_beach_chair, "Beach", "near", "floor",
                      ("red", "blue", "yellow", "green")),
    "surfboard": _e("Surfboard", ["surfboard", "surf board", "bodyboard", "boogie board"], 1.8, b_surfboard, "Beach",
                    "near", "floor", ("sky", "red", "yellow", "green")),
    "lifeguard_tower": _e("Lifeguard tower", ["lifeguard tower", "lifeguard stand", "lifeguard hut",
                                              "lookout tower"], 3.3, b_lifeguard_tower, "Beach", "near"),
    "sandcastle": _e("Sandcastle", ["sandcastle", "sand castle"], 1.45, b_sandcastle, "Beach", "near"),
    "beach_towel": _e("Beach towel", ["beach towel"], .02, b_beach_towel, "Beach", "near", "floor",
                      ("blue", "pink", "yellow", "green")),
    "seashells": _e("Seashells", ["seashells", "seashell", "shells", "shell", "sea shell"], .08, b_seashells, "Beach",
                    "scatter", "floor", (), ("turtle", "snail", "egg", "company", "oil", "gas", "game", "script",
                                             "artillery", "bullet", "shock", "hermit", "crab", "clam")),
    "starfish": _e("Starfish", ["starfish", "sea star"], .05, b_starfish, "Beach", "scatter", "floor",
                   ("orange", "red", "pink")),
    "cooler_box": _e("Cooler box", ["cooler", "cooler box", "cool box", "ice chest", "esky"], .53, b_cooler_box,
                     "Beach", "near", "floor", ("blue", "red", "green"), ("water", "air", "cpu", "fan", "liquid")),
    "tiki_hut": _e("Tiki hut", ["tiki hut", "beach hut", "tiki bar", "beach bar", "straw hut", "grass hut",
                                "cabana"], 3.2, b_tiki_hut, "Beach", "near"),
    "rowboat": _e("Rowboat", ["rowboat", "row boat", "rowing boat", "dinghy", "small boat", "boat", "canoe"], .9,
                  b_rowboat, "Water", "near", "floor", ("white", "red", "blue", "green"),
                  ("banana", "gravy", "pirate", "ship", "sail", "speed", "motor", "house", "show", "dream", "love",
                   "life", "steam", "fishing", "big", "cruise", "rescue", "submarine", "space", "toy", "paper",
                   "missed", "rocking", "same")),
    "dock": _e("Wooden dock", ["dock", "pier", "jetty", "boardwalk", "wharf"], .6, b_dock, "Water", "near"),
    "lighthouse": _e("Lighthouse", ["lighthouse", "light house", "beacon tower"], 7.9, b_lighthouse, "Water", "near"),
    "buoy": _e("Buoy", ["buoy", "marker buoy", "float"], 1.3, b_buoy, "Water", "near", "floor",
               ("orange", "red", "green"), ("root", "beer", "parade", "valve", "boat", "pool", "life", "ice", "cream")),
    "pond": _e("Pond", ["pond", "garden pond", "pool of water", "puddle", "lake", "small lake"], .1, b_pond, "Water",
               "near", "floor", (), ("skater", "skating", "life", "scum")),
    "fountain": _e("Fountain", ["fountain", "water fountain", "town fountain", "fountain of youth"], 2.25, b_fountain,
                   "Garden", "near", "floor", (), ("pen", "drinking", "soda", "chocolate")),
    "sled": _e("Sled", ["sled", "sledge", "toboggan", "sleigh"], .4, b_sled, "Snow", "near", "floor",
               ("red", "blue", "wood"), ("dog", "santa", "reindeer")),
    "igloo": _e("Igloo", ["igloo", "snow house", "snow hut", "ice house"], 1.6, b_igloo, "Snow", "near"),
    "ice_block": _e("Ice block", ["ice block", "block of ice", "ice cube", "frozen block", "iceberg"], .85, b_ice_block,
                    "Snow", "near", "floor", (), ("tray", "maker", "machine", "drink")),
    "skis": _e("Skis", ["skis", "ski", "ski poles", "snowboard"], 1.7, b_skis, "Snow", "near", "floor",
               ("red", "blue", "yellow"), ("lift", "resort", "slope", "jump", "mask", "jacket", "lodge")),
    "snowy_rock": _e("Snowy rock", ["snowy rock", "snow covered rock", "rock with snow"], .9, b_snowy_rock, "Snow",
                     "near"),
    "pyramid": _e("Pyramid", ["pyramid", "egyptian pyramid", "great pyramid", "pyramids"], 5.0, b_pyramid, "Desert",
                  "near", "floor", (), ("scheme", "food", "step", "mayan", "maya", "aztec", "glass", "head", "toy",
                                        "small", "chart", "diagram", "pyramid scheme", "triangle")),
    "obelisk": _e("Obelisk", ["obelisk", "monument", "stone pillar"], 4.3, b_obelisk, "Desert", "near"),
    "sphinx": _e("Sphinx", ["sphinx", "great sphinx", "lion statue"], 2.5, b_sphinx, "Desert", "near"),
    "dune": _e("Sand dune", ["sand dune", "dune", "dunes", "sand hill"], 1.6, b_dune, "Desert", "near", "floor", (),
               ("buggy", "movie", "film", "book", "worm")),
    "desert_skull": _e("Cow skull", ["cow skull", "bull skull", "desert skull", "animal skull", "horned skull"], .55,
                       b_desert_skull, "Desert", "scatter"),
    "barrel_cactus": _e("Barrel cactus", ["barrel cactus", "round cactus", "cactus ball"], .65, b_barrel_cactus,
                        "Desert", "scatter"),
    "saguaro": _e("Saguaro cactus", ["saguaro", "big cactus", "tall cactus", "saguaro cactus", "desert cactus"], 2.95,
                  b_saguaro, "Desert", "near"),
}

import stock_props as _stock  # noqa: E402
_stock.add_more(MORE, __name__)
