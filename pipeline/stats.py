"""
Stats: how the posted videos did, next to what they were - so you can see which kinds of video work.

Numbers come straight from each platform (never through Postiz: the user, 2026-12-25), each optional:
  - Instagram (Graph API: your token + Instagram account id in Settings -> Posting -> 📸 Instagram; each Reel is matched to its video
    by the title in its caption, or linked by hand on the Stats page).
  - YouTube (Settings -> Posting -> ▶ YouTube: your channel id; the YouTube API key from Settings -> Making videos -> Ideas & fact check). Views, likes, comments
    and the channel's subscriber count come from the public Data API. Average view duration / percentage viewed and
    subscribers gained per video need Analytics: a Google OAuth client plus a refresh token (Settings -> Posting -> ▶ YouTube -> 🔑 Connect YouTube).
    Each YouTube upload is matched to its video by its title.
  - Facebook (the Page's own token, fbpost.py): the Reels the studio posted, and those whose link it knows.
    Views and reach need the permission read_insights (Meta's page lists pages_manage_engagement too); likes and comments come without it.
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
import title_forms  # noqa: E402

STORE = ROOT / "assets" / "stats" / "stats.json"
GRAPH = "https://graph.facebook.com/v27.0"
YT_DATA = "https://www.googleapis.com/youtube/v3"
YT_ANALYTICS = "https://youtubeanalytics.googleapis.com/v2/reports"
YT_TOKEN = "https://oauth2.googleapis.com/token"
IG_MAX = 200                      # newest Instagram posts looked at per fetch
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


def remember_postiz(key, created, platforms):
    """postiz.draft: Postiz's answer [{postId, integration}] -> what was sent there (the Videos page's 📤; no numbers)."""
    db = load()
    pz = db["videos"].setdefault(key, {}).setdefault("pz", {})
    for item in created if isinstance(created, list) else []:
        p = platforms.get(item.get("integration"))
        if p and item.get("postId"):
            pz[p] = {"post": item["postId"], "integration": item.get("integration")}
    save(db)


def _yt_id(e):
    """A stored YouTube entry's video id: its own, else the one in its link (known from Postiz)."""
    m = re.search(r"(?:v=|shorts/|youtu\.be/)([\w-]{11})", str((e or {}).get("url") or ""))
    return str((e or {}).get("id") or (m.group(1) if m else ""))


def _fb_id(e):
    """The same for Facebook."""
    m = re.search(r"/(?:reel|videos)/(\d+)", str((e or {}).get("url") or ""))
    return str((e or {}).get("id") or (m.group(1) if m else ""))


def _same(old, id_of, new):
    """The stored entry for post `new`: posted again = the old post's numbers go."""
    return {**((old or {}) if id_of(old) in ("", new) else {}), "id": new}


def update(key, data):
    """The Stats page / Cover popup: posted cover, a link to an Instagram post, or numbers typed in by hand."""
    db = load()
    v = db["videos"].setdefault(key, {})
    if data.get("posted_cover") in ("a", "b", ""):
        v["posted_cover"] = data["posted_cover"]
    if "ig_id" in data:
        old, v["ig_id"] = v.get("ig_id"), str(data["ig_id"] or "")
        if old and v["ig_id"] and old != v["ig_id"] and not v.get("manual"):      # another post: the old one's numbers go
            for k in (*NUMBERS, "permalink"):
                v.pop(k, None)
        post = next((p for p in db.get("posts") or [] if p["id"] == v["ig_id"]), None)
        if not v["ig_id"]:                       # taken off by hand: its link must not bring it back
            v.pop("permalink", None)
        if post:
            v.update({k: post.get(k) for k in NUMBERS if post.get(k) is not None}, permalink=post.get("permalink"))
            if post.get("views") is not None:    # else the typed ones stay, with their day
                v.pop("manual", None)
    if data.get("yt_id"):                    # uploaded to YouTube from the studio (ytpost.py): fetch_youtube links it
        v["yt"] = {**_same(v.get("yt"), _yt_id, str(data["yt_id"])), "via": "studio"}
    if data.get("fb_id"):                    # posted to the Facebook Page from the studio (fbpost.py)
        v["fb"] = {**_same(v.get("fb"), _fb_id, str(data["fb_id"])), "via": "studio"}
    for k in NUMBERS:
        if k in data and str(data[k]).strip() != "":
            v[k] = int(float(data[k]))
            v["manual"], v["updated"] = True, time.time()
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
        w = [x for x in _words(title_forms.subject(title)) if len(x) > 2][:6]        # (many titles share an opener)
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
        raise SystemExit("Add your Instagram token and account id in Settings -> Posting -> 📸 Instagram first.")
    fields = "id,caption,permalink,timestamp,media_product_type,like_count,comments_count"
    try:
        media = _get(f"{uid}/media", token, limit=50, fields=fields)
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", "replace")[:300].replace(token, "***")
        raise SystemExit(f"Instagram said no ({exc.code}): {body}")
    listed = media.get("data") or []
    seen, broke = set(), False
    while len(listed) < IG_MAX and (media.get("paging") or {}).get("next"):
        after = (media["paging"].get("cursors") or {}).get("after")
        if not after or after in seen:
            break
        seen.add(after)
        try:
            media = _get(f"{uid}/media", token, limit=50, fields=fields, after=after)
        except Exception as exc:                     # the newest ones still get their numbers
            log(f"  Instagram: couldn't list the older posts ({_why(exc, token)})")
            broke = True
            break
        listed += media.get("data") or []
    posts, no_insights = [], ""
    for m in listed[:IG_MAX]:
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
                if "limit" in why.lower():           # Meta's own: posting and the auto-reply need the token too
                    no_insights = why
        posts.append(p)
    titles = _video_titles()
    db = load()                                      # read last: what was typed in meanwhile stays
    db["posts"], db["fetched"] = posts, time.time()
    linked = {v.get("ig_id"): k for k, v in db["videos"].items() if v.get("ig_id")}
    by_link = {v["permalink"]: k for k, v in db["videos"].items() if v.get("permalink") and not v.get("ig_id")}    # (known from Postiz)
    known = lambda p: linked.get(p["id"]) or by_link.get(p.get("permalink"))      # noqa: E731
    taken, n = {known(p) for p in posts}, 0
    if broke:                                        # a known post may be among those not listed
        taken |= set(linked.values()) | set(by_link.values())
    for p in posts:                                  # newest first: an older post with the same title takes nothing over
        key = known(p) or match(p, titles)
        if not key or not known(p) and key in taken:
            continue
        taken.add(key)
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
        raise SystemExit("YouTube: no channel with that id (it starts with UC; Settings -> Posting -> ▶ YouTube)")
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
                           "comments": _int(st.get("commentCount")),
                           "published": (v.get("snippet") or {}).get("publishedAt")})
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
        raise SystemExit("Add your YouTube channel id (Settings -> Posting -> ▶ YouTube) and the YouTube API key (Settings -> Making videos -> Ideas & fact check).")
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
    linked = {_yt_id(v.get("yt")): k for k, v in db["videos"].items() if _yt_id(v.get("yt"))}
    taken, n = {linked.get(v["id"]) for v in videos}, 0
    for v in videos:                                 # newest first (as Instagram)
        key = linked.get(v["id"]) or match({"caption": v["title"]}, titles)
        if not key or v["id"] not in linked and key in taken:
            continue
        taken.add(key)
        yt = dict((db["videos"].setdefault(key, {}).get("yt") or {}))      # keep the retention numbers if this fetch has none
        yt.update({"id": v["id"], "title": v["title"], "views": v["views"], "likes": v["likes"],
                   "comments": v["comments"], "published": v.get("published"), "updated": now}, **(analytics.get(v["id"]) or {}))
        db["videos"][key]["yt"] = yt
        n += 1
    hist = ((db.get("youtube") or {}).get("history") or []) + ([[now, subs]] if subs is not None else [])
    db["youtube"] = {"channel": channel, "subscribers": subs, "fetched": now, "history": hist[-YT_HISTORY:]}
    save(db)
    log(f"YouTube: {len(videos)} uploads, {n} matched to your videos, {subs if subs is not None else 'hidden'} subscribers")
    return n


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
        return fbpost.ready() and bool(fbpost.load() or any(_fb_id(v.get("fb")) for v in load()["videos"].values()))
    except Exception:
        return False


def fetch_facebook(log=print):
    """Numbers for the Page's Reels, with the Page's token: the studio's own (output/facebook.json) and those known by link."""
    import fbpost
    posted, got = fbpost.load(), {}
    try:
        pid, name, pt = fbpost.page_token()
    except fbpost.FbError as exc:
        raise SystemExit(f"Facebook: {exc}")
    mine = {key: recs[-1] for key, recs in posted.items() if recs and recs[-1] and recs[-1].get("video_id")}
    for key, v in load()["videos"].items():          # went out another way: its link is known
        if key not in mine and _fb_id(v.get("fb")):
            mine[key] = {"video_id": _fb_id(v["fb"])}
    no_insights = False
    for key, rec in mine.items():
        vid = rec["video_id"]
        try:
            fields = fbpost.call("GET", vid, pt, fields="likes.summary(true),comments.summary(true),permalink_url,created_time")
        except fbpost.FbError as exc:
            log(f"  Facebook: {key}: {exc}")
            continue
        ins = []
        try:
            if not no_insights:
                ins = fbpost.call("GET", f"{vid}/video_insights", pt).get("data") or []
        except fbpost.FbError as exc:
            if "permission" in str(exc).lower() and "does not support" not in str(exc):     # (that one is about one Reel) the same for every Reel: say it once, in plain words
                no_insights = True
                log("  Facebook won't give views / reach: the token lacks read_insights (or pages_manage_engagement). "
                    "Make a new token with both ticked (Settings -> Posting -> 📘 Facebook) - likes and comments still come.")
            else:
                log(f"  Facebook: no insights for {key} ({exc})")
        nums = fb_numbers(ins, fields)
        url = fields.get("permalink_url") or rec.get("permalink")
        if url and url.startswith("/"):
            url = "https://www.facebook.com" + url
        got[key] = {**nums, "id": vid, "url": url, "via": "studio", "published": fields.get("created_time"),
                    "updated": time.time()}
    db = load()                                      # asking took a while: on top of what's there now
    for key, new in got.items():
        v = db["videos"].setdefault(key, {})
        v["fb"] = {**_same(v.get("fb"), _fb_id, new["id"]), **new}
    db["fb_fetched"] = time.time()
    save(db)
    log(f"Facebook: numbers for {len(got)} Reel(s) on {name}")
    return len(got)


# ----------------------------------------------------------------------------- all
def connected():
    return _ig_configured() or _yt_configured() or _fb_configured()


def fetch_all(log=print):
    """Whatever is connected: Instagram, YouTube, the Facebook Page. One failing does not stop the others."""
    if not connected():
        raise SystemExit("Connect Instagram, Facebook or YouTube in Settings first.")
    errors = []
    for ok, run in ((_ig_configured(), fetch), (_yt_configured(), fetch_youtube), (_fb_configured(), fetch_facebook)):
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


NO_SCRIPT = ("gameplay", "skit")          # kinds without an episode: not compared with the others, not learned from


def _seconds(timing):
    return round(timing["total_frames"] / timing["fps"], 1)


def facts(key, scripts=None):
    """What a video was: its kind, length, set, hook line, regulars - from its episode and render. `scripts` = _scripts(),
    for many videos at once."""
    p = (_scripts() if scripts is None else scripts).get(key)
    about = (S.glance(p, _about) if p else None) or _about({})
    if not p and key.startswith("gameplay_"):                 # cut from a recording (gameplay.py): no episode, only a name
        about = {**about, "template": "gameplay", "title": S.read_json(ROOT / "output" / "labels.json", {}).get(key)}
    if not p and key.startswith("skit_"):                     # (skit.py; still one when its lines are in the trash)
        about = {**(S.glance(ROOT / "skits" / f"{key}.json", _about) or about), "template": "skit"}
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


def post_views(r):
    """{platform: views of its post} of one row; where Instagram gave no views its reach stands in."""
    ig = r.get("views") if r.get("views") is not None else r.get("reach")
    return {p: v for p, v in (("ig", ig), ("yt", (r.get("yt") or {}).get("views")), ("fb", (r.get("fb") or {}).get("views")))
            if v is not None}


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
    """Every video with numbers, most views first, and YouTube's averages by kind and hook style (what works: learn.report)."""
    db, scripts = load(), _scripts()
    when = {p["id"]: p.get("timestamp") for p in db.get("posts") or []}
    rows = []
    for key, v in db["videos"].items():
        if v.get("views") is None and v.get("reach") is None and not v.get("yt") and not v.get("fb"):
            continue
        row = {"key": key, **facts(key, scripts), **v}
        if v.get("ig_id") in when:                   # Instagram's own date, and when its numbers were read (learn.py)
            row.update(published=when[v["ig_id"]], updated=v.get("updated") if v.get("manual") else db.get("fetched"))
        rows.append(row)
    yt = db.get("youtube") or {}
    return {"rows": sorted(rows, key=lambda r: -sum(post_views(r).values())), "keyword": keyword_counts(scripts),
            "yt_by": _yt_by(rows, "template"), "yt_by_hook": _yt_by([r for r in rows if r.get("template") not in NO_SCRIPT], "hook_style"),
            "youtube": {"channel": yt.get("channel"), "subscribers": yt.get("subscribers"),
                        "history": (yt.get("history") or [])[-60:]},
            "posts": [{k: p.get(k) for k in ("id", "caption", "permalink", "timestamp")} for p in db.get("posts") or []],
            "fetched": max(db.get("fetched") or 0, db.get("fb_fetched") or 0, yt.get("fetched") or 0) or None, "covers": {k: v.get("posted_cover") for k, v in db["videos"].items()}}


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "fetch":
        fetch_all()
    else:
        print(json.dumps(summary(), indent=1)[:3000])


if __name__ == "__main__":
    main()
