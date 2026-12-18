"""The method (part 4 of "one method", docs/superpowers/plans/2026-12-18-the-method.md): the script decides the style.

Sub-part A, the writer: a video of the internal kind "method" picks its SHAPE from the title (a list, a chat, else the AI:
a story, an explainer or a fake-out), and the writer writes in that shape. Each shape reuses an old kind underneath
(SHAPE_KIND: its plan, its one object, its fact rules); its examples are chosen by the shape itself.
AI down or answering nonsense = "story". Old kinds never come here.
"""
import re

import llm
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
