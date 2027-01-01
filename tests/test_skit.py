"""Skits in Blender: a character with other arms and legs than the catgirl's still reaches everything; the gags and their pictures."""
import json
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "pipeline"))
import skit_beats as B  # noqa: E402

BLENDER = Path(r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe")

# What every check starts with: an empty stage, and person(...) = a made-up VRoid character saved as a .blend and loaded.
# Her sizes are the catgirl's, except legs and arms: `legs` and `arms` times as long.
START = '''
import bpy, json, math, sys
from pathlib import Path
sys.path.insert(0, {pipeline!r})
import skit_kit as K
import skit_people as P
V = K.V
WORK = Path({work!r})

def person(legs=1.2, arms=.85, shoes=True, body=None):
    K.setup()
    thigh, shin, ankle = .4047 * legs, .4547 * legs, .1048
    hip = ankle + shin + thigh
    up = lambda z: hip + z                                                # heights above the hips
    rig = bpy.data.objects.new("Armature", bpy.data.armatures.new("rig"))
    rig.rotation_mode = "QUATERNION"                                      # as the VRM add-on leaves it
    K.stage.scene.collection.objects.link(rig)
    bpy.context.view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode="EDIT")

    def bone(name, a, b, parent=None):
        e = rig.data.edit_bones.new(name)
        e.head, e.tail, e.parent = a, b, rig.data.edit_bones[parent] if parent else None

    bone("J_Bip_C_Hips", (0, 0, up(.04)), (0, 0, up(.09)))
    bone("J_Bip_C_Spine", (0, 0, up(.09)), (0, 0, up(.2)), "J_Bip_C_Hips")
    bone("J_Bip_C_Chest", (0, 0, up(.2)), (0, 0, up(.44)), "J_Bip_C_Spine")
    bone("J_Bip_C_Neck", (0, 0, up(.44)), (0, 0, up(.515)), "J_Bip_C_Chest")
    bone("J_Bip_C_Head", (0, 0, up(.515)), (0, 0, up(.6)), "J_Bip_C_Neck")
    for e, s in (("L", 1), ("R", -1)):
        bone(f"J_Adj_{{e}}_FaceEye", (s * .017, 0, up(.577)), (s * .017, -.04, up(.577)), "J_Bip_C_Head")
        bone(f"J_Bip_{{e}}_UpperLeg", (s * .0717, 0, hip), (s * .0717, 0, hip - thigh), "J_Bip_C_Hips")
        bone(f"J_Bip_{{e}}_LowerLeg", (s * .0717, 0, hip - thigh), (s * .0717, 0, ankle), f"J_Bip_{{e}}_UpperLeg")
        bone(f"J_Bip_{{e}}_Foot", (s * .0717, 0, ankle), (s * .0717, -.1, ankle), f"J_Bip_{{e}}_LowerLeg")
        bone(f"J_Bip_{{e}}_Shoulder", (s * .02, 0, up(.404)), (s * .099, 0, up(.404)), "J_Bip_C_Chest")
        x = [.099]
        for length in (.2141, .1995, .0616, .0345, .0212, .0106):          # upper arm, forearm, palm, three finger bones
            x.append(x[-1] + length * arms)
        bone(f"J_Bip_{{e}}_UpperArm", (s * x[0], 0, up(.404)), (s * x[1], 0, up(.404)), f"J_Bip_{{e}}_Shoulder")
        bone(f"J_Bip_{{e}}_LowerArm", (s * x[1], 0, up(.404)), (s * x[2], 0, up(.404)), f"J_Bip_{{e}}_UpperArm")
        bone(f"J_Bip_{{e}}_Hand", (s * x[2], 0, up(.404)), (s * x[3], 0, up(.404)), f"J_Bip_{{e}}_LowerArm")
        for f, y in (("Index", -.02), ("Middle", 0), ("Ring", .02), ("Little", .04), ("Thumb", -.04)):
            parent = f"J_Bip_{{e}}_Hand"
            for n in (1, 2, 3):
                bone(f"J_Bip_{{e}}_{{f}}{{n}}", (s * x[n + 2], y, up(.404)), (s * x[n + 3], y, up(.404)), parent)
                parent = f"J_Bip_{{e}}_{{f}}{{n}}"
    bpy.ops.object.mode_set(mode="OBJECT")

    def mesh(name, squares):                                               # squares: material name, x half, y, z from, z to
        me = bpy.data.meshes.new(name)
        me.from_pydata([p for _, w, y, a, b in squares for p in ((-w, y, a), (w, y, a), (w, y, b), (-w, y, b))], [],
                       [tuple(range(i, i + 4)) for i in range(0, 4 * len(squares), 4)])
        for i, (material, *_) in enumerate(squares):
            me.materials.append(bpy.data.materials.new(material)); me.polygons[i].material_index = i
        o = bpy.data.objects.new(name, me)
        K.stage.scene.collection.objects.link(o)
        o.parent = rig
        return o

    mesh("Body", [("Body_00_SKIN foot", .05, 0, .02, .1), ("Body_00_SKIN leg", .05, 0, .1, .5)] + [("Shoes_01", .06, 0, 0, .1626)] * shoes)
    mesh("Hair", [("HAIR", .1, .1, up(.5), up(.7))])
    face = mesh("Face", [("Face_00_SKIN", .1, -.08, up(.48), up(.7)), ("FaceMouth_00_FACE", .02, -.078, up(.505), up(.531))])
    for key in ("Basis", "Fcl_MTH_A", "Fcl_EYE_Close"):
        face.shape_key_add(name=key)
    blend = WORK / f"person{{len(list(WORK.iterdir()))}}.blend"            # Blender never writes over a file it has read from
    bpy.ops.wm.save_as_mainfile(filepath=str(blend), copy=True)
    K.setup()
    return P.Person(blend, body)

def where(p, bone, end="head"):
    bpy.context.view_layer.update()
    return p.arm.matrix_world @ getattr(p.arm.pose.bones[bone], end)

def ankles(p, *goals):                                                    # how far the worse ankle is from its goal
    return max((where(p, f"J_Bip_{{e}}_Foot") - V(g)).length for e, g in zip("LR", goals))

def hands(p, *goals):                                                     # the same for the tips of the middle fingers
    return max((where(p, f"J_Bip_{{e}}_Middle3", "tail") - V(g)).length for e, g in zip("LR", goals))
'''

CHECKS = {
    # Two rings thinner than a pixel in front of her face, as glasses have: a flat band cut open at every piece, and a closed tube.
    "wires": '''
person(1, 1)
bpy.ops.wm.open_mainfile(filepath=str(next(WORK.glob("person*.blend"))))
bpy.ops.wm.save_as_mainfile(filepath=str(WORK / "without.blend"), copy=True)
o = bpy.data.objects["Body"]
TURN, thin, eyes = 2 * math.pi, .0014, .1048 + .4547 + .4047 + .577
at = lambda i, across, out: ((.025 + across) * math.sin(i * TURN / 24), -.09 + out, eyes + (.025 + across) * math.cos(i * TURN / 24))
old = [([v.co[:] for v in o.data.vertices[i:i + 4]], o.data.materials[i // 4]) for i in range(0, len(o.data.vertices), 4)]
half = thin / 2
band = [[at(i, -half, 0), at(i, half, 0), at(i + 1, half, 0), at(i + 1, -half, 0)] for i in range(24)]
points, faces, kinds = [], [], []
for square, kind in [(s, 0) for s, _ in old] + [(s, 1) for s in band]:
    faces.append(tuple(range(len(points), len(points) + 4))); points += square; kinds.append(kind)
first = len(points)
corners = (-half, -half), (half, -half), (half, half), (-half, half)
points += [at(i, a, .05 + b) for i in range(24) for a, b in corners]
for i in range(24):
    for k in range(4):
        faces.append(tuple(first + n for n in (4 * i + k, 4 * i + (k + 1) % 4, 4 * ((i + 1) % 24) + (k + 1) % 4, 4 * ((i + 1) % 24) + k)))
        kinds.append(2)
me = bpy.data.meshes.new("Body")
me.from_pydata(points, [], faces)
for name in ("Shoes_01", "band", "tube"):
    me.materials.append(bpy.data.materials.new(name))
for f, k in zip(me.polygons, kinds):
    f.material_index = k
o.data = me
bpy.ops.wm.save_as_mainfile(filepath=str(WORK / "wires.blend"), copy=True)
K.setup()
from skit_gags import GAGS
import skit_beats as B
stage = K.stage
stage.a, stage.b = P.Person(WORK / "wires.blend"), P.Person(WORK / "without.blend")
stage.place, stage.laser, stage.mood, stage.at = bpy.data.collections.new("none"), K.mat("#ff0000"), lambda *light: None, [[0, .5], [0, .5]]
out = {}
def widths():
    bpy.context.view_layer.update()
    body = stage.a.body_mesh.evaluated_get(bpy.context.evaluated_depsgraph_get())
    p = [body.matrix_world @ v.co for v in body.data.vertices]
    pixel = (p[first] - stage.camera.location).length * .72 / 384         # 36 mm high at a 50 mm lens
    n = 4 * len(old)
    apart = max((p[n + 4 * i + 2] - p[n + 4 * (i + 1) + 1]).length for i in range(23))
    return [(p[n + 1] - p[n]).length / pixel, (p[first + 1] - p[first]).length / pixel, apart, (p[n + 1] - p[n]).length]
for gag in ("ask", "lights"):
    GAGS[gag](stage)(.1, 3, [[0, 1], [1.5, 2]])
    out[gag] = widths()
head = where(stage.a, "J_Bip_C_Head")
K.cam(head + V((0, -.6, 0)), head)
stage.a.thicken()
out["close"] = widths()
out["others"] = [stage.b.wires, "wires" in (stage.b.body_mesh.data.shape_keys.key_blocks if stage.b.body_mesh.data.shape_keys else ())]
''',
    "reach": '''
p = person()
low = .1048                                                               # her ankles when she stands flat
goals = (.2, -.25, 1.2), (-.2, -.2, 1.25)
p.stand(1, 2, 0, L=goals[0], R=goals[1], curl=(0, 0))
out = {"ankle": ankles(p, (1.085, 2.03, low), (.915, 2.03, low)), "hand": hands(p, *(V(g) + V((1, 2, 0)) for g in goals))}
p.stand(0, 0, 0)
out["hanging"] = [list(where(p, f"J_Bip_{e}_Middle3", "tail")) for e in "LR"]
p.walk(0, 0, 0, 0)                                                        # her left foot in front, her right one behind
out["walk"] = ankles(p, (.06, .03 - .16, low), (-.06, .03 + .16, low))
p.walk(0, 0, .25, 0)
out["lifted"] = [where(p, f"J_Bip_{e}_Foot").z - low for e in "LR"]
p.loaf(0, 0, 0)
out["knees"] = [where(p, f"J_Bip_{e}_LowerLeg").z for e in "LR"]
out["seat"] = where(p, "J_Bip_L_UpperLeg").z
p.rise(0, 0, 0, 0)
out["ducked"] = where(p, "J_Bip_C_Head").z
p.rise(0, 0, 1, 0, curl=(0, 0))
out["risen"] = where(p, "J_Bip_C_Head").z
out["rise"] = max(ankles(p, (.085, .03, low), (-.085, .03, low)), hands(p, (.12, -.25, .96), (-.12, -.25, .96)))
''',
    "body": '''
p = person()
out = {"measured": p.body, "fixed": P.FIXED,
       "skin": [p.body_mesh.data.materials[f.material_index].name.split(".")[0] for f in p.body_mesh.data.polygons]}
p = person(shoes=False)
out["barefoot"] = [p.body["shoe_cut"], len(p.body_mesh.data.polygons)]
p = person(body={**P.FIXED, "thigh": .4})
out["given"] = p.body["thigh"]
''',
    "face": '''
p = person()
thing = K.ball(.01, (0, 0, 0), K.mat("#ffffff"))
spot = V(p.body["frosting"][0])
p.stand(3, 0, 0); p.stick(thing, spot)
head = where(p, "J_Bip_C_Head")
out = {"straight": (thing.matrix_world.translation - spot - V((3, 0, -.004))).length}
p.stand(3, 0, 0, yaw=math.pi, head=(.4, .3)); p.stick(thing, spot)
out["turned"] = thing.matrix_world.translation.y - where(p, "J_Bip_C_Head").y
p.loud = 1.0; p.stand(0, 0, 0, keys=p.face({"Fcl_MTH_Fun": 1}, P.blink(1.0, 1.0)))
keys = p.face_mesh.data.shape_keys.key_blocks
out["mouth"], out["eyes"] = keys["Fcl_MTH_A"].value, keys["Fcl_EYE_Close"].value
out["smile"] = p.face({"Fcl_MTH_Fun": 1})["Fcl_MTH_Fun"]
p.show(False); out["hidden"] = all(o.hide_render for o in p.objects)
p.show(True); out["shown"] = not any(o.hide_render for o in p.objects)
''',
    # A flared skirt on a front bone of each leg, .2 m before a leg that is .06 thick.
    "skirt": '''
plain = person(1, 1)
out = {"plain": len(plain.skirt)}
bpy.ops.wm.open_mainfile(filepath=str(next(WORK.glob("person*.blend"))))
rig = next(o for o in bpy.data.objects if o.type == "ARMATURE")
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode="EDIT")
hip = rig.data.edit_bones["J_Bip_L_UpperLeg"].head.z
points, names = [], []
for e, s in (("L", 1), ("R", -1)):
    b = rig.data.edit_bones.new(f"J_Sec_{e}_SkirtFront_01")
    b.head, b.tail, b.parent = (s * .07, -.07, hip), (s * .07, -.07, hip - .3), rig.data.edit_bones[f"J_Bip_{e}_UpperLeg"]
    points += [(s * .07, -.2, hip - .3), (s * .07, -.06, hip - .3)]; names += [b.name, f"J_Bip_{e}_UpperLeg"]
bpy.ops.object.mode_set(mode="OBJECT")
me = bpy.data.meshes.new("cloth"); me.from_pydata(points, [], [])
o = bpy.data.objects.new("Cloth", me); bpy.context.scene.collection.objects.link(o); o.parent = rig
for i, n in enumerate(names):
    (o.vertex_groups.get(n) or o.vertex_groups.new(name=n)).add([i], 1, "REPLACE")
o.vertex_groups.new(name="J_Bip_L_LowerLeg").add([0], .5, "REPLACE")              # a long skirt: its hem goes with the shin too
bpy.ops.object.select_all(action="DESELECT")
bpy.context.view_layer.objects.active = body = bpy.data.objects["Body"]; body.select_set(True); o.select_set(True)
bpy.ops.object.join()
blend = WORK / "skirt.blend"
bpy.ops.wm.save_as_mainfile(filepath=str(blend), copy=True)
K.setup()
p = P.Person(blend)
def hem(p):                                                               # how far the hem is above the middle of her thigh
    bpy.context.view_layer.update()
    b = p.arm.pose.bones["J_Sec_L_SkirtFront_01"]
    at = p.arm.matrix_world @ b.matrix @ p.rest[b.name].inverted() @ V((.07, -.2, hip - .3))
    a, c = where(p, "J_Bip_L_UpperLeg"), where(p, "J_Bip_L_LowerLeg")
    way = (c - a).normalized()
    return ((at - a) - way * (at - a).dot(way)).length
p.stand(0, 0, 0); out["standing"] = hem(p)
p.sit(0, 0, 0); out["sitting"] = hem(p)
key = p.body_mesh.data.shape_keys.key_blocks["lap"]
out["drawn in"], out["moved"] = key.value, sum(1 for v, k in zip(p.body_mesh.data.vertices, key.data) if (v.co - k.co).length > .01)
p.stand(0, 0, 0); out["again"], out["let go"] = hem(p), key.value
p.pose((0, 0, 0), hip=.3, feet=((.07, -.45, .2), (-.07, -.45, .2))); out["kneeling"] = hem(p)
K.setup()
out["handmade"] = len(P.Person(blend, P.FIXED).skirt)
''',
    "glass": '''
person()
bpy.ops.wm.open_mainfile(filepath=str(next(WORK.glob("person*.blend"))))
bpy.data.materials["HAIR"].vrm_addon_extension.mtoon1.enabled = True
bpy.data.materials["HAIR"].vrm_addon_extension.mtoon1.alpha_mode = "BLEND"
blend = WORK / "glass.blend"
bpy.ops.wm.save_as_mainfile(filepath=str(blend), copy=True)
K.setup()
two = [P.Person(blend), P.Person(blend)]
hair = [next(o for o in p.objects if o.name.startswith("Hair")).data.materials[0] for p in two]
out = [m.surface_render_method for m in hair]
''',
    "gags": '''
from skit_gags import GAGS
out = list(GAGS)
''',
    "people": '''
person(1, 1); person()                                                    # person0.blend and person1.blend
out = True
''',
    # Every gag with short and long lines, every pose but no picture.
    "lengths": '''
import skit_beats as B
from skit_gags import GAGS
person(1, 1); person()
K.setup()
stage = K.stage
stage.a, stage.b = (P.Person(f) for f in sorted(WORK.glob("person*.blend")))
stage.place, stage.laser, stage.mood = bpy.data.collections.new("no kitchen: quicker"), K.mat("#ff0000"), lambda *light: None
shape = B.SHAPES["cake_heist"]
usual = {"a1": 2.569, "b1": 1.434, "a2": 1.686, "b2": 1.25, "a3": 1.01, "b3": 1.498, "a4": 2.361, "b4": 1.22, "a5": 2.129,
         "a6": 2.326, "b6": 1.881, "b7": 3.017, "a7": 1.514, "a8": 1.891, "b8": 1.397}
bones = "J_Bip_C_Head", "J_Bip_C_Hips", "J_Bip_L_Foot", "J_Bip_R_Foot", "J_Bip_L_Hand", "J_Bip_R_Hand"
out = {}
for times in TIMES,:
    seconds = {k: s * times for k, s in usual.items()}
    for shot in B.clock(shape, seconds):
        stage.at = [B.pieces_at(shape["lines"][k]["show"], None, seconds[k]) for k in shot["keys"]]
        things = bpy.data.collections.new("things")
        stage.scene.collection.children.link(things)
        K.into(things)
        step, last, jump, far = GAGS[shot["id"]](stage), None, 0, 0
        for f in range(round(shot["dur"] * 30)):
            step(f / 30, shot["dur"], shot["v"])
            now = [where(p, b) for p in (stage.a, stage.b) if not p.arm.hide_render for b in bones]
            jump = max([jump] + [(a - b).length for a, b in zip(now, last or now)])
            far = max([far] + [-p.y for p in now])
            last = now
        out[f"{shot['id']} {times}"] = [jump, far]
        for o in list(things.objects):
            bpy.data.objects.remove(o)
''',
}
CHECKS.update({f"lengths {t}": CHECKS["lengths"].replace("TIMES", str(t)) for t in (.6, 1, 1.6)})


def blender(what, work=None):
    """Runs one of CHECKS in Blender and returns its `out`. work: a folder that stays, else one that is thrown away."""
    with tempfile.TemporaryDirectory() as d:
        script = Path(d) / "check.py"
        script.write_text(START.format(pipeline=str(ROOT / "pipeline"), work=str(work or d)) + CHECKS[what] + '\nprint("OUT", json.dumps(out))\n',
                          encoding="utf-8")
        p = subprocess.run([str(BLENDER), "-b", "--factory-startup", "-P", str(script)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900)         # (several of us share the PC)
    for line in p.stdout.splitlines():
        if line.startswith("OUT "):
            return json.loads(line[4:])
    raise AssertionError((p.stdout + p.stderr)[-3000:])


@unittest.skipUnless(BLENDER.exists(), "needs Blender")
class People(unittest.TestCase):
    def test_other_proportions_still_reach(self):
        r = blender("reach")
        self.assertLess(r["ankle"], .01)
        self.assertLess(r["hand"], .02)
        self.assertLess(r["walk"], .01)
        self.assertLess(r["rise"], .02)
        left, right = r["hanging"]                                        # arms hang down beside her, the same on both sides
        self.assertAlmostEqual(left[0], -right[0], places=4)
        self.assertTrue(.15 < left[0] < .3 and 1.07 < left[2] < 1.15, left)       # (as low as these short arms are long)
        self.assertAlmostEqual(min(r["lifted"]), 0, places=2)             # walking: one foot down, one in the air
        self.assertGreater(max(r["lifted"]), .05)
        self.assertGreater(r["risen"] - r["ducked"], .3)
        for z in r["knees"]:                                              # kneeling: knees on the floor, not in it
            self.assertTrue(.02 < z < .09, r["knees"])
        self.assertTrue(.2 < r["seat"] < .4, r["seat"])

    def test_the_body_is_measured(self):
        r = blender("body")
        m, f = r["measured"], r["fixed"]
        self.assertEqual(set(m), set(f))
        for part, length in (("thigh", .4047 * 1.2), ("shin", .4547 * 1.2), ("upper_arm", .2141 * .85), ("forearm", .1995 * .85),
                             ("hand", .11 * .85), ("ankle", .1048), ("shoe_cut", .145)):
            self.assertAlmostEqual(m[part], length, delta=.001, msg=part)
        self.assertTrue(all(y < -.08 for _, y, _ in m["frosting"]))       # on the cheek, not in it
        self.assertGreater(m["loaf"], f["loaf"])
        self.assertGreater(m["rise"], f["rise"])
        self.assertEqual(r["skin"], ["Body_00_SKIN leg", "Shoes_01"])     # the foot in the shoe is gone
        self.assertEqual(r["barefoot"], [None, 2])                        # without shoes she keeps her feet
        self.assertEqual(r["given"], .4)

    def test_a_skirt_lies_down_on_her_lap(self):
        r = blender("skirt")
        self.assertEqual((r["plain"], r["handmade"]), (0, 0))               # without skirt bones, and in the handmade video: as before
        self.assertGreater(r["standing"], .19)
        self.assertLess(r["sitting"], .06)                                # it stood up from her legs, through the blanket: there it shrinks
        self.assertEqual((r["drawn in"], r["moved"], r["let go"]), (1, 1, 0))           # and the hem of a long one goes to the legs, only then
        self.assertAlmostEqual(r["again"], r["standing"], places=4)
        self.assertGreater(r["kneeling"], .06)                            # without a blanket it lies on them, not in them
        self.assertLess(r["kneeling"], .11)

    def test_the_second_character_stays_see_through_too(self):
        self.assertEqual(blender("glass"), ["BLENDED", "BLENDED"])

    def test_thin_glasses_are_a_whole_line_at_every_distance(self):
        r = blender("wires")
        for gag in ("ask", "lights"):
            band, tube, apart, _ = r[gag]
            self.assertTrue(.95 < band < 1.8 and .95 < tube < 1.8, r)     # in pixels
            self.assertLess(apart, 1e-4)                                  # the seams of its picture stay closed
        self.assertAlmostEqual(r["close"][3], .0014, delta=.0001)         # wide enough there: as it was made
        self.assertEqual(r["others"], [None, False])

    def test_face_and_things_on_it(self):
        r = blender("face")
        self.assertLess(r["straight"], 1e-4)
        self.assertGreater(r["turned"], .05)                              # turned round: the thing is on the other side too
        self.assertAlmostEqual(r["mouth"], .75, places=4)
        self.assertAlmostEqual(r["eyes"], 1, places=4)
        self.assertAlmostEqual(r["smile"], .3, places=4)                  # an open mouth smiles less
        self.assertTrue(r["hidden"] and r["shown"])


@unittest.skipUnless(BLENDER.exists(), "needs Blender")
class Gags(unittest.TestCase):
    def test_every_gag_of_every_shape_exists(self):
        ids = blender("gags")
        for s in B.SHAPES.values():
            self.assertLessEqual({g["id"] for g in s["gags"]}, set(ids))

    def test_no_line_length_makes_anyone_jump_or_walk_away(self):
        with ThreadPoolExecutor() as pool:
            r = {k: v for out in pool.map(blender, ("lengths 0.6", "lengths 1", "lengths 1.6")) for k, v in out.items()}
        self.assertEqual(len(r), 3 * 13)
        for name, (jump, far) in r.items():
            gag, times = name.split()
            # 1/30 s: a hand or foot moves at most this far, with lines of any length no further than with the usual ones
            self.assertLess(jump, max(.10, r[f"{gag} 1"][0] * 1.05), name)
            self.assertLess(far, r[f"{gag} 1"][1] + .05, name)


@unittest.skipUnless(BLENDER.exists(), "needs Blender")
class Film(unittest.TestCase):
    """skit_film on a film of two short shots: 3 pictures of `ask`, 3 of `yes`."""

    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.people = Path(folder.name)
        blender("people", cls.people)

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.work = Path(folder.name)
        self.film = {"shots": [{"id": "ask", "start": 0, "dur": .1, "v": [[0, .1]], "keys": ["a2"]},
                               {"id": "yes", "start": .1, "dur": .1, "v": [[0, .1]], "keys": ["b3"]}],
                     "at": {"a2": [0], "b3": [0, .05]}, "loud": {"a2": [0, 1, 1], "b3": [1]}, "place": "kitchen",
                     "people": [str(self.people / f"person{i}.blend") for i in (0, 1)]}
        self.frames = self.work / "frames"
        self.frames.mkdir()

    def run_film(self, part=0, of=1, *more):
        (self.work / "film.json").write_text(json.dumps(self.film), encoding="utf-8")
        return subprocess.run([str(BLENDER), "-b", "--factory-startup", "--python-exit-code", "1", "-P", str(ROOT / "pipeline" / "skit_film.py"),
                               "--", str(self.work), str(part), str(of), *more],
                              capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)

    def made(self):
        return sorted(p.name for p in self.frames.iterdir())

    def test_a_half_written_picture_is_made_again(self):
        (self.frames / "0003.png.part").write_bytes(b"cut off")
        (self.frames / "0001.png").write_bytes(b"done before")
        p = self.run_film()
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(self.made(), [f"{i:04d}.png" for i in range(6)])
        self.assertTrue((self.frames / "0003.png").read_bytes().startswith(b"\x89PNG"))
        self.assertEqual((self.frames / "0001.png").read_bytes(), b"done before")      # finished ones stay
        self.assertEqual([line for line in p.stdout.splitlines() if line.startswith("FRAME")], [f"FRAME {i}" for i in (0, 2, 3, 4, 5)])

    def test_parts_and_stills(self):
        self.run_film(1, 3)
        self.assertEqual(self.made(), ["0001.png", "0004.png"])
        self.run_film(0, 1, "--stills", "0,1")
        self.assertEqual(self.made(), ["0000.png", "0001.png", "0002.png", "0003.png", "0004.png", "0005.png"])

    def test_a_story_of_one(self):
        import skit_things
        scene = {"place": "garden", "light": "night", "view": "one_a", "a": {"pose": "stand", "mood": "flat", "act": "talk"}, "b": None, "event": "none", "beyond": None,
                 "things": [{"name": "moon", "looks": "", "size": "big", "alive": True, "at": "behind", "text": ""}], "lines": [{"who": "a", "say": "Oh."}], "last": True}
        self.film.update(shots=[{"id": "s01", "start": 0, "dur": 2, "v": [[.5, 1]], "keys": ["a1"], "scene": scene}], at={"a1": [0]}, loud={"a1": [1] * 15},
                         people=self.film["people"][:1], things={"moon": skit_things.find("moon")}, seed=3, cover=0)
        p = self.run_film(0, 1, "--stills", "0,1")
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        self.assertEqual(self.made(), ["0000.png", "0059.png"])
        self.assertTrue(0 < json.loads((self.work / "cover.json").read_text(encoding="utf-8"))["head"] < 384)

    def test_a_broken_gag_stops_blender_and_is_named(self):
        self.film["shots"][1]["v"] = []
        p = self.run_film(0, 1, "--stills", "0")
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("the gag 'yes' failed", p.stdout + p.stderr)


if __name__ == "__main__":
    unittest.main()
