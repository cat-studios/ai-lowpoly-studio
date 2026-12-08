"""Stock props, part 14: dreamcore and suburb pieces (2026-12-08, the dreamcore places round): a two-storey house,
a black monolith, a flight of stairs, a cloud puff, a tiled block with round holes, a round door and a far city
skyline. Rules: stock_props.py's docstring.
"""
from stock_props import P, _e, box, cone, cyl, pyr, sph  # noqa: F401


def _c(v, opts, default):
    return opts.get(v, default)


# --------------------------------------------------------------------------- suburb
def b_house_two(v):
    wall = _c(v, {"pink": "#f4b8c8", "blue": "#a8c8e8", "yellow": "#f2dc8a", "mint": "#b8e8cc"}, P["white"])
    roof = _c(v, {"pink": "#8a5a6a", "blue": P["navy"], "yellow": P["brown"], "mint": "#4a6a5a"}, P["grey_d"])
    w, d, h = 6.4, 5.4, 5.8
    out = [box(0, 0, h / 2, w, d, h, wall, main=True), pyr(0, 0, h + 1.3, w + .4, d + .4, 2.6, roof),
           box(0, 0, .1, w + .3, d + .3, .2, P["grey"]),                      # foundation
           box(0, -d / 2 - .01, 1.05, 1.0, .03, 2.1, P["wood_d"]),            # door
           box(0, -d / 2 - .35, 2.25, 1.6, .7, .08, roof),                    # porch roof
           box(0, -d / 2 - .4, .08, 1.6, .8, .16, P["grey"])]                 # step
    for x in (-2.2, 2.2):
        out.append(box(x, -d / 2 - .01, 1.5, 1.1, .03, 1.1, P["sky"]))
    for x in (-2.2, 0, 2.2):
        out.append(box(x, -d / 2 - .01, 4.2, 1.1, .03, 1.1, P["sky"]))
    return out + [box(2.0, .6, h + 1.6, .5, .5, 1.6, P["red_d"])]             # chimney


# --------------------------------------------------------------------------- dreamcore
def b_monolith(v):
    return [box(0, 0, 1.8, 1.2, .35, 3.6, "#141418", main=True), box(0, 0, .04, 1.5, .6, .08, "#2a2a30")]


def b_stairs(v):
    c = _c(v, {"concrete": "#b8b4ac", "mint": "#a8e0cc", "pink": P["pink_l"]}, P["white"])
    rail = _c(v, {"white": "#d8d8d8"}, P["metal"])
    out = []
    for k in range(9):                                       # up and away from the camera
        out.append(box(0, k * .32, .09 + k * .18, 1.8, .32, .18 * (k + 1), c, main=(k == 0)))
    for x in (-.95, .95):
        out += [box(x, k * .64, .55 + k * .36, .05, .05, 1.0, rail) for k in range(5)]
        out.append(box(x, 1.3, 1.65, .06, 3.0, .06, rail, rot=(31, 0, 0)))
    return out


def b_cloud_puff(v):
    c = _c(v, {"pink": "#ffd8e8", "grey": "#c8ccd4"}, "#fbfbff")
    return [sph(0, 0, .55, 1.8, 1.4, 1.1, c, main=True), sph(-.9, .1, .4, 1.3, 1.1, .8, c),
            sph(.95, -.05, .42, 1.4, 1.1, .85, c), sph(.3, .2, .85, 1.1, 1.0, .8, c),
            sph(-.4, -.1, .8, .9, .8, .7, c)]


def b_tile_block(v):
    c = _c(v, {"pink": P["pink_l"], "teal": "#8fd8d0", "white": "#eef2f0"}, "#3a5aa0")
    grout = "#1e2e5a" if v in (None, "", "navy") else "#ffffff"
    hole = _c(v, {"navy": "#0a1024"}, "#2a3a4a")
    s = 2.4
    out = [box(0, 0, s / 2, s, s, s, c, main=True)]
    for k in range(1, 6):                                    # grout lines on the front and right faces
        t = -s / 2 + k * s / 6
        out += [box(t, -s / 2 - .006, s / 2, .02, .01, s, grout), box(0, -s / 2 - .006, s / 2 + t, s, .01, .02, grout),
                box(s / 2 + .006, t, s / 2, .01, .02, s, grout), box(s / 2 + .006, 0, s / 2 + t, .01, s, .02, grout)]
    out.append(cyl(0, -s / 2 - .012, s * .55, 1.1, 1.1, .02, hole, rot=(90, 0, 0)))
    return out + [cyl(s / 2 + .012, 0, s * .55, 1.1, 1.1, .02, hole, rot=(0, 90, 0))]


def b_round_door(v):
    c = _c(v, {"yellow": "#f2d870", "teal": "#7ad0c8"}, "#f4a0b8")
    return [cyl(0, 0, 1.15, 2.4, 2.4, .2, P["white"], rot=(90, 0, 0)),                 # frame
            cyl(0, -.06, 1.15, 2.1, 2.1, .14, c, rot=(90, 0, 0), main=True),
            cyl(0, -.14, 1.35, .6, .6, .03, P["white"], rot=(90, 0, 0)),               # porthole
            cyl(0, -.16, 1.35, .48, .48, .03, P["glass"], rot=(90, 0, 0)),
            box(.65, -.16, 1.0, .1, .06, .25, P["metal"])]


def b_city_skyline(v):
    night = v == "night"
    c = "#2a3048" if night else "#a8b8cc"
    out = []
    xs = [(-14, 6, 3), (-10.5, 10, 3.5), (-7, 7, 2.5), (-4, 14, 3), (-.5, 9, 3.5), (3, 12, 2.5), (6, 8, 3),
          (9.5, 13, 3.5), (13, 7, 3)]
    for i, (x, h, w) in enumerate(xs):
        out.append(box(x, 0, h / 2, w, 1.5, h, c, main=(i == 0)))
        if night:
            out += [box(x - w / 4 + (k % 2) * w / 2, -.76, 1.5 + (k // 2) * 2.2, .5, .02, .6, P["glowy"], glow=True)
                    for k in range(int(h // 2.2) * 2) if (k * 7 + i) % 3]
    return out


MORE = {
    "house_two": _e("Two-storey house", ["two storey house", "two story house", "pastel house", "suburb house",
                                         "suburban home", "pink house"], 8.6, b_house_two, "Buildings", "far",
                    "floor", ("white", "pink", "blue", "yellow", "mint"), ("dog", "doll", "haunted", "light", "tree")),
    "monolith": _e("Monolith", ["monolith", "black monolith", "black slab"], 3.6, b_monolith, "Nature", "near"),
    "stairs": _e("Stairs", ["stairs", "staircase", "stairway", "flight of stairs", "steps"], 1.6, b_stairs, "Home",
                 "near", "floor", ("white", "concrete", "mint", "pink"), ("pyramid", "temple", "dance", "baby",
                                                                          "first", "next")),
    "cloud_puff": _e("Cloud", ["cloud", "clouds", "cloud puff", "fluffy cloud"], 1.2, b_cloud_puff, "Nature", "far",
                     "floor", ("white", "pink", "grey"), ("computing", "storage", "saas", "word", "tag")),
    "tile_block": _e("Tiled block", ["tiled block", "tile block", "tiled pillar", "tiled cube"], 2.4, b_tile_block,
                     "Buildings", "near", "floor", ("navy", "pink", "teal", "white")),
    "round_door": _e("Round door", ["round door", "circular door", "porthole door"], 2.4, b_round_door, "Home",
                     "wall", "floor", ("pink", "yellow", "teal")),
    "city_skyline": _e("City skyline", ["skyline", "city skyline", "distant city"], 14.0, b_city_skyline,
                       "Buildings", "far", "floor", ("day", "night")),
}

import stock_props as _stock  # noqa: E402
_stock.add_more(MORE, __name__)
