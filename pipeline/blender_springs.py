"""Hair, skirt and chest that move (2026-12-15, the user: "hair, skirt and chest bounce"). A VRoid model carries
~140 'secondary' bones (J_Sec_*: hair strands, skirt panels, bust) that the studio never moved, so her hair and
skirt were rigid through spins, jumps and walks. Each chain here is a damped spring driven by how its anchor (her
head, hips or chest) speeds up, turns and spins: it lags, swings and settles - what VRoid's own spring bones do in
games. Keyed every frame by VRoidRig.write, in the parent's frame (a rotation added on top of the posed parent)."""
import math

from mathutils import Euler, Vector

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


class Springs:
    def __init__(self, arm, anchors, fps):
        """anchors = {"head": bone name, "hips": ..., "chest": ...}; chains are found from the J_Sec_* roots."""
        self.dt, self.chains, self.prev = 1.0 / fps, [], None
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
            length = sum((k.bone.tail_local - k.bone.head_local).length for k, _, _ in chain) or 0.1
            self.chains.append({"g": g, "bones": chain, "rel": rel, "len": length,
                                "x": Vector((0, 0, 0)), "v": Vector((0, 0, 0))})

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
                pb.keyframe_insert("rotation_quaternion", frame=fr)
        self.prev = (pos, p1, ang, a1)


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
