"""Send a finished video to the user's TikTok inbox as a draft, straight from the studio.

The user's choice (2026-12-06): TikTok's Content Posting API with only `video.upload` (the "upload as a draft"
route): the studio uploads the video, TikTok sends the user a notification in the app, and they write the caption,
pick a sound and post it there. The studio never posts publicly on its own. Videos page 🎵 TikTok button (and the
📅 calendar) runs this as a job (`python pipeline/ttpost.py <video key> --spec <json>`).

Access: the user's own TikTok developer app (Settings -> 🎵 TikTok: client key + secret; products Login Kit (Desktop)
+ Content Posting API, scopes user.info.basic + video.upload; the redirect URI `http://127.0.0.1:<port>/api/tiktok/
callback/` registered). 🔑 Connect TikTok: `auth_url` -> TikTok's consent page -> `/api/tiktok/callback` ->
`finish_connect` (PKCE; TikTok's desktop flow wants the code_challenge as the HEX sha256 of the verifier, not base64).
Access tokens last 24 h and refresh tokens a year, and a refresh may hand back a NEW refresh token - so every refresh
writes it back (`_store`), and the access token is shared between job processes in `build/tiktok_token.json`.
Until TikTok approves the app (App Review) it runs in Sandbox: only the sandbox's target users can connect, and the
drafts still arrive in their real TikTok inbox.

Upload: `POST /v2/post/publish/inbox/video/init/` {source_info: FILE_UPLOAD, video_size, chunk_size,
total_chunk_count} -> publish_id + upload_url -> `PUT` each chunk with Content-Range (5-64 MB chunks, the last one
takes the rest; under 5 MB = one chunk) -> `POST /v2/post/publish/status/fetch/` until SEND_TO_USER_INBOX (or
FAILED). TikTok allows 5 drafts waiting in the inbox per 24 h (spam_risk_too_many_pending_share). Drafts carry no
caption: the AI's caption is kept with the record so the Videos page can copy it.
Recorded in `output/tiktok.json` {video: [{publish_id, status, caption, at}]}.
"""
import argparse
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
STORE = OUT / "tiktok.json"
TOKEN_CACHE = ROOT / "build" / "tiktok_token.json"
AUTH = "https://www.tiktok.com/v2/auth/authorize/"
API = "https://open.tiktokapis.com/v2"
SCOPES = ["user.info.basic", "video.upload"]
UA = {"User-Agent": "LowPolyStudio/1.0"}
MB = 1024 * 1024
CHUNK = 10 * MB                     # 5-64 MB allowed; the last chunk takes the remainder (up to 128 MB)
MAX_S = 600                         # TikTok's upload limit for apps: 10 minutes
MIN_S = 3
POLL = 5
WAIT_S = 600
PENDING_MAX = 5                     # drafts waiting in the inbox per 24 h


class TtError(Exception):
    lost = False                                     # as igreply.IgError


def cfg():
    return S.load_settings().get("tiktok") or {}


def has_client(c=None):
    c = cfg() if c is None else c
    return all(str(c.get(k) or "").strip() for k in ("client_key", "client_secret"))


def configured(c=None):
    c = cfg() if c is None else c
    return has_client(c) and bool(str(c.get("refresh_token") or "").strip())


def redirect_for(port):
    return f"http://127.0.0.1:{port or 8765}/api/tiktok/callback/"


# ----------------------------------------------------------------------------- connecting (OAuth, once)
def challenge(verifier):
    """TikTok's desktop PKCE: hex sha256 (its docs and its servers - base64url is refused)."""
    return hashlib.sha256(verifier.encode()).hexdigest()


def auth_url(redirect, c=None):
    """-> (the consent page URL, state, PKCE verifier)."""
    c = cfg() if c is None else c
    if not has_client(c):
        raise TtError("Add your TikTok app's client key and secret first (Settings -> 🎵 TikTok)")
    state = secrets.token_urlsafe(16)
    verifier = secrets.token_urlsafe(48)[:64]
    q = {"client_key": c["client_key"].strip(), "scope": ",".join(SCOPES), "response_type": "code",
         "redirect_uri": redirect, "state": state, "code_challenge": challenge(verifier),
         "code_challenge_method": "S256"}
    return f"{AUTH}?{urllib.parse.urlencode(q)}", state, verifier


def _hide(text, hide):
    for h in hide:
        if h:
            text = text.replace(str(h), "***")
    return text


def _post_form(url, data, hide=()):
    req = urllib.request.Request(url, data=urllib.parse.urlencode(data).encode(),
                                 headers={**UA, "Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            out = json.load(r)
    except urllib.error.HTTPError as exc:
        body = _hide(exc.read().decode("utf-8", "replace")[:400], hide)
        try:
            e = json.loads(body)
            body = e.get("error_description") or e.get("error") or body
        except Exception:
            pass
        raise TtError(f"TikTok said no ({exc.code}): {body}") from None
    except urllib.error.URLError as exc:
        raise TtError(f"couldn't reach TikTok ({exc.reason})") from None
    if out.get("error") and not out.get("access_token"):
        raise TtError(f"TikTok said no: {_hide(str(out.get('error_description') or out.get('error')), hide)}")
    return out


def finish_connect(code, redirect, verifier, c=None):
    """The consent page sent the user back with a code: keep the refresh token and the account's name."""
    c = cfg() if c is None else c
    tok = _post_form(f"{API}/oauth/token/", {"client_key": c["client_key"].strip(),
                                             "client_secret": c["client_secret"].strip(), "code": code,
                                             "grant_type": "authorization_code", "redirect_uri": redirect,
                                             "code_verifier": verifier}, hide=[c.get("client_secret"), code])
    scopes = set(str(tok.get("scope") or "").replace(" ", "").split(","))
    if "video.upload" not in scopes:
        raise TtError("TikTok didn't allow uploading (video.upload) - add the Content Posting API to your app and "
                      "connect again")
    _keep_access(tok)
    name = ""
    try:
        name = _user(tok["access_token"]).get("display_name") or ""
    except TtError:
        pass
    _store({"refresh_token": tok["refresh_token"], "connected_as": name, "open_id": tok.get("open_id") or ""})
    return {"name": name, "open_id": tok.get("open_id")}


def _store(values):
    """Only these tiktok.* keys change in config/settings.json (Settings' Save never sends them)."""
    raw = {}
    if S.SETTINGS_FILE.exists():
        raw = json.loads(S.SETTINGS_FILE.read_text(encoding="utf-8-sig"))
    raw.setdefault("tiktok", {}).update(values)
    S.write_json(S.SETTINGS_FILE, raw)


def disconnect():
    """🔌 Disconnect (the user, 2026-12-06: to record the connect step again for TikTok's App Review): TikTok is asked
    to revoke the studio's access (so its consent page shows again), then the login is forgotten here. Never fails:
    a revoke TikTok refuses still forgets it here."""
    c = cfg()
    revoked = False
    if configured(c):
        try:
            _post_form(f"{API}/oauth/revoke/", {"client_key": c["client_key"].strip(),
                                                "client_secret": c["client_secret"].strip(),
                                                "token": access_token(c)},
                       hide=[c.get("client_secret"), c.get("refresh_token")])
            revoked = True
        except TtError:
            pass
    _store({"refresh_token": "", "connected_as": "", "open_id": ""})
    S.write_json(TOKEN_CACHE, {})
    return {"ok": True, "revoked": revoked}


def _fp(token):
    return hashlib.sha1(str(token or "").encode()).hexdigest()[:16]


def _keep_access(tok):
    TOKEN_CACHE.parent.mkdir(parents=True, exist_ok=True)
    S.write_json(TOKEN_CACHE, {"rt": _fp(tok.get("refresh_token")), "at": tok["access_token"],
                               "until": time.time() + int(tok.get("expires_in") or 86400)})


def access_token(c=None):
    """A fresh access token (cached for every job process); a refresh that hands back a new refresh token keeps it."""
    c = cfg() if c is None else c
    if not configured(c):
        raise TtError("Connect TikTok first (Settings -> 🎵 TikTok -> 🔑 Connect TikTok)")
    try:
        cache = json.loads(TOKEN_CACHE.read_text(encoding="utf-8"))
    except Exception:
        cache = {}
    if cache.get("rt") == _fp(c["refresh_token"]) and cache.get("until", 0) > time.time() + 120:
        return cache["at"]
    tok = _post_form(f"{API}/oauth/token/", {"client_key": c["client_key"].strip(),
                                             "client_secret": c["client_secret"].strip(),
                                             "grant_type": "refresh_token",
                                             "refresh_token": c["refresh_token"].strip()},
                     hide=[c.get("client_secret"), c.get("refresh_token")])
    if tok.get("refresh_token") and tok["refresh_token"] != c["refresh_token"]:
        _store({"refresh_token": tok["refresh_token"]})
    tok.setdefault("refresh_token", c["refresh_token"])
    _keep_access(tok)
    return tok["access_token"]


def _api(method, path, token, body=None, timeout=60, **params):
    url = f"{API}/{path}" + (f"?{urllib.parse.urlencode(params)}" if params else "")
    data = json.dumps(body).encode() if body is not None else None
    headers = {**UA, "Authorization": f"Bearer {token}"}
    if data is not None:
        headers["Content-Type"] = "application/json; charset=UTF-8"
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            out = json.load(r)
    except urllib.error.HTTPError as exc:
        try:
            out = json.loads(exc.read().decode("utf-8", "replace"))
        except Exception:
            raise igreply.said(TtError, f"TikTok said no ({exc.code})", exc) from None
        raise igreply.said(TtError, why(out.get("error") or {}, exc.code), exc) from None
    except igreply.NET as exc:
        raise igreply.no_answer(TtError, "TikTok", exc) from None
    err = out.get("error") or {}
    if err.get("code") not in (None, "", "ok"):
        raise TtError(why(err))
    return out.get("data") or {}


HINTS = {
    "spam_risk_too_many_pending_share": "TikTok allows 5 drafts waiting in your inbox per day - post or delete the "
                                        "ones waiting in the TikTok app, then try again",
    "spam_risk_too_many_posts": "TikTok's daily limit for this account is reached - try again tomorrow",
    "access_token_invalid": "connect TikTok again (Settings -> 🎵 TikTok)",
    "scope_not_authorized": "the app may not upload - add the Content Posting API and connect TikTok again",
    "scope_permission_missed": "the app may not upload - add the Content Posting API and connect TikTok again",
    "url_ownership_unverified": "",
    "rate_limit_exceeded": "too many requests - wait a minute",
}


def why(err, status=None):
    code = str(err.get("code") or "")
    msg = err.get("message") or code or "unknown error"
    hint = HINTS.get(code)
    return f"TikTok said no ({status or code}{', ' + code if status and code else ''}): {msg}" + (f" - {hint}" if hint else "")


def _user(token):
    return (_api("GET", "user/info/", token, fields="open_id,display_name,avatar_url").get("user") or {})


def check():
    """Settings' ✓ line. -> {ok, name, error}."""
    c = cfg()
    if not has_client(c):
        return {"ok": False, "error": "Add your TikTok app's client key and secret, then 🔑 Connect TikTok."}
    if not configured(c):
        return {"ok": False, "error": "Not connected yet - press 🔑 Connect TikTok (on this PC)."}
    try:
        u = _user(access_token(c))
        name = u.get("display_name") or c.get("connected_as") or "your account"
        if name != c.get("connected_as"):
            _store({"connected_as": name})
        return {"ok": True, "name": name, "today": sent_today()}
    except TtError as exc:
        return {"ok": False, "error": str(exc)}


# ----------------------------------------------------------------------------- the video
def problems(info, size):
    out = []
    if info["seconds"] < MIN_S:
        out.append(f"it is shorter than {MIN_S} seconds")
    if info["seconds"] > MAX_S:
        out.append("it is longer than 10 minutes")
    if size > 4 * 1024 ** 3:
        out.append("it is bigger than 4 GB")
    return out


def chunks(size, chunk=CHUNK):
    """-> (chunk_size, count, [(first, last)]) by TikTok's rules: up to 64 MB the whole file is one chunk with
    chunk_size = its size (production 2026-12-06: a 12 MB video sent as chunk_size 10 MB, 1 chunk -> 400 "The chunk
    size is invalid"); bigger ones in chunk_size pieces, the last one takes the rest (up to 128 MB)."""
    if size <= 64 * MB:
        return size, 1, [(0, size - 1)]
    chunk = max(5 * MB, min(64 * MB, chunk))
    count = max(1, size // chunk)
    out = [(i * chunk, (i + 1) * chunk - 1) for i in range(count)]
    out[-1] = (out[-1][0], size - 1)
    return chunk, count, out


def load():
    return S.read_json(STORE, {}, must=True)


def remember(key, rec):
    igpost.keep(STORE, key, rec)


def posted(key):
    recs = load().get(key) or []
    return recs[-1] if recs else None


def sent_today(now=None):
    """Drafts sent in the last 24 hours (TikTok lets 5 wait in the inbox)."""
    now = time.time() if now is None else now
    return sum(1 for recs in load().values() for r in recs
               if isinstance(r, dict) and r.get("status") == "SEND_TO_USER_INBOX" and now - r.get("at", 0) < 86400)


def defaults():
    return {}


def caption(video, log=print):
    """The AI's TikTok caption (hook + hashtags) - TikTok's drafts don't take it, so the user pastes it in the app."""
    import postiz
    out = postiz.captions(video, chans=[{"id": "tt", "identifier": "tiktok", "name": "TikTok"}], log=log)
    tt = out.get("tt") or {}
    return {"caption": tt.get("content") or "", "title": tt.get("title") or ""}


def upload(path, url, log=print):
    size = path.stat().st_size
    _chunk, _n, parts = chunks(size)
    with open(path, "rb") as f:
        for i, (a, b) in enumerate(parts):
            f.seek(a)
            data = f.read(b - a + 1)
            req = urllib.request.Request(url, data=data, method="PUT",
                                         headers={**UA, "Content-Type": "video/mp4", "Content-Length": str(len(data)),
                                                  "Content-Range": f"bytes {a}-{b}/{size}"})
            try:
                with urllib.request.urlopen(req, timeout=600) as r:
                    r.read()
            except urllib.error.HTTPError as exc:
                if exc.code not in (201, 206):
                    raise igreply.said(TtError, f"the upload (part {i + 1} of {len(parts)}): TikTok said {exc.code} "
                                       f"{exc.read().decode('utf-8', 'replace')[:200]}", exc) from None
            except igreply.NET as exc:
                raise igreply.no_answer(TtError, "TikTok", exc) from None
            report(0.25 + 0.5 * (i + 1) / len(parts), "Uploading to TikTok")


def wait_inbox(token, publish_id, log=print, wait=WAIT_S, poll=POLL):
    """The video is there already: only TikTok's own FAILED means there's no draft."""
    end = time.time() + wait
    last = ""
    while True:
        try:
            d = _api("POST", "post/publish/status/fetch/", token, body={"publish_id": publish_id})
        except TtError as exc:
            exc.lost = True
            raise
        st = d.get("status") or ""
        if st != last:
            log(f"[tiktok] {st.lower().replace('_', ' ')}")
            last = st
        if st in ("SEND_TO_USER_INBOX", "PUBLISH_COMPLETE"):
            return st
        if st == "FAILED":
            raise TtError(f"TikTok couldn't take the video: {d.get('fail_reason') or 'no reason given'}")
        if time.time() > end:
            raise igreply.said(TtError, "TikTok is still working on it - check your TikTok inbox in a few minutes",
                               TimeoutError())
        time.sleep(poll)


def post(key, spec, log=print):
    """Send output/<key>.mp4 to the TikTok inbox. spec = {caption} (kept with the record for copying)."""
    c = cfg()
    if not configured(c):
        raise TtError("Connect TikTok first (Settings -> 🎵 TikTok -> 🔑 Connect TikTok)")
    mp4 = igreply.file_for(key, "tiktok", OUT)         # without the comment keyword when there's such a copy
    if not mp4.exists():
        raise TtError(f"no video {key}")
    if igpost.twice(STORE, key, spec):
        raise TtError(igpost.twice(STORE, key, spec))
    report(0.05, "Checking the video")
    info = igpost.probe(mp4)
    bad = problems(info, mp4.stat().st_size)
    if bad:
        raise TtError("TikTok won't take this video: " + "; ".join(bad))
    if sent_today() >= PENDING_MAX:
        log(f"[tiktok] note: {sent_today()} drafts sent in the last 24 h - TikTok allows {PENDING_MAX} waiting in "
            "the inbox; if some are still there it will say no")
    token = access_token(c)
    size = mp4.stat().st_size
    chunk, count, _parts = chunks(size)
    report(0.15, "Asking TikTok for an upload address")
    d = _api("POST", "post/publish/inbox/video/init/", token,
             body={"source_info": {"source": "FILE_UPLOAD", "video_size": size, "chunk_size": chunk,
                                   "total_chunk_count": count}})
    pid, url = d.get("publish_id"), d.get("upload_url")
    if not pid or not url:
        raise TtError(f"TikTok gave no upload address: {str(d)[:200]}")
    rec = {"publish_id": pid, "status": "", "caption": str(spec.get("caption") or ""), "at": time.time(),
           "account": c.get("connected_as") or ""}

    def send():
        upload(mp4, url, log)
        report(0.8, "TikTok is processing it")
        rec["status"] = wait_inbox(token, pid, log)
    igpost.publish(STORE, key, rec, send, log)
    report(1.0, "In your TikTok inbox")
    log("[tiktok] sent to your TikTok inbox as a draft - open TikTok, tap the notification, add the caption and post")
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video", nargs="?")
    ap.add_argument("--spec", help="JSON file: caption")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    if a.check or not a.video:
        print(json.dumps(check(), indent=1))
        return
    spec = json.loads(Path(a.spec).read_text(encoding="utf-8")) if a.spec else {}
    if a.spec:
        spec["asked"] = Path(a.spec).stat().st_mtime            # (igpost.twice)
    try:
        post(a.video, spec)
    except TtError as exc:
        print(f"ERROR: {exc}")
        sys.exit(1)


if __name__ == "__main__":
    main()
