"""🪄 Make it better (the editor's Script panel, 2026-12-15): the finished script rewritten once with your note ("the
ending doesn't land, less dragon"); no note = what the script editor (story_editor) finds wrong with it."""
import difflib
import re

import catalog
import direct_lines
import grounded
import llm
import llm_lines as LL
import llm_writer as LW
import method
import story_editor

# igreply.cta_line: "Comment VOLCANO and I'll send you the wallpaper!" (brackets / "Name:" in front are fine)
KEYWORD_LINE = re.compile(r"^(?:\[[^\]]*\]\s*)*(?:[\w' ]{1,30}:\s*)?(?i:comment)\s+[\"']?[A-Z0-9]{2,16}\b[\"']?\s+and\s+I['’]ll\b")
ANY = "some lines may not follow from the one before, or the ending doesn't land: find them and fix them"


def _known_words(lines, character):
    """The script with its brackets in words the writer cleanup lets through, and {cleaned part: the part as it was}:
    the cleanup cuts "+fusion_reactor appear object" to "+fusion_reactor appear" and drops a verb of your own."""
    parts = {p.strip() for ln in lines for b in re.findall(r"\[([^\]]*)\]", ln) for p in LL._bsplit(b) if p.strip()}
    have, back, swap = {p.lower() for p in parts}, {}, {}
    for p in parts:
        got, _ = LL.tidy_writer_lines([f"[{p}] Okay, go."], character)
        m = re.match(r"\[([^\]]*)\]", got[0]) if got else None
        new = m.group(1) if m else ""
        if not new and re.fullmatch(r"[A-Za-z][\w -]*", p):    # [juggle] = [do:juggle] to the director
            new = swap[p] = "do:" + p.lower().replace(" ", "_")
        if new and new.lower() not in have:
            back[new.lower()] = p
    return [_swap(ln, swap) for ln in lines], back


def _swap(line, table):
    return re.sub(r"\[([^\]]*)\]", lambda m: "[" + ", ".join(
        table.get(p.strip()) or table.get(p.strip().lower()) or p.strip() for p in LL._bsplit(m.group(1))) + "]", line)


# What the note wants gone: "remove the texts", "less fire". "Don't remove the pat" / "did you drop the brackets?" isn't that.
KEEP = re.compile(r"(?i)\b(?:(?:don|shouldn)['’]?t|do not|never|stop|not|did you|did it)\s+(?:los|remov|delet|drop|cut|tak)\w*|"
                  r"\bdon['’]?t let\b(?=[^.!?]*\b(?:disappear|vanish|lost|gone|removed)\b)")
TAKE = (r"\b(?:less|fewer|remove|delete|drop|cut|lose|stop|skip|get rid of|too many|too much|don['’]?t (?:want|need|let)|"
        r"instead of|shouldn['’]?t|should not|"
        r"take(?=[^.!?]*\b(?:out|away|off)\b))\b")
NEAR = (r"(?:(?:\s+|,\s*(?=the\b))(?!(?:but|make|keep|add|in|at|on|when|because|so)\b)[\w'’]+){0,5}?"       # a few words between
        r"(?:\s+|,\s*(?=the\b))")
KINDS = (r"(?:expressions?|emotes?|emotions|moods?|actions|gestures?|animations?|poses|directions|cameras?|"
         r"camera (?:angles?|moves?|shots?))\b")
ASKS = re.compile(rf"(?i)\bbrackets?\b|\b(?:add|more|missing|lost|forgot|needs?|give|put|want|use){NEAR}{KINDS}|"
                  rf"\b{KINDS}(?:\s+\w+){{0,2}}\s+(?:missing|gone|lost|removed|back)\b")
PRAISE = set("that this it its it's is are the a good great nice fine ok okay perfect better love like i but and script now "
             "looks so much really very just please".split())
# what people call a "key: ..." direction, besides the key itself
CALLED = {"sfx": "sound noise effect", "emote": "emoji", "texts": "text message notification", "fire": "flame burning",
          "cutaway": "cut picture", "hold": "prop", "status": "tag", "header": "heading title", "do": "action",
          "+": "guest visitor people person", "@": "place scene"}
SAME = 0.6                      # this alike, word for word in order = the same line ("nest" -> "pile")


# a note that is about the bars itself ("give her a health bar")
BARS = re.compile(r"(?i)\b(?:hp|health|risk|gauges?|dials?|bars?|meters?|battery)\b")


def _word(w):
    """A regex for the word and its other endings: dance -> dancing, pat -> patting, dragon -> dragons."""
    w = w.lower()
    stem = re.escape(re.sub(r"(?:(?<=\w{3})ed|e|y|s)$", "", w) if len(w) > 3 else w)
    return rf"\b{stem}(?:e|y|s|es|ys|ies|ed|d|ing|er|{stem[-1]}ing|{stem[-1]}ed)?\b"


def _says(text, w):
    return bool(re.search(_word(w), text, re.I))


def _unwanted(part, note):
    """The note asks to take out this direction: its kind ("no emotes", "remove the texts") or its thing ("less dragon")."""
    low = part.lower()
    key = low[0] if low[0] in "+@" else low.partition(":")[0].strip() if ":" in low else ""
    names = ["bracket", "direction", *CALLED.get(key, "").split(), *re.findall(r"[a-z]{3,}", low)]
    names += [n for n, words in (("camera", catalog.CAMERAS), ("expression", catalog.EXPRESSIONS), ("mood", catalog.EXPRESSIONS),
                                 ("action", catalog.ANIMS), ("gesture", catalog.ANIMS)) if low in words]
    note = re.sub(r"[\[\]+_:\"*]", " ", KEEP.sub("keep", note))
    return any(re.search(rf"(?:{TAKE}|\b(?:no|without)\b){NEAR}{_word(n)}", note, re.I) for n in names if n not in ("the", "and"))


def _split(line, her):
    """[directions, who says it or "", the spoken words]"""
    parts = [p.strip() for b in re.findall(r"\[([^\]]*)\]", line) for p in LL._bsplit(b) if p.strip()]
    said = re.sub(r"\s{2,}", " ", re.sub(r"\[[^\]]*\]", " ", line)).strip()
    m = re.match(r"([A-Za-z][\w ]{0,30}):\s+(.+)$", said)
    if not m or LL.SPOKEN_LABEL.match(m.group(1)) or m.group(1).lower() in LL.NOT_SPEAKERS | her or LL.fix_label(said) != said:
        return [parts, "", said]
    return [parts, m.group(1), m.group(2)]


def keep_brackets(old, new, note="", her=()):
    """The rewrite with its directions back when the model lost them wholesale (gemma3 gave 11 lines back word for word
    without one bracket, 2026-12-16). An answer that still has directions is left exactly as it is."""
    her = {h.lower() for h in her if h}
    was, now = ([_split(ln, her) for ln in side] for side in (old, new))
    auto = lambda who: f"+{re.sub(r'\W+', '_', who.lower())} enter"      # noqa: E731  the cleanup's own, on a speaker's first line
    wrote = [[p for p in ps if p.lower() != auto(who)] for ps, who, _ in now]
    had = sum(bool(ps) for ps, _, _ in was)
    if had < 3 or sum(map(bool, wrote)) * 3 >= had:
        return new
    cast = {w for ps, _, _ in was for p in ps if p[0] == "+" for w in re.findall(r"[a-z]{3,}", p.lower().split()[0])}
    old_text, texts = " ".join(f"{w} {s}" for _, w, s in was), [f"{w} {s}" for _, w, s in now]

    def gone(p):                                 # the old words named them / it, the new ones don't
        low = p.lower()
        about = re.findall(r"[a-z]{3,}", low.split()[0] if low[0] == "+" else low.partition(":")[2] if ":" in low else low)
        named = [w for w in about if _says(old_text, w) and (low[0] in "+@" or ":" in low or w in cast)]
        return bool(named) and not _says(" ".join(texts), named[-1])

    pairs, at = {}, 0                            # {new line: the same old line}, in order
    for j, (_, _, said) in enumerate(now):
        like = [difflib.SequenceMatcher(None, said.lower().split(), x[2].lower().split()).ratio() for x in was[at:]]
        if like and max(like) >= SAME:
            pairs[j] = at + like.index(max(like))
            at = pairs[j] + 1
    hers = re.search(rf"(?i)\b(?:to|by) (?:{'|'.join(map(re.escape, her)) or '$'})\b|"          # "Lavender says line 2"
                     rf"\b(?:{'|'.join(map(re.escape, her)) or '$'})\s+(?:\w+\s+){{0,2}}?(?:says?|said|saying|speaks?)\b", note)
    for j, i in pairs.items():                   # "Mom: You forgot your lunch!" without its "Mom:"
        who = was[i][1]
        if who and not now[j][1] and not hers and not _says(note, who) and _says(" ".join(texts[:j] + texts[j + 1:]), who):
            now[j][1] = who
    taken = {p.lower() for ps in wrote for p in ps if p[0] in "+@" or ":" in p}      # the model moved it
    back = {}
    for j, (_, who, _) in enumerate(now):
        i = pairs.get(j, j if len(was) == len(now) and j not in pairs.values() else None)
        if i is None or wrote[j] or was[i][1].lower() != who.lower():
            continue
        parts = [p for p in was[i][0] if p.lower() not in taken and not gone(p) and not _unwanted(p, note)]
        if j not in pairs:                       # really rewritten: a mood / action / camera at most
            parts = [p for p in parts if any(p.lower() in x for x in (catalog.EXPRESSIONS, catalog.ANIMS, catalog.CAMERAS))][:1]
        back[j] = parts
    came = {p.lower().split()[0] for ps in back.values() for p in ps if p[0] == "+"}
    out = []
    for j, (ps, who, said) in enumerate(now):
        ps = [p for p in ps if p.lower() != auto(who) or p.split()[0].lower() not in came] + back.get(j, [])
        out.append((f"[{', '.join(ps)}] " if ps else "") + (f"{who}: " if who else "") + said)
    return out


def _directions(url, model, lines, character, log, words=LW.STORY_WORDS):
    """One direction for each line without any, asked as {line number: word}; only the story writer's own words count."""
    bare = [i for i, ln in enumerate(lines) if "[" not in ln]
    system = ("You direct a short video. For each numbered line pick ONE word that fits what is said, from: " + words
              + '. Vary them. An empty string where none fits. Reply with JSON only, the line numbers as keys: {"1": "word", "2": "word"}')
    try:
        got = llm.chat_json(url, model, system, "\n".join(f"{n}. {lines[i]}" for n, i in enumerate(bare, 1)), 0.4, max_tokens=400)
    except Exception as exc:
        log(f"  [writer] no directions ({exc.__class__.__name__})")
        return lines
    out = list(lines)
    for n, i in enumerate(bare, 1):
        w = str(got.get(str(n)) or "").strip(" []").lower()
        if w in re.findall(r"\w+", words) and any(w in x for x in (catalog.ANIMS, catalog.EXPRESSIONS, catalog.CAMERAS)):
            out[i] = f"[{w}] {out[i]}"
    return out


def _your_views(old, new):
    """The straight-on views the rewrite added go (a method video's staging picks those), as many of each as the script had
    stay, on the lines most like the ones that had them."""
    def view(part):
        if re.search(r"^[+@]|:", part):
            return ""
        cam = direct_lines.parse_directions(f"[{part}] x", {})[0].get("camera")
        cam = direct_lines.CAM_WORDS.get(cam, cam)              # (the cleanup turns waist into medium)
        return cam if cam in method.STRAIGHT else ""

    def read(lines):
        """[(how far into the script, its spoken words, its straight-on views)]"""
        split = [_split(ln, set()) for ln in lines]
        return [(i / len(lines), said.lower().split(), {view(p) for p in parts} - {""}) for i, (parts, _, said) in enumerate(split)]
    was, now = read(old), read(new)
    like = sorted(((difflib.SequenceMatcher(None, a[1], b[1]).ratio() - abs(a[0] - b[0]), i, j, v)
                   for i, a in enumerate(was) for j, b in enumerate(now) for v in a[2] & b[2]), reverse=True)
    used, stay = set(), set()
    for _, i, j, v in like:
        if (i, v) not in used and (j, v) not in stay:
            used.add((i, v))
            stay.add((j, v))
    return method._parts(new, lambda j, p: not view(p) or (j, view(p)) in stay)


def improve(url, model, title, lines, note, character, others=None, tone="", log=print, chain=True, temperature=0.7,
            source="", bare=(), rules="", kind=""):
    """The whole script rewritten with the note. chain=False: a list kind, its entries don't follow from each other.
    source: the text the script was written from; the new one says only what is in it (grounded.fix).
    bare: more bare bracket words it may keep (a method fake-out's "walk_off"). rules: more writer rules (a Case File
    mystery's method.CASE_RULES: still told as a story, its open ending counts).
    kind "method": the AI adds no straight-on camera words of its own, unless the note is about the camera."""
    lines, others = [ln.strip() for ln in lines if ln.strip()], others or []
    keyword = [lines.pop()] if lines and KEYWORD_LINE.match(lines[-1]) else []
    if not lines:
        raise ValueError("the script is empty - write one first")
    note = str(note or "").strip()[:600]
    if not note:
        verdict = story_editor.read(url, model, title, lines, chain, open_end=story_editor.OPEN_END in rules, by_crew=True)
        note = (verdict and story_editor.notes(verdict)) or ANY
    log(f"  [writer] rewriting the script: {note[:200]}")
    shown, back = _known_words(lines, character)
    asked, had = KEEP.sub("keep", note), any("[" in ln for ln in lines)
    asks = ASKS.search(asked) and not re.search(rf"(?i){TAKE}{NEAR}(?:brackets?\b|{KINDS})", asked)
    name = character.get("name") or "the main character"
    own_views = kind == "method" and not re.search(r"(?i)\b(?:cameras?|views?|shots?|zoom|close[- ]?ups?|closer|medium|waist)\b", asked)
    words = LW.METHOD_WORDS if own_views else LW.STORY_WORDS
    system = (f"You fix the script of a short vertical video starring {name}, who talks to the camera. You get the script "
              "and what's wrong with it. Rewrite the WHOLE script so that is fixed:\n"
              "- Every line that already works comes back word for word. Change only what the notes need.\n"
              "- [Brackets] at the start of a line are directions: keep the ones that still fit exactly as written, and "
              "take out the ones about something you removed. "
              + (f"{'Add' if asks else 'You may add'} directions where they fit what is said, one or two words in [brackets] at the "
                 f"START of a line and nothing else in them: {words}.\n" if asks or not had
                 else "No new kinds of brackets.\n") +
              f"- A line starting with \"Name:\" is said by that person: keep the label. Lines without one are {name}'s: "
              "first person (I / my), never 'she' about herself.\n"
              "- One line per line, about the same number of lines, short spoken sentences. True facts stay true.\n"
              + LL.AUDIENCE_RULE + "\n" + LL.name_rule(character) + (f"\n{rules}" if rules else "")
              + "\nAnswer with the script only.")
    user = (f"Video title: {title}\n" + (f"Tone: {tone}\n" if tone else "")
            + ("Other characters in it: " + "; ".join(f"{o['name']} ({o.get('about', '')[:150 + o.get('more', 0)]})" for o in others) + "\n"
               if others else "")
            + grounded.note(grounded.Picked(source), "")
            + "The script:\n" + "\n".join(shown) + f"\n\nWhat's wrong with it:\n{note}\n\nThe fixed script:")
    out, _ = LW._draft(url, model, system, user, temperature, len(lines) + 2, others, character, bare)
    while out and keyword and KEYWORD_LINE.match(out[-1]):      # its own copy of the keyword line
        out.pop()
    if len(out) < len(lines) * 0.6:
        raise ValueError(f"The AI only gave {len(out)} usable lines back (the script has {len(lines)}) - your script is "
                           "unchanged, try again")
    out = keep_brackets(shown, out, note, (name, character.get("id")))
    if not BARS.search(note):              # an HP bar or risk dial the script never had: the model's own idea
        out = LL.drop_flat_bars(LL.drop_off_overlays(out, {"hp", "gauge"} - LL.overlay_kinds(lines)), lines)
    if asks and not any("[" in ln for ln in out):
        out = _directions(url, model, out, character, log, words)
        if not any("[" in ln for ln in out):
            other = " ".join(c for c in re.split(r"[.,;!?]|\b(?:and|but)\b", note) if not ASKS.search(c)).lower().split()
            if not set(other) - PRAISE or out == lines:
                raise ValueError("The AI didn't add any [directions] - your script is unchanged. Try again, or type them "
                                 "yourself at the start of a line, like [happy]")
    if own_views:
        out = _your_views(lines, out)
    out = [_swap(ln, back) for ln in LL.fix_self_names(LW.first_person(out, name), character)]
    if source:
        who = " ".join(_split(ln, {name.lower()})[1] for ln in lines)               # who talks in the script already
        out, _ = grounded.fix(url, model, out, source, log, title, LW._people(character, others, f"{asked} {who}"))
    return (method.own_question(out) if method.CLAIM_RULE in rules else out) + keyword
