"""Auto-make's plan: the next three videos, each with a reason, in build/automake.json (docs/superpowers/specs/2026-12-31-automake-design.md).

{next: [slot, ...], now: the slot taken last + its job, turns: the styles tried, newest first}. A slot is ONE video: {id, style, why,
items}: batch.py writes a script for each item and renders the best. The new She talks style ("method") and the old kinds take
turns, counted when a slot is TAKEN: a round whose scripts were all weak doesn't keep the other style waiting.
Which ideas and kinds: weekly.pick. The server takes the slots (web/server.py run_idle_batch).
"""
import uuid
from pathlib import Path

import autopick
import settings as S
import story_editor
import templates
import weekly

FILE = Path(__file__).resolve().parent.parent / "build" / "automake.json"
SLOTS = 3
KEPT = 50                                     # turns kept
STYLES = {"method": "the new She talks style", "old": "the old style"}


def _whole(slot):
    """Is it a slot as this code writes it? (a damaged file, or one of another version)"""
    try:
        return slot["style"] in STYLES and bool(slot["items"]) and all(
            isinstance(i["topic"], str) and i["template"] in templates.TEMPLATES and (i["template"] == "method") == (slot["style"] == "method")
            and bool({i.get("id"), *(i.get("co_stars") or []), *(i.get("regulars") or [])}) for i in slot["items"])
    except (AttributeError, KeyError, TypeError):
        return False


def load():
    """The plan on disk; whatever can't be read of it is left out, and fill() plans it anew."""
    st = S.read_json(FILE, {})
    rows = {k: st.get(k) if isinstance(st.get(k), list) else [] for k in ("next", "turns")}
    return {"next": [s for s in rows["next"] if _whole(s)][:SLOTS], "now": st.get("now") if _whole(st.get("now")) else None,
            "turns": [t for t in rows["turns"] if isinstance(t, str) and t in STYLES][:KEPT]}


def next_style(st):
    """The style tried least recently, counting the slots already planned."""
    seq = [s["style"] for s in reversed(st["next"])] + st["turns"]
    return max(STYLES, key=lambda s: seq.index(s) if s in seq else len(seq))


def _today(item, style, ideas, regs, ids, alone, off=(), used=()):
    """The item with its idea as it is now, or None when it can't be made like this any more. off: what was switched off since
    (its chance is 0); used: (kind, topic) of the last videos."""
    if any(item.get(k) for k in off) or (item["template"], item["topic"]) in used:
        return None
    if not set(item.get("co_stars") or []) <= set(ids) or not set(item.get("regulars") or []) <= {a.get("id") for a in regs}:
        return None
    if item["template"] in alone and not autopick.by_hand(item):       # (your own idea is made anyway: batch.py)
        return None
    if item.get("id") is None:                                         # a topic of the kind's own
        return item
    idea = ideas.get(item["id"])
    if not idea or idea.get("hidden") or idea.get("used") or autopick.by_hand(idea) != autopick.by_hand(item) \
            or style == "method" and idea.get("starred"):              # (yours since then: it keeps its own kind)
        return None
    return {**item, **{k: idea.get(k) for k in weekly.FIELDS}}


def _yours(i):
    return "your own idea" if i.get("source") == "mine" else "an idea you starred" if i.get("starred") \
        else "an idea you had titles written for" if autopick.by_hand(i) else ""


def why(slot, lately):
    """One true sentence: why this one. lately: the kinds of the last ones."""
    if slot["style"] == "old":
        first = _yours(slot["items"][0])
        if first:
            return f"Made from {first}" if all(_yours(i) == first for i in slot["items"]) else f"It tries {first} first"
        kinds = {i["template"] for i in slot["items"]}
        if lately and not kinds & lately:
            return f"Auto-make hasn't made {'this kind' if len(kinds) == 1 else 'these kinds'} for a while"
    return f"The two styles take turns: this is {STYLES[slot['style']]}"


def fill(st, db, plan):
    """Three slots that hold today, saved. What no longer does goes and something else takes its place, in the slot's style, so the
    turns stay. A new idea of yours doesn't wait behind the plan: the first old slot without one is planned again.
    plan: the settings `idle` (its chances). May ask the AI for a topic (randomvid.topic_for)."""
    recent, (regs, ids, alone) = autopick.recent_kinds(), weekly.company(plan)
    st["turns"] = st["turns"] or ["method" if k == "method" else "old" for k, _ in autopick.recent_videos(auto=True)]
    ideas = {i.get("id"): i for i in db.get("ideas", [])}
    off = [k for k, chance in (("random", "random_chance"), ("brainrot", "brainrot_chance"), ("regulars", "guest_chance")) if not plan.get(chance)]
    used = set(autopick.used_topics(n=10))     # made since (only the last ones: a topic comes back when a kind has no new ones)
    for s in st["next"]:
        s["items"] = [t for i in s["items"] if (t := _today(i, s["style"], ideas, regs, ids, alone, off, used))]
    while len(st["next"]) < SLOTS:
        st["next"].append({"id": uuid.uuid4().hex[:10], "style": next_style(st), "why": "", "items": []})
    waiting = [i for i in weekly.unused(db) if _yours(i)]
    for s in st["next"]:
        if s["style"] == "old" and not any(map(_yours, s["items"])):
            others = [i for x in [st["now"], *st["next"]] if x and x is not s for i in x["items"]]
            if any(w.get("id") not in {i.get("id") for i in others} and w["topic"].lower() not in {i["topic"].lower() for i in others} for w in waiting):
                s["items"] = []
            break
    lately = {*recent[:10], *(i["template"] for i in (st["now"] or {"items": []})["items"])}
    for s in st["next"]:
        missing = story_editor.CANDIDATES - len(s["items"])
        if missing > 0:                       # (the one being made counts too: its ideas aren't marked used yet)
            planned = [i for x in [st["now"], *st["next"]] if x for i in x["items"]]
            s["items"] = sorted(s["items"] + weekly.choose(plan, db, missing, recent, s["style"], planned), key=lambda i: not _yours(i))
        s["why"] = why(s, lately)
    S.write_json(FILE, st)


def take(st, job):
    """The first slot is being made (job: its id): its style had its turn."""
    st["now"] = {**st["next"].pop(0), "job": job}
    st["turns"] = [st["now"]["style"], *st["turns"]][:KEPT]
    S.write_json(FILE, st)


def says(slot):
    """A slot in the log: its kinds and why, never the ideas."""
    return f"{', '.join(dict.fromkeys(templates.get(i['template'])['name'] for i in slot['items']))} ({slot['why']})"
