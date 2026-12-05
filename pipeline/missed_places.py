"""
Places a video asked for that no ready place or game map fitted (2026-12-05, the user: build the places that are used
the most). direct_places.match_set calls `record(place)` whenever it answers "new:<place>"; the Sets page shows the
most asked ones (GET /api/sets/missed) so the next ready places can be built from real use, and "Make it" makes a set
from one. Kept in build/missed_places.json: {key: {place, count, first, last, examples: [up to 5 wordings]}}.
A place you dismiss is hidden (`hidden: true`), and a ready place / map that fits it later drops it from the list.
"""
import json
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FILE = ROOT / "build" / "missed_places.json"
STOP = {"a", "an", "the", "of", "in", "on", "at", "to", "with", "and", "her", "his", "my", "your", "some", "very",
        "big", "small", "little", "giant", "tiny", "huge", "old", "new", "cozy", "cosy", "busy", "quiet", "inside",
        "outside", "place", "room", "area", "somewhere", "scene", "setting", "background"}


def key_of(place):
    """The same place however it's worded: its words without fillers, sorted ("A busy bakery" = "the bakery")."""
    words = [w for w in re.findall(r"[a-z]+", str(place).lower()) if w not in STOP and len(w) > 2]
    words = [w[:-1] if w.endswith("s") and not w.endswith("ss") and len(w) > 4 else w for w in words]
    return " ".join(sorted(set(words)))


def _find(db, k):
    """The entry for key `k`: the same words, else one sharing at least half of all the words ("grand parade
    ground" = "muddy parade ground")."""
    if k in db:
        return k
    q = set(k.split())
    best, score = None, 0.0
    for other in db:
        o = set(other.split())
        j = len(q & o) / max(1, len(q | o))
        if j > score and len(q & o) >= 1:
            best, score = other, j
    return best if score >= 0.5 else k


def _load():
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def record(place):
    """One more video wanted this place. Never raises; off under unit tests."""
    if "unittest" in sys.modules and not os.environ.get("STUDIO_MISSES_TESTS"):
        return
    try:
        k = key_of(place)
        if not k or str(place).startswith(("new:", "auto")):
            return
        db = _load()
        k = _find(db, k)
        e = db.setdefault(k, {"place": str(place)[:80], "count": 0, "first": int(time.time()), "examples": []})
        e["count"] += 1
        e["last"] = int(time.time())
        p = str(place).strip()[:80]
        if p and p not in e["examples"]:
            e["examples"] = (e["examples"] + [p])[-5:]
        FILE.parent.mkdir(parents=True, exist_ok=True)
        tmp = FILE.with_suffix(f".{os.getpid()}.tmp")
        tmp.write_text(json.dumps(db, indent=1), encoding="utf-8")
        os.replace(tmp, FILE)
    except Exception:
        pass


def top(n=20, sets=None):
    """The most wanted places (not hidden, and not fitted by a ready place / map since), most asked first."""
    import direct_places as DP
    db = _load()
    first = {k: v for k, v in (sets or {}).items() if v.get("kind") in DP.FIRST_KINDS}
    out = []
    for k, e in db.items():
        if e.get("hidden"):
            continue
        if first and any(DP.fit_score(e["place"], sid, s) >= DP.READY_FIT for sid, s in first.items()):
            continue
        out.append({"key": k, **e})
    out.sort(key=lambda e: (-e["count"], -e.get("last", 0)))
    return out[:n]


def seed(sets):
    """The first time (no list yet): every set the studio made so far was a place no ready place covered - counted by
    name, so the list starts with what your videos have already wanted."""
    if FILE.exists():
        return False
    db = {}
    for sid, s in (sets or {}).items():
        if s.get("kind") != "made" or sid == "home":
            continue
        name = re.sub(r"\s*\d+$", "", str(s.get("name") or sid.replace("_", " "))).strip()
        k = key_of(name)
        if not k:
            continue
        k = _find(db, k)
        e = db.setdefault(k, {"place": name[:80], "count": 0, "first": int(time.time()), "examples": [],
                              "seeded": True})
        e["count"] += 1
        try:
            import setgen
            when = int(setgen.recipe_path(sid).stat().st_mtime)
        except Exception:
            when = int(time.time())
        e["last"] = max(e.get("last", 0), when)
        if name not in e["examples"]:
            e["examples"] = (e["examples"] + [name])[-5:]
    FILE.parent.mkdir(parents=True, exist_ok=True)
    FILE.write_text(json.dumps(db, indent=1), encoding="utf-8")
    return True


def hide(key):
    db = _load()
    if key in db:
        db[key]["hidden"] = True
        FILE.write_text(json.dumps(db, indent=1), encoding="utf-8")
    return key in db
