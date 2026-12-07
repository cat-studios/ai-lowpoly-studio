"""
Her room: one permanent set ("My Room", id "home") that is hers - the home base of the channel - with souvenirs that
build up over the videos: after each render one thing from that video (a cutaway's subject, something she held, or
another thing that appeared) is kept and placed in the room, the newest MAX_SOUVENIRS of them.

Since 2026-12-05 the room is a ready place built by hand (ready_sets.PLACES["home"], assets/ready_sets/home.json): it
always exists, nothing is generated. The souvenirs are written into YOUR copy, sets/home.json (the repo's file is never
written). While that copy only differs by its souvenirs (`souvenirs_only`), every load starts again from the hand-built
room, so a change to the room in code reaches it; once you edit the room (Sets -> ✏️ / layout editor - they drop the
flag) your copy is kept as it is. An older AI-made room (sets/home.json without `ready`) stays until you switch
(Sets -> 🏠 Her room -> "Use the hand-built room", `use_ready`): it goes to sets/.trash, the souvenirs move over.

    python pipeline/home.py ready         switch an old AI-made room to the hand-built one (keeps the souvenirs)
    python pipeline/home.py place         re-place the souvenirs
"""
import argparse
import json
import math
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import settings as S  # noqa: E402

HOME_ID = "home"
MAX_SOUVENIRS = 10
SOUVENIR_H = 0.6              # metres: big things become little keepsakes, small ones stay small
SHELF_H = 0.38                # ... smaller still on the shelf
SHELF_Z = 0.95                # the top of her souvenir shelf (two stock bookshelf_low, ready_sets "home")
# (x, y, z): first on the shelf in the middle of the back wall, then the free floor along the walls - all inside the
# wide shot (|x| < 0.36 * (y + 6)), the middle kept clear for her
SPOTS = [(-0.95, 3.7, SHELF_Z), (0.95, 3.7, SHELF_Z), (-0.32, 3.7, SHELF_Z), (0.32, 3.7, SHELF_Z),
         (-1.6, 2.6, 0.0), (1.5, 2.9, 0.0), (-0.9, 2.6, 0.0), (0.8, 2.6, 0.0), (1.9, 0.6, 0.0), (-1.4, 1.5, 0.0),
         (-1.7, -0.2, 0.0), (1.7, -0.3, 0.0)]


LABEL_INK, LABEL_CARD = "#3a2a3a", "#fbf3e2"
LABEL_STOP = {"a", "an", "the", "of", "on", "in", "to", "and", "or", "for", "with", "at", "by", "from", "if", "your",
              "my", "is", "are"}
SHELF_FRONT = 3.54            # the shelves' front face (y): the souvenirs' little labels hang there

# --------------------------------------------------------------------------- seasons
# Her room decorates itself for the time of year (Settings home.seasons): (name, (month, day) from, (month, day) to,
# things in ready_sets' T / W format). Checked when the room is loaded - at render - so a video made on 3 December has
# the tree up. The spots are left of the shelf (and the back wall over it), away from the souvenirs' spots.
SEASONS = [
    ("christmas", (12, 1), (1, 6), [("T", "christmas_tree", -1.85, 3.35, {"s": 0.85}),
                                     ("T", "gift_pile", -1.75, 2.85, {"s": 0.55}),
                                     ("W", "wreath", 0.0, 1.85, {}), ("T", "snowman_plush", 3.5, 1.75, {})]),
    ("valentines", (2, 7), (2, 15), [("T", "heart", -1.85, 3.3, {"v": "pink", "s": 1.2}),
                                     ("T", "balloon", -2.3, 3.05, {"v": "red"}),
                                     ("T", "balloon", -1.45, 3.4, {"v": "pink"}),
                                     ("T", "vase_flowers", 3.45, 1.75, {})]),
    ("spring", (3, 20), (4, 25), [("T", "flower_basket", -1.6, 3.25, {}), ("T", "sunflower", -2.1, 3.45, {}),
                                  ("T", "vase_flowers", 3.45, 1.75, {})]),
    ("cat_day", (8, 6), (8, 10), [("W", "party_garland", 0.0, 2.0, {}), ("T", "balloon", -1.85, 3.3, {"v": "pink"}),
                                  ("T", "balloon", -1.45, 3.4, {"v": "yellow"}), ("T", "cake_stand", -2.25, 3.1, {})]),
    ("halloween", (10, 15), (11, 1), [("T", "jack_o_lantern", -1.85, 3.3, {"s": 1.4}),
                                      ("T", "pumpkin", -2.3, 3.0, {}), ("T", "pumpkin", -1.4, 3.35, {"s": 0.8}),
                                      ("W", "bat_swarm", 1.6, 2.6, {}), ("T", "candle_set", 3.45, 1.75, {})]),
]


def _in(day, a, b):
    """(month, day) inside a..b - a range may run over New Year (12/1 .. 1/6)."""
    return a <= day <= b if a <= b else day >= a or day <= b


def season_of(today=None):
    t = today or time.localtime()
    day = (t.tm_mon, t.tm_mday) if hasattr(t, "tm_mon") else (t.month, t.day)
    return next((s for s in SEASONS if _in(day, s[1], s[2])), None)


def seasons_on():
    return bool((S.load_settings().get("home") or {}).get("seasons", True))


def decorate(rec, today=None):
    """Take the old season's things out and put up this one's (none outside the seasons / when switched off)."""
    import ready_sets as RS
    rec["props"] = [p for p in rec.get("props") or [] if not p.get("season")]
    rec.pop("season", None)
    s = season_of(today) if seasons_on() else None
    if s:
        things = [RS.T(k, x, y, **o) if kind == "T" else RS.W(k, x, y, **o) for kind, k, x, y, o in s[3]]
        RS.place_things(rec, things, tag="season")
        rec["season"] = s[0]
    return rec


def label_text(sv):
    """What a souvenir's label says: the video it came from, in two short lines ("Top 5 fast / animals")."""
    t = " ".join(str(sv.get("from") or sv["kind"].replace("_", " ")).split())
    words = t.split()
    out = []
    for w in words:
        if len(" ".join(out + [w])) > 26:
            break
        out.append(w)
    while len(out) > 1 and out[-1].lower().strip(",.:;!?-") in LABEL_STOP:      # not "... animals on"
        out.pop()
    words = out or [t[:26]]
    if len(" ".join(words)) <= 12:
        return " ".join(words)
    half = max(1, (len(words) + 1) // 2)
    return " ".join(words[:half]) + " / " + " ".join(words[half:]) if len(words) > 1 else words[0]


def label_def(kind, text, w=0.5, h=0.12):
    """A little cream card with the video's name on it (the sign text of blender_sets.sign_text)."""
    return {"kind": kind, "name": "souvenir label", "by": "stock", "exact": True, "on": "floor", "complex": False,
            "size_checked": True, "height": h, "width": w, "radius": w / 2,
            "parts": [{"shape": "box", "pos": [0, 0, h / 2], "size": [w, 0.012, h], "color": LABEL_CARD}],
            "sign": {"text": text, "color": LABEL_INK, "x": 0.0, "y": -0.008, "z": h / 2, "w": round(w * 0.9, 3),
                     "h": round(h * 0.78, 3)}}


def path():
    """Your copy (written here). Reading goes through load()."""
    return ROOT / "sets" / f"{HOME_ID}.json"


def _read(p):
    try:
        return json.loads(p.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return None


def ready_recipe():
    """The hand-built room as shipped (assets/ready_sets/home.json), else built from ready_sets now."""
    import setgen
    r = _read(setgen.READY_DIR / f"{HOME_ID}.json")
    if r is None:
        import ready_sets
        r = ready_sets.recipe(HOME_ID)
    return r


def old_room():
    """True when sets/home.json is a room the AI made before the hand-built one (no `ready`)."""
    r = _read(path()) if path().exists() else None
    return bool(r) and not r.get("ready")


def exists():
    return True


def load(today=None):
    """Her room as it should be now: your edited copy as it is; a copy that only adds souvenirs = the hand-built room
    (fresh from the repo) with those souvenirs placed; no copy = the hand-built room. Either way dressed for the time
    of year (decorate) - not an older AI-made room (the seasons' spots are the hand-built room's)."""
    mine = _read(path()) if path().exists() else None
    if mine and not (mine.get("ready") and mine.get("souvenirs_only")):
        if mine.get("ready"):
            decorate(mine, today)
        return place(mine) if mine.get("souvenirs") else mine
    rec = ready_recipe()
    rec.update(home=True, souvenirs=(mine or {}).get("souvenirs") or [], souvenirs_only=True)
    return place(decorate(rec, today))


def save(rec):
    S.write_json(path(), rec)


def on():
    return bool((S.load_settings().get("home") or {}).get("souvenirs", True))


def use_ready(log=print):
    """Switch an old AI-made room to the hand-built one: the old files go to sets/.trash, its souvenirs come along."""
    if not old_room():
        log("Her room is already the hand-built one.")
        return load()
    old = _read(path()) or {}
    dest = ROOT / "sets" / ".trash" / f"home-ai-{time.strftime('%Y%m%d-%H%M%S')}"
    dest.mkdir(parents=True, exist_ok=True)
    for f in (path(), ROOT / "sets" / f"{HOME_ID}.png", ROOT / "sets" / f"{HOME_ID}.glb", ROOT / "sets" / HOME_ID):
        if f.exists():
            f.replace(dest / f.name)
    rec = ready_recipe()
    rec.update(home=True, souvenirs=old.get("souvenirs") or [], souvenirs_only=True)
    save(place(decorate(rec)))
    log(f"Her room is the hand-built one now ({len(rec['souvenirs'])} souvenir(s) kept; the old room is in "
        f"sets/.trash/{dest.name}).")
    return rec


def make(log=print):          # the old name (Sets page / older scripts)
    return use_ready(log)


def souvenir_from(ep):
    """The thing from this video to keep: a cutaway's subject first, then something she held, then another thing."""
    cast = ep.get("cast") or {}
    order = []
    for s in ep.get("shots") or []:
        for e in s.get("events") or []:
            w = e.get("who")
            rank = 0 if e.get("cutaway") else 1 if e.get("do") == "hold" and w != "balloons" else 2
            order.append((rank, w))
    for _, who in sorted(order, key=lambda x: x[0]):
        info = cast.get(who) or {}
        d = info.get("def")
        if info.get("type") == "person" or (d or {}).get("explainer") or (d or {}).get("crowd") \
                or (d or {}).get("person") or (d or {}).get("nothing") or who == "balloons"                 or info.get("pet"):          # her cat lives there already
            continue
        if isinstance(d, dict) and (d.get("parts") or d.get("model") or d.get("sprite")):
            return {"kind": who, "def": d, "from": str(ep.get("title") or "")[:80], "time": int(time.time())}
        if info.get("prop"):
            return {"kind": who, "prop": info["prop"], "from": str(ep.get("title") or "")[:80], "time": int(time.time())}
    return None


def _blocks(p, custom):
    """Does this prop take a souvenir spot? Not the hand-built wall pieces / lamps, things on the walls or up high,
    or flat things (rugs)."""
    if str(p.get("kind", "")).startswith("base_") or float(p.get("z") or 0) > 0.5:
        return False
    d = custom.get(p.get("kind")) or {}
    return float(d.get("height") or 1.0) * float(p.get("scale") or 1.0) >= 0.1


def place(rec):
    """Souvenir props in the room: the old ones are taken out and the list is laid out again, newest first."""
    rec["props"] = [p for p in rec.get("props") or [] if not p.get("souvenir")]
    custom = rec.setdefault("custom_props", {})
    for k in [k for k in custom if k.startswith(("souv_", "souvlabel_"))]:
        custom.pop(k)
    taken = [tuple(p.get("pos", (0, 0))[:2]) for p in rec["props"] if _blocks(p, custom)]
    shelf = any(p.get("kind", "").startswith("st_bookshelf_low") for p in rec["props"])
    free = [s for s in SPOTS if (s[2] > 0 and shelf) or (s[2] == 0 and all(math.dist(s[:2], t) > 0.9 for t in taken))]
    for sv, (x, y, z) in zip(sorted(rec.get("souvenirs") or [], key=lambda x: -x.get("time", 0)), free):
        key = "souv_" + sv["kind"]
        if sv.get("def"):
            d = dict(sv["def"])
            custom[key] = d
            h = float(d.get("height") or 1.0)
        else:
            key, h = sv["prop"], 1.0
        # on the shelf / at the front: facing the camera; else turned towards the middle (rot 0 faces -y, so a thing
        # at (x, y) looks along (-x, -y) at atan2(-x, y) - atan2(-x, -y) turned them to the wall)
        rot = 0.0 if z > 0 or y <= 1 else math.atan2(-x, y)
        rec["props"].append({"kind": key, "pos": [x, y], "rot": round(rot, 2), "z": z,
                             "scale": round(min(1.0, (SHELF_H if z > 0 else SOUVENIR_H) / max(0.05, h)), 3),
                             "souvenir": True})
        # its label: the video it came from, on the shelf's front edge / a little card on the floor in front of it
        lk = "souvlabel_" + sv["kind"]
        if z > 0:
            custom[lk] = label_def(lk, label_text(sv))
            pos, lz = [x, round(SHELF_FRONT - 0.012, 3)], round(SHELF_Z - 0.16, 3)
        else:
            custom[lk] = label_def(lk, label_text(sv), w=0.34, h=0.11)
            pos, lz = [round(x + 0.36 * math.sin(rot), 3), round(y - 0.36 * math.cos(rot), 3)], 0.0
        rec["props"].append({"kind": lk, "pos": pos, "rot": round(rot, 2), "z": lz, "scale": 1.0, "souvenir": True})
    return rec


def collect(ep, log=print):
    """After a render: keep one thing from the video in her room (when souvenirs are on)."""
    if not on() or ep.get("set") == HOME_ID and not ep.get("cast"):
        return None
    if ep.get("feature_test"):                 # test videos (feature_tests.py) leave nothing on her shelf: 8 of 10
        return None                            # souvenirs were from them after a test round (2026-12-06)
    sv = souvenir_from(ep)
    if not sv:
        return None
    rec = load()
    have = [x for x in rec.get("souvenirs") or [] if x.get("kind") != sv["kind"]]
    rec["souvenirs"] = (have + [sv])[-MAX_SOUVENIRS:]
    save(place(rec))
    log(f"  her room: kept the {sv['kind'].replace('_', ' ')} from this video as a souvenir")
    return sv


def remove(kind):
    rec = load()
    rec["souvenirs"] = [x for x in rec.get("souvenirs") or [] if x.get("kind") != kind]
    save(place(rec))
    return rec


def main():
    ap = argparse.ArgumentParser(description="Her room (the home set) and its souvenirs")
    ap.add_argument("what", choices=["ready", "make", "place"])
    args = ap.parse_args()
    if args.what in ("ready", "make"):
        use_ready()
    else:
        save(place(load()))
        print("Souvenirs placed again.")


if __name__ == "__main__":
    main()
