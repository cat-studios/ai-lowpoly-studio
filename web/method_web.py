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
  POST /api/method/case       {shots, title, shape, staging, idea, cta, case_file, + on | signs}
                              -> {case_file, can}: a mystery or yes-or-no video (part 6) on / off, a claim's
                              sign words. Writes nothing, like job
  POST /api/method/approve    {id, ok} -> {approved, ok, ...}: only your click; output/method_ok.json (gitignored)
"""
import functools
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


@functools.lru_cache(1)
def _idea(iid, stamp):
    """An idea by its id; read again only when the ideas file changed (`stamp`): the editor asks on every line edit."""
    import ideas
    return ideas.find(ideas.load(), iid)


def _ideas_stamp():
    import ideas
    try:
        st = ideas.DB.stat()
        return str(ideas.DB), st.st_mtime_ns, st.st_size
    except OSError:
        return None


def case_edit(b):
    """A Case File changed in the editor (part 6, Decision 10): on / off, a claim's two sign words. Checks and returns, writes
    nothing. can = the kind it may be (case_file.kind_of)."""
    import case_file
    import igreply
    shots, cf = b.get("shots"), b.get("case_file")     # (null: none, or taken off; may be turned on again)
    if not isinstance(shots, list) or not all(isinstance(s, dict) for s in shots) or not (cf is None or isinstance(cf, dict)):
        raise ValueError("shots must be a list of shots and case_file an object or null")
    it = (_idea(str(b["idea"]), _ideas_stamp()) if b.get("idea") else None) or {}
    cta = igreply.cta_of({"cta": b.get("cta")})
    can = case_file.kind_of(str(b.get("title") or "")[:200], case_file.idea_text(it), b.get("shape"), b.get("staging"),
                            it.get("where"), (cf or {}).get("kind"))
    cf = dict(cf) if cf else None
    if "on" in b:
        if not isinstance(b["on"], bool):
            raise ValueError("on must be true or false")
        if b["on"] and not can:
            raise ValueError("the Desk never gets a Case File" if b.get("staging") == "desk" else
                             "only a mystery story or a yes-or-no question on the Stage can be a Case File")
        cf = case_file.plan(can, shots, cta) if b["on"] else None
    if "signs" in b and not cf:
        raise ValueError("this video isn't a Case File")
    if "signs" in b:
        got = b["signs"]
        got = [" ".join(str(w).split()).upper() for w in got] if isinstance(got, list) and len(got) == 2 else []
        if cf.get("kind") != "claim" or len(got) != 2 or not all(case_file.SIGN_WORD.fullmatch(w) and len(w) <= 16 for w in got):
            raise ValueError("a yes-or-no video has two sign words, 1-2 words each, letters only")
        cf["signs"] = got
    return {"case_file": cf, "can": can}


def handle(h, verb, parts):
    *_, book = _paths()
    what = parts[1] if len(parts) == 2 else None
    if verb == "GET" and len(parts) == 1:
        return h.send_json(counts(method.approved(book)))
    if verb == "GET" and what:
        return h.send_json(one(what))
    if verb != "POST" or what not in ("job", "approve", "desk", "case"):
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
    if what == "case":
        return h.send_json(case_edit(b))
    shots, line = b.get("shots"), b.get("line")
    if not isinstance(shots, list) or not all(isinstance(s, dict) for s in shots) or not isinstance(line, int):
        raise ValueError("shots must be a list of shots and line a number")
    cap = b.get("captions")
    got, note = method.apply_job(shots, line, str(b.get("job") or ""), str(b.get("title") or "")[:200],
                                 cap if isinstance(cap, dict) else None)
    return h.send_json({"shots": got, "note": note})
