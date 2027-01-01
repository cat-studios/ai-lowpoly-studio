"""Hair, skirt and chest that move (2026-12-15, the user: "hair, skirt and chest bounce"). A VRoid model carries
~140 'secondary' bones (J_Sec_*: hair strands, skirt panels, bust) that the studio never moved, so her hair and
skirt were rigid through spins, jumps and walks. Each chain here is a damped spring driven by how its anchor (her
head, hips or chest) speeds up, turns and spins: it lags, swings and settles - what VRoid's own spring bones do in
games. Keyed every frame by VRoidRig.write, in the parent's frame (a rotation added on top of the posed parent)."""
import math
import os
import sys

sys.path.append(os.path.dirname(os.path.abspath(__file__)))      # (for the self-check below)
import blender_keys
from mathutils import Euler, Quaternion, Vector

# group: (anchor, stiffness Hz, damping ratio, how much the motion pushes it, the most it bends a bone, rad)
GROUPS = {
    "hair":  ("head", 1.6, 0.35, 2.2, 0.55),     # pushes picked from a spin / jump / head-shake / dance check:
    "skirt": ("hips", 2.2, 0.45, 3.5, 0.45),     # at 1.0 a spin moved her hair 4° - nobody would see it
    "bust":  ("chest", 3.2, 0.3, 0.6, 0.18),
}
MAX_PUSH = 25.0            # m/s²: a harder jolt counts as this (else a jump's take-off curled her hair into a ring)
RESET_SPEED = 8.0         # m/s: a jump this fast is a cut / teleport, not motion - the springs start again


def group_of(name):
    if "_Hair" in name:
        return "hair"
    if "Skirt" in name or "TopsUpperLeg" in name:
        return "skirt"
    if "Bust" in name:
        return "bust"
    return None                    # sleeves and the rest stay as they are


def _angles(p, group):
    """The anchor's turn as (x, y, z) angles in her own frame: the head adds its nod / tilt / turn to her yaw."""
    if group == "hair":
        return Vector((p.get("nod", 0.0), p.get("tilt", 0.0), p["yaw"] + p.get("turn", 0.0)))
    return Vector((p.get("lean", 0.0), p.get("sway", 0.0), p["yaw"] + p.get("twist", 0.0) * 0.5))


PUFF = (2.4, 0.22, 2.0, 0.42)   # Hz, damping, push, most (rad): a skirt opens all round as she drops into a step and closes
                                # as she rises (the user's reference Reels, 2026-12-31); the limit keeps the hem down
HANG_TIME = 0.09          # s: how slowly cloth drops once nothing holds it up
SEATED = (0.71, 0.42)     # both thighs lifted from 45 to 65 degrees (cosines) = she sits down: the seat takes over

LAP = (0.6, 0.9)          # the sine between a thigh and straight down (37 to 64 degrees): from there on the hem lies on it; no step goes that far
DUCKS = (0.45, 0.75)      # the same when both are lifted (27 to 49 degrees): no step lifts both. And for somebody who trips
ON_LAP = 0.012            # m: the folds nearest to her leg stay this far off it (stockings and their bands lie on it too)
LOW = 0.1                 # how much a corner hangs on the lower bones to count as the hem
FORWARD = 0.1             # m: the front of a skirt of 20 cm lies this much further towards her knees, over what shows between her legs (a longer one less)
FOLD = 0.05               # m: a panel's bone starts this far below her hips (closet_sew)
DROP = 0.15               # m: the most


def hang(d, out, side, seated):
    """How much (0-1) gravity pulls a skirt panel from d straight down. out = away from her leg: cloth falls off a leg,
    never through it, so a lifted thigh carries the front while the back drops. side = 0-1, a panel
    beside her leg; seated = 0-1, how far the seat holds the cloth up."""
    free = out.dot(Vector((0, 0, -1)) - d)
    k = min(1.0, max(0.0, free / 0.25))
    side *= max(0.0, 1.0 - max(0.0, out.z) / 0.5)               # she lies on her side: that leg is under it
    return max(k, 0.5 * side) * (1 - seated)


def on_lap(up, span=None):
    """How much (0-1) a skirt's front lies on a thigh. up = how level that thigh is: 0 = she stands on it, 1 = she sits or lies."""
    low, high = span or LAP
    return min(1.0, max(0.0, (up - low) / (high - low)))


def _turned(pb):
    """A bone's posed turn in the armature, from the channels just set (no scene update needed)."""
    q = Quaternion()
    while pb is not None:
        rest = pb.bone.matrix_local.to_quaternion()
        if pb.parent:
            rest = pb.parent.bone.matrix_local.to_quaternion().inverted() @ rest
        q = rest @ pb.matrix_basis.to_quaternion() @ q
        pb = pb.parent
    return q


def lap_room(arm, chain, head, out):
    """How far (rad) a panel can sink before it lies on her leg: from the gap at its hem, measured in the T-pose."""
    names, hem, leg = {b.name for b, _, _ in chain}, [], []
    side = "_L_" if head.x > 0 else "_R_"
    for o in arm.children_recursive:
        if o.type != "MESH":
            continue
        groups = {g.index: g.name for g in o.vertex_groups}
        for v in o.data.vertices:
            n = groups.get(max(v.groups, key=lambda g: g.weight).group, "") if v.groups else ""
            cloth = {groups.get(g.group, "") for g in v.groups if g.weight > 0.02 and group_of(groups.get(g.group, "")) == "skirt"}
            if cloth & names and side in "".join(cloth & names) and sum(g.weight for g in v.groups if groups.get(g.group) in names) > 0.15:
                hem.append(v.co)
            elif not cloth and side in n and ("UpperLeg" in n or "LowerLeg" in n) and n.startswith("J_Bip"):
                leg.append(v.co)
    if not hem or not leg:
        return 0.0
    low = min(v.z for v in hem)
    hem = [v for v in hem if v.z < low + 0.03]
    across = Vector((-out.y, out.x, 0))
    middle = [(v - head).dot(out) for v in hem if abs((v - head).dot(across)) < 0.05] or [max((v - head).dot(out) for v in hem)]
    skin = [(v - head).dot(out) for v in leg if abs(v.z - low) < 0.08]
    if not skin or head.z - low < 0.05:
        return 0.0
    return max(0.0, math.atan2(sorted(middle)[len(middle) // 2] - 0.016 - max(skin), head.z - low))


def longer(chain, lies):
    """(how much longer a front panel is while it lies on a lap, how far down its bone goes for that): FORWARD at its hem, nothing at the fold at her
    hips, FOLD above the bone (it would push the waistband into a shirt)."""
    more = FORWARD * min(1.0, 0.2 / chain["len"]) * lies / (chain["len"] + FOLD)
    return 1 + more, more * FOLD


def lap_drop(arm, skirt):
    """How far (m, towards her legs) the lower half of a skirt's front goes down for its hem to lie on her lap, once all its
    panels have sunk as far as a seat lets them. Measured in the T-pose, with what each corner of the cloth really hangs on.
    Left and right go down together, the cloth between them too."""
    of, ends, skin, lean, faces = {}, set(), [], [], []
    for c in skirt:
        top, out = c["bones"][0][0].bone, c["out"]
        sunk = Quaternion(Vector((0, 0, -1)).cross(-out), c["room"] * (1 + 0.7 * max(0.0, out.y)))
        of.update({b.name: (top.head_local, sunk, longer(c, 1) if c["front"] else (1, 0)) for b, _, _ in c["bones"]})
        ends |= {b.name for b, _, _ in c["bones"][1:] if c["front"]}
    for o in arm.children_recursive:
        if o.type != "MESH":
            continue
        groups, new = {g.index: g.name for g in o.vertex_groups}, {}
        for v in o.data.vertices:
            on = [(groups.get(g.group, ""), g.weight) for g in v.groups]
            if sum(w for n, w in on if group_of(n) == "skirt") > 0.3:
                low = sum(w for n, w in on if n in ends)
                if low > LOW:
                    at = v.co.copy()
                    for n, w in on:
                        if n in of:
                            head, sunk, (more, down) = of[n]
                            along = v.co - head
                            at += (sunk @ Vector((along.x, along.y, along.z * more)) - Vector((0, 0, down)) - along) * w
                    lean.append((at, low))
            elif on and max(on, key=lambda x: x[1])[0].endswith(("UpperLeg", "LowerLeg", "Hips")):
                new[v.index] = len(skin)
                skin.append(v.co.copy())
        faces += [[new[k] for k in p.vertices] for p in o.data.polygons if all(k in new for k in p.vertices)]
    if not lean or not faces:
        return 0.0
    from mathutils.bvhtree import BVHTree
    legs, free = BVHTree.FromPolygons(skin, faces), []
    for at, low in lean:
        hit = legs.ray_cast(at - Vector((0, 0.15, 0)), Vector((0, 1, 0)), 0.4)[0]
        if hit:
            free.append((hit.y - at.y - ON_LAP) / low)
    return min(DROP, max(0.0, sorted(free)[len(free) // 50])) if free else 0.0        # (a fold or two may touch her already)


def loosen(arm):
    """The lower bones of a skirt come connected out of a .vrm, and Blender moves no connected bone: it only turns them. Call it before anything holds
    a bone of this skeleton (also a pose bone or a head_local): edit mode makes them all anew, and the old ones point at freed memory."""
    tied = [b.name for b in arm.data.bones if b.use_connect and group_of(b.name) == "skirt"]
    if not tied:
        return
    import bpy
    was = bpy.context.view_layer.objects.active
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    for n in tied:
        arm.data.edit_bones[n].use_connect = False
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.context.view_layer.objects.active = was


class Springs:
    def __init__(self, arm, anchors, fps):
        """anchors = {"head": bone name, "hips": ..., "chest": ...}; chains are found from the J_Sec_* roots."""
        self.dt, self.chains, self.prev, self.arm = 1.0 / fps, [], None, arm
        self.drop = None                                                 # lap_drop, once somebody sits
        self.puff = [0.0, 0.0]                                            # how far open, and how fast that changes
        bones = arm.data.bones
        for b in bones:
            g = group_of(b.name)
            if not g or (b.parent and group_of(b.parent.name)):
                continue                                         # only a chain's first bone starts one
            chain, c = [], b
            while c is not None:
                pb = arm.pose.bones[c.name]
                pb.rotation_mode = "QUATERNION"
                chain.append((pb, c.matrix_local.to_quaternion(), (c.tail_local - c.head_local).normalized()))
                c = next((k for k in c.children if group_of(k.name) == g), None)
            anchor = bones.get(anchors.get(GROUPS[g][0], ""))
            rel = b.head_local - (anchor.head_local if anchor else b.head_local)
            away = b.head_local - b.parent.head_local if b.parent else rel      # from the leg it hangs on
            length = sum((k.bone.tail_local - k.bone.head_local).length for k, _, _ in chain) or 0.1
            self.chains.append({"g": g, "bones": chain, "rel": rel, "len": length,
                                "x": Vector((0, 0, 0)), "v": Vector((0, 0, 0)), "hang": None, "lies": None,
                                "out": Vector((away.x, away.y, 0)).normalized()})
            self.chains[-1]["front"] = g == "skirt" and self.chains[-1]["out"].y < -0.5 and len(chain) > 1
            if g == "skirt":
                self.chains[-1]["room"] = lap_room(arm, chain, b.head_local, self.chains[-1]["out"])

    def _motion(self, p):
        pos = Vector(p["loc"]) + Vector((0, 0, p.get("bob", 0.0) + p.get("lift", 0.0)))
        return pos, {g: _angles(p, g) for g in GROUPS}

    def step(self, p, fr):
        if not self.chains:
            return
        pos, ang = self._motion(p)
        dt = self.dt
        if self.prev is None:
            self.prev = (pos, pos, ang, ang)
        p1, p2, a1, a2 = self.prev
        vel = (pos - p1) / dt
        if vel.length > RESET_SPEED:                                         # a cut: no whip across the frame
            p1 = p2 = pos
            a1 = a2 = ang
            for c in self.chains:
                c["x"].zero(); c["v"].zero()
                c["hang"] = c["lies"] = None
        acc_w = (pos - 2 * p1 + p2) / (dt * dt)
        yaw = p["yaw"]
        cy, sy = math.cos(-yaw), math.sin(-yaw)
        acc = Vector((cy * acc_w.x - sy * acc_w.y, sy * acc_w.x + cy * acc_w.y, acc_w.z))   # in her own frame
        for c in self.chains:
            g = c["g"]
            _, hz, zeta, gain, most = GROUPS[g]
            w = (ang[g] - a1[g]) / dt                                        # turning speed
            al = (ang[g] - 2 * a1[g] + a2[g]) / (dt * dt)                    # and how fast that changes
            r = c["rel"]
            a = acc + al.cross(r) + w.cross(w.cross(r))                      # carried along, swung round, flung out
            if a.length > MAX_PUSH:                                          # a one-frame jolt (jump take-off)
                a = a * (MAX_PUSH / a.length)
            om = 2 * math.pi * hz
            steps = max(2, math.ceil(48 * dt))      # two a frame at 24-30 fps; a 2 fps storyboard blew up with two
            for _ in range(steps):                  # (her skirt and shirt were flung off, 2026-12-15)
                h = dt / steps
                c["v"] += (-om * om * c["x"] - 2 * zeta * om * c["v"] - gain * a) * h
                c["x"] += c["v"] * h
            d = c["x"] / c["len"]
            if abs(c["bones"][0][2].z) > 0.6:                                # hangs down: hair, skirt
                tx, ty = d.y, -d.x
            else:                                                            # points forward: bust (bounces up/down)
                tx, ty = -d.z, 0.0
            bend = math.hypot(tx, ty)
            if bend > most:                                                  # the WHOLE strand bends this far at most
                tx, ty = tx * most / bend, ty * most / bend
            n = len(c["bones"])
            total = n * (n + 1) / 2
            for i, (pb, rest, down) in enumerate(c["bones"]):
                k = (i + 1) / total                                          # shared out, the tips bending most
                rx, ry = tx * k, ty * k
                pb.rotation_quaternion = rest.inverted() @ Euler((rx, ry, 0), "XYZ").to_quaternion() @ rest
                blender_keys.key(pb, "rotation_quaternion", fr)
        hz, zeta, gain, most = PUFF
        om, steps = 2 * math.pi * hz, max(2, math.ceil(96 * dt))
        push = max(-MAX_PUSH, min(MAX_PUSH, acc_w.z)) if vel.length <= RESET_SPEED else 0.0
        for _ in range(steps):
            self.puff[1] += (-om * om * self.puff[0] - 2 * zeta * om * self.puff[1] - gain * push) * dt / steps
            self.puff[0] += self.puff[1] * dt / steps
        self._gravity(fr, min(most, max(0.0, self.puff[0])), "fall" in p)
        self.prev = (pos, p1, ang, a1)

    def _gravity(self, fr, puff=0.0, trips=False):
        """Skirt panels hang towards the floor, on top of their swing, unless a leg or the seat holds them up."""
        skirt = [c for c in self.chains if c["g"] == "skirt" and c["bones"][0][0].parent]
        if not skirt:
            return
        world, o = Quaternion(), self.arm
        while o is not None:
            world = o.matrix_basis.to_quaternion() @ world
            o = o.parent
        posed = {}
        for c in skirt:
            up = c["bones"][0][0].parent
            if up.name not in posed:
                posed[up.name] = world @ _turned(up)
            c["turn"] = posed[up.name] @ up.bone.matrix_local.to_quaternion().inverted()
        floor = Vector((0, 0, -1))
        least = max(-(c["turn"] @ floor).z for c in skirt)                   # the thigh that is lifted least
        seated = min(1.0, max(0.0, (SEATED[0] - least) / (SEATED[0] - SEATED[1])))
        ducks = on_lap(math.sqrt(max(0.0, 1 - least * least)), DUCKS)
        ease = 1 - math.exp(-self.dt / HANG_TIME)
        for c in skirt:
            pb, rest, down = c["bones"][0]
            d = c["turn"] @ down
            out = c["turn"] @ c["out"]
            fall = d.rotation_difference(floor)
            q = Quaternion().slerp(fall, hang(d, out, abs(c["out"].x), seated))
            lies = max(on_lap(math.hypot(d.x, d.y), DUCKS if trips else None), ducks) if c["front"] and out.z > -0.5 else 0.0          # (not under a leg swung back: it hangs off that one)
            press = c["room"] * max(0.0, out.z, seated, lies) * (1 + 0.7 * seated * max(0.0, c["out"].y))           # (the seat is right under her thighs: no cloth hangs into it)
            if press > 0.01:                       # on a lifted leg it sinks until it lies there; a seat presses the back to it
                q = Quaternion(d.cross(-out).normalized(), press) @ q
            at_once = c["lies"] is None or lies > c["lies"][0]       # (a thigh that comes up takes the cloth on it along)
            c["hang"] = q if c["hang"] is None or at_once else c["hang"].slerp(q, ease)
            own = c["turn"] @ rest
            if lies and self.drop is None:          # (looked up once somebody sits: it takes half a second)
                self.drop = lap_drop(self.arm, skirt)
            lap = Vector((lies, lies * max(0.0, out.z)))         # longer, and its hem down (on somebody on their side it hangs free)
            c["lies"] = lap if at_once else c["lies"].lerp(lap, ease)
            now = c["hang"] @ d                                            # then it opens: away from her, all round
            around = now.cross(c["turn"] @ c["out"])
            if puff and around.length > 0.2:
                c_open = Quaternion(around.normalized(), puff * (1 - seated))
            else:
                c_open = Quaternion()
            still = max(c["lies"][0], 0.8 if trips else 0.0)               # cloth that lies on a leg doesn't swing, nor is it flung up in a fall
            swing = pb.rotation_quaternion if not still else Quaternion().slerp(pb.rotation_quaternion, 1 - still)
            pb.rotation_quaternion = own.inverted() @ c_open @ c["hang"] @ own @ swing
            blender_keys.key(pb, "rotation_quaternion", fr)
            if not c["front"]:
                continue
            low, turn, _ = c["bones"][1]
            more, down = longer(c, c["lies"][0])
            pb.scale, pb.location = (1, more, 1), rest.inverted() @ Vector((0, 0, -down))
            low.location = turn.inverted() @ Vector((0, (self.drop or 0.0) * c["lies"][1], 0))
            blender_keys.key(pb, "scale", fr)
            blender_keys.key(pb, "location", fr)
            blender_keys.key(low, "location", fr)


if __name__ == "__main__":                       # blender -b --factory-startup --python-exit-code 1 --python pipeline/blender_springs.py
    c = {"x": Vector((0, 0, 0)), "v": Vector((0, 0, 0))}
    om, z, xs = 2 * math.pi * 1.6, 0.35, []
    for f in range(120):                         # a 1 s push forward, then nothing: it must swing back and settle
        a = Vector((0, 3.0 if f < 30 else 0.0, 0))
        for _ in range(2):
            c["v"] += (-om * om * c["x"] - 2 * z * om * c["v"] - a) * (1 / 60)
            c["x"] += c["v"] * (1 / 60)
        xs.append(c["x"].y)
    assert min(xs[:30]) < -0.01 and abs(xs[-1]) < 0.003, xs[-1]
    print("springs ok", round(min(xs), 3), round(xs[-1], 4))

    # a pretend skirt (a sheet 5 cm in front of two legs) on somebody who stands, sits and stands again: where is its hem?
    import bpy
    data = bpy.data.armatures.new("arm")
    arm = bpy.data.objects.new("arm", data)
    bpy.context.scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    for n, head, tail, up in [("J_Bip_C_Hips", (0, 0, 1), (0, 0, 1.1), None)] + [b for e, x in (("L", 0.08), ("R", -0.08)) for b in (
            (f"J_Bip_{e}_UpperLeg", (x, 0, 0.95), (x, 0, 0.5), "J_Bip_C_Hips"), (f"J_Sec_{e}_SkirtFront_01", (x, -0.08, 0.92), (x, -0.08, 0.84), f"J_Bip_{e}_UpperLeg"),
            (f"J_Sec_{e}_SkirtFront_end_01", (x, -0.08, 0.84), (x, -0.08, 0.72), f"J_Sec_{e}_SkirtFront_01"))]:
        b = data.edit_bones.new(n)
        b.head, b.tail, b.parent, b.use_connect = head, tail, data.edit_bones.get(up or ""), "_end" in n
    bpy.ops.object.mode_set(mode="OBJECT")

    def sheet(name, y, top, bottom, bones):
        """A flat piece at y; bones(height) = [(bone without its side, weight)]."""
        me = bpy.data.meshes.new(name)
        rows, cols = 12, 9
        me.from_pydata([(-0.16 + 0.04 * k, y, top + (bottom - top) * r / (rows - 1)) for r in range(rows) for k in range(cols)], [],
                       [(r * cols + k, r * cols + k + 1, r * cols + cols + k + 1, r * cols + cols + k) for r in range(rows - 1) for k in range(cols - 1)])
        o = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(o)
        o.parent = arm
        for v in me.vertices:
            for e, share in (("L", min(1, max(0, 0.5 + v.co.x / 0.24))), ("R", min(1, max(0, 0.5 - v.co.x / 0.24)))):
                for n, w in bones(v.co.z):
                    (o.vertex_groups.get(n.replace("#", e)) or o.vertex_groups.new(name=n.replace("#", e))).add([v.index], w * share, "REPLACE")
        o.modifiers.new("arm", "ARMATURE").object = arm
        return o
    sheet("legs", -0.08, 0.95, 0.5, lambda z: [("J_Bip_#_UpperLeg", 1.0)])
    skirt = sheet("skirt", -0.13, 0.95, 0.72, lambda z: [("J_Sec_#_SkirtFront_01", 1 - min(1, max(0, (0.84 - z) / 0.12))), ("J_Sec_#_SkirtFront_end_01", min(1, max(0, (0.84 - z) / 0.12)))])
    springs, hems = Springs(arm, {"hips": "J_Bip_C_Hips"}, 30), []
    legs = [arm.pose.bones[f"J_Bip_{e}_UpperLeg"] for e in "LR"]
    for lifted in [0.4] * 30 + [0.4 + 1.05 * k / 10 for k in range(11)] + [1.45] * 19 + [1.45 - 1.05 * k / 10 for k in range(11)] + [0.4] * 19:
        for pb in legs:
            pb.rotation_mode, pb.rotation_quaternion = "QUATERNION", pb.bone.matrix_local.to_quaternion().inverted() @ Quaternion((1, 0, 0), -lifted) @ pb.bone.matrix_local.to_quaternion()
        springs.step({"loc": (0, 0, 0), "yaw": 0.0}, len(hems) + 1)
        bpy.context.view_layer.update()
        me = skirt.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
        at = [(legs[0].matrix @ legs[0].bone.matrix_local.inverted()).inverted() @ v.co for v in me.vertices[-9:]]      # its hem, in the leg's own rest place
        hems.append((-0.08 - max(p.y for p in at), sum(p.z for p in at) / 9))
    print("hem off the legs, and how high on them: a step", hems[29], "sitting", hems[59], "up again", hems[89])
    assert hems[29][1] > 0.7 and max(abs(a - b) for a, b in zip(hems[29], hems[89])) < 1e-3, "a step moves the cloth"
    assert 0.0 <= hems[59][0] < 0.03 and hems[59][1] < 0.69, "it doesn't lie on her lap"
    assert max(abs(a[0] - b[0]) for a, b in zip(hems, hems[1:])) < 0.03, "it jumps"
    print("lap ok")
