"""The local crew (2026-12-31, the user: "does each part, script, prop making, etc have an agent of their own?"): who does which part of a
video, on which model, and the short text put before their prompt.

One table and a few functions, no framework: the order of the work stays in the code that asks. Two settings, both as before until the user
changes them: `ollama.critic_model` ("" = the writer judges too) and `crew.on` (off = no character and no notes in any prompt).
The notes come from what the user already did (videos they approved, props they ticked, findings that are sure); they are worked out again
each time, only the ones the user removed are kept (assets/crew/notes.json, gitignored). They never leave this PC."""
import contextvars
import hashlib
import json
import re
import threading
import time
from pathlib import Path

import settings as S

FILE = Path(__file__).resolve().parent.parent / "assets" / "crew" / "notes.json"
MOST = 5                         # notes a role gets, at most
KEEP_S = 600                     # seconds the found notes are used again
MODELS_S = 60                    # and the list of models
NOTES = "What the user liked before (their taste only: never copy a subject, a joke or a line from it):\n"
ROLES = {                        # role -> name, what they do, who they are (what the AI reads)
    "writer": ("Inky", "Plans and writes the scripts",
               "a warm, quick-witted scriptwriter who likes small everyday trouble, plain words and an ending that surprises"),
    "critic": ("Whiskers", "Picks the best script and reads it like a viewer",
               "a calm, honest script critic who is bored by nice but empty lines and wants every line to earn its place"),
    "props": ("Domino", "Builds props and explainer models, and animations with the writer's model",
              "a careful prop maker who wants a thing to be recognised at one glance from its few simple parts"),
    "director": ("Tango", "Picks the shape of a video and what each line shows",
                 "a clear-headed director who shows what a line is about and never adds anything it doesn't need"),
    "checker": ("Iris", "Looks at the finished pictures", ""),        # no text: the picture checks are asked plainly, small models see worse with more
}
TELL = contextvars.ContextVar("crew_tell", default=None)       # called with "Whiskers is reading 4 drafts" (the server: the job's line)
_LOCK, _SAID, _MODELS, _FOUND, _FAR = threading.Lock(), set(), {}, {}, {}


def model(role, ollama):
    """The model a role works with on this PC, as Settings says it."""
    main = ollama["model"]
    return {"critic": ollama.get("critic_model"), "checker": ollama.get("vision_model"),
            "props": None if ollama.get("design_url") else ollama.get("design_model")}.get(role) or main


def _online(url, name):
    """Does Ollama run this model somewhere else? By its name, else asked: a copy can have any name. No answer = yes."""
    if re.search(r"[:-]cloud$", str(name).strip().lower()):
        return True
    if (url, name) not in _FAR:
        import llm
        try:
            _FAR[url, name] = bool(llm._req(url, "/api/show", {"model": name}, timeout=5).get("remote_host"))
        except Exception:
            return True
    return _FAR[url, name]


def critic(url, writer):
    """The model that judges: ollama.critic_model when this PC has it and runs it itself, else the writer's (said once)."""
    want = str(S.load_settings()["ollama"].get("critic_model") or "").strip()
    if not want or want == writer:
        return writer
    import llm
    at, names = _MODELS.get(url, (0, {}))
    if time.time() - at > MODELS_S:
        try:
            names = {n.lower(): m["name"] for m in llm.list_models(url) for n in (m["name"], m["name"].removesuffix(":latest"))}
        except Exception:
            return writer                                      # no answer: the call itself will say so
        _MODELS[url] = time.time(), names
    got = names.get(want.lower())
    if got and not _online(url, got):
        return got
    if want not in _SAID:
        _SAID.add(want)
        print(f"[crew] the critic's model {want} isn't on this PC - {writer} judges, as before")
    return writer


def working(role, what):
    """Tell whoever listens (the job panel) who is at work."""
    if TELL.get():
        TELL.get()(f"{ROLES[role][0]} ({'the ' + role if role != 'props' else 'props'}) is {what}")


def brief(role, used=""):
    """The text before a role's prompt, "" while the crew is switched off. used: the model that gets it."""
    c = S.load_settings()
    if not (c.get("crew") or {}).get("on") or not ROLES[role][2]:
        return ""
    got = notes(role)
    if got and not _stays_here(role, c, used):
        got = []
    return f"You are {ROLES[role][0]}, {ROLES[role][2]}.\n" + (
        NOTES + "".join(f"- {n}\n" for n in got) if got else "") + "\n"


def unseen(text):
    """A prompt as the logs may keep it: without the notes."""
    return re.sub(re.escape(NOTES) + r"(?:- .*\n)+", "[notes not kept]\n", text) if isinstance(text, str) else text


def _stays_here(role, c, used):
    """Is this role's work done by this PC alone? Else the notes stay out of the prompt."""
    o = c["ollama"]
    big = o.get("design_url") and o.get("big_server") is not False and (role == "props" or o.get("design_scope") == "text")
    import llm
    return not (c.get("ai") or {}).get("cloud") and not big and llm._this_pc(o["url"]) \
        and not any(_online(o["url"], m) for m in {used or model(role, o), o["model"]})


def notes(role):
    """At most MOST notes for a role, without the ones the user removed. None at all when that list can't be read."""
    at, got = _FOUND.get(role, (0, []))
    if time.time() - at > KEEP_S:
        got = [" ".join(re.sub(r"[\[\]]", "", n).split())[:160] for n in _find(role)]
        _FOUND[role] = time.time(), got
    try:
        gone = _removed().get(role) or []
    except (SystemExit, Exception) as exc:
        print(f"[crew] the removed notes can't be read ({exc.__class__.__name__}) - no notes are used")
        return []
    return [n for n in dict.fromkeys(got) if n not in gone][:MOST]


def _removed():
    data = S.read_json(FILE, {}, must=True)
    return {k: v for k, v in data.items() if isinstance(v, list)}


def key(note):
    """A note's short id: its text never goes into a request, so not into the server's log."""
    return hashlib.sha1(note.encode("utf-8")).hexdigest()[:12]


def remove(role, note_id):
    """The user doesn't want this note: it never comes back."""
    note = next((n for n in (notes(role) if role in ROLES else []) if key(n) == note_id), None)
    if note is None:
        raise ValueError("that note isn't there any more")
    with _LOCK:
        data = _removed()
        data[role] = [*(data.get(role) or []), note]
        FILE.parent.mkdir(parents=True, exist_ok=True)
        S.write_json(FILE, data)


def _find(role):
    """What the user already did, as short sentences. A source that can't be read gives none."""
    out = []
    for find in {"writer": (_liked, _proven), "critic": (_liked, _proven), "director": (_staged, _proven), "props": (_ticked,)}.get(role, ()):
        try:
            out += find(role)
        except (SystemExit, Exception) as exc:
            print(f"[crew] some notes couldn't be read ({exc.__class__.__name__})")
    return out


def _approved():
    """The newest method videos the user marked as good, as episodes."""
    import method
    out = []
    for eid in reversed(method.approved() if Path(method.OK_FILE).is_file() else []):
        f = S.ROOT / "episodes" / f"{eid}.json"
        if f.is_file():
            out.append(json.loads(f.read_text(encoding="utf-8-sig")))
    return out[:3]


def _liked(role):
    return [f"They approved the video \"{e['title']}\"" for e in _approved() if e.get("title")]


def _staged(role):
    return [f"They approved a video staged as {str(e['staging']).replace('_', ' ')}" for e in _approved() if e.get("staging")]


def _proven(role):
    """Findings that are `sure`, only while learning is on."""
    import learn
    found, _, active = learn.model()
    dims = ("kind", "staging") if role == "director" else ("hook_style", "length")
    return [f"{learn.DIMS[d]} \"{str(v).replace('_', ' ')}\" does {'better' if e['lift'] > 1 else 'worse'} than their usual video"
            for d in dims for v, e in (found.get(d) or {}).items() if e.get("sure") and e["lift"] != 1] if active else []


def _ticked_name(d):
    return str(d.get("name") or d.get("kind") or "") if d.get("verified") else ""


def _ticked(role):
    """The props the user ticked, the newest first; one note each, so a removed one stays away."""
    import propgen
    out = []
    for f in sorted(propgen.LIB.glob("*.json"), key=lambda f: -f.stat().st_mtime):
        name = S.glance(f, _ticked_name)
        if name:
            out.append(f"They ticked the prop \"{name.replace('_', ' ')}\" as good")
    return out


def people():
    """The crew for the Settings page, the notes as they are now: something marked a minute ago is there."""
    _FOUND.clear()
    o = S.load_settings()["ollama"]
    return [{"role": r, "name": name, "does": does, "model": model(r, o), "notes": [{"id": key(n), "text": n} for n in notes(r)]} for r, (name, does, _) in ROLES.items()]
