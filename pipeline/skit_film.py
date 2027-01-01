"""Skits: renders the pictures of one skit. Runs inside Blender:

    blender -b --factory-startup --python-exit-code 1 -P skit_film.py -- <work folder> <part> <of> [--stills .1,.5,.9]

Reads work/film.json, writes work/frames/<number>.png (the number in the whole video, four digits):
    {"shots": skit_beats.clock's, "at": {line's key: when each caption piece begins, in the line}, "people": [blend of a, blend of b]
     (only the first in a solo: stage.b is None), "place": a name in PLACES, "loud": {line's key: [0 to 1 for each picture of the line]}, "bodies": "fixed" only to compare
     with the video made by hand}
A story (skit_story.shape_of) has a "scene" in every shot, and also "things": {name: definition of skit_things.find} and "seed".
Its shots are played by skit_scene, each in its own place ("place" is not read); the others by their gag in skit_gags.
A picture has the name <number>.png.part until it's whole. Pictures that exist stay, so a stopped run goes on.
A film with "cover" (the number of a picture) also gives work/cover.json: {"head": the row in that picture where the highest head begins,
ears and hair included; 384 = nobody is in it}.
Part 0, 1 and 2 of 3 can run side by side: each takes every third picture of every shot.
--stills: only the pictures at these places of each shot, 0 = its first, 1 = its last.
"""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
from bpy_extras.object_utils import world_to_camera_view

import skit_kit as K
import skit_rooms
import skit_scene
from propwords import head
from skit_beats import FPS
from skit_gags import GAGS
from skit_people import FIXED, Person
from skit_places import PLACES


def loud(film, shot, role, t):
    """How loud this role's voice is, t seconds into the shot."""
    for key, (start, _) in zip(shot["keys"], shot["v"]):
        i = int((t - start) * FPS)
        if key[0] == role and 0 <= i < len(film["loud"][key]):
            return film["loud"][key][i]
    return 0


def head_row():
    """The picture's row where the highest head on it begins."""
    scene, rows = K.stage.scene, [384]
    bpy.context.view_layer.update()
    for person in filter(None, (K.stage.a, K.stage.b)):
        bone = person.arm.pose.bones["J_Bip_C_Head"]
        there = person.arm.matrix_world @ bone.matrix @ person.rest[bone.name].inverted()
        for o in person.objects:
            if o.type == "MESH" and not o.hide_render:
                seen = (world_to_camera_view(scene, K.stage.camera, there @ v.co) for v in o.data.vertices if v.co.z > person.rest[bone.name].translation.z)
                rows += [384 * (1 - p.y) for p in seen if p.z > 0 and 0 < p.x < 1]
    return max(0, round(min(rows)))


def picture(path):
    """Renders the stage as it is now."""
    part = path.with_name(path.name + ".part")
    K.stage.scene.render.filepath = str(part)
    bpy.ops.render.render(write_still=True)
    os.replace(part, path)


def play(film, shot, frames):
    """Builds one gag or scene, renders {number: seconds in the shot}, and clears its things away."""
    stage = K.stage
    things = bpy.data.collections.new(shot["id"])
    stage.scene.collection.children.link(things)
    K.into(things)
    stage.at = [film["at"][k] for k in shot["keys"]]
    step = skit_scene.scene(stage, shot) if "scene" in shot else GAGS[shot["id"]](stage)
    for path, t in frames.items():
        stage.a.loud = loud(film, shot, "a", t)
        if stage.b:
            stage.b.loud = loud(film, shot, "b", t)
        step(t, shot["dur"], shot["v"])
        if int(path.stem) == film.get("cover"):
            (Path(path).parents[1] / "cover.json").write_text(json.dumps({"head": head_row()}), encoding="utf-8")
        picture(path)
        print("FRAME", int(path.stem), flush=True)
    for o in list(things.objects):
        bpy.data.objects.remove(o)
    bpy.data.collections.remove(things)


def main(work, part, of, stills=()):
    work = Path(work).resolve()
    film = json.loads((work / "film.json").read_text(encoding="utf-8"))
    (work / "frames").mkdir(exist_ok=True)
    K.setup()
    K.stage.scene.render.use_file_extension = False                       # the name stays .png.part
    bodies = (FIXED, {**FIXED, "shoe_cut": None}) if film.get("bodies") == "fixed" else (None, None)
    K.stage.a, K.stage.b = [*(Person(blend, body) for blend, body in zip(film["people"], bodies)), None][:2]
    if "things" in film:
        K.stage.light, K.stage.rooms = skit_rooms.lights(K.stage), {}
        K.stage.things, K.stage.seed = film["things"], film["seed"]
        K.stage.orb = bool(K.stage.b) or not {"sun", "moon"} & set(map(head, film["things"]))
        skit_scene.doors(film["shots"])
        skit_scene.rests(film["shots"], film["seed"])
    else:
        K.stage.mood = PLACES[film["place"]](K.stage)
    for shot in film["shots"]:
        first, count = round(shot["start"] * FPS), round(shot["dur"] * FPS)
        wanted = [int((count - 1) * x) for x in stills] or range(count)
        frames = {work / "frames" / f"{first + i:04d}.png": i / FPS for i in wanted[part::of]}
        frames = {path: t for path, t in frames.items() if not path.exists()}
        if frames:
            try:
                play(film, shot, frames)
            except Exception as e:
                raise RuntimeError(f"the gag {shot['id']!r} failed: {e!r}") from e


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]
    main(args[0], int(args[1]), int(args[2]), [float(x) for x in args[4].split(",")] if args[3:4] == ["--stills"] else ())
