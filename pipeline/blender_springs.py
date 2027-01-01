"""Hair, skirt and chest that move (2026-12-15, the user: "hair, skirt and chest bounce"). A VRoid model carries
~140 'secondary' bones (J_Sec_*: hair strands, skirt panels, bust) that the studio never moved, so her hair and
skirt were rigid through spins, jumps and walks. Each chain here is a damped spring driven by how its anchor (her
head, hips or chest) speeds up, turns and spins: it lags, swings and settles - what VRoid's own spring bones do in
games. Keyed every frame by VRoidRig.write, in the parent's frame (a rotation added on top of the posed parent)."""
import math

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


def hang(d, out, side, seated):
    """How much (0-1) gravity pulls a skirt panel from d straight down. out = away from her leg: cloth falls off a leg,
    never through it, so a lifted thigh carries the front while the back drops. side = 0-1, a panel
    beside her leg; seated = 0-1, how far the seat holds the cloth up."""
    free = out.dot(Vector((0, 0, -1)) - d)
    k = min(1.0, max(0.0, free / 0.25))
    side *= max(0.0, 1.0 - max(0.0, out.z) / 0.5)               # she lies on her side: that leg is under it
    return max(k, 0.5 * side) * (1 - seated)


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


class Springs:
    def __init__(self, arm, anchors, fps):
        """anchors = {"head": bone name, "hips": ..., "chest": ...}; chains are found from the J_Sec_* roots."""
        self.dt, self.chains, self.prev, self.arm = 1.0 / fps, [], None, arm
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
                                "x": Vector((0, 0, 0)), "v": Vector((0, 0, 0)), "hang": None,
                                "out": Vector((away.x, away.y, 0)).normalized()})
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
                c["hang"] = None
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
        self._gravity(fr, min(most, max(0.0, self.puff[0])))
        self.prev = (pos, p1, ang, a1)

    def _gravity(self, fr, puff=0.0):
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
        ease = 1 - math.exp(-self.dt / HANG_TIME)
        for c in skirt:
            pb, rest, down = c["bones"][0]
            d = c["turn"] @ down
            out = c["turn"] @ c["out"]
            fall = d.rotation_difference(floor)
            q = Quaternion().slerp(fall, hang(d, out, abs(c["out"].x), seated))
            press = c["room"] * max(0.0, out.z, seated) * (1 + 0.7 * seated * max(0.0, c["out"].y))           # (the seat is right under her thighs: no cloth hangs into it)
            if press > 0.01:                       # on a lifted leg it sinks until it lies there; a seat presses the back to it
                q = Quaternion(d.cross(-out).normalized(), press) @ q
            c["hang"] = q if c["hang"] is None else c["hang"].slerp(q, ease)
            own = c["turn"] @ rest
            now = c["hang"] @ d                                            # then it opens: away from her, all round
            around = now.cross(c["turn"] @ c["out"])
            if puff and around.length > 0.2:
                c_open = Quaternion(around.normalized(), puff * (1 - seated))
            else:
                c_open = Quaternion()
            pb.rotation_quaternion = own.inverted() @ c_open @ c["hang"] @ own @ pb.rotation_quaternion
            blender_keys.key(pb, "rotation_quaternion", fr)


if __name__ == "__main__":                       # a self-check of the spring alone (no Blender scene needed)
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
