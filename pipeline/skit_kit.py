"""Skits, inside Blender: the stage, its camera, and small low-poly shapes in plain colours.

Importing this does nothing. `setup()` makes an empty stage; what is on it stands in `stage`:
the scene, the camera, and the collection that new shapes go into (`into` changes it).
Shapes have few flat faces and no bevels. `loc` is the middle of the bottom (ball and empty: the middle).
Metres and radians; characters face -y. `cam` is the camera of the picture being made: there are no keyframes.
"""
import math
from types import SimpleNamespace

import addon_utils
import bmesh
import bpy
from mathutils import Quaternion, Vector as V

stage = SimpleNamespace(scene=None, camera=None, collection=None)
_materials, _meshes = {}, {}                                              # made once, used again


def setup():
    """An empty stage with a camera and the studio's look: 216x384, one sample, plain colours. Everything before it is gone."""
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    _materials.clear()
    _meshes.clear()
    addon_utils.enable("bl_ext.blender_org.vrm", default_set=True)        # the characters' materials are read through it
    scene = bpy.context.scene
    lens = bpy.data.cameras.new("cam")
    lens.sensor_fit, lens.sensor_height = "VERTICAL", 36
    lens.clip_start, lens.clip_end = .02, 200
    camera = bpy.data.objects.new("cam", lens)
    camera.rotation_mode = "QUATERNION"
    scene.collection.objects.link(camera)
    scene.camera = camera
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = 216, 384, 100
    scene.render.image_settings.file_format = "PNG"
    scene.eevee.taa_render_samples = 1
    scene.eevee.use_shadows = True
    scene.view_settings.view_transform = "Standard"
    stage.scene, stage.camera, stage.collection = scene, camera, scene.collection


def into(collection):
    """New shapes go into this collection from now on."""
    stage.collection = collection


def S(t, a, b):
    """0 before a, 1 after b, a soft way up between them."""
    x = min(1, max(0, (t - a) / max(1e-6, b - a)))
    return x * x * (3 - 2 * x)


def cam(p, q, lens=50, roll=0):
    """The camera stands at p and looks at q."""
    p, q = V(p), V(q)
    stage.camera.location = p
    stage.camera.rotation_quaternion = (q - p).to_track_quat("-Z", "Y") @ Quaternion((0, 0, 1), roll)
    stage.camera.data.lens = lens


# ---- colours

def hexc(h):
    """"#rrggbb" as the linear colour Blender wants."""
    parts = [int(h.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4 for c in parts) + (1,)


def tree(d):
    """The node tree of a material or world."""
    if not d.node_tree:
        d.use_nodes = True
    return d.node_tree


def node(d, kind):
    return next(n for n in tree(d).nodes if n.type == kind)


def mat(c, rough=.6, emit=0):
    """The material of one colour; emit = how much it shines by itself."""
    key = (c, rough, emit)
    if key not in _materials:
        m = _materials[key] = bpy.data.materials.new(c)
        p = node(m, "BSDF_PRINCIPLED").inputs
        p["Base Color"].default_value = hexc(c)
        p["Roughness"].default_value = rough
        p["Specular IOR Level"].default_value = .3
        if emit:
            p["Emission Color"].default_value = hexc(c)
            p["Emission Strength"].default_value = emit
    return _materials[key]


# ---- shapes

def link(o, parent=None):
    stage.collection.objects.link(o)
    if parent:
        o.parent = parent
    return o


def mesh(key, make):
    """The mesh of this key; make(bmesh) builds it the first time."""
    if key not in _meshes:
        bm = bmesh.new()
        make(bm)
        me = _meshes[key] = bpy.data.meshes.new(str(key)[:40])
        bm.to_mesh(me)
        bm.free()
        me.materials.append(None)                                         # the slot; each object puts its own colour in
    return _meshes[key]


def obj(me, m, loc, parent=None, rot=(0, 0, 0), scale=(1, 1, 1)):
    o = bpy.data.objects.new(me.name, me)
    o.material_slots[0].link = "OBJECT"
    o.material_slots[0].material = m
    o.location, o.rotation_euler, o.scale = loc, rot, scale
    return link(o, parent)


def empty(loc=(0, 0, 0), parent=None):
    o = bpy.data.objects.new("e", None)
    o.location = loc
    return link(o, parent)


def box(w, d, h, loc, m, parent=None, rot=(0, 0, 0)):
    def make(bm):
        bmesh.ops.create_cube(bm, size=1)
        bmesh.ops.scale(bm, vec=(w, d, h), verts=bm.verts)
        bmesh.ops.translate(bm, vec=(0, 0, h / 2), verts=bm.verts)
    return obj(mesh(("box", w, d, h), make), m, loc, parent, rot)


def cyl(r, h, loc, m, parent=None, r2=None, rot=(0, 0, 0), seg=9):
    """r2 = another radius at the top."""
    r2 = r if r2 is None else r2

    def make(bm):
        bmesh.ops.create_cone(bm, cap_ends=True, segments=seg, radius1=r, radius2=r2, depth=h)
        bmesh.ops.translate(bm, vec=(0, 0, h / 2), verts=bm.verts)
    return obj(mesh(("cyl", r, h, r2, seg), make), m, loc, parent, rot)


def ball(r, loc, m, parent=None, scale=(1, 1, 1)):
    round_, rings = (14, 9) if r > .7 else (10, 7) if r > .08 else (6, 4)
    return obj(mesh(("ball", r), lambda bm: bmesh.ops.create_uvsphere(bm, u_segments=round_, v_segments=rings, radius=r)),
               m, loc, parent, scale=scale)


def cup(loc, c="#ffffff", parent=None, k=1.0):
    """A cup of coffee, 10 cm high times k."""
    e, m = empty(loc, parent), mat(c, .25)
    cyl(.045 * k, .1 * k, (0, 0, 0), m, e, r2=.062 * k)
    cyl(.05 * k, .004 * k, (0, 0, .097 * k), mat("#5b3421", .3), e)

    def handle(bm):                                                       # half a ring: 6 squares of 4 corners, joined up
        n, q, thick = 5, 4, .0085
        rings = []
        for i in range(n + 1):
            a = math.radians(-95 + i * 190 / n)
            around = [j * 2 * math.pi / q for j in range(q)]
            rings.append([bm.verts.new(((.056 + (.034 + thick * math.cos(b)) * math.cos(a)) * k, thick * k * math.sin(b),
                                        (.053 + (.034 + thick * math.cos(b)) * math.sin(a)) * k)) for b in around])
        for one, two in zip(rings, rings[1:]):
            for j in range(q):
                bm.faces.new((one[j], two[j], two[(j + 1) % q], one[(j + 1) % q]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj(mesh(("handle", k), handle), m, (0, 0, 0), e)
    return e
