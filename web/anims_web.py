"""
API for animations made as data (mounted by web/server.py under /api/anims). The logic lives in
pipeline/animlib.py (format, library) and pipeline/animgen.py (the AI writes one, a render is checked).

    GET    /api/anims              -> [{name, description, by, checked, score, problem, picture, builtin}]
    GET    /api/anims/builtin      -> the built-in gestures [{name, description, words, gif}]
    POST   /api/anims/builtin_gifs -> a job: their GIF previews (assets/anims/builtin/)
    POST   /api/anims/trash_made   -> every made-on-demand animation to assets/anims/.trash
    POST   /api/anims/make         -> {"name", "description"} - a background job (Ollama + Blender, ~30-100 s)
    DELETE /api/anims/<name>       -> its .json and .png move to assets/anims/.trash (never hard-deleted)
"""
import re
import sys
import time


def _to_trash(animlib, name):
    """An animation's .json and .png -> assets/anims/.trash (never hard-deleted). True when something moved."""
    trash = animlib.LIB / ".trash"
    trash.mkdir(parents=True, exist_ok=True)
    moved = 0
    for ext in (".json", ".png", ".gif"):
        f = animlib.LIB / f"{name}{ext}"
        if f.exists():
            f.replace(trash / f"{name}-{time.strftime('%Y%m%d-%H%M%S')}{ext}")
            moved += 1
    return bool(moved)


def handle(h, method, parts, *, submit, Job, root):
    import animlib
    arg = parts[0] if parts else ""

    if method == "GET" and not arg:
        out = []
        for name, a in sorted(animlib.library().items()):
            pic = animlib.LIB / f"{name}.png"
            out.append({"name": name, "description": a.get("description", ""), "by": a.get("by", ""),
                        "checked": a.get("checked"), "score": a.get("score"), "problem": a.get("problem", ""),
                        "length": a.get("length"), "loop": a.get("loop"), "builtin": name in animlib.BUILTIN,
                        "made_up": name in animlib.NOT_ACTIONS,     # made from a non-action word: never used
                        "verified": bool(a.get("verified")),
                        "gif": f"/animimg/{name}.gif?v={int(gif.stat().st_mtime)}" if (gif := animlib.LIB / f"{name}.gif").exists() else None,
                        "picture": f"/animimg/{name}.png?v={int(pic.stat().st_mtime)}" if pic.exists() else None})
        return h.send_json(out)

    if method == "GET" and arg == "builtin":    # the built-in gestures (hand-built, always used first)
        import animgen
        import catalog
        out = []
        for name in sorted(catalog.BUILTIN_ANIMS):
            gif = animgen.BUILTIN_GIFS / f"{name}.gif"
            words = catalog.ANIM_SYNONYMS.get(name, "")
            out.append({"name": name, "description": catalog.ANIMS[name][0] if name in catalog.ANIMS else "",
                        "words": words.replace("_", " ").split(), "needs_gif": name not in animgen.NO_GIF,
                        "gif": f"/animimg/builtin/{name}.gif?v={int(gif.stat().st_mtime)}" if gif.exists() else None})
        return h.send_json(out)

    if method == "POST" and arg == "builtin_gifs":     # 🎞 previews of the built-in gestures (one render, ~2-4 min)
        cmd = [sys.executable, "-u", str(root / "pipeline" / "animgen.py"), "builtin-gifs"]
        return h.send_json(submit(Job("anim", "Built-in animation GIFs", cmd)).to_dict())

    if method == "POST" and arg == "trash_made":       # 🗑 every animation made on demand -> the trash (built-ins first now)
        names = [n for n in animlib.library() if n not in animlib.BUILTIN]
        moved = [n for n in names if _to_trash(animlib, n)]
        return h.send_json({"ok": True, "moved": moved})

    if method == "POST" and arg == "gifs":     # 🎞 make the missing GIF previews (a Blender render each, ~10-20 s)
        cmd = [sys.executable, "-u", str(root / "pipeline" / "animgen.py"), "gifs"] + \
              (["--redo"] if (h.body_json() or {}).get("redo") else [])
        return h.send_json(submit(Job("anim", "Animation GIF previews", cmd)).to_dict())

    if method == "PUT" and arg and (h.body_json() or {}).get("rename"):   # ✏️ a new word for it (old one still works)
        import animgen
        try:
            a = animgen.rename(arg, str(h.body_json()["rename"]))
        except KeyError:
            return h.fail("no such animation", 404)
        return h.send_json({"ok": True, "name": a["name"], "aliases": a.get("aliases", [])})

    if method == "PUT" and arg:                # ✅ Verified: your say over the AI's score
        import animgen
        try:
            a = animgen.set_verified(animlib.slug(arg), bool((h.body_json() or {}).get("verified")))
        except KeyError:
            return h.fail("no such animation", 404)
        return h.send_json({"ok": True, "verified": bool(a.get("verified")), "checked": a.get("checked")})

    if method == "POST" and arg == "make":
        b = h.body_json()
        name = animlib.slug(b.get("name"))
        if not name:
            raise ValueError("give the animation a name (one or two words, e.g. salute)")
        desc = str(b.get("description") or "").strip()[:200]
        cmd = [sys.executable, "-u", str(root / "pipeline" / "animgen.py"), "make", name] + ([desc] if desc else [])
        return h.send_json(submit(Job("anim", f"Make animation: {name}", cmd)).to_dict())

    if method == "POST" and arg == "tidy":     # 🧹 every animation made from a non-action word (nya, fast, moon...)
        names = [n for n in animlib.library() if n in animlib.NOT_ACTIONS and n not in animlib.BUILTIN]
        moved = [n for n in names if _to_trash(animlib, n)]
        return h.send_json({"ok": True, "moved": moved})

    if method == "DELETE" and arg:
        name = animlib.slug(arg)
        if name in animlib.BUILTIN:
            raise ValueError("the built-in examples can't be deleted")
        if not _to_trash(animlib, name):
            return h.fail("no such animation", 404)
        return h.send_json({"ok": True})

    return h.fail("not found", 404)


def picture(h, name, root):
    """GET /animimg/<name>.png - an animation's check picture."""
    if not re.fullmatch(r"(builtin/)?[\w-]+\.(png|gif)", name):
        return h.fail("not found", 404)
    return h.send_file(root / "assets" / "anims" / name)
