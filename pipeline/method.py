"""The method (part 4 of "one method", docs/superpowers/specs/2026-12-15-one-method-design.md): the script decides the style.

Sub-part A, the writer: a video of the internal kind "method" picks its SHAPE from the title (a list, a chat, else the AI:
a story, an explainer or a fake-out), and the writer writes in that shape. Each shape reuses an old kind underneath
(SHAPE_KIND: its plan, its one object, its fact rules); its examples are chosen by the shape itself.
AI down or answering nonsense = "story". Old kinds never come here.
"""
import re
import threading
import time
from pathlib import Path

import crew
import llm
import sentence_text
import settings as S
import story_editor
import visuals
from llm_lines import _bsplit

SHAPES = ("story", "explainer", "list", "conversation", "fakeout")
SHAPE_KIND = {"story": "mini_story", "explainer": "how_it_works", "list": "top_five", "conversation": "conversation",
              "fakeout": "talk_to_you"}
SHAPE_RULES = {
    "story": "",                                     # Story mode's rules as they are
    "explainer": "This is an explainer: claim, what we know, the catch, the verdict - one step a line or two.",
    "list": "This is a list: number the entries out loud (Number 3: ...); each entry one or two lines; the best one last.",
    "conversation": "She and the other character talk to each other, not to the camera; they disagree once.",
    "fakeout": ("This is a fake-out: a sweet or serious set-up that ends on a pause ('...' at the end of its line), then "
                "she breaks it and teases the viewer. Optional: [walk_off] at the start of the line before the last - she walks off, comes back and "
                "something goes wrong; the last line covers it up."),
}
# part 6: a mystery / horror story (case_file.kind_of) is fiction, always: told as a story people tell, our own names
SOLO = "She tells it alone: nobody else speaks, no 'Name:' lines. "      # (not with a regular you picked)
CASE_RULES = (SOLO + "This is a mystery told as a story people tell ('they say...', 'the story goes...'): never as something that "
              "happened to a real person, never as a fact, no 'based on a true story', no source. Invent your own names and "
              "places: use none of the names in the title or the angle. Quiet and eerie: she doesn't joke, no gore, nothing "
              "explicit, everyone is an adult. The ending stays open or ends on one last scare. " + story_editor.OPEN_END)
# a claim (case_file.kind_of) ends on a question case_file.signs_of can read, for its two answer signs
CLAIM_RULE = ("The last two lines are two separate lines. The line before the last is her verdict: one plain sentence that answers the "
              "title's question so nobody can mistake it, and it is true to what is known (when nothing is known: her own "
              "guess, and it sounds like one). The very last line is one single sentence, a question that asks the viewer "
              "whether they believed it before this video, and it ends with the exact words \"yes or no?\". No other words in that line.")
YES_NO = re.compile(r"(?i)\byes or no\W*$")            # ... that question at a line's end


def claim_rule(title):
    """CLAIM_RULE, or "" for a title that offers its own answers ("Is a tomato a fruit or a vegetable?": no yes or no)."""
    import case_file
    return "" if re.search(r"(?i)\bor\b(?! not\b)", case_file.PAIRS.sub("", str(title or ""))) else CLAIM_RULE


def asks(lines):
    """Do these lines end on CLAIM_RULE's question, one that yes or no answers ("Why are they yellow, yes or no?" isn't)?"""
    return bool(lines and YES_NO.search(lines[-1]) and not re.search(r"(?i)\b(?:why|how|which|who|where|when)\b[^.!?]*\W*$", lines[-1]))


def own_question(lines):
    """A claim's last question on a line of its own: a verdict written in front of it gets the line before ("It isn't so.
    Did you believe it, yes or no?" is two lines), and only the last line asks it. No question there: as they are."""
    if not lines or not YES_NO.search(lines[-1]):
        return lines
    head, said = re.match(r"^((?:\[[^\]]*\]\s*)*)(.*)$", lines[-1], re.S).groups()
    parts = re.split(r"(?<=[.!?\u2026])\s+", said)
    if len(parts) > 1 and len(parts[-1].split()) < 5:       # ("Did you know? Yes or no?" stays together)
        parts[-2:] = [" ".join(parts[-2:])]
    before = lines[:-2] + [ln for ln in lines[-2:-1] if not YES_NO.search(ln)]          # (Make it better: a second one)
    return before + ([head + " ".join(parts[:-1]), parts[-1]] if len(parts) > 1 else lines[-1:])


# a list title: "Top 25 snacks", "7 signs your cat ...", "The 3 worst naps" - a count (2 or more) and a list word or a
# superlative; a number
# in a name ("12 Angry Men", "3 Body Problem", "Three Little Pigs retold") is the AI's to judge
COUNT = r"(?:[2-9]|[1-9]\d{1,2}|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|twenty)"
LIST_NOUN = (r"(?:signs?|reasons?|things?|ways?|facts?|tips?|tricks?|hacks?|mistakes?|myths?|habits?|places?|rules?|secrets?|"
             r"lies|types?|kinds?|times|questions?|ideas?|steps?|lessons?|excuses?|red flags?|snacks?|foods?|games?|words?)")
LIST_RX = re.compile(rf"(?i)^\s*(?:the\s+)?(?:top\s+{COUNT}\b|{COUNT}\s+(?:[a-z'-]+\s+){{0,2}}?{LIST_NOUN}\b)"
                     rf"|^\s*the\s+{COUNT}\s+(?:best|worst|most|least|[a-z]{{2,}}est)\s+[a-z]")    # "The 3 worst naps"
PICK = ("You choose how a short vertical video tells its title. Reply with JSON only: {\"shape\": one of \"story\" (a small "
        "story that happens to her), \"explainer\" (a real question answered: claim, what we know, the catch, the verdict), "
        "\"list\" (numbered entries), \"fakeout\" (a sweet or serious start she breaks to tease the viewer)}.")

PHONE_RX = re.compile(r"(?i)\b(?:(?:smart)?phones?|text(?:s|ed|ing)?|chats?|dms?|messag(?:es?|ing)|group ?chats?)\b")
DESK_RX = re.compile(r"(?i)\b(?:computers?|desktops?|laptops?|pcs?)\b")


def pick_shape(title, others, source, url, model, log=print, mystery=False):
    """The shape of a method video: a counted title = list, a co-star = conversation, else one AI call (story when it
    can't say). A mystery idea from a horror subreddit is always a story, never a joke (the user, 2027-01-02). source: the page it is written
    from ({title, ...} or None), named to the AI."""
    t = str(title or "").strip()
    if LIST_RX.search(t):
        return "list"
    if others:
        return "conversation"
    if mystery:                                      # ("What does the radio want?" lost its Case File)
        log("  [method] shape: story (a scary idea)")
        return "story"
    page = str((source or {}).get("title") or "").strip()
    try:
        got = llm.chat_json(url, model, crew.brief("director", model) + PICK, f"Title: {t}" + (f"\nWritten from the page: {page[:120]}" if page else ""),
                            0.2, max_tokens=40)
        s = got.get("shape") if isinstance(got, dict) else None
        s = s.strip(" .").lower() if isinstance(s, str) else ""
        if s in SHAPES and s != "conversation":       # (a chat needs someone to talk with)
            log(f"  [method] shape: {s}")
            return s
    except Exception as exc:
        log(f"  [method] no shape from the AI ({exc.__class__.__name__}) - a story")
    return "story"


def tools_for(title, shape):
    """The bracket words this method video may use besides the story's: the phone or desktop when the title is about
    them, emotes for the shapes told to you or between two, a model for an explainer, the walk-off for a fake-out."""
    out = []
    if PHONE_RX.search(str(title or "")):
        out += ["[phone: lock] / [phone: home] / [phone: call] / [phone: off] (her phone screen fills the picture)",
                "[texts: <her message> / <the answer>]"]
    if DESK_RX.search(str(title or "")):
        out.append("[desktop: on] / [desktop: off] (she is inside a computer screen)")
    if shape in ("fakeout", "conversation"):
        out.append("[emote: heart] / [emote: sweat] / [emote: anger] (a little sign over her head)")
    if shape == "explainer":
        out.append("[show: <that object's name>] (a model of the one real thing it explains, beside her, once)")
    if shape == "fakeout":
        out.append("[walk_off]")
    return ", ".join(out)


def _parts(lines, keep):
    """The lines with the bracket parts keep(line no, part) says no to taken out (empty brackets and lines go). A line
    that loses nothing stays exactly as it was."""
    out = []
    for i, ln in enumerate(lines):
        def fix(m):
            parts = [p.strip() for p in _bsplit(m.group(1)) if p.strip()]
            kept = [p for p in parts if keep(i, p)]
            return m.group(0) if len(kept) == len(parts) else (f"[{', '.join(kept)}]" if kept else "")
        new = re.sub(r"\[([^\]]*)\]", fix, ln)
        if new != ln:
            new = re.sub(r"\s{2,}", " ", new).strip()
            if not new:
                continue
        out.append(new)
    return out


def cap_places(lines, most):
    """At most `most` place changes ([@ ...]) a video: the first ones stay, the rest go (spec: "at most twice a video")."""
    seen = []

    def keep(i, p):
        if not p.startswith("@"):
            return True
        seen.append(i)
        return len(seen) <= most
    return _parts(lines, keep)


def one_status(lines):
    """At most one status tag a line (the first)."""
    had = set()

    def keep(i, p):
        if not re.match(r"(?i)status\s*:", p):
            return True
        if i in had:
            return False
        had.add(i)
        return True
    return _parts(lines, keep)


def keep_shows(lines, known):
    """An explainer's [show: x] only when the studio has a model of x (known(x) -> slug or ""): better nothing than wrong."""
    def keep(i, p):
        m = re.match(r"(?i)show\s*:\s*(.*)$", p)
        thing = re.sub(r"(?i)[\s_]+(?:open|opened|inside|closed|part)\b.*$", "", m.group(1)).strip() if m else ""
        return not m or thing.lower() in ("off", "none", "away", "hide") or bool(known(thing))
    return _parts(lines, keep)


# ---- Sub-part B: a job per line, one staging per video ----

JOBS = ("number", "talk", "place", "twist", "question", "comparison", "thing", "feeling", "her")
JOB_TEXT = {                                         # the editor's labels: what the sentence is, what you see
    "number": "a number: number on screen",
    "talk": "two people talking: both of them",
    "place": "a place or a time: we go there",
    "twist": "the twist: a light change",
    "question": "a question to you: her, straight to the camera",
    "comparison": "a comparison: two bars",
    "thing": "a thing: its picture or the prop",
    "feeling": "a feeling or a joke: her face, close",
    "her": "her, talking",
}
AI_JOBS = ("comparison", "thing", "feeling", "her")
# a time jump ("today", "back in a minute" are no new scene)
TIME_RX = re.compile(r"(?i)\b(?:yesterday|tonight|tomorrow|this (?:morning|evening|afternoon)|last (?:night|week|month|year|"
                     r"summer|winter|spring|autumn)|at (?:midnight|noon|dawn|dusk|night)|in (?:the )?(?:1[0-9]|20)\d\ds?|"
                     r"long ago|years ago|once upon a time)\b")
LABEL_RX = re.compile(r"^\s*(?:\[[^\]]*\]\s*)*([^\[\]:]{1,40}?)\s*:\s*\S")
ORDINAL_RX = re.compile(r"(?i)^\s*(?:number|no\.?|#)\s*\d+\s*[:.,-]?\s*")      # "Number 3: ..." is a list entry, no figure
JOBS_ASK = ("You label the sentences of a short vertical video by what the viewer should SEE. Reply with JSON only: "
            "{\"jobs\": [one label per sentence, in order]}. Labels: \"comparison\" (two things compared), \"thing\" (one real "
            "object or animal it is about), \"feeling\" (a feeling or a joke: her face), \"her\" (anything else: she talks).")


def _said(line):
    """A script line's spoken words: no brackets, no "Name:" label."""
    text = re.sub(r"\[[^\]]*\]", " ", str(line or ""))
    m = LABEL_RX.match(text)
    return " ".join((text[m.end(1):].lstrip(" :") if m else text).split())


def _speaker(line, speakers):
    """The other speaker a line is labelled with ("Rosie: ..."), or "" = her."""
    m = LABEL_RX.match(re.sub(r"\[[^\]]*\]", " ", str(line or "")))
    name = m.group(1).strip().lower() if m else ""
    return name if name in speakers else ""


def _figure(text):
    """A number worth showing: in digits, or 10 and up in words ("one day", "two of them" are no figures)."""
    text = ORDINAL_RX.sub("", text)
    nums = visuals.spoken_numbers(text)
    return bool(nums) and (bool(re.search(r"\d", text)) or any(abs(n) >= 10 for n in nums))


def label(lines, speakers, url, model, log=print):
    """A job (JOBS) for every script line: code decides the clear ones, ONE AI call the rest, unsure = her.
    speakers: the lower-case names of the others who may speak ("rosie")."""
    speakers = {str(s).lower() for s in speakers or ()}
    said = [_said(l) for l in lines]
    who = [_speaker(l, speakers) for l in lines]
    turn = sentence_text.turn_line([{"text": t} for t in said])
    jobs = [None] * len(lines)
    for i, line in enumerate(lines):
        if who[i] and "" in who:
            jobs[i] = "talk"
        elif _figure(said[i]):
            jobs[i] = "number"
        elif re.search(r"\[[^\]]*@", line) or TIME_RX.search(said[i]):
            jobs[i] = "place"
        elif i == turn:
            jobs[i] = "twist"
        elif i == len(lines) - 1 and said[i].rstrip().endswith("?"):
            jobs[i] = "question"
    rest = [i for i, j in enumerate(jobs) if j is None]
    got = None
    if rest:
        try:
            ans = llm.chat_json(url, model, crew.brief("director", model) + JOBS_ASK, "\n".join(f"{n}. {said[i]}" for n, i in enumerate(rest, 1)), 0.2,
                                max_tokens=200)
            got = ans.get("jobs") if isinstance(ans, dict) else None
        except Exception as exc:
            log(f"  [method] no jobs from the AI ({exc.__class__.__name__}) - her, talking")
        if not isinstance(got, list) or len(got) != len(rest):
            got = ["her"] * len(rest)
    for i, j in zip(rest, got or ()):
        j = j.strip(" .").lower() if isinstance(j, str) else ""
        jobs[i] = j if j in AI_JOBS else "her"
    return jobs


STAGINGS = ("stage", "on_location", "face_to_face", "together", "desk")
READY = STAGINGS
# the desk (part 5) counts cards, not jobs: lines whose number is in the source (desk.backed); none = never the desk
WEIGHTS = {"stage": {"number": 2, "comparison": 2, "thing": 2}, "on_location": {"place": 3, "shape:story": 2},
           "face_to_face": {"feeling": 2, "question": 1, "her": 1, "shape:fakeout": 4}, "together": {},
           "desk": {"card": 3, "shape:explainer": 1, "source": 2}}


def score(jobs, shape, cards=0):
    """How well each staging fits: its weights summed over the jobs, plus its bonus for the shape. The desk: 3 a card,
    its shape bonus and 2 for having a source at all, 0 without a card."""
    out = {st: sum(w.get(j, 0) for j in jobs) + w.get(f"shape:{shape}", 0) for st, w in WEIGHTS.items() if st != "desk"}
    w = WEIGHTS["desk"]
    out["desk"] = cards * w["card"] + w.get(f"shape:{shape}", 0) + w["source"] if cards else 0
    return out


def pick_staging(scores, last, n_speakers, ready=READY):
    """Two or more speakers = together; else the best ready one (nothing fits = face to face), never the last video's:
    then the next best - one speaker's script can always be told on the stage or on location. ready: the ones to choose from."""
    if n_speakers >= 2:
        return "together"
    ranked = sorted((st for st in ready if st != "together"), key=lambda st: -scores.get(st, 0))
    best = ranked[0] if scores.get(ranked[0], 0) else "face_to_face"
    return best if best != last else next(st for st in ranked if st != last)


LAST_SCAN = 60                                       # newest videos looked at (production has 1,600+)


def last_staging(folder=None):
    """The staging of the newest method video among the LAST_SCAN newest ("" = none)."""
    import json
    from pathlib import Path
    folder = Path(folder) if folder else Path(__file__).resolve().parent.parent / "episodes"
    for f in sorted(folder.glob("*.json"), key=lambda f: f.stat().st_mtime, reverse=True)[:LAST_SCAN]:
        try:
            ep = json.loads(f.read_text(encoding="utf-8-sig"))
        except (OSError, ValueError):
            continue
        if isinstance(ep, dict) and (ep.get("template") == "method" or ep.get("staging")):
            return ep.get("staging") if ep.get("staging") in STAGINGS else ""
    return ""


# ---- the director stages it ----

STAGING_SETS = {"stage": ("r_theatre_stage", "r_classroom", "r_lab"), "face_to_face": ("home",),
                "together": ("cafe", "r_living_room"), "desk": ("r_desk_corner",)}   # on location: the script's place, else the title's
STAGING_CAMS = {"stage": ("side", "waist", "low", "wide"), "on_location": ("wide", "lead", "high", "side", "back"),
                "face_to_face": ("selfie", "closeup", "waist", "dramatic"), "together": ("face_off", "side", "medium"),
                "desk": ("desk_close", "desk_front")}   # seated, her face in the top 40 % (blender_build CAMS)
# (the selfie view is put on by apply, where nothing is held: in direct's cycle it made no_close_holds drop a [hold:])
STRAIGHT = ("waist", "medium", "closeup", "desk_close", "desk_front")      # the straight-on views: the exception, except face to face
DESK_CAPTIONS = {"style": "desk"}                    # run_episode.CAPTION_STYLES["desk"]: her label, cards, ticker beside it
FRONT_ON = ("desk",)                                 # filmed from the front by design: left out of measure's share
TWIST_LIGHT = {"stage": "stage", "desk": "lamp"}   # the others: "sunset" (the stage's dark made her own room a black wall, one hard spot on her)
CALM_VOICE = {"rate": "-12%", "exaggeration": 0.3, "cfg_weight": 0.3}       # = Deep theory's slower, calmer voice


def direct_kwargs(staging, title, mystery=False):
    """autodirect.direct's keyword arguments for a method video: one shot a line (no re-framing), Story mode, the
    staging's own cameras; a serious title or a mystery (part 6) is calm, with rain when it's out on location."""
    import autopick
    import templates
    kw = {**templates.pacing("method", beats_on=False), "simple": True, "teaser": False, "deadpan": False, "move_every": 0, "cams_first": True,
          "cams": [c for c in STAGING_CAMS.get(staging, STAGING_CAMS["face_to_face"]) if c != "selfie"]}
    if mystery or autopick.SERIOUS.search(str(title or "")):
        kw.update(calm=True, line_voice=dict(CALM_VOICE))
        if staging == "on_location":
            kw["weather"] = ["rain"]
    return kw


def _walks(s):
    import catalog
    return s.get("action") in catalog.MOVE_ANIMS


def _fixed(s):
    """A camera that means something, left as the director gave it: direct_story._special_cam (without its camera
    clause), a fall, a big event, a phone or desktop screen, a jump, a gesture that needs room or its one framing."""
    import autodirect
    import direct_story as DS
    return bool(DS._special_cam({k: v for k, v in s.items() if k != "camera"}) or s.get("big") or s.get("phone")
                or s.get("desk") or any(e.get("do") == "trip" for e in s.get("events") or [])
                or s.get("action") in ("trip", *autodirect.JUMPS, *DS.ROOMY, *DS.FRAMED))


def apply(shots, jobs, staging, title, cast=None, log=print):
    """What each line's job means on screen, after autodirect.direct (jobs: one a shot). Only free shots are re-framed
    (_fixed: a camera the script asked for, a fall, an arrival... keeps its own); a profile two-shot or a selfie never
    where someone arrives, a two-shot not before the other one is there."""
    import direct_story as DS
    cast = cast or {}
    cams = STAGING_CAMS.get(staging, STAGING_CAMS["face_to_face"])
    free = lambda s: not _fixed(s)                   # noqa: E731
    if shots and staging == "stage" and free(shots[0]) and not shots[0].get("_set_cam") and not _walks(shots[0]) \
            and not shots[0].get("speaker"):
        shots[0].update(camera="closeup", move="push_in", _hook=True)       # the hook, also after a "[surprised]" (direct: an action)
    elif shots and free(shots[0]) and shots[0].get("camera") in STRAIGHT:
        shots[0]["camera"] = cams[0]                 # the hook in the staging's own first view (it keeps its push-in)
    lit = None                                       # the light in force so far (a light carries on)
    holding = set()                                  # what she holds (as direct_story.frame_holds counts it)
    selfies = int(bool(shots) and shots[0].get("camera") == "selfie")      # (never two selfies in a row)
    for k, (s, job) in enumerate(zip(shots, jobs)):
        s["job"] = job
        held = set(holding)                          # (a put-away happens during the shot: still held at its start)
        for e in s.get("events") or []:
            if e.get("do") == "hold":
                holding.add(e.get("who"))
            else:
                holding.discard(e.get("who"))
        if job not in ("feeling", "question", "talk") and k and "selfie" in cams and free(s) and not held | holding \
                and not s.get("speaker"):
            if selfies % 2 == 0 and shots[k - 1].get("camera") != "selfie":    # every other one: her phone at arm's length
                s["camera"] = "selfie"
            selfies += 1
        if job not in ("number", "comparison", "thing") and not (s.get("visual") or {}).get("aloud"):      # (she counts on any job)
            s.pop("visual", None)
        if job == "feeling" and free(s):             # her face, close (off-centre after a close-up: no jump cut)
            s["camera"] = "dramatic" if k and shots[k - 1].get("camera") == "closeup" else "closeup"
        elif job == "question" and k == len(shots) - 1 and free(s):
            s["camera"], s["move"] = "closeup", "push_in"
        elif job == "talk" and s.get("speaker") and not s.get("cutaway"):
            s["both"] = True                         # both of them, where everyone fits: the profile two-shot
            if s.get("camera") != "wide" and not s.get("_set_cam"):
                s["camera"] = "face_off"
        if job == "twist" and not s.get("light") and k + 1 < len(shots):
            s["light"] = TWIST_LIGHT.get(staging, "sunset")
            if not shots[k + 1].get("light"):
                shots[k + 1]["light"] = lit or "lights_on"     # = the place's own light again
        lit = s.get("light") if s.get("light") and job != "twist" else lit
    on = set()                                       # the others on stage before this shot
    for s in shots:
        comes = DS._arrives(s)
        if s.get("camera") == "selfie" and comes or s.get("camera") == "face_off" and (comes or not on):
            if not s.get("_set_cam"):                # (direct's cycle gave these too)
                s["camera"] = "wide" if comes else "medium"
        for e in s.get("events") or []:
            if e.get("do") in ("exit", "vanish"):
                on.discard(e.get("who"))
            elif e.get("do") != "hold" and (cast.get(e.get("who")) or {}).get("type") != "thing":
                on.add(e.get("who"))
        on |= {x for x in (s.get("speaker"), s.get("arrive")) if isinstance(x, str) and x}
    DS.frame_holds(shots, cast)                      # a held thing: waist or wider (direct skips it with cams)
    if staging == "desk":
        at_desk(shots, cast, log)
    for s in shots:
        s.pop("_set_cam", None)


CLOSE_CAMS = ("closeup", "dramatic", "macro", "selfie", "pov", "fisheye")


def at_desk(shots, cast, log=print):
    """The Desk: she stays in her chair at Desk Corner (seat "desk") the whole video: no walks, no other places (a [@ ...]
    is dropped). Filmed by the desk's two cameras: close-ups (a feeling, the question) desk_close, the rest as directed,
    a held thing desk_front; a cutaway, a phone or desktop screen keep theirs."""
    holding, gone = set(), 0
    for s in shots:
        held = set(holding)
        for e in s.get("events") or []:
            (holding.add if e.get("do") == "hold" and not (cast.get(e.get("who")) or {}).get("magnifier")
             else holding.discard)(e.get("who"))
        if s.get("cutaway") or s.get("empty"):
            continue
        gone += bool(s.pop("set", None))
        s.pop("to", None)
        if _walks(s) or s.get("action") in SEATED:
            s["action"] = "idle"
        s["seat"] = "desk"
        if s.get("phone") or s.get("desk"):
            continue
        if held | holding:
            s["camera"] = "desk_front"
        elif s.get("camera") not in STAGING_CAMS["desk"]:
            s["camera"] = "desk_close" if s.get("camera") in CLOSE_CAMS else "desk_front"
        s.pop("zoom", None)
    if gone:
        log(f"  [method] the desk: {gone} place change(s) left out, she stays at her desk")


def _norm(text):
    return " ".join(re.findall(r"[a-z0-9]+", str(text or "").lower()))


DESK_SETS = ("auto", "r_desk_corner")                # the desk only where her desk is (yours elsewhere: no desk)


def stage(b, speakers, ollama, policy="reuse", log=print, source=None):
    """Before directing a method video (b = /api/autodirect's request): every line's job, the staging (kept when the
    episode has one), its set (yours wins over "auto") and direct's keyword arguments. source = what the script was
    written from ({text, title}, None = nothing): only its numbers bring the desk."""
    import case_file
    import catalog
    import desk
    import direct_lines
    import direct_places
    lines = [ln.strip() for ln in str(b.get("script") or "").splitlines() if ln.strip()]
    names = {str(n).lower() for n in speakers or ()}
    names |= {m.replace("_", " ").lower() for ln in lines for m in re.findall(r"\[\s*\+\s*([A-Za-z][\w]*)", ln)}
    names |= {n.replace(" ", "_") for n in names}
    shape = b.get("shape") if b.get("shape") in SHAPES else "story"
    jobs = label(lines, names, ollama["url"], ollama["model"], log)
    text = (source or {}).get("text") or "" if (b.get("set") or "auto") in DESK_SETS else ""
    scores = score(jobs, shape, desk.cards(lines, text, b.get("title") or ""))
    staging = b.get("staging")
    fresh = staging not in READY                     # directed the first time (again: the page keeps its pictures)
    if fresh:
        voices, last, want = {_speaker(ln, names) for ln in lines if _said(ln)}, last_staging(), b.get("want_staging")
        # auto-make's even spread (autopick.next_staging): taken when it fits at all, never twice in a row or alone together
        # a scary idea stays where it can be a mystery (on the stage it had no dark, no knocks, no scare)
        ready = case_file.STORY_STAGINGS if b.get("case_file") is not False and case_file.kind_of(
            b.get("title"), b.get("idea"), shape, "on_location", b.get("idea_where")) == "mystery" else READY
        fits = want in ready and want not in ("together", last) and len(voices) < 2 and scores.get(want, 0) > 0
        staging = want if fits else pick_staging(scores, last, len(voices), ready)
    set_id = b.get("set")
    if not set_id or set_id == "auto":
        sets = catalog.all_sets()
        homes = [s for s in STAGING_SETS.get(staging, ()) if s in sets]
        there = next((d["scene"] for ln in lines for d in [direct_lines.parse_directions(ln, [])[0]] if d.get("scene")), "")
        own = direct_places.ready_for_title(b.get("title")) if staging == "stage" else None
        if own:                                      # the title names a ready place ("the first underground train")
            set_id = own
        elif homes:                                  # the least used lately
            used = direct_places.recent_sets()
            set_id = min(homes, key=lambda sid: (used.count(sid), homes.index(sid)))
        elif there:                                  # on location: where the script goes first
            set_id = direct_places.match_set(there, sets, policy)
        else:
            set_id = direct_places.auto_set(b.get("title"), policy, ollama, log)[0]
    was = (b.get("case_file") or {}).get("kind") if isinstance(b.get("case_file"), dict) else None   # (directed again)
    off = b.get("case_file") is False                # taken off in the editor: stays off (finish gives null back)
    case = None if off else case_file.kind_of(b.get("title"), b.get("idea"), shape, staging, b.get("idea_where"), was)
    asked = ["camera" in direct_lines.parse_directions(direct_lines.tidy_line(ln), [])[0] for ln in lines]
    ends = next((ln for ln in reversed(lines) if _norm(_said(ln))), "")
    end_face = "expression" in direct_lines.parse_directions(direct_lines.tidy_line(ends), [])[0]      # (for scare_end)
    pics = b.get("act_pics")                         # directed again: {line: the picture its prop took the place of}
    if not isinstance(pics, dict):                   # (a remix sends the episode)
        pics = {s.get("line"): s["act"].get("visual") for s in b.get("shots") or () if isinstance(s, dict) and isinstance(s.get("act"), dict)}
    log(f"  [method] {shape}, staged {staging}: " + ", ".join(jobs))
    mine = b.get("mine") if isinstance(b.get("mine"), dict) else {}        # jobs you set by hand: {line: job}
    return {"mine": {_norm(_said(k)): v for k, v in mine.items() if isinstance(k, str)},
            "lines": lines, "jobs": jobs, "asked": asked, "scores": scores, "staging": staging, "shape": shape,
            "set": set_id, "kwargs": direct_kwargs(staging, b.get("title") or "", case == "mystery"), "fresh": fresh,
            "taken_off": b["taken_off"] if isinstance(b.get("taken_off"), list) else [],      # removed in the editor: a remix leaves them out
            "act_pics": {_norm(k): v for k, v in pics.items() if isinstance(v, dict)},
            "source": source if text else None, "language": b.get("language") or "en",
            **({"case": case, "cta": b.get("cta"), "end_face": end_face} if case else {"case_off": True} if off else {})}


def per_shot(shots, st):
    """The script lines' jobs (and cameras asked) on the shots: in order when there are as many spoken shots as lines,
    else by the words said; a shot no line matches is her, talking."""
    said = [_norm(_said(ln)) for ln in st["lines"]]
    spoken = [k for k, s in enumerate(shots) if _norm(s.get("line"))]
    talking = [i for i, t in enumerate(said) if t]
    pick = dict(zip(spoken, talking)) if len(spoken) == len(talking) else {}
    cur = 0
    for k in spoken if not pick else ():
        hit = next((i for i in range(cur, len(said)) if said[i] == _norm(shots[k].get("line"))), None)
        if hit is not None:
            pick[k], cur = hit, hit + 1
    jobs = []
    for k, s in enumerate(shots):
        i = pick.get(k)
        jobs.append(st["jobs"][i] if i is not None else "her")
        if i is not None and st["asked"][i]:
            s["_set_cam"] = True
    return jobs


def finish(res, st, title, ollama, log=print, character=None):
    """After directing: the jobs on the shots, pictures for numbers, comparisons and things (the first time), the
    staging's views; at the desk her mood, the fact cards and the ticker (desk.plan; character = her profile: the label)."""
    import act                                       # part 7: one prop beside her that moves on her words
    import grounded
    shots = res["shots"]
    jobs = mine_jobs(shots, per_shot(shots, st), st.get("mine"))
    if st.get("case") == "mystery":                  # part 6: quiet and dark (before apply: the twist keeps the night)
        dark(shots, st["set"])
        import igreply
        ask = set(igreply.keyword_shots({"cta": st.get("cta"), "shots": shots}))      # (left out of the _nokw copy)
        show_object(shots, res.get("cast") or {}, log, st["lines"], ask)      # (before the pictures: none on its close-up)
        clear_face(shots, ask)
    try:                                             # (directed again, a remix: the pictures you have stay as they are)
        if st["fresh"]:                              # first the thing the title is about (not on a line that shows its own)
            row = act._row([str(s.get("line") or "") for s in shots], title) if st["shape"] == "list" else None
            skip = [k for k, s in enumerate(shots) if s.get("job_mine") or jobs[k] not in ("thing", "feeling", "her")]
            skip += [k for k, _, _ in row or ()]
            for k, v in visuals.topic(shots, title, ollama, log, skip).items():
                shots[k]["visual"] = v
                jobs[k] = "thing"
            for k, v in visuals.choose(shots, title, ollama, log, auto=True).items():
                shots[k]["visual"] = v
                if jobs[k] == "her" and not shots[k].get("job_mine") and not grounded.KEYWORD.search(str(shots[k].get("line") or "")):
                    jobs[k] = "thing"                # (the AI only guessed "her"; apply drops a picture on any other job)
    except Exception as exc:                         # better nothing than a crash: no pictures
        log(f"  [method] no pictures ({exc.__class__.__name__})")
    for s in shots:                                  # (a scale is chosen from the bars it took the place of: act.put_on)
        if not st["fresh"] and _norm(s.get("line")) in st["act_pics"]:
            s.setdefault("visual", dict(st["act_pics"][_norm(s.get("line"))]))
    asked = {k for k, s in enumerate(shots) if s.get("_set_cam")}
    pics = {k: s["visual"] for k, s in enumerate(shots) if s.get("visual")}
    had = [(k + 1, jobs[k], shots[k]) for k in pics]
    apply(shots, jobs, st["staging"], title, res.get("cast"), log)
    drift(shots, st["staging"], bool(st["kwargs"].get("calm")))
    if void(shots, jobs, st["shape"], st["staging"]):
        res["captions"] = {"style": "phrase"}        # quiet: plain white captions (the editor can tick Big sentence text again)
        log("  [method] the Void on line " + str(next(k for k, s in enumerate(shots) if s.get("void")) + 1))
    if st["staging"] == "desk":                      # (her hands stay on it: desk.plan's gossip lean is its one move)
        for s in shots:
            s.pop("_auto", None)
    else:
        import direct_story
        direct_story.vary_moves(shots, title, st["kwargs"].get("avoid", ()), bool(st["kwargs"].get("calm")), framed=False)
    if st.get("case") == "mystery":
        res["captions"] = {"style": "phrase"}        # a mystery is quiet too (Q4)
        near_scares(shots, asked)
        clear_face(shots, ask)                       # (again: the close cameras are known now, a feeling's came with apply)
        import sfx
        for s in shots:                              # no comic sound of a move (sfx.ACTION_SFX) under a scare; an asked one and a word's own stay
            if s.get("sfx_auto") and s.get("sfx") in ("boing", "tada") and sfx.trigger(s.get("line")) != s["sfx"]:
                s["sfx"] = ""
    walk_off(shots)
    if st["staging"] == "desk":
        import desk
        res["captions"] = dict(DESK_CAPTIONS)        # (Q5) over Big sentence text; your own tick in the editor wins
        res["desk_news"] = desk.plan(shots, jobs, title, st.get("source"), character, ollama, log, st.get("language") or "en")
    prop = act.plan(shots, st["shape"], st["staging"], title, st["set"], res.get("cast"), asked, pics) if st.get("case") != "mystery" and "act" not in st["taken_off"] else None
    if prop:
        act.put_on(shots, res.setdefault("cast", {}), prop, st["staging"], st["set"], res.get("start"), pics, asked)
        log(f"  [method] {prop['prop'].replace('_', ' ')}: " + ", ".join(f"line {k + 1} {state} on \"{word}\"" for k, state, word in prop["states"]))
    res.update(staging=st["staging"], staging_scores=st["scores"], shape=st["shape"], drift=True)
    neon = neon_for(st["set"], title, "\n".join(st["lines"])) if st["staging"] in ("on_location", "together") else None
    if neon:                                         # a night version with a glowing sign (ready_sets.add_neon)
        res["neon"] = neon
    if st["staging"] == "on_location" and st.get("case") != "mystery":      # part 7: the room gets what she talks about there
        import dress                                 # (a mystery's things come when their line names them, never before)
        here = [s.get("line") for s in shots if (s.get("set") or st["set"]) == st["set"]]
        dressing = dress.plan(here, st["set"], title, res.get("cast"), log)
        if dressing:
            dressing["things"] = [t for t in dressing["things"] if t["kind"] not in st["taken_off"]]
        if dressing and dressing["things"]:
            res["dress"] = dressing
    if st.get("case"):                               # part 6: the Case File frame (case_file.py)
        import case_file
        res["case_file"] = case_file.plan(st["case"], shots, st.get("cta"))
        if res["case_file"]["ending"] == "scare":    # (after apply, drift and walk_off: nothing re-frames it)
            scare_end(shots, res.get("cast") or {}, st["set"], st["end_face"])
        log(f"  [method] a Case File: {st['case']}")
    elif st.get("case_off"):
        res["case_file"] = None                      # (the episode keeps "case_file": null)
    for n, job, s in had:
        if not (s.get("visual") or s.get("fact") or s.get("act")):
            log(f"  [method] line {n}: its picture is left out, " + ("the Void or the ending has the screen" if job in PICTURE_JOBS else f"it is {JOB_TEXT[job]}"))


def dark(shots, set_id):
    """A mystery (part 6): plain white captions come with finish's case; here no emotes, and night on every shot without
    a light of its own (an indoor place: lamp light) - the twist too, so it never turns to sunset. A light the script
    asks for carries on in its place, as at render (blender_lights)."""
    import catalog
    sets = catalog.all_sets()
    cur, where = None, None
    for s in shots:
        s.pop("emote", None)
        if (s.get("set") or set_id) != where:
            cur, where = None, s.get("set") or set_id
        cur = s.get("light") or cur
        cur = None if cur == "lights_on" else cur     # (after a blackout: dark again, not the place's daylight)
        s["light"] = cur or ("lamp" if (sets.get(where) or {}).get("indoor") else "night")
        if s["light"] in ("lamp", "night"):          # its windows show night too, its mirrors go dark (blender_lights)
            s["dark_windows"] = True


NOT_ALONE = ("speaker", "cutaway", "show", "phone", "desk", "texts", "both", "arrive", "hug", "kiss", "touch", "seat",
             "stroll", "big", "empty", "walk_off", "walk_in")       # she or the shot is busy: no close-up instead


def show_object(shots, cast, log=print, lines=(), ask=()):
    """A mystery's object is seen: the first thing the script holds or brings on fills the screen on the first line after
    the opening one that names it (a "cutaway": she tells that line as a voice-over). Once a video, never when a cutaway
    shows it already. The render drops its other events on that shot, so what she had in her hand (what stood there) is
    back on the next one. lines = the script's, ask = the keyword line's shots (never the close-up)."""
    import direct_story as DS
    import propwords
    who = next((e.get("who") for s in shots for e in s.get("events") or [] if e.get("do") in DS.ON_VERBS
                and (cast.get(e.get("who")) or {}).get("type") == "thing" and not cast[e["who"]].get("style")), None)
    name = str(who or "").replace("_", " ")
    if not who or any(s.get("cutaway") and DS.named_in(name, s["cutaway"]) for s in shots):
        return
    spoken = [k for k, s in enumerate(shots) if _norm(_said(s.get("line")))]
    head = propwords.head(name)                      # (its whole word: a doll isn't "one dollar")
    named = lambda s: head in map(propwords.singular, re.findall(r"[a-z]+", _said(s.get("line")).lower()))      # noqa: E731
    # the script's own "[+box vanish]" (the director's put-away of a held thing isn't in it)
    asked_off = {_norm(_said(ln)) for ln in lines if re.search(rf"(?i)\+\s*{re.escape(name).replace(chr(92) + ' ', '[ _]')}\s+(?:{'|'.join(DS.OFF_VERBS)})\b", ln)}
    k = next((k for k in spoken[1:] if k not in ask and named(shots[k])
              and shots[k].get("beat_group", k) != shots[spoken[0]].get("beat_group", spoken[0])
              and not any(shots[k].get(x) for x in NOT_ALONE) and not _walks(shots[k]) and not _falls(shots[k])
              and _norm(shots[k].get("line")) not in asked_off      # (coming, falling, leaving is seen as the script says)
              and all(e.get("who") == who and e.get("do") in ("hold", "appear", *DS.OFF_VERBS) for e in shots[k].get("events") or [])), None)
    if k is None:
        return
    on = None                                        # how it's there by the end of that shot
    for s in shots[:k + 1]:
        for e in s.get("events") or []:
            if e.get("who") == who:
                on = None if e.get("do") in (*DS.OFF_VERBS, "fly_by", "fling") else e if e.get("do") in DS.ON_VERBS else on
    shots[k].pop("events", None)
    # (cut_close: the camera goes as near as a small thing needs; a "follow" would stay with her instead)
    shots[k].update(cutaway=name, cut_close=True, move="push_in")
    mine = lambda s: [e for e in s.get("events") or [] if e.get("who") == who]      # noqa: E731
    nxt = shots[k + 1] if k + 1 < len(shots) else {}
    if on and nxt and all(e.get("do") in DS.OFF_VERBS for e in mine(nxt)) and _norm(nxt.get("line")) not in asked_off \
            and not (on["do"] == "hold" and any(e.get("do") == "hold" for e in nxt.get("events") or [])):     # (one thing in her hand)
        held, leaves = on["do"] == "hold", mine(nxt)
        if (held or not leaves and not nxt.get("set")) and not any(nxt.get(x) for x in NOT_ALONE) and not _walks(nxt) and not _falls(nxt):
            nxt["events"] = [e for e in nxt.get("events") or [] if e not in leaves] + [
                {"who": who, "do": "hold"} if held else {**{x: v for x, v in on.items() if x != "at"}, "do": "appear"}]
            if leaves and k + 2 < len(shots) and not mine(shots[k + 2]):       # put away one line later
                shots[k + 2].setdefault("events", []).extend(leaves)
    there = False
    for s in shots[k + 1:]:                          # gone with its close-up: nothing left to put away
        for e in mine(s):
            if e.get("do") in DS.OFF_VERBS and not there:
                s["events"].remove(e)
            there = e.get("do") not in DS.OFF_VERBS
        if "events" in s and not s["events"]:
            s.pop("events")
    log(f"  [method] {name}: full screen on line {spoken.index(k) + 1}")


NEAR_CAMS = (*CLOSE_CAMS, "waist")                   # her face is big enough for a hand to spoil it


def clear_face(shots, ask=()):
    """A mystery: on the first spoken shot (the title card, the cover) and the last, in every near view and while she holds
    something, no animation of hers brings a hand in front of her face (catalog.FACE_HANDS, a near view's kneel: her talking
    hand comes up; or one made on demand: nobody measured it). A fright still trembles (shiver), the rest
    just stands; her expression stays. ask = the keyword line's shots: the _nokw copy ends on the line before."""
    import catalog
    spoken = [k for k, s in enumerate(shots) if _norm(_said(s.get("line")))]
    ends = {*spoken[:1], *spoken[-1:], *[k for k in spoken if k not in ask][-1:]}
    holding = set()                                  # (as direct_story.frame_holds counts it)
    for k, s in enumerate(shots):
        held = set(holding)                          # (a put-away happens during the shot)
        for e in s.get("events") or []:
            (holding.add if e.get("do") == "hold" else holding.discard)(e.get("who"))
        if s.get("cutaway"):                         # (its own close-up takes a thing out of her hand)
            holding = {w for w in holding if str(w).replace("_", " ") != s["cutaway"]}
        near = s.get("camera") in NEAR_CAMS and not s.get("cutaway")
        if s.get("speaker") or not (held or holding or near or k in ends):
            continue
        s.pop("want", None)
        for a, key in [(s, "action"), *((a, "anim") for a in s.get("actions") or [] if isinstance(a, dict))]:
            if a.get(key) and (a[key] in catalog.FACE_HANDS or a[key] not in catalog.BUILTIN_ANIMS or near and a[key] == "kneel"):
                a[key] = "shiver" if a[key] == "scared" or s.get("expression") == "scared" else "idle"


def near_scares(shots, asked=()):
    """A mystery: a line she is scared on is filmed near enough to see her face (the gasp), when it's simply her talking. Not
    the first shot, nor one whose camera the script asked for (asked: their indexes). Never the view of the line before or
    after (a jump cut); from the waist up while she holds something or a picture is beside her. A wide gesture becomes a shiver."""
    import autodirect
    import catalog
    import direct_story as DS
    holding = set()                                  # (as direct_story.frame_holds counts it)
    for k, s in enumerate(shots):
        for e in s.get("events") or []:
            (holding.add if e.get("do") == "hold" else holding.discard)(e.get("who"))
        if not k or s.get("expression") != "scared" or k in asked or s.get("camera") in NEAR_CAMS or s.get("events") or s.get("fire") or s.get("set") \
                or any(s.get(x) for x in NOT_ALONE) or any(a in (*WHOLE_BODY, *autodirect.JUMPS, *catalog.MOVE_ANIMS) for a in
                                                          [s.get("action"), *(a.get("anim") for a in s.get("actions") or [] if isinstance(a, dict))]):
            continue
        before, after = shots[k - 1].get("camera"), shots[k + 1].get("camera") if k + 1 < len(shots) else None
        near = next((c for c in ("dramatic", "waist") if c not in (before, after)
                     and not (c == "dramatic" and (holding or s.get("visual") or before in CLOSE_CAMS))), None)
        if near:
            s["camera"] = near
            for a, key in [(s, "action"), *((a, "anim") for a in s.get("actions") or [] if isinstance(a, dict))]:
                if a.get(key) in (*DS.ROOMY, *DS.FRAMED):
                    a[key] = "shiver"


# the whole of her, in a place of its own: no close-up (the shots _fixed leaves alone; a script's camera doesn't count)
WHOLE_BODY = ("trip", "sit", "lie_down", "kneel", "kneel_place", "fall", "float", "float_up", "land", "hug", "kiss", "hug_you")

CHEERFUL = ("laugh", "doze", "fist_pump", "groove", "rub_hands", "shy", "hands_on_hips", "beckon", "headbang", "sprinkler",
            "ride_horse", "hula_hoop", "air_piano", "pat_belly")       # moods no fright has (ROOMY / FACE_HANDS cover the rest)


SCARE_ZOOM = 0.45                                    # a plain closeup or dramatic view shows her from the waist up


def scare_end(shots, cast, set_id=None, face_asked=False):
    """A mystery that ends on a scare (case_file.plan's ending) ends close on her scared face: its last spoken shot, over
    a camera the script asked for and with something in her hand (that had its own close-up), when it's simply her
    talking. She stands still when her gesture is one a close-up can't show, a shiver (this near its hand comes into the
    picture) or a cheerful one while her face was only guessed ("!" = happy); clear_face did the hands before her face.
    set_id = the video's place, face_asked = the script's own face."""
    import autodirect
    import catalog
    import direct_story as DS
    k = next((k for k in range(len(shots) - 1, -1, -1) if _norm(_said(shots[k].get("line")))), None)
    if k is None:
        return
    s = shots[k]
    if s.get("cut_close") and DS.is_building(s.get("cutaway") or ""):      # (direct_story.only_full_screen): her face wins here
        name = s.pop("cutaway")
        s.pop("cut_close")
        if not any(x.get("cutaway") == name for x in shots):
            cast.pop(name.replace(" ", "_"), None)
    held = set()                                     # (held: as direct_story.frame_holds counts it)
    for e in (e for x in shots[:k] for e in x.get("events") or []):
        (held.add if e.get("do") == "hold" else held.discard)(e.get("who"))
    events = s.get("events") or []
    # taking a thing in her hand or putting it away is below the frame; anything else that comes, goes or acts is seen
    acts = any(e.get("do") != "hold" and not (e.get("do") in DS.OFF_VERBS and e.get("who") in held) for e in events)
    lens = any((cast.get(w) or {}).get("magnifier") for w in held | {e.get("who") for e in events})      # (before her face)
    moves = [(s, "action"), *((a, "anim") for a in s.get("actions") or [] if isinstance(a, dict))]
    before = shots[k - 1] if k else {}
    moved = k and (s.get("set") or set_id) != (before.get("set") or set_id)      # a new place, a fire: to be seen
    if acts or lens or moved or s.get("fire") or any(s.get(x) for x in NOT_ALONE) \
            or any(a.get(key) in (*WHOLE_BODY, *autodirect.JUMPS, *catalog.MOVE_ANIMS) for a, key in moves):
        return
    guessed = not face_asked and s.get("expression") not in ("sad", "angry", "surprised", "scared")
    for a, key in moves:
        if a.get(key) in ("shiver", *DS.ROOMY, *DS.FRAMED, *(CHEERFUL if guessed else ())):
            a[key] = "idle"
    for x in shots:                                  # (a picture beside her lasts the whole line: no room for it)
        if x is s or s.get("beat_group") is not None and x.get("beat_group") == s["beat_group"]:
            x.pop("visual", None)
    s.update(camera="closeup", zoom=SCARE_ZOOM, move="push_in")      # (so much nearer is no jump cut after a close-up)
    if guessed:
        s["expression"] = "scared"


# ---- the slow, always-moving camera ----

DRIFTS = {"stage": ("glide",), "on_location": ("orbit", "glide", "follow"), "face_to_face": ("push_in", "glide"),
          "together": ("orbit", "glide"), "desk": ("push_in", "glide")}


def drift(shots, staging, calm=False):
    """One slow move a line, the staging's in turn: never a still or shaking camera. A walk is followed, a fall filmed
    still (direct_story.trips), the last question and the stage's hook push in, a big event's shake stays; calm = no orbiting."""
    cyc = [m for m in DRIFTS.get(staging, ("glide",)) if not (calm and m == "orbit")] or ["glide"]
    n = 0
    for s in shots:
        hook = s.pop("_hook", None) and s.get("camera") == "closeup"      # (apply's stage hook)
        if s.get("cutaway"):
            continue
        fall = s.get("action") == "trip" or any(e.get("do") == "trip" for e in s.get("events") or [])
        if fall:
            s["move"] = "static"
        elif _walks(s):
            s["move"] = "follow"
        elif not ((s.get("job") == "question" or hook) and s.get("move") == "push_in"
                  or s.get("big") and s.get("move") == "shake"):
            s["move"] = cyc[n % len(cyc)]
        n += 1


# ---- the Void (sub-part D): on one word the place is gone, black, one spotlight, and she carries on ----

EMPTY_S = 1.0                                        # seconds of the empty stage while she's off


def void(shots, jobs, shape, staging):
    """A fake-out told face to face loses its place on its turn word, once: on the twist line (else the line after the
    one that ends on a pause "..."), shot "void" {share: the turn word's place in the line}; run_episode turns it into
    seconds of the words said (a translation too), blender_void hides the place there. From then on it's the Void:
    the stage light, no other place; the whole video is quiet (no pictures, no extras). True when it's planned."""
    if shape != "fakeout" or staging != "face_to_face" or len(jobs) != len(shots):
        return False
    k = next((i for i, j in enumerate(jobs) if j == "twist"), None)
    if k is None:
        k = next((i + 1 for i in range(len(shots) - 1) if re.search(r"(?:\.\.\.|…)\W*$", _said(shots[i].get("line")))),
                 None)
    # her own line (not a phone or desktop screen) with no seat on it or after it (it would vanish under her): that one
    # or the next that is, else none
    k = None if k is None else next((i for i in range(k, len(shots)) if _said(shots[i].get("line")) and not (
        shots[i].get("speaker") or shots[i].get("cutaway") or shots[i].get("phone") or shots[i].get("desk")
        or any(_seated(s) for s in shots[i:]))), None)
    if k is None:
        return False
    text = _said(shots[k].get("line"))
    m = sentence_text.TURN_RX.search(text)
    shots[k]["void"] = {"share": round(len(text[:m.start(1)].split()) / len(text.split()), 3) if m else 0.0}
    shots[k].pop("light", None)                      # (the twist's light: the Void brings its own on the word)
    for s in shots:
        s.pop("visual", None)
        s.pop("hud", None)
    for s in shots[k + 1:]:                          # the Void to the end, in the void line's own Blender pass
        s["light"] = "stage"
        if shots[k].get("set"):
            s["set"] = shots[k]["set"]
        else:
            s.pop("set", None)
    return True


SEATED = ("sit", "lie_down")                    # (a seat or a bed under her)


def _seated(s):
    return bool(s.get("seat")) or s.get("action") in SEATED


def _falls(s):
    return s.get("action") == "trip" or any(e.get("do") == "trip" for e in s.get("events") or [])


def walk_off(shots):
    """A fake-out's [walk_off] (once, never on the last line): she says the line and walks off (blender_void), an empty
    shot of EMPTY_S, and she walks back in on the next line; all three wide and still, so she really leaves the frame.
    Not on a fall (hers or on the way back), a seat, a hug, while she holds something, a cutaway, or when the next line
    is someone else's."""
    k = next((i for i, s in enumerate(shots) if s.get("walk_off")), None)
    for s in shots[k + 1:] if k is not None else ():
        s.pop("walk_off", None)
    if k is None:
        return
    a, b = shots[k], shots[k + 1] if k + 1 < len(shots) else None
    held = set()                                     # what she holds by the end of that line (as apply counts it)
    for s in shots[:k + 1]:
        for e in s.get("events") or []:
            (held.add if e.get("do") == "hold" else held.discard)(e.get("who"))
    hugs = a.get("hug") or a.get("kiss") or a.get("action") in ("hug", "kiss", "hug_you")
    if b is None or _falls(a) or _falls(b) or _seated(a) or hugs or held or a.get("speaker") or b.get("speaker") \
            or a.get("cutaway") or b.get("cutaway"):
        a.pop("walk_off")
        return
    for s in (a, b):
        s.update(camera="wide", move="static")
        s.pop("zoom", None)
    b["walk_in"] = True
    shots.insert(k + 1, {"line": "", "empty": True, "duration": EMPTY_S, "camera": "wide", "move": "static",
                         **({"set": a["set"]} if a.get("set") else {})})


# ---- the editor (sub-part E): a clip's job changed by hand, and "Good method video" ----

CHANGEABLE = ("number", "comparison", "thing", "feeling", "her")      # the others code decides: shown, not offered
PICTURE_JOBS = ("number", "comparison", "thing")


def apply_job(shots, line, job, title, captions=None, ollama=None, log=print):
    """Shot `line` does `job` now (the editor's choice): a number, comparison or thing gets a picture of that line alone
    when it has none (not in a quiet Void video), a feeling her face close, her = no picture. -> ([that shot], note: what
    you should know, "" = nothing)."""
    if job not in CHANGEABLE or not 0 <= line < len(shots) or shots[line].get("job") not in (None, *CHANGEABLE):
        raise ValueError("that can't be changed here")
    s, note = shots[line], ""
    s.update(job=job, job_mine=True)                 # (yours: directing again keeps it, mine_jobs)
    if job != "feeling" and "job_cam" in s:          # the camera it had before it was a feeling
        s["camera"] = s.pop("job_cam")
    if job not in PICTURE_JOBS:
        s.pop("visual", None)
        if job == "feeling" and not _fixed(s) and s.get("camera") != "closeup":
            s["job_cam"], s["camera"] = s.get("camera") or "medium", "closeup"
    elif any(x.get("void") for x in shots):
        note = "This is a Void video: it stays quiet, so no picture."
    elif not s.get("visual"):
        try:                                         # (only the first line leaves room for the title card)
            got = visuals.choose([s], title, ollama, log, captions if line == 0 else {"style": sentence_text.STYLE})
        except Exception as exc:                     # better nothing than a crash
            log(f"  [method] no picture ({exc.__class__.__name__})")
            got = {}
        if got.get(0):
            s["visual"] = got[0]
        else:
            note = "No picture was found for this line. You can add one by hand under Picture."
    return [s], note


def mine_jobs(shots, jobs, mine):
    """The jobs you set by hand (mine: {_norm(words said): job}) back on the lines that say the same, when directing
    again: only over a job you could have changed, and only with one of those."""
    out = list(jobs)
    for k, s in enumerate(shots):
        j = (mine or {}).get(_norm(_said(s.get("line"))))
        if j in CHANGEABLE and out[k] in CHANGEABLE:
            out[k] = j
            s["job_mine"] = True
    return out


READY_AFTER = 3                                      # approved method videos before the weekly plan uses the method
OK_FILE = Path(__file__).resolve().parent.parent / "output" / "method_ok.json"     # (output/ is gitignored: a pull never touches it)
_OK_LOCK = threading.Lock()


def _book(path):
    """{since, ok: [episode ids]}: since = when this code first looked (only videos made after it count)."""
    data = S.read_json(path, {}, must=True)
    if not isinstance(data.get("since"), (int, float)):
        data = {"since": time.time(), "ok": [x for x in data.get("ok") or [] if isinstance(x, str)]}
        S.write_json(path, data)
    return data


def _slug(eid):                                      # = server.slug: the video's file name
    return re.sub(r"[^a-z0-9]+", "_", str(eid).lower()).strip("_")[:60] or "episode"


def approved(path=None):
    """The episode ids you marked "Good method video" whose video is still there (a deleted one waits in the file)."""
    path = Path(path or OK_FILE)
    with _OK_LOCK:
        return [e for e in _book(path)["ok"] if (path.parent / f"{_slug(e)}.mp4").is_file()]


def since(path=None):
    with _OK_LOCK:
        return _book(path or OK_FILE)["since"]


def ready(path=None):
    """Enough method videos approved for the weekly plan to use the method (no file yet = none, and it doesn't start one)."""
    return Path(path or OK_FILE).is_file() and len(approved(path)) >= READY_AFTER


def approve(eid, ok, ep, made_at, path=None):
    """Your click on "Good method video" (ok) or taking it back. ep = the episode, made_at = its video's time (None = no
    video): only a method video rendered after this code first looked counts. -> the approved ids."""
    path = path or OK_FILE
    with _OK_LOCK:
        book = _book(path)
        if ok and eid not in book["ok"]:
            if not isinstance(ep, dict) or ep.get("template") != "method" or not ep.get("staging"):
                raise ValueError("only a video made with the method can be approved")
            if made_at is None or made_at < book["since"]:
                raise ValueError("render it first: only method videos made from now on count")
            book["ok"].append(eid)
        elif not ok and eid in book["ok"]:
            book["ok"].remove(eid)
        else:
            return [e for e in book["ok"] if (Path(path).parent / f"{_slug(e)}.mp4").is_file()]
        S.write_json(path, book)
        return [e for e in book["ok"] if (Path(path).parent / f"{_slug(e)}.mp4").is_file()]


# ---- the measure (spec "Why", 2): ten videos in a row don't look like one style ----

def measure(eps):
    """{straight: the share of straight-on shots (cutaways left out), stagings: how many different ones, repeats: the same
    staging twice in a row while another one fitted (the second video's runner-up scored > 0)}."""
    shots = [s for ep in eps if ep.get("staging") not in FRONT_ON for s in ep.get("shots") or [] if not s.get("cutaway")]
    straight = sum(s.get("camera") in STRAIGHT for s in shots) / len(shots) if shots else 0.0
    repeats = 0
    for a, b in zip(eps, eps[1:]):
        sc = b.get("staging_scores") or {}
        if a.get("staging") == b.get("staging") and max((sc.get(st, 0) for st in READY if st != b.get("staging")), default=0) > 0:
            repeats += 1
    return {"straight": round(straight, 3), "stagings": len({ep.get("staging") for ep in eps} - {None}), "repeats": repeats}


# ---- neon night places (sub-part C): a ready place where a sign belongs, at night with a glowing sign of our own ----

# our own cat puns and made-up shop names, by the place's name (the first key found in it wins: "sushi" before "bar",
# "toy" / "book" / "pet" before "shop"); never a brand, never the topic's own words (sign_words)
NEON_SIGNS = {
    "bakery": ("PURRFECT BUNS", "WHISKER ROLLS", "KNEAD MORE", "CRUMB CORNER", "LOAF CAT"),
    "ice cream": ("SCOOP MEOW", "SUNDAE BEST", "COLD WHISKERS", "TWO SCOOPS"),
    "pizzeria": ("SLICE OF NINE", "HOT SLICES", "MOZZ MEOW", "PAWS AND CRUST"),
    "diner": ("FRY ME A RIVER", "THE GREASY PAW", "EATS", "ALL NIGHT EATS"),
    "toy": ("TOY BOX", "PLAY MEOW", "YARN AND MORE"),
    "flower": ("PETAL PAWS", "BLOOM ROOM", "FRESH STEMS"),
    "boutique": ("PURR COUTURE", "FUR AND FROCKS", "CAT WALK"),
    "book": ("PAGE TURNER", "TALL TAILS", "READ MEOW"),
    "pet": ("PAWS INN", "WHISKER WORLD", "SQUEAKY TREATS"),
    "salon": ("SHEAR MAGIC", "MANE EVENT", "FUR AND FRINGE"),
    "sushi": ("MAKI MEOW", "RICE AND SHINE", "FISH FIRST"),
    "laundromat": ("SPIN CYCLE", "SUDS CITY", "CLEAN PAWS"),
    "cafe": ("CUPPA PURR", "WARM CUPS", "SIP SIP PURR"),
    "bar": ("LAST CALL", "THE TIPSY TAIL", "HAPPY HOUR"),
    "arcade": ("HIGH SCORE", "INSERT COIN", "EXTRA LIVES"),
    "shop": ("CORNER CAT", "SHOP CAT", "BITS AND BOBS"),
    "street": ("TAIL END", "LATE PAWS", "MOTEL", "PURR HOUSE"),
    "_spooky": ("OPEN LATE",),
    "_any": ("OPEN", "MEOW", "OPEN LATE", "PURR"),
}
NEON_COLOURS = ("#ff3fa4", "#3ff0ff", "#b04dff", "#ffb13f", "#47ff8a")
SPOOKY_RX = re.compile(r"(?i)\b(?:spooky|haunted|creepy|silence|ghosts?|horror|halloween|scary|cursed|eerie)\b")
NIGHT_RX = re.compile(r"(?i)\b(?:nights?|tonight|midnight|nighttime|after dark)\b")
DAY_RX = re.compile(r"(?i)\[(?:[^\]]*,\s*)?(?:day|sunset|dawn)\s*(?:,[^\]]*)?\]")   # a [day] / [sunset] / [dawn] light
SMALL_WORDS = set("a an and the of with me in on to my your at it is for or by i you we our its as be".split())


def _overlap(sign, title):
    """Does the sign say one of the title's words? Small words don't count; a word counts with its endings
    (bun / BUNS, bake / BAKERY, crumbs / CRUMB)."""
    def words(t):
        return [w.rstrip("s") for w in re.findall(r"[a-z]+", str(t).lower()) if w not in SMALL_WORDS and len(w) > 2]
    return any(a.startswith(b) or b.startswith(a) for a in words(sign) for b in words(title) if min(len(a), len(b)) >= 3)


def _hash(text):
    import hashlib
    return int(hashlib.md5(str(text or "").encode("utf-8")).hexdigest(), 16)


def sign_words(place, title):
    """The sign's words for a place (its name): spooky title = "OPEN LATE", else the place's own list (none: _any),
    one picked by the title's hash; a sign that shares a word with the title is skipped (never the topic's words)."""
    low = str(place or "").lower()
    key = "_spooky" if SPOOKY_RX.search(str(title or "")) else next(
        (k for k in NEON_SIGNS if not k.startswith("_") and re.search(rf"\b{k}", low)), "_any")
    for signs in (NEON_SIGNS[key], NEON_SIGNS["_any"]):
        ok = [w for w in signs if not _overlap(w, title)]
        if ok:
            return ok[_hash(title) % len(ok)]
    return "OPEN"


def neon_for(place_id, title, script):
    """{text, colour, spot} when this video is at night with a sign, else None: only a ready place (not your edited copy)
    with a hand-placed spot where a sign belongs; at night when the script says so or the title is spooky, else 1 in 3
    by the title's hash."""
    import ready_sets
    import setgen
    import wall_pictures
    p = ready_sets.PLACES.get(place_id)
    if not p or not p.get("neon_spot") or not wall_pictures.neon_fits(p["name"], night=True):
        return None
    path = setgen.recipe_path(place_id)
    if not path or path.parent != setgen.READY_DIR:
        return None
    h = _hash(title)
    night = NIGHT_RX.search(str(script or ""))
    if not night and (DAY_RX.search(str(script or "")) or not (SPOOKY_RX.search(str(title or "")) or h % 3 == 0)):
        return None                                  # (a [day] / [sunset] / [dawn] the script asks for keeps its light)
    return {"text": sign_words(p["name"], title), "colour": NEON_COLOURS[h // 3 % len(NEON_COLOURS)],
            "spot": list(p["neon_spot"]), "place": place_id}
