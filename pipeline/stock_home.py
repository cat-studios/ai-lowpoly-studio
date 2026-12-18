"""Stock props, part 2: home - furniture, kitchen, bathroom, bedroom, decor (2026-12-05).

Same rules as stock_props.py (read its docstring): parts in any units, centre positions, front faces -y, flat PAL
colours, `main` parts take a colour from the looks. stock_props.py merges MORE into STOCK at its end - import
stock_props, never this file on its own.
"""
import math

from stock_props import P, _e, box, cone, cyl, pic, pyr, sph  # noqa: F401  (the circular import is on purpose)


def _c(v, opts, default):
    return opts.get(v, default)


def _legs4(w, d, h, c, t=.05, inset=.04):
    x, y = w / 2 - inset - t / 2, d / 2 - inset - t / 2
    return [box(sx * x, sy * y, h / 2, t, t, h, c) for sx in (-1, 1) for sy in (-1, 1)]


# --------------------------------------------------------------------------- living room
def b_armchair(v):
    c = _c(v, {"blue": P["blue"], "green": P["green_d"], "pink": P["pink"], "brown": P["brown"]}, P["red"])
    return [box(0, 0, .25, .9, .85, .3, c, main=True), box(0, -.05, .45, .62, .7, .14, P["cream"]),
            box(0, .34, .7, .9, .2, .7, c, main=True), box(-.38, 0, .58, .16, .85, .36, c, main=True),
            box(.38, 0, .58, .16, .85, .36, c, main=True)] + _legs4(.85, .8, .1, P["wood_d"])


def b_couch(v):
    c = _c(v, {"blue": P["blue"], "green": P["green_d"], "pink": P["pink"], "grey": P["grey"], "purple": P["lilac"]},
           P["teal"])
    out = [box(0, 0, .25, 2.0, .9, .3, c, main=True), box(0, .36, .72, 2.0, .2, .66, c, main=True),
           box(-.92, 0, .55, .18, .9, .42, c, main=True), box(.92, 0, .55, .18, .9, .42, c, main=True)]
    out += [box(x, -.06, .46, .8, .72, .16, P["cream"]) for x in (-.42, .42)]
    out += [box(-.6, .2, .78, .4, .14, .36, P["yellow"], rot=(-12, 0, 8)), box(.62, .2, .78, .38, .14, .34, P["pink"],
                                                                                rot=(-12, 0, -8))]
    return out + _legs4(1.9, .8, .1, P["wood_d"])


def b_loveseat(v):
    c = _c(v, {"blue": P["blue"], "green": P["green_d"], "red": P["red"]}, P["lilac"])
    return [box(0, 0, .25, 1.3, .8, .3, c, main=True), box(0, .32, .68, 1.3, .18, .6, c, main=True),
            box(-.58, 0, .52, .16, .8, .4, c, main=True), box(.58, 0, .52, .16, .8, .4, c, main=True),
            box(0, -.05, .44, 1.0, .64, .14, P["cream"])] + _legs4(1.2, .7, .1, P["wood_d"])


def b_coffee_table(v):
    c = _c(v, {"white": P["white"], "dark": P["wood_d"]}, P["wood"])
    return [box(0, 0, .4, 1.1, .6, .06, c, main=True), box(0, 0, .12, 1.0, .5, .03, P["wood_d"]),
            box(-.2, 0, .45, .26, .2, .04, P["red"]), box(.25, .05, .47, .1, .1, .08, P["white"])] + \
        _legs4(1.0, .5, .4, P["wood_d"])


def b_side_table(v):
    return [cyl(0, 0, .55, .5, .5, .05, P["wood"], main=True), cyl(0, 0, .28, .07, .07, .52, P["wood_d"]),
            cyl(0, 0, .03, .34, .34, .05, P["wood_d"])]


def b_bookcase(v):
    c = _c(v, {"white": P["white"], "dark": P["wood_d"]}, P["wood"])
    out = [box(0, .02, .95, 1.0, .32, 1.9, c, main=True), box(0, -.01, .95, .9, .28, 1.8, P["wood_d"])]
    cols = [P["red"], P["blue"], P["green"], P["yellow"], P["purple"], P["teal"], P["orange"], P["navy"]]
    for k, z in enumerate((.12, .55, .98, 1.41)):
        out.append(box(0, -.04, z - .04, .92, .28, .04, c))
        x = -.4
        i = k * 3
        while x < .36:
            w = .05 + (i * 7 % 4) * .012
            h = .26 + (i * 5 % 3) * .04
            out.append(box(x + w / 2, -.06, z + h / 2, w, .2, h, cols[i % len(cols)]))
            x += w + .006
            i += 1
            if (i % 9) == 5:
                x += .12
    return out


def b_tv(v):
    return [box(0, 0, .25, 1.4, .42, .5, P["wood_d"], main=True), box(-.35, -.212, .25, .55, .01, .34, P["wood"]),
            box(.35, -.212, .25, .55, .01, .34, P["wood"]), box(0, 0, .53, .3, .16, .06, P["black"]),
            box(0, 0, .95, 1.25, .06, .74, P["black"]), box(0, -.032, .95, 1.17, .01, .66, P["screen"], glow=True),
            box(-.25, -.04, 1.05, .4, .006, .2, "#bdf0ff", glow=True)]


def b_crt_tv(v):
    return [box(0, 0, .3, .62, .5, .52, "#8a8a92", main=True), box(0, -.26, .32, .5, .03, .4, P["dark"]),
            box(-.05, -.278, .33, .38, .01, .3, "#6fb7e8", glow=True), cyl(.2, -.28, .2, .05, .05, .02, P["grey_d"],
                                                                             rot=(90, 0, 0)),
            cyl(-.08, .05, .62, .015, .015, .3, P["metal"], rot=(0, -30, 0)),
            cyl(.08, .05, .62, .015, .015, .3, P["metal"], rot=(0, 30, 0))]


def b_floor_lamp_tall(v):
    c = _c(v, {"red": P["red"], "white": P["white"], "green": P["green"]}, P["cream"])
    return [cyl(0, 0, .02, .34, .34, .04, P["dark"]), cyl(0, 0, .8, .04, .04, 1.56, P["dark"]),
            cone(0, 0, 1.62, .46, .46, .36, c, main=True), sph(0, 0, 1.52, .14, .14, .14, P["glowy"], glow=True)]


def b_bean_bag(v):
    c = _c(v, {"blue": P["blue"], "red": P["red"], "green": P["green"], "yellow": P["yellow"]}, P["purple"])
    return [sph(0, 0, .22, .9, .9, .44, c, main=True), sph(0, .18, .45, .6, .4, .4, c, main=True),
            sph(0, -.1, .36, .5, .4, .14, c, main=True)]


def b_ottoman(v):
    c = _c(v, {"blue": P["blue"], "green": P["green_d"]}, P["tan"])
    return [cyl(0, 0, .2, .55, .55, .36, c, main=True), cyl(0, 0, .4, .57, .57, .06, P["cream"]),
            sph(0, 0, .43, .06, .06, .04, P["wood_d"])]


def b_rocking_chair(v):
    w = P["wood"]
    return [box(-.25, .0, .06, .05, .8, .06, P["wood_d"], rot=(0, 0, 0)),
            box(.25, .0, .06, .05, .8, .06, P["wood_d"]), box(0, 0, .45, .55, .5, .06, w, main=True),
            box(0, .23, .85, .55, .05, .8, w, main=True), box(-.25, -.05, .62, .05, .4, .05, w),
            box(.25, -.05, .62, .05, .4, .05, w), box(0, .2, .55, .45, .06, .2, P["red"])] + \
        [box(sx * .25, sy * .2, .25, .05, .05, .4, P["wood_d"]) for sx in (-1, 1) for sy in (-1, 1)]


def b_piano(v):
    c = _c(v, {"white": P["white"], "brown": P["wood_d"]}, P["black"])
    out = [box(0, .1, .7, 1.5, .55, 1.3, c, main=True), box(0, -.25, .72, 1.5, .4, .1, c, main=True),
           box(0, -.25, .78, 1.36, .3, .03, P["white"]), box(-.68, -.25, .4, .1, .4, .7, c),
           box(.68, -.25, .4, .1, .4, .7, c), box(0, -.18, 1.1, .5, .02, .3, P["paper"])]
    out += [box(-.62 + k * .095, -.22, .8, .05, .2, .02, P["black"]) for k in range(14) if k % 7 not in (2, 6)]
    return out


def b_fireplace(v):
    st = _c(v, {"brick": "#b05a44", "white": P["white"]}, "#a8a29a")
    return [box(0, 0, .6, 1.5, .5, 1.2, st, main=True), box(0, -.05, 1.24, 1.7, .6, .08, P["wood_d"]),
            box(0, -.2, .42, .8, .2, .7, P["black"]), cone(-.1, -.24, .3, .28, .2, .36, P["orange"], glow=True),
            cone(.12, -.24, .26, .22, .16, .28, P["yellow"], glow=True),
            box(0, -.26, .12, .6, .1, .08, P["wood_d"]), box(-.5, -.1, 1.34, .14, .1, .12, P["gold"]),
            box(.45, -.1, 1.38, .1, .1, .2, P["green"])]


def b_coat_rack(v):
    out = [cyl(0, 0, .03, .4, .4, .06, P["wood_d"]), cyl(0, 0, .9, .05, .05, 1.8, P["wood"], main=True),
           sph(0, 0, 1.82, .08, .08, .08, P["wood_d"])]
    out += [cyl(.12 * math.cos(math.radians(a)), .12 * math.sin(math.radians(a)), 1.65, .025, .025, .22,
                P["wood_d"], rot=(0, 50, a)) for a in (0, 120, 240)]
    out += [box(.18, -.02, 1.3, .3, .1, .6, P["red"]), box(-.12, .1, 1.45, .22, .2, .14, P["navy"])]
    return out


def b_mirror(v):
    return [box(0, 0, .9, .6, .05, 1.6, P["gold"], main=True), box(0, -.03, .9, .5, .01, 1.48, "#cfe8f5", glow=True),
            box(-.1, -.036, 1.1, .1, .004, .6, "#ffffff", glow=True, rot=(0, 20, 0)),
            box(0, .2, .02, .5, .4, .04, P["gold_d"])]


def b_clothes_rail(v):
    out = [box(0, 0, .03, 1.3, .45, .05, P["grey_d"]), cyl(-.6, 0, .8, .04, .04, 1.55, P["metal"]),
           cyl(.6, 0, .8, .04, .04, 1.55, P["metal"]), cyl(0, 0, 1.56, .035, .035, 1.24, P["metal"], rot=(0, 90, 0))]
    cols = [P["red"], P["blue"], P["yellow"], P["pink"], P["green"], P["navy"], P["lilac"]]
    out += [box(-.45 + k * .15, 0, 1.2, .08, .4, .64, cols[k % len(cols)]) for k in range(7)]
    return out


def b_wall_shelf(v):
    out = [box(0, 0, 0, 1.2, .26, .04, P["wood"], main=True), box(-.5, .05, -.08, .04, .16, .14, P["dark"]),
           box(.5, .05, -.08, .04, .16, .14, P["dark"])]
    out += [box(-.42 + k * .06, 0, .13, .05, .18, .22 + (k % 3) * .03, [P["red"], P["blue"], P["green"], P["yellow"]][k % 4])
            for k in range(5)]
    out += [cyl(.1, 0, .09, .14, .14, .14, P["white"]), sph(.1, 0, .22, .18, .18, .16, P["green"]),
            box(.38, 0, .12, .16, .04, .2, P["gold"])]
    return out


def b_houseplant(v):
    pot = _c(v, {"white": P["white"], "blue": P["blue"], "red": P["red_d"]}, P["tan_d"])
    out = [cyl(0, 0, .2, .4, .4, .4, pot, main=True), cyl(0, 0, .41, .44, .44, .05, pot, main=True),
           cyl(0, 0, .6, .04, .04, .4, P["green_d"])]
    out += [sph(.18 * math.cos(math.radians(a)), .18 * math.sin(math.radians(a)) * .6, .78 + .1 * (k % 2), .32, .22,
                .2, P["green"] if k % 2 else P["green_d"], rot=(0, (k % 3 - 1) * 25, a)) for k, a in
            enumerate(range(0, 360, 60))]
    return out + [sph(0, 0, 1.0, .3, .3, .3, P["green"])]


def b_monstera(v):
    out = [cyl(0, 0, .25, .5, .5, .5, P["white"], main=True), cyl(0, 0, .52, .54, .54, .06, P["white"], main=True)]
    for k, (a, z, t) in enumerate(((20, 1.1, 30), (150, 1.05, -30), (270, 1.3, 0), (80, .85, 50), (220, .9, -50))):
        x, y = .35 * math.cos(math.radians(a)), .2 * math.sin(math.radians(a))
        out += [cyl(x / 2, y / 2, (z + .55) / 2, .025, .025, z - .5, P["green_d"], rot=(0, t * .6, 0)),
                sph(x, y, z, .42, .08, .32, P["green_d"] if k % 2 else P["green"], rot=(20, t, 0))]
    return out


def b_potted_cactus(v):
    return [cyl(0, 0, .1, .22, .22, .2, P["tan_d"], main=True), cyl(0, 0, .35, .14, .14, .34, P["green"]),
            sph(0, 0, .52, .14, .14, .1, P["green"]), cyl(.1, 0, .38, .07, .07, .14, P["green"], rot=(0, 60, 0)),
            cyl(.14, 0, .46, .07, .07, .1, P["green"]), sph(0, 0, .58, .07, .07, .05, P["pink"])]


def b_hanging_plant(v):
    out = [cyl(0, 0, 1.0, .006, .006, .5, P["dark"]), sph(0, 0, .7, .32, .32, .22, P["tan_d"], main=True),
           sph(0, 0, .8, .4, .4, .2, P["green"])]
    out += [box(.14 * math.cos(math.radians(a)), .14 * math.sin(math.radians(a)), .45, .06, .04, .5,
                P["green_d"]) for a in range(0, 360, 72)]
    return out


def b_fish_tank(v):
    out = [box(0, 0, .35, 1.0, .4, .7, P["wood_d"], main=True), box(0, 0, 1.0, 1.0, .42, .6, "#8fd4ee", glow=True),
           box(0, 0, 1.31, 1.02, .44, .04, P["dark"]), box(0, -.2, .72, 1.02, .02, .04, P["dark"]),
           box(0, 0, .74, .98, .4, .06, "#e8d8a8"), sph(-.3, -.1, .82, .14, .12, .14, P["grey"])]
    out += [cyl(x, 0, .9, .03, .03, .3, P["green"]) for x in (-.38, -.32, .35)]
    out += [sph(x, -.12, z, .1, .04, .06, c) for x, z, c in ((-.05, 1.05, P["orange"]), (.2, .95, P["yellow"]),
                                                              (.05, 1.15, P["red"]))]
    return out


def b_cat_bed(v):
    c = _c(v, {"blue": P["blue"], "grey": P["grey"]}, P["pink"])
    out = [cyl(0, 0, .06, .6, .6, .1, c, main=True), cyl(0, 0, .1, .46, .46, .04, P["cream"])]
    out += [sph(.26 * math.cos(math.radians(a)), .26 * math.sin(math.radians(a)), .14, .18, .18, .14, c, main=True)
            for a in range(0, 360, 30)]
    return out


def b_cat_tree(v):
    c = "#d9c2a0"
    return [box(0, 0, .04, .7, .6, .08, c, main=True), cyl(-.15, 0, .5, .14, .14, .9, P["tan"]),
            cyl(.2, .1, .8, .12, .12, 1.5, P["tan"]), box(-.15, 0, .96, .5, .45, .06, c, main=True),
            box(.2, .1, 1.56, .5, .45, .06, c, main=True), box(.2, .05, 1.36, .4, .38, .34, c, main=True),
            cyl(.2, -.15, 1.34, .2, .2, .02, P["dark"], rot=(90, 0, 0)), sph(-.32, -.1, .85, .07, .07, .07, P["pink"]),
            cyl(-.32, -.1, .9, .005, .005, .12, P["dark"])]


def b_laundry_basket(v):
    c = _c(v, {"blue": P["blue"], "pink": P["pink"]}, P["white"])
    return [cyl(0, 0, .25, .5, .5, .5, c, main=True), sph(0, 0, .5, .48, .48, .2, P["sky"]),
            sph(.1, .08, .55, .25, .2, .15, P["red"]), box(-.12, -.18, .55, .2, .12, .2, P["yellow"], rot=(30, 0, 0))]


def b_ironing_board(v):
    return [box(0, 0, .9, 1.2, .38, .04, P["sky"], main=True), sph(.58, 0, .9, .3, .38, .04, P["sky"]),
            box(.1, 0, .45, .04, .3, 1.0, P["metal"], rot=(0, 30, 0)), box(-.1, 0, .45, .04, .3, 1.0, P["metal"],
                                                                           rot=(0, -30, 0)),
            box(-.3, 0, .97, .26, .14, .1, P["white"]), box(-.4, 0, 1.03, .08, .05, .06, P["dark"])]


def b_vacuum(v):
    c = _c(v, {"purple": P["purple"], "yellow": P["yellow"]}, P["red"])
    return [box(0, 0, .15, .32, .45, .3, c, main=True), cyl(-.15, -.1, .08, .14, .14, .06, P["dark"], rot=(0, 90, 0)),
            cyl(.15, -.1, .08, .14, .14, .06, P["dark"], rot=(0, 90, 0)), cyl(0, -.3, .6, .05, .05, .9, P["grey_d"],
                                                                                rot=(25, 0, 0)),
            box(0, -.5, .04, .4, .12, .06, P["dark"]), box(0, -.12, 1.0, .14, .05, .16, P["dark"])]


def b_radiator(v):
    out = [box(0, 0, .35, 1.0, .1, .6, P["white"], main=True)]
    out += [box(-.42 + k * .084, -.06, .35, .04, .04, .58, "#e0e0dc") for k in range(11)]
    return out + [cyl(-.5, 0, .1, .04, .04, .2, P["metal"])]


def b_desk(v):
    c = _c(str(v or "").removesuffix("_panel"), {"white": P["white"], "dark": P["wood_d"]}, P["wood"])
    panel = str(v or "").endswith("_panel")  # the Desk Corner's: 2.2 m wide (the monitor well beside her), closed in front
    hw, dx = (1.1, -.4) if panel else (.7, 0)
    out = [box(0, 0, .75, hw * 2, .7, .05, c, main=True), box(-.5 + dx, 0, .37, .4, .66, .72, c, main=True),
           box(-.5 + dx, -.335, .55, .32, .01, .02, P["dark"]), box(-.5 + dx, -.335, .25, .32, .01, .02, P["dark"]),
           box(1.06 if panel else .66, 0, .37, .06, .66, .72, c, main=True)]
    if panel:                                # (a seated front camera saw under it)
        out.append(box((dx - .3 + hw - .07) / 2, -.32, .42, hw - .07 - (dx - .3), .02, .62, c, main=True))
    return out


def b_office_chair(v):
    c = _c(v, {"blue": P["blue"], "red": P["red"], "pink": P["pink"]}, P["dark"])
    out = [box(0, 0, .48, .5, .5, .08, c, main=True), box(0, .24, .85, .48, .07, .62, c, main=True),
           cyl(0, 0, .3, .06, .06, .36, P["metal"]), box(-.26, 0, .62, .04, .3, .04, P["grey_d"]),
           box(.26, 0, .62, .04, .3, .04, P["grey_d"])]
    out += [box(.15 * math.cos(math.radians(a)), .15 * math.sin(math.radians(a)), .07, .3, .05, .04, P["grey_d"],
                rot=(0, 0, a)) for a in range(0, 360, 72)]
    out += [sph(.29 * math.cos(math.radians(a)), .29 * math.sin(math.radians(a)), .03, .06, .06, .06, P["black"])
            for a in range(0, 360, 72)]
    return out


def b_dining_table(v):
    c = _c(v, {"white": P["white"], "dark": P["wood_d"]}, P["wood"])
    return [box(0, 0, .74, 1.6, .9, .06, c, main=True), box(0, 0, .77, .5, .9, .004, P["red"]),
            cyl(-.4, 0, .82, .2, .2, .03, P["white"]), cyl(.4, 0, .82, .2, .2, .03, P["white"]),
            cyl(0, 0, .86, .1, .1, .14, P["glass"])] + _legs4(1.5, .8, .72, P["wood_d"], t=.07)


def b_dining_chair(v):
    c = _c(v, {"white": P["white"], "dark": P["wood_d"], "red": P["red"]}, P["wood"])
    return [box(0, 0, .45, .44, .44, .05, c, main=True), box(0, .2, .75, .44, .04, .55, c, main=True),
            box(0, .19, .8, .3, .02, .3, P["wood_d"])] + _legs4(.44, .44, .44, P["wood_d"], t=.04, inset=.01)


def b_bar_stool(v):
    c = _c(v, {"blue": P["blue"], "black": P["dark"]}, P["red"])
    return [cyl(0, 0, .74, .38, .38, .1, c, main=True), cyl(0, 0, .38, .06, .06, .7, P["metal"]),
            cyl(0, 0, .25, .3, .3, .02, P["metal"]), cyl(0, 0, .02, .34, .34, .04, P["metal"])]


def b_wardrobe(v):
    c = _c(v, {"white": P["white"], "dark": P["wood_d"], "blue": P["sky"]}, P["wood"])
    return [box(0, 0, 1.0, 1.2, .6, 2.0, c, main=True), box(0, -.302, 1.0, .01, .01, 1.9, P["wood_d"]),
            box(0, 0, 2.03, 1.26, .64, .06, P["wood_d"]), cyl(-.06, -.31, 1.0, .03, .03, .2, P["gold"]),
            cyl(.06, -.31, 1.0, .03, .03, .2, P["gold"]), box(0, 0, .05, 1.2, .6, .1, P["wood_d"])]


def b_dresser(v):
    c = _c(v, {"white": P["white"], "dark": P["wood_d"], "pink": P["pink_l"]}, P["wood"])
    out = [box(0, 0, .45, 1.1, .5, .85, c, main=True), box(0, 0, .9, 1.16, .54, .05, P["wood_d"])]
    for z in (.2, .45, .7):
        out += [box(0, -.252, z, 1.0, .01, .2, P["wood_d"] if c != P["wood_d"] else P["wood"]),
                sph(-.25, -.27, z, .05, .03, .05, P["gold"]), sph(.25, -.27, z, .05, .03, .05, P["gold"])]
    out += [box(.3, 0, 1.05, .2, .06, .26, P["gold"]), sph(-.3, 0, 1.0, .16, .16, .16, P["pink"])]
    return out


def b_nightstand(v):
    c = _c(v, {"white": P["white"], "dark": P["wood_d"]}, P["wood"])
    return [box(0, 0, .28, .45, .4, .5, c, main=True), box(0, -.202, .4, .38, .01, .16, P["wood_d"]),
            sph(0, -.21, .4, .04, .03, .04, P["gold"]), cyl(.1, 0, .6, .12, .12, .14, P["cream"]),
            cone(.1, 0, .76, .2, .2, .16, P["yellow"], glow=True), box(-.12, 0, .55, .14, .1, .06, P["red"])]


def b_double_bed(v):
    c = _c(v, {"blue": P["sky"], "pink": P["pink"], "green": P["green"], "yellow": P["yellow"]}, P["lilac"])
    return [box(0, 0, .2, 1.6, 2.1, .3, P["wood"]), box(0, .02, .42, 1.5, 2.0, .16, P["white"]),
            box(0, -.25, .52, 1.56, 1.5, .1, c, main=True), box(0, -.98, .3, 1.56, .04, .5, c, main=True),
            box(-.36, .7, .56, .6, .36, .14, P["white"]), box(.36, .7, .56, .6, .36, .14, P["white"]),
            box(0, 1.04, .7, 1.7, .1, 1.1, P["wood_d"]), box(0, -1.05, .25, 1.6, .06, .4, P["wood_d"])]


def b_bunk_bed(v):
    c = _c(v, {"blue": P["blue"], "pink": P["pink"]}, P["red"])
    out = []
    for z in (.3, 1.4):
        out += [box(0, 0, z, 1.0, 2.0, .14, P["wood"]), box(0, .02, z + .12, .92, 1.9, .1, P["white"]),
                box(0, -.25, z + .18, .96, 1.4, .06, c, main=True), box(0, .7, z + .21, .6, .3, .1, P["white"])]
    out += [cyl(sx * .5, sy * 1.0, 1.0, .07, .07, 2.0, P["wood_d"]) for sx in (-1, 1) for sy in (-1, 1)]
    out += [box(.55, -.6, .9 + k * .3, .04, .4, .04, P["wood_d"]) for k in range(4)]
    out += [box(0, 0, 1.8, 1.0, .04, .2, P["wood_d"], rot=(0, 0, 0))]
    return out


def b_crib(v):
    c = _c(v, {"pink": P["pink_l"], "blue": P["sky"]}, P["white"])
    out = [box(0, 0, .45, 1.2, .65, .1, c, main=True), box(0, 0, .52, 1.1, .6, .08, P["sky"])]
    out += [cyl(-.55 + k * .1, sy * .32, .7, .025, .025, .5, c, main=True) for k in range(12) for sy in (-1, 1)]
    out += [box(0, sy * .32, .97, 1.2, .05, .05, c, main=True) for sy in (-1, 1)]
    out += [box(sx * .6, 0, .5, .06, .66, 1.0, c, main=True) for sx in (-1, 1)]
    return out


def b_rug_round(v):
    c = _c(v, {"blue": P["blue"], "pink": P["pink"], "green": P["green"], "purple": P["lilac"]}, P["orange"])
    return [cyl(0, 0, .005, 2.0, 2.0, .01, c, main=True), cyl(0, 0, .011, 1.4, 1.4, .004, P["cream"]),
            cyl(0, 0, .014, .8, .8, .004, c, main=True)]


def b_rug_long(v):
    c = _c(v, {"blue": P["navy"], "green": P["green_d"]}, P["red_d"])
    return [box(0, 0, .005, 2.4, 1.6, .01, c, main=True), box(0, 0, .011, 2.0, 1.2, .004, P["cream"]),
            box(0, 0, .014, 1.7, .9, .004, c, main=True), box(0, 0, .016, .5, .3, .004, P["gold"], rot=(0, 0, 45))]


# --------------------------------------------------------------------------- kitchen
def b_refrigerator(v):
    c = _c(v, {"red": P["red"], "mint": "#9fe0c0", "black": P["dark"], "steel": P["metal"]}, P["white"])
    return [box(0, 0, .9, .8, .7, 1.8, c, main=True), box(0, -.352, 1.25, .78, .01, .01, P["grey"]),
            box(.3, -.37, 1.5, .04, .04, .4, P["metal"]), box(.3, -.37, .8, .04, .04, .3, P["metal"]),
            box(-.15, -.356, 1.5, .14, .01, .14, P["yellow"]), box(.05, -.356, 1.6, .1, .01, .12, P["pink"]),
            box(-.1, -.356, .9, .2, .01, .14, P["paper"])]


def b_stove(v):
    c = _c(v, {"red": P["red"], "black": P["dark"], "mint": "#9fe0c0"}, P["white"])
    out = [box(0, 0, .45, .76, .65, .9, c, main=True), box(0, -.33, .4, .6, .01, .4, P["black"]),
           box(0, -.336, .4, .4, .006, .22, "#ff8a3a", glow=True), box(0, -.35, .64, .5, .03, .03, P["metal"]),
           box(0, .29, 1.0, .76, .06, .2, c, main=True)]
    out += [cyl(sx * .17, sy * .15 - .02, .91, .2, .2, .02, P["black"]) for sx in (-1, 1) for sy in (-1, 1)]
    out += [cyl(-.27 + k * .18, -.33, .82, .05, .05, .03, P["dark"], rot=(90, 0, 0)) for k in range(4)]
    return out


def b_kitchen_counter(v):
    c = _c(v, {"blue": P["sky"], "green": "#9fe0c0", "white": P["white"], "red": P["red"]}, P["wood"])
    out = [box(0, 0, .44, 1.8, .62, .88, c, main=True), box(0, -.02, .91, 1.86, .66, .05, P["cream"])]
    for k in range(3):
        x = -.6 + k * .6
        out += [box(x, -.312, .48, .54, .01, .7, P["white"] if c != P["white"] else P["grey"]),
                box(x + .18, -.322, .7, .04, .02, .12, P["metal"])]
    out += [box(-.5, 0, 1.0, .28, .2, .14, P["red"]), cyl(.5, .05, 1.02, .14, .14, .18, P["white"])]
    return out


def b_kitchen_sink(v):
    c = _c(v, {"blue": P["sky"], "white": P["white"]}, P["wood"])
    return [box(0, 0, .44, 1.0, .62, .88, c, main=True), box(0, -.02, .91, 1.06, .66, .05, P["cream"]),
            box(0, -.02, .9, .6, .4, .06, P["metal"]), box(0, -.02, .91, .52, .32, .04, "#8fb8d8"),
            cyl(0, .2, 1.05, .04, .04, .26, P["metal"]), box(0, .1, 1.17, .04, .22, .04, P["metal"]),
            box(-.25, -.312, .48, .4, .01, .7, P["white"]), box(.25, -.312, .48, .4, .01, .7, P["white"])]


def b_kitchen_island(v):
    c = _c(v, {"blue": P["navy"], "green": P["green_d"], "white": P["white"]}, P["wood_d"])
    return [box(0, 0, .44, 1.6, .9, .88, c, main=True), box(0, 0, .91, 1.76, 1.0, .06, P["white"]),
            cyl(-.4, -.1, .99, .3, .3, .1, P["white"]), sph(-.4, -.1, 1.05, .1, .1, .1, P["red"]),
            sph(-.34, -.06, 1.05, .1, .1, .1, P["orange"]), cyl(.4, 0, .96, .4, .3, .04, P["wood"]),
            box(.4, 0, 1.0, .16, .08, .05, P["orange"])]


def b_range_hood(v):
    return [pyr(0, 0, .2, .9, .5, .4, P["metal"], main=True), box(0, .05, .7, .3, .3, .6, P["metal"]),
            box(0, -.1, .02, .9, .5, .04, P["grey_d"])]


def b_spice_rack(v):
    out = [box(0, 0, 0, .6, .12, .03, P["wood"], main=True), box(0, 0, .2, .6, .12, .03, P["wood"], main=True),
           box(0, .05, .1, .6, .02, .4, P["wood_d"])]
    cols = [P["red"], P["yellow"], P["green"], P["orange"], P["brown"], P["red_d"]]
    out += [cyl(-.24 + k * .095, -.01, .065 + 0.2 * (k // 6), .06, .06, .1, cols[k % 6]) for k in range(6)]
    out += [cyl(-.24 + k * .095, -.01, .265, .06, .06, .1, cols[(k + 3) % 6]) for k in range(6)]
    return out


def b_cutting_board(v):
    return [box(0, 0, .015, .42, .28, .03, P["wood"], main=True), cyl(.2, 0, .015, .06, .06, .03, P["wood"]),
            cyl(-.08, 0, .05, .08, .08, .04, P["red"]), cyl(-.03, .02, .05, .08, .08, .04, P["red"]),
            box(.06, -.04, .04, .1, .04, .03, P["orange"]), box(.09, .06, .04, .2, .03, .012, P["metal"]),
            box(.21, .06, .045, .08, .03, .02, P["dark"])]


def b_knife_block(v):
    return [box(0, 0, .12, .14, .2, .24, P["wood"], main=True, rot=(-15, 0, 0))] + \
        [box(x, .02, .28, .025, .04, .1, P["black"]) for x in (-.04, 0, .04)]


def b_blender(v):
    c = _c(v, {"red": P["red"], "white": P["white"]}, P["teal"])
    return [box(0, 0, .07, .18, .18, .14, c, main=True), cyl(0, 0, .26, .15, .15, .24, P["glass"]),
            cyl(0, 0, .2, .13, .13, .1, P["pink"]), cyl(0, 0, .4, .16, .16, .04, P["dark"]),
            cyl(0, -.092, .07, .03, .03, .01, P["white"], rot=(90, 0, 0))]


def b_stand_mixer(v):
    c = _c(v, {"red": P["red"], "mint": "#9fe0c0", "yellow": P["yellow"]}, P["pink"])
    return [box(0, .02, .02, .22, .3, .04, c, main=True), box(0, .12, .17, .1, .1, .3, c, main=True),
            box(0, .0, .34, .14, .34, .14, c, main=True), cyl(0, -.07, .1, .18, .18, .14, P["metal"]),
            cyl(0, -.07, .22, .02, .02, .14, P["metal"])]


def b_rice_cooker(v):
    return [cyl(0, 0, .1, .28, .28, .2, P["white"], main=True), sph(0, 0, .2, .28, .28, .08, P["white"]),
            box(0, -.14, .1, .1, .02, .06, P["screen"], glow=True), box(0, 0, .25, .1, .03, .03, P["grey_d"])]


def b_fruit_bowl(v):
    return [cyl(0, 0, .04, .32, .32, .08, P["wood"], main=True), sph(-.06, 0, .1, .1, .1, .1, P["red"]),
            sph(.07, .03, .1, .1, .1, .1, P["orange"]), sph(0, -.06, .1, .09, .09, .09, P["green"]),
            cyl(.02, .06, .13, .04, .04, .14, P["yellow"], rot=(0, 70, 30))]


def b_water_cooler(v):
    return [box(0, 0, .5, .34, .34, 1.0, P["white"], main=True), cyl(0, 0, 1.25, .3, .3, .45, "#8fd4ee"),
            cyl(0, 0, 1.03, .12, .12, .06, "#8fd4ee"), box(-.06, -.18, .75, .05, .04, .05, P["blue"]),
            box(.06, -.18, .75, .05, .04, .05, P["red"]), box(0, -.18, .55, .2, .02, .1, P["grey_d"])]


def b_dish_rack(v):
    out = [box(0, 0, .02, .42, .3, .04, P["metal"], main=True)]
    out += [cyl(-.12 + k * .06, 0, .13, .2, .2, .015, [P["white"], P["sky"], P["pink"]][k % 3], rot=(90, 0, 0))
            for k in range(5)]
    return out + [cyl(.17, .08, .08, .07, .07, .1, P["yellow"])]


def b_trash_bin_pedal(v):
    c = _c(v, {"red": P["red"], "white": P["white"]}, P["metal"])
    return [cyl(0, 0, .3, .32, .32, .6, c, main=True), sph(0, 0, .6, .33, .33, .06, c, main=True),
            box(0, -.17, .04, .14, .06, .03, P["dark"])]


def b_cookie_jar(v):
    return [cyl(0, 0, .1, .2, .2, .2, P["glass"], main=True), cyl(0, 0, .21, .17, .17, .03, P["red"]),
            sph(0, 0, .24, .05, .05, .05, P["red"]), cyl(-.03, 0, .06, .08, .08, .015, P["tan"], rot=(80, 0, 0)),
            cyl(.04, .02, .1, .08, .08, .015, P["tan"], rot=(70, 20, 0))]


# --------------------------------------------------------------------------- bathroom
def b_bathtub(v):
    c = _c(v, {"pink": P["pink_l"], "blue": P["sky"]}, P["white"])
    out = [box(0, 0, .3, 1.7, .8, .5, c, main=True), box(0, 0, .5, 1.5, .62, .14, "#9fd8ee", glow=True),
           cyl(.74, 0, .66, .04, .04, .3, P["metal"]), box(.68, 0, .82, .16, .04, .04, P["metal"])]
    out += [sph(x, y, .6, .14, .14, .1, P["white"]) for x, y in ((-.3, .1), (-.15, -.1), (0, .12), (.2, 0))]
    out += [sph(sx * .7, sy * .3, .04, .1, .1, .08, P["gold"]) for sx in (-1, 1) for sy in (-1, 1)]
    return out + [box(-.4, 0, .63, .14, .1, .1, P["yellow"])]


def b_toilet(v):
    c = _c(v, {"pink": P["pink_l"], "blue": P["sky"]}, P["white"])
    return [cyl(0, -.05, .2, .32, .4, .4, c, main=True), cyl(0, -.08, .42, .4, .5, .06, c, main=True),
            cyl(0, -.08, .45, .3, .38, .02, "#9fd8ee"), box(0, .22, .6, .42, .2, .4, c, main=True),
            box(0, .22, .81, .44, .22, .04, c), box(.15, .11, .72, .06, .02, .02, P["metal"]),
            box(0, .17, .7, .4, .04, .5, c, rot=(-8, 0, 0))]


def b_bathroom_sink(v):
    return [cyl(0, 0, .4, .14, .14, .8, P["white"], main=True), cyl(0, -.04, .86, .55, .44, .14, P["white"],
                                                                       main=True),
            cyl(0, -.04, .93, .42, .32, .02, "#9fd8ee"), cyl(0, .15, 1.0, .03, .03, .16, P["metal"]),
            box(0, .1, 1.07, .03, .12, .03, P["metal"]), box(0, .25, 1.4, .5, .03, .6, "#cfe8f5", glow=True),
            box(0, .27, 1.4, .56, .02, .66, P["white"])]


def b_shower(v):
    return [box(0, 0, .03, .9, .9, .06, P["white"], main=True), box(0, .44, 1.0, .9, .02, 2.0, "#cfe8f5"),
            box(-.44, 0, 1.0, .02, .9, 2.0, "#cfe8f5"), box(.2, -.44, 1.0, .5, .02, 2.0, "#bfe6f5", glow=True),
            cyl(0, .4, 1.8, .02, .02, .4, P["metal"]), cyl(0, .3, 2.0, .16, .16, .03, P["metal"]),
            box(-.42, -.3, 1.2, .02, .3, .02, P["metal"])]


def b_towel_rack(v):
    c = _c(v, {"blue": P["blue"], "pink": P["pink"], "yellow": P["yellow"]}, P["teal"])
    return [cyl(-.3, 0, .75, .03, .03, 1.5, P["metal"]), cyl(.3, 0, .75, .03, .03, 1.5, P["metal"]),
            box(0, 0, .02, .7, .3, .04, P["metal"]), cyl(0, 0, 1.2, .025, .025, .62, P["metal"], rot=(0, 90, 0)),
            box(-.1, 0, .95, .34, .05, .5, c, main=True), box(.16, -.02, 1.0, .2, .05, .4, P["white"])]


def b_toilet_paper(v):
    return [cyl(0, 0, .05, .12, .12, .1, P["white"], main=True, rot=(90, 0, 0)),
            cyl(0, 0, .05, .04, .04, .102, "#c8a878", rot=(90, 0, 0)), box(0, -.04, .02, .1, .002, .06, P["white"])]


def b_rubber_plant_bath(v):
    return [box(0, 0, .05, .3, .2, .1, P["white"], main=True), box(-.06, 0, .14, .1, .08, .1, P["pink"]),
            cyl(.07, 0, .16, .06, .06, .12, P["sky"]), cyl(.07, 0, .24, .03, .03, .04, P["white"])]


# --------------------------------------------------------------------------- bedroom / room things
def b_record_player(v):
    return [box(0, 0, .05, .45, .36, .1, P["wood"], main=True), cyl(-.05, 0, .11, .3, .3, .02, P["black"]),
            cyl(-.05, 0, .125, .1, .1, .01, P["red"]), cyl(.17, .1, .13, .03, .03, .04, P["metal"]),
            box(.12, .02, .14, .02, .2, .015, P["metal"], rot=(0, 0, 25))]


def b_speaker(v):
    c = _c(v, {"white": P["white"], "wood": P["wood"]}, P["black"])
    return [box(0, 0, .5, .4, .36, 1.0, c, main=True), cyl(0, -.185, .3, .3, .3, .02, P["grey_d"], rot=(90, 0, 0)),
            cyl(0, -.19, .3, .12, .12, .02, P["dark"], rot=(90, 0, 0)),
            cyl(0, -.185, .75, .14, .14, .02, P["grey_d"], rot=(90, 0, 0))]


def b_game_console(v):
    c = _c(v, {"white": P["white"], "purple": P["purple"]}, P["dark"])
    return [box(0, 0, .04, .4, .3, .08, c, main=True), box(.12, -.151, .04, .06, .004, .02, P["screen"], glow=True),
            box(-.18, -.25, .025, .2, .1, .05, P["grey_d"]), sph(-.23, -.25, .055, .04, .04, .02, P["red"]),
            sph(-.13, -.25, .055, .04, .04, .02, P["blue"])]


def b_poster(v):
    designs = {"stars": (P["navy"], P["yellow"]), "cat": (P["pink"], P["white"]), "band": (P["black"], P["red"]),
               "planet": (P["purple"], P["orange"])}
    bg, fg = designs.get(v, designs["stars"])
    out = [box(0, 0, .45, .6, .01, .84, bg, main=True), box(0, -.01, .6, .44, .004, .1, fg)]
    if v == "planet":
        out += [cyl(0, -.012, .35, .3, .3, .004, fg, rot=(90, 0, 0)), box(0, -.014, .35, .5, .004, .04, P["yellow"])]
    elif v == "cat":
        out += [sph(0, -.012, .32, .28, .01, .24, fg), pyr(-.09, -.012, .46, .1, .01, .1, fg, rot=(-90, 0, 0)),
                pyr(.09, -.012, .46, .1, .01, .1, fg, rot=(-90, 0, 0))]
    elif v == "band":
        out += [box(0, -.012, .3, .3, .004, .3, P["white"], rot=(0, 45, 0))]
    else:
        out += [box(x, -.012, z, .05, .004, .05, fg, rot=(0, 45, 0)) for x, z in ((-.15, .3), (.1, .4), (.18, .15),
                                                                                (-.05, .18))]
    return out


def b_string_lights(v):
    out = [cyl(0, 0, .0, .012, .012, 2.4, P["dark"], rot=(0, 90, 0))]
    cols = [P["yellow"], P["pink"], P["sky"], P["green"], P["orange"]]
    for k in range(13):
        x = -1.15 + k * .19
        z = -.12 * math.sin(math.pi * (k % 6.5) / 6.5)
        out.append(sph(x, 0, z - .04, .06, .06, .08, cols[k % 5] if v != "warm" else P["glowy"], glow=True))
    return out


def b_photo_frames(v):
    return [box(-.25, 0, .15, .2, .03, .26, P["wood_d"], main=True), box(-.25, -.016, .15, .15, .004, .2, P["sky"]),
            box(.05, 0, .25, .26, .03, .2, P["gold"]), box(.05, -.016, .25, .2, .004, .14, P["pink"]),
            box(.28, 0, .08, .16, .03, .16, P["dark"]), box(.28, -.016, .08, .11, .004, .11, P["green"])]


def b_plush_pile(v):
    return [sph(0, 0, .15, .3, .25, .3, P["pink"], main=True), sph(0, 0, .35, .2, .18, .18, P["pink"]),
            sph(-.06, -.04, .43, .06, .05, .06, P["pink"]), sph(.06, -.04, .43, .06, .05, .06, P["pink"]),
            sph(.28, .05, .12, .24, .2, .24, P["sky"]), sph(.28, .05, .28, .16, .15, .15, P["sky"]),
            sph(-.27, .05, .1, .2, .18, .2, P["yellow"]), sph(-.27, .05, .25, .14, .13, .13, P["yellow"])]


def b_toy_blocks(v):
    cols = [P["red"], P["blue"], P["yellow"], P["green"]]
    out = [box(-.12 + (k % 3) * .12, 0, .05 + (k // 3) * .1, .1, .1, .1, cols[k % 4], rot=(0, 0, (k * 17) % 20))
           for k in range(5)]
    return out + [pyr(0, 0, .25, .1, .1, .1, P["orange"])]


def b_desk_organizer(v):
    return [cyl(0, 0, .06, .09, .09, .12, P["teal"], main=True), cyl(-.01, 0, .16, .008, .008, .12, P["yellow"]),
            cyl(.02, .01, .16, .008, .008, .12, P["red"]), box(.14, 0, .05, .12, .12, .1, P["pink"]),
            box(.14, 0, .1, .1, .1, .006, P["yellow"])]


def b_laptop_open(v):
    return [box(0, 0, .01, .34, .24, .02, P["grey"], main=True), box(0, .11, .13, .34, .02, .24, P["grey"],
                                                                     rot=(-15, 0, 0)),
            box(0, .1, .13, .3, .006, .2, P["screen"], glow=True, rot=(-15, 0, 0)),
            box(0, -.03, .022, .28, .12, .004, P["dark"])]


def b_bookshelf_low(v):
    c = _c(v, {"white": P["white"], "dark": P["wood_d"]}, P["wood"])
    out = [box(0, 0, .4, 1.2, .3, .8, c, main=True), box(0, -.03, .4, 1.1, .26, .72, P["wood_d"]),
           box(0, -.04, .4, 1.1, .26, .04, c)]
    cols = [P["red"], P["blue"], P["green"], P["yellow"], P["purple"], P["teal"]]
    for row, z in enumerate((.18, .58)):
        out += [box(-.48 + k * .075, -.075, z, .06, .2, .3 - (k % 3) * .03, cols[(k + row) % 6]) for k in range(9)]
    out += [sph(.35, 0, .86, .18, .18, .14, P["green"]), cyl(.35, 0, .82, .12, .12, .06, P["white"])]
    return out


def b_window_curtains(v):
    c = _c(v, {"blue": P["blue"], "pink": P["pink"], "green": P["green"], "yellow": P["yellow"]}, P["red_d"])
    return [box(0, 0, 1.0, 1.4, .06, 1.3, P["white"]), box(0, -.03, 1.0, 1.24, .02, 1.14, "#bfe6f5", glow=True),
            box(0, -.04, 1.0, .05, .03, 1.14, P["white"]), box(0, -.04, 1.0, 1.24, .03, .05, P["white"]),
            box(-.78, -.07, .95, .34, .06, 1.6, c, main=True), box(.78, -.07, .95, .34, .06, 1.6, c, main=True),
            cyl(0, -.08, 1.78, .03, .03, 2.0, P["wood_d"], rot=(0, 90, 0))]


def b_ceiling_fan(v):
    out = [cyl(0, 0, .3, .04, .04, .6, P["grey_d"]), cyl(0, 0, 0, .22, .22, .14, P["wood_d"], main=True),
           sph(0, 0, -.12, .16, .16, .12, P["glowy"], glow=True)]
    out += [box(.4 * math.cos(math.radians(a)), .4 * math.sin(math.radians(a)), .02, .6, .14, .02, P["wood"],
                rot=(0, 0, a)) for a in (0, 90, 180, 270)]
    return out


def b_grandfather_clock(v):
    return [box(0, 0, 1.0, .5, .36, 2.0, P["wood_d"], main=True), cyl(0, -.19, 1.6, .36, .36, .02, P["cream"],
                                                                        rot=(90, 0, 0)),
            box(0, -.2, 1.65, .02, .006, .13, P["black"]), box(.04, -.2, 1.6, .1, .006, .02, P["black"]),
            box(0, -.18, .85, .26, .01, .7, "#3a2a20"), cyl(0, -.19, .65, .14, .14, .02, P["gold"], rot=(90, 0, 0)),
            cyl(0, -.19, .9, .01, .01, .4, P["gold"]), pyr(0, 0, 2.1, .56, .4, .2, P["wood_d"])]


def b_umbrella_stand(v):
    return [cyl(0, 0, .25, .26, .26, .5, P["grey_d"], main=True), cyl(-.04, 0, .7, .03, .03, .6, P["red"]),
            cyl(.05, .02, .72, .03, .03, .64, P["blue"]), sph(-.04, 0, 1.0, .1, .1, .1, P["red"]),
            sph(.05, .02, 1.04, .1, .1, .1, P["blue"])]


def b_shoe_rack(v):
    out = [box(0, 0, .2, .8, .3, .04, P["wood"], main=True), box(0, 0, .02, .8, .3, .04, P["wood"], main=True),
           box(-.38, 0, .2, .04, .3, .4, P["wood_d"]), box(.38, 0, .2, .04, .3, .4, P["wood_d"])]
    cols = [P["red"], P["white"], P["blue"], P["pink"]]
    out += [box(-.25 + k * .17, 0, .27, .12, .26, .1, cols[k]) for k in range(4)]
    return out


def b_pet_bowl(v):
    return [cyl(0, 0, .03, .2, .2, .06, P["red"], main=True), cyl(0, 0, .055, .15, .15, .01, P["tan_d"]),
            box(0, -.1, .03, .08, .004, .03, P["white"])]


def b_tissue_box(v):
    return [box(0, 0, .06, .24, .12, .12, P["sky"], main=True), sph(0, 0, .14, .08, .05, .08, P["white"])]


def b_vase(v):
    c = _c(v, {"blue": P["blue"], "white": P["white"], "green": P["teal"]}, P["red_d"])
    return [cyl(0, 0, .03, .14, .14, .06, c, main=True), sph(0, 0, .18, .26, .26, .3, c, main=True),
            cyl(0, 0, .38, .1, .1, .14, c, main=True), cyl(0, 0, .45, .14, .14, .03, P["gold"])]


def b_candle_set(v):
    out = [cyl(0, 0, .01, .3, .3, .02, P["gold"])]
    for x, h in ((-.08, .2), (.0, .28), (.08, .16)):
        out += [cyl(x, 0, .02 + h / 2, .05, .05, h, P["cream"], main=True),
                cone(x, 0, .02 + h + .03, .03, .03, .06, P["flame"], glow=True)]
    return out


# --------------------------------------------------------------------------- the catalogue
_N = ("toy", "car", "doll", "dog", "dollhouse")
MORE = {
    "armchair": _e("Armchair", ["armchair", "arm chair", "easy chair", "recliner", "comfy chair"], .95, b_armchair,
                   "Furniture", "near", "floor", ("red", "blue", "green", "pink", "brown")),
    "couch": _e("Couch", ["couch", "sofa", "settee"], .95, b_couch, "Furniture", "near", "floor",
                ("teal", "blue", "green", "pink", "grey", "purple"), ("potato", "surfing", "cushion")),
    "loveseat": _e("Loveseat", ["loveseat", "love seat", "small sofa"], .9, b_loveseat, "Furniture", "near", "floor",
                   ("purple", "blue", "green", "red")),
    "coffee_table": _e("Coffee table", ["coffee table", "low table"], .45, b_coffee_table, "Furniture", "near",
                       "floor", ("wood", "white", "dark")),
    "side_table": _e("Side table", ["side table", "end table", "round table"], .58, b_side_table, "Furniture", "near"),
    "bookcase": _e("Bookcase", ["bookcase", "tall bookshelf", "library shelf", "book shelf", "bookshelf"], 1.95,
                   b_bookcase, "Furniture", "wall", "floor", ("wood", "white", "dark")),
    "bookshelf_low": _e("Low bookshelf", ["low bookshelf", "low shelf", "book cabinet"], .95, b_bookshelf_low,
                        "Furniture", "wall", "floor", ("wood", "white", "dark")),
    "flat_tv": _e("TV on a stand", ["flat tv", "flat screen", "television", "tv", "telly", "big tv"], 1.32,
                  b_tv, "Home", "wall", "floor", (), ("show", "station", "studio", "remote", "dinner", "host",
                                                      "crew", "series", "channel", "news")),
    "crt_tv": _e("Old TV", ["old tv", "crt tv", "retro tv", "old television", "tube tv"], .8, b_crt_tv, "Home", "near",
                 "table"),
    "floor_lamp_tall": _e("Standing lamp", ["standing lamp", "floor lamp", "tall lamp", "reading lamp"], 1.82,
                          b_floor_lamp_tall, "Home", "near", "floor", ("cream", "red", "white", "green")),
    "bean_bag": _e("Bean bag", ["bean bag", "beanbag", "bean bag chair"], .62, b_bean_bag, "Furniture", "near",
                   "floor", ("purple", "blue", "red", "green", "yellow")),
    "ottoman": _e("Ottoman", ["ottoman", "pouf", "footstool", "foot stool"], .44, b_ottoman, "Furniture", "near"),
    "rocking_chair": _e("Rocking chair", ["rocking chair", "rocker"], 1.2, b_rocking_chair, "Furniture", "near"),
    "piano": _e("Piano", ["piano", "upright piano"], 1.35, b_piano, "Music", "wall", "floor",
                ("black", "white", "brown"), ("grand", "keyboard", "lesson", "key", "tiles")),
    "fireplace": _e("Fireplace", ["fireplace", "hearth", "fire place", "mantelpiece"], 1.45, b_fireplace, "Home",
                    "wall", "floor", ("stone", "brick", "white")),
    "coat_rack": _e("Coat rack", ["coat rack", "coat stand", "coat hanger"], 1.85, b_coat_rack, "Home",
                    "near"),
    "standing_mirror": _e("Standing mirror", ["mirror", "standing mirror", "full length mirror", "vanity mirror"],
                          1.7, b_mirror, "Home", "wall", "floor", (), ("magic", "house", "maze", "rear", "side",
                                                                      "car", "ball", "selfie", "funhouse", "image")),
    "clothes_rail": _e("Clothes rail", ["clothes rail", "clothes rack", "clothing rack", "rack of clothes",
                                        "wardrobe rail", "closet"], 1.6, b_clothes_rail, "Home", "wall", "floor"),
    "wall_shelf": _e("Wall shelf", ["wall shelf", "floating shelf", "shelf"], .36, b_wall_shelf, "Home", "wall",
                     "wall", (), ("book", "bookshelf", "life", "continental", "ice", "supermarket", "store", "shop")),
    "houseplant": _e("Houseplant", ["houseplant", "house plant", "potted plant", "pot plant", "indoor plant",
                                    "plant pot"], 1.15, b_houseplant, "Plants", "near", "floor",
                     ("terracotta", "white", "blue", "red"), ("power", "nuclear", "factory", "processing", "eating",
                                                              "carnivorous", "meat")),
    "monstera": _e("Monstera", ["monstera", "big leaf plant", "swiss cheese plant", "leafy plant"], 1.4, b_monstera,
                   "Plants", "near"),
    "potted_cactus": _e("Potted cactus", ["potted cactus", "small cactus", "cactus pot", "succulent"], .3,
                        b_potted_cactus, "Plants", "scatter", "table"),
    "hanging_plant": _e("Hanging plant", ["hanging plant", "hanging basket", "trailing plant", "ivy pot"], .9,
                        b_hanging_plant, "Plants", "near"),
    "fish_tank": _e("Fish tank", ["fish tank", "aquarium", "fishtank"], 1.35, b_fish_tank, "Home", "wall", "floor",
                    (), ("public", "giant", "city", "visit", "trip", "museum", "shark")),
    "cat_bed": _e("Cat bed", ["cat bed", "pet cushion"], .2, b_cat_bed, "Pets", "near", "floor",
                  ("pink", "blue", "grey")),
    "cat_tree": _e("Cat tree", ["cat tree", "cat tower", "cat climber"], 1.6, b_cat_tree, "Pets",
                   "near"),
    "pet_bowl": _e("Pet bowl", ["pet bowl", "cat bowl", "dog bowl", "food bowl", "water bowl"], .06, b_pet_bowl,
                   "Pets", "scatter"),
    "laundry_basket": _e("Laundry basket", ["laundry basket", "laundry", "clothes basket", "hamper",
                                            "dirty clothes"], .6, b_laundry_basket, "Home", "near", "floor",
                         ("white", "blue", "pink"), ("detergent", "room", "mat", "machine", "day")),
    "ironing_board": _e("Ironing board", ["ironing board", "iron"], 1.06, b_ironing_board, "Home", "near", "floor",
                        (), ("man", "pumping", "golf", "age", "throne", "maiden", "bar", "fist")),
    "vacuum": _e("Vacuum cleaner", ["vacuum", "vacuum cleaner", "hoover", "hoover vacuum"], 1.08, b_vacuum, "Home",
                 "near", "floor", ("red", "purple", "yellow"), ("space", "tube", "sealed", "chamber", "of")),
    "radiator": _e("Radiator", ["radiator", "heating"], .66, b_radiator, "Home", "wall"),
    "desk": _e("Desk", ["desk", "writing desk", "study desk", "work desk", "computer desk"], .78, b_desk, "Furniture",
               "near", "floor", ("wood", "white", "dark"), ("front", "help", "reception", "school", "lamp", "fan",
                                                            "toy", "organizer", "job", "chair")),
    "office_chair": _e("Office chair", ["office chair", "desk chair", "swivel chair", "computer chair"], 1.18, b_office_chair, "Furniture", "near", "floor",
                       ("black", "blue", "red", "pink")),
    "dining_table": _e("Dining table", ["dining table", "kitchen table", "dinner table", "big table"], .9,
                       b_dining_table, "Furniture", "near", "floor", ("wood", "white", "dark")),
    "dining_chair": _e("Dining chair", ["dining chair", "kitchen chair", "wooden chair"], 1.03, b_dining_chair,
                       "Furniture", "near", "floor", ("wood", "white", "dark", "red")),
    "bar_stool": _e("Bar stool", ["bar stool", "barstool", "high stool", "counter stool"], .8, b_bar_stool,
                    "Furniture", "near", "floor", ("red", "blue", "black")),
    "wardrobe": _e("Wardrobe", ["wardrobe", "armoire", "closet cabinet"], 2.06, b_wardrobe, "Furniture",
                   "wall", "floor", ("wood", "white", "dark", "blue"), ("malfunction", "change")),
    "dresser": _e("Dresser", ["dresser", "chest of drawers", "drawers", "vanity"], 1.15, b_dresser,
                  "Furniture", "wall", "floor", ("wood", "white", "dark", "pink"), ("salad", "window")),
    "nightstand": _e("Nightstand", ["nightstand", "bedside table", "night stand", "bedside cabinet"], .84,
                     b_nightstand, "Furniture", "near", "floor", ("wood", "white", "dark")),
    "double_bed": _e("Double bed", ["double bed", "big bed", "queen bed", "king bed", "bed"], 1.25, b_double_bed,
                     "Furniture", "wall", "floor", ("purple", "blue", "pink", "green", "yellow"),
                     ("sea", "river", "flower", "hospital", "bunk", "water", "nail", "sun", "tanning", "bug",
                      "time", "test", "hot", "bedrock", "cat", "dog", "pet", "baby", "under", "flat", "truck")),
    "bunk_bed": _e("Bunk bed", ["bunk bed", "bunk beds", "bunks"], 1.9, b_bunk_bed, "Furniture", "wall", "floor",
                   ("red", "blue", "pink")),
    "crib": _e("Crib", ["crib", "cot", "baby bed", "cradle"], 1.0, b_crib, "Furniture", "near", "floor",
               ("white", "pink", "blue"), ("sheet", "notes")),
    "rug_round": _e("Round rug", ["round rug", "circle rug", "round carpet"], .02, b_rug_round, "Home", "near", "floor",
                    ("orange", "blue", "pink", "green", "purple")),
    "rug_long": _e("Carpet", ["carpet", "persian rug", "big rug", "area rug"], .02, b_rug_long, "Home", "near",
                   "floor", ("red", "blue", "green"), ("red", "magic", "flying", "bomb")),
    "refrigerator": _e("Refrigerator", ["refrigerator", "fridge", "freezer", "icebox"], 1.8, b_refrigerator,
                       "Kitchen", "wall", "floor", ("white", "red", "mint", "black", "steel"),
                       ("magnet", "chest", "walk", "in", "deep", "bag")),
    "stove": _e("Stove", ["stove", "oven", "cooker", "range", "cooking stove"], 1.1, b_stove, "Kitchen", "wall",
                "floor", ("white", "red", "black", "mint"), ("microwave", "pizza", "toaster", "dutch", "brick",
                                                             "wood", "camp", "mitt", "glove", "bread", "baked")),
    "kitchen_counter": _e("Kitchen counter", ["kitchen counter", "countertop", "kitchen cabinet", "cabinets",
                                              "worktop", "kitchen unit"], .94, b_kitchen_counter, "Kitchen", "wall",
                          "floor", ("wood", "blue", "green", "white", "red")),
    "kitchen_sink": _e("Kitchen sink", ["kitchen sink", "sink", "washing up"], 1.2, b_kitchen_sink, "Kitchen", "wall",
                       "floor", ("wood", "blue", "white"), ("bathroom", "everything", "hole", "heat")),
    "kitchen_island": _e("Kitchen island", ["kitchen island", "island counter", "breakfast bar"], 1.1,
                         b_kitchen_island, "Kitchen", "near", "floor", ("wood", "blue", "green", "white")),
    "range_hood": _e("Range hood", ["range hood", "cooker hood", "extractor hood", "exhaust hood"], 1.0, b_range_hood,
                     "Kitchen", "wall", "wall"),
    "spice_rack": _e("Spice rack", ["spice rack", "spices", "spice shelf", "spice jars"], .34, b_spice_rack, "Kitchen",
                     "wall", "wall"),
    "cutting_board": _e("Cutting board", ["cutting board", "chopping board", "chopped vegetables"], .06,
                        b_cutting_board, "Kitchen", "scatter", "table"),
    "knife_block": _e("Knife block", ["knife block", "kitchen knives", "knives"], .34, b_knife_block, "Kitchen",
                      "scatter", "table"),
    "blender": _e("Blender", ["blender", "smoothie maker"], .42, b_blender, "Kitchen", "scatter", "table",
                  ("teal", "red", "white"), ("3d", "software", "program", "render")),
    "stand_mixer": _e("Stand mixer", ["stand mixer", "mixer", "food mixer", "cake mixer"], .42, b_stand_mixer,
                      "Kitchen", "scatter", "table", ("pink", "red", "mint", "yellow"), ("dj", "sound", "audio",
                                                                                      "cement", "concrete")),
    "rice_cooker": _e("Rice cooker", ["rice cooker", "slow cooker", "crock pot", "instant pot"], .3, b_rice_cooker,
                      "Kitchen", "scatter", "table"),
    "fruit_bowl": _e("Fruit bowl", ["fruit bowl", "bowl of fruit", "fruit basket", "fruits", "fruit"], .18,
                     b_fruit_bowl, "Food", "scatter", "table", (), ("fly", "bat", "punch", "ninja", "salad", "juice",
                                                                    "tree", "stand", "loop")),
    "water_cooler": _e("Water cooler", ["water cooler", "water dispenser"], 1.5, b_water_cooler,
                       "Office", "wall", "floor"),
    "dish_rack": _e("Dish rack", ["dish rack", "clean dishes"], .24, b_dish_rack,
                    "Kitchen", "scatter", "table", (), ("satellite", "tectonic")),
    "trash_bin_pedal": _e("Pedal bin", ["pedal bin", "kitchen bin", "steel bin", "rubbish bin", "garbage bin"], .64,
                          b_trash_bin_pedal, "Kitchen", "near", "floor", ("steel", "red", "white")),
    "cookie_jar": _e("Cookie jar", ["cookie jar", "biscuit jar", "sweet jar"], .28, b_cookie_jar,
                     "Kitchen", "scatter", "table"),
    "bathtub": _e("Bathtub", ["bathtub", "bath tub", "bath", "bubble bath", "tub"], .86, b_bathtub, "Bathroom", "wall",
                  "floor", ("white", "pink", "blue"), ("bomb", "salt", "time", "blood", "towel", "mat", "robe",
                                                       "room", "toy", "hot", "pot", "ice", "cream")),
    "toilet": _e("Toilet", ["toilet", "loo", "lavatory", "potty", "toilet bowl"], .84, b_toilet, "Bathroom", "wall",
                 "floor", ("white", "pink", "blue"), ("paper", "roll", "brush", "humor", "humour", "sign", "water",
                                                      "seat", "break", "trained", "block", "tissue", "public")),
    "bathroom_sink": _e("Bathroom sink", ["bathroom sink", "wash basin", "washbasin", "basin", "vanity sink"], 1.72,
                        b_bathroom_sink, "Bathroom", "wall"),
    "shower": _e("Shower", ["shower", "shower cubicle", "shower stall"], 2.05, b_shower, "Bathroom", "wall", "floor",
                 (), ("meteor", "baby", "bridal", "thoughts", "rain", "head", "cap", "gel", "curtain", "song",
                      "singing", "star", "sun")),
    "towel_rack": _e("Towel rack", ["towel rack", "towel", "towels", "towel rail"], 1.5, b_towel_rack, "Bathroom",
                     "near", "floor", ("teal", "blue", "pink", "yellow"), ("beach", "throw", "paper")),
    "toilet_paper": _e("Toilet paper", ["toilet paper", "toilet roll", "loo roll", "tissue roll"], .1,
                       b_toilet_paper, "Bathroom", "scatter", "table"),
    "bath_toiletries": _e("Toiletries", ["toiletries", "shampoo", "soap", "bath products", "lotion"], .2,
                          b_rubber_plant_bath, "Bathroom", "scatter", "table", (), ("opera", "bar", "box", "bubble")),
    "record_player": _e("Record player", ["record player", "turntable", "gramophone", "vinyl player",
                                          "vinyl record"], .16, b_record_player, "Music", "scatter", "table"),
    "speaker": _e("Speaker", ["speaker", "loudspeaker", "speakers"], 1.0, b_speaker, "Music", "near",
                  "floor", ("black", "white", "wood"), ("public", "guest", "motivational", "keynote", "native",
                                                        "house", "of")),
    "game_console": _e("Game console", ["game console", "games console", "console", "gaming console",
                                        "video game"], .12, b_game_console, "Tech", "scatter", "table",
                       ("black", "white", "purple"), ("control", "spaceship", "mission", "ship", "arcade", "station")),
    "poster": _e("Poster", ["poster", "wall poster", "band poster", "movie poster"], .84, b_poster, "Home", "wall",
                 "wall", ("stars", "cat", "band", "planet"), ("boy", "girl", "child", "wanted", "campaign", "missing")),
    "string_lights": _e("String lights", ["string lights", "fairy lights", "party lights", "christmas lights",
                                          "garland lights"], .2, b_string_lights, "Home", "wall", "wall",
                        ("colour", "warm")),
    "photo_frames": _e("Photo frames", ["photo frames", "family photos", "framed photos", "photos"], .3,
                       b_photo_frames, "Home", "scatter", "table", (), ("album", "booth", "shoot", "camera")),
    "plush_pile": _e("Pile of plushies", ["plushies", "plush toys", "stuffed animals", "soft toys", "plushie",
                                          "stuffed toys"], .5, b_plush_pile, "Toys", "near"),
    "toy_blocks": _e("Toy blocks", ["toy blocks", "building blocks", "blocks", "alphabet blocks"], .3, b_toy_blocks,
                     "Toys", "scatter", "floor", (), ("city", "chain", "lego", "mental", "writer", "stumbling",
                                                     "road", "concrete", "cinder")),
    "desk_organizer": _e("Pen pot", ["pen pot", "desk organizer", "stationery"],
                         .2, b_desk_organizer, "Office", "scatter", "table"),
    "laptop_open": _e("Open laptop", ["open laptop", "laptop on a desk"], .24, b_laptop_open, "Tech", "scatter",
                      "table"),
    "window_curtains": _e("Window with curtains", ["window with curtains", "curtains", "curtained window",
                                                   "drapes"], 1.8, b_window_curtains, "Home", "wall", "wall",
                          ("red", "blue", "pink", "green", "yellow"), ("stage", "theatre", "theater", "shower")),
    "ceiling_fan": _e("Ceiling fan", ["ceiling fan"], .7, b_ceiling_fan, "Home", "near"),
    "grandfather_clock": _e("Grandfather clock", ["grandfather clock", "pendulum clock", "tall clock",
                                                  "longcase clock"], 2.2, b_grandfather_clock, "Home", "wall"),
    "umbrella_stand": _e("Umbrella stand", ["umbrella stand", "umbrellas"], 1.1, b_umbrella_stand, "Home", "near",
                         "floor", (), ("beach", "cocktail", "drink", "parasol")),
    "shoe_rack": _e("Shoe rack", ["shoe rack", "shoes", "sneakers", "shoe shelf"], .42, b_shoe_rack, "Home", "near",
                    "floor", (), ("horse", "snow", "tree", "string", "box", "shop", "store", "size", "drop")),
    "tissue_box": _e("Tissue box", ["tissue box", "tissues", "box of tissues"], .18, b_tissue_box, "Home", "scatter",
                     "table"),
    "vase": _e("Vase", ["vase", "urn", "ming vase", "ceramic vase"], .48, b_vase, "Home", "scatter", "table",
               ("red", "blue", "white", "green"), ("flowers", "flower", "bouquet", "roses")),
    "candle_set": _e("Candles", ["candles", "candle set", "three candles", "candlelight"], .34, b_candle_set, "Home",
                     "scatter", "table", (), ("birthday", "cake", "wax", "light", "vigil")),
}


# --------------------------------------------------------------------------- seasons (her room's decorations, home.py)
def b_christmas_tree(v):
    c = _c(v, {"white": "#e8eef2", "pink": P["pink_l"]}, P["green_d"])
    out = [box(0, 0, .14, .42, .42, .28, P["red"]), cyl(0, 0, .32, .08, .08, .2, P["brown"])]
    for k, (z, w) in enumerate(((.62, 1.05), (1.05, .82), (1.43, .58), (1.75, .34))):
        out.append(cone(0, 0, z, w, w, .55, c, main=True))
    cols = [P["red"], P["gold"], P["sky"], P["pink"], P["white"]]
    for k in range(14):                       # baubles round the cones, more of them low down
        a = k * 2.4
        z = .5 + (k / 14) * 1.25
        r = .48 * (1 - (z - .4) / 1.6) + .06
        out.append(sph(r * math.cos(a), r * math.sin(a) - .02, z, .09, .09, .09, cols[k % 5],
                       glow=k % 3 == 0))
    out.append(pyr(0, 0, 2.1, .2, .06, .2, P["gold"], glow=True))         # the star
    return out


def b_wreath(v):
    c = _c(v, {"gold": P["gold"]}, P["green_d"])
    out = []
    for k in range(12):
        a = 2 * math.pi * k / 12
        out.append(sph(.22 * math.cos(a), 0, .3 + .22 * math.sin(a), .16, .08, .16, c, main=True))
    out += [sph(.22 * math.cos(a), -.03, .3 + .22 * math.sin(a), .05, .05, .05, P["red"]) for a in (.6, 2.2, 3.8, 5.3)]
    out.append(box(0, -.03, .1, .16, .03, .1, P["red"]))                    # the bow
    return out


def b_snowman_plush(v):
    return [sph(0, 0, .14, .28, .26, .26, P["white"], main=True), sph(0, 0, .36, .2, .19, .19, P["white"]),
            cone(.0, -.11, .36, .03, .07, .03, P["orange"], rot=(90, 0, 0)),
            sph(-.04, -.08, .4, .025, .02, .025, P["black"]), sph(.04, -.08, .4, .025, .02, .025, P["black"]),
            cyl(0, 0, .48, .17, .17, .03, P["red"]), cyl(0, 0, .54, .1, .1, .1, P["red"]),
            box(0, -.02, .27, .24, .2, .04, P["red"])]                  # scarf


def b_flower_basket(v):
    out = [cyl(0, 0, .09, .4, .32, .18, P["wood"]), box(0, 0, .3, .04, .04, .34, P["wood"], rot=(0, 90, 0))]
    cols = [P["pink"], P["yellow"], P["white"], P["red"], "#b48ae8"]
    out += [sph(.12 * math.cos(k * 1.3), .1 * math.sin(k * 1.3), .22, .1, .1, .08, cols[k % 5], main=k == 0)
            for k in range(7)]
    return out


MORE.update({
    "christmas_tree": _e("Christmas tree", ["christmas tree", "xmas tree", "holiday tree", "decorated tree"], 2.2,
                         b_christmas_tree, "Party", "near", "floor", ("green", "white", "pink")),
    "wreath": _e("Wreath", ["wreath", "christmas wreath", "holiday wreath", "door wreath"], .6, b_wreath, "Party",
                 "wall", "wall", ("green", "gold"), ("laurel", "flower")),
    "snowman_plush": _e("Snowman plush", ["snowman plush", "toy snowman", "plush snowman", "snowman toy"], .58,
                        b_snowman_plush, "Toys", "near"),
    "flower_basket": _e("Flower basket", ["flower basket", "basket of flowers", "spring basket"], .5,
                        b_flower_basket, "Plants", "near", "floor"),
})

import stock_props as _stock  # noqa: E402
_stock.add_more(MORE, __name__)
