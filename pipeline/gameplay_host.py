"""
The character in the corner of a gameplay video (docs/superpowers/specs/2026-12-26-gameplay-tab-design.md, "Her on screen").

    speak     her comments (commentary.py) as sound, by a voice on this PC and no other: they tell what was in the footage
    fit       when each of them is said: none over another, none beyond the end
    stage     the episode for Blender: her alone, gestures on her lines, watching the game between them
    perform   its frames, see-through; a render that was stopped goes on where it was
    lay_over  the finished video: her in chunky pixels over the cut, the game quieter while she talks, captions above her ears

`work` is always build/<video>: the frames go to its frames/, where Free up disk space finds them, everything else to its her/.
"""
import contextlib
import io
import itertools
import json
import math
import os
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import awake  # noqa: E402
import gameplay as G  # noqa: E402
import run_episode as R  # noqa: E402
import settings as S  # noqa: E402

FPS = 30
OFFLINE = ("local", "kokoro", "windows")        # edge and elevenlabs are online services
WINDOWS = {"engine": "windows", "shift": 1.25}  # the one every PC has, pitched as run_episode does it
START, FIRST_BY = 0.25, 2.0                     # the first line starts between these seconds, if its moment is that early
END_LEAST, END_MOST = 0.3, 1.0                  # so long before the video's end the last line is over
APART = 0.8                                     # seconds between two lines
EARLY, LATE = 1.0, 2.0                          # a line may move this far from its moment (much earlier = it isn't shown yet)
LEAD, TAIL = 0.25, 0.35                         # her gesture starts before the line and she still looks at the viewer after it
SHORT = round(0.6 * FPS)                        # a shorter quiet gap isn't one: her eyes would twitch to the game and back
BRIEF = round(1.5 * FPS)                        # a gap shorter than this: she just stands
LONG = 4 * FPS                                  # a longer one is cut into several poses
GLANCE = 0.4                                    # radians her head turns to the game
QUIET = ("idle", "hands_on_hips", "idle", "groove", "idle", "impatient")     # held poses, hands off her face
# look C, the user's choice: 1000 x 900 of her picture from this row on, as 210 x 189 pixels, each this many of the video's
TOP, CUT_W, CUT_H = 140, 210, 189
SIZES = {"normal": 5, "small": 4}
OUTSIDE = 240 / 1050                            # this share of her picture (it's empty there) is beyond the video's side
# the game under her voice: about 12 dB down however loud she is (mix leaves that much of it), back in half a second
DUCK = "sidechaincompress=threshold=0.01:ratio=20:attack=20:release=350:mix=0.79"
LIFT = 3.0                                      # dB the whole sound may be raised: a game made quiet on purpose stays quiet
RES = (216, 384)                                # what the captions are laid out in: 5 pixels of the video each
SIDE = 22                                       # free on both sides of them: rows of 860 pixels, clear of the app's buttons
CLEAR, BOX_CLEAR = 15, 55                       # pixels between the captions and her ears; a box is larger as it pops up


def _voice(character):
    """(her voice, or the Windows one when hers would send the lines out or isn't here; what to tell the user about it)"""
    voice = S.layered_voice(S.load_settings()["voice"], character.get("voice"))
    engine = voice.get("engine")
    if engine not in OFFLINE:
        return WINDOWS, "The Windows voice speaks: the character's own voice is an online service, and these lines stay on this PC."
    if engine in R.BATCHED and not R.BATCHED[engine][0]().exists():     # (run_episode would take the online Edge voice)
        return WINDOWS, "The Windows voice speaks: the character's own voice isn't installed on this PC."
    return voice, ""


def _take(line, voice, wav):
    """One line -> wav without silence at its end; its length."""
    R.tts(line, wav, voice, "ffmpeg", R.ROOT / "build" / "tts_cache", trace=False)
    part = wav.with_suffix(".part.wav")
    awake.run(["ffmpeg", "-y", "-nostdin", "-v", "error", "-i", str(wav), "-af",
               "areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse", str(part)], timeout=60).check_returncode()
    os.replace(part, wav)
    seconds = R.wav_seconds(wav)
    if seconds < 0.1:
        raise RuntimeError("the voice engine gave no sound")
    return seconds


def speak(comments, character, work):
    """([{**comment, "wav": path, "seconds": s, "words": [second each word starts, [] = unknown]}], a note for the user or "").
    A line that can't be spoken is left out, none at all is a RuntimeError. character: an id or a profile."""
    voice, note = _voice(R.resolve_character({"character": character}, S.load_settings()))
    her, spoken = Path(work) / "her", []
    her.mkdir(parents=True, exist_ok=True)
    lines, cache = [(c, R.line_voice(voice, {"expression": c["feeling"]})) for c in comments], R.ROOT / "build" / "tts_cache"

    def there(line):
        text, v = R.speakable(line[0]["line"]), line[1]
        key = R._cache_key(text, v)
        return (cache / f"{key}.wav").exists() or R._has_raw(cache / f"{key}.raw", v["engine"])
    try:
        with contextlib.redirect_stdout(io.StringIO()):                 # the engines print the lines: not into the job's log
            R.prefetch_local([(c["line"], v) for c, v in lines], cache)
    except (SystemExit, Exception) as exc:                              # (one by one the model would load for every line)
        lines = list(filter(there, lines))
        print(f"  (the character's own voice failed at {len(comments) - len(lines)} of {len(comments)} lines: {type(exc).__name__})")
        if len(lines) < len(comments) / 2:                              # a word now and then is no commentary
            lines, note = [(c, WINDOWS) for c in comments], "The Windows voice speaks: the character's own voice didn't work."
    for k, (c, v) in enumerate(lines):
        wav = her / f"line_{k:02d}.wav"
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                seconds = _take(c["line"], v, wav)
        except (SystemExit, Exception) as exc:                          # the voice code leaves with SystemExit
            print(f"  (line {k + 1} couldn't be spoken: {type(exc).__name__})")
            continue
        spoken.append({**c, "wav": str(wav), "seconds": seconds, "words": R.word_starts(c["line"], wav, seconds) or []})
    if not spoken:
        raise RuntimeError("none of the lines could be spoken")
    lost = len(comments) - len(spoken)
    if lost:
        are, them = ("is", "it") if lost == 1 else ("are", "them")
        note = f"{note} {lost} of the {len(comments)} lines {are} missing: the voice couldn't say {them}.".strip()
    return spoken, note


def fit(spoken, total):
    """The lines with the second ("at") each is really said: never before "from", when what it talks about is shown (missing =
    EARLY before its moment). What has no room is dropped, the last line only when the video is too short for it and the first."""
    stop = total - END_LEAST

    def soon(c):
        return max(START, c.get("from", c["at"] - EARLY))
    middle = sorted(({**c} for c in spoken if soon(c) + c["seconds"] <= stop), key=lambda c: c["at"])
    if not middle:
        return []
    first = middle.pop(0)
    while middle and soon(first) + first["seconds"] + APART + middle[-1]["seconds"] > stop:
        middle.pop()
    first["at"] = min(max(first["at"], soon(first)), max(FIRST_BY, soon(first)), stop - first["seconds"])
    if not middle:
        return [first]
    last = middle.pop()
    last["at"] = min(max(last["at"], soon(last), total - END_MOST - last["seconds"], first["at"] + first["seconds"] + APART),
                     stop - last["seconds"])
    first["at"] = min(first["at"], last["at"] - APART - first["seconds"])
    out = [first]
    for c in middle:
        soonest = max(soon(c), out[-1]["at"] + out[-1]["seconds"] + APART)
        at = min(max(c["at"], soonest), last["at"] - APART - c["seconds"])
        if soonest <= at <= c["at"] + LATE:
            out.append({**c, "at": at})
    return [*out, last]


def stage(spoken, total, character, side="right"):
    """The episode Blender gets for these lines (of fit). side = where she stands in the video: between lines she looks at the game."""
    end, shots, now = round(total * FPS), [], 0
    glance, poses = GLANCE if side == "right" else -GLANCE, itertools.cycle(QUIET)

    def shot(to, **what):
        nonlocal now
        # (blender_build makes round(duration * FPS) frames of it)
        shots.append({"camera": "waist", "move": "static", "sfx": "", "duration": round((to - now) / FPS, 4), **what})
        now = to

    def quiet(to):
        start, pieces = now, math.ceil((to - now) / LONG)
        for k in range(1, pieces + 1):
            # (half a second of arms going up is a twitch)
            pose = "idle" if to - start < BRIEF else next(p for p in poses if not shots or p != shots[-1]["action"])
            shot(start + (to - start) * k // pieces, action=pose, expression="neutral", glance=glance)

    starts = [max(0, int((c["at"] - LEAD) * FPS)) for c in spoken]
    if not starts or starts[0] >= SHORT:
        quiet(starts[0] if starts else end)
    for c, after in zip(spoken, [*starts[1:], end]):
        done = math.ceil((c["at"] + c["seconds"] + TAIL) * FPS)
        shot(after if after - done < SHORT else done, line=c["line"], expression=c["feeling"], action=c.get("gesture") or "idle",
             lead=round(c["at"] - now / FPS, 4), talk=round(c["seconds"], 3), mouth=R.mouth_track(c["wav"]),
             **({"word_t": c["words"]} if c["words"] else {}))
        if now < after:
            quiet(after)
    # look C, as the user chose it. Nothing that is added after the set is built (cast, weather, pictures...): it wouldn't be hidden
    return {"title": "Her", "overlay": True, "set": "cafe", "start": "center", "music": "", "ambience": "", "simple": True,
            "character": R.resolve_character({"character": character}, S.load_settings()), "co_stars": [], "samples": 4,
            "soft_light": True, "render_res": [1000, 1200], "fps": FPS, "_language": "en", "audio_lead": 0.15, "shots": shots}


def _render(episode, work, lo, hi):
    work = Path(work).resolve()
    her, frames = work / "her", work / "frames"
    her.mkdir(parents=True, exist_ok=True)
    done, begun, key = her / "picture.key", her / "partial.key", R.picture_key(episode)

    def has(file):
        return file.exists() and file.read_text(encoding="utf-8").strip() == key
    if has(done) and R.frames_complete(her, frames):
        R.report(hi, "Reusing the frames of her")
        return frames
    try:
        blender = R.tool("blender", "BLENDER", R.BLENDER_DEFAULT)
    except SystemExit as exc:
        raise RuntimeError(str(exc)) from None
    done.unlink(missing_ok=True)
    resume = has(begun)
    if resume:
        print("🔁 Carrying on with her frames - those already made are kept")
        R._drop_last_frame(frames)                  # it may be half written
    else:
        if frames.exists():
            shutil.rmtree(frames)
        begun.write_text(key, encoding="utf-8")
    ep_json, log = her / "resolved.json", her / "blender.log"
    ep_json.write_text(json.dumps({**episode, "_resume_frames": resume}, indent=2), encoding="utf-8")
    (her / "timing.json").unlink(missing_ok=True)
    with R.FrameWatcher(frames, sum(round(s["duration"] * FPS) for s in episode["shots"]), lo, hi):
        code, said = R.run_blender(blender, ep_json, frames, log)
    if code != 0 or "Traceback" in said or not R.frames_complete(her, frames):
        raise RuntimeError(f"Blender failed - full log: {log}")
    done.write_text(key, encoding="utf-8")
    begun.unlink(missing_ok=True)
    return frames


def perform(episode, work, lo=0.0, hi=1.0):
    """Blender renders `episode` (of stage) -> the folder with f_0001.png...; her/timing.json has where her face is. Frames of the
    same picture are kept, also those of a render that was stopped. lo..hi = its share of the job's progress. Fails with RuntimeError."""
    try:
        return _render(episode, work, lo, hi)
    except OSError as exc:                          # a frame open in another program, a Blender that doesn't start
        raise RuntimeError(f"her frames couldn't be made: {exc}") from None


def _spot(side, size):
    """(x, y, width, height) of her cut-out picture in the video: at the bottom, OUTSIDE of it beyond the side."""
    w, h = CUT_W * SIZES[size], CUT_H * SIZES[size]
    out = round(w * OUTSIDE)
    return 1080 - w + out if side == "right" else -out, 1920 - h, w, h


def placed(box, side="right", size="normal"):
    """A box in shares of her 1000 x 1200 frame (left, top, right, bottom) -> pixels of the video."""
    x, y, w, h = _spot(side, size)
    return [x + w * box[0], y + h * (1200 * box[1] - TOP) / 900, x + w * box[2], y + h * (1200 * box[3] - TOP) / 900]


def _captions(path, spoken, timing, frames, side, size, captions):
    """The lines as captions in the user's style, always above her ears."""
    cap = {**S.load_settings()["captions"], **(captions or {})}
    cap = R.caption_look({**cap, "style": "phrase"} if cap.get("style") in ("build", "desk") else cap)     # (those need her set)
    top = _spot(side, size)[1]                      # nothing of her is above her picture
    ears = min((placed((f[1], f[2], f[4], f[5]), side, size)[1] for s in timing["shots"] for f in (s.get("face") or {}).get("main", ())),
               default=top)
    rows = int((max(top, ears) - (BOX_CLEAR if cap.get("box") else CLEAR)) * RES[1] / 1920)
    cap.update(style="pixel", position=(RES[1] - rows) / RES[1], side=SIDE, hud=False, stickers=False)     # (a style brings its own position)
    starts = [int(c["at"] * FPS) for c in spoken]
    R.write_captions(path, {}, [{"line": c["line"], "talk": c["seconds"], "lead": c["at"] - f / FPS, **({"word_t": c["words"]} if c["words"] else {})}
                                for c, f in zip(spoken, starts)],
                     {"fps": FPS, "total_frames": frames, "shots": [{"f0": a + 1, "n": b - a} for a, b in zip(starts, [*starts[1:], frames])]},
                     RES, cap, {})


def _sound(cut, spoken, seconds, her):
    """The game with her voice over it at -14 LUFS -> a wav of exactly this length. Made before the picture (R.render_mix says why)."""
    whole = f"apad=whole_dur={seconds:.4f},atrim=end={seconds:.4f}"
    cmd = ["ffmpeg", "-y", "-nostdin", "-loglevel", "error", "-i", str(cut)]
    stereo, voices = "aformat=sample_fmts=fltp:sample_rates=48000:channel_layouts=stereo", []
    for k, c in enumerate(spoken, 1):
        cmd += ["-i", str(c["wav"])]
        voices.append(f"[{k}:a]{stereo},adelay={round(c['at'] * 48000)}S:all=1,{whole}[a{k}]")
    said = "".join(f"[a{k}]" for k in range(1, len(spoken) + 1)) + f"amix=inputs={len(spoken)}:normalize=0"
    loud = R.measure_lufs(cmd, voices, said, "ffmpeg", her)
    level = 0.0 if loud is None else max(-20.0, min(20.0, -14.0 - loud))
    chains = [*voices, f"{said},volume={level:.2f}dB,asplit[v][key]", f"[0:a:0]{stereo},{whole}[game]", f"[game][key]{DUCK}[under]"]
    mix, gain = "[v][under]amix=inputs=2:normalize=0", 0.0
    for _ in range(4):                              # (the limiter takes some of it back, as in gameplay.cut)
        lufs = R.measure_lufs(cmd, chains, mix + G.LEVEL.format(gain), "ffmpeg", her)
        gain = max(-20.0, min(LIFT, gain - 14.0 - lufs)) if lufs is not None else gain
    print(f"  loudness: her voice {level:+.1f} dB, all of it {gain:+.1f} dB")
    wav = her / "mix.wav"
    done = awake.run([*cmd, "-filter_complex", ";".join([*chains, f"{mix}{G.LEVEL.format(gain)},{whole}[a]"]), "-map", "[a]",
                      "-c:a", "pcm_s16le", "-ar", "48000", str(wav)], timeout=600, text=True, encoding="utf-8", errors="replace")
    if done.returncode:
        raise RuntimeError(f"couldn't mix her voice with the game: {G._why(done.stderr)}")
    return wav


def lay_over(cut, frames, spoken, out, timing, side="right", size="normal", captions=None, work=None, lo=0.0, hi=1.0):
    """cut (gameplay.cut) + her frames (perform) + her lines (fit) -> the finished video at `out`. timing = her/timing.json;
    side right / left, size normal / small; captions = the settings' ones when None. Anything wrong is a RuntimeError or OSError."""
    cut, frames, out = (Path(p).resolve() for p in (cut, frames, out))
    her = Path(work or frames.parent).resolve() / "her"
    her.mkdir(parents=True, exist_ok=True)
    got = awake.run(["ffprobe", "-v", "error", "-select_streams", "V:0", "-count_packets", "-show_entries", "stream=nb_frames,nb_read_packets,color_space",
                     "-of", "json", str(cut)], timeout=120)
    try:
        video = json.loads(got.stdout)["streams"][0]
        n = int(video["nb_read_packets"])
    except (ValueError, KeyError, IndexError):
        raise RuntimeError("the cut can't be read") from None
    if video.get("nb_frames") != str(n):
        raise RuntimeError("the cut is damaged")
    if not timing.get("shots") or len(list(frames.glob("f_*.png"))) < n:
        raise RuntimeError("some of her frames are missing")
    wav = _sound(cut, spoken, n / FPS, her)
    _captions(her / "captions.ass", spoken, timing, n, side, size, captions)
    x, y, w, h = _spot(side, size)
    # her colours in the cut's own matrix, so the game's pixels aren't converted; a cut that doesn't say is taken for bt709, and says so then
    space = video.get("color_space", "unknown")
    matrix = {"smpte170m": "bt601", "bt470bg": "bt601", "bt2020nc": "bt2020"}.get(space, "bt709")
    game = "[0:V:0]setparams=colorspace=bt709[game];[game]" if space == "unknown" else "[0:V:0]"
    made = her / "laid.mp4"
    cmd = ["ffmpeg", "-y", "-nostdin", "-loglevel", "error", "-i", str(cut), "-framerate", str(FPS), "-start_number", "1",
           "-i", str(frames / "f_%04d.png"), "-i", str(wav), "-filter_complex",
           f"[1:v]crop=1000:900:0:{TOP},scale={CUT_W}:{CUT_H}:flags=neighbor,scale={w}:{h}:flags=neighbor,"
           # (overlay goes by steps of 2 pixels: from an odd row on she stood one too high, so she gets an empty row on top)
           f"pad={w}:{h + y % 2}:0:{y % 2}:black@0,scale=out_color_matrix={matrix}:out_range=tv,format=yuva420p[her];"
           f"{game}[her]overlay={x}:{y - y % 2},subtitles=captions.ass[v]",
           "-map", "[v]", "-map", "2:a", "-frames:v", str(n), "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", str(made)]
    part = out.with_name(out.name + ".part")
    try:
        R.encode_with_progress(cmd, her, n / FPS, lo, hi)
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(made, part)                     # output/ may be on another drive: then this is a copy
        os.replace(part, out)
    except R.subprocess.CalledProcessError:
        log = (her / "encode.log").read_text(encoding="utf-8", errors="replace")
        raise RuntimeError(f"couldn't lay her over the game: {G._why(log.split('FFMPEG:', 1)[-1])}") from None
    finally:
        made.unlink(missing_ok=True)
        wav.unlink(missing_ok=True)
        part.unlink(missing_ok=True)
    return out
