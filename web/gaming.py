"""🎮 Gaming mode: while you play, the studio leaves the PC alone, and carries on by itself afterwards.

`loop()` (a thread of the server) looks every few seconds whether a game is running: a game Windows knows (its own Game
Bar list) or a program from a game shop's folder, with a window open (Roblox stays in the background after you close it). While it's on, running jobs are frozen where they are, waiting ones
don't start (posting ones do: LIGHT), auto-make's scripts wait for this PC's AI, and Ollama and ComfyUI are asked to give
the graphics card's memory back. A job you paused stays paused; one you resume yourself runs on.
PUT /api/gaming {on} = the switch: on until you switch it off; off lasts until the game is closed.
"""
import json
import os
import re
import threading
import time
import urllib.parse
import urllib.request

import logs
import settings as S

LIGHT = {"instagram", "facebook", "youtube", "tiktok", "postiz", "stats",      # uploads and numbers: a pause would break them
         "cover"}                                                              # seconds, and a post after it needs the new one
LOOK_EVERY, FREE_EVERY = 5, 30
WAIT = 60                       # seconds after the game is gone (a restart of the game, its launcher)
FOLDERS = ("\\steamapps\\common\\", "\\epic games\\", "\\gog games\\", "\\gog galaxy\\games\\", "\\xboxgames\\",
           "\\riot games\\", "\\ea games\\", "\\ubisoft game launcher\\games\\")
NOT_GAMES = ("\\launcher\\", "\\riot client\\", "\\ue_", "\\steamworks shared\\", "\\steamvr\\", "redist", "crash",
             "wallpaper", "bongocat", "robloxstudio", "blender", "aseprite", "vtube studio", "obs64")
ANYTHING = {"java.exe", "javaw.exe", "python.exe", "pythonw.exe"}      # known by their full path only: they run other programs too

FREE = threading.Event()        # set = not gaming (auto-make's AI calls: hold)
FREE.set()
LOCK = threading.RLock()
STATE = {"force": None, "game": "", "seen": 0.0, "held": set()}        # force: your switch (None = goes by the game)


def active():
    return not FREE.is_set()


def hold(job_id):
    """Wait here while this auto-make job is frozen (one you resumed by hand works on)."""
    import server as SV
    while active() and ((job := SV.JOBS.get(job_id)) is None or job.paused_at is not None
                        or job.status in ("done", "failed")):
        if job and job.status in ("done", "failed"):           # stopped meanwhile: nobody waits for this script
            raise RuntimeError("its job was stopped")
        FREE.wait(2)


def known():
    """The programs Windows itself lists as games: full paths, lower case."""
    out = set()
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"System\GameConfigStore\Children") as kids:
            for i in range(winreg.QueryInfoKey(kids)[0]):
                try:
                    with winreg.OpenKey(kids, winreg.EnumKey(kids, i)) as k:
                        out.add(winreg.QueryValueEx(k, "MatchedExeFullPath")[0].lower())
                except OSError:                 # an entry without a program
                    pass
    except (ImportError, OSError):
        pass
    return out


def game_in(paths, games, ignore=""):
    """The name of the first game among these running programs (full paths, or only a name), or ""."""
    names = {g.rsplit("\\", 1)[-1] for g in games} - ANYTHING
    no = NOT_GAMES + tuple(w for w in (x.strip().lower() for x in re.split(r"[,\n]", ignore or "")) if w)
    for path in paths:
        low = path.lower()
        exe = low.rsplit("\\", 1)[-1]
        if (low in games or exe in names or any(f in low for f in FOLDERS)) and not any(w in low for w in no):
            m = re.search(r"\\steamapps\\common\\([^\\]+)\\", path, re.I)
            return m[1] if m else re.sub(r"\.exe$", "", path.rsplit("\\", 1)[-1], flags=re.I)
    return ""


def find_game(ignore=""):
    import proctree
    return game_in(proctree.programs(), known(), ignore)


def look(now=None):
    """One look: is a game running, and what follows from it."""
    now = time.monotonic() if now is None else now
    cfg = S.load_settings().get("gaming") or {}
    auto = cfg.get("auto", True)
    game = find_game(str(cfg.get("ignore") or "")) if auto else ""
    with LOCK:
        if game:
            STATE.update(game=game, seen=now)
        elif STATE["game"] and (not auto or now - STATE["seen"] >= WAIT):
            STATE["game"] = ""
        if not STATE["game"] and STATE["force"] is False:       # "off" was for the game that's closed now
            STATE["force"] = None
        apply()


def switch(on):
    with LOCK:
        STATE["force"] = True if on else False if STATE["game"] else None
        apply()


def apply():
    """Freeze or carry on, as the switch and the game say."""
    import server as SV
    with LOCK:
        on = STATE["force"] if STATE["force"] is not None else bool(STATE["game"])
        if on != active():
            logs.event("GAMING MODE on" + (f" ({STATE['game']})" if STATE["game"] else "") if on else "GAMING MODE off")
            (FREE.clear if on else FREE.set)()
            if on:
                threading.Thread(target=free_card, args=(True,), daemon=True).start()
        for job in list(SV.JOBS.values()):
            try:
                if on and job.status == "running" and job.proc is not None and job.kind not in LIGHT and job.id not in STATE["held"]:
                    STATE["held"].add(job.id)               # once: a job you resume yourself runs on
                    if job.paused_at is None:
                        SV.pause_job(job, True, by="game")
                elif not on and job.paused_by == "game":
                    SV.pause_job(job, False)
            except (OSError, ValueError) as exc:            # it ended just now
                logs.event(f"GAMING MODE: {job.title}: {exc}")
        if not on:
            STATE["held"].clear()
            with SV.LANE_LOCK:
                SV.LANE_LOCK.notify_all()


def free_card(comfy_too=False):
    """This PC's Ollama and ComfyUI give back the graphics card's memory (both finish what they're doing first)."""
    cfg = S.load_settings()
    import model3d
    model3d.free_card(cfg.get("ollama"))
    if comfy_too:
        try:
            import comfy
            url = comfy.find_server((cfg.get("comfy") or {}).get("url") or "")
            if url and urllib.parse.urlparse(url).hostname in ("127.0.0.1", "localhost"):
                urllib.request.urlopen(urllib.request.Request(
                    url.rstrip("/") + "/free", json.dumps({"unload_models": True, "free_memory": True}).encode(),
                    {"Content-Type": "application/json"}), timeout=10).close()
        except Exception as exc:
            logs.event(f"GAMING MODE: ComfyUI keeps its memory ({exc.__class__.__name__})")


def freeing():
    while True:
        time.sleep(FREE_EVERY)
        if active():
            try:
                free_card()
            except Exception as exc:
                logs.event(f"GAMING MODE: {exc.__class__.__name__}: {str(exc)[:200]}")


def loop():
    threading.Thread(target=freeing, daemon=True).start()
    while True:
        try:
            look()
        except Exception as exc:
            logs.event(f"GAMING MODE error: {exc.__class__.__name__}: {str(exc)[:200]}")
        time.sleep(LOOK_EVERY)


def info():
    return {"on": active(), "game": STATE["game"], "by_hand": STATE["force"] is True}
