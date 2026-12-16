"""
Do her hands go through her body? Measures it for animations instead of judging GIFs by eye.

    python pipeline/clipcheck.py shrug giggle hands_on_hips ...      (one shot each, her real model)

Builds one 3 s shot per animation with blender_build (no frames rendered), then opens the scene again and on every
second frame tests each vertex of her hands and forearms (the bones they're skinned to) against the rest of her
mesh: torso, legs, face and the OTHER arm - not hair (a hand in her hair is fine; on the Body mesh the head-bone
vertices are hair, the face is its own mesh). A vertex counts as inside when it is more than DEPTH (hands) /
DEPTH_FORE (forearms) behind the nearest surface. Prints, per animation: the deepest point (cm), where (which hand,
into what), and in how many frames - 0 = clean.
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BLENDER = r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
DEPTH = 0.012           # metres a HAND vertex may be behind the surface before it counts (normals are rough)
DEPTH_FORE = 0.035      # forearms brush her baggy shirt and sleeves when they hang: only deeper counts
DEPTH_CLOTH = 0.025     # a hanging hand rests against her flared skirt / hips: contact, not clipping
CLOTH = ("Skirt", "TopsUpperLeg", "J_Bip_C_Hips")
NEAR = 0.12             # further than this from any surface = outside (a nearest-normal test is only trusted close)
SHOT_S = 3.0
STEP = 1                # every frame (every second one let a fast pass through her head slip between samples)
HEAD_SHELL = 0.85       # the head + hair volume = this share of the hair's box round her face (hair has no inside)
HEAD_DEPTH = 0.02       # a hand / forearm this far inside that volume = through her head

FINGERS = ("Hand", "Thumb", "Index", "Middle", "Ring", "Little")


def part_of(group):
    """'R_hand' / 'R_fore' / 'L_...' / 'arm' (upper arms: neither a tester nor an obstacle) / 'hair' / 'body'."""
    if group.startswith("J_Sec_Hair") or "Hair" in group:
        return "hair"
    for side in "LR":
        if group.startswith(f"J_Bip_{side}_"):
            rest = group[len(f"J_Bip_{side}_"):]
            if rest.startswith(FINGERS):
                return f"{side}_hand"
            if rest.startswith("LowerArm"):
                return f"{side}_fore"
            if rest.startswith(("UpperArm", "Shoulder")):
                return "arm"
        if group.startswith(f"J_Sec_{side}_") and "Arm" in group:
            return "arm"
    return "body"


def inside_blender(out_path):
    import bpy
    from mathutils.bvhtree import BVHTree
    scene = bpy.context.scene
    timing = json.loads(Path(out_path).with_name("timing.json").read_text(encoding="utf-8"))
    meshes = [o for o in scene.objects if o.type == "MESH" and o.vertex_groups.get("J_Bip_R_Hand")]
    names = json.loads(Path(out_path).with_name("names.json").read_text(encoding="utf-8"))
    # each vertex's part, from its heaviest group (fixed - only the positions move)
    parts, bones = {}, {}
    for o in meshes:
        gname = {g.index: g.name for g in o.vertex_groups}
        bones[o.name] = [gname[max(v.groups, key=lambda g: g.weight).group] if v.groups else "?"
                         for v in o.data.vertices]
        face = "Face" in o.name     # the face mesh is her skin; on Body, head-bone vertices are her hair (bangs)
        parts[o.name] = [("body" if face else "hair") if b == "J_Bip_C_Head" else part_of(b) if b != "?" else "body"
                         for b in bones[o.name]]
    report = {}
    dg = bpy.context.evaluated_depsgraph_get()
    for si, shot in enumerate(timing["shots"]):
        worst = {"depth": 0.0, "where": "", "frames": 0, "checked": 0, "at": 0.0}
        for fr in range(shot["f0"], shot["f0"] + shot["n"], STEP):
            scene.frame_set(fr)
            dg = bpy.context.evaluated_depsgraph_get()
            verts, polys, owner, pbone, head_kind = [], [], [], [], []
            testers = []                                   # (side, part, world co)
            for o in meshes:
                ev = o.evaluated_get(dg)
                me = ev.to_mesh()
                mw = ev.matrix_world
                base = len(verts)
                vp = parts[o.name]
                co = [mw @ v.co for v in me.vertices]
                verts += co
                head_kind += [("face" if "Face" in o.name else "hair") if b == "J_Bip_C_Head" else "" for b in bones[o.name]]
                for p in me.polygons:
                    kinds = {vp[i] for i in p.vertices}
                    if len(kinds) == 1:
                        k = kinds.pop()
                        if k in ("body", "L_hand", "L_fore", "R_hand", "R_fore"):
                            polys.append([base + i for i in p.vertices])
                            owner.append(k)
                            pbone.append(bones[o.name][p.vertices[0]])
                for i, k in enumerate(vp):
                    if k.endswith(("_hand", "_fore")):
                        testers.append((k, co[i]))
                ev.to_mesh_clear()
            hit_any = False
            # her hair is a shell with no inside, so it isn't an obstacle above - test the volume round her head instead:
            # an ellipsoid fitted to the hair near her face, shrunk to HEAD_SHELL
            face = [v for v, k in zip(verts, head_kind) if k == "face"]
            if face:
                cx = sum(v.x for v in face) / len(face)
                cy = sum(v.y for v in face) / len(face)
                cz = sum(v.z for v in face) / len(face)
                near = [v for v, k in zip(verts, head_kind) if k in ("hair", "face")
                        and abs(v.z - cz) < 0.2 and (v.x - cx) ** 2 + (v.y - cy) ** 2 < 0.25 ** 2]
                if near:
                    import mathutils
                    lo = mathutils.Vector((min(v.x for v in near), min(v.y for v in near), min(v.z for v in near)))
                    hi = mathutils.Vector((max(v.x for v in near), max(v.y for v in near), max(v.z for v in near)))
                    mid, half = (lo + hi) / 2, (hi - lo) / 2 * HEAD_SHELL
                    rmin = min(half)
                    for k, c in testers:
                        q = ((c.x - mid.x) / half.x) ** 2 + ((c.y - mid.y) / half.y) ** 2 + ((c.z - mid.z) / half.z) ** 2
                        d = (1 - q ** 0.5) * rmin               # roughly how far inside the shell
                        if q < 1 and d > HEAD_DEPTH:
                            hit_any = True
                            if d > worst["depth"]:
                                worst["depth"] = d
                                worst["where"] = f"{k.replace('_', ' ')} into her head / hair"
                                worst["at"] = round((fr - shot["f0"]) / timing.get("fps", 24), 2)
            for side in "LR":
                # this arm against the body and the other arm (its own polygons left out)
                keep = [i for i, k in enumerate(owner) if not k.startswith(side + "_")]
                bvh = BVHTree.FromPolygons(verts, [polys[i] for i in keep], all_triangles=False)
                for k, c in testers:
                    if not k.startswith(side + "_"):
                        continue
                    loc, nrm, idx, dist = bvh.find_nearest(c, NEAR)
                    if loc is None:
                        continue
                    d = (c - loc).dot(nrm)
                    lim = DEPTH if k.endswith("_hand") else DEPTH_FORE
                    if any(c in pbone[keep[idx]] for c in CLOTH):
                        lim = max(lim, DEPTH_CLOTH)
                    if d < -lim:
                        hit_any = True
                        if -d > worst["depth"]:
                            worst["depth"] = -d
                            worst["where"] = f"{k.replace('_', ' ')} into {pbone[keep[idx]]}"
                            worst["at"] = round((fr - shot["f0"]) / timing.get("fps", 24), 2)   # seconds into the shot
            worst["checked"] += 1
            worst["frames"] += hit_any
        report[names[si]] = worst
    Path(out_path).write_text(json.dumps(report, indent=1), encoding="utf-8")


def check(anims, log=print):
    """{anim: {"depth": m, "where": str, "frames": n, "checked": n}} for her real model. "pat@pov" = as the POV camera
    sees it (she pats differently there)."""
    import run_episode as R
    import settings as S
    cfg = S.load_settings()
    tmp = Path(tempfile.mkdtemp(prefix="clipcheck_"))
    ep = {"title": "", "set": "cafe", "start": "center", "music": "", "ambience": "", "cast": {}, "co_stars": [],
          "_language": "en", "audio_lead": 0.0, "fps": 12, "render_res": [216, 384], "_no_render": True,
          "shots": [{"action": a.split("@")[0], "camera": (a + "@medium").split("@")[1], "move": "static", "expression": "neutral", "duration": SHOT_S,
                     "line": "", "talk": 0.0, "lead": 0.0} for a in anims]}
    ep["character"] = R.resolve_character(ep, cfg)
    (tmp / "ep.json").write_text(json.dumps(ep, default=str), encoding="utf-8")
    (tmp / "names.json").write_text(json.dumps(list(anims)), encoding="utf-8")
    r = subprocess.run([BLENDER, "-b", "--factory-startup", "--python", os.environ.get("CLIPCHECK_BUILD") or str(ROOT / "pipeline" / "blender_build.py"),
                        "--", str(tmp / "ep.json"), str(tmp / "frames"), str(tmp / "scene.blend")],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if not (tmp / "scene.blend").exists():
        raise RuntimeError("the build failed:\n" + (r.stdout + r.stderr)[-2000:])
    out = tmp / "clip.json"
    r = subprocess.run([BLENDER, "-b", str(tmp / "scene.blend"), "--python", __file__, "--", "--inside", str(out)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if not out.exists():
        raise RuntimeError("the check failed:\n" + (r.stdout + r.stderr)[-2000:])
    return json.loads(out.read_text(encoding="utf-8"))


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    if args[:1] == ["--inside"]:
        inside_blender(args[1])
    else:
        sys.path.insert(0, str(ROOT / "pipeline"))
        res = check(args)
        for a, w in res.items():
            mark = "clean" if not w["frames"] else f"{w['depth'] * 100:.1f} cm deep ({w['where']}) in {w['frames']}/{w['checked']} frames, worst at {w.get('at', 0)} s"
            print(f"{a:16} {mark}")
