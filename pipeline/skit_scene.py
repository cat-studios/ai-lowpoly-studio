"""Skits, inside Blender: a scene of a story, built from its words (skit_story). It does for a story what skit_gags does by hand.

    scene(stage, shot) -> step(t, dur, v)      like a gag: nothing is remembered between two pictures

stage (skit_kit's) also has:
    a, b      the two Persons, `loud` already set for this picture; b is None in a solo: what is big then stands on the free side
    at        for each line of the shot, when each of its caption pieces begins (seconds in the line)
    light     light(name, face) of skit_rooms
    rooms     {place: Room}, filled here: a room is built when the first scene plays in it
    things    {name: definition} of skit_things
    seed      the story's: colours, blankets, cameras, small moves
shot["scene"] is the story's scene, shot["door"] and shot["rest"] what `doors` and `rests` give it.

A hand has its place on the hand-made body (skit_people.FIXED, the left hand's side is +), `Person.hand` moves it to the body at hand.
What nobody needs to look after in a story, because it holds by construction:
    skirts    people sit only in a box or bed, or on the couch under a blanket; the camera looks down on people, never up; a hop is 6 cm
    faces     the camera stands as far away as faces and things need; a thing before a face gets smaller; captions go under faces
"""
import functools
import itertools
import math
import random

import bmesh
from mathutils import Matrix

import skit_rooms
from skit_beats import CHAT
from skit_kit import S, V, box, cam, empty, mat, mesh, obj
from skit_people import DEAD, FUN, IN_BED, JOY, OH, SEAT, SOFT, blink
from skit_story import DOOR_EVENTS, HOP, SIZES, THING_EVENTS, TO_THE_END, TOUCH, TOUCHING, WALK, WEATHER, moments, seen
from skit_things import Shower, Thing, growth
from skit_touch import Touch

SIDE = {"a": -1, "b": 1}                                                  # a stands left in the picture, b right
FACE_LIGHT = {"day": .35, "cosy": .4, "evening": .4, "night": .5, "dark": .5}
# Much, because a face is 40 pixels wide: the body has to tell it too. For every mood: the face; ways to rest the hands (REST), another
# one each scene; and what isn't 0 of curl (bent fingers), fore (leaning forward), down (head), tilt (head to the other one),
# lean (the body to the other one), away (turned from the other one), shoulders (up)
MOODS = {
    "flat": (DEAD, ("hang", "arm", "behind", "clasped"), {}),
    "soft": (SOFT, ("clasped", "behind", "arm", "hang"), {"tilt": .12, "lean": .03}),
    "happy": ({**JOY, "Fcl_MTH_Joy": 1}, ("open", "behind", "hips", "chest"), {"curl": .3, "down": -.06, "tilt": .08}),
    "pleading": ({"Fcl_EYE_Spread": 1, "Fcl_BRW_Surprised": .6, "Fcl_MTH_Sorrow": 1}, ("begging",),
                 {"fore": .13, "down": .10, "tilt": .16, "lean": .05, "shoulders": .12}),
    "cuddly": ({"Fcl_EYE_Joy": 1, "Fcl_BRW_Fun": 1, "Fcl_MTH_Fun": 1}, ("chest", "clasped", "arm"), {"tilt": .30, "lean": .15}),
    "huffy": ({"Fcl_BRW_Angry": 1, "Fcl_EYE_Angry": .8, "Fcl_MTH_Angry": 1}, ("hips", "crossed", "hip"),
              {"curl": 1.1, "fore": -.05, "down": -.13, "away": .5}),
    "shocked": ({"Fcl_EYE_Surprised": 1, "Fcl_BRW_Surprised": 1, "Fcl_MTH_O": 1}, ("up", "fists"),
                {"curl": .15, "fore": -.09, "down": -.05, "shoulders": .22}),
    "asleep": ({"Fcl_EYE_Close": 1, "Fcl_MTH_O": .25}, ("hang", "clasped"), {"curl": .6, "fore": .08, "down": .27, "tilt": .26, "lean": .04}),
    "amazed": ({"Fcl_EYE_Spread": 1, "Fcl_BRW_Surprised": .8, "Fcl_MTH_Joy": 1}, ("chest", "open", "begging"), {"curl": .4, "fore": .08, "down": -.09, "shoulders": .08}),
    "scared": ({"Fcl_EYE_Spread": 1, "Fcl_BRW_Sorrow": .5, "Fcl_MTH_Sorrow": 1}, ("fists", "chest"),
               {"curl": 1.0, "fore": -.10, "down": .12, "lean": -.10, "shoulders": .30}),
}
# How a mood moves. While it speaks: where the hands go, one after the other with the caption pieces (WAYS, "" = they stay), and how much
# head and body say with each piece. When the other one has spoken: what it does ("brow", "still" = only the
# face changes), and the face from then on.
MANNER = {
    "flat": (("", "low", ""), .035, 0, ("brow", "still", "tilt"), {"Fcl_EYE_Close": .12, "Fcl_BRW_Surprised": .6, "Fcl_MTH_Down": .35}),
    "soft": (("offer", "", "chest", "low"), .06, .010, ("nod", "tilt"), {**SOFT, "Fcl_EYE_Close": .05, "Fcl_MTH_Fun": 1}),
    "happy": (("both", "raise", "together", "offer"), .08, .025, ("nod", "back", "tilt"), FUN),
    "pleading": (("together", "both"), .07, .035, ("tilt", "nod"), {"Fcl_EYE_Spread": 1, "Fcl_BRW_Surprised": 1, "Fcl_MTH_Small": .8}),
    "cuddly": (("chest", "offer", "together"), .05, .015, ("tilt", "nod"), JOY),
    "huffy": (("",), .10, .045, ("back", "still"), {"Fcl_BRW_Angry": 1, "Fcl_EYE_Close": .75, "Fcl_MTH_Angry": .8}),
    "shocked": (("",), .05, .020, ("back",), {"Fcl_EYE_Surprised": 1, "Fcl_BRW_Surprised": 1, "Fcl_MTH_Small": .8}),
    "asleep": (("",), 0, 0, (), {}),
    "amazed": (("raise", "together", "both"), .08, .030, ("back", "nod"), {"Fcl_EYE_Spread": 1, "Fcl_BRW_Surprised": 1, "Fcl_MTH_O": .4}),
    "scared": (("",), .04, 0, ("back",), {"Fcl_EYE_Spread": 1, "Fcl_BRW_Surprised": .8, "Fcl_MTH_Small": .9}),
}
HOPS = {"happy": (.030, .060), "amazed": (.018, .045)}                    # metres on the beat: in a close-up, further away
WAYS = {                                                                  # for the hand away from the other one, then the inner one
    "offer": ((.31, -.27, 1.21), None), "low": ((.27, -.26, 1.10), None), "raise": ((.27, -.24, 1.35), None), "chest": ((.06, -.25, 1.25), None),
    "both": ((.31, -.25, 1.23), (.27, -.27, 1.17)), "together": ((.07, -.27, 1.18), (.07, -.27, 1.18)),
}
# Where the hands rest: the outer one and its elbow, then the inner one; x counts to the hand's own side
OUT = (1, .5, -.6)                                                       # an elbow that stands out
_HANG, _HIP, _BACK = ((.21, -.03, .84), None), ((.165, -.05, .99), OUT), ((.04, .15, .95), (1, .5, -.4))
REST = {
    "hang": (_HANG, _HANG), "hip": (_HIP, _HANG), "hips": (_HIP, _HIP), "behind": (_BACK, _BACK),
    "clasped": (((-.03, -.25, 1.12), (.7, .3, -.8)), ((-.03, -.23, 1.12), (.7, .3, -.8))),        # one hand on the other, before the tummy
    "arm": (_HANG, ((-.13, -.24, 1.07), (.7, .3, -.8))),                  # the inner arm across the tummy, to the other one
    "crossed": (((-.13, -.23, 1.13), (.8, .3, -.7)), ((-.08, -.32, 1.09), (1, -.6, -.4))),
    "open": (((.29, -.20, 1.13), None),) * 2, "chest": (((.075, -.235, 1.26), None),) * 2, "begging": (((-.004, -.25, 1.30), None),) * 2,
    "fists": (((.055, -.22, 1.32), None),) * 2, "up": (((.25, -.20, 1.34), None),) * 2,
}
LOW = {"hang": 0, "behind": .08, "hip": .08, "hips": .10, "clasped": -.05, "arm": .03}     # who sits or stands at the table lays them down: x more than LAP (on the couch 60 % of it)
WIDE_EYES = {**DEAD, "Fcl_EYE_Close": 0, "Fcl_EYE_Spread": .5}            # all that a flat face shows of a surprise
SURPRISES = {"drop", "grow", "multiply", "roll_in", "fly_off", "vanish", "pop_up", "swallow", "appear", "shake", "lights_off", "lights_on", "open", "close"}
HIPS = {"sit": SEAT, "bed": IN_BED, "in_box": IN_BED}
LAP = {"sit": (.085, -.30), "bed": (.13, -.26), "in_box": (.15, -.24), "counter": (.13, -.33)}
RIM = {"bed": .66, "in_box": .54}                                         # no hand goes lower: bed, edge of the box; on the couch the own lap
LOW_TABLE = .34
COUCH_Y, COUCH_TOP, COUCH_BACK = .10, .42, .86                            # its middle when people sit on it at y = 0; its seat and its back
IN_FRONT = {"sit": .64, "in_box": .44}                                    # as near as things on the floor come to them: before their feet
BLANKETS = (("#5d6aa8", "#b9a5e6"), ("#d9849f", "#fff0e0"), ("#4f8f8a", "#bfe0d6"), ("#e0a03c", "#fff0c8"), ("#c96f62", "#f3dcb0"), ("#7c5da6", "#ffd98a"))
CARTONS = ("#c99a66", "#d3a672", "#c08f5b")
ANGLES = (0, .08, -.07, .13, -.12, .04)                                   # radians to the right, each scene another one
FAR = {"close": (1.35, 1.55, 1.45), "one": (1.95, 2.25, 1.8), "both": (2.1, 2.35, 1.95, 2.2)}      # metres, at least
DEEP = 4.9                                                                # and at most
UNDER_FACES, UNDER_THINGS = -.52, -.56                                    # captions end here; -1 = lower edge of the picture, 1 = upper
OVER_CHAT = 1 - (CHAT[0] - 5) / 192                                       # messages end here (5 rows: the camera comes a little nearer)
PHONE = .035, -.29, 1.10                                                  # the left hand at a phone
PHONES = "#f1ead9", "#3a3550"                                             # its case and its camera: no maker's sign


def doors(shots):
    """Whether the front door stands open when a scene begins, and to where: it stays as the scene before left it."""
    last = None
    for shot in shots:
        scene = shot["scene"]
        if scene["place"] != "hallway":
            last = None
        shot["door"] = last
        if scene["event"] in DOOR_EVENTS:
            last = scene["beyond"] if scene["event"] == "open" else None


def stays(shots):
    """What is still so from the scenes before. "wet": rain or snow in the same place, as long as nothing else happens; "many": how many
    copies there are of what has multiplied; "bare": the garden's own house isn't there, because the story brings one."""
    many, last, wet = {}, None, None
    bare = any(it["name"] == "house" for shot in shots for it in shot["scene"]["things"] if shot["scene"]["place"] == "garden")
    for shot in shots:
        scene = shot["scene"]
        event, name = scene["event"], scene["things"][0]["name"] if scene["things"] else None
        wet = event if event in WEATHER else wet if event == "none" and scene["place"] == last else None
        last = scene["place"]
        shot["wet"], shot["many"], shot["bare"] = wet, many.get(name, 0), bare
        if event == "multiply":
            many[name] = 8
        elif event in ("vanish", "fly_off"):
            many.pop(name, None)


def rests(shots, seed):
    """How each one's hands rest in each scene: by the mood, and never as in the scene before or as the other one's."""
    stays(shots)
    last = {}
    for n, shot in enumerate(shots):
        shot["rest"] = {}
        for i, p in enumerate(seen(shot["scene"])):
            ways = MOODS[shot["scene"][p]["mood"]][1]
            ways = [ways[(n + seed + i + k) % len(ways)] for k in range(len(ways))]
            last[p] = shot["rest"][p] = next((w for w in ways if w != last.get(p) and w not in shot["rest"].values()), ways[0])


def mix(a, b, k):
    return a + (b - a) * k


def blend(one, two, k):
    """Between two faces."""
    return two if k >= 1 else one if k <= 0 else {n: mix(one.get(n, 0), two.get(n, 0), k) for n in {**one, **two}}


def during(t, start, end, soft=.25):
    """1 from start to end, with a soft way in and out."""
    return S(t, start, start + soft) * (1 - S(t, end - soft, end))


def hit(t, at):
    """A short push: quickly there at `at`, slowly back."""
    return S(t, at - .07, at + .08) * (1 - S(t, at + .08, at + .45))


def reach(t, at, soft=.27):
    """0 to 1, quickly and a little too far, then back to 1."""
    return S(t, at, at + soft) + .09 * math.sin(math.pi * min(1, max(0, (t - at - .6 * soft) / .36)))


def beat(t):
    """0 on every half second (the song's beat, and where scenes begin), 1 between them."""
    return abs(math.sin(2 * math.pi * t))


# ---- what people sit in

def lap(who, y):
    """How high the blanket lies on her lap, y in front of (below 0) her hips."""
    front, knee, _ = who.seated()
    return SEAT + (knee - SEAT) * min(1, max(0, -y / front)) + who.thigh


def blanket(who, x, y, yaw, colours):
    """Striped, over the lap and down before the shins of who sits at (x, y); solid, so it closes what is between and under the thighs."""
    front, knee, _ = who.seated()
    e = empty((x, y, 0))
    e.rotation_euler.z = yaw
    top, wide, waist = knee + who.thigh, who.hips, SEAT + .19
    # from the back over the knees to the hem: (y, z) on top, (y, z) under it, how wide to each side. Round the hips it is pulled up to the
    # waist: a skirt gathers there
    edge = [((.12, waist), (.12, COUCH_TOP), wide), ((-.15, waist - .02), (-.15, COUCH_TOP), wide), ((-.21, lap(who, -.21)), (-.21, COUCH_TOP), wide - .03),
            ((-front + .05, top), (-front + .05, COUCH_TOP), wide - .055), ((-front - .045, top - .03), (-front + .07, COUCH_TOP - .02), wide - .06),
            ((-front - .085, knee - .02), (-front + .08, knee - .10), wide - .06), ((-front - .10, knee - .25), (-front + .08, knee - .25), wide - .05)]
    parts = [edge[0]]
    for one, two, n in zip(edge, edge[1:], (1, 1, 3, 1, 1, 4)):
        parts += [tuple(V(a).lerp(V(b), i / n) for a, b in zip(one[:2], two[:2])) + (mix(one[2], two[2], i / n),) for i in range(1, n + 1)]

    def ring(part, last):
        """Seven corners round it: flat on the thighs, a little lower between them, down at the sides."""
        top, under, wide = V(part[0]), V(part[1]), part[2]
        out = []
        for side, deep in ((-1, 1), (-1, .35), (-.72, 0), (0, .06), (.72, 0), (1, .35), (1, 1)):
            p = top.lerp(under, deep)
            out.append((side * wide, p.x, p.y + last * (.02 if deep in (0, 1) else -.01)))      # the hem isn't straight
        return out

    def loft(a, b):
        def make(bm):
            one, two = ([bm.verts.new(p) for p in ring_] for ring_ in (a, b))
            bm.faces.new(one)
            bm.faces.new(two[::-1])
            for i in range(7):
                bm.faces.new((one[i], two[i], two[(i + 1) % 7], one[(i + 1) % 7]))
            bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        return make
    for i, (a, b) in enumerate(zip(parts, parts[1:])):
        key = "blanket", i, round(front, 4), round(knee, 4), round(top, 4), round(wide, 4)
        obj(mesh(key, loft(ring(a, 0), ring(b, i == len(parts) - 2))), mat(colours[i % 2]), (0, 0, 0), e)
    return e


def carton(x, y, colour, w=.62, d=.56, h=.50):
    """An open box with its four flaps out."""
    e, m, inner = empty((x, y - .02, 0)), mat(colour), mat("#b3834f")
    box(w, d, .02, (0, 0, 0), inner, e)
    out = math.pi / 2 + .7
    for s in (-1, 1):
        box(w, .02, h, (0, s * d / 2, 0), m, e)
        box(.02, d, h, (s * w / 2, 0, 0), inner, e)
        flap = empty((s * w / 2, 0, h), e)
        flap.rotation_euler = 0, s * out, 0
        box(.02, d, .18, (0, 0, 0), m, flap)
        flap = empty((0, s * d / 2, h), e)
        flap.rotation_euler = -s * out, 0, 0
        box(w, .02, .18, (0, 0, 0), m, flap)
    box(.10, d + .004, .016, (0, 0, .001), mat("#e4c79a"), e)


def phone():
    """A plain one; from the front one sees its back."""
    e = empty()
    box(.082, .014, .165, (0, 0, -.0825), mat(PHONES[0]), e)
    box(.07, .003, .145, (0, .008, -.0725), mat("#cfe6ff", emit=.6), e)
    box(.026, .006, .026, (.02, -.009, .04), mat(PHONES[1]), e)
    return e


# ---- the camera

class Shot:
    """A camera that sees all of `points` [(place, how low in the picture it may be)]: `turn` = from how far right it looks, `down` = how
    much from above; at least `near` metres away. wide, high = how near the edges they may come (1 = the edge), top = where the highest
    of them would best be, None = all in the middle, or `low` of a picture above it."""

    def __init__(self, points, turn, down, near, wide=.94, high=.82, top=None, low=0):
        self.way = V((-math.sin(turn) * math.cos(down), math.cos(turn) * math.cos(down), -math.sin(down)))
        self.right = self.way.cross(V((0, 0, 1))).normalized()
        self.up = self.right.cross(self.way)
        seen_ = [(p.dot(self.right), p.dot(self.up), p.dot(self.way), low) for p, low in points]
        far = near
        while True:
            half = [(far + z) * .36 for _, _, z, _ in seen_]              # half the picture's height there: 36 mm high, a 50 mm lens
            xs = max(x - wide * .5625 * h for (x, *_), h in zip(seen_, half)), min(x + wide * .5625 * h for (x, *_), h in zip(seen_, half))
            ys = max(y - high * h for (_, y, *_), h in zip(seen_, half)), min(y - low * h for (_, y, _, low), h in zip(seen_, half))
            if xs[0] <= xs[1] and ys[0] <= ys[1] or far >= DEEP:
                break
            far += .05
        self.fits = xs[0] <= xs[1] + 1e-6 and ys[0] <= ys[1] + 1e-6
        up = sum(ys) / 2 - low * far * .36 if top is None else max(y - top * h for (_, y, *_), h in zip(seen_, half))
        self.middle = self.right * (sum(xs) / 2) + self.up * max(ys[0], min(ys[1], up))
        self.far = far

    def look(self, k=1.0, side=0.0, other=None, share=0.0):
        """k = how many times as far away, side = metres to the right; share = how far it is on its way to another one."""
        middle, far = (mix(self.middle, other.middle, share), mix(self.far, other.far, share)) if other else (self.middle, self.far)
        eye = middle + self.right * side - self.way * far * k
        cam(eye, eye + self.way)

    def sees(self, p):
        """(x, y, depth) of a point in the picture, the edges at -1 and 1."""
        depth = self.far + p.dot(self.way)
        return (p - self.middle).dot(self.right) / (depth * .2025), (p - self.middle).dot(self.up) / (depth * .36), depth


def corners(thing):
    """The corners of a thing and its copies as they stand now."""
    out = []
    for it in (thing, *thing.copies):
        if not it.shown[0].hide_render:
            at, k, size = it.root.location, it.root.scale, it.solid.size
            out += [V((at.x + a * size.x * k.x / 2, at.y + b * size.y * k.y / 2, at.z + c * size.z * k.z))
                    for a, b, c in itertools.product((-1, 1), (-1, 1), (0, 1))]
    return out


# ---- people

class Actor:
    """One character in one scene."""

    def __init__(self, who, side, part, spot, room_top, rng, rest, pair, wide):
        """rest = its key in REST; pair = the other one is in the picture too; wide = no close-up: small moves can't be seen."""
        self.who, self.side, self.pose = who, side, part["pose"]
        self.mood, self.act, self.wide = part["mood"], part["act"], wide
        self.x, self.y = spot
        self.z = who.sunk(HIPS[self.pose]) if self.pose in HIPS else 0
        self.face, _, how = MOODS[self.mood]
        self.curl, self.fore, self.down, self.tilt, self.lean, self.away, self.shoulders = (
            how.get(k, .5 if k == "curl" else 0) for k in ("curl", "fore", "down", "tilt", "lean", "away", "shoulders"))
        self.lean *= pair
        self.rim = lap(who, LAP["sit"][1]) + .045 if self.pose == "sit" else RIM.get(self.pose, room_top)      # None = nothing in front of the hands
        self.phase, self.yaw = rng.uniform(0, 6), side * (self.away or -rng.uniform(.04, .14))
        self.blinks = list(itertools.accumulate(rng.uniform(1.7, 3.4) for _ in range(12)))
        ways = REST[rest] if side > 0 else REST[rest][::-1]               # the left hand's first
        self.rest = [self._rest(e, rest, way[0]) for e, way in zip((1, -1), ways)]
        if rest == "clasped":                                             # the fingers to each other, not down
            self.curl = .12
        low = self._low(rest) or self.act in ("hold", "text")
        self.elbows = [V((e * elbow[0], *elbow[1:])) if elbow and not low else V((e * .35, .3, -1)) for e, (_, elbow) in zip((1, -1), ways)]
        self.around = .13 if rest in ("behind", "hip", "hips") and not low else .03      # hands go round the body, not through it
        self.eyes = V((self.x, self.y - .06, self.z + who.rest["J_Bip_C_Head"].translation.z + .06))
        self.phone = phone() if self.act == "text" else None
        self.blanket = None
        self.focus = []                                                   # [(second, where to: a function of t)]

    def rehearse(self, lines, heard, silent, dur, rng):
        """Plans when it does what: every movement has its moment, between them it holds still.
        lines = [(start, end, [when its caption pieces begin])], heard = the other one's lines; silent = nobody says anything."""
        big = self.wide and self.mood != "flat"                           # who is flat stays still in every picture
        ways, _, _, answers, _ = MANNER[self.mood]
        outer, n = 0 if self.side > 0 else 1, rng.randrange(12)
        self.gestures, self.hits, self.answers = [], [], []               # [(second, places or None = to rest)], [second], [(second, what, till when)]
        for a, b, pieces in lines:
            begin = [a + p for p in pieces]
            self.hits += begin + ([mix(a, b, .6)] if b - begin[-1] > 1.2 else [])         # the last piece is a long one
            last = -9
            for at in begin:
                way = ways[n % len(ways)]
                n += 1
                if way and at - last > .5 and self.act in ("talk", "nod", "shake_head", "look_away", "hop"):
                    places = [p and self.hand(e, p) for e, p in zip((self.side, -self.side), WAYS[way])]
                    self.gestures.append((at - .1, places if outer == 0 else places[::-1]))
                    last = at
            if last > -9:
                self.gestures.append((max(b, last + .7), None))
        if answers:
            for a, b, pieces in heard:
                until = min([x for x, *_ in lines if x > b] + [dur + 1])
                when = b + rng.uniform(.02, .16)
                room = min(until, dur)
                if room - when < .8:                                      # it speaks soon or the scene ends: it understands before the line is over
                    when = max(a, min(a + pieces[-1] if len(pieces) > 1 else mix(a, b, .6), room - .8))
                self.answers.append((when, answers[n % len(answers)], until))
                n += 1
            if silent:
                self.answers.append((mix(.35, .6, rng.random()) * dur, ("sigh", "tilt", "nod" if big else "brow")[n % 3], dur + 1))
        calm = 1.5 if self.mood == "flat" else 1
        self.shifts = [s * calm for s in itertools.accumulate([rng.uniform(.4, 1.5)] + [rng.uniform(1.9, 3.2) for _ in range(12)])]
        self.foot = rng.choice((-1, 1)) * (0 if self.act == "hold" or self.mood == "asleep" else
                                             (.045 if big else .028) if self.pose in ("stand", "counter") else .024 if big else .014)
        self.more = 1.8 if big else 1                                     # how much more the body does
        self.groove = rng.choice(("hop", "hop", "swing"))
        self.dances = [(math.floor(2 * a) / 2, math.ceil(2 * b) / 2) for a, b, _ in lines] if self.mood in ("happy", "amazed") else []
        self.blinks = sorted(self.blinks + [when for when, _ in self.focus[1:]])          # eyes close on the way to another place

    def hand(self, e, usual):
        """Hand e (1 = left) at its place from her own floor; never inside a table or blanket."""
        p = self.who.hand(e, usual)
        if self.rim is not None:
            p.z = max(p.z, self.rim - self.z)
        return p

    def _low(self, name):
        return name in LOW and self.pose in LAP and (name, self.pose) != ("clasped", "counter")

    def _rest(self, e, name, usual):
        if self._low(name):                                               # on the blanket, the edge of the box, the table
            x, y = LAP[self.pose]
            return self.hand(e, (x + LOW[name] * (.6 if self.pose == "sit" else 1), y, 0))          # a lap is narrow
        return self.hand(e, usual)

    def take(self, thing):
        """The hands go to the sides of what is held."""
        chin = self.who.body["frosting"][1][2] - (.12 if thing.alive else .06)
        lowest = -9 if self.rim is None else self.rim - self.z
        thing.size *= min(1, (chin - max(lowest, .9)) / (thing.solid.size.z * thing.size))         # not before the face
        wide, deep, tall = (s * thing.size for s in thing.solid.size)
        self.yaw, z = 0, min(self.who.body["shoulder"][2] - .20, chin - .55 * tall)
        if self.rim is not None:
            z = max(z, lowest + .45 * tall)
        y = -max(.27, .15 + deep / 2)
        self.held = [V((s * max(.04, wide / 2), y, z)) for s in (1, -1)]
        self.below = V((self.x, self.y + y, self.z + z - .45 * tall))

    def carried(self, thing, t):
        return self.below + V((0, 0, .008 * math.sin(2 * t + self.phase)))

    def head_points(self):
        """What of the head has to be in the picture."""
        top = self.z + self.who.tall
        return [V((self.x + s * .15, self.y, z)) for s in (-1, 1) for z in (self.eyes.z - .13, top)]

    def look(self, t, at):
        """How far head and eyes are turned to a place: (left, down)."""
        way = at - self.eyes
        left = math.atan2(way.x, max(.4, -way.y)) - self.yaw_now          # what passes behind it goes softly through the middle: no sudden turn
        return max(-.85, min(.85, left)), max(-.40, min(.48, math.atan2(-way.z, math.hypot(way.x, way.y))))

    def play(self, t, act, react, jolt, lines, walk=None, touch=None):
        """The pose at t. act = when the act begins; react = when it is surprised, jolt = when a shock begins; lines = [(start, end)] it says;
        walk = the y to walk round something; touch = makes the pose of two who touch from this one."""
        who, side, awake = self.who, self.side, self.mood != "asleep"
        _, nods, pushes, _, reply = MANNER[self.mood]
        calm = 1 - .8 * S(t, act, act + .35) if self.act == "think" else 1         # a finger is at the mouth: head and body keep still
        more = self.more * calm
        x, y, yaw, ph, m = self.x, self.y, self.yaw, 0, 0
        if self.act in ("walk_in", "walk_off"):
            x, y, yaw, ph, m = self._walk(t, act, walk)
        self.yaw_now = yaw
        speaks = sum(during(t, a - .05, b + .15) for a, b in lines)

        turn = nod = body = 0.0                                           # where it looks, softly from one place to the next: first the eyes,
        eyes = [0.0, 0.0]                                                 # then the head, and the body comes after
        most = 0 if self.act in ("hold", "text") or not awake else .24 if self.pose == "stand" else .10
        for i, (when, to) in enumerate(self.focus):
            if i and t > when + .06 or not i:
                l, _ = self.look(t, to(t))
                body = mix(body, max(-most, min(most, .4 * l)), S(t, when + .06, when + .6) if i else 1)
        body *= 1 - m
        self.yaw_now = yaw + body
        for i, (when, to) in enumerate(self.focus):
            k, first = (S(t, when - .08, when + .26), S(t, when - .12, when + .04)) if i else (1, 1)
            if first:
                l, d = self.look(t, to(t))
                turn, nod = mix(turn, l, k), mix(nod, d, k)
                eyes = [mix(eyes[0], l, first), mix(eyes[1], d, first)]
        if self.act == "look_away" and awake:
            k, away = S(t, act, act + .3), side * .75 - self.yaw            # who is huffy has turned the body already: the face stays in the picture
            turn, nod = mix(turn, away, k), mix(nod, .02, k)
            eyes = [mix(eyes[0], away, k), mix(eyes[1], .02, k)]
        if self.mood == "huffy" and self.act != "look_away":
            turn += side * .30
            eyes[0] += side * .30
        if not awake:
            turn = nod = 0.0
            eyes = [0.0, 0.0]
        turn, eyes[0] = turn * (1 - .6 * m), eyes[0] * (1 - .6 * m)
        head = [.68 * turn, .62 * nod + self.down]
        eyes = [max(-.34, min(.34, eyes[0] - head[0])), max(-.20, min(.20, eyes[1] - .62 * nod))]
        tilt, lean, shoulders = self.tilt * -side, [-side * self.lean, self.fore], self.shoulders
        up = bend = 0

        sway = -self.foot                                                 # the weight goes to the other foot
        for i, when in enumerate(self.shifts):
            k = S(t, when, when + .55)
            sway = mix(sway, self.foot * (-1) ** i, k)
            bend += .010 * math.sin(math.pi * k) * (self.pose == "stand")
        sway *= 1 - m
        lean[0] -= 1.3 * sway                                             # the head stays about where it was
        tilt += 1.2 * sway

        for i, when in enumerate(self.hits):                              # what it says goes through head and body
            k = hit(t, when)
            head[1] += nods * calm * k
            lean[1] += pushes * more * k
            tilt += .5 * nods * calm * k * (-1) ** i
        answer = 0
        for when, what, until in self.answers:
            k = during(t, when, min(until, when + 1.5), .2) * calm
            answer = max(answer, during(t, when, until, .15))
            if what == "nod":
                k = (hit(t, when + .07) + .7 * hit(t, when + .37)) * calm
                head[1] += .13 * k
                lean[1] += .03 * k * (more > 1)
            elif what == "tilt":
                tilt += .11 * side * k
                lean[0] += .05 * side * k * (more > 1)
            elif what == "brow":
                head[1] -= .06 * k * self.wide
            elif what == "back":
                head[1] -= .06 * k
                lean[1] -= .05 * more * k
            elif what == "sigh":                                          # the shoulders go up, and down with the head
                shoulders += .16 * more * during(t, when, when + .6, .28)
                down = S(t, when + .3, when + .8)
                head[1] += .10 * down
                lean[1] += .035 * more * down
        for a, b in self.dances:                                          # on the beat; both are 0 where it begins and ends
            if a <= t < b:
                if self.groove == "hop" and self.pose in ("stand", "counter"):
                    up = HOPS[self.mood][self.wide] * calm * beat(t) * (1 - m)
                else:                                                     # from side to side, the shoulders with it
                    lean[0] += .05 * more * math.sin(2 * math.pi * t)
                    tilt += .07 * calm * math.sin(2 * math.pi * t)
                    shoulders += .06 * beat(t)
            if self.pose in ("stand", "counter"):                         # into the knees before it, between the hops and after it
                bend += .014 * during(t, a - .18, b + .30, .17) * (1 - beat(t) * (a <= t < b)) * (1 - m)

        curl, poke, elbow = [self.curl] * 2, [0, 0], list(self.elbows)
        hands = [p.copy() for p in self.rest]
        for when, places in self.gestures:
            for i, e in enumerate((1, -1)):
                goal = places and places[i]
                k = reach(t, when) if goal else S(t, when, when + (.3 if places else .45))       # back to rest it goes softly
                if not k:
                    continue
                if goal:                                                  # once there it sinks a little
                    goal = goal.lerp(self.rest[i], .14 * S(t, when + .35, when + 1.4))
                hands[i] = hands[i].lerp(goal or self.rest[i], k) + V((e * self.around, -.05, 0)) * math.sin(math.pi * min(1, k)) * min(
                    1, (hands[i] - (goal or self.rest[i])).length / .15)
                elbow[i] = elbow[i].lerp(V((e * .35, .3, -1)) if goal else self.elbows[i], min(1, k))
                curl[i] = mix(curl[i], .12 if goal else self.curl, min(1, k))

        outer = 0 if side > 0 else 1                                      # the hand away from the other one

        def move(i, usual, k, bent=None, finger=0):
            hands[i] = hands[i].lerp(self.hand((1, -1)[i], usual), k)
            elbow[i] = elbow[i].lerp(V(((1, -1)[i] * .35, .3, -1)), k)
            curl[i], poke[i] = mix(curl[i], self.curl if bent is None else bent, k), mix(poke[i], finger, k)

        if self.mood == "scared":
            x += .003 * math.sin(55 * t)
            lean[0] += .005 * math.sin(55 * t) * (self.pose == "sit")     # there the hips stay
        if self.mood == "cuddly":                                         # two who cuddle rock together, a bar to and fro
            lean[0] += .035 * math.sin(math.pi * t)

        if awake and react is not None:                                   # a jolt
            k = during(t, react, react + .7, .12)
            head[1] -= .08 * k
            lean[1] -= .06 * k
        if self.mood == "shocked":                                        # jumps back a little
            up += .05 * math.sin(math.pi * min(1, max(0, (t - jolt) / .32)))
            y += .10 * S(t, jolt, jolt + .32)
            bend += .025 * during(t, jolt + .26, jolt + .75, .15)
        if self.act == "wave":
            k = during(t, act, act + 1.6)
            move(outer, (.27 + .06 * math.sin(13 * t), -.18, 1.49), k, .05)
            tilt += .06 * k * -side
        elif self.act == "point" and self.target:
            self._point(t, act, move)
        elif self.act == "hands_up":
            k = during(t, act, act + 1.5)
            for i in (0, 1):
                move(i, (.31, -.10, 1.47 + .03 * math.sin(11 * t + i)), k, .1)
            head[1] -= .06 * k
        elif self.act == "hop":
            up = max(up, .06 * math.sin(math.pi * min(1, max(0, (t - act) / HOP))))
            bend += .03 * during(t, act - .15, act + .06, .1) + .03 * during(t, act + HOP - .03, act + HOP + .3, .1)
            for i in (0, 1):
                move(i, (.22, -.24, 1.24), during(t, act - .1, act + .9), .7)
        elif self.act == "nod":
            head[1] += .20 * during(t, act, act + 1.1, .15) * math.sin(11.4 * (t - act)) ** 2
        elif self.act == "shake_head":
            head[0] += .30 * during(t, act, act + 1.3, .2) * math.sin(9.7 * (t - act))
        elif self.act == "think":
            k = S(t, act, act + .35)
            hands[outer] = hands[outer].lerp(self.chin(outer), k)
            curl[outer], poke[outer] = mix(self.curl, .9, k), .55 * k
            elbow[outer] = elbow[outer].lerp(V((side * .7, -.5, -1)), k)       # out in front: not through the shirt
            move(1 - outer, (.02, -.27, 1.06), k, .5)
            tilt += .07 * k * side
            head[1] += .03 * k
        elif self.act == "shrug":
            k = during(t, act, act + 1.3)
            for i in (0, 1):
                move(i, (.27, -.25, 1.24), k, .05)
            tilt += .14 * k * side
        elif self.act == "hold":
            for i in (0, 1):
                hands[i] = self.held[i] + V((0, 0, .008 * math.sin(2 * t + self.phase)))
                curl[i] = .35
        elif self.act == "text":                                          # the thumbs write while it says so
            for i, e in enumerate((1, -1)):
                hands[i] = self.hand(e, PHONE) + V((0, 0, .006 * speaks * math.sin(19 * t + 2 * i)))
                curl[i] = .5

        face = self.face
        if self.mood == "happy":                                          # beams when it doesn't speak
            face = blend(FUN, self.face, 1 - S(speaks, .1, .6))
        face = blend(face, reply, answer)
        if awake and react is not None:
            face = blend(face, WIDE_EYES if self.mood in ("flat", "huffy") else OH, during(t, react, react + 1.0, .1))
        if self.rim is None and self.act != "hold":                       # hands on the hips go up and down with them
            hands = [p + V((0, 0, up - min(bend, .045))) for p in hands]
        shut = blink(t, *(b for b in self.blinks if react is None or not 0 < b - react < 1)) if awake else 0
        how = dict(L=hands[0], R=hands[1], head=head, tilt=tilt, gaze=eyes, lean=lean, shoulders=shoulders, curl=curl, poke=poke, elbow=elbow,
                   keys=who.face(face, shut))
        if self.pose == "sit":                                            # only the body moves: the hips stay on the seat, the feet on the floor
            put, how = who.sit, dict(how, x=self.x, y=self.y, yaw=self.legs, turn=yaw + body - self.legs)
        else:
            put, how = who.put, dict(how, x=x, y=y, yaw=yaw, turn=body, sway=sway, ph=ph, m=m, z=self.z, bend=min(bend, .045), up=up)
        if self.phone:                                                    # where the hands are, its top away from the face
            turned = Matrix.Rotation(yaw + body, 3, "Z")
            self.phone.location = V((how["x"], how["y"], self.z)) + turned @ V((how.get("sway", 0), 0, 0)) + turned @ ((hands[0] + hands[1]) / 2 + V((0, -.012, .03)))
            self.phone.rotation_euler = .45, 0, yaw + body
        how = touch(t, how) if touch else how
        if self.blanket:                                                  # it goes along when two who sit move to each other: nobody sees past it
            self.blanket.location = how["x"], how["y"], 0
            self.blanket.rotation_euler.z = how["yaw"]
        put(t=t, **how)

    @property
    def legs(self):
        """How far the legs of who sits are turned: not into the couch's arm."""
        return max(-.2, min(.2, self.yaw))

    def chin(self, i):
        x, y, z = self.who.body["frosting"][1]                            # beside the mouth
        return V(((.03, -.03)[i], y - .045, z - .040 + self.down * -.1))

    def _walk(self, t, act, round_):
        """x, y, yaw, ph, m on the way in from the side, or off to it."""
        A, soft = .16, .3
        speed = 4 * A / (2 * .375)                                        # a foot lands every .375 s
        u = max(0, min(WALK, WALK - t if self.act == "walk_in" else t - act))
        m = S(u, 0, soft)
        far = speed * (u - soft / 2 if u > soft else soft * ((u / soft) ** 3 - (u / soft) ** 4 / 2))       # the way for this m
        ph = far / (4 * A)
        out = self.side * (1 if self.act == "walk_off" else -1)
        yaw = mix(self.yaw, out * 1.45, S(u, 0, .35))
        return self.x + self.side * far, mix(self.y, round_, S(far, .02, .4)), yaw, ph if self.act == "walk_off" else -ph, m

    def _point(self, t, act, move):
        shoulder = V((0, 0, self.z + self.who.body["shoulder"][2])) + V((self.x, self.y, 0))
        way = Matrix.Rotation(-self.yaw_now, 3, "Z") @ (self.target(t) - shoulder)      # the body has turned to it already
        i = 0 if way.x > 0 else 1
        e = (1, -1)[i]
        way.y = min(way.y, -.6 * abs(way.x))                              # an arm that goes back or straight aside goes through the shirt
        way = way.normalized() * .47
        inner = e != self.side                                            # in front of the other one: not too far
        x = min(abs(way.x) + .05, .27 if inner else .42)
        move(i, (max(.22, x), min(-.26, way.y), max(1.0, min(1.42, 1.29 + way.z))), during(t, act, act + 2.2, .22), .3, 1)


# ---- the scene

def _places(story, poses, room, things):
    """Puts up what people sit in and the table; gives back {who: (x, y)} and the height of the table before those who stand."""
    at = {it.at for it in things}
    beds, low = [p for p in poses if poses[p] == "bed"], {"sit", "in_box"} & set(poses.values())
    # what stands tall between them or on the table has room there: nobody's chest is behind it
    gap = max((.20 + it.wide / 2 for it in things if it.at == "between" and (beds or low or it.high > .9) or it.at == "table" and it.high > .22), default=0)
    if "behind" in at or story["event"] in DOOR_EVENTS | {"grow"} or list(poses.values()).count("in_box") == 2:
        gap = max(gap, .46 if "behind" in at or story["event"] == "grow" else .42)
    cuddle = len(poses) == 2 and not low and all(story[p]["mood"] == "cuddly" for p in poses)             # shoulder to shoulder
    touch = (story.get("touch") or {}).get("do")
    apart = .26 if touch == "lean" and low else min(.46, max(gap, .21 if cuddle else .25 if beds or "beside" in at and not low else .38 if "in_box" in low else .32 if low else .28))
    sitting = [p for p in poses if poses[p] == "sit"]
    if sitting and len(poses) > len(sitting):                             # the other one is next to the couch
        apart = max(apart, .46 if "in_box" in low else .42)
    places = {p: (SIDE[p] * apart, .15 if set(poses.values()) == {"stand", "sit"} else 0) for p in poses}
    table = "counter" in poses.values() or "table" in at and not low and not beds
    room.table(table)
    middle = None
    if beds:                                                              # two in one bed, or the bed on one's side
        middle = 0 if len(beds) == 2 or len(poses) == 1 else SIDE[beds[0]] * .45
    room.bed(middle)
    room.couch(not sitting)
    for p, pose in poses.items():
        if pose == "bed":                                                 # alone in the middle, or on one side when something needs the other
            places[p] = (places[p][0] if len(beds) == 2 or gap and room.stage.b is None else middle, skit_rooms.BED_Y)
        elif beds:
            places[p] = (SIDE[p] * .56, 0)
        elif table and pose in ("stand", "counter"):
            places[p] = (places[p][0], .08)
        elif pose in ("sit", "in_box"):
            places[p] = (places[p][0], 0)
    room.seats = None
    if sitting:                                                           # their couch: its middle and how far it reaches to each side
        x = places[sitting[0]][0]
        middle, off = (0, abs(x)) if len(poses) == len(sitting) else (x + SIDE[sitting[0]] * .32, .32)     # who sits is `off` from its middle
        room.seats = middle, off + .48
        skit_rooms.couch(middle, COUCH_Y, *room.couch_colours, w=2 * off + .80)
    return places, skit_rooms.TABLE_TOP + .035 if table else None


def _lifted(room):
    """How high something big stands behind the couch: its face is to be seen, and nobody sees the floor there. Not when only half of it is behind."""
    return .45 if room.seats[0] == 0 else 0


def _spot(thing, room, poses, places, table, things):
    """Where a thing stands, so that it is in nobody and before no face."""
    if thing.at == "in":
        return _spot(things[0], room, poses, places, table, things) + V((0, 0, thing.rise))
    x, y, z = room.spots[thing.at]
    wide, deep = (s * thing.size for s in thing.solid.size[:2])
    low, bed, solo = {"sit", "in_box"} & set(poses.values()), "bed" in poses.values(), room.stage.b is None
    front = -(.72 if table else max(IN_FRONT[pose] for pose in low) if low else .18) - deep / 2           # as near as things come to those who stand or sit
    if thing.at == "beside" and not poses:                                # a picture of things alone: close together
        x = sum(it.wide for it in things if it is not thing) / 2 + wide / 2 + .12
    elif thing.at == "beside":
        last = max(places, key=lambda p: places[p][0])                    # who is next to it
        edge = places[last][0] + (.75 if bed and len(places) > 1 else .36 if low and not (room.seats and poses[last] == "stand") else .24)
        if bed and solo:                                                  # next to the bed, whose middle is at 0
            edge = .75
        x = edge + wide / 2
        if (room.seats or wide > .5 and not low) and thing.high < .95 and not bed:        # before their legs, all of it to be seen
            x, y = x - .24 - .15 * wide, front
        elif room.seats and x < sum(room.seats) + wide / 2:               # there the couch is
            x, y = x - .12, front
        elif wide > .5:                                                   # next to them, only its rim behind an arm
            x, y = x - .2 * wide, .06 + deep / 2
    elif thing.at == "between" and not bed or thing.at == "floor":
        y = min(y, front)
    elif thing.at == "between" and wide > .3:                             # in bed: it sits up like they do
        y, z = skit_rooms.BED_Y + .02, skit_rooms.BED_TOP - .10
    elif thing.at == "table" and bed:                                     # near them: seen from the side it would slide before a chest
        y = .34
    elif thing.at == "table" and low:
        x, y, z = 0, _low_table_y(poses), LOW_TABLE
    elif thing.at == "behind" and room.seats and thing.high < 1:          # behind the couch nobody would see it: on its back
        middle, out = room.seats
        x, y, z = max(middle - out + wide / 4, min(middle + out - wide / 4, 0)), max(COUCH_Y + .26, .22 + deep / 2), COUCH_BACK      # not in a head
    elif thing.at == "behind" and room.seats:
        y, z = max(y, COUCH_Y + .40 + deep / 2), _lifted(room)
    elif thing.at == "behind":
        y = max(y, .3 + deep / 2)
        if room.name in ("garden", "street", "space") and not solo:       # there is room outside: far enough to see what it is (one alone would cover more of it)
            y += 1.3 * max(0, wide - 1.2)
        if solo and bed:
            y = max(y, skit_rooms.BED_Y + .3 + deep / 2)
    if thing.at == "behind" and solo and poses:                           # on the side where nobody is; a very wide one less, to be all in the picture
        x += min(.42, 1.1 - wide / 2)
    return V((x, y, z))


def _grows(thing, room, poses, places, table, things):
    """Where it stands when it has grown: still before their legs, or in the middle behind them, not behind one of them."""
    k = growth(thing.size)
    on_floor = thing.at in ("beside", "between", "floor") and "bed" not in poses.values()
    if on_floor and k * thing.high < .95:
        size, thing.size = thing.size, k * thing.size
        thing.wide, thing.high = k * thing.wide, k * thing.high
        thing.grown = _spot(thing, room, poses, places, table, things)
        thing.size, thing.wide, thing.high = size, thing.wide / k, thing.high / k
    elif room.stage.b is None:                                            # to where something that big stands in a solo; the couch is in its way
        at, size = thing.at, thing.size
        thing.at, thing.size = "behind", k * size
        thing.grown = _spot(thing, room, poses, places, table, things)
        thing.at, thing.size = "behind" if room.seats else at, size
    elif room.seats and (on_floor or thing.at == "behind"):               # there from the start: the couch is in its way
        thing.at = "behind"
        if thing.high < 1:
            size, thing.size = thing.size, k * thing.size
            thing.grown = _spot(thing, room, poses, places, table, things)
            thing.size = size
        else:
            thing.middle = V((0, COUCH_Y, _lifted(room)))
    elif on_floor:
        thing.at = "between"                                              # and straight back from there
    else:
        thing.middle = V((-2 / 3 * _spot(thing, room, poses, places, table, things).x, 0, 0))


def _low_table_y(poses):
    """Its middle: before the feet of those who sit."""
    return -.20 - max(IN_FRONT[pose] for pose in poses.values() if pose in IN_FRONT)


def _low_table(y0, wide):
    box(wide, .38, .05, (0, y0, LOW_TABLE - .05), mat("#a8693f"))
    for x in (.05 - wide / 2, wide / 2 - .05):
        for y in (y0 - .13, y0 + .13):
            box(.05, .05, LOW_TABLE - .05, (x, y, 0), mat("#8a5232"))


def _cameras(stage, view, number, actors, things, set_things, event, start, end, dur):
    """The camera at the beginning and, when a thing changes its size alone in the picture, the one at the end of that."""
    turn = ANGLES[(number + stage.seed) % len(ANGLES)]
    kind = view.split("_")[0]
    changes = event in THING_EVENTS

    def boxes(t):
        set_things(t)
        out = []
        for it in things:
            if it.at != "window" or not actors:
                box_ = corners(it)
                foot = -.92 if actors and it.high > .3 else UNDER_THINGS       # the feet of a tall one may be under the captions, its eyes not
                out += [(p, foot) for p in box_] + [(p.lerp(q, .5), UNDER_THINGS) for p, q in zip(box_[::2], box_[1::2]) if foot < UNDER_THINGS]
        return out

    def both():
        before = boxes(max(0, start - .02) if changes else 0)
        return before, boxes(min(dur, end + .4)) if changes else before
    before, after = both()
    if not actors:
        flat = any(it.solid.size.z < .35 * it.solid.size.x for it in things)
        far_ = things and things[0].at in ("window", "behind")
        kw = {"turn": turn, "down": .5 if flat else .07 if far_ else .2, "near": 3.2 if things and things[0].at == "window" else .7,
              "wide": .80, "high": .80, "low": .12}
        points = before or after or [(V((0, 0, .5)), -.5)]
        if event == "multiply" or things and things[0].many:              # a crowd may go on outside the picture
            return Shot(points, **kw), Shot(after or points, **{**kw, "wide": 1.15, "low": -.12})
        if event in ("grow", "shrink", "swallow"):                        # at the end, who swallowed is alone in the picture
            return Shot(points, **kw), Shot(after or points, **kw)
        return Shot(before + after or points, **kw), None

    near = FAR[kind][(number + stage.seed) % len(FAR[kind])]
    whole = any(a.act in ("walk_in", "walk_off") for a in actors.values()) or any(
        it.at not in ("hands", "window") and it.root.location.z < .3 for it in things)
    people, chat = [], len(actors) == 1 and any(a.act == "text" for a in actors.values())
    for a in actors.values():
        people += [(p, OVER_CHAT if chat else UNDER_FACES + (.2 if kind == "close" else 0)) for p in a.head_points()]
        if chat:
            people.append((V((a.x, a.y, a.z)) + a.hand(1, PHONE), OVER_CHAT))
        if a.act in ("wave", "hands_up", "point", "shrug"):
            out = [a.side] if a.act == "wave" else [-1, 1]
            people += [(V((a.x + s * .34, a.y - .1, a.z + (1.52 if a.act != "shrug" else 1.1))), -.9) for s in out]
        if kind != "close":
            people += [(V((a.x + s * (.2 if stage.b else .27), a.y, a.z + (.80 if a.z else .72))), -.97) for s in (-1, 1)]      # (alone, both arms are at an edge)
        if kind != "close" and (whole and a.pose != "bed" or a.pose == "sit"):          # down to the feet or the box's lower edge
            people.append((V((a.x, a.y - .1 - (.3 if a.z else 0), 0)), -.97))
        if kind != "close" and a.pose == "sit":
            people += [(V((a.x + s * .19, a.y - .4, .5)), -.97) for s in (-1, 1)]
    down = .21 if any(a.pose == "bed" for a in actors.values()) else .06 if kind == "close" else .13
    aside = any(it.at == "beside" for it in things)                       # the camera is far away: not all of the floor below
    top = .36 if all(a.pose == "bed" for a in actors.values()) else (.28 if aside else .5) if all(a.z for a in actors.values()) else .55 if kind == "close" else .66
    large = [it for it in things if it.at not in ("hands", "window")] if stage.b is None and event != "multiply" and not any(it.many for it in things) else ()
    for tries in range(14):
        points = people if kind == "close" else people + before + after
        shot = Shot(points, turn, down, near, top=top)
        if not shot.fits and kind != "close" and large and tries < 8:     # alone beside it she has to be seen with all of it: it gets smaller
            max(large, key=lambda it: it.size).size *= .93
            before, after = both()
            continue
        if not shot.fits and kind != "close":                             # rather a part of the things than tiny people
            shot = Shot(people + before, turn, down, near, top=top)
            if not shot.fits:
                shot = Shot(people, turn, down, max(near, 3.6), top=top)
        if (shot.middle - shot.way * shot.far * .95).z < 1.05:            # never near the floor, never from below
            down += .04
            continue
        hiding = [it for it in things if it.at != "hands" and _hides(shot, it, actors.values())]
        if not hiding:
            break
        for it in hiding:
            for one in (it, *it.copies):
                one.size *= .9
        before, after = both()
    return shot, None


def _touch_cameras(stage, number, actors, touch):
    """From both as they come to both as they touch, near. Who goes back again needs the room all the time."""
    turn = ANGLES[(number + stage.seed) % len(ANGLES)]
    start = [(p, UNDER_FACES) for a in actors.values() for p in a.head_points()]
    there = [(p, UNDER_FACES) for p in touch.ends] + [(p, -.9) for p in touch.low]
    if touch.back:
        return Shot(start + there, turn, .06, FAR["close"][0], top=.55), None
    return Shot(start, turn, .06, FAR["both"][0], top=.55), Shot(there, turn, .06, FAR["close"][0], top=.45)


def _hides(shot, thing, actors):
    """It stands before somebody's face."""
    box_ = [shot.sees(p) for p in corners(thing)]
    for a in actors:
        face = [shot.sees(p) for p in a.head_points()]
        if box_ and min(p[2] for p in box_) < min(p[2] for p in face) - .05 and all(
                min(p[i] for p in box_) < max(p[i] for p in face) and max(p[i] for p in box_) > min(p[i] for p in face) for i in (0, 1)):
            return True
    return False


def _focus(stage, story, actors, things, places, poses, lines, start, end, dur):
    """Who looks where, and when: at who speaks, at the thing when it does something, into the camera with the own lines."""
    event = story["event"]
    lens = lambda t: stage.camera.location
    thing = (lambda t: things[0].root.location + V((0, 0, .6 * things[0].size * things[0].tall))) if things else None
    if event == "fly_off":                                                # hidden it stands at its spot again: they look where it went
        gone = things[0].spot + V((.4 * things[0]._side(), .5, 3 + .6 * things[0].size * things[0].tall))
        thing = lambda t, flying=thing: flying(t) if t < end else gone
    up = lambda t: V((0, -.7, 2.6))
    happens = {"open": lambda t: V((0, 1, 1.3)), "close": lambda t: V((0, 1, 1.3))}.get(event) or (thing if event in THING_EVENTS else up)
    for p, a in actors.items():
        other = next((q for q in places if q != p), None)
        if other:
            height = actors[other].eyes.z if other in actors else a.eyes.z if poses[other] == poses[p] else 1.45 if poses[other] in ("stand", "counter") else 1.0
            place = V((*places[other], height))
            friend = lambda t, place=place: place
        else:
            friend = lens
        if story.get("touch"):                                            # they only have eyes for each other
            a.focus = [(0, friend)]
            continue
        if a.act == "text":                                               # on the phone, and once up: at the other one, or into the camera
            up_ = min(lines[-1][2] + .1, dur - .5) if lines else .55 * dur
            screen = lambda t, at=V((a.x, a.y + PHONE[1], a.z + a.hand(1, PHONE).z)): at
            a.focus = [(0, screen), (up_, friend), *([] if other else [(up_ + .9, screen)])]
            continue
        a.target = thing or (lambda t, a=a: V((a.x + 2 * a.side, -1.5, 1.4)))
        there = thing and event not in ("appear", "drop", "roll_in", "pop_up")
        a.focus = [(0, thing if there else friend if lines or event != "none" else lens)]
        for i, (who, begin, _) in enumerate(lines):
            if who != p:
                a.focus.append((begin + .1, friend))
            elif a.act == "point":
                a.focus += [(begin, a.target), (begin + 1.3, lens)]
            else:
                a.focus.append((begin - .1, friend if (i + number_of(p)) % 3 == 2 else lens))
        if event == "hearts":
            a.focus.append((start, friend))
        elif event != "none":
            a.focus.append((start - .05, happens))
            if not lines:
                a.focus.append((end + .9, friend))
        elif not lines:                                                   # a silent scene: the thing, each other, the camera
            a.focus.append((1.1 + .3 * number_of(p), friend))
        if lines and story.get("last"):
            a.focus.append((lines[-1][2] + .25, lens))
        elif not lines and event == "none":                               # ... and at last into the camera
            a.focus.append((dur - .8 + .2 * number_of(p), lens))
        a.focus.sort(key=lambda f: f[0])


def number_of(p):
    return "ab".index(p)


def scene(stage, shot):
    story, at = shot["scene"], dict(zip(shot["keys"], stage.at))
    number, event, dur = int(shot["id"][1:]), story["event"], shot["dur"]
    rng = random.Random(f"{stage.seed} {shot['id']}")
    when = moments(shot, at)
    start, end = when["event"], when["event_end"]
    act = .4 if when["act"] is None else when["act"]
    if story["place"] not in stage.rooms:
        stage.rooms[story["place"]] = skit_rooms.build(stage, story["place"], stage.seed)
    room = stage.rooms[story["place"]]
    for r in stage.rooms.values():
        r.show(r is room)
    room.house(not shot["bare"])
    poses = {p: story[p]["pose"] for p in "ab" if story[p]}
    holder = next((p for p in seen(story) if story[p]["act"] == "hold"), None)
    things = []
    for i, x in enumerate(story["things"]):
        thing = Thing(stage.things[x["name"]], SIZES[x["size"]], x["alive"], x["text"], stage.seed + i, event == "grow" and not i)
        thing.at = x["at"] if x["at"] != "hands" or holder else "between"      # who holds it isn't in the picture
        most = {"beside": .55 if "sit" in poses.values() else .75, "between": .40 if "bed" in poses.values() else 9}.get(thing.at, 9) if poses else 9
        if thing.at == "beside" and most < .7 * thing.size * thing.solid.size.x and "bed" not in poses.values():
            thing.at, most = "behind", 9                                  # as big as it is said to be
        thing.size = min(thing.size, most / thing.solid.size.x)           # not wider than its third of the picture
        if event == "grow" and not i and poses and stage.b is None:       # grown it still has to fit beside one alone
            thing.size = min(thing.size, .85)
        if thing.at == "in":                                              # a bit narrower than what it looks out of
            thing.size = .8 * things[0].wide / thing.solid.size.x
        thing.wide, thing.high = (s * thing.size for s in (thing.solid.size.x, thing.solid.size.z))
        if thing.at == "in":
            deep = .6 if thing.wide > 1.3 * thing.high else .4            # what lies (a fish) swims in it, what stands looks out of it
            thing.rise = things[0].high - deep * thing.high
            things[0].high += (1 - deep) * thing.high
        things.append(thing)
    if event == "swallow" and things[0].at != "beside":                  # next to who swallows it, not before it
        things[1].at = "beside"
    elif event == "swallow" and things[1].at == "behind":                 # who swallows something big is in the middle
        things[0].at, things[1].at = "behind", "beside"
    crowd = things and (event == "multiply" or shot["many"])
    if crowd:                                                             # on the blanket, not behind the bed; else on the floor
        off_floor = ("table", "behind", "window") if "sit" in poses.values() else ("table",)
        things[0].at = "table" if "bed" in poses.values() else "beside" if things[0].at in off_floor else things[0].at
    places, top = _places(story, poses, room, things)
    if crowd:
        things[0].many = shot["many"]
        if "bed" in poses.values():
            x, _, z = room.spots["table"]
            things[0].size = min(things[0].size, .3)
            things[0].rows = [V((x + .3 * i, y, z)) for y in (.05, -.22, -.49, -.76) for i in (-1, 1, 0, -2, 2)]
        elif room.seats:                                                  # behind the couch nobody would see them: before the feet
            things[0].size = min(things[0].size, .3)
            rows = [V((.32 * i, y, 0)) for y in (-.82, -1.14, -1.46, -1.78) for i in (-1, 1, -2, 2, 0)]
            own = None if things[0].at == "hands" else _spot(things[0], room, poses, places, top, things)
            things[0].rows = [p for p in rows if own is None or (p - own).length > .3]      # none in the one they come from
    pair = len(seen(story)) == 2
    actors = {p: Actor(getattr(stage, p), SIDE[p], story[p], places[p], top, rng, shot["rest"][p], pair, not story["view"].startswith("close")) for p in seen(story)}
    if top is None and {"sit", "in_box"} & set(poses.values()) and any(it.at == "table" for it in things):
        _low_table(_low_table_y(poses), .48 if room.seats else .62)      # feet are to be seen beside it
    if event == "grow" and actors:
        _grows(things[0], room, poses, places, top, things)
    holder = actors.get(holder)
    if holder:
        holder.take(next(it for it in things if it.at == "hands"))
    for p, a in actors.items():
        n = stage.seed + 3 * number_of(p)
        if a.pose == "sit":
            a.blanket = blanket(a.who, a.x, a.y, a.legs, BLANKETS[n % len(BLANKETS)])
        elif a.pose == "in_box":
            carton(a.x, a.y, CARTONS[n % len(CARTONS)])
    falls = shot["wet"] or (event if event in ("confetti", "hearts") else None)
    touch = Touch(story["touch"]["do"], story["touch"]["by"], actors) if story.get("touch") else None
    shower = Shower(falls, stage.seed, touch and touch.top) if falls else None          # (over their heads: none before a face)
    lines = [(line["who"], a, b) for line, (a, b) in zip(story["lines"], shot["v"])]

    def set_things(t):
        who = next((p for p, a, _ in reversed(lines) if t >= a - .1), None)
        for thing in things:
            spot = holder.carried(thing, t) if thing.at == "hands" else _spot(thing, room, poses, places, top, things)
            look = max(-1, min(1, 2.2 * (places[who][0] - spot.x))) if who in actors else None        # alive, it looks at who speaks
            thing.place(spot, t + 1.1 * number, look=look)                # not a hop at the same second in every scene
        if event in THING_EVENTS:
            for thing in things[:1] + [x for x in things[1:] if x.at == "in"]:             # what looks out of it goes along
                thing.event(event, t, start, end, *(things[1:2] if event == "swallow" else ()))

    camera, camera_after = _touch_cameras(stage, number, actors, touch) if touch else _cameras(stage, story["view"], number, actors, things, set_things, event, start, end, dur)
    _focus(stage, story, actors, things, places, poses, lines, start, end, dur)
    for p, a in actors.items():
        said = [(who, x, y, at.get(key, [0])) for (who, x, y), key in zip(lines, shot["keys"])]
        a.rehearse([line[1:] for line in said if line[0] == p], [line[1:] for line in said if line[0] != p], not lines, dur,
                   random.Random(f"{stage.seed} {shot['id']} {p}"))
    round_ = max((it.solid.size.y * it.size for it in things if it.at == "beside"), default=0)
    jolt = .1 if event in TO_THE_END or not end else end + .1
    open_, beyond = bool(shot.get("door")), story["beyond"] or shot.get("door")
    room.beyond(beyond)

    def step(t, dur, v):
        wet = int(falls in WEATHER)
        dark = event == "lights_off" and t >= start or event == "lights_on" and t < start
        light = "dark" if dark else story["light"]
        stage.light(light, FACE_LIGHT[light], wet)
        if event in DOOR_EVENTS:
            k = S(t, start, end)
            room.door(k if event == "open" else 1 - k)
        else:
            room.door(1 if open_ else 0)
        set_things(t)
        if shower:
            shower.at(t, start or 0, end or dur)
        k = t / dur
        camera.look(1 + (.05 if actors else .16) * (1 - k if number % 3 else k), (-1) ** number * .05 * (k - .5),
                    camera_after, S(t, TOUCH, TOUCHING) if touch else S(t, start or 0, end or 0))
        for p in "ab" if stage.b else "a":
            getattr(stage, p).show(p in actors)
        for p, a in actors.items():
            a.play(t, act, start if event in SURPRISES else None, jolt, [(x, y) for who, x, y in lines if who == p], a.y + (.30 + round_ if round_ else 0),
                   touch and functools.partial(touch.pose, p))
        for a in actors.values():
            a.who.thicken()
    return step
