"""Part 6 Case File: a frame over a method video. Sub-part A: the band at the top ("LAVENDER'S CASE FILE", "CASE 11", the
chapter, "03 / 12", a progress line) drawn as ASS at render size like the captions, and the case number. Plain Python,
no Blender. Everything here is only for an episode with a "case_file" key."""
import json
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
