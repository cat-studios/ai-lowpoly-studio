"""Pictures on cue: one picture, number, bars or words in a sentence, on screen from the word it is about. Which sentence
gets one (choose), what may be shown (clean) and when (set_times). shot["visual"] sits on the sentence's first beat."""
import re

import ideas
import llm
import llm_lines as LL
import phone
import propwords as PW
import sentence_text
import settings as S

KINDS = ("icon", "picture", "words", "bars", "number")
MAX_PICTURES = 8             # a video
MIN_SHOWN = 1.2              # seconds a picture stays on screen at least
FRAME = 1 / 30               # a shot that would show it shorter than this can't show it pop in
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
        sums = first > 1 and (words[first - 2] in SMALL or words[first - 2] in SCALES or words[first - 2][0].isdigit())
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
                while SMALL.get(words[skip], 10) < 10 or skip == i + 1 and words[skip].isdigit():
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
        number = w[:1].isdigit()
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


def _parts(text):
    """The words in a text, lower case, without punctuation: "Heart-shaped" -> heart, shaped; "4,003" -> 4003."""
    text = re.sub(r"(?<=\d),(?=\d{3})", "", str(text or "").lower().replace("’", "'"))
    return [re.sub(r"'s$", "", w) for w in re.findall(r"\d+(?:\.\d+)+|[^\W_]+(?:'[^\W_]+)*", text)]


def _forms(w):
    """A word and what it may be the plural of (singular() leaves "potatoe")."""
    return {w, PW.singular(w)} | ({w[:-2]} if len(w) > 4 and w.endswith("es") else set())


def _said(text, line):
    """Every word of `text` is a word of the line, one or many of it."""
    have = set().union(*map(_forms, _parts(line)))
    words = _parts(text)
    return bool(words) and all(_forms(w) & have for w in words)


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


def _subject_ok(subject, line):
    """Nothing of somebody else's and nobody real: no franchise, brand or name."""
    names = {p for before, w in zip(line.split(), line.split()[1:])
             if not before.rstrip("\"'”’)").endswith((".", "!", "?", "…")) and re.match(r"\W*[A-Z]", w) for p in _parts(w)}
    words = set().union(*map(_forms, _parts(subject)))
    return bool(words) and not (words & PW.FRANCHISE or words & set().union(*map(_forms, names)) or ideas.name_problem(subject)
                                or LL.is_hate(subject) or LL.is_explicit(subject))


def clean(visual, line):
    """The visual with only what may be shown in this sentence, or None. Words and numbers must be ones she says."""
    kind = str(visual.get("kind")).strip().lower() if isinstance(visual, dict) else ""
    if kind not in KINDS:
        return None
    word, line = str(visual.get("word") or "").strip(), str(line or "")
    if len(word.split()) != 1 or not any(_said(word, w) for w in line.split()):
        return None
    out = {"kind": kind, "word": word, "where": visual["where"] if visual.get("where") in ("float", "surface") else "auto"}
    if kind in ("icon", "picture"):
        subject = visual.get("subject")
        if not isinstance(subject, str) or not _subject_ok(subject, line):
            return None
        out["subject"] = " ".join(subject.split())
    elif kind == "words":
        text = visual.get("text")
        if not isinstance(text, str) or len(text.split()) > 3 or not _said(text, line):
            return None
        out["text"] = " ".join(text.split())
    elif kind == "number":
        out["value"] = _number(visual.get("value"), spoken_numbers(line))
        if out["value"] is None:
            return None
        unit = str(visual.get("unit") or "").strip()
        if unit and _unit_ok(unit, out["value"], line):             # a wrong unit is a wrong fact
            out["unit"] = unit
        if visual.get("count") is True:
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
    if re.fullmatch(r"assets/visuals/[\w-]+\.\w+", str(visual.get("file"))):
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
Rules: write subjects in lower case, a few plain words, something anyone can draw. No real people, brands, characters from games or
films, no letters or numbers in a subject. Never a number the sentence doesn't say. Labels use only words of the sentence.
Reply with JSON only: the sentence numbers as keys, each with its pick as an object. Leave out every sentence that needs nothing.
All of them need nothing = {{}}."""


def _busy(shot):
    return any(shot.get(f) for f in BUSY) or any(
        isinstance(e, dict) and e.get("do") == "hold" for e in shot.get("events") or [])


def choose(shots, title="", ollama=None, log=print, captions=None):
    """{first shot: visual} the AI picks for the sentences without one; {} when it's off. captions = the video's own: only
    with Big sentence text may the first sentence have one, the title sits there otherwise."""
    said = lines(shots)
    if not said:
        return {}
    try:
        o = ollama or S.load_settings()["ollama"]
        got = llm.chat_json(o["url"], o["model"], SYSTEM, f"Video title: {title}\n\n"
                            + "\n".join(f"{n}. {text}" for n, (_, _, text) in enumerate(said, 1)), 0.4)
    except Exception as exc:
        log(f"  [pictures] none chosen ({exc.__class__.__name__})")
        return {}
    tidy = lambda d: {str(k).strip(" ."): v for k, v in d.items()} if isinstance(d, dict) else {}      # noqa: E731
    got, out, screen = tidy(got), {}, phone.screen_of(shots)
    if not any(k.isdigit() for k in got):             # {"picks": {"1": ...}}
        got = next((tidy(v) for v in got.values() if isinstance(v, dict)), {})
    have = {n for n, (a, _, _) in enumerate(said) if shots[a].get("visual")}
    for n, (a, b, text) in enumerate(said):
        if n in have or len(have) >= MAX_PICTURES or n == 0 and not sentence_text.is_on(captions) \
                or any(two <= have for two in ({n - 2, n - 1}, {n - 1, n + 1}, {n + 1, n + 2})) or any(screen[a:b]) or any(map(_busy, shots[a:b])):
            continue
        visual = clean(got.get(str(n + 1)), text)
        if visual:
            visual.pop("file", None)                  # never a path the model made up
            out[a] = visual
            have.add(n)
    if not out:
        log("  [pictures] answered, 0 usable")
    return out


def _word_at(word, shots):
    """(shot, seconds into it) where the word is first said, or None. Translated: as far into the beat as in the English."""
    for k, s in enumerate(shots):
        src, words = str(s.get("line_src") or s.get("line") or "").split(), str(s.get("line") or "").split()
        hit = next((i for i, w in enumerate(src) if _said(word, w)), None)
        if hit is None:
            continue
        i, at = hit * len(words) // len(src), 0.0
        if words:
            weights = [len(w) + 2 for w in words]
            times = sentence_text.word_times(s, len(words))
            at = times[i] if times else float(s.get("talk") or 0) * sum(weights[:i]) / sum(weights)
        return k, float(s.get("lead") or 0) + at
    return None


def set_times(shots):
    """Writes visual_on on every shot a visual is seen in: from its word to the end of the sentence, not over a cutaway."""
    for s in shots:
        s.pop("visual_on", None)
    for a, b, _ in lines(shots):
        visual, beats = shots[a].get("visual"), shots[a:b]
        hit = _word_at(visual.get("word"), beats) if visual else None
        if not hit:
            continue
        ends = [0.0]
        for s in beats:
            ends.append(ends[-1] + float(s.get("duration", 2.0)))
        start, left = ends[hit[0]] + hit[1], MIN_SHOWN
        seen = [k for k, s in enumerate(beats) if not s.get("cutaway")]
        for k in reversed(seen):                      # the latest start that leaves MIN_SHOWN, cutaways not counted
            latest = max(ends[k], ends[k + 1] - max(left, FRAME))
            left -= ends[k + 1] - latest
            if left < 1e-6:                           # a rounding crumb would pull it into the beat before
                break
        start, pop = min(start, latest) if seen else start, True
        for k in seen:
            if ends[k + 1] - max(start, ends[k]) > (FRAME - 1e-6 if pop else 0):
                beats[k]["visual_on"] = {**visual, "place": "float", "t0": round(max(0.0, start - ends[k]), 3),
                                         "t1": round(ends[k + 1] - ends[k], 3), "pop": pop}
                pop = False
