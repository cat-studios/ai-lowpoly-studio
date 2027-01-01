"""The phone's lock screen drawn by HyperFrames (2026-12-15, the user's pick after a trial: HTML rendered to see-through
frames looks sharper than the ASS drawings - real fonts, see-through rounded cards, emoji, eased slide-ins).
Each lock-screen stretch (phone.spans) = one page: status bar, date, big clock, her texts arriving as notification
cards (newest on top, the others pushed down, past phone.STACK_MAX the oldest fade away). `npx hyperframes render
--format png-sequence` makes RGBA frames at 1080x1920, cached by the page's hash in build/<name>/phone_hf/;
run_episode scales them down to the render size (so they're pixelated like everything else) and overlays them.
No Node / npx, no network (the page loads GSAP from a CDN, the first run downloads HyperFrames and a browser) or a
failed render = None: phone.py's ASS drawings are used for that stretch as before."""
import hashlib
import html
import os
import shutil
import subprocess
from pathlib import Path

import awake
import phone

VERSION = "0.10.44"            # pinned: a new HyperFrames release can't change old videos' look
W, H = 1080, 1920
# a setting of this PC could hand HyperFrames an installed browser: it takes its own small one only (Edge is never started)
BROWSERS = ("HYPERFRAMES_BROWSER_PATH", "PRODUCER_HEADLESS_SHELL_PATH", "PUPPETEER_EXECUTABLE_PATH")
TIMEOUT = 900                  # s: the first run downloads HyperFrames + a headless browser
SLIDE_S = 0.45


def page(a, b, texts, name, color, date, clock=phone.CLOCK):
    """The HTML of one lock-screen stretch from a to b (video seconds); texts = [(seconds, message)] in it."""
    dur = max(0.1, b - a)
    top = round(H * phone.STACK_TOP)
    ch = round(H * phone.CARD_H * 1.25)               # the cards are a bit taller than the ASS ones: two lines fit
    step = ch + round(H * phone.CARD_GAP * 1.5)
    keep = max(1, int((H * phone.STACK_BOTTOM - top) / step) + 1)
    initial = html.escape((name or "?")[:1].upper())
    cards, js = [], []
    times = [max(0.0, t - a) for t, _ in texts]
    for i, (t, m) in enumerate(texts):
        cards.append(f'<div id="c{i}" class="card"><div class="av">{initial}</div><div class="tx">'
                     f'<div class="who">{html.escape(name)}<span>now</span></div>'
                     f'<div class="msg">{html.escape(str(m))}</div></div></div>')
        js.append(f'tl.fromTo("#c{i}", {{y: -70, opacity: 0, scale: 0.92}}, {{y: 0, opacity: 1, scale: 1, '
                  f'duration: {SLIDE_S}, ease: "back.out(1.7)"}}, {times[i]:.3f});')
        for j in range(i + 1, len(texts)):            # each later text pushes it one card down
            slot = j - i
            js.append(f'tl.to("#c{i}", {{y: {slot * step}, duration: {SLIDE_S}, ease: "power3.out"}}, {times[j]:.3f});')
            if slot >= keep:
                js.append(f'tl.to("#c{i}", {{opacity: 0, duration: 0.25}}, {times[j]:.3f});')
                break
    return f"""<!doctype html>
<html lang="en"><head><meta charset="UTF-8" /><meta name="viewport" content="width={W}, height={H}" />
<script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
<style>
* {{ margin: 0; padding: 0; box-sizing: border-box; }}
html, body {{ width: {W}px; height: {H}px; overflow: hidden; background: transparent; }}
#root {{ width: 100%; height: 100%; position: relative; font-family: "Segoe UI", "Helvetica Neue", Arial, sans-serif;
         color: #fff; }}
#bar {{ position: absolute; top: 28px; left: 64px; right: 64px; display: flex; justify-content: space-between;
        font-size: 36px; font-weight: 600; text-shadow: 0 2px 8px rgba(0,0,0,.5); }}
#date {{ position: absolute; top: {round(H * 0.075)}px; width: 100%; text-align: center; font-size: 48px;
         font-weight: 500; text-shadow: 0 2px 10px rgba(0,0,0,.5); }}
#clock {{ position: absolute; top: {round(H * 0.1)}px; width: 100%; text-align: center; font-size: 240px;
          font-weight: 300; letter-spacing: -6px; text-shadow: 0 4px 20px rgba(0,0,0,.45); }}
.card {{ position: absolute; top: {top}px; left: 50px; right: 50px; height: {ch}px; border-radius: 44px;
         background: rgba(248,242,255,.84); color: #222; display: flex; align-items: center; padding: 0 34px;
         gap: 26px; box-shadow: 0 10px 40px rgba(40,0,60,.35); opacity: 0; }}
.av {{ width: {round(ch * 0.58)}px; height: {round(ch * 0.58)}px; border-radius: 50%; background: {color};
       color: #fff; display: flex; align-items: center; justify-content: center; font-size: {round(ch * 0.32)}px;
       font-weight: 700; flex: none; }}
.tx {{ flex: 1; min-width: 0; }}
.who {{ font-size: 38px; font-weight: 700; display: flex; justify-content: space-between; }}
.who span {{ font-weight: 400; color: #777; font-size: 32px; }}
.msg {{ font-size: 40px; margin-top: 4px; overflow: hidden; display: -webkit-box; -webkit-line-clamp: 2;
        -webkit-box-orient: vertical; line-height: 1.15; }}
</style></head><body>
<div id="root" data-composition-id="main" data-start="0" data-duration="{dur:.3f}" data-width="{W}" data-height="{H}">
<div class="clip" data-start="0" data-duration="{dur:.3f}" data-track-index="0">
<div id="bar"><div>{clock}</div><div>5G &#9646;&#9646;&#9646; 82%</div></div>
<div id="date">{html.escape(date)}</div><div id="clock">{clock}</div>
{"".join(cards)}
</div></div>
<script>
const tl = gsap.timeline({{ paused: true }});
{chr(10).join(js)}
tl.set({{}}, {{}}, {dur:.3f});
window.__timelines["main"] = tl;
tl.seek(0);
</script></body></html>"""


def render(page_html, folder, fps, log=print):
    """The page's frames (RGBA PNGs, frame_000001.png...) in folder/<hash>/frames, made once. None = can't."""
    npx = shutil.which("npx") or shutil.which("npx.cmd")
    if not npx:
        log("[phone] HyperFrames needs Node (npx) - the phone's lock screen is drawn the old way")
        return None
    key = hashlib.sha1(f"{VERSION}|{fps}|{page_html}".encode("utf-8")).hexdigest()[:16]
    proj = Path(folder) / key
    frames = proj / "frames"
    if (proj / "done").exists() and any(frames.glob("frame_*.png")):
        return frames
    shutil.rmtree(proj, ignore_errors=True)
    proj.mkdir(parents=True)
    (proj / "index.html").write_text(page_html, encoding="utf-8")
    env = dict(os.environ, HYPERFRAMES_SKIP_SKILLS="1", DO_NOT_TRACK="1")
    for name in BROWSERS:
        env.pop(name, None)
    try:
        r = awake.run([npx, "-y", f"hyperframes@{VERSION}", "render", "--format", "png-sequence",
                            "--fps", str(fps), "--quiet", "--output", "frames/"], cwd=proj, env=env,
                           stdin=subprocess.DEVNULL, text=True, timeout=TIMEOUT,
                           creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.TimeoutExpired) as e:
        log(f"[phone] HyperFrames didn't finish ({e}) - the lock screen is drawn the old way")
        return None
    if r.returncode or not any(frames.glob("frame_*.png")):
        tail = (r.stderr or r.stdout or "").strip().splitlines()[-3:]
        log(f"[phone] HyperFrames failed ({' | '.join(tail)}) - the lock screen is drawn the old way")
        return None
    (proj / "done").write_text("ok", encoding="utf-8")
    return frames


def lock_overlays(sp, texts, name, color, date, folder, fps, log=print):
    """[{a, b, frames}] for each lock-screen stretch HyperFrames drew (others are left to phone.ass_lines)."""
    out = []
    for s in sp:
        if s["screen"] != "lock":
            continue
        mine = [(t, m) for t, m in texts if s["a"] - 1e-3 <= t < s["b"]]
        frames = render(page(s["a"], s["b"], mine, name, color, date), folder, fps, log)
        if frames:
            out.append({"a": s["a"], "b": s["b"], "frames": str(frames)})
            log(f"[phone] lock screen {s['a']:.1f}-{s['b']:.1f} s drawn by HyperFrames ({len(mine)} texts)")
    return out


def filters(ovs, n_in, W_, H_, src, out):
    """ffmpeg lines putting each overlay (inputs n_in, n_in+1...) on its stretch, scaled to the render size."""
    lines, cur = [], src
    for k, o in enumerate(ovs):
        lines += [f"[{n_in + k}:v]format=rgba,scale={W_}:{H_}:flags=area,setpts=PTS+{o['a']:.3f}/TB[hf{k}]",
                  f"{cur}[hf{k}]overlay=0:0:eof_action=pass:enable='between(t,{o['a']:.3f},{o['b'] - 0.001:.3f})'"
                  f"[hfo{k}]"]
        cur = f"[hfo{k}]"
    lines.append(f"{cur}null{out}")
    return lines


def inputs(ovs, fps):
    """The ffmpeg input arguments for the overlays' frames."""
    args = []
    for o in ovs:
        args += ["-framerate", str(fps), "-start_number", "1", "-i", str(Path(o["frames"]) / "frame_%06d.png")]
    return args


if __name__ == "__main__":         # self-check, no rendering
    h = page(2.0, 6.0, [(2.5, "u up??"), (3.5, "<b>hi</b>"), (4.5, "c"), (5.0, "d"), (5.5, "e"), (5.8, "f")],
             "Lavender", "#b48cff", "Tuesday, December 15")
    assert 'data-duration="4.000"' in h and "&lt;b&gt;hi&lt;/b&gt;" in h and "<b>hi" not in h
    assert 'tl.fromTo("#c0"' in h and "opacity: 0, duration: 0.25" in h
    f = filters([{"a": 1.0, "b": 3.0, "frames": "x"}], 4, 216, 384, "[ph]", "[hf]")
    assert f[-1] == "[hfo0]null[hf]" and "setpts=PTS+1.000/TB" in f[0]
    print("hyperphone ok")
