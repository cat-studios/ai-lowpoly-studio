"""🪄 Make it better (the editor's Script panel, 2026-12-15): the finished script rewritten once with your note ("the
ending doesn't land, less dragon"); no note = what the script editor (story_editor) finds wrong with it."""
import re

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
    name = character.get("name") or "the main character"
    system = (f"You fix the script of a short vertical video starring {name}, who talks to the camera. You get the script "
              "and what's wrong with it. Rewrite the WHOLE script so that is fixed:\n"
              "- Every line that already works comes back word for word. Change only what the notes need.\n"
              "- [Brackets] at the start of a line are directions: keep the ones that still fit exactly as written, and "
              "take out the ones about something you removed. No new kinds of brackets.\n"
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
    return [_swap(ln, back) for ln in LL.fix_self_names(LW.first_person(out), character)] + keyword
