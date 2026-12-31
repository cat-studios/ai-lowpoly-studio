"""Send a finished video to the user's TikTok inbox as a draft, straight from the studio.

The user's choice (2026-12-06): TikTok's Content Posting API with only `video.upload` (the "upload as a draft"
route): the studio uploads the video, TikTok sends the user a notification in the app, and they write the caption,
pick a sound and post it there. The studio never posts publicly on its own. Videos page 🎵 TikTok button (and the
📅 calendar) runs this as a job (`python pipeline/ttpost.py <video key> --spec <json>`).

Access: the user's own TikTok developer app (Settings -> Posting -> 🎵 TikTok: client key + secret; products Login Kit (Desktop)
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

Post directly (the user, 2026-12-25): only with the setting `tiktok.direct` on does the consent page ask for DIRECT_SCOPE too
(TikTok refuses the whole sign-in when the app doesn't have it); what was allowed is kept in `tiktok.scopes`. A direct
post goes live, so it needs a `direct` spec the user made in the TikTok box for that one video: `direct_problem` (also
asked by the web routes and `schedule.add`) refuses one without their choices or without the consent sentence they saw,
and anything automatic. `post` asks TikTok again what the account allows (`creator`) and stops when a choice doesn't fit
any more. Upload as above, from `/v2/post/publish/video/init/` {post_info, source_info}, until PUBLISH_COMPLETE.
Its record has `direct`, `privacy`, `account` and the `permalink` when TikTok gives a public post id.
"""
import argparse
import hashlib
import json
import secrets
import sys
import threading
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
NOTES_LOCK = threading.Lock()
TOKEN_CACHE = ROOT / "build" / "tiktok_token.json"
AUTH = "https://www.tiktok.com/v2/auth/authorize/"
API = "https://open.tiktokapis.com/v2"
SCOPES = ["user.info.basic", "video.upload"]
DIRECT_SCOPE = "video.publish"
CAPTION_MAX = 2200                  # UTF-16 units, as TikTok counts
LINK_S = 60                         # how long a public post's link is waited for (TikTok gives it after its own check)
PRIVACY = {"PUBLIC_TO_EVERYONE": "Everyone", "FOLLOWER_OF_CREATOR": "Followers",
           "MUTUAL_FOLLOW_FRIENDS": "Friends (followers you follow back)", "SELF_ONLY": "Only me"}
ALLOW = {"comment": "Comment", "duet": "Duet", "stitch": "Stitch"}
TICKS = (*ALLOW, "disclose", "brand", "branded", "ai")
# TikTok's own words (developers.tiktok.com/doc/content-sharing-guidelines): the page shows them, the spec sends them back
CONSENT = "By posting, you agree to TikTok's Music Usage Confirmation."
CONSENT_BRANDED = "By posting, you agree to TikTok's Branded Content Policy and Music Usage Confirmation."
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


def direct_off(c=None):
    """Why nothing can be posted directly ("" = it can)."""
    c = cfg() if c is None else c
    if not c.get("direct"):
        return "posting straight to TikTok is switched off (Settings -> Posting -> 🎵 TikTok -> Post straight to TikTok)"
    if not configured(c):
        return "connect TikTok first (Settings -> Posting -> 🎵 TikTok -> 🔑 Connect TikTok)"
    if DIRECT_SCOPE not in str(c.get("scopes") or "").split(","):
        return (f"TikTok hasn't allowed posting directly ({DIRECT_SCOPE}). Add Direct Post to your TikTok app, then press "
                "🔑 Connect TikTok again (Settings -> Posting -> 🎵 TikTok) and leave everything ticked. Drafts still work")
    return ""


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
        raise TtError("Add your TikTok app's client key and secret first (Settings -> Posting -> 🎵 TikTok)")
    state = secrets.token_urlsafe(16)
    verifier = secrets.token_urlsafe(48)[:64]
    scopes = SCOPES + ([DIRECT_SCOPE] if c.get("direct") else [])
    q = {"client_key": c["client_key"].strip(), "scope": ",".join(scopes), "response_type": "code",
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
    new = {"refresh_token": tok["refresh_token"], "connected_as": name, "open_id": tok.get("open_id") or "",
           "scopes": ",".join(sorted(scopes))}
    _store(new)
    return {"name": name, "open_id": tok.get("open_id"), "note": direct_off({**c, **new}) if c.get("direct") else ""}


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
    _store({"refresh_token": "", "connected_as": "", "open_id": "", "scopes": ""})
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
        raise TtError("Connect TikTok first (Settings -> Posting -> 🎵 TikTok -> 🔑 Connect TikTok)")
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
    "spam_risk_user_banned_from_posting": "TikTok has stopped this account from posting - look in the TikTok app",
    "spam_risk": "TikTok's safety check stopped it - don't send it again, look in the TikTok app",
    "spam_risk_text": "TikTok's safety check didn't like the caption - change it before you try again",
    "reached_active_user_cap": "your TikTok app has reached its number of posting accounts for today - try again tomorrow",
    "unaudited_client_can_only_post_to_private_accounts":
        "TikTok hasn't audited your app yet. Until then set your TikTok account to private (TikTok app -> Settings -> "
        "Privacy) and post as \"Only me\", or send a draft instead",
    "privacy_level_option_mismatch": "your account doesn't offer that choice of who can see it - open the TikTok box again "
                                     "and choose again",
    "invalid_param": "TikTok didn't understand the post - open the TikTok box again and check your choices",
    "duration_check_failed": "the video is too short or too long for this account",
    "file_format_check_failed": "TikTok can't read this kind of video file",
    "frame_rate_check_failed": "TikTok doesn't take this frame rate",
    "auth_removed": "the studio's access was removed - connect TikTok again (Settings -> Posting -> 🎵 TikTok)",
    "internal": "a problem at TikTok - try again later",
    "access_token_invalid": "connect TikTok again (Settings -> Posting -> 🎵 TikTok)",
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
        return {"ok": True, "name": name, "today": sent_today(), "direct": bool(c.get("direct")),
                "direct_off": direct_off(c)}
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
               if isinstance(r, dict) and not r.get("direct") and r.get("status") == "SEND_TO_USER_INBOX" and now - r.get("at", 0) < 86400)


def _notes():
    """The TikTok page's own marks {video: {at, caption?, done?}}, beside STORE: a posting job rewrites that one."""
    return STORE.with_name("tiktok_notes.json")


def noted(key, rec, notes=None):
    """A draft's record with what the user changed on the TikTok page."""
    n = (S.read_json(_notes(), {}) if notes is None else notes).get(key) or {}
    return {**rec, **n} if n.get("at") == rec.get("at") else rec


def drafts():
    """Each video's last draft in the inbox, newest first (the TikTok page)."""
    out, notes = [], S.read_json(_notes(), {})
    for key, recs in load().items():
        mine = [r for r in recs if isinstance(r, dict) and not r.get("direct")]
        if mine:
            r = noted(key, mine[-1], notes)
            out.append({"video": key, "at": r.get("at") or 0, "caption": str(r.get("caption") or ""),
                        "done": bool(r.get("done")), "maybe": bool(r.get("maybe"))})
    return sorted(out, key=lambda d: d["at"], reverse=True)


def edit_draft(key, at, new):
    """The TikTok page: a sent draft's caption (only our copy of it) and whether the user posted it."""
    if not any(d["video"] == key and d["at"] == at for d in drafts()):
        raise ValueError("that draft isn't here any more - open the page again")
    if utf16(str(new.get("caption") or "")) > CAPTION_MAX:
        raise ValueError(f"the caption is too long (TikTok takes {CAPTION_MAX} characters)")
    with NOTES_LOCK:
        notes = S.read_json(_notes(), {}, must=True)
        n = notes.get(key) or {}
        n = n if n.get("at") == at else {"at": at}
        if "caption" in new:
            n["caption"] = str(new["caption"] or "")
        if "done" in new:
            n["done"] = bool(new["done"])
        S.write_json(_notes(), {**notes, key: n})


def defaults():
    return {}


def caption(video, log=print):
    """The AI's TikTok caption (hook + hashtags) - TikTok's drafts don't take it, so the user pastes it in the app."""
    import postiz
    out = postiz.captions(video, chans=[{"id": "tt", "identifier": "tiktok", "name": "TikTok"}], log=log)
    tt = out.get("tt") or {}
    return {"caption": tt.get("content") or "", "title": tt.get("title") or ""}


# ----------------------------------------------------------------------------- posting directly
def creator(token):
    """What TikTok allows this account right now, asked fresh each time. An error = it can't post now."""
    d = _api("POST", "post/publish/creator_info/query/", token, body={})
    return {"nickname": d.get("creator_nickname") or "", "username": d.get("creator_username") or "",
            "avatar": d.get("creator_avatar_url") or "", "privacy": list(d.get("privacy_level_options") or []),
            "off": [k for k in ALLOW if d.get(f"{k}_disabled")], "max_s": d.get("max_video_post_duration_sec") or 0}


def film(key):
    """Which file a consent is for: the one shown in the box. A new render is another video."""
    mp4 = igreply.file_for(key, "tiktok", OUT)
    st = mp4.stat()
    return f"{mp4.name}:{st.st_size}:{st.st_mtime_ns}"


def utf16(text):
    return len(str(text).encode("utf-16-le", "surrogatepass")) // 2


def direct_spec(raw):
    """Only the known choices; what isn't there is off."""
    return {"direct": True, **{k: str(raw.get(k) or "") for k in ("caption", "privacy", "consent", "film", "account")},
            **{k: raw.get(k) is True for k in TICKS}}


def direct_problem(key, spec, c=None):
    """Why this video mustn't be posted directly ("" = it may, as far as the studio knows)."""
    off = direct_off(c)
    if off:
        return off
    if spec.get("auto") or spec.get("everywhere"):
        return "only a video you approve by hand in the TikTok box is posted directly"
    if any(not isinstance(spec.get(k, False), bool) for k in TICKS):
        return "a tick has to be on or off - open the TikTok box again"
    if spec.get("privacy") not in PRIVACY:
        return "choose who can see the video first"
    if spec.get("disclose") and not (spec.get("brand") or spec.get("branded")):
        return "you need to indicate if your content promotes yourself, a third party, or both"
    if (spec.get("brand") or spec.get("branded")) and not spec.get("disclose"):
        return "the content disclosure is off, but a kind of promotion is ticked - open the TikTok box again"
    if spec.get("branded") and spec["privacy"] == "SELF_ONLY":
        return "branded content visibility cannot be set to private"
    if utf16(spec.get("caption") or "") > CAPTION_MAX:
        return f"the caption is too long (TikTok takes {CAPTION_MAX} characters)"
    if spec.get("consent") != (CONSENT_BRANDED if spec.get("branded") else CONSENT):
        return "you haven't agreed to post it - open the TikTok box and post it from there"
    if not spec.get("account"):
        return "open the TikTok box again: it has to show which account the video goes to"
    if spec.get("film") != film(key):
        return "the video was made again after you agreed to post it - open the TikTok box, look at it and post it from there"
    return ""


def approved(key, spec):
    """The spec a page may hand in: a draft's as it is, a direct post's only when it's complete (else ValueError)."""
    if not spec.get("direct"):
        return {k: v for k, v in spec.items() if k != "direct"}
    why_not = direct_problem(key, spec)
    if why_not:
        raise ValueError(f"Not posted to TikTok: {why_not}")
    return direct_spec(spec)


def edited(spec, new):
    """What the calendar may change in a waiting post: its caption. The choices belong to the consent, so they are only
    made in the TikTok box."""
    if set(new) - {"caption"}:
        raise ValueError("only the caption can be changed here - for the rest delete this post and make it again in the "
                         "TikTok box")
    if spec.get("direct") and utf16(new.get("caption") or "") > CAPTION_MAX:
        raise ValueError(f"the caption is too long (TikTok takes {CAPTION_MAX} characters)")
    return {"caption": str(new.get("caption") or "")}


def creator_problem(spec, who, seconds):
    """Why the account (`creator`) can't take this post as chosen. Nothing is ever changed to make it fit."""
    if spec["account"] != who["username"]:
        return f"you agreed to post it to @{spec['account']}, but @{who['username']} is connected now"
    if spec["privacy"] not in who["privacy"]:
        return f"your TikTok account doesn't offer \"{PRIVACY[spec['privacy']]}\" any more"
    lost = [ALLOW[k] for k in who["off"] if spec.get(k)]
    if lost:
        return f"{' and '.join(lost)} {'are' if len(lost) > 1 else 'is'} switched off in your TikTok account now"
    if who["max_s"] and seconds > who["max_s"]:
        return f"it is {seconds:.0f} seconds long and this account may post {who['max_s']} at most"
    return ""


def post_info(spec, cover_ms=None):
    out = {"title": spec["caption"], "privacy_level": spec["privacy"],
           **{f"disable_{k}": not spec[k] for k in ALLOW},
           "brand_organic_toggle": spec["brand"], "brand_content_toggle": spec["branded"], "is_aigc": spec["ai"]}
    if cover_ms is not None:
        out["video_cover_timestamp_ms"] = cover_ms      # else TikTok takes the first frame: black, the video fades in
    return out


def _link(token, pid, who, d, log):
    """The post's address once TikTok gives its public id ("" = not yet)."""
    end = time.time() + LINK_S
    while True:
        ids = d.get("publicaly_available_post_id") or []            # (TikTok's own spelling)
        if ids:
            return f"https://www.tiktok.com/@{who['username']}/video/{ids[0]}"
        if time.time() > end:
            log("[tiktok] no link yet: TikTok gives it once its own check is done")
            return ""
        time.sleep(POLL)
        try:
            d = _api("POST", "post/publish/status/fetch/", token, body={"publish_id": pid})
        except TtError:                                 # it is posted: a missing link is no error
            return ""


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


def wait_done(token, publish_id, log=print, wait=WAIT_S, poll=POLL, direct=False):
    """-> TikTok's last answer. The video is there already: only TikTok's own FAILED means there's no draft / post."""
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
        if st == "PUBLISH_COMPLETE" or (st == "SEND_TO_USER_INBOX" and not direct):
            return d
        if st == "FAILED":
            reason = d.get("fail_reason") or "no reason given"
            hint = HINTS.get(reason)
            raise TtError(f"TikTok couldn't take the video: {reason}" + (f" - {hint}" if hint else ""))
        if time.time() > end:
            raise igreply.said(TtError, "TikTok is still working on it - check your TikTok "
                               f"{'profile' if direct else 'inbox'} in a few minutes", TimeoutError())
        time.sleep(poll)


def post(key, spec, log=print):
    """Send output/<key>.mp4 to the TikTok inbox. spec = {caption} (kept with the record for copying). With `direct` (and
    everything `direct_problem` asks for) it is posted instead."""
    c = cfg()
    direct = bool(spec.get("direct"))
    if not configured(c):
        raise TtError("Connect TikTok first (Settings -> Posting -> 🎵 TikTok -> 🔑 Connect TikTok)")
    mp4 = igreply.file_for(key, "tiktok", OUT)         # without the comment keyword when there's such a copy
    if not mp4.exists():
        raise TtError(f"no video {key}")
    if igpost.twice(STORE, key, spec):
        raise TtError(igpost.twice(STORE, key, spec))
    if direct:
        bad = direct_problem(key, spec, c)
        if bad:
            raise TtError(f"Not posted: {bad}")
        spec = direct_spec(spec)
    report(0.05, "Checking the video")
    info = igpost.probe(mp4)
    bad = problems(info, mp4.stat().st_size)
    if bad:
        raise TtError("TikTok won't take this video: " + "; ".join(bad))
    if not direct and sent_today() >= PENDING_MAX:
        log(f"[tiktok] note: {sent_today()} drafts sent in the last 24 h - TikTok allows {PENDING_MAX} waiting in "
            "the inbox; if some are still there it will say no")
    token = access_token(c)
    size = mp4.stat().st_size
    chunk, count, _parts = chunks(size)
    body = {"source_info": {"source": "FILE_UPLOAD", "video_size": size, "chunk_size": chunk, "total_chunk_count": count}}
    if direct:
        report(0.1, "Asking TikTok what your account allows")
        who = creator(token)
        bad = creator_problem(spec, who, info["seconds"])
        if bad:
            raise TtError(f"Not posted: {bad}. Open the TikTok box again and choose again")
        import postiz
        body["post_info"] = post_info(spec, postiz.cover_for(key, mp4, {"cover": "frame"})[1])
    report(0.15, "Asking TikTok for an upload address")
    d = _api("POST", f"post/publish/{'' if direct else 'inbox/'}video/init/", token, body=body)
    pid, url = d.get("publish_id"), d.get("upload_url")
    if not pid or not url:
        raise TtError(f"TikTok gave no upload address: {str(d)[:200]}")
    rec = {"publish_id": pid, "status": "", "caption": str(spec.get("caption") or ""), "at": time.time(),
           "account": c.get("connected_as") or ""}
    if direct:
        rec.update(direct=True, privacy=spec["privacy"], ai=spec["ai"], account=who["username"])
    last = {}

    def send():
        upload(mp4, url, log)
        report(0.8, "TikTok is processing it (this can take a few minutes)" if direct else "TikTok is processing it")
        last.update(wait_done(token, pid, log, direct=direct))
        rec["status"] = last["status"]
    igpost.publish(STORE, key, rec, send, log)
    if direct:
        if spec["privacy"] == "PUBLIC_TO_EVERYONE":     # only a public post gets an id
            report(0.95, "Posted - waiting for its link")
            rec["permalink"] = _link(token, pid, who, last, log)
            remember(key, rec)
        report(1.0, "Posted to TikTok")
        log(f"[tiktok] posted to @{who['username']} ({PRIVACY[spec['privacy']]}) {rec.get('permalink') or ''}".rstrip())
        return rec
    report(1.0, "In your TikTok inbox")
    log("[tiktok] sent to your TikTok inbox as a draft - open TikTok, tap the notification, add the caption and post")
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video", nargs="?")
    ap.add_argument("--spec", help="JSON file: caption, or a direct post's choices")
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
