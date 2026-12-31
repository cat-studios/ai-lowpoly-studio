"""Post a finished video to the user's Facebook Page - as a Reel or a normal video post - straight from the studio.

The user's choice (2026-12-06): the Page was posted through Postiz drafts; now the Videos page's 📘 Facebook button
(and the 📅 calendar) runs this as a job (`python pipeline/fbpost.py <video key> --spec <json>`). Only the user's click
(or a post they put on the calendar) posts anything.

Token: the same Facebook-login ("EAA...") user token as Instagram (Settings -> Posting -> 📸 Instagram), with the Page permissions
pages_show_list, pages_manage_posts and pages_read_engagement added to it. `page_token` asks Meta for the Page's own
token (`GET <page id>?fields=access_token,name`; a Page token made from a long-lived user token doesn't run out). The
Page is Settings `facebook.page_id`, else the only Page the token can reach (`pages()` = `GET me/accounts`).

Steps (Meta's Reels Publishing API for Pages):
1. The Reel copy igpost.reels_copy makes (moov first, AAC 48 kHz) + Facebook's own limits (`problems`: 3-90 s, 9:16,
   >= 540x960, 24-60 fps).
2. `POST <page>/video_reels {upload_phase: start}` -> video_id; the file itself to rupload.facebook.com
   (`Authorization: OAuth <page token>`, offset 0, file_size).
3. The cover (A / B / its frame, postiz.cover_for) as the thumbnail: `POST <video>/thumbnails` (multipart, preferred).
4. `POST <page>/video_reels {upload_phase: finish, video_state: PUBLISHED, description, title}`, then
   `GET <video>?fields=status` until it's published; permalink; optional first comment (`POST <video>/comments`).
   A normal video post (spec `as: "video"`, the default - what Postiz's "post" type sent, and the user's views came
   from those) instead goes up in one piece: `POST graph-video.facebook.com/<page>/videos` (multipart `source`,
   description, title, published), then the same cover, status wait, permalink and comment.
5. Recorded in `output/facebook.json` {video: [{video_id, permalink, at, ...}]} and Stats (`stats.update(key, {"fb_id"})`).
"""
import argparse
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import igpost  # noqa: E402
import igreply  # noqa: E402
import settings as S  # noqa: E402
from progress import report  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "output"
STORE = OUT / "facebook.json"
GRAPH = f"https://graph.facebook.com/{igreply.VERSION}"
RUPLOAD = f"https://rupload.facebook.com/video-upload/{igreply.VERSION}"
GRAPH_VIDEO = f"https://graph-video.facebook.com/{igreply.VERSION}"
KINDS = ("video", "reel")
MIN_S, MAX_S = 3.0, 90.0             # a Facebook Reel
MIN_W, MIN_H = 540, 960
POLL = 10
POLL_MAX = 20 * 60
PERMS = ("pages_show_list", "pages_manage_posts", "pages_read_engagement")


class FbError(Exception):
    lost = False                                     # as igreply.IgError


def cfg():
    return S.load_settings().get("facebook") or {}


def user_token():
    return igreply.creds()[0]


# ----------------------------------------------------------------------------- Graph calls
def _why(exc, token):
    body = exc.read().decode("utf-8", "replace")[:500]
    for t in token if isinstance(token, (list, tuple)) else [token]:
        if t:
            body = body.replace(t, "***")
    try:
        err = json.loads(body).get("error", {})
        msg = err.get("error_user_msg") or err.get("message") or body
        if err.get("code") in (10, 200) or "permission" in msg.lower():
            msg += (" - the token needs the Page permissions " + ", ".join(PERMS)
                    + " (add them to your Meta app and make a new token)")
    except Exception:
        msg = body
    return f"Facebook said no ({exc.code}): {msg}"


def call(method, path, token, hide=(), **params):
    q = urllib.parse.urlencode({**params, "access_token": token})
    url = f"{GRAPH}/{path}"
    data = None
    if method == "GET":
        url += "?" + q
    else:
        data = q.encode()
    req = urllib.request.Request(url, data=data, method=method, headers=igreply.UA)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as exc:
        raise igreply.said(FbError, _why(exc, [token, *hide]), exc) from None
    except igreply.NET as exc:
        raise igreply.no_answer(FbError, "Facebook", exc) from None


def pages(token=None):
    """The Pages this token can post to: [{id, name}] (no Page tokens - those stay inside this module)."""
    token = token or user_token()
    if not token:
        raise FbError("Add your Facebook-login token first (Settings -> Posting -> 📸 Instagram)")
    if token.startswith("IG"):
        raise FbError("An Instagram-login token (IG...) can't post to a Facebook Page - use a Facebook-login "
                      "token (EAA...) with the Page permissions")
    res = call("GET", "me/accounts", token, fields="id,name,tasks", limit=50)
    return [{"id": p.get("id"), "name": p.get("name"), "tasks": p.get("tasks") or []}
            for p in res.get("data") or [] if p.get("id")]


def why_no_pages(token):
    """No Page came back: say what's missing (the permissions it lacks; a Business system user needs the Page
    assigned to it too)."""
    msg = "This token can't reach any Facebook Page"
    try:
        have = {p.get("permission") for p in call("GET", "me/permissions", token).get("data") or []
                if p.get("status") == "granted"}
        missing = [p for p in PERMS if p not in have]
        who = str(call("GET", "me", token, fields="name").get("name") or "")
    except Exception:
        return msg + " - it needs " + ", ".join(PERMS)
    if missing:
        msg += " - the token is missing " + ", ".join(missing)
    if "system user" in who.lower():
        msg += (". It's a Business system user's token: in Business settings -> Users -> System users, assign your "
                "Page to it (Assign assets -> Pages, content + full control), then Generate new token with "
                + ", ".join(PERMS) + " ticked")
    elif missing:
        msg += ". Make a new token with them ticked (and pick your Page when Facebook asks)"
    else:
        msg += ". Make a new token and pick your Page when Facebook asks which Pages to allow"
    return msg


def page_id(token=None, c=None):
    """Settings' Page, else the only one the token reaches."""
    c = cfg() if c is None else c
    pid = str(c.get("page_id") or "").strip()
    if pid:
        return pid
    ps = pages(token)
    if len(ps) == 1:
        return ps[0]["id"]
    if not ps:
        raise FbError(why_no_pages(token))
    raise FbError("This token reaches several Pages - pick yours in Settings -> Posting -> 📘 Facebook")


def page_token(token=None, pid=None):
    """-> (page id, page name, page token)."""
    token = token or user_token()
    pid = pid or page_id(token)
    res = call("GET", pid, token, fields="access_token,name")
    pt = res.get("access_token")
    if not pt:
        raise FbError("Facebook gave no Page token - the token needs " + ", ".join(PERMS)
                      + " and you must be an admin of the Page")
    return pid, res.get("name") or pid, pt


def check():
    """Settings' ✓ line: the Page this token posts to. -> {ok, page, pages, error}."""
    token = user_token()
    if not token:
        return {"ok": False, "error": "Add your Facebook-login token in Settings -> Posting -> 📸 Instagram first."}
    try:
        ps = pages(token)
        pid = page_id(token)
        _, name, _ = page_token(token, pid)
        return {"ok": True, "page": name, "page_id": pid, "pages": [{"id": p["id"], "name": p["name"]} for p in ps]}
    except FbError as exc:
        out = {"ok": False, "error": str(exc)}
        try:
            out["pages"] = [{"id": p["id"], "name": p["name"]} for p in pages(token)]
        except Exception:
            pass
        return out


def ready():
    """Set up enough to try (a Facebook-login token); the real check is check()."""
    t = user_token()
    return bool(t) and not t.startswith("IG")


# ----------------------------------------------------------------------------- the video
def problems(info, size, kind="reel"):
    """What would make Facebook refuse the file as a Reel ([] = fine). A normal video post takes almost anything."""
    out = []
    if kind == "video":
        if info["seconds"] < 1:
            out.append("it is shorter than a second")
        if size > 1024 * 1024 * 1024:
            out.append(f"it is {size / 1048576:.0f} MB (at most 1 GB)")
        return out
    if not MIN_S <= info["seconds"] <= MAX_S:
        out.append(f"it is {info['seconds']:.1f} s long (a Facebook Reel is 3 to 90 s)")
    w, h = info["width"], info["height"]
    if w and h and abs(w / h - 9 / 16) > 0.02:
        out.append(f"it is {w}x{h} (a Reel is 9:16)")
    elif w and (w < MIN_W or h < MIN_H):
        out.append(f"it is {w}x{h} (at least {MIN_W}x{MIN_H})")
    if not 23 <= info["fps"] <= 60:
        out.append(f"{info['fps']} frames a second (24-60)")
    if size > 1024 * 1024 * 1024:
        out.append(f"it is {size / 1048576:.0f} MB (at most 1 GB)")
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
    kind = str(c.get("as") or "video")
    return {"first_comment": bool(c.get("first_comment", True)), "cover": str(c.get("cover") or "a"),
            "as": kind if kind in KINDS else "video"}


def caption(video, log=print):
    """The AI's Facebook text + title + first comment - the same writer and hashtag settings as the Postiz drafts."""
    import postiz
    out = postiz.captions(video, chans=[{"id": "fb", "identifier": "facebook", "name": "Facebook"}], log=log)
    fb = out.get("fb") or {}
    return {"caption": fb.get("content") or "", "title": fb.get("title") or "", "comment": fb.get("comment") or ""}


def _rupload(video_id, ptoken, path):
    data = path.read_bytes()
    req = urllib.request.Request(f"{RUPLOAD}/{video_id}", data=data, method="POST",
                                 headers={**igreply.UA, "Authorization": f"OAuth {ptoken}", "offset": "0",
                                          "file_size": str(len(data))})
    try:
        with urllib.request.urlopen(req, timeout=900) as r:
            res = json.load(r)
    except urllib.error.HTTPError as exc:
        raise FbError("the upload: " + _why(exc, ptoken)) from None
    except igreply.NET as exc:
        raise igreply.no_answer(FbError, "Facebook", exc) from None
    if not res.get("success", True):
        raise FbError(f"Facebook didn't take the upload: {res}")
    return res


def multipart(fields, files):
    """-> (body bytes, content type). files = {name: (filename, bytes, mime)}."""
    b = uuid.uuid4().hex
    out = []
    for k, v in fields.items():
        out.append(f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
    for k, (fn, data, mime) in files.items():
        out.append(f'--{b}\r\nContent-Disposition: form-data; name="{k}"; filename="{fn}"\r\n'
                   f"Content-Type: {mime}\r\n\r\n".encode() + data + b"\r\n")
    out.append(f"--{b}--\r\n".encode())
    return b"".join(out), f"multipart/form-data; boundary={b}"


def set_thumbnail(video_id, ptoken, pic):
    body, ctype = multipart({"is_preferred": "true", "access_token": ptoken},
                            {"source": (pic.name, pic.read_bytes(), "image/jpeg")})
    req = urllib.request.Request(f"{GRAPH}/{video_id}/thumbnails", data=body, method="POST",
                                 headers={**igreply.UA, "Content-Type": ctype})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.load(r)
    except urllib.error.HTTPError as exc:
        raise FbError("the cover: " + _why(exc, ptoken)) from None


def upload_video(pid, ptoken, path, spec):
    """A normal video post in one request (multipart) -> video id."""
    fields = {"access_token": ptoken, "description": str(spec.get("caption") or "")[:5000], "published": "true"}
    if spec.get("title"):
        fields["title"] = str(spec["title"])[:255]
    body, ctype = multipart(fields, {"source": (path.name, path.read_bytes(), "video/mp4")})
    req = urllib.request.Request(f"{GRAPH_VIDEO}/{pid}/videos", data=body, method="POST",
                                 headers={**igreply.UA, "Content-Type": ctype})
    try:
        with urllib.request.urlopen(req, timeout=1200) as r:
            res = json.load(r)
    except urllib.error.HTTPError as exc:
        raise igreply.said(FbError, "the upload: " + _why(exc, ptoken), exc) from None
    except igreply.NET as exc:
        raise igreply.no_answer(FbError, "Facebook", exc) from None
    if not res.get("id"):
        raise igreply.said(FbError, f"Facebook gave no video id: {res}", ValueError())
    return res["id"]


def wait_published(video_id, ptoken, log=print, sleep=time.sleep):
    """Until Facebook has processed and published it. status = {video_status, processing_phase, publishing_phase...}.
    The video is there already: only Facebook's own "error" means it isn't posted."""
    waited = 0
    while True:
        try:
            st = (call("GET", video_id, ptoken, fields="status").get("status") or {})
        except FbError as exc:
            exc.lost = True
            raise
        vs = st.get("video_status")
        pub = (st.get("publishing_phase") or {}).get("status")
        bad = [p for p in ("uploading_phase", "processing_phase", "publishing_phase")
               if (st.get(p) or {}).get("status") == "error"]
        if vs == "error" or bad:
            err = next(((st.get(p) or {}).get("errors") for p in bad if (st.get(p) or {}).get("errors")), None)
            raise FbError(f"Facebook couldn't process the video: {err or st}")
        if pub == "complete" or vs in ("ready", "published") and pub in (None, "complete"):
            return st
        if waited >= POLL_MAX:
            raise igreply.said(FbError, "Facebook is still processing the video after 20 minutes - look on your Page; "
                               "it may still appear", TimeoutError())
        if waited % 60 == 0:
            log(f"[facebook] Facebook is processing the video ({vs or 'waiting'})...")
        sleep(POLL)
        waited += POLL


def post(key, spec, log=print, sleep=time.sleep):
    """Publish output/<key>.mp4 on the Page. spec = {as: video | reel, caption, title, comment, cover}."""
    token = user_token()
    if not token:
        raise FbError("Add your Facebook-login token first (Settings -> Posting -> 📸 Instagram)")
    import igreply
    mp4 = igreply.file_for(key, "facebook", OUT)         # without the comment keyword when there's such a copy
    if not mp4.exists():
        raise FbError(f"no video {key}")
    if igpost.twice(STORE, key, spec):
        raise FbError(igpost.twice(STORE, key, spec))
    kind = spec.get("as") if spec.get("as") in KINDS else defaults()["as"]
    what = "Reel" if kind == "reel" else "video post"
    report(0.05, "Checking the video")
    info = igpost.probe(mp4)
    bad = problems(info, mp4.stat().st_size, kind)
    if bad:
        raise FbError(f"Facebook won't take this video as a {what}: " + "; ".join(bad))
    try:
        reel = igpost.reels_copy(mp4.stem, mp4, log)
    except igpost.PostError as exc:
        raise FbError(str(exc)) from None
    pid, pname, pt = page_token(token)
    log(f"[facebook] posting a {what} to the Page {pname}")
    rec = {"video_id": "", "as": kind, "page_id": pid, "page": pname, "permalink": "", "caption": spec.get("caption") or "",
           "cover": None, "at": time.time()}
    if kind == "video":                              # public as soon as it's uploaded
        def send():
            report(0.25, "Uploading the video")
            rec["video_id"] = upload_video(pid, pt, reel, spec)
            igpost.keep(STORE, key, {**rec, "maybe": True})
            rec["cover"] = _cover(key, mp4, rec["video_id"], pt, spec, log)
            report(0.7, "Facebook is processing it")
            wait_published(rec["video_id"], pt, log, sleep)
    else:                                            # public from _finish_reel on
        report(0.2, "Starting the upload")
        vid = call("POST", f"{pid}/video_reels", pt, hide=[token], upload_phase="start").get("video_id")
        if not vid:
            raise FbError("Facebook gave no video id")
        report(0.3, "Uploading the video")
        _rupload(vid, pt, reel)
        rec.update(video_id=vid, cover=_cover(key, mp4, vid, pt, spec, log))

        def send():
            report(0.6, "Publishing")
            _finish_reel(pid, pt, token, vid, spec)
            report(0.7, "Facebook is processing it")
            wait_published(vid, pt, log, sleep)
    igpost.publish(STORE, key, rec, send, log)
    return _done(key, rec, spec, pt, log)


def _cover(key, mp4, vid, pt, spec, log):
    """Sets the cover -> which one it is (None when Facebook picks a frame)."""
    import postiz
    pic, _ms, which = postiz.cover_for(key, mp4, {"cover": spec.get("cover") or defaults()["cover"]})
    if pic:
        try:
            set_thumbnail(vid, pt, Path(pic))
        except Exception as exc:
            log(f"[facebook] cover not set ({exc}) - Facebook picks a frame")
            which = None
    return which


def _finish_reel(pid, pt, token, vid, spec):
    fin = {"upload_phase": "finish", "video_id": vid, "video_state": "PUBLISHED",
           "description": str(spec.get("caption") or "")[:5000]}
    if spec.get("title"):
        fin["title"] = str(spec["title"])[:255]
    res = call("POST", f"{pid}/video_reels", pt, hide=[token], **fin)
    if not res.get("success", True):
        raise FbError(f"Facebook didn't publish it: {res}")


def _done(key, rec, spec, pt, log):
    vid, kind, pname, link = rec["video_id"], rec["as"], rec["page"], ""
    try:
        link = call("GET", vid, pt, fields="permalink_url").get("permalink_url") or ""
        if link.startswith("/"):
            link = "https://www.facebook.com" + link
    except Exception:
        pass
    rec["permalink"] = link
    if spec.get("comment"):
        try:
            call("POST", f"{vid}/comments", pt, message=str(spec["comment"])[:8000])
            rec["comment"] = spec["comment"]
        except Exception as exc:
            log(f"[facebook] the first comment failed: {exc}")
    remember(key, rec)
    try:
        import stats
        stats.update(key, {"fb_id": vid})
    except Exception as exc:
        log(f"[facebook] not linked in Stats: {exc}")
    report(1.0, "Posted")
    log(f"[facebook] posted a {'Reel' if kind == 'reel' else 'video'} to {pname}: {link or vid}")
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video", nargs="?")
    ap.add_argument("--spec", help="JSON file: as (video | reel), caption, title, comment, cover")
    ap.add_argument("--check", action="store_true", help="which Page the token posts to")
    a = ap.parse_args()
    if a.check or not a.video:
        print(json.dumps(check(), indent=1))
        return
    spec = json.loads(Path(a.spec).read_text(encoding="utf-8")) if a.spec else {}
    if a.spec:
        spec["asked"] = Path(a.spec).stat().st_mtime            # (igpost.twice)
    try:
        post(a.video, spec)
    except (FbError, igreply.IgError) as exc:
        print(f"ERROR: {exc}")
        sys.exit(1)


if __name__ == "__main__":
    main()
