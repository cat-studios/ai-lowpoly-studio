"""The Skits page's API (pipeline/skit.py). Mounted by web/server.py under /api/skits.

    GET    /api/skits             {main, characters: [{id, name, picture, why ("" = can play), played, bond: {is, kiss} with the main one or null}], note ("" = everything is
                                  installed), skits: [CARD], newest first}
    POST   /api/skits             {idea, with: character id, read, texts: they text each other} -> {key, job}: a new skit; read = only the story, to look at it first. What the two are to each other is looked up (persona.py) and stays in the story
    GET    /api/skits/<key>       {title, scenes: [{where, things, touch: "They hug" or "", lines: [{name, say}]}]}: the story to read
    PUT    /api/skits/<key>       {title, lines: [[text, ...] a scene]}: the user's own words; an empty line goes
    POST   /api/skits/<key>/make  {pictures: true = other ones, same story and voices} -> {key, job}; goes on where it stopped
    DELETE /api/skits/<key>       the story to skits/.trash, with a video as the Videos page deletes it

    CARD = {key, title, idea, read, texts, written, second, weak, why, video, cover, job}

A skit is skits/<key>.json: the idea and who plays from the first moment on, later the story and the lines (skit.py). The idea is
only there: never in a job's command or title, nor in the log. Nothing changes a story while a job works on it.
"""
import random
import sys
import threading
import time

import persona
import settings as S
import skit
import skit_story

import server as SV

MAKE = threading.RLock()     # one start, change or removal at a time: a double tap
BUSY = "This skit is being made right now. Wait until it's done, or stop it first."


def _file(key):
    return SV.ROOT / "skits" / f"{key}.json"


def _read(key):
    """The story; one for a single character may be written by hand, so it's as it will be filmed."""
    story = S.read_json(_file(key), {}) if SV.ID_RE.fullmatch(key) and key.startswith("skit_") else {}
    return {**story, **skit_story.mend(story, story["characters"], lambda *_: {})[0]} if skit.solo(story) and story.get("scenes") else story


def jobs():
    """{key: its newest job}; one that is open counts before a newer one that ended"""
    mine = [j for j in list(SV.JOBS.values()) if j.kind in ("skit", "skit_write")]
    return {j.result.get("skit"): j for j in sorted(mine, key=lambda j: j.status in ("queued", "running"))}


def _free(key):
    job = jobs().get(key)
    if job and job.status in ("queued", "running"):
        raise ValueError(BUSY)


def _why(look, *args):
    """What the job would say if it stopped here; "" = nothing is missing."""
    try:
        look(*args)
    except SystemExit as exc:
        return " ".join(str(exc.code).split())
    return ""


def _about(story):
    """What the list shows of a story (settings.glance)."""
    who = story.get("characters") or []
    return {"title": story.get("title") or "", "idea": story.get("idea") or "", "read": bool(story.get("read")),
            "texts": bool(story.get("texts")), "written": bool(story.get("scenes")), "second": who[1] if len(who) > 1 else "", "weak": bool(story.get("weak")),
            "why": story.get("why") or "", "who": who, "filmed": bool(story.get("shots"))}


def listing():
    cfg, mine, skits, played = S.load_settings(), jobs(), [], set()
    files = [(f, f.stat().st_mtime) for f in (SV.ROOT / "skits").glob("skit_*.json")]
    for f, _ in sorted(files, key=lambda x: -x[1]):
        about, key = S.glance(f, _about), f.stem
        if not about:
            continue
        about = dict(about)
        who, filmed = about.pop("who"), about.pop("filmed")
        played |= set(who) if filmed else set()
        job, video, cover = mine.get(key), SV.OUTPUT / f"{key}.mp4", SV.OUTPUT / f"{key}_cover.jpg"
        skits.append({"key": key, **about, "video": f"/media/{key}.mp4?v={int(video.stat().st_mtime)}" if video.exists() else None,
                      "cover": f"/media/{key}_cover.jpg?v={int(cover.stat().st_mtime)}" if cover.exists() else None,
                      "job": job.to_dict(log_from=10 ** 9) if job and job.status != "done" else None})
    people, bonds = [], persona.bonds(cfg["active_character"])
    for id in S.character_ids():
        picture = S.CHAR_DIR / f"{id}.preview.png"
        people.append({"id": id, "name": S.load_character(id)["name"], "why": _why(skit.player, id, cfg), "played": id in played, "bond": bonds.get(id),
                       "picture": f"/charimg/{id}.preview.png?v={int(picture.stat().st_mtime)}" if picture.exists() else None})
    return {"main": cfg["active_character"], "characters": people, "note": _why(skit.tools), "skits": skits}


def _submit(key, story, auto=False):
    write = bool(story.get("read")) and not story.get("scenes")
    job = SV.submit(SV.Job("skit_write" if write else "skit", f"Skit: {story.get('title') or 'a new story'}",
                           [sys.executable, "-u", str(SV.PIPE / "skit.py"), "write" if write else "make", "--key", key],
                           result={"skit": key, "video": key, **({"auto": True} if auto else {})}))      # (server.idle_info)
    return {"key": key, "job": job.to_dict(log_from=10 ** 9)}


def _can(ids, story=False):
    """Says now what would only stop the job later. story = it's written already, no AI is needed."""
    import llm
    if why := _why(skit.players, ids, S.load_settings()):
        raise ValueError(why)
    if not story and not llm.writer_up():
        raise ValueError(skit.NO_AI)


def start(b, auto=None):
    """auto: only from auto-make, never from a request: {touch}, how it should end. A weak story of these isn't filmed (skit.thrown_out)."""
    idea, other = b.get("idea") or "", b.get("with")
    if not isinstance(idea, str) or not isinstance(other, str) or not other:
        raise ValueError("Pick the second character first.")
    ids = [S.load_settings()["active_character"], other]
    _can(ids)
    bond = persona.bonds(ids[0]).get(other) or {"is": "", "kiss": False}
    with MAKE:
        while _file(key := f"skit_{time.strftime('%y%m%d_%H%M%S')}").exists():
            time.sleep(.2)
        story = {"title": "", "idea": " ".join(idea.split())[:300], "characters": ids, "seed": random.randrange(1, 10 ** 6),
                 "read": bool(b.get("read")), "couple": bond["kiss"], "relation": bond["is"], "texts": bool(b.get("texts")),
                 **({"auto": True, "touch": auto["touch"]} if auto else {})}
        S.write_json(_file(key), story)
        return _submit(key, story, bool(auto))


def make(key, b):
    with MAKE:
        story = _read(key)
        _free(key)
        if story.get("shape"):
            raise ValueError("This skit was made with a command, so it can only be made again that way.")
        _can(story["characters"], bool(story.get("scenes")) or skit.solo(story))           # (a solo needs no AI)
        if b.get("pictures") and story.get("scenes"):
            story["seed"] = random.randrange(1, 10 ** 6)
            S.write_json(_file(key), story)
        return _submit(key, story)


def story_of(story):
    names = dict(zip("ab", (S.load_character(id)["name"] for id in story["characters"])))

    def scene(s):
        things = [t["name"] + (f" “{t['text']}”" if t["text"] else "") for t in s["things"]]
        do, by = (s.get("touch") or {}).get("do"), (s.get("touch") or {}).get("by")
        touch = skit_story.TOUCHES[do].format(by=names[by], other=names["ba"["ab".index(by)]]) if do else ""
        return {"where": f"{s['place'].replace('_', ' ')}, {s['light']}", "things": ", ".join(things), "touch": touch,
                "lines": [{"name": names[x["who"]], "say": x["say"].replace("{a}", names["a"]).replace("{b}", names.get("b", ""))} for x in s["lines"]]}
    return {"title": story["title"], "scenes": [scene(s) for s in story["scenes"]]}


def change(key, b):
    """The user's title and lines into the story. Their words stay as they are (skit_story.mend: "typed")."""
    title, lines = b.get("title"), b.get("lines")
    with MAKE:
        story = _read(key)
        _free(key)
        if not story.get("scenes"):
            raise ValueError("This story isn't written yet.")
        old = [[x["say"] for x in s["lines"]] for s in story_of(story)["scenes"]]
        if not isinstance(title, str) or not isinstance(lines, list) or [len(x) if isinstance(x, list) else -1 for x in lines] != [len(x) for x in old] \
                or not all(isinstance(say, str) for scene in lines for say in scene):
            raise ValueError("This story has changed meanwhile. Reload the page.")
        new = [[" ".join(say.split())[:200] for say in scene] for scene in lines]
        if not any(say for scene in new for say in scene):
            raise ValueError("At least one line has to stay.")
        if new != old:
            for s, had, says in zip(story["scenes"], old, new):
                s["lines"] = [x if say == was else {**x, "say": say} for x, was, say in zip(s["lines"], had, says) if say]
            story.update(typed=True, weak=False, why="")
            story = {**story, **skit_story.mend(story, story["characters"], lambda *_: {})[0]}      # (its things were found when it was written)
        story["title"] = " ".join(title.split())[:60] or story["title"]
        S.write_json(_file(key), story)
    return story_of(story)


def remove(key):
    import videos_web
    with MAKE:
        _free(key)
        if (SV.OUTPUT / f"{key}.mp4").exists():
            videos_web.delete_video(key)
        else:
            videos_web.trash_skit(key)
    return {"ok": True}


def handle(h, method, parts):
    h._logbody = ""                              # the idea and the lines stay out of the server's log
    if not parts[1:] and method == "GET":
        return h.send_json(listing())
    b = h.body_json() if method in ("POST", "PUT") else {}
    b = b if isinstance(b, dict) else {}
    if not parts[1:] and method == "POST":
        return h.send_json(start(b))
    key = parts[1] if len(parts) > 1 else ""
    story = _read(key)
    if not story:
        return h.fail("This skit isn't there any more.", 404)
    if parts[2:] == ["make"] and method == "POST":
        return h.send_json(make(key, b))
    if len(parts) == 2 and method == "GET":
        return h.send_json(story_of(story)) if story.get("scenes") else h.fail("This story isn't written yet.")
    if len(parts) == 2 and method == "PUT":
        return h.send_json(change(key, b))
    if len(parts) == 2 and method == "DELETE":
        return h.send_json(remove(key))
    return h.fail("unknown API call", 404)
