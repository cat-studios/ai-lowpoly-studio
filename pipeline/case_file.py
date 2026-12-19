"""Part 6 Case File: a frame over a method video. Sub-part A: the band at the top ("LAVENDER'S CASE FILE", "CASE 11", the
chapter, "03 / 12", a progress line) drawn as ASS at render size like the captions, and the case number. Plain Python,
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
WEAK_RX = re.compile(r"(?i)\b(?:vanish(?:ed|es|ing)?|disappear(?:ed|ing|s|ance)?|myster\w*)\b")
CLAIM_RX = re.compile(r"(?i)^\s*(?:is|are|does|do|can|did|was|will|should)\b[^?]*\?\s*$|"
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


def plan(kind, shots, cta=None):
    """The episode's case_file for a kind_of kind: chapters one a spoken line, counted as the band counts them (_lines),
    from fixed words (no spoilers), the ending, no number yet (given at the first full render)."""
    import igreply
    import sentence_text
    ep = {"cta": cta} if cta else {}
    line_of, count = _lines(ep, shots)
    skip = set(igreply.keyword_shots({**ep, "shots": shots}))
    texts = [""] * count
    for k, s in enumerate(shots):
        if k not in skip and count:
            texts[line_of[k]] += " " + re.sub(r"\[[^\]]*\]", " ", str(s.get("line") or ""))
    texts = [" ".join(t.split()) for t in texts]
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
    return {"kind": kind, "no": None, "chapters": chapters, "ending": ending, "signs": None}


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
    return " ".join(re.sub(r"\s+([,.;:!?])", r"\1", t).split())
