"""The rest of a room (full_rooms.furnish -> recipe "surround"): the things along the left, right and front wall. `build`
makes them with the set (so a flung cake bounces off them: blender_physics), `hide` runs after the cameras. They are
scenery only: no shadow falls from them, nothing walks round them, and a thing that stands nearer the camera than the
one filmed isn't there in that shot - the wide camera looks in through the front wall and its cupboards, like it looks
through the wall itself (blender_sets.dollhouse_walls)."""
import bmesh

ROOTS = []


def panel(B, name, verts, like):
    """One wall piece (4 corners, seen from inside the room only) in another wall's colour."""
    src = B.bpy.data.objects.get(like)
    if src is None:
        return
    me = B.bpy.data.meshes.new(name)
    me.from_pydata(verts, [], [(0, 1, 2, 3)])
    me.materials.append(src.data.materials[0].copy())
    me.materials[0].use_backface_culling = True
    o = B.bpy.data.objects.new(name, me)
    o.visible_shadow = False
    B.scene.collection.objects.link(o)


def _join(B, inv, parts):
    """One mesh of these part objects, in the space of `inv`: 500 separate parts cost a quarter of the render time."""
    bm, mats = bmesh.new(), []
    for o in parts:
        me = o.data.copy()
        me.transform(inv @ o.matrix_world)
        mat = o.material_slots[0].material
        if mat not in mats:
            mats.append(mat)
        for p in me.polygons:
            p.material_index = mats.index(mat)
        bm.from_mesh(me)
        B.bpy.data.meshes.remove(me)
    out = B.bpy.data.meshes.new("around")
    bm.to_mesh(out)
    bm.free()
    for m in mats:
        out.materials.append(m)
    return out


def build(B):
    rec = B.EP.get("set_recipe") or {}
    around = rec.get("surround")
    if not around:
        return
    import blender_lights
    import blender_sets
    dark = {key: next((w for w in blender_lights.dark_kinds(B.EP) if w in key), "") for key in around["defs"]}
    hw, hd = (float(v) / 2 for v in rec.get("room") or (14.0, 12.0))
    y0, y1 = -hd - 1.0, -hd - 0.15
    # the left wall stopped a metre short of the front wall (sky in the gap), and the front wall had no trim
    for name, (xa, ya), (xb, yb), top, like in (("wall_left_end", (-hw, y1), (-hw, y0), 5.0, "wall_right"),
                                                ("trim_left_end", (0.05 - hw, y1), (0.05 - hw, y0), 1.2, "trim_right"),
                                                ("trim_front", (-hw, y0 + 0.05), (hw, y0 + 0.05), 1.2, "trim_right")):
        panel(B, name, [(xa, ya, 0), (xa, ya, top), (xb, yb, top), (xb, yb, 0)], like)
    models = {key: B.empty(f"around_model_{n}") for n, key in enumerate(around["defs"])}
    for key, model in models.items():                     # each kind is built once, every copy shares its meshes
        blender_sets.p_custom(model, {"kind": model.name}, around["defs"][key])
    B.bpy.context.view_layer.update()
    shared = {}
    for key, model in models.items():
        kids, inv = list(model.children_recursive), model.matrix_world.inverted()
        # a window's (a mystery's mirror's) glowing panes stay apart: they go dark at night one by one (blender_lights.night_windows)
        glass = [p.get("glow") for p in around["defs"][key]["parts"]] if dark[key] else []
        apart = {f"{model.name}_{n}" for n, glows in enumerate(glass) if glows}
        solid = [o for o in kids if o.type == "MESH" and o.name not in apart]
        shared[key] = [(_join(B, inv, solid), None)] + [(o.data, inv @ o.matrix_world) for o in kids if o not in solid]
        for o in (*kids, model):
            B.bpy.data.objects.remove(o)
    ROOTS.clear()
    for i, p in enumerate(around["props"]):
        # names say nothing about what it is: a "lamp" here would become a light (blender_lights), only windows go dark
        name = f"around_{dark[p['kind']] + '_' if dark[p['kind']] else ''}{i}"
        root = B.empty(name, None, (*p["pos"], p["z"]))
        root.rotation_euler = (0, 0, p["rot"])
        root.scale = (p["scale"],) * 3
        for n, (data, place) in enumerate(shared[p["kind"]]):
            o = B.bpy.data.objects.new(f"{name}_{n}", data)
            B.scene.collection.objects.link(o)
            o.parent = root
            if place is not None:
                o.matrix_local = place
            o.visible_shadow = False
        ROOTS.append(root)
    blender_sets.contact_shadows(ROOTS)
    print(f"[rooms] {len(ROOTS)} things along the other walls")


def hide(B):
    if not ROOTS:
        return
    Vector = B.Vector
    things = [(r, r.scale.copy(), B.bpy.data.objects.get(f"contact_{r.name}"),
               [o.matrix_world @ Vector(c) for o in r.children_recursive for c in o.bound_box]) for r in ROOTS]
    hidden = 0
    for cam, f0, f1 in B.SHOT_CAMS:
        views = []
        for fr in {f0, (f0 + f1) // 2, f1}:
            B.scene.frame_set(fr)
            at, look = cam.matrix_world.translation.copy(), cam.matrix_world.to_3x3() @ Vector((0, 0, -1))
            views.append((at, look, (cam.constraints[0].target.matrix_world.translation - at).dot(look)))
        for root, scale, shadow, corners in things:
            gone = any(min((c - at).dot(look) for c in corners) < far for at, look, far in views)
            hidden += gone
            root.scale = (0, 0, 0) if gone else scale     # by scale: night_windows keys hide_render on the glass
            for fr in (f0, f1):                           # both ends, or it would grow from shot to shot
                root.keyframe_insert("scale", frame=fr)
            if shadow:
                shadow.hide_render = gone
                shadow.keyframe_insert("hide_render", frame=f0)
    print(f"[rooms] hidden {hidden} times in {len(B.SHOT_CAMS)} shots")
