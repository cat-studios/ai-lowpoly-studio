"""Script cleanup for the AI writer: what the writer is told (writer_system, hook styles, brain rot words), and the
fixes to what it writes - labels, bracket words, stage directions in the spoken text, her own name, too many nya."""
import random
import re

import catalog


def _bsplit(inner):
    """A bracket's parts split at commas - except "texts: ..." (phone mode), which runs to the bracket's end and may
    have commas in her messages ("[phone: lock, texts: hey, u there? / hello??]")."""
    m = re.search(r"\b(?:texts?|texting|messages?|dms?)\s*:", inner, re.I)
    if not m:
        return inner.split(",")
    return [x for x in inner[:m.start()].split(",") if x.strip()] + [inner[m.start():]]


def off_overlays(cfg=None):
    """The on-screen extras switched off in Settings (captions.hud off = all of them): the writer isn't asked for
    them and they're taken out of its script (the user, 2026-12-05: "the meter I don't really want")."""
    try:
        if cfg is None:
            import settings as S
            cfg = S.load_settings()
        import overlays
        cap = cfg.get("captions") or {}
        kinds = set(overlays.KINDS.values()) - {"sticker"}
        off = {k for k, v in (cap.get("hud_kinds") or {}).items() if v is False and k in kinds}
        return off | (kinds - {"status"}) if cap.get("hud") is False else off       # a status tag has its own switch
    except Exception:
        return set()


def overlay_kinds(lines):
    """The on-screen extras a script asks for in its brackets ({"hp", "meter"})."""
    import overlays
    return {h["kind"] for ln in lines for b in re.findall(r"\[([^\]]*)\]", ln) for h in overlays.parse(b)[0]}


# the brackets of a bar that shows a value: "[meter: stress 90]", "[hp: 60]", "[risk: high]"
BAR_KEYS = "meter|battery|hp|health|healthbar|risk|gauge|dial"
BAR_SEEN = 15          # a change this big (of 100) is seen on the bar


IS_BAR = re.compile(rf"(?i)\s*(?:{BAR_KEYS})\s*:")


def _bars(lines):
    """{(kind, whose, name): [its values, in order]} of the meters, HP bars and dials a script writes. Not a battery: a
    phone battery is a picture of its own."""
    import overlays
    got = {}
    for h in (h for ln in lines for b in re.findall(r"\[([^\]]*)\]", ln) for h in overlays.parse(b)[0]):
        if h["kind"] in ("meter", "hp", "gauge") and h.get("look") != "battery" and h["value"] is not None:
            got.setdefault((h["kind"], h.get("who"), h["name"]), []).append(h["value"])
    return got


def out_of_ten(lines):
    """The AI's "[meter: panic 9]" ... "[meter: panic 2]" = out of 10: a third of the "Talk to you" drafts, and on the bar (of
    100) 9 % and 2 % look the same. Two values or more and none over 10."""
    small = {k[2] for k, v in _bars(lines).items() if k[0] == "meter" and max(v) - min(v) >= 2 and max(v) <= 10}
    if not small:
        return lines

    def fix(m):
        name = re.sub(r"[_\s]+", " ", m[2]).strip().upper()[:16]                 # (as overlays.parse names it)
        return f"{m[1]}{m[2]}{float(m[3]) * 10:g}" if name in small else m[0]
    return [re.sub(r"(\bmeter\s*:\s*)([^,\]]*?[\s_])(\d+(?:\.\d+)?)(?=\s*[,\]])", fix, ln, flags=re.I) for ln in lines]


def drop_flat_bars(lines, was=()):
    """The AI's script without the bars that never change: half the meters showed one number the whole video (the user,
    2026-12-24). was: the script it was made from - a bar in there is the user's own and stays."""
    import overlays
    flat = {k for k, v in _bars(lines).items() if max(v) - min(v) < BAR_SEEN}
    flat -= set(_bars(was))
    if not flat:
        return lines

    def fix(m):
        keep = [p for p in _bsplit(m.group(1))
                if not any((h["kind"], h.get("who"), h.get("name")) in flat and h.get("look") != "battery" for h in overlays.parse(p)[0])]
        inner = ",".join(keep).strip(" ,")
        return f"[{inner}]" if inner else ""
    return [re.sub(r"\s{2,}", " ", re.sub(r"\[([^\]]*)\]", fix, ln)).strip() for ln in lines]


def drop_off_overlays(lines, off):
    """Lines without the bracket parts of switched-off overlay kinds ("[meter: stress 90, happy]" -> "[happy]")."""
    if not off:
        return lines
    import overlays

    def fix(m):
        keep = []
        for part in _bsplit(m.group(1)):
            k = re.match(r"\s*([a-z_]+)\s*:", part, re.I)
            if not (k and overlays.KINDS.get(k.group(1).lower()) in off):
                keep.append(part)
        inner = ",".join(keep).strip(" ,")
        return f"[{inner}]" if inner else ""
    return [re.sub(r"\s{2,}", " ", re.sub(r"\[([^\]]*)\]", fix, ln)).strip() for ln in lines]


# "Here's the script:", "Sure! Here are 8 lines" = the model talking to us; "Here comes the goose." is a line of hers
# (every line starting with here / sure was dropped until 2026-12-15)
PREAMBLE = re.compile(r"(?i)(title|script)\s*:|(sure|here)\b(.*:\s*$|.*\b(script|titles?|lines)\b)")


def _clean_lines(text, keep=(), main=(), people=True):
    """Script lines from the model's answer. "Name: ..." prefixes are dropped (the model likes to label the main
    character) unless the name is in `keep` (co-stars) or is a person the script brings in with "+name" - those
    are who says the line (autodirect turns them into the shot's speaker)."""
    keep = {k.lower() for k in keep}
    text = re.sub(r"<{2,}\s*SOURCE\b|\bSOURCE\s*>{2,}", "", text, flags=re.I)          # grounded.note's marks, repeated
    # "+ espresso_machine enter" (a space after the +) is still a +name
    text = re.sub(r"(^|[\[,]\s*)\+\s+(?=[A-Za-z])", r"\1+", text, flags=re.M)
    # "Dr. Anya: ..." - the dot hid the name and she read it all out (24 lines of 2026-12-16)
    text = re.sub(r"\+((?i:Dr|Mrs?|Ms|Prof))\.?[ _]+([A-Z]\w+)", r"+\1_\2", text)
    text = re.sub(r"^(\W*(?:\[[^\]]*\]\s*)*)(Dr|Mrs?|Ms|Prof)\.(?=\s+\w+\W{0,3}:)", r"\1\2", text, flags=re.M | re.I)
    for t, n in re.findall(r"(?im)^\W*(?:\[[^\]]*\]\s*)*(Dr|Mrs?|Ms|Prof)\s+(\w+)\W{0,3}:", text)[:1]:
        text = re.sub(rf"(?i)\+{t}\b(?!_)", f"+{t}_{n}", text)          # "[+dr enter] Dr. Anya: ..." is one person
    # "[happy] +beach_dude enter Beach Dude: Hey!": the entrance without its brackets was read out ("+Carl Linnaeus: " is a name)
    text = re.sub(r"^((?:\[[^\]\n]*\][ \t]*)*)\+(\w+)( [a-z_]+)?[ \t]+(?=([A-Z][\w' ]{0,30}):\s)", lambda m: f"{m[1]}[+{m[2]}{m[3] or ''}] "
                  if m[3] or SPOKEN_LABEL.match(m[4]) or m[2].lower().startswith(m[4].lower().replace(" ", "_")) else m[0], text, flags=re.M)
    keep |= {w.replace("_", " ") for w in re.findall(r"\+([a-z0-9_]+)", text.lower())} | \
        set(re.findall(r"\+([a-z0-9_]+)", text.lower()))
    text = re.sub(r"^(\W*(?:\[[^\]]*\]\s*)*)\+(\w+)(?=:\s)",                # "[+id enter] +mom: See?"
                  lambda m: m.group(1) + m.group(2).replace("_", " ").title(), text, flags=re.M)
    main = {m.lower() for m in main} | NOT_SPEAKERS
    brought = set()                     # +names seen so far
    lines = []
    # some models put the whole script on one line: a new "[directions]" after a sentence starts a new line
    # - but "Oh no! [hp: 60]" at a line's end is that line's (alone it was lost: 2026-12-24, half the bars never changed)
    text = re.sub(rf"(?<=[.!?\"'])\s+(?=\[)(?!(?:\[\s*(?:{BAR_KEYS})\s*:[^\]\n]*\][ \t]*)+$)", "\n", text, flags=re.M | re.I)
    # "[meter: <calm> 85]": the prompt's marks copied round a real word (the whole line was dropped for them)
    text = re.sub(rf"\[[^\]\n]*\b(?:{BAR_KEYS})\s*:[^\]\n]*\]", lambda m: re.sub(r"<(?!feeling|lower|number|name)([^<>]+)>", r"\1", m[0]),
                  text, flags=re.I)
    pending = ""                        # a bare direction line ("+mom enter, angry") waiting for the next line
    for raw in text.splitlines():
        s = raw.strip().strip('"').strip()
        s = re.sub(r'"\s*,?\s*$', "", s).strip()     # a line the model wrapped like JSON: ... nya!",
        if people:
            s = fix_label(s, main)                   # "First:", "Lavender shrugs:", "Cutaway:" aren't people
        if people:
            # "+name: words" = that person speaking; a line of only "+name verb, mood" = directions for the next
            # line (it was spoken, or half of it: ", angry"), so it goes into that line's brackets
            sm = re.match(r"^\+([a-z0-9_]+):\s*(.+)$", s, re.I)
            if sm:
                who = sm.group(1).lower()
                head = "" if f"+{who}" in pending.lower() or who in brought else f"[+{who} enter] "
                s = f"{head}{who.replace('_', ' ').title()}: {sm.group(2)}"
            elif re.fullmatch(r"\+[a-z0-9_]+(\s+[a-z_]+)*(\s*,\s*[a-z_ ]+)*\s*[.!]?", s, re.I):
                pending = (pending + ", " if pending else "") + s.rstrip(".! ")
                continue
            if pending and s:
                b = re.match(r"^\[([^\]]*)\]\s*", s)
                s = (f"[{pending}, {b.group(1)}] " + s[b.end():]) if b else f"[{pending}] {s}"
                pending = ""
            b = re.match(r"^\[([^\]]*)\]\s*", s)
            if b:
                toks = [t.strip() for t in _bsplit(b.group(1))]
                said = [t for t in toks if SAID_IN_BRACKETS.match(t)]
                inner = LABEL_CAST.sub("", ", ".join(t for t in toks if t and t not in said)).strip(" ,")
                s = (f"[{inner}] " if inner else "") + " ".join(said + [s[b.end():]]).strip()
        s = re.sub(r"^\*{1,2}([^*:]{1,30})(?:\*{1,2}:|:\*{1,2})\s*", r"\1: ", s)   # **Name:** / **Name**: -> Name:
        s = re.sub(r"^(\d+[.)]|[-*•]|line\s*\d+:)\s*", "", s, flags=re.I)   # numbering / bullets
        m = re.match(r"^(\[[^\]]*\]\s*)?([A-Z][\w ]{0,20}):\s+", s)
        if m and people and SPOKEN_LABEL.match(m.group(2).strip()):
            # "Number 5: ...", "Clue 2: ...", "Myth: ..." are said aloud; directions after the label go first
            rest = s[m.end():]
            dirs = re.match(r"(\[[^\]]*\]\s*)+", rest)
            if dirs:
                s = (m.group(1) or "") + dirs.group(0).strip() + " " + m.group(2).strip() + ": " + rest[dirs.end():]
            m = None
        if m:
            name = m.group(2).strip().lower()
            if name in main or not people:              # titles etc.: no speakers at all
                s = (m.group(1) or "") + s[m.end():]                         # "Catgirl: ..." -> "..."
            elif name not in keep and len(name.split()) <= 3:
                # someone else speaks: they say it themselves with their own voice (she used to read it out,
                # label stripped) - bring them in on their first line if the script didn't
                keep.add(name)
            if name in keep and name not in PLACEHOLDERS:
                slug = re.sub(r"[^a-z0-9]+", "_", name).strip("_")[:24]
                if slug and slug not in brought and f"+{slug}" not in s.lower():
                    head = m.group(1) or ""
                    head = (head[:1] + f"+{slug} enter, " + head[1:]) if head else f"[+{slug} enter] "
                    s = head + s[len(m.group(1) or ""):]
        brought |= set(re.findall(r"\+([a-z0-9_]+)", s.lower()))
        # *emphasis* the model writes would be read out and captioned with its stars
        s = re.sub(r"\*+([^*\n]+?)\*+", r"\1", s).replace("*", "")
        if not s or PREAMBLE.match(s) or s.startswith("#"):
            continue
        lines.append(s)
    return lines


PLACEHOLDERS = {"name", "character", "speaker", "id"}      # the instructions' own "Name: ..." copied word for word
# list labels the formats (Top 5, Myth or fact, Guess what) start lines with: part of what she says, not a person
LABEL_WORDS = r"(number|no|clue|round|reason|step|tip|question|myth|fact|truth|bonus|option|choice|claim|belief)"
# one word may come before the label: "Second claim", "Speed round", "Taste round" (four "+x_round" props, 2026-12-03)
SPOKEN_LABEL = re.compile(rf"(?i)([a-z]+\s+)?{LABEL_WORDS}(\s+(\d+|one|two|three|four|five|a|b))?$|.*\d")
# "[+second_claim enter]": the writer brought a list label in as a person - never one
LABEL_CAST = re.compile(rf"(?i)\+([a-z]+_)?{LABEL_WORDS}(_(\d+|one|two|three|four|five))?(?![a-z0-9_])[^,\]]*,?\s*")
# "[medium, laugh, Myth!]": words with ! or ? in the brackets are meant to be said - out of the brackets, first
SAID_IN_BRACKETS = re.compile(r"^[A-Z][\w' ]{0,24}[!?]$")
NOT_SPEAKERS = {"narrator", "character", "main character", "host", "me", "i", "she", "you", "speaker", "voice",
                "voiceover", "voice over", "catgirl", "line", "scene", "shot", "note", "wait", "fact", "fun fact",
                "bonus", "ps", "update", "warning", "title", "script", "hook", "ending", "intro", "outro",
                # the plan's own words, copied as labels ("Punchline: Plants are..." became a person, 2026-11-28)
                "punchline", "beat", "step", "plan", "answer", "setup", "twist", "conclusion", "summary"}

# Labels that aren't people (auto-made videos, 2026-12-03: cast members "so", "first", "then_chaos", "the_answer_is",
# "lavender_shrugs", "manager_says", "cutaway" - each a box or a stand-in person on screen):
# a sequence word starts the label ("First:", "Then chaos:", "So:") = spoken, the colon becomes a comma;
SEQ_WORDS = {"first", "then", "next", "finally", "so", "also", "plus", "after", "later", "meanwhile", "now", "suddenly",
             "but", "and", "last", "lastly", "second", "third", "one", "two", "three", "result", "spoiler", "bonus",
             "verdict", "reality", "truth", "lesson", "moral", "proof", "tip", "fun", "today", "tonight", "tomorrow"}
# a label that ends in one of these is a heading she says, never a person ("The real answer:", "Recap:" came on as
# made-3D blobs, production 2026-12-06): said with a dash, so it isn't a "Name:" any more
SPOKEN_HEADS = {"answer", "recap", "twist", "summary", "conclusion", "verdict", "truth", "lesson", "moral", "result",
                "reason", "catch", "problem", "solution", "spoiler", "update", "warning", "takeaway", "secret",
                "explanation", "reality", "proof", "hint", "tldr", "science", "fact", "facts", "point", "bottom"}
# a speech / stage verb ends it ("Lavender shrugs:", "Manager says:", "The ticket says:") = the words before it
LABEL_VERBS = {"says", "said", "say", "asks", "asked", "shrugs", "sighs", "whispers", "yells", "shouts", "notices",
               "speaks", "peeks", "laughs", "adds", "replies", "grins", "nods", "gasps", "explains", "thinks",
               "writes", "reads", "is", "are", "was", "closes", "out", "smiles", "winks", "giggles", "groans",
               "screams", "cries", "mutters", "answers", "continues", "insists", "announces", "declares", "warns",
               "barks", "squeaks", "growls", "purrs", "snickers", "huffs", "squeals", "chirps", "roars", "hisses"}
# the past tense too ("> Pip gasped: It smells like 1402!" was read out, 2026-12-15)
LABEL_VERBS |= {w[:-1] + "ed" for w in LABEL_VERBS if w.endswith("s") and len(w) > 3} | {"said", "cried", "replied"}
# a label starting with one of these is a phrase she says, not a person (2026-12-12: "+think_about_it enter")
SAID_STARTS = {"think", "enter", "imagine", "picture", "listen", "look", "remember", "guess", "behold", "meet",
               "welcome", "behold", "consider", "remember", "spoiler", "plot", "fun", "real", "hot", "quick"}
PLAN_LABEL = re.compile(r"(?i)^(the\s+)?(stakes|head ?fake|re ?hook|rehook|payoff)$")
# brackets, then an optional "Name:" (1-3 words), then a plan role label
ROLE_AFTER_NAME = re.compile(r"(?i)^((?:\[[^\]]*\]\s*)*(?:[A-Za-z][\w']*(?:\s+[A-Za-z][\w']*){0,2}\s*:\s*(?:\[[^\]]*\]\s*)*)?)"
                             r"(?:the\s+)?(?:hook|re[\s-]?hook|rehook|stakes|big\s+question|head[\s-]?fake|payoff|"
                             r"punchline|set[\s-]?up|beat\s+\d+)\s*[:\-–—]\s+")
NOT_A_WHO = {"she", "he", "i", "it", "they", "we", "you", "her", "his", "the", "a", "an", "this", "that", "my", "our"}


def fix_label(line, main=()):
    """One script line's "Label:" made sane (see SEQ_WORDS / LABEL_VERBS): a spoken sequence word keeps its words
    ("First, I built..."), "Cutaway: the Step Pyramid, six tiers" = a cutaway of the Step Pyramid, "X shrugs:" = X's
    line (hers when X is her or a pronoun: no label), list labels ("Speed round:") stay spoken. Any "+name" the
    writer added for such a label is taken out of the line's brackets."""
    line = re.sub(r"(?i)^((?:\[[^\]]*\]\s*)*)(the\s+)?(re|head)-(hook|fake)\s*:\s*", r"\1", line or "")   # "Re-hook:"
    # the plan's role words after a speaker's name ("Adventure Man: Re-hook: if you...", "puppygirl: The punchline:
    # you'd be..." - spoken aloud in production, 2026-12-04): the name stays, the role goes
    line = ROLE_AFTER_NAME.sub(r"\1", line)
    # "Pip: Lavender: That's a real thing" (a guest's line, production 2026-12-10): the second name was read aloud
    two = re.match(r"^((?:\[[^\]]*\]\s*)*)([A-Za-z][\w']*(?:\s+[A-Za-z][\w']*)?)(\s*:\s*)[A-Z][\w']*(?:\s+[A-Z][\w']*)?\s*:\s+",
                   line)
    if two and not SPOKEN_LABEL.match(two.group(2)) and two.group(2).lower().split()[-1] not in SEQ_WORDS:
        line = "".join(two.group(1, 2, 3)) + line[two.end():]
    m = re.match(r"^((?:\[[^\]]*\]\s*)*)([A-Za-z][\w' ]{0,30}?)\s*:\s+(\S.*)$", line or "")
    if not m:
        return line
    heads, label, rest = m.group(1), m.group(2).strip(), m.group(3)
    if PLAN_LABEL.match(label):                 # "Stakes: ..." / "The head fake: ..." - the plan's words copied
        return heads + rest
    low = re.sub(r"\s+", " ", label.lower())
    words = low.split()
    slug = re.sub(r"[^a-z0-9]+", "_", low).strip("_")
    main = {str(x).lower() for x in main or ()}

    def drop(h, slugs=(slug,)):
        out = []
        for g in re.findall(r"\[([^\]]*)\]", h):
            toks = [t.strip() for t in _bsplit(g)
                    if t.strip() and not any(re.match(rf"\+{re.escape(s)}\b", t.strip().lower()) for s in slugs)]
            if toks:
                out.append("[" + ", ".join(toks) + "]")
        return " ".join(out) + (" " if out else "")

    if SPOKEN_LABEL.match(low):                                  # "Speed round: ..." - said aloud, nobody comes on
        return drop(heads) + label + ": " + rest
    if low in ("cutaway", "cut", "cutaway shot", "cut to"):
        thing = re.split(r"[,.;:!?—–]| - ", rest)[0].strip()
        h = drop(heads)
        if thing and len(thing.split()) <= 6:
            h = (h[:-2] + f", cutaway: {thing}] ") if h else f"[cutaway: {thing}] "
        return h + rest
    if words[0] in SAID_STARTS or set(words) & {"it", "this", "that", "me", "us"}:
        return drop(heads) + label + ", " + (rest if rest[:2] in ("I ", "I'") else rest[:1].lower() + rest[1:])  # "Think about it:", "Enter my ledger:" - said, nobody comes on
    if words[0] in SEQ_WORDS:                       # "Then she notices:" = narration; "Then chaos:" = said
        return drop(heads) + (rest if set(words) & LABEL_VERBS else label + ", " + rest)
    if words[-1] in LABEL_VERBS or (len(words) > 1 and words[-2] in LABEL_VERBS):
        verb_at = next(i for i, w in enumerate(words) if w in LABEL_VERBS)
        who = [w for w in words[:verb_at] if w not in NOT_A_WHO]
        h = drop(heads)
        name = " ".join(who)
        if not who or name in main or who[0] in main or name in NOT_SPEAKERS:
            return h + rest                                       # her line (or narration): no label
        return h + " ".join(w.capitalize() for w in who) + ": " + rest
    if words[0] == "the" and " ".join(words[1:]) in NOT_SPEAKERS:   # "The twist:", "The answer:"
        return drop(heads) + rest
    if len(words) <= 4 and words[-1] in SPOKEN_HEADS:               # "The real answer:", "Recap:" - said, no label
        return drop(heads) + label + " - " + rest
    return line


# Hooks: each script is asked for one of these openings (picked at random), so the first line doesn't always
# come out as the same "Did you know..." shape. The ending rule makes the video loop back to its start.
# The style is saved on the episode ("hook_style"), so the Stats page can show which openings keep people watching.
HOOK_STYLES = {
    "number": "a surprising number or fact, stated bluntly",
    "question": "a bold question that the video then answers",
    "wait_what": "a 'wait, what?' reaction to the title",
    "myth_buster": "a confident claim most people think is wrong",
    "confession": "a small confession that sets up the twist",
}
# The audience is adults (the user, 2026-12-03: "keep the adult mode as default with no switch"; all characters are
# adults - Lavender is the user's own persona). Swearing (bleeped or not: Settings audio.bleep), drinks, smoking,
# parties, dark humour and horror are fine. Loosened the same day ("loosen it up", from a "No Nut November" reel):
# innuendo, crude meme humour and double meanings are fine.
AUDIENCE_RULE = ("The audience is ADULTS: casual swearing is fine where it's funny (never slurs, never aimed at a "
                 "group of people), and so are drinks, bars, parties, smoking or vaping, dark or edgy humour, horror "
                 "and spooky stuff. Flirting, teasing, innuendo, double meanings and crude internet-meme humour "
                 "(\"No Nut November\", \"down bad\", \"horny jail\") are fine.")
# Lines that sound like people (the reel-factory guide's "robotic vs human", 2026-12-08): the local model wrote
# textbook sentences ("I do not know where they are"), names in every line and explanations of what's on screen.
SPEECH_RULE = ("HOW PEOPLE TALK (every line is said out loud): use contractions (it's, don't, gonna); start late and "
               "react first (\"Wait. Where's the cake?\"); ask questions as statements (\"You checked the car?\"); "
               "never explain what the viewer already knows or sees, never \"as you know\", never say the other "
               "person's name; one thought a line with the punch word LAST; specific beats general (\"two rings and "
               "a dog collar\", not \"a lot of stuff\"); mix it up - a one-word answer next to a full sentence. "
               "Nobody says what they feel - they react.")
ENDING_RULE = ("The LAST line lands the punchline and, where it fits, echoes the first line's words or idea, so the "
               "video loops back to its start when people replay it.")


def pick_hook_style(rng=random):
    """One hook style id (HOOK_STYLES): the ones your numbers favour more often (learn.py), else at random."""
    try:
        import learn
        return learn.choose("hook_style", list(HOOK_STYLES), rng=rng) or rng.choice(list(HOOK_STYLES))
    except Exception:
        return rng.choice(list(HOOK_STYLES))


def hook_rule(style):
    """The hook sentence for one script, for a style id (an unknown id = "number")."""
    return f"Open this one with {HOOK_STYLES.get(style) or HOOK_STYLES['number']}."


def pick_brainrot_words(bank, n=3, rng=random):
    """The words a brain rot video uses: n random ones from the bank (Settings -> Making videos -> Brain rot mode)."""
    bank = [str(w).strip() for w in (bank or []) if str(w).strip()]
    return rng.sample(bank, min(max(1, int(n)), len(bank))) if bank else []


def brainrot_rule(words):
    """The writer's brain rot style: short chaotic lines, a story that jumps about, and the chosen words."""
    # 2026-11-28: "jumps... a random tangent every few lines" gave scripts nobody could follow ("[fanum tax:
    # Lavender 20] OHIO! The sun just ate it all!") - the energy stays, the story has to hold together
    return ("BRAIN ROT STYLE: very short, high-energy lines (3-8 words), escalating fast and getting more absurd - "
            "but it is still ONE story about the title that a viewer can follow from start to end, ending on a "
            "punchline that calls back to the start. Sprinkle in these slang words, each at most once, inside the "
            "spoken words only (never in the [brackets]) and only where they fit: "
            + ", ".join(words) + ".")



# The writer's instructions (2026-11-28 review of 18 overnight videos: the old prompt listed ~15 features - cameras,
# walks, floating, ghosts, overlays, sounds, lighting... - and the small local model used them all, everywhere:
# "zero gravity" in 10 of 18 scripts, a ghost mom in a jellyfish riddle, made-up bracket words that became poses,
# and stories that never answered their title). Now the story rules come first and each feature is only explained
# when the title, the kind of video or the notes call for it (`_about`).
FLOAT_WORDS = r"float|floating|fly|flying|balloon|gravity|weightless|space|astronaut|levitat|hover|zero.?g"
GHOST_WORDS = r"ghost|haunt|spirit|memor|past self|past me|future self|eerie|spooky|creepy|shadow|phantom|afterlife"
TIME_WORDS_W = r"night|day|morning|evening|sunset|sunrise|dawn|dusk|midnight|hours?|all day|time"
OVERLAY_WORDS = r"meter|count|score|level|percent|tag|label|bubble|sticker|gadget|invent"
# kinds made of parts (the Top 5 countdown, steps, clues, rounds) get section headers
HEADER_WORDS = r"\b(steps?|number \d|countdown|top \d|clues?|rounds?|reasons|explainer|step by step|myth)\b"
PHONE_WORDS = (r"\b(phones?|texts?|texted|texting|txt|notifications?|calls?|calling|called|dms?|reply|replied|left on read|"
               r"ghost(?:ed|ing)|green dot|online|lock ?screen|apps?|swipe|scroll\w*|pov)\b")


def _about(rx, *texts):
    return bool(re.search(rf"\b({rx})", " ".join(str(t or "") for t in texts), re.I))


# when each of The Void's moves fits (both writers: Story mode's short list and the full one)
MOVES_NOTE = ("trip (she falls flat on her face - at most once a video, only for a real fall or as the punchline), "
              "dust_off (right after a trip, as if nothing happened), belly_laugh (she can't stop laughing), "
              "finger_poke (shy, asking for something), loser_l (teasing the viewer: the L on her forehead)")


def writer_system(title, tone="funny", extra="", scenes="auto", explain=False, others=None, hook_style=None):
    """The script writer's system prompt: the story rules, then only the tools this video needs."""
    # every built-in by name: cut at 900 letters, the newest ones were never in it
    acts = ", ".join(k for k in catalog.ANIMS if k in catalog.BUILTIN_ANIMS
                     and k not in ("sit", "fall", "float", "turn", "walk_to", "run_to", "sneak_to", "float_up", "land",
                                   "idle")
                     and not k.startswith("x_"))
    exprs = ", ".join(catalog.EXPRESSIONS)
    names = [str(o.get("name")) for o in (others or []) if isinstance(o, dict) and o.get("name")]
    parts = [
        ("You write scripts for short vertical videos (Instagram Reels) starring ONE animated character who talks "
         "to the camera. Each line is one shot.") if not names else
        # with a co-star the old opening ("ONE character who talks to the camera") won over the co-star note: the
        # model wrote every line unlabelled and she said them all (the puppygirl video, 2026-12-03)
        ("You write scripts for short vertical videos (Instagram Reels) with " + str(len(names) + 1) + " animated "
         "characters - the main character and " + ", ".join(names) + " - who talk to EACH OTHER (and sometimes to "
         "the camera). Each line is one shot. A line said by " + " or ".join(names) + " MUST start with that name "
         "and a colon (" + names[0] + ": ...); a line with no name is the main character's."),
        "THE STORY COMES FIRST:\n"
        "- Every single line is about the title. The video answers the title's question (or plays out its 'what "
        "if') step by step: the hook, then lines where each one follows from the line before - cause and effect, "
        "concrete details a curious viewer enjoys - and a punchline at the end.\n"
        "- Facts you state must be true and simple. If you're not sure, say it as her guess or imagination.\n"
        "- Keep them watching (the story loop): right after the hook, why it matters to the viewer (what they'd "
        "lose, get wrong or want) and a question they now want answered; then a turn that breaks what they "
        "expected (\"but actually...\"); in a long script, a new question right after an answer.\n"
        "- Nothing random: no sudden floating, flying, zero gravity, ghosts, visitors, explosions or new places "
        "unless the title is about them. One idea, followed all the way through.\n"
        "- First person, natural spoken English, max 14 words a line.\n"
        "- She never describes herself in the third person or narrates what she does (\"Lavender runs over...\") - "
        "she just talks.",
        SPEECH_RULE,
        AUDIENCE_RULE,
        "The FIRST line is the hook - at most 8 words, a surprising claim, a bold question or a 'wait, what?' "
        "moment about the title. Never open with a greeting, her name or \"Today we...\". " + hook_rule(hook_style),
        ENDING_RULE,
        "FORMAT: output ONLY the script lines, one per line. No numbering, no names, no titles, no commentary, no "
        "stage directions in parentheses. A catchphrase or sound like \"nya\" at most twice in the whole script.",
        "Most lines need NO brackets: the camera and her moves are chosen for you. When it really helps, start a "
        "line with ONE pair of square brackets holding only words from these lists:\n"
        f"expressions: {exprs}\nactions: {acts}\n"
        f"When some of them fit: {MOVES_NOTE}.\n"
        "An action not in the list can be written [do:verb] (one word, a clear body action: [do:salute]). "
        "[hug] = she hugs whoever is in the scene with her (or [hug +name]); alone, she hugs the viewer. "
        "Never write camera words, never invent other bracket words, never put directions in the middle or at the "
        "end of a line.",
        "Example line: Fine. I'll do it myself!\n"
        "Example line, never the first one: [surprised] Wait... it did WHAT?!",
    ]
    t = f"{title} {extra}"
    if others or re.search(r"\+\w|\bMom\b|someone|friend|visitor|guest", t):
        parts.append(
            "Another person or a thing that really shows up: bring it on with [+name verb] at the start of that line "
            "(one lowercase word or words_joined_by_underscores: +mail_van; verbs for things: "
            + ", ".join(catalog.CAST_VERBS) + "; for people: enter, exit, appear, vanish). People speak for "
            "themselves with their own lines (Mom: You forgot your lunch!); things never speak. Only bring someone "
            "in when the story needs them.")
    else:
        parts.append("Usually she is alone. Only if the story truly needs someone or something to show up, start "
                     "that line with a + and who it is ([+mom enter], one lowercase word); every line a person says starts "
                     "with who they are (Mom: You forgot your lunch!).")
    if _about(TIME_WORDS_W, t):
        parts.append("The light can change on a line with day, sunset, night or dawn in its brackets - only when "
                     "time really passes in the story.")
    if scenes != "stay":
        parts.append("If the story really moves somewhere else, start that line with [@ place] (a short "
                     "description: [@ a busy train station]); it lasts until the next one. Never for the starting place.")
    if scenes != "stay" or _about(TIME_WORDS_W, t) or re.search(r"\b(\d{3,4}|history|histor\w+|century|ancient|"
                                                                r"medieval|travel\w*|city|country)\b", t, re.I):
        parts.append("When where or when it happens matters, [sign: PLACE / YEAR] puts a real sign up beside her "
                     "(e.g. [sign: PRAGUE / 1601]) - at most two in a video.")
    if re.search(PHONE_WORDS, t, re.I):
        parts.append("Phone mode - the video becomes the viewer's phone: [phone: lock] (her picture behind a lock "
                     "screen), [phone: home] (the home screen of apps; she isn't seen, her voice goes on), [phone: call] "
                     "(she talks to you in a call app), [phone: off] (back to her). It lasts until the next one. Her "
                     "texts pop up as notifications with [texts: hello?? / are u mad at me? / i saw the green dot] - "
                     "short lowercase messages split by /, written LAST in the brackets.")
    parts.append("She can hold up a thing with words on it: [hold: paper \"ETIQUETTE\"] (a paper, letter, ticket, "
                 "book, bag...; 1-3 words in the quotes) - only when those words are the point of the line.")
    if _about(FLOAT_WORDS, t):
        parts.append("Floating: [+balloons hold] gives her balloons, [float_up] lifts her off the ground (she stays "
                     "up), [land] brings her back down.")
    if _about(GHOST_WORDS, t, tone):
        parts.append("Someone can appear as a pale see-through ghost (a spirit, a memory, her past self) with ghost "
                     "after the verb - [+past_self appear ghost] - or as a dark silhouette with shadow.")
    if _about(OVERLAY_WORDS, t):
        parts.append("On-screen overlays, only for something the video keeps track of: [meter: <name> <0-100>] a "
                     "bar (write it again with a new number only when something big changes - two or three times a video, never on "
                     "every line), [count: <name> <number>], "
                     "[label: <NAME>] a name sign, [bubble: <1-3 words>].")
    if re.search(HEADER_WORDS, t, re.I):
        parts.append("Each new part (a step, an entry, a clue, a round) can start with [header: <PART> / <its name in "
                     "2-4 words>] - a section title at the top of the screen, e.g. [header: Step 2 / The big "
                     "question]; it stays until the next header. Never more than one header a line.")
    if re.search(r"cutaway", t, re.I):
        parts.append("A [cutaway: thing] shows exactly the thing that line names (the volcano, the crumb) - never a "
                     "comparison or a joke picture - and only a SOLID thing you could point at (a nose, a snowflake, "
                     "a pyramid), never air, light, sound, heat, time, an idea, a feeling, a number or a body system: "
                     "those lines get no cutaway.")
    if explain:
        parts.append(
            "Explaining how something works? Bring a model of it on beside her with [show: thing] (one word), "
            "[show: thing open] when you talk about its inside, [show: thing part] for a close look at one part, "
            "[show: off] when done. Name each part and say what it does in plain words - the model's parts move on "
            "those words.")
    return "\n".join(x for x in parts if x)



# ---- the writer's slips, cleaned before anyone sees them (2026-11-28 review of 18 overnight scripts):
# "[closet, excited]", "[hight, float_up]" (typos), "[sweat_drip]", "[noodle_eat]", "[fanum tax: Lavender 20]",
# "[cleanup: zoom_in]" (made-up bracket words - the animation maker turned them into poses), "+captain crash_in hot!
# The driver yelled", "do:facepalm!", "Sneak to [front]," (directions in the spoken words), 'Huss," my hair...'
# (stray quotes), "...the smug pigeon claims." (narration), "Lavender zooms over to the nurse's station!" (her, in
# the third person), "[day, +lamp_crash_in]" with no words at all.
KEYED = {"cutaway", "cut", "show", "sfx", "meter", "count", "tag", "label", "bubble", "sticker", "fire", "do", "header",
         "heading", "section", "chapter", "battery", "arrow", "pov", "emote", "dialog", "popup", "alert", "pattern",
         "world", "card", "hold", "sign", "frame", "portrait", "phone", "texts", "text", "texting", "messages", "message",
         "hp", "health", "healthbar", "risk", "gauge", "dial", "magnify", "zoom", "hat", "search", "google", "status"}
# a method video with Big sentence text (llm_writer.generate_script): the status tag beside it (overlays "status")
STATUS_NOTE = ("[status: <WORD> 1 ok / <WORD> 2 ok] (a small tag that ticks off what she counts or lists, short capital "
               "words, at most one a line)")
PLACEHOLDER = re.compile(r"^<?\s*(?:the |a |an )?(?:thing|things|entry|answer|(?:small )?object|that object's name|item|it|<.*>|\.\.\.)\s*>?$")
SAY_TAIL = re.compile(r",?\s*(?:the|a|an|his|her)\s+[\w' ]{0,24}?\s+(?:claims?|says?|said|yells?|yelled|shouts?|"
                      r"shouted|whispers?|whispered|asks?|asked|replies|replied)\s*[.!]?\s*$", re.I)
SPOKEN_DIRECTIONS = re.compile(
    r"\+[a-z][a-z0-9_-]*(?:\s+(?:(?:enter|exit|appear|vanish|fall|bounce|spin|shake|hold)(?:s|es)?|"
    r"crash(?:es)?_in|fl(?:y|ies)_by|run_in|walk_in|float_up|[a-z]+_(?:in|out|by|to))(?:\s+(?:ghost|shadow)\b)?)?|"
    r"\b(?:do:\w+|crash_in|fly_by|from_left|from_right|from_back|"
    r"walk_to|run_to|sneak_to|float_up)\b|\b(?:walk|run|sneak)\s+to\s+\[[^\]]*\]|\[[^\]]*\]", re.I)


def _bracket_ok(tok, vocab):
    t = tok.strip()
    low = t.lower()
    if not t:
        return None
    if t.startswith("+"):
        if re.split(r"[\s_]", low[1:], maxsplit=1)[0] in NOT_SPEAKERS:
            return None                    # "+punchline enter": a label of the plan, not someone arriving
        words = low.split()
        who = "+" + re.sub(r"[^a-z0-9_]+", "_", words[0][1:]).strip("_")   # "+Cloud-O-Matic" -> +cloud_o_matic
        if who == "+":
            return None
        # "+lamp_crash_in": the verb glued onto the name
        g = re.match(r"^\+([a-z0-9_]+?)_(crash_in|enter|exit|appear|vanish|fall|fly_by|bounce|spin|shake|hold)$", who)
        if g:
            return f"+{g.group(1)} {g.group(2)}"
        # "+Globber enters holding his first invention proudly" / "+ghost appear ghost Lavender I was freezing...":
        # the name, then only words the director knows (a verb, a style, from_left...) - the description goes
        try:
            import autodirect as AD
            forms, styles = AD.VERB_FORMS, AD.STYLE_OPTIONS
        except Exception:
            forms, styles = {}, {}
        keep, verb = [who], False
        for w in words[1:4]:
            w = forms.get(w, w)
            if not verb and (w in catalog.CAST_VERBS or w in catalog.ANIMS):
                keep.append(w)                   # ONE verb ("enters holding" was "enter hold")
                verb = True
            elif w in styles or re.fullmatch(r"from_[a-z]+", w):
                keep.append(w)
            else:
                break
        return " ".join(keep)
    if t.startswith("@"):
        return t
    k = re.match(r"^([a-z_]+)\s*:\s*(.*)$", low)
    if k:
        if k.group(1) in ("cutaway", "cut", "hold") and PLACEHOLDER.match(k.group(2).strip()):
            return None                    # "[cutaway: the thing]" - the template's placeholder, copied as is
        if k.group(1) == "do" and k.group(2).strip().replace(" ", "_") in vocab:
            return vocab[k.group(2).strip().replace(" ", "_")]    # "[do:point]" = the action she already has
        return t if k.group(1) in KEYED else None
    w = re.sub(r"\s+", "_", low)
    if w in vocab:
        return vocab[w]
    import difflib
    near = difflib.get_close_matches(w, list(catalog.CAMERAS), n=1, cutoff=0.75)   # closet, hight, closed
    return near[0] if near else None


# hate slogans (the local model wrote "The 'You will not replace us' masterpiece!" for an identity topic, 2026-12-11):
# a script line with one is dropped
HATE = re.compile(r"(?i)\b(?:(?:you|jews) will not replace us|great replacement|white (?:genocide|power|pride world)|"
                  r"fourteen words|14 words|1488|heil hitler|sieg heil|blood and soil|day of the rope|race war|"
                  r"it'?s okay to be white|final solution|white lives matter)\b")


def is_hate(text):
    return bool(HATE.search(re.sub(r"[^\w']+", " ", str(text or ""))))


# innuendo is fine, this isn't: "a fake nude photo of my teacher" was rendered (2026-12-15, a wrong Wikipedia lookup)
EXPLICIT = re.compile(r"(?i)\b(?:nudes?|nudity|porn\w*|hentai|genitals?|penis|vagina|blow ?jobs?|masturbat\w*|"
                      r"naked (?:photos?|pics?|pictures?|images?)|sex tapes?|rape[ds]?)\b")


def is_explicit(text):
    return bool(EXPLICIT.search(re.sub(r"[_\W]+", " ", str(text or ""))))


_BRACKETS = re.compile(r"^((?:\s*\[[^\]]*\])*)\s*(.*)$", re.S)

# what someone else does to her, said as narration in HER line ("Mailman hands over a USB...", "Tiny presses his
# snout against my ears") -> that person does it (2026-12-15, the user: "she is speaking actions when it should be
# other characters or actors interacting with her"). verb (3rd person) -> an animation a cast person can play
DONE_TO_HER = {"pokes": "poke", "boops": "poke", "taps": "poke", "pats": "pat", "presses": "pat", "rubs": "pat",
               "strokes": "pat", "scratches": "pat", "touches": "pat", "hugs": "hug", "squeezes": "hug",
               "cuddles": "hug", "hands": "point", "gives": "point", "offers": "point", "shows": "point",
               "points": "point", "laughs": "laugh", "snickers": "laugh", "giggles": "giggle", "waves": "wave",
               "shrugs": "shrug", "nods": "nod", "kisses": "blow_kiss", "pushes": "push", "shoves": "push",
               "kicks": "kick", "salutes": "salute", "beckons": "beckon", "facepalms": "facepalm",
               "winks": "wave", "grabs": "point", "drops": "point", "holds": "point",
               "enters": "enter", "appears": "enter", "arrives": "enter"}
_LEAD_WORDS = r"(?:(?:then|and|now|so|suddenly|but)\s+)?"


def _cast_slug(name, cast):
    s = re.sub(r"[^a-z0-9]+", "_", str(name).lower()).strip("_")
    return s if s in cast else ""


ARRIVE_WORDS = {"enter", "appear", "ghost", "shadow", "from_left", "from_right", "walk_in", "run_in"}
STARTS_HERS = re.compile(r"(?i)(and|then|now|suddenly|meanwhile|but|so|here|enter|look)\b")     # "And now the laptop..." = she tells it
TELLING = re.compile(r"(?i)(a|an|the|my|oh,? no|somebody|someone)\b")          # "The front door burst open." too, unless it's quoted
QUOTED = r"""(?i)^["\u201c'\u2018](.+)["\u201d'\u2019]\s*,?\s*(%s)\s+([a-z]+)\b(.*)$"""      # "Blast!" Uncle yells
TELLS = r"""(?i)^(%s)\s+([a-z]+)\s*[,:]?\s*["\u201c]([^"\u201d]+)["\u201d]?(.*)$"""             # Aunt says "Toast only!" ...


def own_words(lines, her="", people=()):
    """What someone on stage says gets their name in front: a line without one is hers, so she took their lines (2026-12-16:
    "[+friend enter] Seriously? Fighting over Cheese Puffs?", every "Name: ..." copied from the instructions was
    dropped). people: the co-stars' names. A quote of somebody who isn't on stage stays hers."""
    from actors import FEMALE_NAMES, MALE_NAMES
    from direct_lines import cast_kind

    def slug(w):
        return re.sub(r"[^a-z0-9]+", "_", w.lower()).strip("_")

    def title(who):
        return who.replace("_", " ").title()

    def arrivals(head):
        return [(m.group(1).lower(), m.group(2).split()) for m in re.finditer(r"\+([a-z][\w-]*)([^,\]]*)", head, re.I)]

    labels = {slug(m.group(1)) for ln in lines for m in [re.match(r"([A-Za-z][\w' ]{0,30}):\s", _BRACKETS.match(ln).group(2))] if m}
    cast = {w for ln in lines for w, _ in arrivals(_BRACKETS.match(ln).group(1))}
    persons = ({slug(p) for p in people} | (labels & cast) | {
        w for w in cast if w in FEMALE_NAMES | MALE_NAMES or cast_kind(w) == "person"}) - PLACEHOLDERS - {slug(her)}
    called = "|".join(sorted((re.escape(title(w)) for w in persons | {"name"}), key=len, reverse=True))
    todo = []
    for ln in lines:                     # "Grandma! No glitter. Grandma: It's festive!" - two people in one line
        head, said = _BRACKETS.match(ln).groups()
        parts = re.split(rf"""(?<=[.!?\u2026"\u201d])\s+(?=(?:{called}):\s)""", said)
        todo += [(head, parts[0])] + [("", p) for p in parts[1:]]
    out, stage = [], []
    for i, (head, said) in enumerate(todo):
        after = ""
        # a name nobody knows ("+remy") is a person when the whole line is a quote or calls her by name
        talks = re.match(r"""["\u201c][^"\u201c\u201d]*["\u201d]$""", said) or her and re.search(rf"(?i)\b{re.escape(her)}\b", said)
        came = [w for w, v in arrivals(head) if (w in persons or talks and w not in PLACEHOLDERS | {slug(her)})
                and not set(v) - ARRIVE_WORDS]
        stage += [w for w in came if w not in stage]
        stage = [w for w in stage if (w, "exit") not in [(a, (v or [""])[0]) for a, v in arrivals(head)]]
        m = re.match(r"([A-Za-z][\w' ]{0,30}):\s+(.*)$", said)
        if m and m.group(1).lower() in PLACEHOLDERS and (came or stage) and not re.search(r"\+name\b", head, re.I):
            said = f"{title((came or stage)[-1])}: " + re.sub(r"^\([^()]*\)\s*", "", m.group(2))
        elif m:
            stage += [w for w in [slug(m.group(1))] if w in persons and w not in stage]
        elif said and stage and said[0] != "(":          # (a stage note)
            who = "|".join([re.escape(title(w)) for w in stage] + (["he", "she"] if len(came) == 1 else []))
            q, t = re.match(QUOTED % who, said), re.match(TELLS % who, said)
            name, words = "", said
            if q and q.group(3).lower() in LABEL_VERBS:
                name, words = q.group(2), q.group(1)
            elif t and t.group(2).lower() in LABEL_VERBS and not re.search(r"\b(I|my|me)\b", t.group(4)):
                name, words = t.group(1), t.group(3)
            elif i and len(came) == 1 and not re.search(r"\b(cutaway|cut|show)\s*:", head):
                # "Lost it, fam!" - a bus ticket, just like that. = their words, then her reaction to them
                both = re.match(r"""(["\u201c][^"\u201c\u201d]+["\u201d])\s*(?:[-\u2013\u2014]\s*(?=\w)|(?=[A-Z]))(.+)$""", said)
                said, after = both.groups() if both else (said, "")
                quoted = re.match(r"""["\u201c].*["\u201d]$""", said)
                about = "|".join(re.escape(w) for w in came[0].split("_"))
                hers = re.search(rf"(?i)\b(?:(?:{about})(?:ie|s)?|he|she|him|his)\b", said) or STARTS_HERS.match(said)
                to_her = her and re.search(rf"(?i)\b{re.escape(her)}\b", said)
                spoken = ":" in said and SPOKEN_LABEL.match(said.split(":")[0])
                hers = hers or not quoted and not to_her and TELLING.match(said)
                if not hers and not spoken and (to_her or not re.search(r"(?i)\bnya", said)):
                    name, words = title(came[0]), re.sub(r"""^["\u201c](.*)["\u201d]$""", r"\1", said)
                elif both:
                    said, after = both.string, ""
            if name:
                name = title(came[0]) if name.lower() in ("he", "she") else name.title()
                print(f"  [writer] {name} says it, not her: {words[:60]}")
                said = f"{name}: {words.strip().rstrip(',')}"
        out.append(f"{head} {said}".strip() if head else said)
        if after:
            out.append(after[0].upper() + after[1:])
    return out


def tidy_glitches(lines, her="", people=()):
    """Slips seen in the overnight scripts (2026-12-15), fixed before the rest of the cleanup:
    - a chat-style "> " before the words ("[+pip enter] > Pip gasped: ...")
    - a stage note in round brackets as the whole line ("[+barnaby enter] (that dumb dog)") or at its start
    - "Name:" / "+name" left in from the writer's instructions ("[+name enter] Name: Director! ...") -> the line goes
    - "nya" glued to a word ("cold doornya!") -> "door, nya"
    - someone brought on, then "Barnaby bark One, two!" (their name, a verb, their words) -> "Barnaby: One, two!"."""
    nested = re.compile(r"\[([^\[\]]*)\[([^\[\]]*)\]([^\[\]]*)\]")       # "[show: toaster [hold: bread] ]": its last "]" was spoken
    lines = [nested.sub(lambda m: f"[{', '.join(x.strip(' ,') for x in m.groups() if x.strip(' ,'))}]", ln) for ln in lines]
    lines = own_words(lines, her, people)
    cast = set()
    for ln in lines:
        cast |= {m.lower() for m in re.findall(r"\+([a-z][\w-]*)", ln, re.I)}
    her_l = str(her or "").strip().lower()
    cast.discard(her_l)
    order = []                                   # who comes on, in script order (for "who is talking to her")
    for ln in lines:
        for m in re.findall(r"\+([a-z][\w-]*)", ln, re.I):
            if m.lower() in cast and m.lower() not in order:
                order.append(m.lower())
    seen = []
    out = []
    for ln in lines:
        m = _BRACKETS.match(ln)
        head, said = m.group(1), m.group(2)
        for c in re.findall(r"\+([a-z][\w-]*)", head, re.I):
            if c.lower() in cast and c.lower() not in seen:
                seen.append(c.lower())
        labelled = re.match(r"[\w' .-]{1,30}:\s", said)
        # someone else's action narrated in her line -> they do it, she doesn't say it
        nar = None if labelled else re.match(rf"{_LEAD_WORDS}([A-Za-z][\w-]*)\b((?:\s+[\w'-]+){{0,5}}?)\s+({'|'.join(DONE_TO_HER)})\b(.*)",
                                             said, re.I)
        if nar:
            who = _cast_slug(nar.group(1), cast)
            if not who and nar.group(1).lower() in ("he", "she", "they") and seen \
                    and re.search(r"\b(me|my|i|i'm|her|our|us)\b", nar.group(4), re.I):
                who = seen[-1]
            if who:
                act = DONE_TO_HER[nar.group(3).lower()]
                print(f"  [writer] her line narrated {who}'s action - {who} does it ({act}): {said[:50]}")
                out.append(f"{head} [+{who} {act}]".strip())       # an empty spoken part: the next line gets it
                continue
        # a line that talks TO her by name ("Lavender, did you just...?") is someone else's
        if her_l and not labelled and re.search(rf"(^(?:well,?\s+)?{re.escape(her_l)}\s*[,!?]|,\s*{re.escape(her_l)}\s*[?!.]*$)", said, re.I):
            who = seen[-1] if seen else (order[0] if order else "")
            if who:
                said = f"{who.replace('_', ' ').title()}: {said}"
                if who not in seen:                  # they speak before their entrance: they come on here
                    head = f"{head} [+{who} enter]".strip()
                    seen.append(who)
            else:                                # nobody else in it: she doesn't call herself by name
                said = re.sub(rf"^{re.escape(her_l)}\s*,\s*|,\s*{re.escape(her_l)}(?=\s*[?!.]*$)", "", said, flags=re.I)
                said = said[:1].upper() + said[1:]
        if re.search(r"\+name\b", head, re.I) or re.match(r"(?:name|character|speaker)\s*:", said, re.I):
            print(f"  [writer] dropped a placeholder line: {ln[:60]}")
            continue
        said = re.sub(r"^(?:>\s*)+", "", said)
        said = re.sub(r"^\([^()]{0,60}\)\s*", "", said)
        said = re.sub(r"\b([A-Za-z]{3,})nya\b", lambda k: k.group(1) if k.group(1).lower() in ("ke", "ta") else
                      f"{k.group(1)}, nya", said)
        w = re.match(r"([A-Z][a-z]+)\s+([a-z]+)\s+([A-Z].*)$", said)
        if w and w.group(1).lower() in cast and w.group(2) not in ("and", "or", "is", "was", "the", "a"):
            said = f"{w.group(1)}: {w.group(3)}"
        out.append(f"{head} {said}".strip() if head else said)
    return out


def tidy_writer_lines(lines, character=None, people=(), bare=()):
    """The AI writer's lines, tidied: only known words in the brackets (typos of camera names mapped), directions
    taken out of the spoken words (+name verb into the brackets), stray quotes, "the X says" tails, empty lines and
    lines that narrate her in the third person dropped. Returns (lines, how many lines needed fixing or went)."""
    try:
        import autodirect as AD
        extra = {**AD.CAM_WORDS, **AD.MOVE_WORDS, **AD.MOOD_WORDS, **AD.ANIM_WORDS}
    except Exception:
        extra = {}
    vocab = {k: k for k in list(catalog.CAMERAS) + list(catalog.ANIMS) + list(catalog.EXPRESSIONS) + list(catalog.LIGHTS)
             + list(catalog.PARTICLES) + list(catalog.MOVES) + list(catalog.CAST_VERBS)}
    vocab.update({k: v for k, v in {**catalog.LIGHT_ALIASES, **catalog.PARTICLE_ALIASES, **extra}.items()
                  if isinstance(v, str)})
    vocab.update({w: w for w in bare})          # more bare words this script may use ("walk_off": a method fake-out)
    name = str((character or {}).get("name") or "").strip()
    # her name (or "she") then a verb: "Lavender zooms over...", "Lavender found a line" - not "Lavender's tail" / "is"
    third = re.compile(rf"^(?:{re.escape(name)}\s+(?!is\b|was\b|and\b|or\b)[a-z]+(?:s|ed)?|(?:the catgirl|our catgirl|she)"
                       rf"\s+[a-z]+s)\b", re.I) if name else re.compile(r"^(?:the catgirl|our catgirl)\s+[a-z]+s\b", re.I)
    # a guest's whole line of what she does ("Rosie: Lavender grabs the mic") is narration; talking about her isn't
    told = re.compile(rf"^{re.escape(name)}\s+(?!(?:is|was|and|or|has|had|looks|seems|sounds|smells|feels|needs|wants|loves|likes|"
                      rf"hates|knows|thinks|never|always|says|said|can|will|would)\b)[a-z]+(?:s|ed)\b", re.I) if name else None
    out, bad, carry = [], 0, []
    import direct_story                         # (it imports this file)
    lines = direct_story.name_thrown(tidy_glitches(lines, name, people))
    for raw in lines:
        if is_hate(raw) or is_explicit(raw):              # never said, whatever the joke around it
            print(f"  [writer] dropped a line with {'a hate slogan' if is_hate(raw) else 'explicit content'}: {raw[:60]}")
            bad += 1
            continue
        if re.search(r"<[a-z][^<>]{0,30}>", raw, re.I):  # a prompt placeholder copied word for word ("<fix 1> and <fix 2>")
            bad += 1
            continue
        # the plan's "(on screen: a silver trophy)" notes copied onto the line were read aloud (2026-12-12)
        raw = re.sub(r"\s*\((?:on[ -]screen|shows?|visual)\s*:[^)]*\)", "", raw, flags=re.I)
        if re.fullmatch(r"\s*[A-Za-z][\w' ]{0,30}:\s*", raw):   # only a "Pip:" left - nothing to say
            bad += 1
            continue
        line = fix_label(raw.strip(), {name.lower(), "catgirl"} if name else {"catgirl"})
        heads = []
        while True:                                       # every leading bracket group
            m = re.match(r"^\[([^\]]*)\]\s*", line)
            if not m:
                break
            heads += [x for x in _bsplit(m.group(1))]
            line = line[m.end():]
        sm = re.match(r"^@\s*([A-Za-z][\w ]{2,40}?)\s+(?=[A-Z])", line)   # "@ quiet park bench This happens...": a place
        if sm:                                                            # change without its brackets
            heads.append("@ " + sm.group(1).strip())
            line = line[sm.end():]
        label = ""
        lm = re.match(r"^(\+?[A-Za-z][\w ]{0,30}):\s+", line)
        if lm and lm.group(1).lstrip("+").strip().lower() in NOT_SPEAKERS:   # "Punchline: ..." / "+punchline: ..."
            line = line[lm.end():]
            lm = None
        if lm:
            label, line = lm.group(1), line[lm.end():]
            pm = re.match(r"^\+([a-z0-9_]+)(?:\s+([a-z_]+))?$", label.strip(), re.I)
            if pm:                                       # "+scientist bow: You look..." -> brought in, then speaks
                heads.append(f"+{pm.group(1).lower()} {pm.group(2) or 'enter'}")
                label = pm.group(1).replace("_", " ").title()
            while True:              # "Business Man: [+business_man enter] I run..." - directions after the label
                m = re.match(r"^\[([^\]]*)\]\s*", line)    # (were dropped as mid-line brackets: he never came on)
                again = re.match(rf"^{re.escape(label.strip())}\s*:\s*", line, re.I)
                if again:                                  # "Beach Dude: [+beach_dude enter] Beach Dude: ..." twice
                    line = line[again.end():]
                    continue
                if not m:
                    break
                heads += [x for x in _bsplit(m.group(1))]
                line = line[m.end():]
        text = line
        moved = []

        def _out(mm):
            s = mm.group(0).strip()
            if s.startswith("[") and re.match(rf"^\[\s*(?:label|count|{BAR_KEYS}|bubble|sticker|cutaway|cut|show|fire)\s*:",
                                              s, re.I):
                moved.append(s[1:-1].strip())             # "[label: Cloud-O-Matic]" mid-line: to the front, not lost
                if re.match(r"^\[\s*label\s*:", s, re.I) and mm.string[:mm.start()].strip():
                    return " " + s[1:-1].split(":", 1)[1].strip() + " "   # "with a [label: X]" - its name is said
                return " "
            if s.startswith("["):                         # "... [+mom enter] ...": the entrance isn't lost
                moved.extend(x.strip() for x in s[1:-1].split(",") if x.strip().startswith("+"))
                return " "
            if not s.startswith("+"):
                return " "
            if " " in s:                                  # "+mail_truck crash_in": a direction - out of the words
                moved.append(s)
                if mm.string[:mm.start()].strip():        # "I need a +Mooch appear to fix this": mid-sentence, the
                    return " " + s[1:].split()[0].replace("_", " ") + " "   # name stays ("I need a to fix" before)
                return " "
            # "Here comes +robot_hiccup to help me out": the name is part of the sentence - it stays as words
            # (it was cut to "Here comes to help me out"), and the person / thing comes on
            moved.append(s + " enter")
            return " " + s[1:].replace("_", " ") + " "
        text2 = SPOKEN_DIRECTIONS.sub(_out, text)
        # "holding a lantern like it's night time" after "+pirate enter": a stage direction, not something said
        if re.match(r"^(?:holding|wearing|carrying|looking|staring|standing|sitting|walking|running|smiling|grinning|"
                    r"waving|pointing|dragging|pushing|pulling|riding|flying|floating|spinning|dancing)\b", text2.strip()):
            text2 = ""
        text2 = re.sub(r"^(?:twist|plot twist)\s*[-:\u2013\u2014]\s*", "", text2.strip(), flags=re.I)
        text2 = re.sub(r"[^.!?]*\bexactly \w+ lines\b[^.!?]*[.!?]*\s*", "", text2, flags=re.I)   # the prompt's own words
        text2 = re.sub(r"(?<=[.!?,\u2026])\s+/\s+", " ", text2)      # "RAWR XD... / do I need" - a slash read aloud
        text2 = re.sub(r"\s+/\s+", ", ", text2)
        if label:                                         # "Rusty: Rusty rustles the doorknob": their own stage direction
            own = re.escape(label.strip())
            if re.match(rf"^{own}\s+[a-z]+s\s", text2, re.I) and not re.match(rf"^{own}\s+(?:is|was|has|says)\b", text2, re.I):
                text2 = ""
            said_q = re.match(r'^"([^"]+)"\s*,?\s*(?:he|she|they|it)\s+[a-z]+', text2)     # '"Blast!" he yelled as his...'
            text2 = said_q.group(1) if said_q else text2
        text2 = SAY_TAIL.sub("", text2)
        if text2.count('"') % 2:
            text2 = text2.replace('"', "")
        text2 = re.sub(r"\s+([,.!?])", r"\1", re.sub(r"\s{2,}", " ", text2)).strip(" ,;:")
        text2 = re.sub(r"^[,.;:!?]+\s*", "", text2)
        kept = [k for k in (_bracket_ok(h, vocab) for h in heads + moved) if k]
        changed = text2 != text.strip() or len(kept) != len([h for h in heads if h.strip()]) + len(moved)
        if name:                       # "I'm Lavender, and I finally..." - no introductions (the hook rule)
            intro = re.match(rf"^(?:(?:hi|hey|hello)[,! ]+)?(?:i'm|i am|my name is|it's)\s+{re.escape(name)}\b[,.!]*\s*"
                             r"(?:and\s+)?", text2, re.I)
            if intro and len(text2) > intro.end() + 3:
                text2 = text2[intro.end()].upper() + text2[intro.end() + 1:]
        # "Dehydrator crashes in with" - cut off mid-sentence: not a line anyone says
        if re.search(r"\b(?:with|and|the|a|an|to|of|in|into|while|but|or|for|at|on|from|by|his|her|my|its)$",
                     text2.strip(), re.I):
            text2 = ""
        tm = (told and told.match(text2)) if label else third.match(text2)   # ("Rosie: She sleeps all day!" stays)
        if tm:
            # "Lavender spins I'd pick the calm one!": narration, then what she says - keep what she says
            rest = text2[tm.end():].strip(" ,;:-")
            if re.match(r"^(?:I|I'm|I'd|I'll|I've|We|You|Wait|Oh|So|But|And|Now)\b", rest):
                text2 = rest
            else:
                carry += [k for k in kept if IS_BAR.match(k)]
                bad += 1
                continue
        if name and not label:     # "...'You're the best girl I know.' Lavender turns red, tears in her eyes." - narration mid-line
            parts = re.split(r"(?<=[.!?'\"])\s+(?=[A-Z])", text2)
            kept_parts = [p for p in parts if not third.match(p)]
            if kept_parts and len(kept_parts) < len(parts):
                text2 = " ".join(kept_parts)
                changed = True
        if label and re.sub(r"\W+", "", text2).lower() == re.sub(r"\W+", "", label).lower():
            text2 = ""                                    # "Beach Dude: Beach Dude" - only the name was left
        if not re.search(r"[A-Za-z]{2}", text2):          # nothing left to say: its +cast goes to the next line
            carry += [k for k in kept if k.startswith(("+", "@")) or
                      re.match(rf"^(?:label|count|{BAR_KEYS}|bubble|sticker|cutaway|show|fire)\s*:", k, re.I)]
            bad += 1
            continue
        kept = carry + kept
        carry = []
        seen, uniq = set(), []
        for k in kept:
            if k.lower() not in seen:
                seen.add(k.lower())
                uniq.append(k)
        head = f"[{', '.join(uniq)}] " if uniq else ""
        out.append(head + (f"{label}: " if label else "") + text2)
        bad += 1 if changed else 0
    left = [k for k in carry if IS_BAR.match(k)]
    if left and out:                                      # a "[hp: 100]" alone under the last line
        head, said = _BRACKETS.match(out[-1]).groups()
        out[-1] = f"{head} [{', '.join(left)}] {said}".strip()
    return out, bad


def free_opening(lines, note=""):
    """A script the AI just wrote, without its bare feeling word on the first spoken line ("[closeup, surprised]" ->
    "[closeup]"): half the videos opened on the same pose that way, now the director picks one (direct_story.vary_moves).
    Never for a script the user typed; a word their note asks for in brackets ("open with [angry]") stays."""
    import direct_lines as DL
    def felt(word):
        k = word.strip().lower().replace(" ", "_")
        return DL.MOOD_WORDS.get(k, DL.ANIM_WORDS.get(k, k))
    feelings = {*catalog.EXPRESSIONS, "think", "laugh"} - {felt(w) for b in re.findall(r"\[([^\]]*)\]", note) for w in _bsplit(b)}
    out = list(lines)
    for i, ln in enumerate(out):
        head, said = re.match(r"^((?:\s*\[[^\]]*\])*)\s*(.*)$", ln, re.S).groups()
        if not said:
            continue
        groups = []
        for inner in re.findall(r"\[([^\]]*)\]", head):
            words = [p.strip() for p in _bsplit(inner)]
            groups.append(", ".join(w for w in words if w and felt(w) not in feelings))
        out[i] = " ".join([f"[{g}]" for g in groups if g] + [said])
        break
    return out


# "Number 3: ...", "Clue two: ...": dropping one breaks the count
NUMBERED = re.compile(rf"(?i)(?!.*\bno one\b)(?:\[[^\]]*\]\s*)*(?:{LABEL_WORDS}|sign|rule|thing|place)\W{{0,2}}(?:\d+|one|two|three|four|five)\b")
SPEAKER = re.compile(r"(?:\[[^\]]*\]\s*)*([A-Za-z][\w' ]{0,30}):\s")


def shorten(lines, most, others=()):
    """A script over its length, with its ending: it was cut at the end, and 1 finished script in 6 lost its punchline or
    answer that way (2026-12-24). One gap in the middle, where it hurts least; a numbered list loses its asides, never a
    number. others: the co-stars' names, who each keep a line when that's possible."""
    over = len(lines) - most
    if over <= 0:
        return lines
    if len(lines) > 4 * most:                             # a model that never stopped: there is no ending
        return lines[:most]
    who = ["" if NUMBERED.match(ln) or not (m := SPEAKER.match(ln)) else m[1].lower() for ln in lines]
    parts = [[p.strip() for b in re.findall(r"\[([^\]]*)\]", ln) for p in _bsplit(b)] for ln in lines]
    said = [re.sub(r"\[[^\]]*\]", "", ln).strip() for ln in lines]
    if sum(bool(NUMBERED.match(ln)) for ln in lines) >= 3:
        gone = set([i for i in range(len(lines) - 2, 0, -1) if not NUMBERED.match(lines[i])][:over])
    else:
        def cost(i):                                      # the gap: lines[i:j]
            j = i + over
            left = who[:i] + who[j:]
            return (abs(most - i - max(2, round(most * 0.35)))                         # about a third is the ending
                    + 4 * (said[i - 1].endswith("?") + said[j - 1].endswith("?"))      # a question goes with its answer
                    + 4 * sum(o.lower() in who and o.lower() not in left for o in others)
                    + 2 * sum(any(map(IS_BAR.match, p)) for p in parts[i:j])
                    + (who[i - 1] == who[j]) + bool(re.match(r"(?i)(?:[\w' ]+: )?(?:it|that|this|they|he|she)\b", said[j])))
        at = min(range(1, most), key=cost)
        gone = set(range(at, at + over))
    out, place, came, on = [], "", {}, set()              # the place and the guests of the lines that went
    for i, ln in enumerate(lines):
        here = {p.split()[0].lower(): p for p in parts[i] if p.startswith("+")}
        at = next((p for p in parts[i] if p.startswith("@")), "")
        if i in gone:
            place = at or place
            came = {**here, **came}
            continue
        add = [place] if place and not at else []
        for w in [w for w in came if w not in on and re.search(rf"(?i)\b{re.escape(w[1:].replace('_', ' '))}\b", said[i])]:
            add += [came.pop(w)] if w not in here else []
        on |= set(here)
        place = ""
        out.append(f"[{', '.join(add)}] {ln}".replace("] [", ", ", 1) if add else ln)
    return out


NYA = re.compile(r"(?:[,\s]*[-—–]?\s*|^)\bnya+\b~*", re.I)


def limit_nya(lines, keep=2):
    """"nya" at most `keep` times in a script (the first and the last one stay): the writer is told so, and still put
    it on every line in ~40 % of the auto-made videos (2026-12-03: "...faster in winter, nya!" x11)."""
    heads = [_LINE_HEAD.match(ln) for ln in lines]
    starts = [h.end(1) if h else 0 for h in heads]               # never inside the [directions] / the label
    total = sum(len(NYA.findall(ln[s:])) for ln, s in zip(lines, starts))
    if total <= keep:
        return list(lines)
    keep_n = {0, total - 1} if keep >= 2 else {total - 1}
    n = [0]

    def cut(m):
        k = n[0]
        n[0] += 1
        return m.group(0) if k in keep_n else ""
    out = []
    for ln, start in zip(lines, starts):
        was = ln[start:]
        body = NYA.sub(cut, was)
        if body != was and re.search(r"[.!?]\W*$", was) and not re.search(r"[.!?]\W*$", body):
            body = body.rstrip(" ,") + "."
        body = re.sub(r"\s+([!?.,])", r"\1", body)
        body = re.sub(r"^[\s,!?.]+(?=\w)", "", body).strip()
        body = re.sub(r"([!?.]),", r"\1", body)
        if body[:1].islower():
            body = body[0].upper() + body[1:]
        out.append((ln[:start] + body).strip() if re.search(r"[A-Za-z]{2}", body) else ln)
    return out


# her name (2026-11-27: "My name is Lila" - the writer made names up: Lila, Luna, Cat...). The Name box on the
# Characters page is the only name she uses.
def real_name(character):
    """Her name = the Name box on the Characters page (the user, 2026-11-27: "pull her name from the character box").
    Empty = she has no name and never names herself."""
    n = str((character or {}).get("name") or "").strip()
    return n if n and len(n) <= 31 else ""


def name_rule(character):
    n = real_name(character)
    if ((character or {}).get("sheet") or {}).get("pronouns"):
        return (f"Their name is {n}: if they ever say their name it is exactly \"{n}\" - never any other name."
                if n else "They have NO name: they never introduce or name themselves (no \"I'm Luna\", no \"my name is...\") - they just talk.")
    return (f"Her name is {n}: if she ever says her name it is exactly \"{n}\" - never any other name."
            if n else "She has NO name: she never introduces herself or names herself (no \"I'm Luna\", no "
                      "\"my name is...\") - she just talks.")


_MY_NAME = re.compile(r"\bmy name(?:'s| is)\s+([A-Z][\w'-]+)(\s+and\s+|\s*[,.!]+\s*|\s+)", re.I)
_IM_NAME = re.compile(r"^((?:(?:hey|hi|hello|hiya|yo)\b[\s,!]*)?(?:(?:guys|everyone|friends|you)\b[\s,!]*)?)"
                      r"(?:i'm|i am)\s+([A-Z][a-z]+)\s*([!,.]+)\s*", re.I)


def fix_self_names(lines, character):
    """A name the writer invented for her ("My name is Lila and...", "Hey guys, I'm Luna!") becomes her real profile
    name, or goes when she has none. Other speakers' lines ("Mom: ...") are left alone."""
    n = real_name(character)
    out = []
    for line in lines:
        m = _LINE_HEAD.match(line)
        head, text = m.group(1), m.group(2)
        label = re.search(r"([A-Za-z][\w ]{0,30}):\s+$", head)
        if label and label.group(1).strip().lower() not in {str((character or {}).get("name") or "").lower(),
                                                            str((character or {}).get("id") or "").lower()}:
            out.append(line)                       # someone else's line
            continue

        def mine(mm):
            if n:
                return mm.group(0).replace(mm.group(1), n) if mm.group(1).lower() != n.lower() else mm.group(0)
            return " " if mm.group(2).strip() in ("and", "") else ""

        new = _MY_NAME.sub(mine, text)
        im = _IM_NAME.match(new)
        if im and im.group(2).lower() not in ("catgirl", n.lower()) and im.group(2).lower() not in _NOT_NAMES:
            greet = im.group(1).strip(" ,")
            new = (f"{greet}, I'm {n}{im.group(3)} " if n else (f"{greet}! " if greet else "")) + new[im.end():]
        new = re.sub(r"\s{2,}", " ", new).strip()
        if new and new != text:
            new = new[0].upper() + new[1:]
        out.append(head + new if new else line)
    return out


_NOT_NAMES = set("""so here back home ready done fine okay ok sorry hungry tired bored scared sure serious not just
the a an in on at stressed happy sad excited going gonna literally totally also still really very""".split())


_LINE_HEAD =re.compile(r"^\s*((?:\[[^\]]*\]\s*)?(?:[A-Za-z][\w ]{0,30}:\s+)?)(.*)$")


CUT_PART = re.compile(r"^\s*(?:cutaway|cut)\s*:\s*(.+?)\s*$", re.I)


def limit_cutaways(lines, keep=2):
    """The same cutaway subject on at most `keep` lines: the writer put "[cutaway: tiny rubber duck]" on 7 lines of one
    video (2026-12-08) - the render dropped most of them as not what the line names, and the rest repeated one shot."""
    seen = {}

    def group(m):
        parts = []
        for part in m.group(1).split(","):
            c = CUT_PART.match(part)
            if c:
                key = re.sub(r"\W+", " ", c.group(1).lower()).strip()
                seen[key] = seen.get(key, 0) + 1
                if seen[key] > keep:
                    continue
            parts.append(part.strip())
        return f"[{', '.join(parts)}] " if parts else ""
    out = []
    for ln in lines:
        lead = re.match(r"^\s*(?:\[[^\]]*\]\s*)+", ln)      # the leading [directions] groups only
        if not lead:
            out.append(ln)
            continue
        out.append(re.sub(r"\[([^\]]*)\]\s*", group, lead.group(0)) + ln[lead.end():])
    return out
