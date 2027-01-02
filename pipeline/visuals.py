"""Pictures on cue: one picture, number, bars or words in a sentence, on screen from the word it is about. Which sentence
gets one (choose), what may be shown (clean), its drawing (draw, prepare) and when (set_times). shot["visual"] sits on the
sentence's first beat.

    python pipeline/visuals.py draw <json file>      {"visual", "line", "shape"?, "style"?} -> VISUAL=<json>
"""
import base64
import itertools
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

import awake
import blender_visuals
import catalog
import comfy
import ideas
import imported
import llm
import llm_lines as LL
import model3d
import phone
import progress
import propgen
import propwords as PW
import sentence_text
import settings as S
import wall_pictures as WP

ROOT = Path(__file__).resolve().parent.parent
INDEX = ROOT / "assets" / "visuals" / "index.json"       # every picture that passed its check, and what was refused
FILE = re.compile(r"assets/visuals/[\w-]+\.\w+")

KINDS = ("icon", "picture", "words", "bars", "number")
MAX_PICTURES = 8             # a video
MIN_SHOWN = 1.2              # seconds a picture stays on screen at least
FRAME = 1 / 30               # a shot that would show it shorter than this can't show it pop in
MONITOR_AFTER = 0.5          # s: at the Desk a picture this far into its shot comes with a cut from her to the monitor
YEAR_WORDS = {"in", "until", "till", "since", "from", "before", "after", "to", "year"}     # a number after these: a year
PLURALS = {"people", "men", "women", "children", "kids", "mice", "feet", "teeth", "sheep", "fish", "deer", "geese"}
NOT_PLURAL = {"was", "is", "has", "this", "his", "its", "us", "as", "yes", "thus", "always", "perhaps", "sometimes", "less"}
RELATIONS = {"more": [1, 0.6], "less": [0.6, 1], "equal": [1, 0.95]}     # two bars nobody gave numbers for: their heights
BUSY = ("cutaway", "show", "texts", "hud")                               # the sentence shows something already

SMALL = {w: n for n, w in enumerate("""zero one two three four five six seven eight nine ten eleven twelve thirteen
fourteen fifteen sixteen seventeen eighteen nineteen""".split())}
SMALL.update({w: n * 10 for n, w in enumerate("twenty thirty forty fifty sixty seventy eighty ninety".split(), 2)})
SCALES = {"thousand": 10 ** 3, "million": 10 ** 6, "billion": 10 ** 9, "trillion": 10 ** 12}
# a number glued to letters or in a pair ("10k", "covid19", "24/7") is none: better no number on screen than a wrong one
TOKEN = re.compile(r"(?<![\w.,])(?<!\d[/:])(?>\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?)(?![^\W_]|[/:]\d)|[^\W\d_]+|[^\s\w-]")
# "two-thirds", "twenty-first", "two dozen": the number before one of these isn't the amount
PART_OF = re.compile(r"first|half|halves|dozen|(?:third|quarter|fourth|fifth|sixth|seventh|eighth|ninth|tenth|eleventh|twelfth|"
                     r"(?:thir|four|fif|six|seven|eigh|nine)teenth|(?:twen|thir|for|fif|six|seven|eigh|nine)tieth|"
                     r"(?:hundred|thousand|million|billion)th)s?")


def lines(shots):
    """[(first shot, end shot, text)] of every sentence said, in English: shots[first:end] share a beat_group."""
    out = []
    for k, s in enumerate(shots):
        text, g = str(s.get("line_src") or s.get("line") or "").strip(), s.get("beat_group")
        if k and g is not None and g == shots[k - 1].get("beat_group"):
            out[-1] = (out[-1][0], k + 1, f"{out[-1][2]} {text}".strip())
        else:
            out.append((k, k + 1, text))
    return [ln for ln in out if ln[2]]


def _numbers(text):
    """[(number, from, to)] of every number in a lower-case text, in digits or in words, and which letters say it."""
    tokens = list(TOKEN.finditer(text))
    words, out = [t.group() for t in tokens] + [""], []
    total = last = first = 0                          # what came before the last "thousand" / "million", that one, the first token
    cur, digits, year = None, False, False            # the part after it, written in digits?, "nineteen ninety"?

    def found(n, i, w=""):
        """The number that ended before token i, unless what stands around it makes it another one."""
        a, b, before = tokens[first].start(), tokens[i - 1].end(), words[first - 1] if first else ""
        if before in ("point", "negative") or PART_OF.fullmatch(w) or year and text[b:b + 1] == "-" \
                or w == "second" and text[b:b + 1] == "-" and n % 100 >= 20 and n % 10 == 0:         # "twenty-second"
            return
        sums = first > 1 and (words[first - 2] in SMALL or words[first - 2] in SCALES or words[first - 2][0].isdecimal())
        minus = before == "minus" and not sums or re.search(r"(?:^|[\s($€£])[-−][$€£]?$", text[:a])
        out.append((-n if minus else n, a, b))

    skip = 0
    for i, w in enumerate(words):
        if i < skip:
            continue
        v, after = SMALL.get(w), words[i + 1:i + 3]
        a_ = i and words[i - 1] in ("a", "an") and words[i - 2:i - 1] != ["half"]        # "a hundred", not "several hundred"
        counted = cur is not None or a_
        if counted and cur is None and not last and (w == "hundred" or w in SCALES):
            first = i - 1
        if w == "hundred" and counted:
            if cur is not None and cur > 100:         # "one hundred and two hundred" are two numbers
                found(total + cur - cur % 100, i)
                total, last, cur, first = 0, 0, cur % 100, i - 1
            cur, digits = (1 if cur is None else cur) * 100, False
            continue
        if w in SCALES and counted:
            if last and last <= SCALES[w]:            # "two thousand and three thousand" too
                found(total, i)
                total, first = 0, i - 1
            last = SCALES[w]
            total, cur, digits = round(total + (1 if cur is None else cur) * last, 6), None, False
            continue
        if w == "," and last and cur is None:         # "two million, three hundred thousand" is one, "a million, two cats" isn't
            goes = [x for x in itertools.takewhile(lambda x: x in SMALL or x in SCALES or x in ("hundred", "and") or x[:1].isdecimal(), words[i + 1:])]
            sizes = [SCALES.get(x, 100) for x in goes if x in SCALES or x == "hundred"]
            if sizes and max(sizes) < last <= max(sizes) * 1000 and goes[0] not in SCALES and goes[0] not in ("hundred", "and"):
                continue
        if cur is not None or last:
            if w == "and" and after == ["a", "half"]:
                total, cur, skip = (total + last / 2, None, i + 3) if cur is None else (total, cur + 0.5, i + 3)
                continue
            if w == "and" and len(after) == 2 and (after[0] == "a" or after[0] in SMALL) and PART_OF.fullmatch(after[1]):
                w = after[1]                          # "two and a third"
            elif w == "and" and (last if cur is None else cur and cur % 100 == 0 and not digits):
                continue
            if w == "point" and cur is not None:
                skip = i + 1
                while SMALL.get(words[skip], 10) < 10 or skip == i + 1 and words[skip].isdecimal():
                    skip += 1
                if skip > i + 1:
                    cur = float(f"{cur:.0f}." + "".join(str(SMALL.get(x, x)) for x in words[i + 1:skip]))
                    continue
        if v is not None and (last if cur is None else not digits and (
                cur >= 100 and cur % 100 == 0 or 0 < v < 10 and cur % 100 >= 20 and cur % 10 == 0)):
            cur = (cur or 0) + v
            continue
        if v is not None and cur is not None and not last and not digits and 11 <= cur <= 20 and v >= 10:
            cur, year = cur * 100 + v, True           # "nineteen ninety"
            continue
        number = w[:1].isdecimal()
        if number and last and cur is None and SCALES.get(after[0] if after else "", last) < last:
            cur, digits = float(w.replace(",", "")), True                # "5 million 200 thousand"
            continue
        if cur is not None or last:
            found(total + (cur or 0), i, w)
        total, last, first, digits, year = 0, 0, i, number, False
        cur = float(w.replace(",", "")) if number else v
    return out


def spoken_numbers(text):
    """Every number a line says, in digits or in words."""
    return {n for n, _, _ in _numbers(str(text or "").lower())}


def _counted(text):
    """The numbers of somebody counting out loud ("One... two... three", "3, 2, 1"): three or more in a row, one apart; years are a list."""
    text = str(text or "").lower()
    out, run, step, end = set(), [], 0, 0
    for n, a, b in _numbers(text):
        near = bool(run) and n < 1000 and not re.search(r"[^\W_]", text[end:a])
        by = n - run[-1] if near else 0
        if near and abs(by) == 1 and step in (0, by):
            run, step = run + [n], by
        else:
            run, step = ([run[-1], n], by) if near and abs(by) == 1 else ([n], 0)
        end = b
        if len(run) > 2:
            out |= set(run)
    return out


def _count_words(line):
    """[(which word of the line, number)] of the first time somebody counts out loud in it, one word a number; [] = nobody does.
    Bare whole numbers only: "$3, $4, $5" and "1.5, 2.5, 3.5" are amounts."""
    run, numbers, k = [], _counted(line), 0                # k: how many words come before it, a dash isn't one
    for i, w in enumerate([*str(line or "").split(), ""]):
        if w and not _parts(w):
            continue
        k += 1
        said = [n for n, _, _ in _numbers(w.lower())] if numbers else []
        n = int(said[0]) if len(said) == 1 and said[0] in numbers and said[0] == int(said[0]) and len(_parts(w)) == 1 and not re.search(r"[$€£¥%°]", w) else None
        if n is not None and run and k == run[-1][2] + 1 and abs(n - run[-1][1]) == 1 and (len(run) < 2 or n - run[-1][1] == run[-1][1] - run[-2][1]):
            run.append((i, n, k))
            continue
        if len(run) > 2:
            break
        run = [(i, n, k)] if n is not None else []
    return [(i, n) for i, n, _ in run] if len(run) > 2 else []


def aloud(line):
    """"One... two... three": the number that counts along with her, each one as she says it (set_times). Or None."""
    run = _count_words(line)
    return {"kind": "number", "word": _parts(str(line).split()[run[0][0]])[0], "where": "auto", "value": run[-1][1], "aloud": True} if run else None


def _parts(text):
    """The words in a text, lower case, without punctuation: "Heart-shaped" -> heart, shaped; "4,003" -> 4003."""
    text = re.sub(r"(?<=\d),(?=\d{3})", "", str(text or "").lower().replace("’", "'"))
    return [re.sub(r"'s$", "", w) for w in re.findall(r"\d+(?:\.\d+)+|[^\W_]+(?:'[^\W_]+)*", text)]


IRREGULAR = {"mice": "mouse", "feet": "foot", "teeth": "tooth", "geese": "goose", "men": "man", "women": "woman", "children": "child"}


def _forms(w):
    """A word and what it may be the plural of (singular() leaves "potatoe" and "leave")."""
    return {w, PW.singular(w), IRREGULAR.get(w, w)} | ({w[:-2]} if len(w) > 4 and w.endswith("es") else set()) \
        | ({imported._single(PW.singular(w))} if w.endswith("ves") else set())


def _said(text, line):
    """Every word of `text` is a word of the line, one or many of it."""
    have = set().union(*map(_forms, _parts(line)))
    words = _parts(text)
    return bool(words) and all(_forms(w) & have for w in words)


def _whole(text, line):
    """_said, and never a piece of a hyphenated word: "self" isn't said in "self-improvement", "self-improvement" is."""
    return bool(_parts(text)) and all(any(_said(t, w) and _said(w, text) for w in re.findall(r"[^\W_]+(?:['’.,‑-][^\W_]+)*", str(line or "")))
                                      for t in _parts(text))


def _beside(words, text, a, b):
    """(directly before, directly after): the words stand next to text[a:b], nothing but spaces or a hyphen between."""
    before = _parts(re.search(r"(?:[^\W_]+[\s-]+)*$", text[:a]).group())[-len(words):]
    after = _parts(re.match(r"(?:[\s-]+[^\W_]+)*", text[b:]).group())[:len(words)]
    return tuple(len(x) == len(words) and all(_forms(p) & _forms(q) for p, q in zip(words, x)) for x in (before, after))


def _unit_ok(unit, n, line):
    """The line says this unit right beside this number (a symbol may stand before it: $5)."""
    line, unit = (re.sub(r"\s*%|\s*\bper cent\b", " percent", x.lower()) for x in (line, unit))
    unit = unit.strip()
    words = _parts(unit)
    return any(x == n and (words and _beside(words, line, a, b)[1] or not words and line[:a].endswith(unit)
                           or re.match(r"\s?" + re.escape(unit) + r"(?![^\W_])", line[b:]))
               for x, a, b in _numbers(line))


def _number(value, said):
    """The value as a number the line says, else None."""
    try:
        n = float(value.replace(",", "").strip(" %") if isinstance(value, str) else value)
    except (TypeError, ValueError, OverflowError):
        return None
    if isinstance(value, bool) or n not in said:
        return None
    return int(n) if n.is_integer() else n


def _swapped(bars, values, line):
    """"46 men, 44 women" drawn as 44 men: only told when every number has exactly one of the labels beside it."""
    line, pairs = line.lower(), set()
    for n, a, b in _numbers(line):
        mine = [k for k, bar in enumerate(bars) if any(_beside(_parts(bar["label"]), line, a, b))]
        if len(mine) != 1:
            return False
        pairs.add((mine[0], n))
    return any((k, v) not in pairs for k, v in enumerate(values))


def _bars(visual, line):
    """{bars, relation?} of a bars visual, or None."""
    bars = visual.get("bars")
    if not isinstance(bars, list) or not 2 <= len(bars) <= 4 or not all(
            isinstance(b, dict) and isinstance(b.get("label"), str) and len(b["label"].split()) <= 3
            and _said(b["label"], line) for b in bars):
        return None
    given, said = [b.get("value") for b in bars], spoken_numbers(line)
    values, relation = [_number(v, said) for v in given], str(visual.get("relation"))
    out = {}
    if None in values:
        values = RELATIONS.get(relation)
        if not values or len(bars) != 2 or given not in ([None, None], values):     # a made-up number is no "more"
            return None
        out["relation"] = relation                                      # = no figures are printed
    elif min(values) < 0 or not max(values) or _swapped(bars, values, line):
        return None
    return {"bars": [{"label": " ".join(b["label"].split()), "value": v} for b, v in zip(bars, values)], **out}


# words and numbers are drawn by our code, never by the image model; a number may only count things ("2 small pills")
LETTERING = re.compile(r"\b(\d++(?:[.,]\d+)*+(?!\s+(?:(?!(?:on|in|at|for|with|and)\b)\w+\s+)?\w+[^\Ws]s\b)|says?|saying|words?|text|lettering|written|spell(?:s|ed|ing|t)? out|spelling|"
                       r"(?:that|which) spells?|numbers?(?! of)|digits?|"
                       r"letters? [\"'“‘]?\w)\b(?![\"'’”]?\w)", re.I)


def _known(text):
    """Does it name a real person, a brand or a known character?"""
    words = _parts(text)
    return bool(set().union(*map(_forms, words)) & PW.FRANCHISE or PW.KNOWN.search(" ".join(words)))


def _subject_ok(subject, line):
    """Something to draw, nothing of somebody else's and nobody real: no writing, franchise, brand or name."""
    names = {p for before, w in zip(line.split(), line.split()[1:])
             if not before.rstrip("\"'”’)").endswith((".", "!", "?", "…")) and re.match(r"\W*[A-Z]", w) for p in _parts(w)}
    words = set().union(*map(_forms, _parts(subject)))
    return bool(words) and not (LETTERING.search(subject) or _known(subject) or words & set().union(*map(_forms, names)) or ideas.name_problem(subject)
                                or LL.is_hate(subject) or LL.is_explicit(subject))


def _a_year(word, value, line):
    """A year as said: shown as it is, never counted up. A no-comma 1000-2100 number after in / until / since / from / ... is
    one ("In 2016 scientists found it"); anywhere else it is one unless what it counts follows ("of 2016 planets", "by 2000
    people", "2016 planets"; "2016 was wild" is a year)."""
    if not (re.fullmatch(r"\d{4}", word) and 1000 <= value <= 2100):
        return False
    for m in re.finditer(rf"(?<![\d,.]){word}(?!\d|,\d)", line):
        before = re.findall(r"[a-z]+", line[:m.start()].lower())[-1:]
        after = re.match(r"\s+([a-z]+)", line[m.end():].lower())
        counted = after and after[1] not in NOT_PLURAL and (after[1] in PLURALS or re.fullmatch(r"\w+[^su]s", after[1]))
        if before and before[0] in YEAR_WORDS or not counted:
            return True
    return False


NOT = re.compile(r"no|not|never|nothing|nobody|none|nor|neither|without|hardly|barely|cannot|[a-z]+n't")
CLAUSE = re.compile(r"[,.;:!?…]+(?=\s|$)|(?:^|\s)[-–—]+(?=\s)|—|\b(?:but|because|since|yet)\b", re.I)


def _with_its_no(text, line):
    """The words with the no that stands before them in their part of the sentence: "LEARN IT" of "Can't learn it" said the opposite
    (2027-01-02). None when that is more than three words, or when the line has a no and the words don't stand side by side in it."""
    want = _parts(text)
    if any(map(NOT.fullmatch, want)):
        return text
    for part in CLAUSE.split(line):
        words = part.split()
        flat = [(i, p) for i, w in enumerate(words) for p in _parts(w)]
        k = next((k for k in range(len(flat) - len(want) + 1) if all(_forms(a) & _forms(p) for a, (_, p) in zip(want, flat[k:]))), None)
        if k is None:
            continue
        no, end = next((i for i, p in flat[:k] if NOT.fullmatch(p)), None), flat[k + len(want) - 1][0] + 1
        if no is None:
            return text
        whole = " ".join(words[no:end]).strip("\"'“”‘’()")
        return None if end - no > 3 else whole.upper() if text.isupper() else whole
    return None if any(map(NOT.fullmatch, _parts(line))) else text


def clean(visual, line):
    """The visual with only what may be shown in this sentence, or None. Words and numbers must be ones she says: that is for what
    the studio picks, what the user types in the editor is shown as it is."""
    kind = str(visual.get("kind")).strip().lower() if isinstance(visual, dict) else ""
    if kind not in KINDS:
        return None
    word, line = str(visual.get("word") or "").strip(), str(line or "")
    if len(word.split()) != 1 or not any(_said(word, w) for w in line.split()):
        return None
    if kind in ("icon", "picture", "words") and not _whole(word, line):
        return None
    out = {"kind": kind, "word": word, "where": visual["where"] if visual.get("where") in ("float", "surface") else "auto"}
    if kind in ("icon", "picture"):
        subject = visual.get("subject")
        if not isinstance(subject, str) or not _subject_ok(subject, line):
            return None
        out["subject"] = " ".join(subject.split())
    elif kind == "words":
        text = visual.get("text")
        if not isinstance(text, str) or len(text.split()) > 3 or not _whole(text, line):
            return None
        out["text"] = " ".join(text.split())
        if visual.get("cross") is not True:           # (a red X over them is a no already)
            out["text"] = _with_its_no(out["text"], line)
            if not out["text"]:
                return None
    elif kind == "number":
        out["value"] = _number(visual.get("value"), spoken_numbers(line))
        if out["value"] is None:
            return None
        if out["value"] in _counted(line):            # "One... two... three... tap": a big "1" says nothing, it counts along or goes
            return aloud(line)
        import act                                    # "Number 2: ... Always one": only the entry's own number, never the 1
        entry = act.ENTRY_RX.match(line)
        if entry and out["value"] not in spoken_numbers(entry.group(1) or entry.group(2)):
            return None
        unit = str(visual.get("unit") or "").strip()
        if unit and _unit_ok(unit, out["value"], line):             # a wrong unit is a wrong fact
            out["unit"] = unit
        if visual.get("count") is True and not _a_year(word, out["value"], line):
            out["count"] = True
    else:
        bars = _bars(visual, line)
        if not bars:
            return None
        out.update(bars)
    if visual.get("side") in ("left", "right"):
        out["side"] = visual["side"]
    if visual.get("cross") is True:
        out["cross"] = True
    if FILE.fullmatch(str(visual.get("file"))):
        out["file"] = visual["file"]
    return out


SYSTEM = f"""You pick what pops up beside the speaker of a short vertical video, sentence by sentence. Nothing is the normal
answer: most sentences need nothing. Pick something only when seeing it makes that sentence clearer, at most {MAX_PICTURES} in all.
The kinds:
- "icon": one simple thing. "subject" = what is drawn.
- "picture": a scene or a thing with its surroundings. "subject" = what is drawn.
- "number": a number the sentence says. "value" = the number, "unit" = its unit if it has one, "count": true when counting up to it fits.
- "bars": two or more amounts the sentence compares. "bars" = a list of {{"label", "value"}}. When it compares two things without
  saying numbers, leave "value" out and give "relation": "more", "less" or "equal" (the first one against the second).
- "words": the sentence's own strongest words. "text" = at most 3 words copied from it.
Every pick also has "kind" and "word": ONE word copied from the sentence, the moment it appears. "cross": true puts a red X over
it, only when the sentence says it is wrong or not so.
A subject is the real thing the sentence talks about, under the sentence's own word for it, and "word" is that same word. Think of
what it is in this video: a word that only describes another thing, half of a longer word or what something is just compared with
isn't it. Never a symbol for an idea (no arrows, hearts, signs). Is it a part of the title's thing? Then draw that thing with the part.
Rules: write subjects in lower case, a few plain words, something anyone can draw. No real people, brands, characters from games or
films, no letters or numbers in a subject. Never a number the sentence doesn't say. Labels use only words of the sentence.
Reply with JSON only: the sentence numbers as keys, each with its pick as an object. Leave out every sentence that needs nothing.
All of them need nothing = {{}}."""


def _busy(shot):
    events = shot.get("events")
    return any(shot.get(f) for f in BUSY) or isinstance(events, list) and any(
        isinstance(e, dict) and e.get("do") == "hold" for e in events)


SHARE = re.compile(r"\s*(?:%|per\s?cent\b)\s*of\s+(?:(?:the|all|your|our|my)\s+)?([a-z]{3,})")      # "46% of men": men


def _by_code(line):
    """What code alone is sure of in a sentence (the AI is off): two or more shares, a number, a strong word. Or None."""
    text = line.lower()
    said = [(n, text[a:b].split()[-1], a, text[b:]) for n, a, b in _numbers(text)]
    shares = [(n, word, SHARE.match(rest)) for n, word, _, rest in said]
    bars = [{"label": m[1], "value": n} for n, _, m in shares if m and m[1] not in sentence_text.DULL]
    if len(bars) == len(said) and 2 <= len({b["label"] for b in bars}) == len(bars):
        return {"kind": "bars", "bars": bars, "word": said[0][1]}
    for n, word, a, rest in said:
        percent = re.match(r"\s*(?:%|per\s?cent\b)", rest)
        if percent or abs(n) >= 10:                   # "one day", "two of them" is no figure
            unit = "%" if percent else text[a - 1] if a and text[a - 1] in "$€£" else ""
            return {"kind": "number", "value": n, "unit": unit, "word": word}
    strong = [w for w in _parts(line) if len(w) >= 4 and w in sentence_text.POWER]
    return {"kind": "words", "text": strong[-1].upper(), "word": strong[-1]} if strong else None


JOINS = set("""of in on at with from to into onto under over above below behind beside near by through across around against inside
outside between up down out off away and""".split())
CUT = re.compile(r"\b(?:like|for|about|that|which|who|while|is|are)\b")          # what follows isn't what is drawn
HOLDERS = {"cup", "mug", "glass", "jar", "bottle", "bowl", "slice", "pot"}      # "a coffee cup" shows coffee
PRONOUN = re.compile(r"\b(?:they|them|their|theirs|it|its|he|him|his|she|her|hers)\b", re.I)
LIKES = re.compile(r"\b(I|you|we|they|to|don['’]t) (?:really )?like\b", re.I)     # "I like pizza" compares nothing


def _things(subject):
    """What a drawing shows, its main thing first: "a cup of coffee" -> cup, coffee; "a cat hunting" -> cat, hunting."""
    ws, out = PW.words(CUT.split(subject.lower(), maxsplit=1)[0]), []
    for w, then in zip(ws, [*ws[1:], "of"]):
        if w in JOINS or then not in JOINS and not ((then.endswith("ing") or then in HOLDERS) and w not in PW.DESCRIBING):
            continue
        if not out or w in PW.MATERIALS or w not in PW.DESCRIBING and not PW.not_a_thing(PW.singular(w)):     # ("at night")
            out.append(w)
    return out


def _compared(line, name):
    """The line, which says `name`, only compares something with it."""
    import visual_plan
    return visual_plan.is_metaphor(LIKES.sub(r"\1 love", line), _cue(name, line))


def _about(visual, line, title, auto):
    """A picked drawing, with the word that names it as its cue; None when it can't be shown. auto: nobody chose this line, so also
    None when the sentence isn't about it: nothing drawn is said there, or only as a comparison, and it isn't the title's thing
    with "they" or "it" in the sentence."""
    if visual["kind"] == "words" and not _said(visual["word"], visual["text"]):       # (they came on another word)
        visual["word"] = _cue(_parts(visual["text"])[0], line)
    if visual["kind"] not in ("icon", "picture"):
        return visual
    import visual_plan
    subject = visual["subject"]
    if PRIVATE.search(subject) or visual_plan.wrong_sense(subject, f"{title} {line}"):
        return None
    things = _things(subject)
    said = [w for w in things if _whole(w, line)]
    shown = [w for w in said if not _compared(line, w)]
    if auto and not shown and (said or not PRONOUN.search(line) or not any(_said(w, title) for w in things)):
        return None
    if shown and not any(_said(visual["word"], w) for w in shown):
        visual["word"] = _cue(shown[0], line)
    return visual


def _cue(name, line):
    """The word of the line that says `name`, as it's written there."""
    return next(p for w in line.split() for p in re.findall(r"[^\W_]+(?:['’][^\W_]+)*", w) if _said(name, p))


TOPIC = """You read the title of a short video. Name the ONE thing in it that a picture book could show, so that people know what the
video is about with the sound off. Reply with JSON only:
{"thing": the title's own words for it, all of them ("dog hair", not "hair"), "picture": how it is drawn, 2 to 8 plain lower-case
words, "kind": what the thing is: "object", "animal", "plant", "food", "vehicle", "building", "planet", "person", "body part",
"clothing", "room", "weather", "feeling" or "idea"}
"picture" shows that one thing alone and uses its name, so that nobody takes it for something else: "violins" is drawn as "a wooden
violin with its bow". A thing without a clear shape of its own is drawn with what it comes from: "dog hair" as "a fluffy dog losing
its hair". No people, no brands, no letters or numbers in it.
"thing" is "" when the title names nothing you could touch or see from afar."""
TOPIC_KINDS = ("object", "animal", "plant", "food", "vehicle", "building", "planet")
PRIVATE = re.compile(r"\b(?:breasts?|boobs?|bosoms?|busts?|cleavage|nipples?|bras?|panties|underwear|lingerie|thongs?|butts?|buttocks|bums?|"
                     r"crotch|groin|testicles?|genital\w*)\b", re.I)          # talked about, never drawn
EARLY = 3                    # sentences: the title's thing is seen by then


def topic_of(title, ollama):
    """(the title's word for the one thing it's about, how that is drawn), or None: no such thing, or none we may show."""
    got = llm.chat_json(ollama["url"], ollama["model"], TOPIC, f"Title: {title}", 0.1, max_tokens=100)
    thing, picture = (str(got.get(k) or "").strip() for k in ("thing", "picture"))
    core = [w for w in PW.core_words(thing) if w not in SMALL and not w[0].isdigit()]
    if got.get("kind") not in TOPIC_KINDS or not core or not _said(" ".join(core), title) or PW.not_a_thing(" ".join(core)) \
            or core[-1] in ("room", "place", "world"):
        return None
    words = title.split()
    line = title if any(w[:1].islower() and len(w) > 3 for w in words) else title.lower()      # (Every Word Has A Capital: no names in it)
    plain = f"{'an' if re.match(r"[aeiou](?!u|ni|se)", core[0]) else 'a'} {' '.join(core)}"
    people = lambda s: set(_parts(s)) & catalog.PERSON_WORDS                 # noqa: E731
    fine = lambda s: _subject_ok(s, line) and not PRIVATE.search(s)          # noqa: E731
    if not fine(plain) or any(re.search(r"\w[A-Z]", w) for w in words if _said(core[-1], w)):       # iPhone
        return None
    good = len(picture.split()) <= 10 and any(_said(w, picture) for w in core) and not people(picture) and not spoken_numbers(picture)
    return core[-1], picture.lower() if good and fine(picture.lower()) else plain


def _has_own(line, before):
    """The line has a number, a comparison or an amount a prop shows (act.py; before = the line before it): that is what's to see."""
    import act
    return bool((_by_code(line) or {}).get("kind") in ("number", "bars") or act.says_other("balance_scale", "", line)
                or act._gauge(line, before) or act._thermometer(line) or act._globe(line))


def topic(shots, title="", ollama=None, log=print, skip=()):
    """{first shot: picture} of the thing the title is about, on the first sentence after the opening that names it: with the sound off
    you see what the video is about. Named there too late or not at all, the opening one has it as well: beside her, seen as far as
    the title card leaves time. Shown already (a cutaway...), nothing to draw, the AI off: {}. Never on a line with something of its
    own to see (_has_own). skip: shots that show something else."""
    if not title or not shots:
        return {}
    import direct_story
    try:
        found = topic_of(title, ollama or S.load_settings()["ollama"])
    except Exception as exc:
        log(f"  [pictures] the title's thing wasn't looked for ({exc.__class__.__name__})")
        return {}
    if not found:
        log("  [pictures] the title names no thing to show")
        return {}
    name, subject = found
    seen = [x for s in shots for x in (s.get("cutaway"), (s.get("show") or {}).get("who"), *(e.get("who") for e in s.get("events") or []))]
    if any(x and direct_story.named_in(name, str(x).replace("_", " ")) for x in seen):
        return {}
    screen, at, said = phone.screen_of(shots), [], lines(shots)
    for n, (a, b, text) in enumerate(said):
        if _whole(name, text) and not (any(screen[a:b]) or any(map(_busy, shots[a:b])) or shots[a].get("visual") or a in skip) \
                and not _compared(text, name) and _subject_ok(subject, text) and not _has_own(text, said[n - 1][2] if n else ""):
            at.append((n, a, text))
    later = [x for x in at if x[0]][:1]
    if not later or later[0][0] >= EARLY:
        later = at[:1] + later if at and not at[0][0] else later
    out = {a: {"kind": "picture" if len(subject.split()) > 4 else "icon", "word": _cue(name, text),
               "where": "auto" if n else "float", "subject": subject} for n, a, text in later}      # (the opening keeps its close-up)
    log(f"  [pictures] the video is about {subject}: " + (f"seen in shot {', '.join(str(a + 1) for a in out)}" if out else "no free sentence names it"))
    return out


def choose(shots, title="", ollama=None, log=print, captions=None, auto=False):
    """{first shot: visual} the AI picks for the sentences without one; when it's off what code can tell (_by_code), and the log
    says so. captions = the video's own: only with Big sentence text may the first sentence have one, the title sits there
    otherwise. auto = the studio shows them by itself, no person asked for them: _about looks closer."""
    said = lines(shots)
    if not said:
        return {}
    off, first = "", shots[said[0][0]].get("visual") or {}
    more = f"""

The video is about {first["subject"]}, and only the first sentence names it. In sentence 2, 3 or 4, whichever tells the most about it,
draw it again with the part or the detail that sentence names: "kind": "picture", "subject": "{first["subject"]} with ...", "word": that
part or detail, a word of the sentence. None of them names one: leave it out.""" if first.get("subject") and not any(
        s.get("visual") for s in shots[said[0][1]:]) else ""
    try:
        o = ollama or S.load_settings()["ollama"]
        got = llm.chat_json(o["url"], o["model"], SYSTEM, f"Video title: {title}\n\n"
                            + "\n".join(f"{n}. {text}" for n, (_, _, text) in enumerate(said, 1)) + more, 0.4)
    except Exception as exc:
        off = exc.__class__.__name__
        got = {str(n): _by_code(text) for n, (_, _, text) in enumerate(said, 1)}
    tidy = lambda d: {str(k).strip(" ."): v for k, v in d.items()} if isinstance(d, dict) else {}      # noqa: E731
    got, out, screen = tidy(got), {}, phone.screen_of(shots)
    if not any(k.isdigit() for k in got):             # {"picks": {"1": ...}}
        got = next((tidy(v) for v in got.values() if isinstance(v, dict)), {})
    have = {n for n, (a, _, _) in enumerate(said) if shots[a].get("visual")}
    for n, (a, b, text) in enumerate(said):
        if n in have or len(have) >= MAX_PICTURES or n == 0 and not sentence_text.is_on(captions) \
                or any(two <= have for two in ({n - 2, n - 1}, {n - 1, n + 1}, {n + 1, n + 2})) or any(screen[a:b]) or any(map(_busy, shots[a:b])):
            continue
        visual = aloud(text) or clean(got.get(str(n + 1)), text)
        visual = visual and _about(visual, text, title, auto)
        if visual:
            visual.pop("file", None)                  # never a path the model made up
            out[a] = visual
            have.add(n)
    if off:
        log(f"  [pictures] the AI didn't answer ({off}): " + ("only numbers, bars and strong words were looked for" if out
                                                             else "no number, bars or strong word found to show either"))
    elif not out:
        log("  [pictures] answered, 0 usable: no sentence got a new picture")
    return out


def _word_at(word, shots):
    """(shot, seconds into it) where the word is first said, or None. Translated: as far into the beat as in the English."""
    for k, s in enumerate(shots):
        src, words = str(s.get("line_src") or s.get("line") or "").split(), str(s.get("line") or "").split()
        hit = next((i for i, w in enumerate(src) if _said(word, w)), None)
        if hit is None:
            continue
        return k, _time_of(hit, s)
    return None


def _time_of(word, shot):
    """Seconds into the shot at which its English line's word number `word` is said."""
    src, words, at = str(shot.get("line_src") or shot.get("line") or "").split(), str(shot.get("line") or "").split(), 0.0
    if words:
        i, weights = word * len(words) // len(src), [len(w) + 2 for w in words]
        times = sentence_text.word_times(shot, len(words))
        at = times[i] if times else float(shot.get("talk") or 0) * sum(weights[:i]) / sum(weights)
    return float(shot.get("lead") or 0) + at


def _counts_at(beats):
    """[(seconds into the sentence, number)] of somebody counting out loud over its beats; [] = she doesn't (any more)."""
    where, t = [], 0.0
    for s in beats:
        where += [(s, i, t) for i in range(len(str(s.get("line_src") or s.get("line") or "").split()))]
        t += float(s.get("duration", 2.0))
    run = _count_words(" ".join(str(s.get("line_src") or s.get("line") or "") for s in beats))
    return [(where[w][2] + _time_of(where[w][1], where[w][0]), n) for w, n in run]


# a place's own board or screen, by the prop's kind (TVs: later). A blackboard only counts in a classroom: made shops have theirs
# full of prices. A monitor only at the Desk (part 5): old home / office videos keep their pictures where they were
SURFACES = {"base_board_": "chalk", "base_whiteboard_": "marker", "st_whiteboard_stand": "marker", "st_projector_screen": "screen",
            "st_stage_screen": "screen", "st_monitor": "screen"}
CLASSROOMS = ("ready:r_classroom", "base:classroom")
DESK_PLACES = ("ready:r_desk_corner",)
TALKING = ("waist", "medium", "closeup", "wide")         # the default cameras: these make way for the board
DESK_CAMS = ("desk_front", "desk_close")                # seated at the Desk: the monitor beside her is the board
# she isn't standing there talking: filmed as it is
BUSY_BODY = {"walk_to", "run_to", "sneak_to", "trip", "fall", "float", "float_up", "land", "sit", "lie_down", "kneel", "kneel_place",
             "squat", "hug", "hug_you", "kiss"}


def surface_of(recipe):
    """The biggest board or screen of a place that faces the room: {pos: the middle of what's free of its face, rot, w, h (metres),
    under: from where to where it goes on behind a curtain, style: chalk / marker / screen, hide: [the prop's kind, its parts that are drawn on the face]}, or None."""
    best = None
    for p in (recipe or {}).get("props") or []:
        kind, rot, k = str(p.get("kind")), float(p.get("rot") or 0), float(p.get("scale") or 1)
        style = next((v for name, v in SURFACES.items() if kind.startswith(name)), None)
        parts = ((recipe.get("custom_props") or {}).get(kind) or {}).get("parts") or []
        flat = [q for q in parts if q.get("shape") == "box" and not any(q.get("rot") or ())]
        if p.get("dressed") or not style or not flat or math.cos(rot) < 0.8 or style == "chalk" and recipe.get("theme") not in CLASSROOMS \
                or kind.startswith("st_monitor") and recipe.get("theme") not in DESK_PLACES:
            continue
        area = lambda q: q["size"][0] * q["size"][2]                                             # noqa: E731
        front = lambda q: q["pos"][1] - max(0.01, q["size"][1] / 2)       # as blender_sets.p_custom builds it   # noqa: E731
        face = min((q for q in flat if area(q) > 0.7 * max(map(area, flat))), key=front)         # in front of its frame
        x, _, z = face["pos"]
        drawn = [n for n, q in enumerate(parts) if front(q) < front(face) and abs(q["pos"][0] - x) < face["size"][0] / 2
                 and abs(q["pos"][2] - z) < face["size"][2] / 2]
        at = {"pos": [p["pos"][0], p["pos"][1]], "rot": rot}
        out = {"pos": [round(v, 4) for v in (*blender_visuals.out_of(at, x * k, -front(face) * k), float(p.get("z") or 0) + z * k)],
               "rot": rot, "w": round(face["size"][0] * k, 3), "h": round(face["size"][2] * k, 3), "style": style, "hide": [kind, drawn]}
        left, right, top = -out["w"] / 2, out["w"] / 2, out["pos"][2] + out["h"] / 2
        for a, b, near, _, low, high in blender_visuals.solids(recipe, out):        # a cinema's curtains hang over its sides
            if near < 0.4 and min(high, top) - max(low, top - out["h"]) > 0.6 * out["h"]:
                left, right = max(left, b) if a <= left < b < 0 else left, min(right, a) if 0 < a < right <= b else right
        out["pos"][:2] = [round(v, 4) for v in blender_visuals.out_of(out, (left + right) / 2, 0)]
        out["under"] = [round(v - (left + right) / 2, 3) for v in (-out["w"] / 2, out["w"] / 2)]        # (its real sides)
        out["w"] = round(right - left, 3)
        if not best or out["w"] * out["h"] > best["w"] * best["h"]:
            best = out
    return best


def _acts(shot):
    return {shot.get("action") or "idle", *(a.get("anim") for a in shot.get("actions") or [] if isinstance(a, dict))}


def _on_camera(shot):
    """May the camera of this shot turn to the board? Not a camera chosen on purpose, two people, a walk, a fall or a seat -
    except her chair at the Desk."""
    if shot.get("seat") == "desk":
        return shot.get("camera") in TALKING + DESK_CAMS and not shot.get("cutaway") and not any(
            e.get("cutaway") for e in shot.get("events") or [])
    return shot.get("camera", "medium") in TALKING and not any(shot.get(f) for f in (
        "both", "pair", "stroll", "seat", "hug", "kiss", "cutaway", "to")) and not _acts(shot) & BUSY_BODY \
        and not any(e.get("cutaway") or e.get("do") == "trip" for e in shot.get("events") or [])


def surfaces(ep, recipe_of, log=print, title=(0, 0)):
    """{first shot: surface} of the sentences whose picture goes on their place's board or screen. recipe_of(set id) = the place as
    the render builds it."""
    shots, out = ep["shots"], {}
    for a, b, _ in lines(shots):
        visual, places = shots[a].get("visual"), {s.get("set") or ep.get("set", "cafe") for s in shots[a:b] if not s.get("cutaway")}
        # seen to the end once it has come: one beat that turns away from the board, and it floats
        seen = [s for s in (shots[a + k] for k, *_ in _shown(visual, shots, a, b, title)) if not any(
            e.get("cutaway") for e in s.get("events") or [])] if visual else []
        if not seen or visual.get("where") == "float" or len(places) != 1 or not all(map(_on_camera, seen)):
            continue
        try:
            surface = surface_of(recipe_of(places.pop()))
        except (SystemExit, Exception) as exc:
            log(f"[pictures] shot {a + 1}: its place can't be looked at ({exc.__class__.__name__}), so it floats")
            continue
        if surface and (surface["hide"][0].startswith("st_monitor") or not any(s.get("seat") == "desk" for s in seen)):
            out[a] = surface                         # (at a desk only a monitor is beside her)
    return out


def film(shots):
    """The shots of a sentence with a picture on a board: the camera shows board and speaker, and she points at it as the picture
    comes. After two such sentences a close-up, her face was small for a while - unless there is something to see in that one."""
    import direct_story
    run, held = 0, set()
    for a, b, _ in lines(shots):
        beats = shots[a:b]
        for e in (e for s in beats for e in s.get("events") or []):
            (held.add if e.get("do") == "hold" else held.discard)(e.get("who"))
        full = held or any(_busy(s) or s.get("events") or s.get("fire") or s.get("big") or direct_story._special_cam(s) for s in beats)
        surface = next((s["visual_on"]["surface"] for s in beats if (s.get("visual_on") or {}).get("surface")), None)
        for s in filter(_on_camera, beats):
            if s.get("seat") == "desk":              # seated: the line cuts to the monitor alone, she's a voice-over
                on = s.get("visual_on") or {}
                if on.get("surface"):                # from its word on: the beats before stay on her, and so does this one
                    late = on["pop"] and on["t0"] >= MONITOR_AFTER       # up to it (blender_build.cam_spans cuts there)
                    s.update(monitor=True, **({} if late else {"camera": "screen", "move": "static"}),
                             **({"aside": True} if run % 2 else {}))     # (aside: a step further back)
                continue
            if surface:
                s.update(camera="screen", move="static")
                s.pop("talk_to", None)               # turned to a guest, we'd see the back of her head
                if run % 2:                          # every second one in a row is framed another way (blender_build)
                    s["aside"] = True
            elif run > 1 and not full and not beats[0].get("visual") and not _acts(s) & set(direct_story.ROOMY):
                s["camera"] = "closeup"
        for s in beats if surface else []:
            if s.get("visual_on", {}).get("pop") and s["camera"] == "screen" and not s.get("monitor") and s.get("speaker") in (None, "", "main") \
                    and _acts(s) == {"idle"}:
                x, y, z = surface["pos"]
                low = z - surface["h"] / 2           # beside a low one her arm would lie over the picture: to its foot
                s.update(action="point", at=[x, y, z if low > blender_visuals.HEAD else round(low - 0.8, 4)])
        run = run + 1 if surface else 0


def stand_by(ep, shots):
    """The place (ep["set_recipe"]) made ready for the pictures on its board: wiped when any of `shots`, all of the video's in that
    place, has one; and the episode starts beside it, unless a mark was chosen or she walks."""
    on = lambda ss: next((s["visual_on"]["surface"] for s in ss if (s.get("visual_on") or {}).get("surface")), None)      # noqa: E731
    recipe, surface = ep.get("set_recipe"), on(shots)
    if not surface or not recipe:
        return
    kind, drawn = surface["hide"]
    d = recipe["custom_props"][kind]
    recipe["custom_props"][kind] = {**d, "parts": [q for n, q in enumerate(d["parts"]) if n not in drawn]}
    if on(ep["shots"]) and ep.get("start") in (None, "", "center", "front") and not any(
            s.get("to") or s.get("stroll") or _acts(s) & {"walk_to", "run_to", "sneak_to"} for s in ep["shots"]):
        point = blender_visuals.stand(recipe, surface)
        if point:
            recipe["marks"] = {**recipe["marks"], "visual": point}
            ep["start"] = "visual"


def _shown(visual, shots, a, b, title=(0, 0)):
    """[(beat, from, to, pops in there?)] of the beats of its sentence (shots[a:b]) a visual is seen in: from its word to the end,
    not over a cutaway. It waits for the title card (title = its seconds in the video); under a phone screen it isn't shown."""
    beats = shots[a:b]
    counts = _counts_at(beats) if visual.get("aloud") else []
    hit = (0, next((t for t, n in counts if n in spoken_numbers(visual.get("word"))), counts[0][0])) if counts else _word_at(visual.get("word"), beats)
    if not hit:                                       # (a count: seconds into the sentence, "No one knows. One, two, three!")
        return []
    ends = [0.0]
    for s in beats:
        ends.append(ends[-1] + float(s.get("duration", 2.0)))
    start, left = ends[hit[0]] + hit[1], MIN_SHOWN
    seen, out = [k for k, s in enumerate(beats) if not s.get("cutaway")], []
    for k in reversed(seen):                          # the latest start that leaves MIN_SHOWN, cutaways not counted
        latest = max(ends[k], ends[k + 1] - max(left, FRAME))
        left -= ends[k + 1] - latest
        if left < 1e-6:                               # a rounding crumb would pull it into the beat before
            break
    start = min(start, latest) if seen else start
    t0, t1 = (t - sum(float(s.get("duration", 2.0)) for s in shots[:a]) for t in title)
    if start < t1 and t0 < ends[-1]:
        start = t1
        if sum(max(0, ends[k + 1] - max(start, ends[k])) for k in seen) < MIN_SHOWN - 1e-6:
            return []
    for k in seen:
        if ends[k + 1] - max(start, ends[k]) > (0 if out else FRAME - 1e-6):
            out.append((k, round(max(0.0, start - ends[k]), 3), round(ends[k + 1] - ends[k], 3), not out))
    screen = phone.screen_of(shots)
    return [] if any(screen[a + k] for k, *_ in out) else out


def set_times(shots, on={}, title=(0, 0), log=print):
    """Writes visual_on on every shot a visual is seen in. on: surfaces()."""
    for s in shots:
        s.pop("visual_on", None)
    for a, b, text in lines(shots):
        visual = shots[a].get("visual")
        if visual and visual.get("kind") == "number" and "aloud" not in visual and visual.get("value") in _counted(text):
            visual = {**visual, **{k: v for k, v in (aloud(text) or {}).items() if k != "where"}}       # (videos from before it counted along; False = set by hand)
        counts = _counts_at(shots[a:b]) if visual and visual.get("aloud") else []
        if visual and visual.get("aloud") and not counts:           # the line was changed: she counts nothing now
            log(f"[pictures] shot {a + 1}: nobody counts in it any more, so its number isn't shown")
            continue
        seen = _shown(visual, shots, a, b, title) if visual else []
        if counts and seen:                                          # (drawn in the room the longest number needs)
            start = sum(float(s.get("duration", 2.0)) for s in shots[a:a + seen[0][0]]) + seen[0][1]
            visual = {**visual, "value": max((n for _, n in counts), key=lambda n: (len(str(n)), -str(n).count("1"))), "at": [[round(t - start, 3), n] for t, n in counts]}
        if visual and not seen:
            log(f"[pictures] shot {a + 1}: its picture isn't shown (the title, a phone screen or a cutaway is over it)")
        for k, t0, t1, pop in seen:
            shots[a + k]["visual_on"] = {**visual, **({"place": "surface", "surface": on[a]} if a in on else {"place": "float"}),
                                         "t0": t0, "t1": t1, "pop": pop}


def texts(visual):
    """What a visual has in words, for the translation: its text, its bars' labels, its unit (not a sign like %)."""
    if not isinstance(visual, dict):
        return []
    bars = visual.get("bars") if isinstance(visual.get("bars"), list) else []
    found = {"words": [visual.get("text")], "number": [visual.get("unit")],
             "bars": [b.get("label") for b in bars if isinstance(b, dict)]}.get(str(visual.get("kind")), [])
    return [t for t in found if isinstance(t, str) and t[:1].isalnum() and re.search(r"[^\W\d_]", t)
            and not (visual["kind"] == "number" and t.lower() in ("percent", "per cent"))]          # (drawn as %)


def translated(visual, into, line):
    """The visual with its words out of into {english: translated}, line = its translated sentence. What has no translation is
    left out: the unit, or all of it (None)."""
    new = {t: (into.get(t) or "").strip() for t in texts(visual)}
    new = {t: x for t, x in new.items() if x and (x.lower() != t.lower() or _said(x, line))}       # (km is km)
    if visual.get("kind") == "number":
        return {k: new.get(v, v) if k == "unit" else v for k, v in visual.items()
                if k != "unit" or v in new or v not in texts(visual)}
    if any(t not in new for t in texts(visual)):
        return None
    if visual.get("kind") == "words":
        return {**visual, "text": new.get(visual.get("text"), visual.get("text"))}
    if visual.get("kind") == "bars":
        return {**visual, "bars": [{**b, "label": new.get(b.get("label"), b.get("label"))} for b in visual["bars"]
                                    if isinstance(b, dict)]}
    return visual


# this process = one render (or one job): seconds spent drawing, ComfyUI's failures in a row, why it stopped
MAKING = {"secs": 0.0, "failed": 0, "off": ""}
MAX_SECONDS, MAX_FAILED = 600, 2
SHAPES = {"icon": (1, 1), "picture": (4, 3)}             # width : height beside her
ICON_PX, SMALL_PX = 256, 128             # a cut-out's longest side; what the last question of the check is shown
LOOKS = {      # what is drawn, in which look: it's seen about 60-100 pixels wide
    # (faceted like "art", a small thing became a gem or a traffic cone)
    "icon": "{x}, one single object with the details that make it easy to recognise, seen from a three-quarter angle, flat "
            "cartoon from a 1990s video game, big simple shapes, few flat strong colors, thick dark outline, the whole object "
            "fully visible and centered with space around it, isolated on a solid flat pure magenta background, no shadow, no "
            "floor, nothing else in the picture",
    "art": "{x}, with the details that make it easy to recognise, low poly illustration from a 1990s video game, chunky faceted "
           "shapes, flat strong colors, one clear subject large in the middle, simple scenery in one calm color that fills the "
           "picture to every edge",
    "marker": "{x}, bold line art, thick black felt-tip lines with a few red lines on plain white, large and filling the "
              "picture, only the lines",
    "chalk": "{x}, bold line art, thick white and yellow chalk lines on a plain dark green blackboard that fills the picture, "
             "large, only the lines",
}
EXTRA, TINY, PHOTO = "it has limbs or heads too many", "it can't be read small", "it looks like a photo"
RUDE = "it looks like something rude"                    # a nose did
STRAY, CLASH = "something in it belongs somewhere else", "it doesn't suit the sentence"
KNOWN = "it looks like a real person, a brand or a known character"
NAMED = "what it should show is a real person, a brand or a known character"
# as wall_pictures.FIXES: what the second drawing is asked for, never the flaw itself
FIXES = {**WP.FIXES, EXTRA: "a simple natural body seen from the side", TINY: "one big bold shape, strong contrast",
         PHOTO: "a simple flat cartoon drawing", STRAY: "only {x} on an empty background",
         RUDE: "seen from above at an angle", KNOWN: "a new design of its own in unusual colors"}
BODY = re.compile(r"\b(nose|nostril|tongue|finger|thumb|toe|ear|mouth|lip|chin|throat|neck|elbow|knee|arm|hand|leg|foot|"
                  r"body)(s|es)?\b", re.I)
ON_A_FACE = "big on a smiling face seen from the side"   # for a body part that looks rude on its own
CROWD = re.compile(WP.SEVERAL.pattern + r"|\b(crowd|people|audience|team|family|army|herd|flock|\w+[^\Wsui]s|"
                                        r"skis|taxis|kiwis|bikinis|menus|emus|tutus|gurus)\b", re.I)      # (not bus, cactus, iris)
# how a model says there is nothing: at least one of NONE, else only FILLER. "NO" in capitals or quotes is what it read
NONE = {"none", "no", "not", "nothing", "empty", "blank", "isn't", "aren't"}
FILLER = {"a", "an", "the", "any", "there", "is", "are", "in", "it", "this", "picture", "image", "drawing", "visible", "seen",
          "found", "present", "else", "text", "writing", "words", "word", "letters", "letter", "stray", "elements", "things", "unrelated", "of"}
NO_READ = re.compile(r"""^\W*NO\W*$|[a-z].*\bNO\b|\bNO\b.*[a-z]|["'“‘][Nn][Oo]["'”’]""")


def _nothing(answer, read=False):
    """Does the model's answer say there is none? None (null) is an answer too, any other type is half of one.
    read = the answer is what it read in the picture: a NO may stand there."""
    if answer is not None and not isinstance(answer, str):
        raise ValueError("half an answer")
    words = set(_parts(re.sub(r"\bn\s*/\s*a\b", "none", answer or "", flags=re.I)))
    return not words or bool(words & NONE) and words <= NONE | FILLER and not (read and NO_READ.search(answer))

# model3d._same asks about a model of one thing and lets a close relative pass: a gem for a pill, a cat sitting for one asleep
SAME = """A drawing was ordered. Someone who wasn't told what was ordered said what they see in it. Is it a drawing of what was
ordered? The order is only the words in it: a plain cartoon of the thing is fine, never ask for more than the words say. Style,
colours, a face on it, loose lines, small things added to it and the scenery around it never matter. "same": the same thing,
another word for it, a broader or narrower word. "different": another thing, even one of a similar shape (a ball for an apple, a
hill for a pyramid), only a bare shape (a sphere, a circle), or something the order's own words ask for is missing (what it does, a part it has). Reply
with JSON only, in this order: {"ordered": "the order, copied", "seen": "the main thing seen", "missing": "which of the order's own
words isn't seen (empty if none)", "verdict": "same" or "different"}"""

# words of the order a cartoon may leave out (SAME says so too, the model refuses over them all the same)
MINOR = {"old", "ancient", "new", "big", "large", "huge", "giant", "small", "little", "tiny", "long", "tall", "round", "snowy",
         "dusty", "sandy"}

def _only_looks(missing, subject, seen):
    """Is a MINOR word all that's missing, and everything else that was ordered in what was seen?"""
    missing, order = set(_parts(missing)) - FILLER, set(_parts(subject)) - FILLER
    return bool(missing) and all(any(w in (m, m + "y") for w in MINOR & order) for m in missing) \
        and _said(" ".join(order - MINOR), seen)


ADDED = {"with", "in", "on", "at", "near", "beside", "by", "against"}        # what follows these is added to the thing
# ... unless it is what happens to the thing ("a cat asleep", "a house on fire", "a cup in pieces")
STATE = {"asleep", "awake", "open", "opened", "shut", "closed", "broken", "empty", "full", "dead", "alive", "wet", "lit", "fire", "flames",
         "pieces", "half", "ruins", "torn", "bent", "cut", "stuck", "upside", "no", "flat", "blank", "hole", "holes", "crack", "cracks",
         "frozen", "burnt", "rotten"}


def _only_details(subject, shows, seen, line):
    """Was the ordered thing itself drawn, and only something added to it or around it is missing ("a chair with a high back, in a
    library", seen: a wooden chair)? shows = its short name from the first look. Never when the sentence says what's missing: that
    part was ordered for it (choose), but "the library chair" is still about the chair. The model calls all of these "different"."""
    shows = re.sub(r"(?i)^.*?\b(?:drawing|picture|image|illustration) of\b", "", shows)
    main, words = _things(subject)[:1], _parts(subject)
    if not main or main[0] in catalog.PERSON_WORDS or main[0] not in words or not _said(main[0], (_things(shows) or [""])[0]) or not _said(main[0], seen):
        return False
    at, missing, added = words.index(main[0]), False, False
    for n, w in enumerate(words):
        added = n > at and (w in ADDED or added and (w not in JOINS or w == "and"))
        if w in ADDED or w == "and" and added or w in FILLER or _said(w, seen):
            continue
        looks = n < at and w in PW.DESCRIBING | PW.MATERIALS | {"silicon", "ceramic"}
        if not (added or looks) or w in STATE or w in SMALL or len(w) > 4 and w.endswith(("ing", "ed")) and w not in PW.DESCRIBING:
            return False
        if _said(w, line) and not (w in MINOR if looks else re.search(rf"(?i)\b{w} {main[0]}", line)):
            return False
        if looks and w in PW.COLOURS and PW.COLOURS & set(_parts(seen)):         # a blue ball for a red one
            return False
        missing = True
    return missing


WHOSE = """Someone orders a drawing. Does the order name a real person (dead or alive), a company or its product, or a character from a
film, game, comic or show? Ordinary things, animals, jobs, places, planets, gods, fairy-tale figures, Santa Claus and kinds of people
(a pirate, a roman emperor) are none of those, even when a company is called the same (an apple, a jaguar, a shell). Reply with JSON
only, in this order: {"names": "the name in it, copied (empty if none)", "what": "person", "brand", "character" or "none"}"""


def _size(shape, most=768 * 1024):
    """(width, height) in pixels for a place of this shape: its ratio within 5 %, sides a multiple of 64."""
    ratio, sides = shape[0] / shape[1], range(256, 2049, 64)
    return min(((w, h) for w in sides for h in sides if w * h <= most),
               key=lambda s: (max(0.05, abs(s[0] / s[1] / ratio - 1)), -s[0] * s[1]))


def _png(pic, px=None):
    """The picture as the check sees it, base64: a cut-out on plain grey (see-through came out black), px = made small."""
    small = f",scale={px}:{px}:force_original_aspect_ratio=decrease:flags=area" if px else ""
    flat = f"split[a][b];[a]drawbox=c=0x9098a0:t=fill:replace=1[g];[g][b]overlay=format=rgb,format=rgb24{small}"
    return base64.b64encode(subprocess.run(
        ["ffmpeg", "-nostdin", "-loglevel", "error", "-i", str(pic), "-vf", f"format=rgba,{flat}", "-f", "image2pipe",
         "-c:v", "png", "-"], capture_output=True, check=True).stdout).decode("ascii")


def _check(pic, subject, line, ollama):
    """(what's wrong with a drawing, what the picture model saw). "" = use it, None = the answer was no use. Raises OSError
    when nobody answers. As wall_pictures.check: first blind, then a small look at it beside its sentence, then the text
    model compares what was seen with the subject."""
    with llm.limit(WP.CHECK_SECONDS):
        look = lambda system, ask, px=None: llm.chat_json(      # noqa: E731
            ollama["url"], ollama.get("vision_model") or ollama["model"], system, ask, 0.1, images=[_png(pic, px)])

        def whose(what):
            said = llm.chat_json(ollama["url"], ollama["model"], WHOSE, f"Ordered: {what}", 0.1)
            got = str(said.get("what") or "").strip().lower()
            if got and got not in ("person", "brand", "character") and said.get("names") == "":
                return "none"                             # ("animal" for an elephant, "planet" for the moon)
            if got not in ("person", "brand", "character", "none"):
                raise ValueError("half an answer")
            return got

        try:
            seen = look('Describe one drawing from a cartoon game. Reply with JSON only: {"shows": "what it shows, 3-12 '
                        'words", "copies": how many times the same thing is repeated in it (1 = it is there once), '
                        '"writing": "the letters or words in it, copied exactly (empty if none)", "known": "the name of the real '
                        'person, the company or the character from a film, game or comic it shows, only if you know it by a face, '
                        'a costume or a logo in the picture (empty if it is only a thing, a vehicle, an animal, a flag or nobody '
                        'special)", "extra": true only if a '
                        'person or animal in it clearly has too many arms, legs or heads, "broken": true only if the shapes '
                        'are melted or garbled so you can\'t tell what they are, "rude": true if its outline could be taken '
                        'for genitals, so that people would laugh}', "What is in this picture?")
            shows, copies = str(seen.get("shows") or "").strip(), int(seen["copies"])
            if not shows or not all(isinstance(seen.get(k), bool) for k in ("extra", "broken", "rude")):
                raise ValueError("half an answer")
            if copies > 1 and not CROWD.search(subject):
                return WP.TWICE, f"{shows} (x{copies})"
            if not _nothing(seen["writing"], read=True):
                return WP.LETTERS, f"{shows} with the words '{str(seen['writing'])[:40]}'"
            named = set(_parts(seen["known"])) - set(_parts(subject))        # (a rubber duck is called "Rubber Duck")
            if _known(shows) or named and not _nothing(seen["known"]) and whose(seen["known"]) != "none":
                return KNOWN, f"{shows} ({seen['known']})"
            if seen["rude"]:
                return RUDE, shows
            if seen["broken"] or seen["extra"]:
                return WP.MELTED if seen["broken"] else EXTRA, shows
            small = look('You look at a tiny drawing that pops up for a second beside the speaker of a cartoon video. Reply '
                         'with JSON only: {"readable": true if you can tell at this size what it is, "photo": true only if it '
                         'is a real photograph and not a drawing, "stray": "a thing in it that has nothing to do with the '
                         'sentence (empty if there is none)", "sentence": "fits" or "clashes" (it shows something the sentence '
                         'isn\'t about)}', f"The speaker says: {line}", SMALL_PX)
            if not isinstance(small.get("readable"), bool) or not isinstance(small.get("photo"), bool) \
                    or small.get("sentence") not in ("fits", "clashes"):
                raise ValueError("half an answer")
            stray = not _nothing(small["stray"]) and not all(
                _forms(w) & {"a", "an", "the"}.union(*map(_forms, _parts(subject))) for w in _parts(small["stray"]))
            problem = (PHOTO if small["photo"] else STRAY if stray else CLASH if small["sentence"] != "fits" else "")
            if problem:
                return problem, shows
            # more words: the first look left "snowy" out of a snowy mountain (asked in there, it counted parts as copies)
            more = ('Reply with JSON only: {"shows": "what the drawing shows, its parts, what it is doing and what it looks like, '
                    '10-25 words"}', "What is in this picture?")
            names = [("it shows something else", f"{shows}. {look(*more)['shows']}")]
            if not small["readable"]:        # it says that of clear drawings too: what does it take the small one for?
                names.append((TINY, str(look(*more, SMALL_PX)["shows"])))
            # last: loading the text model takes longest
            for problem, name in names:
                same = llm.chat_json(ollama["url"], ollama["model"], SAME, f"Ordered: {subject}\nSeen: {name}", 0.1)
                verdict = str(same.get("verdict")).strip().lower()
                if verdict not in ("same", "different"):
                    raise ValueError("half an answer")
                if verdict != "same" and not _only_looks(same.get("missing"), subject, name) and not _only_details(subject, shows, name, line):
                    return problem, shows
            if whose(subject) != "none":
                return NAMED, shows
        except OSError:
            raise
        except Exception as exc:                          # an unchecked picture isn't used
            return None, f"nothing ({exc.__class__.__name__})"
    return "", shows


def _index():
    got = json.loads(INDEX.read_text(encoding="utf-8")) if INDEX.exists() else {}
    return {k: v for k, v in got.items() if isinstance(v, dict)} if isinstance(got, dict) else {}


def _keep(key, line_key, entry, log):
    """Notes a picture (under key), or that it was refused for this sentence (under line_key, not when there's a good one)."""
    # shortcut: no lock, processes saving at the same moment lose entries of each other (drawn again); lock it when that shows
    try:
        now = _index()                                    # again: another process may have kept one meanwhile
        if entry.get("file"):
            now.pop(line_key, None)
            S.write_json(INDEX, {**now, key: entry})
        elif not _there(now.get(key, {}).get("file")):
            S.write_json(INDEX, {**now, line_key: entry})
    except (OSError, ValueError) as exc:                  # a broken list is left alone: the pictures in it are the user's
        log(f"[pictures] couldn't save the list of pictures ({exc.__class__.__name__})")


def _there(file):
    """Is it a whole picture? Half a one Blender couldn't show: she'd point at an empty board."""
    if not FILE.fullmatch(str(file)) or not (ROOT / file).is_file():
        return False
    raw = (ROOT / file).read_bytes()
    return bool(raw) and (not file.endswith(".png") or raw.startswith(b"\x89PNG") and b"IEND" in raw[-12:])


def draw(visual, line, shape, style, log=print, again=False):
    """A checked picture of visual["subject"] for this sentence: its file ("assets/visuals/..."), or None. shape = (width,
    height) of its place, style = float / screen / marker / chalk. An icon that can't be cut out turns into a "picture"
    (visual["kind"] too). Kept ones are used again, a refusal counts for its own sentence only (half the check is about the
    sentence, and the picture model isn't steady); again = draw a new one whatever is kept (Change)."""
    subject, kind, cfg = visual.get("subject"), visual.get("kind"), S.load_settings()

    def no(why):
        log(f"[pictures] no picture of '{subject}': {why}")

    if not isinstance(subject, str) or not _subject_ok(subject, line):
        return no("not something we draw")
    cutting = kind == "icon" and style == "float"         # on a board or a screen it's drawn on the place's own ground
    size = _size(shape, *[512 * 512] * cutting)
    key = "|".join([kind, style, "x".join(map(str, size)), " ".join(w for w in _parts(subject) if w not in ("a", "an", "the"))])
    line_key = f"{key}|{' '.join(_parts(line))}"
    if not again:
        try:
            index = _index()
        except (OSError, ValueError):
            index = {}
        if line_key in index:
            return no(f"refused before ({index[line_key].get('refused')})")
        kept = index.get(key, {})
        if _there(kept.get("file")):
            visual["kind"] = kept.get("kind") or kind
            return kept["file"]
    if os.environ.get("STUDIO_PREVIEW") or propgen.MAKING.get("repeat"):
        return no("nothing new is drawn in this pass")
    if cfg["comfy"].get("mode") == "off" or MAKING["off"]:
        return no(MAKING["off"] or "ComfyUI is switched off")
    cutting, problem, tries, t0 = cutting and comfy.VENV_PY.exists(), "", 0, awake.clock()
    try:
        with tempfile.TemporaryDirectory() as tmp:
            while tries < 2:
                left = MAX_SECONDS - MAKING["secs"] - (awake.clock() - t0)
                if left <= 0:
                    MAKING["off"] = "enough time spent on pictures for one video"
                    return no(MAKING["off"])
                look = "icon" if cutting else "chalk" if style == "chalk" else \
                    "marker" if style == "marker" and kind == "icon" else "art"        # a whiteboard's picture is taped up
                on_face = problem == RUDE and BODY.search(subject)
                fix = ON_A_FACE if on_face else FIXES.get(problem, "a clear picture of {x}")
                again = f", {fix.format(x=subject)}" if problem else ""
                asked = LOOKS[look].format(x=subject + again)           # right behind the subject: at the end it did nothing
                pic = raw = Path(tmp) / "raw.png"
                try:
                    st = comfy.status(cfg["comfy"].get("url", "http://127.0.0.1:8666"))
                    if not st["ok"] or not st["models"]:
                        raise ConnectionError(st.get("error") or "ComfyUI has no image model")
                    model = next((m for m in st["models"] if m["name"] == cfg["comfy"].get("checkpoint")), st["models"][0])
                    model3d.free_card(cfg["ollama"])
                    raw.write_bytes(comfy.txt2img(st["url"], asked, model, width=size[0], height=size[1],
                                                  steps=int(cfg["comfy"].get("steps", 20)),
                                                  cfg=float(cfg["comfy"].get("cfg", 6.5)), timeout=min(300, left)))
                    MAKING["failed"] = 0
                except Exception as exc:
                    MAKING["failed"] += 1
                    if MAKING["failed"] >= MAX_FAILED:
                        MAKING["off"] = "ComfyUI failed twice in a row"
                    return no(f"ComfyUI: {str(exc)[:120] or exc.__class__.__name__}")
                if cutting:
                    pic = Path(tmp) / "cut.png"
                    try:
                        clean_cut = comfy.cut(raw, pic, ICON_PX, log)
                    except OSError as exc:                # the voice-venv's Python can't start (blocked, broken)
                        log(f"[pictures] can't cut anything out ({exc.__class__.__name__})")
                        clean_cut = None
                    if not clean_cut:
                        cutting = False                   # that drawing is no use: a new one, as a picture
                        continue
                tries += 1
                try:
                    problem, saw = _check(pic, subject, line, cfg["ollama"])
                except OSError as exc:                    # nobody looked: not used, and the next one wouldn't be either
                    MAKING["off"] = f"no picture model answers, so nobody could check it ({exc.__class__.__name__})"
                    return no(MAKING["off"])
                log(f"[pictures] '{subject}' try {tries}: the picture model sees {saw} - "
                    + ("used" if problem == "" else f"not used, {problem or 'it could not be checked'}"))
                if problem is None:
                    return None
                if problem == NAMED:                      # another drawing wouldn't change that
                    break
                cutting = cutting and not (problem == RUDE and BODY.search(subject))     # a whole face is a picture
                if not problem:
                    if kind == "icon" and style == "float" and not cutting:
                        visual["kind"] = "picture"
                    file = f"assets/visuals/{uuid.uuid4().hex[:12]}.png"       # a new name: old videos keep theirs
                    INDEX.parent.mkdir(parents=True, exist_ok=True)
                    (ROOT / file).write_bytes(pic.read_bytes())
                    _keep(key, line_key, {"file": file, "kind": visual["kind"]}, log)
                    return file
        _keep(key, line_key, {"refused": problem}, log)
        return None
    finally:
        MAKING["secs"] += awake.clock() - t0


def prepare(ep, log=print, on={}):
    """Every icon and picture of a resolved episode gets its file. Without one its cue word is shown in capitals when it has
    4 letters or more, else nothing. Never ends a render. on: surfaces()."""
    shots = ep.get("shots") or []
    for a, b, line in lines(shots):
        visual = shots[a].get("visual")
        if not isinstance(visual, dict) or visual.get("kind") not in ("icon", "picture") or _there(visual.get("file")):
            continue
        visual.pop("file", None)
        shape, style = ((on[a]["w"], on[a]["h"]), on[a]["style"]) if a in on else (SHAPES[visual["kind"]], "float")
        try:
            file = draw(visual, line, shape, style, log)
        except (SystemExit, Exception) as exc:
            log(f"[pictures] no picture ({exc.__class__.__name__}: {str(exc)[:120]})")
            file = None
        word = re.sub(r"^[\W_]+|[\W_]+$", "", str(visual.get("word") or ""))
        if file:
            visual["file"] = file
        elif len(re.findall(r"[^\W\d_]", word)) >= 4 and not any(
                s.get("line_src") and s["line_src"] != s.get("line") for s in shots[a:b]):      # translated: it isn't said
            shots[a]["visual"] = {"kind": "words", "text": word.upper(),
                                  **{k: visual[k] for k in ("word", "where", "side", "cross") if k in visual}}
            log(f"[pictures] the word {word.upper()} is shown instead")
        else:
            del shots[a]["visual"]


def main(argv):
    if len(argv) != 2 or argv[0] != "draw":
        sys.exit(__doc__)
    job = json.loads(Path(argv[1]).read_text(encoding="utf-8-sig"))
    visual = job.get("visual") if isinstance(job, dict) else None
    if not isinstance(visual, dict) or visual.get("kind") not in SHAPES or not isinstance(job.get("line"), str):
        sys.exit("The job needs a visual of kind icon or picture, and its line.")
    progress.report(0.1, "Drawing and checking the picture")
    file = draw(visual, job["line"], job.get("shape") or SHAPES[visual["kind"]], job.get("style") or "float", again=True)
    if not file:
        sys.exit("No picture: see the lines above.")
    progress.report(1, "Done")
    print("VISUAL=" + json.dumps({**visual, "file": file}), flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
