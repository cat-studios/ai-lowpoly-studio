"""Example scripts the writer imitates (2026-12-15, the user: "a lot of [past scripts] are good but have small issues
... just need polishing"). Small local models copy a voice far better than they follow rules, so each new script is
written with the 2 closest examples shown.

assets/examples/starters.json - polished scripts from the channel (in the repo).
assets/examples/examples.json - your own list once you edit it on Settings (gitignored; it replaces the starters).
An example: {id, kind (a template id, or a method shape: method.SHAPES), title, script, from (the episode it came from,
optional)}. A shape's own examples are only shown for that shape.
"{co}" in a script = the co-star's name (filled in when shown)."""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
DIR = Path(__file__).resolve().parent.parent / "assets" / "examples"
STARTERS, MINE = DIR / "starters.json", DIR / "examples.json"
MAX_CHARS = 1500                  # one example's script, at most


def load():
    """Your list if you've saved one, else the starters."""
    for p in (MINE, STARTERS):
        try:
            data = json.loads(p.read_text(encoding="utf-8-sig"))
            if isinstance(data, list):
                return [e for e in data if isinstance(e, dict) and str(e.get("script") or "").strip()]
        except (OSError, ValueError):
            continue
    return []


def save(items):
    """Your list (Settings -> Example scripts): cleaned, ids made unique, written to examples.json."""
    import settings
    out, seen = [], set()
    for e in items if isinstance(items, list) else []:
        if not isinstance(e, dict) or not str(e.get("script") or "").strip():
            continue
        base = re.sub(r"[^a-z0-9_]+", "_", str(e.get("id") or e.get("title") or "example").lower()).strip("_")[:40] or "example"
        sid, n = base, 2
        while sid in seen:
            sid, n = f"{base}_{n}", n + 1
        seen.add(sid)
        out.append({"id": sid, "kind": str(e.get("kind") or "")[:40], "title": str(e.get("title") or "")[:160],
                    "script": str(e["script"]).strip()[:MAX_CHARS], "from": str(e.get("from") or "")[:200]})
    DIR.mkdir(parents=True, exist_ok=True)
    settings.write_json(MINE, out)
    return out


def _stems(text):
    return {w[:5] for w in re.findall(r"[a-z]{3,}", str(text).lower())}


def pick(kind, title, n=2, co_star=False):
    """The n examples closest to this video: same kind first, then shared title words. An example with a co-star
    ({co}) is only shown when this video has one, and the other way round."""
    import method
    import templates
    want, shapes = _stems(title), set(method.SHAPES) - set(templates.TEMPLATES)
    scored = []
    for e in load():
        duo = "{co}" in e["script"]
        if duo != bool(co_star) or (e.get("kind") in shapes and e.get("kind") != kind):
            continue
        scored.append(((3 if e.get("kind") == kind else 0) + len(want & _stems(e.get("title"))), e))
    scored.sort(key=lambda x: -x[0])
    return [e for _, e in scored[:n]]


def note(kind, title, co_name=""):
    """The writer's examples block ("" when there are none)."""
    got = pick(kind, title, co_star=bool(co_name))
    if not got:
        return ""
    return ("Scripts from this channel that viewers liked - match their voice, line length, rhythm and how each line "
            "leads to the next. Never reuse their topic, jokes or lines:\n"
            + "".join(f"--- \"{e['title']}\"\n{e['script'].replace('{co}', co_name or 'Friend')}\n" for e in got)
            + "---\n")


if __name__ == "__main__":
    assert pick("top_five", "What 5 things do ants make?")[0]["id"] == "bees" if load() else True
    print(note(sys.argv[1] if len(sys.argv) > 1 else "what_if", " ".join(sys.argv[2:]) or "What if cats had jobs?"))
