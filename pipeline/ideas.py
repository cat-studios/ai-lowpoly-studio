"""
Trending topics -> an idea database for video titles (the Ideas page, Custom Video's Idea step, random video
cards, series).

Sources (free, no accounts, nothing about the user is sent - a generic User-Agent only):
  - Google Trends daily trending searches (RSS) for each region in REGIONS (US, UK, Lithuania),
  - Wikipedia's most-read articles of the day (English; Lithuanian for LT),
  - Wikipedia's featured article and "on this day" events,
  - a built-in calendar of upcoming holidays and seasons (no internet needed).
  Reddit: through the user's own Redlib (a front-end), Arctic Shift as the backup - see reddit_sub.
Raw items pass a word filter (no tragedies, politics, crime, gossip), then the AI keeps the ones that make a good
adult-audience "What if / How does" video and writes each as {topic, angle, template}. Stored in
assets/ideas/ideas.json (gitignored, the user's data): ideas are hidden, starred or marked used
(with the videos that used them).

CLI: python pipeline/ideas.py fetch      (the web app runs it as an "ideas" job)
"""
import datetime as dt
import hashlib
import html
import json
import re
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIR = ROOT / "assets" / "ideas"
DB = DIR / "ideas.json"
UA = "LowPolyStudio/1.0 (trending topics for video ideas)"
REGIONS = {"US": "United States", "GB": "United Kingdom", "LT": "Lithuania", "WW": "Worldwide"}
TREND_REGIONS = ("US", "GB", "LT")          # the countries asked for by name (WW = sources without a country)
# every source: settings switch (Settings -> Making videos -> Ideas & fact check), label + icon for the Ideas page's Source filter
SOURCES = {
    "google": ("google_trends", "🔥 Google Trends"),
    "news": ("google_news", "📰 Google News: science, tech, health"),
    "wikipedia": ("wikipedia", "📖 Wikipedia most-read"),
    "dyk": ("did_you_know", "💡 Wikipedia: Did you know"),
    "onthisday": ("on_this_day", "📅 On this day"),
    "nasa": ("nasa", "🔭 NASA image of the day"),
    "holidays": ("holidays", "🎉 Holidays & seasons"),
    "bluesky": ("bluesky", "🦋 Bluesky trending"),
    "hackernews": ("hackernews", "🧡 Hacker News"),
    "youtube": ("youtube", "▶️ YouTube popular"),
    "reddit": ("reddit", "👽 Reddit"),
    "mine": (None, "✍ Yours"),
    "ai": (None, "✨ Made up by the AI"),
}
NEWS_SECTIONS = ("SCIENCE", "TECHNOLOGY", "HEALTH")
NEWS_LOCALE = {"US": "hl=en-US&gl=US&ceid=US:en", "GB": "hl=en-GB&gl=GB&ceid=GB:en", "LT": "hl=lt&gl=LT&ceid=LT:lt"}
YOUTUBE_CATEGORIES = {"28": "Science & Technology", "27": "Education", "15": "Pets & Animals", "20": "Gaming"}
# upcoming holidays/seasons by month (shown from the month before): (month, day, name)
CALENDAR = [(1, 1, "New Year's Day"), (2, 14, "Valentine's Day"), (2, 16, "Lithuanian Independence Day"),
            (3, 17, "St Patrick's Day"), (3, 20, "the first day of spring"), (4, 1, "April Fools' Day"),
            (4, 22, "Earth Day"), (5, 20, "World Bee Day"), (6, 21, "the longest day of the year"),
            (6, 24, "Midsummer (Joninės)"), (7, 4, "the Fourth of July"), (8, 8, "International Cat Day"),
            (9, 22, "the first day of autumn"), (10, 31, "Halloween"), (11, 1, "All Saints' Day"),
            (11, 27, "Thanksgiving"), (12, 21, "the shortest day of the year"), (12, 24, "Christmas Eve"),
            (12, 25, "Christmas"), (12, 31, "New Year's Eve")]
CURIOUS = re.compile(r"\b(invent\w*|discover\w*|first|launch\w*|patent\w*|opens?|opened|founded|record|"
                     r"invention|demonstrat\w*|unveil\w*|published|premiere\w*|lands?|landed|orbit\w*|telescope|"
                     r"zoo|museum|bridge|tower|railway|subway|toy|game|animal|dinosaur|fossil|comet|planet)\b", re.I)
PER_SOURCE = 30              # trending items per source per fetch
PER_SOURCE_OF = {"reddit": 90}   # Reddit's subreddits are the richest source of questions
STALE_HOURS = 12             # the Ideas page fetches again when the newest batch is older than this

# never a cute catgirl video: the AI filter checks too, this keeps the obvious ones from ever reaching it
BLOCK = re.compile(r"\b(dies|died|dead|death|killed|kill|killings|murder\w*|shootings?|shot|stabbed|crash|war|attack|bomb|"
                   r"terror\w*|suicide|abuse|assault|rape|arrest\w*|court|trial|lawsuit|sentenced|prison|election|"
                   r"vote|voting|president|senator|governors?|mayors?|minister|parliament|trump|biden|putin|israel|gaza|ukraine|"
                   r"russia|(?:geo)?politic\w*|democrat\w*|republican\w*|nazi|porn\w*|sex\w*|drugs?|cocaine|overdose|"
                   r"cancers?|obituar\w*|funerals?|earthquakes?|hurricanes?|floods?|flooding|wildfires?|fires?|famine|"
                   r"massacre\w*|genocide|disasters?|explosions?|riots?|invasions?|secession|occup\w*|scandals?|"
                   r"divorce|nfl|nba|body\s+dumps?|true\s+crime|serial\s+killers?|"
                   r"premier league|vs\.?|odds|bet|betting|lottery|stock|stocks|crypto\w*|bitcoin|guns?|rifles?|sniper\w*|"
                   r"weapons?|missiles?|grenades?)\b", re.I)


# guessing where someone is from by their face / skin: stereotypes (2026-12-13, "Does your face give away your
# nationality?" from a "european looks" post)
LOOKS_ORIGIN = re.compile(r"\b(?:nationalit\w*|ethnicit\w*|racial|racis[mt]\w*|skin colou?r|"
                          r"(?:european|asian|african|latin[oa]?|arab|indian|slavic|nordic|white|black|brown)\s+"
                          r"(?:looks|features|faces?|people look)|(?:look|looks|looking)\s+(?:european|asian|african|"
                          r"latin[oa]?|arab|indian|slavic|nordic|foreign|ethnic))\b", re.I)


ADULT_OK = re.compile(r"^(sex\w*|porn\w*|drugs?|cocaine)$", re.I)


def blocked(it):
    """The BLOCK word that drops a trending item (None = kept). Reddit posts may be adult (sex, porn, drugs)."""
    if LOOKS_ORIGIN.search(f"{it.get('text', '')} {it.get('context', '')}"):
        return "looks / origin"
    for m in BLOCK.finditer(f"{it.get('text', '')} {it.get('context', '')}"):
        if it.get("source") == "reddit" and ADULT_OK.match(m.group(0)):
            continue
        return m.group(0)
    return None


def _get(url, timeout=12):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


# --------------------------------------------------------------------------- sources -> raw items
def google_trends(geo):
    """[{text, context, source, region, url}] from Google's daily trending searches RSS."""
    out = []
    root = ET.fromstring(_get(f"https://trends.google.com/trending/rss?geo={geo}"))
    ns = {"ht": "https://trends.google.com/trending/rss"}
    for it in root.iter("item"):
        title = (it.findtext("title") or "").strip()
        news = [n.findtext("ht:news_item_title", default="", namespaces=ns) for n in it.findall("ht:news_item", ns)]
        if title:
            out.append({"text": title, "context": " / ".join(x for x in news if x)[:300], "source": "google",
                        "region": geo})
    return out


def wikipedia_most_read(lang="en", region="US"):
    day = dt.date.today() - dt.timedelta(days=1)
    url = f"https://api.wikimedia.org/feed/v1/wikipedia/{lang}/featured/{day:%Y/%m/%d}"
    data = json.loads(_get(url))
    out = []
    for a in ((data.get("mostread") or {}).get("articles") or [])[:40]:
        t = ((a.get("titles") or {}).get("normalized") or "").strip()
        if t and not t.startswith(("Main Page", "Special:", "Wikipedia:", "File:")):
            out.append({"text": t, "context": str(a.get("description") or a.get("extract") or "")[:300],
                        "source": "wikipedia", "region": region,
                        "url": ((a.get("content_urls") or {}).get("desktop") or {}).get("page")})
    return out


def wikipedia_extras(lang="en", region="US"):
    """The featured article and "on this day" events (curious history, inventions, firsts)."""
    day = dt.date.today()
    data = json.loads(_get(f"https://api.wikimedia.org/feed/v1/wikipedia/{lang}/featured/{day:%Y/%m/%d}"))
    out = []
    tfa = data.get("tfa") or {}
    if tfa.get("normalizedtitle"):
        out.append({"text": tfa["normalizedtitle"], "context": str(tfa.get("description") or "")[:300],
                    "source": "wikipedia", "region": region})
    # "on this day": the FULL list of the date's events (the featured feed's short pick was mostly wars and deaths -
    # all filtered out), the curious ones first: inventions, discoveries, launches, firsts, openings
    try:
        full = json.loads(_get(f"https://api.wikimedia.org/feed/v1/wikipedia/{lang}/onthisday/events/"
                               f"{day:%m}/{day:%d}", timeout=20)).get("events") or []
    except Exception:
        full = data.get("onthisday") or []
    events = [str(ev.get("text") or "").strip() for ev in full]
    events = [(t, ev.get("year")) for t, ev in zip(events, full) if t and not BLOCK.search(t)]
    events.sort(key=lambda te: not CURIOUS.search(te[0]))
    for txt, year in events[:25]:
        out.append({"text": txt[:200], "context": f"on this day in {year}", "source": "onthisday", "region": region})
    return out


def google_news(geo, section):
    """Today's headlines in Google News' science / technology / health sections (not general news)."""
    root = ET.fromstring(_get(f"https://news.google.com/rss/headlines/section/topic/{section}?{NEWS_LOCALE[geo]}"))
    out = []
    for it in list(root.iter("item"))[:15]:
        title = re.sub(r"\s+-\s+[^-]+$", "", (it.findtext("title") or "").strip())     # "Headline - Source"
        if title:
            out.append({"text": title[:200], "context": section.lower(), "source": "news", "region": geo,
                        "url": it.findtext("link")})
    return out


def did_you_know():
    """Wikipedia's "Did you know..." facts on today's main page."""
    data = json.loads(_get("https://en.wikipedia.org/w/api.php?action=parse&page=Template:Did_you_know"
                           "&prop=text&format=json&formatversion=2"))
    html = data.get("parse", {}).get("text", "")
    out = []
    for li in re.findall(r"<li>(.*?)</li>", html, flags=re.S):
        txt = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", li)).replace("&#160;", " ").strip()
        if txt.startswith("...") or txt.startswith("\u2026"):
            out.append({"text": "Did you know " + txt.lstrip(".\u2026 ").rstrip(" ?") + "?", "context": "Wikipedia",
                        "source": "dyk", "region": "WW"})
    return out[:12]


def nasa_apod(key=""):
    """NASA's Image of the Day feed (several space stories; the APOD API timed out / answered 500 on 2026-11-25),
    else the APOD API."""
    try:
        root = ET.fromstring(_get("https://www.nasa.gov/feeds/iotd-feed/", timeout=20).decode("utf-8", "replace").strip())
        out = [{"text": (it.findtext("title") or "").strip()[:120],
                "context": re.sub(r"<[^>]+>", "", it.findtext("description") or "")[:300].strip(),
                "source": "nasa", "region": "WW", "url": it.findtext("link")}
               for it in list(root.iter("item"))[:6] if (it.findtext("title") or "").strip()]
        if out:
            return out
    except Exception:
        pass
    url = f"https://api.nasa.gov/planetary/apod?api_key={key or 'DEMO_KEY'}"
    try:                                     # the shared demo key is slow at times: wait longer, then once more
        d = json.loads(_get(url, timeout=30))
    except Exception:
        time.sleep(3)
        d = json.loads(_get(url, timeout=30))
    return [{"text": str(d.get("title") or "")[:120], "context": str(d.get("explanation") or "")[:300],
             "source": "nasa", "region": "WW", "url": d.get("hdurl") or d.get("url")}] if d.get("title") else []


def public_holidays(today=None):
    """Real public holidays in the next 45 days for each country (Nager.Date)."""
    today = today or dt.date.today()
    out = []
    for geo in TREND_REGIONS:
        for h in json.loads(_get(f"https://date.nager.at/api/v3/NextPublicHolidays/{geo}")):
            try:
                days = (dt.date.fromisoformat(h["date"]) - today).days
            except Exception:
                continue
            if 0 <= days <= 45:
                out.append({"text": h.get("name") or h.get("localName"), "context": f"public holiday in {days} days",
                            "source": "holidays", "region": geo})
    return out


def bluesky_trending():
    d = json.loads(_get("https://public.api.bsky.app/xrpc/app.bsky.unspecced.getTrendingTopics?limit=25"))
    return [{"text": str(t.get("displayName") or t.get("topic") or "")[:120], "context": "trending on Bluesky",
             "source": "bluesky", "region": "WW"} for t in (d.get("topics") or []) if t.get("displayName") or t.get("topic")]


def hackernews():
    d = json.loads(_get("https://hn.algolia.com/api/v1/search?tags=front_page&hitsPerPage=30"))
    return [{"text": str(h.get("title") or "")[:200], "context": "Hacker News front page", "source": "hackernews",
             "region": "WW", "url": h.get("url")} for h in (d.get("hits") or []) if h.get("title")]


def youtube_popular(key):
    """The most popular videos per country in curious categories (needs a free YouTube Data API key)."""
    out = []
    for geo in TREND_REGIONS:
        for cat, cname in YOUTUBE_CATEGORIES.items():
            try:
                d = json.loads(_get("https://www.googleapis.com/youtube/v3/videos?part=snippet&chart=mostPopular"
                                    f"&regionCode={geo}&videoCategoryId={cat}&maxResults=8&key={key}"))
            except Exception:
                continue          # some categories have no chart in some countries
            for v in d.get("items") or []:
                sn = v.get("snippet") or {}
                if sn.get("title"):
                    out.append({"text": sn["title"][:150], "context": f"popular in {cname}", "source": "youtube",
                                "region": geo, "url": f"https://www.youtube.com/watch?v={v.get('id')}"})
    return out


# --------------------------------------------------------------------------- Reddit (your Redlib, Arctic Shift backup)
# Reddit refuses its public .json / RSS without an account and no longer hands out API keys, so the posts come from
# the user's own Redlib (a Reddit front-end: Settings ideas.redlib_url) - the live "top of the day" with real scores,
# read from its HTML - and, when that fails or is empty, from Arctic Shift (a free public Reddit archive, no key;
# its scores stay 0/1 for ~36 h, so it reads posts 2-5 days old and keeps the most upvoted).
REDDIT_SUBS = ["hypotheticalsituation", "whatif", "todayilearned", "interestingasfuck", "explainlikeimfive",
               "askscience", "NoStupidQuestions", "Showerthoughts", "AskReddit"]
REDDIT_PER_SUB = 25                   # posts kept per page (a Redlib page shows about 25)
REDDIT_MAX_SUB = 40                   # per subreddit: today's top, topped up from the week's top
# AskReddit is mostly opinion threads: only the hypothetical ones become videos
REDDIT_ONLY = {"askreddit": re.compile(r"\b(what if|what would happen|would you rather|hypothetical\w*|if you could|"
                                       r"imagine)\b", re.I)}
ARCTIC = "https://arctic-shift.photon-reddit.com/api/posts/search"
ARCTIC_AFTER, ARCTIC_BEFORE = "5d", "2d"   # old enough for real scores


def reddit_subs(cfg):
    subs = cfg.get("reddit_subs")
    if isinstance(subs, str):
        subs = subs.splitlines()
    out = []
    for s in subs if subs else REDDIT_SUBS:
        s = re.sub(r"^(https?://)?[\w.-]*/?(r/)?", "", str(s).strip(), flags=re.I) if "/" in str(s) else str(s).strip()
        s = s.strip("/ ").split("/")[0]
        if re.fullmatch(r"\w{2,30}", s) and s.lower() not in (o.lower() for o in out):
            out.append(s)
    return out


REDDIT_BODY = 300        # characters of a post's text the AI reads with its title


def _reddit_post(sub, title, score, nsfw, link, body="", image=None):
    """One post -> a trending item (None when it isn't wanted). NSFW posts are kept (adult audience)."""
    import html
    title = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", str(title or "")))).strip()
    only = REDDIT_ONLY.get(sub.lower())
    if not title or (only and not only.search(title)):
        return None
    title = re.sub(r"^(TIL|ELI5|TIFU|PSA|CMV)\s*[:\-–]?\s*((that|about|of)\s+)?", "", title, flags=re.I).strip()
    body = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", html.unescape(re.sub(r"<[^>]+>", " ", str(body or ""))))  # [text](link)
    body = re.sub(r"\s+([,.!?;:])", r"\1", re.sub(r"\s+", " ", re.sub(r"https?://\S+|[*_#>~`]+", " ", body))).strip()
    it = {"text": title[:200], "context": f"r/{sub}, {int(score or 0)} upvotes" + (", NSFW" if nsfw else ""),
          "source": "reddit", "region": "WW", "where": f"r/{sub}", "score": int(score or 0), "url": link}
    if body and body.lower() not in ("[removed]", "[deleted]"):
        it["body"] = body[:REDDIT_BODY]      # the post's own words: the setup is often there, not in the title
    elif image:
        it["image"] = image                   # a picture post: described by the vision model (describe_pictures)
    return it


REDDIT_PICS = 10         # picture posts (no text) a subreddit gets described per pull (a few seconds each)
PIC_MAX = 4_000_000      # bytes


def arctic_picture(p):
    """An Arctic Shift post's picture: a ~640 px preview, else the link itself when it is an image."""
    try:
        img = p["preview"]["images"][0]
        res = sorted((r for r in img.get("resolutions") or [] if r.get("width", 0) >= 320), key=lambda r: r["width"])
        url = (res[0] if res else img["source"])["url"]
    except Exception:
        url = p.get("url") if re.search(r"\.(jpe?g|png)$", str(p.get("url") or ""), re.I) else None
    return html.unescape(url) if url else None


def describe_pictures(items, log=print, ollama=None):
    """Reddit picture posts without text: the vision model says in one line what the picture shows, and that line goes
    to the idea picker like a post's text. Up to REDDIT_PICS a subreddit; a failure leaves the item as a title."""
    import base64, time
    todo, per = [], {}
    for it in items:
        if it.get("image") and not it.get("body") and per.get(it.get("where"), 0) < REDDIT_PICS:
            per[it.get("where")] = per.get(it.get("where"), 0) + 1
            todo.append(it)
    if not todo:
        return
    if ollama is None:
        import settings as S
        ollama = S.load_settings().get("ollama") or {}
    import llm
    t0, done = time.time(), 0
    for it in todo:
        try:
            req = urllib.request.Request(it["image"], headers={"User-Agent": UA, "Accept": "image/jpeg,image/png,image/*"})
            with urllib.request.urlopen(req, timeout=15) as r:
                data = r.read(PIC_MAX + 1)
            if len(data) > PIC_MAX:
                continue
            r = llm.chat_json(ollama["url"], ollama.get("vision_model") or ollama["model"],
                              "You describe pictures from Reddit posts in plain words.",
                              f'The post is titled "{it["text"]}". In one short sentence, what does the picture show? '
                              'Reply with JSON only: {"picture": "..."}',
                              temperature=0.2, images=[base64.b64encode(data).decode()], max_tokens=120)
            pic = re.sub(r"\s+", " ", str((r or {}).get("picture") or "")).strip() if isinstance(r, dict) else ""
            if pic:
                it["body"] = "picture: " + pic[:REDDIT_BODY]
                done += 1
        except ConnectionError:
            break                                # no picture model running: the rest stay titles
        except Exception:
            continue
    log(f"[ideas] described {done} of {len(todo)} Reddit picture(s) in {time.time() - t0:.0f}s")


def redlib_items(sub, page, base):
    """Posts on a Redlib listing page (its HTML: div.post > h2.post_title > the post's own link, div.post_score's
    title = the exact score; class "stickied" = pinned, an "nsfw" tag = adult)."""
    out = []
    for block in re.split(r'<div class="post[ "]', page)[1:]:
        head = block[:block.find(">")]
        if "stickied" in head:
            continue
        m = re.search(r'<h2 class="post_title">(.*?)</h2>', block, re.S)
        if not m:
            continue
        links = re.findall(r'<a href="(/r/[^"]+/comments/[^"]+)"[^>]*>(.*?)</a>', m.group(1), re.S)
        if not links:
            continue
        path, title = links[-1]
        sc = re.search(r'class="post_score" title="(-?\d+)"', block)
        nsfw = bool(re.search(r'class="[^"]*\bnsfw\b', block))
        bd = re.search(r'<div class="post_body[^"]*">(.*?)</div>', block, re.S)
        mb = re.search(r'<div class="post_media_content">(.*?)</div>', block, re.S)
        md = mb and (re.search(r'poster="(/[^"]+)"', mb.group(1)) or re.search(r'<img[^>]*src="(/[^"]+)"', mb.group(1)))  # a video's still / the image
        pic = base.rstrip("/") + html.unescape(md.group(1)) if md else None
        it = _reddit_post(sub, title, sc.group(1) if sc else 0, nsfw, base.rstrip("/") + path,
                          bd.group(1) if bd else "", pic)
        if it:
            out.append(it)
    return out[:REDDIT_PER_SUB]


def _redlib_page(sub, base, when):
    req = urllib.request.Request(f"{base.rstrip('/')}/r/{sub}/top?t={when}",
                                 headers={"User-Agent": UA, "Accept": "text/html",
                                          "Cookie": "show_nsfw=on; blur_nsfw=off"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return redlib_items(sub, r.read().decode("utf-8", "replace"), base)


def redlib_top(sub, base):
    """Today's top posts, topped up from the week's top (quiet subreddits have only a few a day)."""
    out = _redlib_page(sub, base, "day")
    if len(out) < REDDIT_MAX_SUB:
        try:
            seen = {o["text"] for o in out}
            out += [o for o in _redlib_page(sub, base, "week") if o["text"] not in seen]
        except Exception:
            pass                               # today's are enough
    return out[:REDDIT_MAX_SUB]


def arctic_items(sub, d):
    posts = [p for p in (d or {}).get("data") or [] if isinstance(p, dict)
             and not p.get("stickied") and not p.get("removed_by_category")
             and str(p.get("selftext") or "") not in ("[removed]", "[deleted]")]
    posts.sort(key=lambda p: -int(p.get("score") or 0))
    out = []
    for p in posts:
        link = f"https://www.reddit.com/r/{sub}/comments/{p['id']}/" if p.get("id") else None
        it = _reddit_post(sub, p.get("title"), p.get("score"), p.get("over_18"), link, p.get("selftext"),
                          arctic_picture(p))
        if it:
            out.append(it)
        if len(out) >= REDDIT_MAX_SUB:
            break
    return out


def arctic_top(sub):
    import urllib.parse
    q = urllib.parse.urlencode({"subreddit": sub, "after": ARCTIC_AFTER, "before": ARCTIC_BEFORE, "limit": 100})
    return arctic_items(sub, json.loads(_get(f"{ARCTIC}?{q}", timeout=25)))


def reddit_sub(sub, base, log=print):
    """Your Redlib first, then Arctic Shift (logged when it stands in)."""
    if base:
        try:
            got = redlib_top(sub, base)
            if got:
                return got
            why = "nothing on the page"
        except Exception as exc:
            why = f"{exc.__class__.__name__}: {str(exc)[:60]}"
        log(f"[ideas] Redlib r/{sub}: {why} - using Arctic Shift")
    return arctic_top(sub)


def calendar_items(today=None):
    """Holidays and seasons in the next 45 days (no internet)."""
    today = today or dt.date.today()
    out = []
    for m, d, name in CALENDAR:
        when = dt.date(today.year, m, d)
        if when < today:
            when = dt.date(today.year + 1, m, d)
        days = (when - today).days
        if days <= 45:
            out.append({"text": name, "context": f"in {days} days" if days else "today", "source": "holidays",
                        "region": "LT" if "Lithuan" in name or "Jonin" in name else "US"})
    return out


def gather(log=print, cfg=None, only=None):
    """Every source switched on in Settings that answers; one that fails is skipped (logged). `only` = just that
    source (the Ideas page's button for it - pulled even when its switch is off)."""
    if cfg is None:
        import settings as S
        cfg = S.load_settings().get("ideas") or {}
    on = (lambda src: src == only) if only else (lambda src: cfg.get(SOURCES[src][0], True))      # noqa: E731
    items, jobs = [], []
    if on("google"):
        jobs += [(f"Google Trends {g}", lambda g=g: google_trends(g)) for g in TREND_REGIONS]
    if on("news"):
        jobs += [(f"Google News {g} {sec.lower()}", lambda g=g, sec=sec: google_news(g, sec))
                 for g in TREND_REGIONS for sec in NEWS_SECTIONS]
    if on("wikipedia"):
        jobs += [("Wikipedia (en)", lambda: wikipedia_most_read("en", "US")),
                 ("Wikipedia (lt)", lambda: wikipedia_most_read("lt", "LT"))]
    if on("onthisday"):
        jobs += [("Wikipedia featured + on this day", lambda: wikipedia_extras("en", "US"))]
    if on("dyk"):
        jobs += [("Wikipedia Did you know", did_you_know)]
    if on("nasa"):
        jobs += [("NASA picture of the day", lambda: nasa_apod(cfg.get("nasa_key", "")))]
    if on("holidays"):
        jobs += [("Public holidays", public_holidays), ("Holidays and seasons", calendar_items)]
    if on("bluesky"):
        jobs += [("Bluesky trending", bluesky_trending)]
    if on("hackernews"):
        jobs += [("Hacker News", hackernews)]
    if on("youtube") and cfg.get("youtube_key"):
        jobs += [("YouTube popular", lambda: youtube_popular(cfg["youtube_key"]))]
    elif on("youtube"):
        log("[ideas] YouTube popular: skipped (add a YouTube API key in Settings -> Making videos -> 💡 Ideas & fact check)")
    if on("reddit"):
        base = str(cfg.get("redlib_url") or "").strip()
        jobs += [(f"Reddit r/{s}", lambda s=s: reddit_sub(s, base, log)) for s in reddit_subs(cfg)]
    for name, fn in jobs:
        try:
            got = fn()
            items += got
            log(f"[ideas] {name}: {len(got)}")
        except Exception as exc:
            msg = re.sub(r"key=[\w-]+", "key=...", str(exc))[:80]       # never print an API key
            log(f"[ideas] {name}: skipped ({exc.__class__.__name__}: {msg})")
    keep = [it for it in items if not blocked(it)]
    # at most PER_SOURCE items from one source (news alone gave 118): every source gets a say, and the AI pass
    # stays a couple of minutes
    import random
    by_src = {}
    for it in keep:
        by_src.setdefault(it["source"], []).append(it)
    cap = lambda src: 10 ** 6 if only else PER_SOURCE_OF.get(src, PER_SOURCE)       # one source asked for: all of it  # noqa: E731
    keep = [it for src, lst in by_src.items() for it in (random.sample(lst, cap(src)) if len(lst) > cap(src) else lst)]
    random.shuffle(keep)                     # every AI batch sees several sources (each keeps its best)
    describe_pictures(keep, log)
    log(f"[ideas] {len(items)} trending item(s), {len(keep)} after the word filter")
    return keep


# --------------------------------------------------------------------------- the AI picks and shapes ideas
TEMPLATE_IDS = ("what_if", "how_it_works", "quick_facts", "mini_story", "top_five", "myth_or_fact", "this_or_that",
                "guess_what", "conversation", "gadget_story", "talk_to_you", "deep_theory", "pov", "talk_show",
                "walk_talk", "desktop", "duo_vibe", "fake_lore", "couch_date", "cosy_explainer")
PICK = (
    "You find ideas for short, funny animated videos for adults where a cute cartoon catgirl answers a "
    "curious question (kinds: what_if = an impossible situation imagined, how_it_works = how a real thing works, "
    "quick_facts = surprising true facts, mini_story = a small adventure, top_five = a countdown of five things, "
    "myth_or_fact = common beliefs checked, this_or_that = two things compared, guess_what = guess a thing from "
    "clues). From the trending items, keep ONLY "
    "those that can become such a video: science, nature, animals, space, food, drinks, nightlife, games, "
    "inventions, places, holidays, horror and spooky things, sports in general, everyday mysteries. Famous people are welcome (musicians and bands, actors, "
    "artists, inventors, historic figures - the Beatles, John Lennon); skip private people, "
    "politics, tragedies, crime, weapons, gossip, betting and anything sad, and never name a company or "
    "product brand. Games, anime, films, shows, memes and pop culture are welcome topics - name them freely "
    "(what if you lived in a block game for a year, why anime eyes are so big). Write topic and angle in ENGLISH even when the item is in another language. "
    "Each item says its source in [brackets]: from every source in the list keep at least the best one or two "
    "that could work with a general angle (an odd fact about a person -> the thing they did or made; a historic "
    "first -> how that invention works), unless none can work. Items from [reddit] are questions, facts and what-ifs "
    "real people asked - they are already video-shaped, so keep EVERY one that could work (most can), adult topics "
    "included. Topic and angle are about the subject only - never mention the catgirl in them. "
    "Reply with JSON only: {\"ideas\": [{\"item\": number, "
    "\"topic\": \"2-6 words\", \"angle\": \"the video's angle in one short sentence\", \"template\": "
    "\"" + "|".join(TEMPLATE_IDS) + "\"}]}")


# Companies, products and teams that got through the AI's "no brands, no people" rule (2026-12-03: the
# 76ers, Starlink, Boeing 787). Games / anime / films are fine topics since 2026-12-11 (propwords.FRANCHISE keeps
# them out of the picture instead), famous people too
BRAND_WORDS = set("""starlink spacex tesla iphone ipad samsung boeing airbus nba nfl nhl fifa uefa 76ers lakers
youtube tiktok instagram twitter facebook google amazon chatgpt openai""".split())


def name_problem(text, trend="", subject=None):
    """Why a title / idea names something it shouldn't ("" = fine): a company / product brand, a model number, or
    the catgirl herself as the subject (`subject` = the part that says what
    it's about, e.g. an idea's topic - its angle may well say "the catgirl explains...")."""
    t = str(text or "")
    words = re.findall(r"[A-Za-z0-9][\w'’/-]*", t)
    low = [w.lower().strip("'’") for w in words]
    if re.search(r"\bcat ?girls?\b", t if subject is None else str(subject), re.I):
        return "it's about the catgirl herself"
    if LOOKS_ORIGIN.search(t) or (subject is not None and LOOKS_ORIGIN.search(str(subject))):
        return "guesses where someone is from by their looks"
    hit = next((w for w in low for part in re.split(r"[/-]", w) if part in BRAND_WORDS), None)
    if hit:
        return f"names a brand ({hit})"
    if re.search(r"[A-Za-z]/[A-Za-z]|\b\d+(?!st\b|nd\b|rd\b|th\b|am\b|pm\b|s\b)[a-z]{2,}\b|\b[a-z]+\d+\b", t, re.I):
        return "has a model number or a name with a slash"
    return ""


def same_sides(title):
    """'Which is better, a magnet or a magnet?' - both sides of an 'X or Y' / 'X vs Y' are the same thing."""
    m = re.search(r"([\w' -]{2,40}?)\s+(?:or|vs\.?|versus)\s+([\w' -]{2,40})", str(title or ""), re.I)
    if not m:
        return False
    norm = lambda s: re.sub(r"\b(a|an|the|which|is|better|would|you|rather)\b", " ", s.lower()).split()  # noqa: E731
    a, b = norm(m.group(1)), norm(m.group(2))
    return bool(a) and a[-2:] == b[:len(a[-2:])] and len(b) <= len(a[-2:]) + 1


def pick_ideas(items, ollama, log=print, batch=30, generous=False):
    """The AI's ideas from the trending items, `batch` at a time (a bad answer is asked once more, cooler).
    `generous` (one source pulled on purpose): keep every item that could work."""
    import llm
    out = []
    if any(it.get("body") for it in items):
        batch = min(batch, 15)               # with post texts 30 items overflow a 4k context (the prompt's start is cut)
    for k in range(0, len(items), batch):
        chunk = items[k:k + batch]
        listing = "\n".join(f"{i}. [{it['source']}] {it['text']}" + (f" ({it['context'][:120]})" if it.get("context") else "")
                            + (f" - post: {it['body']}" if it.get("body") else "")
                            for i, it in enumerate(chunk))
        ask = f"Trending items:\n{listing}" + ("\n\nThese were picked on purpose: keep EVERY item that could become a "
                                              "video - at least half of them." if generous else "")
        r = None
        for temp in (0.4, 0.2):
            try:
                r = llm.chat_json(ollama["url"], ollama["model"], PICK, ask, temp)
                break
            except Exception as exc:
                err = exc
                if exc.__class__.__name__ in ("LocalOff", "ConnectionError", "ConnectionRefusedError"):
                    break                          # no AI at all: asking again won't help
        if r is None:
            log(f"[ideas] the AI couldn't sort batch {k // batch + 1} ({err.__class__.__name__})")
            continue
        for x in (r.get("ideas") or []) if isinstance(r, dict) else []:
            try:
                it = chunk[int(x.get("item"))]
            except Exception:
                continue
            topic = re.sub(r"\s+", " ", str(x.get("topic") or "")).strip()[:60]
            if not topic or blocked({"text": f"{topic} {x.get('angle', '')}", "source": it["source"]}):
                continue
            name = it["text"].strip()
            if len(re.findall(r"\b[A-Z][\w'’]*", name)) >= 2 and name.lower() in topic.lower():
                continue      # the topic is just the trending name (a game, film, person): "Grand Theft Auto VI"
            why = name_problem(f"{topic}. {x.get('angle', '')}", name, subject=topic)
            if why:
                log(f"[ideas] skipped '{topic}': {why}")
                continue
            out.append({"topic": topic, "angle": str(x.get("angle") or "").strip()[:200],
                        "template": x.get("template") if x.get("template") in
                        TEMPLATE_IDS else "what_if",
                        "source": it["source"], "region": it["region"], "trend": it["text"][:120],
                        "url": it.get("url"), "where": it.get("where", "")})
    return out


INVENT = (
    "You invent ideas for short, funny animated videos for adults where a cute cartoon catgirl answers a curious "
    "question. Mix the kinds and the subjects (science, nature, animals, space, food, everyday mysteries, history, "
    "games, pop culture, spooky things). No politics, tragedies, crime, real private people or company brands. Each "
    "one different from the others and from the ideas you're told already exist. Topic and angle are about the "
    "subject only - never mention the catgirl. Reply with JSON only: {\"ideas\": [{\"topic\": \"2-6 words\", "
    "\"angle\": \"the video's angle in one short sentence\", \"template\": \"" + "|".join(TEMPLATE_IDS) + "\"}]}")


def invent(ollama, count=8, theme="", known=()):
    """Ideas made up by the AI, no trending source (Ideas page -> ✨ Generate ideas); `theme` steers them. Each kept
    one passes the same checks as trending ideas."""
    import llm
    ask = (f"Invent {count} ideas" + (f" about: {theme}" if theme else "") + "."
           + (f"\nAlready there (don't repeat): {'; '.join(list(known)[:40])}" if known else ""))
    r = llm.chat_json(ollama["url"], ollama["model"], INVENT, ask, 0.9)
    out = []
    for x in (r.get("ideas") or []) if isinstance(r, dict) else []:
        if not isinstance(x, dict):
            continue
        topic = re.sub(r"\s+", " ", str(x.get("topic") or "")).strip()[:60]
        angle = str(x.get("angle") or "").strip()[:200]
        if not topic or blocked({"text": f"{topic} {angle}", "source": "ai"}) or name_problem(f"{topic}. {angle}", subject=topic):
            continue
        out.append({"topic": topic, "angle": angle, "source": "ai", "region": "WW",
                    "template": x.get("template") if x.get("template") in TEMPLATE_IDS else "what_if"})
    return out[:count]


STATEMENT = (
    "The user gives you a statement. Turn it into complete ideas for short, funny animated videos for adults, where a "
    "cute cartoon catgirl talks to the camera. First say what the things it names are (a person, a machine, a film "
    "prop, a place...) and stay true to that in every idea. Then judge the statement honestly: what is true, and what is wrong or "
    "exaggerated (say so plainly - never repeat a false claim as a fact). Then the ideas: every one is about THIS "
    "statement, each from a clearly different side (how it would work, what goes wrong, what it would be like at home, "
    "a comparison, a myth check, a story...). The steps follow from each other and use real details. Write about the "
    "subject only - never mention the catgirl. Reply with JSON only: {\"names\": \"what each named thing is\", \"truth\": \"what's right and what isn't, 1-2 "
    "short sentences\", \"ideas\": [{\"title\": \"a catchy video title, 4-10 words\", \"template\": \""
    + "|".join(TEMPLATE_IDS) + "\", \"hook\": \"the first spoken line, 8 words at most\", \"steps\": [\"3 to 5 "
    "short steps, each a plain point of the video (no 'she explains', no film clips or montages)\"], \"ending\": \"the funny or surprising last line\"}]}")


def from_statement(ollama, statement, count=5, log=print):
    """Whole video ideas from something the user claims ("Mr. Fusion is possible because of D-D fusion"): title, kind,
    hook, steps and ending each. The outline is the idea's `angle`, which every writer already gets. The user's own
    words: no trend filter - the writer's own hate / explicit checks still apply."""
    import llm
    import llm_lines
    import llm_writer
    facts = llm_writer.research(statement, log, ollama["url"], ollama["model"])[1]
    r = llm.chat_json(ollama["url"], ollama["model"], STATEMENT, f"Statement: {statement}\nMake {count} ideas."
                      + (f"\nFacts from Wikipedia:\n{facts[:1500]}" if facts else ""), 0.8)
    r = r if isinstance(r, dict) else {}
    line = lambda x: re.sub(r"\s+", " ", x.replace(";", ",")).strip() if isinstance(x, str) else ""
    truth, out = line(r.get("truth"))[:300], []
    for x in r.get("ideas") if isinstance(r.get("ideas"), list) else []:
        if not isinstance(x, dict) or not line(x.get("title")):
            continue
        steps = [line(s).rstrip(".") for s in (x.get("steps") if isinstance(x.get("steps"), list) else []) if line(s)][:5]
        angle = " ".join(p for p in (
            f"Opens with: \"{line(x.get('hook'))}\"" if line(x.get("hook")) else "",
            "Then: " + "; ".join(steps) + "." if steps else "",
            f"Ends with: \"{line(x.get('ending'))}\"" if line(x.get("ending")) else "",
            f"Keep it honest: {truth}" if truth else "") if p)[:1000]
        title = line(x["title"]).strip('"')[:90]
        if llm_lines.is_hate(f"{title} {angle}") or llm_lines.is_explicit(f"{title} {angle}"):
            continue
        out.append({"topic": title, "titles": [title], "angle": angle, "source": "mine", "where": statement[:70],
                    "template": x.get("template") if x.get("template") in TEMPLATE_IDS else "what_if"})
    return out[:count], truth


# --------------------------------------------------------------------------- the database
def load():
    import settings
    return settings.read_json(DB, {"fetched": 0, "ideas": []})


def save(db):
    DIR.mkdir(parents=True, exist_ok=True)
    import settings
    settings.write_json(DB, db, 1)


def clear():
    """Every idea out: the database goes to assets/ideas/.trash/ (never deleted) and an empty one starts; the pull
    times stay, so the page doesn't fetch everything again by itself. -> (how many, the list's name in the trash)."""
    db = load()
    n, name = len(db.get("ideas") or []), ""
    if n and DB.exists():
        trash = DIR / ".trash"
        trash.mkdir(parents=True, exist_ok=True)
        name = f"ideas-{dt.datetime.now():%Y%m%d-%H%M%S}.json"
        DB.replace(trash / name)
    save({"fetched": db.get("fetched", 0), "pulled": db.get("pulled") or {}, "ideas": []})
    return n, name


def put_back(name):
    """↩ Undo of clear(): the ideas of that list in the trash, under the ones that are there now (those stay as they are).
    -> how many came back. The list stays in the trash."""
    import settings
    f = DIR / ".trash" / name
    if not re.fullmatch(r"ideas-\d{8}-\d{6}\.json", name) or not f.exists():
        raise ValueError("this list isn't in the trash any more")
    db = load()
    have = {i["id"] for i in db["ideas"]}
    back = [i for i in settings.read_json(f, {}).get("ideas") or [] if i["id"] not in have]
    db["ideas"] += back
    save(db)
    return len(back)


def _id(topic):
    return re.sub(r"[^a-z0-9]+", "_", topic.lower()).strip("_")[:40] + "_" + \
        hashlib.sha1(topic.lower().encode()).hexdigest()[:5]


def add(db, idea, log=print):
    """Add an idea unless the same topic is already there (then its trend info is refreshed). Returns it."""
    key = re.sub(r"[^a-z0-9]+", " ", idea["topic"].lower()).strip()
    for old in db["ideas"]:
        if re.sub(r"[^a-z0-9]+", " ", old["topic"].lower()).strip() == key:
            old["seen"] = time.time()
            return old
    idea = {"id": _id(idea["topic"]), "topic": idea["topic"], "angle": idea.get("angle", ""),
            "template": idea.get("template", "what_if"), "source": idea.get("source", "mine"),
            "region": idea.get("region", ""), "trend": idea.get("trend", ""), "url": idea.get("url"),
            "where": idea.get("where", ""), "added": time.time(), "seen": time.time(), "starred": False, "hidden": False, "used": [],
            "titles": list(idea.get("titles") or [])}
    db["ideas"].insert(0, idea)
    return idea


def find(db, iid):
    return next((i for i in db["ideas"] if i["id"] == iid), None)


def mark_used(iid, episode_id):
    db = load()
    it = find(db, iid)
    if it and episode_id not in it["used"]:
        it["used"].append(episode_id)
        save(db)


def fresh(limit=12, region=None):
    """New ideas for the cards: not hidden, not used - starred first, then Reddit's (weekly.PREFER_SOURCES), newest
    trend first."""
    db = load()
    out = [i for i in db["ideas"] if not i["hidden"] and not i["used"] and (not region or i["region"] == region)]
    prefer = ("reddit",)
    out.sort(key=lambda i: (not i["starred"], i.get("source") not in prefer, -i.get("seen", 0)))
    return out[:limit]


def stale():
    return time.time() - load().get("fetched", 0) > STALE_HOURS * 3600


def fetch(log=print, only=None):
    """Read what's trending (every source, or `only` one) and add the AI's ideas. Only a full fetch resets the
    12-hour clock; each source's last pull is kept in db["pulled"]."""
    import settings as S
    from progress import report
    if only and only not in SOURCES or only in ("mine", "ai"):
        raise SystemExit(f"unknown source {only!r}")
    report(0.05, f"Reading {SOURCES[only][1]}" if only else "Reading what's trending")
    items = gather(log, only=only)
    report(0.4, "Picking video ideas")
    o = S.load_settings()["ollama"]
    picked = pick_ideas(items, o, log, generous=bool(only)) if items else []
    db = load()
    new = sum(1 for p in picked if find(db, _id(p["topic"])) is None and add(db, p))
    now = time.time()
    pulled = db.setdefault("pulled", {})
    if only:
        pulled[only] = now
    else:
        db["fetched"] = now
        pulled.update({k: now for k in SOURCES if k not in ("mine", "ai")})
    save(db)
    report(1.0, "Done")
    log(f"[ideas] {len(picked)} idea(s) picked from {len(items)} item(s), {new} new - {len(db['ideas'])} in the database")
    return new


if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    if len(sys.argv) > 1 and sys.argv[1] == "fetch":
        fetch(only=sys.argv[2] if len(sys.argv) > 2 else None)
    else:
        print(json.dumps(fresh(), indent=1, ensure_ascii=False))
