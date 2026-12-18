"""🧠 Learning from the numbers: which kinds of video, hook styles, lengths... do better on your account, and
nudging the videos made without you (idle auto-make, the weekly plan) towards them.

Score of a video (0..1) = 0.7 x where its views rank among your videos with numbers + 0.3 x where its engagement
((likes + 2 comments + 3 shares + 3 saves) / views) ranks. Ranks, not raw views: one viral video doesn't drown the rest,
and old videos that kept collecting views count like the others.
A trait's lift = its videos' mean score, pulled towards the middle (0.5) as if it had PRIOR more average videos (few
videos -> close to 1.0), divided by 0.5. 1.3 = those videos rank 30 % better than average.
choose(): with `explore` % chance a plain pick (variety, and traits with no numbers get tried), else weighted by lift
squared. Nothing changes until MIN_VIDEOS videos have numbers. Settings `learn {on, explore, min_videos}`.
"""
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import settings as S  # noqa: E402

PRIOR = 3              # a trait counts as this many extra average videos (shrinks lifts of traits with few videos)
DIMS = {               # trait -> what the Stats page calls it
    "kind": "Kind of video", "hook_style": "Hook style", "length": "Length", "brainrot": "Brain rot",
    "keyword": "Comment keyword", "guest": "Someone else in it", "staging": "Staging",
}
LIFT_MIN, LIFT_MAX = 0.4, 2.5


def cfg():
    c = S.load_settings().get("learn") or {}
    return {"on": c.get("on", True), "explore": max(0, min(100, int(c.get("explore", 30)))),
            "min_videos": max(2, int(c.get("min_videos", 6)))}


def _views(r):
    for v in (r.get("views"), r.get("reach"), (r.get("yt") or {}).get("views"), (r.get("fb") or {}).get("views")):
        if v is not None:
            return float(v)
    return None


def _engagement(r):
    v = _views(r)
    if not v:
        return None
    return (float(r.get("likes") or 0) + 2 * float(r.get("comments") or 0) + 3 * float(r.get("shares") or 0)
            + 3 * float(r.get("saved") or 0)) / v


def _ranks(vals):
    """value -> 0..1 by rank (ties share the mean rank); None stays None."""
    have = sorted(v for v in vals if v is not None)
    if len(have) < 2:
        return [0.5 if v is not None else None for v in vals]
    out = []
    for v in vals:
        if v is None:
            out.append(None)
            continue
        lo = sum(1 for x in have if x < v)
        eq = sum(1 for x in have if x == v)
        out.append((lo + (eq - 1) / 2) / (len(have) - 1))
    return out


def scores(rows):
    """[(row, score 0..1)] for rows with views."""
    rows = [r for r in rows if _views(r) is not None]
    vr = _ranks([_views(r) for r in rows])
    er = _ranks([_engagement(r) for r in rows])
    return [(r, 0.7 * a + 0.3 * (b if b is not None else 0.5)) for r, a, b in zip(rows, vr, er)]


def traits(r):
    """The traits of one Stats row (stats.summary rows: facts + numbers)."""
    import stats
    secs = r.get("seconds")
    return {"kind": r.get("template") or "what_if", "hook_style": r.get("hook_style") or "?",
            "length": stats.length_bucket(secs), "brainrot": "yes" if r.get("brainrot") else "no",
            "keyword": "yes" if r.get("keyword") else "no", "guest": "yes" if r.get("guest") else "no",
            "staging": r.get("staging") or "-"}             # (a method video's; "-" = not one)


def lifts(rows):
    """{dim: {value: {"lift", "videos", "score"}}} - "?" values (made before a trait was recorded) left out."""
    sc = scores(rows)
    out = {d: {} for d in DIMS}
    for r, s in sc:
        for d, v in traits(r).items():
            if v in ("?", None):
                continue
            e = out[d].setdefault(v, {"sum": 0.0, "videos": 0})
            e["sum"] += s
            e["videos"] += 1
    for d in out:
        for v, e in out[d].items():
            mean = (e["sum"] + PRIOR * 0.5) / (e["videos"] + PRIOR)
            e.update(lift=round(max(LIFT_MIN, min(LIFT_MAX, mean / 0.5)), 2), score=round(e["sum"] / e["videos"], 2))
            e.pop("sum")
    return out, len(sc)


_CACHE = {}
CACHE_S = 600          # the server (idle auto-make) reads Stats again after this long


def model(rows=None):
    """(lifts, videos with numbers, active?) - read from Stats once per process unless rows are given."""
    import time
    cached = rows is None
    if cached:
        if "m" in _CACHE and time.time() - _CACHE["at"] < CACHE_S:
            return _CACHE["m"]
        try:
            import stats
            rows = stats.summary()["rows"]
        except Exception:
            rows = []
    lf, n = lifts(rows)
    c = cfg()
    m = (lf, n, bool(c["on"]) and n >= c["min_videos"])
    if cached:
        _CACHE.update(m=m, at=time.time())
    return m


def choose(dim, options, rng=random, fallback=None, m=None):
    """One of `options` for trait `dim`: the plain pick (fallback(options) or random) `explore` % of the time or
    while learning is off / has too few videos; else weighted by lift squared (an option with no numbers = 1.0)."""
    options = list(options)
    if not options:
        return None
    plain = (lambda: fallback(options)) if fallback else (lambda: rng.choice(options))
    lf, _, active = m or model()
    if not active or rng.random() * 100 < cfg()["explore"]:
        return plain()
    table = lf.get(dim) or {}
    weights = [(table.get(o) or {}).get("lift", 1.0) ** 2 for o in options]
    return rng.choices(options, weights=weights, k=1)[0]


def rank(dim, options, m=None):
    """options, best lift first (no numbers = 1.0); the given order when learning isn't active."""
    lf, _, active = m or model()
    if not active:
        return list(options)
    table = lf.get(dim) or {}
    return sorted(options, key=lambda o: -(table.get(o) or {}).get("lift", 1.0))


def report(rows=None):
    """For the Stats page: what was learned and whether it's used."""
    lf, n, active = model(rows)
    c = cfg()
    dims = []
    for d, label in DIMS.items():
        vals = sorted(({"value": v, **e} for v, e in lf[d].items()), key=lambda e: -e["lift"])
        if vals:
            dims.append({"dim": d, "label": label, "values": vals})
    return {"videos": n, "active": active, "on": c["on"], "explore": c["explore"], "min_videos": c["min_videos"],
            "dims": dims}
