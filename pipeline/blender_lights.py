"""
Mood lights (shot "light"; blender_build.LIGHT_KEYS sets the sun / ambient / sky for each): the lights that make
them - Talk show's spotlight, and from a cinematic duo Reel (2026-12-03): a warm desk lamp in a dark room, sun shafts
through a ruin's broken roof, a dark red backstage with a side spotlight. Each light follows her (keyed every frame,
like the cameras) and is on only in the shots where its light is the current one. Run by blender_build after the
time-of-day keys; B = blender_build's globals.
"""
import math

# light key -> [(type, colour, energy W, offset from her (x, y, z), spot cone degrees)]
PRACTICALS = {
    "stage": [("SPOT", "#fff1d6", 1600.0, (0.4, -2.2, 5.0), 34)],                # from above the camera
    "lamp": [("POINT", "#ffb35c", 70.0, (-0.8, -0.5, 1.5), 0),                    # a desk lamp beside her
             ("POINT", "#ff9a40", 12.0, (0.9, 0.9, 0.9), 0)],                     # its bounce off the desk
    "backstage": [("SPOT", "#ff9a5a", 1100.0, (2.6, -0.6, 3.4), 40),              # a warm side light (rim)
                  ("POINT", "#7a2fff", 25.0, (-1.5, 1.2, 2.0), 0)],               # purple from the wings
    "rays": [("SPOT", "#ffe2b0", 900.0, (-1.6, 2.0, 6.0), 30)],                   # the sun through the roof, on her
}
# sun shafts ("rays"): (x, y) where each reaches the floor relative to her, its width
SHAFTS = [(-1.3, 1.7, 0.55), (0.35, 2.5, 0.8), (1.5, 1.2, 0.4), (-0.4, 3.4, 0.5)]
SHAFT_TILT = -0.42             # leaning: the light comes from high up on the left
SHAFT_LEN = 10.0
SHAFT_ALPHA = 0.14


def current_lights(shots, keys):
    """The light in force for each shot (a light carries on until the next one; None before the first)."""
    out, cur = [], None
    for s in shots:
        cur = s.get("light") if s.get("light") in keys else cur
        out.append(cur)
    return out


def _shaft_material(bpy, hexcol):
    m = bpy.data.materials.new("sun_shaft")
    try:
        m.use_nodes = True
    except Exception:
        pass
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*hexcol("#ffe6b8"), 1.0)
    em.inputs["Strength"].default_value = 2.2
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    mix.inputs[0].default_value = SHAFT_ALPHA
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(em.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    for attr, val in (("surface_render_method", "BLENDED"), ("blend_method", "BLEND"), ("shadow_method", "NONE")):
        try:
            setattr(m, attr, val)
        except Exception:
            pass
    return m


def build(B):
    bpy, Vector = B.bpy, B.Vector
    shots, info = B.SHOTS, B.shot_info
    cur = current_lights(shots, B.LIGHT_KEYS)
    used = [k for k in PRACTICALS if k in cur]
    if not used:
        return
    track = sorted(B.char_loc.items())
    objs = []                                           # (object, light data or None, key, offset)
    for key in used:
        for n, (kind, col, energy, off, cone) in enumerate(PRACTICALS[key]):
            ld = bpy.data.lights.new(f"{key}_light{n}", kind)
            ld.energy, ld.color = 0.0, B.hexcol(col)
            if kind == "SPOT":
                ld.spot_size, ld.spot_blend = math.radians(cone), 0.35
            o = bpy.data.objects.new(f"{key}_light{n}", ld)
            B.scene.collection.objects.link(o)
            aim = getattr(B.RIG, "aim_body", None) or getattr(B.RIG, "root", None)
            if kind == "SPOT" and aim is not None:
                tc = o.constraints.new("TRACK_TO")
                tc.target, tc.track_axis, tc.up_axis = aim, "TRACK_NEGATIVE_Z", "UP_Y"
            for si, inf in enumerate(info):
                for f in (inf["f0"], inf["f0"] + inf["n"] - 1):
                    ld.energy = energy if cur[si] == key else 0.0
                    ld.keyframe_insert("energy", frame=f)
            objs.append((o, key, Vector(off)))
    if "rays" in used:
        mat = _shaft_material(bpy, B.hexcol)
        half = SHAFT_LEN / 2
        for n, (x, y, w) in enumerate(SHAFTS):
            bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=w / 2, depth=SHAFT_LEN)
            o = bpy.context.active_object
            o.name = f"sun_shaft{n}"
            o.data.materials.append(mat)
            o.rotation_euler = (0.0, SHAFT_TILT, 0.0)
            try:
                o.visible_shadow = False
            except Exception:
                pass
            # the bottom end on the floor at (x, y) beside her, the top up in the roof
            lift = Vector((math.sin(SHAFT_TILT) * half, 0.0, math.cos(SHAFT_TILT) * half))
            objs.append((o, "rays", Vector((x, y, 0.0)) + lift))
            for si, inf in enumerate(info):          # only while the light is "rays"
                for f in (inf["f0"], inf["f0"] + inf["n"] - 1):
                    o.scale = (1.0, 1.0, 1.0) if cur[si] == "rays" else (0.0, 0.0, 0.0)
                    o.keyframe_insert("scale", frame=f)
    for f, p in track:                                   # everything follows her (each shot is its own view)
        for o, _key, off in objs:
            o.location = (p.x + off.x, p.y + off.y, max(0.0, p.z * 0.85) + off.z)
            o.keyframe_insert("location", frame=f)
    print(f"[build] mood lights: {', '.join(used)}")
