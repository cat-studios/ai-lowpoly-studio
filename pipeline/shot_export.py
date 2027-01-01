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
import actors  # noqa: E402
import byhand  # noqa: E402
import closet  # noqa: E402
import run_episode as R  # noqa: E402
import settings as S  # noqa: E402
from progress import report  # noqa: E402

ROOT = R.ROOT
KEEP = 40                 # read-outs kept (about 4 MB each); the ones not opened for the longest time go
KEEP_BUILT = 3            # videos built again only for this view (build/<name>__3d, a scene.blend each)
NOTES = ((r"isn't made yet - showing it in", "This place isn't made yet, so a similar one is shown."),
         (r"the movement '.*' isn't made yet", "This movement isn't made yet: the video will show it."),
         (r"a simple stand-in|simple stand-in shape", "Something isn't made yet, so a simple shape stands in for it."),
         (r"the placeholder plays|a stand-in plays|using the placeholder", "A character has no clothes that work, so a stand-in plays."))
GUESS = "The timing is a guess until the video is rendered."
SAME = "Everything stands where it stands in the video."
LIGHT = "Light and colours are simpler here."
SAVING = ("render", "sets", "home", "pet")         # Settings that change what is built
QUIET = threading.Lock()  # print is silenced for the whole server: two at once could leave it silent for good


class Sorry(Exception):
    """What went wrong, in a sentence for the page."""


def folder():
    return ROOT / "build" / "shot3d"


def _read(p):
    return json.loads(Path(p).read_text(encoding="utf-8-sig"))


def _worn(cid, prof, ep):
    """What closet.dress would try on them, in its order, each with its version."""
    oids = ((ep.get("outfits") or {}).get(cid), prof.get("outfit"), closet._own(cid), closet.PLAIN)
    return [[oid, o.get("pattern"), o.get("version")] if (o := closet.get(oid)) else [oid] for oid in dict.fromkeys(oids) if oid]


# what of a profile is in the picture or in the view (blender_build: VRoidRig, build_catgirl's DEFAULT_LOOK); who they are and how they sound isn't
PICTURED = ("id", "name", "model", "clothes", "outfit", "camera_scale", "tail", "tail_color", "tail_tip", "ear_bones", "blush_color",
            "hair", "hair_style", "skin", "dress", "apron", "eyes", "shoes", "inner_ear", "mouth")


def _people(ep):
    """Everyone who can be in it as their files are now: profiles, actors, what they wear, their models."""
    cfg, over = S.load_settings(), ep.get("character")
    who = [over if isinstance(over, str) else (over or {}).get("id") or cfg["active_character"]]
    who += [c if isinstance(c, str) else c.get("id") for c in ep.get("co_stars") or []]
    out, files = [], []
    for cid in who:
        prof = {k: v for k, v in S.load_character(cid).items() if k in PICTURED}
        out.append([prof, _worn(cid, prof, ep)])
        files.append(prof.get("model"))
    if ep.get("cast"):                            # (who of them plays is decided by name and role: all of them count)
        for a in actors.all_actors():
            model = a.get("model") or ""
            out.append([{k: a.get(k) for k in ("id", "name", "role", "kind", "look", "height", "model", "model_id", "clothes")},
                        _worn(Path(model).stem, {}, ep) if model else []])
            files.append(model)
    for f in [ROOT / f for f in files if f and f != "placeholder"]:
        out += [str(x) for x in (f, f.with_suffix(".vrm")) if x.is_file()]      # (picture_key adds their dates)
    return out


def video_key(ep):
    """What the picture of this video depends on, before anything is worked out: run_episode.picture_key of the saved file, with
    everything it only names (places, people and their clothes, the settings a scene is built by). Not what was moved by hand."""
    ep = byhand.without(ep)
    cfg, data = S.load_settings(), dict(ep)
    look = S.deep_merge(S.deep_merge(cfg["look"], S.LOOK_PRESETS.get(ep.get("look_preset") or "", {})), ep.get("look") or {})
    audio, story = cfg.get("audio") or {}, cfg.get("story") or {}
    data["_set_by"] = [[bool(look.get(k)) for k in ("dof", "glide", "soft_light")], bool(R.pickup_rings_on(ep, cfg)), [cfg.get(k) for k in SAVING],
                       [audio.get(k) for k in ("lead", "tail_pad", "intro", "outro", "reactions")], story.get("simple", True)]
    data["_people"], data["_tags"] = _people(ep), byhand.TAGS
    places = {}
    for sid in {s.get("set") or ep.get("set", "cafe") for s in ep["shots"]}:
        with QUIET, contextlib.redirect_stdout(io.StringIO()):
            try:
                places[sid] = R._steady(R.place_recipe(ep, sid))      # (her room gets a souvenir after every video)
            except (SystemExit, Exception):       # not made yet: its name is all there is
                places[sid] = None
    data["_place"] = places
    data.pop("set_variants", None)                # (it's in the places: pinned as it stood, nothing changes)
    return R.picture_key({**data, "set": "cafe", "_set": ep.get("set"), "shots": [{**s, "set": "cafe", "_set": s.get("set")} for s in ep["shots"]]})


def key_at_render(path, asked, ep, before=()):
    """video_key for a render that is about to start: `asked` = the file as the render read it, `ep` = what it worked out. "" when the
    file was changed since by somebody else than the render itself (outfits, places and pictures it found): the scene isn't that video's.
    `before` = [(episode, its video_key then)] from earlier in this render: a place, a person or Settings changed since = "" too."""
    def own(x):
        x = R.picture_data(x)
        x = {k: v for k, v in x.items() if k not in ("outfits", "set")}
        for s in x["shots"]:
            s.pop("set", None)
            if isinstance(s.get("visual"), dict):
                s["visual"] = {k: v for k, v in s["visual"].items() if k not in ("kind", "file")}
        return x
    now = _read(path)
    shots = [s for s in ep["shots"] if not s.get("bookend")]
    if own(now) != own(asked) or len(shots) != len(now["shots"]) or now.get("set", "cafe") != ep.get("set", "cafe") \
            or any((ep.get("outfits") or {}).get(cid) != o for cid, o in (now.get("outfits") or {}).items() if cid in (ep.get("outfits") or {})):
        return ""
    for a, b in zip(now["shots"], shots):
        if a.get("set") and a["set"] != b.get("set") or isinstance(a.get("visual"), dict) and a["visual"].get("file") != (b.get("visual") or {}).get("file"):
            return ""
    return video_key(now) if all(video_key(e) == k for e, k in before) else ""


def rendered(p, ep, shot):
    """The finished video's scene for this shot: (scene.blend, first frame, frames, camera's number there, fps), None = there is
    none, or it isn't this video's as it is now (run_episode keeps the key beside it; a scene without one is from before that)."""
    build = ROOT / "build" / R.slug(p.stem)
    try:
        if (build / "video.key").read_text(encoding="utf-8").strip() != video_key(ep):
            return None
        have = _where(build, shot)
        return have if have[0].is_file() else None
    except (OSError, ValueError, KeyError, IndexError, TypeError, StopIteration):
        return None


def plain(p, have, key):
    """The finished video's scene without what was moved by hand in it (the view adds that itself): built again from the render's own
    notes, so its times are the video's. As rendered()."""
    blend, *where = have
    told = _read(blend.with_name("resolved.json"))
    if not byhand.moves_of(told):
        return have
    build = ROOT / "build" / f"{R.slug(p.stem)}__3d"
    mark, out = build / "made.json", build / "plain" / "scene.blend"
    key = f"{key} plain {blend.parent.name} {blend.stat().st_mtime_ns}"
    with contextlib.suppress(OSError, ValueError, KeyError):
        if _read(mark)["key"] == key and out.is_file():
            build.touch()
            return out, *where
    shutil.rmtree(build, ignore_errors=True)
    out.parent.mkdir(parents=True)
    (build / "resolved.json").write_text(json.dumps(byhand.without(told)), encoding="utf-8")       # (who is in it: people_in)
    (out.parent / "resolved.json").write_text(json.dumps({**byhand.without(told), "_no_render": True, "_resume_frames": False}), encoding="utf-8")
    code, said = R.run_blender(R.tool("blender", "BLENDER", R.BLENDER_DEFAULT), out.with_name("resolved.json"), out.parent / "frames", build / "blender.log", out)
    if code or "Traceback" in said or not out.is_file():
        print(said[-3000:])
        raise Sorry("The scene couldn't be built. Details shows why.")
    S.write_json(mark, {"key": key, "notes": []})
    return out, *where


# ---- nobody without clothes: what the scene holds is asked again, with today's answers (the user may have corrected one since)
def people_in(build):
    """[{model, id | actor}] of everyone with a model of their own in a built scene."""
    done = _read(build / "resolved.json")
    out = [{"model": c.get("model"), "id": c.get("id")} for c in [done.get("character") or {}, *(done.get("co_stars") or [])]]
    for c in (done.get("cast") or {}).values():
        if isinstance(c, dict) and c.get("actor_model"):
            out.append({"model": c["actor_model"], "id": out[0]["id"]} if c.get("self_of") else {"model": c["actor_model"], "actor": c.get("actor")})
    return out


def undressed(people):
    """The name of the first one who may not be shown: a base model, or nobody can tell. None = all fine."""
    for x in people:
        model = x.get("model") or "placeholder"
        if model == "placeholder" or Path(model).is_relative_to(closet.CLOSET / "fitted"):      # (the closet dressed it)
            continue
        prof = (actors.get(x["actor"]) or {}) if x.get("actor") else S.load_character(x.get("id") or "")
        if closet.base_of({"model": model, "clothes": prof.get("clothes")})[0] is not False or not Path(model).is_file():
            return prof.get("name") or "Somebody"
    return None


def usable(key):
    """This read-out is there and may still be shown."""
    try:
        d = folder() / key
        return (d / "shot.json").is_file() and undressed(_read(d / "people.json")) is None
    except (OSError, ValueError, AttributeError, TypeError):
        return False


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
        mine = ([SAME, LIGHT] if len(mine) == 1 else [LIGHT]) + mine      # (not with a stand-in in it)
        S.write_json(mark, {"key": key, "notes": mine})
    build.touch()                                 # (tidy keeps the last ones used)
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
    """Only the KEEP last opened stay, the KEEP_BUILT last built, and nothing half-made."""
    all_ = sorted((d for d in folder().iterdir() if d.is_dir()), key=lambda d: d.stat().st_mtime, reverse=True)
    built_ = sorted((d for d in (ROOT / "build").glob("*__3d") if d.is_dir()), key=lambda d: d.stat().st_mtime, reverse=True)
    for d in built_[KEEP_BUILT:] + [d for d in all_ if d.name.endswith(".part") and d.stat().st_mtime < time.time() - 3600] + \
            [d for d in all_ if not d.name.endswith(".part")][KEEP:]:
        shutil.rmtree(d, ignore_errors=True)


def put(part, out):
    """The finished folder under its own name, in place of an older one."""
    for k in range(50):
        try:
            shutil.rmtree(out, ignore_errors=True)
            part.replace(out)
            return
        except PermissionError:                   # Windows: a virus scanner is still looking at the new files
            if k == 49:
                raise
            time.sleep(0.1)


def export(p, shot, truth=False):
    p, ep = Path(p), _read(p)
    key = key_of(p, shot)
    out = folder() / key
    if usable(key) and not truth:
        return out
    try:
        blender = R.tool("blender", "BLENDER", R.BLENDER_DEFAULT)
    except SystemExit:
        raise Sorry("Blender isn't found on the studio's computer. The 3D view needs it, like every render.") from None
    report(0.05, "Building the place")
    have, notes, build = rendered(p, ep, shot), [SAME, LIGHT], ROOT / "build" / R.slug(p.stem)
    if not have or undressed(people_in(build)):
        build = ROOT / "build" / f"{R.slug(p.stem)}__3d"
        have, notes = built(p, ep, shot, video_key(ep))
    else:
        have = plain(p, have, video_key(ep))
    people = people_in(build)
    if who := undressed(people):
        raise Sorry(f"{who} has no clothes that work, so this shot isn't shown. Choose clothes for them on the Characters page, then open it again.")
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
    if any(ep["shots"][shot].get(k) for k in ("particles", "visual", "fire", "puff", "big")):
        notes.append("Smoke, sparkles and pictures find their place round who you move, and for your own camera, only in the video, not here.")
    notes.append("After a change the camera can stand a little higher in the video than here, so that nothing under a skirt shows. Once the video is made, you see it here too.")
    done = _read(build / "resolved.json")["shots"]           # the place's shots, by their number in the video (None = her room at the ends)
    numbers, scenes = [], [i.get("scene") if i else None for i in _read(build / "timing.json")["shots"]] if (build / "timing.json").exists() else []
    own = [i for i, s in enumerate(done) if not s.get("bookend")]
    for i in range(len(done)):
        if len(scenes) != len(done) or scenes[i] == scenes[own[shot]]:
            numbers.append(own.index(i) if i in own else None)
    timed = _read(build / "timing.json")["shots"] if (build / "timing.json").exists() else []        # (a camera the last render had to lift in this shot: byhand.higher)
    found = timed[own[shot]].get("hand_up") if len(timed) == len(done) and timed[own[shot]] else None
    told = (ep["shots"][shot].get("set") or ep.get("set", "cafe")) == (meta.get("place") or {}).get("place")
    S.write_json(part / "shot.json", {**meta, "notes": notes, "numbers": numbers, "own_place": told, "found": found,
                                       "who": [{**w, "known": w["kind"] == "set" or byhand.known(ep, w["who"])} for w in meta.get("who") or []]})
    S.write_json(part / "people.json", people)
    put(part, out)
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
