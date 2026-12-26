"""Part 5 Desk: what the Desk staging adds to a method video. She sits at Desk Corner and tells what a source says; a
number she says that the source has gets a fact card. Plain Python, no Blender."""
import re

import act
import grounded
import visuals


def _said(line):
    import method
    return method._said(line)


MONTH = re.compile(r"(?:Jan|Febr)uary|March|April|May|June|July|August|(?:Septem|Octo|Novem|Decem)ber")


def _unnamed(said, text, title=""):
    """The line without the numbers that belong to a name ("Gen 7", "Orbit 8 Pro") or a date ("June 5"): they count nothing."""
    source = f"{title}. {text}"
    known = _caps(source)
    for n, a, b in reversed(visuals._numbers(said.lower())):
        before, number, after = said[:a], re.escape(said[a:b]), said[b:]
        w = re.search(r"(?<![\w'\u2019])(\w*[A-Z]\w*)[ -]$", before)                      # (not "Tokyo's 40 towers")
        first = w and re.search(r"(?:^|[.!?:])[\s\"'(\u201c]*$", before[:w.start()])
        name = False
        if w and MONTH.fullmatch(w[1]):
            name = 1 <= n <= 31
        elif w and w[1].lower() not in STARTERS and (
                w[1] in known[1] if w[1].isupper() else not first or w[1] in known[0] or re.search(r"\w[A-Z]", w[1])):
            unit = re.match(r"\s*(?:%|[a-z]+)", after)                    # "in Paris 40 people": the source counts 40 people too
            counted = unit and re.search(rf"\b{number}{re.escape(unit[0])}(?!\w)", source)
            name = not counted or re.search(rf"\b{re.escape(w[1])}[ -]{number}\b", source)
        run = re.match(r" [A-Z]\w*(?: [A-Z]\w*)*( \d+\b)?", after)
        if run and n < 1000:                          # "this 8 Pro Gen 7", or "8 Pro" where the source has "Orbit 8 Pro"
            name = name or run[1] or any(x in known[0] for x in re.findall(rf"(\w+) {number}{re.escape(run[0])}\b", source))
        if name:
            said = f"{before}it{after}"
    return said


def backed(line, text, title=""):
    """The numbers a script line says that are in the source, in the order said ([] = none, or the line has a number or a
    study the source doesn't back: then nothing of it goes on a card)."""
    said = _said(line)
    if not text or not said:
        return []
    import method
    if not method._figure(said) or grounded.problems([said], text, title):
        return []
    have = grounded._numbers(text) | grounded._numbers(re.sub(r"(?<=\d) (?=\d{3}\b)", "", text))
    said = _unnamed(said, text, title)
    stated = grounded._stated(said)
    out = []
    for n, _, _ in visuals._numbers(grounded._plain(said)):
        n = abs(n)
        if n in have and n in stated and n not in out:
            out.append(n)
    return out


def cards(lines, text, title=""):
    """How many script lines have a number from the source: the Desk's score counts them."""
    return sum(bool(backed(ln, text, title)) for ln in lines) if text else 0


# ---- sub-part C2: her mood, the fact cards and the ticker, planned when the video is directed ----

GOSSIP_EVERY = 2                                     # a gossip lean every other line of hers that may have one
MAX_VALUES = 2                                       # numbers on one card
TICKER = (3, 5)                                      # phrases on the ticker: fewer = none
PHRASE_WORDS = (2, 5)
MEANS_WORDS = 4
PLAIN = re.compile(r"[\w\s,.'%$€£-]+")     # what a phrase may be made of (no brackets, no links)
STARTERS = set("the a an this that these those my our your we i it in on at so but and then now when why how what who "
               "one some most every no yes oh well".split())
PAIR = re.compile(r"\b([A-Z][a-z]+)[ -]([A-Z][a-z]+)\b")
DESK_ASK = ("You help with a short vertical video where a catgirl tells the news from her desk. Reply with JSON only: "
            "{\"mood\": \"calm\" or \"gossip\" (gossip: a light, juicy topic she can spill like tea; anything serious, sad or "
            "about real people's troubles: calm), \"ticker\": [3 to 5 short phrases of 2 to 5 words, each copied word for "
            "word from ONE of her numbered lines], \"means\": {\"<line number>\": \"<at most 4 words copied from that line: "
            "what its number counts>\"}}. Copy words exactly; add nothing.")


def label(character):
    """The corner label: "<HER NAME> NEWS", "" when she has no name (llm_lines.real_name)."""
    import llm_lines
    name = llm_lines.real_name(character)
    return f"{name.upper()} NEWS" if name else ""


# serious for gossip too (beside autopick.SERIOUS): real people's troubles are never spilled like tea
SERIOUS = re.compile(r"\b(?:rehab|overdos\w*|arrest\w*|jail\w*|bankrupt\w*|crash\w*|lawsuits?|sued|suing|divorc\w*|scandals?|"
                     r"cancer|funerals?|abus\w*|cheat\w*|affairs?|harass\w*|assault\w*|fired|layoffs?|debts?|addict\w*|"
                     r"miscarriage|pregnan\w*|illness|sick|hospital\w*|died|dead|death)\b", re.I)


def mood(title, script, answer):
    """calm or gossip: a serious title or script is always calm (code, no AI), else the AI's answer, else calm."""
    import autopick
    if autopick.SERIOUS.search(f"{title or ''}\n{script or ''}") or SERIOUS.search(f"{title or ''}\n{script or ''}"):
        return "calm"
    got = answer.get("mood") if isinstance(answer, dict) else None
    return "gossip" if isinstance(got, str) and got.strip().lower() == "gossip" else "calm"


ARTICLES = set("the a an this that these those my our your his her its their".split())     # "the Moon": a thing
JOINERS = set("so and but then now oh well yes no okay ok also plus or because when if".split())  # before a sentence's first word
WORD = re.compile(r"[A-Za-z][\w'\u2019]*")


def _caps(text):
    """(capitalised words inside a sentence, capitalised words anywhere, lower-case words) of a text."""
    mid, caps, low = set(), set(), set()
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", str(text or "")):
        for k, w in enumerate(WORD.findall(sentence)):
            if w[0].isupper():
                caps.add(w)
                if k:
                    mid.add(w)
            else:
                low.add(w.lower())
    return mid, caps, low


def full_name(line):
    """Two capitalised words in a row, not just a sentence's first word before a name-like one ("The Moon")."""
    return any(not (m.start() == 0 and m[1].lower() in STARTERS) for m in PAIR.finditer(_said(line)))


def names_person(line, title="", text="", script=""):
    """Does a line name a person? Two capitalised words in a row (not just a sentence's first word before a name-like
    one: "The Moon"), a word of the source's title when that title is a name ("Ada Lovelace"), a capitalised word inside a
    sentence (not after "the"), or a sentence's first word (after "So", "And"...) that the source or the script has inside
    a sentence, or the source only capitalised ("Beyonce dumped him"). A false hit only makes that line calm."""
    said = _said(line)
    if full_name(line):
        return True
    name = [w for w, _ in PAIR.findall(str(title or ""))] + [w for _, w in PAIR.findall(str(title or ""))]
    if name and PAIR.fullmatch(" ".join(str(title).split()[:2])) and any(re.search(rf"\b{re.escape(w)}\b", said) for w in name):
        return True
    src_mid, src_caps, src_low = _caps(text)
    script_mid, _, script_low = _caps(script)
    for sentence in re.split(r"(?<=[.!?])\s+", said):
        first, prev = True, ""
        for w in WORD.findall(sentence):
            low = w.lower()
            cap = w[0].isupper() and not (w == "I" or w.startswith(("I'", "I\u2019")) or len(w) > 1 and w.isupper())
            if first and low in JOINERS:
                prev = low
                continue
            if cap and prev not in ARTICLES and low not in STARTERS:
                if not first:
                    return True
                if w in src_mid | script_mid or w in src_caps and low not in src_low | script_low:
                    return True
            first, prev = False, low
    return False


def site(src):
    """The site a source came from, as the card names it: never the link, never the page's own title."""
    import source
    url = (src or {}).get("url") or ""
    if not re.match(r"https?://", url, re.I):
        return ""
    host = source.name({"url": url}).lower()
    return "Wikipedia" if host == "wikipedia.org" or host.endswith(".wikipedia.org") else host


def _copied(phrase, line, text, title, words):
    """A phrase the AI copied from that line, cleaned, or "": its words all said there, no number the source lacks, no
    brand or name problem."""
    import ideas
    if not isinstance(phrase, str):
        return ""
    phrase = " ".join(phrase.split())
    n = len(phrase.split())
    if not (words[0] <= n <= words[1]) or not PLAIN.fullmatch(phrase) or not visuals._said(phrase, line) \
            or grounded.problems([phrase], text, title) or ideas.name_problem(phrase):
        return ""
    return phrase


def _values(said, nums):
    """The card's numbers as she says them ("5,600"), at most MAX_VALUES."""
    out = []
    for n, a, b in visuals._numbers(said.lower()):
        if abs(n) in nums and len(out) < MAX_VALUES:
            got = said[a:b].strip()
            out.append(got if re.search(r"\d", got) else f"{abs(n):,.0f}" if n == int(n) else f"{abs(n):,g}")
            nums = [x for x in nums if x != abs(n)]
    return out


def plan(shots, jobs, title, source, character, ollama, log=print, language="en"):
    """Desk's own: her mood (acting and voice only, never words), a fact card on number lines (shot "fact"), a count-up on
    the monitor for a second number line in a row, the ticker and the label. -> desk_news {mood, ticker, label}."""
    import llm
    text, src_title = (source or {}).get("text") or "", (source or {}).get("title") or ""
    hers = _hers(shots)
    numbered = {str(n): k for n, k in enumerate(hers, 1)}
    try:
        answer = llm.chat_json(ollama["url"], ollama["model"], DESK_ASK, f"Video title: {title}\n\n" + "\n".join(
            f"{n}. {_said(shots[k].get('line'))}" for n, k in numbered.items()), 0.3, max_tokens=300)
    except Exception as exc:                         # AI down: calm, no ticker, cards with number and source only
        log(f"  [desk] no answer from the AI ({exc.__class__.__name__}) - calm, no ticker")
        answer = None
    answer = answer if isinstance(answer, dict) else None
    english = language in ("", "en", None)
    the_mood = mood(title, "\n".join(_said(s.get("line")) for s in shots), answer)
    means = answer.get("means") if isinstance(answer, dict) and isinstance(answer.get("means"), dict) else {}
    where, last_card = site(source), False
    for n, k in numbered.items():                    # the cards (no two in a row: the second counts up on the monitor)
        s = shots[k]
        nums = backed(s.get("line"), text, title) if jobs[k] == "number" else []
        if not nums:
            last_card = False
            continue
        said = _said(s.get("line"))
        if last_card:
            counts = _unnamed(said, text, title)
            word = next(counts[a:b].split()[-1] for n_, a, b in visuals._numbers(counts.lower()) if abs(n_) == nums[0])
            v = visuals.clean({"kind": "number", "word": word, "value": nums[0],    # (the word as said: "seventy")
                               "count": True, "where": "surface", "unit": _unit(s, said, nums[0])}, act.ENTRY_RX.sub("", said))   # (never "Number 2")
            if v:
                s["visual"] = v
            last_card = False
            continue
        s["fact"] = {"values": _values(_unnamed(said, text, title), nums), "unit": _unit(s, said, nums[0]),
                     "means": _copied(means.get(n), said, text, title, (1, MEANS_WORDS)) if english else "",
                     "source": where}
        s.pop("visual", None)
        last_card = True
    ticker, asked = [], (answer or {}).get("ticker")
    for phrase in asked if english and isinstance(asked, list) else []:
        got = next((p for p in (_copied(phrase, _said(shots[k].get("line")), text, title, PHRASE_WORDS) for k in hers) if p), "")
        if got and got not in ticker and len(ticker) < TICKER[1]:
            ticker.append(got)
    ticker = ticker if len(ticker) >= TICKER[0] else []
    _act(shots, hers, jobs, the_mood, src_title, text)
    log(f"  [desk] {the_mood}, {sum(bool(shots[k].get('fact')) for k in hers)} card(s), ticker {len(ticker)}")
    return {"mood": the_mood, "ticker": ticker, "label": label(character)}


def _hers(shots):
    return [k for k, s in enumerate(shots) if _said(s.get("line")) and not s.get("speaker") and not s.get("cutaway")]


def _act(shots, hers, jobs, the_mood, src_title, text):
    """The acting: gossip leans every other line that may, calm lines (and lines naming a person) are slower."""
    import method
    script = "\n".join(_said(shots[k].get("line")) for k in hers)          # where names show up capitalised
    m = 0
    for k in hers:
        s = shots[k]
        person = names_person(s.get("line"), src_title, text, script)
        if the_mood == "calm" or person:
            s.setdefault("voice", dict(method.CALM_VOICE))
            continue
        if jobs[k] in ("twist", "question") or s.get("fact") or s.get("visual"):
            continue
        if m % GOSSIP_EVERY == 1 and (s.get("action") or "idle") == "idle":
            s["action"] = "gossip_lean"
            if s.get("expression") in (None, "", "neutral"):     # (the director's "neutral" hid the side-eye; another face stays)
                s["expression"] = "smug"
        m += 1


# ---- sub-part E: the editor ----

def serious(title, script):
    """A topic that is always told calm (mood's code rule): the editor offers no gossip then."""
    return mood(title, script, {"mood": "gossip"}) == "calm"


def retune(shots, the_mood, title, source):
    """The mood changed in the editor: the acting and voice planned again (the words, cards and pictures stay). A voice
    of your own stays."""
    import method
    hers = _hers(shots)
    for k in hers:
        s = shots[k]
        if s.get("action") == "gossip_lean":
            s["action"] = "idle"
            if s.get("expression") == "smug":
                s.pop("expression")
        if s.get("voice") == method.CALM_VOICE:
            s.pop("voice")
    _act(shots, hers, [s.get("job") or "her" for s in shots], the_mood, (source or {}).get("title") or "",
         (source or {}).get("text") or "")


def calm_if_serious(ep, log=print):
    """The render's last guard: a gossipy Desk video whose title or lines are serious by now (edited after directing) is
    told calm, in memory only (the episode file stays as it is). True when it was."""
    news = ep.get("desk_news")
    shots = ep.get("shots") or []
    if not isinstance(news, dict) or news.get("mood") != "gossip" or \
            not serious(ep.get("title") or "", "\n".join(_said(s.get("line")) for s in shots)):
        return False
    retune(shots, "calm", ep.get("title") or "", ep.get("source") if isinstance(ep.get("source"), dict) else None)
    news["mood"] = "calm"
    log("  [desk] the topic is serious now: told calm (the episode file is unchanged)")
    return True


TICKER_CHARS = 40                                    # a typed phrase: longer ones crowd the strip


def typed_ticker(phrases):
    """Ticker phrases typed in the editor, shown as typed (like a picture made by hand): only what the ticker can draw
    (PLAIN), at most TICKER[1] phrases of TICKER_CHARS characters; empty ones dropped. Else ValueError."""
    if not isinstance(phrases, list) or len(phrases) > TICKER[1]:
        raise ValueError(f"the ticker takes a list of at most {TICKER[1]} phrases")
    out = []
    for p in phrases:
        if not isinstance(p, str):
            raise ValueError("a ticker phrase must be text")
        p = " ".join(p.split())
        if not p:
            continue
        if not PLAIN.fullmatch(p) or len(p) > TICKER_CHARS:
            raise ValueError(f"\"{p[:TICKER_CHARS]}\": letters, numbers and , . ' % $ - only, at most {TICKER_CHARS} characters")
        out.append(p)
    return out


def _unit(shot, said, n):
    """The card's unit: the picture picker's (or code's: % and money) when the line says it right beside the number."""
    v = shot.get("visual") if isinstance(shot.get("visual"), dict) else {}
    for unit in (v.get("unit"), (visuals._by_code(said) or {}).get("unit")):
        if isinstance(unit, str) and unit.strip() and visuals._unit_ok(unit, n, said):
            return unit.strip()
    return ""


def card_of(ep, shot):
    """A shot's fact card as it may be drawn now, or (None, why): checked again at render (the line may have been edited).
    Its numbers from the line as said now, its meaning only when still copied from that line, the site from the source."""
    f, src = shot.get("fact"), ep.get("source") if isinstance(ep.get("source"), dict) else {}
    if not isinstance(f, dict):
        return None, ""
    text, title = src.get("text") or "", ep.get("title") or ""
    line = shot.get("line_src") or shot.get("line") or ""          # (a translated video: the English it was planned on)
    nums = backed(line, text, title)
    said = _said(line)
    values = _values(_unnamed(said, text, title), nums) if nums else []
    if not values:
        return None, "its number isn't said in the line or isn't in the source"
    english = (ep.get("language") or "en") == "en"
    unit = f.get("unit").strip() if isinstance(f.get("unit"), str) and f["unit"].strip() and PLAIN.fullmatch(f["unit"]) \
        and visuals._unit_ok(f["unit"], nums[0], said) else ""
    if not english and re.search(r"[A-Za-z]", unit):      # an English word on a card in another language: only symbols
        unit = ""
    means = _copied(f.get("means"), said, text, title, (1, MEANS_WORDS)) if english else ""
    return {"values": values, "unit": unit, "means": means, "source": site(src)}, ""


# ---- sub-part D: on screen. Fixed bands (shares of the height), drawn at render size like the captions ----

DESK_CHIN = 0.45                                     # a card only on shots whose chin is above this (the card's top: 0.47)
TICKER_SPEED = 0.08                                  # widths a second
CARD_MIN = 1.2                                       # seconds; CARD_CUT when the next line's picture cuts it short
CARD_CUT = 0.8
MIN_TEXT = 0.032                                     # no Desk text smaller (shares of the height): readable on a phone
LABEL_SIZE = 0.042                                   # (the small caption styles' floor); too wide = her name, else none
VALUE_SIZE, VALUE_MIN = 0.075, 0.05                  # two numbers too wide for VALUE_MIN: the first one alone
CARD_COLOUR, NUMBER_COLOUR, GREY = "#101018", "#ffd05a", "#a0a0b0"
CARD_ALPHA, STRIP_ALPHA = "&H00&", "&H33&"           # the card is solid (her arms showed through), the ticker strip 80 %
BAND = {"label": (0.025, 0.08), "card": (0.47, 0.635), "captions": (0.645, 0.75), "ticker": (0.853, 0.9)}
ROWS = (0.012, 0.088, 0.127)                         # the card's rows: number, meaning, source (from its top)
MARK = {"bottom": (0.94, 0.975), "top": (0.025, 0.06), "under-captions": (0.76, 0.795)}   # run_episode's Mark style
LABEL_LOW = (0.07, 0.125)                            # under a watermark in a top corner
BIG = ("visual", "visual_on", "cutaway", "monitor", "phone", "desk", "show")       # one big thing at a time


def bands(res, brand):
    """{name: (top, bottom, left, right)} in shares of the frame: label, card, captions, ticker, watermark."""
    corner = str((brand or {}).get("watermark_corner") or "bottom-right")
    out = {k: (*v, 0.0, 1.0) for k, v in BAND.items()}
    if (brand or {}).get("watermark"):
        where = "under-captions" if corner == "under-captions" else "top" if corner.startswith("top") else "bottom"
        out["watermark"] = (*MARK[where], 0.0, 1.0)
        if where == "top":
            out["label"] = (*LABEL_LOW, 0.0, 1.0)
    return out


def _esc(s):
    return str(s).replace("\\", "").replace("{", "(").replace("}", ")").replace("\n", " ")


def _col(hexs):
    h = hexs.lstrip("#")
    return f"&H00{h[4:6]}{h[2:4]}{h[0:2]}&".upper()


def _fit(text, size, width, H, least=MIN_TEXT):
    """A font size (pixels) for one row of text: `size` of the height, smaller when it's wider than `width` pixels;
    0 when it would have to go under `least` of the height (then it isn't drawn)."""
    fs = min(round(H * size), int(width / (0.68 * max(1, len(text)))))
    return fs if fs >= max(4, round(H * least)) else 0


def _box(layer, a, b, x, y, w, h, alpha, fade="", colour=CARD_COLOUR):
    import overlays
    return (f"Dialogue: {layer},{overlays._t(a)},{overlays._t(b)},Hud,,0,0,0,,{{\\an7\\pos({x},{y})\\p1\\bord0\\shad0"
            f"\\c{_col(colour)}\\1a{alpha}{fade}}}{overlays._rect(w, h)}")


def _number_at(shot):
    """Seconds into the line (after its lead) where the card's first number is said: the voice's word times, else
    spread by length."""
    import sentence_text
    line = str(shot.get("line") or "")
    words = list(re.finditer(r"\S+", line))
    nums = [a for _, a, _ in visuals._numbers(line.lower())]
    k = next((i for i, w in enumerate(words) if nums and w.start() <= nums[0] < w.end() + 1), 0)
    wt = sentence_text.word_times(shot, len(words))
    if wt:
        return float(wt[k])
    return float(shot.get("talk") or 0) * (words[k].start() / max(1, len(line)) if words else 0)


def _label(label, W, H):
    """(text, font size) of her label: "<NAME> NEWS", her name alone when that's too wide, ("", 0) when even that is."""
    for text in (label, label.rsplit(" NEWS", 1)[0] if label.endswith(" NEWS") else ""):
        fs = _fit(text, LABEL_SIZE, W * 0.9, H, LABEL_SIZE)
        if text and fs:
            return text, fs
    return "", 0


def _gaps(a, b, busy):
    """The parts of (a, b) outside the busy spans."""
    out = [(a, b)]
    for x, y in busy:
        out = [p for s, e in out for p in ((s, min(e, x)), (max(s, y), e)) if p[1] - p[0] > 0.05]
    return out


def ass_lines(ep, shots, timing, res, brand, span, chins, lead=0.0):
    """The Desk's own ASS events -> (lines, report). span = (from, to) seconds: after the title card, before the end card.
    chins[k] = the lowest chin on shot k (shares of the height; 1.0 = not known: no card). report = {"cards": {shot:
    "shown" or why not}, "ticker": drawn?} for the check (review.desk_issues)."""
    import overlays
    import phone
    W, H = res
    fps, (t_from, t_to) = timing["fps"], span
    news = ep.get("desk_news") if isinstance(ep.get("desk_news"), dict) else {}
    english = (ep.get("language") or "en") == "en"
    band = bands(res, brand)
    out, report = [], {"cards": {}, "ticker": False}
    if t_to - t_from < 0.5:
        return out, report
    a, b = overlays._t(t_from), overlays._t(t_to)
    label = news.get("label").strip().upper() if isinstance(news.get("label"), str) else ""
    text, fs = _label(label, W, H) if label and PLAIN.fullmatch(label) else ("", 0)
    banners = [(t, t + phone.BANNER_S) for t, _ in phone.text_times(shots, timing["shots"], fps)]   # her texts drop in there
    for x, y in _gaps(t_from, t_to, banners) if text else ():
        out.append(f"Dialogue: 30,{overlays._t(x)},{overlays._t(y)},Tag,,0,0,0,,{{\\an7\\pos({round(W * 0.04)},"
                   f"{round(H * band['label'][0]) + 2})\\fs{fs}\\3c{_col(CARD_COLOUR)}\\q2}}{_esc(text)}")
    for k, s in enumerate(shots):                    # the fact cards
        if not isinstance(s.get("fact"), dict):
            continue
        card, why = card_of(ep, s)
        g, last = s.get("beat_group"), k
        while g is not None and last + 1 < len(shots) and shots[last + 1].get("beat_group") == g:
            last += 1
        if card:
            start = lambda j: (timing["shots"][j]["f0"] - 1) / fps                       # noqa: E731
            t0 = max(t_from, start(k) + float(s.get("lead", lead)) + _number_at(s))
            nxt = next((j for j in range(last + 1, len(shots)) if any(shots[j].get(x) for x in BIG)), None)
            cut = t_to if nxt is None else min(t_to, start(nxt) + float((shots[nxt].get("visual_on") or {}).get(
                "t0", shots[nxt].get("lead", lead))))                    # the next big thing comes: the card goes
            t1 = min(cut, max(start(last) + timing["shots"][last]["n"] / fps, t0 + CARD_MIN))
            on = [j for j in range(k, len(shots)) if start(j) < t1]
            if any(shots[j].get(x) for j in range(k, last + 1) for x in BIG):
                card, why = None, "a picture or another big thing shares its line"
            elif max(chins[j] for j in on) > DESK_CHIN:
                card, why = None, "no room above her chin"
            elif t1 - t0 < (CARD_CUT if t1 >= cut - 1e-6 and nxt is not None else CARD_MIN):
                card, why = None, "too little time before the end"
        report["cards"][str(k)] = "shown" if card else why
        if not card:
            print(f"  [desk] fact card on clip {k + 1} left out: {why}")
            continue
        ta, tb, fade = overlays._t(t0), overlays._t(t1), "\\fad(120,120)"
        top, bot = (round(H * v) for v in band["card"][:2])
        out.append(_box(31, t0, t1, round(W * 0.08), top, round(W * 0.84), bot - top, CARD_ALPHA, fade))
        tail = ("" if card["unit"] in ("%",) else " ") + card["unit"].upper() if card["unit"] else ""
        big = next(((v, f) for v in (" / ".join(card["values"]) + tail, card["values"][0] + tail)
                    for f in [_fit(v, VALUE_SIZE, W * 0.78, H, VALUE_MIN)] if f), (card["values"][0] + tail, 0))
        site_ = card["source"].upper()
        where = next(((v, f) for v in ("SOURCE: " + site_, site_) if site_ for f in [_fit(v, MIN_TEXT, W * 0.78, H)] if f),
                     ("", 0))
        rows = [(*big, NUMBER_COLOUR), (card["means"], _fit(card["means"], 0.034, W * 0.78, H), "#ffffff"),
                (*where, GREY)]
        if not big[1]:                               # (a single number always fits: the floor is just a guard)
            rows[0] = (big[0], _fit(big[0], VALUE_SIZE, W * 0.78, H, 0), NUMBER_COLOUR)
        for (text, fs, colour), dy in zip(rows, ROWS):
            if text and fs:
                out.append(f"Dialogue: 32,{ta},{tb},Hud,,0,0,0,,{{\\an8\\pos({W // 2},{top + round(H * dy)})\\fs{fs}"
                           f"\\c{_col(colour)}\\bord0\\shad0\\q2{fade}}}{_esc(text)}")
    phrases = [p.strip() for p in news.get("ticker") or [] if isinstance(p, str) and p.strip() and PLAIN.fullmatch(p)]
    if phrases and english:                          # the ticker, right to left all the video long
        top, bot = (round(H * v) for v in band["ticker"][:2])
        fs = max(4, round(H * MIN_TEXT))
        unit = "  /  ".join(phrases).upper() + "  /  "
        dist = TICKER_SPEED * W * (t_to - t_from)
        reps = int((dist + W) / (0.68 * fs * len(unit))) + 2
        out.append(_box(28, t_from, t_to, 0, top, W, bot - top, STRIP_ALPHA))
        out.append(f"Dialogue: 29,{a},{b},Hud,,0,0,0,,{{\\an4\\q2\\move({W},{(top + bot) // 2},{round(W - dist)},"
                   f"{(top + bot) // 2})\\fs{fs}\\bord0\\shad0}}{_esc(unit * reps)}")
        report["ticker"] = True
    return out, report


def translated(ep):
    """A Desk video in another language: her words aren't the English ones the ticker and the card meanings copy, so
    those go (the numbers and the site stay). run_episode does it again at render (D)."""
    if isinstance(ep.get("desk_news"), dict):
        ep["desk_news"]["ticker"] = []
    for s in ep.get("shots") or []:
        if isinstance(s.get("fact"), dict):
            s["fact"]["means"] = ""
