"""Real physics for chaos (2026-12-15, the user: "Do 7 with blenders own physics YES PLEASE"). A cast thing that is
flung or tips over was a hand-made arc / roll; now Blender's own rigid-body physics (Bullet) carries it on: a hidden
convex-hull proxy follows the hand-keyed motion for LAUNCH frames (so it leaves with that speed and spin), is let go,
and bounces off the floor and the set's furniture; the result is copied back onto the thing's keys, and it stays where
it lands until its next event. blender_cast.animate_thing queues each one (add); blender_cast.build runs them all in
one simulation at the end (run)."""
import bmesh
import bpy
from mathutils import Matrix, Vector

LAUNCH = 3          # frames the proxy follows the hand-keyed launch before the physics takes over
MAX_SECONDS = 5     # a simulation window never runs longer than this
NEAR = 6.0          # m: set props within this of a thrown thing are things it can hit
JOBS = []           # (root, meshes, f_start, f_end, hold_end, keep_scale, shadow, write_shadow, launch_at)


def add(root, f_start, hold_end, fps, keep_scale, shadow=None, write_shadow=None, launch_at=None):
    """Simulate from f_start for MAX_SECONDS at most, then hold where it landed until hold_end (its next event).
    launch_at = the hand-keyed frame whose pose (and the LAUNCH frames before it) it is let go in: a tip-over is
    let go half way over, or Bullet just stands it back up."""
    meshes = [o for o in root.children_recursive if o.type == "MESH"]
    if meshes:
        JOBS.append((root, meshes, f_start, min(hold_end, f_start + MAX_SECONDS * fps), hold_end, keep_scale,
                     shadow, write_shadow, launch_at or f_start + LAUNCH))


def _hull(name, meshes, root_mw):
    """A convex hull of the thing's meshes, in its root's frame (so the proxy's origin is the root's)."""
    inv = root_mw.inverted()
    dg = bpy.context.evaluated_depsgraph_get()
    bm = bmesh.new()
    for o in meshes:
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        m = inv @ ev.matrix_world
        step = max(1, len(me.vertices) // 400)                      # a hull doesn't need every vertex
        for v in me.vertices[::step]:
            bm.verts.new(m @ v.co)
        ev.to_mesh_clear()
    if len(bm.verts) < 4:
        bm.free()
        return None
    bmesh.ops.convex_hull(bm, input=bm.verts)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.hide_render = True
    return ob


def _collider(o, shape="CONVEX_HULL"):
    bpy.context.view_layer.objects.active = o
    bpy.ops.rigidbody.object_add(type="PASSIVE")
    o.rigid_body.collision_shape = shape
    o.rigid_body.friction, o.rigid_body.restitution = 0.7, 0.2


def run(scene):
    if not JOBS:
        return
    f0 = min(j[2] for j in JOBS)
    f1 = max(j[3] for j in JOBS)
    keep_frame = scene.frame_current
    if scene.rigidbody_world is None:
        bpy.ops.rigidbody.world_add()
    world = scene.rigidbody_world
    world.point_cache.frame_start, world.point_cache.frame_end = f0, f1
    made = []
    # the floor, and the set's furniture near any thrown thing
    bpy.ops.mesh.primitive_plane_add(size=200, location=(0, 0, 0))
    floor = bpy.context.active_object
    floor.hide_render = True
    bpy.ops.rigidbody.object_add(type="PASSIVE")
    floor.rigid_body.collision_shape = "BOX"
    floor.rigid_body.friction, floor.rigid_body.restitution = 0.8, 0.25
    made.append(floor)
    scene.frame_set(f0)
    spots = [j[0].matrix_world.translation.copy() for j in JOBS]
    cast_meshes = {o for j in JOBS for o in j[1]}
    for o in list(scene.objects):
        if o.type != "MESH" or o in cast_meshes or o.rigid_body or not len(o.data.vertices):
            continue
        if o.get("room_wall") or o.name.startswith(("wall_front", "wall_right")):   # a room keeps it inside
            _collider(o, "MESH")
            made.append(o)
            continue
        if not o.visible_get() or o.hide_render:
            continue
        if not (o.name.startswith(("st_", "base_", "p_", "imp_", "custom_", "around_")) or "prop" in o.name):
            continue                                                  # her, the cast, the sky: not furniture
        if o.dimensions.z > 3.5 or min(o.dimensions.x, o.dimensions.y) < 0.02:
            continue
        c = o.matrix_world.translation
        if any((Vector((c.x - s.x, c.y - s.y)).length < NEAR) for s in spots):
            _collider(o)
            made.append(o)
    print(f"[physics] {len(made) - 1} things in the set to bounce off", flush=True)
    proxies = []
    for root, meshes, fs, fe, hold, keep_scale, shadow, write_shadow, la in JOBS:
        scene.frame_set(fs)
        px = _hull(f"phys_{root.name}", meshes, root.matrix_world)
        if px is None:
            continue
        bpy.context.view_layer.objects.active = px
        bpy.ops.rigidbody.object_add(type="ACTIVE")
        rb = px.rigid_body
        rb.collision_shape = "CONVEX_HULL"
        rb.mass, rb.friction, rb.restitution = 1.0, 0.6, 0.35
        rb.linear_damping, rb.angular_damping = 0.1, 0.2
        poses = {}
        for k in range(LAUNCH + 1):                                   # the hand-made launch, read first
            scene.frame_set(la - LAUNCH + k)
            poses[fs + k] = root.matrix_world.copy()
        vs = [v.co.copy() for v in px.data.vertices]
        for f, m in poses.items():                  # never inside the floor (a tilted box's corner went under it,
            low = min((m @ v).z for v in vs)        # and Bullet shot it out upright)
            if low < 0:
                poses[f] = Matrix.Translation((0, 0, -low)) @ m
        # Bullet weighs a body round its origin: a prop's origin is its bottom, so a toppled box rolled back up
        # like a weighted toy - the proxy's origin goes to the middle of its shape
        lo = Vector([min(v[i] for v in vs) for i in range(3)])
        hi = Vector([max(v[i] for v in vs) for i in range(3)])
        mid = Matrix.Translation((lo + hi) / 2)
        px.data.transform(mid.inverted())
        px.data.update()
        for f in range(fs, fs + LAUNCH + 1):                          # follows it, then is let go
            px.matrix_world = poses[f] @ mid
            px.keyframe_insert("location", frame=f)
            px.keyframe_insert("rotation_euler", frame=f)
            px.keyframe_insert("scale", frame=f)
            rb.kinematic = f < fs + LAUNCH
            rb.keyframe_insert("kinematic", frame=f)
        proxies.append((px, root, fs, fe, hold, keep_scale, shadow, write_shadow, poses, mid.inverted()))
        made.append(px)
    # step the simulation frame by frame (the cache fills as it goes) and copy each proxy onto its thing
    out = {id(p[1]): {} for p in proxies}
    for f in range(f0, f1 + 1):
        scene.frame_set(f)
        for px, root, fs, fe, *rest in proxies:
            if fs <= f <= fe:
                out[id(root)][f] = px.matrix_world @ rest[-1]                 # back to the thing's own origin
    for px, root, fs, fe, hold, keep_scale, shadow, write_shadow, poses, _ in proxies:
        frames = out[id(root)]
        if not frames:
            continue
        frames.update(poses)                                          # the launch itself, as handed to Bullet
        last = frames[max(frames)]
        for f in range(fs, hold + 1):
            m = frames.get(f, last)
            loc, rot, _ = m.decompose()
            root.location = loc
            root.rotation_euler = rot.to_euler("XYZ")
            root.scale = keep_scale
            for path in ("location", "rotation_euler", "scale"):
                root.keyframe_insert(path, frame=f)
            if write_shadow and shadow is not None:
                write_shadow(shadow, Vector((loc.x, loc.y, 0.0)), f)
        print(f"[physics] {root.name}: simulated frames {fs + LAUNCH}-{fe}, lands at "
              f"({last.translation.x:.1f}, {last.translation.y:.1f}, {last.translation.z:.2f})", flush=True)
    # tidy up: the proxies, the floor and the world go; the keys stay
    for o in made:
        if o.rigid_body:
            bpy.context.view_layer.objects.active = o
            bpy.ops.rigidbody.object_remove()
    for px, *_ in proxies:
        bpy.data.objects.remove(px, do_unlink=True)
    bpy.data.objects.remove(floor, do_unlink=True)
    bpy.ops.rigidbody.world_remove()
    JOBS.clear()
    scene.frame_set(keep_frame)

