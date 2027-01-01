"""Skits: no camera ever looks up, so none looks under a skirt; and on the couch the blanket goes along with who sits under it. In Blender, no pictures."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "pipeline"), str(ROOT / "tests")]
import test_skit as K  # noqa: E402
import skit_story as T  # noqa: E402
import test_skit_scene  # noqa: E402, F401  (CHECKS["scenes"]: two made-up people, `one`, `part` and `thing`)

K.CHECKS["cameras"] = K.CHECKS["scenes"] + '''
import skit_gags, skit_places
ways, blankets, people = {}, {}, (stage.a, stage.b)                        # ways = where the lens looks (below 0 = up) and how high it is

def play(name, make, shot, many=3):
    """Its start, middle and end."""
    mine = bpy.data.collections.new("things"); stage.scene.collection.children.link(mine); K.into(mine)
    stage.a.loud = 0
    if stage.b: stage.b.loud = 0
    step = make()
    for k in range(many):
        step(k / (many - 1) * (shot["dur"] - .04), shot["dur"], shot["v"])
        bpy.context.view_layer.update()
        eye = stage.camera.matrix_world
        ways[name] = [min(x) for x in zip(ways.get(name, (1, 99)), (eye.to_3x3().col[2].z, eye.translation.z))]
        if name.endswith("touch sit"):
            lie = [o.parent for o in mine.objects if o.name.startswith("('blanket', 0")]
            for p in people:                                               # the nearest blanket: how far from her hips, how far turned from her
                far, turned = min((math.dist(e.location[:2], p.arm.location[:2]), abs(e.rotation_euler.z - p.arm.rotation_euler.z)) for e in lie)
                blankets[name] = [max(x) for x in zip(blankets.get(name, (0, 0)), (far, turned))]
    for o in list(mine.objects):
        bpy.data.objects.remove(o)

def filmed(name, scene, many=3):
    shot, = T._shots([scene])
    shot["id"] = f"s{len(ways) % 12 + 1:02d}"                              # each scene another angle
    skit_scene.doors([shot]); skit_scene.rests([shot], stage.seed)
    stage.at = [[0] for _ in shot["v"]]
    play(name, lambda: skit_scene.scene(stage, shot), shot, many)

for pose in T.CAN:
    place = "living_room" if pose == "sit" else "bedroom"
    stage.b = None
    for view in ("one_a", "close_a"):
        filmed(f"alone {view} {pose}", one(view, part(pose), place=place, things=[thing("behind", "big")]))
    stage.b = people[1]
    for view in T.CAN[pose]["views"]:
        if view != "thing":
            filmed(f"two {view} {pose}", one(view, part(pose), part(pose), place=place))
for at in T.SPOTS:
    if at not in ("hands", "in"):                                          # "in" needs a first thing: test_skit_scene films it
        filmed(f"thing {at}", one("thing", things=[thing(at)]))
for do in T.TOUCHES:
    for pose in ("stand", "sit"):
        filmed(f"{do} touch {pose}", {**one("both", part(pose), part(pose), place="living_room", silent=True), "touch": {"do": do, "by": "a"}}, 7)
for room in stage.rooms.values():
    room.show(False)
stage.mood = skit_places.PLACES["kitchen"](stage)
shape = B.SHAPES["cake_heist"]
for shot in B.clock(shape, {k: T.guess_seconds(x["say"]) for k, x in shape["lines"].items()}):
    stage.at = [[0, .5] for _ in shot["v"]]
    play("gag " + shot["id"], lambda: skit_gags.GAGS[shot["id"]](stage), shot, 9)
out = [ways, blankets]
'''


@unittest.skipUnless(K.BLENDER.exists(), "needs Blender")
class UnderSkirts(unittest.TestCase):
    def test_no_camera_looks_up_and_the_blanket_stays_on_the_lap(self):
        ways, blankets = K.blender("cameras")
        kinds = ["touch" if " touch " in name else name.split()[0] for name in ways]
        views = sum(len(set(can["views"]) - {"thing"}) for can in T.CAN.values())
        self.assertEqual({k: kinds.count(k) for k in set(kinds)},
                         {"alone": 2 * len(T.CAN), "two": views, "thing": len(T.SPOTS) - 2, "touch": 2 * len(T.TOUCHES), "gag": 13})
        self.assertEqual({name: way for name, (way, _) in ways.items() if way < -1e-6}, {})
        low = {name: high for name, (_, high) in ways.items()                  # level near the floor sees up too; a seated touch has the blanket over the lap
               if high < (.85 if name.endswith("touch sit") else 1) and not name.startswith("thing")}
        self.assertEqual(low, {})
        self.assertEqual(len(blankets), 8)
        for name, (far, turned) in blankets.items():
            with self.subTest(name):
                self.assertLess(far, .001)
                self.assertLess(turned, .001)


if __name__ == "__main__":
    unittest.main()
