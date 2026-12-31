"""The 🔎 Logs page's API (pipeline/studiotrace.py writes the events):
GET /api/trace                     -> recent jobs (in memory + older ones from their trace files) and app days
GET /api/trace/job/<id>?after=N    -> that job's events from line N on (+ its live state when it's still known)
GET /api/trace/app/<YYYY-MM-DD>?after=N -> what the app itself did that day (the Create page's AI calls...)
GET /api/trace/<job|app>/<id>/copy -> {text} for Claude: how it ended, its steps, counts, and what went wrong in the studio's code (for_claude)
"""
import ast
import errno
import functools
import http.client
import json
import os
import re
from pathlib import Path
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


# ---- Copy for Claude. The text goes to somebody else, so nothing is copied because it looks harmless: only the studio's own
# sentences as they stand in its code (what was filled into them becomes "..."), its own files and lines, times and counts.
CODE = Path(__file__).resolve().parent.parent
FOLDERS = ("pipeline", "web")


def _filled(node):
    """An f-string as a pattern, None when hardly any of it is ours."""
    fixed = [v.value for v in node.values if isinstance(v, ast.Constant)]
    if len(re.sub(r"[^A-Za-z]", "", "".join(fixed))) < 6:
        return None
    return re.compile("".join(re.escape(v.value) if isinstance(v, ast.Constant) else "(.*?)" for v in node.values), re.S)


@functools.cache
def _own():
    """{"step": (sentences, patterns), "error": ...}: what progress.report / step are called with, and what is raised."""
    out = {k: (set(), []) for k in ("step", "error")}
    for f in (f for d in FOLDERS for f in (CODE / d).glob("*.py")):
        try:
            tree = ast.parse(f.read_text(encoding="utf-8-sig"))
        except (OSError, SyntaxError, ValueError):
            continue
        for n in ast.walk(tree):
            if isinstance(n, ast.Call) and getattr(n.func, "attr", getattr(n.func, "id", "")) in ("report", "step"):
                kind, parts = "step", n.args
            elif isinstance(n, ast.Raise) and isinstance(n.exc, ast.Call):
                kind, parts = "error", n.exc.args
            else:
                continue
            inside = set()
            for s in (x for part in parts for x in ast.walk(part)):
                if isinstance(s, ast.JoinedStr):
                    inside |= {id(x) for x in ast.walk(s)} - {id(s)}
                    if pattern := _filled(s):
                        out[kind][1].append(pattern)
                elif isinstance(s, ast.Constant) and isinstance(s.value, str) and id(s) not in inside and s.value.strip():
                    out[kind][0].add(s.value.strip())
    return out


def _known(text, kind):
    """The studio's own sentence, with "..." for what was filled in (plain numbers stay); None = not one of ours."""
    sentences, patterns = _own()[kind]
    text = text.strip()
    if text in sentences:
        return text
    for p in patterns:
        if m := p.fullmatch(text):
            out, at = "", 0
            for k, part in enumerate(m.groups(), 1):
                out += text[at:m.start(k)] + (part if re.fullmatch(r"\d{1,6}", part) else "...")
                at = m.end(k)
            return out + text[at:]
    return None


@functools.cache
def _words():
    """The words of the studio's own error sentences and of Windows' and HTTP's: any other word can be a name or a title."""
    sentences, patterns = _own()["error"]
    own = [*sentences, *(re.sub(r"\\(.)", r"\1", p.pattern) for p in patterns)]
    usual = [*(os.strerror(n) for n in errno.errorcode), *http.client.responses.values(), "HTTP Error Errno WinError", "CUDA GPU VRAM out of memory"]
    return {w.lower() for s in own + usual for w in re.findall(r"[A-Za-z]+(?:['’][a-z]+)?", s)}


def _masked(text):
    """Somebody else's sentence: only the words everybody's errors have, and short numbers."""
    text = re.sub(r"[\"“”„`][^\"“”„`]*(?:[\"“”„`]|$)|(?<!\w)['‘][^'’]*(?:['’](?!\w)|$)", " ... ", text)
    text = re.sub(r"\S*[\\/].*?(?=[:;,)] |$)", "...", text)      # (a folder can have spaces: up to the end of the clause)
    text = re.sub(r"(?i)\S*(?:key|token|secret|passw|author|bearer|cookie|login|user|account)\S*.*", "...", text, flags=re.S)
    words = []
    for w in text.split():
        bare = w.strip("()[].,:;!?")
        words.append(w if not bare or re.fullmatch(r"\d{1,6}", bare) or bare.lower() in _words() else "...")
    return re.sub(r"\.\.\.(?: \.\.\.)+", "...", " ".join(words))


ERROR = re.compile(r"(?:[A-Za-z_]\w*\.)*([A-Z][A-Za-z]{1,40}(?:Error|Exception|Exit|Interrupt|Expired|Warning))(?:: (.*))?", re.S)
KINDS = re.compile(r"[a-z_]{2,20}")


def _went_wrong(events):
    """The files and lines of the studio's own code in the tracebacks, and what was said at their end."""
    out = []
    for e in events:
        line = str(e.get("title") or "").strip()
        if m := re.match(r'File "([^"]*)", line (\d+)', line):
            own = re.search(r"[\\/](pipeline|web)[\\/]([a-z_0-9]+\.py)$", m[1])
            if own and (CODE / own[1] / own[2]).is_file():
                out.append(f"{own[1]}/{own[2]}, line {m[2]}")
        elif line.startswith("ERROR: "):
            out.append("Error: " + (_known(line[7:], "error") or _masked(line[7:])))
        elif m := ERROR.fullmatch(line):
            out.append(m[1] + (f": {_known(m[2], 'error') or _masked(m[2])}" if m[2] else ""))
    return [x for k, x in enumerate(out) if x not in out[:k]][-20:]


def for_claude(events, kind="", status=""):
    first = events[0]["t"] if events else 0
    last = next((e for e in reversed(events) if e.get("kind") == "job"), {})
    status = status or (last.get("data") or {}).get("status") or ""
    lines = ["Low Poly Studio" + (f", job: {kind if KINDS.fullmatch(kind) else '?'}" if kind else ", the app itself"),
             f"How it ended: {status if status in ('done', 'failed', 'stopped', 'running', 'queued') else 'not known'}, after {events[-1]['t'] - first if events else 0:.0f} s"]
    steps = [f"+{e['t'] - first:.0f} s  {_known(str(e.get('title') or ''), 'step') or '(a step)'}" for e in events if e.get("kind") == "step"][-40:]
    count = {}
    for e in events:
        if e.get("kind") in NAMES:
            count[e["kind"]] = count.get(e["kind"], 0) + 1
    wrong = _went_wrong(events)
    return "\n".join(lines + (["", "Steps:", *steps] if steps else []) + (["", "What happened: " + ", ".join(f"{n} {NAMES[k]}" for k, n in count.items())] if count else [])
                     + (["", "What went wrong:", *wrong] if wrong else []))


NAMES = {"ai": "AI calls", "image": "pictures", "voice": "voice lines", "blender": "Blender runs", "ffmpeg": "ffmpeg runs", "plan": "plans", "warn": "warnings", "error": "errors", "log": "log lines"}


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
