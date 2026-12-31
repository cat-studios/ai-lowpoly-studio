"""
Saving edits made in the video editor (Videos page -> ✏️ Edit & re-render).

    POST /api/episodes/<id>/apply   body = {episode: {...full episode...}, cast_models: {name: "imp:<model id>" | "generate"},
                                            base: {...the episode as that page knew it...}, force: true = save over the other version}

Saves the episode file, so a render started afterwards uses it. Cast members can be given a model picked from the
imported library ("imp:<id>"), or told to generate their own ("generate"); anything else keeps what they had.
Walks to a mark that the new scene doesn't have go to the scene's first mark.

`base` is compared with the file: something else in it = it was changed on another page or device, so nothing is saved
(Changed -> 409) until the page asks. What a render writes back into the file (`catch_up`) is no such change: it's kept.
"""
import copy
import json
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PIPE = ROOT / "pipeline"
if str(PIPE) not in sys.path:
    sys.path.insert(0, str(PIPE))

from igreply import EP_LOCK as LOCK  # noqa: E402  (the auto-reply saves a video's secret in the same file)


class Changed(Exception):
    pass


def _kind(name):
    return re.sub(r"[^a-z0-9]+", "_", str(name or "").lower()).strip("_")[:28] or "prop"


def catch_up(base, disk, ep, sets):
    """Puts what a render wrote into the file (`disk`) since the page read it (`base`) into both `base` and the page's `ep`:
    the places it made, the look it was first rendered with (server.remember_look), the pictures it drew; the keyword's secret (igreply.save_message); and a remix's group.
    True = nothing else in the file changed."""
    import settings as S

    if len(base["shots"]) != len(disk["shots"]):
        return False
    places = {}
    for b, d in zip([base, *base["shots"]], [disk, *disk["shots"]]):
        old, new = b.get("set"), d.get("set")
        if old != new and old and new in sets and old not in sets:      # "auto", "new:a bakery"
            places[old] = b["set"] = new
    what = lambda v: json.dumps([v.get(k) for k in ("kind", "subject", "word", "where", "side")])      # noqa: E731
    drawn = {}
    for b, d in zip(base["shots"], disk["shots"]):
        old, new = b.get("visual"), d.get("visual")
        if isinstance(old, dict) and isinstance(new, dict) and new.get("file") and not old.get("file"):
            drawn[what(old)] = got = {"kind": new.get("kind"), "file": new["file"]}
            old.update(got)
    for x in (ep, *ep["shots"]):
        if x.get("set") in places:
            x["set"] = places[x["set"]]
        v = x.get("visual")
        if isinstance(v, dict) and not v.get("file") and what(v) in drawn:
            v.update(drawn[what(v)])
    if "look" not in base and "look_preset" not in base:
        new = {k: disk[k] for k in ("look", "look_preset") if k in disk}
        if disk.get("look_preset") in S.LOOK_PRESETS or set(disk.get("look") or ()) >= set(S.DEFAULTS["look"]):
            base.update(new)
            if "look_preset" in new:            # picked by chance: it stays unless the page chose a look itself, also the usual one
                if "look_preset" not in ep and not ep.get("look_usual"):
                    ep.update(copy.deepcopy(new))
            elif "look_preset" not in ep:       # one option changed on the page: the rest of the video's copy stays
                ep["look"] = {**copy.deepcopy(new["look"]), **(ep.get("look") or {})}
    for cid, oid in (disk.get("outfits") or {}).items():     # what they wore (run_episode.keep_outfits); a choice on the page wins
        if cid not in (base.get("outfits") or {}):
            base.setdefault("outfits", {})[cid] = oid
            ep.setdefault("outfits", {}).setdefault(cid, oid)
    for k in ("captions", "branding"):
        if k not in base and set(disk.get(k) or ()) >= set(S.DEFAULTS[k]):
            base[k] = disk[k]
            ep[k] = S.deep_merge(disk[k], ep.get(k) or {})
    no = (disk.get("case_file") or {}).get("no") if isinstance(disk.get("case_file"), dict) else None
    for x in (base, ep):                        # a Case File's number (server.remember_look); directing again keeps it
        if no is not None and isinstance(x.get("case_file"), dict) and x["case_file"].get("no") is None:
            x["case_file"]["no"] = no
    b, d, mine = (x.get("cta") if isinstance(x.get("cta"), dict) else {} for x in (base, disk, ep))
    if b and d.get("message") and not b.get("message") and not mine.get("message"):     # the secret igreply wrote at the first comment
        wrote = {k: d[k] for k in ("message", "ai") if k in d}
        b.update(wrote)
        if mine and mine.get("gift", "text") == "text" and ep.get("script") == disk.get("script"):      # (not one about the old script)
            mine.update(wrote)
    for x in (base, ep):
        x.pop("remix", None)
        if "remix" in disk:
            x["remix"] = disk["remix"]
    return base == disk


def mend(ep):
    """Takes out what the render would stop at (part 7: the prop, the room's things), so a save is never refused for it.
    -> {"act" / "dress": what to tell}"""
    import act
    import dress
    return {k: said for k, m in (("act", act), ("dress", dress)) if (said := m.mend(ep))}


def apply(path, body):
    import catalog
    import imported
    import settings as S

    ep = body.get("episode")
    if not isinstance(ep, dict) or not isinstance(ep.get("shots"), list):
        raise ValueError("the edited video needs a shots list")
    mended = mend(ep)
    cast = ep.get("cast") or {}

    for name, choice in (body.get("cast_models") or {}).items():
        info = cast.get(name)
        if not isinstance(info, dict):
            continue
        if choice == "generate":
            info.pop("def", None)
            info["generated"] = True            # render designs it itself, even when an imported model matches
        elif isinstance(choice, str) and choice.startswith("imp:"):
            d = imported.model_def(choice[4:], _kind(name), str(info.get("looks") or ""))
            if not d:
                raise ValueError(f"the model for {name} is no longer in the imported library")
            info["def"] = d
            info.pop("generated", None)

    # camera marks must exist in the scene they're used in
    sets = catalog.all_sets()
    moved = []
    for i, s in enumerate(ep["shots"]):
        scene = s.get("set") or ep.get("set") or "cafe"
        marks = list((sets.get(scene) or {}).get("marks") or [])
        for a in (s, *(s.get("actions") or [])):
            if isinstance(a.get("to"), str) and marks and a["to"] not in marks:      # ([x, y] is a spot, not a mark)
                a["to"] = marks[0]
                moved.append(i + 1)

    ep.pop("set_recipe", None)                  # rebuilt from the chosen scene when it renders
    told = lambda e: {**e, "cta": {**(e.get("cta") or {}), "message": "", "ai": None}}      # noqa: E731
    kept = None                                 # only the DM's message changed: the file keeps its time, the video is still up to date
    known = copy.deepcopy(ep)                   # what that page knows of the file from now on
    base = body.get("base")
    with LOCK:
        if isinstance(base, dict) and isinstance(base.get("shots"), list) and path.exists():
            raw = path.read_bytes()
            try:
                disk = json.loads(raw.decode("utf-8-sig"))
                same = catch_up(base, disk, ep, sets)
                kept = path.stat() if told(ep) == told(disk) else None
            except (ValueError, KeyError, TypeError, AttributeError):       # a broken file: ask too
                same = False
            if not same:
                if not body.get("force"):
                    raise Changed("This video was changed somewhere else since you opened it")
                trash = path.parent / ".trash"          # the version that loses is kept
                trash.mkdir(exist_ok=True)
                (trash / f"{path.stem}-{time.strftime('%Y%m%d-%H%M%S')}.json").write_bytes(raw)
        for k in ("look", "look_preset", "captions", "branding", "outfits"):      # what a first render wrote: the page takes it over (videos.js keepCopies)
            if k in ep:
                known[k] = copy.deepcopy(ep[k])
        S.write_json(path, ep)
        if kept:
            os.utime(path, ns=(kept.st_atime_ns, kept.st_mtime_ns))
    return {"ok": True, "moved_marks": sorted(set(moved)), "base": known, "mended": mended}
