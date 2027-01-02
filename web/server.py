"""
Local web app for making episodes.

    python web/server.py            -> http://127.0.0.1:8765

Standard library only. Long tasks (renders, model imports, voice tests) run one at a time in a
background job queue; the page polls their logs.
"""
import contextlib
import functools
import gzip
import importlib
import ipaddress
import json
import mimetypes
import os
import random
import re
import secrets
import shutil
import socket
import subprocess
import sys
import threading
import time
import traceback
import uuid
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
mimetypes.add_type("application/manifest+json", ".webmanifest")
mimetypes.add_type("image/svg+xml", ".svg")
mimetypes.add_type("model/gltf-binary", ".glb")
mimetypes.add_type("text/javascript", ".js")      # (Windows may say text/plain, and then a browser refuses a module)
mimetypes.add_type("font/woff2", ".woff2")
PIPE = ROOT / "pipeline"
sys.path.insert(0, str(PIPE))
import catalog  # noqa: E402
import crew  # noqa: E402
import gaming  # noqa: E402
import llm  # noqa: E402
import logs  # noqa: E402
import persona  # noqa: E402
import watchdog  # noqa: E402
import settings as S  # noqa: E402
import templates  # noqa: E402
import sfx as sfxlib  # noqa: E402
import setgen  # noqa: E402
import closet  # noqa: E402

closet.sew = False          # this process only looks at characters: clothes are sewn in the jobs

# the route modules (web/*_web.py) `import server`: the same module also when this file runs as a script
sys.modules.setdefault("server", sys.modules[__name__])

SETS_DIR = ROOT / "sets"
MUSIC = ROOT / "assets" / "music"

EPISODES = ROOT / "episodes"
OUTPUT = ROOT / "output"
FFMPEG = shutil.which("ffmpeg") or "ffmpeg"
MAX_UPLOAD = 300 * 1024 * 1024
ID_RE = re.compile(r"[a-z0-9][a-z0-9_-]{0,60}")


def slug(s):
    return re.sub(r"[^a-z0-9]+", "_", (s or "").lower()).strip("_")[:60] or "episode"


def stamp():
    return time.strftime("%Y%m%d-%H%M%S")


# --------------------------------------------------------------------------- jobs
class Job:
    def __init__(self, kind, title, cmd, on_done=None, result=None, around=None):
        self.id = uuid.uuid4().hex[:10]
        self.kind, self.title, self.cmd = kind, title, cmd
        self.status, self.log = "queued", []
        self.created, self.started, self.ended = time.time(), None, None
        self.on_done, self.result = on_done, result or {}
        self.around = around                          # a context manager to run it in (its own temporary files); never offered after a restart
        self.progress, self.stage = None, ""          # from "PROGRESS <0-1> <stage>" lines (pipeline/progress.py)
        self.ip = logs.who()                          # who asked for it (the client IP of that request)
        self.proc = None                              # the running process (stop / pause act on its whole tree)
        self.stopped = False                          # stopped by you (it ends as "failed" so anything waiting moves on)
        self.paused_at, self.paused_total = None, 0.0 # paused right now since / paused before (seconds, for the ETA)
        self.seen = False                             # you opened its log (a failed one no longer turns the status dot yellow)
        self.paused_by = None                         # "game" = gaming mode, which also carries it on (web/gaming.py)
        logs.job_created(self)

    def to_dict(self, log_from=0):
        return {"id": self.id, "kind": self.kind, "title": self.title, "status": self.status,
                "created": self.created, "started": self.started, "ended": self.ended,
                "progress": self.progress, "stage": self.stage,
                "lane": lane_of(self), "place": queue_place(self), "stopped": self.stopped,
                "paused": self.paused_at is not None, "paused_by": self.paused_by,
                "held": self.status == "queued" and gaming.active() and self.kind not in gaming.LIGHT,
                "paused_for": self.paused_total + (time.time() - self.paused_at if self.paused_at else 0),
                "last": self.log[-1] if self.log else "", "look": look_first(self),
                "result": self.result, "log": self.log[log_from:], "log_len": len(self.log)}


def look_first(job):
    """A post that didn't end well and may be there already: it's looked at first, never offered again."""
    import schedule
    if job.status != "failed" or job.kind not in schedule.PLATFORMS or len(job.cmd) < 4:
        return False
    try:
        recs = schedule.posted_records(job.kind).get(job.cmd[3])
        return bool(recs and recs[-1].get("maybe"))
    except (OSError, ValueError):                     # the list can't be read: nobody knows
        return True


JOBS, JOB_ORDER = {}, []
ASKED = {}                                           # {request: since when} of the pages' POSTs: writing a script takes minutes and is no job
# Four lanes, each one job at a time (posting has its own: a job frozen by gaming mode must not hold up a post). Videos queue behind each other; a scene build starts at once even while a
# video renders; everything else (music, sounds, props, previews, Postiz...) has its own lane. Each lane is a list of
# the jobs waiting, in order, so the job panel can move one up / to the front or take it out (LANE_LOCK guards them).
LANES = {"render": [], "scene": [], "other": [], "post": []}
LANE_LOCK = threading.Condition()


def lane_of(job):
    return "render" if job.kind in ("render", "preview", "gameplay", "skit") else "scene" if job.kind in ("set", "shot3d") else \
        "post" if job.kind in gaming.LIGHT else "other"


def submit(job):
    JOBS[job.id] = job
    JOB_ORDER.append(job.id)
    # keep the 50 newest jobs; older finished ones (and their logs) are dropped so memory doesn't grow forever
    for old in JOB_ORDER[:-50]:
        j = JOBS.get(old)
        if j is None or j.status in ("done", "failed"):
            JOBS.pop(old, None)
            JOB_ORDER.remove(old)
    with LANE_LOCK:
        LANES[lane_of(job)].append(job)
        LANE_LOCK.notify_all()
    save_jobs()
    return job


def save_jobs():
    """🔁 Keep the open jobs on disk (web/jobsave.py): after a reboot the studio offers them again."""
    try:
        import jobsave
        with LANE_LOCK:
            lanes = {k: [j for j in v if not j.around] for k, v in LANES.items()}
        jobsave.save([j for j in JOBS.values() if not j.around], lanes)
    except Exception as exc:
        print(f"[jobs] {exc}")


def revive(e):
    """A job the restart stopped, as a new job with the same command (a render keeps its calendar step)."""
    on_done = None
    res = dict(e.get("result") or {})
    if e.get("kind") == "render" and res.get("episode"):
        import schedule_web
        p = EPISODES / f"{res['episode']}.json"
        name = Path(str(res.get("video") or "")).stem or slug(p.stem)
        on_done = lambda j: schedule_web.after_render(p, name)      # noqa: E731
    if e.get("kind") == "import" and res.get("imports"):       # the new model still has to take the old one's place
        import characters_web
        on_done = characters_web.imported(res["imports"])
    title = e.get("title") or e.get("kind") or "job"
    return Job(e.get("kind") or "other", title if title.endswith("(resumed)") else f"{title} (resumed)",
               list(e.get("cmd") or []), on_done, res)


def next_job(lane):
    """This lane's next job, out of the line; None when there is none or it waits because you play."""
    return LANES[lane].pop(0) if LANES[lane] and (lane == "post" or not gaming.active()) else None


def worker(lane):
    while True:
        with LANE_LOCK:
            while (job := next_job(lane)) is None:
                LANE_LOCK.wait()
        if job.status == "queued":                  # a job taken out of the line is already "failed" (stopped)
            run_job(job)


def queue_place(job):
    """1 = next in its lane; None when it isn't waiting."""
    lane = LANES.get(lane_of(job), [])
    return lane.index(job) + 1 if job in lane else None


def move_job(job, to):
    """Change a waiting job's place in its lane: first / up / down / last."""
    with LANE_LOCK:
        lane = LANES[lane_of(job)]
        if job not in lane:
            raise ValueError("only a job that is waiting in line can be moved")
        i = lane.index(job)
        j = {"first": 0, "up": i - 1, "down": i + 1, "last": len(lane) - 1}.get(to)
        if j is None:
            raise ValueError("move it to first, up, down or last")
        lane.insert(max(0, min(len(lane) - 1, j)), lane.pop(i))
    logs.event(f"JOB MOVED {job.title} -> {to}")
    save_jobs()


def stop_job(job):
    """Stop a running job (its whole process tree: Blender, ffmpeg, voices) or take a waiting one out of line."""
    import proctree
    with LANE_LOCK:
        lane = LANES[lane_of(job)]
        if job in lane:                              # still waiting: it just never starts
            lane.remove(job)
            job.stopped, job.status, job.ended = True, "failed", time.time()
            job.log.append("⏹ Taken out of the line - it never started.")
            save_jobs()
            return
    if job.status != "running":                    # it finished meanwhile (the ⏹ question was open): nothing to do
        return
    job.stopped = True
    job.log.append("⏹ Stopped by you.")
    logs.event(f"JOB STOPPED {job.title}")
    if job.proc is not None:
        proctree.kill(job.proc)


PAUSE_LOCK = threading.Lock()                    # Windows counts: paused twice needs two resumes


def pause_job(job, on, by=None):
    """Pause / resume a running job: every process of it stops where it is (Blender keeps its memory)."""
    with PAUSE_LOCK:
        _pause_job(job, on, by)


def _pause_job(job, on, by):
    import proctree
    if job.status != "running" or job.proc is None:
        raise ValueError("only a running job can be paused")
    if on and job.paused_at is None:
        proctree.suspend(job.proc.pid)
        job.paused_at, job.paused_by = time.time(), by
        job.log.append("⏸ Paused while you play." if by == "game" else "⏸ Paused.")
        logs.event(f"JOB PAUSED {job.title}")
    elif not on and job.paused_at is not None:
        proctree.resume(job.proc.pid)
        job.paused_total += time.time() - job.paused_at
        job.paused_at = job.paused_by = None
        job.log.append("▶ Carrying on.")
        logs.event(f"JOB RESUMED {job.title}")


# Windows: start child programs without a console window of their own (CREATE_NO_WINDOW; they share a hidden
# console, so Blender / ffmpeg / Python under a job never flash up on the desktop).
NO_WINDOW = 0x08000000 if os.name == "nt" else 0


def run_job(job):
    job.status, job.started = "running", time.time()
    logs.job_started(job)
    within = contextlib.ExitStack()
    try:
        if job.around:
            within.enter_context(job.around())
        env = {**os.environ, "PYTHONUNBUFFERED": "1", "PYTHONIOENCODING": "utf-8", "STUDIO_JOB_ID": job.id}
        import studiotrace
        try:
            studiotrace.event("job", f"Started: {job.title}", job=job.id, job_kind=job.kind,
                              command=" ".join(str(c) for c in job.cmd))
        except Exception:
            pass
        proc = subprocess.Popen(job.cmd, cwd=ROOT, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT,
                                text=True, encoding="utf-8", errors="replace", creationflags=NO_WINDOW)
        job.proc = proc
        save_jobs()                                    # running now (with its pid)
        for line in proc.stdout:
            line = line.rstrip()
            if line.startswith("PROGRESS "):           # progress bar update, not shown in the log
                parts = line.split(" ", 2)
                try:
                    job.progress = max(0.0, min(1.0, float(parts[1])))
                    job.stage = parts[2] if len(parts) > 2 else job.stage
                except ValueError:
                    pass
                continue
            if line.startswith("TITLE "):              # what it makes has a name now (pipeline/skit.py)
                job.title = line[6:]
                continue
            if line:
                job.log.append(line)
                del job.log[:-3000]
                logs.job_line(job, line)           # the whole output also goes to logs/jobs/<id>.log
                # ... and into the 🔎 Logs timeline, between the AI calls / steps, with its time
                low = line.lower()
                kind = ("error" if "traceback" in low or low.startswith("error") or " failed" in low
                        else "warn" if "warn" in low or line.lstrip().startswith("!!") or "skipped" in low
                        else "log")
                studiotrace.event(kind, line, job=job.id)
        proc.stdout.close()
        ok = proc.wait() == 0 and not job.stopped
        if ok:
            job.progress = 1.0
        if ok and job.on_done:
            job.on_done(job)
        job.status = "done" if ok else "failed"
    except Exception as exc:  # keep the worker alive
        job.log.append(f"ERROR: {exc}")
        job.log.extend(traceback.format_exc().splitlines())
        job.status = "failed"
    within.close()
    job.proc = job.paused_at = job.paused_by = None
    job.ended = time.time()
    save_jobs()
    logs.job_finished(job)
    try:
        import studiotrace
        studiotrace.event("job", f"{'Finished' if job.status == 'done' else 'FAILED'}: {job.title} "
                                 f"({job.ended - job.started:.0f} s)", job=job.id, status="stopped" if job.stopped else job.status)
    except Exception:
        pass


for _lane in LANES:
    threading.Thread(target=worker, args=(_lane,), daemon=True).start()


# --------------------------------------------------------------------------- helpers
def episode_path(eid):
    if not ID_RE.fullmatch(eid or ""):
        raise ValueError("bad episode id")
    return EPISODES / f"{eid}.json"




def run_weekly_plan(plan=None, label="WEEKLY PLAN", mark=True):
    """Start a batch of fresh ideas now (the weekly plan's settings unless `plan` says otherwise; + Postiz drafts when
    Postiz is set up and the plan wants them). mark=False: this batch doesn't count as this week's plan (idle
    auto-make). A kind no unused idea suits gets a topic of its own (weekly.pick)."""
    import ideas as IDB
    import weekly
    import autopick
    cfg, recent = S.load_settings(), autopick.recent_kinds()
    spec = weekly.spec_for(plan if plan is not None else (cfg.get("plan") or {}), IDB.load(),
                           f"http://127.0.0.1:{SERVER_INFO.get('port', 8765)}",
                           bool((cfg.get("postiz") or {}).get("url")), recent=recent)
    f = ROOT / "build" / "series" / f"{stamp()}-weekly.json"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(spec), encoding="utf-8")
    job = submit(Job("batch", f"Weekly plan: the best {min(spec['best'], len(spec['ideas']))} of {len(spec['ideas'])} scripts" + (" + Postiz drafts" if spec["drafts"] else ""),
                     [sys.executable, "-u", str(PIPE / "batch.py"), str(f)]))
    if mark:
        weekly.mark_ran(job=job.id)
    logs.event(f"{label} started: {len(spec['ideas'])} ideas (job {job.id})")
    return job


def run_idle_batch(cfg):
    """One video of auto-make's plan (automake.py): the first slot goes to batch.py or the Skits page's job, then the plan is three long again. Old
    trending ideas are refreshed first and waited for, as the weekly plan does. Planning can take a while (the AI may be asked
    for a topic): switched off or something queued meanwhile = nothing starts. Never reaches Postiz."""
    import automake
    import ideas as IDB
    db = IDB.load()
    if time.time() - float(db.get("fetched") or 0) > 12 * 3600:
        fetch = submit(Job("ideas", "Trending ideas (idle auto-make)",
                           [sys.executable, "-u", str(PIPE / "ideas.py"), "fetch"]))
        while fetch.status in ("queued", "running"):
            time.sleep(15)
        db = IDB.load()
        cfg = S.load_settings().get("idle") or {}
        if idle_ready(cfg, list(JOBS.values()), shutil.disk_usage(ROOT).free / 1e9):      # that took a while: no AI for nothing
            return None
    plan, ended = automake.load(), [j for j in JOBS.values() if j.kind == "skit" and j.status in ("done", "failed") and not j.stopped]
    broken = "the last two skits failed (Logs says why). One made on the Skits page that works, or a restart, brings them back" \
        if [j.status for j in ended[-2:]] == ["failed"] * 2 else ""       # (else a new story and a new failed card every other round)
    no_skits = automake.fill(plan, db, cfg, broken)
    if no_skits and no_skits != IDLE.get("no_skits"):     # (once, not every round)
        logs.event(f"IDLE AUTO-MAKE makes no skits, only She talks videos: {no_skits}")
    IDLE["no_skits"] = no_skits
    now = S.load_settings()                               # as it is now: the switch, the length, 📅 the post calendar
    cfg = now.get("idle") or {}
    if idle_ready(cfg, list(JOBS.values()), shutil.disk_usage(ROOT).free / 1e9):
        return None
    slot = plan["next"][0]
    items, more = slot["items"], ""
    if slot["style"] == "skit":
        import skits_web
        job = JOBS[skits_web.start({"idea": "", "with": items[0]["with"], "texts": items[0]["texts"]}, items[0])["job"]["id"]]
    else:
        job = _idle_batch(items, cfg, now, db)
        guests = [r for i in items for r in i.get("regulars") or []]
        more = f", {sum(1 for i in items if i.get('random'))} random" + (f", guest {', '.join(guests)}" if guests else "")
    automake.take(plan, job.id)
    logs.event(f"IDLE AUTO-MAKE started: {automake.says(slot)}{more} (job {job.id}). Next: {automake.says(plan['next'][0])}")
    automake.fill(plan, db, cfg, broken)
    return job


def _idle_batch(items, cfg, now, db):
    """The job of a She talks slot: a script for each item, the best one is rendered."""
    import weekly
    spec = weekly.spec_for({**cfg, "count": 1, "length": (now.get("plan") or {}).get("length", "medium"), "drafts": False}, db,
                           f"http://127.0.0.1:{SERVER_INFO.get('port', 8765)}", False, items=items)
    f = ROOT / "build" / "series" / f"{stamp()}-idle.json"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(spec), encoding="utf-8")
    return submit(Job("batch", f"Idle auto-make: the best 1 of {len(items)} scripts", [sys.executable, "-u", str(PIPE / "batch.py"), str(f)]))


IDLE_MIN_FREE_GB = 15                           # idle auto-make pauses below this much free disk space


def idle_ready(cfg, jobs, free_gb, ai=True):
    """"" when auto-make should make a batch now, else why not: off / busy / low disk / no AI. No daily limit."""
    return idle_state(cfg, jobs, free_gb, ai)["why"]


def idle_state(cfg, jobs, free_gb, ai=True):
    """What auto-make is doing, for the loop, the Settings switch and the top bar's 🌙:
    {on, why ("" = make one now / off / gaming / busy / low disk / no AI), free_gb}. ai: does an AI that writes answer?"""
    out = {"on": bool(cfg.get("on")), "why": "", "free_gb": round(free_gb, 1)}
    if not cfg.get("on"):
        out["why"] = "off"
    elif gaming.active():
        out["why"] = "gaming"
    elif any(j.status in ("queued", "running") for j in jobs):
        out["why"] = "busy"
    elif free_gb < IDLE_MIN_FREE_GB:              # with no daily limit: never fill the disk
        out["why"] = "low disk"
    elif not ai:                                  # every script would fail, a new batch each minute (2026-12-23)
        out["why"] = "no AI"
    # no quiet wait any more (the user, 2026-12-10: "an off or on switch, when on it will just start making videos
    # constantly"): the next round starts as soon as nothing is queued or running
    return out


def idle_info():
    """GET /api/idle: idle_state now + is auto-make's own job (a batch or a skit) running, and when the last one started."""
    jobs = list(JOBS.values())
    st = idle_state(S.load_settings().get("idle") or {}, jobs, shutil.disk_usage(ROOT).free / 1e9, IDLE["ai"])
    mine = [j for j in jobs if j.kind == "batch" and (j.title or "").startswith("Idle auto-make") or j.kind == "skit" and j.result.get("auto")]
    st["making"] = any(j.status in ("queued", "running") for j in mine)
    st["last"] = max([j.started or 0 for j in mine] + [0]) or None
    st["gaming"] = gaming.info()
    return st


# what idle_round found: does an AI answer (looked up only when a round would start, so GET /api/idle never waits for
# it; True = as far as we know), and the pause already in the log
IDLE = {"ai": True, "said": ""}


def say_paused(label, why, said, free_gb):
    """Log a pause (low disk / no AI) once, not at every look."""
    if why != said:
        logs.event(f"{label} paused: " + (
            f"only {free_gb:.1f} GB free (needs {IDLE_MIN_FREE_GB} GB) - Settings -> This PC -> Maintenance" if why == "low disk"
            else "no AI can write scripts - start Ollama, or check the writing model in Settings -> AI -> AI models; it goes on by itself"))
    return why


def idle_round():
    """One look of idle_loop: make a video, or note why not."""
    import llm
    cfg = S.load_settings().get("idle") or {}
    free_gb = shutil.disk_usage(ROOT).free / 1e9
    why = idle_ready(cfg, list(JOBS.values()), free_gb)   # a copy of the jobs
    IDLE["ai"] = bool(why) or llm.writer_up()             # off / busy / low disk: an old answer is forgotten
    why = why or ("" if IDLE["ai"] else "no AI")
    if why in ("low disk", "no AI"):
        IDLE["said"] = say_paused("IDLE AUTO-MAKE", why, IDLE["said"], free_gb)
    if why:
        return
    IDLE["said"] = ""
    cfg = S.load_settings().get("idle") or {}
    if idle_ready(cfg, list(JOBS.values()), free_gb):     # switched off or a job queued while the AI was asked
        return
    run_idle_batch(cfg)


def idle_loop():
    """Every minute: with auto-make on and nothing queued or running, make the next video of its plan
    (run_idle_batch) - no daily limit (the user, 2026-11-27: a cap of 3 a day stopped it at 3 overnight); it pauses while
    the disk has less than IDLE_MIN_FREE_GB free or no AI answers. Doesn't count as the week's plan."""
    while True:
        time.sleep(60)
        try:
            idle_round()
        except Exception as exc:
            logs.event(f"IDLE AUTO-MAKE error: {exc.__class__.__name__}: {str(exc)[:200]}")


def trace_loop():
    """The 🔎 Logs page's own files, older than 30 days: at the start, then once a day while the server runs."""
    import studiotrace
    while True:
        try:
            studiotrace.prune()
        except Exception as exc:
            logs.event(f"LOGS: old trace files not cleaned ({exc.__class__.__name__}: {str(exc)[:200]})")
        time.sleep(86400)


def plan_loop():
    """Every 5 minutes: is it time for the weekly plan? (the ideas are refreshed first when they're old). Like auto-make it
    waits while the disk has less than IDLE_MIN_FREE_GB free or no AI answers (the week isn't used up)."""
    import ideas as IDB
    import llm
    import weekly
    said = ""
    while True:
        time.sleep(300)
        try:
            if not weekly.due(S.load_settings().get("plan") or {}, weekly.state()):
                continue
            free_gb = shutil.disk_usage(ROOT).free / 1e9
            why = "low disk" if free_gb < IDLE_MIN_FREE_GB else "" if llm.writer_up() else "no AI"
            if why:
                said = say_paused("WEEKLY PLAN", why, said, free_gb)
                continue
            said = ""
            db = IDB.load()
            if time.time() - float(db.get("fetched") or 0) > 12 * 3600:      # old ideas: get today's first
                fetch = submit(Job("ideas", "Trending ideas (weekly plan)",
                                   [sys.executable, "-u", str(PIPE / "ideas.py"), "fetch"]))
                while fetch.status in ("queued", "running"):
                    time.sleep(15)
            run_weekly_plan()
        except Exception as exc:
            logs.event(f"WEEKLY PLAN error: {exc.__class__.__name__}: {str(exc)[:200]}")


def queue_render(p, fresh_voice=False, reuse_frames=False):
    """The render job for an episode file (the render route, remixes)."""
    import igreply
    with igreply.EP_LOCK:                       # (the auto-reply may be saving its secret there)
        remember_look(p)                        # the first render keeps the look this video is made with
    cmd = [sys.executable, "-u", str(PIPE / "run_episode.py"), str(p)]
    if fresh_voice:
        cmd.append("--fresh-voice")
    if reuse_frames:
        cmd.append("--no-render")
    name = slug(p.stem)
    if not reuse_frames:                        # keep the video this render replaces (output/previous/)
        when = stamp()                          # one stamp for both, so the sheet matches its video
        for old in (OUTPUT / f"{name}.mp4", OUTPUT / f"{name}_shots.png", OUTPUT / f"{name}_cover.jpg"):
            if old.exists():
                (OUTPUT / "previous").mkdir(exist_ok=True)
                shutil.copy2(old, OUTPUT / "previous" / f"{old.stem}-{when}{old.suffix}")
    import schedule_web
    import videos_web
    job = Job("render", f"Render {videos_web.video_title(p.stem)}" + (" (look only)" if reuse_frames else ""), cmd,
              result={"video": f"/media/{name}.mp4", "sheet": f"/media/{name}_shots.png", "episode": p.stem},
              on_done=lambda j: schedule_web.after_render(p, name))   # auto-made: onto the post calendar
    return submit(job)


def remember_look(path):
    """Save the look, captions and watermark a video is made with, the first time it renders.
    A video that already has them keeps them, so later changes to your global settings don't change it.
    A video set to a look preset keeps using that preset (presets don't change)."""
    try:
        ep = json.loads(path.read_text(encoding="utf-8-sig"))
    except Exception:
        return
    cfg = S.load_settings()
    changed = False
    pool = [p for p in cfg.get("looks_random") or [] if p in S.LOOK_PRESETS]
    if "look" not in ep and "look_preset" not in ep and pool and not ep.get("look_usual"):
        ep["look_preset"] = random.choice(pool)          # one of the looks ticked 🎲 in Settings -> Look & text
        changed = True
    elif "look" not in ep and "look_preset" not in ep:
        ep["look"] = json.loads(json.dumps(cfg["look"]))
        changed = True
    for key in ("captions", "branding"):
        if key not in ep:
            ep[key] = json.loads(json.dumps(cfg[key]))
            if key == "captions":      # a kind of video can bring its own caption style (POV, talk show...)
                style = templates.TEMPLATES.get(ep.get("template") or "", {}).get("caption_style")
                if style:
                    ep[key]["style"] = style
            changed = True
    if changed:
        path.write_text(json.dumps(ep, indent=2), encoding="utf-8")




















































# --------------------------------------------------------------------------- PIN (optional, for LAN use)
import hashlib  # noqa: E402
import hmac  # noqa: E402

PUBLIC_PATHS = ("/login", "/manifest.webmanifest", "/favicon.ico", "/favicon.svg", "/apple-touch-icon.png",
                "/static/style.css", "/static/icons/", "/static/fonts/")


def current_pin():
    return os.environ.get("LOWPOLY_PIN") or (S.load_settings().get("server") or {}).get("pin", "")


SECRET_FILE = ROOT / "config" / "cookie.key"      # made once, gitignored: without it a login cookie can't be worked out
_SECRET, _PIN_LOCK = [], threading.Lock()


def cookie_secret():
    with _PIN_LOCK:
        if not _SECRET:
            try:
                key = SECRET_FILE.read_bytes() if SECRET_FILE.exists() else b""
                if len(key) < 32:
                    key = secrets.token_bytes(32)
                    SECRET_FILE.write_bytes(key)
            except OSError:                       # can't be read or kept: good until the next start
                key = secrets.token_bytes(32)
            _SECRET.append(key)
        return _SECRET[0]


def pin_token(pin):
    """The login cookie: another PIN = log in again."""
    return hmac.new(cookie_secret(), f"lowpoly:{pin}".encode(), "sha256").hexdigest()


def same(a, b):
    return hmac.compare_digest(str(a).encode("utf-8", "replace"), str(b).encode("utf-8", "replace"))


# Wrong PINs and cookies of one device, counted together: {ip: {fingerprint: when}}. The same wrong value counts once,
# so an open page that keeps sending its old cookie locks nobody out. A good cookie and this PC never come here.
GUESSES, MAX_GUESSES, GUESS_TIME = {}, 10, 600


def guessed(ip, value):
    """Notes a try before it's compared (many at once get no extra ones) -> False when this device has none left."""
    now, mark = time.time(), hashlib.sha256(value.encode("utf-8", "replace")).digest()
    with _PIN_LOCK:
        for who in list(GUESSES):
            GUESSES[who] = {k: t for k, t in GUESSES[who].items() if now - t < GUESS_TIME}
            if not GUESSES[who]:
                del GUESSES[who]
        mine = GUESSES.setdefault(ip, {})
        if mark not in mine and len(mine) < MAX_GUESSES:
            mine[mark] = now
        return mark in mine


def host_name(host):
    """"[::1]:8765" -> "::1"; None = not a host."""
    try:
        return (urlparse("//" + host).hostname or "").rstrip(".")
    except ValueError:
        return None


def is_ip(name):
    try:
        return ipaddress.ip_address(name)
    except ValueError:
        return None


def local_host(host):
    """Was the studio asked for as this PC itself? (No Host at all: a script, never a browser.)"""
    name = host_name(host)
    ip = is_ip(name)
    return ip.is_loopback if ip else name in ("", "localhost") or bool(name) and name.endswith(".localhost")


@functools.lru_cache(1)
def full_name():
    return socket.getfqdn().lower()


HOME_NAMES = (".localhost", ".local", ".lan", ".home", ".home.arpa", ".internal", ".ts.net", ".localdomain", ".fritz.box",
              ".speedport.ip")      # (routers' own names; never "whatever points here": that's the rebinding trick)


def known_host(host):
    """A name only this PC or your own network can have. Any other site could point its own name at this PC and then
    read everything here as "the same site" (DNS rebinding)."""
    name = host_name(host)
    return name is not None and bool("." not in name or is_ip(name) or name.endswith(HOME_NAMES) or name == full_name())


LOGIN_PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="apple-mobile-web-app-capable" content="yes"><meta name="theme-color" content="#111113">
<link rel="apple-touch-icon" href="/apple-touch-icon.png"><link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="manifest" href="/manifest.webmanifest"><title>Low Poly Studio</title>
<link rel="stylesheet" href="/static/style.css"></head><body>
<main style="max-width:360px;margin:12vh auto;padding:20px"><div class="panel" style="text-align:center">
<img src="/static/icons/icon-192.png" alt="" style="width:96px;border-radius:22px">
<h2 style="margin-top:12px">Low Poly Studio</h2>
<form method="post" action="/login"><label>PIN<input type="password" name="pin" inputmode="numeric" autofocus
 style="text-align:center;font-size:22px;letter-spacing:6px"></label>
<div class="btns" style="justify-content:center"><button class="primary" type="submit">Enter</button></div>
{msg}</form></div></main></body></html>"""


# --------------------------------------------------------------------------- HTTP
# API areas served by their own modules: /api/<head> -> web/<module>.py handle(h, method, parts)
AREAS = {
    "make_web": ("ai", "batch", "scenes", "autodirect", "variation", "remix", "factcheck", "castcards",
                 "preview", "translate"),
    "videos_web": ("episodes", "render", "videos", "stats", "zipline", "instagram", "facebook", "youtube", "tiktok", "postiz"),
    "sets_web": ("sets", "themes", "comfy", "home"),
    "assets_web": ("assets", "props", "music", "sfx", "voices"),
    "characters_web": ("characters",),
    "closet_web": ("closet",),
    "settings_web": ("settings", "ollama", "fonts", "examples"),
    "visuals_web": ("visuals",),
    "method_web": ("method",),
    "gameplay_web": ("gameplay",),
    "skits_web": ("skits",),
    "crew_web": ("crew",),
    "shot3d_web": ("shot3d",),
}
ROUTES = {head: mod for mod, heads in AREAS.items() for head in heads}


TEXT_FILES = (".js", ".css", ".html", ".svg", ".json", ".webmanifest")      # sent gzipped


class ClientGone(ConnectionAbortedError):
    """Our own client hung up before the answer was written. (A plain connection error in a route is a call WE made,
    to Ollama, ComfyUI, Instagram...: a real error.)"""


def character_names():
    """{id: the name from the Characters page}; without the ones that have none or whose file is damaged (the page shows the id then)."""
    out = {}
    for c in S.character_ids():
        with contextlib.suppress(OSError, ValueError):
            out[c] = S.load_character(c)["name"]
    return {c: n for c, n in out.items() if n and n != c}


class Handler(BaseHTTPRequestHandler):
    server_version = "LowPolyStudio/1.0"

    def setup(self):
        super().setup()
        send = self.wfile.write

        def write(data):
            try:
                return send(data)
            except (ConnectionResetError, BrokenPipeError, ConnectionAbortedError) as exc:
                raise ClientGone(*exc.args) from exc
        self.wfile.write = write                  # every answer goes through here, headers too

    def handle_one_request(self):
        try:
            super().handle_one_request()
        except ClientGone:
            self.close_connection = True
            logs.event(f"{self.command} {self.path.split('?')[0]}: the browser hung up before the answer was sent",
                       self.client_address[0])

    def authorised(self, path):
        pin, ip = current_pin(), self.client_address[0]
        if not pin or ip in ("127.0.0.1", "::1") and local_host(self.headers.get("Host") or ""):
            return True                       # no PIN set, or it's this PC itself
        if path.startswith(PUBLIC_PATHS):
            return True
        cookies = dict(c.strip().split("=", 1) for c in (self.headers.get("Cookie") or "").split(";") if "=" in c)
        given = cookies.get("lp_auth", "")
        if same(given, pin_token(pin)):
            return True
        if given:
            guessed(ip, given)
        return False

    def refused(self, method, path):
        """Why this request isn't answered at all ("" = it is): a made-up host name while there's no PIN, or another
        site's page trying to change something. Scripts (no Origin) and opening a page or a picture are fine."""
        host = self.headers.get("Host") or ""
        if not current_pin() and not known_host(host) and not path.startswith(PUBLIC_PATHS):
            return ("The studio doesn't know this address. Open it by its IP address, or set a PIN "
                    "(Settings -> This PC -> Phone & PIN).")
        if method == "GET":
            return ""
        site, origin = self.headers.get("Sec-Fetch-Site"), self.headers.get("Origin")
        ours = site in ("same-origin", "none") if site else not origin or origin.split("://")[-1].lower() == host.lower()
        return "" if ours else "Another website asked for this, so the studio didn't do it."

    def login(self, method):
        if method == "POST":
            n = max(0, min(4096, int(self.headers.get("Content-Length") or 0)))
            from urllib.parse import parse_qs
            given = parse_qs(self.rfile.read(n).decode("utf-8", "ignore")).get("pin", [""])[0]
            full = not guessed(self.client_address[0], given)
            if given and not full and same(given, current_pin()):
                with _PIN_LOCK:
                    GUESSES.pop(self.client_address[0], None)
                self.send_response(303)
                self.send_header("Location", "/")
                self.send_header("Set-Cookie", f"lp_auth={pin_token(given)}; Path=/; Max-Age=31536000; "
                                               "HttpOnly; SameSite=Lax")
                self.end_headers()
                return
            if not full:
                time.sleep(1.0)               # slow down guessing
            msg = ('<p class="err">Too many wrong tries - wait 10 minutes</p>' if full else '<p class="err">Wrong PIN</p>')
        else:
            msg, full = "", False
        body = LOGIN_PAGE.replace("{msg}", msg).encode()
        self.send_response(429 if full else 200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):  # replaced by log_request (web/logs.py)
        pass

    def log_request(self, code="-", size="-"):
        ms = int((time.time() - getattr(self, "_t0", time.time())) * 1000)
        logs.request(self.client_address[0], self.command, self.path.split("?")[0], code, ms,
                     self.headers.get("User-Agent", ""), getattr(self, "_logbody", ""))

    # ---- responses
    def send_json(self, data, status=200):
        body = json.dumps(data).encode()
        small = len(body) > 2000 and self.takes_gzip()
        if small:
            body = gzip.compress(body, 5)
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        if small:
            self.send_header("Content-Encoding", "gzip")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def takes_gzip(self):
        return "gzip" in (self.headers.get("Accept-Encoding") or "")

    def fail(self, msg, status=400):
        self.send_json({"error": msg}, status)


    def send_file(self, path, cache=False):
        if not path.is_file():
            return self.fail("not found", 404)
        ctype = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        st = path.stat()
        size = st.st_size
        start, end = 0, size - 1
        rng = self.headers.get("Range")
        # "no-cache" = the browser asks each time; the same file again is answered without sending it. (Not video and
        # sound: those come in pieces, and a replaced one must never be mixed with the old.)
        keep = [("Cache-Control", "private, max-age=3600" if cache else "no-cache")]
        if not ctype.startswith(("video/", "audio/")):
            tag = f'W/"{st.st_mtime_ns:x}-{size:x}"'
            keep += [("ETag", tag), ("Vary", "Accept-Encoding")]
            if tag in (self.headers.get("If-None-Match") or ""):
                self.send_response(304)
                for k, v in keep:
                    self.send_header(k, v)
                self.end_headers()
                return
        if not rng and size > 2000 and path.suffix in TEXT_FILES and self.takes_gzip():
            body = gzip.compress(path.read_bytes(), 5)
            self.send_response(200)
            for k, v in [("Content-Type", ctype), ("Content-Encoding", "gzip"), ("Content-Length", str(len(body))), *keep]:
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)
            return
        m = re.match(r"bytes=(\d*)-(\d*)", rng or "")
        if m and (m.group(1) or m.group(2)):
            if m.group(1):
                start = int(m.group(1))
                end = int(m.group(2)) if m.group(2) else size - 1
            else:
                start = max(0, size - int(m.group(2)))
            end = min(end, size - 1)
            if start > end:
                self.send_response(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE)
                self.send_header("Content-Range", f"bytes */{size}")
                self.end_headers()
                return
            self.send_response(206)
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        else:
            self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(end - start + 1))
        for k, v in keep:
            self.send_header(k, v)
        self.end_headers()
        try:
            left, small = end - start + 1, b""
            with path.open("rb") as fh:
                fh.seek(start)
                if left <= 1 << 22:                   # closed before sending: a slow phone would hold the file open,
                    small, left = fh.read(left), 0    # and Windows can't replace an open file (⬇ Update)
                while left > 0:
                    chunk = fh.read(min(1 << 16, left))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    left -= len(chunk)
            self.wfile.write(small)
        except (ConnectionResetError, BrokenPipeError, ConnectionAbortedError):
            pass

    def body_json(self):
        raw = getattr(self, "_raw_body", None)           # already read for the log (small JSON bodies)
        if raw is not None:
            return json.loads(raw or b"{}") if raw else {}
        n = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(n) or b"{}") if n else {}

    def body_to_file(self, dest):
        n = int(self.headers.get("Content-Length") or 0)
        if n <= 0 or n > MAX_UPLOAD:
            raise ValueError(f"upload must be 1 byte to {MAX_UPLOAD // 2**20} MB")
        dest.parent.mkdir(parents=True, exist_ok=True)
        with dest.open("wb") as fh:
            left = n
            while left:
                chunk = self.rfile.read(min(1 << 20, left))
                if not chunk:
                    break
                fh.write(chunk)
                left -= len(chunk)
        return dest

    # ---- routing
    def route(self, method):
        path = unquote(urlparse(self.path).path)
        self._t0, self._logbody, self._raw_body = time.time(), "", None
        logs.set_request(self.client_address[0], method, path)
        batch = self.headers.get("X-Studio-Batch")
        llm.HOLD.set((lambda: gaming.hold(batch)) if batch else None)    # auto-make's scripts wait while you play
        crew.TELL.set((lambda text: setattr(JOBS[batch], "stage", text)) if batch in JOBS else None)      # who is writing, in its job's line
        no = self.refused(method, path)
        if no:
            self.rfile.read(max(0, min(1 << 16, int(self.headers.get("Content-Length") or 0))))    # (else the answer gets lost)
            return self.fail(no, 403)
        if method != "GET" and "json" in (self.headers.get("Content-Type") or "") and path != "/login":
            n = int(self.headers.get("Content-Length") or 0)
            if 0 < n <= 256 * 1024:                      # small JSON changes: keep the body for the log
                self._raw_body = self.rfile.read(n)
                try:
                    self._logbody = logs.summary(json.loads(self._raw_body or b"{}"))
                except Exception:
                    self._logbody = "(not JSON)"
        try:
            if path == "/login":
                return self.login(method)
            if not self.authorised(path):
                if path.startswith("/api/"):
                    return self.fail("PIN required - open the app page to log in", 401)
                self.send_response(303)
                self.send_header("Location", "/login")
                self.end_headers()
                return
            # app icons / manifest at the root, where browsers and iOS look for them
            roots = {"/manifest.webmanifest": "manifest.webmanifest", "/favicon.ico": "icons/favicon.ico",
                     "/favicon.svg": "icons/favicon.svg", "/apple-touch-icon.png": "icons/apple-touch-icon.png"}
            if method == "GET" and path in roots:
                return self.send_file(WEB / roots[path], cache=True)
            if method == "GET" and (path == "/" or path.startswith("/static/")):
                name = "index.html" if path == "/" else path[len("/static/"):]
                target = (WEB / name).resolve()
                if WEB.resolve() not in target.parents:
                    return self.fail("not found", 404)
                return self.send_file(target)
            if method == "GET" and path.startswith("/media/previews/"):   # quick previews (output/previews/)
                name = path[len("/media/previews/"):]
                if not re.fullmatch(r"([\w.-]+/)?[\w.-]+\.(mp4|png|json)", name) or ".." in name:
                    return self.fail("not found", 404)
                return self.send_file(OUTPUT / "previews" / name)
            if method == "GET" and path.startswith("/media/previous/"):   # earlier versions (output/previous/)
                name = path[len("/media/previous/"):]
                if not re.fullmatch(r"[\w.-]+\.(mp4|png|jpg)", name):
                    return self.fail("not found", 404)
                return self.send_file(OUTPUT / "previous" / name)
            if method == "GET" and path.startswith("/media/thumb/"):      # the Videos page's small covers
                import videos_web
                name = path[len("/media/thumb/"):]
                if not re.fullmatch(r"[\w.-]+_cover\.jpg", name):
                    return self.fail("not found", 404)
                return self.send_file(videos_web.thumb(name), cache=True)      # (its address has the cover's time)
            if method == "GET" and path.startswith("/media/"):
                name = path[len("/media/"):]
                if not re.fullmatch(r"[\w.-]+\.(mp4|png|wav|jpg)", name):
                    return self.fail("not found", 404)
                return self.send_file(OUTPUT / name)
            if method == "GET" and path.startswith("/propimg/"):
                name = path[len("/propimg/"):]
                if not re.fullmatch(r"[\w-]+(\.3d)?\.png", name):     # the drawing, or a 3D prop's check render
                    return self.fail("not found", 404)
                return self.send_file(ROOT / "assets" / "props" / name)
            if method == "GET" and path.startswith("/visualimg/"):       # pictures on cue, drawn or uploaded
                name = path[len("/visualimg/"):]
                if not re.fullmatch(r"[\w-]+\.(png|jpg)", name):
                    return self.fail("not found", 404)
                return self.send_file(ROOT / "assets" / "visuals" / name, cache=True)      # a new picture = a new name
            if method == "GET" and path.startswith("/stockimg/"):         # stock props' pictures (in the repo)
                name = path[len("/stockimg/"):]
                if not re.fullmatch(r"[\w-]+\.png", name):
                    return self.fail("not found", 404)
                return self.send_file(ROOT / "assets" / "stock" / "previews" / name)
            if method == "GET" and path.startswith("/animimg/"):         # animations' check pictures
                import anims_web
                return anims_web.picture(self, path[len("/animimg/"):], ROOT)
            if method == "GET" and path.startswith("/fxprev/"):
                name = path[len("/fxprev/"):]
                if not re.fullmatch(r"[\w-]+\.(mp4|jpg)", name):
                    return self.fail("not found", 404)
                return self.send_file(ROOT / "assets" / "fx_previews" / name)
            if method == "GET" and path.startswith("/impimg/"):          # pictures of imported models
                name = path[len("/impimg/"):]
                if not re.fullmatch(r"[\w.-]+\.png", name):
                    return self.fail("not found", 404)
                return self.send_file(ROOT / "assets" / "imported" / "previews" / name)
            if method == "GET" and path.startswith("/charimg/"):
                name = path[len("/charimg/"):]
                if not re.fullmatch(r"[a-z0-9_-]+\.preview\.png", name):
                    return self.fail("not found", 404)
                import closet_web
                return closet_web.send_picture(self, name)
            if method == "GET" and path.startswith("/closetimg/"):        # somebody dressed in an outfit
                import closet_web
                return closet_web.send_closet_picture(self, path[len("/closetimg/"):])
            if method == "GET" and path.startswith("/actorimg/"):         # rigged actors' previews (VRoid uploads)
                name = path[len("/actorimg/"):]
                if not re.fullmatch(r"[a-z0-9_-]+\.preview\.png", name):
                    return self.fail("not found", 404)
                import closet_web
                return closet_web.send_actor_picture(self, name)
            if method == "GET" and path.startswith("/newimg/"):           # a new model before it is used, dressed (pipeline/new_body.py)
                name = path[len("/newimg/"):].removesuffix(".png")
                return self.send_file(S.CHAR_DIR / ".new" / f"{name}.picture.png") if S.valid_id(name) else self.fail("not found", 404)
            if method == "GET" and path.startswith("/setimg/"):
                name = path[len("/setimg/"):]
                if not re.fullmatch(r"[\w.-]+\.png", name):
                    return self.fail("not found", 404)
                if not (SETS_DIR / name).exists() and (setgen.READY_DIR / name).exists():
                    return self.send_file(setgen.READY_DIR / name, cache=True)     # a ready-made place's own picture
                return self.send_file(SETS_DIR / name, cache=True)      # the URL has a version: safe to cache
            if method == "GET" and path.startswith("/sfx/"):
                m = re.fullmatch(r"/sfx/(builtin|custom|real)/([\w.-]+\.(wav|mp3|ogg|m4a|flac))", path, re.I)
                if not m:
                    return self.fail("not found", 404)
                return self.send_file(sfxlib.SFX_DIR / m.group(1).lower() / m.group(2))
            if method == "GET" and path.startswith("/music/"):
                name = path[len("/music/"):]
                if not re.fullmatch(r"[\w .()-]+\.(mp3|wav|ogg|m4a|flac)", name, re.I):
                    return self.fail("not found", 404)
                return self.send_file(MUSIC / name)
            if method == "GET" and path.startswith("/traceimg/"):        # pictures an AI was shown (🔎 Logs page)
                name = path[len("/traceimg/"):]
                if not re.fullmatch(r"[0-9a-f]{20}\.(png|jpg|webp)", name):
                    return self.fail("not found", 404)
                return self.send_file(ROOT / "logs" / "trace" / "img" / name, cache=True)
            if path.startswith("/api/"):
                import studiotrace
                with studiotrace.source(f"{method} {path}"):         # AI calls made right here are tagged with this
                    return self.api(method, path[5:].strip("/").split("/"))
            return self.fail("not found", 404)
        except ClientGone:
            raise                                     # nobody to answer: handle_one_request notes it
        except ValueError as exc:
            return self.fail(str(exc))
        except Exception as exc:
            logs.error(f"{method} {path}", exc)
            return self.fail(f"server error: {exc}", 500)

    def do_GET(self):
        self.route("GET")

    def do_POST(self):
        ASKED[id(self)] = time.monotonic()
        try:
            self.route("POST")
        finally:
            ASKED.pop(id(self), None)

    def do_PUT(self):
        self.route("PUT")

    def do_DELETE(self):
        self.route("DELETE")

    # ---- API
    def api(self, method, parts):
        head = parts[0]
        arg = parts[1] if len(parts) > 1 else None
        sub = parts[2] if len(parts) > 2 else None

        route = ROUTES.get(head)      # most areas live in their own module (web/<area>_web.py)
        if route:
            return importlib.import_module(route).handle(self, method, parts)

        if head == "meta" and method == "GET":
            return self.send_json({"catalog": catalog.as_dict(), "characters": S.character_ids(),
                                   "names": character_names(),
                                   "settings": S.public_settings(), "defaults": S.DEFAULTS,
                                   "presets": S.LOOK_PRESETS, "tints": S.TINTS, "effects": S.CAPTION_EFFECTS,
                                   "related": [persona.FINE.pattern, persona.KIN.pattern],
                                   "sfx": sfxlib.all_slots(),
                                   "network": {"lan": SERVER_INFO["lan"], "port": SERVER_INFO["port"],
                                               "urls": [f"http://{ip}:{SERVER_INFO['port']}" for ip in lan_addresses()]}})



















        if head == "plan":                            # the weekly plan: its state, or ▶ run it now
            import weekly
            if method == "GET":
                st = weekly.state()
                return self.send_json({**st, "plan": S.load_settings().get("plan") or {}})
            if method == "POST" and arg == "run":
                job = run_weekly_plan()
                return self.send_json(job.to_dict() if job else {"error": "no fresh ideas to make"})

        if head == "idle":                            # 🌙 idle auto-make: its state (top bar, Settings), the switch
            if method == "PUT":                       # only idle.on changes - the rest of the settings stay as saved
                cfg = S.load_settings()
                cfg.setdefault("idle", {})["on"] = bool((self.body_json() or {}).get("on"))
                S.save_settings(cfg)
                logs.event(f"IDLE AUTO-MAKE switched {'on' if cfg['idle']['on'] else 'off'}")
            return self.send_json(idle_info())
        if head == "gaming":                          # 🎮 gaming mode's switch (web/gaming.py)
            if method == "PUT":
                gaming.switch(bool((self.body_json() or {}).get("on")))
            return self.send_json(gaming.info())





        if head == "server" and arg == "update" and method == "GET":     # what an update would bring
            import update_web
            return self.send_json(update_web.check(ROOT))
        if head == "server" and arg in ("restart", "update") and method == "POST":   # Settings -> This PC -> Maintenance
            b = self.body_json()
            import update_web

            def open_jobs():
                slow = [x for x, since in list(ASKED.items()) if x != id(self) and time.monotonic() - since > 2]
                return [] if b.get("force") else [j for j in list(JOBS.values()) if j.status in ("queued", "running")] + slow
            updated = 0
            try:
                if arg == "update":                   # a refusal or a failed pull raises: no restart
                    updated = update_web.update(ROOT, open_jobs)
                elif open_jobs():
                    raise update_web.JobsOpen(len(open_jobs()))
            except update_web.JobsOpen as exc:
                return self.fail(f"{exc} job(s) are still running, or a script is being written - restarting stops them. Restart anyway?", 409)
            if arg == "update":
                if not updated:
                    return self.send_json({"ok": True, "updated": 0, "restarting": updated is None})
                logs.event(f"UPDATE: {updated} update(s) pulled")
            stopped = sum(j.status in ("queued", "running") for j in list(JOBS.values()))
            logs.event(f"RESTART requested ({stopped} job(s) stopped)")
            try:
                self.send_json({"ok": True, "stopped_jobs": stopped, "updated": updated})
                self.wfile.flush()
            finally:                                  # also when the browser has gone (a locked phone)
                threading.Thread(target=restart_app, daemon=True).start()
            return


        if head == "storage":        # Settings -> This PC -> Maintenance (web/storage_web.py)
            import storage_web
            busy = [j for j in JOBS.values() if j.status in ("queued", "running")]
            return storage_web.handle(self, method, parts[1:], root=ROOT, busy=busy)

        if head == "gif":            # the GIF page: video -> high-quality GIF (web/gif_web.py, pipeline/gif.py)
            import gif_web
            return gif_web.handle(self, method, parts[1:], submit=submit, Job=Job, root=ROOT)

        if head == "imported":       # imported real asset packs (web/imported_web.py, pipeline/imported.py)
            import imported_web
            return imported_web.handle(self, method, parts[1:], submit=submit, Job=Job, root=ROOT)

        if head == "trace":            # the 🔎 Logs page: everything a job / the app did (web/trace_web.py)
            import trace_web
            return trace_web.handle(self, method, parts[1:], JOBS)
        if head == "autoreply":        # 📸 Instagram comment-keyword auto-reply (web/autoreply_web.py)
            import autoreply_web
            return autoreply_web.handle(self, method, parts[1:])
        if head == "schedule":         # 📅 the post calendar (web/schedule_web.py, pipeline/schedule.py)
            import schedule_web
            return schedule_web.handle(self, method, parts[1:])
        if head == "cloud":            # cloud AI (OpenRouter): model list + key check (web/cloud_web.py)
            import cloud_web
            return cloud_web.handle(self, method, parts[1:])

        if head == "status":           # the status dot / panel in the top bar (web/status_web.py)
            import status_web
            return status_web.handle(self, method, parts[1:], root=ROOT, jobs=JOBS)
        if head == "client-error" and method == "POST":   # the web page's own errors (web/js/core.js reportError)
            b = self.body_json() or {}
            msg = " ".join(str(b.get("message") or "?").split())[:300]
            stack = "\n".join(str(b.get("stack") or "").splitlines()[:6])[:1200]
            logs.event(f"PAGE ERROR on #{str(b.get('page') or '')[:30]}: {msg}"
                       + (f" (after: {str(b.get('action') or '')[:80]})" if b.get("action") else "")
                       + (f"\n{stack}" if stack else ""))
            return self.send_json({"ok": True})
        if head == "ideas":          # trending topics -> video ideas (web/ideas_web.py, pipeline/ideas.py)
            import ideas_web
            return ideas_web.handle(self, method, parts[1:], submit=submit, Job=Job, root=ROOT, jobs=JOBS)
        if head == "anims":          # animations as data (web/anims_web.py, pipeline/animlib.py + animgen.py)
            import anims_web
            return anims_web.handle(self, method, parts[1:], submit=submit, Job=Job, root=ROOT)

        if head == "actors":         # extra people for scenes (web/actors_web.py, pipeline/actors.py)
            import actors_web
            return actors_web.handle(self, method, parts[1:], submit=submit, Job=Job, root=ROOT)

        if head == "jobs":
            if not arg:
                every = [JOBS[j] for j in reversed(JOB_ORDER)]
                open_ = [j for j in every if j.status in ("running", "queued")]      # all of them: 20 new ones in line hid the one being made
                return self.send_json([j.to_dict(log_from=10**9) for j in (open_ + [j for j in every if j not in open_])[:max(20, len(open_))]])
            if arg == "interrupted":                         # 🔁 jobs a restart stopped (web/jobsave.py)
                import jobsave
                if method == "GET":
                    return self.send_json({"jobs": jobsave.interrupted()})
                b = self.body_json() or {}
                ids = set(b["ids"]) if isinstance(b.get("ids"), list) else None
                if method == "POST" and sub == "dismiss":
                    n = len(jobsave.take(ids))
                    logs.event(f"INTERRUPTED JOBS dismissed: {n}")
                    return self.send_json({"ok": True, "dismissed": n})
                if method == "POST" and sub == "resume":
                    started = []
                    for e in jobsave.take(ids or set()):
                        if jobsave.alive(e.get("pid")):          # its old process somehow still runs: stop it first
                            jobsave.kill_old(e["pid"])
                        started.append(submit(revive(e)).to_dict(log_from=10**9))
                    logs.event(f"INTERRUPTED JOBS resumed: {len(started)}")
                    return self.send_json({"ok": True, "jobs": started})
                return self.fail("unknown", 404)
            if method == "POST" and sub == "retry":        # run a failed job again, same command and settings
                old = JOBS.get(arg)
                if not old:
                    return self.fail("no such job", 404)
                if old.status != "failed":
                    raise ValueError("only a failed job can be retried")
                return self.send_json(submit(Job(old.kind, old.title, old.cmd, old.on_done, dict(old.result), old.around)).to_dict())
            job = JOBS.get(arg)
            if not job:
                return self.fail("no such job", 404)
            if method == "POST" and sub in ("stop", "pause", "resume", "move"):    # the job panel's controls
                if sub == "stop":
                    stop_job(job)
                elif sub == "move":
                    move_job(job, (self.body_json() or {}).get("to", ""))
                else:
                    pause_job(job, sub == "pause")
                return self.send_json(job.to_dict(log_from=10**9))
            q = urlparse(self.path).query
            m = re.search(r"from=(\d+)", q)
            job.seen = job.seen or ("open=1" in q and job.status == "failed")
            return self.send_json(job.to_dict(int(m.group(1)) if m else 0))







        return self.fail("unknown API call", 404)


SERVER_INFO = {"lan": False, "port": 8765}


class StudioServer(ThreadingHTTPServer):
    """On Windows, SO_REUSEADDR lets a second copy bind a port that is already in use (two copies of the app would
    both listen and split the requests). Ask for the port exclusively instead, so a second start waits or fails."""
    if os.name == "nt":
        allow_reuse_address = False

        def server_bind(self):
            if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
                self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            super().server_bind()


def lan_addresses():
    ips = set()
    try:     # the address used to reach the internet = the one other devices on the LAN can reach
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ips.add(s.getsockname()[0])
        s.close()
    except OSError:
        pass
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            ips.add(info[4][0])
    except OSError:
        pass
    return sorted(ip for ip in ips if not ip.startswith(("127.", "169.254.")))


def restart_app():
    """Start a fresh copy of this server (same arguments), then let this one exit. The new copy waits for the port."""
    time.sleep(1.0)                                  # let the browser get its reply first
    logs.event("RESTART: starting a new copy of the app")
    # Windows: a hidden console + its own process group. NOT detached: a process with no console at all makes every
    # console program it starts (job scripts, Blender, ffmpeg) open its own window on the desktop.
    flags = (NO_WINDOW | 0x00000200) if os.name == "nt" else 0
    subprocess.Popen([sys.executable, str(WEB / "server.py")] + sys.argv[1:], cwd=ROOT,
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     creationflags=flags, close_fds=True)
    time.sleep(0.5)
    os._exit(0)


def main():
    import argparse
    ap = argparse.ArgumentParser(description="Low Poly Studio web app")
    ap.add_argument("--lan", action="store_true", help="also allow phones/tablets on your local network")
    ap.add_argument("--port", type=int, default=int(os.environ.get("PORT", "8765")))
    args = ap.parse_args()
    lan = args.lan or os.environ.get("LOWPOLY_LAN") == "1"
    host = "0.0.0.0" if lan else "127.0.0.1"
    SERVER_INFO.update(lan=lan, port=args.port)
    logs.setup()
    watchdog.no_quick_edit()                         # a click in the console window must not freeze the app
    for attempt in range(60):                        # after a restart the old copy may still hold the port for a moment
        try:
            srv = StudioServer((host, args.port), Handler)
            break
        except OSError:
            if attempt == 59:
                raise
            time.sleep(1)
    logs.prune()                                     # server-*.log, older than 90 days
    import update_web
    update_web.remember(ROOT)                        # ⬇ Update: tells new files from the version that's running
    logs.event(f"server started on {host}:{args.port} (logs in {logs.LOGS})")
    try:                                             # fact checks the last run was killed in
        import make_web
        make_web.drop_checks(ROOT / "build")
    except Exception as exc:
        print(f"[jobs] couldn't clear the cut-off fact checks: {exc}")
    try:                                             # 🔁 jobs the last run left open (a reboot): asked about in the app
        import jobsave
        n = jobsave.recover()
        if n:
            logs.event(f"INTERRUPTED JOBS: {n} job(s) were stopped by the restart - the app asks whether to resume them")
    except Exception as exc:
        print(f"[jobs] couldn't read the last run's jobs: {exc}")
    if any(not (sfxlib.BUILTIN / f"{n}.wav").exists() for n in sfxlib.SLOTS):    # a fresh install, or an update with new ones
        submit(Job("sfx", "Make the missing built-in sound effects", [sys.executable, "-u", str(PIPE / "sfx.py")]))
    print(f"Low Poly Studio running at http://127.0.0.1:{args.port}  (Ctrl+C to stop)")
    print(f"  logging to {logs.LOGS}  (requests, changes, jobs and job output)")
    if lan:
        for ip in lan_addresses():
            print(f"  On your phone (same Wi-Fi):  http://{ip}:{args.port}")
        print("  PIN: " + ("on" if current_pin() else "off - anyone on your network can use the app "
                                                     "(set one in Settings -> This PC -> Phone & PIN)"))
    threading.Thread(target=plan_loop, daemon=True).start()      # the weekly plan (Settings -> Making videos -> Auto-make)
    import videos_web
    threading.Thread(target=videos_web.warm_up, daemon=True).start()   # the first look at the Videos page
    threading.Thread(target=trace_loop, daemon=True).start()     # logs/trace, older than 30 days
    threading.Thread(target=gaming.loop, daemon=True).start()    # 🎮 Settings -> This PC -> Gaming mode
    threading.Thread(target=idle_loop, daemon=True).start()      # idle auto-make (Settings -> Making videos -> Auto-make)
    import autoreply_web
    threading.Thread(target=autoreply_web.loop, daemon=True).start()   # Instagram keyword DMs (Settings -> Posting -> 📸 Instagram)
    import schedule_web
    threading.Thread(target=schedule_web.loop, daemon=True).start()    # 📅 scheduled posts go out at their time
    watchdog.start(args.port)                                     # logs/hang-*.txt if it ever stops answering
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
