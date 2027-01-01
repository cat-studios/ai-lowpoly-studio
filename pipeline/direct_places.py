"""Auto-director, part 2: places and the cast plan. Matching sets to place names, the AI's scene and cast plans merged
into the shots, one entrance per stay."""
import re

import catalog
from direct_lines import (  # noqa: F401
    ARRIVAL_CAMS,
    GROUP_WORDS, ROLE_PEOPLE, _merge_cutaway_beats, _stage_for_events, apply_styles, cast_kind, place_named)


BODY_PARTS = set("head heads hand hands arm arms leg legs foot feet eye eyes ear ears nose mouth face tooth teeth "
                 "finger fingers toe toes body tummy belly stomach brain heart skin hair tongue".split())
# things the AI's cast step sometimes calls people ("the sun crashed in" got a human body)
NOT_PEOPLE = set("sun moon star stars cloud clouds rain storm wind lightning rainbow planet comet meteor sky "
                 "light shadow ghost_light clock alarm_clock tv phone robot_arm car bus truck van train plane".split())

# Things with no shape to show: a cutaway / [show:] of them came out as coloured boxes or was dropped after minutes of
# designing ("cold air", "sunlight", "immune system", "words", "patterns" - 2026-12-03)
ABSTRACT_THINGS = set("""air cold heat warmth hot sunlight light sound sounds noise music silence time idea ideas thought
thoughts feeling feelings emotion emotions love fear energy power force gravity speed pressure temperature weather
number numbers math maths data information internet signal signals answer answers question questions word words
pattern patterns next repeat memory memories dream dreams mind luck chance future past history truth lie lies fact
facts myth myths system systems immune breath breathing smell taste touch sleep dryness humidity happiness sadness
rule rules law laws reason reasons step steps process science physics chemistry logic code ai algorithm""".split())


def is_abstract(words):
    """True when every word of a thing's name (after a/the/some...) is a thing with no shape (ABSTRACT_THINGS)."""
    ws = [re.sub(r"[^a-z]", "", str(w).lower()) for w in words]
    ws = [w for w in ws if w and w not in ("a", "an", "the", "some", "my", "your", "of", "and", "dry", "warm",
                                            "cold", "tiny", "big", "winter", "summer")] or \
        [re.sub(r"[^a-z]", "", str(w).lower()) for w in words if str(w).strip()]
    return bool(ws) and all(w in ABSTRACT_THINGS or w.rstrip("s") in ABSTRACT_THINGS for w in ws)
ARRIVALS = ("enter", "crash_in", "appear", "fall", "fly_by", "run_to", "walk_to")
SELF_WORDS = {"me", "i", "myself", "narrator", "main_character", "the_main_character", "she", "her", "speaker"}


def add_cast_plan(result, plan, skip=()):
    """Merge an AI cast plan (llm.find_cast) into a directed result. Hand-written '+name' directions win.
    skip: the main characters' names/ids - the AI sometimes casts her (a second, blocky "catgirl" in every shot)."""
    if not isinstance(plan, dict):
        return result
    import direct_story
    shots, cast = result["shots"], result.setdefault("cast", {})
    flat = lambda s: re.sub(r"[^a-z0-9]+", "", str(s).lower())    # noqa: E731 - "Cat girl" == "catgirl"
    skip = {flat(s) for s in skip if s} | {flat(s) for s in SELF_WORDS} | BODY_PARTS   # a "head" was cast (an imported celebrity head played it)
    skip |= {"bubble", "meter", "counter", "tag", "label", "sticker", "count", "score"}   # [bubble: in...] is an overlay
    for name, info in (plan.get("cast") or {}).items():
        who = re.sub(r"[^a-z0-9_]+", "", str(name).lower().replace(" ", "_"))[:24]
        if not who or not isinstance(info, dict) or flat(who) in skip:
            continue
        if who not in cast and any(set(who.split("_")) < set(k.split("_")) for k in cast):
            continue                         # "past" when the script has +past_self: the same one, half-named
        if set(who.split("_")) & GROUP_WORDS:
            # "crowd", "audience": a group of the user's imported people (or animals) - only when it can be built;
            # a made-up shape for "feline_army" was four boxes
            try:
                import imported
                ok = imported.crowd_def(who, str(info.get("looks") or "")) is not None
            except Exception:
                ok = False
            if not ok:
                continue
            info = dict(info, type="thing")
        cur = cast.get(who) or {}
        if not cur.get("looks") or cur.get("looks") == who.replace("_", " "):
            cur["looks"] = str(info.get("looks") or who.replace("_", " "))[:120]
        cur["type"] = info.get("type") if info.get("type") in ("person", "thing") else cur.get("type") or cast_kind(who)
        if cur["type"] == "person" and who in NOT_PEOPLE:
            cur["type"] = "thing"
        cast[who] = cur
    for e in plan.get("events") or []:
        try:
            i = int(e.get("line"))
        except Exception:
            continue
        who = re.sub(r"[^a-z0-9_]+", "", str(e.get("who", "")).lower().replace(" ", "_"))[:24]
        if not (0 <= i < len(shots)) or who not in cast:
            continue
        shot = shots[i]
        if any(x["who"] == who for x in shot.get("events", [])):
            continue                         # the script already says what they do here
        if e.get("do") in ARRIVALS and any(x["who"] == who and x.get("do") in ARRIVALS
                                            for s in shots for x in s.get("events", [])):
            continue                         # the script brings them in itself: one entrance, not two
        g = shot.get("beat_group")
        said = " ".join(s.get("line", "") for s in shots[i:i + 8] if g is None or s.get("beat_group") in (g, g + 1)) \
            if isinstance(g, int) else shot.get("line", "")
        if cast[who]["type"] == "thing" and not any(x["who"] == who for s in shots for x in s.get("events", [])):
            if not direct_story.named_in(who, said):
                continue                     # only things the line names come on (the user, 2026-12-11)
        verb = e.get("do") if (e.get("do") in catalog.CAST_VERBS or e.get("do") in catalog.ANIMS) else "enter"
        if cast[who]["type"] == "thing" and verb in catalog.ANIMS and verb not in catalog.CAST_VERBS:
            verb = "shake"
        ev = {"who": who, "do": verb}
        if e.get("from") in catalog.FROM_SIDES:
            ev["from"] = e["from"]
        shot.setdefault("events", []).append(ev)
        _stage_for_events(shot, {})
    tidy_events(shots, cast)
    apply_styles(shots, cast)
    direct_story.only_full_screen(shots, cast)
    result["cast"] = in_use_cast(shots, cast)
    return result


def in_use_cast(shots, cast):
    """The cast without those nothing is left of: no event, and no cutaway that needs its cast entry (a framed picture, a
    "cut_close" thing)."""
    used = {e["who"] for s in shots for e in s.get("events", [])}
    cuts = {("_".join(re.findall(r"[a-z]+", str(s["cutaway"]).lower()))[:24], bool(s.get("cut_close"))) for s in shots if s.get("cutaway")}
    return {k: v for k, v in cast.items() if k in used or (k, True) in cuts
            or (k, False) in cuts and isinstance(v, dict) and v.get("frame")}


ARRIVE_VERBS = {"enter", "crash_in", "appear", "run_to", "walk_to", "fall"}
LEAVE_VERBS = {"exit", "vanish"}


def tidy_events(shots, cast):
    """One entrance per stay: someone already on stage doesn't enter again until they've left (the wizard "entered"
    three times in a row, 2026-11-27), and people are never "held" (hold = a thing in her hand). Cutaway events
    don't count - a cutaway subject comes and goes on its own. Changes `shots` in place."""
    on = set()
    for s in shots:
        evs = s.get("events")
        if not evs:
            continue
        keep = []
        for e in evs:
            who, do = e.get("who"), e.get("do")
            person = ((cast or {}).get(who) or {}).get("type", cast_kind(who or "")) == "person"
            if do == "hold" and person:
                continue
            if not e.get("cutaway") and do in ARRIVE_VERBS and who in on and do not in ("run_to", "walk_to"):
                continue
            if not e.get("cutaway"):
                if do in ARRIVE_VERBS:
                    on.add(who)
                elif do in LEAVE_VERBS or do in ("fly_by", "fling") and not person:   # (a thing is gone after those)
                    on.discard(who)
            keep.append(e)
        if keep:
            s["events"] = keep
        else:
            s.pop("events", None)
    return shots


# Co-stars who come on (2026-12-17): "[+rosie enter]" is no cast event (she has her own body and track) but the shot field
# "arrive": ["puppygirl"]. Before that shot she isn't there (run_episode.resolve_entrances), in it she walks in.
def in_use(shot, who):
    """Is this main character plainly there in the shot: speaking, hugged, kissed, touched?"""
    touch = shot.get("touch") if isinstance(shot.get("touch"), dict) else {}
    return who in (shot.get("speaker"), shot.get("hug"), shot.get("kiss"), touch.get("by"), touch.get("to"))


def hides_them(shot):                 # (a "show" model stands beside them: everyone stays in the picture)
    return bool(shot.get("cutaway") or any(e.get("cutaway") for e in shot.get("events") or []))


def entrances(shots):
    """{co-star: the shot they come on in}: their first "arrive", or the next shot that shows anyone. Nobody who was
    plainly there before it (shots moved in the editor too): they are there from the start, as without "arrive"."""
    out, seen = {}, set()
    for k, s in enumerate(shots):
        for who in s.get("arrive") or []:
            if who in seen:
                continue
            seen.add(who)
            at = next((j for j in range(k, len(shots)) if not hides_them(shots[j])), None)
            if at is not None and not any(in_use(x, who) for x in shots[:at]):
                out[who] = at
    return out


def take_arrivals(shots, cast, speakers, base=None):
    """The co-stars' "+name ..." steps out of the events and the cast; their first one, when it brings them on, becomes
    "arrive" - in the shot before when they'd speak in the same one (they'd say it walking)."""
    ids = {re.sub(r"[^a-z0-9]+", "_", n.lower()).strip("_")[:24]: who for n, who in (speakers or {}).items()}
    seen = set()
    for k, s in enumerate(shots):
        for e in [e for e in s.get("events") or [] if e.get("who") in ids]:
            who = ids[e["who"]]
            s["events"].remove(e)
            if who not in seen and e.get("do") in ARRIVALS:
                prev = shots[k - 1] if k and s.get("speaker") == who else None
                early = prev and prev.get("set", base) == s.get("set", base) and not hides_them(prev)
                (prev if early else s).setdefault("arrive", []).append(who)
            seen.add(who)
        if s.get("events") == []:
            s.pop("events")
    for name in ids:
        cast.pop(name, None)


def settle_arrivals(shots):
    """Last: each arrival on the shot that shows it, with a camera that does; nobody talks to them or frames them before."""
    at = entrances(shots)
    for s in shots:
        s.pop("arrive", None)
    for who, k in at.items():
        s = shots[k]
        s.setdefault("arrive", []).append(who)
        if s.get("camera") not in ("selfie", "pov"):
            if s.get("camera") not in ARRIVAL_CAMS:
                s["camera"] = "medium"
            if s.get("move") == "follow":
                s["move"] = "static"
        for x in shots[:k]:
            if x.get("talk_to") == who:
                x.pop("talk_to")
                x.pop("both", None)
                if x.get("camera") == "face_off":
                    x["camera"] = "medium"


STOP = set("a an the of in on at to into onto through inside outside with and my our your her his its is was "
           "from out up down all way then now".split()) | set(  # generic place words don't decide a match
    "center centre middle place room area spot big small little tiny giant old new top bottom side edge land "
    "world inside outside day night cozy cosy secret".split())


def _words(text):
    return {w.rstrip("s") for w in re.findall(r"[a-z]+", str(text).lower()) if w not in STOP and len(w) > 2}


# last words that don't say which place: a castle hall is a castle, a bus station no police station
NO_KIND = set("hall counter wash station village stair house bar shop waiting space".split())
NOT_WHERE = {"nasa", "rocket", "sunny"}     # beside another word they don't say where: "NASA HQ" isn't the moon, "sunny sidewalk" no park


def _kind_word(place):
    """What a place is: "NASA HQ - a clean" -> {"hq"}, "a street with shops" -> {"street"} (as _words gives it); nothing for NO_KIND."""
    for part in re.split(r"\s+[-\u2013\u2014]\s+|[,:(.]|\b(?:with|of|in|on|at|to|under|over|above|below|through|near|by|from|for|full|where|"
                         r"inside|outside|during|after|before|behind)\b", str(place).lower()):
        ws = [w for w in re.findall(r"[a-z]+", part) if w not in STOP]
        if ws:
            return _words(ws[-1]) - NO_KIND
    return set()


def fit_score(place, sid, s, title=False):
    """title: the words of a video's title, not the name of a place (no AI to name one)."""
    q = _words(place)
    if not q:
        return 0.0
    name_w = _words(s.get("name", "")) | _words(sid.rsplit("_", 1)[0])
    desc_w = _words(s.get("description", ""))
    # a ready-made place lists the words it stands for ("bedroom bed sleep nap pajamas..."): those count like its name
    name_w |= _words(s.get("words", ""))
    if not (q & (name_w | desc_w)) - _words(s.get("weak", "")):    # only its weak words ("desk"): another place's
        return 0.0
    if not title and q & (name_w | desc_w) <= NOT_WHERE and set(re.findall(r"[a-z]+", place.lower())) - STOP - NOT_WHERE:
        return 0.0
    return min(1.0, (2.0 * len(q & name_w) + 1.0 * len(q & desc_w)) / (2.0 * len(q)))


CLOSE_FIT = 0.12                    # places fitting within this of the best take turns (recent_sets)
RECENT_SETS = 30                    # videos looked back on
_RECENT = {"at": 0.0, "sets": []}


def recent_sets(n=RECENT_SETS):
    """The set ids of the newest n videos (newest first), cached a minute; [] under unittest."""
    import os
    import sys
    import time
    from pathlib import Path
    if "unittest" in sys.modules and not os.environ.get("STUDIO_RECENT_TESTS"):
        return []
    if time.time() - _RECENT["at"] < 60:
        return _RECENT["sets"]
    out = []
    import json
    files = sorted((Path(__file__).resolve().parent.parent / "episodes").glob("*.json"),
                   key=lambda f: f.stat().st_mtime, reverse=True)[:n]
    for f in files:
        try:
            ep = json.loads(f.read_text(encoding="utf-8-sig"))
        except Exception:
            continue
        out += list(dict.fromkeys([ep.get("set")] + [sh.get("set") for sh in ep.get("shots") or [] if sh.get("set")]))
    _RECENT.update(at=time.time(), sets=out)
    return out


def _kind_and_start(ep):
    return ep.get("template"), ep.get("set")


def homes_used(kind, homes, folder=None):
    """Where the kind's own newest videos started, newest first, back to the one that saw the last of its homes; [] under unittest.
    (recent_sets counts all kinds together: the end of a kind's list never came, others used the same places.)"""
    import os
    import sys
    from pathlib import Path
    import autopick
    import settings as S
    if folder is None and "unittest" in sys.modules and not os.environ.get("STUDIO_RECENT_TESTS"):
        return []
    out = []
    for f in sorted((folder or Path(__file__).resolve().parent.parent / "episodes").glob("*.json"), key=autopick._made, reverse=True):
        template, place = S.glance(f, _kind_and_start) or (None, None)
        if template == kind and place:
            out.append(place)
            if set(homes) <= set(out):
                break
    return out


FIRST_KINDS = ("ready", "map")      # picked before any made set (the user, 2026-12-05: "premade sets take priority")
READY_FIT = 0.34                    # how well a ready place / map must fit (a 3-word place sharing one word does)


# her room (home.py, always there since it's a ready place): a plain "bedroom" is the Bedroom ready place instead
HOME_WORDS = re.compile(r"\b(her room|my room|my bedroom|her bedroom|at home|home)\b", re.I)


AIR_WORDS = re.compile(r"\b(sky|skies|cloud|clouds|air|mid-?air|falling|fall|fell|float\w*|flying|fly|skydiv\w*|"
                       r"space|orbit|zero gravity|weightless|underwater|under the sea|ocean floor|deep sea|core)\b", re.I)


def match_set(place, sets, policy="reuse", title=False):
    """The best existing set for a place description, or "new:<place>" if none fits (or policy == "new"). title: see fit_score."""
    if place.startswith("new:"):            # already decided (the Create popup's Scenes step)
        return place
    place = place_named(place) or place
    # camera words aren't a place: auto-made videos got sets called "Cutaway at Sunset" (2026-12-03)
    place = re.sub(r"\s+", " ", re.sub(r"\b(cutaways?|cut away|close ?ups?|wide shot|macro)\b", " ", place,
                                       flags=re.I)).strip(" ,.-") or place
    key = re.sub(r"[^a-z0-9]+", "_", place.lower()).strip("_")
    if key in sets:
        return key
    if "home" in sets and HOME_WORDS.search(place):       # her room is the home base of the channel
        return "home"
    q = _words(place)
    if not q:
        return "new:" + place
    # a place named exactly like a ready place / map is that one ("kitchen" went to Restaurant Kitchen by turns)
    named = sorted(k for k, v in sets.items() if v.get("kind") in FIRST_KINDS
                   and str(v.get("name") or "").strip().lower() == place.strip().lower())
    if named:
        return named[0]
    airy = AIR_WORDS.search(place)

    def best_of(pool):
        ranked = []
        for sid, s in pool.items():
            if s.get("air") and not airy:
                continue      # a sky / falling set only for sky words ("Deep Air Bedroom" for an alarm clock story)
            sc = fit_score(place, sid, s, title)
            if sc > 0:
                ranked.append((sc, sid))
        if not ranked:
            return None, 0.0
        ranked.sort(key=lambda r: -r[0])
        top = ranked[0][0]
        # nearly as good a fit = the one used least lately (Cafe / Park / Kitchen carried most videos, 2026-12-08)
        close = [sid for sc, sid in ranked if sc >= top - CLOSE_FIT]
        kind = set() if title else _kind_word(place)      # "a dusty kitchen" is a kitchen, not the dusty attic
        close = [sid for sid in close if kind & (_words(pool[sid].get("name", "")) | _words(pool[sid].get("words", "")))] or close
        used = recent_sets()
        pick = min(close, key=lambda sid: (used.count(sid), close.index(sid)))
        return pick, dict((sid, sc) for sc, sid in ranked)[pick]
    # ready-made places and game maps first - also when a new set was asked for ("new" policy): a new set is only
    # made when none of them fits (the user, 2026-12-05)
    best, score = best_of({k: v for k, v in sets.items() if v.get("kind") in FIRST_KINDS})
    if best and score >= READY_FIT:
        return best
    import missed_places                   # no ready place fits: remembered for the Sets page's "places to build"
    missed_places.record(place)
    if policy == "new":
        return "new:" + place
    best, score = best_of({k: v for k, v in sets.items() if v.get("kind") not in FIRST_KINDS})
    # "loose" (videos made without you, most of the time): a set that fits only partly is still used - auto-make made
    # a new set for almost every video (~150 in four days, 2026-12-03)
    return best if best and score >= (0.25 if policy == "loose" else 0.5) else "new:" + place


def auto_set(title, policy="reuse", ollama=None, log=print, template=None):
    """Set = "auto": pick where the video starts from its title. Returns (set id or "new:<place>", place).
    A kind of video with its own place (Talk show: a talk show stage) uses that."""
    import llm
    import settings as S
    import templates
    sets = catalog.all_sets()
    homes = [h for h in templates.HOMES.get(str(template or ""), []) if h in sets]
    if homes:                          # the kind's own few places, the one it hasn't had for longest
        used = homes_used(template, homes)
        home = max(homes, key=lambda sid: (used.index(sid) if sid in used else len(used), -homes.index(sid)))
        return home, sets[home].get("name", home)
    own = templates.TEMPLATES.get(str(template or ""), {}).get("place")
    if own:
        return match_set(own, catalog.all_sets(), policy), own
    o = ollama or S.load_settings()["ollama"]
    place = ""
    try:
        place = llm.place_for_title(o["url"], o["model"], title or "an ordinary day")["place"]
    except Exception as exc:
        log(f"[set] couldn't ask the AI for a place ({exc.__class__.__name__}) - using the title words")
    named = bool(place)
    place = place or re.sub(r"^(what if|how does|how do|why is|why do|what does|how can|what happens if)\s+", "",
                            str(title or "").strip(" ?!."), flags=re.I) or "a sunny park"
    return match_set(place, catalog.all_sets(), policy, title=not named), place


# a title is about a place when it says "the <place>" and there the name ends: the title too, or a word that can't belong to the
# name follows ("the Moon so dusty", "does a bank turn"; no "bank holiday", "power bank", "train a cat", "a castle in chess")
TITLE_NAMES = {"airplane", "airport", "castle", "cave", "forest", "hospital", "hotel", "lighthouse", "moon", "mountain", "school",
               "spaceship", "tomb", "train"}         # what a place with a longer name is called too
_THE = (r"\b(?:an?|the|this|that|my|your|our|every) (?:(?:first|last|next|old|oldest|big|biggest|real|empty|abandoned|haunted|"
        r"underground) ){0,2}")
_ON = r"(?: (?:(?:arm)?chair|bench|table|desk|(?:book)?shelf|bed|door|floor|counter))?"      # what stands in it: "the library chair"
_ENDS = (r"(?: ?[?!.,:]| ?$| (?:so|at|or|and|is|was)\b)", r" (?:turn|run|work|make|move|disappear|vanish|change|look|feel|smell|stay|"
         r"keep|survive|explode|erupt)(?:e?d|s)?\b")       # (the verbs only after "does a ...")
SAYING = re.compile(r"\b(?:say|saying|call|called|mean|means|meaning|phrase|idiom|word|at the moon)\b")     # (howl at the moon)


def ready_for_title(title):
    """The ready place a title is about ("the first underground train": the Train Platform), or None (better none than a silly
    one): the one with that very name, then the one used least lately."""
    t = re.sub(r"\s+", " ", str(title or "").lower().replace("\u2019", "'")).strip()
    if SAYING.search(t):                                  # ("why do we say over the moon?")
        return None

    def named(name):
        return re.search(rf"{_THE}{name}{_ON}{_ENDS[0]}|\b(?:do|does|did|can|could|would|will|if) {_THE}{name}{_ENDS[1]}", t)
    called = {n for n in TITLE_NAMES if named(n)}
    fits = {}
    for k, v in catalog.all_sets().items():
        if v.get("kind") == "ready" and not v.get("weak"):
            if named(re.escape(v["name"].lower())):
                fits[k] = 0
            elif called & set(v["name"].lower().split()):
                fits[k] = 1
    used = recent_sets()
    return min(fits, key=lambda k: (fits[k], used.count(k), k)) if fits else None


def particles_for(text):
    t = f" {text.lower()} "
    return [fx for fx, words in catalog.PARTICLE_WORDS.items() if any(re.search(rf"\b{re.escape(w)}\b", t) for w in words)]


_NOW = r"(?:(?:is|are|was|were|just|suddenly|still|already|really|literally|even|actually|all|now)\s+)*"
_IT = (r"\bit(?:'s|\s+is|\s+was)\s+" + _NOW + r"{0}ing\b|\bit\s+" + _NOW + r"(?:{0}s|(?:keeps?|starts?|started|begins?|began)\s+(?:{0}ing|to {0}))\b|"
       r"\bwhy(?:'s| is) it " + _NOW + r"{0}ing\b")
_FALLS = (r"(?:fall(?:s|ing)?|fell|fl(?:y|ies|ew|ying)|float(?:s|ed|ing)?|drift(?:s|ed|ing)?|swirl(?:s|ed|ing)?|rain(?:s|ed|ing)? down|"
          r"pour(?:s|ed|ing)?|explod(?:es?|ed|ing)|burst(?:s|ing)?|everywhere|all (?:over|around))\b")
# effect -> a line that says it's happening right now. Story mode's only weather without a bracket (the user, 2026-12-17:
# "keep only the clear ones, like snow when she says it's snowing"; "right off the bat" let bats fly)
WEATHER_SAID = {fx: re.compile(rx, re.I) for fx, rx in {
    "rain": _IT.format("(?:rain|pour)") + rf"|\brain\s+{_NOW}(?:{_FALLS}|(?:starts|started|begins|began|gets worse|got worse|comes down)\b)|"
            r"\b(?:standing|stand|walk|walking|sitting|sit|dancing|dance|running|run|out|here|soaked|wet) (?:out )?in the (?:pouring )?rain\b",
    "snow": _IT.format("snow") + rf"|\bsnow(?:flakes)?\s+{_NOW}(?:{_FALLS}|piles up\b)|\bfalling snow\b|"
            r"\b(?:standing|stand|walk|walking|sitting|sit|dancing|dance|running|run|out|here) (?:out )?in the (?:falling )?snow\b",
    "bolts": rf"\blightning\s+{_NOW}(?:strikes?|struck|striking|flash(?:es|ed|ing)?|hits?)\b|"
             rf"\bthunder\s+{_NOW}(?:rumbl|roar|crack|clap|boom)\w*",
    "leaves": rf"(?<!\bthat )(?<!\bit )(?<!\bthis )(?<!\bwhich )\bleaves\s+{_NOW}{_FALLS}|\bfalling leaves\b",
    "stars": rf"\bstars\s+{_NOW}(?:come out|coming out|came out|out tonight|twinkl\w+)\b",
    **{fx: rf"\b(?:{word})\s+{_NOW}{_FALLS}" for fx, word in {
        "confetti": "confetti", "petals": "petals|blossoms", "sparkles": "sparkles|glitter", "embers": "embers", "bubbles": "bubbles",
        "fireflies": "fireflies", "hearts": "hearts", "bats": "bats"}.items()}}.items()}
NOT_NOW = re.compile(r"(?:(?:^|[.!?;:]\s*)(?:\w+,\s*)?(?:when|whenever)|\b(?:if|fact|why|how|every time|each time|once|until|till|never|not|no|\w+n't|could|would|might|may|can|"
                     r"will|about|going|like|as|imagine|pretend|unless|before|after))\b[^.!?;]*$", re.I)


ELSEWHERE = re.compile(r"^(?:\s+\w+){0,2}\s+(?:on|in|over) [A-Z]")     # "it rains diamonds on Neptune" (names: case matters)


def weather_said(line):
    """The effects a whole script line says are happening ("it's snowing", "confetti flies everywhere"); not in a
    question ("do you think it's snowing in Paris?", but "why is it raining in here?" is) nor somewhere else."""
    line = str(line or "").replace("\u2019", "'")

    def now(m):
        sentence = re.match(r"[^.!?]*[.!?]?", line[m.end():]).group(0)
        return not (NOT_NOW.search(line[:m.start()]) or ELSEWHERE.match(line[m.end():])
                    or sentence.endswith("?") and not m.group(0).lower().startswith("why"))
    return [fx for fx, rx in WEATHER_SAID.items() if any(now(m) for m in rx.finditer(line))]


MOVE_VERBS = re.compile(r"\b(fell|fall(?:ing)?|landed|land(?:ing)?|dove|dived|diving|jumped|jump(?:ing)? into|flew|"
                        r"sank|sink(?:ing)?|teleported|crashed|ended up|arrived|"
                        r"woke up|went|go(?:ing)? to|now i'?m (?:in|on|at))\b", re.I)
PLACE_PHRASES = ["centre of the earth", "center of the earth", "earth's core", "outer space", "space", "the moon",
                 "mars", "underwater", "under the sea", "bottom of the ocean", "the ocean", "the clouds", "the sky",
                 "a volcano", "the volcano", "the jungle", "the desert", "the north pole", "the beach", "the forest",
                 "the city", "a cave", "the cave", "a castle", "the castle", "a spaceship", "the spaceship"]


def moved_to(line):
    """'Then I fell all the way to the center of the earth!' -> 'center of the earth' (or None)."""
    t = str(line or "").lower()
    if not MOVE_VERBS.search(t):
        return None
    for ph in PLACE_PHRASES:
        if re.search(rf"\b{re.escape(ph)}\b", t):
            return ph.replace("the ", "", 1) if ph.startswith("the ") else ph
    return None


AI_FX = {"rain", "snow", "confetti", "sparkles", "petals", "leaves", "embers", "bubbles", "stars", "fireflies"}
NOT_PLACE = {"enter", "entering", "exit", "arrive", "appear", "scene", "place", "area", "somewhere"}


def place_words(place, cast=None):
    """The words that name a place the AI scene step picked: only its name (not the description after " - ", which
    repeats the line's own words - "The Void - ... where she is drifting" matched "drifting"), without cast names,
    people, stage verbs and filler. Empty = not a place ("Enter Wizard - a room with a smug wizard")."""
    name = re.split(r"\s+[-–—:(]\s*|,|\.", str(place or ""), maxsplit=1)[0]
    people = set()
    for who in cast or {}:
        people |= _words(who.replace("_", " "))
    drop = NOT_PLACE | people | {w.rstrip("s") for w in catalog.PERSON_WORDS | ROLE_PEOPLE} \
        | set(catalog.CAST_VERBS) | set(catalog.ANIMS)
    return {w for w in _words(name) if w not in drop}


def add_scene_plan(result, plan, set_name, policy="reuse"):
    """Merge llm.find_scenes into a directed result. Hand-written "@ place" directions win."""
    if not isinstance(plan, dict):
        return result
    sets = catalog.all_sets()
    shots = result["shots"]
    changes = {}
    if not any(s.get("set") for s in shots):      # a script that places its scenes by hand keeps them
        for sc in plan.get("scenes") or []:
            try:
                i = int(sc.get("line"))
            except Exception:
                continue
            if not (0 < i < len(shots)) or not sc.get("place"):
                continue
            line = str(shots[i].get("line", "")).lower()
            pw = place_words(sc["place"], result.get("cast"))
            if not pw:
                continue              # "Enter Wizard - a room with a smug wizard": a stage direction, not a place
            if not MOVE_VERBS.search(line) and not (pw & _words(line)):
                continue              # weather or talk, not a move ("then it started snowing")
            sid = str(sc.get("set") or "")
            place = str(sc["place"])
            # the AI's pick has to actually share words with the place - it likes to grab any set
            ok = policy == "reuse" and sid in sets and sid != set_name and fit_score(place, sid, sets[sid]) >= 0.34 \
                and (not sets[sid].get("air") or AIR_WORDS.search(place))
            changes[i] = sid if ok else match_set(place, {k: v for k, v in sets.items() if k != set_name}, policy)
    if not any(sh.get("set") for sh in shots):          # backstop for moves the AI missed
        for i, sh in enumerate(shots):
            if i == 0 or i in changes:
                continue
            place = moved_to(sh.get("line", ""))
            if place:
                prev = next((changes[j] for j in sorted(changes, reverse=True) if j < i), set_name)
                if fit_score(place, prev.replace("new:", ""), sets.get(prev, {"name": prev.replace("new:", "")})) < 0.5:
                    changes[i] = match_set(place, {k: v for k, v in sets.items() if k != set_name}, policy)
    cur = None
    for i, shot in enumerate(shots):
        if i in changes:
            cur = changes[i] if changes[i] != set_name else None
        if cur and "set" not in shot:
            shot["set"] = cur
            if shot.get("action") in catalog.MOVE_ANIMS and shot.get("to") not in (sets.get(cur) or {}).get("marks", []):
                shot["action"] = "idle"
                shot.pop("to", None)
    for c in (plan.get("cutaways") or [])[:2]:
        try:
            i = int(c.get("line"))
        except Exception:
            continue
        if re.search(r"\b(her|she|herself|catgirl|me|my|i|myself)\b", str(c.get("show", "")), re.I):
            continue                         # a cutaway shows something else - never her
        g = shots[i].get("beat_group") if 0 < i < len(shots) else None
        line_has = g is not None and any(s.get("cutaway") for s in shots if s.get("beat_group") == g)
        if 0 < i < len(shots) and c.get("show") and "cutaway" not in shots[i] and not shots[i].get("events") \
                and not line_has:
            shots[i]["cutaway"] = str(c["show"])[:80]
    _merge_cutaway_beats(shots)
    for p in plan.get("particles") or []:
        try:
            i = int(p.get("line"))
        except Exception:
            continue
        fx = catalog.PARTICLE_ALIASES.get(str(p.get("effect", "")).lower(), str(p.get("effect", "")).lower())
        if fx not in AI_FX:
            continue
        if 0 <= i < len(shots) and fx in catalog.PARTICLES and "particles" not in shots[i]:
            shots[i].setdefault("particles", [])
            if fx not in shots[i]["particles"]:
                shots[i]["particles"].append(fx)
    return result
INDOOR_IDS, OUTDOOR_IDS = {"cafe"}, {"park"}


def _indoor(sid, sets):
    if sid in INDOOR_IDS:
        return True
    if sid in OUTDOOR_IDS:
        return False
    rec = sets.get(sid) or {}
    return rec.get("indoor") if rec else None              # None = not known (a place made at render)
