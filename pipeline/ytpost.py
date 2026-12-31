"""Upload a finished video to the user's YouTube channel (a Short) straight from the studio.

The user's choice (2026-12-06): YouTube was a Postiz draft; now the Videos page's ▶ YouTube button (and the 📅
calendar) runs this as a job (`python pipeline/ytpost.py <video key> --spec <json>`).

Access: the user's own Google OAuth client (Settings -> Posting -> ▶ YouTube: client id + secret - the same one the Stats
retention numbers use) and a refresh token made by 🔑 Connect YouTube (`auth_url` -> Google's consent page -> the
studio's `/api/youtube/callback` on this PC -> `finish_connect` swaps the code for tokens, PKCE). The scopes cover
uploading, comments and the read-only stats (`SCOPES`). An API key alone can never upload.

Upload (YouTube Data API v3): resumable `POST upload/youtube/v3/videos?uploadType=resumable&part=snippet,status`
(title, description, tags, category, privacyStatus, selfDeclaredMadeForKids) -> the Location URL -> `PUT` the file ->
the video resource. A vertical video up to 3 minutes is a Short by itself. Then the cover (`thumbnails/set`, needs a
verified channel - a failure is only logged) and the first comment (`commentThreads`). Recorded in
`output/youtube.json` {video: [{video_id, url, privacy, at, ...}]} and Stats (`stats.update(key, {"yt_id"})`).

Quota: Google gives 10,000 units a day (Pacific time); an upload costs 1,600, a cover or comment 50 - about 6
uploads a day. `quota()` keeps today's count in `build/youtube_quota.json`.

Discord (the user, 2026-12-06: "it posts a youtube link and a comment to a discord channel ... after the youtube video
is posted either now or from schedule"): spec `discord` = the message (the AI's announcement, editable in the box;
"" = none). After the upload `tell_discord` posts it + the link to Settings `youtube.discord_webhook` (a channel's
webhook: Server settings -> Integrations -> Webhooks); Discord shows the link as a player. A private video isn't
announced. A failure is only logged - the video is up.
"""
import argparse
import base64
import datetime
import hashlib
import json
import secrets
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import igpost  # noqa: E402
import igreply  # noqa: E402
import settings as S  # noqa: E402
from progress import report  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "output"
STORE = OUT / "youtube.json"
QUOTA = ROOT / "build" / "youtube_quota.json"
AUTH = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN = "https://oauth2.googleapis.com/token"
API = "https://www.googleapis.com/youtube/v3"
UPLOAD = "https://www.googleapis.com/upload/youtube/v3"
SCOPES = ["https://www.googleapis.com/auth/youtube.upload", "https://www.googleapis.com/auth/youtube.force-ssl",
          "https://www.googleapis.com/auth/youtube.readonly", "https://www.googleapis.com/auth/yt-analytics.readonly"]
UA = {"User-Agent": "LowPolyStudio/1.0"}
WEBHOOK_HOSTS = ("discord.com", "discordapp.com", "ptb.discord.com", "canary.discord.com")
SHORT_S = 180                         # a vertical video up to this long is a Short
DAY_UNITS = 10000
COST = {"upload": 1600, "thumbnail": 50, "comment": 50}
PRIVACY = ("public", "unlisted", "private")
CATEGORIES = {"24": "Entertainment", "1": "Film & Animation", "23": "Comedy", "27": "Education", "28": "Science & Tech",
              "22": "People & Blogs", "20": "Gaming"}


class YtError(Exception):
    lost = False                                     # as igreply.IgError


def cfg():
    return S.load_settings().get("youtube") or {}


def configured(c=None):
    c = cfg() if c is None else c
    return all(str(c.get(k) or "").strip() for k in ("client_id", "client_secret", "refresh_token"))


def has_client(c=None):
    c = cfg() if c is None else c
    return all(str(c.get(k) or "").strip() for k in ("client_id", "client_secret"))


# ----------------------------------------------------------------------------- connecting (OAuth, once)
def _b64(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def auth_url(redirect, c=None):
    """-> (the consent page URL, state, PKCE verifier). The verifier stays in the server's memory until the callback."""
    c = cfg() if c is None else c
    if not has_client(c):
        raise YtError("Add your Google OAuth client id and secret first (Settings -> Posting -> ▶ YouTube)")
    state, verifier = secrets.token_urlsafe(16), secrets.token_urlsafe(48)
    q = {"client_id": c["client_id"].strip(), "redirect_uri": redirect, "response_type": "code",
         "scope": " ".join(SCOPES), "access_type": "offline", "prompt": "consent", "state": state,
         "code_challenge": _b64(hashlib.sha256(verifier.encode()).digest()), "code_challenge_method": "S256",
         "include_granted_scopes": "true"}
    return f"{AUTH}?{urllib.parse.urlencode(q)}", state, verifier


def _post_form(url, data, hide=()):
    req = urllib.request.Request(url, data=urllib.parse.urlencode(data).encode(),
                                 headers={**UA, "Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", "replace")[:400]
        for h in hide:
            if h:
                body = body.replace(h, "***")
        try:
            e = json.loads(body)
            body = e.get("error_description") or e.get("error") or body
        except Exception:
            pass
        raise YtError(f"Google said no ({exc.code}): {body}") from None


def finish_connect(code, redirect, verifier, c=None):
    """The consent page sent the user back with a code: keep the refresh token (only youtube.refresh_token is
    written into config/settings.json) and the channel's name. -> {channel, title}."""
    c = cfg() if c is None else c
    tok = _post_form(TOKEN, {"code": code, "client_id": c["client_id"].strip(),
                             "client_secret": c["client_secret"].strip(), "redirect_uri": redirect,
                             "grant_type": "authorization_code", "code_verifier": verifier},
                     hide=[c.get("client_secret")])
    if not tok.get("refresh_token"):
        raise YtError("Google gave no refresh token - remove the studio's access at myaccount.google.com/permissions "
                      "and connect again")
    ch = _api("GET", "channels", tok["access_token"], part="snippet", mine="true")
    item = (ch.get("items") or [{}])[0]
    _store({"refresh_token": tok["refresh_token"], "connected_as": (item.get("snippet") or {}).get("title") or "",
            **({"channel_id": item["id"]} if item.get("id") and not str(c.get("channel_id") or "").strip() else {})})
    return {"channel": item.get("id"), "title": (item.get("snippet") or {}).get("title")}


def _store(values):
    """Only these youtube.* keys change in config/settings.json (Settings' Save sends secrets masked)."""
    raw = {}
    if S.SETTINGS_FILE.exists():
        raw = json.loads(S.SETTINGS_FILE.read_text(encoding="utf-8-sig"))
    raw.setdefault("youtube", {}).update(values)
    S.write_json(S.SETTINGS_FILE, raw)


_TOKEN = {}


def access_token(c=None):
    c = cfg() if c is None else c
    if not configured(c):
        raise YtError("Connect YouTube first (Settings -> Posting -> ▶ YouTube -> 🔑 Connect YouTube)")
    if _TOKEN.get("rt") == c["refresh_token"] and _TOKEN.get("until", 0) > time.time() + 60:
        return _TOKEN["at"]
    tok = _post_form(TOKEN, {"client_id": c["client_id"].strip(), "client_secret": c["client_secret"].strip(),
                             "refresh_token": c["refresh_token"].strip(), "grant_type": "refresh_token"},
                     hide=[c.get("client_secret"), c.get("refresh_token")])
    _TOKEN.update(rt=c["refresh_token"], at=tok["access_token"], until=time.time() + int(tok.get("expires_in", 3000)))
    return tok["access_token"]


def _api(method, path, token, body=None, base=API, ctype="application/json", raw=None, timeout=60, **params):
    url = f"{base}/{path}" + (f"?{urllib.parse.urlencode(params)}" if params else "")
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    headers = {**UA, "Authorization": f"Bearer {token}"}
    if data is not None:
        headers["Content-Type"] = ctype
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            txt = r.read()
            return json.loads(txt) if txt else {}
    except urllib.error.HTTPError as exc:
        raise igreply.said(YtError, _why(exc), exc) from None
    except igreply.NET as exc:
        raise igreply.no_answer(YtError, "YouTube", exc) from None


def _why(exc):
    body = exc.read().decode("utf-8", "replace")[:600]
    try:
        err = json.loads(body).get("error") or {}
        reason = ((err.get("errors") or [{}])[0]).get("reason") or ""
        msg = err.get("message") or body
    except Exception:
        reason, msg = "", body
    if reason == "quotaExceeded" or "quota" in msg.lower():
        msg += " - YouTube's daily allowance is used up (about 6 uploads a day); it starts again at midnight Pacific time"
    elif reason in ("uploadLimitExceeded",):
        msg += " - YouTube's own upload limit for your channel today"
    elif exc.code == 403 and "scope" in msg.lower():
        msg += " - connect YouTube again (Settings -> Posting -> ▶ YouTube) so the studio may upload"
    return f"YouTube said no ({exc.code}{', ' + reason if reason else ''}): {msg}"


def check():
    """Settings' ✓ line. -> {ok, title, quota, error}."""
    c = cfg()
    if not has_client(c):
        return {"ok": False, "error": "Add your Google OAuth client id and secret, then 🔑 Connect YouTube."}
    if not configured(c):
        return {"ok": False, "error": "Not connected yet - press 🔑 Connect YouTube (on this PC)."}
    try:
        ch = _api("GET", "channels", access_token(c), part="snippet", mine="true")
        item = (ch.get("items") or [{}])[0]
        return {"ok": True, "title": (item.get("snippet") or {}).get("title") or "your channel",
                "channel": item.get("id"), "quota": quota()}
    except YtError as exc:
        return {"ok": False, "error": str(exc)}


# ----------------------------------------------------------------------------- quota
def _pacific_day(now=None):
    now = time.time() if now is None else now
    return datetime.datetime.fromtimestamp(now - 8 * 3600, datetime.timezone.utc).strftime("%Y-%m-%d")


def quota(now=None):
    """Today's use (YouTube's day = Pacific time): {day, units, uploads, left_uploads}."""
    day = _pacific_day(now)
    q = S.read_json(QUOTA, {})
    if q.get("day") != day:
        q = {"day": day, "units": 0, "uploads": 0}
    q["left_uploads"] = max(0, (DAY_UNITS - q["units"]) // COST["upload"])
    return q


def spend(what, now=None):
    q = quota(now)
    q["units"] += COST[what]
    if what == "upload":
        q["uploads"] += 1
    q.pop("left_uploads", None)
    QUOTA.parent.mkdir(parents=True, exist_ok=True)
    S.write_json(QUOTA, q)


# ----------------------------------------------------------------------------- the video
def problems(info, size):
    """What stops the upload ([] = fine). Notes (not a Short) are in `notes`."""
    out = []
    if info["seconds"] < 1:
        out.append("it is shorter than a second")
    if size > 256 * 1024 ** 3:
        out.append("it is too big")
    return out


def notes(info):
    w, h = info["width"], info["height"]
    out = []
    if info["seconds"] > SHORT_S:
        out.append(f"it is {info['seconds']:.0f} s long, so YouTube makes it a normal video, not a Short (3 min at most)")
    if w and h and w > h:
        out.append("it is wider than tall, so YouTube makes it a normal video, not a Short")
    return out


def load():
    return S.read_json(STORE, {}, must=True)


def remember(key, rec):
    igpost.keep(STORE, key, rec)


def posted(key):
    recs = load().get(key) or []
    return recs[-1] if recs else None


def defaults():
    c = cfg()
    p = str(c.get("privacy") or "public")
    cat = str(c.get("category") or "24")
    return {"privacy": p if p in PRIVACY else "public", "made_for_kids": bool(c.get("made_for_kids", False)),
            "first_comment": bool(c.get("first_comment", True)), "cover": str(c.get("cover") or "a"),
            "category": cat if cat in CATEGORIES else "24"}


def caption(video, log=print):
    """The AI's YouTube title, description (with #shorts) and tags + first comment + the Discord announcement - the
    Postiz drafts' writer (one AI call for both)."""
    import postiz
    out = postiz.captions(video, chans=[{"id": "yt", "identifier": "youtube", "name": "YouTube"},
                                        {"id": "dc", "identifier": "discord", "name": "Discord"}], log=log)
    yt, dc = out.get("yt") or {}, out.get("dc") or {}
    return {"title": yt.get("title") or "", "caption": yt.get("content") or "", "tags": yt.get("tags") or [],
            "comment": yt.get("comment") or "", "discord": dc.get("content") or ""}


def webhook_ok(url):
    """A Discord webhook address: https://discord.com/api/webhooks/<id>/<token>."""
    try:
        u = urllib.parse.urlparse(str(url or "").strip())
    except ValueError:
        return False
    return u.scheme == "https" and u.hostname in WEBHOOK_HOSTS and u.path.startswith("/api/webhooks/") \
        and len([p for p in u.path.split("/") if p]) >= 4


def discord_on(c=None):
    """Discord announcements are set up (a webhook) and switched on."""
    c = cfg() if c is None else c
    return bool(c.get("discord", True)) and webhook_ok(c.get("discord_webhook"))


def discord_message(text, url, title=""):
    """The message: the text, then the link on its own line (Discord turns it into a player). {title} / {url} work."""
    text = str(text or "").strip().replace("{title}", title or "")
    if "{url}" in text:
        msg = text.replace("{url}", url)
    else:
        msg = f"{text}\n{url}" if text else url
    return msg[:2000]


def tell_discord(text, url, title="", c=None, log=print):
    """Post the message to the Discord webhook. Never mentions @everyone / roles. True when Discord took it."""
    c = cfg() if c is None else c
    hook = str(c.get("discord_webhook") or "").strip()
    if not webhook_ok(hook):
        raise YtError("no Discord webhook (Settings -> Posting -> ▶ YouTube -> Discord webhook URL)")
    body = {"content": discord_message(text, url, title), "allowed_mentions": {"parse": []}}
    req = urllib.request.Request(hook + ("&" if "?" in hook else "?") + "wait=true", data=json.dumps(body).encode(),
                                 method="POST", headers={**UA, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            r.read()
        return True
    except urllib.error.HTTPError as exc:
        try:
            msg = json.loads(exc.read().decode("utf-8", "replace")).get("message") or exc.reason
        except Exception:
            msg = exc.reason
        hint = " - the webhook was deleted or the address is wrong" if exc.code in (401, 404) else ""
        raise YtError(f"Discord said no ({exc.code}: {msg}){hint}") from None
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise YtError(f"Discord wasn't reachable ({getattr(exc, 'reason', exc)})") from None


def video_body(spec):
    d = defaults()
    p = spec.get("privacy") if spec.get("privacy") in PRIVACY else d["privacy"]
    cat = str(spec.get("category") or d["category"])
    tags = [str(t).lstrip("#")[:60] for t in (spec.get("tags") or []) if str(t).strip()]
    while tags and len(",".join(tags)) > 480:           # YouTube: 500 characters of tags in all
        tags.pop()
    title = " ".join(str(spec.get("title") or "").replace("<", "").replace(">", "").split())[:100] or "New video"
    return {"snippet": {"title": title, "description": str(spec.get("caption") or "").replace("<", "").replace(">", "")[:5000],
                        "tags": tags, "categoryId": cat if cat in CATEGORIES else "24"},
            "status": {"privacyStatus": p, "selfDeclaredMadeForKids": bool(spec.get("made_for_kids", d["made_for_kids"])),
                       "embeddable": True}}


def upload(path, body, token, log=print):
    """Resumable upload in one PUT -> the video resource."""
    size = path.stat().st_size
    req = urllib.request.Request(f"{UPLOAD}/videos?uploadType=resumable&part=snippet,status",
                                 data=json.dumps(body).encode(), method="POST",
                                 headers={**UA, "Authorization": f"Bearer {token}",
                                          "Content-Type": "application/json; charset=UTF-8",
                                          "X-Upload-Content-Length": str(size), "X-Upload-Content-Type": "video/mp4"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            loc = r.headers.get("Location")
    except urllib.error.HTTPError as exc:
        raise YtError(_why(exc)) from None
    except igreply.NET as exc:                       # only asking where to upload: nothing is there yet
        raise YtError(str(igreply.no_answer(YtError, "YouTube", exc))) from None
    if not loc:
        raise YtError("YouTube gave no upload address")
    put = urllib.request.Request(loc, data=path.read_bytes(), method="PUT",
                                 headers={**UA, "Authorization": f"Bearer {token}", "Content-Type": "video/mp4"})
    try:
        with urllib.request.urlopen(put, timeout=1800) as r:
            return json.load(r)
    except urllib.error.HTTPError as exc:
        raise igreply.said(YtError, "the upload: " + _why(exc), exc) from None
    except igreply.NET as exc:
        raise igreply.no_answer(YtError, "YouTube", exc) from None


def post(key, spec, log=print):
    """Upload output/<key>.mp4. spec = {title, caption, tags, privacy, made_for_kids, comment, cover, category}."""
    c = cfg()
    if not configured(c):
        raise YtError("Connect YouTube first (Settings -> Posting -> ▶ YouTube -> 🔑 Connect YouTube)")
    mp4 = igreply.file_for(key, "youtube", OUT)         # without the comment keyword when there's such a copy
    if not mp4.exists():
        raise YtError(f"no video {key}")
    if igpost.twice(STORE, key, spec):
        raise YtError(igpost.twice(STORE, key, spec))
    report(0.05, "Checking the video")
    info = igpost.probe(mp4)
    bad = problems(info, mp4.stat().st_size)
    if bad:
        raise YtError("YouTube won't take this video: " + "; ".join(bad))
    for n in notes(info):
        log(f"[youtube] note: {n}")
    q = quota()
    if q["left_uploads"] < 1:
        raise YtError(f"YouTube's daily allowance is used up ({q['uploads']} upload(s) today) - it starts again at "
                      "midnight Pacific time; schedule it for tomorrow")
    token = access_token(c)
    report(0.2, "Uploading to YouTube")
    body = video_body(spec)
    short = info["seconds"] <= SHORT_S and info["height"] >= info["width"]
    rec = {"video_id": "", "url": "", "permalink": "", "short": short, "privacy": body["status"]["privacyStatus"],
           "title": body["snippet"]["title"], "cover": None, "at": time.time()}

    def send():
        res = upload(mp4, body, token, log)
        vid = rec["video_id"] = res.get("id")
        if not vid:
            raise igreply.said(YtError, f"YouTube gave no video id: {str(res)[:200]}", ValueError())
        rec["url"] = rec["permalink"] = f"https://youtube.com/shorts/{vid}" if short else f"https://youtu.be/{vid}"
    igpost.publish(STORE, key, rec, send, log)
    vid, url = rec["video_id"], rec["url"]
    spend("upload")
    import postiz
    pic, _ms, which = postiz.cover_for(key, mp4, {"cover": spec.get("cover") or defaults()["cover"]})
    if pic and Path(pic).stat().st_size < 2 * 1024 * 1024:
        report(0.8, "Setting the cover")
        try:
            _api("POST", "thumbnails/set", token, base=UPLOAD, ctype="image/jpeg", raw=Path(pic).read_bytes(),
                 videoId=vid)
            spend("thumbnail")
        except YtError as exc:
            which = None
            log(f"[youtube] cover not set ({exc}) - custom covers need a verified channel (youtube.com/verify); "
                "Shorts often show a frame anyway")
    rec["cover"] = which
    if spec.get("comment"):
        report(0.9, "Adding the first comment")
        try:
            _api("POST", "commentThreads", token, part="snippet",
                 body={"snippet": {"videoId": vid, "topLevelComment": {"snippet": {"textOriginal": str(spec["comment"])[:9000]}}}})
            spend("comment")
            rec["comment"] = spec["comment"]
        except YtError as exc:
            log(f"[youtube] the first comment failed: {exc}")
    if str(spec.get("discord") or "").strip():
        if rec["privacy"] == "private":
            log("[youtube] not announced on Discord: the video is private")
        elif not discord_on(c):
            log("[youtube] not announced on Discord: no webhook set up (Settings -> Posting -> ▶ YouTube) or it's switched off")
        else:
            report(0.95, "Telling Discord")
            try:
                tell_discord(spec["discord"], url, rec["title"], c, log)
                rec["discord"] = True
                log("[youtube] the link was posted on Discord")
            except YtError as exc:
                rec["discord_error"] = str(exc)
                log(f"[youtube] Discord: {exc}")
    remember(key, rec)
    try:
        import stats
        stats.update(key, {"yt_id": vid})
    except Exception as exc:
        log(f"[youtube] not linked in Stats: {exc}")
    report(1.0, "Uploaded")
    log(f"[youtube] uploaded ({rec['privacy']}{', a Short' if short else ''}): {url}")
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video", nargs="?")
    ap.add_argument("--spec", help="JSON file: title, caption, tags, privacy, made_for_kids, comment, cover, category")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--discord-test", action="store_true", help="send a test message to the Discord webhook")
    a = ap.parse_args()
    if a.discord_test:
        tell_discord("👋 A test from Low Poly Studio - new YouTube videos will be announced here like this:",
                     "https://youtube.com/@YouTube")
        print("sent")
        return
    if a.check or not a.video:
        print(json.dumps(check(), indent=1))
        return
    spec = json.loads(Path(a.spec).read_text(encoding="utf-8")) if a.spec else {}
    if a.spec:
        spec["asked"] = Path(a.spec).stat().st_mtime            # (igpost.twice)
    try:
        post(a.video, spec)
    except YtError as exc:
        print(f"ERROR: {exc}")
        sys.exit(1)


if __name__ == "__main__":
    main()
