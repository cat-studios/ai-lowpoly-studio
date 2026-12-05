"""Stock props, part 3: town - street, shops, supermarket, office, school, hospital, transport, fun places
(2026-12-05). Rules: stock_props.py's docstring. Loaded by stock_props._merge_more - import stock_props, not this.
"""
import math

from stock_props import P, _e, box, cone, cyl, pyr, sph  # noqa: F401


def _c(v, opts, default):
    return opts.get(v, default)


def _wheels(xs, ys, r, w, c=None):
    return [cyl(x, y, r / 2, r, r, w, c or P["black"], rot=(0, 90, 0)) for x in xs for y in ys]


# --------------------------------------------------------------------------- street
def b_street_lamp(v):
    return [cyl(0, 0, .1, .3, .3, .2, P["dark"]), cyl(0, 0, 1.8, .1, .1, 3.4, P["dark"], main=True),
            box(.3, 0, 3.45, .7, .08, .08, P["dark"]), cone(.6, 0, 3.32, .36, .36, .26, P["dark"], rot=(180, 0, 0)),
            sph(.6, 0, 3.22, .2, .2, .1, P["glowy"], glow=True)]


def b_bus_stop(v):
    c = _c(v, {"red": P["red"], "green": P["green_d"]}, P["blue"])
    return [box(0, .5, 1.25, 2.4, .05, 2.3, "#cfe8f5"), box(0, 0, 2.45, 2.6, 1.2, .1, c, main=True),
            cyl(-1.2, .5, 1.2, .07, .07, 2.4, P["grey_d"]), cyl(1.2, .5, 1.2, .07, .07, 2.4, P["grey_d"]),
            box(0, .3, .45, 1.8, .35, .06, P["wood"]), box(-.6, .3, .22, .06, .3, .44, P["grey_d"]),
            box(.6, .3, .22, .06, .3, .44, P["grey_d"]), box(1.55, 0, 1.2, .06, .06, 2.4, P["grey_d"]),
            cyl(1.55, -.03, 2.2, .42, .42, .04, c, rot=(90, 0, 0), main=True),
            box(1.55, -.06, 2.2, .26, .01, .14, P["white"])]


def b_newspaper_box(v):
    c = _c(v, {"red": P["red"], "yellow": P["yellow"]}, P["blue"])
    return [box(0, 0, .55, .45, .4, .7, c, main=True), box(0, -.202, .6, .36, .01, .3, "#cfe8f5"),
            box(0, -.21, .58, .3, .006, .22, P["paper"]), box(0, 0, .93, .48, .42, .06, c, main=True),
            box(-.15, 0, .1, .06, .3, .2, P["grey_d"]), box(.15, 0, .1, .06, .3, .2, P["grey_d"])]


def b_parking_meter(v):
    return [cyl(0, 0, .55, .07, .07, 1.1, P["grey_d"]), box(0, 0, 1.25, .22, .16, .3, P["metal"], main=True),
            sph(0, 0, 1.42, .22, .16, .14, P["metal"]), box(0, -.082, 1.28, .14, .006, .1, P["screen"], glow=True)]


def b_phone_booth(v):
    c = _c(v, {"blue": P["blue"], "green": P["green_d"]}, P["red"])
    out = [box(0, 0, 1.15, .95, .95, 2.3, c, main=True), box(0, 0, 2.4, 1.0, 1.0, .2, c, main=True),
           box(0, -.48, 2.38, .7, .02, .12, P["white"], glow=True)]
    out += [box(0, -.48, .5 + k * .45, .74, .02, .38, "#cfe8f5") for k in range(4)]
    return out


def b_street_sign(v):
    return [cyl(0, 0, 1.2, .07, .07, 2.4, P["grey"]), box(.32, -.01, 2.2, .7, .03, .2, P["green_d"], main=True),
            box(.32, -.03, 2.2, .55, .004, .05, P["white"]), box(-.05, .3, 2.45, .03, .7, .2, P["blue"]),
            box(-.07, .3, 2.45, .004, .55, .05, P["white"])]


def b_vending_machine(v):
    c = _c(v, {"blue": P["blue"], "green": P["green_d"]}, P["red"])
    out = [box(0, 0, .95, .9, .75, 1.9, c, main=True), box(-.12, -.38, 1.15, .56, .02, 1.2, "#cfe8f5", glow=True),
           box(.32, -.38, 1.2, .14, .02, .36, P["dark"]), box(0, -.38, .25, .6, .02, .2, P["black"])]
    cols = [P["yellow"], P["green"], P["orange"], P["blue"], P["pink"]]
    out += [cyl(-.32 + j * .1, -.4, .7 + i * .26, .06, .06, .14, cols[(i + j) % 5]) for i in range(4) for j in range(5)]
    return out


def b_atm(v):
    return [box(0, 0, .8, .75, .6, 1.6, P["grey"], main=True), box(0, -.31, 1.15, .4, .02, .3, P["screen"],
                                                                     glow=True),
            box(0, -.36, .85, .4, .14, .1, P["dark"]), box(0, -.31, .65, .3, .02, .04, P["black"]),
            box(0, -.2, 1.65, .8, .24, .14, P["green_d"]), box(0, -.33, 1.65, .5, .006, .07, P["white"])]


def b_food_cart(v):
    c = _c(v, {"blue": P["sky"], "red": P["red"], "green": P["green"]}, P["yellow"])
    out = [box(0, 0, .75, 1.5, .8, .9, c, main=True), box(0, -.41, .8, 1.2, .01, .3, P["white"]),
           cyl(-.7, 0, 1.6, .05, .05, 1.6, P["metal"]), cyl(.7, 0, 1.6, .05, .05, 1.6, P["metal"])]
    for k in range(6):
        out.append(box(-.75 + k * .3 + .15, 0, 2.4, .3, 1.1, .06, P["red"] if k % 2 else P["white"], rot=(0, 0, 0)))
    out += _wheels((-.78, .78), (0,), .5, .08)
    out += [box(.95, 0, .9, .4, .04, .04, P["metal"])]
    return out


def b_ice_cream_cart(v):
    out = [box(0, 0, .7, 1.2, .7, .7, P["pink_l"], main=True), box(0, -.36, .72, .9, .01, .3, P["white"]),
           cyl(-.3, 0, 1.08, .3, .3, .06, P["metal"]), cyl(.3, 0, 1.08, .3, .3, .06, P["metal"]),
           cyl(0, 0, 1.8, .05, .05, 1.4, P["metal"]), cone(0, 0, 2.55, 1.6, 1.6, .4, P["pink"]),
           sph(-.3, 0, 1.13, .2, .2, .1, "#fff0c8"), sph(.3, 0, 1.13, .2, .2, .1, P["choc"])]
    return out + _wheels((-.62,), (0,), .45, .06) + _wheels((.62,), (0,), .45, .06)


def b_market_stall(v):
    c = _c(v, {"blue": P["blue"], "green": P["green"]}, P["red"])
    out = [box(0, 0, .45, 2.0, .9, .9, P["wood"], main=True), box(0, -.1, .92, 2.0, .9, .06, P["wood_d"])]
    out += [cyl(x, -.4, 1.6, .06, .06, 2.4, P["wood_d"]) for x in (-.95, .95)]
    out += [cyl(x, .4, 1.6, .06, .06, 2.4, P["wood_d"]) for x in (-.95, .95)]
    out += [box(-.84 + k * .28, 0, 2.6, .28, 1.2, .06, c if k % 2 else P["white"], rot=(-10, 0, 0)) for k in range(7)]
    fruit = [P["red"], P["orange"], P["green"], P["yellow"]]
    out += [sph(-.7 + k * .2, -.25 + (k % 2) * .15, 1.02, .16, .16, .16, fruit[k % 4]) for k in range(8)]
    return out


def b_planter_box(v):
    out = [box(0, 0, .25, 1.4, .5, .5, P["wood"], main=True), box(0, 0, .5, 1.3, .4, .04, P["choc"])]
    cols = [P["red"], P["yellow"], P["pink"], P["lilac"]]
    for k in range(6):
        x = -.55 + k * .22
        out += [sph(x, 0, .62, .24, .24, .2, P["green"]), sph(x, -.05, .74, .1, .1, .1, cols[k % 4])]
    return out


def b_bike_rack(v):
    out = [box(0, 0, .02, 1.6, .3, .04, P["grey_d"])]
    out += [cyl(-.6 + k * .4, 0, .4, .03, .03, .8, P["metal"], rot=(90, 0, 0)) for k in range(4)]
    out += [box(-.6 + k * .4, 0, .4, .03, .5, .8, P["metal"]) for k in range(4)]
    return out


def b_bicycle(v):
    c = _c(v, {"blue": P["blue"], "green": P["green"], "yellow": P["yellow"], "pink": P["pink"]}, P["red"])
    return [cyl(-.5, 0, .34, .68, .68, .05, P["black"], rot=(0, 0, 0), main=False) | {"rot": [90, 0, 0]},
            cyl(.5, 0, .34, .68, .68, .05, P["black"]) | {"rot": [90, 0, 0]},
            cyl(-.5, 0, .34, .5, .5, .055, P["metal"]) | {"rot": [90, 0, 0]},
            cyl(.5, 0, .34, .5, .5, .055, P["metal"]) | {"rot": [90, 0, 0]},
            box(0, 0, .55, .75, .05, .05, c, main=True, rot=(0, -10, 0)),
            box(-.22, 0, .5, .05, .05, .5, c, main=True, rot=(0, 30, 0)),
            box(.25, 0, .5, .05, .05, .55, c, main=True, rot=(0, -30, 0)),
            box(-.3, 0, .8, .24, .1, .05, P["dark"]), box(.42, 0, .9, .05, .5, .05, P["dark"]),
            cyl(.4, 0, .7, .04, .04, .4, P["metal"])]


def b_scooter(v):
    c = _c(v, {"blue": P["blue"], "pink": P["pink"], "green": P["green"]}, P["teal"])
    return [box(0, 0, .12, .8, .16, .05, c, main=True), cyl(-.4, 0, .1, .2, .2, .06, P["black"], rot=(90, 0, 0)),
            cyl(.42, 0, .1, .2, .2, .06, P["black"], rot=(90, 0, 0)),
            cyl(.42, 0, .55, .05, .05, .9, c, main=True, rot=(0, -8, 0)), box(.48, 0, 1.0, .05, .5, .05, P["dark"])]


def b_car(v):
    c = _c(v, {"blue": P["blue"], "yellow": P["yellow"], "green": P["green"], "white": P["white"],
               "black": P["dark"], "pink": P["pink"]}, P["red"])
    out = [box(0, 0, .55, 1.7, 3.8, .6, c, main=True), box(0, .15, 1.1, 1.5, 2.0, .6, c, main=True),
           box(0, -.86, 1.1, 1.36, .02, .5, "#bfe6f5", rot=(30, 0, 0)), box(0, 1.16, 1.1, 1.36, .02, .5, "#bfe6f5",
                                                                           rot=(-30, 0, 0)),
           box(-.76, .15, 1.12, .02, 1.6, .44, "#bfe6f5"), box(.76, .15, 1.12, .02, 1.6, .44, "#bfe6f5"),
           box(-.55, -1.91, .6, .3, .02, .14, P["glowy"], glow=True), box(.55, -1.91, .6, .3, .02, .14, P["glowy"],
                                                                         glow=True),
           box(0, -1.92, .35, 1.6, .06, .14, P["grey"]), box(0, 1.92, .35, 1.6, .06, .14, P["grey"])]
    if v == "taxi":
        out += [box(0, .15, 1.48, .5, .3, .16, P["yellow"], glow=True)]
    if v == "police":
        out += [box(-.18, .15, 1.48, .3, .25, .14, P["blue"], glow=True),
                box(.18, .15, 1.48, .3, .25, .14, P["red"], glow=True)]
    return out + _wheels((-.82, .82), (-1.2, 1.2), .66, .26)


def b_van(v):
    c = _c(v, {"blue": P["blue"], "red": P["red"], "yellow": P["yellow"], "green": P["green"]}, P["white"])
    return [box(0, .2, 1.25, 1.9, 4.2, 1.9, c, main=True), box(0, -2.0, .9, 1.9, .6, 1.2, c, main=True),
            box(0, -1.92, 1.75, 1.6, .5, .6, "#bfe6f5", rot=(35, 0, 0)), box(-.96, -1.3, 1.6, .02, .8, .5, "#bfe6f5"),
            box(.96, -1.3, 1.6, .02, .8, .5, "#bfe6f5"), box(-.97, .5, 1.3, .02, 2.4, .7, P["sky"]),
            box(-.6, -2.31, .7, .3, .02, .14, P["glowy"], glow=True), box(.6, -2.31, .7, .3, .02, .14, P["glowy"],
                                                                         glow=True)] + \
        _wheels((-.9, .9), (-1.4, 1.5), .72, .28)


def b_bus(v):
    c = _c(v, {"red": P["red"], "blue": P["blue"], "green": P["green"]}, P["yellow"])
    out = [box(0, 0, 1.6, 2.4, 9.0, 2.6, c, main=True), box(0, -4.51, 2.0, 2.1, .02, 1.0, "#bfe6f5"),
           box(0, -4.52, 2.75, 1.6, .02, .3, P["dark"]), box(0, -4.53, 2.75, 1.2, .01, .18, "#ffb040", glow=True)]
    out += [box(-1.21, -3.2 + k * 1.3, 2.1, .02, 1.1, .8, "#bfe6f5") for k in range(6)]
    out += [box(1.21, -3.2 + k * 1.3, 2.1, .02, 1.1, .8, "#bfe6f5") for k in range(6)]
    return out + _wheels((-1.1, 1.1), (-3.0, 3.0), .95, .35)


def b_truck(v):
    c = _c(v, {"blue": P["blue"], "green": P["green"], "yellow": P["yellow"]}, P["red"])
    return [box(0, -2.4, 1.3, 2.2, 1.8, 2.0, c, main=True), box(0, -3.31, 1.8, 1.9, .02, .7, "#bfe6f5"),
            box(0, 1.0, 1.7, 2.4, 5.0, 2.6, P["white"]), box(0, 0, .45, 2.0, 7.0, .3, P["dark"]),
            box(0, -3.32, .8, 2.0, .05, .3, P["grey"])] + _wheels((-1.0, 1.0), (-2.5, .2, 2.6), 1.0, .38)


def b_motorbike(v):
    c = _c(v, {"blue": P["blue"], "black": P["dark"], "green": P["green"]}, P["red"])
    return [cyl(-.65, 0, .32, .64, .64, .14, P["black"], rot=(90, 0, 0)),
            cyl(.65, 0, .32, .64, .64, .14, P["black"], rot=(90, 0, 0)),
            box(0, 0, .55, .9, .3, .4, c, main=True), box(.15, 0, .82, .5, .3, .2, c, main=True),
            box(-.3, 0, .78, .6, .3, .1, P["dark"]), cyl(.6, 0, .7, .06, .06, .7, P["metal"], rot=(0, -25, 0)),
            box(.78, 0, 1.05, .06, .7, .05, P["dark"]), sph(.86, 0, .92, .16, .16, .16, P["glowy"], glow=True),
            box(-.2, .15, .35, .7, .06, .08, P["metal"])]


def b_shopping_cart(v):
    out = [box(0, 0, .75, .55, .85, .5, P["metal"], main=True), box(0, 0, .75, .5, .8, .45, "#9aa6b0"),
           box(0, .5, 1.05, .55, .04, .04, P["red"]), box(0, .45, .95, .04, .06, .22, P["metal"]),
           box(0, 0, .2, .5, .8, .03, P["metal"])]
    out += [cyl(sx * .22, sy * .35, .06, .1, .1, .04, P["black"], rot=(0, 90, 0)) for sx in (-1, 1) for sy in (-1, 1)]
    out += [box(sx * .22, sy * .35, .45, .03, .03, .7, P["metal"]) for sx in (-1, 1) for sy in (-1, 1)]
    return out


def b_dumpster(v):
    c = _c(v, {"blue": P["blue"], "grey": P["grey_d"]}, P["green_d"])
    return [box(0, 0, .65, 2.0, 1.2, 1.1, c, main=True), box(0, .05, 1.25, 2.05, 1.25, .08, c, main=True,
                                                             rot=(-6, 0, 0)),
            box(0, -.62, .8, 2.04, .04, .1, P["dark"]), box(-.6, -.61, .55, .5, .02, .3, P["white"])] + \
        [cyl(x, y, .07, .14, .14, .1, P["black"], rot=(0, 90, 0)) for x in (-.85, .85) for y in (-.45, .45)]


def b_recycling_bins(v):
    out = []
    for k, c in enumerate((P["blue"], P["green"], P["yellow"])):
        x = -.5 + k * .5
        out += [box(x, 0, .5, .44, .5, 1.0, c, main=(k == 0)), box(x, -.02, 1.02, .46, .54, .05, c),
                box(x, -.252, .7, .2, .01, .2, P["white"])]
    return out


def b_billboard(v):
    c = _c(v, {"pink": P["pink"], "blue": P["sky"], "green": P["green"]}, P["yellow"])
    return [cyl(-1.2, .2, 2.0, .2, .2, 4.0, P["grey_d"]), cyl(1.2, .2, 2.0, .2, .2, 4.0, P["grey_d"]),
            box(0, 0, 4.8, 4.2, .2, 2.0, P["white"]), box(0, -.11, 4.8, 4.0, .02, 1.8, c, main=True),
            sph(-1.2, -.13, 4.8, 1.2, .02, 1.2, P["red"]), box(.7, -.13, 5.1, 1.8, .02, .3, P["dark"]),
            box(.7, -.13, 4.6, 1.4, .02, .2, P["dark"]), box(0, -.3, 3.7, 4.0, .4, .06, P["grey_d"])]


def b_sandwich_board(v):
    face = _c(v, {"white": P["white"]}, "#2e3a2e")
    return [box(0, -.15, .5, .6, .04, 1.0, P["wood"], rot=(-12, 0, 0)), box(0, -.18, .5, .5, .01, .85, face,
                                                                           rot=(-12, 0, 0), main=True),
            box(0, .15, .5, .6, .04, 1.0, P["wood"], rot=(12, 0, 0)),
            box(0, -.2, .75, .32, .01, .06, P["yellow"], rot=(-12, 0, 0)),
            box(0, -.21, .58, .36, .01, .04, P["pink"], rot=(-12, 0, 0)),
            box(0, -.23, .42, .3, .01, .04, P["sky"], rot=(-12, 0, 0))]


def b_shop_awning(v):
    c = _c(v, {"blue": P["blue"], "green": P["green"], "yellow": P["yellow"]}, P["red"])
    return [box(-1.2 + k * .3 + .15, -.4, 0, .3, .9, .05, c if k % 2 else P["white"], rot=(-25, 0, 0), main=k % 2 == 1)
            for k in range(8)] + [box(0, -.8, -.2, 2.4, .04, .14, c)]


# --------------------------------------------------------------------------- shop / supermarket / cafe
def b_grocery_shelf(v):
    out = [box(0, .1, 1.0, 2.0, .2, 2.0, P["metal"]), box(0, 0, .05, 2.0, .6, .1, P["grey_d"])]
    item = {"cans": "cyl", "boxes": "box", "bottles": "bottle"}.get(v, "mix")
    cols = [P["red"], P["yellow"], P["green"], P["blue"], P["orange"], P["pink"], P["teal"], P["purple"]]
    for row, z in enumerate((.12, .58, 1.04, 1.5)):
        out.append(box(0, -.05, z, 2.0, .5, .04, P["metal"]))
        for k in range(9):
            x = -.88 + k * .22
            c = cols[(k // 2 + row * 3) % len(cols)]
            kind = item if item != "mix" else ("cyl", "box", "bottle")[(row + k // 3) % 3]
            if kind == "cyl":
                out.append(cyl(x, -.1, z + .12, .14, .14, .2, c))
            elif kind == "box":
                out.append(box(x, -.1, z + .16, .18, .12, .28, c))
            else:
                out += [cyl(x, -.1, z + .14, .1, .1, .24, c), cyl(x, -.1, z + .3, .04, .04, .08, c)]
    out.append(box(0, -.31, 1.92, 2.0, .02, .16, P["orange"]))
    return out


def b_freezer_chest(v):
    out = [box(0, 0, .42, 1.6, .8, .84, P["white"], main=True), box(0, 0, .86, 1.5, .7, .04, "#cfe8f5", glow=True),
           box(0, -.402, .6, 1.4, .01, .2, P["sky"])]
    cols = [P["pink"], P["yellow"], P["sky"], P["green"], P["choc"]]
    out += [box(-.6 + k * .3, (k % 2) * .15, .74, .22, .26, .16, cols[k % 5]) for k in range(5)]
    return out


def b_checkout(v):
    return [box(0, 0, .45, 2.2, .7, .9, P["grey"], main=True), box(-.3, 0, .92, 1.5, .5, .04, P["black"]),
            box(.75, -.05, 1.08, .4, .36, .3, P["dark"]), box(.75, -.24, 1.18, .3, .02, .14, P["screen"], glow=True),
            box(.9, .3, 1.5, .5, .04, .3, P["dark"]), cyl(.9, .3, 1.2, .04, .04, .6, P["metal"]),
            box(-1.0, 0, 1.0, .06, .7, .2, P["red"]), box(0, -.36, .5, 2.0, .02, .2, P["orange"])]


def b_cash_register(v):
    return [box(0, 0, .08, .42, .4, .16, P["grey_d"], main=True), box(0, -.08, .18, .38, .22, .06, P["grey"],
                                                                       rot=(-15, 0, 0)),
            box(0, .12, .32, .3, .06, .2, P["dark"]), box(0, .09, .33, .24, .01, .1, P["screen"], glow=True)] + \
        [box(-.12 + (k % 4) * .08, -.12 + (k // 4) * .06, .2, .05, .04, .02, P["white"]) for k in range(8)]


def b_shopping_basket(v):
    c = _c(v, {"blue": P["blue"], "green": P["green"]}, P["red"])
    return [box(0, 0, .12, .44, .3, .24, c, main=True), box(0, 0, .13, .38, .24, .22, P["dark"]),
            box(-.2, 0, .35, .04, .04, .3, c, rot=(0, 30, 0)), box(.2, 0, .35, .04, .04, .3, c, rot=(0, -30, 0)),
            sph(-.08, 0, .27, .1, .1, .1, P["orange"]), box(.08, 0, .28, .1, .08, .14, P["yellow"])]


def b_produce_stand(v):
    out = [box(0, 0, .45, 1.6, .8, .9, P["wood"], main=True)]
    fruit = [P["red"], P["orange"], P["green"], P["yellow"], P["purple"], P["green_d"]]
    for k in range(6):
        x, y = -.55 + (k % 3) * .55, -.18 + (k // 3) * .36
        out += [box(x, y, .95, .5, .32, .12, P["wood_d"])]
        out += [sph(x + dx, y, 1.04, .12, .12, .12, fruit[k]) for dx in (-.13, 0, .13)]
    return out


def b_display_case(v):
    out = [box(0, 0, .4, 1.6, .7, .8, P["white"], main=True), box(0, -.05, 1.05, 1.56, .6, .5, "#cfe8f5", glow=True),
           box(0, 0, 1.32, 1.6, .7, .04, P["wood"]), box(0, -.36, .4, 1.4, .01, .5, P["pink_l"])]
    treats = [P["pink"], P["choc"], P["yellow"], P["white"], P["red"]]
    out += [cyl(-.6 + k * .3, -.05, .92, .2, .2, .12, treats[k % 5]) for k in range(5)]
    out += [sph(-.6 + k * .3, -.05, 1.02, .12, .12, .1, treats[(k + 2) % 5]) for k in range(5)]
    return out


def b_cake_stand(v):
    return [cyl(0, 0, .01, .2, .2, .02, P["white"]), cyl(0, 0, .1, .04, .04, .2, P["white"]),
            cyl(0, 0, .2, .36, .36, .02, P["white"], main=True), cyl(0, 0, .3, .28, .28, .18, P["pink"]),
            cyl(0, 0, .4, .29, .29, .03, P["white"]), sph(0, 0, .44, .06, .06, .06, P["red"]),
            box(0, 0, .56, .4, .4, .02, P["glass"]) | {"shape": "sphere", "size": [.42, .42, .36]}]


def b_coffee_machine_big(v):
    return [box(0, 0, .3, .8, .5, .6, P["metal"], main=True), box(0, 0, .65, .8, .5, .1, P["dark"]),
            cyl(-.2, -.22, .38, .08, .08, .12, P["dark"]), cyl(.2, -.22, .38, .08, .08, .12, P["dark"]),
            cyl(-.2, -.22, .14, .1, .1, .1, P["white"]), cyl(.2, -.22, .14, .1, .1, .1, P["white"]),
            cyl(-.32, 0, .82, .14, .14, .24, P["metal"]), box(0, -.252, .5, .2, .006, .08, P["screen"], glow=True)]


def b_menu_board(v):
    out = [box(0, 0, 0, 2.0, .06, 1.0, P["wood_d"]), box(0, -.035, 0, 1.86, .01, .86, "#2e3a2e", main=True),
           box(0, -.045, .32, .7, .006, .1, P["yellow"])]
    for k in range(4):
        out += [box(-.45, -.045, .12 - k * .16, .7, .006, .04, P["white"]),
                box(.7, -.045, .12 - k * .16, .2, .006, .04, P["pink"])]
    return out


def b_bakery_bread_shelf(v):
    out = [box(0, .1, .9, 1.4, .3, 1.8, P["wood"], main=True)]
    for z in (.4, .9, 1.4):
        out.append(box(0, -.05, z - .1, 1.4, .4, .04, P["wood_d"]))
        out += [cyl(-.5 + k * .25, -.1, z, .12, .12, .22, P["tan"], rot=(0, 90, 0)) for k in range(5)]
    return out


# --------------------------------------------------------------------------- office / school
def b_monitor(v):
    return [box(0, 0, .01, .24, .18, .02, P["dark"]), box(0, .03, .12, .05, .04, .22, P["dark"]),
            box(0, 0, .32, .6, .04, .36, P["dark"], main=True), box(0, -.021, .32, .55, .004, .31, P["screen"],
                                                                     glow=True)]


def b_keyboard(v):
    return [box(0, 0, .015, .45, .15, .03, P["grey_d"], main=True), box(0, 0, .032, .42, .12, .006, P["grey"])]


def b_office_desk(v):
    return [box(0, 0, .74, 1.6, .8, .05, P["white"], main=True), box(-.75, 0, .36, .05, .76, .72, P["grey"]),
            box(.75, 0, .36, .05, .76, .72, P["grey"]), box(.45, 0, .36, .5, .7, .7, P["grey"]),
            box(0, .1, .78, .05, .04, .05, P["dark"]), box(0, .1, 1.05, .7, .04, .42, P["dark"]),
            box(0, .078, 1.05, .64, .004, .36, P["screen"], glow=True), box(0, -.18, .78, .45, .15, .02, P["grey_d"]),
            cyl(-.55, -.1, .82, .1, .1, .12, P["red"])]


def b_printer(v):
    return [box(0, 0, .15, .5, .42, .3, P["white"], main=True), box(0, -.1, .32, .4, .2, .04, P["grey"]),
            box(0, -.24, .1, .36, .06, .02, P["paper"]), box(.18, -.212, .24, .06, .004, .04, P["green"], glow=True)]


def b_filing_cabinet(v):
    c = _c(v, {"green": "#7a9a7a", "beige": "#d8c8a8"}, P["grey"])
    out = [box(0, 0, .65, .5, .6, 1.3, c, main=True)]
    out += [box(0, -.302, .2 + k * .31, .44, .01, .27, P["metal"]) for k in range(4)]
    out += [box(0, -.31, .28 + k * .31, .16, .02, .03, P["dark"]) for k in range(4)]
    return out


def b_whiteboard_stand(v):
    return [box(0, 0, 1.3, 1.8, .05, 1.1, P["grey"]), box(0, -.03, 1.3, 1.72, .01, 1.02, P["white"], main=True),
            box(-.4, -.04, 1.5, .6, .006, .04, P["blue"]), box(-.2, -.04, 1.35, .8, .006, .04, P["red"]),
            cyl(.4, -.04, 1.2, .3, .3, .004, P["green"], rot=(90, 0, 0)), box(0, -.08, .74, 1.6, .12, .03, P["grey"]),
            box(-.85, 0, .4, .05, .5, .8, P["grey_d"]), box(.85, 0, .4, .05, .5, .8, P["grey_d"])]


def b_photocopier(v):
    return [box(0, 0, .5, .9, .7, 1.0, P["white"], main=True), box(0, 0, 1.03, .92, .72, .06, P["grey"]),
            box(.25, -.2, 1.07, .3, .2, .03, P["screen"], glow=True), box(-.55, 0, .7, .2, .5, .04, P["paper"]),
            box(0, -.352, .4, .7, .01, .5, P["grey"])]


def b_server_rack(v):
    out = [box(0, 0, 1.0, .7, .9, 2.0, P["dark"], main=True)]
    for k in range(9):
        z = .25 + k * .19
        out += [box(0, -.452, z, .6, .01, .14, P["black"]),
                box(-.2, -.46, z, .03, .006, .03, P["green"] if k % 3 else P["sky"], glow=True),
                box(-.15, -.46, z, .03, .006, .03, P["green"], glow=True)]
    return out


def b_cubicle(v):
    c = _c(v, {"blue": "#7a9ac0", "green": "#9ab09a"}, "#b8b0c0")
    return [box(0, .5, .75, 1.6, .06, 1.5, c, main=True), box(-.8, 0, .75, .06, 1.0, 1.5, c, main=True),
            box(0, .1, .74, 1.5, .7, .04, P["white"]), box(0, .4, 1.0, .5, .04, .32, P["dark"]),
            box(0, .38, 1.0, .46, .004, .28, P["screen"], glow=True), box(.4, .47, 1.2, .2, .004, .2, P["yellow"]),
            box(.15, .47, 1.25, .2, .004, .2, P["pink"])]


def b_projector_screen(v):
    return [cyl(0, 0, 2.5, .08, .08, 2.2, P["dark"], rot=(0, 90, 0)), box(0, 0, 1.6, 2.0, .02, 1.7, P["white"],
                                                                        main=True),
            box(0, 0, .7, 2.0, .03, .05, P["dark"])]


def b_lockers(v):
    c = _c(v, {"red": P["red"], "green": P["green_d"], "yellow": P["yellow"]}, P["blue"])
    out = [box(0, 0, 1.0, 1.6, .5, 2.0, c, main=True)]
    for k in range(4):
        x = -.6 + k * .4
        out += [box(x, -.252, 1.0, .36, .01, 1.9, c, main=True), box(x - .14, -.26, 1.0, .03, .02, .2, P["metal"])]
        out += [box(x, -.26, 1.7 + j * .05, .2, .006, .02, P["dark"]) for j in range(3)]
    return out


def b_teacher_desk(v):
    return [box(0, 0, .38, 1.6, .75, .76, P["wood"], main=True), box(0, 0, .78, 1.7, .8, .05, P["wood_d"]),
            sph(-.5, -.1, .86, .12, .12, .12, P["red"]), cyl(-.5, -.1, .94, .01, .01, .04, P["brown"]),
            box(.3, 0, .84, .4, .3, .08, P["blue"]), box(.3, 0, .9, .36, .28, .04, P["white"]),
            cyl(.0, .1, .87, .08, .08, .14, P["yellow"])]


def b_student_desk(v):
    return [box(0, 0, .72, .7, .5, .04, P["wood"], main=True), box(0, 0, .62, .66, .45, .1, P["grey_d"]),
            box(0, .5, .44, .42, .4, .04, P["wood"]), box(0, .7, .7, .42, .04, .36, P["wood"])] + \
        [box(sx * .3, sy * .2, .36, .04, .04, .72, P["metal"]) for sx in (-1, 1) for sy in (-1, 1)] + \
        [box(sx * .18, .5 + sy * .16, .22, .03, .03, .44, P["metal"]) for sx in (-1, 1) for sy in (-1, 1)]


def b_book_cart(v):
    out = [box(0, 0, .45, 1.0, .45, .04, P["wood"], main=True), box(0, 0, .85, 1.0, .45, .04, P["wood"], main=True),
           box(-.48, 0, .5, .04, .45, .9, P["wood_d"]), box(.48, 0, .5, .04, .45, .9, P["wood_d"])]
    cols = [P["red"], P["blue"], P["green"], P["yellow"], P["purple"]]
    for z in (.47, .87):
        out += [box(-.38 + k * .09, 0, z + .13, .07, .3, .24, cols[k % 5]) for k in range(9)]
    out += [cyl(sx * .42, sy * .18, .05, .1, .1, .04, P["black"], rot=(0, 90, 0)) for sx in (-1, 1) for sy in (-1, 1)]
    return out


def b_card_catalogue(v):
    out = [box(0, 0, .6, .9, .5, 1.2, P["wood"], main=True)]
    for i in range(5):
        for j in range(4):
            x, z = -.32 + j * .21, .2 + i * .22
            out += [box(x, -.252, z, .18, .01, .18, P["wood_d"]), box(x, -.26, z + .04, .06, .01, .03, P["gold"])]
    return out


# --------------------------------------------------------------------------- hospital
def b_hospital_bed(v):
    return [box(0, 0, .55, 1.0, 2.0, .14, P["metal"]), box(0, 0, .67, .92, 1.9, .12, P["white"]),
            box(0, -.2, .74, .96, 1.3, .06, P["sky"], main=True), box(0, .7, .8, .6, .3, .14, P["white"]),
            box(0, 1.0, .85, 1.0, .05, .7, P["metal"]), box(0, -1.0, .75, 1.0, .05, .4, P["metal"])] + \
        [cyl(sx * .45, sy * .9, .26, .05, .05, .52, P["grey"]) for sx in (-1, 1) for sy in (-1, 1)] + \
        [cyl(sx * .45, sy * .9, .05, .1, .1, .04, P["black"], rot=(0, 90, 0)) for sx in (-1, 1) for sy in (-1, 1)]


def b_iv_stand(v):
    return [cyl(0, 0, .03, .4, .4, .06, P["grey"]), cyl(0, 0, 1.0, .04, .04, 1.9, P["metal"], main=True),
            box(0, 0, 1.92, .4, .03, .03, P["metal"]), box(.15, 0, 1.75, .14, .05, .22, "#cfe8f5"),
            cyl(.15, 0, 1.2, .01, .01, .9, "#cfe8f5")]


def b_heart_monitor(v):
    out = [cyl(0, 0, .5, .06, .06, 1.0, P["metal"]), cyl(0, 0, .03, .4, .4, .06, P["grey"]),
           box(0, 0, 1.2, .5, .3, .4, P["grey"], main=True), box(0, -.152, 1.22, .44, .01, .32, P["black"])]
    pts = [(-.18, 0), (-.08, 0), (-.05, .08), (-.02, -.06), (.01, 0), (.18, 0)]
    for (x0, z0), (x1, z1) in zip(pts, pts[1:]):
        ln = math.hypot(x1 - x0, z1 - z0)
        out.append(box((x0 + x1) / 2, -.16, 1.22 + (z0 + z1) / 2, ln, .004, .012, P["green"], glow=True,
                       rot=(0, -math.degrees(math.atan2(z1 - z0, x1 - x0)), 0)))
    return out


def b_wheelchair(v):
    c = _c(v, {"red": P["red"], "black": P["dark"]}, P["blue"])
    return [cyl(-.32, .05, .3, .6, .6, .04, P["grey_d"], rot=(0, 90, 0)), cyl(.32, .05, .3, .6, .6, .04, P["grey_d"],
                                                                             rot=(0, 90, 0)),
            cyl(-.25, -.3, .08, .16, .16, .04, P["black"], rot=(0, 90, 0)), cyl(.25, -.3, .08, .16, .16, .04,
                                                                               P["black"], rot=(0, 90, 0)),
            box(0, 0, .5, .48, .45, .06, c, main=True), box(0, .22, .78, .48, .05, .5, c, main=True),
            box(0, -.32, .2, .4, .12, .03, P["metal"]), box(-.26, 0, .65, .04, .4, .04, P["metal"]),
            box(.26, 0, .65, .04, .4, .04, P["metal"])]


def b_medicine_cabinet(v):
    return [box(0, 0, .9, .8, .4, 1.8, P["white"], main=True), box(0, -.202, 1.3, .7, .01, .8, "#cfe8f5"),
            box(0, -.21, 1.7, .3, .006, .3, P["red"]), box(0, -.215, 1.7, .1, .006, .24, P["white"]),
            box(0, -.215, 1.7, .24, .006, .1, P["white"]), box(0, -.202, .45, .7, .01, .7, P["white"])] + \
        [cyl(-.25 + k * .12, -.1, 1.05 + (k % 2) * .4, .08, .08, .14, [P["orange"], P["sky"], P["green"]][k % 3])
         for k in range(5)]


def b_privacy_screen(v):
    c = _c(v, {"blue": P["sky"], "green": "#9fe0c0"}, P["pink_l"])
    out = []
    for k in range(3):
        x = -.6 + k * .6
        out += [box(x, 0, 1.0, .56, .03, 1.5, c, main=True, rot=(0, 0, (-1) ** k * 12)),
                box(x, 0, .1, .04, .4, .04, P["metal"])]
    out += [box(x, 0, 1.0, .58, .02, .04, P["metal"]) for x in (-.6, 0, .6)]
    return out


def b_first_aid_kit(v):
    return [box(0, 0, .12, .4, .14, .24, P["white"], main=True), box(0, -.072, .12, .16, .004, .05, P["red"]),
            box(0, -.072, .12, .05, .004, .16, P["red"]), box(0, 0, .26, .14, .04, .04, P["grey_d"])]


def b_xray_lightbox(v):
    return [box(0, 0, 0, 1.0, .06, .7, P["grey"]), box(0, -.032, 0, .92, .01, .62, "#e8f4ff", glow=True),
            box(-.2, -.04, 0, .36, .006, .5, P["dark"]), box(.2, -.04, 0, .36, .006, .5, P["dark"]),
            box(-.2, -.045, .1, .06, .004, .3, P["white"]), box(-.2, -.045, -.05, .22, .004, .03, P["white"]),
            box(.2, -.045, .05, .24, .004, .24, P["white"]) | {"shape": "sphere"}]


# --------------------------------------------------------------------------- fun places
def b_bowling_pin(v):
    return [sph(0, 0, .1, .12, .12, .2, P["white"], main=True), cyl(0, 0, .22, .06, .06, .1, P["white"]),
            box(0, 0, .25, .065, .065, .02, P["red"]) | {"shape": "cylinder"}, sph(0, 0, .32, .08, .08, .1,
                                                                                 P["white"])]


def b_bowling_ball(v):
    c = _c(v, {"red": P["red"], "purple": P["purple"], "black": P["dark"]}, P["blue"])
    return [sph(0, 0, .11, .22, .22, .22, c, main=True), cyl(-.03, -.09, .16, .03, .03, .03, P["black"],
                                                             rot=(70, 0, 0)),
            cyl(.03, -.09, .16, .03, .03, .03, P["black"], rot=(70, 0, 0)),
            cyl(0, -.1, .1, .035, .035, .03, P["black"], rot=(80, 0, 0))]


def b_bowling_lane(v):
    out = [box(0, 0, .03, 1.1, 8.0, .06, P["tan"], main=True), box(-.65, 0, .02, .2, 8.0, .04, P["dark"]),
           box(.65, 0, .02, .2, 8.0, .04, P["dark"])]
    out += [box(0, -2.5 + k * .3, .065, .04, .1, .004, P["red"], rot=(0, 0, 45)) for k in range(3)]
    for row, n in enumerate((1, 2, 3, 4)):
        for k in range(n):
            x = (k - (n - 1) / 2) * .22
            out += [sph(x, 3.0 + row * .2, .16, .1, .1, .2, P["white"]), sph(x, 3.0 + row * .2, .33, .07, .07, .1,
                                                                             P["white"])]
    return out


def b_claw_machine(v):
    c = _c(v, {"blue": P["sky"], "yellow": P["yellow"]}, P["pink"])
    out = [box(0, 0, .45, 1.0, .9, .9, c, main=True), box(0, 0, 1.4, .96, .86, 1.0, "#cfe8f5", glow=True),
           box(0, 0, 1.98, 1.04, .94, .16, c, main=True), box(0, -.46, 1.98, .7, .02, .1, P["yellow"], glow=True),
           cyl(0, 0, 1.75, .02, .02, .3, P["metal"]), cone(0, 0, 1.56, .14, .14, .12, P["metal"], rot=(180, 0, 0)),
           box(.25, -.47, .8, .2, .04, .1, P["dark"]), sph(.25, -.5, .9, .06, .06, .06, P["red"])]
    toys = [P["yellow"], P["blue"], P["green"], P["purple"], P["orange"], P["red"]]
    out += [sph(-.3 + (k % 3) * .3, -.2 + (k // 3) * .3, 1.0, .2, .2, .18, toys[k]) for k in range(6)]
    return out


def b_pinball(v):
    c = _c(v, {"red": P["red"], "blue": P["blue"]}, P["purple"])
    return [box(0, 0, .85, .7, 1.3, .2, c, main=True, rot=(6, 0, 0)), box(0, .7, 1.4, .72, .2, .8, c, main=True),
            box(0, .59, 1.45, .62, .01, .62, P["yellow"], glow=True), box(0, 0, .97, .62, 1.2, .02, "#cfe8f5",
                                                                       rot=(6, 0, 0)),
            sph(-.12, .1, 1.0, .1, .1, .06, P["red"], glow=True), sph(.12, .2, 1.01, .1, .1, .06, P["sky"], glow=True)] + \
        [box(sx * .3, sy * .55, .4, .06, .06, .8, P["dark"]) for sx in (-1, 1) for sy in (-1, 1)]


def b_jukebox(v):
    out = [box(0, 0, .6, .9, .6, 1.2, P["red_d"], main=True), sph(0, 0, 1.25, .9, .6, .6, P["red_d"], main=True),
           box(0, -.302, .8, .6, .01, .5, P["glowy"], glow=True), box(0, -.302, .35, .5, .01, .3, P["gold"])]
    out += [box(sx * .42, -.31, .9, .06, .01, 1.0, c, glow=True) for sx, c in ((-1, P["sky"]), (1, P["pink"]))]
    return out


def b_popcorn_machine(v):
    return [box(0, 0, .3, .7, .55, .6, P["red"], main=True), box(0, 0, .95, .66, .5, .7, "#cfe8f5", glow=True),
            box(0, 0, .65, .62, .46, .2, P["yellow"]), box(0, 0, 1.36, .7, .55, .14, P["red"], main=True),
            cyl(0, 0, 1.15, .2, .2, .16, P["metal"]), pyr(0, 0, 1.52, .5, .4, .2, P["red"]),
            box(0, -.28, .35, .5, .01, .2, P["yellow"])]


def b_ticket_booth(v):
    c = _c(v, {"blue": P["blue"], "green": P["green"]}, P["red"])
    return [box(0, 0, .5, 1.4, 1.2, 1.0, c, main=True), box(0, 0, 1.5, 1.4, 1.2, 1.0, "#cfe8f5"),
            box(0, -.62, 1.4, .8, .02, .5, P["dark"]), pyr(0, 0, 2.35, 1.6, 1.4, .7, P["white"]),
            box(0, -.65, 2.1, 1.2, .04, .2, P["yellow"], glow=True), box(0, -.65, 1.02, 1.0, .2, .04, P["wood"])]


def b_theatre_seats(v):
    c = _c(v, {"blue": P["navy"], "purple": P["purple"]}, P["red_d"])
    out = []
    for k in range(4):
        x = -.84 + k * .56
        out += [box(x, 0, .45, .5, .5, .1, c, main=True), box(x, .25, .8, .5, .1, .7, c, main=True),
                box(x - .27, 0, .55, .04, .5, .3, P["dark"])]
    return out + [box(.85, 0, .55, .04, .5, .3, P["dark"])]


def b_spotlight_stand(v):
    return [cyl(0, 0, .03, .5, .5, .06, P["dark"]), cyl(0, 0, .7, .05, .05, 1.4, P["dark"]),
            cyl(0, -.1, 1.5, .35, .35, .5, P["dark"], rot=(70, 0, 0), main=True),
            cyl(0, -.32, 1.42, .3, .3, .02, P["glowy"], rot=(70, 0, 0), glow=True)]


def b_mic_stand(v):
    return [cyl(0, 0, .02, .4, .4, .04, P["dark"]), cyl(0, 0, .8, .03, .03, 1.5, P["metal"]),
            cyl(0, -.05, 1.56, .06, .06, .16, P["dark"], rot=(20, 0, 0), main=True),
            sph(0, -.1, 1.65, .09, .09, .1, P["grey"])]


def b_talk_show_desk(v):
    c = _c(v, {"red": P["red"], "blue": P["blue"]}, P["purple"])
    return [box(0, 0, .5, 1.8, .7, 1.0, c, main=True), box(0, 0, 1.03, 1.9, .8, .06, P["wood_d"]),
            box(0, -.36, .55, 1.4, .02, .5, P["gold"], glow=True), cyl(.5, 0, 1.13, .1, .1, .14, P["white"]),
            box(-.4, 0, 1.08, .3, .2, .04, P["paper"]), cyl(.0, .1, 1.2, .03, .03, .3, P["metal"])]


def b_director_chair(v):
    c = _c(v, {"red": P["red"], "blue": P["blue"]}, P["black"])
    return [box(0, 0, .55, .5, .4, .04, c, main=True), box(0, .2, .85, .5, .03, .25, c, main=True),
            box(-.24, 0, .3, .04, .04, .64, P["wood"], rot=(30, 0, 0)), box(.24, 0, .3, .04, .04, .64, P["wood"],
                                                                           rot=(30, 0, 0)),
            box(-.24, 0, .3, .04, .04, .64, P["wood"], rot=(-30, 0, 0)), box(.24, 0, .3, .04, .04, .64, P["wood"],
                                                                            rot=(-30, 0, 0)),
            box(-.26, 0, .7, .04, .4, .04, P["wood"]), box(.26, 0, .7, .04, .4, .04, P["wood"])]


def b_film_camera(v):
    return [box(0, 0, 1.4, .3, .5, .35, P["dark"], main=True), cyl(0, -.32, 1.4, .18, .18, .16, P["black"],
                                                                     rot=(90, 0, 0)),
            cyl(0, .1, 1.7, .3, .3, .06, P["dark"], rot=(0, 90, 0)), cyl(0, -.12, 1.7, .3, .3, .06, P["dark"],
                                                                         rot=(0, 90, 0)),
            box(.17, .1, 1.45, .04, .2, .14, P["screen"], glow=True), cyl(0, 0, 1.15, .08, .08, .2, P["dark"])] +         [box(.22 * math.cos(math.radians(a)), .22 * math.sin(math.radians(a)), .55, .04, .04, 1.15, P["grey"],
             rot=(-15 * math.sin(math.radians(a)), 15 * math.cos(math.radians(a)), 0)) for a in (90, 210, 330)]


def b_dj_deck(v):
    return [box(0, 0, .5, 1.4, .6, 1.0, P["dark"], main=True), box(0, 0, 1.02, 1.4, .6, .04, P["grey_d"]),
            cyl(-.4, 0, 1.06, .36, .36, .03, P["black"]), cyl(.4, 0, 1.06, .36, .36, .03, P["black"]),
            box(0, 0, 1.06, .3, .4, .03, P["grey"]), box(0, -.302, .5, 1.2, .01, .3, P["purple"], glow=True),
            box(-.08, 0, 1.08, .03, .3, .02, P["pink"], glow=True), box(.08, 0, 1.08, .03, .3, .02, P["sky"],
                                                                        glow=True)]


def b_disco_ball(v):
    out = [cyl(0, 0, .65, .01, .01, .7, P["metal"]), sph(0, 0, .15, .3, .3, .3, P["metal"], main=True)]
    out += [box(.15 * math.cos(math.radians(a)), .15 * math.sin(math.radians(a)), .15 + .08 * (k % 3 - 1), .05, .05,
                .05, P["white"], glow=True, rot=(0, 0, a)) for k, a in enumerate(range(0, 360, 30))]
    return out


def b_train_seat(v):
    c = _c(v, {"red": P["red_d"], "green": P["green_d"]}, P["navy"])
    out = [box(0, 0, .45, 1.1, .5, .12, c, main=True), box(0, .25, .9, 1.1, .12, .8, c, main=True),
           box(0, .25, 1.25, .9, .14, .14, P["white"]), box(-.57, 0, .55, .05, .5, .3, P["grey_d"]),
           box(.57, 0, .55, .05, .5, .3, P["grey_d"]), box(0, 0, .2, .9, .4, .4, P["grey_d"])]
    return out


def b_luggage_rack(v):
    out = [box(0, 0, 0, 2.0, .5, .03, P["metal"], main=True), box(0, .25, -.15, 2.0, .03, .3, P["metal"])]
    out += [box(-.6, 0, .15, .5, .35, .3, P["purple"]), box(.2, 0, .12, .44, .3, .24, P["orange"]),
            box(.75, 0, .1, .3, .3, .2, P["teal"])]
    return out


def b_train_window(v):
    return [box(0, 0, 0, 1.2, .06, .8, P["grey"]), box(0, -.032, 0, 1.1, .01, .7, "#bfe6f5", glow=True),
            box(-.2, -.04, -.1, .7, .004, .2, "#8fd18a", glow=True), box(.3, -.04, .18, .3, .004, .08, P["white"],
                                                                         glow=True)]


def b_dryer(v):
    return [box(0, 0, .42, .6, .6, .84, P["white"], main=True), box(0, -.302, .76, .6, .01, .14, P["grey"]),
            cyl(0, -.31, .4, .44, .44, .03, P["metal"], rot=(90, 0, 0)),
            cyl(0, -.32, .4, .34, .34, .02, P["dark"], rot=(90, 0, 0)),
            sph(-.05, -.3, .38, .16, .04, .1, P["pink"]), sph(.07, -.3, .44, .12, .04, .08, P["sky"]),
            box(.15, -.31, .76, .1, .006, .05, P["orange"], glow=True)]


def b_laundry_cart(v):
    return [box(0, 0, .5, .7, .5, .5, P["metal"], main=True), box(0, 0, .55, .66, .46, .48, P["sky"]),
            sph(0, 0, .78, .5, .36, .2, P["white"]), sph(.1, 0, .82, .2, .2, .16, P["yellow"]),
            cyl(0, .25, .95, .03, .03, .7, P["metal"], rot=(0, 90, 0))] + \
        [cyl(sx * .3, sy * .2, .06, .1, .1, .04, P["black"], rot=(0, 90, 0)) for sx in (-1, 1) for sy in (-1, 1)] + \
        [box(sx * .33, sy * .23, .26, .03, .03, .46, P["metal"]) for sx in (-1, 1) for sy in (-1, 1)]


def b_telescope(v):
    c = _c(v, {"blue": P["navy"], "red": P["red"]}, P["white"])
    return [box(-.25, 0, .55, .04, .04, 1.1, P["dark"], rot=(0, 20, 0)), box(.25, 0, .55, .04, .04, 1.1, P["dark"],
                                                                            rot=(0, -20, 0)),
            box(0, .25, .55, .04, .04, 1.1, P["dark"], rot=(-20, 0, 0)), sph(0, 0, 1.1, .12, .12, .12, P["dark"]),
            cyl(0, .1, 1.35, .22, .22, 1.3, c, main=True, rot=(-55, 0, 0)),
            cyl(0, -.45, 1.75, .26, .26, .1, P["dark"], rot=(-55, 0, 0)),
            cyl(0, .5, .95, .08, .08, .2, P["dark"], rot=(-55, 0, 0))]


def b_museum_pedestal(v):
    return [box(0, 0, .5, .6, .6, 1.0, P["white"], main=True), box(0, 0, 1.02, .66, .66, .04, P["cream"]),
            box(0, 0, 1.3, .5, .5, .52, "#cfe8f5"), sph(0, 0, 1.2, .2, .2, .2, P["gold"]),
            box(0, -.31, .7, .3, .006, .1, P["gold_d"])]


def b_rope_barrier(v):
    out = []
    for x in (-.8, .8):
        out += [cyl(x, 0, .03, .3, .3, .06, P["gold"]), cyl(x, 0, .5, .06, .06, .95, P["gold"], main=True),
                sph(x, 0, 1.0, .1, .1, .1, P["gold"])]
    out += [cyl(-.4 + k * .4, 0, .85 - .08 * (1 - abs(k - 1)), .05, .05, .44, P["red_d"], rot=(0, 90, 0))
            for k in range(3)]
    return out


def b_bust_statue(v):
    st = _c(v, {"bronze": "#b08a5a", "gold": P["gold"]}, "#e8e4dc")
    return [box(0, 0, .5, .5, .5, 1.0, "#c8c0b4"), box(0, 0, 1.03, .4, .3, .06, st),
            sph(0, 0, 1.2, .46, .3, .3, st, main=True), cyl(0, 0, 1.38, .12, .12, .12, st),
            sph(0, 0, 1.55, .26, .28, .32, st, main=True), sph(0, .02, 1.66, .28, .28, .16, st)]


def b_glass_case(v):
    return [box(0, 0, .4, 1.4, .7, .8, P["wood_d"], main=True), box(0, 0, 1.05, 1.36, .66, .5, "#cfe8f5",
                                                                      glow=True),
            box(0, 0, 1.31, 1.42, .72, .03, P["wood_d"]), sph(-.35, 0, .88, .22, .22, .12, P["gold"]),
            box(.2, 0, .85, .3, .2, .08, P["red"]), box(.45, 0, .88, .1, .1, .14, P["teal"])]


def b_dino_skeleton(v):
    b = "#efe6d0"
    out = [box(-.4, 0, .04, .8, .5, .08, P["grey_d"]), box(.6, 0, .04, .5, .4, .08, P["grey_d"]),
           cyl(-.4, 0, .5, .05, .05, .9, P["metal"]), cyl(.6, 0, .4, .05, .05, .7, P["metal"])]
    for k in range(9):
        x = -1.2 + k * .25
        z = 1.0 + .3 * math.sin(k / 8 * math.pi)
        out += [sph(x, 0, z, .14, .14, .14, b, main=True), cyl(x, 0, z - .22, .04, .2, .36, b, rot=(0, 0, 0))]
    out += [cyl(1.15, 0, 1.15, .06, .06, .5, b, rot=(0, -40, 0)), box(1.5, 0, 1.38, .5, .22, .26, b),
            box(1.55, 0, 1.24, .4, .18, .08, b), sph(1.4, -.08, 1.45, .06, .04, .06, P["dark"])]
    out += [cyl(-.1, sy * .15, .55, .1, .1, .9, b) for sy in (-1, 1)]
    out += [cyl(-1.6, 0, .75, .06, .06, .7, b, rot=(0, 55, 0)), cyl(-1.95, 0, .52, .05, .05, .5, b, rot=(0, 65, 0))]
    return out


# --------------------------------------------------------------------------- the catalogue
MORE = {
    "street_lamp": _e("Street lamp", ["street lamp", "street light", "streetlight", "lamp post"], 3.6, b_street_lamp,
                      "Street", "near"),
    "bus_stop": _e("Bus stop", ["bus stop", "bus shelter", "tram stop"], 2.5, b_bus_stop, "Street", "near", "floor",
                   ("blue", "red", "green")),
    "newspaper_box": _e("Newspaper box", ["newspaper box", "newspaper stand", "news box", "newspapers"], .96,
                        b_newspaper_box, "Street", "near", "floor", ("blue", "red", "yellow")),
    "parking_meter": _e("Parking meter", ["parking meter", "meter"], 1.5, b_parking_meter, "Street", "near", "floor",
                        (), ("water", "electric", "gas", "speed", "power", "smart", "metre", "square")),
    "phone_booth": _e("Phone booth", ["phone booth", "telephone box", "phone box", "telephone booth"], 2.5,
                      b_phone_booth, "Street", "near", "floor", ("red", "blue", "green")),
    "street_sign": _e("Street sign", ["street sign", "road sign", "corner sign", "street name sign"], 2.6,
                      b_street_sign, "Street", "near", "floor", (), ("stop", "warning", "speed", "yield")),
    "vending_machine": _e("Vending machine", ["vending machine", "snack machine", "soda machine", "drinks machine"],
                          1.9, b_vending_machine, "Shop", "wall", "floor", ("red", "blue", "green")),
    "atm": _e("Cash machine", ["atm", "cash machine", "cashpoint", "bank machine"], 1.72, b_atm, "Shop", "wall"),
    "food_cart": _e("Food cart", ["food cart", "street food cart", "hot dog cart", "hot dog stand", "food stand",
                                  "taco cart", "snack cart"], 2.45, b_food_cart, "Shop", "near", "floor",
                    ("yellow", "blue", "red", "green")),
    "ice_cream_cart": _e("Ice cream cart", ["ice cream cart", "ice cream stand", "gelato cart"], 2.75,
                         b_ice_cream_cart, "Shop", "near"),
    "market_stall": _e("Market stall", ["market stall", "fruit stall", "stall", "farmers market", "booth",
                                        "street stall", "vendor stall"], 2.65, b_market_stall, "Shop", "near",
                       "floor", ("red", "blue", "green"), ("phone", "photo", "ticket", "toll", "dj", "voting")),
    "planter_box": _e("Flower planter", ["planter", "planter box", "flower box", "window box", "flower bed",
                                         "flowerbed"], .82, b_planter_box, "Plants", "near"),
    "bike_rack": _e("Bike rack", ["bike rack", "bicycle rack", "bike stand"], .82, b_bike_rack, "Street", "near"),
    "bicycle": _e("Bicycle", ["bicycle", "bike", "push bike", "cycle"], 1.05, b_bicycle, "Vehicles", "near", "floor",
                  ("red", "blue", "green", "yellow", "pink"), ("motor", "dirt", "rack", "lane", "path", "shop",
                                                               "exercise", "stationary", "pump", "race", "life")),
    "scooter": _e("Kick scooter", ["kick scooter", "scooter", "push scooter"], 1.05, b_scooter, "Vehicles", "near",
                  "floor", ("teal", "blue", "pink", "green"), ("motor", "electric", "mobility", "vespa")),
    "car": _e("Car", ["car", "sedan", "automobile", "family car", "taxi", "cab", "police car", "cop car"], 1.55, b_car,
              "Vehicles", "near", "floor", ("red", "blue", "yellow", "green", "white", "black", "pink", "taxi",
                                            "police"),
              ("toy", "race", "racing", "sports", "cable", "train", "park", "parking", "wash", "boot", "key", "seat",
               "alarm", "crash", "chase", "show", "dealer", "salesman", "rental", "pool", "bumper", "ride",
               "carriage", "railway", "tram", "rail", "sleeping", "dining", "flying", "hover")),
    "van": _e("Van", ["van", "delivery van", "camper van", "minivan", "mail van", "ice cream van"], 2.3, b_van,
              "Vehicles", "near", "floor", ("white", "blue", "red", "yellow", "green"), ("toy",)),
    "bus": _e("Bus", ["bus", "city bus", "school bus", "coach"], 2.9, b_bus, "Vehicles", "near", "floor",
              ("yellow", "red", "blue", "green"), ("stop", "toy", "station", "driver", "ticket", "shelter", "lane",
                                                   "pass", "boy", "tour", "data", "usb", "network")),
    "truck": _e("Truck", ["truck", "lorry", "delivery truck", "big rig"], 3.0, b_truck, "Vehicles", "near", "floor",
                ("red", "blue", "green", "yellow"), ("fire", "toy", "monster", "dump", "ice", "food", "tow", "garbage",
                                                     "pickup", "driver", "stop", "taco")),
    "motorbike": _e("Motorbike", ["motorbike", "motorcycle", "moped", "dirt bike", "vespa", "motor scooter"], 1.15,
                    b_motorbike, "Vehicles", "near", "floor", ("red", "blue", "black", "green")),
    "shopping_cart": _e("Shopping cart", ["shopping cart", "shopping trolley", "trolley", "grocery cart"], 1.08,
                        b_shopping_cart, "Shop", "near", "floor", (), ("problem", "tea", "bus", "luggage")),
    "dumpster": _e("Dumpster", ["dumpster", "skip", "garbage container", "big bin", "wheelie bin"], 1.3, b_dumpster,
                   "Street", "near", "floor", ("green", "blue", "grey"), ("fire", "diving", "dive")),
    "recycling_bins": _e("Recycling bins", ["recycling bins", "recycling", "recycle bins", "bins"], 1.05,
                         b_recycling_bins, "Street", "near"),
    "billboard": _e("Billboard", ["billboard", "advert", "advertisement", "hoarding", "ad board"], 5.8, b_billboard,
                    "Street", "near", "floor", ("yellow", "pink", "blue", "green"), ("music", "chart", "hot")),
    "sandwich_board": _e("Sandwich board", ["sandwich board", "a-frame sign", "chalkboard sign", "pavement sign",
                                            "menu sign"], 1.0, b_sandwich_board, "Shop", "near", "floor",
                         ("chalk", "white")),
    "shop_awning": _e("Shop awning", ["awning", "shop awning", "canopy"], .5, b_shop_awning, "Shop", "wall", "wall",
                      ("red", "blue", "green", "yellow"), ("forest", "tree", "bed", "rain")),
    "grocery_shelf": _e("Grocery shelf", ["grocery shelf", "supermarket shelf", "store shelf", "shop shelf",
                                          "aisle", "shelves of food", "shelf of cans", "pantry shelf"], 2.0,
                        b_grocery_shelf, "Shop", "wall", "floor", ("mix", "cans", "boxes", "bottles")),
    "freezer_chest": _e("Chest freezer", ["chest freezer", "ice cream freezer", "freezer chest", "frozen food"], .9,
                        b_freezer_chest, "Shop", "near"),
    "checkout": _e("Checkout", ["checkout", "checkout counter", "till", "cash desk", "checkout lane"], 1.65,
                   b_checkout, "Shop", "near"),
    "cash_register": _e("Cash register", ["cash register", "register", "cash till"], .42, b_cash_register, "Shop",
                        "scatter", "table"),
    "shopping_basket": _e("Shopping basket", ["shopping basket", "basket"], .5, b_shopping_basket, "Shop", "scatter",
                          "floor", ("red", "blue", "green"),
                          ("basketball", "fruit", "picnic", "laundry", "case", "bike", "egg", "hanging", "waste",
                           "bread", "wicker", "easter", "flower")),
    "produce_stand": _e("Produce stand", ["produce stand", "vegetable stand", "fruit stand", "veg display"], 1.1,
                        b_produce_stand, "Shop", "near"),
    "display_case": _e("Display case", ["display case", "cake display", "bakery counter", "pastry case",
                                        "glass counter"], 1.34, b_display_case, "Shop", "near"),
    "cake_stand": _e("Cake stand", ["cake stand", "cake dome", "cake under glass"], .58, b_cake_stand, "Shop",
                     "scatter", "table"),
    "coffee_machine_big": _e("Cafe coffee machine", ["cafe coffee machine", "barista machine", "big coffee machine",
                                                     "coffee machine"], .94, b_coffee_machine_big, "Shop", "scatter",
                             "table"),
    "menu_board": _e("Menu board", ["menu board", "menu", "price board", "chalk menu"], 1.0, b_menu_board, "Shop",
                     "wall", "wall", (), ("item", "settings", "pause", "start", "game", "dropdown")),
    "bread_shelf": _e("Bread shelf", ["bread shelf", "bakery shelf", "bread rack", "loaves", "bakery display"], 1.8,
                      b_bakery_bread_shelf, "Shop", "wall"),
    "monitor": _e("Computer monitor", ["computer monitor", "monitor", "computer screen", "screen", "display"], .52,
                  b_monitor, "Tech", "scatter", "table", (),
                  ("heart", "baby", "lizard", "hall", "touch", "big", "giant", "movie", "cinema", "projector", "tv",
                   "phone", "case", "loading", "title", "blue", "split", "smoke", "privacy", "sun", "folding")),
    "keyboard": _e("Keyboard", ["computer keyboard", "keyboard", "keys"], .03, b_keyboard, "Tech", "scatter", "table",
                   (), ("piano", "music", "synth", "electric", "player", "car", "house", "door", "skeleton", "key")),
    "office_desk": _e("Office desk", ["office desk", "work station", "workstation", "computer desk with monitor"],
                      1.3, b_office_desk, "Office", "near"),
    "printer": _e("Printer", ["printer", "printing machine"], .34, b_printer, "Office", "scatter", "table", (),
                  ("3d", "money", "press")),
    "filing_cabinet": _e("Filing cabinet", ["filing cabinet", "file cabinet", "files", "office drawers"], 1.3,
                         b_filing_cabinet, "Office", "wall", "floor", ("grey", "green", "beige")),
    "whiteboard_stand": _e("Whiteboard", ["whiteboard", "white board", "dry erase board", "flip chart"], 1.85,
                           b_whiteboard_stand, "Office", "near"),
    "photocopier": _e("Photocopier", ["photocopier", "copier", "copy machine", "xerox"], 1.06, b_photocopier, "Office",
                      "wall"),
    "server_rack": _e("Server rack", ["server rack", "server", "servers", "data centre", "data center",
                                      "mainframe", "supercomputer"], 2.0, b_server_rack, "Tech", "wall", "floor", (),
                      ("waiter", "minecraft", "discord", "game", "private", "dedicated", "web")),
    "cubicle": _e("Office cubicle", ["cubicle", "office cubicle", "office booth"], 1.5, b_cubicle, "Office", "near",
                  "floor", ("grey", "blue", "green")),
    "projector_screen": _e("Projector screen", ["projector screen", "projection screen", "pull down screen",
                                                "movie screen", "cinema screen"], 2.55, b_projector_screen, "Office",
                           "wall"),
    "lockers": _e("Lockers", ["lockers", "locker", "school lockers", "gym lockers"], 2.0, b_lockers, "School", "wall",
                  "floor", ("blue", "red", "green", "yellow"), ("room", "davy", "jones")),
    "teacher_desk": _e("Teacher's desk", ["teacher desk", "teachers desk", "teacher's desk"], 1.0, b_teacher_desk,
                       "School", "near"),
    "student_desk": _e("Student desk", ["student desk", "desk and chair", "classroom desk", "pupil desk"], .9,
                       b_student_desk, "School", "near"),
    "book_cart": _e("Book cart", ["book cart", "library cart", "book trolley"], 1.1, b_book_cart, "School", "near"),
    "card_catalogue": _e("Card catalogue", ["card catalogue", "card catalog", "library drawers", "index cards"], 1.2,
                         b_card_catalogue, "School", "wall"),
    "hospital_bed": _e("Hospital bed", ["hospital bed", "sickbed", "patient bed", "medical bed"], 1.2,
                       b_hospital_bed, "Hospital", "near"),
    "iv_stand": _e("IV drip stand", ["iv stand", "iv drip", "drip stand", "drip", "iv pole"], 1.95, b_iv_stand,
                   "Hospital", "near"),
    "heart_monitor": _e("Heart monitor", ["heart monitor", "heart rate monitor", "patient monitor", "ecg"], 1.42,
                        b_heart_monitor, "Hospital", "near"),
    "wheelchair": _e("Wheelchair", ["wheelchair", "wheel chair"], .95, b_wheelchair, "Hospital", "near", "floor",
                     ("blue", "red", "black")),
    "medicine_cabinet": _e("Medicine cabinet", ["medicine cabinet", "medical cabinet", "pharmacy shelf",
                                                "medicine shelf"], 1.8, b_medicine_cabinet, "Hospital", "wall"),
    "privacy_screen": _e("Folding screen", ["folding screen", "privacy screen", "room divider", "hospital screen"],
                         1.8, b_privacy_screen, "Hospital", "near", "floor", ("pink", "blue", "green")),
    "first_aid_kit": _e("First aid kit", ["first aid kit", "first aid", "medical kit", "medkit", "health pack"], .28,
                        b_first_aid_kit, "Hospital", "scatter", "table"),
    "xray_lightbox": _e("X-ray lightbox", ["x-ray", "xray", "x ray", "x-ray lightbox", "lightbox"], .7,
                        b_xray_lightbox, "Hospital", "wall", "wall", (), ("vision", "glasses", "specs")),
    "bowling_pin": _e("Bowling pin", ["bowling pin", "skittle", "pin"], .38, b_bowling_pin, "Fun", "scatter", "floor",
                      (), ("hair", "safety", "push", "drawing", "rolling", "code", "pin code", "bowling alley",
                           "map", "board")),
    "bowling_ball": _e("Bowling ball", ["bowling ball"], .22, b_bowling_ball, "Fun", "scatter", "floor",
                       ("blue", "red", "purple", "black")),
    "bowling_lane": _e("Bowling lane", ["bowling lane", "bowling alley", "bowling"], .4, b_bowling_lane, "Fun",
                       "near", "floor", (), ("ball", "pin", "shoe", "shoes")),
    "claw_machine": _e("Claw machine", ["claw machine", "crane game", "prize machine", "grabber machine"], 2.06,
                       b_claw_machine, "Fun", "wall", "floor", ("pink", "blue", "yellow")),
    "pinball": _e("Pinball machine", ["pinball", "pinball machine", "flipper machine"], 1.8, b_pinball, "Fun", "wall",
                  "floor", ("purple", "red", "blue")),
    "jukebox": _e("Jukebox", ["jukebox", "juke box"], 1.55, b_jukebox, "Music", "wall"),
    "popcorn_machine": _e("Popcorn machine", ["popcorn machine", "popcorn maker", "popcorn cart"], 1.62,
                          b_popcorn_machine, "Fun", "near"),
    "ticket_booth": _e("Ticket booth", ["ticket booth", "box office", "ticket office", "kiosk"], 2.7, b_ticket_booth,
                       "Fun", "near", "floor", ("red", "blue", "green")),
    "theatre_seats": _e("Theatre seats", ["theatre seats", "theater seats", "cinema seats", "auditorium seats",
                                          "row of seats", "seats"], 1.15, b_theatre_seats, "Fun", "near", "floor",
                        ("red", "blue", "purple"), ("car", "train", "plane", "toilet", "back", "front", "bus")),
    "spotlight_stand": _e("Stage spotlight", ["stage spotlight", "spotlight", "stage light", "studio light",
                                              "flood light", "floodlight"], 1.75, b_spotlight_stand, "Fun", "near"),
    "mic_stand": _e("Microphone stand", ["microphone stand", "mic stand", "stand-up mic", "standing microphone"], 1.72,
                    b_mic_stand, "Music", "near"),
    "talk_show_desk": _e("Talk show desk", ["talk show desk", "host desk", "news desk", "anchor desk",
                                            "late night desk"], 1.35, b_talk_show_desk, "Fun", "near", "floor",
                         ("purple", "red", "blue")),
    "director_chair": _e("Director's chair", ["director chair", "directors chair", "director's chair",
                                              "folding chair"], 1.0, b_director_chair, "Fun", "near", "floor",
                         ("black", "red", "blue")),
    "film_camera": _e("Film camera", ["film camera", "movie camera", "tv camera", "studio camera", "camera on a tripod",
                                      "video camera"], 1.95, b_film_camera, "Fun", "near"),
    "dj_deck": _e("DJ deck", ["dj deck", "dj booth", "dj table", "turntables", "decks", "mixing desk"], 1.1, b_dj_deck,
                  "Music", "near"),
    "disco_ball": _e("Disco ball", ["disco ball", "mirror ball", "glitter ball"], 1.0, b_disco_ball, "Fun", "near",
                     "floor"),
    "train_seat": _e("Train seat", ["train seat", "train seats", "bus seat", "passenger seat", "carriage seat"], 1.32,
                     b_train_seat, "Vehicles", "near", "floor", ("navy", "red", "green")),
    "luggage_rack": _e("Luggage rack", ["luggage rack", "overhead rack", "luggage shelf", "luggage"], .45,
                       b_luggage_rack, "Vehicles", "wall", "wall", (), ("carousel", "lost", "claim", "tag")),
    "train_window": _e("Train window", ["train window", "bus window", "carriage window", "view from the train"], .8,
                       b_train_window, "Vehicles", "wall", "wall"),
    "dryer": _e("Tumble dryer", ["tumble dryer", "dryer", "clothes dryer", "drying machine"], .84, b_dryer, "Home",
                "wall", "floor", (), ("hair", "hand", "blow", "salad")),
    "laundry_cart": _e("Laundry cart", ["laundry cart", "laundry trolley", "laundromat cart"], 1.0, b_laundry_cart,
                       "Home", "near"),
    "telescope": _e("Telescope", ["telescope", "star telescope", "spyglass"], 2.0, b_telescope, "Science", "near",
                    "floor", ("white", "blue", "red"), ("space", "radio", "hubble", "webb", "james")),
    "museum_pedestal": _e("Museum pedestal", ["museum pedestal", "display pedestal", "exhibit", "artifact",
                                              "museum exhibit", "pedestal", "plinth"], 1.56, b_museum_pedestal,
                          "Museum", "near"),
    "rope_barrier": _e("Rope barrier", ["rope barrier", "velvet rope", "queue barrier", "stanchion"], 1.05,
                       b_rope_barrier, "Museum", "near"),
    "bust_statue": _e("Bust statue", ["bust", "statue bust", "marble bust", "bust statue", "head statue",
                                      "sculpture"], 1.72, b_bust_statue, "Museum", "near", "floor",
                      ("marble", "bronze", "gold"), ("drug", "dust", "ghost", "myth", "balloon", "busted", "budget")),
    "glass_case": _e("Glass case", ["glass case", "glass cabinet", "showcase", "museum case", "jewel case"], 1.33,
                     b_glass_case, "Museum", "near"),
    "dino_skeleton": _e("Dinosaur skeleton", ["dinosaur skeleton", "dino skeleton", "fossil skeleton",
                                              "t-rex skeleton", "skeleton of a dinosaur", "fossil"], 1.85,
                        b_dino_skeleton, "Museum", "near"),
}

import stock_props as _stock  # noqa: E402
_stock.add_more(MORE, __name__)
