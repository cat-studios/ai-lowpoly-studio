"""The closet's sewing machine: sews one outfit onto a character's base model and writes the dressed .vrm. Runs in Blender:

    blender -b --factory-startup <base.blend from skit_import.py> --python-exit-code 1 -P closet_sew.py -- <patterns folder> <pattern> <out.vrm>

It measures the body first (hips, shoulders, knees, how wide she is at every height), so one pattern fits every character.
Patterns are plain functions in assets/closet/patterns/*.py (the user's, private: never in the repo); they run in this file's
namespace and use its pieces: jumper, skirt, trousers, shell (a second skin), panel, socks, shoes, on (a small thing on a
surface). Colours are little pixel pictures (tile, knit, gingham...).

What keeps cloth from cutting through cloth:
- weights: loose cloth takes the body's own (near), tight pieces follow the skin exactly (tight), skirts and what is under
  them fold together (sway, under_w) and hang on bones that blender_springs swings;
- hidden() cuts away everything no camera can see, all but a margin at the edges. Shorts under a skirt always stay.
Materials are named like VRoid's (N00_000_01_Tops_01_CLOTH): the skits measure people by those names.
"""
import bpy, bmesh, sys, math
import numpy as np
from mathutils import Vector as V, Matrix as M
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
import addon_utils
from pathlib import Path
addon_utils.enable('bl_ext.blender_org.vrm', default_set=True)
LIFT = 0.024
body = next((o for o in bpy.data.objects if o.type == 'MESH' and any((m and 'Body_00_SKIN' in m.name for m in o.data.materials))))
arm = next((o for o in bpy.data.objects if o.type == 'ARMATURE'))
coll = bpy.context.scene.collection
for o in bpy.data.objects:
    if o.type == 'MESH':
        o.data.transform(M.Translation((0, 0, LIFT)), shape_keys=True)
for m in [m for m in body.modifiers if m.type == 'NODES']:
    body.modifiers.remove(m)
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode='EDIT')
for b in arm.data.edit_bones:
    b.use_connect = False
for b in arm.data.edit_bones:
    if b.name != 'Root':
        b.head.z += LIFT
        b.tail.z += LIFT
bpy.ops.object.mode_set(mode='OBJECT')
skin_i = {i for i, m in enumerate(body.data.materials) if m and 'Body_00_SKIN' in m.name}
skin_m = body.data.materials[min(skin_i)]
B = lambda n: arm.data.bones['J_Bip_' + n].head_local.copy()
hip, neck, ua, wrist, knee = (B('C_Hips').z, B('C_Neck').z, B('L_UpperArm'), B('L_Hand'), B('L_LowerLeg').z)
BROAD = ua.x > 0.11              # broad shoulders, legs further apart: a man's body
rgb = lambda h: np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)])
_m = {}


def mat(name, px=None, c=None):
    key = (name, c, None if px is None else px.tobytes())
    if key in _m:
        return _m[key]
    if px is None:
        px = np.tile(rgb(c), (4, 4, 1))
    h, w = px.shape[:2]
    im = bpy.data.images.new(name, w, h)
    im.colorspace_settings.name = 'sRGB'
    im.pixels.foreach_set(np.dstack([np.clip(px, 0, 1), np.ones((h, w))]).astype(np.float32)[::-1].ravel())
    im.update()
    im.pack()
    m = skin_m.copy()
    m.name = 'N00_000_01_' + name + '_01_CLOTH'
    t = m.vrm_addon_extension.mtoon1
    e = t.extensions.vrmc_materials_mtoon
    t.pbr_metallic_roughness.base_color_texture.index.source = im
    e.shade_multiply_texture.index.source = im
    t.double_sided = True
    m.use_backface_culling = False
    t.pbr_metallic_roughness.base_color_factor = (1, 1, 1, 1)
    e.shade_color_factor = (0.8, 0.76, 0.84)
    _m[key] = m
    return m
# the dark underwear painted on a base turns a soft cream: nothing black can ever peek through
for _k in skin_i:
    _t = body.data.materials[_k].vrm_addon_extension.mtoon1
    _im = _t.pbr_metallic_roughness.base_color_texture.index.source
    if _im:
        _p = np.empty(len(_im.pixels), np.float32)
        _im.pixels.foreach_get(_p)
        _q = _p.reshape(-1, 4)
        _d = (_q[:, :3].max(1) < 0.12) & (_q[:, 3] > 0.5)
        if _d.any():
            _q[_d, :3] = rgb('#efe4d8')
            _im.pixels.foreach_set(_p)
            _im.update()
            _im.pack()
            print('PAINT', int(_d.sum()))
bm0 = bmesh.new()
bm0.from_mesh(body.data)
bmesh.ops.delete(bm0, geom=[f for f in bm0.faces if f.material_index not in skin_i], context='FACES')
bmesh.ops.remove_doubles(bm0, verts=bm0.verts, dist=1e-05)
bm0.verts.ensure_lookup_table()
tree = BVHTree.FromBMesh(bm0)
dl = bm0.verts.layers.deform.verify()
kd = KDTree(len(bm0.verts))
[kd.insert(v.co, i) for i, v in enumerate(bm0.verts)]
kd.balance()
gname = {g.index: g.name for g in body.vertex_groups}


def near(co, k=14, bust=False):
    out = {}
    for _, i, d in kd.find_n(co, k):
        w = 1 / (d + 0.01) ** 2
        for g, x in bm0.verts[i][dl].items():
            if bust or 'Bust' not in gname[g]:
                out[gname[g]] = out.get(gname[g], 0) + w * x
    top = sorted(out.items(), key=lambda x: -x[1])[:4]
    s = sum((x for _, x in top))
    return {n: x / s for n, x in top}


def tight(co):
    """A piece right on her skin moves exactly as it does."""
    return near(co, 3, True)


def finish(name, bm, mats, weights=near, smooth=True):
    d = bm.verts.layers.deform.active
    if d:
        for v in bm.verts:
            v[d].clear()
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for m in mats:
        me.materials.append(m)
    for p in me.polygons:
        p.use_smooth = smooth
    o = bpy.data.objects.new(name, me)
    coll.objects.link(o)
    o.parent = arm
    for v in me.vertices:
        for g, w in (weights(v.co) if callable(weights) else weights).items():
            (o.vertex_groups.get(g) or o.vertex_groups.new(name=g)).add([v.index], w, 'REPLACE')
    o.modifiers.new('arm', 'ARMATURE').object = arm
    return o


def cut(bm, p, n, clear=True):
    bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=p, plane_no=n, clear_outer=clear)


def uv_round(bm, at):
    """at(co) -> (u round the thing 0-1, v); a face over the seam stays in one piece."""
    uv = bm.loops.layers.uv.verify()
    for f in bm.faces:
        q = [at(l.vert.co, f.calc_center_median()) for l in f.loops]
        hi = max((x for x, _, _ in q))
        for l, (u, v, n) in zip(f.loops, q):
            l[uv].uv = ((u + 1 if hi - u > 0.5 else u) * n, v)


def shell(name, cuts, off, mats, keep=None, smooth=2, at=None, weights=near, split=()):
    bm = bm0.copy()
    for p, n in cuts:
        cut(bm, p, n)
    for p, n in split:
        cut(bm, p, n, False)
    if keep:
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if not keep(f.calc_center_median())], context='FACES')
    for f in bm.faces:
        f.material_index = 0
    inner = [v for v in bm.verts if not v.is_boundary]
    for _ in range(smooth):
        bmesh.ops.smooth_vert(bm, verts=inner, factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
    bm.normal_update()
    for v, d in [(v, v.normal * off(v.co)) for v in bm.verts]:
        v.co += d
    if at:
        uv_round(bm, at)
    bm.verts.layers.deform.clear() if hasattr(bm.verts.layers.deform, 'clear') else None
    return finish(name, bm, mats, weights)
UP, DOWN, X = (V((0, 0, 1)), V((0, 0, -1)), V((1, 0, 0)))
around = lambda c: math.atan2(c.y, c.x) / (2 * math.pi) % 1


def radius(d, z):
    h = tree.ray_cast(V((0, 0, z)) + d * 0.5, -d)[0]
    return h.xy.length if h else 0.1


def loft(rings, close=True):
    """rings of points -> faces; close = lids on both ends."""
    bm = bmesh.new()
    r = [[bm.verts.new(p) for p in ring] for ring in rings]
    n = len(r[0])
    for a, b in zip(r, r[1:]):
        for i in range(n):
            bm.faces.new((b[i], b[(i + 1) % n], a[(i + 1) % n], a[i]))
    if close:
        bm.faces.new(r[0])
        bm.faces.new(r[-1][::-1])
    bm.normal_update()
    return bm
circle = lambda n: [2 * math.pi * i / n for i in range(n)]
yy, xx = np.mgrid[0:128, 0:128]


def knit(c):
    """Wide plaits between two smooth ribs."""
    p = np.ones((128, 128, 3)) * rgb(c)
    u = xx % 64 / 64
    v = yy % 32 / 32
    plait = u < 0.62
    wave = np.abs(u / 0.62 * 2 - 1) - 0.0
    s = np.where(plait, 0.8 + 0.3 * np.abs(np.sin(math.pi * (v + wave * 0.5))), 1.0)
    s = np.where((u > 0.62) & (u < 0.7) | (u > 0.92), 0.74, s)
    return p * s[..., None]
def tube(ringpts, r, k=10):
    r_ = r if callable(r) else lambda p: r
    n = len(ringpts)
    out = []
    for i, p in enumerate(ringpts):
        t = (ringpts[(i + 1) % n] - ringpts[i - 1]).normalized()
        s = V((p.x, p.y, 0)).normalized()
        u = t.cross(s).normalized()
        out.append([p + (s * math.cos(q) + u * math.sin(q) * 1.7) * r_(p) for q in circle(k)])
    bm = loft(out + [out[0]], False)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-05)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def on(name, tr, x, z, parts, c, out=0.0, y0=-1):
    p, n, _, _ = tr.ray_cast(V((x, y0, z)), V((0, -y0, 0)))
    n = V((n.x * 0.8, n.y, n.z * 0.3)).normalized()
    side = UP.cross(n).normalized()
    up = n.cross(side)
    bm = bmesh.new()
    for dx, dz, rx, rz, th, turn, lift in parts:
        q = bmesh.new()
        bmesh.ops.create_uvsphere(q, u_segments=12, v_segments=6, radius=1)
        co = []
        for v in q.verts:
            a, b = (v.co.x * rx, v.co.z * rz)
            a, b = (a * math.cos(turn) - b * math.sin(turn), a * math.sin(turn) + b * math.cos(turn))
            v.co = p + side * (dx + a) + up * (dz + b) + n * (v.co.y * th + out + lift)
        t = bpy.data.meshes.new('t')
        q.to_mesh(t)
        q.free()
        bm.from_mesh(t)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return finish(name, bm, [mat(name, c=c)], near(p))
WAIST = hip + 0.075
a_ = circle(64)
cy = 0.012


def tile(c):
    return np.ones((128, 128, 3)) * rgb(c)


def gingham(a, b):
    p = tile(a)
    k = (xx % 64 < 32).astype(float) + (yy % 64 < 32)
    return p * (1 - k[..., None] / 2) + rgb(b) * k[..., None] / 2


def stars(p, spots, c):
    for cx, cy_, r in spots:
        for ox in (-128, 0, 128):
            for oy in (-128, 0, 128):
                dx, dy = (xx - cx - ox, yy - cy_ - oy)
                an = np.arctan2(dx, -dy)
                d = np.hypot(dx, dy)
                t = np.abs(an / (2 * math.pi) * 5 % 1 - 0.5) * 2
                p[d < r * (0.45 + 0.55 * t ** 1.3)] = rgb(c)
    return p


def denim(c):
    p = tile(c)
    return p * (0.93 + 0.1 * ((xx + yy) % 16 < 8))[..., None]


def both_w(co):
    """on her hips and lower = the skirt's sway, above = the body right under it"""
    if abs(co.x) > 0.3:
        return near(co)
    t = min(1, max(0, (hip + 0.04 - co.z) / 0.06))
    if t == 0:
        return near(co)
    out = {k: v * t for k, v in sway(co).items()}
    if t < 1:
        for k, v in near(co).items():
            out[k] = out.get(k, 0) + v * (1 - t)
    return out


def under_w(co):
    """What is under a skirt folds just like the skirt, but doesn't swing."""
    if co.z > hip + 0.04:
        return tight(co)
    n = len(SWING)
    out = {}
    for k, v in both_w(co).items():
        if '_Skirt' in k:
            k = 'J_Bip_' + k.split('_')[2] + '_UpperLeg'
        out[k] = out.get(k, 0) + v
    del SWING[n:]
    return out
SWING = []


def sway(co):
    """a skirt or a coat's tail: her thighs carry it, and the swinging bones of blender_springs"""
    SWING.append(co.z)
    t = min(1, max(0, (hip - co.z) / 0.1))
    t = max(t, sum(w for n, w in near(co).items() if 'Leg' in n))        # never less than the skin under it: her thigh came through
    s = min(1, max(0, 0.5 + co.x / 0.24))
    low = min(1, max(0, (hip - 0.17 - co.z) / 0.16))
    d = V((co.x / 0.19, (co.y - 0.01) / 0.16))
    n = max(d.length, 1e-06)
    side = (d.x / n) ** 2
    front = 1 - side
    out = {'J_Bip_C_Hips': 1 - t}
    for e, k in (('L', s), ('R', 1 - s)):
        if k * t < 0.004:
            continue
        out[f'J_Bip_{e}_UpperLeg'] = t * k * 0.25
        for part, p in (('Side', side), ('Front' if d.y < 0 else 'Back', front)):
            for bone, q in (('', 1 - low), ('_end', low)):
                w = t * k * 0.75 * p * q
                if w > 0.01:
                    out[f'J_Sec_{e}_Skirt{part}{bone}_01'] = w
    q = min(1, max(0, (knee + 0.02 - co.z) / 0.09))
    if q:
        out = {n: x * (1 - 0.8 * q) for n, x in out.items()}
        out['J_Bip_L_LowerLeg'] = t * 0.8 * q * s
        out['J_Bip_R_LowerLeg'] = t * 0.8 * q * (1 - s)
    top = sorted(out.items(), key=lambda x: -x[1])[:4]
    z = sum((x for _, x in top))
    return {n: x / z for n, x in top}


def swing_bones():
    if not SWING or min(SWING) > hip - 0.1:
        return
    low = min(SWING)
    mid = (hip - 0.05 + low) / 2
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='EDIT')
    eb = arm.data.edit_bones
    for e, s in (('L', 1), ('R', -1)):
        for part, x, y in (('Front', 0.075, -0.135), ('Side', 0.17, 0.01), ('Back', 0.075, 0.15)):
            a = eb.new(f'J_Sec_{e}_Skirt{part}_01')
            a.head = (s * x, y, hip - 0.05)
            a.tail = (s * x, y, mid)
            a.parent = eb[f'J_Bip_{e}_UpperLeg']
            b = eb.new(f'J_Sec_{e}_Skirt{part}_end_01')
            b.head = (s * x, y, mid)
            b.tail = (s * x, y, low)
            b.parent = a
    bpy.ops.object.mode_set(mode='OBJECT')


def panel(name, ease, m, keep, out=0.0, low=None, uv=(8, 5), t=0.006, weights=None):
    """a piece laid over a loose top: a bib, straps, an apron, a front of another colour. keep(co) = its faces, cuts = clean edges first"""
    key = round(ease, 4)
    if key not in _torso:
        _torso[key] = melt([loft(torso_rows(hip - 0.06, ease))], 0.22)[0]
    bm = _torso[key].copy()
    for p, n in keep[1]:
        cut(bm, p, n, False)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if not keep[0](f.calc_center_median())], context='FACES')
    bm.normal_update()
    for v, n in [(v, v.normal.copy()) for v in bm.verts]:
        v.co += n * out
    uv_round(bm, lambda c, q: (around(c - V((0, cy, 0))), c.z * uv[1], uv[0]))
    return thick(finish(name, bm, [m], weights or both_w), t)
_torso = {}


def box(w, lo, hi, front=True):
    """keep and cuts for `panel`: |x| < w between lo and hi"""
    return (lambda c: abs(c.x) < w and lo < c.z < hi and (c.y < cy or not front), [((w, 0, 0), X), ((-w, 0, 0), X), ((0, 0, lo), UP), ((0, 0, hi), UP)])


def pocket(name, ease, m, x, w, lo, hi, out=0.004):
    panel(name, ease, m, (lambda c: abs(c.x - x) < w and lo < c.z < hi and (c.y < cy), [((x + w, 0, 0), X), ((x - w, 0, 0), X), ((0, 0, lo), UP), ((0, 0, hi), UP)]), out)


def strips(x, w, lo, front=True, back=True):
    """keep and cuts: two straps over the shoulders"""
    return (lambda c: abs(abs(c.x) - x) < w and c.z > lo and (back or c.y < cy) and (front or c.y > cy), [((q * (x + d), 0, 0), X) for q in (1, -1) for d in (w, -w)] + [((0, 0, lo), UP)])


def even(q, n=5):
    k = len(q)
    return [sum((q[(i + j) % k] for j in range(-n, n + 1))) / (2 * n + 1) for i in range(k)]


def melt(solids, keep=0.11, voxel=0.009, soft=9):
    whole = bmesh.new()
    for b in solids:
        bmesh.ops.recalc_face_normals(b, faces=b.faces)
        me = bpy.data.meshes.new('t')
        b.to_mesh(me)
        b.free()
        whole.from_mesh(me)
    me = bpy.data.meshes.new('m')
    whole.to_mesh(me)
    whole.free()
    o = bpy.data.objects.new('m', me)
    bpy.context.scene.collection.objects.link(o)
    r = o.modifiers.new('r', 'REMESH')
    r.mode = 'VOXEL'
    r.voxel_size = voxel
    q = o.modifiers.new('s', 'SMOOTH')
    q.factor = 0.5
    q.iterations = soft
    d = o.modifiers.new('d', 'DECIMATE')
    d.ratio = keep
    bpy.context.view_layer.update()
    bm = bmesh.new()
    bm.from_mesh(o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh())
    bpy.data.objects.remove(o)
    bm.normal_update()
    return (bm, BVHTree.FromBMesh(bm))


def thick(o, t=0.009):
    s = o.modifiers.new('thick', 'SOLIDIFY')
    s.thickness = t
    s.offset = -1
    s.use_rim = True
    s.use_rim_only = True
    with bpy.context.temp_override(object=o, active_object=o, selected_objects=[o]):
        bpy.ops.object.modifier_move_to_index(modifier='thick', index=0)
        bpy.ops.object.modifier_apply(modifier='thick')
    return o


def neckhole(bm, z, w=0.056, rise=1.5):
    for x in (w, -w):
        cut(bm, (x, 0, 0), X, False)
    cut(bm, (0, 0, z), V((0, -0.42, 1)).normalized(), False)
    for s in (1, -1):
        cut(bm, (s * w, 0, z), V((-s * rise, -0.42, 1)).normalized(), False)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if (c := f.calc_center_median()).z > z + 0.42 * c.y + rise * max(0, abs(c.x) - w) and abs(c.x) < 0.16], context='FACES')


def torso_rows(low, ease, flare=0):
    rows = []
    prof = [(low - 0.03, ease + flare), (low + 0.03, ease + flare * 0.95)] + [(z, ease + flare * max(0, (hip + 0.1 - z) / (hip + 0.1 - low))) for z in (low + (hip - low) * 0.5, hip) if z > low + 0.05] + [(z, ease) for z in (hip + 0.08, hip + 0.17, ua.z - 0.19, ua.z - 0.14, ua.z - 0.1) if z > low + 0.04]
    for z, o in prof:
        rr = wide([radius(V((math.cos(a), math.sin(a), 0)), max(z, hip - 0.03)) for a in a_])
        rows.append([V((math.cos(a) * (q + o), math.sin(a) * (q + o), z)) for a, q in zip(a_, rr)])
    for z, rx, ry in ((ua.z - 0.045, 0.12 + ease * 0.4, 0.092 + ease * 0.4), (ua.z + 0.012, 0.098 + ease * 0.4, 0.078 + ease * 0.4), (ua.z + 0.05, 0.082, 0.074), (ua.z + 0.075, 0.064, 0.064)):
        rows.append([V((math.cos(a) * rx, cy + math.sin(a) * ry, z)) for a in a_])
    return rows


def wide(q, n=3):
    k = len(q)
    return even([max((q[(i + j) % k] for j in range(-n, n + 1))) for i in range(k)], 4)


def vest(name, low, ease, m, neckz):
    bm, closed = melt([loft(torso_rows(low, ease))], 0.16)
    cut(bm, (0, 0, low), DOWN)
    cut(bm, (0, 0, neckz), UP)
    cut(bm, (ua.x + 0.006, 0, 0), X)
    cut(bm, (-ua.x - 0.006, 0, 0), -X)
    uv_round(bm, lambda c, q: (around(c - V((0, cy, 0))), c.z * 5, 8))
    thick(finish(name, bm, [m], both_w))
    return closed


def jumper(name, low, ease, cloth, trim, end=None, gap=0, edge=0.024, flare=0, hem=0.035, cuff=0.055, neckcut=0.004, sleeve=1.0, tiles=(8, 3, 5), placket=0, band=0.011):
    """A loose top: cardigan (gap), pullover, coat (flare). Returns the closed shape to put things on."""
    end = end or wrist.x + 0.022
    rows = torso_rows(low, ease, flare)
    solids = [loft(rows)]
    for s in (1, -1):
        out = []
        for x, r in ((0.03, 0.062), (ua.x, 0.074), (ua.x + 0.07, 0.069), (ua.x + 0.16, 0.06 * sleeve), (ua.x + 0.26, 0.064 * sleeve), (wrist.x - 0.07, 0.068 * sleeve), (wrist.x - 0.03, 0.06 * sleeve), (wrist.x + 0.06, 0.052 * sleeve)):
            out.append([V((s * x, ua.y + math.cos(a) * r * s, ua.z - (0.01 if x > ua.x + 0.1 else 0) + math.sin(a) * r)) for a in circle(28)])
        solids.append(loft(out))
    bm, closed = melt(solids)
    cut(bm, (0, 0, low), DOWN)
    cut(bm, (end, 0, 0), X)
    cut(bm, (-end, 0, 0), -X)
    neckhole(bm, neck + neckcut)
    front = lambda c: c.y < cy - 0.03
    for x in [gap, gap + edge, -gap, -gap - edge] if gap else [placket, -placket] if placket else []:
        cut(bm, (x, 0, 0), X, False)
    cut(bm, (0, 0, low + hem), UP, False)
    cut(bm, (end - cuff, 0, 0), X, False)
    cut(bm, (-end + cuff, 0, 0), X, False)
    if gap:
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if abs(f.calc_center_median().x) < gap and front(f.calc_center_median())], context='FACES')
    isT = lambda c: (gap and abs(c.x) < gap + edge or (placket and abs(c.x) < placket)) and front(c) or c.z < low + hem or abs(c.x) > end - cuff
    for f in bm.faces:
        f.material_index = 1 if isT(f.calc_center_median()) else 0
    bm.normal_update()
    for v, n in [(v, v.normal.copy()) for v in bm.verts if any((f.material_index for f in v.link_faces))]:
        v.co += n * (band * 0.55 if abs(v.co.x) < end - cuff - 0.001 and v.co.z > low + hem + 0.001 else band)

    def at(c, m):
        if abs(m.x) > ua.x + 0.045:
            return (math.atan2(c.z - ua.z, c.y - ua.y) / (2 * math.pi) % 1, abs(c.x) * tiles[2], tiles[1])
        return (around(c - V((0, cy, 0))), c.z * tiles[2], tiles[0])
    uv_round(bm, at)
    thick(finish(name, bm, [cloth, trim], both_w))
    return closed


def legs_at(z, s):
    p = [v.co for v in bm0.verts if abs(v.co.z - z) < 0.022 and 0.004 < v.co.x * s < 0.24]
    x0, x1, y0, y1 = (min((q.x for q in p)), max((q.x for q in p)), min((q.y for q in p)), max((q.y for q in p)))
    return ((x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2, (y1 - y0) / 2)


def trousers(name, bottom, ease, cloth, trim, cuff=0.03, wide=0, tiles=(4, 4)):
    rows = []
    for z in (hip - 0.118, hip - 0.085, hip - 0.04, hip, hip + 0.05, WAIST + 0.03):
        rr = even([radius(V((math.cos(a), math.sin(a), 0)), max(z, hip - 0.05)) for a in a_], 3)
        rows.append([V((math.cos(a) * (q + ease), math.sin(a) * (q + ease), z)) for a, q in zip(a_, rr)])
    solids = [loft(rows)]
    for s in (1, -1):
        out = []
        for i in range(9):
            z = hip - 0.05 + (bottom - 0.02 - hip + 0.05) * i / 8
            x, y, rx, ry = legs_at(max(z, LIFT + 0.1), s)
            e = ease + wide * i / 8
            if i < 2 and BROAD:
                far = abs(x) + rx
                rx = min(rx, 0.076)
                x = s * (far - rx)
            elif i < 2:
                rx, x = (min(rx, 0.076), s * 0.08)
            out.append([V((x + math.cos(a) * (rx + e * 0.8) + s * e * 0.25, y + math.sin(a) * (ry + e), z)) for a in circle(28)])
        solids.append(loft(out))
    solids.append(loft([[V((math.cos(a) * q, cy + 0.012 + math.sin(a) * (q + 0.035), z)) for a in circle(20)] for z, q in ((hip - 0.125, 0.022), (hip - 0.105, 0.05), (hip - 0.07, 0.06), (hip - 0.03, 0.06))]))
    bm, closed = melt(solids, soft=6)
    cut(bm, (0, 0, bottom), DOWN)
    cut(bm, (0, 0, WAIST + 0.005), UP)
    cut(bm, (0, 0, bottom + cuff), UP, False)
    for f in bm.faces:
        f.material_index = 1 if f.calc_center_median().z < bottom + cuff else 0
    bm.normal_update()
    for v, n in [(v, v.normal.copy()) for v in bm.verts if any((f.material_index for f in v.link_faces))]:
        v.co += n * 0.007
    uv_round(bm, lambda c, m: (math.atan2(c.y - 0.02, c.x - math.copysign(0.085, m.x)) / (2 * math.pi) % 1, c.z * tiles[1], tiles[0] * 0.7))
    thick(finish(name, bm, [cloth, trim]), 0.007)
    return closed


def skirt(name, top, hem, rx, ry, mats, split=0.8, wave=(9, 0.018), ease=0.012, tiles=(8, 4, 6), bend=0.8, N=72):
    ring = []
    for r in range(11):
        t = r / 10
        z = top + (hem - top) * t
        row = []
        for i, a in enumerate(circle(N)):
            d = V((math.cos(a), math.sin(a), 0))
            full = 1 / math.sqrt((d.x / rx) ** 2 + (d.y / ry) ** 2)
            r0 = radius(d, top) + ease
            rad = r0 + (full - r0) * min(1, t * 1.15) ** bend
            if z > hip - 0.32:
                rad = max(rad, radius(d, z) + ease + (0.006 if z < hip - 0.1 else 0))
            rad *= 1 + wave[1] * t * math.sin(a * wave[0])
            row.append(V((d.x * rad, d.y * rad, z)))
        ring.append(row)
    bm = loft(ring, False)
    lim = top + (hem - top) * split
    for f in bm.faces:
        f.material_index = 1 if len(mats) > 1 and f.calc_center_median().z < lim else 0
    uv_round(bm, lambda c, m: (around(c), c.z * tiles[1] if m.z > lim or len(mats) < 2 else (c.z - hem) / ((top - hem) * (1 - split)), tiles[0] if m.z > lim or len(mats) < 2 else tiles[2]))
    return finish(name, bm, mats, sway)


def rollneck(c, r=0.0115):
    z = neck + 0.012
    p = []
    for a in circle(28):
        d = V((math.cos(a), math.sin(a), 0))
        k = radius(d, z) + 0.01
        p.append(V((d.x * k, d.y * k, z + 0.012 * d.y)))
    finish('RollNeck', tube(p, r), [c])
SOCK = []
BARE = []
CROTCH = min((v.co.z for v in bm0.verts if abs(v.co.x) < 0.012 and v.co.z > knee))


def socks(top, m, cuff=None, low=None, off=0.009, at=None):
    SOCK.append(top)
    shell('Socks', [((0, 0, top), UP), ((0, 0, low or LIFT + 0.045), DOWN)], lambda c: off, [m], keep=lambda c: abs(c.x) < 0.25, at=at or (lambda c, q: (0.5, (c.z - top) * 4.6, 1)))
    if cuff:
        shell('SockCuff', [((0, 0, top + 0.006), UP), ((0, 0, top - 0.026), DOWN)], lambda c: off + 0.0045, [cuff], keep=lambda c: abs(c.x) < 0.25, smooth=0)


def tights(m, top=None):
    shell('Tights', [((0, 0, top or hip - 0.175), UP), ((0, 0, LIFT + 0.045), DOWN)], lambda c: 0.0035, [m], keep=lambda c: abs(c.x) < 0.25, smooth=1, weights=tight)


def foot(s):
    pts = [v.co.copy() for v in bm0.verts if v.co.z < LIFT + 0.082 and v.co.x * s > 0]
    return (pts, sum(pts, V()) / len(pts), min((p.y for p in pts)), max((p.y for p in pts)))


def hull(ps):
    bm = bmesh.new()
    [bm.verts.new(p) for p in ps]
    bmesh.ops.convex_hull(bm, input=bm.verts[:])
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def shoes(kind, main, cap, heel, sole, lace='#f6efe2', high=0.07, fat=1.12):
    """sneaker / plain / strap / slipper; returns {side: (shape, mid, front, back)}"""
    out = {}
    for s, side in ((1, 'L'), (-1, 'R')):
        pts, mid, y0, y1 = foot(s)
        wt = {f'J_Bip_{side}_Foot': 1}
        grow = lambda p, k, kz=1.06: V((mid.x + (p.x - mid.x) * k * 1.1, mid.y + (p.y - mid.y) * k, (p.z - LIFT) * kz + LIFT))
        bm = hull([grow(p, fat, 1.06 if kind != 'slipper' else 1.3) for p in pts])
        capy = y0 + (y1 - y0) * 0.24
        cut(bm, (0, capy, 0), V((0, 1, 0)), False)
        cut(bm, (0, y1 - 0.035, 0), V((0, 1, 0)), False)
        cut(bm, (0, 0, LIFT + high), UP)
        for f in bm.faces:
            y = f.calc_center_median().y
            f.material_index = 1 if y < capy else 2 if y > y1 - 0.035 else 0
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        top = BVHTree.FromBMesh(bm)
        finish('Shoes' + side, bm, [mat('Shoes', c=main), mat('ShoesCap', c=cap), mat('ShoesHeel', c=heel)], wt, kind == 'slipper')
        flat = [grow(p, fat + 0.09) for p in pts if p.z < LIFT + 0.05]
        sh = lambda p, k, z: V((mid.x + (p.x - mid.x) * k, mid.y + (p.y - mid.y) * k, z))
        finish('ShoesSole' + side, hull([sh(p, 1, z) for p in flat for z in (0.006, 0.03)] + [sh(p, 0.94, 0) for p in flat] + [sh(p, 0.955, 0.037) for p in flat]), [mat('ShoesSole', c=sole)], wt, False)
        bars = range(4) if kind == 'sneaker' else [2.2] if kind == 'strap' else []
        for i in bars:
            y = capy + 0.012 + 0.02 * i
            wide, fatb = (0.0095, 0.0045) if kind == 'sneaker' else (0.0125, 0.009)
            row = []
            for j in range(-2, 3) if kind == 'sneaker' else range(-3, 4):
                h = top.ray_cast(V((mid.x + j * wide, y, 0.4)), DOWN)[0]
                if h:
                    row.append(h + UP * 0.003)
            if len(row) > 2:
                finish('ShoesLace' + side, hull_none(loft([[p + V((0, fatb * math.cos(q), 0.004 * math.sin(q))) for q in circle(6)] for p in row])), [mat('ShoesLace', c=lace)], wt)
        out[side] = (top, mid, y0, y1)
    return out


def hull_none(bm):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def shafts(top, ease, m, trim):
    for s, side in ((1, 'L'), (-1, 'R')):
        rows = []
        for z in (LIFT + 0.035, LIFT + 0.075, LIFT + 0.12, (top + LIFT + 0.12) / 2, top - 0.022, top - 0.021, top):
            x, y, rx, ry = legs_at(max(z, LIFT + 0.1), s)
            e = ease + (0.006 if z > top - 0.0215 else 0)
            rows.append([V((x + math.cos(a) * (rx + e), y + math.sin(a) * (ry + e), z)) for a in circle(24)])
        bm = loft(rows, False)
        for f in bm.faces:
            f.material_index = 1 if f.calc_center_median().z > top - 0.022 else 0
        thick(finish('ShoesShaft' + side, hull_none(bm), [m, trim]), 0.006)


def toe(name, shape, s, dx, dy, r, c, lift=0):
    """a ball on the front of a shoe"""
    top, mid, y0, _ = shape
    h = top.ray_cast(V((mid.x + dx, y0 + dy, 0.4)), DOWN)[0]
    q = bmesh.new()
    bmesh.ops.create_uvsphere(q, u_segments=10, v_segments=6, radius=1)
    r = (r,) * 3 if isinstance(r, float) else r
    for v in q.verts:
        v.co = V((v.co.x * r[0], v.co.y * r[1], v.co.z * r[2])) + h + UP * lift
    finish(name, q, [mat(name, c=c)], {f"J_Bip_{('L' if s > 0 else 'R')}_Foot": 1})


def pixels(name, tr, x, z, rows, cell, c, out=0.003):
    bm = bmesh.new()
    w = len(rows[0])
    for i, row in enumerate(rows):
        for j, k in enumerate(row):
            if k != '#':
                continue
            p, n, _, _ = tr.ray_cast(V((x + (j - (w - 1) / 2) * cell, -1, z - i * cell)), V((0, 1, 0)))
            q = bmesh.new()
            bmesh.ops.create_cube(q, size=1)
            for v in q.verts:
                v.co = V((v.co.x * cell * 1.02, v.co.y * 0.012, v.co.z * cell * 1.02)) + p + V((0, -out, 0))
            t = bpy.data.meshes.new('t')
            q.to_mesh(t)
            q.free()
            bm.from_mesh(t)
    finish(name, bm, [mat(name, c=c)], smooth=False)


def undress(torso=True, arms=0, legs=None, feet=True):
    if SOCK:
        legs = [(a, max(b, SOCK[0] - 0.012)) for a, b in legs or [(LIFT + 0.05, 0)]]
    'the skin under the clothes goes: arms = up to this x, legs = [(low, high), ...]'
    bm = bmesh.new()
    bm.from_mesh(body.data)

    def h(c):
        if any((lo < c.z < hi for lo, hi in BARE)):
            return False
        if abs(c.x) < 0.1 and hip - 0.15 < c.z < neck - 0.03 or (0.09 < abs(c.x) < arms and c.z > hip + 0.1):
            return True
        if feet and c.z < LIFT + 0.055:
            return True
        return abs(c.x) < 0.25 and any((a < c.z < b for a, b in legs or []))
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index in skin_i and all((h(v.co) for v in f.verts))], context='FACES')
    bm.to_mesh(body.data)
    bm.free()


def shorts(c='#6f7a8c'):
    shell('Shorts', [((0, 0, hip + 0.05), UP), ((0, 0, hip - 0.19), DOWN)], lambda q: 0.006, [mat('Shorts', c=c)], keep=lambda q: abs(q.x) < 0.2, weights=under_w)


def fitted(name, m, low, arm_to, off, high=None, smooth=6, tiles=(8, 4)):
    return shell(name, [((0, 0, high or neck - 0.012), UP), ((0, 0, low), DOWN), ((arm_to, 0, 0), X), ((-arm_to, 0, 0), -X)], off if callable(off) else lambda c: off, [m], smooth=smooth, at=lambda c, q: (around(c), c.z * tiles[1], tiles[0]))


which = sys.argv[-2]
for f in sorted(Path(sys.argv[-3]).glob('*.py')):
    exec(compile(f.read_text(encoding='utf-8'), str(f), 'exec'))
globals()[which]()
swing_bones()
uvn = body.data.uv_layers.active.name
new = [o for o in coll.objects if o.type == 'MESH' and any((m in _m.values() for m in o.data.materials))]
tris = sum((len(p.vertices) - 2 for o in new for p in o.data.polygons))
for o in new:
    u = o.data.uv_layers.active or o.data.uv_layers.new()
    u.name = uvn
    for m in list(o.modifiers):
        o.modifiers.remove(m)
for o in bpy.data.objects:
    o.select_set(o in new or o == body)
bpy.context.view_layer.objects.active = body
bpy.ops.object.join()


def hidden(keep='Shorts'):
    """What no camera can see goes: skin and inner layers under other cloth can then never cut through it. A margin stays along
    each edge, wider on her legs because a skirt swings. Rays: every side and above, not from below."""
    bm = bmesh.new()
    bm.from_mesh(body.data)
    bm.faces.ensure_lookup_table()
    nm = [m.name if m else '' for m in body.data.materials]
    skip = [any((k in n for k in ('Hair', 'CatEar', 'RatEar', 'Glasses', 'Onepiece'))) for n in nm]
    piece = [n.split('Trim_')[0].split('_01_CLOTH')[0] for n in nm]
    fs = [f for f in bm.faces if not skip[f.material_index]]
    vs = [v.co.copy() for v in bm.verts]
    bv = BVHTree.FromPolygons(vs, [[v.index for v in f.verts] for f in fs])
    rays = []
    for i in range(48):
        z = 1 - 2 * (i + 0.5) / 48
        a = i * 2.39996
        r = math.sqrt(1 - z * z)
        if z > -0.3:
            rays.append(V((math.cos(a) * r, math.sin(a) * r, z)))
    seen, dark = ({}, [])
    for f in fs:
        c = f.calc_center_median()
        n = f.normal
        if any((bv.ray_cast(c + d * 0.0015 + n * (0.0008 if n.dot(d) > 0 else -0.0008), d, 3)[0] is None for d in rays)):
            seen.setdefault(piece[f.material_index], []).append(c)
        else:
            dark.append((f, c))
    trees = {}
    for k, cs in seen.items():
        t = KDTree(len(cs))
        [t.insert(c, i) for i, c in enumerate(cs)]
        t.balance()
        trees[k] = t
    gone = []
    for f, c in dark:
        k = piece[f.material_index]
        if keep in k:
            continue
        if k not in trees or trees[k].find(c)[2] > (0.018 if c.z > hip - 0.02 and 'SKIN' in k else 0.11 if abs(c.x) < 0.26 and c.z < hip - 0.02 and ('Bottoms' not in k or 'Under' in k) else 0.035):
            gone.append(f)
    print('HIDDEN', len(gone), 'of', len(fs))
    bmesh.ops.delete(bm, geom=gone, context='FACES')
    bm.to_mesh(body.data)
    bm.free()
hidden()
loose = [v.index for v in body.data.vertices if not v.groups]
known = {g.index for g in body.vertex_groups}
assert all((q.group in known for v in body.data.vertices for q in v.groups)), 'weights of unknown bones'
print('OUTFIT', which, 'triangles', tris, 'pieces', len(new), 'corners without a bone', len(loose))
print('EXPORT', bpy.ops.export_scene.vrm(filepath=sys.argv[-1]))
print('SEWN')
