"""
Inside Blender: one shot of a built scene, read out for the 3D view (web/js/shot3d.js). Started by shot_export.py:

    blender -b --factory-startup scene.blend --python shot_read.py -- <first frame> <frames> <number of its camera> <out folder> [--truth]

shot.bin = the shapes once, and where everything is at every frame, in Blender's own numbers (metres, z up); shot.json =
what is what. Nothing is worked out a second time in the browser: a glTF file loses what is hidden, the camera's lens
shift and slanted parts, and silently drops people who stand still. The read-out is checked here against Blender's own
points before it's used: what doesn't fit is named in "wrong", and the page says so instead of showing it.
(Not called blender_*: those files are part of every video's picture key.)
"""
import json
import math
import os
import random
import re
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import byhand  # noqa: E402

from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

BIG_TEXTURE = 512         # px: a bigger one is thinned out, the videos are small too
OFF = 2.0                 # px of a 1080 x 1920 picture: a point further off than this is wrong

args = sys.argv[sys.argv.index("--") + 1:]
F0, N, CAM, OUT = int(args[0]), int(args[1]), args[2], args[3]
scene = bpy.context.scene
cam = next(o for o in scene.objects if o.type == "CAMERA" and o.name.startswith(f"cam{CAM}_"))
scene.camera = cam
scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = 1080, 1920, 100

parts, blob, at = {}, [], 0


def keep(name, a):
    """An array into the file, by name: [offset in bytes, its shape, its type]."""
    global at
    a = np.ascontiguousarray(a)
    parts[name] = [at, list(a.shape), f"{a.dtype.kind}{a.dtype.itemsize}"]
    raw = a.tobytes()
    raw += bytes(-len(raw) % 4)
    blob.append(raw)
    at += len(raw)


def flat(m):
    return [x for row in m[:3] for x in row]


# ---- which things, and what moves them
def armature_of(o):
    mods = [m for m in o.modifiers if m.show_render]
    return mods[0].object if len(mods) == 1 and mods[0].type == "ARMATURE" and mods[0].object else None


def bends(o):
    """Its points are moved by a skeleton or by shape keys only: read at rest, bent in the browser."""
    keys = o.type == "MESH" and o.data.shape_keys
    return o.type == "MESH" and (armature_of(o) is not None or bool(keys and keys.use_relative and not o.modifiers))


def drawn(layer):
    """Objects a render draws by their collection (an import's helper shapes lie in one that is left out)."""
    if layer.exclude or layer.collection.hide_render:
        return set()
    return {o.name for o in layer.collection.objects}.union(*(drawn(c) for c in layer.children))


DRAWN = drawn(bpy.context.view_layer.layer_collection)
objs = [o for o in scene.objects if o.type in ("MESH", "FONT", "CURVE", "SURFACE", "META") and o.name in DRAWN and o.visible_camera]
rigs = list(dict.fromkeys(armature_of(o) for o in objs if bends(o) and armature_of(o)))
keyed = [o for o in objs if bends(o) and o.data.shape_keys]
# (a place's fill and rim light fall on the characters alone, which three.js can't do: left out)
lamps = [o for o in scene.objects if o.type == "LIGHT" and o.name in DRAWN and not o.hide_render and not o.light_linking.receiver_collection]
aim = next((c.target for c in cam.constraints if c.type in ("TRACK_TO", "DAMPED_TRACK") and c.target), None)


PEOPLE = byhand.people_below(rigs)
PEOPLE += byhand.plain_people(scene.objects, PEOPLE)

# who and what can be moved by hand (blender_build: byhand.tag), what belongs to each, and what hangs on which joint
WHO = [(o, json.loads(o["hand"])) for o in scene.objects if o.get("hand")]
NAMES = [x["who"] for _, x in WHO]
JOINTS = ("legL", "kneeL", "footL", "legR", "kneeR", "footR", "armL", "armR")


def whose(o):
    while o and not o.get("hand"):
        o = o.parent
    return NAMES.index(json.loads(o["hand"])["who"]) if o else -1


def joint(o, names, up=lambda x: x.parent):
    """Which joint a bone or a part of a drawn body hangs on: 0 = none, else its place in JOINTS + 1."""
    while o:
        if o.name in names:
            return names.index(o.name) + 1
        o = up(o)
    return 0


def turns_to_camera(o):
    """What always faces the camera (a name tag, a drawn picture): itself or what it hangs on."""
    while o and not o.get("billboard"):
        o = o.parent
    return o


rig_of = {}                # who -> their skeleton
for i, r in enumerate(rigs):
    if whose(r) >= 0:
        rig_of.setdefault(whose(r), r)


def root_of(p):
    """The object somebody of PEOPLE hangs on."""
    return p.root if isinstance(p, byhand.Plain) else p[0]


def under(o, test):
    """The nearest of o and what it hangs on that passes, None = none."""
    while o and not test(o):
        o = o.parent
    return o


# what is in the picture or not by where the camera stands (a camera by hand decides it again): ceiling lamps, the things along the other walls
LAMPS = [j for j, o in enumerate(objs) if o.type == "MESH" and byhand.CEILING.match(o.name)]
AROUND = {}                # its root -> [its parts, its soft shadow]
for j, o in enumerate(objs):
    r = under(o, lambda x: x.get("hand_around")) or (scene.objects.get(o.name[8:]) if o.name.startswith("contact_around_") else None)
    if r and r.get("hand_around"):
        AROUND.setdefault(r, [[], []])[o.name.startswith("contact_")].append(j)
BACK = scene.objects.get("wall_back")
walkers = [(i, rig_of.get(i), x["joints"]) for i, (_, x) in enumerate(WHO) if x["joints"]]
holders = {}               # thing -> (its constraint, whose hand)
for i, (o, x) in enumerate(WHO):
    for c in o.constraints:
        if c.type == "COPY_LOCATION" and c.target and whose(c.target) >= 0:
            holders[i] = c, whose(c.target)


# ---- every frame, in order (what was baked frame by frame is read as it was made)
def world_light():
    """(ambient light, sky) as linear colours; blender_build.setup_world's nodes, found by what they do."""
    amb, sky = (0.35,) * 3, (0.3, 0.5, 0.75)
    nt = scene.world.node_tree if scene.world else None
    for n in nt.nodes if nt else ():
        if n.type == "BACKGROUND" and not n.inputs["Color"].is_linked:
            amb = tuple(c * n.inputs["Strength"].default_value for c in n.inputs["Color"].default_value[:3])
        if n.type == "MIX":
            sky = next((tuple(s.default_value[:3]) for s in n.inputs if s.type == "RGBA"), sky)
    return amb, sky


def fog_of(m):
    """add_fog's nodes in a material: (its map range, its colour), None = no fog."""
    N_ = m.node_tree.nodes if m and m.node_tree else ()
    span = next((n for n in N_ if n.type == "MAP_RANGE" and n.inputs["Value"].is_linked
                 and n.inputs["Value"].links[0].from_node.type == "CAMERA"), None)
    if not span:
        return None
    mix = span.outputs["Result"].links[0].to_node if span.outputs["Result"].is_linked else None
    em = mix.inputs[2].links[0].from_node if mix and mix.type == "MIX_SHADER" and mix.inputs[2].is_linked else None
    return (span, em.inputs["Color"]) if em and em.type == "EMISSION" else None


fog = next((f for m in bpy.data.materials if (f := fog_of(m))), None)
M, V = np.zeros((N, len(objs), 12), "f4"), np.zeros((N, len(objs)), "u1")
COULD = np.zeros((N, len(objs)), "u1")                   # LAMPS and AROUND: would it be seen if the camera didn't hide it?
B = [np.zeros((N, len(r.pose.bones), 12), "f4") for r in rigs]
K = [np.zeros((N, len(o.data.shape_keys.key_blocks)), "f4") for o in keyed]
C, A, P = np.zeros((N, 32), "f4"), np.zeros((N, 3), "f4"), np.zeros((N, len(PEOPLE), 6), "f4")
L, S = np.zeros((N, len(lamps), 9), "f4"), np.zeros((N, 9), "f4")
ROOT = np.zeros((N, len(WHO), 4), "f4")                  # x, y, z, which way it faces
LEGS = np.zeros((N, len(walkers), 8, 3), "f4")           # byhand.person's legs (nan = no such joint)
IN_HAND = np.zeros((N, len(WHO)), "u1")                  # 1 + who holds it, 0 = nobody
facing = [(j, t) for j, o in enumerate(objs) if (t := turns_to_camera(o))]
JOINT = [WHO[whose(root_of(p))][1]["joints"] if whose(root_of(p)) >= 0 else {} for p in PEOPLE]      # the joints of each of PEOPLE
HEM = np.full((N, len(PEOPLE), max([len(byhand.hem_points(p, j)) for p, j in zip(PEOPLE, JOINT)] + [1]), 6), np.nan, "f4")
FACING = np.zeros((N, len(facing), 2), "f4")             # where the thing that turns to the camera has its middle
rest = [np.array([[list(row) for row in b.matrix_local.inverted()] for b in r.data.bones], "f8") for r in rigs]
for k in range(N):
    scene.frame_set(F0 + k)
    dg = bpy.context.evaluated_depsgraph_get()
    for j, o in enumerate(objs):
        w = o.evaluated_get(dg).matrix_world
        M[k, j], V[k, j] = flat(w), not o.hide_render and w.median_scale > 1e-3
    room_on = not (BACK and BACK.hide_render)            # (the Void takes the whole place away)
    for j in [*LAMPS, *(j for _, shade in AROUND.values() for j in shade)]:
        COULD[k, j] = room_on
    for j in [j for part, _ in AROUND.values() for j in part]:
        COULD[k, j] = room_on and not objs[j].hide_render     # (a window's panes go dark one by one)
    for r, b, inv in zip(rigs, B, rest):
        e = r.evaluated_get(dg)
        w = np.array(e.matrix_world, "f8")
        posed = np.array([[list(row) for row in pb.matrix] for pb in e.pose.bones], "f8")
        b[k] = (w @ posed @ inv)[:, :3].reshape(-1, 12)
    for o, v in zip(keyed, K):
        v[k] = [x.value for x in o.data.shape_keys.key_blocks]
    e = cam.evaluated_get(dg)
    C[k, :16] = np.array(e.matrix_world, "f4").ravel()
    C[k, 16:] = np.array(e.calc_matrix_camera(dg, x=1080, y=1920), "f4").ravel()
    A[k] = aim.evaluated_get(dg).matrix_world.translation if aim else e.matrix_world @ Vector((0, 0, -3))
    for j, p in enumerate(PEOPLE):
        P[k, j] = [*byhand.below(p, JOINT[j])[:4], *byhand.feet_of(p)]
        points = byhand.hem_points(p, JOINT[j])
        HEM[k, j, :len(points)] = points
    for j, (o, _) in enumerate(WHO):
        ROOT[k, j] = byhand.root_now(o)
    for j, (_, r, names) in enumerate(walkers):
        LEGS[k, j] = [p or [math.nan] * 3 for p in byhand.legs_now(r, names, bpy.data.objects)]
    for j, (c, by) in holders.items():
        IN_HAND[k, j] = by + 1 if c.influence > 0.5 else 0
    for j, (_, o) in enumerate(facing):
        FACING[k, j] = o.matrix_world.translation[:2]
    for j, o in enumerate(lamps):
        w = o.evaluated_get(dg).matrix_world
        L[k, j] = [*w.translation, *(w.to_3x3() @ Vector((0, 0, 1))).normalized(), *(c * o.data.energy for c in o.data.color)]
    amb, sky = world_light()
    S[k] = [*amb, *sky, *(fog[1].default_value[:3] if fog else sky)]

for r in AROUND:                                         # as big as it is when it's seen
    r.animation_data_clear()
    r.scale = r["hand_around"]
bpy.context.view_layer.update()
for j in [j for part, _ in AROUND.values() for j in part]:
    M[:, j] = flat(objs[j].matrix_world)
seen = [j for j in range(len(objs)) if V[:, j].any() or COULD[:, j].any()]
wrong = {}                # thing -> why it can't be shown as it is


# ---- how things look: the studio's few kinds of material (blender_build.mat, image_mat, prepare_character, flat_light)
images, looks = {}, {}


def image_no(im):
    if im.name not in images:
        w, h = im.size
        px = np.empty(w * h * im.channels, "f4")
        im.pixels.foreach_get(px)
        px = px.reshape(h, w, im.channels)
        step = max(1, math.ceil(max(w, h) / BIG_TEXTURE))
        px = px[::step, ::step]
        if px.shape[2] < 4:
            px = np.dstack([px[..., :1]] * 3 + [np.ones(px.shape[:2], "f4")]) if px.shape[2] < 3 else \
                np.dstack([px, np.ones(px.shape[:2], "f4")])
        no = len(images)
        keep(f"img{no}", (np.clip(px[..., :4], 0, 1) * 255 + 0.5).astype("u1"))
        images[im.name] = {"no": no, "w": px.shape[1], "h": px.shape[0], "srgb": im.colorspace_settings.name == "sRGB" and not im.is_float}
    return images[im.name]["no"]


def before(sock):
    """The nodes that feed a socket, nearest first."""
    todo, out = [sock], []
    while todo:
        s = todo.pop(0)
        for ln in s.links:
            if ln.from_node not in out:
                out.append(ln.from_node)
                todo += list(ln.from_node.inputs)
    return out


def look_of(m):
    """{colour, img, glow (how much it shines by itself), unlit, cut, see (how see-through), cull, near, fog, paint}"""
    if m is None or not m.node_tree:
        return {"col": list(m.diffuse_color[:3]) if m else [0.6, 0.6, 0.6]}
    nodes, foggy = m.node_tree.nodes, fog_of(m)
    lit = next((n for n in nodes if n.type in ("BSDF_DIFFUSE", "BSDF_PRINCIPLED")), None)
    haze = foggy[1].node if foggy else None
    shine = next((n for n in nodes if n.type == "EMISSION" and n != haze), None)
    src = lit or shine
    out = {"unlit": not lit, "cull": bool(m.use_backface_culling)}
    if foggy:
        out["fog"] = [foggy[0].inputs["From Min"].default_value, foggy[0].inputs["From Max"].default_value]
    if m.name.startswith("contact_shadow"):
        return {**out, "col": [0, 0, 0], "unlit": True, "disc": True}
    if not src:
        return {**out, "col": list(m.diffuse_color[:3])}
    sock = src.inputs[0]
    fed = before(sock)
    tex = next((n for n in fed if n.type == "TEX_IMAGE" and n.image and n.image.size[0]), None)
    paint = next((n for n in fed if n.type == "VERTEX_COLOR"), None)
    out["col"] = [1, 1, 1] if tex or paint else list(sock.default_value[:3])
    if fed and not tex and not paint:
        ramp = next((s.default_value for n in fed for s in n.inputs if s.type == "RGBA" and not s.is_linked), None)
        out["col"] = list(ramp[:3]) if ramp else list(m.diffuse_color[:3])
    if tex:
        out.update(img=image_no(tex.image), near=tex.interpolation == "Closest")
        for n in fed:                             # a pattern in the thing's own colour (blender_detail.material: floors, sofas, rugs)
            if n.type in ("MATH", "VECT_MATH") and n.operation == "MULTIPLY":
                for s in n.inputs[:2]:
                    if not s.is_linked:
                        by = s.default_value
                        out["col"] = [a * b for a, b in zip(out["col"], by if n.type == "VECT_MATH" else (by,) * 3)]
    if paint:
        out["paint"] = paint.layer_name
    if lit and lit.type == "BSDF_PRINCIPLED":
        em = lit.inputs.get("Emission Color")
        if em and (em.is_linked or max(em.default_value[:3]) > 0):
            out["glow"] = lit.inputs["Emission Strength"].default_value
    elif lit and shine:
        out["glow"] = shine.inputs["Strength"].default_value
    clear = next((n for n in nodes if n.type == "BSDF_TRANSPARENT"), None)
    if clear or lit and lit.type == "BSDF_PRINCIPLED" and (lit.inputs["Alpha"].is_linked or lit.inputs["Alpha"].default_value < 1):
        if getattr(m, "surface_render_method", "") == "BLENDED":
            mix = next((n for n in nodes if n.type == "MIX_SHADER" and any(ln.from_node == clear for s in n.inputs for ln in s.links)), None)
            fac = mix.inputs[0].default_value if mix and not mix.inputs[0].is_linked else 0.5
            if not mix and lit and not lit.inputs["Alpha"].is_linked:
                fac = lit.inputs["Alpha"].default_value
            elif mix and mix.inputs[2].is_linked and mix.inputs[2].links[0].from_node == clear:
                fac = 1 - fac
            out["see"] = float(fac)
        else:
            out["cut"] = True
    return out


def look_no(m):
    name = m.name if m else ""
    if name not in looks:
        looks[name] = {"no": len(looks), **look_of(m)}
    return looks[name]["no"]


# ---- the shapes
def corners(me):
    """A mesh as triangles for the browser: (which vertex each corner is, normal, uv, colour, triangles, [first, count, look])."""
    me.calc_loop_triangles()
    n = len(me.loop_triangles)
    loops, mats, of = np.empty(n * 3, "i4"), np.empty(n, "i4"), np.empty(len(me.loops), "i4")
    me.loop_triangles.foreach_get("loops", loops)
    me.loop_triangles.foreach_get("material_index", mats)
    me.loops.foreach_get("vertex_index", of)
    nor = np.empty(len(me.loops) * 3, "f4")
    me.corner_normals.foreach_get("vector", nor)
    uv = np.zeros((len(me.loops), 2), "f4")
    layer = next((u for u in me.uv_layers if u.active_render), None)
    if layer:
        layer.uv.foreach_get("vector", uv.reshape(-1))
    slots = [look_no(m) for m in me.materials] or [look_no(None)]
    every = list(looks.values())
    col = np.ones((len(me.loops), 3), "f4")
    layer = next((me.color_attributes.get(every[s]["paint"]) for s in slots if every[s].get("paint") is not None), None)
    if layer:
        got = np.empty(len(layer.data) * 4, "f4")
        layer.data.foreach_get("color", got)
        got = got.reshape(-1, 4)[:, :3]
        col = got if layer.domain == "CORNER" else got[of]
    if any(every[s].get("disc") for s in slots):
        co = np.empty(len(me.vertices) * 3, "f4")
        me.vertices.foreach_get("co", co)
        uv = co.reshape(-1, 3)[of, :2] * 0.5 + 0.5
    order = np.argsort(mats, kind="stable")
    loops = loops.reshape(-1, 3)[order].ravel()
    row = np.column_stack([of[loops].astype("f4"), np.round(nor.reshape(-1, 3)[loops], 3), uv[loops], col[loops]]).astype("f4") + 0.0
    _, first, index = np.unique(row.view([("", "f4")] * row.shape[1]).ravel(), return_index=True, return_inverse=True)
    groups = []
    for m in np.unique(mats):
        hit = np.flatnonzero(mats[order] == m)
        groups.append([int(hit[0]) * 3, len(hit) * 3, slots[min(int(m), len(slots) - 1)]])
    row = row[first]
    return row[:, 0].astype("i4"), row[:, 1:4], row[:, 4:6], row[:, 6:9] if layer else None, index.reshape(-1), groups


def weights(o, rig, count):
    """The four bones that pull each vertex most, adding up to 1 (Blender counts every one: the check says if it matters)."""
    bone = {b.name: i for i, b in enumerate(rig.data.bones)}
    of = {g.index: bone.get(g.name) for g in o.vertex_groups}
    who, how = np.zeros((count, 4), "u2"), np.zeros((count, 4), "f4")
    for v in o.data.vertices:
        got = sorted(((g.weight, of[g.group]) for g in v.groups if g.weight > 0 and of.get(g.group) is not None), reverse=True)[:4]
        total = sum(w for w, _ in got) or 1
        for i, (w, b) in enumerate(got):
            who[v.index, i], how[v.index, i] = b, w / total
    return who, how


scene.frame_set(F0)
shapes, points = [], {}       # points: thing -> what the check needs of it
for j in seen:
    o = objs[j]
    f = F0 + int(np.argmax(V[:, j] if V[:, j].any() else COULD[:, j]))
    if scene.frame_current != f:
        scene.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get()
    soft, rig = bends(o), armature_of(o) if bends(o) else None
    ev = o.evaluated_get(dg)
    me = o.data if soft else ev.to_mesh()
    if me is None or not len(me.polygons):
        ev.to_mesh_clear()
        V[:, j] = COULD[:, j] = 0
        continue
    co = np.empty(len(me.vertices) * 3, "f4")
    (me.shape_keys.key_blocks[0].data if soft and me.shape_keys else me.vertices).foreach_get("co", co)
    co = co.reshape(-1, 3)
    if rig:                                       # into the skeleton's own space: its bones are all the browser needs
        into = np.array(rig.matrix_world.inverted() @ o.matrix_world, "f8")
        co = (co @ into[:3, :3].T + into[:3, 3]).astype("f4")
    vert, nor, uv, col, index, groups = corners(me)
    g = {"o": j, "groups": groups}
    keep(f"pos{j}", co[vert].astype("f4"))
    keep(f"nor{j}", nor.astype("f4"))
    keep(f"uv{j}", uv.astype("f4"))
    if col is not None:
        keep(f"col{j}", col.astype("f4"))
    keep(f"idx{j}", index.astype("u4"))
    kept = {"co": co}
    if rig:
        who, how = weights(o, rig, len(co))
        g["rig"] = rigs.index(rig)
        keep(f"who{j}", who[vert])
        keep(f"how{j}", how[vert])
        kept.update(rig=g["rig"], who=who, how=how)
    if soft and me.shape_keys:
        i, blocks, g["keys"], kept["keys"] = keyed.index(o), me.shape_keys.key_blocks, [], []
        for b in range(1, len(blocks)):
            if np.abs(K[i][:, b]).max() < 1e-4:
                continue                          # a face she doesn't make in this shot
            d, base = np.empty(len(co) * 3, "f4"), np.empty(len(co) * 3, "f4")
            blocks[b].data.foreach_get("co", d)
            blocks[b].relative_key.data.foreach_get("co", base)
            d = (d - base).reshape(-1, 3)
            if rig:
                d = (d @ into[:3, :3].T).astype("f4")
            keep(f"key{j}_{b}", d[vert])
            g["keys"].append(b)
            kept["keys"].append((b, d))
        g["keyed"] = kept["keyed"] = i
    points[j] = kept
    shapes.append(g)
    if not soft:
        ev.to_mesh_clear()


# ---- is it right? Points of everything, worked out from the read-out as the browser does, against Blender's own
def ours(j, i, k):
    """Points i of thing j at frame k, in the world."""
    p = points[j]
    co = p["co"][i].astype("f8")
    for b, d in p.get("keys", ()):
        co = co + d[i] * K[p["keyed"]][k, b]
    if "rig" in p:
        m = np.einsum("vb,vbx->vx", p["how"][i], B[p["rig"]][k][p["who"][i]]).reshape(-1, 3, 4)
    else:
        m = np.broadcast_to(M[k, j].reshape(3, 4), (len(i), 3, 4))
    return np.einsum("vrc,vc->vr", m[:, :, :3], co) + m[:, :, 3]


def compare(frames, per):
    """[{o, k, i, w: [Blender's], px: [x, y, depth]}] and, into `wrong`, what is further off than OFF."""
    out, faces = [], {}
    for j in points:
        n = len(points[j]["co"])
        used = range(n)
        if objs[j].type == "MESH" and bends(objs[j]):          # (a point no surface uses isn't drawn)
            hit = np.empty(len(objs[j].data.loops), "i4")
            objs[j].data.loops.foreach_get("vertex_index", hit)
            used = np.unique(hit).tolist()
        faces[j] = np.array(sorted(random.Random(objs[j].name).sample(list(used), min(len(used), per[1] if "rig" in points[j] else per[0]))), "i4")
    for k in frames:
        scene.frame_set(F0 + k)
        dg = bpy.context.evaluated_depsgraph_get()
        ce = cam.evaluated_get(dg)
        for j, i in faces.items():
            if not V[k, j]:
                continue
            o = objs[j].evaluated_get(dg)
            me = o.to_mesh()
            if len(me.vertices) != len(points[j]["co"]):
                wrong[objs[j].name] = "changes its shape"
                o.to_mesh_clear()
                continue
            real = [o.matrix_world @ me.vertices[x].co for x in i.tolist()]
            o.to_mesh_clear()
            mine = ours(j, i, k)
            for x, a, b in zip(i.tolist(), real, mine):
                v = world_to_camera_view(scene, ce, a)
                if v.z <= 0.05 or not (0 <= v.x <= 1 and 0 <= v.y <= 1):
                    continue
                u = world_to_camera_view(scene, ce, Vector(b))
                off = math.hypot((u.x - v.x) * 1080, (u.y - v.y) * 1920)
                if off > OFF:
                    wrong[objs[j].name] = f"{off:.0f} px off"
                out.append({"o": j, "k": k, "i": x, "w": list(a), "px": [v.x * 1080, (1 - v.y) * 1920, v.z]})
    return out


compare(sorted({0, N // 2, N - 1}), (3, 40))
if any(i.is_instance and not (i.parent and i.parent.type == "FONT") for i in bpy.context.evaluated_depsgraph_get().object_instances):
    wrong["copies"] = "copies Blender makes by itself"         # (a text makes its letters that way: those are in its shape)
if any(o.particle_systems for o in objs if hasattr(o, "particle_systems")):
    wrong["particles"] = "particles"
if "--truth" in args:         # every pattern in its own colour: blender_detail keeps it beside the nodes (its picture is stored at 1 / 1.15)
    for name, x in looks.items():
        if name.startswith("detail_") and max(abs(a / 1.15 - b) for a, b in zip(x["col"], bpy.data.materials[name].diffuse_color)) > 0.005:
            wrong[name] = f"shown in {x['col']}"
if "--truth" in args:         # ten moments for pipeline/shot_measure.py, which asks the browser
    json.dump(compare(sorted({round(x * (N - 1) / 9) for x in range(10)}), (3, 160)),
              open(os.path.join(OUT, "truth.json"), "w"))

moving = [j for j in range(len(objs)) if j in points and np.abs(M[:, j] - M[0, j]).max() > 1e-6]
keep("still", M[0])
keep("move", M[:, moving])
keep("vis", V)
keep("could", COULD)
ROOM, TRIS = byhand.walls_of(scene.objects)
keep("walls", np.array(TRIS, "f4").reshape(-1, 9))
keep("cam", C)
keep("aim", A)
keep("people", P)
keep("lamps", L)
keep("sky", S)
for i, b in enumerate(B):
    keep(f"bones{i}", b)
for i, v in enumerate(K):
    keep(f"keys{i}", v)
keep("roots", ROOT)
keep("legs", LEGS)
keep("inhand", IN_HAND)
keep("facing", FACING)
keep("hems", HEM)
for i, r in enumerate(rigs):
    names = WHO[whose(r)][1]["joints"] if whose(r) >= 0 else {}
    keep(f"heads{i}", np.array([list(b.head_local) for b in r.data.bones], "f4"))
    keep(f"hang{i}", np.array([joint(b, [names.get(x) for x in JOINTS]) for b in r.data.bones], "u1"))
meta_who = []
for i, (o, x) in enumerate(WHO):
    shade = [j for j, t in enumerate(objs) if t.get("hand_shadow") == x["who"] and j in points]
    own = {j: joint(t, [x["joints"].get(n) for n in JOINTS]) for j, t in enumerate(objs) if j in points and not t.get("hand_shadow") and whose(t) == i}
    meta_who.append({"who": x["who"], "label": x["label"], "kind": x["kind"], "objs": own, "shade": shade,
                     "rig": rigs.index(rig_of[i]) if i in rig_of else -1, "legs": next((n for n, w in enumerate(walkers) if w[0] == i), -1),
                     "seen": bool(any(V[:, j].any() for j in own))})
lamp_of = [NAMES.index(o["hand_lamp"]) if o.get("hand_lamp") in NAMES else -1 for o in lamps]
on_camera = [j for j, o in enumerate(objs) if j in points and under(o, lambda x: x == cam)]      # (a picture on cue beside her hangs on it)
meta = {"v": 1, "frames": N, "fps": scene.render.fps, "parts": parts, "objs": [o.name for o in objs], "moving": moving, "shapes": shapes,
        "looks": [{k: v for k, v in x.items() if k != "no"} for x in looks.values()],
        "images": [{k: v for k, v in x.items() if k != "no"} for x in images.values()],
        "lamps": [{"type": o.data.type, "cone": getattr(o.data, "spot_size", 0), "soft": getattr(o.data, "spot_blend", 0)} for o in lamps],
        "hem": {"tilt": byhand.HEM_TILT, "near": byhand.HEM_NEAR, "air": byhand.AIR_LOW}, "room": ROOM, "lamps_up": [j for j in LAMPS if j in points], "on_camera": on_camera,
        "around": [{"objs": [j for j in part + shade if j in points], "corners": [list(o.matrix_world @ Vector(c)) for o in r.children_recursive for c in o.bound_box]}
                   for r, (part, shade) in AROUND.items()],
        "who": meta_who, "facing": [j for j, _ in facing], "lamp_of": lamp_of, "place": json.loads(scene.get("hand") or "{}"),
        "stands_out": [p.out if isinstance(p, byhand.Plain) else 0.0 if p[2] else None for p in PEOPLE],      # (None = where the hem is isn't known)
        "below": [whose(root_of(p)) for p in PEOPLE], "hem_hang": [byhand.hem_hang(p, j) for p, j in zip(PEOPLE, JOINT)],
        "cut": bool(next(iter((json.loads(scene.get("hand") or "{}").get("shots") or [])[int(CAM):]), {}).get("cut")), "wrong": wrong}
with open(os.path.join(OUT, "shot.bin"), "wb") as fh:
    fh.write(b"".join(blob))
with open(os.path.join(OUT, "shot.json"), "w", encoding="utf-8") as fh:
    json.dump(meta, fh)
print(f"[3d] read out: {N} frames, {len(shapes)} things, {at / 1e6:.1f} MB" + (f", NOT exact: {wrong}" if wrong else ""), flush=True)
