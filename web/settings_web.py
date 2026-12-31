"""
Settings: save / reset, Ollama model lists, fonts.

Mounted by web/server.py under /api/settings, /api/ollama, /api/fonts. `h` is the request handler (server.Handler);
server names are read as SV.<name> when a request comes in.
"""
from urllib.parse import urlparse

import fonts
import llm
import settings as S

import server as SV


FONT_CACHE = {}


def handle(h, method, parts):
    head = parts[0]
    arg = parts[1] if len(parts) > 1 else None
    sub = parts[2] if len(parts) > 2 else None

    # ---- AI helpers (Ollama) - optional, synchronous
    if head == "ollama" and arg == "models":
        # Settings -> AI lists the models of the address typed in the box (?url=), before it's saved;
        # /models/big = the big model server's (default: its saved address)
        from urllib.parse import parse_qs
        o = S.load_settings()["ollama"]
        url = (parse_qs(urlparse(h.path).query).get("url")
               or [o.get("design_url") if sub == "big" else o["url"]])[0] or ""
        url = url.strip().rstrip("/")
        if not url:
            return h.send_json({"ok": False, "error": "Type the server's address first", "models": []})
        if "://" not in url:
            url = "http://" + url
        try:
            return h.send_json({"ok": True, "models": llm.list_models(url)})
        except Exception as exc:
            return h.send_json({"ok": False, "error": f"Ollama not reachable at {url} ({exc})", "models": []})

    if head == "examples":               # ✍ Settings -> Making videos -> Example scripts: what the writer imitates (examples.py)
        import examples
        if method == "GET":
            return h.send_json({"examples": examples.load(), "mine": examples.MINE.exists()})
        if method == "PUT":
            return h.send_json({"examples": examples.save((h.body_json() or {}).get("examples")), "mine": True})

    if head == "fonts":                  # scanning the system fonts is slow: do it once per server run
        if "list" not in FONT_CACHE:
            FONT_CACHE["list"] = fonts.list_fonts()
        return h.send_json(FONT_CACHE["list"])

    if head == "settings":
        if method == "GET":
            return h.send_json(S.public_settings())
        if method == "PUT":                  # only what changed, or all of it
            S.patch_settings(h.body_json())
            return h.send_json(S.public_settings())
        if method == "POST" and arg == "reset":
            return h.send_json({"backup": S.reset_settings(), "settings": S.public_settings()})
    return h.fail("unknown API call", 404)
