"""Skits: makes one .blend of a VRoid character, with its pictures packed in. Runs inside Blender:

    blender -b --factory-startup --python-exit-code 1 -P skit_import.py -- <character.vrm> <character.blend>

The .blend holds the objects Armature, Body, Face and Hair, as skit_people.Person loads them.
Anything that isn't such a character stops with a plain message and writes nothing.
"""
import os
import sys

import addon_utils
import bpy


def main(vrm, blend):
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    addon_utils.enable("bl_ext.blender_org.vrm", default_set=True)
    bpy.ops.import_scene.vrm(filepath=os.path.abspath(vrm))
    missing = [n for n in ("Armature", "Body", "Face", "Hair") if n not in bpy.data.objects]
    if missing or "J_Bip_C_Head" not in bpy.data.objects["Armature"].data.bones:
        raise SystemExit(f"{os.path.basename(vrm)} can't be used: export it from VRoid Studio without merging hair or materials "
                         f"(missing: {', '.join(missing) or 'its bones'})")
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(blend))


if __name__ == "__main__":
    main(*sys.argv[-2:])
