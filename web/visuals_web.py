"""Pictures on cue for the editor (pipeline/visuals.py). Mounted by web/server.py under /api/visuals.

    POST /api/visuals/choose  {title, shots, captions} -> {visuals: {first shot's index: visual}, note}
    POST /api/visuals/draw    {visual, line, set, title, set_variant} -> a job, its result {line, visual} (visual: null until done)
    POST /api/visuals/upload  raw PNG / JPEG -> {file, note: ""}; its name (X-Filename) isn't used, shown at /visualimg/<name>
"""
import json
import re
import struct
import subprocess
import sys
import uuid

import settings as S
import visuals

import server as SV

MAX_BYTES, MAX_PIXELS, LONGEST = 20 * 2 ** 20, 64_000_000, 1024
MAX_LINE = 1000              # characters in a sentence: looking for numbers in a very long one took 39 s
TYPES = {b"\x89PNG\r\n\x1a\n": "png", b"\xff\xd8\xff": "jpg"}


def _ffmpeg(raw, ext, chain, *out):
    """ffmpeg over the uploaded bytes. The type is given, not guessed; anything broken or cut short is an error."""
    return subprocess.run(
        [SV.FFMPEG, "-nostdin", "-hide_banner", "-y", "-xerror", "-err_detect", "explode", "-max_pixels", str(MAX_PIXELS),
         "-f", {"png": "png_pipe", "jpg": "jpeg_pipe"}[ext], "-i", "pipe:0", "-vf", chain, "-frames:v", "1", *out],
        input=raw, capture_output=True, timeout=60, creationflags=SV.NO_WINDOW)


def keep(raw):
    """An uploaded picture under a new name: {file, note}. Turned upright, at most LONGEST wide and high, see-through margins off."""
    ext = next((e for magic, e in TYPES.items() if raw.startswith(magic)), None)
    if not ext:
        raise ValueError("use a PNG or JPG picture")
    folder = SV.ROOT / "assets" / "visuals"
    folder.mkdir(parents=True, exist_ok=True)
    dest, crop, pad = folder / f"{uuid.uuid4().hex[:12]}.png", "", ""
    broken = ValueError("that picture can't be opened: it is damaged, incomplete or far too big")
    try:
        if ext == "png":
            seen = _ffmpeg(raw, ext, "format=rgba,alphaextract,bbox=min_val=1", "-f", "null", "-")
            if seen.returncode:
                raise broken
            box = re.search(rb" w:(\d+) h:(\d+) crop=([\d:]+)", seen.stderr)
            if not box:
                raise ValueError("that picture is completely see-through")
            if tuple(map(int, box.groups()[:2])) != struct.unpack(">II", raw[16:24]):
                # one see-through pixel stays: blender_visuals knows a cut-out by its corner
                crop, pad = f"crop={box[3].decode()}:exact=1,", ",pad=iw+2:ih+2:1:1:black@0"
        made = _ffmpeg(raw, ext, f"{'format=rgba,' if ext == 'png' else ''}{crop}scale='min({LONGEST},iw)':'min({LONGEST},ih)'"
                                 f":force_original_aspect_ratio=decrease{pad}", str(dest))
    except (OSError, subprocess.TimeoutExpired):          # nobody looked at it, and half a file may be there
        dest.unlink(missing_ok=True)
        raise ValueError("that picture couldn't be checked, try again")
    if made.returncode or not dest.is_file():
        dest.unlink(missing_ok=True)
        raise broken
    return {"file": f"assets/visuals/{dest.name}", "note": ""}


def place_of(b):
    """{shape, style} of the board or screen the picture goes on, {} = it floats."""
    sid = b.get("set")
    if b["visual"]["where"] == "float" or not isinstance(sid, str) or not SV.ID_RE.fullmatch(sid):
        return {}
    import run_episode
    ep = {"set": sid, "title": str(b.get("title") or "")}
    if type(b.get("set_variant")) is int:
        ep["set_variant"] = b["set_variant"]
    try:
        run_episode.embed_set(ep)
        surface = visuals.surface_of(ep.get("set_recipe"))
    except (SystemExit, Exception) as exc:            # as the render does: then it floats
        print(f"[pictures] {sid} can't be looked at ({exc.__class__.__name__})")
        return {}
    return {"shape": [surface["w"], surface["h"]], "style": surface["style"]} if surface else {}


def short(line):
    if len(line) > MAX_LINE:
        raise ValueError(f"a sentence can be at most {MAX_LINE} characters")


def handle(h, method, parts):
    what = parts[1] if method == "POST" and len(parts) == 2 else None
    if what == "upload":
        n = int(h.headers.get("Content-Length") or 0)
        if not 0 < n <= MAX_BYTES:
            left = min(n, SV.MAX_UPLOAD)                  # read off, or the browser never gets to see why
            while left > 0 and (got := h.rfile.read(min(2 ** 20, left))):
                left -= len(got)
            raise ValueError(f"a picture can be at most {MAX_BYTES // 2 ** 20} MB")
        raw = h._raw_body if h._raw_body is not None else h.rfile.read(n)
        if len(raw) != n:
            raise ValueError("the upload was cut short - try again")
        return h.send_json(keep(raw))
    if what not in ("choose", "draw"):
        return h.fail("not found", 404)
    b = h.body_json()
    if not isinstance(b, dict):
        raise ValueError("send an object")
    if what == "choose":
        shots, captions, said = b.get("shots"), b.get("captions"), []
        if not isinstance(shots, list) or not all(isinstance(s, dict) for s in shots):
            raise ValueError("shots must be a list of shots")
        for _, _, line in visuals.lines(shots):
            short(line)
        got = visuals.choose(shots, str(b.get("title") or "")[:200], log=said.append,
                             captions=captions if isinstance(captions, dict) else None)
        return h.send_json({"visuals": got, "note": " ".join(said).replace("[pictures]", "").strip()})
    line = " ".join(str(b.get("line") or "").split())
    short(line)
    asked = b.get("visual")
    visual = visuals.clean(asked, line)
    if not visual or visual["kind"] not in visuals.SHAPES:
        if isinstance(asked, dict) and asked.get("kind") in visuals.SHAPES and not visuals.clean({**asked, "subject": "a thing"}, line):
            raise ValueError("Pick a word she says in this sentence. The picture appears on that word.")
        raise ValueError("That can't be drawn. Describe a plain thing, without names, brands or writing.")
    if len(visual["subject"]) > 200:
        raise ValueError("That description is too long. Use a few plain words.")
    visual.pop("file", None)
    job = SV.ROOT / "build" / "visuals" / f"{uuid.uuid4().hex[:12]}.json"
    job.parent.mkdir(parents=True, exist_ok=True)
    S.write_json(job, {"visual": visual, "line": line, **place_of({**b, "visual": visual})})

    def done(j):
        j.result["visual"] = next((json.loads(x[7:]) for x in reversed(j.log) if x.startswith("VISUAL=")), None)
    cmd = [sys.executable, "-u", str(SV.PIPE / "visuals.py"), "draw", str(job)]
    return h.send_json(SV.submit(SV.Job("visual", f"Picture: {visual['subject'][:60]}", cmd, done,
                                        {"line": line, "visual": None})).to_dict())
