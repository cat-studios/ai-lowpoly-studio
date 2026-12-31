"""Post a finished video to Instagram as a Reel (optionally a trial reel) straight from the studio.

The user's choice (2026-12-05): Instagram is no longer posted through Postiz - the Videos page's 📸 Post button runs
this as a job (`python pipeline/igpost.py <video key> --spec <json>`). Only the user's click posts anything.

Steps (Meta's Instagram Platform, content publishing):
1. `reels_copy`: a copy of the mp4 that meets the Reel spec - moov atom first, no edit lists, AAC 128k <= 48 kHz,
   H.264 4:2:0 copied as it is; 3 s to 15 min, <= 300 MB, 23-60 fps (checked with ffprobe first).
2. The video must be at a PUBLIC link for an Instagram-login token ("IG..."): it goes to the user's Zipline
   (zipline.upload), the cover jpg too (`cover_url`; else `thumb_offset` = the cover frame's millisecond).
   A Facebook-login token instead uploads the file itself (resumable upload on rupload.facebook.com).
3. `POST <ig id>/media {media_type: REELS, video_url | upload_type: resumable, caption, share_to_feed,
   trial_params: {graduation_strategy: MANUAL | SS_PERFORMANCE}}` -> a container; `GET <container>?fields=status_code`
   until FINISHED; `POST <ig id>/media_publish {creation_id}` -> the media id; permalink; optional first comment.
4. Recorded in `output/instagram.json` {video: [{media_id, permalink, trial, at, ...}]} and linked to Stats
   (`stats.update(key, {"ig_id": ...})`), so numbers and the keyword auto-reply find the post at once.
"""
import argparse
import json
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import igaudio  # noqa: E402
import igreply  # noqa: E402
import settings as S  # noqa: E402
from progress import report  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "output"
STORE = OUT / "instagram.json"
MIN_S, MAX_S = 3.0, 15 * 60          # Reel length Instagram accepts
MAX_MB = 300
MAX_MBPS = 24                        # video bitrate (Instagram: 25 Mbps at most)
POLL = 10                            # seconds between status checks
POLL_MAX = 15 * 60                   # give up after this long (Instagram is usually done in under a minute)
GRADUATION = ("MANUAL", "SS_PERFORMANCE")


class PostError(Exception):
    lost = False                                     # as igreply.IgError


def ffmpeg():
    return shutil.which("ffmpeg") or "ffmpeg"


def probe(mp4):
    """ffprobe -> {seconds, fps, width, height, vcodec, acodec, rate, pix}."""
    r = subprocess.run([shutil.which("ffprobe") or "ffprobe", "-v", "error", "-show_entries",
                        "format=duration:stream=codec_type,codec_name,width,height,r_frame_rate,sample_rate,pix_fmt",
                        "-of", "json", str(mp4)], capture_output=True, text=True, timeout=60)
    d = json.loads(r.stdout or "{}")
    v = next((s for s in d.get("streams", []) if s.get("codec_type") == "video"), {})
    a = next((s for s in d.get("streams", []) if s.get("codec_type") == "audio"), {})
    num, _, den = str(v.get("r_frame_rate") or "0/1").partition("/")
    fps = float(num or 0) / float(den or 1) if float(den or 1) else 0.0
    return {"seconds": float((d.get("format") or {}).get("duration") or 0), "fps": round(fps, 2),
            "width": int(v.get("width") or 0), "height": int(v.get("height") or 0), "vcodec": v.get("codec_name"),
            "pix": v.get("pix_fmt"), "acodec": a.get("codec_name"), "rate": int(a.get("sample_rate") or 0)}


def spec_problems(info, size):
    """What would make Instagram refuse the file as a Reel ([] = fine)."""
    out = []
    if not MIN_S <= info["seconds"] <= MAX_S:
        out.append(f"it is {info['seconds']:.1f} s long (a Reel is 3 s to 15 min)")
    if size > MAX_MB * 1024 * 1024:
        out.append(f"it is {size / 1048576:.0f} MB (at most {MAX_MB} MB)")
    if not 23 <= info["fps"] <= 60:
        out.append(f"{info['fps']} frames a second (23-60)")
    if info["vcodec"] not in ("h264", "hevc"):
        out.append(f"video codec {info['vcodec']} (H.264 or HEVC)")
    if info["width"] > 1920:
        out.append(f"{info['width']} px wide (at most 1920)")
    if info["pix"] and info["pix"] not in ("yuv420p", "yuvj420p"):
        out.append(f"colour format {info['pix']} (4:2:0 needed)")
    return out


def reels_copy(key, mp4, log=print):
    """A copy that meets Instagram's Reel spec: picture copied as it is, sound AAC 128k 48 kHz, moov atom first,
    no edit lists (ffmpeg writes one for AAC's start delay by default)."""
    info = probe(mp4)
    bad = spec_problems(info, mp4.stat().st_size)
    if bad:
        raise PostError("Instagram won't take this video as a Reel: " + "; ".join(bad))
    out = ROOT / "build" / "igpost" / f"{key.replace('/', '_')}.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    mbps = mp4.stat().st_size * 8 / max(info["seconds"], 0.1) / 1e6
    # Reels take at most 25 Mbps of video; grainy looks at a low CRF can go over - then the picture is encoded again
    vid = (["-c:v", "copy"] if mbps <= MAX_MBPS else
           ["-c:v", "libx264", "-preset", "medium", "-crf", "20", "-maxrate", "20M", "-bufsize", "40M",
            "-pix_fmt", "yuv420p", "-g", "60"])
    if mbps > MAX_MBPS:
        log(f"[instagram] {mbps:.0f} Mbps is over Instagram's {MAX_MBPS} - encoding the picture again at <= 20 Mbps")
    cmd = [ffmpeg(), "-y", "-nostdin", "-v", "error", "-i", str(mp4), "-map", "0:v:0", "-map", "0:a:0?",
           *vid, "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-ac", "2",
           "-use_editlist", "0", "-movflags", "+faststart", str(out)]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=1800)
    if r.returncode or not out.exists():
        raise PostError(f"ffmpeg couldn't make the Reel copy: {(r.stderr or '')[-300:]}")
    log(f"[instagram] Reel copy: {info['width']}x{info['height']} {info['fps']} fps, {info['seconds']:.1f} s, "
        f"{out.stat().st_size / 1048576:.1f} MB")
    return out


def load():
    return S.read_json(STORE, {}, must=True)


def keep(store, key, rec, gone=False):
    """Writes one post into a platform's list (the same `at` = the same post: replaced), or takes it out (`gone`)."""
    db = S.read_json(store, {}, must=True)
    db[key] = [r for r in db.get(key) or [] if r.get("at") != rec["at"]] + ([] if gone else [rec])
    if not db[key]:
        del db[key]
    S.write_json(store, db)


def publish(store, key, rec, send, log=print):
    """Runs `send` (the calls that make the post public; it fills in `rec`). "Maybe posted" is written down first, so a
    lost answer, a crash or a stopped job is never posted a second time by itself; only a clear no takes it out again."""
    keep(store, key, {**rec, "maybe": True})
    try:
        send()
    except Exception as exc:
        if getattr(exc, "lost", True):
            log("[post] No clear answer: it may already be there. Look before you post it again - the studio won't do "
                "that by itself.")
        else:
            keep(store, key, rec, gone=True)
        raise
    keep(store, key, rec)


def remember(key, rec):
    keep(STORE, key, rec)


def twice(store, key, spec):
    """Why this job mustn't post ("" = it may): the video was posted (or maybe posted) after it was asked for - by
    another job that ran first. Asking again after that (a Post box's "post it again") still posts."""
    asked = spec.get("asked")
    rec = (S.read_json(store, {}, must=True).get(key) or [{}])[-1] if asked else {}
    if (rec.get("at") or 0) > (asked or 0):
        return ("not posted again: it was " + ("maybe posted" if rec.get("maybe") else "posted") + " by another job "
                "after you asked for this one - look on the platform, then post it again if you still want to")
    return ""


def posted(key):
    """The newest post of this video, or None."""
    recs = load().get(key) or []
    return recs[-1] if recs else None


def defaults(key):
    """What a new post of this video starts with. A skit (skits/<key>.json) has its own music: no song."""
    c = igreply.cfg()
    g = str(c.get("graduation") or "SS_PERFORMANCE").upper()
    return {"trial": bool(c.get("trial_reels", True)), "graduation": g if g in GRADUATION else "SS_PERFORMANCE",
            "share_to_feed": bool(c.get("share_to_feed", True)), "first_comment": bool(c.get("first_comment", True)),
            "cover": str(c.get("cover") or "a"), "music": "" if (ROOT / "skits" / f"{key}.json").exists() else igaudio.default()}


def caption(video, log=print):
    """The AI's Instagram caption (hook, the comment keyword line, hashtags) + first comment - the same writer and
    hashtag settings as the Postiz drafts."""
    import postiz
    out = postiz.captions(video, chans=[{"id": "ig", "identifier": "instagram", "name": "Instagram"}], log=log)
    ig = out.get("ig") or {}
    return {"caption": ig.get("content") or "", "comment": ig.get("comment") or ""}


def container_body(spec, video_url=None):
    body = {"media_type": "REELS", "caption": str(spec.get("caption") or "")[:2200],
            "share_to_feed": bool(spec.get("share_to_feed", True))}
    if video_url:
        body["video_url"] = video_url
    else:
        body["upload_type"] = "resumable"
    if spec.get("cover_url"):
        body["cover_url"] = spec["cover_url"]
    elif spec.get("thumb_offset") is not None:
        body["thumb_offset"] = int(spec["thumb_offset"])
    if spec.get("song"):
        body["audio_configuration"] = igaudio.configuration(spec["song"])
    if spec.get("trial"):
        g = str(spec.get("graduation") or "SS_PERFORMANCE").upper()
        body["trial_params"] = {"graduation_strategy": g if g in GRADUATION else "SS_PERFORMANCE"}
    return body


def _rupload(uri, token, path):
    """Facebook-login tokens: send the file itself (resumable upload, one piece)."""
    data = path.read_bytes()
    req = urllib.request.Request(uri, data=data, method="POST",
                                 headers={**igreply.UA, "Authorization": f"OAuth {token}", "offset": "0",
                                          "file_size": str(len(data))})
    try:
        with urllib.request.urlopen(req, timeout=600) as r:
            return json.load(r)
    except urllib.error.HTTPError as exc:
        raise PostError(f"Instagram refused the upload ({exc.code}): "
                        f"{exc.read().decode('utf-8', 'replace')[:300].replace(token, '***')}") from None


def wait_ready(cid, token, log=print, sleep=time.sleep):
    waited = 0
    while True:
        st = igreply._call("GET", cid, token, fields="status_code,status")
        code = st.get("status_code")
        if code == "FINISHED":
            return
        if code in ("ERROR", "EXPIRED"):
            raise PostError(f"Instagram couldn't process the video ({code}): {st.get('status') or ''}".strip())
        if waited >= POLL_MAX:
            raise PostError("Instagram is still processing the video after 15 minutes - try again later")
        if waited % 60 == 0:
            log(f"[instagram] Instagram is processing the video ({code or 'waiting'})...")
        sleep(POLL)
        waited += POLL


NO_PERMISSION = "does not have permission"


def create_container(uid, token, spec, video_url=None, log=print):
    """POST <uid>/media. "Application does not have permission for this action" (production 2026-12-06, a trial reel
    with a cover link): tried once more with the cover as a frame instead of a link; if a trial reel is still refused,
    it says so plainly - it is never quietly posted as a normal Reel (that would go to every follower).
    A song picked automatically that Instagram refuses is left out; one you picked yourself stops the post."""
    song = spec.get("song")
    if song:
        try:
            return igreply._json_call(f"{uid}/media", token, container_body(spec, video_url))
        except igreply.IgError as exc:
            if not song.get("auto"):
                raise PostError(f"Instagram refused the Reel with '{song['title']}' on it: {exc}. Pick another song, or "
                                "\"No song\".") from None
            log(f"[instagram] refused with the song '{song['title']}' ({exc}) - posting it without a song")
            spec.pop("song")
    try:
        return igreply._json_call(f"{uid}/media", token, container_body(spec, video_url))
    except igreply.IgError as exc:
        if NO_PERMISSION not in str(exc):
            raise
        first = exc
    if spec.get("cover_url"):
        log("[instagram] Instagram refused it (no permission) - trying again with the cover's frame instead of the "
            "cover picture")
        spec2 = {k: v for k, v in spec.items() if k != "cover_url"}
        try:
            got = igreply._json_call(f"{uid}/media", token, container_body(spec2, video_url))
            spec.pop("cover_url", None)
            log("[instagram] that worked: the cover picture link was the problem - the Reel uses the cover's frame")
            return got
        except igreply.IgError as exc:
            if NO_PERMISSION not in str(exc):
                raise
            first = exc
    if spec.get("trial"):
        raise PostError(f"{first}. Instagram doesn't let this app post TRIAL reels (Meta's API only allows them for "
                        "some accounts / apps). Untick \"🧪 Trial reel\" in the 📸 Instagram box (or Settings -> Posting -> 📸 Instagram "
                        "-> Post as trial reels) and post it as a normal Reel.") from None
    raise PostError(f"{first}. The token lacks a permission Instagram needs to post - make a new token with "
                    "instagram_content_publish (Settings -> Posting -> 📸 Instagram).") from None


def post(key, spec, log=print, sleep=time.sleep):
    """Publish output/<key>.mp4 as a Reel. spec = {caption, trial, graduation, share_to_feed, comment, cover, music
    ("auto" / a song id of your list / "")}."""
    token, uid = igreply.creds()
    if not token or not uid:
        raise PostError("Add your Instagram token and account id first (Settings -> Posting -> 📸 Instagram)")
    mp4 = OUT / f"{key}.mp4"
    if not mp4.exists():
        raise PostError(f"no video {key}")
    if twice(STORE, key, spec):
        raise PostError(twice(STORE, key, spec))
    spec = dict(spec)
    song = igaudio.choose(spec.get("music"), load())
    if spec.get("music") and not song and spec["music"] != "auto":
        raise PostError("The song you picked isn't in your Instagram song list any more - pick another one")
    if song and token.startswith("IG"):
        log("[instagram] no song: Instagram only gives its music to Facebook-login tokens (EAA...)")
        song = None
    if song:
        spec["song"] = song
        log(f"[instagram] song: {song['title']} - {song['artist']}" + (" (picked from your list)" if song.get("auto") else ""))
    report(0.05, "Checking the video")
    reel = reels_copy(key, mp4, log)
    # the cover: the picture with the title (A / B) as cover_url when it can be linked, else its frame's moment
    import postiz
    pic, ms, which = postiz.cover_for(key, mp4, {"cover": spec.get("cover") or defaults(key)["cover"]})
    if ms is not None:
        spec["thumb_offset"] = ms
    ig_login = token.startswith("IG")
    video_url = None
    import zipline
    # Instagram fetches the video from a Zipline link whenever Zipline is set up (every kind of token): the direct
    # upload of a Facebook-login token failed with ProcessingFailedError on a 17.5 MB Reel while the link worked
    # (production 2026-12-06). Without Zipline a Facebook-login token sends the file itself (rupload).
    if zipline.configured():
        report(0.15, "Uploading to Zipline")
        video_url = zipline.upload(reel, log=log)
    elif ig_login:
        raise PostError("Instagram has to fetch the video from a public link, and Zipline isn't set up "
                        "(Settings -> Posting -> 🔗 Zipline). Add your Zipline address and token, then post again.")
    if pic:                                          # cover A / B (with the title) for every kind of token: Instagram
        import zipline                               # fetches it from a link (a Facebook-login post used only the
        if zipline.configured():                     # frame before, production 2026-12-05)
            try:
                spec["cover_url"] = zipline.upload(pic, log=log)
            except Exception as exc:                 # the frame's moment still works
                log(f"[instagram] cover not linked ({exc}) - using its frame instead")
        else:
            log("[instagram] cover: Zipline isn't set up, so Instagram gets the cover's frame (no title on it)")
    linked = bool(video_url)                         # already a link: no second fallback
    for attempt in (1, 2, 3):
        try:
            report(0.35, "Sending it to Instagram")
            created = create_container(uid, token, spec, video_url, log)
            cid = created.get("id")
            if not cid:
                raise PostError(f"Instagram gave no container: {created}")
            if not video_url:
                report(0.45, "Uploading the video")
                _rupload(created.get("uri") or f"https://rupload.facebook.com/ig-api-upload/{igreply.VERSION}/{cid}",
                         token, reel)
            report(0.55, "Instagram is processing it")
            wait_ready(cid, token, log, sleep)
            break
        except PostError as exc:
            # "Request processing failed" (ProcessingFailedError) on the upload, production 2026-12-06 - with and
            # without the cover link. First once more without the cover link (the post that worked had none), then
            # Instagram fetches the video itself from a Zipline link (video_url) instead of the direct upload.
            if attempt == 3 or "permission" in str(exc).lower():
                raise
            if (spec.get("song") or {}).get("auto"):
                log(f"[instagram] {exc} - trying once more without the song")
                spec.pop("song")
                continue
            if spec.get("cover_url"):
                log(f"[instagram] {exc} - trying once more without the cover picture link (the cover's frame instead)")
                spec.pop("cover_url", None)
                continue
            import zipline
            if ig_login or linked or not zipline.configured():
                raise
            log(f"[instagram] {exc} - trying once more with Instagram fetching the video from a Zipline link")
            report(0.4, "Uploading to Zipline")
            video_url, linked = zipline.upload(reel, log=log), True
    report(0.85, "Publishing")
    rec = {"media_id": "", "permalink": "", "trial": bool(spec.get("trial")),
           "graduation": container_body(spec).get("trial_params", {}).get("graduation_strategy"),
           "caption": spec.get("caption") or "", "cover": which, "at": time.time()}
    if spec.get("song"):                             # (gone when Instagram refused it)
        rec["song"] = {k: spec["song"][k] for k in ("id", "title", "artist")}

    def send():
        rec["media_id"] = igreply._json_call(f"{uid}/media_publish", token, {"creation_id": cid}).get("id")
        if not rec["media_id"]:
            raise igreply.said(PostError, "Instagram's answer had no media id", ValueError())
    publish(STORE, key, rec, send, log)
    media, link = rec["media_id"], ""
    try:
        link = igreply._call("GET", media, token, fields="permalink").get("permalink") or ""
    except Exception:
        pass
    rec["permalink"] = link
    if spec.get("comment"):
        try:
            igreply._call("POST", f"{media}/comments", token, message=str(spec["comment"])[:2200])
            rec["comment"] = spec["comment"]
        except Exception as exc:
            log(f"[instagram] the first comment failed: {exc}")
    remember(key, rec)
    try:
        import stats
        stats.update(key, {"ig_id": media, **({"posted_cover": which} if which in ("a", "b") else {})})
    except Exception as exc:
        log(f"[instagram] not linked in Stats: {exc}")
    report(1.0, "Posted")
    log(f"[instagram] posted{' as a trial reel' if rec['trial'] else ''}: {link or media}")
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--spec", help="JSON file: caption, trial, graduation, share_to_feed, comment, cover")
    ap.add_argument("--check", action="store_true", help="only check the video against the Reel spec")
    a = ap.parse_args()
    if a.check:
        mp4 = OUT / f"{a.video}.mp4"
        info = probe(mp4)
        print(json.dumps({**info, "problems": spec_problems(info, mp4.stat().st_size)}, indent=1))
        return
    spec = json.loads(Path(a.spec).read_text(encoding="utf-8")) if a.spec else {}
    if a.spec:
        spec["asked"] = Path(a.spec).stat().st_mtime            # (igpost.twice)
    try:
        post(a.video, spec)
    except (PostError, igreply.IgError) as exc:
        print(f"ERROR: {exc}")
        sys.exit(1)


if __name__ == "__main__":
    main()
