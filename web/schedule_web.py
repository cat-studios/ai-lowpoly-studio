"""📅 The post calendar's API and its clock (pipeline/schedule.py).

GET    /api/schedule?year=&month=      the month's posts (scheduled + posted) + platforms + the next free slot
GET    /api/schedule/slot?platform=    the next free time slot
GET    /api/schedule/video/<key>       that video's waiting posts (the Videos card chip)
POST   /api/schedule                   {video, platform, at (unix s, empty = next slot), spec}
PUT    /api/schedule/<id>              {at} move it, and/or {spec} change caption etc.
POST   /api/schedule/<id>/now          post it now
DELETE /api/schedule/<id>              cancel (kept, greyed)
`loop()` runs in a server thread: every 30 s schedule.tick starts posting jobs whose time came.
"""
import time
from urllib.parse import parse_qs, urlparse

import schedule

import server as SV


def _start(item):
    p = schedule.PLATFORMS[item["platform"]]
    job = SV.submit(SV.Job(p["kind"], f"📅 {p['label']} (scheduled): {item['video']}", schedule.command(item)))
    return job.id


def _state(jid):
    job = SV.JOBS.get(jid or "")
    if not job:
        return "gone"
    return job.status if job.status in ("done", "failed") else None


def loop():
    time.sleep(20)
    while True:
        try:
            schedule.tick(_start, _state)
        except Exception as exc:
            print(f"[schedule] {exc}")
        time.sleep(30)


def handle(h, method, parts):
    arg = parts[0] if parts else ""
    q = {k: v[0] for k, v in parse_qs(urlparse(h.path).query).items()}
    if method == "GET" and not arg:
        now = time.localtime()
        y, m = int(q.get("year") or now.tm_year), int(q.get("month") or now.tm_mon)
        c = schedule.cfg()
        return h.send_json({"items": schedule.month(y, m), "year": y, "month": m,
                            "platforms": schedule.PLATFORMS, "next": schedule.next_slot(),
                            "times": [f"{a:02d}:{b:02d}" for a, b in c["times"]], "days": c["days"],
                            "upcoming": [i for i in schedule.items(active_only=True)][:30]})
    if method == "GET" and arg == "slot":
        return h.send_json({"at": schedule.next_slot(q.get("platform") or "instagram")})
    if method == "GET" and arg == "video" and len(parts) > 1:
        return h.send_json({"items": schedule.items(video=parts[1], active_only=True)})
    if method == "POST" and not arg:
        b = h.body_json()
        item = schedule.add(str(b.get("video") or ""), str(b.get("platform") or "instagram"), b.get("at"),
                            b.get("spec") or {})
        return h.send_json({"ok": True, "item": item})
    if method == "POST" and len(parts) == 2 and parts[1] == "now":
        item = schedule.move(arg, time.time())
        schedule.tick(_start, _state)
        return h.send_json({"ok": True, "item": item})
    if method == "PUT" and arg:
        b = h.body_json()
        item = None
        if b.get("spec"):
            item = schedule.update(arg, b["spec"])
        if b.get("at"):
            item = schedule.move(arg, b["at"])
        return h.send_json({"ok": True, "item": item})
    if method == "DELETE" and arg:
        return h.send_json({"ok": True, "item": schedule.cancel(arg)})
    return h.send_json({"error": "unknown"}, 404)
