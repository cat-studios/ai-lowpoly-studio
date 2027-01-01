"""Skits, inside Blender: the eight places of the stories, and their light.

    light = lights(stage)                 once, before the first room: the lamps, the sky and all that shines by itself
    light("evening", face=.35)            every room, window and street lamp follows; face = a soft light on the faces, without shadow
    room = build(stage, "kitchen", seed)  hidden; the same seed always gives the same room
    room.show(True)                       all rooms stand on the same spot: show one, hide the others

People stand at about x = -.3 and .3, y = 0, and face -y; the cameras stand at y = -1.3 to -3.4.
Nothing stands in |x| < 1, y -.4 to .8, except what is asked for: `table(True)` and `bed(x)`.
What is behind people keeps low, or stays 0.7 m off the middle: nothing grows out of a head.
Surfaces that lie on each other are 12 mm apart or more, else they flicker.

What a Room knows, in metres:
    spots       {"beside", "between", "table", "floor", "behind", "window": (x, y, z)}: the bottom middle of a thing put there.
                window = outside, behind the glass (outdoors and in the hallway: further away). With the bed in the middle
                "table" and "between" are on the blanket, "beside" and "floor" next to the bed.
    window      (x, z of the lower edge, width, height) of its window, None = has none
    table(on)   the table in front of them, for the pose `counter` and for things on the spot "table"; closed at the front.
                table_top = its height; its top reaches from y = -.66 to -.18
    couch(on)   living room: False = its couch is gone, because people sit on one in the middle (skit_scene builds it, in couch_colours)
    bed(x)      bedroom: the bed stands in the middle, its own middle at x; None = it stands at the wall. Somebody in it sits at
                y = BED_Y, alone at the bed's x, two at x - BED_X and x + BED_X. The blanket's top is at z = BED_TOP.
    door(k)     hallway: 0 = closed, 1 = wide open, away from the people
    beyond(p)   hallway: what is behind the door, any place in PLACES; None = the street
"""
import math
import random
from types import SimpleNamespace

import bpy

from skit_kit import V, ball, box, cup, cyl, empty, hexc, into, link, mat, mesh, node, obj, stage, tree
from skit_places import _checker

UP = (math.pi / 2, 0, 0)                                                  # lays a cylinder so that its round face looks at the camera
WHITE, INK, WOOD, WOOD_DARK, STEEL = "#f4efe6", "#241f3d", "#a8693f", "#8a5232", "#9aa3ad"
TABLE_TOP = .78
BED_Y, BED_X, BED_TOP = .75, .30, .63

# ---- light

# fill colour and strength, sun colour and strength, how the sun is turned, rim colour and strength, colour of the light on faces
LIGHTS = {
    "day": ((.95, .92, .95), .55, (1, .95, .85), 2.0, (.75, .35, 0), (1, .85, .75), .6, (1, .9, .82)),
    "cosy": ((.95, .80, .78), .50, (1, .86, .68), 1.9, (.75, .35, 0), (1, .72, .70), .6, (1, .9, .82)),
    "evening": ((.95, .68, .62), .45, (1, .66, .42), 1.9, (1.05, .6, 0), (1, .55, .6), .8, (1, .85, .75)),
    "night": ((.40, .42, .75), .55, (.72, .76, 1), 1.5, (.75, .35, 0), (.55, .55, 1), 1.2, (1, .9, .85)),
    "dark": ((.30, .32, .62), .36, (.62, .68, 1), .75, (.75, .35, 0), (.5, .52, 1), 1.0, (.75, .82, 1)),
}
# What shines by itself, in the order of LIGHTS. Stars have the colour of the sky by day: they can't be seen.
GLOWS = {
    "sky": ("#a8dcf5", "#ffe6c0", "#ffb27a", "#1c2454", "#10163a"),
    "star": ("#a8dcf5", "#ffe6c0", "#ffb27a", "#fff6d8", "#c9d2ff"),
    "orb": ("#fff2b0", "#fff0b8", "#ffe08a", "#fff3c4", "#dfe6ff"),         # the sun or the moon
    "cloud": ("#ffffff", "#fff6e6", "#ffd9b8", "#3a4580", "#1e2650"),
    "pane": ("#8fc4dc", "#ffe2a0", "#ffd98a", "#ffd98a", "#2a3260"),        # the windows of houses
    "shade": ("#fff0d0", "#ffd98a", "#ffd98a", "#ffd98a", "#5a5570"),       # lamps
    "space": ("#1a2058", "#241f58", "#38204f", "#10143c", "#0a0d28"),
}


def _glow(colour):
    """A flat colour that shines by itself and takes no light."""
    m = bpy.data.materials.new("glow")
    nodes = tree(m).nodes
    nodes.clear()
    shine, out = nodes.new("ShaderNodeEmission"), nodes.new("ShaderNodeOutputMaterial")
    tree(m).links.new(shine.outputs[0], out.inputs[0])
    shine.inputs[0].default_value = hexc(colour)
    return m


def lights(stage):
    """Makes the lamps and the sky; gives back light(name, face)."""
    def lamp(name, soft, shadow=False):
        d = bpy.data.lights.new(name, "SUN")
        d.angle, d.use_shadow, d.shadow_filter_radius = soft, shadow, 0
        o = bpy.data.objects.new(name, d)
        stage.scene.collection.objects.link(o)
        return o

    world = stage.scene.world = bpy.data.worlds.new("world")
    air = node(world, "BACKGROUND").inputs
    key, rim, front = lamp("key", 0, shadow=True), lamp("rim", .2), lamp("faces", .3)    # a soft shadow speckles at one sample
    rim.rotation_euler, front.rotation_euler = (-1.0, -.5, 0), (1.15, -.2, 0)
    stage.glows = {name: _glow(colours[0]) for name, colours in GLOWS.items()}

    def light(name, face=.35, wet=0):
        """wet: up to 1 = rain or snow: a grey sky without sun or moon, and less light."""
        fill, strength, sun, power, turned, edge, edge_power, skin = LIGHTS[name]
        air[0].default_value, air[1].default_value = (*fill, 1), strength
        key.data.color, key.data.energy, key.rotation_euler = sun, power, turned
        rim.data.color, rim.data.energy = edge, edge_power
        front.data.color, front.data.energy = skin, face
        for glow, colours in GLOWS.items():
            node(stage.glows[glow], "EMISSION").inputs[0].default_value = hexc(colours[list(LIGHTS).index(name)])
        if wet:
            key.data.energy *= 1 - .45 * wet
            node(world, "BACKGROUND").inputs[1].default_value *= 1 - .1 * wet
            above = hexc(GLOWS["sky"][list(LIGHTS).index(name)])
            grey = [c * .62 + .38 * k * sum(above[:3]) / 3 for c, k in zip((sum(above[:3]) / 3 * .8,) * 3, (.8, .95, 1.1))]
            for glow, part in (("sky", 1), ("orb", 1), ("star", 1), ("cloud", .82)):
                node(stage.glows[glow], "EMISSION").inputs[0].default_value = [
                    a + (b * part - a) * wet for a, b in zip(node(stage.glows[glow], "EMISSION").inputs[0].default_value, (*grey, 1 / part))]
    light("day")
    return light


# ---- colours: wall, two of the floor, the big piece, curtains and small pieces, rug. Walls keep away from purple and brown
# hair and from a black and a pink shirt.

INDOORS = ("wall", "floor", "floor2", "main", "second", "rug")
PALETTES = {
    "living_room": (INDOORS, (
        ("#8fb7a8", "#b67a4c", "#a96d42", "#d98d7e", "#e9b44c", "#e9dcc6"),
        ("#a9c4e6", "#caa074", "#bd9467", "#e9b44c", "#fff0e0", "#d98d7e"),
        ("#f0d08c", "#b67a4c", "#a96d42", "#4f8f8a", "#c96f62", "#f3e4cd"),
        ("#9db4d9", "#a9785a", "#9d6d50", "#5d9e8a", "#e9b44c", "#d98d7e"),
        ("#f0c98c", "#a9785a", "#9d6d50", "#5d6aa8", "#4f8f8a", "#c96f62"),
        ("#c3d6a4", "#b98a58", "#ad7f4f", "#c96f62", "#fff0e0", "#e9b44c"))),
    "bedroom": (INDOORS, (
        ("#a9c4e6", "#c9a27a", "#bd956d", "#6f7fc4", "#fff0e0", "#e9b44c"),
        ("#f3dcb0", "#b67a4c", "#a96d42", "#4f8f8a", "#c96f62", "#e9dcc6"),
        ("#a8d3c6", "#c9a27a", "#bd956d", "#d98d7e", "#5d6aa8", "#fff0e0"),
        ("#c8d9ef", "#a9785a", "#9d6d50", "#b04d6a", "#6f7fc4", "#e9b44c"),
        ("#f0c98c", "#a9785a", "#9d6d50", "#5d6aa8", "#e9b44c", "#8fc7c0"))),
    "kitchen": (INDOORS, (
        ("#f3dcb0", "#f3e4cd", "#c96f62", "#4f8f8a", "#e9b44c", "#66aaa3"),
        ("#bfe0d6", "#f3e4cd", "#7fa9b8", "#e0a94c", "#c96f62", "#edc06f"),
        ("#f3dfa6", "#f4efe6", "#8fb7a8", "#4f7f9c", "#c96f62", "#6a97b3"),
        ("#c4d9f0", "#f3e4cd", "#d9a06a", "#c96f62", "#fff0e0", "#dc8f80"),
        ("#f0c98c", "#f4efe6", "#93a3c9", "#5d6aa8", "#4f8f8a", "#7f8cc4"))),
    "office": (INDOORS, (
        ("#d8dfe8", "#8d97a8", "#838da0", "#7d8fb0", "#c96f62", "#5d6aa8"),
        ("#bcd8d2", "#a59a8c", "#998e80", "#4f8f8a", "#e9b44c", "#e9dcc6"),
        ("#f0dcb4", "#8d97a8", "#838da0", "#c98a4c", "#4f8f8a", "#7f9cb8"),
        ("#b9cce6", "#b98a58", "#ad7f4f", "#5d6aa8", "#e9b44c", "#fff0e0"),
        ("#dfe3c8", "#8f9a94", "#848f89", "#6d9a72", "#c96f62", "#e9b44c"))),
    "hallway": (INDOORS, (
        ("#f0d08c", "#b67a4c", "#a96d42", "#4f8f8a", "#5d6aa8", "#c96f62"),
        ("#a9c4e6", "#caa074", "#bd9467", "#c96f62", "#e9b44c", "#5d6aa8"),
        ("#bfe0d6", "#b67a4c", "#a96d42", "#e0a03c", "#c96f62", "#4f8f8a"),
        ("#f0c98c", "#a9785a", "#9d6d50", "#5d6aa8", "#4f8f8a", "#e9b44c"),
        ("#cddcae", "#a9785a", "#9d6d50", "#b04d6a", "#e9b44c", "#5d6aa8"))),
    # pavement or path, lawn, two houses with their roofs, a small thing
    "street": (("path", "lawn", "house", "roof", "house2", "roof2", "second"), (
        ("#e6d3b0", "#8ecb74", "#f3dcb0", "#b04d6a", "#b9c8f0", "#5d6aa8", "#d64545"),
        ("#dfe0e4", "#86c48a", "#a8d8c8", "#4f8f9c", "#f9dd94", "#c97b3d", "#4f7f9c"),
        ("#ecd3ab", "#9acb6c", "#f2b79c", "#c97b3d", "#cfe3a0", "#6d9a52", "#e9b44c"),
        ("#e2d8cc", "#8ecb74", "#f0c9a0", "#c96f62", "#c8e0f0", "#5d6aa8", "#4f8f8a"),
        ("#e6dcc0", "#a3cc70", "#b9c8f0", "#5d6aa8", "#f7c7a3", "#a65a44", "#c96f62"))),
    "garden": (("path", "lawn", "leaves", "blossom", "house", "roof", "second"), (
        ("#ecd3ab", "#8ecb74", "#5fae5b", "#ff8fb6", "#f3dcb0", "#b04d6a", "#d64545"),
        ("#e2d8cc", "#9acb6c", "#4f9e6a", "#ffd36b", "#b9c8f0", "#5d6aa8", "#e9b44c"),
        ("#ecd3ab", "#86c48a", "#3f9a80", "#ffffff", "#f2b79c", "#c97b3d", "#4f7f9c"),
        ("#f0dcb8", "#a3cc70", "#6fae4c", "#ff9a6b", "#a8d8c8", "#4f8f9c", "#c96f62"),
        ("#e6d3b0", "#8ecb74", "#d9924c", "#fff0a8", "#f9dd94", "#c97b3d", "#5d6aa8"))),
    # the ground and its stones, the big planet and its ring, a small planet, the flag
    "space": (("path", "stone", "main", "rug", "house", "second"), (
        ("#c3bfd0", "#a5a1b8", "#d98d7e", "#f1c65b", "#8fd0c4", "#e9b44c"),
        ("#e2b48c", "#c8966e", "#5f9fc4", "#e9dcc6", "#f1c65b", "#4f8f8a"),
        ("#a9cbd6", "#89b0c0", "#e9a04c", "#f3dcb0", "#d9849f", "#d64545"),
        ("#e8d79c", "#cbb87c", "#7fb58a", "#f4efe6", "#d98d7e", "#5d6aa8"),
        ("#b4d0b0", "#94b494", "#c9708c", "#ffd98a", "#8fb4f0", "#e9b44c"))),
}
HOUSES = (("#f7b7a3", "#c97b3d"), ("#b9c8f0", "#5d6aa8"), ("#f3dcb0", "#b04d6a"), ("#c8e0b0", "#c96f62"), ("#a8d8c8", "#4f8f9c"))


# ---- pieces. x, y = the middle on the floor; everything goes into the collection of the room being built

def prism(w, d, h, loc, m, parent=None):
    """A gable roof, its ridge along y."""
    def make(bm):
        v = [bm.verts.new(p) for p in ((-w / 2, -d / 2, 0), (w / 2, -d / 2, 0), (0, -d / 2, h), (-w / 2, d / 2, 0), (w / 2, d / 2, 0), (0, d / 2, h))]
        for f in ((0, 1, 2), (5, 4, 3), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)):
            bm.faces.new([v[i] for i in f])
    return obj(mesh(("prism", w, d, h), make), m, loc, parent)


def couch(x, y, colour, cushion, w=1.6):
    m = mat(colour)
    box(w, .72, .42, (x, y, 0), m)
    box(w, .2, .86, (x, y + .26, 0), m)
    for side in (-1, 1):
        box(.2, .74, .6, (x + side * (w / 2 - .02), y, 0), m)
        box(.36, .12, .32, (x + side * w * .26, y + .06, .43), mat(cushion), rot=(-.25, 0, side * .12))


def plant(x, y, k=1.0, pot="#c96f62", z=0):
    """0.58 m high times k."""
    cyl(.10 * k, .18 * k, (x, y, z), mat(pot), r2=.13 * k)
    for i in range(7):
        a = i * .9
        ball(.10 * k, (x + .10 * k * math.cos(a), y + .10 * k * math.sin(a), z + (.30 + .09 * (i % 3)) * k), mat("#5d9e5a" if i % 2 else "#6fb067"))


def floor_lamp(glows, x, y):
    cyl(.14, .03, (x, y, 0), mat(INK))
    cyl(.018, 1.42, (x, y, .03), mat(INK), seg=6)
    cyl(.22, .27, (x, y, 1.42), glows["shade"], r2=.13)


def table_lamp(glows, x, y, z, foot):
    cyl(.06, .16, (x, y, z), mat(foot), r2=.03)
    cyl(.14, .17, (x, y, z + .16), glows["shade"], r2=.08)


def picture(rng, x, z, y=1.9, w=.36, h=.34):
    """A framed picture on the wall whose face is at y: hills, a flower, a boat, a fish or shapes."""
    ground, one, two = rng.choice((("#ffe9a8", "#4f8f8a", "#c96f62"), ("#a8d8e8", "#e9b44c", "#5d6aa8"), ("#fff0e0", "#d98d7e", "#4f8f8a"),
                                   ("#2b3566", "#ffd98a", "#8fc7c0"), ("#c8e0b0", "#c96f62", "#fff0e0")))
    box(w + .07, .04, h + .07, (x, y - .02, z - .035), mat(WOOD))
    box(w, .02, h, (x, y - .045, z), mat(ground))
    at = lambda px, pz: (x + px * w, y - .062, z + pz * h)
    flat = lambda r, px, pz, c, wide=1, high=1: ball(r * w, at(px, pz), mat(c), None, (wide, .1, high))
    motif = rng.choice(("hills", "flower", "boat", "fish", "shapes"))
    if motif == "hills":
        flat(.13, .16, .72, two)
        flat(.24, -.2, .24, one, 1.1, .7)
        flat(.2, .22, .2, one, 1.2, .7)
    elif motif == "flower":
        box(.03 * w, .016, .42 * h, at(0, .1), mat("#5d9e5a"))
        for i in range(5):
            flat(.11, .15 * math.sin(i * 1.257), .64 + .15 * math.cos(i * 1.257), one)
        flat(.09, 0, .64, two, high=1.05)
    elif motif == "boat":
        box(.5 * w, .016, .14 * h, at(0, .2), mat(one))
        cyl(.21 * w, .016, at(.02, .56), mat(two), rot=(math.pi / 2, math.pi / 6, 0), seg=3)
    elif motif == "fish":
        flat(.22, -.06, .5, one, 1.2, .75)
        cyl(.14 * w, .016, at(.29, .5), mat(one), rot=(math.pi / 2, -math.pi / 2, 0), seg=3)
        ball(.03 * w, (x - .2 * w, y - .075, z + .54 * h), mat(INK))
    else:
        flat(.2, -.14, .62, one)
        box(.34 * w, .016, .36 * h, at(.18, .14), mat(two))


def shelf(rng, x, z, colours, y=1.9, w=.52):
    """A board on the wall with books and, on its outer side, a small pot."""
    box(w, .2, .035, (x, y - .1, z), mat(WOOD))
    out = math.copysign(1, x)
    at = x - out * (w / 2 - .05)
    for i in range(5):
        h = rng.uniform(.15, .23)
        box(.045, .13, h, (at, y - .1, z + .035), mat(colours[i % len(colours)]))
        at += out * .05
    plant(x + out * w * .3, y - .1, .3, colours[-1], z + .035)


def clock(x, z, y=1.9):
    cyl(.17, .04, (x, y, z), mat(INK), rot=UP, seg=14)
    cyl(.145, .02, (x, y - .035, z), mat(WHITE), rot=UP, seg=14)
    box(.018, .012, .11, (x, y - .066, z), mat(INK))
    box(.018, .012, .08, (x, y - .066, z), mat("#c96f62"), rot=(0, 2.0, 0))


def fairy_lights(x0, x1, z, y=1.86):
    for i in range(13):
        u = i / 12
        ball(.03, (x0 + (x1 - x0) * u, y, z - .14 * abs(math.sin(u * math.pi * 3))), mat(("#ffd36b", "#ff8fb6", "#8fd0ff", "#b8f08a")[i % 4], emit=1.4))


def house(glows, x, y, w, h, colour, roof, door=True):
    e = empty((x, y, 0))
    box(w, 2.4, h, (0, 0, 0), mat(colour), e)
    prism(w + .4, 2.9, w * .5, (0, 0, h), mat(roof), e)
    box(.3, .3, .7, (w * .25, 0, h + w * .18), mat("#b9695a"), e)
    if door:
        box(.6, .06, 1.2, (-w * .22, -1.2, 0), mat("#7a4a36"), e)
    for i in range(int((h - .6) // 1.3)):
        for side in ((1,) if door and i == 0 else (-1, 1)):
            box(.62, .08, .75, (side * w * .24, -1.2, .8 + 1.3 * i), mat(WHITE), e)
            box(.48, .1, .6, (side * w * .24, -1.23, .87 + 1.3 * i), glows["pane"], e)


def bush(x, y, k=1.0, colour="#5fae5b"):
    """A round tree, 2.6 m high times k."""
    m = mat(colour)
    cyl(.12 * k, 1.0 * k, (x, y, 0), mat("#8a5a3c"))
    for r, dx, dy, z in ((.75, 0, 0, 1.55), (.5, .35, -.2, 2.1), (.45, -.4, .1, 1.95)):
        ball(r * k, (x + dx * k, y + dy * k, z * k), m)


def fence(y, gap=(0, 0)):
    """White boards from side to side, open between the two x of `gap`."""
    for i in range(17):
        x = -3.84 + .48 * i
        if not gap[0] < x < gap[1]:
            box(.13, .05, .78, (x, y, 0), mat(WHITE))
            box(.48, .03, .08, (x, y + .055, .46), mat(WHITE))


def sky(glows, y, top=7, orb=(1.6, 5.2, .7), clouds=((-1.6, 4.6, .5), (2.8, 3.7, .4)), stars=60, seed=2, colour="sky"):
    """The sky at y with sun or moon, clouds and stars; x, z and size are as seen on it. `top` = how high the stars go.
    No sun or moon when stage.orb is False: then the story of one brings its own."""
    rng = random.Random(seed)
    box(8 * y, .1, 6 * y, (0, y, -3 * y), glows[colour])
    for _ in range(stars):
        ball(.004 * y, (rng.uniform(-.45, .45) * y, y - .15, rng.uniform(.15, 1) * top), glows["star"])
    if orb and getattr(stage, "orb", True):
        x, z, r = orb
        cyl(r, .05, (x, y - .3, z), glows["orb"], rot=UP, seg=16)
    for x, z, r in clouds:
        for dx, dz, k in ((0, .15, 1.15), (-1, -.1, .8), (1, -.1, .85)):
            ball(r * k, (x + dx * r, y - .7, z + dz * r), glows["cloud"], None, (1.3, .2, .8))


def hills(y, colour="#7dbb6a", x=0, k=1.0):
    ball(4 * k, (x - 3 * k, y, -2.4 * k), mat(colour), None, (1.5, .05, 1))
    ball(4 * k, (x + 3.4 * k, y + .3, -2.4 * k), mat("#6fae66" if colour == "#7dbb6a" else colour), None, (1.5, .05, 1))


def city(glows, y, seed=6):
    rng = random.Random(seed)
    for i in range(12):
        x, h, front = -5 + .95 * i, rng.uniform(1.6, 4.2), y + .5 * (i % 2)
        box(.8, .8, h + 4, (x, front, -4), mat(("#8fa6c9", "#8fbfb8", "#e6c08c")[i % 3]))
        for side in (-1, 1):
            for j in range(int(h / .45) - 1):
                box(.13, .05, .18, (x + .2 * side, front - .42, .3 + .45 * j), glows["pane"])


def view(glows, rng, kind=None):
    """What a room's window looks out on."""
    kind = kind or rng.choice(("hills", "houses", "hills", "city"))
    side = rng.choice((-1, 1))
    sky(glows, 9, top=4.6, orb=(side * .85, 2.95, .36), clouds=((-side * .8, 2.9, .24),), stars=45, seed=rng.random())
    if kind == "city":
        city(glows, 7.4)
        return
    hills(8)
    if kind == "houses":
        for x, (wall, roof) in zip((-1.9, 1.9), rng.sample(HOUSES, 2)):
            house(glows, x, 6.4, 2.2, 1.7, wall, roof)
        box(20, 4.4, .1, (0, 4.4, -.12), mat("#8ecb74"))


def counter(x0, n, y, colour, door, knob=WHITE, w=.62):
    """n cupboards beside each other with a worktop at 0.94 m; y = their middle, the fronts are at y - .28."""
    for i in range(n):
        x = x0 + w * i
        box(w - .012, .54, .84, (x, y, .04), mat(colour))
        box(w - .12, .03, .58, (x, y - .28, .16), mat(door))
        ball(.025, (x + w * .27, y - .31, .64), mat(knob))
    box(w * n + .02, .62, .06, (x0 + w * (n - 1) / 2, y - .02, .88), mat(WOOD))


def bed_at(e, colour, turned, sheet=WHITE):
    """The bed, its middle at e: the head at y + 1.0, the foot at y - .9."""
    light_, dark = mat(sheet), mat(WOOD)
    box(1.35, 1.9, .34, (0, .05, 0), dark, e)
    box(1.29, 1.84, .16, (0, .05, .34), light_, e)
    box(1.45, .1, 1.05, (0, 1.07, 0), dark, e)
    for x in (-BED_X, BED_X):
        box(.54, .16, .40, (x, .95, .50), mat("#fffaf0"), e, rot=(-.18, 0, 0))
    box(1.39, 1.48, .17, (0, -.18, .46), mat(colour), e)
    box(1.42, .26, .185, (0, .42, .46), mat(turned), e)
    for y in (-.35, -.62):
        box(1.42, .09, .185, (0, y, .46), mat(turned), e)


def screen(glows, x, y, z):
    box(.2, .14, .02, (x, y, z), mat(INK))
    box(.04, .04, .1, (x, y, z), mat(INK))
    box(.46, .04, .3, (x, y, z + .09), mat(INK))
    box(.41, .02, .25, (x, y - .03, z + .115), glows["pane"])


# ---- rooms

def walls(room, p, window, curtains=True, height=2.8, tiles=False, low=True):
    """4.4 m wide, the back wall's face at y = 1.9; the window is a real hole in it: (its middle x, lower edge, width, height)."""
    m, half = mat(p.wall), 2.2
    if tiles:
        shell = [box(4.4, 9, .1, (0, -1.6, -.101), _checker(p.floor, p.floor2, 2.5))]
    else:
        shell = [box(.44, 9, .1, (-1.98 + .44 * i, -1.6, -.1), mat((p.floor, p.floor2)[i % 2])) for i in range(10)]
    x, z, w, h = room.window = window
    left, right, top = x - w / 2, x + w / 2, z + h
    shell += [box(left + half, .1, height, ((left - half) / 2, 1.95, 0), m), box(half - right, .1, height, ((right + half) / 2, 1.95, 0), m),
              box(w, .1, z, (x, 1.95, 0), m), box(w, .1, height - top, (x, 1.95, top), m)]
    shell += [box(.1, 9, height, (side * 2.25, -1.6, 0), m) for side in (-1, 1)] + [box(4.6, 9, .1, (0, -1.6, height), mat(WHITE))]
    for o in shell:
        o.visible_shadow = False
    white = mat(WHITE)
    if low:                                                               # the lower wall is panelled
        box(4.4, .04, .86, (0, 1.9, 0), white)
        box(4.4, .1, .05, (0, 1.9, .86), white)
        for i in range(9):
            box(.03, .03, .62, (-1.96 + .49 * i, 1.875, .14), mat("#e0d8ca"))
    else:
        box(4.4, .04, .12, (0, 1.9, 0), white)
    for at in (z - .065, top):                                             # the frame, its cross bar, the curtains
        box(w + .2, .16, .08, (x, 1.9, at), white)
    for at in (left, right):
        box(.08, .14, h, (at, 1.9, z), white)
    if curtains:
        for side, at in ((-1, left), (1, right)):
            box(.3, .06, h + .3, (at + side * .2, 1.79, z - .14), mat(p.second))
        cyl(.018, w + 1.0, (x - w / 2 - .5, 1.79, top + .17), mat(WOOD_DARK), rot=(0, math.pi / 2, 0), seg=6)
    room.spots["window"] = (x, 2.45, z)


def living_room(room, p, rng, glows):
    s = rng.choice((-1, 1))                                               # the window's side
    walls(room, p, (s * .68, 1.15, 1.2, 1.1), low=rng.random() < .5)
    view(glows, rng)
    cyl(1.4, .012, (0, -.3, 0), mat(p.rug), seg=16)
    room.wall_couch, room.couch_colours = room.part("couch"), (p.main, p.second)
    into(room.wall_couch)
    couch(-s * .66, 1.44, p.main, p.second)
    into(room.collection)
    if rng.random() < .5:
        picture(rng, -s * .86, 1.55)
        picture(rng, -s * .34, 1.98, w=.26, h=.24)
    else:
        shelf(rng, -s * .92, 1.78, (p.second, p.main, "#fff0e0", "#5d6aa8", "#c96f62"))
        picture(rng, -s * .95, 1.22, w=.32, h=.28)
    if rng.random() < .5:
        plant(s * .82, 1.45, 1.35, p.second)
    else:                                                                 # a low cupboard with a lamp
        box(.62, .4, .5, (s * .84, 1.5, 0), mat(WOOD))
        for dx in (-.15, .15):
            box(.27, .02, .4, (s * .84 + dx, 1.295, .05), mat("#c98a5a"))
        table_lamp(glows, s * .92, 1.5, .5, p.main)
    if rng.random() < .5:
        floor_lamp(glows, -s * 1.72, 1.5)


def bedroom(room, p, rng, glows):
    s = rng.choice((-1, 1))
    walls(room, p, (0, 1.2, 1.45, 1.05), low=False)
    view(glows, rng)
    cyl(1.25, .012, (0, -.45, 0), mat(p.rug), seg=16)
    box(.4, .36, .5, (s * .98, 1.6, 0), mat(WOOD))
    box(.32, .03, .17, (s * .98, 1.42, .27), mat("#c98a5a"))
    table_lamp(glows, s * .98, 1.6, .5, p.main)
    if rng.random() < .5:
        fairy_lights(-1.5, 1.5, 2.62)
    else:
        for x in (-1.32, 1.32):
            picture(rng, x, 1.7, w=.28, h=.3)
    room.wall_bed, room.middle_bed = room.part("wall bed"), room.part("bed")
    into(room.wall_bed)                                                   # along the wall, its head on the side away from the lamp
    x, length = -s * .28, 1.9
    box(length, .82, .34, (x, 1.46, 0), mat(WOOD))
    box(length - .06, .78, .16, (x, 1.46, .34), mat(WHITE))
    box(.1, .9, .95, (x - s * .98, 1.46, 0), mat(WOOD))
    box(.36, .6, .16, (x - s * .72, 1.46, .5), mat("#fffaf0"), rot=(0, s * .1, 0))
    box(1.36, .86, .17, (x + s * .25, 1.46, .4), mat(p.main))
    box(.24, .89, .185, (x - s * .36, 1.46, .4), mat(p.second))
    into(room.middle_bed)
    room.bed_root = empty()
    bed_at(room.bed_root, p.main, p.second)
    into(room.collection)


def kitchen(room, p, rng, glows):
    s = rng.choice((-1, 1))
    walls(room, p, (0, 1.24, 1.1, 1.0), curtains=False, tiles=True, low=False)
    view(glows, rng)
    counter(-1.86, 7, 1.6, p.main, p.rug, "#f1c65b")
    for side in (-1, 1):
        if side == s or rng.random() < .5:                                # a cupboard, or a board with cups
            for x in (.99, 1.62):
                box(.61, .34, .66, (side * x, 1.72, 1.62), mat(p.main))
                box(.49, .03, .52, (side * x, 1.545, 1.69), mat(p.rug))
                ball(.022, (side * (x - .18), 1.52, 1.76), mat("#f1c65b"))
        else:
            for z in (1.52, 1.92):
                box(.7, .2, .035, (side * 1.03, 1.8, z), mat(WOOD))
                for i in range(3):
                    cup((side * (.8 + .2 * i), 1.78, z + .035), (p.second, WHITE, p.main)[(i + (z > 1.6)) % 3], k=1.2)
    cyl(.13, .2, (s * .98, 1.5, .94), mat(STEEL))                         # the pot
    cyl(.14, .02, (s * .98, 1.5, 1.14), mat(STEEL))
    ball(.025, (s * .98, 1.5, 1.18), mat(INK))
    for i in range(2):
        cup((-s * (.86 + .19 * i), 1.5, .94), (p.second, WHITE)[i], k=1.4)
    if rng.random() < .5:                                                 # low, between them: fruit or a plant
        cyl(.1, .07, (0, 1.5, .94), mat(p.second), r2=.17)
        for i, c in enumerate(("#d64545", "#f1a04a", "#8fbf4d")):
            ball(.07, (.085 * math.cos(i * 2.1), 1.5 + .06 * math.sin(i * 2.1), 1.05), mat(c))
    else:
        plant(0, 1.55, .5, p.second, .94)


def office(room, p, rng, glows):
    s = rng.choice((-1, 1))
    walls(room, p, (s * .32, 1.05, 1.5, 1.2), curtains=False, low=False)
    view(glows, rng, "city")
    box(1.9, 1.7, .012, (0, -.1, 0), mat(p.rug))
    for i in range(5):                                                    # the blind, half up
        box(1.42, .03, .035, (s * .32, 1.84, 2.2 - .06 * i), mat("#fff0e0"))
    x = -s * .84                                                          # the cabinet
    box(.62, .5, .92, (x, 1.52, 0), mat(p.main))
    for z in (.06, .35, .64):
        box(.54, .03, .24, (x, 1.265, z), mat(p.main))
        box(.16, .03, .03, (x, 1.24, z + .13), mat(INK))
    if rng.random() < .5:
        for i, c in enumerate((WHITE, p.second, WHITE, "#8fc7c0")):       # a pile of paper
            box(.3, .24, .035, (x, 1.52, .92 + .035 * i), mat(c), rot=(0, 0, (.15, -.1, .05, .2)[i]))
    else:
        plant(x, 1.5, .5, p.second, .92)
    if rng.random() < .5:
        clock(-s * .87, 1.86)
    else:                                                                 # a board with notes
        box(.44, .04, .42, (-s * .93, 1.88, 1.6), mat(WOOD))
        box(.38, .02, .36, (-s * .93, 1.855, 1.63), mat("#e0bd84"))
        for i, c in enumerate(("#fff0a8", "#ff9cb8", "#a8dcf5", "#c8e0b0", "#fffaf0")):
            box(.1, .012, .1, (-s * .93 + (-.12, .01, .13, -.08, .08)[i], 1.835, (1.85, 1.86, 1.83, 1.69, 1.68)[i]), mat(c), rot=(0, (.1, -.1, .06, -.05, .12)[i], 0))
    if rng.random() < .5:
        plant(s * .98, 1.45, 1.4, p.second)
    else:                                                                 # the water
        box(.32, .32, .78, (s * 1.0, 1.52, 0), mat(WHITE))
        box(.2, .03, .16, (s * 1.0, 1.35, .5), mat(STEEL))
        cyl(.13, .32, (s * 1.0, 1.52, .78), mat("#8fc9ea", .2), seg=10)


def hallway(room, p, rng, glows):
    """The wall is nearer here, its face at y = .95; the door is in the middle."""
    s = rng.choice((-1, 1))
    m, white = mat(p.wall), mat(WHITE)
    shell = [box(.44, 5, .1, (-1.98 + .44 * i, -1.5, -.1), mat((p.floor, p.floor2)[i % 2])) for i in range(10)]
    shell += [box(1.68, .1, 2.8, (side * 1.36, 1.0, 0), m) for side in (-1, 1)]
    shell += [box(1.04, .1, .72, (0, 1.0, 2.08), m), box(5, 9, .1, (0, -3.4, 2.8), white)]
    shell += [box(.1, 9, 2.8, (side * 2.25, -3.4, 0), m) for side in (-1, 1)]
    for o in shell:
        o.visible_shadow = False
    for side in (-1, 1):
        box(.09, .12, 2.12, (side * .555, .95, 0), white)
        box(1.6, .04, .12, (side * 1.4, .95, 0), white)
    box(1.2, .12, .09, (0, .95, 2.08), white)
    room.hinge = empty((-.51, .95, 0))
    box(1.02, .05, 2.07, (.51, 0, .01), mat(p.main), room.hinge)
    for x in (.28, .74):
        for z in (.25, 1.15):
            box(.32, .03, .62, (x, -.03, z), mat("#fff0e0"), room.hinge)
    ball(.035, (.93, -.06, 1.0), mat("#f1c65b"), room.hinge)
    box(.76, .4, .014, (0, .3, 0), mat(p.rug))
    room.spots["window"] = (0, 2.4, 0)
    picture(rng, -s * .84, 1.52, y=.95, w=.28, h=.34)
    if rng.random() < .5:                                                 # hooks with a bag and a scarf
        box(.42, .03, .07, (s * .86, .935, 1.62), mat(WOOD))
        for dx in (-.13, .13):
            ball(.022, (s * .86 + dx, .9, 1.65), mat("#f1c65b"))
        box(.09, .04, .62, (s * .86 + .13, .885, 1.02), mat(p.second))
        box(.2, .05, .22, (s * .86 - .1, .885, 1.12), mat(p.main))
        box(.02, .03, .32, (s * .86 - .13, .885, 1.33), mat(p.main))
    else:
        cyl(.17, .03, (s * .86, .95, 1.62), mat(WOOD), rot=UP, seg=14)     # a mirror
        cyl(.14, .02, (s * .86, .915, 1.62), mat("#cfe6ee", .2), rot=UP, seg=14)
    cyl(.07, .42, (-s * .8, .875, 0), mat(p.second), seg=10)               # umbrellas
    for dx, c in ((-.025, p.main), (.03, INK)):
        cyl(.022, .74, (-s * .8 + dx, .875, .02), mat(c), rot=(0, dx * 3, 0), seg=6)
    room.behind_door = {}


def street(room, p, rng, glows):
    s = rng.choice((-1, 1))
    sky(glows, 36, top=15, orb=(s * 2.6, 8.6, 1.3), clouds=((-s * 3.0, 9.0, 1.0), (s * 4.6, 6.2, .8)), seed=rng.random())
    box(70, 60, .1, (0, 24, -.14), mat(p.lawn))
    box(30, 8.5, .1, (0, -2.45, -.1), mat(p.path))                         # the pavement, up to y = 1.8
    for i in range(9):
        box(.03, 3.7, .012, (-3.6 + .9 * i, -.1, 0), mat("#cbbca4"))
    box(30, .14, .1, (0, 1.87, -.085), mat(WHITE))
    box(30, 2.5, .1, (0, 3.2, -.125), mat("#8d8f9f"))                      # the road
    for i in range(9):
        box(.55, .1, .012, (-4.4 + 1.1 * i, 3.2, -.025), mat(WHITE))
    colours = rng.sample(HOUSES, 2)
    for x, y, w, h, wall, roof in ((-s * 1.75, 7.4, 2.7, 2.5, p.house, p.roof), (s * 1.55, 7.9, 2.5, 2.2, p.house2, p.roof2),
                                   (-s * 4.6, 8, 2.6, 3.4, *colours[0]), (s * 4.5, 8, 2.6, 3.2, *colours[1])):
        house(glows, x, y, w, h, wall, roof)
    ball(9, (0, 30, -5.6), mat("#79bd6c"), None, (2.2, .3, 1))
    for x, k in ((-s * .1, .75), (s * 3.05, .9)):
        bush(x, 9.5, k)
    x = s * .86                                                           # the street lamp
    cyl(.09, .16, (x, 1.45, 0), mat("#39415a"))
    cyl(.04, 2.5, (x, 1.45, 0), mat("#39415a"), seg=7)
    ball(.17, (x, 1.45, 2.6), glows["shade"])
    x = -s * .84
    if rng.random() < .5:                                                 # the letter box
        box(.09, .09, .8, (x, 1.45, 0), mat(WOOD))
        box(.32, .42, .26, (x, 1.45, .8), mat(p.second))
        box(.03, .1, .15, (x + s * .175, 1.42, .95), mat("#f1c65b"))
    else:                                                                 # a hydrant
        cyl(.13, .5, (x, 1.45, 0), mat(p.second))
        cyl(.16, .05, (x, 1.45, .5), mat(p.second))
        ball(.13, (x, 1.45, .55), mat(p.second))
        cyl(.05, .36, (x - .18, 1.45, .36), mat("#f1c65b"), rot=(0, math.pi / 2, 0))


def garden(room, p, rng, glows):
    s = rng.choice((-1, 1))
    sky(glows, 36, top=15, orb=(-s * 2.8, 8.8, 1.3), clouds=((s * 2.6, 9.4, 1.0), (-s * 4.8, 6.4, .8)), seed=rng.random())
    box(70, 60, .1, (0, 20, -.1), mat(p.lawn))
    for i in range(7):                                                    # stepping stones to the gate
        cyl(.24, .014, (.09 * (-1) ** i, -1.2 + .62 * i, 0), mat(p.path), seg=9)
    fence(2.7, (-.45, .45))
    room.own_house = room.part("house")
    into(room.own_house)
    house(glows, s * 1.9, 9, 3.0, 2.4, p.house, p.roof)
    into(room.collection)
    bush(-s * 2.0, 4.2, .85, p.leaves)
    bush(s * 2.45, 5.6, .7, p.leaves)
    bush(-s * 3.2, 7.5, 1.1, p.leaves)
    ball(9, (0, 30, -5.6), mat("#79bd6c"), None, (2.2, .3, 1))
    for x0 in (-1, 1):                                                    # flowers along the fence
        for i in range(7):
            x, y = x0 * (.62 + .17 * i), 2.35 + .12 * (i % 2)
            cyl(.012, .26 + .07 * (i % 3), (x, y, 0), mat("#4f9e5a"), seg=5)
            ball(.075, (x, y, .3 + .07 * (i % 3)), mat((p.blossom, "#fff0a8", p.second)[i % 3]))
    for _ in range(22):
        x, y = rng.uniform(-2, 2), rng.uniform(-1.5, 2.1)
        if abs(x) > .45:
            ball(.03, (x, y, .02), mat(rng.choice((p.blossom, "#ffffff", "#fff0a8"))))
    x = -s * .84
    if rng.random() < .5:                                                 # a watering can
        cyl(.15, .28, (x, 1.35, 0), mat(p.second), r2=.13)
        cyl(.025, .34, (x + s * .13, 1.35, .08), mat(p.second), rot=(0, s * .8, 0), seg=6)
        box(.03, .24, .03, (x, 1.35, .36), mat(p.second))
        for y in (1.24, 1.46):
            box(.03, .03, .1, (x, y, .27), mat(p.second))
    else:                                                                 # a bird house
        cyl(.035, 1.0, (x, 1.5, 0), mat(WOOD), seg=6)
        box(.28, .26, .26, (x, 1.5, 1.0), mat(p.second))
        prism(.42, .36, .17, (x, 1.5, 1.26), mat(WOOD_DARK))
        cyl(.05, .02, (x, 1.375, 1.14), mat(INK), rot=UP, seg=9)


def space(room, p, rng, glows):
    """On a small moon."""
    s = rng.choice((-1, 1))
    sky(glows, 50, top=26, orb=None, clouds=(), stars=0, colour="space")
    stars = random.Random(rng.random())
    shine = mat("#fff6d8", emit=1.4)
    for _ in range(170):
        ball(.075, (stars.uniform(-14, 14), 48, stars.uniform(1, 24)), shine).scale = (stars.uniform(.6, 1.5),) * 3
    box(60, 16, .1, (0, 3, -.1), mat(p.path))
    for x, y, r, wide in ((-s * 2.2, 8, 2.6, 1.6), (s * 2.6, 9.5, 2.9, 1.7), (0, 11, 2.4, 2.4)):    # hills up to about 1.3 m
        ball(r, (x, y, -.52 * r), mat(p.path), None, (wide, .5, 1))
    for x, y, r in ((-.75, 1.4, .42), (.95, 2.3, .55), (-1.5, 3.4, .6), (.2, 4.6, .7), (1.35, -.6, .3), (-1.25, -1.1, .34)):
        cyl(r, .03, (s * x, y, 0), mat(p.stone), r2=r * .82, seg=12)        # craters
        cyl(r * .68, .016, (s * x, y, .027), mat(p.path), seg=12)
    planet = (s * 4.6, 44, 11.6)
    ball(3.6, planet, mat(p.main))
    cyl(5.8, .12, planet, mat(p.rug), rot=(1.25, .3 * s, 0), seg=22)
    ball(1.2, (-s * 4.6, 44, 15.5), mat(p.house))
    x = -s * .84
    if rng.random() < .5:                                                 # a flag
        cyl(.02, 2.1, (x, 1.5, 0), mat(WHITE), seg=6)
        box(.3, .02, .22, (x + s * .16, 1.5, 1.84), mat(p.second))
        ball(.055, (x + s * .16, 1.48, 1.95), mat(WHITE), None, (1, .3, 1))
    else:                                                                 # a small rocket
        cyl(.2, .62, (x, 1.6, .16), mat(WHITE), r2=.17, seg=10)
        cyl(.172, .3, (x, 1.6, .78), mat(p.second), r2=.01, seg=10)
        cyl(.075, .03, (x, 1.42, .52), mat("#8fc9ea"), rot=UP, seg=10)
        for side in (-1, 1):
            box(.05, .12, .32, (x + side * .2, 1.6, 0), mat(p.second), rot=(0, -side * .25, 0))
    for i in range(6):
        ball(rng.uniform(.05, .13), (s * rng.uniform(.8, 1.8), rng.uniform(1.2, 3), .03), mat(p.stone), None, (1.2, 1, .8))


PLACES = {f.__name__: f for f in (living_room, bedroom, kitchen, office, hallway, street, garden, space)}


# ---- behind the door: a backdrop and a few shapes, all of it further than y = 1.1

def behind_door(name, seed, glows):
    p, rng = palette(name, seed), random.Random(f"beyond {name} {seed}")
    if name == "space":
        sky(glows, 40, orb=None, clouds=(), stars=0, colour="space")
        for _ in range(110):
            ball(.07, (rng.uniform(-7, 7), 38, rng.uniform(-7, 12)), mat("#fff6d8", emit=1.4))
        ball(3.2, (2.6, 34, 5.4), mat(p.main))
        cyl(5.2, .1, (2.6, 34, 5.4), mat(p.rug), rot=(1.25, .3, 0), seg=20)
        ball(.9, (-3.4, 34, 8.0), mat(p.house))
        return
    if name in ("street", "garden"):
        sky(glows, 30, top=11, orb=(1.6, 7.4, .9), clouds=((-2.2, 7.6, .7),), stars=50)
        box(30, 28, .1, (0, 15.1, -.13), mat(p.lawn))
        ball(6, (0, 28, -3), mat("#79bd6c"), None, (2.2, .4, 1))
        box(1.0, 11.9, .1, (0, 7.1, -.115), mat(p.path))
        if name == "street":
            house(glows, -2.7, 11, 3, 3, p.house, p.roof)
            house(glows, 2.9, 12, 3, 3.4, p.house2, p.roof2)
            bush(1.6, 7, .8)
        else:
            fence(5.0, (-.5, .5))
            bush(-1.35, 6.5, .9, p.leaves)
            bush(1.6, 8, 1.0, p.leaves)
            for i in range(8):
                x = (.62 + .16 * (i // 2)) * (-1) ** i
                cyl(.012, .3, (x, 4.6, -.03), mat("#4f9e5a"), seg=5)
                ball(.09, (x, 4.6, .3 + .06 * (i % 3)), mat((p.blossom, "#fff0a8", p.second)[i % 3]))
        return
    back = 3.6                                                            # another room: floor, wall, and its big piece
    box(6, 3, .1, (0, 2.55, -.13), mat(p.floor))
    box(6, .1, 3.2, (0, back + .05, -.03), mat(p.wall))
    box(6, .04, .15, (0, back, -.03), mat(WHITE))
    if name == "living_room":
        couch(0, back - .5, p.main, p.second)
        picture(rng, 0, 1.45, y=back, w=.5, h=.4)
    elif name == "bedroom":
        root = empty((0, back - 1.15, 0))
        bed_at(root, p.main, p.second)
        picture(rng, 0, 1.45, y=back, w=.5, h=.4)
    elif name == "kitchen":
        counter(-1.24, 5, back - .3, p.main, p.rug, "#f1c65b")
        box(1.3, .3, .55, (0, back - .16, 1.62), mat(p.main))
        for x in (-.32, .32):
            box(.54, .03, .43, (x, back - .325, 1.68), mat(p.rug))
        cyl(.13, .2, (.2, back - .35, .94), mat(STEEL))
    elif name == "office":
        box(1.3, .6, .05, (0, back - .7, .72), mat(WOOD))
        box(1.22, .04, .72, (0, back - .95, 0), mat(WOOD_DARK))
        screen(glows, 0, back - .7, .77)
        clock(0, 1.85, y=back)
    else:                                                                 # a hallway behind the hallway: one more door
        box(1.1, .06, 2.1, (0, back - .01, 0), mat(WHITE))
        box(.94, .06, 2.0, (0, back - .035, 0), mat(p.main))
        for x in (-.22, .22):
            for z in (.25, 1.12):
                box(.3, .03, .6, (x, back - .07, z), mat("#fff0e0"))
        ball(.035, (.38, back - .1, 1.0), mat("#f1c65b"))


# ---- the room

def palette(name, seed):
    names, rows = PALETTES[name]
    return SimpleNamespace(**dict(zip(names, rows[seed % len(rows)])))


class Room:
    """One place, hidden until `show`. The measures stand at the top of this file."""
    table_top = TABLE_TOP

    def __init__(self, stage, name, seed):
        self.name, self.seed, self.window, self.stage = name, seed, None, stage
        self.wall_couch, self.couch_colours = None, ("#c96f62", "#fff0e0")
        self.wall_bed = self.middle_bed = self.bed_root = self.hinge = self.behind_door = self.own_house = None
        self.spots = {"beside": (.80, .10, 0), "between": (0, -.30, 0), "table": (0, -.42, TABLE_TOP), "floor": (0, -.75, 0),
                      "behind": (0, .70, 0), "window": (0, 3.2, 0)}
        before = stage.collection
        self.collection = bpy.data.collections.new(name)
        stage.scene.collection.children.link(self.collection)
        into(self.collection)
        p = palette(name, seed)
        PLACES[name](self, p, random.Random(f"{name} {seed}"), stage.glows)
        self._table = self.part("table")
        into(self._table)
        self._make_table(p)
        into(before)
        self._usual = dict(self.spots)
        self.table(False)
        self.bed(None)
        self.beyond(None)
        self.show(False)

    def part(self, name):
        """A piece of the room that can be hidden by itself."""
        c = bpy.data.collections.new(name)
        self.collection.children.link(c)
        return c

    def _make_table(self, p):
        top, front = (WOOD, WOOD_DARK) if self.name != "space" else (WHITE, STEEL)
        box(1.5, .48, .05, (0, -.42, TABLE_TOP - .05), mat(top))
        box(1.42, .04, TABLE_TOP - .05, (0, -.60, 0), mat(front))
        box(1.2, .03, .42, (0, -.625, .16), mat(p.second))
        for x in (-.69, .69):
            box(.05, .38, TABLE_TOP - .05, (x, -.40, 0), mat(front))

    def show(self, on):
        self.collection.hide_render = not on

    def table(self, on):
        self._table.hide_render = not on

    def couch(self, on):
        """Nothing happens in a place without a couch."""
        if self.wall_couch:
            self.wall_couch.hide_render = not on

    def bed(self, x):
        """Nothing happens in a place without a bed."""
        if not self.middle_bed:
            return
        middle = x is not None
        self.middle_bed.hide_render, self.wall_bed.hide_render = not middle, middle
        self.spots.update(self._usual)
        if middle:
            self.bed_root.location.x = x
            self.spots.update(table=(x, -.25, BED_TOP), between=(x, .28, BED_TOP + .015), beside=(x + 1.0, .10, 0), floor=(x + .95, -.55, 0))

    def house(self, on):
        """The one behind the garden. Nothing happens in another place."""
        if self.own_house:
            self.own_house.hide_render = not on

    def door(self, k):
        """Nothing happens in a place without a door."""
        if self.hinge:
            self.hinge.rotation_euler.z = 1.75 * k

    def beyond(self, place):
        """Each view is built the first time it is wanted. Nothing happens in a place without a door."""
        if self.behind_door is None:
            return
        place = place or "street"
        if place not in self.behind_door:
            before = self.stage.collection
            self.behind_door[place] = self.part("beyond " + place)
            into(self.behind_door[place])
            behind_door(place, self.seed, self.stage.glows)
            into(before)
        for name, c in self.behind_door.items():
            c.hide_render = name != place


def build(stage, name, seed=0):
    return Room(stage, name, seed)
