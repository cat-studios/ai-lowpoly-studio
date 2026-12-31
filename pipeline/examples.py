"""Example scripts the writer imitates (2026-12-15, the user: "a lot of [past scripts] are good but have small issues
... just need polishing"). Small local models copy a voice far better than they follow rules, so each new script is
written with the 2 closest examples shown.

assets/examples/starters.json - polished scripts from the channel (in the repo).
assets/examples/examples.json - your own list once you edit it on Settings (gitignored; it replaces the starters).
An example: {id, kind (a template id, or a method shape: method.SHAPES), title, script, from (the episode it came from,
optional)}. A shape's own examples are only shown for that shape.
"{co}" in a script = the co-star's name (filled in when shown).
A video made without you, while learning is active, sees your own best scripts before the starters (best())."""
import json
import random
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
DIR = Path(__file__).resolve().parent.parent / "assets" / "examples"
STARTERS, MINE = DIR / "starters.json", DIR / "examples.json"
ENOUGH = 4                        # fewer fitting scripts of a kind: the same ones would come back every time
READS = 4                         # scripts the script editor reads for one video, at most
GOOD = 0.2                        # learn.scores: about 1.2 times your usual video
OLD = re.compile(r"\bdo:|\bappear object\b|\bvanish\b|\bcameras?:")     # the writer before Story mode: words that don't hold together
KEYWORD = re.compile(r"(?i)\bcomment\b.*\bI(?:'|\u2019)?ll (?:send|dm)\b")   # "Comment WORD and I'll send you ..."
_READ = {}                        # (title, script) -> does the script editor call it weak? (story_editor.read, asked once)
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
    """Your list (Settings -> Making videos -> Example scripts): cleaned, ids made unique, written to examples.json."""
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


def _of_kind(kind, title, co_star):
    """Your own list's examples for this kind: only those win over best()."""
    return [e for e in pick(kind, title, co_star=co_star) if e.get("kind") == kind] if MINE.exists() else []


def best(kind, title, co_names=(), idea="", off=(), url="", model="", rng=random):
    """Up to 2 of your own scripts that did clearly better than your usual video, as examples for a video made without you:
    this kind's, English, the same co-star or nobody else talking, another topic, nobody real in it, cleaned like a new
    script, and not weak to the script editor. Those with numbers from two platforms first (one alone is mostly luck).
    [] = today's examples: learning isn't active, it's exploring, under ENOUGH scripts fit, or your own list has two."""
    import learn
    import stats
    import story_editor
    n = 2 - len(_of_kind(kind, title, bool(co_names)))
    if n < 1 or not learn.model()[2] or rng.random() * 100 < learn.cfg()["explore"]:
        return []
    rows = [r for r, score in learn.scores(stats.summary()["rows"])
            if score >= GOOD and r.get("language") == "en" and not r.get("brainrot")]
    rng.shuffle(rows)
    rows.sort(key=lambda r: len(learn._posts(r)) < 2)
    files, fit, out, reads = stats._scripts(), [], [], 0
    for r in rows:
        try:
            got = _fitting(json.loads(files[r["key"]].read_text(encoding="utf-8-sig")), r["key"], kind, title, co_names, idea, off)
        except (SystemExit, Exception):   # its file or its co-star is gone or broken
            continue
        if got and not any(got[k].lower() == e[k].lower() for e in fit for k in ("title", "script")):      # (a remix counts once)
            fit.append(got)
    for e in fit if len(fit) >= ENOUGH else []:
        key = e["title"], e["script"]
        if key not in _READ:
            v = story_editor.read(url, model, e["title"], e["script"].splitlines(), e["chain"], by_crew=True) if reads < READS else None
            reads += 1
            if not v:                     # the AI is off, or enough read for one video
                break
            _READ[key] = v["weak"]
        out += [] if _READ[key] else [e]
        if len(out) == n:
            break
    return out


def _fitting(ep, key, kind, title, co_names, idea, off):
    """This episode's script as an example for best(), or None."""
    import batch
    import desk
    import ideas
    import llm_lines
    import llm_writer
    import method
    import settings as S
    import templates
    own, script, co, made = ep.get("shape") or ep.get("template"), str(ep.get("script") or ""), ep.get("co_stars") or [], ep.get("batch") or {}
    about = lambda *texts: {w.rstrip("s") for w in batch._stems(" ".join(map(str, texts)))}  # noqa: E731  (cat = cats)
    topic = about(title, idea.partition(" - ")[0]) - about(*templates.get(kind)["title_starts"])      # ("Which is better" is no topic)
    if own != kind and {own, kind} != {"story", "mini_story"} or ep.get("feature_test") or made.get("examples") or OLD.search(script) \
            or (ep.get("case_file") or {}).get("kind") == "mystery" or ideas.name_problem(ep["title"]) \
            or topic & about(ep["title"], made.get("topic") or "") or batch.title_fits(title, script) \
            or {s.get("speaker") for s in ep["shots"]} - {None, "", ep.get("character"), *co}:
        return None
    if any(str(e.get("title")).lower() == ep["title"].lower() or key in re.split(r"\W+", str(e.get("from") or "").lower()) for e in load()):
        return None                       # in the list already, polished
    names = [S.load_character(c)["name"] for c in co]
    lines = [ln for ln in script.splitlines() if ln.strip() and not KEYWORD.search(ln)
             and not llm_lines.is_hate(ln) and not llm_lines.is_explicit(ln)]
    ours = re.compile("|".join(rf"\b{re.escape(x)}\b" for x in names) or r"(?!)")          # (your co-star's name is fine)
    if sorted(names) != sorted(co_names) or llm_writer.names_someone(ep["title"]) or any(desk.full_name(ours.sub("friend", ln)) for ln in lines):
        return None
    lines = llm_lines.limit_nya(llm_lines.tidy_writer_lines(lines, people=co_names, bare=("walk_off",))[0])
    lines = llm_lines.drop_off_overlays(llm_lines.limit_cutaways(llm_writer.drop_repeats(lines)), off)
    text = "\n".join(lines)
    if len(lines) < 5 or len(text) > MAX_CHARS:
        return None
    return {"id": key, "kind": kind, "title": ep["title"], "script": text, "chain": bool(templates.wants_game(method.SHAPE_KIND.get(own, own)))}


def note(kind, title, co_name="", own=()):
    """The writer's examples block ("" when there are none). own: best()'s, after your own list's of this kind, before the rest."""
    got = pick(kind, title, co_star=bool(co_name))
    if own:
        mine = _of_kind(kind, title, bool(co_name))
        got = (mine + list(own) + [e for e in got if e not in mine])[:2]
    if not got:
        return ""
    return ("Scripts from this channel that viewers liked - match their voice, line length, rhythm and how each line "
            "leads to the next. Never reuse their topic, jokes or lines:\n"
            + "".join(f"--- \"{e['title']}\"\n{e['script'].replace('{co}', co_name or 'Friend')}\n" for e in got)
            + "---\n")


if __name__ == "__main__":
    assert pick("top_five", "What 5 things do ants make?")[0]["id"] == "bees" if load() else True
    print(note(sys.argv[1] if len(sys.argv) > 1 else "what_if", " ".join(sys.argv[2:]) or "What if cats had jobs?"))
