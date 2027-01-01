"""
Keys that come one a frame, written together. keyframe_insert works its whole curve out again at every key, so a video three times
as long took nine times as long to build (11 shots, two people: 3 of 4 minutes, 2027-01-01).

    key(pose_bone, "rotation_quaternion", frame)      instead of keyframe_insert, while nobody looks at another frame
    flush()                                           before anything does: scene.frame_set, curves, a plain keyframe_insert

To hold something, key both sides of every switch (the frame before it too): Blender 5.3 makes keys that ease, and ignores
keyframe_new_interpolation_type when it runs a script. A curve that is made to hold (CONSTANT) stays so, for the keys added here as well.
"""
from array import array

WAITING = {}                      # (thing, path) -> (thing, path, {frame: value})


def key(thing, path, fr):
    """As thing.keyframe_insert(path, frame=fr), once flush() is called. The last value for a frame counts."""
    value = getattr(thing, path)
    WAITING.setdefault((thing.as_pointer(), path), (thing, path, {}))[2][fr] = tuple(value) if hasattr(value, "__len__") else (value,)


def flush():
    """Writes what waits. The first key is Blender's own (it makes the curves), the others are added to it."""
    if not WAITING:
        return
    from bpy_extras.anim_utils import action_get_channelbag_for_slot
    bags = {}                     # thing with the action -> {(path, index): curve}
    for thing, path, keys in WAITING.values():
        frames = sorted(keys)
        setattr(thing, path, keys[frames[0]] if len(keys[frames[0]]) > 1 else keys[frames[0]][0])
        thing.keyframe_insert(path, frame=frames[0])
        setattr(thing, path, keys[frames[-1]] if len(keys[frames[-1]]) > 1 else keys[frames[-1]][0])
    for thing, path, keys in WAITING.values():
        owner, frames = thing.id_data, sorted(keys)
        if owner not in bags:
            ad = owner.animation_data
            bags[owner] = {(c.data_path, c.array_index): c for c in action_get_channelbag_for_slot(ad.action, ad.action_slot).fcurves}
        full = path if thing == owner else thing.path_from_id(path)
        for i in range(len(keys[frames[0]])):
            points = bags[owner][full, i].keyframe_points
            if len(points) != 1:                  # it had keys before: in between them, one by one
                for fr in frames[1:]:
                    points.insert(fr, keys[fr][i])
                continue
            like = {}                             # (new points have no kind of their own)
            for what in ("interpolation", "handle_left_type", "handle_right_type", "easing"):
                one = array("i", [0])
                points.foreach_get(what, one)
                like[what] = one
            points.add(len(frames) - 1)
            points.foreach_set("co", [x for fr in frames for x in (fr, keys[fr][i])])
            for what, one in like.items():
                points.foreach_set(what, one * len(frames))
            bags[owner][full, i].update()
    WAITING.clear()


if __name__ == "__main__":        # blender -b --factory-startup --python-exit-code 1 --python pipeline/blender_keys.py
    import bpy

    HOLDS = {1: 0, 29: 0, 30: 1, 59: 1, 60: 0}        # a switch keyed on both sides

    def made(one_by_one):
        """A bone, an object and a shape key moved for 60 frames, one value corrected -> every curve, as Blender has it."""
        bpy.ops.wm.read_factory_settings(use_empty=True)
        rig = bpy.data.objects.new("Rig", bpy.data.armatures.new("Rig"))
        box = bpy.data.objects.new("Box", bpy.data.meshes.new("Box"))
        box.data.from_pydata([(0, 0, 0)], [], [])
        for o in (rig, box):
            bpy.context.collection.objects.link(o)
        bpy.context.view_layer.objects.active = rig
        bpy.ops.object.mode_set(mode="EDIT")
        rig.data.edit_bones.new("a").tail = (0, 0, 1)
        bpy.ops.object.mode_set(mode="OBJECT")
        box.shape_key_add(name="Basis")
        smile, bone = box.shape_key_add(name="smile"), rig.pose.bones["a"]
        held, still = bpy.data.objects.new("Held", None), bpy.data.objects.new("Still", None)
        for o in (held, still):
            bpy.context.collection.objects.link(o)
        for f in (1, 30):                       # made to hold by hand, and keys come on top: one between, two after
            held.location.x = f
            held.keyframe_insert("location", frame=f)
        for c in held.animation_data.action.layers[0].strips[0].channelbags[0].fcurves:
            for p in c.keyframe_points:
                p.interpolation = "CONSTANT"
        put = (lambda t, p, f: t.keyframe_insert(p, frame=f)) if one_by_one else key
        for f in range(1, 61):
            for again in (0, 1):
                bone.rotation_quaternion = (1, f * f % 7 / 9, again, 0)
                put(bone, "rotation_quaternion", f)
            box.location.x, smile.value = f % 5, f % 3 / 3
            put(box, "location", f)
            put(smile, "value", f)
            if f in HOLDS:
                still.location.x = HOLDS[f]
                put(still, "location", f)
            if f in (15, 40, 60):
                held.location.x = f
                put(held, "location", f)
        flush()
        curve = {o: next(c for c in o.animation_data.action.layers[0].strips[0].channelbags[0].fcurves if not c.array_index) for o in (held, still)}
        for f in range(1, 61):
            assert curve[still].evaluate(f) == HOLDS[max(k for k in HOLDS if k <= f)], ("slides", f)
            assert curve[held].evaluate(f) == max(k for k in (1, 15, 30, 40, 60) if k <= f), ("doesn't hold", f)
        return {(a.name, c.data_path, c.array_index): [(*p.co, *p.handle_left, *p.handle_right, p.interpolation, p.handle_left_type, p.easing)
                                                       for p in c.keyframe_points]
                for a in bpy.data.actions for s in a.slots for c in a.layers[0].strips[0].channelbag(s).fcurves}
    old, new = made(True), made(False)
    assert len(old) == 14 and old == new, [k for k in old if old[k] != new.get(k)]
    print("keys ok", len(old), "curves")
