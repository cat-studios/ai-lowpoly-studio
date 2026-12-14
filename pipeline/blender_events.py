"""
Big events a line talks about (shot "big", set by direct_story.big_events): the user, 2026-12-11 - "A giant wave
(tsunami) engulfed the city" should happen. Low-poly and flat like everything else:
  wave     - a curling wall of water sweeps from behind her past the camera, then the water stands round her legs
             until the line ends and drains away
  blast    - a flash (a point light + a fireball that swells and shrinks) and chunks flying out, beside / behind her
  meteor   - a glowing rock streaks down from the sky behind her, then a blast where it lands
  quake    - nothing here: the director shakes the camera and adds dust
  blackout - nothing here: blender_build's LIGHT_KEYS "blackout"
Run by blender_build after the puffs; B = blender_build's globals.
"""
import math
import random

WAVE_S = 1.3            # from behind her to past the camera
WAVE_FROM, WAVE_TO = 9.0, -7.0      # metres behind / in front of her (the camera is on -y)
WATER_Z = 0.55          # the flood's height round her legs
DRAIN_S = 0.8
BLAST_S = 0.7
BLAST_R = 1.6           # the fireball at its biggest
CHUNKS = 10
METEOR_S = 0.8
BLAST_SPOT = (1.9, 2.6)     # beside and behind her (x away from the middle, y back)
# 💥 the blast as a pixel-art explosion (pixelfx "big-explosion", MIT: assets/fx_sprites/LICENSE-pixelfx.txt): every
# other frame of the original 30 fps sheet, halved to 180 x 150, 14 a row - played at SPRITE_FPS on a camera-facing
# plane; no sheet = the flat fireball + chunks as before
SPRITE = ("assets/fx_sprites/big_explosion.png", 14, 8, 109, 180, 150, 131)    # file, columns, rows, frames, w, h,
SPRITE_FPS = 15                                                          # pivot y (the ground, from the top)
SPRITE_W = 4.6          # m: the sheet's frame width in the world (the cloud is ~3 m wide)
SPRITE_SPOT = (1.0, 1.2)    # m beside / behind her: inside the shot (1.7 m level with her was off a medium frame's
                            # edge), not far back (3 m behind her it hid behind a kitchen island)
WAVE_PROFILE = [(0.0, 0.0), (1.6, 0.0), (1.9, 1.4), (1.6, 2.7), (0.8, 3.4), (-0.3, 3.3), (-0.8, 2.8), (-0.3, 2.6),
                (0.2, 1.6), (-0.2, 0.6)]     # (y, z) of the curl, the lip leaning toward the camera (-y)


def spans(shots, info, fps):
    """(kind, shot index, first frame, last frame of its line) for every shot with "big"."""
    out = []
    for si, s in enumerate(shots):
        kind = s.get("big")
        if not kind:
            continue
        f0 = info[si]["f0"] + round(float(s.get("lead") or 0.0) * fps)
        g, end = s.get("beat_group"), si
        while g is not None and end + 1 < len(shots) and shots[end + 1].get("beat_group") == g:
            end += 1
        out.append((kind, si, f0, info[end]["f0"] + info[end]["n"] - 1))
    return out


def _hide(o, f0, f1):
    """Scale 0 just before f0 and just after f1 (Blender eases between keys: both ends are keyed)."""
    for f in (f0 - 1, f1 + 1):
        o.scale = (1e-4,) * 3
        o.keyframe_insert("scale", frame=f)


def _key(o, f, loc=None, scale=None, rot=None):
    if loc is not None:
        o.location = loc
        o.keyframe_insert("location", frame=f)
    if scale is not None:
        o.scale = (max(1e-4, scale),) * 3 if isinstance(scale, (int, float)) else scale
        o.keyframe_insert("scale", frame=f)
    if rot is not None:
        o.rotation_euler = rot
        o.keyframe_insert("rotation_euler", frame=f)


def _wave_mesh(B, name, width=24.0, segs=12):
    """The curl's profile pulled out sideways, a little uneven so it isn't a ruler-straight wall."""
    import bmesh
    bpy = B.bpy
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    rng = random.Random(7)
    rows = []
    for i in range(segs + 1):
        x = -width / 2 + width * i / segs
        lift = 1.0 + 0.12 * math.sin(i * 1.7) + rng.uniform(-0.05, 0.05)
        rows.append([bm.verts.new((x, y * (1 + 0.1 * math.sin(i)), z * lift)) for y, z in WAVE_PROFILE])
    for a, b in zip(rows, rows[1:]):
        for k in range(len(WAVE_PROFILE)):
            bm.faces.new((a[k], a[(k + 1) % len(WAVE_PROFILE)], b[(k + 1) % len(WAVE_PROFILE)], b[k]))
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    B.scene.collection.objects.link(o)
    me.materials.append(B.mat("#2e86c8"))
    return o


def wave(B, k, f0, f1, at):
    fps = B.FPS
    n = max(2, round(WAVE_S * fps))
    w = _wave_mesh(B, f"big_wave{k}")
    crest = B.prim("cube", f"big_wave{k}_foam", color="#eef8ff", unlit=True)
    crest.parent = w
    crest.location, crest.scale = (0.0, 0.15, 3.4), (12.2, 0.45, 0.12)
    _hide(w, f0, f0 + n)
    for f in range(f0, f0 + n + 1):
        u = (f - f0) / n
        _key(w, f, loc=(at.x, at.y + WAVE_FROM + (WAVE_TO - WAVE_FROM) * u, 0.0),
             scale=(1.0, 1.0, 0.6 + 0.4 * B.smooth(min(1.0, u * 2.5))))
    water = B.prim("plane", f"big_flood{k}", color="#3a8fcc", size=40.0)
    water.location = (at.x, at.y, 0.0)
    d = max(2, round(DRAIN_S * fps))
    rise0 = f0 + round(n * 0.55)          # the water comes up as the wave reaches her
    _hide(water, rise0, f1 + d)
    for f, z in ((rise0, 0.01), (f0 + n, WATER_Z), (f1, WATER_Z), (f1 + d, 0.01)):
        _key(water, f, loc=(at.x, at.y, z), scale=1.0)


def sprite_blast(B, k, f0, c):
    """The pixel-art explosion at c (its ground point): a plane showing one cell of the sheet per frame (a Mapping
    node's location keyed every frame), turned to the live camera like the drawn props. False = no sheet."""
    bpy = B.bpy
    path = B.PROJECT / SPRITE[0]
    if not path.exists():
        return False
    _, cols, rows, frames, fw, fh, pivot = SPRITE
    w = SPRITE_W
    h = w * fh / fw
    bpy.ops.mesh.primitive_plane_add(size=1.0)
    o = bpy.context.active_object
    o.name = f"big_blast{k}_sprite"
    o.data.transform(B.Matrix.Diagonal((w, h, 1.0, 1.0)))
    o.rotation_euler = (math.pi / 2, 0, 0)               # upright, its front (local +Z) toward the camera side
    o.location = c + B.Vector((0, 0, h * (pivot - fh / 2) / fh))     # the sheet's ground line on the floor
    o.visible_shadow = False
    img = bpy.data.images.load(str(path), check_existing=True)
    m = bpy.data.materials.new(f"big_blast{k}_sprite")
    if m.node_tree is None:
        m.use_nodes = True
    try:
        m.blend_method = "CLIP"
    except Exception:
        pass
    N, L = m.node_tree.nodes, m.node_tree.links
    N.clear()
    uv = N.new("ShaderNodeTexCoord")
    mp = N.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.0 / cols, 1.0 / rows, 1.0)
    tex = N.new("ShaderNodeTexImage")
    tex.image, tex.interpolation, tex.extension = img, "Closest", "CLIP"
    em = N.new("ShaderNodeEmission")
    em.inputs["Strength"].default_value = 1.2            # it is the light: unlit, never shaded by the sun
    cut = N.new("ShaderNodeMath")
    cut.operation = "GREATER_THAN"
    cut.inputs[1].default_value = 0.5
    clear = N.new("ShaderNodeBsdfTransparent")
    mix = N.new("ShaderNodeMixShader")
    out = N.new("ShaderNodeOutputMaterial")
    L.new(uv.outputs["UV"], mp.inputs["Vector"])
    L.new(mp.outputs[0], tex.inputs["Vector"])
    L.new(tex.outputs["Color"], em.inputs["Color"])
    L.new(tex.outputs["Alpha"], cut.inputs[0])
    L.new(cut.outputs[0], mix.inputs[0])
    L.new(clear.outputs[0], mix.inputs[1])
    L.new(em.outputs[0], mix.inputs[2])
    L.new(mix.outputs[0], out.inputs["Surface"])
    o.data.materials.append(m)
    loc = mp.inputs["Location"]
    n = int(frames * B.FPS / SPRITE_FPS)
    _hide(o, f0, f0 + n)
    for f in range(f0, f0 + n + 1):                       # keys are constant (blender_build sets new keys to it)
        i = min(frames - 1, int((f - f0) * SPRITE_FPS / B.FPS))
        loc.default_value = ((i % cols) / cols, 1.0 - (i // cols + 1) / rows, 0.0)
        loc.keyframe_insert("default_value", frame=f)
        o.scale = (1.0, 1.0, 1.0)
        o.keyframe_insert("scale", frame=f)
    for cam, s0, s1 in B.SHOT_CAMS:                        # face whichever camera is live (as blender_build does)
        con = o.constraints.new("LOCKED_TRACK")
        con.target, con.track_axis, con.lock_axis = cam, "TRACK_Z", "LOCK_Y"
        for fr, v in sorted({1: 0.0, s0 - 1: 0.0, s0: 1.0, s1: 1.0, s1 + 1: 0.0}.items()):
            if fr >= 1:
                con.influence = v
                con.keyframe_insert("influence", frame=fr)
    return True


def blast_spot(B, at, side):
    """Where a blast goes off: beside her for the sprite (behind her it hid behind furniture), else behind her."""
    if (B.PROJECT / SPRITE[0]).exists():
        return at + B.Vector((side * SPRITE_SPOT[0], SPRITE_SPOT[1], 0.0))
    return at + B.Vector((side * BLAST_SPOT[0], BLAST_SPOT[1], 0.0))


def blast(B, k, f0, at, side, c=None):
    Vector = B.Vector
    fps = B.FPS
    c = c if c is not None else blast_spot(B, at, side)
    n = max(2, round(BLAST_S * fps))
    if sprite_blast(B, k, f0, c):
        _flash(B, k, f0, c, n)
        return
    ball = B.prim("ico", f"big_blast{k}", color="#ffb347", unlit=True, subdivisions=1)
    core = B.prim("ico", f"big_blast{k}_core", color="#fff3b0", unlit=True, subdivisions=1)
    core.parent = ball
    core.scale = (0.7, 0.7, 0.7)
    _hide(ball, f0, f0 + n)
    for f in range(f0, f0 + n + 1):
        u = (f - f0) / n
        r = BLAST_R * (B.smooth(min(1.0, u / 0.3)) if u < 0.5 else 1 - B.smooth((u - 0.5) / 0.5))
        _key(ball, f, loc=c + Vector((0, 0, 0.6 + 0.5 * u)), scale=r)
    _flash(B, k, f0, c, n)
    rng = random.Random(k)
    m = round(1.4 * fps)
    for j in range(CHUNKS):
        o = B.prim("cube", f"big_chunk{k}_{j}", color=rng.choice(("#4a4038", "#6b5a48", "#2f2a26")))
        a = rng.uniform(0, math.tau)
        v = Vector((math.cos(a) * rng.uniform(1.5, 3.5), math.sin(a) * rng.uniform(1.0, 3.0), rng.uniform(3.0, 6.0)))
        s = rng.uniform(0.08, 0.2)
        _hide(o, f0, f0 + m)
        for f in range(f0, f0 + m + 1):
            t = (f - f0) / fps
            p = c + Vector((0, 0, 0.5)) + v * t + Vector((0, 0, -4.9 * t * t))
            p.z = max(s, p.z)
            _key(o, f, loc=p, scale=s, rot=(t * 7 + j, t * 5, 0.0))


def _flash(B, k, f0, c, n):
    """The blast's light: a point light flaring and fading."""
    ld = B.bpy.data.lights.new(f"big_flash{k}", "POINT")
    ld.color = B.hexcol("#ffcf80")
    lo = B.bpy.data.objects.new(f"big_flash{k}", ld)
    B.scene.collection.objects.link(lo)
    lo.location = c + B.Vector((0, -0.8, 1.2))
    for f, e in ((f0 - 1, 0.0), (f0, 3000.0), (f0 + max(1, n // 3), 900.0), (f0 + n, 0.0)):
        ld.energy = e
        ld.keyframe_insert("energy", frame=f)


def meteor(B, k, f0, at, side):
    Vector = B.Vector
    fps = B.FPS
    n = max(2, round(METEOR_S * fps))
    land = blast_spot(B, at, side)
    sky = land + Vector((-side * 6.0, 10.0, 12.0))
    rock = B.prim("ico", f"big_meteor{k}", color="#3b2c24", subdivisions=1)
    glow = B.prim("ico", f"big_meteor{k}_glow", color="#ff7a2a", unlit=True, subdivisions=1)
    glow.parent = rock
    glow.scale = (1.25, 1.25, 1.25)
    tail = B.prim("cone", f"big_meteor{k}_tail", color="#ffc060", unlit=True, vertices=6)
    tail.parent = rock
    d = (sky - land).normalized()
    tail.location = d * 1.6
    tail.scale = (0.45, 0.45, 1.6)
    tail.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    _hide(rock, f0, f0 + n)
    for f in range(f0, f0 + n + 1):
        u = (f - f0) / n
        _key(rock, f, loc=sky.lerp(land, u * u) + Vector((0, 0, 0.4)), scale=0.55)
    blast(B, k, f0 + n, at, side, c=land)


def build(B):
    todo = spans(B.SHOTS, B.shot_info, B.FPS)
    if not todo:
        return
    done = []
    for k, (kind, si, f0, f1) in enumerate(todo):
        at = B.char_loc.get(f0) if hasattr(B.char_loc, "get") else B.char_loc[f0]
        at = B.Vector((at.x, at.y, 0.0)) if at is not None else B.Vector()
        side = -1.0 if at.x > 0.5 else 1.0          # towards the middle of the set
        if kind == "wave":
            wave(B, k, f0, f1, at)
        elif kind == "blast":
            blast(B, k, f0, at, side)
        elif kind == "meteor":
            meteor(B, k, f0, at, side)
        else:
            continue                                 # quake / blackout: the camera and the lights do it
        done.append(f"{kind}@shot{si + 1}")
    print(f"[build] big events: {', '.join(done) or 'camera / light only'}")
