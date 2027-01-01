"""Skits, inside Blender: the gags. A gag is one shot of a story: its own things, poses and camera.

    GAGS[id](stage) -> step(t, dur, v)

The first call builds the gag's things, `step` puts everything where it belongs t seconds into a shot of `dur` seconds;
v = [start, end] of each line in it. There is no memory between pictures: they may be made in any order.
stage (skit_kit's) also has:
    a, b      the two Persons, `loud` already set for this picture
    place     the place's collection, `mood(light, fridge)` its light (skit_places)
    at        for each line of the shot, when each of its caption pieces begins (seconds in the line)

Moments that are heard too stand in skit_beats. A shot gets longer with its lines, never the moves in it: whatever goes on to
the end (a slow camera, a walk) must stop or slow down, see `drift`.
Skirts: no crouched walk; going down on the knees, up again and sitting on the heels only from the waist up; jumps on the knees only from above;
whoever kneels towards the camera has a table in front of the lap.
"""
import math
import random

import bpy
from mathutils import Euler

import skit_beats as B
from skit_kit import S, V, ball, box, cam, cup, cyl, empty, mat, mesh, obj, tree
from skit_people import CUD, DEAD, FUN, JOY, OH, SOFT, blink
from skit_places import beam

GAGS = {}
TURN = 2 * math.pi


def gag(make):
    def build(stage):
        step = make(stage)

        def whole(t, dur, v):
            step(t, dur, v)
            stage.a.thicken()
            stage.b.thicken()
        return whole
    GAGS[make.__name__] = build
    return make


def on(stage, place=True, a=True, b=True):
    """What this gag shows."""
    stage.place.hide_render = not place
    stage.a.show(a)
    stage.b.show(b)


def drift(t, speed, usual, dur):
    """How far something went that moves all through the shot: in a shot longer than `usual` seconds no further than in that."""
    return speed * t * min(1, usual / dur)


def hop(t):
    """0 to 1, two hops a second."""
    return abs(math.sin(t * TURN))


# ---- things

def cake(loc, k=1.0, parent=None):
    """A slice of strawberry cake on a plate."""
    e = empty(loc, parent)
    pink, sponge, cream = mat("#f59ac0"), mat("#f6cf7f"), mat("#fff6ea")
    cyl(.27 * k, .02 * k, (0, 0, -.02 * k), mat("#f4efe6"), e, r2=.3 * k, seg=14)
    for z, h, colour in ((0, .07, sponge), (.07, .025, cream), (.095, .07, sponge), (.165, .04, pink)):
        _layer(z, h, colour, e, k)
    ball(.045 * k, (0, .05 * k, .24 * k), mat("#e23b4e"), e, (1, 1, 1.15))
    box(.03 * k, .03 * k, .015 * k, (0, .05 * k, .285 * k), mat("#5d9e5a"), e)
    return e


def _layer(z, h, colour, parent, k):
    """One layer of the slice."""
    def make(bm):
        corners = (-.02, -.2), (.17, .12), (0, .16), (-.17, .10)
        low, high = ([bm.verts.new((x * k, y * k, up)) for x, y in corners] for up in (0, h * k))
        bm.faces.new(high)
        bm.faces.new(low[::-1])
        for i in range(4):
            j = (i + 1) % 4
            bm.faces.new((low[i], low[j], high[j], high[i]))
    return obj(mesh(("layer", h, k), make), colour, (0, 0, z * k), parent)


def frosting(who):
    """Two dabs of pink frosting; call what it returns after every pose, then they stay on the cheek."""
    dabs = [ball(r, (0, 0, 0), mat("#f59ac0")) for r in (.012, .007)]

    def stay():
        for dab, spot in zip(dabs, who.body["frosting"]):
            who.stick(dab, spot)
    return stay


def red_light():
    """The colour of the light pen's dot."""
    m = bpy.data.materials.new("dot")
    nodes = tree(m).nodes
    nodes.clear()
    shine, out = nodes.new("ShaderNodeEmission"), nodes.new("ShaderNodeOutputMaterial")
    shine.inputs[0].default_value, shine.inputs[1].default_value = (1, .01, .03, 1), 1.6
    tree(m).links.new(shine.outputs[0], out.inputs[0])
    return m


def red_dot():
    return cyl(.05, .004, (0, 0, 0), red_light(), seg=9)


def table():
    """The kitchen table the two hide behind, a at x = -.27 and b at .27."""
    box(3.2, .5, .86, (0, -.42, 0), mat("#4f8f8a"))
    box(3.3, .6, .05, (0, -.42, .86), mat("#a8693f"))
    cup((.62, -.45, .91), "#f1c65b", k=1.4)


def bowl(colour):
    """A bowl of cereal."""
    e = empty()
    cyl(.055, .07, (0, 0, 0), mat(colour), e, r2=.105, seg=11)
    cyl(.095, .004, (0, 0, .063), mat("#f4efe6"), e, seg=11)
    r = random.Random(3)
    for _ in range(9):
        spot = r.uniform(-.06, .06), r.uniform(-.06, .06), .064
        box(.022, .022, .014, spot, mat(r.choice(("#f1a648", "#e8843c", "#f6cf7f"))), e)
    return e


def cookie_jar(loc):
    e = empty(loc)
    e.scale = (.72, .72, .72)
    lid = mat("#c96f62")
    cyl(.12, .24, (0, 0, 0), mat("#e8c48c"), e, r2=.13, seg=11)
    cyl(.135, .04, (0, 0, .24), lid, e, seg=11)
    ball(.03, (0, 0, .29), lid, e)
    box(.13, .01, .08, (0, -.13, .09), mat("#f4efe6"), e)
    cyl(.028, .012, (0, -.137, .13), mat("#a8693f"), e, rot=(math.pi / 2, 0, 0))
    return e


# ---- The 3 AM cake heist

@gag
def clock(stage):
    """A clock at three in the morning, then the target: the last slice of cake, turning in front of rays."""
    on(stage, False, False, False)
    flat = (math.pi / 2, 0, 0)
    dark, white, red = mat("#241f3d"), mat("#f4efe6"), mat("#c96f62")
    face = empty((0, 0, 1.5))
    box(8, .1, 8, (0, .3, -4), mat("#39406e"), face)
    cyl(.62, .08, (0, .24, 0), red, face, rot=flat, seg=16)
    cyl(.54, .03, (0, .16, 0), white, face, rot=flat, seg=16)
    for i in range(12):
        a = i * TURN / 12
        box(.035, .02, .05 if i % 3 else .1, (.45 * math.sin(a), .11, .45 * math.cos(a)), dark, face, rot=(0, a, 0))
    box(.05, .02, .28, (0, .09, 0), dark, face, rot=(0, math.pi / 2, 0))
    box(.035, .02, .42, (0, .08, 0), dark, face)
    second_hand = box(.015, .02, .46, (0, .07, 0), mat("#e02a3a"), face)
    ball(.04, (0, .07, 0), dark, face)

    show = empty((10, 0, 0))                                              # the cake's own corner, far from the clock
    slice_ = cake((0, 0, 1.0), 1.5, show)
    cyl(.55, .98, (0, 0, 0), mat("#4b4478"), show, seg=12)
    box(8, .1, 6, (0, 2, -1), mat("#1b1838"), show)
    rays = [box(.05, .02, 3.4, (0, 1.8, 1.25), mat("#4a3f86", emit=.35), show) for _ in range(9)]

    def step(t, dur, v):
        target = v[0][0] + stage.at[0][-1] - B.TARGET_EARLY
        second_hand.rotation_euler.y = TURN * (.9 + int(t / B.TICK) / 60)
        if t < target:
            stage.mood(.12)
            near = drift(t, 1, 1.94, target)
            cam((0, -3.4 + .5 * near, 1.5), (0, 0, 1.5), roll=.05 - .04 * near)
            return
        t -= target
        stage.mood(.75)
        slice_.rotation_euler.z = .5 + 1.3 * t
        slice_.location.z = 1.0 + .03 * hop(t)
        for i, ray in enumerate(rays):
            ray.rotation_euler.y = i * TURN / 9 + .4 * t
        cam((10, -2.5 + .35 * S(t, 0, .25), 1.65), (10, 0, 1.17))
    return step


@gag
def peek(stage):
    """Two heads come up from behind the table: a looks around, then b, much too happy."""
    on(stage)
    table()

    def step(t, dur, v):
        stage.mood(0)
        a, b = (S(t, start, start + long) for start, long in zip(B.POPUP_AT, (.30, .25)))
        look = math.sin(t * 3) * (t < 1)
        talks = t > v[0][0]
        stage.a.rise(-.27, 0, a, t, head=(.35 * look, 0), gaze=(.25 * look, 0), keys=stage.a.face(DEAD, blink(t, 1.6)))
        stage.b.rise(.27, 0, b, t, head=(-.1, -.05 * b), tilt=.12 * math.sin(t * TURN) * talks,
                     keys=stage.b.face(FUN if talks else OH, blink(t, 2.1)))
        cam((0, -2.6 + drift(t, .12, 3, dur), 1.42), (0, 0, 1.22))
    return step


@gag
def ask(stage):
    """Close on a, who looks at b from the side."""
    on(stage)
    table()

    def step(t, dur, v):
        stage.mood(0)
        stage.a.rise(-.27, 0, 1, t, head=(.22, 0), gaze=(.25, 0), keys=stage.a.face(DEAD, blink(t, .2)))
        stage.b.rise(.27, 0, 1, t, keys=stage.b.face(FUN))
        cam((-.2, -1.75, 1.42), (-.2, 0, 1.30), roll=.03)
    return step


@gag
def me(stage):
    """Close on b, whose hand shoots up: "Me!"."""
    on(stage)
    table()

    def step(t, dur, v):
        stage.mood(0)
        up = v[0][0] + stage.at[0][-1] - B.HAND_EARLY
        a = S(t, up, up + .2)
        stage.a.rise(-.27, 0, 1, t, head=(.3, 0), gaze=(.3, 0), keys=stage.a.face(DEAD))
        stage.b.rise(.27, 0, 1 + .12 * a, t, R=V((-.12, -.25, .96)).lerp(V((-.27, -.14, 1.46)), a), head=(-.12, 0), tilt=.1 * a,
                     keys=stage.b.face(JOY if a > .5 else FUN))
        cam((.2, -1.75, 1.42), (.2, 0, 1.30), roll=-.03)
    return step


@gag
def can(stage):
    """Closer on a, who leans over to b with a small smile."""
    on(stage)
    table()

    def step(t, dur, v):
        stage.mood(0)
        stage.a.rise(-.27, 0, 1, t, head=(.3, .03), gaze=(.3, 0), lean=(.08, 0), tilt=.08, keys=stage.a.face(SOFT, blink(t, .15)))
        stage.b.rise(.27, 0, 1, t, head=(-.3, 0), keys=stage.b.face(FUN))
        cam((-.16, -1.4, 1.42), (-.18, 0, 1.33), roll=.03)
    return step


@gag
def yes(stage):
    """b hops for joy behind the table."""
    on(stage)
    table()

    def step(t, dur, v):
        stage.mood(0)
        joy = S(t, v[0][0], v[0][0] + .12)
        stage.a.rise(-.27, 0, 1, t, head=(.2, 0), keys=stage.a.face(SOFT, blink(t, 1.1)))
        stage.b.rise(.27, 0, 1 + .22 * hop(t) * joy, t, head=(-.05, -.05), tilt=.14 * math.sin(t * TURN) * joy, keys=stage.b.face(JOY))
        cam((.06, -1.9, 1.42), (.06, 0, 1.27), roll=-.02)
    return step


@gag
def laser(stage):
    """Red beams across the kitchen: a sinks on her heels and slides under one, b just jumps over the next."""
    on(stage)
    speed, slow_from, usual = .40, 3.25, 5.5                              # at slow_from every foot is just under its hip: no jump

    def step(t, dur, v):
        stage.mood(0)
        slower = min(1, (usual - slow_from) / (dur - slow_from))          # in a longer shot the way stays as long
        gone = speed * (min(t, slow_from) + slower * max(0, t - slow_from))
        stride = .10 * (slower if t > slow_from else 1)
        steps = t / (2 * B.STEP)

        y = 1.0 - gone                                                    # a: walks, kneels from .5 to 3.15, walks on
        kneels = S(t, .5, .95) * (1 - S(t, 2.7, 3.15))
        keys = stage.a.face(DEAD, blink(t, .4, 2.4))
        if .5 <= t < 3.15:
            stage.a.loaf(-.36, y, t, kneels, h=.03 * hop(t) * (kneels > .99), head=(.12 * math.sin(t * 3) * kneels, -.05 * kneels), keys=keys)
        else:
            stage.a.walk(-.36, y, steps, t, A=stride, lift=.07, bob=.01, m=max(1 - S(t, .2, .5), S(t, 3.15, 3.45)), keys=keys)

        off = abs(t - B.HOP_AT)                                           # b: the beam is where she is at HOP_AT
        up = .36 * max(0, 1 - (off / B.HOP_HALF) ** 2)
        walks = S(off, .3, .45)
        out, high = 1 - walks, .95 + .35 * (1 - walks) + up               # her arms fly out
        stage.b.walk(.36, 1.05 - gone, steps + .5, t, A=stride, lift=.1, bob=.02, m=walks, up=up, L=(.21 + .18 * out, -.12, high),
                     R=(-.21 - .12 * out, -.12, high), keys=stage.b.face(JOY if walks < .5 else FUN))

        if B.LASER_CUTS[0] <= t < B.LASER_CUTS[1]:                                                  # nearer and lower, only while a is down
            cam((0, y - 2.4, 1.50), (0, y, 1.23))                         # its lower edge is above her lap: on her heels a skirt is open to the front
        else:                                                             # waist up: a skirt opens on the way down and up
            cam((0, y - 2.75, 1.70), (0, y, 1.70))
    return step


@gag
def dot(stage):
    """A red dot dances on the floor. b hides something behind her back, a can't look away."""
    on(stage)
    light = red_dot()

    def dance(t):
        return V((.38 * math.sin(t * 4.2) * S(t, .2, .8), -.29 + .08 * math.sin(t * 7.3), .006))

    def step(t, dur, v):
        stage.mood(0)
        light.location = V((1.7, -.34, .006)).lerp(dance(max(0, t - .3)), S(t, B.DOT_AT, B.DOT_AT + .5))
        sees = S(t, .5, .75)
        side = max(-.55, min(.55, (light.location.x + .24) * 1.3))
        lies = S(t, v[1][0] - .1, v[1][0] + .1) * (1 - S(t, v[1][1] - .25, v[1][1]))      # "Relax": looks up while she says it
        stage.a.stand(-.24, 0, t, L=(.17, -.24, 1.0), R=(-.17, -.24, 1.0), curl=(.8, .8),
                      head=(sees * side * (1 - .75 * lies), .42 * sees * (1 - .8 * lies)), gaze=(sees * side * .7, .18 * sees),
                      lean=(0, .12 * sees), keys=stage.a.face(OH if sees > .5 and lies < .5 else DEAD))
        stage.b.stand(.28, 0, t, head=(-.42 * sees, .02), gaze=(-.2 * sees, 0), R=(-.09, .20, .95), elbow=(None, (-1, .5, 0)),
                      keys=stage.b.face(OH if t < v[0][1] else FUN, blink(t, 1.0, 3.1)))
        cam((0, -3.05, 1.62), (0, -.1, .90))
    return step


@gag
def pounce(stage):
    """a jumps after the dot on all fours, six times, and never gets it. From above: a low camera sees up her skirt."""
    on(stage, b=False)
    light = red_dot()
    spots = -.05, .20, -.20, .18, -.1, 0, 0                               # x of every landing
    land = B.JUMP_LAND / B.JUMP

    def step(t, dur, v):
        stage.mood(0)
        i, u = int(t / B.JUMP), t / B.JUMP % 1
        here, there, after = spots[i], spots[i + 1], spots[min(B.JUMPS, i + 2)]
        x = here + (there - here) * S(u, 0, land)
        h = .30 * math.sin(math.pi * min(1, u / land))
        away = (after - there) * S(u, land, land + .3)                    # the dot slips off to its next place
        light.location = there + away, -.48, .006
        reach = 1 - S(u, .35, land)                                       # hands: 1 = in the air, 0 = on the floor
        front, high = -.56 + .18 * reach, .06 + .62 * reach + h
        stage.a.loaf(x, .05, t, h=h, L=(.13, front, high), R=(-.13, front, high), lean=(0, .85 - .65 * reach), head=(.5 * away, -.45),
                     gaze=(.5 * away, .1), curl=(.3, .3),
                     keys={"Fcl_EYE_Spread": .8, "Fcl_MTH_O": .35 if i % 2 else 0, "Fcl_MTH_Fun": .8})
        cam((0, -1.5, 2.5), (0, -.17, .53), 46)                           # steep: from 1.7 m her shorts show at the side of her lap
    return step


@gag
def pointer(stage):
    """b with the light pen in her hand. She winks."""
    on(stage, a=False)
    pen, tip = cyl(.013, .13, (0, 0, 0), mat("#c9ccd6")), cyl(.0135, .012, (0, 0, 0), red_light())

    def step(t, dur, v):
        stage.mood(0)
        wave = .035 * math.sin(t * 2 * TURN)
        hand = V((-.08 + wave, -.27, 1.29 + .02 * math.sin(t * 3) * S(t, .05, .3)))
        smiles = {**SOFT, "Fcl_MTH_Fun": 1}
        winks = {**CUD, "Fcl_EYE_Joy": 0, "Fcl_EYE_Joy_R": 1}
        stage.b.stand(0, 0, t, R=hand, curl=(.2, 1.2), head=(-.05, .02), tilt=.12, gaze=(-.12 + wave, .1),
                      keys=smiles if t < B.CLICK_AT[1] else winks)
        turned = Euler((math.pi / 2 + .35, 0, -.1 + 3 * wave))
        pen.location = hand + V((0, .03, -.015))
        tip.location = pen.location + turned.to_matrix() @ V((0, 0, .13))
        pen.rotation_euler = tip.rotation_euler = turned
        cam((0, -1.35 + drift(t, .1, 2, dur), 1.42), (0, 0, 1.36), roll=-.04)
    return step


@gag
def fridge(stage):
    """Seen from inside the fridge: the door opens, the plate is empty. a turns to b, who has frosting on her cheek."""
    on(stage)
    shelf, white = mat("#b9cbd8"), mat("#f4efe6")
    inside = empty((0, .2, .10))
    box(1.5, .35, .03, (0, -1.0, .93), shelf, inside)
    frost = frosting(stage.b)
    cyl(.17, .012, (0, -1.0, .965), mat("#cfd3e6"), inside, r2=.19, seg=14)             # the plate, crumbs, a dab of frosting
    r = random.Random(2)
    for _ in range(9):
        box(.016, .016, .012, (r.uniform(-.09, .09), -1.0 + r.uniform(-.09, .05), .978), mat("#f6cf7f"), inside)
    ball(.02, (.05, -1.04, .985), mat("#f59ac0"), inside)
    cyl(.05, .17, (-.225, -1.06, .96), mat("#dfe8f0"), inside)                          # a bottle and a jar
    cyl(.028, .05, (-.225, -1.06, 1.13), mat("#5a8fd6"), inside)
    cyl(.055, .12, (.225, -1.06, .96), mat("#c23b4a"), inside)
    cyl(.057, .02, (.225, -1.06, 1.08), white, inside)
    for x in (-.272, .272):
        box(.05, .06, 1.6, (x, -1.06, .4), shelf, inside)
    box(.6, .06, .06, (0, -1.06, 1.60), shelf, inside)
    box(.16, .05, .03, (0, -1.06, 1.57), mat("#fff6d8", emit=1.5), inside)
    door = box(1.7, .04, 2.4, (0, -1.25, 0), mat("#cfd8e0"))
    for o in (door, *(o for o in inside.children if o.type == "MESH")):
        o.visible_shadow = False                                          # its edges would lie on arms and shirts as speckle

    def step(t, dur, v):
        is_open = S(t, B.DOOR_AT, .5)
        stage.mood(0, is_open)
        door.location.x = 1.75 * is_open
        down = S(t, B.GONE_AT, B.GONE_AT + .3)                            # a looks at the plate ...
        turn = S(t, v[0][0], v[0][0] + .3)                                # ... then they look at each other ...
        proud = S(t, v[0][1] + .2, v[0][1] + .5)                          # ... and b turns to the camera
        hands = {"L": (.12, -.24, 1.0), "R": (-.12, -.24, 1.0), "curl": (.5, .5)}
        gone = t >= B.GONE_AT
        caught = {"Fcl_MTH_Small": .8, "Fcl_EYE_Spread": .3}
        stage.a.stand(-.21, 0, t, head=(.42 * turn, .24 * down * (1 - turn)), gaze=(.35 * turn, .2 * down * (1 - turn)),
                      keys=stage.a.face(DEAD if gone else FUN, blink(t, 1.3, v[1][1] + .3)), **hands)
        stage.b.stand(.21, 0, t, head=(.30 * turn * (1 - proud) - .12 * proud, .02), gaze=(.35 * turn * (1 - proud), -.1 * turn * (1 - proud)),
                      tilt=-.12 * proud, keys=stage.b.face(FUN if not gone else caught if proud < .5 else JOY), **hands)
        frost()
        cam((0, -2.05 + .1 * S(t, 1, dur), 1.45), (0, 0, 1.27))
    return step


@gag
def lights(stage):
    """The lamp goes on: the "lasers" are red wool, and this is their own kitchen."""
    on(stage)
    frost = frosting(stage.b)
    wool = empty((0, -.30, .13))
    for end in ((-2.1, .5, .02), (.02, .3, .02), (2.1, -.2, .02)):
        beam(stage, (.02, -.3, .2), end, .007)
    ball(.13, (0, 0, 0), mat("#e02a3a"), wool)
    for i in range(5):
        cyl(.134, .012, (0, 0, -.006), mat("#b81f30"), wool, rot=(i * .7, i * 1.1, 0), seg=12)

    def step(t, dur, v):
        stage.mood(1 if t > B.LIGHT_AT else 0)
        blinded = S(t, B.LIGHT_AT, B.LIGHT_AT + .12) * (1 - S(t, .95, 1.15)) > .5
        shrug = S(t, v[0][0], v[0][0] + .2) * (1 - S(t, v[0][1] + .1, v[0][1] + .35))
        soft = S(t, v[1][0] - .35, v[1][0] - .05)                         # a's answer comes
        looks = S(t, 1.2, 1.5) * (1 - soft)
        squint = {"Fcl_EYE_Close": 1, "Fcl_MTH_Small": .5}
        stage.a.stand(-.3, 0, t, head=(.35 * looks - .15 * soft, 0), gaze=(.3 * looks, 0), R=(-.21, -.05, .84),
                      keys=stage.a.face(squint if blinded else SOFT if soft > .5 else DEAD, blink(t, 2.4)))
        stage.b.stand(.3, 0, t, L=V((.21, -.03, .83)).lerp(V((.31, -.20, 1.10)), shrug), R=V((-.21, -.03, .83)).lerp(V((-.29, -.20, 1.10)), shrug),
                      head=(-.25 * S(t, 1.0, 1.3), 0), tilt=.08 * math.sin(t * 5) * shrug,
                      keys=stage.b.face(squint if blinded else FUN if soft >= .5 else OH, blink(t, 3.0)))
        frost()
        cam((0, -3.05, 1.5), (0, 0, 1.08))
    return step


@gag
def cereal(stage):
    """They sit on the floor at a low table with cereal, the cookie jar between them: the next target. It rattles."""
    on(stage)
    bowls = bowl("#b9a5e6"), bowl("#f59ac0")
    box(1.3, .42, .36, (0, -.62, 0), mat("#4f8f8a"))                      # hides the laps: from the front one sees under a skirt there
    box(1.36, .48, .05, (0, -.62, .36), mat("#a8693f"))
    jar = cookie_jar((0, -.6, .41))

    def step(t, dur, v):
        stage.mood(1)
        looks = S(t, v[0][0] - .2, v[0][0] + .1)
        joy = S(t, v[1][0], v[1][0] + .1)
        lean = S(t, v[1][1] + B.LEAN_AFTER, v[1][1] + B.LEAN_AFTER + .4)
        up = .03 * hop(t) * joy
        for thing, x, z in zip(bowls, (-.29, .29), (0, up)):
            thing.location = x, -.27, .52 + z
        stage.a.loaf(-.29, 0, t, L=(.115, -.27, .57), R=(-.115, -.27, .57), curl=(.7, .7), head=(.12 * looks, .18 * looks),
                     gaze=(.22 * looks, .15 * looks), tilt=.10 * lean, lean=(.06 * lean, 0),
                     keys=stage.a.face(SOFT, blink(t, .4, v[1][1] + .1)))
        stage.b.loaf(.29, 0, t, h=up, L=(.115, -.27, .57 + up), R=(-.115, -.27, .57 + up), curl=(.7, .7), head=(-.25 * (1 - joy), 0),
                     tilt=-.14 * lean + .08 * math.sin(t * TURN) * joy, lean=(-.08 * lean, 0), keys=stage.b.face(JOY if joy > .5 else FUN))
        jar.rotation_euler.y = .05 * math.sin(t * 26) * S(t, v[1][1] + B.RATTLE_AFTER, v[1][1] + B.RATTLE_AFTER + .1)
        cam((0, -2.7 + drift(t, .1, 6, dur), 1.48), (0, 0, .70))
    return step
