"""Stock props, part 6: theatre, ruins, greenhouse, rooftop, laundromat, gaming room, airplane, fast food, apartment
hallway, sports field, antique study (2026-12-08) - the things the new ready places need.
Rules: stock_props.py's docstring. Loaded by stock_props._merge_more - import stock_props, not this.
"""
from stock_props import P, _e, box, cone, cyl, pyr, rock, sph  # noqa: F401


def _c(v, opts, default):
    return opts.get(v, default)


VELVET = "#9a1f2e"
STONE = "#a8a49c"
STONE_D = "#7c786f"
RGB = ("#3ff0ff", "#ff4fd8", "#8aff6a")


# --------------------------------------------------------------------------- theatre / backstage
def b_velvet_curtain(v):
    c = _c(v, {"blue": P["navy"], "purple": P["purple"]}, VELVET)
    out = [box(0, 0, 3.05, 2.2, .12, .1, P["gold_d"])]
    out += [cyl(-.9 + k * .3, 0, 1.5, .3, .22, 3.0, c, main=True) for k in range(7)]
    out += [box(0, -.05, 2.85, 2.2, .06, .3, c, main=True), box(0, -.09, 2.72, 2.2, .02, .05, P["gold"])]
    return out


def b_stage_screen(v):
    # the free face is 3.7 x 2.4 m (visuals.surface_of); the paw is hidden when a picture is on it
    w, h, z = 3.7, 2.4, 1.25
    out = [box(0, .02, z, w + .1, .04, h + .1, P["gold_d"]), box(0, -.01, z, w, .02, h, P["navy"], main=True)]
    return out + [cyl(x, -.025, z + y, s, s * 1.2, .01, P["lilac"], rot=(90, 0, 0), glow=True)
                  for x, y, s in ((0, -.22, .62), (-.45, .12, .24), (-.16, .36, .26), (.16, .36, .26), (.45, .12, .24))]


def b_aisle_light(v):
    return [box(0, 0, .06, .3, .12, .12, P["dark"], main=True), box(0, -.065, .07, .22, .01, .06, P["glowy"], glow=True),
            box(0, 0, .125, .22, .06, .01, P["glowy"], glow=True)]


def b_theatre_seat(v):
    c = _c(v, {"blue": P["navy"], "purple": P["purple"]}, P["red_d"])
    return [box(0, 0, .4, .5, .5, .12, c, main=True), box(0, .25, .66, .5, .1, .58, c, main=True),
            box(0, .05, .17, .4, .3, .34, P["dark"])] + [box(x, 0, .5, .05, .5, .28, P["dark"]) for x in (-.275, .275)]


def b_vanity_mirror(v):
    out = [box(0, 0, .38, 1.1, .45, .76, P["white"], main=True), box(0, .2, 1.3, .9, .04, 1.0, P["white"]),
           box(0, .17, 1.3, .76, .01, .86, P["glass"])]
    for k in range(5):
        out += [sph(-.45, .16, .86 + k * .22, .07, .07, .07, P["glowy"], glow=True),
                sph(.45, .16, .86 + k * .22, .07, .07, .07, P["glowy"], glow=True)]
    out += [cyl(-.3, -.05, .8, .06, .06, .1, P["pink"]), cyl(-.18, -.05, .79, .05, .05, .07, P["red"]),
            box(.25, -.05, .79, .2, .14, .05, P["lilac"])]
    return out


def b_prop_crate(v):
    return [box(0, 0, .35, .8, .6, .7, P["tan"], main=True), box(0, -.305, .35, .7, .01, .08, P["tan_d"]),
            box(0, -.306, .35, .08, .01, .6, P["tan_d"]), box(0, -.307, .5, .5, .01, .1, P["black"])]


# --------------------------------------------------------------------------- ruins
def b_broken_pillar(v):
    return [box(0, 0, .12, .9, .9, .24, STONE_D), cyl(0, 0, .95, .62, .62, 1.5, STONE, main=True),
            cyl(0, 0, 1.75, .62, .62, .3, STONE, rot=(12, 8, 0)), rock(.55, -.3, .12, .35, .3, .24, STONE_D),
            rock(-.5, -.4, .08, .25, .22, .16, STONE)]


def b_rubble_pile(v):
    return [rock(0, 0, .2, 1.1, .9, .4, STONE_D, main=True), rock(.45, -.2, .14, .45, .4, .28, STONE),
            rock(-.4, .15, .16, .5, .45, .3, STONE), rock(.1, -.4, .08, .3, .25, .16, STONE),
            box(-.2, -.1, .42, .5, .2, .14, STONE, rot=(0, 15, 25))]


def b_fallen_statue(v):
    return [box(0, 0, .15, 1.0, .6, .3, STONE_D), box(-.1, 0, .55, .5, .35, .6, STONE, main=True),
            sph(-.1, 0, 1.0, .32, .32, .36, STONE), rock(.6, -.3, .14, .42, .3, .28, STONE),
            sph(.65, -.55, .12, .26, .26, .26, STONE, rot=(0, 70, 0))]


# --------------------------------------------------------------------------- greenhouse
def b_greenhouse_bench(v):
    out = [box(0, 0, .74, 2.0, .7, .08, P["wood"], main=True), box(0, 0, .2, 2.0, .7, .04, P["wood_d"])]
    out += [box(x, y, .37, .06, .06, .74, P["wood_d"]) for x in (-.95, .95) for y in (-.3, .3)]
    for k in range(5):
        x = -.8 + k * .4
        out += [cyl(x, 0, .86, .2, .2, .18, P["tan_d"]),
                sph(x, 0, 1.05, .3, .3, .3, (P["green"], P["green_d"], "#88c86a")[k % 3])]
        if k % 2 == 0:
            out.append(sph(x + .06, -.1, 1.16, .08, .08, .08, (P["pink"], P["red"], P["yellow"])[k % 3]))
    return out


def b_watering_can(v):
    c = _c(v, {"green": P["green"], "red": P["red"]}, P["metal"])
    return [cyl(0, 0, .14, .24, .24, .28, c, main=True), cyl(.2, 0, .24, .04, .04, .3, c, rot=(0, 50, 0)),
            cone(.33, 0, .36, .08, .08, .06, c, rot=(0, 50, 0)), box(-.04, 0, .33, .2, .03, .03, c)]


def b_seed_trays(v):
    out = [box(0, 0, .04, .7, .45, .08, P["black"], main=True)]
    out += [sph(-.27 + i * .11, -.15 + j * .1, .1, .07, .07, .06, P["green"]) for i in range(6) for j in range(4)]
    return out


# --------------------------------------------------------------------------- rooftop
def b_ac_unit(v):
    return [box(0, 0, .45, 1.1, .8, .9, P["grey"], main=True), cyl(0, 0, .92, .7, .7, .04, P["grey_d"]),
            cyl(0, 0, .95, .6, .6, .02, P["dark"]), box(0, 0, .96, .06, .6, .02, P["metal"]),
            box(0, 0, .96, .6, .06, .02, P["metal"])] + \
        [box(0, -.402, .15 + k * .1, .9, .01, .02, P["grey_d"]) for k in range(6)]


def b_water_tank(v):
    out = [cyl(0, 0, 2.1, 1.6, 1.6, 1.6, P["wood"], main=True), cone(0, 0, 3.15, 1.7, 1.7, .5, P["wood_d"])]
    out += [cyl(0, 0, 1.6 + k * .5, 1.63, 1.63, .05, P["dark"]) for k in range(3)]
    out += [box(x, y, .65, .08, .08, 1.3, P["dark"]) for x in (-.55, .55) for y in (-.55, .55)]
    return out


def b_antenna_mast(v):
    return [box(0, 0, .05, .4, .4, .1, P["grey_d"]), cyl(0, 0, 1.3, .05, .05, 2.5, P["metal"], main=True),
            box(0, 0, 2.1, .9, .03, .03, P["metal"]), box(0, 0, 2.4, .6, .03, .03, P["metal"]),
            sph(0, 0, 2.58, .07, .07, .07, P["red"], glow=True)]


# --------------------------------------------------------------------------- gaming room
def b_gaming_chair(v):
    c = _c(v, {"pink": P["pink"], "red": P["red"], "blue": P["blue"]}, P["purple"])
    return [cyl(0, 0, .04, .6, .6, .06, P["black"]), cyl(0, 0, .26, .07, .07, .4, P["metal"]),
            box(0, 0, .5, .56, .55, .14, P["black"], main=True), box(0, .26, 1.0, .56, .14, .95, P["black"]),
            box(0, .19, 1.0, .2, .01, .8, c, main=True), box(0, .2, 1.36, .3, .06, .14, c),
            box(-.33, 0, .66, .08, .4, .06, P["black"]), box(.33, 0, .66, .08, .4, .06, P["black"])]


def b_gaming_desk(v):
    out = [box(0, 0, .74, 1.6, .7, .05, P["black"], main=True),
           box(-.7, 0, .37, .06, .6, .74, P["black"]), box(.7, 0, .37, .06, .6, .74, P["black"]),
           box(0, -.36, .73, 1.6, .01, .02, RGB[0], glow=True),
           box(-.35, .15, 1.05, .6, .04, .36, P["black"]), box(-.35, .125, 1.05, .56, .01, .32, P["screen"], glow=True),
           box(.35, .15, 1.05, .6, .04, .36, P["black"]), box(.35, .125, 1.05, .56, .01, .32, "#b08aff", glow=True),
           box(0, -.12, .78, .5, .16, .03, P["dark"]), box(0, -.12, .795, .46, .12, .005, RGB[1], glow=True),
           box(.4, -.14, .77, .2, .22, .01, P["black"]), box(.4, -.1, .79, .06, .1, .04, P["dark"]),
           box(.75, .1, 1.0, .22, .45, .5, P["black"]), box(.75, -.13, 1.0, .02, .01, .4, RGB[2], glow=True)]
    return out


def b_led_strip(v):
    c = _c(v, {"pink": RGB[1], "green": RGB[2]}, RGB[0])
    return [box(0, 0, 0, 3.0, .03, .05, c, main=True, glow=True)]


# --------------------------------------------------------------------------- airplane
def b_airplane_seat(v):
    c = _c(v, {"red": P["red_d"], "grey": P["grey_d"]}, P["navy"])
    out = []
    for k in (-1, 0, 1):
        x = k * .52
        out += [box(x, 0, .45, .48, .5, .14, c, main=True), box(x, .25, .9, .48, .12, .8, c, main=True),
                box(x, .25, 1.34, .3, .13, .12, P["white"]), box(x, .32, .85, .3, .02, .3, P["grey"])]
    out += [box(-.79, 0, .62, .06, .45, .06, P["grey"]), box(.79, 0, .62, .06, .45, .06, P["grey"]),
            box(0, 0, .18, 1.5, .45, .06, P["grey_d"])]
    return out


def b_overhead_bins(v):
    return [box(0, 0, 0, 3.0, .5, .45, P["white"], main=True), box(0, -.26, 0, 3.0, .01, .04, P["grey"]),
            box(-.75, -.26, -.1, .3, .01, .04, P["grey_d"]), box(.75, -.26, -.1, .3, .01, .04, P["grey_d"]),
            box(0, .1, -.26, 3.0, .3, .04, P["grey"]), sph(-.4, -.05, -.28, .05, .05, .02, P["glowy"], glow=True),
            sph(.4, -.05, -.28, .05, .05, .02, P["glowy"], glow=True)]


def b_drinks_trolley(v):
    return [box(0, 0, .55, .4, .7, .95, P["metal"], main=True), box(0, -.36, .6, .34, .01, .8, P["grey"]),
            box(0, -.362, .95, .2, .005, .06, P["red"])] + \
        [cyl(x, y, .04, .07, .07, .07, P["black"], rot=(0, 90, 0)) for x in (-.15, .15) for y in (-.3, .3)] + \
        [cyl(-.1 + k * .1, 0, 1.1, .06, .06, .14, (P["red"], P["yellow"], P["green"])[k]) for k in range(3)]


def b_airplane_window(v):
    return [box(0, 0, 0, .45, .04, .6, P["white"], main=True), cyl(0, -.022, 0, .3, .42, .01, P["grey"], rot=(90, 0, 0)),
            cyl(0, -.024, 0, .24, .36, .01, P["sky"], glow=True, rot=(90, 0, 0)), sph(.04, -.026, -.05, .12, .01, .05, P["white"])]


# --------------------------------------------------------------------------- fast food
def b_deep_fryer(v):
    return [box(0, 0, .45, .7, .6, .9, P["metal"], main=True), box(0, 0, .91, .6, .5, .02, "#c8a03a"),
            box(-.15, -.1, 1.0, .22, .3, .12, P["metal"]), box(.15, -.1, 1.0, .22, .3, .12, P["metal"]),
            box(0, -.3, .7, .5, .01, .1, P["grey_d"]), sph(.2, -.31, .7, .04, .02, .04, P["red"], glow=True)]


def b_soda_fountain(v):
    out = [box(0, 0, .45, .7, .5, .9, P["red"], main=True), box(0, -.252, .6, .6, .01, .4, P["white"]),
           box(0, -.1, .15, .6, .3, .04, P["grey_d"])]
    out += [box(-.2 + k * .2, -.2, .4, .06, .06, .1, P["metal"]) for k in range(3)]
    out += [box(-.2 + k * .2, -.254, .65, .12, .005, .12, (P["orange"], P["choc"], P["green"])[k]) for k in range(3)]
    return out


def b_diner_booth(v):
    c = _c(v, {"teal": P["teal"], "blue": P["blue"]}, P["red"])
    out = [box(0, 0, .74, 1.0, .7, .05, P["white"]), cyl(0, 0, .37, .1, .1, .72, P["metal"])]
    for x in (-.8, .8):  # benches either side, so the table shows from the front
        out += [box(x, 0, .25, .5, 1.0, .5, c, main=True), box(x * 1.3, 0, .8, .14, 1.0, .7, c, main=True)]
    out += [cyl(-.25, 0, .82, .1, .1, .14, P["red"]), cyl(.2, .1, .8, .12, .12, .1, P["tan"])]
    return out


def b_fries(v):
    out = [box(0, 0, .06, .12, .07, .12, P["red"], main=True)]
    out += [box(-.04 + k * .02, 0, .15, .015, .015, .1, P["yellow"], rot=(0, (k - 2) * 6, 0)) for k in range(5)]
    return out


# --------------------------------------------------------------------------- apartment hallway
def b_apartment_door(v):
    c = _c(v, {"blue": P["blue_d"], "green": P["green_d"], "red": P["red_d"]}, P["wood_d"])
    return [box(0, 0, 1.05, 1.1, .12, 2.1, P["cream"]), box(0, -.05, 1.0, .95, .06, 2.0, c, main=True),
            sph(.35, -.1, 1.0, .06, .06, .06, P["gold"]), box(0, -.09, 1.6, .2, .01, .1, P["gold"]),
            cyl(0, -.085, 1.5, .03, .03, .02, P["black"], rot=(90, 0, 0)),
            box(0, -.4, .01, .8, .5, .02, P["tan_d"])]


def b_elevator(v):
    return [box(0, 0, 1.15, 1.6, .2, 2.3, P["grey_d"]), box(-.32, -.11, 1.05, .62, .04, 2.1, P["metal"], main=True),
            box(.32, -.11, 1.05, .62, .04, 2.1, P["metal"], main=True), box(0, -.12, 1.05, .01, .04, 2.1, P["grey"]),
            box(0, -.11, 2.22, .5, .02, .14, P["black"]), box(0, -.12, 2.22, .14, .005, .08, P["red"], glow=True),
            box(.95, -.11, 1.1, .14, .04, .3, P["grey"]), sph(.95, -.14, 1.15, .05, .02, .05, P["glowy"], glow=True)]


def b_shoe_pair(v):
    c = _c(v, {"red": P["red"], "white": P["white"]}, P["dark"])
    return [box(-.08, 0, .05, .1, .28, .1, c, main=True), box(.08, .03, .05, .1, .28, .1, c, main=True),
            box(-.08, 0, .01, .11, .29, .02, P["white"]), box(.08, .03, .01, .11, .29, .02, P["white"])]


# --------------------------------------------------------------------------- sports field
def b_soccer_goal(v):
    w, h, d = 4.0, 2.0, 1.2
    out = [cyl(-w / 2, 0, h / 2, .1, .1, h, P["white"], main=True), cyl(w / 2, 0, h / 2, .1, .1, h, P["white"]),
           cyl(0, 0, h, .1, .1, w, P["white"], rot=(0, 90, 0)),
           box(0, d, h / 2, w, .02, h, "#e8eef0"), box(-w / 2, d / 2, h / 2, .02, d, h, "#e8eef0"),
           box(w / 2, d / 2, h / 2, .02, d, h, "#e8eef0"), box(0, d / 2, h, w, d, .02, "#e8eef0")]
    return out


def b_bleachers(v):
    c = _c(v, {"red": P["red"], "green": P["green"]}, P["blue"])
    out = []
    for k in range(4):
        out += [box(0, k * .55, .25 + k * .4, 4.0, .5, .08, c if k % 2 == 0 else P["metal"], main=True),
                box(0, k * .55, (.25 + k * .4) / 2, 4.0, .04, .25 + k * .4, P["grey_d"])]
    return out


def b_corner_flag(v):
    c = _c(v, {"yellow": P["yellow"], "red": P["red"]}, P["orange"])
    return [cyl(0, 0, .75, .04, .04, 1.5, P["white"]), box(.17, 0, 1.36, .3, .01, .24, c, main=True)]


# --------------------------------------------------------------------------- antique study
def b_quill_inkwell(v):
    return [cyl(0, 0, .04, .08, .08, .08, P["black"], main=True), cyl(0, 0, .085, .05, .05, .01, P["dark"]),
            cone(.03, 0, .2, .04, .02, .26, P["white"], rot=(0, 20, 0))]


def b_writing_desk(v):
    out = [box(0, 0, .76, 1.5, .75, .06, P["wood_d"], main=True), box(0, .1, .45, 1.4, .55, .5, P["brown"]),
           box(0, .35, 1.0, 1.4, .12, .45, P["wood_d"])]
    out += [box(x, -.25, .37, .08, .08, .74, P["wood_d"]) for x in (-.68, .68)]
    out += [box(-.4, -.18, .5, .45, .01, .12, P["tan_d"]), box(.4, -.18, .5, .45, .01, .12, P["tan_d"]),
            sph(-.4, -.19, .5, .04, .02, .04, P["gold"]), sph(.4, -.19, .5, .04, .02, .04, P["gold"]),
            box(-.2, 0, .8, .4, .3, .01, P["paper"], rot=(0, 0, 10))]
    return out


MORE = {
    "velvet_curtain": _e("Velvet curtain", ["velvet curtain", "stage curtain", "theatre curtain", "theater curtain",
                                            "red curtain", "curtains"], 3.1, b_velvet_curtain, "Theatre", "near",
                         "floor", ("red", "blue", "purple"), ("shower", "window", "bed")),
    "stage_screen": _e("Stage screen", ["stage screen", "theatre screen", "theater screen"], 2.5, b_stage_screen, "Theatre",
                       "wall", "wall"),
    "aisle_light": _e("Aisle light", ["aisle light", "aisle lights", "footlight", "footlights"], .13, b_aisle_light,
                      "Theatre", "scatter"),
    # one seat: a camera can look past it down an aisle (a whole row, theatre_seats, is one wide obstacle)
    "theatre_seat": _e("Theatre seat", ["single theatre seat", "single theater seat", "folding seat"], .82, b_theatre_seat,
                       "Theatre", "near", "floor", ("red", "blue", "purple")),
    "vanity_mirror": _e("Dressing table with lights", ["dressing table", "vanity", "vanity mirror",
                                                       "dressing room mirror", "makeup table", "makeup mirror"],
                        1.8, b_vanity_mirror, "Theatre", "near"),
    "prop_crate": _e("Stage prop crate", ["road case", "flight case", "prop crate", "equipment case"], .7,
                     b_prop_crate, "Theatre", "near"),
    "broken_pillar": _e("Broken pillar", ["broken pillar", "broken column", "ruined pillar", "ruined column",
                                          "ancient pillar", "ruins"], 1.9, b_broken_pillar, "Ruins", "near"),
    "rubble_pile": _e("Rubble", ["rubble", "pile of rubble", "debris", "broken stones"], .6,
                      b_rubble_pile, "Ruins", "scatter"),
    "fallen_statue": _e("Fallen statue", ["fallen statue", "broken statue", "toppled statue", "old statue"], 1.2,
                        b_fallen_statue, "Ruins", "near"),
    "greenhouse_bench": _e("Potting bench", ["potting bench", "plant bench", "greenhouse bench", "seedlings",
                                             "potted plants", "plant table"], 1.25, b_greenhouse_bench, "Garden",
                           "near"),
    "watering_can": _e("Watering can", ["watering can"], .4, b_watering_can, "Garden", "scatter", "floor",
                       ("metal", "green", "red")),
    "seed_trays": _e("Seed trays", ["seed tray", "seed trays", "sprouts", "seedling tray"], .14, b_seed_trays,
                     "Garden", "scatter", "table"),
    "ac_unit": _e("Air conditioner unit", ["air conditioner", "ac unit", "aircon", "hvac", "rooftop unit",
                                           "condenser"], .98, b_ac_unit, "Town", "near"),
    "water_tank": _e("Rooftop water tank", ["water tank", "water tower", "rooftop tank"], 3.4, b_water_tank, "Town",
                     "near"),
    "antenna_mast": _e("Antenna mast", ["antenna", "aerial", "radio mast", "tv antenna"], 2.65, b_antenna_mast,
                       "Town", "near"),
    "gaming_chair": _e("Gaming chair", ["gaming chair", "gamer chair", "racing chair"], 1.45, b_gaming_chair,
                       "Gaming", "near", "floor", ("purple", "pink", "red", "blue")),
    "gaming_desk": _e("Gaming desk", ["gaming desk", "gaming setup", "gaming pc", "pc setup", "battle station",
                                      "streaming setup", "two monitors"], 1.3, b_gaming_desk, "Gaming", "near"),
    "led_strip": _e("LED strip", ["led strip", "led lights", "rgb lights", "neon strip"], .05, b_led_strip,
                    "Gaming", "wall", "wall", ("cyan", "pink", "green")),
    "airplane_seat": _e("Airplane seats", ["airplane seat", "plane seat", "aeroplane seat", "airline seat",
                                           "row of seats", "economy seat"], 1.4, b_airplane_seat, "Vehicles",
                        "near", "floor", ("navy", "red", "grey")),
    "overhead_bins": _e("Overhead bins", ["overhead bin", "overhead bins", "luggage bin", "overhead locker"], .5,
                        b_overhead_bins, "Vehicles", "wall", "wall"),
    "drinks_trolley": _e("Drinks trolley", ["drinks trolley", "drinks cart", "beverage cart", "trolley",
                                            "food trolley"], 1.2, b_drinks_trolley, "Vehicles", "near",
                         "floor", (), ("shopping",)),
    "airplane_window": _e("Airplane window", ["airplane window", "plane window", "aeroplane window"], .6,
                          b_airplane_window, "Vehicles", "wall", "wall"),
    "deep_fryer": _e("Deep fryer", ["deep fryer", "fryer", "chip fryer"], 1.06, b_deep_fryer, "Kitchen", "near"),
    "soda_fountain": _e("Soda fountain", ["soda fountain", "drink dispenser", "soda machine", "drinks machine",
                                          "fountain drink"], .92, b_soda_fountain, "Kitchen", "near", "floor", (),
                        ("water", "park", "garden")),
    "diner_booth": _e("Diner booth", ["diner booth", "restaurant booth", "fast food table"], 1.15,
                      b_diner_booth, "Kitchen", "near", "floor", ("red", "teal", "blue"),
                      ("phone", "ticket", "photo", "dj", "toll")),
    "fries": _e("Fries", ["fries", "french fries", "carton of fries"], .2, b_fries, "Food", "scatter",
                "table", (), ("poker", "chocolate", "potato chips bag")),
    "apartment_door": _e("Apartment door", ["apartment door", "front door", "neighbour's door", "neighbor's door",
                                            "flat door"], 2.1, b_apartment_door, "Home", "near", "floor",
                         ("wood", "blue", "green", "red"), ("scifi", "sci", "car", "garden", "fridge", "barn")),
    "elevator": _e("Elevator", ["elevator", "elevator door"], 2.3, b_elevator, "Home", "near", "floor", (),
                   ("ski", "chair")),
    "shoe_pair": _e("Pair of shoes", ["shoes", "pair of shoes", "sneakers", "trainers"], .1, b_shoe_pair,
                    "Home", "scatter", "floor", ("dark", "red", "white"), ("rack", "horse", "snow")),
    "soccer_goal": _e("Football goal", ["soccer goal", "football goal", "goalpost", "goal post"],
                      2.05, b_soccer_goal, "Sports", "near", "floor", (),
                      ("basketball", "hockey")),
    "bleachers": _e("Bleachers", ["bleachers", "grandstand", "stadium seats"], 1.5, b_bleachers,
                    "Sports", "near", "floor", ("blue", "red", "green"), ("music", "mic", "night")),
    "corner_flag": _e("Corner flag", ["corner flag"], 1.5, b_corner_flag, "Sports", "scatter", "floor",
                      ("orange", "yellow", "red")),
    "quill_inkwell": _e("Quill and inkwell", ["quill", "inkwell", "quill pen", "feather pen"], .33, b_quill_inkwell,
                        "Study", "scatter", "table"),
    "writing_desk": _e("Antique writing desk", ["writing desk", "antique desk", "old desk", "bureau",
                                                "secretary desk"], 1.22, b_writing_desk, "Study", "near"),
}

import stock_props as _stock  # noqa: E402
_stock.add_more(MORE, __name__)
