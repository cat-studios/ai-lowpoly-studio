"""Settings -> Posting -> 📸 Instagram: the comment-keyword auto-reply (pipeline/igreply.py).

`loop()` runs in a thread of the server: every `instagram.reply_every` minutes, while `instagram.autoreply` is on and
a token is set, it reads the comments of recent posts and DMs everyone who commented their video's keyword.
API: GET /api/autoreply (state), GET /api/autoreply/check (is the token good?), POST /api/autoreply/run (now)."""
import threading
import time

import gaming
import igreply
import logs
import settings as S

LOCK = threading.Lock()          # the loop and "check now" never run at the same time (one DM per comment)
STATE = {"last": None}


def run(why="loop"):
    if not LOCK.acquire(blocking=False):
        return STATE["last"] or {"note": "already running"}
    try:
        lines = []
        try:
            r = igreply.run_once(log=lines.append, ai=not gaming.active())
        except (SystemExit, Exception) as exc:        # never let one bad answer stop the loop
            r = {"at": time.time(), "replied": 0, "errors": [f"{exc.__class__.__name__}: {str(exc)[:200]}"]}
        STATE["last"] = r
        for ln in lines:
            logs.event(f"INSTAGRAM {ln}")
        if r.get("replied") or r.get("errors"):
            logs.event(f"INSTAGRAM auto-reply ({why}): {r.get('replied', 0)} answered"
                       + (f", errors: {'; '.join(r['errors'][:3])}" if r.get("errors") else ""))
        return r
    finally:
        LOCK.release()


def loop():
    """Every minute: is it time to look at the comments again?"""
    last = 0.0
    while True:
        time.sleep(60)
        try:
            if igreply.creds()[0]:
                igreply.renew_token(log=lambda m: logs.event(f"INSTAGRAM {m}"))   # every RENEW_DAYS, quietly
            c = S.load_settings().get("instagram") or {}
            every = max(1, int(c.get("reply_every") or 3)) * 60
            if c.get("autoreply") and igreply.creds(c)[0] and time.time() - last >= every:
                last = time.time()
                run()
        except (SystemExit, Exception) as exc:
            logs.event(f"INSTAGRAM auto-reply error: {exc.__class__.__name__}: {str(exc)[:200]}")


def state():
    c = S.load_settings().get("instagram") or {}
    last = STATE["last"]
    if last is None:                                   # after a restart: the last run the store remembers
        runs = igreply.load().get("runs") or []
        last = runs[-1] if runs else None
    n = igreply.counts()
    return {"on": bool(c.get("autoreply")), "token": bool(igreply.creds(c)[0]),
            "videos": len(igreply.videos_with_cta()), "sent": sum(v["sent"] for v in n.values()),
            "asked": sum(v["asked"] for v in n.values()), "by_video": n, "last": last}


def handle(h, method, parts):
    arg = parts[0] if parts else None
    if method == "GET" and arg is None:
        return h.send_json(state())
    if method == "GET" and arg == "check":
        return h.send_json(igreply.check())
    if method == "POST" and arg == "renew":            # Settings: 🔁 Renew the token now
        st = igreply.renew_token(force=True, log=lambda m: logs.event(f"INSTAGRAM {m}"))
        return h.send_json({"ok": not st.get("error"), "error": st.get("error"), "expires": st.get("expires")})
    if method == "POST" and arg == "forget":           # someone asked for their data to be deleted (privacy policy)
        b = h.body_json()
        n = igreply.forget(b.get("user"))
        logs.event(f"INSTAGRAM deleted {n} record(s) of a person who asked")
        return h.send_json({"ok": True, "deleted": n})
    if method == "POST" and arg == "retry":            # 🔁 Retry failed DMs, then check at once
        n = igreply.retry_failed()
        logs.event(f"INSTAGRAM retrying {n} failed DM(s)")
        if n:
            run("retry")
        return h.send_json({**state(), "ok": True, "retried": n})
    if method == "POST" and arg == "run":
        run("by hand")
        return h.send_json(state())
    return h.send_json({"error": "unknown"}, 404)
