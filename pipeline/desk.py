"""Part 5 Desk: what the Desk staging adds to a method video. She sits at Desk Corner and tells what a source says; a
number she says that the source has gets a fact card. Plain Python, no Blender."""
import re

import grounded
import visuals


def _said(line):
    import method
    return method._said(line)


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


def mood(title, script, answer):
    """calm or gossip: a serious title or script is always calm (code, no AI), else the AI's answer, else calm."""
    import autopick
    if autopick.SERIOUS.search(f"{title or ''}\n{script or ''}"):
        return "calm"
    got = answer.get("mood") if isinstance(answer, dict) else None
    return "gossip" if isinstance(got, str) and got.strip().lower() == "gossip" else "calm"


def names_person(line, title=""):
    """Does a line name a person? Two capitalised words in a row (not just a sentence's first word before a name-like
    one: "The Moon"), or a word of the source's title when that title is a name ("Ada Lovelace")."""
    said = _said(line)
    for m in PAIR.finditer(said):
        if not (m.start() == 0 and m[1].lower() in STARTERS):
            return True
    name = [w for w, _ in PAIR.findall(str(title or ""))] + [w for _, w in PAIR.findall(str(title or ""))]
    return bool(name) and PAIR.fullmatch(" ".join(str(title).split()[:2])) is not None and any(
        re.search(rf"\b{re.escape(w)}\b", said) for w in name)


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
            out.append(got if re.search(r"\d", got) else f"{abs(n):,g}")
            nums = [x for x in nums if x != abs(n)]
    return out


def plan(shots, jobs, title, source, character, ollama, log=print, language="en"):
    """Desk's own: her mood (acting and voice only, never words), a fact card on number lines (shot "fact"), a count-up on
    the monitor for a second number line in a row, the ticker and the label. -> desk_news {mood, ticker, label}."""
    import llm
    import method
    text, src_title = (source or {}).get("text") or "", (source or {}).get("title") or ""
    hers = [k for k, s in enumerate(shots) if _said(s.get("line")) and not s.get("speaker") and not s.get("cutaway")]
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
            v = visuals.clean({"kind": "number", "word": _values(said, nums[:1])[0].split()[-1], "value": nums[0],
                               "count": True, "where": "surface", "unit": _unit(s, said, nums[0])}, said)
            if v:
                s["visual"] = v
            last_card = False
            continue
        s["fact"] = {"values": _values(said, nums), "unit": _unit(s, said, nums[0]),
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
    m = 0                                            # the acting: gossip leans every other line that may, calm lines are slower
    for k in hers:
        s = shots[k]
        person = names_person(s.get("line"), src_title)
        if the_mood == "calm" or person:
            s.setdefault("voice", dict(method.CALM_VOICE))
            continue
        if jobs[k] in ("twist", "question") or s.get("fact") or s.get("visual"):
            continue
        if m % GOSSIP_EVERY == 1 and (s.get("action") or "idle") == "idle":
            s.update(action="gossip_lean", expression="smug")     # (the director's "neutral" hid the side-eye)
        m += 1
    log(f"  [desk] {the_mood}, {sum(bool(shots[k].get('fact')) for k in hers)} card(s), ticker {len(ticker)}")
    return {"mood": the_mood, "ticker": ticker, "label": label(character)}


def _unit(shot, said, n):
    """The card's unit: the picture picker's (or code's: % and money) when the line says it right beside the number."""
    v = shot.get("visual") if isinstance(shot.get("visual"), dict) else {}
    for unit in (v.get("unit"), (visuals._by_code(said) or {}).get("unit")):
        if isinstance(unit, str) and unit.strip() and visuals._unit_ok(unit, n, said):
            return unit.strip()
    return ""
