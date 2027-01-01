"""Stock props, part 17: more models of the handmade story videos (2027-01-01), built from the same numbers as there, with
stock_story.py's shapes. The plush shark first. Rules: stock_props.py's docstring.
"""
import math

from stock_props import _e
from stock_story import FRONT, INK, WHITE, ball, slab, tube


def squash(p, x=1, y=1):
    """A part made narrower along its own sides: a fin is a flat cone."""
    return dict(p, size=[p["size"][0] * x, p["size"][1] * y, p["size"][2]])


def _bow(c, r, at):
    x, y, z = at
    return [tube(r * .25, r, at, c, r * .75, (0, s * 90, 0)) for s in (-1, 1)] + [ball(r * .36, at, c)]


# --------------------------------------------------------------------------- soft toys
def b_shark_plush(v):
    """Lies on its belly, its nose to the left. "bow" = the one from the story."""
    c, white = "#6fa8dc", "#f7f4ee"
    out = [ball(.16, (0, 0, 0), c, (1.75, .85, .92), main=True), ball(.145, (-.02, -.012, -.03), white, (1.70, .95, .80)),
           squash(tube(.075, .17, (.03, 0, .11), c, .005, (0, 26, 0), main=True), y=.28),
           tube(.085, .18, (.22, 0, 0), c, .02, (0, 90, 0), main=True)]
    out += [squash(tube(.055, .17, (.37, 0, 0), c, .004, (0, a, 0), main=True), y=.3) for a in (29, 151)]
    out += [squash(tube(.06, .16, (-.04, q * .10, -.05), c, .004, (-q * 120, 29, 0), main=True), x=.8) for q in (-1, 1)]
    for q in (-1, 1):
        out += [ball(.027, (-.165, q * .100, .045), INK, (1, .7, 1.1)), ball(.009, (-.172, q * .120, .058), "#ffffff"),
                ball(.024, (-.125, q * .122, .002), "#ff8fa6", (1, .5, .7))]
        out += [slab(.042, .014, .012, (x, q * y, -.030), INK, (0, a, -q * 30)) for x, y, a in ((-.205, .092, 28), (-.170, .110, -20))]
    return out + (_bow("#ff7fb0", .09, (-.12, -.02, .16)) if v == "bow" else [])


# --------------------------------------------------------------------------- the catalogue
MORE = {
    # ("bl haj" is what a file name leaves of it)
    "shark_plush": _e("Shark plush", ["shark plush", "plush shark", "shark plushie", "plushie shark", "toy shark", "shark toy",
                                      "stuffed shark", "shark stuffed animal", "cuddly shark", "fluffy shark", "blahaj",
                                      "blahaj plush", "blahaj plushie", "blahaj shark", "bl haj"], .42, b_shark_plush, "Toys",
                      "near", "floor", ("plain", "bow")),
}

import stock_props as _stock  # noqa: E402
_stock.add_more(MORE, __name__)
