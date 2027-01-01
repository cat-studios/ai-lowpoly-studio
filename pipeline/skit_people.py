"""Skits, inside Blender: any VRoid character (a .blend made by skit_import), posed anew for every picture.

A pose is given as places in the world: hands, ankles, where she looks. The arms and legs find their own way there.
Whatever belongs to one body stands in one table, `body`: `measured` takes it from the character itself, so hands and
feet reach their places whoever plays. `FIXED` is the table of the video made by hand: with it the poses are exactly its own.

She faces -y, her left is +x. Moves (`stand`, `walk`, `loaf`, `rise`, `put`) take the spot she's at; hands given to them count
from that spot, hands left out hang or lie where they belong on her. Angles are radians, t is seconds.
`put` is for stories: turned any way, walking, or sunk into a bed or a box (z = sunk(IN_BED)); `sit` is on a couch (z = sunk(SEAT)). There
hands count from the floor she stands on, which is under the real one when she sits.

For the camera: going down on the knees and getting up again only from the waist up, kneeling jumps only from above.
There is no crouched walk, on purpose.
"""
import math
import statistics
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Quaternion

from blender_springs import group_of, lap_room
from skit_kit import S, V, stage

X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
WIRE, WIRE_LONG = .004, .1                                                # thinner and longer than this (metres) = a wire, as of glasses
SEAT, IN_BED = .51, .40                                                   # how high the hips are: on a couch, and in a bed or box
UNDER = .25                                                               # how big a skirt stays under a lap blanket
KNEE = .49                                                                # no knee is lower on a couch: short legs hang
GROWN = .01                                                               # the shape key "wires" makes them this much wider on each side

# Lengths and heights in metres. `hand` = wrist to where the middle fingertip is meant to be. `loaf`, `rise` = how far the
# hips sink on her heels, and ducked away. `shoulder` = where her left arm starts when she stands: hands left out hang from
# it. `shoe_cut` = foot skin below this height is taken off, it sticks out of the shoes (None = nothing is).
# `frosting` = two spots on the right cheek, beside the mouth.
FIXED = {"thigh": .376, "shin": .426, "upper_arm": .214, "forearm": .199, "hand": .11, "ankle": .097, "shoe_cut": .145,
         "loaf": .655, "rise": .62, "shoulder": (.0951, .0236, 1.3103),
         "frosting": ((-.050, -.068, 1.446), (-.028, -.080, 1.428))}


def _legs(body):
    """How long the legs are, 1 = as in FIXED."""
    return (body["thigh"] + body["shin"]) / (FIXED["thigh"] + FIXED["shin"])


def _arms(body):
    return sum(body[k] for k in ("upper_arm", "forearm", "hand")) / sum(FIXED[k] for k in ("upper_arm", "forearm", "hand"))


def _spots(o, material):
    """The corners of the faces with this in their material's name, in the rest pose."""
    ids = {i for i, m in enumerate(o.data.materials) if m and material in m.name}
    return [o.data.vertices[i].co for f in o.data.polygons if f.material_index in ids for i in f.vertices]


def measured(arm, body, face):
    """The table of this character: lengths from the bones, the shoes and the mouth from the meshes, the rest by leg length."""
    at = lambda name: arm.data.bones["J_Bip_L_" + name].head_local
    shoes, mouth = _spots(body, "Shoes"), _spots(face, "FaceMouth")
    out = {"thigh": (at("UpperLeg") - at("LowerLeg")).length, "shin": (at("LowerLeg") - at("Foot")).length,
           "upper_arm": (at("UpperArm") - at("LowerArm")).length, "forearm": (at("LowerArm") - at("Hand")).length,
           # the fingers are a little bent: the tip comes to 86 % of their length
           "hand": .86 * (arm.data.bones["J_Bip_L_Middle3"].tail_local - at("Hand")).length,
           "ankle": at("Foot").z, "shoulder": tuple(at("UpperArm")),
           # shortcut: right for shoes closed up to the ankle, low ones would need a look at each face of the skin
           "shoe_cut": .89 * max(p.z for p in shoes) if shoes else None}
    out["loaf"], out["rise"] = FIXED["loaf"] * _legs(out), FIXED["rise"] * _legs(out)
    out["loaf"] += out["ankle"] - FIXED["ankle"] * _legs(out)             # thick soles: the knees still come down to the floor
    middle = (min(p.z for p in mouth) + max(p.z for p in mouth)) / 2
    out["frosting"] = tuple(_on_skin(face, x, middle + above, off) for x, above, off in ((-.050, .0257, .0075), (-.028, .0077, .0096)))
    return out


def _on_skin(face, x, z, off):
    """The point `off` metres in front of her face at this x and z."""
    hit, point, _, _ = face.ray_cast((x, -1, z), Y)
    if not hit:
        raise SystemExit(f"{face.name}: no cheek beside the mouth")
    return x, point.y - off, z


def _islands(faces):
    """The faces in groups that hang together."""
    left = set(faces)
    while left:
        group, todo = [], [left.pop()]
        while todo:
            f = todo.pop()
            group.append(f)
            near = {n for e in f.edges for n in e.link_faces} & left
            left -= near
            todo += near
        yield group


def _wires(me):
    """The thin long parts of a mesh, flat bands and tubes: ({corner: the way it grows}, how thick they are, their middle, the way they face)."""
    grow, sizes, faces = {}, [], []
    for i in range(len(me.materials)):
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index != i], context="FACES")
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)           # cut open where its picture has a seam
        for part in _islands(bm.faces):
            area = sum(f.calc_area() for f in part)
            rim = [(e, f) for f in part for e in f.edges if e.is_boundary]
            if rim:
                long = sum(e.calc_length() for e, _ in rim) / 2
                thick = area / long
            else:
                o = part[0].verts[0].co
                volume = sum((a.co - o).dot((b.co - o).cross(c.co - o)) / 6 for f in part for a, b, c in
                             ((f.verts[0], *f.verts[k:k + 2]) for k in range(1, len(f.verts) - 1)))
                thick = 4 * abs(volume) / max(area, 1e-12)
                long = area / (math.pi * max(thick, 1e-6))
            if thick > WIRE or long < WIRE_LONG:
                continue
            ways = {} if rim else {v: v.normal * math.copysign(min(2, v.calc_shell_factor()), volume) for f in part for v in f.verts}
            for e, f in rim:                                              # a band grows sideways, away from its own face
                a, b = e.verts
                way = (b.co - a.co).cross(f.normal).normalized()
                if way.dot(f.calc_center_median() - a.co) > 0:
                    way.negate()
                for v in e.verts:
                    ways[v] = ways.get(v, V((0, 0, 0))) + way
                sizes.append(f.calc_area() * (2 if len(f.verts) == 3 else 1) / max(e.calc_length(), 1e-6))
            if not rim:
                sizes.append(thick)
            grow.update((tuple(v.co), way.normalized() if rim else way) for v, way in ways.items())
            faces += [(f.calc_center_median(), f.normal.copy()) for f in part]
        bm.free()
    if not grow:
        return None
    middle, facing = (sum((f[k] for f in faces), V((0, 0, 0))) / len(faces) for k in (0, 1))
    return grow, statistics.median(sizes), middle, facing.normalized()


class Person:
    """One character on the stage, hidden until `show`. `loud` (0 to 1) = how loud their voice is in this picture."""

    def __init__(self, blend, body=None):
        for g in bpy.data.node_groups:                                    # the VRM add-on finds its groups by name: without the plain names
            g.name = "used " + g.name[:40]                                # the next character's glasses and lashes would not be see-through
        with bpy.data.libraries.load(str(Path(blend).resolve())) as (there, here):
            here.objects = [n for n in there.objects if n in ("Armature", "Body", "Face", "Hair")]
        self.objects = list(here.objects)
        for o in self.objects:
            stage.scene.collection.objects.link(o)
        self.arm = next(o for o in self.objects if o.type == "ARMATURE")
        self.face_mesh = next(o for o in self.objects if o.name.startswith("Face"))
        self.body_mesh = next(o for o in self.objects if o.name.startswith("Body"))
        bpy.context.view_layer.update()
        self.body = body or measured(self.arm, self.body_mesh, self.face_mesh)
        self.tall = max(v.co.z for o in self.objects if o.type == "MESH" for v in o.data.vertices)      # up to the tips of the ears
        self.loud = 0
        knee, hip = (self.arm.data.bones["J_Bip_L_" + n].head_local for n in ("LowerLeg", "UpperLeg"))
        near = [v.co for v in self.body_mesh.data.vertices if knee.z < v.co.z < hip.z + .1]
        # what a blanket on the lap has to cover, clothes too (but no ball gown): the thigh above its bone, and the hips to each side
        self.thigh = min(.13, max([.085] + [knee.y - p.y + .02 for p in near if p.z < knee.z + .5 * (hip.z - knee.z)]))
        self.hips = min(.30, max([.24] + [abs(p.x) + .03 for p in near]))
        self._take_off_foot_skin()
        self.wires = _wires(self.body_mesh.data)
        if self.wires:
            me = self.body_mesh.data
            if not me.shape_keys:
                self.body_mesh.shape_key_add(name="Basis")
            key = self.body_mesh.shape_key_add(name="wires", from_mix=False)
            for v, k in zip(me.vertices, key.data):
                k.co = v.co + self.wires[0].get(tuple(v.co), V((0, 0, 0))) * GROWN
        for o in self.objects:
            if o.type == "MESH":
                for m in [m for m in o.modifiers if m.type == "NODES"]:   # the drawn outlines
                    o.modifiers.remove(m)
                for m in o.data.materials:
                    _plain(m)
        self.rest = {b.name: b.matrix_local.copy() for b in self.arm.data.bones}
        self.hair = [b.name for b in self.arm.pose.bones if "J_Sec_Hair1" in b.name]
        # the front of a skirt: how far it can sink until it lies on the thigh
        self.skirt = []
        self.hung = set()
        self.cloth = []                                                   # every bone a skirt hangs on
        for b in self.arm.data.bones if body is None else ():             # (the handmade video stays as it is)
            if group_of(b.name) == "skirt" and b.parent and b.parent.name.endswith("UpperLeg"):
                self.cloth.append(b.name)
                self.hung |= {b.name, *(k.name for k in b.children_recursive)}
            if group_of(b.name) == "skirt" and b.parent and b.parent.name.endswith("UpperLeg") and b.head_local.y < b.parent.head_local.y - .03:
                self.skirt.append((b.name, b.parent.name, lap_room(self.arm, [(k, 0, 0) for k in (b, *b.children_recursive)], b.head_local, V((0, -1, 0)))))
        self.hem = self._long_hem() if self.cloth else None
        self.arm.rotation_mode = "XYZ"                                    # the VRM add-on leaves QUATERNION: then nobody turns, without a word
        for b in self.arm.pose.bones:
            b.rotation_mode = "QUATERNION"
        self.show(False)

    def _long_hem(self):
        """The shape key that draws in what of a long skirt hangs on her shins, onto the legs: None = it isn't that long."""
        o, legs, low = self.body_mesh, {e: self.arm.data.bones[f"J_Bip_{e}_LowerLeg"].head_local for e in "LR"}, []
        names = {g.index: g.name for g in o.vertex_groups}
        for v in o.data.vertices:
            on = {names.get(g.group, "") for g in v.groups if g.weight > .01}
            if on & self.hung and any(n.endswith("LowerLeg") for n in on):
                low.append(v.index)
        if not low:
            return None
        if not o.data.shape_keys:
            o.shape_key_add(name="Basis")
        key = o.shape_key_add(name="lap", from_mix=False)
        for i in low:
            at = key.data[i].co
            leg = legs["L" if at.x > 0 else "R"]
            key.data[i].co = leg.x, leg.y, at.z
        return key

    def _take_off_foot_skin(self):
        if self.body["shoe_cut"] is None:
            return
        me = self.body_mesh.data
        skin = {i for i, m in enumerate(me.materials) if m and "Body_00_SKIN" in m.name}
        bm = bmesh.new()
        bm.from_mesh(me)
        foot = [f for f in bm.faces if f.material_index in skin and all(v.co.z < self.body["shoe_cut"] for v in f.verts)]
        bmesh.ops.delete(bm, geom=foot, context="FACES")
        bm.to_mesh(me)
        bm.free()

    def show(self, on):
        for o in self.objects:
            o.hide_render = not on

    def thicken(self):
        """After the pose and the camera: thin wires get as wide as a pixel is there, else one sample only finds dots of them."""
        if not self.wires:
            return
        _, thick, middle, facing = self.wires
        bpy.context.view_layer.update()
        head = "J_Bip_C_Head"
        there = self.arm.matrix_world @ self.arm.pose.bones[head].matrix @ self.rest[head].inverted()
        way = stage.camera.location - there @ middle
        lens = stage.camera.data
        pixel = way.length * lens.sensor_height / lens.lens / stage.scene.render.resolution_y
        seen = max(.5, abs(way.normalized().dot(there.to_3x3() @ facing)))        # a tilted band looks thinner
        self.body_mesh.data.shape_keys.key_blocks["wires"].value = max(0, pixel / seen - thick) / 2 / GROWN

    # ---- one picture's pose

    def _turn(self, name, *turns):
        """Turns a bone from its rest pose: (axis, angle) one after the other, axes of the whole body."""
        q = Quaternion()
        for axis, angle in turns:
            q = Quaternion(V(axis), angle) @ q
        rest = self.rest[name].to_quaternion()
        self.arm.pose.bones[name].rotation_quaternion = rest.inverted() @ q @ rest

    def _point(self, bone, a, b):
        """Puts a bone at a, pointing to b."""
        rest = self.rest[bone.name].to_3x3()
        q = rest.col[1].normalized().rotation_difference((b - a).normalized())
        m = (q.to_matrix() @ rest).to_4x4()
        m.translation = a
        bone.matrix = m
        bpy.context.view_layer.update()

    def _reach(self, upper, lower, goal, a, b, most, bend):
        """An arm or leg of lengths a and b goes to `goal` (in the armature), its joint towards `bend`; how far it came."""
        start = upper.head.copy()
        way = goal - start
        far = max(1e-4, min(way.length, (a + b) * most))                  # never quite straight
        way.normalize()
        bend = V(bend)
        bend = (bend - way * bend.dot(way)).normalized()
        cos = max(-1, min(1, (a * a + far * far - b * b) / (2 * a * far)))
        joint = start + way * a * cos + bend * a * math.sqrt(max(0, 1 - cos * cos))
        end = start + way * far
        self._point(upper, start, joint)
        self._point(lower, joint, end)
        return end

    def _bend_wrist(self, e, goal, bend, k, fingers, palm):
        """After an arm has reached: the hand bends at the wrist, the fingertip stays at `goal` (in the armature). fingers, palm = where
        they point, in the world; k = 0 straight on from the forearm, 1 quite like that."""
        upper, lower, hand = (self.arm.pose.bones[f"J_Bip_{e}_{n}"] for n in ("UpperArm", "LowerArm", "Hand"))
        turned, rest = self.arm.matrix_world.inverted().to_3x3(), self.rest[hand.name].to_3x3()

        def frame(way, face):
            way = way.normalized()
            face = (face - way * face.dot(way)).normalized()
            return Matrix((way, face, way.cross(face))).transposed()
        own = frame(V(((1 if e == "L" else -1), 0, 0)), V((0, 0, -1)))    # in the rest pose the arms are out and the palms down
        goal_turn = frame(turned @ V(fingers), turned @ V(palm)) @ own.transposed()
        turn = (hand.matrix.to_3x3() @ rest.inverted()).to_quaternion().slerp(goal_turn.to_quaternion(), k)
        wrist = self._reach(upper, lower, goal - turn @ own.col[0] * self.body["hand"], self.body["upper_arm"], self.body["forearm"], .995, bend)
        m = (turn.to_matrix() @ rest).to_4x4()
        m.translation = wrist
        hand.matrix = m

    def pose(self, loc=(0, 0, 0), yaw=0, head=(0, 0), tilt=0, gaze=(0, 0), L=None, R=None, lean=(0, 0), curl=(.25, .25),
             poke=(0, 0), keys={}, t=0, breathe=1, elbow=(None, None), wrist=(None, None), hip=0, feet=None, knee=0, toes=(0, 0), twist=0, shoulders=0, hang=0, lap=1):
        """Every part of her, in the world. Pairs are (left, right).

        head, gaze: turned (to her left, down); tilt: head to the side; lean: body (sideways, forward); twist: body round; shoulders: pulled up
        hang: 1 = the hair behind her head hangs straight down, however she leans
        lap: how flat a skirt lies on a lifted thigh: 1 = on it, more = pressed down under a blanket
        L, R: the middle fingertip, None = the arm hangs; elbow: where it points; curl: bent fingers; poke: 1 = index out
        wrist: (how much it bends, where the fingers point, where the palm faces), None = the hand goes straight on from the forearm
        hip: how far she sinks; feet: the ankles, None = legs as they were made; knee: outward; toes: + = pointed down
        keys: her face (see `face`); breathe: 0 = not
        """
        bones = self.arm.pose.bones
        self.arm.location = V(loc) - V((0, 0, hip))
        self.arm.rotation_euler = (0, 0, yaw)
        for b in bones:
            b.rotation_quaternion = (1, 0, 0, 0)
            b.location = (0, 0, 0)
        for name in self.cloth:                                           # under a blanket nobody sees it: a long skirt or an apron came through
            bones[name].scale = (UNDER,) * 3 if lap > 1 else (1, 1, 1)
        if self.hem:
            self.hem.value = lap > 1
        if feet:
            bpy.context.view_layer.update()
            for e, side, goal, toe in (("L", 1, feet[0], toes[0]), ("R", -1, feet[1], toes[1])):
                end = self._reach(bones[f"J_Bip_{e}_UpperLeg"], bones[f"J_Bip_{e}_LowerLeg"], self.arm.matrix_world.inverted() @ V(goal),
                                  self.body["thigh"], self.body["shin"], .998, (side * knee, -1, .15))
                foot = f"J_Bip_{e}_Foot"
                m = (Matrix.Rotation(toe, 3, "X") @ self.rest[foot].to_3x3()).to_4x4()
                m.translation = end
                bones[foot].matrix = m
            for name, leg, room in self.skirt:                            # the further the leg is up, the more it lies down
                way = bones[leg].tail - bones[leg].head
                self._turn(name, (X, lap * room * min(1, max(0, -way.y / way.length))))
        breath = math.sin(t * 1.9) * .012 * breathe
        self._turn("J_Bip_C_Spine", (Z, twist), (Y, lean[0] * .5), (X, lean[1] * .5))
        self._turn("J_Bip_C_Chest", (Y, lean[0] * .5), (X, lean[1] * .5 + breath))
        self._turn("J_Bip_C_Neck", (Z, head[0] * .35), (X, head[1] * .35 - breath), (Y, tilt * .4))
        self._turn("J_Bip_C_Head", (Z, head[0] * .65), (X, head[1] * .65), (Y, tilt * .6))
        if shoulders:
            for e, side in (("L", 1), ("R", -1)):
                self._turn(f"J_Bip_{e}_Shoulder", (Y, -side * shoulders))
        for e in "LR":
            self._turn(f"J_Adj_{e}_FaceEye", (Z, gaze[0]), (X, gaze[1]))
        for i, name in enumerate(self.hair):
            down = hang * (self.rest[name].translation.y > self.rest["J_Bip_C_Head"].translation.y)
            self._turn(name, (Y, .025 * math.sin(t * 1.7 + i * .8) - down * (tilt + lean[0])), (X, .02 * math.sin(t * 1.3 + i) - down * (head[1] + lean[1])))
        for k in self.face_mesh.data.shape_keys.key_blocks:
            k.value = keys.get(k.name, 0)
        for i, (e, side, goal) in enumerate((("L", 1, L), ("R", -1, R))):
            for f in ("Index", "Middle", "Ring", "Little"):
                bent = curl[i] * (1 - poke[i]) if f == "Index" else curl[i] + 1.25 * poke[i]
                for n in "123":
                    self._turn(f"J_Bip_{e}_{f}{n}", (Y, side * bent))
            self._turn(f"J_Bip_{e}_Thumb2", (Z, -side * .35 * (curl[i] + poke[i])))
            if goal is None:
                self._turn(f"J_Bip_{e}_UpperArm", (Y, side * 1.30), (X, -.06))
                self._turn(f"J_Bip_{e}_LowerArm", (Z, -side * .18))
                continue
            bpy.context.view_layer.update()
            goal, bend = self.arm.matrix_world.inverted() @ V(goal), elbow[i] or (side * .35, .3, -1)
            self._reach(bones[f"J_Bip_{e}_UpperArm"], bones[f"J_Bip_{e}_LowerArm"], goal, self.body["upper_arm"], self.body["forearm"] + self.body["hand"], .995, bend)
            if wrist[i]:
                self._bend_wrist(e, goal, bend, *wrist[i])

    # ---- moves

    def hand(self, side, usual, kneel=0):
        """Where a hand belongs that nobody gave a place: `usual` is the left one's on the body of FIXED, moved to hers."""
        down = V((0, 0, kneel))
        shoulder, own = V(FIXED["shoulder"]) - down * FIXED["loaf"], V(self.body["shoulder"]) - down * self.body["loaf"]
        x, y, z = own + (V(usual) - shoulder) * _arms(self.body) / _arms(FIXED)
        return V((side * x, y, z))

    def stand(self, x, y, t, z=0, L=None, R=None, bend=0, **more):
        """Stands there; z = off the floor (a hop), bend = into the knees."""
        spot, ankle = V((x, y, 0)), self.body["ankle"] + z * .9
        hand = lambda given, side: spot + (V(given) if given is not None else self.hand(side, (.21, -.03, .83)) + V((0, 0, z)))
        self.pose((x, y, z), L=hand(L, 1), R=hand(R, -1), hip=bend + .004,
                  feet=((x + .085, y + .03, ankle), (x - .085, y + .03, ankle)), t=t, **more)

    @staticmethod
    def _steps(ph, A, lift, m):
        """Where each foot is in its step: (forward, up, toes) of the left and the right one."""
        steps = []
        for o in (0, .5):
            p = (ph + o) % 1
            air = math.sin(math.pi * (p - .5) * 2)
            steps.append((-A + 4 * A * p, 0, 0) if p < .5 else (A - 4 * A * (p - .5), lift * air, .5 * m * air))
        return steps

    def walk(self, x, y, ph, t, A=.16, lift=.09, bob=.02, m=1, up=0, L=None, R=None, **more):
        """Walks: ph = steps in pairs (0 to 1 = left and right), A = half a step's length, m = 0 stands to 1 walks, up = a jump.

        The feet stay on their place when the spot moves 4 * A for every 1 of ph."""
        A, lift, apart, spot = A * m, lift * m, .085 - .025 * m, V((x, y, 0))
        (l_y, l_z, l_toe), (r_y, r_z, r_toe) = self._steps(ph, A, lift, m)
        sink = .004 + (.031 + bob * math.cos(ph * 4 * math.pi)) * m
        swing = .13 * math.sin(ph * 2 * math.pi) * m
        hand = lambda given, side: spot + (V(given) if given is not None else self.hand(side, (.2, -.05 + side * swing, .86)))
        floor = self.body["ankle"] + up
        self.pose((x, y, 0), hip=sink - up, feet=((x + apart, y + .03 + l_y, floor + l_z), (x - apart, y + .03 + r_y, floor + r_z)),
                  toes=(l_toe, r_toe), L=hand(L, 1), R=hand(R, -1), t=t, **more)

    def put(self, x, y, t, yaw=0, ph=0, m=0, z=0, L=None, R=None, bend=0, up=0, A=.16, lift=.09, sway=0, turn=0, **more):
        """Stands or walks, turned any way (yaw 0 = to the camera); ph, m, A as in `walk`.
        sway = the hips to her left, turn = the body further round than yaw: both over feet that stay where they are.

        z below 0 sinks her into a box or bed: her legs go through the floor, so nobody sees under a skirt.
        bend = into the knees, up = a small hop with the toes pointing down. Hands count from her own floor and turn with her."""
        turned, round_ = Matrix.Rotation(yaw, 3, "Z"), Matrix.Rotation(yaw + turn, 3, "Z")
        at = lambda p: turned @ V(p) + V((x, y, z))
        body = V((x, y, z)) + turned @ V((sway, 0, 0))
        apart, swing = .085 - .025 * m, .13 * math.sin(ph * 2 * math.pi) * m
        (l_y, l_z, l_toe), (r_y, r_z, r_toe) = self._steps(ph, A * m, lift * m, m)
        hand = lambda given, side: round_ @ (V(given) if given is not None else self.hand(side, (.21, -.03 + side * swing, .83))) + body
        floor = self.body["ankle"] + up
        self.pose(body, yaw=yaw + turn, hip=.004 + (.031 + .02 * math.cos(ph * 4 * math.pi)) * m + bend - up,
                  feet=(at((apart, .03 + l_y, floor + l_z)), at((-apart, .03 + r_y, floor + r_z))), toes=(l_toe + 6 * up, r_toe + 6 * up),
                  L=hand(L, 1), R=hand(R, -1), t=t, **more)

    def sunk(self, hips):
        """The z of `put` that has her hips this high."""
        return hips - self.body["ankle"] - self.body["shin"] - self.body["thigh"]

    def seated(self):
        """How far in front of her hips the knees are on a couch, how high they are, and how high the ankles."""
        knee = max(self.body["ankle"] + self.body["shin"], KNEE)
        return math.sqrt(self.body["thigh"] ** 2 - (knee - SEAT) ** 2), knee, knee - self.body["shin"]

    def sit(self, x, y, t, yaw=0, turn=0, L=None, R=None, **more):
        """Sits on a couch, knees together, the feet on the floor. Hands count from sunk(SEAT), as in `put`, and turn with her;
        yaw = all of her, turn = the body further round: the hips stay."""
        spot = V((x, y, self.sunk(SEAT)))
        turned, round_ = Matrix.Rotation(yaw, 3, "Z"), Matrix.Rotation(yaw + turn, 3, "Z")
        front, _, ankle = self.seated()
        hand = lambda given, side: round_ @ (V(given) if given is not None else self.hand(side, (.13, -.26, .98))) + spot
        self.pose(spot, yaw=yaw, twist=turn, lap=1.4, feet=[V((x, y, 0)) + turned @ V((s * .055, -front, ankle)) for s in (1, -1)],
                  L=hand(L, 1), R=hand(R, -1), t=t, **more)

    def loaf(self, x, y, t, k=1, h=0, L=None, R=None, **more):
        """Sits on her heels like a cat, hands tucked in: k = 0 stands to 1 sits, h = off the floor (a hop)."""
        spot, legs = V((x, y, 0)), _legs(self.body)
        usual = V((.2, -.05, .86)).lerp(V((.075, -.24, .50)), S(k, 0, .7))
        hand = lambda given, side: spot + (V(given) if given is not None else self.hand(side, usual, k))
        ankle = self.body["ankle"] - .03 * k * legs + .10 * math.sin(math.pi * k) * legs + h
        back = y + .03 + .08 * k * legs
        self.pose((x, y, 0), hip=.004 + self.body["loaf"] * k - h, feet=((x + .085, back, ankle), (x - .085, back, ankle)),
                  toes=(1.45 * k, 1.45 * k), L=hand(L, 1), R=hand(R, -1), t=t, **more)

    def rise(self, x, y, up, t, L=None, R=None, **more):
        """Behind something: up = 0 ducked away, 1 = head and hands over the top. The hands are on the thing, for everyone alike."""
        spot, ankle, z = V((x, y, 0)), self.body["ankle"], .96 - .3 * (1 - up)
        self.pose((x, y, 0), hip=self.body["rise"] - .42 * _legs(self.body) * up,
                  feet=((x + .085, y + .03, ankle), (x - .085, y + .03, ankle)),
                  L=spot + V(L or (.12, -.25, z)), R=spot + V(R or (-.12, -.25, z)), t=t, **more)

    def stick(self, thing, point, bone="J_Bip_C_Head"):
        """After the pose: keeps a thing on her. point = where it sits when she stands in the rest pose."""
        bpy.context.view_layer.update()
        thing.rotation_mode = "QUATERNION"
        thing.matrix_world = (self.arm.matrix_world @ self.arm.pose.bones[bone].matrix @ self.rest[bone].inverted()
                              @ Matrix.Translation(V(point)))

    def face(self, base, closed=0):
        """The `keys` of a pose: one of the faces below, the mouth moved by `loud`, the eyes closed by a `blink`."""
        keys = dict(base)
        keys["Fcl_MTH_A"] = max(keys.get("Fcl_MTH_A", 0), .75 * self.loud)
        if self.loud > .1:
            for k in ("Fcl_MTH_Fun", "Fcl_MTH_Up", "Fcl_MTH_Small"):      # these fight with an open mouth
                if k in keys:
                    keys[k] *= .3
        keys["Fcl_EYE_Close"] = 0 if keys.get("Fcl_EYE_Joy") else max(keys.get("Fcl_EYE_Close", 0), closed)
        return keys


def blink(t, *at):
    """How far the eyes are closed at t when she blinks at these seconds."""
    return max([0] + [1 - abs(t - a) / .09 for a in at if abs(t - a) < .09])


DEAD = {"Fcl_EYE_Close": .33, "Fcl_MTH_Down": .35}
SOFT = {"Fcl_EYE_Close": .22, "Fcl_MTH_Fun": .7, "Fcl_BRW_Fun": .5}
FUN = {"Fcl_BRW_Fun": 1, "Fcl_MTH_Fun": 1, "Fcl_EYE_Spread": .25}
JOY = {"Fcl_EYE_Joy": 1, "Fcl_BRW_Joy": 1, "Fcl_MTH_Joy": .75}
PLEAD = {"Fcl_EYE_Spread": .7, "Fcl_MTH_Small": .8}                       # no Fcl_BRW_Sorrow: the brows can cut through the eyes
CUD = {"Fcl_EYE_Joy": 1, "Fcl_BRW_Fun": .6, "Fcl_MTH_Fun": .9}
HUFF = {"Fcl_BRW_Angry": .7, "Fcl_MTH_Small": .6}
OH = {"Fcl_EYE_Spread": .6, "Fcl_BRW_Surprised": 1, "Fcl_MTH_O": .5}


def _plain(m):
    """The character's own picture, a bit darker and with a little light of its own, instead of the VRM toon shader."""
    if m is None or m.get("plain") or not hasattr(m, "vrm_addon_extension"):
        return
    m["plain"] = 1
    nodes, links = m.node_tree.nodes, m.node_tree.links
    picture = next((n.image for n in nodes if n.type == "TEX_IMAGE" and n.label == "Lit Color Texture"), None)
    toon = m.vrm_addon_extension.mtoon1
    colour, see_through = tuple(toon.pbr_metallic_roughness.base_color_factor)[:3], toon.alpha_mode
    darker = (.86, .78, .74) if "SKIN" in m.name else (.82, .82, .82)
    nodes.clear()
    out, shader = nodes.new("ShaderNodeOutputMaterial"), nodes.new("ShaderNodeBsdfPrincipled")
    image, mix = nodes.new("ShaderNodeTexImage"), nodes.new("ShaderNodeMix")
    image.image = picture
    mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
    mix.inputs[0].default_value = 1                                       # 0 = how much, 6 and 7 = the two colours
    mix.inputs[7].default_value = tuple(c * d for c, d in zip(colour, darker)) + (1,)
    links.new(image.outputs[0], mix.inputs[6])
    links.new(mix.outputs[2], shader.inputs["Base Color"])
    links.new(mix.outputs[2], shader.inputs["Emission Color"])
    links.new(shader.outputs[0], out.inputs[0])
    shader.inputs["Emission Strength"].default_value = .12
    shader.inputs["Roughness"].default_value = .75
    shader.inputs["Specular IOR Level"].default_value = .25 if "Tops" in m.name or "Bottoms" in m.name else .1
    if see_through != "OPAQUE":
        links.new(image.outputs[1], shader.inputs["Alpha"])
        m.surface_render_method = "BLENDED" if see_through == "BLEND" else "DITHERED"
