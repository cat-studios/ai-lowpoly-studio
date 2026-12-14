"""Open a video's shot in the Blender that's open on this PC (2026-12-15, the user: "Open this shot in Blender" from
the editor). `run_episode.py <ep> --preview blender --shot N` builds the scenes without rendering (each pass saves
its scene.blend) and then calls open_shot, which asks the MCP for Blender add-on (localhost:9876, Start MCP Server
in Blender's sidebar) to open that file at the shot's first frame."""
import json
import socket
from pathlib import Path

PORT = 9876


def send(code, port=PORT, timeout=60):
    """Run Python in the open Blender through the add-on; its answer, or RuntimeError in plain words."""
    try:
        s = socket.create_connection(("127.0.0.1", port), timeout=5)
    except OSError:
        raise RuntimeError("Blender isn't reachable - open Blender and click Start MCP Server in its MCP tab")
    with s:
        s.settimeout(timeout)
        s.sendall(json.dumps({"type": "execute_code", "params": {"code": code}}).encode())
        buf = b""
        while True:
            chunk = s.recv(65536)
            if not chunk:
                break
            buf += chunk
            try:
                ans = json.loads(buf)
                break
            except ValueError:
                continue
        else:
            ans = {}
    if ans.get("status") != "success":
        raise RuntimeError(f"Blender said: {ans.get('message') or ans}")
    return ans


def where(build, shot):
    """(scene.blend, first frame) of shot `shot` (0-based) in a build folder."""
    tm = json.loads((Path(build) / "timing.json").read_text(encoding="utf-8-sig"))
    s = tm["shots"][shot]
    if "scene" in s:                                  # a video in several places: one .blend per place
        return Path(build) / f"scene{s['scene']}" / "scene.blend", s["lf0"]
    return Path(build) / "scene.blend", s["f0"]


def open_shot(build, shot):
    blend, f0 = where(build, shot)
    if not blend.exists():
        raise RuntimeError(f"no scene file at {blend}")
    send(f"import bpy\nbpy.ops.wm.open_mainfile(filepath={str(blend.resolve())!r})\n"
         f"bpy.context.scene.frame_set({int(f0) + 1})")
    return blend, f0
