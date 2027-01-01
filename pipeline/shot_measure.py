"""
Does the 3D view agree with Blender? Every kind of shot is built, read out and opened in a real browser (test_browser.mjs, never Edge), and
points of everything in it are compared at ten moments, in pixels of a 1080 x 1920 picture. At most 2 may be off.

    python pipeline/shot_measure.py [case ...]      (no renders, no AI; about half a minute a case)

Run it after changing shot_read.py, the first half of web/js/shot3d.js, or how blender_build moves things. The cases are episodes made
up here (CASES), the characters are the studio's own; a skeleton person and a game map are made on the spot.
"""
import argparse
import http.server
import json
import os
import shutil
import subprocess
import sys
import threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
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


def build(name):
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
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("case", nargs="*", help=", ".join(CASES))
    ap.add_argument("--read", help="a file with the folders of an earlier run: only the browser's half again")
    args = ap.parse_args()
    WORK.mkdir(parents=True, exist_ok=True)
    known = WORK / "folders.json"
    done = json.loads(known.read_text()) if known.exists() else {}
    names = args.case or list(CASES)
    for name in names if not args.read else ():
        print(f"--- {name}", flush=True)
        try:
            done[name] = str(build(name))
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


PAGE = '<!doctype html><meta charset="utf-8"><title>3D view against Blender</title><script src="/static/js/shot3d.js"></script>'

if __name__ == "__main__":
    os.environ["STUDIO_PREVIEW"] = "1"
    main()
