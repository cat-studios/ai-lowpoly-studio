"""
Cartoon smoke puffs (shot "puff", 2026-12-04, from a cosy duo Reel the user sent: a big soft cloud blown across the
frame after a drag on a cigarette). The thin "smoke" particles (blender_fx) stay for the wisps; this is the comic
exhale: a cluster of soft lilac-white balls that leaves her mouth, swells as it drifts forward and to one side, and
thins away. One puff per shot that has "puff", starting PUFF_AT of the way into it. Main character only.
Run by blender_build after the particles; B = blender_build's globals.
"""
import math
import random

PUFF_AT = 0.3             # share of the shot before she breathes out
PUFF_SECONDS = 1.9        # from her lips to gone
PUFF_COLOUR = "#f3eaff"
PUFF_BALLS = [            # (x across, y forward, z up, radius) at full size, in metres from the cloud's middle
    (0.0, 0.0, 0.0, 0.17), (0.17, 0.04, 0.05, 0.13), (-0.16, 0.02, 0.04, 0.12), (0.08, -0.03, 0.14, 0.12),
    (-0.06, 0.05, -0.09, 0.11), (0.29, 0.08, -0.02, 0.09), (-0.27, 0.06, 0.12, 0.08), (0.36, 0.1, 0.1, 0.06),
]
PUFF_TRAVEL = (1.05, 0.5, 0.25)     # how far it drifts: sideways, forward (towards the camera side), up
PUFF_ALPHA = 0.85


def _material(bpy, hexcol, name):
    m = bpy.data.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    nt = m.node_tree
    for n in list(nt.nodes):
        nt.nodes.remove(n)
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")                  # flat and bright, like the cartoon clouds
    em.inputs["Color"].default_value = (*hexcol(PUFF_COLOUR), 1.0)
    em.inputs["Strength"].default_value = 1.15
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    mix.inputs[0].default_value = PUFF_ALPHA
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(em.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    for attr, val in (("surface_render_method", "BLENDED"), ("blend_method", "BLEND"), ("shadow_method", "NONE")):
        try:
            setattr(m, attr, val)
        except Exception:
            pass
    return m, mix.inputs[0]


def puff_frames(shots, info, fps):
    """(shot index, first frame, last frame) of every puff."""
    out = []
    for si, s in enumerate(shots):
        if not s.get("puff") or s.get("cutaway"):
            continue
        f0, n = info[si]["f0"], info[si]["n"]
        start = f0 + int(n * PUFF_AT)
        out.append((si, start, start + max(2, round(PUFF_SECONDS * fps))))
    return out


def build(B):
    bpy, Vector = B.bpy, B.Vector
    puffs = puff_frames(B.SHOTS, B.shot_info, B.FPS)
    if not puffs:
        return
    head = getattr(B.RIG, "aim_head", None)
    tr = B.TRACKS[B.PRIMARY]
    for k, (si, f0, f1) in enumerate(puffs):
        if head is not None:
            B.scene.frame_set(f0)
            mouth = head.matrix_world.translation.copy() - Vector((0.0, 0.0, 0.1))   # the aim sits above the eyes
        else:
            mouth = tr["loc"].get(f0, Vector()) + Vector((0.0, 0.0, 1.35))
        yaw = tr["yaw"].get(f0, 0.0)
        fwd = Vector((math.sin(yaw), -math.cos(yaw), 0.0))          # the way she faces
        side = Vector((math.cos(yaw), math.sin(yaw), 0.0))
        rng = random.Random(si)
        lean = rng.choice((-1.0, 1.0))                              # drifts off to one side or the other
        holder = bpy.data.objects.new(f"puff{k}", None)
        B.scene.collection.objects.link(holder)
        mat, alpha = _material(bpy, B.hexcol, f"puff{k}")
        for n, (x, y, z, r) in enumerate(PUFF_BALLS):
            bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=r * rng.uniform(0.85, 1.15),
                                                 location=(x * lean, y, z))
            o = bpy.context.active_object
            o.name = f"puff{k}_{n}"
            o.data.materials.append(mat)
            try:
                bpy.ops.object.shade_smooth()
                o.visible_shadow = False
            except Exception:
                pass
            o.parent = holder
        gone = (1e-4, 1e-4, 1e-4)
        for f in (f0 - 1, f1 + 1):
            holder.scale = gone
            holder.keyframe_insert("scale", frame=f)
        for f in range(f0, f1 + 1):
            u = (f - f0) / max(1, f1 - f0)
            grow = B.smooth(min(1.0, u / 0.45))
            s = max(1e-4, 0.12 + 0.95 * grow + 0.25 * u)
            holder.scale = (s, s, s)
            drift = B.smooth(u)
            holder.location = (mouth + fwd * (0.12 + PUFF_TRAVEL[1] * drift) + side * (lean * PUFF_TRAVEL[0] * drift)
                               + Vector((0.0, 0.0, PUFF_TRAVEL[2] * drift)))
            holder.rotation_euler = (0.0, 0.0, yaw + 0.4 * lean * u)
            holder.keyframe_insert("scale", frame=f)
            holder.keyframe_insert("location", frame=f)
            holder.keyframe_insert("rotation_euler", frame=f)
            alpha.default_value = PUFF_ALPHA * (1.0 - B.smooth(max(0.0, (u - 0.55) / 0.45)))
            alpha.keyframe_insert("default_value", frame=f)
    print(f"[build] smoke puffs: {len(puffs)}")
