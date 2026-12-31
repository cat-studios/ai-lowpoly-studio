"""
The status panel (the dot in the top bar): GET /api/status -> {"level": ok|warn|bad, "checks": [...]}.
Every check is {name, level, detail, fix?, go?}; they run in parallel with short timeouts, so a server that is off answers in a few
seconds instead of hanging the panel. `go` = the part of Settings to open ("jobs" = the job panel).
Only what the user needs for making or posting a video, and has switched on, is warn or bad. "note" = worth knowing, but something
else does the work or it can wait: the dot stays green.
"""
import concurrent.futures as cf
import functools
import os
import shutil
import time
from pathlib import Path


def _check(name, fn):
    try:
        level, detail, fix, go = (*fn(), "", "")[:4]
    except Exception as exc:
        level, detail, fix, go = "bad", f"{exc.__class__.__name__}: {str(exc)[:120]}", "", ""
    return {"name": name, "level": level, "detail": detail, **({"fix": fix} if fix else {}), **({"go": go} if go else {})}


def checks(root, jobs):
    import comfy
    import llm
    import settings as S
    cfg = S.load_settings()
    o = cfg["ollama"]
    root = Path(root)

    a, orc = cfg.get("ai") or {}, cfg.get("openrouter") or {}

    def models(url):
        try:
            return [m["name"] for m in llm.list_models(url)]
        except Exception:
            return None

    big = "" if a.get("local") is False or o.get("big_server") is False else (o.get("design_url") or "").strip()

    def big_ok():
        names, want = models(big) if big else None, (o.get("design_model") or "").strip()
        return bool(names) and (not want or want in names)

    @functools.cache
    def cloud_says():
        """(what is wrong with the cloud AI, how to fix it), or ("", what it spent)."""
        import cloud_web
        r = cloud_web.check(str(orc.get("key") or "").strip())
        if not r["ok"]:
            return f"The cloud AI doesn't answer: {r['error']}", "Check your OpenRouter key."
        if not any(orc.get(k) and llm.cloud_model(k, orc) for k in ("text", "vision", "design")):
            return "The cloud AI is on, but no model is picked.", "Pick one."
        if r.get("left") is not None and r["left"] <= 0.05:
            return "The cloud AI has no credit left.", "Top up on openrouter.ai."
        t = cloud_web.today(orc)
        spent = f"${t['spent']:.2f} today" + (f" of ${t['limit']:.2f}" if t["limit"] else "")
        if t["capped"]:
            return f"The cloud AI reached your limit for today ({spent}).", "It goes on at midnight, or raise the limit."
        return "", spent

    def pc_writes():
        names = models(o["url"]) if a.get("local") is not False else None
        return bool(names) and has(names, o["model"])

    def big_writes():
        return o.get("design_scope") == "text" and big_ok()

    def cloud_writes():
        return bool(a.get("cloud") and orc.get("text") and llm.cloud_model("text", orc)) and not cloud_says()[0]

    def has(names, m):
        have = {n.lower() for n in names}
        return not m or m.lower() in have or f"{m.lower()}:latest" in have

    def no_ai(detail, fix, go, *others):
        """An AI that is switched on doesn't work: only a problem when none of the others can really write."""
        return ("note", detail + " Another AI does its work.", fix, go) if any(f() for f in others) else ("warn", "New scripts can't be written. " + detail, fix, go)

    def local_ollama():
        if a.get("local") is False:
            return "ok", "Switched off"
        names = models(o["url"])
        if names is None:
            return no_ai("The AI on this PC (Ollama) isn't running.", "Start Ollama.", "ai", big_writes, cloud_writes)
        if not has(names, o["model"]):
            return no_ai(f"The AI on this PC has no model called {o['model']}.", "Pick one it has.", "ai", big_writes, cloud_writes)
        if not has(names, o.get("vision_model")):
            return "note", f"Pictures aren't checked: the AI on this PC has no model called {o['vision_model']}.", "Pick one it has.", "ai"
        return "ok", "Running"

    def cloud():
        if not a.get("cloud"):
            return "ok", "Switched off"
        wrong, more = cloud_says()
        return no_ai(wrong, more, "cloud", pc_writes, big_writes) if wrong else ("ok", f"Connected, {more}")

    def big_server():
        if not big:
            return "ok", "Not used"
        if big_ok():
            return "ok", "Running"
        want = (o.get("design_model") or "").strip()
        said = ("The big AI server doesn't answer.", "", "ai") if models(big) is None else (f"The big AI server has no model called {want}." if want else "The big AI server has no model.", "Pick one it has.", "ai")
        return no_ai(*said, pc_writes, cloud_writes) if o.get("design_scope") == "text" else ("note", *said)

    def comfyui():
        mode = cfg["comfy"].get("mode", "auto")
        if mode == "off":
            return "ok", "Switched off"
        if comfy.status(cfg["comfy"].get("url", ""), max_age=0).get("ok"):
            return "ok", "Running"
        return ("warn", "New places can't be made: they always need ComfyUI, and it isn't running.", "Start ComfyUI.", "comfy") if mode == "required" else \
            ("note", "New pictures and music can't be made: ComfyUI isn't running. Videos work without them.", "Start ComfyUI when you want them.", "comfy")

    def blender():
        import run_episode as R
        return ("ok", "Ready") if Path(os.environ.get("BLENDER", R.BLENDER_DEFAULT)).exists() else \
            ("bad", "No video can be made: Blender isn't on this PC.", "Install Blender 5.3.")

    def ffmpeg():
        return ("ok", "Ready") if shutil.which("ffmpeg") else \
            ("bad", "No video can be made: ffmpeg isn't on this PC.", "Install ffmpeg (a full build with libass).")

    def voice():
        if (root / "tools" / "voice-venv" / "Scripts" / "python.exe").exists():
            return "ok", "Ready"
        own = S.layered_voice(cfg.get("voice"), S.load_character(cfg.get("active_character")).get("voice")).get("engine") == "local"
        return ("warn", "Your cloned voice can't speak: its tools aren't installed. Videos get a plain voice.", "README, Installing on a new PC.", "voice") if own else \
            ("ok", "Not installed, and your voice doesn't need it")

    def disk():
        free = shutil.disk_usage(root).free / 1e9
        if free >= 20:
            return "ok", f"{free:.0f} GB free"
        return "bad" if free < 5 else "warn", f"The disk is almost full: {free:.0f} GB left.", "Free up some space.", "maintenance"

    def queue():
        """A video or a post that didn't work counts until a newer try of it worked or you opened it; anything else is only worth knowing."""
        import schedule
        done, old = list(jobs.values()), time.time() - 86400
        what = lambda j: (j.kind, j.cmd[3] if (j.kind == "render" or j.kind in schedule.PLATFORMS) and len(j.cmd) > 3 else j.title.removesuffix(" (resumed)"))      # noqa: E731
        good = {what(j): max((x.ended or 0) for x in done if x.status == "done" and what(x) == what(j)) for j in done if j.status == "done"}
        bad = [j for j in done if j.status == "failed" and not j.stopped and not j.seen and (j.ended or 0) > good.get(what(j), 0)]
        made = {what(j): j for j in bad if j.kind in ("render", "gameplay", "skit", *schedule.PLATFORMS)}
        if made:
            return "warn", "A video or a post didn't work." if len(made) == 1 else f"{len(made)} videos or posts didn't work.", "Open it to see why.", "jobs"
        n = sum((j.ended or 0) > old for j in bad)
        return ("note", "One thing didn't work today." if n == 1 else f"{n} things didn't work today.", "", "jobs") if n else ("ok", "Nothing needs you")

    def ideas_db():
        import ideas
        db = ideas.load()
        if not db.get("fetched"):
            return "ok", "None fetched yet"
        return "ok", f"{len(db['ideas'])}, updated {(time.time() - db['fetched']) / 3600:.0f} h ago"

    def page_errors():
        log = root / "logs" / f"server-{time.strftime('%Y-%m-%d')}.log"
        n = log.read_text(encoding="utf-8", errors="replace").count("PAGE ERROR") if log.exists() else 0
        return ("note", f"This app had {'an error' if n == 1 else f'{n} errors'} today.", "Tell Claude. They are in today's server log.") if n else ("ok", "No errors today")

    def instagram():
        import igreply
        token = igreply.creds()[0]
        if not token:
            return "ok", "Not set up"
        st = igreply.token_state(token)
        warn = igreply.token_warning(st)
        if warn:
            return "bad" if "has run out" in warn else "warn", warn.split(" - ")[0].rstrip(".") + ".", "Renew it.", "instagram"
        exp = st.get("expires")
        return "ok", ("Connected until " + time.strftime("%Y-%m-%d", time.localtime(exp)) if exp and not st.get("never") else "Connected")

    items = [("AI on this PC (Ollama)", local_ollama), ("Big AI server", big_server), ("Cloud AI (OpenRouter)", cloud), ("Pictures and music (ComfyUI)", comfyui),
             ("Blender", blender), ("ffmpeg", ffmpeg), ("Cloned voice", voice), ("Disk space", disk),
             ("Jobs", queue), ("Instagram", instagram), ("Ideas", ideas_db), ("This app", page_errors)]
    with cf.ThreadPoolExecutor(len(items)) as ex:
        out = list(ex.map(lambda it: _check(*it), items))
    order = ("ok", "warn", "bad")
    return {"level": max((c["level"] for c in out if c["level"] in order), key=order.index, default="ok"), "checks": out, "time": time.time()}


def handle(h, method, parts, *, root, jobs):
    if method == "GET":
        return h.send_json(checks(root, jobs))
    return h.fail("not found", 404)
