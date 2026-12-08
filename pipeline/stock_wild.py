"""Stock props, part 11: trees, flowers, rocks, caves, volcanoes, mountains, Japanese garden, garden tools, beach,
winter, camping, jungle (2026-12-08, the 1,000-prop round). Rules: stock_props.py's docstring.
"""
import math

from stock_props import P, _e, box, cone, cyl, pyr, rock, sph  # noqa: F401


def _c(v, opts, default):
    return opts.get(v, default)


BARK = "#7a5236"
STONE = "#9a978e"
LAVA = "#ff5a1a"


def _bush(col, dots, n=7):
    def b(v):
        out = [sph(0, 0, .35, 1.0, .9, .7, col, main=True), sph(-.3, -.1, .3, .6, .6, .5, col),
               sph(.3, -.1, .3, .6, .6, .5, col)]
        for k in range(n):
            a = k * 2.4
            out.append(sph(.4 * math.cos(a), -.35 + .1 * math.sin(a), .25 + (k % 3) * .17, .12, .08, .12, dots))
        return out
    return b


def _patch(cols, stem=P["green"], n=9, h=.45):
    def b(v):
        out = [cyl(0, 0, .02, 1.1, .8, .04, "#5a8a4a", main=True)]
        for k in range(n):
            x, y = -.4 + (k % 3) * .4 + (k // 3 % 2) * .15, -.25 + (k // 3) * .25
            hh = h * (.8 + (k % 3) * .15)
            out += [cyl(x, y, hh / 2, .03, .03, hh, stem), sph(x, y, hh, .16, .16, .12, cols[k % len(cols)])]
        return out
    return b


# --------------------------------------------------------------------------- trees and plants
def b_maple_tree(v):
    c = _c(v, {"red": "#c83a2a", "green": P["green_d"], "yellow": "#e8b83a"}, "#e0702a")
    return [cyl(0, 0, 1.2, .4, .4, 2.4, BARK), sph(0, 0, 3.2, 2.6, 2.4, 2.2, c, main=True),
            sph(-.9, -.2, 2.8, 1.5, 1.4, 1.3, c), sph(.9, .1, 2.9, 1.5, 1.4, 1.3, c), sph(0, 0, 4.1, 1.5, 1.4, 1.2, c),
            sph(.5, -.9, .05, .5, .4, .06, c), sph(-.7, -.6, .05, .4, .3, .06, c)]


def b_jungle_tree(v):
    out = [cyl(0, 0, 3.0, .7, .7, 6.0, "#6a5a3a"), cone(0, 0, .5, 1.8, 1.8, 1.0, "#6a5a3a")]
    out += [box(.6 * math.cos(a), .6 * math.sin(a), .5, 1.0, .12, .9, "#6a5a3a", rot=(0, 0, math.degrees(a)))
            for a in (0, 2.1, 4.2)]
    out += [sph(0, 0, 6.3, 4.0, 3.6, 1.6, "#2f7a3a", main=True), sph(-1.2, .3, 5.8, 2.4, 2.2, 1.2, "#3f8a45"),
            sph(1.3, -.2, 5.9, 2.4, 2.2, 1.2, "#3f8a45"), cyl(.4, -.3, 3.8, .06, .06, 4.0, P["green_d"]),
            cyl(-.5, -.2, 4.2, .06, .06, 3.2, P["green_d"])]
    return out


def b_bamboo(v):
    out = []
    for k in range(5):
        x, y, h = -.4 + k * .2, (k % 2) * .2 - .1, 3.0 + (k % 3) * .6
        out += [cyl(x, y, h / 2, .1, .1, h, "#8ac85a", main=(k == 0))]
        out += [cyl(x, y, .6 + j * .8, .12, .12, .05, "#6aa84a") for j in range(int(h / .8))]
        out += [sph(x + .15, y, h - .2, .4, .1, .12, P["green"], rot=(0, -30, 0))]
    return out


def b_baobab(v):
    return [cyl(0, 0, 2.0, 1.8, 1.8, 4.0, "#a8886a", main=True), cone(0, 0, .3, 2.4, 2.4, .6, "#a8886a")] + \
        [cyl(.8 * math.cos(a), .8 * math.sin(a), 4.4, .2, .2, 1.2, "#a8886a",
             rot=(math.degrees(math.sin(a)) * .4, -math.degrees(math.cos(a)) * .4, 0)) for a in (0, 1.6, 3.1, 4.7)] + \
        [sph(1.2 * math.cos(a), 1.2 * math.sin(a), 5.0, 1.1, 1.0, .6, P["green_d"]) for a in (0, 1.6, 3.1, 4.7)]


def b_acacia(v):
    return [cyl(0, 0, 1.5, .3, .3, 3.0, BARK), cyl(.5, 0, 3.1, .2, .2, 1.4, BARK, rot=(0, 30, 0)),
            cyl(-.5, 0, 3.1, .2, .2, 1.4, BARK, rot=(0, -30, 0)), cyl(0, 0, 3.9, 4.4, 3.4, .5, "#6a8a3a", main=True),
            cyl(0, 0, 4.1, 3.2, 2.6, .3, "#7a9a4a")]


def b_cypress(v):
    return [cyl(0, 0, .3, .3, .3, .6, BARK), sph(0, 0, 2.6, 1.2, 1.2, 4.6, "#2f6a3a", main=True),
            cone(0, 0, 4.9, .7, .7, .8, "#2f6a3a")]


def b_bonsai(v):
    return [box(0, 0, .08, .7, .45, .16, P["blue_d"]), box(0, 0, .17, .64, .4, .02, P["tan_d"]),
            cyl(-.05, 0, .35, .1, .1, .35, BARK, rot=(0, -20, 0)), cyl(.1, 0, .55, .07, .07, .3, BARK, rot=(0, 40, 0)),
            sph(-.2, 0, .62, .4, .3, .2, P["green_d"], main=True), sph(.25, 0, .72, .35, .3, .18, P["green_d"]),
            sph(0, 0, .82, .3, .25, .16, P["green"])]


def b_banana_plant(v):
    out = [cyl(0, 0, 1.0, .3, .3, 2.0, "#8a9a4a", main=True)]
    out += [sph(1.0 * math.cos(a), 1.0 * math.sin(a), 2.0, 1.8, .5, .2, P["green"],
                rot=(0, -20, math.degrees(a))) for a in (0, 1.3, 2.6, 3.9, 5.2)]
    return out + [sph(.25, -.1, 1.5, .3, .3, .5, P["yellow"])]


def b_hanging_vines(v):
    out = [box(0, 0, 2.4, 3.0, .3, .2, "#3f8a45", main=True)]
    for k in range(9):
        x, h = -1.3 + k * .33, 1.0 + (k * 37 % 10) / 10
        out += [cyl(x, 0, 2.3 - h / 2, .04, .04, h, P["green_d"])]
        out += [sph(x + .06, -.03, 2.3 - j * .3, .16, .06, .1, P["green"]) for j in range(int(h / .3))]
    return out


def b_giant_leaf(v):
    return [cyl(0, 0, .6, .06, .06, 1.2, "#5a8a3a"), sph(.4, 0, 1.4, 1.6, .1, 1.0, "#3fa04a", main=True,
                                                         rot=(0, -40, 0)),
            box(.4, -.04, 1.4, 1.4, .01, .03, "#8ad070", rot=(0, -40, 0))]


def b_tropical_flower(v):
    c = _c(v, {"pink": P["pink"], "orange": P["orange"]}, P["red"])
    out = [cyl(0, 0, .5, .05, .05, 1.0, P["green_d"]), sph(.3, 0, .4, .6, .08, .2, P["green"], rot=(0, -30, 0)),
           sph(-.3, 0, .5, .6, .08, .2, P["green"], rot=(0, 30, 0))]
    out += [sph(.18 * math.cos(a), .18 * math.sin(a), 1.05, .3, .14, .08, c, main=True, rot=(0, 0, math.degrees(a)))
            for a in (0, 1.25, 2.5, 3.75, 5.0)]
    return out + [cyl(0, 0, 1.15, .04, .04, .3, P["yellow"], rot=(0, 20, 0))]


def b_mossy_log(v):
    return [cyl(0, 0, .35, .7, .7, 3.0, BARK, rot=(0, 90, 10), main=True), cyl(1.5, .26, .39, .6, .6, .02, "#c8a878",
                                                                              rot=(0, 90, 10)),
            sph(-.3, 0, .66, 1.6, .6, .2, "#5a9a3a"), sph(.8, -.2, .5, .3, .2, .3, P["red"]),
            cyl(.8, -.2, .35, .08, .08, .2, P["cream"]), sph(-.9, .3, .3, .6, .3, .3, P["fern"] if "fern" in P else
                                                             P["green"])]


def b_rock_pile(v):
    c = _c(v, {"dark": "#6a6a70", "sand": "#c8b088", "red": "#a8644a"}, STONE)
    return [rock(0, 0, .4, 1.6, 1.3, .8, c, main=True), rock(.8, -.3, .3, .9, .8, .6, c), rock(-.8, .1, .25, .8, .7, .5, c),
            rock(.2, -.7, .15, .5, .4, .3, c), rock(-.2, .2, .9, .7, .6, .5, c)]


def b_crystal_cluster(v):
    c = _c(v, {"blue": "#7ad0ff", "green": "#7affb0", "pink": "#ff8ad0"}, "#b08aff")
    out = [rock(0, 0, .15, 1.0, .8, .3, "#5a5060")]
    for k, (x, y, h, a) in enumerate(((0, 0, 1.4, 0), (-.3, .1, .9, -25), (.3, -.1, 1.0, 22), (.1, .25, .7, 10),
                                      (-.15, -.25, .6, -10))):
        out += [cyl(x, y, .2 + h / 2, .22, .22, h, c, glow=True, main=(k == 0), rot=(0, a, 0)),
                cone(x + math.sin(math.radians(a)) * h / 2, y, .2 + h + .1, .22, .22, .25, c, glow=True,
                     rot=(0, a, 0))]
    return out


def b_geode(v):
    c = _c(v, {"blue": "#7ad0ff", "green": "#7affb0"}, "#b08aff")
    return [sph(0, 0, .35, .8, .7, .7, "#8a8070", main=True), cyl(0, -.32, .38, .6, .6, .04, P["white"],
                                                                  rot=(90, 0, 0)),
            cyl(0, -.34, .38, .48, .48, .04, c, rot=(90, 0, 0), glow=True)] + \
        [pyr(.12 * math.cos(a), -.36, .38 + .12 * math.sin(a), .1, .06, .1, P["white"], rot=(90, 0, 0))
         for a in (0, 1.6, 3.1, 4.7)]


def b_stalagmite(v):
    return [cone(0, 0, 1.0, .9, .9, 2.0, "#a8a090", main=True), cone(.5, .1, .5, .5, .5, 1.0, "#9a9282"),
            cone(-.4, -.1, .4, .4, .4, .8, "#a8a090"), rock(0, 0, .1, 1.4, 1.2, .2, "#8a8274")]


def b_waterfall(v):
    out = [rock(0, .3, 2.2, 3.0, 1.2, 4.4, STONE, main=True), rock(-1.3, .1, 1.4, 1.2, 1.0, 2.8, "#8a877e"),
           rock(1.3, .1, 1.2, 1.2, 1.0, 2.4, "#8a877e"), box(0, -.32, 2.0, 1.0, .1, 4.0, "#8fd8ff", glow=True),
           box(0, -.36, 2.0, .3, .02, 3.8, P["white"], glow=True), cyl(0, -.9, .05, 2.6, 1.6, .1, "#5ab0e0")]
    return out + [sph(-.4 + k * .4, -.6, .15, .4, .3, .2, P["white"]) for k in range(3)]


def b_lava_pool(v):
    return [cyl(0, 0, .04, 2.6, 2.0, .08, LAVA, glow=True, main=True), cyl(0, 0, .06, 1.6, 1.2, .06, "#ffc040",
                                                                           glow=True),
            rock(-1.4, .2, .2, .8, .6, .4, "#3a3238"), rock(1.3, -.4, .15, .6, .5, .3, "#3a3238"),
            rock(.2, .9, .2, .8, .5, .4, "#3a3238"), sph(.4, -.2, .12, .2, .2, .1, LAVA, glow=True)]


def b_lava_rock(v):
    return [rock(0, 0, .45, 1.4, 1.2, .9, "#3a3238", main=True), box(0, -.4, .45, .9, .02, .05, LAVA, glow=True,
                                                                    rot=(0, 30, 0)),
            box(.2, -.42, .3, .6, .02, .04, LAVA, glow=True, rot=(0, -20, 0))]


def b_volcano(v):
    return [cone(0, 0, 4.0, 14.0, 14.0, 8.0, "#5a4a44", main=True), cyl(0, 0, 8.0, 4.2, 4.2, .4, "#3a3238"),
            cyl(0, 0, 8.05, 3.4, 3.4, .4, LAVA, glow=True), box(0, -3.2, 5.0, .6, .3, 6.0, LAVA, glow=True,
                                                                rot=(-55, 0, 0)),
            sph(0, 0, 9.5, 3.0, 3.0, 2.0, "#8a8088"), sph(.8, .4, 11.0, 2.4, 2.4, 1.6, "#a8a0a8")]


def b_mountain(v):
    snow = v != "green"
    out = [cone(0, 0, 6.0, 18.0, 14.0, 12.0, "#7a8a9a" if snow else "#5a8a4a", main=True),
           cone(-5.0, 2.0, 4.0, 11.0, 9.0, 8.0, "#6a7a8a" if snow else "#4a7a3a")]
    if snow:
        out += [cone(0, 0, 10.5, 6.3, 4.9, 3.0, P["white"]), cone(-5.0, 2.0, 7.0, 3.6, 3.0, 2.0, P["white"])]
    return out


def b_cairn(v):
    return [rock(0, 0, .12 + k * .2 - k * k * .005, .8 - k * .12, .7 - k * .1, .22, (STONE, "#8a877e")[k % 2],
                 main=(k == 0)) for k in range(5)]


def b_zen_sand(v):
    out = [box(0, 0, .05, 3.0, 2.0, .1, "#ece4d0", main=True), box(0, 0, .06, 3.1, 2.1, .08, P["wood_d"])]
    out += [box(0, -.8 + k * .2, .105, 2.9, .04, .01, "#d8cfb8") for k in range(9)]
    return out + [rock(.6, .1, .3, .7, .5, .5, STONE), rock(-.8, -.2, .2, .4, .35, .3, "#8a877e")]


def b_stone_lantern(v):
    return [box(0, 0, .1, .6, .6, .2, STONE), cyl(0, 0, .55, .26, .26, .7, STONE, main=True),
            box(0, 0, 1.0, .6, .6, .2, STONE), box(0, 0, 1.25, .44, .44, .3, STONE),
            box(0, -.23, 1.25, .2, .02, .16, P["glowy"], glow=True), pyr(0, 0, 1.55, .9, .9, .35, "#8a877e"),
            sph(0, 0, 1.78, .14, .14, .14, STONE)]


def b_koi_pond(v):
    out = [cyl(0, 0, .03, 3.0, 2.2, .06, "#3a7ab0", main=True)]
    out += [rock(1.4 * math.cos(a), 1.0 * math.sin(a), .1, .5, .4, .25, STONE) for a in [k * .63 for k in range(10)]]
    out += [sph(-.4, .2, .07, .3, .12, .04, P["orange"]), sph(.3, -.2, .07, .3, .12, .04, P["white"],
                                                              rot=(0, 0, 40)),
            sph(.4, -.26, .075, .1, .06, .02, P["orange"]), cyl(-.6, -.4, .07, .4, .4, .02, "#5aa84a"),
            cyl(.7, .4, .07, .34, .34, .02, "#5aa84a")]
    return out


def b_arched_bridge(v):
    c = _c(v, {"wood": P["wood"], "stone": STONE}, P["red"])
    out = []
    for k in range(9):
        a = (k - 4) / 4 * .6
        out.append(box(math.sin(a) * 2.0, 0, math.cos(a) * 1.6 - 1.0, .5, 1.4, .1, P["wood"], rot=(0, math.degrees(a),
                                                                                                    0)))
    out += [box(x, y, .9, .08, .08, .8 if abs(x) < 1 else .6, c, main=(x == 0)) for x in (-1.6, -.8, 0, .8, 1.6)
            for y in (-.7, .7)]
    return out + [box(0, y, 1.2, 3.4, .06, .06, c) for y in (-.7, .7)]


def b_stepping_stones(v):
    return [cyl(-.6 + k * .4, -.6 + k * .4 * (1 if k % 2 else .7), .04, .5, .45, .08, STONE, main=(k == 0))
            for k in range(4)]


def b_bamboo_fence(v):
    out = [cyl(-1.4 + k * .2, 0, .8, .1, .1, 1.6 - (k % 2) * .1, "#c8b070", main=(k == 0)) for k in range(15)]
    return out + [cyl(0, -.07, z, .05, .05, 3.0, P["wood_d"], rot=(0, 90, 0)) for z in (.4, 1.2)]


# --------------------------------------------------------------------------- garden
def b_trellis_arch(v):
    out = [box(-.8, 0, 1.1, .1, .4, 2.2, P["white"]), box(.8, 0, 1.1, .1, .4, 2.2, P["white"])]
    out += [box(math.sin(a) * .8, 0, 2.2 + math.cos(a) * .4 - .4, .3, .4, .08, P["white"], rot=(0, math.degrees(a), 0))
            for a in (-1.2, -.6, 0, .6, 1.2)]
    out += [sph(-.8, -.2, .5 + k * .4, .3, .2, .3, P["green"], main=(k == 0)) for k in range(5)]
    out += [sph(.8, -.2, .3 + k * .4, .3, .2, .3, P["green"]) for k in range(5)]
    return out + [sph(-.85 + k * .35, -.25, 1.4 + (k % 2) * .5, .12, .1, .12, P["pink"]) for k in range(6)]


def b_hose_reel(v):
    return [box(-.25, 0, .3, .05, .4, .6, P["green_d"]), box(.25, 0, .3, .05, .4, .6, P["green_d"]),
            cyl(0, 0, .35, .5, .5, .45, P["green"], rot=(0, 90, 0), main=True), cyl(0, 0, .35, .2, .2, .5, P["yellow"],
                                                                                   rot=(0, 90, 0)),
            cyl(.4, -.3, .04, .08, .08, .6, P["green"], rot=(0, 90, 30))]


def b_rake(v):
    out = [cyl(0, 0, .85, .04, .04, 1.6, P["wood"], main=True, rot=(0, 10, 0)), box(-.14, 0, .07, .4, .06, .04, P["metal"])]
    return out + [box(-.3 + k * .08, -.03, .02, .02, .02, .1, P["metal"]) for k in range(5)]


def b_shovel(v):
    return [cyl(0, 0, .75, .05, .05, 1.0, P["wood"], main=True), box(0, 0, 1.3, .2, .05, .06, P["black"]),
            pyr(0, 0, .12, .28, .04, .4, P["metal"], rot=(180, 0, 0)), box(0, 0, .25, .28, .04, .12, P["metal"])]


def b_lawn_mower(v):
    c = _c(v, {"green": P["green"], "orange": P["orange"]}, P["red"])
    return [box(0, 0, .3, .6, .7, .3, c, main=True), cyl(0, 0, .5, .3, .3, .2, P["black"]),
            box(0, .55, .7, .5, .05, .05, P["black"]), cyl(-.22, .45, .5, .04, .04, .7, P["black"], rot=(40, 0, 0)),
            cyl(.22, .45, .5, .04, .04, .7, P["black"], rot=(40, 0, 0)), box(0, .5, .35, .4, .3, .3, P["grey_d"])] + \
        [cyl(x, y, .1, .2, .2, .06, P["black"], rot=(0, 90, 0)) for x in (-.32, .32) for y in (-.28, .28)]


def b_compost_bin(v):
    return [box(0, 0, .45, .8, .8, .9, P["black"], main=True), box(0, 0, .93, .84, .84, .06, P["black"]),
            box(0, -.41, .2, .3, .02, .2, "#3a3a3a"), sph(0, 0, .98, .4, .3, .1, P["green_d"])]


def b_sprinkler(v):
    return [cyl(0, 0, .03, .3, .3, .06, P["green"], main=True), cyl(0, 0, .15, .05, .05, .2, P["metal"]),
            box(0, 0, .28, .4, .04, .03, P["metal"]), sph(-.3, 0, .45, .3, .2, .3, "#bfe6f5"),
            sph(.3, 0, .45, .3, .2, .3, "#bfe6f5")]


# --------------------------------------------------------------------------- beach, water
def b_sand_bucket(v):
    c = _c(v, {"blue": P["blue"], "yellow": P["yellow"]}, P["red"])
    return [cyl(0, 0, .15, .36, .36, .3, c, main=True), cyl(0, 0, .31, .3, .3, .02, P["tan"]),
            cyl(0, 0, .35, .02, .02, .3, P["white"], rot=(0, 90, 0)), box(.32, 0, .04, .1, .16, .02, P["yellow"]),
            box(.32, .12, .06, .03, .12, .02, P["yellow"])]


def b_lifebuoy(v):
    out = [cyl(0, 0, .45, .9, .9, .2, P["white"], rot=(90, 0, 0), main=True), cyl(0, -.01, .45, .45, .45, .24,
                                                                                  "#30303a", rot=(90, 0, 0))]
    return out + [box(.35 * math.cos(a), -.11, .45 + .35 * math.sin(a), .2, .02, .2, P["red"],
                      rot=(0, -math.degrees(a), 0)) for a in (.8, 2.4, 3.9, 5.5)]


def b_beach_hut(v):
    c = _c(v, {"blue": P["sky"], "yellow": P["yellow"], "green": "#8ad0a0"}, P["pink_l"])
    out = [box(0, 0, 1.2, 2.0, 2.0, 2.4, P["white"], main=True), pyr(0, 0, 2.8, 2.3, 2.3, .8, P["red"])]
    out += [box(-.8 + k * .4, -1.01, 1.2, .2, .02, 2.4, c) for k in range(5)]
    return out + [box(0, -1.03, .9, .7, .02, 1.6, P["white"]), box(0, -1.4, .1, 2.0, .8, .1, P["wood"])]


def b_message_bottle(v):
    return [cyl(0, 0, .1, .2, .2, .5, "#a8e0c0", rot=(0, 80, 0), main=True), cyl(.28, 0, .13, .1, .1, .14,
                                                                               "#a8e0c0", rot=(0, 80, 0)),
            cyl(.36, 0, .14, .1, .1, .06, P["wood"], rot=(0, 80, 0)), cyl(0, 0, .1, .12, .12, .3, P["paper"],
                                                                          rot=(0, 80, 0))]


def b_kayak(v):
    c = _c(v, {"red": P["red"], "yellow": P["yellow"], "blue": P["blue"]}, P["orange"])
    return [sph(0, 0, .2, 3.6, .7, .4, c, main=True), cyl(0, 0, .4, .5, .4, .06, P["dark"]),
            cyl(0, 0, .5, .05, .05, 2.2, P["black"], rot=(0, 80, 0)), box(-1.1, 0, .3, .3, .05, .2, P["yellow"],
                                                                          rot=(0, 80, 0)),
            box(1.1, 0, .7, .3, .05, .2, P["yellow"], rot=(0, 80, 0))]


def b_fishing_rod(v):
    return [cyl(0, 0, 1.0, .05, .05, 2.2, P["dark"], rot=(0, 30, 0), main=True), cyl(-.42, 0, .3, .14, .14, .1,
                                                                                    P["metal"], rot=(0, 90, 0)),
            cyl(.62, 0, 1.0, .01, .01, 1.8, P["white"]), sph(.62, 0, .12, .1, .1, .12, P["red"])]


def b_tackle_box(v):
    return [box(0, 0, .15, .6, .35, .3, "#3a8a5a", main=True), box(0, 0, .32, .2, .06, .06, P["dark"]),
            box(0, -.176, .2, .5, .005, .04, P["grey"]), box(-.2, -.18, .12, .08, .01, .05, P["metal"])]


# --------------------------------------------------------------------------- winter
def b_snow_pile(v):
    return [sph(0, 0, .3, 1.8, 1.4, .6, P["white"], main=True), sph(.5, .2, .5, .9, .8, .5, "#f0f6ff"),
            sph(-.6, -.2, .25, .7, .6, .4, P["white"]), sph(.3, -.6, .1, .3, .3, .2, P["white"])]


def b_ice_skates(v):
    out = []
    for x in (-.12, .12):
        out += [box(x, 0, .2, .12, .28, .26, P["white"], main=(x < 0)), box(x, -.08, .12, .12, .2, .1, P["white"]),
                box(x, 0, .02, .02, .4, .04, P["metal"]), box(x, .04, .34, .13, .2, .04, P["red"])]
    return out


def b_snowboard(v):
    c = _c(v, {"blue": P["blue"], "green": P["green"]}, P["purple"])
    return [box(0, 0, .75, .3, .03, 1.5, c, main=True, rot=(0, 0, 0)), sph(0, -.016, 1.5, .3, .03, .1, c),
            sph(0, -.016, 0, .3, .03, .1, c), box(0, -.02, 1.0, .2, .01, .14, P["black"]),
            box(0, -.02, .5, .2, .01, .14, P["black"]), box(0, -.02, .75, .28, .005, .3, P["white"])]


# --------------------------------------------------------------------------- camping, adventure
def b_camping_chair(v):
    c = _c(v, {"green": "#3a7a4a", "red": P["red_d"]}, P["blue_d"])
    return [box(0, 0, .42, .55, .5, .04, c, main=True), box(0, .25, .75, .55, .04, .6, c),
            box(-.3, 0, .62, .06, .45, .04, P["black"]), box(.3, 0, .62, .06, .45, .04, P["black"]),
            cyl(.3, -.1, .67, .1, .1, .1, P["metal"])] + \
        [box(x, 0, .3, .03, .6, .03, P["black"], rot=(s * 45, 0, 0)) for x in (-.28, .28) for s in (-1, 1)]


def b_camp_stove(v):
    return [box(0, 0, .08, .5, .3, .16, P["grey_d"], main=True), box(0, 0, .17, .5, .3, .02, P["black"]),
            sph(0, 0, .2, .2, .2, .06, "#5ab0ff", glow=True), cyl(0, 0, .3, .3, .3, .2, P["metal"]),
            cyl(.25, 0, .4, .2, .04, .04, P["black"], rot=(0, 90, 0))]


def b_binoculars(v):
    return [cyl(-.1, 0, .14, .16, .16, .3, P["black"], rot=(90, 0, 0), main=True),
            cyl(.1, 0, .14, .16, .16, .3, P["black"], rot=(90, 0, 0)), box(0, 0, .14, .1, .14, .06, P["dark"]),
            cyl(-.1, -.16, .14, .13, .13, .01, "#5a8ab0", rot=(90, 0, 0)), cyl(.1, -.16, .14, .13, .13, .01, "#5a8ab0",
                                                                             rot=(90, 0, 0))]


def b_rope_bridge(v):
    out = [box(-2.6 + k * .4, 0, .5 - .25 * math.cos((k - 6.5) / 6.5 * 1.57), .3, 1.0, .06, P["wood"],
               main=(k == 0)) for k in range(14)]
    out += [box(x, y, .8, .12, .12, 1.6, P["wood_d"]) for x in (-2.9, 2.9) for y in (-.5, .5)]
    return out + [cyl(0, y, 1.1, .03, .03, 5.8, P["tan"], rot=(0, 90, 0)) for y in (-.5, .5)]


def b_tree_swing(v):
    return [b for b in b_maple_tree("green")] + [cyl(.8, -.6, 1.6, .03, .03, 2.0, P["tan"]),
                                                 cyl(1.3, -.6, 1.6, .03, .03, 2.0, P["tan"]),
                                                 box(1.05, -.6, .55, .7, .2, .06, P["wood"]),
                                                 box(1.05, -.6, 2.6, 1.2, .2, .2, BARK)]


def b_bird_nest(v):
    return [cyl(0, 0, .1, .6, .6, .2, "#a8804a", main=True), cyl(0, 0, .16, .44, .44, .1, "#6a5030")] + \
        [sph(-.1 + k * .1, (k % 2) * .06, .2, .12, .1, .14, "#a8d8f0") for k in range(3)]


def b_termite_mound(v):
    return [cone(0, 0, 1.2, 1.4, 1.4, 2.4, "#b07a4a", main=True), cone(.4, .1, .8, .6, .6, 1.6, "#a8704a"),
            cone(-.4, -.1, .6, .5, .5, 1.2, "#b07a4a"), rock(0, 0, .1, 1.8, 1.6, .2, "#a8704a")]


MORE = {
    "maple_tree": _e("Maple tree", ["maple tree", "autumn tree", "fall tree", "red tree", "maple"],
                     5.0, b_maple_tree, "Trees", "far", "floor", ("orange", "red", "yellow", "green"),
                     ("syrup", "leaf")),
    "jungle_tree": _e("Jungle tree", ["jungle tree", "rainforest tree", "kapok tree", "giant tree",
                                      "tropical tree"], 7.0, b_jungle_tree, "Trees", "far"),
    "bamboo": _e("Bamboo", ["bamboo", "bamboo grove", "bamboo stalks"], 3.8, b_bamboo, "Plants", "near", "floor", (),
                 ("fence", "panda", "mat", "steamer")),
    "baobab": _e("Baobab tree", ["baobab", "baobab tree", "savanna tree", "upside down tree"], 6.0, b_baobab, "Trees",
                 "far"),
    "acacia": _e("Acacia tree", ["acacia", "acacia tree", "umbrella tree", "safari tree"], 4.3, b_acacia, "Trees",
                 "far"),
    "cypress": _e("Cypress tree", ["cypress", "cypress tree", "italian cypress", "tall thin tree", "poplar"], 5.3,
                  b_cypress, "Trees", "far"),
    "bonsai": _e("Bonsai", ["bonsai", "bonsai tree", "tiny tree", "miniature tree"], .45, b_bonsai, "Plants",
                 "scatter", "table"),
    "banana_plant": _e("Banana plant", ["banana plant", "banana tree", "plantain", "bird of paradise plant"], 2.3,
                       b_banana_plant, "Plants", "near"),
    "berry_bush": _e("Berry bush", ["berry bush", "blueberry bush", "raspberry bush", "berries", "bush with berries"],
                     .9, _bush("#3f8a45", "#3a3aa0"), "Plants", "near", "floor", (),
                     ("straw", "goji", "cran")),
    "rose_bush": _e("Rose bush", ["rose bush", "roses", "rose", "rosebush", "rose garden"], 1.0,
                    _bush("#2f7a3a", P["red"], 9), "Plants", "near", "floor", (), ("vase", "single", "petals")),
    "lavender_bush": _e("Lavender bush", ["lavender bush", "lavender", "lavender field", "heather"], .8,
                        _bush("#7a9a6a", P["purple"], 11), "Plants", "near"),
    "daisies": _e("Daisies", ["daisies", "daisy", "white flowers", "patch of daisies"], .4,
                  _patch([P["white"], P["white"], P["yellow"]]), "Plants", "scatter"),
    "wildflowers": _e("Wildflowers", ["wildflowers", "wild flowers", "flower patch", "meadow flowers"], .45,
                      _patch([P["pink"], P["yellow"], P["purple"], P["white"], P["red"]], n=12), "Plants",
                      "scatter"),
    "poppies": _e("Poppies", ["poppies", "poppy", "red flowers", "poppy field"], .5, _patch([P["red"], "#e04a3a"]),
                  "Plants", "scatter"),
    "hanging_vines": _e("Hanging vines", ["vines", "hanging vines", "ivy", "jungle vines", "creepers", "liana"],
                        2.5, b_hanging_vines, "Plants", "near"),
    "giant_leaf": _e("Giant leaf", ["giant leaf", "huge leaf", "big leaf", "elephant ear plant", "leaf umbrella"],
                     2.0, b_giant_leaf, "Plants", "near"),
    "tropical_flower": _e("Tropical flower", ["tropical flower", "hibiscus", "exotic flower", "jungle flower",
                                              "orchid", "rafflesia"], 1.2, b_tropical_flower, "Plants", "near",
                          "floor", ("red", "pink", "orange")),
    "mossy_log": _e("Mossy log", ["mossy log", "fallen tree", "rotting log"], .75,
                    b_mossy_log, "Nature", "near"),
    "rock_pile": _e("Pile of rocks", ["rocks", "rock pile", "pile of rocks", "rubble rocks", "stones",
                                      "big rocks"], 1.2, b_rock_pile, "Nature", "near", "floor",
                    ("grey", "dark", "sand", "red"), ("moon", "space", "kidney", "gall", "rocks glass", "candy")),
    "crystal_cluster": _e("Crystal cluster", ["crystal cluster", "crystals", "glowing crystals", "amethyst",
                                              "quartz", "crystal formation", "giant crystal"], 1.7, b_crystal_cluster,
                          "Nature", "near", "floor", ("purple", "blue", "green", "pink"), ("ball", "meth")),
    "geode": _e("Geode", ["geode", "split rock", "crystal rock"], .7, b_geode, "Nature", "scatter", "floor",
                ("purple", "blue", "green")),
    "stalagmite": _e("Stalagmite", ["stalagmite", "stalagmites", "stalactite", "cave rock", "cave spike"], 2.0,
                     b_stalagmite, "Nature", "near"),
    "waterfall": _e("Waterfall", ["waterfall", "cascade", "falls"], 4.5, b_waterfall, "Nature", "far", "floor", (),
                    ("chocolate", "money", "cash")),
    "lava_pool": _e("Lava pool", ["lava", "lava pool", "pool of lava", "magma", "molten rock", "lava lake"], .2,
                    b_lava_pool, "Nature", "scatter", "floor", (), ("lamp",)),
    "lava_rock": _e("Lava rock", ["lava rock", "volcanic rock", "obsidian", "glowing rock", "basalt"], .9, b_lava_rock,
                    "Nature", "near"),
    "volcano": _e("Volcano", ["volcano", "erupting volcano", "active volcano", "mount doom"], 12.0, b_volcano, "Nature",
                  "far", "floor", (), ("model", "science", "baking soda", "toy")),
    "mountain": _e("Mountain", ["mountain", "mountains", "snowy mountain", "peak", "mount", "alps", "mountain range",
                                "everest"], 13.0, b_mountain, "Nature", "far", "floor", ("snowy", "green"),
                   ("bike", "climbing wall", "dew", "lion", "goat", "made out of", "of laundry", "molehill")),
    "cairn": _e("Stone cairn", ["cairn", "stacked stones", "rock stack", "balanced rocks", "stone stack"], .9, b_cairn,
                "Nature", "scatter"),
    "zen_sand": _e("Zen sand garden", ["zen garden", "sand garden", "raked sand", "rock garden", "zen sand"], .6,
                   b_zen_sand, "Garden", "near"),
    "stone_lantern": _e("Stone lantern", ["stone lantern", "japanese lantern stone", "garden lantern", "toro"], 1.85,
                        b_stone_lantern, "Garden", "near"),
    "koi_pond": _e("Koi pond", ["koi pond", "koi", "fish pond", "garden pond", "carp pond"], .25, b_koi_pond, "Garden",
                   "near"),
    "arched_bridge": _e("Arched bridge", ["arched bridge", "garden bridge", "footbridge", "little bridge",
                                          "bridge", "japanese bridge"], 1.3, b_arched_bridge, "Garden", "near",
                        "floor", ("red", "wood", "stone"),
                        ("rope", "golden gate", "london", "suspension", "card", "nose", "teeth", "troll")),
    "stepping_stones": _e("Stepping stones", ["stepping stones", "stone path", "garden path", "path stones"], .08,
                          b_stepping_stones, "Garden", "scatter"),
    "bamboo_fence": _e("Bamboo fence", ["bamboo fence", "reed fence", "garden screen"], 1.6, b_bamboo_fence, "Garden",
                       "near"),
    "trellis_arch": _e("Garden arch", ["garden arch", "trellis", "rose arch", "arbor", "arbour", "flower arch",
                                       "wedding arch"], 2.4, b_trellis_arch, "Garden", "near"),
    "hose_reel": _e("Garden hose", ["garden hose", "hose", "hose reel", "hosepipe"], .7, b_hose_reel, "Garden",
                    "scatter", "floor", (), ("fire",)),
    "rake": _e("Rake", ["rake", "garden rake", "leaf rake"], 1.6, b_rake, "Garden", "scatter"),
    "shovel": _e("Shovel", ["shovel", "spade", "garden spade"], 1.35, b_shovel, "Garden", "scatter", "floor", (),
                 ("snow", "sand", "toy")),
    "lawn_mower": _e("Lawn mower", ["lawn mower", "lawnmower", "grass cutter", "mower"], 1.0, b_lawn_mower, "Garden",
                     "near", "floor", ("red", "green", "orange")),
    "compost_bin": _e("Compost bin", ["compost bin", "compost", "composter", "water butt"], 1.0, b_compost_bin,
                      "Garden", "near"),
    "sprinkler": _e("Lawn sprinkler", ["sprinkler", "lawn sprinkler", "garden sprinkler"], .6, b_sprinkler, "Garden",
                    "scatter", "floor", (), ("fire", "ceiling", "cupcake")),
    "sand_bucket": _e("Bucket and spade", ["bucket and spade", "sand bucket", "beach bucket", "sand toys"],
                      .35, b_sand_bucket, "Beach", "scatter", "floor", ("red", "blue", "yellow")),
    "lifebuoy": _e("Lifebuoy", ["lifebuoy", "life ring", "life preserver", "life saver ring", "rubber ring",
                                "swim ring"], .9, b_lifebuoy, "Beach", "near"),
    "beach_hut": _e("Beach hut", ["beach hut", "beach cabin", "changing hut", "bathing hut"], 3.2, b_beach_hut, "Beach",
                    "far", "floor", ("pink", "blue", "yellow", "mint")),
    "message_bottle": _e("Message in a bottle", ["message in a bottle", "bottle with a message", "bottle message"],
                         .2, b_message_bottle, "Beach", "scatter", "floor"),
    "kayak": _e("Kayak", ["kayak", "canoe", "paddle boat"], .7, b_kayak, "Beach", "near", "floor",
                ("orange", "red", "yellow", "blue")),
    "fishing_rod": _e("Fishing rod", ["fishing rod", "fishing pole", "rod and reel", "fishing"], 2.0, b_fishing_rod,
                      "Outdoors", "scatter", "floor", (), ("boat", "net", "trip", "village", "lake", "line")),
    "tackle_box": _e("Tackle box", ["tackle box", "fishing box", "bait box"], .35, b_tackle_box, "Outdoors", "scatter"),
    "snow_pile": _e("Snow pile", ["snow pile", "pile of snow", "snowdrift", "snow drift", "snowbank", "heap of snow"],
                    .8, b_snow_pile, "Snow", "scatter"),
    "ice_skates": _e("Ice skates", ["ice skates", "skates", "figure skates", "skating boots"], .38, b_ice_skates,
                     "Snow", "scatter", "floor", (), ("roller", "board")),
    "snowboard": _e("Snowboard", ["snowboard"], 1.6, b_snowboard, "Snow", "scatter", "floor",
                    ("purple", "blue", "green")),
    "camping_chair": _e("Camping chair", ["camping chair", "folding chair", "camp chair", "deck chair folding"], .95, b_camping_chair, "Outdoors", "near", "floor",
                        ("blue", "green", "red")),
    "camp_stove": _e("Camp stove", ["camp stove", "camping stove", "portable stove", "gas burner"], .45, b_camp_stove,
                     "Outdoors", "scatter"),
    "binoculars": _e("Binoculars", ["binoculars", "field glasses", "spyglass binoculars"], .2, b_binoculars,
                     "Outdoors", "scatter", "table"),
    "rope_bridge": _e("Rope bridge", ["rope bridge", "jungle bridge", "wooden bridge", "hanging bridge",
                                      "swing bridge"], 1.6, b_rope_bridge, "Adventure", "near"),
    "tree_swing": _e("Tree with a swing", ["tree swing", "rope swing", "swing on a tree", "tire swing"], 5.0,
                     b_tree_swing, "Playground", "far"),
    "bird_nest": _e("Bird's nest", ["bird nest", "bird's nest", "nest", "nest with eggs", "eggs in a nest"], .25,
                    b_bird_nest, "Nature", "scatter", "table", (), ("hornet", "wasp", "empty nest")),
    "termite_mound": _e("Termite mound", ["termite mound", "anthill", "ant hill", "ant mound", "ant nest"], 2.4,
                        b_termite_mound, "Nature", "near"),
}

import stock_props as _stock  # noqa: E402
_stock.add_more(MORE, __name__)
