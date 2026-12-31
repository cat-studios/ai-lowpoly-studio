"""
API for actors (extra people for scenes), mounted by web/server.py under /api/actors. The logic lives in
pipeline/actors.py; this module only handles the requests.

    GET    /api/actors            -> {actors: [...], models: {rigs: [...], imported: [...]}}
    POST   /api/actors            -> body = an actor (no id): creates one; returns it
    PUT    /api/actors/<id>       -> body = an actor: updates it
    DELETE /api/actors/<id>       -> moves the actor's file to assets/actors/.trash
    POST   /api/actors/say        -> {text, voice, name, role, kind, look}: a voice test line (a job); the default
                                     voice = the automatic one the render would pick (actors.role_voice)
    POST   /api/actors/<id>/voice-ref -> body = audio (X-Filename): assets/voices/actor_<id>.wav (the old one kept with a
                                     stamp), the actor's voice becomes the local clone of it; returns {voice}
    POST   /api/actors/<id>/model -> body = a VRoid .vrm (X-Filename): made into assets/actors/rigs/<id>.blend like a
                                     main character (prepare_character.py), the actor becomes kind "rigged" (a job)
"""
import json
import re
import shutil
import sys
import time
from pathlib import Path

import shown


def _stamp():
    return time.strftime("%Y%m%d-%H%M%S")


def _import_vrm_job(aid, vrm, root, submit, Job):
    """VRM -> assets/actors/rigs/<id>.blend (the same preparation as a main character), then the actor is rigged
    with it and gets a preview picture."""
    import actors as AC
    from run_episode import BLENDER_DEFAULT, tool
    root = Path(root)
    blend = vrm.with_suffix(".blend")
    cmd = [tool("blender", "BLENDER", BLENDER_DEFAULT), "-b", "--factory-startup", "--python-exit-code", "1", "--python",
           str(root / "pipeline" / "prepare_character.py"), "--", str(vrm), "--out", str(blend)]

    def done(job):
        a = AC.get(aid) or {"name": aid}
        rel = str(blend.relative_to(root)).replace("\\", "/")
        a = AC.save({**a, "kind": "rigged", "model": rel, "clothes": None}, aid=aid)      # (an answer about the model before is gone)
        job.result = {"actor": aid, "model": rel}
        _draw(aid, a or {}, rel, root, submit, Job)
    return Job("import", f"Import {vrm.name} -> actor {aid}", cmd, done)


def _draw(aid, a, rel, root, submit, Job):
    """A picture of an uploaded model, only when it's sure to have clothes: a base is never drawn as it is."""
    if "/rigs/" in rel and shown.is_base(rel, root, a.get("clothes")) is False:
        submit(Job("import", f"Actor preview: {a.get('name', aid)}",
                   [sys.executable, "-u", str(Path(root) / "pipeline" / "character_preview.py"), "--actor", aid]))


def _picture(a, root):
    """A picture for the card: rigged actors use their character's preview, imported ones the model's picture."""
    if a["kind"] == "rigged" and a.get("model"):
        stem = Path(a["model"]).stem
        rig = root / "assets" / "actors" / "rigs" / f"{stem}.preview.png"      # an uploaded VRoid actor
        if "/rigs/" in a["model"]:
            return f"/actorimg/{stem}.preview.png?v={int(rig.stat().st_mtime)}" if shown.own_picture(a["model"], rig, root, a.get("clothes")) else None
        import closet_web                  # one of your characters: a base only in a picture of what they wear
        return closet_web.look(stem)["picture"]
    if a["kind"] == "imported" and a.get("model_id"):
        img = root / "assets" / "imported" / "previews" / f"{a['model_id']}.png"
        if img.exists():
            return f"/impimg/{a['model_id']}.png"
    return None


def handle(h, method, parts, *, submit, Job, root):
    import actors as AC
    arg = parts[0] if parts else ""

    if method == "GET" and not arg:
        out = []
        for a in AC.all_actors():
            out.append({**a, "picture": _picture(a, root), "ask": a["kind"] == "rigged" and shown.ask(a.get("model"), root, a.get("clothes"))})
        return h.send_json({"actors": out, "models": AC.model_choices()})

    if method == "POST" and not arg:
        return h.send_json(AC.save(h.body_json()))

    if method == "POST" and len(parts) > 1 and parts[1] == "voice-ref":
        import subprocess
        from urllib.parse import unquote
        import server as SV
        a = AC.get(arg)
        if not a or a.get("builtin"):
            return h.fail("no such actor (save it first)", 404)
        voices = root / "assets" / "voices"
        voices.mkdir(parents=True, exist_ok=True)
        fname = unquote(h.headers.get("X-Filename") or "voice.wav")
        tmp = voices / f".upload-{_stamp()}{Path(fname).suffix.lower()[:6]}"
        h.body_to_file(tmp)
        out = voices / f"actor_{arg}.wav"
        if out.exists():
            out.replace(voices / f"actor_{arg}-{_stamp()}.wav")
        r = subprocess.run([SV.FFMPEG, "-y", "-hide_banner", "-loglevel", "error", "-i", str(tmp),
                            "-ac", "1", "-ar", "48000", str(out)], capture_output=True, text=True,
                           creationflags=SV.NO_WINDOW)
        tmp.unlink(missing_ok=True)
        if r.returncode != 0:
            raise ValueError("could not read that audio file: " + r.stderr[-300:])
        voice = {**(a.get("voice") or {}), "engine": "local", "ref": f"assets/voices/actor_{arg}.wav"}
        voice = {k: x for k, x in voice.items() if k not in ("name", "rate", "pitch", "voice_id", "model")}
        AC.save({**a, "voice": voice}, aid=arg)
        return h.send_json({"voice": (AC.get(arg) or {}).get("voice") or voice})

    if method == "POST" and arg == "say":
        b = h.body_json()
        text = str(b.get("text") or "").strip()[:300] or "Hi! This is how I sound."
        v = b.get("voice") if isinstance(b.get("voice"), dict) and b["voice"].get("engine") else dict(AC.ACTOR_VOICE)
        v = {k: str(x) for k, x in v.items()}
        if {**AC.ACTOR_VOICE, **v} == AC.ACTOR_VOICE:      # automatic: what a video would give them
            v = AC.role_voice(b.get("name") or "", b.get("role") or "", None,
                              (b.get("look") or {}) if b.get("kind") == "generic" else None)
        out = root / "output" / "voice_test_actor.wav"
        cmd = [sys.executable, "-u", str(root / "pipeline" / "run_episode.py"), "--say", text, "--voice",
               json.dumps(v), "--out", str(out)]
        job = Job("voice", f"Voice test: {b.get('name') or 'actor'}", cmd,
                  result={"audio": f"/media/{out.name}?t={int(time.time())}", "voice": v})
        return h.send_json(submit(job).to_dict())

    if method == "POST" and arg in ("guests", "keep"):
        # the people in a rendered video (build/<name>/resolved.json, where the render wrote how each one looked)
        # -> keep one as a regular: same body, colours, height and voice in later videos
        import run_episode as R
        b = h.body_json() or {}
        eid = str(b.get("episode") or "")
        if not re.fullmatch(r"[\w.-]{1,120}", eid):
            raise ValueError("bad episode id")
        res = Path(root) / "build" / R.slug(eid) / "resolved.json"
        if not res.exists():
            raise ValueError("render this video first - the guests' looks are saved by the render")
        cast = json.loads(res.read_text(encoding="utf-8-sig")).get("cast") or {}
        people = {w: c for w, c in cast.items() if isinstance(c, dict)
                  and (c.get("type") == "person" or (c.get("def") or {}).get("person"))}
        if arg == "guests":
            have = {a["id"] for a in AC.all_actors()}
            return h.send_json({"guests": [{"who": w, "name": w.replace("_", " ").title(), "looks": c.get("looks", ""),
                                            "kept": AC.slug(w) in have} for w, c in people.items()]})
        who = str(b.get("who") or "")
        if who not in people:
            raise ValueError("no such person in that video")
        return h.send_json(AC.from_cast(who, people[who], name=str(b.get("name") or "").strip()[:60], episode=eid))

    if method == "PUT" and arg:
        if not re.fullmatch(r"[a-z0-9_]{1,48}", arg):
            raise ValueError("bad actor id")
        if not AC.get(arg) or arg in AC.BUILTIN_IDS:
            raise ValueError("no such actor")
        return h.send_json(AC.save(h.body_json(), aid=arg))

    if method == "POST" and arg and len(parts) > 1 and parts[1] == "model":
        from urllib.parse import unquote
        if not re.fullmatch(r"[a-z0-9_]{1,48}", arg) or not AC.get(arg) or arg in AC.BUILTIN_IDS:
            raise ValueError("save the actor first")
        fname = unquote(h.headers.get("X-Filename") or "model.vrm")
        if not fname.lower().endswith(".vrm"):
            raise ValueError("upload a .vrm file exported from VRoid Studio")
        if not shown.closet():
            raise ValueError("The closet isn't there yet, so the studio can't tell whether a model has clothes. This works after the next update.")
        rigs = Path(root) / "assets" / "actors" / "rigs"
        rigs.mkdir(parents=True, exist_ok=True)
        dest = rigs / f"{arg}.vrm"
        for old in (dest, dest.with_suffix(".blend")):              # keep the previous model, never overwrite it
            if old.exists():
                bak = rigs / ".trash"
                bak.mkdir(exist_ok=True)
                shutil.copy2(old, bak / f"{old.stem}-{_stamp()}{old.suffix}")
        h.body_to_file(dest)
        return h.send_json(submit(_import_vrm_job(arg, dest, root, submit, Job)).to_dict())

    if method == "POST" and arg and len(parts) > 1 and parts[1] == "clothes":      # the user's answer when the closet can't tell
        a, clothes = AC.get(arg), h.body_json().get("clothes")
        if not a or a["kind"] != "rigged" or not shown.ask(a.get("model"), root, a.get("clothes")):
            raise ValueError("The studio knows that about this model already.")
        if not isinstance(clothes, bool):
            raise ValueError("Does it have clothes, or is it a base?")
        a = AC.save({**a, "clothes": clothes}, aid=arg)
        _draw(arg, a, a["model"], root, submit, Job)
        return h.send_json(a)

    if method == "DELETE" and arg:
        if not re.fullmatch(r"[a-z0-9_]{1,48}", arg):
            raise ValueError("bad actor id")
        AC.remove(arg)
        return h.send_json({"ok": True})

    return h.fail("not found", 404)
