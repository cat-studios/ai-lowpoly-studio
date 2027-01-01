"""No camera looks up a skirt: how steeply one may look up at a hem, and the cameras of a built scene lifted until none does.

TILT_DEG and NEAR are the only place the limit stands. No Blender up here, so everything can import it: tests, the 3D view's sum.
"""
import math

TILT_DEG = 8              # degrees a camera may look up at a hem, at the most
NEAR = 0.2                # m: a hem stands out this far towards the camera
TILT = math.tan(math.radians(TILT_DEG))
HIGHEST = 1.1             # m at a camera scale of 1: no standing character's hem is higher (the shortest skirt on the base models)
LOWER = 0.73              # somebody without a skeleton: a hem is this share of the way up to the point body cameras look at
WAYS = 72                 # round her: a coat may be longer behind than the skirt in front, and a lifted leg takes one side of it up
EDGE = 0.005              # m: what still counts as the edge in each of them
ROOM = 0.15               # m: how much higher a step or a puff may take it between the frames looked at first
WIDE = 0.3                # m: a skirt and a bit, from somebody's middle
ABOVE = 0.1               # of the way to somebody: how far over the picture's edge still counts as in it (the lens may be shifted)
UNSEEN = 1.2              # m: somebody who is in none of those
FULL = 0.8                # of the picture's height is for the people in it, when a camera had to go above what it looked at
FREE_AIMS = ("both", "focus", "beside", "duo")        # what a camera looks at when it films several: a point of its own between them


def least(at, hem):
    """How high a camera at `at` has to be for a hem = (x, y, height): somebody's middle, or a point of the cloth itself with a 0 behind it
    (how much nearer than that it stands out)."""
    return hem[2] - max(0.05, math.hypot(at[0] - hem[0], at[1] - hem[1]) - (hem[3] if len(hem) > 3 else NEAR)) * TILT


def floor(path, hems, looks):
    """How high a camera has to be in each frame of its shot: one height, so that it stays as calm as it was. path = where it is, frame by frame,
    hems = everybody's in its picture, looks = the heights it looks at. It goes down with somebody who falls (never above what it looks at then),
    but somebody who floats over the one it looks at takes it up there."""
    need = [max((least(at, h) for h in hs), default=-math.inf) for at, hs in zip(path, hems)]
    above = max((n for n, look in zip(need, looks) if n > look), default=-math.inf)
    return [min(max(need), max(look, above)) for look in looks]


def spot(q, z, p, look):
    """Where (q's x and y, height z) is for a camera at p that looks at `look`: metres to the side, metres up, metres along the lens."""
    fx, fy, fz = (look[i] - p[i] for i in range(3))
    flat, far = math.hypot(fx, fy) or 1e-6, math.sqrt(fx * fx + fy * fy + fz * fz) or 1e-6
    ahead = ((q[0] - p[0]) * fx + (q[1] - p[1]) * fy) / flat
    return abs((q[0] - p[0]) * fy - (q[1] - p[1]) * fx) / flat, ((z - p[2]) * flat - ahead * fz) / far, (ahead * flat + (z - p[2]) * fz) / far


def pictured(q, feet, p, look, lens, size=1.0, several=False):
    """Is somebody = (x, y, top of the head, hips), from the hips down, in the picture of a camera at p that looks at `look`? Their skirt is WIDE m to
    both sides (size: a giant's). Somebody who floats over the picture isn't - but a camera that films several should show them, so it counts them."""
    for z in (feet, (feet + q[3]) / 2, q[3]):
        aside, up, deep = spot(q, z, p, look)
        if several:
            deep = max(deep, spot(q, p[2], p, (*look[:2], p[2]))[2])
        if deep > 0 and aside - WIDE * size < deep * 10.125 / lens and (several or up < (18 / lens + ABOVE) * deep):
            return True
    return False


def face(q, p, look, lens):
    """Is their head in the picture?"""
    aside, up, deep = spot(q, q[2] - 0.2, p, look)
    return deep > 0 and aside < deep * 10.125 / lens and abs(up) < deep * 18 / lens


def over(path, hems):
    """How many degrees a camera looks up at a hem in its worst frame, -90 = nobody is there."""
    return max((math.degrees(math.atan2(h[2] - p[2], max(0.05, math.hypot(p[0] - h[0], p[1] - h[1]) - (h[3] if len(h) > 3 else NEAR))))
                for p, hs in zip(path, hems) for h in hs), default=-90.0)


def between(path, folk, looks):
    """The height to look at so that everybody's head and hips are in the picture, and how much of a straight view they take up (radians).
    folk = [(x, y, top of the head, hips)] in each frame, looks = [(x, y)] it looks at."""
    ways = [(math.atan2(top - p[2], far), math.atan2(hips - p[2], far)) for p, fs in zip(path, folk) for x, y, top, hips in fs
            for far in [max(0.3, math.hypot(p[0] - x, p[1] - y))]]
    hi, lo = max(w[0] for w in ways), min(w[1] for w in ways)
    return sum(p[2] + math.hypot(p[0] - x, p[1] - y) * math.tan((hi + lo) / 2) for p, (x, y, *_) in zip(path, looks)) / len(path), hi - lo


# ---------------------------------------------------------------------------- in Blender
class Edge:
    """The edge of somebody's skirt (or a coat's tail), from the model as it was sewn: all its points and what each hangs on. Worked out from
    the bones, so that the meshes can stay out of it (a frame with them costs ten times as much). hips = that bone's name."""

    def __init__(self, arm, hips):
        import numpy as np
        mid, ways = arm.data.bones[hips].head_local, {}
        for o in arm.children_recursive:
            names = {g.index: g.name for g in o.vertex_groups} if o.type == "MESH" else {}
            skirt = {i for i, n in names.items() if "Skirt" in n or "TopsUpperLeg" in n}
            to = arm.matrix_world.inverted() @ o.matrix_world if skirt else None
            for v in o.data.vertices if skirt else ():
                if sum(g.weight for g in v.groups if g.group in skirt) > 0.3:
                    way = round(math.atan2(v.co.x - mid.x, v.co.y - mid.y) / math.tau * WAYS) % WAYS
                    ways.setdefault(way, []).append((v.co.z, to @ v.co, [(names[g.group], g.weight) for g in v.groups if names[g.group] in arm.pose.bones]))
        points = [(co, on) for vs in ways.values() for z, co, on in vs if z < min(v[0] for v in vs) + EDGE]         # [] = no skirt
        self.bones = sorted({n for _, on in points for n, _ in on})
        self.share, self.co = np.zeros((len(points), len(self.bones))), np.array([(*co, 1.0) for co, _ in points])
        for k, (_, on) in enumerate(points):
            for n, x in on:
                self.share[k, self.bones.index(n)] = x / sum(y for _, y in on)
        self.rest = np.array([arm.data.bones[n].matrix_local.inverted() for n in self.bones])
        self.stands = max((co.z for co, _ in points), default=0.0)           # how high it is when they just stand

    def now(self, arm):
        """[(x, y, height, 0)] of every point of the edge in the frame `arm` (evaluated) is at, [] = no skirt: the hem is as high as the highest."""
        import numpy as np
        if not self.bones:
            return []
        moved = np.array(arm.matrix_world) @ np.array([arm.pose.bones[n].matrix for n in self.bones]) @ self.rest
        return [(x, y, z, 0.0) for x, y, z, _ in np.einsum("pb,bij,pj->pi", self.share, moved, self.co).tolist()]


class Person:
    """Somebody's hem, head and hips, frame by frame."""

    def __init__(self, track):
        self.loc, self.rig = track["loc"], track["rig"]
        self.edge = Edge(self.rig.arm, self.rig.pb["hips"].name) if getattr(self.rig, "pb", None) else None

    def now(self, scene):
        """(hems, (x, y, top of the head, hips), the highest hem over where they stand, size, feet) in this frame, None = they aren't
        here. Without a skirt: half way between hips and knee, which is where the shortest ones end."""
        rig = self.rig
        root = rig.aim_body.parent.evaluated_get(scene).matrix_world
        size = root.to_scale().x
        if size < 0.01 or root.translation.z < -10:
            return None
        body, head = rig.aim_body.evaluated_get(scene).matrix_world.translation, getattr(rig, "aim_head", None)
        top = head.evaluated_get(scene).matrix_world.translation.z + 0.25 * size if head else body.z + 0.9 * (body.z - root.translation.z)
        if self.edge:
            arm = rig.arm.evaluated_get(scene)
            hips, *knees = [arm.matrix_world @ arm.pose.bones[rig.pb[k].name].head for k in ("hips", "kneeL", "kneeR")]
            hems = self.edge.now(arm)
            hems.append((hips.x, hips.y, max(h[2] for h in hems)) if hems else (hips.x, hips.y, (hips.z + max(k.z for k in knees)) / 2, NEAR * max(1.0, size)))
        elif getattr(rig, "torso", None):                       # a drawn body: its skirt is a cone, 0.24 m below the hips and 0.32 m wide there
            m = rig.torso.evaluated_get(scene).matrix_world
            hems = [(*(m.translation - 0.24 * m.col[2].to_3d()), 0.32 * size)]
        else:
            hems = [(body.x, body.y, root.translation.z + LOWER * (body.z - root.translation.z), NEAR * max(1.0, size))]
        return hems, (body.x, body.y, top, body.z), max(max(h[2] for h in hems) - root.translation.z, self.edge.stands * size if self.edge else 0.0), max(1.0, size), root.translation.z


def lift(B):
    """Every camera of the scene, once all their ways are known. One that is high enough is left exactly where it is."""
    import blender_cast
    from mathutils import Vector
    people = [Person(t) for t in (*B.TRACKS.values(), *B.CAST_TRACKS.values(), *blender_cast.SILENT.values())]
    was, hidden = B.scene.frame_current, [o for o in B.scene.objects if o.type == "MESH" and not o.hide_viewport]
    for o in hidden:                                            # (not worked out in the frames looked at)
        o.hide_viewport = True
    try:
        for cam, f0, f1 in B.SHOT_CAMS:
            _lift(B, Vector, people, cam, range(f0, f1 + 1))
    finally:
        for o in hidden:
            o.hide_viewport = False
        B.scene.frame_set(was)


def _lift(B, Vector, people, cam, frames):
    aim = next(c.target for c in cam.constraints if c.target)
    several = aim.name.startswith(FREE_AIMS)
    path, seen = [B.CAM_POS[fr].copy() for fr in frames], {}

    def look(k):
        """({number of the person: their now()}, what the camera looks at) in the shot's frame k"""
        if k not in seen:
            B.scene.frame_set(frames[k])
            scene = B.bpy.context.evaluated_depsgraph_get()
            here = {i: n for i, p in enumerate(people) for n in [p.now(scene)] if n}
            seen[k] = here, aim.evaluated_get(scene).matrix_world.translation.copy()
        return seen[k]

    def picture(k, p):
        """Who of them is in the picture from p. (One that films several is for everybody in its width: it looks up at them if it has to.)"""
        here, at = look(k)
        return [n for n in here.values() if pictured(n[1], n[4], p, at, cam.data.lens, n[3], several)]

    def free(p, at):
        return B._wall_k([(Vector(), Vector((at.x, at.y, 0.0)), None)], p - Vector((at.x, at.y, 0.0)))
    # three looks first: most cameras are far too high for everybody, and every frame costs time. Then only the frames in which one could be too low
    some = [look(k)[0] for k in {0, len(path) // 2, len(path) - 1}]
    above = [max((here[i][2] for here in some if i in here), default=UNSEEN) + ROOM for i in range(len(people))]
    close = [k for k, (fr, p) in enumerate(zip(frames, path)) if any(
        at.z > -10 and p.z < least(p, (at.x, at.y, at.z + up)) for q, up in zip(people, above) for at in [q.loc[fr]])]
    if all(p.z >= least(p, h) for k in close for p in [path[k]] for n in picture(k, p) for h in n[0]):
        return
    aims, new, hems = [look(k)[1] for k in range(len(path))], [p.copy() for p in path], []

    def up():
        hems[:] = [[h for n in picture(k, p) for h in n[0]] for k, p in enumerate(new)]
        for p, low in zip(new, floor(new, hems, [at.z for at in aims])):
            p.z = max(p.z, low)

    def nearer(share):
        for p, at in zip(new, aims):
            p.xy = at.xy + (p.xy - at.xy) * share
    for _ in range(4):
        up()
        # higher up there may be a wall where there was none: in front of it then, and higher again
        share = min((free(q, at) for p, q, at in zip(path, new, aims) if p != q and free(p, at) > 0.999), default=1.0) if B.MAP_BVH else 1.0
        if share > 0.999:
            break
        nearer(share)
    up()                                                        # (a wall never keeps it down)
    faces = lambda ps: [sum(face(h[i][1], p, at, cam.data.lens) for p, at, (h, _) in zip(ps, aims, map(look, range(len(ps)))) if i in h) for i in range(len(people))]        # noqa: E731
    lost = [] if several else [i for i, (a, b) in enumerate(zip(faces(path), faces(new))) if a > len(path) / 2 > b]
    if lost:                                                    # it filmed somebody in the air too, and looks down past them now: a shot of both
        there = [h[i][1] for k in range(len(path)) for h in [look(k)[0]] for i in lost if i in h]
        mid = [(sum(q[i] for q in there) / len(there) + sum(at[i] for at in aims) / len(aims)) / 2 for i in (0, 1)]
        aim, several = B.empty(f"both_{cam.name}", None, (*mid, sum(at.z for at in aims) / len(aims))), True
        for c in cam.constraints:
            c.target = aim
        aims[:] = [aim.location.copy() for _ in aims]
        for k in seen:
            seen[k] = seen[k][0], aim.location.copy()
        up()
    if several and any(p.z > at.z + 1e-6 and p.z > q.z for p, q, at in zip(new, path, aims)):
        # somebody floats over the others: it looks between them now, from further back when they don't fit
        for _ in range(6):
            z, tall = between(new, [[n[1] for n in picture(k, p)] for k, p in enumerate(new)], aims)
            if tall < FULL * 2 * math.atan(18 / cam.data.lens) or B.MAP_BVH and min(free(at + (p - at) * 1.1, at) for p, at in zip(new, aims)) < 0.999:
                break
            nearer(1.1)
            up()
        aim.delta_location.z += z - sum(at.z for at in aims) / len(aims)
    print(f"[cam] {cam.name}: {max(q.z - p.z for p, q in zip(path, new)) * 100:.0f} cm higher, or it would look up a skirt")
    worst = over(new, hems)
    if worst > TILT_DEG + 0.01:
        print(f"[cam] {cam.name}: STILL looks {worst:.1f} degrees up at a hem")
    keyed = cam.animation_data or any(p != new[0] for p in new)       # (a camera that follows somebody who stands still has keys too)
    for fr, p in zip(frames, new):
        B.CAM_POS[fr] = cam.location = p
        if keyed:
            cam.keyframe_insert("location", frame=fr)
