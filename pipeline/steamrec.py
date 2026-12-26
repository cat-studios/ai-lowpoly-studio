"""
Steam's own game recordings: found, listed, and joined into a working copy.
(docs/superpowers/specs/2026-12-26-gameplay-tab-design.md, "Steam recordings")

    folders       where Steam keeps them on this PC
    listing       the recordings and saved clips in there, newest first
    found         folders and listing in one go
    network       whether a folder is on another computer: those are never opened
    still         one picture of a recording
    silent        whether it has any sound, before it is joined
    join          its 3 second pieces as one .mkv, nothing encoded again
    clear         away with what a stopped join left
    achievements  when an achievement was earned in it

Steam's folders are ONLY READ: nothing in them is written, renamed, deleted or locked.

    video/bg_<app>_<date>_<time>/            session.mpd, init-stream<n>.m4s, chunk-stream<n>-<number>.m4s
    clips/clip_<app>_<date>_<time>/video/bg_...   the same, with a thumbnail.jpg and timelines/ of its own
    timelines/timeline_<app><date>_<time>.json    what happened, in ms since that time

The times in all these names are UTC.
"""
import calendar
import contextlib
import glob
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
import xml.etree.ElementTree as ET
from pathlib import Path

BLOCK = 1 << 20             # bytes read at once
SPARE = 10                  # pieces left out behind one that Steam just deleted: it deletes on while we copy
SHORTEST = 15               # seconds: a changed window size leaves many of a few seconds
RECORDING = re.compile(r"bg_([0-9]+)_([0-9]{8}_[0-9]{6})")
CLIP = re.compile(r"clip_([0-9]+)_([0-9]{8}_[0-9]{6})")
TIMELINE = re.compile(r"timeline_([0-9]+)([0-9]{8}_[0-9]{6})\.json")
PIECE = re.compile(r"chunk-stream([0-9]+)-([0-9]+)\.m4s")
NO_WINDOW = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)}


def _open(path):
    """A file of Steam's for reading. Python's own open() would stop Steam from deleting or replacing it meanwhile."""
    if os.name != "nt":
        return open(path, "rb")
    import _winapi
    import msvcrt
    share_all, read_only, open_existing = 7, 0x80000000, 3
    handle = _winapi.CreateFile(str(path), read_only, share_all, 0, open_existing, 0, 0)
    return open(msvcrt.open_osfhandle(handle, os.O_RDONLY), "rb")


class _Overtaken(Exception):
    """Steam deleted this piece, and most of the recording comes after it."""


def _ours(rec, path):
    """This path, to be written. ValueError when it is among Steam's files, also through a link."""
    base, real = rec["folder"].parents[3 if rec["kind"] == "clip" else 1], Path(os.path.realpath(path))
    if any(real.is_relative_to(os.path.realpath(p)) for p in (rec["folder"], *(base / d for d in ("video", "clips", "timelines")))):
        raise ValueError("Steam's own folder is only read")
    return path


def _text(path):
    """A Steam settings file as text; "" when it can't be read."""
    try:
        with _open(path) as f:
            raw = f.read()
    except OSError:
        return ""
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16", "replace")
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("cp1252", "replace")


def _values(text, key):
    """Every value of this key in a .vdf / .acf file."""
    return [re.sub(r'\\(["\\])', r"\1", v) for v in re.findall(rf'"{key}"\s+"((?:[^"\\]|\\.)*)"', text.replace("\0", ""), re.I)]


def steam_root():
    """Steam's folder, from the registry; None without Steam."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as k:
            root = Path(winreg.QueryValueEx(k, "SteamPath")[0])
    except (ImportError, OSError):
        return None
    return root if root.is_dir() else None


def _typed(extra):
    """The folder from Settings as it was meant: Explorer copies a path with " around it."""
    return extra.strip().strip('"').strip() if isinstance(extra, str) else ""


def network(extra):
    """True = the folder from Settings is on another computer. Whoever may change Settings could send this PC's Windows login anywhere."""
    return _typed(extra)[:2].replace("/", "\\") == "\\\\"


def folders(root=None, extra=""):
    """Every folder with recordings: Steam's default one, the ones it was moved to, and `extra` (Settings), never a network one."""
    root = root or steam_root()
    found = []
    if root:
        found += sorted(root.glob("userdata/*/gamerecordings"))
        for f in sorted(root.glob("userdata/*/config/localconfig.vdf")):
            found += map(Path, _values(_text(f), "BackgroundRecordPath"))
    if not network(extra):
        found.append(Path(_typed(extra)))
    once = {}
    for p in found:
        if p.is_absolute() and os.path.isdir(p):
            once.setdefault(os.path.normcase(os.path.realpath(p)), p)
    return list(once.values())


def game_names(root):
    """{app id: name} of the installed games in every Steam library."""
    if not root:
        return {}
    out = {}
    for lib in [root, *map(Path, _values(_text(root / "steamapps" / "libraryfolders.vdf"), "path"))]:
        for f in lib.glob("steamapps/appmanifest_*.acf"):
            if name := _values(_text(f), "name"):
                out[f.stem.split("_")[1]] = name[0]
    return out


def _when(stamp):
    return calendar.timegm(time.strptime(stamp, "%Y%m%d_%H%M%S"))


def _seconds(text):
    """PT1H46M7.48S -> 6367.48; None when it isn't a length."""
    m = re.fullmatch(r"P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+(?:\.\d+)?)S)?)?", text or "")
    return sum(float(n or 0) * s for n, s in zip(m.groups(), (86400, 3600, 60, 1))) if m else None


def _longest_run(numbers):
    """The most numbers without a gap between them, in order; of two as long the later."""
    runs = []
    for n in sorted(numbers):
        if runs and n - runs[-1][-1] == 1:
            runs[-1].append(n)
        else:
            runs.append([n])
    return max(reversed(runs), key=len, default=[])


def _about(folder):
    """What can be joined: {"streams": [id] picture first, "files": {(id, number): name}, "numbers", "step": seconds a
    piece, "seconds"}. ValueError / OSError / ParseError when there is nothing."""
    with _open(folder / "session.mpd") as f:
        mpd = ET.parse(f).getroot()
    kinds, step = {"video": [], "audio": []}, 3.0
    for group in mpd.iterfind(".//{*}AdaptationSet"):
        for one in group.iterfind("{*}Representation"):
            kind = group.get("contentType") or one.get("mimeType", "").split("/")[0]
            kinds.setdefault(kind, []).append(one.get("id"))
            t = one.find("{*}SegmentTemplate")
            if kind == "video" and t is not None and t.get("duration"):
                step = float(t.get("duration")) / float(t.get("timescale", 1))
    files = {(m[1], int(m[2])): m[0] for m in map(PIECE.fullmatch, os.listdir(folder)) if m}
    have = {s: {n for k, n in files if k == s} for s in kinds["video"][:1] + kinds["audio"]}
    streams = [s for s in have if have[s]]
    if not streams or streams[0] not in kinds["video"]:
        raise ValueError("no picture in this recording")
    numbers = _longest_run(set.intersection(*(have[s] for s in streams)))
    length = _seconds(mpd.get("mediaPresentationDuration"))
    if length is None:
        numbers = numbers[:-1]          # still recording: Steam may be writing the newest piece
    seconds = len(numbers) * step
    return {"streams": streams, "files": files, "numbers": numbers, "step": step,
            "seconds": min(seconds, length or seconds)}


def listing(folders, names):
    """[{"id", "kind": "recording" | "clip", "appid", "game", "at", "seconds", "size", "folder"}], newest first; `at` in
    seconds since 1970. An id from outside is only ever compared with these, never made into a path."""
    out = {}
    for base in folders:
        for kind, pattern in (("recording", "video/bg_*"), ("clip", "clips/clip_*/video/bg_*")):
            for folder in base.glob(pattern):
                own = folder.parents[1] if kind == "clip" else folder
                m = (CLIP if kind == "clip" else RECORDING).fullmatch(own.name)
                if not m or not RECORDING.fullmatch(folder.name):
                    continue
                try:
                    a = _about(folder)
                    size = sum(os.path.getsize(folder / a["files"][s, n]) for s in a["streams"] for n in a["numbers"])
                    at = _when(m[2])
                except (OSError, ValueError, ZeroDivisionError, ET.ParseError):
                    continue
                rid = f"{own.name}.{folder.name}" if kind == "clip" else folder.name
                if a["seconds"] >= SHORTEST and (rid not in out or a["seconds"] > out[rid]["seconds"]):      # there twice: the longer one
                    out[rid] = {"id": rid, "kind": kind, "appid": m[1], "game": names.get(m[1], ""), "at": at,
                                "seconds": a["seconds"], "size": size, "folder": folder}
    return sorted(out.values(), key=lambda r: r["at"], reverse=True)


def found(extra=""):
    """(the listing of everything on this PC, True when there is a folder for recordings). extra = the folder from Settings."""
    root = steam_root()
    where = folders(root, extra)
    return listing(where, game_names(root)), bool(where)


def _copy(path, out):
    with _open(path) as f:
        shutil.copyfileobj(f, out, BLOCK)


def _head(folder, about, stream, number, out):
    """One piece of a stream as a file that plays by itself."""
    with open(out, "wb") as f:
        _copy(folder / f"init-stream{stream}.m4s", f)
        _copy(folder / about["files"][stream, number], f)


def _ffmpeg(args, what, feed=None):
    """Runs ffmpeg; feed(stdin) writes its input. It never outlives this call. Not done = RuntimeError "couldn't <what>: why"."""
    with tempfile.TemporaryFile() as err:           # a pipe nobody reads fills up, and ffmpeg waits
        p = subprocess.Popen(["ffmpeg", "-y", "-v", "error", *([] if feed else ["-nostdin"]), *map(str, args)],
                             stdin=subprocess.PIPE if feed else subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=err,
                             **NO_WINDOW)
        broke = None
        try:
            if feed:
                try:
                    feed(p.stdin)
                except OSError as e:                # ffmpeg died (its own message says why), or reading failed
                    broke = e
                try:
                    p.stdin.close()
                except OSError as e:
                    broke = broke or e
            p.wait()
        finally:
            p.kill()
            p.wait()
            if feed:
                with contextlib.suppress(OSError):
                    p.stdin.close()
        if p.returncode:
            err.seek(0)
            lines = [x.strip() for x in err.read().decode("utf-8", "replace").splitlines() if x.strip()]
            raise RuntimeError(f"couldn't {what}: {lines[-1][:300] if lines else 'ffmpeg stopped without a message'}") from broke
        if broke:
            raise broke


def still(rec, out):
    """One picture of a recording as a .jpg: a clip's own, else from its middle."""
    folder, out = rec["folder"], Path(out)
    part = _ours(rec, out.with_name(f"{out.name}.{threading.get_ident()}.part"))
    try:
        try:
            if rec["kind"] != "clip":
                raise FileNotFoundError
            with open(part, "wb") as f:
                _copy(folder.parents[1] / "thumbnail.jpg", f)
        except FileNotFoundError:
            a = _about(folder)
            if not a["numbers"]:
                raise ValueError("nothing in this recording")
            s, n = a["streams"][0], a["numbers"][len(a["numbers"]) // 2]
            with tempfile.TemporaryDirectory() as tmp:
                _head(folder, a, s, n, Path(tmp) / "piece.mp4")
                _ffmpeg(["-i", Path(tmp) / "piece.mp4", "-frames:v", 1, "-vf", "scale=640:-2", "-c:v", "mjpeg", "-f", "image2",
                         "-update", 1, part], "make a picture")
        os.replace(part, out)
    finally:
        part.unlink(missing_ok=True)


def silent(rec):
    """True = nothing to hear in 10 pieces spread over the recording (the limit of gameplay.silent). Can't tell = False."""
    try:
        a = _about(rec["folder"])
        some = sorted({a["numbers"][k * (len(a["numbers"]) - 1) // 9] for k in range(10)})
        with tempfile.TemporaryDirectory() as tmp:
            for s in a["streams"][1:]:
                with open(Path(tmp) / "sound.mp4", "wb") as f:
                    for name in (f"init-stream{s}.m4s", *(a["files"][s, n] for n in some)):
                        _copy(rec["folder"] / name, f)
                r = subprocess.run(["ffmpeg", "-nostdin", "-hide_banner", "-i", f.name, "-af", "volumedetect", "-f", "null", os.devnull],
                                   stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding="utf-8", errors="replace",
                                   timeout=60, **NO_WINDOW)
                peaks = re.findall(r"max_volume: (-?[\d.]+) dB", r.stderr)
                if r.returncode or not peaks or float(peaks[0]) >= -60:
                    return False
    except (OSError, ValueError, IndexError, ET.ParseError, subprocess.SubprocessError):
        return False
    return True


def clear(dest):
    """Away with the unfinished files of a join into `dest`. One still in use stays."""
    for p in Path(dest).parent.glob(f"{glob.escape(Path(dest).stem)}.*part"):
        with contextlib.suppress(OSError):
            p.unlink()


def join(rec, dest, tick=None):
    """The recording as one .mkv, nothing encoded again. {"start": seconds between the recording's beginning and its first
    piece still there}. `dest` only appears when it is whole; until then it grows as <dest>.part,
    with its sound in <dest>.0.part and so on: a join that was killed leaves them to `clear`. tick(0-1) = how far it is."""
    after = 0
    while True:
        try:
            return _join(rec, dest, tick, after)
        except _Overtaken as e:
            after = e.args[0] + SPARE
            print(f"  (Steam deleted the oldest pieces of this recording meanwhile, starting again after number {after})")


def _join(rec, dest, tick, after):
    """join() with only the pieces after this number."""
    folder, dest = rec["folder"], Path(dest)
    try:
        a = _about(folder)
    except (OSError, ValueError, ET.ParseError) as e:
        raise ValueError("this Steam recording is gone or damaged") from e
    part, whole = _ours(rec, dest.with_suffix(".part")), _ours(rec, dest.with_suffix(".cut.part"))
    numbers = [n for n in a["numbers"] if n > after]
    clear(dest)
    try:
        heads = [dest.with_suffix(f".{k}.part") for k in range(len(a["streams"]))]      # the picture's first piece, all of each sound
        for k, n in enumerate(numbers):
            try:
                if not all(os.path.getsize(folder / a["files"][s, n]) for s in a["streams"]):
                    continue                        # an empty one has no time, and `start` needs it
                for s, head in zip(a["streams"], heads):
                    _head(folder, a, s, n, head)
            except FileNotFoundError:               # Steam deletes the oldest pieces while it records
                continue
            numbers = numbers[k + 1:]
            break
        else:
            raise ValueError("this Steam recording is gone or damaged")
        cut = False

        def pieces(s, to, told=None):
            """What comes after the first piece. One that is gone by now ends the recording there, or starts it over behind it."""
            nonlocal numbers, cut
            for k, n in enumerate(numbers):
                try:
                    _copy(folder / a["files"][s, n], to)
                except FileNotFoundError:
                    if len(numbers) - k - SPARE > k + 1:
                        raise _Overtaken(n) from None
                    print(f"  (Steam deleted a piece of this recording, going on with the {k + 1} before it)")
                    numbers, cut = numbers[:k], True
                    return
                if told:
                    told((k + 1) / len(numbers))

        for s, head in zip(a["streams"][1:], heads[1:]):
            with open(head, "ab") as f:
                pieces(s, f)
        r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=start_time", "-of",
                            "csv=p=0", str(heads[0])], stdin=subprocess.DEVNULL, capture_output=True, text=True, **NO_WINDOW)
        first = re.match(r"-?[\d.]+", r.stdout)

        def feed(to):
            with open(heads[0], "rb") as f:
                shutil.copyfileobj(f, to, BLOCK)
            pieces(a["streams"][0], to, tick)

        sounds = [x for h in heads[1:] for x in ("-i", h)]
        maps = [x for k in range(len(heads)) for x in ("-map", f"{k}:{'a' if k else 'v'}:0")]
        try:
            _ffmpeg(["-copyts", "-i", "pipe:0", *sounds, *maps, "-c", "copy", "-avoid_negative_ts", "make_zero", "-f", "matroska",
                     part], "join the recording", feed)
            if cut:                                 # the sound was already there up to its end
                try:
                    _ffmpeg(["-i", part, "-map", 0, "-c", "copy", "-t", (1 + len(numbers)) * a["step"], "-f",
                             "matroska", whole], "join the recording")
                    os.replace(whole, part)
                finally:
                    whole.unlink(missing_ok=True)
            os.replace(part, dest)
        finally:
            part.unlink(missing_ok=True)
    finally:
        clear(dest)
    return {"start": float(first[0]) if first else 0.0}


def achievements(rec, start, seconds):
    """[{"at": seconds into the joined file, "name": Steam's own name for it}] of a joined recording."""
    began = _when(RECORDING.fullmatch(rec["folder"].name)[2])
    lines = []
    for p in rec["folder"].parents[1].glob("timelines/timeline_*.json"):
        m = TIMELINE.fullmatch(p.name)
        try:
            if m and m[1] == rec["appid"] and _when(m[2]) <= began:
                lines.append((_when(m[2]), p))
        except ValueError:                          # no such date
            continue
    if not lines:
        return []
    zero, path = max(lines)
    try:
        entries = json.loads(_text(path))["entries"]
    except (ValueError, KeyError, TypeError):
        return []
    out = []
    for e in entries if isinstance(entries, list) else []:
        try:
            if e["type"] == "achievement":
                at = round(float(e["time"]) / 1000 - (began - zero) - start, 3)
                if 0 <= at <= seconds:
                    out.append({"at": at, "name": str(e.get("achievement_name") or "")})
        except (ValueError, KeyError, TypeError):
            continue
    return sorted(out, key=lambda x: x["at"])
