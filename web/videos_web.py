"""
Videos: episodes (save / load / the video editor), render, the Videos list, stats, Zipline links,
Postiz drafts.

Mounted by web/server.py under /api/episodes, /api/render, /api/videos, /api/stats, /api/zipline, /api/instagram, /api/facebook, /api/youtube, /api/tiktok, /api/postiz. `h`
is the request handler (server.Handler); server names are read as SV.<name> when a request comes in.
"""
import json
import re
import sys
import time

import settings as S

import server as SV


def list_episodes():
    out = []
    for p in sorted(SV.EPISODES.glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            ep = json.loads(p.read_text(encoding="utf-8-sig"))
        except Exception:
            continue
        vid = SV.OUTPUT / f"{SV.slug(p.stem)}.mp4"
        out.append({"id": p.stem, "title": ep.get("title", ""), "shots": len(ep.get("shots", [])),
                    "updated": p.stat().st_mtime, "video": f"/media/{vid.name}" if vid.exists() else None})
    return out


def list_videos():
    out = []
    by_slug = {SV.slug(p.stem): p.stem for p in SV.EPISODES.glob("*.json")}     # one folder scan, not one per video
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
        waiting = {}
        for it in schedule.items(active_only=True):
            waiting.setdefault(it["video"], []).append({"id": it["id"], "platform": it["platform"], "at": it["at"],
                                                        "status": it["status"]})
    except Exception:
        waiting = {}
    try:                                         # ✅ "Good method video" (pipeline/method.py)
        import method
        good = set(method.approved(SV.OUTPUT / "method_ok.json"))
    except Exception:
        good = set()
    for v in sorted(SV.OUTPUT.glob("*.mp4"), key=lambda p: p.stat().st_mtime, reverse=True):
        if v.stem.endswith("_nokw") and v.with_name(v.stem[:-5] + ".mp4").exists():
            continue                          # the copy without the comment keyword belongs to its video (a chip)
        sheet = v.with_name(v.stem + "_shots.png")
        ep = by_slug.get(v.stem)
        title, series, batch = "", None, None
        variation = remix = made_how = None
        if ep:
            try:
                e = json.loads((SV.EPISODES / f"{ep}.json").read_text(encoding="utf-8-sig"))
                title, series, batch = e.get("title", ""), e.get("series"), e.get("batch")
                variation, remix = e.get("variation_of"), e.get("remix")
                made_how = e.get("template")
            except Exception:
                pass
        cover = v.with_name(v.stem + "_cover.jpg")
        chk = v.with_name(v.stem + "_check.json")          # pipeline/review.py: what the check after the render found
        try:
            check = json.loads(chk.read_text(encoding="utf-8")) if chk.exists() else None
        except Exception:
            check = None
        out.append({"key": v.stem, "name": v.stem, "title": title, "episode": ep, "url": f"/media/{v.name}",
                    "series": series if isinstance(series, dict) else None,
                    "batch": batch if isinstance(batch, dict) else None,
                    "variation": variation if isinstance(variation, dict) else None,
                    "remix": remix if isinstance(remix, dict) else None,
                    "method": (ep in good) if made_how == "method" else None,      # a method video: approved?
                    "cover": f"/media/{cover.name}?v={int(cover.stat().st_mtime)}" if cover.exists() else None,
                    "cover_b": (f"/media/{v.stem}_cover_b.jpg?v={int(v.with_name(v.stem + '_cover_b.jpg').stat().st_mtime)}"
                                if v.with_name(v.stem + "_cover_b.jpg").exists() else None),
                    "check": check.get("issues") if isinstance(check, dict) else None,
                    "postiz": {p: (e.get("state") or "DRAFT") for p, e in sent.get(v.stem, {}).items()
                               if isinstance(e, dict)} or None,
                    "instagram": (ig_posts.get(v.stem) or [None])[-1],
                    "facebook": (fb_posts.get(v.stem) or [None])[-1],
                    "youtube": (yt_posts.get(v.stem) or [None])[-1],
                    "tiktok": (tt_posts.get(v.stem) or [None])[-1],
                    "scheduled": waiting.get(v.stem),
                    "zipline": (zip_links.get(v.name) or {}).get("url")
                    if (zip_links.get(v.name) or {}).get("size") == v.stat().st_size else None,
                    "sheet": f"/media/{sheet.name}" if sheet.exists() else None,
                    "nokw": f"/media/{v.stem}_nokw.mp4" if v.with_name(v.stem + "_nokw.mp4").exists() else None,
                    "size": v.stat().st_size, "updated": v.stat().st_mtime})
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
    try:
        labels = json.loads(LABELS_FILE.read_text(encoding="utf-8-sig"))
    except Exception:
        return {}
    return labels if isinstance(labels, dict) else {}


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


def delete_video(key):
    """Moves the video (and its shot sheet) to output/.trash. The script (episode) is kept."""
    mp4 = video_file(key)
    if not mp4.exists():
        raise ValueError("no such video")
    trash = SV.OUTPUT / ".trash"
    trash.mkdir(exist_ok=True)
    sheet = mp4.with_name(mp4.stem + "_shots.png")
    cover = mp4.with_name(mp4.stem + "_cover.jpg")
    m = re.fullmatch(r"(.+)-(\d{8}-\d{6})", mp4.stem)
    if key.startswith("previous/") and m:        # earlier versions keep their sheet as "<name>_shots-<stamp>.png"
        sheet = mp4.with_name(f"{m.group(1)}_shots-{m.group(2)}.png")
        cover = mp4.with_name(f"{m.group(1)}_cover-{m.group(2)}.jpg")
    for f in (mp4, sheet, cover, mp4.with_name(mp4.stem + "_check.json"), mp4.with_name(mp4.stem + "_cover_b.jpg"),
              mp4.with_name(mp4.stem + "_nokw.mp4")):
        if f.exists():
            f.replace(trash / f"{f.stem}-{SV.stamp()}{f.suffix}")
    labels = load_labels()
    if labels.pop(key, None) is not None:
        LABELS_FILE.write_text(json.dumps(labels, indent=1), encoding="utf-8")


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
            SV.EPISODES.mkdir(exist_ok=True)
            p.write_text(json.dumps(ep, indent=2), encoding="utf-8")
            if ep.get("idea"):            # made from an idea (Ideas page): it's used now
                import ideas
                ideas.mark_used(str(ep["idea"]), arg)
            return h.send_json({"ok": True, "id": arg})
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
            res = ST.summary()
            res["videos"] = [{"key": v["key"], "title": v["title"] or v["name"].replace("_", " ")} for v in list_videos()]
            res["connected"] = ST.connected()
            try:
                import learn
                res["learned"] = learn.report(res["rows"])
            except Exception as exc:
                res["learned"] = {"error": str(exc)}
            return h.send_json(res)
        if method == "POST" and arg == "fetch":
            cmd = [sys.executable, "-u", str(SV.PIPE / "stats.py"), "fetch"]
            return h.send_json(SV.submit(SV.Job("stats", "Numbers from Postiz / Instagram / YouTube", cmd)).to_dict())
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
        done, failed = 0, []
        for key in keys[:1000]:
            try:
                delete_video(str(key))
                done += 1
            except Exception as exc:
                failed.append({"key": str(key), "error": str(exc)[:200]})
        return h.send_json({"ok": not failed, "deleted": done, "failed": failed})

    if head == "videos" and method in ("PUT", "DELETE") and len(parts) > 1:
        key = "/".join(parts[1:])
        if method == "DELETE":
            delete_video(key)
            return h.send_json({"ok": True})
        title = str((h.body_json() or {}).get("title") or "").strip()[:120]
        if not title:
            raise ValueError("give the video a name")
        if not video_file(key).exists():          # the video must exist
            raise ValueError("no such video")
        labels = load_labels()
        labels[key] = title
        LABELS_FILE.write_text(json.dumps(labels, indent=1), encoding="utf-8")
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
            out = {"ok": True, "defaults": igpost.defaults(), "posted": igpost.posted(key), "songs": igaudio.songs()}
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
            tmp = SV.ROOT / "build" / f"igpost_{key}.json"
            tmp.parent.mkdir(exist_ok=True)
            tmp.write_text(json.dumps(spec), encoding="utf-8")
            cmd = [sys.executable, "-u", str(SV.PIPE / "igpost.py"), key, "--spec", str(tmp)]
            title = f"Instagram {'trial reel' if spec.get('trial') else 'Reel'}: {video_title(key)}"
            return h.send_json(SV.submit(SV.Job("instagram", title, cmd)).to_dict())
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
            tmp = SV.ROOT / "build" / f"ytpost_{key}.json"
            tmp.parent.mkdir(exist_ok=True)
            tmp.write_text(json.dumps(spec), encoding="utf-8")
            cmd = [sys.executable, "-u", str(SV.PIPE / "ytpost.py"), key, "--spec", str(tmp)]
            return h.send_json(SV.submit(SV.Job("youtube", f"YouTube upload: {video_title(key)}", cmd)).to_dict())
        return h.send_json({"error": "unknown"}, 404)

    if head == "tiktok":                     # 🎵 sending a video to the TikTok inbox as a draft (pipeline/ttpost.py)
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
            elif not TT_CONNECT or q.get("state") != TT_CONNECT.get("state") or time.time() - TT_CONNECT["at"] > 900:
                msg = "This sign-in is out of date - press 🔑 Connect TikTok in the studio again."
            else:
                try:
                    got = ttpost.finish_connect(q.get("code", ""), TT_CONNECT["redirect"], TT_CONNECT["verifier"])
                    ok, msg = True, f"Connected to {got.get('name') or 'your TikTok account'}."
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
                   "pending_max": ttpost.PENDING_MAX}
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
            if (out.get("posted") or {}).get("caption"):     # a draft sent before: the caption that went with it
                out["caption"] = out["posted"]["caption"]
            return h.send_json(out)
        if arg == "post" and method == "POST":
            b = h.body_json()
            key = str(b.get("video") or "")
            if "/" in key or not (SV.OUTPUT / f"{key}.mp4").exists():
                raise ValueError("no such video")
            tmp = SV.ROOT / "build" / f"ttpost_{key}.json"
            tmp.parent.mkdir(exist_ok=True)
            tmp.write_text(json.dumps({"caption": str(b.get("caption") or "")}), encoding="utf-8")
            cmd = [sys.executable, "-u", str(SV.PIPE / "ttpost.py"), key, "--spec", str(tmp)]
            return h.send_json(SV.submit(SV.Job("tiktok", f"TikTok draft: {video_title(key)}", cmd)).to_dict())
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
            tmp = SV.ROOT / "build" / f"fbpost_{key}.json"
            tmp.parent.mkdir(exist_ok=True)
            tmp.write_text(json.dumps(spec), encoding="utf-8")
            cmd = [sys.executable, "-u", str(SV.PIPE / "fbpost.py"), key, "--spec", str(tmp)]
            return h.send_json(SV.submit(SV.Job("facebook", f"Facebook {'Reel' if spec.get('as') == 'reel' else 'video'}: {video_title(key)}", cmd)).to_dict())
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
