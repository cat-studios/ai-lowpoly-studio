"""
Settings -> This PC -> Maintenance (mounted by web/server.py under /api/storage).

    GET  /api/storage                 -> {"groups": [...], "total": bytes}
    GET  /api/storage/<group>         -> that group alone (the page asks for each, so the quick ones show at once)
    POST /api/storage/clean {what}    -> what = "frames" | "previous" | "old" | "leftover" | "logs" | "previous" | "trash" | "generated" | "posting" | "recordings"

What can be cleaned, and what it costs:
  frames   - render work files in build/<episode>/ (PNG frames, Blender scenes, gameplay cuts) and the 3D view's shots. Deleted for good. Renders make them
             again; until then "Re-apply look only" doesn't work for those videos. Voices, timing and logs stay.
  old      - the same work files, only of videos whose last render is more than OLD_DAYS ago.
  leftover - the same, only of videos that aren't in the studio any more (no episode, no finished video).
  logs     - logs older than LOG_DAYS: the 🔎 Logs page's prompts and pictures, job and server logs. Deleted for good.
  previous - earlier versions of videos (output/previous/) -> moved to output/.trash (nothing freed until emptied).
  posting  - the copies igpost.reels_copy makes for Instagram / Facebook (build/igpost/*.mp4). Deleted for good. Every post
             makes its copy again first, so nothing reads an old one.
  recordings - the Gameplay page's recordings (recordings/<id>/) -> moved to recordings/.trash (nothing freed until emptied). One
             that is still being sent or used stays; recordings/boxes.json (where games show names) too.
  trash    - every .trash folder in the project, emptied for good (the page lists them first).
The voice cache (build/tts_cache) is shown but never cleaned here: re-rendering an old video would record new takes.
Refused while a job is queued or running.
"""
import contextlib
import os
import re
import shutil
import stat
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import gameplay_web as G

TRASH_DIRS = [".trash", "output/.trash", "episodes/.trash", "sets/.trash", "assets/props/.trash",
              "assets/music/.trash", "assets/sfx/custom/.trash", "assets/actors/.trash",
              "assets/imported/packs/.trash", "assets/characters/.trash", "output/gifs/.trash", "assets/anims/.trash",
              "assets/ideas/.trash", "recordings/.trash", "skits/.trash"]
OLD_DAYS, LOG_DAYS = 3, 7
LOG_GLOBS = ["logs/trace/app-*.jsonl", "logs/trace/jobs/*.jsonl", "logs/trace/img/*.*", "logs/jobs/*.log", "logs/server-*.log"]
FRAME_GLOBS = ["build/*/frames", "build/*/scene*/frames", "build/*/scene.blend", "build/*/scene*/scene.blend",
               "build/*/scene.blend1", "build/*/scene*/scene.blend1", "build/*/game.mp4", "build/shot3d/*"]


def _size(p):
    """(bytes, files) of a file or folder; nothing there = (0, 0)."""
    if os.path.isfile(p):
        return os.stat(p).st_size, 1
    total, files, todo = 0, 0, [p]
    while todo:
        try:
            with os.scandir(todo.pop()) as it:
                for e in it:
                    try:
                        if e.is_dir(follow_symlinks=False):
                            todo.append(e.path)
                        elif not e.is_dir():
                            total += e.stat().st_size          # (Windows: known from the listing, no second look at the file)
                            files += 1
                    except OSError:
                        pass
        except OSError:
            pass
    return total, files


def _sizes(paths):
    """_size of them all, several at once (production has millions of frames)."""
    with ThreadPoolExecutor(8) as ex:
        got = list(ex.map(_size, paths))
    return sum(b for b, _ in got), sum(f for _, f in got)


def _copies(root):
    """The copies made for posting, without the last hour's: a post the studio lost sight of (a restart) may still be
    sending one. Never through a link."""
    d = root / "build" / "igpost"
    if d.is_symlink() or d.is_junction() or not d.is_dir():
        return []
    with os.scandir(d) as it:
        return [Path(e.path) for e in it if e.name.lower().endswith(".mp4") and e.is_file(follow_symlinks=False)
                and e.stat().st_mtime < time.time() - 3600]


def _generated(root):
    """Everything the AI made: generated sets (recipe, preview, 3D view, texture folder) and the prop library
    (3D props, sprites, their pictures). Not themes, the hidden list, imported models or anything else."""
    out = []
    sets = root / "sets"
    if sets.is_dir():
        for js in sets.glob("*.json"):
            if js.name.startswith("."):
                continue
            out.append(js)
            out += [p for p in (sets / f"{js.stem}.png", sets / f"{js.stem}.glb", sets / js.stem) if p.exists()]
    props = root / "assets" / "props"
    if props.is_dir():
        out += [p for p in props.iterdir() if p.is_file() and not p.name.startswith(".")
                and p.suffix in (".json", ".png")]
    return out


def _ours(root, globs):
    """What these patterns find, never through a link to somewhere else."""
    seen = {}

    def linked(p):
        if p not in seen:
            seen[p] = p != root and (p.is_symlink() or p.is_junction() or linked(p.parent))
        return seen[p]
    return [p for g in globs for p in root.glob(g) if not linked(p.parent) and not (p.is_symlink() or p.is_junction())]


def _recordings(root):
    return [p.parent for p in _ours(root, ["recordings/*/recording.json"])]


def _sending(folder):
    """Not all here, and something of it changed in the last hour: its upload may be going on."""
    try:
        return not G._whole(folder, G._read(folder)) and any(p.stat().st_mtime > time.time() - 3600 for p in folder.iterdir())
    except OSError:                                 # it changes right now
        return True


def _frame_paths(root):
    return [p for p in _ours(root, FRAME_GLOBS) if "tts_cache" not in p.parts]


def _by_video(root):
    """{work folder of a video: its render work files}"""
    out = {}
    for p in _frame_paths(root):
        out.setdefault(p.relative_to(root).parts[1], []).append(p)
    return out


def _old_paths(root):
    cut = time.time() - OLD_DAYS * 86400
    return [p for ps in _by_video(root).values() if max(p.stat().st_mtime for p in ps) < cut for p in ps]


def _leftover_paths(root):
    there = {re.sub(r"[^a-z0-9]+", "_", p.stem.lower()).strip("_") for d, g in (("episodes", "*.json"), ("output", "*.mp4"))
             for p in (root / d).glob(g)}
    return [p for name, ps in _by_video(root).items() if name != "shot3d"
            and re.sub(r"[^a-z0-9]+", "_", name.removesuffix("_nokw").removesuffix("__3d").lower()).strip("_") not in there for p in ps]


def _log_paths(root):
    cut = time.time() - LOG_DAYS * 86400
    return [p for p in _ours(root, LOG_GLOBS) if p.is_file() and p.stat().st_mtime < cut]


def _old(root):
    b, f = _sizes(_old_paths(root))
    return {"label": f"↳ only videos rendered more than {OLD_DAYS} days ago", "bytes": b, "files": f, "action": "delete", "part": True,
            "note": "Part of the work files above. Your newest videos keep theirs, so their looks can still be changed quickly."}


def _leftover(root):
    b, f = _sizes(_leftover_paths(root))
    return {"label": "↳ only videos you removed", "bytes": b, "files": f, "action": "delete", "part": True,
            "note": "Part of the work files above: their video isn't in the studio any more."}


def _logs(root):
    b, f = _sizes(_log_paths(root))
    return {"label": f"Logs older than {LOG_DAYS} days", "bytes": b, "files": f, "action": "delete",
            "note": "What the 🔎 Logs page shows about older videos: prompts, answers and the pictures the AI looked at. Deleted "
                    "for good. The studio deletes most of them by itself after 30 days."}


def _frames(root):
    b, f = _sizes(_frame_paths(root))
    return {"label": "Render work files (frames, Blender scenes, gameplay cuts)", "bytes": b, "files": f, "action": "delete",
            "note": "Deleted for good. A new render makes them again; until then “Re-apply look only” "
                    "doesn't work for those videos. Finished videos are not touched."}


def _previous(root):
    b, f = _size(root / "output" / "previous")
    return {"label": "Earlier versions of videos (output/previous)", "bytes": b, "files": f, "action": "trash",
            "note": "Moved to the trash - empty it afterwards to free the space."}


def _posting(root):
    b, f = _sizes(_copies(root))
    return {"label": "Copies made for posting (build/igpost)", "bytes": b, "files": f, "action": "delete",
            "note": "Copies the studio made to send to Instagram and Facebook. Deleted for good. Your videos stay, and a new post "
                    "makes its copy again. Copies from the last hour are left alone."}


def _gameplay(root):
    b, f = _sizes([p for p in _recordings(root) if not _sending(p)])
    return {"label": "Gameplay recordings (recordings)", "bytes": b, "files": f, "action": "trash",
            "note": "What you uploaded or picked from Steam on the Gameplay page. Moved to the trash - empty it "
                    "afterwards to free the space. Finished videos and the places you marked for names stay, and Steam's own "
                    "recordings are not touched. For another video of one you add it again. An unfinished upload stays "
                    "for an hour after its last piece."}


def _trash(root):
    parts = []
    for rel in TRASH_DIRS:
        b, f = _size(root / rel)
        if f:
            parts.append({"path": rel, "bytes": b, "files": f})
    return {"label": "Trash folders", "bytes": sum(p["bytes"] for p in parts), "files": sum(p["files"] for p in parts),
            "action": "empty", "parts": parts,
            "note": "Everything you removed in the app (videos, sets, sounds, props, packs...) and the code "
                    "backup. Deleted for good - it can't be undone."}


def _made(root):
    gen = _generated(root)
    nsets = sum(1 for p in gen if p.parent.name == "sets" and p.suffix == ".json")
    nprops = sum(1 for p in gen if p.parent.name == "props" and p.suffix == ".json")
    return {"label": f"Everything the AI made: {nsets} scene(s), {nprops} prop(s) and sprite(s)",
            "bytes": _sizes(gen)[0], "files": len(gen), "action": "trash",
            "note": "Generated sets (with their previews, 3D views and textures) and every made 3D prop and "
                    "2D sprite move to the trash, so new videos make fresh ones. The built-in Cafe / Park, "
                    "your imported models, characters and finished videos stay. Older videos that used them "
                    "can't be re-rendered until the trash is restored."}


def _tts(root):
    b, f = _size(root / "build" / "tts_cache")
    return {"label": "Voice cache (build/tts_cache)", "bytes": b, "files": f, "action": None,
            "note": "Kept: re-rendering an old video would otherwise record new voice takes."}


def _videos(root):
    b, f = _sizes((root / "output").glob("*.mp4"))
    return {"label": "Finished videos (output)", "bytes": b, "files": f, "action": None,
            "note": "Remove single videos on the Videos page (they go to the trash)."}


GROUPS = {"frames": _frames, "old": _old, "leftover": _leftover, "logs": _logs, "previous": _previous, "posting": _posting, "recordings": _gameplay, "trash": _trash, "generated": _made, "tts": _tts, "videos": _videos}


def group(root, key):
    return {"key": key, **GROUPS[key](Path(root))}


def report(root):
    groups = [group(root, k) for k in GROUPS]
    return {"groups": groups, "total": sum(g["bytes"] for g in groups if not g.get("part"))}


def _rm(p):
    """Delete a file or folder for good (read-only files too)."""
    def onerr(func, path, _exc):
        try:
            os.chmod(path, stat.S_IWRITE)
            func(path)
        except OSError:
            pass
    p = Path(p)
    if p.is_dir():
        shutil.rmtree(p, onexc=onerr)
    elif p.exists():
        try:
            p.unlink()
        except PermissionError:
            os.chmod(p, stat.S_IWRITE)
            p.unlink()


def clean(root, what):
    root = Path(root)
    before = group(root, what)["bytes"] if what in ("frames", "old", "leftover", "logs", "trash", "posting") else 0      # (a move to the trash frees nothing)
    if what in ("frames", "old", "leftover"):
        for p in {"frames": _frame_paths, "old": _old_paths, "leftover": _leftover_paths}[what](root):
            _rm(p)
    elif what == "previous":
        src = root / "output" / "previous"
        if src.is_dir():
            dst = root / "output" / ".trash"
            dst.mkdir(parents=True, exist_ok=True)
            stamp = time.strftime("%Y%m%d-%H%M%S")
            for f in src.iterdir():
                f.replace(dst / f"{f.stem}-trashed-{stamp}{f.suffix}")
    elif what == "generated":            # to sets/.trash/cleared-<stamp>/ and assets/props/.trash/cleared-<stamp>/
        stamp = time.strftime("%Y%m%d-%H%M%S")
        for p in _generated(root):
            dst = p.parent / ".trash" / f"cleared-{stamp}"
            dst.mkdir(parents=True, exist_ok=True)
            p.replace(dst / p.name)
    elif what == "recordings":
        with G.MAKE:                                # (no job starts meanwhile)
            for d in _recordings(root):
                with G._lock(d.name), contextlib.suppress(OSError):      # in use: it stays
                    if not G.busy(d.name) and not _sending(d):
                        G.trash(d)
    elif what in ("posting", "logs"):
        for p in (_copies if what == "posting" else _log_paths)(root):
            try:
                _rm(p)
            except OSError:                         # in use: it stays
                pass
    elif what == "trash":
        for rel in TRASH_DIRS:
            d = root / rel
            if d.is_dir():
                for child in d.iterdir():           # the folders themselves stay
                    _rm(child)
    else:
        raise ValueError("unknown clean-up")
    return {"ok": True, "freed": max(0, before - group(root, what)["bytes"]) if before else 0}


def handle(h, method, parts, *, root, busy):
    arg = parts[0] if parts else ""
    if method == "GET" and not arg:
        return h.send_json(report(root))
    if method == "GET" and arg in GROUPS:
        return h.send_json(group(root, arg))
    if method == "POST" and arg == "clean":
        if busy:
            raise ValueError(f"{len(busy)} job(s) are queued or running - wait until they finish, then clean up")
        return h.send_json(clean(root, str((h.body_json() or {}).get("what") or "")))
    return h.fail("not found", 404)
