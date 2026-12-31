"""📅 The post calendar: posts waiting for their time, for every place the studio posts to itself.

Instagram (igpost.py), the Facebook Page (fbpost.py) and YouTube (ytpost.py, both since 2026-12-06); another platform joins by adding an entry to PLATFORMS with the script that posts
one video (`<script> <video key> --spec <json file>`, exit code 0 = posted). Postiz keeps its own calendar for the
platforms it posts to (drafts only, see postiz.py).

Store `output/schedule.json` = {"items": [...]}; an item = {id, video, platform, at (unix time), spec, status, made,
job?, posted_at?, error?, permalink?}. status: waiting -> posting -> posted | failed; cancelled (kept, shown greyed);
missed = its time passed while the studio was off for more than LATE_HOURS (you pick a new time).
web/schedule_web.py runs `tick()` every 30 s from a server thread and starts the posting jobs.
"""
import datetime
import json
import re
import sys
import threading
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PIPE = ROOT / "pipeline"
STORE = ROOT / "output" / "schedule.json"
SPECS = ROOT / "build" / "schedule"
sys.path.insert(0, str(PIPE))
import settings as S  # noqa: E402

PLATFORMS = {
    "instagram": {"label": "Instagram", "icon": "📸", "script": "igpost.py", "kind": "instagram",
                  "store": "instagram.json"},
    "facebook": {"label": "Facebook", "icon": "📘", "script": "fbpost.py", "kind": "facebook",
                 "store": "facebook.json"},
    "youtube": {"label": "YouTube", "icon": "▶", "script": "ytpost.py", "kind": "youtube", "store": "youtube.json"},
    "tiktok": {"label": "TikTok", "icon": "🎵", "script": "ttpost.py", "kind": "tiktok", "store": "tiktok.json"},
}
LATE_HOURS = 12          # a post whose time passed while the studio was off still goes out up to this late
SLOT_GAP = 30 * 60       # two posts on one platform are never closer than this (seconds) when the slot is picked
LEAD = 10 * 60           # the next slot is at least this far ahead
DAY_NAMES = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
STATUSES = ("waiting", "posting", "posted", "failed", "cancelled", "missed")
_LOCK = threading.RLock()


def cfg():
    c = S.load_settings().get("schedule") or {}
    times = []
    raw = c.get("times") or ["12:00", "18:00"]
    if isinstance(raw, str):
        raw = raw.replace(",", " ").split()
    for t in raw:
        try:
            h, m = (int(x) for x in str(t).strip().split(":"))
            if 0 <= h < 24 and 0 <= m < 60:
                times.append((h, m))
        except ValueError:
            continue
    days = []
    raw = c.get("days")
    if isinstance(raw, str):
        raw = raw.replace(",", " ").split()
    for d in raw if raw is not None else range(7):
        w = str(d).strip().lower()[:3]
        if w.isdigit() and 0 <= int(w) < 7:
            days.append(int(w))
        elif w in DAY_NAMES:
            days.append(DAY_NAMES.index(w))
    return {"times": sorted(set(times)) or [(18, 0)], "days": sorted(set(days)) or list(range(7))}


def load():
    return S.read_json(STORE, {"items": []}, must=True)


def save(db):
    STORE.parent.mkdir(parents=True, exist_ok=True)
    S.write_json(STORE, db)


def items(platform=None, video=None, active_only=False):
    out = [i for i in load()["items"] if (not platform or i.get("platform") == platform)
           and (not video or i.get("video") == video)
           and (not active_only or i.get("status") in ("waiting", "posting"))]
    return sorted(out, key=lambda i: i.get("at") or 0)


def next_slot(platform="instagram", now=None, db=None):
    """The next free time slot (`platform` can be several: free for all of them) (Settings -> Posting -> 📅 Times & hashtags: times of day + weekdays, local time), like Postiz's."""
    now = time.time() if now is None else now
    c, wanted = cfg(), {platform} if isinstance(platform, str) else set(platform)
    taken = [i["at"] for i in (db or load())["items"]
             if i.get("platform") in wanted and i.get("status") in ("waiting", "posting")]
    day = datetime.datetime.fromtimestamp(now).date()
    for k in range(120):
        d = day + datetime.timedelta(days=k)
        if d.weekday() not in c["days"]:
            continue
        for h, m in c["times"]:
            at = datetime.datetime(d.year, d.month, d.day, h, m).timestamp()
            if at >= now + LEAD and all(abs(at - t) >= SLOT_GAP for t in taken):
                return at
    return now + 86400


def _find(db, iid):
    for i in db["items"]:
        if i.get("id") == iid:
            return i
    raise ValueError("no such scheduled post")


def no_second_direct(video):
    """One direct TikTok post of a video at a time: a double click, or one forgotten here, would post it publicly twice."""
    if any(i["spec"].get("direct") for i in items("tiktok", video, active_only=True)):
        raise ValueError("a direct post of this video is already on the 📅 Calendar - delete it there first")


def add(video, platform, at, spec):
    if platform not in PLATFORMS:
        raise ValueError(f"the studio can't post to {platform}")
    if not (ROOT / "output" / f"{video}.mp4").exists() or "/" in video or "\\" in video:
        raise ValueError("no such video")
    if platform == "tiktok":
        import ttpost
        spec = ttpost.approved(video, spec or {})           # a direct post only with the user's choices and consent
    with _LOCK:
        if platform == "tiktok" and spec.get("direct"):
            no_second_direct(video)
        db = load()
        at = float(at) if at else next_slot(platform, db=db)
        if at < time.time() - 60:
            raise ValueError("that time has already passed")
        item = {"id": uuid.uuid4().hex[:10], "video": video, "platform": platform, "at": at,
                "spec": dict(spec or {}), "status": "waiting", "made": time.time()}
        db["items"].append(item)
        save(db)
    return item


def sending(video, platform, spec, job, at):
    """A post from its own Post box is on its way: on the calendar like any other, so one that fails is said, with its text and Try again."""
    with _LOCK:
        db = load()
        db["items"].append({"id": uuid.uuid4().hex[:10], "video": video, "platform": platform, "at": at, "spec": dict(spec), "status": "posting", "made": at, "job": str(job)})
        save(db)


def move(iid, at):
    with _LOCK:
        db = load()
        i = _find(db, iid)
        if i["status"] not in ("waiting", "missed", "failed", "cancelled"):
            raise ValueError(f"it is {i['status']} - it can't move now")
        if float(at) < time.time() - 60:
            raise ValueError("that time has already passed")
        i.update(at=float(at), status="waiting", asked=time.time())
        i.pop("error", None)
        save(db)
    return i


def update(iid, spec):
    with _LOCK:
        db = load()
        i = _find(db, iid)
        if i["status"] == "posting":
            raise ValueError("it is being posted right now")
        if i["platform"] == "tiktok" and spec:
            import ttpost
            spec = ttpost.edited(i["spec"], spec)
        i["spec"].update({k: v for k, v in (spec or {}).items()})
        save(db)
    return i


def cancel(iid):
    with _LOCK:
        db = load()
        i = _find(db, iid)
        if i["status"] in ("posting", "posted"):
            raise ValueError(f"it is already {i['status']}")
        i["status"] = "cancelled"
        save(db)
    return i


KEEP_DELETED = 100


def delete(iid):
    """Takes a scheduled post off the calendar altogether (cancel keeps it greyed). Not while it's being posted; a
    posted one only leaves the calendar - the post itself stays on the platform. The item is kept in the file's
    "deleted" list (newest KEEP_DELETED), never lost for good."""
    with _LOCK:
        db = load()
        i = _find(db, iid)
        if i["status"] == "posting":
            raise ValueError("it is being posted right now - wait until it's done")
        db["items"] = [x for x in db["items"] if x is not i]
        db["deleted"] = ((db.get("deleted") if isinstance(db.get("deleted"), list) else [])
                         + [dict(i, deleted_at=time.time())])[-KEEP_DELETED:]
        save(db)
    return i


def taken_off(video, platform):
    """You took this video's post there off the calendar: nothing automatic puts it back."""
    gone = load().get("deleted")
    return any(x.get("video") == video and x.get("platform") == platform for x in (gone if isinstance(gone, list) else []))


def deleted(iid, db=None):
    """The post as it was when it was deleted, the newest; None = not kept."""
    gone = (db or load()).get("deleted")
    return next((x for x in reversed(gone if isinstance(gone, list) else []) if x.get("id") == iid), None)


def put_back(iid, now=None):
    """↩ Undo of delete(). A post whose time has passed meanwhile never goes out by itself: it comes back as missed. Nor does
    one the studio posted there since."""
    now = time.time() if now is None else now
    with _LOCK:
        db = load()
        old = deleted(iid, db)
        if not old or any(x.get("id") == iid for x in db["items"]):
            raise ValueError("this post can't be put back any more")
        i = {k: v for k, v in old.items() if k != "deleted_at"}
        if i["status"] == "waiting":
            if any(x.get("video") == i["video"] and x.get("platform") == i["platform"] and x.get("status") in ("waiting", "posting")
                   for x in db["items"]):
                raise ValueError("another post of this video is waiting there now, so this one stays deleted")
            if (_posted_record(i).get("at") or 0) > old["deleted_at"]:
                i.update(status="missed", error="this video was posted there after you deleted this - look before you post it again")
            elif (i.get("at") or 0) <= now:
                i.update(status="missed", error="its time passed while it was deleted - pick a new time")
        db["items"].append(i)
        db["deleted"] = [x for x in db["deleted"] if x is not old]
        save(db)
    return i


def command(item):
    """The posting job's command (its spec written to build/schedule/<id>.json)."""
    p = PLATFORMS[item["platform"]]
    SPECS.mkdir(parents=True, exist_ok=True)
    f = SPECS / f"{item['id']}.json"
    f.write_text(json.dumps(item.get("spec") or {}), encoding="utf-8")
    return [sys.executable, "-u", str(PIPE / p["script"]), item["video"], "--spec", str(f)]


def maybe(platform):
    """Why a post whose answer got lost (igpost.publish) isn't sent again by itself."""
    return (f"maybe posted: {PLATFORMS.get(platform, {}).get('label', 'it')} gave no clear answer, so it may already be "
            "there - look before you post it again")


def _since(item, rec):
    """This record is newer than your asking for the post (not than its time: by hand at 15:00, planned for 18:00)."""
    return bool(rec) and (rec.get("at") or 0) > (item.get("asked") or item.get("made") or 0)


def _lost(item, rec):
    """A post of this video with no clear answer, made after you asked for this one."""
    return bool(rec.get("maybe")) and _since(item, rec)


def why_not(iid, now=False):
    """Why this post mustn't go out again ("" = it may): it may be there already, or (`now`) it was posted there since."""
    i = _find(load(), iid)
    rec, name = _posted_record(i), PLATFORMS[i["platform"]]["label"]
    if seen(i, rec)["look"]:
        return f"It may already be on {name}. Look there first, then say here if it's there."
    if now and _since(i, rec) and not rec.get("maybe"):
        return f"This video was posted on {name} meanwhile. To post it once more, use Post on the Videos page."
    return ""


def answer(video, platform, there, at=None):
    """You looked: a post without a clear answer is there, or isn't. The studio's own list and the calendar's items say so from now on.
    `at` = the "maybe" the page showed (seen: maybe_at): an old page can't answer for a newer try. It's there = one that still waits
    and was asked for before it is posted too; it isn't there = that one still goes out at its time (-> when, else None)."""
    import igpost
    with _LOCK:
        rec = _newest(posted_records(platform), video)
        db = load()
        both = [i for i in db["items"] if i.get("video") == video and i.get("platform") == platform]
        mine = [i for i in both if i.get("status") in ("failed", "missed") and seen(i, rec)["look"]]
        if (rec.get("at") if rec.get("maybe") else None) != at:
            raise ValueError("Something changed since this page was drawn. Look once more.")
        if not mine and not rec.get("maybe"):
            raise ValueError("this one has its answer already")
        when = rec["at"] if rec.get("maybe") else max(i["at"] for i in mine)
        waiting = [i for i in both if i.get("status") == "waiting" and (i.get("asked") or i.get("made") or 0) < when]
        if there:
            mine += waiting
        if rec.get("maybe"):
            igpost.keep(ROOT / "output" / PLATFORMS[platform]["store"], video, {k: v for k, v in rec.items() if k != "maybe"}, gone=not there)
        for i in mine:
            i.pop("error", None)
            if there:
                i.update(status="posted", posted_at=rec.get("at") or i["at"], **({"permalink": rec["permalink"]} if rec.get("permalink") else {}))
            else:
                i.update(status="failed", error="you looked, and it isn't there")
        if mine:
            save(db)
        return None if there or not waiting else min(i["at"] for i in waiting)


def _there(item, rec):
    """A clear yes on record since this post's time: it's posted, however its job ended (stopped while it waited for the link)."""
    return bool(rec) and not rec.get("maybe") and (rec.get("at") or 0) >= item["at"]


def _ended(i, job_state, now):
    """A posting one takes its job's outcome -> did it end?"""
    state = job_state(i.get("job"))
    if state is None:
        return False
    rec = _posted_record(i)
    if state == "done" or _there(i, rec):
        i.update(status="posted", posted_at=now)
        if rec.get("permalink"):
            i["permalink"] = rec["permalink"]
    else:
        i.update(status="failed", error=maybe(i["platform"]) if _lost(i, rec) else
                 "the posting job failed - its log is in the job panel" if state == "failed" else f"the studio restarted while it was posting - check "
                                           f"{PLATFORMS.get(i['platform'], {}).get('label', 'it')} "
                                           "before posting it again")
    return True


def settle(job_state):
    """What ended since the last tick, for a page that is drawn right now."""
    with _LOCK:
        db = load()
        if [i for i in db["items"] if i.get("status") == "posting" and _ended(i, job_state, time.time())]:
            save(db)


def tick(start_job, job_state, now=None, log=print):
    """One round of the calendar: posts whose time came start a job (`start_job(item) -> job id`); posting ones
    take their job's outcome (`job_state(job id) -> "done" | "failed" | None` (still running) | "gone"). "Posting" is
    saved before its job starts: what can't be written down isn't posted, and a crash in between ends as "gone"."""
    now = time.time() if now is None else now
    with _LOCK:
        db = load()
        changed = False
        for i in db["items"]:
            st = i.get("status")
            if st == "posting":
                changed = _ended(i, job_state, now) or changed
            elif st == "waiting" and (i.get("at") or 0) <= now:
                if now - i["at"] > LATE_HOURS * 3600:
                    i.update(status="missed", error="its time passed while the studio was off - pick a new time")
                    changed = True
                    continue
                try:
                    rec = (posted_records(i["platform"]).get(i["video"]) or [{}])[-1]
                    if _lost(i, rec):
                        raise ValueError(maybe(i["platform"]))        # (you asking for it after that still posts it)
                    if _since(i, rec):              # by hand, or an older try of it that went through after all
                        i.update(status="missed", error="this video was posted there after you planned this - look before you post it again")
                        changed = True
                        continue
                except Exception as exc:
                    i.update(status="failed", error=str(exc))
                    changed = True
                    continue
                i.update(status="posting", job="")
                save(db)
                try:
                    i["job"] = start_job(i)
                    log(f"[schedule] {i['platform']}: posting {i['video']} (job {i['job']})")
                except Exception as exc:
                    i.update(status="failed", error=f"couldn't start posting ({exc})")
                changed = True
        if changed:
            save(db)
    return db


def posted_records(platform):
    """The studio's own posts on that platform: {video: [{at, permalink, ...}]} (output/<store>)."""
    store = (PLATFORMS.get(platform) or {}).get("store")
    return S.read_json(ROOT / "output" / store, {}, must=True) if store else {}


def _posted_record(item):
    try:
        recs = posted_records(item["platform"]).get(item["video"]) or []
    except (OSError, ValueError):
        return {}
    return recs[-1] if isinstance(recs, list) and recs else {}


SHOWN = 30 * 86400           # a post that didn't go out is said first on the Calendar for this long; later it's only in its month


def look_first(item):
    """It may be there already, or was posted there meanwhile: posting it again could make two."""
    return bool(re.search(r"^maybe posted|restarted while it was posting|was posted there after", item.get("error") or ""))


def seen(item, rec):
    """The post with "look": also when the video was posted there by hand after it, without a clear answer (`rec` = its newest post there)."""
    lost = _lost(item, rec) and item.get("status") != "posted"
    said = {"error": maybe(item["platform"])} if lost and item["status"] in ("failed", "missed") else {}
    return {**item, **said, "look": look_first(item) or lost, "maybe_at": rec.get("at") if rec.get("maybe") else None}


def _newest(records, video):
    recs = records.get(video)
    return recs[-1] if isinstance(recs, list) and recs else {}


def of_video(video):
    """Its posts on the calendar as the pages show them: with "look"."""
    return [seen(i, _posted_record(i)) for i in items(video=video)]


def upcoming():
    recs = {}
    for i in items(active_only=True):
        if i["platform"] not in recs:
            try:
                recs[i["platform"]] = posted_records(i["platform"])
            except (OSError, ValueError):
                recs[i["platform"]] = {}
        yield seen(i, _newest(recs[i["platform"]], i["video"]))


def wrong(now=None, busy=()):
    """What didn't go out, the newest first, each with "look" (seen): failed and missed posts, and the studio's own posts without a
    clear answer. Not what was posted there since, not what waits there again, and not what a job is posting (`busy`:
    {(video, platform)}; igpost.publish writes "maybe" down first)."""
    now = time.time() if now is None else now
    db, out = load()["items"], []
    again = {(i["video"], i.get("platform")) for i in db if i.get("status") in ("waiting", "posting")} | set(busy)
    for plat in PLATFORMS:
        try:
            records = posted_records(plat)
        except (OSError, ValueError):
            records = {}
        mine = [i for i in db if i.get("platform") == plat and i.get("status") in ("failed", "missed")]
        for i in mine:
            recs = records.get(i["video"])
            since = any(_since(i, r) for r in (recs if isinstance(recs, list) else []) if not r.get("maybe"))
            if (i["video"], plat) not in again and not since:
                out.append(seen(i, _newest(records, i["video"])))
        for key in records:
            r = _newest(records, key)
            if r.get("maybe") and (key, plat) not in again and not any(i["video"] == key for i in mine):
                at = r.get("at") or r.get("posted_at") or 0
                out.append({"id": f"{plat[:2]}-{key}-{int(at)}", "video": key, "platform": plat, "at": at, "status": "failed", "direct": True,
                            "permalink": r.get("permalink"), "error": maybe(plat), "spec": {}, "look": True, "maybe_at": at})
    return [i for i in sorted(out, key=lambda i: -(i.get("at") or 0)) if now - (i.get("at") or 0) < SHOWN]


def month(year, mon, busy=()):
    """Everything in that month (scheduled posts + the studio's own posts made with Post now) by day. `busy` as in wrong()."""
    first = datetime.datetime(year, mon, 1)
    nxt = datetime.datetime(year + (mon == 12), mon % 12 + 1, 1)
    lo, hi = first.timestamp(), nxt.timestamp()
    out = [i for i in load()["items"] if lo <= (i.get("at") or 0) < hi]
    known = {(i["video"], i.get("platform"), i.get("status")) for i in out}
    for plat in PLATFORMS:
        try:
            posts = posted_records(plat)
        except (OSError, ValueError):                # the calendar still opens
            posts = {}
        out = [seen(i, _newest(posts, i["video"])) if i.get("platform") == plat else i for i in out]
        for key, recs in posts.items():
            for r in recs if isinstance(recs, list) else []:
                at = r.get("at") or r.get("posted_at") or 0
                if r.get("maybe") and (key, plat) in busy:
                    continue
                status = "failed" if r.get("maybe") else "posted"
                if lo <= at < hi and (key, plat, status) not in known:
                    out.append({"id": f"{plat[:2]}-{key}-{int(at)}", "video": key, "platform": plat, "at": at,
                                "status": status, "permalink": r.get("permalink"), "direct": True,
                                "look": bool(r.get("maybe")), "maybe_at": at if r.get("maybe") else None, **({"error": maybe(plat)} if r.get("maybe") else {}),
                                "spec": {"trial": r.get("trial"), **({"direct": True} if r.get("direct") else {})}})
    return sorted(out, key=lambda i: i["at"])
