"""📅 The post calendar's API and its clock (pipeline/schedule.py).

GET    /api/schedule?year=&month=      the month's posts (scheduled + posted), what didn't go out (wrong), platforms, the next free slot
GET    /api/schedule/slot?platform=a,b the next free time slot, free for all of them
GET    /api/schedule/video/<key>       all of that video's posts (the Videos page opens one that didn't go out)
POST   /api/schedule                   {video, platform, at (unix s, empty = next slot), spec, again?}; refused as claim() says
PUT    /api/schedule/<id>              {at} move it, and/or {spec} change caption etc.
POST   /api/schedule/<id>/now          post it now; refused when it may be there, was posted there since, or is on its way
POST   /api/schedule/answer            {video, platform, there, at}: you looked at a post without a clear answer (at = its maybe_at) -> {waits}
DELETE /api/schedule/<id>              cancel (kept, greyed)
POST   /api/schedule/<id>/delete       take it off the calendar altogether
POST   /api/schedule/<id>/restore      ↩ Undo of that
GET    /api/schedule/postall?video=    🚀 Post everywhere: which platforms would go now and why the others wouldn't
POST   /api/schedule/postall           {video, at?} post it now (or schedule it at `at`) to every platform that's
                                        ready (Instagram, Facebook, YouTube)
`loop()` runs in a server thread: every 30 s schedule.tick starts posting jobs whose time came.
"""
import threading
import time
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import schedule

import server as SV


def _start(item):
    import videos_web
    p = schedule.PLATFORMS[item["platform"]]
    job = SV.submit(SV.Job(p["kind"], f"📅 {p['label']} (scheduled): {videos_web.video_title(item['video'])}", schedule.command(item)))
    return job.id


def _state(jid):
    job = SV.JOBS.get(jid or "")
    if not job:
        return "gone"
    return job.status if job.status in ("done", "failed") else None


def after_render(path, key):
    """A finished render of an episode marked `to_calendar` (idle auto-make / the weekly plan with Settings ->
    calendar on): its post goes on the calendar at the next free time slot, with the AI's caption and your posting
    defaults - you can still change or cancel it on the 📅 Calendar page. Runs in its own thread (the caption is an
    AI call; the render lane goes on)."""
    threading.Thread(target=_after_render, args=(path, key), daemon=True).start()


def _after_render(path, key):
    import json
    import logs
    try:
        ep = json.loads(Path(path).read_text(encoding="utf-8-sig"))
        plats = [p for p in str(ep.get("to_calendar") or "").split(",") if p in schedule.PLATFORMS]
        plats = [p for p in plats if not schedule.items(video=key, platform=p) and not _posted(key, p) and not schedule.taken_off(key, p)]
        if not plats:
            return                                       # already on the calendar / posted / taken off by you: a re-render adds nothing
        skip_warn = ep.get("calendar_skip_warn", True)
        check = SV.OUTPUT / f"{key}_check.json"
        if skip_warn and check.exists():
            warns = [i for i in json.loads(check.read_text(encoding="utf-8")).get("issues") or [] if i.get("level") == "warn"]
            if warns:
                logs.event(f"CALENDAR {key}: not scheduled - the check after the render found {len(warns)} problem(s) "
                           f"({warns[0].get('what', '')[:80]}); look at it on the Videos page")
                return
        for platform in plats:
            spec = spec_for(key, platform)
            item = schedule.add(key, platform, None, spec)
            logs.event(f"CALENDAR {key}: on the {platform} calendar for "
                       + time.strftime("%Y-%m-%d %H:%M", time.localtime(item["at"])))
    except Exception as exc:
        try:
            import logs
            logs.event(f"CALENDAR {key}: couldn't put it on the calendar ({exc.__class__.__name__}: {str(exc)[:160]})")
        except Exception:
            pass


def _posted(key, platform="instagram"):
    return (schedule.posted_records(platform).get(key) or [None])[-1]


def spec_for(key, platform):
    """What the post says: the AI's caption + first comment and your posting defaults (as the 📸 Instagram /
    📘 Facebook box)."""
    if platform == "tiktok":
        import ttpost
        try:
            cap = ttpost.caption(key, log=lambda *a: None)
        except Exception:
            cap = {"caption": ""}
        return {"caption": cap.get("caption") or "", "auto": True}
    if platform == "youtube":
        import ytpost
        d = ytpost.defaults()
        try:
            cap = ytpost.caption(key, log=lambda *a: None)
        except Exception:
            cap = {"title": "", "caption": "", "tags": [], "comment": "", "discord": ""}
        dc = (cap.get("discord") or "New video: **{title}**") if ytpost.discord_on() else ""
        return {"title": cap.get("title") or "", "caption": cap.get("caption") or "", "tags": cap.get("tags") or [],
                "comment": cap.get("comment") if d["first_comment"] else "", "discord": dc, "privacy": d["privacy"],
                "made_for_kids": d["made_for_kids"], "category": d["category"], "cover": d["cover"], "auto": True}
    if platform == "facebook":
        import fbpost
        d = fbpost.defaults()
        try:
            cap = fbpost.caption(key, log=lambda *a: None)
        except Exception:
            cap = {"caption": "", "title": "", "comment": ""}
        return {"caption": cap.get("caption") or "", "title": cap.get("title") or "",
                "comment": cap.get("comment") if d["first_comment"] else "", "cover": d["cover"], "as": d["as"],
                "auto": True}
    import igpost
    d = igpost.defaults(key)
    try:
        cap = igpost.caption(key, log=lambda *a: None)
    except Exception:
        cap = {"caption": "", "comment": ""}
    return {"caption": cap.get("caption") or "", "comment": cap.get("comment") if d["first_comment"] else "",
            "trial": d["trial"], "graduation": d["graduation"], "share_to_feed": d["share_to_feed"],
            "cover": d["cover"], "music": d["music"], "auto": True}


POST_ALL = ("instagram", "facebook", "youtube")    # 🚀 Post everywhere: never TikTok (only drafts there - the user, 2026-12-07)
POST_TO = POST_ALL + ("tiktok",)                   # the 📤 Post popup: TikTok only when you tick it (a draft in your inbox)


def _not_ready(platform):
    """Why this platform can't post now ("" = it can)."""
    try:
        if platform == "instagram":
            import igreply
            import zipline
            token, uid = igreply.creds()
            if not token or not uid:
                return "not set up (Settings -> Posting -> 📸 Instagram)"
            if token.startswith("IG") and not zipline.configured():
                return "needs Zipline (Settings -> Posting -> 🔗 Zipline)"
            return ""
        if platform == "facebook":
            import fbpost
            return "" if fbpost.ready() else "not set up (Settings -> Posting -> 📘 Facebook)"
        if platform == "youtube":
            import ytpost
            return "" if ytpost.configured() else "not connected (Settings -> Posting -> ▶ YouTube)"
        if platform == "tiktok":
            import ttpost
            return "" if ttpost.configured() else "not connected (Settings -> Posting -> 🎵 TikTok)"
    except Exception as exc:
        return f"can't check ({exc.__class__.__name__})"
    return "the studio can't post there"


def _job_for(key, platform):
    """A posting job of this video for that platform that's waiting or running (its own Post box's too)."""
    kind = schedule.PLATFORMS[platform]["kind"]
    return any(j.kind == kind and j.status in ("queued", "running") and len(j.cmd) > 3 and j.cmd[3] == key
               for j in list(SV.JOBS.values()))


def post_all_plan(key, platforms=POST_ALL):
    """{platform: {"go": bool, "why": str, "item": waiting calendar item id or None}} for 🚀 Post everywhere / 📤 Post."""
    out = {}
    for p in platforms:
        waiting = [i for i in schedule.items(video=key, platform=p, active_only=True)]
        posting = [i for i in waiting if i.get("status") == "posting"]
        why = _not_ready(p)
        if not why and (posting or _job_for(key, p)):
            why = "being posted right now"
        elif not why and (rec := _posted(key, p)):
            why = schedule.maybe(p) if rec.get("maybe") else "already posted"
        elif not why and waiting and waiting[0]["spec"].get("direct"):      # yours for its own time: never moved from here
            why = "a direct post is waiting on the 📅 Calendar"
        out[p] = {"go": not why, "why": why,
                  "item": waiting[0]["id"] if waiting and not posting else None}
    return out


PREPARING = set()               # videos whose captions are being written: a second press would post them twice
_PREP_LOCK = threading.Lock()     # held too while a post is put back or a direct TikTok post starts: neither may miss the other


def post_all(key, at=None, trial=False, platforms=None, log=print):
    """Posts it everywhere that's ready, now (`at` None) or at that time (unix s - every platform the same time): a
    post already waiting on the calendar moves to it with its own caption, else a new calendar entry with the AI's
    caption and your defaults (as the auto-made ones). Runs in a thread (each caption is an AI call); posting now
    starts the jobs at once after that, a later time is the calendar's clock's job. A new Instagram post is a trial
    reel only when `trial` is ticked (unticked by default - the user, 2026-12-08), whatever Settings say. A second
    press for the same video is refused until the first one is on the calendar."""
    with _PREP_LOCK:
        if key in PREPARING:
            raise ValueError("this video is already being prepared for posting - give it a minute")
        PREPARING.add(key)
    try:
        plan, run = _post_all(key, at, trial, platforms)

        def work():
            try:
                run()
            finally:
                PREPARING.discard(key)
        threading.Thread(target=work, daemon=True).start()
    except BaseException:
        PREPARING.discard(key)
        raise
    return plan


def _busy():
    """{(video, platform)} a job is posting or waits to post."""
    kinds = {v["kind"]: k for k, v in schedule.PLATFORMS.items()}
    return {(j.cmd[3], kinds[j.kind]) for j in list(SV.JOBS.values()) if j.kind in kinds and j.status in ("queued", "running") and len(j.cmd) > 3}


def _free(video, platform):
    """Under _PREP_LOCK."""
    if video in PREPARING or _job_for(video, platform):
        raise ValueError("This video is being posted there right now. Wait until that is done.")


def claim(video, platform, again=False):
    """Under _PREP_LOCK, before a post box posts or schedules: an old page, or one whose answer got lost, must not make a second post.
    `again` = the page asked "post it again?" and it was a yes."""
    _free(video, platform)
    name = schedule.PLATFORMS[platform]["label"]
    if schedule.items(platform, video, active_only=True):
        raise ValueError(f"This video is on the Calendar for {name} already. Change it there.")
    rec = _posted(video, platform)
    if rec and not again:
        raise ValueError(f"It may already be on {name}. Look there first." if rec.get("maybe") else f"This video was posted on {name} meanwhile.")


def post_job(kind, title, video, script, name, spec):
    """Under _PREP_LOCK: a post box's own post, as a job; the calendar keeps how it ends."""
    import json
    import sys
    f = SV.ROOT / "build" / f"{name}_{video}.json"
    f.parent.mkdir(exist_ok=True)
    f.write_text(json.dumps(spec), encoding="utf-8")
    at = time.time()                                           # (before it starts: what it records is newer)
    job = SV.submit(SV.Job(kind, title, [sys.executable, "-u", str(SV.PIPE / script), video, "--spec", str(f)]))
    try:
        schedule.sending(video, kind, spec, job.id, at)
    except (OSError, ValueError) as exc:                       # (it is on its way already)
        print(f"[schedule] {exc}")
    return job


def settle():
    schedule.settle(_state)


def post_now(iid):
    """Post now / Try again. The page may be old (a retry in the job panel, another window), so it's decided here."""
    with _PREP_LOCK:
        item = schedule._find(schedule.load(), iid)
        _free(item["video"], item["platform"])
        if why := schedule.why_not(iid, now=True):
            raise ValueError(why)
        item = schedule.move(iid, time.time())
        schedule.tick(_start, _state)
    return item


def pick_time(iid, at):
    """Another time. One that failed or was missed may be there by now, also when the page doesn't know it yet."""
    with _PREP_LOCK:
        item = schedule._find(schedule.load(), iid)
        gone = item["status"] in ("failed", "missed")
        if gone:
            _free(item["video"], item["platform"])
        if why := schedule.why_not(iid, now=gone):
            raise ValueError(why)
        return schedule.move(iid, at)


def answer(video, platform, there, at=None):
    if platform not in schedule.PLATFORMS:
        raise ValueError("no such platform")
    with _PREP_LOCK:
        _free(video, platform)
        return schedule.answer(video, platform, there, at)


def put_back(iid):
    """↩ Undo of a deleted post, but not while the same video is on its way there from the Videos page: it would go out twice."""
    with _PREP_LOCK:
        old = schedule.deleted(iid)
        if old and (old["video"] in PREPARING or _job_for(old["video"], old["platform"])):
            raise ValueError("this video is being posted there right now - press Undo again when that's done")
        return schedule.put_back(iid)


def _post_all(key, at, trial, platforms):
    """-> (the plan, what the thread does)"""
    if not (SV.OUTPUT / f"{key}.mp4").exists() or "/" in key or "\\" in key:
        raise ValueError("no such video")
    at = float(at) if at else None
    if at is not None and at < time.time() - 60:
        raise ValueError("that time has already passed")
    plan = post_all_plan(key, [p for p in POST_TO if p in platforms] if platforms else POST_ALL)
    go = [p for p, v in plan.items() if v["go"]]
    if not go:
        raise ValueError("nowhere to post it: " + "; ".join(f"{p} {v['why']}" for p, v in plan.items()))

    def run():
        import logs
        when = "now" if at is None else time.strftime("%Y-%m-%d %H:%M", time.localtime(at))
        for p in go:
            try:
                if plan[p]["item"]:
                    schedule.move(plan[p]["item"], at or time.time())
                else:
                    spec = dict(spec_for(key, p), everywhere=True)
                    if p == "instagram":
                        spec["trial"] = bool(trial)
                    schedule.add(key, p, at or time.time(), spec)
                logs.event(f"POST EVERYWHERE {key}: {p} {'going now' if at is None else 'on the calendar for ' + when}")
            except Exception as exc:
                logs.event(f"POST EVERYWHERE {key}: {p} not posted ({exc.__class__.__name__}: {str(exc)[:160]})")
        if at is None:
            schedule.tick(_start, _state)
    return plan, run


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
        settle()
        return h.send_json({"items": schedule.month(y, m, _busy()), "wrong": schedule.wrong(busy=_busy()), "year": y, "month": m,
                            "platforms": {k: {f: v[f] for f in ("label", "icon")} for k, v in schedule.PLATFORMS.items()},
                            "next": schedule.next_slot(),
                            "times": [f"{a:02d}:{b:02d}" for a, b in c["times"]], "days": c["days"],
                            "upcoming": list(schedule.upcoming())[:30]})
    if method == "GET" and arg == "postall":
        every = q.get("all") == "1"           # the 📤 Post popup asks about TikTok too
        plan = post_all_plan(q.get("video") or "", POST_TO if every else POST_ALL)
        if q.get("video") in PREPARING:                      # (its captions are being written: not on the calendar yet)
            plan = {p: {"go": False, "why": "being posted right now", "item": None} for p in plan}
        return h.send_json({"plan": plan,
                            "platforms": list(POST_TO if every else POST_ALL)})
    if method == "POST" and arg == "postall":
        b = h.body_json()
        return h.send_json({"ok": True, "plan": post_all(str(b.get("video") or ""), b.get("at"), bool(b.get("trial")),
                                                            [str(p) for p in b.get("platforms") or []] or None)})
    if method == "GET" and arg == "slot":
        return h.send_json({"at": schedule.next_slot([p for p in (q.get("platform") or "").split(",") if p in schedule.PLATFORMS] or "instagram")})
    if method == "GET" and arg == "video" and len(parts) > 1:
        return h.send_json({"items": schedule.items(video=parts[1]),
                            "platforms": {k: {f: v[f] for f in ("label", "icon")} for k, v in schedule.PLATFORMS.items()}})
    if method == "POST" and not arg:
        b = h.body_json()
        video, platform = str(b.get("video") or ""), str(b.get("platform") or "instagram")
        if platform not in schedule.PLATFORMS:
            raise ValueError(f"the studio can't post to {platform}")
        with _PREP_LOCK:
            claim(video, platform, b.get("again") is True)
            item = schedule.add(video, platform, b.get("at"), b.get("spec") or {})
        return h.send_json({"ok": True, "item": item})
    if method == "POST" and len(parts) == 2 and parts[1] == "delete":
        return h.send_json({"ok": True, "item": schedule.delete(arg)})
    if method == "POST" and len(parts) == 2 and parts[1] == "restore":
        return h.send_json({"ok": True, "item": put_back(arg)})
    if method == "POST" and len(parts) == 2 and parts[1] == "now":
        return h.send_json({"ok": True, "item": post_now(arg)})
    if method == "POST" and arg == "answer":
        b = h.body_json()
        if not isinstance(b.get("there"), bool):
            raise ValueError("say if it's there")
        return h.send_json({"ok": True, "waits": answer(str(b.get("video") or ""), str(b.get("platform") or ""), b["there"], b.get("at"))})
    if method == "PUT" and arg:
        b = h.body_json()
        item = None
        if b.get("spec"):
            item = schedule.update(arg, b["spec"])
        if b.get("at"):
            item = pick_time(arg, b["at"])
        return h.send_json({"ok": True, "item": item})
    if method == "DELETE" and arg:
        return h.send_json({"ok": True, "item": schedule.cancel(arg)})
    return h.send_json({"error": "unknown"}, 404)
