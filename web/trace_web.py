"""The 🔎 Logs page's API (pipeline/studiotrace.py writes the events):
GET /api/trace                     -> recent jobs (in memory + older ones from their trace files) and app days
GET /api/trace/job/<id>?after=N    -> that job's events from line N on (+ its live state when it's still known)
GET /api/trace/app/<YYYY-MM-DD>?after=N -> what the app itself did that day (the Create page's AI calls...)
GET /api/trace/<job|app>/<id>/copy -> {text}: the list's lines for Claude, without the user's folders, names and addresses
"""
import json
import os
import re
from urllib.parse import parse_qs, urlparse

import studiotrace as T

ID_RE = re.compile(r"[0-9a-f]{6,32}")
DAY_RE = re.compile(r"\d{4}-\d{2}-\d{2}")
MAX_LIST = 120


def _first_line(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.loads(f.readline() or "{}")
    except (OSError, ValueError):
        return {}


def _tail(path):
    """The file's last events."""
    try:
        with open(path, "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 4096))
            lines = f.read().decode("utf-8", "replace").strip().splitlines()
    except OSError:
        return []
    out = []
    for line in lines:
        try:
            out.append(json.loads(line))
        except ValueError:                             # (the first one is cut)
            pass
    return out


def _why(events):
    """What a failed job said last."""
    return next((e.get("title", "") for e in reversed(events) if e.get("kind") != "job"), "")


# what identifies the user, wherever it stands in a line
PATHS = re.compile(r"(?:(?<![A-Za-z])[A-Za-z]:|\\\\[^\\/\s]+|(?<![\w.:/])(?=/(?:home|Users|mnt|media|[a-z]/)))[\\/]+(?:[^\\/:*?\"<>|\r\n]+[\\/]+)*")
LINKS = re.compile(r"\b(?:https?|wss?|ftp)://(?!(?:localhost|127\.0\.0\.1)\b)[^\s\"'<>)\]]+", re.I)
MAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+|(?<!\w)@[\w.]{3,}")
IPS = re.compile(r"\b(?!127\.0\.0\.1\b)\d{1,3}(?:\.\d{1,3}){3}(?::\d+)?\b|(?<![\w:])(?=[0-9a-fA-F:]*::|(?:[0-9a-fA-F]+:){5})[0-9a-fA-F:]{6,}(?![\w:])")
NOBODY = {"user", "users", "admin", "administrator", "owner", "public", "home", "desktop", "studio", "true", "false", "root"}


def _own_words():
    """The PC's and the accounts' names, and every key and address from Settings."""
    import settings as S
    from pathlib import Path
    out = {Path.home().name, *(os.environ.get(k, "") for k in ("USERNAME", "USER", "COMPUTERNAME", "HOSTNAME"))}
    cfg = S.load_settings()
    for group, keys in S.RESET_KEEPS.items():
        g = cfg.get(group) or {}
        for v in (g.get(k) for k in (keys or g)):
            if isinstance(v, str):
                out |= {v, re.sub(r"^\w+://|[:/].*$", "", v)}
    return sorted((w for w in out if len(w) > 2 and w.lower() not in NOBODY and not w.startswith("127.") and w != "localhost"), key=len, reverse=True)


def clean(text, words=None):
    """The lines without the user's folders, names, addresses and keys."""
    for w in _own_words() if words is None else words:
        if not re.search(r"[\\/]", w):                  # (a folder: PATHS leaves its file's name)
            text = re.sub(rf"(?<![A-Za-z0-9]){re.escape(w)}(?![A-Za-z0-9])", "(hidden)", text, flags=re.I)
    text = LINKS.sub("(address)", text)
    text = PATHS.sub("", text)
    return IPS.sub("(address)", MAIL.sub("(hidden)", text))


PRIVATE = ("gameplay", "skit")                             # what a recording or a skit is about stays here
COPY_LINES = 60


def for_claude(events, kind="", status=""):
    """What the page's list shows, as text to paste: the steps and warnings, and the last lines. No prompts, no answers."""
    first = events[0]["t"] if events else 0
    kept = [e for e in events if e.get("kind") in ("step", "warn", "error")][-COPY_LINES // 2:]
    kept += [e for e in events[-COPY_LINES // 2:] if e not in kept]
    lines = ["Low Poly Studio: " + ", ".join(x for x in (f"job {kind}" if kind else "what the app did", status) if x)]
    for e in sorted(kept, key=lambda e: e.get("i", 0)):
        title = e.get("title", "")
        if e.get("kind") == "job" and kind.startswith(PRIVATE):
            title = title.split(":")[0]
        lines.append(f"+{e['t'] - first:.0f} s  {e.get('kind')}: {title}")
    return clean("\n".join(lines))


def _all(path):
    out, at = [], 0
    while True:
        ev, nxt = T.read(path, at)
        if not ev:
            return out
        out, at = out + ev, nxt


def job_list(jobs):
    out, seen = [], set()
    for j in sorted(jobs.values(), key=lambda j: j.created, reverse=True):
        p = T.path_for(job=j.id)
        status = "stopped" if j.stopped else j.status
        out.append({"id": j.id, "title": j.title, "kind": j.kind, "status": status, "why": j.log[-1] if status == "failed" and j.log else "", "started": j.started,
                    "ended": j.ended, "progress": j.progress, "stage": j.stage, "traced": p.exists()})
        seen.add(j.id)
    files = sorted((T.DIR / "jobs").glob("*.jsonl"), key=lambda p: p.stat().st_mtime, reverse=True)
    for p in files:
        if len(out) >= MAX_LIST:
            break
        if p.stem in seen:
            continue
        first, end = _first_line(p), _tail(p)
        last = end[-1] if end else {}
        title = re.sub(r"^Started: ", "", first.get("title", p.stem))
        status = ((last.get("data") or {}).get("status") if last.get("kind") == "job" else None) or "old"
        out.append({"id": p.stem, "title": title, "kind": (first.get("data") or {}).get("job_kind", ""),
                    "status": status, "why": _why(end) if status == "failed" else "", "started": first.get("t"), "ended": last.get("t"), "traced": True})
    return out[:MAX_LIST]


def days():
    return sorted((p.stem[4:] for p in T.DIR.glob("app-*.jsonl") if DAY_RE.fullmatch(p.stem[4:])), reverse=True)[:30]


def handle(h, method, parts, jobs):
    if method != "GET":
        return h.fail("read only", 405)
    q = parse_qs(urlparse(h.path).query)
    after = int((q.get("after") or ["0"])[0] or 0)
    if not parts:
        return h.send_json({"jobs": job_list(jobs), "days": days()})
    if parts[0] == "job" and len(parts) > 1 and ID_RE.fullmatch(parts[1]):
        j = jobs.get(parts[1])
        if parts[2:] == ["copy"]:
            ev = _all(T.path_for(job=parts[1]))
            kind = j.kind if j else ((ev[0].get("data") or {}).get("job_kind", "") if ev else "")
            return h.send_json({"text": for_claude(ev, kind or "?", ("stopped" if j.stopped else j.status) if j else "")})
        ev, nxt = T.read(T.path_for(job=parts[1]), after)
        if j and j.status == "failed":
            j.seen = True
        live = {k: v for k, v in j.to_dict(log_from=len(j.log)).items() if k not in ("log", "result")} if j else None
        return h.send_json({"events": ev, "next": nxt, "job": live})
    if parts[0] == "app" and len(parts) > 1 and DAY_RE.fullmatch(parts[1]):
        if parts[2:] == ["copy"]:
            return h.send_json({"text": for_claude(_all(T.path_for(day=parts[1])))})
        ev, nxt = T.read(T.path_for(day=parts[1]), after)
        return h.send_json({"events": ev, "next": nxt})
    return h.fail("not found", 404)
