"""An example picture of every look preset (Settings -> Look & text shows them): one rendered frame of her through each
preset's picture chain -> web/looks/<slug>.jpg. Two source frames, flat-lit and soft-lit, in assets/looks/ (the
storyboard of her in the living room, 540x960); Classic uses the flat one.
    python pipeline/look_previews.py            (needs ffmpeg; run again after changing a preset)"""
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_episode as R  # noqa: E402
import settings as S  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "assets" / "looks"
OUT = ROOT / "web" / "looks"
W, H = 270, 480          # the picture's size on the page


def slug(name):
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


def chain(look, res):
    """run_episode's picture chain on one still (shortcut: mirrors its final encode without captions, wipes or
    fades - update both when the look's filters change)."""
    pre = R.low_res_chain(look)
    b, w = look["black"], look["white"]
    v = f"scale={res[0]}:{res[1]}," + (pre + "," if pre else "") + f"scale={R.OUT_W}:{R.OUT_H}:flags=neighbor"
    if look.get("blur") and not look.get("sharp_pixels"):
        v += f",gblur=sigma={look['blur']}"
    if look.get("fringe"):
        v += f",rgbashift=rh={-look['fringe']}:bh={look['fringe']}:edge=smear"
    v += (f",eq=saturation={look['saturation']}:contrast={look['contrast']},"
          f"colorlevels=romin={b[0]}:gomin={b[1]}:bomin={b[2]}:romax={w[0]}:gomax={w[1]}:bomax={w[2]},format=gbrp")
    if float(look.get("bloom") or 0) > 0:
        v += (",split[base][glow];[glow]curves=all='0/0 0.6/0.1 1/1',gblur=sigma=28[glowb];"
              f"[base][glowb]blend=all_mode=screen:all_opacity={min(1.0, look['bloom']):.2f},format=gbrp")
    v += "[g]"
    last = "[g]"
    if look.get("scanlines"):
        v += ";[1:v]format=gbrp[m];[g][m]blend=all_mode=multiply[s]"
        last = "[s]"
    tail = ([f"noise=alls={look['grain']}"] if look.get("grain") else []) + \
           (["vignette=angle=PI/6"] if look.get("vignette") else []) + [f"scale={W}:{H}:flags=area"]
    return v + ";" + last + ",".join(tail) + "[o]"


def make(ffmpeg="ffmpeg"):
    OUT.mkdir(parents=True, exist_ok=True)
    scan = R.scanline_png(ROOT / "build" / "scanlines.png", ffmpeg)
    base = S.DEFAULTS["look"]
    for name, preset in S.LOOK_PRESETS.items():
        look = S.deep_merge(base, preset)
        src = SRC / ("soft.png" if look.get("soft_light", True) else "flat.png")
        res = look.get("hd_res") or [216, 384]
        cmd = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(src)]
        if look.get("scanlines"):
            cmd += ["-i", str(scan)]
        cmd += ["-filter_complex", chain(look, res), "-map", "[o]", "-frames:v", "1", "-q:v", "3",
                str(OUT / f"{slug(name)}.jpg")]
        subprocess.run(cmd, check=True)
        print(name, "->", OUT / f"{slug(name)}.jpg")


if __name__ == "__main__":
    make()
