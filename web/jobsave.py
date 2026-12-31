"""🔁 Jobs that a restart (a reboot, a crash, the app's Restart) stopped: offered again, never re-run on their own.

The user's choice (2026-12-06, "Ask me first"): while the studio runs, `save()` keeps every waiting / running job
(kind, title, command, result, place) in `build/jobs_open.json` whenever the line changes. When the server starts,
`recover()` moves whatever was still open into `build/jobs_interrupted.json` (kept until you answer, also over
another restart) and the web app asks: Go on with these (the ticked ones) / Not now / Forget them.

`ASK_FIRST` kinds start unticked: posting (a half-sent post may already be live), Postiz drafts, batches / series /
idle rounds (they queue their own renders - re-running one makes the videos again). A render that resumes keeps
the frames it already rendered (run_episode: `build/<name>/partial.key`).
A job whose old process is somehow still alive (`alive`: the same pid, still a Python) is stopped before it
starts again, so two never render into the same folder.
"""
import json
import subprocess
import threading
import time
from pathlib import Path

import settings as S

ROOT = Path(__file__).resolve().parent.parent
OPEN = ROOT / "build" / "jobs_open.json"
INTERRUPTED = ROOT / "build" / "jobs_interrupted.json"
ASK_FIRST = {"instagram", "facebook", "youtube", "tiktok", "postiz", "batch"}
_LOCK = threading.Lock()
_READY = {"on": False}                # nothing is saved before recover() has read the last run's file


def entry(job, place=None):
    return {"id": job.id, "kind": job.kind, "title": job.title, "cmd": [str(c) for c in job.cmd],
            "result": job.result or {}, "status": job.status, "created": job.created, "started": job.started,
            "progress": job.progress, "stage": job.stage, "place": place,
            "pid": job.proc.pid if getattr(job, "proc", None) is not None else None}


def save(jobs, lanes):
    """The open jobs right now: running first, then each lane's line in order."""
    if not _READY["on"]:
        return
    out = [entry(j) for j in jobs if j.status == "running"]
    for lane in lanes.values():
        out += [entry(j, i + 1) for i, j in enumerate(lane) if j.status == "queued"]
    with _LOCK:
        try:
            OPEN.parent.mkdir(parents=True, exist_ok=True)
            S.write_json(OPEN, {"saved": time.time(), "jobs": out})
        except Exception as exc:
            print(f"[jobs] couldn't save the open jobs: {exc}")


def _read(p):
    try:
        return json.loads(p.read_text(encoding="utf-8")).get("jobs") or []
    except Exception:
        return []


def recover():
    """Server start: the last run's open jobs -> the interrupted list (added to any not answered yet). -> count."""
    with _LOCK:
        was = _read(OPEN)
        old = _read(INTERRUPTED)
        seen = {j["id"] for j in old}
        now = time.time()
        for j in was:
            if j["id"] not in seen:
                j["stopped_at"] = now
                old.append(j)
        if was or not INTERRUPTED.exists():
            INTERRUPTED.parent.mkdir(parents=True, exist_ok=True)
            S.write_json(INTERRUPTED, {"jobs": old})
        S.write_json(OPEN, {"saved": now, "jobs": []})
        _READY["on"] = True
    return len(old)


def _care(j):
    """What to know before it goes on again ("" = nothing)."""
    kind, ran = j.get("kind"), j.get("status") == "running"
    if kind == "postiz":
        return "Look in Postiz first: some drafts may be there already." if ran else "It makes drafts in Postiz."
    if kind == "batch":
        return "It starts from the beginning, so videos it already made are made again." if ran else ""
    if kind in ASK_FIRST:
        return "It was being posted, so it may already be there." if ran else "It goes out straight away when you go on."
    return ""


def interrupted():
    out = []
    for j in _read(INTERRUPTED):
        out.append({**{k: j.get(k) for k in ("id", "kind", "title", "status", "progress", "stage", "stopped_at",
                                              "created")}, "tick": j.get("kind") not in ASK_FIRST, "why": _care(j),
                    "look": j.get("status") == "running" and j.get("kind") in ASK_FIRST - {"postiz", "batch"}})
    return out


def take(ids=None):
    """Remove these (None = all) from the interrupted list -> the removed entries."""
    with _LOCK:
        jobs = _read(INTERRUPTED)
        pick = [j for j in jobs if ids is None or j["id"] in ids]
        S.write_json(INTERRUPTED, {"jobs": [j for j in jobs if j not in pick]})
    return pick


def alive(pid):
    """Is the old job's process still running (the same pid and still a Python)?"""
    if not pid:
        return False
    try:
        r = subprocess.run(["tasklist", "/FI", f"PID eq {int(pid)}", "/FO", "CSV", "/NH"], capture_output=True,
                           text=True, timeout=10, creationflags=0x08000000)
        return "python" in r.stdout.lower()
    except Exception:
        return False


def kill_old(pid):
    subprocess.run(["taskkill", "/PID", str(int(pid)), "/T", "/F"], capture_output=True, creationflags=0x08000000)
