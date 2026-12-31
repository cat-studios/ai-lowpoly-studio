"""
Sets: the list, making / regenerating, picture / pattern / map sets, the layout editor, 3D views,
themes, her room, ComfyUI status.

Mounted by web/server.py under /api/sets, /api/themes, /api/comfy, /api/home. `h` is the request handler
(server.Handler); server names are read as SV.<name> when a request comes in.
"""
from pathlib import Path
from urllib.parse import unquote, urlparse
import json
import re
import shutil
import sys

import catalog
import comfy
import logs
import setgen
import settings as S
import sfx as sfxlib

import server as SV


IMP_PREFIX = "imp_"                     # a placed imported model is the prop kind "imp_<model id>"


HIDDEN_BUILTIN = {"liquid", "hill", "water", "fence", "rug"}


def _def_preview(kind, d):
    """The picture of a prop definition for the map editor and picker, or None."""
    if d.get("model"):
        mid = d["model"].get("id", "")
        return f"/impimg/{mid}.png" if mid and (SV.ROOT / "assets" / "imported" / "previews" / f"{mid}.png").exists() else None
    import propgen
    img, img3 = SV.ROOT / "assets" / "props" / f"{kind}.png", SV.ROOT / "assets" / "props" / f"{kind}.3d.png"
    if propgen.shown_as_sprite(d) and img.exists():
        return f"/propimg/{kind}.png?v={int(img.stat().st_mtime)}"
    return f"/propimg/{kind}.3d.png?v={int(img3.stat().st_mtime)}" if img3.exists() else None


def layout_choices():
    """Everything the map editor's picker offers: built-in shapes, made props (the library), imported models."""
    import imported
    import propgen
    out = []
    for k in sorted(set(setgen.PROPS) - HIDDEN_BUILTIN):
        out.append({"key": k, "label": k.replace("_", " "), "group": "built-in", "preview": None,
                    "height": None, "radius": 0.6, "pack": ""})
    for k, d in propgen.library().items():
        out.append({"key": k, "label": str(d.get("name") or k.replace("_", " ")), "group": "made",
                    "preview": _def_preview(k, d), "height": d.get("height"),
                    "radius": round(float(d.get("radius", 0.6)), 2), "pack": ""})
    for pack in imported.packs():
        for m in pack.get("models", []):
            if m.get("status") != "ok":
                continue
            width = max(m.get("width") or 0.0, m.get("depth") or 0.0, 0.3)
            out.append({"key": IMP_PREFIX + m["id"], "label": m["name"], "group": "imported",
                        "preview": _def_preview("", {"model": {"id": m["id"]}}),
                        "height": m.get("height") if m.get("height") and 0.005 <= m["height"] <= 12 else 1.2,
                        "radius": round(width / 2, 2), "pack": pack["name"]})
    return out


def _new_prop_def(kind):
    """The definition to store in a set when the editor adds a made prop or an imported model."""
    import imported
    import propgen
    if kind.startswith(IMP_PREFIX):
        d = imported.model_def(kind[len(IMP_PREFIX):], kind=kind)
        if d is None:
            raise ValueError(f"'{kind}' is not a ready imported model")
        return d
    lib = propgen.library()
    if kind in lib:
        return json.loads(json.dumps(lib[kind]))
    raise ValueError(f"'{kind}' can't be placed")


def set_layout(sid):
    """A scene's props for the map editor: where each one stands (metres), turned (radians), scaled, and how it looks."""
    path = setgen.recipe_path(sid)                  # a ready-made place too (saved as your own copy in sets/)
    if not path:
        raise ValueError("no such set")
    rec = _recipe_of(sid, path)
    custom = rec.get("custom_props") or {}
    picker = layout_choices()                       # scanned once: the library and every pack
    choices = {c["key"]: c for c in picker}
    props = []
    for i, p in enumerate(rec.get("props", [])):
        kind = str(p.get("kind"))
        liquid = kind == "liquid"
        d = custom.get(kind) or {}
        c = choices.get(kind) or {}
        radius = float(p.get("r", 1.5)) if liquid else float(d.get("radius", c.get("radius", 0.6)))
        label = d.get("name") or c.get("label") or kind.replace("_", " ")
        preview = _def_preview(kind, d) if d else c.get("preview")
        props.append({"i": i, "kind": kind, "label": str(label), "pos": p.get("pos", [0, 0]),
                      "rot": float(p.get("rot", 0.0)), "scale": float(p.get("scale", 1.0)),
                      "radius": round(radius, 2), "liquid": liquid, "preview": preview,
                      "height": d.get("height") or c.get("height"), "group": "imported" if d.get("model") else
                      ("made" if d else "built-in")})
    return {"id": sid, "name": rec.get("name", sid), "indoor": bool(rec.get("indoor")),
            "room": rec.get("room") if rec.get("indoor") else None, "props": props, "choices": picker,
            "marks": rec.get("marks", {})}


def _recipe_of(sid, src):
    """A set's recipe to edit: her room as it is now (the hand-built room + souvenirs, home.load), else the file."""
    import home
    if sid == home.HOME_ID and not home.old_room():
        return home.load()
    return json.loads(src.read_text(encoding="utf-8-sig"))


def save_set_layout(sid, body):
    """Save the edited positions. The old recipe is copied to sets/.trash first. A ready-made place is saved as your
    own copy in sets/<id>.json (it wins over the ready one; the repo's file is never written - a pull would clash)."""
    src = setgen.recipe_path(sid)
    if not src:
        raise ValueError("no such set")
    rec = _recipe_of(sid, src)
    rec.pop("souvenirs_only", None)                 # her room: your edit is kept as it is from now on (home.load)
    path = SV.SETS_DIR / f"{sid}.json"
    trash = SV.SETS_DIR / ".trash"
    trash.mkdir(exist_ok=True)
    shutil.copy2(src, trash / f"layout-{sid}-{SV.stamp()}.json")
    old = rec.get("props", [])
    custom = rec.get("custom_props") or {}
    out = []
    for item in body.get("props") or []:
        kind = str(item.get("kind") or "")
        if kind not in setgen.PROPS and kind != "liquid" and kind not in custom:
            custom[kind] = _new_prop_def(kind)      # a made prop or an imported model picked in the editor
        x, y = (max(-30.0, min(30.0, float(v))) for v in item["pos"][:2])
        base = {}
        i = item.get("i")
        if isinstance(i, int) and 0 <= i < len(old) and old[i].get("kind") == kind:
            base = dict(old[i])                     # keep the other settings of this prop (r, glow, z...)
        base.update({"kind": kind, "pos": [round(x, 2), round(y, 2)], "rot": round(float(item.get("rot", 0.0)), 4),
                     "scale": round(max(0.2, min(3.0, float(item.get("scale", 1.0)))), 3)})
        out.append(base)
    rec["props"] = out
    if custom:
        rec["custom_props"] = custom
    path.write_text(json.dumps(rec, indent=1), encoding="utf-8")
    return {"ok": True, "count": len(out)}


def map_source(arg, query):
    """The spot picker's map file: an upload (?file=, build/maps) or a map set's own source.bsp (/sets/<id>/mapview).
    Returns (path, set id or None)."""
    from urllib.parse import parse_qs
    if arg and arg != "mapview":
        if not re.fullmatch(r"[a-z0-9_]{1,80}", arg) or not (SV.SETS_DIR / arg / "source.bsp").exists():
            raise ValueError("that set wasn't made from a map")
        return SV.SETS_DIR / arg / "source.bsp", arg
    fname = Path(parse_qs(query).get("file", [""])[0]).name
    src = SV.ROOT / "build" / "maps" / fname
    if not fname.endswith(".bsp") or not src.exists():
        raise ValueError("upload the map again (the upload is gone)")
    return src, None


def list_sets():
    """All sets, newest first; `kind` = the Sets page tab (ready / map / pattern / made)."""
    out = []
    for sid, s in catalog.all_sets().items():
        img = setgen.preview_path(sid)
        rec, js = {}, setgen.recipe_path(sid) or SV.SETS_DIR / f"{sid}.json"
        if js.exists():
            try:
                rec = json.loads(js.read_text(encoding="utf-8-sig"))
            except Exception:
                pass
        indoor = rec.get("indoor", sid == "cafe")
        light = rec.get("light") or ("night" if rec.get("night") else "day")
        out.append({"id": sid, "name": s["name"], "description": rec.get("description") or s["description"],
                    "marks": list(s["marks"]), "builtin": sid in catalog.SETS, "kind": s.get("kind") or "made",
                    "ready": s.get("kind") == "ready" and sid not in catalog.SETS,
                    "edited": bool(rec.get("ready")) and not rec.get("souvenirs_only") and (SV.SETS_DIR / f"{sid}.json").exists(),
                    "has_3d": (SV.SETS_DIR / f"{sid}.glb").exists(),
                    "preview": f"/setimg/{img.name}?v={int(img.stat().st_mtime)}" if img.exists() else None,
                    "props": len(rec.get("props", [])), "textures": list((rec.get("textures") or {}).keys()),
                    "where": "inside" if indoor else "outside", "light": light, "style": rec.get("style") or "classic",
                    "ambience": rec.get("ambience") or "",
                    "map": (rec.get("map") or {}).get("source") or "",      # made from a Source map (bsp_set.py)
                    "updated": rec.get("created") or (js.stat().st_mtime if js.exists() else 0)})
    order = {"ready": 0, "map": 1, "pattern": 2, "made": 3}
    # ready places A-Z, the rest newest first
    out.sort(key=lambda s: (order.get(s["kind"], 3), s["name"].lower() if s["kind"] == "ready" else "",
                            0 if s["kind"] == "ready" else -float(s["updated"] or 0)))
    return out


def trash_made():
    """Sets page -> Made sets -> 🧹 (the user, 2026-12-05: "remove the currently generated sets to clean it up"):
    every generated set (kind made - not the ready places, maps, pattern worlds or her room) -> sets/.trash/
    cleared-made-<stamp>/ with its preview, 3D file and textures. Nothing is deleted for good; videos made in them
    can be re-rendered only after moving the files back."""
    import home
    if any(j.status in ("queued", "running") and j.kind in ("set", "render", "preview") for j in SV.JOBS.values()):
        raise ValueError("a set or a video is being made - try again when it's done")
    dest = SV.SETS_DIR / ".trash" / f"cleared-made-{SV.stamp()}"
    moved = []
    for sid, s in catalog.all_sets().items():
        if s.get("kind") != "made" or sid in catalog.SETS or sid == home.HOME_ID:
            continue
        js = SV.SETS_DIR / f"{sid}.json"
        if not js.exists():
            continue
        dest.mkdir(parents=True, exist_ok=True)
        for f in (js, SV.SETS_DIR / f"{sid}.png", SV.SETS_DIR / f"{sid}.glb", SV.SETS_DIR / sid):
            if f.exists():
                f.replace(dest / f.name)
        moved.append(sid)
    logs.event(f"SETS CLEARED: {len(moved)} made set(s) -> {dest.name if moved else '-'}")
    return {"ok": True, "moved": len(moved), "folder": str(dest.relative_to(SV.ROOT)) if moved else ""}


def set_job(args, title):
    cmd = [sys.executable, "-u", str(SV.PIPE / "make_set.py")] + args

    def done(job):
        sid = next((l.split("=", 1)[1] for l in reversed(job.log) if l.startswith("SET_ID=")), None)
        job.result = {"set": sid}
    return SV.Job("set", title, cmd, done)


def handle(h, method, parts):
    head = parts[0]
    arg = parts[1] if len(parts) > 1 else None
    sub = parts[2] if len(parts) > 2 else None

    if head == "sets":
        if method == "GET" and not arg:
            return h.send_json(list_sets())
        if method == "POST" and arg == "starter":        # "Generate 3 Starter Sets" (pipeline/starter_sets.py)
            cmd = [sys.executable, "-u", str(SV.PIPE / "starter_sets.py"), "3"]
            return h.send_json(SV.submit(SV.Job("set", "Generate 3 starter sets", cmd)).to_dict())
        if method == "POST" and arg == "from-image":     # a scene copied from a picture (pipeline/make_set.py --image)
            fname = Path(unquote(h.headers.get("X-Filename") or "picture.png")).name
            ext = Path(fname).suffix.lower()
            if ext not in (".png", ".jpg", ".jpeg", ".webp"):
                raise ValueError("use a PNG, JPG or WEBP picture")
            refs = SV.ROOT / "build" / "set_refs"
            dest = refs / f"{SV.stamp()}-{SV.slug(Path(fname).stem)}{ext}"
            h.body_to_file(dest)
            idea = unquote(h.headers.get("X-Idea") or "").strip()[:200]
            args = ["--image", str(dest)] + (["--idea", idea] if idea else [])
            return h.send_json(SV.submit(set_job(args, f"Scene from picture: {idea or fname}")).to_dict())
        if method == "POST" and arg == "from-map":       # a Source map (.bsp) upload: its places to centre on
            import bsp_convert
            fname = Path(unquote(h.headers.get("X-Filename") or "map.bsp")).name
            if Path(fname).suffix.lower() != ".bsp":
                raise ValueError("use a Source engine map (.bsp) - Garry's Mod, Half-Life 2...")
            dest = SV.ROOT / "build" / "maps" / f"{SV.stamp()}-{SV.slug(Path(fname).stem)}.bsp"
            h.body_to_file(dest)
            try:
                b = bsp_convert.Bsp(dest.read_bytes())
                found = {"info": bsp_convert.info(b), "spots": bsp_convert.spots(b)}
            except bsp_convert.BspError as exc:
                dest.unlink(missing_ok=True)
                raise ValueError(str(exc))
            return h.send_json({"file": dest.name, "name": Path(fname).stem, **found})
        if method == "POST" and arg == "pattern":        # a trippy pattern world (pipeline/opart_set.py)
            import opart_set
            b = h.body_json()
            args = ["--kind", b.get("kind") if b.get("kind") in opart_set.KINDS else "swirl",
                    "--palette", b.get("palette") if b.get("palette") in opart_set.PALETTES else "mono",
                    "--shape", b.get("shape") if b.get("shape") in opart_set.SHAPES else "dome",
                    "--change-every", str(max(0, min(20, int(b.get("change_every", 4) or 0))))]
            if str(b.get("name") or "").strip():
                args += ["--name", str(b["name"]).strip()[:40]]
            cmd = [sys.executable, "-u", str(SV.PIPE / "opart_set.py")] + args

            def done_pat(job):
                job.result = {"set": next((l.split("=", 1)[1] for l in reversed(job.log)
                                           if l.startswith("SET_ID=")), None)}
            return h.send_json(SV.submit(SV.Job("set", f"Pattern world: {b.get('name') or b.get('kind') or 'swirl'}",
                                             cmd, done_pat)).to_dict())
        if method == "GET" and (arg == "mapview" or parts[2:3] == ["mapview"]):   # the spot picker's map
            src, this = map_source(arg, urlparse(h.path).query)
            import bsp_view
            import bsp_convert
            try:
                data = bsp_view.cached(src)
                if this is None:                         # the upload's stamp off: "yard.bsp"
                    source = re.sub(r"^\d{8}-\d{6}-", "", src.name)
                else:
                    rec0 = json.loads((SV.SETS_DIR / f"{this}.json").read_text(encoding="utf-8-sig"))
                    source = (rec0.get("map") or {}).get("source") or src.name
                recs = []
                for js in SV.SETS_DIR.glob("[!.]*.json"):          # (not .hidden.json: a list)
                    try:
                        rec = json.loads(js.read_text(encoding="utf-8-sig"))
                    except Exception:
                        continue
                    if rec.get("theme") == "map" and (rec.get("map") or {}).get("source") == source:
                        recs.append({**rec, "id": js.stem})
                pins = bsp_view.pins(bsp_convert.Bsp(src.read_bytes()), recs, data["floors"])
            except bsp_convert.BspError as exc:
                raise ValueError(str(exc))
            return h.send_json({**{k: v for k, v in data.items() if k != "key"}, "pins": pins,
                                   "source": source, "set": this})
        if method == "POST" and arg == "from-map-make":  # cut the chosen region into a set (pipeline/bsp_set.py)
            b = h.body_json()
            if b.get("from_set"):                        # another spot of a map you already made a set from
                sid = str(b["from_set"])
                if not re.fullmatch(r"[a-z0-9_]{1,80}", sid) or not (SV.SETS_DIR / sid / "source.bsp").exists():
                    raise ValueError("that set wasn't made from a map")
                src = SV.SETS_DIR / sid / "source.bsp"
                rec0 = json.loads((SV.SETS_DIR / f"{sid}.json").read_text(encoding="utf-8-sig"))
                extra = ["--source-name", str((rec0.get("map") or {}).get("source") or "map.bsp")]
            elif b.get("set"):                           # a new region of a map set's own source.bsp
                sid = str(b["set"])
                if not re.fullmatch(r"[a-z0-9_]{1,80}", sid) or not (SV.SETS_DIR / sid / "source.bsp").exists():
                    raise ValueError("that set wasn't made from a map")
                src, extra = SV.SETS_DIR / sid / "source.bsp", ["--replace", sid]
            else:
                fname = Path(str(b.get("file") or "")).name
                src, extra = SV.ROOT / "build" / "maps" / fname, []
                if not fname.endswith(".bsp") or not src.exists():
                    raise ValueError("upload the map again (the upload is gone)")
            args = [str(src), "--center", re.sub(r"[^0-9a-z:,. -]", "", str(b.get("center") or "spawn"))[:60]]
            for k in ("radius", "height", "turn"):
                if b.get(k) not in (None, ""):
                    args += [f"--{k}", str(float(b[k]))]
            if b.get("light") in ("day", "sunset", "night"):
                args += ["--light", b["light"]]
            if b.get("name"):
                args += ["--name", str(b["name"])[:40]]
            if b.get("props") is False:
                args.append("--no-props")
            cmd = [sys.executable, "-u", str(SV.PIPE / "bsp_set.py")] + args + extra

            def done(job):
                job.result = {"set": next((l.split("=", 1)[1] for l in reversed(job.log)
                                           if l.startswith("SET_ID=")), None)}
            title = f"Set from map: {b.get('name') or src.stem}"
            return h.send_json(SV.submit(SV.Job("set", title, cmd, done)).to_dict())
        if method == "GET" and parts[2:3] == ["map"] and re.fullmatch(r"[a-z0-9_]{1,80}", arg or ""):
            import bsp_convert                           # a map set: its source's places + the current region
            src = SV.SETS_DIR / arg / "source.bsp"
            if not src.exists():
                raise ValueError("that set wasn't made from a map")
            b = bsp_convert.Bsp(src.read_bytes())
            rec = json.loads((SV.SETS_DIR / f"{arg}.json").read_text(encoding="utf-8-sig"))
            return h.send_json({"set": arg, "name": rec.get("name"), "light": rec.get("light"),
                                   "region": rec.get("map") or {}, "info": bsp_convert.info(b),
                                   "spots": bsp_convert.spots(b)})
        if method == "POST" and arg == "generate":
            b = h.body_json()
            args = []
            if b.get("idea"):
                args += ["--idea", str(b["idea"])[:200]]
            if b.get("ai") in ("auto", "off"):
                args += ["--ai", b["ai"]]
            if b.get("where") in ("inside", "outside", "air"):
                args += ["--where", b["where"]]
            if b.get("light") in ("day", "sunset", "night"):
                args += ["--light", b["light"]]
            if b.get("name"):
                args += ["--name", str(b["name"])[:40]]
            if b.get("comfy") in ("required", "auto", "off"):
                args += ["--comfy", b["comfy"]]
            if b.get("theme") and re.fullmatch(r"[a-z0-9_]{1,40}", str(b["theme"])):
                args += ["--theme", str(b["theme"])]          # auto / random / generated / a theme id
            if b.get("style") in ("base", "palette", "judged", "classic"):
                args += ["--style", b["style"]]               # how it's made (set styles A, B, C, classic)
            title = f"New set: {b['idea'][:30]}" if b.get("idea") else "New random set"
            return h.send_json(SV.submit(set_job(args, title)).to_dict())
        if method == "POST" and arg == "trash_made":     # 🧹 move every set the studio generated to sets/.trash
            return h.send_json(trash_made())
        if arg == "missed":                               # places videos wanted that no ready place fits
            import missed_places
            if method == "GET":
                sets = catalog.all_sets()
                missed_places.seed(sets)
                return h.send_json({"places": missed_places.top(20, sets)})
            if method == "POST" and sub == "hide":
                return h.send_json({"ok": missed_places.hide(str((h.body_json() or {}).get("key") or ""))})
        if method == "POST" and arg == "unhide":         # bring back hidden ready places / the Cafe / Park
            setgen.unhide()
            return h.send_json({"ok": True})
        if not re.fullmatch(r"[a-z0-9_]{1,80}", arg or ""):
            raise ValueError("bad set id")
        if method == "GET" and sub == "model.glb":      # the 3D file for the 3D view
            if not (SV.SETS_DIR / f"{arg}.glb").exists():
                return h.fail("no 3D view yet - make it first", 404)
            return h.send_file(SV.SETS_DIR / f"{arg}.glb", cache=True)
        if method == "POST" and sub == "3d":            # make the 3D file (pipeline/set_export.py)
            if arg in catalog.SETS:
                raise ValueError("the built-in sets have no 3D file yet")
            if not setgen.recipe_path(arg):
                raise ValueError("no such set")
            cmd = [sys.executable, "-u", str(SV.PIPE / "set_export.py"), arg]
            return h.send_json(SV.submit(SV.Job("set", f"3D view: {arg}", cmd)).to_dict())
        if method == "PUT" and not sub:                 # ✏️ name, description, light, ambience (the Sets page)
            if arg in catalog.SETS:
                raise ValueError("the built-in Cafe and Park are made in code - their details can't be edited")
            src = setgen.recipe_path(arg)            # a ready place: saved as your own copy in sets/
            if not src:
                return h.fail("no such set", 404)
            f = SV.SETS_DIR / f"{arg}.json"
            rec, b = _recipe_of(arg, src), h.body_json() or {}
            rec.pop("souvenirs_only", None)
            if isinstance(b.get("name"), str) and b["name"].strip():
                rec["name"] = b["name"].strip()[:60]
            if isinstance(b.get("description"), str):
                rec["description"] = b["description"].strip()[:400]
            if b.get("light") in ("day", "sunset", "night"):
                rec["light"] = b["light"]
            if isinstance(b.get("ambience"), str):
                amb = b["ambience"].strip()
                if amb and amb not in sfxlib.all_slots():
                    raise ValueError("unknown ambience sound")
                rec["ambience"] = amb
            S.write_json(f, rec)
            logs.event(f"SET EDITED: {arg} -> {rec.get('name')}")
            return h.send_json({"ok": True, "set": {k: rec.get(k) for k in ("id", "name", "description",
                                                                                "light", "ambience")}})
        if sub == "layout" and method == "GET":         # the map editor: where each prop stands
            return h.send_json(set_layout(arg))
        if sub == "layout" and method == "PUT":
            return h.send_json(save_set_layout(arg, h.body_json()))
        if method == "POST" and sub == "regenerate":    # the regenerate popup: rebuild this set with the chosen settings
            if arg in catalog.SETS:
                raise ValueError("the original sets are built in - they can't be regenerated")
            if (setgen.load_all().get(arg) or {}).get("ready"):
                raise ValueError("a ready-made place is built by hand - move things with the layout editor instead")
            if not (SV.SETS_DIR / f"{arg}.json").exists():
                raise ValueError("no such set")
            b = h.body_json()
            args = ["--replace", arg]
            for key, flag in (("idea", "--idea"), ("name", "--name"), ("room", "--room"), ("floor", "--floor"),
                              ("where", "--where"), ("light", "--light"), ("ai", "--ai"), ("comfy", "--comfy"),
                              ("theme", "--theme"), ("style", "--style")):
                val = str(b.get(key) or "").strip()
                if val and val not in ("any", "auto-room"):
                    args += [flag, val[:200]]
            if b.get("seed") not in (None, ""):
                args += ["--seed", str(int(b["seed"]))]
            title = f"Regenerate set: {b.get('name') or arg}"
            return h.send_json(SV.submit(set_job(args, title)).to_dict())
        if method == "POST" and sub == "preview":
            cmd = [sys.executable, "-u", str(SV.PIPE / "set_preview.py"), arg]
            return h.send_json(SV.submit(SV.Job("set", f"Preview {arg}", cmd, result={"set": arg})).to_dict())
        if method == "DELETE":
            if arg in catalog.SETS:          # hand-made sets live in code: just hide them
                setgen.hide(arg)
                return h.send_json({"ok": True})
            if (setgen.READY_DIR / f"{arg}.json").exists():     # a ready-made place: hidden (the repo keeps it); your
                setgen.hide(arg)                                 # edited copy, if any, goes to the trash below
                if not (SV.SETS_DIR / f"{arg}.json").exists():
                    return h.send_json({"ok": True})
            trash = SV.SETS_DIR / ".trash"
            trash.mkdir(exist_ok=True)
            when = SV.stamp()
            for f in (SV.SETS_DIR / f"{arg}.json", SV.SETS_DIR / f"{arg}.png", SV.SETS_DIR / f"{arg}.glb", SV.SETS_DIR / arg):
                if f.exists():                    # recipe, preview, 3D file and its textures folder
                    f.replace(trash / f"{arg}-{when}{f.suffix}")
            return h.send_json({"ok": True})

    if head == "comfy" and arg == "status":
        return h.send_json(comfy.status(S.load_settings()["comfy"]["url"], max_age=0))   # always ask now

    if head == "themes" and method == "GET":        # the theme picker: auto, random, generated, then every theme
        return h.send_json({"options": [{"id": "auto", "name": "Auto (from the words)"},
                                           {"id": "random", "name": "Random (free, can be odd)"},
                                           {"id": "generated", "name": "✨ Generated theme (AI writes one)"}],
                               "themes": setgen.theme_list()})

    if head == "home":                            # her room: make it, list / remove its souvenirs
        import home
        if method == "POST" and arg == "pet":     # her cat's parts for the Settings preview (the settings sent)
            import pet
            b = h.body_json() or {}
            d = pet.cat_def(b.get("pet") if isinstance(b.get("pet"), dict) else b)
            return h.send_json({"parts": d["parts"], "height": d["height"], "who": d["kind"],
                                "patterns": list(pet.PATTERNS)})
        if method == "GET":
            rec = home.load()
            return h.send_json({"exists": True, "on": home.on(), "old": home.old_room(),
                                   "hidden": home.HOME_ID not in catalog.all_sets(),
                                   "souvenirs": [{k: v for k, v in s.items() if k != "def"}
                                                 for s in rec.get("souvenirs") or []]})
        if method == "POST" and arg in ("make", "ready"):     # an old AI-made room -> the hand-built one
            return h.send_json({"ok": True, "souvenirs": len(home.use_ready(log=lambda m: None).get("souvenirs") or [])})
        if method == "DELETE" and arg == "souvenir" and len(parts) > 2:
            home.remove(parts[2])
            cmd = [sys.executable, "-u", str(SV.PIPE / "set_preview.py"), home.HOME_ID]      # her room's picture again
            SV.submit(SV.Job("set", "Her room's picture", cmd))
            return h.send_json({"ok": True})
    return h.fail("unknown API call", 404)
