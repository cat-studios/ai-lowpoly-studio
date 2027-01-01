"""
Builds and renders one episode inside Blender (run headless by run_episode.py).

    blender -b --factory-startup --python blender_build.py -- resolved.json frames_dir [scene.blend]

Everything is procedural: the set, the placeholder catgirl, every animation and
every camera are generated from the episode JSON. Later, the placeholder can be
swapped for a real rigged model by mapping the same pose channels onto bones.
"""
import bisect
import bpy
import json
import math
import os
import random
import re
import sys
import types
import unicodedata
from pathlib import Path
from mathutils import Euler, Matrix, Quaternion, Vector

PROJECT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import catalog  # noqa: E402  (shared with the web app)
import blender_keys  # noqa: E402
import blender_people  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:]
with open(argv[0], encoding="utf-8") as fh:
    EP = json.load(fh)
FRAMES_DIR = argv[1]
BLEND_OUT = argv[2] if len(argv) > 2 else None

FPS = int(EP.get("fps", 30))
RES_X, RES_Y = EP.get("render_res", [216, 384])
SHOTS = EP["shots"]
# a ready-made place lit as a stage (the talk show, ready_sets.py): its mood light from the first shot,
# unless the script lights that shot itself (a later light change still works as usual)
if SHOTS and (EP.get("set_recipe") or {}).get("shot_light") and not SHOTS[0].get("light"):
    SHOTS[0]["light"] = EP["set_recipe"]["shot_light"]
scene = bpy.context.scene

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)


# --------------------------------------------------------------------------- helpers
def hexcol(h):
    """'#rrggbb' (sRGB) -> linear RGB tuple."""
    if not isinstance(h, str):
        return tuple(h)
    h = h.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255.0
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return tuple(out)


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def smooth(x):
    x = clamp(x)
    return x * x * (3 - 2 * x)


def lerp(a, b, u):
    return a + (b - a) * u


def lerp_angle(a, b, u):
    d = (b - a + math.pi) % (2 * math.pi) - math.pi
    return a + d * u


FOG = {"color": hexcol("#9ec4f0"), "start": 10.0, "end": 30.0}
_MATS = {}


def mat(color, unlit=False):
    color = hexcol(color)
    key = (tuple(round(c, 4) for c in color), unlit)
    if key in _MATS:
        return _MATS[key]
    m = bpy.data.materials.new(f"mat{len(_MATS)}")
    if m.node_tree is None:     # Blender < 5: nodes are off by default (5.x always has them; use_nodes goes in 6.0)
        m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links
    N.clear()
    out = N.new("ShaderNodeOutputMaterial")
    rgba = (*color, 1.0)
    if unlit:
        surf = N.new("ShaderNodeEmission")
        surf.inputs["Color"].default_value = rgba
        surf.inputs["Strength"].default_value = 1.0
    else:
        surf = N.new("ShaderNodeBsdfDiffuse")
        surf.inputs["Color"].default_value = rgba
    L.new(add_fog(N, L, surf.outputs[0]), out.inputs["Surface"])
    m.diffuse_color = rgba
    _MATS[key] = m
    return m


FOG_COLOURS = []     # every fog's colour socket: a shot's "light" turns them all to its sky's horizon colour


def add_fog(N, L, shader_socket):
    """N64-style distance fog: blend a shader toward the fog colour by camera distance."""
    fog = N.new("ShaderNodeEmission")
    fog.inputs["Color"].default_value = (*FOG["color"], 1.0)
    FOG_COLOURS.append(fog.inputs["Color"])
    mix = N.new("ShaderNodeMixShader")
    cam = N.new("ShaderNodeCameraData")
    mr = N.new("ShaderNodeMapRange")
    mr.clamp = True
    mr.inputs["From Min"].default_value = FOG["start"]
    mr.inputs["From Max"].default_value = FOG["end"]
    L.new(cam.outputs["View Distance"], mr.inputs["Value"])
    L.new(mr.outputs["Result"], mix.inputs["Fac"])
    L.new(shader_socket, mix.inputs[1])
    L.new(fog.outputs[0], mix.inputs[2])
    return mix.outputs[0]


OPS = {
    "cube": bpy.ops.mesh.primitive_cube_add,
    "cyl": bpy.ops.mesh.primitive_cylinder_add,
    "cone": bpy.ops.mesh.primitive_cone_add,
    "ico": bpy.ops.mesh.primitive_ico_sphere_add,
    "uv": bpy.ops.mesh.primitive_uv_sphere_add,
    "plane": bpy.ops.mesh.primitive_plane_add,
}


_SHAPES = {}


def prim(kind, name, loc=(0, 0, 0), scale=(1, 1, 1), rot=(0, 0, 0), color="#ffffff",
         parent=None, unlit=False, **kw):
    # a shape is made by Blender's operator once, then copied: every operator call updates the whole scene, so a
    # room with 500 parts took a minute (its matrices are therefore only right after view_layer.update())
    key = (kind, repr(sorted(kw.items())))
    if key not in _SHAPES:
        OPS[kind](**kw)
        made = bpy.context.active_object
        _SHAPES[key] = made.data
        bpy.data.objects.remove(made)
    o = bpy.data.objects.new(name, _SHAPES[key].copy())
    bpy.context.collection.objects.link(o)
    o.location = loc
    o.scale = scale
    o.rotation_euler = rot
    if parent is not None:
        o.parent = parent
    o.data.materials.append(mat(color, unlit))
    return o


def empty(name, parent=None, loc=(0, 0, 0)):
    e = bpy.data.objects.new(name, None)
    scene.collection.objects.link(e)
    e.empty_display_size = 0.1
    e.parent = parent
    e.location = loc
    return e


def checker(name, x0, x1, y0, y1, size, c1, c2, z=0.0):
    verts, faces, idx = [], [], []
    nx, ny = int((x1 - x0) / size), int((y1 - y0) / size)
    for i in range(nx):
        for j in range(ny):
            x, y, b = x0 + i * size, y0 + j * size, len(verts)
            verts += [(x, y, z), (x + size, y, z), (x + size, y + size, z), (x, y + size, z)]
            faces.append((b, b + 1, b + 2, b + 3))
            idx.append((i + j) % 2)
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    me.materials.append(mat(c1))
    me.materials.append(mat(c2))
    for poly, mi in zip(me.polygons, idx):
        poly.material_index = mi
    o = bpy.data.objects.new(name, me)
    scene.collection.objects.link(o)
    return o


SKY_TOP_DIM = 0.72        # a set's own sky without a light change: the top a little deeper than the horizon
SKY_SPAN = 0.55           # the view direction's height where the sky reaches its top colour (about 33 degrees up)


SKY_FLAT = False          # indoors: one flat sky colour (a deep gradient top showed as a dark band over the walls)


def setup_world(ambient="#ffffff", ambient_strength=0.35, top=None, flat=False):
    """top: the sky colour straight up (a gradient down to the fog colour at the horizon, so far things still melt
    into it); None = the fog colour a little deeper. flat: indoors - no gradient."""
    global SKY_FLAT
    SKY_FLAT = flat
    w = bpy.data.worlds.new("World")
    scene.world = w
    if w.node_tree is None:     # Blender < 5: nodes are off by default (5.x always has them; use_nodes goes in 6.0)
        w.use_nodes = True
    N, L = w.node_tree.nodes, w.node_tree.links
    N.clear()
    out = N.new("ShaderNodeOutputWorld")
    from blender_opart import _sock           # ShaderNodeMix sockets by name + type (names differ by version)
    seen = N.new("ShaderNodeBackground")      # what the camera sees: the fog colour at the horizon, deeper above
    tc = N.new("ShaderNodeTexCoord")
    sep = N.new("ShaderNodeSeparateXYZ")
    L.new(tc.outputs["Generated"], sep.inputs[0])
    span = N.new("ShaderNodeMapRange")
    span.inputs["From Min"].default_value, span.inputs["From Max"].default_value = 0.0, SKY_SPAN
    span.clamp = True
    L.new(sep.outputs["Z"], span.inputs["Value"])
    grad = N.new("ShaderNodeMix")
    grad.data_type = "RGBA"
    L.new(span.outputs["Result"], _sock(grad, "Factor", "VALUE"))
    lo, hi = _sock(grad, "A", "RGBA"), _sock(grad, "B", "RGBA")
    lo.default_value = (*FOG["color"], 1)
    hi.default_value = (*(FOG["color"] if flat else hexcol(top) if top else
                          tuple(c * SKY_TOP_DIM for c in FOG["color"])), 1)
    L.new(_sock(grad, "Result", "RGBA", out=True), seen.inputs["Color"])
    amb = N.new("ShaderNodeBackground")       # what lights the scene: flat ambient
    amb.inputs["Color"].default_value = (*hexcol(ambient), 1)
    amb.inputs["Strength"].default_value = ambient_strength
    global WORLD_NODES
    WORLD_NODES = (amb, lo, hi)               # kept so a shot's "light" can dim the ambient light and the sky
    lp = N.new("ShaderNodeLightPath")
    mix = N.new("ShaderNodeMixShader")
    L.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
    L.new(amb.outputs[0], mix.inputs[1])
    L.new(seen.outputs[0], mix.inputs[2])
    L.new(mix.outputs[0], out.inputs["Surface"])


def add_sun(rot=(0.9, 0.2, 0.6), strength=2.2, color="#ffffff"):
    ld = bpy.data.lights.new("sun", "SUN")
    ld.energy = strength
    ld.color = hexcol(color)
    try:
        ld.use_shadow = False   # N64 had no real-time shadows; we use a blob shadow
    except Exception:
        pass
    o = bpy.data.objects.new("sun", ld)
    scene.collection.objects.link(o)
    o.rotation_euler = rot


# --------------------------------------------------------------------------- sets
def set_cafe():
    FOG.update(color=hexcol("#e8c9a0"), start=9.0, end=24.0)
    setup_world("#fff0dd", 0.4, flat=True)
    add_sun((0.8, 0.3, 0.5), 2.0, "#fff2e0")
    checker("floor", -7, 7, -7, 6, 1.0, "#d9b38c", "#8c5a3c")
    prim("cube", "wall_back", (0, 6.1, 2.5), (7, 0.1, 2.5), color="#f2d7b5")
    prim("cube", "wainscot_back", (0, 6.0, 0.6), (7, 0.05, 0.6), color="#a0623d")
    prim("cube", "wall_left", (-7.1, 0, 2.5), (0.1, 6.2, 2.5), color="#ecceaa")
    prim("cube", "wainscot_left", (-7.0, 0, 0.6), (0.05, 6.2, 0.6), color="#a0623d")
    prim("cube", "window", (-2.5, 5.98, 2.7), (1.4, 0.02, 0.8), color="#bfe6ff", unlit=True)
    prim("cube", "window_frame", (-2.5, 6.0, 2.7), (1.55, 0.02, 0.95), color="#ffffff")
    prim("cube", "door", (-6.95, -2.0, 1.2), (0.04, 0.7, 1.2), color="#6b3b22")
    prim("cube", "menu_board", (2.5, 5.98, 2.9), (1.6, 0.03, 0.7), color="#2e3a2e")
    for i, c in enumerate(["#ffd36b", "#ff8fb0", "#9fe0ff"]):
        prim("cube", f"menu_line{i}", (2.5, 5.93, 3.25 - i * 0.32), (1.1 - i * 0.2, 0.01, 0.05),
             color=c, unlit=True)
    # counter + espresso machine
    prim("cube", "counter", (2.5, 3.4, 0.55), (2.2, 0.45, 0.55), color="#8c5a3c")
    prim("cube", "counter_top", (2.5, 3.4, 1.13), (2.3, 0.55, 0.05), color="#f0e6da")
    prim("cube", "espresso", (3.4, 3.5, 1.5), (0.4, 0.3, 0.33), color="#c0c4cc")
    prim("cube", "espresso_top", (3.4, 3.5, 1.86), (0.42, 0.32, 0.04), color="#e04848")
    prim("cyl", "cup", (2.6, 3.2, 1.25), (0.07, 0.07, 0.08), color="#ffffff", vertices=8)
    # tables + stools
    for i, (x, y) in enumerate([(-3.0, 1.5), (-4.0, -3.5), (4.5, -2.5)]):
        prim("cyl", f"table_top{i}", (x, y, 0.95), (0.6, 0.6, 0.04), color="#f0e6da", vertices=10)
        prim("cyl", f"table_leg{i}", (x, y, 0.48), (0.06, 0.06, 0.46), color="#3a2a22", vertices=6)
        for k, a in enumerate((0.3, 2.6)):
            sx, sy = x + math.cos(a) * 0.95, y + math.sin(a) * 0.95
            prim("cyl", f"stool{i}_{k}", (sx, sy, 0.55), (0.25, 0.25, 0.05), color="#e05a5a", vertices=8)
            prim("cyl", f"stool_leg{i}_{k}", (sx, sy, 0.27), (0.04, 0.04, 0.27), color="#3a2a22", vertices=6)
    # hanging lamps
    for i, x in enumerate((-3.0, 0.5, 3.5)):
        prim("cone", f"lamp{i}", (x, 2.0, 4.1), (0.35, 0.35, 0.25), color="#ffe9a8", unlit=True, vertices=6)
        prim("cyl", f"cord{i}", (x, 2.0, 4.7), (0.015, 0.015, 0.4), color="#222222", vertices=4)
    # plants
    for i, (x, y) in enumerate([(-6.2, 5.2), (6.2, 5.2)]):
        prim("cyl", f"pot{i}", (x, y, 0.3), (0.3, 0.3, 0.3), color="#c96a3c", vertices=6)
        prim("ico", f"plant{i}", (x, y, 1.0), (0.55, 0.55, 0.7), color="#4caf50", subdivisions=1)
    return dict(catalog.SETS["cafe"]["marks"])

PARK_TREES = []     # (x, y, leaf radius) of set_park's random trees: cameras must not end up inside one


def set_park():
    FOG.update(color=hexcol("#a8d4ff"), start=8.0, end=34.0)
    setup_world("#e8f4ff", 0.4)
    add_sun((0.7, 0.2, 0.8), 2.2, "#fffbe8")
    prim("cyl", "ground", (0, 0, -0.05), (60, 60, 0.05), color="#5cbf4a", vertices=24)
    prim("cube", "path", (0, 4, 0.005), (1.0, 30, 0.01), color="#e0c38c")
    prim("cyl", "pond", (5.5, 6.0, 0.01), (2.2, 1.5, 0.01), color="#4aa0e8", vertices=10)
    rng = random.Random(7)
    placed = 0
    while placed < 45:
        x, y = rng.uniform(-30, 30), rng.uniform(-6, 40)
        if math.hypot(x, y) < 5 or abs(x) < 1.6 or math.hypot(x - 5.5, y - 6) < 3:
            continue
        s = rng.uniform(0.8, 1.6)
        prim("cyl", f"trunk{placed}", (x, y, 0.6 * s), (0.18 * s, 0.18 * s, 0.6 * s), color="#7a4a2a", vertices=5)
        prim("cone", f"leaves{placed}", (x, y, 2.1 * s), (1.0 * s, 1.0 * s, 1.2 * s),
             color=rng.choice(["#2e8b3e", "#3fa34d", "#267a36"]), vertices=6)
        PARK_TREES.append((x, y, 1.0 * s))
        placed += 1
    # one big hero tree near the "tree" mark
    prim("cyl", "hero_trunk", (-3.2, 4.8, 1.0), (0.3, 0.3, 1.0), color="#7a4a2a", vertices=6)
    prim("ico", "hero_leaves", (-3.2, 4.8, 2.8), (1.6, 1.6, 1.3), color="#3fa34d", subdivisions=1)
    for i, (x, y, s) in enumerate([(-18, 30, 8), (10, 34, 10), (28, 22, 7), (-30, 15, 6)]):
        prim("ico", f"hill{i}", (x, y, -s * 0.3), (s, s, s * 0.6), color="#4aa83c", subdivisions=1)
    prim("cube", "bench_seat", (2.8, 3.0, 0.5), (0.9, 0.3, 0.05), color="#b5651d")
    prim("cube", "bench_back", (2.8, 3.25, 0.85), (0.9, 0.04, 0.25), color="#b5651d")
    for i, dx in enumerate((-0.75, 0.75)):
        prim("cube", f"bench_leg{i}", (2.8 + dx, 3.0, 0.25), (0.05, 0.25, 0.25), color="#444444")
    for i in range(30):
        x, y = rng.uniform(-8, 8), rng.uniform(-3, 10)
        if abs(x) < 1.2:
            continue
        prim("ico", f"flower{i}", (x, y, 0.08), (0.08, 0.08, 0.08),
             color=rng.choice(["#ff6b9d", "#fff06b", "#ffffff", "#c36bff"]), unlit=True, subdivisions=1)
    prim("ico", "sky_sun", (-20, 60, 30), (4, 4, 4), color="#fff6b0", unlit=True, subdivisions=1)
    return dict(catalog.SETS["park"]["marks"])


SETS = {"cafe": set_cafe, "park": set_park}
if EP.get("set", "cafe") in SETS:
    MARKS = SETS[EP.get("set", "cafe")]()
elif EP.get("set_recipe"):            # generated set (sets/<id>.json), embedded by run_episode.py
    import types
    import blender_sets
    MARKS = blender_sets.build(EP["set_recipe"], types.SimpleNamespace(
        prim=prim, empty=empty, mat=mat, add_fog=add_fog, hexcol=hexcol, FOG=FOG,
        setup_world=setup_world, add_sun=add_sun, scene=scene))
    import blender_rooms              # the other walls' things (full_rooms.py)
    blender_rooms.build(types.SimpleNamespace(bpy=bpy, EP=EP, empty=empty, scene=scene))
else:
    raise SystemExit(f"Unknown set '{EP.get('set')}'. Built-in: {', '.join(SETS)}; generated sets live in sets/")
SET_OBJS = [o.name for o in scene.objects]     # the place, as built: the Void hides it (blender_void)


# --------------------------------------------------------------------------- character
DEFAULT_LOOK = {"hair": "#ff8fc8", "skin": "#ffdcc6", "dress": "#2b2f73", "apron": "#ffffff",
                "eyes": "#5a1f7a", "shoes": "#4a2a1f", "inner_ear": "#ffc0d8", "mouth": "#8a2a3a"}
HIP_Z = 0.57


class Rig:
    pass


GROUND_Z = 0.0


def make_shadow(radius, name="blob_shadow"):
    """A blob shadow that stays on the ground (not parented to the character, so it doesn't jump with her)."""
    o = prim("cyl", name, (0, 0, GROUND_Z + 0.012), (radius, radius, 0.005), color="#222222", unlit=True, vertices=12)
    o["r"] = radius
    return o


def write_shadow(shadow, loc, fr, base_z=None):
    """Follow x/y on the ground; shrink while the owner is in the air (higher = smaller)."""
    ground = GROUND_Z if base_z is None else base_z
    h = max(0.0, loc[2] - ground)
    f = 1.0 / (1.0 + 0.8 * h)
    shadow.location = (loc[0], loc[1], ground + 0.012)
    r = shadow["r"] * f
    shadow.scale = (r, r, 0.005)
    shadow.keyframe_insert("location", frame=fr)
    shadow.keyframe_insert("scale", frame=fr)


def build_catgirl(look, cat=True):
    """The placeholder body. cat=False = a plain person for the rest of the cast (no ears, tail, apron);
    look may then have "pants" (trousers instead of a skirt)."""
    c = {**DEFAULT_LOOK, **(look or {})}
    pants = c.get("pants") if not cat else None
    R = Rig()
    R.root = empty("char_root" if cat else "cast_root")
    R.shadow = make_shadow(0.34)
    R.hips = empty("hips", R.root, (0, 0, HIP_Z))
    R.legs = []
    for side, x in (("L", 0.1), ("R", -0.1)):
        p = empty(f"leg_{side}", R.hips, (x, 0, 0))
        prim("cyl", f"legmesh_{side}", (0, 0, -0.27), (0.065, 0.065, 0.27), color=pants or c["skin"], parent=p, vertices=6)
        if cat:
            prim("cube", f"sock_{side}", (0, 0, -0.42), (0.072, 0.072, 0.1), color=c["apron"], parent=p)
        prim("cube", f"shoe_{side}", (0, -0.04, -0.54), (0.08, 0.12, 0.04), color=c["shoes"], parent=p)
        R.legs.append(p)
    R.torso = empty("torso", R.hips)
    if pants:
        prim("cyl", "shorts", (0, 0, 0.02), (0.19, 0.15, 0.1), color=pants, parent=R.torso, vertices=8)
    else:
        prim("cone", "skirt", (0, 0, 0.0), (0.32, 0.3, 0.24), color=c["dress"], parent=R.torso, vertices=8,
             radius1=1, radius2=0.5, depth=2)
    if cat:
        prim("cone", "apron", (0, -0.03, 0.0), (0.27, 0.28, 0.22), color=c["apron"], parent=R.torso, vertices=8,
             radius1=1, radius2=0.5, depth=2)
    prim("cyl", "chest", (0, 0, 0.38 if not pants else 0.3), (0.15, 0.13, 0.15 if not pants else 0.24),
         color=c["dress"], parent=R.torso, vertices=8)
    if cat:
        prim("cube", "bow", (0, -0.14, 0.47), (0.07, 0.02, 0.035), color="#e04870", parent=R.torso)
    R.arms = []
    for side, x in (("L", 0.19), ("R", -0.19)):
        p = empty(f"arm_{side}", R.torso, (x, 0, 0.5))
        prim("cyl", f"sleeve_{side}", (0, 0, -0.08), (0.06, 0.06, 0.09), color=c["dress"], parent=p, vertices=6)
        prim("cyl", f"armmesh_{side}", (0, 0, -0.26), (0.042, 0.042, 0.13), color=c["skin"], parent=p, vertices=6)
        hobj = prim("ico", f"hand_{side}", (0, 0, -0.42), (0.055, 0.055, 0.055), color=c["skin"], parent=p, subdivisions=1)
        if side == "R":
            R.hand = (hobj, "")
        R.arms.append(p)
    R.neck = empty("neck", R.torso, (0, 0, 0.56))
    hd = R.neck
    prim("ico", "head", (0, 0, 0.27), (0.27, 0.26, 0.26), color=c["skin"], parent=hd, subdivisions=2)
    prim("ico", "hair", (0, 0.07, 0.33), (0.29, 0.27, 0.27), color=c["hair"], parent=hd, subdivisions=1)
    prim("cube", "bangs", (0, -0.2, 0.43), (0.23, 0.06, 0.07), color=c["hair"], parent=hd, rot=(0.35, 0, 0))
    short = c.get("hair_style") == "short"            # a man's cut: no long back, no side locks
    prim("cube", "hair_back", (0, 0.2, 0.22) if short else (0, 0.2, 0.08), (0.22, 0.07, 0.14) if short else (0.24, 0.08, 0.3),
         color=c["hair"], parent=hd)
    for side, x in (() if short else (("L", 1), ("R", -1))):
        prim("cube", f"side_lock_{side}", (0.24 * x, -0.06, 0.12), (0.05, 0.07, 0.2), color=c["hair"], parent=hd)
    # face
    R.eyes, R.brows, R.brow_z = [], [], 0.37
    for side, x in (("L", 0.1), ("R", -0.1)):
        e = empty(f"eye_{side}", hd, (x, -0.235, 0.24))
        prim("uv", f"eyeball_{side}", (0, 0, 0), (0.055, 0.03, 0.08), color=c["eyes"], parent=e,
             unlit=True, segments=8, ring_count=6)
        prim("ico", f"eye_hi_{side}", (0.018 if x > 0 else -0.018, -0.022, 0.03), (0.018, 0.01, 0.018),
             color="#ffffff", parent=e, unlit=True, subdivisions=1)
        R.eyes.append(e)
        b = empty(f"brow_{side}", hd, (x, -0.245, R.brow_z))
        prim("cube", f"browmesh_{side}", (0, 0, 0), (0.05, 0.01, 0.011), color="#5a2a40", parent=b, unlit=True)
        R.brows.append(b)
        if not short:                                 # pink cheeks read as a girl's face on the men
            prim("uv", f"blush_{side}", (x * 1.7, -0.225, 0.16), (0.04, 0.01, 0.022), color="#ff9db5", parent=hd,
                 unlit=True, segments=6, ring_count=4)
    R.mouth = empty("mouth", hd, (0, -0.258, 0.13))
    prim("cube", "mouthmesh", (0, 0, 0), (0.06, 0.012, 0.016), color=c["mouth"], parent=R.mouth, unlit=True)
    # cat ears
    R.ears = []
    for side, x in ((("L", 1), ("R", -1)) if cat else ()):
        p = empty(f"ear_{side}", hd, (0.15 * x, 0.04, 0.5))
        prim("cone", f"earmesh_{side}", (0, 0, 0.1), (0.1, 0.07, 0.12), color=c["hair"], parent=p, vertices=4,
             rot=(0, 0, math.pi / 4))
        prim("cone", f"earinner_{side}", (0, -0.03, 0.08), (0.06, 0.03, 0.08), color=c["inner_ear"], parent=p,
             vertices=4, rot=(0, 0, math.pi / 4))
        R.ears.append(p)
    # tail (3 segment chain)
    R.tail = []
    parent, loc = R.hips, (0, 0.22, 0.02)
    for i in range(3 if cat else 0):
        p = empty(f"tail{i}", parent, loc)
        col = "#ffffff" if i == 2 else c["hair"]
        prim("cyl", f"tailmesh{i}", (0, 0, 0.13), (0.04, 0.04, 0.13), color=col, parent=p, vertices=6)
        R.tail.append(p)
        parent, loc = p, (0, 0, 0.26)
    # camera aim points
    R.aim_head = empty("aim_head", R.neck, (0, 0, 0.2))   # follows head when she leans
    R.aim_body = empty("aim_body", R.root, (0, 0, 0.95))
    R.aim_chest = empty("aim_chest", R.root, (0, 0, 1.3))
    return R


# --------------------------------------------------------------------------- real model (VRoid)
# Pose channels are rotations about world-aligned axes (character faces -Y), exactly like the
# placeholder's pivots. They are converted into each bone's local space, so every animation
# written for the placeholder drives the real skeleton unchanged.
FINGERS = ("Thumb", "Index", "Middle", "Ring", "Little")
# radians each finger bone bends towards the palm (three bones a finger, so a fist's 1.35 is ~230 degrees in all)
HAND_SHAPES = {
    "relax": {"Thumb": 0.12, "Index": 0.2, "Middle": 0.28, "Ring": 0.33, "Little": 0.38},
    "flat":  {"Thumb": 0.05, "Index": 0.06, "Middle": 0.08, "Ring": 0.1, "Little": 0.12},     # lying on the desk
    "fist":  {"Thumb": 0.55, "Index": 1.35, "Middle": 1.4, "Ring": 1.4, "Little": 1.4},
    "grip":  {"Thumb": 0.4, "Index": 0.85, "Middle": 0.9, "Ring": 0.9, "Little": 0.9},     # round a handle / thing
    "point": {"Thumb": 0.55, "Index": 0.03, "Middle": 1.4, "Ring": 1.4, "Little": 1.4},
    # a capital L: the thumb straight and swung out square to the index ("Spread": its first bone, in the palm's plane)
    "ell":   {"Thumb": 0.0, "Index": 0.0, "Middle": 1.4, "Ring": 1.4, "Little": 1.4, "Spread": 0.85},
}
FIST_ANIMS = {"angry", "scared", "fist_pump", "tantrum", "boxing", "shake_fist", "superhero", "karate_chop"}
GRIP_ANIMS = {"air_drums", "golf", "kayak", "climb", "tug", "hammer", "fishing", "drive", "ride_horse",
              "lift_weights", "dig", "tennis", "pom_poms", "jump_rope", "lasso", "brush_teeth", "stir", "sweep",
              "air_violin", "air_guitar", "bow_arrow", "throw", "wipe", "surf"}
POINT_ANIMS = {"point", "disco", "count_off", "shush"}


def hand_shapes(p, anim, holding):
    """Which way each hand is: a fist, gripping something (real or mimed), one finger pointing on the arm that
    points (the higher one), else relaxed and a little curled."""
    if anim in FIST_ANIMS:
        p["hand_L"] = p["hand_R"] = "fist"
    elif anim in GRIP_ANIMS:
        p["hand_L"] = p["hand_R"] = "grip"
    elif anim in POINT_ANIMS:
        up = "L" if p.get("raiseL", 0.0) - p.get("armL", 0.0) > p.get("raiseR", 0.0) - p.get("armR", 0.0) else "R"
        p["hand_" + up], p["hand_" + ("R" if up == "L" else "L")] = "point", "relax"
    elif anim == "finger_poke":
        p["hand_L"] = p["hand_R"] = "point"
    elif anim == "loser_l":
        p["hand_R"] = "ell"
    if holding:
        p["hand_R"] = "grip"


BONES = {
    "hips": "J_Bip_C_Hips", "spine": "J_Bip_C_Spine", "chest": "J_Bip_C_Chest",
    "neck": "J_Bip_C_Neck", "head": "J_Bip_C_Head",
    "armL": "J_Bip_L_UpperArm", "armR": "J_Bip_R_UpperArm",
    "forearmL": "J_Bip_L_LowerArm", "forearmR": "J_Bip_R_LowerArm", "handL": "J_Bip_L_Hand", "handR": "J_Bip_R_Hand",
    "legL": "J_Bip_L_UpperLeg", "legR": "J_Bip_R_UpperLeg", "kneeL": "J_Bip_L_LowerLeg", "kneeR": "J_Bip_R_LowerLeg",
    "earL": "J_Opt_L_CatEar2_01", "earR": "J_Opt_R_CatEar2_01",
}
# expression -> VRoid face shape keys (Face mesh)
FACE = {
    "neutral":   {},
    "happy":     {"Fcl_EYE_Joy": 1.0, "Fcl_BRW_Joy": 1.0, "Fcl_MTH_Joy": 0.6},
    "surprised": {"Fcl_EYE_Surprised": 1.0, "Fcl_BRW_Surprised": 1.0, "Fcl_MTH_Surprised": 0.8},
    "angry":     {"Fcl_EYE_Angry": 1.0, "Fcl_BRW_Angry": 1.0, "Fcl_MTH_Angry": 0.7},
    "sad":       {"Fcl_EYE_Sorrow": 1.0, "Fcl_BRW_Sorrow": 1.0, "Fcl_MTH_Sorrow": 0.6},
    "smug":      {"Fcl_EYE_Fun": 0.8, "Fcl_BRW_Fun": 1.0, "Fcl_MTH_Fun": 0.8},
    # (the brows are behind her fringe: eyes and mouth have to show it; the user picked this gasp, 2027-01-01)
    "scared":    {"Fcl_EYE_Surprised": 1.0, "Fcl_EYE_Spread": 0.6, "Fcl_BRW_Sorrow": 1.0, "Fcl_MTH_Surprised": 0.5, "Fcl_MTH_Down": 0.5},
    # close-up reactions (2026-11-26): one eye shut + a sly smile; a shy smile with worried brows (+ the cheek
    # blush discs); half-lidded "ugh" (+ the eye bones rolling up, face_extras)
    "wink":      {"Fcl_EYE_Close_R": 1.0, "Fcl_MTH_Fun": 0.8, "Fcl_BRW_Fun": 0.7},
    "blush":     {"Fcl_EYE_Joy": 0.45, "Fcl_BRW_Sorrow": 0.5, "Fcl_MTH_Small": 0.5},
    "eyeroll":   {"Fcl_EYE_Fun": 0.45, "Fcl_BRW_Angry": 0.3, "Fcl_MTH_Down": 0.4},
    "kiss":      {"Fcl_EYE_Close": 1.0, "Fcl_BRW_Joy": 0.5, "Fcl_MTH_Small": 0.7},     # (+ the blush discs)
}
OPEN_SMILES = ("Fcl_MTH_Joy", "Fcl_MTH_Sorrow", "Fcl_MTH_Surprised")     # these part her lips by themselves
# vowel -> mouth shapes: I and E alone hardly part the lips (1 and 6 mm, A 18): the jaw (A) goes down with them
VOWEL_KEYS = {"M": {}, "A": {"A": 1.0, "O": 0.15}, "E": {"E": 0.4, "A": 0.95}, "I": {"I": 0.35, "A": 0.9}, "O": {"O": 0.95},
              "U": {"U": 0.5, "A": 0.65}}


def talk_mouth(vals, p, tg):
    """The speaking mouth on top of the face's shape keys `vals`."""
    vis, amt = p.get("viseme"), p.get("talk_amt") or 0.0
    if p.get("talking"):
        # a smile opens and shuts with the words: the lips have to meet. A gasp only shuts on m, b and p ("M"),
        # else nobody saw it: most scared lines end with their last word
        gasp = p.get("expr") == "scared" and vis != "M"
        for k in OPEN_SMILES:
            if k in vals:
                vals[k] *= 1 - 0.3 * amt if gasp else 0.1 + 0.6 * amt
        if "Fcl_MTH_Down" in vals:                   # low and wide open at once: her lower teeth came through the chin
            vals["Fcl_MTH_Down"] *= 1 - amt
    for v, w in VOWEL_KEYS[vis or "A"].items():
        if "Fcl_MTH_" + v in vals:
            vals["Fcl_MTH_" + v] = w * amt
    if not vis and "Fcl_MTH_O" in vals:
        vals["Fcl_MTH_O"] = 0.3 * amt * (1 + math.sin(tg * 5)) / 2


EYES_CLOSED_EXPR = {"happy", "wink", "kiss"}   # don't blink over closed "^^" eyes (or the wink's shut eye)


def attach_to_bone(obj, arm, bone_name, world_loc):
    """Parent obj to a bone, keeping it at world_loc in the rest pose."""
    bpy.context.view_layer.update()
    pb = arm.pose.bones[bone_name]
    obj.parent, obj.parent_type, obj.parent_bone = arm, "BONE", bone_name
    obj.matrix_parent_inverse = (arm.matrix_world @ pb.matrix @ Matrix.Translation((0, pb.bone.length, 0))).inverted()
    obj.location = world_loc


ARM_OUT_MAX = 0.5         # rad: further out than this reads as a gesture


def arm_room(arm, shoulder, side):
    """How far out (rad) a hanging arm must go so that it, its sleeve and its hand pass beside her hips and clothes.
    Measured on the T-pose: how wide she is at each height, how deep the sleeve hangs under the arm."""
    wide, deep = {}, {}
    for o in bpy.data.objects:
        if o.type != "MESH" or o.find_armature() != arm:
            continue
        names = {g.index: g.name for g in o.vertex_groups}
        for v in o.data.vertices:
            if not v.groups:
                continue
            n, co = names.get(max(v.groups, key=lambda g: g.weight).group, ""), v.co
            limb = any(k in n for k in ("Arm", "Hand", "Thumb", "Index", "Middle", "Ring", "Little"))
            if limb and side in n:
                k = round((co.x - shoulder.x) * (1 if shoulder.x > 0 else -1) / 0.04)
                deep[k] = max(deep.get(k, 0.0), shoulder.z - co.z)
            elif not limb and "Hair" not in n and abs(co.y) < 0.16:
                k = round((shoulder.z - co.z) / 0.04)
                wide[k] = max(wide.get(k, 0.0), abs(co.x))
    need = 0.0
    for k, d in deep.items():
        if k * 0.04 > 0.22 and k in wide:                       # from the elbow down: at the armpit cloth always touches
            need = max(need, math.asin(clamp((wide[k] + d + 0.02 - abs(shoulder.x)) / (k * 0.04), 0, 1)))
    return min(need, ARM_OUT_MAX)


def knee_room(arm, joint, knee=0.45):
    """How far (rad) a thigh turns in until the legs just touch: further, and they went through each other."""
    gap = {}
    for o in bpy.data.objects:
        if o.type != "MESH" or o.find_armature() != arm:
            continue
        names = {g.index: g.name for g in o.vertex_groups}
        for v in o.data.vertices:
            n = names.get(max(v.groups, key=lambda g: g.weight).group, "") if v.groups else ""
            if n.startswith("J_Bip_L_") and ("UpperLeg" in n or "LowerLeg" in n):
                k = round((joint.z - v.co.z) / 0.04)
                gap[k] = min(gap.get(k, 1.0), abs(v.co.x))
    room = [math.asin(clamp(g / (k * 0.04), 0, 1)) for k, g in gap.items() if 0.24 < k * 0.04 < knee]      # the thighs above are soft
    return min(room, default=1.0)


class VRoidRig:
    unit = 1.0                        # metres per unit of the skeleton
    arm_out, knees_meet = 0.0, math.inf        # measured per character; imported people (ModelRig) keep their arms and knees
    sole = 0.0                        # ankle to the ball of the foot (m): both heels up lift her (0: imported people stay down)

    def __init__(self, path, look):
        look = look or {}
        with bpy.data.libraries.load(str(path), link=False) as (src, dst):
            dst.collections = ["Character"]
        coll = dst.collections[0]
        scene.collection.children.link(coll)
        self.arm = next(o for o in coll.objects if o.type == "ARMATURE")
        self.face = next((o for o in coll.objects if o.type == "MESH" and o.data.shape_keys), None)
        for o in coll.objects:
            if o.type != "MESH":
                continue
            for slot in o.material_slots:
                m = slot.material
                if m and m.node_tree and "fog_in" in m.node_tree.nodes:
                    sock = m.node_tree.nodes["fog_in"].inputs[2]
                    if sock.links and not m.get("fogged"):
                        src_sock = sock.links[0].from_socket
                        m.node_tree.links.new(add_fog(m.node_tree.nodes, m.node_tree.links, src_sock), sock)
                        m["fogged"] = True
        self.root = empty("char_root")
        self.arm.parent = self.root
        self.shadow = make_shadow(0.3)
        import blender_springs           # hair, skirt and chest that lag, swing and settle (J_Sec_* bones)
        blender_springs.loosen(self.arm)           # goes through edit mode, which makes every bone anew: before anybody holds one
        bones = self.arm.data.bones
        B = dict(BONES)
        B.update(self._find_ears(bones, look.get("ear_bones")))
        missing = [b for b in B.values() if b not in bones]
        if missing:
            print(f"[build] warning: rig is missing bones {missing}; those channels are skipped")
        print(f"[build] ear bones: {B['earL']} / {B['earR']}")
        self.pb = {k: self.arm.pose.bones[b] for k, b in B.items() if b in bones}
        for p in self.pb.values():
            p.rotation_mode = "QUATERNION"
        # rest orientation of each bone in world space (armature sits at the origin)
        self.rest = {k: p.bone.matrix_local.to_quaternion() for k, p in self.pb.items()}
        for side in "LR":                   # VRoid eye bones (eye-roll); other models just don't roll their eyes
            n = f"J_Adj_{side}_FaceEye"
            if n in bones:
                pb = self.arm.pose.bones[n]
                pb.rotation_mode = "QUATERNION"
                self.pb["eye" + side] = pb
                self.rest["eye" + side] = pb.bone.matrix_local.to_quaternion()
            toe = bones.get(f"J_Bip_{side}_ToeBase")
            if toe:
                pb = self.pb["foot" + side] = self.arm.pose.bones[toe.parent.name]
                pb.rotation_mode = "QUATERNION"
                self.rest["foot" + side] = pb.bone.matrix_local.to_quaternion()
                self.sole = 1.2 * abs(toe.head_local.y - toe.parent.head_local.y)
        # T-pose -> arms down: rotation taking the rest arm direction to straight down
        self.arm_down = {}
        for side in "LR":
            ua, hand = bones[B["arm" + side]], bones.get(B["hand" + side])
            d = ((hand.head_local if hand else ua.tail_local) - ua.head_local).normalized()
            self.arm_down[side] = d.rotation_difference(Vector((0, 0, -1)))
        self.arm_out = arm_room(self.arm, bones[B["armL"]].head_local, "_L_")
        self.knees_meet = knee_room(self.arm, bones[B["legL"]].head_local,
                                    bones[B["legL"]].head_local.z - bones[B["kneeL"]].head_local.z + 0.04)
        hips = bones[B["hips"]].head_local
        head = bones[B["head"]].head_local
        self.hip_h = hips.z
        try:
            ul, ll = bones[B["legL"]].head_local, bones[B["kneeL"]].head_local
            foot = bones.get("J_Bip_L_Foot")
            self.thigh = (ll - ul).length
            self.shin = ((foot.head_local if foot else bones[B["kneeL"]].tail_local) - ll).length
        except Exception:
            self.thigh = self.shin = hips.z * 0.48
        self.face_now = {}
        # fingers (2026-12-15: her hands were always flat and open): each bone curls about (its rest direction x
        # down) - in the T-pose the palms face down - so one formula serves both hands and the thumb
        self.fingers, self.hand_now = {"L": [], "R": []}, {}
        for side in "LR":
            for f in FINGERS:
                for i in (1, 2, 3):
                    b = bones.get(f"J_Bip_{side}_{f}{i}")
                    if b:
                        d = (b.tail_local - b.head_local).normalized()
                        pb = self.arm.pose.bones[b.name]
                        pb.rotation_mode = "QUATERNION"
                        self.fingers[side].append((f, pb, b.matrix_local.to_quaternion(), d.cross(Vector((0, 0, -1)))))
        self.springs = blender_springs.Springs(self.arm, {k: B[k] for k in ("head", "hips", "chest") if k in B}, FPS)
        self.hand = (self.arm, B["handR"] if B["handR"] in bones else B["armR"])   # what held things follow
        self.height = head.z + 0.25
        # blush: two soft pink discs on her cheeks, placed from the eyes (any VRoid face), grown in by face_extras
        self.blush = []
        eyes = [bones.get(f"J_Adj_{s}_FaceEye") for s in "LR"]
        if all(eyes) and B["head"] in bones:
            eL, eR = eyes[0].head_local, eyes[1].head_local
            d = max(0.01, (eL - eR).length)
            for i, e in enumerate((eL, eR)):
                out = 1 if e.x >= (eL.x + eR.x) / 2 else -1
                pos = Vector(((eL.x + eR.x) / 2 + out * 1.25 * d, e.y - 1.75 * d, e.z - 1.15 * d))
                holder = empty(f"blush{i}")
                attach_to_bone(holder, self.arm, B["head"], pos)
                prim("cyl", f"blushdisc{i}", (0, 0, 0), (0.5 * d, 0.22 * d, 0.004), rot=(math.pi / 2, 0, 0),
                     color=look.get("blush_color", "#ffa3bd"), parent=holder, vertices=12, unlit=True)
                holder.scale = (1e-4,) * 3
                self.blush.append(holder)
        # aim points for the cameras
        self.aim_head = empty("aim_head")
        attach_to_bone(self.aim_head, self.arm, BONES["head"], Vector((0, 0, head.z + 0.08)))
        self.aim_body = empty("aim_body", self.root, (0, 0, hips.z + 0.05))
        self.aim_chest = empty("aim_chest", self.root, (0, 0, hips.z + 0.66 * (head.z - hips.z)))   # waist shots
        # procedural tail (the VRoid model has no tail bones) - set "tail": false to disable
        self.tail = []
        if look.get("tail", True):
            col = look.get("tail_color", "#f2b8cf")
            parent = empty("tail_base")
            attach_to_bone(parent, self.arm, BONES["hips"], Vector((0, hips.y + 0.11, hips.z - 0.07)))
            for i in range(3):
                p = empty(f"tail{i}", parent, (0, 0, 0) if i == 0 else (0, 0, 0.2))
                prim("cyl", f"tailmesh{i}", (0, 0, 0.1), (0.032 - i * 0.004, 0.032 - i * 0.004, 0.1),
                     color="#ffffff" if i == 2 and look.get("tail_tip", True) else col, parent=p, vertices=6)
                self.tail.append(p)
                parent = p
        self.keys = self.face.data.shape_keys.key_blocks if self.face else {}
        self.used_keys = sorted({k for ex in FACE.values() for k in ex} |
                                {"Fcl_EYE_Close"} | {"Fcl_MTH_" + v for v in "AIUEO"})
        self.used_keys = [k for k in self.used_keys if k in self.keys]

    @staticmethod
    def _find_ears(bones, override=None):
        """Ear bones: profile override, else any non-zero-length bone with 'ear' in its name under the
        head (VRoid cat/dog/bunny ear accessories), closest to the head, one per side."""
        if override:
            return {"earL": override.get("L", ""), "earR": override.get("R", "")}
        out = {}
        for side, key in (("L", "earL"), ("R", "earR")):
            cands = []
            for b in bones:
                n = b.name.lower()
                if "ear" not in n or "head" in n or "hear" in n or (b.tail_local - b.head_local).length < 1e-4:
                    continue
                tag = f"_{side.lower()}_" in n or n.endswith(f"_{side.lower()}") or f".{side.lower()}" in n
                if not tag:   # no side in the name: decide by position (character's left is +X)
                    tag = (b.head_local.x > 0) == (side == "L")
                if tag:
                    depth, p = 0, b.parent
                    while p and "head" not in p.name.lower():
                        depth, p = depth + 1, p.parent
                    if p:
                        cands.append((depth, b.name))
            if cands:
                out[key] = min(cands)[1]
        return out

    def _set(self, name, q_world, fr):
        if name not in self.pb:
            return
        r = self.rest[name]
        self.pb[name].rotation_quaternion = r.inverted() @ q_world @ r
        blender_keys.key(self.pb[name], "rotation_quaternion", fr)

    def write(self, p, fr):
        E = lambda x, y, z: Euler((x, y, z), "XYZ").to_quaternion()
        self.root.location = root_at(p)
        self.root.rotation_euler = (p.get("pitch", 0.0), p.get("roll", 0.0), p["yaw"])
        up, across = p.get("eye_up", 0.0), p.get("eye_side", 0.0)          # eye-roll (keyed every frame)
        self._set("eyeL", E(-up, 0, across), fr)
        self._set("eyeR", E(-up, 0, across), fr)
        for b in self.blush:
            b.scale = (max(1e-4, p.get("blush", 0.0)),) * 3
            blender_keys.key(b, "scale", fr)
        if getattr(self, "hats", None):
            import blender_hats
            blender_hats.write(self.hats, p.get("hat"), fr)
        em = p.get("emote")
        for n, h in getattr(self, "emotes", {}).items():
            h.scale = (max(1e-4, em[1] if em and em[0] == n else 0.0),) * 3
            blender_keys.key(h, "scale", fr)
        blender_keys.key(self.root, "location", fr)
        blender_keys.key(self.root, "rotation_euler", fr)
        write_shadow(self.shadow, lying_shadow(p), fr)
        leg_ik(p, self.thigh, self.shin)
        hp = self.pb["hips"]
        sh = p.get("shift", 0.0)
        hp.location = self.rest["hips"].inverted() @ Vector((sh, 0, p["bob"] + self.sole * math.sin(min(p["toesL"], p["toesR"])))) / self.unit
        blender_keys.key(hp, "location", fr)
        half = E(p["lean"] / 2, p["sway"] / 2, p["twist"] / 2)
        self._set("spine", half, fr)
        self._set("chest", half, fr)
        self._set("neck", E(p["nod"] * 0.3, p["tilt"] * 0.3, p["turn"] * 0.3), fr)
        self._set("head", E(p["nod"] * 0.7, p["tilt"] * 0.7, p["turn"] * 0.7), fr)
        for side, sgn in (("L", -1), ("R", 1)):
            down = self.arm_down[side]
            # a hanging arm stays clear of her hips, skirt and coat; a lifted, reaching or bent one is a gesture: left alone
            hangs = clamp(1.6 - abs(p["arm" + side]) / 0.6, 0, 1) * clamp(1.6 - p.get("elbow" + side, 0.0) / 0.6, 0, 1)
            out = p["raise" + side]
            out = max(out, lerp(out, max(out, self.arm_out), hangs))
            # rot = upper-arm rotation about its own axis: turns the elbow so the forearm bends up/out, not forward
            spin = Quaternion((0, 0, 1), -sgn * p.get("rot" + side, 0.0))
            self._set("arm" + side, E(p["arm" + side], sgn * out, 0) @ spin @ down, fr)
            bend = -0.25 - p.get("elbow" + side, 0.0)          # relaxed elbow, forward
            fore = E(bend, 0, 0)
            if p.get("palm" + side):               # the forearm turned about itself (at the desk: palm down)
                fore = fore @ Quaternion((0, 0, 1), sgn * p["palm" + side])
            self._set("forearm" + side, down.inverted() @ fore @ down, fr)
            self._set("hand" + side, E(0, 0, sgn * p.get("wrist" + side, 0.0)), fr)     # bent in the palm's plane
            roll = math.asin(clamp(sh / max(0.2, self.thigh + self.shin), -0.5, 0.5))   # feet stay put
            # knees_in: both thighs turned in towards each other about the vertical (sitting: knees together, so a
            # camera in front doesn't see up her skirt); legs_side: both turned the same way (legs angled aside)
            yaw = sgn * KNEE_IN_SIGN * min(p.get("knees_in", 0.0), self.knees_meet) + p.get("legs_side", 0.0)
            self._set("leg" + side, E(p["leg" + side], roll, yaw), fr)
            self._set("knee" + side, E(p.get("knee" + side, 0.0), 0, 0), fr)
            level = -p["flat_feet"] * (p["leg" + side] + p["knee" + side])           # (bent knees tip the foot)
            self._set("foot" + side, E(level + p["toes" + side], 0, 0), fr)
            self._set("ear" + side, E(-p["ear" + side], (p["ear_spread"] - 0.25) * -sgn, 0), fr)
        tg = (fr - 1) / FPS
        base = [-1.2 + 0.6 * p["tail_lift"], 0.45, 0.35]
        for i, o in enumerate(self.tail):
            o.rotation_euler = (base[i], (0.3 + p["tail_sway"]) * math.sin(tg * 2.4 * p["tail_speed"] + i * 0.8), 0)
            blender_keys.key(o, "rotation_euler", fr)
        # face
        vals = dict.fromkeys(self.used_keys, 0.0)
        for k, v in FACE.get(p.get("expr", "neutral"), {}).items():
            if k in vals:
                vals[k] = v
        if p.get("blink") and p.get("expr") not in EYES_CLOSED_EXPR and "Fcl_EYE_Close" in vals:
            vals["Fcl_EYE_Close"] = 1.0
        if p.get("brow_lift") and "Fcl_BRW_Surprised" in vals:     # a stressed word lifts the brows a little
            vals["Fcl_BRW_Surprised"] = max(vals["Fcl_BRW_Surprised"], p["brow_lift"])
        talk_mouth(vals, p, tg)
        for k, v in vals.items():       # ease between expressions instead of popping (blinks stay quick)
            prev = self.face_now.get(k, v)
            rate = 0.75 if (k == "Fcl_EYE_Close" or k.startswith("Fcl_MTH_") and k[-1] in "AIUEO"
                            or k in (*OPEN_SMILES, "Fcl_MTH_Down") and p.get("talking")) else 0.3
            v = prev + (v - prev) * rate
            self.face_now[k] = v
            kb = self.keys[k]
            kb.value = v
            blender_keys.key(kb, "value", fr)
        for side, chain in self.fingers.items():                # eased like the face: a fist closes in ~0.15 s
            want = HAND_SHAPES.get(p.get("hand_" + side) or "relax", HAND_SHAPES["relax"])
            for f, pb, rest, axis in chain:
                key = side + f
                now = self.hand_now.get(key, want[f])
                now += (want[f] - now) * 0.35
                self.hand_now[key] = now
                q = Quaternion(axis, now)
                if pb.name.endswith("Thumb1"):
                    out = self.hand_now.get(side + "Spread", 0.0)
                    out += (want.get("Spread", 0.0) - out) * 0.35
                    self.hand_now[side + "Spread"] = out
                    q = Quaternion((0, 0, 1), out if side == "R" else -out) @ q
                pb.rotation_quaternion = rest.inverted() @ q @ rest
                blender_keys.key(pb, "rotation_quaternion", fr)
        self.springs.step(p, fr)


class ModelRig(VRoidRig):
    """An imported person (built under `root`, `tall` m) moved by the same pose channels as everyone: every animation,
    look and nod plays on their skeleton. Their own clips were one idle and one reach, repeated all video (2026-12-16)."""
    blush, tail, used_keys, face = (), (), (), None

    def __init__(self, root, arm, names, tall):
        self.root, self.arm = root, arm
        arm.animation_data_clear()
        for pb in arm.pose.bones:
            pb.rotation_mode, pb.matrix_basis = "QUATERNION", Matrix()
        bpy.context.view_layer.update()
        to_root = root.matrix_world.inverted() @ arm.matrix_world
        self.unit = to_root.to_scale().x
        self.pb = {k: arm.pose.bones[n] for k, n in names.items()}
        rest = {k: to_root @ pb.bone.matrix_local for k, pb in self.pb.items()}
        self.rest = {k: m.to_quaternion() for k, m in rest.items()}
        at = {k: m.translation for k, m in rest.items()}
        self.arm_down = {s: (at["forearm" + s] - at["arm" + s]).rotation_difference(Vector((0, 0, -1))) for s in "LR"}
        self.hip_h = at["legL"].z
        self.thigh, self.shin = (at["kneeL"] - at["legL"]).length, (at["footL"] - at["kneeL"]).length
        self.high_head = at["head"].z - at["armL"].z > blender_people.HIGH_HEAD * 2 * (at["forearmL"] - at["armL"]).length
        self.way_out = {}                    # side -> which way that hand was kept out of the head in the last frame
        self.frames, self.fixes = {}, {"L": {}, "R": {}}     # frame -> the pose; side -> {frame: the turns that keep the hand out}
        self.face_now, self.hand_now, self.keys, self.fingers = {}, {}, {}, {"L": [], "R": []}
        for b in arm.data.bones:             # they curl like hers (flat hands on the end of a bent arm read as paddles)
            f = blender_people.finger_of(b.name)
            if f:
                m = to_root @ b.matrix_local
                along = (m.to_3x3() @ Vector((0, 1, 0))).normalized()
                self.fingers[f[1]].append((f[0], arm.pose.bones[b.name], m.to_quaternion(), along.cross(Vector((0, 0, -1)))))
        self.springs = types.SimpleNamespace(step=lambda p, fr: None)
        self.low = [(self.pb[n + s], r * tall) for s in "LR" for n, r in (("knee", 0.03), ("leg", 0.07))]
        self.to_root = to_root
        self.solid, self.palms, self.soles = self._solids()             # (low: a joint's height on the floor)
        self.shadow = make_shadow(0.34)
        self.hand = (arm, (self.pb.get("handR") or self.pb["forearmR"]).name)
        self.aim_head, self.aim_chest, self.aim_body = (empty(f"aim_{n}", root, (0, 0, tall * z))
                                                        for n, z in (("head", 0.9), ("chest", 0.72), ("body", 0.55)))

    def _solids(self):
        """What the hands may not go into, and the hands: [(bone, planes round its points)] for the head and neck (their
        own measured shape, hair and hat too), {side: [(bone, points)]},
        {side: the foot's points}; all in the skeleton's rest space."""
        import numpy as np
        pts = {}
        for o in self.root.children_recursive:
            if o.type != "MESH":
                continue
            names, m = {g.index: g.name for g in o.vertex_groups}, self.arm.matrix_world.inverted() @ o.matrix_world
            for v in o.data.vertices:
                if v.groups:
                    pts.setdefault(names[max(v.groups, key=lambda g: g.weight).group], []).append(m @ v.co)
        # a plane against the outermost point in each of 200 directions (bmesh's convex hull came out broken on two heads)
        z = 1 - (np.arange(200) + 0.5) / 100
        turn, flat = np.arange(200) * math.pi * (3 - 5 ** 0.5), np.sqrt(1 - z * z)
        up = np.array(self.to_root.inverted().to_3x3() @ Vector((0, 0, self.unit)))
        ways = np.stack([flat * np.cos(turn), flat * np.sin(turn), z], axis=1)
        self.under = ways @ up < -0.3
        solid = [(self.pb[part], np.column_stack([ways, -(np.array(pts[self.pb[part].name]) @ ways.T).max(axis=0)]))
                 for part in ("head", "neck") if self.pb[part].name in pts]
        palms = {}
        for side in "LR":
            hand = self.pb.get("hand" + side)
            palms[side] = [(pb, np.array([(*v, 1.0) for v in pts[pb.name]]))
                           for pb in ([hand, *hand.children_recursive] if hand else []) if pb.name in pts]
        return solid, palms, {s: np.array([(*v, 1.0) for v in pts.get(self.pb["foot" + s].name) or [(0, 0, 0)]]) for s in "LR"}

    def _swing(self, pb, q):
        """Turn a bone by q (skeleton space) about its own joint."""
        now = self._posed(pb)
        at = Matrix.Translation(now.translation)
        pb.matrix_basis = Matrix()
        pb.matrix_basis = self._posed(pb).inverted() @ (at @ q.to_matrix().to_4x4() @ at.inverted() @ now)

    def _hands_off(self, side, fr, v=(0.0,) * 6):
        """A hand that would be inside the head stops in front of it: the poses are measured on her, and these people have
        other heads and arms (a facepalm ended 5-7 cm inside all of them, 2026-12-16)."""
        import numpy as np
        gap, moved, last = 0.01 / self.unit, False, self.way_out.pop(side, None)
        bones, raw = self._turn_arm(side, v)
        for k in range(16):
            deepest = None
            for bone, planes in self.solid:
                back = bone.bone.matrix_local @ self._posed(bone).inverted()
                for pb, co in self.palms[side]:
                    at = co @ np.array(back @ self._posed(pb) @ pb.bone.matrix_local.inverted()).T
                    d = at @ planes.T
                    out = d.max(axis=1)                  # how far outside each point is (less than 0 = inside)
                    i = int(out.argmin())
                    if out[i] < gap and (deepest is None or out[i] < deepest[0]):
                        p = back.inverted() @ Vector(at[i][:3])
                        # out in front or beside, never under the chin; the way of the last frame if that's nearly as
                        # near (it flipped from one side of the nose to the other: the hand popped 10 cm)
                        way = d[i] if last is None or k > 5 else d[i] + 0.05 / self.unit * (planes[:, :3] @ last)
                        j = int(np.where(self.under, -np.inf, way).argmax())
                        deepest = out[i], p, back.inverted().to_3x3() @ Vector(planes[j][:3]), d[i][j], planes[j][:3]
            if not deepest:
                break
            pb = self.pb[("forearm", "arm")[k % 2] + side]
            joint, (_, p, n, d, last) = self._posed(pb).translation, deepest
            self._swing(pb, (p - joint).rotation_difference(p + n * (gap * 1.1 - d) - joint))
            moved = True
        if moved:
            self.way_out[side] = last
            for pb, q in zip(bones, raw):
                q.make_compatible(pb.rotation_quaternion)          # (or a turn of 20 degrees counts as one of 340)
            self.fixes[side][fr] = tuple(x for pb, q in zip(bones, raw)
                                         for x in (pb.rotation_quaternion @ q.inverted()).to_exponential_map())

    def _turn_arm(self, side, v):
        """Add a correction (the arm's and the forearm's turn) to the pose; the rotations before it."""
        bones = [self.pb["arm" + side], self.pb["forearm" + side]]
        raw = [pb.rotation_quaternion.copy() for pb in bones]
        for pb, q, turn in zip(bones, raw, (v[:3], v[3:])):
            pb.rotation_quaternion = Quaternion(turn) @ q
        return bones, raw

    def ease_hands(self, cuts, last):
        """Once every frame is known: smooth what _hands_off found (frame by frame the hand jerked 10-30 cm at the head)
        and key it. Smoothed turns can lead through the head again, so that is measured and smoothed three times more."""
        for side, fixes in self.fixes.items():
            for again in (True, True, True, False):
                turns = blender_people.eased(fixes, cuts, last, round((0.1 if again else 0.067) * FPS))
                fixes = self.fixes[side] = {}
                for fr, v in turns.items():
                    for pb, m in self.frames[fr]:
                        pb.matrix_basis = m
                    if again:
                        self._hands_off(side, fr, v)
                        fixes.setdefault(fr, v)
                    else:
                        for pb in self._turn_arm(side, v)[0]:
                            pb.keyframe_insert("rotation_quaternion", frame=fr)

    def _posed(self, pb):
        """The bone's matrix in the skeleton as keyed just now (Blender's own is a frame behind)."""
        m = pb.bone.matrix_local @ pb.matrix_basis
        return self._posed(pb.parent) @ pb.parent.bone.matrix_local.inverted() @ m if pb.parent else m

    def _foot(self, side):
        """Where the shin takes the foot."""
        shin = self.pb["knee" + side]
        return self._posed(shin) @ shin.bone.matrix_local.inverted() @ self.pb["foot" + side].bone.matrix_local

    def write(self, p, fr):
        super().write(p, fr)
        if abs(p.get("pitch", 0.0)) < 0.3 and abs(p.get("roll", 0.0)) < 0.3:       # standing, kneeling, sitting: on the floor
            hp = self.pb["hips"]
            sunk = max(z - (self.to_root @ self._posed(pb)).translation.z for pb, z in self.low)
            for side in "LR":
                m = self.to_root @ self._foot(side) @ self.pb["foot" + side].bone.matrix_local.inverted()
                sunk = max(sunk, -float((self.soles[side] @ m[2]).min()))
            if sunk > 0:
                hp.location += self.rest["hips"].inverted() @ Vector((0, 0, sunk)) / self.unit
                blender_keys.key(hp, "location", fr)
        self.frames[fr] = [(pb, pb.matrix_basis.copy()) for pb in self.arm.pose.bones]
        for side in "LR":                    # these feet don't hang on the shins (they were made for IK): taken along
            foot, want = self.pb["foot" + side], self._foot(side)
            foot.matrix_basis = Matrix()
            foot.matrix_basis = self._posed(foot).inverted() @ want
            blender_keys.key(foot, "location", fr)
            blender_keys.key(foot, "rotation_quaternion", fr)
            self._hands_off(side, fr)


def pick_model():
    """run_episode.py resolves the character profile; "model" is an absolute .blend or "placeholder"."""
    look = EP.get("character") or {}
    m = look.get("model") if isinstance(look, dict) else None
    if not m or m == "placeholder":
        return None
    p = Path(m) if Path(m).is_absolute() else PROJECT / m
    if not p.exists():
        raise SystemExit(f"Character model not found: {p}")
    return p


# Emotes over her head (from the reference Reels, 2026-12-03): shot "emote" = sweat / heart / anger / sparkle /
# question / exclaim. Small unlit 3D shapes on the head bone, beside the top of her head, popping in on that shot.
EMOTE_COLORS = {"sweat": "#7fd4ff", "heart": "#ff5c8a", "anger": "#ff3b3b", "sparkle": "#ffe14d",
                "question": "#ffd23f", "exclaim": "#ff5a5a"}


def _emote_text(name, ch, color, parent):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body, cu.size, cu.extrude, cu.align_x, cu.align_y = ch, 0.16, 0.012, "CENTER", "CENTER"
    o = bpy.data.objects.new(name, cu)
    scene.collection.objects.link(o)
    o.parent, o.rotation_euler = parent, (math.pi / 2, 0, 0)     # stood up, facing the camera side (-y)
    cu.materials.append(mat(color, True))
    return o


def build_emotes(rig):
    used = {s.get("emote") for s in SHOTS} & set(EMOTE_COLORS)
    if not used or B_HEAD not in rig.arm.pose.bones:
        return {}
    head = rig.arm.data.bones[B_HEAD].head_local
    out = {}
    for n in sorted(used):
        h = empty(f"emote_{n}")
        attach_to_bone(h, rig.arm, B_HEAD, Vector((0.17, head.y - 0.05, head.z + 0.22)))
        c = EMOTE_COLORS[n]
        if n == "sweat":           # a blue drop
            prim("uv", "em_drop", (0, 0, 0), (0.035,) * 3, color=c, parent=h, unlit=True, segments=10, ring_count=6)
            prim("cone", "em_tip", (0, 0, 0.045), (0.034, 0.034, 0.04), color=c, parent=h, unlit=True, vertices=10)
        elif n == "heart":         # two balls on a cone pointing down
            for x in (-0.03, 0.03):
                prim("uv", "em_lobe", (x, 0, 0.02), (0.038,) * 3, color=c, parent=h, unlit=True, segments=10, ring_count=6)
            prim("cone", "em_point", (0, 0, -0.03), (0.06, 0.03, 0.05), rot=(math.pi, 0, 0), color=c, parent=h,
                 unlit=True, vertices=4)
        elif n == "anger":         # the four bent strokes of the comic "angry vein" mark
            for k in range(4):
                a = k * math.pi / 2 + math.pi / 4
                for b in (-0.5, 0.5):
                    prim("cube", "em_vein", (math.cos(a) * 0.04 + math.cos(a + b * 1.6) * 0.012, 0,
                                             math.sin(a) * 0.04 + math.sin(a + b * 1.6) * 0.012),
                         (0.018, 0.006, 0.006), rot=(0, -(a + b * 1.6) + math.pi / 2, 0), color=c, parent=h, unlit=True)
        elif n == "sparkle":       # two four-point stars
            for (x, z, r) in ((0, 0, 1.0), (0.07, 0.06, 0.55)):
                for ang in (0, math.pi / 2):
                    prim("cube", "em_star", (x, 0, z), (0.008 * r, 0.004, 0.05 * r), rot=(0, ang, 0), color=c,
                         parent=h, unlit=True)
        else:                      # ? / !
            _emote_text("em_text", "?" if n == "question" else "!", c, h)
        h.scale = (1e-4,) * 3
        out[n] = h
    return out


EMOTE_SCALE = {"medium": 1.7, "wide": 2.6, "side": 1.8, "low": 1.5, "high": 2.2, "tiny": 3.5, "back": 1.8,
               "dutch": 1.3, "worm": 1.4, "top": 1.6}


def emote_amount(t, T):
    """Pops in with a bounce, stays, shrinks away at the end of the shot."""
    if t < 0.1:
        return 0.0
    u = (t - 0.1) / 0.25
    v = 1.25 * u * 2 if u < 0.5 else 1.25 - 0.25 * (u - 0.5) * 2 if u < 1 else 1.0
    return max(0.0, v * min(1.0, (T - t) / 0.15))


_model = pick_model()
if _model:
    print(f"[build] character: {_model.name}")
    RIG = VRoidRig(_model, EP.get("character"))
    B_HEAD = BONES["head"]
    RIG.emotes = build_emotes(RIG)
    import blender_hats                 # "[hat: propeller]": silly hats on her head
    RIG.hats = blender_hats.build(RIG, types.SimpleNamespace(**globals()))
else:
    print("[build] character: placeholder")
    RIG = build_catgirl(EP.get("character"))


# --------------------------------------------------------------------------- poses & animations
def default_pose():
    # relaxed stance: arms slightly away from the body and a touch forward, soft elbows
    return dict(loc=Vector(), yaw=0.0, bob=0.0, lean=0.0, twist=0.0, sway=0.0, shift=0.0,
                legL=0.0, legR=0.0, armL=-0.06, armR=-0.06, raiseL=0.16, raiseR=0.16, elbowL=0.12, elbowR=0.12,
                rotL=0.0, rotR=0.0, wristL=0.0, wristR=0.0,
                nod=0.0, tilt=0.0, turn=0.0, earL=0.0, earR=0.0, ear_spread=0.25,
                tail_lift=0.0, tail_sway=0.0, tail_speed=1.0,
                eye=[1.0, 1.0], brow=0.0, brow_up=0.0, mouth=[1.0, 1.0],
                kneeL=0.0, kneeR=0.0, expr="neutral", blink=False, talk_amt=0.0,
                toesL=0.0, toesR=0.0,      # heel up (radians)
                flat_feet=0.0,             # 1 = the soles stay level when the knees bend
                roll=0.0, lift=0.0)        # whole body tipped onto her side / raised (lie_down)


def env(t, T, seg, r=0.25):
    """0->1->0 weight for an action. Only ramps at the very start/end of the video: between actions the
    Smoother springs from one pose into the next (no dip back to a neutral pose in between)."""
    a = 1.0 if seg["prev_same"] else smooth(t / r)
    b = 1.0 if seg["next_same"] else smooth((T - t) / r)
    return min(a, b)


def wob(t, f, ph=0.0):
    """Smooth organic noise: two incommensurate sines (never repeats exactly)."""
    return 0.65 * math.sin(t * f + ph) + 0.35 * math.sin(t * f * 2.31 + ph * 1.7 + 1.3)


def vary(seg):
    """Six numbers 0..1, the same for every beat of one script line and different for the next line (and for
    someone standing elsewhere): how many nods, which hand talks, how big - so two lines never move alike."""
    v = seg.get("_v")
    if v is None:
        si = seg.get("shot")
        line = SHOTS[si].get("beat_group", si) if isinstance(si, int) and 0 <= si < len(SHOTS) else seg["f0"]
        r = random.Random(f"{line}|{seg['p0'].x:.1f}|{seg['p0'].y:.1f}")
        v = seg["_v"] = [r.random() for _ in range(6)]
    return v


def bend(e):
    """Elbow weight for a gesture weight e: the elbow bends first on the way in and straightens last on the way out -
    blending every joint at once swung the arm out straight halfway (a poke / a T-pose in sneeze, facepalm, hug)."""
    return math.sqrt(max(0.0, e))


def settle(t, dur, fade=0.45):
    """1 while a gesture plays, then eases to 0: a person nods two or three times and stops - nodding for a whole
    3-second shot read as a machine."""
    return 1.0 - smooth((t - dur) / fade)


def rest(p, t, T, seg, k):
    """Standing life under a gesture, and once it has settled (k -> 0) the dance and her talking hands come back."""
    q = dict(p)
    a_idle(p, t, T, seg)
    if k < 1.0:
        a_stand(q, t, T, seg)
        for c, v in q.items():
            if isinstance(v, float):
                p[c] = lerp(v, p[c], k)
    p["calm"] = k < 0.3


_BLINKS = []


def blinking(tg):
    """Blinks at uneven gaps (1.8-5.2 s), now and then a double blink - a fixed 3.3 s beat looked mechanical."""
    if not _BLINKS:
        r, t = random.Random(7), 0.6
        while t < TOTAL / FPS + 12:
            _BLINKS.append(t)
            if r.random() < 0.2:
                _BLINKS.append(t + 0.28)
            t += r.uniform(1.8, 5.2)
    i = bisect.bisect_right(_BLINKS, tg) - 1
    return i >= 0 and tg - _BLINKS[i] < 0.13


def hip_height():
    return float(getattr(RIG, "hip_h", HIP_Z))


# --------------------------------------------------------------------------- the smoother (follow-through)
SPRINGS = {   # channel: (frequency Hz, damping ratio). Lower damping = more overshoot / bounce
    "raiseL": (3.2, 0.62), "raiseR": (3.2, 0.62), "armL": (3.2, 0.62), "armR": (3.2, 0.62),
    "elbowL": (3.8, 0.6), "elbowR": (3.8, 0.6), "rotL": (3.2, 0.8), "rotR": (3.2, 0.8),
    "wristL": (3.2, 0.8), "wristR": (3.2, 0.8),
    "nod": (3.0, 0.85), "tilt": (2.6, 0.85), "turn": (2.8, 0.85),
    "lean": (2.4, 0.9), "sway": (2.2, 0.9), "twist": (2.6, 0.85), "shift": (2.0, 1.0), "bob": (6.0, 0.9),
    "legL": (7.0, 0.95), "legR": (7.0, 0.95), "kneeL": (7.0, 0.95), "kneeR": (7.0, 0.95),
    "earL": (5.0, 0.4), "earR": (5.0, 0.4), "ear_spread": (4.0, 0.5), "tail_lift": (2.5, 0.5),
    "toesL": (5.0, 1.0), "toesR": (5.0, 1.0), "flat_feet": (5.0, 1.0),
    "roll": (1.6, 1.0), "lift": (1.6, 1.0),      # lying down / getting up takes about half a second
}
ARM_CHANNELS = [n + s for s in "LR" for n in ("arm", "raise", "rot", "elbow", "wrist")]
HAND_UP = 1.0                     # an elbow bent or an arm raised (radians) past this: the hand is up by her head
ARM_BLEND_S = 0.5                 # s an arm takes from one action's pose into the next one's


class Smoother:
    """Critically-damped-ish springs on the pose channels: joints lag, overshoot a little and settle, and one
    action blends into the next. Locomotion legs bypass it (p['raw_legs']) so feet don't slide."""

    def __init__(self):
        self.x, self.v = {}, {}
        self.key, self.loc, self.roll, self.aim, self.arms, self.fade = None, None, 0.0, {}, {}, None
        self.held = False
        self.desk = {}                 # desk_hands' pull, per hand

    def ease_arms(self, p, s):
        """Where the action changes (a cut, her talking hands starting or stopping) the arms' target jumps, and a
        spring that is pulled that hard covers a quarter of the way in its first frame: the arms fade from where they
        were to the new action over ARM_BLEND_S (a gesture: a third of its time at most, it has to be seen). A
        crossfade, so never outside the two poses. Moves inside an action (a clap, a stressed word) are left alone."""
        aim = {c: p[c] for c in ARM_CHANNELS}
        key = (s["f0"] - round(s.get("_t0", 0.0) * FPS),       # the beats of one line are one action
               bool(p.get("talking") and p.get("calm")))       # (only calm hands talk)
        if self.key not in (None, key):
            if (p["loc"] - self.loc).length > 0.3 or p["roll"] - self.roll > 0.5:       # somewhere else (onto a chair, on a bed): she starts there in her pose
                self.x, self.v, self.fade = {}, {}, None
            elif abs(p["roll"] - self.roll) > 0.5:         # she gets up from lying on her arm
                self.fade = None
            elif max(abs(aim[c] - self.aim[c]) for c in aim) > 0.1:
                span = ARM_BLEND_S if s.get("anim") == "idle" else min(ARM_BLEND_S, s.get("_T", s["n"] / FPS) / 3)
                self.fade = [0.0, span, self.arms]
                if p.get("holding") and not self.held and max(self.arms["elbowR"], self.arms["raiseR"]) > HAND_UP:
                    for c, v in HOLD_ARM.items():       # her hand was up by her face: the thing would come down past it
                        self.arms[c], self.x[c], self.v[c] = v, v, 0.0
        self.held = bool(p.get("holding"))
        self.key, self.loc, self.roll, self.aim = key, p["loc"].copy(), p["roll"], aim
        if self.fade:
            self.fade[0] += 1.0 / FPS                      # one frame on already: a 2 fps storyboard shows the new pose
            u = smooth(self.fade[0] / self.fade[1])
            for c in ARM_CHANNELS:
                p[c] = lerp(self.fade[2][c], p[c], u)
            if u >= 1.0:
                self.fade = None
        self.arms = {c: p[c] for c in ARM_CHANNELS}

    def apply(self, p, s):
        """s: the segment (action) this frame belongs to."""
        self.ease_arms(p, s)
        # steps of at most 1/96 s whatever the frame rate: at 24 fps that's the old 4 per frame; a 2 fps storyboard
        # took 1/8 s steps, the 7 Hz springs blew up and she flew off the screen (only her shadow was left)
        steps = max(4, math.ceil(96 / FPS))
        dt = 1.0 / FPS / steps
        for ch, (f, z) in SPRINGS.items():
            target = p[ch]
            if ch not in self.x:
                self.x[ch], self.v[ch] = target, 0.0
                continue
            if p.get("raw_legs") and ch in ("legL", "legR", "kneeL", "kneeR", "bob", "shift"):
                self.x[ch], self.v[ch] = target, 0.0
                continue
            w = 2 * math.pi * f
            x, v = self.x[ch], self.v[ch]
            for _ in range(steps):
                v += (w * w * (target - x) - 2 * z * w * v) * dt
                x += v * dt
            self.x[ch], self.v[ch] = x, v
            p[ch] = x


def leg_ik(p, thigh, shin):
    """Lowering the hips (bob < 0) bends the knees so the feet stay on the floor instead of sinking."""
    if p.get("no_ik"):
        return
    drop = min(0.0, p["bob"])
    if drop > -1e-4:
        return
    L1, L2 = thigh, shin
    D = max(0.25 * (L1 + L2), L1 + L2 + drop)
    k = math.pi - math.acos(clamp((L1 * L1 + L2 * L2 - D * D) / (2 * L1 * L2), -1.0, 1.0))
    a = math.acos(clamp((L1 * L1 + D * D - L2 * L2) / (2 * L1 * D), -1.0, 1.0))
    for s in "LR":
        p["leg" + s] -= a
        p["knee" + s] += k
    p["lean"] += 0.35 * a          # lean in a little to stay balanced


# --------------------------------------------------------------------------- animations
def a_idle(p, t, T, seg):
    """Alive standing: slow weight shift onto one leg (the other knee relaxes), chest counter-sway,
    a drifting head and a little arm movement. On the video's own clock (no jump back at every cut), the phase
    from where she stands so two people never sway in step."""
    ph = round(seg["p0"].x) * 3.1 + round(seg["p0"].y) * 1.7
    t = (seg["f0"] - 1) / FPS + t - seg.get("_t0", 0.0)
    sh = 0.022 * wob(t, 0.55, ph)
    p["shift"] += sh
    p["kneeL"] += max(0.0, -sh) * 5.0
    p["kneeR"] += max(0.0, sh) * 5.0
    p["sway"] -= sh * 2.2
    p["tilt"] += 0.035 * wob(t, 0.7, ph + 2) + sh * 1.2
    p["turn"] += 0.05 * wob(t, 0.42, ph + 3)
    p["nod"] += 0.025 * wob(t, 0.6, ph + 4)
    p["raiseL"] += 0.025 * wob(t, 0.9, ph + 5)
    p["raiseR"] += 0.025 * wob(t, 0.8, ph + 6)
    p["armL"] += 0.03 * wob(t, 0.75, ph + 7)
    p["armR"] += 0.03 * wob(t, 0.7, ph + 8)
    p["calm"] = True


def _idle_beat(t, seg, per):
    """(video clock, phase, size) of a dancing idle. The clock and the phase run on through every cut; the
    start and a slow drift come from where they stand, the size from the line. Everyone else is clearly slower or
    faster than she is: at nearly her tempo, she and a co-star swayed like a mirror image for a whole line."""
    t = (seg["f0"] - 1) / FPS + t - seg.get("_t0", 0.0)
    r = random.Random(f"{seg['p0'].x:.1f}|{seg['p0'].y:.1f}")
    start, pace = r.random(), 0.97 + 0.06 * r.random()
    if seg.get("who") != PRIMARY:
        pace *= r.choice((0.82, 1.18))
    ph = math.tau * (start + t / per * pace)
    return t, ph + 0.4 * wob(t, 0.5, ph=math.tau * r.random()), 0.85 + 0.3 * vary(seg)[3]


# "A cute little dance so people are not standing still" (the user, 2026-12-16; picked from three on 2026-12-17).
def a_idle_bounce(p, t, T, seg, size=1.0):
    """Weight from foot to foot with a soft dip in between, shoulders against the hips, loose arms swinging late."""
    a_idle(p, t, T, seg)
    p["flat_feet"] = 1.0
    _, ph, k = _idle_beat(t, seg, 2.1)
    k *= size
    s = math.sin(ph) * (1.3 - 0.3 * math.sin(ph) ** 2) * k        # stays a moment on each foot
    p["shift"] += 0.045 * s
    p["bob"] -= 0.02 * math.cos(ph) ** 2 * k
    for side, free in (("R", s), ("L", -s)):                      # the foot without weight: heel up, knee soft
        p["leg" + side] -= 0.11 * max(0.0, free)
        p["knee" + side] += 0.24 * max(0.0, free)
        p["toes" + side] = 0.07 * max(0.0, free)
    p["sway"] -= 0.1 * s
    p["twist"] += 0.07 * math.sin(ph - 0.4) * k
    p["tilt"] += 0.17 * math.sin(ph - 0.3) * k
    swing = math.sin(ph - 0.7) * k
    p["armL"] += 0.11 * swing
    p["armR"] -= 0.11 * swing
    p["raiseL"] += 0.12 + 0.04 * swing                            # (lower, a hand dips into her flared skirt)
    p["raiseR"] += 0.12 - 0.04 * swing


def a_idle_sway(p, t, T, seg, size=1.0):
    """Little penguin hands beside the skirt, turning slowly left and right, up on the toes at each end."""
    a_idle(p, t, T, seg)
    p["flat_feet"] = 1.0
    _, ph, k = _idle_beat(t, seg, 2.3)
    k *= size
    s = math.sin(ph) * (1.3 - 0.3 * math.sin(ph) ** 2) * k
    put(p, {**arm("R", SKIRT_HANDS), **arm("L", SKIRT_HANDS), "wristL": 0.7, "wristR": 0.7}, 1.0)
    p["armL"] += 0.1 * math.sin(ph - 0.8) * k                     # the arms trail the turn
    p["armR"] -= 0.1 * math.sin(ph - 0.8) * k
    p["twist"] += 0.3 * s
    p["turn"] -= 0.18 * s                                         # the face stays with you
    p["tilt"] += 0.08 * s
    p["shift"] += 0.015 * s
    p["toesL"] = p["toesR"] = 0.3 * size * smooth((abs(math.sin(ph)) - 0.55) / 0.45)


SKIRT_HANDS = (0.04, 0.36, 0.0, 0.0)
CLOSE_CAMS = {"closeup", "dramatic", "pov"}
CLOSE_SIZE = 0.33         # the share of the dance these cameras get: at full size the head drifts about the frame
STILL_CAMS = {"macro", "selfie"}      # ... but here even that rocks the room behind her eyes, or her phone hand in the frame
CALM_SIZE = 0.5           # calm and deadpan kinds: alive, but not cheerful
SIZE_EASE = 0.5           # seconds from one size to the next inside a line (the camera may glide there, not cut)
PRESSED = 0.45            # metres: whoever is nearer (after a hug) would dance their arms into each other, so both stand
STILL_FACES = {"sad", "scared", "angry"}


def _video_size():
    """The whole video's share of the dance: none in a set without ground or about a war or an illness - unless the
    kind jokes ("How heavy does a nuclear burger taste?") - and CALM_SIZE for a calm or deadpan kind."""
    import autopick
    import templates
    kind = EP.get("template") or ""
    tone = (templates.TEMPLATES.get(kind) or {}).get("tone", "")
    jokes = kind in templates.MADE_UP or "cosy" in tone
    if (EP.get("set_recipe") or {}).get("air") or not jokes and autopick.SERIOUS.search(EP.get("title") or ""):
        return 0.0
    return CALM_SIZE if re.search(r"\b(calm|deadpan)\b", tone) else 1.0


def _dance(si):
    """One answer for all beats of shot si's script line: "" (plain standing), "sway" (her happy line) or "bounce"."""
    if "video" not in _DANCE:
        _DANCE["video"] = _video_size()
    group = SHOTS[si].get("beat_group")
    line = [k for k, s in enumerate(SHOTS) if k == si or group is not None and s.get("beat_group") == group]
    if line[0] not in _DANCE:
        shots, first = [SHOTS[k] for k in line], SHOTS[line[0]]
        near = [(math.hypot(x - g["p0"].x, y - g["p0"].y), r)
                for g in TRACKS[PRIMARY]["segs"] if g["shot"] in line for x, y, r in _in_the_way(PRIMARY)(g)]
        still = not _DANCE["video"] or any(d < PRESSED for d, _ in near) or any(
            s.get("big") or s.get("deadpan")
            or {s.get("expression"), ANIM_EXPR.get(s.get("action"))} & STILL_FACES for s in shots)
        happy = _DANCE["video"] == 1.0 and first.get("expression") == "happy" and speaker_of(first) == PRIMARY \
            and not HELD & set(line) and not any(d < r + 0.55 for d, r in near)      # her arms are wide
        _DANCE[line[0]] = "" if still else "sway" if happy else "bounce"
    return _DANCE[line[0]]


def _dance_size(si, fr):
    """How big shot si's dance is at frame fr: by its camera and the kind of video, eased from the line's shot before."""
    def own(k):
        cam = SHOTS[k].get("camera")
        return 0.0 if cam in STILL_CAMS else min(_DANCE["video"], CLOSE_SIZE if cam in CLOSE_CAMS else 1.0)
    group, i = SHOTS[si].get("beat_group"), shot_info[si]
    if not si or group is None or SHOTS[si - 1].get("beat_group") != group:
        return own(si)
    return lerp(own(si - 1), own(si), smooth((fr - i["f0"]) / min(i["n"], SIZE_EASE * FPS)))


_DANCE = {}


def a_stand(p, t, T, seg):
    """How everyone stands: a small dance, or plain standing (a_idle) where that would look wrong."""
    fr = seg["f0"] + round((t - seg.get("_t0", 0.0)) * FPS)          # (a guest's wait runs on over several lines)
    si = max(0, bisect.bisect_right([i["f0"] for i in shot_info], fr) - 1)
    if not shot_info or seg["a"].get("_seat") is not None or max(seg.get("alt0", 0.0), seg.get("alt1", 0.0)) > 0.05:
        how = ""
    else:
        how = _dance(si)
    size = _dance_size(si, fr) if how else 0.0
    if not size:
        a_idle(p, t, T, seg)
    elif how == "sway" and seg.get("who") == PRIMARY:
        a_idle_sway(p, t, T, seg, size)
    else:
        a_idle_bounce(p, t, T, seg, size)


def _trap(u, r=0.22):
    """Distance covered (0..1) for a trapezoid speed profile with ramps r: ease in, cruise, ease out."""
    u = clamp(u)
    vmax = 1.0 / (1.0 - r)
    if u < r:
        return 0.5 * vmax * u * u / r
    if u > 1 - r:
        w = 1 - u
        return 1.0 - 0.5 * vmax * w * w / r
    return 0.5 * vmax * r + vmax * (u - r)


def _speed(u, r=0.22):
    u = clamp(u)
    return min(1.0, u / r, (1 - u) / r) if 0 < u < 1 else 0.0


def _locomote(p, t, T, seg, stride, amp, bob, lean, crouch=0.0, arms=0.7):
    """Walk/run/sneak. Steps are driven by the distance covered (no foot sliding), speed eases in and out,
    hips drop at each footfall, the chest counter-twists against the legs and the head stays steady."""
    p0, p1 = seg["p0"], seg["p1"]
    d = p1 - p0
    dist = d.length
    tin, tout = (0.0, 0.0) if seg.get("aside") else (min(0.25, T * 0.2), min(0.3, T * 0.2))     # (aside: no turn to walk)
    if (seg.get("a") or {}).get("_in"):
        tin = 0.0                                        # (walks in from outside the frame: already on their way)
    if dist < 1e-3:
        u, move_yaw = 0.0, seg["y0"]
    else:
        u = clamp((t - tin) / max(1e-3, T - tin - tout))
        move_yaw = math.atan2(d.x, -d.y)
    s_cov = _trap(u)
    mv = _speed(u) if dist > 1e-3 else 0.0
    p["loc"] = p0.lerp(p1, s_cov)
    if t < tin:
        p["yaw"] = lerp_angle(seg["y0"], move_yaw, smooth(t / tin))
    elif t > T - tout:
        p["yaw"] = lerp_angle(move_yaw, seg["y1"], smooth((t - (T - tout)) / tout))
    else:
        p["yaw"] = move_yaw
    ph = 2 * math.pi * (dist * s_cov) / stride       # one full cycle (two steps) per stride
    a = amp * (0.35 + 0.65 * mv) * min(1.0, mv * 3)
    s = math.sin(ph)
    p["legL"], p["legR"] = s * a, -s * a
    p["kneeL"] = a * 1.25 * max(0.0, math.sin(ph - 1.1)) + 0.08 * mv
    p["kneeR"] = a * 1.25 * max(0.0, -math.sin(ph - 1.1)) + 0.08 * mv
    p["raw_legs"] = True
    p["armL"], p["armR"] = -s * a * arms - 0.05, s * a * arms - 0.05
    p["elbowL"] = 0.3 + 0.35 * max(0.0, s) * a / max(amp, 1e-3) * mv
    p["elbowR"] = 0.3 + 0.35 * max(0.0, -s) * a / max(amp, 1e-3) * mv
    p["bob"] += bob * (abs(math.cos(ph)) - 0.55) * mv - crouch * min(1.0, mv * 3)
    p["shift"] += 0.018 * math.cos(ph) * mv
    p["twist"] += -0.14 * s * a / max(amp, 1e-3) * mv
    p["lean"] += lean * mv
    p["nod"] -= lean * 0.6 * mv                          # keep the eyes level
    p["tail_speed"] = 1.6


def a_walk(p, t, T, seg):
    _locomote(p, t, T, seg, 1.3, 0.45, 0.03, 0.05)


def a_run(p, t, T, seg):
    _locomote(p, t, T, seg, 2.1, 0.8, 0.06, 0.25, arms=0.9)
    p["elbowL"] += 0.9
    p["elbowR"] += 0.9
    p["raiseL"] = p["raiseR"] = 0.25
    p["earL"] = p["earR"] = 0.4


def a_sneak(p, t, T, seg):
    _locomote(p, t, T, seg, 0.95, 0.32, 0.015, 0.3, crouch=0.14, arms=0.3)
    p["raiseL"] = p["raiseR"] = 0.45
    p["armL"] -= 0.7
    p["armR"] -= 0.7
    p["elbowL"] = p["elbowR"] = 1.3          # tiptoe "paws up"
    p["earL"] = p["earR"] = 0.5
    p["tail_lift"] = -0.3
    p["turn"] += 0.25 * wob(t, 1.3)          # glancing around


def a_jump(p, t, T, seg):
    """Wind-up (crouch, arms swing back), launch (arms up), tuck in the air, land (absorb), recover."""
    times, h = seg["a"].get("times", 1), seg["a"].get("height", 0.4)   # 0.9 m cleared every camera
    per = T / times
    u = (t % per) / per
    if u < 0.25:                     # wind-up
        c = smooth(u / 0.25)
        p["bob"] -= 0.16 * c
        p["lean"] += 0.25 * c
        p["armL"] = p["armR"] = 0.55 * c
        p["raiseL"] = p["raiseR"] = 0.2
    elif u < 0.75:                   # in the air
        v = (u - 0.25) / 0.5
        p["loc"] = p["loc"] + Vector((0, 0, 4 * h * v * (1 - v)))
        p["raiseL"] = p["raiseR"] = 2.3
        p["armL"] = p["armR"] = -0.3
        p["elbowL"] = p["elbowR"] = 0.35
        tuck = math.sin(v * math.pi)
        p["legL"], p["legR"] = -0.7 * tuck, -0.25 * tuck
        p["kneeL"], p["kneeR"] = 1.3 * tuck, 0.7 * tuck
        p["lean"] -= 0.1 * tuck
        p["earL"] = p["earR"] = -0.3
        p["tail_lift"] = 0.8
    else:                            # landing: absorb, then stand up
        c = 1 - smooth((u - 0.75) / 0.25)
        p["bob"] -= 0.14 * c
        p["lean"] += 0.18 * c
        p["raiseL"] = p["raiseR"] = 0.16 + 0.5 * c


def a_wave(p, t, T, seg):
    """Arm out to the side, forearm up, hand waving from the elbow; the body leans into it."""
    v = vary(seg)
    k = settle(t, 0.35 + (3 + int(v[3] * 2)) * math.tau / 11, 0.5)      # arm up, 3-4 swings, arm down
    e = env(t, T, seg) * k
    w = math.sin(t * 11)
    rest(p, t, T, seg, k)
    p["raiseR"] = lerp(0.16, 1.25, e)
    p["armR"] = -0.25 * e
    p["rotR"] = 1.45 * e
    p["elbowR"] = lerp(0.12, 1.35 + 0.35 * w, e)
    p["tilt"] += 0.12 * e
    p["sway"] -= 0.06 * e
    p["shift"] += 0.015 * e
    p["raiseL"] += 0.05 * e


def a_surprised(p, t, T, seg):
    e = env(t, T, seg, 0.12) * (1.0 - 0.4 * smooth((t - 1.0) / 0.8))   # the flinch, then the hands come down some
    hop = max(0.0, math.sin(min(1.0, t / 0.35) * math.pi)) * 0.12
    p["loc"] = p["loc"] + Vector((0, 0, hop))
    # startled: hands flung up beside her head (elbows bent, not a T-pose), easing a little after the flinch
    jolt = 1.0 + 0.15 * max(0.0, math.sin(min(1.0, t / 0.35) * math.pi))
    p["raiseL"] = p["raiseR"] = lerp(0.16, 1.05 * jolt, e)
    p["armL"] = p["armR"] = -0.4 * e
    p["elbowL"] = p["elbowR"] = 1.5 * bend(e)
    p["lean"] -= 0.18 * e
    p["nod"] -= 0.12 * e
    p["earL"] = p["earR"] = -0.45 * e
    p["tail_lift"] = 1.0 * e
    p["tail_sway"] = 0.3 * e
    p["tail_speed"] = 3.0


def a_sad(p, t, T, seg):
    e = env(t, T, seg, 0.4)
    # close by, a deep bow hides her eyes behind her fringe (a guest's own event has no shot)
    near = "shot" in seg and SHOTS[seg["shot"]].get("camera") in ("closeup", "waist")
    p["nod"] += (0.05 if near else 0.38) * e
    p["earL"] = p["earR"] = 0.9 * e
    p["tail_lift"] = -1.0 * e
    p["lean"] += 0.12 * e
    p["raiseL"] = p["raiseR"] = lerp(0.16, 0.06, e)
    p["armL"] = p["armR"] = -0.15 * e
    p["elbowL"] = p["elbowR"] = 0.35 * e              # hands drift together in front
    p["bob"] -= 0.03 * e
    p["sway"] += 0.04 * wob(t, 0.5) * e               # a slow, heavy sway
    p["tail_speed"] = 0.4


def a_angry(p, t, T, seg):
    e = env(t, T, seg, 0.15)
    st = math.sin(t * 8) * settle(t, 1.0 + 0.6 * vary(seg)[3], 0.4)     # stomps a few times, not all shot
    p["legL"] = -0.4 * max(0.0, st) * e
    p["legR"] = -0.4 * max(0.0, -st) * e
    p["kneeL"] = 0.6 * max(0.0, st) * e
    p["kneeR"] = 0.6 * max(0.0, -st) * e
    p["bob"] -= 0.04 * abs(st) * e                    # stomp down into each step
    p["raiseL"] = p["raiseR"] = lerp(0.16, 0.5, e)
    p["armL"] = p["armR"] = -0.55 * e
    p["elbowL"] = p["elbowR"] = 1.4 * bend(e) + 0.15 * abs(st) * bend(e)     # fists up, shaking
    p["lean"] += 0.12 * e
    p["nod"] += 0.08 * e
    p["turn"] += 0.08 * math.sin(t * 20) * e * abs(st) ** 0.3
    p["earL"] = p["earR"] = 0.75 * e
    p["ear_spread"] = 0.25 + 0.5 * e
    p["tail_lift"] = 0.8 * e
    p["tail_sway"] = 0.4 * e
    p["tail_speed"] = 4.0


def a_think(p, t, T, seg):
    e = env(t, T, seg, 0.3)
    arm_, raise_, rot, elbow = animlib.ARM["hand_to_chin"]
    p["armR"], p["rotR"] = arm_ * e, rot * e
    p["elbowR"] = elbow * bend(e)
    p["raiseR"] = lerp(0.16, raise_, e)
    # other arm across the body, holding the elbow (unturned it pointed at the lens: a selfie had that hand over her eye)
    p["armL"], p["rotL"] = -0.6 * e, -1.2 * e
    p["elbowL"] = 1.2 * bend(e)
    p["raiseL"] = lerp(0.16, 0.1, e)
    p["tilt"] += 0.2 * e + 0.04 * wob(t, 0.8) * e
    p["nod"] -= 0.12 * e
    p["turn"] += 0.2 * e
    p["shift"] += 0.02 * e
    p["earR"] = -0.2 * e
    p["eye"] = [1.0, 0.85]             # (not calm: her talking hand would come up past the other one, over her eyes)


def a_laugh(p, t, T, seg):
    v = vary(seg)
    s_k = settle(t, 1.1 + 0.7 * v[3], 0.6)
    e = env(t, T, seg, 0.2) * s_k
    rest(p, t, T, seg, s_k)
    k = abs(math.sin(t * 13))
    p["lean"] -= 0.12 * e
    p["bob"] += 0.015 * k * e
    p["nod"] += (-0.12 + 0.09 * math.sin(t * 13)) * e
    p["sway"] += 0.05 * math.sin(t * 3) * e
    p["raiseL"] = p["raiseR"] = lerp(0.16, 0.35, e)
    p["armL"] = p["armR"] = -0.6 * e
    p["elbowL"] = p["elbowR"] = 1.25 * bend(e)     # hands to belly


def a_dance(p, t, T, seg):
    """A little groove: bounce on the beat (knees), hips side to side, alternating arm pumps with bent elbows."""
    e = env(t, T, seg, 0.2)
    w = t * 2 * math.pi * 2.0                 # 120 bpm
    beat = abs(math.sin(w / 2))
    side = math.sin(w / 2)
    p["bob"] -= 0.06 * beat * e
    p["shift"] += 0.035 * side * e
    p["sway"] -= 0.12 * side * e
    p["twist"] += 0.2 * math.sin(w / 4) * e
    up_l, up_r = max(0.0, side), max(0.0, -side)
    p["raiseL"] = lerp(0.16, 0.6 + 0.9 * up_l, e)
    p["raiseR"] = lerp(0.16, 0.6 + 0.9 * up_r, e)
    p["armL"] = -0.45 * e
    p["armR"] = -0.45 * e
    p["rotL"] = (0.4 + 0.9 * up_l) * e
    p["rotR"] = (0.4 + 0.9 * up_r) * e
    p["elbowL"] = lerp(0.12, 1.3 - 0.5 * up_l, e)
    p["elbowR"] = lerp(0.12, 1.3 - 0.5 * up_r, e)
    p["tilt"] += 0.12 * side * e
    p["nod"] += 0.06 * beat * e
    p["yaw"] += 0.25 * math.sin(t * 2.2) * e
    p["tail_speed"] = 2.5


def a_spin(p, t, T, seg):
    e = env(t, T, seg)
    p["yaw"] += 2 * math.pi * seg["a"].get("turns", 1) * smooth(t / T)
    sp = math.sin(math.pi * clamp(t / T))
    p["raiseL"] = p["raiseR"] = lerp(0.16, 0.75, sp * e)      # arms float out as she spins, elbows soft
    p["elbowL"] = p["elbowR"] = lerp(0.12, 0.5, sp * e)
    p["armL"] = p["armR"] = -0.25 * sp * e
    p["tilt"] += 0.1 * sp * e
    p["bob"] += 0.02 * sp * e


def a_celebrate(p, t, T, seg):
    k = settle(t, 1.6 + 0.8 * vary(seg)[3], 0.6)
    e = env(t, T, seg, 0.15) * k
    rest(p, t, T, seg, k)
    hop = abs(math.sin(t * math.pi * 2))
    p["loc"] = p["loc"] + Vector((0, 0, 0.25 * hop * e))
    # fist pumps, up high and a little forward: straight up (arm -0.2, raise to 1.95) went through her cat ears,
    # lower read as a T-pose (clipcheck: arm -0.45, raise 1.62-1.78 clean)
    p["raiseL"] = p["raiseR"] = lerp(0.16, 1.7 + 0.08 * math.sin(t * 4 * math.pi), e)
    p["armL"] = p["armR"] = -0.45 * e
    p["rotL"] = p["rotR"] = 1.3 * e
    p["elbowL"] = p["elbowR"] = lerp(0.12, 0.7 + 0.5 * hop, e)
    p["legL"], p["legR"] = -0.2 * hop * e, 0.05 * e
    p["kneeL"] = 0.4 * hop * e
    p["lean"] -= 0.08 * e
    p["tail_lift"] = 1.0 * e
    p["tail_speed"] = 3.0
    p["earL"] = p["earR"] = -0.3 * e


def a_nod(p, t, T, seg):
    v = vary(seg)
    e = env(t, T, seg, 0.1) * settle(t, (2 + int(v[3] * 2)) * math.tau / 8, 0.35) * (0.8 + 0.35 * v[4])
    a_stand(p, t, T, seg)
    p["nod"] += 0.22 * math.sin(t * 8) * e
    p["lean"] += 0.03 * math.sin(t * 8 - 0.6) * e      # the body follows a little
    p["calm"] = True


def a_shake_head(p, t, T, seg):
    v = vary(seg)
    k = settle(t, (2 + int(v[3] * 2)) * math.tau / 9, 0.35)
    e = env(t, T, seg, 0.1) * k * (0.8 + 0.35 * v[4])
    rest(p, t, T, seg, k)
    p["turn"] += 0.38 * math.sin(t * 9) * e
    p["twist"] -= 0.05 * math.sin(t * 9 - 0.5) * e
    p["nod"] += 0.06 * e


SHOULDER_Z = 1.37       # her shoulder's height standing


def a_point(p, t, T, seg):
    """Points out and forward, the way a person does: the shoulder leads, the elbow keeps a little bend,
    the head turns to look where the finger goes, her weight settles onto one leg, and the arm breathes
    slightly while it holds. The other arm rests loosely at her side."""
    e = env(t, T, seg, 0.25)
    rise = smooth(min(1.0, e * 1.3))                      # the arm lifts with ease, not at a constant speed
    hold = 0.5 + 0.5 * math.sin(t * 1.6)                  # slow, tiny breathing while she holds the pose
    tgt = seg.get("_at_xy")
    if tgt is not None and (tgt - p["loc"]).length > 0.3:
        # aimed at something ("turn on the machine"): she turns part of the way to it (never fully away from
        # the camera) and the arm on that side takes the rest, the head looking where the finger goes.
        d = tgt - p["loc"]
        rel = (math.atan2(d.x, -d.y) - p["yaw"] + math.pi) % (2 * math.pi) - math.pi   # > 0: on her left
        # her body turns a third of the way (a side target: ~30 degrees; behind her: ~55), so she stays open to the
        # camera; with a bigger turn plus the head turn she ended up side-on
        most = 0.4 if seg.get("_board") else 0.95
        body = max(-most, min(most, rel * 0.32)) * rise
        p["yaw"] += body
        phi = abs(rel) - abs(body)                        # what the arm still has to cover, 0 = straight ahead
        k = clamp(phi / (math.pi / 2))
        back = clamp((phi - math.pi / 2) / (math.pi / 2))
        sd, sg = ("L", 1.0) if rel > 0 else ("R", -1.0)
        # a thing on stage: the finger goes to its middle, down at a pigeon, up at a giant (level went over its head)
        dip = clamp(math.atan2(SHOULDER_Z - seg["_at_z"], Vector((d.x, d.y)).length) / (math.pi / 2), -0.5, 0.65) \
            if seg.get("_at_z") is not None else 0.0
        # behind her, the arm also rises over the shoulder so it isn't hidden behind her body from the front
        p["raise" + sd] = lerp(0.16, (lerp(0.3, 1.3, k) + 0.35 * back) * (1 - dip), rise)
        p["arm" + sd] = lerp(0.0, (lerp(-1.35, -0.05, k) + 0.6 * back) * (1 - dip) + 0.03 * hold, rise)
        p["nod"] += 0.35 * dip * rise
        p["elbow" + sd] = lerp(0.12, (0.22 + 0.04 * hold) * (1 - 2 * max(0.0, dip)), rise)    # (straighter down: it bends up)
        p["rot" + sd] = lerp(0.0, 0.25, rise)
        # (a board behind her: a look at it as the picture comes, then back to whoever she's telling)
        p["turn"] += sg * min(0.35, phi * 0.3) * rise * ((1 - smooth((t - 1.0) / 0.5)) if seg.get("_board") else 1)
        p["twist"] += sg * 0.12 * rise
        p["lean"] += 0.05 * rise
        p["shift"] -= sg * 0.025 * rise
        other = "R" if sd == "L" else "L"
        p["raise" + other] = lerp(0.16, 0.12, e)
        p["elbow" + other] = lerp(0.12, 0.45, e)
        return
    p["raiseR"] = lerp(0.16, 1.0, rise)                   # diagonally out and forward, readable from the front
    p["armR"] = lerp(0.0, -0.7 + 0.03 * hold, rise)
    p["elbowR"] = lerp(0.12, 0.22 + 0.04 * hold, rise)    # a slight bend, never a stiff straight arm
    p["rotR"] = lerp(0.0, 0.25, rise)
    p["twist"] -= 0.12 * rise                             # shoulder leads the point
    p["turn"] -= 0.22 * rise                              # head follows the finger
    p["tilt"] -= 0.06 * rise
    p["lean"] += 0.05 * rise
    p["shift"] += 0.025 * rise                            # weight onto the other leg
    p["sway"] += 0.01 * math.sin(t * 1.1) * e
    p["raiseL"] = lerp(0.16, 0.12, e)
    p["elbowL"] = lerp(0.12, 0.45, e)                     # the free hand is relaxed and bent


def a_stretch(p, t, T, seg):
    """Cat stretch: arms sweep up in front to reach overhead, up on her toes, then a big forward bow."""
    e = env(t, T, seg, 0.5)
    u = clamp(t / max(T, 1e-3))
    up = smooth(clamp(u / 0.35)) * e
    bow = smooth(clamp((u - 0.5) / 0.3)) * e
    p["armL"] = p["armR"] = -2.85 * up
    p["raiseL"] = p["raiseR"] = lerp(0.16, 0.22, up)
    p["elbowL"] = p["elbowR"] = lerp(0.12, 0.05, up)
    p["lean"] += -0.18 * up * (1 - bow) + 0.65 * bow
    p["bob"] += 0.025 * up * (1 - bow)
    p["nod"] -= 0.15 * up * (1 - bow) + 0.3 * bow
    p["tail_lift"] = 1.0 * e
    p["earL"] = p["earR"] = 0.3 * e


# sitting modestly (the user, 2026-12-04: "you can see under her skirt" when she sat on the floor, knees up and
# apart, filmed from in front at seat height): knees together and both legs angled a little to one side
KNEE_IN_SIGN = 1.0
SIT_KNEES_IN = 0.28
SIT_LEGS_SIDE = 0.35
SEAT_CAM_Z = 1.15       # m: the lowest a camera goes while she sits (x her camera scale)
JUMP_CAM_Z = 2.2        # ... while she's off the ground: the close cameras looked up her skirt (production 2026-12-15)
OFF_GROUND = {"jump", "bunny_hop", "float_up", "float", "fall", "land", "jumping_jacks", "jump_rope", "kick"}
# a knee up or her legs wide apart: no camera lower than while she sits (the floor cameras, 2027-01-01)
LEGS_UP = {"march", "tantrum", "rawr", "pom_poms", "karate_chop", "surf", "airplane", "tightrope", "ride_horse", "gorilla", "lift_weights",
           "throw", "squat", "climb", "yoga_tree"}
# close cameras look a little lower, so she sits higher in the frame: her head began at 40 % of it under bare wall / sky
HEADROOM = {"waist": -0.07, "closeup": -0.07, "dramatic": -0.06, "selfie": -0.07, "pov": -0.06,     # lens shift (share of the height)
            "desk_front": -0.19, "desk_close": -0.2}    # at the desk her face in the top 40 %: a fact card goes under it
MONITOR_FILL, MONITOR_LENS = 0.85, 35   # the Desk's monitor shot: the screen this share of the frame's width, this lens
MONITOR_ASIDE = 1.2                     # ... the next one in a row from this much further back (not the same picture again)


def a_sit(p, t, T, seg):
    """Sit down on the floor: hips all the way down, knees up, hands resting behind her."""
    e = env(t, T, seg, 0.45)
    p["no_ik"] = True
    p["bob"] -= (hip_height() - 0.12) * e
    p["legL"] = p["legR"] = -1.45 * e
    p["kneeL"] = p["kneeR"] = 1.7 * e
    p["knees_in"] = SIT_KNEES_IN * e
    p["legs_side"] = SIT_LEGS_SIDE * e
    p["lean"] -= 0.15 * e
    p["armL"] = p["armR"] = 0.45 * e
    p["raiseL"] = p["raiseR"] = lerp(0.16, 0.28, e)
    p["elbowL"] = p["elbowR"] = 0.2 * e
    p["tail_lift"] = -0.8 * e
    p["calm"] = True


# lying on furniture: how high its top is (m) - "lie on the bed": she lies on the set's nearest bed
LIE_ON = {"bed": 0.5, "sofa": 0.45, "couch": 0.45, "bench": 0.45, "table": 0.75, "hammock": 0.8, "mattress": 0.25,
          "futon": 0.2, "rug": 0.0, "blanket": 0.0, "grass": 0.0, "floor": 0.0}


def a_lie_down(p, t, T, seg):
    """Lie on her side, facing the camera, head resting on her lower arm, knees a little bent. On furniture
    (shot "on": bed, sofa...) she lies along the nearest one of that kind in the set, on top of it, from the first picture on:
    she is there at once, and half a second of turning over showed her from her feet's end."""
    on = seg.get("_on")
    e = env(t, T, {**seg, "prev_same": seg["prev_same"] or bool(on)}, 0.5)
    p["no_ik"] = True
    if on:                                     # her middle over the bed: the feet (the root) half a body to one side
        c, h = on
        side = Vector((math.cos(p["yaw"]), math.sin(p["yaw"]), 0.0))
        p["loc"] = c - side * 0.72
    else:
        h = 0.0
    p["roll"] = LIE_ROLL * e
    p["lift"] = (LIE_LIFT + h) * e
    p["legL"], p["legR"] = -0.45 * e, -0.2 * e
    p["kneeL"], p["kneeR"] = 0.75 * e, 0.45 * e
    p["armL"], p["raiseL"], p["elbowL"] = LIE_ARM_LOW[0] * e, lerp(0.16, LIE_ARM_LOW[1], e), LIE_ARM_LOW[2] * e
    p["armR"], p["raiseR"], p["elbowR"] = -0.25 * e, lerp(0.16, 0.05, e), 0.3 * e
    p["tilt"] += LIE_HEAD * e                  # head held up a little, looking at the camera
    p["tail_lift"] = -0.5 * e
    p["calm"] = True


LIE_ROLL, LIE_LIFT, LIE_HEAD = 1.5708, 0.17, -0.35
LIE_ARM_LOW = (-1.3, 0.3, 1.5)                 # the arm under her head (arm, raise, elbow)


FRONT_BODY = 0.3        # ...the studio body's big cartoon head
FRONT = 0.16            # m: how far her toes / chest stick out in front of her feet's middle


def root_at(p):
    """Where her root (between her feet) is: pitched over forwards she tips over her toes, so it rises by as much as
    they'd sink into the floor ("front": someone else's, a cast person's is scaled)."""
    return p["loc"] + Vector((0, 0, p.get("lift", 0.0) + p.get("front", FRONT) * math.sin(p.get("pitch", 0.0))))


def lying_shadow(p):
    """Where her blob shadow goes: under her feet, or under her middle while she lies on her side (and on the
    furniture's top, raised with her) or face down."""
    if p.get("pitch"):
        return p["loc"] + Vector((math.sin(p["yaw"]), -math.cos(p["yaw"]), 0.0)) * (0.72 * math.sin(p["pitch"]))
    w = clamp(p.get("roll", 0.0) / LIE_ROLL)
    if w < 0.02:
        return p["loc"]
    side = Vector((math.cos(p["yaw"]), math.sin(p["yaw"]), 0.0))
    return p["loc"] + side * (0.72 * w) + Vector((0, 0, max(0.0, p.get("lift", 0.0) - LIE_LIFT)))


def a_kneel(p, t, T, seg):
    """Kneel on both knees, hands together in front, head bowed (at a grave, praying, a quiet moment)."""
    e = env(t, T, seg, 0.45)
    p["no_ik"] = True
    p["bob"] -= hip_height() * KNEEL_DROP * e
    p["legL"] = p["legR"] = 0.0
    p["kneeL"] = p["kneeR"] = 1.55 * e
    # three-quarters to the camera: straight on, the shins behind her are hidden and she just looks short
    p["yaw"] += KNEEL_TURN * e
    p["turn"] -= 0.35 * e
    p["lean"] += 0.1 * e
    p["nod"] += 0.3 * e
    p["armL"] = p["armR"] = -0.55 * e
    p["raiseL"] = p["raiseR"] = lerp(0.16, 0.1, e)
    p["elbowL"] = p["elbowR"] = 1.1 * e
    p["tail_lift"] = -0.7 * e              # (not calm: a talking hand would come up before her bowed face)


KNEEL_TURN = 0.6
KNEEL_DROP = 0.47      # the shin's share of her hip height: the knees touch the ground


def a_kneel_place(p, t, T, seg):
    """Kneel and lay something down (flowers at a grave): lean forward, the right hand goes down to the ground
    in front of her, rests there, comes back; the left hand stays on her knee."""
    a_kneel(p, t, T, seg)
    e = env(t, T, seg, 0.45)
    u = clamp((t - 0.35) / max(0.6, T * 0.75))
    reach = math.sin(math.pi * u) ** 0.6 if 0 < u < 1 else 0.0
    p["lean"] += 0.4 * reach * e
    p["nod"] += 0.15 * reach * e
    p["armR"] = lerp(-0.55, -0.55 - 0.55 * reach, e)
    p["elbowR"] = lerp(1.1, 1.1 - 0.95 * reach, e)
    p["raiseR"] = lerp(0.1, 0.12, e)
    p["armL"], p["elbowL"], p["raiseL"] = -0.3 * e, 0.5 * e, lerp(0.16, 0.12, e)


# Couch date (2026-12-04, from a cosy duo Reel the user sent): everyone in the video sits side by side on the set's
# sofa (shot "seat"), touches the other one (shot "touch": poke / pat / cuddle / arm_around / lap_sit) and kisses
# (shot "kiss"). The seated legs and hips are put on top of whatever the shot's animation does (seated()); the
# touches and the kiss are arm / head poses towards the one beside them (seg["a"]["_side"]: +1 = they sit on my
# left, the +x side when I face the camera - head "turn" and chest "twist" > 0 also go that way).
SEAT_HIP = 0.12          # the hip joint sits this far above the seat (0.09 sank her thighs 3.5 cm into a couch, 2026-12-15)
SEAT_ARMS = (-0.62, 0.1, 0.25, 0.95)           # hands resting in the lap (arm, raise, rot, elbow)
SEAT_TALK = 0.4          # her talking hand from the lap, elbow already bent: at a standing line's size it covered her eye
DESK_ARMS = (-0.3, 0.12, -0.25, 0.95)          # at the desk at rest (shot seat "desk"): hands flat on its top
DESK_PALM = 1.3                                 # forearms turned palm down (still deskC/idle2.png, 2026-12-19)
SEAT_REST = {"idle", "turn", "nod", "shake_head", "look_around", "listen"}
TOUCH_ARMS = {           # the near arm (towards the other one): (arm, raise, rot, elbow)
    "pat":        (-0.45, 2.25, 0.0, 0.65),    # up and over onto their head
    "poke":       (-0.45, 1.9, 0.0, 0.3),      # a finger to their cheek
    "arm_around": (0.15, 1.5, 0.0, 1.0),       # round their shoulders
    "cuddle":     (-0.45, 0.85, 0.0, 0.7),     # round their waist
    "lap_sit":    (-0.7, 1.55, 0.3, 1.45),     # round their neck
    "kiss":       (-0.25, 1.45, -0.5, 1.35),   # the near arm round the other one's shoulders
    "held":       (-0.55, 0.75, 0.0, 0.55),    # the other one's arm round the one on their lap
}
TOUCH_TWIST = 0.35       # the chest turns this far towards the other one while touching
KISS_TWIST, KISS_LEAN, KISS_TURN, KISS_TILT, KISS_SWAY = 0.6, 0.12, 0.75, 0.25, 0.03


def _arm_to(p, side, pose, w):
    for ch, v in zip(("arm", "raise", "rot", "elbow"), pose):
        p[ch + side] = lerp(p.get(ch + side, 0.0), v, w)


def _near_side(seg):
    """The arm on the other one's side: L when they sit on my left (+x)."""
    return "L" if (seg["a"].get("_side") or 1) > 0 else "R"     # alone: _side None


def seated(p, t, T, seg, hip):
    """Sitting on the seat (a sofa, a bed, a bench: seg["a"]["_seat"] = its height; 0 = on the floor), on top of
    the shot's own animation: hips down onto it, thighs forward, shins hanging (on the floor: knees up). Calm
    animations get the hands in the lap; the head turns to whoever is talking (seg["a"]["_look"])."""
    a = seg["a"]
    h = float(a.get("_seat") or 0.0)
    p["no_ik"] = True
    p["raw_legs"] = True                      # snapped, not sprung: a cut onto the sofa doesn't slide her down
    if h > 0.15:
        p["bob"] = -(hip - h - SEAT_HIP) + 0.25 * p["bob"]
        p["legL"], p["legR"] = -1.48, -1.56
        p["kneeL"], p["kneeR"] = 1.42, 1.58
    else:
        p["bob"] = -(hip - 0.12) + 0.25 * p["bob"]
        p["legL"] = p["legR"] = -1.45
        p["kneeL"] = p["kneeR"] = 1.7
        p["legs_side"] = SIT_LEGS_SIDE * -float(a.get("_side") or 1)   # knees angled away from the other one (alone: None)
    p["knees_in"] = SIT_KNEES_IN
    p["shift"] = 0.0
    p["lean"] -= 0.05
    if seg["anim"] in SEAT_REST:
        for side in "LR":
            _arm_to(p, side, DESK_ARMS if a.get("_desk") else SEAT_ARMS, 1.0)
        p["desk_rest"] = bool(a.get("_desk"))   # at the desk her hands stay on it while she talks (gestures: a line asks)
        if a.get("_desk"):
            p["hand_L"] = p["hand_R"] = "flat"
            p["palmL"] = p["palmR"] = DESK_PALM
    look = float(a.get("_look") or 0.0)
    if look:
        p["turn"] += look * smooth(min(1.0, t / 0.35))
        p["twist"] += 0.25 * look * smooth(min(1.0, t / 0.35))
    p["tail_lift"] = -0.6
    p["calm"] = seg["anim"] not in ("think", "scared")    # (a talking hand would come up over her eyes)
    if not a.get("_desk"):
        p["gesture_scale"] = SEAT_TALK


# her arm seen from the side (measured on her model at Desk Corner, 2026-12-19): shoulder to elbow to wrist ARM_LEN each,
# "arm" swings it forward, "elbow" bends the forearm on up. The desk's back edge is DESK_REACH in front of her shoulder and
# its top DESK_DROP under it: a wrist further out than the edge must stay over the top
ARM_LEN, DESK_REACH, DESK_DROP = 0.24, 0.14, 0.26
HAND_LEN = 0.08         # wrist to fingertips: the forearm reaches this much further
DESK_STEP = 3.0          # rad/s: the most the desk's push on an arm changes (no pops: a hand moves, never jumps)


def desk_hands(p, held):
    """At the desk a gesture plays over it, never down through its top: a hand that would go into it is moved the least
    way out - lifted over the top (the elbow bends) or kept back behind its edge (the arm swings back). That push changes
    at most DESK_STEP, so a hand never jumps (it may touch the desk for a frame or two). An arm raised to the side (a pat,
    a shrug out) is out of the desk's way. held: {side: last frame's (arm, elbow) push}, kept by the caller."""
    most = DESK_STEP / FPS
    for side in "LR":
        a, e = -p["arm" + side], p["elbow" + side]
        c = max(0.0, math.cos(p.get("raise" + side, 0.0)))      # raised sideways: the hand comes up and in
        k, k2 = ARM_LEN * c, (ARM_LEN + HAND_LEN) * c

        def reach(a_):
            return k * math.sin(a_) + k2 * math.sin(a_ + e)
        need = (0.0, 0.0)                         # (at rest the arms lie on the desk by design: no push, it eases off)
        if not p.get("desk_rest") and reach(a) > DESK_REACH and k * math.cos(a) + k2 * math.cos(a + e) > DESK_DROP:
            lift = math.acos(max(-1.0, min(1.0, (DESK_DROP - k * math.cos(a)) / k2))) - a - e      # the elbow bent this much more
            lo, hi = -e, a                                    # ... or the arm this much further back (at -e: no reach)
            for _ in range(16):
                lo, hi = ((lo + hi) / 2, hi) if reach((lo + hi) / 2) <= DESK_REACH else (lo, (lo + hi) / 2)
            need = (a - lo, 0.0) if a - lo < lift else (0.0, lift)
        push = held[side] = tuple(w + max(-most, min(most, n - w)) for n, w in zip(need, held.get(side, (0.0, 0.0))))
        p["arm" + side] += push[0]                # (p's arm is the other way round)
        p["elbow" + side] += push[1]


def a_touch(p, t, T, seg):
    """The one touching: the near arm reaches over to the other one (a head pat, a poke on the cheek, an arm round
    the shoulders or the waist, or round the neck on their lap), chest and head turned to them."""
    do = seg["a"].get("_do") or seg["anim"]
    side = seg["a"].get("_side") or 1
    near = _near_side(seg)
    w = smooth(min(1.0, t / 0.45))
    _arm_to(p, near, TOUCH_ARMS.get(do, TOUCH_ARMS["cuddle"]), w)
    p["twist"] += side * TOUCH_TWIST * w
    p["turn"] += side * 0.45 * w
    if do == "pat":                            # the hand pats: down, up, down...
        p["elbow" + near] += 0.28 * max(0.0, math.sin(t * 9.0)) * w
        p["nod"] += 0.1 * w
    elif do == "poke":                         # boop, boop
        p["arm" + near] -= 0.1 * max(0.0, math.sin(t * 7.0)) ** 2 * w
        p["tilt"] += side * 0.12 * w
    elif do in ("cuddle", "arm_around"):       # leaning in, head on their shoulder
        p["sway"] += side * 0.16 * w
        p["tilt"] += side * 0.3 * w
    elif do == "lap_sit":
        p["tilt"] += side * 0.25 * w
        _arm_to(p, "R" if near == "L" else "L", (-0.45, 0.35, 0.0, 1.2), w)   # the other hand on their chest
    p["calm"] = True


def a_touched(p, t, T, seg):
    """The one being touched: leans into it - the head tips towards the other one, eyes on them (a pat nods the
    head down a little; someone on the lap gets an arm round them)."""
    do = seg["a"].get("_do") or ""
    side = seg["a"].get("_side") or 1
    w = smooth(min(1.0, max(0.0, t - 0.25) / 0.45))
    p["turn"] += side * 0.35 * w
    if do == "pat":
        p["nod"] += 0.2 * w
        p["tilt"] += side * 0.15 * w
    elif do == "poke":
        p["tilt"] -= side * 0.1 * w
    elif do in ("cuddle", "arm_around"):
        p["sway"] += side * 0.1 * w
        p["tilt"] += side * 0.28 * w
    elif do == "lap_sit":
        _arm_to(p, _near_side(seg), TOUCH_ARMS["held"], w)
        p["twist"] += side * 0.2 * w
    p["calm"] = True


def a_kiss(p, t, T, seg):
    """A kiss with the one beside her: turned to each other (chest and head), leaning in, heads tilted opposite ways,
    eyes closed, arms round each other. Alone (no one beside her): a kiss blown to the camera."""
    side = seg["a"].get("_side")
    if side is None:
        a_blow_kiss(p, t, T, seg)
        return
    u = smooth(min(1.0, t / 0.6))
    if seg["a"].get("_seat") is not None:     # side by side on the sofa: turn to each other (standing: the hug's
        p["twist"] += side * KISS_TWIST * u   # spot already turned them)
        p["turn"] += side * KISS_TURN * u
    p["lean"] += KISS_LEAN * u
    p["sway"] += side * KISS_SWAY * u
    p["tilt"] += side * KISS_TILT * u          # mirrored: the two heads tip the same way on screen (noses pass)
    _arm_to(p, _near_side(seg), TOUCH_ARMS["kiss"], u)
    far = "R" if _near_side(seg) == "L" else "L"
    _arm_to(p, far, SEAT_ARMS if seg["a"].get("_seat") is not None else TOUCH_ARMS["cuddle"], u)
    p["nod"] += 0.04 * math.sin(t * 2.2) * u   # a little movement, not a statue
    p["calm"] = True


def a_look_around(p, t, T, seg):
    """Look left, pause, look right, pause - the head leads, the body follows."""
    e = env(t, T, seg, 0.3)
    u = t * 1.6
    look = math.copysign(abs(math.sin(u)) ** 0.5, math.sin(u))     # dwell at each side
    p["turn"] += 0.6 * look * e
    p["twist"] += 0.12 * look * e
    p["nod"] -= 0.08 * e
    p["earL"] = -0.3 * max(0.0, look) * e
    p["earR"] = -0.3 * max(0.0, -look) * e


def a_fall(p, t, T, seg):
    """Skydiving: tipped forward, arms and legs spread and fluttering in the wind, hair/ears blown up."""
    e = env(t, T, seg, 0.3)
    flut = math.sin(t * 9)
    p["lean"] += 0.55 * e
    p["nod"] -= 0.45 * e                 # head up, looking at the camera
    # arms up over her shoulders, flapping - spread level (raise 1.5) they read as a T-pose from the front, a
    # whole video of it in a falling sky set (production, 2026-11-27)
    flap = math.sin(t * 5.5)
    p["raiseL"] = lerp(0.16, 2.25 + 0.15 * flap + 0.05 * flut, e)
    p["raiseR"] = lerp(0.16, 2.25 - 0.15 * flap - 0.05 * flut, e)
    p["rotL"] = p["rotR"] = 0.5 * e
    p["elbowL"] = p["elbowR"] = lerp(0.12, 0.55 + 0.15 * flap, e)
    p["armL"] = p["armR"] = -0.15 * e
    p["legL"], p["legR"] = 0.35 * e + 0.05 * flut, 0.45 * e - 0.05 * flut
    p["kneeL"] = p["kneeR"] = 0.7 * e
    p["no_ik"] = True
    p["earL"] = p["earR"] = -0.6 * e
    p["tail_lift"] = 1.0 * e
    p["loc"] = p["loc"] + Vector((0.04 * math.sin(t * 2.3), 0, 0.06 * math.sin(t * 3.1)))


def a_float(p, t, T, seg):
    """Weightless: slow tumble, limbs drifting, gentle bob."""
    e = env(t, T, seg, 0.4)
    p["loc"] = p["loc"] + Vector((0, 0, 0.12 * math.sin(t * 1.4)))
    p["lean"] += 0.12 * math.sin(t * 0.9) * e
    p["sway"] += 0.1 * math.sin(t * 0.7 + 1) * e
    # arms drift a little away from her sides - raised to ~0.9 they were level with her shoulders: a T-pose in every
    # shot of a sky set (production, 2026-11-27)
    p["raiseL"] = lerp(0.16, 0.42 + 0.1 * math.sin(t * 1.1), e)
    p["raiseR"] = lerp(0.16, 0.38 + 0.1 * math.sin(t * 1.3 + 2), e)
    p["rotL"] = p["rotR"] = 0.35 * e
    p["elbowL"] = p["elbowR"] = 0.45 * e
    p["legL"] = (0.25 * math.sin(t * 0.8)) * e
    p["legR"] = (-0.25 * math.sin(t * 0.8 + 0.5)) * e
    p["kneeL"] = p["kneeR"] = 0.4 * e
    p["no_ik"] = True
    p["calm"] = True


def a_float_up(p, t, T, seg):
    """Lifted off the ground (balloons!): the height rises (see airborne()), she looks up, then down, delighted."""
    e = env(t, T, seg, 0.3)
    u = clamp(t / max(T, 1e-3))
    p["nod"] += (-0.3 * math.sin(math.pi * min(1.0, u * 1.6)) + 0.15 * smooth(u)) * e
    p["raiseL"] = lerp(0.16, 0.7, e)
    p["rotL"] = 0.6 * e
    p["elbowL"] = 0.5 * e
    p["calm"] = True


def a_land(p, t, T, seg):
    """Coming back down; a little knee bend when the feet touch."""
    e = env(t, T, seg, 0.2)
    u = clamp(t / max(T, 1e-3))
    if u > 0.75:
        p["bob"] -= 0.12 * math.sin(math.pi * (u - 0.75) / 0.25) * e
    p["raiseL"] = p["raiseR"] = lerp(0.16, 0.6 * (1 - u), e)


def airborne(p, t, T, seg):
    """Height above the ground (float_up / land) + what the body does up there: legs dangle and swing,
    one hand holds on (the balloons' strings follow her right hand)."""
    a0, a1 = seg.get("alt0", 0.0), seg.get("alt1", 0.0)
    u = clamp(t / max(T, 1e-3))
    h = lerp(a0, a1, smooth(u)) if seg["anim"] in ("float_up", "land") else a0
    if h < 0.05:
        return
    h += 0.08 * math.sin(t * 1.3 + seg["f0"] * 0.1)          # bob on the breeze
    p["loc"] = p["loc"] + Vector((0.05 * math.sin(t * 0.7), 0, h))
    w = min(1.0, h / 0.4)
    p["no_ik"] = True
    p["legL"] += (0.15 + 0.12 * math.sin(t * 1.7)) * w
    p["legR"] += (0.05 - 0.12 * math.sin(t * 1.7 + 0.6)) * w
    p["kneeL"] += 0.45 * w
    p["kneeR"] += 0.25 * w
    p["bob"] = max(p["bob"], 0.0)
    p["sway"] += 0.05 * math.sin(t * 0.9) * w
    # holding on with the right hand - only to something that carries her (balloons...). Floating with empty hands
    # kept that hand up for the rest of the video (every float_up the writer never landed).
    if seg.get("shot") in LIFTED and seg["anim"] not in ("wave", "point", "think", "celebrate"):
        p["raiseR"] = lerp(p["raiseR"], 2.55, w)
        p["armR"] = lerp(p["armR"], -0.15, w)
        p["rotR"] = lerp(p.get("rotR", 0.0), 0.2, w)
        p["elbowR"] = lerp(p["elbowR"], 0.15, w)


def a_scared(p, t, T, seg):
    e = env(t, T, seg, 0.15)
    p["shift"] += 0.012 * math.sin(t * 55) * e                       # trembling
    p["earL"] = p["earR"] = 1.0 * e
    p["tail_lift"] = -0.6 * e
    # both fists tucked under her chin, side by side: before her face they hid her eyes and glasses
    p["raiseL"] = p["raiseR"] = lerp(0.16, 0.35, e)
    p["armL"] = p["armR"] = -0.75 * e
    p["rotL"] = p["rotR"] = -0.25 * e
    p["elbowL"] = p["elbowR"] = 2.0 * bend(e)
    p["bob"] -= 0.1 * e
    p["lean"] += 0.12 * e


def a_blow_kiss(p, t, T, seg):
    """Hand up to the lips, then flung out towards the camera - one kiss (now and then two), then she settles."""
    n = 1 if vary(seg)[3] < 0.7 else 2
    wait = min(0.2, T / 6)          # the hand needs time to get to her lips before it's flung (Smoother.ease_arms)
    s_k = settle(t, wait + n / 1.25, 0.5)
    e = env(t, T, seg, 0.2) * s_k
    rest(p, t, T, seg, s_k)
    k = min(max(0.0, t - wait) * 1.25, n - 1e-3) % 1.0
    out = smooth(min(1.0, max(0.0, (k - 0.35) * 3.0)))     # the flick: hand leaves the lips
    # lips: arm forward and twisted in so the hand is at her mouth (raising it out to the side read as a wave);
    # the flick throws it forward and a little out, towards the camera (it used to read as pointing sideways)
    p["armR"] = lerp(0.0, lerp(-2.3, -1.15, out), e)          # lips: (-2.3, 0, -0.5, 2.3), clipcheck clean
    p["elbowR"] = lerp(0.12, lerp(2.3, 0.35, out), bend(e))
    p["raiseR"] = lerp(0.16, lerp(0.0, 0.5, out), e)
    p["rotR"] = lerp(0.0, lerp(-0.5, 0.2, out), e)
    p["tilt"] += 0.15 * e
    p["sway"] += 0.04 * math.sin(t * 2.5) * e


def a_clap(p, t, T, seg):
    """Both hands in front of her, four to six claps at three a second, then she settles."""
    k = settle(t, 0.2 + (4 + int(vary(seg)[3] * 3)) / 3.0, 0.45)
    e = env(t, T, seg, 0.15) * k
    rest(p, t, T, seg, k)
    c = 0.5 + 0.5 * math.cos(t * math.tau * 3.0)            # 1 when the hands meet
    p["raiseL"] = p["raiseR"] = lerp(0.16, 0.9, e)
    p["elbowL"] = p["elbowR"] = lerp(0.12, 1.9 - 0.25 * c, bend(e))
    p["armL"] = 0.35 * c * e
    p["armR"] = -0.35 * c * e
    p["lean"] += 0.05 * c * e
    p["earL"] = p["earR"] = 0.15 * c * e


def a_bow(p, t, T, seg):
    """A slow, polite bow: lean forward from the waist and back up, arms relaxed at her sides."""
    k = settle(t, 2.6, 0.3)
    e = env(t, T, seg, 0.25) * k
    rest(p, t, T, seg, k)
    b = 0.5 - 0.5 * math.cos(min(t, 2.6) * math.tau / 2.6)  # 0 upright, 1 bowed - once
    p["lean"] += 0.55 * b * e
    p["nod"] += 0.2 * b * e
    p["raiseL"] = p["raiseR"] = lerp(0.16, 0.2, e)      # hands just clear of her thighs as she leans (clipcheck)
    p["armL"] = p["armR"] = lerp(-0.06, -0.15, e)
    p["elbowL"] = p["elbowR"] = lerp(0.12, 0.2, e)


def a_sneeze(p, t, T, seg):
    """Sneezes once: head goes back, the breath builds, then the head snaps forward; then she settles."""
    k = settle(t, 1.75, 0.5)
    e = env(t, T, seg, 0.1) * k
    rest(p, t, T, seg, k)
    ph = min(t, 1.6) / 1.6
    wind = smooth(min(1.0, ph / 0.6))
    burst = max(0.0, 1.0 - abs(ph - 0.66) / 0.07)
    # into the elbow: the forearm comes up across her face, her head turned a little away so the snap doesn't drive
    # her face through her own arm (clipcheck: the fist rests at her collar, ~3 cm contact; straight on it was 6 cm in)
    arm = smooth(min(1.0, ph / 0.35)) * e
    p["nod"] += (-0.15 * wind + 0.3 * burst) * e
    p["turn"] += 0.35 * arm
    p["sway"] += 0.12 * burst * e
    p["shift"] += 0.05 * burst * e
    p["armR"] = -1.9 * arm
    p["elbowR"] = lerp(0.12, 2.2, arm)        # the arm leads (a bent elbow first swept the hand up through her face)
    p["raiseR"] = lerp(0.16, 0.2, arm)
    p["rotR"] = -1.0 * arm


def a_facepalm(p, t, T, seg):
    """Hand to the forehead, head drops a little, a small sigh of a sway."""
    e = env(t, T, seg, 0.2)
    # the palm on her forehead, elbow out, head bowed into it. The forearm across her face (arm -2.3, rot -1.6) went
    # 6 cm into her face; clean versions of it held the hand above her head. clipcheck: ~3 cm contact on 2 frames.
    p["armR"] = lerp(-0.06, -0.3, e)
    p["elbowR"] = lerp(0.12, 2.4, e * e)      # the arm lifts first, then the hand folds in (elbow first = through her face)
    p["raiseR"] = lerp(0.16, 1.0, e)
    p["rotR"] = 0.6 * e
    p["armL"] = -0.2 * e                # the other arm hangs, a little slumped
    p["elbowL"] = 0.45 * e
    p["raiseL"] = lerp(0.16, 0.08, e)
    p["nod"] += (0.3 + 0.04 * math.sin(t * 2.0)) * e
    p["tilt"] += 0.08 * e
    p["sway"] -= 0.03 * e


def a_shiver(p, t, T, seg):
    """Cold: a fast tremble through the body, arms hugged in close."""
    e = env(t, T, seg, 0.2)
    j = math.sin(t * 36)
    p["shift"] += 0.02 * j * e
    p["sway"] += 0.015 * j * e
    p["nod"] += 0.02 * j * e
    p["raiseL"] = p["raiseR"] = lerp(0.16, 0.3, e)
    p["elbowL"] = p["elbowR"] = lerp(0.12, 1.5, bend(e))
    p["armL"] = 0.4 * e
    p["armR"] = -0.4 * e


# --------------------------------------------------------------------------- lifelike gestures (2026-12-09)
# Each is a few timed key poses (keyed: smooth between them, the springs add the follow-through), on top of her
# standing life (rest), and most play once and settle. Arm poses come from animlib.ARM where one fits.
import animlib  # noqa: E402  (the pose vocabulary)


def keyed(t, keys):
    """Channel values at t from [(time, {channel: value})], eased between keys; held before / after."""
    if t <= keys[0][0]:
        return dict(keys[0][1])
    for (t0, a), (t1, b) in zip(keys, keys[1:]):
        if t < t1:
            u = smooth((t - t0) / max(1e-6, t1 - t0))
            return {k: lerp(a.get(k, 0.0), b.get(k, 0.0), animlib.joint_u(k, a.get(k, 0.0), b.get(k, 0.0), u))
                    for k in set(a) | set(b)}
    return dict(keys[-1][1])


def arm(side, pose):
    """animlib.ARM pose (or a tuple) as this arm's channels."""
    v = animlib.ARM[pose] if isinstance(pose, str) else pose
    return {n + side: x for n, x in zip(animlib.ARM_KEYS, v)}


def put(p, vals, e):
    """Arms go to the keyed pose (weight e); everything else is added (breathing, idle and talking stay)."""
    for k, x in vals.items():
        if k[-1] in "LR" and k[:-1] in animlib.ARM_KEYS:
            p[k] = lerp(p[k], x, bend(e) if k.startswith("elbow") else e)
        else:
            p[k] = p.get(k, 0.0) + x * e


REST = {**arm("R", "rest"), **arm("L", "rest")}


def a_shrug(p, t, T, seg):
    """Who knows? Palms up and out, shoulders up quick, a head tilt, then everything drops back."""
    v = vary(seg)
    k = settle(t, 1.25 + 0.3 * v[3], 0.45)
    e = env(t, T, seg, 0.12) * k
    rest(p, t, T, seg, k)
    tilt = 0.17 if v[4] < 0.5 else -0.17
    up = {**arm("R", (-0.25, 0.3, 1.1, 1.35)), **arm("L", (-0.25, 0.3, 1.1, 1.35)), "bob": 0.025, "lean": -0.05, "tilt": tilt,
          "nod": -0.06, "earL": -0.25, "earR": -0.25}
    put(p, keyed(t, [(0.0, REST), (0.28, up), (0.85, {**up, "bob": 0.012, "tilt": tilt * 1.2}),
                     (1.25, {**up, "bob": 0.0, "lean": 0.0})]), e)


def a_giggle(p, t, T, seg):
    """A hand up in front of her mouth, the other across her tummy, shoulders bouncing, head tipped away."""
    v = vary(seg)
    k = settle(t, 1.4 + 0.6 * v[3], 0.5)
    e = env(t, T, seg, 0.15) * k
    rest(p, t, T, seg, k)
    pose = {**arm("R", (-1.5, 0.25, -0.9, 2.0)), **arm("L", "across_body"), "lean": 0.04, "nod": 0.04,
            "tilt": 0.1, "earL": -0.2, "earR": -0.2}         # clipcheck: clean (a deeper nod put her face in her hand)
    put(p, keyed(t, [(0.0, REST), (0.22, pose)]), e)
    b = abs(math.sin(t * 11)) * max(0.0, 1.0 - t / 2.4)          # the giggles, dying down
    p["bob"] += 0.012 * b * e
    p["nod"] += 0.03 * b * e
    p["sway"] += 0.03 * math.sin(t * 5.5) * e


def a_hands_on_hips(p, t, T, seg):
    """Proud: both hands on her hips, chest out, chin up, weight on one leg. Held for the shot."""
    v = vary(seg)
    e = env(t, T, seg, 0.3)
    rest(p, t, T, seg, 1.0)
    side = 1 if v[4] < 0.5 else -1
    pose = {**arm("R", "hand_on_hip"), **arm("L", "hand_on_hip"), "lean": -0.08, "nod": -0.1,
            "shift": 0.02 * side, "tilt": 0.05 * side, "tail_lift": 0.6}
    put(p, keyed(t, [(0.0, REST), (0.35, {**pose, "lean": -0.12}), (0.7, pose)]), e)
    p["kneeL" if side > 0 else "kneeR"] += 0.12 * e        # the other knee relaxes


# arms folded: the right forearm lies level over the left one, a little higher and further out, so it doesn't read as an "X"
FOLDED = {**arm("R", (-0.68, 0.47, -0.95, 1.32)), **arm("L", (-0.43, 0.45, -1.14, 1.49))}


def a_impatient(p, t, T, seg):
    """Arms crossed, weight on one leg, the other foot tapping, head tilted and turned a little away."""
    v = vary(seg)
    e = env(t, T, seg, 0.25)
    rest(p, t, T, seg, 1.0)
    put(p, keyed(t, [(0.0, REST), (0.4, {**FOLDED, "shift": 0.02, "tilt": 0.1, "turn": -0.15 if v[4] < 0.5 else 0.15,
                                         "nod": -0.04, "lean": -0.03})]), e)
    tap = max(0.0, math.sin(max(0.0, t - 0.5) * math.tau * 2.2)) ** 2      # front of the foot up and down
    p["legR"] -= 0.1 * tap * e
    p["kneeR"] += 0.22 * tap * e
    p["kneeL"] += 0.04 * e
    p["earL"] = p["earR"] = 0.3 * e


def a_scratch_head(p, t, T, seg):
    """Confused: a hand up behind her head, scratching, the head tipped towards it, a little frown of a turn."""
    v = vary(seg)
    k = settle(t, 1.5 + 0.7 * v[3], 0.5)
    e = env(t, T, seg, 0.2) * k
    rest(p, t, T, seg, k)
    pose = {**arm("R", (-0.4, 2.0, 1.88, 2.2)), "tilt": -0.16, "turn": 0.1, "nod": 0.05, "earR": 0.35}
    put(p, keyed(t, [(0.0, REST), (0.35, pose)]), e)
    s = smooth(min(1.0, max(0.0, (t - 0.35) / 0.15)))
    p["elbowR"] += 0.07 * math.sin(t * 15) * s * e              # clipcheck: clean in elbow 2.13-2.27, rot 1.88-1.96
    p["rotR"] += 0.04 * (1 + math.sin(t * 15 + 1.2)) * s * e


def a_phew(p, t, T, seg):
    """Phew: the back of her hand wipes across her brow and flicks away, then a big sigh - shoulders drop."""
    k = settle(t, 1.7, 0.45)
    e = env(t, T, seg, 0.12) * k
    rest(p, t, T, seg, k)
    brow = {**arm("R", "hand_to_forehead"), "nod": 0.08}
    flick = {**arm("R", (-0.35, 1.35, 0.9, 0.8)), "nod": 0.02}
    sigh = {**arm("R", "slump"), **arm("L", "slump"), "lean": 0.1, "bob": -0.03, "nod": 0.16, "earL": 0.4, "earR": 0.4}
    put(p, keyed(t, [(0.0, REST), (0.3, brow), (0.55, {**brow, "turn": -0.08}), (0.75, flick), (1.05, sigh),
                     (1.7, {**sigh, "lean": 0.04, "bob": -0.01, "nod": 0.08})]), e)


def a_fist_pump(p, t, T, seg):
    """Yes! A fist comes up, then is yanked down to her side with a little crouch - once, sometimes twice."""
    v = vary(seg)
    two = v[3] > 0.6
    k = settle(t, 1.4 if two else 1.0, 0.45)
    e = env(t, T, seg, 0.1) * k
    rest(p, t, T, seg, k)
    up = {**arm("R", "fist_up"), "lean": -0.04}
    down = {**arm("R", (-0.35, 0.25, 0.4, 2.0)), "lean": 0.12, "bob": -0.05, "nod": 0.1, "earL": -0.3, "earR": -0.3,
            "tail_lift": 0.8}
    keys = [(0.0, REST), (0.25, up), (0.4, down)]
    if two:
        keys += [(0.6, {**up, "lean": 0.0}), (0.75, down)]
    keys.append((keys[-1][0] + 0.45, {**down, "lean": 0.05, "bob": 0.0}))
    put(p, keyed(t, keys), e)


def a_beckon(p, t, T, seg):
    """Come here: a hand held out palm up, the fingers curled in two or three times, leaning in a little."""
    v = vary(seg)
    n = 2 + int(v[3] * 2)
    k = settle(t, 0.35 + n * 0.5, 0.45)
    e = env(t, T, seg, 0.15) * k
    rest(p, t, T, seg, k)
    put(p, keyed(t, [(0.0, REST), (0.3, {**arm("R", (-0.9, 0.35, 0.2, 0.5)), "lean": 0.06, "tilt": 0.12})]), e)
    c = 0.5 - 0.5 * math.cos(max(0.0, t - 0.35) * math.tau / 0.5)        # each curl
    p["elbowR"] += 0.7 * c * e
    p["armR"] += 0.1 * c * e


def a_shy(p, t, T, seg):
    """Shy: hands behind her back, head down and tilted, knees in, swaying her shoulders side to side."""
    e = env(t, T, seg, 0.35)
    rest(p, t, T, seg, 1.0)
    put(p, keyed(t, [(0.0, REST), (0.45, {**arm("R", "behind_back"), **arm("L", "behind_back"), "nod": 0.2,
                                          "tilt": 0.12, "lean": 0.04, "knees_in": 0.15, "kneeL": 0.12,
                                          "earL": 0.35, "earR": 0.35})]), e)
    p["twist"] += 0.1 * math.sin(t * 2.4) * e
    p["sway"] += 0.025 * math.sin(t * 2.4 + 0.6) * e


def a_rub_hands(p, t, T, seg):
    """Scheming: hands together in front of her chest, rubbing, leaning in with her head down."""
    v = vary(seg)
    e = env(t, T, seg, 0.2)
    rest(p, t, T, seg, 1.0)
    rub = (-0.95, 0.35, -0.25, 1.0)                   # hands_small a little wider: the fingers touch, not cross (clipcheck)
    put(p, keyed(t, [(0.0, REST), (0.3, {**arm("R", rub), **arm("L", rub), "lean": 0.08,
                                         "nod": 0.12, "bob": -0.01, "turn": 0.08 if v[4] < 0.5 else -0.08})]), e)
    r = math.sin(t * 9) * settle(t, 1.6 + 0.6 * v[3], 0.4) * smooth(min(1.0, t / 0.35))
    p["armR"] += 0.07 * r * e             # the palms slide forward and back against each other
    p["armL"] -= 0.07 * r * e
    p["elbowR"] += 0.05 * r * e
    p["elbowL"] -= 0.05 * r * e


def a_fan_self(p, t, T, seg):
    """Hot / flustered: a hand up beside her face fanning fast, head tipped back a little, then it drops."""
    v = vary(seg)
    k = settle(t, 1.8 + 0.6 * v[3], 0.45)
    e = env(t, T, seg, 0.15) * k
    rest(p, t, T, seg, k)
    put(p, keyed(t, [(0.0, REST), (0.3, {**arm("R", (-1.0, 0.2, 0.4, 1.5)), "nod": -0.08, "tilt": -0.08,
                                         "lean": -0.03})]), e)
    f = math.sin(t * 22) * smooth(min(1.0, max(0.0, (t - 0.3) / 0.15)))      # the flaps
    p["rotR"] += 0.3 * f * e
    p["elbowR"] += 0.12 * f * e


def a_hand_on_heart(p, t, T, seg):
    """Touched / sincere: a hand over her heart, head tilted, a slow breath in. Held for the shot."""
    e = env(t, T, seg, 0.3)
    rest(p, t, T, seg, 1.0)
    put(p, keyed(t, [(0.0, REST), (0.45, {**arm("R", (-0.49, 0.65, -0.6, 1.9)), "nod": 0.08, "tilt": 0.1,
                                          "earL": 0.25, "earR": 0.25})]), e)
    b = smooth(min(1.0, max(0.0, (t - 0.4) / 0.9))) * (1 - smooth(min(1.0, max(0.0, (t - 1.5) / 1.0))))
    p["bob"] += 0.012 * b * e          # the breath: up, then it lets go
    p["lean"] -= 0.04 * b * e


def a_giddy(p, t, T, seg):
    """Can't contain it: fists under her chin, little bounces on the spot, shoulders wiggling, then she calms."""
    v = vary(seg)
    k = settle(t, 1.6 + 0.6 * v[3], 0.5)
    e = env(t, T, seg, 0.12) * k
    rest(p, t, T, seg, k)
    put(p, keyed(t, [(0.0, REST), (0.25, {**arm("R", (-0.8, 0.3, -0.2, 1.9)), **arm("L", (-0.8, 0.3, -0.2, 1.9)),
                                          "nod": 0.04, "earL": -0.3, "earR": -0.3, "tail_lift": 0.7})]), e)
    h = abs(math.sin(max(0.0, t - 0.25) * math.pi * 3.2))           # the bounces (heels up and down)
    p["bob"] += 0.022 * h * e
    p["kneeL"] += 0.1 * (1 - h) * e
    p["kneeR"] += 0.1 * (1 - h) * e
    p["twist"] += 0.08 * math.sin(t * 10) * e
    p["tilt"] += 0.06 * math.sin(t * 5) * e


def a_curtsy(p, t, T, seg):
    """A curtsy: her hands hold her skirt out, one foot slips behind, knees dip, head bows - then she rises."""
    k = settle(t, 1.6, 0.45)
    e = env(t, T, seg, 0.12) * k
    rest(p, t, T, seg, k)
    skirt = {**arm("R", (-0.1, 0.55, 0.0, 0.2)), **arm("L", (-0.1, 0.55, 0.0, 0.2))}
    dip = {**skirt, "bob": -0.08, "nod": 0.22, "legR": 0.3, "kneeR": 0.35, "lean": 0.05}
    put(p, keyed(t, [(0.0, REST), (0.3, {**skirt, "legR": 0.15}), (0.7, dip), (1.0, dip),
                     (1.4, {**skirt, "nod": 0.05})]), e)


def a_cup_ear(p, t, T, seg):
    """What? I can't hear you: a hand cupped behind her ear, head turned to bring it forward, leaning in."""
    v = vary(seg)
    d = 1.9 + 0.6 * v[3]
    k = settle(t, d + 0.25, 0.5)
    e = env(t, T, seg, 0.2) * k
    rest(p, t, T, seg, k)
    # out to the side first, then the hand folds up to the ear - and the same way back down (straight there or back
    # swept the hand through her chest)
    side = arm("R", (0.0, 0.9, 1.2, 0.9))
    ear = {**arm("R", (0.2, 0.8, 1.85, 2.6)), "tilt": -0.1, "turn": 0.2, "lean": 0.05, "earR": -0.2}
    put(p, keyed(t, [(0.0, REST), (0.2, side), (0.45, ear),
                     (1.0, {**ear, "tilt": -0.12, "turn": 0.24, "lean": 0.09}), (d, ear), (d + 0.25, side)]), e)


def a_hold_up(p, t, T, seg):
    """Whoa, hold on: both palms come up in front of her, patting the air twice, leaning back a little."""
    v = vary(seg)
    k = settle(t, 1.3 + 0.4 * v[3], 0.45)
    e = env(t, T, seg, 0.1) * k
    rest(p, t, T, seg, k)
    up = {**arm("R", (-1.1, 0.45, 0.5, 1.6)), **arm("L", (-1.1, 0.45, 0.5, 1.6)), "lean": -0.06, "nod": -0.03}
    put(p, keyed(t, [(0.0, REST), (0.25, up)]), e)
    pat = max(0.0, math.sin(max(0.0, t - 0.3) * math.tau * 2.2)) * max(0.0, 1 - (t - 0.3) / 0.95)   # two pats
    p["armR"] -= 0.12 * pat * e
    p["armL"] -= 0.12 * pat * e
    p["turn"] += 0.05 * math.sin(max(0.0, t - 0.3) * 12) * max(0.0, 1 - (t - 0.3) / 0.8) * e


def a_heart_hands(p, t, T, seg):
    """A big heart: both arms curved up over her head, hands meeting, swaying side to side."""
    v = vary(seg)
    k = settle(t, 1.8 + 0.6 * v[3], 0.5)
    e = env(t, T, seg, 0.15) * k
    rest(p, t, T, seg, k)
    put(p, keyed(t, [(0.0, REST), (0.45, {**arm("R", (-0.5, 2.3, 1.5, 1.2)), **arm("L", (-0.5, 2.3, 1.5, 1.2)),
                                          "nod": -0.04})]), e)
    s = math.sin(max(0.0, t - 0.45) * 4.0)
    p["sway"] += 0.025 * s * e
    p["tilt"] += 0.12 * s * e


def a_ta_da(p, t, T, seg):
    """Ta-da! A hand sweeps up and out to the side, palm up, the other on her hip; up on her toes for a moment."""
    k = settle(t, 1.3, 0.45)
    e = env(t, T, seg, 0.1) * k
    rest(p, t, T, seg, k)
    out = {**arm("R", (-0.3, 1.1, 0.6, 0.3)), **arm("L", "hand_on_hip"), "tilt": 0.1, "lean": -0.04}
    put(p, keyed(t, [(0.0, REST), (0.18, {**arm("R", (-0.9, 0.4, 0.3, 1.2)), "bob": 0.01}),
                     (0.4, {**out, "bob": 0.025}), (0.8, out)]), e)


def a_beg(p, t, T, seg):
    """Please, please: hands pressed together under her chin, leaning in, bouncing a little on each please."""
    v = vary(seg)
    k = settle(t, 1.8 + 0.6 * v[3], 0.5)
    e = env(t, T, seg, 0.15) * k
    rest(p, t, T, seg, k)
    put(p, keyed(t, [(0.0, REST), (0.3, {**arm("R", (-0.95, 0.15, -0.5, 1.8)), **arm("L", (-0.95, 0.15, -0.5, 1.8)),
                                         "lean": 0.14, "tilt": 0.12, "knees_in": 0.2, "bob": -0.04, "nod": -0.05,
                                         "earL": 0.4, "earR": 0.4})]), e)      # a pleading crouch, looking up
    b = abs(math.sin(max(0.0, t - 0.3) * math.pi * 2.4))
    p["bob"] -= 0.012 * b * e
    p["nod"] += 0.04 * b * e


def a_check_watch(p, t, T, seg):
    """Look at the time: her left wrist comes up, her head drops to look at it, then up again."""
    v = vary(seg)
    k = settle(t, 1.6 + 0.4 * v[3], 0.45)
    e = env(t, T, seg, 0.12) * k
    rest(p, t, T, seg, k)
    wrist = arm("L", (-0.8, 0.3, -1.0, 1.4))
    put(p, keyed(t, [(0.0, REST), (0.3, wrist), (0.5, {**wrist, "nod": 0.25, "turn": 0.25}),
                     (1.1, {**wrist, "nod": 0.25, "turn": 0.25}), (1.35, {**wrist, "nod": -0.03, "tilt": 0.1})]), e)


def a_wave_big(p, t, T, seg):
    """Over here! Both arms up high, swinging side to side together, up on her toes - three or four swings."""
    v = vary(seg)
    n = 3 + int(v[3] * 2)
    k = settle(t, 0.35 + n * 0.45, 0.5)
    e = env(t, T, seg, 0.15) * k
    rest(p, t, T, seg, k)
    up = (-0.3, 1.7, 1.3, 0.8)
    put(p, keyed(t, [(0.0, REST), (0.35, {**arm("R", up), **arm("L", up), "lean": -0.05, "bob": 0.015})]), e)
    w = math.sin(max(0.0, t - 0.35) * math.pi / 0.45) * smooth(min(1.0, t / 0.35))
    p["raiseR"] += 0.14 * w * e           # the pair swings like one wiper: one arm up as the other comes in
    p["raiseL"] -= 0.14 * w * e
    p["sway"] += 0.02 * w * e


def a_overwhelmed(p, t, T, seg):
    """Too much: both hands up on her head, head bowed, shaking slowly - then the hands come down."""
    v = vary(seg)
    d = 1.8 + 0.6 * v[3]
    k = settle(t, d + 0.5, 0.5)
    e = env(t, T, seg, 0.2) * k
    rest(p, t, T, seg, k)
    on = {**arm("R", (-2.5, 0.0, -0.6, 2.4)), **arm("L", (-2.5, 0.0, -0.6, 2.4))}   # the one clean hands-on-head pose
    bowed = {**on, "nod": 0.35, "earL": 0.5, "earR": 0.5}
    # the hands arrive first, then the head bows into them; back the same way: head up, then the hands out and down
    # (at once, her head went through her forearms)
    put(p, keyed(t, [(0.0, REST), (0.4, on), (0.7, bowed), (d, bowed), (d + 0.25, on),
                     (d + 0.5, {**arm("R", (-1.0, 0.9, 0.5, 1.0)), **arm("L", (-1.0, 0.9, 0.5, 1.0))})]), e)
    p["turn"] += 0.12 * math.sin(max(0.0, t - 0.7) * 5.0) * smooth(min(1.0, max(0.0, (t - 0.6) / 0.3))) *         (1 - smooth(min(1.0, max(0.0, (t - d + 0.2) / 0.2)))) * e


def a_look_far(p, t, T, seg):
    """Looking into the distance: a hand shading her eyes, up on her toes, her chest turning slowly to scan."""
    v = vary(seg)
    d = 2.0 + 0.6 * v[3]
    k = settle(t, d + 0.25, 0.5)
    e = env(t, T, seg, 0.2) * k
    rest(p, t, T, seg, k)
    # clipcheck (16 variants): only this hand, turning towards her left, keeps off her face - turning the other way
    # (or the head alone) put it in her brow
    shade = {**arm("R", (-0.5, 1.3, 0.6, 2.4)), **arm("L", (-0.1, 0.26, 0.0, 0.2)), "lean": 0.03, "bob": 0.012,
             "nod": -0.06}
    side = arm("R", (0.0, 1.0, 1.0, 0.9))         # up and down by the side (straight up / down swept it through her face)
    put(p, keyed(t, [(0.0, REST), (0.2, side), (0.5, shade), (1.4, {**shade, "twist": 0.22, "turn": 0.06}),
                     (2.0, {**shade, "twist": 0.1, "turn": 0.03}), (d, {**shade, "twist": 0.1, "turn": 0.03}),
                     (d + 0.25, side)]), e)


def a_sigh(p, t, T, seg):
    """A big sigh: a breath in with the head back, then everything lets go - shoulders, head, ears."""
    k = settle(t, 2.0, 0.5)
    e = env(t, T, seg, 0.15) * k
    rest(p, t, T, seg, k)
    inn = {**arm("R", (-0.1, 0.24, 0.0, 0.15)), **arm("L", (-0.1, 0.24, 0.0, 0.15)),     # hands clear of the thighs
           "bob": 0.015, "lean": -0.05, "nod": -0.12, "earL": -0.1, "earR": -0.1}
    out = {**arm("R", "slump"), **arm("L", "slump"), "bob": -0.025, "lean": 0.08, "nod": 0.18, "earL": 0.5,
           "earR": 0.5}
    put(p, keyed(t, [(0.0, REST), (0.6, inn), (1.1, out), (2.0, {**out, "nod": 0.1, "lean": 0.04})]), e)


def a_groove(p, t, T, seg):
    """Vibing to music: elbows bent at her sides, head bobbing to the beat, weight rocking side to side. Held."""
    v = vary(seg)
    e = env(t, T, seg, 0.25)
    rest(p, t, T, seg, 1.0)
    g = (-0.3, 0.2, 0.0, 1.0)
    put(p, keyed(t, [(0.0, REST), (0.3, {**arm("R", g), **arm("L", g), "tail_lift": 0.5})]), e)
    b = t * math.tau * (1.75 + 0.2 * v[3])                  # ~105-115 bpm
    p["nod"] += 0.07 * max(0.0, math.sin(b)) * e            # the head drops on the beat
    p["shift"] += 0.025 * math.sin(b / 2) * e               # weight from foot to foot every other beat
    p["sway"] -= 0.02 * math.sin(b / 2) * e
    p["kneeL"] += 0.12 * max(0.0, math.sin(b / 2)) * e
    p["kneeR"] += 0.12 * max(0.0, -math.sin(b / 2)) * e
    p["armR"] += 0.12 * math.sin(b / 2) * e
    p["armL"] -= 0.12 * math.sin(b / 2) * e


def a_neck_rub(p, t, T, seg):
    """Awkward: a hand rubbing the back of her neck, head down and tilted, a sheepish little laugh."""
    v = vary(seg)
    k = settle(t, 1.6 + 0.6 * v[3], 0.5)
    e = env(t, T, seg, 0.2) * k
    rest(p, t, T, seg, k)
    put(p, keyed(t, [(0.0, REST), (0.4, {**arm("R", (-0.2, 1.5, 1.6, 2.3)), "nod": 0.12, "tilt": 0.1,
                                         "turn": -0.08, "earL": 0.35, "earR": 0.35})]), e)
    s = smooth(min(1.0, max(0.0, (t - 0.4) / 0.15)))
    p["rotR"] += 0.06 * math.sin(t * 11) * s * e
    p["bob"] += 0.006 * abs(math.sin(t * 9)) * s * e


def a_jazz_hands(p, t, T, seg):
    """Jazz hands: both palms up beside her shoulders, shaking fast, leaning in with a big smile."""
    v = vary(seg)
    k = settle(t, 1.4 + 0.5 * v[3], 0.45)
    e = env(t, T, seg, 0.1) * k
    rest(p, t, T, seg, k)
    j = (-0.5, 1.0, 1.1, 1.7)
    put(p, keyed(t, [(0.0, REST), (0.25, {**arm("R", j), **arm("L", j), "lean": 0.06, "bob": -0.02,
                                          "kneeL": 0.1, "kneeR": 0.1})]), e)
    s = smooth(min(1.0, max(0.0, (t - 0.25) / 0.1)))
    p["rotR"] += 0.14 * math.sin(t * 26) * s * e
    p["rotL"] += 0.14 * math.sin(t * 26 + 1.3) * s * e


def a_bored(p, t, T, seg):
    """Bored: arms hanging, slouched, her head lolling slowly from side to side, swaying. Held."""
    e = env(t, T, seg, 0.35)
    rest(p, t, T, seg, 1.0)
    put(p, keyed(t, [(0.0, REST), (0.5, {**arm("R", "slump"), **arm("L", "slump"), "lean": 0.06, "bob": -0.01,
                                         "nod": 0.08, "earL": 0.45, "earR": 0.45})]), e)
    p["tilt"] += 0.16 * math.sin(t * 1.1) * e
    p["sway"] += 0.025 * math.sin(t * 1.1 + 0.8) * e
    p["turn"] += 0.06 * math.sin(t * 0.7) * e


def a_air_guitar(p, t, T, seg):
    """Air guitar: one hand out on the neck, the other strumming fast at her belly, head banging, knees bouncing."""
    v = vary(seg)
    k = settle(t, 1.8 + 0.6 * v[3], 0.5)
    e = env(t, T, seg, 0.15) * k
    rest(p, t, T, seg, k)
    put(p, keyed(t, [(0.0, REST), (0.3, {**arm("L", (-0.6, 0.7, 0.4, 0.8)), **arm("R", (-0.4, 0.2, -0.6, 1.2)),
                                         "lean": 0.06, "twist": -0.12, "tail_lift": 0.8})]), e)
    s = smooth(min(1.0, max(0.0, (t - 0.3) / 0.15)))
    p["elbowR"] += 0.22 * math.sin(t * 24) * s * e          # strumming
    p["nod"] += 0.12 * max(0.0, math.sin(t * 9)) * s * e     # head banging
    p["bob"] -= 0.015 * abs(math.sin(t * 4.5)) * s * e


def a_swoon(p, t, T, seg):
    """A dramatic swoon: the back of her hand to her forehead, head back, knees giving way - then she recovers."""
    k = settle(t, 1.9, 0.5)
    e = env(t, T, seg, 0.12) * k
    rest(p, t, T, seg, k)
    faint = {**arm("R", "hand_to_forehead"), **arm("L", (-0.2, 0.5, 0.0, 0.4)), "lean": -0.12, "nod": -0.18,
             "tilt": 0.14, "bob": -0.05, "earL": 0.4, "earR": 0.4}
    put(p, keyed(t, [(0.0, REST), (0.45, {**faint, "bob": 0.0}), (0.9, faint), (1.5, faint)]), e)


def a_salute(p, t, T, seg):
    """A salute: the hand snaps up to her brow, chin up, held a moment, then snaps down."""
    v = vary(seg)
    k = settle(t, 1.3 + 0.4 * v[3], 0.35)
    e = env(t, T, seg, 0.08) * k
    rest(p, t, T, seg, k)
    up = {**arm("R", (-0.3, 1.15, 0.6, 2.4)), "nod": -0.04, "lean": -0.03, "bob": 0.01}
    side = arm("R", (0.0, 1.0, 1.0, 0.9))           # up and down by the side (straight swept the hand past her face)
    put(p, keyed(t, [(0.0, REST), (0.12, side), (0.28, up)]), e)


def a_yawn(p, t, T, seg):
    """A big yawn: a hand comes up over her mouth, head tips back, then the hand comes away."""
    k = settle(t, 2.3, 0.5)
    e = env(t, T, seg, 0.2) * k
    rest(p, t, T, seg, k)
    via = arm("R", (-1.5, 0.25, -0.9, 2.0))         # in and out by the giggle pose (straight up swept her face)
    mouth = {**arm("R", "hand_at_mouth"), "nod": -0.1, "lean": -0.04}
    put(p, keyed(t, [(0.0, REST), (0.3, via), (0.55, mouth), (1.3, {**mouth, "nod": -0.05}), (1.55, via),
                     (1.9, arm("R", (-0.6, 0.25, -0.3, 0.6)))]), e)


def a_peek(p, t, T, seg):
    """Peeking round something: she leans well over to one side, head tilted, then back upright."""
    v = vary(seg)
    k = settle(t, 1.6 + 0.6 * v[3], 0.5)
    e = env(t, T, seg, 0.2) * k
    rest(p, t, T, seg, k)
    s = 1 if v[4] < 0.5 else -1
    lean = {**arm("R", (-0.4, 0.25, 0.0, 0.9)), **arm("L", (-0.4, 0.25, 0.0, 0.9)), "sway": 0.09 * s,
            "shift": 0.03 * s, "tilt": 0.22 * s, "lean": 0.05, "earL": -0.2, "earR": -0.2}
    put(p, keyed(t, [(0.0, REST), (0.4, lean), (1.0, {**lean, "tilt": 0.16 * s})]), e)


def a_duck_down(p, t, T, seg):
    """Duck! She drops into a crouch, hands over her head, then comes back up."""
    v = vary(seg)
    d = 1.5 + 0.5 * v[3]
    k = settle(t, d + 1.1, 0.45)
    e = env(t, T, seg, 0.08) * k
    rest(p, t, T, seg, k)
    on = {**arm("R", (-2.5, 0.0, -0.6, 2.4)), **arm("L", (-2.5, 0.0, -0.6, 2.4))}     # clipcheck: clean crouched
    low = {**on, "nod": 0.35, "bob": -0.2, "lean": 0.1}
    wide = {**arm("R", (-1.8, 1.0, 0.4, 1.2)), **arm("L", (-1.8, 1.0, 0.4, 1.2))}
    down = {**arm("R", (-0.6, 0.25, -0.3, 0.6)), **arm("L", (-0.6, 0.25, -0.3, 0.6))}
    # hands up first, then the crouch; out of it the hands go up and wide while her head is still bowed, then down
    # (every other way out swept a forearm through her head)
    out = {**arm("R", (-1.0, 0.9, 0.5, 1.0)), **arm("L", (-1.0, 0.9, 0.5, 1.0))}
    put(p, keyed(t, [(0.0, REST), (0.3, on), (0.45, low), (d, low), (d + 0.3, {**on, "nod": 0.35}), (d + 0.55, on),
                     (d + 0.85, out), (d + 1.1, down)]), e)


def a_dodge(p, t, T, seg):
    """Dodges: a quick lean away to one side, hands up, head turned away - then she straightens up."""
    v = vary(seg)
    k = settle(t, 1.1 + 0.3 * v[3], 0.45)
    e = env(t, T, seg, 0.06) * k
    rest(p, t, T, seg, k)
    hands = {**arm("R", (-0.5, 0.85, 1.1, 1.6)), **arm("L", (-0.5, 0.85, 1.1, 1.6))}
    away = {**hands, "sway": -0.07, "shift": -0.03, "lean": -0.08, "tilt": -0.15, "turn": -0.25, "bob": -0.03}
    put(p, keyed(t, [(0.0, REST), (0.18, away), (0.75, away)]), e)


def a_kick(p, t, T, seg):
    """A kick: the right leg swings forward and back, arms out for balance, leaning back a little."""
    k = settle(t, 1.0, 0.45)
    e = env(t, T, seg, 0.08) * k
    rest(p, t, T, seg, k)
    bal = {**arm("R", (-0.2, 0.5, 0.0, 0.4)), **arm("L", (-0.2, 0.5, 0.0, 0.4)), "lean": -0.06}
    put(p, keyed(t, [(0.0, REST), (0.2, {**bal, "legR": 0.25, "kneeR": 0.7}), (0.38, {**bal, "legR": -0.9, "kneeR": 0.05}),
                     (0.6, {**bal, "legR": 0.0, "kneeR": 0.15}), (0.85, {"lean": 0.0})]), e)
    p["raw_legs"] = True


def a_shoo(p, t, T, seg):
    """Shoo, go away: the back of her hand flicks out twice, head turned away, a little lean back. (A knock read as a
    raised hand from the front - the rap goes toward the camera.)"""
    v = vary(seg)
    k = settle(t, 1.3 + 0.3 * v[3], 0.45)
    e = env(t, T, seg, 0.1) * k
    rest(p, t, T, seg, k)
    cock = {**arm("R", (-0.9, 0.3, -0.3, 1.2)), "turn": -0.25, "tilt": -0.08, "lean": -0.04}
    flick = {**arm("R", (-0.7, 0.85, 0.0, 0.35)), "turn": -0.3, "tilt": -0.1, "lean": -0.05}
    put(p, keyed(t, [(0.0, REST), (0.25, cock), (0.4, flick), (0.6, cock), (0.75, flick), (1.1, flick)]), e)


def a_push(p, t, T, seg):
    """Pushing something heavy: both arms straight out, leaning hard into it, one foot back, straining."""
    e = env(t, T, seg, 0.25)
    rest(p, t, T, seg, 1.0)
    put(p, keyed(t, [(0.0, REST), (0.4, {**arm("R", (-1.45, 0.2, 0.0, 0.35)), **arm("L", (-1.45, 0.2, 0.0, 0.35)),
                                         "lean": 0.22, "nod": -0.06, "legR": 0.3, "kneeL": 0.25, "bob": -0.03,
                                         "earL": 0.4, "earR": 0.4})]), e)
    p["lean"] += 0.03 * math.sin(t * 3.0) * e          # heaving


def a_reach_up(p, t, T, seg):
    """Reaching for something high: an arm stretched up and out, up on her toes, straining, then down."""
    v = vary(seg)
    k = settle(t, 1.7 + 0.5 * v[3], 0.5)
    e = env(t, T, seg, 0.2) * k
    rest(p, t, T, seg, k)
    up = {**arm("R", (-0.5, 2.2, 1.3, 0.3)), "bob": 0.03, "tilt": -0.1, "nod": -0.15, "sway": -0.02}
    put(p, keyed(t, [(0.0, REST), (0.4, up)]), e)
    p["raiseR"] += 0.06 * math.sin(max(0.0, t - 0.4) * 9) * e       # the straining fingertips
    p["bob"] += 0.008 * math.sin(max(0.0, t - 0.4) * 9) * e


def a_tantrum(p, t, T, seg):
    """A tantrum: fists stiff down and out, shoulders up, stomping one foot then the other, head shaking."""
    v = vary(seg)
    k = settle(t, 1.6 + 0.5 * v[3], 0.45)
    e = env(t, T, seg, 0.1) * k
    rest(p, t, T, seg, k)
    put(p, keyed(t, [(0.0, REST), (0.2, {**arm("R", (0.05, 0.5, 0.0, 0.25)), **arm("L", (0.05, 0.5, 0.0, 0.25)),
                                         "lean": 0.1, "nod": 0.14})]), e)
    u = max(0.0, t - 0.2)
    st = math.sin(u * math.tau * 2.2)
    for leg, s in (("L", max(0.0, st)), ("R", max(0.0, -st))):
        p["leg" + leg] -= 0.55 * s * e
        p["knee" + leg] += 0.95 * s * e
    p["bob"] -= 0.02 * abs(st) * e
    p["raiseR"] += 0.12 * abs(st) * e                  # the fists pump down with each stomp
    p["raiseL"] += 0.12 * abs(st) * e
    p["turn"] += 0.22 * math.sin(u * math.tau * 2.2) * e
    p["raw_legs"] = True


def a_nom(p, t, T, seg):
    """Nom nom: a hand brings food to her mouth, three quick bites, a happy chew."""
    v = vary(seg)
    n = 3
    k = settle(t, 0.3 + 0.36 * n + 0.2, 0.45)
    e = env(t, T, seg, 0.15) * k
    rest(p, t, T, seg, k)
    via = {**arm("R", (-1.3, 0.3, -0.7, 1.8)), "nod": -0.04}      # the giggle pose: in and out without her face
    bite = {**arm("R", "hand_at_mouth"), "nod": -0.08, "tilt": 0.06 * (1 if v[4] < 0.5 else -1)}
    keys = [(0.0, REST), (0.3, via)]
    for i in range(n):
        keys += [(0.3 + 0.36 * i + 0.14, bite), (0.3 + 0.36 * i + 0.32, via)]
    put(p, keyed(t, keys), e)
    p["bob"] += 0.006 * math.sin(t * 14) * e                        # chewing bounce


def a_stir(p, t, T, seg):
    """Stirring a pot: a hand low in front going round and round, head down to watch it."""
    e = env(t, T, seg, 0.25)
    rest(p, t, T, seg, 1.0)
    put(p, keyed(t, [(0.0, REST), (0.4, {**arm("R", (-0.5, 0.3, -0.3, 0.9)), "nod": 0.18, "lean": 0.05})]), e)
    a = max(0.0, t - 0.4) * math.tau * 1.1
    p["raiseR"] += 0.12 * math.cos(a) * e
    p["armR"] += 0.1 * math.sin(a) * e
    p["sway"] += 0.008 * math.cos(a) * e


def a_march(p, t, T, seg):
    """Marching on the spot: knees high, arms swinging stiffly, chin up."""
    v = vary(seg)
    k = settle(t, 2.0 + 0.6 * v[3], 0.5)
    e = env(t, T, seg, 0.15) * k
    rest(p, t, T, seg, k)
    st = math.sin(max(0.0, t - 0.1) * math.tau * 1.6)
    put(p, keyed(t, [(0.0, REST), (0.2, {"nod": -0.06, "lean": -0.02})]), e)
    for leg, s in (("L", max(0.0, st)), ("R", max(0.0, -st))):
        p["leg" + leg] -= 0.8 * s * e
        p["knee" + leg] += 1.3 * s * e
    p["armR"] -= 0.5 * st * e                                        # the opposite arm forward (< 0) to the knee
    p["armL"] += 0.5 * st * e
    p["raiseR"] += 0.12 * e
    p["raiseL"] += 0.12 * e
    p["bob"] += 0.012 * abs(st) * e
    p["raw_legs"] = True


def a_knee_slap(p, t, T, seg):
    """Laughing so hard she bends over and slaps her knee, the other hand on her tummy."""
    v = vary(seg)
    k = settle(t, 1.6 + 0.5 * v[3], 0.5)
    e = env(t, T, seg, 0.15) * k
    rest(p, t, T, seg, k)
    bent = {**arm("R", (-0.3, 0.35, 0.0, 0.4)), **arm("L", (-0.75, 0.1, -0.4, 1.4)), "lean": 0.45, "nod": 0.1,
            "bob": -0.05, "kneeL": 0.25, "kneeR": 0.25, "tilt": 0.12}
    put(p, keyed(t, [(0.0, REST), (0.3, bent)]), e)
    s = max(0.0, math.sin(max(0.0, t - 0.35) * math.tau * 2.6)) ** 2  # the slaps
    p["raiseR"] += 0.4 * (1 - s) * e                                 # up, then slapped down
    p["elbowR"] += 0.5 * (1 - s) * e
    p["lean"] += 0.03 * math.sin(t * 11) * e                         # shaking with laughter


def a_boxing(p, t, T, seg):
    """Boxing: fists up in a guard, bobbing, throwing quick jabs left and right."""
    v = vary(seg)
    k = settle(t, 1.8 + 0.6 * v[3], 0.5)
    e = env(t, T, seg, 0.12) * k
    rest(p, t, T, seg, k)
    G = (-1.4, 0.2, 0.3, 2.4)                                         # clipcheck: clean guard, fists under her chin
    J = (-1.55, 0.15, 0.0, 0.6)
    guard = {**arm("R", G), **arm("L", G), "nod": 0.08, "lean": 0.05, "legR": 0.15}
    keys = [(0.0, REST), (0.3, guard)]
    for i in range(3):
        s, o = ("R", "L") if i % 2 == 0 else ("L", "R")
        t0 = 0.55 + 0.42 * i
        keys += [(t0, guard), (t0 + 0.1, {**guard, **arm(s, J), "turn": 0.18 * (1 if s == "R" else -1)}), (t0 + 0.25, guard)]
    put(p, keyed(t, keys), e)
    p["bob"] += 0.012 * math.sin(t * 9) * e
    p["sway"] += 0.012 * math.sin(t * 4.5) * e


def a_swim(p, t, T, seg):
    """Swimming in the air: breaststroke - hands together forward, a wide sweep out to the sides, tucked back in."""
    v = vary(seg)
    n = 2
    k = settle(t, 0.2 + 1.0 * n, 0.5)
    e = env(t, T, seg, 0.15) * k
    rest(p, t, T, seg, k)
    fwd = {**arm("R", (-1.7, 0.6, 0.3, 0.5)), **arm("L", (-1.7, 0.6, 0.3, 0.5)), "lean": 0.08, "nod": -0.05}
    wide = {**arm("R", (-1.0, 1.3, 0.5, 0.6)), **arm("L", (-1.0, 1.3, 0.5, 0.6)), "lean": 0.06, "nod": -0.1, "bob": 0.01}
    tuck = {**arm("R", (-0.8, 0.5, 0.5, 1.6)), **arm("L", (-0.8, 0.5, 0.5, 1.6)), "lean": 0.08, "nod": 0.0}
    keys = [(0.0, REST)]
    for i in range(n):
        t0 = 0.2 + 1.0 * i
        keys += [(t0 + 0.25, fwd), (t0 + 0.6, wide), (t0 + 0.9, tuck)]
    put(p, keyed(t, keys), e)


def a_flap(p, t, T, seg):
    """Flapping her elbows like a chicken, head bobbing forward."""
    v = vary(seg)
    k = settle(t, 1.6 + 0.5 * v[3], 0.45)
    e = env(t, T, seg, 0.12) * k
    rest(p, t, T, seg, k)
    put(p, keyed(t, [(0.0, REST), (0.25, {**arm("R", (0.0, 0.9, 0.0, 1.8)), **arm("L", (0.0, 0.9, 0.0, 1.8))})]), e)
    f = math.sin(max(0.0, t - 0.25) * math.tau * 3.2)
    p["raiseR"] += 0.35 * f * e
    p["raiseL"] += 0.35 * f * e
    p["nod"] += 0.08 * math.sin(max(0.0, t - 0.25) * math.tau * 1.6) * e
    p["bob"] += 0.008 * abs(f) * e


def a_zombie(p, t, T, seg):
    """A zombie: arms stiff out in front, head lolling to one side, lurching from foot to foot."""
    v = vary(seg)
    e = env(t, T, seg, 0.3)
    rest(p, t, T, seg, 1.0)
    s = 1 if v[4] < 0.5 else -1
    # arms at chest height, body turned: straight at the lens they shortened to two hands beside her face
    put(p, keyed(t, [(0.0, REST), (0.5, {**arm("R", (-1.2, 0.3, 0.0, 0.15)), **arm("L", (-1.2, 0.3, 0.0, 0.15)),
                                         "tilt": 0.2 * s, "nod": 0.12, "turn": 0.15 * s, "twist": 0.35 * s})]), e)
    u = max(0.0, t - 0.5)
    w = math.sin(u * math.tau * 0.7)
    p["sway"] += 0.03 * w * e
    p["shift"] += 0.03 * w * e
    p["turn"] += 0.12 * w * e
    p["tilt"] += 0.06 * w * e
    p["kneeL"] += 0.12 * max(0.0, w) * e
    p["kneeR"] += 0.12 * max(0.0, -w) * e


def a_airplane(p, t, T, seg):
    """Playing airplane: arms out like wings, leaning into a bank one way then the other, one foot back."""
    v = vary(seg)
    k = settle(t, 2.0 + 0.6 * v[3], 0.5)
    e = env(t, T, seg, 0.15) * k
    rest(p, t, T, seg, k)
    put(p, keyed(t, [(0.0, REST), (0.35, {**arm("R", (-0.25, 1.4, 0.0, 0.15)), **arm("L", (-0.25, 1.4, 0.0, 0.15)),
                                          "lean": 0.12, "legR": 0.35, "kneeR": 0.3, "nod": -0.05})]), e)
    b = math.sin(max(0.0, t - 0.35) * math.tau * 0.6) * (1 if v[4] < 0.5 else -1)
    p["roll"] = p.get("roll", 0.0) + 0.12 * b * e                    # the whole body banks like wings
    p["tilt"] += 0.12 * b * e
    p["raiseR"] += 0.1 * b * e
    p["raiseL"] -= 0.1 * b * e


def a_shake_fist(p, t, T, seg):
    """Shaking a fist at the sky: a fist up, shaking, chin up, the other hand on her hip."""
    v = vary(seg)
    k = settle(t, 1.5 + 0.5 * v[3], 0.45)
    e = env(t, T, seg, 0.12) * k
    rest(p, t, T, seg, k)
    side = arm("R", (0.0, 1.0, 1.0, 0.9))                            # up by the side, not past her face
    up = {**arm("R", (-0.55, 0.9, 0.6, 1.5)), **arm("L", "hand_on_hip"), "nod": -0.15, "lean": 0.03}
    put(p, keyed(t, [(0.0, REST), (0.15, side), (0.35, up)]), e)
    sh = math.sin(max(0.0, t - 0.4) * math.tau * 5.5)
    p["elbowR"] += 0.18 * sh * e
    p["raiseR"] += 0.05 * sh * e


def a_disco(p, t, T, seg):
    """Disco: a finger-point arm up to the sky on a diagonal, then down across her body, hips shifting - twice."""
    v = vary(seg)
    k = settle(t, 2.2 + 0.4 * v[3], 0.5)
    e = env(t, T, seg, 0.12) * k
    rest(p, t, T, seg, k)
    hip = arm("L", "hand_on_hip")
    up = {**arm("R", (-0.5, 2.2, 1.3, 0.3)), **hip, "shift": 0.03, "tilt": -0.1, "nod": -0.08}
    down = {**arm("R", (-0.6, -0.15, -0.3, 0.2)), **hip, "shift": -0.03, "tilt": 0.08, "nod": 0.06}
    keys = [(0.0, REST), (0.3, {**arm("R", (0.0, 1.0, 1.0, 0.9)), **hip})]     # up by the side
    for i in range(2):
        t0 = 0.55 + 0.9 * i
        keys += [(t0, up), (t0 + 0.4, up), (t0 + 0.6, down), (t0 + 0.85, down)]
    put(p, keyed(t, keys), e)


def a_robot(p, t, T, seg):
    """The robot: stiff right angles, one forearm up and one forward, snapping to new angles with jerky head turns."""
    v = vary(seg)
    k = settle(t, 2.2 + 0.5 * v[3], 0.5)
    e = env(t, T, seg, 0.1) * k
    rest(p, t, T, seg, k)
    UP, FWD = (0.0, 1.2, 1.4, 1.57), (-0.5, 0.35, 0.0, 1.57)
    a = {**arm("R", UP), **arm("L", FWD), "turn": 0.25, "tilt": 0.0}
    b = {**arm("R", FWD), **arm("L", UP), "turn": -0.25}
    c = {**arm("R", UP), **arm("L", UP), "turn": 0.0, "nod": 0.12}
    poses = [a, b, c, a]
    keys = [(0.0, REST)]
    for i, q in enumerate(poses):                     # a snap (0.1 s) and a hold: the jerk is what reads as a robot
        t0 = 0.3 + 0.5 * i
        keys += [(t0, keys[-1][1]), (t0 + 0.1, q)]
    put(p, keyed(t, keys), e)


def a_yoga_tree(p, t, T, seg):
    """Yoga tree pose: hands pressed together at her chest, one foot up against the other knee, a little wobble."""
    v = vary(seg)
    e = env(t, T, seg, 0.35)
    rest(p, t, T, seg, 1.0)
    put(p, keyed(t, [(0.0, REST), (0.6, {**arm("R", "praying_hands"), **arm("L", "praying_hands"), "nod": 0.05,
                                         "legR": -0.75, "kneeR": 2.0, "knees_in": -0.7})]), e)
    w = math.sin(t * 2.3 + v[2] * 6)
    p["sway"] += 0.012 * w * e                       # the wobble of balancing on one foot
    p["tilt"] += 0.04 * w * e
    p["raw_legs"] = True


def a_doze(p, t, T, seg):
    """Nodding off: her head droops slowly, eyes shut, then jerks up awake - twice."""
    v = vary(seg)
    k = settle(t, 2.6, 0.4)
    e = env(t, T, seg, 0.2) * k
    rest(p, t, T, seg, k)
    keys = [(0.0, REST)]
    for t0 in (0.1, 1.3):
        keys += [(t0, {"nod": 0.0}), (t0 + 0.9, {"nod": 0.45, "lean": 0.05, "tilt": 0.12, "earL": 0.4, "earR": 0.4}),
                 (t0 + 1.0, {"nod": -0.08, "lean": -0.02, "earL": -0.3, "earR": -0.3})]       # the jerk awake
    put(p, keyed(t, keys), e)


def a_air_drums(p, t, T, seg):
    """Air drums: both hands hammering down in front, alternating, head banging along."""
    v = vary(seg)
    k = settle(t, 2.0 + 0.5 * v[3], 0.45)
    e = env(t, T, seg, 0.12) * k
    rest(p, t, T, seg, k)
    put(p, keyed(t, [(0.0, REST), (0.25, {**arm("R", (-0.6, 0.35, 0.0, 1.3)), **arm("L", (-0.6, 0.35, 0.0, 1.3)),
                                          "nod": 0.08, "kneeL": 0.1, "kneeR": 0.1})]), e)
    u = max(0.0, t - 0.25)
    hit = math.sin(u * math.tau * 3.0)
    p["elbowR"] += 0.4 * max(0.0, hit) * e           # the stick comes up, then down on the beat
    p["elbowL"] += 0.4 * max(0.0, -hit) * e
    p["nod"] += 0.1 * abs(math.sin(u * math.tau * 1.5)) * e


def a_dj(p, t, T, seg):
    """DJ: one hand holding a headphone to her ear, the other scratching a record low in front, nodding to the beat."""
    v = vary(seg)
    k = settle(t, 2.2 + 0.5 * v[3], 0.5)
    e = env(t, T, seg, 0.15) * k
    rest(p, t, T, seg, k)
    side = arm("L", (0.0, 0.9, 1.2, 0.9))           # up by the side to the ear (cup ear's way)
    on = {**arm("L", (0.2, 0.8, 1.85, 2.6)), **arm("R", (-0.8, 0.3, -0.2, 1.3)), "tilt": 0.1, "nod": 0.1}
    put(p, keyed(t, [(0.0, REST), (0.3, side), (0.65, on)]), e)
    u = max(0.0, t - 0.65)
    p["raiseR"] += 0.18 * math.sin(u * math.tau * 2.4) * e
    p["nod"] += 0.07 * abs(math.sin(u * math.tau * 1.2)) * e


def a_golf(p, t, T, seg):
    """A golf swing: bent over the ball, hands together low, a slow backswing up to one side, then through."""
    k = settle(t, 2.3, 0.5)
    e = env(t, T, seg, 0.15) * k
    rest(p, t, T, seg, k)
    addr = {**arm("R", (-0.7, 0.05, -0.35, 0.2)), **arm("L", (-0.7, 0.05, -0.35, 0.2)), "lean": 0.15, "nod": 0.2,
            "kneeL": 0.15, "kneeR": 0.15}
    # the club stays below her shoulders: a raised forearm swept across her face
    back = {**arm("R", (-1.1, 0.75, 0.0, 0.5)), **arm("L", (-1.0, 0.05, -0.5, 0.25)), "twist": -0.5, "lean": 0.12,
            "nod": 0.15, "kneeL": 0.15, "kneeR": 0.15}
    thru = {**arm("L", (-1.1, 0.75, 0.0, 0.5)), **arm("R", (-1.0, 0.05, -0.5, 0.25)), "twist": 0.55, "lean": 0.0,
            "nod": -0.05, "turn": 0.3, "shift": 0.03}
    put(p, keyed(t, [(0.0, REST), (0.4, addr), (0.9, addr), (1.5, back), (1.75, thru), (2.2, thru)]), e)


def a_hula(p, t, T, seg):
    """Hula: hips swaying side to side, both arms flowing out to one side and then the other."""
    v = vary(seg)
    k = settle(t, 2.4 + 0.5 * v[3], 0.5)
    e = env(t, T, seg, 0.2) * k
    rest(p, t, T, seg, k)
    u = max(0.0, t - 0.3)
    s = math.sin(u * math.tau * 0.6)
    right = {**arm("R", (-0.3, 1.0, 0.3, 0.6)), **arm("L", (-0.6, 0.6, -0.3, 1.3))}
    left = {**arm("L", (-0.3, 1.0, 0.3, 0.6)), **arm("R", (-0.6, 0.6, -0.3, 1.3))}
    w = 0.5 + 0.5 * s
    pose = {c: lerp(left.get(c, 0.0), right.get(c, 0.0), smooth(w)) for c in right}
    put(p, keyed(t, [(0.0, REST), (0.3, pose)]) if t < 0.3 else pose, e)
    hips = math.sin(u * math.tau * 1.8)
    p["shift"] += 0.04 * hips * e
    p["sway"] += 0.025 * hips * e
    p["kneeL"] += 0.12 * e
    p["kneeR"] += 0.12 * e


def a_rock_baby(p, t, T, seg):
    """Cradling a baby: arms folded low as if holding one, rocking it gently side to side, head tilted down to it."""
    e = env(t, T, seg, 0.35)
    rest(p, t, T, seg, 1.0)
    put(p, keyed(t, [(0.0, REST), (0.5, {**arm("R", (-0.8, 0.2, -1.1, 1.5)), **arm("L", (-0.75, 0.2, -1.1, 1.2)),
                                         "nod": 0.18, "tilt": 0.12})]), e)
    r = math.sin(max(0.0, t - 0.5) * math.tau * 0.7)
    p["twist"] += 0.18 * r * e
    p["sway"] += 0.01 * r * e


def a_sob(p, t, T, seg):
    """Sobbing: both hands over her eyes, head down, shoulders shaking - then she lowers her hands, sniffling."""
    v = vary(seg)
    d = 1.8 + 0.5 * v[3]
    k = settle(t, d + 0.4, 0.5)
    e = env(t, T, seg, 0.15) * k
    rest(p, t, T, seg, k)
    side = {**arm("R", (0.0, 0.9, 1.0, 0.9)), **arm("L", (0.0, 0.9, 1.0, 0.9))}
    on = {**arm("R", "hand_over_eyes"), **arm("L", "hand_over_eyes"), "nod": 0.05, "lean": 0.05, "earL": 0.8, "earR": 0.8}
    # in by the sides, then the head bows into the hands; out the same way (straight up swept the hands past her face)
    put(p, keyed(t, [(0.0, REST), (0.2, side), (0.45, {**on, "nod": 0.0}), (0.7, on), (d, on), (d + 0.2, {**on, "nod": 0.0}),
                     (d + 0.4, side)]), e)
    sob = max(0.0, math.sin(max(0.0, t - 0.7) * math.tau * 2.8)) * (1 - smooth(min(1.0, max(0.0, (t - d) / 0.2))))
    p["bob"] += 0.012 * sob * e
    p["lean"] += 0.02 * sob * e


def a_lasso(p, t, T, seg):
    """Yee-haw: a lasso twirling over her head, the other hand on her hip, bouncing a little."""
    v = vary(seg)
    d = 2.0 + 0.5 * v[3]
    k = settle(t, d + 0.35, 0.45)
    e = env(t, T, seg, 0.12) * k
    rest(p, t, T, seg, k)
    side = arm("R", (0.0, 1.0, 1.0, 0.9))                            # up and down by the side (past her ear otherwise)
    top = {**arm("R", (-0.5, 2.2, 1.3, 0.6)), **arm("L", "hand_on_hip"), "nod": -0.1}    # high and out (reach up's arm)
    put(p, keyed(t, [(0.0, REST), (0.2, {**side, **arm("L", "hand_on_hip")}), (0.45, top), (d, top),
                     (d + 0.3, side)]), e)
    a = max(0.0, t - 0.45) * math.tau * 1.8
    spin = 1 - smooth(min(1.0, max(0.0, (t - d + 0.2) / 0.2)))       # stops twirling before the arm comes down
    p["armR"] += 0.22 * math.sin(a) * e * spin                              # the hand circling above her head (forward / back
    p["raiseR"] += 0.1 * math.cos(a) * e * spin                      # and out / in: turning the forearm hit her ear)
    p["bob"] += 0.008 * abs(math.sin(a)) * e


def a_jump_rope(p, t, T, seg):
    """Skipping rope: hands out low at her sides circling, little hops in time."""
    v = vary(seg)
    k = settle(t, 2.0 + 0.6 * v[3], 0.45)
    e = env(t, T, seg, 0.12) * k
    rest(p, t, T, seg, k)
    put(p, keyed(t, [(0.0, REST), (0.25, {**arm("R", (-0.2, 0.55, 0.0, 0.9)), **arm("L", (-0.2, 0.55, 0.0, 0.9))})]), e)
    a = max(0.0, t - 0.25) * math.tau * 2.0
    for s in "RL":
        p["arm" + s] += 0.18 * math.sin(a) * e
        p["raise" + s] += 0.1 * math.cos(a) * e
    hop = max(0.0, math.sin(a))
    p["bob"] += 0.05 * hop * e
    p["kneeL"] += 0.25 * (1 - hop) * e
    p["kneeR"] += 0.25 * (1 - hop) * e
    p["raw_legs"] = True


def a_wipe(p, t, T, seg):
    """Wax on, wax off: a flat hand in front wiping big circles on a window."""
    v = vary(seg)
    k = settle(t, 2.0 + 0.5 * v[3], 0.45)
    e = env(t, T, seg, 0.12) * k
    rest(p, t, T, seg, k)
    put(p, keyed(t, [(0.0, REST), (0.3, {**arm("R", (-1.2, 0.5, 0.4, 1.2)), "nod": 0.03})]), e)
    a = max(0.0, t - 0.3) * math.tau * 0.9
    p["raiseR"] += 0.3 * math.cos(a) * e
    p["armR"] += 0.25 * math.sin(a) * e
    p["turn"] += 0.06 * math.cos(a) * e


def a_rawr(p, t, T, seg):
    """Rawr: both hands up like claws beside her shoulders, leaning in with a stomp, mouth wide - a monster."""
    v = vary(seg)
    k = settle(t, 1.5 + 0.4 * v[3], 0.45)
    e = env(t, T, seg, 0.1) * k
    rest(p, t, T, seg, k)
    claws = {**arm("R", (-0.3, 1.3, 1.6, 1.5)), **arm("L", (-0.3, 1.3, 1.6, 1.5))}
    put(p, keyed(t, [(0.0, REST), (0.25, claws), (0.4, {**claws, "lean": 0.14, "nod": -0.08, "legR": -0.35,
                                                        "kneeR": 0.5, "bob": -0.03, "earL": 0.6, "earR": 0.6}),
                     (0.55, {**claws, "lean": 0.12, "nod": -0.06, "bob": -0.04, "earL": 0.6, "earR": 0.6})]), e)
    p["raw_legs"] = True


def a_kayak(p, t, T, seg):
    """Paddling a kayak: a long paddle dipped on one side, then the other, her chest turning with each stroke."""
    v = vary(seg)
    k = settle(t, 2.4 + 0.5 * v[3], 0.5)
    e = env(t, T, seg, 0.2) * k
    rest(p, t, T, seg, k)
    # each hand stays on its own side of the paddle (swapping them crossed the hands through each other)
    a = {**arm("R", (-0.6, 0.8, 0.0, 0.5)), **arm("L", (-1.1, 0.5, 0.1, 0.5)), "twist": -0.35, "lean": 0.08}
    b = {**arm("L", (-0.6, 0.8, 0.0, 0.5)), **arm("R", (-1.1, 0.5, 0.1, 0.5)), "twist": 0.35, "lean": 0.08}
    keys = [(0.0, REST)]
    for i in range(3):
        keys += [(0.35 + 0.8 * i, a if i % 2 == 0 else b)]
    keys += [(0.35 + 0.8 * 3, a)]
    put(p, keyed(t, keys), e)


def a_climb(p, t, T, seg):
    """Climbing a ladder: one hand reaching up high, then the other, a knee coming up with each reach."""
    k = settle(t, 2.5, 0.4)
    e = env(t, T, seg, 0.15) * k
    rest(p, t, T, seg, k)
    UPP, LOW, WIDE, SIDE = (-2.6, 0.5, 0.3, 0.4), (-0.7, 0.45, 0.0, 1.0), (-1.0, 1.2, 0.8, 0.9), (0.0, 1.0, 1.0, 0.9)
    r = {**arm("R", UPP), **arm("L", LOW), "nod": -0.15, "legL": -0.6, "kneeL": 1.0}
    l = {**arm("L", UPP), **arm("R", LOW), "nod": -0.15, "legR": -0.6, "kneeR": 1.0}
    wide = {**arm("R", WIDE), **arm("L", WIDE), "nod": -0.1}
    # between reaches both arms swing out wide: passing each other in front, the falling forearm hit her head
    keys = [(0.0, REST), (0.2, arm("R", SIDE)), (0.45, r)]
    for i in range(3):
        t0 = 0.45 + 0.5 * i
        keys += [(t0 + 0.25, wide), (t0 + 0.5, l if i % 2 == 0 else r)]
    keys += [(2.2, wide), (2.45, {**arm("R", SIDE), **arm("L", SIDE)})]
    put(p, keyed(t, keys), e)
    p["raw_legs"] = True


def a_surf(p, t, T, seg):
    """Surfing: side-on in a low stance, arms out for balance, riding the wave up and down."""
    v = vary(seg)
    e = env(t, T, seg, 0.35)
    rest(p, t, T, seg, 1.0)
    s = 1 if v[4] < 0.5 else -1
    put(p, keyed(t, [(0.0, REST), (0.5, {**arm("R", (0.0, 1.2, 0.0, 0.3)), **arm("L", (-0.6, 1.0, 0.0, 0.3)),
                                         "turn": 0.5 * s, "kneeL": 0.4, "kneeR": 0.4, "bob": -0.05})]), e)
    w = math.sin(max(0.0, t - 0.5) * math.tau * 0.6)
    p["bob"] += 0.025 * w * e
    p["lean"] += 0.05 * w * e
    p["raiseR"] += 0.12 * w * e
    p["raiseL"] -= 0.12 * w * e
    p["raw_legs"] = True


def a_tug(p, t, T, seg):
    """Tug of war: both hands on a rope low in front, leaning way back, heaving hand over hand."""
    e = env(t, T, seg, 0.3)
    rest(p, t, T, seg, 1.0)
    put(p, keyed(t, [(0.0, REST), (0.4, {**arm("R", (-0.95, 0.28, -0.2, 0.3)), **arm("L", (-0.85, 0.28, -0.2, 0.3)),
                                         "lean": -0.2, "kneeL": 0.35, "kneeR": 0.35, "bob": -0.04, "nod": 0.05,
                                         "earL": 0.4, "earR": 0.4})]), e)
    h = math.sin(max(0.0, t - 0.4) * math.tau * 1.4)
    p["elbowR"] += 0.35 * max(0.0, h) * e                           # hand over hand
    p["elbowL"] += 0.35 * max(0.0, -h) * e
    p["lean"] -= 0.04 * abs(h) * e
    p["raw_legs"] = True


def a_brush_teeth(p, t, T, seg):
    """Brushing her teeth: a fist at her mouth scrubbing side to side, then away."""
    v = vary(seg)
    d = 1.6 + 0.4 * v[3]
    k = settle(t, d + 0.3, 0.45)
    e = env(t, T, seg, 0.15) * k
    rest(p, t, T, seg, k)
    via = {**arm("R", (-1.3, 0.3, -0.7, 1.8)), "nod": -0.04}       # in and out as nom does
    at = {**arm("R", "hand_at_mouth"), "nod": -0.12}
    put(p, keyed(t, [(0.0, REST), (0.3, via), (0.5, at), (d, at), (d + 0.3, via)]), e)
    on = smooth(min(1.0, max(0.0, (t - 0.5) / 0.1))) * (1 - smooth(min(1.0, max(0.0, (t - d) / 0.1))))
    p["raiseR"] += 0.035 * math.sin(t * math.tau * 4.5) * on * e       # side to side (turning the forearm hit her face)


def a_texting(p, t, T, seg):
    """Texting: both hands together at her chest holding a phone, head down, thumbs going - a quick look up."""
    v = vary(seg)
    e = env(t, T, seg, 0.3)
    rest(p, t, T, seg, 1.0)
    put(p, keyed(t, [(0.0, REST), (0.4, {**arm("R", (-0.7, 0.28, -0.35, 1.1)), **arm("L", (-0.7, 0.28, -0.35, 1.1)),
                                         "nod": 0.3})]), e)
    p["elbowR"] += 0.04 * math.sin(t * 17) * e                       # the thumbs
    p["elbowL"] += 0.04 * math.sin(t * 15 + 1) * e
    look = smooth(min(1.0, max(0.0, (t - 1.6 - v[3]) / 0.2))) * (1 - smooth(min(1.0, max(0.0, (t - 2.3 - v[3]) / 0.2))))
    p["nod"] -= 0.28 * look * e                                       # glances up at you


def a_surrender(p, t, T, seg):
    """I give up: both hands up beside her head, palms out, shoulders up, then a little shrug down."""
    v = vary(seg)
    k = settle(t, 1.8 + 0.5 * v[3], 0.5)
    e = env(t, T, seg, 0.12) * k
    rest(p, t, T, seg, k)
    side = {**arm("R", (0.0, 1.0, 1.0, 0.9)), **arm("L", (0.0, 1.0, 1.0, 0.9))}     # up by the side
    up = {**arm("R", "wave_up"), **arm("L", "wave_up"), "nod": 0.06, "lean": -0.05, "earL": -0.4, "earR": -0.4}
    put(p, keyed(t, [(0.0, REST), (0.18, side), (0.35, up)]), e)
    p["raiseR"] += 0.05 * math.sin(max(0.0, t - 0.35) * 7) * e
    p["raiseL"] += 0.05 * math.sin(max(0.0, t - 0.35) * 7) * e


def a_side_stretch(p, t, T, seg):
    """Side stretch: one arm up and over, leaning the other way, the other hand on her hip, then the other side."""
    v = vary(seg)
    d = 1.3 + 0.3 * v[3]
    k = settle(t, 2 * d + 0.4, 0.5)
    e = env(t, T, seg, 0.2) * k
    rest(p, t, T, seg, k)
    sd = {**arm("R", (0.0, 1.0, 1.0, 0.9)), **arm("L", (0.0, 1.0, 1.0, 0.9))}
    r = {**arm("R", (-0.3, 2.2, 1.3, 0.4)), **arm("L", "hand_on_hip"), "roll": -0.1, "tilt": -0.15, "nod": -0.05}
    l = {**arm("L", (-0.3, 2.2, 1.3, 0.4)), **arm("R", "hand_on_hip"), "roll": 0.1, "tilt": 0.15, "nod": -0.05}
    put(p, keyed(t, [(0.0, REST), (0.2, {**arm("R", (0.0, 1.0, 1.0, 0.9)), **arm("L", "hand_on_hip")}), (0.5, r),
                     (d, r), (d + 0.2, sd), (d + 0.5, l), (2 * d, l), (2 * d + 0.25, sd)]), e)


def a_squat(p, t, T, seg):
    """Squats: arms straight out in front, sitting down low and back up, two or three times."""
    v = vary(seg)
    n = 2 + (v[0] > 0.5)
    d = 0.3 + 1.0 * n
    k = settle(t, d + 0.3, 0.45)
    e = env(t, T, seg, 0.12) * k
    rest(p, t, T, seg, k)
    put(p, keyed(t, [(0.0, REST), (0.3, {**arm("R", (-1.4, 0.25, 0.0, 0.1)), **arm("L", (-1.4, 0.25, 0.0, 0.1)),
                                         "nod": -0.05})]), e)
    u = min(max(0.0, t - 0.3), n * 1.0)
    dn = (0.5 - 0.5 * math.cos(u * math.tau)) * (t < d + 0.05)
    p["bob"] -= 0.26 * dn * e
    p["lean"] += 0.18 * dn * e
    p["nod"] -= 0.12 * dn * e


def a_penguin(p, t, T, seg):
    """Penguin waddle: arms stiff at her sides with the hands flicked out, rocking from foot to foot."""
    e = env(t, T, seg, 0.25)
    rest(p, t, T, seg, 1.0)
    put(p, keyed(t, [(0.0, REST), (0.3, {**arm("R", (0.1, 0.32, 0.0, 0.0)), **arm("L", (0.1, 0.32, 0.0, 0.0)),
                                         "nod": -0.06, "earL": 0.3, "earR": 0.3})]), e)
    w = math.sin(max(0.0, t - 0.3) * math.tau * 1.5)
    p["roll"] = p.get("roll", 0.0) + 0.09 * w * e                    # rocking foot to foot
    p["tilt"] -= 0.08 * w * e
    p["kneeL"] += 0.25 * max(0.0, w) * e
    p["kneeR"] += 0.25 * max(0.0, -w) * e
    p["raiseR"] += 0.08 * abs(w) * e                                 # the flippers flap with each step
    p["raiseL"] += 0.08 * abs(w) * e
    p["raw_legs"] = True


def a_sweep(p, t, T, seg):
    """Sweeping: both hands low on an imaginary broom to one side, swinging it across, head down."""
    e = env(t, T, seg, 0.25)
    rest(p, t, T, seg, 1.0)
    put(p, keyed(t, [(0.0, REST), (0.4, {**arm("R", (-0.3, 0.45, -0.2, 0.3)), **arm("L", (-0.6, 0.2, -0.4, 0.6)),
                                         "nod": 0.2, "lean": 0.08, "turn": 0.1})]), e)
    s = math.sin(max(0.0, t - 0.4) * math.tau * 1.1)
    p["twist"] += 0.22 * s * e
    p["armR"] += 0.15 * s * e
    p["armL"] += 0.1 * s * e
    p["sway"] += 0.01 * s * e


def a_cast_spell(p, t, T, seg):
    """Casting a spell: hands swirl together at her chest, then one arm flings out to the side, leaning into it."""
    v = vary(seg)
    k = settle(t, 1.9 + 0.4 * v[3], 0.5)
    e = env(t, T, seg, 0.12) * k
    rest(p, t, T, seg, k)
    gather = {**arm("R", (-0.9, 0.55, -0.15, 1.0)), **arm("L", (-0.9, 0.55, -0.15, 1.0)), "nod": 0.12, "lean": 0.04}
    fling = {**arm("R", (-0.6, 1.25, 0.25, 0.1)), **arm("L", "fist_up"), "turn": 0.25, "lean": 0.08, "nod": -0.05,
             "sway": 0.02, "earL": 0.5, "earR": 0.5}
    put(p, keyed(t, [(0.0, REST), (0.3, gather), (0.95, gather), (1.1, fling)]), e)
    sw = smooth(min(1.0, max(0.0, (t - 0.3) / 0.1))) * (1 - smooth(min(1.0, max(0.0, (t - 0.95) / 0.1))))
    a = t * math.tau * 2.0
    p["raiseR"] += 0.1 * math.cos(a) * sw * e                        # the swirl
    p["raiseL"] -= 0.1 * math.cos(a) * sw * e
    p["armR"] += 0.1 * math.sin(a) * sw * e
    p["armL"] -= 0.1 * math.sin(a) * sw * e


def a_pat_belly(p, t, T, seg):
    """Stuffed: both hands on her tummy rubbing in circles, leaning back, very pleased."""
    e = env(t, T, seg, 0.3)
    rest(p, t, T, seg, 1.0)
    put(p, keyed(t, [(0.0, REST), (0.4, {**arm("R", (-0.35, 0.5, -0.3, 0.95)), **arm("L", (-0.35, 0.5, -0.3, 0.95)),
                                         "lean": -0.1, "nod": -0.08, "bob": -0.01})]), e)
    a = max(0.0, t - 0.4) * math.tau * 0.8
    p["armR"] += 0.06 * math.sin(a) * e
    p["raiseR"] += 0.04 * math.cos(a) * e
    p["armL"] -= 0.06 * math.sin(a) * e
    p["raiseL"] -= 0.04 * math.cos(a) * e
    p["tilt"] += 0.05 * math.sin(a * 0.5) * e


def a_jumping_jacks(p, t, T, seg):
    """Jumping jacks: arms swing up into a V by her sides and back down, hopping with her knees out."""
    v = vary(seg)
    n = 3 + (v[0] > 0.5)
    d = 0.2 + 0.7 * n
    k = settle(t, d + 0.25, 0.4)
    e = env(t, T, seg, 0.1) * k
    rest(p, t, T, seg, k)
    u = min(max(0.0, t - 0.2), 0.7 * n)
    j = (0.5 - 0.5 * math.cos(u / 0.7 * math.tau)) * (t < d + 0.05)
    up = {**arm("R", (-0.3, 2.25, 1.3, 0.3)), **arm("L", (-0.3, 2.25, 1.3, 0.3))}       # a V, never over her head
    pose = {c: lerp(REST.get(c, 0.0), up[c], j) for c in up}
    put(p, pose, e)
    p["knees_in"] = p.get("knees_in", 0.0) - 0.45 * j * e
    p["bob"] += 0.05 * math.sin(math.pi * j) * e
    p["raw_legs"] = True


def a_dizzy(p, t, T, seg):
    """Dizzy: head going round, body swaying in circles, arms a little out for balance, a stagger."""
    v = vary(seg)
    e = env(t, T, seg, 0.3)
    rest(p, t, T, seg, 1.0)
    put(p, keyed(t, [(0.0, REST), (0.4, {**arm("R", (-0.3, 0.6, 0.0, 0.3)), **arm("L", (-0.3, 0.6, 0.0, 0.3))})]), e)
    a = t * math.tau * (0.7 + 0.2 * v[3])
    p["tilt"] += 0.18 * math.sin(a) * e
    p["nod"] += 0.12 * math.cos(a) * e
    p["roll"] = p.get("roll", 0.0) + 0.06 * math.sin(a + 0.6) * e
    p["lean"] += 0.05 * math.cos(a + 0.6) * e
    p["raiseR"] += 0.12 * math.sin(a) * e
    p["raiseL"] -= 0.12 * math.sin(a) * e
    p["kneeL"] += 0.12 * max(0.0, math.sin(a)) * e
    p["kneeR"] += 0.12 * max(0.0, -math.sin(a)) * e
    p["raw_legs"] = True


def a_karate_chop(p, t, T, seg):
    """Hi-yah: a wide stance, the hand goes up by her side and chops down in front, twice."""
    v = vary(seg)
    k = settle(t, 1.9 + 0.3 * v[3], 0.45)
    e = env(t, T, seg, 0.1) * k
    rest(p, t, T, seg, k)
    up = {**arm("R", (-0.2, 1.6, 1.2, 1.0)), **arm("L", "fist_up"), "lean": -0.04, "turn": -0.15,
          "kneeL": 0.3, "kneeR": 0.3, "bob": -0.03}
    chop = {**arm("R", (-1.0, 0.45, 0.2, 0.2)), **arm("L", "fist_up"), "lean": 0.1, "turn": 0.1,
            "kneeL": 0.3, "kneeR": 0.3, "bob": -0.04, "nod": 0.05}
    put(p, keyed(t, [(0.0, REST), (0.3, up), (0.45, chop), (0.85, chop), (1.1, up), (1.25, chop)]), e)
    p["raw_legs"] = True


def a_hammer(p, t, T, seg):
    """Hammering a nail: the other hand holds it low in front, the hammer hand comes up by her side and bangs down."""
    v = vary(seg)
    n = 3 + (v[0] > 0.5)
    d = 0.35 + 0.45 * n
    k = settle(t, d + 0.3, 0.45)
    e = env(t, T, seg, 0.12) * k
    rest(p, t, T, seg, k)
    hold = arm("L", (-0.8, 0.25, -0.5, 0.35))
    up = {**hold, **arm("R", (-0.35, 1.25, 1.1, 1.5)), "nod": 0.18, "lean": 0.04}
    hit = {**hold, **arm("R", (-0.85, 0.42, -0.1, 0.55)), "nod": 0.24, "lean": 0.08, "bob": -0.01}
    keys = [(0.0, REST), (0.35, up)]
    for i in range(n):
        keys += [(0.35 + 0.45 * i + 0.15, hit), (0.35 + 0.45 * (i + 1), up if i < n - 1 else hit)]
    put(p, keyed(t, keys), e)


def a_throw(p, t, T, seg):
    """An overhand throw: the arm winds back up by her side, the other one aims, a step and the throw."""
    k = settle(t, 1.3, 0.45)
    e = env(t, T, seg, 0.1) * k
    rest(p, t, T, seg, k)
    wind = {**arm("R", (0.25, 1.35, 1.3, 1.4)), **arm("L", (-1.2, 0.5, 0.2, 0.3)), "lean": -0.08, "turn": 0.2,
            "twist": -0.25, "legR": 0.2}
    go = {**arm("R", (-1.3, 0.6, 0.0, 0.2)), **arm("L", (-0.2, 0.45, 0.0, 0.6)), "lean": 0.12, "turn": -0.05,
          "twist": 0.3, "legL": -0.25, "kneeL": 0.25, "nod": -0.05}
    put(p, keyed(t, [(0.0, REST), (0.2, arm("R", (0.0, 1.0, 1.0, 0.9))), (0.5, wind), (0.75, wind), (0.9, go),
                     (1.25, go)]), e)
    p["raw_legs"] = True


def a_bow_arrow(p, t, T, seg):
    """Bow and arrow: one arm straight out to the side holding the bow, the other draws the string back, aims, lets go."""
    v = vary(seg)
    d = 1.4 + 0.4 * v[3]
    k = settle(t, d + 0.5, 0.5)
    e = env(t, T, seg, 0.12) * k
    rest(p, t, T, seg, k)
    side = {**arm("R", (0.0, 1.0, 1.0, 0.9)), **arm("L", (0.0, 1.0, 1.0, 0.9))}
    bow = arm("L", (-0.35, 1.45, 0.0, 0.05))
    nock = {**bow, **arm("R", (-0.75, 1.3, 0.0, 0.6)), "turn": 0.35, "twist": 0.15}
    drawn = {**bow, **arm("R", (-0.15, 1.35, -0.2, 2.0)), "turn": 0.45, "twist": 0.25, "lean": -0.03, "tilt": 0.08}
    loose = {**bow, **arm("R", (0.15, 1.45, -0.1, 1.2)), "turn": 0.45, "twist": 0.25, "lean": -0.05}
    put(p, keyed(t, [(0.0, REST), (0.25, side), (0.5, nock), (0.9, drawn), (d, drawn), (d + 0.08, loose),
                     (d + 0.4, side)]), e)


def a_fishing(p, t, T, seg):
    """Gone fishing: the rod held up by her shoulder, a flick forward to cast, then reeling in with little turns."""
    k = settle(t, 2.8, 0.5)
    e = env(t, T, seg, 0.15) * k
    rest(p, t, T, seg, k)
    back = {**arm("R", (-0.3, 1.6, 1.3, 1.3)), **arm("L", (-0.95, 0.25, -0.05, 0.8)), "lean": -0.08, "turn": -0.1}
    cast = {**arm("R", (-1.25, 0.62, 0.15, 0.35)), **arm("L", (-1.05, 0.22, -0.05, 0.6)), "lean": 0.1, "nod": -0.05}
    reel = {**arm("R", (-0.6, 0.72, 0.25, 1.0)), **arm("L", (-1.0, 0.25, -0.2, 0.7)), "lean": 0.02, "nod": 0.05}
    put(p, keyed(t, [(0.0, REST), (0.3, {**arm("R", (0.0, 1.0, 1.0, 0.9)), **arm("L", (-0.95, 0.25, -0.05, 0.8))}), (0.6, back), (0.8, back), (0.95, cast),
                     (1.3, cast), (1.55, reel)]), e)
    a = max(0.0, t - 1.55) * math.tau * 2.2
    on = smooth(min(1.0, max(0.0, (t - 1.55) / 0.15)))
    p["armR"] += 0.12 * math.sin(a) * on * e                          # winding the reel
    p["raiseR"] += 0.06 * math.cos(a) * on * e


def a_sprinkler(p, t, T, seg):
    """The sprinkler: a hand on her hip, the other arm straight out in front, ticking across in little jerks and
    sweeping back."""
    v = vary(seg)
    k = settle(t, 2.4 + 0.5 * v[3], 0.5)
    e = env(t, T, seg, 0.15) * k
    rest(p, t, T, seg, k)
    put(p, keyed(t, [(0.0, REST), (0.3, {**arm("R", (-0.9, 1.0, 0.0, 0.15)), **arm("L", "hand_on_hip")})]), e)
    u = max(0.0, t - 0.3) % 1.6
    tick = min(u, 1.2) / 1.2                                         # across in steps...
    step = (math.floor(tick * 6) + smooth(min(1.0, (tick * 6 % 1) / 0.35))) / 6
    back = smooth(max(0.0, u - 1.2) / 0.4)                           # ...and one sweep back
    w = step if u < 1.2 else 1 - back
    p["armR"] += -0.45 * w * e                                       # out to the side -> in front (more ran into her face)
    p["raiseR"] += -0.2 * w * e
    p["twist"] += 0.2 * (w - 0.5) * e
    p["bob"] += 0.008 * abs(math.sin(t * 9)) * e


def a_drive(p, t, T, seg):
    """Driving: both hands on a wheel in front, turning it one way and back, leaning into the corners."""
    e = env(t, T, seg, 0.3)
    rest(p, t, T, seg, 1.0)
    put(p, keyed(t, [(0.0, REST), (0.4, {**arm("R", (-0.8, 0.45, 0.05, 0.75)), **arm("L", (-0.8, 0.45, 0.05, 0.75))})]),
        e)
    s = math.sin(max(0.0, t - 0.4) * math.tau * 0.45)
    p["armR"] -= 0.18 * s * e                                          # one hand up, the other down: the wheel turns
    p["armL"] += 0.18 * s * e
    p["raiseR"] += 0.08 * s * e
    p["raiseL"] -= 0.08 * s * e
    p["sway"] += 0.02 * s * e
    p["tilt"] -= 0.08 * s * e
    p["bob"] += 0.006 * math.sin(t * 13) * e                          # the road


def a_ride_horse(p, t, T, seg):
    """Giddy-up: fists low in front holding the reins, bouncing in the saddle, a flick of the reins."""
    e = env(t, T, seg, 0.25)
    rest(p, t, T, seg, 1.0)
    put(p, keyed(t, [(0.0, REST), (0.3, {**arm("R", (-0.8, 0.22, -0.3, 0.95)), **arm("L", (-0.8, 0.22, -0.3, 0.95)),
                                         "kneeL": 0.35, "kneeR": 0.35, "lean": 0.06})]), e)
    u = max(0.0, t - 0.3)
    hop = abs(math.sin(u * math.tau * 1.3))
    p["bob"] += (0.045 * hop - 0.035) * e
    p["nod"] += 0.05 * hop * e
    flick = max(0.0, math.sin(u * math.tau * 0.65)) ** 6              # now and then: hyah
    p["elbowR"] -= 0.4 * flick * e
    p["elbowL"] -= 0.4 * flick * e
    p["armR"] -= 0.2 * flick * e
    p["armL"] -= 0.2 * flick * e
    p["raw_legs"] = True


def a_arm_circles(p, t, T, seg):
    """Warm-up arm circles: both arms straight out to her sides, turning in circles."""
    v = vary(seg)
    k = settle(t, 2.4 + 0.6 * v[3], 0.5)
    e = env(t, T, seg, 0.15) * k
    rest(p, t, T, seg, k)
    out = {**arm("R", (0.0, 1.45, 0.0, 0.05)), **arm("L", (0.0, 1.45, 0.0, 0.05))}
    put(p, keyed(t, [(0.0, REST), (0.35, out)]), e)
    a = max(0.0, t - 0.35) * math.tau * 1.4
    on = smooth(min(1.0, max(0.0, (t - 0.35) / 0.2)))
    for s in "RL":
        p["arm" + s] += 0.35 * math.sin(a) * on * e
        p["raise" + s] += 0.3 * math.cos(a) * on * e


def a_bunny_hop(p, t, T, seg):
    """Bunny hop: both hands up on top of her head as floppy ears, hopping on the spot."""
    v = vary(seg)
    k = settle(t, 2.2 + 0.5 * v[3], 0.5)
    e = env(t, T, seg, 0.15) * k
    rest(p, t, T, seg, k)
    side = {**arm("R", (0.0, 1.0, 1.0, 0.9)), **arm("L", (0.0, 1.0, 1.0, 0.9))}       # up by the sides (past her ears)
    ears = {**arm("R", (-0.45, 2.35, 1.3, 1.05)), **arm("L", (-0.45, 2.35, 1.3, 1.05)), "earL": 0.5, "earR": 0.5}
    put(p, keyed(t, [(0.0, REST), (0.2, side), (0.45, ears)]), e)
    u = max(0.0, t - 0.45)
    on = smooth(min(1.0, u / 0.2))
    hop = max(0.0, math.sin(u * math.tau * 1.6))
    p["bob"] += (0.07 * hop - 0.02) * on * e
    p["kneeL"] += 0.3 * (1 - hop) * on * e
    p["kneeR"] += 0.3 * (1 - hop) * on * e
    p["elbowR"] += 0.1 * math.sin(u * math.tau * 3.2) * on * e      # the ears flop
    p["elbowL"] += 0.1 * math.sin(u * math.tau * 3.2 + 1) * on * e
    p["raw_legs"] = True


def a_peekaboo(p, t, T, seg):
    """Peekaboo: both hands over her face, a beat, then they fly open wide - surprise - and again."""
    v = vary(seg)
    n = 1 + (v[0] > 0.5)
    k = settle(t, 0.2 + 1.3 * n, 0.5)
    e = env(t, T, seg, 0.12) * k
    rest(p, t, T, seg, k)
    side = {**arm("R", (0.0, 0.9, 1.0, 0.9)), **arm("L", (0.0, 0.9, 1.0, 0.9))}
    hide = {**arm("R", "hand_over_eyes"), **arm("L", "hand_over_eyes"), "nod": 0.05}
    boo = {**arm("R", "arms_wide"), **arm("L", "arms_wide"), "lean": 0.06, "nod": -0.06, "earL": 0.5, "earR": 0.5}
    keys = [(0.0, REST), (0.2, side)]
    for i in range(n):
        t0 = 0.2 + 1.3 * i
        keys += [(t0 + 0.3, hide), (t0 + 0.8, hide), (t0 + 0.95, boo), (t0 + 1.3, boo if i == n - 1 else side)]
    put(p, keyed(t, keys), e)
    p["bob"] += 0.02 * sum(max(0.0, 1 - abs(t - (0.2 + 1.3 * i + 0.95)) / 0.15) for i in range(n)) * e


def a_high_five(p, t, T, seg):
    """Up top! A hand goes up high to her side, palm out, a quick slap out sideways with a little hop, then down."""
    k = settle(t, 1.25, 0.45)
    e = env(t, T, seg, 0.1) * k
    rest(p, t, T, seg, k)
    up = {**arm("R", (-0.25, 1.35, 1.45, 1.2)), "tilt": -0.06}
    slap = {**arm("R", (-0.25, 1.6, 1.45, 0.9)), "tilt": -0.1, "sway": -0.02, "bob": 0.02}
    put(p, keyed(t, [(0.0, REST), (0.2, arm("R", (0.0, 1.0, 1.0, 0.9))), (0.45, up), (0.75, up), (0.85, slap),
                     (1.05, up)]), e)


def a_huff(p, t, T, seg):
    """Hmph: arms folded, she turns her head away with her nose up, a little stamp."""
    e = env(t, T, seg, 0.3)
    rest(p, t, T, seg, 1.0)
    put(p, keyed(t, [(0.0, REST), (0.4, FOLDED),
                     (0.55, {**FOLDED, "turn": 0.55, "nod": -0.14, "tilt": 0.05, "earL": -0.5, "earR": -0.5, "bob": -0.015})]), e)
    p["bob"] += 0.01 * max(0.0, 1 - abs(t - 0.6) / 0.1) * e


def a_point_self(p, t, T, seg):
    """Who, me? A hand on her chest, the other palm up, leaning back a little, head tilted."""
    v = vary(seg)
    k = settle(t, 1.6 + 0.4 * v[3], 0.5)
    e = env(t, T, seg, 0.12) * k
    rest(p, t, T, seg, k)
    me = {**arm("R", (-0.45, 0.72, -0.64, 1.91)), **arm("L", (-0.55, 0.2, 0.55, 1.35)), "lean": -0.08, "tilt": 0.15,
          "nod": -0.04, "earL": 0.4, "earR": 0.4}
    put(p, keyed(t, [(0.0, REST), (0.35, me)]), e)


def a_shimmy(p, t, T, seg):
    """Shimmy: elbows out, shoulders shaking fast side to side, knees bent, leaning back a little."""
    v = vary(seg)
    k = settle(t, 1.8 + 0.5 * v[3], 0.45)
    e = env(t, T, seg, 0.15) * k
    rest(p, t, T, seg, k)
    put(p, keyed(t, [(0.0, REST), (0.3, {**arm("R", (-0.35, 0.75, 0.2, 1.3)), **arm("L", (-0.35, 0.75, 0.2, 1.3)),
                                         "lean": -0.06, "kneeL": 0.2, "kneeR": 0.2, "bob": -0.02})]), e)
    s = math.sin(max(0.0, t - 0.3) * math.tau * 5.0)
    p["twist"] += 0.16 * s * e
    p["armR"] += 0.1 * s * e
    p["armL"] -= 0.1 * s * e
    p["raw_legs"] = True


def a_lift_weights(p, t, T, seg):
    """Lifting weights: fists at her shoulders, pressing a barbell up over her head (a wide grip) and down again."""
    v = vary(seg)
    n = 2 + (v[0] > 0.5)
    d = 0.4 + 1.0 * n
    k = settle(t, d + 0.3, 0.45)
    e = env(t, T, seg, 0.15) * k
    rest(p, t, T, seg, k)
    side = {**arm("R", (0.0, 1.0, 1.0, 0.9)), **arm("L", (0.0, 1.0, 1.0, 0.9))}
    low = {**arm("R", (-0.35, 1.35, 1.4, 1.65)), **arm("L", (-0.35, 1.35, 1.4, 1.65)), "kneeL": 0.15, "kneeR": 0.15}
    high = {**arm("R", (-0.3, 2.2, 1.3, 0.35)), **arm("L", (-0.3, 2.2, 1.3, 0.35)), "nod": -0.08, "lean": -0.04}
    keys = [(0.0, REST), (0.2, side), (0.4, low)]
    for i in range(n):
        keys += [(0.4 + 1.0 * i + 0.45, high), (0.4 + 1.0 * (i + 1), low)]
    keys += [(d + 0.25, side)]
    put(p, keyed(t, keys), e)
    p["raw_legs"] = True


def a_shoot_hoop(p, t, T, seg):
    """Shooting a basketball: knees bend, both hands up over her head, a little jump and the flick - then she watches it."""
    k = settle(t, 1.7, 0.45)
    e = env(t, T, seg, 0.1) * k
    rest(p, t, T, seg, k)
    side = {**arm("R", (0.0, 1.0, 1.0, 0.9)), **arm("L", (0.0, 1.0, 1.0, 0.9))}
    set_ = {**arm("R", (-0.45, 1.75, 1.45, 1.3)), **arm("L", (-0.45, 1.75, 1.45, 1.3)), "kneeL": 0.45, "kneeR": 0.45,
            "bob": -0.06, "nod": -0.1}
    shot = {**arm("R", (-0.45, 2.3, 1.3, 0.3)), **arm("L", (-0.4, 2.0, 1.3, 0.8)), "bob": 0.06, "nod": -0.2}
    watch = {**arm("R", (-0.45, 2.25, 1.3, 0.5)), **arm("L", (0.0, 1.0, 1.0, 0.9)), "nod": -0.2}
    put(p, keyed(t, [(0.0, REST), (0.2, side), (0.45, set_), (0.7, set_), (0.85, shot), (1.0, shot), (1.3, watch),
                     (1.6, side)]), e)
    p["raw_legs"] = True


def a_air_violin(p, t, T, seg):
    """Air violin: the violin up under her chin on one arm, the bow hand sawing back and forth, swaying, eyes shut."""
    e = env(t, T, seg, 0.3)
    rest(p, t, T, seg, 1.0)
    put(p, keyed(t, [(0.0, REST), (0.45, {**arm("L", (-0.9, 1.0, 0.4, 0.5)), **arm("R", (-1.0, 0.5, -0.3, 1.2)),
                                          "tilt": 0.18, "turn": 0.12, "nod": 0.08})]), e)
    s = math.sin(max(0.0, t - 0.45) * math.tau * 0.9)
    p["elbowR"] -= 0.35 * s * e                                        # the bow, back and forth
    p["raiseR"] += 0.08 * s * e
    p["sway"] += 0.015 * math.sin(max(0.0, t - 0.45) * math.tau * 0.45) * e
    p["lean"] += 0.04 * math.sin(max(0.0, t - 0.45) * math.tau * 0.45) * e


def a_dab(p, t, T, seg):
    """The dab: head ducks into one bent elbow, the other arm thrown straight up and out - held, then back."""
    k = settle(t, 1.45, 0.45)
    e = env(t, T, seg, 0.1) * k
    rest(p, t, T, seg, k)
    side = {**arm("R", (0.0, 1.0, 1.0, 0.9)), **arm("L", (0.0, 1.0, 1.0, 0.9))}
    dab = {**arm("R", (-1.1, 1.3, 0.3, 1.8)), **arm("L", (-0.3, 1.85, 0.0, 0.05)), "nod": 0.1, "turn": -0.5,
           "tilt": -0.12, "lean": 0.05}
    off = {**arm("R", (-1.1, 1.2, 0.3, 0.7)), **arm("L", (-0.2, 1.5, 0.0, 0.4))}       # straighten out first
    put(p, keyed(t, [(0.0, REST), (0.18, side), (0.35, dab), (0.95, dab), (1.1, off), (1.3, side)]), e)


def a_headbang(p, t, T, seg):
    """Headbanging: fists up by her shoulders, her head banging down hard to the beat, knees bouncing."""
    v = vary(seg)
    k = settle(t, 2.0 + 0.5 * v[3], 0.45)
    e = env(t, T, seg, 0.12) * k
    rest(p, t, T, seg, k)
    put(p, keyed(t, [(0.0, REST), (0.3, {**arm("R", (-0.5, 0.55, 0.0, 1.5)), **arm("L", (-0.5, 0.55, 0.0, 1.5))})]), e)
    b = max(0.0, math.sin(max(0.0, t - 0.3) * math.tau * 2.2)) ** 1.5
    p["nod"] += 0.38 * b * e
    p["lean"] += 0.08 * b * e
    p["bob"] -= 0.02 * b * e
    p["earL"] += 0.4 * b * e
    p["earR"] += 0.4 * b * e


def a_gorilla(p, t, T, seg):
    """Gorilla: knees bent, leaning forward, fists drumming on her chest in turn."""
    v = vary(seg)
    k = settle(t, 1.9 + 0.4 * v[3], 0.45)
    e = env(t, T, seg, 0.15) * k
    rest(p, t, T, seg, k)
    put(p, keyed(t, [(0.0, REST), (0.3, {**arm("R", (-0.6, 0.9, 0.0, 1.9)), **arm("L", (-0.6, 0.9, 0.0, 1.9)),
                                         "lean": 0.08, "nod": -0.08, "kneeL": 0.35, "kneeR": 0.35, "bob": -0.04})]), e)
    a = max(0.0, t - 0.3) * math.tau * 2.5
    for s, ph in (("R", 0.0), ("L", math.pi)):
        hit = max(0.0, math.sin(a + ph))
        p["arm" + s] += 0.25 * hit * e                                 # out a little, then thump
        p["raise" + s] += 0.1 * hit * e
    p["raw_legs"] = True


def a_stinky(p, t, T, seg):
    """Something stinks: pinching her nose, head turned away, the other hand waving the smell off."""
    d = 1.8 + 0.4 * vary(seg)[3]
    k = settle(t, d + 0.35, 0.4)                                     # the way out is the way in (straight down hit her face)
    e = env(t, T, seg, 0.25) * k
    rest(p, t, T, seg, k)
    via = arm("R", (-1.3, 0.3, -0.7, 1.8))
    nose = {**arm("R", "hand_at_mouth"), **arm("L", (-0.6, 0.75, 0.7, 1.3)), "turn": -0.35, "lean": -0.06,
            "nod": -0.06, "earL": -0.5, "earR": -0.5}
    put(p, keyed(t, [(0.0, REST), (0.2, via), (0.4, nose), (d, nose), (d + 0.3, {**nose, **via})]), e)      # head stays turned till the hand is away
    p["raiseL"] += 0.14 * math.sin(max(0.0, t - 0.4) * math.tau * 3.0) * e      # fanning it away


def a_jog(p, t, T, seg):
    """Jogging on the spot: elbows bent, arms pumping, little springy steps."""
    e = env(t, T, seg, 0.25)
    rest(p, t, T, seg, 1.0)
    put(p, keyed(t, [(0.0, REST), (0.3, {**arm("R", (-0.4, 0.3, 0.0, 1.5)), **arm("L", (-0.4, 0.3, 0.0, 1.5)),
                                         "lean": 0.05})]), e)
    a = max(0.0, t - 0.3) * math.tau * 1.5
    s = math.sin(a)
    p["armR"] -= 0.35 * s * e                                       # opposite arm to leg
    p["armL"] += 0.35 * s * e
    p["legL"] -= 0.35 * max(0.0, s) * e
    p["kneeL"] += 0.7 * max(0.0, s) * e
    p["legR"] -= 0.35 * max(0.0, -s) * e
    p["kneeR"] += 0.7 * max(0.0, -s) * e
    p["bob"] += 0.025 * abs(math.cos(a)) * e
    p["raw_legs"] = True


def a_hula_hoop(p, t, T, seg):
    """Hula hoop: hands up out of the way, hips going round and round to keep the hoop up."""
    v = vary(seg)
    k = settle(t, 2.6 + 0.5 * v[3], 0.5)
    e = env(t, T, seg, 0.15) * k
    rest(p, t, T, seg, k)
    side = {**arm("R", (0.0, 1.0, 1.0, 0.9)), **arm("L", (0.0, 1.0, 1.0, 0.9))}
    put(p, keyed(t, [(0.0, REST), (0.2, side), (0.45, {**arm("R", (-0.3, 1.6, 1.4, 1.2)), **arm("L", (-0.3, 1.6, 1.4, 1.2)),
                                                       "kneeL": 0.12, "kneeR": 0.12})]), e)
    a = max(0.0, t - 0.45) * math.tau * 2.0
    on = smooth(min(1.0, max(0.0, (t - 0.45) / 0.3)))
    p["shift"] += 0.05 * math.sin(a) * on * e                       # the hips go round
    p["lean"] += 0.05 * math.cos(a) * on * e
    p["sway"] -= 0.02 * math.sin(a) * on * e
    p["bob"] += 0.006 * math.sin(2 * a) * on * e
    p["raw_legs"] = True


def a_shush(p, t, T, seg):
    """Shh: a finger to her lips, leaning in a little - a secret."""
    v = vary(seg)
    k = settle(t, 1.6 + 0.4 * v[3], 0.4)
    e = env(t, T, seg, 0.12) * k
    rest(p, t, T, seg, k)
    via = arm("R", (-1.3, 0.3, -0.7, 1.8))
    shh = {**arm("R", "hand_at_mouth"), "lean": 0.07, "tilt": 0.1, "nod": 0.04}
    d = 1.2 + 0.4 * v[3]
    put(p, keyed(t, [(0.0, REST), (0.25, via), (0.45, shh), (d, shh), (d + 0.3, {**shh, **via})]), e)


# the Desk's gossip mood (part 5): a hand beside her mouth - in front of it read as a gasp - leaning in to you, a
# side-eye to check nobody listens, for the first half of the line; then back to talking. The hand on the monitor's side,
# so the other one is free to talk
GOSSIP_HAND = (-2.1, 0.3, -0.3, 2.3)          # (arm, raise, rot, elbow): beside her mouth, fingers under her eye (picked at 540x960)
GOSSIP_TUCK = (-0.5, 0.3, -0.3, 2.4)          # ... at the desk on the way: the forearm up against her
GOSSIP_EYES = 0.24                             # the eyes to the other side, held
MONITOR_X = next((float(p_["pos"][0]) for p_ in (EP.get("set_recipe") or {}).get("props") or []
                  if str(p_.get("kind", "")).startswith("st_monitor")), None)


def a_gossip_lean(p, t, T, seg):
    """Gossip: leans in with a hand beside her mouth and a side-eye, as if telling you a secret; then settles."""
    v = vary(seg)
    hand = "L" if MONITOR_X is None or MONITOR_X >= seg["p0"].x else "R"
    sg = 1 if hand == "L" else -1
    k = settle(t, max(1.2, 0.5 * T) + 0.3 * v[3], 0.45)
    e = env(t, T, seg, 0.12) * k
    rest(p, t, T, seg, k)
    via = arm(hand, (-1.3, 0.35, -0.6, 1.8))
    cup = {**arm(hand, GOSSIP_HAND), "lean": 0.1, "tilt": 0.1 * sg, "turn": 0.08 * sg, "nod": 0.05}
    if seg["a"].get("_desk"):              # seated at the desk: up close to her first, behind the desk's edge, not through it
        put(p, keyed(t, [(0.0, REST), (0.25, arm(hand, GOSSIP_TUCK)), (0.55, cup)]), e)
    else:
        put(p, keyed(t, [(0.0, REST), (0.25, via), (0.45, cup)]), e)
    p["gesture_side"] = "R" if hand == "L" else "L"          # she talks with the other one
    p["eye_side"] = p.get("eye_side", 0.0) - sg * GOSSIP_EYES * smooth(min(1.0, max(0.0, (t - 0.35) / 0.1))) * e


def a_tightrope(p, t, T, seg):
    """Tightrope: arms straight out to the sides, one foot in front of the other, wobbling to keep her balance."""
    v = vary(seg)
    e = env(t, T, seg, 0.3)
    rest(p, t, T, seg, 1.0)
    put(p, keyed(t, [(0.0, REST), (0.4, {**arm("R", (0.0, 1.4, 0.0, 0.1)), **arm("L", (0.0, 1.4, 0.0, 0.1)),
                                         "legR": -0.15, "knees_in": 0.25, "nod": 0.1})]), e)
    w = math.sin(max(0.0, t - 0.4) * math.tau * (0.55 + 0.2 * v[3]))
    w += 0.4 * math.sin(max(0.0, t - 0.4) * math.tau * 1.7)
    p["roll"] = p.get("roll", 0.0) + 0.05 * w * e
    p["raiseR"] += 0.2 * w * e                                       # the arms see-saw against the wobble
    p["raiseL"] -= 0.2 * w * e
    p["tilt"] -= 0.06 * w * e
    p["raw_legs"] = True


def a_ballet(p, t, T, seg):
    """Ballet: arms open to the sides, then curved up over her head as she rises onto her toes, and open again."""
    v = vary(seg)
    k = settle(t, 2.3 + 0.4 * v[3], 0.5)
    e = env(t, T, seg, 0.15) * k
    rest(p, t, T, seg, k)
    second = {**arm("R", (-0.2, 1.25, 0.6, 0.45)), **arm("L", (-0.2, 1.25, 0.6, 0.45)), "nod": -0.04}
    fifth = {**arm("R", (-0.5, 2.3, 1.5, 1.2)), **arm("L", (-0.5, 2.3, 1.5, 1.2)), "nod": -0.1, "tilt": 0.1,
             "bob": 0.04, "knees_in": 0.2}
    put(p, keyed(t, [(0.0, REST), (0.4, second), (0.9, fifth), (1.6, fifth), (2.1, second)]), e)
    p["raw_legs"] = True


def a_macarena(p, t, T, seg):
    """The macarena: one arm then the other straight out in front, palms flip up, hands to her hips, a hip wiggle."""
    v = vary(seg)
    k = settle(t, 3.0 + 0.4 * v[3], 0.45)
    e = env(t, T, seg, 0.12) * k
    rest(p, t, T, seg, k)
    out = (-1.35, 0.5, 0.0, 0.1)
    up = (-1.35, 0.55, 1.2, 0.1)
    s1 = arm("R", out)
    s2 = {**s1, **arm("L", out)}
    s3 = {**arm("R", up), **arm("L", out)}
    s4 = {**arm("R", up), **arm("L", up)}
    s5 = {**arm("R", "hand_on_hip"), **arm("L", up)}
    s6 = {**arm("R", "hand_on_hip"), **arm("L", "hand_on_hip")}
    put(p, keyed(t, [(0.0, REST), (0.3, s1), (0.65, s2), (1.0, s3), (1.35, s4), (1.7, s5), (2.05, s6)]), e)
    hips = smooth(min(1.0, max(0.0, (t - 2.05) / 0.2))) * math.sin(max(0.0, t - 2.05) * math.tau * 1.6)
    p["shift"] += 0.05 * hips * e
    p["sway"] += 0.025 * hips * e
    p["bob"] += 0.008 * abs(math.sin(t * math.tau * 1.43)) * e      # in time


def a_dig(p, t, T, seg):
    """Digging: both hands low to one side on a shovel, a push down with her knees, then a lift and a toss out."""
    v = vary(seg)
    n = 2 + (v[0] > 0.5)
    d = 0.35 + 1.1 * n
    k = settle(t, d + 0.3, 0.45)
    e = env(t, T, seg, 0.15) * k
    rest(p, t, T, seg, k)
    grip = {**arm("R", (-0.35, 0.42, -0.2, 0.3)), **arm("L", (-0.65, 0.2, -0.4, 0.65))}
    push = {**grip, "lean": 0.18, "nod": 0.2, "kneeL": 0.35, "kneeR": 0.35, "bob": -0.05, "turn": 0.1}
    lift = {**arm("R", (-0.6, 0.8, 0.3, 0.6)), **arm("L", (-0.9, 0.35, -0.3, 0.9)), "lean": 0.02, "twist": -0.3,
            "nod": 0.05}
    keys = [(0.0, REST), (0.35, grip)]
    for i in range(n):
        t0 = 0.35 + 1.1 * i
        keys += [(t0 + 0.35, push), (t0 + 0.7, lift), (t0 + 1.1, grip)]
    put(p, keyed(t, keys), e)
    p["raw_legs"] = True


def a_itchy(p, t, T, seg):
    """So itchy: one arm held out, the other hand scratching it fast, wriggling, then the other side of her neck."""
    e = env(t, T, seg, 0.25)
    rest(p, t, T, seg, 1.0)
    put(p, keyed(t, [(0.0, REST), (0.35, {**arm("L", ITCH_ARM), **arm("R", ITCH_HAND), "nod": 0.15, "turn": 0.15})]), e)
    p["armR"] += 0.06 * math.sin(t * math.tau * 5.5) * e                  # scratch scratch
    p["elbowR"] += 0.12 * math.sin(t * math.tau * 5.5) * e
    p["shift"] += 0.02 * math.sin(t * math.tau * 1.3) * e                 # wriggling
    p["sway"] += 0.015 * math.sin(t * math.tau * 1.3 + 0.8) * e


ITCH_ARM = (-0.9, 0.45, 0.3, 0.6)
ITCH_HAND = (-1.1, 0.3, -0.55, 1.3)


def a_air_piano(p, t, T, seg):
    """Air piano: both hands out low in front, fingers going, her body leaning along the keys, head swaying."""
    e = env(t, T, seg, 0.3)
    rest(p, t, T, seg, 1.0)
    put(p, keyed(t, [(0.0, REST), (0.4, {**arm("R", (-0.85, 0.55, 0.1, 0.9)), **arm("L", (-0.85, 0.55, 0.1, 0.9)),
                                         "nod": 0.15, "lean": 0.05})]), e)
    s = math.sin(max(0.0, t - 0.4) * math.tau * 0.4)
    p["twist"] += 0.22 * s * e                                       # along the keyboard
    p["sway"] += 0.012 * s * e
    p["tilt"] += 0.12 * math.sin(max(0.0, t - 0.4) * math.tau * 0.8) * e
    p["elbowR"] += 0.12 * max(0.0, math.sin(t * 19)) * e            # the keys
    p["elbowL"] += 0.12 * max(0.0, math.sin(t * 17 + 1)) * e


def a_raise_roof(p, t, T, seg):
    """Raise the roof: palms up by her shoulders, pushing up again and again, bouncing to it."""
    v = vary(seg)
    k = settle(t, 2.0 + 0.5 * v[3], 0.45)
    e = env(t, T, seg, 0.12) * k
    rest(p, t, T, seg, k)
    side = {**arm("R", (0.0, 1.0, 1.0, 0.9)), **arm("L", (0.0, 1.0, 1.0, 0.9))}
    put(p, keyed(t, [(0.0, REST), (0.2, side), (0.4, {**arm("R", (-0.25, 1.3, 1.45, 1.3)), **arm("L", (-0.25, 1.3, 1.45, 1.3))})]),
        e)
    push = max(0.0, math.sin(max(0.0, t - 0.4) * math.tau * 2.0))
    p["elbowR"] -= 0.55 * push * e
    p["elbowL"] -= 0.55 * push * e
    p["raiseR"] += 0.25 * push * e
    p["raiseL"] += 0.25 * push * e
    p["kneeL"] += 0.2 * (1 - push) * e
    p["kneeR"] += 0.2 * (1 - push) * e
    p["raw_legs"] = True


def a_superhero(p, t, T, seg):
    """Superhero: fists on her hips, chest out - then one fist shoots straight up, up on her toes, ready to fly."""
    k = settle(t, 2.3, 0.5)
    e = env(t, T, seg, 0.15) * k
    rest(p, t, T, seg, k)
    hips = {**arm("R", "hand_on_hip"), **arm("L", "hand_on_hip"), "lean": -0.08, "nod": -0.08}
    fly = {**arm("R", (-0.2, 2.45, 1.3, 0.1)), **arm("L", "hand_on_hip"), "nod": -0.15, "bob": 0.04, "earL": 0.6,
           "earR": 0.6}
    put(p, keyed(t, [(0.0, REST), (0.35, hips), (1.0, hips), (1.2, {**arm("R", (0.0, 1.2, 1.0, 0.9)), **arm("L", "hand_on_hip")}),
                     (1.45, fly)]), e)


def a_pom_poms(p, t, T, seg):
    """Cheerleader: fists shaking pom-poms, one arm up high and one down low, then they swap, hopping."""
    v = vary(seg)
    k = settle(t, 2.2 + 0.4 * v[3], 0.45)
    e = env(t, T, seg, 0.12) * k
    rest(p, t, T, seg, k)
    a = {**arm("R", (-0.3, 2.2, 1.3, 0.3)), **arm("L", (0.0, 0.65, 0.0, 0.1))}
    b = {**arm("L", (-0.3, 2.2, 1.3, 0.3)), **arm("R", (0.0, 0.65, 0.0, 0.1))}
    side = {**arm("R", (0.0, 1.0, 1.0, 0.9)), **arm("L", (0.0, 1.0, 1.0, 0.9))}
    put(p, keyed(t, [(0.0, REST), (0.15, side), (0.35, a), (0.9, a), (1.1, side), (1.3, b), (1.85, b), (2.05, side),
                     (2.25, a)]), e)
    shake = math.sin(t * math.tau * 7)
    p["raiseR"] += 0.06 * shake * e
    p["raiseL"] -= 0.06 * shake * e
    p["bob"] += 0.03 * abs(math.sin(t * math.tau * 1.8)) * e


def a_tennis(p, t, T, seg):
    """A tennis forehand: the racket back by her side, a step, the swing across in front, the follow-through."""
    k = settle(t, 2.4, 0.5)
    e = env(t, T, seg, 0.15) * k
    rest(p, t, T, seg, k)
    back = {**arm("R", (0.25, 1.0, 0.4, 0.5)), **arm("L", (-0.9, 0.45, 0.0, 0.5)), "twist": -0.4, "turn": 0.2,
            "kneeL": 0.25, "kneeR": 0.25, "bob": -0.02}
    hit = {**arm("R", (-1.2, 0.85, 0.2, 0.25)), **arm("L", (-0.2, 0.5, 0.0, 0.5)), "twist": 0.15, "turn": 0.0}
    follow = {**arm("R", (-1.3, 0.75, -0.2, 0.9)), **arm("L", (-0.1, 0.45, 0.0, 0.5)), "twist": 0.4,
              "turn": -0.15, "legR": 0.15}
    ready = {**arm("R", (-0.7, 0.35, 0.0, 0.9)), **arm("L", (-0.7, 0.35, 0.0, 0.9)), "kneeL": 0.2, "kneeR": 0.2}
    put(p, keyed(t, [(0.0, REST), (0.3, ready), (0.7, back), (0.95, back), (1.1, hit), (1.3, follow),
                     (1.7, follow), (2.1, ready)]), e)
    p["raw_legs"] = True


# --------------------------------------------------------------------------- The Void's five moves (2026-12-15)
def a_finger_poke(p, t, T, seg):
    """So shy: the tips of her index fingers poke together in front of her chest, head down and tipped. Held."""
    e = env(t, T, seg, 0.3)
    rest(p, t, T, seg, 1.0)
    p["calm"] = False                                     # talking hands would pull the fingertips apart
    put(p, keyed(t, [(0.0, REST), (0.2, {**arm("R", (-0.35, 0.7, 0.0, 0.9)), **arm("L", (-0.35, 0.7, 0.0, 0.9))}),
                     (0.5, {**arm("R", POKE), **arm("L", POKE), "wristR": 1.0, "wristL": 1.0, "nod": 0.2,
                            "tilt": 0.12, "lean": 0.03, "knees_in": 0.15, "kneeL": 0.12, "earL": 0.45, "earR": 0.45})]), e)
    apart = (0.5 + 0.5 * math.cos(max(0.0, t - 0.5) * math.tau * 1.5)) * e       # poke ... poke ... poke
    p["rotR"] += 0.1 * e + 0.16 * apart                  # (0.1: the tips touch, not cross)
    p["rotL"] += 0.1 * e + 0.16 * apart
    p["sway"] += 0.02 * math.sin(t * 2.2) * e


POKE = (-0.57, 0.7, -0.73, 0.98)                  # solved (wrists bent 1.0): the fingertips meet 27 cm in front of her


FRONTS = {**arm("R", (-0.7, 0.45, 0.0, 0.5)), **arm("L", (-0.7, 0.45, 0.0, 0.5))}     # on the way: clear of the skirt


def a_belly_laugh(p, t, T, seg):
    """Laughing so hard it hurts: both arms round her stomach, bent over, shoulders shaking, up for air, down again."""
    v = vary(seg)
    k = settle(t, 2.6 + 0.6 * v[3], 0.6)
    e = env(t, T, seg, 0.15) * k
    rest(p, t, T, seg, k)
    p["yaw"] += 0.4 * e                                   # a little side-on: from straight ahead a bend hardly shows
    # solved: one forearm over the other, high on her stomach (lower down she looked like she needed the toilet)
    hold = {**arm("R", (-0.56, 0.73, -0.98, 1.35)), **arm("L", (-0.76, 1.03, -0.69, 1.4))}
    bent = {**hold, "lean": 0.42, "nod": -0.15, "bob": -0.04, "tilt": 0.14, "turn": -0.2}
    air = {**hold, "lean": -0.14, "nod": -0.32, "tilt": -0.12, "turn": -0.2}
    put(p, keyed(t, [(0.0, REST), (0.15, FRONTS), (0.35, {**hold, "lean": -0.05}), (0.65, bent), (1.35, bent),
                     (1.65, air), (1.9, air), (2.2, bent)]), e)
    ha = math.sin(t * math.tau * 4.5)                     # ha ha ha: the mouth, the shoulders, the chest
    p["talk_amt"] = 0.35 * e + 0.6 * abs(ha) * e
    p["bob"] += 0.016 * abs(ha) * e
    p["lean"] += 0.04 * ha * e
    p["sway"] += 0.025 * math.sin(t * math.tau * 1.4) * e
    p["raiseR"] += 0.05 * abs(ha) * e
    p["raiseL"] += 0.05 * abs(ha) * e


def a_loser_l(p, t, T, seg):
    """Loser! Thumb and index finger make an L on her forehead, the other hand on her hip, chin up. Held."""
    e = env(t, T, seg, 0.2)
    rest(p, t, T, seg, 1.0)
    p["calm"] = False
    side = {**arm("R", (-0.2, 1.3, 1.2, 1.6)), **arm("L", "hand_on_hip")}        # up by the side, not past her face
    ell = {**arm("R", ELL), **arm("L", "hand_on_hip"), "lean": -0.04, "tilt": 0.08, "nod": -0.04, "shift": 0.02,
           "wristR": ELL_WRIST}
    put(p, keyed(t, [(0.0, REST), (0.3, side), (0.6, ell)]), e)
    p["tilt"] += 0.05 * math.sin(max(0.0, t - 0.7) * math.tau * 0.9) * e          # a teasing little rock


ELL, ELL_WRIST = (-0.6, 2.4, 1.2, 1.45), -0.98       # solved: index up, thumb to her left, in front of her bangs


def a_trip(p, t, T, seg):
    """Trips and falls flat on her face: the foot catches, two running steps with her arms flailing, the whole body
    tips over and slaps down on the floor, bounces once, her feet flop down after her. She stays down.
    Pitch (the whole body about her toes) isn't sprung: a fall speeds up and stops dead. set_falls chose which way
    ("_trip"); with no room anywhere she only stumbles and catches herself."""
    fall = seg.get("_trip")
    u = clamp((t - TRIP_CATCH) / (TRIP_LAND - TRIP_CATCH))
    flail = math.sin(t * math.tau * 3.2)
    up = {**arm("R", (-0.5, 1.6 + 0.4 * flail, 0.9, 0.5)), **arm("L", (-0.5, 1.6 - 0.4 * flail, 0.9, 0.5)), "lean": 0.25,
          "nod": -0.2, "earL": -0.4, "earR": -0.4}
    if not fall:
        rest(p, t, T, seg, 1.0 - smooth((t - 1.0) / 0.4))
        put(p, keyed(t, [(0.0, REST), (0.22, up), (TRIP_CATCH, up), (1.0, REST)]), 1.0)
        step = math.sin(clamp(t / 0.9) * math.pi)
        p["legL"], p["legR"], p["kneeL"], p["kneeR"] = -0.5 * step, 0.35 * step, 0.4 * step, 0.5 * step
        return
    p["fall"], p["cam_yaw"] = fall[0], 0.0                # the cameras stay in front, they don't turn with the fall
    p["yaw"] = lerp_angle(p["yaw"], fall[0], smooth(min(1.0, t / TRIP_CATCH)))
    p["loc"] = p["loc"] + Vector((math.sin(p["yaw"]), -math.cos(p["yaw"]), 0.0)) * (fall[1] * clamp(t / TRIP_LAND))
    b = t - TRIP_LAND
    p["pitch"] = math.pi / 2 * u ** 2.2
    if b > 0:
        p["pitch"] -= 0.13 * math.sin(math.pi * clamp(b / 0.22)) + 0.04 * math.sin(math.pi * clamp((b - 0.22) / 0.14))
    p["raw_legs"] = p["no_ik"] = True
    step = math.sin(t / TRIP_CATCH * math.pi) * (1.0 - u)
    p["legL"], p["legR"] = -0.75 * step, 0.5 * step
    p["kneeL"], p["kneeR"] = 0.5 * abs(step), 0.9 * abs(step)
    p["bob"] -= 0.09 * step * step                        # the front foot stays on the floor
    flop = math.sin(math.pi * clamp((b + 0.12) / 0.5))    # the shins flip up as she lands, then drop
    twitch = 0.35 * math.sin(math.pi * clamp((b - 1.0) / 0.35))                   # ...and one foot twitches
    p["kneeL"] += 1.15 * flop
    p["kneeR"] += 0.9 * flop + twitch
    put(p, keyed(t, [(0.0, REST), (0.22, up), (TRIP_CATCH, up), (TRIP_LAND - 0.08, {**SPLAT, "nod": -0.15}),
                     (TRIP_LAND + 0.1, SPLAT)]), 1.0)


TRIP_CATCH, TRIP_LAND = 0.5, 0.95                         # s: the fall starts, she hits the floor
TRIP_TURN = 0.8                                           # across the frame: straight at the lens she's only a head
# arms flung out flat on the floor: `rot` turns the elbows into that plane (bent forwards = into the floor)
SPLAT = {"armR": 0.0, "raiseR": 2.0, "rotR": 1.5, "elbowR": 0.5, "armL": 0.0, "raiseL": 1.7, "rotL": 1.5, "elbowL": 0.7}


def fall_path(at, blocks, first=1):
    """(yaw, metres she slides on, floor points under her body) of the first way to fall that is free of blocks
    [(x, y, radius)] and the room's side walls: the full fall, then one on the spot. None = no room. Always towards the
    camera's side (yaw 0 = the lens), so her feet end is never what's filmed. first: -1 tries her right side first."""
    room = EP.get("set_recipe") or {}
    side = float((room.get("room") or [14.0])[0]) / 2 - 0.3 if room.get("indoor") else 1e9
    for slide in (0.3, 0.0):
        for a in (TRIP_TURN, -TRIP_TURN, 1.15, -1.15):
            a *= first
            pts = [(at.x + math.sin(a) * d, at.y - math.cos(a) * d) for d in (0.5, 0.8, 1.1, 1.4, 1.65 + slide)]
            if all(abs(x) < side and not any(math.hypot(x - bx, y - by) < r + 0.25 for bx, by, r in blocks)
                   for x, y in pts):
                return a, slide, pts
    return None


def set_falls(segs, blocks_of, first_of=lambda s: 1):
    """Each trip's "_trip": chosen once per line (its later beats carry on the first one's, see carry_on)."""
    prev = None
    for s in segs:
        if s["anim"] == "trip":
            s["_trip"] = prev if s.get("_t0") else fall_path(s["p0"], blocks_of(s), first_of(s))
            prev = s["_trip"]


def note_landings(segs, seen=lambda s: True):
    """The frame each real fall hits the floor (a stumble has none) into timing.json, as frames into that shot:
    run_episode puts the thud there."""
    for s in segs:
        k = math.ceil((TRIP_LAND - s.get("_t0", 0.0)) * FPS - 1e-6)
        if s.get("_trip") and 0 <= k < s["n"] and seen(s):
            shot = next((x for x in shot_info if x["f0"] <= s["f0"] + k < x["f0"] + x["n"]), None)
            if shot:
                shot.setdefault("land", []).append(s["f0"] + k - shot["f0"])


def a_dust_off(p, t, T, seg):
    """Dusting herself off: looks down, both hands brush her skirt, one hand flicks the other shoulder clean, then
    chin up as if nothing happened."""
    k = settle(t, 2.6, 0.45)
    e = env(t, T, seg, 0.15) * k
    rest(p, t, T, seg, k)
    p["yaw"] += 0.3 * e
    look = {"lean": 0.35, "nod": 0.35, "bob": -0.02}
    a = {**arm("R", SKIRT_TOP), **arm("L", SKIRT_LOW), **look}                  # the hands take turns
    b = {**arm("R", SKIRT_LOW), **arm("L", SKIRT_TOP), **look}
    hang = arm("L", (-0.35, 0.45, 0.0, 0.3))             # clear of her thigh as she straightens up
    on = {**arm("R", SHOULDER), **hang, "turn": 0.45, "nod": 0.2}
    off = {**arm("R", (-0.95, 0.05, -1.5, 1.0)), **hang, "turn": 0.45, "nod": 0.25}
    put(p, keyed(t, [(0.0, REST), (0.12, FRONTS), (0.3, a), (0.47, b), (0.64, a), (0.81, b), (0.98, a),
                     (1.35, on), (1.5, off), (1.67, on), (1.82, off), (1.99, on), (2.14, off),
                     (2.6, {**REST, "nod": -0.1, "lean": -0.06})]), e)


SKIRT_TOP, SKIRT_LOW = (-0.7, 0.46, -1.33, 0.54), (-0.5, 0.5, -1.2, -0.1)
SHOULDER = (-1.08, 0.05, -1.4, 1.55)                      # solved: the hand lies on the other sleeve


ANIMS = {
    "blow_kiss": a_blow_kiss, "clap": a_clap, "bow": a_bow, "sneeze": a_sneeze, "facepalm": a_facepalm,
    "shiver": a_shiver,
    "idle": a_stand, "turn": a_idle, "walk_to": a_walk, "run_to": a_run, "sneak_to": a_sneak,
    "jump": a_jump, "wave": a_wave, "surprised": a_surprised, "sad": a_sad, "angry": a_angry,
    "think": a_think, "laugh": a_laugh, "dance": a_dance, "spin": a_spin, "celebrate": a_celebrate,
    "nod": a_nod, "shake_head": a_shake_head, "point": a_point, "stretch": a_stretch, "sit": a_sit,
    "lie_down": a_lie_down, "kneel": a_kneel, "kneel_place": a_kneel_place,
    "look_around": a_look_around, "scared": a_scared, "fall": a_fall, "float": a_float,
    "float_up": a_float_up, "land": a_land,
    "kiss": a_kiss, "pat_head": a_touch, "poke": a_touch, "arm_around": a_touch, "cuddle": a_touch,
    "lap_sit": a_touch, "touched": a_touched,
    "shrug": a_shrug, "giggle": a_giggle, "hands_on_hips": a_hands_on_hips, "impatient": a_impatient,
    "scratch_head": a_scratch_head, "phew": a_phew, "fist_pump": a_fist_pump, "beckon": a_beckon,
    "shy": a_shy, "rub_hands": a_rub_hands,
    "fan_self": a_fan_self, "hand_on_heart": a_hand_on_heart, "giddy": a_giddy, "curtsy": a_curtsy,
    "cup_ear": a_cup_ear, "hold_up": a_hold_up, "heart_hands": a_heart_hands, "ta_da": a_ta_da, "beg": a_beg,
    "check_watch": a_check_watch,
    "wave_big": a_wave_big, "overwhelmed": a_overwhelmed, "look_far": a_look_far, "sigh": a_sigh, "groove": a_groove,
    "neck_rub": a_neck_rub, "jazz_hands": a_jazz_hands, "bored": a_bored, "air_guitar": a_air_guitar, "swoon": a_swoon,
    "salute": a_salute, "yawn": a_yawn, "peek": a_peek, "duck_down": a_duck_down, "dodge": a_dodge,
    "kick": a_kick, "shoo": a_shoo, "push": a_push, "reach_up": a_reach_up, "tantrum": a_tantrum,
    "nom": a_nom, "stir": a_stir, "march": a_march, "knee_slap": a_knee_slap, "boxing": a_boxing,
    "swim": a_swim, "flap": a_flap, "zombie": a_zombie, "airplane": a_airplane, "shake_fist": a_shake_fist,
    "disco": a_disco, "robot": a_robot, "yoga_tree": a_yoga_tree, "doze": a_doze, "air_drums": a_air_drums,
    "dj": a_dj, "golf": a_golf, "hula": a_hula, "rock_baby": a_rock_baby, "sob": a_sob,
    "lasso": a_lasso, "jump_rope": a_jump_rope, "wipe": a_wipe, "rawr": a_rawr, "kayak": a_kayak,
    "climb": a_climb, "surf": a_surf, "tug": a_tug, "brush_teeth": a_brush_teeth, "texting": a_texting,
    "surrender": a_surrender, "side_stretch": a_side_stretch, "squat": a_squat, "penguin": a_penguin, "sweep": a_sweep,
    "cast_spell": a_cast_spell, "pat_belly": a_pat_belly, "jumping_jacks": a_jumping_jacks, "dizzy": a_dizzy, "karate_chop": a_karate_chop,
    "hammer": a_hammer, "throw": a_throw, "bow_arrow": a_bow_arrow, "fishing": a_fishing, "sprinkler": a_sprinkler, "drive": a_drive, "ride_horse": a_ride_horse, "arm_circles": a_arm_circles, "bunny_hop": a_bunny_hop,
    "high_five": a_high_five, "huff": a_huff, "point_self": a_point_self, "shimmy": a_shimmy, "lift_weights": a_lift_weights, "shoot_hoop": a_shoot_hoop, "air_violin": a_air_violin, "dab": a_dab, "headbang": a_headbang, "gorilla": a_gorilla,
    "stinky": a_stinky, "jog": a_jog, "hula_hoop": a_hula_hoop, "shush": a_shush, "tightrope": a_tightrope, "ballet": a_ballet, "macarena": a_macarena, "dig": a_dig, "itchy": a_itchy, "air_piano": a_air_piano, "raise_roof": a_raise_roof, "superhero": a_superhero, "pom_poms": a_pom_poms, "tennis": a_tennis, "peekaboo": a_peekaboo,
    "finger_poke": a_finger_poke, "belly_laugh": a_belly_laugh, "loser_l": a_loser_l, "trip": a_trip,
    "dust_off": a_dust_off, "gossip_lean": a_gossip_lean,
}

# animations as data (pipeline/animlib.py: the pose vocabulary + assets/anims/*.json): played like the ones above
import animlib  # noqa: E402


def _anim_player(a):
    keys = animlib.resolved_keys(a)

    def play(p, t, T, seg):
        k = 1.0 if a.get("loop") or a.get("hold") else settle(t, a["length"] + 0.6, 0.5)
        e = env(t, T, seg, 0.2) * k
        if k < 1.0:
            rest(p, t, T, seg, k)
        for k, v in animlib.sample(a, t, keys, seed=int(vary(seg)[5] * 1000)).items():
            if k[-1] in "RL" and k[:-1] in animlib.ARM_KEYS:
                p[k] = lerp(p[k], v, bend(e) if k.startswith("elbow") else e)     # arms: go to the pose
            else:
                p[k] = p.get(k, 0.0) + v * e       # head/body: added to what's there (breathing, talking...)
    return play


for _an, _aa in animlib.library().items():
    ANIMS.setdefault(_an, _anim_player(_aa))
_pat, _pov_pat = ANIMS["pat"], _anim_player(animlib.validate(animlib.POV_PAT, "pat"))
ANIMS["pat"] = lambda p, t, T, seg: (_pov_pat if SHOTS[seg["shot"]].get("camera") == "pov" else _pat)(p, t, T, seg) \
    if "shot" in seg else _pat(p, t, T, seg)
MOVE_ANIMS = {"walk_to", "run_to", "sneak_to"}
ANIM_EXPR = {"surprised": "surprised", "sad": "sad", "angry": "angry", "laugh": "happy",
             "celebrate": "happy", "dance": "happy", "stretch": "happy", "scared": "surprised",
             "wave": "happy", "blow_kiss": "happy", "clap": "happy", "bow": "happy", "sneeze": "surprised",
             "facepalm": "sad", "shiver": "sad", "kiss": "kiss", "pat_head": "happy", "poke": "happy",
             "arm_around": "happy", "cuddle": "happy", "lap_sit": "blush", "touched": "happy",
             "giggle": "happy", "hands_on_hips": "smug", "phew": "happy", "fist_pump": "happy", "beckon": "smug",
             "shy": "blush", "rub_hands": "smug", "fan_self": "blush", "hand_on_heart": "happy", "giddy": "happy",
             "curtsy": "happy", "heart_hands": "happy", "ta_da": "happy", "beg": "sad", "wave_big": "happy",
             "overwhelmed": "sad", "groove": "happy", "neck_rub": "happy", "jazz_hands": "happy", "air_guitar": "happy",
             "swoon": "blush", "salute": "smug", "yawn": "yawn", "duck_down": "scared", "dodge": "surprised",
             "push": "angry", "tantrum": "angry", "peek": "happy",
             "nom": "happy", "knee_slap": "happy", "boxing": "angry", "flap": "happy", "zombie": "sad",
             "airplane": "happy", "shake_fist": "angry", "march": "smug",
             "disco": "smug", "robot": "neutral", "doze": "sleepy", "air_drums": "happy", "dj": "happy", "golf": "smug",
             "hula": "happy", "rock_baby": "happy", "sob": "sad",
             "lasso": "happy", "jump_rope": "happy", "rawr": "angry", "surf": "happy", "tug": "angry", "climb": "smug",
             "surrender": "scared", "squat": "angry", "penguin": "happy", "cast_spell": "smug", "pat_belly": "happy",
             "jumping_jacks": "happy", "karate_chop": "angry",
             "hammer": "angry", "throw": "happy", "bow_arrow": "smug", "fishing": "happy", "sprinkler": "happy", "drive": "happy", "ride_horse": "happy", "peekaboo": "happy",
             "high_five": "happy", "huff": "angry", "point_self": "surprised", "shimmy": "happy", "lift_weights": "happy", "shoot_hoop": "surprised", "dab": "smug", "headbang": "happy", "gorilla": "angry",
             "stinky": "angry", "hula_hoop": "happy", "shush": "smug", "gossip_lean": "smug", "tightrope": "scared", "ballet": "happy", "macarena": "happy", "itchy": "angry", "air_piano": "happy", "raise_roof": "happy", "superhero": "smug", "pom_poms": "happy", "tennis": "smug",
             "finger_poke": "blush", "belly_laugh": "happy", "loser_l": "smug", "trip": "surprised"}
EXPRESSIONS = {
    "neutral":   dict(eye=[1.0, 1.0], brow=0.0, brow_up=0.0, mouth=[1.0, 1.0]),
    "happy":     dict(eye=[1.05, 0.3], brow=-0.1, brow_up=0.012, mouth=[1.6, 1.6]),
    "surprised": dict(eye=[1.25, 1.3], brow=-0.15, brow_up=0.04, mouth=[0.8, 3.5]),
    "angry":     dict(eye=[1.0, 0.65], brow=0.55, brow_up=-0.01, mouth=[1.4, 0.8]),
    "sad":       dict(eye=[1.0, 0.8], brow=-0.45, brow_up=-0.005, mouth=[0.8, 1.0]),
    "smug":      dict(eye=[1.0, 0.5], brow=-0.15, brow_up=0.015, mouth=[1.5, 1.0]),
    "scared":    dict(eye=[0.8, 1.2], brow=-0.4, brow_up=0.03, mouth=[1.0, 2.0]),
    "wink":      dict(eye=[1.0, 0.5], brow=-0.15, brow_up=0.015, mouth=[1.5, 1.0]),
    "blush":     dict(eye=[1.05, 0.5], brow=-0.3, brow_up=0.01, mouth=[0.9, 1.0]),
    "eyeroll":   dict(eye=[1.0, 0.55], brow=0.2, brow_up=0.0, mouth=[1.2, 0.8]),
    "yawn":      dict(eye=[1.0, 0.12], brow=-0.25, brow_up=0.01, mouth=[0.9, 3.2]),
    "sleepy":    dict(eye=[1.0, 0.08], brow=-0.15, brow_up=0.0, mouth=[0.8, 1.0]),
    "kiss":      dict(eye=[1.0, 0.1], brow=-0.1, brow_up=0.01, mouth=[0.6, 0.8]),
}


def face_extras(p, t, name):
    """What the face shapes can't do alone: the blush grows in; an eye-roll sweeps the eyes up and across and back
    (with a small head tilt) - both start with the shot."""
    if name == "blush":
        p["blush"] = smooth(min(1.0, t / 0.4))
    elif name == "kiss":
        p["blush"] = 0.85 * smooth(min(1.0, t / 0.7))
    elif name == "eyeroll":
        u = min(1.0, max(0.0, (t - 0.15) / 0.9))                  # 0.9 s up, across and back down
        p["eye_up"] = 0.42 * math.sin(math.pi * u)
        p["eye_side"] = 0.25 * math.sin(2 * math.pi * u)
        p["tilt"] = p.get("tilt", 0.0) + 0.12 * math.sin(math.pi * u)
        p["nod"] = p.get("nod", 0.0) - 0.08 * math.sin(math.pi * u)


def apply_expression(p, name):
    ex = EXPRESSIONS.get(name, EXPRESSIONS["neutral"])
    p["expr"] = name
    if p["eye"] == [1.0, 1.0]:
        p["eye"] = list(ex["eye"])
    p["brow"], p["brow_up"], p["mouth"] = ex["brow"], ex["brow_up"], list(ex["mouth"])


# camera -> (its x, y offset from her as in CAMS - which is defined after the pose loop runs -, how much of the way
# her head turns to it)
LENS_LOOK = {"side": ((5.0, -1.5), 0.75), "high": ((0.0, -2.3), 0.0), "dramatic": ((1.2, -1.6), 0.6),
             "low": ((0.8, -2.8), 0.5), "pov": ((0.0, -1.45), 0.0), "face_off": ((3.0, -0.4), 0.0),
             "fisheye": ((0.05, -0.7), 0.6), "dutch": ((0.9, -2.4), 0.6), "worm": ((0.35, -3.2), 0.3),
             "top": ((0.0, -0.55), 0.0)}


def pov_eyes(her):
    """Where the viewer is in a POV shot, when she stands at `her`: whoever speaks, you stay in front of her."""
    return her + Vector((*LENS_LOOK["pov"][0], 0.0)) * TRACKS[PRIMARY]["cam_scale"]


def look_at_lens(p, cam, t, T, off=None):
    """Eye contact on her own lines (a viewer, 2026-12-03: "he also looks at the camera"): from the side or above
    she talked straight ahead, past the lens. Her head (not her body) turns most of the way to the camera, and
    looks up at a high one. The camera's world offset (CAMS) is close enough - a swing round a blocker changes
    it a little. `off`: the camera's real offset, when it doesn't stand in front of this speaker (POV: in front of her)."""
    if cam not in LENS_LOOK:
        return
    cam_off, share = LENS_LOOK[cam]
    off = cam_off if off is None else off
    e = smooth(min(1.0, t / 0.35))          # the springs (Smoother) ease it back on the next shot
    rel = (math.atan2(off[0], -off[1]) - p["yaw"] + math.pi) % (2 * math.pi) - math.pi     # > 0: on her left
    head = max(-0.85, min(0.85, rel * share))
    p["turn"] += head * e
    p["eye_side"] = p.get("eye_side", 0.0) + max(-EYE_MAX, min(EYE_MAX, rel - head)) * e
    if cam == "high":
        p["nod"] -= 0.35 * e                     # chin up to the camera above her (nod > 0 = down)
    elif cam == "pov":
        p["nod"] += 0.22 * e                     # she looks down at you
    elif cam == "fisheye":
        p["nod"] -= 0.18 * e                     # chin up a little to the lens just above her eyes
    elif cam == "top":
        p["nod"] -= 0.5 * e                      # she looks right up at the camera above her
    elif cam == "worm":
        p["nod"] += 0.25 * e                     # and down at the one on the floor


VOWEL_SHAPE = {"a": "A", "e": "E", "i": "I", "y": "I", "o": "O", "u": "U", "w": "U"}
CLOSED = set("mbp")                       # lips together


def mouth_at(words, talk_t, loud=None):
    """(open 0-1, vowel shape, "M" = lips together): how far is the voice's own loudness (`loud`, the shot's "mouth", see
    run_episode.mouth_track; without it a steady flap), the shape and m / b / p come from the word being said
    (`words`, word_spans). The word times alone are too rough: her mouth stayed shut through half of the speech."""
    amt = loud[min(round(talk_t * 30), len(loud) - 1)] / 100 if loud else abs(math.sin(talk_t * 13))
    said = [w for w in words or () if w[0] <= talk_t]
    if not said:
        return amt, None
    s0, s1, w = said[-1]
    letters = [c for c in unicodedata.normalize("NFKD", w.lower()) if c.isalpha()] or ["a"]
    i = min(len(letters) - 1, int((talk_t - s0) / max(s1 - s0, 1e-3) * len(letters)))
    if letters[i] in CLOSED and talk_t < s1:
        return 0.0, "M"
    near = letters[i:] + letters[:i][::-1]             # a consonant: the next vowel's shape, else the last one's
    return amt, next((VOWEL_SHAPE[c] for c in near if c in VOWEL_SHAPE), None)


def word_spans(shot):
    """The shot's words as (start, end, word), seconds from when its talking starts: a word lasts until the
    next one, at most as long as its letters take to say (so a pause between words closes the mouth)."""
    wt, words = shot.get("word_t"), str(shot.get("line") or "").split()
    if not wt or len(wt) != len(words):
        return None
    out = []
    for i, (s0, w) in enumerate(zip(wt, words)):
        nxt = wt[i + 1] if i + 1 < len(wt) else s0 + 0.6
        out.append((s0, min(nxt, s0 + 0.12 + 0.075 * len(w)), w))
    return out


STRESS_SKIP = {"about", "because", "really", "there", "their", "these", "those", "which", "would", "could",
               "should", "that's", "what's", "you're", "there's", "they're", "never"}
_STRESS = {}


def stress_beats(words):
    """When the words she leans on start: the line's longest word, plus words of 6+ letters, numbers and words in
    CAPITALS - at least 0.6 s apart (people nod, lift their brows and move a hand on those, not on a steady beat)."""
    key = id(words)
    if key not in _STRESS:
        def plain(w):
            return "".join(c for c in w if c.isalnum() or c == "'")
        scored = []
        for s0, s1, w in words:
            a = plain(w)
            if not a or a.lower() in STRESS_SKIP:
                continue
            big = len(a) >= 6 or any(c.isdigit() for c in a) or (len(a) >= 2 and a.isupper())
            scored.append((s0, len(a), big))
        longest = max(scored, key=lambda x: x[1])[0] if scored else None
        out = []
        for s0, n, big in scored:
            if (big or s0 == longest) and (not out or s0 - out[-1] >= 0.6):
                out.append(s0)
        _STRESS[key] = (words, out)                   # the list kept alive, so its id is never reused
    return _STRESS[key][1]


def beat_at(beats, talk_t, delay=-0.08):
    """0..1 pulse over 0.3 s on each beat (the head and hand move just before the word lands)."""
    best = 0.0
    for b in beats:
        x = talk_t - b - delay
        if 0.0 <= x < 0.3:
            best = max(best, math.sin(math.pi * x / 0.3))
    return best


EYE_MAX = 0.3                     # radians the eyes turn in their sockets at most (past it the whites show)


def glances(p, tg, seed, talking):
    """The eyes jump to a new spot every second or so and hold (real eyes never drift or stare dead still): small
    jumps round the face she looks at, now and then a bigger glance away - fewer while she talks to you."""
    period = 1.15
    n = math.floor(tg / period)
    best = None
    for b in (n - 1, n):                              # the newest jump before now
        r = random.Random(f"{seed}|{b}")
        at = b * period + 0.9 * r.random()
        if at <= tg:
            best = (at, r)
    if best is None:
        return
    at, r = best
    away = r.random() < (0.12 if talking else 0.25)
    side = (r.random() - 0.5) * (0.36 if away else 0.12)
    up = (r.random() - 0.55) * (0.14 if away else 0.05)
    e = smooth(min(1.0, (tg - at) / 0.05))             # a jump takes ~50 ms
    p["eye_side"] = p.get("eye_side", 0.0) + side * e
    p["eye_up"] = p.get("eye_up", 0.0) + up * e


def look_toward(p, rel, head_share=0.4):
    """Head part of the way, eyes the rest, towards something `rel` radians round from where the body faces
    (> 0 = on their left): a listener looks at whoever is talking."""
    head = max(-0.6, min(0.6, rel * head_share))
    p["turn"] += head
    p["eye_side"] = p.get("eye_side", 0.0) + max(-EYE_MAX, min(EYE_MAX, rel - head))


def look_at_game(p, shots, i, t):
    """Shot i's "glance" (radians her head turns, > 0 = to the left of the picture; gameplay: the game is there), head
    and eyes only. Eased from the shot before's: her camera never cuts, a jump or a dip between two shots would show."""
    g = lerp(shots[i - 1].get("glance", 0.0) if i else 0.0, shots[i].get("glance", 0.0), smooth(min(1.0, t / 0.35)))
    if g:
        p["turn"] -= g
        p["eye_side"] = p.get("eye_side", 0.0) - max(-EYE_MAX, min(EYE_MAX, g))


def rel_angle(p, frm, to):
    """How far round `to` (x, y) is from where someone at `frm` faces (p["yaw"]; yaw 0 faces -y), > 0 = their left."""
    return (math.atan2(to[0] - frm[0], -(to[1] - frm[1])) - p["yaw"] + math.pi) % (2 * math.pi) - math.pi


def listening(p, talk_t, words, seed):
    """Someone else is talking: a small nod on some of the words the speaker leans on (a listener's "mm-hm")."""
    if not words:
        return
    for i, b in enumerate(stress_beats(words)):
        if random.Random(f"{seed}|{i}").random() < 0.45:
            x = talk_t - b - 0.25                     # a beat after the word
            if 0.0 <= x < 0.45:
                p["nod"] += 0.07 * math.sin(math.pi * x / 0.45)


WINDUP_S = 0.22                   # the little pull the other way before a gesture
NO_WINDUP = {"jump", "idle", "listen", "turn", "trip"}     # jump crouches by itself; nobody winds up to trip


def windup(p, t, s):
    """Anticipation: a gesture starts with a small move the opposite way (an arm dips before it rises, the body
    leans back before it throws), then the gesture itself. Only at the start of a line's gesture, only when its
    arms really move."""
    if t >= WINDUP_S or s.get("_t0", 0.0) or s["anim"] in NO_WINDUP or s["anim"] in MOVE_ANIMS:
        return
    d = s.get("_wind")
    if d is None:
        probe, base = default_pose(), default_pose()
        probe["loc"], probe["yaw"] = s["p0"].copy(), s.get("y0", 0.0)
        try:
            ANIMS[s["anim"]](probe, 0.4, s.get("_T", s["n"] / FPS), s)
        except Exception:
            probe = base
        chans = ("armL", "armR", "raiseL", "raiseR", "elbowL", "elbowR", "lean", "nod")
        d = {c: probe[c] - base[c] for c in chans}
        if max(abs(d[c]) for c in chans[:6]) < 0.35:
            d = {}
        s["_wind"] = d
    k = 0.22 * math.sin(math.pi * t / WINDUP_S)
    for c, v in d.items():
        p[c] -= k * v


def secondary(p, tg, talk_t, words=None, loud=None):
    """Always-on life: breathing, ear flicks, blinking, lip flap - and small hand/head gestures on the
    rhythm of speech when she's standing calmly. `words` (word_spans), `loud` (the shot's "mouth") = the
    mouth follows the real words and their sound."""
    br = math.sin(tg * 2.3)
    p["bob"] += 0.004 * br
    p["lean"] -= 0.012 * br                     # chest rises as she breathes in
    p["earL"] -= 0.35 * max(0.0, math.sin(tg * 1.9)) ** 40
    p["earR"] -= 0.35 * max(0.0, math.sin(tg * 1.3 + 1.0)) ** 40
    p["blink"] = blinking(tg)
    if p["eye"][1] > 0.5 and p["blink"]:
        p["eye"][1] *= 0.1
    p["talking"] = talk_t is not None
    if talk_t is not None:
        ph = p.get("gesture_ph", 0.0)                           # per line: the hands never repeat the last line
        p["talk_amt"], p["viseme"] = mouth_at(words, talk_t, loud)
        if words:
            beat = beat_at(stress_beats(words), talk_t)         # on the words she leans on
            p["brow_lift"] = 0.55 * beat
            p["nod"] += 0.02 * math.sin(talk_t * 7) + 0.09 * beat
        else:
            beat = max(0.0, wob(talk_t, 3.1, 0.4 + ph)) ** 1.5  # no word times: a steady emphasis rhythm
            p["nod"] += 0.03 * math.sin(talk_t * 7) + 0.06 * beat
        p["mouth"][1] = min(p["mouth"][1], 1.2) * (1.0 + 2.2 * p["talk_amt"])     # (the plain body's mouth)
        p["tilt"] += 0.04 * wob(talk_t, 1.7, 2.0)
        if p.get("calm") and not p.get("desk_rest"):
            s = p.get("gesture_side", "R")
            o = "L" if s == "R" else "R"
            k = p.get("gesture_scale", 1.0)         # selfie: the lens is an arm's length away - small gestures
            g = (0.5 + 0.5 * wob(talk_t, 1.3, 1.0 + ph)) * k
            p["elbow" + s] += 0.9 * g + 0.45 * beat * k
            p["arm" + s] -= 0.45 * g + 0.18 * beat * k
            p["raise" + s] += 0.12 * g
            if not p.get("phone_arm"):              # the hand holding the phone stays still
                p["elbow" + o] += 0.25 * max(0.0, wob(talk_t, 0.9, 3.0 + ph))
                p["arm" + o] -= 0.12 * max(0.0, wob(talk_t, 0.9, 3.0 + ph))


def line_hands(p, seg):
    """Which hand talks on this line, how big and on what rhythm - one choice per script line (it used to swap
    hands at every beat's cut, and every line moved the same way)."""
    v = vary(seg)
    p.setdefault("gesture_side", seg.get("_hand") or ("R" if v[0] < 0.5 else "L"))
    p.setdefault("gesture_scale", 0.75 + 0.45 * v[1])
    p["gesture_ph"] = math.tau * v[2]


def write_pose(R, p, fr):
    def k(o, path):
        o.keyframe_insert(data_path=path, frame=fr)
    R.root.location = root_at(p)
    R.root.rotation_euler = (p.get("pitch", 0.0), p.get("roll", 0.0), p["yaw"])
    k(R.root, "location"); k(R.root, "rotation_euler")
    write_shadow(R.shadow, lying_shadow(p), fr)
    # legs without knees: in the dance they lean so the shoes stay put, and never sink
    roll = p["flat_feet"] * math.asin(clamp(p["shift"] / HIP_Z, -0.5, 0.5))
    p["bob"] = lerp(p["bob"], max(0.0, p["bob"]), p["flat_feet"])
    R.hips.location = (p.get("shift", 0.0), 0, HIP_Z + p["bob"]); k(R.hips, "location")
    R.torso.rotation_euler = (p["lean"], p["sway"], p["twist"]); k(R.torso, "rotation_euler")
    R.legs[0].rotation_euler = (p["legL"], roll, 0); R.legs[1].rotation_euler = (p["legR"], roll, 0)
    R.arms[0].rotation_euler = (p["armL"], -p["raiseL"], 0); R.arms[1].rotation_euler = (p["armR"], p["raiseR"], 0)
    for o in R.legs + R.arms:
        k(o, "rotation_euler")
    R.neck.rotation_euler = (p["nod"], p["tilt"], p["turn"]); k(R.neck, "rotation_euler")
    if R.ears:
        R.ears[0].rotation_euler = (-p["earL"], p["ear_spread"], 0)
        R.ears[1].rotation_euler = (-p["earR"], -p["ear_spread"], 0)
    for o in R.ears:
        k(o, "rotation_euler")
    tg = (fr - 1) / FPS
    base = [-1.1 + 0.6 * p["tail_lift"], 0.5, 0.4]
    for i, o in enumerate(R.tail):
        o.rotation_euler = (base[i], (0.3 + p["tail_sway"]) * math.sin(tg * 2.4 * p["tail_speed"] + i * 0.8), 0)
        k(o, "rotation_euler")
    for o in R.eyes:
        o.scale = (p["eye"][0], 1, p["eye"][1]); k(o, "scale")
    R.mouth.scale = (p["mouth"][0], 1, p["mouth"][1]); k(R.mouth, "scale")
    for i, o in enumerate(R.brows):
        o.rotation_euler = (0, -p["brow"] if i == 0 else p["brow"], 0)
        o.location.z = R.brow_z + p["brow_up"]
        k(o, "rotation_euler"); k(o, "location")


# --------------------------------------------------------------------------- walking round furniture
WALK_MARGIN = 0.55      # half her body width plus a little room (metres)


BUILTIN_OBST = {   # hand-built sets (set_cafe / set_park): their furniture as circles (x, y, radius)
    "cafe": [(1.6, 3.4, 0.55), (2.5, 3.4, 0.55), (3.4, 3.4, 0.55),               # the counter
             (-3.0, 1.5, 0.85), (-4.0, -3.5, 0.85), (4.5, -2.5, 0.85)],          # tables with their stools
    "park": [(2.8, 3.1, 0.5), (-3.2, 4.8, 0.45), (5.5, 6.0, 2.0)],               # bench, hero tree, pond
}


def _obstacles():
    """Footprints (x, y, radius) of the set's floor props. Things up high (lamps, posters) don't count."""
    if EP.get("set") in BUILTIN_OBST and not EP.get("set_recipe"):
        # the park's random trees too (leaves from 1 m up, up to 1.6 m wide: a side camera ended up inside one)
        return list(BUILTIN_OBST[EP["set"]]) + (PARK_TREES if EP["set"] == "park" else [])
    recipe = EP.get("set_recipe") or {}
    custom = recipe.get("custom_props") or {}
    try:
        import setgen
        table = setgen.PROPS
    except Exception:
        table = {}
    # a Source map's walls at body height, as a chain of circles (pipeline/bsp_convert.py wall_obstacles)
    out = [tuple(float(v) for v in o[:3]) for o in ((recipe.get("map") or {}).get("obstacles") or [])]
    for p in recipe.get("props") or []:
        kind = p.get("kind", "")
        if float(p.get("z") or 0) > 1.0 or not p.get("pos"):
            continue
        d = custom.get(kind) or {}
        r = float(d.get("radius") or 0) or float(table.get(d.get("kind") or kind, 0.0) or 0.0)
        k = float(p.get("scale") or 1.0)
        h = float(d.get("height") or 0) * k
        r *= min(1.0, k)                    # a 15 m skyline as a souvenir on her shelf pushed her out of the room (2027-01-01); a
        #                                     made-bigger train keeps its own: one circle round all its length cleared the platform
        if d and 0 < h < FLAT_H:            # a rug / mat: walked on, never in the way (2026-12-05)
            continue
        if r > 0:
            out.append((float(p["pos"][0]), float(p["pos"][1]), r))
            if h:
                OBST_H[out[-1]] = h
            if h >= TALL_H and not d.get("parts") == [] and not kind.startswith("base_"):
                TALL_PROPS.add(out[-1])
            if kind.startswith("st_theatre_seat_"):
                AUDIENCE.add(out[-1])
    return out


# floor props this tall block a camera like a tree does: beside the lens or anywhere in the frame's width, not only
# on the line to her (production zz_test_fire_ghost: a 1.5 m floor lamp filled half of the ghost's close-ups)
TALL_H = 1.2
TALL_PROPS = set()
AUDIENCE = set()               # the Theatre Stage's seats: a camera higher than OVER_SEATS looks over them
OVER_SEATS = 1.3
FLAT_H = 0.08                  # flatter floor things (rugs) don't count as obstacles
OBST_H = {}                    # (x, y, r) -> height, where known
LENS_H = 0.5                   # a prop this tall right in front of the lens fills the frame (a guitar by a side camera)
LENS_GAP = 0.4
LENS_NEAR = 1.8                # ...or this near the lens inside the frame's width (~0.25 x distance each side)
OBST = _obstacles()


def _room():
    """(x0, x1, y0, y1) she can stand in between the walls of an indoor room, or None (outdoors, a game map)."""
    rec = EP.get("set_recipe") or {}
    if not rec.get("indoor") or rec.get("map"):
        return None
    w, d = (float(v) / 2 for v in rec.get("room") or (14.0, 12.0))
    return -w + WALL_GAP, w - WALL_GAP, -d - 1.0 + WALL_GAP, d - WALL_GAP         # (the front wall: blender_sets.dollhouse_walls)


WALL_GAP = 0.3
ROOM = _room()


def _clear_of(q, pad=WALK_MARGIN):
    """Push a point out of any prop it sits in (a mark inside a table would walk her through it), never out of the room."""
    x, y = q
    inside = ROOM and ROOM[0] <= x <= ROOM[1] and ROOM[2] <= y <= ROOM[3]
    for _ in range(3):
        moved = False
        for ox, oy, r in OBST:
            need = r + pad
            d = math.hypot(x - ox, y - oy)
            if d < need:
                if d < 1e-6:
                    x, y = ox, oy - need
                else:
                    x, y = ox + (x - ox) / d * need, oy + (y - oy) / d * need
                moved = True
        if inside:
            x, y = min(max(x, ROOM[0]), ROOM[1]), min(max(y, ROOM[2]), ROOM[3])
        if not moved:
            break
    return (x, y)


def _blocked(a, b):
    """The prop (x, y, needed clearance) a straight walk a -> b runs into first, or None."""
    ax, ay = a
    dx, dy = b[0] - ax, b[1] - ay
    L2 = dx * dx + dy * dy
    best = None
    for ox, oy, r in OBST:
        need = r + WALK_MARGIN
        t = 0.0 if L2 < 1e-9 else max(0.0, min(1.0, ((ox - ax) * dx + (oy - ay) * dy) / L2))
        if math.hypot(ax + t * dx - ox, ay + t * dy - oy) < need - 1e-3 and (best is None or t < best[0]):
            best = (t, (ox, oy, need))
    return best[1] if best else None


def _route(a, b, depth=0):
    """Points to walk through from a to b, going round furniture on whichever side is shorter. Returns [a, ..., b]."""
    hit = _blocked(a, b) if depth < 4 else None
    if hit is None:
        return [a, b]
    ox, oy, need = hit
    dx, dy = b[0] - a[0], b[1] - a[1]
    L = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / L, dx / L
    best = None
    for s in (1, -1):
        w = (ox + s * nx * (need + 0.1), oy + s * ny * (need + 0.1))
        if ROOM and not (ROOM[0] <= w[0] <= ROOM[1] and ROOM[2] <= w[1] <= ROOM[3]):
            continue                        # (behind a wall: the other way round, or straight on)
        r1 = _route(a, w, depth + 1)
        r = r1 + _route(w, b, depth + 1)[1:]
        plen = sum(math.hypot(r[i + 1][0] - r[i][0], r[i + 1][1] - r[i][1]) for i in range(len(r) - 1))
        if best is None or plen < best[0]:
            best = (plen, r)
    return best[1] if best else [a, b]


def _pieces(anim, n, p0, p1, yaw, y1):
    """A move split into legs round furniture: [(frames, from, to, yaw_in, yaw_out)]. Anything else: one piece."""
    whole = [(n, p0, p1, yaw, y1)]
    if anim not in MOVE_ANIMS or OBST == []:
        return whole
    legs = _route((p0.x, p0.y), (p1.x, p1.y))
    if len(legs) < 3:
        return whole
    pts = [Vector((x, y, 0.0)) for x, y in legs]
    pts[0], pts[-1] = p0.copy(), p1.copy()
    lens = [(pts[i + 1] - pts[i]).length for i in range(len(pts) - 1)]
    tot = sum(lens) or 1.0
    cuts = [0] + [round(n * sum(lens[:i + 1]) / tot) for i in range(len(lens))]
    cuts[-1] = n
    cnts = [cuts[i + 1] - cuts[i] for i in range(len(lens))]
    if min(cnts) < 1:
        return whole
    out, cur = [], yaw
    for i, cnt in enumerate(cnts):
        w1 = y1 if i == len(cnts) - 1 else math.atan2(pts[i + 1].x - pts[i].x, -(pts[i + 1].y - pts[i].y))
        out.append((cnt, pts[i], pts[i + 1], cur, w1))
        cur = w1
    return out


def resolve_pos(v, cur):
    if v is None:
        return cur.copy()
    if isinstance(v, str):
        if v not in MARKS:
            raise SystemExit(f"Unknown mark '{v}'. Marks in this set: {', '.join(MARKS)}")
        return Vector((*(MARKS[v] if v == "visual" else _clear_of(MARKS[v])), 0))      # (visuals.stand_by looked at the real footprints)
    return Vector((v[0], v[1], 0))


BUILTIN_THINGS = {   # hand-built sets: where the named things really are (marks are spots in front of them)
    "cafe": {"machine": (3.4, 3.5), "espresso": (3.4, 3.5), "counter": (2.5, 3.4), "table": (-3.0, 1.5),
             "door": (-6.95, -2.0), "window": (-2.5, 5.98)},
    "park": {"bench": (2.8, 3.1), "tree": (-3.2, 4.8), "pond": (5.5, 6.0)},
}


def point_target(name, pos):
    """Where "point at <name>" aims (x, y), or None: the named thing itself (a hand-built set's furniture, else the
    generated set's nearest prop of that kind), else the mark of that name. `name` can also be [x, y]."""
    if name is None:
        return None
    if isinstance(name, (list, tuple)):
        return Vector((float(name[0]), float(name[1]), 0.0))
    name = str(name)
    if EP.get("set") in BUILTIN_THINGS and not EP.get("set_recipe") and name in BUILTIN_THINGS[EP["set"]]:
        return Vector((*BUILTIN_THINGS[EP["set"]][name], 0.0))
    found = []
    for pr in (EP.get("set_recipe") or {}).get("props") or []:
        kind = str(pr.get("kind", ""))
        if pr.get("pos") and name in (kind, kind.replace("_pc", ""), kind[4:] if kind.startswith("imp_") else None):
            found.append(Vector((float(pr["pos"][0]), float(pr["pos"][1]), 0.0)))
    if found:
        return min(found, key=lambda v: (v - pos).length)
    if name in MARKS:
        return Vector((*MARKS[name], 0.0))
    return None


def yaw_for(face, pos, cur):
    if face is None:
        return cur
    named = {"camera": 0.0, "front": 0.0, "left": -math.pi / 2, "right": math.pi / 2,
             "away": math.pi, "back": math.pi}
    if face in named:
        return named[face]
    d = resolve_pos(face, pos) - pos
    return math.atan2(d.x, -d.y) if d.length > 1e-3 else cur


# Every main character gets a track: the same shots, each one played by its speaker (shot "speaker", default: the
# episode's character) while the others listen. All tracks share the shot lengths, so frames line up.
PRIMARY = "main"
CO_STARS = EP.get("co_stars") or []      # other main characters, resolved by run_episode (id, name, model, camera_scale...)
SPEAKER_POS = {}                          # shot index -> {character id: where the speaker stands when the shot starts}
shot_info = []


def speaker_of(shot):
    return shot.get("speaker") or PRIMARY


# Walk and talk (2026-12-03, from a reference Reel of two characters strolling towards the camera): a shot with
# "stroll" is a walk towards the camera at an easy pace, for everyone in it - she and every co-star a step to her
# side. Each stroll shot starts from the same spot (a jump cut, like an edit of one long walk), so the walk never
# runs out of set. A shot whose action is something else (surprised, a wave...) stops there for it.
STROLL_SPEED = 0.8                     # metres a second
STROLL_WALK = {"idle", "nod", "think", "shake_head", "look_around", "laugh", "turn"}
STROLL_HOME = {}                       # "main" -> where her strolls start (her spot at the first stroll shot)
STROLL_SIDE = {}                       # co-star id -> -1 / 1: which side of her they walk on
# A hug (shot "hug": who; the user, 2026-12-03): the other one comes to her screen-right side, HUG_GAP apart, and
# both turn three-quarters to each other (HUG_YAW: square-on hid both faces from the front camera) with the "hug"
# animation. Co-stars here (build_track); cast people in blender_cast (event "hug"). No partner = she hugs the camera.
HUG_GAP, HUG_YAW = 0.3, 1.15


def hug_spot(her_at):
    return Vector((*_clear_of((her_at.x + HUG_GAP, her_at.y + 0.08)), 0.0))


# the seat of a couch shot (shot "seat"): the set's nearest sofa / couch / bed / bench..., else the floor where she is
SEAT_H = {"sofa": 0.58, "couch": 0.58, "loveseat": 0.58, "settee": 0.58, "bed": 0.6, "futon": 0.3, "bench": 0.55,
          "armchair": 0.5, "chair": 0.48, "stool": 0.6, "throne": 0.55, "swing": 0.55}
BUILTIN_SEAT = {"sofa": 0.58, "bed": 0.6, "bench": 0.55}      # blender_sets' own props (x scale)
SEAT_HALF = {"sofa": 0.9, "couch": 0.9, "loveseat": 0.7, "settee": 0.8, "bed": 0.9, "futon": 0.8, "bench": 0.9}
SEAT_SLOT, KISS_SLOT = 0.31, 0.2                  # each one this far from the middle (side by side / kissing)
CUDDLE_SLOT = 0.25                                # ... snuggled up (an arm round them, leaning on them)
SEAT_AWAY = 0.35                                  # cos of a seat's turn from the camera side past which she turns
SEAT_FRONT = 0.05                                 # hips this far in front of the seat's middle
LAP_UP, LAP_FWD, LAP_TURN, LAP_SIDE = 0.15, 0.2, 0.9, 0.17   # on someone's lap: higher, forward, sideways
SEATS = {}                                        # shot index -> (centre, yaw, height, half width)
NOT_SEAT = {"cat", "dog", "pet", "flower", "sea", "river", "doll", "dollhouse", "bird", "hamster", "toy", "mini",
            "high", "baby", "bunk", "car", "side", "lab", "judge", "greenhouse"}    # "cat_bed" was her bed in a storyboard (2026-12-06)
SEAT_ORDER = [PRIMARY] + [c["id"] for c in CO_STARS]
SWIVEL = {}                                       # shot index -> (seat prop's root object name, its yaw, its own yaw)


def seat_root(c):
    """The set prop seat at c: (its root object's name - blender_sets names it kind + index - and its yaw), or None."""
    for i, pr in enumerate((EP.get("set_recipe") or {}).get("props") or []):
        pos = pr.get("pos") or ()
        if len(pos) >= 2 and abs(float(pos[0]) - c.x) < 1e-6 and abs(float(pos[1]) - c.y) < 1e-6:
            return f"{pr['kind']}{i}", float(pr.get("rot", 0.0) or 0.0)
    return None


def swivel_seats():
    """Seats turned round for a sit (SWIVEL): keyed to that yaw over each such shot, their own yaw outside it."""
    for si, (name, yw, own) in sorted(SWIVEL.items()):
        o = bpy.data.objects.get(name)
        if o is None or si >= len(shot_info):
            continue
        f0, f1 = shot_info[si]["f0"], shot_info[si]["f0"] + shot_info[si]["n"] - 1
        keys = [(f0, yw), (f1, yw)]
        if (SWIVEL.get(si - 1) or ("",))[0] != name:   # the shot before / after sits on it too: no turn back between
            keys.append((f0 - 1, own))
        if (SWIVEL.get(si + 1) or ("",))[0] != name:
            keys.append((f1 + 1, own))
        for fr, z in keys:
            if fr < 1:
                continue
            o.rotation_euler.z = z
            o.keyframe_insert("rotation_euler", index=2, frame=fr)
        print(f"[build] shot {si + 1}: the {name} turned round to face the room for her to sit on", flush=True)


def seat_top(d, scale=1.0):
    """Height of a made / stock prop's seat or mattress: the highest top, under 1.1 m, of the parts over its middle
    (a hospital bed's mattress is at 0.77 m - she lay at the usual 0.6 m, inside it, 2026-12-08) or a quarter of its
    width to either side (a couch's two cushions leave a gap at the middle: the base under it was taken for the seat
    and everyone sat 13 cm down inside the cushions, 2026-12-15). None = no parts."""
    parts = [p for p in (d or {}).get("parts") or [] if not any(abs(float(r)) > 0.05 for r in p.get("rot") or [])]
    w = max((abs(float(p["pos"][0])) + float(p["size"][0]) / 2 for p in parts), default=0.0)
    xs = (0.0, -w / 2, w / 2)
    tops = [float(p["pos"][2]) + float(p["size"][2]) / 2 for p in parts
            if any(abs(float(p["pos"][0]) - x) <= float(p["size"][0]) / 2 for x in xs)
            and abs(float(p["pos"][1])) <= float(p["size"][1]) / 2]
    tops = [h for h in tops if 0.1 < h < 1.1]
    return max(tops) * scale if tops else None


KNEE_PAST = 0.24          # hips at most this far behind a seat's front edge: the knees ~10 cm over it, heels clear


def seat_edge(d, scale=1.0):
    """How far a made / stock seat's front edge (local -y) is from its middle: the furthest front of the seat and
    the parts under it (an armchair's base reaches past its cushion). None = not known (built-in, imported seats)."""
    parts = [p for p in (d or {}).get("parts") or [] if not any(abs(float(r)) > 0.05 for r in p.get("rot") or [])]
    top = seat_top(d)
    if top is None:
        return None
    w = max((abs(float(p["pos"][0])) + float(p["size"][0]) / 2 for p in parts), default=0.0)
    fronts = [float(p["size"][1]) / 2 - float(p["pos"][1]) for p in parts
              if top - 0.15 <= float(p["pos"][2]) + float(p["size"][2]) / 2 <= top + 1e-6   # not a throne's platform
              and any(abs(float(p["pos"][0]) - x) <= float(p["size"][0]) / 2 for x in (0.0, -w / 2, w / 2))
              and abs(float(p["pos"][1])) <= float(p["size"][1]) / 2]
    return max(fronts) * scale if fronts else None


def seat_fwd(st):
    """How far in front of a seat's middle the hips go: SEAT_FRONT, or further on a deep seat (an armchair's front
    went through her shins, 2026-12-15)."""
    edge = st[4] if len(st) > 4 else None
    return max(SEAT_FRONT, edge - KNEE_PAST) if edge else SEAT_FRONT


def seat_place(kind, near, only=None, facing=False):
    """(centre, yaw, seat height, half its width) of the seat nearest `near`: a set prop whose name has a seat
    word ("sofa", "imp_pink_couch", "comfy_bed_pc", "st_office_chair__blue"), the asked-for word first. None of them:
    the floor where she is - or None with `only` (just those words: a sit / lie down shot's "on")."""
    words = list(only) if only else ["chair"] if kind == "desk" else [w for w in [str(kind or "")] + list(SEAT_H) if w in SEAT_H]
    if not EP.get("set_recipe") and EP.get("set") in BUILTIN_THINGS:     # the built-in park's bench
        for w in words:
            if w in BUILTIN_THINGS[EP["set"]] and w in BUILTIN_SEAT:
                return (Vector((*BUILTIN_THINGS[EP["set"]][w], 0.0)), 0.0, BUILTIN_SEAT[w], SEAT_HALF.get(w, 0.45))
    best = None
    for pr in (EP.get("set_recipe") or {}).get("props") or []:
        k = str(pr.get("kind", "")).split("__")[0]
        parts = k.replace("imp_", "").replace("_pc", "").split("_")
        if NOT_SEAT & set(parts):
            continue                                 # a cat bed, a flower bed, a doll's chair: not for her
        w = next((w for w in words if w in parts), None)
        if not w or not pr.get("pos"):
            continue
        if facing and math.cos(float(pr.get("rot", 0.0) or 0.0)) < SEAT_AWAY:
            continue                                 # turned to a wall / desk: no camera can see her face there
        c = Vector((float(pr["pos"][0]), float(pr["pos"][1]), 0.0))
        rank = (words.index(w), (c - near).length)
        if best is None or rank < best[0]:
            sc = float(pr.get("scale", 1.0) or 1.0)
            d_ = ((EP.get("set_recipe") or {}).get("custom_props") or {}).get(pr.get("kind"))
            h = (BUILTIN_SEAT[k] * sc if k in BUILTIN_SEAT else seat_top(d_, sc) or SEAT_H.get(w, LIE_ON.get(w, 0.45)))
            best = (rank, (c, float(pr.get("rot", 0.0) or 0.0), h + float(pr.get("z", 0.0) or 0.0),
                           SEAT_HALF.get(w, 0.45) * (sc if k in BUILTIN_SEAT else 1.0),
                           None if k in BUILTIN_SEAT else seat_edge(d_, sc)))
    if best:
        return best[1]
    return None if only or kind == "desk" else (near.copy(), 0.0, 0.0, 1.0)     # (no chair: no desk seat)


def seat_act(who, si, shot, speaks, acts, pos):
    """A couch shot (shot "seat"): where `who` sits and what they do there. Returns (act, spot) or None."""
    desk = shot["seat"] == "desk"
    if who not in SEAT_ORDER or desk and who != PRIMARY:      # her chair at the desk is hers: the others stand
        return None
    if si not in SEATS:
        prev = SEATS.get(si - 1)
        st = prev if prev and SHOTS[si - 1].get("seat") == shot.get("seat") else seat_place(shot["seat"], pos)
        if st is None:
            return None                      # a desk shot where there's no chair: she stands as usual
        SEATS[si] = st
    c, yaw0, h, half = SEATS[si][:4]
    side_v = Vector((math.cos(yaw0), math.sin(yaw0), 0.0))      # her left when she faces out from the seat
    front_v = Vector((math.sin(yaw0), -math.cos(yaw0), 0.0))
    order = [PRIMARY] if desk else [w for w in SEAT_ORDER if entrance(shot, w) != "away" and not stands_in(si, w)]
    n, i = len(order), order.index(who)
    kiss = shot.get("kiss")
    touch = shot.get("touch") or {}
    gap = (KISS_SLOT if kiss else CUDDLE_SLOT if touch.get("do") in ("cuddle", "arm_around", "lap_sit", "poke", "pat")
           else min(SEAT_SLOT, half / max(1, n)))
    slot = lambda j: c + side_v * ((j - (n - 1) / 2) * 2 * gap) + front_v * seat_fwd(SEATS[si])
    spot = slot(i)
    talker = speaker_of(shot)
    partner = (kiss if kiss and kiss != who else talker if kiss else
               touch.get("to") if touch.get("by") == who else touch.get("by") if touch.get("to") == who else
               shot.get("talk_to") if speaks and shot.get("talk_to") in order else None)
    if partner not in order or partner == who:
        partner = order[1] if i == 0 and n > 1 else order[0] if n > 1 else None
    side = None if partner is None else (1 if order.index(partner) > i else -1)
    look = 0.0
    if not speaks and talker in order and talker != who:
        look = 0.55 * (1 if order.index(talker) > i else -1)
    elif speaks and shot.get("talk_to") in order and side is not None:
        look = 0.3 * side
    a = {"_seat": h, "_yaw": yaw0, "_side": side, "_look": look, **({"_desk": True} if desk else {})}
    if kiss and who in (kiss, talker):
        a.update(anim="kiss", expression="kiss", _look=0.0)
    elif touch.get("by") == who and side is not None:
        do = touch.get("do", "cuddle")
        a.update(anim="pat_head" if do == "pat" else do, _do=do, _look=0.0)
        if do == "lap_sit":
            # on their near knee (straight in front of them hid them completely)
            spot = slot(order.index(partner)) + front_v * LAP_FWD - side_v * (side * LAP_SIDE)
            a["_seat"] = h + LAP_UP
            a["_yaw"] = yaw0 - side * LAP_TURN    # sideways across their knees, legs off to the far side
    elif touch.get("to") == who and side is not None:
        a.update(anim="touched", _do=touch.get("do"), _look=0.0,
                 expression={"poke": "blush", "lap_sit": "blush", "arm_around": "blush"}.get(touch.get("do"), "happy"))
    else:
        base = (acts[0].get("anim", "idle") if speaks and acts else shot.get("listen", "idle")) or "idle"
        if base in MOVE_ANIMS or base in ("sit", "lie_down", "kneel", "kneel_place", "jump", "spin", "dance",
                                          "trip", "fall", "float", "float_up", "land", "bow", "hug", "hug_you"):
            base = "idle"
        a["anim"] = base
        for k in ("at", "times"):
            if speaks and acts and k in acts[0]:
                a[k] = acts[0][k]
    return a, spot


CAMS = {
    #            offset from character       aim     lens
    "wide":     ((0.0, -6.0, 2.3),           "body", 28),
    "medium":   ((0.0, -4.0, 1.8),           "body", 30),
    "closeup":  ((0.0, -2.0, 1.55),          "head", 40),
    # waist up, her face in the top third: the talking shot of the reference Reels (the user's pick, 2026-12-07)
    "waist":    ((0.0, -2.15, 1.5),          "chest", 35),
    "side":     ((5.0, -1.5, 1.6),           "body", 30),
    "low":      ((0.8, -2.8, 0.75),          "head", 22),     # (worm too: as low as the limit lets it, blender_hems)
    "high":     ((0.0, -2.3, 4.3),           "body", 28),     # was 6.7 m away: two specks in the snow (2026-12-05)
    "dramatic": ((1.2, -1.6, 1.45),          "head", 50),
    "back":     ((-1.2, 3.5, 2.0),           "head", 30),
    "macro":    ((0.05, -0.8, 1.6),          "head", 85),     # eye close-up (the reference's eye shots)
    "tiny":     ((0.0, -11.0, 1.6),          "body", 35),     # a small figure in a big scene
    "silhouette": ((0.6, 3.0, 1.1),          "head", 35),     # low, from behind: she reads as a dark shape
    "lead":     ((0.5, 3.0, 1.55),           "head", 30),     # ahead of her walk, looking back (turned below)
    "selfie":   ((0.15, -0.95, 1.42),        "head", 24),     # her own phone: close, just below, her arm to the lens
    "pov":      ((0.0, -1.45, 1.25),         "head", 26),     # the viewer's eyes (a pet, a friend on the sofa)
    # from a cinematic duo Reel (2026-12-03): a wide lens right at her face (run_episode bends it into a fisheye),
    # and the two in profile face to face (with someone else; alone = her profile)
    "fisheye":  ((0.05, -0.7, 1.78),         "head", 14),     # a little above her eyes: the reference's wink angle
    "face_off": ((3.0, -0.4, 1.45),          "head", 35),
    # from a cosy life-sim Reel (2026-12-05): tilted, from the floor, and close from right above her
    "dutch":    ((0.9, -2.4, 1.3),           "head", 32),     # tilted (CAM_ROLL), off to her side
    "worm":     ((0.35, -3.2, 0.7),          "head", 26),     # from below, wide lens looking up: 1.6 m / 12 cm and even
    #                                                                3.2 m / 40 cm looked up her skirt (2027-01-01)
    "top":      ((0.0, -0.55, 3.2),          "body", 24),     # close, looking straight down on her
    # the Desk (part 5, method staging "desk"): seated behind it, never from the monitor's side (+x: it hid her face)
    "desk_front": ((0.0, -2.0, 1.4),         "head", 32),     # the same, a little wider (a second talking angle)
    "desk_close": ((0.0, -2.0, 1.4),         "head", 40),     # her, the desk's edge under her hands
}


def zoomed(off, aim, zoom):
    """A camera's offset at a shot's zoom. A head camera keeps its height: nearer and lower, it filmed her from below."""
    return off[0] * zoom, off[1] * zoom, off[2] * (1.0 if aim == "head" else zoom)


# A co-star who comes on later (shot "entrance", run_episode.resolve_entrances): off stage until then, where guests wait too
# (blender_cast), then in from just outside the frame on their own side of her.
AWAY = Vector((0.0, -300.0, -60.0))
ENTER_SPOT = {}                                   # (co-star, shot index) -> where their walk in ends
STANDS = {}                                       # (co-star, shot index) -> stands_in's answer
ENTER_WALK, ENTER_TURN, ENTER_MIN = 1.4, 0.3, 0.6     # m/s; s to turn at the end; shorter than this no walk is seen: there from the cut
ENTER_CAMS = ("wide", "medium", "high", "low")    # (as direct_lines.ARRIVAL_CAMS)


def entrance(shot, who):
    return (shot.get("entrance") or {}).get(who)


def walk_time(si, who):
    """Seconds a co-star has to walk in: there before their own first word, or before the shot ends."""
    shot = SHOTS[si]
    return float(shot.get("lead") or 0.0) if speaker_of(shot) == who else float(shot.get("duration", 2.0)) - 0.2


def stands_in(si, who):
    """Who comes on in a couch shot walks in and stands beside the seat until the next cut - unless they touch or kiss in
    it, or the room is too full for a way in: then they sit there from the cut."""
    shot, touch = SHOTS[si], SHOTS[si].get("touch") or {}
    if entrance(shot, who) != "in" or who in (shot.get("kiss"), touch.get("by"), touch.get("to")):
        return False
    if (who, si) not in STANDS:
        c, a = SEATS[si][:2]
        her_at = c + turn_z((0.0, -seat_fwd(SEATS[si]), 0.0), a)
        STANDS[who, si] = walk_time(si, who) >= ENTER_MIN and bool(enter_way(enter_spot(her_at, her_at, 1, 1.3, 0.4, si, who), her_at, si, who))
    return STANDS[who, si]


def turn_z(v, a):
    return Vector((v[0] * math.cos(a) - v[1] * math.sin(a), v[0] * math.sin(a) + v[1] * math.cos(a), v[2]))


def frame_all(off, lens, pts):
    """(middle, offset): the camera pulled back until everyone at `pts` is inside the 9:16 frame with a body's width to spare
    (whoever is nearer the camera takes up more of it - a fixed push-back left the arrival at the frame's edge)."""
    mid = pts[0].lerp(pts[1], 0.5) if len(pts) == 2 else sum(pts, Vector()) / len(pts)
    half = math.atan(10.125 / lens) * 0.82              # horizontal half-angle of a 36 mm-tall 9:16 frame
    grow = 1.0
    while grow < 2.6:
        o = Vector((off.x * grow, off.y * grow, 0.0))
        cam_at, look = mid + o, (-o).normalized()
        fits = True
        for q in pts:
            v = q - cam_at
            side_off = abs(v.x * look.y - v.y * look.x) + 0.45         # + half a body
            fits = fits and math.atan2(side_off, max(0.3, v.dot(look))) <= half
        if fits:
            break
        grow += 0.1
    return mid, Vector((off.x * grow, off.y * grow, off.z * (1.0 + (grow - 1.0) * 0.3)))


def arrival_view(si, pts):
    """(middle, offset, lens) of the camera of a shot someone walks in on: from the camera's side (the seat's, on a couch),
    whoever speaks."""
    off, _, lens = CAMS[SHOTS[si]["camera"] if SHOTS[si].get("camera") in ENTER_CAMS else "medium"]
    off = Vector(off) * float(SHOTS[si].get("zoom", 1.0)) * CAM_SCALE
    return (*frame_all(turn_z(off, SEATS[si][1] if si in SEATS else 0.0), lens, pts), lens)


def in_frame(q, mid, off, lens):
    """Is any of someone at q seen from mid + off, the frame's width only?"""
    back = Vector((-off.x, -off.y, 0.0)).normalized()
    v = q - mid - Vector((off.x, off.y, 0.0))
    return abs(v.dot(Vector((back.y, -back.x, 0.0)))) - 0.4 < max(0.0, v.dot(back)) * 10.125 / lens


def cut_off(q, mid, off, lens, turns=(0.0,)):
    """Is someone at q cut in two by the frame's side, seen from mid + off (turned round by any of `turns`, an orbit)?"""
    for da in turns:
        o = turn_z(off, da)
        back = Vector((-o.x, -o.y, 0.0)).normalized()
        v = q - mid - Vector((o.x, o.y, 0.0))
        if abs(abs(v.dot(Vector((back.y, -back.x, 0.0)))) - max(0.0, v.dot(back)) * 10.125 / lens) < 0.35:
            return True
    return False


def whole_too(pts, near, view, lens, turns=(0.0,)):
    """`pts` and whoever of `near` the frame's side would cut in two; view(points) = (middle, offset) of the camera on them."""
    for _ in near:                             # (framed with one, the next may be cut)
        new = [q for q in near if all((q - p).length > 0.1 for p in pts) and cut_off(q, *view(pts), lens, turns)]
        if not new:
            break
        pts = pts + new
    return pts


BESIDE = 2.5                      # m: who stands this near the one filmed belongs in their side shot
COVERS, APART = 0.5, 0.75         # m side by side in the picture: less = one hides the other; what a turned camera must give


def side_gap(p, q, mid, off):
    """How far side by side people at p and q stand in the picture from mid + off (metres, where the nearer one is)."""
    back = Vector((-off.x, -off.y, 0.0)).normalized()
    (a, da), (b, db) = [(v.dot(Vector((back.y, -back.x, 0.0))), max(0.1, v.dot(back)))
                        for v in (x - mid - Vector((off.x, off.y, 0.0)) for x in (p, q))]
    return abs(a / da - b / db) * min(da, db)


def hides(pts, mid, off, least=COVERS):
    """Does anyone at `pts` stand in front of another one, seen from mid + off?"""
    return any(side_gap(p, q, mid, off) < least for i, p in enumerate(pts) for q in pts[i + 1:])


def turned_apart(pts, off, lens, settle, fits):
    """(middle, offset) of the camera on `pts` after the smallest turn from which it `fits`, None = no such place.
    settle(middle, offset) = the offset the room's walls leave."""
    for da in (sg * k * 0.15 for k in range(1, 20) for sg in (1, -1)):
        mid, o = frame_all(turn_z(off, da), lens, pts)
        o = settle(mid, o)
        if fits(mid, o):
            return mid, o
    return None


def roomy_side(center, off):
    """The side camera's offset, from her other side when the wall it stands at is too near and there is more room there."""
    space = [ROOM_HW - SIDE_PAD - sg * center.x for sg in (1, -1)]
    here = space[0 if off.x > 0 else 1]
    return Vector((-off.x, off.y, off.z)) if ROOM_HW and here < 2.5 and max(space) > here else off


def off_walls(center, off):
    """The offset with the camera kept clear of a room's side walls."""
    lim = max(0.0, ROOM_HW - SIDE_PAD)
    return Vector((max(-lim, min(lim, center.x + off.x)) - center.x, off.y, off.z)) if ROOM_HW else off


def keeps_still(loc_of, f0, f1):
    """On one spot of the floor from f0 to f1: no walk, no float, no jump (a camera aimed at a fixed point would lose them)."""
    at = Vector((loc_of[f1].x, loc_of[f1].y, 0.0))
    return all((loc_of[fr] - at).length < 0.3 for fr in range(f0, f1 + 1))


def enter_way(spot, her_at, si, who):
    """The best way in to `spot`, [(x, y), ...] from just outside the frame, round the furniture and never through her;
    None = no room for one."""
    shot = SHOTS[si]
    pts = [Vector((her_at.x, her_at.y, 0.0)), Vector((spot.x, spot.y, 0.0))]
    others = [w for w, how in shot["entrance"].items() if how == "in" and w != who]
    if others or shot.get("show") or shot.get("events") or speaker_of(shot) not in (PRIMARY, who):
        pts.append(pts[0] * 2 - pts[1])           # more to frame, on her other side perhaps: a wider picture
    mid, off, lens = arrival_view(si, pts)
    back = Vector((-off.x, -off.y, 0.0)).normalized()
    right = Vector((back.y, -back.x, 0.0))
    side = 1 if (spot - her_at).dot(right) >= 0 else -1
    room = EP.get("set_recipe") or {}
    walls = [float(x) / 2 - 0.3 for x in room.get("room") or (14.0, 12.0)] if room.get("indoor") else (1e9, 1e9)
    best = None
    for a in (0.0, -0.35, 0.35, -0.7, 0.7, -1.1):              # straight from the side, then nearer the camera or the back
        way = (right * side * math.cos(a) + back * math.sin(a)) * 0.1
        q = next((pts[1] + way * k for k in range(3, 41) if not in_frame(pts[1] + way * k, mid, off, lens)), None)
        if q is None or abs(q.x) > walls[0] or q.y > walls[1] or math.dist(_clear_of((q.x, q.y), 0.3), (q.x, q.y)) > 1e-3:
            continue
        path = _route((q.x, q.y), (spot.x, spot.y))
        if way_len(path) > 4 or any(math.dist(way_at(path, u / 20), (her_at.x, her_at.y)) < 0.7 for u in range(20)):
            continue
        cost = way_len(path) + 0.4 * abs(a) + 0.5 * (len(path) - 2)         # (they slow down at every corner)
        if best is None or cost < best[0]:
            best = (cost, path)
    return best and best[1]


def enter_spot(spot, her_at, side, gap, back, si, who):
    """Where a co-star who walks in stops: `spot`, or the next place beside her with a way in when furniture pushed it onto
    her (a full living room, 2026-12-17)."""
    a, wide = 0.0, 2.2
    if si in SEATS and SHOTS[si].get("seat"):      # beside the couch, at the end they'll sit on
        a, half = SEATS[si][1], SEATS[si][3]
        side, gap, back, wide = 1, max(gap, half + 0.5), -0.2, half + 2.0
        spot = her_at + turn_z((gap, back, 0.0), a)
    room = [spot] + [her_at + turn_z((s * x, y, 0.0), a) for x, y in ((gap, back), (gap, -0.1), (gap + 0.3, 0.9), (1.0, 0.0))
                     for s in (side, -side)]
    room = [Vector((*_clear_of((q.x, q.y)), 0.0)) for q in room]
    room = [q for q in room if 0.8 < math.dist(q[:2], her_at[:2]) < wide] or [spot]
    return next((q for q in room if enter_way(q, her_at, si, who)), room[0])


def way_len(way):
    return sum(math.dist(a, b) for a, b in zip(way, way[1:]))


def way_at(way, u):
    """The point a share u along the way."""
    left = u * way_len(way)
    for a, b in zip(way, way[1:]):
        d = math.dist(a, b)
        if left <= d:
            return (lerp(a[0], b[0], left / max(d, 1e-6)), lerp(a[1], b[1], left / max(d, 1e-6)))
        left -= d
    return way[-1]


# the place's board or screen with a picture on it (visuals.py): the camera "screen" films it and whoever speaks
BOARD = next((s["visual_on"]["surface"] for s in SHOTS if (s.get("visual_on") or {}).get("surface")), None)
WALK_OFF = {}         # a fake-out's walk off (blender_void.walk_acts): "home" = where she stood, "ok" = she could go


def build_track(who, start_pos):
    """One character's segments for every shot. The speaker plays the shot's actions (and talks); the others
    idle - or play the shot's "listen" anim - and are turned towards the speaker by fix_faces()."""
    segs, frame, pos, yaw = [], 1, start_pos, 0.0
    alt = float(EP.get("start_alt", 0.0)) if who == PRIMARY else 0.0   # height above the ground (float_up)
    for si, shot in enumerate(SHOTS):
        speaks = speaker_of(shot) == who
        if speaks:
            SPEAKER_POS.setdefault(si, {})[who] = pos.copy()
            acts = shot.get("actions")
            if not acts:
                acts = [{"anim": shot.get("action", "idle"),
                         **{k: shot[k] for k in ("to", "face", "times", "height", "turns", "at", "on") if k in shot}}]
        else:
            acts = [{"anim": shot.get("listen", "idle")}]
        want = float(shot.get("duration", 2.0))
        here = entrance(shot, who)
        if here == "away":
            n = max(1, round(want * FPS))
            segs.append(dict(f0=frame, n=n, who=who, anim="idle", a={}, p0=AWAY.copy(), p1=AWAY.copy(), y0=0.0, y1=0.0, shot=si,
                             alt0=0.0, alt1=0.0, expr="neutral", listener=True, _at_xy=None, _at_z=None, _on=None,
                             _board=False, _away=True))
            frame += n
            continue
        if shot.get("stroll") and not shot.get("cutaway"):
            home = STROLL_HOME.setdefault(PRIMARY, pos.copy()) if who == PRIMARY else STROLL_HOME.get(PRIMARY)
            if home is not None:
                side = STROLL_SIDE.get(who, 0)
                pos, yaw = Vector((*_clear_of((home.x + 0.9 * side, home.y + 0.1 * abs(side))), 0.0)), 0.0
                mine = shot.get("action", "idle") if speaks else "idle"
                close = shot.get("camera") in ("closeup", "macro", "dramatic", "selfie", "pov", "fisheye")   # stop for it
                if mine in STROLL_WALK and not shot.get("actions") and not close:
                    acts = [{"anim": "walk_to", "to": [pos.x, pos.y - STROLL_SPEED * want], "face": "camera"}]
        hug_with = shot.get("hug")
        yaw_start = yaw                          # a seat / hug / lie-down turn lasts its shot only (restored below)
        sat = seat_act(who, si, shot, speaks, acts, pos) if shot.get("seat") and not shot.get("cutaway") \
            and not (si in SEATS and stands_in(si, who)) else None
        if sat:
            acts, pos, yaw = [sat[0]], sat[1], sat[0]["_yaw"]
            hug_with = None
        elif who == PRIMARY and (hug_with or (speaks and shot.get("action") == "hug")):
            acts = [{"anim": "kiss" if shot.get("kiss") else "hug", "_yaw": HUG_YAW, "_side": 1,
                     **({"expression": "kiss"} if shot.get("kiss") else {})}
                    if hug_with else {"anim": "hug_you", "_yaw": 0.0}]
        elif hug_with == who:
            her_at = _primary_pos_at(si)
            to = hug_spot(her_at)
            dist = (to - pos).length
            acts = ([{"anim": "walk_to", "to": [to.x, to.y], "duration": min(want * 0.5, max(0.5, dist / 1.4))}]
                    if dist > 0.25 else []) + [{"anim": "kiss" if shot.get("kiss") else "hug", "_yaw": -HUG_YAW,
                                                "_side": -1, **({"expression": "kiss"} if shot.get("kiss") else {})}]
        if here == "in" and not sat and hug_with != who and not (shot.get("stroll") and not shot.get("cutaway")):
            way = enter_way(pos, _primary_end_at(si), si, who)
            room = walk_time(si, who)
            if way and room >= ENTER_MIN:
                took = min(room, ENTER_TURN + way_len(way) / ENTER_WALK)
                ENTER_SPOT[who, si] = pos.copy()
                acts = [{"anim": "run_to" if way_len(way) / (took - ENTER_TURN) > 2.2 else "walk_to", "to": [pos.x, pos.y],
                         "duration": took, "_in": True}] + acts
                pos = Vector((*way[0], 0.0))
        if who == PRIMARY and speaks and not shot.get("cutaway") and (shot.get("walk_in") or shot.get("walk_off")
                                                                       and si + 1 < len(SHOTS) and SHOTS[si + 1].get("empty")):
            import blender_void          # a method fake-out: out of the frame and back
            acts = blender_void.walk_acts(types.SimpleNamespace(**globals()), shot, acts, pos)
        fixed = sum(a.get("duration", 0) for a in acts)
        free = [a for a in acts if "duration" not in a]
        each = max(0.4, (want - fixed) / len(free)) if free else 0.0
        durs = [a.get("duration", each) for a in acts]
        if not free and fixed < want:          # stretch last action so the line fits
            durs[-1] += want - fixed
        ns = [max(1, round(d * FPS)) for d in durs]
        ns[-1] = max(1, ns[-1] + (round(want * FPS) - sum(ns)))    # every track gets the same frame count
        f0 = frame
        turned = False
        prop = None                              # a prop that acts (act.py): on its lines she turns and points to it
        if speaks and shot.get("act"):
            import blender_cast
            prop = blender_cast.act_to(SHOTS, si)
        for a, n in zip(acts, ns):
            anim = a.get("anim", "idle")
            if anim not in ANIMS:
                raise SystemExit(f"Unknown anim '{anim}'. Available: {', '.join(sorted(ANIMS))}")
            p0 = pos.copy()
            p1 = resolve_pos(a.get("to"), pos) if anim in MOVE_ANIMS else pos.copy()
            y1 = yaw_for(a.get("face", "camera" if anim in MOVE_ANIMS else None), p1, yaw) if speaks else yaw
            if "_yaw" in a:
                y1 = a["_yaw"]                   # a hug: turned to the other one, whoever speaks
            a0 = alt
            if speaks and anim == "float_up":
                alt = min(6.0, float(a.get("height", alt + 2.2)))
            elif speaks and anim == "land":
                alt = 0.0
            expr = (a.get("expression") or (shot.get("expression") if speaks else None)
                    or ANIM_EXPR.get(anim, "neutral"))
            at = a.get("at") or prop
            at_xy = point_target(at, p1) if anim == "point" and speaks else None
            prop_xy = blender_cast.act_spot(prop, p1, blender_cast.act_r(EP["cast"][shot["show"]["who"]]), OBST, BOARD) if prop else None
            if at_xy is not None and at is prop:
                at_xy = prop_xy
            at_z = None
            if at_xy is not None and isinstance(at, (list, tuple)) and len(at) > 2:
                at_z = at[2]                     # a place's board or screen (visuals.film)
            elif at_xy is not None and isinstance(at, (list, tuple)) and EP.get("cast"):
                import blender_cast
                at_z = blender_cast.mid_height(SHOTS, EP["cast"], si, at)
            on = None
            if anim == "lie_down" and speaks and a.get("on") and LIE_ON.get(a["on"], 0.45) > 0:
                st = seat_place(a["on"], p1, only=[a["on"]])     # the set's nearest bed / sofa (stock / imported too)
                if st:
                    on = (st[0], LIE_ON.get(a["on"], 0.45) + float(st[2] - SEAT_H.get(a["on"], st[2])))
                    # along the bed (its long side is its own y), facing the room's middle; the cameras come round
                    # to that side (from the bed's foot the storyboard saw only the top of her head, 2026-12-06)
                    b_ = st[1]
                    yw_ = b_ + math.pi / 2
                    if Vector((math.cos(b_), math.sin(b_), 0.0)).dot(-st[0]) < 0:
                        yw_ = b_ - math.pi / 2
                    a = {**a, "_yaw": yw_}
                    y1 = yw_
                    if who == PRIMARY:
                        SEATS[si] = (st[0], yw_, on[1], st[3])
                else:
                    tgt = point_target(a["on"], p1)      # (else she lies where she is)
                    mk = MARKS.get(a["on"])              # a mark named "bed" stands BESIDE the bed: not on it
                    if tgt is not None and not (mk and (tgt - Vector((*mk, 0.0))).length < 1e-3):
                        on = (tgt, LIE_ON.get(a["on"], 0.45))
            if anim == "sit" and speaks and a.get("on") and not shot.get("seat"):
                # sit ON the set's chair / sofa / bench - one that faces the room: at a desk chair turned to the
                # wall every camera stood behind her or in the wall (production 2026-12-08), so another seat first
                # the asked kind even when it's turned away (she then sits on it facing the room): "I sit down on my
                # chair" sat her on the bed (feature test 2026-12-10)
                st = (seat_place(a["on"], p1, only=[a["on"]], facing=True)
                      or seat_place(a["on"], p1, only=[a["on"]])
                      or seat_place(a["on"], p1, only=list(SEAT_H), facing=True))
                if st:
                    c_, yw_, h_, _half = st[:4]
                    if math.cos(yw_) < SEAT_AWAY:        # only seats facing away: she sits on it facing the room -
                        root = seat_root(c_)             # and the seat swivels round with her (she sat backwards in a
                        own = yw_                        # desk chair, its back through her, production 2026-12-15):
                        # half a turn round its middle keeps its footprint (nothing new to bump into)
                        yw_ = own + math.pi if math.cos(own + math.pi) >= SEAT_AWAY else 0.0
                        st = (c_, yw_, h_, _half) + tuple(st[4:])
                        if root:
                            SWIVEL[si] = (root[0], yw_, root[1])
                    at_ = c_ + Vector((math.sin(yw_), -math.cos(yw_), 0.0)) * seat_fwd(st)
                    a = {**a, "anim": "idle", "_seat": h_, "_yaw": yw_, "_side": None, "_look": 0.0, "_sit_at": at_}
                    anim, y1 = "idle", yw_
                    if who == PRIMARY:
                        SEATS[si] = st                   # the cameras turn with the chair
            turned = turned or "_yaw" in a
            for pn, q0, q1, w0, w1 in _pieces(anim, n, p0, p1, yaw, y1):
                segs.append(dict(f0=frame, n=pn, who=who, anim=anim, a=a, p0=q0, p1=q1, y0=w0, y1=w1, shot=si, alt0=a0,
                                 alt1=alt, expr=expr, listener=not speaks, _at_xy=at_xy, _at_z=at_z, _on=on,
                                 _prop=prop_xy, _board=at_xy is not None and isinstance(at, (list, tuple)) and len(at) > 2))
                frame += pn
            pos, yaw = p1, y1
        if turned:
            yaw = yaw_start                      # (production 2026-12-08: her back to the camera after a chair)
        if who == PRIMARY:
            shot_info.append({"f0": f0, "n": frame - f0})
    for i, s in enumerate(segs):     # env() only ramps at the very start/end; the Smoother blends the rest
        s["prev_same"] = i > 0
        s["next_same"] = i + 1 < len(segs)
    carry_on(segs)
    return segs


def carry_on(segs):
    """One action over the beats of one line plays ONCE: each beat's shot is its own segment, so a hug on a line cut
    into three shots opened and closed its arms three times (production 2026-12-07, "What if a whole school
    vanished overnight?"), and a point over four beats pointed four times. Neighbouring segments with the same
    action (and target) in the same script line share one clock: "_t0" = seconds already played, "_T" = the whole
    run's length."""
    run = []

    def close():
        if len(run) > 1:
            tot = sum(x["n"] for x in run) / FPS
            done = 0.0
            for x in run:
                x["_t0"], x["_T"] = done, tot
                done += x["n"] / FPS
        run.clear()

    for s in segs:
        prev = run[-1] if run else None
        same = (prev is not None and s["anim"] == prev["anim"] and s["anim"] not in MOVE_ANIMS
                and s["anim"] != "idle" and prev["f0"] + prev["n"] == s["f0"]
                and s["a"].get("at") == prev["a"].get("at")
                and SHOTS[s["shot"]].get("beat_group") is not None
                and SHOTS[s["shot"]].get("beat_group") == SHOTS[prev["shot"]].get("beat_group")
                and not SHOTS[s["shot"]].get("cutaway"))
        if not same:
            close()
        run.append(s)
    close()


PROP_TURN = 0.32     # she turns this much of the way to a prop that acts, as far as a_point does
TALK_TURN = 0.65     # a speaker in a conversation turns this much of the way to who they talk to (face still seen)


def _pos_at(who, si):
    """Where a main character stands when shot si starts (who walks in: where they stop; None = not here yet)."""
    if entrance(SHOTS[si], who) == "away":
        return None
    if (who, si) in ENTER_SPOT:
        return ENTER_SPOT[who, si].copy()
    return next((s["p0"].copy() for s in TRACKS[who]["segs"] if s["shot"] == si), None) if who in TRACKS else None


def fix_faces(segs, who=None):
    """Listeners turn to whoever is speaking in their shot (that speaker's spot at the start of the shot). In a
    conversation (shot "talk_to": another main character) the speaker turns most of the way to them too."""
    prev, last = None, None
    for s in segs:
        if s.get("_away"):
            continue
        snap = last is not None and "_yaw" in last["a"] and last["shot"] != s["shot"] and "_yaw" not in s["a"]
        last = s
        if prev is not None:
            s["y0"] = prev
        if s["a"].get("_seat") is not None:
            s["y0"] = s["y1"] = s["a"]["_yaw"]
            prev = s["y1"]
            continue
        to = SHOTS[s["shot"]].get("talk_to")
        if SHOTS[s["shot"]].get("camera") == "face_off" and s["anim"] not in MOVE_ANIMS and s["anim"] not in ("hug", "kiss"):
            # the profile two-shot: everyone turns all the way to the nearest other main character
            me_ = s["p0"]
            others = [q for w_, t_ in TRACKS.items() if w_ != (who or PRIMARY)
                      for q in [_pos_at(w_, s["shot"])] if q is not None and (q - me_).length > 1e-3]
            if others:
                tgt = min(others, key=lambda q: (q - me_).length)
                s["y1"] = yaw_for((tgt.x, tgt.y), me_, s["y0"])
                prev = s["y1"]
                continue
        if not s["listener"] and who not in (None, PRIMARY) and SHOTS[s["shot"]].get("camera") == "pov" \
                and s["anim"] not in MOVE_ANIMS:
            s["y1"] = yaw_for(tuple(pov_eyes(_primary_pos_at(s["shot"])))[:2], s["p0"], s["y0"])     # they talk to you
        elif not s["listener"] and to and to != who and s["anim"] not in MOVE_ANIMS:
            tgt = _pos_at(to, s["shot"])
            if tgt is not None and (tgt - s["p0"]).length > 1e-3:
                full = yaw_for((tgt.x, tgt.y), s["p0"], s["y0"])
                s["y1"] = lerp_angle(s["y1"], full, TALK_TURN)
        elif not s["listener"] and s.get("_prop") is not None and s["anim"] not in MOVE_ANIMS and s["anim"] != "point" and "_yaw" not in s["a"]:
            full = yaw_for(tuple(s["_prop"]), s["p0"], s["y1"])      # (a point turns her by itself)
            s["_hand"] = "L" if math.sin(full - s["y1"]) > 0 else "R"      # she explains with the hand on its side
            s["y1"] = lerp_angle(s["y1"], full, PROP_TURN)
        if s["anim"] in ("hug", "kiss") or ("_yaw" in s["a"] and s["anim"] in MOVE_ANIMS):
            s["y1"] = s["a"].get("_yaw", s["y1"]) if s["anim"] in ("hug", "kiss") else s["y1"]
        elif s["listener"] and s["anim"] in MOVE_ANIMS:
            s["y1"] = s["y0"] = 0.0 if SHOTS[s["shot"]].get("stroll") else s["y1"]   # strolling: eyes ahead
        elif s["listener"]:
            tgt = SPEAKER_POS.get(s["shot"], {}).get(speaker_of(SHOTS[s["shot"]]))
            if tgt is not None and (tgt - s["p0"]).length > 1e-3:
                s["y1"] = yaw_for((tgt.x, tgt.y), s["p0"], s["y0"])
            else:
                s["y1"] = s["y0"]
        if snap and s["anim"] not in MOVE_ANIMS:
            s["y0"] = s["y1"]                    # already turned back at the cut, not turning round on screen
        prev = s["y1"]
    for s, after in zip(segs, segs[1:]):         # a walk in ends turned the way they go on standing
        if s["a"].get("_in") and not after["a"].get("_in"):
            s["y1"] = after["y0"] = after["y1"]


CAM_SCALE = float((EP.get("character") or {}).get("camera_scale", 1.0)) if isinstance(RIG, VRoidRig) else 1.0
TRACKS = {PRIMARY: {"segs": build_track(PRIMARY, resolve_pos(EP.get("start", "center"), Vector())),
                    "rig": RIG, "cam_scale": CAM_SCALE}}
def _primary_pos_at(si):
    """Where she stands when shot si starts."""
    return next((s["p0"].copy() for s in TRACKS[PRIMARY]["segs"] if s["shot"] == si), Vector())


def _primary_end_at(si):
    """Where she stands when shot si ends."""
    return [s["p1"].copy() for s in TRACKS[PRIMARY]["segs"] if s["shot"] == si][-1]


# Duo vibe (shot "pair"): the co-star stands right beside her - 1.3 m apart, the two-shot pulled back to ~5 m and
# both were small figures in a big pattern world (production test, 2026-12-03)
CLOSE_PAIR = any(sh.get("pair") or sh.get("camera") == "face_off" for sh in SHOTS)   # (profile two-shots too)
PAIR_GAP = 0.8

DESK_GUEST_GAP = 0.95         # m: a co-star at the desk stands this far beside her, on the side away from the monitor


def desk_guest_spot(her_at):
    """Where a co-star stands while she sits at the desk: level with her on her free side, beside her chair behind the desk
    (behind the monitor only their ears showed; further out, the wide shot cut them in half)."""
    side = 1 if MONITOR_X is not None and MONITOR_X < her_at.x else -1
    return Vector((her_at.x + side * DESK_GUEST_GAP, her_at.y, 0.0))


for k, co in enumerate(CO_STARS):
    start = co.get("start")
    if start in MARKS:
        spot = resolve_pos(start, Vector())
    else:
        # beside her where she'll be when they first speak (a fixed spot in the room left them out of every shot
        # once she walked off), on the side towards the middle of the set, clear of furniture
        first = next((si for si, sh in enumerate(SHOTS) if speaker_of(sh) == co["id"]), 0)
        her_at = _primary_pos_at(first)
        come = next((si for si, sh in enumerate(SHOTS) if entrance(sh, co["id"]) == "in"), None)
        her_at = her_at if come is None else _primary_end_at(come)
        side = (-1 if her_at.x > 0.5 else 1) * (1 if k % 2 == 0 else -1)
        gap, back = (PAIR_GAP, 0.1) if CLOSE_PAIR else (1.3, 0.4)
        spot = Vector((*_clear_of((her_at.x + gap * side, her_at.y + back)), 0.0))
        if SHOTS and SHOTS[first].get("seat") == "desk":
            spot = desk_guest_spot(her_at)       # (not _clear_of: the desk's round stand-in pushed them 1.5 m off)
        if come is not None:
            spot = enter_spot(spot, her_at, side, gap, back, come, co["id"])
    home = STROLL_HOME.get(PRIMARY)
    STROLL_SIDE[co["id"]] = ((-1 if home.x > 0.5 else 1) if home is not None else 1) * (1 if k % 2 == 0 else -1)
    segs = build_track(co["id"], spot)
    m = co.get("model")
    if m and m != "placeholder" and Path(m).exists():
        rig = VRoidRig(Path(m), co)
    else:
        rig = build_catgirl(co)
    TRACKS[co["id"]] = {"segs": segs, "rig": rig, "cam_scale": float(co.get("camera_scale", 1.0))
                        if isinstance(rig, VRoidRig) else 1.0}
    print(f"[build] co-star: {co.get('name', co['id'])} ({'model' if isinstance(rig, VRoidRig) else 'placeholder'})")
if len(TRACKS) > 1:                      # a co-star where a prop that acts would stand: it goes elsewhere, she points there
    import blender_cast
    for s in TRACKS[PRIMARY]["segs"]:
        if s.get("_prop") is not None:
            was, s["_prop"] = s["_prop"], blender_cast.act_spot(
                blender_cast.act_to(SHOTS, s["shot"]), s["p1"], blender_cast.act_r(EP["cast"][SHOTS[s["shot"]]["show"]["who"]]),
                OBST, BOARD, blender_cast.mates(TRACKS, PRIMARY))
            if s["_at_xy"] is was:
                s["_at_xy"] = s["_prop"]
for who in TRACKS:
    fix_faces(TRACKS[who]["segs"], who)
segments = TRACKS[PRIMARY]["segs"]

TOTAL = shot_info[-1]["f0"] + shot_info[-1]["n"] - 1 if shot_info else 0
swivel_seats()
AUDIO_LEAD = float(EP.get("audio_lead", 0.15))
def _is_cutaway(s):
    """A shot that shows something else instead of her: "cutaway" on the shot, or a cutaway event on it (the prop
    look check only had the event - she stayed in front of every prop and the judge scored her legs)."""
    return bool(s.get("cutaway") or any(e.get("cutaway") for e in s.get("events") or []))


HAS_CUTAWAY = any(_is_cutaway(s) for s in SHOTS)


def _held_shots():
    """Shots in which she holds a small thing (a "hold" event, not the balloons) - from the hold until that thing's
    next event (the director puts it away on the next line)."""
    held, active = set(), set()
    for k, s in enumerate(SHOTS):
        for e in s.get("events") or []:
            if e.get("do") == "hold" and e.get("who") != "balloons":
                active.add(e.get("who"))
            elif e.get("who") in active:
                active.discard(e.get("who"))
        if active:
            held.add(k)
    return held


def _in_the_way(who):
    """blocks for fall_path: the furniture, the other main characters and the things beside her at that moment."""
    def blocks(s):
        out = list(OBST)
        for w, tr in TRACKS.items():
            if w != who:
                out += [(q.x, q.y, 0.3) for g in tr["segs"] if g["shot"] == s["shot"] for q in (g["p0"], g["p1"])]
        there = {}
        for si, sh in enumerate(SHOTS[:s["shot"] + 1]):
            for e in sh.get("events") or []:
                if e.get("do") in ("vanish", "exit", "hold"):
                    there.pop(e.get("who"), None)
                elif e.get("do") == "hug":               # a guest stays within her reach after it (blender_cast)
                    q = hug_spot(_primary_pos_at(si))
                    there[e.get("who")] = (q.x, q.y, 0.45)
                elif e.get("do") in ("walk_to", "run_to", "sneak_to") and not isinstance(e.get("to"), (list, tuple)):
                    there.pop(e.get("who"), None)        # on to a mark or a spot clear of her
                elif isinstance(e.get("to"), (list, tuple)) and len(e["to"]) >= 2:
                    there[e.get("who")] = (float(e["to"][0]), float(e["to"][1]), 0.45)
        return out + list(there.values())
    return blocks


def _drop_held():
    """She can't hold on to anything while she falls (it ended up in the floor, her cat under her): it drops out of
    her hand when her foot catches and stands on the floor beside her, on the side she doesn't fall to."""
    held = {}
    for si, sh in enumerate(SHOTS):
        evs = sh.setdefault("events", [])
        for e in evs:
            if e.get("do") == "hold" and e.get("who") != "balloons":
                held[e.get("who")] = True
            else:
                held.pop(e.get("who"), None)
        seg = next((g for g in TRACKS[PRIMARY]["segs"] if g["shot"] == si and g.get("_trip") and not g.get("_t0")), None)
        if seg and held:
            s_ = -1 if seg["_trip"][0] > 0 else 1
            evs += [{"who": w, "do": "fall", "dropped": True, "at": TRIP_CATCH * 0.5, "duration": 0.35,
                     "to": [seg["p0"].x + s_ * (0.75 + 0.35 * k), seg["p0"].y + 0.15]} for k, w in enumerate(held)]
            held.clear()


for who in TRACKS:
    set_falls(TRACKS[who]["segs"], _in_the_way(who))
    note_landings(TRACKS[who]["segs"], lambda s: not _is_cutaway(SHOTS[s["shot"]]))
_drop_held()
HELD = _held_shots()
LIFTERS = ("balloon", "kite", "umbrella", "parachute")        # things she can hang from while floating


def _lifted_shots():
    """Shots in which she holds something that carries her up (balloons, a kite...) - her right hand holds on to it
    while she floats (airborne)."""
    lifted, active = set(), set()
    for k, s in enumerate(SHOTS):
        for e in s.get("events") or []:
            who = str(e.get("who") or "")
            if e.get("do") == "hold" and any(w in who for w in LIFTERS):
                active.add(who)
            elif who in active:
                active.discard(who)
        if active:
            lifted.add(k)
    return lifted


LIFTED = _lifted_shots()
RIGHT_ARM_ANIMS = {"wave", "point", "celebrate", "clap", "blow_kiss", "facepalm", "sneeze", "dance", "think",
                   "float_up", "land", "fall", "float", "shrug", "giggle", "hands_on_hips", "impatient",
                   "scratch_head", "phew", "fist_pump", "beckon", "shy", "rub_hands", "fan_self", "hand_on_heart",
                   "giddy", "curtsy", "cup_ear", "hold_up", "heart_hands", "ta_da", "beg", "check_watch",
                   "wave_big", "overwhelmed", "look_far", "sigh", "groove", "neck_rub", "jazz_hands", "bored", "air_guitar", "swoon",
                   "salute", "yawn", "peek", "duck_down", "dodge", "kick", "shoo", "push", "reach_up", "tantrum",
                   "nom", "stir", "march", "knee_slap", "boxing", "swim", "flap", "zombie", "airplane", "shake_fist",
                   "disco", "robot", "yoga_tree", "doze", "air_drums", "dj", "golf", "hula", "rock_baby", "sob",
                   "lasso", "jump_rope", "wipe", "rawr", "kayak", "climb", "surf", "tug", "brush_teeth", "texting",
                   "surrender", "side_stretch", "squat", "penguin", "sweep", "cast_spell", "pat_belly", "jumping_jacks", "dizzy", "karate_chop",
                   "hammer", "throw", "bow_arrow", "fishing", "sprinkler", "drive", "ride_horse", "arm_circles", "bunny_hop", "peekaboo",
                   "high_five", "huff", "point_self", "shimmy", "lift_weights", "shoot_hoop", "air_violin", "dab", "headbang", "gorilla",
                   "stinky", "jog", "hula_hoop", "shush", "tightrope", "ballet", "macarena", "dig", "itchy", "air_piano", "raise_roof", "superhero", "pom_poms", "tennis",
                   "finger_poke", "belly_laugh", "loser_l", "trip", "dust_off", "gossip_lean"}


def selfie_pose(p, t, seg):
    """The selfie camera is her own phone: her right arm reaches forward to the lens (it leaves the frame at the
    edge, like a video call). Gestures with that arm win - she lets go for a wave."""
    if seg["anim"] in RIGHT_ARM_ANIMS or seg["shot"] in HELD:
        return
    for ch, v in SELFIE_ARM.items():
        p[ch] = v


SELFIE_ARM = {"armR": -0.85, "raiseR": 0.35, "rotR": 0.0, "elbowR": 0.05}


FACE_ANIMS = {"think", "facepalm", "sneeze", "blow_kiss", "loser_l"}   # the right hand at her face: a thing in it hid her


HOLD_ARM = {"armR": -0.9, "raiseR": 0.15, "rotR": 0.3, "elbowR": 0.45}


def holding_pose(p, t, seg):
    """Something small in her right hand: forearm out in front, palm up (animlib "palm_up_out"), so it's shown. Her
    talk gestures go to the left hand and the holding arm stays still (2026-12-08: a pizza box and a badge rose in
    front of her face with each gesture and on "think")."""
    if seg["shot"] not in HELD or seg["anim"] in RIGHT_ARM_ANIMS - FACE_ANIMS:
        return
    p["gesture_side"], p["phone_arm"], p["holding"] = "L", True, True
    w = smooth(min(1.0, t / 0.3))
    for ch, v in HOLD_ARM.items():
        p[ch] = lerp(p.get(ch, 0.0), v, w)
print(f"[build] {len(SHOTS)} shots, {len(TRACKS)} character(s), {TOTAL} frames @ {FPS}fps")

if BOARD:
    import blender_visuals
    for s in TRACKS[PRIMARY]["segs"]:        # no pointing across a co-star's face (guests: blender_cast.spot keeps them out)
        if s.get("_board") and any(q["shot"] == s["shot"] and not q.get("_away") and blender_visuals.in_front(BOARD, *q["p1"][:2], 0.3, s["p0"][:2])
                               for w_, t_ in TRACKS.items() if w_ != PRIMARY for q in t_["segs"]):
            s["anim"] = "idle"

for who, tr in TRACKS.items():
    tr["loc"] = {}                   # frame -> where this character stands
    tr["yaw"] = {}                   # frame -> which way they face (the camera finds a speaker's face with it)
    R = tr["rig"]
    SM = Smoother()
    hip_r = float(getattr(R, "hip_h", HIP_Z))
    was_seated, was_down = None, False
    for s in tr["segs"]:
        shot = SHOTS[s["shot"]]
        speaks = speaker_of(shot) == who
        T = s["n"] / FPS
        talk_len = float(shot.get("talk", 0.0)) if speaks else 0.0
        sf0 = shot_info[s["shot"]]["f0"]
        for k in range(s["n"]):
            fr = s["f0"] + k
            t = k / FPS
            p = default_pose()
            p["loc"] = s["p0"].copy()
            p["yaw"] = lerp_angle(s["y0"], s["y1"], smooth(t / 0.3) if not s.get("_on") else 1.0) if s["anim"] not in MOVE_ANIMS else s["y0"]
            ANIMS[s["anim"]](p, t + s.get("_t0", 0.0), s.get("_T", T), s)     # (carry_on: one clock per line)
            windup(p, t, s)
            if s["a"].get("_sit_at") is not None:
                p["loc"] = s["a"]["_sit_at"].copy()     # on the chair (pos stays where she stood: she gets up there)
            seat_now = s["a"].get("_seat") is not None
            if seat_now:
                seated(p, t, T, s, hip_r)
            elif was_seated and k == 0:
                p["raw_legs"] = True             # up off the sofa at the cut, not rising through the next shot
            was_seated = seat_now
            airborne(p, t, T, s)
            if who == PRIMARY:
                holding_pose(p, t, s)
                if shot.get("camera") == "selfie":
                    selfie_pose(p, t, s)
            apply_expression(p, s["expr"])
            face_extras(p, t, s["expr"])
            ts = (fr - sf0) / FPS - float(shot.get("lead", AUDIO_LEAD))   # first shot has a longer intro
            line_hands(p, s)                     # holding_pose may have set the side
            if who == PRIMARY and shot.get("camera") == "selfie":
                p["gesture_side"] = "L"          # the right hand holds the phone: she talks with her left -
                p["gesture_scale"] = 0.35        # a little: at full size her palm filled the side of the frame
                p["phone_arm"] = True
            if shot.get("_spans") is None:
                shot["_spans"] = word_spans(shot) or False
            secondary(p, (fr - 1) / FPS, ts if speaks and 0 <= ts < talk_len else None,   # only the speaker talks
                      shot["_spans"] or None, shot.get("mouth"))
            if p.get("expr") != "eyeroll":
                glances(p, (fr - 1) / FPS, who, speaks)
            if speaks and not shot.get("talk_to") and s["anim"] not in MOVE_ANIMS:
                look_at_lens(p, shot.get("camera"), t, T, pov_eyes(_primary_pos_at(s["shot"])) - p["loc"]
                             if who != PRIMARY and shot.get("camera") == "pov" else None)
            elif not speaks and shot.get("line"):
                sp = SPEAKER_POS.get(s["shot"], {}).get(speaker_of(shot))
                if sp is not None and s["anim"] not in MOVE_ANIMS:
                    look_toward(p, rel_angle(p, p["loc"], sp))
                if 0 <= ts <= float(shot.get("talk", 0.0)):
                    listening(p, ts, shot["_spans"] or None, who)
            if who == PRIMARY:
                look_at_game(p, SHOTS, s["shot"], (fr - sf0) / FPS)
            if was_down and not p.get("pitch"):
                SM = Smoother()                  # on her feet at the cut: the springs would peel her off the floor
            was_down = bool(p.get("pitch"))
            SM.apply(p, s)
            if s["a"].get("_desk"):              # after the springs: a crossfade between two gestures passed through it
                desk_hands(p, SM.desk)
            if who == PRIMARY:
                p["hat"] = shot.get("hat")
            if who == PRIMARY and shot.get("emote"):
                p["emote"] = (shot["emote"], emote_amount(t, T) * EMOTE_SCALE.get(shot.get("camera"), 1.0))
            if not isinstance(R, VRoidRig):
                p["front"] = FRONT_BODY
            if isinstance(R, VRoidRig):
                hand_shapes(p, s["anim"], who == PRIMARY and s["shot"] in HELD)
                R.write(p, fr)
            else:
                write_pose(R, p, fr)
            if HAS_CUTAWAY or WALK_OFF.get("ok") or any(entrance(x, who) for x in SHOTS):
                gone = _is_cutaway(shot) or s.get("_away") or (shot.get("empty") and WALK_OFF.get("ok") and who == PRIMARY)
                R.root.scale = (1e-4,) * 3 if gone else (1.0, 1.0, 1.0)
                R.root.keyframe_insert("scale", frame=fr)
                if gone:
                    R.shadow.scale = (1e-4,) * 3
                    R.shadow.keyframe_insert("scale", frame=fr)
            tr["loc"][fr] = p["loc"].copy()
            tr["yaw"][fr] = p.get("cam_yaw", p["yaw"])
            if s["anim"] == "pat" and shot.get("camera") == "pov":       # how far down on your head her hand is (the POV camera gives under it)
                up, down = animlib.ARM["pov_pat_up"][0], animlib.ARM["pov_pat_down"][0]
                tr.setdefault("pat", {})[fr] = max(0.0, 1 - abs((p["armR"] - down) / (up - down)))
            if "fall" in p:
                tr.setdefault("fall", {})[fr] = p["fall"]
blender_keys.flush()
char_loc = TRACKS[PRIMARY]["loc"]
import blender_fire  # noqa: E402  (flames; the cameras ask it what burns)
import blender_void  # noqa: E402  (the Void: the frame the place goes on a fake-out's turn word, None = never)
VOID_F = blender_void.void_frame(SHOTS, shot_info, FPS)
FX_FROM = {blender_void.SPECKS: VOID_F} if VOID_F else {}


# --------------------------------------------------------------------------- sets with no ground
AIR = (EP.get("set_recipe") or {}).get("air")
if AIR:
    _motion = EP["set_recipe"].get("motion", "float")
    _rise = 9.0 if _motion == "fall" else 0.0              # (not "_speed": that's the walk's function)
    for _o in [o for o in scene.objects if o.get("drift")]:
        _z0, _ph = _o.location.z, random.Random(_o.name).random() * 13      # (hash() differs from run to run: redone shots must match)
        for fr in range(1, TOTAL + 1):
            t = (fr - 1) / FPS
            z = _z0 + _rise * t + 0.25 * math.sin(t * 0.6 + _ph)
            _o.location.z = (z + 26.0) % 44.0 - 26.0          # wrap: clouds rushing up come back from below
            _o.keyframe_insert("location", frame=fr)
    for _o in scene.objects:                                   # no ground = no blob shadows
        if _o.name.startswith(("blob_shadow", "shadow_", "sprite_shadow")):
            _o.hide_render = True


# --------------------------------------------------------------------------- the rest of the cast
def in_way(to_sp, to_other, gap):
    """Seen from the camera (vectors to the speaker and to someone else), the other one covers the speaker."""
    if to_other.length < 0.05 or to_sp.length < 0.05:
        return True
    return to_other.length < to_sp.length * 0.97 and to_sp.angle(to_other) <= gap


CAST_TRACKS = {}                           # cast people who speak: where they stand, frame by frame (for the camera)
if EP.get("cast"):
    import types
    import blender_cast
    import blender_sets
    blender_cast.build(types.SimpleNamespace(**globals()))


# --------------------------------------------------------------------------- cameras
CAM_ROLL = {"dutch": 0.3}      # radians the picture is tilted (the sign changes shot by shot)
def _blockers(fr):
    """(x, y, radius, is_cast) of what can stand in a camera's way at frame fr: floor props and the cast."""
    out = [(x, y, r, False) for x, y, r in OBST]
    if EP.get("cast"):
        for tr in CAST_TRACKS.values():                  # people, where they are at that frame
            p = tr["loc"].get(fr)
            if p is not None and p.z > -10:              # AWAY (off stage) is far below the floor
                out.append((p.x, p.y, 0.4, True))
        out += [(p.x, p.y, max(0.35, r), True) for p, r in getattr(blender_cast, "TAKEN", [])]
    return out


IN_SHOT = []          # a group shot's people (floor points): the ones filmed are never "in the way"


def _view_blocked(cam, tgt, fr=None):
    """A floor prop or cast member (bigger than a crate) stands between the camera and her, or the camera is in one."""
    c, t = Vector((cam.x, cam.y, 0.0)), Vector((tgt.x, tgt.y, 0.0))
    seg = t - c
    for ox, oy, r, cast in (_blockers(fr) if fr else [(x, y, rr, False) for x, y, rr in OBST]):
        p = Vector((ox, oy, 0.0))
        if (p - t).length < 0.3 or any((p - q).length < 0.3 for q in IN_SHOT):   # the speaker / the group filmed
            continue
        if (ox, oy, r) in AUDIENCE and cam.z > OVER_SEATS:
            continue
        tree = (ox, oy, r) in PARK_TREES or (ox, oy, r) in TALL_PROPS   # at head height: in the way beside her too
        if not cast and OBST_H.get((ox, oy, r), 1.0) >= LENS_H and (p - c).length < LENS_NEAR:
            if (p - c).length < r + LENS_GAP:
                return True                              # right in front of the lens, whatever its size
            u = (p - c).dot(seg) / max(seg.length_squared, 1e-6)
            if 0 < u < 0.85 and (c + seg * u - p).length < r + 0.25 * u * seg.length:
                return True                              # near the lens and inside the frame's width: it fills the frame
        if not cast and not tree and r < 0.35 and OBST_H.get((ox, oy, r), 0.0) >= LENS_H                 and (p - t).length > r + 0.35:
            # thin but tall (a guitar, a floor lamp's pole, 2026-12-05): in the way when it's right on the line to her
            u = (p - c).dot(seg) / max(seg.length_squared, 1e-6)
            if 0.05 < u < 0.85 and (c + seg * u - p).length < r + 0.2:
                return True
        if not cast and not tree and (r < 0.35 or (p - t).length < r + 0.35):   # small props, the furniture she stands at
            continue
        if tree and (p - c).length < r + 0.6:                       # a tree beside the lens fills half the frame
            return True
        u = max(0.0, min(0.85, (p - c).dot(seg) / max(seg.length_squared, 1e-6)))
        # a tree's leaves fill the frame, not just the line to her: the 9:16 frame is ~0.3 x distance wide each side
        reach = r + 0.25 * u * seg.length if tree else r * 0.85
        if (c + seg * u - p).length < reach:
            return True
    return False


def _clear_view(views, off, front=Vector((0.0, -1.0, 0.0)), seat_front=None):
    """views: [(camera centre, her position, frame)] over the shot (a tracking camera moves with her): the first
    camera offset - as given, then swung round her - from which nothing blocks any of them. front = the way the one
    filmed faces (a guest turned to her: "the camera's side" is theirs, not the world's -y - a guest's side shot
    swung round to their back, 2026-12-10). seat_front = the ways a seat faces ([] for none): never a camera behind it (a side
    shot of two on a couch swung round behind the backrest and filmed their backs, 2026-12-15)."""
    def clear(o):
        return not any(_view_blocked(c + o, t, fr) for c, t, fr in views) and not _behind_seat(o, seat_front)

    def behind(o):
        return o.x * front.x + o.y * front.y < -0.3
    if clear(off):
        return off
    turned = []
    for da in (0.45, -0.45, 0.9, -0.9, 1.3, -1.3):
        o = Vector((off.x * math.cos(da) - off.y * math.sin(da), off.x * math.sin(da) + off.y * math.cos(da), off.z))
        if clear(o):
            turned.append((behind(o) != behind(off), abs(da), o))   # stay on the camera's side of her (a lead camera: ahead of her)
    if turned:
        return min(turned, key=lambda x: x[:2])[2]
    # every side blocked (the park's trees all round a co-star's side shot: the frame was all leaves, 2026-12-03):
    # come in closer until nothing is between, the same way first
    for k in (0.75, 0.55, 0.4):
        for da in (0.0, 0.45, -0.45, 0.9, -0.9):
            o = Vector(((off.x * math.cos(da) - off.y * math.sin(da)) * k,
                        (off.x * math.sin(da) + off.y * math.cos(da)) * k, off.z))
            if clear(o):
                return o
    return off


# Map sets (a Source map region, blender_sets.map_geometry): a map's walls only face into its rooms, so a camera
# behind one sees straight through it - and the fixed camera distances (wide 6 m, tiny 11 m) put cameras behind
# the walls of small rooms (the user's test). A ray from her head to the camera; a wall in the way pulls the camera
# in to just inside it, and when that leaves too little room it swings round her to the most open side.
# Rooms too (2026-12-07): the back and left walls are solid boxes, and side / high / wide cameras that swung round
# her stood outside them - a flat wall slab filled a third to half of the frame in every indoor production video.
MAP_BVH = None
if (EP.get("set_recipe") or {}).get("map") or any(o.get("room_wall") for o in scene.objects):
    from mathutils.bvhtree import BVHTree
    bpy.context.view_layer.update()
    _mv, _mp = [], []
    for _o in [o for o in scene.objects if (o.get("map_mesh") or o.get("room_wall")) and o.type == "MESH"]:
        _base = len(_mv)
        _mv += [_o.matrix_world @ v.co for v in _o.data.vertices]
        _mp += [[_base + i for i in poly.vertices] for poly in _o.data.polygons]
    if _mp:
        MAP_BVH = BVHTree.FromPolygons(_mv, _mp)
WALL_PAD = 0.35            # the camera stays this far inside a wall
# a room (not a map, not outdoors): half its width - cameras stay SIDE_PAD in from the side walls
_rr = EP.get("set_recipe") or {}
ROOM_HW = (float((_rr.get("room") or [14.0, 12.0])[0]) / 2
           if any(o.get("room_wall") for o in scene.objects) and not _rr.get("map") else 0.0)
SIDE_PAD = 1.6
WALL_MIN = 1.6             # less room than this (wide shots): try another side of her
EYE = 1.2                  # the ray starts at her head height


def _wall_k(views, o):
    """The largest share (<= 1) of offset o the camera can keep in every view without passing a map wall."""
    k = 1.0
    for c, t, _fr in views:
        aim = Vector((t.x, t.y, t.z + EYE))
        to = Vector((c.x + o.x, c.y + o.y, c.z + o.z)) - aim
        L = to.length
        if L < 0.3:
            continue
        hit = MAP_BVH.ray_cast(aim, to.normalized(), L + WALL_PAD)
        if hit[0] is not None:
            k = min(k, max(0.0, (hit[3] - WALL_PAD) / L))
    return k


def _behind_seat(o, fronts):
    """fronts: the ways a camera may not be behind (the seat's, a fall's), [] for none."""
    return any(o.x * f.x + o.y * f.y < -0.3 for f in fronts or ())


def _wall_clear(views, off, reach=1.0, spins=(0.0,), seat_front=None):
    """off pulled in (and maybe swung round her) so no map wall stands between her and the camera. reach: how much
    further the move takes it (push_in starts 1.3 x out); spins: the angles an orbit sweeps through."""
    def rot(o, a):
        return Vector((o.x * math.cos(a) - o.y * math.sin(a), o.x * math.sin(a) + o.y * math.cos(a), o.z))

    def keep(o):
        far = Vector((o.x * reach, o.y * reach, EYE + (o.z - EYE) * reach))
        return min(_wall_k(views, rot(far, a)) for a in spins)

    def scaled(o, k):
        return Vector((o.x * k, o.y * k, EYE + (o.z - EYE) * k))
    full = Vector((off.x, off.y, 0.0)).length
    k = keep(off)
    if k >= 0.999:
        return off
    if full * k >= min(WALL_MIN, full * 0.6):
        return scaled(off, k)
    best = (full * k, off, k)
    for a in (0.45, -0.45, 0.9, -0.9, 1.4, -1.4, 2.0, -2.0, 2.6, -2.6):
        o = rot(off, a)
        if _behind_seat(o, seat_front):
            continue
        ko = keep(o)
        if full * ko > best[0] + 0.3:
            best = (full * ko, o, ko)
    return scaled(best[1], best[2])


rng = random.Random(3)
first_cam = None
# camera options from the look (run_episode copies them in): background blur, a slow slide instead of standing still
DOF = bool(EP.get("dof"))
GLIDE = bool(EP.get("glide"))
# a method video (method.drift): every line moves slowly - a still camera glides, an orbit or push-in goes half as far
DRIFT = bool(EP.get("drift"))
DRIFT_SOFT = 0.5
# f-stop by camera: the closer the shot, the softer the background (renders are small - wide open to show at all)
FSTOPS = {"closeup": 1.2, "macro": 1.0, "dramatic": 1.2, "fisheye": 2.0, "selfie": 1.4, "pov": 1.4,
          "medium": 1.8, "waist": 1.6, "side": 1.8, "low": 1.8, "high": 2.2, "lead": 1.8, "back": 1.8, "face_off": 1.6,
          "wide": 4.0, "tiny": 8.0, "silhouette": 4.0, "dutch": 1.4, "worm": 1.4, "top": 2.0}
GLIDE_SHARE = 0.14             # how far it slides: this share of the camera's distance, each way
# POV: the camera is your head. She leans in over you while she pats you, and part of the way on sad / loving lines;
# between that it only breathes. The motion runs on over the cuts, so a POV video is one long look.
POV_NEAR, POV_SOFT = 0.55, 0.15      # how much nearer she gets, as a share of the camera's distance
pov_near = pov_up = 0.0
POV_TURN = 0.35                      # seconds your head takes to turn to whoever speaks next
pov_aim, POV_PAIR = None, {}         # what the last POV shot looked at; speaker -> the middle between them and her
pov_last = None                      # the last POV shot: her height only carries over from the shot right before
SHOT_CAMS = []
DESK_CAMS = ("desk_front", "desk_close")
CAM_POS = {}         # frame -> camera position (particles fill the space the camera sees)


def cam_spans():
    """(shot index, the shot as filmed, first frame, frames) of each camera: one a shot, but a Desk line whose picture comes
    late (visuals.film: monitor, her own camera) is on her until the picture's frame, then on the monitor alone."""
    import blender_visuals
    for si, shot in enumerate(SHOTS):
        f0, n = shot_info[si]["f0"], shot_info[si]["n"]
        if not (shot.get("monitor") and shot.get("camera") != "screen"):
            yield si, shot, f0, n
            continue
        cut = blender_visuals.frames(shot["visual_on"], n, FPS)[0]
        if cut:
            yield si, {k: v for k, v in shot.items() if k != "monitor"}, f0, cut
        yield si, {**shot, "camera": "screen", "move": "static"}, f0 + cut, n - cut


for si, shot, f0, n in cam_spans():
    name = shot.get("camera", "medium")
    board = BOARD if name == "screen" and not _is_cutaway(shot) else None
    if name == "screen" and not board:
        name = "waist"
    if name not in CAMS and not board:
        raise SystemExit(f"Unknown camera '{name}'. Available: {', '.join(CAMS)}")
    off, aim, lens = CAMS["waist" if board else name]
    SP = TRACKS.get(speaker_of(shot)) or CAST_TRACKS.get(speaker_of(shot)) or TRACKS[PRIMARY]   # whoever speaks
    srig = SP["rig"]
    if name == "pov":                        # your eyes stay in front of her and turn to whoever speaks (if they're here)
        apart = (SP["loc"][shot_info[si]["f0"] + shot_info[si]["n"] - 1]
                 - TRACKS[PRIMARY]["loc"][shot_info[si]["f0"] + shot_info[si]["n"] - 1]).length
        if apart > 10:
            srig = TRACKS[PRIMARY]["rig"]
        elif 0 < apart < 0.7:                # right beside her (after a hug): both in the picture
            if speaker_of(shot) not in POV_PAIR:
                mid = POV_PAIR[speaker_of(shot)] = empty(f"pov_pair_{speaker_of(shot)}", None, (0, 0, 0))
                for rig_, share in ((TRACKS[PRIMARY]["rig"], 1.0), (srig, 0.5)):
                    c = mid.constraints.new("COPY_LOCATION")
                    c.target, c.influence = rig_.aim_head, share
            srig = types.SimpleNamespace(aim_head=POV_PAIR[speaker_of(shot)])
        SP = TRACKS[PRIMARY]
    loc_of = SP["loc"]
    off = Vector(zoomed(off, aim, float(shot.get("zoom", 1.0)))) * SP["cam_scale"]
    if aim == "head" and SP.get("head_dist", 1.0) != 1.0:      # a bigger head: same framing from further back
        off = Vector((off.x * SP["head_dist"], off.y * SP["head_dist"], off.z))
    f1 = f0 + n - 1
    seat_ = SEATS.get(si)
    seat_front = [Vector((math.sin(seat_[1]), -math.cos(seat_[1]), 0.0))] if seat_ else []
    fell = next((t_["fall"][f1] for t_ in [SP] + list(CAST_TRACKS.values()) if f1 in t_.get("fall", {})), None)
    if fell is not None:                     # someone lies on the floor: never filmed from the feet end
        seat_front.append(Vector((math.sin(fell), -math.cos(fell), 0.0)))      # (nor from behind the seat she sits on)
    if SP is not TRACKS[PRIMARY] and SP.get("yaw"):
        # she talks to the camera, so her cameras sit on the camera side (-y). Someone else who speaks faces the
        # person they talk to: turn the camera offset with them, or it films the back of their head - and swing it
        # further round when she would stand between the camera and them (it filmed her back instead).
        fm = (f0 + f1) // 2
        a0 = SP["yaw"].get(f1, SP["yaw"].get(fm, 0.0))     # where they settle: mid-shot they may still be walking in
        sp_at = SP["loc"][fm].copy()
        sp_at.z = 0.0
        # everyone else on stage can stand in the way, not only her: Rosie covered Mom on Mom's lines (2026-12-15)
        others = [Vector((q.x, q.y, 0.0)) for t_ in list(TRACKS.values()) + list(CAST_TRACKS.values())
                  if t_ is not SP for q in [t_["loc"].get(fm)] if q is not None and q.z > -10]
        best_off = None
        for da in (0.0, 0.5, -0.5, 0.9, -0.9, 1.3, -1.3, 1.7, -1.7):
            a = a0 + da
            o = Vector((off.x * math.cos(a) - off.y * math.sin(a), off.x * math.sin(a) + off.y * math.cos(a), off.z))
            if fell is not None and _behind_seat(o, seat_front):
                continue
            cam_at = sp_at + Vector((o.x, o.y, 0.0))
            # someone is in the way when they stand nearer the lens than the speaker and inside the frame's width (a
            # vertical frame is narrow: ~0.3 rad each side) - "0.55 m off the sight line" let her back fill half of
            # their medium shots (production 2026-12-07); a far camera (wide...) only must not let them cover the speaker
            if not any(in_way(sp_at - cam_at, q - cam_at, 0.12 if name in ("wide", "tiny", "high", "top") else 0.36)
                       for q in others):
                best_off = o
                break
        off = best_off or Vector((off.x * math.cos(a0) - off.y * math.sin(a0),
                                  off.x * math.sin(a0) + off.y * math.cos(a0), off.z))
    if seat_ and seat_[1] and SP is TRACKS[PRIMARY]:
        # on a sofa that faces another way than the usual camera side: the cameras turn with it
        a0 = seat_[1]
        off = Vector((off.x * math.cos(a0) - off.y * math.sin(a0), off.x * math.sin(a0) + off.y * math.cos(a0), off.z))
    # she sits: a camera down at seat height looks up her skirt - never below SEAT_CAM_Z (low / pov go up), moves included
    seat_z = SEAT_CAM_Z * SP["cam_scale"] if seat_ or shot.get("action") in {"sit", *LEGS_UP} else -math.inf
    off = Vector((off.x, off.y, max(off.z, seat_z)))
    if OFF_GROUND & {shot.get("action"), *(a.get("anim") for a in shot.get("actions") or [] if isinstance(a, dict))} \
            and name != "pov" and math.hypot(off.x, off.y) < 3.6 and off.z < JUMP_CAM_Z * SP["cam_scale"]:
        off = Vector((off.x, off.y, JUMP_CAM_Z * SP["cam_scale"]))
    if name == "lead":
        # the camera goes ahead of her along the walk and looks back, so a walk away from the usual camera shows
        # her face (the side/back cameras showed her three-quarters from behind)
        d = loc_of[f1] - loc_of[f0]
        d.z = 0.0
        if d.length > 0.5:
            d.normalize()
            side = Vector((d.y, -d.x, 0.0))
            off = Vector((d.x * off.y + side.x * off.x, d.y * off.y + side.y * off.x, off.z))
    if name == "side" and shot.get("action") == "point" and shot.get("at") is not None:
        # pointing at something behind her is filmed from the side (autodirect) - from the side the thing is on,
        # or her body hides the arm that points
        tgt = point_target(shot["at"], loc_of[f0])
        if tgt is not None and (1.0 if tgt.x - loc_of[f0].x > 0 else -1.0) * off.x < 0:   # dead behind = her right (a_point)
            off = Vector((-off.x, off.y, off.z))
    center = (loc_of[f0] + loc_of[f1]) / 2
    if shot.get("move", "static") == "static" and (loc_of[f1] - loc_of[f0]).length > 0.8:
        # she walks during a still shot: set the camera up from the end of the walk nearest to it, so walking
        # toward the camera ends at the shot's normal distance (from the middle she walked almost into the lens)
        o = Vector((off.x, off.y, 0.0))
        near = min((loc_of[f0], loc_of[f1]), key=lambda q: ((center + o) - q).length)
        if ((center + o) - near).length < o.length - 0.3:
            center = near.copy()
    center.z = max(0.0, min(loc_of[f0].z, loc_of[f1].z) * 0.85)    # up in the air: the camera comes along
    if name == "pov":
        center.z = 0.0                       # (pov_up below does it)
    aim_obj = (srig.aim_head if aim == "head" else
               getattr(srig, "aim_chest", None) or srig.aim_head if aim == "chest" else srig.aim_body)
    if WALK_OFF.get("home") is not None and (shot.get("walk_off") or shot.get("empty") or shot.get("walk_in")) \
            and not _is_cutaway(shot):           # her walk off, the empty stage, her way back: where she stood, held
        center = Vector((WALK_OFF["home"].x, WALK_OFF["home"].y, 0.0))
        aim_obj = empty(f"home{si}", None, (center.x, center.y, 0.9))
    on_stage = [t_ for t_ in TRACKS.values() if t_["loc"][f0].z > -10]      # (a co-star who comes on later isn't)
    came = [p for (w, k), p in ENTER_SPOT.items() if k == si]
    guest = SP not in TRACKS.values() and SP["loc"][f1].z > -10        # a guest speaks...
    guest_in = guest and si in blender_cast.FOCUS and (blender_cast.FOCUS[si] - SP["loc"][f1]).length < 0.3     # ... as they come on
    arrives = (bool(came) or guest_in) and name in ENTER_CAMS
    both = (bool(shot.get("both")) or name == "face_off") and (len(on_stage) > 1 or guest) and not arrives
    if shot.get("stroll") and len(on_stage) > 1 and not both and name not in ("closeup", "macro", "dramatic"):
        # walking side by side: frame the pair (aimed at her, the one beside her was cut off by the frame's edge)
        loc_of = {fr: sum((t_["loc"][fr] for t_ in on_stage), Vector()) / len(on_stage)
                  for fr in range(f0, f1 + 1)}
        off = Vector((off.x * 1.2, off.y * 1.2, off.z))
        center = (loc_of[f0] + loc_of[f1]) / 2
        if shot.get("move", "static") == "static" and (loc_of[f1] - loc_of[f0]).length > 0.8:
            o = Vector((off.x, off.y, 0.0))
            center = min((loc_of[f0], loc_of[f1]), key=lambda q: ((center + o) - q).length).copy()
        center.z = 0.0
        aim_obj = empty(f"duo{si}", None, (0, 0, 0))
        for fr in range(f0, f1 + 1):
            aim_obj.location = loc_of[fr] + Vector((0, 0, 1.3 if aim == "head" else 0.95))
            aim_obj.keyframe_insert("location", frame=fr)
    if both:                                  # "both": the speaker and everyone else in one frame
        mid_f = f1 if came else (f0 + f1) // 2
        mids = [t_["loc"][mid_f].copy() for t_ in on_stage]
        if SP not in TRACKS.values() and SP["loc"][mid_f].z > -10:
            mids.append(SP["loc"][mid_f].copy())   # a guest speaking in a two-shot is in it too (Mom was left out)
        for m_ in mids:
            m_.z = 0.0
        center = sum(mids, Vector()) / len(mids)
        # a two-shot: look across the line between them from the camera side, far enough back for all of them
        # (a 9:16 frame at ~30 mm is about 0.6 x the distance wide)
        a_, b_ = max(((p, q) for p in mids for q in mids), key=lambda pq: (pq[0] - pq[1]).length)
        span = (a_ - b_).length
        perp = Vector((-(a_ - b_).y, (a_ - b_).x, 0.0)).normalized() if span > 0.3 else Vector((0.0, -1.0, 0.0))
        if perp.y > 0:
            perp = -perp                      # stay on the camera side of them
        dist = (max(2.3, (span + 0.9) / 0.6) if seat_ else max(3.0, (span + 1.2) / 0.6) if CLOSE_PAIR
                else max(4.0, (span + 1.6) / 0.6))          # side by side on a sofa: a close two-shot
        low = 0.3 if seat_ and seat_[2] > 0.15 else 0.6 if seat_ else 0.0     # sitting: heads lower
        if len(mids) > 2:
            # three or more: turn round them to where they stand furthest apart in the frame (Rosie stood right in
            # front of Mom, 2026-12-15); a turn costs a little, so the straight view wins when it's about as good
            def spread_(da):
                pv = Vector((perp.x * math.cos(da) - perp.y * math.sin(da), perp.x * math.sin(da) + perp.y * math.cos(da), 0.0))
                cam_ = center + pv * dist
                return min((p_ - cam_).angle(q_ - cam_) for i_, p_ in enumerate(mids) for q_ in mids[i_ + 1:]), pv
            sp0 = spread_(0.0)[0]
            da = max((x_ * 0.15 for x_ in range(-8, 9)), key=lambda d_: spread_(d_)[0] - 0.02 * abs(d_))
            if spread_(da)[0] > sp0 + 0.02:
                print(f"[cam] shot {si}: turned {da:+.2f} rad round the group - closest two now {spread_(da)[0]:.2f} rad apart (was {sp0:.2f})")
                perp = spread_(da)[1]
        off = Vector((perp.x * dist, perp.y * dist, 1.7 - low))
        lens = 28                             # the distance above assumes a wide lens, whatever the shot's camera
        aim_obj = empty(f"both{si}", None, (center.x, center.y, 1.0 - low))
        if shot.get("move") == "follow":
            # walking together (a stroll's two-shot): camera AND aim travel with the pair - an aim fixed at the
            # shot's middle looked at an empty path for the first second of a long last shot (2026-12-05)
            loc_of = {fr: sum((t_["loc"][fr] for t_ in on_stage), Vector()) / len(on_stage)
                      for fr in range(f0, f1 + 1)}
            for fr in range(f0, f1 + 1):
                aim_obj.location = Vector((loc_of[fr].x, loc_of[fr].y, 1.0 - low))
                aim_obj.keyframe_insert("location", frame=fr)
        if name == "face_off":
            # in profile, face to face (fix_faces turns them to each other): at head height, tight on the two heads
            # (a 9:16 frame at 35 mm is ~0.48 x the distance wide)
            dist = max(2.0, (span + 0.6) / 0.48)
            off = Vector((perp.x * dist, perp.y * dist, 1.45 - low))
            lens = 35
            aim_obj = empty(f"both{si}", None, (center.x, center.y, 1.32 - low))
    focus = blender_cast.FOCUS.get(si) if EP.get("cast") else None
    flat = lambda q: Vector((q.x, q.y, 0.0))  # noqa: E731
    # a guest who talks and she are whole in each other's shots too, or not in them (Mom was half a body at the edge)
    talk = [t_ for w_, t_ in CAST_TRACKS.items() if any(speaker_of(x) == w_ for x in SHOTS)] if EP.get("cast") else []
    near = [flat(t_["loc"][f1]) for t_ in ([TRACKS[PRIMARY]] if guest else []) + talk if t_ is not SP and t_["loc"][f1].z > -10]
    if arrives:                               # her, whoever walks in, and who speaks or what is shown meanwhile
        pts = [flat(TRACKS[PRIMARY]["loc"][f1]), *map(flat, came)] + ([flat(focus)] if focus is not None else [])
        pts += [q for q in [flat(SP["loc"][f1])] if SP["loc"][f1].z > -10 and all((q - p).length > 0.1 for p in pts)]
        if not came:                          # (a co-star's walk starts just outside the frame: not a wider one)
            pts = whole_too(pts, near, lambda ps: arrival_view(si, ps)[:2], arrival_view(si, pts)[2])
        center, off, lens = arrival_view(si, pts)
        off.z = max(off.z, seat_z)
        way_off = off
        aim_obj = empty(f"focus{si}", None, (center.x, center.y, 0.95))
    elif came and not both and SP is not TRACKS[PRIMARY]:
        center = Vector((*SP["loc"][f1][:2], center.z))       # (their own close-up: not from halfway along the walk)
    elif focus is not None and not both and name in ("wide", "medium", "high", "low") and shot.get("move") != "follow":
        # frame her and whoever just arrived
        if shot.get("act") and focus.x < center.x:     # a prop that acts on her other side: from that side, as on her right
            off.x = -off.x                             # (from the wrong one the row's first block hid the rest)
        center, off = frame_all(off, lens, whole_too([flat(center), flat(focus)], near, lambda ps: frame_all(off, lens, ps), lens))
        aim_obj = empty(f"focus{si}", None, (center.x, center.y, 0.95))
    elif near and not both and name in (*ENTER_CAMS, "side") and shot.get("move") != "follow" and keeps_still(loc_of, f0, f1):
        roomy = roomy_side if name == "side" and shot.get("action") != "point" else lambda _, o: o
        off = roomy(center, off)
        def seen(ps):                         # (in a room a wall holds the side camera nearer: the guest was cut there only)
            mid, o = frame_all(off, lens, ps) if len(ps) > 1 else (ps[0], off)
            return mid, off_walls(mid, roomy(mid, o))
        pts = whole_too([flat(center)], near, seen, lens, (0.0, 0.3, -0.3) if shot.get("move") == "orbit" else (0.0,))
        if len(pts) > 1 and not cut_off(pts[0], *seen(pts), lens):       # (a 7 m room is too narrow for two: whoever speaks stays whole)
            center, off = frame_all(off, lens, pts)
            aim_obj = empty(f"focus{si}", None, (center.x, center.y, 0.95))
    cut = blender_cast.CUT.get(si) if EP.get("cast") else None
    near_fire = blender_fire.close_up(types.SimpleNamespace(**globals()), si) if shot.get("see_fire") == name and not cut else None
    if near_fire:              # what just caught fire, near (no clear view of it: the wide shot)
        cut = near_fire
        center, off, aim_obj, lens = (cut[k] for k in ("center", "off", "target", "lens"))
    elif cut:                    # cutaway: frame the subject, three-quarter and a little low; follow it if it moves
        # a 9:16 frame at ~32 mm sees about 0.63 x distance across and 1.12 x distance up
        w, h = cut.get("w", cut["r"] * 2), cut["h"]
        dist = max(0.8 if cut.get("part") else 1.4, w * 0.8 / 0.63, h * 1.5 / 1.12)   # wide things run off the sides
        if cut.get("verb") == "fly_by":
            dist = max(dist * 1.3, 3.0)      # the camera follows it across (TRACK_TO), so it can stay close
        elif cut["moving"]:
            dist *= 1.2
        else:                    # a big thing's front is well in front of its middle: a house was filmed as a door and half a wall
            dist += 1.6 * max(0.0, cut["r"] - 0.6)
        center = cut["center"].copy()
        center.z = float(cut.get("z", 0.0))         # a part of an explainer object can be up off the ground
        off = Vector((0.3 * dist, -dist, max(0.22, 0.55 * h)))      # small things: a low, macro-ish angle
        if shot.get("cut_close") and dist <= 1.4:   # a mystery's object (method.show_object): near enough to fill the picture
            dist = max(0.3, w / 0.63, h * 1.5 / 1.12)
            off = Vector((0.15 * dist, -0.5 * dist, dist)) if h < 0.4 * w else Vector((0.25 * dist, -dist, 0.6 * h))    # (a map lies flat: from above)
        aim_obj = cut["target"]
        lens = 32 if name in ("wide", "medium", "side", "high", "low", "back", "lead") else lens
    if name == "side" and ROOM_HW and not cut and not both and shot.get("action") != "point":
        # near the wall the side camera stands at, the walls squeezed it round to her front (0.8 m to the side at the
        # right mark, 2026-12-15): film her from the other side, where there is room (both walls are furnished now)
        off = roomy_side(center, off)
    if board and shot.get("monitor"):          # the Desk's monitor alone, straight on and level; she talks over it
        import blender_visuals
        wide = board["w"] / MONITOR_FILL
        d = MONITOR_LENS * wide / (36 * blender_visuals.FRAME) * (MONITOR_ASIDE if shot.get("aside") else 1.0)
        center, off = Vector((*blender_visuals.out_of(board, 0.0, d), 0.0)), Vector((0.0, 0.0, board["pos"][2]))
        v_, lens = {"shift": 0.0, "side": 0.0}, MONITOR_LENS
        aim_obj = empty(f"board{si}", None, (*blender_visuals.out_of(board, 0.0, 0.0), board["pos"][2]))
        print(f"[cam] shot {si + 1}: the monitor, {d:.1f} m off")
    elif board:
        import blender_visuals
        fm, far = (f0 + f1) // 2, 11.0
        scene.frame_set(fm)
        top = srig.aim_head.matrix_world.translation.z + 0.3 * SP["cam_scale"]
        her = (*blender_visuals.local(board, *loc_of[fm][:2]), top, 0.45 * top)
        heads = [(*blender_visuals.local(board, q.x, q.y), q.z + blender_visuals.HEAD) for t_ in [*TRACKS.values(), *CAST_TRACKS.values()]
                 if t_ is not SP for q in (t_["loc"].get(fr) for fr in (f0, fm, f1)) if q is not None and q.z > -10]
        size = [board["w"], *(board["pos"][2] + sg * board["h"] / 2 for sg in (-1, 1))]
        while True:
            blocks = blender_visuals.things(EP["set_recipe"], board)
            v_ = blender_visuals.view(*size, her, heads, blocks, far)
            if shot.get("aside"):                # several in a row: not the same framing again
                w_ = blender_visuals.view(*size, her, heads, blocks, far, other=v_["u"])
                v_ = w_ if w_["score"] > v_["score"] - 0.6 else v_
            center, off = Vector((*blender_visuals.out_of(board, v_["u"], v_["n"]), 0.0)), Vector((0.0, 0.0, v_["z"]))
            way = center + off - Vector(board["pos"])
            hit = MAP_BVH.ray_cast(Vector(board["pos"]) + way.normalized() * 0.1, way.normalized(), way.length) if MAP_BVH else (None,)
            if hit[0] is None or far < 11:       # (once: a wall only ever shortens it)
                break
            far = max(1.0, hit[3] - WALL_PAD)
        lens = v_["lens"]
        aim_obj = empty(f"board{si}", None, (*blender_visuals.out_of(board, v_["u"], her[1]), v_["z"]))
        print(f"[cam] shot {si + 1}: the {board['style']} surface and whoever speaks, {v_['n']:.1f} m off, {lens:.0f} mm")
    if not cut and not board and OBST and name not in DESK_CAMS:     # (the desk cameras are framed on that place)
        # furniture between the camera and the speaker (the post office counter filled half a side shot): swing the
        # camera round her to the nearest clear angle
        fm = (f0 + f1) // 2
        if arrives:
            views = [(center, q, f1) for q in pts]
        elif both and shot.get("move") != "follow":        # a two-shot: the pair's middle (a park tree filled one, 2026-12-03)
            views = [(center, center, fr) for fr in (f0, fm, f1)]
        elif shot.get("move") == "follow":               # the camera travels with her: check along the way
            views = [(loc_of[fr], loc_of[fr], fr) for fr in (f0, fm, f1)]
        else:
            views = [(center, loc_of[fr], fr) for fr in (f0, fm, f1)]
        fy = SP["yaw"].get(f1, 0.0) if SP is not TRACKS[PRIMARY] and SP.get("yaw") and not both and not arrives else 0.0
        IN_SHOT[:] = pts if arrives else [Vector((m_.x, m_.y, 0.0)) for m_ in mids] if both else []
        off = _clear_view(views, off, Vector((math.sin(fy), -math.cos(fy), 0.0)), seat_front)
        if arrives:                          # swung round, the camera may see where their walk starts: another clear angle
            starts = [TRACKS[w]["loc"][f0] for w, k in ENTER_SPOT if k == si]
            off = next((o for k in (1.0, 0.8) for da in (0.0, 0.25, -0.25, 0.5, -0.5, 0.8, -0.8)
                        for o in [turn_z((way_off.x * k, way_off.y * k, way_off.z), da)]
                        if not any(in_frame(q, center, o, lens) for q in starts) and not _behind_seat(o, seat_front)
                        and not any(_view_blocked(center + o, q, f1) for q in pts)), off)
        IN_SHOT[:] = []
    move_ = shot.get("move", "static")
    sweep = {"reach": 1.3 if move_ in ("push_in", "pull_out") else 1.0,
             "spins": (-0.6, 0.0, 0.6) if move_ == "orbit" else (0.0,), "seat_front": seat_front}
    if MAP_BVH is not None and not cut and not board:
        fm = (f0 + f1) // 2
        if arrives:
            views = [(center, q, f1) for q in pts]
        elif move_ == "follow":
            views = [(loc_of[fr], loc_of[fr], fr) for fr in (f0, fm, f1)]
        else:
            views = [(center, loc_of[fr], fr) for fr in (f0, fm, f1)]
        before = off.copy()
        off = _wall_clear(views, off, **sweep)
        if (off - before).length > 0.05:
            print(f"[cam] shot {si + 1} ({name}): a wall in the way - camera "
                  f"{Vector((before.x, before.y, 0)).length:.1f} m -> {Vector((off.x, off.y, 0)).length:.1f} m from her")
    if ROOM_HW and not cut and not board and abs(center.x + off.x) > ROOM_HW - SIDE_PAD:
        # inside a room the camera keeps clear of the side walls: 0.5 m from one it looked along the wall, a flat
        # slab over a third of the frame (every indoor production video, 2026-12-07)
        was, off = off, off_walls(center, off)
        print(f"[cam] shot {si + 1} ({name}): too near a side wall - camera moved {abs(was.x - off.x):.1f} m in")
    if name == "side" and not cut and not both and fell is None and shot.get("action") != "point" \
            and move_ != "follow" and keeps_still(loc_of, f0, f1):
        # whoever stands beside the one filmed is right behind them from the side; a guest's own side camera is turned
        # with them, so it stands behind her: round to where both are seen, from the front
        folk = [SP] + [t_ for t_ in (*TRACKS.values(), *CAST_TRACKS.values()) if t_ is not SP and t_["loc"][f1].z > -10]
        at = [flat(t_["loc"][f1]) for t_ in folk]
        pts = [q for q in at if (q - at[0]).length < BESIDE and in_frame(q, center, off, lens)]
        def from_behind(who, mid, o):
            yaw = who["yaw"].get(f1, 0.0)
            return _behind_seat(flat(mid + o - who["loc"][f1]).normalized(), [Vector((math.sin(yaw), -math.cos(yaw), 0.0))])
        def settle(mid, o):
            if MAP_BVH is not None:
                o = _wall_clear([(mid, q, f1) for q in pts], o, **sweep)
            return off_walls(mid, o)
        def fits(mid, o, least):
            turns = (0.0, 0.3, -0.3) if move_ == "orbit" else (0.0,)
            return not (hides(pts, mid, o, least) or any(hides(pts, mid, turn_z(o, da)) for da in turns)
                        or any(cut_off(q, mid, o, lens, turns) for q in at) or not all(in_frame(q, mid, o, lens) for q in pts)
                        or any(from_behind(t_, mid, o) for t_, q in zip(folk, at) if q in pts)
                        or _behind_seat(o, seat_front) or any(_view_blocked(mid + o, q, f1) for q in pts))
        if hides(pts, center, off) or guest and flat(TRACKS[PRIMARY]["loc"][f1]) in pts and from_behind(TRACKS[PRIMARY], center, off):
            IN_SHOT[:] = pts
            # three or more hardly ever stand that far apart from anywhere: then nobody hidden is enough (Mom spoke behind her back)
            found = next(filter(None, (turned_apart(pts, off, lens, settle, lambda mid, o: fits(mid, o, least))      # noqa: B023
                                       for least in ((APART, COVERS) if len(pts) > 2 else (APART,)))), None)
            IN_SHOT[:] = []
            if found:
                center, off = found
                aim_obj = empty(f"beside{si}", None, (center.x, center.y, 0.95))
            print(f"[cam] shot {si + 1} (side): someone beside them is hidden or seen from behind - "
                  + ("turned to where all are seen" if found else "no better place, left as it is"))
    if fell is not None and not cut and not board and _behind_seat(off, seat_front):
        head = seat_front[-1]                # the head end, or as near to it as her seat allows
        off = next((o for da in (0.0, 0.4, -0.4, 0.8, -0.8, 1.2, -1.2, 1.5, -1.5) for o in [Vector((
            (head.x * math.cos(da) - head.y * math.sin(da)) * 2.4, (head.x * math.sin(da) + head.y * math.cos(da)) * 2.4,
            1.8))] if not _behind_seat(o, seat_front)), Vector((head.x * 2.4, head.y * 2.4, 1.8)))
        print(f"[cam] shot {si + 1} ({name}): moved round to the head end of the fall")
    cd = bpy.data.cameras.new(f"cam{si}")
    cd.lens = lens
    if not cut:
        cd.shift_y = v_["shift"] if board else HEADROOM.get(name, 0.0)
        if board:
            cd.shift_x = -v_["side"] * 9 / 16        # (both in shares of the longer side)
    cd.clip_start, cd.clip_end = 0.05, 300
    if DOF and not board:
        try:
            cd.dof.use_dof = True
            cd.dof.focus_object = aim_obj
            cd.dof.aperture_fstop = FSTOPS.get(name, 2.0)
        except Exception as e:
            print(f"[cam] no depth of field: {e}")
    cam = bpy.data.objects.new(f"cam{si}_{name}", cd)
    scene.collection.objects.link(cam)
    if name in CAM_ROLL:
        # a tilted camera: TRACK_TO keeps the horizon level, so it starts turned at her and rolled, and a DAMPED_TRACK
        # (the smallest turn that keeps her centred) keeps the roll
        look = Vector((0, 0, 1.45 if aim == "head" else 0.9)) * SP["cam_scale"] - off
        roll = CAM_ROLL[name] * (1 if si % 2 == 0 else -1)
        cam.rotation_mode = "QUATERNION"
        cam.rotation_quaternion = look.to_track_quat("-Z", "Y") @ Quaternion((0, 0, 1), roll)
        con = cam.constraints.new("DAMPED_TRACK")
        con.target = aim_obj
        con.track_axis = "TRACK_NEGATIVE_Z"
    else:
        con = cam.constraints.new("TRACK_TO")
        con.target = aim_obj
        con.track_axis, con.up_axis = "TRACK_NEGATIVE_Z", "UP_Y"
    move = "static" if board or arrives else shot.get("move", "static")
    glide_k = 1.0
    falls = shot.get("action") == "trip" or any(e.get("do") == "trip" for e in shot.get("events") or [])
    if move == "static" and (GLIDE or DRIFT and not falls) and not cut and not board and not arrives and name != "pov":
        move = "glide"
        # the slide's two ends checked like the still spot (a prop, a tree, a cast member, a map wall): a shorter slide,
        # else none (2026-12-05: a glide could pass right by a prop)
        side = Vector((-off.y, off.x, 0.0))
        if side.length > 1e-6:
            span = GLIDE_SHARE * Vector((off.x, off.y, 0.0)).length
            fm = (f0 + f1) // 2
            for k in (1.0, 0.5, 0.0):
                ends = [off + side.normalized() * span * k * sg for sg in (-1, 1)]
                bad = any(_view_blocked(center + e, loc_of[fr], fr) for e in ends for fr in (f0, fm, f1))
                if not bad and MAP_BVH is not None:
                    bad = any((_wall_clear([(center, loc_of[fm], fm)], e) - e).length > 0.05 for e in ends)
                if not bad:
                    glide_k = k
                    break
            else:
                glide_k = 0.0
            if glide_k < 1.0:
                print(f"[cam] shot {si + 1} ({name}): the glide is {'shorter' if glide_k else 'off'} - something in the way")
            if not glide_k:
                move = "static"
    orbit_a = 0.6
    if move == "orbit" and not cut and name != "pov":
        # the set's own things along the way round (a book cart, a desk, barrels came into the lens): a shorter orbit,
        # else a push-in when its far start is clear, else the still camera
        def way_clear(o, fr):
            t = center if both else loc_of[fr]
            return not _view_blocked(center + o, t, fr) and not _behind_seat(o, seat_front)
        IN_SHOT[:] = [Vector((m_.x, m_.y, 0.0)) for m_ in mids] if both else []
        for orbit_a in [a * (DRIFT_SOFT if DRIFT else 1) for a in (0.6, 0.4, 0.2, 0.0)]:
            if orbit_a and all(way_clear(Vector((off.x * math.cos(a) - off.y * math.sin(a),
                                                 off.x * math.sin(a) + off.y * math.cos(a), off.z)), round(lerp(f0, f1, u)))
                               for u in (k / 12 for k in range(13)) for a in [lerp(-orbit_a, orbit_a, u)]):
                break
        if not orbit_a:
            far = off * 1.3
            move = "push_in" if way_clear(far, f0) and (MAP_BVH is None or (_wall_clear(
                [(center, loc_of[f0], f0)], far) - far).length < 0.05) else "static"
        IN_SHOT[:] = []
        if orbit_a < 0.6 * (DRIFT_SOFT if DRIFT else 1):
            print(f"[cam] shot {si + 1} ({name}): the orbit is " + ("shorter" if orbit_a else f"a {move}") + " - something in the way")
    if name == "pov" and move in ("static", "shake") and not cut:
        pat = SP.get("pat", {})
        want = POV_NEAR if f1 in pat else POV_SOFT if shot.get("expression") in ("sad", "blush") \
            or shot.get("emote") == "heart" else 0.0
        for fr in range(f0, f1 + 1):
            # she hops or floats up: your head goes up with her, a moment ahead - never from under her skirt
            hop = min(loc_of[fr].z + 0.35, max(loc_of[f].z for f in range(fr, min(TOTAL, fr + round(0.4 * FPS)) + 1)))
            if pov_last != si:
                if pov_last != si - 1:
                    pov_up, pov_aim = hop, None
                pov_last = si
            pov_near += (want - pov_near) * min(1.0, (5 if want == POV_NEAR else 3.5) / FPS)     # (near before the first touch)
            pov_up += (hop - pov_up) * min(1.0, 8 / FPS)
            dip = pat.get(fr, 0.0) * pov_near / POV_NEAR
            cam.location = center + Vector((off.x * (1 - pov_near), off.y * (1 - pov_near), off.z + pov_up - 0.02 * dip))
            if move == "shake":
                cam.location += Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))) * 0.06
            cam.keyframe_insert("location", frame=fr)
            CAM_POS[fr] = cam.location.copy()
            cd.shift_y = HEADROOM["pov"] + 0.1 * pov_near / POV_NEAR - 0.06 * dip + 0.004 * math.sin((fr - 1) / FPS * 1.6)
            cd.keyframe_insert("shift_y", frame=fr)
        steps = min(round(POV_TURN * FPS), n)
        if pov_aim not in (None, aim_obj) and f0 - 1 in CAM_POS and steps > 2 \
                and (CAM_POS[f0] - CAM_POS[f0 - 1]).length < 0.3:
            # the same spot, someone else speaks: your head turns to them instead of a cut (too few frames = there at once)
            was = cam.constraints.new("TRACK_TO")
            was.target, was.track_axis, was.up_axis = pov_aim, "TRACK_NEGATIVE_Z", "UP_Y"
            cam.constraints.move(1, 0)
            for k in range(steps):
                con.influence = smooth((k + 1) / steps)
                con.keyframe_insert("influence", frame=f0 + k)
        pov_aim = aim_obj
    elif move == "static":
        cam.location = center + off
        for fr in range(f0, f1 + 1):
            CAM_POS[fr] = (center + off).copy()
    else:
        for fr in range(f0, f1 + 1):
            u = (fr - f0) / max(1, f1 - f0)
            o = off.copy()
            base = center
            if move == "push_in":
                o *= lerp(1.3, 0.9, smooth(u)) if not DRIFT else lerp(1 + 0.3 * DRIFT_SOFT, 1 - 0.1 * DRIFT_SOFT, smooth(u))
            elif move == "pull_out":
                o *= lerp(0.8, 1.3, smooth(u))
            elif move == "orbit":
                a = lerp(-orbit_a, orbit_a, u)
                o = Vector((o.x * math.cos(a) - o.y * math.sin(a), o.x * math.sin(a) + o.y * math.cos(a), o.z))
            elif move == "follow":
                base = loc_of[fr].copy()
                base.z = 0
            elif move == "glide":            # sideways across her, one way on even shots, back on odd ones
                side = Vector((-o.y, o.x, 0.0))
                if side.length > 1e-6:
                    span = GLIDE_SHARE * glide_k * Vector((o.x, o.y, 0.0)).length * (1 if si % 2 == 0 else -1)
                    o = o + side.normalized() * lerp(-span, span, smooth(u))
            elif move == "shake":
                o += Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))) * 0.06
            o.z = max(o.z, seat_z)               # (push_in ends nearer, pull_out starts nearer: lower too)
            cam.location = base + o
            cam.keyframe_insert("location", frame=fr)
            CAM_POS[fr] = (base + o).copy()
    m = scene.timeline_markers.new(f"shot{si}", frame=f0)
    m.camera = cam
    SHOT_CAMS.append((cam, f0, f1))
    first_cam = first_cam or cam
scene.camera = first_cam
import blender_hems
blender_hems.lift(types.SimpleNamespace(**globals()))

# >>> byhand: run_episode.picture_key leaves these lines out (byhand.py counts there in a video that has `hand`)
import types as _types
import byhand         # what was moved by hand in the 3D view: here, so that all that follows goes by the new places
byhand.build(_types.SimpleNamespace(**globals()))
# <<< byhand
# drawn props (sprites) turn to face whichever camera is live: one locked-track per shot camera, switched on
# only during its shot (constant keys so there's no in-between)
try:
    bpy.context.preferences.edit.keyframe_new_interpolation_type = "CONSTANT"
except Exception:
    pass
for ob in [o for o in scene.objects if o.get("billboard")]:
    for cam, f0, f1 in SHOT_CAMS:
        c = ob.constraints.new("LOCKED_TRACK")
        c.target = cam
        c.track_axis = "TRACK_Z"        # the upright plane's front is its local +Z, its "up" is local +Y
        c.lock_axis = "LOCK_Y"
        keys = {1: 0.0, f0 - 1: 0.0, f0: 1.0, f1: 1.0, f1 + 1: 0.0}     # flat on during its shot, flat off otherwise
        for fr, v in sorted(keys.items()):
            if fr >= 1:
                c.influence = v
                c.keyframe_insert("influence", frame=fr)


# --------------------------------------------------------------------------- particle effects (need the cameras)
import types as _types
import blender_fx
blender_fx.build(_types.SimpleNamespace(**globals()))
import blender_opart   # a pattern set's moving pattern (keyed per frame, now the frames are known)
blender_opart.animate(_types.SimpleNamespace(**globals()))
# flames on things (shot "fire", fire-named cast things) - after the set and the cast exist
blender_fire.build(_types.SimpleNamespace(**globals()))
import blender_puff    # cartoon smoke puffs (shot "puff")
blender_puff.build(_types.SimpleNamespace(**globals()))
import blender_events  # "a giant wave engulfed the city": waves, blasts, meteors (shot "big")
blender_events.build(_types.SimpleNamespace(**globals()))
import blender_rooms   # the other walls' things: hidden in the shots that look in through them
if not EP.get("_export_glb"):         # (the 3D view has no camera to hide them for)
    blender_rooms.hide(_types.SimpleNamespace(**globals()))


# --------------------------------------------------------------------------- time of day
# A shot with "light": "day" | "sunset" | "night" | "dawn" sets the sun from that shot on (it eases between shots),
# so a video can move through a day. Shots without it leave the set's own light alone.
# each: sun energy, sun colour, ambient light strength (lights the whole scene), sky colour the camera sees (at the
# horizon; SKY_TOP = straight up - the reference lighting Reel's deep blue to peach evening sky)
LIGHT_KEYS = {"day": (2.2, "#ffffff", 0.4, "#9ec4f0"), "sunset": (1.5, "#ffb070", 0.28, "#f0a88a"),
              "night": (0.25, "#7f97ff", 0.05, "#1c2445"), "dawn": (1.2, "#ffd6b0", 0.22, "#c8c4f0"),
              "stage": (0.06, "#8090ff", 0.035, "#0b0912"),     # dark, a spotlight on her (blender_lights)
              # from a cinematic duo Reel (2026-12-03) - their lights are in blender_lights.PRACTICALS
              "lamp": (0.05, "#ffb070", 0.035, "#120c08"),      # a dark room, a warm desk lamp beside her
              "rays": (0.7, "#ffe2b0", 0.09, "#2a2620"),        # a dim ruin, sun shafts and dust
              "backstage": (0.05, "#ff8060", 0.03, "#140609"),  # dark red, a warm side spotlight
              # "the lights went out" (direct_story.big_events) and back on: "lights_on" = the set's own light again
              "blackout": (0.0, "#404060", 0.012, "#040408"), "lights_on": None}
SKY_TOP = {"day": "#5f8fd8", "sunset": "#3a3a7c", "night": "#060a1e", "dawn": "#4f63ac"}   # mood lights: flat
_sun = bpy.data.objects.get("sun")
_lk = [(shot_info[si]["f0"], None if LIGHT_KEYS[s["light"]] is None else
        (*LIGHT_KEYS[s["light"]], SKY_TOP.get(s["light"], LIGHT_KEYS[s["light"]][3])))
       for si, s in enumerate(SHOTS) if s.get("light") in LIGHT_KEYS]
if VOID_F:                            # the Void: the stage light from its word on (the shots after it are "stage" too)
    _lk = sorted(_lk + [(VOID_F, (*LIGHT_KEYS["stage"], LIGHT_KEYS["stage"][3]))], key=lambda x: x[0])
if _sun is not None and _lk and "WORLD_NODES" in globals():
    _ld = _sun.data
    _amb, _lo, _hi = WORLD_NODES

    def _set_light(v):
        en, col, strength, sky = v[:4]
        _ld.energy, _ld.color = en, hexcol(col)
        _amb.inputs["Strength"].default_value = strength
        _lo.default_value = (*hexcol(sky), 1.0)
        _hi.default_value = (*hexcol(sky if SKY_FLAT or len(v) < 5 else v[4]), 1.0)
        for _fc in FOG_COLOURS:          # far things fade into the same sky (the day's pale fog under a night sky
            _fc.default_value = _lo.default_value     # was a bright band along the horizon)

    def _key_light(f):
        _ld.keyframe_insert("energy", frame=f)
        _ld.keyframe_insert("color", frame=f)
        _amb.inputs["Strength"].keyframe_insert("default_value", frame=f)
        _lo.keyframe_insert("default_value", frame=f)
        _hi.keyframe_insert("default_value", frame=f)
        for _fc in FOG_COLOURS:
            _fc.keyframe_insert("default_value", frame=f)

    # the set's own lighting until the first change (it used to take the FIRST change's light from frame 1),
    # then each change cuts in at the start of its shot and holds until the next one
    _prev = (_ld.energy, tuple(_ld.color), _amb.inputs["Strength"].default_value,      # linear colours:
             tuple(_lo.default_value[:3]), tuple(_hi.default_value[:3]))              # hexcol() passes tuples through
    _set_light(_prev)
    _key_light(1)
    _own = _prev
    for _f0, _v in _lk:
        _v = _v or _own
        if _f0 > 2:
            _set_light(_prev)
            _key_light(_f0 - 1)
        _set_light(_v)
        _key_light(_f0)
        _prev = _v
    print(f"[build] light changes: {[s['light'] for s in SHOTS if s.get('light') in LIGHT_KEYS]}")

# the lights of the mood lights (stage spotlight, desk lamp, sun shafts, backstage): blender_lights
import blender_lights
bpy.context.view_layer.update()       # prim() doesn't: the lamps are found by where they are
blender_lights.build(_types.SimpleNamespace(**globals()))
# a ready place's own fill + rim lights (recipe "lights")
blender_lights.place_rig(_types.SimpleNamespace(**globals()), (EP.get("set_recipe") or {}).get("lights"))
blender_lights.night_lamps(_types.SimpleNamespace(**globals()))   # lamps light up at night
blender_lights.night_windows(_types.SimpleNamespace(**globals()))   # ...and windows go dark
# >>> byhand
byhand.lamps(_types.SimpleNamespace(**globals()))      # the light of a lamp goes along with it
# <<< byhand
# Ceiling lamps (a base's / ready place's "base_lamps", the cafe's lamp0-2) hang 1.2 m behind her at 4-5 m: made for
# the wide shot, but every medium / waist / close camera looking up at her had a shade or a bulb dangling into the
# top of the frame (production, 2026-12-08: a black chandelier over nearly every shot of a library video). They're
# shown only on the far cameras; their night light (night_lamps) stays on either way.
LAMP_CAMS = ("wide", "tiny", "high", "top")
_hang = [o for o in bpy.data.objects
         if o.type == "MESH" and (o.name.startswith("base_lamps_") or re.match(r"(lamp|cord)\d+$", o.name))]
if _hang:
    for _o in _hang:
        for si, s in enumerate(SHOTS):
            _o.hide_render = s.get("camera") not in LAMP_CAMS or _is_cutaway(s)
            _o.keyframe_insert("hide_render", frame=shot_info[si]["f0"])
    print(f"[build] ceiling lamps only on far shots: {sum(1 for s in SHOTS if s.get('camera') in LAMP_CAMS)}"
          f" of {len(SHOTS)} shots")
# >>> byhand
byhand.ceiling(_types.SimpleNamespace(**globals()))    # a camera by hand: by where it stands
# <<< byhand

# --------------------------------------------------------------------------- soft light (2026-12-11)
# The user's reference Reel (also low poly) is lit, not flat: the sun shades her and casts real shadows under the
# furniture, corners go darker. Look "soft_light": the sun casts soft shadows, her materials glow less (0.55 -> HER_GLOW,
# so the light shapes her face and clothes), real shadows replace the blob shadows, ambient occlusion where it exists.
HER_GLOW = 0.25
SUN_ANGLE = 0.08           # radians: a small sun = soft-edged shadows
SUN_SIDE = (0.95, 0.0, -1.0)  # from her right-front, high: shading on her, her shadow on the wall (picked from 4)
SUN_WARM = (1.0, 0.93, 0.82)  # x the sun's colour: a little warmer, like window light
AMBIENT_TINT = (0.5, 0.55, 0.72)   # x the ambient light: half as strong, bluer
if EP.get("soft_light"):
    for _l in bpy.data.lights:
        if _l.type == "SUN" and _l.name.startswith("sun"):
            try:
                _l.use_shadow, _l.angle = True, SUN_ANGLE
                _so = next(o for o in bpy.data.objects if o.data == _l)
                _so.rotation_euler = SUN_SIDE
                _l.color = tuple(a * b for a, b in zip(_l.color, SUN_WARM))
            except Exception:
                pass
    for _m in bpy.data.materials:
        for _n in (_m.node_tree.nodes if _m.node_tree else []):
            if _n.type == "EMISSION" and abs(_n.inputs["Strength"].default_value - 0.55) < 1e-3:
                _n.inputs["Strength"].default_value = HER_GLOW      # prepare_character's anime glow (her, actors)
    if "WORLD_NODES" in globals():           # the ambient (the light from everywhere) dimmer and cooler, so the warm
        _c = WORLD_NODES[0].inputs["Color"]  # sun shapes things and shadows read blue (its strength is keyed by
        _c.default_value = (*(a * b for a, b in zip(_c.default_value[:3], AMBIENT_TINT)), 1.0)   # light changes)
    for _o in bpy.data.objects:
        if _o.name.startswith(("blob_shadow", "shadow_")):
            _o.hide_render = True
    for _k, _v in (("use_gtao", True), ("gtao_distance", 0.6), ("use_shadows", True)):
        try:
            setattr(scene.eevee, _k, _v)
        except Exception:
            pass

blender_void.apply(_types.SimpleNamespace(**globals()))     # the Void: the place gone, the spotlight (last: it keys over the others)

# --------------------------------------------------------------------------- render settings
r = scene.render
r.engine = "BLENDER_EEVEE"
r.resolution_x, r.resolution_y, r.resolution_percentage = RES_X, RES_Y, 100
r.fps = FPS
scene.frame_start, scene.frame_end = 1, TOTAL
try:
    # no anti-aliasing (crunchy edges), unless the look asks for a smooth picture (HD Anime: `samples`)
    scene.eevee.taa_render_samples = max(1, int(EP.get("samples") or 1))
except Exception:
    pass
scene.view_settings.view_transform = "Standard"
try:
    r.image_settings.media_type = "IMAGE"
except Exception:
    pass
r.image_settings.file_format = "PNG"
r.image_settings.color_mode = "RGB"
os.makedirs(FRAMES_DIR, exist_ok=True)
r.filepath = os.path.join(FRAMES_DIR, "f_")

# where the main characters' heads are on screen (2026-12-05: HP bars / risk dials drawn over a head by
# overlays.py): every HEAD_EVERY frames, [frame in the shot, x, y] as shares of the frame (y from the top), a point a
# little over the top of the head (ears). Only when the episode asks (run_episode sets _head_track).
HEAD_EVERY = 3
if EP.get("_head_track") and SHOT_CAMS and not EP.get("_no_render"):
    try:
        from bpy_extras.object_utils import world_to_camera_view
        _who = [w for w in TRACKS if getattr(TRACKS[w].get("rig"), "aim_head", None) is not None]
        for cam, f0, f1 in SHOT_CAMS:
            si = next((k for k, s in enumerate(shot_info) if s["f0"] == f0), None)
            if si is None:
                continue
            heads = {}
            for fr in sorted(set(list(range(f0, f1 + 1, HEAD_EVERY)) + [f1])):
                scene.frame_set(fr)
                for w in _who:
                    tr = TRACKS[w]
                    if tr["loc"][fr].z < -10:
                        continue
                    p = tr["rig"].aim_head.matrix_world.translation + Vector((0, 0, 0.24 * tr.get("cam_scale", 1.0)))
                    v = world_to_camera_view(scene, cam, p)
                    if v.z > 0:
                        heads.setdefault(w, []).append([fr - f0, round(v.x, 4), round(1 - v.y, 4)])
            if heads:
                shot_info[si]["head"] = heads
        scene.frame_set(1)
    except Exception as e:
        print(f"[hud] no head positions: {e}")

_pics = {i["f0"] for s, i in zip(SHOTS, shot_info) if s.get("visual_on")}      # pictures on cue keep off the faces
_measured = [c for c in SHOT_CAMS if not EP.get("_no_render") or c[1] in _pics]
if _measured and not EP.get("_still"):
    _depths = {}
    try:
        import blender_faces
        import time
        _t0 = time.time()
        _depths = blender_faces.measure(types.SimpleNamespace(**globals()), _measured, shot_info,
                                        blender_cast.FACES if EP.get("cast") else {})
        print(f"[build] faces on screen measured in {time.time() - _t0:.1f} s", flush=True)
    except Exception as e:                # run_episode then goes by the camera (FACE_AT)
        print(f"[build] no face places: {e!r}")
    if _pics:
        import blender_visuals
        blender_visuals.build(types.SimpleNamespace(**globals()), SHOT_CAMS, shot_info, _depths)

if EP.get("cast") and blender_cast.ACTS and not EP.get("_still"):
    try:
        blender_cast.act_boxes(SHOT_CAMS)
    except Exception as e:                # the big words may lie over it then
        print(f"[build] no place of the prop: {e!r}")

with open(os.path.join(os.path.dirname(argv[0]), "timing.json"), "w", encoding="utf-8") as fh:
    json.dump({"fps": FPS, "total_frames": TOTAL, "shots": shot_info}, fh, indent=2)


def see_through(r, objects, set_objs):
    """Only her, on nothing (gameplay: she is laid over the game): the place and the blob shadows gone, its lights stay."""
    r.film_transparent = True
    r.image_settings.color_mode = "RGBA"
    for o in objects:
        if (o.name in set_objs and o.type == "MESH") or o.name.startswith(("blob_shadow", "shadow_")):
            o.animation_data_clear()                # (lamps, windows: a hide_render key would bring them back)
            o.hide_render = True


if EP.get("overlay"):                 # after everything that keys hide_render
    see_through(r, scene.objects, SET_OBJS)

if BLEND_OUT:
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(BLEND_OUT))

if EP.get("_export_glb"):             # the set as a 3D file for the 3D view (web: Sets page -> 3D view)
    bpy.ops.export_scene.gltf(filepath=os.path.abspath(EP["_export_glb"]), export_format="GLB",
                              export_yup=True, use_selection=False)
    print(f"[export] {EP['_export_glb']}", flush=True)
    blender_rooms.hide(_types.SimpleNamespace(**globals()))      # the picture below does

if EP.get("_still"):                  # set preview: one frame from the middle of the first shot
    scene.frame_set(max(1, TOTAL // 2))
    r.filepath = os.path.abspath(EP["_still"])
    bpy.ops.render.render(write_still=True)
elif not EP.get("_no_render"):
    if EP.get("_resume_frames"):      # 🔁 an interrupted render carried on: frames already on disk are skipped
        r.use_overwrite = False
        r.use_placeholder = False
        print("[build] carrying on: frames already rendered are kept", flush=True)
    bpy.ops.render.render(animation=True)
print("[build] done")
