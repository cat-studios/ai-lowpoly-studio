"""Stock props, part 10: vehicles, buildings, street furniture, construction, rail and harbour (2026-12-08, the
1,000-prop round). Rules: stock_props.py's docstring. Loaded by stock_props._merge_more.
"""
from stock_props import P, _e, box, cone, cyl, pyr, rock, sph  # noqa: F401


def _c(v, opts, default):
    return opts.get(v, default)


def _wheels(xs, ys, r=.36, w=.22, z=None):
    return [cyl(x, y, r if z is None else z, r * 2, r * 2, w, P["black"], rot=(90, 0, 0)) for x in xs for y in ys]


def _van(body, length=4.4, width=1.8, height=2.0, stripe=None, light=None):
    """A boxy road vehicle seen side-on along x, nose at +x: body, windscreen, side windows, wheels."""
    def b(v):
        hl, hw = length / 2, width / 2
        out = [box(0, 0, .3 + height / 2, length, width, height, body, main=True),
               box(hl + .01, 0, .3 + height * .72, .02, width * .9, height * .35, P["glass"]),
               box(hl - .6, -hw - .01, .3 + height * .72, .7, .02, height * .3, P["glass"]),
               box(hl + .05, 0, .45, .1, width, .2, P["grey_d"])]
        out += _wheels((-hl + .7, hl - .7), (-hw, hw))
        if stripe:
            out.append(box(0, -hw - .012, .3 + height * .4, length * .96, .02, height * .14, stripe))
        if light:
            out += [box(hl - .9, -.3, .3 + height + .08, .3, .18, .16, light[0], glow=True),
                    box(hl - .9, .3, .3 + height + .08, .3, .18, .16, light[1], glow=True)]
        return out
    return b


def _car(body, top=None):
    def b(v):
        out = [box(0, 0, .55, 4.0, 1.7, .6, body, main=True), box(-.2, 0, 1.12, 2.2, 1.55, .55, top or body),
               box(.92, 0, 1.12, .02, 1.4, .45, P["glass"], rot=(0, -30, 0)),
               box(-.2, -.78, 1.12, 1.9, .02, .38, P["glass"]), box(2.0, 0, .55, .05, 1.5, .15, P["white"], glow=True)]
        return out + _wheels((-1.3, 1.3), (-.82, .82), .34)
    return b


def _building(wall, roof, w, d, h, floors, win=P["sky"], door=P["wood_d"], flat=False):
    def b(v):
        out = [box(0, 0, h / 2, w, d, h, wall, main=True)]
        out.append(box(0, 0, h + .2, w + .2, d + .2, .4, roof) if flat else pyr(0, 0, h + w * .25, w + .3, d + .3,
                                                                                 w * .5, roof))
        fh = h / floors
        cols = max(2, int(w / 1.6))
        for f in range(floors):
            for k in range(cols):
                x = -w / 2 + (k + .5) * w / cols
                if f == 0 and k == cols // 2:
                    out.append(box(x, -d / 2 - .01, 1.0, 1.0, .02, 2.0, door))
                else:
                    out.append(box(x, -d / 2 - .01, f * fh + fh * .55, .8, .02, fh * .45, win))
        return out
    return b


# --------------------------------------------------------------------------- vehicles
def b_fire_truck(v):
    out = _van(P["red"], 7.0, 2.4, 2.4, P["white"], (P["red"], P["blue"]))(v)
    return out + [box(-.5, 0, 3.0, 5.0, .5, .12, P["metal"]), box(-.5, 0, 3.12, 5.0, .4, .04, P["grey"]),
                  cyl(-2.0, -1.25, 1.2, .5, .5, .3, P["metal"], rot=(90, 0, 0))]


def b_school_bus(v):
    out = _van(P["yellow"], 8.0, 2.4, 2.4, P["black"])(v)
    out += [box(-.6 + k * 1.2 - 2.0, -1.21, 2.0, .9, .02, .7, P["glass"]) for k in range(5)]
    return out + [box(4.3, 0, .9, .8, 2.2, 1.0, P["yellow"]), box(-4.01, 0, 1.8, .02, 1.6, .4, P["red"])]


def b_food_truck(v):
    c = _c(v, {"pink": P["pink"], "blue": P["sky"], "green": "#7ad0a0"}, P["orange"])
    out = _van(c, 5.5, 2.2, 2.4)(v)
    return out + [box(-.6, -1.11, 1.8, 2.4, .02, 1.0, P["dark"]), box(-.6, -1.4, 2.45, 2.6, .6, .06, P["white"],
                                                                      rot=(20, 0, 0)),
                  box(-.6, -1.15, 1.28, 2.6, .3, .06, P["metal"]), box(-.6, -1.12, 2.55, 2.2, .02, .35, P["yellow"])]


def b_forklift(v):
    return [box(0, 0, .6, 1.4, 1.0, .8, P["yellow"], main=True), box(-.3, 0, 1.6, 1.0, 1.0, .06, P["black"]),
            box(-.7, 0, 1.0, .05, 1.0, 1.2, P["black"]), box(.2, 0, 1.0, .05, 1.0, 1.2, P["black"]),
            box(.9, 0, 1.2, .1, .9, 2.2, P["grey_d"]), box(1.3, -.3, .15, .8, .1, .06, P["metal"]),
            box(1.3, .3, .15, .8, .1, .06, P["metal"]), box(-.4, 0, .95, .4, .5, .1, P["black"])] + \
        _wheels((-.45, .45), (-.5, .5), .3)


def b_golf_cart(v):
    return [box(0, 0, .55, 2.2, 1.2, .3, P["white"], main=True), box(.2, 0, .75, .6, 1.0, .2, P["green_d"]),
            box(.2, .3, 1.05, .6, .3, .5, P["green_d"]), box(-.1, 0, 1.95, 2.0, 1.3, .08, P["white"]),
            box(.9, 0, 1.3, .04, 1.1, 1.2, P["glass"])] + \
        [box(x, y, 1.25, .05, .05, 1.4, P["metal"]) for x in (-.9, .95) for y in (-.55, .55)] + \
        _wheels((-.7, .7), (-.55, .55), .25)


def b_camper_van(v):
    out = _van(P["white"], 5.2, 2.0, 2.3, "#5ab0c8")(v)
    return out + [box(0, 0, 1.5, 5.24, 2.04, .5, "#5ab0c8"), box(-.8, -1.01, 2.0, 1.0, .02, .6, P["glass"]),
                  box(-1.5, 0, 2.75, 1.6, 1.2, .3, P["white"]), box(-2.2, -1.01, 1.0, .8, .02, 1.6, P["cream"])]


def b_excavator(v):
    return [box(0, 0, .35, 3.2, 2.2, .6, P["dark"]), box(-.2, 0, 1.4, 2.6, 2.0, 1.4, P["yellow"], main=True),
            box(.6, -.5, 2.4, 1.1, 1.0, 1.1, P["yellow"]), box(.6, -1.01, 2.4, .9, .02, .8, P["glass"]),
            box(1.9, .3, 2.8, 2.8, .4, .4, P["yellow"], rot=(0, -35, 0)), box(3.4, .3, 2.0, .4, .4, 2.0, P["yellow"],
                                                                               rot=(0, 15, 0)),
            box(3.6, .3, .7, .9, .8, .6, P["grey_d"])]


def b_bulldozer(v):
    return [box(0, 0, .45, 3.4, 2.4, .8, P["dark"]), box(-.2, 0, 1.4, 2.6, 2.0, 1.2, P["yellow"], main=True),
            box(-.6, 0, 2.6, 1.4, 1.6, 1.2, P["yellow"]), box(-.6, -.81, 2.6, 1.2, .02, .9, P["glass"]),
            box(2.2, 0, .8, .3, 3.0, 1.4, P["grey"], rot=(0, -10, 0)), cyl(.5, .4, 2.5, .2, .2, 1.0, P["black"])]


def b_cement_mixer(v):
    out = _van(P["white"], 6.5, 2.4, 1.0)(v)
    return out + [box(2.6, 0, 2.0, 1.3, 2.3, 1.6, P["red"]), box(3.26, 0, 2.2, .02, 2.0, .7, P["glass"]),
                  cyl(-.6, 0, 2.5, 2.2, 2.2, 3.6, P["orange"], rot=(0, 80, 0)),
                  cone(-2.6, 0, 2.8, 1.4, 1.4, .8, P["orange"], rot=(0, -80, 0))]


def b_tower_crane(v):
    out = [box(0, 0, .3, 3.0, 3.0, .6, P["grey"]), box(0, 0, 9.0, 1.2, 1.2, 17.0, P["yellow"], main=True),
           box(3.0, 0, 17.8, 13.0, .8, .8, P["yellow"]), box(-2.6, 0, 17.4, 2.0, 1.6, 1.4, P["grey_d"]),
           box(0, -.7, 17.2, 1.4, .3, 1.4, P["glass"]), cyl(7.0, 0, 13.0, .06, .06, 9.0, P["black"]),
           box(7.0, 0, 8.3, .8, .8, .4, P["red"])]
    return out + [box(0, -.62, 1.0 + k * 2.0, 1.2, .04, .06, P["yellow_d"] if "yellow_d" in P else P["gold_d"],
                      rot=(0, 45, 0)) for k in range(8)]


def b_sailboat(v):
    c = _c(v, {"blue": P["blue_d"], "red": P["red"]}, P["white"])
    return [box(0, 0, .5, 4.0, 1.4, .8, c, main=True), pyr(2.3, 0, .55, 1.0, 1.4, .8, c, rot=(0, 90, 0)),
            box(0, 0, .95, 3.6, 1.2, .1, P["wood"]), cyl(.2, 0, 3.4, .1, .1, 5.0, P["wood_d"]),
            pyr(-.6, 0, 3.0, 1.6, .05, 3.8, P["white"], rot=(0, 0, 0)), pyr(1.0, 0, 2.6, 1.2, .05, 3.0, P["cream"]),
            box(0, -.71, .7, 3.8, .02, .12, P["navy"])]


def b_speedboat(v):
    c = _c(v, {"blue": P["blue"], "white": P["white"]}, P["red"])
    return [box(-.2, 0, .45, 3.6, 1.6, .7, c, main=True), pyr(2.0, 0, .45, 1.0, 1.6, .7, c, rot=(0, 90, 0)),
            box(.2, 0, .95, .3, 1.4, .5, P["glass"], rot=(0, -30, 0)), box(-.8, 0, .85, 1.6, 1.2, .2, P["cream"]),
            box(-2.1, 0, .7, .4, .4, .8, P["dark"]), box(0, -.81, .55, 3.4, .02, .12, P["white"])]


def b_fishing_boat(v):
    return [box(0, 0, .6, 5.0, 2.0, 1.0, "#3a6a8a", main=True), pyr(2.8, 0, .6, 1.2, 2.0, 1.0, "#3a6a8a",
                                                                    rot=(0, 90, 0)),
            box(0, 0, 1.12, 5.0, 2.0, .06, P["red"]), box(-1.0, 0, 1.9, 1.6, 1.6, 1.4, P["white"]),
            box(-1.0, -.81, 2.1, 1.2, .02, .5, P["glass"]), cyl(.8, 0, 2.6, .1, .1, 3.0, P["wood_d"]),
            box(1.6, 0, 3.6, .05, 1.8, .05, P["wood_d"], rot=(0, 30, 0)), cyl(1.0, .4, 1.3, .6, .6, .4, P["orange"],
                                                                             rot=(90, 0, 0))]


def b_helicopter(v):
    c = _c(v, {"red": P["red"], "white": P["white"], "yellow": P["yellow"]}, P["blue"])
    return [sph(0, 0, 1.3, 3.0, 1.8, 1.8, c, main=True), sph(.9, 0, 1.4, 1.2, 1.5, 1.4, P["glass"]),
            cyl(-2.6, 0, 1.6, .4, .4, 3.0, c, rot=(0, 90, 0)), box(-4.0, 0, 2.0, .3, .1, 1.0, c),
            cyl(0, 0, 2.35, .2, .2, .4, P["dark"]), box(0, 0, 2.55, 8.0, .3, .04, P["dark"]),
            box(0, 0, 2.55, .3, 8.0, .04, P["dark"]), box(0, -.8, .15, 2.6, .1, .1, P["dark"]),
            box(0, .8, .15, 2.6, .1, .1, P["dark"])]


def b_small_plane(v):
    c = _c(v, {"yellow": P["yellow"], "blue": P["blue"]}, P["white"])
    return [cyl(0, 0, 1.2, 1.2, 1.2, 6.0, c, rot=(0, 90, 0), main=True), cone(3.3, 0, 1.2, 1.0, 1.0, .8, P["red"],
                                                                            rot=(0, 90, 0)),
            box(.6, 0, 1.4, 1.4, 8.0, .12, c), box(-2.6, 0, 1.9, .8, .1, 1.3, c), box(-2.6, 0, 1.3, .7, 2.6, .1, c),
            box(1.5, 0, 1.75, 1.0, .9, .3, P["glass"]), box(3.75, 0, 1.2, .05, 2.0, .2, P["dark"])] + \
        [cyl(1.0, y, .35, .7, .7, .2, P["black"], rot=(90, 0, 0)) for y in (-.9, .9)] + \
        [box(1.0, y, .8, .1, .1, .8, P["grey_d"]) for y in (-.9, .9)]


def b_hot_air_balloon(v):
    cols = {"rainbow": (P["red"], P["yellow"]), "blue": (P["blue"], P["white"])}.get(v, (P["red"], P["white"]))
    out = [sph(0, 0, 9.0, 8.0, 8.0, 9.0, cols[0], main=True), cone(0, 0, 4.4, 4.4, 4.4, 2.8, cols[0],
                                                                    rot=(180, 0, 0))]
    out += [sph(0, 0, 9.0, 8.1, 1.6, 9.1, cols[1], rot=(0, 0, a)) for a in (0, 60, 120)]
    out += [box(0, 0, .6, 1.6, 1.6, 1.2, P["tan_d"]), box(0, 0, 1.25, 1.7, 1.7, .1, P["brown"])]
    return out + [cyl(x, y, 2.2, .04, .04, 2.0, P["dark"]) for x in (-.7, .7) for y in (-.7, .7)]


def b_steam_train(v):
    return [box(-1.8, 0, 1.8, 2.2, 2.2, 2.6, "#2a5a44", main=True), cyl(1.0, 0, 1.6, 2.0, 2.0, 3.6, "#2a5a44",
                                                                        rot=(0, 90, 0)),
            cyl(2.2, 0, 3.0, .6, .6, 1.2, P["black"]), cone(2.2, 0, 3.7, .9, .9, .4, P["black"], rot=(180, 0, 0)),
            box(-1.8, 0, 3.15, 2.5, 2.5, .2, P["red"]), cyl(2.85, 0, 1.6, 1.6, 1.6, .1, P["red"], rot=(0, 90, 0)),
            box(-1.8, -1.11, 2.2, 1.2, .02, .8, P["glowy"], glow=True), box(3.0, 0, .5, .8, 2.0, .6, P["red"],
                                                                            rot=(0, -30, 0))] + \
        [cyl(x, y, .55, 1.1, 1.1, .2, P["red_d"], rot=(90, 0, 0)) for x in (-1.8, 0, 1.6) for y in (-1.1, 1.1)]


def b_tram(v):
    c = _c(v, {"red": P["red"], "green": "#3a8a5a"}, P["yellow"])
    out = [box(0, 0, 1.6, 8.0, 2.4, 2.6, c, main=True), box(0, 0, 3.0, 7.8, 2.2, .2, P["white"]),
           box(0, 0, .45, 8.0, 2.4, .3, P["dark"]), box(0, 0, 3.6, 1.6, .1, 1.0, P["dark"], rot=(0, 30, 0))]
    out += [box(-3.0 + k * 1.5, -1.21, 2.1, 1.1, .02, .9, P["glass"]) for k in range(5)]
    return out + [box(4.01, 0, 2.1, .02, 2.0, 1.0, P["glass"])]


# --------------------------------------------------------------------------- street furniture
def b_picnic_table(v):
    c = _c(v, {"green": "#5a8a4a", "red": P["red_d"]}, P["wood"])
    out = [box(0, 0, .75, 1.8, .8, .06, c, main=True), box(0, -.65, .45, 1.8, .3, .05, c),
           box(0, .65, .45, 1.8, .3, .05, c)]
    return out + [box(x, 0, .38, .08, 1.6, .06, P["wood_d"], rot=(30 * s, 0, 0)) for x in (-.7, .7) for s in (-1, 1)]


def b_bollards(v):
    return [cyl(-.8 + k * .8, 0, .45, .2, .2, .9, P["grey_d"], main=(k == 0)) for k in range(3)] + \
        [box(-.8 + k * .8, 0, .78, .21, .21, .08, P["yellow"]) for k in range(3)]


def b_road_barrier(v):
    out = [box(0, 0, .8, 2.0, .1, .3, P["white"], main=True)]
    out += [box(-.75 + k * .5, -.052, .8, .25, .01, .3, P["red"], rot=(0, 30, 0)) for k in range(4)]
    return out + [box(x, 0, .4, .1, .5, .8, P["grey_d"]) for x in (-.9, .9)] + \
        [sph(x, 0, 1.0, .12, .12, .12, P["orange"], glow=True) for x in (-.9, .9)]


def b_traffic_barrel(v):
    out = [cyl(0, 0, .5, .6, .6, 1.0, P["orange"], main=True), cyl(0, 0, .03, .8, .8, .06, P["black"])]
    return out + [cyl(0, 0, .3 + k * .3, .61, .61, .1, P["white"]) for k in range(2)]


def b_scaffolding(v):
    out = []
    for f in range(3):
        z = f * 1.8
        out += [box(0, 0, z + 1.8, 3.6, 1.0, .06, P["wood"], main=(f == 0)),
                box(0, -.5, z + 2.3, 3.6, .04, .04, P["metal"])]
        out += [box(x, y, z + .9, .06, .06, 1.8, P["metal"]) for x in (-1.75, 1.75) for y in (-.45, .45)]
        out.append(box(0, -.45, z + .9, 3.6, .04, .04, P["metal"], rot=(0, 26, 0)))
    return out + [box(0, .55, 3.0, 3.8, .02, 5.8, "#6a9ad0")]


def b_road_sign(v):
    pole = [cyl(0, 0, 1.1, .07, .07, 2.2, P["metal"])]
    if v == "yield":
        return pole + [pyr(0, -.05, 2.2, .8, .04, .7, P["white"], rot=(180, 0, 0), main=True),
                       pyr(0, -.07, 2.25, .55, .02, .45, P["red"], rot=(180, 0, 0))]
    if v == "warning":
        return pole + [box(0, -.05, 2.3, .6, .04, .6, P["yellow"], rot=(0, 45, 0), main=True),
                       box(0, -.075, 2.3, .06, .01, .3, P["black"])]
    return pole + [cyl(0, -.05, 2.3, .8, .8, .05, P["red"], rot=(90, 0, 0), main=True),
                   box(0, -.08, 2.3, .55, .01, .14, P["white"])]


def b_manhole(v):
    return [cyl(0, 0, .02, .8, .8, .04, P["grey_d"], main=True)] + \
        [box(0, 0, .045, .7, .04, .01, P["dark"], rot=(0, 0, a)) for a in (0, 60, 120)]


def b_flagpole(v):
    c = _c(v, {"blue": P["blue"], "green": P["green"], "rainbow": P["purple"]}, P["red"])
    return [cyl(0, 0, .1, .6, .6, .2, P["grey"]), cyl(0, 0, 3.5, .1, .1, 7.0, P["metal"]),
            sph(0, 0, 7.05, .16, .16, .16, P["gold"]), box(.8, 0, 6.4, 1.5, .03, 1.0, c, main=True),
            box(.8, -.02, 6.4, 1.5, .01, .2, P["white"])]


def b_horse_statue(v):
    c = _c(v, {"gold": P["gold"], "stone": "#a8a49c"}, "#5a8a7a")
    out = [box(0, 0, .8, 2.4, 1.2, 1.6, "#a8a49c"), box(0, 0, 1.65, 2.6, 1.3, .1, "#8f8a80"),
           sph(0, 0, 2.75, 1.7, .62, .7, c, main=True), box(.95, 0, 3.25, .35, .3, .9, c, rot=(0, 30, 0)),
           box(1.25, 0, 3.6, .6, .26, .26, c, rot=(0, 20, 0)), pyr(1.0, 0, 3.85, .1, .1, .16, c),
           box(-.95, 0, 2.6, .5, .12, .12, c, rot=(0, 50, 0)), sph(-.1, 0, 3.3, .4, .4, .5, c),
           sph(-.1, 0, 3.72, .26, .26, .3, c)]
    return out + [box(x, y, 2.05, .14, .14, .8, c) for x in (-.6, .6) for y in (-.2, .2)]



def b_street_clock(v):
    return [cyl(0, 0, 1.6, .16, .16, 3.2, P["dark"], main=True), cyl(0, 0, 3.5, .7, .7, .25, P["dark"],
                                                                     rot=(90, 0, 0)),
            cyl(0, -.13, 3.5, .58, .58, .02, P["cream"], rot=(90, 0, 0)), box(0, -.15, 3.62, .03, .01, .22, P["black"]),
            box(.08, -.15, 3.5, .18, .01, .03, P["black"]), sph(0, 0, 3.9, .14, .14, .14, P["gold"])]


def b_pillar_box(v):
    return [cyl(0, 0, .75, .6, .6, 1.5, P["red"], main=True), sph(0, 0, 1.55, .66, .66, .3, P["red"]),
            box(0, -.31, 1.2, .3, .02, .06, P["black"]), box(0, -.31, .9, .2, .02, .14, P["gold"])]


def b_kiosk(v):
    c = _c(v, {"blue": "#3a6a9a", "red": P["red_d"]}, "#3a7a5a")
    return [box(0, 0, 1.3, 2.0, 1.6, 2.6, c, main=True), pyr(0, 0, 2.9, 2.4, 2.0, .6, P["dark"]),
            box(0, -.81, 1.5, 1.6, .02, .9, P["cream"]), box(0, -.95, 1.0, 1.8, .3, .06, P["wood"]),
            box(-.5, -.83, 1.6, .3, .02, .4, P["red"]), box(0, -.83, 1.6, .3, .02, .4, P["yellow"]),
            box(.5, -.83, 1.6, .3, .02, .4, P["sky"])]


def b_ticket_machine(v):
    return [box(0, 0, .8, .7, .5, 1.6, P["blue_d"], main=True), box(0, -.26, 1.25, .5, .02, .35, P["screen"],
                                                                     glow=True),
            box(0, -.26, .85, .4, .02, .3, P["grey"]), box(0, -.27, .5, .3, .03, .06, P["black"])]


def b_turnstile(v):
    return [box(-.5, 0, .5, .2, .8, 1.0, P["metal"], main=True), box(.5, 0, .5, .2, .8, 1.0, P["metal"]),
            box(0, 0, .85, .8, .05, .05, P["grey_d"]), box(0, 0, .85, .05, .8, .05, P["grey_d"], rot=(0, 30, 0)),
            sph(-.5, -.41, .9, .08, .02, .08, P["green"], glow=True)]


def b_gas_pump(v):
    c = _c(v, {"blue": P["blue"], "green": P["green"]}, P["red"])
    return [box(0, 0, .9, .8, .5, 1.8, c, main=True), box(0, -.26, 1.4, .6, .02, .4, P["dark"]),
            box(0, -.27, 1.4, .5, .01, .14, P["screen"], glow=True), box(.42, 0, 1.0, .1, .2, .4, P["black"]),
            cyl(.42, -.1, .6, .04, .04, .8, P["black"]), box(0, 0, 1.9, .9, .6, .2, P["white"])]


def b_ev_charger(v):
    return [box(0, 0, .7, .4, .3, 1.4, P["white"], main=True), box(0, -.16, 1.05, .3, .02, .3, "#3ff0ff", glow=True),
            box(0, -.16, .7, .1, .02, .1, P["green"], glow=True), cyl(.2, -.1, .5, .05, .05, .6, P["black"])]


def b_chain_fence(v):
    out = [box(0, 0, 1.0, 3.0, .02, 1.8, "#c0c8d0", main=True)]
    out += [cyl(x, 0, 1.0, .08, .08, 2.0, P["metal"]) for x in (-1.5, 0, 1.5)]
    return out + [box(0, 0, 1.92, 3.0, .05, .05, P["metal"])]


def b_brick_wall(v):
    c = _c(v, {"grey": P["grey"], "yellow": "#d8b878"}, "#b0503a")
    out = [box(0, 0, .6, 3.0, .3, 1.2, c, main=True), box(0, 0, 1.24, 3.1, .36, .08, P["grey"])]
    for r in range(4):
        out.append(box(0, -.152, .15 + r * .3, 3.0, .01, .02, P["cream"]))
        out += [box(-1.3 + k * .6 + (r % 2) * .3, -.152, .15 + r * .3 + .15, .02, .01, .3, P["cream"]) for k in range(5)]
    return out


def b_hot_dog_stand(v):
    return [box(0, 0, .55, 1.6, .8, .9, P["metal"], main=True), box(0, -.41, .55, 1.4, .02, .5, P["red"]),
            cyl(0, 0, 2.1, 2.2, 2.2, .1, P["red"]), cone(0, 0, 2.3, 2.2, 2.2, .4, P["yellow"]),
            cyl(0, 0, 1.6, .05, .05, 1.1, P["metal"])] + _wheels((-.6, .6), (-.4,), .2, .1) + \
        [cyl(-.3 + k * .3, 0, 1.05, .08, .08, .3, "#b0583a", rot=(0, 90, 0)) for k in range(3)]


def b_lemonade_stand(v):
    return [box(0, 0, .5, 1.4, .6, 1.0, P["wood"], main=True), box(0, -.31, .6, 1.2, .02, .4, P["yellow"]),
            box(-.65, 0, 1.3, .06, .06, 1.6, P["wood_d"]), box(.65, 0, 1.3, .06, .06, 1.6, P["wood_d"]),
            box(0, 0, 2.1, 1.6, .8, .06, P["pink"]), box(0, -.4, 2.0, 1.4, .02, .3, P["white"]),
            cyl(-.3, 0, 1.15, .2, .2, .3, "#f8f0a0"), cyl(.1, 0, 1.08, .1, .1, .16, P["glass"]),
            cyl(.3, 0, 1.08, .1, .1, .16, P["glass"])]


def b_lantern_stall(v):
    out = [box(0, 0, .5, 2.0, .9, 1.0, P["red_d"], main=True), box(0, 0, 1.02, 2.1, 1.0, .04, P["wood"])]
    out += [box(x, 0, 1.6, .08, .08, 1.2, P["wood_d"]) for x in (-.95, .95)]
    out += [box(0, 0, 2.25, 2.3, 1.2, .1, P["red"]), box(0, -.6, 2.15, 2.3, .05, .25, P["white"])]
    out += [sph(-.7 + k * .35, -.55, 1.85, .22, .22, .28, (P["red"], P["orange"])[k % 2], glow=True) for k in range(5)]
    return out + [cyl(-.4 + k * .4, 0, 1.1, .3, .3, .1, P["white"]) for k in range(3)]


def b_power_pole(v):
    return [cyl(0, 0, 4.0, .25, .25, 8.0, P["wood_d"], main=True), box(0, 0, 7.4, 2.4, .14, .14, P["wood_d"]),
            box(0, 0, 6.8, 1.6, .12, .12, P["wood_d"])] + \
        [cyl(x, 0, 7.55, .1, .1, .2, P["white"]) for x in (-1.0, -.4, .4, 1.0)] + \
        [cyl(.3, -.2, 5.8, .5, .5, .8, P["grey"])]


def b_wind_turbine(v):
    out = [cone(0, 0, 9.0, 1.4, 1.4, 18.0, P["white"], main=True), box(0, 0, 18.3, .9, 2.2, .9, P["white"]),
           sph(0, -1.2, 18.3, .6, .6, .6, P["white"])]
    return out + [box(0, -1.3, 18.3, .5, .1, 7.0, P["white"], rot=(0, a, 0)) for a in (0, 120, 240)]


def b_solar_panel(v):
    out = [box(0, 0, .5, .2, .2, 1.0, P["metal"]), box(0, 0, 1.1, 2.0, 1.2, .06, P["navy"], main=True,
                                                        rot=(-30, 0, 0))]
    return out + [box(-.5 + k * .5, -.03, 1.13, .02, 1.2, .07, P["metal"], rot=(-30, 0, 0)) for k in range(3)]


def b_train_tracks(v):
    out = [box(0, y, .08, 6.0, .08, .1, P["metal"], main=(y < 0)) for y in (-.72, .72)]
    return out + [box(-2.7 + k * .6, 0, .03, .25, 2.0, .06, P["wood_d"]) for k in range(10)] + \
        [box(0, 0, .01, 6.0, 2.4, .02, "#8a8478")]


def b_railway_crossing(v):
    out = [cyl(0, 0, 1.4, .12, .12, 2.8, P["white"], main=True), box(0, -.08, 2.6, 1.0, .04, .14, P["white"],
                                                                     rot=(0, 45, 0)),
           box(0, -.08, 2.6, 1.0, .04, .14, P["white"], rot=(0, -45, 0)), box(0, -.1, 2.0, .8, .1, .12, P["black"])]
    out += [sph(x, -.17, 2.0, .2, .1, .2, P["red"], glow=True) for x in (-.3, .3)]
    return out + [box(1.6, 0, 1.0, 3.0, .1, .14, P["red"]), box(1.6, -.06, 1.0, 3.0, .02, .14, P["white"])]


def b_shipping_container(v):
    c = _c(v, {"blue": "#3a6a9a", "green": "#4a8a5a", "orange": P["orange"]}, P["red_d"])
    out = [box(0, 0, 1.3, 6.0, 2.4, 2.6, c, main=True)]
    return out + [box(-2.8 + k * .4, -1.21, 1.3, .1, .02, 2.4, P["dark"]) for k in range(15)]


def b_mooring_bollard(v):
    return [cyl(0, 0, .25, .4, .4, .5, P["black"], main=True), cyl(0, 0, .55, .55, .55, .14, P["black"]),
            cyl(0, 0, .3, .44, .44, .1, P["tan_d"])]


def b_brick_pile(v):
    out = []
    for r in range(3):
        for k in range(3 - r):
            out.append(box(-.25 + k * .26 + r * .13, 0, .07 + r * .14, .24, .5, .13, "#b0503a", main=(r == 0)))
    return out + [box(0, 0, .02, .9, .7, .04, P["tan"])]


def b_portable_toilet(v):
    c = _c(v, {"green": "#3a8a4a"}, P["blue"])
    return [box(0, 0, 1.15, 1.1, 1.1, 2.3, c, main=True), cyl(0, 0, 2.35, 1.2, 1.2, .1, P["white"]),
            box(0, -.56, 1.1, .8, .02, 1.9, P["white"]), box(.3, -.58, 1.1, .1, .04, .2, P["red"])]


def b_hard_hat(v):
    c = _c(v, {"orange": P["orange"], "white": P["white"]}, P["yellow"])
    return [sph(0, 0, .1, .5, .55, .4, c, main=True), cyl(0, -.04, .02, .62, .7, .04, c),
            box(0, 0, .26, .06, .5, .04, c)]


def b_sandbags(v):
    out = []
    for r in range(3):
        for k in range(4 - r):
            out.append(sph(-.5 + k * .34 + r * .17, 0, .1 + r * .18, .36, .4, .2, P["tan"], main=(r == 0)))
    return out


def b_drinking_fountain(v):
    return [cyl(0, 0, .45, .3, .3, .9, P["grey"], main=True), cyl(0, 0, .95, .6, .6, .14, P["metal"]),
            cyl(0, 0, 1.02, .1, .1, .06, P["metal"]), sph(.05, 0, 1.12, .06, .06, .1, "#bfe6f5")]


MORE = {
    "police_car": _e("Police car", ["police car", "cop car", "patrol car", "police cruiser", "police"], 1.5,
                     lambda v: _car(P["white"], P["black"])(v) + [box(-.2, -.3, 1.48, .5, .25, .16, P["red"],
                                                                      glow=True),
                                                                  box(-.2, .3, 1.48, .5, .25, .16, P["blue"],
                                                                      glow=True),
                                                                  box(0, -.86, .6, 3.8, .02, .2, P["blue"])],
                     "Vehicles", "near", "floor", (), ("officer", "station", "dog", "badge", "uniform")),
    "ambulance": _e("Ambulance", ["ambulance", "paramedic van"], 2.6,
                    lambda v: _van(P["white"], 5.6, 2.2, 2.3, P["red"], (P["red"], P["blue"]))(v) +
                    [box(-1.0, -1.12, 2.0, .5, .02, .14, P["red"]), box(-1.0, -1.12, 2.0, .14, .02, .5, P["red"])],
                    "Vehicles", "near"),
    "fire_truck": _e("Fire truck", ["fire truck", "fire engine", "firetruck"], 3.2, b_fire_truck, "Vehicles", "near"),
    "school_bus": _e("School bus", ["school bus", "yellow bus"], 2.9, b_school_bus, "Vehicles", "near"),
    "food_truck": _e("Food truck", ["food truck", "taco truck", "street food truck", "ice cream truck"], 2.8, b_food_truck, "Vehicles", "near", "floor",
                     ("orange", "pink", "blue", "mint")),
    "forklift": _e("Forklift", ["forklift", "fork lift", "forklift truck"], 2.2, b_forklift, "Vehicles", "near"),
    "golf_cart": _e("Golf cart", ["golf cart", "golf buggy", "buggy cart"], 2.0, b_golf_cart, "Vehicles", "near"),
    "camper_van": _e("Camper van", ["camper van", "camper", "motorhome", "rv", "campervan", "caravan"], 3.0,
                     b_camper_van, "Vehicles", "near"),
    "excavator": _e("Excavator", ["excavator", "digger", "backhoe"], 3.2, b_excavator, "Construction", "near"),
    "bulldozer": _e("Bulldozer", ["bulldozer", "dozer"], 3.2, b_bulldozer, "Construction", "near"),
    "cement_mixer": _e("Cement mixer truck", ["cement mixer", "concrete mixer", "cement truck", "mixer truck"], 3.4,
                       b_cement_mixer, "Construction", "near"),
    "tower_crane": _e("Tower crane", ["crane", "tower crane", "construction crane"], 18.0, b_tower_crane,
                      "Construction", "far", "floor", (), ("bird", "paper", "origami", "claw")),
    "sailboat": _e("Sailboat", ["sailboat", "sailing boat", "yacht", "sail boat"], 5.6, b_sailboat, "Vehicles",
                   "near", "floor", ("white", "blue", "red"), ("toy", "paper")),
    "speedboat": _e("Speedboat", ["speedboat", "motorboat", "speed boat", "motor boat", "jet boat"], 1.3, b_speedboat,
                    "Vehicles", "near", "floor", ("red", "blue", "white")),
    "fishing_boat": _e("Fishing boat", ["fishing boat", "trawler", "tugboat", "tug boat"], 4.0,
                       b_fishing_boat, "Vehicles", "near", "floor", (),
                       ("row", "toy", "paper", "pirate", "sail", "speed", "banana", "gravy", "life")),
    "helicopter": _e("Helicopter", ["helicopter", "chopper", "heli"], 2.6, b_helicopter, "Vehicles", "near", "floor",
                     ("blue", "red", "white", "yellow")),
    "small_plane": _e("Small plane", ["small plane", "propeller plane", "biplane", "airplane", "aeroplane", "plane",
                                      "jet", "aircraft"], 2.2, b_small_plane, "Vehicles", "near", "floor",
                      ("white", "yellow", "blue"),
                      ("paper", "toy", "seat", "window", "cabin", "food", "ticket", "mode", "inside", "wing")),
    "hot_air_balloon": _e("Hot air balloon", ["hot air balloon", "hot-air balloon"], 13.0, b_hot_air_balloon,
                          "Vehicles", "far", "floor", ("red", "rainbow", "blue")),
    "steam_train": _e("Steam train", ["steam train", "steam engine", "locomotive", "train", "choo choo"], 4.0,
                      b_steam_train, "Vehicles", "near", "floor", (),
                      ("toy", "model", "set", "station", "seat", "window", "track", "tracks", "of thought",
                       "carriage", "ticket")),
    "tram": _e("Tram", ["tram", "streetcar", "trolley car", "cable car"], 3.8, b_tram, "Vehicles", "near", "floor",
               ("yellow", "red", "green")),
    "picnic_table": _e("Picnic table", ["picnic table", "picnic bench", "park table"], .8, b_picnic_table, "Outdoors",
                       "near", "floor", ("wood", "green", "red")),
    "bollards": _e("Bollards", ["bollards", "bollard", "posts"], .9, b_bollards, "Street", "near"),
    "road_barrier": _e("Road barrier", ["road barrier", "roadblock", "barricade", "road closed", "detour",
                                        "roadworks"], 1.1, b_road_barrier, "Construction", "near"),
    "traffic_barrel": _e("Traffic barrel", ["traffic barrel", "construction barrel", "road drum"], 1.0,
                         b_traffic_barrel, "Construction", "scatter"),
    "scaffolding": _e("Scaffolding", ["scaffolding", "scaffold", "building site"], 5.5, b_scaffolding, "Construction",
                      "near"),
    "road_sign": _e("Road sign", ["stop sign", "road sign", "yield sign", "warning sign", "give way sign"], 2.6,
                    b_road_sign, "Street", "near", "floor", ("stop", "yield", "warning")),
    "manhole": _e("Manhole", ["manhole", "manhole cover", "sewer", "drain cover"], .04, b_manhole, "Street",
                  "scatter"),
    "flagpole": _e("Flagpole", ["flagpole", "flag pole", "flag on a pole"], 7.1, b_flagpole, "Street", "near",
                   "floor", ("red", "blue", "green", "rainbow")),
    "horse_statue": _e("Horse statue", ["horse statue", "statue of a horse", "equestrian statue", "town statue"], 4.0, b_horse_statue, "Street", "near", "floor",
                       ("bronze", "gold", "stone")),
    "street_clock": _e("Street clock", ["street clock", "post clock", "station clock", "town clock"], 4.0,
                       b_street_clock, "Street", "near"),
    "pillar_box": _e("Post box", ["pillar box", "red post box"], 1.7,
                     b_pillar_box, "Street", "near"),
    "kiosk": _e("Kiosk", ["kiosk", "news kiosk", "newsstand", "magazine stand"], 3.2, b_kiosk, "Street",
                "near", "floor", ("green", "blue", "red"), ("phone", "ticket", "photo", "dj", "toll", "voting")),
    "ticket_machine": _e("Ticket machine", ["ticket machine", "ticket kiosk", "parking machine"], 1.6, b_ticket_machine,
                         "Street", "near"),
    "turnstile": _e("Turnstile", ["turnstile", "ticket barrier", "ticket gate", "subway gate"], 1.0, b_turnstile,
                    "Street", "near"),
    "gas_pump": _e("Gas pump", ["gas pump", "petrol pump", "fuel pump", "gas station", "petrol station"], 2.0,
                   b_gas_pump, "Street", "near", "floor", ("red", "blue", "green")),
    "ev_charger": _e("EV charger", ["ev charger", "car charger", "charging station", "electric car charger"], 1.4,
                     b_ev_charger, "Street", "near"),
    "chain_fence": _e("Chain-link fence", ["chain link fence", "wire fence", "metal fence", "mesh fence"], 2.0,
                      b_chain_fence, "Street", "near"),
    "brick_wall": _e("Brick wall", ["brick wall", "low wall", "garden wall", "wall of bricks"], 1.3, b_brick_wall,
                     "Street", "near", "floor", ("red", "grey", "yellow")),
    "shop_front": _e("Shop front", ["shop front", "storefront", "shop", "store", "corner shop", "small shop"], 4.5,
                     lambda v: _building(_c(v, {"blue": "#8ab0d8", "green": "#a8d0a0"}, "#f0c8a8"), P["red_d"], 5.0,
                                         3.0, 4.0, 1, P["sky"], P["wood_d"], flat=True)(v) +
                     [box(0, -1.6, 3.0, 5.0, .6, .12, P["red"], rot=(15, 0, 0)), box(0, -1.52, 3.5, 3.0, .02, .5,
                                                                                    P["white"])],
                     "Buildings", "far", "floor", ("peach", "blue", "green"),
                     ("toy", "pet", "flower", "coffee", "candy", "barber", "gift", "book", "shopping", "front door")),
    "house_small": _e("House", ["house", "small house", "home", "suburban house", "family house"], 7.0,
                      _building(P["cream"], P["red_d"], 6.0, 5.0, 4.6, 2), "Buildings", "far", "floor", (),
                      ("dog", "doll", "tree", "gingerbread", "haunted", "light", "bird", "green", "glass", "white",
                       "full", "court", "my", "at")),
    "cottage": _e("Cottage", ["cottage", "country cottage", "farmhouse", "cabin", "little cottage"], 6.0,
                  _building("#f0e8d0", "#8a5a3a", 5.0, 4.0, 3.0, 1, P["sky"], P["green_d"]), "Buildings", "far", "floor",
                  (), ("log", "airplane", "plane", "ski")),
    "apartment_block": _e("Apartment building", ["apartment building", "apartment block", "block of flats",
                                                 "apartments", "building"], 14.0,
                          _building("#d8c0a8", P["grey_d"], 8.0, 6.0, 14.0, 5, P["sky"], P["dark"], flat=True),
                          "Buildings", "far", "floor", (),
                          ("hallway", "door", "corridor", "lego", "muscle", "team", "toy")),
    "skyscraper": _e("Skyscraper", ["skyscraper", "tower block", "office tower", "high rise", "tall building"], 40.0,
                     _building("#8ab0c8", P["grey_d"], 10.0, 10.0, 40.0, 12, "#cfe8f8", P["dark"], flat=True),
                     "Buildings", "far"),
    "church": _e("Church", ["church", "chapel", "little church", "village church"], 12.0,
                 lambda v: _building(P["white"], P["grey_d"], 5.0, 8.0, 5.0, 1, "#8ab0e0")(v) +
                 [box(0, -3.2, 6.5, 2.0, 2.0, 7.0, P["white"]), pyr(0, -3.2, 11.0, 2.2, 2.2, 2.5, P["grey_d"]),
                  box(0, -3.2, 12.6, .1, .1, .9, P["gold"]), box(0, -3.2, 12.8, .5, .1, .1, P["gold"])],
                 "Buildings", "far"),
    "clock_tower": _e("Clock tower", ["clock tower", "big ben", "bell tower", "tower clock"], 16.0,
                      lambda v: [box(0, 0, 6.0, 3.0, 3.0, 12.0, "#c8b090", main=True),
                                 box(0, 0, 12.5, 3.4, 3.4, 1.0, "#a89070"),
                                 cyl(0, -1.72, 10.5, 2.2, 2.2, .1, P["cream"], rot=(90, 0, 0)),
                                 box(0, -1.78, 10.8, .1, .02, .8, P["black"]), box(.3, -1.78, 10.5, .7, .02, .1,
                                                                                   P["black"]),
                                 pyr(0, 0, 14.5, 3.4, 3.4, 3.0, P["green_d"])] +
                      [box(0, -1.52, 2.0 + k * 2.5, .8, .02, 1.2, P["sky"]) for k in range(3)],
                      "Buildings", "far"),
    "hot_dog_stand": _e("Hot dog stand", ["hot dog stand", "hot dog cart", "sausage stand", "street food cart"], 2.5,
                        b_hot_dog_stand, "Street", "near"),
    "lemonade_stand": _e("Lemonade stand", ["lemonade stand", "drinks stand", "juice stand"], 2.2,
                         b_lemonade_stand, "Street", "near"),
    "lantern_stall": _e("Night market stall", ["night market", "night market stall", "noodle stall", "lantern stall", "food stall"], 2.4, b_lantern_stall,
                        "Street", "near"),
    "power_pole": _e("Telephone pole", ["telephone pole", "power pole", "electricity pole", "utility pole",
                                        "power lines"], 8.0, b_power_pole, "Street", "far"),
    "wind_turbine": _e("Wind turbine", ["wind turbine", "wind farm", "windmill turbine"], 22.0, b_wind_turbine,
                       "Street", "far"),
    "solar_panel": _e("Solar panel", ["solar panel", "solar panels", "solar power"], 1.4, b_solar_panel, "Street",
                      "near"),
    "train_tracks": _e("Train tracks", ["train tracks", "railway tracks", "rail tracks", "railroad", "railway",
                                        "tracks"], .15, b_train_tracks, "Street", "scatter", "floor", (),
                       ("tire", "foot", "paw", "animal", "music", "race")),
    "railway_crossing": _e("Level crossing", ["level crossing", "railway crossing", "railroad crossing",
                                              "crossing gate"], 3.0, b_railway_crossing, "Street", "near"),
    "shipping_container": _e("Shipping container", ["shipping container", "cargo container", "container",
                                                    "freight container"], 2.6, b_shipping_container, "Harbour", "near",
                             "floor", ("red", "blue", "green", "orange"), ("food", "plastic", "tupperware")),
    "mooring_bollard": _e("Mooring bollard", ["mooring bollard", "mooring post", "harbour bollard", "dock post"], .6,
                          b_mooring_bollard, "Harbour", "scatter"),
    "brick_pile": _e("Pile of bricks", ["bricks", "pile of bricks", "stack of bricks", "brick"], .45, b_brick_pile,
                     "Construction", "scatter", "floor", (), ("lego", "toy", "gold", "wall")),
    "portable_toilet": _e("Portable toilet", ["portable toilet", "porta potty", "portaloo", "outhouse", "port a potty"],
                          2.4, b_portable_toilet, "Construction", "near", "floor", ("blue", "green")),
    "hard_hat": _e("Hard hat", ["hard hat", "hardhat", "safety helmet", "construction helmet"], .2, b_hard_hat,
                   "Construction", "scatter", "floor", ("yellow", "orange", "white")),
    "sandbags": _e("Sandbags", ["sandbags", "sandbag", "sand bags", "flood barrier"], .55, b_sandbags, "Construction",
                   "scatter"),
    "drinking_fountain": _e("Drinking fountain", ["drinking fountain", "bubbler"], 1.15,
                            b_drinking_fountain, "Street", "near", "floor", (), ("chocolate", "of youth")),
}

import stock_props as _stock  # noqa: E402
_stock.add_more(MORE, __name__)
