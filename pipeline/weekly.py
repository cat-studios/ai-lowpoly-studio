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


def pick(db, n, recent=(), kinds=None, used=(), rng=random, stagings=None, made=None):
    """n batch items: your own and starred ideas first (your kind stays; an idea's own only when it fits best), then the
    kind made least lately (recent: kinds, newest first) and an unused idea that suits THAT kind - Reddit's before the rest
    (far more unique ideas, the user, 2026-12-07), newest first - or, when none does, a topic of the kind's own. Topic first
    left the light kinds out: the news is rarely about a sofa (2026-12-16). used: autopick.used_topics().
    Once you approved enough method videos, about half of the videos made without you are method videos
    (autopick.wants_method; made: their kinds, newest first) on the newest idea, asking for the staging used least lately
    (stagings: autopick.recent_stagings(), read when first needed)."""
    import autopick
    import method
    import randomvid
    import templates
    try:
        from ideas import name_problem
    except Exception:
        name_problem = lambda *a, **k: ""         # noqa: E731
    # never a brand, franchise or a trending person's name (older ideas came before the ideas filter learned that)
    pool = [it for it in db.get("ideas", []) if not it.get("hidden") and not it.get("used")
            and not name_problem(f"{it.get('topic', '')}. {it.get('angle', '')}", it.get("trend") or "",
                                     subject=it.get("topic", ""))]
    pool.sort(key=lambda it: (it.get("source") not in PREFER_SOURCES, -float(it.get("added") or it.get("time") or 0)))
    kinds, recent, out = list(kinds or [k for k in templates.TEMPLATES if k not in templates.INTERNAL]), list(recent), []
    # (company comes with the kind: plan_items)
    left = [(it, autopick.fitting_kinds({**it, "co_stars": ["any"]})) for it in pool]
    if method.ready():                   # (not before: nothing read, nothing changes)
        made = [k for k, _ in autopick.recent_videos(auto=True)] if made is None else list(made)
    left.sort(key=lambda x: (not x[0].get("starred"), not autopick.by_hand(x[0])))
    while len(out) < n:
        it, fits = left[0] if left else ({}, [])
        if it.get("starred") or autopick.by_hand(it):
            left.pop(0)
            kind = autopick.pick_kind([k for k in fits if k in kinds] or fits, recent, rng)
        elif made is not None and autopick.wants_method(made):
            kind, stagings = "method", autopick.recent_stagings() if stagings is None else list(stagings)
            it = left.pop(0)[0] if left else {"topic": randomvid.topic_for(kind, [t for k, t in used if k == kind], rng)}
            import batch                      # (an idea's page of facts: the desk may fit)
            page = it.get("source") in batch.IDEA_PAGES and bool(it.get("url"))
            it = {**it, "staging": autopick.next_staging(stagings, rng, sourced=page)}
            stagings.insert(0, it["staging"])
        else:
            kind = autopick.pick_kind(kinds, recent, rng)
            at = next((i for i, (_, f) in enumerate(left) if kind in f), None)
            it = {"topic": randomvid.topic_for(kind, [t for k, t in used if k == kind], rng)} if at is None else left.pop(at)[0]
        out.append({**{k: it.get(k) for k in ("id", "topic", "angle", "titles", "trend", "starred", "source", "url", "where")}, "template": kind,
                    **({"staging": it["staging"]} if kind == "method" else {})})
        recent.insert(0, kind)
        if made is not None:
            made.insert(0, kind)
    return out


def roll_brainrot(items, chance, rng=random):
    """Brain rot mode by chance (0-100 %) for videos made without you: each item gets "brainrot": True or not
    (batch.py reads it per item). Never a method video: its captions are its own (the Void's quiet ones)."""
    chance = max(0.0, min(100.0, float(chance or 0)))
    for it in items:
        if it.get("template") != "method" and rng.random() * 100 < chance:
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


def spec_for(plan, db, base, postiz_on, recent=()):
    """The batch spec: pick()'s items (recent = the kinds made lately), brain rot by chance, a regular guest by chance
    (`guest_chance`, the one who fits the topic) and a reused set most of the time (`new_set_chance`). A kind that needs
    company is only made when there is some and its switch (`co_star_chance`, `guest_chance`) isn't 0."""
    import autopick
    import randomvid
    import story_editor
    import templates
    count = max(1, min(10, int(plan.get("count", 5))))
    regs, guests, co = regulars(), plan.get("guest_chance", 40), plan.get("co_star_chance", 25)
    ids = autopick.co_star_ids() if co else []
    alone = set() if ids else randomvid.NEEDS_CO_STAR - ({"conversation"} if regs and guests else set())
    items = pick(db, min(10, count * story_editor.CANDIDATES), recent, [k for k in templates.TEMPLATES if k not in alone | templates.INTERNAL],
                 autopick.used_topics())
    for it in items:         # 🌙 auto-make: in a random place, mood and time - before the guests, who may suit the place
        if not autopick.by_hand(it) and it["template"] not in randomvid.NEEDS_CO_STAR | {"method"} \
                and random.random() * 100 < float(plan.get("random_chance") or 0):
            it["random"] = randomvid.item()["random"]
    autopick.plan_items(items, regs, guests, plan.get("new_set_chance", 30), co_star_chance=co, co_stars=ids)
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
