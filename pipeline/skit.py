"""
Skits: a short joke story told in pictures by two characters, or by one alone (a solo), becomes a finished video.

    python pipeline/skit.py make --key skit_<name>_<stamp> --shape cake_heist [--with <character id>] [--stills]
    python pipeline/skit.py make --key skit_<stamp> [--stills]
    python pipeline/skit.py write --key skit_<stamp>

The first makes a story that is built in (skit_beats.SHAPES). The others are the Skits page's: skits/<key>.json holds the idea, the
characters and, once it's written, the story (skit_story.STORY); `make` writes it first when it isn't there, `write` does only that.
A story is never written a second time. The same key never runs twice at once.
A story with one id in "characters" is a solo; its writer is skit_solo.

The steps: characters -> their voices -> the clock (skit_beats) -> three Blenders side by side (skit_film) -> the sound (skit_sound) ->
the video. The main character is the active one, --with is the other. The same --key again goes on where it was stopped; pictures of
other lines, characters or picture code are thrown away first. --stills: only three pictures of every gag, on one sheet, no video.

The idea and the lines are personal: they stay in the files. What is printed, traced or said when something fails has only numbers and
kinds of them (the title may be seen); the page shows more, from the check file.

Needs tools/voice-venv, Blender and ffmpeg. Whatever is missing is said in a plain message before anything slow starts.
It writes build/<key>/ (all the work), build/skit_people/ (the characters for Blender), skits/<key>.json (the story, title and lines)
and, only when everything is finished, output/<key>.mp4 with its _cover.jpg, _shots.png, _check.json and name in labels.json.
"""
import argparse
import array
import contextlib
import hashlib
import io
import itertools
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import textwrap
import time
import traceback
import unicodedata
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import awake  # noqa: E402
import closet  # noqa: E402
import model3d  # noqa: E402
import outfit_pick  # noqa: E402
import persona  # noqa: E402
import run_episode as R  # noqa: E402
import settings as S  # noqa: E402
import skit_air  # noqa: E402
import skit_beats as B  # noqa: E402
import skit_story as Y  # noqa: E402
import skit_things  # noqa: E402
from gameplay import QUIET, _put, _why  # noqa: E402
from progress import report  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
HERE = Path(__file__).resolve().parent
# what the pictures depend on: every skit file but those that only write, import or make the sound
PICTURE_FILES = tuple(sorted(f.name for f in HERE.glob("skit_*.py") if f.name not in ("skit_writer.py", "skit_solo.py", "skit_air.py", "skit_import.py", "skit_sound.py")))
COLOURS = {"a": "#d2a8ff", "b": "#ff8fd0"}
TAIL = .14                  # seconds left after a line; the sound's check needs them
QUIET_VOICE = .018          # so much of a line's loudest moment and less is quiet (-35 dB)
PAUSE, CLICK = .07, .1      # seconds: a shorter quiet is part of a word, a shorter sound is no voice
BLENDERS = 3
PATIENCE = 5                # seconds to wait for a video that is open somewhere
STUCK = 600                 # so many seconds without a new picture = Blender hangs
STILLS = ".1,.5,.9"         # where in a gag its three pictures are
CLEAR = 9                   # dB a voice must stand above the rest
TITLE_WIDE = 204            # of the picture's 216 pixels may the cover's title take
LIMITER = "alimiter=limit=.84:attack=4:release=250:level=0:asc=1"      # slow: it doesn't pump
REMEMBERED = 30             # so many of the newest skits aren't told again
JUMP, SMALL = 4, 1          # a jump: so many times the usual change between two pictures, and at least this much (of 255)
TEXT = {"text": True, "encoding": "utf-8", "errors": "replace"}
NO_AI = "No AI can write a story right now. Start Ollama on this PC, or look at Settings -> AI -> AI models."


# ---- who plays
def voice_of(profile, cfg):
    """The character's voice over the global one: her pitch is only in the global one."""
    return S.layered_voice(cfg["voice"], profile["voice"])


def vrm_of(profile):
    vrm = Path(profile["model"]).with_suffix(".vrm")
    if not vrm.is_file():
        sys.exit(f"{profile['name']} can't play in a skit: there is no VRM file beside the model ({vrm.name}). Import the character "
                 "again from its .vrm on the Characters page.")
    return vrm


def player(id, cfg, outfits=None):
    """The character's profile (outfits {id: outfit id}: what they wear, else what is usual), after everything about it that would stop the job later was looked at (also for the page)."""
    if id not in S.character_ids():             # (resolve_character would give a stand-in)
        sys.exit(f"There is no character called '{id}'. There are: {', '.join(S.character_ids()) or 'none'}.")
    p = R.resolve_character({"character": id, "outfits": outfits}, cfg)
    if p["model"] == "placeholder":
        sys.exit(f"{p['name']} can't play in a skit: this character has no model. Import one on the Characters page.")
    vrm_of(p)
    engine = voice_of(p, cfg).get("engine")
    if engine in R.BATCHED and not R.BATCHED[engine][0]().exists():     # (tts would take the online Edge voice)
        sys.exit(f"The voice of {p['name']} isn't installed on this PC ({R.BATCHED[engine][2]}). See README 'Voice'.")
    return p


def tools():
    """Stops when a program is missing that every skit needs."""
    if not R.VOICE_PY.exists():
        sys.exit("A skit needs the studio's voice maker (tools/voice-venv), and it isn't installed here. See README 'Voice'.")
    for args in (("blender", "BLENDER", R.BLENDER_DEFAULT), ("ffmpeg", "FFMPEG"), ("ffprobe", "FFPROBE")):
        R.tool(*args)


def players(ids, cfg, outfits=None):
    """Who plays: two different ones, or one alone."""
    if len(ids) not in (1, 2) or len(set(ids)) < len(ids):
        sys.exit(f"A skit needs two characters: pick another one than '{ids[0]}' as the second.")
    people = [player(id, cfg, outfits) for id in ids]
    tools()
    return people


def fetch(profile, root=ROOT):
    """The character as a .blend for skit_people, made from its .vrm once, and again when that file changes. Another outfit is another .vrm,
    and its path is in the name: two never share one.
    shortcut: nothing is ever cleaned there, about 11 MB an outfit, when it grows over some GB."""
    vrm = vrm_of(profile)
    if closet.bare(vrm):                        # (closet.dress never lets one through; this is what is drawn, so it's asked once more)
        sys.exit(f"{profile['name']} has nothing on that works, so this skit isn't made.")
    st, folder = vrm.stat(), Path(root) / "build" / "skit_people"
    blend = folder / f"{profile['id']}-{st.st_size}-{time.strftime('%Y%m%d%H%M%S', time.localtime(st.st_mtime))}-{hashlib.sha1(str(vrm).encode()).hexdigest()[:8]}.blend"
    if blend.exists():
        return blend
    folder.mkdir(parents=True, exist_ok=True)
    part = folder / f"{blend.stem}.{os.getpid()}.part.blend"
    try:
        r = awake.run([R.tool("blender", "BLENDER", R.BLENDER_DEFAULT), "-b", "--factory-startup", "--python-exit-code", "1", "-P",
                       str(HERE / "skit_import.py"), "--", str(vrm), str(part)], timeout=600, **TEXT, **QUIET)
        if r.returncode or not part.exists():
            sys.exit(f"Blender couldn't open {profile['name']} ({vrm.name}):\n{last(r.stdout + r.stderr)}")
        os.replace(part, blend)
    finally:
        part.unlink(missing_ok=True)
    return blend


def last(text):
    """The last things a program said, without the code lines of an error and Blender's goodbyes."""
    lines = [x.rstrip() for x in text.splitlines() if x.strip() and not re.search(r"^\s|^Blender|^Location:|Not freed|script failed", x)]
    return "\n".join(lines[-3:]) or "(it stopped without a message)"


def kind(text):
    """What failed in a program's output, by name: the rest of it may repeat the story."""
    if gag := re.search(r"the gag '(\w+)' failed: (\w+)", text):
        return f"{gag[2]} in the scene {gag[1]}"
    found = re.findall(r"^\s*(?:[\w.]+\.)?(\w+(?:Error|Exception|Exit)|EXCEPTION_\w+)\b", text, re.M)
    return found[-1] if found else "it gave no reason"


# ---- the story
def finder():
    """(find for `mend`, {name: definition} of everything it found)"""
    found = {}

    def find(name, looks=""):
        if name not in found:
            found[name] = skit_things.find(name, looks)
        return found[name]
    return find, found


def mended(story, find):
    """The story as it can be filmed; what isn't the story's (who asked for it, its lines for posting) stays beside it."""
    good, notes = Y.mend(story, story["characters"], find)
    if notes:
        print(f"  (story: {len(notes)} things were mended)")
    return {**story, **good, "seed": abs(good["seed"])}         # (the sound takes no negative one)


def solo(story):
    """One character plays alone."""
    return len(story.get("characters") or []) == 1


def told(root, key):
    """The newest other stories, the newest last (skit_writer looks at their order). A solo knows only solos, two know only those of two."""
    files = sorted((f for f in (root / "skits").glob("skit_*.json") if f.stem != key), key=lambda f: -f.stat().st_mtime)
    kind = solo(S.read_json(root / "skits" / f"{key}.json", {}))
    same = itertools.islice((x for x in (S.read_json(f, {}) for f in files) if solo(x) == kind), REMEMBERED)
    return [x for x in reversed(list(same)) if x.get("scenes")]


def described(people, story):
    """Who plays, for the writer; two with what they were to each other when the skit was started (a story from before that has no "relation")."""
    sheets = [S.load_character(p["id"]).get("sheet") or {} for p in people]
    words, kiss = story.get("relation") or "", story.get("couple") is True
    pair = len(people) == 2 and "relation" in story and bool(words or kiss)                    # then only their own words say whether they are related
    others = [[(people[1]["name"], words, kiss)] if pair else [], []]     # (said once)
    return [{"name": p["name"], "about": persona.note({**p, "sheet": sheet}, who),
             "related": persona.related(words) if pair else persona.names_kin(f"{p.get('about') or ''} {sheet.get('being') or ''}")}
            for p, sheet, who in zip(people, sheets, others)]


def write_story(key, root=ROOT):
    """The story in skits/<key>.json, written by the AI when it isn't there yet. The idea and the lines are only in that file."""
    import llm
    import skit_writer
    root = Path(root).resolve()
    file = root / "skits" / f"{key}.json"
    story = S.read_json(file, {}, must=True)
    if story.get("scenes"):
        return story
    if not story.get("characters") or story.get("shape"):
        sys.exit("There is no story for this skit any more. Make a new one on the Skits page.")
    cfg = S.load_settings()
    people = players(story["characters"], cfg)
    if not solo(story) and not llm.writer_up():             # (a solo is written by hand: without an AI chance chooses)
        sys.exit(NO_AI)
    report(.01, "Writing the story")
    find, _ = finder()
    with llm.unkept(), contextlib.redirect_stdout(io.StringIO()):               # (what is said about an answer may repeat it)
        before = told(root, key)
        if solo(story):
            import skit_solo
            written = skit_solo.write(story["idea"], people[0]["name"], before, find, lambda *_: None)
        else:
            written = skit_writer.write(story["idea"], described(people, story), before, find, lambda *_: None,
                                        couple=story.get("couple") is True, texts=story.get("texts") is True, end=story.get("touch") or "")
    # (titles are in the logs: the idea never becomes one, as it was typed or cleaned)
    title = "" if not solo(story) and Y._label(story["idea"], 300).casefold().startswith(written["title"].casefold()) else written["title"]
    story = {**mended({**written, "title": title, "idea": "", "seed": story["seed"], "characters": story["characters"]}, find),
             "idea": story["idea"], "read": bool(story.get("read")), **{k: story[k] for k in ("relation", "auto") if k in story}}
    S.write_json(file, story)
    model3d.free_card(cfg.get("ollama"))
    return story


def thrown_out(key, story, root=ROOT):
    """A weak story that auto-make asked for ("auto") isn't filmed: nobody read it. It goes to skits/.trash. -> was it one?"""
    if not story.get("auto") or not (mended(story, finder()[0]) if solo(story) else story).get("weak"):       # (one written by hand wasn't looked at yet)
        return False
    file, trash = Path(root) / "skits" / f"{key}.json", Path(root) / "skits" / ".trash"
    trash.mkdir(exist_ok=True)
    os.replace(file, trash / f"{key}-{time.strftime('%Y%m%d-%H%M%S')}.json")
    return True


# ---- what they wear
def _wore(story):
    """(settings.glance)"""
    return list(story.get("characters") or []), {**(story.get("unworn") or {}), **(story.get("outfits") or {})}


def outfits_for(key, story, root=ROOT):
    """{character: outfit} of a skit auto-make asked for, out of what was tried on them; kept in its story, so making it again changes nothing.
    Who isn't in it wears what is usual, as everybody does in the user's own skits. Nothing that fails here stops a skit."""
    if not story.get("auto"):
        return {}
    if isinstance(story.get("outfits"), dict):
        return story["outfits"]
    if story.get("shots"):                      # (made before auto-make chose clothes: made again it looks the same)
        return {}
    out = {}
    try:
        files = sorted((f for f in (Path(root) / "skits").glob("skit_*.json") if f.stem != key), key=lambda f: -f.stat().st_mtime)
        before, every = [x for f in files if (x := S.glance(f, _wore))], closet.outfits()
        for id in story["characters"]:
            if closet.is_base(id) and (can := [o for o in every if id in o["tried"] and o["id"] != closet.PLAIN]):
                usual = closet.default_for(id)
                pick = outfit_pick.for_story(story, can, [on.get(id, usual) for who, on in before if id in who],
                                             indoor=lambda place: Y.PLACES[place]["inside"])
                out |= {id: pick} if pick else {}
    except Exception as exc:
        print(f"  (no clothes were picked, they wear what is usual: {type(exc).__name__})")
    return out


# ---- what they say
class Silent(RuntimeError):
    """A recording without a voice. Its text is for the user."""


def trimmed(wav):
    """Cuts the silence after a line, all but TAIL seconds. The seconds that are left."""
    with wave.open(str(wav), "rb") as f:
        how, a = f.getparams(), array.array("h", f.readframes(f.getnframes()))
    step = how.framerate // 50                      # a mono file, 16 bit: what R.tts makes
    loud = [sum(x * x for x in a[i:i + step]) for i in range(0, len(a), step)]
    if not any(loud):
        raise Silent("there is no sound in this recording, and every new try would use it again. Give this line another seed in "
                           "pipeline/skit_beats.py, or other words when the story is your own")
    heard = max(i for i, x in enumerate(loud) if x > max(loud) * .012 ** 2)
    end = (heard + 1) * step + round(TAIL * how.framerate)
    a = a[:end]
    a.extend([0] * (end - len(a)))
    with wave.open(str(wav), "wb") as f:
        f.setparams(how)
        f.writeframes(a.tobytes())
    return len(a) / how.framerate


def sounds(wav):
    """When the voice begins again after each pause: [(seconds, how long the pause was)], first of all after the quiet at the start."""
    with wave.open(str(wav), "rb") as f:
        step, a = f.getframerate() // 100, array.array("h", f.readframes(f.getnframes()))
    loud = [sum(x * x for x in a[i:i + step]) for i in range(0, len(a), step)]
    parts, end = [], 0                              # [first, last + 1] of each stretch of sound, in 1/100 s
    for i, x in enumerate(loud):
        if x > max(loud) * QUIET_VOICE ** 2:
            if parts and i - parts[-1][1] < PAUSE * 100:
                parts[-1][1] = i + 1
            else:
                parts.append([i, i + 1])
    out = []
    for first, last in parts:
        if last - first >= CLICK * 100:             # (a recording can begin with a click)
            out.append((first / 100, (first - end) / 100))
            end = last
    return out


def speak(shape, people, cfg, work, root):
    """Every line as work/voice/<key>.wav -> {key: seconds}, {key: when its caption pieces begin}, {key: loudness, a number a picture}."""
    folder, cache = work / "voice", root / "build" / "tts_cache"
    folder.mkdir(parents=True, exist_ok=True)
    voices = dict(zip(shape["roles"], (voice_of(p, cfg) for p in people)))
    lines = {k: (x["say"], {**voices[k[0]], "seed": x["seed"]}) for k, x in shape["lines"].items()}
    seconds, at, loud, which, heard = {}, {}, {}, "the lines", io.StringIO()
    try:
        with contextlib.redirect_stdout(heard):                         # the engines print the lines: not into the job's log
            R.prefetch_local(list(lines.values()), cache)
        for n, (key, (said, voice)) in enumerate(lines.items(), 1):
            wav, which = folder / f"{key}.wav", f"line {n} of {len(lines)}"
            with contextlib.redirect_stdout(heard):
                R.tts(said, wav, voice, "ffmpeg", cache, trace=False)
            seconds[key] = trimmed(wav)
            at[key] = B.pieces_at(shape["lines"][key]["show"], R.word_starts(said, wav, seconds[key]), seconds[key], sounds(wav))
            loud[key] = [x / 100 for x in R.mouth_track(wav)]
    except (SystemExit, Exception) as exc:                              # (the voice code leaves with SystemExit, in the studio's own words)
        why = f"{exc} ({kind(heard.getvalue())})" if isinstance(exc, SystemExit) else f"{exc} ({type(exc).__name__})" if isinstance(exc, Silent) else type(exc).__name__
        sys.exit(f"The voice couldn't say {which}: {why}")
    return seconds, at, loud


# ---- the pictures
def film_command(blender, work, part, of, stills):
    return [blender, "-b", "--factory-startup", "--python-exit-code", "1", "-P", str(HERE / "skit_film.py"), "--", str(work), str(part), str(of),
            *(["--stills", stills] if stills else [])]


def fresh(work, film):
    """Writes film.json. Pictures of another film, or made by other code, go: no old one stays in the new video."""
    data = json.dumps(film, indent=1).encode()
    key = hashlib.sha256(data + b"".join((HERE / f).read_bytes() for f in PICTURE_FILES)).hexdigest()
    mark, frames = work / "film.key", work / "frames"
    if frames.exists() and not (mark.exists() and mark.read_text() == key):
        print("  (something changed: all pictures are made again)")
        shutil.rmtree(frames)
    (work / "film.json").write_bytes(data)
    mark.write_text(key)


def render(work, count, stills="", kept=last):
    """kept: what may be said of a Blender's output when it fails. Three Blenders make the pictures that aren't there yet. One fails or hangs, or the job is stopped: all stop."""
    frames = work / "frames"

    def there():
        return sum(1 for _ in frames.glob("*.png"))
    if there() == count and not stills:
        return
    blender = R.tool("blender", "BLENDER", R.BLENDER_DEFAULT)
    logs, running, seen, since = [work / f"blender_{k}.log" for k in range(BLENDERS)], [], -1, awake.clock()
    try:
        for k, log in enumerate(logs):
            with log.open("wb") as fh:              # no NO_WINDOW: in this job's console they stop with it when its window is closed
                running.append(subprocess.Popen(film_command(blender, work, k, BLENDERS, stills), stdin=subprocess.DEVNULL, stdout=fh,
                                                stderr=subprocess.STDOUT))
        while True:
            codes, done = [p.poll() for p in running], there()
            for log, code in zip(logs, codes):
                if code:
                    sys.exit(f"Blender stopped while it made the pictures:\n{kept(log.read_text(encoding='utf-8', errors='replace'))}\n"
                             f"The whole log: {log}")
            if done != seen:
                seen, since = done, awake.clock()
                report(.12 + .72 * done / count, f"Rendering frames ({done}/{count})")
            if None not in codes:
                break
            if awake.clock() - since > STUCK:
                sys.exit(f"Blender made no new picture for {STUCK // 60} minutes, so it was stopped. Start the same command again to go on.")
            time.sleep(.3)
    finally:
        for p in running:
            p.kill()
            p.wait()
    if there() < count and not stills:
        sys.exit(f"Blender made only {there()} of {count} pictures. The logs: {work}")


# ---- the sound
def sound(work):
    """work/sound.json -> work/mix.wav; what its check says about every line."""
    check = work / "sound_check.json"
    check.unlink(missing_ok=True)
    r = awake.run([str(R.VOICE_PY), str(HERE / "skit_sound.py"), str(work)], timeout=900, env={**os.environ, "PYTHONIOENCODING": "utf-8"},
                  **TEXT, **QUIET)
    if r.returncode or not check.exists():
        sys.exit(f"The sound couldn't be made:\n{last(r.stdout + r.stderr)}")
    return json.loads(check.read_text(encoding="utf-8"))["lines"]


# ---- the video
def ffmpeg(work, *args, timeout=600):
    """Runs in the work folder: ffmpeg's subtitle filter can't read every Windows path. Everything it said."""
    r = awake.run(["ffmpeg", "-y", "-nostdin", "-hide_banner", *map(str, args)], timeout=timeout, cwd=work, **TEXT, **QUIET)
    if r.returncode:
        raise RuntimeError(f"ffmpeg: {_why(re.sub(r'(?m)^.*Parsed_ass.*$', '', r.stderr))}")       # (the subtitle filter may repeat a line)
    return r.stdout + r.stderr


def encode(work, count):
    """Pictures, captions and sound -> work/video.mp4, the sound at -14 LUFS by one fixed gain."""
    gain = 0.0
    for _ in range(4):                              # (the limiter takes some of it back)
        lufs = R.measure_lufs(["ffmpeg", "-nostdin", "-i", "mix.wav"], [], f"[0:a]volume={gain:.2f}dB,{LIMITER}", "ffmpeg", work)
        if lufs is None:
            raise RuntimeError("the loudness of the sound can't be measured")
        gain += -14 - lufs
    command = [
        "ffmpeg", "-y", "-nostdin", "-loglevel", "error", "-framerate", str(B.FPS), "-start_number", "0", "-i", "frames/%04d.png", "-i", "mix.wav",
        "-map", "0:v", "-map", "1:a", "-vf", "format=rgb24,ass=captions.ass,scale=1080:1920:flags=neighbor,format=yuv420p",
        "-frames:v", str(count), "-c:v", "libx264", "-crf", "17", "-preset", "medium", "-af", f"volume={gain:.2f}dB,{LIMITER}",
        "-ar", "48000", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "video.mp4"]
    try:
        R.encode_with_progress(command, work, count / B.FPS, .87, .96)
    except subprocess.CalledProcessError:
        raise RuntimeError(f"ffmpeg couldn't make the video file. The reason stands at the end of {work / 'encode.log'}") from None
    return work / "video.mp4"


def wide(row):
    """How wide a row of Arial Black is, in times its size, about."""
    return .7 * sum(.38 if c in " .,:;!'|()-ijlIftr" else 1 if c in "mwMW@%&" or unicodedata.east_asian_width(c) in "WF" else .82 if not c.islower() else .69 for c in row)


def title_rows(title):
    """(the title in at most three rows, the size of its letters): as large as it fits between the sides. A short one has rows of 12 letters."""
    def size(rows):
        return min([24, *(int((TITLE_WIDE - len(row)) / wide(row)) for row in rows)])        # (a pixel between the letters)
    title = B._plain(title)
    cut = any(len(w) > 20 for w in title.split())
    ways = [textwrap.wrap(title, n, break_long_words=cut) for n in range(12, max(len(title), 12) + 1)]
    rows = max((rows for rows in ways if len(rows) <= 3), key=size)
    return rows, size(rows)


def title_at(rows, size, head):
    """The middle of each row: at the top when they end above the highest head (its row in the picture; None = not known), else low. Instagram's
    grid shows the rows 48 to 336."""
    step = round(size * 28 / 24)
    if head is None or 58 + step * (len(rows) - 1) + size / 2 > head:
        return [round(330 - size / 2) - step * i for i in reversed(range(len(rows)))]
    return [58 + step * i for i in range(len(rows))]


def cover_text(title, watermark, head):
    """The subtitle file with the title over the cover."""
    lines, size = title_rows(title)
    rows = [f"Dialogue: 0,0:00:00.00,0:00:09.00,C,,0,0,0,,{{\\an5\\pos(108,{y})}}{row}\n" for y, row in zip(title_at(lines, size, head), lines)]
    mark = f"Dialogue: 2,0:00:00.00,0:00:09.00,Mark,,0,0,0,,{B._plain(watermark)}\n" if watermark else ""
    return B.HEAD.replace("Style: C,Arial Black,19", f"Style: C,Arial Black,{size}") + "".join(rows) + mark


def cover(work, frame, title, watermark, head):
    (work / "cover.ass").write_text(cover_text(title, watermark, head), encoding="utf-8")
    ffmpeg(work, "-i", f"frames/{frame:04d}.png", "-vf", "eq=gamma=1.25:saturation=1.15,format=rgb24,ass=cover.ass,scale=1080:1920:flags=neighbor",
           "-frames:v", 1, "-q:v", 2, "cover.jpg")
    return work / "cover.jpg"


def sheet(work, video, seconds):
    """15 moments of the finished video."""
    ffmpeg(work, "-i", video, "-vf", f"fps=15/{seconds},scale=216:384:flags=neighbor,tile=5x3:padding=6:color=white", "-frames:v", 1, "shots.png")
    return work / "shots.png"


def stills_sheet(work, shots):
    """The pictures skit_film picks for --stills (a full run may have made all of them), with their captions, three gags a row -> work/stills.png."""
    numbers = [round(s["start"] * B.FPS) + int((round(s["dur"] * B.FPS) - 1) * float(x)) for s in shots for x in STILLS.split(",")]
    (work / "stills.txt").write_text("".join(f"file 'frames/{a:04d}.png'\nduration {(b - a) / B.FPS:.4f}\n"
                                             for a, b in zip(numbers, [*numbers[1:], numbers[-1] + 1])), encoding="utf-8")
    ffmpeg(work, "-f", "concat", "-i", "stills.txt", "-vf", f"setpts=PTS+{numbers[0] / B.FPS}/TB,format=rgb24,ass=captions.ass,"
           f"tile=9x{-(-len(numbers) // 9)}:padding=6:color=white", "-fps_mode", "passthrough", "-frames:v", 1, "stills.png")
    return work / "stills.png"


# ---- the check
def levels(video):
    """Loudness (LUFS), true peak (dBFS), length of the picture and of the sound (seconds) of the finished file."""
    said = ffmpeg(video.parent, "-i", video.name, "-map", "0:a", "-af", "ebur128=peak=true", "-f", "null", "-")
    r = awake.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,duration", "-of", "json", str(video)], timeout=60, **TEXT, **QUIET)
    long = {s["codec_type"]: float(s["duration"]) for s in json.loads(r.stdout)["streams"]}
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", said)[-1]), float(re.findall(r"Peak:\s+(-?[\d.]+) dBFS", said)[-1]), long["video"], long["audio"]


def moves(work):
    """How much changes from each picture to the next, 0 to 255."""
    said = ffmpeg(work, "-v", "error", "-framerate", B.FPS, "-start_number", 0, "-i", "frames/%04d.png", "-vf",
                  "format=gray,tblend=all_mode=difference,signalstats,metadata=print:key=lavfi.signalstats.YAVG:file=-", "-f", "null", "-")
    return [float(x) for x in re.findall(r"YAVG=([\d.]+)", said)]


def cuts(shot, at):
    """The seconds in a shot where its picture changes at once on purpose."""
    if "scene" in shot:
        return Y.scene_cuts(shot, at) + [c["t"] for c in Y.scene_cues(shot, at) if c["sound"] == "s_pop"]
    if shot["id"] == "laser":
        return list(B.LASER_CUTS)
    return [c["t"] for c in B.cues(shot, at) if c["sound"] in ("target_1", "click_high")]


def jumps(moves, shots, at):
    """The pictures where something snaps: JUMP times more changes there than usual in its gag AND than just before and after it (a quick
    move swells and fades). Also a single wrong picture, there and back. Cuts don't count."""
    out = []
    for shot in shots:
        first, count = round(shot["start"] * B.FPS), round(shot["dur"] * B.FPS)
        own = moves[first:first + count - 1]        # own[i] = from the gag's picture i to i + 1
        usual, planned = statistics.median(own), cuts(shot, at)
        for i in range(len(own)):
            if any(abs((i + 1) / B.FPS - t) < 2.5 / B.FPS for t in planned):
                continue
            for long in (1, 2):
                here, around = own[i:i + long], own[max(0, i - 1):i] + own[i + long:i + long + 1]
                if len(here) == long and min(here) > max(SMALL, JUMP * max(usual, *around)) and max(here) < 1.5 * min(here):
                    out.append(first + i + 1)
    return out


def look(work, video, shots, shape, at, lines):
    """The issues for _check.json."""
    out = []

    def issue(kind, what):
        out.append({"level": "warn", "kind": kind, "what": what, "shots": []})
    for x in lines:
        said = shape["lines"][x["key"]]["say"]
        if not x["whole"]:
            issue("voice", f"“{said}” isn't whole in the finished sound.")
        elif x["above_db"] < CLEAR:
            issue("voice", f"“{said}” is hard to hear: only {x['above_db']:.0f} dB louder than everything else.")
    lufs, peak, pictures, heard = levels(video)
    print(f"  loudness {lufs} LUFS, peak {peak} dB, picture {pictures} s, sound {heard} s")
    if abs(lufs + 14) > .5 or peak > -1:
        issue("loudness", f"The loudness is off: {lufs} LUFS (should be -14), peak {peak} dB (should be under -1).")
    if abs(pictures - heard) > .5 / B.FPS:
        issue("length", f"Picture and sound aren't equally long: {pictures:.2f} and {heard:.2f} seconds.")
    for n in jumps(moves(work), shots, at):
        issue("jump", f"The picture jumps at {n / B.FPS:.1f} seconds. Look there.")
    return out


# ---- all of it
def replace_video(video, out, key):
    """video -> output/<key>.mp4. One made before goes to previous/ with its sheet and cover, as the server does it."""
    final = out / f"{key}.mp4"
    if final.exists():
        old, stamp, until = out / "previous", time.strftime("%Y%m%d-%H%M%S"), awake.clock() + PATIENCE
        old.mkdir(exist_ok=True)
        while True:                                 # moved, not copied: while it's open nothing changes and no copies pile up
            try:
                os.replace(final, old / f"{key}-{stamp}.mp4")
                break
            except PermissionError:
                if awake.clock() > until:
                    sys.exit("The new video is ready, but the one before it is still open somewhere, maybe it's playing in the browser. "
                             "Close it and start the same command again: the voices and pictures are kept.")
                time.sleep(.2)
        for end in ("_shots.png", "_cover.jpg"):
            if (out / f"{key}{end}").exists():
                shutil.copy2(out / f"{key}{end}", old / f"{key}{end[:-4]}-{stamp}{end[-4:]}")
    _put(video, final)
    return final


def finish(key, about, shape, people, count, video, pictures, issues, root):
    """The video to its place, then its story (`about`) and what the Videos page and posting want beside it: nothing that fails there stops it."""
    out = root / "output"
    final = replace_video(video, out, key)

    def lines():
        S.write_json(root / "skits" / f"{key}.json", {
            **about, "shots": [{"line": shape["lines"][k]["say"], "speaker": people[shape["roles"].index(k[0])]["name"]}
                      for g in shape["gags"] for k, _ in g["lines"]]})

    def length():
        S.write_json(root / "build" / key / "timing.json", {"total_frames": count, "fps": B.FPS})

    def check():
        S.write_json(out / f"{key}_check.json", {"issues": issues})

    def cover():
        _put(pictures["_cover.jpg"], out / f"{key}_cover.jpg")

    def sheet():
        _put(pictures["_shots.png"], out / f"{key}_shots.png")

    def name():
        with S.locked(out / "labels.json"):         # (the server writes it too)
            labels, title, n = S.read_json(out / "labels.json", {}, must=True), shape["name"], 2
            if key not in labels:
                while title in labels.values():
                    title, n = f"{shape['name']} ({n})", n + 1
                S.write_json(out / "labels.json", {**labels, key: title})
    for do in (lines, length, check, cover, sheet, name):
        try:
            do()
        except Exception as exc:
            print(f"  (the video is fine, but its {do.__name__} couldn't be saved: {exc})")
    return final


def make(key, shape=None, other=None, root=ROOT, stills=False, story=None):
    """The whole video -> output/<key>.mp4 (with stills: only build/<key>/stills.png). A built-in shape with `other` beside the main
    character, or a story (write_story's), which brings its own two, or its one."""
    named(key)
    if not story and shape not in B.SHAPES:
        sys.exit(f"There is no story called '{shape}'. There are: {', '.join(B.SHAPES)}.")
    root, cfg = Path(root).resolve(), S.load_settings()
    found, outfits = {}, {}
    if story:
        find, found = finder()
        story = mended(story, find)
        if solo(story) and not any(s["lines"] for s in story["scenes"]):
            sys.exit("Nobody says anything in this story. Write at least one line, then start it again.")
        outfits = outfits_for(key, story, root)

    def keep(worn):                             # (before anything slow)
        if story and story.get("auto") and story.get("outfits") != worn:
            if failed := {id: o for id, o in outfits.items() if id not in worn}:
                story["unworn"] = failed        # its turn is over all the same, or every next skit would try it again
            story["outfits"] = worn
            S.write_json(root / "skits" / f"{key}.json", story)
    keep(outfits)
    people = players(story["characters"] if story else [cfg["active_character"], other], cfg, outfits)
    keep({p["id"]: p["outfit"] for p in people if p["id"] in outfits and p.get("dressed")})      # one that can't be worn isn't claimed
    names = dict(zip("ab", (p["name"] for p in people)))
    work = root / "build" / key
    work.mkdir(parents=True, exist_ok=True)
    play = B.filled(Y.shape_of(story) if story else B.SHAPES[shape], names)
    model3d.free_card(cfg.get("ollama"))        # the voices and the pictures need its room
    report(.01, "Getting the characters")
    blends = [str(fetch(p, root)) for p in people]
    report(.03, "Recording the voices")
    seconds, at, loud = speak(play, people, cfg, work, root)
    if story:
        Y.long_enough(play["gags"], seconds)      # the real voices may be quicker than guessed
    shots = B.clock(play, seconds)
    gag, second = play["cover"]
    frame = next(round((s["start"] + second) * B.FPS) for s in shots if s["id"] == gag)
    film, music = {}, {"turn": None, "song": "sneak"}
    if story:
        for shot, gag in zip(shots, play["gags"]):
            shot["scene"] = gag["scene"]
        film = {"things": {t["name"]: found[t["name"]] for s in story["scenes"] for t in s["things"]}, "seed": story["seed"], "cover": frame}
        music = {"turn": Y.turn_of(shots), "song": story["song"], "seed": story["seed"]}
        if solo(story):
            music.update(turn=None, song=None, places=skit_air.backgrounds(shots))
    else:
        music["turn"] = B.turn(shots)
    total = shots[-1]["start"] + shots[-1]["dur"]
    count, watermark = round(total * B.FPS), cfg["branding"]["watermark"]
    fresh(work, {"shots": shots, "at": at, "people": blends, "place": play["place"], "loud": loud, **film})
    (work / "captions.ass").write_text(B.ass(shots, play, at, seconds, watermark, COLOURS), encoding="utf-8")
    render(work, count, STILLS if stills else "", kind if story else last)
    if stills:
        return stills_sheet(work, shots)

    report(.85, "Making the sound")
    starts = {k: shot["start"] + v[0] for shot in shots for k, v in zip(shot["keys"], shot["v"])}
    S.write_json(work / "sound.json", {
        "seconds": total, **music,
        "cues": [c for c in (Y.story_cues(shots, at) if story else [{**c, "t": round(s["start"] + c["t"], 3)} for s in shots for c in B.cues(s, at)])
                 if "places" not in music or c["sound"] != "amb_rain"],          # (the place has its rain)
        "voices": [[k, str(work / "voice" / f"{k}.wav"), round(t, 3)] for k, t in starts.items()]})
    lines = sound(work)
    report(.87, "Encoding the video")
    video = encode(work, count)
    report(.96, "Checking the video")
    issues = look(work, video, shots, play, at, lines)
    if story and story["weak"]:
        issues.append({"level": "warn", "kind": "story", "what": f"{'This story may be weak' if solo(story) else "The AI wasn't happy with this story"}: {story['why'] or 'no reason given'}", "shots": []})
    head = S.read_json(work / "cover.json", {}).get("head") if story else 384           # (a built-in one has its title at the top)
    pictures = {"_cover.jpg": cover(work, frame, play["name"], watermark, head), "_shots.png": sheet(work, video, total)}
    about = story or {"title": play["name"], "shape": shape, "characters": [p["id"] for p in people]}
    final = finish(key, about, play, people, count, video, pictures, issues, root)
    for i in issues:
        print(f"  ⚠ {i['kind'] + ' (see the check)' if i['kind'] in ('voice', 'story') else i['what']}")
    report(1, "Done")
    return final


def named(key):
    if not re.fullmatch(r"skit_[a-z0-9_]+", key):
        sys.exit(f"'{key}' is no good name for a skit: skit_ and then only small letters, numbers and _.")
    return key


@contextlib.contextmanager
def alone(key, root=ROOT):
    """Two jobs with the same key would write into the same folder. Windows lets go when the job dies."""
    with contextlib.ExitStack() as held:
        try:
            held.enter_context(S.locked(Path(root) / "build" / named(key) / "job"))
        except OSError:
            sys.exit("This skit is being made already. Wait until that is done, or stop it.")
        yield


def main(argv=None):
    ap = argparse.ArgumentParser(description="A short joke story with one or two characters becomes a video")
    sub = ap.add_subparsers(dest="do", required=True)
    m, w = sub.add_parser("make"), sub.add_parser("write", help="only the story, no video")
    for x in (m, w):
        x.add_argument("--key", required=True, help="the video's file name: skit_<name>_<stamp>")
    m.add_argument("--shape", choices=B.SHAPES, help="a built-in story; without it the one in skits/<key>.json")
    m.add_argument("--with", dest="other", default="puppygirl", help="the id of the second character, for a built-in story")
    m.add_argument("--stills", action="store_true", help="only a few pictures of every gag, no video")
    a = ap.parse_args(argv)
    try:
        with alone(a.key):
            story = None if a.do == "make" and a.shape else write_story(a.key)
            if story and a.do == "make" and thrown_out(a.key, story):
                report(1, "Done")
                return print("This story wasn't good enough, so there is no video of it. Auto-make goes on with the next one.")
            if story:
                print(f"TITLE Skit: {story['title']}")           # (web/server.py: the job's name from now on)
            if a.do == "write":
                return report(1, "Done")
            made = make(a.key, a.shape, a.other, stills=a.stills, story=story)
    except KeyboardInterrupt:
        sys.exit("Stopped. The same command goes on from here.")
    except SystemExit as exc:               # in one line: the page shows a job's last one
        sys.exit(" ".join(exc.code.split()) if isinstance(exc.code, str) else exc.code)
    except (OSError, RuntimeError, S.BrokenFile, subprocess.SubprocessError) as exc:
        sys.exit(f"The skit couldn't be made: {' '.join(str(exc).split())} (Start it again: what is done is kept.)")
    except Exception as exc:                # a mistake in the code: Python would print it with the words it stopped at
        at = traceback.extract_tb(exc.__traceback__)[-1]
        sys.exit(f"The skit couldn't be made: {type(exc).__name__} in {Path(at.filename).name}, line {at.lineno}. (Start it again: what is done is kept.)")
    print(f"PICTURES={made}" if a.stills else f"VIDEO={a.key}")


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):
        with contextlib.suppress(AttributeError):
            stream.reconfigure(encoding="utf-8", errors="replace")
    main()
