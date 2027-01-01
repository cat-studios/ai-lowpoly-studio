"""
Assets: props (made / sprites), effects, music, sound effects, voices.

Mounted by web/server.py under /api/assets, /api/props, /api/music, /api/sfx, /api/voices. `h` is the request
handler (server.Handler); server names are read as SV.<name> when a request comes in.
"""
from pathlib import Path
from urllib.parse import unquote
import json
import re
import subprocess
import sys

import catalog
import settings as S
import sfx as sfxlib

import server as SV


def prop_info(kind, d, used=None):
    """A made prop is a 3D model OR a 2D sprite (propgen.shown_as_sprite): "form", and the picture that shows it -
    the drawing for a sprite, the look check's render (<kind>.3d.png) for a 3D model."""
    import propgen
    img, img3 = SV.ROOT / "assets" / "props" / f"{kind}.png", SV.ROOT / "assets" / "props" / f"{kind}.3d.png"
    sprite = propgen.shown_as_sprite(d) and img.exists()
    return {"kind": kind, "name": d.get("name") or kind.replace("_", " "), "looks": d.get("looks", ""),
            "height": d.get("height"), "width": d.get("width"), "on": d.get("on") or "floor",
            "place": d.get("place"), "parts": len(d.get("parts", [])), "by": d.get("by", ""),
            "created": d.get("created") or 0, "explainer": bool(d.get("explainer")),
            "form": "sprite" if propgen.needs_picture(d) else "3d",
            "needs_picture": propgen.needs_picture(d),
            "sprite": f"/propimg/{kind}.png?v={int(img.stat().st_mtime)}" if sprite else None,
            "preview3d": f"/propimg/{kind}.3d.png?v={int(img3.stat().st_mtime)}" if img3.exists() else None,
            "made": made_pic(d), "made_unchecked": bool((d.get("made") or {}).get("unchecked")), "can_make_real": propgen.can_make_real(d),
            "verified": bool(d.get("verified")), "look_score": d.get("look_score"), "checked": d.get("checked"),
            "used_in": used if used is not None else []}


def made_pic(d):
    """The real 3D model's picture (Assets -> Imported -> Made 3D) when the prop was made real 3D, else None."""
    mid = ((d or {}).get("made") or {}).get("id")
    if not mid:
        return None
    p = SV.ROOT / "assets" / "imported" / "previews" / f"{mid}.png"
    return f"/impimg/{mid}.png?v={int(p.stat().st_mtime)}" if p.exists() else "/impimg/none.png"


def list_props():
    """AI-made props + which sets use them (newest first)."""
    import propgen
    usage = {}
    for js in SV.SETS_DIR.glob("[!.]*.json"):          # (not .hidden.json: a list)
        try:
            rec = json.loads(js.read_text(encoding="utf-8-sig"))
        except Exception:
            continue
        kinds = {p.get("kind") for p in rec.get("props", [])} & set((rec.get("custom_props") or {}).keys())
        for k in kinds:
            usage.setdefault(k, []).append({"id": rec.get("id", js.stem), "name": rec.get("name", js.stem)})
    out = [prop_info(k, d, usage.get(k, [])) for k, d in propgen.library().items()]
    out.sort(key=lambda p: -p["created"])
    return out


def fx_info(name, ov):
    import blender_fx
    import catalog
    base, eff = blender_fx.FX[name], blender_fx.effective(name, ov)
    prev = SV.ROOT / "assets" / "fx_previews"
    mp4, jpg = prev / f"{name}.mp4", prev / f"{name}.jpg"
    o = ov.get(name) or {}
    return {"name": name, "label": catalog.PARTICLES.get(name, name), "colors": eff["colors"],
            "default_colors": base["colors"], "amount": o.get("amount", 1.0), "speed": o.get("speed", 1.0),
            "size": o.get("size", 1.0), "count": eff["n"], "edited": bool(o),
            "video": f"/fxprev/{name}.mp4?v={int(mp4.stat().st_mtime)}" if mp4.exists() else None,
            "poster": f"/fxprev/{name}.jpg?v={int(jpg.stat().st_mtime)}" if jpg.exists() else None,
            "stale": bool(o) and mp4.exists() and blender_fx.OVERRIDES.exists()
                     and blender_fx.OVERRIDES.stat().st_mtime > mp4.stat().st_mtime}


EDGE_VOICES = None


def edge_voices():
    global EDGE_VOICES
    if EDGE_VOICES is None:
        try:
            import asyncio
            import edge_tts
            vs = asyncio.run(edge_tts.list_voices())
            EDGE_VOICES = sorted(({"name": v["ShortName"], "gender": v.get("Gender", ""),
                                   "locale": v.get("Locale", "")} for v in vs), key=lambda v: v["name"])
        except Exception:
            return []
    return EDGE_VOICES


# ------------------------------------------------------------------ Sound page
def _ep_sounds(ep):
    """What an episode file says about its sound (settings.glance)."""
    shots = ep.get("shots") or []
    named = {n for s in shots for n in (s.get("sfx") if isinstance(s.get("sfx"), list) else [s.get("sfx")])}
    for e in (e for s in shots for e in s.get("events") or []):
        named.add(e.get("sfx", (catalog.CAST_VERBS.get(e.get("do", "enter")) or [None])[-1]))
    return {"sfx": [n for n in named if isinstance(n, str) and n], "ambience": ep.get("ambience"), "music": ep.get("music"),
            "sets": list(dict.fromkeys([s.get("set") or ep.get("set", "cafe") for s in shots]))}


def _set_ambience(rec):
    return rec.get("ambience") or sfxlib.ambience_for(rec.get("theme"))


def sound_uses():
    """{slot or music path: in how many finished videos it is}, from the episode files. Not counted: what a render adds by
    itself (the cues, the thud of a fall) and skits, which bring their own sounds."""
    import setgen
    import videos_web
    cfg, out = S.load_settings(), {}
    for e in videos_web.list_episodes():
        ep = S.glance(SV.EPISODES / f"{e['id']}.json", _ep_sounds) if e["video"] else None
        if not ep:
            continue
        amb = cfg["sfx"].get("ambience", "auto") if ep["ambience"] is None else ep["ambience"]
        places = [amb]
        if amb == "auto":
            files = [(i, setgen.recipe_path(i)) for i in ep["sets"]]
            places = [(S.glance(f, _set_ambience) if f else None) or sfxlib.ambience_for(i) for i, f in files]
        music = cfg["audio"].get("default_music") if ep["music"] is None else ep["music"]
        for k in {*ep["sfx"], *(sfxlib.OLD_AMBIENCE.get(a, a) for a in places), music} - {None, ""}:
            out[k] = out.get(k, 0) + 1
    return out


def _sound_text(s, grouped):
    """What a sound is, in full. The label of one made for a set is the first 40 characters of its description (make_set)."""
    label, desc = s["label"].removeprefix("Ambience: "), s["description"].strip()
    if s["builtin"] or s["kind"] != "ambience":
        return label
    if desc.startswith(label):
        return desc
    return label.rpartition(" ")[0].rstrip(" ,;:-") + "\u2026" if len(label) == 40 and not grouped and " " in label else label


def sounds():
    """The library for the Sound page: how many videos use each, its whole text, and for a background the studio made for a
    set by itself `made_for` = the names of the places it is in now (None = any other sound). Nothing is changed on disk."""
    import setgen
    uses, own, places = sound_uses(), sfxlib.custom_slots(), {}
    for sid, rec in setgen.load_all().items():            # (kept in memory; hidden ones too: they can come back)
        if isinstance(rec.get("ambience"), str):
            places.setdefault(rec["ambience"], []).append(str(rec.get("name") or sid))
    out = []
    for s in sfxlib.list_library():
        grouped = "group" in own.get(s["slot"], {})         # added on this page: the user's own
        made = s["kind"] == "ambience" and not s["builtin"] and not grouped and (s["generated"] or s["credit"] or not s["custom"])
        out.append({**s, "used": uses.get(s["slot"], 0), "text": _sound_text(s, grouped), "made_for": places.get(s["slot"], []) if made else None})
    return out


def wave(h, files):
    """The picture of a sound's wave (sfx.wave_svg); the page asks for those on screen only."""
    try:
        return h.send_file(sfxlib.wave_svg(files, SV.FFMPEG), cache=True) if files else h.fail("not found", 404)
    except (OSError, subprocess.SubprocessError):
        return h.fail("not found", 404)


def free_recordings(h, method, rest):
    """Openverse, only ever asked by a tap on the page: POST {q, place} -> {results, closed}; /listen {q, id} -> {url};
    /keep {q, id, label, group, words} -> {slot}; GET /<file>[/wave]."""
    import openverse
    sub = rest[0] if rest else ""
    if method == "GET" and re.fullmatch(r"[0-9a-f-]{8,40}\.(mp3|wav|ogg|m4a|flac)", sub):
        return wave(h, [openverse.KEPT / sub]) if rest[1:] == ["wave"] else h.send_file(openverse.KEPT / sub)
    if method != "POST":
        return h.fail("not found", 404)
    b = h.body_json()
    q = str(b.get("q") or "")[:100]
    if not openverse.words(q):
        raise ValueError("Say it in an English word or two, like \"door creak\".")
    if not sub:
        if not sfxlib.openverse_on():
            raise ValueError("Free recordings are switched off in Settings, under Sound & voice.")
        try:
            found = openverse.search(q)
        except openverse.Closed as exc:
            return h.send_json({"results": [], "closed": exc.until})
        except Exception as exc:
            SV.logs.event(f"OPENVERSE: no answer ({exc.__class__.__name__})")
            raise ValueError("The site with the free recordings doesn't answer. Try again later.") from None
        want = openverse.words(q)
        found = sorted(found, key=lambda r: -openverse.score(r, want, bool(b.get("place"))))
        return h.send_json({"closed": 0, "results": [{"id": r["id"], "title": r.get("title") or "Without a name",
                                                      "seconds": round((r.get("duration") or 0) / 1000, 1)} for r in found]})
    rec = openverse.recorded(q, str(b.get("id")))
    if sub == "listen" and rec:
        try:
            return h.send_json({"url": f"/api/sfx/free-recordings/{openverse.listened(rec).name}"})
        except Exception:
            raise ValueError("This recording couldn't be loaded. Try another one.") from None
    if sub == "keep":
        return h.send_json({"slot": sfxlib.keep_recording(q, str(b.get("id")), str(b.get("label") or ""), b.get("group"),
                                                          str(b.get("words") or ""), SV.FFMPEG)})
    return h.fail("not found", 404)


# ------------------------------------------------------------------ Assets page
def stock_list():
    """🧱 Stock props: made by hand in code, never by AI / ComfyUI."""
    import stock_props
    prev = SV.ROOT / "assets" / "stock" / "previews"
    def img(name):
        f = prev / f"{name}.png"
        return f"/stockimg/{name}.png?v={int(f.stat().st_mtime)}" if f.exists() else None
    out = []
    for e in stock_props.catalogue():
        vs = e["variants"]
        e["picture"] = img(e["id"])
        e["variant_pictures"] = [{"name": v, "picture": img(e["id"] if i == 0 else f"{e['id']}__{v}")}
                                 for i, v in enumerate(vs)]
        out.append(e)
    return out


def assets_api(h, method, arg, rest):
    import propgen
    import blender_fx
    sub = rest[0] if rest else ""
    if arg == "stock" and method == "GET":
        return h.send_json(stock_list())
    if arg == "retry":                                         # made 3D models that were refused or stayed plain
        if method == "GET" and not sub:
            return h.send_json(propgen.to_retry())
        if method == "POST" and sub in propgen.to_retry():
            cmd = [sys.executable, "-u", str(SV.PIPE / "propgen.py"), "retry", sub]
            return h.send_json(SV.submit(SV.Job("props", f"Try {sub.replace('_', ' ')} in real 3D again", cmd)).to_dict())
        return h.fail("no such model", 404)
    if arg == "props":
        if method == "GET" and not sub:
            return h.send_json(list_props())
        if method == "POST" and sub == "make3d_all":           # 🧊 every prop built from shapes, one job
            n = sum(1 for d in propgen.library().values() if propgen.can_make_real(d))
            cmd = [sys.executable, "-u", str(SV.PIPE / "propgen.py"), "make3d", "all"]
            return h.send_json(SV.submit(SV.Job("props", f"Make {n} props real 3D", cmd)).to_dict())
        if not re.fullmatch(r"[a-z0-9_]+", sub or ""):
            raise ValueError("bad prop name")
        lib = propgen.library()
        if sub not in lib:
            return h.fail("no such prop", 404)
        if method == "PUT" and len(rest) == 1:
            b, d = h.body_json(), lib[sub]
            if isinstance(b.get("looks"), str):
                d["looks"] = b["looks"].strip()[:200]
            if isinstance(b.get("name"), str) and b["name"].strip():
                d["name"] = b["name"].strip()[:60]          # shown name only: its id (kind) keeps sets working
                d["renamed"] = True
            for k, lo, hi in (("height", 0.05, 12.0), ("width", 0.03, 15.0)):
                if b.get(k) not in (None, ""):
                    d[k] = round(max(lo, min(hi, float(b[k]))), 2)
            if b.get("on") in ("floor", "table", "wall"):
                d["on"] = b["on"]
                d["size_checked"] = True
            if b.get("form") == "3d" and d.get("parts"):      # back to its 3D shapes (Assets: Use the 3D model)
                d["complex"], d["form"] = False, "3d"
            if b.get("form") == "shapes":                     # back to its own shapes (the model stays in Made 3D)
                d.pop("made", None)
                d.setdefault("form", "3d")                    # your choice: no render makes it a model by itself again
            if "verified" in b:                               # ✅ your say over the AI's look score
                propgen.set_verified(d, bool(b["verified"]))
            propgen._save(d)
            return h.send_json({"ok": True, "prop": prop_info(sub, d)})
        if method == "POST" and rest[1:] == ["make3d"]:       # 🧊 Make it real 3D (TRELLIS 2, model3d.py)
            cmd = [sys.executable, "-u", str(SV.PIPE / "propgen.py"), "make3d", sub]
            return h.send_json(SV.submit(SV.Job("props", f"Make {sub.replace('_', ' ')} real 3D", cmd)).to_dict())
        if method == "POST" and rest[1:] == ["redraw"]:
            b = h.body_json()
            cmd = [sys.executable, "-u", str(SV.PIPE / "propgen.py"), "redraw", sub]
            if b.get("looks"):
                cmd.append(str(b["looks"])[:200])
            return h.send_json(SV.submit(SV.Job("props", f"Redraw {sub}", cmd)).to_dict())
    if arg == "fx":
        ov = blender_fx.overrides()
        if method == "GET" and not sub:
            return h.send_json([fx_info(n, ov) for n in blender_fx.FX])
        if method == "POST" and sub == "preview":
            names = [n for n in (h.body_json().get("names") or []) if n in blender_fx.FX]
            cmd = [sys.executable, "-u", str(SV.PIPE / "fx_preview.py"), *names]
            return h.send_json(SV.submit(SV.Job("fx", "Effect previews" + (f": {', '.join(names)}" if names else ""), cmd)).to_dict())
        if sub not in blender_fx.FX:
            return h.fail("no such effect", 404)
        if method == "PUT":
            b = h.body_json()
            cols = [c for c in (b.get("colors") or []) if isinstance(c, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", c)][:8]
            ov[sub] = {"colors": cols, **{k: round(max(0.1, min(4.0, float(b.get(k, 1.0)))), 2)
                                          for k in ("amount", "speed", "size")}}
        elif method == "DELETE":
            ov.pop(sub, None)
        else:
            return h.fail("unknown", 405)
        blender_fx.OVERRIDES.parent.mkdir(parents=True, exist_ok=True)
        blender_fx.OVERRIDES.write_text(json.dumps(ov, indent=1), encoding="utf-8")
        return h.send_json({"ok": True, "fx": fx_info(sub, ov)})
    return h.fail("unknown assets call", 404)


def handle(h, method, parts):
    head = parts[0]
    arg = parts[1] if len(parts) > 1 else None
    sub = parts[2] if len(parts) > 2 else None

    # ---- sets
    if head == "assets":         # the Assets page: AI-made props + particle effects
        return assets_api(h, method, arg, parts[2:])

    if head == "props":          # AI-made props (assets/props) that new sets reuse
        import propgen
        if method == "GET" and not arg:
            return h.send_json([{"kind": k, "looks": d.get("looks", ""), "parts": len(d.get("parts", [])),
                                    "height": d.get("height"), "place": d.get("place")}
                                   for k, d in sorted(propgen.library().items())])
        if method == "DELETE" and arg and re.fullmatch(r"[a-z0-9_]+", arg):
            f = propgen.LIB / f"{arg}.json"
            if f.exists():        # sets that already use it keep their own copy
                (propgen.LIB / ".trash").mkdir(exist_ok=True)
                st = SV.stamp()
                f.replace(propgen.LIB / ".trash" / f"{arg}-{st}.json")
                # its 3D picture goes with it (the drawing stays: sets using it point at that file)
                if (propgen.LIB / f"{arg}.3d.png").exists():
                    (propgen.LIB / f"{arg}.3d.png").replace(propgen.LIB / ".trash" / f"{arg}-{st}.3d.png")
            return h.send_json({"ok": True})

    if head == "music":
        if method == "GET" and arg and sub == "wave":
            return wave(h, [p for p in [SV.MUSIC / Path(arg).name] if p.is_file()])
        if method == "POST" and arg == "restore":      # Undo of a delete: {file, default} as it answered
            b = h.body_json()
            f = SV.MUSIC / ".trash" / Path(str(b.get("file") or "x")).name
            back = SV.MUSIC / f.name[len(SV.stamp()) + 1:]
            if not f.is_file() or back.exists():
                raise ValueError("It can't be put back: there is a track with that name again." if f.is_file() else "It isn't in the trash any more.")
            sfxlib.move(f, back)
            if b.get("default"):
                cfg = S.load_settings()
                cfg["audio"]["default_music"] = f"assets/music/{back.name}"
                S.save_settings(cfg)
            return h.send_json({"ok": True})
        if method == "GET":
            SV.MUSIC.mkdir(parents=True, exist_ok=True)
            default = S.load_settings()["audio"].get("default_music", "")
            out, uses = [], sound_uses()
            for p in sorted(SV.MUSIC.iterdir(), key=lambda p: p.name.lower()):
                if p.is_file() and p.suffix.lower() in (".mp3", ".wav", ".ogg", ".m4a", ".flac"):
                    rel = f"assets/music/{p.name}"
                    out.append({"name": p.name, "path": rel, "url": f"/music/{p.name}", "size": p.stat().st_size,
                                "default": rel == default, "used": uses.get(rel, 0)})
            return h.send_json(out)
        if method == "POST" and arg == "generate":
            b = h.body_json()
            cmd = [sys.executable, "-u", str(SV.PIPE / "music_gen.py"),
                   "--style", str(b.get("style") or "cheerful retro chiptune, video game, cute")[:300],
                   "--seconds", str(max(10, min(240, float(b.get("seconds") or 60)))),
                   "--engine", b.get("engine") if b.get("engine") in ("auto", "ace", "synth") else "auto"]
            if b.get("name"):
                cmd += ["--name", str(b["name"])[:40]]

            def done(job):
                name = next((l.split("=", 1)[1] for l in reversed(job.log) if l.startswith("MUSIC=")), None)
                job.result = {"music": f"assets/music/{name}" if name else None}
            return h.send_json(SV.submit(SV.Job("music", "Generate music", cmd, done)).to_dict())
        if method == "POST":
            fname = Path(unquote(h.headers.get("X-Filename") or "music.mp3")).name
            fname = re.sub(r"[^\w .()-]", "_", fname)
            if not re.fullmatch(r"[\w .()-]+\.(mp3|wav|ogg|m4a|flac)", fname, re.I):
                raise ValueError("music must be an mp3, wav, ogg, m4a or flac file")
            if (SV.MUSIC / fname).exists():
                stem, ext = fname.rsplit(".", 1)
                fname = f"{stem}-{SV.stamp()}.{ext}"
            h.body_to_file(SV.MUSIC / fname)
            return h.send_json({"name": fname, "path": f"assets/music/{fname}", "url": f"/music/{fname}"})
        if method == "DELETE" and arg:     # moves to assets/music/.trash
            f = SV.MUSIC / Path(arg).name
            gone = f"{SV.stamp()}-{f.name}" if f.exists() else ""
            if gone:
                (SV.MUSIC / ".trash").mkdir(exist_ok=True)
                sfxlib.move(f, SV.MUSIC / ".trash" / gone)
            cfg = S.load_settings()
            default = cfg["audio"].get("default_music") == f"assets/music/{f.name}"
            if default:
                cfg["audio"]["default_music"] = ""
                S.save_settings(cfg)
            return h.send_json({"ok": True, "undo": {"file": gone, "default": default} if gone else None})

    # ---- sound effects library
    if head == "sfx":
        if method == "GET" and not arg:
            return h.send_json(sounds())
        if arg == "free-recordings":
            return free_recordings(h, method, parts[2:])
        if method == "POST" and sub == "restore":          # Undo: {at} as the change answered
            sfxlib.put_back(arg, str(h.body_json().get("at")))
            return h.send_json({"ok": True})
        if method == "POST" and arg == "regenerate":
            cmd = [sys.executable, "-u", str(SV.PIPE / "sfx.py")]
            return h.send_json(SV.submit(SV.Job("sfx", "Regenerate built-in sound effects", cmd)).to_dict())
        if method == "POST" and arg == "slots":
            b = h.body_json()
            group = b.get("group") if b.get("group") in sfxlib.GROUPS else None
            kind = "ambience" if group == "places" or b.get("kind") == "ambience" else "oneshot"
            called = str(b.get("name") or b.get("label") or "").strip()
            name = sfxlib.slot_name(called, kind == "ambience")
            if name in sfxlib.all_slots() and sfxlib.path_for(name):
                if called.isascii():
                    raise ValueError("There is a sound with that name already. Give it another one.")
                name = sfxlib.free_name(name)                # (two names in other letters can become the same)
            sfxlib.add_custom_slot(name, b.get("label", ""), b.get("words", ""), kind, group)
            if b.get("generate"):       # make the sound right away from the description
                cfg = S.load_settings()
                sfxlib.generate_sound(name, b.get("description") or b.get("label") or name, kind == "ambience",
                                      SV.FFMPEG, cfg["ollama"] if cfg["sets"]["use_ollama"] else None)
            return h.send_json({"slot": name})
        if arg not in sfxlib.all_slots():
            raise ValueError("unknown sound effect slot")
        if method == "GET" and sub == "wave":
            own = sfxlib.custom_file(arg)
            return wave(h, [own] if own else sfxlib.builtin_takes(arg))
        if method == "PUT" and not sub:                    # one of your own effects to another group
            sfxlib.set_group(arg, h.body_json().get("group"))
            return h.send_json({"ok": True})
        if method == "POST" and sub == "generate":
            b, cfg = h.body_json(), S.load_settings()
            s = sfxlib.all_slots()[arg]
            desc = (b.get("description") or "").strip() or f"{s['label']} ({s['words']})"
            out = sfxlib.generate_sound(arg, desc, s["kind"] == "ambience", SV.FFMPEG,
                                        cfg["ollama"] if cfg["sets"]["use_ollama"] else None)
            return h.send_json({"undo": json.loads(out.with_suffix(".json").read_text(encoding="utf-8"))["was"]})
        if method == "POST" and not sub:    # upload your own sound for this slot
            ext = Path(unquote(h.headers.get("X-Filename") or "x.wav")).suffix.lower()
            if ext not in sfxlib.AUDIO_EXT:
                raise ValueError("sound must be wav, mp3, ogg, m4a or flac")
            new = h.body_to_file(sfxlib.CUSTOM / f".{arg}.upload{ext}")     # (the old one only goes when the new one is here)
            at = sfxlib.to_trash(arg)
            sfxlib.move(new, sfxlib.CUSTOM / f"{arg}{ext}")
            return h.send_json({"undo": at})
        if method == "DELETE" and not sub:     # remove one of YOUR slots entirely (files go to .trash)
            if sfxlib.all_slots()[arg]["builtin"]:
                raise ValueError("built-in sounds can't be removed - upload or generate a replacement instead")
            return h.send_json({"undo": sfxlib.to_trash(arg, whole=True)})
        if method == "DELETE" and sub == "custom":   # back to the built-in sound (upload kept in .trash)
            return h.send_json({"undo": sfxlib.to_trash(arg)})

    if head == "voices" and arg == "edge":
        return h.send_json(edge_voices())
    if head == "voices" and arg == "kokoro":           # 🎙 the light offline voices (pipeline/kokoro_tts.py)
        import kokoro_tts
        if method == "POST" and sub == "install":     # tools/kokoro-venv + the model (~1 GB), as a job
            job = SV.Job("voice", "Install Kokoro voices",
                         [sys.executable, "-u", str(SV.PIPE / "kokoro_setup.py")])
            return h.send_json(SV.submit(job).to_dict())
        installed = (SV.ROOT / "tools" / "kokoro-venv" / "Scripts" / "python.exe").exists()
        return h.send_json({"installed": installed, "voices": [{"name": k, "label": v} for k, v in kokoro_tts.VOICES.items()]})
    return h.fail("unknown API call", 404)
