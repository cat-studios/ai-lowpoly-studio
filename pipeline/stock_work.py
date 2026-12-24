"""Stock props, part 9: office, school, tech, art, shops, bank, salon, medical, police, post, court, newsroom, airport
(2026-12-08, the 1,000-prop round). Rules: stock_props.py's docstring. Loaded by stock_props._merge_more.
"""
from stock_props import P, _e, box, cone, cyl, pyr, rock, sph  # noqa: F401


def _c(v, opts, default):
    return opts.get(v, default)


def _legs(w, d, h, c, t=.06):
    return [box(x, y, h / 2, t, t, h, c) for x in (-w / 2 + t, w / 2 - t) for y in (-d / 2 + t, d / 2 - t)]


# --------------------------------------------------------------------------- office
def b_stapler(v):
    c = _c(v, {"black": P["black"], "blue": P["blue"]}, P["red"])
    return [box(0, 0, .03, .5, .14, .06, P["dark"]), box(.02, 0, .12, .48, .12, .08, c, main=True, rot=(0, -6, 0))]


def b_tape_dispenser(v):
    return [box(0, 0, .08, .4, .16, .16, P["black"], main=True), cyl(-.05, 0, .2, .2, .2, .08, P["glass"],
                                                                     rot=(90, 0, 0)),
            box(.18, 0, .18, .06, .1, .04, P["metal"])]


def b_paper_stack(v):
    return [box(0, 0, .1, .6, .45, .2, P["white"], main=True), box(.04, 0, .22, .6, .45, .04, P["paper"],
                                                                   rot=(0, 0, 8)),
            box(-.02, 0, .25, .6, .45, .02, P["white"], rot=(0, 0, -5))]


def b_note(v):
    rows = (.42, .5, .3, .46, .38, .2)                       # lines of writing, seen from the front
    return [box(0, 0, .4, .6, .02, .8, P["paper"], main=True)] + [box((w - .5) / 2, -.014, .68 - k * .1, w, .006, .03, P["dark"])
                                                                  for k, w in enumerate(rows)]


def b_newspaper(v):
    out = [box(0, 0, .4, .62, .03, .8, P["white"], main=True), box(0, -.018, .72, .5, .006, .08, P["black"]),
           box(-.13, -.018, .5, .24, .006, .22, P["grey"])]
    out += [box(.13, -.018, .59 - k * .06, .22, .006, .02, P["grey_d"]) for k in range(4)]
    return out + [box(x, -.018, .3 - k * .06, .22, .006, .02, P["grey_d"]) for x in (-.13, .13) for k in range(4)]


def b_clipboard(v):
    return [box(0, 0, .3, .45, .03, .6, P["wood"], main=True), box(0, -.02, .26, .38, .01, .48, P["white"]),
            box(0, -.025, .58, .2, .03, .08, P["metal"])] + [box(0, -.026, .45 - k * .08, .3, .005, .02, P["grey"])
                                                              for k in range(4)]


def b_notebook(v):
    c = _c(v, {"blue": P["blue"], "green": P["green"], "black": P["black"]}, P["red"])
    return [box(0, 0, .02, .45, .6, .04, c, main=True), box(.02, 0, .02, .43, .58, .035, P["white"]),
            box(0, 0, .045, .45, .04, .005, P["white"])]


def b_pencil_cup(v):
    out = [cyl(0, 0, .15, .26, .26, .3, P["dark"], main=True)]
    cols = [P["yellow"], P["red"], P["blue"], P["green"]]
    out += [cyl(-.06 + k * .04, (k % 2) * .04, .4, .03, .03, .3, cols[k], rot=(0, -12 + k * 8, 0)) for k in range(4)]
    return out


def b_scissors(v):
    c = _c(v, {"blue": P["blue"], "black": P["black"]}, P["red"])
    return [box(.15, 0, .02, .4, .06, .02, P["metal"], rot=(0, 0, 8)), box(.15, 0, .02, .4, .06, .02, P["metal"],
                                                                         rot=(0, 0, -8)),
            cyl(-.12, -.07, .02, .14, .14, .04, c, main=True), cyl(-.12, .07, .02, .14, .14, .04, c)]


def b_calculator(v):
    out = [box(0, 0, .03, .4, .6, .06, P["dark"], main=True), box(0, .18, .065, .3, .14, .01, "#a8c890")]
    out += [box(-.11 + (k % 4) * .075, -.18 + (k // 4) * .08, .065, .05, .05, .01, P["grey"]) for k in range(16)]
    return out


def b_sticky_notes(v):
    cols = [P["yellow"], P["pink_l"], P["sky"], "#c8f0a0", P["yellow"], P["orange"]]
    return [box(-.25 + (k % 3) * .25, 0, (k // 3) * .25, .2, .01, .2, cols[k], rot=(0, (k % 2) * 8 - 4, 0),
                main=(k == 0)) for k in range(6)]


def b_cork_board(v):
    out = [box(0, 0, 0, 1.2, .04, .8, P["wood"]), box(0, -.021, 0, 1.12, .005, .72, P["tan"], main=True)]
    cols = [P["white"], P["yellow"], P["sky"], P["pink_l"], P["white"]]
    out += [box(-.4 + k * .2, -.025, (k % 2) * .2 - .05, .18, .005, .22, cols[k], rot=(0, (k % 3 - 1) * 6, 0))
            for k in range(5)]
    return out + [sph(-.4 + k * .2, -.03, (k % 2) * .2 + .05, .03, .02, .03, P["red"]) for k in range(5)]


def b_wall_calendar(v):
    out = [box(0, 0, 0, .5, .02, .7, P["white"], main=True), box(0, -.012, .22, .46, .005, .22, P["sky"])]
    out += [box(-.18 + (k % 5) * .09, -.012, -.02 - (k // 5) * .08, .07, .005, .06, P["grey"]) for k in range(20)]
    return out + [box(.09, -.014, -.1, .07, .005, .06, P["red"])]


def b_certificate(v):
    return [box(0, 0, 0, .6, .03, .45, P["gold"], main=True), box(0, -.016, 0, .54, .005, .39, P["cream"]),
            box(0, -.018, .1, .3, .005, .04, P["dark"]), cyl(.15, -.02, -.1, .1, .1, .01, P["red"], rot=(90, 0, 0))]


def b_file_boxes(v):
    return [box(-.25, 0, .15, .4, .5, .3, P["white"], main=True), box(.2, 0, .15, .4, .5, .3, P["white"]),
            box(0, 0, .45, .4, .5, .3, P["white"], rot=(0, 0, 5)), box(-.25, -.252, .2, .2, .005, .06, P["blue"]),
            box(.2, -.252, .2, .2, .005, .06, P["red"])]


def b_shredder(v):
    return [box(0, 0, .3, .4, .3, .6, P["dark"], main=True), box(0, 0, .65, .42, .32, .1, P["black"]),
            box(0, 0, .72, .3, .04, .1, P["white"], rot=(-10, 0, 0)), box(0, -.152, .3, .3, .01, .3, P["grey_d"])]


def b_safe(v):
    return [box(0, 0, .4, .7, .7, .8, P["grey_d"], main=True), box(0, -.352, .4, .6, .01, .7, P["grey"]),
            cyl(0, -.37, .45, .2, .2, .04, P["metal"], rot=(90, 0, 0)), box(.2, -.37, .3, .04, .04, .16, P["metal"])]


def b_conference_table(v):
    out = [box(0, 0, .74, 2.6, 1.1, .06, P["wood_d"], main=True), box(-.8, 0, .36, .14, .6, .72, P["dark"]),
           box(.8, 0, .36, .14, .6, .72, P["dark"])]
    for x in (-.9, 0, .9):
        out += [box(x, -.85, .5, .5, .5, .1, P["black"]), box(x, -1.08, .8, .5, .06, .55, P["black"]),
                box(x, .85, .5, .5, .5, .1, P["black"]), box(x, 1.08, .8, .5, .06, .55, P["black"])]
    return out + [box(-.5, 0, .78, .3, .22, .02, P["white"]), cyl(.4, 0, .82, .08, .08, .12, P["white"])]


def b_drip_coffee(v):
    return [box(0, .06, .3, .4, .2, .6, P["black"], main=True), box(0, -.05, .55, .4, .4, .1, P["black"]),
            cyl(0, -.08, .17, .26, .26, .3, P["glass"]), cyl(0, -.08, .12, .24, .24, .18, P["choc"]),
            box(0, -.08, .02, .38, .36, .04, P["dark"])]


def b_desk_phone(v):
    out = [box(0, 0, .05, .4, .4, .1, P["dark"], main=True), box(-.12, 0, .14, .1, .36, .08, P["black"]),
           box(.08, -.05, .11, .2, .14, .01, "#a8c890")]
    return out + [box(.02 + (k % 3) * .06, .08 + (k // 3) * .05, .105, .04, .03, .01, P["grey"]) for k in range(6)]


def b_briefcase(v):
    c = _c(v, {"black": P["black"], "tan": P["tan_d"]}, P["brown"])
    return [box(0, 0, .25, .6, .16, .45, c, main=True), box(0, 0, .52, .2, .05, .08, c),
            box(-.15, -.081, .4, .06, .005, .04, P["gold"]), box(.15, -.081, .4, .06, .005, .04, P["gold"])]


def b_world_map(v):
    return [box(0, 0, 0, 1.4, .03, .85, "#8fcbea", main=True), rock(-.35, -.02, .1, .35, .01, .35, P["green"]),
            rock(-.3, -.02, -.22, .2, .01, .3, P["green"]), rock(.1, -.02, .1, .3, .01, .25, P["green"]),
            rock(.1, -.02, -.15, .2, .01, .3, P["tan"]), rock(.42, -.02, .12, .4, .01, .3, P["green"]),
            rock(.45, -.02, -.25, .2, .01, .14, P["tan"]), box(0, -.01, 0, 1.46, .02, .9, P["wood"])]


def b_alphabet_poster(v):
    out = [box(0, 0, 0, 1.0, .02, .6, P["white"], main=True)]
    cols = [P["red"], P["orange"], P["yellow"], P["green"], P["blue"], P["purple"]]
    out += [box(-.38 + (k % 6) * .15, -.012, .15 - (k // 6) * .17, .11, .005, .13, cols[(k + k // 6) % 6])
            for k in range(18)]
    return out


def b_abacus(v):
    out = [box(-.4, 0, .3, .05, .1, .6, P["wood"]), box(.4, 0, .3, .05, .1, .6, P["wood"]),
           box(0, 0, .02, .9, .12, .04, P["wood"], main=True), box(0, 0, .6, .9, .12, .04, P["wood"])]
    cols = [P["red"], P["yellow"], P["green"], P["blue"], P["orange"]]
    for r in range(5):
        out.append(cyl(0, 0, .1 + r * .1, .015, .015, .8, P["metal"], rot=(0, 90, 0)))
        out += [sph(-.3 + k * .07 + (r % 2) * .2, 0, .1 + r * .1, .06, .06, .06, cols[r]) for k in range(4)]
    return out


def b_crayons(v):
    out = [box(0, 0, .15, .4, .12, .3, P["yellow"], main=True), box(0, -.061, .12, .3, .005, .1, P["green"])]
    cols = [P["red"], P["blue"], P["green"], P["purple"], P["orange"], P["pink"]]
    out += [cyl(-.15 + k * .06, 0, .35, .04, .04, .14, cols[k]) for k in range(6)]
    out += [cone(-.15 + k * .06, 0, .45, .04, .04, .06, cols[k]) for k in range(6)]
    return out


def b_lunchbox(v):
    c = _c(v, {"blue": P["blue"], "pink": P["pink"]}, P["red"])
    return [box(0, 0, .15, .5, .2, .3, c, main=True), box(0, 0, .35, .2, .05, .08, P["dark"]),
            box(0, -.101, .15, .3, .005, .16, P["yellow"])]


def b_pencil_case(v):
    c = _c(v, {"blue": P["sky"], "green": P["green"]}, P["purple"])
    return [cyl(0, 0, .06, .14, .14, .5, c, rot=(0, 90, 0), main=True), box(0, 0, .13, .45, .02, .01, P["metal"]),
            sph(.22, 0, .13, .04, .04, .04, P["gold"])]


def b_school_bell(v):
    return [box(0, .04, 0, .3, .02, .3, P["grey"]), sph(0, -.05, 0, .24, .14, .24, P["red"], main=True),
            sph(0, -.13, 0, .04, .02, .04, P["metal"])]


# --------------------------------------------------------------------------- tech
def b_tablet(v):
    return [box(0, 0, .3, .5, .03, .7, P["black"], main=True), box(0, -.016, .3, .44, .005, .6, P["screen"],
                                                                   glow=True),
            box(0, .1, .1, .3, .2, .03, P["dark"], rot=(-60, 0, 0))]


def b_vr_headset(v):
    c = _c(v, {"black": P["black"]}, P["white"])
    return [box(0, 0, .12, .5, .3, .24, c, main=True), box(0, -.152, .12, .44, .01, .18, P["dark"]),
            box(0, .18, .12, .4, .06, .08, P["dark"])]


def b_drone(v):
    out = [box(0, 0, .1, .3, .3, .12, P["white"], main=True), sph(0, -.15, .08, .1, .06, .08, P["dark"])]
    for sx, sy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
        out += [box(sx * .2, sy * .2, .12, .3, .04, .03, P["grey_d"], rot=(0, 0, 45 * sx * sy)),
                cyl(sx * .32, sy * .32, .16, .28, .28, .01, P["grey"]), cyl(sx * .32, sy * .32, .14, .04, .04, .06,
                                                                          P["dark"])]
    return out + [sph(0, -.16, .12, .03, .02, .03, P["red"], glow=True)]


def b_robot_vacuum(v):
    return [cyl(0, 0, .05, .7, .7, .1, P["white"], main=True), cyl(0, 0, .105, .5, .5, .01, P["dark"]),
            sph(0, -.25, .11, .06, .04, .02, P["green"], glow=True)]


def b_smart_speaker(v):
    c = _c(v, {"white": P["white"], "grey": P["grey"]}, P["dark"])
    return [cyl(0, 0, .2, .3, .3, .4, c, main=True), cyl(0, 0, .41, .26, .26, .02, "#3ff0ff", glow=True)]


def b_router(v):
    return [box(0, 0, .04, .5, .3, .08, P["white"], main=True), box(-.18, .12, .3, .03, .03, .5, P["dark"]),
            box(.18, .12, .3, .03, .03, .5, P["dark"])] + \
        [sph(-.15 + k * .1, -.152, .05, .03, .01, .03, P["green"], glow=True) for k in range(4)]


def b_ring_light(v):
    return [cyl(0, 0, .02, .5, .5, .04, P["black"]), cyl(0, 0, .8, .04, .04, 1.5, P["black"]),
            cyl(0, 0, 1.7, .7, .7, .06, P["white"], rot=(90, 0, 0), glow=True, main=True),
            cyl(0, -.01, 1.7, .5, .5, .07, P["dark"], rot=(90, 0, 0)), box(0, -.03, 1.7, .12, .02, .22, P["black"])]


def b_camera_tripod(v):
    return [cyl(-.15, 0, .5, .03, .03, 1.0, P["black"], rot=(0, -12, 0)), cyl(.15, 0, .5, .03, .03, 1.0, P["black"],
                                                                         rot=(0, 12, 0)),
            cyl(0, .15, .5, .03, .03, 1.0, P["black"], rot=(12, 0, 0)), box(0, 0, 1.08, .3, .18, .2, P["dark"],
                                                                          main=True),
            cyl(0, -.15, 1.08, .14, .14, .14, P["black"], rot=(90, 0, 0)), cyl(0, -.22, 1.08, .1, .1, .01,
                                                                              "#3a5a8a", rot=(90, 0, 0))]


def b_podcast_mic(v):
    return [cyl(0, 0, .02, .3, .3, .04, P["black"]), cyl(0, 0, .2, .03, .03, .36, P["black"]),
            cyl(0, 0, .5, .2, .2, .3, P["dark"], main=True), sph(0, 0, .67, .2, .2, .1, P["grey"]),
            cyl(0, -.12, .5, .3, .3, .01, P["black"], rot=(90, 0, 0))]


def b_handheld(v):
    c = _c(v, {"grey": P["grey"], "red": P["red"]}, P["purple"])
    return [box(0, 0, .02, .7, .3, .04, c, main=True), box(0, -.0, .045, .32, .22, .01, P["screen"], glow=True),
            cyl(-.26, 0, .045, .08, .08, .02, P["dark"]), sph(.24, -.03, .045, .05, .05, .02, P["red"]),
            sph(.3, .03, .045, .05, .05, .02, P["yellow"])]


def b_pc_tower(v):
    return [box(0, 0, .45, .25, .5, .9, P["black"], main=True), box(-.126, 0, .5, .005, .4, .7, P["glass"]),
            cyl(-.13, 0, .7, .14, .14, .01, "#ff4fd8", glow=True, rot=(0, 90, 0)),
            cyl(-.13, 0, .4, .14, .14, .01, "#3ff0ff", glow=True, rot=(0, 90, 0)),
            box(0, -.252, .85, .1, .005, .03, P["screen"], glow=True)]


def b_retro_computer(v):
    return [box(0, .05, .35, .6, .55, .5, P["cream"], main=True), box(0, -.23, .4, .42, .01, .32, "#3a6a4a",
                                                                      glow=True),
            box(0, -.1, .05, .7, .5, .1, P["cream"]), box(0, -.5, .03, .6, .2, .05, P["cream"]),
            box(.2, -.22, .14, .14, .01, .02, P["dark"])]


def b_printer_3d(v):
    return [box(0, 0, .03, .6, .6, .06, P["black"]), box(-.28, 0, .4, .04, .04, .8, P["black"]),
            box(.28, 0, .4, .04, .04, .8, P["black"]), box(0, 0, .78, .6, .06, .06, P["black"], main=True),
            box(0, 0, .6, .12, .1, .12, P["orange"]), box(0, 0, .1, .4, .4, .02, P["grey_d"]),
            pyr(0, 0, .2, .2, .2, .18, "#3ff0ff")]


def b_power_strip(v):
    out = [box(0, 0, .03, .7, .14, .06, P["white"], main=True), sph(-.3, 0, .065, .04, .03, .02, P["red"], glow=True)]
    return out + [box(-.15 + k * .14, 0, .065, .08, .08, .01, P["grey"]) for k in range(4)]


# --------------------------------------------------------------------------- art
def b_easel(v):
    designs = {"sunset": (P["orange"], P["yellow"]), "ocean": (P["blue"], P["sky"])}
    a, b2 = designs.get(v, (P["green"], P["sky"]))
    return [box(-.3, .05, .8, .05, .05, 1.65, P["wood"], rot=(0, 10, 0)), box(.3, .05, .8, .05, .05, 1.65, P["wood"],
                                                                             rot=(0, -10, 0)),
            box(0, .35, .75, .05, .05, 1.5, P["wood"], rot=(-20, 0, 0)), box(0, -.02, .7, .7, .06, .04, P["wood"]),
            box(0, -.02, 1.05, .7, .04, .66, P["white"], main=True), box(0, -.045, .92, .66, .005, .34, a),
            box(0, -.045, 1.22, .66, .005, .3, b2), sph(.15, -.05, 1.2, .14, .005, .14, P["yellow"])]


def b_paint_palette(v):
    out = [cyl(0, 0, .02, .7, .5, .04, P["wood"], main=True), cyl(-.2, .08, .025, .12, .12, .05, P["wood_d"])]
    cols = [P["red"], P["yellow"], P["blue"], P["green"], P["white"], P["purple"]]
    out += [sph(.05 + (k % 3) * .1, -.1 + (k // 3) * .14, .05, .08, .08, .04, cols[k]) for k in range(6)]
    return out + [cyl(.05, .18, .04, .02, .02, .5, P["wood"], rot=(0, 80, 20))]


def b_paint_cans(v):
    cols = [P["red"], P["blue"], P["yellow"]]
    out = []
    for k, (x, y) in enumerate(((-.2, 0), (.2, 0), (0, .25))):
        out += [cyl(x, y, .15, .3, .3, .3, P["metal"], main=(k == 0)), cyl(x, y, .31, .3, .3, .02, cols[k]),
                cyl(x, y - .14, .2, .2, .02, .12, cols[k], rot=(90, 0, 0))]
    return out + [box(.25, -.25, .02, .3, .08, .03, P["wood"]), box(.4, -.25, .02, .06, .1, .04, cols[0])]


def b_brush_jar(v):
    out = [cyl(0, 0, .12, .24, .24, .24, P["glass"], main=True), cyl(0, 0, .08, .22, .22, .14, "#a8c0d0")]
    out += [cyl(-.05 + k * .05, 0, .38, .03, .03, .4, P["wood"], rot=(0, -10 + k * 10, 0)) for k in range(3)]
    return out + [cone(-.05 + k * .05, 0, .6, .04, .04, .06, (P["red"], P["blue"], P["yellow"])[k]) for k in range(3)]


def b_pottery_wheel(v):
    return [box(0, 0, .25, .7, .7, .5, P["grey_d"], main=True), cyl(0, 0, .52, .5, .5, .05, P["metal"]),
            cyl(0, 0, .65, .26, .26, .22, "#b0704a"), cyl(0, 0, .77, .18, .18, .04, "#8a5038"),
            box(0, -.4, .05, .3, .2, .08, P["black"])]


def b_sketchbook(v):
    return [box(0, 0, .02, .5, .4, .04, P["black"], main=True), box(0, 0, .045, .46, .36, .005, P["white"]),
            sph(-.05, 0, .05, .16, .14, .005, P["grey"]), cyl(.2, -.05, .05, .02, .02, .3, P["yellow"],
                                                             rot=(0, 90, 30))]


def b_spray_cans(v):
    cols = [P["pink"], "#3ff0ff", P["yellow"], P["green"]]
    out = []
    for k in range(4):
        x = -.24 + k * .16
        out += [cyl(x, (k % 2) * .1, .2, .13, .13, .4, cols[k], main=(k == 0)),
                cone(x, (k % 2) * .1, .43, .13, .13, .06, P["metal"]), cyl(x, (k % 2) * .1, .48, .05, .05, .05,
                                                                          P["white"])]
    return out


def b_drafting_table(v):
    return [box(0, 0, .9, 1.2, .8, .04, P["white"], main=True, rot=(-25, 0, 0)),
            box(0, -.02, .93, 1.0, .6, .01, P["sky"], rot=(-25, 0, 0)),
            box(-.5, 0, .4, .06, .5, .8, P["metal"]), box(.5, 0, .4, .06, .5, .8, P["metal"]),
            box(0, -.3, .98, .8, .04, .03, P["metal"], rot=(-25, 0, 0)), box(.4, .3, 1.15, .05, .05, .5, P["dark"],
                                                                           rot=(0, 30, 0))]


# --------------------------------------------------------------------------- shops, bank
def b_mannequin(v):
    c = _c(v, {"red": P["red"], "blue": P["blue"], "black": P["black"]}, P["pink"])
    return [cyl(0, 0, .03, .4, .4, .06, P["dark"]), cyl(0, 0, .45, .04, .04, .8, P["metal"]),
            cone(0, 0, 1.05, .6, .4, .7, c, main=True), box(0, 0, 1.4, .4, .26, .3, P["cream"]),
            cyl(0, 0, 1.6, .1, .1, .12, P["cream"]), sph(0, 0, 1.75, .22, .24, .26, P["cream"])]


def b_display_table(v):
    out = [box(0, 0, .45, 1.4, .8, .9, P["white"], main=True), box(0, 0, .91, 1.42, .82, .03, P["wood"])]
    cols = [P["blue"], P["pink"], P["yellow"], P["green"], P["red"], P["sky"]]
    out += [box(-.5 + k * .2, -.1 + (k % 2) * .2, .96 + (k % 3) * .02, .18, .3, .06, cols[k]) for k in range(6)]
    return out


def b_shopping_bags(v):
    cols = [P["pink"], P["white"], P["black"]]
    out = []
    for k in range(3):
        x = -.3 + k * .3
        out += [box(x, (k % 2) * .1, .25, .3, .14, .5, cols[k], main=(k == 0)),
                box(x, (k % 2) * .1, .55, .14, .02, .1, P["dark"]),
                box(x, (k % 2) * .1 - .072, .28, .14, .005, .1, P["gold"])]
    return out


def b_hand_truck(v):
    return [box(0, .05, .7, .5, .05, 1.3, P["red"], main=True), box(0, -.12, .04, .5, .3, .04, P["metal"]),
            cyl(-.28, .1, .12, .24, .24, .08, P["black"], rot=(0, 90, 0)), cyl(.28, .1, .12, .24, .24, .08, P["black"],
                                                                                rot=(0, 90, 0)),
            box(0, -.15, .3, .5, .4, .4, P["tan"]), box(0, -.15, .65, .45, .36, .3, P["tan"])]


def b_pallet(v):
    out = [box(0, 0, .12, 1.2, 1.0, .04, P["tan"], main=True)]
    out += [box(0, y, .05, 1.2, .14, .1, P["tan_d"]) for y in (-.4, 0, .4)]
    return out + [box(-.45 + k * .3, 0, .145, .2, 1.0, .01, P["tan"]) for k in range(4)]


def b_jewelry_display(v):
    out = [box(0, 0, .45, 1.4, .6, .9, P["white"], main=True), box(0, 0, .92, 1.4, .6, .04, "#3a2a5a"),
           box(0, -.302, .5, 1.3, .01, .6, P["glass"])]
    cols = [P["gold"], P["sky"], P["red"], P["green"], P["gold"]]
    return out + [sph(-.5 + k * .25, 0, .98, .1, .1, .08, cols[k], glow=k % 2 == 1) for k in range(5)]


def b_hat_stand(v):
    cols = [P["red"], P["black"], P["tan"]]
    out = [cyl(0, 0, .02, .4, .4, .04, P["wood_d"]), cyl(0, 0, .8, .05, .05, 1.6, P["wood_d"], main=True)]
    for k, (z, x) in enumerate(((1.6, 0), (1.3, -.2), (1.1, .2))):
        out += [cyl(x, 0, z, .36, .36, .03, cols[k]), cyl(x, 0, z + .08, .22, .22, .16, cols[k])]
    return out


def b_flower_buckets(v):
    out = [box(0, .1, .4, 1.4, .3, .1, P["wood"]), box(0, -.15, .1, 1.4, .3, .1, P["wood"])]
    out += [box(x, .1, .2, .08, .4, .4, P["wood_d"]) for x in (-.65, .65)]
    cols = [P["red"], P["yellow"], P["pink"], P["purple"], P["white"], P["orange"]]
    for k in range(6):
        x, y, z = -.55 + (k % 3) * .55, (.1, -.15)[k // 3], (.55, .25)[k // 3]
        out += [cyl(x, y, z, .26, .26, .26, P["metal"], main=(k == 0)), sph(x, y, z + .25, .3, .3, .2, P["green"]),
                sph(x - .05, y - .05, z + .32, .12, .12, .1, cols[k]), sph(x + .07, y, z + .34, .12, .12, .1, cols[k])]
    return out


def b_tip_jar(v):
    return [cyl(0, 0, .15, .26, .26, .3, P["glass"], main=True), box(0, -.04, .1, .18, .1, .12, "#a8d890"),
            cyl(.03, 0, .06, .1, .1, .04, P["gold"]), box(0, -.132, .22, .2, .005, .08, P["white"])]


def b_vault_door(v):
    out = [box(0, .05, 1.1, 2.4, .1, 2.2, P["grey_d"]), cyl(0, -.05, 1.0, 1.8, 1.8, .3, P["metal"], rot=(90, 0, 0),
                                                             main=True),
           cyl(0, -.21, 1.0, .5, .5, .06, P["grey"], rot=(90, 0, 0))]
    out += [box(0, -.24, 1.0, .9, .06, .06, P["grey_d"], rot=(0, a, 0)) for a in (0, 60, 120)]
    return out


def b_money_bag(v):
    return [sph(0, 0, .25, .5, .45, .5, P["tan"], main=True), cone(0, 0, .55, .18, .18, .15, P["tan"]),
            cyl(0, 0, .5, .2, .2, .03, P["brown"]), box(0, -.23, .26, .16, .005, .2, "#3a8a4a"),
            box(0, -.235, .26, .03, .005, .24, "#3a8a4a")]


def b_teller_counter(v):
    out = [box(0, 0, .55, 2.4, .6, 1.1, P["wood_d"], main=True), box(0, 0, 1.12, 2.4, .65, .04, P["cream"]),
           box(0, 0, 1.55, 2.4, .02, .8, P["glass"])]
    out += [box(x, 0, 1.55, .06, .06, .8, P["gold"]) for x in (-1.2, -.4, .4, 1.2)]
    return out + [box(-.8, -.1, 1.17, .3, .2, .06, P["white"]), box(.8, -.1, 1.17, .3, .2, .06, P["white"])]


# --------------------------------------------------------------------------- salon, medical
def b_barber_chair(v):
    c = _c(v, {"black": P["black"], "white": P["white"]}, P["red"])
    return [cyl(0, 0, .05, .6, .6, .1, P["metal"]), cyl(0, 0, .3, .15, .15, .4, P["metal"]),
            box(0, 0, .55, .6, .55, .15, c, main=True), box(0, .28, 1.0, .55, .1, .8, c),
            box(0, .3, 1.5, .25, .1, .2, c), box(-.33, 0, .75, .08, .5, .06, P["metal"]),
            box(.33, 0, .75, .08, .5, .06, P["metal"]), box(0, -.4, .25, .4, .14, .04, P["metal"], rot=(30, 0, 0))]


def b_barber_pole(v):
    out = [cyl(0, 0, 0, .16, .16, .9, P["white"], main=True), sph(0, 0, .5, .16, .16, .1, P["metal"]),
           sph(0, 0, -.5, .16, .16, .1, P["metal"])]
    out += [box(0, -.08, .35 - k * .2, .16, .01, .05, (P["red"], P["blue"])[k % 2], rot=(0, 30, 0)) for k in range(4)]
    return out


def b_salon_dryer(v):
    return [box(0, 0, .5, .6, .55, .12, P["pink"], main=True), box(0, .25, .8, .6, .08, .6, P["pink"]),
            cyl(0, 0, .25, .15, .15, .4, P["metal"]), sph(0, .1, 1.45, .55, .55, .5, P["white"]),
            cyl(0, .25, 1.2, .05, .05, .4, P["metal"])]


def b_shampoo_sink(v):
    return [box(0, 0, .4, .6, .6, .8, P["black"], main=True), cyl(0, .2, .9, .6, .5, .25, P["white"]),
            box(0, -.6, .45, .55, .6, .12, P["black"]), box(0, -.85, .75, .55, .1, .5, P["black"]),
            cyl(.2, .35, 1.1, .03, .03, .2, P["metal"], rot=(30, 0, 0))]


def b_nail_table(v):
    out = [box(0, 0, .74, 1.0, .5, .05, P["white"], main=True)] + _legs(1.0, .5, .72, P["metal"], .04)
    cols = [P["red"], P["pink"], P["purple"], P["sky"], P["gold"]]
    out += [cyl(-.3 + k * .1, .12, .82, .05, .05, .1, cols[k]) for k in range(5)]
    return out + [box(.15, -.05, .78, .3, .2, .04, P["pink_l"]), box(.32, .1, .85, .12, .1, .16, P["glowy"],
                                                                     glow=True)]


def b_stretcher(v):
    return [box(0, 0, .8, .6, 1.9, .1, P["white"], main=True), box(0, .7, .88, .55, .35, .1, P["white"]),
            box(0, -.1, .87, .58, 1.2, .04, "#8fcbea"), box(0, 0, .45, .3, 1.5, .04, P["metal"])] + \
        [cyl(x, y, .08, .12, .12, .05, P["black"], rot=(0, 90, 0)) for x in (-.22, .22) for y in (-.8, .8)] + \
        [box(x, y, .45, .04, .04, .7, P["metal"]) for x in (-.22, .22) for y in (-.8, .8)]


def b_crutches(v):
    return [box(x, 0, .65, .05, .05, 1.3, P["metal"], main=(x < 0), rot=(0, 4 * (1 if x > 0 else -1), 0))
            for x in (-.12, .12)] + [box(x, 0, 1.32, .08, .2, .06, P["grey"]) for x in (-.12, .12)] + \
        [box(x, 0, .9, .06, .16, .04, P["grey"]) for x in (-.12, .12)]


def b_eye_chart(v):
    out = [box(0, 0, 0, .6, .02, .9, P["white"], main=True), box(0, -.012, .32, .18, .005, .16, P["black"])]
    for r, (n, s) in enumerate(((2, .1), (3, .07), (4, .05), (5, .04), (6, .03))):
        out += [box((k - (n - 1) / 2) * s * 1.4, -.012, .15 - r * .1, s, .005, s, P["black"]) for k in range(n)]
    return out + [box(0, -.012, -.38, .5, .005, .01, P["red"])]


def b_oxygen_tank(v):
    return [cyl(0, 0, .45, .26, .26, .9, "#3a9a5a", main=True), sph(0, 0, .9, .26, .26, .16, "#3a9a5a"),
            cyl(0, 0, 1.0, .08, .08, .1, P["metal"]), box(0, 0, .03, .5, .4, .06, P["metal"]),
            cyl(.15, 0, .95, .03, .03, .3, P["grey"], rot=(0, 60, 0))]


def b_dentist_chair(v):
    c = _c(v, {"teal": P["teal"], "blue": P["sky"]}, "#8ad0c0")
    return [box(0, 0, .2, .6, .8, .4, P["white"]), box(0, -.1, .5, .6, .9, .14, c, main=True),
            box(0, .45, .9, .55, .12, .8, c, rot=(-25, 0, 0)), box(0, .6, 1.35, .3, .14, .2, c),
            box(0, -.65, .4, .5, .4, .1, c, rot=(25, 0, 0)), cyl(.6, .3, 1.0, .05, .05, 2.0, P["white"]),
            box(.3, .3, 1.9, .6, .06, .06, P["white"]), cyl(.05, .3, 1.85, .3, .3, .1, P["white"]),
            cyl(.05, .3, 1.8, .22, .22, .02, P["glowy"], glow=True)]


def b_vet_table(v):
    return [box(0, 0, .85, 1.2, .6, .06, P["metal"], main=True), box(0, 0, .45, .2, .2, .8, P["metal"]),
            box(0, 0, .03, .7, .5, .06, P["grey"]), box(0, 0, .89, 1.0, .5, .01, P["sky"])]


def b_syringe(v):
    return [cyl(0, 0, .2, .14, .14, .4, P["glass"], main=True), cyl(0, 0, .15, .1, .1, .26, "#a8e8ff"),
            cyl(0, 0, .5, .05, .05, .2, P["white"]), cyl(0, 0, .61, .16, .16, .02, P["white"]),
            cyl(0, 0, -.08, .02, .02, .16, P["metal"]), box(0, 0, .4, .3, .04, .03, P["white"])]


def b_stethoscope(v):
    return [cyl(0, 0, .02, .5, .5, .03, P["black"], main=True), cyl(.28, -.12, .03, .14, .14, .06, P["metal"]),
            cyl(-.1, .2, .05, .04, .04, .2, P["metal"], rot=(0, 90, 30)), cyl(.1, .2, .05, .04, .04, .2, P["metal"],
                                                                            rot=(0, 90, -30))]


# --------------------------------------------------------------------------- police, post, court, newsroom, airport
def b_jail_bars(v):
    out = [box(0, 0, 2.1, 2.4, .1, .1, P["grey_d"], main=True), box(0, 0, .05, 2.4, .1, .1, P["grey_d"])]
    out += [cyl(-1.1 + k * .22, 0, 1.08, .05, .05, 2.0, P["grey"]) for k in range(11)]
    return out + [box(0, 0, 1.1, 2.4, .08, .06, P["grey_d"])]


def b_evidence_board(v):
    out = b_cork_board(v)
    pts = [(-.4, .15), (.1, .2), (.35, -.1), (-.15, -.15)]
    for (x1, z1), (x2, z2) in zip(pts, pts[1:] + pts[:1]):
        import math
        out.append(box((x1 + x2) / 2, -.03, (z1 + z2) / 2, math.hypot(x2 - x1, z2 - z1), .004, .012, P["red"],
                       rot=(0, -math.degrees(math.atan2(z2 - z1, x2 - x1)), 0)))
    return out


def b_handcuffs(v):
    return [cyl(-.15, 0, .02, .24, .24, .04, P["metal"], main=True), cyl(.15, 0, .02, .24, .24, .04, P["metal"]),
            cyl(-.15, 0, .03, .16, .16, .05, P["dark"]), cyl(.15, 0, .03, .16, .16, .05, P["dark"]),
            box(0, 0, .02, .12, .03, .03, P["grey"])]


def b_height_chart(v):
    out = [box(0, 0, 0, 1.4, .02, 2.2, P["grey"], main=True)]
    return out + [box(0, -.012, -1.0 + k * .25, 1.4 if k % 2 == 0 else .7, .005, .02, P["dark"]) for k in range(9)]


def b_mail_sorter(v):
    out = [box(0, .1, .9, 1.6, .4, 1.8, P["wood"], main=True)]
    cols = [P["white"], P["paper"], P["sky"], P["pink_l"]]
    for r in range(5):
        for k in range(6):
            x, z = -.65 + k * .26, .25 + r * .33
            out.append(box(x, -.1, z, .22, .02, .28, P["wood_d"]))
            if (r * 6 + k) % 3:
                out.append(box(x, -.11, z - .05, .16, .01, .1, cols[(r + k) % 4]))
    return out


def b_parcel_stack(v):
    return [box(-.2, 0, .2, .6, .5, .4, P["tan"], main=True), box(.3, 0, .15, .4, .4, .3, P["tan"]),
            box(-.1, 0, .55, .5, .4, .3, P["tan"], rot=(0, 0, 10)), box(.25, 0, .4, .3, .3, .2, P["tan_d"]),
            box(-.2, -.252, .25, .6, .005, .06, P["tan_d"]), box(-.1, -.203, .58, .16, .005, .1, P["white"])]


def b_mailbag(v):
    return [cyl(0, 0, .35, .5, .5, .7, P["tan_d"], main=True), cone(0, 0, .78, .4, .4, .16, P["tan_d"]),
            box(0, -.25, .35, .3, .005, .2, P["blue"]), box(-.1, -.1, .9, .2, .14, .1, P["white"], rot=(0, 20, 0)),
            box(.1, -.05, .92, .2, .14, .1, P["paper"], rot=(0, -15, 0))]


def b_judge_bench(v):
    return [box(0, 0, .65, 2.4, .8, 1.3, P["wood_d"], main=True), box(0, -.42, .65, 2.2, .04, 1.1, P["brown"]),
            box(0, 0, 1.32, 2.5, .9, .05, P["wood"]), cyl(0, -.43, .8, .5, .5, .02, P["gold"], rot=(90, 0, 0)),
            box(0, .7, 1.5, .7, .14, 1.4, P["red_d"]), box(0, .5, .9, .6, .5, .1, P["red_d"])]


def b_witness_stand(v):
    return [box(0, 0, .5, 1.0, .8, 1.0, P["wood_d"], main=True), box(0, 0, 1.02, 1.04, .84, .04, P["wood"]),
            box(0, .2, 1.1, .1, .1, .08, P["black"]), cyl(0, .2, 1.3, .03, .03, .35, P["black"], rot=(25, 0, 0)),
            sph(0, .12, 1.45, .07, .07, .07, P["dark"])]


def b_gavel(v):
    return [cyl(0, 0, .03, .3, .3, .06, P["wood_d"]), cyl(.05, 0, .14, .12, .12, .3, P["wood"], rot=(0, 90, 0),
                                                          main=True),
            cyl(.05, 0, .14, .13, .13, .04, P["gold"], rot=(0, 90, 0)), cyl(.18, 0, .3, .04, .04, .4, P["wood"],
                                                                            rot=(0, -40, 0))]


def b_scales_of_justice(v):
    return [cyl(0, 0, .03, .3, .3, .06, P["gold"]), cyl(0, 0, .45, .04, .04, .9, P["gold"], main=True),
            box(0, 0, .9, .9, .03, .03, P["gold"]), cyl(-.4, 0, .55, .3, .3, .03, P["gold"]),
            cyl(.4, 0, .65, .3, .3, .03, P["gold"]), cone(-.4, 0, .72, .3, .3, .35, P["gold"]),
            cone(.4, 0, .78, .3, .3, .25, P["gold"])]


def b_news_desk(v):
    c = _c(v, {"red": P["red"], "blue": P["blue_d"]}, P["navy"])
    return [box(0, 0, .5, 2.4, .7, 1.0, c, main=True), box(0, -.36, .55, 2.2, .01, .3, "#3ff0ff", glow=True),
            box(0, 0, 1.02, 2.5, .8, .04, P["white"]), box(-.6, .1, 1.08, .3, .22, .02, P["white"]),
            box(.6, .2, 1.2, .4, .04, .3, P["black"]), box(.6, .18, 1.2, .36, .01, .26, P["screen"], glow=True)]


def b_teleprompter(v):
    return [cyl(0, 0, .5, .05, .05, 1.0, P["black"]), box(0, 0, 1.1, .5, .4, .3, P["black"], main=True),
            box(0, -.25, 1.25, .5, .02, .4, P["glass"], rot=(45, 0, 0)), box(0, -.1, 1.0, .4, .2, .02, P["screen"],
                                                                            glow=True),
            box(0, 0, .03, .5, .5, .06, P["black"])]


def b_studio_camera(v):
    return [box(0, 0, .03, .8, .8, .06, P["dark"]), cyl(0, 0, .6, .1, .1, 1.1, P["black"]),
            box(0, .05, 1.25, .4, .7, .4, P["grey_d"], main=True), cyl(0, -.4, 1.25, .25, .25, .3, P["black"],
                                                                      rot=(90, 0, 0)),
            box(0, .45, 1.35, .3, .1, .24, P["dark"]), sph(.12, .2, 1.47, .04, .04, .04, P["red"], glow=True),
            box(-.3, .3, 1.15, .4, .04, .04, P["black"], rot=(0, 0, 30))]


def b_on_air(v):
    return [box(0, 0, 0, .8, .1, .3, P["black"], main=True), box(0, -.051, 0, .7, .01, .22, P["red"], glow=True),
            box(-.15, -.055, 0, .2, .005, .1, P["white"], glow=True), box(.15, -.055, 0, .2, .005, .1, P["white"],
                                                                          glow=True)]


def b_boom_mic(v):
    return [cyl(0, 0, .03, .5, .5, .06, P["black"]), cyl(0, 0, .8, .05, .05, 1.6, P["black"]),
            cyl(.6, -.2, 1.65, .04, .04, 1.4, P["black"], rot=(0, 70, -15)),
            cyl(1.25, -.35, 1.85, .16, .16, .4, P["grey_d"], rot=(0, 90, 0), main=True)]


def b_metal_detector(v):
    return [box(-.45, 0, 1.05, .2, .5, 2.1, P["grey"], main=True), box(.45, 0, 1.05, .2, .5, 2.1, P["grey"]),
            box(0, 0, 2.15, 1.1, .5, .2, P["grey"]), sph(-.45, -.26, 1.8, .06, .02, .06, P["green"], glow=True),
            sph(-.45, -.26, 1.65, .06, .02, .06, P["red"], glow=True)]


def b_departure_board(v):
    out = [box(0, 0, 0, 1.8, .1, .9, P["black"], main=True), box(0, -.051, .35, 1.7, .01, .1, P["yellow"])]
    for r in range(5):
        out += [box(-.55, -.052, .18 - r * .14, .5, .005, .06, P["white"]),
                box(.15, -.052, .18 - r * .14, .3, .005, .06, P["glowy"], glow=True),
                box(.65, -.052, .18 - r * .14, .3, .005, .06, (P["green"], P["red"])[r == 2], glow=True)]
    return out


def b_check_in_desk(v):
    return [box(0, 0, .55, 2.0, .6, 1.1, P["white"], main=True), box(0, -.31, .7, 1.8, .01, .2, P["blue"]),
            box(0, 0, 1.12, 2.1, .7, .04, P["grey"]), box(-.4, .1, 1.3, .4, .06, .3, P["dark"]),
            box(-.4, .07, 1.3, .36, .01, .26, P["screen"], glow=True), box(.6, -.6, .1, .6, .5, .2, P["black"]),
            box(.6, -.6, .25, .5, .4, .1, P["grey_d"])]


def b_security_scanner(v):
    return [box(0, 0, .45, 2.4, .7, .9, P["grey"], main=True), box(0, 0, .95, 1.0, .74, .6, P["grey_d"]),
            box(0, -.371, .9, .8, .01, .45, P["black"]), box(-.8, 0, .91, .8, .6, .02, P["black"]),
            box(.8, 0, .91, .8, .6, .02, P["black"]), box(-.8, 0, 1.0, .4, .3, .16, P["blue"])]


MORE = {
    "stapler": _e("Stapler", ["stapler"], .08, b_stapler, "Office", "scatter", "table", ("red", "black", "blue")),
    "tape_dispenser": _e("Tape dispenser", ["tape dispenser", "sticky tape", "scotch tape"], .1, b_tape_dispenser,
                         "Office", "scatter", "table"),
    "paper_stack": _e("Stack of paper", ["stack of paper", "paperwork", "papers", "pile of papers", "documents",
                                         "homework", "reports"], .12, b_paper_stack, "Office", "scatter",
                      "table", (), ("filing", "toilet", "wall", "boat", "plane", "towel")),
    # (a held thing's looks say "small", x0.55: about a real sheet in her hand)
    "note": _e("Note", ["note"], .38, b_note, "Office", "scatter", "table", (),
               ("music", "musical", "voice", "side", "mental", "sticky", "post", "it")),
    "newspaper": _e("Newspaper", ["newspaper"], .5, b_newspaper, "Office", "scatter", "table", (),
                    ("box", "stand", "machine", "hat", "boat", "office")),
    "clipboard": _e("Clipboard", ["clipboard", "checklist", "to do list", "form"], .35, b_clipboard, "Office",
                    "scatter", "table", (), ("crystal", "rock", "cloud")),
    "notebook": _e("Notebook", ["notebook", "notepad", "journal", "diary", "exercise book"], .03, b_notebook, "Office",
                   "scatter", "table", ("red", "blue", "green", "black"), ("computer", "laptop")),
    "pencil_cup": _e("Cup of pencils", ["pencils", "pens", "pen holder", "pencil cup", "cup of pens"], .22,
                     b_pencil_cup, "Office", "scatter", "table", (), ("case",)),
    "scissors": _e("Scissors", ["scissors", "pair of scissors", "shears"], .02, b_scissors, "Office", "scatter",
                   "table", ("red", "blue", "black"), ("garden", "hedge")),
    "calculator": _e("Calculator", ["calculator", "adding machine"], .02, b_calculator, "Office", "scatter", "table"),
    "sticky_notes": _e("Sticky notes", ["sticky notes", "post its", "sticky note"], .5,
                       b_sticky_notes, "Office", "wall", "wall"),
    "cork_board": _e("Cork board", ["cork board", "corkboard", "notice board", "bulletin board", "pin board"], .8,
                     b_cork_board, "Office", "wall", "wall"),
    "wall_calendar": _e("Wall calendar", ["calendar", "wall calendar", "date"], .7, b_wall_calendar, "Office", "wall",
                        "wall", (), ("advent", "palm", "fruit")),
    "certificate": _e("Framed certificate", ["certificate", "diploma", "award certificate", "framed diploma"], .45,
                      b_certificate, "Office", "wall", "wall"),
    "file_boxes": _e("Archive boxes", ["archive boxes", "file boxes", "storage boxes of files", "case files"], .6,
                     b_file_boxes, "Office", "near"),
    "shredder": _e("Paper shredder", ["shredder", "paper shredder"], .78, b_shredder, "Office", "near"),
    "safe": _e("Safe", ["safe", "strongbox", "money safe", "wall safe"], .8, b_safe, "Money", "near", "floor", (),
               ("space", "play it", "stay", "feel", "keep", "zone")),
    "conference_table": _e("Meeting table", ["conference table", "meeting table", "boardroom table", "meeting",
                                             "boardroom"], 1.1, b_conference_table, "Office", "near"),
    "drip_coffee": _e("Coffee maker", ["coffee maker", "coffee pot", "filter coffee", "drip coffee"], .6,
                      b_drip_coffee, "Kitchen", "scatter", "table"),
    "desk_phone": _e("Office phone", ["desk phone", "office phone", "telephone", "landline"], .12, b_desk_phone,
                     "Office", "scatter", "table"),
    "briefcase": _e("Briefcase", ["briefcase", "attache case", "work bag"], .45, b_briefcase, "Office", "scatter",
                    "floor", ("brown", "black", "tan")),
    "world_map": _e("World map", ["world map", "map of the world", "wall map"], .9, b_world_map, "School", "wall",
                    "wall", (), ("treasure", "pirate")),
    "alphabet_poster": _e("Alphabet poster", ["alphabet", "alphabet poster", "abc chart", "letters chart"], .6,
                          b_alphabet_poster, "School", "wall", "wall"),
    "abacus": _e("Abacus", ["abacus", "counting beads", "counting frame"], .4, b_abacus, "School", "scatter", "table"),
    "crayons": _e("Box of crayons", ["crayons", "box of crayons", "crayon", "colouring pencils", "coloring pencils"],
                  .15, b_crayons, "School", "scatter", "table"),
    "lunchbox": _e("Lunchbox", ["lunchbox", "lunch box", "packed lunch", "bento"], .15, b_lunchbox, "School",
                   "scatter", "table", ("red", "blue", "pink")),
    "pencil_case": _e("Pencil case", ["pencil case"], .07, b_pencil_case, "School", "scatter", "table",
                      ("purple", "blue", "green")),
    "school_bell": _e("School bell", ["school bell", "bell", "fire bell", "alarm bell"], .3, b_school_bell, "School",
                      "wall", "wall", (), ("jingle", "church", "bicycle", "door", "bluebell", "tinker", "pepper")),
    "tablet": _e("Tablet", ["tablet", "ipad", "kindle"], .25, b_tablet, "Tech", "scatter", "table", (),
                 ("pill", "stone", "medicine", "vitamin")),
    "vr_headset": _e("VR headset", ["vr headset", "virtual reality headset", "vr goggles", "vr", "virtual reality"],
                     .12, b_vr_headset, "Tech", "scatter", "table", ("white", "black")),
    "drone": _e("Drone", ["drone", "quadcopter", "camera drone"], .12, b_drone, "Tech", "scatter", "floor", (),
                ("bee",)),
    "robot_vacuum": _e("Robot vacuum", ["robot vacuum", "roomba", "robot hoover"], .1, b_robot_vacuum, "Tech",
                       "scatter", "floor"),
    "smart_speaker": _e("Smart speaker", ["smart speaker", "alexa", "voice assistant", "home assistant"], .15,
                        b_smart_speaker, "Tech", "scatter", "table", ("black", "white", "grey")),
    "router": _e("Wi-Fi router", ["router", "wifi router", "modem", "wifi", "internet box"],
                 .25, b_router, "Tech", "scatter", "table", (), ("wood",)),
    "ring_light": _e("Ring light", ["ring light", "selfie light", "streaming light"], 1.8, b_ring_light, "Tech", "near"),
    "camera_tripod": _e("Camera on a tripod", ["tripod", "camera tripod", "video camera", "camcorder",
                                               "vlog camera"], 1.2, b_camera_tripod, "Tech", "near"),
    "podcast_mic": _e("Podcast microphone", ["podcast mic", "podcast microphone", "streaming mic", "studio mic",
                                             "desk microphone"], .72, b_podcast_mic, "Tech", "scatter", "table"),
    "handheld": _e("Handheld console", ["handheld console", "handheld game", "game boy", "portable console",
                                        "switch console", "handheld"], .04, b_handheld, "Gaming", "scatter", "table",
                   ("purple", "grey", "red")),
    "pc_tower": _e("Gaming PC", ["pc tower", "computer tower", "gaming pc tower", "pc case"], .9,
                   b_pc_tower, "Tech", "scatter", "floor"),
    "retro_computer": _e("Retro computer", ["retro computer", "old computer", "vintage computer", "90s computer",
                                            "beige computer"], .65, b_retro_computer, "Tech", "scatter", "table"),
    "printer_3d": _e("3D printer", ["3d printer"], .8, b_printer_3d, "Tech", "scatter", "table"),
    "power_strip": _e("Power strip", ["power strip", "extension cord", "plug socket", "power socket", "outlet"], .06,
                      b_power_strip, "Tech", "scatter", "floor"),
    "easel": _e("Painting on an easel", ["easel", "artist easel", "painting on an easel", "canvas on easel",
                                         "art easel"], 1.7, b_easel, "Art", "near", "floor",
                ("meadow", "sunset", "ocean")),
    "paint_palette": _e("Paint palette", ["paint palette", "palette", "artist palette", "paints"], .05,
                        b_paint_palette, "Art", "scatter", "table", (), ("colour palette", "color palette")),
    "paint_cans": _e("Paint cans", ["paint cans", "paint can", "tins of paint", "paint buckets", "paint pots"], .35,
                     b_paint_cans, "Art", "scatter", "floor"),
    "brush_jar": _e("Jar of paintbrushes", ["paintbrushes", "paint brush", "paintbrush", "brushes"], .4, b_brush_jar,
                    "Art", "scatter", "table", (), ("hair", "tooth", "toilet")),
    "pottery_wheel": _e("Pottery wheel", ["pottery wheel", "potter's wheel", "pottery", "clay", "ceramics"], .8,
                        b_pottery_wheel, "Art", "near"),
    "sketchbook": _e("Sketchbook", ["sketchbook", "sketch pad", "drawing pad", "sketch"], .05, b_sketchbook, "Art",
                     "scatter", "table"),
    "spray_cans": _e("Spray paint cans", ["spray paint", "spray cans", "spray can", "graffiti cans", "aerosol"], .5,
                     b_spray_cans, "Art", "scatter", "floor"),
    "drafting_table": _e("Drafting table", ["drafting table", "drawing table", "architect desk", "drawing desk"],
                         1.3, b_drafting_table, "Art", "near"),
    "mannequin": _e("Mannequin", ["mannequin", "dress form", "shop dummy", "dummy"], 1.9, b_mannequin, "Shop", "near",
                    "floor", ("pink", "red", "blue", "black"), ("crash", "ventriloquist")),
    "display_table": _e("Shop display table", ["display table", "shop table", "merchandise table", "sale table"], 1.0,
                        b_display_table, "Shop", "near"),
    "shopping_bags": _e("Shopping bags", ["shopping bags", "shopping bag", "paper bags", "bags"], .6, b_shopping_bags,
                        "Shop", "scatter", "floor", (), ("sleeping", "bean", "tea", "trash", "money", "garbage",
                                                         "eye", "chips")),
    "hand_truck": _e("Hand truck", ["hand truck", "dolly", "sack truck", "moving dolly"], 1.4, b_hand_truck, "Shop",
                     "near"),
    "pallet": _e("Pallet", ["pallet", "wooden pallet", "shipping pallet"], .15, b_pallet, "Shop", "scatter", "floor",
                 (), ("paint", "colour", "color", "palette")),
    "jewelry_display": _e("Jewellery counter", ["jewelry counter", "jewellery counter", "jewelry display",
                                                "jewelry store"], .95, b_jewelry_display, "Shop",
                          "near"),
    "hat_stand": _e("Hat stand", ["hat stand", "hat rack", "hats"], 1.75, b_hat_stand, "Shop", "near"),
    "flower_buckets": _e("Flower stand", ["flower stand", "flower buckets", "flower stall", "buckets of flowers",
                                          "flower shop"], 1.0, b_flower_buckets, "Shop", "near"),
    "tip_jar": _e("Tip jar", ["tip jar", "tips", "donation jar", "coin jar", "swear jar"], .18, b_tip_jar, "Money",
                  "scatter", "table"),
    "vault_door": _e("Bank vault door", ["vault", "bank vault", "vault door"], 2.2, b_vault_door, "Money", "near"),
    "money_bag": _e("Money bag", ["money bag", "bag of money", "sack of money", "money sack"], .4, b_money_bag,
                    "Money", "scatter", "floor"),
    "teller_counter": _e("Bank counter", ["bank counter", "teller", "bank teller", "teller window", "cashier window"],
                         2.0, b_teller_counter, "Money", "near"),
    "barber_chair": _e("Barber chair", ["barber chair", "salon chair", "hairdresser chair", "styling chair"], 1.6,
                       b_barber_chair, "Shop", "near", "floor", ("red", "black", "white")),
    "barber_pole": _e("Barber pole", ["barber pole", "barbershop pole", "barbershop"], 1.0, b_barber_pole, "Shop",
                      "wall", "wall"),
    "salon_dryer": _e("Salon hood dryer", ["salon dryer", "hood dryer", "hair salon", "salon", "beauty salon"], 1.7,
                      b_salon_dryer, "Shop", "near"),
    "shampoo_sink": _e("Hair wash basin", ["shampoo sink", "hair wash", "backwash"], 1.1, b_shampoo_sink,
                       "Shop", "near"),
    "nail_table": _e("Nail station", ["nail table", "nail station", "nail salon", "manicure", "nail polish"], .95,
                     b_nail_table, "Shop", "near"),
    "stretcher": _e("Stretcher", ["stretcher", "gurney", "hospital trolley"], .95, b_stretcher, "Hospital", "near"),
    "crutches": _e("Crutches", ["crutches", "crutch"], 1.35, b_crutches, "Hospital", "scatter"),
    "eye_chart": _e("Eye chart", ["eye chart", "eye test", "snellen chart", "eye exam"], .9, b_eye_chart, "Hospital",
                    "wall", "wall"),
    "oxygen_tank": _e("Oxygen tank", ["oxygen tank", "gas cylinder", "oxygen cylinder", "scuba tank", "air tank"],
                      1.05, b_oxygen_tank, "Hospital", "scatter"),
    "dentist_chair": _e("Dentist chair", ["dentist chair", "dentist", "dental chair", "dentist's chair",
                                          "dental clinic"], 2.0, b_dentist_chair, "Hospital", "near", "floor",
                        ("mint", "teal", "blue")),
    "vet_table": _e("Vet's table", ["vet table", "vet", "vet clinic", "veterinarian", "exam table",
                                    "examination table"], .9, b_vet_table, "Hospital", "near"),
    "syringe": _e("Syringe", ["syringe", "needle", "injection", "vaccine", "shot", "jab", "flu shot"], .2, b_syringe,
                  "Hospital", "scatter", "table", (), ("pine", "knitting", "haystack", "shot glass", "photo",
                                                       "screenshot", "big shot", "camera")),
    "stethoscope": _e("Stethoscope", ["stethoscope"], .06, b_stethoscope, "Hospital", "scatter", "table"),
    "jail_bars": _e("Jail cell bars", ["jail", "jail cell", "prison bars", "jail bars", "prison cell", "cell bars",
                                       "behind bars", "prison"], 2.2, b_jail_bars, "Police", "near", "floor", (),
                    ("monkey", "candy", "chocolate", "gold")),
    "evidence_board": _e("Evidence board", ["evidence board", "conspiracy board", "crime board", "red string",
                                            "investigation board", "murder board"], .8, b_evidence_board, "Police",
                         "wall", "wall"),
    "handcuffs": _e("Handcuffs", ["handcuffs", "cuffs", "handcuff"], .03, b_handcuffs, "Police", "scatter", "table"),
    "height_chart": _e("Mugshot height chart", ["height chart", "mugshot", "mug shot", "lineup", "police lineup"],
                       2.2, b_height_chart, "Police", "wall", "wall"),
    "mail_sorter": _e("Mail sorting shelf", ["mail sorter", "pigeon holes", "pigeonholes", "mail slots",
                                             "sorting shelf", "post office"], 1.9, b_mail_sorter, "Shop", "near"),
    "parcel_stack": _e("Pile of parcels", ["parcels", "packages", "pile of parcels", "deliveries", "parcel",
                                           "package", "delivery"], .7, b_parcel_stack, "Shop", "near", "floor", (),
                       ("van", "truck", "driver", "pizza", "man", "drone", "robot")),
    "mailbag": _e("Mailbag", ["mailbag", "mail bag", "sack of mail", "sack of letters", "post bag"], .9, b_mailbag,
                  "Shop", "scatter", "floor"),
    "judge_bench": _e("Judge's bench", ["judge's bench", "judge bench", "judge", "courtroom", "court", "bench of the "
                                                                                                    "judge"], 2.2,
                      b_judge_bench, "Court", "near", "floor", (),
                      ("basketball", "tennis", "food", "royal", "ball", "court jester", "jester")),
    "witness_stand": _e("Witness stand", ["witness stand", "witness box"], 1.1, b_witness_stand, "Court",
                        "near", "floor", (), ("boat", "ship", "harbour", "harbor", "loading", "docking", "duck")),
    "gavel": _e("Gavel", ["gavel", "judge's hammer", "auction hammer"], .18, b_gavel, "Court", "scatter", "table"),
    "scales_of_justice": _e("Scales of justice", ["scales of justice", "justice scales", "balance scale",
                                                  "weighing scales", "scales", "justice"], .95, b_scales_of_justice,
                            "Court", "scatter", "table", (), ("fish", "dragon", "snake", "bathroom")),
    "news_desk": _e("News desk", ["news desk", "newsroom", "news anchor desk", "anchor desk", "news studio",
                                  "breaking news"], 1.05, b_news_desk, "Studio", "near", "floor",
                    ("navy", "red", "blue")),
    "teleprompter": _e("Teleprompter", ["teleprompter", "autocue", "prompter"], 1.4, b_teleprompter, "Studio", "near"),
    "studio_camera": _e("TV studio camera", ["studio camera", "tv camera", "television camera", "broadcast camera",
                                             "film camera on a stand"], 1.6, b_studio_camera, "Studio", "near"),
    "on_air_sign": _e("On air sign", ["on air sign", "on air", "recording sign", "live sign"], .3, b_on_air, "Studio",
                      "wall", "wall"),
    "boom_mic": _e("Boom microphone", ["boom mic", "boom microphone", "boom pole", "sound boom"], 2.0, b_boom_mic,
                   "Studio", "near"),
    "metal_detector": _e("Security gate", ["metal detector", "security gate", "body scanner", "airport security"],
                         2.25, b_metal_detector, "Travel", "near", "floor", (), ("beach", "treasure", "handheld")),
    "departure_board": _e("Departures board", ["departure board", "departures board", "flight board",
                                               "arrivals board", "timetable", "train times", "schedule board"], .9,
                          b_departure_board, "Travel", "wall", "wall"),
    "check_in_desk": _e("Check-in desk", ["check-in desk", "check in desk", "airport desk",
                                          "front desk", "reception desk", "reception", "hotel reception"], 1.4,
                        b_check_in_desk, "Travel", "near"),
    "security_scanner": _e("Luggage scanner", ["luggage scanner", "baggage scanner",
                                               "security scanner", "conveyor belt"], 1.25, b_security_scanner,
                           "Travel", "near"),
}

import stock_props as _stock  # noqa: E402
_stock.add_more(MORE, __name__)
