"""Skits: nothing under a skirt is ever seen. Rays from the lens, in Blender, no pictures; the two people are made up, in very short skirts:
the cake skit's moments on the knees, and every touch, standing and on the couch."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "pipeline"), str(ROOT / "tests")]
import test_skit as K  # noqa: E402

K.CHECKS["under skirts"] = r'''
from itertools import product
import skit_beats as B, skit_gags, skit_places, skit_rooms, skit_scene, skit_story as T

def dressed(legs, arms):
    """A made-up person with round thighs, a shirt, shorts, and a skirt that ends 15 cm below the hips: its front hangs on a bone of each leg, as VRoid's do."""
    there = set(WORK.iterdir())
    person(legs, arms)
    bpy.ops.wm.open_mainfile(filepath=str(next(iter(set(WORK.iterdir()) - there))))
    rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")
    hip, knee = (rig.data.edit_bones["J_Bip_L_" + n].head.z for n in ("UpperLeg", "LowerLeg"))
    for e, s in (("L", 1), ("R", -1)):
        b = rig.data.edit_bones.new(f"J_Sec_{e}_SkirtFront_01")
        b.head, b.tail, b.parent = (s * .07, -.1, hip), (s * .07, -.1, hip - .15), rig.data.edit_bones[f"J_Bip_{e}_UpperLeg"]
    bpy.ops.object.mode_set(mode="OBJECT")
    points, faces, kinds, holds = [], [], [], []
    def tube(rings, kind, hold, n=16):                                     # rings: (middle, half as wide, half as deep); hold(x, y) = {bone: how much}
        first = len(points)
        for (mx, my, z), w, d in rings:
            for i in range(n):
                x, y = w * math.sin(math.tau * i / n), -d * math.cos(math.tau * i / n)
                points.append((mx + x, my + y, z)); holds.append(hold(x, y))
        for r, i in product(range(len(rings) - 1), range(n)):
            a, b = first + r * n + i, first + r * n + (i + 1) % n
            faces.append((a, b, b + n, a + n)); kinds.append(kind)
    def front(x, y):
        k = max(0, min(1, (.02 - y) / .06))                                # 1 = it hangs on the legs, 0 = on the hips
        left = max(0, min(1, .5 + x / .08))
        return {"J_Sec_L_SkirtFront_01": k * left, "J_Sec_R_SkirtFront_01": k * (1 - left), "J_Bip_C_Hips": 1 - k}
    tube([((0, 0, hip + .1), .12, .09), ((0, 0, hip), .17, .13), ((0, 0, hip - .15), .21, .18)], "Bottoms_01", front)
    tube([((0, 0, hip - .05), .13, .09), ((0, 0, hip - .02), .15, .11), ((0, 0, hip + .06), .13, .1)], "Shorts_01", lambda x, y: {"J_Bip_C_Hips": 1})
    chest = lambda x, y: {"J_Bip_C_Chest": 1}
    tube([((0, 0, hip + .02), .175, .14), ((0, 0, hip + .09), .16, .13)], "Tops_01", lambda x, y: {"J_Bip_C_Hips": 1})      # the shirt hangs over the waistband
    tube([((0, 0, hip + .07), .17, .14), ((0, 0, hip + .25), .15, .12), ((0, 0, hip + .42), .12, .09), ((0, 0, hip + .44), .01, .01)], "Tops_01", chest)
    for e, s in (("L", 1), ("R", -1)):
        tube([((s * .0717, 0, z), .065, .07) for z in (hip - .03, (hip + knee) / 2, knee)], "Body_00_SKIN leg", lambda x, y, e=e: {f"J_Bip_{e}_UpperLeg": 1}, 10)
    me = bpy.data.meshes.new("Clothes"); me.from_pydata(points, [], faces)
    for name in dict.fromkeys(kinds):
        me.materials.append(bpy.data.materials.get(name) or bpy.data.materials.new(name))
    for f, kind in zip(me.polygons, kinds):
        f.material_index = list(dict.fromkeys(kinds)).index(kind)
    o = bpy.data.objects.new("Clothes", me); bpy.context.scene.collection.objects.link(o); o.parent = rig
    for i, hold in enumerate(holds):
        for name, k in hold.items():
            if k:
                (o.vertex_groups.get(name) or o.vertex_groups.new(name=name)).add([i], k, "REPLACE")
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = body = bpy.data.objects["Body"]; body.select_set(True); o.select_set(True)
    bpy.ops.object.join()
    body.modifiers.new("rig", "ARMATURE").object = rig
    blend = WORK / f"dressed{len(list(WORK.iterdir()))}.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend), copy=True)
    return blend

def seen():
    """How many places on everybody's shorts the lens sees, and how many heads (so that nothing else stands before the lens)."""
    bpy.context.view_layer.update()
    graph, lens = bpy.context.evaluated_depsgraph_get(), stage.camera.matrix_world
    eye, back, count, heads = lens.translation, lens.inverted(), 0, 0
    hidden = lambda o: o.hide_render or any(c.hide_render for c in o.users_collection)
    def meets(p):                                                          # the first thing one can see on the way to p
        at, way = eye.copy(), (p - eye).normalized()
        for _ in range(12):
            hit, place, _, face, o, _ = stage.scene.ray_cast(graph, at, way, distance=(p - at).length + .005)
            if not hit or not hidden(o):
                return (o, face) if hit else None
            at = place + way * .001
    def inside(p):
        q = back @ p
        return q.z < 0 and abs(q.x / q.z) < .2025 and abs(q.y / q.z) < .36
    for p in (stage.a, stage.b):
        if p.arm.hide_render:
            continue
        body = p.body_mesh.evaluated_get(graph)
        shorts = [f for f in body.data.polygons if body.data.materials[f.material_index].name.startswith("Shorts")]
        for f in shorts:
            corners = [body.matrix_world @ body.data.vertices[i].co for i in f.vertices]
            for a, b in product((.1, .5, .9), repeat=2):
                q = corners[0].lerp(corners[1], a).lerp(corners[3].lerp(corners[2], a), b)
                count += inside(q) and (m := meets(q)) is not None and m[0].name == p.body_mesh.name and m[1] == f.index
        q = where(p, "J_Bip_C_Head") + V((0, 0, .1))
        heads += inside(q) and (m := meets(q)) is not None and m[0].name in {o.name for o in p.objects}
    return count, heads

two = [dressed(1, 1), dressed(1.12, .95)]
out = {}
for one, other in (two, two[::-1]):
    K.setup()
    stage = K.stage
    stage.a, stage.b = P.Person(one), P.Person(other)
    stage.a.loud = stage.b.loud = .3
    stage.mood = skit_places.PLACES["kitchen"](stage)
    shape = B.SHAPES["cake_heist"]
    long = {k: T.guess_seconds(x["say"]) for k, x in shape["lines"].items()}
    def play(name, step, shot, every, first=0):
        rows = out.setdefault(name, [])
        for f in range(first, round(shot["dur"] * 30), every):
            step(f / 30, shot["dur"], shot["v"])
            rows.append([round(f / 30, 2), *seen()])
    for shot in B.clock(shape, long):
        if shot["id"] in ("laser", "pounce"):
            stage.at = [B.pieces_at(shape["lines"][k]["show"], None, long[k]) for k in shot["keys"]]
            mine = bpy.data.collections.new("things"); stage.scene.collection.children.link(mine); K.into(mine)
            play(shot["id"], skit_gags.GAGS[shot["id"]](stage), shot, 3)
            for o in list(mine.objects):
                bpy.data.objects.remove(o)
    stage.place.hide_render = True
    stage.light, stage.rooms, stage.things, stage.seed = skit_rooms.lights(stage), {}, {}, 3
    for do, pose in product(T.TOUCHES, ("sit", "stand")):
        who = {"pose": pose, "mood": "soft", "act": "talk"}
        shot, = T._shots([{"place": "living_room", "light": "day", "view": "both", "a": who, "b": {**who, "mood": "happy"}, "things": [], "event": "none",
                           "beyond": None, "lines": [], "touch": {"do": do, "by": "a"}}])
        skit_scene.doors([shot]); skit_scene.rests([shot], 3)
        stage.at = []
        mine = bpy.data.collections.new("things"); stage.scene.collection.children.link(mine); K.into(mine)
        play(f"{do} {pose}", skit_scene.scene(stage, shot), shot, 8, 10)
        for o in list(mine.objects):
            bpy.data.objects.remove(o)
'''


@unittest.skipUnless(K.BLENDER.exists(), "needs Blender")
class UnderSkirts(unittest.TestCase):
    def test_nothing_is_seen(self):
        out = K.blender("under skirts")
        self.assertEqual(len(out), 2 + 2 * 8)
        for name, rows in out.items():
            with self.subTest(name):
                self.assertEqual([(t, places) for t, places, _ in rows if places], [],
                                 "(second, places on the shorts that the lens sees). Never allowed: raise the camera, film from above the lap, or let what covers the lap follow the hips.")
                self.assertGreaterEqual(sum(heads > 0 for *_, heads in rows), len(rows) * (1 if name == "laser" else .2))       # no wall or ceiling before the lens


if __name__ == "__main__":
    unittest.main()
