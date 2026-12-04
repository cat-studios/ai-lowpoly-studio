"""
Runs INSIDE Blender (headless): a picture of every stock prop (and each variant) for the Assets -> Stock props tab.

    blender -b --factory-startup --python pipeline/stock_preview.py -- <out_dir> [id ...] [--size 256] [--grid]

-> out_dir/<id>.png and out_dir/<id>__<variant>.png (the studio's flat colours, seen from a little above the front,
like a medium shot). The pictures are in the repo (assets/stock/previews); run `python pipeline/stock_props.py
previews` after changing a prop.
"""
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import blender_sets as BS  # noqa: E402
import stock_props as SP  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:]
out_dir = Path(argv[0]).resolve()
size = int(argv[argv.index("--size") + 1]) if "--size" in argv else 256
only = [a for a in argv[1:] if not a.startswith("--") and not a.isdigit()]
out_dir.mkdir(parents=True, exist_ok=True)


class Helpers:
    """The few blender_build helpers blender_sets.p_custom needs, without building a whole episode."""
    scene = bpy.context.scene
    _mats = {}
    OPS = {"cube": bpy.ops.mesh.primitive_cube_add, "cyl": bpy.ops.mesh.primitive_cylinder_add,
           "cone": bpy.ops.mesh.primitive_cone_add, "ico": bpy.ops.mesh.primitive_ico_sphere_add,
           "uv": bpy.ops.mesh.primitive_uv_sphere_add, "plane": bpy.ops.mesh.primitive_plane_add}

    @staticmethod
    def add_fog(N, L, sock):
        return sock

    @classmethod
    def mat(cls, color, unlit=False):
        h = color.lstrip("#")
        c = tuple((int(h[i:i + 2], 16) / 255) ** 2.2 for i in (0, 2, 4))
        key = (c, unlit)
        if key in cls._mats:
            return cls._mats[key]
        m = bpy.data.materials.new(f"m{len(cls._mats)}")
        if m.node_tree is None:
            m.use_nodes = True
        N, L = m.node_tree.nodes, m.node_tree.links
        N.clear()
        out = N.new("ShaderNodeOutputMaterial")
        s = N.new("ShaderNodeEmission" if unlit else "ShaderNodeBsdfDiffuse")
        s.inputs["Color"].default_value = (*c, 1.0)
        L.new(s.outputs[0], out.inputs["Surface"])
        cls._mats[key] = m
        return m

    @classmethod
    def prim(cls, kind, name, loc=(0, 0, 0), scale=(1, 1, 1), rot=(0, 0, 0), color="#ffffff", parent=None,
             unlit=False, **kw):
        cls.OPS[kind](**kw)
        o = bpy.context.active_object
        o.name, o.location, o.scale, o.rotation_euler = name, loc, scale, rot
        if parent is not None:
            o.parent = parent
        o.data.materials.append(cls.mat(color, unlit))
        return o

    @staticmethod
    def empty(name, parent=None, loc=(0, 0, 0)):
        e = bpy.data.objects.new(name, None)
        bpy.context.scene.collection.objects.link(e)
        e.parent, e.location = parent, loc
        return e


BS.H = Helpers
import random  # noqa: E402
BS.RNG = random.Random(1)

scene = bpy.context.scene
scene.render.engine = "BLENDER_EEVEE"
scene.render.resolution_x = scene.render.resolution_y = size
scene.render.image_settings.file_format = "PNG"
scene.render.image_settings.color_mode = "RGBA"
scene.render.film_transparent = True
scene.view_settings.view_transform = "Standard"
world = scene.world or bpy.data.worlds.new("w")
scene.world = world
if world.node_tree is None:
    world.use_nodes = True
bg = world.node_tree.nodes.get("Background")
if bg is not None:
    bg.inputs[0].default_value = (0.9, 0.9, 0.95, 1.0)
    bg.inputs[1].default_value = 0.55


def clear():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)


jobs = []
for sid, e in SP.STOCK.items():
    if only and sid not in only:
        continue
    jobs.append((sid, None, sid))
    for v in e["variants"][1:] if e["variants"] else []:
        jobs.append((sid, v, f"{sid}__{v}"))

for sid, v, name in jobs:
    clear()
    d = SP.stock_def(sid, variant=v or (SP.STOCK[sid]["variants"] or [None])[0])
    root = Helpers.empty("root")
    BS.p_custom(root, {"kind": sid}, d)
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in bpy.data.objects if o.type == "MESH" for c in o.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    centre = (lo + hi) / 2
    span = max((hi - lo).x, (hi - lo).z, (hi - lo).y * 0.6, 0.02)
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    scene.collection.objects.link(cam)
    cam.data.lens = 50
    dist = span * 2.3
    elev = math.radians(18)
    cam.location = centre + Vector((dist * 0.28, -dist * math.cos(elev), dist * math.sin(elev)))
    cam.rotation_euler = (centre - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.data.clip_start, cam.data.clip_end = dist * 0.01, dist * 10
    scene.camera = cam
    sun = bpy.data.objects.new("sun", bpy.data.lights.new("sun", "SUN"))
    sun.data.energy = 2.6
    scene.collection.objects.link(sun)
    sun.rotation_euler = (math.radians(50), 0.0, math.radians(30))
    scene.render.filepath = str(out_dir / f"{name}.png")
    bpy.ops.render.render(write_still=True)
    print(f"[stock] {name}", flush=True)
print(json.dumps({"done": len(jobs)}))
