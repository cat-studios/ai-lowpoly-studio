"""No camera looks up a skirt: how steeply one may look up at a hem, and the cameras of a built scene lifted until none does.

TILT_DEG and NEAR are the only place the limit stands. No Blender up here, so everything can import it: tests, the 3D view's sum.
"""
import math

TILT_DEG = 8              # degrees a camera may look up at a hem, at the most
NEAR = 0.2                # m: a hem stands out this far towards the camera
TILT = math.tan(math.radians(TILT_DEG))
HIGHEST = 1.1             # m at a camera scale of 1: no standing character's hem is higher (the shortest skirt on the base models)
LOWER = 0.73              # somebody without a skeleton: a hem is this share of the way up to the point body cameras look at
SECTORS, EDGE = 12, 0.012       # round her: a coat may be longer behind than the skirt in front; m: what still counts as the hem
ROOM = 0.15               # m: how much higher a step or a puff may take it between the frames looked at first
UNSEEN = 1.2              # m: somebody who is in none of those


def least(at, hem):
    """How high a camera at `at` has to be for somebody's hem = (x, y, height)."""
    return hem[2] - max(0.05, math.hypot(at[0] - hem[0], at[1] - hem[1]) - NEAR) * TILT


def floor(path, hems, looks):
    """How high a camera has to be in each frame of its shot: one height, so that it stays as calm as it was, but never above what it looks at
    (a fall: it goes down with her). path = where it is, frame by frame, hems = everybody's in its picture, looks = the heights it looks at."""
    need = [min(max((least(at, h) for h in hs), default=-math.inf), look) for at, hs, look in zip(path, hems, looks)]
    return [min(max(need), look) for look in looks]


# ---------------------------------------------------------------------------- in Blender
def _cloth(rig):
    """[(mesh, [numbers of the hem's points, one list for each way round her])], from the model as it was sewn."""
    out, mid = [], rig.pb["hips"].bone.head_local
    for o in rig.arm.children_recursive:
        skirt = {g.index for g in o.vertex_groups if "Skirt" in g.name or "TopsUpperLeg" in g.name} if o.type == "MESH" else ()
        ways = {}
        for v in o.data.vertices if skirt else ():
            if sum(g.weight for g in v.groups if g.group in skirt) > 0.3:
                way = math.atan2(v.co.x - mid.x, v.co.y - mid.y) / math.tau * SECTORS
                ways.setdefault(round(way) % SECTORS, []).append((v.co.z, v.index))
        if ways:
            out.append((o, [[i for z, i in w if z < min(w)[0] + EDGE] for w in ways.values()]))
    return out


def _hem(rig, cloth, now):
    """(x, y, height) of somebody's hem in this frame, None = they aren't here. Without a skirt: half way between hips and knee, which is where the
    shortest ones end."""
    import numpy as np
    root = rig.aim_body.parent.evaluated_get(now).matrix_world
    if root.to_scale().x < 0.01 or root.translation.z < -10:
        return None
    if getattr(rig, "pb", None):
        arm = rig.arm.evaluated_get(now)
        at = lambda k: arm.matrix_world @ arm.pose.bones[rig.pb[k].name].head        # noqa: E731
        hips, tops = at("hips"), []
        for o, ways in cloth:
            o = o.evaluated_get(now)
            co = np.empty(len(o.data.vertices) * 3, "f4")
            o.data.vertices.foreach_get("co", co)
            up = co.reshape(-1, 3) @ np.array(o.matrix_world)[2, :3] + o.matrix_world[2][3]
            tops += [float(up[w].min()) for w in ways]
        return hips.x, hips.y, max(tops or [(hips.z + at("knee" + s).z) / 2 for s in "LR"])
    if getattr(rig, "torso", None):                       # a drawn body: its skirt ends 0.24 m below the hips
        p = rig.torso.evaluated_get(now).matrix_world
        p = p.translation - 0.24 * p.col[2].to_3d()
        return tuple(p)
    p = rig.aim_body.evaluated_get(now).matrix_world.translation
    return p.x, p.y, root.translation.z + LOWER * (p.z - root.translation.z)


def lift(B):
    """Every camera of the scene, once all their ways are known. One that is high enough is left exactly where it is."""
    import blender_cast
    from mathutils import Vector
    people = [(t, t["rig"]) for t in (*B.TRACKS.values(), *B.CAST_TRACKS.values(), *blender_cast.SILENT.values())]
    cloth = {id(rig): _cloth(rig) if getattr(rig, "pb", None) else [] for _, rig in people}
    was = B.scene.frame_current

    def look(cam, fr):
        """(everybody's hem, None for who isn't here; what the camera looks at)"""
        B.scene.frame_set(fr)
        now = B.bpy.context.evaluated_depsgraph_get()
        at = next(c.target for c in cam.constraints if c.target).evaluated_get(now).matrix_world.translation.copy()
        return [_hem(rig, cloth[id(rig)], now) for _, rig in people], at

    def blocked(p, at):
        return B._wall_k([(Vector(), Vector((at.x, at.y, 0.0)), None)], p - Vector((at.x, at.y, 0.0)))
    for cam, f0, f1 in B.SHOT_CAMS:
        frames = range(f0, f1 + 1)
        path = [B.CAM_POS[fr].copy() for fr in frames]
        # three looks first: most cameras are far too high for it, and every frame costs time
        some = [(fr, look(cam, fr)[0]) for fr in (f0, (f0 + f1) // 2, f1)]
        above = [max((hs[k][2] - t["loc"][fr].z for fr, hs in some if hs[k]), default=UNSEEN) + ROOM for k, (t, _) in enumerate(people)]
        if all(p.z >= least(p, (at.x, at.y, at.z + up)) for (t, _), up in zip(people, above) for fr, p in zip(frames, path) for at in [t["loc"][fr]] if at.z > -10):
            continue
        seen = [look(cam, fr) for fr in frames]
        aims = [at for _, at in seen]
        hems = [[h for h in hs if h and B.in_frame(Vector((*h[:2], 0.0)), Vector((at.x, at.y, 0.0)), Vector((p.x - at.x, p.y - at.y, 0.0)), cam.data.lens)]
                for (hs, at), p in zip(seen, path)]
        new = [p.copy() for p in path]
        for _ in range(4):
            for p, low in zip(new, floor(new, hems, [at.z for at in aims])):
                p.z = max(p.z, low)
            # higher up there may be a wall where there was none: in front of it then, and higher again
            share = min((blocked(q, at) for p, q, at in zip(path, new, aims) if p != q and blocked(p, at) > 0.999), default=1.0) if B.MAP_BVH else 1.0
            if share > 0.999:
                break
            for p, at in zip(new, aims):
                p.xy = at.xy + (p.xy - at.xy) * share
        if new == path:
            continue
        print(f"[cam] {cam.name}: {max(q.z - p.z for p, q in zip(path, new)) * 100:.0f} cm higher, or it would look up a skirt")
        if any(p.z < least(p, h) - 1e-4 for p, hs in zip(new, hems) for h in hs):
            print(f"[cam] {cam.name}: somebody's hem is above what it looks at: it can't go high enough")
        keyed = cam.animation_data or any(p != new[0] for p in new)       # (a camera that follows somebody who stands still has keys too)
        for fr, p in zip(frames, new):
            B.CAM_POS[fr] = cam.location = p
            if keyed:
                cam.keyframe_insert("location", frame=fr)
    B.scene.frame_set(was)


if __name__ == "__main__":        # blender -b --factory-startup --python-exit-code 1 --python pipeline/blender_hems.py
    import sys
    import types
    from pathlib import Path

    import bpy
    from mathutils import Vector
    sys.path.insert(0, str(Path(__file__).parent))
    sys.modules["blender_cast"] = types.SimpleNamespace(SILENT={})

    def thing(name, parent=None, at=(0, 0, 0)):
        o = bpy.data.objects.new(name, None)
        bpy.context.collection.objects.link(o)
        o.parent, o.location = parent, at
        return o
    root = thing("root")                       # she stands, her hem at 0.8 m, and falls at frame 36
    who = types.SimpleNamespace(aim_body=thing("body", root, (0, 0, 1)), torso=thing("torso", root, (0, 0, 1.04)))
    for f in range(1, 46):
        root.location.z = 0 if f < 36 else -0.9
        root.keyframe_insert("location", frame=f)

    def filmed(z, f0, f1, keyed):
        cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
        bpy.context.collection.objects.link(cam)
        cam.location = (0, -2, z)
        for f in range(f0, f1 + 1) if keyed else ():
            cam.keyframe_insert("location", frame=f)
        con = cam.constraints.new("TRACK_TO")
        con.target = thing("aim", root, (0, 0, 1.1))
        return cam, f0, f1
    cams = [filmed(0.3, 1, 10, False), filmed(0.3, 11, 20, True), filmed(1.0, 21, 25, False), filmed(0.3, 26, 45, False)]       # still, following, high, a fall
    lift(types.SimpleNamespace(bpy=bpy, scene=bpy.context.scene, TRACKS={"her": {"rig": who, "loc": {f: Vector((0, 0, 0)) for f in range(1, 46)}}}, CAST_TRACKS={},
                               SHOT_CAMS=cams, CAM_POS={f: Vector((0, -2, 1.0 if 20 < f < 26 else 0.3)) for f in range(1, 46)}, MAP_BVH=None, in_frame=lambda *a: True))

    def high(k, f):
        bpy.context.scene.frame_set(f)
        return round(cams[k][0].matrix_world.translation.z, 4)
    want = round(least((0, -2), (0, 0, 0.8)), 4)
    got = [high(0, 1), high(0, 10), high(1, 11), high(1, 20), high(3, 26), high(3, 35), high(3, 45), high(2, 23)]
    assert got == [want] * 6 + [0.3, 1.0], (want, got)
    print("hems ok", got)
