"""Choices for videos made without you (idle auto-make, the weekly plan), from the 2026-12-03 review of ~160 of them:

- a regular GUEST now and then (Settings idle/plan `guest_chance`): the one whose role fits the topic (Business Man for
  money, Beach Dude for the ocean...), else any regular - auto-make never brought one in;
- the KIND of video least used lately (76 of 158 were What if);
- reusing a fitting set instead of making a new one (Settings `new_set_chance`): ~150 new sets in four days;
- another main CHARACTER with her now and then (Settings `co_star_chance`, 2026-12-04): auto-make always sent no
  co-stars, so Duo vibe / Conversation never had a real second character.
"""
import json
import random
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# a regular's role words -> words in a title / topic that call for them
# what each kind of regular is for - ONLY these topics bring them in (the user, 2026-12-14: "Harry the construction
# worker should ONLY be used in videos relating to construction"); a word that's merely nearby ("office" in post
# office, "moon" for an explorer) isn't one
GUEST_TOPICS = {
    "business boss suit office manager": "money stock stocks market bank business boss invest investor investing "
                                         "company companies economy tax taxes rich wealth billionaire ceo",
    "beach surfer surf sailor": "beach ocean oceans sea seas surf wave waves island shark sharks sand summer swim tide "
                                "whale whales coral reef trench octopus octopuses",
    "construction worker builder": "build building buildings built builder house houses brick bricks bridge bridges "
                                   "tower towers skyscraper skyscrapers pyramid pyramids construction road roads crane "
                                   "cranes concrete cement scaffolding bulldozer excavator demolition",
    "dragon creature monster": "dragon dragons myth myths legend legends fantasy magic castle knight monster monsters "
                               "wizard",
    "adventure explorer": "explore explorer explorers expedition jungle adventure adventures mountain mountains treasure "
                          "map desert cave caves pole safari climb climbing",
    "mom mother family": "home family mom mother cook cooking kitchen birthday christmas sleep bedtime school homework "
                         "dinner breakfast holiday baby chores",
}


def _words(text):
    return set(re.findall(r"[a-z]+", str(text or "").lower()))


def guest_fit(text, regulars):
    """The regular whose role fits the title / topic best, else None. A regular named in the text wins."""
    words = _words(text)
    best, score = None, 0
    for a in regulars:
        own = _words(f"{a.get('name', '')} {a.get('role', '')}")
        s = 3 * len(words & (_words(a.get("role", "")) - {"man", "the"}))
        for roles, topic in GUEST_TOPICS.items():
            if own & set(roles.split()):
                s += len(words & set(topic.split()))
        if s > score:
            best, score = a, s
    return best


def pick_guest(text, regulars, chance, rng=random):
    """A regular for a video by chance (0-100 %): only the one who fits the topic - none fits = None (just her, and
    any other people are generic actors). The user, 2026-12-14: Harry the construction worker only in videos about
    construction; before, a topic nobody fitted got any of them."""
    regulars = [a for a in regulars or [] if a.get("id")]
    if not regulars or rng.random() * 100 >= max(0.0, min(100.0, float(chance or 0))):
        return None
    return guest_fit(text, regulars)


def recent_kinds(n=40, folder=None):
    """The kinds of the newest videos made without you (batch / idle), newest first."""
    out = []
    files = sorted((folder or ROOT / "episodes").glob("*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    for f in files[:n * 3]:
        try:
            ep = json.loads(f.read_text(encoding="utf-8-sig"))
        except Exception:
            continue
        if ep.get("batch") or ep.get("idle"):
            out.append(ep.get("template") or "what_if")
        if len(out) >= n:
            break
    return out


def kind_order(kinds, recent):
    """Kinds, the least used lately first (fewest times among the recent videos, then the longest ago; never used =
    first of all); ties keep the given order."""
    def key(k):
        return (recent.count(k), -(recent.index(k) if k in recent else len(recent) + 1))
    return sorted(kinds, key=key)


def next_kind(kinds, recent, rng=random):
    """A random one of the kinds used fewest times lately (so it isn't a fixed cycle)."""
    kinds, recent = list(kinds), list(recent)
    if not kinds:
        return "what_if"
    low = min(recent.count(k) for k in kinds)
    return rng.choice([k for k in kinds if recent.count(k) == low])


def ranked_kinds(kinds, recent, rng=random):
    """Kinds for the ideas of a batch made without you: the least used lately first (variety), or - when your numbers
    say so (learn.py, all but `explore` % of the time) - the best doing first, least used breaking ties."""
    order = kind_order(kinds, recent)
    try:
        import learn
        if learn.model()[2] and rng.random() * 100 >= learn.cfg()["explore"]:
            return learn.rank("kind", order)
    except Exception:
        pass
    return order


def pick_kind(kinds, recent, rng=random):
    """A random video's kind: one the numbers favour (learn.choose), else / while exploring the least used lately."""
    try:
        import learn
        return learn.choose("kind", kinds, rng=rng, fallback=lambda opts: next_kind(opts, recent, rng)) \
            or next_kind(kinds, recent, rng)
    except Exception:
        return next_kind(kinds, recent, rng)


def new_set_roll(chance, rng=random):
    """True when this video gets a NEW set (chance 0-100 %), else it reuses the best fitting one."""
    return rng.random() * 100 < max(0.0, min(100.0, float(chance if chance is not None else 30)))


def co_star_ids(main=None):
    """Your other main characters that can be in a video: a profile with a model file, not `main` (the active one)."""
    import settings as S
    main = main or S.load_settings().get("active_character") or "catgirl"
    out = []
    for cid in S.character_ids():
        if cid == main:
            continue
        try:
            m = S.load_character(cid).get("model") or ""
        except Exception:
            continue
        if m and ((ROOT / m).exists() or Path(m).exists()):
            out.append(cid)
    return out


def pick_co_star(chance, ids, rng=random):
    """One of the other main characters (chance 0-100 %), else None."""
    ids = list(ids or [])
    if not ids or rng.random() * 100 >= max(0.0, min(100.0, float(chance or 0))):
        return None
    return rng.choice(ids)


def plan_items(items, regulars, guest_chance, new_set_chance, rng=random, co_star_chance=0, co_stars=None):
    """Guest and set choices written onto batch items (in place): "regulars": [id] when a regular comes in (a random
    video's own guest card is dropped then), "new_set": False = reuse a set that fits even loosely, "co_stars": [id]
    when another main character is in it (co_stars = the ids to pick from, None = co_star_ids())."""
    pool = None
    for it in items:
        if co_star_chance:
            if pool is None:
                pool = co_star_ids() if co_stars is None else list(co_stars)
            c = pick_co_star(co_star_chance, pool, rng)
            if c:
                it["co_stars"] = [c]
        rnd = it.get("random") or {}
        text = " ".join(str(x) for x in (it.get("topic"), it.get("angle"), " ".join(it.get("titles") or []),
                                          rnd.get("scene")) if x)
        g = pick_guest(text, regulars, guest_chance, rng)
        if g:
            it["regulars"] = [g["id"]]
            if rnd:
                rnd["guest"] = "nobody - just her"
        it["new_set"] = new_set_roll(new_set_chance, rng)
    return items


# ✨ Auto kind of video (Custom Video, the user 2026-12-10): plain rules on the title first, the AI only when none fits
GENERAL_KINDS = ("what_if", "quick_facts", "how_it_works", "mini_story", "deep_theory", "guess_what")
KIND_RULES = (     # (kind, pattern, needs a co-star) - first match wins
    ("top_five", r"^\s*(top|the)?\s*(\d+|three|five|ten)\b.*\b(things|ways|reasons|facts|times|signs|animals|places|"
                 r"foods|types|kinds|best|worst|weirdest|biggest|smallest|ever)\b|\btop\s*\d+\b", False),
    ("myth_or_fact", r"\bmyths?\b|\bmyth or fact\b|\bis it true\b|\b(true|real)\s*\?\s*$|\breally true\b", False),
    ("pov", r"^\s*pov\b", False),
    ("this_or_that", r"^\s*would you rather\b|^\W*\w+(\s\w+)?\s+or\s+\w+(\s\w+)?\W*$|\bwhich is (better|worse)\b", False),
    ("guess_what", r"\bguess\b|\bcan you guess\b", False),
    ("couch_date", r"\b(date night|first date|on a date|cuddl|couch|sofa|kiss)", True),
    ("duo_vibe", r"\b(trippy|vibe|vibing|dance|dancing|psychedelic)\b", True),
    ("conversation", r".", True),
    ("how_it_works", r"^\s*how (does|do|is|are)\b.*\b(work|works|made|built|happen)\b|^\s*how does\b", False),
    ("what_if", r"^\s*what (if|would happen if)\b", False),
    ("deep_theory", r"\b(theory|secretly|conspiracy|nobody talks about|what really|the truth about|dark side)\b", False),
    ("mini_story", r"\b(story|day in the life|once upon|the day (she|i|we)|tried to)\b", False),
    ("quick_facts", r"^\s*(why|what (is|are|makes)|how (many|much|long|big|fast|far|old|hot|cold|deep))\b", False),
)
PICK_KIND = ("Pick the kind of short vertical video that fits this title best. Kinds: what_if (a funny "
             "hypothetical played out), quick_facts (3-5 true surprising facts), how_it_works (how a thing works, step by "
             "step), mini_story (a little story with a twist), deep_theory (a slow eerie theory), guess_what (clues, "
             "then the reveal). Answer JSON: {\"kinds\": [best, second]} using only those ids.")


def kind_for_title(title, co_stars=False, ollama=None, rng=random):
    """(kind id, why) for a title: the first rule that fits, else the AI's two best general kinds (the one your numbers
    favour first - learn.rank), else the least used general kind lately (learning included)."""
    t = str(title or "").strip()
    for kind, rx, co in KIND_RULES:
        if co and not co_stars:
            continue
        if re.search(rx, t, re.I):
            return kind, ("you picked someone to talk with" if kind == "conversation" else "from the title's words")
    if ollama:
        try:
            import llm
            got = llm.chat_json(ollama["url"], ollama["model"], PICK_KIND, t, temperature=0.2, max_tokens=60)
            kinds = [k for k in (got.get("kinds") if isinstance(got, dict) else None) or [] if k in GENERAL_KINDS]
            if kinds:
                try:
                    import learn
                    kinds = learn.rank("kind", kinds[:2])
                except Exception:
                    pass
                return kinds[0], "the AI read the title"
        except Exception:
            pass
    return pick_kind(GENERAL_KINDS, recent_kinds(), rng), "no rule fitted - the one made least lately"
