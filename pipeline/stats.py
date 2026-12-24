"""
Stats: how the posted videos did, next to what they were - so you can see which kinds of video work.

Numbers come from two places, each optional:
  - Instagram (Graph API: your token + Instagram account id in Settings -> 📸 Instagram; each Reel is matched to its video
    by the title in its caption, or linked by hand on the Stats page).
  - YouTube (Settings -> ▶ YouTube: your channel id; the YouTube API key from Settings -> Ideas). Views, likes, comments
    and the channel's subscriber count come from the public Data API. Average view duration / percentage viewed and
    subscribers gained per video need Analytics: a Google OAuth client plus a refresh token (Settings -> ▶ YouTube -> 🔑 Connect YouTube).
    Each YouTube upload is matched to its video by its title.
  - Postiz (Settings -> Postiz): the videos sent from the studio as drafts, once posted there - Instagram, Facebook
    and YouTube numbers from Postiz's analytics, no extra tokens (Instagram / YouTube above win when both are set).
Numbers can also be typed in by hand. Each video also records which cover was posted (A or B, from 🖼 Cover).
Store: assets/stats/stats.json (personal, gitignored).

    python pipeline/stats.py fetch       get the latest numbers (the Stats page's 🔄 button)
"""
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import settings as S  # noqa: E402

STORE = ROOT / "assets" / "stats" / "stats.json"
GRAPH = "https://graph.facebook.com/v27.0"
YT_DATA = "https://www.googleapis.com/youtube/v3"
YT_ANALYTICS = "https://youtubeanalytics.googleapis.com/v2/reports"
YT_TOKEN = "https://oauth2.googleapis.com/token"
YT_MAX = 200                      # newest uploads looked at per fetch
YT_HISTORY = 200                  # subscriber counts kept per channel
UA = {"User-Agent": "LowPolyStudio/1.0"}
def _why(exc, token=""):
    """An HTTPError's own message from Meta (never the token)."""
    try:
        body = exc.read().decode("utf-8", "replace")[:400]
        body = json.loads(body).get("error", {}).get("message") or body
    except Exception:
        body = str(exc)
    return str(body).replace(token, "***") if token else str(body)


METRICS = ["views", "likes", "comments", "shares", "saved", "reach"]
NUMBERS = ("views", "likes", "comments", "shares", "saved", "reach")


def load():
    return S.read_json(STORE, {"videos": {}, "posts": [], "fetched": 0})


def save(db):
    S.write_json(STORE, db)


def update(key, data):
    """The Stats page / Cover popup: posted cover, a link to an Instagram post, or numbers typed in by hand."""
    db = load()
    v = db["videos"].setdefault(key, {})
    if data.get("posted_cover") in ("a", "b", ""):
        v["posted_cover"] = data["posted_cover"]
    if "ig_id" in data:
        v["ig_id"] = str(data["ig_id"] or "")
        post = next((p for p in db.get("posts") or [] if p["id"] == v["ig_id"]), None)
        if post:
            v.update({k: post.get(k) for k in NUMBERS if post.get(k) is not None}, permalink=post.get("permalink"))
    if data.get("yt_id"):                    # uploaded to YouTube from the studio (ytpost.py): fetch_youtube links it
        v["yt"] = {**(v.get("yt") or {}), "id": str(data["yt_id"]), "via": "studio"}
    if data.get("fb_id"):                    # posted to the Facebook Page from the studio (fbpost.py)
        v["fb"] = {**(v.get("fb") or {}), "id": str(data["fb_id"]), "via": "studio"}
    for k in NUMBERS:
        if k in data and str(data[k]).strip() != "":
            v[k] = int(float(data[k]))
            v["manual"] = True
    v["updated"] = time.time()
    save(db)
    return v


def _get(path, token, **params):
    q = urllib.parse.urlencode({**params, "access_token": token})
    base = GRAPH.replace("graph.facebook.com", "graph.instagram.com") if str(token).startswith("IG") else GRAPH
    req = urllib.request.Request(f"{base}/{path}?{q}", headers=UA)   # an Instagram-login token ("IG...") asks Instagram itself
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def _words(s):
    return re.sub(r"[^a-z0-9 ]+", " ", str(s).lower()).split()


def match(post, titles):
    """The video a post is about: the one whose title's words (5+ of its first words) are in the caption."""
    cap = " ".join(_words(post.get("caption") or ""))
    best, n = None, 0
    for key, title in titles.items():
        w = [x for x in _words(title) if len(x) > 2][:6]
        if len(w) >= 2 and all(x in cap.split() for x in w) and len(w) > n:
            best, n = key, len(w)
    return best


# ----------------------------------------------------------------------------- Instagram
def _ig_configured():
    cfg = S.load_settings().get("instagram") or {}
    return bool(str(cfg.get("token") or "").strip() and str(cfg.get("user_id") or "").strip())


def fetch(log=print):
    """Instagram: the latest Reels and their numbers; matched / linked posts update their videos."""
    cfg = S.load_settings().get("instagram") or {}
    token, uid = str(cfg.get("token") or "").strip(), str(cfg.get("user_id") or "").strip()
    if not token or not uid:
        raise SystemExit("Add your Instagram token and account id in Settings -> 📸 Instagram first.")
    try:
        media = _get(f"{uid}/media", token, limit=50,
                     fields="id,caption,permalink,timestamp,media_product_type,like_count,comments_count")
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", "replace")[:300].replace(token, "***")
        raise SystemExit(f"Instagram said no ({exc.code}): {body}")
    posts, no_insights = [], ""
    for m in media.get("data") or []:
        if m.get("media_product_type") not in ("REELS", "FEED", None):
            continue
        p = {k: m.get(k) for k in ("id", "caption", "permalink", "timestamp")}
        if m.get("like_count") is not None:          # without the insights permission these still come
            p["likes"] = m.get("like_count")
        if m.get("comments_count") is not None:
            p["comments"] = m.get("comments_count")
        if no_insights:
            posts.append(p)
            continue
        try:
            ins = _get(f"{m['id']}/insights", token, metric=",".join(METRICS))
            for item in ins.get("data") or []:
                vals = item.get("values") or [{}]
                p[item["name"]] = vals[0].get("value") if vals else item.get("total_value", {}).get("value")
        except Exception as exc:
            why = _why(exc, token)
            if "permission" in why.lower():          # the same for every post: say it once, in plain words
                no_insights = why
                log("  Instagram won't give views / reach: the token has no insights permission "
                    "(instagram_manage_insights with Facebook login, instagram_business_manage_insights with "
                    "Instagram login). Make a new token with it ticked - likes and comments still come.")
            else:
                log(f"  no numbers for {m.get('permalink')}: {why}")
        posts.append(p)
    titles = _video_titles()
    db = load()                                      # read last: what was typed in meanwhile stays
    db["posts"], db["fetched"] = posts, time.time()
    linked = {v.get("ig_id"): k for k, v in db["videos"].items() if v.get("ig_id")}
    n = 0
    for p in posts:
        key = linked.get(p["id"]) or match(p, titles)
        if not key:
            continue
        v = db["videos"].setdefault(key, {})
        v.update({k: p.get(k) for k in NUMBERS if p.get(k) is not None}, ig_id=p["id"], permalink=p.get("permalink"),
                 updated=time.time())
        v.pop("manual", None)
        n += 1
    save(db)
    log(f"Instagram: {len(posts)} posts, {n} matched to your videos")
    return n


# ----------------------------------------------------------------------------- YouTube
def _yt_configured():
    cfg = S.load_settings()
    return bool(str((cfg.get("youtube") or {}).get("channel_id") or "").strip()
                and str((cfg.get("ideas") or {}).get("youtube_key") or "").strip())


def _yt_analytics_configured(cfg):
    return all(str(cfg.get(k) or "").strip() for k in ("client_id", "client_secret", "refresh_token"))


def _int(x):
    try:
        return int(x)
    except (TypeError, ValueError):
        return None


def _yt_get(path, api_key, **params):
    """One Data API call. The key is in the URL, so error text is reduced to the HTTP code (never the URL)."""
    q = urllib.parse.urlencode({**params, "key": api_key})
    req = urllib.request.Request(f"{YT_DATA}/{path}?{q}", headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as exc:
        raise SystemExit(f"YouTube said no to {path} ({exc.code}) - check the channel id and the API key")


def _yt_videos(api_key, channel):
    """(subscriber count or None when hidden, the newest uploads with their public numbers)."""
    ch = _yt_get("channels", api_key, part="contentDetails,statistics", id=channel)
    items = ch.get("items") or []
    if not items:
        raise SystemExit("YouTube: no channel with that id (it starts with UC; Settings -> ▶ YouTube)")
    item = items[0]
    subs = _int((item.get("statistics") or {}).get("subscriberCount"))
    uploads = item["contentDetails"]["relatedPlaylists"]["uploads"]
    ids, token = [], None
    while len(ids) < YT_MAX:
        extra = {"pageToken": token} if token else {}
        pl = _yt_get("playlistItems", api_key, part="contentDetails", playlistId=uploads, maxResults=50, **extra)
        ids += [i["contentDetails"]["videoId"] for i in pl.get("items") or []]
        token = pl.get("nextPageToken")
        if not token:
            break
    ids = ids[:YT_MAX]
    videos = []
    for i in range(0, len(ids), 50):
        vs = _yt_get("videos", api_key, part="snippet,statistics", id=",".join(ids[i:i + 50]))
        for v in vs.get("items") or []:
            st = v.get("statistics") or {}
            videos.append({"id": v["id"], "title": (v.get("snippet") or {}).get("title") or "",
                           "views": _int(st.get("viewCount")), "likes": _int(st.get("likeCount")),
                           "comments": _int(st.get("commentCount"))})
    return subs, videos


def _yt_access_token(cfg):
    body = urllib.parse.urlencode({"client_id": cfg["client_id"], "client_secret": cfg["client_secret"],
                                   "refresh_token": cfg["refresh_token"], "grant_type": "refresh_token"}).encode()
    req = urllib.request.Request(YT_TOKEN, data=body, headers={**UA, "Content-Type": "application/x-www-form-urlencoded"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)["access_token"]


def _yt_analytics(cfg, start, end):
    """Per video: average view duration (s), average percentage viewed, subscribers gained (net)."""
    token = _yt_access_token(cfg)
    q = urllib.parse.urlencode({"ids": "channel==MINE", "startDate": start, "endDate": end, "dimensions": "video",
                                "metrics": "views,averageViewDuration,averageViewPercentage,subscribersGained,"
                                           "subscribersLost", "sort": "-views", "maxResults": 200})
    req = urllib.request.Request(f"{YT_ANALYTICS}?{q}", headers={**UA, "Authorization": f"Bearer {token}"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    cols = [c["name"] for c in data.get("columnHeaders") or []]
    out = {}
    for row in data.get("rows") or []:
        r = dict(zip(cols, row))
        out[r["video"]] = {"avg_view_secs": round(r.get("averageViewDuration") or 0),
                           "avg_view_pct": round(float(r.get("averageViewPercentage") or 0), 1),
                           "subs_gained": int(r.get("subscribersGained") or 0) - int(r.get("subscribersLost") or 0)}
    return out


def fetch_youtube(log=print):
    """YouTube: your newest uploads' numbers, matched to videos by title, plus the channel's subscriber count."""
    cfg = S.load_settings().get("youtube") or {}
    channel = str(cfg.get("channel_id") or "").strip()
    api_key = str((S.load_settings().get("ideas") or {}).get("youtube_key") or "").strip()
    if not channel or not api_key:
        raise SystemExit("Add your YouTube channel id (Settings -> ▶ YouTube) and the YouTube API key (Settings -> Ideas).")
    subs, videos = _yt_videos(api_key, channel)
    analytics = {}
    if _yt_analytics_configured(cfg):
        try:
            analytics = _yt_analytics(cfg, "2010-01-01", date.today().isoformat())
        except urllib.error.HTTPError as exc:
            log(f"  YouTube Analytics said no ({exc.code}): retention numbers skipped - check the OAuth settings")
        except Exception as exc:
            log(f"  YouTube Analytics failed ({exc.__class__.__name__}): retention numbers skipped")
    now = time.time()
    titles = _video_titles()
    db = load()
    linked = {(v.get("yt") or {}).get("id"): k for k, v in db["videos"].items() if (v.get("yt") or {}).get("id")}
    n = 0
    for v in videos:
        key = linked.get(v["id"]) or match({"caption": v["title"]}, titles)
        if not key:
            continue
        yt = dict((db["videos"].setdefault(key, {}).get("yt") or {}))      # keep the retention numbers if this fetch has none
        yt.update({"id": v["id"], "title": v["title"], "views": v["views"], "likes": v["likes"],
                   "comments": v["comments"], "updated": now}, **(analytics.get(v["id"]) or {}))
        db["videos"][key]["yt"] = yt
        n += 1
    hist = ((db.get("youtube") or {}).get("history") or []) + ([[now, subs]] if subs is not None else [])
    db["youtube"] = {"channel": channel, "subscribers": subs, "fetched": now, "history": hist[-YT_HISTORY:]}
    save(db)
    log(f"YouTube: {len(videos)} uploads, {n} matched to your videos, {subs if subs is not None else 'hidden'} subscribers")
    return n


# ----------------------------------------------------------------------------- Postiz
# The posts the studio sent to Postiz as drafts (their ids are kept when the draft is scheduled there) and, once
# published, their numbers from Postiz's analytics - no Instagram token or YouTube key needed. Postiz's public API is
# rate-limited (30 calls an hour on some instances), so one fetch asks for at most PZ_MAX_CALLS posts, the
# least-recently updated first, and skips posts updated in the last PZ_FRESH seconds.
PZ_PLATFORMS = ("instagram", "facebook", "youtube")
PZ_MAX_CALLS = 20
PZ_FRESH = 6 * 3600
PZ_DAYS = 120                     # how far back the post list looks
PZ_LABELS = {"views": "views", "plays": "views", "likes": "likes", "reactions": "likes", "comments": "comments",
             "shares": "shares", "saves": "saved", "reach": "reach", "impressions": "reach"}


def _pz_configured():
    c = S.load_settings().get("postiz") or {}
    return bool(str(c.get("url") or "").strip() and str(c.get("api_key") or "").strip())


def remember_postiz(key, created, platforms):
    """postiz.draft: Postiz's answer [{postId, integration}] -> the video's posts (platform by integration id)."""
    db = load()
    v = db["videos"].setdefault(key, {})
    pz = v.setdefault("pz", {})
    for item in created if isinstance(created, list) else []:
        p = platforms.get(item.get("integration"))
        if p and item.get("postId"):
            pz[p] = {"post": item["postId"], "integration": item.get("integration")}
    save(db)


def _number(item):
    """One analytics entry -> a number: its total, else the last value of a running count, else the sum of the days."""
    def f(x):
        try:
            return float(str(x).replace(",", ""))
        except (TypeError, ValueError):
            return None
    if item.get("total") not in (None, ""):
        return f(item["total"])
    vals = [f(d.get("total")) for d in item.get("data") or [] if isinstance(d, dict)]
    vals = [x for x in vals if x is not None]
    if not vals:
        return None
    if len(vals) == 1 or item.get("aggregation") == "latest":
        return vals[-1]
    if item.get("aggregation") == "average" or item.get("average"):
        return sum(vals) / len(vals)
    return sum(vals)


def pz_numbers(items):
    """Postiz's analytics list -> {views, likes, comments, shares, saved, reach} (whatever the platform gives)."""
    out = {}
    for item in items if isinstance(items, list) else []:
        k = PZ_LABELS.get(str(item.get("label") or "").strip().lower())
        n = _number(item) if k else None
        if k and n is not None and k not in out:           # "Views" before "Plays", "Likes" before "Reactions"
            out[k] = int(round(n))
    return out


def _lookback(published):
    """Postiz's `date` = days to look back: the smallest of 7 / 30 / 90 that covers the post's age."""
    try:
        from datetime import datetime, timezone
        age = (datetime.now(timezone.utc) - datetime.fromisoformat(str(published).replace("Z", "+00:00"))).days + 1
    except Exception:
        return "90"
    return next((str(d) for d in (7, 30, 90) if age <= d), "90")


def _pz_link(db, posts, titles):
    """The listed posts' state on their videos; those not sent from here (or sent before the ids were kept) are matched
    by the title's words in the text."""
    import postiz
    known = {e.get("post") for v in db["videos"].values() for e in (v.get("pz") or {}).values()}
    for pid, p in posts.items():
        plat = postiz.platform_of((p.get("integration") or {}).get("providerIdentifier"))
        if pid in known or plat not in PZ_PLATFORMS:
            continue
        key = match({"caption": p.get("content") or ""}, titles)
        if key and plat not in (db["videos"].get(key, {}).get("pz") or {}):
            db["videos"].setdefault(key, {}).setdefault("pz", {})[plat] = {"post": pid, "integration":
                                                                           (p.get("integration") or {}).get("id")}
    for v in db["videos"].values():
        for e in (v.get("pz") or {}).values():
            p = posts.get(e.get("post"))
            if p:
                e.update(state=p.get("state"), url=p.get("releaseURL") or e.get("url"), published=p.get("publishDate"))


def fetch_postiz(log=print):
    """Numbers for the videos sent through Postiz: Instagram (when there's no Instagram token of yours),
    Facebook (only from here) and YouTube (when there's no YouTube key)."""
    import postiz
    from datetime import datetime, timedelta, timezone
    now_dt = datetime.now(timezone.utc)
    listed = postiz._req("GET", "/posts?" + urllib.parse.urlencode({
        "startDate": postiz.iso(now_dt - timedelta(days=PZ_DAYS)), "endDate": postiz.iso(now_dt + timedelta(days=60))}),
        timeout=30)
    posts = {p.get("id"): p for p in (listed or {}).get("posts") or [] if isinstance(p, dict)}
    titles = _video_titles()
    db = load()
    _pz_link(db, posts, titles)
    todo, got = [], []
    for key, v in db["videos"].items():
        for plat, e in (v.get("pz") or {}).items():
            if e.get("state") == "PUBLISHED" and time.time() - (e.get("updated") or 0) > PZ_FRESH:
                todo.append((e.get("updated") or 0, key, plat))
    todo.sort()
    calls = missing = 0
    for _, key, plat in todo[:PZ_MAX_CALLS]:
        e = db["videos"][key]["pz"][plat]
        try:
            res = postiz._req("GET", f"/analytics/post/{e['post']}?date={_lookback(e.get('published'))}", timeout=30)
        except postiz.PostizError as exc:
            log(f"  Postiz: no numbers for {key} on {plat} ({exc})")
            if "429" in str(exc):
                break
            continue
        calls += 1
        if isinstance(res, dict) and res.get("missing"):
            missing += 1
            continue
        nums = pz_numbers(res)
        if nums:
            got.append((key, plat, e["post"], nums))
    db = load()                                      # asking took a while: on top of what's there now
    _pz_link(db, posts, titles)
    for key, plat, pid, nums in got:
        v = db["videos"].get(key) or {}
        e = (v.get("pz") or {}).get(plat) or {}
        if e.get("post") != pid:
            continue
        e.update(nums, updated=time.time())
        if plat == "instagram" and not v.get("ig_id") and not v.get("manual"):
            v.update({k: nums[k] for k in NUMBERS if k in nums}, permalink=e.get("url") or v.get("permalink"))
        elif plat == "youtube" and not (v.get("yt") or {}).get("id"):   # (studio uploads have their id)
            v["yt"] = {**(v.get("yt") or {}), **{k: nums.get(k) for k in ("views", "likes", "comments")},
                       "url": e.get("url"), "via": "postiz", "updated": time.time()}
        elif plat == "facebook" and (v.get("fb") or {}).get("via") != "studio":   # the studio's own numbers win
            v["fb"] = {**nums, "url": e.get("url"), "updated": time.time()}
    db["pz_fetched"] = time.time()
    save(db)
    left = max(0, len(todo) - PZ_MAX_CALLS)
    log(f"Postiz: {len(posts)} posts listed, numbers for {calls} published ones"
        + (f", {left} more next time (Postiz's hourly limit)" if left else "")
        + (f"; {missing} published post(s) Postiz can't find on the platform yet (open them in Postiz once)" if missing else ""))
    return calls


# ----------------------------------------------------------------------------- Facebook Page (fbpost.py)
FB_SUM = {"likes": "likes", "comments": "comments"}


def fb_numbers(insights, fields):
    """Reel insights (`<video>/video_insights`) + the video's likes / comments summaries -> {views, likes, comments,
    shares, reach}. Meta's metric names differ by video kind, so a few are tried for each."""
    vals = {}
    for m in insights if isinstance(insights, list) else []:
        v = ((m.get("values") or [{}])[-1] or {}).get("value")
        if m.get("name"):
            vals[m["name"]] = v

    def num(*names):
        for n in names:
            v = vals.get(n)
            if isinstance(v, dict):
                v = sum(x for x in v.values() if isinstance(x, (int, float)))
            if isinstance(v, (int, float)):
                return int(v)
        return None
    out = {"views": num("blue_reels_play_count", "fb_reels_total_plays", "total_video_views", "total_video_plays"),
           "reach": num("post_impressions_unique", "total_video_impressions_unique"),
           "likes": num("post_video_likes_by_reaction_type", "total_video_reactions_by_type_total")}
    social = vals.get("post_video_social_actions") or vals.get("total_video_stories_by_action_type")
    if isinstance(social, dict):
        out["shares"] = social.get("share")
        if out["likes"] is None:
            out["likes"] = social.get("like")
        out["comments"] = social.get("comment")
    for k, f in FB_SUM.items():
        s = ((fields.get(f) or {}).get("summary") or {}).get("total_count")
        if isinstance(s, int) and out.get(k) is None:
            out[k] = s
    return {k: v for k, v in out.items() if v is not None}


def _fb_configured():
    try:
        import fbpost
        return fbpost.ready() and bool(fbpost.load())
    except Exception:
        return False


def fetch_facebook(log=print):
    """Numbers for the Reels the studio posted to the Facebook Page (output/facebook.json), with the Page's token."""
    import fbpost
    posted, got = fbpost.load(), {}
    try:
        pid, name, pt = fbpost.page_token()
    except fbpost.FbError as exc:
        raise SystemExit(f"Facebook: {exc}")
    for key, recs in posted.items():
        rec = (recs or [None])[-1]
        if not rec or not rec.get("video_id"):
            continue
        vid = rec["video_id"]
        try:
            fields = fbpost.call("GET", vid, pt, fields="likes.summary(true),comments.summary(true),permalink_url")
        except fbpost.FbError as exc:
            log(f"  Facebook: {key}: {exc}")
            continue
        try:
            ins = fbpost.call("GET", f"{vid}/video_insights", pt).get("data") or []
        except fbpost.FbError as exc:
            ins = []
            log(f"  Facebook: no insights for {key} ({exc})")
        nums = fb_numbers(ins, fields)
        url = fields.get("permalink_url") or rec.get("permalink")
        if url and url.startswith("/"):
            url = "https://www.facebook.com" + url
        got[key] = {**nums, "id": vid, "url": url, "via": "studio", "updated": time.time()}
    db = load()                                      # asking took a while: on top of what's there now
    for key, new in got.items():
        v = db["videos"].setdefault(key, {})
        v["fb"] = {**(v.get("fb") or {}), **new}
    db["fb_fetched"] = time.time()
    save(db)
    log(f"Facebook: numbers for {len(got)} Reel(s) on {name}")
    return len(got)


# ----------------------------------------------------------------------------- all
def connected():
    return _ig_configured() or _yt_configured() or _pz_configured() or _fb_configured()


def fetch_all(log=print):
    """Whatever is connected: Instagram, YouTube, the Facebook Page, Postiz. One failing does not stop the others."""
    if not connected():
        raise SystemExit("Connect Postiz (Settings -> Postiz), Instagram or YouTube (Settings -> ▶ YouTube) first.")
    errors = []
    for ok, run in ((_ig_configured(), fetch), (_yt_configured(), fetch_youtube), (_fb_configured(), fetch_facebook),
                     (_pz_configured(), fetch_postiz)):
        if ok:
            try:
                run(log)
            except (SystemExit, Exception) as exc:       # a network error must not stop the other one
                errors.append(str(exc) or exc.__class__.__name__)
    if errors:
        raise SystemExit("; ".join(errors))


def _video_titles():
    out = {}
    for p in (ROOT / "episodes").glob("*.json"):
        try:
            e = json.loads(p.read_text(encoding="utf-8-sig"))
        except Exception:
            continue
        key = re.sub(r"[^a-z0-9]+", "_", p.stem.lower()).strip("_")
        if (ROOT / "output" / f"{key}.mp4").exists():
            out[key] = e.get("title") or p.stem
    return out


def _scripts():
    """{video key: its episode file}"""
    out = {}
    for p in (ROOT / "episodes").glob("*.json"):
        out.setdefault(re.sub(r"[^a-z0-9]+", "_", p.stem.lower()).strip("_"), p)
    return out


def _seconds(timing):
    return round(timing["total_frames"] / timing["fps"], 1)


def facts(key, scripts=None):
    """What a video was: its kind, length, set, hook line, regulars - from its episode and render. `scripts` = _scripts(),
    for many videos at once."""
    p = (_scripts() if scripts is None else scripts).get(key)
    about = (S.glance(p, _about) if p else None) or _about({})
    return {**about, "title": about["title"] or key, "seconds": S.glance(ROOT / "build" / key / "timing.json", _seconds)}


def _about(ep):
    shots = ep.get("shots") or []
    return {"title": ep.get("title"), "template": ep.get("template") or "what_if",
            "set": ep.get("set") or "", "hook": next((s.get("line") for s in shots if s.get("line")), ""),
            "hook_style": ep.get("hook_style") or "?",                 # llm.HOOK_STYLES id ("?" = made before 2026-11-27)
            "brainrot": bool(ep.get("brainrot")),
            "keyword": bool(ep.get("cta")),                            # a "Comment WORD" keyword (igreply)
            "guest": bool(ep.get("co_stars") or any(isinstance(c, dict) and c.get("actor")
                                                     for c in (ep.get("cast") or {}).values())),
            "shots": len(shots), "language": ep.get("language") or "en",
            "staging": ep.get("staging") or "-"}                       # a method video's ("-" = not one)


def length_bucket(secs):
    if secs is None:
        return "?"
    return "under 20 s" if secs < 20 else "20-35 s" if secs < 35 else "35-50 s" if secs < 50 else "50 s +"


def _score(r):
    """The number averages use: Instagram views, else reach, else YouTube views, else Facebook views."""
    if r.get("views") is not None:
        return r["views"]
    if r.get("reach") is not None:
        return r["reach"]
    if (r.get("yt") or {}).get("views") is not None:
        return r["yt"]["views"]
    return (r.get("fb") or {}).get("views")


def _avg(xs):
    xs = [x for x in xs if x is not None]
    return round(sum(xs) / len(xs), 1) if xs else None


def _yt_by(rows, field):
    """YouTube by one fact (kind, hook style): views, how much of each video people watch, subscribers it brought."""
    groups = {}
    for r in rows:
        if r.get("yt"):
            groups.setdefault(r.get(field) or "?", []).append(r["yt"])
    return sorted(({"value": k, "videos": len(x), "avg_views": _avg([y.get("views") for y in x]),
                    "avg_view_pct": _avg([y.get("avg_view_pct") for y in x]),
                    "avg_view_secs": _avg([y.get("avg_view_secs") for y in x]),
                    "subs": sum(y.get("subs_gained") or 0 for y in x)} for k, x in groups.items()),
                  key=lambda e: -(e["avg_views"] or 0))


def keyword_counts(scripts=None):
    """The comment-keyword auto-reply (igreply): people who commented a keyword and got a DM, per video."""
    try:
        import igreply
        n = igreply.counts()
    except Exception:
        return {"asked": 0, "sent": 0, "top": []}
    top = sorted(({"key": k, "title": facts(k, scripts).get("title") or k, **v} for k, v in n.items() if k != "?"),
                 key=lambda e: -e["asked"])[:8]
    return {"asked": sum(v["asked"] for v in n.values()), "sent": sum(v["sent"] for v in n.values()), "top": top}


def summary():
    """Every video with numbers + the averages by kind, length, cover and set; and YouTube's by kind."""
    db, scripts = load(), _scripts()
    rows = []
    for key, v in db["videos"].items():
        if v.get("views") is None and v.get("reach") is None and not v.get("yt") and not v.get("fb"):
            continue
        rows.append({"key": key, **facts(key, scripts), **v})
    groups = {}
    for r in rows:
        score = _score(r)
        for dim, val in (("kind", r["template"]), ("length", length_bucket(r["seconds"])),
                         ("cover", (r.get("posted_cover") or "?").upper()), ("set", r["set"]),
                         ("hook", r.get("hook_style") or "?"), ("brainrot", "on" if r.get("brainrot") else "off"),
                         ("staging", r.get("staging") or "-")):
            g = groups.setdefault(dim, {}).setdefault(val, [])
            g.append(score or 0)
    avg = {dim: sorted(({"value": k, "videos": len(x), "avg": round(sum(x) / len(x))} for k, x in d.items()),
                       key=lambda e: -e["avg"]) for dim, d in groups.items()}
    yt = db.get("youtube") or {}
    return {"rows": sorted(rows, key=lambda r: -(_score(r) or 0)), "by": avg, "keyword": keyword_counts(scripts),
            "yt_by": _yt_by(rows, "template"), "yt_by_hook": _yt_by(rows, "hook_style"),
            "youtube": {"channel": yt.get("channel"), "subscribers": yt.get("subscribers"),
                        "fetched": yt.get("fetched"), "history": (yt.get("history") or [])[-60:]},
            "posts": [{k: p.get(k) for k in ("id", "caption", "permalink", "timestamp")} for p in db.get("posts") or []],
            "fetched": max(db.get("fetched") or 0, db.get("pz_fetched") or 0) or None, "covers": {k: v.get("posted_cover") for k, v in db["videos"].items()}}


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "fetch":
        fetch_all()
    else:
        print(json.dumps(summary(), indent=1)[:3000])


if __name__ == "__main__":
    main()
