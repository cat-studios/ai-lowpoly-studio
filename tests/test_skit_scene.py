"""Skits in Blender: every pose, act and picture a story may ask for can be filmed, decently and with the faces free. No pictures are made."""
import ast
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "pipeline"), str(ROOT / "tests")]
import skit_story as T  # noqa: E402
import test_skit as K  # noqa: E402

# Two people of different sizes; film(scenes, seed) builds each scene and gives back what was measured in it.
K.CHECKS["scenes"] = '''
import skit_beats as B, skit_rooms, skit_scene, skit_story as T, skit_things
person(1, 1); person(1.15, .9)
K.setup()
stage = K.stage
stage.a, stage.b = (P.Person(f) for f in sorted(WORK.glob("person*.blend")))
stage.light, stage.rooms, stage.seed = skit_rooms.lights(stage), {}, 3
stage.things = {n: skit_things.find(n, "") for n in ("umbrella", "teapot")}

def part(pose, mood="flat", act="talk"):
    return {"pose": pose, "mood": mood, "act": act}

def thing(at, size="normal"):
    return {"name": "umbrella", "looks": "", "size": size, "alive": True, "at": at, "text": ""}

def picture(p):                                                            # where a place is in the picture: the edges at -1 and 1
    q = stage.camera.matrix_world.inverted() @ p
    return q.x / (-q.z * .2025), q.y / (-q.z * .36)

def film(scenes):
    out = []
    shots = T._shots(scenes)
    skit_scene.doors(shots)
    skit_scene.rests(shots, stage.seed)
    bones = "J_Bip_C_Head", "J_Bip_C_Hips", "J_Bip_L_Foot", "J_Bip_R_Foot", "J_Bip_L_Hand", "J_Bip_R_Hand"
    for shot in shots:
        story, dur = shot["scene"], shot["dur"]
        stage.at = [B.pieces_at(T._show(line["say"]), None, b - a) for line, (a, b) in zip(story["lines"], shot["v"])]
        mine = bpy.data.collections.new("things")
        stage.scene.collection.children.link(mine)
        K.into(mine)
        step = skit_scene.scene(stage, shot)
        now = lambda: [where(p, b) for p in (stage.a, stage.b) if not p.arm.hide_render for b in bones]
        stage.a.loud = stage.b.loud = .4
        r = {"what": [story["view"], story["a"], story["b"], story["event"]], "rest": {p: [w, len(skit_scene.MOODS[story[p]["mood"]][1])] for p, w in shot["rest"].items()}, "eye": 9, "down": 1, "faces": [], "hips": [], "jump": 0}
        frames = round(dur * 30)
        for start in range(0, frames - 3, max(1, frames // 4)):
            last = None
            for f in range(start, start + 2):
                step(f / 30, dur, shot["v"])
                here = now()
                r["jump"] = max([r["jump"]] + [(a - b).length for a, b in zip(here, last or here)])
                last = here
            r["eye"] = min(r["eye"], stage.camera.matrix_world.translation.z)
            r["down"] = min(r["down"], stage.camera.matrix_world.to_3x3().col[2].z)       # its back looks up = it looks down
            for role in "ab":
                p, how = getattr(stage, role), story[role]
                if not p.arm.hide_render:
                    if how["act"] not in ("walk_in", "walk_off"):
                        head = where(p, "J_Bip_C_Head")
                        r["faces"] += [picture(head + V((0, -.08, -.03))), picture(head + V((0, 0, .18)))]
                    r["hips"].append([how["pose"], where(p, "J_Bip_L_UpperLeg").z])
        step(.3, dur, shot["v"]); one = now()
        step(dur - .1, dur, shot["v"]); step(.3, dur, shot["v"])
        r["again"] = max([0] + [(a - b).length for a, b in zip(one, now())])
        out.append(r)
        for o in list(mine.objects):
            bpy.data.objects.remove(o)
    return out

def one(view, a=None, b=None, things=(), event="none", place="bedroom", silent=False):
    who = [w for w, x in (("a", a), ("b", b)) if x and view in ("both", "close_" + w, "one_" + w)] or ["a"]
    return {"place": place, "light": "day", "view": view, "a": a, "b": b, "things": list(things), "event": event,
            "beyond": "space" if event in ("open", "close") else None,
            "lines": [] if silent else [{"who": w, "say": "This is what we say here."} for w in who]}
'''
K.CHECKS["all poses"] = K.CHECKS["scenes"] + '''
scenes = []
moods = list(skit_scene.MOODS)
for i, pose in enumerate(T.CAN):
    for j, act in enumerate(T.CAN[pose]["acts"]):
        held = [thing("hands", "small")] if act == "hold" else []
        other = part(list(T.CAN)[(i + j) % len(T.CAN)], moods[(i + 2 * j) % len(moods)])
        me = part(pose, moods[(3 * i + j) % len(moods)], act)
        a, b = (me, other) if j % 2 else (other, me)
        scenes.append(one("both", a, b, held))
        w = "ab"[(i + j) % 2]
        view = ("one_" if act in T.WIDE_ACTS else "close_") + w
        if view in T.CAN[pose]["views"]:
            scenes.append(one(view, **{w: me}, things=held))
out = film(scenes)
'''
K.CHECKS["all events"] = K.CHECKS["scenes"] + '''
two = {"a": part("stand", "shocked"), "b": part("stand", "happy")}
spots = [s for s in T.SPOTS if s != "hands"]
scenes = []
for i, event in enumerate(T.EVENTS):
    things = [thing(spots[i % len(spots)], ("small", "big")[i % 2])]
    if event == "swallow":
        things.append({**things[0], "name": "teapot", "at": "floor", "size": "small"})
    place = "hallway" if event in ("open", "close") else "bedroom"
    scenes.append(one("both", **two, things=things, event=event, place=place))
    scenes.append(one("thing", things=things, event=event, place=place, silent=bool(i % 2)))
out = film(scenes)
'''


class FromSceneToScene(unittest.TestCase):
    @staticmethod
    def alone(name, **space):
        """A function of skit_scene by itself: the module needs Blender."""
        source = (ROOT / "pipeline" / "skit_scene.py").read_text(encoding="utf-8")
        made = next(n for n in ast.parse(source).body if isinstance(n, ast.FunctionDef) and n.name == name)
        exec(compile(ast.Module([made], []), name, "exec"), space)
        return space[name]

    def test_weather_and_what_has_multiplied_stay(self):
        def shots(*scenes):
            made = [{"scene": {"place": p, "event": e, "things": [{"name": n}] if n else []}} for p, e, n in scenes]
            self.alone("stays", WEATHER=T.WEATHER)(made)
            return made
        made = shots(("garden", "rain", ""), ("garden", "none", ""), ("kitchen", "none", ""), ("garden", "none", ""), ("street", "snow", ""),
                     ("street", "shake", ""))
        self.assertEqual([s["wet"] for s in made], ["rain", "rain", None, None, "snow", None])
        made = shots(("street", "multiply", "egg"), ("street", "none", "egg"), ("street", "none", "cup"), ("street", "vanish", "egg"), ("street", "none", "egg"))
        self.assertEqual([s["many"] for s in made], [0, 8, 0, 8, 0])
        self.assertEqual([s["bare"] for s in shots(("garden", "none", ""), ("garden", "vanish", "house"))], [True, True])

    def test_the_front_door_stays_as_it_was_left(self):
        shots = [{"scene": {"place": place, "event": event, "beyond": beyond}} for place, event, beyond in (
            ("hallway", "none", None), ("hallway", "open", "space"), ("hallway", "none", None), ("hallway", "close", "space"),
            ("hallway", "open", "garden"), ("kitchen", "none", None), ("hallway", "none", None))]
        self.alone("doors", DOOR_EVENTS=T.DOOR_EVENTS)(shots)
        self.assertEqual([s["door"] for s in shots], [None, None, "space", "space", None, None, None])


@unittest.skipUnless(K.BLENDER.exists(), "needs Blender")
class Scenes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with ThreadPoolExecutor() as pool:
            cls.poses, cls.events = pool.map(K.blender, ("all poses", "all events"))

    def check(self, made):
        last = {}
        for r in made:
            with self.subTest(r["what"]):
                self.assertLess(r["again"], 1e-5)                         # a picture doesn't depend on the ones before it
                self.assertLess(r["jump"], .13)
                if r["hips"]:                                             # people in the picture: from above, never from near the floor
                    self.assertGreaterEqual(r["eye"], 1.0)
                    self.assertGreater(r["down"], 0)
                for x, y in r["faces"]:                                   # nobody's head is cut off, no caption on a mouth
                    self.assertTrue(-1 < x < 1 and -.57 < y < 1, (x, y))
                for p, (way, ways) in r["rest"].items():                  # the hands rest in another way than in the scene before
                    self.assertTrue(ways < 3 or way != last.get(p), way)
                    last[p] = way
                for pose, z in r["hips"]:                                 # legs are in the blanket, the bed, the box
                    if pose in ("sit", "in_box", "bed"):
                        self.assertLess(z, .5)

    def test_every_pose_with_every_act(self):
        self.assertEqual({(x["pose"], x["act"]) for r in self.poses for x in r["what"][1:3] if x},
                         {(pose, act) for pose, can in T.CAN.items() for act in can["acts"]})
        self.check(self.poses)

    def test_every_event(self):
        self.assertEqual(len(self.events), 2 * len(T.EVENTS))
        self.check(self.events)


if __name__ == "__main__":
    unittest.main()
