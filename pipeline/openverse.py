"""Real recorded sounds from Openverse (2026-12-15, the user's pick: "can openverse help with the studio?" - yes, for
sounds). api.openverse.org's audio search (no key; nothing about the user is sent - a generic User-Agent), CC0 only
(no credit needed, commercial use fine; CC-BY / NC are never taken), so a new sound effect or ambience is a real
recording instead of a synth patch. `find` = the best match (its title shares the most words with what was asked,
then a length that fits: a short clip for an effect, 15 s+ for an ambience); `fetch` downloads it and makes the
studio's wav with ffmpeg (an effect: silence off the start, <= SFX_MAX s, faded, at the built-ins' loudness; an
ambience: AMB_SECONDS s, faded in / out, quiet). sfx.generate_sound tries this first; run_episode fetches the
sounds a script names that no slot has ([sfx: purr]). Offline / nothing found = None (the caller decides)."""
import json
import re
import subprocess
import tempfile
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://api.openverse.org/v1/audio/"
UA = "LowPolyStudio/1.0 (sound effects)"
TIMEOUT = 20
MAX_BYTES = 15 * 1024 * 1024
SFX_MAX = 3.0            # s: a one-shot effect at most this long
AMB_SECONDS = 20.0       # an ambience loop, like the built-in ones
SFX_LUFS, AMB_LUFS = -14, -26     # the built-ins: boom -13, amb_room -26
STOP = {"a", "an", "the", "of", "and", "with", "in", "on", "sound", "sounds", "noise", "effect", "sfx", "ambience",
        "background", "loop", "soft", "loud", "distant", "gentle", "short", "long"}


def words(text):
    return [w for w in re.findall(r"[a-z]+", (text or "").lower()) if w not in STOP and len(w) > 1]


def _get(url, raw=False):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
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


def find(query, ambience=False, log=print):
    """The best CC0 recording for `query`, or None."""
    want = words(query)
    if not want:
        return None
    q = urllib.parse.urlencode({"q": " ".join(want), "license": "cc0", "page_size": 20})
    try:
        res = _get(f"{API}?{q}").get("results") or []
    except Exception as exc:
        log(f"[sfx] Openverse didn't answer ({exc.__class__.__name__})")
        return None
    res = [r for r in res if str(r.get("license", "")).lower() == "cc0" and r.get("url")
           and not r.get("mature")]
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
    if not r:
        return None
    try:
        data = _get(r["url"], raw=True)
    except Exception as exc:
        log(f"[sfx] couldn't download '{r.get('title')}' from Openverse ({exc.__class__.__name__})")
        return None
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / ("in." + re.sub(r"[^a-z0-9]", "", str(r.get("filetype") or "mp3").lower())[:5])
        src.write_bytes(data)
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
