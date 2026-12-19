"""On-screen game overlays, drawn with the captions (ASS at the render resolution, so they get the same chunky
pixels as the picture). Inspired by game-HUD Reels (2026-11-27), in the studio's own look:

  [meter: stress 99]        a bar with its name and %; written again with a new number it slides there (-10% pops up)
  [count: cookies 0]        a counter that ticks up or down to the new number when written again
  [tag: BOSS: ME]           a corner tag that stays until another tag ([tag: off] hides it) - flip it for a twist
  [label: SNACK-O-MATIC]    a name sign for the shot (a gadget, a place, a new thing)
  [bubble: in...]           a small speech bubble for the shot (breathing, a whisper)
  [sticker: NOM NOM]        a comic sound word for the shot
  [header: STEP 2 / The big question]   a two-line section header at the top (white, then the title's second
                            colour) that stays until the next header ([header: off] hides it) - steps, Top 5, chapters
  [status: NIGHT 1 ok / NIGHT 2 ok]   a small dark tag that fills in while she says the line (ok = a green tick;
                            [status: KISS 77 / 168] counts up) - only beside the sentence text (captions "build")
  [card: NOVEMBER]          a hard cut to one big word on black (red, rough-edged) for about a second, then back
  + sound-word stickers by themselves: every sound effect the video plays shows its word ("BOOM!", "WHOOSH!")

autodirect.parse_directions puts these on the shot as "hud": [{"kind", "name"?, "value"?, "text"?}];
run_episode.write_captions calls events() for the extra ASS styles and lines.
"""
import random
import re

import desktop
import fonts
import phone
import sentence_text

KINDS = {"meter": "meter", "bar": "meter", "battery": "meter", "count": "count", "counter": "count", "score": "count",
         "tag": "tag", "label": "label", "bubble": "bubble", "sticker": "sticker",
         "header": "header", "heading": "header", "section": "header", "chapter": "header",
         "arrow": "arrow", "pov": "pov", "dialog": "dialog", "popup": "dialog", "alert": "dialog",
         "card": "card", "title_card": "card", "interstitial": "card",
         "hp": "hp", "health": "hp", "healthbar": "hp", "risk": "gauge", "gauge": "gauge", "dial": "gauge",
         "search": "search", "google": "search", "status": "status"}
HUD_RX = re.compile(r"\b(meter|bar|battery|count|counter|score|tag|label|bubble|sticker|header|heading|section|"
                    r"chapter|arrow|pov|dialog|popup|alert|card|title_card|interstitial|hp|health|healthbar|risk|gauge|"
                    r"dial|search|google|status)\s*:\s*([^,\]]+)", re.I)
# over a character's head (2026-12-05, from a cosy life-sim Reel): "[hp: 100]" / "[hp: ratboy 40]" a green "HP : 100"
# bar, "[risk: high]" / "[gauge: fear 70]" a half-circle dial with a needle; they follow the head on screen
# (Blender writes where it is: timing shots' "head") and stay until changed or "off"
HEAD_KINDS = ("hp", "gauge")
LEVELS = {"none": 0, "zero": 0, "tiny": 10, "low": 20, "some": 35, "medium": 50, "mid": 50, "moderate": 50,
          "high": 80, "very high": 90, "huge": 90, "max": 100, "extreme": 100, "maximum": 100}
METER_MAX = 999        # a meter can go past 100 % ("FEAR 140%", "200%"): the bar runs out past its track
POV_SECONDS = 4.0      # the POV card at the start (it replaces the title card)
OFF = ("off", "none", "hide")
HEADER_SIZE = 0.034    # the header's first line (share of the height); the second line is HEADER_SUB times that
HEADER_SUB = 1.2
# meters where a HIGH number is bad (shown red when high, green when low); others are green when high
BAD_METERS = set("""stress anger angry hunger hungry chaos danger panic fear scared worry anxiety tired tiredness sleepy
boredom bored mess messy cringe heat pain sadness embarrassment awkward drama sus""".split())
STICKER_WORDS = {"boom": "BOOM!", "pop": "POP!", "boing": "BOING!", "jump": "HOP!", "coin": "CHING!", "ding": "DING!",
                 "tada": "TA-DA!", "whoosh": "WHOOSH!", "hiss": "HSSS!", "stomp": "THUD!", "laser": "ZAP!",
                 "fail": "WOMP WOMP", "buzz": "BZZT!", "meow": "NYA!", "click": "CLICK!", "sparkle": "SHINE!"}
CLOSE = ("closeup", "dramatic", "macro", "selfie", "pov", "fisheye", "dutch", "worm", "top")      # her face fills the middle there: the name sign goes lower
STICKER_COLORS = ["#ffe14d", "#6fe3ff", "#ff8ad8", "#9dff6a"]
TWEEN = 0.6            # seconds a meter / counter takes to reach its new number
STEPS = 6
STICKER_GAP = 1.2      # at most one sound sticker every this many seconds
MAX_STICKERS = 10
CARD_SECONDS = 1.1     # a [card: WORD] covers the start of its shot this long (or the whole shot when shorter)
CARD_COLOR = "#e3201b"
CARD_FONT = "Impact"   # tall and blocky; the rough edges come from the layers in _card
STATUS_COLOR = "#36d6c3"
STATUS_Y = {True: 0.06, False: 0.62}       # its top (share of H) while the sentence text sits low / at the top
STATUS_SIZE = 0.032    # bigger than the other HUD text (0.024): it has to be read on a phone while she talks
STATUS_COUNT = 0.8     # seconds "KISS 77 / 168" counts up from 0
# the end of a status part: "ok" (drawn as a tick), or the numbers it counts
STATUS_OK = re.compile(r"(?:\s*[✓✔✅]\ufe0f?|\s+(?:OK|DONE))$")
STATUS_OF = re.compile(r"\s(\d+) / (\d+)$")


def _status_parts(body):
    """"night 1 ok / kiss 77/168" -> ["NIGHT 1 OK", "KISS 77 / 168"]: a "/" between two numbers doesn't split. Too long:
    the name is cut, not the numbers or the ok at its end. Emoji go, and so do parts with nothing to read."""
    body = sentence_text.EMOJI.sub(lambda m: m[0] if m[0] in "✓✔✅" else "", body)
    body = re.sub(r"(\d)\s*/\s*(?=\d)", "\\1\0", re.sub(r"[_\s]+", " ", body).upper())
    out = []
    for p in re.split(r"[/|]", body):
        p = p.replace("\0", " / ").strip()
        ok = STATUS_OK.search(p)
        of = STATUS_OF.search(p[:ok.start()] if ok else p)
        end = p[(of or ok).start():] if of or ok else ""
        name = sentence_text.EMOJI.sub("", p[:len(p) - len(end)])[:max(0, 24 - len(end))].strip()
        if any(c.isalnum() for c in name + (of[0] if of else "")):
            out.append((name + end).strip())
    return out[:3]


def parse(inner):
    """'[meter: stress 99, count: pats 0, happy]' -> ([hud items], the bracket text without them)."""
    items = []
    for m in list(HUD_RX.finditer(inner)):
        kind, body = KINDS[m.group(1).lower()], m.group(2).strip()
        if kind in ("meter", "count"):
            n = re.match(r"^(.*?)[\s_]*(-?\d[\d.]*)\s*%?$", body)
            if not n or not n.group(1).strip():
                continue
            try:
                val = float(n.group(2))
            except ValueError:
                continue
            name = re.sub(r"[_\s]+", " ", n.group(1)).strip().upper()[:16]
            if kind == "meter":
                val = max(0.0, min(float(METER_MAX), val))
            item = {"kind": kind, "name": name, "value": round(val) if kind == "count" else val}
            if m.group(1).lower() == "battery":
                item["look"] = "battery"         # a big battery icon at the top ("YOU 12%" -> 100%)
            items.append(item)
        elif kind in HEAD_KINDS:                 # "[hp: 100]", "[hp: ratboy 40]", "[risk: high]", "[gauge: fear 70]"
            b = re.sub(r"[_\s]+", " ", body).strip().lower()
            who, name, val = None, ("RISK" if m.group(1).lower() == "risk" else "") if kind == "gauge" else "HP", None
            if b in OFF:
                items.append({"kind": kind, "who": None, "name": name, "value": None})
                continue
            n = re.match(r"^(.*?)\s*(-?\d[\d.]*)\s*%?$", b)
            if n:
                rest, val = n.group(1).strip(), float(n.group(2))
            else:
                lv = next((k for k in sorted(LEVELS, key=len, reverse=True) if b.endswith(k)), None)
                if lv is None:
                    continue
                rest, val = b[:-len(lv)].strip(), float(LEVELS[lv])
            if rest.endswith(" off") or rest in OFF:
                val = None
            if rest:                               # the first word: whose head ("ratboy 40"), else the dial's name
                words = rest.split()
                if kind == "hp" or len(words) > 1:
                    who = re.sub(r"[^a-z0-9_]", "", words[0]) or None
                    words = words[1:]
                if kind == "gauge" and words:
                    name = " ".join(words).upper()[:10]
            items.append({"kind": kind, "who": who, "name": name or "RISK",
                          "value": None if val is None else max(0.0, min(100.0 if kind == "gauge" else 999.0, val))})
        elif kind == "dialog":                   # "[dialog: Shut down? / All open windows will be closed.]"
            parts = [re.sub(r"\s+", " ", x.replace("_", " ")).strip() for x in re.split(r"\s*[/|]\s*", body, maxsplit=1)]
            if parts[0]:
                items.append({"kind": kind, "text": parts[0][:28], "sub": (parts[1] if len(parts) > 1 else "")[:90]})
        elif kind == "pov":                      # "[pov: your AI host / wants to play a game]" (2nd part highlighted)
            parts = [re.sub(r"\s+", " ", x.replace("_", " ")).strip() for x in re.split(r"\s*[/|]\s*", body, maxsplit=1)]
            parts[0] = re.sub(r"^pov\s*:?\s*", "", parts[0], flags=re.I)
            if parts[0] or len(parts) > 1:
                items.append({"kind": kind, "text": parts[0][:60], "sub": (parts[1] if len(parts) > 1 else "")[:60]})
        elif kind == "header":
            parts = [re.sub(r"\s+", " ", x.replace("_", " ")).strip(" -")
                     for x in re.split(r"\s*[/|]\s*|\s+-\s+", body, maxsplit=1)]
            if len(parts) == 1 and ":" in parts[0]:             # "Number 5: blue whale"
                parts = [x.strip() for x in parts[0].split(":", 1)]
            if parts[0]:
                items.append({"kind": kind, "text": parts[0][:24], "sub": (parts[1] if len(parts) > 1 else "")[:28]})
        elif kind == "search":                   # "[search: what is eggnog actually made of]" - a whole question
            text = re.sub(r"\s+", " ", body.replace("_", " ")).strip()[:44]
            if text:
                items.append({"kind": kind, "text": text})
        elif kind == "status":
            parts = _status_parts(body)
            if parts:
                items.append({"kind": kind, "parts": parts})
        else:
            text = re.sub(r"\s+", " ", body.replace("_", " ")).strip()[:28]
            if text:
                items.append({"kind": kind, "text": text})
    return items, HUD_RX.sub("", inner)


def _c(hexs):
    h = str(hexs or "").lstrip("#")
    if not re.fullmatch(r"[0-9a-fA-F]{6}", h):        # a colour typed in Settings that isn't #rrggbb
        h = "ffffff"
    return f"&H00{h[4:6]}{h[2:4]}{h[0:2]}".upper()


def meter_color(name, v):
    """Green / yellow / red by the value, the right way round for the meter (stress 99 = red, energy 99 = green)."""
    bad = any(w in BAD_METERS for w in name.lower().split())
    good_share = (100 - v) if bad else v
    return "#5fe36a" if good_share >= 60 else "#ffd23f" if good_share >= 30 else "#ff5a5a"


def _off(lines, boxes, pictures, floats=False):
    """An overlay's lines without the time a picture on cue (run_episode.text_boxes: [(from, to, left, top, right, bottom,
    floats?)]) lies on one of its boxes (left, top, right, bottom; shares of the frame). floats: any floating one counts."""
    for p0, p1, pl, pt, pr, pb, loose in pictures:
        if not (loose and floats or any(l < pr and r > pl and t < pb and b > pt for l, t, r, b in boxes)):
            continue
        out = []
        for line in lines:
            layer, a, b, rest = line.split(",", 3)
            a, b = (sum(float(v) * k for v, k in zip(x.split(":"), (3600, 60, 1))) for x in (a, b))
            if b <= p0 or a >= p1:
                out.append(line)
                continue
            out += [f"{layer},{_t(x)},{_t(y)},{rest}" for x, y in ((a, p0), (p1, b)) if y - x >= min(0.2, b - a)]     # (no blink)
        lines = out
    return lines


def styles(res, font, shadow):
    """Extra ASS styles: tag box, label sign, bubble, sticker, section header, HUD text."""
    H = res[1]
    sz = lambda f: max(4, round(H * f))  # noqa: E731
    return [
        f"Style: Hud,{font},{sz(0.024)},&H00FFFFFF,&H00FFFFFF,{shadow},{shadow},-1,0,0,0,100,100,0,0,1,1,0,7,0,0,0,1",
        f"Style: Tag,{font},{sz(0.024)},&H00FFFFFF,&H00FFFFFF,&H00302040,&H00302040,-1,0,0,0,100,100,0,0,3,2,0,7,0,0,0,1",
        f"Style: Label,{font},{sz(0.040)},&H00FFFFFF,&H00FFFFFF,&H001E6EF0,&H001E6EF0,-1,0,0,0,100,100,0,0,3,3,0,5,0,0,0,1",
        f"Style: Bubble,{font},{sz(0.032)},&H00302040,&H00302040,&H00FFFFFF,&H00FFFFFF,-1,0,0,0,100,100,0,0,3,3,0,5,0,0,0,1",
        f"Style: Header,{font},{sz(HEADER_SIZE)},&H00FFFFFF,&H00FFFFFF,{shadow},{shadow},-1,0,0,0,100,100,1,0,1,"
        f"{max(1, round(H / 240))},1,8,0,0,0,1",
        f"Style: Sticker,{font},{sz(0.058)},&H00FFFFFF,&H00FFFFFF,{shadow},{shadow},-1,0,0,0,100,100,1,0,1,{max(1, round(H / 160))},0,5,0,0,0,1",
    ]


def _t(t):
    t = max(0.0, t)
    return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"


def _rect(w, h):
    return f"m 0 0 l {w} 0 {w} {h} 0 {h}"


def _bar(x, y, w, h, v, col, a, b):
    """The meter's bar: a dark track with an outline, the coloured fill over it (past 100 % it runs out of the
    track, up to 1.8x its length)."""
    fill = max(0, round(w * min(v, 180) / 100))
    out = [f"Dialogue: 4,{_t(a)},{_t(b)},Hud,,0,0,0,,{{\\an7\\pos({x},{y})\\p1\\bord1\\3c&H00302040&\\1c&H00403030&}}"
           f"{_rect(w, h)}{{\\p0}}"]
    if fill:
        out.append(f"Dialogue: 5,{_t(a)},{_t(b)},Hud,,0,0,0,,{{\\an7\\pos({x},{y})\\p1\\bord0\\1c{_c(col)}&}}"
                   f"{_rect(fill, h)}{{\\p0}}")
    return out


def _timeline(shots, timing, lead_default):
    """[(time, shot index, hud items)] for the shots that change something, with each shot's start/end/lead."""
    fps = timing["fps"]
    out = []
    for i, (s, tm) in enumerate(zip(shots, timing["shots"])):
        a = (tm["f0"] - 1) / fps
        b = (tm["f0"] - 1 + tm["n"]) / fps
        out.append((a, b, float(s.get("lead", lead_default)), s.get("hud") or [], s.get("camera")))
    return out


def events(shots, timing, res, total, stop_at, stickers=(), lead_default=0.15, seed=0, title_end=0.0,
           header_colors=("#f0f0f0", "#f0e060"), text_low=(), no_tag=(), font="Arial Black",
           faces=(), pictures=(), band=0.0):
    """The ASS Dialogue lines for every overlay in the video. stop_at = when the end card starts (the HUD goes then).
    title_end: when the title card goes - a header waits for it (both sit at the top). header_colors: the title's.
    text_low: [(seconds, low)] = where each block of sentence text sits from then on (a status tag goes elsewhere).
    no_tag: the shots (indices) with no room for a status tag. faces: run_episode.text_boxes - a status tag keeps off.
    pictures: the pictures on cue (_off): what goes on past its own line is away while one lies on it.
    band: a Case File's band ends there (share of H): a status tag at the top goes under it."""
    W, H = res
    rng = random.Random(seed)
    lines = []
    tl = _timeline(shots, timing, lead_default)
    meters, counts = {}, {}            # name -> [(time, value)] in order
    tags = []                          # [(time, text or "")]
    tagged = set()                     # shots whose script line has its status tag
    headers = []                       # [(time, text, sub)] - text "" = off
    batteries = {}                     # name -> [(time, value)]: the big battery icon
    pov_bottom = 0
    heads = {}                         # (kind, who) -> [(time, value or None, name)]: HP bars / risk dials over a head
    for i, (a, b, lead, hud, cam) in enumerate(tl):
        at = a + min(lead, 0.4)
        for h in hud:
            k = h["kind"]
            if k == "meter" and h.get("look") == "battery":
                batteries.setdefault(h["name"], []).append((at, float(h["value"])))
            elif k == "meter":
                meters.setdefault(h["name"], []).append((at, float(h["value"])))
            elif k == "arrow":
                lines += _arrow(h["text"], W, H, at, min(b, at + 3.0))
            elif k == "dialog":
                lines += desktop.dialog(h, W, H, at, min(b, at + 3.5))
            elif k == "search":
                lines += _off(_search(h["text"], W, H, at, min(stop_at, b + 0.6, at + SEARCH_SECONDS)),
                              [(0.05, 0.06, 0.95, 0.11)], pictures)
            elif k == "pov":
                pov_lines, pov_bottom = _pov(h, W, H, a, min(stop_at, a + POV_SECONDS), header_colors[1])
                lines += pov_lines
            elif k == "count":
                counts.setdefault(h["name"], []).append((at, int(h["value"])))
            elif k == "tag":
                tags.append((at, "" if h["text"].lower() in OFF else h["text"].upper()))
            elif k == "header":
                off = h["text"].lower() in OFF
                headers.append((max(at, title_end), "" if off else h["text"].upper(),
                                "" if off else str(h.get("sub") or "").upper()))
            elif k == "label":
                end = min(b, at + 2.6)
                rot = rng.choice((-5, -3, 3, 5))
                lines.append(f"Dialogue: 6,{_t(at)},{_t(end)},Label,,0,0,0,,{{\\pos({W // 2},{round(H * (0.62 if cam in CLOSE else 0.47))})"
                             f"\\frz{rot}\\fscx40\\fscy40\\t(0,120,\\fscx112\\fscy112)\\t(120,220,\\fscx100\\fscy100)"
                             f"\\fad(0,120)}}{_esc(h['text'].upper())}")
            elif k == "bubble":
                end = min(b, at + 2.2)
                lines.append(f"Dialogue: 6,{_t(at)},{_t(end)},Bubble,,0,0,0,,{{\\pos({round(W * 0.66)},{round(H * 0.27)})"
                             f"\\fscx50\\fscy50\\t(0,120,\\fscx100\\fscy100)\\fad(60,120)}}{_esc(h['text'].lower())}")
            elif k == "sticker":
                stickers = list(stickers) + [(h["text"].upper(), at + 0.25)]
            elif k == "status":                  # for the whole script line: its shots share a beat_group
                j, g = i, shots[i].get("beat_group")
                while g is not None and j + 1 < len(shots) and shots[j + 1].get("beat_group") == g:
                    j += 1
                if h is not next(x for x in hud if x["kind"] == k) or i in tagged:
                    continue                         # its parts are in the line's one tag already
                tagged.update(range(i, j + 1))
                parts = [p for x in tl[i:j + 1] for y in x[3] if y["kind"] == k for p in y["parts"]][:3]
                said = tl[j][0] + tl[j][2] + float(shots[j].get("talk") or 0)
                hide = [tl[n][:2] for n in range(i, j + 1) if n in no_tag or tl[n][4] == "macro"]
                lines += _status(parts, a + lead, said, min(stop_at, tl[j][1] - 0.01), text_low, hide, W, H, font,
                                 [tl[n][0] for n in range(i + 1, j + 1)], faces, band)
            elif k == "card":                    # a hard cut: from the shot's very start, not after the lead
                lines += _card(h["text"], W, H, a, min(b, a + CARD_SECONDS), rng)
            elif k in HEAD_KINDS:
                heads.setdefault((k, h.get("who") or "main"), []).append((at, h.get("value"), h.get("name")))
    lines += _off(_headers(headers, W, H, stop_at, header_colors), [(0.04, 0.06, 0.96, 0.15)], pictures, floats=True)
    lines += head_hud(heads, timing, W, H, stop_at, pictures)
    y = round(H * 0.165)
    pov_end = min(stop_at, POV_SECONDS) if pov_bottom else 0
    early = [t for pts in list(meters.values()) + list(counts.values()) for t, _ in pts[:1]] + [t for t, _ in tags[:1]]
    if any(t < pov_end for t in early):        # something in the column shows while the POV card is up: under it
        y = max(y, round(pov_bottom + H * 0.03))
    top_free = not headers                     # no headers: a battery takes the top once the title / POV has gone
    for name, pts in list(batteries.items()):
        if top_free:
            lines += _off(_battery(name, pts if pts[0][0] >= title_end else [(title_end, pts[0][1])] + pts[1:],
                                   W, H, stop_at, round(H * 0.075)), [(0.3, 0.04, 0.7, 0.145)], pictures)
            batteries.pop(name)
            top_free = False
    gap = round(H * 0.012)
    if tags:                                       # the corner tag: until the next tag (or "off")
        for k, (t0, text) in enumerate(tags):
            t1 = tags[k + 1][0] if k + 1 < len(tags) else stop_at
            if text and t1 > t0:
                pop = "\\fscx70\\fscy70\\t(0,120,\\fscx100\\fscy100)" if k else ""
                lines += _off([f"Dialogue: 6,{_t(t0)},{_t(t1)},Tag,,0,0,0,,{{\\pos({round(W * 0.05)},{y}){pop}}}"
                               f"{_esc(text)}"], [(0.04, y / H - 0.01, 0.06 + 0.029 * len(text), y / H + 0.035)], pictures)
        y += round(H * 0.045)
    bw, bh = round(W * 0.30), max(3, round(H * 0.018))
    for name, pts in meters.items():               # meters: label + bar + %, sliding to each new value
        lab_y, bar_y = y, y + round(H * 0.026)
        x = round(W * 0.05)
        prev, n0 = None, len(lines)
        for k, (t0, v) in enumerate(pts):
            t1 = pts[k + 1][0] if k + 1 < len(pts) else stop_at
            if t1 <= t0:
                continue
            frm = prev if prev is not None else v
            steps = STEPS if prev is not None and abs(v - frm) > 0.5 else 1
            dt = min(TWEEN, (t1 - t0) * 0.8) / steps
            for s in range(steps):
                u = (s + 1) / steps
                val = frm + (v - frm) * u
                a = t0 + s * dt
                bb = t0 + (s + 1) * dt if s < steps - 1 else t1
                col = meter_color(name, val)
                lines += _bar(x, bar_y, bw, bh, val, col, a, bb)
                over = "\\fscx130\\fscy130" if val > 100 else ""       # past 100 %: bigger, past the bar's end
                lines.append(f"Dialogue: 5,{_t(a)},{_t(bb)},Hud,,0,0,0,,{{\\an7\\pos({x + max(bw, round(bw * min(val, 180) / 100)) + round(W * 0.02)},"
                             f"{bar_y - round(bh * 0.25)})\\c{_c(col)}&{over}}}{round(val)}%")
            lines.append(f"Dialogue: 5,{_t(t0 if prev is not None else t0)},{_t(t1)},Hud,,0,0,0,,"
                         f"{{\\an7\\pos({x},{lab_y})\\fscx85\\fscy85}}{_esc(name)}")
            if prev is not None and round(v - prev):   # "-10%" floats up from the bar
                d = round(v - prev)
                px, py = x + bw + round(W * 0.14), bar_y
                lines.append(f"Dialogue: 7,{_t(t0)},{_t(t0 + 1.0)},Hud,,0,0,0,,{{\\an7\\move({px},{py},{px},"
                             f"{py - round(H * 0.04)})\\fad(0,350)\\c{_c(meter_color(name, v))}&}}"
                             f"{'+' if d > 0 else ''}{d}%")
            prev = v
        right = 0.05 + max(0.3 * max(100, *(min(v, 180) for _, v in pts)) / 100 + 0.16, 0.025 * len(name))
        lines[n0:] = _off(lines[n0:], [(0.04, y / H, right, (y + bh) / H + 0.03)], pictures)
        y += round(H * 0.06) + gap
    for name, pts in counts.items():               # counters: NAME 0 -> 397, ticking
        x = round(W * 0.05)
        prev, n0 = None, len(lines)
        for k, (t0, v) in enumerate(pts):
            t1 = pts[k + 1][0] if k + 1 < len(pts) else stop_at
            if t1 <= t0:
                continue
            frm = prev if prev is not None else v
            steps = STEPS if prev is not None and v != frm else 1
            dt = min(TWEEN, (t1 - t0) * 0.8) / steps
            for s in range(steps):
                val = round(frm + (v - frm) * (s + 1) / steps)
                a = t0 + s * dt
                bb = t0 + (s + 1) * dt if s < steps - 1 else t1
                pop = "\\fscx125\\fscy125\\t(0,150,\\fscx100\\fscy100)" if prev is not None and s == steps - 1 else ""
                lines.append(f"Dialogue: 5,{_t(a)},{_t(bb)},Hud,,0,0,0,,{{\\an7\\pos({x},{y}){pop}\\fscx120\\fscy120}}"
                             f"{{\\c{_c('#ffd23f')}&}}{_esc(name)} {{\\c&H00FFFFFF&}}{val:,}")
            prev = v
        right = 0.06 + 0.035 * (len(name) + 1 + max(len(f"{v:,}") for _, v in pts))
        lines[n0:] = _off(lines[n0:], [(0.04, y / H, right, y / H + 0.04)], pictures)
        y += round(H * 0.045)
    for name, pts in batteries.items():           # big batteries, centred, under the rest
        lines += _off(_battery(name, pts, W, H, stop_at, y + round(H * 0.03)), [(0.3, y / H - 0.005, 0.7, y / H + 0.1)], pictures)
        y += round(H * 0.11)
    last, n = -99.0, 0
    for text, at in sorted(stickers, key=lambda x: x[1]):          # comic sound words
        if at - last < STICKER_GAP or n >= MAX_STICKERS or at >= stop_at:
            continue
        last, n = at, n + 1
        side = rng.random() < 0.5
        px = round(W * (rng.uniform(0.22, 0.40) if side else rng.uniform(0.60, 0.78)))
        py = round(H * rng.uniform(0.33, 0.46))
        col = STICKER_COLORS[n % len(STICKER_COLORS)]
        rot = rng.choice((-12, -8, -5, 5, 8, 12))
        size = "\\fscx80\\fscy80" if len(text) > 7 else ""
        lines.append(f"Dialogue: 7,{_t(at)},{_t(min(total, at + 0.85))},Sticker,,0,0,0,,{{\\pos({px},{py})\\frz{rot}"
                     f"\\c{_c(col)}&\\fscx30\\fscy30\\t(0,110,\\fscx115\\fscy115)\\t(110,200,\\fscx100\\fscy100)"
                     f"\\fad(0,180){size}}}{_esc(text)}")
    return lines


def _head_at(timing, who, t):
    """(x, y) in pixels-as-shares of the point over `who`'s head at time t (from Blender's samples in the shot), or
    None when it isn't known (a storyboard, an older render, off screen)."""
    fps = timing["fps"]
    for tm in timing["shots"]:
        a = (tm["f0"] - 1) / fps
        if a <= t < a + tm["n"] / fps:
            pts = ((tm.get("head") or {}).get(who) or (tm.get("head") or {}).get("main") if who == "main"
                   else (tm.get("head") or {}).get(who))
            if not pts:
                return None
            fr = (t - a) * fps
            best = min(pts, key=lambda p: abs(p[0] - fr))
            return best[1], best[2]
    return None


HEAD_STEP = 0.125      # the HUD moves with the head in steps this long (Blender samples every 3 frames)


def head_hud(heads, timing, W, H, stop_at, pictures=()):
    """The ASS lines for every HP bar / risk dial: each stays from its time to the next change of it ("off" = gone),
    its number sliding over TWEEN, drawn every HEAD_STEP at the head's place (a dial sits over an HP bar of the
    same head). Without head positions: centred near the top."""
    out = []
    has_hp = {who for (k, who) in heads if k == "hp"}
    for (kind, who), pts in heads.items():
        mine, at_ = [], []                             # at_: (from, to, its box)
        for k, (t0, v, name) in enumerate(pts):
            t1 = pts[k + 1][0] if k + 1 < len(pts) else stop_at
            if v is None or t1 <= t0:
                continue
            prev = next((p[1] for p in reversed(pts[:k]) if p[1] is not None), None)
            frm = v if prev is None else prev
            t = t0
            while t < t1 - 1e-3:
                te = min(t1, t + HEAD_STEP)
                u = min(1.0, (t - t0) / TWEEN) if frm != v else 1.0
                val = frm + (v - frm) * u
                at = _head_at(timing, who, (t + te) / 2)
                if at is None:
                    ax, ay = W / 2, H * 0.2
                else:
                    ax = min(max(at[0], 0.2), 0.8) * W
                    ay = min(max(at[1], 0.17 if kind == "hp" else 0.12), 0.62) * H
                if kind == "gauge" and who in has_hp:
                    ay -= H * 0.05                     # over the HP bar
                mine += (_hp if kind == "hp" else _gauge)(round(ax), round(ay), val, name, W, H, t, te)
                at_.append((t, te, (ax / W - 0.11, ay / H - 0.05, ax / W + 0.11, ay / H)))
                t = te
        for p in pictures:
            mine = _off(mine, [box for a, b, box in at_ if a < p[1] and b > p[0]], [p])
        out += mine
    return out


def _hp(x, y, v, name, W, H, a, b):
    """"HP : 100" over a green bar, centred on x, the bar's bottom at y."""
    bw, bh = round(W * 0.2), max(3, round(H * 0.012))
    col = "#5fe36a" if v >= 50 else "#ffd23f" if v >= 25 else "#ff5a5a"
    fill = max(0, round(bw * min(v, 100) / 100))
    out = [f"Dialogue: 4,{_t(a)},{_t(b)},Hud,,0,0,0,,{{\\an7\\pos({x - bw // 2},{y - bh})\\p1\\bord1"
           f"\\3c&H00FFFFFF&\\1c&H00303030&}}{_rect(bw, bh)}{{\\p0}}"]
    if fill:
        out.append(f"Dialogue: 5,{_t(a)},{_t(b)},Hud,,0,0,0,,{{\\an7\\pos({x - bw // 2},{y - bh})\\p1\\bord0"
                   f"\\1c{_c(col)}&}}{_rect(fill, bh)}{{\\p0}}")
    out.append(f"Dialogue: 5,{_t(a)},{_t(b)},Hud,,0,0,0,,{{\\an2\\pos({x},{y - bh - max(1, H // 200)})"
               f"\\fscx90\\fscy90}}{_esc(name or 'HP')} : {round(v)}")
    return out


def _arc(cx, cy, r, a0, a1, n=12):
    import math
    return [(round(cx + r * math.cos(a0 + (a1 - a0) * i / n), 1), round(cy - r * math.sin(a0 + (a1 - a0) * i / n), 1))
            for i in range(n + 1)]


def _poly(pts):
    return "m " + " ".join(f"{p[0]} {p[1]}" + (" l" if i == 0 else "") for i, p in enumerate(pts))


def _gauge(x, y, v, name, W, H, a, b):
    """A white half-circle dial (green -> yellow -> red band round the rim), a needle for v (0 = left, 100 = right)
    and its name under the pivot, the dial's flat bottom at y."""
    import math
    r = round(H * 0.045)
    out = []
    disc = _arc(0, 0, r, 0, math.pi, 16)
    out.append(f"Dialogue: 4,{_t(a)},{_t(b)},Hud,,0,0,0,,{{\\an7\\pos({x},{y})\\p1\\bord1\\3c&H00302020&"
               f"\\1c&H00F4F4F4&}}{_poly(disc)}{{\\p0}}")
    for k, col in enumerate(("#5fe36a", "#ffd23f", "#ff5a5a")):        # the coloured band, right (high) = red
        a0, a1 = math.pi * (1 - (k + 1) / 3), math.pi * (1 - k / 3)
        band = _arc(0, 0, r * 0.92, a0, a1, 5) + list(reversed(_arc(0, 0, r * 0.72, a0, a1, 5)))
        out.append(f"Dialogue: 5,{_t(a)},{_t(b)},Hud,,0,0,0,,{{\\an7\\pos({x},{y})\\p1\\bord0\\1c{_c(col)}&}}"
                   f"{_poly(band)}{{\\p0}}")
    ang = math.pi * (1 - min(100.0, max(0.0, v)) / 100)
    tip = (round(r * 0.85 * math.cos(ang), 1), round(-r * 0.85 * math.sin(ang), 1))
    side = (round(r * 0.08 * math.cos(ang + math.pi / 2), 1), round(-r * 0.08 * math.sin(ang + math.pi / 2), 1))
    needle = [(side[0], side[1]), tip, (-side[0], -side[1])]
    out.append(f"Dialogue: 6,{_t(a)},{_t(b)},Hud,,0,0,0,,{{\\an7\\pos({x},{y})\\p1\\bord0\\1c&H00302020&}}"
               f"{_poly(needle)}{{\\p0}}")
    out.append(f"Dialogue: 6,{_t(a)},{_t(b)},Hud,,0,0,0,,{{\\an2\\pos({x},{y - 1})\\bord0\\shad0"
               f"\\c&H00302020&\\fscx75\\fscy75}}{_esc((name or 'RISK').title())}")
    return out


def _fit(s, size, W):
    """A smaller size tag when the text would be wider than the frame (like the captions), else ""."""
    wide = 0.68 * size * len(s)
    return "\\fs" + str(max(4, int(size * W * 0.9 / wide))) if wide > W * 0.9 else ""


def _headers(headers, W, H, stop_at, colors):
    """The section header at the top: until the next one / "off" / the end card; it pops in when it changes."""
    out = []
    base = max(4, round(H * HEADER_SIZE))
    sub_size = round(base * HEADER_SUB)
    for k, (t0, text, sub) in enumerate(headers):
        t1 = next((t for t, *_ in headers[k + 1:] if t > t0), stop_at)
        if not text or t1 - t0 < 0.2:
            continue
        same = k > 0 and headers[k - 1][1] == text and headers[k - 1][2] == sub
        pop = "" if same else "\\fscx60\\fscy60\\t(0,110,\\fscx108\\fscy108)\\t(110,200,\\fscx100\\fscy100)"
        body = "{" + _fit(text, base, W) + "\\c" + _c(colors[0]) + "&}" + _esc(text)
        if sub:
            body += "\\N{\\fs" + str(sub_size) + _fit(sub, sub_size, W) + "\\c" + _c(colors[1]) + "&}" + _esc(sub)
        out.append(f"Dialogue: 6,{_t(t0)},{_t(t1)},Header,,0,0,0,,{{\\an8\\pos({W // 2},{round(H * 0.06)}){pop}"
                   f"\\fad({0 if same else 60},120)}}{body}")
    return out


def _battery(name, pts, W, H, stop_at, y):
    """A big battery at the top middle ("YOU" above it, the % inside): it fills (or drains) to each new value,
    green / yellow / red by the charge (the comfort Reel: "YOU 12%" -> back to 100%)."""
    out = []
    bw, bh = round(W * 0.30), round(H * 0.06)
    x = (W - bw) // 2
    nub_w, nub_h = max(2, round(bw * 0.06)), round(bh * 0.45)
    pad = max(1, round(bh * 0.12))
    prev = None
    t_first = pts[0][0]
    out.append(f"Dialogue: 5,{_t(t_first)},{_t(stop_at)},Hud,,0,0,0,,{{\\an2\\pos({W // 2},{y - pad})}}{_esc(name)}")
    out.append(f"Dialogue: 4,{_t(t_first)},{_t(stop_at)},Hud,,0,0,0,,{{\\an7\\pos({x},{y})\\p1\\bord{pad}"
               f"\\3c&H00FFFFFF&\\1c&H00302020&}}{_rect(bw, bh)}{{\\p0}}")
    out.append(f"Dialogue: 4,{_t(t_first)},{_t(stop_at)},Hud,,0,0,0,,{{\\an7\\pos({x + bw + pad},{y + (bh - nub_h) // 2})"
               f"\\p1\\bord0\\1c&H00FFFFFF&}}{_rect(nub_w, nub_h)}{{\\p0}}")
    for k, (t0, v) in enumerate(pts):
        t1 = pts[k + 1][0] if k + 1 < len(pts) else stop_at
        if t1 <= t0:
            continue
        frm = prev if prev is not None else v
        steps = STEPS * 2 if prev is not None and abs(v - frm) > 0.5 else 1
        dt = min(TWEEN * 2, (t1 - t0) * 0.8) / steps
        for st in range(steps):
            val = max(0.0, min(100.0, frm + (v - frm) * (st + 1) / steps))
            a = t0 + st * dt
            bb = t0 + (st + 1) * dt if st < steps - 1 else t1
            col = "#5fe36a" if val >= 60 else "#ffd23f" if val >= 25 else "#ff5a5a"
            fill = round((bw - 2 * pad) * val / 100)
            if fill:
                out.append(f"Dialogue: 5,{_t(a)},{_t(bb)},Hud,,0,0,0,,{{\\an7\\pos({x + pad},{y + pad})\\p1\\bord0"
                           f"\\1c{_c(col)}&}}{_rect(fill, bh - 2 * pad)}{{\\p0}}")
            out.append(f"Dialogue: 6,{_t(a)},{_t(bb)},Hud,,0,0,0,,{{\\an5\\pos({W // 2},{y + bh // 2})\\fscx130\\fscy130"
                       f"\\bord1}}{round(val)}%")
        prev = v
    return out


def _arrow(text, W, H, a, b):
    """A label with an arrow pointing down at something in the picture ("MIKA'S HOUSE" over a house)."""
    x, y = round(W * 0.68), round(H * 0.36)
    aw, ah = round(W * 0.07), round(H * 0.05)
    shape = (f"m {aw * 0.3:.0f} 0 l {aw * 0.7:.0f} 0 {aw * 0.7:.0f} {ah * 0.5:.0f} {aw:.0f} {ah * 0.5:.0f} "
             f"{aw / 2:.0f} {ah:.0f} 0 {ah * 0.5:.0f} {aw * 0.3:.0f} {ah * 0.5:.0f}")
    bob = round(H * 0.012)
    return [f"Dialogue: 6,{_t(a)},{_t(b)},Sticker,,0,0,0,,{{\\an2\\pos({x},{y})\\fscx55\\fscy55\\frz0"
            f"\\fad(80,150)}}{_esc(text.upper())}",
            f"Dialogue: 6,{_t(a)},{_t(b)},Hud,,0,0,0,,{{\\an7\\move({x - aw // 2},{y + 4},{x - aw // 2},{y + 4 + bob},0,400)"
            f"\\p1\\bord1\\3c&H00302040&\\1c&H00FFFFFF&\\fad(80,150)}}{shape}{{\\p0}}"]


def _wrap(words, per_line):
    lines, cur = [], []
    for w in words:
        if cur and len(" ".join(cur + [w])) > per_line:
            lines.append(cur)
            cur = []
        cur.append(w)
    return lines + ([cur] if cur else [])


SEARCH_SECONDS = 3.0


def _pill(bw, bh, r):
    """A rounded box's drawing (bw x bh, round ends of radius r)."""
    return (f"m {r:.0f} 0 l {bw - r:.0f} 0 b {bw:.0f} 0 {bw:.0f} {bh:.0f} {bw - r:.0f} {bh:.0f} l {r:.0f} {bh:.0f} "
            f"b 0 {bh:.0f} 0 0 {r:.0f} 0")


def _search(text, W, H, a, b):
    """A search box typing a question in (an eggnog Reel, 2026-12-12: "what is eggnog actually made of"): a white
    pill near the top with a magnifier, the letters typed in over a second, then held."""
    text = re.sub(r"\s+", " ", str(text)).strip().lower()[:44]
    if not text or b <= a:
        return []
    size = max(4, round(H * 0.022))
    bw = min(W * 0.9, 0.56 * size * len(text) + size * 3.2)
    bh, r = size * 2.0, size
    x0, y0 = (W - bw) / 2, H * 0.06
    box = _pill(bw, bh, r)
    c, cr = size * 1.1, size * 0.36             # the magnifier: a ring and a handle
    glass = (f"m {c - cr:.0f} {bh / 2:.0f} b {c - cr:.0f} {bh / 2 - cr * 1.3:.0f} {c + cr:.0f} {bh / 2 - cr * 1.3:.0f} "
             f"{c + cr:.0f} {bh / 2:.0f} b {c + cr:.0f} {bh / 2 + cr * 1.3:.0f} {c - cr:.0f} {bh / 2 + cr * 1.3:.0f} "
             f"{c - cr:.0f} {bh / 2:.0f} m {c + cr * 0.7:.0f} {bh / 2 + cr * 0.7:.0f} l {c + cr * 1.6:.0f} "
             f"{bh / 2 + cr * 1.6:.0f}")
    pop = "\\fad(120,200)"
    out = [f"Dialogue: 6,{_t(a)},{_t(b)},Hud,,0,0,0,,{{\\an7\\pos({x0:.0f},{y0:.0f})\\p1\\bord1\\3c&H00C8C8C8&"
           f"\\1c&H00FFFFFF&\\shad0{pop}}}{box}{{\\p0}}",
           f"Dialogue: 7,{_t(a)},{_t(b)},Hud,,0,0,0,,{{\\an7\\pos({x0:.0f},{y0:.0f})\\p1\\bord{max(1, size // 6)}"
           f"\\3c&H00606060&\\1a&HFF&\\shad0{pop}}}{glass}{{\\p0}}"]
    steps = min(len(text), 24)                   # typed in over ~1 s, a few letters at a time
    for k in range(1, steps + 1):
        t0 = a + 0.15 + (k - 1) * 0.05
        t1 = a + 0.15 + k * 0.05 if k < steps else b
        shown = text[:round(len(text) * k / steps)]
        out.append(f"Dialogue: 7,{_t(t0)},{_t(max(t1, t0 + 0.01))},Hud,,0,0,0,,{{\\an4\\pos({x0 + size * 2.2:.0f},"
                   f"{y0 + bh / 2:.0f})\\fs{size}\\bord0\\shad0\\c&H00404040&}}{_esc(shown)}")
    return out


def _pov(h, W, H, a, b, hl):
    """The POV card at the start (it replaces the title): "POV: your AI host wants to play a game" in a rounded
    purple box, the part after the "/" in the highlight colour (a talk-show Reel)."""
    size = max(4, round(H * 0.03))
    per = max(8, int(W * 0.8 / (0.66 * size)))
    words = [("POV:", "w")] + [(x, "w") for x in h["text"].split()] + [(x, "h") for x in h.get("sub", "").split()]
    rows = _wrap([w for w, _ in words], per)
    kinds = iter(k for _, k in words)
    text_rows = []
    for row in rows:
        out = ""
        for w in row:
            k = next(kinds)
            out += ("{\\c" + _c(hl) + "&}" if k == "h" else "{\\c&H00FFFFFF&}") + _esc(w) + " "
        text_rows.append(out.strip())
    bw = min(W * 0.94, 0.66 * size * max(len(" ".join(r)) for r in rows) + size * 1.4)
    bh = size * 1.4 * len(rows) + size * 0.9
    x0, y0, r = (W - bw) / 2, H * 0.07, size * 0.5
    box = (f"m {r:.0f} 0 l {bw - r:.0f} 0 b {bw:.0f} 0 {bw:.0f} 0 {bw:.0f} {r:.0f} l {bw:.0f} {bh - r:.0f} "
           f"b {bw:.0f} {bh:.0f} {bw:.0f} {bh:.0f} {bw - r:.0f} {bh:.0f} l {r:.0f} {bh:.0f} b 0 {bh:.0f} 0 {bh:.0f} 0 "
           f"{bh - r:.0f} l 0 {r:.0f} b 0 0 0 0 {r:.0f} 0")
    pop = "\\fscx70\\fscy70\\t(0,140,\\fscx104\\fscy104)\\t(140,240,\\fscx100\\fscy100)\\fad(0,200)"
    return ([f"Dialogue: 6,{_t(a)},{_t(b)},Hud,,0,0,0,,{{\\an7\\pos({x0:.0f},{y0:.0f})\\p1\\bord1\\3c&H00FFFFFF&"
            f"\\1c&H00A0306E&\\1a&H30&{pop}}}{box}{{\\p0}}",
            f"Dialogue: 7,{_t(a)},{_t(b)},Hud,,0,0,0,,{{\\an8\\pos({W // 2},{y0 + size * 0.4:.0f})\\fs{size}\\bord0"
            f"\\shad0{pop}}}" + "\\N".join(text_rows)], y0 + bh)


def _status(parts, a, said, b, text_low, hide, W, H, font, shot_cuts=(), faces=(), band=0.0):
    """The status tag from a to b: a dark box that grows a row a part, spread over the line (said = its last word's
    end). It sits where the sentence text doesn't, so it changes place when the text does - and where no face is: the
    other side, a little higher, else no tag for that shot. hide = [(start, end)] without a tag."""
    size = max(4, round(H * STATUS_SIZE))
    items = []                                                 # (name, number to count to, " / 168", tick)
    for p in parts:
        ok = STATUS_OK.search(p)
        p = p[:ok.start()] if ok else p
        of = STATUS_OF.search(p)
        items.append((p[:of.start()] + " ", int(of[1]), f" / {of[2]}", ok) if of else (p, None, "", ok))
    full = [n + ("" if v is None else str(v)) + rest for n, v, rest, _ in items]
    wide = lambda sz: max(fonts.text_width(t, font, sz) + (sz if it[3] else 0) for t, it in zip(full, items))
    size = min(size, size * W * 0.82 / wide(size))             # a long label: smaller, never off the frame
    pad, row = round(H * 0.012), round(size * 1.15)
    edge, bw, bh = round(W * 0.06), round(wide(size)) + 2 * pad, row * len(parts) + pad
    at = [a + (said - a) * i / len(parts) for i in range(len(parts))] + [b]
    moves = [(t, low) for t, low in text_low if t < b]
    cuts = sorted({a, b, *(t for t in [m[0] for m in moves] + [*shot_cuts] + [t for h in hide for t in h] if a < t < b)})
    out, places = [], []                                       # places: (from, to, x, y)
    for s, e in zip(cuts, cuts[1:]):
        if any(h0 <= (s + e) / 2 < h1 for h0, h1 in hide):
            continue
        low = next((lo for t, lo in reversed(moves) if t <= s + 0.02), False)
        near = [f for f in faces if f[0] < e - 0.01 and f[1] > s + 0.01]
        ys = (band * H,) if band and low else (STATUS_Y[low] * H, *([0.025 * H] if low else []))     # (under a band)
        free = [(x, y) for y in ys for x in (edge, W - edge - bw)
                if not any(l * W < x + bw and x < r * W and top * H < y + bh and y < chin * H
                           for _, _, l, _, top, r, chin in near)]
        if free:
            places.append((s, e, free[0][0], round(free[0][1])))

    def draw(layer, t0, t1, dy, tags, body):
        for s, e, x, y in places:
            s, e = max(s, t0), min(e, t1)
            if e - s >= 0.01:
                out.append(f"Dialogue: {layer},{_t(s)},{_t(e)},Hud,,0,0,0,,{{\\an7\\pos({x + pad * (layer > 4)},"
                           f"{y + dy}){tags}}}{body}")

    for i, (name, v, rest, ok) in enumerate(items):
        if at[i] >= b:
            break
        draw(4, at[i], at[i + 1], 0, "\\bord0\\shad0\\1c&H00281A18&\\1a&H28&\\p1",
             phone._rounded(bw, row * (i + 1) + pad, pad))
        look = f"\\fs{size:.1f}\\b0\\bord0\\shad0\\c{_c(STATUS_COLOR)}&"
        y = pad // 2 + row * i
        if v is None:
            draw(5, at[i], b, y, look, _esc(name))
        else:
            n, dur = max(1, min(8, v)), min(STATUS_COUNT, (b - at[i]) / 2)      # the real number always gets its time
            for k in range(n + 1):
                t0 = at[i] + dur * k / n
                draw(5, t0, b if k == n else t0 + dur / n, y, look, _esc(f"{name}{round(v * k / n)}{rest}"))
        if ok:
            s, tx = size * 0.7, round(fonts.text_width(full[i], font, size) + size * 0.3)
            tick = [(0, .5), (.18, .32), (.4, .55), (.85, .05), (1, .25), (.4, .95)]
            draw(5, at[i], b, y, "\\bord0\\shad0\\1c" + _c("#5fe36a") + "&\\p1",
                 _poly([(round(tx + px * s, 1), round(size * 0.25 + py * s, 1)) for px, py in tick]))
    return out


def _card(text, W, H, a, b, rng):
    """A full-screen title card (from a cinematic duo Reel, 2026-12-03: "NOVEMBER" in a red brush font on black):
    black over everything, the word as big as fits, rough edges from a dark-red smear behind it, a shaky copy and
    two scratches, a tiny shake. Layers 40+ so it covers the captions and other overlays."""
    word = re.sub(r"\s+", " ", str(text)).strip().upper()[:16]
    if not word or b <= a:
        return []
    n = max(len(w) for w in word.split(" ")) or 1
    rows = len(word.split(" ")) if n < len(word) and len(word) > 9 else 1
    shown = word.replace(" ", "\\N") if rows > 1 else word
    size = round(min(H * 0.16 / rows, W * 0.9 / (0.52 * (n if rows > 1 else len(word)))))
    cx, cy = W // 2, H // 2
    red, dark = _c(CARD_COLOR), _c("#5a0806")
    t0, t1 = _t(a), _t(b)
    base = f"\\an5\\fn{CARD_FONT}\\fs{size}\\bord0\\shad0"
    out = [f"Dialogue: 40,{t0},{t1},Hud,,0,0,0,,{{\\an7\\pos(0,0)\\bord0\\shad0\\1c&H000000&\\p1}}{_rect(W, H)}"]
    for k in range(3):                           # the smeared, darker edge
        dx, dy = rng.choice((-2, -1, 1, 2)) * W / 540, rng.choice((-2, -1, 1, 2)) * H / 960
        out.append(f"Dialogue: 41,{t0},{t1},Hud,,0,0,0,,{{{base}\\pos({cx + dx:.0f},{cy + dy:.0f})\\1c{dark}"
                   f"\\blur{max(1, round(size / 40))}\\alpha&H40&}}{shown}")
    out.append(f"Dialogue: 42,{t0},{t1},Hud,,0,0,0,,{{{base}\\move({cx},{cy},{cx + max(1, W // 400)},{cy})"
               f"\\1c{red}\\fscx40\\fscy40\\t(0,90,\\fscx106\\fscy106)\\t(90,200,\\fscx100\\fscy100)}}{shown}")
    for k in range(2):                           # scratches across the word, in black
        y = cy + rng.uniform(-0.25, 0.25) * size * rows
        x0 = cx - rng.uniform(0.25, 0.45) * W
        out.append(f"Dialogue: 43,{t0},{t1},Hud,,0,0,0,,{{\\an7\\pos({x0:.0f},{y:.0f})\\bord0\\shad0"
                   f"\\1c&H000000&\\frz{rng.uniform(-4, 4):.1f}\\p1}}"
                   f"{_rect(round(W * rng.uniform(0.3, 0.6)), max(1, H // 480))}")
    return out


def _esc(s):
    return str(s).replace("\\", "").replace("{", "(").replace("}", ")")


def sound_stickers(ep, timing, sx, sfx_events, all_slots, word_rx):
    """[(WORD, time)] for the sound effects the video plays: the line's own trigger word ("KABOOM!") when the sound
    came from one, else the sound's word (STICKER_WORDS / a custom sound's first trigger word). Ambience never."""
    fps = timing["fps"]
    starts = [((tm["f0"] - 1) / fps, (tm["f0"] - 1 + tm["n"]) / fps) for tm in timing["shots"]]
    slots = all_slots()
    out = []
    for slot, at, _vol in sfx_events(ep, timing, sx):
        info = slots.get(slot) or {}
        if info.get("kind") == "ambience":
            continue
        i = next((k for k, (a, b) in enumerate(starts) if a <= at < b), None)
        line = (ep["shots"][i].get("line_src") or ep["shots"][i].get("line") or "") if i is not None else ""
        trig = (info.get("words") or "").split()
        word = None
        for w in line.split():
            core = re.sub(r"[^\w-]", "", w)
            if core and any(word_rx(t).fullmatch(core.lower()) for t in trig):
                word = core.upper() + "!"
                break
        word = word or STICKER_WORDS.get(slot) or ((trig[0].upper() + "!") if trig else None)
        if word and len(word) <= 12:
            out.append((word, at))
    return out
