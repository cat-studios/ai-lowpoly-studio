"""The editor's 3D view (web/js/shot3d.js). Mounted by web/server.py under /api/shot3d, so behind the PIN like the videos.

    POST /api/shot3d  {id, shot, who}      -> {key, ready} + {job}: makes the read-out (pipeline/shot_export.py) unless it's there
    GET  /api/shot3d/<key>?who=<page>      -> {ready, stage, progress, waiting, paused, error}: also says "I'm still waiting"
    POST /api/shot3d/<key>/close  {who}    -> that page doesn't wait any more
    GET  /api/shot3d/<key>/shot.json | shot.bin

A job nobody waits for is stopped: at once when the view is closed, after GONE seconds when a page just isn't there any more.
"""
import contextlib
import re
import sys
import threading
import time
from urllib.parse import parse_qs, urlparse

import shot_export as X

import server as SV

GONE = 90                    # s: a phone's browser in the background asks only once a minute
KEY = re.compile(r"[0-9a-f]{20}")
WAITING, LOCK = {}, threading.Lock()          # key -> {"job": Job, "who": {page: when it last asked}}


def _open(job):
    return job.status in ("queued", "running")


def _ready(key):
    return X.usable(key)                 # (asked at every request: somebody in it may have turned out to be without clothes)


def _watch(key):
    """Stops the job of a shot nobody looks at any more."""
    while True:
        time.sleep(5)
        with LOCK:
            w = WAITING.get(key)
            if not w or not _open(w["job"]):
                return
            w["who"] = {p: t for p, t in w["who"].items() if time.time() - t < GONE}
            left = not w["who"]
        if left:
            return SV.stop_job(w["job"])


def start(p, shot, who):
    key = X.key_of(p, shot)
    if _ready(key):
        with contextlib.suppress(OSError):
            (X.folder() / key).touch()                      # (the ones opened longest ago go first)
        return {"key": key, "ready": True}
    with LOCK:
        w = WAITING.get(key)
        if not w or not _open(w["job"]):
            import videos_web
            job = SV.Job("shot3d", f"3D view: {videos_web.video_title(p.stem)}, shot {shot + 1}",
                         [sys.executable, "-u", str(SV.PIPE / "shot_export.py"), str(p), str(shot)],
                         around=contextlib.nullcontext)     # (never offered again after a restart: nobody waits then)
            w = WAITING[key] = {"job": SV.submit(job), "who": {}}
            threading.Thread(target=_watch, args=(key,), daemon=True).start()
        w["who"][who] = time.time()
        for old in [k for k, x in WAITING.items() if k != key and not _open(x["job"])][:-20]:
            del WAITING[old]
    return {"key": key, "ready": False, "job": w["job"].id}


def state(key, who):
    if _ready(key):
        return {"ready": True}
    with LOCK:
        w = WAITING.get(key)
        if w and who:
            w["who"][who] = time.time()
    if not w:
        return {"ready": False, "error": "The studio was restarted. Open the shot again."}
    d = w["job"].to_dict()
    out = {"ready": False, "job": d["id"], "stage": d["stage"], "progress": d["progress"], "place": d["place"], "paused": d["paused"] or d["held"]}
    if d["status"] == "failed":
        said = next((ln[6:] for ln in reversed(w["job"].log) if ln.startswith("SORRY ")), "The shot couldn't be built. Details shows why.")
        out["error"] = "It was stopped. Open the shot again when you like." if d["stopped"] else said
    elif d["status"] == "done":                 # the video was saved again while it was made: its name is another one now
        out["error"] = "The video changed while this was made. Open the shot again."
    return out


def close(key, who):
    with LOCK:
        w = WAITING.get(key)
        if not w:
            return
        w["who"].pop(who, None)
        left = not w["who"]
    if left and _open(w["job"]):
        SV.stop_job(w["job"])


def handle(h, method, parts):
    arg, sub = (parts + [None, None])[1:3]
    if method == "POST" and not arg:
        b = h.body_json()
        if not isinstance(b, dict) or type(b.get("shot")) is not int:
            raise ValueError("say which shot")
        p = SV.episode_path(b.get("id"))
        if not p.exists():
            return h.fail("Save the video first, then open the shot in 3D.", 404)
        try:
            return h.send_json(start(p, b["shot"], str(b.get("who") or "")[:40]))
        except X.Sorry as exc:
            return h.fail(str(exc), 409)
    if not KEY.fullmatch(arg or ""):
        return h.fail("not found", 404)
    if method == "GET" and not sub:
        return h.send_json(state(arg, (parse_qs(urlparse(h.path).query).get("who") or [""])[0][:40]))
    if method == "GET" and sub in ("shot.json", "shot.bin") and _ready(arg):
        return h.send_file(X.folder() / arg / sub)
    if method == "POST" and sub == "close":
        close(arg, str((h.body_json() or {}).get("who") or "")[:40])
        return h.send_json({"ok": True})
    return h.fail("not found", 404)
