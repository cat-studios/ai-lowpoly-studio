"""
The weekly plan: on the day and hour set in Settings (plan.*), the studio picks fresh ideas from the Ideas page and
makes one video from each (a batch, pipeline/batch.py) - and when each render is done, a Postiz DRAFT for it, so
the week's videos are waiting as drafts (never scheduled or published).

The web server checks once every few minutes (web/server.py plan_loop); ▶ Run it now on the Ideas page runs it at
once. State (the last week it ran) in build/weekly_plan.json.
"""
import json
import random
import re
import time
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / "build" / "weekly_plan.json"
DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


def state():
    try:
        return json.loads(STATE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_state(st):
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(st, indent=1), encoding="utf-8")


def week_of(now):
    y, w, _ = now.isocalendar()
    return f"{y}-W{w:02d}"


def due(plan, st, now=None):
    """True when the plan is on, it's the day and hour (or later that day), and it hasn't run this week."""
    now = now or datetime.now()
    if not plan.get("on"):
        return False
    day = DAYS.index(plan.get("day", "mon")) if plan.get("day", "mon") in DAYS else 0
    return now.weekday() == day and now.hour >= int(plan.get("hour", 3)) and st.get("last_week") != week_of(now)


PREFER_SOURCES = ("reddit",)      # idea sources used before the others (pick, ideas.fresh)


def kind_rank():
    """Kinds of video, best first by average views on the Stats page (kinds with 2+ numbers only)."""
    try:
        import learn
        import templates
        if learn.model()[2]:                 # enough numbers: every kind, best lift first (learn.py)
            return learn.rank("kind", list(templates.TEMPLATES))
        import stats
        return [e["value"] for e in stats.summary()["by"].get("kind", []) if e["videos"] >= 2]
    except Exception:              # no numbers (or Stats broken): the plan keeps its plain order
        return []


def pick(db, n, rank=(), fits=None):
    """n ideas: never used or hidden, starred first, then Reddit's, then the rest, newest first - mixed kinds of video (one of each before
    a second of any). rank = kinds best first: they're taken first, so with more kinds than slots the weakest drop out.
    fits(idea) -> the kinds it could be (default: only the one it came with): each kind in turn gets the newest idea
    that suits it, so a kind few topics suit isn't left waiting for one to come by."""
    try:
        from ideas import name_problem
    except Exception:
        name_problem = lambda *a: ""         # noqa: E731
    # never a brand, franchise or a trending person's name (older ideas came before the ideas filter learned that)
    pool = [it for it in db.get("ideas", []) if not it.get("hidden") and not it.get("used")
            and not name_problem(f"{it.get('topic', '')}. {it.get('angle', '')}", it.get("trend") or "",
                                     subject=it.get("topic", ""))]
    pool.sort(key=lambda it: -float(it.get("added") or it.get("time") or 0))
    # tiers, each used up before the next: starred, then Reddit (far more unique ideas than the news / trends
    # sources - the user, 2026-12-07), then the rest; inside a tier, mixed kinds (one of each before a second)
    tiers = [[it for it in pool if it.get("starred")],
             [it for it in pool if not it.get("starred") and it.get("source") in PREFER_SOURCES],
             [it for it in pool if not it.get("starred") and it.get("source") not in PREFER_SOURCES]]
    out = []
    for tier in tiers:
        left = [(it, fits(it) if fits else [it.get("template") or "what_if"]) for it in tier]
        order = list(dict.fromkeys(k for _, kinds in left for k in kinds))
        order.sort(key=lambda k: rank.index(k) if k in rank else len(rank))     # unranked kinds keep their order
        while len(out) < n and left:
            for k in order:
                at = next((i for i, (_, kinds) in enumerate(left) if k in kinds), None)
                if at is not None and len(out) < n:
                    out.append(left.pop(at)[0])
    return out


def roll_brainrot(items, chance, rng=random):
    """Brain rot mode by chance (0-100 %) for videos made without you: each item gets "brainrot": True or not
    (batch.py reads it per item)."""
    chance = max(0.0, min(100.0, float(chance or 0)))
    for it in items:
        if rng.random() * 100 < chance:
            it["brainrot"] = True
    return items


def regulars():
    try:
        import actors
        return actors.regulars()
    except Exception:
        return []


def calendar_for(plan):
    """Settings `calendar` ("" / "instagram" / "facebook" / "instagram,facebook" / "both"): the platform(s) auto-made
    videos go on the post calendar for ("instagram,facebook"), else None."""
    import schedule
    want = str(plan.get("calendar") or "").strip().lower()
    if want == "both":                    # the older setting: Instagram + Facebook
        want = "instagram,facebook"
    elif want == "all":
        want = ",".join(schedule.PLATFORMS)
    plats = [p for p in re.split(r"[,\s+]+", want) if p in schedule.PLATFORMS]
    return ",".join(dict.fromkeys(plats)) or None


def spec_for(plan, db, base, postiz_on, rank=None):
    """The batch spec: ideas (rank = kinds to take first, default = best by Stats; every kind an idea fits counts), brain rot by chance, a regular
    guest by chance (`guest_chance`, the one who fits the topic) and a reused set most of the time (`new_set_chance`)."""
    import autopick
    import story_editor
    count = max(1, min(10, int(plan.get("count", 5))))
    ideas = pick(db, min(10, count * story_editor.CANDIDATES), kind_rank() if rank is None else rank,
                 autopick.fitting_kinds)
    items = [{k: it.get(k) for k in ("id", "topic", "angle", "template", "titles", "trend", "starred", "source")}
             for it in ideas]
    autopick.plan_items(items, regulars(), plan.get("guest_chance", 40), plan.get("new_set_chance", 30),
                        co_star_chance=plan.get("co_star_chance", 25))
    return {"ideas": roll_brainrot(items, plan.get("brainrot_chance", 0)),
            "best": count,                                # batch.py writes them all and renders the best `count`
            "length": str(plan.get("length") or "medium"), "note": "", "model": "", "regulars": [],
            "render": True, "drafts": bool(plan.get("drafts", True)) and postiz_on,
            "calendar": calendar_for(plan), "calendar_skip_warn": bool(plan.get("calendar_skip_warn", True)),
            "weekly": datetime.now().strftime("%Y-%m-%d"), "base": base}


def mark_ran(now=None, job=None):
    now = now or datetime.now()
    st = state()
    st.update(last_week=week_of(now), last_run=time.time(), job=job)
    save_state(st)
