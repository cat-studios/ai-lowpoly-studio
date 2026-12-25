"""Part 6 Case File: a frame over a method video. Sub-part A: the band at the top ("LAVENDER'S CASE FILE", "CASE 11", the
chapter, "03 / 12", a progress line) drawn as ASS at render size like the captions, and the case number. B: which videos,
chapters, mystery rules. C: a claim's two answer signs and comment box (signs, sign_lines). Plain Python,
no Blender. Everything here is only for an episode with a "case_file" key."""
import json
import re
import threading
from pathlib import Path

import desk
import fonts
import llm_lines
import settings as S

BAND = {"row1": (0.03, 0.07), "row2": (0.075, 0.115), "line": (0.122, 0.127)}     # shares of the height
TOP_WITH_BAND = 0.14             # what sits at the top of the frame (title card, big text, status tag) starts here
SIZE = 0.038                     # the rows' font size: libass draws the letters and outline inside the 0.04 row
                                 # (measured: tests/test_case_file.Readable; 0.04 was too wide for name + case at 1080)
EDGE = 0.04                      # left / right margin (shares of the width)
WHITE, NUMBER, CHAPTER, TRACK = "#ffffff", "#ffd05a", "#c8b4ff", "#101018"
COUNTER_FILE = Path(__file__).resolve().parent.parent / "output" / "case_files.json"     # (gitignored) {"last": N}
EPISODES = Path(__file__).resolve().parent.parent / "episodes"
_NO_LOCK = threading.Lock()


def on(ep):
    return isinstance((ep or {}).get("case_file"), dict)


def _lines(ep, shots):
    """Each shot's spoken line (0-based; the keyword line not counted, and a shot before the first line = line 0) and how
    many lines there are."""
    import igreply
    skip = set(igreply.keyword_shots({**ep, "shots": shots}))
    out, n, last = [], -1, object()
    for k, s in enumerate(shots):
        g = s.get("beat_group", f"_{k}")
        if k not in skip and str(s.get("line") or "").strip() and g != last:
            n, last = n + 1, g
        out.append(max(0, n))
    return out, n + 1


def band_bottom(top):
    """How far down the band's text reaches on a shot whose highest face is at top (ass_lines leaves out a row a face
    reaches): both rows, the first, or none (0)."""
    return BAND["row2"][1] if top >= BAND["row2"][1] else BAND["row1"][1] if top >= BAND["row1"][1] else 0.0


def _text(s):
    s = " ".join(str(s or "").split()).upper()
    return s if s and desk.PLAIN.fullmatch(s) else ""


def _row(left, right, W, fs, font):
    """The texts of one row that fit side by side: (left, right) as given, else left alone, else nothing."""
    room = W * (1 - 2 * EDGE)
    w = lambda t: fonts.text_width(t, font, fs) if t else 0             # noqa: E731
    if w(left) + w(right) + fs * 0.5 <= room:
        return left, right
    return (left, "") if w(left) <= room else ("", "")


def ass_lines(ep, shots, timing, res, span, tops, busy=(), font="Arial Black", log=print):
    """The band's ASS events. span = (from, to) seconds it's on (the progress line fills over it). tops[k] = the highest
    face on shot k (share of the height): a row a face reaches is left out for that shot, the progress line stays.
    busy = [(from, to)]: phone banners and screens, the desktop window - the whole band gives way then."""
    import overlays
    W, H = res
    fps, (t_from, t_to) = timing["fps"], span
    cf = ep.get("case_file") if on(ep) else None
    if not cf or t_to - t_from < 0.5:
        return []
    fs = max(4, round(H * SIZE))
    bord = max(1, round(H / 384))
    name = llm_lines.real_name(ep.get("character") if isinstance(ep.get("character"), dict) else {})
    no = cf.get("no")
    case = f"CASE {no}" if isinstance(no, int) and not isinstance(no, bool) and no > 0 else ""
    named = _text(name + "'S CASE FILE") if _text(name) else ""
    row1 = _row(named, case, W, fs, font) if named else ()
    if row1 != (named, case):                        # too wide with the number: "CASE FILE" (then the number may go)
        row1 = _row("CASE FILE", case, W, fs, font)
    line_of, count = _lines(ep, shots)
    chapters = cf.get("chapters") if isinstance(cf.get("chapters"), list) else []
    chapter, per_line = "", []
    for i in range(count):                           # a missing or bad chapter: the one before goes on
        chapter = _text(chapters[i]) if i < len(chapters) and _text(chapters[i]) else chapter
        per_line.append(chapter)
    segs = []                                        # (from, to, row1 texts, row2 texts) a shot
    for k, tm in enumerate(timing["shots"]):
        a, b = max(t_from, (tm["f0"] - 1) / fps), min(t_to, (tm["f0"] - 1 + tm["n"]) / fps)
        if b - a <= 0:
            continue
        i = line_of[k] if k < len(line_of) else 0
        r2 = _row(per_line[i] if per_line else "", f"{i + 1:02d} / {count:02d}" if count else "", W, fs, font)
        r1 = row1
        top = tops[k] if k < len(tops) else 1.0
        if top < BAND["row2"][1]:
            r2 = ("", "")
            if top < BAND["row1"][1]:
                r1 = ("", "")
            log(f"  [case file] clip {k + 1}: a face reaches the band - {'both rows' if not r1[0] else 'its second row'}"
                " left out there")
        if segs and segs[-1][2:] == (r1, r2) and abs(segs[-1][1] - a) < 1e-6:
            segs[-1] = (segs[-1][0], b, r1, r2)
        else:
            segs.append((a, b, r1, r2))
    out = []
    x0, x1 = round(W * EDGE), W - round(W * EDGE)
    look = f"\\fs{fs}\\bord{bord}\\shad0\\3c{desk._col(TRACK)}\\q2"
    for a, b, r1, r2 in segs:
        for x, y in desk._gaps(a, b, busy):
            ta, tb = overlays._t(x), overlays._t(y)
            for (left, right), (top, _), cl, cr in ((r1, BAND["row1"], WHITE, NUMBER), (r2, BAND["row2"], CHAPTER, WHITE)):
                y0 = round(H * top)
                if left:
                    out.append(f"Dialogue: 33,{ta},{tb},Hud,,0,0,0,,{{\\an7\\pos({x0},{y0}){look}\\c{desk._col(cl)}}}"
                               f"{desk._esc(left)}")
                if right:
                    out.append(f"Dialogue: 33,{ta},{tb},Hud,,0,0,0,,{{\\an9\\pos({x1},{y0}){look}\\c{desk._col(cr)}}}"
                               f"{desk._esc(right)}")
    y0, y1 = (round(H * v) for v in BAND["line"])
    h, length = max(1, y1 - y0), t_to - t_from
    for x, y in desk._gaps(t_from, t_to, busy):      # the progress line: a dark track, filled left to right with time
        out.append(desk._box(33, x, y, 0, y0, W, h, "&H40&"))
        f0, f1 = (round(100 * (v - t_from) / length, 2) for v in (x, y))
        out.append(f"Dialogue: 34,{overlays._t(x)},{overlays._t(y)},Hud,,0,0,0,,{{\\an7\\pos(0,{y0})\\p1\\bord0\\shad0"
                   f"\\c{desk._col(WHITE)}\\fscx{f0}\\t(0,{round((y - x) * 1000)},\\fscx{f1})}}{overlays._rect(W, h)}")
    return out


# ---- sub-part A2: the number ----

def _given(folder):
    """Every case number already in an episode (a typed one too)."""
    out = []
    for p in Path(folder).glob("*.json"):
        try:
            cf = json.loads(p.read_text(encoding="utf-8-sig")).get("case_file")
        except Exception:
            continue
        no = cf.get("no") if isinstance(cf, dict) else None
        if isinstance(no, int) and not isinstance(no, bool):
            out.append(no)
    return out


def next_no(path=None, folder=None):
    """The next free case number: 1 + the highest of the counter file and every number in an episode; the counter is
    written then (under a lock, atomically), so two renders queued at once get two numbers."""
    path = Path(path or COUNTER_FILE)
    with _NO_LOCK:
        d = S.read_json(path, {})                        # (broken: a copy is kept, the episodes still count)
        last = d.get("last") if isinstance(d, dict) else 0
        last = last if isinstance(last, int) and not isinstance(last, bool) else 0
        no = 1 + max([last, *_given(folder or EPISODES)])
        path.parent.mkdir(parents=True, exist_ok=True)
        S.write_json(path, {"last": no})
        return no


# ---- sub-part B: which videos, their chapters, the names they lose ----

# a mystery / horror word in the title or the idea's topic, or anywhere in an idea from a horror subreddit (tuned on
# production's ideas, 2026-12-19: tests/test_case_file.PRODUCTION). WEAK words (a real disappearance, a science
# mystery) count only with a horror subreddit
MYSTERY_RX = re.compile(r"(?i)\b(?:haunt(?:ed|ing|s)?|ghosts?|creepy|creeps|horror|scary|spooky|cursed?|eerie|chilling|"
                        r"unsettling|paranormal|supernatural|unexplained|strange (?:noises?|sounds?|knocks?|knocking)|"
                        r"who keeps|something under|under (?:the |my )?bed)\b")
WEAK_RX = re.compile(r"(?i)\b(?:vanish(?:ed|es|ing)?|disappear(?:ed|ing|s|ance)?|myster\w*|"
                     r"horrif\w*|terrif(?!ic)\w*|doppelg[aä]nger\w*)\b")      # ("terrific" is praise)
# (not a question to the viewer: "Did you know ...?", "Can we talk about ...?", "Can someone explain ...?")
CLAIM_RX = re.compile(r"(?i)^\s*(?!(?:do|did) you (?:even |really |still )?(?:know|want|remember|notice)\b|can we talk\b|"
                      r"can (?:you|some(?:one|body)|any(?:one|body)) (?:please )?(?:guess|explain|keep a secret)\b)"
                      r"(?:is|are|does|do|can|did|was|will|should)\b[^?]*\?\s*$|"
                      r"\b(?:true or false|myth or fact|fact or myth|real or fake)\b")
HORROR_SUBS = {"r/nosleep", "r/scarystories", "r/creepy", "r/glitch_in_the_matrix", "r/paranormal", "r/thetruthishere",
               "r/shortscarystories", "r/creepypasta"}
REAL_CASE_SUBS = {"r/unresolvedmysteries", "r/letsnotmeet"}           # real people, real crimes: never a Case File (Q7)
# a real case: a year and a crime or a disappearance, or a death / disappearance / murder of someone
REAL_CASE_RX = re.compile(r"(?i)(?=.*\b(?:1[5-9]\d\d|20\d\d)\b)(?=.*\b(?:vanish\w*|disappear\w*|missing|murder\w*|kill\w*|"
                          r"kidnap\w*|remains)\b)|\b(?:death of|disappearance of|vanishing of|murder\w*|kill(?:ed|er))\b")
# a title about a work or a band, not a story of ours; in the idea's text only the clear ones ("a series of knocks")
MEDIA_RX = re.compile(r"(?i)\b(?:tv show|film|movie|series|episodes?|video game|novel|album|podcast|anime|manga|music video|"
                      r"band)\b")
MEDIA_IDEA_RX = re.compile(r"(?i)\b(?:tv show|music video)\b")
# a sentence-case title naming someone or somewhere real ("The haunted Lizzie Borden house"): two capitalised words
# after the first word (a Title Case title can't tell: llm_writer.title_case); dates are no names
_PREP = r"(?!(?:Under|Over|Behind|Beneath|Inside|Outside|Below|Above|Beyond|Through|From|Into|With|Without)\b)"      # ("Voice from Under Bed")
NAMED_RX = re.compile(rf"^\S+.*?\b{_PREP}[A-Z][a-z]+\s+{_PREP}[A-Z][a-z]+")
CALENDAR_RX = re.compile(r"\b(?:(?:Christmas|New Year's|Halloween|Easter|Thanksgiving|Valentine's)(?:\s+(?:Eve|Day|Night|Morning))?|"
                         r"(?:Mon|Tues|Wednes|Thurs|Fri|Satur|Sun)day(?:\s+(?:Night|Morning|Evening|Afternoon))?|"
                         r"January|February|March|April|May|June|July|August|September|October|November|December)\b")
STORY_STAGINGS = ("on_location", "face_to_face")
CHAPTERS = {"claim": ("THE CLAIM", "WHAT WE KNOW", "THE CATCH", "THE VERDICT"),
            "mystery": ("THE STORY", "THE SIGNS", "THE TWIST", "THE END", "CASE OPEN")}
VERDICT_RX = re.compile(r"(?i)\b(?:my verdict|so is it|verdict)\b")
OPEN_RX = re.compile(r"(?:\?|\.\.\.|…)\W*$")                           # a mystery's last line that leaves it open


def _said(rx, text, angle):
    """Does rx find a word in text that isn't a name in the angle ("the last Silver Ghost": a car, no ghost)?"""
    names = {m.group(1).lower() for m in re.finditer(r"(?<=[\w,] )([A-Z][a-z]+)", angle)}
    return any(m.group(0).lower() not in names for m in rx.finditer(text))


def _named(title):
    """A sentence-case title that names someone or somewhere (NAMED_RX), calendar words left out."""
    import llm_writer
    return not llm_writer.title_case(title) and bool(NAMED_RX.search(CALENDAR_RX.sub("", title)))


def kind_of(title, idea, shape, staging, where="", was=None):
    """"mystery", "claim" or None (no Case File) for a method video. idea = the idea's text (topic - angle, "" = none),
    where = its subreddit ("r/nosleep"); was = the kind it had (directed again: kept while shape and staging allow it)."""
    title, idea, where = str(title or ""), str(idea or ""), str(where or "").strip().lower()
    topic, _, angle = idea.partition(" - ")
    if staging in ("desk", "together"):
        return None
    if shape == "explainer" and staging == "stage":
        return "claim" if was == "claim" or CLAIM_RX.search(title) else None
    if shape != "story" or staging not in STORY_STAGINGS or where in REAL_CASE_SUBS \
            or any(REAL_CASE_RX.search(x) for x in (title, topic)) or MEDIA_RX.search(title) \
            or MEDIA_IDEA_RX.search(idea) or _named(title):
        return None
    if was == "mystery":
        return "mystery"
    horror = where in HORROR_SUBS
    if _said(MYSTERY_RX, f"{title} {topic}", angle) or horror and (_said(MYSTERY_RX, idea, angle)
                                                                   or _said(WEAK_RX, f"{title} {idea}", angle)):
        return "mystery"
    return None


def idea_text(idea):
    """An idea's text as kind_of reads it: "topic - angle"."""
    return " - ".join(x for x in (str(idea.get("topic") or ""), str(idea.get("angle") or "")) if x)


def unnamed(idea):
    """A mystery idea (kind_of told as a story on location) without its own names in topic and angle (strip_names) and
    without the titles that had one (stripped, one read "?"); None for any other idea."""
    if kind_of(idea.get("topic"), idea_text(idea), "story", "on_location", idea.get("where")) != "mystery":
        return None
    return {**idea, **{k: strip_names(idea.get(k)) for k in ("topic", "angle") if idea.get(k)},
            "titles": [t for t in idea.get("titles") or [] if strip_names(t) == t]}


def plan(kind, shots, cta=None):
    """The episode's case_file for a kind_of kind: chapters one a spoken line, counted as the band counts them (_lines),
    from fixed words (no spoilers), the ending, no number yet (given at the first full render)."""
    import sentence_text
    ep = {"cta": cta} if cta else {}
    texts = _texts(ep, shots)
    count = len(texts)
    turn = sentence_text.turn_line([{"text": t} for t in texts])
    last = count - 1
    if kind == "claim":
        claim, known, catch, verdict = CHAPTERS["claim"]
        v = next((i for i in range(last, 0, -1) if VERDICT_RX.search(texts[i])), None)
        v = v if v is not None else next((i for i in range(last, 0, -1) if texts[i].endswith("?")), last)
        c = next((i for i in range(1, v) if re.search(r"(?i)\bthe catch\b", texts[i])), turn if turn and turn < v else None)
        chapters = [claim if i == 0 else verdict if i >= v else catch if c and i >= c else known for i in range(count)]
        ending = "keyword" if cta else "signs"
    else:
        story, signs, twist, end, still = CHAPTERS["mystery"]
        ending = "open" if cta or count and OPEN_RX.search(texts[last]) else "scare"
        third = max(1, round(count / 3))
        chapters = [(still if ending == "open" else end) if i == last and i else twist if turn and i >= turn
                    else signs if i >= third else story for i in range(count)]
    q = question_of(ep, shots) if kind == "claim" else None
    return {"kind": kind, "no": None, "chapters": chapters, "ending": ending,
            "signs": signs_of(texts[q]) if q is not None else None}


def _texts(ep, shots):
    """Each spoken line's words as _lines counts them (brackets out, the keyword line left out)."""
    import igreply
    line_of, count = _lines(ep, shots)
    skip = set(igreply.keyword_shots({**ep, "shots": shots}))
    texts = [""] * count
    for k, s in enumerate(shots):
        if k not in skip and count:
            texts[line_of[k]] += " " + re.sub(r"\[[^\]]*\]", " ", str(s.get("line") or ""))
    return [" ".join(t.split()) for t in texts]


HONOURS = ("Mr", "Mrs", "Ms", "Miss", "Dr", "Sir", "Lady", "Uncle", "Aunt", "Auntie", "Grandpa", "Grandma")
PLACE_NAMES = {"Camp": "the camp", "Lake": "the lake", "Mount": "the mountain", "Mt": "the mountain"}
NOT_NAMES = {"what", "it", "that", "there", "here", "let", "he", "she", "who", "where", "when", "how", "why", "today",
             "tonight", "everyone", "someone", "nobody", "one"}


def strip_names(text):
    """A mystery idea's own names out of its title or angle (the writer invents its own): quoted names, honorific + name
    ("Mr. Pickles", gone; with 's: "the"), "Camp / Lake / Mount + Name" ("the camp"), possessives ("Ella's", "Primus'" -> "the").
    Plain Title Case words stay ("Cave Exploration Horror")."""
    t = re.sub(r"[\"“”][^\"“”]{1,40}[\"“”]", "", str(text or ""))
    t = re.sub(rf"\b(?:{'|'.join(HONOURS)})\.?\s+[A-Z][\w-]*('s\b|')?", lambda m: "the" if m.group(1) else "", t)
    t = re.sub(rf"\b({'|'.join(PLACE_NAMES)})\.?\s+[A-Z][\w-]*", lambda m: PLACE_NAMES[m.group(1)], t)
    t = re.sub(r"\b([A-Z][a-z]+)(?:'s\b|'(?=\s))", lambda m: m.group(0) if m.group(1).lower() in NOT_NAMES else "the", t)
    t = re.sub(r"(?i)\b(the)\s+the\b", r"\1", t)                                 # ("Ella's Lake Doom": "the lake")
    return " ".join(re.sub(r"\s+([,.;:!?])", r"\1", t).split()).lstrip(",.;: ")      # ("Mr. Pickles: ..." -> "...")


# ---- sub-part C: the two-sign ending (claims only) ----

SIGNS_AT = (0.60, 0.70)          # the two signs, their glow included (shares of the height)
BOX_AT = (0.72, 0.77)            # the comment box under them
SIGN_CHIN = 0.58                 # only while every chin on their lines is above this (desk.DESK_CHIN's gap)
SIGN_W, SIGN_X = 0.4, (0.27, 0.73)                   # each sign's width and centre (shares of the width)
SIGN_SIZE, BOX_SIZE = 0.05, 0.032
LIT = ("#5dff9a", "#ff6a8a")                         # the left / right sign lit; dark: the card colour, grey letters
DARK_TEXT, FRAME = "#5a5a70", "#3a3a4a"
KEY_SIZE = 1.3                                       # (run_episode.KEY_SIZE: a key word's caption size)
PAIRS = re.compile(r"(?i)\b(yes or no|true or false|real or fake|myth or fact|fact or myth)\b")
ASKED = re.compile(r"\?\W*$")
NOT_ANSWERS = {"not", "what", "else", "so", "something", "anything", "nothing", "never"}
SIGN_WORD = re.compile(r"[A-Z]+(?: [A-Z]+)?")


def question_of(ep, shots):
    """The last spoken line ending with "?" as _lines counts them (the keyword line never counts: method.label only
    looks at the very last line, which is the keyword's in a keyword video); None without one."""
    texts = _texts(ep, shots)
    return next((i for i in range(len(texts) - 1, -1, -1) if ASKED.search(texts[i])), None)


def signs_of(text):
    """The two answers a question offers, in capitals: "yes or no", "true or false", "real or fake", "myth or fact"
    anywhere in it, or "A or B?" at its end with 1-2 words each ("cats or dogs?", "a bird or a plane?"). None (no signs)
    for any other question ("is it real?")."""
    t = " ".join(str(text or "").split())
    m = PAIRS.search(t)
    if m:
        return [w.upper() for w in m.group(1).split(" or ")]
    head, sep, tail = t.rpartition(" or ")
    if not sep or not ASKED.search(tail):
        return None
    b = re.sub(r"(?i)^(?:an?|the|just)\s+", "", re.sub(r"[?!.\s]+$", "", tail)).split()
    a = re.split(r"[,;:]", head)[-1].split()[-len(b):] if b else []
    a = a[1:] if a and a[0].lower() in ("a", "an", "the") else a
    if not (1 <= len(b) <= 2 and a and all(w.isalpha() for w in a + b)) or {w.lower() for w in a + b} & NOT_ANSWERS:
        return None
    return [" ".join(a).upper(), " ".join(b).upper()]


def caption_low(size):
    """Where the captions sit on the signs' lines (from the bottom, share of the height): under the comment box, as on
    close shots, with room for a key word at KEY_SIZE and its outline."""
    return min(0.15, 1 - BOX_AT[1] - 0.01 - KEY_SIZE * size - 0.006)


def _mentions(shots, ks, word, timing):
    """[((shot, word index), seconds)] every time the first word of `word` is said in the shots ks: the voice's word
    times, else spread by length (as desk._number_at)."""
    import sentence_text
    first, out = word.split()[0].lower(), []
    for n, k in enumerate(ks):
        s = shots[k]
        line = re.sub(r"\[[^\]]*\]", " ", str(s.get("line") or ""))
        toks = list(re.finditer(r"\S+", line))
        wt = sentence_text.word_times(s, len(toks))
        for i, tok in enumerate(toks):
            if re.sub(r"[^a-z]", "", tok.group(0).lower()) == first:
                at = float(wt[i]) if wt else float(s.get("talk") or 0) * tok.start() / max(1, len(line))
                out.append(((n, i), (timing["shots"][k]["f0"] - 1) / timing["fps"] + float(s.get("lead", 0.0)) + at))
    return out


def signs(ep, shots, timing, res, end, chins, cap_size=0.0, log=print):
    """The two signs and the comment box of a claim's question -> (plan, why). plan = {"a", "b", "shots", "words",
    "lit", "fs", "box"}: on from the question line's start to the end of the line after it, each sign lit from its word.
    why = what kept planned signs off (logged; the check names it). (None, None) when none are due: not a claim, the
    video asks for the keyword (its _nokw copy gets them: no cta there), not English, no two answers.
    chins[k] = the lowest chin on shot k (run_episode.shot_chin); cap_size = the captions' size (0: Big sentence text)."""
    import igreply
    cf = ep.get("case_file") if on(ep) else None
    words = cf.get("signs") if cf and cf.get("kind") == "claim" and cf.get("ending") in ("signs", "keyword") else None
    if not (isinstance(words, list) and len(words) == 2 and all(isinstance(w, str) and SIGN_WORD.fullmatch(w)
                                                                 for w in words)) \
            or igreply.cta_of(ep) or (ep.get("_language") or ep.get("language") or "en") != "en":
        return None, None
    W, H = res
    fps = timing["fps"]
    line_of, count = _lines(ep, shots)
    q = question_of(ep, shots)
    ks = [k for k in range(min(len(shots), len(timing["shots"]))) if q is not None and line_of[k] in (q, q + 1)]
    if not ks:                                       # (no question left: nothing to answer)
        return None, None
    start = lambda k: (timing["shots"][k]["f0"] - 1) / fps          # noqa: E731
    fs = min(desk._fit(w, SIGN_SIZE, W * SIGN_W * 0.8, H) for w in words)
    a, b = start(ks[0]), min(end, start(ks[-1]) + timing["shots"][ks[-1]]["n"] / fps)
    why = ("the question is the first line" if q == 0 else
           "too little time before the end" if b - a < 1.5 else
           "her chin comes down into them" if max(chins[k] for k in ks) > SIGN_CHIN else
           "a picture, screen or overlay shares those lines" if any(shots[k].get(x) for k in ks
                                                                    for x in (*desk.BIG, "hud", "texts")) else
           "the captions are too big to go under them" if caption_low(cap_size) < 0.06 else
           "a sign word is too long" if not fs else None)
    if why:
        log(f"  [case file] the two signs left out: {why}")
        return None, why
    qs = [k for k in ks if line_of[k] == q]
    talk_end = max(start(k) + float(shots[k].get("lead", 0.0)) + float(shots[k].get("talk") or 0) for k in qs)
    # the last mention of the second, then the last of the first before it ("Yes, no one agrees. So yes or no?")
    second = (_mentions(shots, qs, words[1], timing) or [((len(qs), 0), talk_end)])[-1]
    first = ([x for x in _mentions(shots, qs, words[0], timing) if x[0] < second[0]] or [(None, second[1])])[-1]
    lit = [min(first[1], b), min(max(first[1], second[1]), b)]
    text = f"{words[0]} or {words[1]}?"
    box = desk._fit(text, BOX_SIZE, W * 0.9 - H * (BOX_AT[1] - BOX_AT[0]) * 1.4, H)
    if not box:
        log("  [case file] the comment box left out: its words are too long")
    return {"a": a, "b": b, "shots": ks, "words": words, "lit": lit, "fs": fs, "box": box,
            "box_at": max(a, min(max(lit) + 0.35, b - 1.2)), "text": text}, None


def sign_lines(plan, res, font="Arial Black"):
    """The signs' and the comment box's ASS events (layers 35-39) for a signs() plan: dark signs (a grey frame, grey
    letters) from the question line's start, each lit (its colour, a glow round it) from its word, then a white pill
    under them typing "YES or NO?" over a second (as overlays' search box)."""
    import overlays
    if not plan:
        return []
    W, H = res
    a, b = plan["a"], plan["b"]
    g = max(1, round(H * 0.006))                     # the glow round a lit sign (inside SIGNS_AT)
    y, h, w = round(H * SIGNS_AT[0]) + g, round(H * (SIGNS_AT[1] - SIGNS_AT[0])) - 2 * g, round(W * SIGN_W)
    out = []
    for word, cx, colour, t in zip(plan["words"], SIGN_X, LIT, plan["lit"]):
        x, cx = round(W * cx) - w // 2, round(W * cx)
        look = f"\\an5\\pos({cx},{y + h // 2})\\fs{plan['fs']}\\bord0\\shad0\\q2"
        out += [desk._box(35, a, b, x - 1, y - 1, w + 2, h + 2, "&H00&", colour=FRAME),
                desk._box(35, a, b, x, y, w, h, "&H00&"),
                f"Dialogue: 36,{overlays._t(a)},{overlays._t(b)},Hud,,0,0,0,,{{{look}\\c{desk._col(DARK_TEXT)}}}"
                f"{desk._esc(word)}"]
        if t < b:
            fade = "\\fad(80,0)"
            out += [desk._box(37, t, b, x - g, y - g, w + 2 * g, h + 2 * g, "&H90&", fade, colour),
                    desk._box(38, t, b, x, y, w, h, "&H00&", fade, colour),
                    f"Dialogue: 39,{overlays._t(t)},{overlays._t(b)},Hud,,0,0,0,,{{{look}\\c{desk._col(desk.CARD_COLOUR)}"
                    f"{fade}}}{desk._esc(word)}"]
    fs, t0, text = plan["box"], plan["box_at"], plan["text"]
    if fs and b - t0 > 0.3:
        bh = round(H * (BOX_AT[1] - BOX_AT[0]))
        tw = fonts.text_width(text, font, fs)       # (mixed case: measured, not 0.68 a letter)
        bw = min(W * 0.9, tw + bh * 1.4)
        x0, y0 = (W - bw) / 2, round(H * BOX_AT[0])
        out.append(f"Dialogue: 35,{overlays._t(t0)},{overlays._t(b)},Hud,,0,0,0,,{{\\an7\\pos({x0:.0f},{y0})\\p1\\bord1"
                   f"\\3c&H00C8C8C8&\\1c&H00FFFFFF&\\shad0\\fad(120,0)}}{overlays._pill(bw, bh, bh / 2)}{{\\p0}}")
        steps = min(len(text), 24)                   # typed in over ~1 s, a few letters at a time
        for k in range(1, steps + 1):
            ta = t0 + 0.15 + (k - 1) / steps
            tb = t0 + 0.15 + k / steps if k < steps else b
            out.append(f"Dialogue: 36,{overlays._t(ta)},{overlays._t(max(tb, ta + 0.01))},Hud,,0,0,0,,{{\\an4"
                       f"\\pos({(W - min(tw, bw - bh)) / 2:.0f},{y0 + bh // 2})\\fs{fs}\\bord0\\shad0\\q2\\c&H00404040&}}"
                       f"{desk._esc(text[:round(len(text) * k / steps)])}")
    return out
