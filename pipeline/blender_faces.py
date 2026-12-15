"""Where every face is on screen, for text that must never cover one (sentence_text): written into each shot of
timing.json as "face": {who: [[frame in the shot, left, hair/ear top, forehead top, right, chin], ...]}, shares of the
frame, y from the top. Measured on every render: the sentence text can be switched on later without a new one."""
import math

SIDES = [(math.cos(a), math.sin(a)) for a in (k * math.pi / 8 for k in range(16))]


def _outline(points, Vector):
    """The points that can be on the outline from some side - a face mesh has thousands."""
    dirs = [Vector((x * math.cos(t), y * math.cos(t), math.sin(t))) for t in (-1.2, -0.7, -0.3, 0, 0.3, 0.7, 1.2)
            for x, y in SIDES] + [Vector((0, 0, 1)), Vector((0, 0, -1))]
    return list({tuple(max(points, key=d.dot)) for d in dirs})


def _ball(x, y, z, r, up):
    """A head without a face mesh: a ball, and the top of its hair `up` above its middle."""
    ring = [(x + r * a, y, z + r * b) for a, b in SIDES] + [(x, y - r, z)]
    return ring, [(x, y, z + up)]


def _points(rig, B):
    """(a function giving the head's matrix this frame, face points, hair / ear points) of a character's rig."""
    arm = getattr(rig, "arm", None)
    if arm is None:                                    # the studio body: a big round head on its neck
        return (lambda: rig.neck.matrix_world), *_ball(0, 0, 0.27, 0.27, 0.7 if rig.ears else 0.33)
    bone = arm.pose.bones[B.B_HEAD]
    rest, inv = bone.bone.matrix_local.inverted(), arm.matrix_world.inverted()
    at = lambda: arm.matrix_world @ bone.matrix @ rest                                           # noqa: E731
    head = bone.bone.head_local
    meshes = [(o, inv @ o.matrix_world) for o in arm.children if o.type == "MESH"]
    top = max((mw @ v.co for o, mw in meshes for v in o.data.vertices), key=lambda p: p.z)
    if rig.face is None:
        return at, *_ball(head.x, head.y, head.z + 0.08, 0.11, top.z - head.z - 0.08)
    mw = inv @ rig.face.matrix_world
    face = _outline([mw @ v.co for v in rig.face.data.vertices], B.Vector)
    return at, face, [(2 * head.x - top.x, top.y, top.z), tuple(top)]                            # both ears


def _imported(root, h):
    """A person played by an imported model moves as a whole: its head is the top fifth."""
    return (lambda: root.matrix_world), *_ball(0, 0, h * 0.89, h * 0.11, h * 0.11)


def measure(B, shot_cams, shot_info, models):
    """models: {who: (root, height)} - people played by an imported model."""
    from bpy_extras.object_utils import world_to_camera_view
    people = {w: _points(t["rig"], B) for w, t in [*B.TRACKS.items(), *B.CAST_TRACKS.items()]
              if w not in models and hasattr(t.get("rig"), "root")}
    people.update({w: _imported(*m) for w, m in models.items()})
    step = max(1, round(B.FPS / 12))
    for cam, f0, f1 in shot_cams:
        info = next((s for s in shot_info if s["f0"] == f0), None)
        if info is None:
            continue
        info["face"] = found = {}
        for fr in sorted({*range(f0, f1 + 1, step), f1}):
            B.scene.frame_set(fr)
            for who, (at, face, hair) in people.items():
                m = at()
                see = lambda pts: [world_to_camera_view(B.scene, cam, m @ B.Vector(p)) for p in pts]   # noqa: E731
                f = see(face)
                if min(p.z for p in f) <= 0.02:                                                   # behind the camera
                    continue
                l, r = min(p.x for p in f), max(p.x for p in f)
                top, chin = 1 - max(p.y for p in f), 1 - min(p.y for p in f)
                if chin - top < 0.008 or r < 0 or l > 1 or chin < 0 or top > 1:       # hidden (shrunk to nothing), off screen
                    continue
                hair_top = min(top, 1 - max(p.y for p in see(hair)))
                found.setdefault(who, []).append([fr - f0, *(round(v, 4) for v in (l, hair_top, top, r, chin))])
    B.scene.frame_set(1)
