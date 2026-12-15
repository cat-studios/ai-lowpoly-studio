"""🪄 Make it better (the editor's Script panel, 2026-12-15): the finished script rewritten once with your note ("the
ending doesn't land, less dragon"); no note = what the script editor (story_editor) finds wrong with it."""
import re

import catalog
import llm
import llm_lines as LL
import llm_writer as LW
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
        if not new and re.fullmatch(r"[A-Za-z][\w ]*", p):     # [juggle] = [do:juggle] to the director
            new = swap[p] = "do:" + p.lower().replace(" ", "_")
        if new and new.lower() not in have:
            back[new.lower()] = p
    return [_swap(ln, swap) for ln in lines], back


def _swap(line, table):
    return re.sub(r"\[([^\]]*)\]", lambda m: "[" + ", ".join(
        table.get(p.strip()) or table.get(p.strip().lower()) or p.strip() for p in LL._bsplit(m.group(1))) + "]", line)


# What the note says about the brackets. "Don't remove the pat" / "did you drop the brackets?" isn't asking to take them out.
KEEP = re.compile(r"(?i)\b(?:don['’]?t|do not|never|stop|not|did you|did it)\s+(?:los|remov|delet|drop|cut|tak)\w*")
LESS = r"\b(?:less|fewer|remove|delete|drop|cut|lose|stop|too many|too much|take|get rid of)\b"
NO = LESS[:-3] + r"|no|not|without|skip|never|don['’]?t)\b"
ASK = r"(?:brackets?|directions|expressions?|emotes?|emotions|moods?|actions|gestures?|animations?|poses|cameras?)\b"
MORE = re.compile(r"(?i)\b(?:add|more|missing|lost|gone|back|forgot\w*|needs?|want)\b")
FREE = {"do", "emote", "phone", "texts", "text", "texting", "messages", "message", "hat"}   # "key: word" that names no thing
PAIR = 0.4                      # this share of their words in common = the same line, reworded


def _word(w):
    """A regex for the word and its other endings: dance -> dancing, pat -> patting, dragon -> dragons."""
    w = w.lower()
    stem = re.sub(r"(?:ed|e|y|s)$", "", w) if len(w) > 4 else w
    return rf"\b{re.escape(stem)}(?:e|y|s|es|ies|ed|d|ing|er|{re.escape(stem[-1])}ing|{re.escape(stem[-1])}ed)?\b"


def _says(text, w):
    return bool(re.search(_word(w), text, re.I))


def _split(line, her):
    """(directions, who says it or "", the spoken words)"""
    parts = [p.strip() for b in re.findall(r"\[([^\]]*)\]", line) for p in LL._bsplit(b) if p.strip()]
    said = re.sub(r"\s{2,}", " ", re.sub(r"\[[^\]]*\]", " ", line)).strip()
    m = re.match(r"([A-Za-z][\w ]{0,30}):\s+(.+)$", said)
    if not m or LL.SPOKEN_LABEL.match(m.group(1)) or m.group(1).lower() in LL.NOT_SPEAKERS | her or LL.fix_label(said) != said:
        return parts, "", said
    return parts, m.group(1), m.group(2)


def _arrives(part, who):
    return re.match(rf"\+{re.escape(who)}\b(?!\s+(?:exit|vanish))", part, re.I)


def _pairs(old, new):
    """{new line: the old line it comes from}: by their words, in order; as many lines left between two pairs on both
    sides = one by one."""
    words = [[set(re.findall(r"[a-z0-9]+", re.sub(r"['’]", "", x[2].lower()))) for x in side] for side in (old, new)]
    n, m = len(old), len(new)
    like = [[len(a & b) / max(1, len(a), len(b)) for b in words[1]] for a in words[0]]
    best = [[0] * (m + 1) for _ in range(n + 1)]
    for i in reversed(range(n)):
        for j in reversed(range(m)):
            best[i][j] = max(best[i + 1][j], best[i][j + 1], like[i][j] + best[i + 1][j + 1] if like[i][j] >= PAIR else 0)
    out, i, j, gap = {}, 0, 0, (0, 0)
    while True:
        pair = i < n and j < m and like[i][j] >= PAIR and best[i][j] == like[i][j] + best[i + 1][j + 1]
        if pair or i >= n or j >= m:
            a, b = (i, j) if pair else (n, m)
            if a - gap[0] == b - gap[1]:
                out.update({y: x for x, y in zip(range(gap[0], a), range(gap[1], b)) if old[x][1].lower() == new[y][1].lower()})
            if not pair:
                return out
            out[j] = i
            i, j = i + 1, j + 1
            gap = (i, j)
        elif best[i][j] == best[i + 1][j]:
            i += 1
        else:
            j += 1


def keep_brackets(old, new, note="", her=()):
    """The rewritten lines with the directions the model left out (gemma3 gave 11 lines back word for word without one
    bracket, 2026-12-16): a line without any gets those of the old line it comes from, but not the ones about something
    that's gone from the script or that the note didn't want. "Name:" labels and entrances a speaker needs too."""
    her, note, was = {h.lower() for h in her if h}, KEEP.sub("keep", note or ""), []
    carry = []
    for parts, who, said in (_split(ln, her) for ln in old):
        if said:
            was.append((carry + parts, who, said))
            carry = []
        else:
            carry += parts                  # "[+mom enter]" on a line of its own
    now = [list(_split(ln, her)) for ln in new]
    old_text, new_text = (" ".join(f"{w} {s}" for _, w, s in side) for side in (was, now))
    cast = {m.lower() for parts, _, _ in was for p in parts for m in re.findall(r"^\+(\w+)", p)}
    slug = lambda who: re.sub(r"\W+", "_", who.lower())                                        # noqa: E731
    norm = lambda p: (LL._bracket_ok(p, {}) or p).lower()                                       # noqa: E731

    def fits(p):
        low = p.lower()
        key, _, rest = low.partition(":")
        kinds = ["bracket", "direction"] + [k for k, names in (("camera", catalog.CAMERAS), ("expression", catalog.EXPRESSIONS),
                                                               ("mood", catalog.EXPRESSIONS), ("action", catalog.ANIMS)) if low in names]
        about = re.findall(r"[a-z]{3,}", (low[1:].split() or [""])[0] if low[0] == "+" else rest if rest else low)
        if any(re.search(LESS + r"[^.!?,;]{0,40}?" + _word(k), note, re.I) for k in kinds) \
                or any(re.search(NO + r"[^.!?,;]{0,40}?" + _word(w), note, re.I) for w in about):
            return False
        if low[0] == "@" or (rest and key.strip() in FREE):
            return True
        if low[0] != "+" and not rest:
            about = [w for w in about if w in cast]                 # "hug mom"
        named = [w for w in about if _says(old_text, w)]
        if named:
            return _says(new_text, named[-1])
        return not any(_says(note, w) for w in about)

    pairs = _pairs(was, now)
    for j, i in pairs.items():                   # "Mom: You forgot your lunch!" came back without its "Mom:"
        who = was[i][1]
        if who and not now[j][1] and not any(_says(note, w) for w in who.split()):
            now[j][1] = who
            new_text += f" {who}"
    for j, (parts, who, _) in enumerate(now):    # the cleanup's own "+mom enter" on her first line: the script has its own
        mine = [norm(p) for p in was[pairs[j]][0]] if j in pairs else []
        auto = f"+{slug(who)} enter"
        if who and auto not in mine and any(_arrives(p, slug(who)) for ps, _, _ in was for p in ps):
            parts[:] = [p for p in parts if p.lower() != auto]
    left = [norm(p) for ps, _, _ in was for p in ps]
    for ps, _, _ in now:
        for p in ps:
            if norm(p) in left:
                left.remove(norm(p))
    for j, i in sorted(pairs.items()):
        parts, who, _ = now[j]
        if was[i][1].lower() != who.lower() or [p for p in parts if p.lower() != f"+{slug(who)} enter"]:
            continue                             # somebody else says it now, or the model kept / chose its own
        for p in was[i][0]:
            once = p[0] in "+@" or ":" in p      # moved to another line by the model: not a second time
            if norm(p) not in map(norm, parts) and fits(p) and (not once or norm(p) in left):
                parts.append(p)
                if norm(p) in left:
                    left.remove(norm(p))
    for _, who, _ in [x for x in now if x[1]]:   # someone who speaks but never comes on any more
        came = next((p for ps, _, _ in was for p in ps if _arrives(p, slug(who))), None)
        if came and not any(_arrives(p, slug(who)) for ps, _, _ in now for p in ps):
            next(x for x in now if x[1] == who)[0].insert(0, came)
    return [(f"[{', '.join(ps)}] " if ps else "") + (f"{who}: " if who else "") + said for ps, who, said in now]


def _directions(url, model, lines, character, log):
    """One direction for each line without any, asked as {line number: word}; only the story writer's own words count."""
    bare = [i for i, ln in enumerate(lines) if "[" not in ln]
    system = ("You direct a short video. For each numbered line pick ONE word that fits what is said, from: " + LW.STORY_WORDS
              + '. Vary them. An empty string where none fits. Reply with JSON only, the line numbers as keys: {"1": "word", "2": "word"}')
    try:
        got = llm.chat_json(url, model, system, "\n".join(f"{n}. {lines[i]}" for n, i in enumerate(bare, 1)), 0.4, max_tokens=400)
    except Exception as exc:
        log(f"  [writer] no directions ({exc.__class__.__name__})")
        return lines
    out = list(lines)
    for n, i in enumerate(bare, 1):
        w = str(got.get(str(n)) or "").strip(" []").lower()
        if w in re.findall(r"\w+", LW.STORY_WORDS) and any(w in x for x in (catalog.ANIMS, catalog.EXPRESSIONS, catalog.CAMERAS)):
            out[i] = f"[{w}] {out[i]}"
    return out


def improve(url, model, title, lines, note, character, others=None, tone="", log=print, chain=True, temperature=0.7):
    """The whole script rewritten with the note. chain=False: a list kind, its entries don't follow from each other."""
    lines, others = [ln.strip() for ln in lines if ln.strip()], others or []
    keyword = [lines.pop()] if lines and KEYWORD_LINE.match(lines[-1]) else []
    if not lines:
        raise ValueError("the script is empty - write one first")
    note = str(note or "").strip()[:600]
    if not note:
        verdict = story_editor.read(url, model, title, lines, chain)
        note = (verdict and story_editor.notes(verdict)) or ANY
    log(f"  [writer] rewriting the script: {note[:200]}")
    shown, back = _known_words(lines, character)
    said, had = KEEP.sub("keep", note), sum("[" in ln for ln in lines)
    asks = re.search(r"(?i)\b" + ASK, said) and not re.search("(?i)" + LESS + r"[^.!?,;]{0,40}?\b" + ASK, said)
    name = character.get("name") or "the main character"
    system = (f"You fix the script of a short vertical video starring {name}, who talks to the camera. You get the script "
              "and what's wrong with it. Rewrite the WHOLE script so that is fixed:\n"
              "- Every line that already works comes back word for word. Change only what the notes need.\n"
              "- [Brackets] at the start of a line are directions: keep the ones that still fit exactly as written, and "
              "take out the ones about something you removed. "
              + (f"{'Add' if asks else 'You may add'} directions where they fit what is said, one or two words in [brackets] at the "
                 f"START of a line and nothing else in them: {LW.STORY_WORDS}.\n" if asks or not had
                 else "No new kinds of brackets.\n") +
              f"- A line starting with \"Name:\" is said by that person: keep the label. Lines without one are {name}'s: "
              "first person (I / my), never 'she' about herself.\n"
              "- One line per line, about the same number of lines, short spoken sentences. True facts stay true.\n"
              + LL.AUDIENCE_RULE + "\n" + LL.name_rule(character) + "\nAnswer with the script only.")
    user = (f"Video title: {title}\n" + (f"Tone: {tone}\n" if tone else "")
            + ("Other characters in it: " + "; ".join(f"{o['name']} ({o.get('about', '')[:150]})" for o in others) + "\n"
               if others else "")
            + "The script:\n" + "\n".join(shown) + f"\n\nWhat's wrong with it:\n{note}\n\nThe fixed script:")
    out, _ = LW._draft(url, model, system, user, temperature, len(lines) + 2, others, character)
    while out and keyword and KEYWORD_LINE.match(out[-1]):      # its own copy of the keyword line
        out.pop()
    if len(out) < len(lines) * 0.6:
        raise RuntimeError(f"The AI only gave {len(out)} usable lines back (the script has {len(lines)}) - your script is "
                           "unchanged, try again")
    out = keep_brackets(shown, out, note, (name, character.get("id")))
    if asks and (not had or MORE.search(said)) and sum("[" in ln for ln in out) <= had:
        out = _directions(url, model, out, character, log)
        if not any("[" in ln for ln in out):
            raise RuntimeError("The AI didn't add any [directions] - your script is unchanged. Try again, or type them "
                               "yourself at the start of a line, like [happy]")
    return [_swap(ln, back) for ln in LL.fix_self_names(LW.first_person(out), character)] + keyword
