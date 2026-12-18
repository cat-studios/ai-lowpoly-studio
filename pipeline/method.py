"""The method (part 4 of "one method", docs/superpowers/plans/2026-12-18-the-method.md): the script decides the style.

Sub-part A, the writer: a video of the internal kind "method" picks its SHAPE from the title (a list, a chat, else the AI:
a story, an explainer or a fake-out), and the writer writes in that shape. Each shape reuses an old kind underneath
(SHAPE_KIND: its plan, its one object, its fact rules); its examples are chosen by the shape itself.
AI down or answering nonsense = "story". Old kinds never come here.
"""
import re

import llm
import sentence_text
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


def pick_shape(title, others, source, url, model, log=print):
    """The shape of a method video: a counted title = list, a co-star = conversation, else one AI call (story when it
    can't say). source: the page it is written from ({title, ...} or None), named to the AI."""
    t = str(title or "").strip()
    if LIST_RX.search(t):
        return "list"
    if others:
        return "conversation"
    page = str((source or {}).get("title") or "").strip()
    try:
        got = llm.chat_json(url, model, PICK, f"Title: {t}" + (f"\nWritten from the page: {page[:120]}" if page else ""),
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
TIME_RX = re.compile(r"(?i)\b(?:yesterday|tonight|today|tomorrow|this (?:morning|evening|afternoon)|last (?:night|week|month|year|"
                     r"summer|winter|spring|autumn)|at (?:midnight|noon|dawn|dusk|night)|in (?:the )?(?:1[0-9]|20)\d\ds?|back in|"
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
            ans = llm.chat_json(url, model, JOBS_ASK, "\n".join(f"{n}. {said[i]}" for n, i in enumerate(rest, 1)), 0.2,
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
READY = STAGINGS[:4]                                 # the desk comes with part 5
WEIGHTS = {"stage": {"number": 2, "comparison": 2, "thing": 2}, "on_location": {"place": 3, "shape:story": 2},
           "face_to_face": {"feeling": 2, "question": 1, "her": 1, "shape:fakeout": 4}, "together": {},
           "desk": {"number": 2, "shape:explainer": 1}}


def score(jobs, shape):
    """How well each staging fits: its weights summed over the jobs, plus its bonus for the shape."""
    return {st: sum(w.get(j, 0) for j in jobs) + w.get(f"shape:{shape}", 0) for st, w in WEIGHTS.items()}


def pick_staging(scores, last, n_speakers):
    """Two or more speakers = together; else the best ready one, the second best when the best was the last video's and
    the second fits at all; nothing fits = face to face."""
    if n_speakers >= 2:
        return "together"
    ranked = sorted(READY, key=lambda st: -scores.get(st, 0))
    if not scores.get(ranked[0], 0):
        return "face_to_face"
    if ranked[0] == last and scores.get(ranked[1], 0) > 0:
        return ranked[1]
    return ranked[0]


def last_staging(folder=None):
    """The staging of the newest video that has one ("" = none yet)."""
    import json
    from pathlib import Path
    folder = Path(folder) if folder else Path(__file__).resolve().parent.parent / "episodes"
    for f in sorted(folder.glob("*.json"), key=lambda f: f.stat().st_mtime, reverse=True):
        try:
            st = json.loads(f.read_text(encoding="utf-8-sig")).get("staging")
        except (OSError, ValueError, AttributeError):
            continue
        if st in STAGINGS:
            return st
    return ""
