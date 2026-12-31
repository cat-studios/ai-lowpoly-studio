"""
The Ideas page (mounted by web/server.py under /api/ideas; data in pipeline/ideas.py).

    GET    /api/ideas                  -> {ideas, fetched, fetching, regions} (starts a fetch when older than 12 h; not with ?look=1)
    GET    /api/ideas/fresh?n=6        -> {ideas, sources, fetching}: a few new ideas (the editor's 🎲); &look=1 = only what is
                                          there, never starts a fetch (Create's start page)
    POST   /api/ideas/fetch {source?}  -> job: read what's trending now (every source, or one) and add ideas
    POST   /api/ideas {topic, angle?, template?} -> your own idea
    PUT    /api/ideas/<id> {starred?, hidden?}
    POST   /api/ideas/<id>/titles      -> {titles}: video titles from the idea (kept with it)
    POST   /api/ideas/clear            -> {cleared, undo}; POST /api/ideas/restore {list: undo} brings them back
Ideas are never deleted, only hidden.
"""
import sys
from urllib.parse import parse_qs, urlparse


def _running(jobs, source=None):
    """A waiting / running ideas fetch: any (source None), else one for that source or a full one."""
    live = [j for j in jobs.values() if j.kind == "ideas" and j.status in ("queued", "running")]
    if source is None:
        return live[0] if live else None
    return next((j for j in live if getattr(j, "source", "") in ("", source)), None)


def start_fetch(submit, Job, root, jobs, source=""):
    import ideas
    j = _running(jobs, source or "")
    if j:
        return j
    cmd = [sys.executable, "-u", str(root / "pipeline" / "ideas.py"), "fetch"] + ([source] if source else [])
    label = ideas.SOURCES[source][1] if source else ""
    job = Job("ideas", f"Trending video ideas: {label}" if source else "Trending video ideas", cmd)
    job.source = source
    return submit(job)


def _sources_state(ideas):
    """Each source's switch and whether it can run (YouTube needs its key) - for the Ideas page's buttons."""
    import settings as S
    cfg = S.load_settings().get("ideas") or {}
    out = {}
    for k, (switch, _label) in ideas.SOURCES.items():
        if switch:
            out[k] = {"on": bool(cfg.get(switch, True)),
                      "needs": "a YouTube API key in Settings → Making videos → 💡 Ideas & fact check" if k == "youtube" and not cfg.get("youtube_key")
                      else ""}
    return out


def handle(h, method, parts, *, submit, Job, root, jobs):
    import case_file
    import ideas
    arg = parts[0] if parts else ""
    sub = parts[1] if len(parts) > 1 else ""

    if method == "GET" and not arg:
        db = ideas.load()
        if "look" not in parse_qs(urlparse(h.path).query) and ideas.stale() and not _running(jobs):       # old (or none yet): get today's in the background
            start_fetch(submit, Job, root, jobs)
        return h.send_json({"ideas": db["ideas"], "fetched": db.get("fetched", 0), "fetching": bool(_running(jobs)),
                            "regions": ideas.REGIONS, "pulled": db.get("pulled") or {},
                            "fetching_sources": sorted({getattr(j, "source", "") for j in jobs.values()
                                                        if j.kind == "ideas" and j.status in ("queued", "running")}),
                            "source_state": _sources_state(ideas),
                            "sources": {k: label for k, (_switch, label) in ideas.SOURCES.items()}})
    if method == "GET" and arg == "fresh":
        q = parse_qs(urlparse(h.path).query)
        n = max(1, min(30, int((q.get("n") or ["6"])[0])))
        if not q.get("look") and ideas.stale() and not _running(jobs):
            start_fetch(submit, Job, root, jobs)
        return h.send_json({"ideas": [case_file.unnamed(it) or it for it in ideas.fresh(n)], "fetching": bool(_running(jobs)),
                            "sources": {k: label for k, (_switch, label) in ideas.SOURCES.items()}})
    if method == "POST" and arg == "fetch":
        src = str((h.body_json() or {}).get("source") or "")
        if src and (src not in ideas.SOURCES or src in ("mine", "ai")):
            return h.send_json({"error": f"unknown source {src}"}, 400)
        return h.send_json(start_fetch(submit, Job, root, jobs, src).to_dict())
    if method == "POST" and arg == "clear":
        if _running(jobs):
            return h.send_json({"error": "ideas are being fetched - try again when that's done"}, 409)
        n, name = ideas.clear()
        return h.send_json({"cleared": n, "undo": name})
    if method == "POST" and arg == "restore":      # ↩ Undo: {list: the "undo" clear answered}
        return h.send_json({"restored": ideas.put_back(str((h.body_json() or {}).get("list") or ""))})
    if method == "POST" and arg == "generate":     # ✨ Generate ideas: the AI makes some up (no trending source)
        import settings as S
        b = h.body_json() or {}
        db, truth = ideas.load(), ""
        statement = " ".join(str(b.get("statement") or "").split())[:500]     # 💭 whole ideas from a statement
        try:
            if statement:
                made, truth = ideas.from_statement(S.load_settings()["ollama"], statement,
                                                   max(1, min(8, int(b.get("count") or 5))))
            else:
                made = ideas.invent(S.load_settings()["ollama"], max(1, min(12, int(b.get("count") or 8))),
                                    " ".join(str(b.get("theme") or "").split())[:120], [i["topic"] for i in db["ideas"][:60]])
        except (OSError, ConnectionError) as e:          # Ollama off / unreachable (urllib errors are OSErrors)
            return h.send_json({"error": f"The AI isn't reachable - is Ollama running? ({e.__class__.__name__})"}, 503)
        db = ideas.load()                                # it took a while: what was starred meanwhile is kept
        new = [ideas.add(db, it) for it in made]
        ideas.save(db)
        return h.send_json({"ideas": new, "truth": truth})
    if method == "POST" and not arg:
        b = h.body_json() or {}
        topic = " ".join(str(b.get("topic") or "").split())[:80]
        if not topic:
            raise ValueError("write the idea first")
        db = ideas.load()
        it = ideas.add(db, {"topic": topic, "angle": str(b.get("angle") or "")[:200],
                            "template": b.get("template") or "what_if", "source": "mine"})
        it["hidden"] = False
        ideas.save(db)
        return h.send_json(it)

    db = ideas.load()
    it = ideas.find(db, arg)
    if not it:
        return h.fail("no such idea", 404)
    if method == "PUT" and not sub:
        b = h.body_json() or {}
        for k in ("starred", "hidden"):
            if k in b:
                it[k] = bool(b[k])
        ideas.save(db)
        return h.send_json(it)
    if method == "POST" and sub == "titles":
        import llm
        import settings as S
        import templates
        import title_forms
        cfg = S.load_settings()
        o = cfg["ollama"]
        b = h.body_json() or {}
        tpl = templates.get(b.get("template") or it.get("template"))
        char = S.load_character(b.get("character") or cfg["active_character"])
        mine = case_file.unnamed(it)                     # a mystery: titles with our own names (part 6)
        theme = case_file.idea_text(mine or it)
        titles = llm.generate_titles(o["url"], b.get("model") or o["model"], char, theme, 6,
                                     starts=tpl["title_starts"], hint=tpl["title_hint"])
        titles = [t for t in titles if case_file.strip_names(t) == t] if mine else titles     # (a named one: dropped)
        titles = title_forms.mix(titles, b.get("template") or it.get("template"))
        db = ideas.load()                                # (as above: the AI took its time)
        it = ideas.find(db, arg) or it
        it["titles"] = titles
        ideas.save(db)
        return h.send_json({"titles": titles, "idea": it})
    return h.fail("not found", 404)
