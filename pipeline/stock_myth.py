"""Stock props, part 13: magic, medieval, sci-fi, spooky, sea and pirates, candy, ancient, winter workshop
(2026-12-08, the 1,000-prop round). Rules: stock_props.py's docstring.
"""
import math

from stock_play import _ring
from stock_props import P, _e, box, cone, cyl, pyr, rock, sph  # noqa: F401


def _c(v, opts, default):
    return opts.get(v, default)


STONE = "#9a978e"
SAND = "#d8c08a"
IRON = "#3a3a40"


# --------------------------------------------------------------------------- magic, medieval
def b_spellbook(v):
    c = _c(v, {"green": "#3a6a4a", "red": P["red_d"]}, P["purple"])
    return [box(0, 0, .06, .36, .5, .12, c, main=True), box(.01, 0, .06, .33, .47, .1, P["paper"]),
            box(0, -.251, .06, .1, .005, .1, P["gold"]), cyl(0, 0, .121, .12, .12, .004, P["gold"]),
            pyr(0, 0, .126, .07, .07, .01, "#7affd0", glow=True)]


def b_potion_bottle(v):
    c = _c(v, {"red": "#ff4a6a", "blue": "#4ab0ff", "green": "#5aff8a"}, "#c05aff")
    return [sph(0, 0, .12, .24, .24, .24, P["glass"]), sph(0, 0, .1, .21, .21, .18, c, glow=True, main=True),
            cyl(0, 0, .27, .07, .07, .1, P["glass"]), cyl(0, 0, .34, .08, .08, .05, P["wood"]),
            box(0, -.12, .12, .1, .005, .07, P["paper"])]


def b_magic_staff(v):
    c = _c(v, {"red": "#ff6a5a", "green": "#7affa0"}, "#7ad0ff")
    return [cyl(0, 0, .85, .06, .06, 1.7, P["wood_d"], main=True), cyl(0, 0, 1.72, .14, .14, .06, P["gold"]),
            box(-.06, 0, 1.82, .03, .03, .18, P["gold"], rot=(0, -15, 0)), box(.06, 0, 1.82, .03, .03, .18, P["gold"],
                                                                                 rot=(0, 15, 0)),
            sph(0, 0, 1.86, .14, .14, .14, c, glow=True)]


def b_broomstick(v):
    out = [cyl(0, 0, .3, .05, .05, 1.4, P["wood"], rot=(0, 75, 0), main=True), cone(-.75, 0, .14, .3, .3, .5,
                                                                                    "#c8a050", rot=(0, -75, 0))]
    return out + [cyl(-.52, 0, .2, .1, .1, .05, P["red_d"], rot=(0, 75, 0))]


def b_dragon_egg(v):
    c = _c(v, {"red": "#c83a3a", "blue": "#3a7ac8", "gold": P["gold"]}, "#3a9a6a")
    out = [sph(0, 0, .3, .4, .4, .6, c, main=True), rock(0, 0, .04, .6, .6, .1, "#5a5050")]
    return out + [pyr(.18 * math.cos(a), .18 * math.sin(a), .25 + k * .07, .08, .08, .08,
                      "#ffd070" if k % 2 else "#e8a040", rot=(0, 90, math.degrees(a)))
                  for k, a in enumerate((0, 1.3, 2.6, 3.9, 5.2))]


def b_scroll(v):
    return [box(0, 0, .02, .34, .5, .01, P["paper"], main=True, rot=(0, 0, 10)),
            cyl(0, .26, .04, .08, .08, .4, P["paper"], rot=(0, 90, 10)), cyl(0, -.26, .04, .08, .08, .4, P["paper"],
                                                                            rot=(0, 90, 10)),
            box(0, 0, .026, .24, .02, .002, P["choc"], rot=(0, 0, 10)), box(0, -.08, .026, .2, .02, .002, P["choc"],
                                                                          rot=(0, 0, 10)),
            cyl(.05, .1, .03, .06, .06, .01, P["red"])]


def b_bow_arrow(v):
    out = []
    for k in range(9):
        a = (k - 4) / 4 * .9
        out.append(box(.25 - .25 * math.cos(a) * .6, 0, .6 + math.sin(a) * .5, .04, .04, .14, P["wood"],
                       rot=(0, -math.degrees(a) * .7, 0), main=(k == 4)))
    return out + [cyl(.26, 0, .6, .006, .006, 1.0, P["white"]), cyl(.1, 0, .6, .015, .015, .8, P["tan"],
                                                                     rot=(0, 90, 0)),
                  pyr(.52, 0, .6, .06, .03, .08, P["metal"], rot=(0, 90, 0)), box(-.28, 0, .6, .1, .01, .06,
                                                                                  P["red"])]


def b_battle_axe(v):
    return [cyl(0, 0, .5, .05, .05, 1.0, P["wood_d"], main=True), sph(.16, 0, .9, .32, .04, .34, P["metal"]),
            box(.04, 0, .9, .1, .05, .18, IRON), pyr(-.08, 0, .9, .1, .04, .12, P["metal"], rot=(0, -90, 0))]


def b_knight_helmet(v):
    return [cyl(0, 0, .18, .3, .32, .32, P["metal"], main=True), sph(0, 0, .34, .3, .32, .2, P["metal"]),
            box(0, -.162, .22, .2, .01, .02, IRON), box(0, -.162, .18, .2, .01, .02, IRON),
            box(0, -.162, .14, .03, .01, .1, IRON), cone(0, .02, .5, .06, .2, .16, P["red"])]


def b_catapult(v):
    out = [box(0, 0, .2, .8, 1.8, .14, P["wood"], main=True), box(-.34, -.3, .6, .1, .1, .9, P["wood_d"]),
           box(.34, -.3, .6, .1, .1, .9, P["wood_d"]), box(0, -.3, 1.05, .8, .1, .1, P["wood_d"]),
           box(0, .1, .7, .1, .1, 1.4, P["wood"], rot=(-55, 0, 0)), cyl(0, .66, 1.08, .3, .3, .12, P["wood_d"]),
           rock(0, .66, 1.24, .24, .24, .22, STONE)]
    return out + [cyl(x, y, .2, .4, .4, .08, P["wood_d"], rot=(0, 90, 0)) for x in (-.44, .44) for y in (-.6, .6)]


def b_magic_portal(v):
    c = _c(v, {"green": "#5aff9a", "orange": "#ff9a3a", "blue": "#5ac8ff"}, "#c070ff")
    out = [cyl(0, 0, 1.3, 1.8, 2.4, .06, c, rot=(90, 0, 0), glow=True, main=True),
           cyl(0, -.04, 1.3, 1.2, 1.7, .04, P["white"], rot=(90, 0, 0), glow=True)]
    n = 14
    out += [rock(1.0 * math.cos(2 * math.pi * k / n), 0, 1.3 + 1.3 * math.sin(2 * math.pi * k / n), .36, .36, .36,
                 STONE) for k in range(n) if math.sin(2 * math.pi * k / n) > -.85]
    return out + [box(0, 0, .05, 2.4, .8, .1, "#8a877e")]


def b_mushroom_house(v):
    c = _c(v, {"blue": P["sky"], "brown": P["tan_d"]}, P["red"])
    out = [cyl(0, 0, .9, 1.4, 1.4, 1.8, P["cream"], main=True), sph(0, 0, 2.0, 2.6, 2.6, 1.4, c),
           box(0, -.71, .55, .5, .04, 1.0, P["wood"]), cyl(.12, -.73, .5, .05, .05, .02, P["gold"], rot=(90, 0, 0)),
           cyl(.4, -.62, 1.3, .3, .3, .04, P["glowy"], rot=(90, 0, 40), glow=True)]
    return out + [sph(.9 * math.cos(a), .9 * math.sin(a), 2.3, .3, .3, .16, P["white"]) for a in (0, 1.4, 2.8, 4.2, 5.4)]


def b_rune_stone(v):
    c = _c(v, {"blue": "#5ac8ff", "green": "#5aff9a"}, "#c070ff")
    return [rock(0, 0, .9, 1.0, .5, 1.8, STONE, main=True), box(0, -.25, 1.2, .1, .02, .3, c, glow=True),
            box(0, -.25, .8, .26, .02, .06, c, glow=True), box(0, -.25, .55, .06, .02, .26, c, glow=True,
                                                               rot=(0, 30, 0)),
            sph(0, 0, .05, 1.4, 1.0, .1, "#5a8a4a")]


def b_fairy_door(v):
    c = _c(v, {"blue": P["sky"], "green": P["green"]}, P["pink"])
    return [box(0, 0, .2, .3, .04, .4, c, main=True), cyl(0, 0, .4, .3, .04, .3, c, rot=(90, 0, 0)),
            box(0, -.02, .2, .36, .02, .44, P["wood_d"]), sph(.09, -.03, .2, .03, .03, .03, P["gold"]),
            cyl(0, -.04, .38, .08, .08, .01, P["glowy"], rot=(90, 0, 0), glow=True), sph(-.2, -.03, .05, .1, .08, .1,
                                                                                    P["green"])]


def b_spinning_wheel(v):
    out = [box(0, 0, .35, .9, .3, .1, P["wood"], main=True), cyl(.15, 0, .7, .1, .1, .1, P["wood_d"], rot=(90, 0, 0)), box(-.3, 0, .6, .06, .06, .5, P["wood_d"]),
           cyl(-.3, 0, .9, .1, .1, .2, "#e8dcc0", rot=(0, 90, 0))]
    out += _ring(.15, .7, .32, .04, P["wood"], n=16)
    out += [box(.15 + .16 * math.cos(a), 0, .7 + .16 * math.sin(a), .32, .02, .02, P["wood"], rot=(0, -math.degrees(a), 0))
            for a in (0, 1.05, 2.1)]
    return out + [box(x, y, .15, .05, .05, .4, P["wood_d"]) for x, y in ((-.4, 0), (.4, -.1), (.4, .1))]


def b_alchemy_table(v):
    out = [box(0, 0, .8, 1.6, .8, .08, P["wood_d"], main=True)]
    out += [box(x, y, .38, .1, .1, .76, P["wood_d"]) for x in (-.72, .72) for y in (-.32, .32)]
    out += [sph(-.4, 0, .95, .22, .22, .22, P["glass"]), sph(-.4, 0, .93, .18, .18, .14, "#5aff8a", glow=True),
            cyl(-.4, 0, 1.12, .05, .05, .16, P["glass"]), cone(.1, .1, .97, .2, .2, .26, P["glass"]),
            sph(.1, .1, .9, .16, .16, .08, "#ff5a8a", glow=True), cyl(.5, -.1, .9, .1, .1, .16, "#8affff", glow=True),
            box(.4, .2, .86, .34, .26, .06, P["purple"]), sph(.65, .2, .87, .1, .1, .06, P["white"])]
    return out


def b_dragon_statue(v):
    c = _c(v, {"gold": P["gold"], "jade": "#5aa87a"}, STONE)
    return [box(0, 0, .3, 1.4, .9, .6, "#8a877e"), sph(0, 0, 1.1, 1.0, .6, 1.0, c, main=True),
            cyl(.35, 0, 1.65, .3, .3, .6, c, rot=(0, 30, 0)), sph(.6, 0, 2.0, .45, .3, .3, c),
            pyr(.82, 0, 2.0, .2, .2, .16, c, rot=(0, 90, 0)), cone(.5, -.08, 2.2, .06, .06, .2, c, rot=(0, -20, 0)),
            cone(.5, .08, 2.2, .06, .06, .2, c, rot=(0, -20, 0)), box(-.3, -.35, 1.4, .8, .05, .6, c, rot=(0, 25, 0)),
            box(-.3, .35, 1.4, .8, .05, .6, c, rot=(0, 25, 0)), cone(-.6, 0, .8, .2, .2, .7, c, rot=(0, -60, 0))]


def b_anvil(v):
    return [box(0, 0, .2, .3, .3, .4, P["wood_d"]), box(0, 0, .48, .2, .16, .16, IRON),
            box(0, 0, .6, .5, .2, .1, IRON, main=True), cone(.35, 0, .6, .12, .12, .22, IRON, rot=(0, 90, 0))]


def b_forge(v):
    return [box(0, 0, .5, 1.4, 1.0, 1.0, "#7a6a5a", main=True), box(0, -.51, .6, .7, .02, .4, "#1a1210"),
            box(0, -.52, .5, .5, .02, .16, P["flame"], glow=True), sph(0, -.4, .6, .4, .2, .16, "#ff8a2a", glow=True),
            box(0, 0, 1.3, .8, .7, .6, "#6a5a4a"), box(0, 0, 2.1, .4, .4, 1.0, "#6a5a4a"),
            cyl(.8, -.2, .4, .3, .3, .5, P["wood_d"], rot=(0, 90, 0))]


def b_horse_cart(v):
    out = [box(0, 0, .7, 1.2, 2.0, .1, P["wood"], main=True), box(-.6, 0, .9, .06, 2.0, .4, P["wood_d"]),
           box(.6, 0, .9, .06, 2.0, .4, P["wood_d"]), box(0, 1.0, .9, 1.2, .06, .4, P["wood_d"]),
           box(-.3, -1.6, .65, .06, 1.4, .06, P["wood_d"]), box(.3, -1.6, .65, .06, 1.4, .06, P["wood_d"]),
           sph(0, .3, .95, 1.0, 1.4, .4, "#e0c060")]
    return out + [cyl(x, .2, .45, .9, .9, .08, P["wood_d"], rot=(0, 90, 0)) for x in (-.68, .68)]


# --------------------------------------------------------------------------- sci-fi, space
def b_laser_gun(v):
    c = _c(v, {"red": P["red"], "silver": P["metal"]}, P["teal"])
    return [box(0, 0, .2, .4, .08, .12, c, main=True), cyl(.26, 0, .2, .06, .06, .14, P["metal"], rot=(0, 90, 0)),
            cyl(.34, 0, .2, .04, .04, .04, "#ff3a6a", rot=(0, 90, 0), glow=True),
            box(-.1, 0, .08, .08, .06, .18, P["dark"], rot=(0, -15, 0)), sph(-.05, 0, .28, .14, .06, .08, P["metal"]),
            box(.05, -.041, .2, .14, .002, .02, "#7affff", glow=True)]


def b_escape_pod(v):
    return [sph(0, 0, 1.2, 1.6, 1.6, 2.2, P["white"], main=True), cyl(0, -.55, 1.4, .7, .7, .3, "#5ab0e0",
                                                                     rot=(90, 0, 0)),
            cyl(0, -.7, 1.4, .8, .8, .1, P["grey"], rot=(90, 0, 0)), box(0, 0, .1, 1.4, 1.4, .2, P["grey_d"]),
            box(0, -.75, .7, .6, .05, .08, P["orange"], glow=True)] + \
        [box(.75 * math.cos(a), .75 * math.sin(a), .4, .1, .1, .6, P["grey"]) for a in (.8, 2.4, 3.9, 5.5)]


def b_fuel_tank(v):
    c = _c(v, {"red": P["red"], "white": P["white"]}, P["yellow"])
    return [cyl(0, 0, 1.0, 1.2, 1.2, 1.8, c, main=True), sph(0, 0, 1.9, 1.2, 1.2, .5, c),
            box(0, -.61, 1.0, .9, .02, .2, P["black"]), cyl(0, 0, .05, 1.3, 1.3, .1, P["grey_d"]),
            cyl(.55, -.1, .5, .1, .1, .7, P["metal"]), box(.5, -.3, .85, .2, .1, .2, P["red"])]


def b_power_cell(v):
    c = _c(v, {"green": "#5aff8a", "pink": "#ff6ad0"}, "#5ad8ff")
    return [cyl(0, 0, .25, .3, .3, .5, c, glow=True, main=True), cyl(0, 0, .03, .4, .4, .06, P["grey_d"]),
            cyl(0, 0, .5, .4, .4, .06, P["grey_d"])] + [box(.16 * math.cos(a), .16 * math.sin(a), .27, .05, .05, .44,
                                                            P["grey_d"]) for a in (0, 2.1, 4.2)]


def b_space_module(v):
    return [cyl(0, 0, 1.2, 2.0, 2.0, 4.0, P["white"], rot=(0, 90, 0), main=True),
            cyl(-2.1, 0, 1.2, 1.2, 1.2, .3, P["grey"], rot=(0, 90, 0)), cyl(2.1, 0, 1.2, 1.2, 1.2, .3, P["grey"],
                                                                         rot=(0, 90, 0)),
            box(0, 0, 2.6, .2, .2, 1.0, P["grey"]), box(0, 0, 3.1, 4.4, .05, 1.0, "#2a4a8a"),
            cyl(-.8, -1.0, 1.4, .3, .3, .05, "#5ab0e0", rot=(90, 0, 0)), cyl(.6, -1.0, 1.4, .3, .3, .05, "#5ab0e0",
                                                                         rot=(90, 0, 0)),
            box(0, -1.0, .8, 3.0, .02, .06, P["orange"])]


def b_lunar_flag(v):
    c = _c(v, {"red": P["red"], "blue": P["blue"]}, P["white"])
    return [cyl(0, 0, .9, .04, .04, 1.8, P["metal"], main=True), box(.42, 0, 1.55, .8, .02, .5, c),
            box(.42, -.012, 1.55, .3, .005, .2, P["lilac"]), box(.42, 0, 1.8, .84, .02, .02, P["metal"]),
            sph(0, 0, .05, .4, .4, .1, "#a8a8b0")]


def b_asteroid(v):
    out = [rock(0, 0, .8, 1.8, 1.5, 1.6, "#6a6470", main=True)]
    return out + [cyl(.4 * math.cos(a), -.6, .8 + .4 * math.sin(a), .3, .3, .06, "#4a4650", rot=(90, 0, 0))
                  for a in (0.5, 2.5, 4.3)] + [rock(1.3, .3, .3, .5, .4, .4, "#6a6470")]


def b_alien_egg(v):
    c = _c(v, {"purple": "#b07aff", "blue": "#5ad8ff"}, "#7aff8a")
    out = [sph(0, 0, .5, .7, .7, 1.0, "#5a6a4a", main=True), sph(0, -.05, .5, .5, .5, .8, c, glow=True)]
    return out + [box(.3 * math.cos(a), .3 * math.sin(a), .1, .5, .08, .06, "#4a5a3a", rot=(0, 0, math.degrees(a)))
                  for a in (0, 1.6, 3.1, 4.7)]


def b_hoverboard(v):
    c = _c(v, {"pink": P["pink"], "blue": P["sky"]}, P["teal"])
    return [box(0, 0, .3, 1.0, .3, .06, c, main=True), sph(-.5, 0, .3, .2, .3, .06, c), sph(.5, 0, .3, .2, .3, .06, c),
            cyl(-.35, 0, .25, .18, .18, .04, "#7affff", glow=True), cyl(.35, 0, .25, .18, .18, .04, "#7affff",
                                                                         glow=True),
            sph(0, 0, .05, .7, .3, .04, "#7affff", glow=True)]


def b_jetpack(v):
    return [box(0, 0, .4, .4, .2, .5, P["grey"], main=True), cyl(-.15, .08, .45, .18, .18, .6, P["red"]),
            cyl(.15, .08, .45, .18, .18, .6, P["red"]), cone(-.15, .08, .08, .16, .16, .14, P["grey_d"],
                                                              rot=(180, 0, 0)),
            cone(.15, .08, .08, .16, .16, .14, P["grey_d"], rot=(180, 0, 0)), cone(-.15, .08, -.02, .12, .12, .14,
                                                                                   P["flame"], glow=True,
                                                                                   rot=(180, 0, 0)),
            box(0, -.11, .5, .3, .02, .08, P["black"])]


# --------------------------------------------------------------------------- spooky
def b_bone_pile(v):
    out = []
    for k, (x, y, a) in enumerate(((-.2, 0, 20), (.15, .1, -30), (0, -.15, 70), (.25, -.1, 10), (-.1, .2, -60))):
        out += [cyl(x, y, .05 + (k % 2) * .05, .05, .05, .45, P["cream"], rot=(0, 90, a), main=(k == 0)),
                sph(x + .22 * math.cos(math.radians(a)), y + .22 * math.sin(math.radians(a)), .05 + (k % 2) * .05, .09,
                    .09, .07, P["cream"])]
    return out + [sph(0, 0, .2, .24, .22, .22, P["cream"]), sph(-.05, -.1, .22, .05, .02, .05, P["black"]),
                  sph(.05, -.1, .22, .05, .02, .05, P["black"])]


def b_witch_hat(v):
    c = _c(v, {"purple": "#3a2a5a", "green": "#2a4a3a"}, P["black"])
    return [cyl(0, 0, .02, .6, .6, .04, c, main=True), cone(0, 0, .28, .3, .3, .5, c, rot=(0, 12, 0)),
            cyl(0, 0, .08, .3, .3, .06, P["purple"]), box(0, -.15, .08, .08, .01, .06, P["gold"])]


def b_iron_fence(v):
    out = [box(0, 0, z, 3.0, .04, .04, IRON) for z in (.3, 1.5)]
    out += [cyl(-1.4 + k * .2, 0, .85, .03, .03, 1.7, IRON, main=(k == 0)) for k in range(15)]
    out += [cone(-1.4 + k * .2, 0, 1.76, .06, .06, .12, IRON) for k in range(15)]
    return out + [box(x, 0, .9, .12, .12, 1.8, IRON) for x in (-1.5, 1.5)]


def b_zombie_hand(v):
    c = "#8aa070"
    return [rock(0, 0, .05, .6, .5, .1, "#6a5040"), box(0, 0, .25, .1, .08, .4, c, main=True),
            box(0, 0, .5, .14, .06, .14, c)] + [box(-.06 + k * .04, 0, .64 + (k % 2) * .02, .025, .03, .14, c,
                                                    rot=(0, -10 + k * 7, 0)) for k in range(4)] + \
        [box(.09, 0, .55, .03, .03, .1, c, rot=(0, 40, 0)), box(0, 0, .2, .13, .1, .12, "#5a5a6a")]


def b_crypt(v):
    return [box(0, 0, 1.3, 3.0, 2.4, 2.6, "#8a8790", main=True), pyr(0, 0, 3.0, 3.4, 2.8, .8, "#6a6870"),
            box(0, -1.21, 1.0, 1.0, .02, 2.0, "#2a2830"), box(0, -1.25, 2.3, 1.6, .06, .3, "#a8a6b0"),
            box(-1.1, -1.25, 1.2, .3, .1, 2.4, "#a8a6b0"), box(1.1, -1.25, 1.2, .3, .1, 2.4, "#a8a6b0"),
            box(0, -1.6, .1, 2.0, .6, .2, "#8a8790"), box(0, -1.23, 2.0, .3, .02, .3, "#c8c6d0")]


# --------------------------------------------------------------------------- sea and pirates
def b_submarine(v):
    c = _c(v, {"red": P["red"], "grey": P["grey"]}, P["yellow"])
    return [sph(0, 0, 1.0, 5.0, 1.6, 1.6, c, main=True), box(.4, 0, 1.9, 1.2, .6, .9, c),
            cyl(.4, 0, 2.6, .1, .1, .6, P["grey_d"]), box(.55, 0, 2.9, .3, .1, .1, P["grey_d"]),
            cyl(-2.5, 0, 1.0, .6, .1, .6, P["grey_d"]), box(-2.3, 0, 1.0, .1, 1.6, .1, c)] + \
        [cyl(1.0 - k * .8, -.75, 1.1, .36, .36, .08, "#5ab0e0", rot=(90, 0, 0)) for k in range(3)]


def b_sea_urchin(v):
    c = _c(v, {"black": "#2a2030", "red": "#a83a5a"}, "#5a3a8a")
    out = [sph(0, 0, .12, .3, .3, .22, c, main=True)]
    for i in range(10):
        a, b = i * 2.4, (i % 3) * .5 + .2
        out.append(cone(.18 * math.cos(a), .18 * math.sin(a), .14 + .1 * math.sin(b), .04, .04, .22, c,
                        rot=(-math.degrees(math.sin(a)) * .8, math.degrees(math.cos(a)) * .8, 0)))
    return out + [cone(0, 0, .3, .04, .04, .2, c)]


def b_spyglass(v):
    return [cyl(0, 0, .05, .1, .1, .3, P["gold"], rot=(0, 90, 0), main=True), cyl(.24, 0, .05, .08, .08, .2,
                                                                                P["gold_d"], rot=(0, 90, 0)),
            cyl(.4, 0, .05, .06, .06, .16, P["gold"], rot=(0, 90, 0)), cyl(-.06, 0, .05, .105, .105, .1, P["brown"],
                                                                          rot=(0, 90, 0))]


def b_plank(v):
    return [box(0, -.6, .9, .4, 2.0, .06, P["wood"], main=True), box(0, .5, .45, .5, .5, .9, P["wood_d"]),
            box(0, -.6, .935, .02, 1.9, .005, P["wood_d"])]


def b_rum_barrel(v):
    return [cyl(0, 0, .45, .7, .7, .9, P["wood"], main=True), cyl(0, 0, .45, .76, .76, .16, P["wood"]),
            cyl(0, 0, .15, .72, .72, .04, IRON), cyl(0, 0, .75, .72, .72, .04, IRON), cyl(0, 0, .91, .64, .64, .02,
                                                                                    P["wood_d"]),
            box(0, -.37, .45, .26, .02, .2, P["paper"]), cyl(0, -.4, .25, .05, .05, .1, P["brass"] if "brass" in P else
                                                              P["gold"], rot=(90, 0, 0))]


def b_diving_bell(v):
    return [cone(0, 0, 1.0, 1.8, 1.8, 2.0, P["gold_d"], main=True), sph(0, 0, 2.0, .9, .9, .4, P["gold_d"]),
            cyl(0, -.6, 1.0, .4, .4, .08, "#5ab0e0", rot=(70, 0, 0)), cyl(0, 0, .05, 1.9, 1.9, .1, IRON),
            cyl(0, 0, 2.5, .06, .06, .8, IRON)]


# --------------------------------------------------------------------------- candy, chocolate
def b_chocolate_fountain(v):
    out = [cyl(0, 0, .05, .7, .7, .1, P["metal"], main=True), cyl(0, 0, .5, .08, .08, .9, P["metal"])]
    for k, (z, r) in enumerate(((.2, .6), (.5, .42), (.75, .26))):
        out += [cyl(0, 0, z, r, r, .04, P["metal"]), cone(0, 0, z - .06, r + .04, r + .04, .1, P["choc"],
                                                         rot=(180, 0, 0))]
    return out + [sph(0, 0, .95, .14, .14, .14, P["choc"]), sph(.5, -.2, .15, .1, .1, .1, P["red"])]


def b_jelly_beans(v):
    cols = (P["red"], P["yellow"], P["green"], P["pink"], P["orange"], P["purple"], P["white"])
    out = [sph(0, 0, .1, .7, .7, .2, P["pink_l"], main=True)]
    return out + [sph(.28 * math.cos(k * 1.3) * (k % 3) / 2, .28 * math.sin(k * 1.3) * (k % 3) / 2, .2 + (k % 4) * .03,
                      .1, .07, .07, cols[k % 7], rot=(0, 0, k * 40)) for k in range(18)]


def b_gummy_tree(v):
    cols = (P["red"], P["yellow"], P["green"], P["pink"], P["orange"])
    out = [cyl(0, 0, .9, .25, .25, 1.8, P["pink"], main=True)] + \
          [box(0, -.126, .3 + k * .3, .26, .01, .1, P["white"], rot=(0, 30, 0)) for k in range(5)]
    out += [sph(0, 0, 2.3, 1.8, 1.8, 1.3, P["green"])]
    return out + [sph(.8 * math.cos(a), .8 * math.sin(a), 2.0 + (k % 2) * .5, .3, .2, .3, cols[k % 5])
                  for k, a in enumerate(i * .9 for i in range(7))]


def b_marshmallows(v):
    cols = (P["white"], P["pink_l"], "#c8f0e0", P["white"])
    return [cyl(-.3 + (k % 3) * .3, -.15 + (k // 3) * .3, .12 + (k // 5) * .24, .24, .24, .24, cols[k % 4],
                main=(k == 0)) for k in range(6)]


# --------------------------------------------------------------------------- ancient
def b_sarcophagus(v):
    return [box(0, 0, .35, .9, 2.2, .7, P["gold"], main=True), sph(0, -.6, .75, .7, .7, .3, P["gold"]),
            box(0, .1, .75, .7, 1.6, .14, P["gold_d"]), sph(0, -.75, .9, .3, .26, .3, "#d8b070"),
            box(0, -.75, .95, .5, .06, .4, P["blue_d"]), box(0, -.4, .84, .5, .3, .04, P["teal"]),
            box(0, .3, .84, .4, .5, .04, P["red_d"])]


def b_hieroglyph_wall(v):
    out = [box(0, 0, 1.3, 3.0, .4, 2.6, SAND, main=True), box(0, 0, 2.7, 3.2, .5, .2, "#c8b07a")]
    for r in range(3):
        for c in range(5):
            x, z, k = -1.1 + c * .55, .6 + r * .7, r * 5 + c
            col = (P["blue_d"], P["red_d"], P["choc"], P["teal"])[k % 4]
            out.append((box, sph, cone, pyr)[k % 4](x, -.21, z, .26, .02, .3, col, **({"rot": (90, 0, 0)}
                                                                                      if k % 4 == 2 else {})))
    return out + [box(0, -.205, 1.3, 2.8, .005, .02, P["choc"]), box(0, -.205, .95, 2.8, .005, .02, P["choc"])]


def b_canopic_jars(v):
    heads = ("#d8b070", "#4a4a4a", "#a87a4a", "#c8a060")
    out = []
    for k in range(4):
        x = -.36 + k * .24
        out += [cyl(x, 0, .14, .18, .18, .28, P["cream"], main=(k == 0)), sph(x, 0, .32, .16, .16, .14, heads[k]),
                box(x, -.09, .14, .12, .01, .1, P["blue_d"])]
    return out


def b_amphora(v):
    c = _c(v, {"black": P["black"], "blue": P["blue_d"]}, "#c86a3a")
    return [sph(0, 0, .45, .5, .5, .6, c, main=True), cone(0, 0, .1, .3, .3, .2, c, rot=(180, 0, 0)),
            cyl(0, 0, .85, .16, .16, .3, c), cyl(0, 0, 1.0, .22, .22, .04, c),
            box(-.17, 0, .82, .04, .04, .24, c, rot=(0, -25, 0)), box(.17, 0, .82, .04, .04, .24, c, rot=(0, 25, 0)),
            box(0, -.24, .5, .4, .02, .06, P["black"]), cyl(0, 0, .5, .5, .5, .03, P["black"])]


def b_totem_pole(v):
    cols = (P["red_d"], P["teal"], P["yellow"], P["blue_d"])
    out = []
    for k in range(4):
        z = .5 + k * 1.0
        out += [cyl(0, 0, z, .7, .7, 1.0, P["wood"] if k % 2 else P["tan_d"], main=(k == 0)),
                box(-.12, -.34, z + .15, .14, .04, .1, cols[k]), box(.12, -.34, z + .15, .14, .04, .1, cols[k]),
                box(0, -.36, z - .1, .12, .1, .2, cols[(k + 1) % 4]), box(0, -.34, z - .3, .36, .04, .06, P["black"])]
    return out + [box(0, 0, 3.6, 2.2, .3, .3, P["red_d"], rot=(0, 10, 0)), pyr(0, -.2, 4.2, .4, .3, .3, P["yellow"])]


def b_stone_head(v):
    return [box(0, 0, .3, 1.2, 1.0, .6, "#8a877e"), box(0, 0, 1.6, 1.0, .9, 2.2, "#7a7870", main=True),
            box(0, -.48, 1.9, .9, .1, .2, "#6a6860"), box(0, -.55, 1.55, .26, .2, .6, "#7a7870"),
            box(0, -.48, 1.05, .5, .08, .1, "#5a5850"), box(0, 0, 2.75, 1.05, .95, .1, "#6a6860"),
            box(-.53, 0, 1.6, .1, .3, .8, "#7a7870"), box(.53, 0, 1.6, .1, .3, .8, "#7a7870")]


def b_sundial(v):
    return [cyl(0, 0, .45, .3, .3, .9, STONE), cyl(0, 0, .93, .7, .7, .06, "#b8b4a8", main=True),
            pyr(0, 0, 1.06, .04, .4, .2, P["gold_d"])] + \
        [box(.3 * math.cos(a), .3 * math.sin(a), .965, .06, .02, .005, P["dark"], rot=(0, 0, math.degrees(a)))
         for a in [k * .524 for k in range(12)]]


# --------------------------------------------------------------------------- winter workshop
def b_sleigh(v):
    c = _c(v, {"green": P["green_d"], "gold": P["gold"]}, P["red"])
    return [box(0, 0, .7, 1.2, 2.0, .6, c, main=True), box(0, .7, 1.2, 1.2, .6, .6, c),
            box(0, .1, 1.05, 1.0, .5, .1, P["gold"]), box(0, .7, 1.55, 1.24, .6, .1, P["gold"]),
            sph(0, .2, 1.2, .9, .8, .5, "#a8703a")] + \
        [box(x, 0, .1, .06, 2.6, .06, P["gold"]) for x in (-.5, .5)] + \
        [box(x, y, .25, .06, .06, .3, P["gold"]) for x in (-.5, .5) for y in (-.6, .6)] + \
        [cyl(x, -1.25, .3, .3, .3, .06, P["gold"], rot=(0, 90, 0)) for x in (-.5, .5)]


def b_elf_workbench(v):
    out = [box(0, 0, .8, 1.8, .8, .1, P["wood"], main=True), box(0, .38, 1.3, 1.8, .06, 1.0, P["wood_d"])]
    out += [box(x, y, .38, .1, .1, .76, P["wood_d"]) for x in (-.82, .82) for y in (-.32, .32)]
    out += [box(-.5, 0, .95, .3, .3, .2, P["red"]), cyl(.1, 0, .9, .14, .14, .1, P["green"]),
            box(.5, -.1, .88, .2, .1, .06, P["metal"]), cone(.35, .1, .95, .1, .1, .2, P["sky"]),
            box(0, .35, 1.4, .4, .04, .04, P["metal"]), box(.4, .35, 1.6, .06, .04, .3, P["metal"])]
    return out


def b_toy_sack(v):
    return [sph(0, 0, .45, 1.0, .9, .9, "#a8603a", main=True), cone(0, 0, 1.0, .4, .4, .3, "#a8603a"),
            cyl(0, 0, .9, .3, .3, .06, P["gold"]), box(-.2, -.1, 1.15, .2, .2, .2, P["green"]),
            sph(.15, .1, 1.18, .2, .2, .2, P["pink"]), cyl(0, 0, 1.2, .04, .04, .3, P["red"])]


MORE = {
    "spellbook": _e("Spellbook", ["spellbook", "spell book", "magic book", "grimoire", "book of spells"], .13,
                    b_spellbook, "Magic", "scatter", "table", ("purple", "green", "red")),
    "potion_bottle": _e("Potion bottle", ["potion bottle", "potion", "magic potion", "elixir", "love potion"], .36,
                        b_potion_bottle, "Magic", "scatter", "table", ("purple", "red", "blue", "green"), ("shelf",)),
    "magic_staff": _e("Magic staff", ["magic staff", "wizard staff", "wizard's staff", "staff", "sceptre", "scepter"],
                      1.95, b_magic_staff, "Magic", "scatter", "floor", ("blue", "red", "green"),
                      ("staff room", "office staff", "kitchen staff", "staff member", "medical")),
    "broomstick": _e("Broomstick", ["broomstick", "witch broom", "witch's broom", "flying broom"], .4, b_broomstick,
                     "Magic", "scatter"),
    "dragon_egg": _e("Dragon egg", ["dragon egg", "dragon eggs", "magic egg", "phoenix egg"], .65, b_dragon_egg,
                     "Magic", "scatter", "floor", ("green", "red", "blue", "gold")),
    "scroll": _e("Scroll", ["scroll", "ancient scroll", "parchment", "papyrus scroll", "old letter"], .08, b_scroll,
                 "Magic", "scatter", "table", (), ("scroll wheel", "doom")),
    "bow_arrow": _e("Bow and arrow", ["bow and arrow", "bow", "longbow", "archery bow", "arrow", "crossbow"], 1.1,
                    b_bow_arrow, "Medieval", "scatter", "floor", (),
                    ("bow tie", "hair bow", "ribbon", "rainbow", "violin", "bowl", "elbow", "take a bow")),
    "battle_axe": _e("Battle axe", ["battle axe", "axe", "war axe", "viking axe", "hatchet"], 1.1, b_battle_axe,
                     "Medieval", "scatter"),
    "knight_helmet": _e("Knight's helmet", ["knight helmet", "knight's helmet", "armor helmet", "armour helmet",
                                            "medieval helmet"], .58, b_knight_helmet, "Medieval", "scatter",
                        "table"),
    "catapult": _e("Catapult", ["catapult", "trebuchet", "siege engine"], 1.4, b_catapult, "Medieval", "near"),
    "magic_portal": _e("Magic portal", ["magic portal", "portal", "stargate", "gateway portal", "dimensional rift",
                                       "rift"], 2.7, b_magic_portal, "Magic", "near", "floor",
                       ("purple", "blue", "green", "orange"), ("web", "customer", "online")),
    "mushroom_house": _e("Mushroom house", ["mushroom house", "toadstool house", "fairy house", "gnome house",
                                            "mushroom cottage"], 2.7, b_mushroom_house, "Magic", "far", "floor",
                         ("red", "blue", "brown")),
    "rune_stone": _e("Rune stone", ["rune stone", "runestone", "standing stone", "menhir", "glowing runes",
                                    "magic stone"], 1.85, b_rune_stone, "Magic", "near", "floor",
                     ("purple", "blue", "green")),
    "fairy_door": _e("Fairy door", ["fairy door", "tiny door", "little door", "elf door"], .45, b_fairy_door, "Magic",
                     "scatter", "floor", ("pink", "blue", "green")),
    "spinning_wheel": _e("Spinning wheel", ["spinning wheel", "spindle", "yarn wheel"], 1.05, b_spinning_wheel,
                         "Medieval", "near"),
    "alchemy_table": _e("Alchemy table", ["alchemy table", "alchemist", "alchemy", "alchemist's table",
                                          "potion table", "witch's table"], 1.2, b_alchemy_table, "Magic", "near"),
    "dragon_statue": _e("Dragon statue", ["dragon statue", "stone dragon", "dragon sculpture", "gargoyle"], 2.3,
                        b_dragon_statue, "Magic", "near", "floor", ("stone", "gold", "jade")),
    "anvil": _e("Anvil", ["anvil", "blacksmith anvil"], .65, b_anvil, "Medieval", "near"),
    "forge": _e("Forge", ["forge", "blacksmith forge", "smithy", "blacksmith", "furnace"], 2.6, b_forge, "Medieval",
                "near", "floor", (), ("blast",)),
    "horse_cart": _e("Horse cart", ["horse cart", "hay cart", "wooden cart", "wagon", "farm cart", "haywain",
                                    "cart"], 1.3, b_horse_cart, "Medieval", "near", "floor", (),
                     ("shopping", "golf", "food", "ice cream", "book", "laundry", "go cart", "go-kart", "drinks",
                      "bar", "hot dog", "cotton candy", "covered")),
    "laser_gun": _e("Laser gun", ["laser gun", "ray gun", "raygun", "blaster", "laser pistol", "phaser",
                                  "space gun"], .36, b_laser_gun, "Sci-fi", "scatter", "table",
                    ("teal", "red", "silver")),
    "escape_pod": _e("Escape pod", ["escape pod", "space pod", "life pod"], 2.3, b_escape_pod,
                     "Sci-fi", "near", "floor", (), ("pea", "cryo", "sleep", "coffee", "pill", "time capsule",
                                                     "detergent")),
    "fuel_tank": _e("Fuel tank", ["fuel tank", "gas tank", "propane tank", "rocket fuel", "storage tank"], 2.15,
                    b_fuel_tank, "Sci-fi", "near", "floor", ("yellow", "red", "white")),
    "power_cell": _e("Power cell", ["power cell", "energy cell", "glowing battery", "fuel cell", "plasma cell"], .53,
                     b_power_cell, "Sci-fi", "scatter", "table", ("blue", "green", "pink")),
    "space_module": _e("Space station module", ["space station module", "space module", "station module",
                                                "space habitat", "habitat module", "space station"], 3.6,
                       b_space_module, "Space", "far"),
    "lunar_flag": _e("Flag on the moon", ["lunar flag", "moon flag", "flag on the moon", "planted flag"], 1.85,
                     b_lunar_flag, "Space", "near", "floor", ("white", "red", "blue")),
    "asteroid": _e("Asteroid", ["asteroid", "meteor", "meteorite", "space rock", "comet"], 1.6, b_asteroid, "Space",
                   "near", "floor", (), ("belt", "shower")),
    "alien_egg": _e("Alien egg", ["alien egg", "alien pod", "alien cocoon", "glowing egg", "alien eggs"], 1.0,
                    b_alien_egg, "Sci-fi", "near", "floor", ("green", "purple", "blue")),
    "hoverboard": _e("Hoverboard", ["hoverboard", "hover board", "floating skateboard", "hover skateboard"], .33,
                     b_hoverboard, "Sci-fi", "scatter", "floor", ("teal", "pink", "blue")),
    "jetpack": _e("Jetpack", ["jetpack", "jet pack", "rocket pack", "rocket backpack"], .65, b_jetpack, "Sci-fi",
                  "scatter"),
    "bone_pile": _e("Pile of bones", ["pile of bones", "bones", "bone pile", "skeleton bones", "heap of bones"], .32,
                    b_bone_pile, "Spooky", "scatter", "floor", (), ("dog", "chew", "broth", "lazy")),
    "witch_hat": _e("Witch hat", ["witch hat", "witch's hat", "wizard hat", "pointy hat", "pointed hat"], .55,
                    b_witch_hat, "Spooky", "scatter", "table", ("black", "purple", "green")),
    "iron_fence": _e("Iron fence", ["iron fence", "iron gate", "wrought iron fence", "cemetery fence", "spiked fence",
                                    "railings", "graveyard gate"], 1.85, b_iron_fence, "Spooky", "near"),
    "zombie_hand": _e("Zombie hand", ["zombie hand", "hand from the grave", "undead hand", "hand out of the ground"],
                      .72, b_zombie_hand, "Spooky", "scatter"),
    "crypt": _e("Crypt", ["crypt", "mausoleum", "tomb building", "family tomb", "vault tomb"], 3.4, b_crypt, "Spooky",
                "far"),
    "submarine": _e("Submarine", ["submarine", "sub", "yellow submarine", "mini submarine"], 3.0,
                    b_submarine, "Sea", "far", "floor", ("yellow", "red", "grey"), ("sandwich", "subway", "sub par")),
    "sea_urchin": _e("Sea urchin", ["sea urchin", "urchin", "spiky sea creature"], .32, b_sea_urchin, "Sea",
                     "scatter", "floor", ("purple", "black", "red")),
    "spyglass": _e("Spyglass", ["spyglass", "pirate telescope", "hand telescope", "looking glass"], .2, b_spyglass,
                   "Pirate", "scatter", "table"),
    "plank": _e("Walk the plank", ["walk the plank", "pirate plank", "plank", "diving plank"], .95, b_plank, "Pirate",
                "near", "floor", (), ("wood plank", "planks", "plank exercise")),
    "rum_barrel": _e("Rum barrel", ["rum barrel", "barrel of rum", "keg", "beer keg", "wine barrel", "whiskey barrel",
                                    "cask"], .95, b_rum_barrel, "Pirate", "near"),
    "diving_bell": _e("Diving bell", ["diving bell", "bathysphere", "brass diving bell"], 2.9, b_diving_bell, "Sea",
                      "near"),
    "chocolate_fountain": _e("Chocolate fountain", ["chocolate fountain", "fondue fountain", "chocolate waterfall"],
                             1.1, b_chocolate_fountain, "Candy", "scatter", "table"),
    "jelly_beans": _e("Jelly beans", ["jelly beans", "jellybeans", "pile of candy", "candy pile", "sweets pile",
                                      "bowl of sweets"], .3, b_jelly_beans, "Candy", "scatter", "table"),
    "gummy_tree": _e("Candy tree", ["candy tree", "gummy tree", "lollipop tree", "sweet tree"], 3.0, b_gummy_tree,
                     "Candy", "far"),
    "marshmallows": _e("Marshmallows", ["marshmallows", "marshmallow", "giant marshmallow"], .5, b_marshmallows,
                       "Candy", "scatter", "table"),
    "sarcophagus": _e("Sarcophagus", ["sarcophagus", "mummy case", "mummy coffin", "pharaoh coffin", "mummy tomb"], .95,
                      b_sarcophagus, "Ancient", "near"),
    "hieroglyph_wall": _e("Hieroglyph wall", ["hieroglyph wall", "hieroglyphs", "hieroglyphics", "egyptian wall",
                                              "tomb wall", "carved wall"], 2.8, b_hieroglyph_wall, "Ancient", "far"),
    "canopic_jars": _e("Canopic jars", ["canopic jars", "canopic jar", "egyptian jars", "burial jars"], .4,
                       b_canopic_jars, "Ancient", "scatter", "table"),
    "amphora": _e("Amphora", ["amphora", "greek vase", "ancient vase", "clay jar", "ancient pot"], 1.03,
                  b_amphora, "Ancient", "scatter", "floor", ("terracotta", "black", "blue")),
    "totem_pole": _e("Totem pole", ["totem pole", "totem", "carved pole"], 4.3, b_totem_pole, "Ancient", "far"),
    "stone_head": _e("Stone head statue", ["stone head", "giant stone head", "stone head statue", "big stone face",
                                           "easter island head", "giant head statue"], 2.8, b_stone_head, "Ancient",
                     "far"),
    "sundial": _e("Sundial", ["sundial", "sun dial", "garden sundial"], 1.16, b_sundial, "Ancient", "near"),
    "sleigh": _e("Sleigh", ["sleigh", "santa's sleigh", "santa sleigh", "sled with gifts"], 1.75, b_sleigh, "Holidays",
                 "near", "floor", ("red", "green", "gold"), ("ride", "bells")),
    "elf_workbench": _e("Toy workbench", ["elf workbench", "toy workbench", "toymaker's bench", "toy workshop bench"], 1.8, b_elf_workbench, "Holidays", "near"),
    "toy_sack": _e("Sack of toys", ["sack of toys", "toy sack", "santa's sack", "bag of toys", "sack", "gift sack"],
                   1.35, b_toy_sack, "Holidays", "near", "floor", (), ("potato", "sack race", "flour", "rice",
                                                                      "sleeping")),
}

import stock_props as _stock  # noqa: E402
_stock.add_more(MORE, __name__)
