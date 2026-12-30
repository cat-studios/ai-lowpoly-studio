"""Skits, inside Blender: the places the gags happen in, with their light.

A place is a function: it builds everything on the stage, sets stage.place (its collection, hidden when a gag has its own
backdrop) and stage.laser (the material of the red beams), and returns

    mood(light, fridge=0)     light: 0 = night, 1 = the lamp is on; fridge: 0 to 1, how much light falls out of the fridge
"""
import math

import bpy

from skit_kit import V, ball, box, cup, cyl, hexc, into, mat, node, tree


def beam(stage, a, b, r=.009):
    """A red "laser" from a to b."""
    a, b = V(a), V(b)
    way = b - a
    o = cyl(r, 1, a, stage.laser, seg=5)
    o.scale.z = way.length
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = way.to_track_quat("Z", "Y")
    o.visible_shadow = False
    return o


def _checker(one, two, scale):
    """A floor of two colours; the squares keep their place in the world."""
    m = bpy.data.materials.new("floor")
    nodes, links = tree(m).nodes, tree(m).links
    nodes.clear()
    place, squares = nodes.new("ShaderNodeNewGeometry"), nodes.new("ShaderNodeTexChecker")
    shader, out = nodes.new("ShaderNodeBsdfDiffuse"), nodes.new("ShaderNodeOutputMaterial")
    squares.inputs["Scale"].default_value = scale
    squares.inputs["Color1"].default_value, squares.inputs["Color2"].default_value = hexc(one), hexc(two)
    links.new(place.outputs["Position"], squares.inputs["Vector"])
    links.new(squares.outputs["Color"], shader.inputs["Color"])
    links.new(shader.outputs[0], out.inputs[0])
    return m


def _laser():
    m = bpy.data.materials.new("laser")
    p = node(m, "BSDF_PRINCIPLED").inputs
    p["Base Color"].default_value = hexc("#e02a3a")
    p["Emission Color"].default_value = (1, .02, .05, 1)
    p["Roughness"].default_value = .7
    return m


def _light(stage, name, kind, soft, turned=(0, 0, 0), at=(0, 0, 0)):
    """A lamp that shines in every gag, also where the place is hidden."""
    d = bpy.data.lights.new(name, kind)
    if kind == "SUN":
        d.angle = soft
    else:
        d.shadow_soft_size = soft
    o = bpy.data.objects.new(name, d)
    o.location, o.rotation_euler = at, turned
    stage.scene.collection.objects.link(o)
    return d


def kitchen(stage):
    """A kitchen at three in the morning, red beams strung right across it. The back wall is at y = 1.9, the camera at -y."""
    stage.place = bpy.data.collections.new("kitchen")
    stage.scene.collection.children.link(stage.place)
    into(stage.place)
    teal, door, knob, wall = mat("#4f8f8a"), mat("#66aaa3"), mat("#f1c65b"), mat("#f0d3ae")
    white, steel, black, red = mat("#f4efe6"), mat("#9aa3ad"), mat("#1d1a22"), mat("#c96f62")

    for o in (box(5, 9, .1, (0, -1.6, -.101), _checker("#f3e4cd", "#c96f62", 2.5)),
              box(5, .1, 2.7, (0, 1.95, 0), wall),
              box(.1, 9, 2.7, (-2.15, -1.6, 0), wall),
              box(.1, 9, 2.7, (2.15, -1.6, 0), wall),
              box(5, 9, .1, (0, -1.6, 2.7), white)):
        o.visible_shadow = False

    for x in (-1.6, -.96, -.32, .32, .96, 1.6):                           # cupboards along the back wall
        box(.63, .55, .82, (x, 1.62, .06), teal)
        box(.5, .02, .55, (x, 1.335, .18), door)
        ball(.025, (x + .17, 1.31, .62), knob)
    box(4.3, .62, .06, (0, 1.6, .88), mat("#a8693f"))
    for x in (-1.6, -.96, .96, 1.6):                                      # and above, beside the window
        box(.62, .34, .62, (x, 1.75, 1.6), teal)
        box(.48, .02, .46, (x, 1.57, 1.68), door)
        ball(.022, (x - .16, 1.55, 1.74), knob)

    box(1.0, .03, .9, (0, 1.89, 1.3), mat("#17234d", emit=1.0))           # the window: sky, moon, frame, curtains
    cyl(.15, .02, (.2, 1.87, 1.88), mat("#fff3c4", emit=2.5), rot=(math.pi / 2, 0, 0), seg=12)
    for w, h, x, z in ((1.12, .07, 0, 1.25), (1.12, .07, 0, 2.18), (.07, .95, -.53, 1.27), (.07, .95, .53, 1.27), (.04, .9, 0, 1.3)):
        box(w, .06, h, (x, 1.86, z), white)
    for x in (-.62, .62):
        box(.22, .05, 1.05, (x, 1.8, 1.22), mat("#e79ab4"))

    cup((-1.0, 1.5, .94), "#e79ab4", k=1.4)                               # on the worktop: cups, a pot, a plant
    cup((-.8, 1.55, .94), "#f1c65b", k=1.4)
    cyl(.13, .2, (1.35, 1.55, .94), steel)
    cyl(.14, .02, (1.35, 1.55, 1.14), steel)
    ball(.025, (1.35, 1.55, 1.18), black)
    cyl(.09, .14, (.42, 1.6, .94), red, r2=.11)
    for i in range(6):
        ball(.075, (.42 + .08 * math.cos(i), 1.6 + .08 * math.sin(i), 1.17 + .05 * (i % 2)), mat("#5d9e5a"))

    bulb = mat("#fff0c8", emit=.01)                                       # the ceiling lamp
    cyl(.012, .5, (0, .2, 2.2), black)
    cyl(.24, .16, (0, .2, 2.06), red, r2=.08)
    ball(.09, (0, .2, 2.06), bulb)

    stage.laser = _laser()
    for a, b in (((-1.35, .35, .45), (1.15, .35, 2.7)),                   # a kneels under this one ...
                 ((.02, .3, .02), (2.1, .3, .95)),                        # ... b jumps over this one
                 ((-2.1, 1.17, .35), (2.1, 1.17, 1.75)), ((-2.1, 1.21, 2.1), (2.1, 1.21, .55)), ((-2.1, -.1, 1.9), (-.9, -.1, .02)),
                 ((2.1, .7, 2.3), (1.0, .7, .02)), ((-2.1, 1.25, 1.2), (2.1, 1.25, 1.35))):
        beam(stage, a, b)
    into(stage.scene.collection)

    world = stage.scene.world = bpy.data.worlds.new("world")
    air = node(world, "BACKGROUND").inputs
    key = _light(stage, "key", "SUN", .12, turned=(.75, .35, 0))
    rim = _light(stage, "rim", "SUN", .2, turned=(-1.0, -.5, 0))
    rim.use_shadow = False
    cold = _light(stage, "fridge", "POINT", .3, at=(0, -1.1, 1.2))
    cold.color = (1, .93, .75)
    cold.use_shadow = False                                               # so near and so soft that one sample a pixel only gives speckle
    beams, shine = (node(m, "BSDF_PRINCIPLED").inputs["Emission Strength"] for m in (stage.laser, bulb))

    def mood(light, fridge=0):
        def between(*pairs):
            return [night + (day - night) * light for night, day in pairs]
        air[0].default_value = (*between((.40, .95), (.38, .88), (.66, .80)), 1)
        air[1].default_value, = between((.42, .55))
        key.energy, rim.energy = between((1.25, 2.0), (1.3, .6))
        key.color = between((.74, 1), (.68, .93), (1, .82))
        rim.color = between((.55, 1), (.5, .8), (1, .75))
        cold.energy = 12 * fridge
        beams.default_value, shine.default_value = 2.2 * (1 - light), 3 * light
    return mood


PLACES = {"kitchen": kitchen}
