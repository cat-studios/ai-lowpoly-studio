"""
Script and title ideas from a local Ollama server. Optional helper: everything can still be
written by hand. Output is plain script lines (with optional [directions]) that go through the
normal auto-director, so the AI never needs to know the JSON format.
"""


import json
import os
import re
import socket
import time
import urllib.error
import urllib.parse
import urllib.request
from functools import lru_cache
from pathlib import Path


DEFAULT_URL = "http://127.0.0.1:11434"


def _req(url, path, payload=None, timeout=300):
    here = _stays_here()
    if here and not _this_pc(url):
        raise LocalOff(NOT_HERE)
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(url.rstrip("/") + path, data=data,
                                 headers={"Content-Type": "application/json"} if data else {})
    # a proxy set in Windows would get even a call to 127.0.0.1
    ask = urllib.request.build_opener(urllib.request.ProxyHandler({})).open if here else urllib.request.urlopen
    with ask(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def list_models(url=DEFAULT_URL):
    tags = _req(url, "/api/tags", timeout=5)
    out = []
    for m in tags.get("models", []):
        fam = (m.get("details") or {}).get("family", "")
        if "embed" in m["name"] or fam in ("nomic-bert", "bert"):
            continue                      # embedding models can't chat
        out.append({"name": m["name"], "size_gb": round(m.get("size", 0) / 1e9, 1),
                    "params": (m.get("details") or {}).get("parameter_size", "")})
    return out


_REMOTE_DOWN = {}          # big text server -> when it last failed (it's tried again after REMOTE_RETRY seconds)
REMOTE_RETRY = 300
# shared by every job (each is its own process): without it every fact check / script job waited the full
# REMOTE_TIMEOUT for a slow big server before using this PC
_DOWN_FILE = Path(__file__).resolve().parent.parent / "build" / "remote_down.json"


def _down_since(big):
    """When the big server last failed (this process or any other job)."""
    t = _REMOTE_DOWN.get(big, 0)
    try:
        t = max(t, float(json.loads(_DOWN_FILE.read_text(encoding="utf-8")).get(big, 0)))
    except Exception:
        pass
    return t


def _mark_down(big, when):
    _REMOTE_DOWN[big] = when
    try:
        d = json.loads(_DOWN_FILE.read_text(encoding="utf-8")) if _DOWN_FILE.exists() else {}
        d[big] = when
        _DOWN_FILE.parent.mkdir(parents=True, exist_ok=True)
        _DOWN_FILE.write_text(json.dumps(d), encoding="utf-8")
    except Exception:
        pass


def _remote_for(url, has_images):
    """(url, model) of the big text server when Settings -> AI sends ALL the AI's writing there
    (ollama.design_scope "text"), else None. Pictures (vision checks) always stay on the main Ollama."""
    if has_images or _stays_here():
        return None
    try:
        import settings as S
        o = S.load_settings()["ollama"]
    except Exception:
        return None
    big = "" if o.get("big_server") is False else str(o.get("design_url") or "").strip()
    if not big or o.get("design_scope") != "text" or url.rstrip("/") != str(o.get("url", "")).rstrip("/"):
        return None
    if time.time() - _down_since(big) < REMOTE_RETRY:
        return None
    model = big_server_model(big, o.get("design_model"))
    if not model:
        _mark_down(big, time.time())
        print(f"[ai] big text server {big} isn't answering (or has no model) - using this PC's Ollama "
              f"for the next {REMOTE_RETRY // 60} min")
        return None
    return big, model


_BIG_MODEL = {}            # big server -> (when asked, the model it uses)
REMOTE_CHECK = 60


def big_server_model(big, wanted=None):
    """The model to use on the big server, whatever it has right now (the user, 2026-11-28: "he swaps models a
    lot"): the model named in Settings only if the server still has it, else the one loaded in its memory
    (/api/ps - it answers fastest), else its newest. None = not answering / no models (-> this PC's Ollama).
    A 4-second look, kept REMOTE_CHECK seconds: when the server was off, every call used to wait 5 minutes first."""
    wanted = str(wanted or "").strip()
    hit = _BIG_MODEL.get(big)
    if hit and time.time() - hit[0] < REMOTE_CHECK and (not wanted or hit[1] == wanted or hit[2]):
        return hit[1]
    try:
        tags = _req(big, "/api/tags", timeout=4).get("models", [])
    except Exception:
        return None
    names = [m.get("name") for m in tags if m.get("name")]
    if not names:
        return None
    if wanted and wanted in names:
        model, auto = wanted, False
    else:
        try:
            loaded = [m.get("name") for m in _req(big, "/api/ps", timeout=4).get("models", []) if m.get("name")]
        except Exception:
            loaded = []
        newest = max(tags, key=lambda m: str(m.get("modified_at") or ""), default={}).get("name") or names[0]
        model, auto = next((n for n in loaded if n in names), newest), True
        if wanted:
            print(f"[ai] the big server has no {wanted} any more - using what it has: {model}")
    _BIG_MODEL[big] = (time.time(), model, auto)
    return model


def _chat_once(url, payload, timeout=300):
    try:
        return _req(url, "/api/chat", payload, timeout=timeout)
    except urllib.error.HTTPError as exc:      # older Ollama / non-thinking models may reject "think"
        if exc.code != 400 or "think" not in payload:
            raise
        payload = {k: v for k, v in payload.items() if k != "think"}
        return _req(url, "/api/chat", payload, timeout=timeout)


OPENROUTER = "https://openrouter.ai/api/v1"
OR_TIMEOUT = 120           # seconds an OpenRouter answer may take before this PC's Ollama does it instead
OR_RETRY = 300             # after a failure (no credit, rate limit, down) OpenRouter is left alone this long
OR_HEADERS = {"X-Title": "Low Poly Studio"}     # shown on openrouter.ai's activity page; nothing about the user


import contextlib
import contextvars

_JOB = contextvars.ContextVar("ai_job", default="text")
HOLD = contextvars.ContextVar("ai_hold", default=None)       # called before this PC's Ollama is asked: gaming mode waits here (web/gaming.py)
_LIMIT = contextvars.ContextVar("ai_limit", default=300)      # seconds this PC's Ollama may take (llm.limit)
JOBS = ("text", "vision", "design")      # writing / picture checks / 3D prop design (Settings -> AI)


@contextlib.contextmanager
def limit(seconds):
    """with llm.limit(60): ... - calls inside wait at most this long for this PC's Ollama."""
    tok = _LIMIT.set(seconds)
    try:
        yield
    finally:
        _LIMIT.reset(tok)


@contextlib.contextmanager
def job(kind):
    """Calls inside count as this kind of AI job (propgen.design_call: "design") for the local / cloud choice."""
    tok = _JOB.set(kind)
    try:
        yield
    finally:
        _JOB.reset(tok)


_ONLY_HERE = contextvars.ContextVar("ai_only_here", default=False)
_HERE_OPEN = []            # one item per open only_here block: a new thread doesn't get the flag above
NOT_HERE = "this may only be shown to this PC's own AI, and Settings (🧠 AI models) names another one"


@contextlib.contextmanager
def only_here():
    """Calls inside go to this PC's Ollama or raise LocalOff, and their pictures aren't kept in the trace (gameplay footage).
    While it's open that is so for every thread of this process: use it in a job, not in the server."""
    tok = _ONLY_HERE.set(True)
    _HERE_OPEN.append(1)
    try:
        yield
    finally:
        _HERE_OPEN.pop()
        _ONLY_HERE.reset(tok)


_UNKEPT = contextvars.ContextVar("ai_unkept", default=False)


@contextlib.contextmanager
def unkept():
    """Of the calls inside the trace keeps only that they happened and their rules, not what was asked or answered (commentary.py)."""
    tok = _UNKEPT.set(True)
    try:
        yield
    finally:
        _UNKEPT.reset(tok)


def _stays_here():
    return _ONLY_HERE.get() or bool(_HERE_OPEN)


class LocalOff(ConnectionError):
    """Local AI is switched off in Settings (an OSError, so callers treat it like Ollama being offline)."""


def ai_cfg():
    try:
        import settings as S
        c = S.load_settings()
    except Exception:
        return {"local": True, "cloud": False}, {}
    return c.get("ai") or {}, c.get("openrouter") or {}


def local_on():
    return (ai_cfg()[0]).get("local", True) is not False


def cloud_model(kind, o):
    """The OpenRouter model for a job: its own pick, else (3D design) the writing model."""
    m = str(o.get(f"{kind}_model" if kind != "text" else "model") or "").strip()
    return m or (str(o.get("model") or "").strip() if kind == "design" else "")


def _openrouter_for(kind):
    """(key, model) when cloud AI is on (Settings -> AI), it does this job, has a key and a model, and that
    model hasn't just failed; else None (local AI does it, as before)."""
    if _stays_here():
        return None
    a, o = ai_cfg()
    key = str(o.get("key") or "").strip()
    model = cloud_model(kind, o)
    if not (a.get("cloud") and key and o.get(kind) and model):
        return None
    if time.time() - _down_since("openrouter:" + model) < OR_RETRY:
        return None
    if over_limit(o):
        _note_capped(o)
        return None
    return key, model


# ---- today's cloud spending (Settings -> AI -> "Most to spend a day"): every job is its own process, so the
# running total lives in a file; the cap switches the cloud off until midnight and local AI does the work
SPEND_FILE = Path(__file__).resolve().parent.parent / "build" / "cloud_spend.json"
_CAPPED_SAID = []


def spend_today():
    """{"day", "spent" (dollars), "calls", "estimated" (calls whose cost OpenRouter didn't report)} for today."""
    today = time.strftime("%Y-%m-%d")
    try:
        d = json.loads(SPEND_FILE.read_text(encoding="utf-8"))
        if d.get("day") == today:
            return d
    except Exception:
        pass
    return {"day": today, "spent": 0.0, "calls": 0, "estimated": 0}


def add_spend(cost, estimated=False):
    d = spend_today()
    d["spent"] = round(float(d.get("spent") or 0) + max(0.0, float(cost or 0)), 6)
    d["calls"] = int(d.get("calls") or 0) + 1
    d["estimated"] = int(d.get("estimated") or 0) + (1 if estimated else 0)
    try:
        SPEND_FILE.parent.mkdir(parents=True, exist_ok=True)
        tmp = SPEND_FILE.with_suffix(f".{os.getpid()}.tmp")
        tmp.write_text(json.dumps(d), encoding="utf-8")
        os.replace(tmp, SPEND_FILE)
    except Exception:
        pass
    return d


def daily_limit(o):
    try:
        return max(0.0, float(o.get("daily_limit") or 0))
    except (TypeError, ValueError):
        return 0.0


def over_limit(o):
    lim = daily_limit(o)
    return lim > 0 and float(spend_today().get("spent") or 0) >= lim


def _note_capped(o):
    if not _CAPPED_SAID:
        _CAPPED_SAID.append(1)
        print(f"[ai] today's cloud AI limit (${daily_limit(o):.2f}) is reached - "
              + ("local AI does the work until midnight" if local_on() else "local AI is off, so no AI until midnight"))


_PRICES = {}


def _price(model):
    """(dollars per prompt token, per completion token) from OpenRouter's public model list - only when a call's own
    cost wasn't reported. Fetched once per process; None when unknown."""
    if not _PRICES:
        try:
            req = urllib.request.Request(OPENROUTER + "/models", headers={"User-Agent": "LowPolyStudio"})
            with urllib.request.urlopen(req, timeout=20) as r:
                for m in json.loads(r.read().decode("utf-8")).get("data") or []:
                    pr = m.get("pricing") or {}
                    _PRICES[m.get("id")] = (float(pr.get("prompt") or 0), float(pr.get("completion") or 0))
        except Exception:
            _PRICES["?"] = None
    return _PRICES.get(model)


def call_cost(r, model):
    """(dollars, estimated?) of one OpenRouter answer: its reported usage cost, else tokens x the model's price."""
    u = r.get("usage") or {}
    if isinstance(u.get("cost"), (int, float)):
        return float(u["cost"]), False
    p = _price(model)
    if p:
        return p[0] * float(u.get("prompt_tokens") or 0) + p[1] * float(u.get("completion_tokens") or 0), True
    return 0.0, True


def _image_url(b64):
    mime = "image/jpeg" if b64.startswith("/9j/") else "image/webp" if b64.startswith("UklGR") else "image/png"
    return {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}}


def openrouter_payload(payload, model):
    """An Ollama /api/chat payload -> OpenRouter's (OpenAI-style) chat request: pictures become data: URLs."""
    msgs = []
    for m in payload.get("messages") or []:
        imgs = m.get("images") or []
        content = ([{"type": "text", "text": m.get("content", "")}] + [_image_url(b) for b in imgs]) if imgs \
            else m.get("content", "")
        msgs.append({"role": m.get("role", "user"), "content": content})
    out = {"model": model, "messages": msgs, "stream": False, "usage": {"include": True},   # = its cost in the answer
           "temperature": float((payload.get("options") or {}).get("temperature", 0.8)),
           # like Ollama's "think": false - a thinking model spent the whole max_tokens thinking and answered
           # nothing ("empty answer (length)"), which sent the next 5 minutes of writing to local AI (2026-12-10)
           "reasoning": {"enabled": False}}
    if payload.get("format") == "json":
        out["response_format"] = {"type": "json_object"}
    cap = (payload.get("options") or {}).get("num_predict")
    if cap:
        out["max_tokens"] = int(cap)
    return out


def _or_post(key, body, timeout=OR_TIMEOUT):
    if _stays_here():
        raise LocalOff(NOT_HERE)
    req = urllib.request.Request(OPENROUTER + "/chat/completions", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}",
                                          **OR_HEADERS})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def openrouter_chat(key, model, payload):
    """Ask OpenRouter; answers in Ollama's shape ({"message": {"content": ...}}) so every caller stays the same."""
    body = openrouter_payload(payload, model)
    try:
        r = _or_post(key, body)
    except urllib.error.HTTPError as exc:          # a model without JSON mode: ask again without it
        if exc.code != 400 or "response_format" not in body:
            raise
        r = _or_post(key, {k: v for k, v in body.items() if k != "response_format"})
    if r.get("error"):
        raise ValueError(str((r["error"] or {}).get("message") or r["error"])[:200])
    cost, est = call_cost(r, model)
    add_spend(cost, est)                           # counted even when the answer turns out empty: it was paid for
    choice = (r.get("choices") or [{}])[0]
    text = (choice.get("message") or {}).get("content") or ""
    if not text.strip():
        raise ValueError(f"empty answer ({choice.get('finish_reason') or 'no reason given'})")
    return {"message": {"content": text}}


def _or_why(exc):
    if isinstance(exc, urllib.error.HTTPError):
        why = {401: "the key isn't valid", 402: "out of credit (top up on openrouter.ai)",
               403: "the key isn't allowed to use this model", 404: "no such model",
               429: "rate limit reached"}.get(exc.code)
        if why:
            return why
    return f"{exc.__class__.__name__}: {str(exc)[:80]}"


def _chat(url, payload, has_images=False):
    """Every AI call, traced for the 🔎 Logs page: what was sent (pictures saved), who answered, the answer, how long."""
    import sys
    t0 = time.time()
    caller = ""
    try:      # the function that asked (generate_script, design_set, look_score...) - skip llm's own helpers
        fr = sys._getframe(1)
        for _ in range(6):
            if fr is None:
                break
            if fr.f_code.co_name not in ("chat", "chat_json", "_chat", "<lambda>", "design_call", "_ask"):
                caller = f"{Path(fr.f_code.co_filename).stem}.{fr.f_code.co_name}"
                break
            fr = fr.f_back
    except Exception:
        pass
    _ROUTE.set(None)
    unseen = _stays_here()          # asked now: a helper thread may answer after the block
    try:
        with only_here() if unseen else contextlib.nullcontext():      # so the whole call stays here then too
            r = _chat_routed(url, payload, has_images)
    except Exception as exc:
        _trace_ai(payload, caller, has_images, t0, unseen, error=f"{exc.__class__.__name__}: {exc}")
        raise
    _trace_ai(payload, caller, has_images, t0, unseen, answer=(r.get("message") or {}).get("content", ""), usage=r.get("usage"))
    return r


_ROUTE = contextvars.ContextVar("ai_route", default=None)


def _unseen(m):
    """A message for the trace with the number of its pictures in their place."""
    n = len(m.get("images") or [])
    return {"role": m.get("role"), "content": m.get("content", "") + (f"\n[{n} pictures seen, not kept]" if n else "")}


def _trace_ai(payload, caller, has_images, t0, unseen, answer=None, error=None, usage=None):
    try:
        import studiotrace
        import crew
        import persona
        route = _ROUTE.get() or {}
        payload = {**payload, "messages": [{**m, "content": persona.unseen(crew.unseen(m.get("content")))} for m in payload.get("messages") or []]}
        if unseen:
            payload = {**payload, "messages": [_unseen(m) for m in payload.get("messages") or []]}
            error = error and re.sub(r"[A-Za-z0-9+/=]{100,}", "[picture]", error)
            for m in payload["messages"]:           # what people say in a recording (gameplay._story) is personal
                m["content"], n = re.subn(r"\bSaid: .*", "Said: [not kept]", m["content"])
                answer = "[not kept]" if n and answer else answer
        if _UNKEPT.get():
            payload = {**payload, "messages": [{"role": m.get("role"), "content": m.get("content") if m.get("role") == "system" else "[not kept]"}
                                               for m in payload.get("messages") or []]}
            answer, error = answer and "[not kept]", error and error.split(":")[0]
        msgs = studiotrace.messages_for(payload)
        user = next((m["content"] for m in reversed(msgs) if m["role"] == "user"), "")
        head = re.sub(r"\s+", " ", str(user))[:80]
        studiotrace.event(
            "ai", f"{caller or 'AI'}: {head}", caller=caller, job_kind="vision" if has_images else _JOB.get(),
            model=route.get("model") or payload.get("model"), where=route.get("where") or "this PC's Ollama",
            fell_back=route.get("fell_back"), seconds=round(time.time() - t0, 1),
            options=payload.get("options"), format=payload.get("format"), messages=msgs, answer=answer,
            error=error, cost=(usage or {}).get("cost") if isinstance(usage, dict) else None)
    except Exception:
        pass


def _note_route(where, model, fell_back=None):
    _ROUTE.set({"where": where, "model": model, "fell_back": fell_back})


def _chat_routed(url, payload, has_images=False):
    """POST /api/chat - on OpenRouter when Settings -> AI sends this kind of call there, else on the big text
    server when it's set up for all writing; whatever fails falls back to `url` (this PC's Ollama, or the big server
    for 3D design) with the caller's own model, so a video never stops because an online service didn't answer."""
    if _stays_here() and (not _this_pc(url) or re.search(r"[:-]cloud$", str(payload.get("model")).strip().lower())):
        raise LocalOff(NOT_HERE)
    kind = "vision" if has_images else _JOB.get()
    orr = _openrouter_for(kind)
    why = ""
    if orr:
        try:
            _note_route("cloud (OpenRouter)", orr[1])
            return openrouter_chat(orr[0], orr[1], payload)
        except (OSError, TimeoutError, ValueError) as exc:
            _mark_down("openrouter:" + orr[1], time.time())
            why = _or_why(exc)
            print(f"[ai] cloud AI ({orr[1]}) failed - {why} - "
                  + (f"using local AI for the next {OR_RETRY // 60} min" if local_on() else "local AI is off"))
    if not local_on():
        capped = ai_cfg()[0].get("cloud") and over_limit(ai_cfg()[1])
        raise LocalOff(f"cloud AI failed ({why}) and local AI is switched off (Settings -> AI -> 🧠 AI models)" if why else
                       "today's cloud AI limit is reached and local AI is switched off (Settings -> AI -> 🧠 AI models)" if capped
                       else "local AI is switched off and cloud AI isn't set up for this job (Settings -> AI -> ☁️ Cloud AI)")
    fell = f"cloud AI ({orr[1]}) failed: {why}" if why else None
    rem = _remote_for(url, has_images)
    if rem:
        p = dict(payload, model=rem[1]) if rem[1] else payload
        try:
            _note_route(f"big server {rem[0]}", p.get("model"), fell)
            return _chat_once(rem[0], p, timeout=REMOTE_TIMEOUT)
        except (OSError, TimeoutError, ValueError) as exc:     # unreachable, no such model, bad answer, too slow
            slow = isinstance(exc, TimeoutError) or "timed out" in str(exc)
            # too slow (a busy 80B model): skip it for longer - every call waited the full time before
            _mark_down(rem[0], time.time() + (REMOTE_SLOW_SKIP - REMOTE_RETRY if slow else 0))
            print(f"[ai] big text server {rem[0]} failed ({exc.__class__.__name__}: {str(exc)[:80]}) - "
                  f"using {url} for the next {(REMOTE_SLOW_SKIP if slow else REMOTE_RETRY) // 60} min")
            fell = f"big server failed: {exc.__class__.__name__}: {str(exc)[:120]}"
    here = _this_pc(url)
    # Ollama also runs models online under any name (a copy, a plain ":latest"); no answer = nothing is sent
    if _stays_here() and _req(url, "/api/show", {"model": payload.get("model")}, timeout=30).get("remote_host"):
        raise LocalOff(NOT_HERE)
    if here and HOLD.get():
        HOLD.get()()
    _note_route("this PC's Ollama" if here else url, payload.get("model"), fell)
    if here:
        payload = {**payload, "options": {**(payload.get("options") or {}), "num_ctx": NUM_CTX}}
    return _chat_once(url, payload, timeout=_LIMIT.get())


def writer_up():
    """Can any AI write text right now? The same way as _chat_routed goes: the cloud (not asked, only set up and not just
    failed), the big server, this PC's Ollama - which needs the writer's model. Only looks: nothing is loaded."""
    if _openrouter_for("text"):
        return True
    if not local_on():
        return False
    try:
        import settings as S
        o = S.load_settings()["ollama"]
        want = str(o.get("model") or "").lower()             # (a name without a tag means :latest)
        return bool(_remote_for(o["url"], False)) or any(
            m["name"].lower() in (want, f"{want}:latest") for m in list_models(o["url"]))
    except Exception:
        return False


REMOTE_TIMEOUT = 120       # seconds a big-server answer may take before this PC's Ollama does it instead
REMOTE_SLOW_SKIP = 1800    # after a too-slow answer the big server is left alone this long


# The longest answer the AI may write (tokens). Production 2026-12-04: the local model (mimo-v2.6:9b) sometimes
# never stops - a title list ran to 15,900 tokens until the 300 s timeout, and Ollama answers one request at a time,
# so every other AI step (titles, scripts, sets) waited behind it and timed out too. The longest real answers (a set
# design, a prop) stay well under this; at ~57 tokens/s it ends a runaway after ~70 s.
MAX_TOKENS = 4096
# What this PC's Ollama keeps in mind (tokens): without it an unset Ollama reads 4,096 and cuts the rest away silently. The
# same for every call: another value loads the model again. Measured 2026-12-17: the longest prompt of 30,000 in the logs
# was about 4,000 tokens, a source of 20,000 characters adds 4,800 (Russian 4,800, Lithuanian 7,100), the answer is MAX_TOKENS.
# shortcut: 20,000 characters of Japanese are 12,900 tokens and fill it nearly alone, raise it when such pages are used.
NUM_CTX = 16384


@lru_cache(maxsize=32)                       # (its own name is looked up once per address)
def _this_pc(url):
    """Is this address the PC we run on: localhost, 127.x, [::1], its own name or its address in the network?"""
    host = (urllib.parse.urlsplit(url if "://" in url else f"//{url}").hostname or "").lower()
    if host in ("localhost", "::1", "0.0.0.0") or re.fullmatch(r"127(?:\.\d+){3}", host):
        return True
    me = socket.gethostname().lower()
    try:
        return bool(host) and (host == me or host in socket.gethostbyname_ex(me)[2])
    except OSError:
        return False


def _options(temperature, max_tokens):
    return {"temperature": float(temperature), "num_predict": int(max_tokens or MAX_TOKENS)}


def chat(url, model, system, user, temperature=0.8, max_tokens=None):
    payload = {"model": model, "stream": False, "think": False,
               "options": _options(temperature, max_tokens),
               "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
    r = _chat(url, payload)
    text = r.get("message", {}).get("content", "")
    return re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()


def chat_json(url, model, system, user, temperature=0.9, images=None, max_tokens=None):
    """Like chat() but asks Ollama for strict JSON and parses it. images: base64 pictures for a vision model."""
    msg = {"role": "user", "content": user}
    if images:
        msg["images"] = images
    payload = {"model": model, "stream": False, "think": False, "format": "json",
               "options": _options(temperature, max_tokens),
               "messages": [{"role": "system", "content": system}, msg]}
    r = _chat(url, payload, has_images=bool(images))
    text = re.sub(r"<think>.*?</think>", "", r.get("message", {}).get("content", ""), flags=re.S).strip()
    m = re.search(r"\{.*\}", text, re.S)
    data = json.loads(m.group(0) if m else text)
    if isinstance(data, list):                 # some models wrap the object in a list
        data = next((d for d in data if isinstance(d, dict)), None)
    if not isinstance(data, dict):             # every caller expects an object: say so instead of crashing later
        raise ValueError(f"the model answered with {type(data).__name__}, not a JSON object")
    return data


# The code lives in these modules; every name is re-exported here, so `llm.anything` keeps working.
import llm_lines  # noqa: E402
import llm_sets  # noqa: E402
import llm_writer  # noqa: E402

for _m in (llm_lines, llm_sets, llm_writer,):
    for _k, _v in vars(_m).items():
        if not _k.startswith("__"):
            globals().setdefault(_k, _v)
del _m, _k, _v


def __getattr__(name):
    """A name the copying above missed: whoever imports llm_writer before llm gets here while llm_writer is still empty."""
    for m in (llm_lines, llm_sets, llm_writer):
        if not name.startswith("__") and name in vars(m):
            return vars(m)[name]
    raise AttributeError(f"module 'llm' has no attribute '{name}'")
