"""Choices for videos made without you (idle auto-make, the weekly plan), from the 2026-12-03 review of ~160 of them:

- a regular GUEST now and then (Settings idle/plan `guest_chance`): the one whose role fits the topic (Business Man for
  money, Beach Dude for the ocean...), else any regular - auto-make never brought one in;
- the KIND of video least used lately among the ones that fit the topic (76 of 158 were What if);
- Big sentence text (captions "build") for about every second one (2026-12-16);
- reusing a fitting set instead of making a new one (Settings `new_set_chance`): ~150 new sets in four days;
- another main CHARACTER with her now and then (Settings `co_star_chance`, 2026-12-04): auto-make always sent no
  co-stars, so Duo vibe / Conversation never had a real second character.
"""
import json
import random
import re
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# a regular's role words -> words in a title / topic that call for them
# what each kind of regular is for - ONLY these topics bring them in (the user, 2026-12-14: "Harry the construction
# worker should ONLY be used in videos relating to construction"); a word that's merely nearby ("office" in post
# office, "moon" for an explorer) isn't one
GUEST_TOPICS = {
    "business boss suit office manager": "money stock stocks market bank business boss invest investor investing "
                                         "company companies economy tax taxes rich wealth billionaire ceo meetings",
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
                         "dinner breakfast holiday baby chores dishes laundry leftovers pancakes cake bed pillow "
                         "sheets umbrella umbrellas",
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


def _made(path):
    """When a batch made this episode: the stamp batch.py puts at the end of its name (MMDDHHMM + part). A later save or
    render changes the file's date, not this; the date only gives the year (a December video saved in January)."""
    at = time.localtime(path.stat().st_mtime)
    m = re.search(r"_(\d{8})(\d{1,2})$", path.stem)
    if not m:
        return time.strftime("%Y%m%d%H%M", at), 0
    return f"{at.tm_year - (int(m.group(1)[:2]) > at.tm_mon)}{m.group(1)}", int(m.group(2))


def recent_videos(n=40, folder=None, auto=False, what=None):
    """(kind, Big sentence text?) of the newest videos made from ideas (batch / idle), newest first. A video is saved when
    its render is queued, so the ones still waiting count too. auto: only those made without you, not ideas you picked.
    what(episode): something else of each instead."""
    out = []
    files = sorted((folder or ROOT / "episodes").glob("*.json"), key=_made, reverse=True)
    for f in files[:n * 3]:
        try:
            ep = json.loads(f.read_text(encoding="utf-8-sig"))
        except Exception:
            continue
        if ep.get("idle") or ep.get("batch") and (not auto or ep["batch"].get("auto")):
            out.append(what(ep) if what else (ep.get("template") or "what_if", (ep.get("captions") or {}).get("style") == "build"))
        if len(out) >= n:
            break
    return out


def used_topics(folder=None, n=1000):
    """(kind, topic) of the newest videos made from ideas or a kind's own topics, newest first."""
    out = []
    for f in sorted((folder or ROOT / "episodes").glob("*.json"), key=_made, reverse=True)[:n]:
        try:
            ep = json.loads(f.read_text(encoding="utf-8-sig"))
            out.append((ep.get("template"), ep["batch"]["topic"]))
        except Exception:                # made by hand, or before topics were kept
            continue
    return out


def recent_kinds(n=40, folder=None):
    """The kinds of the newest videos made without you, newest first."""
    return [kind for kind, _ in recent_videos(n, folder)]


# Kinds that never get Big sentence text by themselves: it hides the overlays their script is built on (the POV card, the
# meter and bubbles, the big-text facts, the climbing counter: sentence_text.HUD_OK)
NO_SENTENCES = {"pov", "talk_show", "talk_to_you", "party", "gadget_story"}


def wants_sentences(kind, recent):
    """Big sentence text for this video made without you? When fewer than half of the last ones had it; a kind with a
    caption style of its own takes turns with that one. recent: recent_videos(auto=True)."""
    import templates
    if kind in NO_SENTENCES:
        return False
    if templates.get(kind).get("caption_style"):
        recent = [r for r in recent if r[0] == kind]
    last = [build for _, build in recent[:10]]
    return sum(last) * 2 <= len(last)


def next_kind(kinds, recent, rng=random):
    """A random one of the kinds used fewest times lately (so it isn't a fixed cycle)."""
    kinds, recent = list(kinds), list(recent)
    if not kinds:
        return "what_if"
    low = min(recent.count(k) for k in kinds)
    return rng.choice([k for k in kinds if recent.count(k) == low])


def pick_kind(kinds, recent, rng=random, dim="kind"):
    """A random video's kind (or another trait: dim): one the numbers favour (learn.choose), else / while exploring the
    least used lately."""
    try:
        import learn
        return learn.choose(dim, kinds, rng=rng, fallback=lambda opts: next_kind(opts, recent, rng)) \
            or next_kind(kinds, recent, rng)
    except Exception:
        return next_kind(kinds, recent, rng)


# The length of a video made without you. Seconds = pace x (7 + 3.5 a line), measured on 322 auto-made ones (2026-12-25)
AIMS = (28, 42, 54)                                      # the middle of 20-35 s, of 35-50 s, and just over 50 s
LONG_LINES = {"top_five", "myth_or_fact", "deep_theory"}  # kinds with longer lines: pace 1.25


def learned_lines(kind, lines, company=False, rng=random):
    """(lines to ask for instead of `lines`, why) when the numbers prove a reason (learn: `sure`): that length does worse ->
    the nearest one this kind can carry that doesn't; another does better -> that one. None = the length stays: nothing
    proven, exploring, learning off. company: a co-star is in it."""
    import learn
    import stats
    import templates
    m = learn.model()
    if not m[2] or rng.random() * 100 < learn.cfg()["explore"]:
        return None
    lo, hi = templates.get(kind)["lines"]
    low = lo if kind in templates.LIST_KINDS | {"method"} else max(5, lo - 2)       # (a list needs a line an entry)
    pace = (1.25 if kind in LONG_LINES else 1) * (0.85 if company else 1)
    secs, lift = pace * (7 + 3.5 * lines), lambda s: learn._lean(m[0], "length", stats.length_bucket(s))
    can = {s: n for s in AIMS if low <= (n := round((s / pace - 7) / 3.5)) <= max(hi, 13)}      # (13 = batch.LENGTHS' long)
    top = max(can, key=lift, default=None)
    if top and lift(top) > max(1, lift(secs)):
        to, why = top, f"{_spoken(top)} do better"
    elif lift(secs) < 1 and (ok := [s for s in can if lift(s) >= 1]):
        to, why = min(ok, key=lambda s: abs(s - secs)), f"{_spoken(secs)} do worse"
    else:
        return None
    return None if can[to] == lines else (can[to], f"{'shorter' if can[to] < lines else 'longer'} than planned: your videos {why}")


def _spoken(secs):
    import stats
    name = stats.length_bucket(secs)
    return f"over {name[:-2]}" if name.endswith(" +") else name if name.startswith("under") else f"of {name}"


def recent_stagings(folder=None):
    """The stagings of the newest method videos made without you, newest first."""
    return [st for k, st in recent_videos(folder=folder, auto=True, what=lambda ep: (ep.get("template"), ep.get("staging")))
            if k == "method" and st]


def wants_method(recent):
    """The method for the weekly plan's next video (auto-make takes turns: automake.py)? Only once you approved enough method videos (method.ready), then
    when fewer than half of the last 10 were method ones (recent: kinds, newest first): half and half."""
    import method
    last = list(recent)[:10]
    return last.count("method") * 2 < max(len(last), 1) and method.ready()


def next_staging(recent, rng=random, sourced=False):
    """The staging auto-make asks the next method video for (method.stage takes it when it fits): one the numbers favour,
    else the least used lately (recent: recent_stagings). Together comes with a co-star, never asked for; the desk only
    for an idea with a page of facts (sourced): without one it never fits, and as the least used it was asked for always."""
    import method
    return pick_kind([st for st in method.READY if st != "together" and (sourced or st != "desk")], recent, rng, "staging")


# Which kinds make sense for a topic, by plain rules: the kind its idea came with, a few that work for anything of that
# sort (true things / made-up situations), and the picky ones when the TOPIC says one of their words. Not the angle: "how it
# works" and "human-sized" in it gave a cricket auction and a Venus landing a made-up history of humans.
REAL_KINDS = {"quick_facts", "how_it_works", "myth_or_fact", "top_five", "guess_what", "this_or_that", "deep_theory",
              "cosy_explainer", "party"}
REAL_FITS = {"what_if", "quick_facts", "myth_or_fact", "guess_what", "conversation"}
MADE_UP_FITS = {"what_if", "mini_story", "conversation", "pov"}
SERIOUS = re.compile(
    r"\b(wars?|battles?|army|soldiers?|troops|invasions?|revolutions?|crucifi\w*|expulsions?|jewish|nazis?|holocaust|"
    r"traged\w*|disasters?|accidents?|nuclear|chernobyl|fukushima|meltdown|radi(at|oact)\w*|bomb\w*|explosions?|"
    r"earthquakes?|tsunamis?|floods?|hurricanes?|wildfires?|famine|death|deaths|dead|deadly|died|dies|dying|kill\w*|"
    r"murder\w*|crimes?|criminals?|prisons?|executions?|kidnap\w*|impost[eo]rs?|abuse\w*|suicid\w*|shootings?|terror\w*|"
    r"massacre|genocide|slave\w*|refugees?|skeletal|remains|disease\w*|illness\w*|cancer|seizures?|epilepsy|"
    r"disabilit\w*|healthcare|hospitals?|covid|pandemic|epidemic|plague|despair|crisis|protests?|politic\w*|president)\b", re.I)
# death, illness and accidents SERIOUS doesn't name (it also picks kinds, so it stays as it is), and what only sounds like it
GRIM = re.compile(
    r"\b(drown\w*|bur(y|ied|ials?|ying)|funerals?|graves?|graveyards?|cemeter\w*|coffins?|corpses?|(pass(ed|es|ing)?|gone) away|"
    r"strokes?|heart attacks?|victims?|blood\w*|bleed\w*|bled|crash\w*|shipwreck\w*|fatal\w*|lethal|injur\w*|wound(s|ed)|amputat\w*|"
    r"paraly[sz]ed|coma|tumou?rs?|chemo\w*|dementia|alzheimer\w*|overdos\w*|starved|stabb\w*|strangl\w*|gunshots?|assassinat\w*|"
    r"mourn\w*|grie(f|v\w*)|widow\w*|orphan\w*|miscarriages?|put (him|her) to sleep|life support|didn['\u2019]?t survive)\b", re.I)
_GADGET = r"(batter(y|ies)|phones?|laptops?|computers?|pc|wi-?fi|controllers?|cars?|engines?|toasters?|consoles?|apps?|servers?|internet|tablets?)"
HARMLESS = re.compile(
    rf"\bdead {_GADGET}\b|\b{_GADGET}\W+((is|are|was|just|has|had|already|suddenly|totally)\W+){{0,2}}(died|dead|dies|dying|crash(es|ed|ing)?)\b|"
    r"\b(died|dying|dead|dies|die)\W+(of |from )?(laugh\w*|embarrassment|boredom|cringe)|"
    r"\b(i['\u2019]?m|i am)( \w+)? (dead|dying)\b(?! (of|from)\b)|\bdying to\b|\bto die for\b|"
    r"\bdead (serious|end|ends|tired|inside|weight|simple|easy|wrong|silen\w+|pixels?|skin|center|centre)\b|\bover my dead body\b|\bdrop dead\b|"
    r"\bkill(ing|ed|s)? (it|time|the (vibe|mood)|me)\b|\bkiller (outfit|look|move|deal|app|heels|smile)\b|\b(would|['\u2019]d) kill for\b|"
    r"\bcrash (course|diet)s?\b|\bcrash\w* (on|at) (my|his|her|the|your|a) (\w+['\u2019]s )?(couch|sofa|place|bed|floor)\b|\b(waves?|sugar) crash\w*|"
    r"\bstrokes? of (luck|genius)\b|\bbrush ?strokes?\b|\bgrave mistakes?\b|\bblood (oranges?|moons?)\b|\bbloody (hell|mary)\b|\bburied treasure\b|"
    r"\b(drown\w*|buried) (in|under) (my |the |a |all )*(\w+ )?(laundry|homework|emails?|work|paperwork|dishes|debt|chores|plushies|blankets?|sauce|syrup|cheese)\b|"
    r"\b(pillow|snowball|console|star|flame) wars?\b|\b(question|mystery|it|that|this) remains\b|\bremains (a|an|the|to|un\w+)\b", re.I)


def is_grim(text):
    """Death, illness, war, accidents: nothing to smile at, whatever the kind of video. When unsure: yes."""
    text = HARMLESS.sub(" ", str(text or ""))
    return bool(SERIOUS.search(text) or GRIM.search(text))


SERIOUS_FITS = {"quick_facts", "deep_theory"}       # nothing funny or made up about those
_FOOD = (r"foods?|snacks?|coffee|pizza|paninis?|sandwich(es)?|cakes?|cookies?|rice|tofu|cheese|noodles?|"
         r"soup|bread|candy|ice cream|breakfast|dinners?|")
_WEAR = r"clothes|clothing|fashion|socks?|shoes?|skirts?|dress(es)?|hats?|makeup|hair|skincare|nicknames?|"
_PETS = r"pets?|pupp(y|ies)|puppyhood|kittens?|cats?|dogs?|bunn(y|ies)|hamsters?|"
_PLAY = r"video games?|gaming|gamers?|minecraft|memes?|toys?|plush\w*|"
KIND_WORDS = {kind: re.compile(rf"\b({words})\b", re.I) for kind, words in {
    "top_five": r"(?!\w+ics\b|news\b|series\b)[a-z]{3,}[^aius\W\d]s(?= *$)",              # a topic that is several things ("Christmas traditions")
    "this_or_that": _FOOD + r"vs|versus|comparisons?|rivals?|rivalry",
    "deep_theory": r"minds?|brains?|dreams?|dreaming|time travel|universe|black holes?|reality|memor(y|ies)|"
                   r"conscious\w*|simulation|quantum|deja vu|origins? of life|identity|theor(y|ies)|unknown|mysteries",
    "cosy_explainer": _FOOD + _PETS + r"homes?|kitchens?|sleep|beds?|clean\w*|germs?|skincare|vitamins?|teeth",
    "party": _FOOD + r"drinks?|wine|beer|cocktails?|holidays?|christmas|halloween|easter|birthdays?|traditions?|nightlife",
    "pov": _PETS + r"storms?|thunder\w*|tired|lonely|loneliness|roommates?|exams?|anxiety|frustration|sleep|creepy|spooky",
    "talk_to_you": r"tired\w*|stress\w*|anxiety|anxious|lonel\w*|bored\w*|sleep|nervous|worr(y|ies|ied)|frustration|"
                   r"motivation|confidence|jealous\w*|burnout|comfort|apolog\w*",
    "desktop": r"computers?|pcs?|screens?|internet|online|software|linux|desktops?|coding|code|apps?|servers?|gaming|"
               r"minecraft|wifi|passwords?|browsers?|emails?",
    "walk_talk": _FOOD + _WEAR + r"shopping|selfies?|offices?|schools?|texting",
    "fake_lore": _FOOD + _WEAR + r"memes?|toys?|plush\w*|chairs?|lore",
    "gadget_story": _FOOD + _PETS + r"homes?|kitchens?|sleep|clean\w*|chores|frustration|umbrellas?|lazy",
    "talk_show": _FOOD + _WEAR + _PETS + _PLAY + r"roommates?|sleep|holidays?|christmas|halloween|jokes?|silly|awkward\w*",
    "duo_vibe": r"friends|friendship|best friends?|besties?|roommates?|dancing|nightlife|crush(es)?",
    "couch_date": r"love|romances?|romantic|dating|date night|kiss(es|ing)?|couples?|girlfriends?|boyfriends?|husbands?|"
                  r"wife|crush(es)?|cuddl\w*|relationships?|roommates?|flirt\w*|couch|sofa",
}.items()}


def by_hand(item):
    """The user's own idea, or one whose titles they had written: its kind is theirs."""
    return bool(item.get("titles")) or item.get("source") == "mine"


def fitting_kinds(item):
    """The kinds that make sense for a batch item {topic, angle, template, co_stars, regulars}."""
    import propgen
    import randomvid
    import templates
    own = item.get("template") if item.get("template") in set(templates.TEMPLATES) - templates.INTERNAL else templates.DEFAULT
    if by_hand(item):
        return [own]
    topic = str(item.get("topic") or "")
    real = own in REAL_KINDS
    fits = set(REAL_FITS if real else MADE_UP_FITS)
    # the ideas AI stamps the picky kinds on anything (instant tea as a Couch date); they have topics of their own for that
    if own not in KIND_WORDS or own == "top_five" or KIND_WORDS[own].search(f"{topic}. {item.get('angle') or ''}"):
        fits.add(own)
    fits |= {k for k, rx in KIND_WORDS.items() if rx.search(topic) and (real or k not in REAL_KINDS)}
    if SERIOUS.search(f"{topic}. {item.get('angle') or ''}"):
        fits &= SERIOUS_FITS
    if not (own == "how_it_works" and item.get("starred") and propgen.thing_of(topic)):
        fits.discard("how_it_works")        # its topics are its own: an idea's words name no model ("web security" = a cobweb)
    if not item.get("co_stars"):            # a chat can also be with a regular; a pair needs a main character
        fits -= randomvid.NEEDS_CO_STAR - ({"conversation"} if item.get("regulars") else set())
    return [k for k in templates.TEMPLATES if k in fits - templates.INTERNAL] or ["quick_facts"]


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
    import randomvid
    pool = None
    for it in items:
        if co_star_chance:
            if pool is None:
                pool = co_star_ids() if co_stars is None else list(co_stars)
            c = pick_co_star(100 if it.get("template") in randomvid.NEEDS_CO_STAR else co_star_chance, pool, rng)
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
