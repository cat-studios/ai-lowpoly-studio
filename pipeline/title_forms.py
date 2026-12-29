"""At most half of the titles are questions (186 of the last 200 were, 2026-12-28). A video is written, researched and
directed from its question; only then its title may become one of the FORMS: an opener about herself or the viewer + the
same question inside the sentence ("I never knew why cats purr"). So a title never claims anything its question didn't."""
import random
import re
from pathlib import Path

import settings

MADE = Path(__file__).resolve().parent.parent / "build" / "title_questions.json"        # {title: the question it was made from}
KEPT = 3000
FORMS = {
    "confession": ("I was too shy to ask", "I pretended to know", "I never knew"),
    "story": ("I spent all night wondering", "I got obsessed with", "I had to find out"),
    "command": ("Stop pretending you know", "Ask me", "Never ask me"),
    "statement": ("Nobody ever told me", "We need to talk about", "I can't stop thinking about"),
    "number": ("Day 47 of asking", "Day 3 of wondering", "3 am and still wondering"),
}
FORM_OF = {opener: form for form, openers in FORMS.items() for opener in openers}
WINDOW = 10              # the last videos that decide what the next title is
LONGEST = 70             # characters: the longest title so far had 69

# The kinds whose title has to ask: a guess, a choice, a claim to check, her talking to the viewer
ASKING_KINDS = {"guess_what", "this_or_that", "myth_or_fact", "talk_to_you", "talk_show"}
_AUX = r"(?:is|are|was|were|do|does|did|can|could|will|would|should|has|have|had)"
ASKS = re.compile(rf"(?i)(?:what|how|who|which|where|{_AUX}|(?:why|when) {_AUX}(?:n['\u2019]t)?)\b")
# a choice, a question to the viewer, more than one sentence: inside another sentence they make no sense
STAYS = re.compile(rf"(?i)\b(?:or|vs)\b|^(?:(?:how|what)(?: \w+)? )?(?:are|did|have|would) you\b|^(?:what )?(?:do|can|could) you\b|[?!:;].*\w")
WHAT_IF = re.compile(r"(?i)what if ")
# a past that is nothing else (no "built", "left", "lost"), and what says it isn't one
PAST = (r"(?:was|were|had|did|could)(?:n['\u2019]t)?|became|knew|went|came|took|gave|ate|grew|woke|forgot|spoke|ran|began|wrote|drove|stole|"
        r"flew|sang|swam|wore|chose")
PRESENT = r"is|are|am|can|can't|will|won't|has|have|do|does|don't|doesn't"
DET = r"(?:an?|the|my|your|our|his|her|its|their|this|that|these|those|every|each|all|some|no|one|two|and|with|of|in|on|very|more|most)"

ASK = """You turn the question that is a video's title into a statement. You get the question and the opener, the words the statement begins with.
Write the opener, then the same question as the rest of the sentence: first who or what it is about, then the verb ("why is it cold" becomes "why it is cold", "how does it work" becomes "how it works", "can it swim" becomes "whether it can swim").
Keep every word of the question. Add no answer, no fact, no name, no number, nothing new. No question mark. Only names have a capital letter.
Reply with the one statement only."""


def is_question(title):
    return "?" in str(title or "")


def wanted(last):
    """A title that is no question for the next video? last: the titles of the last videos, newest first.
    From a third on: some kinds have to ask and not every try works out, so waiting for half ends above it."""
    last = last[:WINDOW]
    return bool(last) and sum(map(is_question, last)) * 3 >= len(last)


def _opener(title):
    return next((o for o in FORM_OF if str(title or "").startswith(o + " ")), "")


def subject(title):
    """The title without restate()'s opener, "what if" as short as it was: the words that tell two titles apart. Any other
    title as it is ("Ask me anything about cats")."""
    said = str(title or "")[len(_opener(title)) + 1:] if _opener(title) else ""
    return re.sub("^what would happen if ", "what if ", said) if re.match(r"(?:whether|why|how|what|which|who|where|when)\b.", said) else title


def remember(title, asked):
    """Keep the question a title was made from: only a title in this list is one of ours, one the user typed may begin the same."""
    had = settings.read_json(MADE, {})
    had.pop(title, None)
    had[title] = asked
    settings.write_json(MADE, dict(list(had.items())[-KEPT:]))


def question(title):
    """The question a title of ours was made from, any other title as it is: what the writer, the Wikipedia search and the
    keyword go by."""
    return settings.read_json(MADE, {}).get(title, title) if _opener(title) else title


def starts(tpl, last):
    """How a new title of this kind may start: its own starts, only those that don't ask when a statement is due."""
    own = tpl["title_starts"]
    return wanted(last) and [s for s in own if not ASKS.match(s)] or own


def _clause(q):
    """The question as a part of a sentence, by plain rules where they are always right, else ""."""
    from llm_writer import title_case
    if title_case(q):                    # (which words are names? the AI may know)
        return ""
    if WHAT_IF.match(q):
        return f"what would happen if {q[8:]}" if _past(q[8:]) else ""
    m = re.fullmatch(r"(?i)(why|where|what|how(?: (?:much|many|long|often|far|fast)(?: \w+)?)?) do (.+)", q)
    if m and not re.search(r"(?i)\b(?:do|does|and (?:why|how|what))\b", m[2]):
        return f"{m[1].lower()} {m[2]}"
    if re.search(rf"(?i)\b(?:and|or|but) (?:why|how|what|who|where|when|{_AUX})\b|\b(?:called|made of|doing|about|like|for)$", q):
        return ""                        # a second question, or a verb that belongs at the end
    # "what is inside a hump": what is the subject, so nothing moves
    return q[0].lower() + q[1:] if re.match(r"(?i)what(?:(?: is|'s) (?:really |actually )?(?:inside|under|behind|below|beyond)|'s so special| happens| would happen| makes)\b", q) else ""


def _past(said):
    """Is this clearly told in the past ("every ant vanished")? "What would happen if dogs can talk" is wrong, and an -ed word can
    be no verb at all ("tired people rule the world"): only right behind a short subject, with nothing or its object after it."""
    m = re.match(rf"(?i)((?:[\w'\u2019-]+ ){{1,4}}?)(?:{PAST})\b", said)
    if m:
        return not re.search(rf"(?i)\b(?:{PRESENT}|who|that|which|what|where|when|while|because|and|but|if|after|before|since)\b", m[1])
    return bool(re.match(rf"(?i)(?:{DET} )?(?!{DET}\b)[\w'\u2019-]+ (?!\w*eed\b)\w{{2,}}ed(?:$| (?:{DET}|it|you|me|us|them|up|down|out|back|away|overnight|forever)\b)", said))


def _words(text):
    """Every word in small letters, "what's" as two."""
    t = re.sub(r"\b(what|who|where|how|why|it|that)'s\b", r"\1 is", text.lower().replace("\u2019", "'"))
    return re.findall(r"[^\W_]+(?:'[^\W_]+)*", t)


def _ending(verb, helper):
    """The verb as it reads without its does / did: purr -> purrs, stop -> stopped. A verb like sink (sank) is none of these."""
    y = re.search(r"[^aeiou]y$", verb)
    if helper == "does":
        return {"have": "has"}.get(verb) or (verb[:-1] + "ies" if y else verb + ("es" if re.search(r"(?:s|x|z|ch|sh|o)$", verb) else "s"))
    return verb[:-1] + "ied" if y else verb + ("d" if verb.endswith("e") else "ed")


def _same(new, old):
    """Is new the question old as a part of a sentence? The same words in the same order; only its first helping verb (is, can,
    does) moved back, or for do / does / did gave its ending to the verb."""
    at = next((i for i, w in enumerate(old) if re.fullmatch(rf"{_AUX}(?:n't)?|can't|won't", w)), None)
    if at is None:
        return new == old
    helper, rest = old[at], old[:at] + old[at + 1:]
    if at == 0:
        if new[:1] != ["whether"]:
            return False
        new = new[1:]
    if any(w == helper and i > at and new[:i] + new[i + 1:] == rest for i, w in enumerate(new)):
        return True
    if helper not in ("do", "does", "did") or len(new) != len(rest):
        return False
    off = [i for i, (a, b) in enumerate(zip(new, rest)) if a != b]
    if helper == "do" or len(off) != 1:
        return helper == "do" and not off
    i, was = off[0], rest[off[0]]
    twice = was + was[-1] + "ed" if helper == "did" and re.search(r"[^aeiou][aeiou][bdgklmnprt]$", was) else ""
    return i > at and not re.fullmatch(DET, rest[i - 1]) and new[i] in (_ending(was, helper), twice)


def _read(answer, opener, q):
    """The AI's sentence without its opener, or "" when it is anything but the question itself."""
    from llm_writer import title_case
    said = " ".join(str(answer or "").split()).strip(" .\"'*")
    if not said.lower().startswith(opener.lower() + " "):
        return ""
    said = re.sub(r"(?i)^if\b", "whether", said[len(opener) + 1:].strip())
    said = said[:1].lower() + said[1:]
    if not re.match(r"(?:whether|why|how|what|which|who|where|when)\b", said) or re.search(r"[^\w\s,'\u2019%&$\u20ac.-]", said) \
            or not _same(_words(said), _words(q)):
        return ""
    if not title_case(q):                # names as the question had them
        own = {w.lower(): w for w in re.findall(r"[\w'\u2019-]+", q)[1:]}
        said = re.sub(r"[\w'\u2019-]+", lambda m: own.get(m[0].lower(), m[0].lower()), said)
    return "" if title_case(said) else said


def restate(title, last, chat=None, ok=lambda t: True, rng=random):
    """A question as a statement: the opener is of the form and the words the last titles had least. chat(system, user): asked
    for what the rules can't turn, twice at most. The title as it is when that fails, or when it has to stay a question."""
    from autopick import is_grim
    q = " ".join(str(title or "").split()).rstrip(" ?!.")
    if not is_question(title) or not ASKS.match(q) or STAYS.search(q) or is_grim(q):
        return title
    had = [_opener(t) for t in last]
    openers = sorted(FORM_OF, key=lambda o: (sum(FORM_OF.get(h) == FORM_OF[o] for h in had), had.count(o), rng.random()))
    said = _clause(q)
    for opener in openers[:2] if chat and not said and not WHAT_IF.match(q) else ():         # (a what if needs other words: "dogs could talk")
        try:
            said = said or _read(chat(ASK, f"Question: {q}?\nOpener: {opener}"), opener, q)
        except Exception:                # no AI: the title stays
            break
    return next((t for t in (f"{o} {said}" for o in openers) if len(t) <= LONGEST and ok(t)), title) if said else title


def mix(titles, kind=""):
    """Titles to choose from: every second question as a statement, where the rules can (no AI)."""
    out = []
    for i, t in enumerate(titles):
        out.append(restate(t, out) if i % 2 and kind not in ASKING_KINDS else t)
        if out[-1] != t:
            remember(out[-1], t)
    return out
