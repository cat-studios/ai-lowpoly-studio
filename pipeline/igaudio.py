"""🎵 Songs from Instagram's own music library on the Reels the studio posts (2026-12-15, the user: "auto set the audio for
instagram using the built in music system").

Meta's Audio API (docs: instagram-platform/content-publishing/audio-api): `GET ig_audio` searches, the Reel's container
takes `audio_configuration {audio_id, audio_volume, video_volume}`. Facebook-login tokens ("EAA...") only; only songs
cleared for other apps; your saved audio in the app can't be read and no start time can be set - so the studio keeps its
own list: assets/stats/ig_songs.json [{id, title, artist, seconds}]. Automatic = the song of it used longest ago.
"""
from pathlib import Path

import igreply
import settings as S

STORE = Path(__file__).resolve().parent.parent / "assets" / "stats" / "ig_songs.json"


def songs():
    import json
    try:
        got = json.loads(STORE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [s for s in got if isinstance(s, dict) and s.get("id")] if isinstance(got, list) else []


def _creds():
    token, uid = igreply.creds()
    if not token or not uid:
        raise igreply.IgError("Add your Instagram token and account id first (Settings -> Posting -> 📸 Instagram)")
    if token.startswith("IG"):
        raise igreply.IgError("Instagram only gives its music to tokens made with Facebook login (they start with EAA)")
    return token, uid


def trim(a):
    """One song of Instagram's answer, the parts the page and the list use."""
    return {"id": str(a.get("audio_id") or ""), "title": str(a.get("title") or "?")[:120],
            "artist": str(a.get("display_artist") or a.get("ig_username") or "")[:120],
            "seconds": round(float(a.get("duration_in_ms") or 0) / 1000),
            "preview": a.get("download_url") or "", "link": a.get("on_platform_audio_preview_link") or ""}


def search(query=""):
    """Songs matching the words (none = what's trending)."""
    token, uid = _creds()
    q = {"search_query": query.strip()[:100]} if query.strip() else {}
    got = igreply._call("GET", "ig_audio", token, audio_type="music", user_id=uid, **q)
    return [s for s in map(trim, got.get("audio") or got.get("data") or []) if s["id"]]


def details(song_id):
    """A saved song asked for again: preview links only live about a day and a half."""
    token, uid = _creds()
    return trim({"audio_id": song_id, **igreply._call("GET", str(song_id), token, user_id=uid)})


def add(song):
    sid = str(song.get("id") or "")
    if not sid.isdigit():
        raise ValueError("that isn't an Instagram song")
    keep = {"id": sid, "title": str(song.get("title") or "?")[:120], "artist": str(song.get("artist") or "")[:120],
            "seconds": int(song.get("seconds") or 0)}
    S.write_json(STORE, [s for s in songs() if s["id"] != sid] + [keep])
    return songs()


def remove(song_id):
    S.write_json(STORE, [s for s in songs() if s["id"] != str(song_id)])
    return songs()


def default():
    """What a new post starts with: "auto" when Settings says so and there are songs, else none."""
    return "auto" if igreply.cfg().get("music_auto", True) and songs() else ""


def choose(want, posts):
    """The song for this post: want = "auto" / a song id / "" ; posts = output/instagram.json. None = no song.
    auto -> the one used longest ago (never used first, in the list's order)."""
    mine = songs()
    if not want:
        return None
    if want != "auto":
        return next((s for s in mine if s["id"] == str(want)), None)
    last = {}
    for recs in (posts or {}).values():
        for r in recs if isinstance(recs, list) else []:
            sid = (r.get("song") or {}).get("id")
            last[sid] = max(last.get(sid, 0), float(r.get("at") or 0))
    return dict(min(mine, key=lambda s: last.get(s["id"], 0)), auto=True) if mine else None


def configuration(song):
    """The container's audio_configuration: the song low under her voice, the video's own sound at full volume."""
    vol = max(1, min(100, int(igreply.cfg().get("music_volume") or 15)))
    return {"audio_id": song["id"], "audio_volume": vol, "video_volume": 100}
