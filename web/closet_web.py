"""
The Closet: what there is to wear, who wears what, edit, delete, put back, and "Fit it".

Mounted by web/server.py under /api/closet; its pictures under /closetimg. The clothes themselves are pipeline/closet.py's
(imported when asked for: without it the page says the closet isn't there yet). A base model is never shown without
clothes: every picture of a character goes through `look` or `send_picture`, and what can't be told isn't shown (pipeline/shown.py).
"""
import re
import sys

import settings as S
import shown

import server as SV

VIEWS = ("front", "back", "close")
GROUPS = ("women", "men")


def module():
    """pipeline/closet.py, or None while this studio has none (or it doesn't load)."""
    return shown.closet()


def folder():
    return SV.ROOT / "assets" / "closet"


def is_base(cid):
    """True for a model without clothes, False with, None when it can't be told (then nothing is shown)."""
    prof = S.load_character(cid)
    return shown.is_base(prof.get("model"), SV.ROOT, prof.get("clothes"))


def default_for(cid):
    """What they wear when nothing else is chosen; None when the closet has nothing for them."""
    try:
        c = module()
        oid = c.default_for(cid)
        return oid if c.get(oid) else None
    except Exception as exc:
        print(f"[closet] {cid}: no default outfit ({exc})")
        return None


def body_time(cid):
    """When this character's model was put in place, None = no model."""
    try:
        return (SV.ROOT / S.load_character(cid)["model"]).stat().st_mtime
    except OSError:
        return None


def pictures(outfit, cid, body=None):
    """{view: address} of this character in this outfit; {} = not tried on yet. A picture older than their model shows another
    body (swap_model gives a model the time it was put in place), so it doesn't count. `body` = body_time, when it's known already."""
    at, out = folder() / str(outfit) / cid, {}
    body = body_time(cid) if body is None else body
    if body is None or not at.is_dir():
        return {}
    for v in VIEWS:
        p = at / f"{v}.png"
        if p.exists() and (when := p.stat().st_mtime) >= body:
            out[v] = f"/closetimg/{outfit}/{cid}/{v}.png?v={int(when)}"
    return out


def look(cid):
    """How a character may be shown: {"base", "outfit", "picture", "face"}. A base only ever in a picture of what they wear."""
    base = is_base(cid)
    if base:
        outfit = default_for(cid)
        pics = pictures(outfit, cid) if outfit else {}
        return {"base": True, "outfit": outfit, "picture": pics.get("front") or pics.get("close"), "face": pics.get("close") or pics.get("front")}
    own, prof = S.CHAR_DIR / f"{cid}.preview.png", S.load_character(cid)
    pic = f"/charimg/{cid}.preview.png?v={int(own.stat().st_mtime)}" if shown.own_picture(prof.get("model"), own, SV.ROOT, prof.get("clothes")) else None
    return {"base": base, "outfit": None, "picture": pic, "face": pic}


def send_picture(h, name):
    """/charimg/<id>.preview.png, which other pages ask for too: a base gets the picture of what they wear, never an old one."""
    cid = name.removesuffix(".preview.png")
    is_ = look(cid)
    if not is_["picture"]:
        return h.fail("not found", 404)
    return h.send_file(folder() / is_["outfit"] / cid / re.search(r"(\w+\.png)\?", is_["picture"])[1] if is_["base"] else S.CHAR_DIR / name)


def send_actor_picture(h, name):
    """/actorimg/<rig>.preview.png: an uploaded actor's own model, checked like a character's."""
    rigs = SV.ROOT / "assets" / "actors" / "rigs"
    import actors
    blend = f"assets/actors/rigs/{name.removesuffix('.preview.png')}.blend"
    if not shown.own_picture(blend, rigs / name, SV.ROOT, actors.said(blend)):
        return h.fail("not found", 404)
    return h.send_file(rigs / name)


def send_closet_picture(h, name):
    if not re.fullmatch(r"(?!fitted/)[a-z0-9][\w-]*/[a-z0-9][\w-]*/(front|back|close)\.png", name):
        return h.fail("not found", 404)
    return h.send_file(folder() / name, cache=True)               # (its address has the picture's time)


def _fitting():
    return [{"id": j.id, "title": j.title, "status": j.status, **j.result} for j in list(SV.JOBS.values())
            if j.result.get("fits") and j.status in ("queued", "running")]


def fitting(cid):
    """The open job that fits something on this character, or None."""
    return next((f for f in _fitting() if f["character"] == cid), None)


def everything():
    c = module()
    people = [{"id": i, "name": (p := S.load_character(i))["name"], "chosen": p.get("outfit") or None, **look(i)} for i in S.character_ids()]
    if not c:
        return {"ok": False, "characters": people, "outfits": [], "fitting": []}
    import videos_web as V                      # (shares what the Videos page has read: thousands of files)
    cards = [S.glance(SV.EPISODES / n, V._ep_card, st) for n, st in sorted(V._files(SV.EPISODES, ".json").items())]
    videos = [(e["title"] or "", e["outfits"]) for e in cards if e and e.get("outfits")]
    out, bodies = [], {p["id"]: body_time(p["id"]) for p in people}
    for o in c.outfits():
        oid = o["id"]
        out.append({"id": oid, "name": o.get("name") or oid, "group": o.get("group") or "", "words": o.get("words") or [],
                    "tried": {p["id"]: pics for p in people if (pics := pictures(oid, p["id"], bodies[p["id"]]))},
                    "worn_by": [p["id"] for p in people if p["base"] and p["outfit"] == oid],
                    "videos": [title for title, worn in videos if oid in worn.values()]})
    return {"ok": True, "characters": people, "outfits": out, "fitting": _fitting()}


def _outfit(c, oid):
    got = next((o for o in c.outfits() if o["id"] == oid), None)
    if not got:
        raise ValueError("This outfit isn't in the closet any more.")
    return got


def _base(cid):
    if cid not in S.character_ids():
        raise ValueError("There is no such character.")
    name = S.load_character(cid)["name"]
    base = is_base(cid)
    if not base:
        raise ValueError(f"{name}'s clothes are part of their model, so they can't change." if base is False else f"I can't tell whether {name}'s model wears clothes. Say it on the Characters page.")
    return name


def wear(c, cid, oid):
    name = _base(cid)
    _outfit(c, oid)
    if not pictures(oid, cid):
        raise ValueError(f"This hasn't been tried on {name} yet. Fit it first.")
    with S.CHANGING:
        S.save_character(cid, {**S.load_character(cid), "outfit": oid})


def fit(c, cid, oid):
    """The job that dresses them and takes the pictures; asked for twice = the one that is open."""
    name = _base(cid)
    outfit = _outfit(c, oid)
    open_ = next((SV.JOBS[f["id"]] for f in _fitting() if (f["outfit"], f["character"]) == (oid, cid)), None)
    cmd = [sys.executable, "-u", str(SV.PIPE / "closet.py"), "fit", oid, cid]           # "preview" = the lane renders run in: it needs Blender
    return open_ or SV.submit(SV.Job("preview", f"Fitting {outfit.get('name') or oid} on {name}", cmd,
                                     result={"fits": True, "outfit": oid, "character": cid}))


def propose(c, cid, ep):
    """What fits this video (pipeline/outfit_pick.py, no AI), only from what was tried on them: {"outfit", "name", "why"}; outfit None = nothing clear."""
    import catalog
    import outfit_pick
    from direct_places import _indoor
    _base(cid)
    can = {o["id"]: o for o in c.outfits() if pictures(o["id"], cid)}
    sets = catalog.all_sets()
    got = outfit_pick.propose(ep, list(can.values()), worn=default_for(cid), indoor=lambda place: _indoor(place, sets))
    return {**got, "name": can[got["outfit"]].get("name") or got["outfit"]} if got else {"outfit": None, "name": "", "why": ""}


def edit(c, oid, new):
    """Only what the page may change, beside what is in the file already."""
    _outfit(c, oid)
    name, group = str(new.get("name") or "").strip()[:60], new.get("group")
    if not name:
        raise ValueError("Give it a name.")
    if group not in GROUPS:
        raise ValueError("Pick women or men.")
    words = [w for x in new.get("words") or [] if (w := re.sub(r"\s+", " ", str(x)).strip().lower()[:30])]
    path = folder() / oid / "outfit.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    S.write_json(path, {**S.read_json(path, {}), "id": oid, "name": name, "group": group, "words": list(dict.fromkeys(words))[:12]})


def delete(c, ids):
    """Whoever wears it goes back to their own default first; what still can't go (that default itself) stays, with the reason."""
    gone, kept = [], []
    for oid in dict.fromkeys(ids):
        wearers = [i for i in S.character_ids() if S.load_character(i).get("outfit") == oid]
        for i in wearers:
            with S.CHANGING:
                S.save_character(i, {k: v for k, v in S.load_character(i).items() if k != "outfit"})
        try:
            c.delete(oid)
            gone.append(oid)
        except Exception as exc:
            for i in wearers:
                with S.CHANGING:
                    S.save_character(i, {**S.load_character(i), "outfit": oid})
            if not isinstance(exc, ValueError):
                raise
            kept.append({"id": oid, "why": str(exc)})
    return {"deleted": gone, "kept": kept}


def handle(h, method, parts):
    arg = parts[1] if len(parts) > 1 else None
    if method == "GET" and not arg:
        return h.send_json(everything())
    c = module()
    if not c:
        return h.fail("The closet isn't there yet.", 404)
    if method == "GET" and arg == "trash":
        return h.send_json(c.trash())
    if method == "PUT" and arg:
        edit(c, arg, h.body_json())
        return h.send_json({"ok": True})
    if method == "POST":
        body = h.body_json()
        cid, oid = str(body.get("character") or ""), str(body.get("outfit") or "")
        if arg == "wear":
            wear(c, cid, oid)
            return h.send_json({"ok": True})
        if arg == "fit":
            return h.send_json(fit(c, cid, oid).to_dict())
        if arg == "propose":                          # the video as the page has it, saved or not
            ep = body.get("episode")
            if not isinstance(ep, dict):
                raise ValueError("Which video?")
            return h.send_json(propose(c, cid, ep))
        if arg == "delete":
            return h.send_json(delete(c, [str(i) for i in body.get("ids") or []]))
        if arg == "restore":
            c.restore(oid)
            return h.send_json({"ok": True})
    return h.fail("unknown API call", 404)
