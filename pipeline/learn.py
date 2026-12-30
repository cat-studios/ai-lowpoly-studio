"""🧠 Learning from the numbers: which kinds of video, hook styles, lengths... do better on your account, and
nudging the videos made without you (idle auto-make, the weekly plan) towards them.

Score of a video = how many times the usual its posts did, averaged over the platforms it's on: the views against that
platform's own median, and at half a platform's weight each the engagement ((likes + 2 comments + 3 shares + 3 saves) for
its views) and YouTube's % watched against videos of about its length. All in logs, so twice as good and half as good
cancel out and one viral post doesn't drown the rest; a missing platform, or a post under GROWN days old, isn't counted.
(A post with no date of its own takes another date of the same video.)
A trait's lift = its videos' mean score, pulled towards the usual as if it had PRIOR more usual videos (few videos ->
close to 1.0). 1.4 = those videos do 40 % better than your usual one.
`sure` = it has SURE videos and stands out more than luck does (PROOF); only then choose() and rank() lean on it.
choose(): with `explore` % chance a plain pick (variety, and traits with no numbers get tried), else a draw weighted by
lift squared; when that lands on a value that isn't sure, the plain pick says which of those. Nothing changes until
MIN_VIDEOS videos have numbers. Settings `learn {on, explore, min_videos}`.
"""
import math
import random
import sys
import time
from datetime import datetime
from pathlib import Path
from statistics import fmean, median, pstdev

sys.path.insert(0, str(Path(__file__).resolve().parent))
import settings as S  # noqa: E402
import stats  # noqa: E402

GROWN = 3              # days: a younger post is still collecting its views
PRIOR = 3              # a trait counts as this many extra usual videos (shrinks lifts of traits with few videos)
SURE = 8               # videos a trait value needs to be `sure`: with 3-5, luck alone looked like a winner
PROOF = 2.5            # and how far from the usual, in standard errors: at 2 shuffled scores "proved" something 1 time in 6
DIMS = {               # trait -> what the Stats page calls it
    "kind": "Kind of video", "hook_style": "Hook style", "length": "Length", "brainrot": "Brain rot",
    "keyword": "Comment keyword", "guest": "Someone else in it", "staging": "Staging",
    "set": "Place", "cover": "Cover posted",
}
LIFT_MIN, LIFT_MAX = 0.4, 2.5


def cfg():
    c = S.load_settings().get("learn") or {}
    return {"on": c.get("on", True), "explore": max(0, min(100, int(c.get("explore", 30)))),
            "min_videos": max(2, int(c.get("min_videos", 6)))}


def _young(post):
    """Was it under GROWN days old when its numbers were read? (No date = no.)"""
    try:
        born = datetime.fromisoformat(post["published"]).timestamp()
    except (KeyError, TypeError, ValueError):
        return False
    return (post.get("updated") or time.time()) - born < GROWN * 86400


def _posts(r):
    """{platform: (views, engagement points or None: not known)} of a video's posts that are old enough."""
    out, dates = {}, [(p or {}).get("published") for p in (r, r.get("yt"), r.get("fb"))]
    known = next((d for d in dates if d), None)
    for p, views in stats.post_views(r).items():
        post = r if p == "ig" else r[p]
        if not _young({**post, "published": post.get("published") or known}):
            points = [w * post[k] for k, w in (("likes", 1), ("comments", 2), ("shares", 3), ("saved", 3))
                      if post.get(k) is not None]
            out[p] = (views, sum(points) if points else None)
    return out


def _times(x, usual, k):
    """How many times the usual, as a log; `k` keeps 0 and tiny numbers from exploding."""
    return math.log((x + k) / (usual + k))


def _watched(r):
    return (r.get("yt") or {}).get("avg_view_pct") if "yt" in _posts(r) else None


def scores(rows):
    """[(row, score)] for rows with a post that counts; 0 = your usual video. Not gameplay or skits: no script to learn from."""
    rows = [(r, p) for r, p in ((r, _posts(r)) for r in rows if r.get("template") not in stats.NO_SCRIPT) if p]
    usual = {}
    for name in {n for _, p in rows for n in p}:
        mine = [p[name] for _, p in rows if name in p]
        usual[name] = median(v for v, _ in mine), median([e / v for v, e in mine if v and e is not None] or [0])
    seen = [(r.get("seconds") or 0, _watched(r)) for r, _ in rows if _watched(r)]
    out = []
    for r, posts in rows:
        terms = [(1, _times(v, usual[n][0], 10)) for n, (v, _) in posts.items()]
        liked = [_times(e, usual[n][1] * v, 3) for n, (v, e) in posts.items() if e is not None]
        if liked:
            terms.append((0.5, fmean(liked)))
        if _watched(r):                              # shorter videos are watched further: against the 11 nearest in length
            near = sorted(seen, key=lambda x: abs(x[0] - (r.get("seconds") or 0)))[:11]
            terms.append((0.5, _times(_watched(r), median(pct for _, pct in near), 10)))
        out.append((r, sum(w * x for w, x in terms) / sum(w for w, _ in terms)))
    mid = fmean(s for _, s in out) if out else 0
    return [(r, s - mid) for r, s in out]


def traits(r):
    """The traits of one Stats row (stats.summary rows: facts + numbers)."""
    secs = r.get("seconds")
    return {"kind": r.get("template") or "what_if", "hook_style": r.get("hook_style") or "?",
            "length": stats.length_bucket(secs), "brainrot": "yes" if r.get("brainrot") else "no",
            "keyword": "yes" if r.get("keyword") else "no", "guest": "yes" if r.get("guest") else "no",
            "staging": r.get("staging") or "-",             # (a method video's; "-" = not one)
            "set": r.get("set") or "?", "cover": (r.get("posted_cover") or "?").upper()}


def lifts(rows):
    """({dim: {value: {"lift", "videos", "avg", "sure"}}}, videos that count) - avg = the median views of one post; "?"
    values (made before a trait was recorded) left out."""
    sc = scores(rows)
    sd = pstdev(s for _, s in sc) if sc else 0
    got = {d: {} for d in DIMS}
    for r, s in sc:
        for d, v in traits(r).items():
            if v != "?":
                got[d].setdefault(v, []).append((s, [views for views, _ in _posts(r).values()]))
    return {d: {v: {"lift": round(max(LIFT_MIN, min(LIFT_MAX, math.exp(sum(s for s, _ in x) / (len(x) + PRIOR)))), 2),
                    "videos": len(x), "avg": round(median(n for _, views in x for n in views)),
                    "sure": len(x) >= SURE and sd > 1e-9 and abs(fmean(s for s, _ in x)) * len(x) ** 0.5 / sd >= PROOF}
                for v, x in vals.items()} for d, vals in got.items()}, len(sc)


_CACHE = {}
CACHE_S = 600          # the server (idle auto-make) reads Stats again after this long


def model(rows=None):
    """(lifts, videos with numbers, active?). Without rows: Stats' own, read again after CACHE_S, and not at all while
    learning is off. The settings are asked every time, so the switch works at once."""
    c = cfg()
    if rows is not None:
        lf, n = lifts(rows)
    elif not c["on"]:
        return {}, 0, False
    else:
        if "m" not in _CACHE or time.time() - _CACHE["at"] >= CACHE_S:
            try:
                rows = stats.summary()["rows"]
            except Exception:
                rows = []
            _CACHE.update(m=lifts(rows), at=time.time())
        lf, n = _CACHE["m"]
    return lf, n, bool(c["on"]) and n >= c["min_videos"]


def _lean(lf, dim, option):
    """The lift a pick goes by: 1.0 unless it's `sure`."""
    e = (lf.get(dim) or {}).get(option) or {}
    return e["lift"] if e.get("sure") else 1.0


def choose(dim, options, rng=random, fallback=None, m=None):
    """One of `options` for trait `dim`: the plain pick (fallback(options) or random) `explore` % of the time or
    while learning is off / has too few videos; else weighted by lift squared, the plain pick among those not `sure`."""
    options = list(options)
    if not options:
        return None
    plain = fallback or rng.choice
    lf, _, active = m or model()
    if not active or rng.random() * 100 < cfg()["explore"]:
        return plain(options)
    lean = {o: _lean(lf, dim, o) for o in options}
    got = rng.choices(options, weights=[lean[o] ** 2 for o in options], k=1)[0]
    return got if lean[got] != 1 else plain([o for o in options if lean[o] == 1])


def rank(dim, options, m=None):
    """options, best lift first (not `sure` = 1.0); the given order when learning isn't active."""
    lf, _, active = m or model()
    if not active:
        return list(options)
    return sorted(options, key=lambda o: -_lean(lf, dim, o))


def report(rows):
    """For the Stats page: what was learned and whether it's used. `waiting` = videos whose posts are all too young."""
    lf, n, active = model(rows)
    c = cfg()
    dims = []
    for d, label in DIMS.items():
        vals = sorted(({"value": v, **e} for v, e in lf[d].items()), key=lambda e: -e["lift"])
        if vals:
            dims.append({"dim": d, "label": label, "values": vals})
    return {"videos": n, "active": active, "on": c["on"], "explore": c["explore"], "min_videos": c["min_videos"],
            "waiting": sum(1 for r in rows if r.get("template") not in stats.NO_SCRIPT and stats.post_views(r) and not _posts(r)),
            "dims": dims}
