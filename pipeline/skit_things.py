"""Skits: the things of a story, and what happens to them.

In the job (plain Python, no Blender) `find("sock", "red")` gives a definition: the user's imported model when it really is that thing,
else a stock prop, else one of the few built by hand here (MADE), else None. It is JSON-able and all that Blender gets to know:
    name, looks, by ("imported" | "stock" | "made"), model {file, format} or parts (stock_props' format)
    face    where eyes fit when the thing is alive, None = it can't be alive: {on: "front" | "top" | "own" (the model has a face),
            x, z = between the eyes, w = how wide the face is, always: True = it has eyes anyway}
    panel   where a text goes, {x, z, w, h}; None = on a white label
    hold    it can be held in the hands
    side    it is long and looks at the camera (a fish, a car): it is turned so that its side shows
    tip     it lies flat (a spoon, a cookie): it is stood up with its top to the camera, or it's a line
    floats  alive it hangs in the air
Lengths in face and panel: 1 = the thing's largest side, z from its bottom, x from its middle.

In Blender:
    thing = Thing(definition, size, alive, text, seed)     size = metres of the largest side
    thing.place(spot, t)                                   first, for every picture: spot = where the middle of its bottom is
    thing.event(name, t, start, end, other)                after it: one of EVENTS
    Shower("rain" | "snow" | "confetti" | "hearts", seed).at(t, start, end)
Everything depends on t alone. The two people stand at x = -.3 and .3 beside Thing.middle (a Vector on the floor); faces are kept free.
"""
import colorsys
import json
import math
import random
import re
from pathlib import Path
from types import SimpleNamespace

try:
    import bmesh
    import bpy
    import numpy as np
    from mathutils import Euler, Matrix
    from mathutils.bvhtree import BVHTree

    import skit_kit as K
    from skit_kit import S, V, mat
except ModuleNotFoundError:                                               # the job: only `find` works
    bpy, V = None, tuple

from skit_story import COPIES, DROP_LANDS

ROOT = Path(__file__).resolve().parent.parent
INK, WHITE, BLUSH = "#241f3d", "#fff8f0", "#ff9cb8"


# ---------------------------------------------------------------- built by hand: what neither the stock nor the packs have

def _p(shape, x, y, z, w, d, h, c, rot=(0, 0, 0), main=False, blank=False, top=(1, 1)):
    """A part like stock_props' (pos = its middle, rot in degrees, top = how wide its far end is, as a share of its foot).
    main = takes the colour asked for; blank = only without a text."""
    return {"shape": shape, "pos": [x, y, z], "size": [w, d, h], "color": c, "rot": list(rot), "main": main, "blank": blank, "top": list(top)}


def _letter():
    lines = [_p("box", -.03 * (i == 3), -.012, .68 - .12 * i, .5 - .16 * (i == 3), .01, .035, "#8a90b8", blank=True) for i in range(4)]
    return [_p("box", 0, 0, .5, .74, .02, 1, "#fff6e0", main=True), *lines,
            _p("sphere", .2, -.02, .14, .16, .05, .16, "#d9524a")]


def _paper():
    lines = [_p("box", -.08 * (i == 4), -.012, .8 - .14 * i, .54 - .16 * (i == 4), .01, .035, "#8a90b8", blank=True) for i in range(5)]
    return [_p("box", 0, 0, .5, .74, .02, 1, "#fffaf0", main=True), *lines]


def _sign():
    return [_p("box", 0, .03, .3, .09, .06, .6, "#8a5a3a"), _p("box", 0, 0, .75, 1, .05, .5, "#6e4a2e"),
            _p("box", 0, -.03, .75, .92, .03, .42, "#fff0c8", main=True)]


def _sock():
    leg = [_p("cylinder", 0, 0, .33 + .13 * i, .3, .26, .135, "#fff0e0" if i % 2 else "#d9524a", main=not i % 2) for i in range(5)]
    return leg + [_p("sphere", .02, 0, .17, .34, .27, .34, "#d9524a", main=True), _p("sphere", .2, 0, .13, .42, .27, .26, "#d9524a", main=True),
                  _p("sphere", .34, 0, .12, .2, .25, .22, "#fff0e0")]


def _shoe():
    laces = [_p("box", .02 + .09 * i, 0, .36 - .055 * i, .035, .28, .035, "#fff8f0", (0, 30, 0)) for i in range(3)]
    return [_p("box", 0, 0, .05, 1, .36, .1, "#fff8f0"), _p("box", -.2, 0, .24, .56, .32, .3, "#4a86d9", main=True),
            _p("sphere", .24, 0, .15, .5, .35, .3, "#4a86d9", main=True), _p("box", .02, 0, .27, .32, .3, .16, "#4a86d9", (0, 30, 0), main=True),
            _p("cylinder", -.27, 0, .4, .34, .28, .06, INK), _p("box", -.2, -.165, .15, .5, .01, .04, "#fff8f0"), *laces]


def _spoon():
    return [_p("sphere", 0, 0, .8, .3, .09, .42, "#c8d0d8", main=True), _p("sphere", 0, -.03, .81, .2, .06, .3, "#7f8a9a"),
            _p("box", 0, 0, .32, .07, .05, .62, "#c8d0d8", main=True), _p("cylinder", 0, 0, .04, .12, .06, .08, "#c8d0d8", main=True)]


def _fork():
    tines = [_p("box", x, 0, .85, .045, .05, .3, "#c8d0d8", main=True) for x in (-.105, 0, .105)]
    return [*tines, _p("box", 0, 0, .68, .26, .05, .1, "#c8d0d8", main=True), _p("box", 0, 0, .32, .07, .05, .64, "#c8d0d8", main=True)]


def _knife():
    return [_p("box", 0, 0, .66, .14, .03, .56, "#c8d0d8"), _p("pyramid", 0, 0, .98, .2, .03, .1, "#c8d0d8"),
            _p("box", 0, 0, .19, .12, .08, .38, "#d9524a", main=True)]


def _umbrella():
    knobs = [_p("sphere", .47 * math.cos(a), .47 * math.sin(a), .66, .05, .05, .05, "#fff0e0") for a in (i * math.tau / 7 for i in range(7))]
    return [_p("cone", 0, 0, .82, 1, 1, .34, "#d9524a", main=True), _p("cone", 0, 0, .925, .42, .42, .15, "#fff0e0"), *knobs,
            _p("cylinder", 0, 0, .45, .035, .035, .8, "#6e4a2e"), _p("box", .05, 0, .04, .13, .04, .04, "#6e4a2e"),
            _p("box", .1, 0, .08, .04, .04, .1, "#6e4a2e")]


def _umbrella_closed():
    return [_p("cone", 0, 0, .55, .24, .24, .72, "#d9524a", (180, 0, 0), main=True), _p("cylinder", 0, 0, .5, .035, .035, 1, "#6e4a2e"),
            _p("box", 0, 0, .7, .22, .22, .05, "#fff0e0"), _p("box", .06, 0, .98, .15, .05, .04, "#6e4a2e"), _p("box", .12, 0, .93, .04, .05, .1, "#6e4a2e")]


def _soup():
    bits = [_p("box", x, y, .425, .1, .1, .05, c, (0, 0, 30)) for x, y, c in ((-.2, -.1, "#6cbf5a"), (.1, -.22, "#f2c94c"), (.2, .08, "#6cbf5a"), (-.08, .14, "#f2c94c"))]
    steam = [_p("sphere", x, 0, z, .07, .05, .2, "#f4f6ff") for x, z in ((-.13, .62), (.02, .74), (.16, .6))]
    return [_p("cylinder", 0, 0, .04, .5, .5, .08, "#4a86d9", main=True), _p("cylinder", 0, 0, .22, 1, 1, .34, "#4a86d9", (180, 0, 0), main=True, top=(.5, .5)),
            _p("cylinder", 0, 0, .4, 1.04, 1.04, .05, "#fff0e0"), _p("cylinder", 0, 0, .415, .9, .9, .05, "#ef7a34"), *bits, *steam]


def _fish_bowl():
    """The water is a solid ball: the fish swims on its front."""
    fish = [_p("sphere", -.05, -.46, .36, .32, .14, .2, "#ef8030"), _p("pyramid", .17, -.45, .36, .2, .08, .16, "#ef8030", (0, -90, 0)),
            _p("pyramid", -.03, -.46, .48, .12, .05, .1, "#d9524a")]
    return [_p("sphere", 0, 0, .42, 1, 1, .84, "#8fd0ee"), _p("cylinder", 0, 0, .82, .62, .62, .07, "#e8f8ff"), _p("cylinder", 0, 0, .83, .5, .5, .06, "#5fb4dc"),
            _p("cylinder", 0, 0, .06, .72, .72, .12, "#e0c08a"), *fish, *(_p("sphere", -.3, -.4, z, r, r, r, "#f4fcff") for z, r in ((.6, .05), (.69, .035)))]


def _hole():
    earth = [_p("rock", .43 * math.cos(a), .43 * math.sin(a), .035, .22, .22, .13 if math.sin(a) > -.3 else .07, ("#8a5a3a", "#6e4a2e", "#9c6b45")[i % 3])
             for i, a in enumerate(i * math.tau / 13 for i in range(13))]
    return [_p("cylinder", 0, 0, .012, .96, .96, .024, "#7a5236"), _p("cylinder", 0, 0, .02, .8, .8, .03, "#14101c"), *earth]


def _fish_food():
    fish = [_p("sphere", -.05, -.37, .42, .34, .05, .2, "#fff8f0", blank=True), _p("pyramid", .17, -.36, .42, .18, .04, .16, "#fff8f0", (0, -90, 0), blank=True)]
    flakes = [_p("box", x, y, .87, .13, .1, .03, c, (20, 0, a)) for x, y, c, a in ((-.15, -.1, "#d9524a", 20), (.08, -.16, "#f2c94c", 60), (.16, .06, "#6cbf5a", 10), (-.04, .08, "#d9524a", 45))]
    return [_p("cylinder", 0, 0, .4, .76, .76, .8, "#ef9440", main=True), _p("cylinder", 0, 0, .8, .8, .8, .08, "#c8d0d8"), _p("cylinder", 0, 0, .82, .66, .66, .08, "#a8552a"),
            _p("cylinder", 0, 0, .03, .8, .8, .06, "#c8d0d8"), *fish, *flakes]


def _glove():
    fingers = [_p("cylinder", x, 0, z, .15, .17, .36, "#4a86d9", (0, turn, 0), main=True) for x, z, turn in ((-.25, .8, -10), (-.085, .87, -3), (.085, .87, 3), (.25, .8, 10))]
    tips = [_p("sphere", x, 0, z, .15, .17, .13, "#4a86d9", main=True) for x, z in ((-.28, .98), (-.095, 1.05), (.095, 1.05), (.28, .98))]
    return [_p("box", 0, 0, .1, .5, .24, .2, "#fff0e0"), _p("box", 0, 0, .44, .62, .24, .5, "#4a86d9", main=True), *fingers, *tips,
            _p("sphere", .4, 0, .5, .2, .2, .42, "#4a86d9", (0, 38, 0), main=True)]


def _gravestone():
    return [_p("box", 0, 0, .05, .86, .4, .1, "#7f8a6a"), _p("box", 0, 0, .4, .68, .2, .66, "#9aa0a8", main=True), _p("cylinder", 0, 0, .73, .68, .5, .2, "#9aa0a8", (90, 0, 0), main=True),
            _p("sphere", -.3, -.14, .12, .22, .16, .16, "#6cbf5a"), _p("sphere", .27, -.15, .11, .26, .16, .14, "#5da24f")]


def _fern():
    fronds = []
    for i in range(9):
        a, low = i * math.tau / 9, i % 2
        for far, z, w, lean in ((.1, .62, .13, 20), (.22, .8 - .06 * low, .16, 50), (.37, .84 - .16 * low, .13, 95)):
            fronds.append(_p("sphere", far * math.cos(a), far * math.sin(a), z, .06, w, .3, "#5da24f" if low else "#3f8a45", (0, lean, math.degrees(a)), main=True))
    return [_p("cylinder", 0, 0, .19, .5, .5, .38, "#c8703f", (180, 0, 0), top=(.72, .72)), _p("cylinder", 0, 0, .41, .56, .56, .1, "#d98452"),
            _p("cylinder", 0, 0, .45, .46, .46, .04, "#5a3424"), *fronds]


def _parcel():
    bow = [_p("sphere", s * .14, -.05, .74, .26, .14, .15, "#d9524a", (0, s * -20, 0)) for s in (-1, 1)]
    return [_p("box", 0, 0, .33, 1, .7, .66, "#c08a52", main=True), _p("box", 0, 0, .335, .13, .72, .68, "#d9524a"), _p("box", 0, 0, .33, 1.01, .72, .1, "#d9524a"),
            *bow, _p("sphere", 0, -.05, .72, .1, .12, .1, "#a83a36")]


def _sandwich():
    fill = (("#6cbf5a", 1.06, .06), ("#d9524a", .94, .08), ("#f2c94c", 1.04, .05), ("#f08fb0", .98, .07))
    parts, z = [_p("box", 0, 0, .1, .96, .8, .2, "#e0ad6a"), _p("box", 0, -.01, .1, .88, .8, .14, "#fff0d0")], .2
    for c, w, h in fill:
        parts.append(_p("box", 0, -.02, z + h / 2, w, .84, h, c))
        z += h
    return parts + [_p("box", 0, 0, z + .1, .96, .8, .2, "#e0ad6a"), _p("box", 0, -.01, z + .1, .88, .8, .14, "#fff0d0"),
                    _p("cylinder", 0, 0, z + .3, .03, .03, .24, "#a8744a"), _p("sphere", 0, 0, z + .42, .14, .14, .14, "#6cbf5a")]


def _blanket():
    fold = [_p("box", 0, 0, .08 + .16 * i, 1 - .04 * i, .7, .15, c, main=i != 1) for i, c in enumerate(("#4f8fc9", "#fff0e0", "#4f8fc9"))]
    rolls = [_p("cylinder", 0, -.35, .08 + .16 * i, .15, .15, .98 - .04 * i, c, (0, 90, 0), main=i != 1) for i, c in enumerate(("#4f8fc9", "#fff0e0", "#4f8fc9"))]
    return fold + rolls + [_p("box", x, 0, .24, .07, .87, .5, "#f2c94c") for x in (-.27, .27)]


def _sponge():
    holes = [_p("sphere", x, -.3, z, .1, .04, .08, "#c99a2a") for x, z in ((-.33, .3), (-.1, .17), (.12, .33), (.34, .2), (-.3, .1))]
    return [_p("box", 0, 0, .21, 1, .6, .42, "#f2c94c", main=True), _p("box", 0, 0, .48, 1, .6, .14, "#3f8a45"), *holes]


def _soap():
    foam = [_p("sphere", x, y, z, r, r, r, "#eaf6ff") for x, y, z, r in ((-.3, -.1, .42, .22), (-.12, 0, .46, .28), (.1, -.08, .43, .18), (.42, -.3, .1, .16), (-.5, -.25, .1, .2))]
    return [_p("box", 0, 0, .18, .8, .6, .34, "#f08fb0", main=True), _p("sphere", 0, 0, .18, 1, .68, .34, "#f08fb0", main=True), *foam]


def _glass():
    return [_p("cylinder", 0, 0, .36, .5, .5, .66, "#4aa3e0", main=True), _p("cylinder", 0, 0, .74, .54, .54, .1, "#dff2fb"),
            _p("cylinder", 0, 0, .03, .5, .5, .06, "#dff2fb"), _p("box", -.12, -.24, .4, .06, .02, .4, "#dff2fb"),
            _p("cylinder", .12, 0, .85, .05, .05, .5, "#d9524a", (0, 15, 0))]


def _remote():
    keys = [_p("box", x, -.08, z, .07, .03, .06, "#d8dce8") for x in (-.1, 0, .1) for z in (.15, .27, .39, .51)]
    return [_p("box", 0, 0, .5, .38, .13, 1, "#4a4a60", main=True), _p("cylinder", -.09, -.08, .88, .1, .1, .04, "#ff4a4a", (90, 0, 0)),
            _p("cylinder", 0, -.08, .69, .2, .2, .03, "#8a90a8", (90, 0, 0)), *keys]


def _toothbrush():
    return [_p("box", 0, 0, .42, .1, .08, .84, "#3fb0a8", main=True), _p("box", 0, 0, .88, .11, .07, .24, "#3fb0a8", main=True),
            _p("box", 0, -.09, .88, .1, .12, .2, "#fff8f0"), _p("sphere", 0, -.16, .92, .12, .09, .16, "#8fcbea")]


def _button():
    holes = [_p("cylinder", x, -.09, .5 + z, .12, .12, .03, INK, (90, 0, 0)) for x in (-.13, .13) for z in (-.13, .13)]
    return [_p("cylinder", 0, 0, .5, 1, 1, .12, "#d9524a", (90, 0, 0), main=True), _p("cylinder", 0, -.05, .5, .72, .72, .06, "#f08fb0", (90, 0, 0)), *holes]


def _ring():
    band = [_p("box", .36 * math.cos(a), 0, .36 + .36 * math.sin(a), .24, .13, .09, "#f2c94c", (0, 90 - math.degrees(a), 0), main=True)
            for a in (i * math.tau / 10 for i in range(10))]
    return band + [_p("pyramid", 0, 0, .8, .3, .3, .16, "#8fe0ff", (180, 0, 0)), _p("cylinder", 0, 0, .92, .3, .3, .08, "#8fe0ff")]


def _snowman():
    buttons = [_p("sphere", 0, y, z, .05, .04, .05, INK) for y, z in ((-.29, .28), (-.235, .56))]
    return [_p("sphere", 0, 0, .24, .62, .58, .5, "#f6faff"), _p("sphere", 0, 0, .55, .46, .44, .38, "#f6faff"), _p("sphere", 0, 0, .8, .34, .34, .3, "#f6faff"),
            _p("cone", 0, -.24, .79, .07, .07, .2, "#ef9440", (90, 0, 0)), _p("cylinder", 0, 0, .67, .36, .36, .08, "#d9524a", main=True),
            _p("box", .12, -.19, .57, .09, .04, .2, "#d9524a", main=True), _p("cylinder", 0, 0, .93, .42, .42, .03, INK), _p("cylinder", 0, 0, 1.02, .26, .26, .18, INK),
            _p("cylinder", -.34, 0, .6, .035, .035, .36, "#6e4a2e", (0, -60, 0)), _p("cylinder", .34, 0, .6, .035, .035, .36, "#6e4a2e", (0, 60, 0)), *buttons]


def _snail():
    whorls = [_p("cylinder", .12, -.2 - .015 * i, .46, w, w, .03, c, (90, 0, 0)) for i, (w, c) in enumerate(((.46, "#ef9440"), (.24, "#8a5a3a")))]
    return [_p("sphere", 0, 0, .1, 1, .3, .2, "#e8c48c"), _p("sphere", .12, 0, .46, .7, .4, .7, "#b0683e", main=True), *whorls,
            _p("sphere", -.4, 0, .28, .26, .28, .42, "#e8c48c"), *(_p("cylinder", x, -.04, .55, .035, .035, .22, "#e8c48c") for x in (-.46, -.33))]


def _butterfly():
    wings = [_p("sphere", s * x, 0, z, w, .05, h, c, (0, s * 25, 0), main=main) for s in (-1, 1) for x, z, w, h, c, main in
             ((.27, .62, .46, .5, "#4a86d9", True), (.21, .26, .32, .36, "#f08fb0", False))]
    dots = [_p("sphere", s * .3, -.03, .66, .17, .04, .2, "#ffe680") for s in (-1, 1)]
    return wings + dots + [_p("sphere", 0, -.03, .45, .11, .12, .62, INK)] + [_p("cylinder", s * .06, -.03, .84, .02, .02, .22, INK, (0, s * 25, 0)) for s in (-1, 1)]


def _bee():
    return [_p("sphere", 0, .05, .4, .74, .8, .7, "#f2c94c", main=True), *(_p("cylinder", 0, y, .4, w, w * .95, .1, INK, (90, 0, 0)) for y, w in ((.12, .76), (.3, .6))),
            *(_p("sphere", s * .36, .12, .78, .5, .1, .34, "#e8f6ff", (0, s * 30, 0)) for s in (-1, 1)),
            *(_p("cylinder", s * .12, -.2, .8, .03, .03, .26, INK, (0, s * 20, 0)) for s in (-1, 1)), *(_p("sphere", s * .165, -.2, .93, .08, .08, .08, INK) for s in (-1, 1))]


def _fish():
    return [_p("sphere", 0, 0, .4, .84, .34, .62, "#ef9440", main=True), _p("pyramid", .48, 0, .4, .5, .08, .34, "#ef9440", (0, -90, 0), main=True),
            _p("pyramid", .02, 0, .76, .34, .06, .24, "#d9524a"), _p("pyramid", .06, -.18, .3, .18, .04, .2, "#d9524a", (0, 100, 0)),
            _p("box", -.12, 0, .4, .07, .345, .5, "#fff0e0"), _p("sphere", -.27, -.115, .47, .13, .06, .13, WHITE), _p("sphere", -.285, -.145, .47, .06, .04, .07, INK),
            _p("sphere", -.41, 0, .34, .07, .12, .06, "#d9524a")]


def _beast(fur, light, ear, snout, tail):
    """An animal that sits and looks at you."""
    ears = {"point": ("pyramid", .17, 1.0, .2, .12, .26, 0), "round": ("sphere", .24, .96, .26, .09, .24, 0),
            "flop": ("sphere", .3, .72, .15, .2, .4, 8), "long": ("sphere", .11, 1.18, .13, .09, .5, 6)}
    shape, x, z, w, d, h, turn = ears[ear]

    def build():
        parts = [_p("sphere", 0, .06, .3, .5, .5, .6, fur, main=True), _p("sphere", 0, -.12, .28, .32, .22, .42, light),
                 _p("sphere", 0, -.04, .75, .62, .48, .5, fur, main=True), _p("sphere", 0, -.26, .66, .26, .1 + snout, .19, light),
                 _p("sphere", 0, -.31 - snout / 2, .7, .09, .06, .07, INK)]
        for s in (-1, 1):
            parts += [_p("sphere", s * .13, -.22, .06, .17, .22, .12, light), _p(shape, s * x, 0, z, w, d, h, fur, (0, s * turn, 0), main=True)]
            if ear != "flop":
                parts.append(_p(shape, s * x, -.045, z - .02, w * .55, d * .7, h * .7, "#f7b0c0", (0, s * turn, 0)))
        if tail == "puff":
            parts.append(_p("sphere", .26, .22, .16, .2, .2, .2, light))
        elif tail:
            parts += [_p("cylinder", .31, .18, .22, .09, .09, .3, tail, (0, 50, 0), main=tail == fur), _p("cylinder", .43, .18, .44, .08, .08, .32, tail, main=tail == fur)]
        return parts
    return build


def _bird(body, belly, beak, wide, comb=None):
    def build():
        parts = [_p("sphere", 0, .05, .4, .66, .64, .64, body, main=True), _p("sphere", 0, -.14, .36, .46, .36, .48, belly),
                 _p("sphere", 0, -.08, .82, .46, .44, .44, body, main=True), _p("cone", 0, -.36, .77, wide, .1, .22, beak, (90, 0, 0)),
                 _p("pyramid", 0, .42, .5, .3, .1, .34, body, (-50, 0, 0), main=True)]
        for s in (-1, 1):
            parts += [_p("sphere", s * .33, .05, .42, .12, .42, .42, body, (0, s * -12, 0), main=True), _p("sphere", s * .14, -.14, .03, .2, .28, .07, beak)]
        return parts + ([_p("sphere", 0, y, 1.05, .07, .14, .17, comb) for y in (-.16, -.04, .08)] if comb else [])
    return build


BEAST_FACE = {"on": "front", "x": 0, "z": .8, "w": .5, "always": True}    # in the parts' units: `find` makes them fractions
BIRD_FACE = {**BEAST_FACE, "z": .89, "w": .42}
MADE = {                                                                  # name: (parts, can be held, face, where a text goes)
    "letter": (_letter, True, None, (0, .56, .66, .5)), "paper": (_paper, True, None, (0, .5, .66, .6)), "sign": (_sign, True, None, (0, .75, .86, .36)),
    "sock": (_sock, True, {"on": "front", "x": 0, "z": .72, "w": .34}), "shoe": (_shoe, True), "spoon": (_spoon, True, {"on": "front", "x": 0, "z": .82, "w": .24}), "fork": (_fork, True), "knife": (_knife, True),
    "fish food": (_fish_food, True, None, (0, .42, .56, .34)), "gravestone": (_gravestone, False, None, (0, .55, .56, .3)),
    "fish bowl": (_fish_bowl, True, {"on": "front", "x": 0, "z": .66, "w": .55}), "hole": (_hole, False), "glove": (_glove, True), "parcel": (_parcel, True),
    "fern": (_fern, True, {"on": "front", "x": 0, "z": .24, "w": .42}),
    "umbrella": (_umbrella, True, {"on": "front", "x": 0, "z": .77, "w": .55}),
    "closed umbrella": (_umbrella_closed, True, {"on": "front", "x": 0, "z": .62, "w": .2}), "soup": (_soup, True, {"on": "front", "x": 0, "z": .24, "w": .6}), "sandwich": (_sandwich, True, {"on": "front", "x": 0, "z": .34, "w": .7}),
    "blanket": (_blanket, True), "sponge": (_sponge, True), "soap": (_soap, True), "glass": (_glass, True), "remote": (_remote, True),
    "toothbrush": (_toothbrush, True), "button": (_button, True), "ring": (_ring, True),
    "snowman": (_snowman, False, {"on": "front", "x": 0, "z": .84, "w": .3, "always": True}),
    "snail": (_snail, True, {"on": "front", "x": -.395, "z": .64, "w": .34, "always": True}), "butterfly": (_butterfly, True, {"on": "own"}),
    "bee": (_bee, True, {"on": "front", "x": 0, "z": .46, "w": .5, "always": True}), "fish": (_fish, True, {"on": "own"}),
    "dog": (_beast("#c98a4a", "#fff0d8", "flop", .16, "#c98a4a"), True, BEAST_FACE), "cat": (_beast("#8a8fa3", "#f4efe6", "point", .06, "#8a8fa3"), True, BEAST_FACE),
    "mouse": (_beast("#a8a4b8", "#f2e8ee", "round", .14, "#f0a0b0"), True, BEAST_FACE), "rabbit": (_beast("#e8dccb", "#fff8f0", "long", .06, "puff"), True, BEAST_FACE),
    "fox": (_beast("#e07a34", "#fff0e0", "point", .18, "#e07a34"), True, BEAST_FACE), "bear": (_beast("#8a5a3a", "#d9a764", "round", .14, "puff"), True, BEAST_FACE),
    "bird": (_bird("#4a9ad9", "#fff0d8", "#ef9440", .14), True, BIRD_FACE), "duck": (_bird("#f2c94c", "#ffe08a", "#ef8030", .28), True, BIRD_FACE),
    "chicken": (_bird("#f6f0e4", "#ffffff", "#f2b84a", .13, "#d9524a"), True, BIRD_FACE),
    "penguin": (_bird("#3a4460", "#fbfbff", "#ef9440", .14), True, BIRD_FACE), "pigeon": (_bird("#8a94a8", "#b4bccb", "#5d636e", .1), True, BIRD_FACE),
}

# ---------------------------------------------------------------- find

# A bare word that stock_props gives something else for ("sponge" -> the dish soap): this one instead. A stock id or a name in MADE.
INSTEAD = {"letter": "letter", "paper": "paper", "note": "paper", "sign": "sign", "sponge": "sponge", "soap": "soap", "glass": "glass", "fork": "fork",
           "vase": "vase", "umbrella": "umbrella", "toothbrush": "toothbrush", "present": "gift_box", "gift": "gift_box", "soup": "soup",
           "fish bowl": "fish bowl", "fishbowl": "fish bowl", "goldfish bowl": "fish bowl", "fish in bowl": "fish bowl", "goldfish in bowl": "fish bowl",
           "gravestone": "gravestone", "tombstone": "gravestone", "grave": "gravestone", "parcel": "parcel", "package": "parcel", "fern": "fern", "vacuum": "robot_vacuum", "vacuum cleaner": "robot_vacuum"}
# Words neither has ("a door" is always a front door or a round one there): the nearest that really is one. Else a name in MADE is found by itself.
ELSE = {"door": "apartment_door", "table": "dining_table", "chair": "dining_chair", "plant": "houseplant", "tree": "oak_tree", "rug": "rug_round",
        "carpet": "rug_round", "cactus": "potted_cactus", "leaf": "giant_leaf", "noodle": "ramen", "beer": "beer_bottle", "wine": "wine_bottle",
        "water": "glass", "sneaker": "shoe", "boot": "shoe", "stocking": "sock", "kitten": "cat", "kitty": "cat", "puppy": "dog", "bunny": "rabbit", "rat": "mouse",
        "hamster": "mouse", "goldfish": "fish", "chick": "duck", "hen": "chicken", "bumblebee": "bee", "remote control": "remote", "quilt": "blanket",
        "towel": "blanket", "tea": "teacup", "dinosaur": "plush_dino", "note": "paper", "card": "letter", "mitten": "glove", "fish flake": "fish food"}
# Two of them when the word is a plural or "pair of": how far the second one stands aside and behind, -1 = it is the
# mirrored one (a left and a right hand)
PAIRS = {"shoe": (.22, .62, 1), "sock": (.5, .34, 1), "glove": (1.1, .1, -1)}
_ABOUT = r"(?:with|about|from|of|for|to|in|on|under|and)"                     # what comes after is another thing's
PAIR_OF = re.compile(rf"^\W*(?:(?!{_ABOUT}\b)[\w'-]+\s+){{0,4}}pairs? of\s+", re.I)
CLOSED = re.compile(r"\b(?:closed|sealed|unopened|(?:(?:that|which) )?(?:nobody|no one) (?:(?:has|had) )?(?:ever )?opened(?: (?:it|yet))*|(?:never|not)(?: been)?(?: yet)? opened)\b", re.I)
ODD = {"plant", "fern", "cloud", "egg", "towel", "mouse", "bee"}          # the packs' look like something else (a plant from space): ours first
SPOILED = {"fbx_format"}                                                  # two packs in one folder share one colour picture: its red sock is blue
SAME = {"dog", "puppy", "mouse", "goldfish", "bee"}                       # imported.NEAREST is good enough: a pug is a dog; an ambulance is no van
KEEPS = {"cage", "pile", "pot", "cup", "board", "bowl"}                   # with imported.HOLDERS: "sock pile", "hamster cage"
HARMLESS = set("empty whole single raw food ingredient misc kitchen bathroom household red low poly model simple basic".split())
FLOATS = {"ghost", "cloud", "balloon", "moon", "sun", "star", "planet", "ufo", "butterfly", "bee", "fairy", "bubble", "heart", "snowflake"}
FACES = {"Animals", "Dinosaurs", "Fantasy & creatures"}                   # the packs' models there have eyes of their own
SMALL = {"Food", "Utensils", "Tools"}
FISHES = {"fish", "shark", "whale", "dolphin", "snake"}
OWN = set("""shy_ghost goose cloud_face googly_vacuum yellow_bird eyelid_duck sun_face boxy_robot robot teddy_bear rubber_duck plush_bunny plush_cat
plush_dino snowman_plush doll jack_in_box jack_o_lantern skull lucky_cat piggy_bank garden_gnome gingerbread_man gummy_bear scarecrow
brain_worker new_year_child shark_plush""".split())                                   # stock props with a face of their own (and the peg people)


def _imported(name, looks, ours):
    """The user's imported model that is this thing and nothing else, or None. ours = what else it would be: where nobody knows how
    tall the model really is, that says whether hands can hold it."""
    import imported as I
    import propwords as PW
    d = I.match(name, looks)
    if not d or d.get("stand_in") and PW.head(name) not in SAME:
        return None
    pack, m = next((pack, m) for pack in I.packs() for m in pack["models"] if m["id"] == d["model"]["id"])
    if pack["id"] in SPOILED:
        return None
    asked = {I._single(w) for w in PW.core_words(name)}
    called = I._name_words(m["name"])
    colours = PW.COLOURS & set(PW.words(f"{name} {looks}"))
    several = {w for w in re.findall("[a-z]+", re.sub("([a-z])([A-Z])", r"\1 \2", m["name"]).lower()) if PW.singular(w) != w} - set(PW.words(name))
    more = several | set(called) - asked - {I._single(w) for w in HARMLESS | PW.COLOURS | PW.SIZES}
    if more and not d.get("stand_in") or not asked <= set(called) and not d.get("stand_in") or colours and not colours & set(called):
        return None
    if m.get("category") == "People" or not all(m.get(k) for k in ("width", "depth", "height")):
        return None
    w, dep, h = m["width"], m["depth"], m["height"]
    if m.get("category") in SMALL:
        small = True
    elif d.get("needs_height"):
        small = bool(ours and ours["hold"])
    else:
        small = max(d["height"], w * d["height"] / h) <= .62
    tip = small and _lies(w, dep, h) and m.get("category") not in FACES
    side = m.get("category") == "Vehicles" or bool(FISHES & set(called))
    if tip:
        dep, h = h, dep
    big = max(w, dep, h)
    if m.get("category") in FACES or "pumpkin" in called:                 # (a carved one)
        face = {"on": "own"}
    elif h < .42 * max(w, dep):
        face = {"on": "top", "x": 0, "z": h / big, "w": .8 * w / big}
    else:
        face = {"on": "front", "x": 0, "z": .62 * h / big, "w": .8 * min(w, h) / big} if w > .4 * h else None
    return {"by": "imported", "model": {k: m[k] for k in ("file", "format")}, "parts": [], "face": face, "panel": None,
            "hold": small, "tip": tip, "side": side}


def _box(parts):
    import stock_props
    x0, x1, y0, y1, z0, z1 = stock_props._measure(parts)
    return x0, z0, x1 - x0, y1 - y0, z1 - z0


def _lies(w, d, h):
    return h < .3 * max(w, d)


def _face(parts, tip=False):
    """Where eyes fit: on top of something flat, else on the biggest part that shows in front, None on something thin."""
    x0, z0, w, d, h = _box(parts)
    if tip:
        return {"on": "front", "x": 0, "z": .55 * d / max(w, d), "w": .8 * min(w, d) / max(w, d)} if min(w, d) > .3 * max(w, d) else None
    big = max(w, d, h)
    if h < .42 * max(w, d):
        return {"on": "top", "x": 0, "z": h / big, "w": .8 * w / big}
    best = None
    for p in parts:
        (x, _, z), (pw, pd, ph), (rx, ry, _) = p["pos"], p["size"], p.get("rot", (0, 0, 0))
        if 60 <= abs(rx) % 180 <= 120:
            ph = pd                                                       # a disc that looks at you
        elif abs(rx) > 15 or abs(ry) > 15:
            continue
        if p["shape"] not in ("box", "sphere", "cylinder", "rock") or min(pw, ph) < .16 * big:
            continue
        if not best or pw * ph > best[0]:
            best = pw * ph, {"on": "front", "x": (x - x0 - w / 2) / big, "z": (z - z0 + .12 * ph) / big, "w": min(pw, 1.3 * ph) / big}
    if best:
        return best[1]
    return {"on": "front", "x": 0, "z": .55 * h / big, "w": .8 * min(w, h) / big} if min(w, h) > .3 * big else None


def _stock(sid, name, looks):
    import stock_props
    d = stock_props.stock_def(sid, name, looks)
    hold = max(d["height"], d["width"]) <= .62
    tip = hold and d["on"] == "table" and _lies(*_box(d["parts"])[2:])
    wide, deep = _box(d["parts"])[2:4]
    side = not tip and sid not in OWN and deep > 1.6 * wide
    face = {"on": "own"} if sid in OWN or sid.startswith("peg_") else _face(d["parts"], tip)
    return {"by": "stock", "parts": d["parts"], "face": face, "panel": None, "hold": hold, "tip": tip, "side": side}


def _made(key, name, looks):
    import propwords as PW
    import stock_props
    build, hold, face, panel = (*MADE[key], None, None)[:4]
    colour = next((stock_props.COLOUR_WORDS[w] for w in PW.words(f"{name} {looks}") if w in stock_props.COLOUR_WORDS), None)
    parts = [{**p, "color": colour if colour and p.pop("main") else p["color"]} for p in build()]
    x0, z0, w, d, h = _box(parts)
    big, mid = max(w, d, h), x0 + w / 2
    if face and "x" in face:
        face = {**face, "x": (face["x"] - mid) / big, "z": (face["z"] - z0) / big, "w": face["w"] / big}
    if panel:
        panel = {"x": (panel[0] - mid) / big, "z": (panel[1] - z0) / big, "w": panel[2] / big, "h": panel[3] / big}
    return {"by": "made", "parts": parts, "face": face or _face(parts), "panel": panel, "hold": hold, "tip": False, "side": False}


def _pair(key, name, looks):
    """Two of them, the face on the front one."""
    one, (x, y, side) = _made(key, name, looks), PAIRS[key]
    parts = [*one["parts"], *({**p, "pos": [side * p["pos"][0] + x, p["pos"][1] + y, p["pos"][2]], "rot": [p["rot"][0], side * p["rot"][1], side * p["rot"][2]]} for p in one["parts"])]
    (x0, _, w, d, h), (x1, _, w1, d1, h1) = _box(one["parts"]), _box(parts)
    big, big1, face = max(w, d, h), max(w1, d1, h1), one["face"]
    face = {**face, "x": (face["x"] * big + x0 + w / 2 - x1 - w1 / 2) / big1, "z": face["z"] * big / big1, "w": face["w"] * big / big1}
    return {**one, "parts": parts, "face": face}


def find(name, looks=""):
    """The definition of a thing (see the top), None when there's no model that really is it.

    stock_props.match alone won't do: a normal video's bare "door" or "chair" is the place's own (it finds nothing), and its words are
    wide on purpose ("sock" -> the pile of socks). Its answers are checked here instead of changed there."""
    import imported
    import propwords as PW
    import stock_props
    name, looks = str(name or ""), str(looks or "")
    said = PW.words(f"{name} {looks}")                                    # "a brown parcel with a red bow" is brown
    looks = " ".join(PW.without_with(said)[len(PW.words(name)):]) if "with" in said[1:] else looks
    if not PW.words(name) or PW.KNOWN.search(name.lower()) or PW.FRANCHISE & set(PW.words(name)):
        return None
    rest = CLOSED.sub(" ", name)
    if PW.head(rest) == "letter" and any(CLOSED.search(re.split(rf"\b{_ABOUT}\b", x, flags=re.I)[0]) for x in (name, looks)):        # nobody can read it: its envelope
        return {**find("envelope", " ".join(w for w in PW.words(f"{rest} {looks}") if w in PW.COLOURS)), "name": name, "looks": looks}
    many = PAIR_OF.sub("", name)
    head = PW.head(many)
    key = head if head in PAIRS else ELSE.get(head)
    if key in PAIRS and (many != name or head not in PW.words(many)) and stock_props.match(many, looks) not in ("baseball_glove", "christmas_stocking"):
        return {"name": name, "looks": looks, **_pair(key, many, looks), "floats": False}        # (nobody knows whether an imported model is one or two)
    if many != name and head == "slipper":                                # a model of those is a pair already
        return {**find(many, looks), "name": name, "looks": looks}
    whole, head = " ".join(PW.core_words(name)), PW.head(name)
    if "glasses" in PW.words(name):                                       # not two of what you drink from
        whole = head = "glasses"
    if "of" in PW.words(name)[1:]:                                        # "bowl of soup" is soup, "glass of water" a glass
        whole = head = next((w for w in PW.core_words(name) if w == "soup"), head)
    sid = stock_props.match(name, looks)
    alone = sid == stock_props.match(head)                                # the other words changed nothing: "love letter" is a letter
    if sid and (last := sid.split("_")[-1]) in imported.HOLDERS | KEEPS and last not in map(PW.singular, PW.words(name)):
        sid = None

    def known(table):
        key = table.get(whole) or alone and table.get(head)
        return key and (_made if key in MADE else _stock)(key, name, looks)
    ours = known(INSTEAD) or sid and _stock(sid, name, looks) or known(ELSE) or known({k: k for k in MADE})
    d = ours if ours and (ours["panel"] or head in ODD) else _imported(name, looks, ours) or ours      # what carries a text is always our own
    return {"name": name, "looks": looks, **d, "floats": head in FLOATS} if d else None


# ---------------------------------------------------------------- the thing in Blender

def _cone(sides, top):
    return lambda bm: bmesh.ops.create_cone(bm, cap_ends=True, segments=sides, radius1=1, radius2=top, depth=2)


SHAPES = {"box": lambda bm: bmesh.ops.create_cube(bm, size=2), "cylinder": _cone(8, 1), "cone": _cone(7, 0), "pyramid": _cone(4, 0),
          "sphere": lambda bm: bmesh.ops.create_uvsphere(bm, u_segments=8, v_segments=5, radius=1),
          "rock": lambda bm: bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1)}
_solids = {}                                                              # each model is loaded and joined once


def _picture(path):
    """The material of a picture on a stock prop: sharp pixels."""
    m = bpy.data.materials.new(path.stem)
    p, tex = K.node(m, "BSDF_PRINCIPLED"), K.tree(m).nodes.new("ShaderNodeTexImage")
    tex.image, tex.interpolation = bpy.data.images.load(str(path), check_existing=True), "Closest"
    p.inputs["Roughness"].default_value = .8
    K.tree(m).links.new(tex.outputs["Color"], p.inputs["Base Color"])
    return m


def _from_parts(parts):
    """All parts as one mesh, drawn like a normal video draws them (blender_sets.p_custom)."""
    bm, slots = bmesh.new(), {}
    uv = bm.loops.layers.uv.new("UVMap")
    for p in parts:
        turn = Euler([math.radians(a) for a in p.get("rot", (0, 0, 0))]).to_matrix().to_4x4()
        place = Matrix.Translation(p["pos"]) @ turn @ Matrix.Diagonal([max(.0015, s / 2) for s in p["size"]] + [1])
        image = p.get("image") and ROOT / p["image"]
        if image and image.exists():
            n = 16 if p.get("round") else 4
            r = 1 if n == 16 else 2 ** .5
            ring = [(r * math.cos(a), r * math.sin(a)) for a in (math.tau * (i + .5) / n for i in range(n))]
            verts = [bm.verts.new(place @ V((x, 0, z))) for x, z in ring]
            faces = [bm.faces.new(verts)]                                 # looks at the camera (-y)
            for corner, (x, z) in zip(faces[0].loops, ring):
                corner[uv].uv = x / 2 + .5, z / 2 + .5
            m = _picture(image)
        else:
            verts = SHAPES.get(p["shape"], SHAPES["box"])(bm)["verts"]
            wide, deep = p.get("top") or (1, 1)                           # how wide its far end is, as a share of its foot
            for v in verts:
                v.co = place @ (V((v.co.x * wide, v.co.y * deep, v.co.z)) if v.co.z > 0 else v.co)
            faces = {f for v in verts for f in v.link_faces}
            m = mat(p["color"], emit=1) if p.get("glow") else mat(p["color"])
        for v in verts:
            v.co.z = max(0, v.co.z) if p.get("cut") else v.co.z           # its lower half is under the ground
        for f in faces:
            f.material_index = slots.setdefault(m, len(slots))
    me = bpy.data.meshes.new("thing")
    bm.to_mesh(me)
    bm.free()
    for m in slots:
        me.materials.append(m)
    return [me]


def _from_file(model):
    """The meshes of an imported model as they stand in its file, without its skeleton."""
    import blender_models
    tops = blender_models.load_model(ROOT / model["file"], model["format"])
    bpy.context.view_layer.update()
    seen, meshes = bpy.context.evaluated_depsgraph_get(), []
    objects = [o for top in tops for o in (top, *top.children_recursive)]
    for o in objects:
        if o.type == "MESH" and not o.hide_render and not any(c.name.startswith("glTF_not") for c in o.users_collection):
            me = bpy.data.meshes.new_from_object(o.evaluated_get(seen), preserve_all_data_layers=True, depsgraph=seen)
            me.transform(o.matrix_world)
            if o.matrix_world.determinant() < 0:
                me.flip_normals()
            me.shade_flat()
            meshes.append(me)
    for o in objects:
        bpy.data.objects.remove(o)
    if not any(len(me.polygons) for me in meshes):
        raise RuntimeError(f"nothing to see in {model['file']}")
    return meshes


def _solid(d, text):
    """The thing's meshes, 1 = its largest side, the middle of its bottom at 0; `tree` finds its surface."""
    key = json.dumps([d.get("model"), d["parts"], d["tip"], d["side"], bool(text)], sort_keys=True)
    if key not in _solids:
        meshes = _from_file(d["model"]) if d.get("model") else _from_parts([p for p in d["parts"] if not (text and p.get("blank"))])
        if d["tip"]:
            for me in meshes:
                me.transform(Matrix.Rotation(math.pi / 2, 4, "X"))
        points = np.array([v.co for me in meshes for v in me.vertices])
        if d["side"] and np.ptp(points[:, 1]) > 1.3 * np.ptp(points[:, 0]):
            for me in meshes:
                me.transform(Matrix.Rotation(math.radians(70), 4, "Z"))
            points = np.array([v.co for me in meshes for v in me.vertices])
        low, high = points.min(0), points.max(0)
        k, base = 1 / max(high - low), V(((low[0] + high[0]) / 2, (low[1] + high[1]) / 2, low[2]))
        faces, n = [], 0
        for me in meshes:
            me.transform(Matrix.Scale(k, 4) @ Matrix.Translation(-base))
            faces += [[n + i for i in f.vertices] for f in me.polygons]
            n += len(me.vertices)
        points = (points - np.array(base)) * k
        _solids[key] = SimpleNamespace(meshes=meshes, points=points, size=V((high - low) * k),
                                       tree=BVHTree.FromPolygons([V(p) for p in points], faces))
    return _solids[key]


def _letters(text, w, h):
    """The text as a flat mesh, as big as fits in w x h, its middle at 0, looking at the camera."""
    lines = text.split(" ", 1) if len(text) > 5 else [text]
    curve = bpy.data.curves.new("text", "FONT")
    curve.body, curve.align_x = "\n".join(lines), "CENTER"
    curve.space_line = .8
    font = Path("C:/Windows/Fonts/ariblk.ttf")
    if font.exists():
        curve.font = bpy.data.fonts.load(str(font), check_existing=True)
    o = bpy.data.objects.new("text", curve)
    me = bpy.data.meshes.new_from_object(o)
    bpy.data.objects.remove(o)
    points = np.array([v.co for v in me.vertices])
    low, high = points.min(0), points.max(0)
    k = min(w / (high[0] - low[0]), h / (high[1] - low[1]))
    me.transform(Matrix.Rotation(math.pi / 2, 4, "X") @ Matrix.Scale(k, 4) @ Matrix.Translation(-V((low + high) / 2)))
    me.materials.clear()
    me.materials.append(None)
    return me


def _pop(x):
    """0 to 1 with a small swing past 1."""
    x = min(1, max(0, x)) - 1
    return 1 + 2.7 * x ** 3 + 1.7 * x ** 2


def _land(since, much=.28):
    """How flat it is, `since` seconds after it touched the ground: down, a bit too long, at rest."""
    return much * math.exp(-7 * since) * math.cos(20 * since) if since >= 0 else 0


class Thing:
    middle = V((0, 0, 0))                                                 # between the two people, on the floor
    grown = None                                                          # where it stands when it has grown; None = behind the two
    many = 0                                                              # so many copies are there already when the scene begins
    rows = ()                                                             # where copies stand; empty = `_spots` finds places

    def __init__(self, definition, size, alive=False, text="", seed=0, grows=False):
        self.d, self.size, self.text, self.seed = definition, size, str(text or "")[:10].strip(), seed
        self.face, self.alive = definition["face"] or {}, bool(alive)
        self.solid = _solid(definition, self.text)
        self.tall = self.solid.size.z
        self.most = size * growth(size) if grows else size
        if self.alive and not self.face:                                  # what lives has eyes, also where `find` saw no good place
            self.face = {"on": "front", "x": 0, "z": .65 * self.tall, "w": .4}
        self.root = K.empty()                                             # stands on its spot; gets squashed
        self.turn = K.empty((0, 0, self.tall / 2), self.root)             # turns round its middle
        self.body = K.empty((0, 0, -self.tall / 2), self.turn)
        self.shown = [self._add(me) for me in self.solid.meshes]
        self.eyes, self.copies, self.puff = [], [], []
        if self.text:
            self._write()
        if self.face.get("on") in ("front", "top") and (self.alive or self.face.get("always")):
            self._look()
        self.hide()

    def _add(self, me):
        o = bpy.data.objects.new(me.name, me)
        o.parent = self.body
        K.stage.collection.objects.link(o)
        return o

    def _front(self, x, z):
        """How far in front its surface is there, None = nothing there."""
        hit = self.solid.tree.ray_cast(V((x, -9, z)), V((0, 1, 0)))[0]
        return hit and hit.y

    def _write(self):
        panel = self.d["panel"]
        if not panel:                                                     # no place for it: on a white label
            w = min(.8, .8 * self.solid.size.x)
            panel = {"x": 0, "z": self.tall * (.26 if self.alive else .45), "w": w, "h": min(.42 * w, .4 * self.tall)}
        x, z, w, h = (panel[k] for k in ("x", "z", "w", "h"))
        spots = [self._front(x + a * w / 2, z + b * h / 2) for a in (-.9, 0, .9) for b in (-.9, 0, .9)]
        y = min([s for s in spots if s is not None], default=0) - .006
        if not self.d["panel"]:
            self.shown.append(K.box(w * 1.1, .012, h * 1.25, (x, y, z - h * .625), mat(WHITE, emit=.3), self.body))
            y -= .014
        letters = K.obj(_letters(self.text, w, h), mat(INK), (x, y, z), self.body)
        letters.visible_shadow = False                                    # they hang before something round
        self.shown.append(letters)

    def _look(self):
        """Eyes where the definition says: whites on something dark or flat and on models, else black dots; a little blush."""
        f, top, stuck = self.face, self.face["on"] == "top", False
        x, w = f["x"], min(f["w"], .9 * self.solid.size.x, 1 / self.most) # (some packs' measures are too wide); it looks out between the two
        gap = .2 * w
        if top:
            spots = [(x + s * gap, -.24 * self.solid.size.y, self.tall) for s in (-1, 1)]
        else:
            heights = [f["z"] + self.tall * up for up in (0, .08, -.08, .16, -.16, -.26)]
            tries = [[(x + s * gap, self._front(x + s * gap, z), z) for s in (-1, 1)] for z in heights]
            spots = next((two for two in tries if None not in (two[0][1], two[1][1])), None)
            if not spots:                                                 # too thin or bent: big ones, stuck on its middle at that height
                stuck, gap = True, .07
                z = self.solid.tree.find_nearest(V((x, 0, f["z"])))[0].z
                row = [i / 60 for i in range(-30, 31) if self._front(i / 60, z) is not None] or [x]
                x = row[len(row) // 2]
                near = [self._front(x + i / 60, z + j / 60) for i in range(-8, 9) for j in range(-4, 5)]
                y = min((n for n in near if n is not None), default=-self.solid.size.y / 2)      # nothing hides them
                spots = [(x + s * gap, y, z) for s in (-1, 1)]
        self.white = stuck or top or self.d["by"] == "imported" or colorsys.rgb_to_hsv(*K.hexc(self._colour())[:3])[2] < .35
        r = .068 if stuck else max(.026, w * (.15 if self.white else .085))
        for ex, y, z in spots:
            around = [self._front(ex + i * r / 2, z + j * r / 2) for i in range(-2, 3) for j in range(-2, 3)] if not top else []
            first = min((n for n in around if n is not None), default=y)
            y = first if first < y - .5 * r else y                        # a leaf or a handle would hide it
            eye = K.empty((ex, y, z + (.75 * r if top else 0)), self.body)
            ball = [K.ball(1, (0, 0, 0), mat(WHITE, emit=.25), eye, (r, r * (.9 if top else .5), r))] if self.white else []
            dot = K.ball(1, (0, 0, 0), mat(INK), eye, (.55 * r, .3 * r, .62 * r) if self.white else (r, .45 * r, 1.35 * r))
            self.eyes.append((eye, dot, -r * (.75 if top else .4) if self.white else 0, r))
            self.shown += [*ball, dot]
        if not top and not stuck:
            for s in (-1, 1):
                bx, bz = x + s * gap * 1.75, spots[0][2] - 1.7 * r
                y = self._front(bx, bz)
                if y is not None and abs(y - spots[0][1]) < .2:
                    self.shown.append(K.ball(1, (bx, y, bz), mat(BLUSH, emit=.3), self.body, (.7 * r, .2 * r, .42 * r)))

    def _colour(self):
        """The colour of the part the eyes are on."""
        near = [p for p in self.d["parts"] if p.get("color")]
        return max(near, key=lambda p: p["size"][0] * p["size"][2])["color"]

    # ---- for every picture

    def hide(self):
        self._show(False)
        for o in self.puff:
            o.hide_render = True
        for copy in self.copies:
            copy.hide()

    def _show(self, on):
        for o in self.shown:
            o.hide_render = not on

    def place(self, spot, t, look=None, yaw=0):
        """It stands (or, alive, breathes, hops, hangs in the air) with the middle of its bottom at `spot`.
        look = where its eyes go, -1 to 1 (left and right in the picture); None = here and there."""
        self.hide()
        self._show(True)
        self.spot, self.yaw, self.flat, self.up = V(spot), yaw, 0, 0
        when = t + 1.3 * self.seed
        if self.alive:
            self.flat = .022 * math.sin(3 * when)
            if self.d["floats"]:
                self.up = .04 + .035 * math.sin(2.1 * when)
            else:                                                         # a hop now and then
                since = when % 3.4 - 2.4
                self.up = .09 * self.size * math.sin(math.pi * since / .3) if 0 < since < .3 else 0
                self.flat += _land(since - .3, .12) + .1 * (S(since, -.16, -.04) - S(since, -.04, .03))
        if self.eyes:
            look = .7 * math.sin(.9 * when) * S(abs(math.sin(.9 * when)), .3, .7) if look is None else look
            shut = max(0, 1 - abs(when % 2.7 - 1.9) / .09)
            for eye, dot, front, r in self.eyes:
                eye.scale = 1, 1, 1 - .88 * shut
                dot.location = .38 * r * look, front, 0
        self._set()
        for copy, spot in zip(self.more(self.many), _spots(self) if self.many else ()):
            copy.place(spot, t)

    def more(self, count):
        """Its first `count` copies."""
        while len(self.copies) < count:
            self.copies.append(Thing(self.d, self.size, self.alive, self.text, self.seed + len(self.copies) + 1))
        return self.copies[:count]

    def _set(self, spot=None, k=1, flat=0, roll=0, on_floor=True):
        """k = how many times as big, flat = squashed (below 0: stretched), roll = turned like a wheel; its lowest point stays down."""
        x, y, z = self.spot if spot is None else spot
        flat = self.flat + flat
        k = max(1e-4, k) * self.size
        wide = 1 / math.sqrt(max(.2, 1 - flat))
        low = 0
        if roll and on_floor:
            p = self.solid.points
            low = (-p[:, 0] * math.sin(roll) + (p[:, 2] - self.tall / 2) * math.cos(roll)).min() + self.tall / 2
        self.root.location = x, y, z + self.up - low * k * (1 - flat)
        self.root.scale = k * wide, k * wide, k * (1 - flat)
        self.root.rotation_euler = 0, 0, self.yaw
        self.turn.rotation_euler = 0, roll, 0

    def _centre(self):
        return self.spot + V((0, 0, self.size * self.tall / 2))

    def _burst(self, t, start, at, size):
        """A puff of small clouds, .45 s long."""
        u = (t - start) / .45
        if not 0 <= u < 1:
            return
        if not self.puff:
            self.puff = [K.ball(1, (0, 0, 0), mat(c, emit=.4)) for c in ("#ffffff", "#ffe9a8", "#ffffff", "#ffd0e0") * 2]
        for i, o in enumerate(self.puff):
            a = math.tau * i / len(self.puff) + self.seed
            far = size * (.2 + .55 * (1 - (1 - u) ** 2))
            o.location = at + V((far * math.cos(a), -.1 * size, far * math.sin(a)))
            o.scale = (size * .16 * math.sin(math.pi * min(1, u * .8 + .2)),) * 3
            o.hide_render = False

    def _side(self):
        """The side it comes from or goes to: its own, in the middle either."""
        x = self.spot.x - self.middle.x
        return math.copysign(1, x) if abs(x) > .1 else 1 if self.seed % 2 else -1

    def event(self, name, t, start, end, other=None):
        """What happens to it from start to end; before and after it's as the event finds and leaves it. After place()."""
        EVENTS[name](self, t, start, end, *([other] if name == "swallow" else []))


# ---------------------------------------------------------------- the events

def appear(it, t, start, end):
    """It grows out of a puff."""
    if t < start:
        return it.hide()
    it._set(k=_pop((t - start) / max(.2, end - start)))
    it._burst(t, start, it._centre(), it.size)


def drop(it, t, start, end):
    """It falls from above the picture, lands at DROP_LANDS of the event and bounces once."""
    if t < start:
        return it.hide()
    lands = start + DROP_LANDS * (end - start)
    u, since = min(1, (t - start) / max(.1, lands - start)), t - lands
    jump = max(0, min(1, since / .26))
    up = 2.8 * (1 - u * u) + .16 * it.size * 4 * jump * (1 - jump)
    it._set(it.spot + V((0, 0, up)), flat=-.14 * u if since < 0 else _land(since) + _land(since - .26, .14))


GROWS = 1.9                                                               # about one step in SIZES: the next scene goes on from there


def growth(size):
    """How many times as big something of this size gets; at most 2.3 m."""
    return max(1, min(GROWS, 2.3 / size))


def grow(it, t, start, end):
    """It gets GROWS times as big in three swellings; it goes to `grown`, or behind the two on the floor, where it covers no face."""
    k = growth(it.size)
    u = (t - start) / max(.1, end - start)
    x, y, z = it.spot
    deep = it.solid.size.y * it.size * k / 2
    goal = V((it.middle.x + .4 * (x - it.middle.x), max(y, it.middle.y + .4 + deep), it.middle.z if it.d["hold"] or z < 1.2 else z))
    goal = goal if it.grown is None else it.grown
    steps = sum(_pop((u - i / 3) * 3.4) for i in range(3)) / 3
    way = S(u, 0, .5)                                                     # back first, before it is big
    hop = V((0, 0, .25 * math.sin(math.pi * way)))
    it._set(it.spot.lerp(goal, way) + hop, k=1 + (k - 1) * steps, flat=_land(t - end, .12))


def shrink(it, t, start, end):
    """It gets as small as it was before it grew."""
    u = (t - start) / max(.1, end - start)
    it._set(k=1 - (1 - 1 / GROWS) * sum(_pop((u - i / 3) * 3.4) for i in range(3)) / 3)


def multiply(it, t, start, end):
    """At each part in COPIES two more jump out of it: beside it where it stands, then on the floor behind the two."""
    copies = it.more(it.many + 2 * len(COPIES))
    if t < start:
        return
    for i, (copy, spot) in enumerate(list(zip(copies, _spots(it)))[it.many:]):
        begin = start + COPIES[i // 2] * (end - start)
        u = min(1, (t - begin) / .38)
        if u > 0:
            copy.place(spot, t)
            over = V((0, 0, .35 * 4 * u * (1 - u)))
            copy._set(it.spot.lerp(spot, u) + over, k=.25 + .75 * u, flat=_land(t - begin - .38), roll=math.tau * u if u < 1 else 0)
    last = max(start + part * (end - start) for part in COPIES if start + part * (end - start) <= t)
    it._set(flat=_land(t - last, .15))


def _spots(it):
    """Where the copies end up: none in front of a face."""
    if it.rows:
        return it.rows[:len(it.copies)]
    (x, y, z), mid = it.spot, it.middle
    wide, deep, high = (max(.12, s * it.size) for s in it.solid.size)
    spots, r = [], random.Random(it.seed)
    if z - mid.z < .95:                                                   # on the floor or a table: a neighbour on each side
        for s in (-1, 1):
            nx = x + s * wide * 1.08
            aside = abs(abs(nx - mid.x) - .3) > wide / 2 + .16            # of both people; else not in them and below their faces
            clear = aside or abs(y - mid.y) > deep / 2 + .18 and (y > mid.y or z + high < mid.z + 1.15)
            if clear and abs(nx - mid.x) + wide / 2 < (.75 if z - mid.z > .3 else 1.3):
                spots.append(V((nx, y, z)))
    row = 0
    while len(spots) < len(it.copies):                                                 # rows behind, each one half a thing further
        for q in (0, -1, 1, -2, 2):
            back = mid.y + max(.4, y - mid.y) + deep / 2 + .1 + row * deep * 1.05
            nx = mid.x + (q + .5 * (row % 2)) * max(wide * 1.1, .3)
            if abs(nx - mid.x) < 1.35:
                spots.append(V((nx, min(back, mid.y + 1.6), mid.z + (row // 3) * high + (r.random() * .01))))
        row += 1
    return spots[:len(it.copies)]


def shake(it, t, start, end):
    """It trembles, more and more, then stops."""
    much = S(t, start, start + .3) * (1 - S(t, end - .15, end))
    it._set(it.spot + V((.035 * it.size * much * math.sin(47 * t), 0, 0)), flat=.05 * much * math.sin(39 * t), roll=.09 * much * math.sin(53 * t))


def roll_in(it, t, start, end):
    """It comes rolling from outside the picture and rocks to a stop at its spot."""
    if t < start:
        return it.hide()
    u = min(1, (t - start) / max(.1, end - start))
    left = (1 - u) ** 2                                                   # of the way: it gets slower
    way = it._side() * max(1.6, abs(it.spot.x - it.middle.x) + 1.4)
    around = max(1, round(abs(way) / (math.pi * .8 * it.size)))           # whole turns: it ends upright
    rock = .16 * math.exp(-5 * (t - end)) * math.sin(14 * (t - end)) if t > end else 0
    it._set(it.spot + V((way * left, 0, 0)), roll=math.copysign(math.tau * around * left, way) + rock)


def fly_off(it, t, start, end):
    """It ducks, then flies up and back, out of the picture."""
    if t >= end:
        return it.hide()
    u = S(t, start, start + .2)
    v = max(0, (t - start - .2) / max(.1, end - start - .2))
    side = it._side()
    away = V((side * (1.5 * max(0, v - .5) ** 2 + .05 * math.sin(9 * v)), .5 * v, 3 * v * v))
    it._set(it.spot + away, flat=.22 * u * (1 - min(1, 4 * v)) - .16 * min(1, 3 * v), roll=side * .35 * min(1, 2 * v), on_floor=False)


def vanish(it, t, start, end):
    """It is gone at once, in a puff, and its copies too."""
    for copy in it.copies[:it.many]:
        vanish(copy, t, start, end)
    u = (t - start) / .16
    if u >= 1:
        it.hide()
    elif u > 0:
        it._set(k=1 + .2 * math.sin(math.pi * u) - u ** 3, flat=-.3 * u)
    it._burst(t, start + .05, it._centre(), it.size)


def pop_up(it, t, start, end):
    """It jumps up from below, out of the floor or from behind the table."""
    if t < start:
        return it.hide()
    u = _pop((t - start) / .28)
    it._set(it.spot - V((0, 0, (1 - u) * (it.size * it.tall + .05))), flat=-.25 * (1 - u) + _land(t - start - .28, .16))


def swallow(it, t, start, end, other):
    """It opens wide, `other` (placed before) flies in, gulp at `end`; then it is rounder."""
    u = S(t, start, end)
    if other:
        if t >= end:
            other.hide()
        elif u > 0:
            goal = it.spot + V((0, -.1 * it.size * it.solid.size.y, .55 * it.size * it.tall))
            arc = V((0, -.15, .12)) * 4 * u * (1 - u)                       # low: not over a face
            other._set(other.spot.lerp(goal, u) + arc, k=1 - .8 * u ** 3, roll=5 * u, on_floor=False)
    wide = S(t, start, start + .25) * (1 - S(t, end - .05, end + .05))
    it._set(k=1 + .18 * S(t, end, end + .15), flat=-.2 * wide + _land(t - end, .34) * S(t, end, end + .13))


EVENTS = {f.__name__: f for f in (appear, drop, grow, shrink, multiply, shake, roll_in, fly_off, vanish, pop_up, swallow)}


# ---------------------------------------------------------------- weather and parties

def _heart(bm):
    edge = [(0, -.95), (.62, -.32), (.95, .2), (.82, .66), (.42, .8), (0, .42), (-.42, .8), (-.82, .66), (-.95, .2), (-.62, -.32)]
    back, front = ([bm.verts.new((x, y, z)) for x, z in edge] for y in (.25, -.25))
    bm.faces.new(front)
    bm.faces.new(back[::-1])
    for i in range(10):
        j = (i + 1) % 10
        bm.faces.new((front[i], back[i], back[j], front[j]))
    bmesh.ops.triangulate(bm, faces=bm.faces[:2])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)


def _flake(kind, r):
    if kind == "rain":
        return K.box(.016, .016, .14, (0, 0, 0), mat("#8fc4ff", emit=.5))
    if kind == "snow":
        return K.ball(1, (0, 0, 0), mat("#ffffff", emit=.5), scale=(r.uniform(.014, .026),) * 3)
    if kind == "confetti":
        return K.box(.045, .008, .03, (0, 0, 0), mat(r.choice(("#ff5f7a", "#ffd23f", "#4fc3f7", "#7ddb6a", "#c58bff")), emit=.35))
    return K.obj(K.mesh(("heart",), _heart), mat(r.choice(("#ff5f8a", "#ff8fb0", "#e23b4e")), emit=.45), (0, 0, 0), scale=(r.uniform(.045, .085),) * 3)


class Shower:
    """rain, snow, confetti (a burst that settles on the floor) or hearts (they float up). Nothing in front of a face."""
    KINDS = {"rain": (90, 5.0, 0, 3), "snow": (90, .7, 0, 3), "confetti": (220, 1.3, 0, 2.6), "hearts": (24, .8, .8, 2.5)}
    #        how many, metres a second, from how low to how high

    def __init__(self, kind, seed=0, low=None):
        """low = from how high hearts go up, for faces that are somewhere else than usual."""
        r = random.Random(f"{kind} {seed}")
        self.kind, (count, self.speed, self.low, self.high) = kind, self.KINDS[kind]
        self.low = low or self.low
        self.bits = []
        for _ in range(count):
            wide = .8 if kind == "hearts" else 1.5
            x, y = r.uniform(-wide, wide), r.uniform(-.6, 1.4)
            while y < .2 and abs(abs(x) - .3) < .24:                      # in front of the people: only beside the faces
                x = r.uniform(-wide, wide)
            o = _flake(kind, r)
            o.visible_shadow = False
            self.bits.append((o, x, y, r.random(), r.uniform(0, math.tau), o.scale.x))
        self.hide()

    def hide(self):
        for o, *_ in self.bits:
            o.hide_render = True

    def at(self, t, start, end):
        """It begins at start (rain and snow that begin with the scene are already falling); at end nothing new comes, what is in the
        air goes on."""
        self.hide()
        once, way = self.kind == "confetti", self.high - self.low
        long = way / self.speed
        already = start <= 0 and self.kind in ("rain", "snow")
        for o, x, y, u, turn, size in self.bits:
            first = start + u * (min(1.2, end - start) if once else long) - (long if already else 0)
            rounds = 0 if once else math.floor((min(t, end) - first) / long)
            begin = first + max(0, rounds) * long
            gone = (t - begin) * self.speed                               # metres since it set off
            if gone < 0 or begin > end or gone >= way and not once:
                continue
            sway = {"rain": 0, "snow": .1, "confetti": .06, "hearts": .035}[self.kind] * math.sin(2 * t + turn)
            z = self.low + gone if self.kind == "hearts" else self.high - gone
            spin = (0, 0, 0)
            if self.kind == "hearts":                                     # it swells up, and is small again at the top
                o.scale = (size * S(gone, 0, .2) * (1 - S(gone, way - .3, way)) + 1e-4,) * 3
                spin = 0, .25 * math.sin(2 * t + turn), 0
            elif once and z > .012:
                spin = 5 * t + turn, 3 * t, turn
            elif once:                                                    # on the floor
                sway, z, spin = 0, .012, (math.pi / 2, 0, turn)
            o.hide_render = False
            o.location = V(Thing.middle) + V((x + sway, y, z))
            o.rotation_euler = spin
