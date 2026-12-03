"""
Trippy pattern sets in Blender (recipes from opart_set.py, theme "opart"): a floor and a dome all round her, both
covered in ONE unlit animated pattern material - liquid marble swirls, rippling rings, wavy stripes, a warped
checkerboard or zebra lines - in two colours. Each pattern is a branch of the node tree with a weight (a Value node);
the weights are keyed per frame, so the world can change from one pattern to another during the video (0.5 s blend).

build(recipe, H) is called by blender_sets.build (instead of a floor and walls); animate(ns) by blender_build once
the shots' frames are known (it keys the flow, the phase and the weights on every frame, like the rest of the scene).
"""
import math

import bpy

STATE = {}                      # what animate() needs: the material's animated sockets, the recipe's pattern
KINDS = ("swirl", "rings", "stripes", "checker", "zebra")
DOME_R = 26.0
TUNNEL_R = 4.0                  # a tunnel (shape "tunnel"): its radius, centre height and length along y
TUNNEL_Z = 1.0
TUNNEL_LEN = 44.0
BLEND_S = 0.5                   # seconds a pattern change takes


def _hex(h):
    h = h.lstrip("#")
    srgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in srgb] + [1.0]


def _sock(node, name, kind=None, out=False):
    """A socket by name (and type: ShaderNodeMix has an A and a B for each data type)."""
    for s in (node.outputs if out else node.inputs):
        if s.name == name and (kind is None or s.type == kind) and s.enabled:
            return s
    for s in (node.outputs if out else node.inputs):
        if s.name == name:
            return s
    alias = {"Fac": "Factor", "Factor": "Fac"}.get(name)       # renamed between Blender versions
    if alias:
        return _sock(node, alias, kind, out)
    raise KeyError(f"{name} (has: {[s.name for s in (node.outputs if out else node.inputs)]})")


def _math(N, L, op, a, b=None, value=None):
    m = N.new("ShaderNodeMath")
    m.operation = op
    L.new(a, m.inputs[0])
    if b is not None:
        L.new(b, m.inputs[1])
    elif value is not None:
        m.inputs[1].default_value = value
    return m.outputs[0]


def _wave(N, L, vec, wave_type, direction, scale, distortion, detail):
    w = N.new("ShaderNodeTexWave")
    w.wave_type = wave_type
    if wave_type == "RINGS":
        w.rings_direction = direction
    else:
        w.bands_direction = direction
    w.wave_profile = "SIN"
    L.new(vec, w.inputs["Vector"])
    w.inputs["Scale"].default_value = scale
    w.inputs["Distortion"].default_value = distortion
    w.inputs["Detail"].default_value = detail
    if "Detail Scale" in w.inputs:
        w.inputs["Detail Scale"].default_value = 1.3
    return w


def material(pattern):
    """The pattern material: world position, warped by a slowly flowing 4D noise, into five pattern branches,
    weighted and summed, sharpened, then the two colours. Unlit (emission), no fog."""
    m = bpy.data.materials.new("opart")
    if m.node_tree is None:
        m.use_nodes = True
    N, L = m.node_tree.nodes, m.node_tree.links
    N.clear()
    out = N.new("ShaderNodeOutputMaterial")
    sc = float(pattern.get("scale", 1.0) or 1.0)
    geo = N.new("ShaderNodeNewGeometry")
    pos = geo.outputs["Position"]
    noise = N.new("ShaderNodeTexNoise")
    noise.noise_dimensions = "4D"
    L.new(pos, noise.inputs["Vector"])
    noise.inputs["Scale"].default_value = 0.09 * sc
    noise.inputs["Detail"].default_value = 0.6          # smooth flow (2.0 made grainy blotches - production test)
    warp = N.new("ShaderNodeVectorMath")
    warp.operation = "SUBTRACT"
    L.new(_sock(noise, "Color", out=True), warp.inputs[0])
    warp.inputs[1].default_value = (0.5, 0.5, 0.5)
    amt = N.new("ShaderNodeVectorMath")
    amt.operation = "SCALE"
    L.new(warp.outputs[0], amt.inputs[0])
    _sock(amt, "Scale").default_value = 7.0 / sc
    wpos = N.new("ShaderNodeVectorMath")
    wpos.operation = "ADD"
    L.new(pos, wpos.inputs[0])
    L.new(amt.outputs[0], wpos.inputs[1])
    vec = wpos.outputs[0]
    branches, phases = {}, []
    w = _wave(N, L, vec, "BANDS", "DIAGONAL", 0.22 * sc, 4.0, 0.5)                  # swirl: marble
    branches["swirl"], phases = _sock(w, "Fac", out=True), phases + [(w, 1.0)]
    w = _wave(N, L, pos, "RINGS", "Z", 0.2 * sc, 1.2, 1.0)                # rings: ripples out
    branches["rings"], phases = _sock(w, "Fac", out=True), phases + [(w, -1.6)]
    w = _wave(N, L, vec, "BANDS", "X", 0.14 * sc, 2.0, 1.0)                        # stripes
    branches["stripes"], phases = _sock(w, "Fac", out=True), phases + [(w, 1.2)]
    w = _wave(N, L, vec, "BANDS", "DIAGONAL", 0.6 * sc, 2.5, 0.5)                  # zebra: fine lines
    branches["zebra"], phases = _sock(w, "Fac", out=True), phases + [(w, 0.8)]
    ch = N.new("ShaderNodeTexChecker")                                            # checker: warped board
    L.new(vec, ch.inputs["Vector"])
    ch.inputs["Scale"].default_value = 0.22 * sc
    ch.inputs["Color1"].default_value = (1, 1, 1, 1)
    ch.inputs["Color2"].default_value = (0, 0, 0, 1)
    branches["checker"] = _sock(ch, "Fac", out=True)
    weights, total = {}, None
    for k in KINDS:
        v = N.new("ShaderNodeValue")
        v.outputs[0].default_value = 1.0 if k == (pattern.get("kinds") or ["swirl"])[0] else 0.0
        weights[k] = v
        part = _math(N, L, "MULTIPLY", branches[k], v.outputs[0])
        total = part if total is None else _math(N, L, "ADD", total, part)
    sharp = N.new("ShaderNodeMapRange")
    sharp.interpolation_type = "SMOOTHSTEP"
    sharp.clamp = True
    L.new(total, sharp.inputs["Value"])
    sharp.inputs["From Min"].default_value = 0.4
    sharp.inputs["From Max"].default_value = 0.6
    cols = pattern.get("colors") or ["#121216", "#f1f0ec"]
    em = N.new("ShaderNodeEmission")
    if len(cols) > 2:
        # a rainbow (neon): the pattern's value runs through every colour - soft bands, brighter than two-tone
        ramp = N.new("ShaderNodeValToRGB")
        L.new(total, ramp.inputs["Fac"])
        els = ramp.color_ramp.elements
        while len(els) < len(cols):
            els.new(0.5)
        for k, c in enumerate(cols):
            els[k].position = k / (len(cols) - 1)
            els[k].color = _hex(c)
        L.new(ramp.outputs["Color"], em.inputs["Color"])
        em.inputs["Strength"].default_value = 1.5
        dark, light = cols[0], cols[len(cols) // 2]
    else:
        mix = N.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        L.new(sharp.outputs["Result"], _sock(mix, "Factor", "VALUE"))
        dark, light = cols[:2]
        _sock(mix, "A", "RGBA").default_value = _hex(dark)
        _sock(mix, "B", "RGBA").default_value = _hex(light)
        L.new(_sock(mix, "Result", "RGBA", out=True), em.inputs["Color"])
        em.inputs["Strength"].default_value = 1.0
    L.new(em.outputs[0], out.inputs["Surface"])
    m.diffuse_color = _hex(light)
    return m, noise, phases, weights


def build(recipe, H):
    """The floor (a big disc) and the dome round it, both with the pattern."""
    pattern = recipe.get("pattern") or {}
    m, noise, phases, weights = material(pattern)
    bpy.ops.mesh.primitive_circle_add(vertices=48, radius=DOME_R, fill_type="NGON", location=(0, 0, 0))
    floor = bpy.context.active_object
    floor.name = "opart_floor"
    bpy.ops.mesh.primitive_uv_sphere_add(segments=40, ring_count=20, radius=DOME_R, location=(0, 0, 0))
    dome = bpy.context.active_object
    dome.name = "opart_dome"
    shapes = [floor, dome]
    if pattern.get("shape") == "tunnel":
        # a round corridor along y (her front is -y: the cameras look along it), its faces turned inward and culled
        # from behind - a camera outside it (side, high) sees through it to her
        bpy.ops.mesh.primitive_cylinder_add(vertices=40, radius=TUNNEL_R, depth=TUNNEL_LEN, end_fill_type="NOTHING",
                                            location=(0, 6.0, TUNNEL_Z), rotation=(math.radians(90), 0, 0))
        tube = bpy.context.active_object
        tube.name = "opart_tunnel"
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.mesh.flip_normals()
        bpy.ops.object.mode_set(mode="OBJECT")
        # one material for all (animate() keys its sockets), culled from behind: so the dome is turned inward too
        m.use_backface_culling = True
        for o in (tube, dome):
            bpy.context.view_layer.objects.active = o
            for other in bpy.context.view_layer.objects:
                other.select_set(other is o)
            if o is dome:
                bpy.ops.object.mode_set(mode="EDIT")
                bpy.ops.mesh.select_all(action="SELECT")
                bpy.ops.mesh.flip_normals()
                bpy.ops.object.mode_set(mode="OBJECT")
        shapes.append(tube)
    for o in shapes:
        o.data.materials.clear()
        o.data.materials.append(m)
        try:
            o.visible_shadow = False             # the dome (and a tunnel) would shade the whole set from the sun
        except Exception:
            pass
    STATE.update(material=m, noise=noise, phases=phases, weights=weights, pattern=pattern)
    print(f"[opart] pattern world: {', '.join(pattern.get('kinds') or ['swirl'])}")


def kinds_per_shot(shots, pattern):
    """The pattern each shot shows: a shot's own "pattern" (carried on), else the recipe's kinds in turn, one step
    every `change_every` script lines (0 = never)."""
    kinds = [k for k in (pattern.get("kinds") or ["swirl"]) if k in KINDS] or ["swirl"]
    every = int(pattern.get("change_every", 0) or 0)
    out, line, last_g, current = [], -1, object(), None
    for k, s in enumerate(shots):
        g = s.get("beat_group", f"s{k}")
        if s.get("line") and g != last_g:
            line += 1
            last_g = g
        want = str(s.get("pattern") or "").lower().strip()
        if want in KINDS:
            current = want
        elif want in ("off", "auto", "next"):
            current = None if want != "next" else kinds[(kinds.index(current) + 1) % len(kinds)
                                                        if current in kinds else 1 % len(kinds)]
        if current:
            out.append(current)
        else:
            out.append(kinds[(max(0, line) // every) % len(kinds)] if every > 0 else kinds[0])
    return out


def animate(ns):
    """Key the pattern on every frame: the noise flowing (W), each wave's phase moving, the weights blending to the
    shot's pattern over BLEND_S seconds."""
    if not STATE:
        return
    pattern = STATE["pattern"]
    speed = float(pattern.get("speed", 1.0) or 1.0)
    per_shot = kinds_per_shot(ns.SHOTS, pattern)
    target = {}
    for si, info in enumerate(ns.shot_info):
        for fr in range(info["f0"], info["f0"] + info["n"]):
            target[fr] = per_shot[si] if si < len(per_shot) else per_shot[-1]
    cur = {k: (1.0 if k == per_shot[0] else 0.0) for k in KINDS} if per_shot else {}
    step = 1.0 / max(1, BLEND_S * ns.FPS)
    nW = STATE["noise"].inputs["W"]
    for fr in range(1, ns.TOTAL + 1):
        t = (fr - 1) / ns.FPS
        want = target.get(fr, per_shot[-1] if per_shot else "swirl")
        for k in KINDS:
            goal = 1.0 if k == want else 0.0
            cur[k] = min(goal, cur[k] + step) if goal > cur[k] else max(goal, cur[k] - step)
            sock = STATE["weights"][k].outputs[0]
            sock.default_value = cur[k]
            sock.keyframe_insert("default_value", frame=fr)
        nW.default_value = 0.05 * speed * t
        nW.keyframe_insert("default_value", frame=fr)
        for w, rate in STATE["phases"]:
            ph = w.inputs.get("Phase Offset")
            if ph is not None:
                ph.default_value = rate * speed * t
                ph.keyframe_insert("default_value", frame=fr)
    changes = sum(1 for a, b in zip(per_shot, per_shot[1:]) if a != b)
    print(f"[opart] {ns.TOTAL} frames keyed, {changes} pattern change(s): {' -> '.join(dict.fromkeys(per_shot))}")
