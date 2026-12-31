"""
Gameplay: a recording of a game becomes a vertical video of its best parts (docs/superpowers/specs/2026-12-26-gameplay-tab-design.md).

    fetch      a recording picked from Steam gets its own copy first
    probe      what the file is: length, size as seen, sound tracks
    measure    how loud, how much movement, how light, second by second (ffmpeg, no AI)
    candidates the seconds that stand out from what is around them, best first
    heard      what is said around each of them (listen.py): "no way" makes a moment count more
    look       what this PC's picture model sees in each of them (5 stills, never kept)
    choose     its text model picks those that tell a small story; without AI the measured ones
    pick       which stretches of the recording the video shows
    parts_of   both, and the picture model looks at single stills of them: menus, lobbies and black go, lists of names are blurred
    follow     where the picture model sees the player's character in them: there goes the 9:16 window, still or gliding along
    crop_x     without an answer: which side of the picture the action is on
    cut        those stretches, other players' names blurred, cropped to 9:16, with the game's sound, in one encode
    hosted     the character in the corner, talking about it (commentary.py, gameplay_host.py); whatever fails there, the cut is the video
    finish     cover, name, check and length, so it is a video like any other
    make       all of it for recordings/<id>/, as the web app's job:
               gameplay.py make <id> --key <video> [--game G] [--length 30-60] [--sound on] [--tracks 0,1]
               [--character <id>] [--mode player] [--side right] [--size normal]   prints VIDEO=<video>
               The same --key again goes on where it was stopped, with what is in build/<video>/.

Every time is in seconds from the start of the recording, also when the file's own clock starts later.
"""
import argparse
import base64
import itertools
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import awake  # noqa: E402
import gamenames  # noqa: E402
import settings as S  # noqa: E402
from progress import report  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LENGTHS = {"15-30": (15, 30), "30-60": (30, 60), "60-90": (60, 90)}
BEFORE, AFTER = 3, 5        # seconds shown before and after a moment
APART = 9                   # moments are at least this many seconds apart
DARK = 20                   # light below this = a black loading screen
SILENT = -90.0              # dB
FPS = 30
ROOM = 5 * 10 ** 9          # bytes that stay free to work in
HER_BYTES = 20 * 10 ** 6    # what a second of the video takes with a character: her frames, about 0.6 MB each, and the result
GONE = "This recording isn't in Steam's folder any more. Pick another one."
LEVEL = ",volume={:.2f}dB,alimiter=limit=0.84:level=0:attack=5:release=60"      # as in run_episode
RESULTS = ("won", "died", "hurt", "reward", "menu", "playing", "unclear")
AI_SECONDS = 90             # one answer: 2-3 s, more when the model has to load first or the PC is busy
WATCH_MOST = 900            # after this long the moments not looked at yet stay unseen
LISTEN_MOST = 300           # the same for listening to them
CHECK_MOST = 180            # the same for the stills of the chosen parts (one a second, each under 1 s)
FOLLOW_MOST = 120           # the same for the stills that show where the player's character is
FREE = {"right": 0.42, "left": 0.58}        # where the player goes in the window (0.5 = its middle) when a character covers this lower side
FASTEST = 1.2               # the window glides at most this many of its own widths a second, on average between two stills (up to 1.5 times that halfway)
SPIKE = 0.15                # one answer this far (of the picture) from the ones before and after it, which are both on one side, is wrong
ROUNDS = 5                  # so many times parts that show a menu or a list of names are replaced
HER_FROM = 0.36             # with a character so much of the job is done after the cut: most of the rest is Blender
LEAST = BEFORE              # what is left of a part without them is dropped when it's shorter
EXCITED = re.compile(r"\b(no way|oh my god|what the|lets go|holy|oh no|come on|yes yes)\b")     # (without its ' and commas)
MIC = re.compile(r"(?<!\bno[ -])\b(mic|microphone|mikrofon\w*|voice(?!\W*chat))\b", re.I)       # a sound track with only the player's voice
LOOK = '''You watch a video game recording. You get still pictures of one moment, in order, about 1.5 seconds apart. Only say what you can really see. Never write a player's name.
Reply with JSON only: {"screen": "what is on screen, 5-15 words", "changed": "what changes from the first picture to the last, 5-15 words", "text": "the game's own big words like VICTORY, copied (empty if none)", "result": one of "won", "died", "hurt", "reward", "menu", "playing" or "unclear" ("menu" also when all pictures are a replay, a killcam or another player being watched), "scoreboard": true if a list of player names fills the screen, else false, "exciting": 0 to 10}'''
STORY = '''You edit a short video out of a game recording. You get its moments in the order they happened: what a camera saw, how it ended and how exciting it was, 0 to 10. Pick {few} to {many} of them that together tell a small story: a start, trouble, and an ending that feels like one, such as a win, a death or a big surprise. The last one you pick is the ending. Leave out moments that show the same thing again.
Reply with JSON only: {{"parts": [the numbers of the moments you pick]}}'''
PLAY = '''You get one still picture of a video game recording. Only say what you can really see. Never write a name. Big blocks of one colour hide something on purpose: ignore them.
Reply with JSON only: {"play": true if the game itself is being played in this picture, also when a short message like VICTORY or GAME OVER lies over it; false if it is a menu, a results page, a shop, a lobby, a loading screen, one big title or logo that fills the picture, or black, "names": true if names of other players or users can be read in a list, in a table or on a card, else false, "replay": true if words in the picture say that it is a replay or that another player is being watched, like BEST PLAY, PLAY OF THE GAME, KILLCAM, REPLAY, SPECTATING or REPORT PLAYER, else false}'''
PLAYER = '''You get one still picture of a video game recording. Find the one character or vehicle that the player controls. Only say what you can really see. Never write a name. Big blocks of one colour hide something on purpose: ignore them.
Reply with JSON only: {"character": "what it looks like, 3-8 words", "view": "eyes" if the game is seen through the character's own eyes (at most its hands or a weapon are in the picture), "character" if the character itself can be seen, "unclear" if you can't tell which one it is or this is no play, "box": [left, top, right, bottom] around the character, each 0 to 1000}'''
NAMES = ("Check for names: watch the video before you post it, and if you can read another player's name, mark its place with the "
         "button Hide players' names on the Gameplay page and make the video again.")
QUIET = {"stdin": subprocess.DEVNULL, "creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)}


def need_room(n, folder):
    free = shutil.disk_usage(folder).free
    if free < n + ROOM:
        raise ValueError(f"Not enough room: this needs {(n + ROOM) / 1e9:.1f} GB, {free / 1e9:.1f} GB is free")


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
                    try:
                        value = float(value)
                    except ValueError:              # a clock some recorders write into the pictures: timecode=00:00:01:00
                        continue
                    yield at, name.rsplit(".", 1)[-1], value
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


def _spans(moments, seconds):
    return _joined([max(0, m["at"] - BEFORE), min(seconds, m["at"] + AFTER)] for m in moments)


def _length(spans):
    return sum(b - a for a, b in spans)


def _without(spans, bad, least=LEAST):
    """These spans without the bad stretches; rests of them shorter than `least` go too."""
    out = []
    for span in spans:
        rest = [span]
        for a, b in bad:
            rest = [p for s, e in rest for p in ([s, min(e, a)], [max(s, b), e]) if p[0] < p[1]]
        out += rest if rest == [span] else [p for p in rest if p[1] - p[0] >= least]
    return out


def pick(moments, length, seconds, sure=(), avoid=(), bad=(), only=None):
    """The parts to show, in the recording's order: all of `sure`, then the first moments of the list until the video is long
    enough; too few = filled up with stretches spread evenly over the recording, those in `avoid` only when nothing else is left.
    Without the stretches in `bad`, but the video is never too short for that. `only` = no new parts, what is left of these."""
    want = LENGTHS[length][0]

    def shown(spans, moments):                      # an achievement stays, also on a menu
        rest = _without(spans, bad)
        gone = [m for m in moments if "achievement" in m and not any(a <= m["at"] <= b for a, b in rest)]
        return _joined(rest + _spans(gone, seconds))
    if seconds <= want:                             # used whole, or at least half of it
        rest = _without([[0, seconds]], bad)
        spans = rest if _length(rest) >= seconds / 2 else [[0, seconds]]
    else:
        if only is None:
            n = math.ceil(want / (BEFORE + AFTER))
            fill = [seconds * (k + 0.5) / n - (AFTER - BEFORE) / 2 for k in range(n)] + list(range(int(seconds)))
            fill = [at for at in fill if all(abs(at - m["at"]) >= BEFORE + AFTER for m in avoid)] + fill
            picked, more = list(sure), [*moments, *({"at": at} for at in fill)]
            while _length(spans := shown(_spans(picked, seconds), picked)) < want and more:
                picked.append(more.pop(0))
        else:
            spans = shown([[p["start"], p["end"]] for p in only],
                          [m for m in [*sure, *moments] if any(p["start"] <= m["at"] <= p["end"] for p in only)])
        # nothing better is left: from the bad ones what isn't shown yet, crumbs last
        for least, a, b in ((least, *gap) for least in (LEAST, 0) for piece in [*bad, [0, seconds]] for gap in _without([piece], spans, 0)):
            missing = want - _length(spans)
            if missing <= 0:
                break
            if b - a < least and not any(a == e or b == s for s, e in spans):
                continue
            spans = _joined(spans + [[a, min(b, a + max(missing, LEAST))]])
    return [{"start": a, "end": b, "crop": 0.5, "whole": False} for a, b in spans]


def _watched(at, seconds):
    """Where the pictures of a moment begin; they go on for 6 s."""
    return max(0, min(at - 2, seconds - 6.2))


def _from(path, start):
    """ffmpeg's input options for this file from `start` on. With fps=...:start_time=0 it begins with the picture on screen then, also
    when that has stood there for long; the sound filters drop what comes earlier (_sound). There is no -t: it would count from the key
    picture before `start`, so the filters have to end it. Near the start nothing is skipped: ffmpeg can land on a key picture
    after it, and the sound before the first picture would be lost."""
    return ["-itsoffset", f"{-start:.3f}", "-i", str(path)] if start < 10 else ["-noaccurate_seek", "-ss", f"{start:.3f}", "-i", str(path)]


def _still(path, t, chain="[in]scale=768:-2"):
    """The picture `cut` shows at this second as base64 JPEG, "" = there is none. Never written to disk (the user)."""
    r = awake.run(["ffmpeg", "-nostdin", "-v", "error", *_from(path, t), "-map", "0:V:0", "-frames:v", "1",
                   "-vf", f"[in]fps={FPS}:start_time=0[r];" + chain.replace("[in]", "[r]", 1), "-f", "image2pipe", "-c:v", "mjpeg", "-q:v", "4", "-"], timeout=60, **QUIET)
    return base64.b64encode(r.stdout).decode()


def stills(path, at, seconds):
    """Up to 5 pictures around a moment, 1.5 s apart."""
    start = _watched(at, seconds)
    return [pic for k in range(5) if start + 1.5 * k < seconds and (pic := _still(path, start + 1.5 * k))]


def seen(raw):
    """What the picture model said, only what we know and in the right types; None = nothing we can use."""
    if not isinstance(raw, dict):
        return None
    # (half an emoji, which JSON can hold, can't be saved)
    screen, changed = (" ".join(x.encode("utf-8", "ignore").decode().split())[:160] if isinstance(x := raw.get(k), str) else ""
                       for k in ("screen", "changed"))
    result = str(raw.get("result")).strip().lower()
    result = result if result in RESULTS else "unclear"
    if not screen and not changed and result == "unclear":
        return None
    number = re.match(r"\d+(\.\d+)?", str(raw.get("exciting")).strip())
    return {"screen": screen, "changed": changed, "result": result, "exciting": min(10, float(number.group())) if number else 0,
            "scoreboard": raw.get("scoreboard") is True}


def _ask(cfg, model, system, user, temperature, images=None, max_tokens=600):
    """An answer of this PC's AI and of no other: footage, and what was seen in it, never leaves this PC. The trace keeps neither what
    was asked nor the answer."""
    import llm                                      # heavy, and only needed here
    with llm.only_here(), llm.unkept(), llm.limit(AI_SECONDS):
        return llm.chat_json(cfg["url"], model, system, user, temperature, images=images, max_tokens=max_tokens)


def _failed(exc):
    """An error for the job's log: only the network's own words, others may quote the answer."""
    return str(exc)[:120] if isinstance(exc, OSError) else type(exc).__name__


def _each(todo, ask, until, what, tick=None):
    """ask(x) for each: True = answered, False = no real answer, None = there was nothing to ask. Two failures in a row = the AI is
    off or can't do it, and the rest isn't asked. A time-out isn't one: another program uses the AI, and x gets one more try at the
    end. Not after `until` (awake.clock). Returns whether all were asked."""
    todo, again, failed = list(todo), [], 0
    for k, x in enumerate(itertools.chain(todo, again), 1):         # (`again` is read when the others are done)
        if failed == 2 or awake.clock() > until:
            return False
        try:
            got, why = ask(x), "no real answer"
        except Exception as exc:
            got, why = False, _failed(exc)
            if isinstance(exc, TimeoutError):       # (no connection in time is an URLError)
                failed -= 1
                if k <= len(todo):
                    again.append(x)
        if got is None:
            continue
        if got:
            failed = 0
        else:
            failed += 1
            print(f"  (the AI couldn't say {what(x)}: {why})")
        if tick:
            tick(min(k, len(todo)), len(todo))
    return True


def heard(path, moments, info, work):
    """The moments, best first, each with "said": what people say around it (at most 200 characters, "" = nothing); excited words
    add 1 to its score, once. Only those without it are listened to. Personal: it goes to this PC's AI and is never printed, and
    the sound cut out for it in `work` is deleted, also what a stopped job left there. Whisper missing or failing = no "said"."""
    import run_episode as R                         # heavy, and only needed here
    work, jobs = Path(work), []

    def clean():
        for _ in range(10):                         # a program that was just stopped can hold a file for a moment
            shutil.rmtree(work, ignore_errors=True)
            if not work.exists():
                break
            time.sleep(0.1)
    clean()
    todo = [m for m in moments if "said" not in m]
    if not todo or info.get("silent") or not info["tracks"]:
        return moments
    if not R.VOICE_PY.exists():
        print("  (what is said isn't listened to: tools/voice-venv isn't installed)")
        return moments
    tracks = [t["index"] for t in info["tracks"] if MIC.search(t["title"])] or [t["index"] for t in info["tracks"]]
    try:
        work.mkdir(parents=True)
        t0, length = awake.clock(), BEFORE + AFTER
        for k, m in enumerate(todo):
            if awake.clock() - t0 > LISTEN_MOST:
                break
            wav = work / f"{k}.wav"
            try:
                r = awake.run(["ffmpeg", "-y", "-nostdin", "-v", "error", "-ss", f"{max(0, m['at'] - BEFORE):.3f}", "-t", str(length), "-i", str(path),
                               "-filter_complex", _sound(0, tracks, length) + "[a]", "-map", "[a]", "-ac", "1", "-ar", "16000", str(wav)],
                              timeout=60, **QUIET)
            except subprocess.TimeoutExpired:       # the next ones would hang too: what is there is listened to
                break
            if r.returncode == 0:
                jobs.append((m, {"wav": str(wav), "out": str(work / f"{k}.json")}))
        if not jobs:
            print("  (what is said isn't listened to: its sound couldn't be cut out of the recording)")
            return moments
        (work / "jobs.json").write_text(json.dumps([job for _, job in jobs]), encoding="utf-8")
        r = awake.run([str(R.VOICE_PY), str(ROOT / "pipeline" / "listen.py"), str(work / "jobs.json")], timeout=LISTEN_MOST, text=True,
                      encoding="utf-8", errors="replace", env={**os.environ, "TQDM_DISABLE": "1", "PYTHONWARNINGS": "ignore"}, **QUIET)
        if r.returncode:                            # only the error's name: its text may quote what was said
            why = re.findall(r"^([\w.]+(?:Error|Exception))\b", r.stderr, re.M)
            print(f"  (Whisper stopped while listening to what is said: {why[-1] if why else r.returncode})")
    except (OSError, subprocess.SubprocessError) as exc:
        print(f"  (couldn't listen to what is said: {_failed(exc)})")
    finally:
        for m, job in jobs:
            try:
                text = " ".join(json.loads(Path(job["out"]).read_text(encoding="utf-8"))["text"].split())
            except (OSError, ValueError):           # not reached, or stopped while it was written
                continue
            m["said"] = text[:200]
            if EXCITED.search(" ".join(re.findall(r"\w+", re.sub("['’]", "", text.lower())))):
                m["score"] = round(m["score"] + 1.0, 2)
        clean()
    return sorted(moments, key=lambda m: (False, 0) if "achievement" in m else (True, -m["score"]))


def look(path, moments, game, info, cfg, tick=None):
    """The moments, each with "seen": what this PC's picture model says about it. Only those without it are asked, best first.
    tick(done, of)."""
    name = f"The game is {game}." if game else "You aren't told the game: say only what kind of game it is, never a game's name."

    def ask(m):
        pics = stills(path, m["at"], info["seconds"])
        if not pics:                                # only the sound goes on here
            return None
        got = seen(_ask(cfg, cfg.get("vision_model") or cfg["model"], LOOK, f"{name} What happens in this moment?", 0.1, pics))
        if got:
            m["seen"] = got
        return bool(got)
    _each([m for m in moments if "seen" not in m], ask, awake.clock() + WATCH_MOST, lambda m: f"what happens at {m['at']:.0f} s", tick)
    return moments


def _rank(m):
    return "achievement" in m, m.get("seen", {}).get("exciting", 0), m["score"]


def _left_out(m):
    s = m.get("seen")
    return bool(s) and "achievement" not in m and (s["scoreboard"] or s["result"] == "menu" or s["exciting"] <= 2)


def _calm(m):
    return _left_out(m) and not m["seen"]["scoreboard"] and m["seen"]["result"] not in ("menu", "unclear")      # (a lobby is often unclear)


def _story(told, length, game, cfg):
    """Those of these moments the text model picks; [] = it didn't."""
    lines = [f"{k}. {m['seen']['screen']} {m['seen']['changed']} Result: {m['seen']['result']}. Exciting: {m['seen']['exciting']:g}."
             + (" The player got an achievement." if "achievement" in m else "")
             + (f" Said: {m['said']}" if m.get("said") else "") for k, m in enumerate(told, 1)]
    if any(m.get("said") for m in told):
        lines.append("What people said was written down by a machine and can be wrong: trust what was seen more.")
    few, many = (x // (BEFORE + AFTER) for x in LENGTHS[length])
    try:
        got = _ask(cfg, cfg["model"], STORY.format(few=few + 1, many=many), (f"The game is {game}.\n" if game else "") + "\n".join(lines), 0.3)
    except Exception as exc:
        print(f"  (the AI couldn't choose the parts: {_failed(exc)})")
        return []
    numbers = got.get("parts") if isinstance(got, dict) else None
    want = {str(x).strip() for x in numbers} if isinstance(numbers, list) else ()
    return [m for k, m in enumerate(told, 1) if str(k) in want]


def _hide_names(parts, names):
    """In the stretches `names` the picture is blurred all over: that piece of a part, not the rest of it, unless that is a crumb."""
    for a, b in _joined(names):
        cuts = [(p, sorted({p["start"], p["end"], *(x for x in (a, b) if p["start"] < x < p["end"])})) for p in parts]
        parts = [{**p, "start": s, "end": e, "whole": p["whole"] or a <= s and e <= b or len(at) > 2 and e - s < LEAST / 2} for p, at in cuts for s, e in zip(at, at[1:])]
    return parts


def choose(moments, length, seconds, game, cfg, check=None):
    """(the parts to show, "ai" or "measured"). The text model picks a small story from what was seen; it is filled up with the most
    exciting others, before its ending when there are any. No answer = the best by measuring. Achievements always count first.
    check(parts) = (stretches that aren't play, stretches with a list of names, parts it couldn't look at): the first two are taken
    out and the next best comes in, a few times. Names that can't be left out are blurred all over."""
    low, high = LENGTHS[length]
    out = [m for m in moments if _left_out(m)]
    good = [m for m in moments if not _left_out(m)]
    if not any("seen" in m and m["seen"]["exciting"] > 2 for m in good):       # a calm game: its calm moments are the story
        good, out = good + [m for m in out if _calm(m)], [m for m in out if not _calm(m)]
    told = sorted((m for m in good if "seen" in m), key=lambda m: m["at"])
    if not good:                                    # nothing but dull ones: better those than names
        good, out = [m for m in out if not m["seen"]["scoreboard"]], [m for m in out if m["seen"]["scoreboard"]]
    story = _story(told, length, game, cfg) if told and seconds > low else []
    if story:
        ending = story[-1]
        good = sorted(sorted(good, key=_rank, reverse=True), key=lambda m: m["at"] > ending["at"])
        story += [m for m in good if "achievement" in m and m not in story]
        while _length(_spans(story, seconds)) > high:
            story.remove(min((m for m in story if m is not ending), key=_rank))
    else:
        good = sorted(good, key=lambda m: ("achievement" not in m, -m["score"]))
    # at the very start or end the pictures of a moment reach further than its part
    boards = [[max(0, min(m["at"] - BEFORE, first)), min(seconds, max(m["at"] + AFTER, first + 6.2))] for m in moments if m.get("seen", {}).get("scoreboard")
              for first in [_watched(m["at"], seconds)]]
    menus, names, bad = [], boards, boards
    first = parts = pick(good, length, seconds, sure=story, avoid=out, bad=bad)
    for k in range(ROUNDS if check else 0):
        wrong, lists, unseen = check(parts)
        fresh = [s for s in wrong + lists if _without([s], bad, 0)]
        # came in later, and the AI had no time for it any more
        late = [p for p in unseen if not any(f["start"] <= p["start"] and p["end"] <= f["end"] for f in first)]
        if not fresh and not late:
            break
        menus, names = menus + wrong, boards + [[max(0, a), min(seconds, b)] for a, b in lists]
        bad = _without(menus, names, 0) + names     # the first ones come back first: names only when nothing else is left
        last = late or k == ROUNDS - 1              # only what was looked at: a recording full of menus never shows a name unseen
        parts = pick(good, length, seconds, sure=story, avoid=out, bad=bad, only=[p for p in parts if p not in late] if last else None)
        if last:
            break
    if bad:
        print("  not play, or a list of names, so left out where possible: " + ", ".join(f"{a:.0f}-{b:.0f} s" for a, b in _joined(bad)))
    parts = _hide_names(parts, names)
    least = low if seconds > low else seconds / 2
    while (parts[-1]["whole"] and _length((p["start"], p["end"]) for p in parts[:-1]) >= least        # no blurred ending without need
           and not any("achievement" in m and parts[-1]["start"] <= m["at"] <= parts[-1]["end"] for m in moments)):
        parts.pop()
    return parts, "ai" if story or seconds <= low else "measured"       # (a short recording is used whole: nothing was picked)


def _grey(path, start, end, w, h, hide=""):
    """Small grey pictures of this stretch, 4 a second; [] = it can't be read."""
    try:
        raw = awake.run(["ffmpeg", "-nostdin", "-v", "error", "-reinit_filter", "0", *_from(path, start), "-map", "0:V:0",
                         "-vf", f"fps=4:start_time=0,trim=end_frame={round((end - start) * 4)},scale={w}:{h}{hide},format=gray", "-f", "rawvideo", "-"],
                        timeout=300, **QUIET).stdout
    except (OSError, subprocess.TimeoutExpired):
        return []
    return [raw[k:k + w * h] for k in range(0, len(raw) - w * h + 1, w * h)]


def _black(path, start, end):
    """The black stretches at the start and end of a part, when they are long enough to see."""
    pics = _grey(path, start, end, 32, 18)
    light = [k / 4 for k, pic in enumerate(pics) if sum(pic) / len(pic) >= DARK]
    if not light:
        return [[start, end]] if pics else []
    ends = start + light[-1] if light[-1] < (len(pics) - 1) / 4 else end        # (no new pictures at the end: the last one is held)
    return [[a, b] for a, b in ((start, start + light[0]), (ends, end)) if b - a > 0.75]


def _spots(part):
    """The seconds of a part that are looked at one by one."""
    return list(range(math.ceil(part["start"]), int(part["end"]) + 1))


def _no_play(part, known):
    """The stretches of a part that show a menu, up to the stills around them that don't. In the middle only longer ones: one wrong
    answer shouldn't cut a moment in two."""
    at, out = _spots(part), []
    for no, run in itertools.groupby(range(len(at)), key=lambda k: known[at[k]][0] is False):
        run = list(run)
        if no and (run[0] == 0 or run[-1] == len(at) - 1 or len(run) > 2):
            out.append([at[run[0] - 1] if run[0] else part["start"], at[run[-1] + 1] if run[-1] < len(at) - 1 else part["end"]])
    return out


def _lists(known):
    """The stretches where a list of names was seen: from the still before it that has none to the next one that has none, or one
    that wasn't asked for (then that second isn't shown)."""
    def edge(t, way):
        while known.get(t, (None, False))[1] is not False:
            t += way
        return t
    return [[edge(t, -1), edge(t, 1)] for t, (_, names) in sorted(known.items()) if names]


def _yes(x):
    """True / False as a model writes them, else None."""
    return {"true": True, "yes": True, "false": False, "no": False}.get(str(x).strip().lower())


def parts_of(path, moments, length, info, game, cfg, boxes, tick=None, place=0.5):
    """(the parts to cut, "ai" or "measured", True = every still of them was looked at for names). `choose`, checked: is the game
    being played in this still, and can a list of names be read? The stills have the places in `boxes` blurred, as in the video.
    place: see follow."""
    known, black, until, on = {}, {}, None, True      # known: second -> (play, names), None = nobody knows
    blur = gamenames.chain("in", "b", boxes, info["w"], info["h"]) + ";[b]"
    chain = blur + "scale=768:-2"

    def ask(t):
        pic = _still(path, t, chain) if t < info["seconds"] else ""
        if not pic:                                 # the last picture is held here, and it can be a list too; or it's the very end
            known[t] = None, False if t > info["seconds"] - 1 else None
            return None
        got = _ask(cfg, cfg.get("vision_model") or cfg["model"], PLAY, "Is this play, and can a list of names be read?", 0.1, [pic])
        known[t] = False if _yes(got.get("replay")) else _yes(got.get("play")), _yes(got.get("names"))
        return known[t] != (None, None)

    def check(parts):
        nonlocal until, on
        until = until or awake.clock() + CHECK_MOST
        todo = {}
        for p in parts:
            a, b = p["start"], p["end"]
            if (a, b) not in black:
                black[a, b] = _black(path, a, b)
            for t in _spots(p):
                if any(s <= t <= e for s, e in black[a, b]):
                    known.setdefault(t, (None, False))
                elif t not in known:
                    todo[t] = min(t - a, b - t)
        # the ends first: what there is no time for is in the middle
        on = on and _each(sorted(todo, key=todo.get), ask, until, lambda t: f"what is shown at {t} s", tick)
        for t in todo:
            known.setdefault(t, (None, None))
        some = any(play is not None for play, _ in known.values())
        return ([s for p in parts for s in _no_play(p, known)] + [s for p in parts for s in black[p["start"], p["end"]]],
                _lists(known),
                [p for p in parts if some and any(known[t] == (None, None) for t in _spots(p)) and not any(known[t][0] for t in _spots(p))])
    parts, how = choose(moments, length, info["seconds"], game, cfg, check)
    for p, crop in zip(parts, follow(path, parts, info, game, cfg, blur, place, tick)):
        p["crop"] = 0.5 if p["whole"] else crop_x(path, p["start"], p["end"], info, boxes) if crop is None else crop
    return parts, how, all(known.get(t, (None, None))[1] is not None for p in parts for t in _spots(p))


def _player(raw):
    """Where the model saw the player's character: its middle, 0-1 of the picture's width; "eyes" = seen through its eyes; None = don't know."""
    view = str(raw.get("view")).strip().lower() if isinstance(raw, dict) else ""
    if view == "eyes":
        return "eyes"
    box = raw.get("box") if view in ("character", "unclear") else None      # (unsure what it is, its box was still right)
    if not isinstance(box, list) or len(box) != 4 or not all(type(x) in (int, float) and 0 <= x <= 1000 for x in box):
        return None
    left, top, right, bottom = box
    return (left + right) / 2000 if left < right and top < bottom and right - left < 900 else None     # (as wide as the picture says nothing)


def _spread(n):
    """0 to n-1: the first, the last, then always the one furthest from those before it."""
    out = [0]
    while len(out) < n:
        out.append(max(range(n), key=lambda k: min(abs(k - x) for x in out)))
    return out


def follow(path, parts, info, game, cfg, blur, place=0.5, tick=None):
    """The crop of each part by where the picture model sees the player's character in stills about 1 s apart: a number, or keys when it
    has to move (_camera). None = it doesn't know, or it isn't asked. place = where in the window the character should be, 0-1."""
    # the real model put its boxes 6 % too far right on a picture 768 wide; on this square one, padded below, they were right
    chain = blur + r"scale=1024:-2,pad=1024:max(1024\,ih):0:0"
    wide, seen, todo = info["h"] * 9 / 16 / info["w"], [{} for _ in parts], []
    if wide > 0.99:                                 # upright: nothing is cut off at the sides
        return [None] * len(parts)
    for no, p in enumerate(parts):
        if not p["whole"]:
            n, last = max(2, round(p["end"] - p["start"]) + 1), max(0, p["end"] - p["start"] - 0.1)
            todo += [(rank, no, round(last * k / (n - 1), 2)) for rank, k in enumerate(_spread(n))]

    def ask(x):
        _, no, t = x
        pic = _still(path, parts[no]["start"] + t, chain)
        if not pic:
            return None
        seen[no][t] = None
        got = _ask(cfg, cfg.get("vision_model") or cfg["model"], PLAYER,
                   (f"The game is {game}. " if game else "") + "Where is the character that the player controls?", 0.1, [pic])
        seen[no][t] = _player(got)
        return str(got.get("view")).strip().lower() in ("eyes", "character", "unclear")
    _each(sorted(todo), ask, awake.clock() + FOLLOW_MOST, lambda x: f"where the player is at {parts[x[1]]['start'] + x[2]:.0f} s", tick)
    return [_aim(answers, wide, place) for answers in seen]


def _aim(answers, wide, place):
    """The crop for these answers {second of the part: _player's}; None = too few of them say something."""
    enough = max(2, len(answers) / 2)
    at = sorted((t, x) for t, x in answers.items() if x not in (None, "eyes"))
    eyes = sum(x == "eyes" for x in answers.values())
    if eyes >= enough and eyes > len(at):
        return 0.5                                  # the middle is where one aims
    wrong = [b for (_, a), b, (_, c) in zip(at, at[1:], at[2:]) if min(b[1] - a, b[1] - c) > SPIKE or max(b[1] - a, b[1] - c) < -SPIKE]
    # the first and the last have one side only, and can be a real dash: they go when they are a whole window away from two that agree
    wrong += [a for a, b, c in (at[:3], at[:-4:-1]) if abs(a[1] - b[1]) > 2 * SPIKE and abs(b[1] - c[1]) <= SPIKE] if len(at) > 2 else []
    at = [x for x in at if x not in wrong]
    return _camera(at, wide, place) if len(at) >= enough else None


def _camera(at, wide, place):
    """The crop that keeps the player in view: at = [(second, its middle)], wide = the window, both in shares of the picture's width. One
    number when the player stays in the middle half of a window that stands still, else [[second, crop], ...] of the calmest way there is."""
    free = 1 - wide

    def spans(low, high):
        """For each moment how far left and right the window can be with the player between these shares of it."""
        return [[max(0, min(free, x - share * wide)) for share in (high, low)] for _, x in at]
    still = spans(0.25, 0.75)
    low, high = max(a for a, _ in still), min(b for _, b in still)
    if low <= high:
        usual = sorted(x for _, x in at)[len(at) // 2]
        return round(max(low, min(high, usual - place * wide)) / free, 4)
    times = [t for t, _ in at]
    gaps = [(b - a) * FASTEST * wide for a, b in zip(times, times[1:])]
    for shares in ((0.25, 0.75), (0.1, 0.9)):       # too fast like that: nearly anywhere in the window will do
        way = _taut(times, spans(*shares))
        if all(abs(b - a) <= gap for a, b, gap in zip(way, way[1:], gaps)):
            break
    else:                                           # faster than the window may be: half too early, half too late
        way = [(a + b) / 2 for a, b in zip(_slowed(way, gaps), _slowed(way[::-1], gaps[::-1])[::-1])]
    return [[t, round(x / free, 4)] for t, x in zip(times, way)]


def _taut(times, spans):
    """The way through these spans like a string pulled tight: it stands still where it can and is never faster than it must be."""
    way = [(a + b) / 2 for a, b in spans]
    for _ in range(3000):
        before = way[:]
        for k, (low, high) in enumerate(spans):
            a, b = max(0, k - 1), min(len(way) - 1, k + 1)
            if a == k or b == k:                    # the ends hang free
                x = way[b if a == k else a]
            else:
                x = way[a] + (way[b] - way[a]) * (times[k] - times[a]) / (times[b] - times[a])
            way[k] = max(low, min(high, x))
        if max(abs(a - b) for a, b in zip(way, before)) < 1e-5:
            break
    return way


def _slowed(way, gaps):
    out = way[:1]
    for x, gap in zip(way[1:], gaps):
        out.append(max(out[-1] - gap, min(out[-1] + gap, x)))
    return out


def _glide(keys):
    """ffmpeg's expression in t for a crop with keys: a smooth curve through all of them that never swings past one."""
    lines = [(b[1] - a[1]) / (b[0] - a[0]) for a, b in zip(keys, keys[1:])]
    speed = [0, *(2 * a * b / (a + b) if a * b > 0 else 0 for a, b in zip(lines, lines[1:])), 0]

    def piece(k):
        (t, x), (end, to) = keys[k:k + 2]
        d, a, b = end - t, (end - t) * speed[k], (end - t) * speed[k + 1]
        return f"{x:.4f}+st(0,clip((t-{t:.2f})/{d:.2f},0,1))*({a:.5f}+ld(0)*({3 * (to - x) - 2 * a - b:.5f}+ld(0)*({a + b - 2 * (to - x):.5f})))"

    def tree(low, high):                            # halved each time: ffmpeg allows only so many brackets inside each other
        if high - low == 1:
            return piece(low)
        mid = (low + high) // 2
        return f"if(lt(t,{keys[mid][0]:.2f}),{tree(low, mid)},{tree(mid, high)})"
    return f"({tree(0, len(lines))})"


def crop_x(path, start, end, info, boxes=()):
    """Where the 9:16 window of this part sits, 0 (left) to 1 (right). Anything but 0.5 only when the movement is clearly at one side;
    what is in `boxes` (blurred) doesn't count."""
    w, h = 96, 54
    wide = round(w * info["h"] * 9 / 16 / info["w"])        # the window, on this small picture
    if wide >= w:
        return 0.5
    hide = "".join(f",drawbox=x=iw*{b['x']}:y=ih*{b['y']}:w=ceil(iw*{b['w']}):h=ceil(ih*{b['h']}):c=black:t=fill" for b in boxes)
    pics = _grey(path, start, end, w, h, hide)
    # each place counts once: a camera that turns for a moment has moved everywhere, a flickering sign only where it is
    moved = {k for a, b in zip(pics, pics[1:]) for k in range(w * h) if abs(a[k] - b[k]) > 12}
    column = [sum(y * w + x in moved for y in range(h)) for x in range(w)]
    window = [sum(column[x:x + wide]) for x in range(w - wide + 1)]
    best, last = max(window), w - wide
    if best < 0.05 * wide * h or best < 2 * window[last // 2]:
        return 0.5
    at = [x for x, n in enumerate(window) if n >= 0.98 * best]
    x = at[len(at) // 2]                                    # all of it is in view at several places: the middle one
    return round(x / last, 4) if best >= 2 * window[last - x] else 0.5      # as much at the other side: neither


def _put(made, out):
    """A finished file to its place, at once: a stopped job never leaves half a video there."""
    out.parent.mkdir(parents=True, exist_ok=True)
    part = out.with_name(out.name + ".part")
    try:
        shutil.move(made, part)                     # output/ may be on another drive: then this is a copy
        os.replace(part, out)
    except OSError:
        part.unlink(missing_ok=True)
        raise


def cut(path, parts, out, info, boxes, sound="on", tracks=(0,), work=None, lo=0.7, hi=0.97, crf=20):
    """The parts of a recording as one finished vertical video at `out`. `info` = probe(path); boxes = the places to blur
    (gamenames.boxes): without its blur no video is made; sound = on / quiet / off."""
    import run_episode as R                         # heavy, and only needed here
    out = Path(out).resolve()
    work = Path(work or ROOT / "build" / out.stem).resolve()
    work.mkdir(parents=True, exist_ok=True)
    have = {t["index"] for t in info["tracks"]}
    tracks = [t for t in tracks if t in have] if sound != "off" else []
    cmd, pics, sounds, total = ["ffmpeg", "-y", "-nostdin", "-loglevel", "error"], [], [], 0
    for k, p in enumerate(parts):
        frames = max(1, round((p["end"] - p["start"]) * FPS))
        d = frames / FPS
        total += d
        # (a recording can change its size on the way: starting the filters again for that never ends, gamenames.chain scales it)
        cmd += ["-reinit_filter", "0", *_from(Path(path).resolve(), p["start"])]
        # the last frame is held to the end: a still screen may have no new frame for seconds (no frame at all, where only the
        # sound goes on = black, so the parts behind it stay with their sound)
        places = [{"x": 0, "y": 0, "w": 1, "h": 1}] if p["whole"] else boxes
        # (made big before a crop that moves: its steps of 2 pixels would show as a tremble)
        big, crop = ("scale=-2:1920,", _glide(p["crop"])) if isinstance(p["crop"], list) else ("", f"{p['crop']:.4f}")
        pics.append(f"[{k}:V:0]fps={FPS}:start_time=0[r{k}];{gamenames.chain(f'r{k}', f'b{k}', places, info['w'], info['h'])};"
                    f"[b{k}]{big}crop='min(iw,ih*9/16)':'min(ih,iw*16/9)':'(iw-ow)*{crop}':'(ih-oh)/2',"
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
    made = work / "cut.mp4"
    # (in a file: Windows starts no command longer than 32,767 characters, and many parts with many blurred places are)
    (work / "cut.filter").write_text(";".join(pics + sounds + [mix + "[a]"]), encoding="utf-8")
    cmd += ["-/filter_complex", str(work / "cut.filter"), "-map", "[v]", "-map", "[a]", "-c:v", "libx264",
            "-preset", "medium", "-crf", str(crf), "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", str(made)]
    try:
        R.encode_with_progress(cmd, work, total, lo, hi)
    except subprocess.CalledProcessError:
        made.unlink(missing_ok=True)
        log = (work / "encode.log").read_text(encoding="utf-8", errors="replace")
        raise RuntimeError(f"couldn't cut the recording: {_why(log.split('FFMPEG:', 1)[-1])}") from None
    _put(made, out)


def _percents(lo, hi, stage):
    """A tick(0-1) that reports each new percent, from lo to hi of the job."""
    last = -1

    def tick(x):
        nonlocal last
        if int(x * 100) > last:
            last = int(x * 100)
            report(lo + x * (hi - lo), stage)
    return tick


def fetch(folder, rec, hi=0.1):
    """A recording picked from Steam, copied into its folder once -> its record. Stopped in the middle = started over."""
    import steamrec
    source = folder / rec["file"]
    with S.locked(source):                          # a job that outlived the studio may still be copying it
        rec = {**S.read_json(folder / "recording.json", {}, must=True), "game": rec["game"]}
        if rec.get("seconds") and source.exists():
            return rec
        report(0, "Fetching the recording")
        one = next((r for r in steamrec.found(S.load_settings()["gameplay"]["steam_folder"])[0] if r["id"] == rec["steam"]), None)
        if not one:
            raise SystemExit(GONE)
        steamrec.clear(source)                      # half a copy is started over: its room counts as free
        try:
            need_room(one["size"], folder)
        except ValueError as e:
            raise SystemExit(str(e)) from None
        try:
            start = steamrec.join(one, source, _percents(0, hi, "Fetching the recording"))["start"]
        except ValueError:
            raise SystemExit(GONE) from None
        info = probe(source)
        rec = {**rec, **info, "size": source.stat().st_size, "listed": one["seconds"],
               "silent": silent(source, info["seconds"], [t["index"] for t in info["tracks"]]),
               "achievements": steamrec.achievements(one, start, info["seconds"])}
        S.write_json(folder / "recording.json", rec)
    return rec


def with_achievements(moments, earned):
    """The moments with these achievements first: certain ones, so what was only measured close to one gives way."""
    sure = []
    for a in earned:
        if not sure or a["at"] - sure[-1]["at"] >= AFTER - 1:       # (closer = already in the part of the one before)
            score = max((m["score"] for m in moments if abs(m["at"] - a["at"]) < APART), default=0)
            sure.append({"at": a["at"], "score": score, "achievement": a["name"]})
    return sure + [m for m in moments if all(abs(m["at"] - a["at"]) >= APART for a in sure)]


def moments_of(folder, rec, game, tracks, lo=0, hi=0.3):
    """The recording's moments, best first. Measuring takes minutes, so they stay in found.json for the next video of it."""
    kept, tracks = S.read_json(folder / "found.json", {}), list(tracks)
    if kept.get("tracks") == tracks:
        moments = kept["moments"]
        if kept.get("game") != game:                # seen with another game in mind: looked at again
            moments = [{k: v for k, v in m.items() if k != "seen"} for m in moments]
    else:
        moments = candidates(measure(folder / rec["file"], rec["seconds"], tracks, _percents(lo, hi, "Watching the game")))
        moments = with_achievements(moments, rec.get("achievements", []))
    S.write_json(folder / "found.json", {"game": game, "tracks": tracks, "moments": moments})
    return moments


def _best_at(parts, moments):
    """Where in the finished video its best moment is, in seconds; never in a part that is blurred all over."""
    for at in [m["at"] + 0.5 for m in moments] + [(p["start"] + p["end"]) / 2 for p in parts]:
        before = 0
        for p in parts:
            if p["start"] <= at < p["end"] and not p["whole"]:
                return before + min(at, p["end"] - 0.1) - p["start"]
            before += p["end"] - p["start"]
    return 0


def _frames(parts):
    return sum(max(1, round((p["end"] - p["start"]) * FPS)) for p in parts)


def finish(key, title, parts, moments, issues, root=ROOT):
    """What the Videos page, posting and Stats want beside output/<key>.mp4. The video is done: nothing that fails here stops it."""
    out = root / "output"

    def cover():                                    # from the finished video: what is cropped away or blurred there stays so
        r = awake.run(["ffmpeg", "-y", "-nostdin", "-v", "error", "-ss", f"{_best_at(parts, moments):.3f}", "-i", str(out / f"{key}.mp4"),
                       "-frames:v", "1", "-q:v", "2", str(out / f"{key}_cover.jpg")],
                      timeout=120, text=True, encoding="utf-8", errors="replace", **QUIET)
        if r.returncode:
            raise RuntimeError(_why(r.stderr))

    def name():
        with S.locked(out / "labels.json"):         # (the server writes it too)
            labels = S.read_json(out / "labels.json", {}, must=True)
            if key not in labels:
                free, n = title, 2
                while free in labels.values():
                    free, n = f"{title} ({n})", n + 1
                S.write_json(out / "labels.json", {**labels, key: free})

    def check():
        S.write_json(out / f"{key}_check.json", {"issues": [{"shots": [], **i} for i in issues]})      # the page reads `shots`

    def length():
        S.write_json(root / "build" / key / "timing.json", {"total_frames": _frames(parts), "fps": FPS})
    for do in (cover, name, check, length):
        try:
            do()
        except Exception as exc:
            print(f"  (the video is fine, but its {do.__name__} couldn't be saved: {exc})")


def _usable(video, parts):
    """Is this the whole cut of these parts? Read to its end: the length at its start survives a power cut, the pictures may not."""
    try:
        return (abs(probe(video)["seconds"] - _frames(parts) / FPS) < 0.5
                and subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-i", str(video), "-f", "null", "-"], capture_output=True, **QUIET).returncode == 0)
    except (ValueError, RuntimeError, OSError, subprocess.SubprocessError):
        return False


def _alone(plain, out, work, seconds):
    """The cut as the video, without a character: its picture as small as `cut` makes it for output/, or as it is when that fails."""
    import run_episode as R
    made = work / "cut.mp4"
    try:
        R.encode_with_progress(["ffmpeg", "-y", "-nostdin", "-loglevel", "error", "-i", str(plain), "-c:v", "libx264", "-preset", "medium",
                                "-crf", "20", "-c:a", "copy", "-movflags", "+faststart", str(made)], work, seconds, 0.96, 0.99)
    except (OSError, subprocess.SubprocessError):
        shutil.copyfile(plain, made)
    _put(made, out)


def hosted(plain, parts, out, work, choices, kept, hint, silent, cfg):
    """The finished cut `plain` with the character over it -> `out`, and the issues for its check. Whatever fails there (the voice code and a
    missing Blender leave with SystemExit), `plain` is the video and the check says who is missing. choices, kept: see make."""
    name, no, issues = choices["character"], "the character couldn't be loaded", []
    spoken, total = None, _frames(parts) / FPS

    def issue(kind, what, level="info"):
        issues.append({"level": level, "kind": kind, "what": what})
    try:
        import commentary                           # (these two import this file)
        import gameplay_host
        if name not in S.character_ids():           # (load_character would give a stand-in)
            no = "this character was deleted"
            raise ValueError(no)
        profile = S.load_character(name)
        name = profile["name"]
        report(HER_FROM, "Writing")
        no = "the comments couldn't be written"
        said = kept("comments.json")
        if not said:
            seen = commentary.watch(plain, parts, choices["game"], cfg)
            report(0.4, "Writing")
            comments, how = commentary.write(seen, total, choices["mode"], profile, choices["game"], hint, cfg)
            for c, gesture in zip(comments, commentary.gestures([c["feeling"] for c in comments])):
                c["gesture"] = gesture
            said = {"choices": choices, "comments": comments, "how": how}
            S.write_json(work / "comments.json", said)
        if said["how"] != "ai":
            issue("comments", "The comments are only general reactions, because the AI on this PC gave none that could be used.")
        report(0.43, "Voice")
        no = "the comments couldn't be spoken"
        spoken, note = gameplay_host.speak(said["comments"], choices["character"], work)
        if note:
            issue("voice", note)
        spoken = gameplay_host.fit(spoken, total)
        if not spoken:
            no = "the video is too short for the comments"
            raise RuntimeError(no)
        report(0.48, "Video")
        no = "there isn't enough room on the disk"
        need_room(max(0, total - len(list((work / "frames").glob("f_*.png"))) / FPS) * HER_BYTES, work)
        no = "Blender couldn't make the pictures"
        frames = gameplay_host.perform(gameplay_host.stage(spoken, total, choices["character"], choices["side"]), work, 0.48, 0.92)
        no = "the character couldn't be put over the game"
        gameplay_host.lay_over(plain, frames, spoken, out, S.read_json(work / "her" / "timing.json", {}), side=choices["side"],
                               size=choices["size"], work=work, lo=0.92, hi=0.96)
        if silent:
            issue("silent", f"The recording has no sound: the voice of {name} is all there is to hear.")
    except (SystemExit, Exception) as exc:
        # (once she has spoken the errors are gameplay_host's own words about Blender and ffmpeg)
        print(f"  (the character is missing in this video, {no}: {exc if spoken and isinstance(exc, RuntimeError) else _failed(exc)})")
        issues = []
        issue("missing", f"{name} is missing in this video: {no}.", "warn")
        if silent:
            issue("silent", "The recording has no sound, so the video has none.")
        _alone(plain, out, work, total)
    return issues


def make(rid, key, game="", length="30-60", sound="on", tracks=(0,), root=ROOT, character="none", mode="player", side="right", size="normal"):
    """recordings/<rid>/ -> output/<key>.mp4, and its path. What is done stays in build/<key>/, for the same job once more: parts.json,
    game.mp4 (the cut, with a character), comments.json, made.json (the video is finished)."""
    folder, work, out = root / "recordings" / rid, root / "build" / key, root / "output" / f"{key}.mp4"
    boxes, where = gamenames.boxes(game, root)      # (places marked since then count too: no name stays in a cut made before)
    choices = {"recording": rid, "game": game, "length": length, "sound": sound, "tracks": list(tracks), "boxes": boxes, "where": where,
               "character": character, "mode": mode, "side": side, "size": size}
    note = folder / "recording.json"
    rec, lo = S.read_json(note, {}, must=True), 0
    if not rec:
        raise SystemExit("This recording was removed from the Gameplay page.")
    rec["game"] = game
    share = 1 if character == "none" else HER_FROM

    # what was chosen or written while the AI was off is asked for again, but not once Blender has begun with it or a video is made of it
    settled = (work / "made.json").exists() or (work / "frames").exists()

    def kept(name):                                 # made with other choices = made again
        d = S.read_json(work / name, {})
        if d.get("choices") != choices or d.get("how", "ai") != "ai" and not settled:
            return {}
        return d
    if rec.get("steam") and not (rec.get("seconds") and (folder / rec["file"]).exists()):
        rec, lo = fetch(folder, rec, 0.1 * share), 0.1 * share
    report(lo, "Watching the game")
    S.write_json(note, rec)
    cfg, plan = S.load_settings()["ollama"], kept("parts.json")
    if not plan:
        for old in ("made.json", "comments.json", "game.mp4"):         # they belong to other parts
            (work / old).unlink(missing_ok=True)
        moments = moments_of(folder, rec, game, tracks, lo, 0.3 * share)

        def keep():                                 # as it goes: a job stopped here doesn't listen or ask again
            S.write_json(folder / "found.json", {"game": game, "tracks": list(tracks), "moments": moments})

        def tick(done, of):
            keep()
            report((0.3 + 0.35 * done / of) * share, f"Watching the game ({done}/{of})")
        report(0.3 * share, "Listening to what is said")
        moments = heard(folder / rec["file"], moments, rec, folder / "listen")
        keep()
        look(folder / rec["file"], moments, game, rec, cfg, tick)
        report(0.67 * share, "Best parts")
        parts, how, looked = parts_of(folder / rec["file"], moments, length, rec, game, cfg, boxes,
                                      lambda done, of: report(0.68 * share, f"Best parts ({done}/{of})"), 0.5 if character == "none" else FREE[side])
        best = sorted(moments, key=_rank, reverse=True) if how == "ai" else moments
        plan = {"choices": choices, "parts": parts, "how": how, "looked": looked, "best": [{"at": m["at"]} for m in best]}
        S.write_json(work / "parts.json", plan)
    parts = plan["parts"]
    print("  parts: " + ", ".join(f"{p['start']:.0f}-{p['end']:.0f} s" for p in parts))
    made = kept("made.json") if out.exists() else {}
    if not made or any(i["kind"] == "missing" for i in made["issues"]):        # (what is ready is used again, up to where it failed)
        report(0.7 * share, "Cutting")
        sounds, extra = {"sound": "off" if rec["silent"] else sound, "tracks": tracks, "work": work}, []
        if character == "none":
            cut(folder / rec["file"], parts, out, rec, boxes, **sounds)
        else:
            plain, hint = work / "game.mp4", rec.get("hint")
            if not _usable(plain, parts):                # (encoded once more with the character: nothing is lost that can be seen)
                cut(folder / rec["file"], parts, plain, rec, boxes, **sounds, lo=0.7 * share, hi=share, crf=14)
            hint = hint["text"] if isinstance(hint, dict) and hint.get("key") == key else ""        # (another video's hint isn't this one's)
            extra = hosted(plain, parts, out, work, choices, kept, hint, rec["silent"], cfg)
        made = {"choices": choices, "issues": extra}
        S.write_json(work / "made.json", made)
    S.write_json(note, {**rec, "videos": [*(v for v in rec["videos"] if v != key), key]})      # (made again after a break: once)
    title = f"{game}: best moments" if game else f"Gameplay, {time.localtime().tm_mday} {time.strftime('%B')}"
    issues = [] if plan["how"] == "ai" else [{"level": "info", "kind": "picked", "what": "The best parts were picked by sound and movement only."}]
    if where != "yours" or not plan["looked"]:      # ready places are partly guesses, and names over heads are never covered
        issues.append({"level": "warn", "kind": "names", "what": NAMES})
    finish(key, title, parts, plan["best"], made["issues"] + issues, root)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="A recording of a game becomes a vertical video")
    m = ap.add_subparsers(required=True).add_parser("make")
    m.add_argument("id")
    m.add_argument("--key", required=True)
    m.add_argument("--game", default="")
    m.add_argument("--length", choices=LENGTHS, default="30-60")
    m.add_argument("--sound", choices=("on", "quiet", "off"), default="on")
    m.add_argument("--tracks", default="0")
    m.add_argument("--character", default="none")           # (a job saved before there was one makes the video it would have made)
    m.add_argument("--mode", choices=("player", "teasing"), default="player")
    m.add_argument("--side", choices=("right", "left"), default="right")
    m.add_argument("--size", choices=("normal", "small"), default="normal")
    a = ap.parse_args(argv)
    make(a.id, a.key, a.game, a.length, a.sound, [int(t) for t in a.tracks.split(",") if t],
         character=a.character, mode=a.mode, side=a.side, size=a.size)
    print(f"VIDEO={a.key}")


if __name__ == "__main__":
    main()
