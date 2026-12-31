"""
Characters: profiles, VRM import, previews, reference voices.

Mounted by web/server.py under /api/characters. `h` is the request handler (server.Handler); server names are read
as SV.<name> when a request comes in.
"""
from pathlib import Path
from urllib.parse import unquote
import json
import os
import contextlib
import re
import shutil
import subprocess
import sys
import threading
import time

import closet_web
import persona
import settings as S
import shown

import server as SV


VOICES = SV.ROOT / "assets" / "voices"


BLENDER = os.environ.get("BLENDER", r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe")


def character_info(cid):
    prof = S.load_character(cid)
    model = SV.ROOT / prof["model"] if prof.get("model") else None
    info = {"profile": prof, "has_model": bool(model and model.exists()), "report": None, "bonds": persona.bonds(cid),
            "active": S.load_settings()["active_character"] == cid}
    rep = (model.with_suffix(".report.json") if model else None)
    if rep and rep.exists():
        r = json.loads(rep.read_text(encoding="utf-8-sig"))
        bones = list(r.get("bones", {}))
        keys = [k for m in r.get("meshes", {}).values() for k in m.get("shape_keys", [])]
        info["report"] = {
            "source": r.get("source"), "height_m": r.get("height_m"), "tris": r.get("tris_after"),
            "ears": [b for b in bones if "ear" in b.lower() and not b.endswith("_end")][:6],
            "tail_bones": [b for b in bones if "tail" in b.lower()][:6],
            "face_shapes": len(keys), "has_expressions": any(k.startswith("Fcl_ALL_") for k in keys),
        }
    ref = (prof.get("voice") or {}).get("ref")
    info["voice_ref_exists"] = bool(ref and (SV.ROOT / ref).exists())
    info.update(closet_web.look(cid), closet=bool(closet_web.module()), earlier=[e["stamp"] for e in earlier(cid)], new=waiting(cid),
                fitting=closet_web.fitting(cid), ask=shown.ask(prof.get("model"), SV.ROOT, prof.get("clothes")))
    return info


NO_CLOSET = "The closet isn't there yet, so the studio can't tell whether a model has clothes. This works after the next update."
PARTS = (".vrm", ".blend", ".report.json")      # a model: the export, what videos use, and what the page tells about it
KEPT = {**{p: p for p in PARTS}, ".preview.png": ".picture.png"}      # and its picture, under a name no page asks for: it may be of a base


def earlier(cid):
    """The models this character had before, newest first: [{"stamp", "files"}]. Only whole ones: whether a model is a base is
    read from its .vrm, so a .blend without its own .vrm could be shown without clothes. (Before 2026-12-31 the two were
    stamped one after the other: up to two minutes apart still belong together.)"""
    def stamped(end):
        found = ((m[1], p) for p in S.CHAR_DIR.glob(f"{cid}-*{end}") if (m := re.fullmatch(rf"{re.escape(cid)}-(\d{{8}}-\d{{6}}){re.escape(end)}", p.name)))
        return {s: (time.mktime(time.strptime(s, "%Y%m%d-%H%M%S")), p) for s, p in found}
    vrms, out = stamped(".vrm"), []
    for s, (at, blend) in stamped(".blend").items():
        near = min(vrms.values(), key=lambda v: abs(v[0] - at), default=None)
        if near and abs(near[0] - at) <= 120:
            more = {end: p for end in (".report.json", ".preview.png") if (p := S.CHAR_DIR / f"{cid}-{s}{KEPT[end]}").exists()
                    and (end == ".report.json" or p.stat().st_mtime >= blend.stat().st_mtime)}        # (an older picture isn't of this model)
            out.append({"stamp": s, "files": {".vrm": near[1], ".blend": blend, **more}})
    return sorted(out, key=lambda e: e["stamp"], reverse=True)


def swap_model(cid, files, clothes=None):
    """`files` {".vrm": path, ...} become the character's model; the one they had is kept under a new stamp. All of it or nothing."""
    stamp, done = SV.stamp(), []
    while any(S.CHAR_DIR.glob(f"{cid}-{stamp}.*")):          # two changes in one second
        time.sleep(0.2)
        stamp = SV.stamp()
    now = {end: S.CHAR_DIR / f"{cid}{end}" for end in KEPT}
    moves = [(p, S.CHAR_DIR / f"{cid}-{stamp}{KEPT[end]}") for end, p in now.items() if p.exists()] + [(p, now[end]) for end, p in files.items()]
    try:
        for a, b in moves:
            if b.exists():
                raise OSError(f"{b.name} is there already")
            a.replace(b)
            done.append((a, b))
    except OSError as exc:
        for a, b in reversed(done):
            b.replace(a)
        raise ValueError(f"The model couldn't be changed, a file is in use ({exc}). Nothing changed: try again in a moment.") from None
    os.utime(now[".blend"])                      # from now on: pictures made before are of another body (closet_web.pictures, shown.own_picture)
    if ".preview.png" in files:
        os.utime(now[".preview.png"])
    with S.CHANGING:
        prof = S.load_character(cid)
        prof["model"] = f"assets/characters/{cid}.blend"
        prof.pop("clothes", None)                # (that answer was about the other model)
        if isinstance(clothes, bool):
            prof["clothes"] = clothes
        S.save_character(cid, prof)


# ---- a new model waits in .new/ until "Use this one"; .ready = its import finished
def new_dir():
    return S.CHAR_DIR / ".new"


def is_open(cid):
    """An import of this character, or the first picture of their new model, is still waiting or running."""
    return next((j for j in list(SV.JOBS.values()) if cid in (j.result.get("imports"), j.result.get("tries")) and j.status in ("queued", "running")), None)


_LOCK, _HELD = threading.Lock(), set()


@contextlib.contextmanager
def held(cid):
    """One change of a character's model at a time, also while an upload is still coming in: refused when another one is open."""
    with _LOCK:
        if cid in _HELD or is_open(cid):
            raise ValueError("A model for this character is being added or drawn. Wait until that's done, or stop it in the job panel.")
        _HELD.add(cid)
    try:
        yield
    finally:
        with _LOCK:
            _HELD.discard(cid)


def not_fitting(cid):
    if closet_web.fitting(cid):                  # its pictures would show the body from before
        raise ValueError("Clothes are being fitted on them right now. Wait until that's done, or stop it in the job panel.")


def set_aside(cid):
    """What waits in .new/ goes to the trash: another model is uploaded, the old one stays, or the character goes."""
    files = [p for p in new_dir().glob(f"{cid}.*") if p.is_file()] if new_dir().is_dir() else []
    if files:
        bin_ = S.CHAR_DIR / ".trash" / f"{cid}-new-{SV.stamp()}"
        bin_.mkdir(parents=True, exist_ok=True)
        for p in files:
            p.replace(bin_ / p.name)


def new_clothes(cid):
    """What the user said about the waiting model: it has clothes (True), it's a base (False), or nothing yet (None)."""
    f = new_dir() / f"{cid}.clothes"
    return f.read_text(encoding="ascii") == "true" if f.exists() else None


def waiting(cid):
    """The new model that waits for a yes: {"state": "ask" | "drawing" | "ready" | "failed", "base", "picture", "job", "why"}, or None."""
    at, pic = new_dir(), new_dir() / f"{cid}.picture.png"
    if not all((at / f"{cid}{end}").exists() for end in (".ready", ".vrm", ".blend")):
        return None
    job, clothes = is_open(cid), new_clothes(cid)
    base = shown.is_base(at / f"{cid}.blend", clothes=clothes)
    if not job and shown.ask(at / f"{cid}.blend", clothes=clothes):
        return {"state": "ask", "base": None, "picture": None, "job": None, "why": ""}
    if job or not pic.exists():
        last = next((j for j in reversed(list(SV.JOBS.values())) if j.result.get("tries") == cid and j.status == "failed" and j.log), None)
        return {"state": "drawing" if job else "failed", "base": base, "picture": None, "job": job and job.to_dict(log_from=10 ** 9),
                "why": "" if job or not last else last.log[-1]}
    return {"state": "ready", "base": base, "picture": f"/newimg/{cid}.png?v={int(pic.stat().st_mtime)}", "job": None, "why": ""}


def draw_new(cid):
    cmd = [sys.executable, "-u", str(SV.PIPE / "new_body.py"), cid]
    return SV.submit(SV.Job("preview", f"New model for {S.load_character(cid)['name']}", cmd, result={"tries": cid}))


def first_picture(cid):
    SV.submit(SV.Job("preview", f"Character preview: {cid}", [sys.executable, "-u", str(SV.PIPE / "character_preview.py"), cid]))


def dress_again(cid):
    """Another body: what they wear is fitted on it, so there is a picture again."""
    look = closet_web.look(cid)
    if look["base"] and look["outfit"]:
        closet_web.fit(closet_web.module(), cid, look["outfit"])


def use_new(cid):
    """"Use this one": only a model that was seen (dressed) can take over."""
    got = waiting(cid)
    if not got or got["state"] != "ready" or got["base"] is None:
        raise ValueError("The new model has no picture yet, so it can't be used.")
    not_fitting(cid)
    at = new_dir()
    files = {end: at / f"{cid}{end}" for end in PARTS if (at / f"{cid}{end}").exists()}
    pic, drawn = at / f"{cid}.picture.png", at / f"{cid}.outfit"
    if not got["base"]:
        files[".preview.png"] = pic
    swap_model(cid, files, new_clothes(cid))
    outfit = drawn.read_text(encoding="utf-8") if got["base"] and drawn.exists() else None      # (they may have changed clothes since it was drawn)
    if outfit and any(o["id"] == outfit for o in closet_web.module().outfits()):      # a picture at once, the fitting makes the others
        front = closet_web.folder() / outfit / cid / "front.png"
        front.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(pic, front)
    dress_again(cid)
    set_aside(cid)


def imported(cid):
    """on_done of an import. A first model is used at once; another one waits, so it can be looked at before."""
    def done(job):
        at = new_dir()
        if not all((at / f"{cid}{end}").exists() for end in (".vrm", ".blend")):
            raise ValueError("The import made no model. Nothing changed.")
        if (S.CHAR_DIR / f"{cid}.blend").exists():
            (at / f"{cid}.ready").touch()
            if not shown.ask(at / f"{cid}.blend"):
                draw_new(cid)
            job.result = {"waits": cid}          # (the import is over: what is open now is the picture, or the question)
            return
        swap_model(cid, {end: at / f"{cid}{end}" for end in PARTS if (at / f"{cid}{end}").exists()})
        job.result = character_info(cid)
        if job.result["base"]:
            dress_again(cid)
        elif job.result["base"] is False:
            first_picture(cid)
    return done


def import_model_job(cid, vrm):
    cmd = [BLENDER, "-b", "--factory-startup", "--python-exit-code", "1", "--python", str(SV.PIPE / "prepare_character.py"), "--",
           str(vrm), "--out", str(vrm.with_suffix(".blend"))]
    return SV.Job("import", f"Import {vrm.name} -> {cid}", cmd, imported(cid), {"imports": cid})


def handle(h, method, parts):
    head = parts[0]
    arg = parts[1] if len(parts) > 1 else None
    sub = parts[2] if len(parts) > 2 else None

    # characters
    if head == "characters":
        if method == "GET" and not arg:
            return h.send_json([character_info(c) for c in S.character_ids()])
        if not S.valid_id(arg or ""):
            raise ValueError("character id must be lowercase letters, numbers, - or _")
        if method == "POST" and sub == "preview":         # one still of this character (pipeline/character_preview.py)
            if not (S.CHAR_DIR / f"{arg}.blend").exists():
                raise ValueError("this character has no model yet - import one first")
            base = closet_web.is_base(arg)
            if base is None:
                raise ValueError(NO_CLOSET if not closet_web.module() else "I can't tell whether this model wears clothes, so it isn't drawn.")
            if base:                                  # never without clothes: the closet dresses them for the picture
                outfit = closet_web.default_for(arg)
                if not outfit:
                    raise ValueError("Base model, needs an outfit")
                return h.send_json(closet_web.fit(closet_web.module(), arg, outfit).to_dict())
            cmd = [sys.executable, "-u", str(SV.PIPE / "character_preview.py"), arg]
            return h.send_json(SV.submit(SV.Job("preview", f"Character preview: {arg}", cmd)).to_dict())
        if method == "GET" and not sub:
            return h.send_json(character_info(arg))
        if method == "PUT" and not sub:
            prof = h.body_json()
            with S.CHANGING:
                if arg not in S.character_ids():
                    persona.forget(arg)
                now = S.load_character(arg)
                for k in ("outfit", "clothes"):           # chosen elsewhere: this page may be older than that choice
                    prof.pop(k, None)
                    if now.get(k) not in (None, ""):
                        prof[k] = now[k]
                prof["sheet"] = persona.changed(now, prof.get("sheet"))
                S.save_character(arg, prof)
            return h.send_json(character_info(arg))
        if method == "PUT" and sub == "relationships":    # {id of another character: {is, kiss}}: only the pairs that were changed
            h._logbody = ""                               # (who loves whom stays out of the log)
            persona.set_bonds(arg, h.body_json())
            return h.send_json(character_info(arg))
        if method == "DELETE" and not sub:      # never destroys: everything goes to assets/characters/.trash
            if arg == S.load_settings().get("active_character"):
                raise ValueError("that's the active character - make another one active first")
            if not (S.CHAR_DIR / f"{arg}.json").exists():
                return h.fail("no such character", 404)
            with held(arg):
                set_aside(arg)
                bin_ = S.CHAR_DIR / ".trash" / f"{arg}-{SV.stamp()}"
                bin_.mkdir(parents=True, exist_ok=True)
                mine = re.compile(rf"{re.escape(arg)}(\..+|-\d{{8}}-\d{{6}}(\.\w+)+)")     # catgirl.blend, catgirl-<stamp>.vrm
                moved = []
                for folder in (S.CHAR_DIR, VOICES):
                    for f in list(folder.glob(f"{arg}*")):
                        if f.is_file() and mine.fullmatch(f.name):
                            f.replace(bin_ / f.name)
                            moved.append(f.name)
            return h.send_json({"ok": True, "moved": moved, "trash": str(bin_.relative_to(SV.ROOT))})
        if method == "POST" and sub == "activate":
            cfg = S.load_settings()
            cfg["active_character"] = arg
            S.save_settings(cfg)
            return h.send_json({"ok": True})
        if method == "POST" and sub == "model":
            fname = unquote(h.headers.get("X-Filename") or "model.vrm")
            if not fname.lower().endswith(".vrm"):
                raise ValueError("upload a .vrm file exported from VRoid Studio")
            if not closet_web.module():
                raise ValueError(NO_CLOSET)
            with held(arg):                           # from before the first byte until its job is in the line
                there = (S.CHAR_DIR / f"{arg}.json").exists()
                set_aside(arg)
                new_dir().mkdir(exist_ok=True)        # beside the old one until you say yes: a failed import changes nothing
                dest = new_dir() / f"{arg}.vrm"
                h.body_to_file(dest)
                if not there:
                    persona.forget(arg)
                    S.save_character(arg, {"name": arg})
                elif not (S.CHAR_DIR / f"{arg}.json").exists():
                    set_aside(arg)
                    raise ValueError("This character was deleted meanwhile.")
                return h.send_json(SV.submit(import_model_job(arg, dest)).to_dict())
        if method == "POST" and sub == "earlier":       # put one of the models from before back
            stamp = str(h.body_json().get("stamp") or "")
            old = next((e for e in earlier(arg) if e["stamp"] == stamp), None)
            if not old:
                raise ValueError("That model isn't there any more.")
            with held(arg):
                not_fitting(arg)
                swap_model(arg, old["files"])
                dress_again(arg)
            return h.send_json(character_info(arg))
        if method == "POST" and sub == "clothes":       # the user's answer when the closet can't tell, about the waiting model or the one in use
            clothes = h.body_json().get("clothes")
            if not isinstance(clothes, bool):
                raise ValueError("Does it have clothes, or is it a base?")
            with held(arg):
                new = waiting(arg)
                if new and new["state"] == "ask":
                    (new_dir() / f"{arg}.clothes").write_text("true" if clothes else "false", encoding="ascii")
                    draw_new(arg)
                elif character_info(arg)["ask"]:
                    with S.CHANGING:
                        S.save_character(arg, {**S.load_character(arg), "clothes": clothes})
                    dress_again(arg)
                    if clothes:
                        first_picture(arg)
                else:
                    raise ValueError("The studio knows that about this model already.")
            return h.send_json(character_info(arg))
        if method == "POST" and sub == "new":           # the model that waits: use it, keep the old one, or draw it again
            do = h.body_json().get("do")
            with held(arg):
                if do == "use":
                    use_new(arg)
                elif do == "again" and waiting(arg):
                    draw_new(arg)
                elif do == "keep":
                    set_aside(arg)
                else:
                    raise ValueError("There is no new model waiting.")
            return h.send_json(character_info(arg))
        if method == "POST" and sub == "voice-ref":
            fname = unquote(h.headers.get("X-Filename") or "voice.wav")
            tmp = VOICES / f".upload-{SV.stamp()}{Path(fname).suffix.lower()[:6]}"
            h.body_to_file(tmp)
            out = VOICES / f"{arg}.wav"
            if out.exists():
                out.replace(VOICES / f"{arg}-{SV.stamp()}.wav")
            r = subprocess.run([SV.FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-i", str(tmp),
                                "-ac", "1", "-ar", "48000", str(out)], capture_output=True, text=True,
                               creationflags=SV.NO_WINDOW)
            tmp.unlink(missing_ok=True)
            if r.returncode != 0:
                raise ValueError("could not read that audio file: " + r.stderr[-300:])
            with S.CHANGING:
                prof = S.load_character(arg)
                prof["voice"] = {**(prof.get("voice") or {}), "engine": "local",
                                 "ref": f"assets/voices/{arg}.wav"}
                S.save_character(arg, prof)
            return h.send_json(character_info(arg))
        if method == "POST" and sub == "say":
            text = (h.body_json().get("text") or "").strip()[:300]
            if not text:
                raise ValueError("type something to say")
            out = SV.OUTPUT / f"voice_test_{arg}.wav"
            cmd = [sys.executable, "-u", str(SV.PIPE / "run_episode.py"), "--say", text, "--character", arg,
                   "--out", str(out)]
            job = SV.Job("voice", f"Voice test: {arg}", cmd,
                      result={"audio": f"/media/{out.name}?t={int(time.time())}"})
            return h.send_json(SV.submit(job).to_dict())
    return h.fail("unknown API call", 404)
