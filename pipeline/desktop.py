"""Desktop meme style (2026-12-03, from a reference Reel; the user: "use a made up desktop"): her video plays inside
a window on a computer desktop of a made-up system, "PurrOS" (pastel wallpaper, a lilac title bar, a taskbar with a
paw start button and a clock, a few desktop icons) - never a real system's look or name.

Shots: `desk` (False = she has stepped out of the window: the full picture again; it carries on to later shots
until a shot turns it back on), `drag` (a cursor grabs the title bar and drags the window a little and back).
The `[dialog: Shut down? / All open windows will be closed.]` overlay (overlays.py) draws an alert box with OK /
Cancel and a cursor that goes to OK.

Everything is drawn at render resolution like the captions (so it's pixelated with the picture):
- `filters()`: the ffmpeg part (the frame shrunk into the window over the wallpaper, enabled on desk shots);
- `ass_lines()`: the window chrome, taskbar, icons and the drag cursor as ASS drawings (layer 0, before the
  captions, so the captions stay on top)."""
import math

WIN_X, WIN_Y, WIN_W, WIN_H = 0.09, 0.085, 0.82, 0.80     # the picture inside the window (shares of W / H)
TITLE_H = 0.034                                          # the title bar above it
TASK_H = 0.052                                           # the taskbar at the bottom
DRAG = (0.16, 0.05)                                      # how far a drag moves the window (shares of W / H)
WALL_TOP, WALL_BOTTOM = "#b9a6f2", "#f6b6d6"             # the wallpaper's gradient
TITLE_COLOR = "#a98be0"
OS_NAME = "PurrOS"
WINDOW_TITLE = "catcam"
ICONS = [("Snacks", "#ffd36b"), ("Yarn", "#ff8fb8"), ("Naps", "#8fd6ff")]


def _c(hexs):
    h = hexs.lstrip("#")
    return f"&H00{h[4:6]}{h[2:4]}{h[0:2]}".upper()


def _t(t):
    t = max(0.0, t)
    return f"{int(t // 3600)}:{int(t % 3600 // 60):02d}:{t % 60:05.2f}"


def _rect(w, h):
    return f"m 0 0 l {w:.0f} 0 {w:.0f} {h:.0f} 0 {h:.0f}"


def is_on(ep, template=None):
    """The video is a desktop video: the episode says so, else its template does."""
    if "desktop" in ep:
        return bool(ep["desktop"])
    return bool((template or {}).get("desktop"))


def spans(shots, tshots, fps, on):
    """[{a, b, drag}] for every shot inside the window. `desk` on a shot changes the state from there on."""
    out, state = [], bool(on)
    for s, tm in zip(shots, tshots):
        if "desk" in s:
            state = bool(s["desk"])
        if not state or not tm:
            continue
        a = (tm["f0"] - 1) / fps
        b = a + tm["n"] / fps
        drag = bool(s.get("drag"))
        if drag and out and out[-1]["drag"] and abs(out[-1]["b"] - a) < 0.5 / fps:
            out[-1]["b"] = b                     # one drag over the beats of a line (out and back once)
            continue
        out.append({"a": a, "b": b, "drag": drag})
    return out


def window(W, H):
    """The picture area of the window, in pixels (even sizes: the scaler wants them)."""
    w, h = 2 * round(W * WIN_W / 2), 2 * round(H * WIN_H / 2)
    return round(W * WIN_X), round(H * WIN_Y), w, h


def _drag_expr(sp, size):
    """ffmpeg expression: the window's extra offset - out along a drag shot's first half, back on the second."""
    parts = [f"between(t,{s['a']:.3f},{s['b']:.3f})*{size:.1f}*(1-abs(2*(t-{s['a']:.3f})/{max(0.05, s['b'] - s['a']):.3f}-1))"
             for s in sp if s["drag"]]
    return "+".join(parts) or "0"


def wallpaper_cmd(ffmpeg, W, H, out):
    """The wallpaper as a still (made once per render)."""
    return [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i",
            f"gradients=s={W}x{H}:c0={WALL_TOP}:c1={WALL_BOTTOM}:x0=0:y0=0:x1=0:y1={H}:nb_colors=2:speed=0",
            "-frames:v", "1", str(out)]


def filters(sp, W, H, src, wall, out):
    """ffmpeg filter lines: `src` (the frames) shrunk into the window over `wall` (the wallpaper input), shown on
    the desk shots only -> `out`."""
    x, y, w, h = window(W, H)
    on = "+".join(f"between(t,{s['a']:.3f},{s['b'] - 0.001:.3f})" for s in sp)
    dx, dy = _drag_expr(sp, W * DRAG[0]), _drag_expr(sp, H * DRAG[1])
    return [f"{src}split[dk_full][dk_in]",
            f"[dk_in]scale={w}:{h}:flags=neighbor[dk_small]",
            f"{wall}format=rgb24[dk_wall]",
            f"[dk_wall][dk_small]overlay=x='{x}+{dx}':y='{y}+{dy}':eval=frame:shortest=1[dk_desk]",
            f"[dk_full][dk_desk]overlay=0:0:enable='{on}'{out}"]


def _pieces(s, W, H):
    """A shot's time split into the pieces the window moves in: [(a, b, (dx0, dy0), (dx1, dy1))]."""
    if not s["drag"]:
        return [(s["a"], s["b"], (0, 0), (0, 0))]
    m = (s["a"] + s["b"]) / 2
    d = (W * DRAG[0], H * DRAG[1])
    return [(s["a"], m, (0, 0), d), (m, s["b"], d, (0, 0))]


def ass_lines(sp, W, H, font="Arial Black"):
    """The window chrome (title bar with its name and two buttons, a thin frame), the taskbar (paw button, the
    system's name, a clock), three desktop icons (seen when the window moves) and the cursor on drags."""
    x, y, w, h = window(W, H)
    th = max(6, round(H * TITLE_H))
    fs = max(4, round(th * 0.62))
    lines = []
    for s in sp:
        # behind the window: desktop icons on the left (the window covers most of them until it's dragged)
        for k, (name, col) in enumerate(ICONS):
            iy = round(H * (0.14 + 0.11 * k))
            ix = round(W * 0.035)
            sz = max(6, round(W * 0.06))
            lines.append(f"Dialogue: 0,{_t(s['a'])},{_t(s['b'])},Hud,,0,0,0,,{{\\an7\\pos({ix},{iy})\\p1\\bord1"
                         f"\\3c&H00FFFFFF&\\1c{_c(col)}&\\shad0}}{_rect(sz, sz * 0.8)}{{\\p0}}")
        for a, b, d0, d1 in _pieces(s, W, H):
            ms = round((b - a) * 1000)

            def at(px, py, d0=d0, d1=d1, ms=ms):
                if d0 == d1:
                    return f"\\pos({px + d0[0]:.0f},{py + d0[1]:.0f})"
                return f"\\move({px + d0[0]:.0f},{py + d0[1]:.0f},{px + d1[0]:.0f},{py + d1[1]:.0f},0,{ms})"
            frame = (f"m 0 0 l {w + 2} 0 {w + 2} {h + th + 2} 0 {h + th + 2} 0 0 "
                     f"m 1 {th + 1} l 1 {h + th + 1} {w + 1} {h + th + 1} {w + 1} {th + 1}")
            lines += [
                f"Dialogue: 0,{_t(a)},{_t(b)},Hud,,0,0,0,,{{\\an7{at(x - 1, y - th - 1)}\\p1\\bord0\\shad0"
                f"\\1c&H00503A60&}}{frame}{{\\p0}}",
                f"Dialogue: 0,{_t(a)},{_t(b)},Hud,,0,0,0,,{{\\an7{at(x, y - th)}\\p1\\bord0\\shad0\\1c{_c(TITLE_COLOR)}&}}"
                f"{_rect(w, th)}{{\\p0}}",
                f"Dialogue: 0,{_t(a)},{_t(b)},Hud,,0,0,0,,{{\\an4{at(x + th * 0.4, y - th / 2)}\\fn{font}\\fs{fs}\\bord0"
                f"\\shad0\\1c&H00FFFFFF&}}{WINDOW_TITLE}",
            ]
            bs = round(th * 0.62)
            for k, col in enumerate(("#ffd0e6", "#ff8fb8")):       # minimise / close: two round buttons
                bx = x + w - (k + 1) * (bs + round(th * 0.25))
                lines.append(f"Dialogue: 0,{_t(a)},{_t(b)},Hud,,0,0,0,,{{\\an7{at(bx, y - th + (th - bs) / 2)}\\p1"
                             f"\\bord0\\shad0\\1c{_c(col)}&}}{_circle(bs)}{{\\p0}}")
            if s["drag"]:                       # the cursor holds the title bar while it drags
                lines.append(f"Dialogue: 8,{_t(a)},{_t(b)},Hud,,0,0,0,,{{\\an7{at(x + w * 0.45, y - th * 0.55)}\\p1"
                             f"\\bord1\\3c&H00000000&\\1c&H00FFFFFF&\\shad0}}{cursor(max(6, round(H * 0.028)))}{{\\p0}}")
        tb = round(H * TASK_H)
        lines += [f"Dialogue: 0,{_t(s['a'])},{_t(s['b'])},Hud,,0,0,0,,{{\\an7\\pos(0,{H - tb})\\p1\\bord0\\shad0"
                  f"\\1c&H00704870&\\1a&H20&}}{_rect(W, tb)}{{\\p0}}",
                  f"Dialogue: 0,{_t(s['a'])},{_t(s['b'])},Hud,,0,0,0,,{{\\an4\\pos({round(tb * 0.3)},{H - tb / 2:.0f})"
                  f"\\p1\\bord0\\shad0\\1c&H00B48CFF&}}{paw(round(tb * 0.62))}{{\\p0}}",
                  f"Dialogue: 0,{_t(s['a'])},{_t(s['b'])},Hud,,0,0,0,,{{\\an4\\pos({round(tb * 1.15)},{H - tb / 2:.0f})"
                  f"\\fn{font}\\fs{max(4, round(tb * 0.42))}\\bord0\\shad0\\1c&H00FFFFFF&}}{OS_NAME}",
                  f"Dialogue: 0,{_t(s['a'])},{_t(s['b'])},Hud,,0,0,0,,{{\\an6\\pos({W - round(tb * 0.3)},{H - tb / 2:.0f})"
                  f"\\fn{font}\\fs{max(4, round(tb * 0.42))}\\bord0\\shad0\\1c&H00FFFFFF&}}11:11"]
    return lines


def _circle(d):
    r = d / 2
    k = r * 0.55
    return (f"m {r:.1f} 0 b {r + k:.1f} 0 {d:.1f} {r - k:.1f} {d:.1f} {r:.1f} b {d:.1f} {r + k:.1f} {r + k:.1f} {d:.1f} "
            f"{r:.1f} {d:.1f} b {r - k:.1f} {d:.1f} 0 {r + k:.1f} 0 {r:.1f} b 0 {r - k:.1f} {r - k:.1f} 0 {r:.1f} 0")


def cursor(s):
    """An arrow pointer, its tip at (0, 0)."""
    return (f"m 0 0 l 0 {s:.0f} {s * 0.28:.0f} {s * 0.74:.0f} {s * 0.46:.0f} {s * 1.08:.0f} "
            f"{s * 0.6:.0f} {s * 1.0:.0f} {s * 0.43:.0f} {s * 0.68:.0f} {s * 0.72:.0f} {s * 0.68:.0f}")


def paw(s):
    """The start button: a paw print (a pad and four toes)."""
    def blob(cx, cy, r):
        k = r * 0.55
        return (f"m {cx + r:.1f} {cy:.1f} b {cx + r:.1f} {cy + k:.1f} {cx + k:.1f} {cy + r:.1f} {cx:.1f} {cy + r:.1f} "
                f"b {cx - k:.1f} {cy + r:.1f} {cx - r:.1f} {cy + k:.1f} {cx - r:.1f} {cy:.1f} "
                f"b {cx - r:.1f} {cy - k:.1f} {cx - k:.1f} {cy - r:.1f} {cx:.1f} {cy - r:.1f} "
                f"b {cx + k:.1f} {cy - r:.1f} {cx + r:.1f} {cy - k:.1f} {cx + r:.1f} {cy:.1f} ")
    out = blob(s * 0.5, s * 0.66, s * 0.27)
    for ang in (-60, -22, 22, 60):
        a = math.radians(ang - 90)
        out += blob(s * 0.5 + math.cos(a) * s * 0.42, s * 0.58 + math.sin(a) * s * 0.42, s * 0.12)
    return out


def dialog(h, W, H, a, b, font="Arial Black"):
    """`[dialog: Shut down? / All open windows will be closed.]`: an alert box over the window (title bar, the
    message, OK and Cancel), popping in; a cursor glides to OK and presses it near the end."""
    fs = max(4, round(H * 0.024))
    per = max(8, int(W * 0.62 / (0.62 * fs)))
    words, rows = (h.get("sub") or "").split(), []
    for wd in words:
        if rows and len(rows[-1]) + 1 + len(wd) <= per:
            rows[-1] += " " + wd
        else:
            rows.append(wd)
    rows = rows[:4]
    bw = round(W * 0.74)
    th = round(fs * 1.6)
    bh = th + round(fs * 1.5 * max(1, len(rows))) + round(fs * 3.4)
    x0, y0 = (W - bw) // 2, round(H * 0.15)     # high: off her face
    pop = "\\fad(80,0)"
    t = lambda layer, tags, body: (f"Dialogue: {layer},{_t(a)},{_t(b)},Hud,,0,0,0,,{{{tags}{pop}}}{body}")  # noqa: E731
    out = [t(6, f"\\an7\\pos({x0},{y0})\\p1\\bord1\\3c&H00503A60&\\1c&H00FFF6FB&\\shad1\\4c&H40000000&", f"{_rect(bw, bh)}{{\\p0}}"),
           t(7, f"\\an7\\pos({x0},{y0})\\p1\\bord0\\shad0\\1c{_c(TITLE_COLOR)}&", f"{_rect(bw, th)}{{\\p0}}"),
           t(8, f"\\an4\\pos({x0 + fs // 2},{y0 + th // 2})\\fn{font}\\fs{fs}\\bord0\\shad0\\1c&H00FFFFFF&",
             _esc(h.get("text") or "PurrOS"))]
    if rows:
        out.append(t(8, f"\\an8\\pos({W // 2},{y0 + th + round(fs * 0.5)})\\fn{font}\\fs{fs}\\bord0\\shad0\\1c&H00503A60&",
                     "\\N".join(_esc(r) for r in rows)))
    by = y0 + bh - round(fs * 2.2)
    bbw, bbh = round(bw * 0.32), round(fs * 1.6)
    ok_x, no_x = x0 + round(bw * 0.12), x0 + bw - round(bw * 0.12) - bbw
    press = max(0, round((b - a) * 1000) - 450)
    for bx, label, col in ((ok_x, "OK", "#ff8fb8"), (no_x, "Cancel", "#d9cdf2")):
        dark = f"\\t({press},{press + 120},\\1c&H00804060&)" if label == "OK" else ""
        out += [t(7, f"\\an7\\pos({bx},{by})\\p1\\bord1\\3c&H00503A60&\\shad0\\1c{_c(col)}&{dark}", f"{_rect(bbw, bbh)}{{\\p0}}"),
                t(8, f"\\an5\\pos({bx + bbw // 2},{by + bbh // 2})\\fn{font}\\fs{fs}\\bord0\\shad0\\1c&H00503A60&", label)]
    cs = max(6, round(H * 0.028))
    out.append(f"Dialogue: 9,{_t(a)},{_t(b)},Hud,,0,0,0,,{{\\an7\\move({W * 0.78:.0f},{H * 0.80:.0f},"
               f"{ok_x + bbw * 0.6:.0f},{by + bbh * 0.6:.0f},150,{max(200, press - 50)})\\p1\\bord1\\3c&H00000000&"
               f"\\1c&H00FFFFFF&\\shad0}}{cursor(cs)}{{\\p0}}")
    return out


def _esc(s):
    return str(s).replace("\\", "").replace("{", "(").replace("}", ")")
