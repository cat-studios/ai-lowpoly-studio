"""Auto-make's plan: the next three videos, each with a reason, in build/automake.json (docs/superpowers/specs/2026-12-31-automake-design.md).

{share: percent of skits it was made with, next: [slot, ...], now: the slot taken last + its job, turns: the styles tried, newest first}. A slot is ONE video: {id, style, why,
items}. Skits come in the share the user set (idle.skits), the two She talks styles, the new one ("method") and the old kinds, take turns
in between; all counted when a slot is TAKEN: a round whose scripts were all weak doesn't keep the others waiting.
- She talks: batch.py writes a script for each item and renders the best. Which ideas and kinds: weekly.pick.
- A skit: one item {with: the second character, texts: they text each other, touch: how it ends or ""}, and no idea: only the jokes built by
  hand (stories invented from an idea were weak in the tests). skits_web.start makes it.
The server takes the slots (web/server.py run_idle_batch).
"""
import uuid
from pathlib import Path

import autopick
import persona
import settings as S
import skit
import skit_story
import story_editor
import templates
import weekly

FILE = Path(__file__).resolve().parent.parent / "build" / "automake.json"
SKITS = FILE.parent.parent / "skits"
SLOTS = 3
KEPT = 50                                     # turns kept
STYLES = {"method": "the new one", "old": "the old one"}      # of She talks
ENDS = {"hug": "a hug", "kiss": "a kiss", "cheek_kiss": "a kiss on the cheek", "pat": "a pat on the head", "boop": "a boop on the nose",
        "hold_hands": "them holding hands", "high_five": "a high five", "lean": "them leaning on each other"}      # skit_story.TOUCHES


def _whole(slot):
    """Is it a slot as this code writes it? (a damaged file, or one of another version)"""
    try:
        if slot["style"] == "skit":
            [i] = slot["items"]
            return isinstance(i["with"], str) and isinstance(i["texts"], bool) and i["touch"] in ("", *ENDS)
        return slot["style"] in STYLES and bool(slot["items"]) and all(
            isinstance(i["topic"], str) and i["template"] in templates.TEMPLATES and (i["template"] == "method") == (slot["style"] == "method")
            and bool({i.get("id"), *(i.get("co_stars") or []), *(i.get("regulars") or [])}) for i in slot["items"])
    except (AttributeError, KeyError, TypeError, ValueError):
        return False


def load():
    """The plan on disk; whatever can't be read of it is left out, and fill() plans it anew."""
    st = S.read_json(FILE, {})
    rows = {k: st.get(k) if isinstance(st.get(k), list) else [] for k in ("next", "turns")}
    return {"share": st.get("share"), "next": [s for s in rows["next"] if _whole(s)][:SLOTS], "now": st.get("now") if _whole(st.get("now")) else None,
            "turns": [t for t in rows["turns"] if isinstance(t, str) and (t in STYLES or t == "skit")][:KEPT]}


def skit_next(seq, share):
    """Is it a skit's turn? seq: the styles, newest first; share: percent. Only the last few gaps between the rarer ones count, never how many
    there were: after a changed slider nothing is caught up. 30 % = after 2, 2 and 3 She talks ones."""
    rare, runs = min(share, 100 - share), [0]
    if not rare:
        return share > 0
    for s in seq:                             # so many of the others in a row, before each of the rarer ones
        if (s == "skit") == (share <= 50):
            runs.append(0)
        else:
            runs[-1] += 1
    gap, rest = divmod(100 - rare, rare)
    if rest and not any(r > gap for r in runs[1:round(rare / rest)]):
        gap += 1                              # (every so often one more, so 30 % isn't 33)
    return (runs[0] >= gap) == (share <= 50)


def next_style(st, share=0):
    """A skit when it's due, else the She talks style tried least recently; the slots already planned count."""
    seq = [s["style"] for s in reversed(st["next"])] + st["turns"]
    return "skit" if skit_next(seq, share) else max(STYLES, key=lambda s: seq.index(s) if s in seq else len(seq))


def _stops(look, *args):
    try:
        look(*args)
    except (SystemExit, Exception) as exc:    # (whatever it is: She talks goes on)
        return " ".join(str(exc).split()) or "no reason given"
    return ""


def cast():
    """({the id of who can play beside the main character: may the two kiss}, why nobody can: for the log, so without names)"""
    cfg = S.load_settings()
    main = cfg["active_character"]
    if why := _stops(skit.tools):
        return {}, why
    if _stops(skit.player, main, cfg):
        return {}, "your main character can't play in a skit (the Skits page says why)"
    bonds = persona.bonds(main)
    ids = {c: bool((bonds.get(c) or {}).get("kiss")) for c in S.character_ids() if c != main and not _stops(skit.player, c, cfg)}
    return ids, "" if ids else "no second character can play in a skit (the Skits page says why)"


def _played(story):
    """What counts of a skit's file (settings.glance). One that isn't written yet has the touch that was asked for."""
    scenes = story.get("scenes")
    return {"who": list(story.get("characters") or []), "texts": bool(story.get("texts")),
            "touch": ((scenes[-1].get("touch") or {}).get("do") if scenes else story.get("touch")) or ""}


def skits_made():
    """Every skit there is, yours too, the newest first."""
    files = sorted(((f.stat(), f) for f in SKITS.glob("skit_*.json")), key=lambda x: -x[0].st_mtime)
    return [x for st, f in files if (x := S.glance(f, _played, st))]


def choose_skit(ids, past):
    """The one item of a skit: who was in one least lately; about every fourth they text, about every third of the others ends with a touch.
    ids: cast()'s; past: the skits before it, the newest first. With two to play beside her each gets some of everything."""
    def ago(test, rows=past):
        return next((n for n, x in enumerate(rows) if test(x)), len(rows))
    who = max(ids, key=lambda c: ago(lambda x: c in x["who"]))

    def due(what, after, rows):               # (not with the one who had the last of these: they take turns, so it would always be the same)
        n = ago(lambda x: x[what], rows)
        return n >= after and (n == len(rows) or len(ids) == 1 or who not in rows[n]["who"])
    if due("texts", 3, past):                 # (only 8 jokes)
        return {"with": who, "texts": True, "touch": ""}
    touch = ""
    if due("touch", 2, [x for x in past if not x["texts"]]):
        touch = max((t for t in skit_story.TOUCHES if ids[who] or t not in skit_story.KISSES),
                    key=lambda t: (ago(lambda x: x["touch"] == t and who in x["who"]), ago(lambda x: x["touch"] == t)))
    return {"with": who, "texts": False, "touch": touch}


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


def why(slot, lately, seq=()):
    """One true sentence: why this one. lately: the kinds of the last ones; seq: the styles before it, newest first."""
    if slot["style"] == "skit":
        [i], n = slot["items"], next((n for n, s in enumerate(seq) if s == "skit"), None)
        count = dict(enumerate("one two three four five six seven eight nine".split(), 1)).get(n, n)
        return ("It's a skit's turn" if n is None else f"A skit, after {count} She talks turn{'s' * (n > 1)}" if n else "Another skit") \
            + (", they text each other" if i["texts"] else f", it should end with {ENDS[i['touch']]}" if i["touch"] else "")
    if slot["style"] == "old":
        first = _yours(slot["items"][0])
        if first:
            return f"Made from {first}" if all(_yours(i) == first for i in slot["items"]) else f"It tries {first} first"
        kinds = {i["template"] for i in slot["items"]}
        if lately and not kinds & lately:
            return f"Auto-make hasn't made {'this kind' if len(kinds) == 1 else 'these kinds'} for a while"
    return f"She talks has two styles that take turns: this is {STYLES[slot['style']]}"


def _empty(style):
    return {"id": uuid.uuid4().hex[:10], "style": style, "why": "", "items": []}


def fill(st, db, plan, broken=""):
    """Three slots that hold today, saved. What no longer does goes and something else takes its place, in the slot's style, so the
    turns stay. A new idea of yours doesn't wait behind the plan: the first old slot without one is planned again.
    plan: the settings `idle` (its chances). May ask the AI for a topic (randomvid.topic_for). broken: why no skit can be made now (the
    server knows). -> why there can be no skits, or "": then She talks has all the turns."""
    share = max(0, min(100, int(plan.get("skits") or 0)))
    players, no_skits = ({}, broken) if broken or not share else cast()
    share = share if players else 0
    recent, (regs, ids, alone) = autopick.recent_kinds(), weekly.company(plan)
    st["turns"] = st["turns"] or ["method" if k == "method" else "old" for k, _ in autopick.recent_videos(auto=True)]
    if st.get("share") != share or not share and any(s["style"] == "skit" for s in st["next"]):              # the slider was moved (or skits can't be made now, or can again): only what its turns still have stays
        old, st["next"], st["share"] = st["next"], [], share
        for _ in range(SLOTS):
            style = next_style(st, share)
            at = next((n for n, s in enumerate(old) if s["style"] == style), None)
            st["next"].append(_empty(style) if at is None else old.pop(at))
    ideas = {i.get("id"): i for i in db.get("ideas", [])}
    off = [k for k, chance in (("random", "random_chance"), ("brainrot", "brainrot_chance"), ("regulars", "guest_chance")) if not plan.get(chance)]
    used = set(autopick.used_topics(n=10))     # made since (only the last ones: a topic comes back when a kind has no new ones)
    for s in st["next"]:
        if s["style"] == "skit":
            s["items"] = [i for i in s["items"] if i["with"] in players and (players[i["with"]] or i["touch"] not in skit_story.KISSES)]
            continue
        s["items"] = [t for i in s["items"] if (t := _today(i, s["style"], ideas, regs, ids, alone, off, used))]
    while len(st["next"]) < SLOTS:
        st["next"].append(_empty(next_style(st, share)))
    waiting, talks = [i for i in weekly.unused(db) if _yours(i)], [s for s in [st["now"], *st["next"]] if s and s["style"] != "skit"]
    for s in st["next"]:
        if s["style"] == "old" and not any(map(_yours, s["items"])):
            others = [i for x in talks if x is not s for i in x["items"]]
            if {w["topic"].lower() for w in waiting} - {i["topic"].lower() for i in others}:
                s["items"] = []
            break
    lately = {*recent[:10], *(i["template"] for x in talks if x is st["now"] for i in x["items"])}
    made, seq = None, list(st["turns"])
    for s in st["next"]:
        if s["style"] == "skit" and not s["items"]:
            made = skits_made() if made is None else made
            planned = [{**i, "who": [i["with"]]} for x in reversed(st["next"]) if x["style"] == "skit" for i in x["items"]]
            s["items"] = [choose_skit(players, planned + made)]
        missing = story_editor.CANDIDATES - len(s["items"])
        if s["style"] != "skit" and missing > 0:      # (the one being made counts too: its ideas aren't marked used yet)
            planned = [i for x in talks for i in x["items"]]
            s["items"] = sorted(s["items"] + weekly.choose(plan, db, missing, recent, s["style"], planned), key=lambda i: not _yours(i))
        s["why"] = why(s, lately, seq)
        seq.insert(0, s["style"])
    S.write_json(FILE, st)
    return no_skits


def take(st, job):
    """The first slot is being made (job: its id): its style had its turn."""
    st["now"] = {**st["next"].pop(0), "job": job}
    st["turns"] = [st["now"]["style"], *st["turns"]][:KEPT]
    S.write_json(FILE, st)


def says(slot):
    """A slot in the log: its kinds and why, never the ideas or who plays."""
    if slot["style"] == "skit":
        return slot["why"]
    return f"{', '.join(dict.fromkeys(templates.get(i['template'])['name'] for i in slot['items']))} ({slot['why']})"
