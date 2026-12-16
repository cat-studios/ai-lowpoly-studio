"""Where every face is on screen, for text that must never cover one (sentence_text): written into each shot of
timing.json as "face": {who: [[frame in the shot, left, hair/ear top, forehead top, right, chin], ...]}, shares of the
frame, y from the top. Measured on every render: the sentence text can be switched on later without a new one."""
import math
import re

SIDES = [(math.cos(a), math.sin(a)) for a in (k * math.pi / 8 for k in range(16))]

HEAD = re.compile(r"(?<![a-z])head(?![a-z])", re.I)
TOP_PART = (0.36, 0.7)  # the head's share of an imported person's height (least, most) when the model doesn't say where it is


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


def _under(o, root):
    """o's matrix seen from root - by hand: a guest not on yet is shrunk to 0, so its matrix_world can't be inverted."""
    m = o.matrix_parent_inverse @ o.matrix_basis
    while o.parent is not None and o.parent != root:
        o = o.parent
        m = o.matrix_parent_inverse @ o.matrix_basis @ m
    return m


def _neck(points):
    """How high up the head ends at the latest, from a whole model's (x, z) points."""
    top = max(z for _, z in points)
    tall = max(1e-6, top - min(z for _, z in points))
    crown = [x for x, z in points if z >= top - 0.18 * tall]
    wide = 1.3 * (max(crown) - min(crown)) / tall              # a wide crown = a big head: blocky people are half head
    return top - min(TOP_PART[1], max(TOP_PART[0], wide)) * tall


def _imported(root, B):
    """A person played by an imported model: all that hangs on its head bone, else its head mesh, else its top part.
    Hats, horns and snouts count - too much is better than words over the eyes."""
    inside = root.children_recursive
    meshes = [o for o in inside if o.type == "MESH" and len(o.data.vertices)]
    for arm in (o for o in inside if o.type == "ARMATURE"):
        bones = [b for b in arm.data.bones if HEAD.search(b.name)]
        if not bones:
            continue
        head = min(bones, key=lambda b: len(b.parent_recursive))
        names, inv = {head.name, *(b.name for b in head.children_recursive)}, _under(arm, root).inverted()
        pts = []
        for o in meshes:
            mine = {g.index for g in o.vertex_groups if g.name in names}
            mw = inv @ _under(o, root)
            pts += [mw @ v.co for v in o.data.vertices if v.groups
                    and max(v.groups, key=lambda g: g.weight).group in mine]
        if pts:
            bone, rest = arm.pose.bones[head.name], head.matrix_local.inverted()
            pts = _outline(pts, B.Vector)
            return (lambda: arm.matrix_world @ bone.matrix @ rest), pts, pts
    pts = [_under(o, root) @ v.co for o in meshes if HEAD.search(o.name) for v in o.data.vertices]
    if not pts:
        pts = [_under(o, root) @ v.co for o in meshes for v in o.data.vertices]
        cut = _neck([(p.x, p.z) for p in pts])
        pts = [p for p in pts if p.z >= cut]
        pts += [B.Vector((p.x, p.y, cut)) for p in map(B.Vector, _outline(pts, B.Vector))]
    pts = _outline(pts, B.Vector)
    return (lambda: root.matrix_world), pts, pts


def _growing(sizes):
    """How many of a shot's first samples show someone still growing in (under 90 % of the size they grow to)."""
    on = next((i for i, s in enumerate(sizes) if s > 0.02 * max(sizes)), 0)
    peak = next((i for i in range(on, len(sizes) - 1) if sizes[i + 1] <= sizes[i] * 1.02), len(sizes) - 1)
    if on == 0 and sizes[0] >= 0.5 * sizes[peak]:                  # there from the start
        return 0
    return next(i for i in range(on, peak + 1) if sizes[i] >= 0.9 * sizes[peak])


def measure(B, shot_cams, shot_info, models):
    """models: {who: root} - people played by an imported model. Gives {shot's first frame: {who: farthest from the lens}}."""
    from bpy_extras.object_utils import world_to_camera_view
    people = {w: _points(t["rig"], B) for w, t in [*B.TRACKS.items(), *B.CAST_TRACKS.items()]
              if w not in models and hasattr(t.get("rig"), "root")}
    people.update({w: _imported(root, B) for w, root in models.items()})
    step, depths = max(1, round(B.FPS / 12)), {}
    for cam, f0, f1 in shot_cams:
        info = next((s for s in shot_info if s["f0"] == f0), None)
        if info is None:
            continue
        found, sizes = {}, {}
        for fr in sorted({*range(f0, f1 + 1, step), f1}):
            B.scene.frame_set(fr)
            for who, (at, face, hair) in people.items():
                m = at()
                sizes.setdefault(who, []).append((fr - f0, m.to_scale().z))
                see = lambda pts: [world_to_camera_view(B.scene, cam, m @ B.Vector(p)) for p in pts]   # noqa: E731
                f = see(face)
                if min(p.z for p in f) <= 0.02:                                                   # behind the camera
                    continue
                l, r = min(p.x for p in f), max(p.x for p in f)
                top, chin = 1 - max(p.y for p in f), 1 - min(p.y for p in f)
                if chin - top < 0.008 or r < 0 or l > 1 or chin < 0 or top > 1:       # hidden (shrunk to nothing), off screen
                    continue
                far = depths.setdefault(f0, {})
                far[who] = max(far.get(who, 0), *(p.z for p in f))
                hair_top = min(top, 1 - max(p.y for p in see(hair)))
                found.setdefault(who, []).append([fr - f0, *(round(v, 4) for v in (l, hair_top, top, r, chin))])
        info["face"] = {}
        for who, got in found.items():                  # a guest popping up is no face yet: text dodged a dot at their feet
            ready = sizes[who][_growing([s for _, s in sizes[who]])][0]
            info["face"].update({who: [g for g in got if g[0] >= ready]})
    B.scene.frame_set(1)
    return depths
