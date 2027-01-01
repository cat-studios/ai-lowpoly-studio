"""Real recorded sounds from Openverse (2026-12-15, the user's pick: "can openverse help with the studio?" - yes, for
sounds). api.openverse.org's audio search (no key; nothing about the user is sent - a generic User-Agent), CC0 only
(no credit needed, commercial use fine; CC-BY / NC are never taken), so a new sound effect or ambience is a real
recording instead of a synth patch. `find` = the best match (its title shares the most words with what was asked,
then a length that fits: a short clip for an effect, 15 s+ for an ambience); `fetch` downloads it and makes the
studio's wav with ffmpeg (an effect: silence off the start, <= SFX_MAX s, faded, at the built-ins' loudness; an
ambience: AMB_SECONDS s, faded in / out, quiet). sfx.generate_sound tries this first; run_episode fetches the
sounds a script names that no slot has ([sfx: purr]). Offline / nothing found = None (the caller decides).
`search` = the whole list, for the Sound page. Without a key Openverse closes for almost a day after about a dozen
searches, for the whole PC: every answer is kept in build/openverse/ and nobody asks while it is closed."""
import hashlib
import json
import re
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import source

API = "https://api.openverse.org/v1/audio/"
UA = "LowPolyStudio/1.0 (sound effects)"
TIMEOUT = 20
MAX_BYTES = 15 * 1024 * 1024
SFX_MAX = 3.0            # s: a one-shot effect at most this long
AMB_SECONDS = 20.0       # an ambience loop, like the built-in ones
SFX_LUFS, AMB_LUFS = -14, -26     # the built-ins: boom -13, amb_room -26
KEPT = Path(__file__).resolve().parent.parent / "build" / "openverse"     # the answers, and what was listened to
FRESH = 60 * 86400       # s: as long as this an answer is used again (while it's closed: any)
LISTENED = 40            # this many recordings stay there after listening
STOP = {"a", "an", "the", "of", "and", "with", "in", "on", "sound", "sounds", "noise", "effect", "sfx", "ambience",
        "background", "loop", "soft", "loud", "distant", "gentle", "short", "long"}


def words(text):
    return [w for w in re.findall(r"[a-z]+", (text or "").lower()) if w not in STOP and len(w) > 1]


class _Http(urllib.request.HTTPHandler):
    def http_open(self, req):
        return self.do_open(source._Http, req)


class _Https(urllib.request.HTTPSHandler):
    def https_open(self, req):
        return self.do_open(source._Https, req)


class _Redirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        source._split(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


# like source.read: only normal web addresses, and whoever really answers must be a public one, after every redirect too
OPEN = urllib.request.build_opener(urllib.request.ProxyHandler({}), _Http, _Https, _Redirect)


def _get(url, raw=False):
    source._split(url)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with OPEN.open(req, timeout=TIMEOUT) as r:
        data = r.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("too big")
    return data if raw else json.loads(data.decode("utf-8"))


def _stem(w):
    return w[:4]          # purr ~ purring ~ purrs


def score(r, want, ambience):
    """How well a search result fits: shared title words first, then its length."""
    title = set(map(_stem, words(r.get("title"))))
    hit = sum(1 for w in want if _stem(w) in title) / max(1, len(want))
    secs = float(r.get("duration") or 0) / 1000.0
    if ambience:
        fit = 1.0 if secs >= 15 else 0.4 if secs >= 6 else 0.0
    else:
        fit = 1.0 if 0.2 <= secs <= 6 else 0.6 if secs <= 15 else 0.3 if secs <= 60 else 0.0
    return hit * 2 + fit


class Closed(Exception):
    """Too many searches: Openverse answers again at `until` (seconds since 1970)."""
    def __init__(self, until):
        super().__init__("closed")
        self.until = until


def _answer(query):
    return KEPT / f"{hashlib.sha1(' '.join(words(query)).encode()).hexdigest()[:16]}.json"


def _kept(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _keep(path, data):
    import settings
    settings.write_json(path, data)


FIELDS = ("id", "title", "duration", "creator", "license", "license_version", "provider", "url", "foreign_landing_url", "filetype")


def search(query):
    """Every CC0 recording Openverse has for `query` (its first 20): the kept answer, else asked once. Raises Closed, or what
    went wrong on the way."""
    want = words(query)
    if not want:
        return []
    f = _answer(query)
    old, until = _kept(f), _kept(KEPT / "closed.json").get("until", 0)
    if old and (time.time() - old["at"] < FRESH or time.time() < until):
        return old["results"]
    if time.time() < until:
        raise Closed(until)
    q = urllib.parse.urlencode({"q": " ".join(want), "license": "cc0", "page_size": 20})
    try:
        res = _get(f"{API}?{q}").get("results") or []
    except urllib.error.HTTPError as exc:
        if exc.code != 429:
            raise
        wait = str((exc.headers or {}).get("Retry-After") or "")
        until = time.time() + (max(60, min(2 * 86400, int(wait))) if wait.isdigit() else 86400)
        _keep(KEPT / "closed.json", {"until": until})
        if old:
            return old["results"]
        raise Closed(until) from None
    res = [{k: r.get(k) for k in FIELDS} for r in res if str(r.get("license", "")).lower() == "cc0" and r.get("url")
           and not r.get("mature")]
    _keep(f, {"at": time.time(), "query": " ".join(want), "results": res})
    return res


def recorded(query, rid):
    """The recording `rid` from the kept answer for `query`, or None."""
    return next((r for r in _kept(_answer(query)).get("results") or [] if rid and r.get("id") == rid), None)


def listened(r):
    """The recording itself, downloaded once, as a file in KEPT."""
    if not re.fullmatch(r"[0-9a-f-]{8,40}", str(r.get("id"))) or not str(r.get("url")).startswith("https://"):
        raise ValueError("not a recording")
    ext = str(r.get("filetype") or "").lower()
    out = KEPT / f"{r['id']}.{ext if ext in ('mp3', 'wav', 'ogg', 'flac', 'm4a') else 'mp3'}"
    if not out.exists():
        data = _get(r["url"], raw=True)
        KEPT.mkdir(parents=True, exist_ok=True)
        new = out.with_suffix(f".{time.time_ns()}.tmp")
        new.write_bytes(data)
        new.replace(out)
        sounds = sorted((p for p in KEPT.iterdir() if p.suffix not in (".json", ".tmp")), key=lambda p: p.stat().st_mtime)
        for p in sounds[:-LISTENED]:
            try:
                p.unlink(missing_ok=True)
            except PermissionError:          # being played: next time
                pass
    return out


def find(query, ambience=False, log=print):
    """The best CC0 recording for `query`, or None."""
    want = words(query)
    try:
        res = search(query)
    except Closed as exc:
        log(f"[sfx] Openverse takes no more searches until {time.strftime('%d %b %H:%M', time.localtime(exc.until))}")
        return None
    except Exception as exc:
        log(f"[sfx] Openverse didn't answer ({exc.__class__.__name__})")
        return None
    if not res:
        return None
    best = max(res, key=lambda r: score(r, want, ambience))
    if score(best, want, ambience) < 1.0 or not any(_stem(w) in map(_stem, words(best.get("title"))) for w in want):
        return None                                   # nothing that is about it, or only far too long ones
    return best


def convert_cmd(ffmpeg, src, out, ambience):
    if ambience:
        af = (f"atrim=0:{AMB_SECONDS},afade=t=in:d=1,afade=t=out:st={AMB_SECONDS - 1.5}:d=1.5,"
              f"loudnorm=I={AMB_LUFS}:TP=-3:LRA=11")
    else:
        af = (f"silenceremove=start_periods=1:start_threshold=-45dB,atrim=0:{SFX_MAX},"
              f"afade=t=out:st={SFX_MAX - 0.4}:d=0.4,loudnorm=I={SFX_LUFS}:TP=-1.5:LRA=11")
    return [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", "-nostdin", "-i", str(src), "-af", af,
            "-ac", "1", "-ar", "44100", str(out)]


def fetch(query, out, ffmpeg="ffmpeg", ambience=False, log=print):
    """Find, download and convert a CC0 recording to `out` (wav). Returns its credit record, or None."""
    r = find(query, ambience, log)
    return take(r, out, ffmpeg, ambience, query, log) if r else None


def take(r, out, ffmpeg="ffmpeg", ambience=False, query="", log=print):
    """Download the recording `r` of a search and convert it to `out` (wav). Returns its credit record, or None."""
    try:
        src = listened(r)
    except Exception as exc:
        log(f"[sfx] couldn't download '{r.get('title')}' from Openverse ({exc.__class__.__name__})")
        return None
    try:
        subprocess.run(convert_cmd(ffmpeg, src, out, ambience), check=True, capture_output=True, timeout=120,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except Exception as exc:
        log(f"[sfx] couldn't convert '{r.get('title')}' ({exc.__class__.__name__})")
        Path(out).unlink(missing_ok=True)
        return None
    credit = {"source": "openverse", "id": r.get("id"), "title": r.get("title"), "creator": r.get("creator"),
              "license": "CC0 " + str(r.get("license_version") or "1.0"), "provider": r.get("provider"),
              "page": r.get("foreign_landing_url"), "description": query}
    log(f"[sfx] '{query}': '{r.get('title')}' by {r.get('creator')} (CC0, {r.get('provider')}) from Openverse")
    return credit


if __name__ == "__main__":       # self-check, no network
    want = words("a cat purring")
    good = {"title": "Cat purring softly", "duration": 3000}
    long_ = {"title": "Cat purring softly", "duration": 200000}
    other = {"title": "Dog bark", "duration": 2000}
    assert score(good, want, False) > score(long_, want, False) > score(other, want, False)
    assert score({"title": "Rain on window", "duration": 60000}, words("rain"), True) == 3.0
    cmd = convert_cmd("ffmpeg", "a.mp3", "b.wav", False)
    assert "atrim=0:3.0" in cmd[cmd.index("-af") + 1]
    print("openverse ok")
