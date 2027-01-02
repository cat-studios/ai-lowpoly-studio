"""
Send finished videos to Postiz (self-hosted or cloud) as DRAFTS - nothing is scheduled or published from here;
times are set by hand in Postiz.

    python pipeline/postiz.py channels                      # check the key, list connected channels
    python pipeline/postiz.py captions <video name>         # print the generated captions (JSON)
    python pipeline/postiz.py draft <video name> [--posts posts.json]

Settings (config/settings.json -> "postiz"): url, api_key, channels {integration id: {enabled, discord_channel}},
youtube_privacy, made_with_ai, extra_hashtags. API: <url>/api/public/v1 (self-hosted) or
https://api.postiz.com/public/v1 (cloud); header "Authorization: <api key>" (no Bearer).
Upload: POST /upload (multipart "file") -> {id, path}. Draft: POST /posts {"type": "draft", ...}.
"""
import json
import mimetypes
import re
import sys
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import settings as S  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
TRENDY = {   # always-on discovery tags per platform (+ the topic tags the AI picks)
    "instagram": ["#fyp", "#reels", "#explorepage", "#viral", "#trending"],
    "tiktok": ["#fyp", "#foryou", "#foryoupage", "#viral", "#trending"],
    "youtube": ["#shorts", "#trending", "#viral"],
}
MAX_TAGS = 5            # hashtags at the end of a post (Settings postiz.max_hashtags; the user: "limit to 5")
COMMENT_PLATFORMS = ("instagram", "facebook", "linkedin", "threads", "bluesky")   # value[1] = the first comment / reply


class PostizError(RuntimeError):
    pass


def cfg():
    return S.load_settings().get("postiz", {})


def base_url(c=None):
    c = c or cfg()
    u = str(c.get("url") or "").strip().rstrip("/")
    if not u:
        raise PostizError("Set your Postiz address in Settings first")
    if "api.postiz.com" in u:
        return u if u.endswith("/public/v1") else u + "/public/v1"
    if u.endswith("/api/public/v1") or u.endswith("/public/v1"):
        return u
    return u + "/api/public/v1"


def _req(method, path, body=None, headers=None, c=None, timeout=60, raw=None):
    c = c or cfg()
    key = str(c.get("api_key") or "").strip()
    if not key:
        raise PostizError("Add your Postiz API key in Settings (Postiz: Settings > Developers)")
    h = {"Authorization": key, "Accept": "application/json", "User-Agent": "LowPolyStudio/1.0"}
    data = raw
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        h["Content-Type"] = "application/json"
    h.update(headers or {})
    req = urllib.request.Request(base_url(c) + path, data=data, headers=h, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            txt = r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        msg = exc.read().decode("utf-8", "replace")[:300]
        hint = {401: " - the API key was refused", 403: " - not allowed for this key", 404: " - wrong address?",
                413: " - too big", 429: " - Postiz rate limit, try again later"}.get(exc.code, "")
        raise PostizError(f"Postiz said {exc.code}{hint}: {msg}") from None
    except urllib.error.URLError as exc:
        raise PostizError(f"Can't reach Postiz at {base_url(c)} ({exc.reason})") from None
    try:
        return json.loads(txt) if txt.strip() else {}
    except ValueError:
        raise PostizError(f"Postiz answered with something that isn't JSON (wrong address?): {txt[:120]}") from None


def channels(c=None):
    """Connected channels: [{id, name, identifier (provider), picture, disabled}]."""
    out = _req("GET", "/integrations", c=c, timeout=20)
    rows = out if isinstance(out, list) else out.get("integrations", [])
    return [{"id": r.get("id"), "name": r.get("name") or r.get("profile") or r.get("identifier"),
             "identifier": r.get("identifier") or r.get("providerIdentifier") or "", "picture": r.get("picture"),
             "disabled": bool(r.get("disabled"))} for r in rows if r.get("id")]


class _Multipart:
    """A multipart body read straight from the file (a 200 MB video isn't loaded into memory twice)."""

    def __init__(self, head, path, tail):
        self.parts = [head, path, tail]
        self.size = len(head) + path.stat().st_size + len(tail)
        self._fh = None

    def read(self, n=-1):
        while self.parts:
            part = self.parts[0]
            if isinstance(part, bytes):
                self.parts.pop(0)
                if part:
                    return part
                continue
            if self._fh is None:
                self._fh = part.open("rb")
            chunk = self._fh.read(n if n and n > 0 else 1 << 20)
            if chunk:
                return chunk
            self._fh.close()
            self._fh = None
            self.parts.pop(0)
        return b""


def upload(path, c=None, log=print):
    """Multipart upload of the video -> {"id", "path"}."""
    path = Path(path)
    boundary = "----lowpoly" + uuid.uuid4().hex
    mime = mimetypes.guess_type(path.name)[0] or "video/mp4"
    head = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{path.name}\"\r\n"
            f"Content-Type: {mime}\r\n\r\n").encode()
    tail = f"\r\n--{boundary}--\r\n".encode()
    body = _Multipart(head, path, tail)
    log(f"[postiz] uploading {path.name} ({body.size / 1e6:.1f} MB)")
    r = _req("POST", "/upload", c=c, timeout=600, raw=body,
             headers={"Content-Type": f"multipart/form-data; boundary={boundary}",
                      "Content-Length": str(body.size)})
    if not r.get("id") or not r.get("path"):
        raise PostizError(f"Upload didn't return an id/path: {str(r)[:200]}")
    return {"id": r["id"], "path": r["path"]}


# --------------------------------------------------------------------------- captions
def _tag(t):
    t = re.sub(r"[^0-9A-Za-z_]", "", str(t).lstrip("#"))
    # a small model copies the prompt's own instruction in as one tag ("#810specifichashtagsabout...") - real tags are short
    if len(t) > 30 or "hashtag" in t.lower():
        return ""
    return f"#{t}" if len(t) >= 2 else ""


def _tags(*groups, limit=15):
    out, seen = [], set()
    for g in groups:
        for t in g:
            t = _tag(t)
            if t and t.lower() not in seen:
                seen.add(t.lower())
                out.append(t)
    return out[:limit]


def platform_of(identifier):
    i = str(identifier or "").lower()
    for p in ("instagram", "tiktok", "youtube", "discord", "facebook", "linkedin", "threads", "bluesky", "pinterest"):
        if p in i:
            return p
    return "x" if i == "x" else "other"


def max_tags(c=None):
    try:
        return max(0, min(30, int((c or cfg()).get("max_hashtags", MAX_TAGS))))
    except (TypeError, ValueError):
        return MAX_TAGS


def first_comment(c, ai, title):
    """The first comment under an Instagram/Facebook/... post: the user's own text (Settings, {title} filled in), else
    the AI's question to the viewers, else a plain one. "" when switched off."""
    if not c.get("first_comment_on", True):
        return ""
    own = str(c.get("first_comment") or "").strip()
    if own:
        return own.replace("{title}", title)
    return str(ai.get("comment") or "").strip() or "What would YOU do? Tell me below 👇"


def episode_for(video):
    """The episode (or skit) JSON behind output/<video>.mp4 (title + lines feed the captions). None (a gameplay video) = its name."""
    for folder in ("episodes", "skits"):
        ep = ROOT / folder / f"{video}.json"
        if ep.exists():
            return json.loads(ep.read_text(encoding="utf-8-sig"))
    name = S.read_json(ROOT / "output" / "labels.json", {}).get(video)
    return {"title": name or video.replace("_", " "), "shots": []}


STARS = re.compile(r"(?<![\w*])(\*{1,3})(?=[^\s*])([^*\n]*[^\s*])\1(?![\w*])")


def plain(text):
    """Without the stars of *a stressed word*: only Discord makes them bold, everywhere else they'd stand in the post."""
    return STARS.sub(r"\2", STARS.sub(r"\2", text))        # (twice: **a *stress* in a stress**)


def captions(video, chans=None, log=print):
    """Per-channel text: {integration id: {"platform", "content", "title"?, "tags"?}}. AI-written, with relevant
    topic hashtags plus each platform's trendy ones; falls back to a plain template if Ollama is offline."""
    c = cfg()
    ep = episode_for(video)
    title = plain(ep.get("title") or video.replace("_", " "))
    import igreply
    cta = igreply.cta_of(ep)                      # the comment keyword the Instagram auto-reply answers
    drop = set(igreply.keyword_shots(ep))        # the AI never sees the keyword line: only Instagram's text asks for it
    said = {}                                     # whole lines (a shot is only a beat of ~4 words)
    for i, s in enumerate(ep.get("shots", [])):
        if s.get("line") and i not in drop:
            said.setdefault(s.get("beat_group", f"_{i}"), []).append(s["line"])
    lines = [" ".join(x) for x in said.values()]
    ai, game = {}, video.startswith("gameplay_") and not ep.get("shots")
    try:
        if game:      # nobody knows what's in it: the AI would make it up
            ai = {"hashtags": ["#gaming", "#gameplay"], "comment": "Which moment was your favourite? 👇"}
        else:
            import llm
            o = S.load_settings()["ollama"]
            ai = llm.social_copy(o["url"], o["model"], title, lines) or {}
    except Exception as exc:
        log(f"[postiz] AI captions unavailable ({exc.__class__.__name__}) - using a simple caption")
    ai = {k: plain(v) if isinstance(v, str) and k != "discord" else v for k, v in ai.items()}
    if cta:                                       # ...and if it mentions it anyway, that sentence goes
        ai = {k: (igreply.scrub_keyword(v, cta["word"]) if isinstance(v, str) else v) for k, v in ai.items()}
    hook = str(ai.get("caption") or f"{title} 🐾").strip()
    platform_tags = {t.lower() for ts in TRENDY.values() for t in ts} | {"#foryou", "#reel", "#short", "#youtubeshorts",
                                                                          "#tiktok", "#instagram", "#explore"}
    topic = [t for t in (ai.get("hashtags") or []) if isinstance(t, str)
             and _tag(t).lower() not in platform_tags]       # each platform gets only its own discovery tags
    extra = re.findall(r"#?\w+", str(c.get("extra_hashtags") or ""))
    if game:                                      # she isn't in it: only tags you added yourself
        extra = [t for t in extra if _tag(t).lower() not in S.DEFAULTS["postiz"]["extra_hashtags"].split()]
    yt_title = str(ai.get("youtube_title") or title).strip()[:95]
    discord = str(ai.get("discord") or f"New video: **{title}**").strip()
    n = max_tags(c)
    comment = first_comment(c, ai, title)
    cta_text = igreply.cta_line(cta).replace("I'll send you", "I'll DM you") if cta else ""
    out = {}
    for ch in (chans if chans is not None else channels()):
        conf = (c.get("channels") or {}).get(ch["id"], {})
        if chans is None and not conf.get("enabled"):
            continue
        p = platform_of(ch["identifier"])
        if p == "instagram":
            tags = _tags(extra, topic, TRENDY["instagram"], limit=n)
            ig_hook = f"{hook}\n\n💬 {cta_text}" if cta_text else hook
            out[ch["id"]] = {"platform": p, "content": f"{ig_hook}\n.\n.\n{' '.join(tags)}" if tags else ig_hook}
        elif p == "tiktok":
            tags = _tags(TRENDY["tiktok"][:1], extra, topic, TRENDY["tiktok"][1:], limit=n)
            tt_title = re.sub(r"\s{2,}", " ", re.sub(r"#\w+", "", yt_title)).strip() or title   # no "#shorts" on TikTok
            out[ch["id"]] = {"platform": p, "content": f"{hook} {' '.join(tags)}".strip(), "title": tt_title[:90]}
        elif p == "youtube":
            tags = _tags(["#shorts"], extra, topic, TRENDY["youtube"][1:], limit=n)
            out[ch["id"]] = {"platform": p, "content": f"{hook}\n\n{' '.join(tags)}".strip(),
                             "title": (yt_title if len(yt_title) >= 2 else title)[:100],
                             "tags": [t.lstrip("#") for t in _tags(topic, extra, limit=12)]}
        elif p == "discord":
            out[ch["id"]] = {"platform": p, "content": discord}
        else:
            out[ch["id"]] = {"platform": p, "content": f"{hook}\n\n{' '.join(_tags(extra, topic, limit=n))}".strip()}
            if p == "facebook":                                   # a video post's title
                out[ch["id"]]["title"] = re.sub(r"\s*#\w+", "", yt_title).strip()[:100] or title
        if p in COMMENT_PLATFORMS and comment:
            out[ch["id"]]["comment"] = comment
        out[ch["id"]]["name"] = ch.get("name")
    return out


# --------------------------------------------------------------------------- drafts
def settings_for(platform, identifier, text, c):
    if platform == "instagram":
        out = {"__type": "instagram-standalone" if "standalone" in identifier else "instagram",
               "post_type": "post", "is_trial_reel": bool(c.get("trial_reels")), "collaborators": [],
               "made_with_ai": bool(c.get("made_with_ai"))}
        if out["is_trial_reel"]:           # Postiz passes it on as Instagram's trial_params
            g = str(c.get("graduation") or "SS_PERFORMANCE").upper()
            out["graduation_strategy"] = g if g in ("MANUAL", "SS_PERFORMANCE") else "SS_PERFORMANCE"
        return out
    if platform == "youtube":
        return {"__type": "youtube", "title": text.get("title") or "New video", "type": c.get("youtube_privacy", "public"),
                "selfDeclaredMadeForKids": "no", "tags": [{"value": t, "label": t} for t in text.get("tags", [])],
                "made_with_ai": bool(c.get("made_with_ai"))}
    if platform == "facebook":
        return {"__type": "facebook", "post_type": "post", "title": text.get("title") or ""}
    if platform == "tiktok":
        return {"__type": "tiktok", "title": text.get("title", "")[:90], "privacy_level": "PUBLIC_TO_EVERYONE",
                "duet": False, "stitch": False, "comment": True, "autoAddMusic": "no", "brand_content_toggle": False,
                "brand_organic_toggle": False, "video_made_with_ai": bool(c.get("made_with_ai")),
                "content_posting_method": "DIRECT_POST"}
    if platform == "discord":
        return {"__type": "discord", "channel": str(text.get("discord_channel") or "")}
    return {"__type": identifier}


def cover_for(video, mp4, c=None):
    """The thumbnail for the drafts -> (picture file or None, millisecond into the video or None, "a"/"b"/"").
    Settings postiz.cover: "a" (default, the cover picture with the title), "b" (cover B), "frame" (only the cover's
    frame time - TikTok's way, no title on it), "off"."""
    which = str((c or cfg()).get("cover", "a") or "a").lower()
    if which == "off":
        return None, None, ""
    ms = None
    if mp4.parent == ROOT / "output":                       # the current version: its build has the cover's shot
        try:
            b = ROOT / "build" / video
            info = json.loads((b / "cover.json").read_text(encoding="utf-8"))
            tm = json.loads((b / "timing.json").read_text(encoding="utf-8"))
            sh = tm["shots"][int(info["b_shot"] if which == "b" and "b_shot" in info else info["shot"])]
            ms = int((sh["f0"] + sh["n"] // 2) / float(tm["fps"]) * 1000)
        except Exception:
            ms = None
    if which == "frame":
        return None, ms, ""
    import igreply
    stem = mp4.stem[:-len(igreply.NOKW)] if mp4.stem.endswith(igreply.NOKW) else mp4.stem   # the copy shares them
    pic = mp4.with_name(stem + ("_cover_b.jpg" if which == "b" else "_cover.jpg"))
    if which == "b" and not pic.exists():
        pic, which = mp4.with_name(stem + "_cover.jpg"), "a"
    return (pic if pic.exists() else None), ms, (which if pic.exists() else "")


# --------------------------------------------------------------------------- when
USED_SLOTS = ROOT / "build" / "postiz_slots.json"     # dates this studio already gave drafts (find-slot may not count drafts)


def iso(dt):
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")


def parse_date(text):
    """An ISO date from the browser or Postiz -> aware datetime (UTC), else None."""
    try:
        dt = datetime.fromisoformat(str(text).strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _used():
    try:
        return set(json.loads(USED_SLOTS.read_text(encoding="utf-8")))
    except Exception:
        return set()


def _remember(when):
    now = datetime.now(timezone.utc)
    keep = {d for d in _used() if (parse_date(d) or now) > now - timedelta(days=1)} | {iso(when)}
    try:
        S.write_json(USED_SLOTS, sorted(keep))
    except Exception:
        pass


def next_slot(c=None, ids=None, log=print):
    """The next free time from the channels' time slots in Postiz (Postiz: a channel's ... menu -> Edit Time Slots)
    -> (UTC datetime, "slot" | "default"). One date for the whole group: the latest of the ticked channels' next slots,
    stepped a day on while one of this studio's own drafts already has it. No slots / no answer = tomorrow, next full hour."""
    c = c or cfg()
    ids = ids if ids is not None else [k for k, v in (c.get("channels") or {}).items() if v.get("enabled")]
    found = []
    for cid in ids[:4]:
        try:
            d = parse_date((_req("GET", f"/find-slot/{cid}", c=c, timeout=20) or {}).get("date"))
            if d:
                found.append(d)
        except PostizError as exc:
            log(f"[postiz] no free slot from Postiz for one channel ({exc})")
    now = datetime.now(timezone.utc)
    if not found:
        return (now + timedelta(days=1)).replace(minute=0, second=0, microsecond=0), "default"
    when, used = max(found), _used()
    for _ in range(60):
        if iso(when) not in used and when > now:
            break
        when += timedelta(days=1)
    return when, "slot"


def discord_link(mp4, log=print):
    """The video's link on the user's Zipline (Settings -> Posting -> Zipline) for a Discord post, or None (not set up / failed:
    then the video is attached as before)."""
    try:
        import zipline
        if not zipline.configured():
            return None
        return zipline.upload(mp4, log=log)
    except Exception as exc:
        log(f"[postiz] Zipline upload failed ({exc}) - attaching the video to the Discord post instead")
        return None


def draft(video, texts=None, log=print, mp4=None, when=None):
    """Upload the video once and create one DRAFT per enabled channel. Returns Postiz's reply.
    mp4 = the file to upload (default output/<video>.mp4; earlier versions pass their own file).
    when = the date (ISO / datetime) the drafts sit at on Postiz's calendar; None = the next free time slot."""
    c = cfg()
    chans = {ch["id"]: ch for ch in channels(c)}
    enabled = {k: v for k, v in (c.get("channels") or {}).items() if v.get("enabled") and k in chans}
    if not mp4:                     # no Instagram among the drafts: the copy without the comment keyword
        import igreply
        ig = any(platform_of(chans[k]["identifier"]) == "instagram" for k in enabled)
        mp4 = igreply.file_for(video, "instagram" if ig else "other", ROOT / "output")
    mp4 = Path(mp4)
    if not mp4.exists():
        raise PostizError(f"No video output/{video}.mp4")
    if not enabled:
        raise PostizError("No channels ticked - choose them in Settings > Posting > Postiz")
    from progress import report
    report(0.1, "Writing captions")
    texts = texts or captions(video, [chans[k] for k in enabled], log)
    report(0.3, "Uploading the video")
    media = upload(mp4, c, log)
    video_media = {"id": media["id"], "path": media["path"]}
    pic, ms, which = cover_for(video, mp4, c)
    thumb = None
    if pic:
        report(0.75, "Uploading the cover")
        try:
            thumb = upload(pic, c, log)
            video_media["thumbnail"] = thumb["path"]          # Instagram: the Reel's cover; YouTube: its thumbnail
        except PostizError as exc:
            log(f"[postiz] the cover didn't upload ({exc}) - the platforms pick their own frame")
            which = ""
    if ms is not None:
        video_media["thumbnailTimestamp"] = ms                # TikTok (and Instagram without a cover picture)
    report(0.85, "Creating drafts")
    posts = []
    for cid, conf in enabled.items():
        ch = chans[cid]
        p = platform_of(ch["identifier"])
        t = dict(texts.get(cid) or {})
        t["discord_channel"] = conf.get("discord_channel", "")
        if p == "discord" and not t["discord_channel"]:
            log(f"[postiz] skipping {ch['name']}: set its Discord channel ID in Settings > Posting > Postiz")
            continue
        value = {"content": t.get("content", ""), "image": []}
        link = discord_link(mp4, log) if p == "discord" else None
        if link:                                              # Discord: a Zipline link plays inline, no attachment
            if link not in value["content"]:
                value["content"] = (value["content"].rstrip() + "\n" + link).strip()
        elif p != "discord" or conf.get("discord_attach", True):
            value["image"] = [dict(video_media)]
        values = [value]
        comment = str(t.get("comment") or "").strip()
        if comment and p in COMMENT_PLATFORMS:
            values.append({"content": comment, "image": []})     # posted as the first comment (text only)
        sets = settings_for(p, ch["identifier"], t, c)
        if p == "youtube" and thumb:
            sets["thumbnail"] = {"id": thumb["id"], "path": thumb["path"]}
        posts.append({"integration": {"id": cid}, "value": values, "settings": sets})
        log(f"[postiz] draft for {ch['name']} ({p})")
    if not posts:
        raise PostizError("Nothing to send")
    when = parse_date(when) if isinstance(when, str) else when
    if when is None:
        when, how = next_slot(c, [p["integration"]["id"] for p in posts], log)
        log(f"[postiz] {'next free time slot' if how == 'slot' else 'no time slots in Postiz - tomorrow'}: {iso(when)}")
    body = {"type": "draft", "date": iso(when), "shortLink": False, "tags": [],
            "posts": posts}
    try:
        res = _req("POST", "/posts", body, c=c, timeout=120)
    except PostizError as exc:
        if "400" not in str(exc) or "thumbnail" not in str(exc).lower():
            raise
        log("[postiz] Postiz refused the cover fields - sending the drafts without them")
        for post in posts:
            post["settings"].pop("thumbnail", None)
            for v in post["value"]:
                v["image"] = [{"id": m["id"], "path": m["path"]} for m in v["image"]]
        which = ""
        res = _req("POST", "/posts", body, c=c, timeout=120)
    if mp4.parent == ROOT / "output":
        try:
            import stats
            if which:
                stats.update(video, {"posted_cover": which})     # 📊 Stats compares cover A and B
            stats.remember_postiz(video, res, {cid: platform_of(chans[cid]["identifier"]) for cid in enabled})
        except Exception as exc:
            log(f"[postiz] couldn't note the posts for Stats ({exc.__class__.__name__})")
    _remember(when)
    log(f"[postiz] created {len(posts)} draft(s) for {iso(when)} - change the time in Postiz if you like")
    report(1.0, "Done")
    return res


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    cmd = sys.argv[1]
    try:
        if cmd == "channels":
            print(json.dumps(channels(), indent=1))
        elif cmd == "captions":
            print(json.dumps(captions(sys.argv[2]), indent=1, ensure_ascii=False))
        elif cmd == "draft":
            texts = None
            if "--posts" in sys.argv:
                texts = json.loads(Path(sys.argv[sys.argv.index("--posts") + 1]).read_text(encoding="utf-8"))
            mp4 = sys.argv[sys.argv.index("--mp4") + 1] if "--mp4" in sys.argv else None
            when = sys.argv[sys.argv.index("--date") + 1] if "--date" in sys.argv else None
            if when and not parse_date(when):
                sys.exit(f"[postiz] not a date: {when}")
            res = draft(sys.argv[2], texts, mp4=mp4, when=when)
            print("POSTIZ_RESULT=" + json.dumps(res))
        else:
            sys.exit(__doc__)
    except PostizError as exc:
        sys.exit(f"[postiz] {exc}")


if __name__ == "__main__":
    main()
