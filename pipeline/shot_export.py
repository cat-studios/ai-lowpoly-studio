"""
One shot of a video for the editor's 3D view (web/shot3d_web.py): Blender builds it, shot_read.py reads it out.

    python pipeline/shot_export.py <episode file> <shot, 0-based>        -> build/shot3d/<key>/shot.json + shot.bin

The scene is the finished video's own (its build/<name>/scene.blend) as long as nothing changed since. Else its place is built
again without rendering (run_episode --preview 3d): nothing new is made, no AI, no voice; what isn't there yet is a stand-in and
the page says so. The read-outs hold the user's models: they stay in build/ and go with "Free up disk space".
"""
import contextlib
import hashlib
import io
import json
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_episode as R  # noqa: E402
import settings as S  # noqa: E402
from progress import report  # noqa: E402

ROOT = R.ROOT
KEEP = 40                 # read-outs kept (about 4 MB each); the ones not opened for the longest time go
NOTES = ((r"isn't made yet - showing it in", "This place isn't made yet, so a similar one is shown."),
         (r"a simple stand-in|simple stand-in shape", "Something isn't made yet, so a simple shape stands in for it."),
         (r"the placeholder plays|a stand-in plays|using the placeholder", "A character has no clothes that work, so a stand-in plays."))
QUIET = threading.Lock()  # print is silenced for the whole server: two at once could leave it silent for good
GUESS = "The timing is a guess until the video is rendered."


class Sorry(Exception):
    """What went wrong, in a sentence for the page."""


def folder():
    return ROOT / "build" / "shot3d"


def _read(p):
    return json.loads(Path(p).read_text(encoding="utf-8-sig"))


def _code():
    names = [p for p in (ROOT / "pipeline").glob("blender_*.py")] + [ROOT / "pipeline" / f for f in R.PICTURE_CODE]
    return [p for p in names if p.exists()]


def _models(ep):
    """The model files of everyone in it, as the profiles name them."""
    cfg, over = S.load_settings(), ep.get("character")
    who = [over if isinstance(over, str) else (over or {}).get("id") or cfg["active_character"]]
    who += [c if isinstance(c, str) else c.get("id") for c in ep.get("co_stars") or []]
    out = []
    for cid in who:
        with contextlib.suppress(SystemExit, Exception):
            f = ROOT / (S.load_character(cid).get("model") or "")
            if f.is_file():
                out.append(f)
    return out


def rendered(p, ep, shot):
    """The finished video's scene for this shot: (scene.blend, first frame, frames, camera's number there, fps), None = there is
    none, or something of the picture changed since."""
    build = ROOT / "build" / R.slug(p.stem)
    try:
        tm, done = _read(build / "timing.json"), _read(build / "resolved.json")
        own = [i for i, s in enumerate(done["shots"]) if not s.get("bookend")]
        i = own[shot]
        t = tm["shots"][i]
        blend = build / f"scene{t['scene']}" / "scene.blend" if "scene" in t else build / "scene.blend"
        made = blend.stat().st_mtime
        if len(own) != len(ep["shots"]) or (ROOT / "output" / f"{R.slug(p.stem)}.mp4").stat().st_mtime < p.stat().st_mtime - 5 \
                or any(f.stat().st_mtime > made for f in _code() + _models(ep)):
            return None
        first = tm["shots"].index(next(x for x in tm["shots"] if x.get("scene") == t.get("scene")))
        return blend, t.get("lf0", t["f0"]), t["n"], i - first, tm["fps"]
    except (OSError, ValueError, KeyError, IndexError, TypeError, StopIteration):
        return None


def video_key(ep):
    """What the picture of this video depends on, before anything is worked out (run_episode.picture_key of the saved file)."""
    cfg, data = S.load_settings(), dict(ep)
    look = S.deep_merge(S.deep_merge(cfg["look"], S.LOOK_PRESETS.get(ep.get("look_preset") or "", {})), ep.get("look") or {})
    data["_look"] = [bool(look.get(k)) for k in ("dof", "glide", "soft_light")]
    data["_models"] = [str(f) for f in _models(ep)]
    data["_who"] = cfg["active_character"]
    places = {}
    for sid in {s.get("set") or ep.get("set", "cafe") for s in ep["shots"]}:
        with QUIET, contextlib.redirect_stdout(io.StringIO()):
            try:
                places[sid] = R.place_recipe(ep, sid)
            except (SystemExit, Exception):       # not made yet: its name is all there is
                places[sid] = None
    data["_place"] = places
    return R.picture_key({**data, "set": "cafe", "_set": ep.get("set"), "shots": [{**s, "set": "cafe", "_set": s.get("set")} for s in ep["shots"]]})


def key_of(p, shot):
    """The name of this shot's read-out as the video is now."""
    ep = _read(p)
    if not 0 <= shot < len(ep.get("shots") or []):
        raise Sorry("This shot isn't in the saved video any more. Save the video and open it again.")
    done = rendered(p, ep, shot)
    h = hashlib.sha1(f"{video_key(ep)}|{shot}|{done[0].stat().st_mtime_ns if done else ''}".encode())
    h.update((Path(__file__).with_name("shot_read.py")).read_bytes())
    return h.hexdigest()[:20]


def run(cmd, said=None):
    """A program of ours, its lines passed on (and into `said`) -> exit code."""
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, text=True,
                            encoding="utf-8", errors="replace", creationflags=0x08000000 if sys.platform == "win32" else 0)
    for line in proc.stdout:
        line = line.rstrip()
        if said is not None:
            said.append(line)
        if line.startswith("PROGRESS "):
            report(0.1 + 0.6 * float(line.split(" ")[1]), "Building the place")      # (its own words speak of voices and rendering)
        elif line:
            print(line, flush=True)
    proc.stdout.close()
    return proc.wait()


def built(p, ep, shot, key):
    """The shot's place built again, without rendering -> as rendered(), + what to tell."""
    build, mine = ROOT / "build" / f"{R.slug(p.stem)}__3d", None
    mark = build / "made.json"
    with contextlib.suppress(OSError, ValueError, KeyError, IndexError, TypeError):
        old = _read(mark)
        mine = old["notes"] if old["key"] == key and _where(build, shot)[0].exists() else None
    if mine is None:
        mark.unlink(missing_ok=True)
        said = []
        if run([sys.executable, "-u", str(ROOT / "pipeline" / "run_episode.py"), str(p), "--preview", "3d", "--shot", str(shot)], said):
            raise Sorry("The scene couldn't be built. Details shows why.")
        text = "\n".join(said)
        with contextlib.suppress(OSError):
            text += " a simple stand-in" if '"preview": true' in (build / "resolved.json").read_text(encoding="utf-8") else ""      # (propgen says nothing)
        mine = [GUESS] + [note for words, note in NOTES if re.search(words, text)]
        S.write_json(mark, {"key": key, "notes": mine})
    return _where(build, shot), mine


def _where(build, shot):
    tm, done = _read(build / "timing.json"), _read(build / "resolved.json")
    i = [i for i, s in enumerate(done["shots"]) if not s.get("bookend")][shot]
    t = tm["shots"][i]
    if "scene" not in t:
        return build / "scene.blend", t["f0"], t["n"], i, tm["fps"]
    first = next(k for k, x in enumerate(tm["shots"]) if x and x.get("scene") == t["scene"])
    return build / f"scene{t['scene']}" / "scene.blend", t["lf0"], t["n"], i - first, tm["fps"]


def tidy():
    """Only the KEEP last opened stay, and nothing half-made."""
    all_ = sorted((d for d in folder().iterdir() if d.is_dir()), key=lambda d: d.stat().st_mtime, reverse=True)
    for d in [d for d in all_ if d.name.endswith(".part") and d.stat().st_mtime < time.time() - 3600] + \
            [d for d in all_ if not d.name.endswith(".part")][KEEP:]:
        shutil.rmtree(d, ignore_errors=True)


def export(p, shot, truth=False):
    p, ep = Path(p), _read(p)
    key = key_of(p, shot)
    out = folder() / key
    if (out / "shot.json").exists() and not truth:
        return out
    try:
        blender = R.tool("blender", "BLENDER", R.BLENDER_DEFAULT)
    except SystemExit:
        raise Sorry("Blender isn't found on the studio's computer. The 3D view needs it, like every render.") from None
    report(0.05, "Building the place")
    have, notes = rendered(p, ep, shot), []
    if not have:
        have, notes = built(p, ep, shot, video_key(ep))
    blend, f0, n, number, _fps = have
    report(0.75, "Reading out the shot")
    part = folder() / f"{key}.part"
    shutil.rmtree(part, ignore_errors=True)
    part.mkdir(parents=True)
    said = []
    code = run([blender, "-b", "--factory-startup", str(blend), "--python-exit-code", "1", "--python", str(ROOT / "pipeline" / "shot_read.py"),
                "--", str(f0), str(n), str(number), str(part)] + (["--truth"] if truth else []), said)
    if code or not (part / "shot.json").exists():
        raise Sorry("The shot couldn't be read out of Blender. Details shows why.")
    meta = _read(part / "shot.json")
    if ep["shots"][shot].get("camera") == "fisheye":
        notes.append("The video bends this picture like a fisheye. Here it's straight.")
    S.write_json(part / "shot.json", {**meta, "notes": notes})
    shutil.rmtree(out, ignore_errors=True)
    part.replace(out)
    tidy()
    report(1.0, "Ready")
    return out


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    try:
        print(f"[3d] {export(sys.argv[1], int(sys.argv[2]), '--truth' in sys.argv)}")
    except Sorry as exc:
        print(f"SORRY {exc}")
        sys.exit(1)
