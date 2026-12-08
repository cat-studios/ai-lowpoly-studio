"""Stock props, part 12: sports, fitness, games, music, cinema, fairground, party and holidays (2026-12-08, the
1,000-prop round). Rules: stock_props.py's docstring.
"""
import math

from stock_props import P, _e, box, cone, cyl, pyr, rock, sph  # noqa: F401


def _c(v, opts, default):
    return opts.get(v, default)


FELT = "#2f7a4a"


def _ring(x, z, r, t, col, n=16, y=0.0, main=False):
    """A hoop standing in the x-z plane, made of n short boxes (cylinders here are always filled discs)."""
    seg = 2 * math.pi * r / n * 1.08
    return [box(x + r * math.cos(a), y, z + r * math.sin(a), seg, t, t, col, rot=(0, -math.degrees(a) - 90, 0),
                main=(main and k == 0)) for k, a in enumerate(2 * math.pi * i / n for i in range(n))]


# --------------------------------------------------------------------------- sports gear
def b_tennis_racket(v):
    return [cyl(0, 0, .55, .5, .62, .03, P["red"], rot=(90, 0, 0), main=True),
            cyl(0, -.003, .55, .44, .56, .03, "#e8e8d0", rot=(90, 0, 0)), box(0, 0, .14, .04, .03, .3, P["black"]),
            box(0, 0, .26, .04, .03, .06, P["red"])]


def b_baseball_bat(v):
    return [cone(0, 0, .45, .1, .1, .9, P["wood"], main=True, rot=(180, 0, 0)), cyl(0, 0, .02, .06, .06, .04,
                                                                                    P["wood_d"]),
            sph(.15, -.05, .04, .08, .08, .08, P["white"]), box(.15, -.09, .04, .06, .005, .005, P["red"])]


def b_baseball_glove(v):
    return [sph(0, 0, .14, .3, .14, .28, P["tan_d"], main=True), sph(-.13, 0, .22, .1, .1, .18, P["tan_d"]),
            box(.02, -.06, .2, .2, .02, .02, P["brown"]), sph(.05, -.05, .14, .09, .09, .09, P["white"])]


def b_american_football(v):
    return [sph(0, 0, .1, .3, .18, .18, P["brown"], main=True, rot=(0, 0, 20)), box(0, -.08, .14, .14, .02, .01,
                                                                                     P["white"], rot=(0, 0, 20))]


def b_volleyball(v):
    return [sph(0, 0, .11, .22, .22, .22, P["white"], main=True), sph(0, 0, .11, .228, .228, .05, P["yellow"]), sph(0, 0, .11, .05, .228, .228, P["blue"])]


def b_hockey_stick(v):
    return [cyl(0, 0, .75, .04, .04, 1.4, P["black"], rot=(0, 12, 0), main=True), box(.25, 0, .04, .34, .04, .08,
                                                                                    P["black"]),
            cyl(-.15, 0, 1.4, .05, .05, .15, P["white"], rot=(0, 12, 0)), cyl(.5, -.1, .02, .08, .08, .03, P["black"])]


def b_golf_bag(v):
    out = [cyl(0, 0, .45, .3, .3, .9, _c(v, {"red": P["red_d"], "white": P["white"]}, P["navy"]), main=True),
           cyl(0, 0, .91, .32, .32, .04, P["black"]), box(.16, 0, .45, .04, .3, .6, P["black"])]
    return out + [cyl(-.08 + k * .08, (k % 2) * .06, 1.05, .03, .03, .3, P["metal"]) for k in range(3)] + \
        [box(-.08 + k * .08, (k % 2) * .06, 1.2, .1, .06, .06, P["grey_d"]) for k in range(3)]


def b_dartboard(v):
    out = [cyl(0, 0, .3, .5, .5, .05, P["black"], rot=(90, 0, 0), main=True)]
    for k in range(10):
        a = k * .628
        out.append(box(.16 * math.cos(a), -.03, .3 + .16 * math.sin(a), .12, .005, .04, (P["red"], P["green_d"])[k % 2],
                       rot=(0, -math.degrees(a), 0)))
    return out + [cyl(0, -.035, .3, .06, .06, .01, P["red"], rot=(90, 0, 0)),
                  cyl(.04, -.08, .33, .01, .01, .1, P["yellow"], rot=(90, 0, 0))]


def b_pool_table(v):
    c = _c(v, {"blue": "#2a5a9a", "red": "#8a2a3a"}, FELT)
    out = [box(0, 0, .72, 2.5, 1.4, .1, c, main=True), box(0, -.72, .77, 2.7, .1, .12, P["wood_d"]),
           box(0, .72, .77, 2.7, .1, .12, P["wood_d"]), box(-1.3, 0, .77, .1, 1.4, .12, P["wood_d"]),
           box(1.3, 0, .77, .1, 1.4, .12, P["wood_d"]), box(0, 0, .55, 2.3, 1.2, .25, P["wood_d"])]
    out += [box(x, y, .22, .16, .16, .44, P["wood_d"]) for x in (-1.1, 1.1) for y in (-.5, .5)]
    out += [sph(-.4 + k * .1, (k % 3 - 1) * .07, .8, .07, .07, .07, (P["red"], P["yellow"], P["blue"], P["black"])[k % 4])
            for k in range(6)]
    return out + [sph(.6, 0, .8, .07, .07, .07, P["white"]), cyl(.3, .3, .82, .03, .03, 1.4, P["wood"],
                                                                rot=(0, 88, 20))]


def b_ping_pong_table(v):
    out = [box(0, 0, .76, 2.7, 1.5, .04, "#2a5a9a", main=True), box(0, 0, .785, 2.7, .02, .005, P["white"]),
           box(0, 0, .86, .02, 1.6, .15, P["white"])]
    out += [box(x, 0, .37, .06, 1.2, .74, P["grey_d"]) for x in (-1.0, 1.0)]
    return out + [cyl(-.6, -.3, .79, .16, .16, .02, P["red"]), sph(.4, .2, .8, .04, .04, .04, P["orange"])]


def b_foosball(v):
    out = [box(0, 0, .8, 1.4, .8, .22, P["wood"], main=True), box(0, 0, .9, 1.3, .7, .01, FELT)]
    out += [box(x, 0, .38, .1, .1, .76, P["wood_d"]) for x in (-.6, .6)]
    for k in range(4):
        x = -.45 + k * .3
        out += [cyl(x, 0, .98, .03, .03, 1.1, P["metal"], rot=(90, 0, 0))]
        out += [box(x, y, .94, .05, .05, .12, (P["red"], P["blue"])[k % 2]) for y in (-.18, .18)]
    return out


def b_chess_board(v):
    out = [box(0, 0, .02, .5, .5, .04, P["wood_d"], main=True)]
    out += [box(-.1875 + i * .125, -.1875 + j * .125, .041, .125, .125, .002, (P["cream"], P["choc"])[(i + j) % 2])
            for i in range(4) for j in range(4)]
    out += [cyl(-.19 + k * .125, -.19, .08, .05, .05, .08, P["white"]) for k in range(4)]
    return out + [cyl(-.19 + k * .125, .19, .08, .05, .05, .08, P["black"]) for k in range(4)] + \
        [cone(.06, .19, .16, .05, .05, .1, P["black"]), cone(.06, -.19, .16, .05, .05, .1, P["white"])]


def b_board_game(v):
    c = _c(v, {"red": P["red"], "blue": P["blue"]}, P["green"])
    out = [box(0, 0, .015, .6, .6, .03, P["cream"], main=True), box(0, 0, .032, .5, .5, .004, c)]
    out += [box(-.22 + k * .088, -.22, .036, .07, .07, .004, (P["yellow"], P["red"], P["blue"])[k % 3]) for k in range(6)]
    return out + [cone(-.1, .05, .07, .04, .04, .08, P["red"]), cone(.1, -.05, .07, .04, .04, .08, P["blue"]),
                  box(.15, .15, .06, .05, .05, .05, P["white"])]


def b_playing_cards(v):
    out = [box(-.1, 0, .02 + k * .004, .12, .17, .004, (P["white"], "#f4f0e8")[k % 2]) for k in range(6)]
    out += [box(.12, -.05 + k * .02, .005, .12, .17, .004, P["white"], rot=(0, 0, -20 + k * 15), main=(k == 0))
            for k in range(3)]
    return out + [box(.12, -.05, .008, .04, .04, .001, P["red"], rot=(0, 0, -20))]


def b_jigsaw_puzzle(v):
    out = [box(0, 0, .005, .8, .6, .01, "#7ab0d8", main=True)]
    return out + [box(-.3 + (k % 4) * .2, -.2 + (k // 4) * .2, .012, .17, .17, .006,
                      ("#8ac0e0", "#a8d090", "#f0c890", "#d89aa8")[k % 4]) for k in range(11)]


def b_yoga_mat(v):
    c = _c(v, {"blue": P["sky"], "green": "#8ad0a0", "pink": P["pink_l"]}, P["lilac"])
    return [box(0, 0, .005, .6, 1.7, .01, c, main=True), cyl(0, .9, .06, .12, .12, .6, c, rot=(0, 90, 0))]


def b_dumbbells(v):
    out = []
    for y in (-.12, .12):
        out += [cyl(0, y, .07, .03, .03, .3, P["metal"], rot=(0, 90, 0)),
                cyl(-.15, y, .07, .14, .14, .07, P["dark"], rot=(0, 90, 0), main=(y < 0)),
                cyl(.15, y, .07, .14, .14, .07, P["dark"], rot=(0, 90, 0))]
    return out


def b_kettlebell(v):
    c = _c(v, {"pink": P["pink"], "blue": P["blue"]}, P["dark"])
    return [sph(0, 0, .14, .28, .28, .26, c, main=True), cyl(0, 0, .32, .2, .2, .04, c, rot=(90, 0, 0)),
            box(0, 0, .26, .08, .2, .06, c)]


def b_treadmill(v):
    return [box(0, 0, .12, .8, 1.8, .2, P["dark"], main=True), box(0, 0, .23, .6, 1.6, .02, P["black"]),
            box(-.35, -.75, .75, .06, .06, 1.1, P["grey_d"]), box(.35, -.75, .75, .06, .06, 1.1, P["grey_d"]),
            box(0, -.8, 1.32, .8, .25, .1, P["grey_d"]), box(0, -.84, 1.36, .3, .02, .08, P["screen"], glow=True)]


def b_exercise_bike(v):
    return [box(0, 0, .05, .5, 1.1, .1, P["dark"]), cyl(0, -.35, .4, .5, .5, .12, P["grey_d"], rot=(0, 90, 0),
                                                        main=True),
            box(0, .3, .5, .08, .08, .8, P["grey_d"], rot=(-15, 0, 0)), box(0, .38, .92, .26, .36, .08, P["black"]),
            box(0, -.5, .9, .08, .08, .9, P["grey_d"], rot=(15, 0, 0)), box(0, -.6, 1.32, .5, .08, .06, P["black"]),
            box(0, -.62, 1.2, .2, .04, .12, P["screen"], glow=True)]


def b_punching_bag(v):
    c = _c(v, {"black": P["black"], "blue": P["blue_d"]}, P["red_d"])
    return [cyl(0, 0, 1.0, .5, .5, 1.1, c, main=True), cyl(0, 0, 1.56, .5, .5, .03, P["black"]),
            cyl(0, 0, 2.0, .02, .02, .8, P["metal"]), box(0, 0, 2.4, .3, .3, .05, P["grey_d"]),
            cyl(0, 0, .44, .5, .5, .03, P["black"])]


def b_trampoline(v):
    out = [cyl(0, 0, .6, 2.4, 2.4, .06, P["blue"], main=True), cyl(0, 0, .62, 2.0, 2.0, .02, P["black"])]
    return out + [cyl(1.1 * math.cos(a), 1.1 * math.sin(a), .3, .06, .06, .6, P["grey_d"])
                  for a in [k * 1.047 for k in range(6)]]


def b_skate_ramp(v):
    out = []
    for k in range(8):
        a = k / 7 * 1.45
        out.append(box(0, -1.2 + math.sin(a) * 1.2, 1.2 - math.cos(a) * 1.2 + .05, 2.4, .2, .04, P["wood"],
                       rot=(math.degrees(a), 0, 0), main=(k == 0)))
    return out + [box(0, .1, .6, 2.4, .2, 1.2, P["grey_d"]), box(0, .2, 1.22, 2.5, .4, .06, P["metal"]),
                  box(-1.22, -.5, .4, .04, 1.2, .8, P["wood_d"]), box(1.22, -.5, .4, .04, 1.2, .8, P["wood_d"])]


def b_hula_hoop(v):
    c = _c(v, {"pink": P["pink"], "green": P["green"]}, P["purple"])
    return _ring(0, .45, .43, .035, c, n=20, main=True)


def b_frisbee(v):
    c = _c(v, {"red": P["red"], "blue": P["sky"]}, P["orange"])
    return [cyl(0, 0, .02, .27, .27, .04, c, main=True), cyl(0, 0, .042, .18, .18, .004, P["white"])]


# --------------------------------------------------------------------------- music
def b_violin(v):
    out = [sph(0, 0, .18, .24, .06, .3, P["wood"], main=True), sph(0, 0, .38, .2, .06, .24, P["wood"]),
           box(0, 0, .62, .05, .04, .36, P["black"]), sph(0, 0, .83, .05, .05, .08, P["wood_d"])]
    return out + [box(x, -.035, .4, .015, .005, .06, P["black"]) for x in (-.05, .05)] + \
        [box(0, -.04, .5, .03, .01, .7, "#e8e0c8"), cyl(.25, -.1, .5, .015, .015, .8, P["wood_d"], rot=(0, -30, 0))]


def b_cello(v):
    out = [sph(0, 0, .4, .6, .2, .7, P["wood"], main=True), sph(0, 0, .85, .5, .18, .55, P["wood"]),
           box(0, 0, 1.35, .08, .06, .7, P["black"]), sph(0, 0, 1.72, .08, .08, .14, P["wood_d"]),
           cyl(0, 0, .05, .02, .02, .2, P["metal"])]
    return out + [box(0, -.11, .9, .05, .01, 1.2, "#e8e0c8")]


def b_trumpet(v):
    return [cyl(0, 0, .12, .04, .04, .6, P["gold"], rot=(0, 90, 0), main=True), cone(.35, 0, .12, .2, .2, .16,
                                                                                    P["gold"], rot=(0, -90, 0)),
            box(-.02, 0, .05, .3, .04, .1, P["gold"]), cyl(-.05, 0, .2, .03, .03, .1, P["gold_d"]),
            cyl(.03, 0, .2, .03, .03, .1, P["gold_d"]), cyl(.11, 0, .2, .03, .03, .1, P["gold_d"])]


def b_saxophone(v):
    return [cyl(0, 0, .45, .1, .1, .7, P["gold"], rot=(0, 10, 0), main=True), cyl(.12, 0, .1, .12, .12, .2,
                                                                                P["gold"], rot=(0, 60, 0)),
            cone(.25, 0, .24, .2, .2, .2, P["gold"]), cyl(-.06, 0, .85, .04, .04, .2, P["gold"], rot=(0, -40, 0)),
            cyl(-.14, 0, .93, .02, .02, .1, P["black"], rot=(0, -80, 0))] + \
        [cyl(.02, -.05, .3 + k * .1, .04, .02, .04, P["gold_d"], rot=(90, 0, 0)) for k in range(5)]


def b_harp(v):
    out = [box(-.3, 0, .8, .1, .1, 1.6, P["gold"], main=True), box(0, 0, .1, .7, .3, .2, P["gold"]),
           box(.1, 0, 1.5, .8, .08, .1, P["gold"], rot=(0, 20, 0)), box(.35, 0, .7, .1, .1, 1.2, P["wood"],
                                                                         rot=(0, 25, 0))]
    return out + [cyl(-.22 + k * .06, 0, .78 + k * .04, .008, .008, 1.2 - k * .1, P["white"]) for k in range(9)]


def b_accordion(v):
    out = [box(-.24, 0, .25, .1, .26, .46, P["red"], main=True), box(.24, 0, .25, .1, .26, .46, P["red"])]
    out += [box(-.15 + k * .05, 0, .25, .03, .24, .42, (P["black"], P["white"])[k % 2]) for k in range(7)]
    return out + [box(-.3, -.135, .25 - .15 + k * .06, .06, .01, .04, P["white"]) for k in range(6)]


def b_xylophone(v):
    cols = (P["red"], P["orange"], P["yellow"], P["green"], P["sky"], P["blue"], P["purple"])
    out = [box(0, -.2, .05, .9, .04, .04, P["wood_d"]), box(0, .2, .05, .7, .04, .04, P["wood_d"])]
    out += [box(-.36 + k * .12, 0, .09, .1, .44 - k * .04, .03, cols[k], main=(k == 0)) for k in range(7)]
    return out + [cyl(.2, -.35, .12, .015, .015, .3, P["wood"], rot=(0, 80, 20)), sph(.34, -.32, .14, .05, .05, .05,
                                                                                    P["white"])]


def b_ukulele(v):
    c = _c(v, {"pink": P["pink"], "blue": P["sky"]}, P["wood"])
    return [sph(0, 0, .14, .22, .06, .22, c, main=True), sph(0, 0, .3, .18, .06, .16, c),
            cyl(0, -.035, .2, .06, .06, .005, P["dark"], rot=(90, 0, 0)), box(0, 0, .5, .04, .03, .3, P["wood_d"]),
            box(0, 0, .68, .06, .03, .08, P["wood_d"])]


def b_grand_piano(v):
    return [box(0, 0, .8, 1.5, 1.8, .3, P["black"], main=True), sph(.3, .6, .8, 1.0, 1.0, .3, P["black"]),
            box(0, -.95, .72, 1.4, .2, .06, P["white"]), box(0, -.96, .755, 1.4, .1, .01, P["dark"]),
            box(.2, .2, 1.4, 1.2, .1, .9, P["black"], rot=(-40, 0, 0)), box(0, -1.1, .9, .6, .03, .3, P["black"],
                                                                            rot=(-10, 0, 0))] + \
        [box(x, y, .33, .12, .12, .66, P["black"]) for x, y in ((-.6, -.7), (.6, -.7), (.3, .9))] + \
        [box(0, -1.3, .25, .9, .35, .5, P["black"])]


def b_tambourine(v):
    out = [cyl(0, 0, .05, .3, .3, .06, P["wood"], main=True), cyl(0, 0, .082, .27, .27, .004, P["cream"])]
    return out + [cyl(.14 * math.cos(a), .14 * math.sin(a), .05, .05, .05, .02, P["gold"], rot=(90, 0, math.degrees(a)))
                  for a in (0, 1.57, 3.14, 4.71)]


def b_music_stand(v):
    return [cyl(0, 0, .6, .03, .03, 1.2, P["black"]), box(0, 0, 1.25, .5, .03, .36, P["black"], rot=(-20, 0, 0),
                                                         main=True),
            box(0, -.03, 1.27, .42, .005, .3, P["paper"], rot=(-20, 0, 0))] + \
        [box(.15 * math.cos(a), .15 * math.sin(a), .03, .3, .03, .03, P["black"], rot=(0, 0, math.degrees(a)))
         for a in (0, 2.1, 4.2)]


def b_boombox(v):
    c = _c(v, {"red": P["red"], "black": P["dark"]}, P["grey"])
    return [box(0, 0, .18, .7, .2, .36, c, main=True), cyl(-.22, -.1, .17, .2, .2, .02, P["black"], rot=(90, 0, 0)),
            cyl(.22, -.1, .17, .2, .2, .02, P["black"], rot=(90, 0, 0)), box(0, -.1, .22, .16, .01, .1, "#5a7a8a"),
            box(0, 0, .42, .5, .04, .04, P["black"]), box(-.24, 0, .38, .04, .04, .08, P["black"]),
            box(.24, 0, .38, .04, .04, .08, P["black"])]


def b_cassette(v):
    return [box(0, 0, .008, .1, .064, .016, P["black"], main=True), box(0, -.002, .016, .08, .04, .002, P["red"]),
            cyl(-.02, 0, .018, .016, .016, .004, P["white"]), cyl(.02, 0, .018, .016, .016, .004, P["white"])]


def b_karaoke(v):
    return [box(0, 0, .5, .5, .4, 1.0, P["dark"], main=True), box(0, -.21, .75, .38, .02, .3, P["screen"], glow=True),
            cyl(-.12, -.21, .3, .14, .14, .02, P["black"], rot=(90, 0, 0)),
            cyl(.12, -.21, .3, .14, .14, .02, P["black"], rot=(90, 0, 0)), box(0, -.21, .48, .4, .02, .04,
                                                                               P["pink"], glow=True),
            cyl(.3, -.2, 1.0, .05, .05, .2, P["metal"]), sph(.3, -.2, 1.13, .07, .07, .07, P["grey_d"])]


# --------------------------------------------------------------------------- cinema, fairground
def b_film_reel(v):
    out = [cyl(0, 0, .3, .6, .6, .06, P["metal"], rot=(90, 0, 0), main=True)]
    out += [cyl(.18 * math.cos(a), -.035, .3 + .18 * math.sin(a), .14, .14, .02, P["dark"], rot=(90, 0, 0))
            for a in (0, 2.1, 4.2)]
    return out + [cyl(0, -.04, .3, .08, .08, .02, P["grey_d"], rot=(90, 0, 0)),
                  box(.35, 0, .03, .5, .04, .01, P["dark"], rot=(0, 0, 20))]




def b_movie_projector(v):
    return [box(0, 0, .2, .4, .5, .3, P["dark"], main=True), cyl(-.12, .1, .55, .3, .3, .05, P["metal"],
                                                                 rot=(0, 90, 0)),
            cyl(.12, -.1, .55, .3, .3, .05, P["metal"], rot=(0, 90, 0)), cyl(0, -.32, .22, .12, .12, .16,
                                                                           P["black"], rot=(90, 0, 0)),
            cyl(0, -.41, .22, .09, .09, .02, P["glowy"], rot=(90, 0, 0), glow=True)]


def b_carousel(v):
    c = _c(v, {"blue": P["sky"], "red": P["red"]}, P["pink"])
    out = [cyl(0, 0, .15, 5.0, 5.0, .3, P["white"], main=True), cyl(0, 0, 2.0, .5, .5, 3.6, c),
           cone(0, 0, 4.4, 5.6, 5.6, 1.4, c), cyl(0, 0, 3.75, 5.4, 5.4, .2, P["gold"])]
    out += [box(2.0 * math.cos(a), 2.0 * math.sin(a), 2.2, .06, .06, 3.0, P["gold"]) for a in [k * .785 for k in range(8)]]
    out += [box(2.0 * math.cos(a), 2.0 * math.sin(a), 1.3, .8, .25, .45, (P["white"], P["tan"])[k % 2],
                rot=(0, 0, math.degrees(a) + 90)) for k, a in enumerate([k * .785 for k in range(8)])]
    return out + [sph(0, 0, 5.2, .3, .3, .3, P["gold"])]


def b_ferris_wheel(v):
    out = _ring(0, 5.0, 4.2, .15, P["white"], n=24, main=True) + _ring(0, 5.0, 2.4, .1, P["white"], n=16) +         [cyl(0, 0, 5.0, .6, .6, .6, P["grey"], rot=(90, 0, 0))]
    out += [box(2.1 * math.cos(a), 0, 5.0 + 2.1 * math.sin(a), 4.2, .1, .1, P["white"], rot=(0, -math.degrees(a), 0))
            for a in [k * .393 for k in range(8)]]
    out += [box(4.2 * math.cos(a), -.3, 5.0 + 4.2 * math.sin(a) - .5, .7, .7, .7,
                (P["red"], P["yellow"], P["sky"], P["green"])[k % 4]) for k, a in enumerate([k * .785 for k in range(8)])]
    return out + [box(x, 0, 2.5, .2, .4, 5.4, P["grey"], rot=(0, s * 20, 0)) for x, s in ((-1.0, 1), (1.0, -1))]


def b_circus_tent(v):
    out = [cyl(0, 0, 1.5, 8.0, 8.0, 3.0, P["white"], main=True), cone(0, 0, 4.5, 8.4, 8.4, 3.0, P["red"])]
    out += [box(4.0 * math.cos(a), 4.0 * math.sin(a), 1.5, .9, .05, 3.0, P["red"], rot=(0, 0, math.degrees(a) + 90))
            for a in [k * .524 for k in range(12)]]
    return out + [box(0, -4.02, 1.2, 1.8, .05, 2.4, "#30303a"), cyl(0, 0, 6.3, .06, .06, .8, P["gold"]),
                  box(.25, 0, 6.6, .4, .02, .25, P["yellow"])]


def b_ring_toss(v):
    out = [box(0, 0, .4, 1.6, .8, .8, P["red"], main=True), box(0, 0, .81, 1.5, .7, .02, P["white"])]
    out += [cyl(-.5 + i * .5, -.2 + j * .4, .95, .04, .04, .28, P["glass"]) for i in range(3) for j in range(2)]
    return out + [cyl(0, .2, 1.1, .14, .14, .03, P["yellow"]), cyl(.5, -.2, .86, .14, .14, .03, P["sky"])]


def b_cotton_candy_cart(v):
    return [box(0, 0, .5, 1.0, .6, .5, P["pink_l"], main=True), cyl(0, 0, .85, .5, .5, .2, P["metal"]),
            sph(0, 0, 1.0, .4, .4, .2, P["pink"]), cyl(0, 0, 1.6, .03, .03, 1.2, P["white"]),
            cone(0, 0, 2.3, 1.4, 1.4, .4, P["sky"]), sph(.3, -.2, 1.25, .25, .25, .3, P["pink"]),
            cyl(.3, -.2, 1.05, .02, .02, .2, P["white"])] + \
        [cyl(x, y, .12, .24, .24, .06, P["black"], rot=(0, 90, 0)) for x in (-.5, .5) for y in (-.2, .2)]


# --------------------------------------------------------------------------- party and holidays
def b_fireworks(v):
    out = [cyl(-.15 + k * .15, 0, .25, .1, .1, .5, (P["red"], P["blue"], P["yellow"])[k], main=(k == 0))
           for k in range(3)]
    out += [cone(-.15 + k * .15, 0, .55, .1, .1, .1, P["white"]) for k in range(3)]
    return out + [box(-.15 + k * .15, 0, .02, .5, .2, .04, P["wood"]) for k in range(1)]


def b_pinata(v):
    c = _c(v, {"blue": P["sky"], "green": P["green"]}, P["pink"])
    out = [sph(0, 0, .45, .7, .4, .4, c, main=True), sph(.4, 0, .75, .25, .25, .4, c), sph(.48, 0, .98, .24, .24, .2,
                                                                                         c)]
    out += [box(x, 0, .18, .08, .08, .3, c) for x in (-.22, .22)]
    out += [box(-.3 + k * .14, -.2, .45, .1, .02, .36, (P["yellow"], P["sky"], P["orange"])[k % 3]) for k in range(5)]
    return out + [cone(.48, -.1, 1.18, .06, .06, .12, c), cyl(0, 0, 1.0, .01, .01, .8, P["white"])]


def b_party_hat(v):
    c = _c(v, {"blue": P["sky"], "gold": P["gold"]}, P["pink"])
    return [cone(0, 0, .15, .2, .2, .3, c, main=True), sph(0, 0, .32, .07, .07, .07, P["yellow"]),
            box(0, -.07, .08, .1, .01, .03, P["white"], rot=(0, 20, 0)), box(0, -.05, .18, .07, .01, .03, P["yellow"],
                                                                            rot=(0, -20, 0))]


def b_menorah(v):
    out = [box(0, 0, .03, .3, .15, .06, P["gold"], main=True), cyl(0, 0, .2, .05, .05, .3, P["gold"])]
    out += [box(0, 0, .35, .8, .04, .03, P["gold"])]
    out += [cyl(-.36 + k * .09, 0, .43 + (.05 if k == 4 else 0), .03, .03, .12, P["white"]) for k in range(9)]
    return out + [sph(-.36 + k * .09, 0, .51 + (.05 if k == 4 else 0), .03, .03, .05, P["flame"], glow=True)
                  for k in range(9)]


def b_easter_basket(v):
    out = [cyl(0, 0, .12, .45, .45, .24, P["tan"], main=True), cyl(0, 0, .25, .42, .42, .04, P["green"]),
           cyl(0, 0, .35, .02, .02, .5, P["tan"], rot=(90, 0, 0))]
    return out + [sph(-.12 + k * .1, (k % 2) * .08 - .04, .28, .1, .08, .12, (P["pink_l"], P["sky"], P["yellow"],
                                                                             P["lilac"])[k % 4]) for k in range(4)]


def b_snow_globe(v):
    return [box(0, 0, .04, .26, .26, .08, P["wood_d"], main=True), sph(0, 0, .18, .26, .26, .26, "#cfeaf8"),
            cone(0, 0, .17, .08, .08, .12, P["green_d"]), sph(0, 0, .1, .2, .2, .04, P["white"]),
            sph(.06, -.06, .22, .02, .02, .02, P["white"]), sph(-.05, .04, .25, .02, .02, .02, P["white"])]


def b_gingerbread_man(v):
    c = "#b0703a"
    out = [sph(0, 0, .25, .16, .05, .16, c, main=True), sph(0, 0, .12, .18, .05, .2, c),
           box(-.12, 0, .14, .1, .05, .05, c, rot=(0, 30, 0)), box(.12, 0, .14, .1, .05, .05, c, rot=(0, -30, 0)),
           box(-.05, 0, .03, .06, .05, .1, c), box(.05, 0, .03, .06, .05, .1, c)]
    return out + [sph(x, -.03, .27, .02, .01, .02, P["white"]) for x in (-.03, .03)] + \
        [sph(0, -.03, .12 + k * .04, .02, .01, .02, P["red"]) for k in range(2)]


def b_christmas_stocking(v):
    c = _c(v, {"green": P["green_d"]}, P["red"])
    return [box(0, 0, .3, .2, .06, .4, c, main=True), box(.08, 0, .1, .3, .06, .14, c),
            box(0, 0, .5, .24, .07, .1, P["white"]), sph(.2, 0, .1, .1, .06, .12, c)]


def b_ornament(v):
    c = _c(v, {"gold": P["gold"], "blue": P["sky"], "green": P["green"]}, P["red"])
    return [sph(0, 0, .1, .2, .2, .2, c, main=True), cyl(0, 0, .21, .05, .05, .03, P["gold"]),
            cyl(0, 0, .24, .02, .02, .03, P["gold"]), box(0, -.1, .1, .14, .005, .02, P["white"])]




MORE = {
    "tennis_racket": _e("Tennis racket", ["tennis racket", "racket", "racquet", "badminton racket", "tennis"], .85,
                        b_tennis_racket, "Sports", "scatter", "floor", (), ("noise",)),
    "baseball_bat": _e("Baseball bat", ["baseball bat", "bat", "cricket bat", "softball bat"], .9, b_baseball_bat,
                       "Sports", "scatter", "floor", (), ("vampire", "cave", "flying", "fruit", "wing", "bats")),
    "baseball_glove": _e("Baseball glove", ["baseball glove", "baseball mitt", "catcher's mitt", "mitt",
                                            "baseball"], .32, b_baseball_glove, "Sports", "scatter", "table"),
    "american_football": _e("American football", ["american football", "rugby ball", "football ball nfl",
                                                  "nfl football"], .2, b_american_football, "Sports", "scatter"),
    "volleyball": _e("Volleyball", ["volleyball", "volley ball", "beach volleyball"], .22, b_volleyball, "Sports",
                     "scatter", "floor", (), ("net", "court")),
    "hockey_stick": _e("Hockey stick", ["hockey stick", "ice hockey stick", "field hockey stick", "hockey", "puck"],
                       1.45, b_hockey_stick, "Sports", "scatter"),
    "golf_bag": _e("Golf bag", ["golf bag", "golf clubs", "golf club", "golf"], 1.3, b_golf_bag, "Sports", "near",
                   "floor", ("navy", "red", "white"), ("cart", "course", "ball")),
    "dartboard": _e("Dartboard", ["dartboard", "dart board", "darts", "dart"], .55, b_dartboard, "Games", "wall",
                    "wall"),
    "pool_table": _e("Pool table", ["pool table", "billiards", "billiard table", "snooker table", "snooker", "pool cue"],
                     .95, b_pool_table, "Games", "near", "floor", ("green", "blue", "red")),
    "ping_pong_table": _e("Ping pong table", ["ping pong table", "ping pong", "table tennis", "table tennis table"],
                          .95, b_ping_pong_table, "Games", "near"),
    "foosball": _e("Foosball table", ["foosball", "foosball table", "table football", "table soccer"], 1.1, b_foosball,
                   "Games", "near"),
    "chess_board": _e("Chess board", ["chess board", "chessboard", "chess", "chess set", "checkers", "draughts"], .22,
                      b_chess_board, "Games", "scatter", "table", (), ("giant",)),
    "board_game": _e("Board game", ["board game", "boardgame", "tabletop game", "game board"], .1, b_board_game,
                     "Games", "scatter", "table", ("green", "red", "blue")),
    "playing_cards": _e("Playing cards", ["playing cards", "deck of cards", "cards", "card deck", "poker cards",
                                          "card game"], .05, b_playing_cards, "Games", "scatter", "table", (),
                        ("credit", "birthday", "greeting", "business", "id", "gift", "post", "report", "trading",
                         "flash")),
    "jigsaw_puzzle": _e("Jigsaw puzzle", ["jigsaw puzzle", "jigsaw", "puzzle", "puzzle pieces"], .02,
                        b_jigsaw_puzzle, "Games", "scatter", "table", (), ("cube", "rubik")),
    "yoga_mat": _e("Yoga mat", ["yoga mat", "exercise mat", "gym mat", "workout mat", "yoga"], .18, b_yoga_mat,
                   "Fitness", "scatter", "floor", ("lilac", "blue", "green", "pink")),
    "dumbbells": _e("Dumbbells", ["dumbbells", "dumbbell", "weights", "hand weights", "free weights"], .14, b_dumbbells,
                    "Fitness", "scatter", "floor", (), ("scale", "paper")),
    "kettlebell": _e("Kettlebell", ["kettlebell", "kettle bell"], .36, b_kettlebell, "Fitness", "scatter", "floor",
                     ("black", "pink", "blue")),
    "treadmill": _e("Treadmill", ["treadmill", "running machine", "jogging machine"], 1.4, b_treadmill, "Fitness",
                    "near"),
    "exercise_bike": _e("Exercise bike", ["exercise bike", "stationary bike", "spin bike", "indoor bike",
                                          "gym bike"], 1.4, b_exercise_bike, "Fitness", "near"),
    "punching_bag": _e("Punching bag", ["punching bag", "boxing bag", "heavy bag", "punch bag", "speed bag"], 2.4,
                       b_punching_bag, "Fitness", "near", "floor", ("red", "black", "blue")),
    "trampoline": _e("Trampoline", ["trampoline", "bouncy trampoline"], .65, b_trampoline, "Playground", "near"),
    "skate_ramp": _e("Skate ramp", ["skate ramp", "half pipe", "halfpipe", "quarter pipe", "skateboard ramp",
                                    "ramp"], 1.3, b_skate_ramp, "Playground", "near", "floor", (),
                     ("wheelchair", "loading", "boat", "on ramp", "off ramp", "highway")),
    "hula_hoop": _e("Hula hoop", ["hula hoop", "hoop toy"], .9, b_hula_hoop, "Toys", "scatter", "floor",
                    ("purple", "pink", "green")),
    "frisbee": _e("Frisbee", ["frisbee", "flying disc", "flying disk"], .04, b_frisbee, "Toys", "scatter", "floor",
                  ("orange", "red", "blue")),
    "violin": _e("Violin", ["violin", "fiddle", "viola"], .9, b_violin, "Music", "scatter", "table"),
    "cello": _e("Cello", ["cello", "double bass", "contrabass", "upright bass"], 1.8, b_cello, "Music", "near"),
    "trumpet": _e("Trumpet", ["trumpet", "bugle", "horn instrument", "trombone", "cornet", "french horn", "tuba"],
                  .25, b_trumpet, "Music", "scatter", "table"),
    "saxophone": _e("Saxophone", ["saxophone", "sax", "clarinet"], 1.0, b_saxophone, "Music", "scatter"),
    "harp": _e("Harp", ["harp", "lyre"], 1.6, b_harp, "Music", "near"),
    "accordion": _e("Accordion", ["accordion", "concertina", "squeezebox"], .5, b_accordion, "Music", "scatter",
                    "table"),
    "xylophone": _e("Xylophone", ["xylophone", "glockenspiel", "marimba", "vibraphone"], .2, b_xylophone, "Music",
                    "scatter", "table"),
    "ukulele": _e("Ukulele", ["ukulele", "uke", "banjo", "mandolin"], .75, b_ukulele, "Music", "scatter", "floor",
                  ("wood", "pink", "blue")),
    "grand_piano": _e("Grand piano", ["grand piano", "concert piano", "baby grand", "baby grand piano"], 1.9,
                      b_grand_piano, "Music", "near"),
    "tambourine": _e("Tambourine", ["tambourine"], .1, b_tambourine, "Music", "scatter", "table"),
    "music_stand": _e("Music stand", ["music stand", "sheet music stand", "sheet music", "score stand"], 1.4,
                      b_music_stand, "Music", "near"),
    "boombox": _e("Boombox", ["boombox", "boom box", "ghetto blaster", "stereo", "tape player", "portable radio"],
                  .45, b_boombox, "Music", "scatter", "floor", ("grey", "red", "black")),
    "cassette": _e("Cassette tape", ["cassette", "cassette tape", "mixtape", "mix tape", "tape"], .03, b_cassette,
                   "Music", "scatter", "table", (), ("duct", "measuring", "red tape", "scotch", "masking", "police",
                                                     "crime scene", "caution")),
    "karaoke": _e("Karaoke machine", ["karaoke machine", "karaoke", "karaoke box"], 1.2, b_karaoke, "Music", "near"),
    "film_reel": _e("Film reel", ["film reel", "movie reel", "film roll", "reel of film", "film strip"], .6,
                    b_film_reel, "Cinema", "scatter", "floor", (), ("fishing",)),
    "movie_projector": _e("Movie projector", ["movie projector", "film projector", "old projector", "projector"],
                          .7, b_movie_projector, "Cinema", "scatter", "table", (), ("screen",)),
    "carousel": _e("Carousel", ["carousel", "merry go round", "merry-go-round", "roundabout ride", "carrousel"], 5.4,
                   b_carousel, "Fairground", "far", "floor", ("pink", "blue", "red"), ("luggage", "slide",
                                                                                       "baggage")),
    "ferris_wheel": _e("Ferris wheel", ["ferris wheel", "big wheel", "observation wheel", "london eye"], 9.5,
                       b_ferris_wheel, "Fairground", "far"),
    "circus_tent": _e("Circus tent", ["circus tent", "big top", "circus", "carnival tent"], 6.8, b_circus_tent,
                      "Fairground", "far"),
    "ring_toss": _e("Ring toss game", ["ring toss", "carnival game", "fair game", "hoopla", "game stall"], 1.1,
                    b_ring_toss, "Fairground", "near"),
    "cotton_candy_cart": _e("Cotton candy cart", ["cotton candy cart", "candy floss stall"], 2.5, b_cotton_candy_cart, "Fairground", "near"),
    "fireworks": _e("Fireworks", ["fireworks", "firework", "rockets fireworks", "firecracker", "firecrackers"], .6,
                    b_fireworks, "Party", "scatter", "floor", (), ("display", "show", "sky")),
    "pinata": _e("Pinata", ["pinata", "donkey pinata"], 1.1, b_pinata, "Party", "near", "floor",
                 ("pink", "blue", "green")),
    "party_hat": _e("Party hat", ["party hat", "birthday hat", "cone hat"], .38, b_party_hat, "Party", "scatter",
                    "table", ("pink", "blue", "gold")),
    "menorah": _e("Menorah", ["menorah", "hanukkah menorah", "hanukkiah"], .6, b_menorah, "Holidays",
                  "scatter", "table"),
    "easter_basket": _e("Easter basket", ["easter basket", "easter eggs", "basket of eggs", "egg hunt"], .5,
                        b_easter_basket, "Holidays", "scatter", "table"),
    "snow_globe": _e("Snow globe", ["snow globe", "snowglobe", "snow dome"], .32, b_snow_globe, "Holidays", "scatter",
                     "table"),
    "gingerbread_man": _e("Gingerbread man", ["gingerbread man", "gingerbread", "gingerbread cookie"], .36,
                          b_gingerbread_man, "Holidays", "scatter", "table", (), ("house",)),
    "christmas_stocking": _e("Christmas stocking", ["christmas stocking", "stocking", "xmas stocking"], .55,
                             b_christmas_stocking, "Holidays", "wall", "wall", ("red", "green")),
    "ornament": _e("Christmas ornament", ["christmas ornament", "ornament", "bauble", "christmas ball",
                                          "tree ornament"], .26, b_ornament, "Holidays", "scatter", "table",
                   ("red", "gold", "blue", "green")),
}

import stock_props as _stock  # noqa: E402
_stock.add_more(MORE, __name__)
