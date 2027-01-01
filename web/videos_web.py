"""
Videos: episodes (save / load / the video editor), render, the Videos list, stats, Zipline links,
Postiz drafts.

Mounted by web/server.py under /api/episodes, /api/render, /api/videos, /api/stats, /api/zipline, /api/instagram, /api/facebook, /api/youtube, /api/tiktok, /api/postiz. `h`
is the request handler (server.Handler); server names are read as SV.<name> when a request comes in.
"""
import contextlib
import json
import os
import re
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor

import settings as S

import server as SV


def _files(folder, ending=""):
    """{file name: its size and times}: one look at the folder, instead of several at every video's files."""
    try:
        with os.scandir(folder) as it:
            return {e.name: e.stat() for e in it if e.name.endswith(ending) and e.is_file()}
    except OSError:
        return {}


def _ep_card(ep):
    """What the lists show of an episode file (settings.glance)."""
    return {"shots": len(ep.get("shots", [])), "title": ep.get("title", ""),
            **{k: ep.get(k) for k in ("series", "batch", "variation_of", "remix", "template", "outfits")}}


def _issues(check):
    return check.get("issues") if isinstance(check, dict) else None


def warm_up():
    """Reads the files both lists show, in the background as the server starts. The first read of a file is slow (15 ms:
    the virus scanner), so one after the other the first look at the Videos page took up to 19 s."""
    todo = [(SV.EPISODES / n, _ep_card, st) for n, st in _files(SV.EPISODES, ".json").items()]
    todo += [(SV.OUTPUT / n, _issues, st) for n, st in _files(SV.OUTPUT, "_check.json").items()]
    with ThreadPoolExecutor(8) as ex:
        list(ex.map(lambda t: S.glance(*t), todo))
    for slow in (_warm_sets, _warm_stock, _warm_sound):          # Sets and Assets: 5 to 14 s at the first look, too
        with contextlib.suppress(Exception):
            slow()


def _warm_sets():
    import sets_web
    sets_web.list_sets()


def _warm_stock():
    import assets_web
    assets_web.stock_list()


def _warm_sound():
    import assets_web
    import sfx
    assets_web.sound_uses()
    for row in sfx.all_slots():                       # the waves: made once, then only looked up
        own = sfx.custom_file(row)
        files = [own] if own else sfx.builtin_takes(row)
        if files:
            with contextlib.suppress(OSError, subprocess.SubprocessError):
                sfx.wave_svg(files, SV.FFMPEG)


def list_episodes():
    out, made = [], _files(SV.OUTPUT, ".mp4")
    for name, st in sorted(_files(SV.EPISODES, ".json").items(), key=lambda f: f[1].st_mtime, reverse=True):
        ep = S.glance(SV.EPISODES / name, _ep_card, st)
        if ep is None:
            continue
        vid = f"{SV.slug(name[:-5])}.mp4"
        out.append({"id": name[:-5], "title": ep["title"], "shots": ep["shots"],
                    "updated": st.st_mtime, "video": f"/media/{vid}" if vid in made else None})
    return out


THUMBS = threading.Semaphore(4)


def thumb(name):
    """A small copy of a cover for the Videos page (the cover itself is 1080 x 1920, about 260 KB), made the first time it's
    asked for in build/thumbs/ and again when the cover changed: it carries the cover's own time. No ffmpeg = the cover."""
    src, out = SV.OUTPUT / name, SV.ROOT / "build" / "thumbs" / name
    tmp = out.with_name(f"{out.stem}.{threading.get_ident()}.tmp.jpg")
    try:
        at = src.stat().st_mtime_ns
        if out.exists() and out.stat().st_mtime_ns == at:
            return out
        with THUMBS:
            out.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run([SV.FFMPEG, "-y", "-nostdin", "-v", "error", "-i", str(src), "-vf",
                            "scale=480:-2", "-q:v", "5", str(tmp)], check=True, timeout=20, stdin=subprocess.DEVNULL,
                           capture_output=True, creationflags=SV.NO_WINDOW)
        os.utime(tmp, ns=(at, at))
        tmp.replace(out)
        return out
    except (OSError, subprocess.SubprocessError):
        with contextlib.suppress(OSError):
            tmp.unlink()                     # (half made)
        return src


def _not_out(items, posts):
    """A video's posts that failed or were missed and that nothing followed: [{id, platform, at, status}]. items = its calendar
    entries, posts = {platform: its records}. One with no clear answer is no failure: its record says maybe, or it has "look"
    (the studio stopped while it was posting, so there may be no record)."""
    import schedule
    out, last = [], {}
    for it in sorted(items, key=lambda i: i.get("at") or 0):
        if it.get("status") != "cancelled":
            last[it["platform"]] = it
    for p, it in last.items():
        if it["status"] in ("failed", "missed") and not str(it.get("error") or "").startswith("maybe posted") \
                and not any((r.get("at") or 0) >= (it.get("asked") or it.get("made") or it["at"]) for r in posts.get(p) or [] if isinstance(r, dict)):
            out.append({**{k: it.get(k) for k in ("id", "platform", "at", "status")}, "look": schedule.look_first(it)})
    return out


def list_videos():
    out = []
    eps, files = _files(SV.EPISODES, ".json"), _files(SV.OUTPUT)
    by_slug = {SV.slug(n[:-5]): n for n in eps}
    try:                                         # 📤 what went to Postiz (stats.remember_postiz) and its state there
        import stats as ST
        sent = {k: v.get("pz") or {} for k, v in ST.load().get("videos", {}).items()}
    except Exception:
        sent = {}
    try:                                         # 🔗 the Zipline links (zipline.upload), by file name + size
        zip_links = json.loads((SV.OUTPUT / "zipline.json").read_text(encoding="utf-8"))
    except Exception:
        zip_links = {}
    try:                                         # 📸 posted to Instagram from the studio (pipeline/igpost.py)
        ig_posts = json.loads((SV.OUTPUT / "instagram.json").read_text(encoding="utf-8"))
    except Exception:
        ig_posts = {}
    try:                                         # ▶ uploaded to YouTube from the studio (pipeline/ytpost.py)
        yt_posts = json.loads((SV.OUTPUT / "youtube.json").read_text(encoding="utf-8"))
    except Exception:
        yt_posts = {}
    try:                                         # 🎵 sent to the TikTok inbox from the studio (pipeline/ttpost.py)
        tt_posts = json.loads((SV.OUTPUT / "tiktok.json").read_text(encoding="utf-8"))
    except Exception:
        tt_posts = {}
    try:                                         # 📘 posted to the Facebook Page from the studio (pipeline/fbpost.py)
        fb_posts = json.loads((SV.OUTPUT / "facebook.json").read_text(encoding="utf-8"))
    except Exception:
        fb_posts = {}
    try:                                         # 📅 waiting on the post calendar (pipeline/schedule.py)
        import schedule
        waiting, planned, items = {}, {}, schedule.items()
        if any(i["status"] == "posting" for i in items):
            import schedule_web
            schedule_web.settle()                      # (one that just failed is said at once)
            items = schedule.items()
        for it in items:
            planned.setdefault(it["video"], []).append(it)
            if it["status"] in ("waiting", "posting"):
                waiting.setdefault(it["video"], []).append({"id": it["id"], "platform": it["platform"], "at": it["at"],
                                                            "status": it["status"]})
    except Exception:
        waiting, planned = {}, {}
    try:                                         # ✅ "Good method video" (pipeline/method.py)
        import method
        good = set(method.approved(SV.OUTPUT / "method_ok.json"))
    except Exception:
        good = set()
    videos = [n for n in files if n.endswith(".mp4")]
    for name in sorted(videos, key=lambda n: files[n].st_mtime, reverse=True):
        stem, st = name[:-4], files[name]
        if stem.endswith("_nokw") and stem[:-5] + ".mp4" in files:
            continue                          # the copy without the comment keyword belongs to its video (a chip)
        ep, e = None, {}
        if stem in by_slug:
            file = by_slug[stem]
            ep, e = file[:-5], S.glance(SV.EPISODES / file, _ep_card, eps[file]) or {}
        series, batch, variation, remix = (e.get(k) for k in ("series", "batch", "variation_of", "remix"))
        cover, cover_b, chk = (files.get(stem + x) for x in ("_cover.jpg", "_cover_b.jpg", "_check.json"))
        out.append({"key": stem, "name": stem, "title": e.get("title", ""), "episode": ep, "url": f"/media/{name}",
                    "series": series if isinstance(series, dict) else None,
                    "batch": batch if isinstance(batch, dict) else None,
                    "variation": variation if isinstance(variation, dict) else None,
                    "remix": remix if isinstance(remix, dict) else None,
                    "method": (ep in good) if e.get("template") == "method" else None,      # a method video: approved?
                    "cover": f"/media/{stem}_cover.jpg?v={int(cover.st_mtime)}" if cover else None,
                    "thumb": f"/media/thumb/{stem}_cover.jpg?v={cover.st_mtime_ns}" if cover else None,
                    "cover_b": f"/media/{stem}_cover_b.jpg?v={int(cover_b.st_mtime)}" if cover_b else None,
                    # pipeline/review.py: what the check after the render found
                    "check": S.glance(SV.OUTPUT / f"{stem}_check.json", _issues, chk) if chk else None,
                    "postiz": {p: (e.get("state") or "DRAFT") for p, e in sent.get(stem, {}).items()
                               if isinstance(e, dict)} or None,
                    "instagram": (ig_posts.get(stem) or [None])[-1],
                    "facebook": (fb_posts.get(stem) or [None])[-1],
                    "youtube": (yt_posts.get(stem) or [None])[-1],
                    "tiktok": (tt_posts.get(stem) or [None])[-1],
                    "scheduled": waiting.get(stem),
                    "failed": _not_out(planned.get(stem) or [], {"instagram": ig_posts.get(stem), "facebook": fb_posts.get(stem),
                                                                 "youtube": yt_posts.get(stem), "tiktok": tt_posts.get(stem)}) or None,
                    "zipline": (zip_links.get(name) or {}).get("url")
                    if (zip_links.get(name) or {}).get("size") == st.st_size else None,
                    "sheet": f"/media/{stem}_shots.png" if stem + "_shots.png" in files else None,
                    "nokw": f"/media/{stem}_nokw.mp4" if stem + "_nokw.mp4" in files else None,
                    "size": st.st_size, "updated": st.st_mtime})
    return out


def video_file(key):
    """The mp4 for a video key: "<name>" (output/) or "previous/<name>" (output/previous/)."""
    if key.startswith("previous/"):
        stem = key[len("previous/"):]
        if not re.fullmatch(r"[\w.-]+", stem):
            raise ValueError("bad video name")
        return SV.OUTPUT / "previous" / f"{stem}.mp4"
    if not re.fullmatch(r"[\w.-]+", key):
        raise ValueError("bad video name")
    return SV.OUTPUT / f"{key}.mp4"


def postiz_base(key):
    """The episode name behind a video key (an earlier version drops its "-<stamp>")."""
    stem = key.split("/")[-1]
    base = re.sub(r"-\d{8}-\d{6}$", "", stem) if key.startswith("previous/") else stem
    if not SV.ID_RE.fullmatch(base):
        raise ValueError("bad video name")
    return base


LABELS_FILE = SV.OUTPUT / "labels.json"        # names shown in the Videos list (never change the scripts or the files)


def load_labels():
    return S.read_json(LABELS_FILE, {})


def video_title(key):
    """What a job about this video is called: the name you gave the video, else its script's title, else its file name."""
    labels = load_labels()
    base = re.sub(r"-\d{8}-\d{6}$", "", key.split("/")[-1])
    name = labels.get(key) or labels.get(SV.slug(base))
    for p in [] if name else SV.EPISODES.glob("*.json"):
        if SV.slug(p.stem) == SV.slug(base):
            try:
                name = json.loads(p.read_text(encoding="utf-8-sig")).get("title")
            except Exception:
                pass
            break
    return " ".join(str(name or "").split())[:80] or base


def trash_skit(key):
    """A skit's story and lines, if this is one, to skits/.trash."""
    skit = SV.ROOT / "skits" / f"{key}.json"
    if skit.exists():
        (skit.parent / ".trash").mkdir(exist_ok=True)
        skit.replace(skit.parent / ".trash" / f"{key}-{SV.stamp()}.json")


def _parts(key, mp4):
    """The video and every file that goes with it, the video first."""
    sheet = mp4.with_name(mp4.stem + "_shots.png")
    cover = mp4.with_name(mp4.stem + "_cover.jpg")
    m = re.fullmatch(r"(.+)-(\d{8}-\d{6})", mp4.stem)
    if key.startswith("previous/") and m:        # earlier versions keep their sheet as "<name>_shots-<stamp>.png"
        sheet = mp4.with_name(f"{m.group(1)}_shots-{m.group(2)}.png")
        cover = mp4.with_name(f"{m.group(1)}_cover-{m.group(2)}.jpg")
    return (mp4, sheet, cover, mp4.with_name(mp4.stem + "_check.json"), mp4.with_name(mp4.stem + "_cover_b.jpg"),
            mp4.with_name(mp4.stem + "_nokw.mp4"))


def _to_trash(key, mp4, at):
    """[(where it is, where in the trash it goes)] of a video deleted at `at`, the video first; a skit's story too."""
    out = [(f, SV.OUTPUT / ".trash" / f"{f.stem}-{at}{f.suffix}") for f in _parts(key, mp4)]
    skits = SV.ROOT / "skits"
    return out if "/" in key else [*out, (skits / f"{key}.json", skits / ".trash" / f"{key}-{at}.json")]


def _move_all(moves):
    """All of them or none: one that is in use brings the others back. Never over a file (Windows' rename refuses)."""
    done = []
    try:
        for a, b in moves:
            b.parent.mkdir(exist_ok=True)
            a.rename(b)
            done.append((a, b))
    except OSError as exc:
        for a, b in reversed(done):
            with contextlib.suppress(OSError):
                b.rename(a)
        raise ValueError("a file of this video is in use - try again in a moment") from exc


def delete_video(key):
    """Moves the video (and its shot sheet) to output/.trash. The script (episode) is kept; a skit's lines go to skits/.trash.
    -> when, as the files there are named: put_back finds them by it."""
    mp4 = video_file(key)
    if not mp4.exists():
        raise ValueError("no such video")
    trash, at = SV.OUTPUT / ".trash", SV.stamp()
    _move_all([(a, b) for a, b in _to_trash(key, mp4, at) if a.exists()])
    with S.locked(LABELS_FILE):
        labels = load_labels()
        name = labels.pop(key, None)
        if name is not None:
            S.write_json(trash / f"{mp4.stem}_label-{at}.json", name)
            S.write_json(LABELS_FILE, labels)
    return at


def put_back(key, at):
    """↩ Undo of delete_video(key), which said `at`: everything to its place again. Nothing that is there now is replaced."""
    mp4, trash = video_file(key), SV.OUTPUT / ".trash"
    if not re.fullmatch(r"\d{8}-\d{6}", at):
        raise ValueError("no such video in the trash")
    moves = [(b, a) for a, b in _to_trash(key, mp4, at)]
    if not moves[0][0].exists():
        raise ValueError("this video isn't in the trash any more")
    moves = [(old, f) for old, f in moves if old.exists()]
    if any(f.exists() for _, f in moves):
        raise ValueError("there is a video with this name again, so the deleted one stays in the trash")
    _move_all(moves)
    label = trash / f"{mp4.stem}_label-{at}.json"
    if label.exists():
        with S.locked(LABELS_FILE):
            S.write_json(LABELS_FILE, {key: S.read_json(label, ""), **load_labels()})
        label.unlink()


def list_previous_videos():
    """Earlier versions kept when a video was re-rendered (output/previous/), newest first."""
    out = []
    folder = SV.OUTPUT / "previous"
    if not folder.is_dir():
        return out
    by_slug = {SV.slug(p.stem): p.stem for p in SV.EPISODES.glob("*.json")}
    for v in sorted(folder.glob("*.mp4"), key=lambda p: p.stat().st_mtime, reverse=True):
        base = re.sub(r"-\d{8}-\d{6}$", "", v.stem)          # "<name>-<stamp>" -> "<name>"
        ep = by_slug.get(base)
        title = ""
        if ep:
            try:
                title = json.loads((SV.EPISODES / f"{ep}.json").read_text(encoding="utf-8-sig")).get("title", "")
            except Exception:
                pass
        m = re.fullmatch(r"(.+)-(\d{8}-\d{6})", v.stem)       # its sheet was kept as "<name>_shots-<stamp>.png"
        sheet = v.with_name(f"{m.group(1)}_shots-{m.group(2)}.png") if m else None
        out.append({"key": f"previous/{v.stem}", "name": v.stem, "title": title or base, "episode": ep, "previous": True,
                    "url": f"/media/previous/{v.name}",
                    "sheet": f"/media/previous/{sheet.name}" if sheet and sheet.exists() else None,
                    "size": v.stat().st_size, "updated": v.stat().st_mtime})
    return out



def timeline(p, src=""):
    """The last render of an episode, shot by shot, for the video editor's timeline: {video, sheet, pics, tiles, src,
    shots: [{shot (the episode's index), tile, start, end, lead, talk, word_t, sfx}], issues, stale}.
    src "" = the full render, else (or when there is none) the newest storyboard / rough preview
    (build/<name>__preview: storyboard = a picture per shot, rough = its mp4). Rendered shots the episode doesn't have
    (the 🏠 bookends) get shot None; `stale` = the shots changed since."""
    name = SV.slug(p.stem)
    vid, sheet = SV.OUTPUT / f"{name}.mp4", SV.OUTPUT / f"{name}_shots.png"
    out = {"video": None, "sheet": None, "pics": None, "tiles": 0, "shots": [], "issues": [], "stale": False, "src": "render"}
    build = SV.ROOT / "build" / name
    made = vid
    out["rendered"] = vid.exists()
    if src or not vid.exists():
        prev = SV.OUTPUT / "previews"
        rough, board = prev / f"{name}_rough.mp4", prev / name / "storyboard.json"
        build, vid, sheet = SV.ROOT / "build" / f"{name}__preview", None, None
        times = {k: f.stat().st_mtime for k, f in (("rough", rough), ("storyboard", board)) if f.exists()}
        if not times:
            return out
        out["src"] = max(times, key=times.get)
        made = rough if out["src"] == "rough" else board
        if out["src"] == "rough":
            vid = rough
        else:
            try:
                sb = json.loads(board.read_text(encoding="utf-8"))
                v = int(board.stat().st_mtime)
                out["pics"] = [f"/media/previews/{name}/{s.get('image')}?v={v}" for s in sb.get("shots") or []]
            except (OSError, ValueError):
                return out
    if vid is not None:
        if not vid.exists():
            return out
        v = int(vid.stat().st_mtime)
        cover = SV.OUTPUT / f"{name}_cover.jpg"
        if out["src"] == "render" and cover.exists():
            out["cover"] = f"/media/{name}_cover.jpg?v={int(cover.stat().st_mtime)}"
        out["video"] = f"/media/{vid.relative_to(SV.OUTPUT).as_posix()}?v={v}"
        if sheet is not None and sheet.exists():
            out["sheet"] = f"/media/{sheet.name}?v={v}"
    try:
        timing = json.loads((build / "timing.json").read_text(encoding="utf-8"))
        rshots = json.loads((build / "resolved.json").read_text(encoding="utf-8-sig")).get("shots") or []
        ep = json.loads(p.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return out
    fps = float(timing.get("fps") or 24)
    tshots = timing.get("shots") or []
    out["tiles"] = len(tshots)
    k = 0
    for t_i, ts in enumerate(tshots):
        rs = rshots[t_i] if t_i < len(rshots) else {}
        own = None if rs.get("bookend") else k
        if own is not None:
            k += 1
        start = (float(ts.get("f0", 1)) - 1) / fps
        out["shots"].append({"shot": own, "tile": t_i, "start": round(start, 3),
                             "end": round(start + float(ts.get("n", 0)) / fps, 3),
                             "lead": rs.get("lead") or 0, "talk": rs.get("talk") or 0,
                             "word_t": rs.get("word_t") or [], "sfx": rs.get("sfx") or ""})
    out["stale"] = k != len(ep.get("shots") or []) or made.stat().st_mtime < p.stat().st_mtime - 5
    if out["src"] != "render":
        return out
    try:
        chk = json.loads((SV.OUTPUT / f"{name}_check.json").read_text(encoding="utf-8"))
        out["issues"] = [i for i in chk.get("issues") or [] if i.get("kind") != "pace"]
    except (OSError, ValueError):
        pass
    return out

def handle(h, method, parts):
    head = parts[0]
    arg = parts[1] if len(parts) > 1 else None
    sub = parts[2] if len(parts) > 2 else None

    # episodes
    if head == "episodes":
        if method == "GET" and not arg:
            return h.send_json(list_episodes())
        p = SV.episode_path(arg)
        if method == "POST" and sub == "apply":      # the video editor's save (web/episode_edit.py)
            import episode_edit
            try:
                return h.send_json(episode_edit.apply(p, h.body_json()))
            except episode_edit.Changed as exc:
                return h.fail(str(exc), 409)
        if method == "GET" and sub == "timeline":   # the video editor's ▶ Timeline tab (?src=preview)
            from urllib.parse import parse_qs, urlparse
            return h.send_json(timeline(p, (parse_qs(urlparse(h.path).query).get("src") or [""])[0]))
        if method == "GET":
            if not p.exists():
                return h.fail("no such episode", 404)
            return h.send_json(json.loads(p.read_text(encoding="utf-8-sig")))
        if method == "PUT":
            ep = h.body_json()
            if not isinstance(ep.get("shots"), list):
                raise ValueError("episode needs a shots list")
            import episode_edit
            mended = episode_edit.mend(ep)
            SV.EPISODES.mkdir(exist_ok=True)
            p.write_text(json.dumps(ep, indent=2), encoding="utf-8")
            if ep.get("idea"):            # made from an idea (Ideas page): it's used now
                import ideas
                ideas.mark_used(str(ep["idea"]), arg)
            return h.send_json({"ok": True, "id": arg, "mended": mended, **({"base": ep} if mended else {})})
        if method == "DELETE":   # never destroys: moves to episodes/.trash
            if p.exists():
                trash = SV.EPISODES / ".trash"
                trash.mkdir(exist_ok=True)
                p.replace(trash / f"{arg}-{SV.stamp()}.json")
            return h.send_json({"ok": True})

    if head == "render" and method == "POST":
        b = h.body_json()
        p = SV.episode_path(b.get("id"))
        if not p.exists():
            return h.fail("save the episode first", 404)
        return h.send_json(SV.queue_render(p, b.get("fresh_voice"), b.get("reuse_frames")).to_dict())

    if head == "stats":                           # 📊 Stats: numbers per video, by kind / length / cover / set
        import stats as ST
        if method == "GET":
            res, names = ST.summary(), load_labels()
            res["videos"] = [{"key": v["key"], "title": v["title"] or names.get(v["key"]) or v["name"].replace("_", " ")} for v in list_videos()]
            res["connected"] = ST.connected()
            try:
                import learn
                res["learned"] = learn.report(res["rows"])
            except Exception as exc:
                print(f"[stats] couldn't compare the videos: {exc!r}", flush=True)
                res["learned"] = {"error": str(exc)}
            return h.send_json(res)
        if method == "POST" and arg == "fetch":
            cmd = [sys.executable, "-u", str(SV.PIPE / "stats.py"), "fetch"]
            return h.send_json(SV.submit(SV.Job("stats", "Numbers from Instagram / Facebook / YouTube", cmd)).to_dict())
        if method == "PUT" and arg:
            if not SV.ID_RE.fullmatch(arg):
                raise ValueError("bad video")
            return h.send_json(ST.update(arg, h.body_json() or {}))

    if head == "videos" and method == "GET":
        items = list_videos() + list_previous_videos()
        labels = load_labels()
        for it in items:                          # names you gave a video win over the script's title
            if it["key"] in labels:
                it["title"] = labels[it["key"]]
        return h.send_json(items)

    if head == "videos" and method == "POST" and len(parts) == 3 and parts[2] == "cover":
        # 🖼 Cover -> 🔄 pick again (the AI) or a shot picked by hand: pipeline/cover.py on the render's frames
        key, b = parts[1], h.body_json() or {}
        p = SV.episode_path(b.get("episode"))
        if not video_file(key).exists() or not p.exists() or SV.slug(p.stem) != key:
            raise ValueError("no such video (or its script is gone)")
        shot = int(b.get("shot") or 0)
        cmd = [sys.executable, "-u", str(SV.PIPE / "cover.py"), str(p)] + (["--shot", str(shot)] if shot > 0 else [])
        job = SV.Job("cover", f"Cover {video_title(key)}", cmd, result={"cover": f"/media/{key}_cover.jpg", "video": key})
        return h.send_json(SV.submit(job).to_dict())

    if head == "videos" and method == "POST" and arg == "delete" and len(parts) == 2:
        # ☑ Select on the Videos page: several at once, each to output/.trash like the 🗑 on one card
        keys = (h.body_json() or {}).get("keys") or []
        if not isinstance(keys, list) or not keys:
            raise ValueError("pick the videos to delete")
        undo, failed = [], []
        for key in keys[:1000]:
            try:
                undo.append({"key": str(key), "at": delete_video(str(key))})
            except Exception as exc:
                failed.append({"key": str(key), "error": str(exc)[:200]})
        return h.send_json({"ok": not failed, "deleted": len(undo), "failed": failed, "undo": undo})

    if head == "videos" and method == "POST" and arg == "restore" and len(parts) == 2:      # ↩ Undo: {videos: the "undo" a delete answered}
        back, failed = 0, []
        for v in ((h.body_json() or {}).get("videos") or [])[:1000]:
            try:
                put_back(str(v["key"]), str(v["at"]))
                back += 1
            except ValueError as exc:
                failed.append(str(exc))
        if not back:
            raise ValueError(failed[0] if failed else "nothing to put back")
        return h.send_json({"restored": back, "failed": failed})

    if head == "videos" and method in ("PUT", "DELETE") and len(parts) > 1:
        key = "/".join(parts[1:])
        if method == "DELETE":
            return h.send_json({"ok": True, "undo": [{"key": key, "at": delete_video(key)}]})
        title = str((h.body_json() or {}).get("title") or "").strip()[:120]
        if not title:
            raise ValueError("give the video a name")
        if not video_file(key).exists():          # the video must exist
            raise ValueError("no such video")
        with S.locked(LABELS_FILE):
            S.write_json(LABELS_FILE, {**load_labels(), key: title})
        return h.send_json({"ok": True, "title": title})

    if head == "zipline":                    # the user's Zipline file host: links to videos (Discord)
        import zipline
        if arg == "check" and method == "GET":
            if not zipline.configured():
                return h.send_json({"ok": False, "off": True})
            try:
                user = zipline.check()
                zipline._FOLDER.clear()
                zipline.folder_id(zipline.cfg())           # a wrong folder shows here, not at the first upload
                return h.send_json({"ok": True, "user": user})
            except Exception as exc:
                return h.send_json({"ok": False, "error": str(exc)})
        if arg == "link" and method == "POST":   # 🔗 Link on a video: upload once, then the same link
            mp4 = video_file(str((h.body_json() or {}).get("video") or ""))
            if not mp4.exists():
                raise ValueError("no such video")
            try:
                return h.send_json({"ok": True, "url": zipline.upload(mp4, log=lambda *a: None)})
            except Exception as exc:
                return h.send_json({"ok": False, "error": str(exc)})

    if head == "instagram":                  # 📸 posting a video to Instagram as a Reel / trial reel (pipeline/igpost.py)
        import igpost
        if arg == "songs":                              # 🎵 your list of Instagram songs (igaudio.py)
            import igaudio
            import igreply
            from urllib.parse import parse_qs, urlparse
            sid = parts[2] if len(parts) > 2 else ""
            try:
                if method == "GET" and sid == "search":
                    q = parse_qs(urlparse(h.path).query).get("q", [""])[0]
                    return h.send_json({"songs": igaudio.search(q)})
                if method == "GET" and sid:
                    return h.send_json(igaudio.details(sid))
                if method == "POST":
                    igaudio.add(h.body_json())
                if method == "DELETE" and sid:
                    igaudio.remove(sid)
            except igreply.IgError as exc:
                return h.send_json({"error": str(exc)}, 400)
            return h.send_json({"songs": igaudio.songs()})
        if arg == "prepare" and method == "POST":       # the Post box: AI caption, first comment, defaults, checks
            b = h.body_json()
            key = str(b.get("video") or "")
            mp4 = SV.OUTPUT / f"{key}.mp4"
            if "/" in key or not mp4.exists():
                raise ValueError("no such video")
            import igaudio
            out = {"ok": True, "defaults": igpost.defaults(key), "posted": igpost.posted(key), "songs": igaudio.songs()}
            try:
                info = igpost.probe(mp4)
                out["problems"] = igpost.spec_problems(info, mp4.stat().st_size)
                out["seconds"] = round(info["seconds"], 1)
            except Exception as exc:
                out["problems"] = [f"couldn't read the video ({exc})"]
            import igreply
            import zipline
            token = igreply.creds()[0]
            out["ready"] = bool(token and igreply.creds()[1])
            out["needs_zipline"] = token.startswith("IG") and not zipline.configured()
            try:
                out.update(igpost.caption(key, log=lambda *a: None))
            except Exception as exc:
                out.update(caption="", comment="", caption_error=str(exc))
            return h.send_json(out)
        if arg == "post" and method == "POST":           # the user pressed 📸 Post in that box: publish (a job)
            b = h.body_json()
            key = str(b.get("video") or "")
            if "/" in key or not (SV.OUTPUT / f"{key}.mp4").exists():
                raise ValueError("no such video")
            spec = {k: b.get(k) for k in ("caption", "trial", "graduation", "share_to_feed", "comment", "cover", "music")}
            import schedule_web
            with schedule_web._PREP_LOCK:
                schedule_web.claim(key, "instagram", b.get("again") is True)
                job = schedule_web.post_job("instagram", f"Instagram {'trial reel' if spec.get('trial') else 'Reel'}: {video_title(key)}", key, "igpost.py", "igpost", spec)
            return h.send_json(job.to_dict())
        return h.send_json({"error": "unknown"}, 404)

    if head == "youtube":                    # ▶ uploading a video to YouTube (pipeline/ytpost.py)
        import ytpost
        if arg == "connect" and method == "GET":        # 🔑 Connect YouTube: Google's consent page (on this PC)
            redirect = f"http://127.0.0.1:{SV.SERVER_INFO.get('port') or 8765}/api/youtube/callback"
            try:
                url, state, verifier = ytpost.auth_url(redirect)
            except ytpost.YtError as exc:
                return h.send_json({"ok": False, "error": str(exc)})
            YT_CONNECT.clear()
            YT_CONNECT.update(state=state, verifier=verifier, redirect=redirect, at=time.time())
            return h.send_json({"ok": True, "url": url, "redirect": redirect})
        if arg == "callback" and method == "GET":       # Google sends the browser back here with a code
            from urllib.parse import parse_qs, urlparse
            q = {k: v[0] for k, v in parse_qs(urlparse(h.path).query).items()}
            ok, msg = False, ""
            if q.get("error"):
                msg = f"Google said: {q['error']}"
            elif not YT_CONNECT or q.get("state") != YT_CONNECT.get("state") or time.time() - YT_CONNECT["at"] > 900:
                msg = "This sign-in is out of date - press 🔑 Connect YouTube in the studio again."
            else:
                try:
                    got = ytpost.finish_connect(q.get("code", ""), YT_CONNECT["redirect"], YT_CONNECT["verifier"])
                    ok, msg = True, f"Connected to {got.get('title') or 'your channel'}."
                except ytpost.YtError as exc:
                    msg = str(exc)
                YT_CONNECT.clear()
            import html as _html
            return send_page(h, ("✅ " if ok else "❌ ") + _html.escape(msg)
                             + "<p>You can close this tab and go back to the studio.</p>")
        if arg == "check" and method == "GET":
            return h.send_json(ytpost.check())
        if arg == "discord_test" and method == "POST":    # 💬 Settings: send a test message to the webhook
            try:
                ytpost.tell_discord("👋 A test from Low Poly Studio - new YouTube videos will be announced here like this:",
                                    "https://youtube.com/@YouTube")
                return h.send_json({"ok": True})
            except ytpost.YtError as exc:
                return h.send_json({"ok": False, "error": str(exc)})
        if arg == "prepare" and method == "POST":
            b = h.body_json()
            key = str(b.get("video") or "")
            mp4 = SV.OUTPUT / f"{key}.mp4"
            if "/" in key or not mp4.exists():
                raise ValueError("no such video")
            out = {"ok": True, "defaults": ytpost.defaults(), "posted": ytpost.posted(key),
                   "ready": ytpost.configured(), "channel": ytpost.cfg().get("connected_as") or "",
                   "discord_ready": ytpost.webhook_ok(ytpost.cfg().get("discord_webhook")),
                   "discord_on": ytpost.discord_on(),
                   "quota": ytpost.quota(), "categories": ytpost.CATEGORIES}
            try:
                info = igpost_probe(mp4)
                out["problems"] = ytpost.problems(info, mp4.stat().st_size)
                out["notes"] = ytpost.notes(info)
                out["seconds"] = round(info["seconds"], 1)
            except Exception as exc:
                out["problems"] = [f"couldn't read the video ({exc})"]
            try:
                out.update(ytpost.caption(key, log=lambda *a: None))
            except Exception as exc:
                out.update(title="", caption="", tags=[], comment="", discord="", caption_error=str(exc))
            return h.send_json(out)
        if arg == "post" and method == "POST":
            b = h.body_json()
            key = str(b.get("video") or "")
            if "/" in key or not (SV.OUTPUT / f"{key}.mp4").exists():
                raise ValueError("no such video")
            spec = {k: b.get(k) for k in ("title", "caption", "tags", "privacy", "made_for_kids", "comment", "cover",
                                          "category", "discord")}
            import schedule_web
            with schedule_web._PREP_LOCK:
                schedule_web.claim(key, "youtube", b.get("again") is True)
                job = schedule_web.post_job("youtube", f"YouTube upload: {video_title(key)}", key, "ytpost.py", "ytpost", spec)
            return h.send_json(job.to_dict())
        return h.send_json({"error": "unknown"}, 404)

    if head == "tiktok":                     # 🎵 a video to the TikTok inbox as a draft, or posted directly (pipeline/ttpost.py)
        import ttpost
        if arg == "connect" and method == "GET":        # 🔑 Connect TikTok: TikTok's consent page (on this PC)
            redirect = ttpost.redirect_for(SV.SERVER_INFO.get("port"))
            try:
                url, state, verifier = ttpost.auth_url(redirect)
            except ttpost.TtError as exc:
                return h.send_json({"ok": False, "error": str(exc)})
            TT_CONNECT.clear()
            TT_CONNECT.update(state=state, verifier=verifier, redirect=redirect, at=time.time())
            return h.send_json({"ok": True, "url": url, "redirect": redirect})
        if arg == "callback" and method == "GET":       # TikTok sends the browser back here with a code
            from urllib.parse import parse_qs, urlparse
            q = {k: v[0] for k, v in parse_qs(urlparse(h.path).query).items()}
            ok, msg = False, ""
            if q.get("error"):
                msg = f"TikTok said: {q.get('error_description') or q['error']}"
                if ttpost.cfg().get("direct"):
                    msg += (". If your TikTok app doesn't have Direct Post yet, switch off \"Post straight to TikTok\" in "
                            "Settings and connect again.")
            elif not TT_CONNECT or q.get("state") != TT_CONNECT.get("state") or time.time() - TT_CONNECT["at"] > 900:
                msg = "This sign-in is out of date - press 🔑 Connect TikTok in the studio again."
            else:
                try:
                    got = ttpost.finish_connect(q.get("code", ""), TT_CONNECT["redirect"], TT_CONNECT["verifier"])
                    ok, msg = True, f"Connected to {got.get('name') or 'your TikTok account'}."
                    if got.get("note"):
                        msg += f" Only for drafts: {got['note']}."
                except ttpost.TtError as exc:
                    msg = str(exc)
                TT_CONNECT.clear()
            import html as _html
            return send_page(h, ("✅ " if ok else "❌ ") + _html.escape(msg)
                             + "<p>You can close this tab and go back to the studio.</p>", "🎵 TikTok")
        if arg == "disconnect" and method == "POST":
            return h.send_json(ttpost.disconnect())
        if arg == "check" and method == "GET":
            out = ttpost.check()
            out["redirect"] = ttpost.redirect_for(SV.SERVER_INFO.get("port"))
            return h.send_json(out)
        if arg == "prepare" and method == "POST":
            b = h.body_json()
            key = str(b.get("video") or "")
            mp4 = SV.OUTPUT / f"{key}.mp4"
            if "/" in key or not mp4.exists():
                raise ValueError("no such video")
            out = {"ok": True, "posted": ttpost.posted(key), "ready": ttpost.configured(),
                   "account": ttpost.cfg().get("connected_as") or "", "today": ttpost.sent_today(),
                   "pending_max": ttpost.PENDING_MAX, "direct": bool(ttpost.cfg().get("direct"))}
            try:
                info = igpost_probe(mp4)
                out["problems"] = ttpost.problems(info, mp4.stat().st_size)
                out["seconds"] = round(info["seconds"], 1)
            except Exception as exc:
                out["problems"] = [f"couldn't read the video ({exc})"]
            try:
                out.update(ttpost.caption(key, log=lambda *a: None))
            except Exception as exc:
                out.update(caption="", caption_error=str(exc))
            mine = str(ttpost.noted(key, out["posted"] or {}).get("caption") or "")
            if mine.strip():                    # a draft sent before: the caption that went with it, or yours from the TikTok page
                out["caption"] = mine
            return h.send_json(out)
        if arg == "drafts" and method == "GET":         # the TikTok page: what waits in the inbox, with its caption
            vids, labels = {v["key"]: v for v in list_videos()}, load_labels()
            return h.send_json({"drafts": [{**d, "title": labels.get(d["video"]) or (vids.get(d["video"]) or {}).get("title") or d["video"],
                                            "thumb": (vids.get(d["video"]) or {}).get("thumb")} for d in ttpost.drafts()]})
        if arg == "drafts" and method == "POST":
            b = h.body_json()
            ttpost.edit_draft(str(b.get("video") or ""), b.get("at"), {k: b[k] for k in ("caption", "done") if k in b})
            return h.send_json({"ok": True})
        if arg == "creator" and method == "POST":       # Post directly: what the account allows now, and the texts to show
            key = str(h.body_json().get("video") or "")
            if "/" in key or not (SV.OUTPUT / f"{key}.mp4").exists():
                raise ValueError("no such video")
            try:
                off = ttpost.direct_off()
                if off:
                    raise ttpost.TtError(off)
                who = ttpost.creator(ttpost.access_token())
            except ttpost.TtError as exc:
                return h.send_json({"ok": False, "error": str(exc)})
            mp4 = igreply_file(key)
            return h.send_json({"ok": True, "creator": who, "film": ttpost.film(key),
                                "url": f"/media/{mp4.name}?v={int(mp4.stat().st_mtime)}", "privacy": ttpost.PRIVACY,
                                "consent": ttpost.CONSENT, "consent_branded": ttpost.CONSENT_BRANDED})
        if arg == "post" and method == "POST":
            b = h.body_json()
            key = str(b.get("video") or "")
            if "/" in key or not (SV.OUTPUT / f"{key}.mp4").exists():
                raise ValueError("no such video")
            import schedule
            import schedule_web
            spec, name = {"caption": str(b.get("caption") or "")}, "ttpost"
            with schedule_web._PREP_LOCK:
                if b.get("direct"):                     # refused without the user's choices and consent
                    spec, name = ttpost.approved(key, b), "ttdirect"       # its own file: a draft still in line keeps its own
                    schedule.no_second_direct(key)
                schedule_web.claim(key, "tiktok", b.get("again") is True)
                title = f"TikTok {'direct post' if spec.get('direct') else 'draft'}: {video_title(key)}"
                job = schedule_web.post_job("tiktok", title, key, "ttpost.py", name, spec)
            return h.send_json(job.to_dict())
        return h.send_json({"error": "unknown"}, 404)

    if head == "facebook":                   # 📘 posting a video to the Facebook Page as a Reel (pipeline/fbpost.py)
        import fbpost
        if arg == "check" and method == "GET":           # Settings: which Page the token posts to
            return h.send_json(fbpost.check())
        if arg == "prepare" and method == "POST":       # the Facebook box: AI text, title, first comment, checks
            b = h.body_json()
            key = str(b.get("video") or "")
            mp4 = SV.OUTPUT / f"{key}.mp4"
            if "/" in key or not mp4.exists():
                raise ValueError("no such video")
            out = {"ok": True, "defaults": fbpost.defaults(), "posted": fbpost.posted(key), "ready": fbpost.ready(),
                   "page": (S.load_settings().get("facebook") or {}).get("page_name") or ""}
            try:
                info = igpost_probe(mp4)
                out["problems"] = {k: fbpost.problems(info, mp4.stat().st_size, k) for k in fbpost.KINDS}
                out["seconds"] = round(info["seconds"], 1)
            except Exception as exc:
                out["problems"] = [f"couldn't read the video ({exc})"]
            try:
                out.update(fbpost.caption(key, log=lambda *a: None))
            except Exception as exc:
                out.update(caption="", title="", comment="", caption_error=str(exc))
            return h.send_json(out)
        if arg == "post" and method == "POST":           # the user pressed 📘 Post now in that box (a job)
            b = h.body_json()
            key = str(b.get("video") or "")
            if "/" in key or not (SV.OUTPUT / f"{key}.mp4").exists():
                raise ValueError("no such video")
            spec = {k: b.get(k) for k in ("as", "caption", "title", "comment", "cover")}
            import schedule_web
            with schedule_web._PREP_LOCK:
                schedule_web.claim(key, "facebook", b.get("again") is True)
                job = schedule_web.post_job("facebook", f"Facebook {'Reel' if spec.get('as') == 'reel' else 'video'}: {video_title(key)}", key, "fbpost.py", "fbpost", spec)
            return h.send_json(job.to_dict())
        return h.send_json({"error": "unknown"}, 404)

    if head == "postiz":                     # drafts on the user's Postiz (nothing is published from here)
        import postiz
        if arg == "channels" and method == "GET":
            try:
                chans = postiz.channels()
                conf = (S.load_settings().get("postiz") or {}).get("channels") or {}
                for c in chans:
                    c["platform"] = postiz.platform_of(c["identifier"])
                    c.update({k: conf.get(c["id"], {}).get(k) for k in ("enabled", "discord_channel")})
                return h.send_json({"ok": True, "channels": chans})
            except Exception as exc:
                return h.send_json({"ok": False, "error": str(exc), "channels": []})
        if arg == "captions" and method == "POST":
            b = h.body_json()
            video = postiz_base(str(b.get("video") or ""))
            try:
                return h.send_json({"ok": True, "captions": postiz.captions(video)})
            except Exception as exc:
                return h.send_json({"ok": False, "error": str(exc)})
        if arg == "draft" and method == "POST":
            b = h.body_json()
            key = str(b.get("video") or "")
            video = postiz_base(key)
            mp4 = video_file(key)
            if not mp4.exists():
                raise ValueError("no such video")
            cmd = [sys.executable, "-u", str(SV.PIPE / "postiz.py"), "draft", video, "--mp4", str(mp4)]
            if isinstance(b.get("captions"), dict):
                tmp = SV.ROOT / "build" / f"postiz_{video}.json"
                tmp.parent.mkdir(exist_ok=True)
                tmp.write_text(json.dumps(b["captions"]), encoding="utf-8")
                cmd += ["--posts", str(tmp)]
            if b.get("date"):                       # picked in the drafts box; none = the next free time slot
                when = postiz.parse_date(b["date"])
                if not when:
                    raise ValueError("bad date")
                cmd += ["--date", postiz.iso(when)]
            return h.send_json(SV.submit(SV.Job("postiz", f"Postiz drafts: {video_title(key)}", cmd)).to_dict())
        if arg == "slot" and method == "GET":       # the drafts box's date: the channels' next free time slot
            try:
                when, how = postiz.next_slot(log=lambda *a: None)
                return h.send_json({"ok": True, "date": postiz.iso(when), "from": how})
            except Exception as exc:
                return h.send_json({"ok": False, "error": str(exc)})
    return h.fail("unknown API call", 404)


def igreply_file(key):
    import igreply
    return igreply.file_for(key, "tiktok", SV.OUTPUT)


def igpost_probe(mp4):
    import igpost
    return igpost.probe(mp4)


YT_CONNECT = {}                              # the one 🔑 Connect YouTube in progress: state, PKCE verifier, redirect
TT_CONNECT = {}                              # the one 🔑 Connect TikTok in progress


def send_page(h, inner, heading="▶ YouTube"):
    body = ("<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width'>"
            "<title>Low Poly Studio</title><body style='font-family:sans-serif;background:#1b1a22;color:#eee;"
            f"padding:2em'><h2>{heading}</h2><p>{inner}</p></body>").encode()
    h.send_response(200)
    h.send_header("Content-Type", "text/html; charset=utf-8")
    h.send_header("Content-Length", str(len(body)))
    h.end_headers()
    h.wfile.write(body)
