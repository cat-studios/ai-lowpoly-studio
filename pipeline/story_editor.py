"""The story's spine and its editor (2026-12-15, the user: videos Claude writes by hand come out better than auto-made
ones - Claude keeps one problem and one thing on screen, and reads the script before rendering it).

plan():   before the drafts - the problem, the turn, how the SAME problem ends, and ONE object from the prop library.
stage():  after them - that object is brought on / held where the lines name it, other made-up holds go.
answer(): what the source says to the title's question: the script must say it, read() looks for the line that does.
edit():   the script read cold, line by line; a broken one is rewritten with the editor's notes, the best one kept.
"""
import re
import threading

import crew
import llm

# Kinds built round one story: they get one main object (list kinds show a thing per entry, pairs / selfies / phone and
# desktop videos have their own picture).
ONE_OBJECT = {"what_if", "mini_story", "gadget_story", "cosy_explainer", "deep_theory", "conversation"}
ROUNDS = 2                      # rewrites at most: each is another half minute on a local model
WEAK = 0.25                     # more of the lines than this don't follow = weak. Measured with gemma3:12b on 13 scripts of the
                                # user's: 6 of 7 broken ones over it, 5 of 6 good ones not. Its "no clear ending" hit good and
                                # broken ones alike, so that's only a note for the rewrite.
CANDIDATES = 3                  # videos made without you: this many scripts written for each one rendered
LAST = threading.local()        # .read: did the editor give this thread's (= this request's) last script a verdict?
OPEN_END = "An open ending or one last scare counts as an ending."       # a mystery's (method.CASE_RULES, part 6)
NONE = re.compile(r"(?i)^\W*(none|n/?a|unclear|not clear|no (clear )?(problem|ending)|nothing|unknown)\b|^\W*$")

# No example thing or ending in here: with "a toaster, a frog" the model planned a toaster for hair, stir fry and a sofa.
PLAN = ("You plan one short vertical video: a tiny story told by its main character. It is about the TITLE, and every step "
        "is a step of that one subject. Reply with JSON only, one short sentence each: {\"problem\": \"what goes wrong for "
        "her with the title's subject, or what she wants to find out about it\", \"worse\": \"how that same problem gets bigger, "
        "because of what she does\", \"turn\": \"a surprise that follows from the steps before (for a real question: the true "
        "answer)\", \"ending\": \"how the SAME problem ends - the last line's payoff\", \"objects\": [the physical "
        "things already in those sentences that she could hold or stand next to, 1-2 plain words each, the one the title is "
        "most about first; an empty list when there is none - never add a thing just to have one]}.")

EDITOR = ("You are a strict script editor. You read the script of a short video once, like a viewer who only hears it. First "
          "say in plain words what it is about, what the problem is (what goes wrong, or what she wants to know) and how "
          "that SAME problem ends. Write \"none\" when the script doesn't make it clear - don't invent it. Then go "
          "through EVERY line: it gets 1 only when the line is about the same thing as the line before and follows from "
          "it (so / but / because), and means something a person would say. A line that jumps to something new, "
          "contradicts an earlier line, or is nonsense gets 0 and a few words why. Jokes, exaggeration and "
          "impossible things are fine when they follow. Reply with JSON only: {\"about\": \"...\", \"problem\": "
          "\"...\", \"ending\": \"...\", \"lines\": [1, 1, 0 - one number per line, in order], \"why\": {\"3\": \"a few words, only for lines with 0\"}}")

# a real question ("What if ...?" is a game)
QUESTION = re.compile(r"(?is)^\s*(?!what if\b)(?:why|how|what|who|whose|which|where|when|is|are|was|were|do|does|did|can|could|should|will|has|have)\b.*\?\W*$")
ANSWER = ("You read a text and the title of a video. Find what answers the title's question: the cause for a why, the way for a how, "
          "the thing itself for a what or who. Reply with JSON only: {\"quote\": \"the one sentence of the text that says it, copied "
          "word for word; an empty string when the text never says it\", \"answer\": \"the answer in one plain spoken sentence of at "
          "most 20 words, only from that sentence; when the title has it wrong, how it really is\"}")
ANSWERED = ("\nFirst of all, before the rest: does a line tell the viewer the answer you are given, in any words? Add its number to the JSON "
            "as the first key, \"answered\": 4, or 0 when no line says it: a line that only talks around it is not the answer. "
            "A line that sets the title or an earlier wrong belief right follows, it is no contradiction.")


def _text(v, most=160):
    return re.sub(r"\s+", " ", str(v or "")).strip()[:most]


def in_library(name):
    """The thing's slug when the studio already has a model of it (stock, imported, built-in, your ✅ prop), else ""."""
    import castcards
    import propgen
    import visual_plan as VP
    slug = VP.thing_name(str(name or ""))
    if not slug or VP._is_body(slug) or VP.is_furniture(slug) or VP.is_junk(slug, str(name)):
        return ""
    try:
        card = castcards.card_for(slug, {"type": "thing", "looks": slug.replace("_", " ")})
    except Exception:
        return ""
    return slug if card.get("source") in ("stock", "imported", "builtin") or propgen.shapes_chosen(slug) else ""


def answer(url, model, title, facts, log=print):
    """What the source says to the title's question, one sentence, or "" when it says nothing (the sentence the model leans on
    must be in it), None when nobody could be asked or the page has it and only the model's words for it are no use. Four of ten videos never answered their title: nobody had looked for the answer, and the editor, who
    reads the script alone, can't miss what it doesn't know (2026-12-25)."""
    import grounded
    try:
        r = llm.chat_json(url, model, ANSWER, f"{grounded.note(facts, '')}Title: {title}", 0.1, max_tokens=250)
        said, quote = _text(r.get("answer"), 200), _flat(r.get("quote"))
    except Exception as exc:
        log(f"  [writer] no answer looked up ({exc.__class__.__name__})")
        return None
    if not said or len(quote) < 12 or not _quoted(quote, _flat(facts)):
        log("  [writer] the source doesn't answer the title")
        return ""
    if grounded.problems([said], facts, title):      # "Scientists believe cats purr to ...": the page of cats was thrown away for it
        log("  [writer] the answer isn't put as the source has it, left out")
        return None
    log(f"  [writer] the answer: {said}")
    return said


def _quoted(quote, facts):
    """Is it a sentence of the text, a word changed at most ("Whales have blowholes ..." for "They have ...")?"""
    ws = quote.split()
    runs = [" ".join(ws[i:i + 3]) in facts for i in range(len(ws) - 2)]
    return quote in facts or bool(runs) and sum(runs) >= 0.9 * len(runs)


def _flat(text):
    return " ".join(re.findall(r"\w+", str(text or "").lower()))


def tell(answer):
    """The answer as the writer reads it."""
    return (f"The true answer to the title: {answer}\nOne of her lines says it plainly, in her own simple words, never this sentence, names and all. When the "
            "title has it wrong, she says so and tells how it really is. Never make up another cause or reason.\n") if answer else ""


# Varied drafts (story.varied): one plan and four temperatures gave the same joke four times (the critic test, 2026-12-31)
MORE_PLANS = (" Make {n} such plans for the same title. They are {what} different videos: each has another problem, another turn and another ending, "
              "not the same story in other words. Reply with JSON only: {{\"plans\": [the {what} plans, each an object with the keys above]}}.")


def plan(url, model, title, extra="", facts="", with_object=True, log=print, answer=""):
    """{"object", "problem", "worse", "turn", "ending"} or None when the model can't say."""
    got = _ask_plan(url, model, title, extra, facts, log, answer)
    return got and _plan(got, with_object, log)


def plans(url, model, title, n, extra="", facts="", with_object=True, log=print, answer=""):
    """n plans that differ, one a draft. Too few usable ones: the rest share one plan as today (None when that fails too)."""
    got = (_ask_plan(url, model, title, extra, facts, log, answer, n) or {}).get("plans") if n > 1 else None
    out = [p for p in (_plan(x, with_object, log) for x in (got if isinstance(got, list) else []) if isinstance(x, dict)) if p][:n]
    if len(out) < n:
        out += [plan(url, model, title, extra, facts, with_object, log, answer)] * (n - len(out))
    return out


def _ask_plan(url, model, title, extra, facts, log, answer, n=1):
    import grounded
    user = f"Title: {title}\n" + (f"About the video: {extra[:900]}\n" if extra else "") + grounded.note(facts, "True facts", 700) \
        + (f"The true answer: {answer}\n" if answer else "")
    try:
        rule = PLAN.replace(" (for a real question: the true answer)", "") if grounded.GUESS in extra or grounded.UNANSWERED in extra else PLAN
        rule += f" {OPEN_END}" if OPEN_END in extra else ""
        if n > 1:
            what = {2: "two", 3: "three"}.get(n, "four")
            rule += MORE_PLANS.format(n=what.upper(), what=what)
        return llm.chat_json(url, model, crew.brief("writer", model) + rule, user, 0.6, max_tokens=400 * n)
    except Exception as exc:
        log(f"  [writer] no story plan ({exc.__class__.__name__})")
        return None


def _plan(r, with_object, log):
    p = {k: _text(r.get(k)) for k in ("problem", "worse", "turn", "ending")}
    if not p["problem"] or not p["ending"]:
        return None
    names = r.get("objects") if isinstance(r.get("objects"), list) else []
    import direct_story
    story = " ".join(p.values())           # only a thing the story is about (a bucket came with a story about a frog)
    p["object"] = next((s for s in (in_library(n) for n in names[:4]) if s and direct_story.named_in(s, story)),
                       "") if with_object else ""
    log(f"  [writer] the story: {p['problem']} -> {p['ending']}" + (f" | on screen: {p['object']}" if p["object"] else ""))
    return p


def note(p):
    """The plan as the writer reads it."""
    if not p:
        return ""
    out = (f"The story (one problem, start to end - never write these words as labels):\n- the problem: {p['problem']}\n"
           f"- it gets worse: {p['worse']}\n- the turn: {p['turn']}\n- the ending: {p['ending']}\n")
    if p.get("object"):
        ob = p["object"].replace("_", " ")
        out += (f"The story happens to ONE object that is really there with her: a {ob}. Call it \"{ob}\" in at least three "
                "lines, the first time by line 2, and bring no other object. Don't put it in brackets - it's placed "
                "for you.\n")
    return out


def stage(lines, name, title="", log=print):
    """The main object on screen: it arrives (or is in her hand) where the lines name it, and other holds go."""
    import direct_story
    import visual_plan as VP
    if not name:
        return lines
    out = []
    key = VP.key_of(name)
    for ln in lines:         # the writer's own "[hold: an invisible air]" and "[+bucket enter]" beside the placed object
        ln = re.sub(r"\s*,?\s*hold:[^\],]*", "", ln, flags=re.I)
        ln = re.sub(r"\s*,?\s*\+(\w+)[^\],]*", lambda m: "" if VP.key_of(m.group(1)) == key else m.group(0), ln)
        out.append(re.sub(r"\[\s*,?\s*\]\s*", "", re.sub(r"\[\s*,\s*", "[", ln)))
    says = [i for i, ln in enumerate(out) if direct_story.named_in(name, re.sub(r"\[[^\]]*\]", " ", ln))]
    if len(says) > 1 and says[0] == 0:
        says = says[1:]                    # line 1 is the hook: her face, close
    seen = [{"show": name, "shot": "thing"} if i in says else {} for i in range(len(out))]
    return VP.apply(out, out, seen, log=log, title=title)


def _critic(url, model, by_crew):
    who = crew.critic(url, model) if by_crew else model
    return who, crew.brief("critic", who) if by_crew else ""


def read(url, model, title, lines, chain=True, open_end=False, answer="", by_crew=False):
    """The editor's verdict {about, problem, ending, broken: [(line no, why)], weak} or None when it can't say.
    chain=False (list kinds: a Top 5's entries don't follow from each other): only nonsense and a lost topic count.
    open_end (a mystery): an open ending is one. answer: what one of the lines has to say; weak when the editor finds it in none.
    by_crew: the critic reads it (crew.py); a skit's reader is the plain model."""
    user = (f"Title: {title}\n" + ("" if chain else "This is a list video: entries don't follow from each other - a line is "
                                   "ok when it fits the title and makes sense.\n") + (f"{OPEN_END}\n" if open_end else "")
            + (f"The answer: {answer}\n" if answer else "") + "\n".join(f"{i}. {ln}" for i, ln in enumerate(lines, 1)))
    try:
        who, brief = _critic(url, model, by_crew)
        r = llm.chat_json(url, who, brief + EDITOR + (ANSWERED if answer else ""), user, 0.1, max_tokens=700)
    except Exception:
        return None
    marks = r.get("lines") if isinstance(r.get("lines"), list) else []
    why = r.get("why") if isinstance(r.get("why"), dict) else {}
    broken = [(n, _text(why.get(str(n)), 100)) for n, ok in enumerate(marks[:len(lines)], 1) if ok in (0, False, "0")]
    v = {k: _text(r.get(k)) for k in ("about", "problem", "ending")}
    lost = [k for k in (("problem",) if open_end else ("problem", "ending")) if chain and NONE.search(v[k])]
    v.update(broken=broken, lost=lost, share=round(len(broken) / max(1, len(lines)), 2))
    v["unanswered"] = answer if answer and _never_said(r.get("answered")) else ""
    v["weak"] = v["share"] > WEAK or bool(v["unanswered"])
    return v


def _never_said(n):
    """The editor says no line gives the answer: 0 or "none". Missing or unreadable = can't tell, so no; a line number is trusted
    (she tells it in her own words: looking for the answer's words in that line called good scripts weak)."""
    if n is None or n is True:
        return False
    m = re.search(r"\d+", str(n))                     # 4, "4.", "line 4", [4]
    return int(m[0]) == 0 if m else bool(re.match(r"(?i)\W*(?:no|none|nothing|false)\b", str(n)))


def notes(v):
    """What the editor found, for the rewrite."""
    out = [f"- line {n}: {why or 'does not follow'}" for n, why in v["broken"]]
    out += [f"- a viewer can't tell what the {k} is" for k in v["lost"]]
    out += [f"- no line gives the answer to the title. Say it plainly in one line, in her own words, not this sentence: {v['unanswered']}"] if v.get("unanswered") else []
    return "\n".join(out)


def edit(url, model, title, lines, rewrite, chain=True, log=print, open_end=False, answer=""):
    """(the best version, its verdict): rewrite(lines, notes) -> new lines, until the editor is happy or ROUNDS ran."""
    crew.working("critic", "reading the script")
    v = read(url, model, title, lines, chain, open_end, answer, by_crew=True)
    for _ in range(ROUNDS):
        if not v or not v["weak"]:
            break
        log(f"  [editor] {len(v['broken'])} of {len(lines)} lines don't follow" + (", the title isn't answered" if v.get("unanswered") else "") + " - rewriting it")
        try:
            new = rewrite(lines, notes(v))
        except Exception as exc:
            log(f"  [editor] the rewrite failed ({exc.__class__.__name__})")
            break
        nv = read(url, model, title, new, chain, open_end, answer, by_crew=True) if len(new) >= max(3, len(lines) * 0.6) else None
        if nv and nv["share"] <= max(WEAK, v["share"]) \
                and (bool(nv.get("unanswered")), nv["share"]) < (bool(v.get("unanswered")), v["share"]):
            lines, v = new, nv
    LAST.read = bool(v)
    if v:
        log("  [editor] " + ("still weak: " + notes(v).replace("\n", "; ")[:200] if v["weak"]
                             else f"reads well: {v['about'][:100]}"))
    return lines, v


WATCH = ("You pick which of two short vertical videos people would rather watch to the end. Better = one clear story where every "
         "line follows from the one before, a problem you can picture, funnier or more surprising, and an ending that lands. "
         "Answer with JSON only: {\"better\": 1 or 2, \"why\": \"a few words\"}")


def best_of(url, model, scripts, log=print, ties=False, by_crew=False):
    """The index of the script worth rendering: scripts = [(title, script)], each winner against the next one.
    ties: each pair is asked both ways round; a judge that changes its mind then finds them equally good, and the
    earlier one in the list stays."""
    best = 0

    def second(x, y):
        who, brief = _critic(url, model, by_crew)
        r = llm.chat_json(url, who, brief + WATCH, f"Video 1: {x[0]}\n{x[1]}\n\nVideo 2: {y[0]}\n{y[1]}", 0.1, max_tokens=120)
        return str(r.get("better")).strip() == "2", _text(r.get("why"), 90)
    for i in range(1, len(scripts)):
        a, b = scripts[best], scripts[i]
        try:
            won, why = second(a, b)
            if won and ties and second(b, a)[0]:
                won, why = False, "equally good, its kind was made less lately"
            if won:
                best = i
            log(f"  [pick] '{scripts[best][0]}' - {why}")
        except Exception as exc:
            log(f"  [pick] couldn't compare ({exc.__class__.__name__}) - keeping '{a[0]}'")
    return best
