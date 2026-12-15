"""Phone mode (2026-12-04, from a "POV: you didn't text her back" Reel the user sent): the video becomes the
viewer's phone - a made-up one, made-up apps, never a real brand's look or name.

Shot `phone` (carried on to later shots until another one; "" = off):
- "lock": her picture dimmed and softened behind a lock-screen clock and date;
- "home": a pastel home screen of made-up apps (she isn't seen - her voice goes on);
- "call": she fills the screen inside a call app (her name at the top, "<name> is speaking" + a timer, an End
  call button).
A status bar (time, signal, battery) sits on top of every phone screen.

Shot `texts` (`[texts: hello?? / are u mad at me?]`): her messages arriving one after another during the shot. On
the lock screen they stack up as notifications (the oldest scroll away past STACK_MAX) and stay until the screen
changes; anywhere else each one drops in as a banner at the top for a moment.

Everything is drawn at render resolution like the captions (pixelated with the picture):
- `filters()`: the ffmpeg part (lock = darker + blurred picture, home = the wallpaper instead of the picture);
- `ass_lines()`: status bar, clock, app grid, call app and the texts as ASS drawings (layers 0-5, under the
  captions)."""
import datetime
import re

from desktop import _c, _circle, _esc, _rect, _t

SCREENS = ("lock", "home", "call")
SCREEN_WORDS = {"lock": "lock", "lockscreen": "lock", "lock_screen": "lock", "locked": "lock",
                "home": "home", "homescreen": "home", "home_screen": "home", "apps": "home",
                "call": "call", "calling": "call", "video_call": "call", "facetime": "call", "facecam": "call",
                "off": "", "none": "", "out": "", "away": ""}
CLOCK = "11:47"
WALL_TOP, WALL_BOTTOM = "#f3c4e4", "#c9d4fb"       # the home screen's wallpaper
# made-up apps: (name, colour, mark drawn on the icon)
APPS = [("Purrgram", "#ff7aa8", "P"), ("Meowtube", "#ff5a5a", "M"), ("Chatter", "#43c463", "C"),
        ("Snackies", "#ffb648", "S"), ("Yarn", "#b07cff", "Y"), ("Naps", "#5aa8ff", "Z"),
        ("Paw Maps", "#4cc7b0", "P"), ("Notes", "#ffd84a", "N"), ("Catmail", "#6b8cff", "@"),
        ("Tunes", "#ff6fd2", "T"), ("Photos", "#ff9a5a", "*"), ("Settings", "#9aa0b4", "#")]
DOCK = [("Phone", "#43c463", "&"), ("Chatter", "#43c463", "C"), ("Purrgram", "#ff7aa8", "P"), ("Camera", "#6f7488", "o")]
STACK_TOP, STACK_BOTTOM = 0.25, 0.62               # where lock-screen notifications stack (shares of H)
CARD_H, CARD_GAP = 0.074, 0.008
STACK_MAX = int((STACK_BOTTOM - STACK_TOP) / (CARD_H + CARD_GAP))
BANNER_Y = 0.045                                   # a banner's top (share of H)
BANNER_S = 2.2                                     # a banner's time on screen (outside the lock screen)
TEXT_GAP = 0.45                                    # at least this long between two texts arriving


def screen_word(w):
    """"lock" / "home" / "call" / "" (off) for a word from "[phone: ...]", None if it isn't one."""
    return SCREEN_WORDS.get(re.sub(r"[^a-z_]+", "", str(w).lower().replace(" ", "_")))


def split_texts(raw):
    """"hello?? / are u mad at me? | i saw the green dot" -> the messages (quotes stripped)."""
    return [t.strip().strip("\"'“”").strip() for t in re.split(r"\s*[/|]\s*", str(raw or "")) if t.strip().strip("\"'“”")][:12]


def is_on(ep):
    return any(s.get("phone") for s in ep.get("shots") or [])


def spans(shots, tshots, fps):
    """[{a, b, screen}] for the shots on a phone screen (touching shots with the same screen joined)."""
    out, state = [], ""
    for s, tm in zip(shots, tshots):
        if "phone" in s:
            state = s.get("phone") or ""
        if not state or not tm:
            continue
        a = (tm["f0"] - 1) / fps
        b = a + tm["n"] / fps
        if out and out[-1]["screen"] == state and abs(out[-1]["b"] - a) < 0.5 / fps:
            out[-1]["b"] = b
        else:
            out.append({"a": a, "b": b, "screen": state})
    return out


def screen_of(shots):
    """The phone screen each shot is on ("" = none), carried like spans()."""
    out, state = [], ""
    for s in shots:
        if "phone" in s:
            state = s.get("phone") or ""
        out.append(state)
    return out


def text_times(shots, tshots, fps, lead=0.85):
    """[(seconds, message)]: each shot's texts arrive one after another over its talking time."""
    out = []
    for k, (s, tm) in enumerate(zip(shots, tshots)):
        msgs = s.get("texts") or []
        if not msgs or not tm:
            continue
        a = (tm["f0"] - 1) / fps
        j = k                                       # over the whole script line (its beats), not one beat
        while s.get("beat_group") is not None and j + 1 < len(shots) and j + 1 < len(tshots) \
                and shots[j + 1].get("beat_group") == s.get("beat_group") and tshots[j + 1]:
            j += 1
        n_s = (tshots[j]["f0"] - 1 + tshots[j]["n"]) / fps - a
        start = a + min(float(s.get("lead", lead)), n_s * 0.3)
        step = max(TEXT_GAP, (a + n_s - 0.25 - start) / max(1, len(msgs)))
        for i, m in enumerate(msgs):
            t = start + i * step
            if out and t < out[-1][0] + TEXT_GAP:
                t = out[-1][0] + TEXT_GAP
            out.append((round(min(t, a + n_s - 0.1), 3), m))
    return out


def wallpaper_cmd(ffmpeg, W, H, out):
    return [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i",
            f"gradients=s={W}x{H}:c0={WALL_TOP}:c1={WALL_BOTTOM}:x0=0:y0=0:x1={W}:y1={H}:nb_colors=2:speed=0",
            "-frames:v", "1", str(out)]


def _on(sp, screen):
    return "+".join(f"between(t,{s['a']:.3f},{s['b'] - 0.001:.3f})" for s in sp if s["screen"] == screen)


def filters(sp, W, H, src, wall, out):
    """ffmpeg filter lines: the lock screen's dimmed, softened picture and the home screen's wallpaper -> out.
    `wall` = the wallpaper input (None when no home screen is used)."""
    lines, cur = [], src
    lock = _on(sp, "lock")
    if lock:
        blur = max(1, round(W / 90))
        lines += [f"{cur}split[ph_a][ph_b]",
                  f"[ph_b]boxblur={blur}:1,eq=brightness=-0.16:saturation=0.75[ph_lk]",
                  f"[ph_a][ph_lk]overlay=0:0:enable='{lock}'[ph_l]"]
        cur = "[ph_l]"
    home = _on(sp, "home")
    if home and wall:
        lines += [f"{wall}format=rgb24,scale={W}:{H}[ph_w]",
                  f"{cur}[ph_w]overlay=0:0:enable='{home}':shortest=1[ph_h]"]
        cur = "[ph_h]"
    if cur == src:                                    # only call screens: nothing for ffmpeg to do
        lines.append(f"{src}null{out}")
    else:
        lines[-1] = lines[-1][: -len(cur)] + out
    return lines


def _line(layer, a, b, tags, body):
    return f"Dialogue: {layer},{_t(a)},{_t(b)},Hud,,0,0,0,,{{{tags}}}{body}"


def _rounded(w, h, r):
    """A rounded rectangle drawing (top-left at 0, 0)."""
    r = max(1.0, min(r, w / 2, h / 2))
    k = r * 0.45
    return (f"m {r:.1f} 0 l {w - r:.1f} 0 b {w - k:.1f} 0 {w:.1f} {k:.1f} {w:.1f} {r:.1f} l {w:.1f} {h - r:.1f} "
            f"b {w:.1f} {h - k:.1f} {w - k:.1f} {h:.1f} {w - r:.1f} {h:.1f} l {r:.1f} {h:.1f} "
            f"b {k:.1f} {h:.1f} 0 {h - k:.1f} 0 {h - r:.1f} l 0 {r:.1f} b 0 {k:.1f} {k:.1f} 0 {r:.1f} 0")


def status_bar(a, b, W, H, font, dark=False):
    """Time on the left; signal bars, 5G and a battery on the right."""
    fs = max(4, round(H * 0.022))
    y = round(H * 0.022)
    col = "&H00303040&" if dark else "&H00FFFFFF&"
    out = [_line(5, a, b, f"\\an4\\pos({round(W * 0.06)},{y})\\fn{font}\\fs{fs}\\bord0\\shad0\\1c{col}", CLOCK)]
    bx = round(W * 0.94)
    bw, bh = max(6, round(fs * 1.5)), max(3, round(fs * 0.7))
    out.append(_line(5, a, b, f"\\an7\\pos({bx - bw},{y - bh // 2})\\p1\\bord1\\3c{col}\\1a&HFF&\\shad0",
                     f"{_rect(bw, bh)}{{\\p0}}"))
    out.append(_line(5, a, b, f"\\an7\\pos({bx - bw + 1},{y - bh // 2 + 1})\\p1\\bord0\\shad0\\1c&H0060D070&",
                     f"{_rect(max(1, (bw - 2) * 0.7), max(1, bh - 2))}{{\\p0}}"))
    out.append(_line(5, a, b, f"\\an6\\pos({bx - bw - round(fs * 0.5)},{y})\\fn{font}\\fs{max(4, round(fs * 0.8))}"
                              f"\\bord0\\shad0\\1c{col}", "5G"))
    sx = bx - bw - round(fs * 2.6)
    for k in range(4):                              # signal bars
        h = max(1, round(bh * (0.4 + 0.2 * k)))
        out.append(_line(5, a, b, f"\\an1\\pos({sx - (3 - k) * max(2, round(fs * 0.35))},{y + bh // 2})\\p1\\bord0"
                                  f"\\shad0\\1c{col}", f"{_rect(max(1, round(fs * 0.22)), h)}{{\\p0}}"))
    return out


def lock_screen(a, b, W, H, font, date):
    fs = max(6, round(H * 0.085))
    return [_line(4, a, b, f"\\an8\\pos({W // 2},{round(H * 0.075)})\\fn{font}\\fs{max(4, round(H * 0.022))}\\bord0"
                           f"\\shad1\\4c&H60000000&\\1c&H00FFFFFF&", _esc(date)),
            _line(4, a, b, f"\\an8\\pos({W // 2},{round(H * 0.1)})\\fn{font}\\fs{fs}\\bord0\\shad1\\4c&H60000000&"
                           f"\\1c&H00FFFFFF&", CLOCK)]


def home_screen(a, b, W, H, font):
    """A 4-column grid of made-up app icons with names, and a dock."""
    out = []
    cols, size = 4, round(W * 0.16)
    gap = (W - cols * size) / (cols + 1)
    fs = max(4, round(H * 0.017))
    for k, (name, col, mark) in enumerate(APPS):
        cx = round(gap + (k % cols) * (size + gap))
        cy = round(H * 0.09 + (k // cols) * (size + fs * 2.4))
        out += [_line(1, a, b, f"\\an7\\pos({cx},{cy})\\p1\\bord0\\shad1\\4c&H40000000&\\1c{_c(col)}",
                      f"{_rounded(size, size, size * 0.24)}{{\\p0}}"),
                _line(2, a, b, f"\\an5\\pos({cx + size // 2},{cy + size // 2})\\fn{font}\\fs{round(size * 0.5)}\\bord0"
                               f"\\shad0\\1c&H00FFFFFF&", _esc(mark)),
                _line(2, a, b, f"\\an8\\pos({cx + size // 2},{cy + size + round(fs * 0.3)})\\fn{font}\\fs{fs}\\bord0"
                               f"\\shad1\\4c&H50000000&\\1c&H00FFFFFF&", _esc(name))]
    dh = round(size * 1.45)
    dy = round(H * 0.965) - dh
    out.append(_line(1, a, b, f"\\an7\\pos({round(W * 0.04)},{dy})\\p1\\bord0\\shad0\\1c&H00FFFFFF&\\1a&H90&",
                     f"{_rounded(W * 0.92, dh, dh * 0.3)}{{\\p0}}"))
    for k, (name, col, mark) in enumerate(DOCK):
        cx, cy = round(gap + k * (size + gap)), dy + (dh - size) // 2
        out += [_line(2, a, b, f"\\an7\\pos({cx},{cy})\\p1\\bord0\\shad0\\1c{_c(col)}",
                      f"{_rounded(size, size, size * 0.24)}{{\\p0}}"),
                _line(3, a, b, f"\\an5\\pos({cx + size // 2},{cy + size // 2})\\fn{font}\\fs{round(size * 0.5)}\\bord0"
                               f"\\shad0\\1c&H00FFFFFF&", _esc(mark))]
    return out


def call_screen(a, b, W, H, font, name):
    """The call app round her: dark bands top and bottom, her name, "<name> is speaking" with a running timer, and
    an End call button."""
    fs = max(4, round(H * 0.024))
    top, bot = round(H * 0.11), round(H * 0.15)
    out = [_line(1, a, b, "\\an7\\pos(0,0)\\p1\\bord0\\shad0\\1c&H00201018&\\1a&H40&", f"{_rect(W, top)}{{\\p0}}"),
           _line(1, a, b, f"\\an7\\pos(0,{H - bot})\\p1\\bord0\\shad0\\1c&H00201018&\\1a&H30&",
                 f"{_rect(W, bot)}{{\\p0}}"),
           _line(3, a, b, f"\\an4\\pos({round(W * 0.06)},{round(H * 0.07)})\\fn{font}\\fs{round(fs * 1.3)}\\bord0"
                          f"\\shad0\\1c&H00FFFFFF&", _esc(name)),
           _line(3, a, b, f"\\an6\\pos({round(W * 0.94)},{round(H * 0.07)})\\p1\\bord0\\shad0\\1c&H0060D070&",
                 f"{_circle(max(3, round(fs * 0.5)))}{{\\p0}}")]
    step = 1.0
    t = a
    while t < b:                                    # "<name> is speaking · 00:07": the timer ticks every second
        n = int(t - a)
        out.append(_line(3, t, min(b, t + step), f"\\an8\\pos({W // 2},{H - bot + round(fs * 0.4)})\\fn{font}"
                                                 f"\\fs{fs}\\bord0\\shad0\\1c&H00E8D8F0&",
                         f"{_esc(name)} is speaking · 00:{min(59, n):02d}"))
        t += step
    bw, bh = round(W * 0.5), round(fs * 2.0)
    out += [_line(3, a, b, f"\\an7\\pos({(W - bw) // 2},{H - round(bot * 0.5)})\\p1\\bord0\\shad0\\1c&H004040E0&",
                  f"{_rounded(bw, bh, bh / 2)}{{\\p0}}"),
            _line(4, a, b, f"\\an5\\pos({W // 2},{H - round(bot * 0.5) + bh // 2})\\fn{font}\\fs{fs}\\bord0\\shad0"
                           f"\\1c&H00FFFFFF&", "End call")]
    return out


def _fit(text, chars):
    text = str(text)
    return text if len(text) <= chars else text[: max(1, chars - 1)].rstrip() + "…"


def card(x, y, W, H, font, name, text, color, layer=6, fade=""):
    """One notification: a rounded white card, her round avatar with her initial, her name, "now", the message."""
    cw, ch = round(W * 0.9), round(H * CARD_H)
    fs = max(5, round(ch * 0.3))
    av = round(ch * 0.62)
    chars = max(6, int((cw - av - fs * 1.6) / (0.62 * fs)))
    return [lambda a, b: _line(layer, a, b, f"\\an7\\pos({x},{y})\\p1\\bord0\\shad1\\4c&H50000000&\\1c&H00FAF4F8&"
                                            f"\\1a&H18&{fade}", f"{_rounded(cw, ch, ch * 0.28)}{{\\p0}}"),
            lambda a, b: _line(layer + 1, a, b, f"\\an7\\pos({x + round(ch * 0.19)},{y + round(ch * 0.19)})\\p1\\bord0"
                                                f"\\shad0\\1c{_c(color)}{fade}", f"{_circle(av)}{{\\p0}}"),
            lambda a, b: _line(layer + 2, a, b, f"\\an5\\pos({x + round(ch * 0.19) + av // 2},"
                                                f"{y + round(ch * 0.19) + av // 2})\\fn{font}\\fs{round(av * 0.62)}"
                                                f"\\bord0\\shad0\\1c&H00FFFFFF&{fade}", _esc((name or "?")[:1].upper())),
            lambda a, b: _line(layer + 2, a, b, f"\\an7\\pos({x + av + round(ch * 0.4)},{y + round(ch * 0.12)})"
                                                f"\\fn{font}\\fs{fs}\\bord0\\shad0\\1c&H00403040&{fade}", _esc(name)),
            lambda a, b: _line(layer + 2, a, b, f"\\an9\\pos({x + cw - round(ch * 0.2)},{y + round(ch * 0.12)})"
                                                f"\\fn{font}\\fs{max(4, round(fs * 0.8))}\\bord0\\shad0"
                                                f"\\1c&H00908090&{fade}", "now"),
            lambda a, b: _line(layer + 2, a, b, f"\\an7\\pos({x + av + round(ch * 0.4)},{y + round(ch * 0.52)})"
                                                f"\\fn{font}\\fs{fs}\\bord0\\shad0\\1c&H00303030&{fade}",
                               _esc(_fit(text, chars)))]


def texts_lines(texts, sp, W, H, font, name, color):
    """Her messages: stacked notifications while the lock screen is on (they stay until it goes; past STACK_MAX
    the oldest scroll away), a banner at the top anywhere else."""
    out = []
    locks = [s for s in sp if s["screen"] == "lock"]
    x = round(W * 0.05)
    step = round(H * (CARD_H + CARD_GAP))
    y0 = round(H * STACK_TOP)
    banners = []
    for run in locks:
        arrived = [(t, m) for t, m in texts if run["a"] - 1e-3 <= t < run["b"]]
        times = [t for t, _ in arrived] + [run["b"]]
        for i in range(len(arrived)):           # between two arrivals the stack holds still
            a, b = times[i], times[i + 1]
            shown = arrived[max(0, i + 1 - STACK_MAX): i + 1]
            for j, (_, m) in enumerate(shown):
                fresh = j == len(shown) - 1
                for f in card(x, y0 + j * step, W, H, font, name, m, color,
                              fade="\\fad(120,0)" if fresh else ""):
                    out.append(f(a, b))
    for t, m in texts:
        if not any(r["a"] - 1e-3 <= t < r["b"] for r in locks):
            banners.append((t, m))
    for i, (t, m) in enumerate(banners):           # a banner drops in at the top until the next one
        b = min(t + BANNER_S, banners[i + 1][0] if i + 1 < len(banners) else t + BANNER_S)
        for f in card(x, round(H * BANNER_Y), W, H, font, name, m, color, layer=10, fade="\\fad(120,150)"):
            out.append(f(t, b))
    return out


def ass_lines(sp, texts, W, H, font="Arial Black", name="", color="#ff8fb8", date=None):
    """All the phone's drawings for the captions file (before the captions, so they stay on top)."""
    date = date or datetime.date.today().strftime("%A, %B ") + str(datetime.date.today().day)
    out = []
    for s in sp:
        if s["screen"] == "lock":
            out += lock_screen(s["a"], s["b"], W, H, font, date)
        elif s["screen"] == "home":
            out += home_screen(s["a"], s["b"], W, H, font)
        elif s["screen"] == "call":
            out += call_screen(s["a"], s["b"], W, H, font, name or "Her")
        out += status_bar(s["a"], s["b"], W, H, font)
    out += texts_lines(texts, sp, W, H, font, name or "Her", color)
    return out
