"""blender_faces: where an imported person's head is - by its head bone, else the top part, bigger for a big head."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
import blender_faces as BF  # noqa: E402

BLENDER = Path(r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe")

# A 2 m body with its head from 1.75 m up: on a "Head" bone that has turned, and without any bones. The guest isn't on
# yet (shrunk to 0) when the head is looked for.
IN_BLENDER = '''
import bpy, json, sys, types
sys.path.insert(0, {pipeline!r})
from mathutils import Vector
import blender_faces as BF
out = {{}}
for rigged in (True, False):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    link = bpy.context.scene.collection.objects.link
    root, holder = bpy.data.objects.new("root", None), bpy.data.objects.new("holder", None)
    link(root); link(holder)
    holder.parent, holder.scale = root, (0.5, 0.5, 0.5)
    me = bpy.data.meshes.new("Body")
    box = lambda w, a, b: [(x, y, z) for x in (-w, w) for y in (-w, w) for z in (a, b)]
    me.from_pydata(box(0.6, 0, 3.4) + box(0.3, 3.5, 4.0), [], [])
    body = bpy.data.objects.new("Body", me); link(body); body.parent = holder
    if rigged:
        arm = bpy.data.objects.new("Rig", bpy.data.armatures.new("Rig")); link(arm); arm.parent = holder; body.parent = arm
        bpy.context.view_layer.objects.active = arm
        bpy.ops.object.mode_set(mode="EDIT")
        for name, a, b in (("Spine", 0, 3.5), ("Head", 3.5, 4.0)):
            bone = arm.data.edit_bones.new(name); bone.head, bone.tail = (0, 0, a), (0, 0, b)
        arm.data.edit_bones["Head"].parent = arm.data.edit_bones["Spine"]
        bpy.ops.object.mode_set(mode="OBJECT")
        body.vertex_groups.new(name="Spine").add(list(range(8)), 1.0, "REPLACE")
        body.vertex_groups.new(name="Head").add(list(range(8, 16)), 1.0, "REPLACE")
        arm.pose.bones["Spine"].location = (0.2, 0, 0)                  # an animation carries the head 10 cm to the side
    root.scale = (0, 0, 0)
    bpy.context.view_layer.update()
    at, face, _ = BF._imported(root, types.SimpleNamespace(Vector=Vector))
    root.scale = (1, 1, 1)
    bpy.context.view_layer.update()
    pts = [at() @ Vector(p) for p in face]
    out["bone" if rigged else "top"] = [min(p.x for p in pts), max(p.x for p in pts), min(p.z for p in pts), max(p.z for p in pts)]
print("FACES", json.dumps(out))
'''


def box(w, low, high):
    return [(x, z) for x in (-w, w) for z in (low, high)]


class Neck(unittest.TestCase):
    """Models 1 m tall without a head bone: the box goes down to the chin at least."""

    def test_a_normal_person(self):
        self.assertAlmostEqual(BF._neck(box(0.25, 0, 0.8) + box(0.07, 0.87, 1.0)), 1 - BF.TOP_PART[0])

    def test_a_tall_hat(self):                          # hat 0.8-1.0, face 0.67-0.8
        self.assertLess(BF._neck(box(0.25, 0, 0.64) + box(0.1, 0.67, 0.8) + box(0.04, 0.8, 1.0)), 0.67)

    def test_a_big_head(self):                          # a blocky figure: half of it is head
        self.assertLess(BF._neck(box(0.2, 0, 0.5) + box(0.22, 0.5, 1.0)), 0.5)

    def test_never_all_of_it(self):
        self.assertAlmostEqual(BF._neck(box(0.8, 0, 1.0)), 1 - BF.TOP_PART[1])


@unittest.skipUnless(BLENDER.exists(), "needs Blender")
class InBlender(unittest.TestCase):
    def test_head_bone_and_no_bone(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "t.py"
            f.write_text(IN_BLENDER.format(pipeline=str(ROOT / "pipeline")), encoding="utf-8")
            r = subprocess.run([str(BLENDER), "-b", "--factory-startup", "--python", str(f)], capture_output=True,
                               text=True, encoding="utf-8", errors="replace", timeout=120)
        line = next((ln for ln in r.stdout.splitlines() if ln.startswith("FACES")), None)
        self.assertIsNotNone(line, r.stdout[-1500:] + r.stderr[-1500:])
        got = json.loads(line[5:])
        self.assertEqual([round(abs(v), 2) for v in got["bone"][2:]], [1.75, 2.0])       # the head alone, at its real size
        self.assertAlmostEqual(abs(got["bone"][0] + got["bone"][1]) / 2, 0.1, 2)         # where the animation has it
        self.assertLess(got["top"][2], 1.4)
        self.assertAlmostEqual(got["top"][3], 2.0, 2)


if __name__ == "__main__":
    unittest.main()
