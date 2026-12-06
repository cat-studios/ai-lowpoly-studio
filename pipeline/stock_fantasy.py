"""Stock props, part 5: sci-fi, space, underwater, pirate, castle, spooky, candy land, lab, party (2026-12-05).
Rules: stock_props.py's docstring. Loaded by stock_props._merge_more - import stock_props, not this.
"""
import math

from stock_props import P, _e, box, cone, cyl, pyr, rock, sph  # noqa: F401


def _c(v, opts, default):
    return opts.get(v, default)


def _ring(n, r, f):
    return [f(r * math.cos(2 * math.pi * k / n), r * math.sin(2 * math.pi * k / n), k) for k in range(n)]


NEON = "#3ff0ff"
NEON2 = "#ff4fd8"
HULL = "#c8d0dc"
HULL_D = "#5a6474"


# --------------------------------------------------------------------------- sci-fi
def b_control_console(v):
    c = _c(v, {"white": HULL, "dark": HULL_D}, "#7a8494")
    out = [box(0, 0, .45, 1.6, .7, .9, c, main=True), box(0, -.15, .98, 1.6, .7, .1, HULL_D, rot=(-25, 0, 0)),
           box(0, .3, 1.35, 1.4, .1, .6, HULL_D), box(0, .24, 1.35, 1.3, .01, .5, P["screen"], glow=True),
           box(-.3, .23, 1.4, .4, .006, .14, "#bdf0ff", glow=True)]
    cols = [P["red"], P["green"], P["yellow"], NEON, NEON2]
    out += [box(-.6 + k * .2, -.2, 1.0, .1, .1, .04, cols[k % 5], glow=True, rot=(-25, 0, 0)) for k in range(7)]
    return out


def b_big_screen(v):
    out = [box(0, 0, 0, 3.0, .1, 1.7, HULL_D, main=True), box(0, -.052, 0, 2.8, .01, 1.5, "#0a1a3a", glow=True)]
    out += [cyl(.4, -.06, .05, .7, .7, .004, NEON, rot=(90, 0, 0), glow=True),
            cyl(.4, -.062, .05, .6, .6, .004, "#0a1a3a", rot=(90, 0, 0)),
            sph(.55, -.065, .2, .1, .01, .1, P["red"], glow=True), box(-.8, -.06, .4, .9, .004, .08, NEON, glow=True),
            box(-.8, -.06, .2, .7, .004, .06, NEON2, glow=True), box(-.8, -.06, 0, .8, .004, .06, NEON, glow=True)]
    return out


def b_captain_chair(v):
    c = _c(v, {"red": P["red"], "blue": P["blue"]}, P["dark"])
    return [cyl(0, 0, .2, .4, .4, .4, HULL_D), box(0, 0, .48, .7, .65, .16, c, main=True),
            box(0, .3, 1.0, .7, .14, .95, c, main=True), box(-.38, -.05, .7, .14, .6, .1, HULL),
            box(.38, -.05, .7, .14, .6, .1, HULL), box(.38, -.3, .78, .1, .1, .04, NEON, glow=True),
            box(-.38, -.3, .78, .1, .1, .04, P["red"], glow=True)]


def b_hologram_table(v):
    return [cyl(0, 0, .45, 1.2, 1.2, .9, HULL_D, main=True), cyl(0, 0, .92, 1.3, 1.3, .06, HULL),
            cyl(0, 0, .96, 1.0, 1.0, .02, NEON, glow=True), sph(0, 0, 1.45, .6, .6, .6, "#9ff8ff", glow=True),
            cyl(0, 0, 1.45, .9, .9, .02, NEON, glow=True, rot=(20, 0, 0))]


def b_cryo_pod(v):
    return [box(0, 0, .1, .9, .9, .2, HULL_D), cyl(0, 0, 1.15, .8, .7, 1.9, HULL, main=True),
            cyl(0, -.05, 1.15, .62, .62, 1.6, "#9fe8ff", glow=True), sph(0, 0, 2.15, .8, .7, .3, HULL),
            box(0, -.36, .35, .3, .02, .12, NEON, glow=True), box(0, -.36, 2.0, .5, .02, .06, NEON2, glow=True)]


def b_robot_arm(v):
    c = _c(v, {"yellow": P["yellow"], "white": HULL}, P["orange"])
    return [cyl(0, 0, .1, .6, .6, .2, HULL_D), cyl(0, 0, .35, .3, .3, .3, c, main=True),
            box(.15, 0, .85, .2, .2, 1.0, c, main=True, rot=(0, 20, 0)), sph(.32, 0, 1.33, .24, .24, .24, HULL_D),
            box(.62, 0, 1.25, .7, .16, .16, c, main=True, rot=(0, 15, 0)), box(.98, 0, 1.12, .1, .2, .2, HULL_D),
            box(1.05, -.06, 1.02, .16, .04, .04, P["metal"]), box(1.05, .06, 1.02, .16, .04, .04, P["metal"])]


def b_scifi_door(v):
    return [box(0, 0, 1.2, 2.2, .2, 2.4, HULL_D), box(-.48, -.11, 1.1, .9, .02, 2.1, HULL, main=True),
            box(.48, -.11, 1.1, .9, .02, 2.1, HULL, main=True), box(0, -.12, 1.1, .04, .02, 2.1, NEON, glow=True),
            box(0, -.12, 2.3, 1.8, .02, .08, NEON, glow=True), box(1.0, -.12, 1.2, .14, .02, .2, P["green"], glow=True)]


def b_scifi_crate(v):
    c = _c(v, {"orange": P["orange"], "white": HULL}, "#7a8a9a")
    return [box(0, 0, .35, .9, .7, .7, c, main=True), box(0, -.352, .35, .7, .01, .5, HULL_D),
            box(0, -.36, .35, .5, .01, .06, NEON, glow=True), box(0, 0, .71, .92, .72, .04, HULL_D)] + \
        [box(sx * .44, sy * .34, .35, .06, .06, .72, HULL_D) for sx in (-1, 1) for sy in (-1, 1)]


def b_energy_core(v):
    c = _c(v, {"pink": NEON2, "green": "#7aff8a"}, NEON)
    return [cyl(0, 0, .2, 1.0, 1.0, .4, HULL_D), cyl(0, 0, 1.2, .5, .5, 1.6, c, glow=True, main=True),
            cyl(0, 0, 2.15, 1.0, 1.0, .3, HULL_D)] + \
        [cyl(0, 0, .6 + k * .4, .62, .62, .06, HULL) for k in range(4)]


def b_space_suit(v):
    c = _c(v, {"orange": P["orange"]}, P["white"])
    return [box(0, 0, .5, .3, .3, 1.0, HULL_D), box(0, 0, 1.25, .55, .35, .6, c, main=True),
            sph(0, 0, 1.75, .42, .42, .42, c, main=True), sph(0, -.08, 1.75, .3, .3, .26, "#ffd37a", glow=True),
            box(-.35, 0, 1.2, .16, .2, .55, c, main=True), box(.35, 0, 1.2, .16, .2, .55, c, main=True),
            box(0, .26, 1.25, .45, .2, .55, HULL), box(0, -.18, 1.3, .2, .02, .14, NEON, glow=True),
            box(-.14, 0, .7, .2, .24, .5, c, main=True), box(.14, 0, .7, .2, .24, .5, c, main=True)]


def b_satellite_dish(v):
    return [box(0, 0, .2, .6, .6, .4, HULL_D), cyl(0, 0, .8, .12, .12, 1.0, HULL),
            sph(0, -.1, 1.5, 1.6, .4, 1.6, P["white"], rot=(-30, 0, 0), main=True),
            cyl(0, -.45, 1.75, .04, .04, .7, P["metal"], rot=(-30, 0, 0)), sph(0, -.65, 2.05, .1, .1, .1, P["red"],
                                                                               glow=True)]


def b_rover(v):
    c = _c(v, {"orange": P["orange"]}, P["white"])
    return [box(0, 0, .6, 1.2, 1.6, .4, c, main=True), box(0, .4, 1.0, .4, .4, .3, HULL_D),
            cyl(0, -.5, 1.2, .06, .06, .8, P["metal"]), box(0, -.5, 1.62, .3, .2, .14, HULL_D),
            cyl(0, -.61, 1.62, .1, .1, .02, NEON, rot=(90, 0, 0), glow=True),
            box(0, .3, .82, 1.0, .9, .04, "#2a3a7a"), box(0, .3, .85, .96, .86, .01, "#4a6ab0")] + \
        [cyl(sx * .7, y, .25, .5, .5, .24, P["dark"], rot=(0, 90, 0)) for sx in (-1, 1) for y in (-.6, 0, .6)]


def b_lunar_lander(v):
    out = [box(0, 0, 1.3, 1.4, 1.4, .8, P["gold"], main=True), cyl(0, 0, 2.05, 1.2, 1.2, .7, HULL),
           cyl(0, -.55, 2.1, .3, .3, .02, "#1a2a4a", rot=(90, 0, 0)), cone(0, 0, .75, .7, .7, .4, HULL_D)]
    out += [box(sx * .85, sy * .85, .6, .08, .08, 1.3, HULL, rot=(sy * 25, -sx * 25, 0)) for sx in (-1, 1)
            for sy in (-1, 1)]
    out += [cyl(sx * 1.1, sy * 1.1, .03, .35, .35, .06, HULL) for sx in (-1, 1) for sy in (-1, 1)]
    return out


def b_moon_rocks(v):
    return [rock(0, 0, .3, 1.0, .9, .6, "#a8a8b0", main=True), rock(.6, .2, .18, .5, .5, .36, "#8a8a94"),
            rock(-.55, -.1, .12, .4, .36, .24, "#b8b8c0")]


def b_crater(v):
    return [cyl(0, 0, .02, 3.0, 3.0, .04, "#8a8a94", main=True)] + \
        _ring(10, 1.5, lambda x, y, k: rock(x, y, .12, .7, .5, .28, "#b0b0b8"))


def b_alien_plant(v):
    c = _c(v, {"pink": NEON2, "green": "#7aff8a"}, "#b06aff")
    out = [cyl(0, 0, .5, .1, .1, 1.0, "#3a8a7a"), sph(0, 0, 1.1, .5, .5, .4, c, glow=True, main=True)]
    out += _ring(5, .3, lambda x, y, k: cone(x, y, .3, .2, .2, .6, "#3aa08a", rot=(-y * 60, x * 60, 0)))
    out += [sph(.25 * math.cos(a), .25 * math.sin(a), 1.25, .1, .1, .1, NEON, glow=True) for a in (0, 2.1, 4.2)]
    return out


def b_ufo(v):
    c = _c(v, {"green": "#9ad88a"}, HULL)
    out = [sph(0, 0, .5, 3.0, 3.0, .6, c, main=True), sph(0, 0, .85, 1.4, 1.4, .9, "#9ff8ff", glow=True),
           cyl(0, 0, .25, 1.0, 1.0, .2, HULL_D)]
    out += _ring(8, 1.25, lambda x, y, k: sph(x, y, .5, .2, .2, .12, [P["yellow"], NEON2, NEON][k % 3], glow=True))
    return out


def b_astronaut_helmet(v):
    return [sph(0, 0, .2, .4, .4, .4, P["white"], main=True), sph(0, -.08, .21, .28, .26, .26, "#ffd37a", glow=True),
            cyl(0, 0, .02, .34, .34, .06, HULL_D)]


def b_teleporter(v):
    c = _c(v, {"pink": NEON2}, NEON)
    return [cyl(0, 0, .1, 1.6, 1.6, .2, HULL_D, main=True), cyl(0, 0, .21, 1.3, 1.3, .02, c, glow=True),
            cyl(0, 0, 2.5, 1.6, 1.6, .2, HULL_D), cyl(0, 0, 2.39, 1.3, 1.3, .02, c, glow=True),
            cyl(0, 0, 1.3, 1.1, 1.1, 2.0, "#cff8ff")] + \
        [cyl(.75 * math.cos(a), .75 * math.sin(a), 1.3, .1, .1, 2.2, HULL) for a in (.8, 2.4, 3.9, 5.5)]


# --------------------------------------------------------------------------- underwater / submarine
def b_periscope(v):
    return [cyl(0, 0, 1.0, .16, .16, 2.0, P["grey_d"], main=True), box(0, -.12, 1.95, .2, .4, .22, P["grey_d"]),
            box(0, -.32, 1.95, .16, .02, .14, "#9fd8ee"), box(-.2, -.05, 1.5, .4, .06, .06, P["yellow"]),
            box(.2, -.05, 1.5, .4, .06, .06, P["yellow"])]


def b_wall_pipes(v):
    out = [cyl(0, 0, z, .14, .14, 2.4, "#8a7a5a" if k % 2 else P["metal"], rot=(0, 90, 0), main=True)
           for k, z in enumerate((.3, .8, 1.5))]
    out += [cyl(x, 0, .9, .14, .14, 1.4, P["metal"]) for x in (-.8, .5)]
    out += [cyl(-.8, -.1, 1.2, .3, .3, .04, P["red"], rot=(90, 0, 0)), cyl(.5, -.1, .6, .24, .24, .04, P["red"],
                                                                          rot=(90, 0, 0)),
            cyl(.1, -.08, 1.15, .3, .3, .08, P["white"], rot=(90, 0, 0)),
            box(.12, -.13, 1.18, .02, .01, .1, P["red"])]
    return out


def b_sonar_screen(v):
    out = [box(0, 0, .55, .8, .6, 1.1, P["grey_d"], main=True), box(0, -.15, 1.2, .8, .6, .4, P["grey_d"],
                                                                       rot=(-30, 0, 0)),
           cyl(0, -.33, 1.2, .5, .5, .02, "#0a3a1a", rot=(60, 0, 0)), cyl(0, -.34, 1.2, .3, .3, .02, "#1a6a3a",
                                                                           rot=(60, 0, 0), glow=True),
           box(.08, -.35, 1.24, .22, .004, .02, "#7aff8a", rot=(60, 0, 30), glow=True)]
    return out


def b_porthole(v):
    return [cyl(0, 0, 0, 1.0, 1.0, .1, P["gold"], rot=(90, 0, 0), main=True),
            cyl(0, -.05, 0, .76, .76, .02, "#3a8ac0", rot=(90, 0, 0), glow=True)] + \
        _ring(8, .44, lambda x, z, k: sph(x, -.06, z, .07, .04, .07, P["gold_d"])) + \
        [sph(.15, -.07, .1, .12, .01, .06, P["orange"], glow=True)]


def b_coral(v):
    c = _c(v, {"purple": P["purple"], "orange": P["orange"], "yellow": P["yellow"]}, P["pink"])
    out = [rock(0, 0, .1, .6, .5, .2, "#c8a888")]
    for k, (x, a) in enumerate(((-.15, -25), (0, 0), (.16, 25), (-.05, 45), (.08, -45))):
        h = .5 + .15 * (k % 3)
        out += [cyl(x + .5 * h * math.sin(math.radians(a)) / 2, 0, .15 + h / 2, .08, .08, h, c, rot=(0, a, 0),
                    main=True), sph(x + h * math.sin(math.radians(a)) / 2, 0, .15 + h * math.cos(math.radians(a)),
                                    .14, .14, .14, c, main=True)]
    return out


def b_seaweed(v):
    out = []
    for k in range(3):
        x = -.15 + k * .15
        out += [box(x + .05 * math.sin(j), 0, .2 + j * .35, .1, .03, .4, P["green"] if k % 2 else P["green_d"],
                    rot=(0, 15 * math.sin(j * 1.3 + k), 0), main=True) for j in range(4)]
    return out


def b_anemone(v):
    c = _c(v, {"purple": P["purple"], "orange": P["orange"]}, P["pink"])
    return [cyl(0, 0, .1, .3, .3, .2, c, main=True)] + _ring(9, .1, lambda x, y, k: cyl(x, y, .3, .04, .04, .3, c,
                                                                                         rot=(-y * 200, x * 200, 0)))


def b_anchor(v):
    return [cyl(0, 0, .8, .1, .1, 1.4, P["grey_d"], main=True), cyl(0, 0, 1.6, .3, .3, .06, P["grey_d"],
                                                                     rot=(90, 0, 0)),
            box(0, 0, 1.3, .6, .08, .08, P["grey_d"]), box(-.32, 0, .25, .5, .1, .1, P["grey_d"], rot=(0, -40, 0)),
            box(.32, 0, .25, .5, .1, .1, P["grey_d"], rot=(0, 40, 0)), pyr(-.55, 0, .45, .14, .1, .18,
                                                                           P["grey_d"]),
            pyr(.55, 0, .45, .14, .1, .18, P["grey_d"])]


def b_diving_helmet(v):
    return [sph(0, 0, .3, .55, .55, .55, P["gold"], main=True), cyl(0, -.27, .3, .26, .26, .04, "#9fd8ee",
                                                                     rot=(90, 0, 0)),
            cyl(0, -.28, .3, .3, .3, .02, P["gold_d"], rot=(90, 0, 0)), cyl(0, 0, .05, .6, .6, .1, P["gold_d"]),
            cyl(-.26, 0, .32, .14, .14, .04, "#9fd8ee", rot=(0, 90, 0))]


def b_shipwreck(v):
    w = "#7a5a3a"
    return [box(0, 0, .5, 2.0, 4.0, 1.0, w, main=True, rot=(0, 15, 8)), box(0, -1.8, .7, 1.4, .8, 1.2, w,
                                                                             rot=(0, 15, 8)),
            cyl(0, .4, 1.6, .16, .16, 2.4, w, rot=(10, 20, 0)), box(.6, -.6, .9, .6, .04, .5, P["dark"],
                                                                    rot=(0, 15, 8)),
            sph(-.6, 1.2, .2, .5, .5, .3, P["green_d"])]


def b_clam(v):
    return [sph(0, 0, .1, .6, .5, .2, P["lilac"], main=True), sph(0, .1, .3, .6, .5, .2, P["lilac"], rot=(-50, 0, 0),
                                                                   main=True),
            sph(0, 0, .2, .14, .14, .14, P["white"], glow=True)]


def b_jellyfish(v):
    c = _c(v, {"blue": "#9fd8ff", "purple": P["lilac"]}, P["pink_l"])
    out = [sph(0, 0, 1.1, .6, .6, .44, c, glow=True, main=True)]
    out += _ring(6, .18, lambda x, y, k: cyl(x, y, .7, .03, .03, .7 + .1 * (k % 2), c, glow=True))
    return out


# --------------------------------------------------------------------------- pirate
def b_ship_wheel(v):
    out = [box(0, .15, .5, .2, .2, 1.0, P["wood_d"]), cyl(0, 0, 1.15, .1, .1, .3, P["wood_d"], rot=(90, 0, 0))]
    out += [cyl(0, -.1, 1.15, .9, .9, .06, P["wood"], rot=(90, 0, 0), main=True),
            cyl(0, -.11, 1.15, .7, .7, .07, "#3a2a20", rot=(90, 0, 0)), cyl(0, -.12, 1.15, .16, .16, .08,
                                                                            P["wood_d"], rot=(90, 0, 0))]
    out += [box(.42 * math.cos(math.radians(a)), -.1, 1.15 + .42 * math.sin(math.radians(a)), 1.1, .05, .05,
                P["wood"], rot=(0, -a, 0)) for a in (0, 45, 90, 135)]
    return out


def b_cannon(v):
    return [box(0, 0, .25, .7, 1.0, .3, P["wood_d"], main=True), cyl(-.38, -.3, .2, .4, .4, .08, P["wood"],
                                                                       rot=(0, 90, 0)),
            cyl(.38, -.3, .2, .4, .4, .08, P["wood"], rot=(0, 90, 0)), cyl(-.38, .35, .2, .4, .4, .08, P["wood"],
                                                                          rot=(0, 90, 0)),
            cyl(.38, .35, .2, .4, .4, .08, P["wood"], rot=(0, 90, 0)),
            cyl(0, -.2, .6, .4, .4, 1.4, P["dark"], rot=(80, 0, 0)), cyl(0, -.88, .72, .46, .46, .1, P["dark"],
                                                                         rot=(80, 0, 0)),
            sph(0, .5, .52, .3, .3, .3, P["dark"])] + [sph(.6 + .2 * k, -.2, .12, .22, .22, .22, P["black"])
                                                        for k in range(2)]


def b_ship_mast(v):
    c = _c(v, {"black": P["dark"], "red": P["red_d"]}, P["cream"])
    return [cyl(0, 0, 3.0, .2, .2, 6.0, P["wood_d"]), box(0, 0, 4.8, 2.6, .1, .1, P["wood_d"]),
            box(0, 0, 2.9, 3.0, .1, .1, P["wood_d"]), box(0, -.15, 3.9, 2.6, .1, 1.8, c, main=True,
                                                          rot=(-8, 0, 0)),
            box(0, -.1, 5.6, 1.4, .1, .9, c, main=True), cyl(0, 0, 6.0, .6, .6, .5, P["wood"])]


def b_rope_coil(v):
    return [cyl(0, 0, .04, .7, .7, .08, P["tan"], main=True), cyl(0, 0, .12, .6, .6, .08, P["tan_d"]),
            cyl(0, 0, .2, .5, .5, .08, P["tan"]), cyl(0, 0, .2, .2, .2, .1, P["wood_d"])]


def b_treasure_map(v):
    return [box(0, 0, .005, .6, .44, .01, P["paper"], main=True, rot=(0, 0, 6)),
            cyl(-.31, 0, .025, .05, .05, .46, P["tan_d"], rot=(90, 0, 6)),
            box(-.08, 0, .011, .2, .12, .004, "#8fd18a", rot=(0, 0, 20)),
            box(.12, .08, .012, .06, .01, .002, P["red"], rot=(0, 0, 45)),
            box(.12, .08, .012, .06, .01, .002, P["red"], rot=(0, 0, -45)),
            box(.02, .03, .011, .2, .008, .002, P["brown"], rot=(0, 0, 30))]


def b_pirate_flag(v):
    return [cyl(0, 0, 1.25, .06, .06, 2.5, P["wood_d"]), box(.5, 0, 2.15, .9, .03, .6, P["black"], main=True),
            sph(.5, -.02, 2.2, .2, .01, .2, P["white"]), box(.5, -.02, 2.0, .34, .01, .06, P["white"], rot=(0, 35, 0)),
            box(.5, -.02, 2.0, .34, .01, .06, P["white"], rot=(0, -35, 0))]


def b_ship_railing(v):
    out = [box(0, 0, .9, 2.4, .1, .1, P["wood_d"], main=True), box(0, 0, .05, 2.4, .1, .1, P["wood_d"])]
    out += [cyl(-1.1 + k * .275, 0, .45, .07, .07, .8, P["wood"]) for k in range(9)]
    return out


def b_crows_nest(v):
    return [cyl(0, 0, 2.0, .2, .2, 4.0, P["wood_d"]), cyl(0, 0, 3.6, 1.1, 1.1, .7, P["wood"], main=True),
            cyl(0, 0, 3.95, 1.16, 1.16, .06, P["wood_d"]), box(.15, 0, 4.4, .4, .03, .3, P["black"])]


# --------------------------------------------------------------------------- castle / medieval
def b_throne(v):
    c = _c(v, {"blue": P["blue"], "purple": P["purple"], "green": P["green_d"]}, P["red"])
    g = P["gold"]
    return [box(0, 0, .15, 1.6, 1.3, .3, "#8a8f99"), box(0, 0, .55, 1.0, .9, .5, g),
            box(0, -.05, .84, .86, .76, .1, c, main=True), box(0, .4, 1.5, 1.0, .2, 1.8, g),
            box(0, .3, 1.45, .8, .04, 1.5, c, main=True), cone(0, .4, 2.55, .3, .3, .3, g),
            sph(0, .3, 2.2, .14, .04, .14, P["red"], glow=True), box(-.5, -.05, 1.0, .14, .8, .16, g),
            box(.5, -.05, 1.0, .14, .8, .16, g), cone(-.5, .4, 2.45, .16, .16, .3, g),
            cone(.5, .4, 2.45, .16, .16, .3, g)]


def b_castle_banner(v):
    c = _c(v, {"blue": P["blue"], "green": P["green_d"], "purple": P["purple"]}, P["red"])
    return [cyl(0, 0, 0, .05, .05, 1.0, P["gold"], rot=(0, 90, 0)), box(0, 0, -.8, .8, .03, 1.5, c, main=True),
            pyr(0, 0, -1.65, .8, .03, .25, c, rot=(180, 0, 0)), box(0, -.02, -.6, .3, .01, .3, P["gold"],
                                                                    rot=(0, 45, 0)),
            sph(-.5, 0, 0, .1, .1, .1, P["gold"]), sph(.5, 0, 0, .1, .1, .1, P["gold"])]


def b_suit_of_armor(v):
    m = P["metal"]
    return [box(0, 0, .05, .6, .5, .1, "#8a8f99"), box(-.12, 0, .45, .16, .2, .7, m), box(.12, 0, .45, .16, .2, .7, m),
            box(0, 0, 1.1, .5, .3, .65, m, main=True), box(0, -.16, 1.1, .3, .02, .5, "#d8dde5"),
            sph(-.32, 0, 1.38, .22, .22, .2, m), sph(.32, 0, 1.38, .22, .22, .2, m),
            box(-.34, 0, 1.05, .14, .16, .55, m), box(.34, 0, 1.05, .14, .16, .55, m),
            sph(0, 0, 1.65, .3, .32, .36, m, main=True), box(0, -.16, 1.65, .2, .01, .03, P["black"]),
            cone(0, 0, 1.92, .08, .08, .2, P["red"]), cyl(.45, -.1, 1.2, .04, .04, 2.0, P["wood_d"]),
            pyr(.45, -.1, 2.25, .12, .04, .2, m)]


def b_wall_torch(v):
    return [box(0, .06, 0, .14, .04, .3, P["grey_d"]), cyl(0, -.04, .1, .07, .07, .35, P["wood_d"], rot=(-20, 0, 0)),
            cone(0, -.1, .38, .16, .16, .26, P["orange"], glow=True, main=True), cone(0, -.11, .36, .09, .09, .16,
                                                                                      P["yellow"], glow=True)]


def b_round_table(v):
    c = _c(v, {"dark": P["wood_d"]}, P["wood"])
    return [cyl(0, 0, .75, 2.2, 2.2, .1, c, main=True), cyl(0, 0, .38, .3, .3, .72, P["wood_d"]),
            cyl(0, 0, .03, 1.0, 1.0, .06, P["wood_d"]), cyl(0, 0, .81, .6, .6, .02, P["red_d"]),
            cyl(-.5, .2, .9, .14, .14, .18, P["gold"]), cyl(.4, -.3, .9, .14, .14, .18, P["gold"])]


def b_weapon_rack(v):
    out = [box(0, 0, .05, 1.2, .4, .1, P["wood_d"]), box(0, .12, .9, 1.2, .08, .08, P["wood_d"], main=True),
           box(-.55, .12, .5, .08, .08, 1.0, P["wood_d"]), box(.55, .12, .5, .08, .08, 1.0, P["wood_d"])]
    for k, x in enumerate((-.35, -.1, .15, .38)):
        out += [box(x, .05, .6, .06, .02, 1.0, P["metal"]), box(x, .05, .12, .18, .04, .04, P["gold_d"])]
        if k % 2:
            out.append(pyr(x, .05, 1.15, .1, .02, .14, P["metal"]))
    return out + [cyl(-.45, -.1, .35, .5, .5, .06, P["red"], rot=(90, 0, 0)),
                  cyl(-.45, -.12, .35, .2, .2, .03, P["gold"], rot=(90, 0, 0))]


def b_stone_pillar(v):
    s = _c(v, {"marble": "#efebe4", "dark": "#6f7480"}, "#b8b4aa")
    return [box(0, 0, .15, .9, .9, .3, s), cyl(0, 0, 2.0, .6, .6, 3.4, s, main=True), box(0, 0, 3.85, .9, .9, .3, s),
            cyl(0, 0, .4, .7, .7, .2, s), cyl(0, 0, 3.6, .7, .7, .2, s)] + \
        [box(.3 * math.cos(a), .3 * math.sin(a), 2.0, .04, .04, 3.2, "#9a968c") for a in (0, 1.57, 3.14, 4.71)]


def b_gothic_window(v):
    glass = _c(v, {"night": "#1b2550"}, None)
    out = [box(0, 0, 0, 1.2, .1, 1.8, "#8a8f99", main=True), pyr(0, 0, 1.1, 1.2, .1, .5, "#8a8f99", rot=(-90, 0, 0))]
    cols = [P["red"], P["blue"], P["yellow"], P["green"], P["purple"], NEON]
    for i in range(3):
        for j in range(4):
            out.append(box(-.33 + i * .33, -.06, -.7 + j * .42, .3, .01, .4, glass or cols[(i + j * 2) % 6], glow=True))
    out.append(sph(0, -.06, 1.0, .5, .01, .4, glass or P["yellow"], glow=True))
    return out


def b_treasure_pile(v):
    out = [sph(0, 0, .15, 1.4, 1.0, .4, P["gold"], main=True), sph(.3, .1, .3, .7, .6, .3, P["gold"])]
    out += [cyl(-.5 + .2 * k, -.4 + .05 * (k % 3), .03, .12, .12, .02, P["gold_d"]) for k in range(6)]
    out += [pyr(-.2, -.2, .45, .14, .14, .2, P["red"], glow=True), pyr(.25, -.1, .48, .14, .14, .2, NEON, glow=True),
            box(.5, .2, .55, .2, .2, .14, P["purple"], glow=True)]
    return out


# --------------------------------------------------------------------------- spooky
def b_coffin(v):
    w = _c(v, {"black": P["dark"]}, "#5a3a2a")
    return [box(0, 0, .25, .8, 2.0, .5, w, main=True), box(0, .7, .25, 1.0, .5, .5, w, main=True, rot=(0, 0, 0)),
            box(0, 0, .52, .84, 2.04, .06, P["wood_d"]), box(0, .2, .56, .1, .6, .02, P["gold"]),
            box(0, .3, .56, .4, .1, .02, P["gold"])]


def b_cobweb(v):
    out = [box(0, 0, 0, .02, .01, 1.0, "#e8e8f0", rot=(0, a, 0)) for a in (0, 30, 60, 90, 120, 150)]
    out += [cyl(0, 0, 0, r, r, .008, "#d8d8e0", rot=(90, 0, 0)) for r in (.3, .6, .9)]
    return out + [sph(.2, -.02, -.2, .06, .04, .06, P["black"])]


def b_candelabra(v):
    out = [cyl(0, 0, .03, .3, .3, .06, P["gold"], main=True), cyl(0, 0, .3, .05, .05, .55, P["gold"]),
           box(0, 0, .55, .6, .04, .04, P["gold"])]
    for x, z in ((-.28, .62), (0, .7), (.28, .62)):
        out += [cyl(x, 0, z + .1, .05, .05, .2, P["cream"]), cone(x, 0, z + .24, .04, .04, .08, P["flame"], glow=True)]
    return out


def b_haunted_mirror(v):
    return [box(0, 0, 1.1, .8, .08, 1.3, P["dark"], main=True), sph(0, 0, 1.85, .8, .08, .4, P["dark"]),
            box(0, -.045, 1.1, .66, .01, 1.16, "#2a3a5a", glow=True), sph(0, -.05, 1.25, .26, .01, .3, "#9fb0ff",
                                                                          glow=True),
            box(0, .1, .45, .5, .3, .9, P["dark"])]


def b_rocking_horse(v):
    c = _c(v, {"white": P["white"], "brown": P["brown"]}, P["red"])
    return [box(-.2, 0, .06, .1, 1.2, .06, P["wood_d"]),
            box(.2, 0, .06, .1, 1.2, .06, P["wood_d"]), box(0, 0, .55, .3, .8, .35, c, main=True),
            box(0, -.45, .85, .2, .3, .45, c, main=True, rot=(25, 0, 0)), box(0, -.6, .95, .2, .3, .2, c),
            box(0, -.3, .95, .06, .4, .3, P["yellow"], rot=(25, 0, 0)), box(0, .45, .55, .06, .2, .4, P["yellow"],
                                                                           rot=(-30, 0, 0))] + \
        [box(sx * .12, sy * .3, .28, .06, .06, .4, c) for sx in (-1, 1) for sy in (-1, 1)]


def b_crystal_ball(v):
    c = _c(v, {"purple": P["lilac"], "green": "#9fffb0"}, "#9ff8ff")
    return [cyl(0, 0, .05, .3, .3, .1, P["gold"]), cyl(0, 0, .12, .22, .22, .06, P["gold_d"]),
            sph(0, 0, .3, .36, .36, .36, c, glow=True, main=True), sph(.05, -.05, .34, .12, .12, .12, P["white"],
                                                                       glow=True)]


def b_potion_shelf(v):
    out = [box(0, .1, .9, 1.2, .3, 1.8, P["wood_d"], main=True)]
    cols = [P["red"], NEON, "#7aff8a", P["purple"], P["yellow"], NEON2]
    for row, z in enumerate((.4, .95, 1.5)):
        out.append(box(0, -.05, z - .12, 1.2, .3, .04, P["wood"]))
        for k in range(5):
            x = -.45 + k * .22
            c = cols[(k + row * 2) % 6]
            out += [sph(x, -.05, z, .14, .14, .16, c, glow=True), cyl(x, -.05, z + .12, .05, .05, .08, c),
                    cyl(x, -.05, z + .17, .06, .06, .03, P["tan_d"])]
    return out


def b_jack_o_lantern(v):
    return [sph(0, 0, .2, .5, .5, .4, P["orange"], main=True), cyl(0, 0, .42, .06, .06, .1, P["green_d"]),
            pyr(-.1, -.22, .26, .1, .02, .08, P["glowy"], glow=True), pyr(.1, -.22, .26, .1, .02, .08, P["glowy"],
                                                                         glow=True),
            box(0, -.23, .12, .24, .02, .05, P["glowy"], glow=True)]


def b_gravestone(v):
    return [box(0, 0, .45, .7, .2, .9, "#9a9aa4", main=True), cyl(0, 0, .9, .7, .7, .2, "#9a9aa4", rot=(90, 0, 0)),
            box(0, -.105, .6, .3, .01, .06, "#6a6a74"), box(0, -.105, .75, .06, .01, .3, "#6a6a74"),
            box(0, -.25, .02, .9, .5, .04, P["green_d"])]


def b_bat_swarm(v):
    out = []
    for k, (x, z) in enumerate(((0, 0), (.5, .3), (-.4, .4), (.2, .7), (-.6, -.1))):
        out += [sph(x, 0, z, .1, .08, .1, P["black"], main=True),
                pyr(x - .14, 0, z, .2, .02, .1, P["black"], rot=(0, -80, 0)),
                pyr(x + .14, 0, z, .2, .02, .1, P["black"], rot=(0, 80, 0))]
    return out


# --------------------------------------------------------------------------- candy land
def b_candy_cane(v):
    out = [cyl(0, 0, .9, .2, .2, 1.8, P["white"], main=True)]
    out += [cyl(0, 0, .2 + k * .3, .21, .21, .1, P["red"], rot=(0, 20, 0)) for k in range(6)]
    out += [cyl(.25 * (1 - math.cos(a)), 0, 1.8 + .25 * math.sin(a), .2, .2, .18, P["red"] if k % 2 else P["white"],
                rot=(0, math.degrees(a), 0)) for k, a in enumerate((0.3, .9, 1.5, 2.1, 2.7))]
    return out


def b_gumball_machine(v):
    c = _c(v, {"blue": P["blue"], "pink": P["pink"]}, P["red"])
    out = [cyl(0, 0, .3, .4, .4, .6, c, main=True), cyl(0, 0, .62, .44, .44, .04, c, main=True),
           sph(0, 0, .95, .7, .7, .66, "#e8f6ff"), cyl(0, 0, 1.3, .2, .2, .08, c),
           box(0, -.2, .35, .14, .02, .14, P["metal"])]
    cols = [P["red"], P["yellow"], P["green"], P["blue"], P["pink"], P["orange"]]
    out += [sph(.2 * math.cos(k * 1.1), .2 * math.sin(k * 1.1) - .12, .82 + .07 * (k % 4), .12, .12, .12, cols[k % 6])
            for k in range(12)]
    return out


def b_gingerbread_house(v):
    g = "#b0703a"
    return [box(0, 0, .5, 1.6, 1.4, 1.0, g, main=True), box(0, -.38, 1.25, 1.9, .95, .1, P["white"], rot=(35, 0, 0)),
            box(0, .38, 1.25, 1.9, .95, .1, P["white"], rot=(-35, 0, 0)),
            box(0, -.36, 1.22, 1.8, .9, .1, g, rot=(35, 0, 0)), box(0, .36, 1.22, 1.8, .9, .1, g, rot=(-35, 0, 0)), box(0, -.71, .4, .4, .02, .7, P["choc"]),
            box(-.45, -.71, .7, .3, .02, .3, P["yellow"], glow=True), box(.45, -.71, .7, .3, .02, .3, P["yellow"],
                                                                         glow=True)] + \
        [sph(-.7 + k * .2, -.72, 1.02, .1, .06, .1, [P["red"], P["green"], P["pink"]][k % 3]) for k in range(8)] + \
        [cyl(sx * .6, -.85, .25, .1, .1, .5, P["white"]) for sx in (-1, 1)]


def b_candy_mushroom(v):
    c = _c(v, {"blue": P["sky"], "mint": "#9fe0c0"}, P["pink"])
    out = [cyl(0, 0, .5, .3, .3, 1.0, P["white"]), sph(0, 0, 1.05, 1.3, 1.3, .7, c, main=True)]
    out += [sph(.45 * math.cos(a), -.45 * abs(math.sin(a)) - .1, 1.15 + .1 * math.sin(a), .16, .16, .08, P["white"])
            for a in (.4, 1.2, 2.0, 2.8)]
    return out


def b_chocolate_bar(v):
    out = [box(0, 0, .05, .6, .3, .1, P["choc"], main=True), box(.18, 0, .06, .3, .32, .12, P["red"]),
           box(.18, -.162, .06, .2, .004, .05, P["white"])]
    out += [box(-.24 + .1 * (k % 3), -.08 + .16 * (k // 3), .105, .08, .12, .01, "#6a4030") for k in range(6)]
    return out


def b_ice_cream_tower(v):
    out = [cone(0, 0, .6, .7, .7, 1.2, "#e0a860", rot=(180, 0, 0), main=True)]
    for k, c in enumerate((P["pink"], "#fff0c8", P["choc"])):
        out.append(sph(0, 0, 1.3 + k * .42, .8 - k * .1, .8 - k * .1, .55, c))
    return out + [sph(0, 0, 2.35, .2, .2, .2, P["red"]), cyl(.05, 0, 2.5, .02, .02, .14, P["green_d"])]


def b_lollipop_swirl(v):
    c = _c(v, {"blue": P["sky"], "green": P["green"], "yellow": P["yellow"]}, P["pink"])
    return [cyl(0, 0, .8, .06, .06, 1.6, P["white"]), cyl(0, 0, 1.9, .9, .9, .14, c, rot=(90, 0, 0), main=True),
            cyl(0, -.072, 1.9, .65, .65, .02, P["white"], rot=(90, 0, 0)),
            cyl(0, -.08, 1.9, .42, .42, .02, c, rot=(90, 0, 0), main=True),
            cyl(0, -.088, 1.9, .2, .2, .02, P["white"], rot=(90, 0, 0))]


def b_cupcake_house(v):
    c = _c(v, {"mint": "#9fe0c0", "blue": P["sky"]}, P["pink"])
    return [cyl(0, 0, .6, 1.6, 1.6, 1.2, "#e8c890", main=True)] + \
        _ring(10, .8, lambda x, y, k: box(x, y, .6, .14, .1, 1.2, "#c8a070", rot=(0, 0, math.degrees(math.atan2(y, x)) + 90))) + \
        [sph(0, 0, 1.5, 2.0, 2.0, 1.0, c), sph(0, 0, 2.0, 1.2, 1.2, .7, c), sph(0, 0, 2.45, .3, .3, .3, P["red"]),
         box(0, -.82, .5, .4, .04, .7, P["choc"]), box(0, -.85, .5, .3, .02, .5, "#8a5a3a")]


# --------------------------------------------------------------------------- lab
def b_lab_bench(v):
    out = [box(0, 0, .45, 2.0, .8, .9, P["white"], main=True), box(0, 0, .93, 2.1, .9, .06, P["dark"]),
           box(0, .35, 1.3, 2.0, .1, .7, P["white"]), box(0, .32, 1.4, 1.8, .2, .04, P["metal"])]
    cols = ["#7aff8a", NEON2, NEON, P["yellow"]]
    out += [cyl(-.7 + k * .4, 0, 1.06, .14, .14, .2, cols[k], glow=True) for k in range(4)]
    out += [sph(.5, -.1, 1.06, .22, .22, .22, P["orange"], glow=True), cyl(.5, -.1, 1.22, .06, .06, .12, "#cfe8f5")]
    return out


def b_test_tubes(v):
    out = [box(0, 0, .1, .5, .14, .04, P["wood"], main=True), box(0, 0, .02, .5, .14, .04, P["wood"]),
           box(-.24, 0, .06, .02, .12, .12, P["wood"]), box(.24, 0, .06, .02, .12, .12, P["wood"])]
    cols = [NEON2, "#7aff8a", NEON, P["yellow"], P["orange"]]
    out += [cyl(-.18 + k * .09, 0, .14, .05, .05, .26, "#e0f4ff") for k in range(5)]
    out += [cyl(-.18 + k * .09, 0, .08, .052, .052, .12, cols[k], glow=True) for k in range(5)]
    return out


def b_tesla_coil(v):
    out = [cyl(0, 0, .15, .8, .8, .3, P["dark"]), cyl(0, 0, 1.0, .3, .3, 1.5, "#b8703a", main=True)]
    out += [cyl(0, 0, .4 + k * .2, .32, .32, .04, P["metal"]) for k in range(7)]
    out += [sph(0, 0, 1.95, 1.0, 1.0, .4, P["metal"]), sph(.5, -.2, 2.2, .3, .02, .5, "#bff6ff", glow=True,
                                                           rot=(0, 30, 0))]
    return out


def b_specimen_jar(v):
    return [cyl(0, 0, .3, .4, .4, .6, "#b8f0c8", glow=True, main=True), cyl(0, 0, .63, .42, .42, .06, P["metal"]),
            sph(0, -.02, .32, .16, .1, .2, P["pink"]), sph(.04, -.05, .38, .05, .02, .05, P["black"]),
            cyl(0, 0, .02, .42, .42, .04, P["metal"])]


def b_dna_model(v):
    out = [cyl(0, 0, .03, .3, .3, .06, P["dark"]), cyl(0, 0, .7, .03, .03, 1.3, P["metal"])]
    for k in range(10):
        a, z = k * .6, .15 + k * .12
        x, y = .18 * math.cos(a), .18 * math.sin(a)
        out += [sph(x, y, z, .08, .08, .08, P["red"], main=True), sph(-x, -y, z, .08, .08, .08, P["blue"]),
                cyl(0, 0, z, .02, .02, .34, [P["yellow"], P["green"]][k % 2], rot=(0, 90, math.degrees(a)))]
    return out


def b_centrifuge(v):
    return [box(0, 0, .2, .6, .5, .4, P["white"], main=True), sph(0, 0, .42, .5, .4, .14, "#cfe8f5"),
            box(0, -.252, .25, .3, .004, .1, P["screen"], glow=True), cyl(.2, -.25, .1, .06, .06, .02, P["red"],
                                                                          rot=(90, 0, 0))]


def b_chem_flasks(v):
    return [cone(-.2, 0, .14, .24, .24, .28, "#7aff8a", glow=True, main=True), cyl(-.2, 0, .34, .06, .06, .14,
                                                                                  "#e0f4ff"),
            sph(.05, 0, .1, .2, .2, .2, NEON2, glow=True), cyl(.05, 0, .25, .05, .05, .14, "#e0f4ff"),
            cyl(.25, 0, .12, .12, .12, .24, NEON, glow=True), sph(-.2, 0, .45, .08, .08, .08, P["white"], glow=True)]


# --------------------------------------------------------------------------- party / music
def b_speaker_stack(v):
    out = []
    for k in range(3):
        z = .4 + k * .8
        out += [box(0, 0, z, 1.0, .7, .78, P["black"], main=True),
                cyl(0, -.36, z, .55, .55, .02, P["grey_d"], rot=(90, 0, 0)),
                cyl(0, -.37, z, .2, .2, .02, P["dark"], rot=(90, 0, 0))]
    return out


def b_drum_kit(v):
    c = _c(v, {"blue": P["blue"], "black": P["dark"]}, P["red"])
    return [cyl(0, .2, .35, .7, .4, .7, c, rot=(90, 0, 0), main=True), cyl(0, -.01, .35, .5, .5, .02, P["white"],
                                                                         rot=(90, 0, 0)),
            cyl(-.55, -.1, .6, .4, .4, .3, c, main=True), cyl(-.55, -.1, .76, .4, .4, .02, P["white"]),
            cyl(.55, -.05, .7, .36, .36, .28, c, main=True), cyl(.55, -.05, .85, .36, .36, .02, P["white"]),
            cyl(-.3, .3, .9, .3, .3, .2, c, main=True), cyl(.3, .3, .9, .3, .3, .2, c, main=True),
            cyl(-.9, .2, 1.3, .6, .6, .02, P["gold"]), cyl(-.9, .2, .65, .03, .03, 1.3, P["metal"]),
            cyl(.9, .2, 1.2, .5, .5, .02, P["gold"]), cyl(.9, .2, .6, .03, .03, 1.2, P["metal"])]


def b_synth_keyboard(v):
    out = [box(0, 0, .85, 1.2, .35, .1, P["dark"], main=True), box(-.55, 0, .43, .04, .3, .8, P["metal"],
                                                                     rot=(0, 20, 0)),
           box(.55, 0, .43, .04, .3, .8, P["metal"], rot=(0, -20, 0)), box(0, -.05, .91, 1.0, .2, .02, P["white"])]
    out += [box(-.45 + k * .1, -.07, .925, .05, .12, .02, P["black"]) for k in range(10) if k % 7 not in (2, 6)]
    out += [box(-.4 + k * .1, .12, .91, .05, .05, .02, [NEON, NEON2, P["yellow"]][k % 3], glow=True) for k in range(3)]
    return out


def b_party_table(v):
    c = _c(v, {"blue": P["sky"], "yellow": P["yellow"]}, P["pink"])
    return [box(0, 0, .74, 1.8, .8, .05, P["white"]), box(0, -.4, .55, 1.8, .02, .4, c, main=True),
            box(0, .4, .55, 1.8, .02, .4, c, main=True), cyl(-.5, 0, .82, .44, .44, .12, P["white"]),
            cyl(-.5, 0, .88, .4, .4, .08, P["pink"]), cyl(.2, 0, .8, .3, .3, .06, P["white"]),
            sph(.2, 0, .85, .2, .2, .1, P["orange"]), cyl(.6, .1, .86, .1, .1, .2, NEON2),
            cyl(.7, -.1, .86, .1, .1, .2, NEON)] + \
        [box(sx * .85, sy * .35, .36, .04, .04, .72, P["metal"]) for sx in (-1, 1) for sy in (-1, 1)]


def b_party_garland(v):
    cols = [P["red"], P["yellow"], P["sky"], P["pink"], P["green"], P["purple"]]
    out = [cyl(0, 0, 0, .01, .01, 2.4, P["dark"], rot=(0, 90, 0))]
    for k in range(10):
        x = -1.08 + k * .24
        z = -.1 * math.sin(math.pi * k / 9)
        out.append(pyr(x, 0, z - .14, .18, .01, .24, cols[k % 6], rot=(180, 0, 0), main=k == 0))
    return out


def b_gift_pile(v):
    out = []
    for k, (x, y, s, c) in enumerate(((-.3, 0, .5, P["red"]), (.25, .05, .4, P["blue"]), (0, .1, .3, P["yellow"]),
                                      (-.05, -.25, .25, P["green"]))):
        z = s / 2 + (.5 if k == 2 else 0)
        out += [box(x, y, z, s, s, s, c, main=k == 0), box(x, y, z, s + .01, .06, s + .01, P["gold"]),
                box(x, y, z, .06, s + .01, s + .01, P["gold"])]
    return out


def b_balloon_arch(v):
    cols = [P["pink"], P["sky"], P["yellow"], P["lilac"], P["white"]]
    out = []
    for k in range(15):
        a = math.pi * k / 14
        out.append(sph(1.2 * math.cos(a), 0, .1 + 1.8 * math.sin(a), .42, .42, .48, cols[k % 5], main=k == 0))
    return out


MORE = {
    "control_console": _e("Control console", ["control console", "control panel", "computer console",
                                              "mission control", "ship console", "dashboard", "controls"], 1.65,
                          b_control_console, "Sci-fi", "near", "floor", ("grey", "white", "dark"),
                          ("car", "game", "admin", "web", "user", "solar", "remote", "tv")),
    "big_screen": _e("Big screen", ["big screen", "viewscreen", "main screen", "wall screen", "radar screen",
                                    "giant screen"], 1.7, b_big_screen, "Sci-fi", "wall", "wall"),
    "captain_chair": _e("Captain's chair", ["captain chair", "captains chair", "captain's chair", "command chair",
                                            "pilot seat"], 1.5, b_captain_chair, "Sci-fi", "near", "floor",
                        ("black", "red", "blue")),
    "hologram_table": _e("Hologram table", ["hologram", "hologram table", "holo table", "holographic map",
                                            "holographic display"], 1.75, b_hologram_table, "Sci-fi", "near"),
    "cryo_pod": _e("Cryo pod", ["cryo pod", "cryopod", "stasis pod", "sleep pod", "cryogenic pod", "pod"], 2.3,
                   b_cryo_pod, "Sci-fi", "wall", "floor", (), ("pea", "peas", "escape", "seed", "coffee", "cast",
                                                               "podcast", "ear", "pods", "air")),
    "robot_arm": _e("Robot arm", ["robot arm", "robotic arm", "factory arm", "mechanical arm", "claw arm"], 1.4,
                    b_robot_arm, "Sci-fi", "near", "floor", ("orange", "yellow", "white")),
    "scifi_door": _e("Sci-fi door", ["sci-fi door", "scifi door", "airlock", "blast door", "sliding door",
                                     "spaceship door"], 2.4, b_scifi_door, "Sci-fi", "wall", "wall"),
    "scifi_crate": _e("Cargo crate", ["cargo crate", "space crate", "cargo container", "supply crate",
                                      "sci-fi crate"], .73, b_scifi_crate, "Sci-fi", "near", "floor",
                      ("grey", "orange", "white")),
    "energy_core": _e("Energy core", ["energy core", "reactor", "power core", "reactor core", "fusion reactor",
                                      "power generator", "generator"], 2.3, b_energy_core, "Sci-fi", "near", "floor",
                      ("cyan", "pink", "green"), ("nuclear", "plant", "station", "idea", "random", "name",
                                                  "meme", "excuse", "password", "title")),
    "space_suit": _e("Space suit", ["space suit", "spacesuit", "astronaut suit"], 2.0, b_space_suit, "Space", "near",
                     "floor", ("white", "orange")),
    "satellite_dish": _e("Satellite dish", ["satellite dish", "radio dish", "antenna dish", "radar dish", "dish"],
                         2.3, b_satellite_dish, "Space", "near", "floor", (),
                         ("food", "plate", "side", "soap", "petri", "washer", "dishes", "pan")),
    "rover": _e("Moon rover", ["rover", "moon rover", "mars rover", "lunar rover", "space buggy"], 1.7, b_rover,
                "Space", "near", "floor", ("white", "orange"), ("range", "land")),
    "lunar_lander": _e("Lunar lander", ["lunar lander", "moon lander", "lander", "landing module", "space capsule",
                                        "capsule"], 2.45, b_lunar_lander, "Space", "near", "floor", (),
                       ("time", "pill", "coffee", "hotel", "wardrobe", "toy", "capsule toy")),
    "moon_rocks": _e("Moon rocks", ["moon rocks", "moon rock", "space rocks", "mars rocks", "asteroid", "meteorite"],
                     .65, b_moon_rocks, "Space", "near", "floor", (), ("candy",)),
    "crater": _e("Crater", ["crater", "impact crater", "moon crater"], .3, b_crater, "Space", "near"),
    "alien_plant": _e("Alien plant", ["alien plant", "glowing plant", "space plant", "alien flower",
                                      "bioluminescent plant"], 1.35, b_alien_plant, "Space", "near", "floor",
                      ("purple", "pink", "green")),
    "ufo": _e("UFO", ["ufo", "flying saucer", "alien spaceship", "spaceship", "space ship", "alien ship", "saucer"], 1.3,
              b_ufo, "Space", "near", "floor", ("silver", "green"), ("tea", "cup", "toy")),
    "astronaut_helmet": _e("Astronaut helmet", ["astronaut helmet", "space helmet", "helmet"], .42,
                           b_astronaut_helmet, "Space", "scatter", "table", (),
                           ("bike", "bicycle", "knight", "football", "motorcycle", "hard", "construction", "viking",
                            "diving", "army", "war", "safety")),
    "teleporter": _e("Teleporter", ["teleporter", "teleport pad", "transporter", "portal machine", "time machine"],
                     2.6, b_teleporter, "Sci-fi", "near"),
    "periscope": _e("Periscope", ["periscope"], 2.1, b_periscope, "Underwater", "near"),
    "wall_pipes": _e("Pipes and valves", ["pipes", "pipework", "valves", "pipes and valves", "steam pipes",
                                          "boiler pipes", "pressure gauge"], 1.6, b_wall_pipes, "Underwater", "wall",
                     "wall", (), ("bag", "pan", "organ", "smoking", "tobacco")),
    "sonar_screen": _e("Sonar screen", ["sonar", "sonar screen", "radar", "radar screen", "sonar console"], 1.45,
                       b_sonar_screen, "Underwater", "near", "floor", (), ("gun", "speed", "trap", "detector",
                                                                           "police")),
    "porthole": _e("Porthole", ["porthole", "ship window", "round window", "submarine window"], 1.0, b_porthole,
                   "Underwater", "wall", "wall"),
    "coral": _e("Coral", ["coral", "coral reef", "reef", "corals"], .85, b_coral, "Underwater", "near", "floor",
                ("pink", "purple", "orange", "yellow"), ("snake", "great barrier", "bleaching", "island")),
    "seaweed": _e("Seaweed", ["seaweed", "kelp", "sea grass", "algae", "sea weed"], 1.4, b_seaweed, "Underwater",
                  "near", "floor", (), ("snack", "salad", "chips", "sushi", "wrap")),
    "anemone": _e("Sea anemone", ["anemone", "sea anemone"], .5, b_anemone, "Underwater", "scatter", "floor",
                  ("pink", "purple", "orange")),
    "anchor": _e("Anchor", ["anchor", "ship anchor", "boat anchor"], 1.75, b_anchor, "Underwater", "near", "floor", (),
                 ("news", "tv", "desk")),
    "diving_helmet": _e("Diving helmet", ["diving helmet", "brass helmet", "deep sea helmet", "diver helmet"], .58,
                        b_diving_helmet, "Underwater", "scatter"),
    "shipwreck": _e("Shipwreck", ["shipwreck", "ship wreck", "sunken ship", "wreck", "wreckage"], 2.6, b_shipwreck,
                    "Underwater", "near", "floor", (), ("train", "car", "nervous", "plane")),
    "clam": _e("Giant clam", ["clam", "giant clam", "oyster", "pearl", "clam with a pearl"], .5, b_clam, "Underwater",
               "scatter", "floor", (), ("chowder", "necklace", "earring", "harbor", "barley", "jam", "milk", "tea")),
    "jellyfish": _e("Jellyfish", ["jellyfish", "jelly fish", "medusa"], 1.35, b_jellyfish, "Underwater", "near",
                    "floor", ("pink", "blue", "purple")),
    "ship_wheel": _e("Ship's wheel", ["ship wheel", "ships wheel", "ship's wheel", "steering wheel", "helm",
                                      "wheel"], 1.6, b_ship_wheel, "Pirate", "near", "floor", (),
                     ("car", "cheese", "ferris", "big", "hamster", "spinning", "fortune", "color", "colour", "bus",
                      "potter", "water", "roulette", "prize", "wagon", "training", "fifth", "spare", "chair")),
    "cannon": _e("Cannon", ["cannon", "pirate cannon", "ship cannon", "canon"], .95, b_cannon, "Pirate", "near",
                 "floor", (), ("ball", "camera", "loose", "confetti", "water", "laser", "ion", "canonical", "event",
                               "lore")),
    "ship_mast": _e("Ship mast with sail", ["mast", "ship mast", "sail", "sails", "mast and sail"], 6.25, b_ship_mast,
                    "Pirate", "near", "floor", ("cream", "black", "red"), ("sailor", "sailing", "boat", "yard", "sale",
                                                                          "for", "garage")),
    "rope_coil": _e("Coil of rope", ["rope coil", "coil of rope", "rope", "ropes"], .24, b_rope_coil, "Pirate",
                    "scatter", "floor", (), ("jump", "skipping", "tight", "climbing", "swing", "bridge", "ladder",
                                             "tightrope", "jumping")),
    "treasure_map": _e("Treasure map", ["treasure map", "old map", "pirate map", "map", "scroll map"], .03,
                       b_treasure_map, "Pirate", "scatter", "table", (),
                       ("google", "mind", "road", "world", "star", "heat", "site", "tree", "app", "minecraft", "game",
                        "roadmap", "hand", "brain", "mood")),
    "pirate_flag": _e("Pirate flag", ["pirate flag", "jolly roger", "skull flag", "black flag"], 2.5, b_pirate_flag,
                      "Pirate", "near"),
    "ship_railing": _e("Ship railing", ["ship railing", "railing", "balustrade", "deck rail", "handrail"], .95,
                       b_ship_railing, "Pirate", "near"),
    "crows_nest": _e("Crow's nest", ["crows nest", "crow's nest", "lookout", "lookout post"], 4.45, b_crows_nest,
                     "Pirate", "near"),
    "throne": _e("Throne", ["throne", "royal throne", "king's throne", "golden throne", "queen's throne"], 2.7,
                 b_throne, "Castle", "near", "floor", ("red", "blue", "purple", "green"),
                 ("game", "room", "toilet", "porcelain", "of")),
    "castle_banner": _e("Castle banner", ["banner", "castle banner", "heraldic banner", "royal banner", "tapestry",
                                          "pennant"], 1.8, b_castle_banner, "Castle", "wall", "wall",
                        ("red", "blue", "green", "purple"), ("ad", "web", "cookie", "error", "birthday", "party",
                                                             "welcome", "sale", "happy", "protest", "bruce")),
    "suit_of_armor": _e("Suit of armour", ["suit of armor", "suit of armour", "armor", "armour", "knight armor",
                                           "knight statue"], 2.4, b_suit_of_armor, "Castle", "near", "floor", (),
                        ("body", "plot", "chink", "dragon", "scale", "skin", "chain")),
    "wall_torch": _e("Wall torch", ["wall torch", "torch", "sconce", "burning torch", "flaming torch"], .55,
                     b_wall_torch, "Castle", "wall", "wall", (), ("flashlight", "pass", "olympic", "blow",
                                                                   "electric", "tiki", "pitchfork")),
    "round_table": _e("Round table", ["round table", "great round table", "knights table", "banquet table",
                                      "feast table"], .92, b_round_table, "Castle", "near", "floor",
                      ("wood", "dark"), ("coffee", "side", "kitchen", "discussion", "meeting", "small")),
    "weapon_rack": _e("Weapon rack", ["weapon rack", "sword rack", "armory", "armoury", "swords", "spears"], 1.25,
                      b_weapon_rack, "Castle", "wall"),
    "stone_pillar": _e("Stone pillar", ["pillar", "column", "stone column", "marble column", "greek column",
                                        "roman column"], 4.0, b_stone_pillar, "Castle", "near", "floor",
                       ("stone", "marble", "dark"), ("spreadsheet", "excel", "newspaper", "salt", "society", "of",
                                                     "fifth", "pillow", "pillars of creation")),
    "gothic_window": _e("Stained glass window", ["stained glass", "stained glass window", "gothic window",
                                                 "church window", "cathedral window"], 2.5, b_gothic_window,
                        "Castle", "wall", "wall", ("day", "night")),
    "treasure_pile": _e("Treasure pile", ["treasure pile", "pile of gold", "gold pile", "treasure hoard", "hoard",
                                          "loot", "riches", "treasure"], .7, b_treasure_pile, "Castle", "near", "floor",
                        (), ("chest", "map", "hunt", "hunter", "box", "island", "national")),
    "coffin": _e("Coffin", ["coffin", "casket", "sarcophagus", "vampire coffin"], .6, b_coffin, "Spooky", "near",
                 "floor", ("wood", "black"), ("dance", "nail", "dancers")),
    "cobweb": _e("Cobweb", ["cobweb", "spider web", "spiderweb", "web", "cobwebs"], 1.0, b_cobweb, "Spooky", "wall",
                 "wall", (), ("site", "page", "browser", "dark", "world", "wide", "app", "design", "developer",
                              "series", "spider-man", "food", "lies", "deceit")),
    "candelabra": _e("Candelabra", ["candelabra", "candlestick", "candle holder", "candelabrum"], .76, b_candelabra,
                     "Spooky", "scatter", "table"),
    "haunted_mirror": _e("Haunted mirror", ["haunted mirror", "spooky mirror", "magic mirror", "cursed mirror",
                                            "dark mirror", "ghost mirror"], 2.05, b_haunted_mirror, "Spooky", "wall"),
    "rocking_horse": _e("Rocking horse", ["rocking horse", "toy horse", "hobby horse"], 1.1, b_rocking_horse,
                        "Spooky", "near", "floor", ("red", "white", "brown")),
    "crystal_ball": _e("Crystal ball", ["crystal ball", "fortune ball", "magic orb", "orb", "scrying orb",
                                        "fortune teller ball"], .48, b_crystal_ball, "Spooky", "scatter", "table",
                       ("cyan", "purple", "green"), ("bowling", "beach", "disco", "ping", "pong", "dragon")),
    "potion_shelf": _e("Potion shelf", ["potion shelf", "potions", "witch shelf", "apothecary", "magic potions",
                                        "shelf of potions"], 1.85, b_potion_shelf, "Spooky", "wall"),
    "jack_o_lantern": _e("Jack-o'-lantern", ["jack o lantern", "jack-o-lantern", "jack o'lantern", "carved pumpkin",
                                             "halloween pumpkin", "glowing pumpkin"], .45, b_jack_o_lantern,
                         "Spooky", "scatter", "floor"),
    "gravestone": _e("Gravestone", ["gravestone", "headstone", "grave", "tombstone", "grave stone"], 1.0, b_gravestone,
                     "Spooky", "near", "floor", (), ("digger", "robber", "shift", "yard", "danger", "mistake",
                                                     "turning", "graveyard", "accent", "silent")),
    "bat_swarm": _e("Bats", ["bats", "bat swarm", "flock of bats", "swarm of bats"], .9, b_bat_swarm, "Spooky", "near",
                    "floor", (), ("baseball", "cricket", "cave", "signal", "man", "mobile", "ping pong")),
    "candy_cane": _e("Candy cane", ["candy cane", "peppermint stick", "giant candy cane"], 2.2, b_candy_cane, "Candy",
                     "near"),
    "gumball_machine": _e("Gumball machine", ["gumball machine", "gum machine", "candy machine", "gumball"], 1.38,
                          b_gumball_machine, "Candy", "near", "floor", ("red", "blue", "pink")),
    "gingerbread_house": _e("Gingerbread house", ["gingerbread house", "candy house", "ginger bread house"], 1.7,
                            b_gingerbread_house, "Candy", "near"),
    "candy_mushroom": _e("Candy mushroom", ["candy mushroom", "sugar mushroom", "sweet mushroom",
                                            "frosted mushroom"], 1.4, b_candy_mushroom, "Candy", "near", "floor",
                         ("pink", "blue", "mint")),
    "chocolate_bar": _e("Chocolate bar", ["chocolate bar", "chocolate", "candy bar", "bar of chocolate"], .12,
                        b_chocolate_bar, "Candy", "scatter", "table", (),
                        ("milk", "hot", "factory", "fountain", "river", "cake", "chip", "cookie", "chocolate cake",
                         "ice cream", "egg", "box", "frog", "truffle", "drink", "shop")),
    "ice_cream_tower": _e("Giant ice cream", ["giant ice cream", "ice cream tower", "triple scoop", "ice cream statue",
                                              "huge ice cream"], 2.5, b_ice_cream_tower, "Candy", "near"),
    "lollipop_swirl": _e("Swirl lollipop", ["swirl lollipop", "giant lollipop", "big lollipop", "lollipop",
                                            "lolly"], 2.35, b_lollipop_swirl, "Candy", "near", "floor",
                         ("pink", "blue", "green", "yellow"), ("guild", "chainsaw", "tree", "shop")),
    "cupcake_house": _e("Cupcake house", ["cupcake house", "cupcake cottage", "giant cupcake", "cupcake hut"], 2.6,
                        b_cupcake_house, "Candy", "near", "floor", ("pink", "mint", "blue")),
    "lab_bench": _e("Lab bench", ["lab bench", "lab table", "laboratory bench", "science bench", "workbench",
                                  "chemistry table"], 1.65, b_lab_bench, "Lab", "wall"),
    "test_tubes": _e("Test tubes", ["test tubes", "test tube", "test tube rack", "vials", "samples"], .27,
                     b_test_tubes, "Lab", "scatter", "table"),
    "tesla_coil": _e("Tesla coil", ["tesla coil", "lightning machine", "electric coil", "van de graaff"], 2.3,
                     b_tesla_coil, "Lab", "near"),
    "specimen_jar": _e("Specimen jar", ["specimen jar", "jar with something in it", "creature in a jar",
                                        "brain in a jar", "jar"], .66, b_specimen_jar, "Lab", "scatter", "table", (),
                       ("cookie", "candy", "jam", "honey", "mason", "pickle", "tip", "swear", "money", "glass jar")),
    "dna_model": _e("DNA model", ["dna", "dna model", "double helix", "dna strand", "genes"], 1.4, b_dna_model, "Lab",
                    "scatter", "table", (), ("test", "testing", "evidence", "sample", "kit")),
    "centrifuge": _e("Centrifuge", ["centrifuge", "lab machine", "spinning machine"], .5, b_centrifuge, "Lab",
                     "scatter", "table"),
    "chem_flasks": _e("Chemistry flasks", ["flasks", "chemistry flasks", "beakers", "chemistry set", "beaker",
                                           "lab glassware", "bubbling flask"], .49, b_chem_flasks, "Lab", "scatter",
                      "table"),
    "speaker_stack": _e("Speaker stack", ["speaker stack", "sound system", "big speakers", "pa system",
                                          "amplifier", "amp"], 2.4, b_speaker_stack, "Music", "near"),
    "drum_kit": _e("Drum kit", ["drum kit", "drum set", "drums", "drummer"], 1.35, b_drum_kit, "Music", "near",
                   "floor", ("red", "blue", "black"), ("ear",)),
    "synth_keyboard": _e("Synth keyboard", ["synth", "synthesizer", "keyboard stand", "electric keyboard",
                                            "music keyboard", "electric piano", "keytar"], .96, b_synth_keyboard,
                         "Music", "near"),
    "party_table": _e("Party table", ["party table", "snack table", "buffet", "buffet table", "dessert table",
                                      "party food"], .95, b_party_table, "Party", "near", "floor",
                      ("pink", "blue", "yellow")),
    "party_garland": _e("Party bunting", ["bunting", "party bunting", "garland", "party flags", "pennant flags",
                                          "party banner"], .38, b_party_garland, "Party", "wall", "wall"),
    "gift_pile": _e("Pile of presents", ["presents", "pile of presents", "gift pile", "pile of gifts", "gifts",
                                         "christmas presents", "birthday presents"], .8, b_gift_pile, "Party", "near"),
    "balloon_arch": _e("Balloon arch", ["balloon arch", "balloon garland", "arch of balloons", "party balloons"],
                       2.1, b_balloon_arch, "Party", "near"),
}

import stock_props as _stock  # noqa: E402
_stock.add_more(MORE, __name__)
