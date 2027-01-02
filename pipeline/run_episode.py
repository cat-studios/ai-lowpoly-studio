"""
Turn an episode JSON into a finished vertical Reel.

    python pipeline/run_episode.py episodes/test_coffee_shop.json

Steps: resolve the character, co-stars, scenes, cutaways and cast -> voice lines (local Chatterbox clone / Edge /
ElevenLabs / Windows, cached) -> shot timing -> Blender render (headless, one pass per scene)
-> N64 post filter + captions + audio mix (ffmpeg) -> output/<name>.mp4 + <name>_shots.png
"""
import argparse
import array
import contextlib
import copy
import hashlib
import io
import json
import math
import os
import random
import re
import shutil
import subprocess
import sys
import time
import wave
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import awake  # noqa: E402
import settings as S  # noqa: E402
from progress import FrameWatcher, report, quiet  # noqa: E402
import sfx as sfxlib  # noqa: E402
import overlays  # noqa: E402
import sentence_text  # noqa: E402
import transitions  # noqa: E402
import blender_void  # noqa: E402  (the Void's walk length; no Blender needed)
import byhand  # noqa: E402
import propwords as PW  # noqa: E402
import visual_plan as VP  # noqa: E402
from sentence_text import TURN_RX, turn_line  # noqa: E402,F401  (found there; used here for the riser)

ROOT = Path(__file__).resolve().parent.parent
BLENDER_DEFAULT = r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe"
AUDIO_LEAD = 0.15   # seconds from shot start until the line starts (mouth uses the same); from settings
TAIL_PAD = 0.6      # seconds of breathing room after a line; from settings
OUT_W, OUT_H = 1080, 1920
FRESH = False       # --fresh-voice: ignore the voice cache


def slug(s):
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_") or "episode"


def tool(name, env_var, default=None):
    path = os.environ.get(env_var) or shutil.which(name) or default
    if not path or not Path(path).exists():
        sys.exit(f"Can't find {name}. Install it or set {env_var}.")
    return path


def wav_seconds(path):
    with wave.open(str(path), "rb") as w:
        return w.getnframes() / float(w.getframerate())


DEFAULT_VOICE = {"engine": "edge", "name": "en-US-AnaNeural", "rate": "+8%", "pitch": "+15Hz"}


def _tts_windows(text, raw, voice):
    """Offline fallback: Windows built-in speech (robotic)."""
    txt = raw.with_suffix(".txt")
    txt.write_text(text, encoding="utf-8")
    q = lambda p: str(p).replace("'", "''")
    ps = (
        "Add-Type -AssemblyName System.Speech;"
        "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer;"
        "try { $s.SelectVoiceByHints([System.Speech.Synthesis.VoiceGender]::Female) } catch {};"
        f"$s.Rate = {int(voice.get('rate', 1)) if str(voice.get('rate', 1)).lstrip('-').isdigit() else 1};"
        f"$s.SetOutputToWaveFile('{q(raw)}');"
        f"$s.Speak((Get-Content -Raw -Encoding UTF8 '{q(txt)}'));"
        "$s.Dispose()"
    )
    subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps], check=True)
    txt.unlink(missing_ok=True)


def _tts_edge(text, raw, voice):
    """Free Microsoft neural voices (needs internet). List voices: python -m edge_tts --list-voices"""
    import asyncio
    import edge_tts
    kw = dict(rate=voice.get("rate", "+0%"), pitch=voice.get("pitch", "+0Hz"))
    try:                                   # edge-tts 7 sends sentence boundaries unless asked for words
        comm = edge_tts.Communicate(text, voice.get("name", DEFAULT_VOICE["name"]), boundary="WordBoundary", **kw)
    except TypeError:                      # older edge-tts: words are the default
        comm = edge_tts.Communicate(text, voice.get("name", DEFAULT_VOICE["name"]), **kw)
    words = []

    async def run():
        with open(raw, "wb") as f:
            async for ch in comm.stream():
                if ch["type"] == "audio":
                    f.write(ch["data"])
                elif ch["type"] == "WordBoundary":      # offsets in 100 ns units
                    words.append([ch["text"], ch["offset"] / 1e7, (ch["offset"] + ch["duration"]) / 1e7])
    asyncio.run(run())
    if words:                              # when each word is said: captions and beat cuts follow the voice
        Path(str(raw) + ".words.json").write_text(json.dumps(words), encoding="utf-8")


def _tts_elevenlabs(text, raw, voice):
    """Paid, best quality. Set ELEVENLABS_API_KEY and give "voice_id" in the episode voice block."""
    import urllib.request
    key = os.environ.get("ELEVENLABS_API_KEY")
    if not key:
        sys.exit("ElevenLabs voice requested but ELEVENLABS_API_KEY is not set.")
    body = json.dumps({"text": text, "model_id": voice.get("model", "eleven_multilingual_v2"),
                       "voice_settings": voice.get("settings", {"stability": 0.4, "similarity_boost": 0.8})})
    req = urllib.request.Request(
        f"https://api.elevenlabs.io/v1/text-to-speech/{voice['voice_id']}?output_format=mp3_44100_128",
        data=body.encode(), headers={"xi-api-key": key, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as resp:
        raw.write_bytes(resp.read())


VOICE_PY = ROOT / "tools" / "voice-venv" / "Scripts" / "python.exe"
LOCAL_KEYS = ("ref", "exaggeration", "cfg_weight", "temperature", "seed")


def _run_batch(items, jobs, kind, run):
    """Give `jobs` to a voice engine's own process (run(job file)) and move its takes to their cache names, also when it failed at
    some lines; then its error goes on. Job file and takes carry this process's number: a voice test during a render got the render's lines, or took its files away."""
    folder = items[0][1].parent
    jf = folder / f"{kind}_jobs.{os.getpid()}.json"
    for job, (_, raw, _) in zip(jobs, items):
        job["out"] = str(raw.with_suffix(f".{os.getpid()}.src.wav"))
    try:
        jf.write_text(json.dumps(jobs), encoding="utf-8")
        error = None
        try:
            run(jf)
        except SystemExit as exc:
            error = exc
        for (_, raw, _), job in zip(items, jobs):
            try:
                _keep_take(Path(job["out"]), raw)
            except RuntimeError as exc:                    # no sound for this line
                error = error or exc
        if error:
            raise error
    finally:
        jf.unlink(missing_ok=True)
        for job in jobs:
            _drop_take(Path(job["out"]))
            Path(job["out"] + ".take.wav").unlink(missing_ok=True)      # (the engine was stopped halfway through it)


def _words_of(raw):
    return Path(str(raw) + ".words.json")


def _drop_take(take):
    for f in (take, _words_of(take)):
        f.unlink(missing_ok=True)


def _move(src, dst):
    """src -> dst. Windows refuses while another process has dst open: tried again for a second; when that other
    process had already put a whole file there, that one is used."""
    for k in range(20):
        try:
            return src.replace(dst)
        except PermissionError:
            if k < 19:
                time.sleep(0.05)
            elif dst.exists() and dst.stat().st_size:
                return _unlink(src)
            else:
                raise


def _unlink(p):
    """Delete p; one another process keeps open stays (only takes already in the cache are deleted this way)."""
    for k in range(20):
        try:
            return p.unlink(missing_ok=True)
        except PermissionError:
            time.sleep(0.05)


def _keep_take(take, raw):
    """A finished take gets its name in the cache, its word times first: a raw that's there is a whole one."""
    if not take.exists() or not take.stat().st_size:
        raise RuntimeError("the voice engine gave no sound")
    if _words_of(take).exists():
        _move(_words_of(take), _words_of(raw))
    _move(take, raw)


def _has_raw(raw, engine):
    """Is there a whole take, not yet encoded? An empty file is a connection that failed (84 in production: those lines
    could never be spoken again); an Edge one without word times was cut off while it came in."""
    return raw.exists() and raw.stat().st_size > 0 and (engine != "edge" or _words_of(raw).exists())


def _speak(engine, text, raw, voice):
    """One line from an engine -> raw, under a name of its own until it's complete."""
    if engine in BATCHED:
        return ENGINES[engine](text, raw, voice)           # (_run_batch does the same)
    take = raw.with_suffix(f".{os.getpid()}.take")
    try:
        ENGINES[engine](text, take, voice)
        _keep_take(take, raw)
    finally:
        _drop_take(take)


def _local_jobs(items):
    """items: [(text, raw_path, voice)] -> one Chatterbox batch (model loads once)."""
    if not VOICE_PY.exists():
        sys.exit("Local voice engine not installed (tools/voice-venv). See README 'Voice'.")
    jobs, seen = [], set()
    items = [it for it in items if not (it[1] in seen or seen.add(it[1]))]     # one take per cache file
    for text, raw, voice in items:
        job = {"text": text}
        job.update({k: voice[k] for k in LOCAL_KEYS if k in voice})
        if job.get("ref"):
            ref = (ROOT / job["ref"]).resolve()
            if not ref.exists():
                sys.exit(f"Reference voice not found: {ref}")
            job["ref"] = str(ref)
        jobs.append(job)

    def run(jf):
        env = {**os.environ, "TQDM_DISABLE": "1", "PYTHONWARNINGS": "ignore"}
        proc = subprocess.Popen([str(VOICE_PY), str(ROOT / "pipeline" / "local_tts.py"), str(jf)], env=env,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8",
                                errors="replace")
        tail = []
        for line in proc.stdout:
            tail = (tail + [line.rstrip()])[-40:]
            if line.startswith("[voice]"):
                print("  " + line.rstrip())
        if proc.wait() != 0:
            print("\n".join(tail))
            sys.exit("Local voice generation failed.")
    _run_batch(items, jobs, "local", run)


def _tts_local(text, raw, voice):
    """Free local voice (Chatterbox). "ref": a 10-30 s wav of the voice to clone (one you own)."""
    _local_jobs([(text, raw, voice)])


KOKORO_PY = ROOT / "tools" / "kokoro-venv" / "Scripts" / "python.exe"


def _kokoro_jobs(items):
    """items: [(text, raw_path, voice)] -> one Kokoro batch in its own venv (pipeline/kokoro_tts.py)."""
    jobs, seen = [], set()
    items = [it for it in items if not (it[1] in seen or seen.add(it[1]))]
    for text, raw, voice in items:
        jobs.append({"text": text, "name": voice.get("name") or "", "speed": voice.get("speed") or 1.0})

    def run(jf):
        env = {**os.environ, "TQDM_DISABLE": "1", "PYTHONWARNINGS": "ignore", "PYTHONIOENCODING": "utf-8"}
        proc = subprocess.run([str(KOKORO_PY), str(ROOT / "pipeline" / "kokoro_tts.py"), str(jf)], env=env,
                              capture_output=True, text=True, encoding="utf-8", errors="replace")
        if proc.returncode != 0:
            print((proc.stdout + proc.stderr)[-3000:])
            sys.exit("Kokoro voice generation failed.")
    _run_batch(items, jobs, "kokoro", run)


def _tts_kokoro(text, raw, voice):
    """Free, offline and light (Kokoro-82M on the CPU, tools/kokoro-venv): ~30 English voices, no cloning."""
    _kokoro_jobs([(text, raw, voice)])


ENGINES = {"edge": _tts_edge, "elevenlabs": _tts_elevenlabs, "windows": _tts_windows, "local": _tts_local,
           "kokoro": _tts_kokoro}
BATCHED = {"local": (lambda: VOICE_PY, _local_jobs, "the local voice model"),
           "kokoro": (lambda: KOKORO_PY, _kokoro_jobs, "Kokoro")}     # engines whose model loads once per batch


_WARNED_NO_LOCAL = []


def _normalize_voice(voice):
    eng = voice.get("engine")
    if eng in BATCHED and not BATCHED[eng][0]().exists():
        # not installed on this PC (tools/voice-venv, tools/kokoro-venv): the free Edge voice instead of stopping
        if eng not in _WARNED_NO_LOCAL:
            print(f"  ({BATCHED[eng][2]} isn't installed on this PC; using the free Edge voice instead)")
            _WARNED_NO_LOCAL.append(eng)
        voice = {"engine": "edge", **({"shift": voice["shift"]} if voice.get("shift") else {})}
    return {**DEFAULT_VOICE, **voice} if voice.get("engine", "edge") == "edge" else dict(voice)


def _cache_key(text, voice):
    return hashlib.sha1(json.dumps([text, voice], sort_keys=True).encode()).hexdigest()[:16]


def prefetch_local(lines, cache_dir):
    """Generate every uncached 'local' (Chatterbox) and 'kokoro' line in one batch per engine before the per-line
    loop (each model loads once)."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    todo = {}
    for text, voice in lines:
        voice = _normalize_voice(voice)
        eng = voice.get("engine")
        if eng not in BATCHED:
            continue
        text = speakable(text)                         # the same text tts() will ask for
        key = _cache_key(text, voice)
        raw = cache_dir / f"{key}.raw"
        if any(r == raw for _, r, _ in todo.get(eng, [])):
            continue        # the same line twice (Deep theory's last line repeats the first): one take, shared
        if FRESH or (not (cache_dir / f"{key}.wav").exists() and not _has_raw(raw, eng)):
            todo.setdefault(eng, []).append((text, raw, voice))
    for eng, items in todo.items():
        print(f"  generating {len(items)} line(s) with {BATCHED[eng][2]}...")
        BATCHED[eng][1](items)


EMOTION = {"angry": 0.85, "surprised": 0.85, "scared": 0.8, "celebrate": 0.75, "happy": 0.65,
           "laugh": 0.75, "smug": 0.55, "sad": 0.4, "think": 0.4}


def line_voice(voice, shot):
    """Episode voice + shot override; the local engine gets more intense on emotional shots."""
    v = S.layered_voice(voice, shot.get("voice"))
    if v.get("engine") == "local" and "exaggeration" not in (shot.get("voice") or {}):
        mood = shot.get("expression") or shot.get("action")
        if mood in EMOTION:
            v["exaggeration"] = EMOTION[mood]
    return v


# her reaction sounds (shot "react", chosen by autodirect.reactions): said in her own voice just before the line
REACT_TEXT = {"gasp": "Huh?!", "giggle": "Hehehe!", "hmm": "Hmmm...", "yay": "Yaaay!", "aww": "Awww!", "nya": "Nya!"}
REACT_GAP = 0.08


def sound_length(wav, ffmpeg, total):
    """How long the sound in a clip lasts (to the first long silence): a "Huh?!" take was 0.26 s of voice and 1.4 s
    of silence, which held the line back for no reason."""
    try:
        r = subprocess.run([ffmpeg, "-hide_banner", "-i", str(wav), "-af", "silencedetect=n=-40dB:d=0.15", "-f", "null",
                            "-"], capture_output=True, text=True, timeout=60)
        m = re.search(r"silence_start: ([\d.]+)", r.stderr)
        while m and float(m.group(1)) < 0.05:           # silence at the very start doesn't count
            m = re.search(r"silence_start: ([\d.]+)", r.stderr[m.end():])
        return min(total, float(m.group(1))) if m else total
    except Exception:
        return total


# Words written in capitals for emphasis ("going UP", "an EGG", "WHY?!") were read out letter by letter, like
# abbreviations (the user, 2026-11-27). The voice gets them in lower case; the captions are unchanged. Real
# abbreviations keep their capitals so they're still spelled out.
SPELLED = set("""TV USA UK US EU UN NASA DNA RNA UFO UFOs AI PC CEO FBI CIA GPS CPU GPU USB WIFI LOL OMG BRB ASMR DIY
FAQ ID IQ ATM ABC VIP RIP BBQ KO NPC HP XP RPG FPS MVP ETA PS OK OKAY ASAP IRL BTW TBH FYI LED LCD HD VR AR SOS SUV""".split())


def speakable(text):
    """The text the voice is given: words in capitals for emphasis -> lower case (kept: SPELLED abbreviations, "I")."""
    def one(m):
        w = m.group(0)
        core = w.rstrip("'sS") if w.endswith(("'S", "'s")) else w
        return w if core in SPELLED or w in SPELLED or len(w) < 2 else w.lower()
    return re.sub(r"\b[A-Z][A-Z']*[A-Z]\b", one, str(text or ""))


def _trace(kind, title, **data):
    """One event for the web app's 🔎 Logs page (pipeline/studiotrace.py); never fails the render."""
    try:
        import studiotrace
        studiotrace.event(kind, title, **data)
    except Exception:
        pass


def tts(text, out_wav, voice, ffmpeg, cache_dir, trace=True):
    """Speak one line -> wav, with optional extra pitch shift ("shift": 1.2). Results are cached. trace=False: not a word of it
    in the logs (gameplay)."""
    text = speakable(text)
    voice = _normalize_voice(voice)
    engine = voice.get("engine", "edge")
    if engine not in ENGINES:
        sys.exit(f"Unknown voice engine '{engine}'. Use one of: {', '.join(ENGINES)}")
    cache_dir.mkdir(parents=True, exist_ok=True)
    key = _cache_key(text, voice)
    cached = cache_dir / f"{key}.wav"
    stale = engine == "edge" and cached.exists() and not cached.with_suffix(".words.json").exists()
    new_take = FRESH or not cached.exists() or stale
    if trace:
        _trace("voice", f"{'New take' if new_take else 'From the cache'}: {text[:70]}", text=text, engine=engine,
               voice={k: v for k, v in voice.items() if k not in ("ref",)}, ref=Path(str(voice.get("ref") or "")).name,
               cached=not new_take, cache_file=cached.name)
    if new_take:     # Edge lines cached before word times existed: quick to redo
        raw = cache_dir / f"{key}.raw"
        try:
            if not _has_raw(raw, engine) or (FRESH and engine not in BATCHED):   # local / kokoro raws were just prefetched
                _speak(engine, text, raw, voice)
        except ImportError:
            print("  (edge-tts not installed: pip install edge-tts; falling back to Windows voice)")
            voice = {"engine": "windows", "shift": 1.25}
            cached = cache_dir / f"{_cache_key(text, voice)}.wav"   # cached as the Windows voice, not as Edge
            _speak("windows", text, raw, voice)
        shift = float(voice.get("shift", 1.0))
        af = (f"aresample=44100,asetrate={int(44100 * shift)},aresample=44100,atempo={1 / shift:.5f}"
              if abs(shift - 1.0) > 1e-3 else "aresample=44100")
        part = cached.with_name(f"{cached.stem}.{os.getpid()}.part.wav")       # a failed or cut-off encode never lands in the cache
        subprocess.run([ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(raw),
                        "-af", af + ",silenceremove=start_periods=1:start_threshold=-50dB,"
                        "loudnorm=I=-14:TP=-1.5,aresample=44100",
                        "-ac", "1", str(part)], check=True)
        _move(part, cached)
        words_raw = Path(str(raw) + ".words.json")
        words_out = cached.with_suffix(".words.json")
        words_out.unlink(missing_ok=True)
        if words_raw.exists():
            try:      # the start's silence was cut off: times count from the first word
                ws = json.loads(words_raw.read_text(encoding="utf-8"))
                t0 = min(w[1] for w in ws) if ws else 0.0
                words_out.write_text(json.dumps([[w[0], round(max(0.0, w[1] - t0), 3), round(max(0.0, w[2] - t0), 3)]
                                                 for w in ws]), encoding="utf-8")
            except Exception:
                pass
            _unlink(words_raw)
        _unlink(raw)
    shutil.copyfile(cached, out_wav)
    out_words = Path(out_wav).with_suffix(".words.json")
    if cached.with_suffix(".words.json").exists():
        shutil.copyfile(cached.with_suffix(".words.json"), out_words)
    else:
        out_words.unlink(missing_ok=True)
    return wav_seconds(out_wav)


def _norm_word(w):
    return re.sub(r"[^a-z0-9]+", "", w.lower())


def mouth_track(wav):
    """How far her mouth is open (0-100) at every 1/30 s of a take, from its loudness: full on a syllable's peak, a
    tenth in the dips between syllables, shut where it's silent. [] = not a 16-bit wav (she flaps steadily)."""
    try:
        with wave.open(str(wav), "rb") as w:
            if w.getsampwidth() != 2:
                return []
            step = w.getframerate() * w.getnchannels() / 30
            a = array.array("h", w.readframes(w.getnframes()))
    except (wave.Error, EOFError, OSError, ValueError):       # ValueError: cut off in the middle of a sample
        return []
    parts = [a[int(k * step):int((k + 1) * step):3] for k in range(int(len(a) / step))]
    rms = [math.sqrt(sum(x * x for x in p) / len(p)) for p in parts]
    if not rms or max(rms) < 1:
        return [0] * len(rms)
    top = max(sorted(rms)[int(0.95 * len(rms))], 0.3 * max(rms))
    out = []
    for k, x in enumerate(rms):
        near = rms[max(0, k - 4):k + 5]                 # a syllable either side
        lo, hi = min(near), max(near)
        sound = min(1.0, max(0.0, (x / top - 0.04) / 0.16))
        out.append(round(100 * sound * (0.1 + 0.9 * ((x - lo) / (hi - lo) if hi > lo else 1.0) ** 0.45)))
    return out


def share_mouth(shots, wavs, groups):
    """Each speaking shot's "mouth": its own part of its take. `wavs` [(shot, wav)], `groups` {beat_group: its shots}."""
    for shot in shots:
        shot.pop("mouth", None)
    for i, wav in wavs:
        track, at = mouth_track(wav), 0.0
        for j in groups.get(shots[i].get("beat_group"), [i]):
            talk = shots[j]["talk"]
            shots[j]["mouth"] = track[round(at * 30):round((at + talk) * 30)]
            at += talk


def word_starts(text, wav, total):
    """When each word of `text` starts in `wav` (seconds), from the voice engine's word times (Edge word
    boundaries, Whisper for the local voice), or None. Words the engine heard differently are matched by
    spelling; the rest are placed between their neighbours. Spreading the words by length over the whole take
    ran ahead of / behind her speech wherever she paused or talked fast."""
    f = Path(wav).with_suffix(".words.json")
    words = text.split()
    if not words or not f.exists():
        return None
    try:
        timed = [w for w in json.loads(f.read_text(encoding="utf-8")) if _norm_word(str(w[0]))]
    except Exception:
        return None
    if not timed:
        return None
    from difflib import SequenceMatcher
    spelled = lambda w: dict(zip("12345", COUNT)).get(_norm_word(w), _norm_word(w))        # noqa: E731  (Whisper hears "one" as 1)
    a, b = [spelled(w) for w in words], [spelled(str(w[0])) for w in timed]
    starts = [None] * len(words)
    for blk in SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
        for k in range(blk.size):
            starts[blk.a + k] = float(timed[blk.b + k][1])
    if sum(s is not None for s in starts) < max(1, len(words) // 2):
        return None                        # too different to trust
    starts[0] = 0.0 if starts[0] is None else starts[0]
    known = [i for i, s in enumerate(starts) if s is not None]
    end_t = max(total, max(s for s in starts if s is not None) + 0.2)
    for i in range(len(words)):            # fill gaps between known words, by word length
        if starts[i] is None:
            lo = max(k for k in known if k < i)
            hi = next((k for k in known if k > i), None)
            t_hi, n_hi = (starts[hi], hi) if hi is not None else (end_t, len(words))
            wsum = sum(len(words[k]) + 2 for k in range(lo, n_hi)) or 1
            starts[i] = starts[lo] + (t_hi - starts[lo]) * sum(len(words[k]) + 2 for k in range(lo, i)) / wsum
    for i in range(1, len(starts)):        # never backwards
        starts[i] = max(starts[i], starts[i - 1])
    return [round(s, 3) for s in starts]


# Swearing (the writer is told the audience is adults, 2026-12-03): Settings audio.bleep (or the episode's own
# "bleep") puts a beep over these words and stars them out in the captions; off = said as written.
SWEAR = re.compile(r"^(?:mother)?f+u+c+k\w*$|^\w*shit\w*$|^bitch\w*$|^ass(?:hole)?s?$|^bastards?$|^dick(?:head)?s?$|"
                   r"^piss\w*$|^cunts?$|^cocks?$|^wank\w*$|^twats?$|^bollocks$")
BEEP_HZ, BEEP_VOLUME = 1000, 0.22


def swear_at(text):
    """Indexes of the swear words in text (split on spaces)."""
    return [i for i, w in enumerate(text.split()) if SWEAR.match(_norm_word(w))]


def censor(text):
    """The caption of a bleeped line: each swear word keeps its first letter, the rest stars ("f***!")."""
    out = []
    for w in text.split():
        if SWEAR.match(_norm_word(w)):
            m = re.match(r"^(\W*)(\w)(\w*)(\W*)$", w)
            w = m.group(1) + m.group(2) + "*" * len(m.group(3)) + m.group(4) if m else "*" * len(w)
        out.append(w)
    return " ".join(out)


def bleep_spans(text, wav, total):
    """(start, end) seconds in the take for each swear word: from its start to the next word's (word times from
    the voice engine, else spread by word length), at least 0.15 s, at most 0.8 s."""
    idx = swear_at(text)
    if not idx:
        return []
    words = text.split()
    marks = word_starts(text, wav, total)
    if not marks:
        w8 = [len(w) + 2 for w in words]
        marks = [total * sum(w8[:k]) / sum(w8) for k in range(len(words))]
    spans = []
    for i in idx:
        a = max(0.0, marks[i] - 0.03)
        b = marks[i + 1] if i + 1 < len(marks) else min(total, a + 0.55)
        b = min(a + 0.8, max(a + 0.15, b))
        spans.append((round(a, 3), round(b, 3)))
    return spans


VOICE_POOL = ["en-US-GuyNeural", "en-US-ChristopherNeural", "en-GB-RyanNeural", "en-US-AndrewNeural",
              "en-US-JennyNeural", "en-AU-WilliamNeural"]


def unique_voice(cid, voice):
    """A main character's own voice: the one they set, else a voice from the pool that is theirs by name
    (the same character always gets the same voice, and two characters usually differ)."""
    if voice.get("engine", "edge") == "edge" and not voice.get("name"):
        idx = int(hashlib.md5(cid.encode()).hexdigest()[:8], 16) % len(VOICE_POOL)
        return {**voice, "engine": "edge", "name": VOICE_POOL[idx]}
    return voice


def resolve_character(ep, cfg):
    """
    Episode "character" can be an id ("puppygirl"), a dict of overrides ({"tail": true}), a dict with an
    "id", or missing (= the active character from settings). Returns the full profile; "model" becomes
    an absolute path, or "placeholder".
    """
    ch = ep.get("character")
    over = {}
    if isinstance(ch, str):
        cid = ch
    elif isinstance(ch, dict):
        over = dict(ch)
        cid = over.pop("id", None) or cfg["active_character"]
    else:
        cid = cfg["active_character"]
    prof = S.deep_merge(S.load_character(cid), over)
    prof["id"] = cid
    prof.pop("sheet", None)      # for the writers only: in here it would change picture_key, and old videos render again
    prof["voice"] = unique_voice(cid, prof.get("voice") or {})
    model = prof.get("model") or ""
    if model and model != "placeholder" and (ROOT / model).exists():
        prof["model"] = str((ROOT / model).resolve())
    else:
        if model and model != "placeholder":
            print(f"  (model {model} not found - using the placeholder character)")
        prof["model"] = "placeholder"
    import closet
    return closet.dress(prof, ep)             # a base model is never drawn without clothes


def resolve_co_stars(ep, cfg, log=print):
    """Other main characters in this video: ep "co_stars" = ids, or {"id", "start": mark}. Each gets a full
    profile (model, voice...). Shots name their speaker with "speaker" (a character id); no speaker = the
    episode's character. A speaker nobody is listed for falls back to the episode's character."""
    prim = ep["character"]["id"]
    out, seen = [], {prim}
    for item in ep.get("co_stars") or []:
        over = {"id": item} if isinstance(item, str) else dict(item)
        cid = str(over.get("id") or "")
        if not cid or cid in seen:
            continue
        seen.add(cid)
        prof = resolve_character({"character": over, "outfits": ep.get("outfits")}, cfg)
        prof["start"] = over.get("start")
        out.append(prof)
        log(f"  main character: {prof['name']} ({'placeholder' if prof['model'] == 'placeholder' else Path(prof['model']).name})")
    ep["co_stars"] = out
    ids = {c["id"] for c in out}
    cast = ep.get("cast") or {}
    for shot in ep["shots"]:
        sp = shot.get("speaker")
        if not sp or sp == prim or sp == "main":
            shot.pop("speaker", None)
        elif sp not in ids and not (sp in cast and ((cast[sp] or {}).get("type") != "thing"
                                                    or ((cast[sp] or {}).get("def") or {}).get("person"))):
            log(f"  (a line is spoken by '{sp}', who isn't in this video - {prim} says it)")
            shot.pop("speaker", None)


def keep_outfits(ep, path=None):
    """What everybody wears goes into the episode (and its file, at its first render): a later default never changes this video."""
    worn = {p["id"]: p["outfit"] for p in [ep["character"], *ep["co_stars"]] if p.get("dressed")}
    if not worn:
        return
    ep["outfits"] = {**(ep.get("outfits") or {}), **worn}
    if path:
        disk = S.read_json(path, {})
        if disk and any(cid not in (disk.get("outfits") or {}) for cid in worn):
            disk["outfits"] = {**worn, **(disk.get("outfits") or {})}
            S.write_json(path, disk)


def speaker_voice(ep, cfg, shot):
    """The voice for a shot's line: global < its speaker's character voice < episode voice (shot voice on top).
    The episode's own "voice" is the main character's: cast people and co-stars keep theirs."""
    sp = shot.get("speaker")
    if sp and sp not in {c["id"] for c in ep.get("co_stars") or []} and sp in (ep.get("cast") or {}):
        import actors as AC                       # a cast person speaks with their actor's voice
        info = ep["cast"][sp] or {}
        if info.get("self_of"):                   # her past / future self: her own voice
            return S.layered_voice(cfg["voice"], ep["character"].get("voice"), ep.get("voice"))
        act = AC.get(info.get("actor") or "") or AC.side_character(sp, info.get("looks", ""))
        body = act.get("kind") == "generic" and info.get("type", "person") == "person"   # the studio body: its look decides
        looks = f"{info.get('looks', '')} {act.get('role', '') if act.get('builtin') else ''}"   # "man" / "woman"
        own = AC.role_voice(sp, looks, None if info.get("stand_in") else act.get("voice"),
                            (info.get("look") or {}) if body else None)
        return S.layered_voice(cfg["voice"], own)
    prof = next((c for c in ep.get("co_stars") or [] if c["id"] == sp), None) if sp else None
    if prof:
        return S.layered_voice(cfg["voice"], prof.get("voice"))
    return S.layered_voice(cfg["voice"], ep["character"].get("voice"), ep.get("voice"))


def ass_time(t):
    t = max(0.0, t)
    h, m = int(t // 3600), int(t % 3600 // 60)
    return f"{h}:{m:02d}:{t % 60:05.2f}"


def cta_brand(brand, ep):
    """The end card with the video's comment keyword under it ("COMMENT VOLCANO"), when it has one (igreply)."""
    import igreply
    c = igreply.cta_of(ep)
    if not c:
        return brand
    end = str(brand.get("end_text") or "").strip()
    return dict(brand, end_text=(end + "\n" if end else "") + f"COMMENT {c['word']}")


def ass_text(s):
    return s.replace("\\", "").replace("{", "(").replace("}", ")").replace("\n", "\\N")


DASHES = ("—", "–", "―", "--")      # em dash, en dash, bar, a typed double hyphen


def cap_word(w, clean=True):
    """One caption word without commas and dashes (the user: they cluttered the subtitles). The word stays in the
    list (an empty one is skipped when drawn), so the voice's word times still line up. Hyphens inside a word stay
    (BED-SHAKER-O-MATIC); a lone '-' used as a dash goes. Only the captions: the voice still hears the pauses."""
    if not clean:
        return w
    w = re.sub(r"(?<!\d),|,(?!\d)", "", w)        # a comma between digits stays: 549,000 (was 549000)
    for d in DASHES:
        w = w.replace(d, " ")
    w = " ".join(w.split())
    return "" if not w.strip("-") else w


def ass_color(hexs, default="#ffffff"):
    """'#rrggbb' -> ASS '&H00BBGGRR'."""
    h = (hexs or default).lstrip("#")
    if not re.fullmatch(r"[0-9a-fA-F]{6}", h):
        h = default.lstrip("#")
    return f"&H00{h[4:6]}{h[2:4]}{h[0:2]}".upper()


EFFECTS = {   # ASS override tags applied to each caption event (times in ms)
    "none": "",
    "pop": "{\\fscx60\\fscy60\\t(0,90,\\fscx112\\fscy112)\\t(90,160,\\fscx100\\fscy100)}",
    "bounce": "{\\fscy130\\fscx85\\t(0,120,\\fscy100\\fscx100)}",
    "fade": "{\\fad(90,60)}",
}


HOOK_SKIP = set("""a an the and or but if so of to in on at by for with from as is are was were be been am i
you we they he she it its it's i'm you're my your our their this that these those what whats what's how why who when
where which do does did can could would will should ever just really very there here than then not no yes
""".split())


def hook_word(words):
    """The word of the hook (the first line) that pops up big: the longest word that says something, up to 8
    letters ("What if the moon VANISHED?"; "GOLDFISH forget everything..."), the earlier one on a tie. A longer word
    only when there's no other: a 10-letter word can only grow 1.25x inside the frame ("EVERYTHING" barely popped)
    and was said late."""
    best, k_best = -99, None
    for k, w in enumerate(words):
        core = re.sub(r"[^\w']", "", w).lower()
        if not core or core in HOOK_SKIP:
            continue
        score = len(core) if len(core) <= 8 else 8 - (len(core) - 8) * 2
        if score > best:
            best, k_best = score, k
    return k_best


# captions sized by importance (2026-12-04, from a history Reel the user sent): small words smaller, each line's
# key word bigger and in the highlight colour - the eye reads the important word first
FILLER = HOOK_SKIP - {"not", "no", "yes", "never", "why", "how", "what", "who", "where", "when", "which"}
KEY_SIZE, FILLER_SIZE = 1.3, 0.78


def line_key(words):
    """The key word of a script line's caption words (index), or None: a number/year first ("1601", "$9.99"),
    else the word the hook would pick (the longest that says something), 4+ letters."""
    for k, w in enumerate(words):
        core = re.sub(r"[^\w$%]", "", w)
        if len(core) >= 2 and re.search(r"\d", core):
            return k
    k = hook_word(words)
    if k is None or len(re.sub(r"[^\w']", "", words[k])) < 4:
        return None
    return k


def size_of(word, is_key):
    """The size factor of one caption word: KEY_SIZE for the key word, FILLER_SIZE for small words, else 1."""
    if is_key:
        return KEY_SIZE
    core = re.sub(r"[^\w']", "", word).lower()
    return FILLER_SIZE if core in FILLER else 1.0


# Reusing the last render's frames when the PICTURE wouldn't change (only sound or text did: music, captions, look,
# branding, sound effects...): a fingerprint of everything Blender is given. Anything unsure stays in it, so the
# worst case is a full render, never a stale picture.
PICTURE_SKIP = {"captions", "branding", "look", "look_preset", "look_usual", "music", "ambience", "translations", "hook_style",
                "brainrot", "idea", "series", "batch", "remix", "variation_of", "script", "source", "shape",
                "staging", "staging_scores", "desk_news", "case_file", "taken_off"}      # top-level, never in Blender
SHOT_SKIP = {"sfx", "sfx_auto", "sfx_at", "sfx_volume", "hud", "phone", "texts", "job", "job_mine", "job_cam", "fact"}               # per shot, sound / overlays only
# every blender_*.py is hashed too (a new Blender module - blender_puff, blender_detail - was left out by hand)
PICTURE_CODE = ["animlib.py", "catalog.py", "setgen.py", "wall_pictures.py"]
FILE_EXTS = {".blend", ".vrm", ".glb", ".fbx", ".obj", ".mtl", ".png", ".jpg", ".jpeg", ".json"}


def _file_refs(obj, out):
    """Files an episode points to (models, textures, sprites): their dates and sizes go into the fingerprint."""
    if isinstance(obj, dict):
        for v in obj.values():
            _file_refs(v, out)
    elif isinstance(obj, list):
        for v in obj:
            _file_refs(v, out)
    elif isinstance(obj, str) and len(obj) < 400 and Path(obj).suffix.lower() in FILE_EXTS:
        for p in (Path(obj), ROOT / obj):
            if p.is_file():
                out.add(p.resolve())
                break
    return out


def keyword_frames(main_build, build, timing0, kept, ep, fps):
    """Frames for the copy without the comment keyword (igreply.NOKW): every kept shot takes the main render's
    frames for that shot; a shot that grew (the new last line holds for the end card) repeats its last frame.
    Writes build/frames + build/timing.json. Hard links where the disk allows them (no extra space)."""
    src_dir, frames_dir = main_build / "frames", build / "frames"
    if frames_dir.exists():
        shutil.rmtree(frames_dir)
    frames_dir.mkdir(parents=True)
    shots, k = [], 1
    for j, i in enumerate(kept):
        old = timing0["shots"][i]
        n = max(1, round(float(ep["shots"][j].get("duration", 2.0)) * fps))
        for f in range(n):
            src = src_dir / f"f_{old['f0'] + min(f, old['n'] - 1):04d}.png"
            dst = frames_dir / f"f_{k:04d}.png"
            try:
                os.link(src, dst)
            except OSError:
                shutil.copyfile(src, dst)
            k += 1
        shots.append({**old, "f0": k - n, "n": n})
    timing = {**timing0, "shots": shots, "total_frames": k - 1}
    (build / "timing.json").write_text(json.dumps(timing, indent=2), encoding="utf-8")
    return timing


def keyword_copy(episode, ep, name, log=print):
    """After a full render: a video with a comment keyword also gets output/<name>_nokw.mp4 (no "Comment WORD..."
    line, no "COMMENT WORD" end card) for the platforms without the auto-reply; a video without one loses an old
    copy (to output/.trash). Never fails the render."""
    import igreply
    out = ROOT / "output" / f"{name}{igreply.NOKW}.mp4"
    if not igreply.cta_of(ep):
        if out.exists():
            (ROOT / "output" / ".trash").mkdir(exist_ok=True)
            out.replace(ROOT / "output" / ".trash" / f"{out.stem}-{time.strftime('%Y%m%d-%H%M%S')}.mp4")
        return None
    report(0.996, "Making the copy without the comment keyword")
    try:
        r = awake.run([sys.executable, str(Path(__file__).resolve()), str(episode), "--no-keyword"],
                      text=True, encoding="utf-8", errors="replace", timeout=1800)
        last = [x for x in (r.stdout + r.stderr).splitlines() if x.strip() and not x.startswith("PROGRESS")]
        if r.returncode == 0 and out.exists():
            log(f"Copy without the comment keyword -> {out}")
            return out
        log("  (no copy without the keyword: " + (last[-1] if last else f"exit {r.returncode}")[:200] + ")")
    except Exception as exc:
        log(f"  (no copy without the keyword: {exc.__class__.__name__}: {str(exc)[:160]})")
    return None


def without_byhand(code):
    """Blender code without the lines between the two byhand marks: they change nothing in a video without `hand`."""
    return re.sub(rb"[^\n]*# >>> byhand[\s\S]*?# <<< byhand[^\n]*\n", b"", code)


def picture_data(ep):
    """The episode without what Blender never sees (sound, text on screen)."""
    data = {k: v for k, v in ep.items() if k not in PICTURE_SKIP}
    data["shots"] = [{k: v for k, v in s.items() if k not in SHOT_SKIP} for s in ep.get("shots") or []]
    if isinstance(data.get("cta"), dict):              # the DM's message: empty, as in the videos made before the secrets
        data["cta"] = {**{k: v for k, v in data["cta"].items() if k != "ai"}, "message": ""}
    return data


def place_recipe(ep, sid):
    """A place the way segment_episode gives it to Blender (None = built in code)."""
    sub = {k: ep[k] for k in ("title", "set_variant", "set_variants", "neon", "dress") if k in ep}
    sub["set"] = sid
    embed_set(sub)
    return sub.get("set_recipe")


def _strings(obj):
    """Every text in an episode: keys and whole values."""
    if isinstance(obj, dict):
        return set(obj) | {x for v in obj.values() for x in _strings(v)}
    if isinstance(obj, list):
        return {x for v in obj for x in _strings(v)}
    return {obj} if isinstance(obj, str) else set()


def _anim_files(data, code):
    """The made animations this episode can play: Blender looks them up by their exact name, which is in the episode or
    written in the code. Any other one (made for another video) changes nothing here."""
    named, out = _strings(data) | set(re.findall(r"""["']([a-z0-9_]+)["']""", code)), set()
    for p in (ROOT / "assets" / "anims").glob("[!.]*.json"):
        try:
            name = json.loads(p.read_text(encoding="utf-8-sig")).get("name")
        except (OSError, ValueError, AttributeError):
            name = None
        if name is None or {p.stem, name} & named:
            out.add(p.resolve())
    return out


def _steady(rec, on=True):
    """A place without what her room adds by itself (home.py: a souvenir after every video, the season's things): a
    caption fix on a video set there still reuses its frames. What's left - her furniture - counts."""
    if not on or not isinstance(rec, dict) or not rec.get("home"):
        return rec
    rec = {k: v for k, v in rec.items() if k not in ("souvenirs", "season")}
    rec["props"] = [p for p in rec.get("props") or [] if not (p.get("souvenir") or p.get("season"))]
    used = {p.get("kind") for p in rec["props"]}
    rec["custom_props"] = {k: v for k, v in (rec.get("custom_props") or {}).items() if k in used}
    return rec


def picture_key(ep, steady=True):
    """steady=False: her room exactly as it is now (to carry on a stopped render: never two shelves in one video). The fingerprint of the 3D render: the resolved episode minus sound/text-only fields, the places it goes to, the
    Blender code, its made animations + effect overrides, and every file the episode points to (path, date, size)."""
    data = picture_data(ep)
    if several(ep):                                   # ep has only its own place in it, not the others
        with contextlib.redirect_stdout(io.StringIO()):
            data["_places"] = {sid: _steady(place_recipe(ep, sid), steady) for sid in {sid for sid, _ in segments(ep)}}
    data["set_recipe"] = _steady(data.get("set_recipe"), steady)
    # (when a prop was made isn't in the picture: propgen.fix_def stamps a new "created" at every render)
    text = re.sub(r'"created": [0-9.e+-]+(, )?', "", json.dumps(data, sort_keys=True, default=str))
    h = hashlib.sha1(text.encode("utf-8"))
    code = b""
    for f in sorted({p.name for p in (ROOT / "pipeline").glob("blender_*.py")}) + PICTURE_CODE:
        p = ROOT / "pipeline" / f
        if p.exists():
            code += without_byhand(p.read_bytes())
    h.update(code)
    if byhand.moves_of(ep):
        h.update((ROOT / "pipeline" / "byhand.py").read_bytes())
    files = _file_refs(data, set()) | _anim_files(data, code.decode("utf-8", "replace"))
    if (ROOT / "assets" / "fx_overrides.json").exists():
        files.add((ROOT / "assets" / "fx_overrides.json").resolve())
    for p in sorted(files):
        st = p.stat()
        h.update(f"{p}|{st.st_mtime_ns}|{st.st_size}".encode("utf-8"))
    return h.hexdigest()[:20]


def flash_times(shots, tshots, fps, template=""):
    """The quick dark flash between lines (look "line_flash", from the reference Reels): the cut where a new script
    line starts - not the cuts between beats of one line, not the first shot, not a cut that already has a wipe.
    Never in a POV video: the camera doesn't change there, so it read as a glitch."""
    out = []
    if template == "pov":
        return out
    for k in range(1, min(len(shots), len(tshots))):
        s, prev, tm = shots[k], shots[k - 1], tshots[k]
        if not tm or s.get("wipe") or s.get("flash") is False:
            continue
        g = s.get("beat_group")
        if g is not None and g == prev.get("beat_group") and not s.get("flash"):
            continue
        out.append((tm["f0"] - 1) / fps)
    return out


def flash_filters(times, fps):
    """Two black boxes over the whole frame: half dark for two frames each side of the cut, nearly black on the
    last frame of the old line and the first of the new one."""
    if not times:
        return []
    d, e = 1.0 / fps, 0.25 / fps
    outer = "+".join(f"between(t,{T - 2 * d - e:.3f},{T + d + e:.3f})" for T in times)
    inner = "+".join(f"between(t,{T - d - e:.3f},{T + e:.3f})" for T in times)
    box = "drawbox=x=0:y=0:w=iw:h=ih:t=fill:color=black@{}:enable='{}'"
    return [box.format(0.55, outer), box.format(0.85, inner)]


def _drop_last_frame(folder):
    """🔁 Before carrying on an interrupted render: the newest frame may be half-written - it is made again."""
    frames = sorted(Path(folder).glob("f_*.png")) if Path(folder).exists() else []
    if frames:
        frames[-1].unlink(missing_ok=True)
    return len(frames) - 1 if frames else 0


def run_blender(blender, ep_json, frames_dir, log, *blend):
    """blender_build on a resolved episode (`blend`: where the scene is saved too) -> (exit code, all it said)."""
    with log.open("w", encoding="utf-8", errors="replace") as fh:
        res = subprocess.run([blender, "-b", "--factory-startup", "--python", str(ROOT / "pipeline" / "blender_build.py"),
                              "--", str(ep_json), str(frames_dir), *map(str, blend)], stdout=fh, stderr=subprocess.STDOUT)
    return res.returncode, log.read_text(encoding="utf-8", errors="replace")


def frames_complete(build, frames_dir):
    """The last render's frames are all there (as many as its timing.json says)."""
    try:
        timing = json.loads((build / "timing.json").read_text(encoding="utf-8-sig"))
        return len(list(frames_dir.glob("f_*.png"))) == int(timing["total_frames"]) > 0
    except Exception:
        return False


# The check's redo (--redo-shots) draws a few shots again over a finished render. Until it's done the frames it replaces
# wait in build/<name>/redo_keep: a redo that fails or is stopped gives them back. build/<name>/redo.json = the cameras it
# gave them, so a later text change finds the same picture.
REDO_FILES = ("timing.json", "resolved.json", "picture.key")


def redo_aside(build, shots):
    """Before a redo: the frames of `shots` (0-based) and the finished render's records go to redo_keep."""
    keep, frames = build / "redo_keep", build / "frames"
    _forget_redo(build)
    keep.mkdir()
    for n in REDO_FILES:
        if (build / n).exists():
            shutil.copyfile(build / n, keep / n)
    (keep / "ready").write_text("", encoding="utf-8")       # from here on redo_undo puts things back
    for old in build.glob("scene*/done.key"):
        old.unlink()
    for tm in (json.loads((build / "timing.json").read_text(encoding="utf-8-sig"))["shots"][k] for k in shots):
        for f in range(tm["f0"], tm["f0"] + tm["n"]):
            (frames / f"f_{f:04d}.png").replace(keep / f"f_{f:04d}.png")


def _forget_redo(build):
    (build / "redo_keep" / "ready").unlink(missing_ok=True)
    shutil.rmtree(build / "redo_keep", ignore_errors=True)


def redo_undo(build):
    """A redo that didn't finish: the render it started from is whole again."""
    keep = build / "redo_keep"
    if (keep / "ready").exists():
        for old in build.glob("scene*/done.key"):
            old.unlink()
        (build / "redo.json").unlink(missing_ok=True)
        for f in keep.glob("f_*.png"):
            f.replace(build / "frames" / f.name)
        for n in REDO_FILES:
            (build / n).unlink(missing_ok=True)
            if (keep / n).exists():
                shutil.copyfile(keep / n, build / n)
    _forget_redo(build)


def redone_cameras(build, key):
    """{shot: camera} the check gave this very picture after its render ({} = none)."""
    try:
        d = json.loads((build / "redo.json").read_text(encoding="utf-8"))
        return {int(k): c for k, c in d["shots"].items()} if d["key"] == key else {}
    except (OSError, ValueError, KeyError, AttributeError):
        return {}


def same_episode(build, ep):
    """Is the finished render of this very episode? Things embedded from the library (cast, the place) may have been
    touched since; an edit made while it was checked may not: the redone shots would be from another video."""
    try:
        old = json.loads((build / "resolved.json").read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return False
    skip = ("cast", "set_recipe", "_resume_frames")
    a, b = ({k: v for k, v in picture_data(e).items() if k not in skip} for e in (old, json.loads(json.dumps(ep))))
    return a == b


def highlight_marks(words, phrases):
    """Brain rot mode: the indexes of the caption words that belong to a bank word or phrase ("FANUM TAX!" both
    words), matched ignoring case and punctuation."""
    clean = lambda w: re.sub(r"[^\w']", "", w.lower())      # noqa: E731
    norm = [clean(w) for w in words]
    marks = set()
    for ph in phrases or []:
        toks = [t for t in (clean(x) for x in str(ph).split()) if t]
        for i in range(len(norm) - len(toks) + 1) if toks else ():
            if norm[i:i + len(toks)] == toks:
                marks.update(range(i, i + len(toks)))
    return marks


HUD_KINDS = {"meter": True, "count": True, "tag": False, "label": True, "bubble": True, "header": True,
             "arrow": True, "pov": True, "dialog": True, "card": True, "hp": True, "gauge": True,
             "pickup": True, "status": True}


RING_TEMPLATES = {"cosy_explainer"}     # the game look the pickup rings came from


def pickup_rings_on(ep, cfg):
    """Pickup rings under demo things: the video's own tick (editor Text tab -> episode "rings") wins; else only in a
    Cosy explainer with the Settings switch on. On every video they were labels on everything (production 2026-12-05,
    "Guess how many ideas are in one essay": a ring + name tag under a desk, balls, a scarecrow and the paper in her
    hand). The episode's captions.hud_kinds.pickup is NOT the video's choice: the first render copies the global
    captions into every episode (server.remember_look)."""
    own = ep.get("rings")
    if own is not None:
        return bool(own)
    if ep.get("template") not in RING_TEMPLATES:
        return False
    return bool({**HUD_KINDS, **(cfg["captions"].get("hud_kinds") or {})}.get("pickup"))


def hud_shots(shots, cap):
    """The shots with only the overlay kinds that are switched on (captions.hud_kinds: Settings, or the video's own
    captions from the editor's Text tab). Old videos with the "BOSS: ME" corner tag lose it on their next render."""
    on = {**HUD_KINDS, **{k: bool(v) for k, v in (cap.get("hud_kinds") or {}).items()}}
    build = sentence_text.is_on(cap)            # whole sentences fill the top: only what can sit beside them
    every = cap.get("hud", True)                # Settings' "Game overlays"; a status tag is part of the sentence text
    keep = lambda k: on.get(k, True) and (every or k == "status") \
        and (k in sentence_text.HUD_OK if build else k != "status")  # noqa: E731
    return [dict(s, hud=[h for h in s.get("hud") or [] if keep(h.get("kind"))]) if s.get("hud") else s
            for s in shots]


# Caption styles (captions.style; from the reference Reels the user sent on 2026-12-03):
#   pixel     = the classic: 2 UPPERCASE words at a time, colour-cycled (the N64 reference)
#   boxed     = subtitle sentences in sentence case on a dark see-through box, low on the screen (a talking-lore Reel)
#   highlight = sentence case, a few words, white with an outline and ONE key word yellow (a talk-show Reel)
# Sizes at least ~0.042 of the height (2026-12-08: 0.03 / 0.032 were unreadable on a phone at 216x384)
CAPTION_STYLES = {
    "pixel": {},
    # white sentence-case phrases of up to 5 words, cut where she pauses (2026-12-11, like the reference Reels)
    "phrase": {"uppercase": False, "group": 5, "cycle": [], "size": 0.05, "position": 0.28, "outline": 1,
               "color": "#ffffff", "shadow_color": "#101018"},
    "boxed": {"uppercase": False, "group": 6, "cycle": [], "size": 0.044, "position": 0.2, "box": True,
              "color": "#ffffff"},
    "highlight": {"uppercase": False, "group": 4, "cycle": [], "size": 0.042, "outline": 1, "key": True,
                  "color": "#ffffff", "shadow_color": "#101018"},
    # small sentence-case subtitles low in the frame, each letter coloured along a cyan -> pink -> yellow gradient
    # (the user, 2026-12-03, from a polished duo Reel)
    "gradient": {"uppercase": False, "group": 5, "cycle": [], "size": 0.042, "position": 0.11, "outline": 1,
                 "color": "#ffffff", "shadow_color": "#1a1020", "gradient": ["#7fe8ff", "#ff8fd0", "#ffe27a"]},
    # one small lowercase word at a time, two thirds down, yellow at the top of the letters fading to orange at the
    # bottom (`vgrad`: bands drawn with clips), a dark outline, your watermark centred under it (2026-12-05, from a
    # cosy life-sim Reel the user sent)
    "game": {"uppercase": False, "group": 1, "cycle": [], "size": 0.044, "position": 0.31, "outline": 2,
             "color": "#ffd23a", "shadow_color": "#2a1608", "vgrad": ["#fff39a", "#ffc928", "#ff8f1c"],
             "mark_under": True},
    # whole sentences that build up word by word, one big last word (2026-12-15): placed and drawn by sentence_text
    "build": {"uppercase": False},
    # part 5 Desk (desk.py; method.finish sets it): 2-4 words in a dark box at her chest, numbers in colour, no big word,
    # no game overlays or sound words (her label, fact cards and the ticker have the frame)
    "desk": {"uppercase": False, "group": 4, "cycle": [], "size": 0.042, "position": 0.25, "box": True,
             "color": "#ffffff", "numbers": "#ffd05a", "hook_pop": False, "hud": False},
}


def vgrad_lines(line, y_bottom, fs, stops, res):
    """One caption Dialogue line drawn as len(stops) copies, each clipped to a horizontal band of the letters and
    coloured with its stop: a top-to-bottom gradient ASS can't do itself. The bands cover the text's height (about
    fs above `y_bottom`); the first runs up to the top of the frame, the last down to the bottom."""
    parts = line.split(",", 9)                 # Dialogue: Layer, Start, End, Style, Name, ML, MR, MV, Effect, Text
    head, text = ",".join(parts[:9]), parts[9]
    n, top, span = len(stops), y_bottom - fs * 1.05, fs * 1.05
    out = []
    for i, c in enumerate(stops):
        y0 = 0 if i == 0 else round(top + span * i / n)
        y1 = res[1] if i == n - 1 else round(top + span * (i + 1) / n)
        out.append(f"{head},{{\\clip(0,{y0},{res[0]},{y1})\\c{ass_color(c, c)}&}}{text}")
    return out


def gradient_text(text, stops):
    """ASS text with each letter coloured along the gradient `stops` (hex colours), first letter to last."""
    rgb = [tuple(int(c.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)) for c in stops if c]
    letters = [ch for ch in text if not ch.isspace()]
    if len(rgb) < 2 or len(letters) < 2:
        return text
    out, n = [], 0
    for ch in text:
        if ch.isspace():
            out.append(ch)
            continue
        u = n / (len(letters) - 1) * (len(rgb) - 1)
        a, f = min(int(u), len(rgb) - 2), u - min(int(u), len(rgb) - 2)
        r, g, b = (round(rgb[a][j] + (rgb[a + 1][j] - rgb[a][j]) * f) for j in range(3))
        out.append(f"{{\\c&H{b:02X}{g:02X}{r:02X}&}}{ch}")
        n += 1
    return "".join(out)


def caption_look(cap):
    """The captions with their style's settings on top. A 1-word group (brain rot) stays 1 word."""
    style = CAPTION_STYLES.get(cap.get("style") or "pixel") or {}
    out = {**cap, **style}
    if style and int(cap.get("group", 2) or 2) == 1:
        out["group"] = 1
    return out


def phrase_chunks(words, grp):
    """Caption groups of up to `grp` words, each ending where the line pauses (a word ending in , . ! ? ; : or a
    dash) - "upside down off the edge," / "like a bat." instead of "OKAY. LET / ME EXPLAIN". A longer run is cut
    into even parts (8 words -> 4 + 4, never 6 + a lonely last word)."""
    out, start = [], 0
    for k, w in enumerate(words):
        if k == len(words) - 1 or re.search(r"[,.!?;:\u2014\u2013-]$", w):
            n = k + 1 - start
            parts = -(-n // grp)
            for i in range(parts):
                out.append(range(start + n * i // parts, start + n * (i + 1) // parts))
            start = k + 1
    return out


FIT = 0.8              # a caption group is never drawn smaller than this share of its size: it's split instead


def fit_chunks(words, chunks, room):
    """Cut the groups wider than `room` (characters at FIT of the caption's size) in two, again if needed: five long
    words shrank to half the size, unreadable on a phone (half the shots of the 2026-12-15 videos)."""
    out = []
    for c in chunks:
        c = list(c)
        if len(c) > 1 and sum(len(words[k]) for k in c) + len(c) - 1 > room:
            # the cut that leaves the most even halves
            cut = min(range(1, len(c)), key=lambda n: abs(sum(len(words[k]) + 1 for k in c[:n])
                                                          - sum(len(words[k]) + 1 for k in c[n:])))
            out += fit_chunks(words, [c[:cut], c[cut:]], room)
        else:
            out.append(c)
    return out


def key_word(words, chunk):
    """The word of a caption group shown yellow in the highlight style: like the hook word (the longest word that
    says something), None when the group is only small words."""
    k = hook_word([words[i] for i in chunk])
    if k is None:
        return None
    core = re.sub(r"[^\w']", "", words[chunk[k]]).lower()
    return chunk[k] if len(core) >= 4 else None


# the fisheye camera (2026-12-03, from a cinematic duo Reel): Blender films it with a very wide lens, then the
# picture is bent into a bulge here (barrel distortion, cropped so the corners stay filled) - only on those shots
FISHEYE = (0.3, 0.08, 1.3)          # k1, k2, crop zoom


def fisheye_spans(shots, timing):
    """[(t0, t1)] seconds of the shots filmed with the fisheye camera (touching ones joined)."""
    fps, out = timing["fps"], []
    for s, tm in zip(shots, timing["shots"]):
        if s.get("camera") != "fisheye" or not tm:
            continue
        a, b = (tm["f0"] - 1) / fps, (tm["f0"] - 1 + tm["n"]) / fps
        if out and abs(out[-1][1] - a) < 1e-3:
            out[-1] = (out[-1][0], b)
        else:
            out.append((a, b))
    return out


def fisheye_filters(spans, w, h, src, out):
    """filter_complex parts: src with the fisheye bulge on the given spans -> out."""
    k1, k2, zoom = FISHEYE
    on = "+".join(f"between(t,{a:.3f},{b - 0.001:.3f})" for a, b in spans)
    return [f"{src}split=2[fe_a][fe_b]",
            f"[fe_b]lenscorrection=k1={k1}:k2={k2}:i=bilinear,crop=iw/{zoom}:ih/{zoom},scale={w}:{h}:flags=bilinear"
            f"[fe_c]",
            f"[fe_a][fe_c]overlay=0:0:enable='{on}'{out}"]


def desk_spans(ep, shots, timing):
    """Desktop meme videos (desktop.py): the shots shown inside the window, [] for a normal video."""
    import desktop
    import templates
    on = desktop.is_on(ep, templates.TEMPLATES.get(ep.get("template") or "") or {})
    if not on and not any(s.get("desk") for s in shots):
        return []
    return desktop.spans(shots, timing["shots"], timing["fps"], on)


def cold_open(ep):
    """A cold open (from a cinematic duo Reel, 2026-12-03): the first line plays before the title shows. The
    episode's own "cold_open" wins over its kind's (templates "cold_open")."""
    import templates
    if "cold_open" in ep:
        return bool(ep["cold_open"])
    return bool((templates.TEMPLATES.get(ep.get("template") or "") or {}).get("cold_open"))


def cold_open_at(ep, shots, timing):
    """Seconds when the first script line (its whole beat group) is over - the title comes in then."""
    fps = timing["fps"]
    if not shots or not timing["shots"]:
        return 0.0
    k = next((i for i, s in enumerate(shots) if s.get("line") and not s.get("aside")), 0)   # past a cold open
    g = shots[k].get("beat_group")
    while k + 1 < len(shots) and g is not None and shots[k + 1].get("beat_group") == g:
        k += 1
    tm = timing["shots"][k]
    if k + 1 >= len(shots):
        return 0.0                                  # a one-line video: no room for a cold open
    return (tm["f0"] - 1 + tm["n"]) / fps


def opens_on_lock(shots):
    """The video starts on the phone's lock screen (phone.py): its date and big clock are where the title card goes,
    and the two overlapped (production feature test "When he doesn't text back") - the lock screen is the title."""
    import phone
    return bool(shots) and phone.screen_of(shots)[0] == "lock"


def phone_lines(ep, shots, timing, res, font):
    """Phone mode (phone.py): the screens' drawings and her texts, [] when the video uses neither."""
    import phone
    texts = phone.text_times(shots, timing["shots"], timing["fps"])
    sp = phone.spans(shots, timing["shots"], timing["fps"])
    if not sp and not texts:
        return []
    hf = ep.get("_phone_hf") or []          # lock screens HyperFrames drew (phone_overlays): not drawn again here
    if hf:
        inside = lambda t: any(o["a"] - 1e-3 <= t < o["b"] for o in hf)
        texts = [x for x in texts if not inside(x[0])]
        sp = [s for s in sp if not (s["screen"] == "lock" and any(abs(s["a"] - o["a"]) < 1e-6 for o in hf))]
        if not sp and not texts:
            return []
    prof = ep.get("character") if isinstance(ep.get("character"), dict) else {}
    name = str(prof.get("name") or "").strip() or "Her"
    return phone.ass_lines(sp, texts, res[0], res[1], font, name, prof.get("text_color") or "#ff8fb8")


def phone_overlays(ep, shots, timing):
    """The lock screens drawn by HyperFrames (hyperphone.py), [] when the video has none or it can't run."""
    import datetime
    import hyperphone
    import phone
    sp = phone.spans(shots, timing["shots"], timing["fps"])
    if not any(s["screen"] == "lock" for s in sp):
        return []
    prof = ep.get("character") if isinstance(ep.get("character"), dict) else {}
    name = str(prof.get("name") or "").strip() or "Her"
    today = datetime.date.today()
    try:
        return hyperphone.lock_overlays(sp, phone.text_times(shots, timing["shots"], timing["fps"]), name,
                                        prof.get("text_color") or "#ff8fb8",
                                        today.strftime("%A, %B ") + str(today.day),
                                        ROOT / "build" / "phone_hf", timing["fps"])
    except Exception as exc:                       # never stops a render: the ASS drawing is used instead
        print(f"  (HyperFrames lock screen skipped: {exc})")
        return []


CLOSE_CAPTION_CAMS = ("closeup", "dramatic", "macro", "selfie", "pov", "fisheye", "dutch", "worm", "top")   # captions sit lower on these

CALL_MARK_Y = 0.904     # the watermark on a call screen: between "<name> is speaking" and the End call button


def low_text_shots(ep, shots, timing):
    """The shots where the "build" words take a name sign's place: her face, a phone screen or the desktop window fills
    the rest."""
    import phone
    fps, desk = timing["fps"], desk_spans(ep, shots, timing)
    return {k for k, (s, screen, tm) in enumerate(zip(shots, phone.screen_of(shots), timing["shots"]))
            if (s.get("camera") in CLOSE_CAPTION_CAMS and s["camera"] != "macro") or screen
            or any(d["a"] - 1e-3 <= (tm["f0"] - 1) / fps < d["b"] - 1e-3 for d in desk)}


# Where a head is on screen by camera, for renders from before Blender measured the faces (blender_faces): top of the
# hair / ears, top of the forehead, chin - the widest measured, a push in and a jump included. The whole width: a guest's
# face can be anywhere in it.
FACE_AT = {
    "closeup": (0.26, 0.31, 0.54), "waist": (0.13, 0.17, 0.39), "medium": (0.25, 0.27, 0.48), "wide": (0.34, 0.35, 0.47),
    "side": (0.3, 0.32, 0.57), "low": (0.42, 0.44, 0.56), "high": (0.28, 0.3, 0.47), "dramatic": (0.22, 0.29, 0.57),
    "back": (0.4, 0.42, 0.57), "silhouette": (0.38, 0.41, 0.59), "macro": (0.0, 0.08, 0.87), "selfie": (0.26, 0.31, 0.54),
    "pov": (0.31, 0.34, 0.53), "fisheye": (0.33, 0.38, 0.62), "dutch": (0.37, 0.41, 0.58), "worm": (0.41, 0.43, 0.56),
    "face_off": (0.34, 0.37, 0.58), "lead": (0.14, 0.21, 0.61),
    "top": (0.18, 0.24, 0.51), "tiny": (0.38, 0.39, 0.48),
    "desk_front": (0.19, 0.24, 0.39), "desk_close": (0.15, 0.21, 0.38),     # framed on her seated head: no drop for sitting
}
DESK_CAMS = ("desk_front", "desk_close")
SITS = {"kneel", "kneel_place", "sit", "lie_down", "squat", "trip"}                  # her head gets lower
SUBJECT_AT = (0.0, 0.335, 0.335, 1.0, 0.6)      # a cutaway: the middle is what the shot is about
FACE_GAP = (0.02, 0.012)                        # the clear strip round a face (shares of the width / height)
HUD_AT = {"label": (0.41, 0.53), "arrow": (0.3, 0.45), "dialog": (0.14, 0.42)}      # what else the words keep off
PHONE_TO = {"lock": 0.58, "home": 0.58, "call": 0.11}                                # a phone screen fills this much


def shot_chin(s, tm):
    """The lowest chin on a shot (share of the height): Blender's measured faces, else by its camera (FACE_AT, a seated
    drop off the desk cameras); 1.0 when the camera isn't known (the Desk's card then stays off: better nothing)."""
    if "face" in tm:
        return max((box[-1] for pts in tm["face"].values() for _fr, *box in pts), default=0.0)
    if s.get("camera") not in FACE_AT:
        return 1.0
    down = 0.27 if (s.get("action") in SITS or s.get("seat")) and s.get("camera") not in DESK_CAMS else 0
    return FACE_AT[s["camera"]][2] + down


def number_words(text):
    """Indexes of the words of a caption line (split on spaces) that say a number ("5,600", "five million")."""
    import visuals
    spans = [(a, b) for _, a, b in visuals._numbers(text.lower())]
    return {k for k, w in enumerate(re.finditer(r"\S+", text)) if any(a < w.end() and w.start() < b for a, b in spans)}


def _bulge(x, y):
    """Where a point of Blender's fisheye picture ends up after fisheye_filters (shares of the frame)."""
    k1, k2, zoom = FISHEYE
    x, y = 2 * x - 1, 2 * y - 1                         # lenscorrection: r = 1 at the corner whatever the shape
    far = math.hypot(x * 9, y * 16) / math.hypot(9, 16)
    r = far
    for _ in range(12):
        r = far / (1 + k1 * r * r + k2 * r ** 4)
    f = zoom * (r / far if far else 1)
    return (x * f + 1) / 2, (y * f + 1) / 2


def _steps(boxes, fps):
    """(the moments boxes were measured at, seconds a box counts either way: it moves on between two)."""
    steps = sorted({b[0] for b in boxes})
    return steps, max([y - x for x, y in zip(steps, steps[1:])], default=0) + 1 / fps


def text_boxes(ep, shots, timing, pictures=None):
    """What the "build" words keep clear of: [(from, to, left, ear top, forehead top, right, chin)] in seconds and shares
    of the frame. Every face Blender measured; the shots of an older render go by their camera (FACE_AT). A picture on
    cue too (its ear top = its top, so it never counts as a head). pictures: a list that gets the pictures alone, one a shot
    (overlays._off)."""
    import desktop
    import phone
    fps, out, low = timing["fps"], [], low_text_shots(ep, shots, timing)
    desk = desk_spans(ep, shots, timing)
    texts = [t for t, _ in phone.text_times(shots, timing["shots"], fps)]
    heads = False                                       # an HP bar / risk dial sits right on a head from its first on
    for k, (s, screen, tm) in enumerate(zip(shots, phone.screen_of(shots), timing["shots"])):
        a, b = (tm["f0"] - 1) / fps, (tm["f0"] - 1 + tm["n"]) / fps
        window = next((d for d in desk if d["a"] - 1e-3 <= a < d["b"] - 1e-3), None)
        hud = [h.get("kind") for h in s.get("hud") or []]
        heads = heads or any(h in overlays.HEAD_KINDS for h in hud)
        full = lambda top, end: out.append((a, b, 0.0, top, top, 1.0, end))                      # noqa: E731
        if screen or window:
            full(0.0, PHONE_TO.get(screen, 0.58))
        if screen == "call":
            full(0.85, 1.0)
        for h in hud:
            if h in HUD_AT and not (h == "label" and k in low):
                full(*HUD_AT[h])
        out.extend((t, t + phone.BANNER_S, 0.0, *[phone.BANNER_Y - 0.01] * 2, 1.0, phone.BANNER_Y + phone.CARD_H + 0.01)
                   for t in texts if a <= t < b and screen != "lock")              # her text messages drop in at the top
        if screen == "home":                            # its wallpaper covers everybody
            continue
        if tm.get("act_box"):                           # a prop that acts (blender_cast.act_boxes)
            l, top, r, end = tm["act_box"]
            out.append((a, b, l, top, top, r, end))
        cut = bool(s.get("cutaway") or any(e.get("cutaway") for e in s.get("events") or []))
        if "face" in tm:
            faces = [(fr / fps, *box) for pts in tm["face"].values() for fr, *box in pts]
            steps, near = _steps(faces, fps)
        else:
            ears, top, chin = FACE_AT.get(s.get("camera"), FACE_AT["closeup"])
            down = 0.27 if (s.get("action") in SITS or s.get("seat")) and s.get("camera") not in DESK_CAMS else 0
            faces, steps, near = [] if cut else [(0.0, 0.0, ears, top, 1.0, chin + down)], [0.0], b - a
        if cut and not faces:
            full(SUBJECT_AT[1], SUBJECT_AT[4])
        pics = [(fr / fps, l, top, top, r, end) for fr, l, top, r, end in (tm.get("visual") or {}).get("boxes") or []]
        seen = [(f, steps, near, True) for f in faces] + [(p, *_steps(pics, fps), False) for p in pics]
        for (t, l, ears, top, r, chin), steps, near, head in seen:
            if s.get("camera") == "fisheye":
                pts = [_bulge(x, y) for x in (l, (l + r) / 2, r) for y in (top, (top + chin) / 2, chin)]
                l, r = min(p[0] for p in pts), max(p[0] for p in pts)
                top, chin = min(p[1] for p in pts), max(p[1] for p in pts)
                ears = min(top, *(_bulge(x, ears)[1] for x in (l, 0.5, r))) if head else top
            if window:                                  # the picture is shrunk into the window, which may be dragged
                l, r = (desktop.WIN_X + desktop.WIN_W * v for v in (l, r))
                ears, top, chin = (desktop.WIN_Y + desktop.WIN_H * v for v in (ears, top, chin))
                if window["drag"]:
                    r, chin = r + desktop.DRAG[0], chin + desktop.DRAG[1]
            dx, dy = FACE_GAP
            end = b if t == steps[-1] else min(b, a + t + near)      # (a held last frame: the copy without the keyword)
            out.append((max(a, a + t - near), end, l - dx,
                        min(ears, top) - 1.5 * dy - (0.1 if heads else 0) if head else top - dy, top - dy, r + dx, chin + dy))
        if pics and pictures is not None:
            t0, t1, l, _, top, r, chin = zip(*out[-len(pics):])
            pictures.append((min(t0), max(t1), min(l), min(top), max(r), max(chin), "side" in tm["visual"]))
    return out


def case_signs(ep, shots, timing, res, cap, brand, log=print):
    """A Case File claim's two signs (case_file.signs) with this render's end card, chins and caption size."""
    import case_file
    total = timing["total_frames"] / timing["fps"]
    end = total - float(brand.get("end_seconds", 2.0)) if brand.get("end_text") else total
    return case_file.signs(ep, shots, timing, res, end, [shot_chin(s, tm) for s, tm in zip(shots, timing["shots"])],
                           0.0 if sentence_text.is_on(cap) or cap.get("mode") == "off" else cap["size"], log)


def sentence_words(ep, shots, timing, res, cap, brand):
    """The "build" style's placed words (sentence_text.plan), gone when the end card comes; [] for any other style."""
    if not sentence_text.is_on(cap) or cap["mode"] == "off":
        return []
    import case_file
    sign = case_signs(ep, shots, timing, res, cap, brand, lambda *_: None)[0]
    off = [(sign["a"], sign["b"], 0.0, *[case_file.SIGNS_AT[0] - 0.01] * 2, 1.0, case_file.BOX_AT[1] + 0.01)] \
        if sign else []                                     # the words keep off a claim's two signs and comment box
    words = sentence_text.plan(shots, timing, res, cap["font"].replace(",", " "), FILLER, AUDIO_LEAD,
                               text_boxes(ep, hud_shots(shots, cap), timing) + off,
                               lambda w: cap_word(w, cap.get("clean_punct", True)))
    card = float(brand.get("end_seconds", 2.0)) if brand.get("end_text") else 0
    stop = timing["total_frames"] / timing["fps"] - card
    return [dict(w, end=min(w["end"], stop)) for w in words if w["t"] < stop]


def sentence_cuts(ep, shots, timing, cap):
    """The "build" style's transitions, one after every script line (transitions.cuts); [] for any other style."""
    if not sentence_text.is_on(cap):
        return []
    return transitions.cuts(shots, timing["shots"], timing["fps"], AUDIO_LEAD, ep.get("set", "cafe"))


def is_mystery(ep):
    return (ep.get("case_file") or {}).get("kind") == "mystery"


def picture_pops(ep, shots, timing):
    """(pops, heads) for sentence_text.picture_sparkles: where and when each picture on cue pops in and the half second its
    squares fly (cut off with its shot; one that can't be seen has none), and the faces they keep off. None in a scary story (the user)."""
    if is_mystery(ep) or not any((s.get("visual_on") or {}).get("pop") for s in shots):
        return [], []
    fps, pops, pictures = timing["fps"], [], []
    heads = [(a, b, l, min(ears, top), r, chin) for a, b, l, ears, top, r, chin in text_boxes(ep, shots, timing, pictures) if ears != top]
    for s, tm in zip(shots, timing["shots"]):
        on, end = s.get("visual_on") or {}, (tm["f0"] - 1 + tm["n"]) / fps
        if not on.get("pop") or (tm.get("visual") or {}).get("shown", 1) < 0.5:
            continue
        at = (tm["f0"] - 1 + min(round(on["t0"] * fps), tm["n"] - 1)) / fps
        dx, dy = FACE_GAP                                    # (text_boxes keeps a gap round it)
        pops += [(at, min(end, at + 0.5), l + dx, top + dy, r - dx, bottom - dy)
                 for a, b, l, top, r, bottom, _ in pictures if a < end and b > at][:1]
    return pops, heads


def episode_sounds(ep, shots, timing, res, cap, brand, sx):
    """Every sound effect of the video, [(slot, seconds, volume)]: sfx_events with one sparkle at most, none of the studio's
    own on the first letters of a line. With the "build" style no whoosh cue: its transitions are silent."""
    build, asked = sentence_text.is_on(cap), []
    sounds = sfx_events(ep, timing, S.deep_merge(sx, {"cues": {"place": False}}) if build else sx, asked)
    spans = speech_spans(ep, timing)

    def settle(got):
        out, moved = [], []
        for o in got:
            at = o[1] if o in asked else off_first_letters(o[1], spans)
            (out if at == o[1] else moved).append((o[0], at, o[2]))
        for o in moved:                          # two sounds at once is noise: one that would land on another goes
            if all(abs(o[1] - t) > 0.35 for _, t, _ in out):
                out.append(o)
        return out

    # settled before the sparkle too: it keeps off where the others really play
    return settle(one_sparkle(ep, shots, timing, res, cap, brand, sx, settle(sounds), asked, spans))


def one_sparkle(ep, shots, timing, res, cap, brand, sx, sounds, asked, spans):
    """sounds with at most one sparkle of the studio's own, none when the script or the user asked for one (asked): as a
    picture on cue pops in, on a word of the sentence text or on a trigger word ("shiny"). The first picture or big word
    from the turn on, else the first other one there; no turn, or nothing after it = the last one of the video. A scary story has none (the user)."""
    out = [o for o in sounds if o[0] != "sparkle" or o in asked]
    mode = "off" if is_mystery(ep) else sx.get("sparkle", "all")
    if mode == "off" or any(o[0] == "sparkle" for o in out) or not sfxlib.path_for("sparkle"):
        return out
    scale, big = float(sx.get("volume", 0.55)) / 0.55, sentence_text.SPARKLE_BIG
    taken = [o[1] for o in out]
    spots = [(at, True, big * scale) for at, *_ in picture_pops(ep, shots, timing)[0] if all(abs(at - t) >= 0.35 for t in taken)]
    spots += [(at, vol == big, vol * scale) for at, vol in
              sentence_text.sparkles(sentence_words(ep, shots, timing, res, cap, brand), mode, taken)]
    if mode != "big":
        spots += [(at, False, min(vol, big * scale)) for slot, at, vol in sounds if slot == "sparkle"]
    if not spots:
        return out
    k = turn_line(spans)
    turn = math.inf if k is None else (timing["shots"][spans[k]["k0"]]["f0"] - 1) / timing["fps"]
    at, _, vol = max((s for s in spots if s[0] >= turn), key=lambda s: (s[1], -s[0]), default=max(spots))
    return out + [("sparkle", at, vol)]


def off_first_letters(at, spans):
    """A sound's time, moved to 0.15 s into a script line when it would start on the line's first letters."""
    return next((sp["start"] + 0.15 for sp in spans if -0.101 <= at - sp["start"] < 0.15), at)


def end_card_y(text, boxes, size, start, total):
    """Where the end card's middle goes (share of the height): the middle of the frame, else the nearest place above or
    below every face on screen then (it lay across hers, 2026-12-16). size: the font's (shares of the height)."""
    rows = sum(math.ceil(max(1, len(r)) * 0.68 * size * 16 / 9 / 0.92) for r in text.split("\n"))
    half = rows * size * 0.65
    busy = [(ears - half, chin + half) for a, b, _l, ears, _top, _r, chin in boxes if b > start and a < total]
    spots = sorted((y / 100 for y in range(15, 86)), key=lambda y: abs(y - 0.5))
    return next((y for y in spots if not any(a < y < b for a, b in busy)), 0.5)


def episode_caption_look(ep, cap):
    """caption_look, and the overlays the episode's kind always has."""
    import templates
    cap = caption_look(cap)
    must = (templates.TEMPLATES.get(ep.get("template") or "") or {}).get("hud_always") or ()   # a kind's own text (Party chaos: the facts)
    return {**cap, "hud": True, "hud_kinds": {**{k: False for k in HUD_KINDS}, **(cap.get("hud_kinds") or {}),
                                             **{k: True for k in must}}} if must else cap


def title_span(ep, shots, timing, cap):
    """(from, to) in seconds of the title card, or of the POV card in its place; (0, 0) = none. cap: episode_caption_look."""
    total = timing["total_frames"] / timing["fps"]
    if cap.get("hud", True) and any(h.get("kind") == "pov" for s in hud_shots(shots, cap) for h in s.get("hud") or []):
        return 0.0, min(overlays.POV_SECONDS, total)
    if not ep.get("title") or sentence_text.is_on(cap) or opens_on_lock(shots):       # (a lock screen: its clock sits there)
        return 0.0, 0.0
    secs = max(float(cap.get("title_seconds", 3.0)), 1.0)
    start = cold_open_at(ep, shots, timing) if cold_open(ep) else 0.0
    end = secs if cap.get("title_seconds") else max(3.0, timing["shots"][0]["n"] / timing["fps"])
    return start, min(start + (secs if start else end), total)


def title_time(ep, cfg):
    """title_span before Blender, from the shots' durations."""
    fps, at, frames = int(ep.get("fps", 24)), 1, []
    for s in ep["shots"]:
        frames.append({"f0": at, "n": max(1, round(float(s.get("duration", 2.0)) * fps))})
        at += frames[-1]["n"]
    cap = episode_caption_look(ep, S.deep_merge(cfg["captions"], ep.get("captions", {})))
    return title_span(ep, ep["shots"], {"fps": fps, "total_frames": at - 1, "shots": frames}, cap)


def write_captions(path, ep, shots, timing, res, cap, brand, stickers=()):
    """stickers: [(WORD, seconds)] comic sound words (overlays.sound_stickers); the shots' "hud" overlays too."""
    cap = episode_caption_look(ep, cap)
    build = sentence_text.is_on(cap)
    desk_on = cap.get("style") == "desk"                     # part 5 Desk: its label, cards and ticker (desk.ass_lines)
    import case_file
    case_on = case_file.on(ep) and not desk_on               # part 6 Case File: a claim's two signs (case_file.sign_lines)
    if build or desk_on:
        stickers = ()                                        # no comic sound words beside whole sentences
    sign, sign_why = case_signs(ep, shots, timing, res, cap, brand) if case_on else (None, None)
    sign_shots = set(sign["shots"]) if sign else set()      # a claim's two signs: its captions go under them, one row
    fps = timing["fps"]
    font = cap["font"].replace(",", " ")
    up = (lambda s: s.upper()) if cap.get("uppercase", True) else (lambda s: s)
    room = res[0] - 2 * cap["side"] if cap.get("side") else res[0] * 0.92      # a row's width ("side": gameplay_host)
    outline = max(0, int(cap.get("outline", 0)))
    border = f"{outline},{0 if outline else 1}"              # Outline, Shadow
    # the title sits over the sky/back wall, often pale: it always gets a thin dark outline (a shadow alone vanished)
    tborder = f"{max(outline, int(cap.get('title_outline', 1)))},1"
    fx = EFFECTS.get(cap.get("effect", "pop"), "")
    col, shadow = ass_color(cap.get("color"), "#dcf5fa"), ass_color(cap.get("shadow_color"), "#302040")
    tcol, tcol2 = ass_color(cap.get("title_color"), "#f0f0f0"), ass_color(cap.get("title_color2"), "#f0e060")
    small = max(4, round(res[1] * 0.028))
    lines = [
        # Captions are drawn at the LOW render resolution, before the upscale, so the text gets the same
        # chunky pixels, blur and colour fringing as the picture (like a game's on-screen text).
        "[Script Info]", "ScriptType: v4.00+", f"PlayResX: {res[0]}", f"PlayResY: {res[1]}",
        "WrapStyle: 0", "ScaledBorderAndShadow: yes", "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, "
        "Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding",
        (f"Style: Caption,{font},{max(4, round(res[1] * cap['size']))},{col},{col},&H60100C18,&H60100C18,"
         f"-1,0,0,0,100,100,0,0,3,{max(1, round(res[1] * 0.006))},0,2,{cap.get('side', 10)},{cap.get('side', 10)},{round(res[1] * cap['position'])},1"
         if cap.get("box") else       # boxed: BorderStyle 3 = a box behind the words (its colour = OutlineColour)
         f"Style: Caption,{font},{max(4, round(res[1] * cap['size']))},{col},{col},{shadow},{shadow},"
         f"-1,0,0,0,100,100,1,0,1,{border},2,{cap.get('side', 6)},{cap.get('side', 6)},{round(res[1] * cap['position'])},1"),
        f"Style: Title,{font},{max(4, round(res[1] * cap['title_size']))},{tcol},{tcol},{shadow},{shadow},"
        f"-1,0,0,0,100,100,1,0,1,{tborder},8,8,8,{round(res[1] * 0.06)},1",
        f"Style: Mark,{font},{small},&H40FFFFFF,&H40FFFFFF,&H80000000,&H80000000,-1,0,0,0,100,100,0,0,1,0,1,"
        f"{3 if brand.get('watermark_corner', 'bottom-right').endswith('right') else 1},5,5,{round(res[1] * 0.03)},1",
        f"Style: End,{font},{max(4, round(res[1] * cap['size']))},{tcol2},{tcol2},{shadow},{shadow},"
        f"-1,0,0,0,100,100,1,0,1,{border},5,8,8,0,1",
        *overlays.styles(res, font, shadow),
        *(sentence_text.styles(font) if build else []),
        "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    import desktop
    lines += desktop.ass_lines(desk_spans(ep, shots, timing), res[0], res[1], font)   # under everything else
    lines += phone_lines(ep, shots, timing, res, font)                                  # phone screens + her texts
    total = timing["total_frames"] / fps
    start, title_end = title_span(ep, shots, timing, cap)
    pov = cap.get("hud", True) and any(h.get("kind") == "pov" for s in hud_shots(shots, cap) for h in s.get("hud") or [])
    if title_end and not pov:                  # (a POV card takes the title's place at the top)
        words = ass_text(up(ep["title"])).split()
        half = (len(words) + 1) // 2           # second half of the title in the second colour
        text = " ".join(words[:half]) + f"\\N{{\\c{tcol2}&}}" + " ".join(words[half:])
        lines.append(f"Dialogue: 1,{ass_time(start)},{ass_time(title_end)},Title,,0,0,0,,{fx}{text}")
    clean = cap.get("clean_punct", True)                # no commas / dashes in the captions
    cw = lambda line: [cap_word(w, clean) for w in ass_text(up(line)).split()]
    cyc = [ass_color(c) for c in (cap.get("cycle") or []) if c]   # word colours, in order through the video
    color_i = 0
    # the hook: in the first line, its key word pops up big (2x, a bounce) as it is said
    first_line = next((i for i, s in enumerate(shots) if s.get("line") and not s.get("aside")), None)
    hook = None
    if cap.get("hook_pop", True) and first_line is not None and cap["mode"] == "words":
        g = shots[first_line].get("beat_group")
        idx = [i for i, s in enumerate(shots) if s.get("line") and (i == first_line or (g is not None and s.get("beat_group") == g))]
        flat = [(i, k) for i in idx for k in range(len(cw(shots[i]["line"])))]
        words_all = [w for i in idx for w in cw(shots[i]["line"])]
        k = hook_word(words_all)
        hook = flat[k] if k is not None and k < len(flat) else None
    # sizes by importance: one key word per script line (not the hook line - it has its pop), small words smaller
    sized = cap.get("word_sizes", True) and cap["mode"] == "words" and max(1, int(cap.get("group", 1) or 1)) > 1 \
        and not cap.get("box") and not cap.get("key") and not cap.get("gradient")
    line_keys = set()
    if sized:
        seen = set()
        for i, s in enumerate(shots):
            g = s.get("beat_group")
            if not s.get("line") or (g is not None and g in seen) or i == first_line \
                    or (g is not None and first_line is not None and shots[first_line].get("beat_group") == g):
                continue
            seen.add(g)
            idx = [j for j, x in enumerate(shots) if x.get("line") and (j == i or (g is not None and x.get("beat_group") == g))]
            flat = [(j, k) for j in idx for k in range(len(cw(shots[j]["line"])))]
            k = line_key([w for j in idx for w in cw(shots[j]["line"])])
            if k is not None and k < len(flat):
                line_keys.add(flat[k])
    import phone
    on_screen = phone.screen_of(shots)
    seed = sum(map(ord, str(ep.get("title") or "")))
    placed = sentence_words(ep, shots, timing, res, cap, brand)
    lines += sentence_text.ass_lines(placed, res, font, seed)
    lines += sentence_text.picture_sparkles(*picture_pops(ep, shots, timing), res, seed)
    text_low = [(w["t"], w["low"]) for p, w in zip([None, *placed], placed) if not p or p["block"] != w["block"]]
    lines += transitions.block_lines(sentence_cuts(ep, shots, timing, cap), res, fps, seed)
    for si, (shot, tm) in enumerate(zip(shots, timing["shots"])):
        if build or not shot.get("line") or cap["mode"] == "off":
            continue
        start = (tm["f0"] - 1) / fps + float(shot.get("lead", AUDIO_LEAD))
        shot_end = (tm["f0"] - 1 + tm["n"]) / fps
        # close shots: her face fills the middle of the frame, so the words sit lower, over her shoulders
        # (not on the call screen: its "is speaking" line and End call button fill the bottom 15 % - low styles go over it)
        if on_screen[si] == "call":
            low = round(res[1] * 0.17) if cap["position"] < 0.17 else 0
        else:
            low = round(res[1] * 0.15) if shot.get("camera") in CLOSE_CAPTION_CAMS and not desk_on else 0
            if si in sign_shots and cap["position"] > case_file.caption_low(cap["size"]):
                low = round(res[1] * case_file.caption_low(cap["size"]))
        if cap["mode"] == "line":
            end = min(shot_end, start + shot["talk"] + 0.4)
            text = ' '.join(w for w in cw(shot['line']) if w)
            if desk_on or si in sign_shots:    # one row, smaller if need be: a second one would reach the card / signs
                fs = min(round(res[1] * cap["size"]), int(res[0] * 0.92 / (0.68 * max(1, len(text)))))
                text = f"{{\\q2\\fs{max(4, fs)}}}{text}"
            lines.append(f"Dialogue: 0,{ass_time(start)},{ass_time(end)},Caption,,0,0,{low},,{fx}{text}")
            continue
        # a few words at a time (cap "group"), each word in the next colour of cap "cycle", timed by word length
        words = cw(shot["line"])
        grp = max(1, int(cap.get("group", 1) or 1))
        weights = [len(w) + 2 for w in words]
        total_w = sum(weights) or 1
        wt = sentence_text.word_times(shot, len(words))          # None: spread the words by length
        t = start
        marks = highlight_marks(words, cap.get("highlight_words"))       # 🧠 brain rot: the bank's words pop
        hl = ass_color(cap.get("highlight_color"), "#ffe14d")
        chunks = phrase_chunks(ass_text(up(shot["line"])).split(), grp)
        numk = number_words(ass_text(up(shot["line"]))) if cap.get("numbers") else set()
        # (box and key styles wrap onto a second row instead; the desk's band holds one row)
        if desk_on or si in sign_shots or not cap.get("box") and not cap.get("key"):
            chunks = fit_chunks(words, chunks, room / (0.68 * max(4, round(res[1] * cap["size"])) * FIT))
        if cap.get("key"):             # highlight style: one key word per group in yellow (not a bigger pop)
            keys = {key_word(words, list(c)) for c in chunks}
            keys.discard(None)
        else:
            keys = set()
        if wt:
            on = sentence_text.chunk_starts([wt[c[0]] for c in chunks], [sum(weights[k] for k in c) for c in chunks],
                              min(shot_end - start, shot["talk"] + 0.35))
        for ci, chunk in enumerate(chunks):
            dur = shot["talk"] * sum(weights[k] for k in chunk) / total_w
            last = chunk[-1] == len(words) - 1
            if wt:                     # shown as the first word is said, until the next group's first word
                t = start + on[ci]
                dur = on[ci + 1] - on[ci] if not last else max(sentence_text.MIN_SHOWN, shot["talk"] - on[ci])
            end = min(shot_end, t + dur + (0.35 if last else 0))
            parts = []
            big = hook and hook[0] == si and hook[1] in chunk
            base = max(4, round(res[1] * cap["size"]))
            gbase = base               # this group's size (smaller when it's too wide for the frame)
            factor = {k: (size_of(words[k], (si, k) in line_keys) if sized and k not in marks else 1.0) for k in chunk}
            if not big and not cap.get("box") and not cap.get("key"):   # (sentence styles wrap instead)
                # too wide for the frame ("BED-SHAKER-O-MATIC 3000!" was cut off on both sides): a smaller size
                wide = 0.68 * base * (sum(len(words[k]) * factor[k] for k in chunk) + len(chunk) - 1) \
                    * (1.15 if any(k in marks for k in chunk) else 1)
                if wide > room:
                    gbase = max(4, int(base * room / wide))
            for k in chunk:
                if not words[k]:       # a dash on its own: nothing to show
                    continue
                col = cyc[color_i % len(cyc)] if cyc else None
                color_i += 1
                tag = "{\\c" + col + "&}" if col else ""
                if big and k == hook[1]:
                    # twice the size, kept inside the frame's width (a long word at 2x ran off a 216 px frame)
                    base = max(4, round(res[1] * cap["size"]))
                    fs = max(base, min(base * 2, round(room / (0.68 * max(1, len(words[k]))))))
                    tag = "{\\fs" + str(fs) + "\\c" + (col or tcol2) + "&}"
                    parts.append(f"{tag}{words[k]}{{\\fs{base}}}")
                elif k in marks:       # a bank word: its own colour (and a bigger pop, below)
                    parts.append("{\\c" + hl + "&}" + words[k])
                elif k in keys:
                    parts.append("{\\c" + hl + "&}" + words[k] + "{\\c" + ass_color(cap.get("color"), "#ffffff") + "&}")
                elif k in numk:        # the desk: numbers in their colour
                    parts.append("{\\c" + ass_color(cap["numbers"]) + "&}" + words[k] + "{\\c" + ass_color(cap.get("color")) + "&}")
                elif factor[k] != 1.0:   # sized by importance: the key word bigger + highlighted, small words smaller
                    fs = max(4, round(gbase * factor[k]))
                    c = hl if factor[k] > 1 else col
                    back = "" if cyc or factor[k] < 1 else "\\c" + ass_color(cap.get("color"), "#dcf5fa") + "&"
                    parts.append("{\\fs" + str(fs) + ("\\c" + c + "&" if c else "") + "}" + words[k]
                                 + "{\\fs" + str(gbase) + back + "}")
                else:
                    parts.append(f"{tag}{words[k]}")
            efx = ("{\\fscx40\\fscy40\\t(0,110,\\fscx125\\fscy125)\\t(110,240,\\fscx100\\fscy100)}" if big
                   else "{\\fscx50\\fscy50\\t(0,100,\\fscx130\\fscy130)\\t(100,220,\\fscx115\\fscy115)}"
                   if any(k in marks for k in chunk) else fx)
            if gbase != base:
                efx += "{\\fs" + str(gbase) + "}"
            if parts and cap.get("gradient") and not big:      # gradient style: the letters take the colours
                parts = [gradient_text(" ".join(words[k] for k in chunk if words[k]), cap["gradient"])]
            if parts:
                ln = f"Dialogue: 0,{ass_time(t)},{ass_time(end)},Caption,,0,0,{low},,{efx}{' '.join(parts)}"
                if cap.get("vgrad") and not big:          # game style: yellow -> orange down the letters
                    lines += vgrad_lines(ln, res[1] - (low or round(res[1] * cap["position"])), gbase, cap["vgrad"], res)
                else:
                    lines.append(ln)
            t += dur
    if cap.get("hud", True) or stickers or build:   # game overlays: meters, counters, tags, signs, bubbles, stickers
        stop = total - float(brand.get("end_seconds", 2.0)) if brand.get("end_text") else total
        hud = hud_shots(shots, cap)
        if build:                                            # a name sign would sit right on low words
            low = low_text_shots(ep, shots, timing)
            hud = [dict(s, hud=[h for h in s.get("hud") or [] if h.get("kind") != "label"]) if k in low else s
                   for k, s in enumerate(hud)]
        banners = [t for t, _ in phone.text_times(shots, timing["shots"], fps)]
        no_tag = {k for k, (s, tm) in enumerate(zip(hud, timing["shots"]))         # nothing else fits there
                  if on_screen[k] or any(h.get("kind") == "dialog" for h in s.get("hud") or [])
                  or any(t < (tm["f0"] - 1 + tm["n"]) / fps and t + phone.BANNER_S > (tm["f0"] - 1) / fps
                         for t in banners)}
        pictures = []
        faces = text_boxes(ep, hud, timing, pictures)
        lines += overlays.events(hud, timing, res,
                                 total, stop,
                                 stickers if cap.get("stickers", True) else (), AUDIO_LEAD,
                                 seed=seed, title_end=title_end,
                                 header_colors=(cap.get("title_color") or "#f0f0f0",
                                                cap.get("title_color2") or "#f0e060"),
                                 text_low=text_low, no_tag=no_tag, font=font,
                                 faces=faces if build else (), pictures=pictures)
    report = path.with_name("desk.json")                      # what the Desk drew, for the check (review.desk_issues)
    if desk_on:
        import desk
        end = total - float(brand.get("end_seconds", 2.0)) if brand.get("end_text") else total
        more, got = desk.ass_lines(ep, shots, timing, res, brand, (title_end, end),
                                   [shot_chin(s, tm) for s, tm in zip(shots, timing["shots"])], AUDIO_LEAD)
        lines += more
        report.write_text(json.dumps(got), encoding="utf-8")
    else:
        report.unlink(missing_ok=True)
    lines += case_file.sign_lines(sign, res, font)
    report = path.with_name("case.json")       # a claim's planned signs, for the check (review.case_issues)
    if sign or sign_why:
        report.write_text(json.dumps({"signs": "shown" if sign else sign_why}), encoding="utf-8")
    else:
        report.unlink(missing_ok=True)
    calls = [sp for sp in phone.spans(shots, timing["shots"], fps) if sp["screen"] == "call"]
    if brand.get("watermark"):
        for sp in calls:                       # (in a corner its End call button covered the name)
            lines.append(f"Dialogue: 2,{ass_time(sp['a'])},{ass_time(sp['b'])},Mark,,0,0,0,,"
                         f"{{\\an5\\pos({res[0] // 2},{round(res[1] * CALL_MARK_Y)})}}{ass_text(brand['watermark'])}")
        top = brand.get("watermark_corner", "bottom-right").startswith("top")
        tag = "{\\an9}" if top and brand["watermark_corner"].endswith("right") else "{\\an7}" if top else ""
        if brand.get("watermark_corner") == "under-captions" or (cap.get("mark_under") and not top):
            # centred just under the captions (the game caption style, or picked in Settings) - shot by shot, as
            # close shots put the captions lower
            for si, (shot, tm) in enumerate(zip(shots, timing["shots"])):
                if on_screen[si] == "call":
                    continue
                low = round(res[1] * 0.15) if shot.get("camera") in CLOSE_CAPTION_CAMS and not desk_on else 0
                if si in sign_shots and cap["position"] > case_file.caption_low(cap["size"]):
                    low = round(res[1] * case_file.caption_low(cap["size"]))
                y = res[1] - (low or round(res[1] * cap["position"])) + round(res[1] * 0.014)
                a, b = (tm["f0"] - 1) / fps, (tm["f0"] - 1 + tm["n"]) / fps
                lines.append(f"Dialogue: 2,{ass_time(a)},{ass_time(b)},Mark,,0,0,0,,"
                             f"{{\\an8\\pos({res[0] // 2},{min(res[1] - 4, y)})}}{ass_text(brand['watermark'])}")
            brand = dict(brand, watermark="")
    if brand.get("watermark"):
        for a, b in zip([0, *(sp["b"] for sp in calls)], [*(sp["a"] for sp in calls), total]):
            if b - a > 0.01:
                lines.append(f"Dialogue: 2,{ass_time(a)},{ass_time(b)},Mark,,0,0,0,,{tag}{ass_text(brand['watermark'])}")
    if brand.get("end_text"):
        s = max(0.0, total - float(brand.get("end_seconds", 2.0)))
        y = end_card_y(brand["end_text"], text_boxes(ep, shots, timing), cap["size"], s, total)
        lines.append(f"Dialogue: 3,{ass_time(s)},{ass_time(total)},End,,0,0,0,,"
                     f"{{\\an5\\pos({res[0] // 2},{round(res[1] * y)})}}{fx}{ass_text(up(brand['end_text']))}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


TINT_FILTERS = {
    "none": "",
    "warm": "colorbalance=rs=0.08:gs=0.02:bs=-0.08:rm=0.05:bm=-0.05",
    "cool": "colorbalance=rs=-0.06:bs=0.1:rm=-0.04:bm=0.06",
    "purple": "colorbalance=rs=0.05:gs=-0.06:bs=0.1:rm=0.04:gm=-0.04:bm=0.06",
    "sunset": "colorbalance=rs=0.12:gs=-0.02:bs=0.06:rh=0.08:bh=-0.08",
    "pink": "colorbalance=rs=0.07:gs=-0.04:bs=0.05:rm=0.07:gm=-0.04:bm=0.05:rh=0.03:bh=0.03",
    "sepia": "colorchannelmixer=.393:.769:.189:0:.349:.686:.168:0:.272:.534:.131",
    "noir": "hue=s=0,eq=contrast=1.2",
    # 4-shade green palette: grey -> 4 levels -> classic handheld greens
    "gameboy": "hue=s=0,lutrgb=r='if(lt(val,64),15,if(lt(val,128),48,if(lt(val,192),139,155)))'"
               ":g='if(lt(val,64),56,if(lt(val,128),98,if(lt(val,192),172,188)))'"
               ":b='if(lt(val,64),15,if(lt(val,128),48,if(lt(val,192),15,15)))'",
}


def low_res_chain(look):
    """Filters applied at the low render resolution, before captions and the pixel upscale."""
    bits = max(1, min(8, int(look.get("color_bits", 5))))
    mask = 256 - 2 ** (8 - bits)
    step = 2 ** (8 - bits)
    chain = []
    tint = TINT_FILTERS.get(look.get("tint", "none"), "")
    if tint:
        chain.append(tint)
    if look.get("dither") and bits < 8:
        # 2x2 ordered dither: nudge each pixel by a pattern before rounding the colour down
        m = "(2*mod(X,2)*(1-mod(Y,2))+3*mod(Y,2)*(1-mod(X,2))+mod(X,2)*mod(Y,2))"
        off = f"({m}/4-0.375)*{step}"
        chain.append("format=rgb24,geq="
                     f"r='bitand(clip(r(X,Y)+{off},0,255),{mask})':"
                     f"g='bitand(clip(g(X,Y)+{off},0,255),{mask})':"
                     f"b='bitand(clip(b(X,Y)+{off},0,255),{mask})'")
    elif bits < 8:
        chain.append(f"lutrgb=r='bitand(val,{mask})':g='bitand(val,{mask})':b='bitand(val,{mask})'")
    return ",".join(chain)


def scanline_png(path, ffmpeg):
    """Multiply mask: every 4th output row ~13% darker (faint CRT/VHS lines)."""
    if not path.exists():
        subprocess.run([ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i",
                        f"color=c=white:s={OUT_W}x{OUT_H}", "-vf",
                        "format=gray,geq=lum='if(lt(mod(Y\\,4)\\,3)\\,255\\,222)',format=rgb24",
                        "-frames:v", "1", str(path)], check=True)
    return path


def real_sounds(ep, ffmpeg, log=print):
    """Sounds a shot names that no slot has ([sfx: purr]) become slots of their own with a CC0 recording from
    Openverse (sfx.fetch_real; once - later videos reuse them). Not found / off: skipped at the mix as before."""
    import re as _re
    slots = sfxlib.all_slots()
    for shot in ep.get("shots") or []:
        raw = shot.get("sfx")
        names = raw if isinstance(raw, list) else [raw] if raw else []
        fixed = []
        for name in names:
            slot = _re.sub(r"[^a-z0-9]+", "_", str(name).lower()).strip("_")[:30]
            if len(slot) >= 2 and slot not in slots and not sfxlib.path_for(slot):
                try:
                    if sfxlib.fetch_real(slot, slot.replace("_", " "), False, ffmpeg, log):
                        sfxlib.add_custom_slot(slot, slot.replace("_", " ").capitalize(), "")
                        slots = sfxlib.all_slots()
                except Exception as exc:                     # never stops a render
                    log(f"  (sound '{name}' not fetched: {exc})")
            fixed.append(slot if slot in slots else name)
        if names:
            shot["sfx"] = fixed if isinstance(raw, list) else fixed[0]


THUD_VOLUME = 0.5                # of the sound effects' volume: under her voice


def word_meow(ep, shot):
    """Scripts directed before 2027 still have a meow saved for a "nya" or "meow" she says herself. Her cat's own stay
    (pet.add_to_episode: in her arms, petted or its own shot)."""
    cats = {k for k, v in (ep.get("cast") or {}).items() if v.get("pet")}
    if str(shot.get("cutaway") or "").replace(" ", "_") in cats or any(
            e.get("who") in cats and e.get("do") in ("hold", "bounce") for e in shot.get("events") or []):
        return False
    line = (shot.get("line_src") or shot.get("line") or "").lower()
    return any(sfxlib.word_rx(w).search(line) for w in ("nya", "nyan", "nyah", "meow", "mew"))


def sfx_events(ep, timing, sx, asked=None):
    """[(slot, seconds, volume)] for the episode. A shot's "sfx" (name or list) wins; "" means none;
    otherwise (if auto) trigger words in the line or the action pick one. Effects triggered by a word
    land roughly when that word is spoken. asked: a list that gets the ones the script or the user chose or timed."""
    fps = timing["fps"]
    asked = [] if asked is None else asked
    out, own = [], []
    for i, (shot, tm) in enumerate(zip(ep["shots"], timing["shots"])):
        t0 = (tm["f0"] - 1) / fps
        lead = float(shot.get("lead", AUDIO_LEAD))
        if "sfx" in shot:
            names = shot["sfx"] if isinstance(shot["sfx"], list) else ([shot["sfx"]] if shot["sfx"] else [])
        elif sx.get("auto", True):
            s = sfxlib.suggest(shot.get("line"), shot.get("action"))
            names = [s] if s else []
        else:
            names = []
        if shot.get("sfx_auto") and word_meow(ep, shot):
            names = [x for x in names if x != "meow"]
        for name in names:
            if not sfxlib.path_for(name):
                print(f"  (sound effect '{name}' has no file - skipped)")
                continue
            if "sfx_at" in shot:
                at = t0 + float(shot["sfx_at"])
            else:
                at = t0 + 0.05
                words = (shot.get("line_src") or shot.get("line") or "").lower().split()
                trig = sfxlib.all_slots().get(name, {}).get("words", "").split()
                hit = next((k for k, w in enumerate(words)
                            if any(sfxlib.word_rx(t).fullmatch(re.sub(r"[^\w-]", "", w)) for t in trig)), None)
                if hit is not None and shot.get("talk"):
                    weights = [len(w) + 2 for w in words]
                    at = t0 + lead + shot["talk"] * sum(weights[:hit]) / sum(weights)
            out.append((name, at, float(shot.get("sfx_volume", sx.get("volume", 0.55)))))
            if "sfx" in shot and not shot.get("sfx_auto") or "sfx_at" in shot:
                asked.append(out[-1])
            if name not in sfxlib.SLOTS:          # one of yours (recorded / uploaded): the script asked for it
                own.append(out[-1])
        for e in shot.get("events", []) or []:      # the rest of the cast makes noise too
            import catalog
            verb = e.get("do", "enter")
            spec = catalog.CAST_VERBS.get(verb)
            snd = e.get("sfx", spec[4] if spec else None)
            if not snd or snd in names or not sfxlib.path_for(snd):      # none, or the line already plays it
                continue
            hit = spec[3] if spec and spec[3] is not None else 0.0
            default_at = 0.1 if verb in ("crash_in", "fall", "fly_by") else 0.0
            at = t0 + float(e.get("at", default_at)) + hit
            # two sounds at once is noise ("boing" + "pop" on one reveal): the arrival's sound wins - but not over a
            # sound of your own the script asked for (her cat's "pop" took the place of "[sfx: cat purr]", 2026-12-15)
            if any(abs(o[1] - at) <= 0.35 for o in own):
                continue
            out = [o for o in out if abs(o[1] - at) > 0.35]
            out.append((snd, at, float(sx.get("volume", 0.55)) * 1.2))
            if e.get("sfx"):
                asked.append(out[-1])
        # a soft thud where someone falls flat - unless the script or the user chose the line's sound by then ("" = none)
        g = shot.get("beat_group")
        line = [s for s in ep["shots"][:i + 1] if s is shot or (g is not None and s.get("beat_group") == g)]
        if tm.get("land") and sx.get("auto", True) and sfxlib.path_for("thud") \
                and not any("sfx" in s and not s.get("sfx_auto") for s in line):
            out += [("thud", t0 + k / fps, float(sx.get("volume", 0.55)) * THUD_VOLUME) for k in tm["land"]]
    if sx.get("auto", True):
        out += [("knock", at, float(sx.get("volume", 0.55))) for at in knocks(ep, timing) if all(abs(o[1] - at) > 0.35 for o in out)]
    return out + cue_events(ep, timing, sx, out)


KNOCK, COUNT = re.compile(r"(?i)\bknock(?:s|ed|ing)?\b(?! (?:\w+ )?(?:out|off|over|down)\b)"), ("one", "two", "three", "four", "five")
MANY_KNOCKS = re.compile(r"(?i)\b(two|three|four|five) (?:\w+ )?knocks\b")
NEW_KNOCK = re.compile(r"(?i)\b(?:another|again|(?:once|one) more|now)\b")      # after her count: one of its own, not "three knocks" again
NO_KNOCK = re.compile(r"(?i)\b(?:nobody|no one|nothing|never|not|stopped)\b|n['\u2019]t\b")


def _bare(line):
    return [re.sub(r"[^a-z]", "", w.lower()) for w in str(line or "").split()]


def _count_from(said, line):
    """Which word her count of knocks starts on, or None: in the middle of a line only when it says knock ("down, one... two... three steps")."""
    at = next((i for i in range(len(said)) if said[i:i + 3] == list(COUNT[:3])), None)
    return None if at and (not KNOCK.search(line) or NO_KNOCK.search(line)) else at


KNOCK_ROOM = 0.95                                    # seconds from one number to the next: the word, then a knock


def room_to_knock(ep, idx, text, wav, total):
    """A mystery about knocking: where she counts too fast for a knock after each number ("One... two... three"), silence goes into the
    pause she makes there, in the video's copy of the take (idx: the line's shots). Only where knocks() will use it. -> how long it is now."""
    if not is_mystery(ep):
        return total
    import igreply
    lines = [str(s.get("line_src") or s.get("line") or "") for s in ep["shots"]]
    if not any(map(KNOCK.search, lines)) or any("sfx" in ep["shots"][k] and not ep["shots"][k].get("sfx_auto") for k in idx) \
            or set(idx) & set(igreply.keyword_shots(ep)) or any(_count_from(_bare(x), x) is not None for x in lines[:idx[0]]) \
            or not any(_count_from(_bare(lines[k]), text) is not None for k in idx):
        return total
    words, said, marks = text.split(), _bare(text), word_starts(text, wav, total)
    at = _count_from(said, text)
    if at is None or not marks or len(said) != len(marks):
        return total
    with wave.open(str(wav), "rb") as w:
        rate, form, a = w.getframerate(), w.getparams(), array.array("h", w.readframes(w.getnframes())) if (w.getsampwidth(), w.getnchannels()) == (2, 1) else None
    if a is None:
        return total
    cuts, step = [], rate // 50                       # [(where, how much)], seconds
    level = lambda k: sum(map(abs, a[k:k + step]))                # noqa: E731
    silent = 0.08 * max(map(level, range(0, len(a), step)), default=0)
    for n, i in enumerate(range(at, len(said) - 1)):
        more = KNOCK_ROOM - (marks[i + 1] - marks[i])
        if said[i] != COUNT[n % 5] or words[i][-1].isalnum():      # ("three knocks": no pause to make longer)
            break
        if more > 0:                                 # the quietest 20 ms between the two words
            quiet = min(range(int((marks[i] + 0.2) * rate), int(marks[i + 1] * rate) - step, step), key=level, default=None)
            if quiet is None or level(quiet) > silent:             # (a comma she didn't pause at: never into a word)
                break
            cuts.append(((quiet + step // 2) / rate, more))
    if not cuts:
        return total
    for where, more in reversed(cuts):
        a[int(where * rate):int(where * rate)] = array.array("h", bytes(2 * int(more * rate)))
    with wave.open(str(wav), "wb") as w:
        w.setparams(form)
        w.writeframes(a.tobytes())
    f = Path(wav).with_suffix(".words.json")
    late = lambda t: round(t + sum(m for where, m in cuts if t > where), 3)      # noqa: E731
    f.write_text(json.dumps([[x[0], late(x[1]), late(x[2])] for x in json.loads(f.read_text(encoding="utf-8"))]), encoding="utf-8")
    return wav_seconds(wav)


def knocks(ep, timing):
    """When something knocks in a mystery that is about knocking, always in a pause: after each number when she counts ("One... two...
    three...") and after a later line with a new one, else once, after the last line that does. Not on a line whose sound the script or the user chose."""
    if not is_mystery(ep):
        return []
    import igreply
    skip, fps = set(igreply.keyword_shots(ep)), float(timing["fps"])
    lines = [x for x in speech_spans(ep, timing) if x["k0"] not in skip]
    if not any(KNOCK.search(x["text"]) for x in lines):
        return []
    free = [x for x in lines if not any("sfx" in s and not s.get("sfx_auto") for s in ep["shots"][x["k0"]:x["k1"] + 1])]
    ends = speech_spans(ep, timing)[-1]["end"]

    def after(x):                                    # "Three knocks, right behind me": three, when nobody talks after it
        many = MANY_KNOCKS.search(x["text"]) if x["end"] == ends else None
        n = COUNT.index(many[1].lower()) + 1 if many else 1
        return [x["end"] + 0.08 + min(0.38, 0.9 / n) * i for i in range(n)]      # (all over before the video is: 1.55 s left at least)
    last = [x for x in free if KNOCK.search(x["text"]) and not NO_KNOCK.search(x["text"])][-1:]
    for x, k in ((x, k) for x in free for k in range(x["k0"], x["k1"] + 1)):
        s, t, count = ep["shots"][k], timing["shots"][k], []
        said, times = _bare(s.get("line_src") or s.get("line")), s.get("word_t") or []
        at = _count_from(said, x["text"])
        if len(times) != len(said) or at is None:
            continue
        start = (t["f0"] - 1) / fps + float(s.get("lead", AUDIO_LEAD))
        for w, a, b in zip(said[at:], times[at:], [*times[at + 1:], float(s.get("talk") or 0)]):
            if w != COUNT[len(count) % 5] or b - a < 0.75:
                if len(count) > 1 and w == COUNT[len(count) % 5]:      # "... three knocks.": that one in the pause after the line
                    count.append(x["end"] + 0.08)
                break
            count.append(start + min(a + 0.66, b - 0.2))
        if len(count) > 1:
            return count + [t for y in last if y["k0"] > x["k1"] and NEW_KNOCK.search(y["text"]) for t in after(y)]      # ("And now? Another knock.")
    return [t for x in last for t in after(x)]


def speech_spans(ep, timing):
    """When someone is talking: one span per script line (a beat group's shots joined) -
    [{k0, k1 (shot indexes), start, end (s), text, speaker}] in order."""
    fps = float(timing["fps"])
    out = []
    for k, (s, t) in enumerate(zip(ep["shots"], timing["shots"])):
        text = str(s.get("line_src") or s.get("line") or "").strip()
        talk = float(s.get("talk") or 0.0)
        if not t or not text or talk <= 0:
            continue
        t0 = (t["f0"] - 1) / fps
        lead = float(s.get("lead", AUDIO_LEAD))
        g = s.get("beat_group")
        if out and out[-1]["group"] == g and sentence_text.same_line(ep["shots"], g, out[-1]["k1"], k):
            out[-1].update(k1=k, end=t0 + lead + talk, text=out[-1]["text"] + " " + text)
            continue
        out.append({"k0": k, "k1": k, "group": g, "start": t0 + lead, "end": t0 + lead + talk, "text": text,
                    "speaker": s.get("speaker") or "main"})
    return out


# One set of sound cues on the video's structure, the same every video so they become part of the show (the
# reel-factory guide, 2026-12-08): a hit before the first word, a whoosh into a new place, a riser into the turn, a
# low boom after the punchline. Trigger words only ever put sounds on words. Settings sfx.cues switches each one;
# episode "cues": false = none. A cue never lands within CUE_GAP of another sound.
CUE_GAP = 0.35
CUE_VOLUME = {"cue_open": 0.9, "whoosh": 0.7, "riser": 0.45, "cue_boom": 0.9}
RISER_S = 1.0                    # the riser's length: it ends as the turn's first word starts
MAX_PLACE_CUES = 3
def cue_events(ep, timing, sx, others=()):
    """[(slot, seconds, volume)] for the structural cues (see CUE_VOLUME)."""
    cues = sx.get("cues")
    cues = cues if isinstance(cues, dict) else {}
    if ep.get("cues") is False or ep.get("simple") or not any(cues.get(k, True) for k in ("hook", "place", "turn", "punch")):
        return []
    spans = speech_spans(ep, timing)
    if not spans:
        return []
    fps = float(timing["fps"])
    vol = float(sx.get("volume", 0.55))
    out = []

    def add(slot, at):
        if at < 0 or not sfxlib.path_for(slot) or any(abs(o[1] - at) < CUE_GAP for o in list(others) + out):
            return False
        out.append((slot, round(at, 3), round(vol * CUE_VOLUME.get(slot, 1.0), 3)))
        return True

    if cues.get("hook", True) and spans[0]["start"] >= 0.4:         # before the first word, never on it
        add("cue_open", 0.02)
    if cues.get("turn", True):
        k = turn_line(spans)
        if k is not None:
            add("riser", max(spans[k - 1]["start"] + 0.3, spans[k]["start"] - RISER_S))
    if cues.get("punch", True):
        try:
            import igreply
            kw = set(igreply.keyword_shots(ep))
        except Exception:
            kw = set()
        said = [sp for sp in spans if sp["k0"] not in kw]
        if len(said) >= 2:
            add("cue_boom", said[-1]["end"] + 0.05)
    if cues.get("place", True):
        prev, n = None, 0
        for s, t in zip(ep["shots"], timing["shots"]):
            sid = s.get("set") or ep.get("set", "cafe")
            if t and prev is not None and sid != prev and n < MAX_PLACE_CUES:
                n += add("whoosh", (t["f0"] - 1) / fps - 0.3)
            prev = sid
    return out


def one_air(parts):
    """[(slot, start, end)] of the places' backgrounds: the same one carries on over the cut; where another one follows at
    once, the first stays 0.4 s longer, so that they fade into each other."""
    out = []
    for slot, a0, a1 in parts:
        if out and a0 - out[-1][2] < 0.05:
            if out[-1][0] == slot:
                out[-1] = (slot, out[-1][1], a1)
                continue
            out[-1] = (*out[-1][:2], out[-1][2] + 0.4)
        out.append((slot, a0, a1))
    return out


def ambience_slot(ep, sx):
    amb = ep.get("ambience", sx.get("ambience", "auto"))
    if amb == "auto":
        rec = ep.get("set_recipe") or {}
        amb = rec.get("ambience") or sfxlib.ambience_for(rec.get("theme") or ep.get("set", ""))
    if amb and not sfxlib.path_for(amb):
        amb = sfxlib.OLD_AMBIENCE.get(amb, amb)
    if amb and not sfxlib.path_for(amb):
        print(f"  (ambience '{amb}' has no file - skipped)")
        return None
    return amb or None


HAIR = ["#3a2a22", "#7a4a2a", "#26232a", "#f2d89a", "#d0602a", "#8a8f99", "#5a3a6a", "#c96a3c"]
SKIN = ["#ffdcc6", "#f2c4a0", "#d9a27a", "#a8704a", "#7a4a2f"]
CLOTHES = ["#4a7fd9", "#d94a4a", "#4caf50", "#f2d14e", "#8a5ad9", "#2fb3a3", "#f0903a", "#26232a", "#e8e4da"]
PANTS_WORDS = ("man", "boy", "dad", "father", "guy", "brother", "grandpa", "suit", "pants", "jeans", "trousers",
               "police", "cop", "officer", "robot", "knight", "pirate", "ninja", "chef", "boss", "king", "prince",
               "driver", "mailman", "postman", "alien", "zombie", "uncle")
DRESS_WORDS = ("woman", "girl", "mom", "mum", "mother", "grandma", "granny", "dress", "skirt", "lady", "queen",
               "princess", "witch", "sister", "aunt", "waitress", "nurse")


def person_look(who, info):
    """A simple outfit for a cast member, from their description ("tall man, red jacket, grey hair")."""
    import catalog
    rng = random.Random(int(hashlib.md5(who.encode()).hexdigest()[:8], 16))
    words = f"{who} {info.get('looks', '')}".lower().replace("_", " ")
    look = {"hair": rng.choice(HAIR), "skin": rng.choice(SKIN), "dress": rng.choice(CLOTHES),
            "shoes": "#2a2226", "eyes": "#2a2a40", "mouth": "#7a2a3a"}
    import actors as AC
    hand0 = info.get("look") or {}
    dress_words = any(re.search(rf"\b{w}\b", words) for w in DRESS_WORDS)
    pants_words = any(re.search(rf"\b{w}\b", words) for w in PANTS_WORDS) and not dress_words
    male = AC.person_gender(who, info.get("looks", ""),          # the same answer the voice gets (from the look)
                            hand0 or ({"pants": True} if pants_words else None)) == "male"
    if (male or pants_words) and not dress_words:
        look["pants"] = rng.choice(["#2b3a73", "#3a3a40", "#5a4a3a", "#26232a"])
    if male and not re.search(r"\blong[\s-]+hair", words):
        look["hair_style"] = "short"
    for col, part in re.findall(r"\b(" + "|".join(catalog.CAST_COLORS) + r")[\s-]+(\w+)", words):
        hexc = catalog.CAST_COLORS[col]
        if part in ("hair", "haired", "beard"):
            look["hair"] = hexc
        elif part in ("pants", "jeans", "trousers", "shorts"):
            look["pants"] = hexc
        elif part in ("skin", "skinned"):
            look["skin"] = hexc
        elif part in ("shoes", "boots"):
            look["shoes"] = hexc
        else:                              # dress, shirt, suit, jacket, uniform, hoodie...
            look["dress"] = hexc
    special = {"robot": {"skin": "#c0c4cc", "hair": "#8a8f99", "dress": "#7a8aa0", "pants": "#5a6070", "eyes": "#3ff0ff"},
               "ghost": {"skin": "#f4f4ff", "hair": "#f4f4ff", "dress": "#e8ecff", "eyes": "#26232a"},
               "alien": {"skin": "#7fd17f", "eyes": "#111111"}, "zombie": {"skin": "#8aa07a", "dress": "#5a5a4a"},
               "police": {"dress": "#2b3a73", "pants": "#2b3a73"}, "chef": {"dress": "#f4f2ee", "pants": "#3a3a40"},
               "doctor": {"dress": "#f4f2ee"}, "nurse": {"dress": "#f4f2ee"}, "grandma": {"hair": "#d8d8de"},
               "grandpa": {"hair": "#d8d8de"}, "granny": {"hair": "#d8d8de"}}
    for k, v in special.items():
        if re.search(rf"\b{k}\b", words):
            look.update(v)
    hand = info.get("look") or {}
    if "hair" not in hand and "hair" not in words and look["hair"] != look["skin"]:
        # random brown hair on brown skin read as one solid block for a head (Mom, under the VHS filter): the
        # hair takes the first colour that stands clearly apart from the skin
        lum = lambda c: sum(int(c[i:i + 2], 16) * w for i, w in ((1, .299), (3, .587), (5, .114)))
        if abs(lum(look["hair"]) - lum(look["skin"])) < 45:
            look["hair"] = next((h for h in sorted(HAIR, key=lambda h: rng.random())
                                 if abs(lum(h) - lum(look["skin"])) >= 45), look["hair"])
    look.update(hand)                          # anything set by hand wins
    height = 1.0
    for ws, hh in ((("baby", "toddler"), 0.55), (("kid", "child", "boy", "girl", "little", "tiny", "small"), 0.75),
                   (("grandma", "granny", "grandpa"), 0.92), (("dad", "father", "man", "boss", "police", "tall"), 1.15),
                   (("giant", "huge", "massive"), 1.5)):
        if any(re.search(rf"\b{w}\b", words) for w in ws):
            height = hh
            break
    return look, float(info.get("height") or height)


CUT_VERBS = [   # words in a cutaway description -> how the subject moves
    (("flying", "flies", "fly", "soaring", "zooming", "passing", "past"), "fly_by"),
    (("falling", "falls", "dropping", "drops", "raining down", "landing", "lands"), "fall"),
    (("crashing", "crashes", "smashing", "slamming"), "crash_in"),
    (("marching", "walking", "running", "crawling", "rolling", "driving", "coming", "arriving"), "enter"),
    (("spinning", "rotating", "turning"), "spin"), (("bouncing", "jumping", "hopping"), "bounce"),
    (("shaking", "trembling", "wobbling", "vibrating"), "shake"),
]
# -ing words that are things, not doing words ("a tall building" was "tall")
ING_NOUNS = set("""building ring king wing swing string spring painting ceiling pudding dumpling earring wedding
stocking icing frosting filling clothing sling sibling viking duckling seedling herring lightning""".split())
CUT_SKIP = set("a an the of in on at to into with and its their his her some lots many tiny small big giant huge by past "
               "little very slowly quickly just".split())


def resolve_animations(ep, log=print):
    """Shots whose script asked for an action she can't do yet ("want": "salute") get it made now (animgen: Ollama
    writes it from checked poses, a quick render is checked by the vision model) - or reuse it when it exists. A
    word that isn't a body action ("messy") keeps the shot's own action. Arms-out animations don't stay in close
    shots (they'd be cropped)."""
    import animlib
    renamed = animlib.aliases()  # an animation renamed on the Assets page: old videos / scripts use its old word
    for s in ep["shots"]:
        if s.get("action") in renamed:
            s["action"] = renamed[s["action"]]
        if s.get("want") in renamed:
            s["want"] = renamed[s["want"]]
        for a in s.get("actions") or []:
            if isinstance(a, dict) and a.get("anim") in renamed:
                a["anim"] = renamed[a["anim"]]
    import catalog
    known = animlib.library()
    for s in ep["shots"]:        # an older video's "nya" / "fast" pose (made from a non-action word): her plain idle
        if s.get("action") in animlib.NOT_ACTIONS:
            s["action"] = "idle"
        elif s.get("action"):    # a made animation a built-in covers now ("cheer", "shrug"): the built-in one
            s["action"] = catalog.prefer_builtin(s["action"])
            if s["action"] not in catalog.ANIMS and s["action"] not in known:
                # gone (the made ones went to the trash): made again on demand below, idle until then (Blender
                # stops on an animation it doesn't know)
                s.setdefault("want", s["action"])
                s["action"] = "idle"
        if s.get("listen") and s["listen"] not in catalog.ANIMS:
            s["listen"] = catalog.builtin_for(s["listen"]) or "idle"
        for a in s.get("actions") or []:
            if isinstance(a, dict) and a.get("anim") and a["anim"] not in catalog.ANIMS:
                a["anim"] = catalog.builtin_for(a["anim"]) or "idle"
        for a in s.get("actions") or []:
            if isinstance(a, dict) and a.get("anim") in animlib.NOT_ACTIONS:
                a["anim"] = "idle"
    wants = {s["want"] for s in ep["shots"] if s.get("want")}
    if not wants:
        return
    import animgen
    made = {}
    if os.environ.get("STUDIO_PREVIEW"):          # makes nothing new: what is there plays, else the shot's own action
        made = {w: animgen.have(w) for w in sorted(wants)}
        for w in [w for w, name in made.items() if name is None]:
            log(f"  preview: the movement '{w}' isn't made yet")
        wants = ()
    for w in sorted(wants):
        report(0.03, f"Making the animation '{w}'")
        line = next((s.get("line", "") for s in ep["shots"] if s.get("want") == w), "")
        made[w] = animgen.ensure(w, line, log=lambda m: log("  " + m))
    lib = animlib.library()
    import catalog
    keep = set(catalog.MOVE_ANIMS) | {"float_up", "land", "fall", "float"}
    for s in ep["shots"]:
        name = made.get(s.get("want"))
        if not name:
            continue
        if s.get("action") in keep:
            continue                  # a landing / lift-off / walk the story needs wins ("whispering" kept her up)
        s["action"] = name
        if (lib.get(name) or {}).get("needs_room") and s.get("camera") in ("closeup", "macro", "dramatic"):
            s["camera"] = "medium"
        log(f"  shot '{s.get('line', '')[:30]}': {name}")


def drop_weak_cutaways(ep, log=print):
    """A cutaway only shows something you can recognise: an imported model, a built-in prop, a drawn picture, a person,
    or a made prop that didn't clearly fail the look check. A shape that scored under propgen.SPRITE_BELOW (3/10, "not
    the thing") and got no picture would fill the screen with boxes - "a feline army marching" - so she stays on screen
    instead. A "bit off" one (3-4/10: "missing spots") is shown, as everywhere else (the user's choice, 2026-11-26:
    a Top 5 lost 4 of its 5 animals to that rule once the check judged the props themselves)."""
    import propgen
    cast = ep.get("cast") or {}
    for s in ep["shots"]:
        for e in [e for e in s.get("events") or [] if e.get("cutaway")]:
            info = cast.get(e.get("who")) or {}
            d = info.get("def") or {}
            if info.get("type") == "person" or info.get("prop") or d.get("model") or d.get("crowd") or d.get("sprite") \
                    or d.get("checked") is not False or (d.get("look_score") or 0) >= propgen.SPRITE_BELOW:
                continue
            s["events"].remove(e)
            s.pop("cutaway", None)
            log(f"  cutaway '{e['who']}' skipped - its shape doesn't look like it at all "
                f"({d.get('look_score')}/10, and it has no picture)")
    used = {e["who"] for s in ep["shots"] for e in s.get("events") or []}
    for who in [w for w in cast if w not in used]:
        cast.pop(who)


def _cut_words(text):
    """(all words, the subject words) of a cutaway text - the same cut resolve_cutaways makes."""
    words = re.findall(r"[a-z]+", str(text or "").lower())
    verbish = lambda w: w.endswith("ing") and len(w) > 4 and w not in ING_NOUNS     # noqa: E731
    cut_at = next((k for k, w in enumerate(words) if verbish(w)
                   and any(x not in CUT_SKIP and not verbish(x) for x in words[:k])), len(words))
    subject = [w for w in words[:cut_at] if w not in CUT_SKIP] or         [w for w in words if w not in CUT_SKIP and not w.endswith("ing")]
    return words, [w for w in subject if not verbish(w)] or subject


def _says(shot, subject):
    said = {w.rstrip("s") for w in re.findall(r"[a-z]+", str(shot.get("line_src") or shot.get("line") or "").lower())}
    return any(w.rstrip("s") in said for w in subject if len(w) > 2)


CUT_REACH = 2       # a cutaway on the wrong line moves to a beat this many lines away at most that names its thing


def relocate_cutaways(ep, log=print):
    """A cutaway whose line doesn't name its thing moves to the nearest beat (within CUT_REACH script lines) that
    does and has no cutaway of its own. 103 cutaways in ~2 days of production renders were dropped as "the line
    doesn't talk about it" - most sat one line off ("Tokyo" on the New York line, 2026-12-05)."""
    shots = ep["shots"]
    groups = []                                    # script line number of each shot
    for k, s in enumerate(shots):
        g = s.get("beat_group", f"s{k}")
        groups.append(groups[-1] + (g != shots[k - 1].get("beat_group", f"s{k - 1}")) if k else 0)
    for i, shot in enumerate(shots):
        text = str(shot.get("cutaway") or "").strip()
        if not text or shot.get("teaser"):         # the cold open shows a later line's cutaway on purpose
            continue
        words, subject = _cut_words(text)
        if not subject or shot.get("cut_close") and "_".join(words)[:24] in (ep.get("cast") or {}):      # (a mystery's object stays)
            continue
        line = [k for k in range(len(shots)) if groups[k] == groups[i]]
        if any(_says(shots[k], subject) for k in line):
            continue                               # its own line names it (resolve_cutaways keeps it)
        near = sorted((k for k in range(len(shots)) if 0 < abs(groups[k] - groups[i]) <= CUT_REACH),
                      key=lambda k: (abs(groups[k] - groups[i]), k))
        to = next((k for k in near if _says(shots[k], subject) and not shots[k].get("cutaway")
                   and not shots[k].get("speaker")), None)
        if to is not None:
            shots[to]["cutaway"] = shot.pop("cutaway")
            log(f"  cutaway '{text}' moved from shot {i + 1} to shot {to + 1}, where it's said")


def resolve_cutaways(ep, log=print):
    """Shots with "cutaway": "<what to show>" show that instead of her (her line plays as a voice-over). The
    subject becomes a cast member (reused if the script already has it) with a matching move, flagged so Blender
    frames it with its own camera and hides her."""
    import autodirect
    import catalog
    cast = ep.setdefault("cast", {})
    relocate_cutaways(ep, log)
    for i, shot in enumerate(ep["shots"]):
        text = str(shot.get("cutaway") or "").strip()
        if not text:
            continue
        low = text.lower()
        words = [w for w in re.findall(r"[a-z]+", low)]
        # the subject is the words before the first "-ing" ("an elephant | bouncing high"), and the thing is the
        # last of them ("a stretched rubber band" -> rubber_band; it was "elephant_high" / "stretched_rubber")
        # an "-ing" word before any noun is a describing word ("a SPEEDING car zooming by" was "car_by")
        verbish = lambda w: w.endswith("ing") and len(w) > 4 and w not in ING_NOUNS     # noqa: E731
        cut_at = next((k for k, w in enumerate(words) if verbish(w)
                       and any(x not in CUT_SKIP and not verbish(x) for x in words[:k])), len(words))
        subject = [w for w in words[:cut_at] if w not in CUT_SKIP] or \
            [w for w in words if w not in CUT_SKIP and not w.endswith("ing")]
        # "speeding car" -> car, "running cheetah" -> cheetah (but "a building" stays a building)
        subject = [w for w in subject if not verbish(w)] or subject
        # it must show what the line is about: "[cutaway: a blue whale swimming] Scientists say it swells up..."
        # (a whale as a comparison, in a video about sleep) - no shared word with the line = no cutaway
        whole0 = re.sub(r"[^a-z0-9_]+", "", "_".join(words))[:24]
        own = cast.get(whole0) if isinstance(cast.get(whole0), dict) else {}
        # a framed picture / her cat / a mystery's object (method.show_object): the director chose it on purpose
        if own.get("frame") or own.get("pet") or own and shot.get("cut_close"):
            ev = {"who": whole0, "do": "appear", "cutaway": True}
            shot["events"] = [e for e in shot.get("events", []) or [] if e.get("who") != whole0] + [ev]
            log(f"  cutaway (shot {i + 1}): {text} -> {whole0}")
            continue
        group = shot.get("beat_group")
        said = " ".join([str(s.get("line_src") or s.get("line") or "") for s in ep["shots"]
                         if s is shot or (group is not None and s.get("beat_group") == group)]
                        + [str(shot.get("teaser_of") or "")]).lower()
        said_w = {w.rstrip("s") for w in re.findall(r"[a-z]+", said)}
        if subject and not any(w.rstrip("s") in said_w for w in subject if len(w) > 2):
            shot.pop("cutaway", None)
            log(f"  cutaway (shot {i + 1}) '{text}' skipped - the line doesn't talk about it")
            continue
        if autodirect.is_abstract(subject or words) or PW.not_a_thing(" ".join(subject or words)) \
                or VP.is_vague(" ".join(subject or words)) \
                or VP.wrong_sense(" ".join(subject or words), ep.get("title", "") + " " + said):   # "[cutaway: a tiny thing]" was a 4/10 blob
            # (also walls, ceilings, floors: production 2026-12-07's pet door Top 5 cut to "wall", "high wall",
            # "low wall" and "ceiling")
            shot.pop("cutaway", None)
            log(f"  cutaway (shot {i + 1}) '{text}' skipped - nothing solid to show")
            continue
        # the plan's own naming first ("coin tower taller than her" was the thing "tower_taller_than", 2026-12-10)
        key = VP.thing_name(text) or re.sub(r"[^a-z0-9_]+", "", "_".join(subject[-2:]) or "thing")[:24] or "thing"
        # a cast entry for it already (the script's own, or a swap picked on Custom Video's cards) is reused
        whole = re.sub(r"[^a-z0-9_]+", "", "_".join(words))[:24]      # "bed with wheels" = the cast's bed_with_wheels
        who = whole if whole in cast else key if key in cast else next((w for w in words if w in cast), None)
        if not who:
            who = key
            n = 2
            base = who
            while who in cast and cast[who].get("looks") != text:
                who, n = f"{base}{n}", n + 1
            cast[who] = {"type": autodirect.cast_kind(who), "looks": text}
        verb = next((v for ws, v in CUT_VERBS if any(re.search(rf"\b{w}\b", low) for w in ws)), "appear")
        evs = [e for e in shot.get("events", []) or [] if e.get("who") != who]
        ev = {"who": who, "do": verb if cast[who].get("type") != "person" or verb in ("enter",) else "appear",
              "cutaway": True}
        if cast[who].get("type") == "person":
            # whole words ("striped" had "trip" in it), not the subject's own: "the lost robot" isn't the robot dance
            act = next((a for w in re.findall(r"[a-z_]+", low) for a in catalog._stems(w)
                        if a in catalog.ANIMS and a not in subject), None)
            ev["do"] = act or "appear"
        shot["events"] = evs + [ev]
        log(f"  cutaway (shot {i + 1}): {text} -> {who} ({ev['do']})")


FIRE_THINGS = {"fire": 1.0, "flames": 1.0, "flame": 0.8, "blaze": 1.4, "inferno": 2.4, "campfire": 0.8,
               "bonfire": 1.6, "fireplace": 0.7}      # the same names as blender_fire.FLAME_THINGS (no bpy here)


def fire_height(who):
    return FIRE_THINGS.get(re.split(r"[_\s]+", str(who or "").lower())[-1])


def fire_def(who, h):
    """A fire as a cast thing: a dark ash patch (campfire / bonfire: crossed logs and a ring of stones) under
    blender_fire's flames."""
    import math
    parts = [{"shape": "cylinder", "pos": [0, 0, 0.01], "size": [0.8 * h + 0.3, 0.8 * h + 0.3, 0.02],
              "color": "#2a2420"}]
    if "camp" in who or "bon" in who:
        r = 0.35 + 0.25 * h
        for k in range(3):
            parts.append({"shape": "cylinder", "pos": [0, 0, 0.07], "size": [0.12, 0.12, 2 * r],
                          "rot": [90, 0, 60 * k], "color": "#6b4426"})
        for k in range(8):
            a = math.tau * k / 8
            parts.append({"shape": "rock", "pos": [round(1.25 * r * math.cos(a), 3), round(1.25 * r * math.sin(a), 3),
                                                   0.06], "size": [0.16, 0.14, 0.12], "color": "#7d7a74"})
    return {"kind": who, "name": who.replace("_", " "), "parts": parts, "fire": True, "flame_h": h,
            "height": round(0.2 + h * 0.2, 2), "exact": True}


# Things she holds in an adult video (direct_story.vices): built here from a few parts, never designed by the AI
# (a cigarette is a thin white stick with an orange filter and a glowing tip). Held things are shown 15-35 cm tall
# (blender_cast), so each is made ~0.16-0.22 m and upright in her hand.
def _cyl(pos, d, h, color, glow=0.0):
    p = {"shape": "cylinder", "pos": pos, "size": [d, d, h], "color": color}
    if glow:
        p["glow"] = glow
    return p


VICE_PARTS = {
    "cigarette": lambda: [_cyl([0, 0, 0.0], 0.022, 0.045, "#d98a3a"), _cyl([0, 0, 0.045], 0.022, 0.12, "#f4f2ec"),
                          _cyl([0, 0, 0.165], 0.023, 0.012, "#ff5a1a", 3.0)],
    "cigar": lambda: [_cyl([0, 0, 0], 0.034, 0.17, "#6b3f22"), _cyl([0, 0, 0.06], 0.036, 0.025, "#c0392b"),
                      _cyl([0, 0, 0.17], 0.035, 0.012, "#ff5a1a", 3.0)],
    "vape": lambda: [{"shape": "box", "pos": [0, 0, 0], "size": [0.04, 0.022, 0.13], "color": "#2b2a33"},
                     _cyl([0, 0, 0.13], 0.016, 0.035, "#9a9aa6"),
                     {"shape": "box", "pos": [0, -0.012, 0.05], "size": [0.012, 0.004, 0.03], "color": "#7af0ff",
                      "glow": 2.0}],
    "lighter": lambda: [{"shape": "box", "pos": [0, 0, 0], "size": [0.05, 0.025, 0.09], "color": "#d23a5a"},
                        {"shape": "box", "pos": [0, 0, 0.09], "size": [0.05, 0.025, 0.025], "color": "#bfc3c9"},
                        {"shape": "cone", "pos": [0, 0, 0.118], "size": [0.025, 0.025, 0.05], "color": "#ffb03a",
                         "glow": 3.0}],
    "beer": lambda: [_cyl([0, 0, 0], 0.07, 0.13, "#7a3f12"), {"shape": "cone", "pos": [0, 0, 0.13],
                     "size": [0.07, 0.07, 0.04], "color": "#7a3f12"}, _cyl([0, 0, 0.165], 0.028, 0.05, "#7a3f12"),
                     _cyl([0, 0, 0.04], 0.072, 0.05, "#f2e6c8")],
    "can": lambda: [_cyl([0, 0, 0], 0.07, 0.13, "#3a8de0"), _cyl([0, 0, 0.13], 0.06, 0.01, "#c9ccd2"),
                    _cyl([0, 0, 0.05], 0.072, 0.03, "#ffffff")],
    "wine": lambda: [_cyl([0, 0, 0], 0.07, 0.008, "#e8f0f6"), _cyl([0, 0, 0.008], 0.012, 0.09, "#e8f0f6"),
                     _cyl([0, 0, 0.098], 0.075, 0.075, "#e8f0f6"), _cyl([0, 0, 0.1], 0.068, 0.04, "#7a1030")],
    "cocktail": lambda: [_cyl([0, 0, 0], 0.07, 0.008, "#e8f0f6"), _cyl([0, 0, 0.008], 0.012, 0.09, "#e8f0f6"),
                         {"shape": "cone", "pos": [0, 0, 0.098], "size": [0.11, 0.11, 0.07], "rot": [180, 0, 0],
                          "color": "#ff6fa8"}, {"shape": "sphere", "pos": [0.03, 0, 0.17], "size": [0.025] * 3,
                                                 "color": "#6fbf3a"}],
    "shot": lambda: [_cyl([0, 0, 0], 0.06, 0.08, "#e8f0f6"), _cyl([0, 0, 0.012], 0.054, 0.055, "#d9a03a")],
    "champagne": lambda: [_cyl([0, 0, 0], 0.06, 0.008, "#e8f0f6"), _cyl([0, 0, 0.008], 0.01, 0.08, "#e8f0f6"),
                          _cyl([0, 0, 0.088], 0.045, 0.1, "#f6e7a6")],
    "whiskey": lambda: [_cyl([0, 0, 0], 0.08, 0.09, "#e8f0f6"), _cyl([0, 0, 0.01], 0.074, 0.05, "#b5651d"),
                        {"shape": "box", "pos": [0, 0, 0.05], "size": [0.035, 0.035, 0.035], "color": "#dff4ff"}],
}
VICE_ALIASES = {"cig": "cigarette", "cigs": "cigarette", "cigarettes": "cigarette", "smoke": "cigarette",
                "ciggy": "cigarette", "ciggie": "cigarette", "vapes": "vape", "ecig": "vape", "beers": "beer",
                "bottle": "beer", "pint": "beer", "lager": "beer", "soda": "can", "energy_drink": "can",
                "red_wine": "wine", "wine_glass": "wine", "martini": "cocktail", "margarita": "cocktail",
                "drink": "cocktail", "drinks": "cocktail", "cocktails": "cocktail", "shots": "shot",
                "tequila": "shot", "vodka": "shot", "bubbly": "champagne", "prosecco": "champagne",
                "whisky": "whiskey", "bourbon": "whiskey", "rum": "whiskey", "scotch": "whiskey", "cigars": "cigar"}


def vice_kind(who):
    """The VICE_PARTS kind for a cast name ("cigarette", "beer_bottle" -> beer, "a glass of red wine"), or None."""
    words = re.findall(r"[a-z]+", str(who or "").lower())
    for w in [" ".join(words).replace(" ", "_")] + words[::-1]:
        k = VICE_ALIASES.get(w, w)
        if k in VICE_PARTS:
            return k
    return None


def vice_def(who, kind):
    parts = VICE_PARTS[kind]()                  # written with each part's BOTTOM height; p_custom wants the middle
    h = max(p["pos"][2] + p["size"][2] for p in parts)
    for p in parts:
        p["pos"] = [p["pos"][0], p["pos"][1], round(p["pos"][2] + p["size"][2] / 2, 4)]
    return {"kind": who, "name": who.replace("_", " "), "parts": parts, "height": round(h, 3), "radius": 0.06,
            "exact": True, "on": "floor"}


# labelled packages she holds up (direct_story.package_of: "a bag of nuts" -> "NUTS" printed on a snack bag)
PACKAGE_COLOURS = ["#e8433a", "#f2b632", "#3a8fe8", "#2fb36b", "#b44fe0", "#f06fa8", "#ff8a2a", "#20b8b8"]


def package_def(who, kind, label):
    """A package (bag / box / can / jar / bottle) with `label` written on its front - built, never designed."""
    col = PACKAGE_COLOURS[sum(map(ord, label or who)) % len(PACKAGE_COLOURS)]
    dark, light = "#2a2320", "#fff6e6"
    if kind == "sheet":                                          # a sheet of paper / a card, held up
        parts = [{"shape": "box", "pos": [0, 0, 0], "size": [0.3, 0.008, 0.38], "color": "#efe3c4"},
                 {"shape": "box", "pos": [0, -0.0075, 0.335], "size": [0.24, 0.002, 0.012], "color": "#b9a57e"}]  # a rule
        face = (0.2, 0.28, 0.24, 0.0045)
        light = "#efe3c4"
    elif kind == "book":                                         # a hardback, cover to the camera
        parts = [{"shape": "box", "pos": [0, 0, 0], "size": [0.21, 0.05, 0.28], "color": col},
                 {"shape": "box", "pos": [0.004, 0.002, 0.008], "size": [0.2, 0.044, 0.264], "color": "#f4ecd8"}]
        face = (0.17, 0.16, 0.12, 0.026)
    elif kind == "box":
        parts = [{"shape": "box", "pos": [0, 0, 0], "size": [0.2, 0.07, 0.28], "color": col}]
        face = (0.14, 0.16, 0.12, 0.035)                        # label centre z, width, height, front y
    elif kind in ("can", "jar"):
        lid = "#c8ccd4" if kind == "can" else "#d9b25a"
        parts = [_cyl([0, 0, 0], 0.13, 0.2, col), _cyl([0, 0, 0.2], 0.12 if kind == "can" else 0.14, 0.02, lid)]
        face = (0.1, 0.12, 0.1, 0.066)
    elif kind == "bottle":
        parts = [_cyl([0, 0, 0], 0.1, 0.2, col), _cyl([0, 0, 0.2], 0.04, 0.08, col),
                 _cyl([0, 0, 0.28], 0.045, 0.025, dark)]
        face = (0.1, 0.09, 0.09, 0.051)
    else:                                                          # a snack bag: crimped top and bottom
        parts = [{"shape": "box", "pos": [0, 0, 0.012], "size": [0.22, 0.06, 0.276], "color": col},
                 {"shape": "box", "pos": [0, 0, 0], "size": [0.23, 0.035, 0.014], "color": dark},
                 {"shape": "box", "pos": [0, 0, 0.286], "size": [0.23, 0.035, 0.014], "color": dark}]
        face = (0.15, 0.19, 0.12, 0.031)
    z, w, h, front = face
    parts.append({"shape": "box", "pos": [0, -front, z - h / 2], "size": [w, 0.004, h], "color": light})  # label
    # (Blender makes every part at least 2 cm thick: the label face reaches 1 cm in front of -front, so the text
    # sits 1.5 cm out - at 0.6 cm it was buried inside it and no label was ever readable)
    hgt =max(p["pos"][2] + p["size"][2] for p in parts)
    for p in parts:
        p["pos"] = [p["pos"][0], p["pos"][1], round(p["pos"][2] + p["size"][2] / 2, 4)]
    d = {"kind": who, "name": who.replace("_", " "), "parts": parts, "height": round(hgt, 3), "radius": 0.1,
         "exact": True, "on": "floor",
         "sign": {"text": label, "color": dark, "x": 0.0, "y": round(-front - 0.015, 3), "z": z,
                  "w": round(w * 0.9, 3), "h": round(h * 0.8, 3)}}
    return d


# place and year signs (direct_story.place_signs: "[sign: PRAGUE / 1601]")
SIGN_BOARD = ("#f1e6cf", "#6b4a2b", "#2a2320")     # face, wood, ink


def place_sign_def(who, text):
    """A wooden sign on two posts with `text` on its face ("PRAGUE / 1601" = two lines) - built, never designed."""
    face_c, wood, ink = SIGN_BOARD
    w, h, z = 1.3, 0.8, 1.45                            # the face: width, height, centre height
    parts = [{"shape": "box", "pos": [0, 0, z], "size": [w, 0.06, h], "color": face_c},
             {"shape": "box", "pos": [0, 0.03, z], "size": [w + 0.12, 0.04, h + 0.12], "color": wood},   # the frame
             {"shape": "box", "pos": [-w / 2 + 0.12, 0.07, (z - h / 2) / 2 + 0.05], "size": [0.09, 0.09, z - h / 2 + 0.1],
              "color": wood},
             {"shape": "box", "pos": [w / 2 - 0.12, 0.07, (z - h / 2) / 2 + 0.05], "size": [0.09, 0.09, z - h / 2 + 0.1],
              "color": wood},
             {"shape": "box", "pos": [0, 0.0, z + h / 2 + 0.08], "size": [w + 0.2, 0.1, 0.06], "color": wood}]   # a lip
    return {"kind": who, "name": who.replace("_", " "), "parts": parts, "height": round(z + h / 2 + 0.11, 3),
            "radius": 0.7, "width": w + 0.2, "exact": True, "on": "floor", "complex": False, "size_checked": True,
            "sign": {"text": str(text), "color": ink, "x": 0.0, "y": -0.035, "z": z, "w": round(w * 0.88, 3),
                     "h": round(h * 0.8, 3)}}


FRAME_DIR = ROOT / "assets" / "frames"          # the paintings in framed-picture cutaways (gitignored, reused)
FRAME_PX = (60, 76)                             # pixel-art size: sharp, chunky, like the rest of the look
FRAME_PROMPT = ("a painting of {x}, classic oil painting, rich warm colours, simple clear composition, the whole "
                "subject in view, plain background, no frame")
FRAME_FALLBACK = ("hills", "flowers", "abstract", "fish_bowl", "cat_portrait")
FRAME_GOLD, FRAME_DARK, PLATE = "#c9a03c", "#6b4a1e", "#d8b75a"


def frame_picture(subject, cfg, log=print):
    """The painting for a framed picture of `subject`: Z-Image (ComfyUI) once, kept in assets/frames/ and shrunk to
    FRAME_PX; offline / previews = one of the stock paintings. A path relative to the project."""
    key = hashlib.md5(str(subject).lower().strip().encode()).hexdigest()[:12]
    out = FRAME_DIR / f"{key}.png"
    if out.exists():
        return str(out.relative_to(ROOT)).replace("\\", "/")
    fallback = f"assets/stock/art/painting_{FRAME_FALLBACK[int(key, 16) % len(FRAME_FALLBACK)]}.png"
    ccfg = (cfg or {}).get("comfy") or {}
    if os.environ.get("STUDIO_PREVIEW") or ccfg.get("mode", "auto") == "off":
        return fallback
    try:
        import comfy
        st = comfy.status(ccfg.get("url", "http://127.0.0.1:8666"))
        if not st["ok"] or not st["models"]:
            return fallback
        model = next((m for m in st["models"] if m["name"] == ccfg.get("checkpoint")), None) or st["models"][0]
        FRAME_DIR.mkdir(parents=True, exist_ok=True)
        raw = out.with_name(out.stem + "_full.png")
        raw.write_bytes(comfy.txt2img(st["url"], FRAME_PROMPT.format(x=subject), model, 512, 640,
                                      steps=int(ccfg.get("steps", 20)), cfg=float(ccfg.get("cfg", 6.5))))
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(raw),
                        "-vf", f"scale={FRAME_PX[0]}:{FRAME_PX[1]}:flags=area", str(out)], check=True)
        log(f"  framed picture: painted '{subject}'")
        return str(out.relative_to(ROOT)).replace("\\", "/")
    except Exception as e:
        log(f"  framed picture: couldn't paint '{subject}' ({e}) - a stock painting instead")
        return fallback


def frame_def(who, info, cfg, log=print):
    """A painting on an easel with a brass year plate - built, never designed (cutaways fill the screen with it)."""
    fr = info.get("frame") or {}
    img = frame_picture(fr.get("picture") or who.replace("_", " "), cfg, log)
    w, h, z = 0.9, 1.14, 1.0                         # the picture: width, height, centre height (about the middle
    #                                                  of the whole thing: the cutaway camera aims at its middle)
    b = 0.09                                         # the gilded border
    parts = [{"shape": "box", "pos": [0, 0.03, z], "size": [w + 2 * b, 0.05, h + 2 * b], "color": FRAME_GOLD},
             {"shape": "box", "pos": [0, 0.0, z], "size": [w + 0.03, 0.03, h + 0.03], "color": FRAME_DARK},
             {"shape": "box", "image": img, "pos": [0, -0.02, z], "size": [w, 0.004, h], "color": "#ffffff"},
             # the easel: two front legs, a back leg, a ledge under the frame
             {"shape": "box", "pos": [-0.38, 0.1, 0.8], "size": [0.06, 0.06, 1.62], "rot": [-6, 0, 0], "color": FRAME_DARK},
             {"shape": "box", "pos": [0.38, 0.1, 0.8], "size": [0.06, 0.06, 1.62], "rot": [-6, 0, 0], "color": FRAME_DARK},
             {"shape": "box", "pos": [0, 0.4, 0.7], "size": [0.06, 0.06, 1.45], "rot": [22, 0, 0], "color": FRAME_DARK},
             {"shape": "box", "pos": [0, -0.02, z - h / 2 - b - 0.03], "size": [w + 0.3, 0.16, 0.06], "color": FRAME_DARK}]
    d = {"kind": who, "name": who.replace("_", " "), "parts": parts, "height": round(z + h / 2 + b, 3),
         "radius": 0.6, "width": w + 2 * b, "exact": True, "on": "floor", "complex": False, "size_checked": True,
         "frame": True}
    plate = str(fr.get("plate") or "").strip()
    if plate:                                        # the brass plate on the ledge: "1477"
        pz = z - h / 2 - b - 0.11
        parts.append({"shape": "box", "pos": [0, -0.05, pz], "size": [0.42, 0.03, 0.15], "color": PLATE})
        d["sign"] = {"text": plate, "color": "#2b1d08", "x": 0.0, "y": -0.07, "z": pz, "w": 0.36, "h": 0.11}
    return d


def plain_show(ep, who, info, log=print):
    """A "[show: x]" that isn't an explainer object after all: an ordinary model stands beside her like any thing, and
    when there's nothing to show the shots go back to framing her alone (a whole video kept her at the edge of an
    empty frame, waiting beside a finger that wasn't there - 2026-12-15)."""
    info.pop("explainer", None)
    gone = bool(info["def"].get("nothing"))
    if not gone:
        info["demo"] = True
    spots = [e.get("to") for s in ep["shots"] for e in s.get("events") or [] if e.get("who") == who and e.get("to")]
    for s in ep["shots"]:
        if (s.get("show") or {}).get("who") == who:
            s.pop("show")
        if gone:
            if s.get("events"):
                s["events"] = [e for e in s["events"] if e.get("who") != who]
            if s.get("action") == "point" and s.get("at") in spots:
                s["action"] = "idle"
                s.pop("at")
    if gone:
        log(f"  cast: {who} can't be shown well - the shots frame her instead")


def flying_copy(ep, who, info, fly):
    """A pigeon that stands, flies by and lands: the fly_bys go to a cast member of their own with the flying model
    (one model for all of it beat its wings on the ground); the standing one is gone from where it takes off,
    and only there once it has come on (blender_cast shows a thing from frame 1 unless its first event brings it on).
    `takes_off`: the flying one starts where that one stands (blender_cast)."""
    name, there, flew = f"{who}_flying", bool(info.get("start")), False
    ep["cast"][name] = {**{k: v for k, v in info.items() if k not in ("start", "demo")}, "def": fly}
    for s in ep["shots"]:
        out = []
        for e in s.get("events") or []:
            do = e.get("do")
            if e.get("who") != who:
                out.append(e)
            elif do == "fly_by":
                if there:
                    out.append({"who": who, "do": "vanish", "at": e.get("at", 0.1), "duration": 0.01})
                out.append(dict(e, who=name, **({"takes_off": who} if there else {})))
                there, flew = False, True
            elif there or not flew or do not in ("vanish", "exit"):       # (what flew off can't leave again)
                if flew and not there and do not in ("appear", "enter", "crash_in", "fall"):
                    out.append({"who": who, "do": "appear", "at": e.get("at", 0.0)})
                out.append(e)
                there = do not in ("vanish", "exit", "fling") and not e.get("cutaway")
        if s.get("events"):
            s["events"] = out


def resolve_cast(ep, cfg, log=print):
    """Fill in what Blender needs for the rest of the cast: a look for people, a 3D prop for things
    (from the prop library, a built-in prop, or designed now by Ollama - a simple stand-in when it's offline)."""
    cast = ep.get("cast") or {}
    if not cast:
        return
    party_on = any(s.get("party") for s in ep.get("shots") or [])   # a party: every guest is a body that can dance
    import autodirect
    import model3d
    import propgen
    import setgen
    setting = (ep.get("set_recipe") or {}).get("description", "") or ep.get("set", "")
    comfy_cfg = cfg["comfy"] if cfg["comfy"].get("mode", "auto") != "off" else None
    import actors as AC
    # the main characters are never cast members (the AI cast step once cast "catgirl": a blocky double of her)
    flat = lambda s: re.sub(r"[^a-z0-9]+", "", str(s).lower())    # noqa: E731
    mains = set()
    for prof in [ep.get("character") or {}] + list(ep.get("co_stars") or []):
        if isinstance(prof, dict):
            mains |= {flat(n) for n in [prof.get("id"), prof.get("name"), *S.speaker_names(prof)] if n}
    for who in [w for w in cast if flat(w) in mains]:
        log(f"  cast: dropped '{who}' - that's a main character, not an extra")
        cast.pop(who)
        for s in ep["shots"]:
            if s.get("events"):
                s["events"] = [e for e in s["events"] if e.get("who") != who]
    # ("flying_pigeon" after "pigeon": it has to look like that one)
    for who, info in sorted(cast.items(), key=lambda kv: propgen.slug(kv[0]).startswith("flying_")):
        info = dict(info) if isinstance(info, dict) else {}
        if info.get("actor") and info.pop("demo", None):
            # a regular brought on as "+dragon appear object": not a little thing beside her - their real size, a
            # spot with room (production 2026-12-10: a 3 m dragon stood on her, a co-star inside it, for 40 shots)
            for s in ep["shots"]:
                for e in s.get("events") or []:
                    if e.get("who") == who and isinstance(e.get("to"), list):
                        e.pop("to")
            cast[who] = info
        if info.get("sign_text") and not info.get("def") and not info.get("model_id"):
            info["type"], info["def"] = "thing", place_sign_def(who, info["sign_text"])
            log(f"  cast: {who} (a sign saying '{info['sign_text']}')")
            cast[who] = info
            continue
        if info.get("frame") and not info.get("def") and not info.get("model_id"):
            info["type"], info["def"] = "thing", frame_def(who, info, cfg, log)
            log(f"  cast: {who} (a framed picture of {info['frame'].get('picture')}"
                + (f", plate '{info['frame'].get('plate')}')" if info["frame"].get("plate") else ")"))
            cast[who] = info
            continue
        if info.get("pet") and not info.get("def") and not info.get("model_id"):
            import pet
            info["type"], info["def"] = "thing", pet.cat_def(cfg.get("pet") or {})
            info.setdefault("scale", 1.0)          # real size (blender_cast shows small things bigger otherwise)
            log(f"  cast: {who} (her cat)")
            cast[who] = info
            continue
        if info.get("label") and not info.get("def") and not info.get("model_id"):
            import direct_story
            pk = direct_story.package_kind(who)
            info["type"], info["def"] = "thing", package_def(who, pk, str(info["label"]))
            log(f"  cast: {who} (a {pk} labelled '{info['label']}' in her hand)")
            cast[who] = info
            continue
        vk = vice_kind(who) if info.get("held") or info.get("vice") else None
        if vk and not info.get("def") and not info.get("model_id"):
            info["type"], info["def"] = "thing", vice_def(who, vk)      # a cigarette / drink: built, not designed
            log(f"  cast: {who} (a {vk} in her hand)")
            cast[who] = info
            continue
        fh = fire_height(who)
        if fh and (not info.get("def") or info["def"].get("fire")) and info.get("type") != "person":
            # "+campfire appear", "+fire enter": flames (blender_fire) on an ash patch / logs, not AI blocks
            info["type"], info["def"] = "thing", fire_def(who, fh)
            log(f"  cast: {who} (a fire, {fh} m flames)")
            cast[who] = info
            continue
        if info.get("model_id") and info.get("type") == "person" and \
                any(s.get("speaker") == who and s.get("line") for s in ep["shots"]):
            log(f"  cast: {who} speaks - an imported model can't play them (actors only), so it's left out")
            info.pop("model_id")
        if info.get("model_id") and not info.get("def"):
            # picked on Custom Video's "who and what appears" cards: that imported model plays it (people too -
            # an imported person moves as a whole and speaks with their own voice, like imported.person_def)
            import imported
            md = imported.model_def(info["model_id"], kind=propgen.slug(who), looks=info.get("looks") or who)
            if md:
                info["type"], info["def"] = "thing", md
                info.pop("look", None)
                log(f"  cast: {who} (your pick: imported model '{md.get('name')}')")
            else:
                log(f"  cast: {who} - the imported model you picked ({info['model_id']}) is gone; choosing again")
        if info.get("act"):                              # a prop that acts: built and moved by code, never by show_def
            import act as ACT
            ACT.stand(ep, who)
            info = dict(ep["cast"][who])
            info["type"], info["def"] = "thing", ACT.def_for(info["act"], ep["shots"], info)
            info["scale"] = ACT.scale(info["def"])
            log(f"  cast: {who} (a prop that acts: {info['act']}, {len(info['def']['moves'])} moves)")
            cast[who] = info
            continue
        if info.get("explainer") and not (info.get("def") or {}).get("explainer"):
            # "[show: toilet]": a model with moving parts, designed for what the narration says about it
            first = next((i for i, s in enumerate(ep["shots"]) if (s.get("show") or {}).get("who") == who), 0)
            lines = [s.get("line_src") or s.get("line") or "" for s in ep["shots"][first:first + 14]]
            info["type"] = "thing"
            info["def"] = propgen.show_def(who, info.get("looks") or "", lines, cfg.get("ollama"),
                                           log=lambda m: log("  " + m), comfy_cfg=comfy_cfg, title=ep.get("title") or "")
            if not info["def"].get("explainer"):
                plain_show(ep, who, info, log)
            cast[who] = info
            continue
        if not info.get("def") and not info.get("actor") and not info.get("generated"):
            try:                                     # "crowd", "audience", "herd of cows": imported models in a group
                import imported
                crowd = imported.crowd_def(who, info.get("looks") or "", setting) if imported.is_group(who) else None
            except Exception as exc:
                crowd = None
                log(f"  cast: no crowd for {who} ({exc.__class__.__name__})")
            if crowd:
                info["type"], info["def"] = "thing", crowd
                log(f"  cast: {who} (a crowd of {len(crowd['crowd'])}: {', '.join(sorted({m['name'] for m in crowd['crowd']}))})")
                cast[who] = info
                continue
        explicit = "type" in info                    # the video editor / script can force person or thing
        info.setdefault("type", autodirect.cast_kind(who))
        if info["type"] == "person" and who in autodirect.NOT_PEOPLE and not info.get("actor"):
            info["type"] = "thing"                   # the AI cast "the sun" as a person: it got a human body
        if info["type"] == "thing" and re.search(r"\bhumans?\b", str(info.get("looks") or ""), re.I):
            info["type"] = "person"                  # "human" is a person: a thing has no mouth, so it can't talk
            explicit = False
            log(f"  cast: {who} is a human, so it's a person (things can't talk)")
        act = AC.pick(who, info.get("actor"), person=info["type"] == "person")   # the actor who plays them
        speaks = any(s.get("speaker") == who and s.get("line") for s in ep["shots"])
        if not speaks and not info.get("actor") and not info.get("model_id") \
                and set(PW.words(who)) & PW.FRANCHISE:   # a Pikachu nobody plays: nothing (a copy is no option)
            info["type"], info["def"] = "thing", propgen.nothing_def(who, info.get("looks") or "")
            log(f"  cast: {who} is a character from a game / show - nothing is shown")
            cast[who] = info
            continue
        if info["type"] == "person" and speaks and not info.get("actor") and (not act or act.get("builtin")):
            # speaking people come from your Actors (the user): one of them, not a random imported person - those
            # are posed background figures with no animation, for people who don't speak
            side = AC.side_character(who, info.get("looks") or "")       # Generic male / female
            if side:
                act = dict(side, look={})                # random colours of their own (person_look, by name)
                info["stand_in"] = True                  # and a voice of their own
                log(f"  cast: {who} speaks, no actor's role fits - a generic actor ({side['name']}) in their own colours")
        if act and act["kind"] == "imported":        # a real model: it moves as a whole, like a thing
            info["type"] = "thing"
            info["def"] = AC.imported_def(act) or info.get("def")
            info["actor"] = act["id"]
            log(f"  cast: {who} (actor '{act['name']}', imported model)")
        elif act and not explicit:
            info["type"] = "person"                  # an actor for this name is a person
        if info["type"] == "person" and not speaks and not info.get("actor") and not party_on and (
                not act or act.get("id") == AC.GENERIC_ID or act.get("builtin")):
            # someone who doesn't speak and has no actor of your own: one of your imported people (posed background
            # figures - a woman for "mom"); a speaking one is never one of them (the user: actors only)
            import imported
            pd = imported.person_def(who, info.get("looks") or "", setting)
            if pd:
                info["type"], info["def"] = "thing", pd
                info.pop("look", None)
                log(f"  cast: {who} (imported person '{pd['name']}')")
        if info["type"] == "person":
            act = act if act and act["kind"] != "imported" else AC.side_character(who, info.get("looks") or "")
            if act.get("builtin"):
                act = dict(act, look={})                 # the built-in male / female: random colours each
            info["actor"] = act["id"]
            had_height = "height" in info             # an explicit height wins over the actor's build
            looks = " ".join(filter(None, [info.get("looks"), act.get("role")]))
            info["look"], info["height"] = person_look(who, {**info, "looks": looks, "look": act.get("look") or {}})
            if not had_height:
                info["height"] = info["height"] * float(act.get("height") or 1.0)
            if act["kind"] == "rigged":                # its own rigged .blend: animated like a character
                import closet
                stem = Path(act["model"]).stem           # one of your characters as an actor wears that one's clothes
                worn = closet.dress({"id": stem, "name": act.get("name") or who, "model": str((AC.ROOT / act["model"]).resolve()),
                                     "clothes": act.get("clothes")}, ep)
                if worn["model"] != "placeholder":       # (a base without clothes that work: the generic body plays)
                    info["actor_model"] = worn["model"]
            her_model = (ep.get("character") or {}).get("model") or ""
            if autodirect.is_self(who) and her_model not in ("", "placeholder") and Path(her_model).exists():
                # "+past_self appear ghost": her own model (a ghost style makes it pale and see-through), her voice
                info["actor_model"], info["self_of"], info["height"] = her_model, True, 1.0
                info.pop("look", None)
                log(f"  cast: {who} is her in another form - her own model")
                cast[who] = info
                continue
            log(f"  cast: {who} (person, actor '{act['name']}' [{act['kind']}], height {info['height']:.2f})")
        elif not info.get("def"):
            kind = propgen.slug(info.get("prop") or who)
            wants_generated = bool(info.get("generated"))     # the video editor's "generate its own"
            real = None if wants_generated else propgen.imported_def(kind, info.get("looks") or "", setting,
                                                                     log=lambda m: log("  " + m))
            # your own ✅ on the library's prop of this name wins over a stock / built-in one (propgen.design takes it)
            yours = (propgen.library().get(kind) or {}).get("verified") and (not real or real.get("stand_in"))
            stock = fly = None
            mine = real and (real.get("stand_in") or (real.get("model") or {}).get("id", "").startswith("made_3d"))
            does = [e.get("do") for s in ep["shots"] for e in s.get("events") or [] if e.get("who") == who]
            stands = False
            if (not real or mine) and "hold" not in does and not PW.not_a_thing(kind) \
                    and model3d.flies(who, info.get("looks") or "", does) and propgen.is_real(
                        kind, info.get("looks") or "", cfg.get("ollama"), log=lambda m: log("  " + m)):
                # it also stands somewhere: the standing one first (below), then only the fly_bys get the wings
                stands = bool(set(does) - {"fly_by", "exit", "vanish"}) \
                    and not model3d.flies(who, info.get("looks") or "")
                if not stands:
                    # in the air: the model with its wings out, beating (a standing bird slid through the sky)
                    other = next((i["def"] for w, i in cast.items() if w != who and i.get("def")
                                  and propgen.slug(w) == re.sub(r"^flying_", "", kind)), None)
                    fly = propgen.flying_def(kind, info.get("looks") or "", comfy_cfg, log=lambda m: log("  " + m),
                                             like=other) or other
            if not fly and not yours and (not real or real.get("stand_in")) and not wants_generated \
                    and kind not in setgen.PROPS:
                stock = propgen.stock_for(kind, info.get("looks") or "", log=lambda m: log("  " + m))
            if fly:
                info["def"] = fly
                log(f"  cast: {who} (the flying version)")
            elif not stock and (not real or real.get("stand_in")) and not wants_generated and kind not in setgen.PROPS \
                    and not propgen.is_real(kind, info.get("looks") or "", None if yours else cfg.get("ollama"),
                                                log=lambda m: log("  " + m)):
                info["def"] = propgen.nothing_def(kind, info.get("looks") or "")    # no stand-in for a game / an idea
                log(f"  cast: {who} isn't a real thing you could film - nothing is shown")
            elif stock:                               # a stock prop beats an imported stand-in
                info["def"] = stock
                log(f"  cast: {who} (stock prop '{stock['name']}')")
            elif real and not yours:                  # a real imported model beats both built-in and generated
                info["def"] = real
                log(f"  cast: {who} (imported model '{real['name']}')")
            elif kind in setgen.PROPS and kind not in ("hill", "water", "fence", "rug") and not wants_generated \
                    and not yours:
                info["prop"] = kind
                log(f"  cast: {who} (built-in prop '{kind}')")
            else:
                info["def"] = propgen.design(kind, info.get("looks") or who.replace("_", " "), setting,
                                             cfg.get("ollama"), log=lambda m: log("  " + m), comfy_cfg=comfy_cfg,
                                             use_imported=not wants_generated)
            if stands and info.get("def"):
                fly = propgen.flying_def(kind, info.get("looks") or "", comfy_cfg, log=lambda m: log("  " + m),
                                         like=info["def"])
                log(f"  cast: {who} (" + ("the flying version" if fly else "the same one") + " when it flies)")
                if fly:
                    flying_copy(ep, who, info, fly)
        else:
            lib_d = propgen.library().get(info["def"].get("kind") or info["def"].get("library_kind") or "")
            md = propgen.made_def(lib_d) if info["def"].get("source") != "imported" or info["def"].get("made_3d") else None
            if md:                                     # made real 3D since this video was directed
                info["def"] = md
            elif lib_d and info["def"].get("source") != "imported":    # 3D model or 2D sprite: the library decides
                info["def"] = dict(info["def"], complex=bool(lib_d.get("complex")))
            info["def"] = propgen.fix_def(propgen.slug(info.get("prop") or who), info["def"],
                                          log=lambda m: log("  " + m))      # stock rebuilt / a gone model replaced
        if info.get("form") == "sprite" and info.get("def") and info["def"].get("sprite")                 and info["def"].get("source") != "imported":
            # "Draw it" on an older video's cards: its existing picture (no new drawings - sprites are phased out)
            info["def"] = dict(info["def"], complex=True)
        cast[who] = info
    ep["cast"] = cast
    # people don't "crash in", "fall" or "fly by" (things' verbs the AI sometimes gives them): they run in - a
    # crashing-in mailman stood at the frame's edge
    for s in ep["shots"]:
        for e in s.get("events") or []:
            if (cast.get(e.get("who")) or {}).get("type") == "person" and e.get("do") in ("crash_in", "fall", "fly_by"):
                e["do"], e["run"] = "enter", True


def duck_mix(labels, dur):
    """The mix with the music + ambience bed turned down while someone talks (sidechain on the voices), so lines
    sit on top of the bed instead of fighting it. Labels: [aN] voices, [bpN] bleeps, [mus] / [ambN] the bed."""
    vox = [l for l in labels if re.match(r"\[(a|bp)\d", l)]
    bed = [l for l in labels if l == "[mus]" or l.startswith("[amb")]
    rest = [l for l in labels if l not in vox and l not in bed]
    amix = "amix=inputs={}:normalize=0:duration=longest"
    if not vox or not bed:
        return "".join(labels) + amix.format(len(labels))
    return (f"{''.join(vox)}{amix.format(len(vox))},asplit=2[vx][vk];"
            f"{''.join(bed)}{amix.format(len(bed))}[bed];"
            f"[bed][vk]sidechaincompress=threshold=0.06:ratio=2:attack=15:release=350[bd];"
            f"[vx]{''.join(rest)}[bd]{amix.format(2 + len(rest))}")


def measure_lufs(cmd, audio_chains, mix, ffmpeg, cwd):
    """The integrated loudness (LUFS) of the final sound mix, measured with ebur128 in an audio-only pass over the
    same inputs. None when it can't be measured (the render then uses no gain)."""
    try:
        args = list(cmd) + ["-filter_complex", ";".join(list(audio_chains) + [f"{mix},ebur128[m]"]), "-map", "[m]",
                            "-f", "null", "-"]
        args = [ffmpeg if i == 0 else a for i, a in enumerate(args)]
        args = [a for a in args if a not in ("-loglevel", "error")] if "-loglevel" in args else args
        r = awake.run(args, cwd=cwd, text=True, encoding="utf-8", errors="replace", timeout=300)
        m = re.findall(r"I:\s+(-?[\d.]+) LUFS", r.stderr)
        return float(m[-1]) if m and float(m[-1]) > -70 else None
    except Exception as exc:
        print(f"  (loudness not measured: {exc})")
        return None


def silences(path, ffmpeg="ffmpeg", min_len=3.0, floor=-50):
    """[(start, end)] stretches of near silence (below `floor` dB for min_len seconds or more) in a file's sound."""
    try:
        r = awake.run([ffmpeg, "-hide_banner", "-nostats", "-i", str(path), "-vn", "-af",
                       f"silencedetect=n={floor}dB:d={min_len}", "-f", "null", "-"],
                      text=True, encoding="utf-8", errors="replace", timeout=300)
    except Exception:
        return []
    starts = [float(x) for x in re.findall(r"silence_start:\s*(-?[\d.]+)", r.stderr)]
    ends = [float(x) for x in re.findall(r"silence_end:\s*(-?[\d.]+)", r.stderr)]
    return [(s, ends[k] if k < len(ends) else None) for k, s in enumerate(starts)]


def dead_air(path, last_voice, ffmpeg="ffmpeg"):
    """A silence that starts before the last line is said = the sound died mid-video (None when fine)."""
    for s, e in silences(path, ffmpeg):
        if s < last_voice - 0.5:
            return s, e
    return None


def render_mix(cmd, audio_chains, final, ffmpeg, cwd, out, last_voice):
    """The whole sound mix, in its OWN audio-only pass, to a wav (the final encode then just copies it in).
    Mixed inside the big encode, next to the slow video filters, the mix sometimes ended for good a few seconds
    in (apad then filled the rest with silence): 'What if the world signed a secret cat treaty?' went silent at 4.5 s
    in two renders out of four with the very same filters, and the same mix alone was fine every time (2026-12-02).
    Checked for dead air and made again once. Returns the wav, or None (the encode then mixes as before)."""
    args = [ffmpeg if i == 0 else a for i, a in enumerate(cmd)]
    args += ["-filter_complex", ";".join(list(audio_chains) + [final]), "-map", "[a]", "-c:a", "pcm_s16le",
             "-ar", "44100", str(out)]
    for attempt in (1, 2):
        try:
            r = awake.run(args, cwd=cwd, text=True, encoding="utf-8", errors="replace", timeout=600)
        except Exception as exc:
            print(f"  (sound mix pass failed: {exc})")
            return None
        if r.returncode != 0 or not Path(out).exists():
            print(f"  (sound mix pass failed: {r.stderr[-400:]})")
            return None
        gap = dead_air(out, last_voice, ffmpeg)
        if not gap:
            return out
        print(f"  WARNING: the sound mix went silent at {gap[0]:.1f} s (try {attempt})")
        _trace("warn", f"Sound mix silent from {gap[0]:.1f} s (try {attempt})")
    return out


def encode_with_progress(cmd, cwd, seconds, lo, hi):
    """Run the final ffmpeg pass, turning its -progress output into the job's progress bar."""
    cmd = cmd[:-1] + ["-progress", "pipe:1", "-nostats"] + cmd[-1:]
    # ffmpeg's own messages go to a log file (the progress numbers go to stdout), so a failure is readable
    log = Path(cwd) / "encode.log"
    with log.open("w", encoding="utf-8", errors="replace") as errfh:
        errfh.write("COMMAND:\n" + " ".join(f'"{c}"' if " " in c else c for c in cmd) + "\n\nFFMPEG:\n")
        errfh.flush()
        proc = subprocess.Popen(cmd, cwd=cwd, stdout=subprocess.PIPE, stderr=errfh, text=True,
                                encoding="utf-8", errors="replace")
        last = 0.0
        for line in proc.stdout:
            if line.startswith("out_time_ms=") or line.startswith("out_time_us="):
                try:
                    t = int(line.split("=", 1)[1]) / 1e6
                except ValueError:
                    continue
                frac = min(1.0, t / max(0.1, seconds))
                if frac - last >= 0.02:
                    last = frac
                    report(lo + (hi - lo) * frac, f"Encoding the video ({int(frac * 100)}%)")
        rc = proc.wait()
    fc = next((cmd[k + 1] for k, c in enumerate(cmd[:-1]) if c == "-filter_complex"), "")
    _trace("ffmpeg", f"ffmpeg: the look, captions and sound {'done' if rc == 0 else 'FAILED'}",
           command=" ".join(f'"{c}"' if " " in c else c for c in cmd), filters=fc.replace(";", ";\n"),
           exit_code=rc, log=log.read_text(encoding="utf-8", errors="replace")[-6000:] if rc else "")
    if rc != 0:
        tail = log.read_text(encoding="utf-8", errors="replace")[-3000:]
        print(f"ffmpeg failed (exit {rc}). Full log: {log}\n{tail}")
        raise subprocess.CalledProcessError(rc, cmd[:3])


def set_exists(sid):
    import catalog
    import setgen
    return sid in catalog.SETS or setgen.recipe_path(sid) is not None


PREVIEW = {"storyboard": {"res": [216, 384], "fps": 2}, "rough": {"res": [270, 480], "fps": 12},
           "blender": {"res": [540, 960], "fps": 24},    # built, not rendered: opened in the open Blender (--shot)
           "3d": {"res": [216, 384], "fps": 30}}         # built, only the place of --shot: the editor's 3D view (shot_export.py)


def preview_sets(ep, log=print):
    """A quick preview never makes a set: "auto", "new:<place>" and missing ids become the closest set you
    already have (by name words, else the Cafe). Nothing is written back to the episode file."""
    import autodirect
    import catalog
    sets = catalog.all_sets()

    def pick(sid):
        sid = str(sid or "")
        if sid and sid != "auto" and set_exists(sid):
            return sid
        if sid == "auto":
            place = re.sub(r"^(what if|how does|how do|why is|why do|what does|how can|what happens if)\s+", "",
                           str(ep.get("title") or "").strip(" ?!."), flags=re.I)
        else:
            place = sid[4:] if sid.startswith("new:") else sid.replace("_", " ")
        got = autodirect.match_set(place or "cafe", sets, "reuse") if place else "cafe"
        got = got if not got.startswith("new:") and set_exists(got) else "cafe"
        log(f"  preview: '{sid}' isn't made yet - showing it in {got} (the real render makes it)")
        return got

    ep["set"] = pick(ep.get("set") or "cafe")
    for shot in ep["shots"]:
        if shot.get("set"):
            shot["set"] = pick(shot["set"])


def write_storyboard(ep, timing, frames_dir, out_dir):
    """One still from the middle of every shot + storyboard.json (what each shot is) for the preview popup."""
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("shot_*.png"):
        old.unlink()
    shots = []
    for i, (shot, tm) in enumerate(zip(ep["shots"], timing["shots"])):
        if not tm:
            continue
        k, on = tm["n"] // 2, shot.get("visual_on") or {}
        if on.get("pop"):                                  # its picture is up by then, popped in
            k = min(max(k, math.ceil((on["t0"] + 0.25) * timing["fps"])), tm["n"] - 1)
        f = tm["f0"] + max(0, k)
        src = frames_dir / f"f_{f:04d}.png"
        if not src.exists():
            have = sorted(frames_dir.glob("f_*.png"))
            src = have[min(len(have) - 1, f - 1)] if have else None
        img = f"shot_{i + 1:02d}.png"
        if src:
            shutil.copyfile(src, out_dir / img)
        shots.append({"n": i + 1, "image": img if src else "", "line": shot.get("line", ""),
                      "camera": shot.get("camera", ""), "move": shot.get("move", ""),
                      "action": shot.get("action", ""), "expression": shot.get("expression", ""),
                      "set": shot.get("set") or ep.get("set", ""), "speaker": shot.get("speaker", ""),
                      "cutaway": shot.get("cutaway", ""), "seconds": round(float(shot.get("duration", 0)), 1)})
    (out_dir / "storyboard.json").write_text(json.dumps({"title": ep.get("title", ""), "time": time.time(),
                                                         "shots": shots}, indent=1), encoding="utf-8")
    return out_dir / "storyboard.json"


def resolve_scenes(ep, ep_path=None, log=print):
    """Shots can move to another set ("set" on the shot). "new:<idea>" (or an id that doesn't exist yet) makes
    that set now - once per idea - and the chosen ids are written back into the episode file, so the next
    render reuses them instead of generating again."""
    if ep.get("set") == "auto" or (str(ep.get("set", "")).startswith("new:")) or \
            (ep.get("set") and not set_exists(str(ep["set"]))):        # the video's own set
        import autodirect
        import make_set
        asked = ep["set"]
        if asked == "auto":
            sid, place = autodirect.auto_set(ep.get("title"), "reuse", log=log, template=ep.get("template"))
            log(f"  set from the title: {place} -> {sid}")
        else:
            sid = str(ep["set"])
        if not set_exists(sid):
            idea = sid[4:] if sid.startswith("new:") else sid.replace("_", " ")
            log(f"  making the video's set: {idea}")
            report(0.02, f"Making the set: {idea[:40]}")
            quiet(True)
            try:
                sid = make_set.create_set(idea, log=lambda m: log("    " + m), style=ep.get("set_style"))["id"]
            finally:
                quiet(False)
        ep["set"] = sid
        if ep_path and Path(ep_path).exists():
            try:
                disk = json.loads(Path(ep_path).read_text(encoding="utf-8-sig"))
                if disk.get("set") == asked:           # (not a place chosen on the page in the meantime)
                    disk["set"] = sid
                    S.write_json(ep_path, disk)
            except Exception as exc:
                log(f"  (couldn't save the set id into the episode: {exc})")
    want = {}
    for i, shot in enumerate(ep["shots"]):
        sid = shot.get("set")
        if not sid or set_exists(str(sid)):
            continue
        idea = str(sid)[4:] if str(sid).startswith("new:") else str(sid).replace("_", " ")
        want.setdefault(idea.strip(), []).append(i)
    if not want:
        return
    import make_set
    made = {}
    for idea, idxs in want.items():
        log(f"  scene change: making a new set for '{idea}' (shots {', '.join(str(i + 1) for i in idxs)})")
        report(0.03, f"Making a set: {idea[:40]}")
        quiet(True)
        try:
            rec = make_set.create_set(idea, log=lambda m: log("    " + m), style=ep.get("set_style"))
        finally:
            quiet(False)
        for i in idxs:
            made[ep["shots"][i]["set"]] = rec["id"]
            ep["shots"][i]["set"] = rec["id"]
        log(f"  -> new set '{rec['name']}' ({rec['id']}) - it's in your Sets now")
    if ep_path and Path(ep_path).exists():          # remember the choice
        try:
            disk = json.loads(Path(ep_path).read_text(encoding="utf-8-sig"))
            for shot in disk.get("shots", []):       # by what they ask for, never by number: minutes have passed
                if shot.get("set") in made:
                    shot["set"] = made[shot["set"]]
            S.write_json(ep_path, disk)
        except Exception as exc:
            log(f"  (couldn't save the new set ids into the episode: {exc})")


BOOKEND_S = {"start": 1.3, "end": 1.6}       # seconds of the silent shot in her room


def home_bookends(ep, cfg):
    """Settings home.bookend (an episode's own `home_bookend` wins): a short silent shot of her in her room at the
    start ("start": a wide look round, the title over it) and / or the end ("end": she waves bye, the end card over
    it). Not when the video is set in her room anyway, for the desktop / phone looks, or twice."""
    mode = ep.get("home_bookend", (cfg.get("home") or {}).get("bookend", "")) or ""
    shots = ep.get("shots") or []
    if mode not in ("start", "end", "both") or not shots or ep.get("set") == "home" or ep.get("desktop") \
            or ep.get("template") == "pov" \
            or any(s.get("bookend") for s in shots) or any(s.get("phone") for s in shots):
        return 0
    import catalog
    if "home" not in catalog.all_sets():          # hidden on the Sets page
        return 0
    base = {"line": "", "set": "home", "bookend": True, "sfx": "", "expression": "happy", "start": "center"}
    added = 0
    if mode in ("start", "both") and not shots[0].get("teaser"):    # the cold open is the opening
        shots.insert(0, {**base, "camera": "wide", "move": "push_in", "action": "look_around",
                         "duration": BOOKEND_S["start"]})
        if not shots[1].get("set"):
            shots[1]["set"] = ep.get("set", "cafe")
        shots[1].setdefault("start", ep.get("start"))     # the video's own first place keeps its start mark
        added += 1
    if mode in ("end", "both") and not any(s.get("void") for s in shots):     # (the Void: nothing after it but the dark)
        shots.append({**base, "camera": "medium", "move": "static", "action": "wave", "duration": BOOKEND_S["end"]})
        added += 1
    return added


TRIP_S = 1.6           # seconds a fall needs: she hits the floor at 0.95, bounces, lies there


ARRIVE_S = 1.7         # seconds a co-star needs to walk in: before their own line, or in the shot they come on in


def resolve_entrances(ep):
    """Shot "entrance" {co-star: "away" | "in"} from the shots' "arrive", over the whole video: each place is built by
    itself. An episode without one is left as it is."""
    import direct_places
    here = {c["id"] for c in ep.get("co_stars") or []}
    for who, k in direct_places.entrances(ep["shots"]).items():
        if who in here:
            for s in ep["shots"][:k]:
                s.setdefault("entrance", {})[who] = "away"
            ep["shots"][k].setdefault("entrance", {})[who] = "in"


def arrival_wait(shot, lead):
    """Seconds the line waits longer than `lead` for a co-star who walks in on their own words."""
    return max(0.0, ARRIVE_S - lead) if (shot.get("entrance") or {}).get(shot.get("speaker")) == "in" else 0.0


def hold_arrivals(shots):
    """A co-star walks in while someone else finishes a line: its last shot lasts long enough for the walk (the voice of an
    earlier one runs on)."""
    for s, after in zip(shots, [*shots[1:], {}]):
        last = s.get("beat_group") is None or s["beat_group"] != after.get("beat_group")
        if last and "in" in (s.get("entrance") or {}).values():
            s["duration"] = max(float(s.get("duration", 2.0)), ARRIVE_S)


def hold_falls(shots):
    """A line with a fall in it runs on until she has landed ("Oops!" cut away while she was still in the air). Only
    the line's last shot gets longer: its voice is one take."""
    run = 0.0
    for i, s in enumerate(shots):
        line = s.get("beat_group")
        if line is None or not i or shots[i - 1].get("beat_group") != line:
            run = 0.0
        dur = float(s.get("duration", 2.0))
        if run or s.get("action") == "trip" or any(e.get("do") == "trip" for e in s.get("events") or []):
            run += dur
        last = line is None or i + 1 == len(shots) or shots[i + 1].get("beat_group") != line
        if last and 0 < run < TRIP_S:
            s["duration"] = round(dur + TRIP_S - run, 3)


def stuck_walks(ep, log=print):
    """A walk off with no way out of the frame in its place (blender_void.off_mark: the room's side walls, the things
    along them) goes before the timing: no line held for a walk that can't happen. Where she stands: the mark she last
    walked to, else the start mark. Never on a game map: its walls are only known in Blender."""
    import catalog
    shots = ep.get("shots") or []
    k = next((i for i, s in enumerate(shots) if s.get("walk_off")), None)
    if k is None or k + 1 >= len(shots) or not shots[k + 1].get("empty") \
            or (shots[k].get("set") or ep.get("set")) != ep.get("set"):
        return
    rec = ep.get("set_recipe") or {}
    marks = rec.get("marks") or (catalog.SETS.get(ep.get("set")) or {}).get("marks") or {}
    at = next((s["to"] for s in reversed(shots[:k + 1]) if s.get("action") in catalog.MOVE_ANIMS and s.get("to")),
              ep.get("start") or "center")
    her = at if isinstance(at, (list, tuple)) else marks.get(at) or (0.0, 0.0)
    room = rec.get("room") if rec.get("indoor") and not rec.get("map") else None
    blocks = [(p["pos"][0] - 0.6 * p.get("scale", 1.0), p["pos"][0] + 0.6 * p.get("scale", 1.0),
               p["pos"][1] - 0.6 * p.get("scale", 1.0), p["pos"][1] + 0.6 * p.get("scale", 1.0))
              for p in (rec.get("surround") or {}).get("props") or [] if p.get("pos")]
    if not rec.get("map") and blender_void.off_mark((float(her[0]), float(her[1])), float(room[0]) / 2 if room else 0.0,
                                                    blocks):
        return                                # (a game map's walls are only known in Blender: no walk off there)
    shots[k].pop("walk_off")
    shots.pop(k + 1)
    shots[k + 1].pop("walk_in", None)
    log(f"  the walk off on line {k + 1}: no way out of the frame here - she stays")


def hold_walks(shots):
    """A method fake-out's walk off (blender_void): her line runs on while she walks out, and on the line she comes back
    her voice waits until she's in."""
    W = blender_void.WALK_S
    for s, after in zip(shots, [*shots[1:], {}]):
        if s.get("walk_off") and after.get("empty") or s.get("walk_in"):
            s["duration"] = round(float(s.get("duration", 2.0)) + W, 3)
        if s.get("walk_in"):
            s["lead"] = round(float(s.get("lead") or 0.0) + W, 3)


def place_void(shots):
    """The Void's moment (shot "void" {share}) in seconds from its shot's start, "void_t": the word at that share of the
    line as it is said (a translation too), from the voice's word times, else spread over the talk."""
    for s in shots:
        if not isinstance(s.get("void"), dict):
            continue
        words = re.sub(r"\[[^\]]*\]", "", str(s.get("line") or "")).split()
        share = min(1.0, max(0.0, float(s["void"].get("share") or 0.0)))
        wt = sentence_text.word_times(s, len(words)) if words else None
        at = wt[min(len(words) - 1, int(share * len(words) + 0.5))] if wt else share * float(s.get("talk") or 0.0)
        s["void_t"] = round(float(s.get("lead") or 0.0) + at, 3)


def measured(tm):
    """What Blender measured in a shot (relative frames: no offset), for the timing.json of several scenes."""
    return {h: tm[h] for h in ("head", "face", "land", "visual", "act", "act_box", "hand_up", "camera_lost") if h in tm}


def make_visuals(ep, ep_path=None, log=print, title=(0, 0)):
    """Pictures on cue (visuals.py): drawn or found again, and when each is seen. A found file goes back into the episode at
    ep_path (None = don't), with the kind it turned out to be, so the next render and the editor have it. title: title_time."""
    shots = ep["shots"]
    for s in shots:
        s.pop("visual_on", None)
        if "visual" in s and not (isinstance(s["visual"], dict) and isinstance(s["visual"].get("kind"), str)):
            del s["visual"]
    had = [(s, dict(s["visual"])) for s in shots if "visual" in s]
    if not had:
        return
    import visuals
    report(0.29, "Getting the pictures ready")
    places, multi = {}, several(ep)

    def recipe_of(sid):
        """The place as Blender gets it: the one embedded already, or (several places) segment_episode's own."""
        if not multi:
            return ep.get("set_recipe")
        if sid not in places:
            places[sid] = place_recipe(ep, sid)
        return places[sid]
    try:
        on = visuals.surfaces(ep, recipe_of, log, title)
        visuals.prepare(ep, log, on)
        visuals.set_times(shots, on, title, log)
        visuals.film(shots)
        if not multi:
            visuals.stand_by(ep, shots)
    except Exception as exc:                           # never ends a render
        log(f"  (no pictures: {exc.__class__.__name__}: {str(exc)[:120]})")
        for s in shots:
            s.pop("visual_on", None)
    if not ep_path:
        return
    # by what it shows, never by index (her room's shot moves them all, the user may be editing); the one sentence a picture
    # was refused for must not get it from another: then neither is written, the list of pictures still knows it
    what = lambda v: json.dumps([v.get(k) for k in ("kind", "subject", "word", "file")])      # noqa: E731
    found = {}
    try:
        for s, was in had:
            now = s.get("visual") or {}
            found.setdefault(what(was), []).append((now.get("kind"), now.get("file")))
        new = {k: v[0] for k, v in found.items() if all(x == v[0] for x in v) and v[0][1] not in (None, json.loads(k)[3])}
        if not new:
            return
        disk, wrote = json.loads(Path(ep_path).read_text(encoding="utf-8-sig")), False
        for s in disk["shots"]:
            v = s.get("visual")
            if isinstance(v, dict) and what(v) in new:
                v["kind"], v["file"] = new[what(v)]
                wrote = True
        if wrote:
            S.write_json(ep_path, disk)
    except Exception as exc:
        log(f"  (couldn't save the pictures into the episode: {exc})")


def segments(ep):
    """Consecutive shots that share a set -> one Blender pass each: [(set_id, [shot indexes])]."""
    out = []
    for i, shot in enumerate(ep["shots"]):
        sid = shot.get("set") or ep.get("set", "cafe")
        if out and out[-1][0] == sid:
            out[-1][1].append(i)
        else:
            out.append((sid, [i]))
    return out


def several(ep):
    """Is it rendered place by place (segment_episode)?"""
    segs = segments(ep)
    return len(segs) > 1 or segs[0][0] != ep.get("set", "cafe")


def segment_episode(ep, sid, idxs, first):
    """A sub-episode for one set: its own set, start mark, and the shots that happen there."""
    import catalog
    sub = {k: v for k, v in ep.items() if k not in ("set_recipe", "shots")}
    sub["set"] = sid
    embed_set(sub)
    marks = list((sub.get("set_recipe") or {}).get("marks") or catalog.SETS.get(sid, {}).get("marks") or {"center": 0})
    start = ep["shots"][idxs[0]].get("start")
    if not start:
        start = ep.get("start") if first and sid == ep.get("set") else ("center" if "center" in marks else marks[0])
    sub["start"] = start if start in marks else ("center" if "center" in marks else marks[0])
    shots = []
    air = (sub.get("set_recipe") or {}).get("air")
    motion = (sub.get("set_recipe") or {}).get("motion", "float")
    for i in idxs:
        sh = dict(ep["shots"][i])
        if sh.get("to") and sh["to"] not in marks:
            sh.pop("to")
            if sh.get("action") in ("walk_to", "run_to", "sneak_to"):
                sh["action"] = "idle"
        falling = air and motion == "fall"            # skydiving: every shot is the falling pose
        if air and not sh.get("actions") and (falling or sh.get("action", "idle") in (
                "idle", "walk_to", "run_to", "sneak_to", "turn", "trip")):
            sh["action"] = "fall" if motion == "fall" else "float"      # no ground: fall or float instead
            sh.pop("to", None)
        shots.append(sh)
    sub["shots"] = shots
    if any(i.get("act") for i in (ep.get("cast") or {}).values() if isinstance(i, dict)):
        import act
        sub["cast"] = act.in_place(ep["cast"], idxs)
    if any(s.get("visual_on") for s in ep["shots"]):
        import visuals
        try:
            visuals.stand_by(sub, [s for s in ep["shots"] if (s.get("set") or ep.get("set", "cafe")) == sid])
        except Exception as exc:                       # never ends a render
            print(f"  (she keeps her place in {sid}: {exc.__class__.__name__}: {str(exc)[:120]})")
    return sub


# Sitting and lying need something to sit / lie on (the user, 2026-12-06: "people laying on the floor instead of bed
# and sitting on floor instead of a chair"). Before Blender each sit / lie down shot gets the set's own furniture
# (shot "on": Blender puts her on the nearest one); a set without any keeps her standing - unless the line is about
# the floor ("on the grass", "a picnic blanket").
LIE_FURNITURE = ["bed", "sofa", "couch", "futon", "mattress", "bench", "hammock"]
SIT_FURNITURE = ["chair", "armchair", "sofa", "couch", "loveseat", "settee", "bench", "stool", "throne", "swing", "bed"]
FLOOR_WORDS = re.compile(r"\b(floor|ground|grass|lawn|rug|carpet|sand|beach|blanket|picnic|snow|dirt|mat|"
                         r"cushion|beanbag|bean bag)\b", re.I)
BUILTIN_FURNITURE = {"park": {"bench"}, "cafe": set()}
NOT_SEAT = {"cat", "dog", "pet", "flower", "sea", "river", "doll", "dollhouse", "bird", "hamster", "toy", "mini",
            "high", "baby", "bunk", "car", "side", "lab", "judge", "greenhouse"}      # the same list as blender_build.NOT_SEAT
COUCH_SET = "r_living_room"                 # a ready place with a couch, for couch dates set where there's none


def set_furniture(sid):
    """The furniture words of a set's props ("st_office_chair__blue" -> office, chair)."""
    import catalog
    if sid in catalog.SETS:
        return set(BUILTIN_FURNITURE.get(sid, set()))
    sub = {"set": sid}
    try:
        embed_set(sub)
    except (SystemExit, Exception):
        return set()
    out = set()
    for pr in (sub.get("set_recipe") or {}).get("props") or []:
        k = str(pr.get("kind", "")).split("__")[0]
        for pre in ("imp_", "st_", "souv_"):
            if k.startswith(pre):
                k = k[len(pre):]
        parts = [w for w in k.replace("_pc", "").split("_") if w]
        if not NOT_SEAT & set(parts):            # a cat bed / flower bed / toy chair isn't her furniture
            out.update(parts)
    return out


SEATED_ACTS = {"sit", "lie_down", "kneel", "kneel_place"}


def furniture_poses(ep, log=print):
    """Each sit / lie down shot -> the set's furniture to do it on (shot "on"), else the floor when the line says so,
    else standing (idle). Couch-date shots (shot "seat") have their own seat."""
    have, said = {}, {}
    for s in ep["shots"]:
        g = s.get("beat_group")
        said[g] = f"{said.get(g, '')} {s.get('line_src') or s.get('line') or ''}"
    stood = 0
    couch = {"sofa", "couch", "loveseat", "settee", "bench", "bed"}
    moved = 0
    for s in ep["shots"]:                             # a couch date where there's no sofa (a supermarket, a pirate
        if not s.get("seat") or s.get("seat") == "desk" or s.get("cutaway"):     # ship - 2026-12-06): it moves to
            continue                                                         # the living room; the Desk has its chair
        sid = s.get("set") or ep.get("set", "cafe")
        if sid not in have:
            have[sid] = set_furniture(sid)
        if not have[sid] & couch and sid != COUCH_SET and set_exists(COUCH_SET):
            for x in ep["shots"]:                     # every shot names its set before one of them moves
                x.setdefault("set", ep.get("set", "cafe"))
            s["set"] = COUCH_SET
            moved += 1
    if moved and ep["shots"][0].get("set") == COUCH_SET:
        ep["set"] = COUCH_SET
        ep.pop("set_recipe", None)
        embed_set(ep)
    if moved:
        log(f"  {moved} couch shot(s) moved to {COUCH_SET}: that set has no sofa")
    for s in ep["shots"]:                             # the macro camera sits at standing eye height: on a sitting /
        if (s.get("action") in SEATED_ACTS or s.get("seat")) and s.get("camera") == "macro":   # lying one it filmed
            s["camera"] = "closeup"                   # her hand (production shortest-day video, 2026-12-13)
    for s in ep["shots"]:
        act = s.get("action")
        if act not in ("sit", "lie_down") or s.get("seat") or s.get("cutaway"):
            continue
        sid = s.get("set") or ep.get("set", "cafe")
        if sid not in have:
            have[sid] = set_furniture(sid)
        wants = ([s["on"]] if s.get("on") else []) + (LIE_FURNITURE if act == "lie_down" else SIT_FURNITURE)
        got = next((w for w in wants if w in have[sid]), None)
        if got:
            s["on"] = got
            continue
        s.pop("on", None)
        text = said.get(s.get("beat_group")) if s.get("beat_group") is not None else s.get("line")
        if FLOOR_WORDS.search(text or ""):
            continue                                  # "lying on the grass": the floor is right
        s["action"] = "idle"
        stood += 1
    if stood:
        log(f"  {stood} sit / lie down shot(s) stand instead: nothing to sit or lie on in that set")
    return stood


def embed_set(ep):
    """Generated sets (sets/<id>.json) travel inside the resolved episode so Blender can build them."""
    import catalog
    sid = ep.get("set", "cafe")
    if sid in catalog.SETS:
        return
    import setgen
    path = setgen.recipe_path(sid)            # sets/<id>.json, or a ready-made place (assets/ready_sets)
    if not path:
        sys.exit(f"Unknown set '{sid}' (no sets/{sid}.json)")
    if sid == "home":                         # her room: the hand-built room (fresh) + her souvenirs
        import home
        recipe = home.load()
    else:
        recipe = json.loads(path.read_text(encoding="utf-8-sig"))
    recipe["textures"] = {k: str((ROOT / v).resolve()) for k, v in (recipe.get("textures") or {}).items()
                          if (ROOT / v).exists()}
    if recipe.get("custom_props"):            # AI props: the library's latest form; stock props rebuilt
        import propgen
        lib = propgen.library()
        for k, d in list(recipe["custom_props"].items()):
            md = propgen.made_def(lib.get(k))
            if md:                                    # made real 3D on the Assets page: every set gets the model
                recipe["custom_props"][k] = md
                continue
            if k in lib and lib[k].get("source") != "imported":   # Assets page edits reach every set using it,
                # including 3D model <-> 2D sprite (complex)
                recipe["custom_props"][k] = d = {**d, "complex": bool(lib[k].get("complex")),
                                                 **{f: lib[k][f] for f in ("sprite", "sprite_aspect", "height", "width",
                                                                           "on", "looks") if f in lib[k]}}
            recipe["custom_props"][k] = propgen.fix_def(k, recipe["custom_props"][k], lib,
                                                        log=lambda m: print("  " + m))   # stock / gone models
    # a ready place looks a little different from video to video (ready_sets.vary: mirrored, other furniture / wall
    # colours) - not your edited copy, not her room; an episode's own "set_variant" wins (0 = as built)
    if not recipe.get("ready") and (S.load_settings().get("sets") or {}).get("made_look", True):
        import ready_sets                     # made sets / maps: the ready places' lights, shadows and materials
        ready_sets.dress_made(recipe)
    if recipe.get("ready") and sid != "home" and path.parent != ROOT / "sets":
        import ready_sets
        cfg_sets = S.load_settings().get("sets") or {}
        if isinstance(ep.get("neon"), dict) and ep["neon"].get("place") == sid:   # a method video's night with a sign
            # (method.neon_for), only in the place it was made for: segment_episode copies "neon" to every place
            ready_sets.add_neon(recipe, ep["neon"])
        if isinstance(ep.get("dress"), dict) and ep["dress"].get("place") == sid:   # the things its script names (dress.plan)
            ready_sets.dress(recipe, ep["dress"])
        n = ep.get("set_variant")
        if n is None and isinstance(ep.get("set_variants"), dict) and type(ep["set_variants"].get(sid)) is int:
            n = ep["set_variants"][sid]       # (something was moved in it by hand: it stays this way round, byhand.py)
        if n is None and cfg_sets.get("ready_variants", True):
            n = ready_sets.variant_of(ep.get("title") or "", sid)
        if n:
            ready_sets.vary(recipe, n)
    import full_rooms
    ep["set_recipe"] = full_rooms.furnish(recipe)    # things along the walls the wide shot never sees


# --------------------------------------------------------------------------- output language
MALE_VOICE_WORDS = ("Guy", "Christopher", "Ryan", "Andrew", "William", "Eric", "Davis", "Tony", "Jason", "Brian",
                    "Roger", "Steffan", "Leonas", "Thomas", "Liam", "Connor", "Mitchell", "Prabhat")


def out_language(ep, cfg):
    import catalog
    lang = str(ep.get("language") or cfg.get("language") or "en")
    if lang not in catalog.LANGUAGES:
        print(f"  (unknown language '{lang}' - the video stays in English)")
        lang = "en"
    return lang


def language_voice(voice, lang, shot=None, ep=None):
    """The voice that speaks `lang`. English: unchanged. Others: an Edge voice of that language, female or male like
    the voice it replaces (the main character is female unless her profile says "gender": "male")."""
    import catalog
    if lang == "en":
        return voice
    L = catalog.LANGUAGES[lang]
    name = str(voice.get("name") or "")
    sp = (shot or {}).get("speaker")
    main = not sp
    prof = (ep or {}).get("character") if main else next((c for c in (ep or {}).get("co_stars") or [] if c["id"] == sp), None)
    gender = str((prof or {}).get("gender") or "").lower()
    if gender not in ("male", "female"):
        male = ((voice.get("engine") == "edge" and any(w in name for w in MALE_VOICE_WORDS))
                or (voice.get("engine") == "kokoro" and name[1:2] == "m"))        # Kokoro ids: am_ / bm_ = male
        gender = "male" if male else "female"
    out = {"engine": "edge", "name": L[gender], "rate": "+8%" if gender == "female" else "+0%",
           "pitch": "+15Hz" if gender == "female" else "+0Hz"}
    if voice.get("engine") == "edge":
        out.update({k: voice[k] for k in ("rate", "pitch") if k in voice})
    if voice.get("shift"):
        out["shift"] = voice["shift"]
    return out


def voice_for(ep, cfg, shot):
    """Global < speaker's character < episode < shot voice, then switched to the video's language."""
    return language_voice(line_voice(speaker_voice(ep, cfg, shot), shot), ep.get("_language", "en"), shot, ep)


def translation_units(ep, cfg):
    """What gets translated: [(english text, [shot indexes])] for the spoken lines (a line split into beats is one
    unit), plus the words on the pictures on cue, the title and the end card text (no shots)."""
    import visuals
    units, seen = [], set()
    for i, s in enumerate(ep["shots"]):
        if not s.get("line") or i in seen:
            continue
        g = s.get("beat_group")
        idx = [j for j, t in enumerate(ep["shots"]) if g is not None and t.get("beat_group") == g and t.get("line")] \
            if g is not None else [i]
        seen.update(idx)
        units.append((" ".join(ep["shots"][j]["line"] for j in idx), idx))
    branding = S.deep_merge(cfg["branding"], ep.get("branding", {}))
    units += [(t, []) for t in (ep.get("title"), branding.get("end_text")) if t]
    have = {t for t, _ in units}
    units += [(t, []) for t in dict.fromkeys(t for s in ep["shots"] for t in visuals.texts(s.get("visual"))) if t not in have]
    return units


def translations_for(ep, cfg, lang, texts, log=print):
    """{english: translated} for `texts`: the episode's own (checked by hand on the Create page) first, then the
    cache (build/translations.json), then Ollama for the rest (added to the cache)."""
    import catalog
    import llm
    cache_file = ROOT / "build" / "translations.json"
    try:
        cache = json.loads(cache_file.read_text(encoding="utf-8-sig"))
    except Exception:
        cache = {}
    mine = ((ep.get("translations") or {}).get(lang) or {})
    mem = {**cache.get(lang, {}), **{k: v for k, v in mine.items() if isinstance(v, str) and v.strip()}}
    todo = list(dict.fromkeys(t for t in texts if t not in mem))
    if todo:
        o = cfg["ollama"]
        name = catalog.LANGUAGES[lang]["name"]
        log(f"  translating {len(todo)} line(s) into {name} with {o['model']}...")
        new = dict(zip(todo, llm.translate_lines(o["url"], o["model"], todo, name)))
        mem.update(new)
        cache.setdefault(lang, {}).update(new)
        S.write_json(cache_file, cache)
    return {t: mem[t] for t in texts}


def translate_episode(ep, cfg, lang, log=print):
    """Put the spoken lines, title and end card into `lang` (English stays in shot["line_src"] for sound-effect
    triggers). A line split into beats is translated as one sentence, then shared out over its beats. Translations
    are cached in build/translations.json, so a re-render says exactly the same words."""
    import catalog
    L = catalog.LANGUAGES[lang]
    import visuals
    all_units = translation_units(ep, cfg)
    extra = {t for s in ep["shots"] for t in visuals.texts(s.get("visual"))}
    try:
        try:
            mem = translations_for(ep, cfg, lang, [t for t, _ in all_units], log)
        except Exception:
            if not extra:
                raise
            needed = translation_units({**ep, "shots": [{k: v for k, v in s.items() if k != "visual"} for s in ep["shots"]]}, cfg)
            mem = translations_for(ep, cfg, lang, [t for t, _ in needed], log)      # a picture's word never stops the video
    except Exception as exc:
        sys.exit(f"Can't make the video in {L['name']}: translating needs Ollama ({exc.__class__.__name__}: "
                 f"{str(exc)[:160]}). Start Ollama, or set the language to English.")
    branding = S.deep_merge(cfg["branding"], ep.get("branding", {}))
    for text, idx in [u for u in all_units if u[1]]:
        words = mem[text].split()
        weights = [len(ep["shots"][j]["line"].split()) for j in idx]
        total, at = sum(weights) or 1, 0
        for k, j in enumerate(idx):               # beats get the translated words in proportion to the English ones
            n = len(words) - at if k == len(idx) - 1 else max(1, round(len(words) * weights[k] / total))
            n = min(n, len(words) - at - (len(idx) - 1 - k))       # leave at least a word for each later beat
            ep["shots"][j]["line_src"] = ep["shots"][j]["line"]
            ep["shots"][j]["line"] = " ".join(words[at:at + max(1, n)]) if at < len(words) else ""
            at += max(1, n)
    for a, b, _ in visuals.lines(ep["shots"]):
        visual = ep["shots"][a].get("visual")
        if visuals.texts(visual):
            ep["shots"][a]["visual"] = visuals.translated(visual, mem, " ".join(s.get("line") or "" for s in ep["shots"][a:b]))
            if not ep["shots"][a]["visual"]:
                del ep["shots"][a]["visual"]
                log(f"  [pictures] shot {a + 1}: its words have no translation, so it isn't shown")
    if ep.get("title"):
        ep["title"] = mem[ep["title"]]
    if branding.get("end_text"):
        ep["branding"] = {**(ep.get("branding") or {}), "end_text": mem[branding["end_text"]]}
    log(f"  language: {L['name']} - lines, title and end card translated")


def say(text, char_id, out, ffmpeg, voice=None):
    """Voice test: speak one line in a character's voice (or `voice`, an actor's) -> out (wav)."""
    cfg = S.load_settings()
    if not voice:
        prof = S.load_character(char_id or cfg["active_character"])
        voice = S.layered_voice(cfg["voice"], prof.get("voice"))
    out.parent.mkdir(parents=True, exist_ok=True)
    prefetch_local([(text, voice)], ROOT / "build" / "tts_cache")
    secs = tts(text, out, voice, ffmpeg, ROOT / "build" / "tts_cache")
    print(f"Done: {out} ({secs:.1f}s, {voice.get('engine')} voice)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("episode", type=Path, nargs="?")
    ap.add_argument("--no-tts", action="store_true", help="skip voice; estimate line timing instead")
    ap.add_argument("--no-render", action="store_true", help="reuse frames from the last render")
    ap.add_argument("--redo-shots", default="",
                    help="k:camera,... - render just these shots again with that camera (the check's own fix pass)")
    ap.add_argument("--full-render", action="store_true",
                    help="render the frames again even when the picture looks unchanged (normally they're reused)")
    ap.add_argument("--fresh-voice", action="store_true", help="regenerate voice lines instead of using the cache")
    ap.add_argument("--say", metavar="TEXT", help="voice test: speak TEXT in a character's voice")
    ap.add_argument("--character", help="character id for --say (default: active character)")
    ap.add_argument("--out", type=Path, help="output file for --say")
    ap.add_argument("--voice", help="a voice as JSON for --say (an actor's), instead of a character's")
    ap.add_argument("--no-keyword", action="store_true", help="make output/<name>_nokw.mp4 from the last full "
                    "render: without the comment keyword line and its end card (for platforms without the auto-reply)")
    ap.add_argument("--preview", choices=sorted(PREVIEW), help="quick look before the full render: storyboard "
                    "(one still per shot, no voice) or rough (small moving video with the voice, plain look); "
                    "nothing new is made (sets, props, animations) - stand-ins are used; blender = build the "
                    "scenes and open --shot N in the Blender that's open (MCP for Blender add-on); 3d = only build the place "
                    "of --shot N, for the editor's 3D view, without what was moved by hand: the view adds that itself")
    ap.add_argument("--by-hand", action="store_true", help="with --preview 3d: with what was moved by hand (shot_measure.py)")
    ap.add_argument("--shot", type=int, default=0, help="with --preview blender / 3d: the shot to open (0-based)")
    args = ap.parse_args()
    global FRESH, AUDIO_LEAD, TAIL_PAD
    FRESH = args.fresh_voice
    cfg = S.load_settings()
    AUDIO_LEAD, TAIL_PAD = float(cfg["audio"]["lead"]), float(cfg["audio"]["tail_pad"])

    ffmpeg = tool("ffmpeg", "FFMPEG")
    if any(not (sfxlib.BUILTIN / f"{n}.wav").exists() for n in sfxlib.SLOTS):   # first run / new built-in sounds
        sfxlib.generate_builtin(ffmpeg)
    if args.say:
        return say(args.say, args.character, args.out or ROOT / "output" / "voice_test.wav", ffmpeg,
                   json.loads(args.voice) if args.voice else None)
    if not args.episode:
        ap.error("give an episode file (or --say TEXT)")
    if args.redo_shots or args.no_keyword or args.no_render:    # the finished render's picture: no new models
        import propgen
        propgen.MAKING.update(off="this pass only repeats a finished render", repeat=True)      # repeat: visuals.draw
    blender = tool("blender", "BLENDER", BLENDER_DEFAULT)
    ep = json.loads(args.episode.read_text(encoding="utf-8-sig"))
    asked, before = copy.deepcopy(ep), []         # before: what the picture hung on, for the 3D view's key (shot_export)
    name = slug(args.episode.stem)

    def remember(e):
        if not (args.preview or args.no_keyword or args.no_render or ep.get("_no_render")):
            import shot_export
            try:
                before.append((e, shot_export.video_key(e)))
            except (SystemExit, Exception):           # (then key_at_render fails the same way, or gives no key)
                before.append((e, None))
    remember(asked)
    if args.preview:
        os.environ["STUDIO_PREVIEW"] = "1"        # propgen: stand-in props, no look checks or drawings
        if args.preview in ("storyboard", "3d"):
            args.no_tts = True
        args.no_render = False
        ep.pop("_no_render", None)
        if args.preview == "3d" and not args.by_hand:
            ep = byhand.without(ep)
        if args.preview in ("blender", "3d"):
            ep["_no_render"] = True               # the .blend files are the point: no frames
    kw_kept = None
    if args.no_keyword:                           # the copy without the comment keyword (keyword_copy)
        import igreply
        drop = set(igreply.keyword_shots(ep))
        kw_kept = [i for i in range(len(ep["shots"])) if i not in drop]
        kw_main = ROOT / "build" / name
        try:
            kw_timing = json.loads((kw_main / "timing.json").read_text(encoding="utf-8-sig"))
        except Exception:
            sys.exit("No full render of this video to copy (build/<name>/timing.json is missing).")
        if len(kw_timing["shots"]) != len(ep["shots"]) or not frames_complete(kw_main, kw_main / "frames"):
            sys.exit("The last render doesn't match the episode's shots any more - render it again first.")
        ep["shots"] = [ep["shots"][i] for i in kw_kept]
        ep.pop("cta", None)
        name = name + igreply.NOKW
    build = ROOT / "build" / (name + ("__3d" if args.preview == "3d" else "__preview" if args.preview else ""))
    audio_dir, frames_dir = build / "audio", build / "frames"
    audio_dir.mkdir(parents=True, exist_ok=True)
    redo_undo(build)                              # a redo of the check was stopped: back to the render before it
    t0 = time.time()
    report(0.01, "Getting ready")

    prof = resolve_character(ep, cfg)
    ep["character"] = prof
    resolve_co_stars(ep, cfg)
    keep_outfits(ep, None if args.preview or args.no_keyword else args.episode)
    look0 = S.deep_merge(S.deep_merge(cfg["look"], S.LOOK_PRESETS.get(ep.get("look_preset") or "", {})),
                         ep.get("look", {}))
    if look0.get("hd_res") and not ep.get("render_res"):       # a smooth look (HD Anime): bigger, anti-aliased
        ep["render_res"] = list(look0["hd_res"])
        ep["samples"] = int(look0.get("samples") or 8)
    elif not ep.get("samples"):
        # 4 samples: at 1 the edges, hair and soft shadows crawled from frame to frame (2026-12-15); the pixel size is
        # the same. Looks with sharp pixels (Toy Box) keep the crunchy 1-sample edges.
        ep["samples"] = int(look0.get("samples") or (1 if look0.get("sharp_pixels") else 4))
    # camera options from the look (2026-12-05): they change the frames, so they go into the episode Blender reads
    # (and the picture key) - the rest of the look is the ffmpeg pass
    for k in ("dof", "glide", "soft_light"):
        if look0.get(k):
            ep[k] = True
    if pickup_rings_on(ep, cfg):     # glowing pickup rings + name tags under demo things (blender_cast, in the frames)
        ep["pickup_rings"] = True
    ep.setdefault("render_res", [cfg["render"]["width"], cfg["render"]["height"]])
    ep.setdefault("fps", cfg["render"]["fps"])
    if args.preview:
        ep["render_res"], ep["fps"] = list(PREVIEW[args.preview]["res"]), PREVIEW[args.preview]["fps"]
        preview_sets(ep)
    resolve_scenes(ep, None if args.preview or args.no_keyword else args.episode)
    import desk
    desk.calm_if_serious(ep)                  # a Desk video whose topic turned serious: told calm (the file stays as it is)
    real_sounds(ep, ffmpeg)
    if home_bookends(ep, cfg):
        print("  her room: a short shot there at the " + ("start and end" if sum(1 for s in ep["shots"] if s.get("bookend")) > 1
                                                     else "start" if ep["shots"][0].get("bookend") else "end"))
    if args.preview:                          # (--shot counts the episode's own shots, not her room's at the ends)
        args.shot = ([i for i, s in enumerate(ep["shots"]) if not s.get("bookend")][args.shot:] or [0])[0]
    ep.setdefault("simple", bool((cfg.get("story") or {}).get("simple", True)))   # Story mode: fewer extras
    import pet
    pet.add_to_episode(ep, cfg)               # her cat, only in her room (Characters -> Her room and cat)
    embed_set(ep)
    remember(json.loads(args.episode.read_text(encoding="utf-8-sig")))      # (with the places and outfits it found)
    stuck_walks(ep)                           # a method fake-out's walk off that can't leave the frame here
    if any(h.get("kind") in overlays.HEAD_KINDS for s in ep["shots"] for h in s.get("hud") or []):
        ep["_head_track"] = True              # Blender writes where the heads are on screen (HP bar, risk dial)
    resolve_cutaways(ep)
    resolve_animations(ep)
    furniture_poses(ep)                       # sit on a chair / lie on a bed the set has - never on the bare floor
    resolve_cast(ep, cfg)
    drop_weak_cutaways(ep)
    resolve_entrances(ep)
    if not args.preview and not args.no_keyword:  # facts stated in the video, checked in its source and on Wikipedia (review.py reports them)
        import factcheck as FC
        if FC.applies(ep, cfg):
            FC.check_episode(ep, build)
    ep["_language"] = out_language(ep, cfg)
    if args.preview in ("storyboard", "3d"):
        ep["_language"] = "en"                    # no voice, so the English lines are enough
    if ep["_language"] != "en":
        report(0.05, "Translating")
        translate_episode(ep, cfg, ep["_language"])
    print(f"Character: {prof['name']}  ({'placeholder' if prof['model'] == 'placeholder' else Path(prof['model']).name})")

    # 1. voice + timing: global default < character voice < episode voice < shot voice
    wavs = []
    n_lines = sum(1 for s in ep["shots"] if s.get("line"))
    report(0.06, f"Recording the voice ({n_lines} lines)")
    # beats of one script line (shot "beat_group") are voiced ONCE, as one take; each beat then takes the share
    # of the recording its words take (by word length), so the picture cuts on the beats while the voice runs on
    groups = {}
    for i, s in enumerate(ep["shots"]):
        if s.get("beat_group") is not None:
            groups.setdefault(s["beat_group"], []).append(i)
    grouped = {j for idx in groups.values() for j in idx}
    def group_text(idx):
        return " ".join(ep["shots"][j]["line"] for j in idx if ep["shots"][j].get("line"))
    if not args.no_tts:
        items = [(group_text(idx), voice_for(ep, cfg, ep["shots"][idx[0]]))
                 for idx in groups.values()]
        items += [(s["line"], voice_for(ep, cfg, s)) for i, s in enumerate(ep["shots"])
                  if s.get("line") and i not in grouped]
        prefetch_local(items, ROOT / "build" / "tts_cache")
    shares, group_total = {}, {}
    for g, idx in groups.items():                       # one recording per line, cut into shares for its beats
        first = ep["shots"][idx[0]]
        text = group_text(idx)
        if args.no_tts:
            total = 0.33 * len(text.split()) + 0.3
        else:
            wav = audio_dir / f"line_{idx[0]:02d}.wav"
            total = tts(text, wav, voice_for(ep, cfg, first), ffmpeg,
                        ROOT / "build" / "tts_cache")
            if (cfg.get("sfx") or {}).get("auto", True):
                total = room_to_knock(ep, idx, text, wav, total)
            wavs.append((idx[0], wav))
        weights = [sum(len(w) + 2 for w in ep["shots"][j].get("line", "").split()) or 1 for j in idx]
        marks = None if args.no_tts else word_starts(text, wav, total)
        if marks:
            # each beat starts when its first word is said, so the cut lands on the voice
            k, firsts = 0, []
            for j in idx:
                firsts.append(k)
                k += len(ep["shots"][j].get("line", "").split())
            b0 = [0.0] + [marks[min(k, len(marks) - 1)] - 0.05 for k in firsts[1:]]
            b1 = b0[1:] + [total]
            for n_, j in enumerate(idx):
                shares[j] = max(0.25, b1[n_] - b0[n_])
                nw = len(ep["shots"][j].get("line", "").split())
                ep["shots"][j]["word_t"] = [round(max(0.0, m - b0[n_]), 3) for m in marks[firsts[n_]:firsts[n_] + nw]]
            scale = total / sum(shares[j] for j in idx)    # the 0.25 s floor can't make the line longer
            for j in idx:
                shares[j] *= scale
        else:
            for j, wt in zip(idx, weights):
                shares[j] = total * wt / sum(weights)
                ep["shots"][j].pop("word_t", None)
        group_total[g] = total
        print(f"  beats {idx[0]}-{idx[-1]}: one line, {total:.1f}s in {len(idx)} beats")
    react = {}                    # shot -> (wav, seconds): her reaction sound, the line waits for it
    if not args.no_tts and (cfg.get("audio") or {}).get("reactions", True):
        for i, shot in enumerate(ep["shots"]):
            r = shot.get("react")
            if r not in REACT_TEXT or shot.get("speaker") not in (None, "", "main"):
                continue
            if ((cfg.get("audio") or {}).get("reaction_sounds") or {}).get(r, True) is False:
                continue                      # this one is switched off (Settings -> Sound & voice)
            wav = audio_dir / f"react_{i:02d}.wav"
            try:
                secs = tts(REACT_TEXT[r], wav, voice_for(ep, cfg, shot), ffmpeg, ROOT / "build" / "tts_cache")
                react[i] = (wav, min(1.3, sound_length(wav, ffmpeg, float(secs)) + 0.05))
                print(f"  shot {i}: her reaction '{r}' ({react[i][1]:.2f}s)")
            except Exception as exc:                 # a reaction never stops the video
                print(f"  (no reaction sound for shot {i}: {exc.__class__.__name__})")
    for i, shot in enumerate(ep["shots"]):
        # breathing room: a calm intro before the first line and a hold after the last one
        intro = float(cfg["audio"].get("intro", 0.7)) if i == 0 else 0.0
        extra = react[i][1] + REACT_GAP if i in react else 0.0      # the reaction plays first, then the line
        if i in react:
            shot["react_at"] = round(AUDIO_LEAD + intro, 3)
        extra += arrival_wait(shot, AUDIO_LEAD + intro + extra)
        outro = float(cfg["audio"].get("outro", 1.3)) if i == len(ep["shots"]) - 1 else 0.0
        brand = cta_brand(S.deep_merge(cfg["branding"], ep.get("branding", {})), ep)
        if outro and brand.get("end_text"):
            # the end card shows for the last end_seconds: hold long enough that it comes after her last word
            # (it covered the last line's captions in every video of a series)
            outro = max(outro, float(brand.get("end_seconds", 2.0)) + 0.3)
        if i in grouped:
            g = shot["beat_group"]
            idx = groups[g]
            talk = shares[i]
            first, last = i == idx[0], i == idx[-1]
            shot["talk"] = round(talk, 3)
            shot["lead"] = round(AUDIO_LEAD + intro + extra, 3) if first else 0.0    # the line's voice starts once, here
            dur = talk + (AUDIO_LEAD + intro + extra if first else 0.0) + (TAIL_PAD + outro if last else 0.0)
            shot["duration"] = round(dur, 3)
            if first:
                print(f"  shot {i}: beat line {group_total[g]:.1f}s")
            report(0.10 + 0.18 * (i + 1) / max(1, len(ep["shots"])), f"Voice line {i + 1}/{len(ep['shots'])}")
            continue
        talk = 0.0
        if shot.get("line"):
            if args.no_tts:
                talk = 0.33 * len(shot["line"].split()) + 0.3
            else:
                wav = audio_dir / f"line_{i:02d}.wav"
                talk = tts(shot["line"], wav, voice_for(ep, cfg, shot), ffmpeg,
                           ROOT / "build" / "tts_cache")
                if (cfg.get("sfx") or {}).get("auto", True):
                    talk = room_to_knock(ep, [i], shot["line"], wav, talk)
                wavs.append((i, wav))
                marks = word_starts(shot["line"], wav, talk)
                if marks:
                    shot["word_t"] = marks
                else:
                    shot.pop("word_t", None)
            print(f"  shot {i}: line {talk:.1f}s")
            report(0.10 + 0.18 * (i + 1) / max(1, len(ep["shots"])), f"Voice line {i + 1}/{len(ep['shots'])}")
        shot["talk"] = round(talk, 3)
        shot["lead"] = round(AUDIO_LEAD + intro + extra, 3)
        shot["duration"] = max(float(shot.get("duration", 2.0)), AUDIO_LEAD + talk + TAIL_PAD) + intro + outro + extra
    share_mouth(ep["shots"], wavs, groups)
    hold_falls(ep["shots"])
    hold_arrivals(ep["shots"])
    hold_walks(ep["shots"])
    place_void(ep["shots"])
    make_visuals(ep, None if args.preview or args.no_keyword or args.no_render or args.redo_shots else args.episode,
                 title=title_time(ep, cfg))
    ep["audio_lead"] = AUDIO_LEAD
    wavs += [(f"r{i}", w) for i, (w, _) in sorted(react.items())]       # her reactions go into the voice mix
    resolved = build / "resolved.json"
    redo = {int(k): c for k, c in (x.split(":", 1) for x in args.redo_shots.split(",") if ":" in x)}
    redo = {k: c for k, c in redo.items() if 0 <= k < len(ep["shots"]) and not byhand.held_in(ep["shots"][k], "camera")}      # (by hand: not changed)
    segs, redo_file = segments(ep), build / "redo.json"
    key_file, pkey = build / "picture.key", picture_key(ep)
    asked_key = pkey                              # the picture the episode asks for, before the check's cameras
    finished = key_file.read_text(encoding="utf-8").strip() if key_file.exists() else ""
    kept = {} if redo or args.full_render else redone_cameras(build, pkey)
    patch = bool(redo) and len(segs) == 1 and frames_complete(build, frames_dir) and same_episode(build, ep)
    if patch:                                     # the other shots' frames stay
        redo_aside(build, sorted(redo))
    if redo or kept:
        for k, cam in (redo or kept).items():     # the check's fix pass: a straight-on camera, still
            ep["shots"][k].update(camera=cam, move="static")
            ep["shots"][k].pop("zoom", None)      # (the old camera's: a waist view at a scare's zoom is a chin)
        pkey = picture_key(ep)
    resolved.write_text(json.dumps(ep, indent=2), encoding="utf-8")

    # which video the scene is of, for the editor's 3D view (shot_export.py): kept beside it once it's rendered
    vkey_file, vkey = build / "video.key", ""
    if not (args.preview or args.no_keyword or args.no_render or ep.get("_no_render")):
        import shot_export
        try:
            vkey = shot_export.key_at_render(args.episode, asked, ep, before)
        except (SystemExit, Exception) as exc:    # never stops a render: the view builds its own scene then
            print(f"  (no key for the 3D view: {exc.__class__.__name__}: {str(exc)[:120]})")

    # 2. Blender
    expected = sum(round(float(s.get("duration", 2.0)) * int(ep.get("fps", 24))) for s in ep["shots"])
    # the picture unchanged since the last render (only sound / text changed): its frames are reused, no Blender
    if args.no_keyword:                           # the main render's frames, cut and held (no Blender)
        keyword_frames(kw_main, build, kw_timing, kw_kept, ep, int(kw_timing["fps"]))
        args.no_render = True
    if (not args.no_render and not args.full_render and not redo and not ep.get("_no_render") and finished == pkey
            and frames_complete(build, frames_dir)):
        print("The picture is the same as the last render (only sound or text changed) - reusing its frames, "
              "Blender skipped (--full-render renders them again)")
        report(0.88, "Reusing the last render's frames")
        if vkey:
            vkey_file.write_text(vkey, encoding="utf-8")
        args.no_render = True
    if not args.no_render:
        key_file.unlink(missing_ok=True)          # a render that fails half-way never leaves a matching key
        vkey_file.unlink(missing_ok=True)
        # 🔁 an interrupted render of this same picture (a reboot, a stop): its frames are kept and Blender renders
        # only the missing ones (partial.key = the picture being rendered; a scene that finished has done.key)
        part_file, wkey = build / "partial.key", picture_key(ep, steady=False)    # (her shelf as it is right now)
        resume = (not args.full_render and not redo and not ep.get("_no_render") and part_file.exists()
                  and part_file.read_text(encoding="utf-8").strip() == wkey)
        if not kept:
            redo_file.unlink(missing_ok=True)
        if patch:                                     # only these shots' frames are gone: Blender draws what's missing
            print(f"Rendering shots {', '.join(str(k + 1) for k in sorted(redo))} again with a straight-on camera "
                  "(the check found her hidden or the frame mostly empty)")
            resume = True
        elif resume:
            print("🔁 Carrying on an interrupted render of the same picture - frames already made are kept")
        else:
            if frames_dir.exists():
                shutil.rmtree(frames_dir)
            for old in build.glob("scene*/done.key"):
                old.unlink(missing_ok=True)
            if not ep.get("_no_render"):
                build.mkdir(parents=True, exist_ok=True)
                part_file.write_text(wkey, encoding="utf-8")
        ep["_resume_frames"] = resume
        multi = several(ep)
        print("Rendering in Blender..." + (f" ({len(segs)} scenes: {' -> '.join(s for s, _ in segs)})" if multi else ""))
        merged, offset = {"fps": None, "total_frames": 0, "shots": [None] * len(ep["shots"])}, 0
        for gi, (sid, idxs) in enumerate(segs):
            if args.preview == "3d" and args.shot not in idxs:
                continue
            seg_dir = build / f"scene{gi}" if multi else build
            seg_dir.mkdir(parents=True, exist_ok=True)
            seg_json = seg_dir / "resolved.json"
            sub = segment_episode(ep, sid, idxs, gi == 0) if multi else ep
            seg_json.write_text(json.dumps(sub, indent=2), encoding="utf-8")
            seg_frames = seg_dir / "frames" if len(segs) > 1 else frames_dir      # (one place: nothing to join)
            done_file = seg_dir / "done.key"
            if multi and resume and done_file.exists() and done_file.read_text(encoding="utf-8").strip() == wkey \
                    and (seg_dir / "timing.json").exists():
                tm = json.loads((seg_dir / "timing.json").read_text(encoding="utf-8-sig"))   # finished before the stop
                for k, i in enumerate(idxs):
                    merged["shots"][i] = {"f0": tm["shots"][k]["f0"] + offset, "n": tm["shots"][k]["n"], "set": sid}
                    merged["shots"][i].update(measured(tm["shots"][k]))
                merged["fps"] = tm["fps"]
                offset += tm["total_frames"]
                print(f"  scene {gi + 1}/{len(segs)}: {sid} - already rendered before the stop")
                continue
            if multi and seg_frames.exists() and not resume:
                shutil.rmtree(seg_frames)
            if resume and not patch:
                _drop_last_frame(seg_frames)            # the frame being written when it stopped may be broken
            log = seg_dir / "blender.log"
            label = f"Rendering scene {gi + 1}/{len(segs)}" if multi else "Rendering frames"
            _trace("plan", f"Shots sent to Blender{f' (scene {gi + 1}: {sid})' if multi else ''}",
                   set=sid, shots=[{k: v for k, v in s.items() if k not in ("word_t", "mouth")} for s in sub["shots"]],
                   cast=sub.get("cast"), render=f"{sub.get('render_res') or ''} @ {sub.get('fps') or ''} fps")
            bt0 = time.time()
            with FrameWatcher([frames_dir, seg_frames], expected, 0.30, 0.88, label):
                code, text = run_blender(blender, seg_json, seg_frames, log, seg_dir / "scene.blend")
            notes = [ln for ln in text.splitlines() if ln.startswith("[") or "warn" in ln.lower() or "Error" in ln]
            _trace("blender", f"Blender {'built' if code == 0 else 'FAILED on'} "
                              f"{'scene ' + str(gi + 1) + ': ' if multi else ''}{sid} "
                              f"({len(list(seg_frames.glob('f_*.png')))} frames, {time.time() - bt0:.0f} s)",
                   seconds=round(time.time() - bt0, 1), exit_code=code, log_file=str(log),
                   notes="\n".join(notes), log=text[-20000:])
            check_only = bool(ep.get("_no_render"))      # a build check: scene + timing.json, no frames
            if code != 0 or "Traceback" in text or (not check_only and not any(seg_frames.glob("f_*.png"))):
                print(text[-4000:])
                sys.exit(f"Blender failed - full log: {log}")
            if not multi:
                break
            tm = json.loads((seg_dir / "timing.json").read_text(encoding="utf-8-sig"))
            frames_dir.mkdir(parents=True, exist_ok=True)
            for f in sorted(seg_frames.glob("f_*.png")) if seg_frames != frames_dir else ():    # renumber into one continuous sequence
                n = int(f.stem[2:])
                f.replace(frames_dir / f"f_{offset + n:04d}.png")
            done_file.write_text(wkey, encoding="utf-8")         # 🔁 this scene is finished (kept on a resume)
            for k, i in enumerate(idxs):
                merged["shots"][i] = {"f0": tm["shots"][k]["f0"] + offset, "n": tm["shots"][k]["n"], "set": sid,
                                      "scene": gi, "lf0": tm["shots"][k]["f0"]}   # where it is in scene<gi>/scene.blend
                merged["shots"][i].update(measured(tm["shots"][k]))
            merged["fps"] = tm["fps"]
            offset += tm["total_frames"]
            print(f"  scene {gi + 1}/{len(segs)}: {sid} ({tm['total_frames']} frames)")
        if multi:
            merged["total_frames"] = offset
            (build / "timing.json").write_text(json.dumps(merged, indent=2), encoding="utf-8")
        if ep.get("_no_render"):
            print(f"Build check done (_no_render: no frames, no video) - {build / 'timing.json'}")
            if args.preview == "blender":
                import blender_live
                blend, f0 = blender_live.open_shot(build, args.shot)
                print(f"Opened shot {args.shot + 1} in Blender: {blend} at frame {f0 + 1}")
            return
        if not patch or finished == asked_key:        # these frames belong to this picture (reused next time)
            if redo:
                S.write_json(redo_file, {"key": asked_key, "shots": redo})
            key_file.write_text(pkey, encoding="utf-8")
        part_file.unlink(missing_ok=True)
        if vkey:
            vkey_file.write_text(vkey, encoding="utf-8")
        _forget_redo(build)
        for old in build.glob("scene*/done.key"):
            old.unlink(missing_ok=True)
    if not (build / "timing.json").exists():
        sys.exit("No earlier render to reuse (build/<episode>/timing.json is missing) - render it in full first.")
    timing = json.loads((build / "timing.json").read_text(encoding="utf-8-sig"))
    if args.no_render and len(timing["shots"]) != len(ep["shots"]):
        sys.exit(f"The last render had {len(timing['shots'])} shots but the episode now has {len(ep['shots'])} - "
                 "the shots changed, so it needs a full render (re-applying the look only works on the same shots).")
    fps, total = timing["fps"], timing["total_frames"]
    if args.preview == "storyboard":
        sb = write_storyboard(ep, timing, frames_dir, ROOT / "output" / "previews" / name)
        report(1.0, "Done")
        print(f"Storyboard done in {time.time() - t0:.0f}s -> {sb}")
        return

    # 3. captions + ffmpeg
    res = ep.get("render_res", [216, 384])
    cap = S.deep_merge(cfg["captions"], ep.get("captions", {}))
    br = cfg.get("brainrot") or {}
    if ep.get("brainrot") and br.get("one_word_captions", True):
        cap["group"] = 1                       # brain rot mode: one word at a time, like the reference video
    if ep.get("brainrot") and br.get("highlight", True):
        cap["highlight_words"] = br.get("words") or []          # the bank's words show in their own colour
        cap["highlight_color"] = br.get("highlight_color") or "#ffe14d"
    bleep = bool(ep.get("bleep", (cfg.get("audio") or {}).get("bleep", False)))
    cap_shots = ([dict(s, line=censor(s["line"])) if s.get("line") else s for s in ep["shots"]] if bleep
                 else ep["shots"])
    ep["_phone_hf"] = phone_overlays(ep, cap_shots, timing)
    brand = cta_brand(S.deep_merge(cfg["branding"], ep.get("branding", {})), ep)
    stickers = ()
    import templates                              # a kind without sound words in its two extras: none (2026-12-10)
    if cap.get("stickers", True) and (not ep.get("template") or "stickers" in templates.extras(ep["template"])):
        try:
            heard = lambda e, t, sx: episode_sounds(e, cap_shots, t, res, cap, brand, sx)       # noqa: E731
            stickers = overlays.sound_stickers(ep, timing, S.deep_merge(cfg["sfx"], ep.get("sfx", {})), heard,
                                               sfxlib.all_slots, sfxlib.word_rx)
        except Exception as exc:                   # never stops a render
            print(f"  (sound stickers skipped: {exc})")
    write_captions(build / "captions.ass", ep, cap_shots, timing, res, cap, brand, stickers)
    sentences = sentence_text.is_on(cap)          # its own transitions: no dark flash, no wipe blobs
    out_dir = ROOT / "output" / ("previews" if args.preview else "")
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / (f"{name}_rough.mp4" if args.preview else f"{name}.mp4")
    # look = global settings < episode preset < episode overrides
    look = S.deep_merge(cfg["look"], S.LOOK_PRESETS.get(ep.get("look_preset") or "", {}))
    look = S.deep_merge(look, ep.get("look", {}))
    if args.preview:                              # a rough cut: colours kept, the slow filters left out
        look.update(blur=0, fringe=0, bloom=0, scanlines=0, grain=0, vignette=0)
    cmd = [ffmpeg, "-y", "-nostdin", "-hide_banner", "-loglevel", "error", "-framerate", str(fps), "-i", "frames/f_%04d.png"]
    n_in = 1
    pre = low_res_chain(look)
    fc = []
    src = "[0:v]"
    fsp = fisheye_spans(ep["shots"], timing)
    if fsp:                                    # fisheye shots: the picture bulges (before captions and the look)
        fc += fisheye_filters(fsp, res[0], res[1], src, "[fe]")
        src = "[fe]"
    dsp = desk_spans(ep, ep["shots"], timing)
    if dsp:                                    # a desktop video: the picture inside a window on a wallpaper
        import desktop
        wall = build / "desk_wall.png"
        subprocess.run(desktop.wallpaper_cmd(ffmpeg, res[0], res[1], wall), check=True)
        cmd += ["-loop", "1", "-t", f"{total / fps + 0.5:.3f}", "-i", str(wall)]
        fc += desktop.filters(dsp, res[0], res[1], src, f"[{n_in}:v]", "[dk]")
        src, n_in = "[dk]", n_in + 1
    import phone
    psp = phone.spans(ep["shots"], timing["shots"], fps)
    if psp:                                    # phone mode: a dimmed lock screen, the home screen's wallpaper
        wall_in = None
        if any(s["screen"] == "home" for s in psp):
            pwall = build / "phone_wall.png"
            subprocess.run(phone.wallpaper_cmd(ffmpeg, res[0], res[1], pwall), check=True)
            cmd += ["-loop", "1", "-t", f"{total / fps + 0.5:.3f}", "-i", str(pwall)]
            wall_in, n_in = f"[{n_in}:v]", n_in + 1
        fc += phone.filters(psp, res[0], res[1], src, wall_in, "[ph]")
        src = "[ph]"
    if ep.get("_phone_hf"):                    # lock screens drawn by HyperFrames, over the dimmed picture
        import hyperphone
        cmd += hyperphone.inputs(ep["_phone_hf"], timing["fps"])
        fc += hyperphone.filters(ep["_phone_hf"], n_in, res[0], res[1], src, "[phf]")
        src, n_in = "[phf]", n_in + len(ep["_phone_hf"])
    v = (src + (pre + "," if pre else "")                                  # tint, dither, colour depth
         + "subtitles=captions.ass,"                                           # text at low res
         + "".join(f + "," for f in transitions.smear_filters(sentence_cuts(ep, ep["shots"], timing, cap), fps))
         + f"scale={OUT_W}:{OUT_H}:flags=neighbor")                            # chunky pixels
    if look["blur"] and not look.get("sharp_pixels"):
        v += f",gblur=sigma={look['blur']}"
    if look["fringe"]:
        v += f",rgbashift=rh={-look['fringe']}:bh={look['fringe']}:edge=smear"
    b, w = look["black"], look["white"]
    v += (f",eq=saturation={look['saturation']}:contrast={look['contrast']},"
          f"colorlevels=romin={b[0]}:gomin={b[1]}:bomin={b[2]}:romax={w[0]}:gomax={w[1]}:bomax={w[2]},"
          "format=gbrp")
    bloom = float(look.get("bloom") or 0)
    if bloom > 0:   # glow: blurred copy of the bright parts, screened on top
        v += (f",split[base][glow];[glow]curves=all='0/0 0.6/0.1 1/1',gblur=sigma=28[glowb];"
              f"[base][glowb]blend=all_mode=screen:all_opacity={min(1.0, bloom):.2f},format=gbrp")
    v += "[graded]"
    fc.append(v)
    last = "[graded]"
    if look["scanlines"]:
        cmd += ["-loop", "1", "-t", f"{total / fps + 0.5:.3f}", "-i", str(scanline_png(ROOT / "build" / "scanlines.png", ffmpeg))]
        # both inputs must be planar RGB, or multiply runs on YUV chroma and tints everything green
        fc.append(f"[{n_in}:v]format=gbrp[mask]")
        fc.append(f"{last}[mask]blend=all_mode=multiply:shortest=1[scan]")
        last, n_in = "[scan]", n_in + 1
    # blurred foreground wipes: a soft brown blob sweeps across the frame at each marked cut (no sound)
    wipes = [(tm["f0"] - 1) / fps for s, tm in zip(ep["shots"], timing["shots"])
             if s.get("wipe") and tm and not sentences]
    if wipes:
        blob = build / "wipe_blob.png"
        subprocess.run([ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i",
                        "color=c=black:s=1080x1920,format=rgba,geq=r='107':g='74':b='51':"
                        "a='255*exp(-3*((X-540)*(X-540)/230400+(Y-960)*(Y-960)/490000))'",
                        "-frames:v", "1", str(blob)], check=True)
        cmd += ["-i", str(blob)]
        bi, n_in = n_in, n_in + 1
        fc.append(f"[{bi}:v]format=rgba,split={len(wipes)}" + "".join(f"[bw{k}]" for k in range(len(wipes))))
        D = 0.5
        for k, T in enumerate(wipes):
            fc.append(f"{last}[bw{k}]overlay=x='W-(t-{T:.3f})*(W+w)/{D}':y=0:"
                      f"enable='between(t,{T:.3f},{T + D:.3f})'[wp{k}]")
            last = f"[wp{k}]"
    tail = (flash_filters(flash_times(ep["shots"], timing["shots"], fps, ep.get("template")), fps)
            if look.get("line_flash") and not sentences else [])
    if look["grain"]:
        tail.append(f"noise=alls={look['grain']}:allf=t")
    if look["vignette"]:
        tail.append("vignette=angle=PI/6")
    dur = total / fps
    fade = float(cfg["audio"].get("fade", 0.35))
    if fade > 0:
        tail += [f"fade=t=in:st=0:d={fade}", f"fade=t=out:st={max(0, dur - fade):.3f}:d={fade}"]
    tail += ["fps=30", "format=yuv420p"]
    fc.append(f"{last}{','.join(tail)}[v]")
    labels, beeps = [], []
    for k, (i, wav) in enumerate(wavs):
        cmd += ["-i", str(wav)]
        if isinstance(i, str):                    # ("r3", wav): her reaction before shot 3's line
            j = int(i[1:])
            delay = int(((timing["shots"][j]["f0"] - 1) / fps + float(ep["shots"][j].get("react_at", AUDIO_LEAD))) * 1000)
        else:
            delay = int(((timing["shots"][i]["f0"] - 1) / fps + float(ep["shots"][i].get("lead", AUDIO_LEAD))) * 1000)
        mute = ""
        if bleep and not isinstance(i, str):
            s0 = ep["shots"][i]
            text = (" ".join(ep["shots"][j]["line"] for j in groups[s0["beat_group"]] if ep["shots"][j].get("line"))
                    if s0.get("beat_group") is not None and s0["beat_group"] in groups else s0.get("line", ""))
            spans = bleep_spans(text, wav, wav_seconds(wav))
            if spans:
                mute = ("volume=0:enable='" + "+".join(f"between(t,{a:.3f},{b:.3f})" for a, b in spans) + "',")
                beeps += [(delay / 1000 + a, b - a) for a, b in spans]
                print(f"  shot {i}: {len(spans)} word(s) bleeped")
        fc.append(f"[{n_in}:a]{mute}adelay={delay}:all=1[a{k}]")
        labels.append(f"[a{k}]")
        n_in += 1
    for k, (at, ln) in enumerate(beeps):           # the beep over each muted swear word
        cmd += ["-f", "lavfi", "-t", f"{ln:.3f}", "-i", f"sine=frequency={BEEP_HZ}:sample_rate=44100"]
        fc.append(f"[{n_in}:a]volume={BEEP_VOLUME},afade=t=out:st={max(0.0, ln - 0.02):.3f}:d=0.02,"
                  f"adelay={int(at * 1000)}:all=1[bp{k}]")
        labels.append(f"[bp{k}]")
        n_in += 1
    # music: quiet bed (default 5%), fades in and out
    music = ep.get("music", cfg["audio"].get("default_music")) or None
    if music and not (ROOT / music).exists():
        print(f"  (music file {music} not found - no music)")
        music = None
    if music:
        mf = float(cfg["audio"].get("music_fade", 1.5))
        cmd += ["-stream_loop", "-1", "-t", f"{dur + 0.5:.3f}", "-i", str((ROOT / music).resolve())]
        fc.append(f"[{n_in}:a]atrim=0:{dur:.3f},volume={ep.get('music_volume', cfg['audio']['music_volume'])},"
                  f"afade=t=in:d={mf},afade=t=out:st={max(0, dur - mf):.3f}:d={mf}[mus]")
        labels.append("[mus]")
        n_in += 1
        print(f"  music: {Path(music).name}")
    # sound effects (per shot) and a background ambience loop
    sx = S.deep_merge(cfg["sfx"], ep.get("sfx", {}))
    played = Counter()
    for k, (slot, at, vol) in enumerate(sorted(episode_sounds(ep, cap_shots, timing, res, cap, brand, sx), key=lambda o: o[1])):
        sound = sfxlib.path_for(slot, played[slot])
        played[slot] += 1
        cmd += ["-i", str(sound)]
        fc.append(f"[{n_in}:a]volume={sfxlib.level_gain(sound, ffmpeg):.1f}dB,volume={vol:.2f},adelay={int(at * 1000)}:all=1[s{k}]")
        labels.append(f"[s{k}]")
        n_in += 1
        print(f"  sfx: {slot} at {at:.1f}s")
    amb_parts = []                    # (slot, start s, end s): the ambience changes with the set
    if (len(segs) > 1 or segs[0][0] != ep.get("set", "cafe")) and ep.get("ambience", sx.get("ambience", "auto")) == "auto":
        for sid, idxs in segs:
            a0 = (timing["shots"][idxs[0]]["f0"] - 1) / fps
            a1 = (timing["shots"][idxs[-1]]["f0"] + timing["shots"][idxs[-1]]["n"] - 1) / fps
            sub = {"set": sid, "ambience": "auto"}
            embed_set(sub)
            slot = ambience_slot(sub, sx)
            if slot:
                amb_parts.append((slot, a0, a1))
        amb_parts = one_air(amb_parts)
    else:
        slot = ambience_slot(ep, sx)
        if slot:
            amb_parts.append((slot, 0.0, dur))
    for k, (amb, a0, a1) in enumerate(amb_parts):
        ln = max(0.1, a1 - a0)
        # finite input (-t before -i): an endless loop here made ffmpeg buffer GBs while a delayed track waited
        cmd += ["-stream_loop", "-1", "-t", f"{ln + 0.5:.3f}", "-i", str(sfxlib.seamless(sfxlib.path_for(amb), ffmpeg))]
        fi, fo = (1.0 if a0 == 0 else 0.4), (1.2 if a1 >= dur - 0.05 else 0.4)
        fc.append(f"[{n_in}:a]atrim=0:{ln:.3f},volume={float(sx['ambience_volume']):.2f},"
                  f"afade=t=in:d={fi}:curve=qsin,afade=t=out:st={max(0, ln - fo):.3f}:d={fo}:curve=qsin,"
                  f"adelay={int(a0 * 1000)}:all=1[amb{k}]")
        labels.append(f"[amb{k}]")
        n_in += 1
        print(f"  ambience: {amb}" + (f" ({a0:.1f}-{a1:.1f}s)" if len(amb_parts) > 1 else ""))
    afades = (f",afade=t=in:d={fade},afade=t=out:st={max(0, dur - fade):.3f}:d={fade}" if fade > 0 else "")
    if labels:
        # apad to exactly the video's length (a bare apad never ends - one less way for the encode to hang)
        # the whole mix to -14 LUFS (voice alone was -14, so the video came out ~-16 with music and quiet ends);
        # before the fades (so it can't lift them back up), and back to 44.1 kHz (loudnorm works at 192 kHz: the AAC
        # came out at 96 kHz)
        # loudness in two passes: one-pass loudnorm (moving gain) went silent for good after the first line in 3 of
        # 24 videos (2026-11-28: ambience + sound effects on a loud moment - the pigeon video had sound only for 3 s).
        # Now: measure the finished mix (audio only, a few seconds), then ONE fixed gain + a peak limiter.
        # every input padded to the whole video's length before the mix: amix ended for good when its FIRST input
        # (her first line) ran out - the flu and cat treaty videos went silent exactly at the end of line 1
        # (0.85 + 2.717 s, 0.85 + 3.618 s), in some renders and not others (2026-12-03)
        fc = [re.sub(r"(\[[a-z]+\d*\])$", rf",apad=whole_dur={dur:.3f}\1", p) if re.match(r"\[\d+:a\]", p) else p
              for p in fc]
        mix = duck_mix(labels, dur)
        lufs = measure_lufs(cmd, [p for p in fc if re.match(r"\[\d+:a\]", p)], mix, ffmpeg, build)
        gain = max(-20.0, min(20.0, -14.0 - lufs)) if lufs is not None else 0.0
        print(f"  loudness: the mix is {lufs if lufs is None else round(lufs, 1)} LUFS -> {gain:+.1f} dB to reach -14")
        final_mix = (f"{mix},volume={gain:.2f}dB,alimiter=limit=0.84:level=0:attack=5:release=60,"
                     f"aresample=44100,apad=whole_dur={dur:.3f}{afades}[a]")
        achains = [p for p in fc if re.match(r"\[\d+:a\]", p)]
        last_voice = max([(t["f0"] - 1) / fps + float(s.get("lead", AUDIO_LEAD))
                          for s, t in zip(ep["shots"], timing["shots"]) if s.get("line")] or [0.0])
        wav = render_mix(cmd, achains, final_mix, ffmpeg, build, build / "audio" / "mix.wav", last_voice)
        if wav:
            fc = [p for p in fc if p not in achains]           # the final encode copies the finished mix in
            cmd += ["-i", str(wav)]
            fc.append(f"[{n_in}:a]anull[a]")
        else:
            fc.append(final_mix)
    else:
        cmd += ["-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono"]
        fc.append(f"[{n_in}:a]anull[a]")
    cmd += ["-filter_complex", ";".join(fc), "-map", "[v]", "-map", "[a]", "-t", f"{total / fps:.3f}",
            "-c:v", "libx264", "-preset", "veryfast" if args.preview else "medium",
            "-crf", str(max(14, min(30, int(cfg["render"].get("crf", 20))))), "-c:a", "aac", "-b:a", "192k",
            "-movflags", "+faststart", str(out)]
    report(0.89, "Adding the look, captions and sound")
    encode_with_progress(cmd, build, total / fps, 0.89, 0.98)
    if args.preview:
        report(1.0, "Done")
        print(f"Rough preview done in {time.time() - t0:.0f}s -> {out}  ({total / fps:.1f}s video)")
        return
    if args.no_keyword:
        print(f"Copy without the comment keyword done in {time.time() - t0:.0f}s -> {out}  ({total / fps:.1f}s video)")
        return

    # 4. contact sheet: middle of every shot from the FINISHED video (filter + captions), for review
    picks = "+".join(f"eq(n\\,{round(((s['f0'] - 1 + s['n'] / 2) / fps) * 30)})" for s in timing["shots"])
    sheet = out_dir / f"{name}_shots.png"
    subprocess.run([ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-i", str(out), "-vf",
                    f"select='{picks}',scale=432:768,tile={len(timing['shots'])}x1",
                    "-frames:v", "1", "-update", "1", str(sheet)], cwd=build, check=True)

    # 5. cover picture: the best frame (the picture model picks) + the title, in the video's look
    report(0.99, "Making the cover")
    try:
        import cover
        cov, info = cover.make(ep, timing, build, name, look, S.deep_merge(cfg["captions"], ep.get("captions", {})),
                               ffmpeg, cfg["ollama"])
        if cov:
            print(f"Cover -> {cov} (shot {info['shot'] + 1}: {info['why']})")
    except Exception as exc:                       # a cover never fails the video
        print(f"  (no cover: {exc.__class__.__name__}: {str(exc)[:160]})")

    try:                                            # regulars remember what they said (callbacks next time)
        import actors as AC
        AC.remember(ep)
    except Exception as exc:
        print(f"  (regulars not updated: {exc.__class__.__name__})")
    try:                                            # her room keeps one thing from this video
        import home
        if home.collect(ep):                    # her room's picture on the Sets page shows the new souvenir
            subprocess.run([sys.executable, str(Path(__file__).with_name("set_preview.py")), home.HOME_ID],
                           capture_output=True, timeout=300)
    except Exception as exc:
        print(f"  (no souvenir: {exc.__class__.__name__}: {str(exc)[:120]})")

    # 6. the check: what a person reviewing the video would look for (shown as ⚠️ on the Videos page)
    report(0.995, "Checking the video")
    try:
        import review
        issues = review.check(ep, timing, build, out, cfg, review.requested_cutaways(args.episode), ffmpeg)
        for i in issues:
            print(f"  check [{i['level']}]: {i['what']}" + (f" (shots {', '.join(map(str, i['shots']))})" if i["shots"] else ""))
        print(f"Check: {len(issues)} thing(s) to look at" if issues else "Check: nothing found")
        plan = review.fix_plan(ep, issues) if not redo and not kept and len(segs) == 1 else {}
        if plan:                                  # once: the fix pass doesn't fix again
            print(f"Fixing {len(plan)} shot(s) the check flagged: "
                  + ", ".join(f"{k + 1} -> {c}" for k, c in sorted(plan.items())))
            r = subprocess.run([sys.executable, str(Path(__file__).resolve()), str(args.episode), "--redo-shots",
                                ",".join(f"{k}:{c}" for k, c in sorted(plan.items()))])
            if r.returncode == 0:
                return
            redo_undo(build)
            print("  (the fix pass failed - the first render stays)")
    except Exception as exc:
        print(f"  (no check: {exc.__class__.__name__}: {str(exc)[:160]})")

    keyword_copy(args.episode, ep, name)          # Instagram gets this one; the other platforms the copy

    report(1.0, "Done")
    print(f"Done in {time.time() - t0:.0f}s -> {out}  ({total / fps:.1f}s video)")
    print(f"Shot sheet -> {sheet}")


if __name__ == "__main__":
    main()
