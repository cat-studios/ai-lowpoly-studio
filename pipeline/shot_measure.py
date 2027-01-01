"""
Does the 3D view agree with Blender? Every kind of shot is built, read out and opened in a real browser (test_browser.mjs, never Edge), and
points of everything in it are compared at ten moments, in pixels of a 1080 x 1920 picture. At most 2 may be off.

    python pipeline/shot_measure.py [case ...] [--by-hand | --camera]      (no renders, no AI; about half a minute a case)

--by-hand: the same with people and things moved by hand (HAND): Blender builds the changed shot (byhand.build) and is asked where
everything is, the browser opens the unchanged one and puts the changes on top itself (web/js/byhand.js).
--camera: the same with a camera by hand (CAMERA), and Blender is asked at every frame whether its limits hold.
Run it after changing byhand.py / byhand.js, shot_read.py, the first half of web/js/shot3d.js, or how blender_build moves things. The cases are episodes made
up here (CASES), the characters are the studio's own; a skeleton person and a game map are made on the spot.
"""
import argparse
import http.server
import json
import math
import os
import shutil
import struct
import subprocess
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import byhand  # noqa: E402
import run_episode as R  # noqa: E402
import shot_export as X  # noqa: E402

ROOT, MOST = R.ROOT, 2.0
WORK = ROOT / "build" / "shot3d_measure"
STILL = {"camera": "waist", "move": "static", "expression": "happy", "line": "I stand here and say something."}


def one(shots, **more):
    return {"title": "3D check", "set": "r_living_room", "start": "center", "music": "", "ambience": "", "simple": True,
            "shots": shots, **more}


def map_set():
    """The made-up game map of tests/test_bsp_convert.py, as a set of this case only."""
    sys.path.insert(0, str(ROOT / "tests"))
    import bsp_set
    from test_bsp_convert import make_bsp
    f = WORK / "yard.bsp"
    f.write_bytes(make_bsp())
    sid = "zz_3d_check_map"
    rec = bsp_set.recipe_for(f, "3D check map", sid=sid)
    rec = rec[1] if isinstance(rec, tuple) else rec
    (ROOT / "sets" / f"{sid}.json").write_text(json.dumps(rec), encoding="utf-8")
    return sid


def skeleton_person():
    """A box person with the bones and fingers of the packs (blender_people.NAMES), as a .glb."""
    out = WORK / "person.glb"
    code = WORK / "person.py"
    code.write_text(PERSON, encoding="utf-8")
    subprocess.run([R.tool("blender", "BLENDER", R.BLENDER_DEFAULT), "-b", "--factory-startup", "--python-exit-code", "1", "--python", str(code),
                    "--", str(out)], check=True, capture_output=True)
    return {"kind": "bob", "person": True, "height": 1.75, "width": 0.6, "depth": 0.4, "source": "imported", "by": "imported", "parts": [],
            "model": {"id": "zz_3d_person", "file": str(out), "format": "glb"}}      # (an absolute path wins over the studio's folder)


PERSON = '''
import bpy, sys
from mathutils import Vector
for o in list(bpy.data.objects): bpy.data.objects.remove(o)
B = {"Body": ((0, 0, .95), (0, 0, 1.05), None), "Abdomen": ((0, 0, 1.05), (0, 0, 1.2), "Body"), "Torso": ((0, 0, 1.2), (0, 0, 1.42), "Abdomen"),
     "Neck": ((0, 0, 1.42), (0, 0, 1.5), "Torso"), "Head": ((0, 0, 1.5), (0, 0, 1.75), "Neck")}
for s, x in (("L", 1), ("R", -1)):
    B[f"UpperArm.{s}"] = ((.18 * x, 0, 1.4), (.44 * x, 0, 1.4), "Torso"); B[f"LowerArm.{s}"] = ((.44 * x, 0, 1.4), (.7 * x, 0, 1.4), f"UpperArm.{s}")
    B[f"Wrist.{s}"] = ((.7 * x, 0, 1.4), (.78 * x, 0, 1.4), f"LowerArm.{s}")
    for i, f in enumerate(("Index", "Middle", "Ring", "Pinky")):
        B[f"{f}1.{s}"] = ((.78 * x, .03 - .02 * i, 1.4), (.85 * x, .03 - .02 * i, 1.4), f"Wrist.{s}")
    B[f"UpperLeg.{s}"] = ((.1 * x, 0, .95), (.1 * x, 0, .5), "Body"); B[f"LowerLeg.{s}"] = ((.1 * x, 0, .5), (.1 * x, 0, .08), f"UpperLeg.{s}")
    B[f"Foot.{s}"] = ((.1 * x, 0, .08), (.1 * x, -.15, .02), None)
arm = bpy.data.objects.new("Rig", bpy.data.armatures.new("Rig")); bpy.context.collection.objects.link(arm)
bpy.context.view_layer.objects.active = arm; bpy.ops.object.mode_set(mode="EDIT")
for n, (a, b, p) in B.items():
    e = arm.data.edit_bones.new(n); e.head, e.tail = a, b
    if p: e.parent = arm.data.edit_bones[p]
bpy.ops.object.mode_set(mode="OBJECT")
v, f, w = [], [], []
for n, (a, b, p) in B.items():
    a, b = Vector(a), Vector(b); d = b - a; r = .012 if n[:-3] in ("Index", "Middle", "Ring", "Pinky") else .11 if n in ("Torso", "Abdomen", "Head", "Body") else .045
    u = d.orthogonal().normalized() * r; t = d.normalized().cross(u)
    i = len(v); v += [q + c * u + e * t for q in (a, b) for c, e in ((1, 1), (-1, 1), (-1, -1), (1, -1))]; w += [n] * 8
    f += [(i, i + 1, i + 2, i + 3), (i + 7, i + 6, i + 5, i + 4)] + [(i + k, i + 4 + k, i + 4 + (k + 1) % 4, i + (k + 1) % 4) for k in range(4)]
me = bpy.data.meshes.new("Man"); me.from_pydata([tuple(x) for x in v], [], f); o = bpy.data.objects.new("Man", me); bpy.context.collection.objects.link(o)
m = bpy.data.materials.new("Shirt"); m.diffuse_color = (.2, .4, .7, 1); me.materials.append(m)
for i, n in enumerate(w): (o.vertex_groups.get(n) or o.vertex_groups.new(name=n)).add([i], 1, "REPLACE")
o.parent = arm; o.modifiers.new("Rig", "ARMATURE").object = arm
bpy.ops.export_scene.gltf(filepath=sys.argv[-1], export_format="GLB")
'''

# case -> (the episode, which shot)
CASES = {
    "standing": lambda: (one([{**STILL, "action": "wave", "move": "push_in"}]), 0),
    "walking": lambda: (one([{"camera": "wide", "move": "follow", "action": "walk_to", "to": "left", "duration": 3, "line": ""}]), 0),
    "holding": lambda: (one([{**STILL, "camera": "medium", "action": "idle", "events": [{"who": "mug", "do": "hold"}]}], cast={"mug": {"type": "thing"}}), 0),
    "two people": lambda: (one([{**STILL, "camera": "medium", "move": "orbit", "action": "idle", "both": True, "events": [{"who": "Tom", "do": "enter", "from": "right"}]}],
                               cast={"Tom": {"type": "person"}}), 0),
    "sitting": lambda: (one([{**STILL, "camera": "medium", "action": "sit", "on": "sofa", "to": "sofa"}]), 0),
    "jumping": lambda: (one([{**STILL, "camera": "wide", "action": "jump"}, {**STILL, "camera": "medium", "action": "trip", "move": "shake"}], set="park"), 0),
    "falling": lambda: (one([{**STILL, "camera": "wide", "action": "jump"}, {**STILL, "camera": "medium", "action": "trip", "move": "shake"}], set="park"), 1),
    "game map": lambda: (one([{**STILL, "camera": "wide", "action": "idle", "move": "static"}], set=map_set()), 0),
    "second place": lambda: (one([{**STILL, "action": "idle"}, {**STILL, "camera": "medium", "action": "think", "set": "park", "light": "night"}]), 1),
    "skeleton person": lambda: (one([{**STILL, "camera": "medium", "both": True, "events": [{"who": "Bob", "do": "wave"}]}], cast={"Bob": {"type": "person"}}), 0),
    "fingers": lambda: (one([{**STILL, "camera": "closeup", "action": "finger_poke"}]), 0),
    "words": lambda: (one([{**STILL, "camera": "medium", "action": "idle", "visual": {"kind": "words", "text": "MOON", "word": "stand", "where": "float"}}]), 0),
}


def mv(by, turn=0.0, at=0.0, how="on", who="main", **more):
    return {"who": who, "part": "all", "by": list(by), "turn": turn, "at": at, "how": how, **more}


CASES |= {
    "name tag": lambda: (one([{**STILL, "camera": "medium", "action": "idle", "events": [{"who": "toaster", "do": "appear"}]}], rings=True, cast={"toaster": {"type": "thing", "demo": True}}), 0),
    "low camera": lambda: (one([{**STILL, "camera": "low", "action": "idle"}]), 0),
    "low camera, far nearer": lambda: (one([{**STILL, "camera": "low", "action": "idle"}]), 0),
    "your eyes, lifted": lambda: (one([{**STILL, "camera": "pov", "action": "idle"}]), 0),
    "lamp at night": lambda: (one([{**STILL, "camera": "wide", "action": "idle", "light": "night"}, {**STILL, "camera": "wide", "action": "idle"}]), 0),
    "hopping": lambda: (one([{**STILL, "camera": "wide", "action": "celebrate", "move": "static"}], set="park"), 0),
    "rays lift it": lambda: (one([{**STILL, "camera": "waist", "action": "spin"}], set="park"), 0),
    "rays lift the studio one": lambda: (one([{**STILL, "camera": "low", "action": "duck_down"}], set="park"), 0),
    "lamps from far": lambda: (one([{**STILL, "camera": "waist", "action": "idle"}], set="cafe"), 0),
    "lamps from near": lambda: (one([{**STILL, "camera": "wide", "action": "idle"}]), 0),
}
# case -> (this shot's moves, furniture moved in the whole video)
HAND = {
    "standing": ([mv((0.5, 0.2, 0), 0.6), mv((0.1, 0, 0.05), -0.3, 0.5, "soft", s=0.6), mv((0, 0.15, 0), 0, 0.9, "now")], [{"who": "set:st_pouf:16", "by": [-0.5, 0.2, 0], "turn": 0.7}]),
    "walking": ([mv((0.3, -0.4, 0), 0.2, 0.5)], []),
    "holding": ([mv((-0.9, 0.3, 0), 0.8, 0.7)], [{"who": "set:st_coffee_table:4", "by": [0.3, 0, 0], "turn": 0.4}]),
    "two people": ([mv((-0.3, 0, 0), 0.4), mv((0.6, 0.4, 0), -0.7, 0.9, who="Tom")], []),
    "sitting": ([mv((0.2, -0.2, 0), 0.2), mv((0.2, -0.2, 0), 0.2, who="set:st_couch:3"), mv((0, 0, 0.2), 0.3, 0.6, who="set:st_armchair:8")], []),
    "jumping": ([mv((0.4, 0.3, 0.1), 1.0)], []),
    "falling": ([mv((-0.5, 0, 0), 0.5)], []),
    "game map": ([mv((0.4, -0.3, 0), 0.5)], []),
    "second place": ([mv((0.7, 0.3, 0), 0, 0.6, "soft")], []),
    "skeleton person": ([mv((0.8, 0.3, 0), 0.5, 0.9, who="Bob"), mv((-0.4, -0.5, 0), 0, 0.9)], []),
    "fingers": ([mv((0, 0.1, 0), 0.3)], []),
    "name tag": ([mv((0.3, 0.5, 0), 0.9, who="toaster")], []),
    "low camera": ([mv((0, -1.1, 0), 0.3)], []),          # (so near that the camera has to go up)
    "low camera, far nearer": ([mv((0, -1.6, 0), 0, 0.7)], []),
    "your eyes, lifted": ([mv((0, -0.5, 1.2))], []),
    "hopping": ([mv((0, -0.9, 0))], []),
    "rays lift the studio one": ([mv((0, -1.0, 0), 0.9)], []),
    "lamp at night": ([mv((0.6, -0.5, 0), 0.5, who="set:st_floor_lamp_tall:10")], [{"who": "set:st_monstera:13", "by": [0.9, -0.3, 0], "turn": 1}]),
}


def eye(*pos, look=(0, 0, 0.8)):
    return {"pos": list(pos), "look": list(look)}


# case -> (this shot's moves, furniture moved in the whole video, its camera)
CAMERA = {
    "standing": ([], [], {"from": eye(0.3, -2.2, 1.2), "to": eye(-1.9, -0.6, 1.5)}),
    "walking": ([], [], {"from": eye(0.6, -2.6, 1.1), "follow": "main"}),
    "holding": ([mv((0, -1.3, 0), 0.3)], [], {"from": eye(0, -2.4, 0.3), "to": eye(0.4, -2, 0.25)}),             # (towards a low lens)
    "two people": ([mv((0.6, 0.4, 0), -0.7, 0.9, who="Tom")], [], {"from": eye(2.5, -2.5, 1.3), "to": eye(1.2, -1.2, 0.3, look=(0.8, 0, 0.9)), "follow": "Tom"}),
    "sitting": ([], [], {"from": eye(0.2, -0.6, 0.3, look=(0, 2, 0.7)), "to": eye(1.5, 0.4, 0.2, look=(0, 2, 0.7))}),
    "jumping": ([], [], {"from": eye(0, -2.2, 0.5), "to": eye(1.2, -1.8, 0.5)}),
    "falling": ([], [], {"from": eye(-1.5, -1.6, 0.4)}),
    "game map": ([], [], {"from": eye(0.5, -1.5, 1.2), "to": eye(9, -2, 1.0, look=(0, 0, 1))}),                   # (into its walls)
    "second place": ([], [], {"from": eye(-1, -3, 1.5), "to": eye(1, -2, 1.2)}),
    "skeleton person": ([mv((-0.4, -0.5, 0), 0, 0.9)], [], {"from": eye(1.5, -2.5, 0.2, look=(0.5, 0, 0.9)), "to": eye(0.9, -1.4, 0.2, look=(0.5, 0, 0.9))}),
    "name tag": ([mv((0.3, 0.5, 0), 0.9, who="toaster")], [], {"from": eye(2.2, -1.5, 1.2), "to": eye(-1.5, -2, 1.4)}),
    "low camera": ([], [], {"from": eye(0.4, -3, 0.15), "to": eye(0.2, -0.5, 0.15)}),                             # (to right under her)
    "your eyes, lifted": ([mv((0, 0, 1.2))], [], {"from": eye(0, -2, 1), "to": eye(0.5, -1.5, 1)}),
    "lamp at night": ([], [], {"from": eye(2.9, 0.5, 1.6, look=(-1, 1, 1)), "to": eye(-9, 9, 7, look=(1, 0, 1))}),      # (out of the room, over its corner)
    "hopping": ([], [], {"from": eye(0.3, -1.7, 0.5)}),
    "rays lift it": ([], [], {"from": eye(0.5, -0.9, 0.62, look=(0, 0, 0.9))}),                                      # (so near and low that only Blender's rays see what the angle misses)
    "lamps from far": ([], [], {"from": eye(0, -4.5, 1.8), "to": eye(0.5, -4.4, 2.2)}),
    "lamps from near": ([], [], {"from": eye(0, 2.2, 1.6), "to": eye(0.9, 1.9, 1.5)}),                                # (looking back at the front wall)
}


def limits(before, now):
    """In Blender itself, at every frame of a shot with a camera by hand: how far (m) it's over the worst of the other limits - off the walls, off
    the floor, no lower than somebody seated or off the ground allows. looks_up() is the hem."""
    (m0, _, rows0), (m, raw, rows) = (_rows(d) for d in (before, now))
    tris = struct.unpack_from(f"<{math.prod(m['parts']['walls'][1])}f", raw, m["parts"]["walls"][0])
    near, over = [tris[i:i + 9] for i in range(0, len(tris), 9)], -9.0
    for (own, people0), (at, people) in zip(rows0, rows, strict=True):
        over = max(over, byhand.FLOOR_OFF - at[2])
        if m["room"]:
            over = max(over, *(byhand.WALL_OFF - min(at[i] - m["room"][0][i], m["room"][1][i] - at[i]) for i in (0, 1)))
        if near:
            over = max(over, byhand.WALL_OFF - min(math.dist(at, byhand.on_triangle(list(at), list(t))) for t in near))
        for was, p in zip(people0, people, strict=True):
            if math.dist(at[:2], p[:2]) < byhand.LOW_NEAR:
                over = max(over, (-p[3] if p[3] < 0 else min(p[3], own[2]) if math.dist(own[:2], was[:2]) < byhand.LOW_NEAR else p[3]) - at[2])
    return over


def _rows(d):
    """A read-out: (its shot.json, shot.bin, [(where the camera is, everybody as byhand.rim_of has them)] a frame)."""
    m, raw = json.loads((d / "shot.json").read_text(encoding="utf-8")), (d / "shot.bin").read_bytes()
    get = lambda name, at, n: struct.unpack_from(f"<{n}f", raw, m["parts"][name][0] + at * 4)        # noqa: E731
    many = m["parts"]["people"][1][1]
    most = m["parts"]["hems"][1][2]

    def rim(k, j):
        points = [get("hems", ((k * many + j) * most + h) * 6, 6) for h in range(len(m["hem_hang"][j]))]
        return [] if m["stands_out"][j] is None else [byhand.rim_now(byhand.STILL, points, m["hem_hang"][j]), m["stands_out"][j]]
    return m, raw, [(get("cam", k * 32, 16)[3::4][:3], [[*get("people", (k * many + j) * 6, 4), *rim(k, j)] for j in range(many)]) for k in range(m["frames"])]


def bumps(before, now):
    """How much (m) the height of the camera changes between two frames by more than the studio's own did, at the most."""
    up = [b[0][2] - a[0][2] for a, b in zip(_rows(before)[2], _rows(now)[2], strict=True)]
    return max((abs(a - b) for a, b in zip(up, up[1:])), default=0.0)


def looks_up(before, now):
    """In Blender itself, at every frame: the steepest (degrees) a camera looks up at a hem in the shot without and with the changes."""
    return [max((math.degrees(math.atan(byhand.steep(at, p))) for at, people in _rows(d)[2] for p in people), default=-90.0) for d in (before, now)]


def changed(name, out, cases):
    """The same shot with what HAND or CAMERA changes, built by Blender -> truth_hand.json and hand.json beside the unchanged read-out."""
    ep, shot = CASES[name]()
    moves, whole, camera = (*cases[name], None)[:3]
    ep["shots"][shot]["hand"] = {"v": 1, "moves": moves, **({"camera": camera} if camera else {})}
    if whole:
        ep["hand"] = {"v": 1, "places": {ep["shots"][shot].get("set") or ep["set"]: whole}}
    f = WORK / f"zz_3d_{R.slug(name)}.json"
    f.write_text(json.dumps(ep, indent=1), encoding="utf-8")
    at, blender = ROOT / "build" / f"{R.slug(f.stem)}__3d", R.tool("blender", "BLENDER", R.BLENDER_DEFAULT)
    if name == "skeleton person":
        told = json.loads((at / "resolved.json").read_text(encoding="utf-8"))
        told["shots"][shot]["hand"] = ep["shots"][shot]["hand"]
        (at / "resolved.json").write_text(json.dumps(told), encoding="utf-8")
        code, said = R.run_blender(blender, at / "resolved.json", at / "frames", at / "blender.log", at / "scene.blend")
        if code or "Traceback" in said:
            raise X.Sorry(said[-1500:])
    elif X.run([sys.executable, str(ROOT / "pipeline" / "run_episode.py"), str(f), "--preview", "3d", "--by-hand", "--shot", str(shot)], said := []):
        raise X.Sorry("\n".join(said[-30:]))
    (at / "made.json").unlink(missing_ok=True)        # (this scene has the changes in it: never taken for the unchanged one)
    blend, f0, n, number, _ = X._where(at, shot)
    there = WORK / f"{R.slug(name)}_hand"
    shutil.rmtree(there, ignore_errors=True)
    there.mkdir(parents=True)
    if X.run([blender, "-b", "--factory-startup", str(blend), "--python-exit-code", "1", "--python", str(ROOT / "pipeline" / "shot_read.py"), "--",
              str(f0), str(n), str(number), str(there), "--truth"]):
        raise X.Sorry("the changed shot couldn't be read")
    own, most = looks_up(out, there)
    print(f"[hem] {name}: the camera looks up at a hem by {most:.2f} degrees at the most, the studio's own by {own:.2f}", flush=True)
    found = (X._read(at / "timing.json")["shots"][shot] or {}).get("hand_up")
    print(f"[rays] {name}: {found and (found['up'], found['aside'])}", flush=True)
    if most > 8.05:
        raise X.Sorry(f"the camera looks up at a hem by {most:.1f} degrees")
    if not camera and bumps(out, there) > 0.001:
        raise X.Sorry("the studio's camera goes up and down in the changed shot")
    if camera and "to" not in camera and "follow" not in camera and max(abs(a[0][2] - b[0][2]) for a, b in zip(_rows(there)[2], _rows(there)[2][1:])) > 0.001:
        raise X.Sorry("a camera that stands still goes up and down")
    if camera and (off := limits(out, there)) > 0.0005:
        raise X.Sorry(f"the camera by hand is {off * 100:.1f} cm over a limit")
    meta, raw, _ = _rows(there)
    names, shown = meta["objs"], {s["o"] for s in meta["shapes"]}
    vis = raw[meta["parts"]["vis"][0]:][:meta["frames"] * len(names)]
    seen = {k: [n for j, n in enumerate(names) if j in shown and vis[k * len(names) + j]] for k in sorted({round(x * (n - 1) / 9) for x in range(10)})}
    (out / "truth_hand.json").write_text(json.dumps([{**p, "name": names[p["o"]]} for p in json.loads((there / "truth.json").read_text())]), encoding="utf-8")
    (out / "hand.json").write_text(json.dumps({"moves": moves, "whole": whole, "camera": camera, "seen": seen, "found": found,
                                                  **({"cam_cm": 100 * max(math.dist(a[0], b[0]) for a, b in zip(_rows(out)[2], _rows(there)[2]))} if camera else {})}), encoding="utf-8")


OTHERS = {1: [mv((-0.8, 0.5, 0), 0.6), mv((0.4, 0.2, 0), 0.3, who="Tom"), mv((0.6, -0.5, 0), 0.5, who="set:st_floor_lamp_tall:10"), mv((0.3, 0, 0.2), who="mug")],
          3: [mv((0, -1.4, 0), 0, 0.7), mv((0.4, 0.3, 0), 1, who="set:st_pouf:16")]}
FILMED = {1: {"from": eye(0.8, -1.6, 0.4), "to": eye(0, -4.5, 2.2)}, 3: {"from": eye(2, 2, 1.4)}}        # (shots with only a camera by hand)


def untouched(changes):
    """A video of five shots with only some changed by hand: all the others must be what they are in the same video without, every thing, bone,
    camera, light and hem at every frame -> how far the furthest is off (m)."""
    shot = {"camera": "low", "move": "static", "action": "idle", "expression": "happy", "line": "I stand here.", "light": "night"}
    ep = one([{**shot, "events": [{"who": "Tom", "do": "enter", "from": "right"}]}, {**shot, "camera": "medium", "events": [{"who": "mug", "do": "appear"}]}, shot, {**shot, "move": "push_in"}, shot],
             cast={"Tom": {"type": "person"}, "mug": {"type": "thing", "demo": True}})
    got = {}
    for how in ("without", "with"):
        for i, moves in changes.items() if how == "with" else ():
            ep["shots"][i]["hand"] = {"v": 1, **({"moves": moves} if isinstance(moves, list) else {"camera": moves})}
        f = WORK / f"zz_3d_others_{how}.json"
        f.write_text(json.dumps(ep), encoding="utf-8")
        if X.run([sys.executable, str(ROOT / "pipeline" / "run_episode.py"), str(f), "--preview", "3d", "--by-hand"], said := []):
            raise X.Sorry("\n".join(said[-30:]))
        at = ROOT / "build" / f"{R.slug(f.stem)}__3d"
        for i in [i for i in range(len(ep["shots"])) if i not in changes] + [min(changes)]:
            blend, f0, n, number, _ = X._where(at, i)
            there = WORK / f"others_{how}_{i}"
            shutil.rmtree(there, ignore_errors=True)
            there.mkdir(parents=True)
            if X.run([R.tool("blender", "BLENDER", R.BLENDER_DEFAULT), "-b", "--factory-startup", str(blend), "--python-exit-code", "1", "--python", str(ROOT / "pipeline" / "shot_read.py"),
                      "--", str(f0), str(n), str(number), str(there)]):
                raise X.Sorry("a shot couldn't be read")
            got[how, i] = there
    far = {i: apart(got["without", i], got["with", i]) for i in range(len(ep["shots"])) if ("with", i) in got}
    for i, (d, what) in far.items():
        print(f"[others] shot {i + 1}{' (changed)' if i in changes else ''}: {d * 100:.3f} cm off at the most{f' ({what})' if d > 1e-5 else ''}", flush=True)
    if far[min(changes)][0] < 0.05:
        raise X.Sorry("the changed shot isn't changed: nothing was measured")
    return max(d for i, (d, _) in far.items() if i not in changes)


def apart(a, b):
    """Two read-outs of one shot: (the largest difference between any two numbers in them, in what)."""
    def all_of(d):
        m, raw = json.loads((d / "shot.json").read_text(encoding="utf-8")), (d / "shot.bin").read_bytes()
        get = lambda name: struct.unpack_from(f"<{math.prod(m['parts'][name][1])}f", raw, m["parts"][name][0])        # noqa: E731
        out = {name: get(name) for name in m["parts"] if name in ("cam", "people", "lamps", "sky") or name.startswith("bones")}
        still, move, n = get("still"), get("move"), len(m["moving"])
        vis = raw[m["parts"]["vis"][0]:][:m["frames"] * len(m["objs"])]
        for j, name in enumerate(m["objs"]):
            seen = vis[j::len(m["objs"])]
            way = [move[(k * n + m["moving"].index(j)) * 12:][:12] if j in m["moving"] else still[j * 12:j * 12 + 12] for k in range(0, m["frames"], 7)] if any(seen) else []
            out["vis " + name], out[name] = list(seen), [x for w in way for x in w]
        return out
    A, B = all_of(a), all_of(b)
    if A.keys() != B.keys() or any(len(A[n]) != len(B[n]) for n in A):
        return 9.0, "not the same things"
    return max((max((abs(x - y) for x, y in zip(A[n], B[n])), default=0.0), n) for n in A)


def build(name, cases=None):
    """A case's episode, its shot read out with Blender's own points -> the folder."""
    ep, shot = CASES[name]()
    f = WORK / f"zz_3d_{R.slug(name)}.json"
    f.write_text(json.dumps(ep, indent=1), encoding="utf-8")
    if name == "skeleton person":                 # the studio casts a drawn guest: the box person takes the part, and it's built again
        X.built(f, ep, shot, X.video_key(ep))
        at = ROOT / "build" / f"{R.slug(f.stem)}__3d"
        told = json.loads((at / "resolved.json").read_text(encoding="utf-8"))
        told["cast"]["Bob"] = {"type": "thing", "def": skeleton_person()}      # (as run_episode writes imported people)
        (at / "resolved.json").write_text(json.dumps(told), encoding="utf-8")
        code, said = R.run_blender(R.tool("blender", "BLENDER", R.BLENDER_DEFAULT), at / "resolved.json", at / "frames", at / "blender.log", at / "scene.blend")
        if code or "Traceback" in said:
            raise X.Sorry(said[-1500:])
    out = X.export(f, shot, truth=True)
    if name == "skeleton person" and "Man" not in json.loads((out / "shot.json").read_text(encoding="utf-8"))["objs"]:
        raise X.Sorry("the box person isn't in it: nothing was measured")
    if name == "words":
        told = json.loads((out / "shot.json").read_text(encoding="utf-8"))
        if not any(told["objs"][s["o"]].startswith("visual_text") for s in told["shapes"]):
            raise X.Sorry("no words are seen in it: nothing was measured")
    for old in ("truth_hand.json", "hand.json"):
        (out / old).unlink(missing_ok=True)
    if cases:
        changed(name, out, cases)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("case", nargs="*", help=", ".join(CASES))
    ap.add_argument("--read", help="a file with the folders of an earlier run: only the browser's half again")
    ap.add_argument("--by-hand", action="store_true", help="with people and things moved by hand")
    ap.add_argument("--camera", action="store_true", help="with a camera by hand")
    ap.add_argument("--others", action="store_true", help="some shots of a video changed by hand: are all the others untouched?")
    args = ap.parse_args()
    WORK.mkdir(parents=True, exist_ok=True)
    if args.others:
        try:
            off = [untouched(some) for some in (OTHERS, {3: OTHERS[3]}, FILMED)]
        except X.Sorry as exc:
            sys.exit(f"FAILED {exc}")
        sys.exit(f"FAILED {max(off) * 100:.2f} cm off in a shot nobody changed" if max(off) > 1e-4 else 0)
    known = WORK / "folders.json"
    done = json.loads(known.read_text()) if known.exists() else {}
    cases = CAMERA if args.camera else HAND if args.by_hand else None
    names = args.case or list(cases or CASES)
    for name in names if not args.read else ():
        print(f"--- {name}", flush=True)
        try:
            done[name] = str(build(name, cases))
        except (X.Sorry, SystemExit, subprocess.CalledProcessError) as exc:
            done.pop(name, None)
            print(f"FAILED {name}: {exc}")
        known.write_text(json.dumps(done, indent=1))
    (ROOT / "sets" / "zz_3d_check_map.json").unlink(missing_ok=True)      # (or it would be a place in the studio)
    shutil.rmtree(ROOT / "sets" / "zz_3d_check_map", ignore_errors=True)
    served = {"/case/" + R.slug(n): Path(d) for n, d in done.items()}

    class Files(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            at, _, name = self.path.rpartition("/")
            f = ROOT / "web" / self.path.removeprefix("/static/") if self.path.startswith("/static/") else served.get(at, WORK) / name
            body = PAGE.encode() if self.path == "/" else f.read_bytes() if f.is_file() else b""
            self.send_response(200 if body else 404)
            self.send_header("Content-Type", "text/html" if self.path == "/" else "text/javascript" if f.suffix == ".js" else "application/octet-stream")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Files)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    r = subprocess.run(["node", str(Path(__file__).with_name("shot_measure.mjs")), f"http://127.0.0.1:{srv.server_port}/", str(WORK),
                        *[f"{R.slug(n)}={n}" for n in names if n in done]], stdin=subprocess.DEVNULL)
    srv.shutdown()
    sys.exit(r.returncode or (1 if any(n not in done for n in names) else 0))


PAGE = '<!doctype html><meta charset="utf-8"><title>3D view against Blender</title><script src="/static/js/byhand.js"></script><script src="/static/js/shot3d.js"></script>'

if __name__ == "__main__":
    os.environ["STUDIO_PREVIEW"] = "1"
    main()
