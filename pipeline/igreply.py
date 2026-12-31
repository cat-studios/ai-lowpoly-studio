"""Comment keyword auto-reply on Instagram (2026-12-05, from a growth Reel the user sent: "Comment RIP and I'll send
you the system"). A video with a keyword (episode `cta {word, gift, message}`) ends by asking for it; everyone who
comments that word gets ONE private reply (a DM - Instagram allows one per comment, within 7 days) and a short public
reply under their comment.

How it runs: the server's `reply_loop` calls `run_once()` every `instagram.reply_every` minutes while
`instagram.autoreply` is on (Settings -> Posting -> 📸 Instagram). No webhook (that needs a public web address): it reads the
comments of your recent posts. Answered comments are remembered in assets/stats/replies.json, so nobody is answered
twice. The token is the same one Stats uses (Settings -> Posting -> 📸 Instagram): a Meta app of your own in development mode is
enough for your own account. An Instagram-login token (starts with "IG") talks to graph.instagram.com, a Facebook
page token to graph.facebook.com.

Gifts (what the DM gives): "text" (your message; with none a little secret about the
video, dm_secret.py), "facts" (the video's checked facts and where
they were checked), "wallpaper" (the cover picture, as a Zipline link), "gif" (the video as a GIF, a Zipline link).
CLI: python pipeline/igreply.py [run | check | words | forget <username>]
Records are forgotten after KEEP_DAYS (90) - the public privacy page (outside this repo) promises that.
"""
import hashlib
import http.client
import json
import os
import random
import re
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import settings as S  # noqa: E402

STORE = ROOT / "assets" / "stats" / "replies.json"
VERSION = "v27.0"
UA = {"User-Agent": "LowPolyStudio/1.0"}
DM_DAYS = 7                 # Instagram: a private reply within 7 days of the comment
POST_DAYS = 45              # posts older than this aren't read any more
MAX_PER_RUN = 40            # replies per run at most (the rest wait for the next run)
GAP = 1.2                   # seconds between replies
SECRET_TIME = 60            # seconds a run may spend on writing secrets: a video whose turn comes later waits for the next run
DM_BYTES = 1000             # Instagram's longest DM, in UTF-8 bytes (an emoji is 4)
DM_TRIES = 3           # a DM that failed is tried again on the next runs, this many times in all
PUBLIC = ["Sent! Check your DMs 📩", "Just sent it to you 🐾", "In your DMs now ✨", "Check your messages 💌",
          "Sent it over! 🐱"]
GIFTS = {"text": "your message, or a little secret", "facts": "the facts from the video, with sources",
         "wallpaper": "a phone wallpaper (the cover picture)", "gif": "the video as a GIF"}
GIFT_WORDS = {"facts": "the facts with sources", "wallpaper": "the wallpaper", "gif": "the GIF",
              "text": "a little secret"}         # ("I'll send you it!" - production 2026-12-06)
STOP = set("""the a an and or of to in on at for with is are was were be you your my me i we it this that what why how
when where who which do does did can could would should will if than then so just not no yes don doesn didn won isn
aren happens happen happened really actually every ever never still about into from there their they them our its
much many more most some any make makes made get gets got going goes went thing things stuff people
second seconds minute minutes hour hours day days week weeks month months year years time times""".split())
DETERMINERS = {"a", "an", "the", "your", "my", "our", "their", "his", "her", "its", "this", "that", "these", "those"}


class IgError(Exception):
    lost = False                # True: no clear answer came, so what was asked may have happened all the same (said)


NET = (OSError, http.client.HTTPException, ValueError)      # no connection, a timeout, a cut-off or unreadable answer


def said(cls, msg, exc):
    """The error to raise for a failed call, knowing whether its answer was lost. A no (4xx) and "couldn't send it"
    (URLError) are clear; a timeout, a cut connection or a server error after sending are not."""
    out = cls(msg)
    out.lost = exc.code >= 500 if isinstance(exc, urllib.error.HTTPError) else not isinstance(exc, urllib.error.URLError)
    return out


def no_answer(cls, who, exc):
    """`said` for NET errors (never the address: it can hold the token)."""
    what = "couldn't reach" if isinstance(exc, urllib.error.URLError) else "no clear answer from"
    return said(cls, f"{what} {who} ({getattr(exc, 'reason', None) or exc.__class__.__name__})", exc)


def cfg():
    return S.load_settings().get("instagram") or {}


def creds(c=None):
    c = c or cfg()
    return str(c.get("token") or "").strip(), str(c.get("user_id") or "").strip()


def dm_path(token, uid):
    """Whose messages endpoint sends a private reply: the Instagram account's own id
    (POST <host>/<IG id>/messages, Meta's private-replies docs, for both login kinds). "me" answered 400 "Object with ID
    'me' ... does not support this operation" in production 2026-12-05 with a Facebook-login ("EAA...") token."""
    return uid or "me"


def retry_failed(now=None):
    """🔁 Retry failed DMs: keyword comments whose DM failed (not the too-old ones) get their tries back, so the next
    check sends them again (their public reply isn't repeated). -> how many."""
    now = time.time() if now is None else now
    n = 0
    with _LOCK:
        db = load()
        for r in (db.get("replied") or {}).values():
            if not r.get("ok") and r.get("why") != "older than 7 days" and now - (r.get("at") or 0) < DM_DAYS * 86400:
                r["tries"] = 0
                r.pop("maybe", None)
                n += 1
        if n:
            save(db, now=now)
    return n


def graph(token):
    """Instagram-login tokens ("IG...") use graph.instagram.com, Facebook page tokens graph.facebook.com."""
    host = "graph.instagram.com" if token.startswith("IG") else "graph.facebook.com"
    return f"https://{host}/{VERSION}"


def _call(method, path, token, **params):
    q = urllib.parse.urlencode({**params, "access_token": token})
    url = f"{graph(token)}/{path}"
    data = None
    if method == "GET":
        url += "?" + q
    else:
        data = q.encode()
    req = urllib.request.Request(url, data=data, method=method, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", "replace")[:400].replace(token, "***")
        try:
            msg = json.loads(body).get("error", {}).get("message") or body
        except Exception:
            msg = body
        raise said(IgError, f"Instagram said no ({exc.code}): {msg}", exc) from None
    except NET as exc:
        raise no_answer(IgError, "Instagram", exc) from None


def _json_call(path, token, body):
    """POST with a JSON body (the messages endpoint wants recipient / message objects)."""
    req = urllib.request.Request(f"{graph(token)}/{path}?access_token={urllib.parse.quote(token)}",
                                 data=json.dumps(body).encode(), method="POST",
                                 headers={**UA, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as exc:
        txt = exc.read().decode("utf-8", "replace")[:400].replace(token, "***")
        try:
            msg = json.loads(txt).get("error", {}).get("message") or txt
        except Exception:
            msg = txt
        raise said(IgError, f"Instagram said no ({exc.code}): {msg}", exc) from None
    except NET as exc:
        raise no_answer(IgError, "Instagram", exc) from None


# ----------------------------------------------------------------------------- keywords
def norm_word(w):
    return re.sub(r"[^A-Z0-9]", "", str(w or "").upper())[:16]


def pick_word(title):
    """A keyword from the title, capitals: a thing it names (a word after a/the/your: "What is inside a volcano?" ->
    VOLCANO, "What happens if you don't wash your hair for a month?" -> HAIR, not HAPPENS), else its longest real
    word."""
    toks = re.findall(r"[A-Za-z]+", str(title or ""))
    cands = [(i, w) for i, w in enumerate(toks) if w.lower() not in STOP and len(w) >= 3]
    if not cands:
        return "CAT"

    def score(iw):
        i, w = iw
        noun = i > 0 and toks[i - 1].lower() in DETERMINERS
        return (noun, min(len(w), 10), -i)
    return norm_word(max(cands, key=score)[1])


def cta_of(ep):
    """The episode's keyword set-up {word, gift, message}, or None."""
    c = ep.get("cta") if isinstance(ep, dict) else None
    if not isinstance(c, dict) or not norm_word(c.get("word")):
        return None
    gift = c.get("gift") if c.get("gift") in GIFTS else "text"
    return {"word": norm_word(c["word"]), "gift": gift, "message": str(c.get("message") or "").strip()}


def auto_cta(title, c=None):
    """The keyword set-up for a video made without you (random, batch, auto-make): Settings instagram.cta_auto on ->
    {word from the title, the default gift, your default message}, but only `cta_chance` % of the time (the user,
    2026-12-06: "dont make every video have a keyword since tiktok and youtube dont support it" - the same video goes
    there too, where "Comment WORD" gets no answer); else None."""
    c = c if c is not None else cfg()
    if not c.get("cta_auto"):
        return None
    try:
        chance = max(0.0, min(100.0, float(c.get("cta_chance", 30))))
    except (TypeError, ValueError):
        chance = 30.0
    if random.random() * 100 >= chance:
        return None
    gift = c.get("cta_gift") if c.get("cta_gift") in GIFTS else "text"
    return {"word": pick_word(title), "gift": gift, "message": str(c.get("cta_message") or "").strip()}


def resolve_cta(asked, title):
    """A request's "cta": "auto" (the Settings default), a {word, gift, message} dict, or nothing."""
    if asked == "auto":
        return auto_cta(title)
    if isinstance(asked, dict):
        c = dict(asked)
        if not norm_word(c.get("word")):
            c["word"] = pick_word(title)
        return cta_of({"cta": c})
    return None


def cta_line(cta):
    """What she says / the caption says: 'Comment VOLCANO and I'll send you the wallpaper!'"""
    return f"Comment {cta['word']} and I'll send you {GIFT_WORDS.get(cta['gift'], 'it')}!"


NOKW = "_nokw"         # output/<key>_nokw.mp4 = the same video without the keyword line + "COMMENT WORD" end card


def keyword_shots(ep):
    """Indices of the shots of the script line that asks for the keyword ("Comment VOLCANO and I'll send you..."):
    the whole beat group of a line saying "comment" and the word. [] when there's no keyword or no such line."""
    c = cta_of(ep)
    if not c:
        return []
    shots = ep.get("shots") or []
    groups = {}
    for i, s in enumerate(shots):
        groups.setdefault(s.get("beat_group", f"_{i}"), []).append(i)
    out = []
    for idx in groups.values():
        text = " ".join(str(shots[i].get("line_src") or shots[i].get("line") or "") for i in idx)
        if re.search(r"\bcomment", text, re.I) and says_word(text, c["word"]):
            out += idx
    return sorted(out) if len(out) < len(shots) else []


def file_for(key, platform, out=None):
    """The mp4 to post: Instagram (whose comments the auto-reply answers) gets output/<key>.mp4; every other
    platform the copy without the keyword when the render made one (the user, 2026-12-07)."""
    out = Path(out) if out else ROOT / "output"
    if platform != "instagram" and "/" not in str(key):
        clean = out / f"{key}{NOKW}.mp4"
        if clean.exists():
            return clean
    return out / f"{key}.mp4"


def scrub_keyword(text, word):
    """Text for a platform without the auto-reply: sentences asking to comment the keyword are taken out."""
    text = str(text or "")
    if not word:
        return text
    parts = re.split(r"(?<=[.!?])\s+|\n", text)
    keep = [x for x in parts if not (re.search(r"\bcomment", x, re.I) and says_word(x, word))]
    return re.sub(r"[ \t]{2,}", " ", " ".join(k for k in keep if k.strip())).strip() if len(keep) != len(parts) else text


def says_word(text, word):
    """Does a comment say the keyword? Whole word, any case, emojis and punctuation around it are fine."""
    return bool(word) and word in re.findall(r"[A-Z0-9]+", str(text or "").upper())


# ----------------------------------------------------------------------------- the store
_LOCK = threading.RLock()    # read + change + save in one go (a run, `forget` and "retry" come from different threads)


def load():
    return S.read_json(STORE, {"replied": {}, "runs": []}, must=True)     # never "empty": everyone would be answered again


KEEP_DAYS = 90               # answered-comment records are forgotten after this (privacy policy: 90 days). Safe:
                             # posts older than POST_DAYS (45) aren't read, so an old comment is never seen again


def save(db, now=None):
    now = now or time.time()
    db["runs"] = db.get("runs", [])[-50:]
    db["replied"] = {cid: r for cid, r in (db.get("replied") or {}).items()
                     if now - float(r.get("at") or now) <= KEEP_DAYS * 86400}
    if db.get("done"):
        db["done"] = {h: at for h, at in db["done"].items() if now - at <= KEEP_DAYS * 86400}
    S.write_json(STORE, db)


def _mark(cid):
    """What stays of a forgotten person's comment: this one-way mark of its number, so it isn't answered again."""
    return hashlib.sha256(str(cid).encode()).hexdigest()[:24]


def _note(cid, rec, new=False, before=None):
    """Writes one comment's record at once, on top of what's on disk now. One that went meanwhile (`forget` during the
    run) stays away, and so does a `new` one that isn't `before` any more: another run took it while this one waited for
    the AI or a GIF. -> False then: nothing may be sent."""
    with _LOCK:
        db = load()
        now = db.setdefault("replied", {}).get(cid)
        if _mark(cid) in (db.get("done") or {}) or (now != before if new else now is None):
            return False
        db.setdefault("replied", {})[cid] = rec
        save(db)
        return True


def _run_done(summary):
    with _LOCK:
        db = load()
        db.setdefault("runs", []).append(summary)
        save(db)


def forget(username):
    """A person asked to be deleted (privacy policy): every record with their username goes, also during a run. Only a
    mark without a name stays (_mark), KEEP_DAYS at most. -> how many."""
    who = str(username or "").strip().lstrip("@").lower()
    if not who:
        return 0
    with _LOCK:
        db = load()
        gone = [cid for cid, r in (db.get("replied") or {}).items() if str(r.get("user") or "").lower() == who]
        for cid in gone:
            db.setdefault("done", {})[_mark(cid)] = float(db["replied"].pop(cid).get("at") or time.time())
        save(db)
    return len(gone)


# ----------------------------------------------------------------------------- videos with keywords
def _key(p):
    return re.sub(r"[^a-z0-9]+", "_", p.stem.lower()).strip("_")


def videos_with_cta():
    """{video key: (episode, cta)} for rendered videos that ask for a keyword."""
    out = {}
    for p in (ROOT / "episodes").glob("*.json"):
        try:
            e = json.loads(p.read_text(encoding="utf-8-sig"))
        except Exception:
            continue
        c = cta_of(e)
        key = _key(p)
        if c and (ROOT / "output" / f"{key}.mp4").exists():
            out[key] = (e, c)
    return out


def video_for(post, vids, linked):
    """Which keyword video an Instagram post is: linked by Stats (ig_id), else its caption asks for the keyword,
    else the title's words are in the caption (stats.match)."""
    if post["id"] in linked and linked[post["id"]] in vids:
        return linked[post["id"]]
    cap = str(post.get("caption") or "").upper()
    for key, (_e, c) in vids.items():
        if re.search(r"\bCOMMENT\W+" + re.escape(c["word"]) + r"\b", cap):
            return key
    import stats
    return stats.match(post, {k: e.get("title") or k for k, (e, _c) in vids.items()})


# ----------------------------------------------------------------------------- gifts
EP_LOCK = threading.RLock()  # one writer of an episode file at a time in this process (web/episode_edit.py takes it too)


def secret_message(key, ep, cta, log=print, dry=False):
    """The message of a "text" gift that has none: your Settings message, else the video's secret, written at its first
    comment and saved in the episode (and in `cta`, for the rest of the run), so everybody gets the same one."""
    if mine := str(cfg().get("cta_message") or "").strip():
        return mine
    if dry:
        return "(the video's secret: written at its first real comment)"
    import dm_secret
    cta["message"] = dm_secret.write(ep, key, log)
    try:
        cta["message"] = save_message(key, cta["message"])
    except (SystemExit, Exception) as exc:
        log(f"[reply] {key}: the secret couldn't be saved ({exc.__class__.__name__})")
    return cta["message"]


def save_message(key, text):
    """Puts the message into the video's episode file, unless it has one by now. -> the one that counts. The file keeps
    its time: the video on disk is still up to date (videos_web.timeline's `stale`). `ai` = not your own words: a new
    script may drop it (web/js/create.js ctaForget).
    shortcut: a render writing the same file in the same millisecond isn't locked out, as for its own saves."""
    for p in (ROOT / "episodes").glob("*.json"):
        if _key(p) == key:
            with EP_LOCK:
                for _ in range(5):
                    st, e = p.stat(), json.loads(p.read_text(encoding="utf-8-sig"))
                    now = cta_of(e)
                    if not now or now["message"] or now["gift"] != "text":
                        return now["message"] if now and now["message"] else text
                    e["cta"].update(message=text, ai=True)
                    if p.stat().st_mtime_ns != st.st_mtime_ns:
                        continue                                    # a render saved it just now: read again
                    S.write_json(p, e)
                    os.utime(p, ns=(st.st_atime_ns, st.st_mtime_ns))
                    break
    return text


def gift_text(key, ep, cta, log=print, dry=False):
    """The DM: your message, then the gift (a link or the facts). Never empty, never too long: the message is cut, not
    the link."""
    msg = cta["message"] or (secret_message(key, ep, cta, log, dry) if cta["gift"] == "text" else "")
    msg = msg.replace("{title}", str(ep.get("title") or key)).replace("{word}", str(cta.get("word") or ""))      # (as Settings says)
    parts, g = [], cta["gift"]
    try:
        if g == "facts":
            parts.append(facts_text(key, ep))
        elif g == "wallpaper":
            pic = ROOT / "output" / f"{key}_cover.jpg"
            if not pic.exists():
                raise IgError("this video has no cover picture")
            parts.append(f"Your wallpaper: {_link(pic, log)}")
        elif g == "gif":
            parts.append(f"Your GIF: {_link(make_gif(key, log), log)}")
    except (SystemExit, Exception) as exc:
        log(f"[reply] {key}: the {g} gift couldn't be made ({exc}) - sending the message only")
    gift = "".join(parts)
    text = "\n\n".join(p for p in (cut(msg, max(300, DM_BYTES - len(gift.encode()) - 2) if gift else DM_BYTES), gift) if p).strip()
    return cut(text, DM_BYTES) or f"Thanks for watching \"{ep.get('title') or key}\"! 🐾"


def cut(text, size):
    """The text in at most `size` UTF-8 bytes: whole words, never half an emoji."""
    if len(text.encode()) <= size:
        return text
    text = text.encode()[:size - 3].decode("utf-8", "ignore")
    return (re.sub(r"\s+\S*$", "", text) or text) + "\u2026"


def _where(c):
    """The page a claim was checked against, as a stranger may see it: Wikipedia's is a link, any other is only named by
    its site (a link you pasted can hold private codes)."""
    url = c.get("source") or ""
    if not url or re.fullmatch(r"https?://(?:[a-z-]+\.)*wikipedia\.org/\S*", url, re.I):
        return url
    import source
    return source.name({"url": url})


def facts_text(key, ep):
    import factcheck
    f = ROOT / "build" / key / "facts.json"
    try:
        res = json.loads(f.read_text(encoding="utf-8"))
    except Exception:
        raise IgError("the video's facts weren't checked")
    if res.get("key") and res["key"] != factcheck.script_key(factcheck.spoken_lines(ep), factcheck.given(ep)):
        raise IgError("the script or its source changed after the check")
    good = [c for c in res.get("claims") or [] if c.get("verdict") == "supported"]
    if not good:
        raise IgError("no checked facts")
    return "The facts from the video:\n" + "\n".join(
        f"• {c['claim']}" + (f" ({at})" if (at := _where(c)) else "") for c in good[:8])


def _link(path, log):
    import zipline
    if not zipline.configured():
        raise IgError("Zipline isn't set up (Settings -> Posting -> 🔗 Zipline)")
    return zipline.upload(path, log=log)


def make_gif(key, log):
    out = ROOT / "output" / "gifs" / f"{key}.gif"
    if out.exists():
        return out
    import subprocess
    out.parent.mkdir(parents=True, exist_ok=True)
    r = subprocess.run([sys.executable, str(Path(__file__).with_name("gif.py")), str(ROOT / "output" / f"{key}.mp4"),
                        str(out)], capture_output=True, text=True, timeout=600)
    if r.returncode or not out.exists():
        raise IgError("the GIF couldn't be made")
    log(f"[reply] made {out.name}")
    return out


# ----------------------------------------------------------------------------- one run
def _paged(token, path, max_pages=5, **params):
    out, after = [], None
    for _ in range(max_pages):
        d = _call("GET", path, token, **params, **({"after": after} if after else {}))
        out += d.get("data") or []
        after = ((d.get("paging") or {}).get("cursors") or {}).get("after")
        if not after or not (d.get("paging") or {}).get("next"):
            break
    return out


REPLY_FIELDS = "replies{id,text,timestamp,username,from}"


def with_replies(comments):
    """Top-level comments + the replies under them (someone answering "MONEY" under your first comment)."""
    out = []
    for cm in comments:
        out.append(cm)
        out += [r for r in ((cm.get("replies") or {}).get("data") or []) if isinstance(r, dict)]
    return out


def unseen_count(post, comments):
    """How many comments Instagram counts on the post that its API didn't give us."""
    try:
        return max(0, int(post.get("comments_count") or 0) - len(comments))
    except (TypeError, ValueError):
        return 0


def _ts(s):
    try:
        import calendar
        return float(calendar.timegm(time.strptime(str(s)[:19], "%Y-%m-%dT%H:%M:%S")))   # Instagram's times are UTC
    except Exception:
        return 0.0


def run_once(log=print, dry=False, now=None, ai=True):
    """Read the comments of recent posts and answer the keyword ones. Returns a summary dict (also stored). Every DM and
    every public reply is written down BEFORE it's sent: a lost answer or a killed run counts as "maybe sent" and is
    never sent again by itself (🔁 Retry failed DMs does, without a second public reply). No names in logs or errors.
    ai=False (you're playing): a comment whose secret isn't written yet waits for a later run."""
    c = cfg()
    token, uid = creds(c)
    summary = {"at": time.time(), "posts": 0, "comments": 0, "replied": 0, "errors": [], "unseen": 0}
    if not token or not uid:
        summary["errors"].append("no Instagram token / account id (Settings -> Posting -> 📸 Instagram)")
        return summary
    now = now or time.time()
    vids = videos_with_cta()
    load()                                       # a damaged list stops the run here, before anything is sent
    if not vids:
        summary["note"] = "no rendered video asks for a keyword yet"
        _run_done(summary)
        return summary
    import stats
    linked = {v.get("ig_id"): k for k, v in stats.load().get("videos", {}).items() if v.get("ig_id")}
    me = str(c.get("username") or "").lower()
    public_on = c.get("public_reply", True)
    sent, wrote = 0, 0.0 if ai else SECRET_TIME
    try:
        posts = _call("GET", f"{uid}/media", token, fields="id,caption,timestamp,permalink,username,comments_count",
                      limit=40)
        posts = posts.get("data") or []
    except IgError as exc:
        summary["errors"].append(str(exc))
        _run_done(summary)
        return summary
    for post in posts:
        if now - _ts(post.get("timestamp")) > POST_DAYS * 86400:
            continue
        key = video_for(post, vids, linked)
        if not key:
            continue
        ep, cta = vids[key]
        me = me or str(post.get("username") or "").lower()
        summary["posts"] += 1
        try:
            comments = with_replies(_paged(token, f"{post['id']}/comments",
                                           fields="id,text,timestamp,username,from," + REPLY_FIELDS, limit=50))
        except IgError as exc:
            summary["errors"].append(f"{key}: {exc}")
            continue
        unseen = unseen_count(post, comments)
        if unseen:                       # production 2026-12-07: a MONEY comment counted (comments_count 2) but never
            summary["unseen"] += unseen  # handed to apps - Meta leaves out restricted accounts' comments (and others)
            log(f"[reply] {key}: Instagram counts {post.get('comments_count')} comment(s) but shows the studio "
                f"{len(comments)} - {unseen} are hidden from apps")
        for cm in comments:
            summary["comments"] += 1
            cid = cm.get("id")
            who = str(cm.get("username") or (cm.get("from") or {}).get("username") or "").lower()
            if not cid or (me and who == me) or not says_word(cm.get("text"), cta["word"]):
                continue
            db = load()
            before = (db.get("replied") or {}).get(cid)
            if _mark(cid) in (db.get("done") or {}) or before and (
                    before.get("ok") or before.get("maybe") or before.get("why") == "older than 7 days"
                    or before.get("tries", 1) >= DM_TRIES):
                continue                                    # answered (or given up, or forgotten): never twice
            if now - _ts(cm.get("timestamp")) > DM_DAYS * 86400:
                if not dry:
                    _note(cid, {"at": now, "video": key, "user": who, "ok": False, "why": "older than 7 days"}, new=True, before=before)
                continue
            if sent >= MAX_PER_RUN:
                break
            if cta["gift"] == "text" and not cta["message"] and wrote >= SECRET_TIME:
                log(f"[reply] {key}: its secret is written in a later run")       # (a slow AI: nobody else waits for it)
                break
            t0 = time.monotonic()
            msg = gift_text(key, ep, cta, log, dry)
            wrote += time.monotonic() - t0
            rec = {"at": now, "video": key, "user": who, "word": cta["word"],
                   "tries": before.get("tries", 1) + 1 if before else 1}
            if before and before.get("public"):
                rec["public"] = True                        # a retried DM: the public reply is already there
            if dry:
                log(f"[reply] would answer a comment on {key}: {msg[:80]!r}")
                continue
            rec.update(ok=False, dm=False, maybe=True, why="no clear answer - it may have been sent")
            if not _note(cid, rec, new=True, before=before):
                continue                                    # forgotten, or answered by another run, while its gift was made
            try:
                _json_call(f"{dm_path(token, uid)}/messages", token,
                           {"recipient": {"comment_id": cid}, "message": {"text": msg}})
                rec.update(ok=True, dm=True, maybe=False, why="")
            except IgError as exc:
                rec.update(maybe=exc.lost, why=str(exc))
                summary["errors"].append(f"a DM for {key}: {exc}")
            if public_on and not rec.get("public"):
                rec["public"] = True                        # (written down first, as the DM)
                _note(cid, rec)
                try:
                    _call("POST", f"{cid}/replies", token, message=random.choice(PUBLIC))
                except IgError as exc:
                    rec["public"] = exc.lost
                    summary["errors"].append(f"a public reply on {key}: {exc}")
            _note(cid, rec)
            sent += 1
            summary["replied"] += 1
            log(f"[reply] a comment on {key} said {cta['word']}: "
                + ("DM sent" if rec["dm"] else "DM maybe sent" if rec["maybe"] else "DM failed")
                + (", public reply" if rec.get("public") else ""))
            time.sleep(GAP)
    summary["errors"] = summary["errors"][:10]
    if not dry:
        _run_done(summary)
    return summary


def counts():
    """Per video: how many people commented the keyword and got their DM (for Stats / the Videos page)."""
    out = {}
    for r in load().get("replied", {}).values():
        v = out.setdefault(r.get("video") or "?", {"asked": 0, "sent": 0})
        v["asked"] += 1
        v["sent"] += bool(r.get("dm"))
    return out


# ----------------------------------------------------------------------------- keeping the token alive
# (Facebook-login tokens: see fb_token_info below.) A token from the App Dashboard lasts 60 days. An Instagram-login token ("IG...") can be renewed for another 60 days
# once it is 24 hours old and not yet expired (GET graph.instagram.com/refresh_access_token); one that ran out has to
# be made again by hand. The studio renews it every RENEW_DAYS while it runs (autoreply_web.loop).
TOKEN_STATE = ROOT / "assets" / "stats" / "token.json"
RENEW_DAYS = 7
RETRY_HOURS = 6                     # after a failed try
LIFE_DAYS = 60


def _fp(token):
    import hashlib
    return hashlib.sha1(token.encode()).hexdigest()[:12]


def token_state(token=None, now=None):
    """{fp, since (when we first saw / last renewed it), expires (estimate), last_try, error, renewed}. A token that
    differs from the remembered one (pasted again in Settings) starts a fresh state: counted from now."""
    now = now or time.time()
    token = creds()[0] if token is None else token
    try:
        st = json.loads(TOKEN_STATE.read_text(encoding="utf-8"))
    except Exception:
        st = {}
    if not token:
        return {}
    if st.get("fp") != _fp(token):
        st = {"fp": _fp(token), "since": now, "expires": now + LIFE_DAYS * 86400, "renewed": 0}
        S.write_json(TOKEN_STATE, st)
    return st


def _store_token(token):
    """Only instagram.token changes in config/settings.json (the rest of the user's file stays as it is)."""
    raw = {}
    if S.SETTINGS_FILE.exists():
        raw = json.loads(S.SETTINGS_FILE.read_text(encoding="utf-8-sig"))
    raw.setdefault("instagram", {})["token"] = token
    S.write_json(S.SETTINGS_FILE, raw)


# Facebook-login tokens ("EAA...", the user's production token, 2026-12-05): Meta tells their real expiry only to the
# app (debug_token with the app id + app secret, Settings -> Posting -> 📸 Instagram), and a long-lived one is swapped for a fresh
# long-lived one with fb_exchange_token. Facebook Login for Business tokens can be "never expires" (expires_at 0).
FB_INFO_HOURS = 24                   # ask Meta for the real expiry this often
FB_RENEW_LEFT = 45                   # swap the token once it has fewer days left than this (it lasts ~60)
WARN_DAYS = 10                       # Settings / status warn when it runs out within this many days


def fb_app(c=None):
    c = c or cfg()
    return str(c.get("app_id") or "").strip(), str(c.get("app_secret") or "").strip()


def _fb_get(path, params, hide=()):
    url = f"https://graph.facebook.com/{VERSION}/{path}?" + urllib.parse.urlencode(params)
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", "replace")[:300]
        for h in hide:
            body = body.replace(h, "***") if h else body
        try:
            body = json.loads(body).get("error", {}).get("message") or body
        except Exception:
            pass
        raise IgError(f"Meta said no ({exc.code}): {body}") from None


def fb_token_info(token, app=None):
    """Meta's own word on a Facebook-login token: {valid, expires (unix, 0 = never), data_expires, scopes}."""
    aid, sec = app or fb_app()
    if not (aid and sec):
        raise IgError("add your Meta app id and app secret (Settings -> Posting -> 📸 Instagram) so the studio can see when the "
                      "token runs out and renew it")
    d = _fb_get("debug_token", {"input_token": token, "access_token": f"{aid}|{sec}"}, hide=(token, sec)).get("data") or {}
    return {"valid": bool(d.get("is_valid")), "expires": float(d.get("expires_at") or 0),
            "data_expires": float(d.get("data_access_expires_at") or 0), "scopes": d.get("scopes") or [],
            "type": d.get("type") or ""}


def _fb_refresh_info(st, token, now, force=False):
    """Keep the state's real expiry fresh (once a day). Never raises: a failure lands in st["info_error"]."""
    if not force and now - float(st.get("info_at") or 0) < FB_INFO_HOURS * 3600:
        return st
    try:
        info = fb_token_info(token)
        st.update(expires=info["expires"], data_expires=info["data_expires"], never=info["expires"] == 0,
                  valid=info["valid"], info_at=now, real=True)
        st.pop("info_error", None)
    except Exception as exc:
        st.update(info_error=str(exc)[:300], info_at=now)
    return st


def renew_due(st, token, now=None):
    now = now or time.time()
    if not st or not token:
        return False
    if now - float(st.get("last_try") or 0) < RETRY_HOURS * 3600 and st.get("error"):
        return False
    if token.startswith("IG"):
        return now - float(st.get("since") or now) >= RENEW_DAYS * 86400
    if not st.get("real") or st.get("never") or not all(fb_app()):
        return False                          # unknown expiry (no app secret) or a token that never runs out
    return float(st.get("expires") or 0) - now < FB_RENEW_LEFT * 86400


def _renew_fb(token, st, now, log):
    aid, sec = fb_app()
    if not (aid and sec):
        raise IgError("add your Meta app id and app secret (Settings -> Posting -> 📸 Instagram) to renew a Facebook-login token")
    d = _fb_get("oauth/access_token", {"grant_type": "fb_exchange_token", "client_id": aid, "client_secret": sec,
                                        "fb_exchange_token": token}, hide=(token, sec))
    new = str(d.get("access_token") or "")
    if not new:
        raise IgError("no token in Meta's answer")
    old_expires = float(st.get("expires") or 0)
    info = fb_token_info(new)
    if not info["valid"]:
        raise IgError("Meta's new token isn't valid - keep the old one and make a new token in Meta")
    if new != token:
        _store_token(new)
    st = {"fp": _fp(new), "since": now, "renewed": now, "expires": info["expires"], "never": info["expires"] == 0,
          "data_expires": info["data_expires"], "valid": True, "info_at": now, "real": True}
    if info["expires"] and old_expires and info["expires"] <= old_expires + 86400:
        st["error"] = ("Meta didn't give it more time (still runs out " +
                       time.strftime("%Y-%m-%d", time.localtime(info["expires"])) +
                       ") - make a new token in Meta before then")
    else:
        log("[instagram] token renewed - " + ("never runs out" if not info["expires"] else "good until " +
                                              time.strftime("%Y-%m-%d", time.localtime(info["expires"]))))
    return st


def renew_token(force=False, log=print, now=None):
    """Renew the token when it's due (or `force`): Instagram-login tokens by refresh_access_token, Facebook-login ones
    by fb_exchange_token with the app secret. Returns the state (with `error` on a failure)."""
    now = now or time.time()
    token = creds()[0]
    st = token_state(token, now)
    if not token:
        return st
    if not token.startswith("IG"):
        old = dict(st)
        st = _fb_refresh_info(st, token, now, force=force)
        if st != old:
            S.write_json(TOKEN_STATE, st)
    if not (force or renew_due(st, token, now)):
        return st
    st["last_try"] = now
    st.pop("error", None)
    try:
        if token.startswith("IG"):
            url = ("https://graph.instagram.com/refresh_access_token?" +
                   urllib.parse.urlencode({"grant_type": "ig_refresh_token", "access_token": token}))
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                d = json.load(r)
            new = str(d.get("access_token") or "")
            if not new:
                raise IgError(f"no token in Instagram's answer: {str(d)[:200]}")
            _store_token(new)
            st = {"fp": _fp(new), "since": now, "renewed": now,
                  "expires": now + float(d.get("expires_in") or LIFE_DAYS * 86400)}
            log("[instagram] token renewed - good until " + time.strftime("%Y-%m-%d", time.localtime(st["expires"])))
        else:
            st = _renew_fb(token, st, now, log)
            st["last_try"] = now
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", "replace")[:300].replace(token, "***")
        st["error"] = f"Instagram said no ({exc.code}): {body}"
    except Exception as exc:
        st["error"] = f"{exc.__class__.__name__}: {str(exc)[:200].replace(token, '***')}"
    if st.get("error"):
        log(f"[instagram] token not renewed: {st['error']}")
    S.write_json(TOKEN_STATE, st)
    return st


def token_warning(st=None, now=None):
    """A line for Settings / the status dot when the token is close to running out or can't be renewed, else ""."""
    now = now or time.time()
    token = creds()[0]
    if not token:
        return ""
    st = st if st is not None else token_state(token, now)
    if st.get("never"):
        return ""
    left = (float(st.get("expires") or 0) - now) / 86400
    if st.get("valid") is False or left <= 0:
        return "The Instagram token has run out - make a new one in Meta and paste it in Settings -> Posting -> 📸 Instagram."
    if left < WARN_DAYS:
        return (f"The Instagram token runs out in {max(1, int(left))} day(s)" +
                ("" if token.startswith("IG") or all(fb_app()) else " - add your Meta app id + secret so the studio "
                 "can renew it, or make a new one in Meta") + ".")
    return ""


def check():
    """Is the token good? -> {ok, user, error}."""
    token, uid = creds()
    if not token or not uid:
        return {"ok": False, "error": "Add your Instagram token and account id first."}
    try:
        me = _call("GET", uid, token, fields="username")
        st = token_state(token)
        if not token.startswith("IG"):
            st = _fb_refresh_info(st, token, time.time())
            S.write_json(TOKEN_STATE, st)
        return {"ok": True, "user": me.get("username") or uid, "expires": st.get("expires"), "real": bool(st.get("real")),
                "never": bool(st.get("never")), "data_expires": st.get("data_expires"),
                "renewed": st.get("renewed"), "renewable": token.startswith("IG") or all(fb_app()),
                "kind": "instagram" if token.startswith("IG") else "facebook",
                "error": st.get("error") or st.get("info_error"), "warning": token_warning(st)}
    except IgError as exc:
        return {"ok": False, "error": str(exc)}


if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else "run"
    if arg == "check":
        print(check())
    elif arg == "forget":                     # igreply.py forget <instagram username>
        print(f"{forget(sys.argv[2] if len(sys.argv) > 2 else '')} record(s) deleted")
    elif arg == "words":
        for k, (e, c) in videos_with_cta().items():
            print(f"{c['word']:12} {c['gift']:9} {k}")
    else:
        print(run_once(dry="--dry" in sys.argv))
