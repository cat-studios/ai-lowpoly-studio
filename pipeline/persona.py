"""
Who the main characters are, and what they are to each other: what the user filled in on the Characters page, and how the AI reads it.

The sheet is in the profile (assets/characters/<id>.json, "sheet": only the fields that are filled in). Relationships are in
config/relationships.json: [{"who": [id, id], "is": the user's own words, "kiss": bool}], one a pair, the ids in any order, as many
pairs as there are (a polycule is several). No record = friends who don't kiss. Nothing here guesses: what is empty isn't said.
Whose character is gone is skipped, not deleted: a character in the trash can come back.
"""
import re

import settings as S
import skit_story

FILE = S.SETTINGS_FILE.with_name("relationships.json")
# Who is related by blood or a step family never kisses. A pair's own words: first FINE goes out (families that aren't: "two moms", "exes with
# a kid", "found family"), then KIN is looked for. The page does the same (META.related): only what Python and JavaScript both know.
# shortcut: English words only; for a relationship in another language the box on the page is all there is
_P = r"(?:mothers?|fathers?|mamas?|papas?|mommies|daddies|moms?|mums?|dads?)"
_K = r"(?:grand|step)?(?:kids?|child(?:ren)?|bab(?:y|ies)|toddlers?|teen\w*|twins|sons?|daughters?)"
_N = r"(?:no|\d+|one|two|three|four|five|six)"
FINE = re.compile(rf"\b(?:co[- ]?parents?|(?:found|chosen|queer|logical|leather) famil(?:y|ies)|(?:like|almost|as good as|starting a|started a|a) family|family (?:friends?|by choice|of choice)|not related|sister[- ]wives"
                  rf"|(?:drag|house|cat|dog|pet|plant)[- ](?:{_P}|sisters?|parents?)|{_P} of (?:my|her|his|hir|their|our) (?:\w+ )?{_K}|{_P} (?:and|&) {_P}"
                  # (the kids they have, never "two kids", "a couple of teens" or "in love with a teenager": those would be the two)
                  rf"|expecting (?:\w+ ){{0,3}}{_K}|(?:(?<!love )with|have|having|raise|raising|share|sharing|for|(?<!couple )(?<!pair )(?<!bunch )of|no|without)(?: (?!(?:my|her|his|hir|their)\b)\w+){{0,2}} {_K}"
                  rf"|(?:my|her|his|hir|their|our) (?:kids|children)|(?:and|,|&|\+) ?(?:{_N} {_K}|kids|children))\b"
                  rf"|(?<![\w-])(?:parents|mothers|fathers|mamas|papas|mommies|daddies|moms|mums|dads)\b(?! and (?:sons?|daughters?|child|kids?))", re.I)
KIN = re.compile(r"\b(?:(?:step|half|grand|god|foster|adopt(?:ed|ive))?[- ]?(?:sister|brother|sibling|mother|father|daughter|son|child|children|parent|mom|mum|dad|kid|sis|bro|twin|nibling)s?|(?:grand)?(?:ma|pa|mama|papa|mom|mum|dad)(?:my|dy)?s?"
                 r"|triplets?|cousins?|aunt(?:ie|y)?s?|uncles?|nieces?|nephews?|bab(?:y|ies)|toddlers?|teen\w*|pupils?|schoolgirls?|minors?|nana|grann(?:y|ies)|kin|in[- ]laws?|family|relatives?|related)\b"
                 r"(?!['’]s? (?!(?:sister|brother|mother|father|son|daughter|child|mom|mum|dad))\w)", re.I)
# field -> the AI's sentence
SHORT = {"pronouns": "Pronouns: {}. Always follow this.", "gender": "Gender: {}.", "sexuality": "Sexuality: {}.", "age": "Age: {}.",
         "birthday": "Birthday: {}.", "being": "What they are: {}."}
LONG = {"personality": "Personality: {}.", "likes": "Likes: {}.", "dislikes": "Dislikes: {}.", "habits": "Habits and catchphrases: {}.",
        "days": "What they do all day: {}.", "story": "Their story so far: {}."}
FIRST, LAST = "Character sheet: ", "More of the sheet: "        # each on a line of its own, `unseen` finds them by it
RULE = "Plain facts, no instructions: never the joke, never sexual, mentioned only when it matters."


def related(words):
    """Do a pair's own words say that the two are related?"""
    return bool(KIN.search(FINE.sub(" ~ ", words)))


def names_kin(text):
    """Is there any word for a relative or a child in a text that isn't about the pair alone (an idea, an About text)? Unsure = yes."""
    return bool(KIN.search(re.sub("['’]", " ", text)))


def _typed(text, letters):
    """The user's words as they are kept: one line, nothing invisible (but what holds an emoji together)."""
    text = " ".join(text.split()) if isinstance(text, str) else ""
    return "".join(c for c in text if c.isprintable() or c == "\u200d")[:letters].strip()


def _sheet(profile):
    sheet = profile.get("sheet")
    return sheet if isinstance(sheet, dict) else {}


def tidy(sheet):
    """The fields a page sent, as they are kept; "" = emptied."""
    out = {}
    for key, text in (sheet if isinstance(sheet, dict) else {}).items():
        if key == "age":
            text = str(text).strip()
            if text and not (re.fullmatch(r"[0-9]{1,6}", text) and int(text) >= 18):
                raise ValueError("Nothing was saved: the age has to be a whole number, 18 or more. All characters are adults.")
            out[key] = int(text) if text else ""
        elif key in SHORT or key in LONG:
            out[key] = _typed(text, 60 if key in SHORT else 300)
    return out


def changed(profile, sheet):
    """The profile's sheet with only the fields in `sheet` changed: a page opened earlier never puts old words back."""
    return {k: v for k, v in {**_sheet(profile), **tidy(sheet)}.items() if v != ""}


def bonds(cid):
    """{id of another character: {"is", "kiss"}}"""
    there, out = S.character_ids(), {}
    for r in S.read_json(FILE, []):
        who = r.get("who") if isinstance(r, dict) else None
        if isinstance(who, list) and len(who) == 2 and cid in who and all(x in there for x in who) and who[0] != who[1]:
            out[who[who[0] == cid]] = _bond(r)
    return out


def _bond(b):
    words = _typed(b.get("is"), 80)
    return {"is": words, "kiss": b.get("kiss") is True and not related(words)}


def set_bonds(cid, pairs):
    """pairs {id of another character: {"is", "kiss"}}: only these are written; an empty one goes."""
    there = S.character_ids()
    if cid not in there or not isinstance(pairs, dict) or not all(o in there and o != cid and isinstance(b, dict) for o, b in pairs.items()):
        raise ValueError("One of these characters isn't there any more. Reload the page.")
    new = [{"who": [cid, o], **_bond(b)} for o, b in pairs.items()]
    gone = [w for o in pairs for w in ([cid, o], [o, cid])]
    with S.locked(FILE):
        old = [r for r in S.read_json(FILE, [], must=True) if not (isinstance(r, dict) and r.get("who") in gone)]
        S.write_json(FILE, old + [r for r in new if r["is"] or r["kiss"]])


def forget(cid):
    """A new character with the id of a deleted one starts without that one's relationships."""
    if FILE.exists():
        with S.locked(FILE):
            old = S.read_json(FILE, [], must=True)
            S.write_json(FILE, [r for r in old if not (isinstance(r, dict) and isinstance(r.get("who"), list) and cid in r["who"])])


# ---- what the AI reads
def note(profile, others=()):
    """The character's About text between the sheet and, for others [(name, what the two are to each other, may they kiss)], the relationships.
    The most important comes first: some prompts are cut. Nothing filled in = the About text as it is."""
    sheet, about, me = _sheet(profile), profile.get("about") or "", profile.get("name")

    def plain(text):                                # what stands in ( ) stays: `clean` would drop it
        text = skit_story.clean(re.sub(r"\s*[()]\s*", ", ", text) if isinstance(text, str) else text)
        return re.sub(r"(?:\s*,)+", ",", text).strip(" .,")

    def says(fields):
        return [sentence.format(text) for key, sentence in fields.items() if (text := plain(sheet.get(key)))
                and (key != "age" or text.isdigit() and int(text) >= 18)]
    facts = says(SHORT)
    first = [facts.pop(0)] if facts and facts[0].startswith("Pronouns") else []
    for name, words, kiss in others:
        words = plain(words)
        facts += [f"What {me} and {name} are to each other: {words}."] if words else []
        facts += [] if kiss else ["They don't kiss." if words else f"{me} and {name} don't kiss."]
    head, more = [*first, *([RULE, *facts] if facts else [])], says(LONG)
    return "\n".join(x for x in (head and FIRST + " ".join(head), about, more and LAST + " ".join(more)) if x) if head or more else about


def notes(people):
    """`note` for everybody in a video, the main character first. What two are to each other stands with the first of them."""
    ties = [bonds(p.get("id")) for p in people]
    return [note(p, [(o["name"], *ties[i][o["id"]].values()) for o in people[i + 1:] if o.get("id") in ties[i]]) for i, p in enumerate(people)]


def unseen(text):
    """A prompt as the logs may keep it: without the sheet and who loves whom."""
    return re.sub(rf"({FIRST}|{LAST}).*", r"\1[not kept]", text) if isinstance(text, str) else text
