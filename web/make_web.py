"""
Making a video: the AI writer, directing, scene plans, previews, fact check, variations, remixes,
batches, translations, the 'who and what appears' cards.

Mounted by web/server.py under /api/ai, /api/batch, /api/scenes, /api/autodirect, /api/variation,
/api/remix, /api/factcheck, /api/castcards, /api/preview, /api/translate. `h` is the request handler
(server.Handler); server names are read as SV.<name> when a request comes in.
"""
import contextlib
import json
import re
import shutil
import sys
import uuid

import autodirect
import catalog
import desk
import direct_places
import igreply
import llm
import persona
import settings as S
import source
import templates
import title_forms
import visuals

import server as SV


MAX_BRAINROT_SHOTS = 48                         # brain rot mode's fast cutting: at most this many shots a video


def given_source(src):
    """The page's `source` as source.read() gives one, or None: it comes from a browser, so nothing in it is taken on trust."""
    if not isinstance(src, dict) or not all(isinstance(src.get(k, ""), str) for k in ("url", "title", "text")):
        return None
    text, url = source._tidy(src.get("text", "")), src.get("url", "")
    return {"url": url if re.fullmatch(r"https?://\S{1,2000}", url, re.I) else "",
            "title": " ".join(src.get("title", "").split())[:200], "text": text} if text else None


def method_drops(b):
    """A method story, chat or fake-out isn't rewritten from the idea's page (only from one the user gave)."""
    import factcheck
    return bool(b.get("source_idea")) and b.get("template") == "method" and b.get("shape") not in factcheck.METHOD_SHAPES


MAX_CHECK = 500_000                             # characters: a source is at most 20,000, a script a few hundred words


def check_shape(ep):
    """The shots just directed, as /api/factcheck gets them: refused when they aren't what the page sends."""
    text = lambda d, *keys: all(isinstance(d.get(k), (str, type(None))) for k in keys)  # noqa: E731
    if not isinstance(ep, dict) or not isinstance(ep.get("shots"), list) or not ep["shots"]:
        raise ValueError("direct the shots first")
    if not (text(ep, "title", "template", "script") and isinstance(ep.get("source"), (dict, type(None)))
            and text(ep.get("source") or {}, "url", "title", "text")
            and all(isinstance(s, dict) and text(s, "line", "line_src") for s in ep["shots"])):
        raise ValueError("those shots can't be read")
    data = json.dumps(ep)
    if len(data) > MAX_CHECK:
        raise ValueError("that's too much text to check")
    return data


def drop_checks(build):
    """The folders of checks that were cut off (the server was killed): only those with the file check_folder puts in."""
    for d in build.glob("facts_*"):
        if re.fullmatch(r"facts_[0-9a-f]{12}", d.name) and (d / f"{d.name}.json").is_file():
            shutil.rmtree(d, ignore_errors=True)


@contextlib.contextmanager
def check_folder(p, data):
    """Shots that aren't saved, on disk only while their check runs."""
    drop_checks(p.parent.parent)                # (one check at a time in its lane: any other one is a leftover)
    p.parent.mkdir(parents=True)
    try:
        p.write_text(data, encoding="utf-8")
        yield
    finally:
        shutil.rmtree(p.parent, ignore_errors=True)


def topic_picture(res, title):
    """How it works with no model in its script: a picture of the title's thing (visuals.topic), when there is one to draw."""
    shots = res["shots"]
    if not any(s.get("show") or s.get("visual") for s in shots):
        for k, v in visuals.topic(shots, title, S.load_settings()["ollama"]).items():
            shots[k]["visual"] = v


def direct_script(b, policy, simple):
    """/api/autodirect's directing, also for a remix (code check 2026-12-17: a remix lost its co-stars and Story
    mode's pacing): the co-stars and the names they speak by, the kind's pacing, Story mode (simple), brain rot's
    cutting. b = the page's request or an episode. -> (result, pacing, co-star ids)"""
    co = [str(c) for c in (b.get("co_stars") or []) if str(c)]
    co += autodirect.characters_named(b.get("script", ""), b.get("character") or S.load_settings()["active_character"],
                                      co)
    speakers = {}
    for cid in co:                              # the names a line can start with: "Ethan: ..."
        try:
            for nm in S.speaker_names(S.load_character(cid)) + [cid]:
                speakers.setdefault(nm.lower(), cid)
        except Exception:
            pass
    pace = templates.pacing(b.get("template"), beats_on=bool(int(b.get("beat_words", 4) or 0)))
    staged = None
    if b.get("template") == "method":           # the method: a job per line, one staging, its set and cameras
        import method
        staged = method.stage(b, speakers, S.load_settings()["ollama"], policy,     # (its source's numbers: the desk)
                              source=None if method_drops(b) else given_source(b.get("source")))
        b, pace = {**b, "set": staged["set"]}, staged["kwargs"]
    elif simple:                                  # Story mode: only what the script asks
        pace.update(simple=True, teaser=False, deadpan=False, move_every=0)
    if b.get("brainrot") and pace.get("beat_words"):    # 🧠 brain rot mode: its own (faster) cutting
        br = S.load_settings().get("brainrot") or {}
        pace["beat_words"] = max(1, int(br.get("beat_words", 2)))
        pace["move_every"] = min(pace.get("move_every") or 2, 2)

    pace["avoid"] = autodirect.used_openings(b.get("title"), b.get("script"))      # (the last videos' first moves)

    def run_direct():
        return autodirect.direct(b.get("script", ""), b.get("set", "cafe"), b.get("start"), b.get("cast"),
                                 policy, speakers=speakers, title=b.get("title") or "",
                                 beat_sets=[x for x in (b.get("beat_sets") or [])
                                            if x in catalog.all_sets() or str(x).startswith("new:")] or None,
                                 **pace)
    res = run_direct()
    # brain rot's 2-word cutting made 82 shots of a 50 s video, 71 of them her standing idle (2026-12-03):
    # longer beats until it's at most MAX_BRAINROT_SHOTS
    while b.get("brainrot") and len(res["shots"]) > MAX_BRAINROT_SHOTS and 0 < pace.get("beat_words", 0) < 4:
        pace["beat_words"] += 1
        res = run_direct()
    if b.get("template") != "method":           # (a method fake-out's walk-off; other kinds never had one)
        for sh in res["shots"]:
            sh.pop("walk_off", None)
    if staged:
        try:                                      # (her name: the desk's label)
            her = S.load_character(b.get("character") or S.load_settings()["active_character"])
        except Exception:
            her = {}
        method.finish(res, staged, b.get("title") or "", S.load_settings()["ollama"], character=her)
    if b.get("template") == "how_it_works":
        topic_picture(res, b.get("title") or "")
    res["set"] = b.get("set", "cafe")
    res["co_stars"] = co
    mains = {re.sub(r"[^a-z0-9]+", "_", n).strip("_") for n in speakers}
    for who in [w for w in res.get("cast") or {} if w in mains]:
        res["cast"].pop(who)                     # a co-star is no thing to design (direct: "arrive")
        for sh in res["shots"]:
            if sh.get("events"):
                sh["events"] = [e for e in sh["events"] if e.get("who") != who]
    return res, pace, co


def handle(h, method, parts):
    head = parts[0]
    arg = parts[1] if len(parts) > 1 else None
    sub = parts[2] if len(parts) > 2 else None

    if head == "ai" and method == "POST":
        b, cfg = h.body_json(), S.load_settings()
        b = {**b, "title": title_forms.question(b.get("title"))}      # (what is written and looked up goes by the question)
        o = cfg["ollama"]
        model = b.get("model") or o["model"]
        char = S.load_character(b.get("character") or cfg["active_character"])
        co = [S.load_character(str(c)) for c in (b.get("co_stars") or []) if S.valid_id(str(c))]
        mine, *theirs = persona.notes([char, *co])       # their About texts, with who they are and what they are to each other
        more = lambda p, about: len(about) - len(p.get("about") or "")       # so many letters are new: what cuts an About text cuts later  # noqa: E731
        char = {**char, "about": mine, "own_about": char.get("about") or "", "more": more(char, mine)}
        others = [{"name": p["name"], "about": about, "more": more(p, about), "aliases": S.speaker_names(p)}      # co-stars: the script gives them lines ("Ethan: ...")
                  for p, about in zip(co, theirs)]
        if arg == "fix":                  # 🪄 Make it better: the script rewritten with your note
            import script_fix
            from method import CASE_RULES, claim_rule  # (not "import method": the handler's argument is called method)
            lines = script_fix.improve(o["url"], model, b.get("title") or "", str(b.get("script") or "").splitlines(),
                                       b.get("note"), char, others, templates.get(b.get("template"))["tone"],
                                       chain=bool(templates.wants_game(b.get("template"))), temperature=o["temperature"],
                                       source=((None if method_drops(b) else given_source(b.get("source"))) or {}).get("text", ""),
                                       kind=b.get("template") or "",
                                       bare=("walk_off",) if b.get("template") == "method" and b.get("shape") == "fakeout" else (),
                                       rules={"mystery": CASE_RULES, "claim": claim_rule(b.get("title"))}.get(str(b.get("case")), ""))   # (part 6)
            return h.send_json({"lines": lines, "script": "\n".join(lines)})
        if arg == "source":               # a link or pasted text -> what the script is written from
            try:
                return h.send_json(source.read(b.get("given")))
            except source.Unreadable as exc:
                return h.send_json({"error": str(exc)})
        if arg == "script":
            sets = catalog.all_sets()
            chosen = b.get("set") or ""
            if chosen == "auto":           # pick (or plan) the set from the title first
                chosen, place = autodirect.auto_set(b.get("title"), b.get("scene_policy", "reuse"), o,
                                                   template=b.get("template"))
            if str(chosen).startswith("new:"):       # a ready-made place / game map that fits wins over a new set
                got = autodirect.match_set(chosen[4:], sets, "new")
                chosen = chosen if got.startswith("new:") else got
            if str(chosen).startswith("new:"):
                s = {"name": chosen[4:], "description": chosen[4:], "marks": autodirect.GENERIC_MARKS}
            else:
                s = sets.get(chosen) or next(iter(sets.values()))
            tpl = templates.get(b.get("template"))     # the kind of video: its own rules for the writer
            import actors as AC                            # regulars picked on the Create page: the writer knows them
            regs = [str(r) for r in (b.get("regulars") or []) if re.fullmatch(r"[a-z0-9_]{1,48}", str(r))]
            src = given_source(b.get("source"))
            rules, extras, tools = templates.for_writer(b.get("template"), b.get("title"), b.get("idea"), (src or {}).get("title"))
            extra = " ".join(x for x in (rules, AC.writer_note(regs), b.get("extra", "")) if x)
            br = S.load_settings().get("brainrot") or {}           # 🧠 brain rot mode: the words from its bank
            hook_style = llm.pick_hook_style()                      # recorded on the episode (Stats: which hooks work)
            verdict = {}              # the script editor's: weak + why (batch.py skips those); source = what it was written from; a method video's shape
            import story_editor
            story_editor.LAST.read = False                          # (stays so without Story mode: nobody reads it there)
            lines = llm.generate_script(o["url"], model, b.get("title") or "an ordinary day", char,
                                        {"name": s["name"], "description": s["description"],
                                         "marks": list(s["marks"]), "indoor": direct_places._indoor(chosen, sets)},
                                        lines=int(b.get("lines", 6)), tone=b.get("tone") or tpl["tone"],
                                        extra=extra, temperature=o["temperature"], others=others,
                                        scenes=str(tpl.get("scenes") or b.get("scenes") or "auto"),
                                        explain=b.get("template") == "how_it_works",   # [show:] models only there
                                        brainrot=(llm.pick_brainrot_words(br.get("words"), br.get("words_per_video", 3))
                                                  if b.get("brainrot") else None),
                                        hook_style=hook_style,
                                        facts_first=templates.wants_facts(b.get("template")),
                                        game=templates.wants_game(b.get("template")),
                                        extras=extras,
                                        story=bool((cfg.get("story") or {}).get("simple", True)),
                                        story_tools=tools,
                                        kind=b.get("template") or "",
                                        drafts=int((cfg.get("story") or {}).get("drafts", 4)),
                                        varied=bool((cfg.get("story") or {}).get("varied")), report=verdict,
                                        source=src,
                                        sentences=(b.get("caption_style") or (cfg.get("captions") or {}).get("style")) == "build",
                                        source_idea=bool(b.get("source_idea")),
                                        note=str(b.get("extra") or ""),
                                        learned=bool(b.get("learn")),      # made without you (batch.py)
                                        idea=str(b.get("idea") or ""), idea_where=str(b.get("idea_where") or ""), case=str(b.get("case") or ""))
            if b.get("template") == "how_it_works":
                import propgen
                lines = propgen.only_ready_shows(lines)
            cta = igreply.resolve_cta(b.get("cta"), b.get("title") or "")
            if cta:                       # the keyword ending ("Comment VOLCANO and I'll send you the wallpaper!")
                lines = lines + [igreply.cta_line(cta)]
            if b.get("template") == "method" and b.get("set") == "auto":
                chosen = "auto"            # (a method video's place comes with its staging, when it's directed)
            return h.send_json({"lines": lines, "script": "\n".join(lines), "model": model, "set": chosen,
                                   "hook_style": hook_style, "cta": cta, "read": story_editor.LAST.read, **verdict})
        if arg == "secret":               # what a "text" keyword's DM tells (igreply): {title, script, character, language}
            import dm_secret
            ep = {k: str(b.get(k) or "")[:n] for k, n in (("title", 200), ("script", 20000), ("character", 80), ("language", 10), ("template", 40))}
            ep["source"] = b.get("source")
            ep["cast"] = b["cast"] if isinstance(b.get("cast"), dict) else {}
            return h.send_json({"message": dm_secret.write(ep, ep["title"])})
        if arg == "titles":
            tpl = templates.get(b.get("template")) if b.get("template") else None
            titles = llm.generate_titles(o["url"], model, char, b.get("theme", ""), int(b.get("count", 8)),
                                         starts=tpl and tpl["title_starts"], hint=tpl["title_hint"] if tpl else "")
            return h.send_json({"titles": title_forms.mix(titles, b.get("template")), "model": model})

    if head == "batch" and method == "POST":       # Ideas page: several ideas -> one video each, queued to render
        import ideas as IDB
        b = h.body_json()
        want = [str(x) for x in (b.get("ideas") or [])][:10]
        have = {it["id"]: it for it in IDB.load().get("ideas", [])}
        picked = [have[x] for x in want if x in have]
        if not picked:
            raise ValueError("pick at least one idea")
        spec = {"ideas": [{k: it.get(k) for k in ("id", "topic", "angle", "template", "titles", "source", "url", "where")} for it in picked],
                "length": str(b.get("length") or "medium"), "character": str(b.get("character") or ""),
                "note": str(b.get("note") or "")[:300], "model": str(b.get("model") or ""),
                "regulars": [str(r) for r in (b.get("regulars") or []) if re.fullmatch(r"[a-z0-9_]{1,48}", str(r))],
                "render": True, "base": f"http://127.0.0.1:{SV.SERVER_INFO.get('port', 8765)}",
                "brainrot": bool(b.get("brainrot"))}                  # 🧠 the Create page's checkmark
        f = SV.ROOT / "build" / "series" / f"{SV.stamp()}-batch.json"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(spec), encoding="utf-8")
        cmd = [sys.executable, "-u", str(SV.PIPE / "batch.py"), str(f)]
        return h.send_json(SV.submit(SV.Job("batch", f"{len(picked)} videos from ideas", cmd)).to_dict())

    if head == "autodirect" and method == "POST":
        b = h.body_json()
        b = {**b, "title": title_forms.question(b.get("title"))}
        policy = "new" if b.get("scene_policy") == "new" else "reuse"
        if b.get("set") == "auto" and b.get("template") != "method":   # pick where it starts from the title (the method: its staging)
            b["set"], _place = autodirect.auto_set(b.get("title"), policy, template=b.get("template"))
        res, pace, co = direct_script(b, policy, (S.load_settings().get("story") or {}).get("simple", True))
        if pace.get("simple") or pace.get("camera") == "pov":
            # Story mode: no AI scene / cast guesses on top of the script (2026-12-13: a "tv flies by" and a move to
            # Cloud Road in a batch video). POV videos: they'd take you out of your own eyes
            b = {**b, "scene_ai": False, "cast_ai": False}
        if b.get("scene_ai") and res["shots"]:      # let Ollama spot scene changes + weather/effects
            try:
                o = S.load_settings()["ollama"]
                sets = catalog.all_sets()
                start = sets.get(b.get("set", "cafe"), {"name": str(b.get("set", ""))[4:], "description": ""})
                plan = llm.find_scenes(o["url"], o["model"], [s.get("line", "") for s in res["shots"]],
                                       f"{start.get('name', '')} - {start.get('description', '')}", sets, policy)
                autodirect.add_scene_plan(res, plan, b.get("set", "cafe"), policy)
            except Exception as exc:
                res["scene_note"] = f"AI scene check skipped ({exc.__class__.__name__})"
        if b.get("cast_ai") and res["shots"]:       # let Ollama spot people/things the script brings in
            cfg = S.load_settings()
            try:
                o = cfg["ollama"]
                place = (catalog.all_sets().get(b.get("set", "cafe")) or {}).get("description", "")
                cid = b.get("character") or cfg["active_character"]
                prof = S.load_character(cid)
                char = prof.get("name", "")
                plan = llm.find_cast(o["url"], o["model"], [s.get("line", "") for s in res["shots"]],
                                     char or "the main character", place)
                skip = [cid, *S.speaker_names(prof)]          # never cast the main characters themselves
                for c in co:
                    try:
                        skip += [c, *S.speaker_names(S.load_character(c))]
                    except Exception:
                        skip.append(c)
                autodirect.add_cast_plan(res, plan, skip)
            except Exception as exc:
                res["cast_note"] = f"AI cast check skipped ({exc.__class__.__name__})"
        return h.send_json(res)

    if head == "variation" and method == "POST":   # Videos: 🔁 part 2, or the same idea as another kind of video
        b = h.body_json()
        p = SV.episode_path(b.get("episode"))
        if not p.exists():
            raise ValueError("no such video")
        ep = json.loads(p.read_text(encoding="utf-8-sig"))
        title = ep.get("title") or p.stem.replace("_", " ")
        said = " / ".join(s.get("line", "") for s in ep.get("shots") or [] if s.get("line"))[:500]
        part2 = b.get("mode") != "kind"
        tpl = ep.get("template") if part2 else str(b.get("template") or "")
        if tpl not in templates.TEMPLATES:
            tpl = templates.DEFAULT
        import factcheck
        src = factcheck.given(ep)               # ("new" / "old" are about the first video's script: this one is written from it)
        idea = {"id": None, "topic": title, "template": tpl, "titles": [],
                "given": src and {k: v for k, v in src.items() if k != "how" or v == "found"},
                "angle": ("a follow-up with NEW facts or a new twist on the same topic" if part2
                          else f"the same topic told as a {templates.get(tpl)['name']} video")}
        note = (f"This is PART 2 of the video \"{title}\". Part 1 said: {said}. Don't repeat it - new facts, a "
                "new angle, and a quick nod to part 1 in the first line." if part2 else
                f"This retells the idea of the video \"{title}\" (it said: {said}) in a new form.")
        spec = {"ideas": [idea], "length": str(b.get("length") or "medium"), "note": note, "model": "",
                "character": ep.get("character") if isinstance(ep.get("character"), str) else "",
                "variation_of": {"id": p.stem, "title": title, "mode": "part2" if part2 else "kind"},
                "render": True, "base": f"http://127.0.0.1:{SV.SERVER_INFO.get('port', 8765)}"}
        f = SV.ROOT / "build" / "series" / f"{SV.stamp()}-variation.json"
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(spec), encoding="utf-8")
        label = "Part 2 of" if part2 else f"{templates.get(tpl)['name']} from"
        return h.send_json(SV.submit(SV.Job("batch", f"{label} {title[:40]}",
                                         [sys.executable, "-u", str(SV.PIPE / "batch.py"), str(f)])).to_dict())

    if head == "remix" and arg == "pick" and method == "POST":   # ⚖️ Compare -> ⭐ keep this one
        p = SV.episode_path((h.body_json() or {}).get("episode"))
        ep = json.loads(p.read_text(encoding="utf-8-sig"))
        group = (ep.get("remix") or {}).get("group")
        if not group:
            raise ValueError("not a remix")
        for q in SV.EPISODES.glob("*.json"):
            try:
                e = json.loads(q.read_text(encoding="utf-8-sig"))
            except Exception:
                continue
            if (e.get("remix") or {}).get("group") == group:
                with igreply.EP_LOCK:
                    e = json.loads(q.read_text(encoding="utf-8-sig"))
                    e["remix"]["picked"] = q == p
                    S.write_json(q, e)
        return h.send_json({"ok": True})

    if head == "remix" and method == "POST":       # Videos: 🎛 the same script in another set / look / language
        b = h.body_json()
        p = SV.episode_path(b.get("episode"))
        if not p.exists():
            raise ValueError("no such video")
        src = json.loads(p.read_text(encoding="utf-8-sig"))
        variants = [v for v in (b.get("variants") or []) if isinstance(v, dict) and any(v.values())][:3]
        if not variants:
            raise ValueError("pick at least one change")
        group = (src.get("remix") or {}).get("group") or f"rmx{SV.stamp()}"
        if not src.get("remix"):                   # the original joins the group, so Compare shows it too
            src["remix"] = {"group": group, "of": p.stem, "what": "original"}
            with igreply.EP_LOCK:                  # (on top of what's in the file now: the auto-reply may have saved its secret)
                S.write_json(p, {**json.loads(p.read_text(encoding="utf-8-sig")), "remix": src["remix"]})
        jobs, lost = [], 0
        for n, v in enumerate(variants, 1):
            ep = json.loads(json.dumps(src))
            what = []
            if v.get("set") and v["set"] != ep.get("set"):
                if v["set"] not in catalog.all_sets():
                    raise ValueError(f"no such set: {v['set']}")
                # walks and pointing use the new set's places: direct the same script again there
                res = direct_script({**ep, "set": v["set"], "start": None, "beat_sets": None,
                                     "script": ep.get("script") or "\n".join(s.get("line", "") for s in ep["shots"])},
                                    "reuse", ep.get("simple", (S.load_settings().get("story") or {}).get("simple", True)))[0]
                had = {}                              # the pictures stay with their sentences (as vzCarry in web/js/visuals.js)
                for a, _, text in visuals.lines(src["shots"]):
                    had.setdefault(" ".join(text.split()), []).append(src["shots"][a].get("visual"))
                for a, _, text in visuals.lines(res["shots"]):
                    kept = had.get(" ".join(text.split()))
                    if kept and (visual := kept.pop(0)):
                        shown = res["shots"][a]
                        shown.get("act", shown)["visual"] = dict(visual)      # (under a prop that acts: kept, not shown)
                lost += sum(map(bool, sum(had.values(), [])))        # the script says these lines differently
                ep.update(set=v["set"], start=res["start"], shots=res["shots"], co_stars=res["co_stars"])
                ep["cast"] = {**{w: i for w, i in (ep.get("cast") or {}).items() if not (isinstance(i, dict) and i.get("act"))},
                              **(res.get("cast") or {})}      # (the old shots' prop went with them: act.py)
                ep.pop("dress", None)                 # the old room's things (dress.plan): this room gets its own
                if res.get("dress"):
                    ep["dress"] = res["dress"]
                what.append(catalog.all_sets()[v["set"]].get("name", v["set"]))
            if v.get("look_preset"):
                ep["look_preset"] = v["look_preset"]
                ep.pop("look", None)
                what.append(v["look_preset"])
            if v.get("language") and v["language"] in catalog.LANGUAGES:
                if (ep.get("cta") or {}).get("ai") and v["language"] != src.get("language"):
                    ep["cta"] = {k: v for k, v in ep["cta"].items() if k != "ai"} | {"message": ""}       # its secret is in the old language
                ep["language"] = v["language"]
                what.append(catalog.LANGUAGES[v["language"]].get("name", v["language"]) if isinstance(
                    catalog.LANGUAGES[v["language"]], dict) else v["language"])
            ep["remix"] = {"group": group, "of": src["remix"]["of"], "what": ", ".join(what) or "copy"}
            ep.pop("translations", None) if v.get("language") else None
            if ep.get("language") not in (None, "", "en"):      # her words aren't English now: no ticker, no card meanings
                desk.translated(ep)
            q = SV.EPISODES / f"{p.stem[:50]}_rmx{n}_{SV.stamp()[-6:]}.json"
            q.write_text(json.dumps(ep, indent=2), encoding="utf-8")
            jobs.append(SV.queue_render(q).to_dict())
        return h.send_json({"jobs": jobs, "group": group, "pictures_lost": lost})

    if head == "factcheck" and method == "POST":  # Create page: 🔎 Check facts before the render (factcheck.py)
        b, around = h.body_json(), None
        if not isinstance(b, dict):
            raise ValueError("direct the shots first")
        if b.get("episode") is not None:       # shots just directed, not saved: checked in a folder of their own
            data, name = check_shape(b["episode"]), f"facts_{uuid.uuid4().hex[:12]}"
            p = SV.ROOT / "build" / name / f"{name}.json"
            around = lambda: check_folder(p, data)  # noqa: E731
        else:
            p = SV.episode_path(str(b.get("id") or ""))
            if not p.exists():
                raise ValueError("save the video first")
        import factcheck
        out = factcheck.build_dir(p) / "facts.json"            # the render's own build folder: it reuses this

        def facts_done(job):
            try:
                job.result = json.loads(out.read_text(encoding="utf-8"))
            except Exception:
                job.result = {"status": "error", "error": "no result was written", "claims": []}
        cmd = [sys.executable, "-u", str(SV.PIPE / "factcheck.py"), str(p)] + (["--fix"] if b.get("fix") else [])
        return h.send_json(SV.submit(SV.Job("factcheck", "Fact check", cmd, facts_done, around=around)).to_dict())

    if head == "castcards" and method == "POST":  # Create page: who and what appears, before the render
        import castcards
        ep = (h.body_json() or {}).get("episode") or {}
        if not isinstance(ep.get("shots"), list):
            raise ValueError("direct the shots first")
        return h.send_json({"cards": castcards.cards(ep)})

    if head == "preview" and method == "POST":   # a quick look before the full render (storyboard / rough)
        b = h.body_json()
        p = SV.episode_path(b.get("id"))
        if not p.exists():
            return h.fail("save the episode first", 404)
        kind = b.get("kind") if b.get("kind") in ("rough", "blender") else "storyboard"
        import videos_web
        name, title = SV.slug(p.stem), videos_web.video_title(p.stem)
        cmd = [sys.executable, "-u", str(SV.PIPE / "run_episode.py"), str(p), "--preview", kind]
        if kind == "blender":           # 🧊 built, not rendered, and opened at that shot in the open Blender
            cmd += ["--shot", str(max(0, int(b.get("shot") or 0)))]
            job = SV.Job("preview", f"Open in Blender: {title} shot {int(b.get('shot') or 0) + 1}", cmd,
                         result={"kind": kind, "episode": p.stem})
            return h.send_json(SV.submit(job).to_dict())
        result = ({"video": f"/media/previews/{name}_rough.mp4"} if kind == "rough" else
                  {"storyboard": f"/media/previews/{name}/storyboard.json", "base": f"/media/previews/{name}/"})
        job = SV.Job("preview", ("Rough preview " if kind == "rough" else "Storyboard ") + title, cmd,
                  result=dict(result, kind=kind, episode=p.stem))
        return h.send_json(SV.submit(job).to_dict())

    if head == "translate" and method == "POST":   # Create -> Check translation: every line, English + translated
        import run_episode
        b = h.body_json()
        ep, lang = b.get("episode") or {}, str(b.get("language") or "")
        if lang not in catalog.LANGUAGES or lang == "en":
            raise ValueError("pick a language other than English")
        if not isinstance(ep.get("shots"), list) or not ep["shots"]:
            raise ValueError("direct the shots first")
        cfg = S.load_settings()
        texts = [t for t, _ in run_episode.translation_units(ep, cfg)]
        try:
            mem = run_episode.translations_for(ep, cfg, lang, texts, log=lambda m: None)
        except Exception as exc:
            return h.fail(f"Translating needs Ollama ({exc.__class__.__name__}: {str(exc)[:160]})", 503)
        return h.send_json({"language": lang, "lines": [{"en": t, "out": mem[t]} for t in texts]})
    return h.fail("unknown API call", 404)
