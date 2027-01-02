"""The AI script writer: research on Wikipedia, a plan, two drafts scored in code, a review of the weak lines; plus the
old one-draft polish, translations, titles, series titles and social captions."""
import json
import re
import unicodedata
from collections import Counter
import difflib
from pathlib import Path
import urllib.error
import urllib.parse
import urllib.request

import actors
import catalog
import crew
import direct_lines
import llm
import propwords
import source
import title_forms
from llm_lines import (  # noqa: F401
    HOOK_STYLES, _LINE_HEAD, _clean_lines, brainrot_rule, fix_self_names, limit_nya, limit_cutaways,
    name_rule, pick_hook_style, tidy_writer_lines, writer_system, off_overlays, drop_off_overlays, drop_flat_bars, out_of_ten,
    shorten, hook_rule, free_opening,
    AUDIENCE_RULE, MOVES_NOTE, STATUS_NOTE, is_explicit)


# ---- the writer, in steps (2026-11-28, the user: "better writing with only local models or the big server").
# A small model writes much better when it isn't asked to do everything at once: real facts are looked up first
# (Wikipedia), the story is planned (one short note per line), two drafts are written from the plan and scored in
# code, and only the lines a checking pass finds weak are rewritten.
Q_STOP = set("""what why how when where who which whose is are was were be been being do does did done can could would
will should shall if happen happens happened happening the a an of to in on at for from with by about into your you
yours my me i it its it's this that these those there their they them be really ever every all any some so very most
more much many make makes made like than then just still even also only one would've without""".split())
RESEARCH_DIR = Path(__file__).resolve().parent.parent / "build" / "research"


def _article_text(name):
    """(url, intro + text) of one exact Wikipedia article, or (None, "")."""
    import urllib.parse
    import factcheck
    pages = factcheck._wiki({"prop": "extracts", "explaintext": 1, "exlimit": 1, "redirects": 1,
                             "titles": name}).get("query", {}).get("pages") or [{}]
    pg = pages[0]
    if pg.get("missing") or not pg.get("extract"):
        return None, ""
    return "https://en.wikipedia.org/wiki/" + urllib.parse.quote(pg["title"].replace(" ", "_")), pg["extract"]


def research(title, log=print, url=None, model=None, used=None, brief=False, topic=""):
    """(url, text): true background facts for the title from Wikipedia (an intro + the paragraphs about the title's
    words, up to 3,500 characters), cached per title in build/research/. (None, "") offline or when nothing fits.
    used: a dict that gets the whole article as a source, {"url", "title", "text"} (what a script is checked against).
    brief: the 1,500 characters made-up kinds have always had, word for word.
    topic: the idea's own ("London Underground"): one more article to choose from.
    The model names the article that explains the real subject ("Sun", "Plant nutrition", "Deja vu") - a search on
    the title's words found films and biogas plants; a film / album / company page is never used."""
    import hashlib
    import factcheck
    import grounded
    words = [w for w in re.findall(r"[A-Za-z][A-Za-z'-]+", str(title or "")) if w.lower() not in Q_STOP]
    if not words:
        return None, ""
    # v4: the whole article (2026-12-17), v6: the model picks from a list, v8: a page has to cover the title's own words (made-up kinds keep the old rule)
    topic = " ".join(str(topic or "").split())
    topic = "" if brief or len(topic.split()) > 6 else topic      # (a sentence someone typed is no article and stays here)
    key = hashlib.sha1((("v4 " if brief else "v8 ") + " ".join(words) + (f" | {topic}" if topic else "")).lower().encode("utf-8")).hexdigest()[:14]
    cache = RESEARCH_DIR / f"{key}.json"

    def answer(src):
        if not src["url"]:
            return None, ""
        if used is not None:
            used.update({k: src[k] for k in ("url", "title", "text")})
        return src["url"], src["brief"] if brief else factcheck.relevant(src["text"], str(title), grounded.LIMIT)

    try:
        got = json.loads(cache.read_text(encoding="utf-8"))
        return answer({k: got[k] for k in ("url", "title", "text", "brief")})
    except Exception:
        pass
    try:
        names, sure = [], True
        if url and model:
            try:
                r = llm.chat_json(url, model, "You know Wikipedia well. Name the English Wikipedia articles that explain "
                              "the real-world science or facts behind a video title - the subject itself, never a "
                              "film, book, song or company. Reply with JSON only: {\"articles\": [\"best\", \"second\"]}",
                              f"Title: {title}", 0.2)
                names = [str(x).strip() for x in (r.get("articles") or [])[:2 if brief else 4] if str(x).strip()] \
                    if isinstance(r, dict) else []
                if not brief:                             # "Exoplanet#Exomoon": the part is the better name
                    names = list(dict.fromkeys(p.strip() for x in names for p in reversed(x.split("#")) if p.strip()))
            except Exception:
                names, sure = [], False
        names = list(dict.fromkeys(names + [topic] * bool(topic)))
        url_, text, most = None, "", 1500
        # made-up kinds: its name is in the title, or its intro shares two words: "Airport Mystery - A surreal encounter with
        # a man" got Trompe-l'oeil through "surreal" alone (2026-12-13), and its facts took over
        listed, out, thing = names, set(), ""
        while True:
            if not brief:
                names, said, what = _best_article(url, model, title, listed, out, topic)
                sure, thing = sure and said, what or thing
            for name in names:
                u, t = _article_text(name)
                first = t.split("\n", 1)[0][:300]
                if u and (not brief or _a_subject(name, title, first)
                          and (about_title(name, title) or len(_stems4(title) & _stems4(first)) >= 2)):
                    url_, text = u, t
                    break
            if brief or not url_ or _covers(text, url_, thing, title):
                break
            log(f"  [writer] the page {names[0]} hardly mentions '{thing}' - trying the next")
            listed, url_, text = [thing, *listed], None, ""
            out.add(names[0])
        if not url_:
            u, t = factcheck.article(" ".join(words), str(title), whole=True)
            page = re.sub(r"[_()]", " ", str(u).rsplit("/", 1)[-1])
            if u and about_title(page, title) and not is_explicit(page) and (brief or _covers(t, u, thing, title)) \
                    and (named_in_title(page, title) or not factcheck.NOT_A_SUBJECT_PAGE.search(t.split("\n", 1)[0][:300])):
                url_, text, most = u, t, factcheck.TEXT_LIMIT
        url = url_
    except Exception as exc:
        log(f"  [writer] no facts looked up ({exc.__class__.__name__})")
        return None, ""
    short = re.sub(r"\s+\n", "\n", factcheck.relevant(text, str(title), most))[:1500]
    if len(text) > source.MAX_TEXT:            # what is about the title first, the end of the article goes
        text = "\n".join(dict.fromkeys(factcheck.relevant(text, str(title), grounded.LIMIT).split("\n\n") + text.split("\n")))
    src = {"url": url, "title": urllib.parse.unquote(str(url or "").rpartition("/wiki/")[2]).replace("_", " "),
           "text": source._tidy(text), "brief": short}
    try:
        if url or sure:                        # nothing found because the model didn't answer: ask again next time
            RESEARCH_DIR.mkdir(parents=True, exist_ok=True)
            cache.write_text(json.dumps(src), encoding="utf-8")
    except OSError:
        pass
    if url:
        log(f"  [writer] facts from {url}")
    return answer(src)


def _best_article(url, model, title, names, out=(), topic=""):
    """([the one of these Wikipedia articles the title is about] or [], did the model say which, the title's subject in the
    model's words or ""). out: the ones that turned out not to cover it. topic: the idea's (without it the first underground
    trains still got Steam locomotive, with London Underground in the list, 2026-12-26). The model gets all their first sentences in one
    question: asked about one article at a time it took Steam locomotive for the first underground train. Measured with
    gemma3:12b, 2026-12-17: 61 of 72 lists right instead of 41; on 20 ordinary titles 17, as before."""
    import factcheck
    if not names:
        return [], True, ""
    q = factcheck._wiki({"prop": "extracts", "explaintext": 1, "exintro": 1, "exlimit": "max", "redirects": 1,
                         "titles": "|".join(n.replace("|", " ") for n in names)}).get("query", {})
    moved = {x["from"]: x["to"] for k in ("normalized", "redirects") for x in q.get(k) or []}
    intro, found = {p["title"]: p["extract"].split("\n", 1)[0] for p in q.get("pages") or [] if p.get("extract")}, {}
    for n in names:
        n = moved.get(n, n)
        n = moved.get(n, n)                        # "sun" -> "Sun" -> where that leads
        if n in intro and n not in out and _a_subject(n, title, intro[n][:300]):
            found[n] = intro[n]
    if not found:
        return [], True, ""
    listed, thing = list(found), ""
    try:
        got = llm.chat_json(url, model, "You get a video title and a numbered list of Wikipedia articles. Which ONE is about the thing "
                            "the title asks about - the thing itself, not a wider idea behind it, nor a thing the title only compares "
                            "with or mentions on the way? 0 when none is. Reply with JSON only: {\"asks\": \"<what the title really "
                            "asks about, a few words>\", \"number\": 2, \"thing\": \"<the one thing or being it asks that about, in the title's own words>\"}",
                            f"Title: {title}\n" + (f"The idea behind the video: {topic}\n" if topic else "") + "Articles:\n" + "\n".join(
                                f"{i}. {n}: " + (re.match(r".{40,260}?[.!?](?=\s|$)", t) or re.match(r".{0,260}", t))[0]
                                for i, (n, t) in enumerate(found.items(), 1)), 0.1, max_tokens=120)
        thing, got = got.get("thing"), got.get("number")
        thing = thing.strip() if isinstance(thing, str) else ""
        got = str(got[0] if isinstance(got, list) and len(got) == 1 else got).strip()             # 2, 2.0, "2.", [2] or its name
        same = [i for i, n in enumerate(listed, 1) if n.lower() == got.lower()]
        pick = same[0] if same else int(float(got)) if re.fullmatch(r"\d+(?:\.0*)?", got) and float(got) <= len(listed) else None
    except Exception:
        pick = None
    if pick:
        return [listed[pick - 1]], True, thing
    return [n for n in listed if about_title(n, title)
            or pick is None and len(_stems4(title) & _stems4(found[n][:300])) >= 2][:1], pick is not None, thing         # no answer: the old rule


# words of a title that no page has to have: numbers and what only asks ("the fifty euro note", "the real reason")
NO_SUBJECT = set("""one two three four five six seven eight nine ten eleven twelve fifteen twenty thirty forty fifty sixty seventy eighty ninety
hundred thousand million billion first second third last next new old oldest best worst biggest smallest longest fastest most real true actual secret surprising strange weird
look looks looked work works worked reason reasons thing things kind kinds type types way ways name names named called call origin history story
meaning mean means fact facts difference people""".split())


def _covers(text, page, thing, title):
    """Does the page (its text and address) cover the title's subject? Every word of it in the first paragraph or three times or
    more, or the page is another name of it. The one Wikipedia page of a video about bird droppings was Ammonia, with birds twice
    in 57,000 characters, and one about underground trains got Steam locomotive: trains everywhere, "underground" found in "under"
    (2026-12-25). thing: the subject as the model took it out of the title; none of it there = can't tell, so yes."""
    from visuals import _forms                     # whole words, one or many: birds ~ bird, mice ~ mouse
    ones = lambda s: re.findall(r"[a-z]{3,}", s.lower())      # noqa: E731
    asked = set().union(*map(_forms, ones(title)))
    words = [_forms(w) for w in dict.fromkeys(ones(str(thing))) if w not in Q_STOP | NO_SUBJECT and _forms(w) & asked]
    first, whole = Counter(ones(text.split("\n", 1)[0])), Counter(ones(text))
    said = lambda have, w: sum(n for t, n in have.items() if _forms(t) & w)      # noqa: E731
    return all(said(first, w) or said(whole, w) >= 3 for w in words) or _article_text(thing)[0] == page


def _a_subject(name, title, first):
    """Not a page about a film, a company and the like, unless the title names it, nor an explicit one."""
    import factcheck
    return (named_in_title(name, title) or not factcheck.NOT_A_SUBJECT_PAGE.search(first)) and not is_explicit(f"{name} {first}")


def about_title(name, title):
    """Every word of the article's name is in the title ("Sperm whale", "Banana"). One shared word isn't enough: half
    of one night's lookups were something else, and the script was built on them - "hatched" got Senator Orrin Hatch,
    "acts like a wife" The Good Wife, "fake gold" Fake nude photography (production 2026-12-15)."""
    name = urllib.parse.unquote(str(name))
    if re.search(r"(?:film|episode|album|song|series|novel|band|character|ship|game|comics?|singer)\)$", name.strip()):
        return False                                     # "Backwards (Red Dwarf episode)", "Junk (ship)"
    n = _stems4(re.sub(r"\s*\([^)]*\)", "", name))
    return bool(n) and n <= _stems4(title)


def _stems4(s):
    """The words of 3+ letters that say something, cut to 4 letters (sky ~ sky, purring ~ purr)."""
    return {w[:4] for w in re.findall(r"[a-z]+", str(s).lower()) if len(w) > 2 and w not in Q_STOP}


def named_in_title(name, title):
    """True when every word of an article's name is in the title ("John Lennon" in "What if John Lennon never
    existed?"): then a singer / band / film page IS the subject, not a wrong hit. Only when the title writes it as a
    NAME (capitals, not its first word; a one-word name not in a Title Case title): "Retro (2025 film)" was taken for
    "Why do screens change to match retro moods?" - a Linux desktop idea told as facts about a Tamil film (2026-12-15)."""
    name = re.sub(r"\s*\([^)]*\)", "", str(name))       # "Retro (2025 film)" -> Retro
    ws = re.findall(r"[a-z0-9]+", name.lower())
    if not ws or not all(re.search(rf"\b{re.escape(w)}\b", str(title).lower()) for w in ws):
        return False
    tw = re.findall(r"[A-Za-z0-9][\w'-]*", str(title))[1:]
    capped = {t.lower() for t in tw if t[:1].isupper() or t[:1].isdigit()}
    if not all(w in capped for w in ws):
        return False
    return len(ws) > 1 or names_someone(title)


def names_someone(title):
    """The title names a real person / band / place / thing ("What if John Lennon never existed?"): capitalised
    words after the first one - in a Title Case title only a run of two or more. Made-up kinds look those up too
    (the user, 2026-12-12: the Lennon fake lore knew nothing about him and wrote "the world thinks he's dead")."""
    ws = re.findall(r"[A-Za-z][\w'-]*", str(title or ""))[1:]
    caps = [bool(w[:1].isupper() and w.lower() not in Q_STOP) for w in ws]
    if not title_case(title):
        return any(caps)
    return any(a and b for a, b in zip(caps, caps[1:]))


def title_case(title):
    """Title Case: 60 % or more of the words longer than 3 letters after the first one start with a capital."""
    long_ws = [w for w in re.findall(r"[A-Za-z][\w'-]*", str(title or ""))[1:] if len(w) > 3]
    return bool(long_ws) and sum(w[:1].isupper() for w in long_ws) / len(long_ws) >= 0.6


def topic_share(plan, title, facts=""):
    """How much of the plan is about the title: the share of beats sharing a word with the title (or a name from
    the facts), or pointing back at it (he / she / it / they). The Lennon plan was 3 of 10 - a jar of his nose."""
    import factcheck
    beats = (plan or {}).get("beats") or []
    if not beats:
        return 1.0
    keys = factcheck._keywords(" ".join(w for w in re.findall(r"[A-Za-z0-9']+", str(title)) if w.lower() not in Q_STOP))
    keys |= factcheck._keywords(" ".join(re.findall(r"\b[A-Z][a-z]{3,}", str(facts)[:600])))
    back = re.compile(r"\b(he|him|his|she|her|it|its|they|them|their)\b", re.I)
    on = [b for b in beats if factcheck._keywords(str(b)) & keys or back.search(str(b))]
    return len(on) / len(beats)


OFF_TOPIC = 0.5        # under half the beats about the title = plan it once more


def plan_script(url, model, title, character, lines, tone, extra="", facts="", temperature=0.5, others=None,
                visual=True, game=True):
    """The story before the words: {"answer", "beats": [one note per line], "punchline"} or None.
    game: also the one-sentence game, the story in so/but sentences, the ending (asked BEFORE the beats: written
    first) and the over-the-top middle (game_rule) - off for the list kinds (Top 5, quick facts...).
    others: co-stars ([{"name"}]) - each beat names who says it and they get about half the lines (the plan was one
    character's, so a co-star never spoke: production Duo vibe test, 2026-12-03)."""
    import grounded
    import method
    n = int(lines)
    names = [str(o.get("name")) for o in (others or []) if isinstance(o, dict) and o.get("name")]
    me = character.get("name") or "the character"
    cast_rule = ("" if not names else
                 f"This video has {len(names) + 1} characters: {me} and {', '.join(names)}. They talk to EACH OTHER "
                 f"(and sometimes to the viewer). Start every beat with who says it ('{me}: ...' or "
                 f"'{names[0]}: ...'); {', '.join(names)} {'says' if len(names) == 1 else 'say'} about half of the "
                 "beats, taking turns. They are in it from the start - not 'new people'.\n")
    system = ("You plan the story of a short vertical video (a Reel) where "
              + ("animated characters talk" if names else "one animated character talks to the camera")
              + ". Before anything is written, decide WHAT happens, line by line.\n" + cast_rule
              + (game_rule(n, chain=game == "chain", what_if=bool(re.match(r"\s*what if\b", str(title), re.I)))
                 if game else "") + loop_rule(n, game) + NO_ROLES +
              "Every beat follows from the one before (cause -> effect, or the next step of the answer) and stays on "
              "the title's topic - nothing random, no new people or places unless the notes ask for them.\n"
              + ("" if grounded.GUESS in extra else
                 "The answer to the title must be true; use the background facts when they're given (for a 'what if', "
                 "say the most interesting real consequence, then play it out).\n")
              + (SHOW_RULE if visual else "") + "Reply with JSON only: "
              '{"answer": "one sentence", '
              + ('"game": "one sentence", "ending": "the last line, written first", ' if game else "") + '"beats": '
              + (f'[{n} items like {{"say": "the beat, as she would say it - I, never she", "show": "one solid object on screen, or \'\'", '
                 '"do": "what she does, or \'\'", "shot": "her|thing|pov|top|wide"}}]' if visual else '["...", "..."]')
              + (', "story": "4-6 sentences joined by so / but", "middle": "the over-the-top moment and where it was '
                 'planted"' if game else "")
              + ', "stakes": "why it matters to the viewer", "question": "the big question", '
              '"head_fake": "what they expect -> what is really true", "punchline": "..."}. '
              f'"beats" is required: {n} of them.')
    user = (f"Title: {title}\nCharacter: {character.get('name') or 'the character'}. "
            f"{str(character.get('about') or '')[:300 + character.get('more', 0)]} {bits_note(character)}\nTone: {tone}\n"
            + (f"Notes for this kind of video: {extra[:900]}\n" if extra else "")
            + (f"{method.CLAIM_RULE}\n" if method.CLAIM_RULE in extra[900 - len(method.CLAIM_RULE) + 1:] else "")     # (cut off above)
            + grounded.note(facts, "Background facts (true, from Wikipedia)"))
    r = None
    for t in range(2):          # the local model left "beats" out of the visual plan 2 times in 3 (2026-12-04)
        try:
            r = llm.chat_json(url, model, system, user, temperature - 0.15 * t)
        except Exception:
            return None
        if isinstance(r, dict) and len([x for x in r.get("beats") or [] if str(x).strip()]) >= max(3, n - 2):
            break
    raw = [x for x in (r.get("beats") or []) if str(x).strip()] if isinstance(r, dict) else []
    visuals = [visual_of(x) for x in raw]
    beats = [re.sub(r"^\s*\d+[.)]\s*", "", str(x.get("say") or x.get("beat") or "") if isinstance(x, dict) else str(x)).strip()
             for x in raw]
    keep = [i for i, b in enumerate(beats) if b]
    beats, visuals = [beats[i] for i in keep], [visuals[i] for i in keep]
    if len(beats) < max(3, n - 2):
        return (plan_script(url, model, title, character, lines, tone, extra, facts, temperature, others, visual=False,
                            game=game) if visual else None)                  # a plain plan still beats no plan
    beats = [PLAN_NOTE_ROLE.sub("", b).strip() or b for b in beats]      # "Stakes: ..." - the role copied in
    return {"answer": str(r.get("answer") or "")[:200], "beats": beats[:n + 1], "visuals": visuals[:n + 1],
            "punchline": str(r.get("punchline") or "")[:160],
            **{k: str(r.get(k) or "")[:160] for k in ("stakes", "question", "head_fake")},
            **({k: _plain(r.get(k), m) for k, m in (("game", 200), ("ending", 200), ("story", 600), ("middle", 200))}
               if game else {})}


def _plain(v, most):
    """A plan field as one plain line (the model sometimes answers a list or an object)."""
    if isinstance(v, (list, tuple)):
        v = " ".join(str(x) for x in v)
    elif isinstance(v, dict):
        v = " ".join(str(x) for x in v.values())
    return re.sub(r"\s+", " ", str(v or "")).strip()[:most]


# One game, one turn (the reel-factory guide, 2026-12-08; the user picked it): a reel is ONE unusual thing played
# straight and pushed further each time, planned from its ending backwards, with an over-the-top moment around the
# middle (a second hook where attention sags). The local model's plans were a list of facts in a row.
def middle_beats(n):
    """1-based beat numbers where the over-the-top middle goes (40-60 % of the way)."""
    n = max(1, int(n))
    a = max(2, round(n * 0.4))
    return a, max(a, min(n - 1, round(n * 0.6)))


# Her running bits (the user, 2026-12-10: "they can be a bit more silly"): a fixed personality the writer reuses, so
# she's a character people come back for. A profile's own "bits" list wins; a cat character gets these.
HER_BITS = ("knocks something off a table while looking right at you", "gets distracted mid-sentence by something "
            "tiny (a dot, a noise) and snaps back", "overreacts hugely to something small", "a flat, deadpan "
            "'...nya.' after something ridiculous", "her running grudge against Mondays")

CAT = re.compile(r"(?<![a-z])(?:cats?|cat[- _]?(?:girl|boy|woman|man|person|people|folk|maid|like)s?|kitt(?:y|ies|ens?)|feline)(?![a-z])", re.I)      # not "delicate"


def bits_note(character):
    """The writer's note about her running bits ('' for a character without any)."""
    c = character or {}
    who = f"{c.get('id', '')} {c.get('name', '')} {c.get('own_about', c.get('about', ''))} {(c.get('sheet') or {}).get('being', '')}"      # (not what they like)
    bits = c.get("bits") or (HER_BITS if CAT.search(who) else ())
    return ("Her running bits - use ONE of them at most, only where it fits the game: " + "; ".join(bits) + ".") \
        if bits else ""


def game_rule(n, chain=False, what_if=False):
    a, b = middle_beats(n)
    shape = ("the most interesting REAL consequence of the 'what if', pushed one step further each beat - about THIS "
             "title" if what_if else          # "everyone treats..." made the Lennon what-if "a missing body part"
             "shaped like 'everyone treats <a small problem> like <something huge>, except her' - about THIS title")
    return ("Before the beats, decide four things:\n"
            "- game: the ONE unusual thing in this video, in one sentence (" + shape + "). Every beat is a step of that game - played completely "
            "straight, set up, then repeated bigger, then topped or broken: the beats climb normal -> weird -> "
            "completely unhinged, never back down. Anything that isn't a step of it is cut.\n"
            "- story: the whole video in 4-6 plain sentences joined by 'so' and 'but' (never 'and then'), so a "
            "stranger could retell why each thing happens.\n"
            "- ending: write the LAST line FIRST - it lands the game and answers the question the first line asks. "
            "Then the hook is the question only that ending answers.\n"
            f"- middle: in beat {a}" + (f" to {b}" if b > a else "") + ", ONE moment that pushes the game much too "
            "far, played straight, over in a line - not random (it only makes sense in THIS video) and not a second "
            "twist. Best: mention it in passing in an earlier beat (plant it), then bring it back pushed too far, and "
            "she answers it in about three words.\n"
            + (CHAIN if chain else ""))


# the shape of the Reels that flow (the user's reference, 2026-12-11): one problem, each fix makes it worse
CHAIN = ("- the chain: start from a problem the viewer really has, then each beat is a fix they can SEE that causes "
            "the next, bigger problem ('Except...', 'But now...', 'So naturally...'). The fixes pile up - each new "
            "beat builds on the last one, never a new topic. The second-to-last beat names the fixes in order (a "
            "quick recap naming the fixes it already showed), the last is a short sign-off of 2-5 words.\n")


# Visual-first planning (the user, 2026-12-04, from a Reel where every line put a new thing on screen - a longer
# cable, a binder clip, an outlet robot, a bed on wheels - each fix causing the next problem, then a recap of them
# all): the plan decides what is SEEN on each line, not only what is said. visual_plan.apply turns it into directions.
SHOW_RULE = ("SHOW, DON'T JUST TELL: for every beat also decide what the viewer SEES.\n"
             "- show: the ONE solid, buildable object that line NAMES ('<the object the line names>') - a "
             "thing you could hold or put on a table or floor. '' when the line names no real object: "
             "never a symbol or comparison for an idea or feeling (no cracked cup for insecurity, no lock for trust), "
             "never weather, light, groups, places or parts of a wall. On a topic about feelings or ideas most beats "
             "show nothing - that's fine.\n"
             "- Things come back: reuse an earlier object (the same words) when the story returns to it, or change it "
             "('<the object>, now <changed>').\n"
             "- do: what she physically does IN the situation, in 1-3 words - she lives the problem, not explains "
             "it (lies in bed, sits at the desk, reaches behind the bed, holds it up, crawls under it, jumps, "
             "facepalms). Standing and talking is the last resort.\n"
             "- shot: 'her' (her face, talking), 'thing' (the object fills the frame), 'pov' (seen through the "
             "viewer's eyes), 'top' (from above), 'wide' (the whole place).\n")
SHOTS = {"her": "", "face": "closeup", "thing": "medium", "object": "medium", "pov": "pov", "top": "high",
         "above": "high", "wide": "wide", "closeup": "closeup", "close": "closeup", "low": "low", "side": "side"}


def visual_of(x):
    """A plan beat's {show, do, shot} (strings, cleaned) - a plain string beat has none."""
    if not isinstance(x, dict):
        return {"show": "", "do": "", "shot": ""}
    clean = lambda v, k: re.sub(r"\s+", " ", re.sub(r"[^\w\s'-]", " ", str(v or ""))).strip()[:k]   # noqa: E731
    shot = clean(x.get("shot"), 12).lower()
    return {"show": clean(x.get("show") or x.get("object"), 40), "do": clean(x.get("do") or x.get("action"), 32),
            "shot": shot if shot in SHOTS else ""}


# The story loop (from a storytelling Reel the user liked, 2026-12-03): hook -> stakes -> big question -> head fake ->
# re-hook, repeated - what keeps people watching. The writer had a hook and an end twist; the middle went flat.
PLAN_NOTE_ROLE = re.compile(r"(?i)^(the\s+)?(hook|stakes|big question|question|head[\s-]?fake|re[\s-]?hook|payoff|"
                            r"punchline)\s*[:\-]\s*")
TURN_WORDS = re.compile(r"(?i)\b(but|actually|except|turns out|instead|wrong|surprise|plot twist|nope)\b")


def loop_rule(n, game=False):
    """The plan's beat roles for an n-line video (game: the ending and the middle come from game_rule)."""
    n = int(n)
    return (f"Return exactly {n} beats - short notes (max 12 words each), one per line of the video, in order. Build "
            "them as a retention loop:\n"
            "- beat 1 is the HOOK (a surprising claim or a bold question about the title)\n"
            "- the STAKES come next: why this matters to the viewer personally - something they'd lose, get wrong or "
            "want - with a little urgency where it fits (not life or death, just relevant to them)\n"
            "- then the BIG QUESTION: one clear question the viewer now wants answered (that beat is a question)\n"
            "- the HEAD FAKE: lead them to expect one answer, then turn ('but', 'actually', 'except') to the real, "
            "surprising one\n"
            + ("- after an answer lands, a RE-HOOK: a new, bigger question straight away, so the loop starts again "
               "(one or two in a video this long)\n" if n >= 8 else "")
            + ("- the over-the-top middle (above) sits in the middle beats\n"
               "- the last beat is the ending you wrote first, and it echoes the hook\n" if game else
               "- the last beat is the punchline, and it echoes the hook\n")
            + (f"(Only {n} lines: the stakes and the big question can share a beat.)\n" if n <= 5 else ""))


def _stems(text):
    return {w[:5] for w in re.findall(r"[a-z]{3,}", str(text or "").lower()) if w not in Q_STOP}


# textbook speech: what nobody says out loud (contractions are how people talk)
STIFF = re.compile(r"(?i)\b(i am|i do not|do not|does not|did not|cannot|will not|is not|are not|you are|we are|they are|"
                   r"it is not|that is|let us|as you know|i will|i would like)\b")


# the plan's step names said out loud (Haiku's script, 2026-12-12: "Pip: So what's the big question here?") - a
# better model follows the plan too literally
ROLE_SAID = re.compile(r"(?i)\b(big question|the stakes|head fake|re-?hook|the hook|the punchline|plot twist|"
                       r"cold open|the game is|the payoff|the setup)\b")
NO_ROLES = ("Never say the plan's step names (hook, stakes, big question, head fake, re-hook, punchline) or talk about "
            "the video itself - DO each step: ask the real question, make the real turn.\n")


def role_lines(lines):
    """0-based numbers of lines that say a plan step's name (ROLE_SAID)."""
    out = []
    for i, ln in enumerate(lines):
        m = _LINE_HEAD.match(ln)
        if ROLE_SAID.search(m.group(2) if m else ln):
            out.append(i)
    return out


def stiff_lines(lines):
    """0-based numbers of lines that read like a textbook (STIFF) or run past 16 words."""
    out = []
    for i, ln in enumerate(lines):
        m = _LINE_HEAD.match(ln)
        t = m.group(2) if m else ln
        if STIFF.search(t) or len(t.split()) > 16:
            out.append(i)
    return out


# her own lines about herself as "she" ("So she invented the Grip-O-Matic" - 33 of 112 overnight videos, 2026-12-11)
SHE = re.compile(r"(?i)\b(she|she's|she'd|she'll|herself|the catgirl)\b")


ME = re.compile(r"\b(?:[Ii]|(?i:me|my|mine|myself)|us)\b")
OTHERS = ((catalog.PERSON_WORDS | direct_lines.ROLE_PEOPLE | actors.FEMALE_WORDS | {"cat", "kitten", "dog", "ex"}) - actors.MALE_WORDS
          - set("she her miss human humans people crowd fan fans delivery".split()))         # who "she" can be
# a capitalised word is a person when it's one of these, one of the script's speakers or guests, or a character / actor
# of yours (Paris, Monday, TikTok and "the Mega-Monster Masher" aren't) ...
FIRST_NAMES = {n.title() for n in actors.FEMALE_NAMES} | {"Pip", "Kim"}
# ... or when it does what people do ("Zorbla texted.", "Zorbla is my neighbour")
NAMED = re.compile(r"(?<![\w'-])(?<!\b[Aa] )(?<!\b[Aa]n )(?<!\b[Tt]he )([A-Z][a-z]+) (?:texted|texts|called|calls|said|says|told|"
                   r"tells|asked|asks|wrote|writes|laughed|laughs|smiled|smiles|(?:is|was) (?:my|our))\b")
NO_NAMES = set("""he she they you it i we who which what that this nobody everyone everybody so then next first also and but show name
science nature duty legend history google siri alexa tiktok youtube instagram facebook netflix reddit discord wikipedia internet
amazon monday tuesday wednesday thursday friday saturday sunday january february march april may june july august september october
november december christmas halloween easter paris london rome berlin tokyo london english french german japanese spanish
catgirl""".split())
HERSELF = r"(?:^|[.!?]\s+|\b(?:so|then|but|and|now|except|until|because)\s+)(?:the catgirl%s)\b(?=\s|'s\s)"     # as the subject
HER_OBJECT = re.compile(r"\bher(?=\s*(?:$|[,.;:!?\u2014])|\s+(?:and|or|but|so|because|when|while|until|to|with|in|on|at|from|by|for|an?|the)\b(?!-))")
CLAUSE = re.compile(r"[,;:.!?\u2014]+| - |\b(?:and|but|so|then|because|while|until|when)\b(?=\s+(?:i|it|he|she|they|we|you|the|my|a)\b)", re.I)


def _known_names(lines):
    """The script's speakers and guests ("Pip: ...", [+pip enter]), your characters and actors."""
    import settings as S
    said = re.findall(r"(?m)^\s*(?:\[[^\]]*\]\s*)*([A-Z][\w ]{0,30}):\s|\+(\w+) enter", "\n".join(lines))
    names = {a or b.replace("_", " ").title() for a, b in said} | FIRST_NAMES
    names |= {a["name"] for a in actors.all_actors() if not a.get("builtin")}
    for cid in S.character_ids():
        try:
            names.add(str(S.load_character(cid).get("name") or ""))
        except (OSError, ValueError):
            pass
    return {n for n in names if n[:1].isupper() and n.lower() not in NO_NAMES}


def _whose(lines, name=""):
    """Per line: (its "she" is herself, "the catgirl" is its subject). A she is somebody else after another person in
    this line or the last (and on while lines keep "she"), or with I / me / my in her own clause ("She texted me").
    "the chef", a cat or a guest who spoke, may be a man: only a "She ..." that starts a sentence is them, "so she" is herself."""
    known = "|".join(sorted(map(re.escape, _known_names(lines) - {name})))
    known = re.compile(rf"(?<![\w'-])(?<!\b[Aa] )(?<!\b[Aa]n )(?<!\b[Tt]he )(?:{known})\b(?!-)")
    myself = re.compile("(?i)" + HERSELF % ("|" + re.escape(name) if name else ""))
    catgirl = re.compile("(?i)" + HERSELF % "")

    def someone(text):                             # 2 = surely a she, 1 = may be one, 0 = nobody else
        if known.search(text) or any(n.lower() not in NO_NAMES | {name.lower()} for n in NAMED.findall(text)):
            return 2
        words = [""] + re.findall(r"[a-z]+", text.lower())
        return max((2 if w in actors.FEMALE_WORDS or w.endswith("woman") else 1 if before == "the" or w in ("cat", "kitten", "dog") else 2
                    for before, w in zip(words, words[1:]) if before != "her" and (w in OTHERS or w.endswith("woman"))), default=0)

    out, other = [], 0                             # other = who the last line was about (someone)
    for ln in lines:
        head, text = _LINE_HEAD.match(re.sub(r"\[[^\]]*\]\s*", "", ln)).groups()
        label = head.strip(" :")
        if label:
            out.append((False, False))
            other = 0 if label.lower() == name.lower() else \
                2 if label != "Pip" and (label in FIRST_NAMES or set(label.lower().split()) & actors.FEMALE_WORDS) else 1
            continue
        she, me = re.search(r"(?i)\bshe\b", text), None
        before = text[:she.start()] if she else text
        for me in myself.finditer(before):
            pass
        who = someone(before[me.end():] if me else before) or (0 if me else other)
        if she:
            if who == 1 and not re.search(r"(?:^|[.!?])[\s'\"]*$", before):
                who = 0
            if any(re.search(r"(?i)\bshe\b", c) and ME.search(c) for c in CLAUSE.split(text)):
                who = 2
            if HER_OBJECT.search(before[me.end():] if me else before):     # "named after her because she helped": the same she
                who = 2
        out.append((bool(she) and not who, bool(catgirl.search(text))))
        other = who if she or me else someone(text)
    return out


def third_person_lines(lines, name=""):
    """0-based numbers of her own lines (no Name: label) that talk about HERSELF (`name`) as 'she' ("My boss called. She
    texted me." became "I texted me.", 2026-12-16)."""
    return [i for i, w in enumerate(_whose(lines, name)) if any(w)]


IRREGULAR = {"is": "am", "has": "have", "does": "do", "goes": "go", "was": "was", "'s": "'m",
             "hasn't": "haven't", "doesn't": "don't", "isn't": "am not"}
SHE_SUBJECT = re.compile(r"(?i)(^|[.!?]\s+|\b(?:so|then|but|and|now|except|until|because)\s+)(she|the catgirl)(\s+|'s\s+)"
                         r"(?:(really|just|finally|actually|still|even|never)\s+)?([a-z']+)")


def first_person(lines, name=""):
    """What the check left: "So she grabs it" on her own line -> "So I grab it" (only she as a sentence's subject, so
    "Mom says she's fine" stays); her / herself after that -> my / myself. `name` = hers; a she who is someone else
    stays (_whose)."""
    def verb(v):
        lv = v.lower()
        if lv in IRREGULAR:
            return IRREGULAR[lv]
        if re.search(r"(ss|sh|ch|x|z|o)es$", lv):
            return v[:-2]
        if lv.endswith("ies") and len(lv) > 4:
            return v[:-3] + "y"
        return v[:-1] if lv.endswith("s") and not lv.endswith("ss") else v

    out = []
    for ln, (she, catgirl) in zip(lines, _whose(lines, name)):
        if she or catgirl:
            def rep(m):
                if m.group(2).lower() == "she" and not she:
                    return m.group(0)
                lead, gap, adv, v = m.group(1), m.group(3), m.group(4), m.group(5)
                if gap.startswith("'"):                     # she's -> I'm
                    return f"{lead}I'{'ve' if v.lower() in ('been', 'got') else 'm'}" + (f" {adv}" if adv else "") + f" {v}"
                return f"{lead}I {adv + ' ' if adv else ''}{verb(v)}"
            head = re.match(r"^(\s*(?:\[[^\]]*\]\s*)*)", ln).group(1)      # the brackets stay as they are
            ln = head + SHE_SUBJECT.sub(rep, ln[len(head):])
            if not SHE.search(re.sub(r"\[[^\]]*\]", "", ln)):
                ln = re.sub(r"\bherself\b", "myself", re.sub(r"\bher\b", "my", HER_OBJECT.sub("me", ln)))
        out.append(ln)
    return out


def score_script(lines, bad, title, beats=(), want=6):
    """A draft's score in code (higher = better): few slips, the right length, on the title's topic, the plan
    followed, no line said twice."""
    spoken = [_LINE_HEAD.match(l).group(2) if _LINE_HEAD.match(l) else l for l in lines]
    sc = -3.0 * bad - 2.0 * abs(len(lines) - int(want))
    tw = _stems(title)
    sc += 1.5 * min(4, sum(1 for t in spoken if _stems(t) & tw))
    sc += sum(1 for t, bt in zip(spoken, beats or []) if _stems(t) & _stems(bt))
    norm = [re.sub(r"\W+", " ", t.lower()).strip() for t in spoken]
    sc -= 3.0 * (len(norm) - len(set(norm)))
    sc -= sum(1.0 for t in spoken if len(t.split()) > 16)
    sc -= 0.6 * sum(1 for t in spoken if STIFF.search(t))
    sc -= 2.0 * len(third_person_lines(lines))
    sc -= 2.0 * len(role_lines(lines))
    if len(spoken) >= 4:                         # the story loop: a question before the end, a turn in the middle
        sc += 1.5 * any("?" in t for t in spoken[:-1])
        sc += 1.5 * any(TURN_WORDS.search(t) for t in spoken[1:-1])
    return sc


def review_script(url, model, title, lines, tone="funny", facts="", beats=(), temperature=0.3, game="", notes="", guess=False,
                  claim=False):
    """The checking pass: only the lines that are wrong (a false fact, off the topic, not following from the line
    before, unclear, broken English, a joke used twice) get a better line; good lines stay exactly as they are.
    (polish_script rewrote every line, and the small model made good lines worse as often as better.) claim: the last line stays method.CLAIM_RULE's question."""
    import grounded
    import method
    if not lines:
        return lines, 0
    heads, texts = [], []
    for ln in lines:
        m = _LINE_HEAD.match(ln)
        heads.append(m.group(1) if m else "")
        texts.append((m.group(2) if m else ln).strip())
    system = ("You check the script of a short animated Reel for adults where a character answers a curious "
              "question. Find ONLY the lines that are clearly wrong: " + ("" if guess else "a false or made-up fact, ")
              + "a line that is off the title's topic, a line that doesn't follow from the one before, an unclear sentence, broken English, "
              "the same joke twice, a line that contradicts an earlier one, a first line that is not a hook, or a "
              "last line that doesn't land on the topic (it should be the punchline and echo the first line - not a "
              "random new question), a line no person would say out loud (stiff, textbook, explaining what's "
              "already clear, no contractions)"
              + (", a line that isn't a step of the video's game" if game else "")
              + ", or a line the viewer's notes say confused them. For each, write a better line that fits "
              "between its neighbours (max 14 words, same speaker, first person). Leave every good line alone - "
              "most lines are fine. Reply with JSON only: "
              '{"fixes": [{"n": 3, "why": "...", "line": "..."}]} (an empty list when the script is good).')
    user = (f"Title: {title}\nTone: {tone}\n"
            + (f"The video's game (every line is a step of it): {game}\n" if game else "")
            + (f"Notes from a viewer who saw only the video:\n{notes}\n" if notes else "")
            + grounded.note(facts, "True background facts", 1200)
            + ("The plan it follows:\n" + "\n".join(f"{i + 1}. {b}" for i, b in enumerate(beats)) + "\n" if beats else "")
            + "Lines:\n" + "\n".join(f"{i + 1}. {t}" for i, t in enumerate(texts)))
    try:
        r = llm.chat_json(url, model, system, user, temperature)
    except Exception:
        return lines, 0
    fixes = r.get("fixes") if isinstance(r, dict) else None
    out, n_fixed = list(lines), 0
    for f in (fixes or [])[:5]:
        if not isinstance(f, dict):
            continue
        try:
            i = int(f.get("n")) - 1
        except (TypeError, ValueError):
            continue
        nw = re.sub(r"^\s*\d+[.)]\s*", "", str(f.get("line") or "").strip().strip('"'))
        m = _LINE_HEAD.match(nw)
        if m and m.group(1).strip():
            nw = m.group(2).strip()
        if not (0 <= i < len(lines)) or not nw or len(nw.split()) > 18 or "[" in nw:
            continue
        lost = set(re.findall(r"\+[a-z0-9_]+", texts[i])) - set(re.findall(r"\+[a-z0-9_]+", nw))
        if lost or claim and i == len(lines) - 1 and method.asks(texts) and not method.asks([nw]):
            continue
        out[i] = heads[i] + nw
        n_fixed += 1
    return out, n_fixed


def cold_read(url, model, title, lines, temperature=0.3):
    """A fresh look with none of the plan: only the title and what's said, like a viewer. Its retelling, the joke as
    it understood it, and the lines where it got lost, that sounded stiff or didn't belong - None when it fails.
    (The guide's "cold read": a wrong retelling is a real hole, a bit that isn't a step of the game is cut.)"""
    texts = []
    for ln in lines:
        m = _LINE_HEAD.match(ln)
        head, t = (m.group(1), m.group(2)) if m else ("", ln)
        who = re.search(r"([A-Za-z][\w ]{0,30}):\s*$", head)
        t = re.sub(r"\[[^\]]*\]", "", t).strip()
        texts.append((who.group(1) + ": " if who else "") + t)
    system = ("You just watched a short vertical video. You know only its title and what was said. Be honest, like a "
              "viewer. Reply with JSON only: {\"retell\": \"what happened and why, in 2-3 sentences\", \"joke\": "
              "\"the joke or the point in one sentence\", \"lost\": [numbers of lines where you got confused or it "
              "didn't follow], \"stiff\": [numbers of lines no real person would say out loud], \"off\": [numbers of "
              "lines that don't belong to the main joke], \"surprise\": the number of the line you didn't see coming, "
              "or 0}. Empty lists are fine.")
    user = f"Title: {title}\nWhat was said:\n" + "\n".join(f"{i + 1}. {t}" for i, t in enumerate(texts))
    try:
        r = llm.chat_json(url, model, system, user, temperature, max_tokens=700)
    except Exception:
        return None
    if not isinstance(r, dict):
        return None

    def nums(v):
        out = []
        for x in v if isinstance(v, list) else []:
            try:
                k = int(x)
            except (TypeError, ValueError):
                continue
            if 1 <= k <= len(lines) and k not in out:
                out.append(k)
        return out[:5]

    try:
        surprise = int(r.get("surprise") or 0)
    except (TypeError, ValueError):
        surprise = 0
    return {"retell": _plain(r.get("retell"), 400), "joke": _plain(r.get("joke"), 200),
            "lost": nums(r.get("lost")), "stiff": nums(r.get("stiff")), "off": nums(r.get("off")),
            "surprise": surprise if 1 <= surprise <= len(lines) else 0}


def cold_notes(cr, game="", stiff=()):
    """The cold read (+ the lines code found stiff, 0-based) as notes for review_script ("" = nothing to fix)."""
    parts = []
    if cr:
        if cr.get("retell"):
            parts.append(f"They retold it as: {cr['retell']}")
        if cr.get("joke") and game:
            parts.append(f"They thought the joke was: {cr['joke']} (the game is: {game} - if these differ, the lines "
                         "don't make the game clear)")
        for key, what in (("lost", "got lost at"), ("off", "felt these don't belong to the joke:"),
                          ("stiff", "found these stiff:")):
            if cr.get(key):
                parts.append(f"They {what} line(s) " + ", ".join(map(str, cr[key])))
        if not cr.get("surprise"):
            parts.append("Nothing surprised them - the script may be the careful version; one bolder line helps.")
    more = sorted({i + 1 for i in stiff} - set((cr or {}).get("stiff") or []))
    if more:
        parts.append("These read like a textbook (no contractions, too long): line(s) " + ", ".join(map(str, more)))
    return "\n".join(parts)


SAME_LINE = 0.85       # a line this close to an example's was copied (64 drafts, 2026-12-31: copies 1.0, every other line at most 0.63)


def _bare(line):
    """A line's spoken words alone: no brackets, name, capitals or punctuation."""
    m = _LINE_HEAD.match(line)
    return " ".join(re.findall(r"[a-z0-9']+", (m.group(2) if m else line).lower().replace("\u2019", "'")))


def copied(lines, shown, title=""):
    """The lines (4 words or more) taken from the example scripts the writer was shown; the title's own words may come back,
    and a claim's last question ("..., yes or no?") is asked for in nearly the same words each time."""
    import method
    near = lambda a, b: difflib.SequenceMatcher(None, a, b, autojunk=False).ratio() >= SAME_LINE  # noqa: E731
    theirs, title = [t for t in map(_bare, str(shown).splitlines()) if len(t.split()) > 3], _bare(title)
    return [ln for ln in lines for said in [_bare(ln)] if len(said.split()) > 3 and not method.YES_NO.search(ln) and not near(said, title) and any(near(said, t) for t in theirs)]


def _own_words(url, model, system, shown, title, log):
    """_draft for one video. A small model sometimes hands an example back as its own (all four drafts of an elevator story held the same
    7 lines of one about coffee): then that draft and all that follow are written without seeing the examples."""
    seen = {"copied": False}

    def draft(user, *rest):
        if not seen["copied"]:
            got = _draft(url, model, system, user, *rest)
            taken = copied(got[0], shown, title) if shown else []
            if not taken:
                return got
            seen["copied"] = True
            log(f"  [writer] {len(taken)} lines came from an example script - writing it again without the examples")
        return _draft(url, model, system, user.replace(shown, ""), *rest)
    return draft


def carry_speakers(lines, beats, others):
    """The plan names who says each beat ("puppygirl: ..."); a draft line with no name of its own takes its beat's
    co-star name (the drafts dropped every label and she said all 13 lines - the puppygirl video, 2026-12-03).
    Same count = line by line; else the beat sharing the most words (2+) with the line."""
    if not (lines and beats and others):
        return lines
    names = {str(o.get("name")).lower(): str(o.get("name")) for o in others if o.get("name")}

    def who(b):
        m = re.match(r"^\s*([^:\[\]]{1,31}):\s*(.*)$", str(b))
        return (names.get(m.group(1).strip().lower()), m.group(2)) if m else (None, str(b))

    plan = [who(b) for b in beats]
    if not any(n for n, _ in plan):
        return lines
    out = []
    for i, ln in enumerate(lines):
        m = _LINE_HEAD.match(ln)
        head, text = (m.group(1), m.group(2)) if m else ("", ln)
        if re.search(r"[A-Za-z][\w ]{0,30}:\s*$", head):        # it already says who
            out.append(ln)
            continue
        if len(lines) == len(plan):
            name = plan[i][0]
        else:
            st = _stems(text)
            sc = [(len(st & _stems(t)), -abs(j - i), n) for j, (n, t) in enumerate(plan)]
            best = max(sc, key=lambda x: x[:2])
            name = best[2] if best[0] >= 2 else None
        out.append(f"{head}{name}: {text}" if name else ln)
    return out


def _draft(url, model, system, user, temperature, lines, others, character, bare=()):
    """One draft: the model's answer -> cleaned lines (labels, co-star names) -> tidied. (lines, slips).
    bare: more bare bracket words it may keep (tidy_writer_lines)."""
    text = llm.chat(url, model, system, user, temperature)
    alias = {a.lower(): o["name"] for o in others for a in (o.get("aliases") or []) + [o["name"]]}
    out = []
    main_names = [str(character.get("name") or ""), str(character.get("id") or "")]
    for line in _clean_lines(text, keep=list(alias), main=[n for n in main_names if n]):
        # "[cameras: macro, happy]", "[action: shrug]": the prompt's list labels copied into the brackets
        line = re.sub(r"(?<=[\[,])\s*(?:cameras?|actions?|expressions?|moods?|emotions?)\s*:\s*", " ", line, flags=re.I)
        m = re.match(r"^(\[[^\]]*\]\s*)?([^:\[\]]{1,31}):\s+", line)     # "Ethan: ..." -> the co-star's own name
        if m and m.group(2).strip().lower() in alias:
            line = (m.group(1) or "") + alias[m.group(2).strip().lower()] + ": " + line[m.end():]
        out.append(line)
    out = their_sounds(out, others)
    out, bad = tidy_writer_lines(out, character, people=[*alias, *(o["name"] for o in others)], bare=bare)
    return shorten(out, int(lines) + 2 + len(others) * 2, [o["name"] for o in others]), bad


def their_sounds(lines, others):
    """A co-star who got no line at all, while a line without a name is only their sound ("Arf! Woof!", Rosie's from her
    profile): that line is theirs. "She stared at me. Arf!" stays the main character's."""
    def flat(w):
        return re.sub(r"(.)\1+", r"\1", w.lower())
    for o in others:
        if any(re.match(rf"(?i)(?:\[[^\]]*\]\s*)*{re.escape(o['name'])}\s*:", ln) for ln in lines):
            continue
        sounds = {flat(w) for w in re.findall(r'["\u201c]([A-Za-z]+)["\u201d]', str(o.get("about") or ""))}
        for i, ln in enumerate(lines):
            head, text = re.match(r"^((?:\[[^\]]*\]\s*)*)(.*)$", ln).groups()
            said = re.findall(r"\w+", text)
            if said and all(flat(w) in sounds for w in said):
                lines[i] = f"{head}{o['name']}: {text}"
    return lines


def silent(lines, others):
    """The co-stars who don't say a word in these lines."""
    return [o["name"] for o in others
            if not any(re.match(rf"(?i)(?:\[[^\]]*\]\s*)*{re.escape(o['name'])}\s*:", ln) for ln in lines)]


# Story mode (the user, 2026-12-12, after an old video that flowed - one small story in her room: smoke, the windows
# burn, her past self says "you did", she says sorry, the fire stops, she sleeps): ONE writing call with a short
# brief, then only the cleanup. No plan, second draft, cold read, review or visual plan - each pass added noise.
STORY_WORDS = ("her mood (happy, sad, surprised, scared, angry, think, smug, wink, eyeroll), maybe one action (wave, point, sit, lie_down, "
               "kneel, jump, dance, celebrate, facepalm, shrug, hug, think, " + MOVES_NOTE + ") and maybe one camera (wide, "
               "medium, closeup, low, high)")        # script_fix offers the same words
METHOD_WORDS = STORY_WORDS.replace("medium, closeup, ", "")      # a method video's: 17 of 40 straight-on shots were the AI's own (2026-12-25)
STORY_RULES = (
    "Write ONE small story told by her in the first person (I / my), as it happens to her: it starts in the middle "
    "of a moment, gets stranger or bigger line by line, has one turn, and ends on a payoff that lands (quiet, sweet "
    "or funny) - it may echo the first line. Every line follows from the one before and is about the title. A real "
    "question in the title gets a true answer inside the story. The title (and the video's angle, when one is given) "
    "is the subject of EVERY line: the kind of video, a guest or an extra idea only shapes HOW it's told, never "
    "what it's about.\n"
    "- Short spoken lines (4-12 words), contractions, no stage directions in the words, never 'she' about herself.\n"
    "- Line 1 is the hook (8 words at most): it drops us into the moment. No greeting, no 'today we'.\n"
    "- Brackets are optional, at the START of a line only: " + STORY_WORDS + ". Most lines need only a mood or nothing.\n"
    "- At most ONE big moment in the whole video, only if the story needs it: [fire: <what burns>], "
    "[+<who> appear ghost] (a ghost), [+<who> enter] (someone comes in; <who> = who it is, one lowercase word), or "
    "[hold: <that object's name>] for a small thing she holds. Nothing else in brackets - no meters, "
    "signs, labels, cutaways, effects or emojis.\n"
    "- Whoever comes in speaks for themselves: EVERY line they say starts with who they are and a colon (Mom: ...), "
    "also the one they come in on. A line without that is hers, and she never repeats or tells what they say.\n")


def big_note(kind, set_info, title=""):
    """What else the story's one big moment may be: an event the studio films when a line says it (direct_story.big_events)."""
    import autopick
    import templates
    pace = templates.get(kind)["direct"]
    if kind == "method" or pace.get("calm") or autopick.is_grim(title):
        return ""
    sky = "a meteor falls, a giant wave comes, " if set_info.get("indoor") is False and not pace.get("places") else ""      # (places: another one every line)
    return ("Instead of a bracket the big moment may be a disaster, only when the title or the story leads to it: something explodes, "
            f"{sky}the ground shakes, or the lights go out. She says it in a short line of its own, in those plain words, as it happens. ")


JUDGE = ("You pick the better of two scripts for the same short vertical video. Better = every line is about the "
         "title and follows from the one before, it sounds like natural speech, it's funnier or more surprising, and "
         "the ending lands. Ignore the [brackets]. Answer with JSON only: {\"better\": 1 or 2, \"why\": \"a few "
         "words\"}")


def judge_pair(url, model, title, a, b, log=print):
    """0 or 1: which of two drafts the model thinks is better (None when it can't say)."""
    try:
        who = crew.critic(url, model)
        r = llm.chat_json(url, who, crew.brief("critic", who) + JUDGE, f"Title: {title}\n\nScript 1:\n" + "\n".join(a)
                          + "\n\nScript 2:\n" + "\n".join(b), 0.1, max_tokens=120)
        n = int(float((r or {}).get("better")))
        if n in (1, 2):
            log(f"  [writer] judge: script {n} - {str(r.get('why') or '')[:80]}")
            return n - 1
    except Exception as exc:
        log(f"  [writer] judge couldn't decide ({exc.__class__.__name__})")
    return None


def best_draft(url, model, title, drafts, lines, log=print):
    """Pairs, winners against each other (a small knock-out): the model judges each pair, the code score decides
    when it can't. Drafts under 60 % of the lines never win."""
    ok = [d for d in drafts if len(d) >= max(3, int(lines * 0.6))] or [max(drafts, key=len)]
    crew.working("critic", f"reading {len(ok)} drafts")
    while len(ok) > 1:
        nxt = []
        for i in range(0, len(ok) - 1, 2):
            a, b = ok[i], ok[i + 1]
            w = judge_pair(url, model, title, a, b, log)
            if w is None:
                w = 0 if score_script(a, 0, title, want=lines) >= score_script(b, 0, title, want=lines) else 1
            nxt.append((a, b)[w])
        if len(ok) % 2:
            nxt.append(ok[-1])
        ok = nxt
    return ok[0]


MARKS = ("title", "flow", "funny", "ending")
MARK = ("You are a strict judge of scripts for short vertical videos. You read one script and give it four marks, each a whole number from 1 "
        "(bad) to 10 (great). Use the whole range: most scripts get a 4 to 6. Ignore the [brackets]. The marks: title = every line is about "
        "the title; flow = every line follows from the one before; funny = funny or surprising; ending = the last line lands. Answer with "
        "JSON only, first the weakness, then the four numbers, like this: {\"weakness\": \"at most 12 words\", \"title\": 0, \"flow\": 0, "
        "\"funny\": 0, \"ending\": 0}")
ALIKE = 0.8            # two drafts this much the same text are one draft (measured 2026-12-31: others at most 0.74, copies 0.98)


def alike(a, b):
    return difflib.SequenceMatcher(None, "\n".join(a), "\n".join(b), autojunk=False).ratio() >= ALIKE


def draft_marks(url, model, title, draft):
    """The sum of the four marks a draft gets on its own; None when the answer can't be read."""
    try:
        who = crew.critic(url, model)
        r = llm.chat_json(url, who, crew.brief("critic", who) + MARK, f"Title: {title}\n\n" + "\n".join(draft), 0.1, max_tokens=200)
        got = [float(r[k]) for k in MARKS]
        return sum(got) if all(1 <= x <= 10 for x in got) else None
    except Exception:
        return None


def best_marked(url, model, title, drafts, lines, log=print):
    """The best draft by its own marks (asked in pairs the model takes the second one), a tie by the code score, then the longer
    text: never by the order. No marks at all: the pairs of best_draft."""
    ok = [d for d in drafts if len(d) >= max(3, int(lines * 0.6))] or [max(drafts, key=len)]
    if len(ok) == 1:
        return ok[0]
    crew.working("critic", f"reading {len(ok)} drafts")
    marks = [draft_marks(url, model, title, d) for d in ok]
    log("  [writer] marks: " + ", ".join("?" if m is None else f"{m:g}" for m in marks))
    if not any(marks):
        return best_draft(url, model, title, ok, lines, log)
    return max(zip(marks, ok), key=lambda x: (x[0] or 0, score_script(x[1], 0, title, want=lines), len("\n".join(x[1])), x[1]))[1]


def story_script(url, model, title, character, set_info, lines, tone, extra, others, scenes, facts, hook_style, off,
                 temperature, log=print, tools="", kind="", drafts=4, report=None, check=None, example_kind="", shape="", own=(), answer="",
                 varied=False):
    """Story mode's script: the story planned round one problem and one object (story_editor.plan), a few drafts, the
    best one read by the script editor (rewritten when it doesn't hold together), then the cleanup every script gets.
    tools: the kind's own bracket words (Party chaos: big-text facts, a search bar, things flung across the room) -
    allowed on top of the story's. report (a dict): gets "weak" + "why" when the editor still isn't happy.
    check: the source's whole text, for grounded.fix (None = not checked).
    example_kind: whose example scripts it is shown (a method video: its shape), else the kind's.
    shape: a method video's, "" for the old kinds. own: your best scripts, shown before the starters (examples.best).
    answer: what the source says to the title's question (story_editor.answer).
    varied: a plan of its own for every draft, a copy written once more, and marks instead of pairs."""
    import grounded
    import method
    import story_editor as SE
    import templates
    # several drafts (a little warmer and cooler around the asked temperature), the model picks the best
    temps = [temperature, max(0.3, temperature - 0.15), min(1.2, temperature + 0.1), temperature][:max(1, int(drafts))]
    varied = varied and len(temps) > 1
    chain = bool(templates.wants_game(kind)) if kind else True       # a Top 5's entries don't follow from each other
    if chain:
        crew.working("writer", "planning the story")
    about = {"with_object": kind in SE.ONE_OBJECT, "log": log, "answer": answer}
    spines = [None] if not chain else SE.plans(url, model, title, len(temps), extra, facts, **about) if varied \
        else [SE.plan(url, model, title, extra, facts, **about)]
    rules = STORY_RULES if not tools else STORY_RULES.replace(
        "Nothing else in brackets - no meters, signs, labels, cutaways, effects or emojis.",
        f"This kind of video also uses {tools} as 'The kind of video' explains - nothing else in brackets.")
    rules = rules.replace("for a small thing she holds. ", "for a small thing she holds. " + ("" if shape else big_note(kind, set_info, title)))
    if grounded.GUESS in extra or grounded.UNANSWERED in extra:
        rules = rules.replace("A real question in the title gets a true answer inside the story. ", "")
    if shape:                              # a method video: its staging picks the straight-on views
        rules = rules.replace(STORY_WORDS, METHOD_WORDS)
    system = crew.brief("writer", model) + (f"You write short scripts for vertical animated Reels starring {character.get('name') or 'the main character'}"
              f", a low-poly 3D character who talks to the camera. " + rules + AUDIENCE_RULE + "\n"
              + hook_rule(hook_style) + "\n" + name_rule(character) + "\nAnswer with the script only, one line per line.")
    shown = examples_note(example_kind or kind, title, others, own)
    draft = _own_words(url, model, system, shown, title, log)
    ask = (f"Video title: {title}\n"
            f"Character: {character.get('name', 'the character')}. {character.get('about', '')}\n"
            + ("Other characters who talk with her (start their lines with the name and a colon):\n"
               + "".join(f"- {o['name']}: {str(o.get('about') or '')[:200 + o.get('more', 0)]}\n" for o in others) if others else "")
            + f"Where it happens: {set_info.get('name', '')} - {set_info.get('description', '')}\n"
            + {"move": "The story may move to one other place, marked [@ place] at the start of that line.\n"}
              .get(scenes, "It all happens in this one place - no [@ ...].\n")
            + f"Tone: {tone}. Exactly {int(lines)} lines.\n"
            + (f"The kind of video: {extra}\n" if extra else "")
            + grounded.note(facts, "True facts you can use (say them simply)", 1000)
            + shown)
    asks = [ask + SE.note(s) + SE.tell(answer) + "Write the script now." for s in spines]         # a plan's draft is written from its own
    bare = ("walk_off",) if "[walk_off]" in tools else ()       # (a method fake-out's)
    crew.working("writer", f"writing {len(temps)} drafts")
    claim = method.CLAIM_RULE in extra
    full = lambda d: len(d) >= max(3, int(lines * 0.6)) and not silent(d, others) and (not claim or method.asks(d))  # noqa: E731
    # (a copy of one the filters below drop anyway isn't a copy: it may be the only one with the co-star or the question)
    copy = lambda d: any(alike(d, x) and full(x) >= full(d) for x in outs)  # noqa: E731
    outs, of, again = [], [], False                             # of: which plan each draft is from
    for i, tp in enumerate(temps):
        at = i % len(asks)
        new = draft(asks[at], tp, lines, others, character, bare)[0]
        if varied and copy(new):
            if not again:                                       # the first copy is written once more, any other one is left out
                again = True
                last = "says the same in the same words. Tell it differently." if claim \
                    else f"ends with: \"{(new or [''])[-1]}\". Tell it differently and end it in another way."
                new = draft(asks[at] + "\nAnother draft of this video already " + last, tp, lines, others, character, bare)[0]
            if copy(new):
                continue
        outs.append(new)
        of.append(at)
    written = list(zip(outs, of))
    if claim:                                  # one that forgot its last question only wins when they all did
        outs = [d for d in outs if method.asks(d)] or outs
    talk = [d for d in outs if len(d) >= max(3, int(lines * 0.6)) and not silent(d, others)]
    outs = talk or outs                        # a co-star who was asked for and says nothing isn't in the video
    out = outs[0] if len(outs) == 1 else (best_marked if varied else best_draft)(url, model, title, outs, lines, log)
    won = next((at for d, at in written if d is out), 0)
    spine, user = spines[won], asks[won]                        # the winner's object goes on screen, a rewrite keeps to its plan
    if len(out) < max(3, int(lines * 0.6)):
        log(f"  [writer] only {len(out)} of {lines} lines - writing it once more")
        again, _ = draft(user + f"\nWrite ALL {int(lines)} lines.", temperature, lines, others, character, bare)
        out = again if len(again) > len(out) else out
    if not out:
        raise RuntimeError("The model returned no usable lines - try again or pick another model.")


    def rewrite(now, notes):
        crew.working("writer", "rewriting the script")
        new = draft(user + "\nYour last draft:\n" + "\n".join(now) + "\n\nA script editor read "
                      f"it and found:\n{notes}\nWrite the whole script again and fix that: keep the lines that work, make "
                      "every line follow from the one before, and end the SAME problem it starts with.",
                      temperature, lines, others, character, bare)[0]
        return [] if set(silent(new, others)) - set(silent(now, others)) or claim and method.asks(now) and not method.asks(new) \
            else new                           # it lost a co-star's lines or a claim's question

    out, verdict = SE.edit(url, model, title, out, rewrite, chain, log, **({"answer": answer} if answer else {}),
                           **({"open_end": True} if SE.OPEN_END in extra else {}))      # (a mystery's: part 6)
    if report is not None and verdict and verdict["weak"]:
        report.update(weak=True, why=SE.notes(verdict))
    out = limit_nya(fix_self_names(first_person(out, character.get("name") or ""), character))
    out = drop_off_overlays(limit_cutaways(drop_repeats(out, claim, own)), off)
    if scenes != "move":
        out = stay_put(out)                # before stage: a new place clears it (the object came on twice)
    if check is not None:
        out = drop_repeats(grounded.fix(url, model, out, check, log, title, _people(character, others, extra))[0], claim, own)
    return SE.stage(out, spine["object"], title, log) if spine and spine["object"] else out


def _people(character, others, extra):
    """Who may talk in the video: she, her co-stars and whoever the notes name (the regulars)."""
    return " ".join([*(str(c.get("name") or "") for c in (character, *(others or ()))), extra])


def examples_note(kind, title, others, own=()):
    """The 2 example scripts closest to this video (examples.py) - "" when there are none or it fails."""
    try:
        import examples
        return examples.note(kind or "", title, (others[0]["name"] if others else ""), **({"own": own} if own else {}))
    except Exception:
        return ""


def generate_script(url, model, title, character, set_info, lines=6, tone="funny", extra="", temperature=0.85,
                    others=None, polish=True, scenes="auto", explain=False, brainrot=None, hook_style=None,
                    steps=True, facts_first=True, visual=True, game=True, extras=None, story=False, story_tools="",
                    kind="", drafts=4, varied=False, log=print, report=None, source=None, sentences=False,
                    source_idea=False, idea="", idea_where="", learned=False, note="", case=""):
    """report: a dict that gets "weak" + "why" when Story mode's script editor still isn't happy with the script, and "source" =
    the {"url", "title", "text"} it was written from (None: nothing was found, or a made-up kind).
    source: such a one to write from, in any kind of video (source.read); without it Wikipedia is asked (facts_first).
    others: the other main characters in the video, [{"name", "about"}] - they get some lines too.
    scenes: "stay" (one place), "move" (the story travels: 1-3 [@ place] changes) or "auto" (only when it moves).
    brainrot: the words to use (pick_brainrot_words) - the brain rot style is added to the writer's extra notes.
    hook_style: a HOOK_STYLES id (the caller records it on the episode); None = one at random.
    steps: facts -> plan -> two drafts (best kept) -> fix the weak lines (False = one draft + polish, the old way).
    facts_first: look the title up on Wikipedia first (off for made-up kinds: templates.wants_facts).
    visual: the plan also decides what's seen on each line, and visual_plan.apply writes it in as directions.
    extras: the on-screen extras this kind of video uses (templates.extras) - the other HUD kinds are never written.
    game: plan one game, the ending first and an over-the-top middle, then a cold read before the review
    (templates.wants_game: off for the list kinds).
    kind "method": the script picks its shape (method.py, report["shape"]); an old kind underneath decides the rest.
    sentences: the video has Big sentence text (captions "build") - a method video may then use a status tag.
    source_idea: the source is the idea's own page (or one the writer found), not one the user gave: a method story,
    chat or fake-out isn't written from it (as a made-up kind: batch.page_of).
    idea, idea_where: the idea it came from ("topic - angle") and its subreddit: a method story they make a mystery
    (case_file.kind_of) is written by method.CASE_RULES, the idea's names taken out of extra; a claim ends on
    method.CLAIM_RULE's question.
    case: the Case File the video has already ("mystery": opened again, its idea isn't known any more).
    note: the user's own note, also inside extra (a feeling it asks for in brackets may open the video: free_opening).
    learned: a video made without you - your best scripts may be among its examples (report["examples"] = their titles)."""
    if hook_style not in HOOK_STYLES:
        hook_style = pick_hook_style()
    if brainrot:
        extra = (extra + " " + brainrot_rule(brainrot)).strip()
    others = [o for o in (others or []) if isinstance(o, dict) and o.get("name")]
    off = off_overlays()
    if extras is not None:                 # the kind's two extras only (templates.EXTRAS)
        import templates
        off |= set(templates.HUD_EXTRAS) - set(extras)
    if off:
        extra = (extra + " Never write these on-screen extras (they're switched off): "
                 + ", ".join(f"[{k}:]" for k in sorted(off)) + ".").strip()
    shape, own_rules, shape_examples = "", "", ""          # (a method video's examples are its shape's)
    claim = False                          # (method.CLAIM_RULE is in extra)
    alone = None                           # (a mystery's: whose story it is, told_alone)
    if kind == "method":                   # the method: the script picks its shape, an old kind underneath does the rest
        import case_file
        import method
        import templates
        mystery = case == "mystery" or case_file.scary(title, idea, idea_where)      # (a question on any other idea stays the AI's)
        shape = shape_examples = method.pick_shape(title, others, source, url, model, log, mystery=mystery)
        kind, own_rules = method.SHAPE_KIND[shape], method.SHAPE_RULES[shape]
        extra = " ".join(x for x in (own_rules, extra) if x)
        facts_first, game, explain = shape in ("explainer", "list"), templates.wants_game(kind), shape == "explainer"
        story_tools = method.tools_for(title, shape)
        if sentences and "status" not in off:
            story_tools = ", ".join(x for x in (story_tools, STATUS_NOTE) if x)
        else:
            off = off | {"status"}         # (after the note above: never mentioned, only dropped)
        if report is not None:
            report["shape"] = shape
        if case_file.kind_of(title, idea, shape, "on_location", idea_where, case) == "mystery":    # part 6: told as a story
            for part in sorted({idea, *str(idea or "").split(" - ")} - {""}, key=len, reverse=True):
                extra = extra.replace(part, case_file.strip_names(part))          # the idea's own names never reach it
            learned = False                # (quiet and eerie: none of the others sounds like it)
            rules = method.CASE_RULES
            if "Regulars of the show" in extra:      # (actors.writer_note: a guest who was picked comes on and talks)
                rules = rules.replace(method.SOLO, "")
            else:
                alone = character
            extra, tone = f"{rules} {extra}", "quiet and eerie"
        elif case_file.kind_of(title, idea, shape, "stage", idea_where) == "claim":     # (its staging is picked later)
            extra = f"{extra} {method.claim_rule(title)}".strip()       # at the end: the story plan reads only the first 900 characters
            claim = method.CLAIM_RULE in extra
        import factcheck
        if source_idea and shape not in factcheck.METHOD_SHAPES:
            source = None
    import factcheck
    import grounded
    import story_editor as SE
    import templates
    facts, check, src, answer = "", None, dict(source or {}), ""        # check: what the finished lines are held against
    if not src and (story or steps):
        if facts_first:
            research(title, log, url, model, src, topic=str(idea or "").split(" - ")[0])
        elif names_someone(title):         # a made-up kind knows who it is about, nothing in it has to be true
            facts = research(title, log, url, model, brief=True)[1]
    if src and story and kind not in templates.MADE_UP and (not kind or templates.wants_game(kind)) and SE.OPEN_END not in extra \
            and SE.QUESTION.match(title):
        answer = SE.answer(url, model, title, grounded.Picked(src["text"]), log)
        if answer == "" and facts_first and (source_idea or not source):
            src = {}                       # not a page you gave: as if none was found
        elif answer == "":
            extra = f"{grounded.UNANSWERED} {extra}".strip()
    if src:
        facts = check = grounded.Picked(src["text"])
    elif facts_first and (story or steps):
        guess = kind in factcheck.TEMPLATES                   # its own rules want true explanations: it made them up (2026-12-17)
        if guess:
            import templates
            extra, kind, game, explain = extra.replace(own_rules or templates.get(kind)["script"], grounded.GUESS), "mini_story", "chain", False
            if shape:                      # a guess: no model to show, no explainer examples with their verdicts
                story_tools, shape_examples = method.tools_for(title, "story"), ""
        if shape == "list":                # a method list: well-known facts, every claim checked before it renders (factcheck)
            check, extra = " ", (grounded.LIST_NO_SOURCE + " " + extra).strip()
        else:
            check, extra = " " if guess else "", (grounded.NO_FACTS + " " + extra).strip()        # in front: the plans read 900 characters of it
    if report is not None:
        report["source"] = src or None
    own = []
    if learned:
        try:
            import examples
            own = examples.best(shape_examples or kind, title, [o["name"] for o in others], idea, off, url, model)
        except Exception as exc:
            log(f"  [learn] your best scripts couldn't be used ({exc.__class__.__name__}: {exc})")
        if own and report is not None:
            report["examples"] = [e["title"] for e in own]
    if story:                              # Story mode: one call, the script's own words only
        import templates
        return _shaped(story_script(url, model, title, character, set_info, lines, tone, extra, others, scenes, facts,
                                    hook_style, off | (set(templates.HUD_EXTRAS) - set(extras or ())), temperature, log,
                                    tools=story_tools, kind=kind, drafts=drafts, varied=varied, report=report, check=check,
                                    example_kind=shape_examples, shape=shape, own=own, answer=answer or ""), shape, alone, claim, note)
    system = writer_system(title, tone, extra, scenes, explain, others, hook_style)
    bare = ("walk_off",) if shape == "fakeout" else ()
    plan = None
    if steps:
        plan = plan_script(url, model, title, character, lines, tone, extra, facts, others=others, visual=visual,
                           game=game)
        share = topic_share(plan, title, facts) if plan else 1.0
        if share < OFF_TOPIC:
            n_on, n_all = round(share * len(plan["beats"])), len(plan["beats"])
            log(f"  [writer] the plan left the topic ({n_on} of {n_all} steps about it) - planning it once more")
            again = plan_script(url, model, title, character, lines, tone,
                                (extra + f" Your last plan left the topic: only {n_on} of {n_all} steps were about "
                                 f"'{title}'. EVERY step must be about it - no unrelated object or body part.").strip(),
                                facts, others=others, visual=visual, game=game)
            if again and topic_share(again, title, facts) > share:
                plan = again
        if plan:
            log(f"  [writer] plan: {plan['answer'][:90]}")
            if plan.get("game"):
                log(f"  [writer] the game: {plan['game'][:120]}")
    shown = examples_note(shape_examples or kind, title, others, own)
    draft = _own_words(url, model, system, shown, title, log)
    user = (
        f"Video title: {title}\n"
        f"Character: {character.get('name', 'the character')}. {character.get('about', '')} {bits_note(character)}\n"
        + name_rule(character) + "\n" + shown
        + ("Other main characters in this video (they talk too - give each of them a few lines, reacting to and "
           "talking with the main character). Start each of their lines with EXACTLY the name shown here and a "
           "colon, even if the description calls them something else:\n"
           + "".join(f"- {o['name']} (write \"{o['name']}: ...\"): {str(o.get('about') or '')[:300 + o.get('more', 0)]}\n"
                     for o in others) if others else "")
        + "Put every line on its own line.\n"
        + f"Location: {set_info.get('name', '')} - {set_info.get('description', '')}\n"
        f"Tone: {tone}. Number of lines: {int(lines)}.\n"
        + {"stay": "Keep the whole video in this one location - no [@ ...] scene changes.\n",
           "move": "The story travels: move to 1 to 3 other places along the way, each marked with [@ place].\n"}
          .get(scenes, "Only use [@ place] if the story really goes somewhere else.\n")
        + (f"Extra notes: {extra}\n" if extra else "")
        + grounded.note(facts, "True background facts you can use (say them simply)", 1200)
        + (("The story's spine (use it - never write these words as labels):"
            + (f" what's at stake for the viewer: {plan['stakes']};" if plan.get("stakes") else "")
            + (f" the big question: {plan['question']};" if plan.get("question") else "")
            + (f" the head fake: {plan['head_fake']}." if plan.get("head_fake") else "") + "\n")
           if plan and (plan.get("stakes") or plan.get("question") or plan.get("head_fake")) else "")
        + ((f"THE GAME (every line is a step of it, played straight): {plan['game']}\n" if plan.get("game") else "")
           + (f"The story: {plan['story']}\n" if plan.get("story") else "")
           + (f"The ending (the last line lands this): {plan['ending']}\n" if plan.get("ending") else "")
           + (f"The over-the-top middle (one line, played straight): {plan['middle']}\n" if plan.get("middle") else "")
           if plan else "")
        + ("THE PLAN - write exactly one line for each step, in this order:\n"
           + "".join(f"{i + 1}. {b}" + (f" (on screen: {v['show']})" if v.get("show") else "") + "\n"
                     for i, (b, v) in enumerate(zip(plan["beats"], plan.get("visuals") or [{}] * len(plan["beats"]))))
           + ("Name the thing that's on screen in its line, so the viewer hears what they see.\n"
              if any(v.get("show") for v in plan.get("visuals") or []) else "") if plan else "")
        + NO_ROLES + "Write the script now."
    )
    beats = plan["beats"] if plan else []
    drafts = []
    temps = (temperature, max(0.5, temperature - 0.25)) if steps else (temperature,)
    for t in temps:
        try:
            got, bad = draft(user, t, lines, others, character, bare)
            got = carry_speakers(got, beats, others)
        except Exception as exc:
            if not drafts and t == temps[-1]:
                raise
            log(f"  [writer] a draft failed ({exc.__class__.__name__})")
            continue
        if got:
            drafts.append((score_script(got, bad, title, beats, lines), got, bad))
    if not drafts:
        raise RuntimeError("The model returned no usable lines - try again or pick another model.")
    drafts.sort(key=lambda d: -d[0])
    # too short for the video it's meant to be (auto-made videos of 3-5 lines, ~15 s, 2026-12-03): one more draft
    if steps and len(drafts[0][1]) < max(4, int(lines * 0.6)):
        log(f"  [writer] only {len(drafts[0][1])} of {lines} lines - writing it once more")
        try:
            got, bad = draft(user + f"\nWrite ALL {int(lines)} lines.", temperature, lines,
                              others, character, bare)
            got = carry_speakers(got, beats, others)
            if got:
                drafts.append((score_script(got, bad, title, beats, lines), got, bad))
                drafts.sort(key=lambda d: (-(len(d[1]) >= max(4, int(lines * 0.6))), -d[0]))
        except Exception as exc:
            log(f"  [writer] the longer draft failed ({exc.__class__.__name__})")
    best_score, out, bad = drafts[0]
    if len(drafts) > 1:
        log(f"  [writer] 2 drafts scored {drafts[0][0]:.0f} / {drafts[1][0]:.0f} - kept the better one")
    if steps:
        notes = ""
        cr = cold_read(url, model, title, out)
        if cr:
            log(f"  [writer] cold read: {cr['joke'][:90]}" + (f" - lost at {cr['lost']}" if cr["lost"] else "")
                + (f", stiff {cr['stiff']}" if cr["stiff"] else "") + (f", off {cr['off']}" if cr["off"] else ""))
        notes = cold_notes(cr, (plan or {}).get("game", ""), stiff_lines(out))
        said = role_lines(out)
        if said:
            notes += ("\nLine(s) " + ", ".join(str(i + 1) for i in said) + " say the plan's step names out loud "
                      "('the big question', 'the stakes'...) - rewrite them to DO that step: ask the real question, "
                      "make the real turn.")
        she = third_person_lines(out, character.get("name") or "")
        if she:
            notes += ("\nThe main character talks about herself as 'she' in line(s) " + ", ".join(str(i + 1) for i in she)
                      + " - she is the one speaking: rewrite them with 'I' / 'my'.")
        out, n_fixed = review_script(url, model, title, out, tone, facts, beats, game=(plan or {}).get("game", ""),
                                     notes=notes, guess=grounded.GUESS in extra, claim=claim)
        if n_fixed:
            log(f"  [writer] the check rewrote {n_fixed} weak line(s)")
        out, _ = tidy_writer_lines(out, character, bare=bare)
        out = first_person(out, character.get("name") or "")
    elif polish:
        out = polish_script(url, model, title, out, tone)
        out, _ = tidy_writer_lines(out, character, bare=bare)
    out = limit_nya(fix_self_names(out, character))
    if check is not None:
        out, _ = grounded.fix(url, model, out, check, log, title, _people(character, others, extra))
    if plan and visual and plan.get("visuals"):
        import visual_plan
        out = visual_plan.apply(out, plan["beats"], plan["visuals"], log=log, title=title)
    out = drop_off_overlays(limit_cutaways(drop_repeats(out, claim, own)), off)
    return _shaped(stay_put(out) if scenes == "stay" else out, shape, alone, claim, note)


def told_alone(lines, character):
    """A mystery is a solo story (the user, 2026-12-23: a speaking guest cost it its Case File): what a guest says is
    said by her ("[+mom enter] Mom: It's a map, Lavender." -> "It's a map."), and that guest never comes on. Somebody who
    was never on is quoted ("My mom said: run", a "Mom:" by now -> 'Mom said, "Run"'). A ghost or shadow stays, silent."""
    import method
    mine = {str(character.get(k) or "").lower() for k in ("name", "id")} - {""}
    brought = {w.lower() for ln in direct_lines.bring_labelled(lines, dict.fromkeys(mine, ""))
               for b in re.findall(r"\[([^\]]*)\]", ln) for w in re.findall(r"\+([A-Za-z]\w*)", b)}
    speakers = {**{w.replace("_", " "): w for w in brought}, **dict.fromkeys(mine, "")}
    first = ({n.lower() for n in FIRST_NAMES} | actors.MALE_NAMES) - mine
    heads = [method.LABEL_RX.match(ln) for ln in lines]
    labels = [m.group(1).replace("_", " ").lower() if m else "" for m in heads]
    who = [re.sub(r"^the[ _]", "", direct_lines.label_speaker(x, speakers) or (x if x in first else "")).replace(" ", "_") for x in labels]
    name = re.escape(str(character.get("name") or "").strip())
    came = {}                              # who is brought on -> every word in their brackets
    for w, rest in (m for ln in lines for b in re.findall(r"\[([^\]]*)\]", ln) for m in re.findall(r"\+([A-Za-z]\w*)([^,\]]*)", b)):
        came.setdefault(w.lower(), []).extend(rest.lower().split())
    gone = {w for w in who if w and not re.search("ghost|shadow", " ".join([w, *came.get(w, ())]))}
    out = []
    for ln, m, w in zip(lines, heads, who):
        if w:
            said = re.sub(r"""^["\u201c]([^"\u201c\u201d]*)["\u201d]$""", r"\1", ln[m.end(1):].lstrip(" :").strip())
            if name:                       # her own name, called by the guest
                said = re.sub(rf"(?i)(?:,|\b(hey|hi|hello|oh))\s+{name}(?=\s*(?:[,.!?;…–—]|$))", r"\1", said)
                said = re.sub(rf"(?i)(^|[.!?…]\s+){name}\s*[,.!?…–—]+\s*(\w|$)", lambda c: c[1] + c[2].upper(), said).strip()
            said = said[:1].upper() + said[1:]
            if w in came:
                said = said or "Someone said my name..."                   # (only her name: maybe the last scare)
            else:
                teller = m.group(1).replace("_", " ").strip()
                words, family = teller.lower().split(), ("mom", "mum", "mommy", "dad", "daddy", "grandma", "grandpa", "granny", "nana")
                if words[0] not in ("the", "my", "a", "an", "our", *family) and words[-1] not in first \
                        and direct_lines.cast_kind(words[-1]) == "person":              # "Old Man", not "Evelyn" / "Aunt Rosie"
                    teller = "The " + teller.lower()
                teller = teller[:1].upper() + teller[1:]
                quote = said.replace('"', "'")
                said = f'{teller} said, "{quote}"' if said else f"{teller} said my name..."
            ln = ln[:m.start(1)] + said
        out += method._parts([ln], lambda i, p: not (p.startswith("+") and re.match(r"\w*", p[1:].lower())[0] in gone))
    return [ln for ln in out if ln.strip()]


def _shaped(lines, shape, alone=None, claim=False, note=""):
    """The finished script without bars that never change or its own feeling word on the first line, in its method shape
    (shape "" = an old kind: as it is):
    two place changes at most, one status tag a line, no straight-on view (its staging picks those, a small model copies them
    from the examples), an explainer's model only when the studio has one.
    alone: the character who tells a mystery by herself (told_alone). claim: its question gets the last line for itself."""
    lines = free_opening(drop_flat_bars(out_of_ten(lines)), note)
    if not shape:
        return lines
    import method
    lines = method.one_status(method.cap_places(told_alone(lines, alone) if alone else lines, 2))
    lines = method._parts(lines, lambda i, p: p.lower() not in method.STRAIGHT)
    if claim:
        lines = method.own_question(lines)
    if shape == "explainer":
        import story_editor
        lines = method.keep_shows(lines, story_editor.in_library)
    return lines


def stay_put(lines):
    """One place: "[@ ...]" parts out of the brackets (a draft moved anyway - '[@ a quiet room with an empty chair]'
    in a Deep theory became the Vending Hall, 2026-12-12)."""
    out = []
    for ln in lines:
        ln = re.sub(r"\[([^\]]*)\]", lambda m: (lambda k: f"[{k}]" if k else "")(
            ", ".join(p.strip() for p in m.group(1).split(",") if p.strip() and not p.strip().startswith("@"))), ln)
        ln = re.sub(r"\s{2,}", " ", ln).strip()
        if ln:
            out.append(ln)
    return out


def drop_repeats(lines, claim=False, own=()):
    """A line saying what an earlier one said goes (the check's new line repeated its neighbour - "He taps his paw..."
    x2; a rituals video ended on four lines of "Pip, which tiny ritual would you try?", 2026-12-10): 60 % of its words
    already in one earlier line. The last line may echo the first (the loop ending), a claim's question (claim) any of them.
    own: the examples it was shown (examples.best) - a line of 4+ words copied from one goes too, never the first (a kind's
    set opening) or the last."""
    import method

    def words(ln):
        m = _LINE_HEAD.match(ln)
        return set(re.findall(r"[a-z']{3,}", (m.group(2) if m else ln).lower())) - {"nya", "and", "the", "you", "that"}
    kept, sets, shown = [], [], [words(ln) for e in own for ln in e["script"].splitlines()]
    for i, ln in enumerate(lines):
        ws = words(ln)
        last = i == len(lines) - 1
        if ws and not (claim and last and method.YES_NO.search(ln)) and any(len(ws & o) >= max(2, 0.6 * len(ws)) for o in (sets[1:] if last else sets + (shown if i and len(ws) > 3 else []))):
            continue
        kept.append(ln)
        sets.append(ws)
    return kept


def polish_script(url, model, title, lines, tone="funny", temperature=0.4):
    """An editor's second pass over a script: correct, natural English, each line following from the last, the
    title's question really answered (a true fact, said simply), no joke used twice, a punchline that lands at the
    end, max 14 words a line. Only the spoken words change: every line keeps its own [directions] and "Name:" (the
    model is shown them but its copies are ignored), and the line count stays the same. Any problem -> the script
    as it was."""
    if not lines:
        return lines
    heads, texts = [], []
    for ln in lines:
        m = _LINE_HEAD.match(ln)
        heads.append(m.group(1) if m else "")
        texts.append((m.group(2) if m else ln).strip())
    system = ("You are the script editor for short, funny animated Reels for adults where a character answers "
              "a curious question. First list what is wrong with the script, then rewrite the spoken lines to fix "
              "it. Check: wrong or made-up facts (the title's question must get a real, true answer, said simply - "
              "a joke can exaggerate, but the answer itself is true); broken or unnatural English and made-up words; "
              "lines that don't follow from the one before; a joke or idea used twice; a weak first line (it must be a "
              "hook of at most 8 words - a surprising claim or bold question, never a greeting or \"Today we...\"); "
              "an ending that doesn't land "
              "(the last line is a punchline); more than 14 words in a line; slurs (swearing, innuendo and crude meme jokes are fine); the main character telling "
              "what someone else says (\"Mom says...\") instead of letting them say it, or talking about someone "
              "who never appears; \"nya\" (or any catchphrase) more than twice. Keep the same number of "
              "lines in the same order, each line keeping its job (who speaks, names and +name words exactly). "
              "Reply with JSON only: "
              '{"problems": ["..."], "lines": ["...", "..."]}')
    user = (f"Title: {title}\nTone: {tone}\nLines (the part in front of each line is the stage direction - "
            "don't write it in your answer):\n" + "\n".join(f"{i + 1}. {h}{t}" for i, (h, t) in
                                                           enumerate(zip(heads, texts))))
    try:
        r = llm.chat_json(url, model, system, user, temperature)
        new = r.get("lines")
    except Exception:
        return lines
    if not (isinstance(new, list) and len(new) == len(lines) and all(isinstance(x, str) and x.strip() for x in new)):
        return lines
    out = []
    for h, old, nw in zip(heads, texts, new):
        nw = re.sub(r"^\s*\d+[.)]\s*", "", nw.strip().strip('"'))
        m = _LINE_HEAD.match(nw)                   # the editor copied the direction/name anyway: drop its copy
        if m and m.group(1).strip():
            nw = m.group(2).strip()
        lost = set(re.findall(r"\+[a-z0-9_]+", old)) - set(re.findall(r"\+[a-z0-9_]+", nw))
        if not nw or len(nw.split()) > 22 or lost or "[" in nw:
            nw = old                               # too long, or it dropped someone's entrance: keep the original
        out.append(h + nw)
    return out


def translate_lines(url, model, lines, language, temperature=0.2):
    """English lines -> the same lines in `language`, in order. One request for all of them; if the model returns the
    wrong number of lines, each line is translated on its own. Raises when Ollama can't be reached."""
    system = (f"You translate the spoken lines and on-screen text of a short, funny animated video from English into "
              f"{language}. Natural, everyday spoken {language} that sounds good read aloud, same meaning, tone and "
              f"jokes, about the same length. Keep names of people and characters as they are. Write numbers the "
              f"way a {language} speaker would say them. Reply with JSON only: "
              '{"lines": ["...", "..."]} - exactly one translated line for each input line, in the same order.')
    if not lines:
        return []
    user = "Lines:\n" + json.dumps(list(lines), ensure_ascii=False)
    try:
        out = llm.chat_json(url, model, system, user, temperature).get("lines")
    except ValueError:
        out = None
    if isinstance(out, list) and len(out) == len(lines) and all(isinstance(x, str) and x.strip() for x in out):
        return [x.strip() for x in out]
    res = []                                   # one at a time when the batch came back wrong
    for line in lines:
        o = llm.chat_json(url, model, system, "Lines:\n" + json.dumps([line], ensure_ascii=False), temperature).get("lines")
        if not (isinstance(o, list) and o and isinstance(o[0], str) and o[0].strip()):
            raise ValueError(f"the model couldn't translate: {line[:60]}")
        res.append(o[0].strip())
    return res


TITLE_STARTS = ["What if", "How does", "Why is", "Why do", "What does", "How can", "What happens if",
                "How much", "How big", "Is it possible", "What would happen if", "How long"]
TITLE_JUNK = re.compile(r"\b(nya+|nyan|meow+|uwu|owo)\b[!?.,~]*", re.I)     # interjections only ("purr" can be a topic)


def clean_title(t):
    t = TITLE_JUNK.sub("", t)
    t = re.sub(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]", "", t)          # no emoji
    t = re.sub(r"\s{2,}", " ", t).strip(" -~,.!")
    if t and not t.endswith("?") and title_forms.ASKS.match(t):          # ("When your computer freezes" asks nothing)
        t += "?"
    return t[:1].upper() + t[1:]


def _asks(starts):
    """Are titles with these starts questions? (No starts = TITLE_STARTS: yes.)"""
    return not starts or any(title_forms.ASKS.match(s) for s in starts)


def _unasked(t):
    """A statement the AI put a question mark behind: without it."""
    return t if title_forms.ASKS.match(t) else t.rstrip("?")


def generate_titles(url, model, character, theme="", count=8, temperature=1.0, starts=None, hint=""):
    """Curiosity titles like the reference channel: plain questions about the world ("What if every ant
    vanished?", "How heavy is a cloud?"). The character presents them, so she isn't in the title, and there's no
    "nya", cat words or emoji."""
    asks = _asks(starts)
    system = ("You write titles for short educational-but-funny Reels that answer one curious question about the "
              "world (science, nature, space, the body, history, everyday things). Each title is a simple, "
              "plain-English question that makes people want to know the answer, for example:\n"
              "What if every ant on Earth vanished?\nHow heavy is a cloud?\nWhy is the sky blue?\n"
              "What does the inside of a volcano look like?\nHow can a plane stay in the air?\n" if asks else
              "You write titles for short funny Reels. Each title is a simple, plain-English statement that makes people "
              "curious, never a question.\n") + (
              f"Start each title with one of: {', '.join(starts or TITLE_STARTS)} (mix them"
              + (", don't only use 'What if').\n" if not starts else ").\n")
              + (f"Each title is about {hint}.\n" if hint else "")
              + "Rules: under 10 words; no character names, no cat sounds or cat words (no 'nya', 'meow', 'purr', "
              "'catgirl'), no emoji, no hashtags, no quotes, no numbering. Output ONLY the titles, one per line.")
    user = ((f"Topic: {theme}\n" if theme else "Any topic - surprise me with things people wonder about.\n")
            + f"Give {int(count)} different titles.")
    out = []
    # a list of short titles is ~20 tokens each: a cap well above that ends a run-on answer in seconds
    for t in _clean_lines(llm.chat(url, model, system, user, temperature, max_tokens=60 * int(count) + 200),
                          people=False):
        t = clean_title(t) if asks else _unasked(clean_title(t))
        if 8 < len(t) < 90 and t.lower() not in (x.lower() for x in out):
            out.append(t)
    return rank_titles(url, model, out[: int(count)])


# ---- nothing that's posted tells the ending (the user, 2026-12-17: "make sure video titles that get posted, comments and
# descriptions dont reveal the ending"). The AI gets only the opening; what it writes is checked against the rest.
NO_SPOILER = ("Never tell how it ends and never give the answer, not even as a guess or a hint: no names, numbers or "
              "things the viewer is meant to find out by watching. Make them curious instead. ")
OPENING = 0.4            # the share of the lines the AI sees: half let a countdown's number 1 in when a chat followed it
# Words that say nothing about an ending: picked from the most used ones in 1,610 real scripts, nouns left out.
ORDINARY = Q_STOP | set("""and but or nor not no yes yeah nope now here there again already always never once twice first last next soon
later today tomorrow tonight before after during while until since because though although however maybe perhaps probably
actually basically literally honestly seriously totally really exactly definitely obviously apparently suddenly finally
completely absolutely perfectly officially instantly barely almost mostly entirely kinda pretty quite too enough rather instead
else anyway anymore otherwise together apart away back down off onto out over under around through between behind above across
along against inside outside without until near far each every other another both either same own such few less least lot lots
bit little tiny small big bigger biggest huge giant great good better best bad worse worst nice fine okay cool fun funny weird
strange wild crazy silly cute simple easy hard real true right wrong sure ready new old long short high low full whole single
different special perfect amazing incredible surprising unexpected secret hidden mystery ordinary normal common certain
we us our ours she her hers he him his himself herself itself myself yourself themselves ourselves someone somebody something
somewhere anyone anything anywhere everyone everybody everything everywhere nobody nothing nowhere none one ones who whoever am isn
aren wasn weren don doesn didn won couldn wouldn shouldn hasn haven hadn ain ill ive youre youll youve youd theyre theyll theyve
weve shes hes hed thats whats whos heres theres lets dont doesnt didnt cant wont isnt arent wasnt wouldnt couldnt shouldnt im id
got get gets getting gotten give gives giving gave given go goes going gone went come comes coming came take takes taking took
taken make made making keep keeps keeping kept let put puts say says saying said tell tells telling told talk talking ask asks
asking asked answer question know knows knowing knew known think thinks thinking thought guess guessing believe feel feels
feeling felt look looks looking looked see sees seeing saw seen watch watches watching watched show shows showing showed hear
heard find finds finding found want wants wanted need needs needed try tries trying tried use uses using used help start starts
starting started stop stops stopped end ends ending finish happen turn turns turning turned become becomes mean means meant seem
seems call called hold stay stays leave left work works working change changes changed wait waiting imagine remember forget
discover learn explore reveal figure wonder wondering love loves hate enjoy like pick choose vote share follow comment send drop
click join chat check play ever even still yet may might must shall ought cannot have thing things stuff way ways kind sort part
point reason idea fact facts truth story video videos reel short shorts episode channel time times day days minute minutes moment
life world people person friend friends guy guys hey hello wow whoa omg god oh ah um ok please thanks thank welcome nya
nyaa meow cat cats catgirl girl lavender animation lowpoly lowkey gonna gotta wanna bet top side team favorite favourite
opinion thoughts below number truly simply surprisingly wonderful ultimate main total
hasnt havent hadnt couldve wouldve shouldve mustve win wins winner matter matters fast slow quick quickly plain forever buy pay night morning extra add stuck happy sad brain head room home house energy
character""".split())
NUMBERS = {w: str(i) for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve".split())}
BIG = {"hundred": 100, "grand": 1000, "k": 1000, "thousand": 1000, "million": 10 ** 6, "billion": 10 ** 9}
# the closing line after the payoff ("Comment GOLD and I'll send you...", "Follow for more", "Which one would you pick?")
CLOSER = re.compile(r"\b[Cc]omment [A-Z0-9]{2,}\b|\b(?:[Ff]ollow|[Ss]ubscribe) (?:me|us|for|to)\b")


def _word_key(w):
    """One form for plurals, endings and number words: puppies ~ puppy, deepfakes ~ deepfake, three = 3."""
    w = NUMBERS.get(w, w)
    return re.sub(r"(?:ies|es|ing|ed|s|y|e)$", "", w) if len(w) > 4 else w[:-1] if len(w) == 4 and w[-1] == "s" else w


def _fold(text):
    t = "".join(c for c in unicodedata.normalize("NFKD", str(text or "")) if not unicodedata.combining(c)).lower()
    return re.sub(r"(?<=\d),(?=\d{3})", "", re.sub(r"['\u2019\u02bc]s\b|['\u2019\u02bc]", "", t))


def _telling_words(text):
    """The words of a text that can give something away: numbers, names, things - not ORDINARY ones."""
    t = re.sub(rf"\b(\d+|{'|'.join(NUMBERS)}) ?({'|'.join(BIG)})\b",
               lambda m: str(int(NUMBERS.get(m[1], m[1])) * BIG[m[2]]), _fold(text))
    short = {w.lower() for w in re.findall(r"\b[A-Z]{2}\b", str(text or ""))}              # AI, TV
    return {_word_key(w) for w in short.union(re.findall(r"\d+|[^\W\d_]{3,}", t)) if w not in ORDINARY and w != "1"}


def split_ending(title, lines):
    """A script's spoken lines -> (the opening the AI may see, the words only the rest says). One entry = one whole line.
    The keyword / follow-me line is neither: it isn't the ending."""
    lines = [ln for ln in lines if str(ln).strip() and not CLOSER.search(str(ln))]
    cut = max(1, int(len(lines) * OPENING))
    known = _telling_words("\n".join([title or "", *lines[:cut]]))
    return lines[:cut], {w for w in _telling_words("\n".join(lines[cut:])) - known      # hack ~ hackers, not water ~ watermelon
                         if not any(min(len(w), len(k)) > 3 and abs(len(w) - len(k)) < 3 and (w.startswith(k) or k.startswith(w)) for k in known)}


def no_spoilers(text, secret):
    """The text without the sentences that use a word only the ending says; "" when nothing real is left."""
    keep = [x for x in re.split(r"(?<=[.!?\u2026])\s+|\n+", str(text or "").strip()) if not _telling_words(x) & secret]
    out = " ".join(keep).strip()
    return out if re.search(r"[^\W\d_]", re.sub(r"#\w+", "", out)) else ""


def spoiler_tag(tag, secret):
    """Does a hashtag say a word of the ending, also glued to another one (#nestlecoffee)?"""
    t = _fold(tag).strip("# ")
    words = {w for w in secret if len(w) > 3 and not w.isdigit()} | {n for n, d in NUMBERS.items() if d in secret and len(n) > 3}
    return (bool(_telling_words(re.sub(r"(\d+)", r" \1 ", t)) & secret) or any(w in t for w in words) or t in secret
            or t.startswith(short := tuple(w for w in secret if len(w) == 3 and w.isalpha())) or t.endswith(short))


def spoken_lines(script):
    """A script's lines without the [directions] and the name of who speaks."""
    lines = (re.sub(r"^[\w' .-]{1,30}:\s", "", re.sub(r"\[[^\]]*\]", " ", ln).strip()).strip() for ln in str(script or "").splitlines())
    return [ln for ln in lines if ln]


def title_tells(title, script):
    """Does a title picked before the script say a name or a number that only the ending says ("Was Nacho the waiter's
    name?")? Plain words don't count: on 260 real videos they were
    nearly always the title's own subject, only said late."""
    lines = spoken_lines(script)
    start, secret = split_ending("", lines)
    rest = " ".join(ln for ln in lines if ln not in start and not CLOSER.search(ln))
    named = _telling_words(" ".join(re.findall(r"(?<=[a-z,] )[A-Z][^\W\d_]+|\d[\d,]*", rest)))     # a capital inside a sentence
    return bool(_telling_words(title) & secret & named)


def plain_titles(script):
    """Titles without the AI, from the opening's own sentences: its questions first."""
    got = [clean_title(x) for ln in split_ending("", spoken_lines(script))[0] for x in re.split(r"(?<=[.!?\u2026])\s+", ln)]
    return sorted((t for t in got if 8 < len(t) < 90 and len(t.split()) > 2), key=lambda t: not t.endswith("?"))


def title_from_script(url, model, character, script, old_title="", starts=None, hint=""):
    """A title that fits the FINISHED script (videos made without you): the title is picked from the idea before the
    script, and the writer then follows the idea or the kind - "What If Every Character Was a Puppy?" over a fake-lore
    script about a jar of pickled gnomes (the user, 2026-12-15: "the title doesn't make sense to the script, but I do
    like the scripts"). -> the best new title that shares a real word with the script, else "" (keep the old one)."""
    import re as _re
    lines = spoken_lines(script)
    if len(" ".join(lines).split()) < 8:
        return ""
    opening, secret = split_ending(old_title, lines)
    spoken = " ".join(opening)[:1500]
    rest = " ".join(ln for ln in lines if ln not in opening)[:1200]
    asks = _asks(starts)
    system = ("You write the title for a short funny Reel whose script is below. The title must say what THIS script "
              "is about - its subject, its main thing or its big claim - so a viewer who reads the title and then "
              "watches gets what was promised. "
              "Name the subject itself in the plain words of how it starts, never something vague ('trouble', 'a legend', "
              "'something strange'). Never tell how it ends or what the answer is. "
              + (f"Start it with one of: {', '.join(starts)}. " if starts else "")
              + (f"The kind of video: {hint}. " if hint else "")
              + f"Rules: under 10 words, {'a question or a ' + repr('What if') if asks else 'a statement, never a question'}, plain English, no character names, no cat sounds, "
              "no emoji, no hashtags, no quotes. Give 4 different titles, one per line, nothing else.")
    user = (f"The old title (it doesn't fit the script well): {old_title}\n\n" if old_title else "") + (
        f"How it starts:\n{spoken}\n\nHow it goes on (SECRET, only so you know what it's about; nothing from here may be in "
        f"a title):\n{rest}")
    try:
        got = [clean_title(t) if asks else _unasked(clean_title(t)) for t in _clean_lines(llm.chat(url, model, system, user, 0.7, max_tokens=400), people=False)]
    except Exception:
        return ""
    words = {w[:5] for w in _re.findall(r"[a-z]{4,}", f"{spoken} {rest}".lower())}
    got = [t for t in got if 8 < len(t) < 90 and {w[:5] for w in _re.findall(r"[a-z]{4,}", t.lower())} & words
           and no_spoilers(t, secret)]
    if not got:
        return ""
    subject = _telling_words("\n".join([old_title or "", *opening]))
    got = [t for t in rank_titles(url, model, got) or got if no_spoilers(t, secret)]       # ranking may reword one
    return min(got, key=lambda t: not _telling_words(t) & subject, default="")            # the best that names the subject


def rank_titles(url, model, titles):
    """The titles best first: a second look scores each one (makes you curious, clear, correct English, a
    question with a real answer). A title with broken grammar is fixed when the fix is small. Any problem -> as
    they were."""
    if len(titles) < 2:
        return titles
    system = ("You judge titles for short educational-but-funny Reels. For each title give a score from 1 to 10: "
              "how much it makes people curious, how clear and short it is, and, only for a question, whether it has "
              "a real answer. Fix its English if it is wrong (keep the meaning). Reply with JSON only: "
              '{"titles": [{"title": "the title (fixed if needed)", "score": 1-10}, ...]} - same order, same number.')
    try:
        r = llm.chat_json(url, model, system, "Titles:\n" + "\n".join(titles), 0.2,
                           max_tokens=80 * len(titles) + 300).get("titles")
        if not (isinstance(r, list) and len(r) == len(titles)):
            return titles
        scored = []
        for i, (orig, x) in enumerate(zip(titles, r)):
            t = clean_title(str(x.get("title") or orig)) if isinstance(x, dict) else orig
            if not (8 < len(t) < 90) or abs(len(t) - len(orig)) > 25:
                t = orig                           # a rewrite, not a fix: keep the original
            sc = float(x.get("score") or 0) if isinstance(x, dict) else 0.0
            scored.append((-sc, i, t))
        return [t for _, _, t in sorted(scored)]
    except Exception:
        return titles



def social_copy(url, model, title, lines, temperature=0.7):
    """Caption + hashtags for a finished video. -> {"caption", "hashtags": [...], "youtube_title", "discord"}.
    The trendy discovery tags (#fyp, #shorts...) are added per platform by postiz.py; this picks topic tags.
    `lines` = whole spoken lines. A field that would tell the ending comes back "" (postiz.captions has a plain one)."""
    opening, secret = split_ending(title, lines)
    system = ("You write social media copy for short animated Reels/Shorts starring a cute low-poly catgirl who "
              "answers curious questions. Reply with JSON only:\n"
              '{"caption": "1-2 short punchy sentences that hook viewers and tease the answer, may end with a '
              'question to drive comments, at most 2 emoji, no hashtags", '
              '"hashtags": ["8-10 specific hashtags about the TOPIC people actually search, e.g. #science #ants '
              '#funfacts #didyouknow #animation - lowercase, no spaces"], '
              '"youtube_title": "catchy title under 70 characters, may end with #shorts", '
              '"discord": "a friendly 1-2 sentence announcement for a Discord server, no hashtags", '
              '"comment": "the first comment under the post: one short question about THIS video that viewers want '
              'to answer (pick a side, guess, share theirs), at most 1 emoji, no hashtags"}\n'
              "Don't use the words nya or meow. Don't invent facts that aren't in the script. You only see how the video "
              "starts. " + NO_SPOILER.strip())
    user = f"Title: {title}\nThe start of the script:\n" + "\n".join(opening)
    r = llm.chat_json(url, model, system, user, temperature)
    got = r.get("hashtags") or []                 # gemma3 often puts them all in one string: "cats #physics #tables"
    if isinstance(got, str):
        got = [got if re.search(r"[#,]", got) else got.replace(" ", ",")]
    tags = ["#" + t.strip() for x in got if isinstance(x, str) and "hashtag" not in x.lower()     # the prompt's own words
            for t in re.split(r"[#,]", x) if t.strip()]
    said = lambda k, junk=TITLE_JUNK: no_spoilers(junk.sub("", str(r.get(k) or "")), secret)  # noqa: E731
    return {"caption": said("caption"), "hashtags": [t for t in tags if not spoiler_tag(t, secret)],
            "youtube_title": said("youtube_title"), "discord": said("discord"),
            "comment": said("comment", re.compile(r"#\w+"))[:300]}
