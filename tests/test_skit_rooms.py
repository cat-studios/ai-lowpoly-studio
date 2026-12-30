"""The places of the skits: free where people stand, nothing that flickers, the same seed the same room, colours people stand out from."""
import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BLENDER = Path(r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe")

CHECK = '''
import bpy, json, sys
from itertools import combinations
sys.path.insert(0, {pipeline!r})
import skit_kit as K
import skit_rooms as R
from pathlib import Path

K.setup()
stage = K.stage
light = R.lights(stage)
out = {{"in the way": [], "flicker": []}}

def corners(o):
    points = [o.matrix_world @ K.V(c) for c in o.bound_box]
    return [min(p[i] for p in points) for i in range(3)], [max(p[i] for p in points) for i in range(3)]

def looks(room):
    bpy.context.view_layer.update()
    return [(tuple(round(x, 4) for row in o.matrix_world for x in row), o.material_slots[0].material.name.split(".")[0])
            for o in room.collection.all_objects if o.type == "MESH"]

def flicker(objects):
    """Front faces and tops of different colours that lie nearly on each other."""
    boxes = []
    for o in objects:
        if o.type == "MESH" and len(o.data.polygons) == 6 and all(abs(abs(o.matrix_world[i][i]) - 1) < 1e-4 for i in range(3)):
            boxes.append((o.material_slots[0].material, *corners(o)))
    for (m, a0, a1), (n, b0, b1) in combinations(boxes, 2):
        for axis, near in ((1, abs(a0[1] - b0[1])), (2, abs(a1[2] - b1[2]))):
            if m != n and near < .0119 and all(min(a1[i], b1[i]) - max(a0[i], b0[i]) > .015 for i in range(3) if i != axis):
                yield [m.name, n.name, [round(x, 2) for x in a0], [round(x, 2) for x in b0]]

rooms = {{name: [R.build(stage, name, seed) for seed in (0, 1, 2, 3)] for name in R.PLACES}}
hall = rooms["hallway"][0]
for name in R.PLACES:
    hall.beyond(name)
bpy.context.view_layer.update()
for name, some in rooms.items():
    for room in some:
        for c in [room.collection, *room.collection.children]:
            out["flicker"] += [[c.name, *f] for f in flicker(c.objects)]
            if c.hide_render and c is not room.collection:
                continue                                                  # the table and the bed in the middle: only when asked for
            for o in c.objects:
                if o.type == "MESH":
                    a, b = corners(o)
                    if min(b[0], 1) - max(a[0], -1) > 0 and min(b[1], .8) - max(a[1], -.4) > 0 and min(b[2], 2.2) - max(a[2], .1) > 0:
                        out["in the way"].append([c.name, o.name, a, b])
out["same"] = looks(R.build(stage, "living_room", 1)) == looks(rooms["living_room"][1])
out["other"] = looks(rooms["living_room"][0]) != looks(rooms["living_room"][1])
out["hidden"] = all(r.collection.hide_render for some in rooms.values() for r in some)
out["spots"] = sorted({{" ".join(sorted(r.spots)) for some in rooms.values() for r in some}})
out["windows"] = sorted(name for name, some in rooms.items() if some[0].window)

bed = rooms["bedroom"][0]
bed.show(True)
usual = dict(bed.spots)
bed.bed(-.3)
bpy.context.view_layer.update()
out["bed"] = [bed.middle_bed.hide_render, bed.wall_bed.hide_render, bed.spots["table"][2],
              max(corners(o)[1][2] for o in bed.middle_bed.objects if o.type == "MESH" and corners(o)[0][1] < -.8)]
bed.bed(None)
out["no bed"] = [bed.middle_bed.hide_render, bed.wall_bed.hide_render, bed.spots == usual, not bed.collection.hide_render]
bed.table(True)
out["table"] = [bed._table.hide_render, max(corners(o)[1][2] for o in bed._table.objects if o.type == "MESH")]
hall.door(1)
bpy.context.view_layer.update()
out["door"] = min(corners(o)[0][1] for o in hall.hinge.children)             # it opens away from the people
hall.beyond("space")
out["beyond"] = [name for name, c in hall.behind_door.items() if not c.hide_render]
hall.beyond(None)
out["beyond"] += [name for name, c in hall.behind_door.items() if not c.hide_render]
bed.door(1); bed.beyond("space"); hall.bed(0)                                # nothing there: nothing happens
lamps = len([o for o in bpy.data.objects if o.type == "LIGHT"])
skies = []
for name in R.LIGHTS:
    light(name)
    skies.append(tuple(K.node(stage.glows["sky"], "EMISSION").inputs[0].default_value))
out["lamps"] = [lamps, len([o for o in bpy.data.objects if o.type == "LIGHT"])]
out["skies"] = len(set(skies))
out["collection"] = stage.collection == stage.scene.collection
Path({out!r}).write_text(json.dumps(out), encoding="utf-8")
'''


def rgb(c):
    return [int(c[i:i + 2], 16) for i in (1, 3, 5)]


def apart(a, b):
    """How different two colours look (the "redmean" of two "#rrggbb"), 0 to about 760."""
    (r, g, b1), (s, h, c) = rgb(a), rgb(b)
    mean = (r + s) / 2
    return ((2 + mean / 256) * (r - s) ** 2 + 4 * (g - h) ** 2 + (2 + (255 - mean) / 256) * (b1 - c) ** 2) ** .5


@unittest.skipUnless(BLENDER.is_file(), "no Blender here")
class RoomsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as d:
            script, out = Path(d) / "check.py", Path(d) / "out.json"
            script.write_text(CHECK.format(pipeline=str(ROOT / "pipeline"), out=str(out)), encoding="utf-8")
            r = subprocess.run([str(BLENDER), "-b", "--factory-startup", "--python-exit-code", "1", "-P", str(script)],
                               stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
            if r.returncode:
                raise AssertionError(r.stdout[-1500:] + r.stderr[-2500:])
            cls.out = json.loads(out.read_text(encoding="utf-8"))

    maxDiff = 3000

    def test_people_have_room(self):
        self.assertEqual(self.out["in the way"], [])

    def test_nothing_flickers(self):
        self.assertEqual(self.out["flicker"], [])

    def test_the_seed_decides(self):
        self.assertTrue(self.out["same"])
        self.assertTrue(self.out["other"])

    def test_only_what_is_shown_is_drawn(self):
        self.assertTrue(self.out["hidden"])
        self.assertTrue(self.out["collection"], "new shapes would land in the last room")

    def test_the_measures(self):
        self.assertEqual(self.out["spots"], ["behind beside between floor table window"])
        self.assertEqual(self.out["windows"], ["bedroom", "kitchen", "living_room", "office"])
        hidden, height = self.out["table"]
        self.assertFalse(hidden)
        self.assertAlmostEqual(height, .78, 3)

    def test_the_bed(self):
        middle_hidden, wall_hidden, on_it, top = self.out["bed"]
        self.assertEqual((middle_hidden, wall_hidden), (False, True))
        self.assertAlmostEqual(on_it, top, 2)
        self.assertEqual(self.out["no bed"], [True, False, True, True])

    def test_the_door(self):
        self.assertGreater(self.out["door"], .8)
        self.assertEqual(self.out["beyond"], ["space", "street"])

    def test_the_light(self):
        self.assertEqual(self.out["lamps"], [3, 3])
        self.assertEqual(self.out["skies"], 5)


class ColoursTest(unittest.TestCase):
    """Read from the file's text: skit_rooms itself needs Blender."""

    def test_people_stand_out_from_the_walls(self):
        text = (ROOT / "pipeline" / "skit_rooms.py").read_text(encoding="utf-8")
        tables = text.split("PALETTES = {")[1].split("\nHOUSES")[0]
        people = {"purple hair": "#a78bb5", "brown hair": "#8f5a40", "black shirt": "#2b2b2b", "pink shirt": "#f7b3cf"}
        for name in ("living_room", "bedroom", "kitchen", "office", "hallway"):
            rows = re.findall(r'^        \(+"(#\w{6})"', tables.split(f'"{name}": (')[1].split('": (')[0], re.M)
            self.assertGreaterEqual(len(rows), 5, name)
            for wall in rows:
                for who, colour in people.items():
                    self.assertGreater(apart(wall, colour), 90, f"{name}: the wall {wall} is too near the {who}")


if __name__ == "__main__":
    unittest.main()
