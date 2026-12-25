"""Stock props, part 15: props that act (2026-12-24, part 7 of "one method"): a balance scale, a needle gauge, a row of
numbered blocks (or T-shirts on a rail), a thermometer and a globe. Every part has a `name`: parts with one name move together
(blender_sets.p_explainer), a turn or fill goes round its PIVOTS point. So each prop is built centred at its real height
on z = 0: stock_def then moves nothing and PIVOTS are plain metres. Rules: stock_props.py's docstring.
"""
import math

from stock_props import P, _e, box, cyl, rock, sph

PIVOTS = {
    "balance_scale": {"beam": [0, 0, .88]},       # turn y: +16 = right pan down, -16 = left pan down
    "needle_gauge": {"needle": [0, -.075, .74]},  # turn y: 0 % as built (-80 degrees), +160 = 100 %
    "thermometer": {"column": [0, -.065, .2]},    # fill: 1.0 = as built, up to the last mark
    "act_globe": {"ball": [0, 0, .66]},           # turn / spin z
}


def _named(name, *parts):
    return [dict(p, name=name) for p in parts]


def b_balance_scale(v):
    out = _named("body", cyl(0, 0, .03, .42, .42, .06, P["wood_d"]), cyl(0, 0, .08, .24, .24, .04, P["gold_d"]),
                 cyl(0, 0, .48, .06, .06, .8, P["gold"]), sph(0, 0, .9, .1, .1, .1, P["gold_d"]))
    beam = [box(0, 0, .88, .8, .05, .05, P["gold"])]
    for s, c in ((-1, P["red"]), (1, P["blue"])):
        beam += [box(s * .38 + k * .075, 0, .68, .018, .018, .4, P["gold_d"], rot=(0, -k * 22, 0)) for k in (-1, 1)]
        beam.append(cyl(s * .38, 0, .465, .38, .38, .07, c))
    return out + _named("beam", *beam)


def name_plates(left, right):
    """The scale's two plates with a name on each (act.def_for): they hang with the pans, as big as fits by the post."""
    return _named("beam", *(box(x, -.12, .62, .5, .02, .24, P["cream"], rot=(0, 0, 0), text=t)
                            for x, t in ((-.38, left), (.38, right))))


def b_needle_gauge(v):
    x, y, z = PIVOTS["needle_gauge"]["needle"]
    out = [cyl(0, 0, .025, .44, .44, .05, P["dark"]), cyl(0, 0, .22, .07, .07, .38, P["metal"]),
           cyl(0, 0, z, .72, .72, .08, P["dark"], rot=(90, 0, 0)),
           cyl(0, -.045, z, .64, .64, .01, P["white"], rot=(90, 0, 0))]
    for k in range(9):                                       # the bands: thin and green to thick and red
        a, h = math.radians(-80 + 20 * k), .05 + .008 * k
        c = P["green"] if k < 3 else P["yellow"] if k < 6 else P["red"]
        out.append(box(.235 * math.sin(a), -.053, z + .235 * math.cos(a), .088, .01, h, c, rot=(0, -80 + 20 * k, 0)))
    a = math.radians(-80)
    return _named("body", *out) + _named(
        "needle", box(.11 * math.sin(a), y, z + .11 * math.cos(a), .04, .014, .24, P["black"], rot=(0, -80, 0)),
        cyl(x, y, z, .11, .11, .03, P["black"], rot=(90, 0, 0)))


def b_number_row(v):
    n = int(v or 3)
    out = []
    for k in range(n):                                       # away from her and back, so she never covers one
        i, x, y = k + 1, (k - (n - 1) / 2) * .3, (k - (n - 1) / 2) * .35
        c = (P["red"], P["blue"], P["green"], P["purple"], P["teal"])[k]
        out += _named(f"item{i}", box(x, y + .004, .225, .24, .2, .45, c),
                      box(x, y - .1, .26, .2, .008, .3, P["cream"], text=str(i)))
        out += _named(f"glow{i}", box(x, y - .076, .26, .2, .004, .3, P["flame"], glow=True))
    return out


SHIRT_GAP = (.42, .2)                       # from one shirt to the next: sideways and back
SHIRT_SCALE = {"3": 1.25, "4": .95, "5": .8}       # how big the row is shown: as big as leaves her free and the last shirt in the picture


def b_shirt_row(v):
    """The row in the Laundromat's look (act.ROW_LOOK): the same names as b_number_row, further apart (shirts are wider than
    blocks), on one rail. Its posts go up through the first and the last shirt."""
    n, (dx, dy) = int(v or 3), SHIRT_GAP
    along, slant = math.hypot(dx, dy) * (n - 1) / 2, math.degrees(math.atan2(dy, dx))
    ends = [(s * dx * (n - 1) / 2, s * dy * (n - 1) / 2) for s in (-1, 1)]
    out = _named("body", cyl(0, 0, 1.0825, .035, .035, 2 * along + .08, P["metal"], rot=(0, 90, slant)),
                 *(p for x, y in ends for p in (cyl(x, y, .54, .04, .04, 1.08, P["metal"]), box(x, y, .02, .2, .2, .04, P["grey_d"]))))
    for k in range(n):
        i, x, y = k + 1, (k - (n - 1) / 2) * dx, (k - (n - 1) / 2) * dy
        c = (P["red"], P["blue"], P["green"], P["purple"], P["teal"])[k]
        out += _named(f"item{i}", box(x, y, 1.03, .02, .02, .12, P["metal"]), box(x, y, .8, .24, .1, .38, c),
                      *(box(x + s * .14, y, .9, .13, .09, .11, c, rot=(0, s * 35, 0)) for s in (-1, 1)),
                      box(x, y - .054, .8, .2, .008, .27, P["cream"], text=str(i)))
        out += _named(f"glow{i}", box(x, y - .034, .8, .2, .004, .27, P["flame"], glow=True))
    return out


def b_thermometer(v):
    x, y, z = PIVOTS["thermometer"]["column"]
    out = [box(0, 0, .03, .42, .3, .06, P["wood_d"]), box(0, 0, .57, .34, .06, 1.02, P["wood"]),
           box(0, -.033, .57, .28, .01, .96, P["white"]), box(0, -.04, .6, .11, .01, .84, P["grey"]),
           sph(0, -.05, .16, .18, .1, .18, P["red"])]
    for k in range(8):                                       # no figures: she may say Celsius or Fahrenheit
        c, w = P["blue"] if k < 3 else P["dark"] if k < 5 else P["red"], .05 if k % 2 else .07
        out += [box(s * (.13 - w / 2), -.04, z + .11 * k, w, .01, .022, c) for s in (-1, 1)]
    return _named("body", *out) + _named("column", cyl(x, y, z + .385, .085, .04, .77, P["red"]))


def b_act_globe(v):
    x, y, z = PIVOTS["act_globe"]["ball"]
    r = .33
    out = [box(0, 0, .03, .8, .1, .06, P["wood_d"]), box(0, 0, .03, .1, .8, .06, P["wood_d"]),
           cyl(0, 0, .17, .07, .07, .24, P["gold"]), cyl(0, 0, z, .8, .8, .03, P["gold"], rot=(90, 0, 0))]
    ball = [sph(0, 0, z, 2 * r, 2 * r, 2 * r, "#3f7fd0")]
    for lon, lat, w, h, c in ((-100, 12, .34, .3, "green"), (-35, -18, .26, .34, "tan"), (30, 25, .3, .22, "green"),
                              (85, -10, .4, .24, "green_d"), (150, 15, .24, .32, "tan"), (215, -30, .24, .18, "green")):
        a, b = math.radians(lon), math.radians(lat)          # made-up land: no real country or border
        ball.append(rock(r * .88 * math.cos(b) * math.cos(a), r * .88 * math.cos(b) * math.sin(a),
                         z + r * .88 * math.sin(b), w, .1, h, P[c], rot=(lat, 0, lon - 90)))
    ball.append(sph(0, 0, z + r - .02, .22, .22, .05, P["white"]))
    return _named("body", *out) + _named("ball", *ball)


MORE = {
    "balance_scale": _e("Tipping scale", ["tipping scale"], .95, b_balance_scale, "Science"),
    "needle_gauge": _e("Needle gauge", ["needle gauge"], 1.1, b_needle_gauge, "Science"),
    "number_row": _e("Number row", ["number row"], .45, b_number_row, "Science", "near", "floor", ("3", "4", "5")),
    "shirt_row": _e("Numbered T-shirts", [], 1.1, b_shirt_row, "Science", "near", "floor", ("3", "4", "5")),      # (no words: only act.py puts it on)
    "thermometer": _e("Thermometer", ["thermometer"], 1.08, b_thermometer, "Science"),
    "act_globe": _e("Spinning globe", [], 1.06, b_act_globe, "Science"),      # no words: "globe" is the desk globe
}

import stock_props as _stock  # noqa: E402
_stock.add_more(MORE, __name__)
