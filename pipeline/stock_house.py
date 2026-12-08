"""Stock props, part 8: home furniture, decor, bathroom, clothes, cleaning, pets, kids (2026-12-08, the 1,000-prop round).
Rules: stock_props.py's docstring. Loaded by stock_props._merge_more - import stock_props, not this.
"""
from stock_props import P, _e, box, cone, cyl, pyr, rock, sph  # noqa: F401


def _c(v, opts, default):
    return opts.get(v, default)


def _legs(w, d, h, c, t=.06):
    return [box(x, y, h / 2, t, t, h, c) for x in (-w / 2 + t, w / 2 - t) for y in (-d / 2 + t, d / 2 - t)]


# --------------------------------------------------------------------------- furniture
def b_single_bed(v):
    c = _c(v, {"blue": P["blue"], "green": P["green"], "pink": P["pink"]}, P["lilac"])
    return [box(0, 0, .2, 1.0, 2.0, .3, P["wood"]), box(0, 0, .42, .96, 1.96, .16, P["white"]),
            box(0, -.15, .52, 1.0, 1.6, .06, c, main=True), box(0, .75, .56, .7, .3, .14, P["white"]),
            box(0, .98, .55, 1.0, .08, .8, P["wood"])]


def b_canopy_bed(v):
    c = _c(v, {"blue": P["sky"], "white": P["white"]}, P["pink_l"])
    out = [box(0, 0, .25, 1.7, 2.1, .4, P["white"]), box(0, -.1, .5, 1.66, 1.8, .14, c, main=True),
           box(-.4, .8, .58, .5, .3, .16, P["white"]), box(.4, .8, .58, .5, .3, .16, P["white"]),
           box(0, 0, 2.2, 1.8, 2.2, .08, P["white"])]
    out += [cyl(x, y, 1.1, .08, .08, 2.2, P["white"]) for x in (-.85, .85) for y in (-1.05, 1.05)]
    out += [box(x, 0, 1.6, .02, 2.1, 1.1, c) for x in (-.88, .88)]
    return out


def b_futon(v):
    c = _c(v, {"blue": P["navy"], "red": P["red_d"]}, P["grey_d"])
    return [box(0, 0, .12, 1.9, .9, .2, P["wood_d"]), box(0, 0, .3, 1.85, .85, .16, c, main=True),
            box(0, .35, .6, 1.85, .2, .5, c, rot=(-10, 0, 0)), box(-.6, -.1, .42, .4, .3, .1, P["cream"])]


def b_chaise_lounge(v):
    c = _c(v, {"green": "#3a7a5a", "blue": P["blue_d"]}, "#a83a5a")
    return [box(.1, 0, .25, 1.6, .7, .3, c, main=True), box(-.6, 0, .55, .4, .7, .5, c, rot=(0, -25, 0)),
            cyl(-.8, 0, .55, .2, .2, .7, c, rot=(90, 0, 0))] + \
        [cyl(x, y, .06, .06, .06, .12, P["gold"]) for x in (-.6, .8) for y in (-.28, .28)]


def b_tv_stand(v):
    return [box(0, 0, .25, 1.6, .45, .5, P["wood_d"], main=True), box(-.4, -.23, .25, .7, .01, .4, P["wood"]),
            box(.4, -.23, .25, .7, .01, .4, P["wood"]), box(0, 0, .82, 1.3, .06, .66, P["black"]),
            box(0, -.035, .82, 1.24, .01, .6, "#2a3a5a"), box(0, 0, .52, .3, .2, .06, P["black"])]


def b_cupboard(v):
    c = _c(v, {"white": P["white"], "blue": "#6a8ab0", "green": "#7aa080"}, P["wood"])
    return [box(0, 0, .95, 1.0, .5, 1.9, c, main=True), box(-.25, -.255, 1.0, .46, .01, 1.7, P["wood_d"]),
            box(.25, -.255, 1.0, .46, .01, 1.7, P["wood_d"]), box(-.04, -.27, 1.0, .03, .03, .14, P["gold"]),
            box(.04, -.27, 1.0, .03, .03, .14, P["gold"]), box(0, 0, 1.92, 1.06, .54, .06, c)]


def b_china_cabinet(v):
    out = [box(0, 0, .4, 1.2, .5, .8, P["wood_d"], main=True), box(0, .1, 1.4, 1.2, .3, 1.2, P["wood_d"]),
           box(0, -.06, 1.4, 1.1, .01, 1.1, P["glass"])]
    for z in (1.0, 1.4, 1.8):
        out += [cyl(-.35 + k * .35, .1, z, .22, .04, .22, P["white"], rot=(90, 0, 0)) for k in range(3)]
    return out


def b_bar_cart(v):
    out = [box(0, 0, .45, .8, .45, .03, P["gold"]), box(0, 0, .85, .8, .45, .03, P["gold"])]
    out += [cyl(x, y, .45, .03, .03, .9, P["gold"], main=True) for x in (-.38, .38) for y in (-.2, .2)]
    out += [cyl(-.38, -.2, .08, .14, .14, .05, P["black"], rot=(0, 90, 0)), cyl(-.2, 0, 1.0, .1, .1, .28, "#3a1a2a"),
            cyl(0, 0, .98, .12, .12, .24, P["glass"]), cyl(.22, .05, .93, .08, .08, .14, P["glass"])]
    return out


def b_storage_cubes(v):
    cols = [P["pink_l"], P["sky"], P["yellow"], P["green"], P["lilac"], P["orange"]]
    out = [box(0, 0, .6, 1.2, .35, 1.2, P["white"], main=True)]
    for k in range(4):
        x, z = (-.3, .3)[k % 2], (.3, .9)[k // 2]
        out += [box(x, -.15, z, .52, .1, .5, P["grey"]), box(x, -.2, z, .46, .02, .44, cols[k])]
    return out


def b_entry_bench(v):
    return [box(0, 0, .45, 1.2, .4, .06, P["wood"], main=True), box(0, 0, .15, 1.15, .38, .04, P["wood_d"])] + \
        _legs(1.2, .4, .45, P["wood_d"]) + [box(-.3, 0, .2, .3, .2, .1, P["red"]), box(.3, 0, .2, .3, .2, .1, P["blue"])]


def b_pouf(v):
    c = _c(v, {"pink": P["pink"], "blue": P["sky"], "grey": P["grey"]}, P["tan"])
    return [cyl(0, 0, .2, .55, .55, .4, c, main=True), cyl(0, 0, .41, .5, .5, .02, P["white"])]


def b_floor_cushion(v):
    c = _c(v, {"pink": P["pink"], "blue": P["blue"], "green": P["green"]}, P["yellow"])
    return [box(0, 0, .06, .7, .7, .12, c, main=True), sph(0, 0, .13, .1, .1, .04, P["white"])]


def b_hammock(v):
    c = _c(v, {"blue": P["sky"], "rainbow": P["orange"]}, P["cream"])
    return [box(-1.2, 0, .6, .1, .5, 1.2, P["wood_d"]), box(1.2, 0, .6, .1, .5, 1.2, P["wood_d"]),
            box(0, 0, .03, 2.5, .5, .06, P["wood_d"]), sph(0, 0, .65, 1.8, .7, .25, c, main=True),
            box(-.95, 0, .95, .6, .04, .04, c, rot=(0, 30, 0)), box(.95, 0, .95, .6, .04, .04, c, rot=(0, -30, 0))]


def b_dishwasher(v):
    return [box(0, 0, .42, .6, .6, .84, P["metal"], main=True), box(0, -.302, .8, .56, .01, .1, P["dark"]),
            box(0, -.31, .7, .4, .03, .03, P["grey_d"]), box(.15, -.305, .8, .12, .01, .04, P["screen"], glow=True)]


def b_wine_rack(v):
    out = [box(0, 0, .6, .8, .3, 1.2, P["wood_d"], main=True)]
    for r in range(4):
        for k in range(4):
            out.append(cyl(-.27 + k * .18, -.12, .2 + r * .27, .1, .1, .06, ("#3a1a2a", "#5a6a2a")[(r + k) % 2],
                           rot=(90, 0, 0)))
    return out


def b_pantry_shelf(v):
    out = [box(0, .19, 1.0, 1.0, .02, 2.0, P["white"], main=True), box(-.49, 0, 1.0, .02, .4, 2.0, P["white"]),
           box(.49, 0, 1.0, .02, .4, 2.0, P["white"]), box(0, 0, 1.99, 1.0, .4, .02, P["white"])]
    cols = [P["red"], P["yellow"], P["orange"], P["green"], P["blue"], P["tan"]]
    for r, z in enumerate((.3, .8, 1.3, 1.75)):
        out.append(box(0, -.02, z - .06, .95, .38, .03, P["wood"]))
        out += [box(-.35 + k * .23, -.05, z + .1, .16, .14, .26 - (k % 2) * .08, cols[(r + k) % 6]) for k in range(4)]
    return out


def b_doormat(v):
    c = _c(v, {"red": P["red_d"], "grey": P["grey_d"]}, P["tan_d"])
    return [box(0, 0, .01, .8, .5, .02, c, main=True), box(0, 0, .022, .5, .1, .004, P["cream"])]


def b_coat_hooks(v):
    out = [box(0, 0, 0, 1.0, .04, .14, P["wood"], main=True)]
    out += [cyl(-.36 + k * .24, -.05, 0, .03, .03, .1, P["metal"], rot=(90, 0, 0)) for k in range(4)]
    out += [box(-.36, -.08, -.35, .28, .1, .6, P["red"]), box(.12, -.08, -.25, .22, .08, .4, P["blue"]),
            sph(.36, -.08, -.1, .2, .14, .14, P["yellow"])]
    return out


def b_mirror_round(v):
    c = _c(v, {"wood": P["wood"], "black": P["black"]}, P["gold"])
    return [cyl(0, 0, 0, .8, .8, .04, c, rot=(90, 0, 0), main=True), cyl(0, -.022, 0, .68, .68, .01, P["glass"],
                                                                           rot=(90, 0, 0)),
            box(-.12, -.03, .15, .2, .005, .04, P["white"], rot=(0, 30, 0))]


def b_canvas_art(v):
    sets = {"sunset": ("#ff9a6a", "#ffd36b", "#5a3a6a"), "ocean": ("#3a7ab0", "#8fcbea", "#f2efe8"),
            "forest": ("#3f8a45", "#a8d06a", "#6e4a2e")}
    a, b2, c = sets.get(v, ("#c3a6e8", "#f08fb0", "#2e3e6b"))
    return [box(0, 0, 0, 1.0, .05, .7, P["white"], main=True), box(0, -.027, .15, .96, .005, .36, a),
            box(0, -.028, -.17, .96, .005, .3, c), sph(.2, -.03, .05, .3, .01, .3, b2)]


def b_tapestry(v):
    c = _c(v, {"blue": P["navy"], "green": "#3a6a4a"}, "#7a2a4a")
    out = [box(0, 0, 0, 1.4, .02, 1.0, c, main=True), cyl(0, -.02, .52, .03, .03, 1.5, P["wood"], rot=(0, 90, 0)),
           cyl(0, -.012, 0, .5, .5, .005, P["gold"], rot=(90, 0, 0)), cyl(0, -.014, 0, .3, .3, .005, c, rot=(90, 0, 0))]
    out += [box(-.6 + k * .2, -.01, -.55, .04, .01, .1, P["gold"]) for k in range(7)]
    return out


def b_macrame(v):
    out = [cyl(0, 0, .4, .03, .03, .7, P["wood"], rot=(0, 90, 0)), pyr(0, 0, 0, .55, .02, .7, P["cream"], main=True,
                                                                     rot=(180, 0, 0))]
    out += [box(-.18 + k * .12, -.01, -.45, .02, .01, .3, P["cream"]) for k in range(4)]
    return out


def b_cuckoo_clock(v):
    return [box(0, 0, 0, .4, .14, .45, P["wood_d"], main=True), pyr(0, 0, .32, .5, .2, .2, P["brown"]),
            cyl(0, -.075, -.03, .22, .22, .01, P["cream"], rot=(90, 0, 0)), box(0, -.072, .16, .08, .01, .08, P["black"]),
            box(-.08, -.03, -.5, .02, .02, .5, P["gold"]), box(.08, -.03, -.45, .02, .02, .4, P["gold"]),
            cone(-.08, -.03, -.78, .06, .06, .1, P["gold"]), cone(.08, -.03, -.68, .06, .06, .1, P["gold"])]


def b_lava_lamp(v):
    c = _c(v, {"blue": P["sky"], "green": "#8aff6a"}, P["pink"])
    return [cone(0, 0, .12, .3, .3, .24, P["metal"]), cyl(0, 0, .5, .2, .2, .56, P["purple"], glow=True),
            sph(0, 0, .4, .12, .12, .16, c, glow=True, main=True), sph(.02, 0, .65, .1, .1, .12, c, glow=True),
            cone(0, 0, .85, .16, .16, .16, P["metal"])]


def b_salt_lamp(v):
    return [box(0, 0, .04, .3, .3, .08, P["wood"]), rock(0, 0, .3, .32, .28, .44, "#ffb08a", glow=True, main=True)]


def b_paper_lantern(v):
    c = _c(v, {"red": P["red"], "pink": P["pink_l"]}, P["white"])
    return [sph(0, 0, .3, .6, .6, .6, c, glow=True, main=True), cyl(0, 0, .02, .3, .3, .04, P["black"]),
            cyl(0, 0, .6, .3, .3, .04, P["black"]), cyl(0, 0, .9, .02, .02, .6, P["black"])]


def b_neon_heart(v):
    c = _c(v, {"blue": "#3ff0ff", "yellow": P["glowy"]}, "#ff4fd8")
    return [sph(-.15, -.02, .08, .34, .04, .3, c, glow=True, main=True), sph(.15, -.02, .08, .34, .04, .3, c, glow=True),
            pyr(0, -.02, -.12, .56, .04, .34, c, glow=True, rot=(180, 0, 0)), box(0, .01, 0, .7, .02, .6, P["dark"])]


def b_fairy_jar(v):
    out = [cyl(0, 0, .22, .3, .3, .44, P["glass"], main=True), cyl(0, 0, .46, .26, .26, .04, P["wood"])]
    out += [sph(-.06 + (k % 3) * .06, (k % 2) * .05 - .03, .1 + k * .05, .05, .05, .05, P["glowy"], glow=True)
            for k in range(6)]
    return out


def b_night_light(v):
    c = _c(v, {"star": P["glowy"], "cloud": P["white"]}, P["glowy"])
    return [box(0, 0, .08, .2, .1, .16, P["white"]), sph(0, -.06, .2, .3, .1, .26, c, glow=True, main=True)]


def b_terrarium(v):
    return [sph(0, 0, .25, .5, .5, .5, P["glass"], main=True), cyl(0, 0, .08, .4, .4, .1, P["tan_d"]),
            sph(-.08, 0, .2, .15, .15, .15, P["green"]), cone(.1, 0, .22, .1, .1, .2, P["green_d"]),
            rock(0, .08, .14, .12, .1, .06, P["grey"])]


def b_dried_flowers(v):
    out = [cyl(0, 0, .3, .26, .26, .6, P["cream"], main=True)]
    cols = [P["tan"], P["pink_l"], P["cream"], "#c88a6a"]
    out += [cyl(-.1 + k * .07, 0, .85, .02, .02, .6, P["tan_d"], rot=(0, -20 + k * 13, 0)) for k in range(4)]
    out += [sph(-.22 + k * .15, 0, 1.15 - (k % 2) * .1, .16, .1, .2, cols[k]) for k in range(4)]
    return out


def b_incense(v):
    return [box(0, 0, .02, .5, .08, .04, P["wood_d"], main=True), cyl(-.1, 0, .3, .01, .01, .6, P["red_d"],
                                                                      rot=(0, 20, 0)),
            sph(.02, 0, .62, .03, .03, .03, P["flame"], glow=True), sph(.1, 0, .8, .14, .06, .2, P["white"])]


def b_picture_frame(v):
    c = _c(v, {"black": P["black"], "gold": P["gold"]}, P["wood"])
    return [box(0, 0, .14, .3, .03, .26, c, main=True), box(0, -.016, .14, .24, .005, .2, P["sky"]),
            sph(0, -.02, .11, .1, .005, .1, P["pink"]), box(0, .05, .1, .03, .1, .2, c, rot=(-25, 0, 0))]


def b_lucky_cat(v):
    c = _c(v, {"gold": P["gold"], "black": P["black"]}, P["white"])
    return [sph(0, 0, .2, .4, .34, .4, c, main=True), sph(0, 0, .5, .36, .3, .3, c),
            pyr(-.12, 0, .68, .1, .08, .1, c), pyr(.12, 0, .68, .1, .08, .1, c),
            sph(.2, -.05, .55, .1, .1, .2, c), cyl(0, -.17, .32, .1, .1, .02, P["gold"], rot=(90, 0, 0)),
            box(0, -.16, .4, .3, .02, .04, P["red"])]


def b_jewelry_box(v):
    return [box(0, 0, .1, .5, .3, .2, P["pink"], main=True), box(0, .14, .3, .5, .04, .26, P["pink"], rot=(-20, 0, 0)),
            box(0, .11, .3, .4, .01, .2, P["glass"], rot=(-20, 0, 0)), sph(0, 0, .22, .1, .08, .06, P["gold"]),
            sph(-.12, 0, .22, .08, .08, .06, P["sky"])]


def b_perfume(v):
    c = _c(v, {"gold": P["gold"], "blue": P["sky"]}, P["pink"])
    return [box(-.1, 0, .14, .2, .1, .28, c, main=True), sph(-.1, 0, .33, .1, .1, .1, P["gold"]),
            cyl(.12, 0, .1, .14, .14, .2, P["lilac"]), sph(.12, 0, .24, .1, .1, .08, P["white"])]


def b_makeup_bag(v):
    return [box(0, 0, .12, .5, .2, .24, P["pink_l"], main=True), box(0, 0, .25, .5, .04, .02, P["gold"]),
            cyl(-.1, .05, .32, .06, .06, .2, P["red"]), box(.05, 0, .3, .08, .02, .14, P["black"]),
            cyl(.18, 0, .27, .1, .1, .04, P["pink"], rot=(90, 0, 0))]


def b_hair_dryer(v):
    c = _c(v, {"black": P["black"], "white": P["white"]}, P["pink"])
    return [cyl(0, 0, .5, .2, .2, .45, c, rot=(0, 90, 0), main=True), cyl(.27, 0, .5, .14, .14, .08, P["dark"],
                                                                         rot=(0, 90, 0)),
            box(-.1, 0, .25, .1, .1, .4, c, rot=(0, -10, 0))]


def b_bathroom_scale(v):
    return [box(0, 0, .03, .45, .45, .06, P["white"], main=True), box(0, -.12, .065, .16, .08, .01, P["screen"],
                                                                     glow=True)]


def b_plunger(v):
    return [sph(0, 0, .08, .3, .3, .16, P["red"], main=True), cyl(0, 0, .45, .05, .05, .7, P["wood"])]


def b_toilet_brush(v):
    return [cyl(0, 0, .12, .18, .18, .24, P["white"], main=True), cyl(0, 0, .4, .04, .04, .4, P["white"]),
            sph(0, 0, .62, .08, .08, .06, P["white"])]


def b_bath_mat(v):
    c = _c(v, {"blue": P["sky"], "green": "#a8d890"}, P["pink_l"])
    return [box(0, 0, .01, .8, .5, .02, c, main=True)] + [box(-.3 + k * .15, 0, .022, .06, .46, .005, P["white"])
                                                         for k in range(5)]


def b_soap_dispenser(v):
    return [cyl(0, 0, .12, .14, .14, .24, P["lilac"], main=True), cyl(0, 0, .27, .04, .04, .08, P["white"]),
            box(.04, 0, .31, .1, .04, .03, P["white"])]


def b_toothbrush_cup(v):
    return [cyl(0, 0, .1, .14, .14, .2, P["sky"], main=True), cyl(-.03, 0, .3, .02, .02, .3, P["pink"],
                                                                  rot=(0, -10, 0)),
            cyl(.03, 0, .3, .02, .02, .3, P["green"], rot=(0, 10, 0)), cyl(0, .04, .26, .04, .04, .2, P["white"])]


def b_bathrobe(v):
    c = _c(v, {"blue": P["sky"], "white": P["white"]}, P["pink_l"])
    return [cyl(0, .05, .15, .04, .04, .1, P["metal"], rot=(90, 0, 0)), box(0, 0, -.5, .55, .12, 1.1, c, main=True),
            box(-.33, 0, -.25, .14, .12, .6, c), box(.33, 0, -.25, .14, .12, .6, c),
            box(0, -.065, -.45, .58, .01, .06, P["white"]), box(0, -.065, -.1, .1, .01, .4, P["white"])]


def b_slippers(v):
    c = _c(v, {"blue": P["sky"], "grey": P["grey"]}, P["pink"])
    return [box(-.1, 0, .03, .14, .3, .06, c, main=True), sph(-.1, -.08, .07, .14, .14, .08, P["white"]),
            box(.1, .04, .03, .14, .3, .06, c), sph(.1, -.04, .07, .14, .14, .08, P["white"])]


def b_sock_pile(v):
    cols = [P["red"], P["white"], P["blue"], P["yellow"], P["pink"]]
    return [box(-.2 + k * .1, -.05 + (k % 2) * .1, .02 + k * .02, .1, .3, .04, cols[k], rot=(0, 0, k * 30),
                main=(k == 0)) for k in range(5)]


def b_folded_clothes(v):
    cols = [P["blue"], P["white"], P["red"], P["grey"], P["pink"]]
    return [box(0, 0, .04 + k * .08, .5 - k * .02, .4, .08, cols[k], main=(k == 0)) for k in range(5)]


def b_clothes_pile(v):
    return [rock(0, 0, .15, 1.0, .8, .3, P["blue"], main=True), rock(.2, -.1, .3, .5, .4, .2, P["red"]),
            box(-.2, -.15, .32, .5, .2, .06, P["white"], rot=(0, 0, 30)), rock(-.3, .1, .32, .3, .3, .2, P["yellow"]),
            box(.4, -.3, .05, .3, .2, .1, P["grey"], rot=(0, 0, -20))]


def b_sewing_machine(v):
    return [box(0, 0, .05, .8, .35, .1, P["white"]), box(.25, 0, .3, .2, .3, .5, P["white"], main=True),
            box(0, 0, .5, .7, .28, .14, P["white"]), box(-.28, 0, .35, .1, .2, .22, P["white"]),
            cyl(-.28, 0, .2, .02, .02, .1, P["metal"]), cyl(.1, 0, .62, .1, .1, .12, P["red"])]


def b_yarn_basket(v):
    out = [cyl(0, 0, .15, .6, .6, .3, P["tan"], main=True)]
    out += [sph(-.15 + k * .15, (k % 2) * .1 - .05, .34, .22, .22, .22, (P["red"], P["sky"], P["yellow"])[k])
            for k in range(3)]
    return out + [cyl(.1, 0, .45, .02, .02, .5, P["metal"], rot=(0, 30, 0)), cyl(.16, 0, .45, .02, .02, .5,
                                                                                  P["metal"], rot=(0, 20, 0))]


def b_moving_boxes(v):
    return [box(0, 0, .25, .8, .6, .5, P["tan"], main=True), box(.05, 0, .7, .6, .5, .4, P["tan"], rot=(0, 0, 8)),
            box(-.05, 0, 1.05, .45, .4, .3, P["tan"]), box(0, -.302, .25, .8, .01, .06, P["tan_d"]),
            box(0, -.302, .3, .2, .01, .1, P["black"])]


def b_storage_bin(v):
    c = _c(v, {"blue": P["sky"], "grey": P["grey"]}, P["glass"])
    return [box(0, 0, .2, .7, .45, .4, c, main=True), box(0, 0, .42, .74, .49, .04, P["blue"]),
            box(-.1, 0, .15, .3, .3, .2, P["red"]), box(.15, 0, .15, .2, .3, .26, P["yellow"])]


def b_broom(v):
    return [cyl(0, 0, .8, .04, .04, 1.2, P["wood"], main=True), cone(0, 0, .15, .35, .12, .3, P["tan"]),
            box(0, 0, .3, .2, .1, .04, P["red"])]


def b_mop_bucket(v):
    return [cyl(0, 0, .2, .45, .45, .4, P["yellow"], main=True), cyl(0, 0, .38, .38, .38, .02, "#8fb0c0"),
            cyl(.05, 0, .8, .04, .04, 1.2, P["metal"], rot=(0, 8, 0)), sph(0, 0, .42, .3, .3, .14, P["grey"])]


def b_trash_bag(v):
    c = _c(v, {"white": P["white"], "green": P["green_d"]}, P["black"])
    return [sph(0, 0, .3, .6, .55, .6, c, main=True), cone(0, 0, .65, .2, .2, .15, c),
            sph(0, 0, .74, .12, .08, .06, P["yellow"])]


def b_fire_extinguisher(v):
    return [cyl(0, 0, .3, .22, .22, .6, P["red"], main=True), sph(0, 0, .6, .22, .22, .14, P["red"]),
            box(0, 0, .7, .12, .06, .1, P["black"]), box(.1, 0, .72, .16, .04, .04, P["black"]),
            cyl(-.12, 0, .45, .03, .03, .4, P["black"], rot=(0, 15, 0)), box(0, -.11, .3, .16, .01, .14, P["white"])]


# --------------------------------------------------------------------------- pets
def b_dog_bed(v):
    c = _c(v, {"blue": P["blue"], "grey": P["grey"]}, P["tan_d"])
    return [cyl(0, 0, .1, 1.0, .8, .2, c, main=True), cyl(0, 0, .14, .8, .6, .14, P["cream"]),
            cyl(0, .1, .2, 1.0, .7, .2, c)]


def b_dog_house(v):
    c = _c(v, {"blue": P["blue"], "white": P["white"]}, P["red"])
    return [box(0, 0, .4, 1.0, 1.1, .8, c, main=True), pyr(0, 0, 1.05, 1.2, 1.25, .5, P["dark"]),
            box(0, -.56, .3, .45, .02, .55, P["black"]), box(0, -.56, .7, .35, .02, .1, P["white"])]


def b_litter_box(v):
    return [box(0, 0, .1, .6, .45, .2, P["sky"], main=True), box(0, 0, .17, .54, .4, .04, P["cream"]),
            box(.3, 0, .12, .04, .1, .2, P["white"], rot=(0, 30, 0))]


def b_scratching_post(v):
    return [box(0, 0, .03, .5, .5, .06, P["cream"]), cyl(0, 0, .45, .16, .16, .8, P["tan"], main=True),
            cyl(0, 0, .87, .4, .4, .06, P["cream"]), sph(.15, -.1, .6, .08, .08, .08, P["pink"])]


def b_bird_cage(v):
    out = [cyl(0, 0, .03, .5, .5, .06, P["gold"]), cone(0, 0, .85, .5, .5, .2, P["gold"]),
           sph(0, 0, .98, .08, .08, .08, P["gold"])]
    out += [cyl(.24 * c, .24 * s, .4, .02, .02, .75, P["gold"], main=True)
            for c, s in ((1, 0), (-1, 0), (0, 1), (0, -1), (.7, .7), (-.7, .7), (.7, -.7), (-.7, -.7))]
    return out + [cyl(0, 0, .35, .02, .02, .4, P["wood"], rot=(0, 90, 0)), sph(0, 0, .45, .14, .12, .14, P["yellow"])]


def b_hamster_cage(v):
    return [box(0, 0, .1, .8, .5, .2, P["sky"], main=True), box(0, 0, .35, .8, .5, .3, P["glass"]),
            box(0, 0, .5, .82, .52, .02, P["white"]), cyl(.2, 0, .28, .3, .3, .06, P["pink"], rot=(90, 0, 0)),
            sph(-.2, 0, .25, .12, .1, .08, P["tan"])]


def b_pet_carrier(v):
    return [box(0, 0, .25, .7, .45, .5, P["grey"], main=True), box(0, -.23, .25, .3, .01, .34, P["dark"]),
            box(0, 0, .52, .3, .06, .06, P["dark"])]


def b_fish_bowl(v):
    return [sph(0, 0, .25, .5, .5, .5, P["glass"], main=True), sph(0, 0, .2, .44, .44, .36, "#6ab0e0"),
            sph(.05, -.05, .22, .1, .04, .06, P["orange"]), pyr(-.02, -.05, .22, .04, .02, .06, P["orange"],
                                                             rot=(0, 90, 0)),
            rock(0, 0, .04, .3, .3, .06, P["tan"])]


def b_pet_food_bag(v):
    return [box(0, 0, .3, .5, .2, .6, P["red"], main=True), box(0, -.102, .32, .3, .005, .2, P["white"]),
            sph(0, -.11, .32, .14, .01, .1, P["tan_d"]), box(0, 0, .62, .48, .1, .04, P["red"])]


# --------------------------------------------------------------------------- kids
def b_high_chair(v):
    return [box(0, 0, .75, .45, .45, .06, P["white"], main=True), box(0, .2, 1.0, .45, .06, .5, P["white"]),
            box(0, -.3, .9, .5, .25, .04, P["sky"])] + [cyl(x, y, .38, .04, .04, .76, P["white"])
                                                        for x in (-.2, .2) for y in (-.2, .2)]


def b_stroller(v):
    c = _c(v, {"blue": P["navy"], "grey": P["grey_d"]}, P["pink"])
    return [sph(0, .1, .6, .6, .6, .5, c, main=True), box(0, -.05, .5, .55, .5, .2, c),
            cyl(0, .4, .9, .03, .03, .6, P["black"], rot=(40, 0, 0)), box(0, .55, 1.1, .5, .04, .04, P["black"])] + \
        [cyl(x, y, .1, .2, .2, .05, P["black"], rot=(0, 90, 0)) for x in (-.28, .28) for y in (-.2, .3)]


def b_toy_chest(v):
    c = _c(v, {"red": P["red"], "blue": P["sky"]}, P["wood"])
    return [box(0, 0, .25, .9, .5, .5, c, main=True), box(0, 0, .53, .94, .54, .06, P["wood_d"]),
            box(0, -.26, .3, .2, .02, .14, P["gold"]), sph(-.2, 0, .62, .16, .16, .16, P["red"]),
            box(.15, 0, .6, .14, .14, .14, P["yellow"], rot=(0, 0, 20))]


def b_dollhouse(v):
    out = [box(0, 0, .45, 1.0, .5, .9, P["pink_l"], main=True), pyr(0, 0, 1.1, 1.1, .55, .4, P["red"]),
           box(0, -.2, .45, .96, .1, .02, P["white"])]
    out += [box(-.25 + k * .5, -.252, z, .3, .01, .25, P["sky"]) for k in range(2) for z in (.25, .7)]
    return out + [box(0, -.252, .2, .15, .01, .3, P["wood_d"])]


def b_toy_train(v):
    return [box(-.2, 0, .2, .5, .3, .25, P["red"], main=True), box(-.35, 0, .45, .2, .3, .3, P["red"]),
            cyl(-.05, 0, .42, .1, .1, .2, P["black"]), box(.35, 0, .2, .4, .3, .2, P["blue"]),
            box(.35, 0, .33, .36, .26, .08, P["yellow"])] + \
        [cyl(x, -.16, .08, .14, .14, .04, P["black"], rot=(90, 0, 0)) for x in (-.35, -.1, .25, .45)]


def b_toy_car(v):
    c = _c(v, {"blue": P["blue"], "yellow": P["yellow"]}, P["red"])
    return [box(0, 0, .14, .6, .3, .14, c, main=True), box(-.05, 0, .26, .3, .26, .12, c),
            box(-.05, -.131, .26, .26, .005, .08, P["sky"])] + \
        [cyl(x, y, .07, .14, .14, .06, P["black"], rot=(90, 0, 0)) for x in (-.2, .2) for y in (-.15, .15)]


def b_play_tent(v):
    c = _c(v, {"blue": P["sky"], "white": P["white"]}, P["pink_l"])
    return [pyr(0, 0, .7, 1.2, 1.2, 1.4, c, main=True), pyr(0, -.3, .4, .5, .62, .8, P["dark"]),
            cyl(0, 0, 1.45, .03, .03, .2, P["wood"]), box(0, -.62, 1.0, .5, .02, .1, P["yellow"])]


def b_kids_table(v):
    return [cyl(0, 0, .45, .8, .8, .05, P["yellow"], main=True), cyl(0, 0, .22, .08, .08, .45, P["white"]),
            box(-.55, 0, .25, .3, .3, .04, P["sky"]), box(.55, 0, .25, .3, .3, .04, P["pink"]),
            box(-.55, .14, .4, .3, .04, .3, P["sky"]), box(.55, .14, .4, .3, .04, .3, P["pink"])]


def b_baby_bottle(v):
    return [cyl(0, 0, .15, .16, .16, .3, P["white"], main=True), cyl(0, 0, .32, .18, .18, .05, P["sky"]),
            cone(0, 0, .4, .1, .1, .12, P["tan"])]


def b_jack_in_box(v):
    return [box(0, 0, .2, .4, .4, .4, P["red"], main=True), box(0, -.202, .2, .2, .005, .2, P["yellow"]),
            cyl(0, 0, .5, .14, .14, .2, P["metal"]), sph(0, 0, .7, .24, .22, .24, P["white"]),
            cone(0, 0, .86, .16, .16, .16, P["purple"]), sph(0, -.11, .7, .05, .02, .05, P["red"]),
            box(.22, 0, .25, .06, .04, .14, P["metal"])]


def b_spinning_top(v):
    c = _c(v, {"blue": P["blue"], "green": P["green"]}, P["red"])
    return [cone(0, 0, .12, .4, .4, .24, c, rot=(180, 0, 0), main=True), cyl(0, 0, .28, .42, .42, .08, P["yellow"]),
            cyl(0, 0, .4, .06, .06, .2, P["wood"])]


def b_doll(v):
    c = _c(v, {"blue": P["sky"], "yellow": P["yellow"]}, P["pink"])
    return [cone(0, 0, .2, .4, .4, .4, c, main=True), cyl(0, 0, .5, .2, .2, .25, c), sph(0, 0, .75, .28, .26, .28,
                                                                                     "#f5d0b0"),
            sph(0, .02, .82, .32, .3, .22, P["brown"]), sph(-.07, -.13, .75, .04, .02, .04, P["black"]),
            sph(.07, -.13, .75, .04, .02, .04, P["black"])]


def _plush(body, inner, ears):
    def b(v):
        out = [sph(0, 0, .25, .5, .45, .5, body, main=True), sph(0, 0, .65, .44, .4, .4, body),
               sph(0, -.17, .26, .25, .1, .3, inner), sph(-.06, -.19, .68, .05, .02, .05, P["black"]),
               sph(.06, -.19, .68, .05, .02, .05, P["black"]), sph(0, -.2, .6, .07, .03, .05, P["pink"]),
               sph(-.2, -.12, .08, .16, .2, .14, body), sph(.2, -.12, .08, .16, .2, .14, body)]
        return out + ears(body, inner)
    return b


EARS = {
    "bunny": lambda c, i: [sph(-.1, 0, 1.0, .1, .06, .4, c), sph(.1, 0, 1.0, .1, .06, .4, c)],
    "cat": lambda c, i: [pyr(-.13, 0, .88, .14, .08, .14, c), pyr(.13, 0, .88, .14, .08, .14, c),
                         cyl(.25, .1, .3, .06, .06, .4, c, rot=(0, 40, 0))],
    "dino": lambda c, i: [pyr(0, .05, .9, .1, .06, .1, i), pyr(0, .18, .72, .1, .06, .1, i), pyr(0, .24, .45, .1, .06, .1,
                                                                                                 i),
                          cone(0, .32, .18, .18, .3, .18, c, rot=(-70, 0, 0))],
}

MORE = {
    "single_bed": _e("Single bed", ["single bed", "kid's bed", "kids bed", "small bed", "twin bed"], .9, b_single_bed,
                     "Furniture", "near", "floor", ("lilac", "blue", "green", "pink")),
    "canopy_bed": _e("Canopy bed", ["canopy bed", "four poster bed", "princess bed", "royal bed"], 2.2, b_canopy_bed,
                     "Furniture", "near", "floor", ("pink", "blue", "white")),
    "futon": _e("Futon", ["futon", "sofa bed", "daybed"], .85, b_futon, "Furniture", "near", "floor",
                ("grey", "blue", "red")),
    "chaise_lounge": _e("Chaise lounge", ["chaise", "chaise lounge", "fainting couch", "velvet sofa"], .8,
                        b_chaise_lounge, "Furniture", "near", "floor", ("rose", "green", "blue")),
    "tv_stand": _e("TV on a stand", ["tv stand", "tv cabinet", "entertainment center", "media console"], 1.15,
                   b_tv_stand, "Furniture", "near"),
    "cupboard": _e("Cupboard", ["cupboard", "cabinet", "tall cabinet", "pantry door"], 1.95, b_cupboard, "Furniture",
                   "near", "floor", ("wood", "white", "blue", "green"),
                   ("medicine", "filing", "china", "kitchen", "arcade", "display", "curiosities")),
    "china_cabinet": _e("China cabinet", ["china cabinet", "display cabinet", "hutch", "sideboard",
                                          "cabinet of curiosities"], 2.0, b_china_cabinet, "Furniture", "near"),
    "bar_cart": _e("Bar cart", ["bar cart", "drinks trolley at home"], 1.1, b_bar_cart, "Furniture",
                   "near"),
    "storage_cubes": _e("Storage cubes", ["storage cubes", "cube shelf", "cubby shelf", "toy shelf", "cubbies"], 1.2,
                        b_storage_cubes, "Furniture", "near"),
    "entry_bench": _e("Hallway bench", ["entry bench", "hallway bench", "shoe bench", "mudroom bench"], .5,
                      b_entry_bench, "Furniture", "near"),
    "pouf": _e("Pouf", ["pouffe", "floor pouf"], .4, b_pouf, "Furniture", "near", "floor",
               ("tan", "pink", "blue", "grey")),
    "floor_cushion": _e("Floor cushion", ["floor cushion", "zabuton", "meditation cushion"], .12,
                        b_floor_cushion, "Furniture", "scatter", "floor", ("yellow", "pink", "blue", "green"),
                        ("whoopee", "pin")),
    "hammock": _e("Hammock", ["hammock"], 1.2, b_hammock, "Outdoors", "near", "floor", ("cream", "blue", "rainbow")),
    "dishwasher": _e("Dishwasher", ["dishwasher", "dish washer"], .85, b_dishwasher, "Kitchen", "near"),
    "wine_rack": _e("Wine rack", ["wine rack", "wine cellar", "rack of wine"], 1.2, b_wine_rack, "Kitchen", "near"),
    "pantry_shelf": _e("Pantry shelf", ["pantry", "pantry shelf", "food shelf", "larder", "shelf of food"], 2.0,
                       b_pantry_shelf, "Kitchen", "near"),
    "doormat": _e("Doormat", ["doormat", "door mat", "welcome mat"], .02, b_doormat, "Home", "scatter", "floor",
                  ("brown", "red", "grey")),
    "coat_hooks": _e("Coat hooks", ["coat hooks", "coat hook", "wall hooks", "hooks with coats", "hanging coats"], .9,
                     b_coat_hooks, "Home", "wall", "wall"),
    "mirror_round": _e("Round wall mirror", ["round mirror", "wall mirror", "mirror on the wall", "bathroom mirror"],
                       .8, b_mirror_round, "Home", "wall", "wall", ("gold", "wood", "black"), ("haunted", "magic")),
    "canvas_art": _e("Canvas print", ["canvas", "canvas print", "wall art", "modern art", "abstract art"], .7,
                     b_canvas_art, "Home", "wall", "wall", ("pastel", "sunset", "ocean", "forest"), ("tent", "bag")),
    "tapestry": _e("Wall tapestry", ["tapestry", "wall hanging", "wall rug"], 1.1, b_tapestry, "Home", "wall", "wall",
                   ("wine", "blue", "green")),
    "macrame": _e("Macrame hanging", ["macrame", "macrame wall hanging", "boho decor"], 1.0, b_macrame, "Home", "wall",
                  "wall"),
    "cuckoo_clock": _e("Cuckoo clock", ["cuckoo clock", "old wall clock"], .9, b_cuckoo_clock,
                       "Home", "wall", "wall"),
    "lava_lamp": _e("Lava lamp", ["lava lamp", "groovy lamp", "retro lamp"], .45, b_lava_lamp, "Home", "scatter",
                    "table", ("pink", "blue", "green")),
    "salt_lamp": _e("Salt lamp", ["salt lamp", "himalayan salt lamp", "crystal lamp"], .3, b_salt_lamp, "Home",
                    "scatter", "table"),
    "paper_lantern": _e("Paper lantern", ["paper lantern", "chinese lantern", "japanese lantern", "lantern lamp",
                                          "rice paper lamp"], .45, b_paper_lantern, "Home", "near", "floor",
                        ("white", "red", "pink")),
    "neon_heart": _e("Neon heart sign", ["neon heart", "neon sign heart", "heart neon", "neon light"], .6,
                     b_neon_heart, "Home", "wall", "wall", ("pink", "blue", "yellow")),
    "fairy_jar": _e("Jar of fairy lights", ["fairy lights jar", "jar of lights", "firefly jar", "mason jar lights",
                                            "jar of fireflies"], .25, b_fairy_jar, "Home", "scatter", "table"),
    "night_light": _e("Night light", ["night light", "nightlight", "star lamp", "moon lamp"], .2, b_night_light,
                      "Home", "scatter", "table"),
    "terrarium": _e("Terrarium", ["terrarium", "glass terrarium", "succulent terrarium", "bottle garden"], .3,
                    b_terrarium, "Plants", "scatter", "table"),
    "dried_flowers": _e("Dried flowers", ["dried flowers", "pampas grass", "flower vase tall", "dried bouquet"], .9,
                        b_dried_flowers, "Plants", "near"),
    "incense": _e("Incense stick", ["incense", "incense stick", "incense holder", "joss stick"], .3, b_incense,
                  "Home", "scatter", "table"),
    "picture_frame": _e("Picture frame", ["picture frame", "framed photo", "photo frame", "family photo",
                                          "framed picture", "photo of us"], .22, b_picture_frame, "Home", "scatter",
                        "table", ("wood", "black", "gold")),
    "lucky_cat": _e("Lucky cat", ["lucky cat", "maneki neko", "waving cat statue", "beckoning cat"], .25, b_lucky_cat,
                    "Home", "scatter", "table", ("white", "gold", "black")),
    "jewelry_box": _e("Jewelry box", ["jewelry box", "jewellery box", "music box", "trinket box"], .2, b_jewelry_box,
                      "Home", "scatter", "table"),
    "perfume": _e("Perfume bottles", ["perfume", "perfume bottle", "cologne", "fragrance"], .14, b_perfume, "Home",
                  "scatter", "table", ("pink", "gold", "blue")),
    "makeup_bag": _e("Makeup", ["makeup", "make up", "makeup bag", "lipstick", "cosmetics", "makeup kit"], .16,
                     b_makeup_bag, "Home", "scatter", "table"),
    "hair_dryer": _e("Hair dryer", ["hair dryer", "hairdryer", "blow dryer"], .25, b_hair_dryer, "Bathroom",
                     "scatter", "table", ("pink", "black", "white"), ("salon chair",)),
    "bathroom_scale": _e("Bathroom scale", ["bathroom scale", "weighing scale", "scale"], .06, b_bathroom_scale,
                         "Bathroom", "scatter", "floor", (), ("fish", "dragon", "kitchen", "music", "map", "model")),
    "plunger": _e("Plunger", ["plunger", "toilet plunger"], .45, b_plunger, "Bathroom", "scatter"),
    "toilet_brush": _e("Toilet brush", ["toilet brush"], .4, b_toilet_brush, "Bathroom", "scatter"),
    "bath_mat": _e("Bath mat", ["bath mat", "bathmat", "shower mat"], .02, b_bath_mat, "Bathroom", "scatter", "floor",
                   ("pink", "blue", "green")),
    "soap_dispenser": _e("Soap dispenser", ["soap dispenser", "hand soap", "soap pump"], .2, b_soap_dispenser,
                         "Bathroom", "scatter", "table", (), ("opera", "bubble", "box")),
    "toothbrush_cup": _e("Toothbrushes in a cup", ["toothbrush", "toothbrushes", "toothpaste", "toothbrush cup"],
                         .22, b_toothbrush_cup, "Bathroom", "scatter", "table"),
    "bathrobe": _e("Bathrobe on a hook", ["bathrobe", "robe", "dressing gown"], 1.15, b_bathrobe, "Bathroom", "wall",
                   "wall", ("pink", "blue", "white"), ("wizard", "judge")),
    "slippers": _e("Slippers", ["slippers", "fluffy slippers", "house shoes"], .1, b_slippers, "Clothes", "scatter",
                   "floor", ("pink", "blue", "grey"), ("glass", "ruby")),
    "sock_pile": _e("Pile of socks", ["socks", "pile of socks", "odd socks", "sock"], .1, b_sock_pile, "Clothes",
                    "scatter", "floor", (), ("puppet", "stocking")),
    "folded_clothes": _e("Folded clothes", ["folded clothes", "stack of clothes", "folded shirts", "laundry pile"],
                         .4, b_folded_clothes, "Clothes", "scatter", "table"),
    "clothes_pile": _e("Pile of clothes", ["pile of clothes", "clothes on the floor", "messy clothes", "clothes",
                                           "laundry mountain", "clothes chair"], .4, b_clothes_pile, "Clothes",
                       "scatter", "floor", (), ("rack", "rail", "hanger", "shop", "store", "line", "peg")),
    "sewing_machine": _e("Sewing machine", ["sewing machine", "sewing"], .35, b_sewing_machine, "Home", "scatter",
                         "table"),
    "yarn_basket": _e("Basket of yarn", ["yarn", "ball of yarn", "knitting", "yarn basket", "wool", "balls of wool"],
                      .35, b_yarn_basket, "Home", "scatter", "floor", (), ("steel wool", "sheep")),
    "moving_boxes": _e("Moving boxes", ["moving boxes", "stack of boxes", "boxes", "packed boxes", "pile of boxes"],
                       1.2, b_moving_boxes, "Home", "near", "floor", (), ("pizza", "gift", "music", "lunch")),
    "storage_bin": _e("Storage bin", ["storage bin", "plastic tub", "storage box", "toy bin"], .45, b_storage_bin,
                      "Home", "scatter", "floor", ("clear", "blue", "grey")),
    "broom": _e("Broom", ["broom", "sweeping brush", "household broom"], 1.3, b_broom, "Home", "scatter", "floor", (),
                ("witch", "flying", "magic", "quidditch")),
    "mop_bucket": _e("Mop and bucket", ["mop", "mop bucket", "mop and bucket", "cleaning bucket", "mopping"], 1.2,
                     b_mop_bucket, "Home", "scatter", "floor"),
    "trash_bag": _e("Trash bag", ["trash bag", "garbage bag", "bin bag", "rubbish bag", "bag of trash"], .7,
                    b_trash_bag, "Home", "scatter", "floor", ("black", "white", "green")),
    "fire_extinguisher": _e("Fire extinguisher", ["fire extinguisher", "extinguisher"], .6, b_fire_extinguisher,
                            "Home", "scatter", "floor"),
    "dog_bed": _e("Dog bed", ["dog bed", "pet bed", "dog basket"], .25, b_dog_bed, "Pets", "scatter", "floor",
                  ("brown", "blue", "grey")),
    "dog_house": _e("Dog house", ["dog house", "doghouse", "kennel"], 1.2, b_dog_house, "Pets", "near", "floor",
                    ("red", "blue", "white")),
    "litter_box": _e("Litter box", ["litter box", "litter tray", "cat litter"], .2, b_litter_box, "Pets", "scatter",
                     "floor"),
    "scratching_post": _e("Scratching post", ["scratching post", "cat scratcher", "scratch post"], .9,
                          b_scratching_post, "Pets", "near"),
    "bird_cage": _e("Bird cage", ["bird cage", "birdcage", "parrot cage", "cage with a bird"], .6, b_bird_cage, "Pets",
                    "scatter", "table"),
    "hamster_cage": _e("Hamster cage", ["hamster cage", "hamster", "guinea pig cage", "pet cage", "hamster wheel"],
                       .3, b_hamster_cage, "Pets", "scatter", "table"),
    "pet_carrier": _e("Pet carrier", ["pet carrier", "cat carrier", "animal carrier", "pet crate"], .5, b_pet_carrier,
                      "Pets", "scatter", "floor"),
    "fish_bowl": _e("Goldfish bowl", ["fish bowl", "fishbowl", "goldfish bowl", "goldfish in a bowl"], .3, b_fish_bowl,
                    "Pets", "scatter", "table"),
    "pet_food_bag": _e("Bag of pet food", ["pet food", "dog food", "cat food", "bag of dog food", "kibble"], .5,
                       b_pet_food_bag, "Pets", "scatter", "floor", (), ("bowl",)),
    "high_chair": _e("High chair", ["high chair", "highchair", "baby chair", "booster seat"], 1.2, b_high_chair,
                     "Toys", "near"),
    "stroller": _e("Baby stroller", ["stroller", "pram", "baby stroller", "buggy", "pushchair", "baby carriage"], 1.1,
                   b_stroller, "Toys", "near", "floor", ("pink", "blue", "grey")),
    "toy_chest": _e("Toy chest", ["toy chest", "toy box", "toybox", "chest of toys"], .65, b_toy_chest, "Toys", "near",
                    "floor", ("wood", "red", "blue")),
    "dollhouse": _e("Dollhouse", ["dollhouse", "doll house", "dolls house", "toy house"], .9, b_dollhouse, "Toys",
                    "near"),
    "toy_train": _e("Toy train", ["toy train", "train set", "model train", "wooden train"], .25, b_toy_train, "Toys",
                    "scatter", "floor"),
    "toy_car": _e("Toy car", ["toy car", "remote control car", "rc car", "matchbox car", "race car toy"], .12,
                  b_toy_car, "Toys", "scatter", "floor", ("red", "blue", "yellow")),
    "play_tent": _e("Play tent", ["play tent", "teepee", "kids tent", "tipi", "blanket fort", "pillow fort", "fort"],
                    1.5, b_play_tent, "Toys", "near", "floor", ("pink", "blue", "white"), ("sand", "snow", "stone")),
    "kids_table": _e("Kids' table", ["kids table", "children's table", "little table", "kids' table"], .5,
                     b_kids_table, "Toys", "near"),
    "baby_bottle": _e("Baby bottle", ["baby bottle", "milk bottle for baby", "feeding bottle"], .2, b_baby_bottle,
                      "Toys", "scatter", "table"),
    "jack_in_box": _e("Jack in the box", ["jack in the box", "jack-in-the-box", "pop up toy"], .45, b_jack_in_box,
                      "Toys", "scatter", "table"),
    "spinning_top": _e("Spinning top", ["spinning top", "top toy", "beyblade", "dreidel"], .2, b_spinning_top, "Toys",
                       "scatter", "table", ("red", "blue", "green")),
    "doll": _e("Doll", ["doll", "baby doll", "rag doll", "dolls"], .35, b_doll, "Toys", "scatter", "table",
               ("pink", "blue", "yellow"), ("house", "voodoo", "russian", "nesting", "paper")),
    "plush_bunny": _e("Bunny plushie", ["bunny plush", "plush bunny", "stuffed bunny", "bunny plushie", "toy rabbit",
                                        "stuffed rabbit"], .4, _plush(P["white"], P["pink_l"], EARS["bunny"]), "Toys",
                      "scatter", "table"),
    "plush_cat": _e("Cat plushie", ["cat plush", "plush cat", "stuffed cat", "cat plushie", "kitty plushie",
                                    "toy cat"], .35, _plush(P["lilac"], P["cream"], EARS["cat"]), "Toys", "scatter",
                    "table"),
    "plush_dino": _e("Dino plushie", ["dino plush", "plush dinosaur", "stuffed dinosaur", "dino plushie",
                                      "toy dinosaur", "dinosaur plushie"], .35, _plush(P["green"], "#c8e8a0",
                                                                                      EARS["dino"]), "Toys",
                     "scatter", "table"),
    "bed_tray": _e("Breakfast tray", ["breakfast in bed", "bed tray", "breakfast tray", "tray"], .25,
                   lambda v: [box(0, 0, .2, .7, .45, .04, P["white"], main=True)] +
                   [box(x, y, .1, .04, .04, .2, P["white"]) for x in (-.3, .3) for y in (-.18, .18)] +
                   [cyl(-.15, 0, .26, .3, .3, .02, P["white"]), sph(-.15, 0, .28, .1, .1, .04, P["yellow"]),
                    cyl(.18, 0, .28, .14, .14, .14, P["pink"]), box(.05, .15, .24, .12, .06, .06, P["tan"])],
                   "Home", "scatter", "table", (), ("ice", "paint", "tea")),
    "space_heater": _e("Space heater", ["space heater", "heater", "electric heater", "fan heater"], .5,
                       lambda v: [box(0, 0, .25, .4, .2, .5, P["white"], main=True),
                                  box(0, -.102, .28, .3, .01, .34, P["orange"], glow=True)] +
                       [box(0, -.105, .15 + k * .08, .3, .01, .015, P["dark"]) for k in range(4)],
                       "Home", "scatter", "floor", (), ("water",)),
    "humidifier": _e("Humidifier", ["humidifier", "diffuser", "oil diffuser", "aroma diffuser"], .25,
                     lambda v: [cone(0, 0, .1, .3, .3, .2, P["white"], main=True),
                                sph(0, 0, .24, .26, .26, .14, P["white"]),
                                sph(0, 0, .42, .2, .2, .2, "#e8f4ff"), sph(.04, 0, .6, .14, .14, .16, "#f2f8ff")],
                     "Home", "scatter", "table"),
    "drying_rack": _e("Clothes drying rack", ["drying rack", "clothes horse", "airer", "laundry rack",
                                              "washing line"], 1.0,
                      lambda v: [box(x, 0, .5, .04, .5, 1.0, P["metal"]) for x in (-.6, .6)] +
                      [cyl(0, 0, .7 + k * .12, .02, .02, 1.2, P["metal"], rot=(0, 90, 0)) for k in range(3)] +
                      [box(-.25, 0, .6, .3, .02, .3, P["pink"], main=True), box(.2, 0, .65, .35, .02, .25, P["sky"]),
                       box(-.02, 0, .75, .14, .02, .12, P["yellow"])], "Home", "near"),
}

import stock_props as _stock  # noqa: E402
_stock.add_more(MORE, __name__)
