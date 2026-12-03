"""
Characters: profiles, VRM import, previews, reference voices.

Mounted by web/server.py under /api/characters. `h` is the request handler (server.Handler); server names are read
as SV.<name> when a request comes in.
"""
from pathlib import Path
from urllib.parse import unquote
import json
import os
import re
import shutil
import subprocess
import sys
import time

import settings as S

import server as SV


VOICES = SV.ROOT / "assets" / "voices"


BLENDER = os.environ.get("BLENDER", r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe")


def character_info(cid):
    prof = S.load_character(cid)
    model = SV.ROOT / prof["model"] if prof.get("model") else None
    info = {"profile": prof, "has_model": bool(model and model.exists()), "report": None,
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
    pic = S.CHAR_DIR / f"{cid}.preview.png"
    info["preview"] = f"/charimg/{cid}.preview.png" if pic.exists() else None
    return info


def import_model_job(cid, vrm):
    blend = S.CHAR_DIR / f"{cid}.blend"
    cmd = [BLENDER, "-b", "--factory-startup", "--python", str(SV.PIPE / "prepare_character.py"), "--",
           str(vrm), "--out", str(blend)]

    def done(job):
        prof = S.load_character(cid)
        prof["model"] = f"assets/characters/{cid}.blend"
        S.save_character(cid, prof)
        job.result = character_info(cid)
        # every character gets a preview as soon as it has a model
        pcmd = [sys.executable, "-u", str(SV.PIPE / "character_preview.py"), cid]
        SV.submit(SV.Job("preview", f"Character preview: {cid}", pcmd))
    return SV.Job("import", f"Import {vrm.name} -> {cid}", cmd, done)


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
            cmd = [sys.executable, "-u", str(SV.PIPE / "character_preview.py"), arg]
            return h.send_json(SV.submit(SV.Job("preview", f"Character preview: {arg}", cmd)).to_dict())
        if method == "GET" and not sub:
            return h.send_json(character_info(arg))
        if method == "PUT" and not sub:
            prof = h.body_json()
            S.save_character(arg, prof)
            return h.send_json(character_info(arg))
        if method == "DELETE" and not sub:      # never destroys: everything goes to assets/characters/.trash
            if arg == S.load_settings().get("active_character"):
                raise ValueError("that's the active character - make another one active first")
            if not (S.CHAR_DIR / f"{arg}.json").exists():
                return h.fail("no such character", 404)
            bin_ = S.CHAR_DIR / ".trash" / f"{arg}-{SV.stamp()}"
            bin_.mkdir(parents=True, exist_ok=True)
            mine = re.compile(rf"{re.escape(arg)}(\..+|-\d{{8}}-\d{{6}}\.\w+)")     # catgirl.blend, catgirl-<stamp>.vrm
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
            dest = S.CHAR_DIR / f"{arg}.vrm"
            if dest.exists():
                dest.replace(S.CHAR_DIR / f"{arg}-{SV.stamp()}.vrm")      # keep the previous export
            blend = S.CHAR_DIR / f"{arg}.blend"
            if blend.exists():
                shutil.copy2(blend, S.CHAR_DIR / f"{arg}-{SV.stamp()}.blend")  # and the previous model
            h.body_to_file(dest)
            if not (S.CHAR_DIR / f"{arg}.json").exists():
                S.save_character(arg, {"name": arg})
            return h.send_json(SV.submit(import_model_job(arg, dest)).to_dict())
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
