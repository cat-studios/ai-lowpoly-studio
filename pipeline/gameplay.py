"""
Gameplay: a recording of a game becomes a vertical video of its best parts (docs/superpowers/specs/2026-12-26-gameplay-tab-design.md).

    probe      what the file is: length, size as seen, sound tracks
    measure    how loud, how much movement, how light, second by second (ffmpeg, no AI)
    candidates the seconds that stand out from what is around them, best first
    pick       which stretches of the recording the video shows
    cut        those stretches, cropped to 9:16, with the game's sound, in one encode

Every time is in seconds from the start of the recording, also when the file's own clock starts later.
"""
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import awake  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LENGTHS = {"15-30": (15, 30), "30-60": (30, 60), "60-90": (60, 90)}
BEFORE, AFTER = 3, 5        # seconds shown before and after a moment
APART = 9                   # moments are at least this many seconds apart
DARK = 20                   # light below this = a black loading screen
SILENT = -90.0              # dB
FPS = 30
LEVEL = ",volume={:.2f}dB,alimiter=limit=0.84:level=0:attack=5:release=60"      # as in run_episode
QUIET = {"stdin": subprocess.DEVNULL, "creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)}


def probe(path):
    """{"seconds", "w", "h", "tracks": [{"index", "title"}]}; w and h as seen (a turned phone video is upright), index
    counts the sound tracks only. Not a video = ValueError."""
    r = awake.run(["ffprobe", "-v", "error", "-show_entries", "format=duration,start_time,format_name:stream=codec_type,width,height:"
                   "stream_tags=title:stream_disposition=attached_pic:stream_side_data=rotation", "-of", "json", str(path)],
                  timeout=60, text=True, encoding="utf-8", errors="replace", **QUIET)
    if r.returncode and not re.search("Invalid data|No such file", r.stderr):  # in use, or ffprobe broke: not the file
        raise RuntimeError(f"ffprobe couldn't open the recording: {r.stderr.strip()[-200:]}")
    d = json.loads(r.stdout or "{}")
    found = d.get("streams", [])
    v = next((s for s in found if s.get("codec_type") == "video" and s.get("width")
              and not s.get("disposition", {}).get("attached_pic")), None)
    box = d.get("format", {})
    seconds = v and (float(box.get("duration") or 0) or _read_length(path))
    if not seconds:
        raise ValueError("couldn't read this as a video")
    if "matroska" in box.get("format_name", "") and box.get("duration"):       # it says where it ends, not how long it is
        seconds -= max(0.0, float(box.get("start_time") or 0))
    w, h = v["width"], v["height"]
    if any(round(float(s.get("rotation") or 0)) % 180 for s in v.get("side_data_list", [])):
        w, h = h, w
    sound = [s for s in found if s.get("codec_type") == "audio"]
    return {"seconds": seconds, "w": w, "h": h,
            "tracks": [{"index": k, "title": s.get("tags", {}).get("title", "")} for k, s in enumerate(sound)]}


def _read_length(path):
    """The length of a file that doesn't say it (a browser's recording, or one that broke off): read to its end."""
    r = awake.run(["ffmpeg", "-nostdin", "-v", "error", "-i", str(path), "-map", "0:V:0", "-c", "copy", "-progress", "-",
                   "-f", "null", os.devnull], timeout=1800, text=True, encoding="utf-8", errors="replace", **QUIET)
    times = re.findall(r"out_time_us=(\d+)", r.stdout)
    return int(times[-1]) / 1e6 if times else 0


def silent(path, seconds, tracks):
    """True = none of these sound tracks has anything to hear, by 10 spots of 5 s: quick for a recording of hours too.
    Couldn't be listened to = False."""
    def heard(at):
        try:
            r = awake.run(["ffmpeg", "-nostdin", "-hide_banner", "-ss", f"{at:.3f}", "-t", "5", "-i", str(path),
                           *[x for t in tracks for x in ("-map", f"0:a:{t}")], "-af", "volumedetect", "-f", "null", os.devnull],
                          timeout=120, text=True, encoding="utf-8", errors="replace", **QUIET)
        except subprocess.TimeoutExpired:                  # (else the upload would never be ready)
            return True
        return r.returncode != 0 or any(float(x) >= -60 for x in re.findall(r"max_volume: (-?[\d.]+) dB", r.stderr))
    return not tracks or not any(heard(max(0, seconds - 5) * k / 9) for k in range(10))


def _why(text):
    """The line of ffmpeg's messages that says most: the last one, without the addresses in front."""
    lines = [re.sub(r"^(\[[^\]]*\] )+", "", x).strip() for x in text.splitlines() if x.strip()]
    return lines[-1][:300] if lines else "ffmpeg stopped without a message"


def _values(args):
    """(seconds, name, value) of every value ffmpeg's metadata filters print, as they come."""
    with tempfile.TemporaryFile() as err:           # a pipe nobody reads fills up on a damaged recording, and ffmpeg waits
        p = subprocess.Popen(["ffmpeg", "-nostdin", "-v", "error", *args, "-f", "null", os.devnull], stdout=subprocess.PIPE,
                             stderr=err, text=True, encoding="utf-8", errors="replace", **QUIET)
        at = None
        try:
            for line in p.stdout:
                if m := re.search(r"pts_time:(-?[\d.]+)", line):
                    at = float(m.group(1))
                elif at is not None and "=" in line:
                    name, value = line.rsplit("=", 1)
                    yield at, name.rsplit(".", 1)[-1], float(value)
            p.wait()
        finally:
            p.kill()
            p.wait()
            p.stdout.close()
        if p.returncode:
            err.seek(0)
            why = _why(err.read().decode("utf-8", "replace"))
            if at is None:
                raise RuntimeError(f"couldn't read the recording: {why}")
            print(f"  (the recording is damaged at {at:.0f} s, going on with what was read: {why})")


def _sound(k, tracks, seconds):
    """The filters that make input k's chosen tracks one stereo sound of exactly this length, gaps and a missing end silent."""
    each = [f"[{k}:a:{t}]aresample=48000:async=1:first_pts=0,aformat=sample_fmts=fltp:channel_layouts=stereo,"
            f"apad=whole_dur={seconds:.4f},atrim=end={seconds:.4f}[s{k}_{t}]" for t in tracks]
    return (";".join(each) + ";" + "".join(f"[s{k}_{t}]" for t in tracks)
            + f"amix=inputs={len(tracks)}:normalize=0")


def measure(path, seconds, tracks=(0,), tick=None):
    """{"loud": [dB], "move": [0-255], "light": [0-255]}, one value a second each. tick(0-1) = how far it is."""
    n = math.ceil(seconds - 0.05)
    tick = tick or (lambda done: None)
    loud, move, light = [SILENT] * n, [0.0] * n, [0.0] * n
    # shortcut: a recorder with a keyframe every 10+ s is measured coarsely, decode every frame for those when it matters
    last, now = None, {}
    for at, name, value in _values(["-skip_frame", "nokey", "-i", str(path), "-map", "0:V:0", "-fps_mode", "passthrough", "-vf",
                                    "scale=96:54,format=gray,signalstats,metadata=print:file=-"]):
        if name not in ("YAVG", "YDIF"):
            continue
        now[name] = value
        if len(now) < 2:
            continue
        since, was = last or (-1, now["YAVG"])
        for s in range(min(int(since) + 1, int(at)), min(n, int(at) + 1)):
            light[s] = min(was, now["YAVG"], light[s] or 255)
            move[s] = max(move[s], now["YDIF"]) if light[s] >= DARK else 0.0       # a jump into or out of black isn't movement
        last, now = (at, now["YAVG"]), {}
        tick(min(1, at / seconds) * 0.8)
    if last:
        for s in range(min(n, int(last[0]) + 1), n):
            light[s] = last[1]
    have = {t["index"] for t in probe(path)["tracks"]}
    tracks = [t for t in tracks if t in have]
    if tracks:
        for at, _, value in _values(["-i", str(path), "-filter_complex", _sound(0, tracks, seconds)
                                     + ",asetnsamples=48000,astats=metadata=1:reset=1:measure_perchannel=none:measure_overall=RMS_level,"
                                     "ametadata=print:key=lavfi.astats.Overall.RMS_level:file=-[a]", "-map", "[a]"]):
            if round(at) < n:
                loud[round(at)] = max(SILENT, value)
            tick(0.8 + min(1, at / seconds) * 0.2)
    return {"loud": loud, "move": move, "light": light}


def _stands_out(values):
    """How far each second is above the usual of the minute around it, in spreads of the whole recording."""
    off = []
    for i, x in enumerate(values):
        near = sorted(values[max(0, i - 30):i + 31])
        off.append(x - near[len(near) // 2])
    spread = (sum(x * x for x in off) / max(1, len(off))) ** 0.5 or 1
    return [x / spread for x in off]


def candidates(m):
    """The moments {"at", "score"} worth a look, best first."""
    score = [a + b for a, b in zip(_stands_out(m["loud"]), _stands_out(m["move"]))]
    out = []
    for s in sorted(range(len(score)), key=lambda s: -score[s]):
        if len(out) >= min(40, max(6, len(score) // 25)):
            break
        if m["light"][s] >= DARK and all(abs(s - x["at"]) >= APART for x in out):
            out.append({"at": s, "score": round(score[s], 2)})
    return out


def _joined(spans):
    """Sorted, and those that touch or nearly touch as one (a jump of under a second looks like a fault)."""
    out = []
    for a, b in sorted(spans):
        if out and a - out[-1][1] < 1:
            out[-1][1] = max(b, out[-1][1])
        else:
            out.append([a, b])
    return out


def pick(moments, length, seconds):
    """The parts to show, in the recording's order: the first moments of the list until the video is long enough; too few
    = filled up with stretches spread evenly over the recording."""
    want = LENGTHS[length][0]
    spans = [[0, seconds]] if seconds <= want else []
    n = math.ceil(want / (BEFORE + AFTER))
    even = [seconds * (k + 0.5) / n - (AFTER - BEFORE) / 2 for k in range(n)]
    for at in [m["at"] for m in moments] + even + list(range(int(seconds))):
        if sum(b - a for a, b in spans) >= want:
            break
        spans = _joined(spans + [[max(0, at - BEFORE), min(seconds, at + AFTER)]])
    return [{"start": a, "end": b, "crop": 0.5, "whole": False} for a, b in spans]


def cut(path, parts, out, info, sound="on", tracks=(0,), work=None, lo=0.7, hi=0.97):
    """The parts of a recording as one finished vertical video at `out`. `info` = probe(path); sound = on / quiet / off."""
    import run_episode as R                         # heavy, and only needed here
    out = Path(out).resolve()
    work = Path(work or ROOT / "build" / out.stem).resolve()
    work.mkdir(parents=True, exist_ok=True)
    out.parent.mkdir(parents=True, exist_ok=True)
    have = {t["index"] for t in info["tracks"]}
    tracks = [t for t in tracks if t in have] if sound != "off" else []
    cmd, pics, sounds, total = ["ffmpeg", "-y", "-nostdin", "-loglevel", "error"], [], [], 0
    for k, p in enumerate(parts):
        frames = max(1, round((p["end"] - p["start"]) * FPS))
        d = frames / FPS
        total += d
        cmd += ["-ss", f"{p['start']:.3f}", "-t", f"{d:.3f}", "-i", str(Path(path).resolve())]
        # the last frame is held to the end: a still screen may have no new frame for seconds (no frame at all, where only the
        # sound goes on = black, so the parts behind it stay with their sound)
        pics.append(f"[{k}:V:0]fps={FPS}:start_time=0,crop='min(iw,ih*9/16)':'min(ih,iw*16/9)':'(iw-ow)*{p['crop']:.4f}':'(ih-oh)/2',"
                    f"scale=1080:1920:out_range=tv,setsar=1,format=yuv420p,tpad=stop=-1:stop_mode=clone[p{k}];"
                    f"color=black:s=1080x1920:r={FPS}:d={d:.4f},setsar=1,format=yuv420p[n{k}];"
                    f"[p{k}][n{k}]concat=n=2,trim=end_frame={frames}[v{k}]")
        if tracks:
            sounds.append(f"{_sound(k, tracks, d)},afade=t=in:d=0.05,afade=t=out:st={max(0, d - 0.05):.4f}:d=0.05[a{k}]")
    pics.append("".join(f"[v{k}]" for k in range(len(parts))) + f"concat=n={len(parts)}[v]")
    if tracks:
        mix = "".join(f"[a{k}]" for k in range(len(parts))) + f"concat=n={len(parts)}:v=0:a=1"
        gain = 0.0
        for _ in range(4):                          # with the limiter: it takes so much off a game full of shots that 2 fell short
            lufs = R.measure_lufs(cmd, sounds, mix + LEVEL.format(gain), "ffmpeg", work)
            gain = max(-20.0, min(20.0, gain - 14.0 - lufs)) if lufs is not None else gain
        print(f"  loudness: {gain:+.1f} dB to reach -14 LUFS")
        mix += LEVEL.format(gain) + (",volume=-10dB" if sound == "quiet" else "")
    else:
        mix = f"anullsrc=r=48000:cl=stereo,atrim=end={total:.4f}"
    made = work / "cut.mp4"                         # a stopped job never leaves half a video in output/
    cmd += ["-filter_complex", ";".join(pics + sounds + [mix + "[a]"]), "-map", "[v]", "-map", "[a]", "-c:v", "libx264",
            "-preset", "medium", "-crf", "20", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", str(made)]
    try:
        R.encode_with_progress(cmd, work, total, lo, hi)
    except subprocess.CalledProcessError:
        made.unlink(missing_ok=True)
        log = (work / "encode.log").read_text(encoding="utf-8", errors="replace")
        raise RuntimeError(f"couldn't cut the recording: {_why(log.split('FFMPEG:', 1)[-1])}") from None
    part = out.with_name(out.name + ".part")
    try:
        shutil.move(made, part)                     # output/ may be on another drive: then this is a copy
        os.replace(part, out)
    except OSError:
        part.unlink(missing_ok=True)
        raise
