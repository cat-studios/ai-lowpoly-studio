"""Skits, inside Blender: two who touch (skit_story.TOUCHES): the poses, found once a scene, and the way there.

    touch = Touch(what, by, {"a": Actor, "b": Actor})
    touch.pose(p, t, how)     what `Person.put` or `sit` gets of p: from the pose of `Actor.play` (how) to the own one
    touch.ends, touch.top     what the camera has to see when they are there; where the higher head ends

Characters are of any size, so nothing here is a fixed place: mouths, cheeks, heads and backs are found on the meshes, and the two are moved
until these points meet. a stands left and b right: `inner` is the hand next to the other one when both look at the camera, `outer` the one
that is nearer to the camera when they face each other. Hands only go to back, shoulder, head, nose or hand.
"""
import math

import bpy
from mathutils import Matrix
from mathutils.bvhtree import BVHTree

from skit_kit import S, V
from skit_people import JOY, OH, SEAT, SOFT
from skit_story import TOUCH, TOUCHING

HEAD, CHEST = "J_Bip_C_Head", "J_Bip_C_Chest"
BACK_AGAIN = {"boop": .35, "high_five": .2}                               # short ones: so many seconds, then they go back
KISSING = {"Fcl_EYE_Close": 1, "Fcl_BRW_Joy": .6, "Fcl_MTH_Small": .8}
BLISS = {"Fcl_EYE_Joy": 1, "Fcl_BRW_Joy": 1, "Fcl_MTH_Fun": 1}
PALM = .012                                                               # half a hand's thickness


def mixed(one, two, k):
    """Between two poses: numbers, places, pairs, faces."""
    if k <= 0 or one is two:
        return one
    if isinstance(two, dict):
        return {n: mixed(one.get(n, 0), two.get(n, 0), k) for n in {**one, **two}}
    if isinstance(two, (int, float)):
        return one + (two - one) * k
    return V(one).lerp(V(two), k) if len(two) == 3 else [mixed(a, b, k) for a, b in zip(one, two)]


def points(who):
    """{name: (bone, place)} in the rest pose; found on the meshes as they were made, not as they are posed now."""
    def tree(*objects):
        corners, faces = [], []
        for o in objects:
            faces += [[len(corners) + i for i in f.vertices] for f in o.data.polygons]
            corners += [v.co for v in o.data.vertices]
        return BVHTree.FromPolygons(corners, faces)

    def hit(on, start, way, otherwise):
        return on.ray_cast(V(start), V(way))[0] or V(otherwise)
    face, body = tree(who.face_mesh), tree(who.body_mesh)
    head = tree(*(o for o in who.objects if o.type == "MESH"))
    bone, eye, neck = who.rest[HEAD].translation, who.rest["J_Adj_L_FaceEye"].translation, V(who.body["shoulder"])
    lips = who.body["frosting"][1][2] - .008                              # that spot is a little above the mouth's middle
    mouth = hit(face, (0, -1, lips), (0, 1, 0), (0, -.08, lips))
    nose = min((hit(face, (0, -1, lips + (eye.z - lips) * i / 10), (0, 1, 0), mouth) for i in range(2, 9)), key=lambda p: p.y)
    middle = V((0, bone.y - .01, eye.z + .03))
    wide = [abs(hit(head, (s, middle.y + y, middle.z), (-s, 0, 0), (.1, 0, 0)).x) for s in (-1, 1) for y in (-.02, 0, .02)]
    crown = hit(head, (0, middle.y - .03, 3), (0, 0, -1), middle + V((0, 0, .12)))
    out = {"mouth": (HEAD, mouth), "nose": (HEAD, nose), "head": (HEAD, middle), "crown": (HEAD, crown)}
    for s, e in ((1, "L"), (-1, "R")):
        way, z = V((s * math.sin(1.25), -math.cos(1.25), 0)), mixed(lips, eye.z, .35)
        centre = V((0, bone.y - .01, z))
        out["cheek" + e] = HEAD, hit(face, centre + way, -way, centre + way * .07)
        x = s * (neck.x + .06)
        out["arm" + e] = f"J_Bip_{e}_UpperArm", hit(body, (x, neck.y, neck.z + .1), (0, 0, -1), (x, neck.y, neck.z + .04))       # (ears may be higher up)
        out["arm" + e + " way"] = out["arm" + e][0], V((0, 0, 1))         # away from the arm
        for name, x, down in (("high", .08, .10), ("low", .09, .24)):     # a hand's middle on the back, and which way the back goes there
            z = neck.z - down
            a, b = (hit(body, (s * (x + d), 1, z), (0, -1, 0), (s * (x + d), .09, z)) for d in (-.03, .03))
            out[name + e] = CHEST, (a + b) / 2
            out[name + e + " way"] = CHEST, (a - b).normalized()          # to the spine
    who.head_wide = max(.08, min(.13, sum(wide) / len(wide)))
    who.chest_deep = max(.09, min(.16, -hit(body, (.05, -1, neck.z - .12), (0, 1, 0), (0, -.1, 0)).y))
    return out


class One:
    """One of the two, and the pose that is being found for it."""

    def __init__(self, actor):
        self.actor, self.who, self.s = actor, actor.who, actor.side
        if not hasattr(self.who, "points"):
            self.who.points = points(self.who)
        self.inner, self.outer = (0, 1) if self.s < 0 else (1, 0)
        self.sits, self.lift, self.hands = actor.pose == "sit", 0, {}     # {hand: where its fingers and its palm point, and over which place it goes there}
        self.how = {"x": actor.x, "y": actor.y, "yaw": 0, "turn": 0, "head": [0, 0], "tilt": 0, "gaze": [0, 0], "lean": [0, 0], "shoulders": 0, "hang": 1,
                    "curl": [.25, .25], "poke": [0, 0], "elbow": [V((.35, .3, -1)), V((-.35, .3, -1))]}
        self.how |= {k: actor._rest(e, "hang", (.21, -.03, .84)) for k, e in (("L", 1), ("R", -1))}           # who sits: on the lap
        self.how |= {"yaw": actor.legs} if self.sits else {"sway": 0, "bend": 0, "up": 0}

    def put(self):
        if not self.sits:                                                 # lift: how much higher it has to be, on the toes; below 0: into the knees
            self.how.update(up=max(0, min(.05, self.lift)), bend=max(0, min(.2, -self.lift)))
        (self.who.sit if self.sits else self.who.put)(t=0, breathe=0, **self.wrists(self.how, 1))

    def wrists(self, how, k):
        """The hands' ways turn with the body: they are kept as the body sees them."""
        turned = Matrix.Rotation(how["yaw"] + how["turn"], 3, "Z")
        return {**how, "wrist": [(k, *(turned @ V(way) for way in self.hands[i][:2])) if i in self.hands else None for i in (0, 1)]}

    def at(self, name):
        """Where a point of it is now (after an update of the scene)."""
        bone, p = self.who.points[name]
        moved = self.who.arm.matrix_world @ self.who.arm.pose.bones[bone].matrix @ self.who.rest[bone].inverted()
        return moved.to_3x3() @ p if name.endswith("way") else moved @ p

    def local(self, way):
        return Matrix.Rotation(-self.how["yaw"] - self.how["turn"], 3, "Z") @ V(way)

    def touch(self, i, place, fingers, palm, curl=.12, elbow=None, over=None):
        """Hand i lies with its palm at a place in the world. over: that far from it, it passes on its way, so that it goes through nobody."""
        fingers, palm = V(fingers).normalized(), V(palm).normalized()
        palm = (palm - fingers * palm.dot(fingers)).normalized()
        tip = V(place) - palm * PALM + fingers * .45 * self.who.body["hand"]
        self.how["LR"[i]] = self.local(tip - V((self.how["x"], self.how["y"], self.who.sunk(SEAT) if self.sits else 0)))       # (see Person.sit)
        self.hands[i] = self.local(fingers), self.local(palm), over and self.how["LR"[i]] + self.local(over)
        self.how["curl"][i] = curl
        if elbow:
            self.how["elbow"][i] = V(elbow)

    def far(self, i, place):
        """How much too far away a place is for the wrist, 0 = it gets there."""
        shoulder = self.who.arm.matrix_world @ self.who.arm.pose.bones[f"J_Bip_{'LR'[i]}_UpperArm"].head
        return max(0, (V(place) - shoulder).length - .97 * (self.who.body["upper_arm"] + self.who.body["forearm"]))


class Touch:
    LOW = {"hold_hands": .58, "kiss": .72, "cheek_kiss": .72}             # how much of them is to be seen: down to this part of their shoulders' height

    def __init__(self, do, by, actors):
        self.do = do
        self.two = {p: One(actors[p]) for p in "ab"}
        self.by, self.other = self.two[by], self.two["ba"["ab".index(by)]]
        a, b = self.two["a"], self.two["b"]
        self.tall, self.small = (a, b) if a.who.rest[HEAD].translation.z >= b.who.rest[HEAD].translation.z else (b, a)
        self.higher = self.tall.who.rest[HEAD].translation.z - self.small.who.rest[HEAD].translation.z
        self.faces = {}                                                   # {One: (its face, the first moment's)}
        getattr(self, "_" + do)(a, b)
        self.put()
        self.ends = [self.head(one, x, z) for one in (a, b) for x in (-.13, .13) for z in (one.who.rest[HEAD].translation.z - .07, one.who.tall)]
        self.top, self.back = max(p.z for p in self.ends), do in BACK_AGAIN
        self.low = [V((one.how["x"], one.how["y"], self.LOW.get(do, .75) * one.who.body["shoulder"][2])) for one in (a, b)]

    def head(self, one, x, z):
        return one.who.arm.matrix_world @ one.who.arm.pose.bones[HEAD].matrix @ one.who.rest[HEAD].inverted() @ V((x, 0, z))

    def put(self):
        for one in self.two.values():
            one.put()
        bpy.context.view_layer.update()

    def meet(self, one, there, two, here, height=True, least=0):
        """Moves both until two points are one; `least` = so far apart they stay at least."""
        for _ in range(14):
            self.put()
            way = here(two) - there(one)
            for who, k in ((one, .5), (two, -.5)):
                who.how["x"] += k * way.x
                who.how["y"] += k * way.y
            narrow = least - abs(two.how["x"] - one.how["x"])
            if narrow > 0:
                for who in (one, two):
                    who.how["x"] += who.s * narrow / 2
            if height:                                                    # the lower one goes on the toes a little, the other one into the knees
                total = two.lift - one.lift - way.z
                low, high = (one, two) if total < 0 else (two, one)
                low.lift = min(.05, .35 * abs(total))
                high.lift = low.lift - abs(total)
        self.put()

    # ---- the touches

    def _face(self, turn, lean=0):
        for one in self.two.values():
            one.how["yaw"], one.how["lean"] = -one.s * turn, [0, lean]

    def _nod(self, k):
        """The taller one looks down to the other one, who looks up."""
        self.tall.how["head"][1] += min(.3, k * self.higher)
        self.small.how["head"][1] -= min(.3, k * self.higher)

    def _kiss(self, a, b):
        self._face(1.05, .16)
        self._nod(1)
        for one in (a, b):
            one.how["tilt"] = .2
            self.faces[one] = KISSING, SOFT
        self.meet(a, lambda one: one.at("mouth"), b, lambda one: one.at("mouth"))
        self._hands_between(a, b)

    def _hands_between(self, a, b):
        """The hands before them hold each other."""
        z = min(one.who.body["shoulder"][2] for one in (a, b)) - .22
        place = V(((a.how["x"] + b.how["x"]) / 2, (a.how["y"] + b.how["y"]) / 2 - .25, z))
        for one in (a, b):
            one.touch(one.outer, place, (0, -.25, 1), (-one.s, 0, 0), .5)

    def _cheek_kiss(self, a, b):
        by, other = self.by, self.other
        by.how.update(yaw=-by.s * .95, lean=[0, .28], tilt=0)
        other.how.update(yaw=by.s * .1, head=[-by.s * .35, 0], tilt=0)
        self._nod(1.2)
        self.faces[by], self.faces[other] = (KISSING, SOFT), (BLISS, OH)
        self.meet(by, lambda one: one.at("mouth"), other, lambda one: one.at("cheek" + "LR"[other.inner]))
        for k, e in (("L", 1), ("R", -1)):                                # hands together before her: an arm at her side would be in the other one
            other.how[k] = other.who.hand(e, (.05, -.25, 1.02))

    def _hug(self, a, b):
        self._face(1.3, .04)
        for one in (a, b):
            one.how.update(head=[one.s * .95, 0], tilt=-one.s * .18)
            self.faces[one] = BLISS, SOFT
        self._nod(.6)
        self._heads(least=.8 * (a.who.chest_deep + b.who.chest_deep))
        # the smaller one's hands on the back, the taller one's higher: the far one on the back, the near one round the other's arm
        for one, two, where, elbow in ((self.small, self.tall, "low", (.8, -.4, -.7)), (self.tall, self.small, "high", (.7, -.5, -.6))):
            for i in (0, 1):
                e = "LR"[1 - i]                                           # face to face: my left hand comes round your right side
                way = two.at(where + e + " way")
                palm = way.cross(V((0, 0, 1))) * (1 if e == "R" else -1)
                place, way = two.at(where + e), way + V((0, 0, .25))
                if one is self.tall and i == one.outer:
                    place, palm, way = two.at("arm" + e), -two.at("arm" + e + " way"), V((-one.s, 0, -.15))
                one.touch(i, place, way, palm, .3, ((1, -1)[i] * elbow[0], *elbow[1:]))
                one.hands[i] = *one.hands[i][:2], V(((1, -1)[i] * .30, -.30 if i == one.outer else -.20, one.how["LR"[i]].z))       # open arms, then round the other one
            self.put()

    def _heads(self, least=0):
        """The heads lean on each other: two balls that touch."""
        def side(one, other):
            c, d = one.at("head"), other.at("head")
            return c + (d - c).normalized() * one.who.head_wide
        a, b = self.two["a"], self.two["b"]
        self.tall.lift = min(0, .08 - self.higher)                        # a much taller one goes into the knees, else a head finds only a shoulder
        self.meet(a, lambda one: side(one, b), b, lambda one: side(one, a), height=False, least=least)

    def _pat(self, a, b):
        by, other = self.by, self.other
        self._face(.3)
        other.how.update(head=[0, .12], tilt=-other.s * .06)
        self.faces[by], self.faces[other] = (SOFT, SOFT), (BLISS, OH)
        self._reach(lambda: (by, by.inner, other.at("crown")))
        if by is self.small:                                              # the taller one comes down, the smaller one goes up
            for _ in range(8):
                far = by.far(by.inner, other.at("crown"))
                by.lift, other.lift = min(.05, by.lift + far), other.lift - far
                self.put()
        by.how["head"] = [-by.s * .3, .15 if by is self.tall else -.1]
        by.touch(by.inner, other.at("crown"), (-by.s, -.15, .05), (0, 0, -1), .2, (by.s * -.3, -1, -.5), over=(by.s * .05, -.16, 0))

    def _reach(self, *hands):
        """Nearer to each other until the hands get where they should."""
        for _ in range(12):
            self.put()
            far = max(one.far(i, place) for one, i, place in (h() for h in hands))
            for one in self.two.values():
                one.how["x"] = one.s * max(.17, abs(one.how["x"]) - far / 2)

    def _boop(self, a, b):
        by, other = self.by, self.other
        self._face(.55)
        self.faces[by], self.faces[other] = (JOY, SOFT), (OH, SOFT)
        for one in (a, b):
            one.how["head"] = [-one.s * .15, 0]
        self._nod(.8)
        self._reach(lambda: (by, by.inner, other.at("nose")))
        by.touch(by.inner, other.at("nose"), (-by.s, -.2, .3), (0, .2, -1), .9)
        by.how["poke"][by.inner] = 1
        tip = f"J_Bip_{'LR'[by.inner]}_Index3"
        for _ in range(10):                                               # the finger's end, not the hand's
            self.put()
            by.how["LR"[by.inner]] += by.local(other.at("nose") - by.who.arm.matrix_world @ by.who.arm.pose.bones[tip].tail)

    def _hold_hands(self, a, b):
        self._face(.12)
        for one in (a, b):
            one.how["head"] = [-one.s * .45, 0]
            self.faces[one] = (JOY, SOFT) if one is b else (SOFT, SOFT)
        self._nod(1)
        z = max(one.who.body["shoulder"][2] - .88 * (one.who.body["upper_arm"] + one.who.body["forearm"]) for one in (a, b)) - .06     # beside wide skirts
        place = lambda: V(((a.how["x"] + b.how["x"]) / 2, -.10, z))
        self._reach(*(lambda one=one: (one, one.inner, place() + V((0, 0, .06))) for one in (a, b)))
        for one in (a, b):
            one.touch(one.inner, place(), (-one.s * .5, 0, -.9), (0, -one.s, 0), .7)        # crosswise, palm to palm

    def _high_five(self, a, b):
        self._face(.45)
        for one in (a, b):
            one.how["head"] = [-one.s * .2, -.05]
            self.faces[one] = JOY, SOFT
        z = min(one.who.rest[HEAD].translation.z for one in (a, b)) + .06
        place = lambda: V(((a.how["x"] + b.how["x"]) / 2, -.16, z))
        self._reach(*(lambda one=one: (one, one.inner, place() - V((0, 0, .06))) for one in (a, b)))
        for one in (a, b):
            one.touch(one.inner, place(), (0, 0, 1), (-one.s, 0, 0), .02)

    def _lean(self, a, b):
        for one in (a, b):
            one.how.update(yaw=one.how["yaw"] if one.sits else -one.s * .08, tilt=-one.s * .28)
            self.faces[one] = BLISS, SOFT
        if not a.sits:
            self._heads(least=.36)
        for _ in range(14):                                               # the shoulders touch, or they sit: the rest of the way the bodies lean
            self.put()
            gap = (b.at("head") - a.at("head")).length - a.who.head_wide - b.who.head_wide
            for one in (a, b):
                one.how["lean"][0] -= one.s * gap

    # ---- the way there
    def pose(self, p, t, how):
        one = self.two[p]
        k = S(t, TOUCH, TOUCHING)
        if self.do in BACK_AGAIN:
            back = TOUCHING + BACK_AGAIN[self.do]
            k *= 1 - S(t, back, back + TOUCHING - TOUCH)
        if not k:
            return how
        hands = S(t, TOUCH, TOUCHING + .45) if self.do == "hug" else k    # the arms close when the two are there: a long way
        late = S(t, TOUCHING + .3, TOUCHING + .8)
        face, first = self.faces[one]
        goal = {**one.how, "keys": one.who.face(mixed(first, face, late if self.do in ("cheek_kiss", "pat") else k))}
        when = {"yaw": S(k, 0, .9), "turn": S(k, 0, .9), "x": S(k, .1, 1), "y": S(k, .1, 1)}       # first round to each other, then near
        out = {n: mixed(how[n], goal[n], when.get(n, k)) if n in goal else how[n] for n in how} | {"hang": k}
        if not one.sits:                                                  # one step with each foot, as long as the way is
            way = math.hypot(goal["x"] - how["x"], goal["y"] - how["y"]) + .15 * abs(goal["yaw"] - how["yaw"])
            out.update(ph=k, m=min(.6, 2.5 * way) * math.sin(math.pi * k))
        for i, (_, _, over) in one.hands.items():                         # a bow round the other one, not through
            start, end = V(how["LR"[i]]), goal["LR"[i]]
            over = over or (start + end) / 2 + V(((1, -1)[i] * .1, 0, 0))
            out["LR"[i]] = start.lerp(over, hands).lerp(over.lerp(end, hands), hands)
        rock = k * math.sin(math.pi * (t - TOUCHING))                     # they don't freeze
        if self.do == "hug":
            out["lean"][1] -= .02 * one.s * rock
        elif self.do == "lean":
            out["lean"][0] += .02 * rock
        elif self.do == "hold_hands":
            out["LR"[one.inner]] += V((0, .04 * rock, 0))
        elif self.do == "pat" and one is self.by:
            out["LR"[one.inner]] += V((.007 * k * math.sin(9 * (t - TOUCHING)), 0, 0))
        return one.wrists(out, hands)
