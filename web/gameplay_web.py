"""The Gameplay page's API (pipeline/gameplay.py). Mounted by web/server.py under /api/gameplay.

    POST /api/gameplay/upload             {name, size, modified} -> {id, have, ready}: a new recording, or the same one again
    PUT  /api/gameplay/upload/<id>?at=<n> the raw bytes from n on -> the same; 409 = n isn't where the file ends, ask again
    GET  /api/gameplay                    {recordings: [recording.json + have, job, note], games, free}, newest first
    GET  /api/gameplay/steam              {items: [Steam's own recordings, newest first], found: is there a folder for them, note}
    GET  /api/gameplay/steam/<id>/picture one picture of it (kept in build/gameplay_thumbs)
    POST /api/gameplay/make               {id or steam: one of these items, game, length, sound, tracks, character (or "none"), mode, side,
                                           size, hint} -> {job, note}
    GET  /api/gameplay/<id>/still?at=<s>  a picture of the recording to mark names on: only in this answer, never on disk
    GET  /api/gameplay/boxes?game=        {boxes: where this game shows names (pipeline/gamenames.py), usual: the studio's own places}
    PUT  /api/gameplay/boxes              {game, boxes, id}: the user's places, for every later video of this game
    DELETE /api/gameplay/<id>             to recordings/.trash; its videos stay

A recording is recordings/<id>/: recording.json (with "seconds" once it's whole) and source.part, later source.<ext>. How far an
upload is, only the size of source.part says. One picked from Steam ("steam": its id there) is copied by the job.
"""
import contextlib
import hashlib
import math
import re
import shutil
import sys
import threading
import time
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import gamenames
import gameplay
import settings as S
import steamrec

import server as SV

VIDEO_EXT = (".mp4", ".mov", ".m4v", ".mkv", ".webm", ".avi", ".flv")       # no .ts: ffmpeg finds the wrong pictures in it
RID = re.compile(r"[a-z0-9_]{1,60}")
STALLED = 30                 # seconds without a byte = the sender is gone
LOCKS = {}
MAKE = threading.RLock()     # one start or removal at a time: a double tap, two of the same name in one second
GROWN = 60                   # seconds longer than when it was copied ("listed") = Steam went on recording since
STEAM = {"items": []}        # the last listing: a page full of pictures doesn't read thousands of files for each
STEAM_LOCK, PICTURE = threading.Lock(), threading.Lock()
BROKEN = set()               # pictures that couldn't be made: not tried again before a restart
NETWORK = "The Steam recordings folder in Settings is on another computer, so it isn't used. Pick a folder on this PC."
NO_SOUND = "This recording has no sound. In the video you only hear the character, if you pick one."
HOST = {"mode": ("player", "teasing"), "side": ("right", "left"), "size": ("normal", "small")}      # the character's choices, the usual one first


def recordings():
    return SV.ROOT / "recordings"


def _lock(rid):
    return LOCKS.setdefault(rid, threading.Lock())


def need_room(n):
    gameplay.need_room(n, SV.ROOT)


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
    bin_ = folder.parent / ".trash"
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
    if ext == ".ts":
        raise ValueError("a .ts file can't be cut exactly: save it as .mkv or .mp4 first (in OBS: File -> Remux Recordings) and choose that one")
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
        else:
            (folder / "recording.json").touch()       # it goes on: Free up disk space leaves it alone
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
            if not rec or rec["steam"] or _have(folder, rec) != at:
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


def forget_speech(folder):
    """What a killed job left of the sound it listened to: people's voices, so it doesn't stay."""
    if (folder / "listen").exists():
        with MAKE:                                    # (no job starts meanwhile)
            if not busy(folder.name):
                shutil.rmtree(folder / "listen", ignore_errors=True)


def listing():
    out, mine = [], jobs()
    for f in recordings().glob("*/recording.json"):
        rec = _read(f.parent) if RID.fullmatch(f.parent.name) else {}
        if not rec:
            continue
        forget_speech(f.parent)
        job, have = mine.get(rec["id"]), _have(f.parent, rec)
        if have < rec["size"]:                        # its file is gone: it can be sent again
            rec.pop("seconds", None)
        rec.pop("achievements", None)                 # (Steam's internal names)
        rec.pop("hint", None)
        out.append({**rec, "have": have, "note": _note(rec),
                    "videos": [v for v in rec["videos"] if (SV.OUTPUT / f"{v}.mp4").exists()],
                    "job": job.to_dict(log_from=10 ** 9) if job and job.status != "done" else None})
    out.sort(key=lambda r: -r["added"])
    return {"recordings": out, "games": list(dict.fromkeys(r["game"] for r in out if r["game"])),
            "free": shutil.disk_usage(SV.ROOT).free}


def _key_time():
    return time.strftime("%y%m%d_%H%M%S")


def steam():
    """Steam's recordings now -> {items, found, note}. The pictures of those it deleted go."""
    with STEAM_LOCK:
        extra = S.load_settings()["gameplay"]["steam_folder"]
        items, found = steamrec.found(extra)
        STEAM["items"], ids = items, {r["id"] for r in items}
        for p in (SV.ROOT / "build" / "gameplay_thumbs").glob("*.jpg"):
            if p.stem not in ids:
                with contextlib.suppress(OSError):
                    p.unlink()
    return {"items": [{k: v for k, v in r.items() if k != "folder"} for r in items], "found": found,
            "note": NETWORK if steamrec.network(extra) else ""}


def _steam(sid, again=True):
    """The Steam recording with this id, None when there is none; again = look in Steam's folders first."""
    if again:
        steam()
    return next((r for r in STEAM["items"] if r["id"] == sid), None)


def picture(h, sid):
    one = _steam(sid, again=False) or _steam(sid)
    if not one:
        return h.fail("not found", 404)
    out = SV.ROOT / "build" / "gameplay_thumbs" / f"{one['id']}.jpg"
    with PICTURE:                                     # one at a time
        if not out.exists() and one["id"] not in BROKEN:
            try:
                out.parent.mkdir(parents=True, exist_ok=True)
                steamrec.still(one, out)
            except Exception as exc:
                BROKEN.add(one["id"])
                print(f"[gameplay] no picture of a Steam recording: {exc}")
    return h.send_file(out, cache=True)


def still(h, folder):
    """The recording at ?at= seconds, as seen, 960 wide; after its end the last picture."""
    rec = _read(folder)
    if not _whole(folder, rec):
        raise ValueError("this recording isn't all here yet")
    at = float(_query(h, "at") or 0)
    if not math.isfinite(at):
        raise ValueError("no such time")
    end, data = rec["seconds"], b""
    with PICTURE:                                     # one at a time
        for t in (at, end - 0.1, end - 1, end - 5, 0):      # (the picture can end before the sound does)
            if t <= at and not data:
                data = gameplay.awake.run(["ffmpeg", "-nostdin", "-v", "error", "-ss", f"{max(0, min(t, end)):.3f}", "-i", str(folder / rec["file"]),
                                           "-map", "0:V:0", "-frames:v", "1", "-vf", "scale=960:-2", "-f", "image2pipe", "-c:v", "mjpeg",
                                           "-q:v", "4", "-"], timeout=60, **gameplay.QUIET).stdout
    if not data:
        return h.fail("no picture there", 404)
    h.send_response(200)
    for k, v in (("Content-Type", "image/jpeg"), ("Content-Length", str(len(data))), ("Cache-Control", "no-store")):
        h.send_header(k, v)
    h.end_headers()
    h.wfile.write(data)


def _query(h, name):
    return parse_qs(urlparse(h.path).query).get(name, [""])[0]


def _game(text, most=80):
    """A typed game's name (or hint) as it is kept: one line."""
    if not isinstance(text, str):
        raise ValueError("the game's name and the hint have to be text")
    return "".join(c for c in " ".join(text.split()) if c.isprintable()).strip()[:most]


def places(game):
    return {"boxes": gamenames.boxes(game, SV.ROOT)[0], "usual": gamenames.known(game)[0]}


def mark(b):
    """The places the user drew. A recording without a game's name gets this one, or its next video wouldn't use them."""
    game = _game(b.get("game"))
    gamenames.save(game, b.get("boxes"), SV.ROOT)
    with MAKE:
        folder = _find(b.get("id"))
        if folder and not busy(folder.name) and (rec := _read(folder)) and not rec["game"]:       # (damaged = left alone)
            S.write_json(folder / "recording.json", {**rec, "game": game})
    return places(game)


def _whole(folder, rec):
    return bool(rec.get("seconds")) and _have(folder, rec) == rec["size"]


def pick(one, b):
    """A video of this Steam recording: from the copy that is here, or a new one when there is none or Steam's went on since."""
    with MAKE:
        mine = [(f.parent, rec) for f in recordings().glob("*/recording.json") if (rec := _read(f.parent)).get("steam") == one["id"]]
        for folder, rec in sorted(mine, key=lambda x: -x[1]["added"]):
            if not _whole(folder, rec):
                return make(folder, b, rec, one)
            if one["seconds"] < rec["listed"] + GROWN:
                return make(folder, b, rec)
        rid = f"steam_recording_{hashlib.sha1(f'{one["id"]}|{one["seconds"]}'.encode()).hexdigest()[:8]}"
        when = time.strftime("%Y-%m-%d %H:%M", time.localtime(one["at"]))
        return make(recordings() / rid, b, {"id": rid, "name": f"Steam recording {when}", "size": 0, "modified": one["at"],
                                            "added": int(time.time()), "file": "source.mkv", "game": one["game"], "steam": one["id"],
                                            "videos": []}, one)


def make(folder, b, rec, one=None):
    """The job for this recording. `one` = the Steam recording it has to be copied from first."""
    if not one and not _whole(folder, rec):
        raise ValueError("this recording isn't all here yet: choose the same file again and it goes on")
    game, length, sound = _game(b.get("game") or "") or rec["game"], b.get("length"), b.get("sound")
    have = [0] if one else [t["index"] for t in rec["tracks"]]
    tracks = b.get("tracks", have[:1])
    if length not in list(gameplay.LENGTHS) or sound not in ("on", "quiet", "off"):
        raise ValueError("pick a length and a sound from the lists")
    if not isinstance(tracks, list) or any(type(t) is not int or t not in have for t in tracks):
        raise ValueError("this recording doesn't have that sound track")
    active, hint = S.load_settings()["active_character"], _game(b.get("hint", ""), 300)
    host = {"character": b.get("character", active), **{k: b.get(k, usual[0]) for k, usual in HOST.items()}}      # (a page from before sends none)
    if host["character"] not in ["none", active, *S.character_ids()]:
        raise ValueError("this character doesn't exist any more: reload the page and pick another one")
    if any(host[k] not in known for k, known in HOST.items()):
        raise ValueError("pick the mode, side and size from the lists")
    with MAKE:
        if busy(folder.name):
            raise ValueError("a video of this recording is being made already")
        if not one and not (rec := _read(folder)):    # (read again: a job that just ended wrote in it)
            raise ValueError("this recording was removed")
        if one:
            steamrec.clear(folder / rec["file"])      # half a copy is started over: its room counts as free
            need_room(one["size"])
            rec.pop("seconds", None)
            rec = {**rec, "size": one["size"], "listed": one["seconds"], "silent": steamrec.silent(one)}
        taken = {j.result.get("video") for j in list(SV.JOBS.values())}
        name = SV.slug(game or Path(rec["name"]).stem)[:30].strip("_")
        while (key := f"gameplay_{name}_{_key_time()}") in taken:
            time.sleep(0.2)
        rec.pop("hint", None)
        if hint:                                      # of this one video; never in the command: that is logged
            rec["hint"] = {"key": key, "text": hint}
        S.write_json(folder / "recording.json", rec)
        job = SV.submit(SV.Job("gameplay", f"Gameplay: {game or rec['name']}", [
            sys.executable, "-u", str(SV.PIPE / "gameplay.py"), "make", folder.name, "--key", key, f"--game={game}", f"--length={length}",
            f"--sound={sound}", f"--tracks={','.join(map(str, tracks))}", *(f"--{k}={v}" for k, v in host.items())], result={"video": key, "recording": folder.name}))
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
        b = b if isinstance(b, dict) else {}
        if "steam" in b:
            one = _steam(b["steam"])
            return h.send_json(pick(one, b)) if one else h.fail(gameplay.GONE, 404)
        folder = _find(b.get("id"))
        if not folder:
            return h.fail("not found", 404)
        rec, one = _read(folder), None
        if rec.get("steam") and not _whole(folder, rec) and not (one := _steam(rec["steam"])):
            return h.fail(gameplay.GONE, 404)
        return h.send_json(make(folder, b, rec, one))
    if parts[1:] == ["boxes"] and method == "GET":
        return h.send_json(places(_game(_query(h, "game"))))
    if parts[1:] == ["boxes"] and method == "PUT":
        b = h.body_json()
        return h.send_json(mark(b if isinstance(b, dict) else {}))
    if len(parts) == 3 and parts[2] == "still" and method == "GET":
        folder = _find(parts[1])
        return still(h, folder) if folder else h.fail("not found", 404)
    if parts[1:] == ["steam"] and method == "GET":
        return h.send_json(steam())
    if len(parts) == 4 and parts[1] == "steam" and parts[3] == "picture" and method == "GET":
        return picture(h, parts[2])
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
