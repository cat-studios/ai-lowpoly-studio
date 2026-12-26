"""The Gameplay page's API (pipeline/gameplay.py). Mounted by web/server.py under /api/gameplay.

    POST /api/gameplay/upload             {name, size, modified} -> {id, have, ready}: a new recording, or the same one again
    PUT  /api/gameplay/upload/<id>?at=<n> the raw bytes from n on -> the same; 409 = n isn't where the file ends, ask again
    GET  /api/gameplay                    {recordings: [recording.json + have, job, note], games, free}, newest first
    POST /api/gameplay/make               {id, game, length, sound, tracks} -> {job, note}
    DELETE /api/gameplay/<id>             to recordings/.trash; its videos stay

A recording is recordings/<id>/: recording.json (with "seconds" once it's whole) and source.part, later source.<ext>. How far an
upload is, only the size of source.part says.
"""
import hashlib
import re
import shutil
import sys
import threading
import time
from pathlib import Path
from urllib.parse import urlparse

import gameplay
import settings as S

import server as SV

VIDEO_EXT = (".mp4", ".mov", ".m4v", ".mkv", ".webm", ".avi", ".ts", ".flv")
RID = re.compile(r"[a-z0-9_]{1,60}")
ROOM = 5 * 10 ** 9           # bytes that stay free to work in
STALLED = 30                 # seconds without a byte = the sender is gone
LOCKS = {}
MAKE = threading.Lock()      # one start or removal at a time: a double tap, two of the same name in one second
NO_SOUND = "This recording has no sound. The video is made without game sound."


def recordings():
    return SV.ROOT / "recordings"


def _lock(rid):
    return LOCKS.setdefault(rid, threading.Lock())


def need_room(n):
    free = shutil.disk_usage(SV.ROOT).free
    if free < n + ROOM:
        raise ValueError(f"Not enough room: this needs {(n + ROOM) / 1e9:.1f} GB, {free / 1e9:.1f} GB is free")


def _move(src, dst):
    """Rename; Windows refuses while another program (a virus scanner) has the file open."""
    for k in range(20):
        try:
            return src.replace(dst)
        except PermissionError:
            if k == 19:
                raise
            time.sleep(0.05)


def trash(folder):
    bin_ = recordings() / ".trash"
    bin_.mkdir(parents=True, exist_ok=True)
    _move(folder, bin_ / f"{folder.name}-{SV.stamp()}")


def _read(folder):
    return S.read_json(folder / "recording.json", {})


def _have(folder, rec):
    if (folder / rec["file"]).exists():
        return rec["size"]
    part = folder / "source.part"
    return part.stat().st_size if part.exists() else 0


def _append(part, data):
    with part.open("ab") as fh:
        fh.write(data)


def _state(folder):
    """{id, have, ready}. Finishes a recording that is all there, also one where that was interrupted. Call it with the lock."""
    rec = _read(folder)
    have, source = _have(folder, rec), folder / rec["file"]
    if have == rec["size"] and not (source.exists() and rec.get("seconds")):
        if not source.exists():
            _move(folder / "source.part", source)
        try:
            info = gameplay.probe(source)
        except ValueError:
            trash(folder)
            raise
        silent = gameplay.silent(source, info["seconds"], [t["index"] for t in info["tracks"]])
        S.write_json(folder / "recording.json", {**rec, **info, "silent": silent})
    return {"id": folder.name, "have": have, "ready": have == rec["size"]}


def start(b):
    if not isinstance(b, dict):
        b = {}
    name, size, modified = b.get("name"), b.get("size"), b.get("modified")
    ext = Path(name).suffix.lower() if isinstance(name, str) else ""
    if ext not in VIDEO_EXT:
        raise ValueError(f"use a video file ({' '.join(VIDEO_EXT)})")
    if type(size) is not int or size <= 0 or type(modified) is not int:
        raise ValueError("this file is empty, or its size isn't known")
    rid = f"{SV.slug(name)[:40]}_{hashlib.sha1(f'{name}|{size}|{modified}'.encode()).hexdigest()[:8]}"
    folder = recordings() / rid
    with _lock(rid):
        rec = _read(folder)
        have = _have(folder, rec) if rec else 0
        if have < size:
            need_room(size - have)
        if not rec:
            S.write_json(folder / "recording.json", {
                "id": rid, "name": name[-200:], "size": size, "modified": modified, "added": int(time.time()), "file": f"source{ext}",
                "game": "", "steam": "", "videos": []})
        return _state(folder)


def piece(h, folder):
    """The bytes of one request go to the end of the file, block by block. The lock is only held to write, never while waiting for
    the sender: one that stalls stops nobody, and of two that send the same file the later one is told where it stands."""
    left = int(h.headers.get("Content-Length") or 0)
    if not 0 < left <= SV.MAX_UPLOAD:
        raise ValueError(f"a piece must be 1 byte to {SV.MAX_UPLOAD // 2**20} MB")
    m = re.search(r"\bat=(\d{1,15})\b", urlparse(h.path).query)
    at, lock, part = int(m[1]) if m else -1, _lock(folder.name), folder / "source.part"
    h.connection.settimeout(STALLED)

    def block():
        nonlocal left
        try:
            data = h.rfile.read(min(1 << 20, left))
        except OSError:                               # broken or stalled: only this one block is lost
            data = b""
        left = left - len(data) if data else 0
        return data

    def elsewhere():
        return h.fail("the upload stands at another place, ask where", 409)
    try:
        with lock:
            rec = _read(folder)
            if not rec or _have(folder, rec) != at:
                return elsewhere()
        if at + left > rec["size"]:
            raise ValueError("that's more than the file's size")
        need_room(rec["size"] - at)
        while data := block():
            with lock:
                if not _read(folder):                 # removed meanwhile
                    return h.fail("not found", 404)
                if _have(folder, rec) != at:
                    return elsewhere()
                try:
                    _append(part, data)
                except OSError:
                    need_room(rec["size"] - at)       # full: say it with the numbers
                    raise
            at += len(data)
    finally:
        while left:                                   # (else the answer gets lost)
            block()
    with lock:
        if not _read(folder):                         # removed meanwhile
            return h.fail("not found", 404)
        state = _state(folder)
    return h.send_json(state)


def jobs():
    """{recording id: its newest job}; one that is open counts before a newer one that ended (a retry taken out of the line)"""
    mine = [j for j in list(SV.JOBS.values()) if j.kind == "gameplay"]
    return {j.result.get("recording"): j for j in sorted(mine, key=lambda j: j.status in ("queued", "running"))}


def busy(rid):
    job = jobs().get(rid)
    return job is not None and job.status in ("queued", "running")


def _find(rid):
    folder = recordings() / rid if isinstance(rid, str) and RID.fullmatch(rid) else None
    return folder if folder and (folder / "recording.json").is_file() else None


def _note(rec):
    return NO_SOUND if rec.get("silent") else ""


def listing():
    out, mine = [], jobs()
    for f in recordings().glob("*/recording.json"):
        rec = _read(f.parent) if RID.fullmatch(f.parent.name) else {}
        if not rec:
            continue
        job, have = mine.get(rec["id"]), _have(f.parent, rec)
        if have < rec["size"]:                        # its file is gone: it can be sent again
            rec.pop("seconds", None)
        out.append({**rec, "have": have, "note": _note(rec),
                    "videos": [v for v in rec["videos"] if (SV.OUTPUT / f"{v}.mp4").exists()],
                    "job": job.to_dict(log_from=10 ** 9) if job and job.status != "done" else None})
    out.sort(key=lambda r: -r["added"])
    return {"recordings": out, "games": list(dict.fromkeys(r["game"] for r in out if r["game"])),
            "free": shutil.disk_usage(SV.ROOT).free}


def _key_time():
    return time.strftime("%y%m%d_%H%M%S")


def make(folder, b):
    rec = _read(folder)
    if not rec.get("seconds") or _have(folder, rec) < rec["size"]:
        raise ValueError("this recording isn't all here yet: choose the same file again and it goes on")
    game, length, sound = b.get("game") or "", b.get("length"), b.get("sound")
    have = [t["index"] for t in rec["tracks"]]
    tracks = b.get("tracks", have[:1])
    if not isinstance(game, str) or length not in list(gameplay.LENGTHS) or sound not in ("on", "quiet", "off"):
        raise ValueError("pick a length and a sound from the lists")
    if not isinstance(tracks, list) or any(type(t) is not int or t not in have for t in tracks):
        raise ValueError("this recording doesn't have that sound track")
    game = "".join(c for c in " ".join(game.split()) if c.isprintable()).strip()[:80] or rec["game"]
    with MAKE:
        if busy(folder.name):
            raise ValueError("a video of this recording is being made already")
        taken = {j.result.get("video") for j in list(SV.JOBS.values())}
        name = SV.slug(game or Path(rec["name"]).stem)[:30].strip("_")
        while (key := f"gameplay_{name}_{_key_time()}") in taken:
            time.sleep(0.2)
        job = SV.submit(SV.Job("gameplay", f"Gameplay: {game or rec['name']}", [
            sys.executable, "-u", str(SV.PIPE / "gameplay.py"), "make", folder.name, "--key", key, f"--game={game}", f"--length={length}",
            f"--sound={sound}", f"--tracks={','.join(map(str, tracks))}"], result={"video": key, "recording": folder.name}))
    return {"job": job.to_dict(), "note": _note(rec)}


def remove(folder):
    with MAKE, _lock(folder.name):
        if busy(folder.name):
            raise ValueError("a video of this recording is being made: stop that first, or wait")
        trash(folder)
    return {"ok": True}


def handle(h, method, parts):
    if method == "GET" and not parts[1:]:
        return h.send_json(listing())
    if parts[1:] == ["make"] and method == "POST":
        b = h.body_json()
        folder = _find(b.get("id")) if isinstance(b, dict) else None
        return h.send_json(make(folder, b)) if folder else h.fail("not found", 404)
    if len(parts) == 2 and method == "DELETE":
        folder = _find(parts[1])
        return h.send_json(remove(folder)) if folder else h.fail("not found", 404)
    if parts[1:] == ["upload"] and method == "POST":
        return h.send_json(start(h.body_json()))
    if len(parts) == 3 and parts[1] == "upload" and method == "PUT":
        folder = recordings() / parts[2]
        if not RID.fullmatch(parts[2]) or not (folder / "recording.json").is_file():
            h.connection.settimeout(STALLED)
            left = int(h.headers.get("Content-Length") or 0)
            while left > 0 and (data := h.rfile.read(min(1 << 20, left))):       # (else the answer gets lost)
                left -= len(data)
            return h.fail("not found", 404)
        return piece(h, folder)
    return h.fail("unknown API call", 404)
