"""
Runs INSIDE Blender (headless): the detailed painted mesh TRELLIS made -> the blocky, crisp model a video uses.

    blender -b --factory-startup --python pipeline/blocky_model.py -- <painted.glb> <drawing.png> <out.glb> <faces> [motion]

A few hundred flat faces, at most COLOURS colours in a small pixel texture (nearest filtering): colours on the corners
of a 3000-face mesh blurred into each other. With a motion (model3d.motion) the model also gets two shape keys that
blender_cast plays: "up" / "down" (a flyer's wings) or "left" / "right" (a swimmer's tail).
Prints "MOTION=<motion>" when it got them.
"""
import math
import sys

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

COLOURS, SIZE = 8, 128
SAME = 0.13          # two colours closer than this (0-1 RGB) are one
SPECK = 0.004        # a patch smaller than this share of the surface is a stray speck (a thin line: up to LINE)...
LINE = 0.015
EYE = 0.0003         # ...unless it's a compact, much darker / lighter spot at least this big: an eye
WINGSPAN = 1.3       # wings: at least this many times wider than the body
INK = 0.10           # darker than this is black: an eye, a nose - never lifted, never merged into a dark brown
LUM = np.array((0.2126, 0.7152, 0.0722), np.float32)


def srgb(c):
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * np.clip(c, 0.0031308, None) ** (1 / 2.4) - 0.055)


def painted(path):
    """The mesh: points, triangles, colour per point (sRGB) and the surface round each point."""
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    bpy.ops.import_scene.gltf(filepath=path)
    o = next(x for x in bpy.data.objects if x.type == "MESH")
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    me = o.data
    att = me.color_attributes[0]
    col = np.empty(len(att.data) * 4, np.float32)
    att.data.foreach_get("color", col)
    col = col.reshape(-1, 4)[:, :3]
    if att.domain == "CORNER":
        at = np.empty(len(me.loops), np.int32)
        me.loops.foreach_get("vertex_index", at)
        per = np.zeros((len(me.vertices), 3), np.float32)
        per[at] = col
        col = per
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    me.calc_loop_triangles()
    tri = np.array([t.vertices for t in me.loop_triangles])
    a, b, c = (co[tri[:, k]] for k in range(3))
    size = np.linalg.norm(np.cross(b - a, c - a), axis=1) / 6
    area = np.zeros(len(co))
    for k in range(3):
        np.add.at(area, tri[:, k], size)
    return o, co, tri, srgb(np.clip(col, 0, 1)), area


def quantiles(v, w, at=(0.3, 0.5, 0.7)):
    order = np.argsort(v)
    return np.interp(at, np.cumsum(w[order]) / w.sum(), v[order])


def hue(c, w=1.0):
    """Each colour's hue and strength as a point on the colour wheel, and the hue of all of them together."""
    z = c @ np.exp(2j * np.pi * np.arange(3) / 3)
    return z, (z * w).sum() / max(1e-6, (np.abs(z) * w).sum())


def like_drawing(col, area, drawing):
    """TRELLIS paints the bare surface colour, without the light the drawing was drawn in: a light blue bird came out a
    strong mid blue. One curve lifts all colours to the drawing's brightness, then they get its strength (how far from
    grey). Near black stays black (eyes), and it never darkens: on a white thing only the drawing's dark parts can be
    told from its white background."""
    im = bpy.data.images.load(drawing)
    p = np.empty(len(im.pixels), np.float32)
    im.pixels.foreach_get(p)
    p = p.reshape(-1, im.channels)[::4, :3]
    p = p[(p.max(1) - p.min(1) > 0.12) | (p.min(1) < 0.75)]
    if len(p) < 2000:
        return col

    def strength(c, w):
        return float(quantiles((c.max(1) - c.min(1)) / np.maximum(c.max(1), 0.05), w)[1])
    flat = np.ones(len(p))
    want, have = quantiles(p @ LUM, flat), quantiles(col @ LUM, area)
    g = float(np.mean(np.log(np.clip(want, 0.02, 0.97)) / np.log(np.clip(have, 0.02, 0.97))))
    # (a hedgehog came out nearly black all over: lifted more, and only what is black next to IT counts as black)
    g = min(1.0, max(0.6 if have[1] > 0.12 else 0.4, g))
    ink = min(INK, 0.4 * have[1])
    lum = (col @ LUM)[:, None]
    lit = np.clip((lum - ink / 2) / ink, 0, 1)
    col = col + (np.clip(col, 0, 1) ** g - col) * lit
    lum = (col @ LUM)[:, None]
    # only for a strongly coloured thing: a grey pigeon's "strength" is noise, and its red feet went pale
    strong, asked = strength(col, area), strength(p, flat)
    k = min(1.4, max(0.6, asked / max(strong, 0.1))) if max(strong, asked) > 0.4 else 1.0
    print(f"[blocky] brightness {have.round(2)} -> {want.round(2)} in the drawing: curve {g:.2f}, strength {k:.2f}")
    col = np.clip(lum + (col - lum) * k, 0, 1)
    # TRELLIS also turns a colour (a blue butterfly came out teal, 18 degrees off): turned back when the thing has one
    # hue - of a many-coloured one the drawing shows only one side. Last: the curve above shifts the hue too
    z, got = hue(col, area)
    asked = hue(p)[1]
    turn = float(np.angle(asked / got)) if min(abs(asked), abs(got)) > 0.9 else 0.0
    if 0.05 < abs(turn) < 0.5:
        print(f"[blocky] hue turned by {math.degrees(turn):.0f} degrees")
        rest = col.mean(1, keepdims=True)
        turned = z[:, None] * np.exp(1j * turn) * np.exp(-2j * np.pi * np.arange(3) / 3)
        col = np.clip(rest + 2 / 3 * turned.real, 0, 1)
    return col


def palette(col, area):
    """(the few colours, which one each point has). Started far apart, so small dark eyes keep a colour of their own."""
    c = [col[int(np.argmax(area))]]
    for _ in range(COLOURS - 1):
        far = np.min([((col - x) ** 2).sum(1) for x in c], axis=0)
        c.append(col[int(np.argmax(far))])
    c = np.array(c)
    for _ in range(12):
        lab = np.argmin(((col[:, None] - c[None]) ** 2).sum(2), axis=1)
        for k in set(lab):
            c[k] = np.median(col[lab == k], axis=0)
    big = sorted(range(COLOURS), key=lambda k: -area[lab == k].sum())
    ink = c @ LUM < INK
    for i, k in enumerate(big):                  # a colour you can hardly tell from a bigger one becomes that one
        twin = next((b for b in big[:i] if (lab == b).any() and ink[k] == ink[b]
                     and np.linalg.norm(c[k] - c[b]) < SAME), None)
        if twin is not None:
            lab[lab == k] = twin
    return c, lab


def patches(lab, edges):
    """Which patch of one colour each point is in (union-find over the edges inside one colour)."""
    up = np.arange(len(lab))
    inside = edges[lab[edges[:, 0]] == lab[edges[:, 1]]]
    while True:
        low = np.minimum(up[inside[:, 0]], up[inside[:, 1]])
        new = up.copy()
        np.minimum.at(new, inside[:, 0], low)
        np.minimum.at(new, inside[:, 1], low)
        new = new[new]
        if (new == up).all():
            return up
        up = new


def clean(co, lab, c, area, edges):
    """Smooth colour borders, no stray specks; eyes stay."""
    both = np.vstack([edges, edges[:, ::-1]])
    for _ in range(2):                           # each point takes the colour most of its neighbours have
        votes = np.zeros((len(lab), len(c)), np.float32)
        np.add.at(votes, (np.arange(len(lab)), lab), 1.5)
        np.add.at(votes, (both[:, 0], lab[both[:, 1]]), 1)
        lab = np.argmax(votes, axis=1)
    whole = area.sum()
    for _ in range(3):                           # a speck can sit in another speck: a few rounds
        patch = patches(lab, edges)
        size = np.bincount(patch, area, len(lab))
        for k in [k for k in np.unique(patch) if size[k] < LINE * whole]:
            here = patch == k
            rim = lab[both[here[both[:, 0]] & ~here[both[:, 1]], 1]]
            if not len(rim):                     # a small loose part (a button, a claw) keeps its colour
                continue
            around = int(np.bincount(rim).argmax())
            span = np.linalg.norm(co[here].max(0) - co[here].min(0))
            if size[k] > max(SPECK * whole, 0.1 * span ** 2):
                continue
            # an eye is a round spot; a crease in the paint is a thin line
            if size[k] > max(EYE * whole, 0.2 * span ** 2) \
                    and np.linalg.norm(c[lab[here][0]] - c[around]) > 0.3:
                continue
            lab[here] = around
    return lab


def blocky(o, faces):
    """The mesh itself, decimated to flat faces, unwrapped."""
    weld = o.modifiers.new("w", "WELD")
    weld.merge_threshold = 1e-5
    bpy.ops.object.modifier_apply(modifier="w")
    dec = o.modifiers.new("d", "DECIMATE")
    dec.ratio = min(1.0, faces / max(1, len(o.data.polygons)))
    bpy.ops.object.modifier_apply(modifier="d")
    me = o.data
    me.polygons.foreach_set("use_smooth", [False] * len(me.polygons))
    while me.color_attributes:
        me.color_attributes.remove(me.color_attributes[0])
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.02)
    bpy.ops.object.mode_set(mode="OBJECT")
    return me


def bake(me, co, tri, cols, lab, keep):
    """The pixel texture: every texel takes the colour of the detailed mesh's nearest point, then the ragged colour
    borders are smoothed: a texel takes the colour at least 5 of its 8 neighbours have (keep = points of small patches
    such as eyes, left alone)."""
    verts = [Vector(v) for v in co.tolist()]
    tree = BVHTree.FromPolygons(verts, tri.tolist())
    uv = me.uv_layers.active.data
    pick, done = np.full((SIZE, SIZE), -1), np.zeros((SIZE, SIZE), bool)      # -1: no part of the model
    me.calc_loop_triangles()
    for t in me.loop_triangles:
        a, b, c = (np.array(uv[i].uv) * SIZE for i in t.loops)
        p, q, r = (me.vertices[i].co for i in t.vertices)
        det = (b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])
        if abs(det) < 1e-9:
            continue
        lo = np.clip(np.minimum(np.minimum(a, b), c) - 1, 0, SIZE - 1).astype(int)
        hi = np.clip(np.maximum(np.maximum(a, b), c) + 1, 0, SIZE - 1).astype(int)
        for y in range(lo[1], hi[1] + 1):
            for x in range(lo[0], hi[0] + 1):
                dx, dy = x + 0.5 - a[0], y + 0.5 - a[1]
                u = (dx * (c[1] - a[1]) - (c[0] - a[0]) * dy) / det
                v = ((b[0] - a[0]) * dy - dx * (b[1] - a[1])) / det
                inside = u >= 0 and v >= 0 and u + v <= 1
                if not inside and (done[y, x] or min(u, v) < -0.6 or u + v > 1.6):     # a texel of padding
                    continue
                u, v = max(0.0, min(1.0, u)), max(0.0, min(1.0, v))
                s = max(1.0, u + v)
                at = tree.find_nearest(p + (q - p) * (u / s) + (r - p) * (v / s))
                near = min(tri[at[2]], key=lambda i: (verts[i] - at[0]).length_squared)
                pick[y, x] = near
                done[y, x] |= inside
    has, own = pick >= 0, keep[pick]
    tex = np.where(has, lab[pick], -1)
    ways = [(y, x) for y in (-1, 0, 1) for x in (-1, 0, 1) if y or x]
    for _ in range(2):
        near = np.stack([np.where(np.roll(done, w, (0, 1)), np.roll(tex, w, (0, 1)), -1) for w in ways])
        votes = np.stack([(near == k).sum(0) for k in range(len(cols))])
        tex = np.where(done & ~own & (votes.max(0) >= 5), votes.argmax(0), tex)
    img = np.ones((SIZE, SIZE, 4), np.float32)
    img[..., :3] = cols[np.where(has, tex, np.bincount(lab).argmax())]       # the rest: the main colour
    im = bpy.data.images.new("blocky", SIZE, SIZE)
    im.pixels.foreach_set(img.ravel())
    im.pack()
    return im


def points(me):
    return np.array([v.co for v in me.vertices])


def thickness(p, bins):
    """How thick the slice of points in each bin is (its thin way): a body is thick both ways, a wing or a fin isn't."""
    out = []
    for k in range(bins.max() + 1):
        q = p[bins == k]
        out.append(math.sqrt(max(0.0, np.linalg.eigvalsh(np.cov(q.T))[0])) if len(q) > 3 else 0.0)
    return np.array(out)


def key(o, name, p):
    kb = o.shape_key_add(name=name, from_mix=False)
    kb.data.foreach_set("co", p.astype(np.float32).ravel())
    kb.value = 0.0                               # Blender 5 adds it switched on


def lean(q, angle):
    """Points turned about the x axis (positive: the top goes forward)."""
    c, s = math.cos(angle), math.sin(angle)
    return np.stack([q[:, 0], q[:, 1] * c - q[:, 2] * s, q[:, 1] * s + q[:, 2] * c], axis=1)


def wings(o, hi):
    """"up" / "down" keys for a model drawn from the front with its wings out. The wings are never drawn as level as
    asked (a pigeon's were 52 degrees up), so their angle is measured and they're set level first. False = no wings."""
    me = o.data
    p = points(me)
    size = np.ptp(hi, axis=0)
    butterfly = size[1] < 0.3 * min(size[0], size[2])        # drawn like a picture on a wall, wings facing us
    if butterfly:                                # laid on its belly for this, then it flies half upright
        p, hi = lean(p, math.pi / 2), lean(hi, math.pi / 2)
    cx = (hi[:, 0].max() + hi[:, 0].min()) / 2
    half = (hi[:, 0].max() - hi[:, 0].min()) / 2
    slices = thickness(hi[:, 1:], np.minimum(23, np.abs(hi[:, 0] - cx) / half * 24).astype(int))
    body = next((k for k, t in enumerate(slices) if t < 0.5 * slices[:8].max()), 24) / 24 * half
    if butterfly:                                # its body is as thin as its wings
        body = 0.08 * half
    print(f"[blocky] {half / max(body, 1e-6):.1f}x as wide as its body")
    if half < WINGSPAN * body:
        return False
    root, mid = body, body + (half - body) * 0.5

    def turned(q, inner, outer, rest=(0.0, 0.0), zr=0.0):
        """Each wing turned about its root, its outer half a little more (a wing folds as it beats)."""
        r = q.copy()
        for i, (x, _, z) in enumerate(q):
            out, side = abs(x - cx), int(x > cx)
            if out <= root or fixed[i]:
                continue
            a = inner - rest[side]
            near, far, h = min(out, mid) - root, max(0.0, out - mid), z - zr
            nx, nz = root + near * math.cos(a), zr + near * math.sin(a)
            if far:
                a += outer
                nx, nz = nx + far * math.cos(a), nz + far * math.sin(a)
            r[i, 0] = cx + (1 if side else -1) * (nx - h * math.sin(a))
            r[i, 2] = nz + h * math.cos(a)
        return r

    out = np.abs(hi[:, 0] - cx)
    zr = float(hi[(out > root) & (out < root + 0.2 * (half - root)), 2].mean())
    rest = []
    for right in (False, True):
        tip = hi[(out > 0.8 * half) & ((hi[:, 0] > cx) == right)]
        rest.append(math.atan2(tip[:, 2].mean() - zr, np.abs(tip[:, 0] - cx).mean() - root) if len(tip) else 0.0)
    print(f"[blocky] wings drawn at {[round(math.degrees(r)) for r in rest]} degrees")
    # a wide tail (far below the wings' line) isn't part of them
    tall = np.ptp(hi[out <= root, 2])
    off, a = np.abs(p[:, 0] - cx), np.array(rest)[(p[:, 0] > cx).astype(int)]
    fixed = (off < 0.6 * half) & ((p[:, 2] - zr) * np.cos(a) - (off - root) * np.sin(a) < -0.4 * tall) & (not butterfly)
    level = turned(p, 0.0, 0.0, rest, zr)
    up, down = (60, -25) if butterfly else (34, -28)
    for name, q in (("Basis", level), ("up", turned(level, math.radians(up), math.radians(14), zr=zr)),
                    ("down", turned(level, math.radians(down), math.radians(-18), zr=zr))):
        q = lean(q, math.radians(-40)) if butterfly else q
        if name == "Basis":
            me.vertices.foreach_set("co", q.astype(np.float32).ravel())
        key(o, name, q)
    return True


def tail(o, hi):
    """"left" / "right" keys for a fish, turned to face -y like everything that moves (the thick end is the head)."""
    me = o.data
    p = points(me)
    ax = int(np.ptp(hi[:, 1]) > np.ptp(hi[:, 0]))
    lo, size = hi[:, ax].min(), np.ptp(hi[:, ax])
    slices = thickness(hi[:, [1 - ax, 2]], np.minimum(7, (hi[:, ax] - lo) / size * 8).astype(int))
    head_low = slices[:3].sum() > slices[5:].sum()
    # the head goes to -y: 0 = it's there, 1 = half a turn, else a quarter either way
    x, y = p[:, 0].copy(), p[:, 1].copy()
    if ax == 0:
        p[:, 0], p[:, 1] = (-y, x) if head_low else (y, -x)
    elif not head_low:
        p[:, 0], p[:, 1] = -x, -y
    print(f"[blocky] the head is at {'low' if head_low else 'high'} {'xy'[ax]}")
    me.vertices.foreach_set("co", p.astype(np.float32).ravel())
    key(o, "Basis", p)
    bend = np.clip((p[:, 1] - p[:, 1].min()) / size - 0.35, 0, 1) / 0.65
    for name, side in (("left", -1), ("right", 1)):
        q = p.copy()
        q[:, 0] += side * 0.24 * size * bend ** 2
        key(o, name, q)
    return True


def main(src, drawing, out, faces, motion=""):
    o, co, tri, col, area = painted(src)
    edges = np.unique(np.sort(np.vstack([tri[:, :2], tri[:, 1:], tri[:, ::2]]), axis=1), axis=0)
    cols, lab = palette(like_drawing(col, area, drawing), area)
    lab = clean(co, lab, cols, area, edges)
    me = blocky(o, int(faces))
    patch = patches(lab, edges)
    im = bake(me, co, tri, cols, lab, np.bincount(patch, area, len(lab))[patch] < 2 * SPECK * area.sum())
    mat = bpy.data.materials.new("blocky")       # blender_models knows it by this name and gives it its glow
    if mat.node_tree is None:
        mat.use_nodes = True
    nt = mat.node_tree
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image, tex.interpolation = im, "Closest"
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    me.materials.clear()
    me.materials.append(mat)
    moves = {"flyer": wings, "swimmer": tail}.get(motion)
    moves = bool(moves) and moves(o, co)
    # no normals in the file: the moving wings' light would stay that of the still model
    bpy.ops.export_scene.gltf(filepath=out, export_format="GLB", export_normals=False, export_morph_normal=False,
                              export_animations=False)
    print(f"[blocky] {len(me.polygons)} faces, {len(set(lab))} colours")
    if moves:
        print(f"MOTION={motion}")


main(*sys.argv[sys.argv.index("--") + 1:])
