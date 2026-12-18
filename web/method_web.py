"""
The method in the editor (pipeline/method.py, sub-part E): a clip's job changed by hand, and the "Good method video" button.

Mounted by web/server.py under /api/method:
  GET  /api/method            -> {approved, needed, ready, stagings: {id: [its own places]}, jobs: {job: label}, changeable}
  GET  /api/method/<id>       -> the same + {ok: this one is approved, can: it may be, why: else why not}
  POST /api/method/job        {shots, line, job, title, captions} -> {shots: [that line's shot], note}; writes nothing
                              (the editor keeps it until you save: the unsaved-work and base rules apply)
  POST /api/method/desk       {shots, title, source, desk_news, + mood | ticker} -> {shots, desk_news, serious}:
                              a Desk video's mood (the acting planned again) or ticker (as typed; a card is taken off on the page);
                              nothing asked = only whether the topic is serious (calm only). Writes nothing, like job
  POST /api/method/approve    {id, ok} -> {approved, ok, ...}: only your click; output/method_ok.json (gitignored)
"""
import json

import desk
import method

import server as SV


def _paths():
    return SV.ROOT / "episodes", SV.ROOT / "output", SV.ROOT / "output" / "method_ok.json"


def _video(eid):
    """(the episode or None, its video's time or None)"""
    eps, out, _ = _paths()
    if not SV.ID_RE.fullmatch(str(eid or "")):
        raise ValueError("bad episode id")
    try:
        ep = json.loads((eps / f"{eid}.json").read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        ep = None
    vid = out / f"{SV.slug(eid)}.mp4"
    return ep if isinstance(ep, dict) else None, vid.stat().st_mtime if vid.is_file() else None


def counts(ok):
    return {"approved": len(ok), "needed": method.READY_AFTER, "ready": len(ok) >= method.READY_AFTER,
            "stagings": {st: list(method.STAGING_SETS.get(st, ())) for st in method.READY},
            "jobs": method.JOB_TEXT, "changeable": list(method.CHANGEABLE)}


def one(eid):
    *_, book = _paths()
    ok = method.approved(book)
    ep, made = _video(eid)
    why = ("" if ep and ep.get("template") == "method" and ep.get("staging") and made is not None and made >= method.since(book)
           else "only a video made with the method can be approved" if not ep or ep.get("template") != "method"
           else "direct it again with the method first" if not ep.get("staging")
           else "render it first: only method videos made from now on count")
    return {**counts(ok), "ok": eid in ok, "can": not why or eid in ok, "why": why}


def desk_edit(b):
    shots, news, src = b.get("shots"), b.get("desk_news"), b.get("source")
    if not isinstance(shots, list) or not all(isinstance(s, dict) for s in shots) or not isinstance(news, dict):
        raise ValueError("shots must be a list of shots and desk_news an object")
    title, src = str(b.get("title") or "")[:200], src if isinstance(src, dict) else None
    serious = desk.serious(title, "\n".join(desk._said(s.get("line")) for s in shots))
    news = dict(news)
    if "mood" in b:
        if b["mood"] not in ("calm", "gossip"):
            raise ValueError("the mood is calm or gossip")
        if b["mood"] == "gossip" and serious:
            raise ValueError("a serious topic is always told calm")
        desk.retune(shots, b["mood"], title, src)
        news["mood"] = b["mood"]
    if "ticker" in b:
        news["ticker"] = desk.typed_ticker(b["ticker"])
    return {"shots": shots, "desk_news": news, "serious": serious}


def handle(h, verb, parts):
    *_, book = _paths()
    what = parts[1] if len(parts) == 2 else None
    if verb == "GET" and len(parts) == 1:
        return h.send_json(counts(method.approved(book)))
    if verb == "GET" and what:
        return h.send_json(one(what))
    if verb != "POST" or what not in ("job", "approve", "desk"):
        return h.fail("not found", 404)
    b = h.body_json()
    if not isinstance(b, dict):
        raise ValueError("send an object")
    if what == "approve":
        eid = str(b.get("id") or "")
        if not isinstance(b.get("ok"), bool):
            raise ValueError("ok must be true or false")
        ep, made = _video(eid)
        method.approve(eid, b["ok"], ep, made, book)
        return h.send_json(one(eid))
    if what == "desk":
        return h.send_json(desk_edit(b))
    shots, line = b.get("shots"), b.get("line")
    if not isinstance(shots, list) or not all(isinstance(s, dict) for s in shots) or not isinstance(line, int):
        raise ValueError("shots must be a list of shots and line a number")
    cap = b.get("captions")
    got, note = method.apply_job(shots, line, str(b.get("job") or ""), str(b.get("title") or "")[:200],
                                 cap if isinstance(cap, dict) else None)
    return h.send_json({"shots": got, "note": note})
