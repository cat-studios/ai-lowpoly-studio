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


def practicals(recipe):
    """PRACTICALS, with a place's own in their stead (recipe "lights": {"stage": [...]}). A sixth number there = how soft the
    light's shadow is (the lamp's size in metres), 0 = it casts none."""
    own = (recipe or {}).get("lights") or {}
    return {k: own.get(k, v) for k, v in PRACTICALS.items()}


# sun shafts ("rays"): (x, y) where each reaches the floor relative to her, its width
SHAFTS = [(-1.3, 1.7, 0.55), (0.35, 2.5, 0.8), (1.5, 1.2, 0.4), (-0.4, 3.4, 0.5)]
SHAFT_TILT = -0.42             # leaning: the light comes from high up on the left
SHAFT_LEN = 10.0
SHAFT_ALPHA = 0.14


def current_lights(shots, keys):
    """The light in force for each shot (a light carries on until the next one; None before the first)."""
    out, cur = [], None
    for s in shots:
        cur = (None if s["light"] == "lights_on" else s["light"]) if s.get("light") in keys else cur   # = the set's own
        out.append(cur)
    return out


def clear_of(off, energy, cut):
    """(offset from its middle, energy) of a mood light in a cutaway. The thing stands on her spot: one big enough closed over
    the desk lamp beside her (a house: a black picture), so the light goes in front of it, as much brighter as it's further."""
    x, y, z = off
    near = math.hypot(x, y)
    if near > cut["r"] + 0.2 or z > cut["h"] + 0.2:
        return None
    d = cut["r"] + 0.8
    return (math.copysign(0.6 * d, x), -0.8 * d, max(z, 0.9 * cut["h"])), energy * (d / near) ** 2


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
    lights = practicals(B.EP.get("set_recipe"))
    used = [k for k in lights if k in cur or k == "stage" and getattr(B, "VOID_F", None)]   # (the Void: blender_void keys it)
    if not used:
        return
    track = sorted(B.char_loc.items())
    import blender_cast
    cuts = {si: c for si, c in blender_cast.CUT.items() if not c["moving"]}
    objs = []                                           # (object, light data or None, key, offset)
    moved = {}                                          # (light, shot) -> where it stands in a big thing's cutaway
    for key in used:
        for n, (kind, col, energy, off, cone, *soft) in enumerate(lights[key]):
            ld = bpy.data.lights.new(f"{key}_light{n}", kind)
            ld.energy, ld.color = 0.0, B.hexcol(col)
            if kind == "SPOT":
                ld.spot_size, ld.spot_blend = math.radians(cone), 0.35
            if soft:
                ld.shadow_soft_size, ld.use_shadow = soft[0], bool(soft[0])
            o = bpy.data.objects.new(f"{key}_light{n}", ld)
            B.scene.collection.objects.link(o)
            aim = getattr(B.RIG, "aim_body", None) or getattr(B.RIG, "root", None)
            if kind == "SPOT" and aim is not None:
                tc = o.constraints.new("TRACK_TO")
                tc.target, tc.track_axis, tc.up_axis = aim, "TRACK_NEGATIVE_Z", "UP_Y"
            for si, inf in enumerate(info):
                out = clear_of(off, energy, cuts[si]) if si in cuts and cur[si] == key else None
                if out:
                    moved[o.name, si] = cuts[si]["center"] + Vector(out[0])
                for f in (inf["f0"], inf["f0"] + inf["n"] - 1):
                    ld.energy = (out[1] if out else energy) if cur[si] == key else 0.0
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
    for (name, si), at in moved.items():
        for f in range(info[si]["f0"], info[si]["f0"] + info[si]["n"]):
            bpy.data.objects[name].location = at
            bpy.data.objects[name].keyframe_insert("location", frame=f)
    print(f"[build] mood lights: {', '.join(used)}" + (f", {len(moved)} moved out of a cutaway's thing" if moved else ""))


# --------------------------------------------------------------------------- a place's own light setup
# Ready places (2026-12-05) carry recipe "lights": {"fill": [colour, strength], "rim": [colour, watts]}: the set's sun
# is the key, a soft second sun from the other side fills the shadow side, and a spot behind her and above lights her
# outline so she stands out from the background. The rim lights only the characters (light linking) - otherwise it
# left a bright pool on the floor at her feet. Both go dark while a mood light (stage, lamp...) is in force.
FILL_ROT = (1.05, -0.15, 0.6 + math.pi * 0.85)     # the key sun is (0.8, 0.25, 0.6): this comes from the other side
RIM_OFF = (0.7, 2.1, 2.5)                          # behind her (the camera is on -y), a little to the side, up high
RIM_CONE = 32
DAYLIKE = (None, "day", "sunset", "dawn", "night")


def _receivers(B):
    """Every mesh of the main characters (rim light only lands on them)."""
    out = []
    for t in getattr(B, "TRACKS", {}).values():
        root = getattr(t.get("rig"), "root", None)
        if root is not None:
            out += [o for o in root.children_recursive if o.type == "MESH"]
    return out


def rim_turn(a):
    """How far the rim light turns round her for a camera at angle a from her front (rad). In front and beside her it
    stays where it is; behind her (lead, back, an orbit) it goes round to the far side - it hit her head-on there and
    her hair was plain white (2026-12-15). Blended between the two, so an orbit has no jump."""
    u = min(1.0, max(0.0, (abs(a) - math.radians(80)) / math.radians(50)))
    return a * u * u * (3 - 2 * u)


def rim_turns(B):
    """{frame: rim_turn} of the shots filmed from behind, from where each camera is at its start, middle and end."""
    out, keep = {}, B.scene.frame_current
    for cam, f0, f1 in B.SHOT_CAMS:
        seen = []
        for fr in sorted({f0, (f0 + f1) // 2, f1}):
            B.scene.frame_set(fr)
            d = cam.matrix_world.translation - B.char_loc.get(fr, B.Vector())
            a = math.atan2(d.x, -d.y)
            if seen:                                   # the short way round from the one before
                a += round((seen[-1][1] - a) / math.tau) * math.tau
            seen.append((fr, a))
        if not any(rim_turn(a) for _, a in seen):
            continue
        for fr in range(f0, f1 + 1):
            (fa, a), (fb, b) = next(((p, q) for p, q in zip(seen, seen[1:]) if fr <= q[0]), (seen[0], seen[-1]))
            out[fr] = rim_turn(a + (b - a) * (fr - fa) / max(1, fb - fa))
    B.scene.frame_set(keep)
    return out


def place_rig(B, rig):
    if not rig:
        return
    bpy, Vector = B.bpy, B.Vector
    shots, info = B.SHOTS, B.shot_info
    cur = current_lights(shots, B.LIGHT_KEYS)
    on = [c in DAYLIKE for c in cur]
    made = []
    fill = rig.get("fill")
    if fill:
        ld = bpy.data.lights.new("place_fill", "SUN")
        ld.color = B.hexcol(fill[0])
        try:
            ld.use_shadow = False
        except Exception:
            pass
        o = bpy.data.objects.new("place_fill", ld)
        B.scene.collection.objects.link(o)
        o.rotation_euler = FILL_ROT
        for si, inf in enumerate(info):
            for fr in (inf["f0"], inf["f0"] + inf["n"] - 1):
                ld.energy = float(fill[1]) if on[si] else 0.0
                ld.keyframe_insert("energy", frame=fr)
        made.append("fill")
    rim = rig.get("rim")
    aim = getattr(B.RIG, "aim_body", None) or getattr(B.RIG, "root", None)
    if rim and aim is not None:
        ld = bpy.data.lights.new("place_rim", "SPOT")
        ld.color = B.hexcol(rim[0])
        ld.spot_size, ld.spot_blend = math.radians(RIM_CONE), 0.5
        try:
            ld.use_shadow = False
        except Exception:
            pass
        o = bpy.data.objects.new("place_rim", ld)
        B.scene.collection.objects.link(o)
        tc = o.constraints.new("TRACK_TO")
        tc.target, tc.track_axis, tc.up_axis = aim, "TRACK_NEGATIVE_Z", "UP_Y"
        watts = float(rim[1])
        try:                                       # only the characters receive it
            coll = bpy.data.collections.new("rim_receivers")
            for m in _receivers(B):
                coll.objects.link(m)
            o.light_linking.receiver_collection = coll
            made.append("rim")
        except Exception as e:                     # no light linking: a weaker rim (the floor pool is fainter)
            watts *= 0.4
            made.append(f"rim (no light linking: {e})")
        for si, inf in enumerate(info):
            for fr in (inf["f0"], inf["f0"] + inf["n"] - 1):
                ld.energy = watts if on[si] else 0.0
                ld.keyframe_insert("energy", frame=fr)
        turn = rim_turns(B)
        for fr, p in sorted(B.char_loc.items()):
            off = Vector(RIM_OFF)
            a = turn.get(fr, 0.0)
            if a:
                off.xy = (off.x * math.cos(a) - off.y * math.sin(a), off.x * math.sin(a) + off.y * math.cos(a))
            o.location = (p.x + off.x, p.y + off.y, max(0.0, p.z * 0.85) + off.z)
            o.keyframe_insert("location", frame=fr)
    print(f"[build] place lights: {', '.join(made) or 'none'}")


# --------------------------------------------------------------------------- lamps come on at night
# From a low-poly lighting Reel the user sent (2026-12-08: "warm lights inside... now it feels like a place"): when a
# shot is at night (or sunset / dawn, dimmer) - the set's own light or a shot's light change - every lamp-like glowing
# part of the set (a lamp's shade or bulb, a lantern, candles...) gets a warm point light, so it lights the room
# around it instead of sitting there as a flat bright shape. Mood lights (stage, lamp...) have their own lights.
LAMP_WORDS = ("lamp", "lantern", "bulb", "candle", "torch", "chandelier", "sconce", "light", "neon", "fairy")
NOT_LAMPS = ("sky_sun", "moon", "lighter", "lighthouse", "traffic")
LAMP_LEVEL = {"night": 1.0, "sunset": 0.45, "dawn": 0.3}
LAMP_W = 60.0                  # watts at night; a 1 m-ish pool of warm light round the lamp
LAMP_COLOR = "#ffb866"
LAMP_MERGE = 0.8               # parts of one lamp closer than this share one light
MAX_LAMPS = 8                  # the nearest to her start (EEVEE handles more, the picture doesn't need them)


def _glowing(o):
    """An unlit (emission-only) material: blender_build.mat(unlit=True) or a glowing picture - no BSDF in it."""
    for slot in o.material_slots:
        m = slot.material
        nt = getattr(m, "node_tree", None)
        if nt is None:
            continue
        kinds = {n.bl_idname for n in nt.nodes}
        if "ShaderNodeEmission" in kinds and not any("Bsdf" in k for k in kinds):
            return True
    return False


def lamp_spots(objects, near=(0.0, 0.0)):
    """World positions of the set's lamps: glowing meshes named like a lamp, merged per lamp, nearest first."""
    pts = []
    for o in objects:
        name = o.name.lower()
        if o.type != "MESH" or any(w in name for w in NOT_LAMPS) or not any(w in name for w in LAMP_WORDS):
            continue
        if not _glowing(o):
            continue
        c = o.matrix_world.translation
        if any((c.x - x) ** 2 + (c.y - y) ** 2 + (c.z - z) ** 2 < LAMP_MERGE ** 2 for x, y, z in pts):
            continue
        pts.append((c.x, c.y, c.z))
    pts.sort(key=lambda p: (p[0] - near[0]) ** 2 + (p[1] - near[1]) ** 2)
    return pts[:MAX_LAMPS]


def lamp_levels(shots, keys, base, stage=0.0):
    """How bright the lamps are in each shot (0 = off): the light in force, else the set's own light. stage = in the stage
    light (a theatre's footlights)."""
    return [{**LAMP_LEVEL, "stage": stage}.get(c or base, 0.0) for c in current_lights(shots, keys)]


def night_lamps(B):
    rec = B.EP.get("set_recipe") or {}
    base = "night" if rec.get("night") else rec.get("light")
    levels = lamp_levels(B.SHOTS, B.LIGHT_KEYS, base, (rec.get("lights") or {}).get("footlights", 0.0))
    if not any(levels):
        return
    start = next(iter(sorted(B.char_loc.items())), (0, None))[1]
    spots = lamp_spots(B.bpy.data.objects, (start.x, start.y) if start is not None else (0.0, 0.0))
    for n, (x, y, z) in enumerate(spots):
        ld = B.bpy.data.lights.new(f"night_lamp{n}", "POINT")
        ld.color = B.hexcol(LAMP_COLOR)
        try:
            ld.shadow_soft_size, ld.use_shadow = 0.15, False
        except Exception:
            pass
        o = B.bpy.data.objects.new(f"night_lamp{n}", ld)
        B.scene.collection.objects.link(o)
        o.location = (x, y, z)
        for si, inf in enumerate(B.shot_info):
            for f in (inf["f0"], inf["f0"] + inf["n"] - 1):
                ld.energy = LAMP_W * levels[si]
                ld.keyframe_insert("energy", frame=f)
    if spots:
        print(f"[build] lamps on at night: {len(spots)}")


# --------------------------------------------------------------------------- windows go dark at night
# A ready place's windows are drawn once with the set's own light: a pale sky with a hill and a cloud (set_bases
# w_window, stock window_curtains). When a video turns to night the room got dark but the windows still showed
# daylight (2026-12-08). In night shots each window's glowing parts are hidden and a dark pane (a copy of its biggest
# glowing part with NIGHT_GLASS) shows instead.
NIGHT_GLASS = "#1b2550"
MIRROR_GLASS, MIRROR_STREAK = "#141a30", "#2c3654"      # a mystery's standing mirror (stock_home.b_mirror): its glass, its shine


def dark_kinds(ep):
    """What goes dark, by name: windows, in a mystery (only method.dark sets "dark_windows"; case_file isn't in the picture
    key) the standing mirror too: it glowed pale blue in a dark attic."""
    return ("window", "standing_mirror") if any(s.get("dark_windows") for s in ep.get("shots") or []) else ("window",)


def _prop_of(name):
    base = name.split(".")[0]
    return base.rsplit("_", 1)[0] if base.rsplit("_", 1)[-1].isdigit() else base


def dark_windows(shots, keys, base):
    """The shots whose windows show night: at night, and a mystery's lamp-lit ones ("dark_windows": method.dark), only
    while the lamp is still the light in force (it may be changed by hand)."""
    return [lv >= 1.0 or bool(s.get("dark_windows")) and cur == "lamp" for s, lv, cur in
            zip(shots, lamp_levels(shots, keys, base), current_lights(shots, keys))]


def night_windows(B):
    rec = B.EP.get("set_recipe") or {}
    mirrors = "standing_mirror" in dark_kinds(B.EP)
    if rec.get("night") and not mirrors:
        return                                   # already drawn dark
    night = dark_windows(B.SHOTS, B.LIGHT_KEYS, "night" if rec.get("night") else rec.get("light"))
    if not any(night):
        return
    is_mirror = lambda d: mirrors and (d or {}).get("stock") == "standing_mirror"      # noqa: E731
    in_cast = {f"cast_{w}" for w, i in (B.EP.get("cast") or {}).items() if is_mirror((i or {}).get("def"))}      # (parts named after `who`)
    in_set = {k for k, d in (rec.get("custom_props") or {}).items() if is_mirror(d)}      # (a made set's "old_mirror")
    groups = {}
    for o in list(B.bpy.data.objects):
        if o.type != "MESH" or not _glowing(o):
            continue
        root = o.parent.name if o.parent else ""
        if mirrors and ("standing_mirror" in o.name or root in in_cast or _prop_of(o.name) in in_set):
            groups.setdefault(("mirror", root), []).append(o)      # (by its root: a second one's parts are only "....001")
        elif "window" in o.name.lower() and not rec.get("night"):
            groups.setdefault(("window", _prop_of(o.name)), []).append(o)
    for (kind, _), parts in groups.items():
        biggest = sorted(parts, key=lambda o: o.dimensions.x * o.dimensions.z, reverse=True)
        panes = []
        for glass, colour in zip(biggest, (MIRROR_GLASS, MIRROR_STREAK) if kind == "mirror" else (NIGHT_GLASS,)):
            pane = glass.copy()                   # same mesh, its own dark material
            B.scene.collection.objects.link(pane)
            pane.name = glass.name + "_night"
            for slot in pane.material_slots:
                slot.link = "OBJECT"
                slot.material = B.mat(colour, unlit=True)
            panes.append(pane)
        for si, inf in enumerate(B.shot_info):
            for o, hide in [(o, night[si]) for o in parts] + [(p, not night[si]) for p in panes]:
                o.hide_render = hide
                o.keyframe_insert("hide_render", frame=inf["f0"])
    for kind in ("window", "mirror"):
        made = sum(k == kind for k, _ in groups)
        if made:
            print(f"[build] {kind}s dark at night: {made}")
