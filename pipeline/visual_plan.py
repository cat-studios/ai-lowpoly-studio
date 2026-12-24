"""Visual-first planning (the user, 2026-12-04): the writer's plan says what is SEEN on each line - one solid object
("show"), what she does ("do"), the shot ("her | thing | pov | top | wide") - and `apply` writes it into the script
as the director's own bracket words, so the picture follows the story instead of being guessed afterwards.

    "[+usb_cable appear, medium, point] First, buy a longer cable."

Rules (all in code, the model only fills the plan):
- a thing that isn't one solid object (propwords.not_a_thing: rain, feelings, a wall) is never brought on;
- a small thing she holds ("holds it up", a phone, a mug) is `[hold: x]`; anything else comes on beside her
  (`+x appear`) and stays while the story is about it - at most MAX_ON_STAGE at once (the oldest goes:
  `+x vanish`); the same thing named again (same main word) is the one already there;
- what the writer put in the line's own brackets wins (a camera, an action, a cast member, a cutaway);
- `do` becomes a known animation (DO_WORDS / catalog.ANIMS), else `[do:verb]` (made by animgen) at most MAX_NEW_DO
  times a video.
The recap ("a driving bed, an outlet robot, a cooling tower...") is the director's: direct_story.recap_cutaways.
"""
import re
import unicodedata

import catalog
import propwords as PW

MAX_ON_STAGE = 2          # things standing beside her at once (more crowded the frame and blocked cameras)
MAX_THINGS = 3            # new things a video (each is a prop to find or make; 7 put a model on nearly every line -
                          # the user, 2026-12-06: "too many models being summoned that don't exactly fit")
SOCIAL = {"hug", "hug_you", "kiss", "blow_kiss", "cuddle", "pat", "poke", "arm_around", "lap_sit"}
SOCIAL_SAID = re.compile(r"\b(hugs?|hugg\w*|kiss\w*|cuddl\w*|snuggl\w*|pats?|patting|boop\w*|pok(?:e|es|ing)|hold me|come here)\b", re.I)
MAX_NEW_DO = 2            # made-up actions (animgen makes each - about a minute)
HEAD = re.compile(r"^\s*((?:\[[^\]]*\]\s*)*)((?:[A-Za-z][\w ]{0,30}:\s+)?)(.*)$")
SHOTS = {"her": "", "face": "closeup", "thing": "medium", "object": "medium", "pov": "pov", "top": "high",
         "above": "high", "wide": "wide", "closeup": "closeup", "close": "closeup", "low": "low", "side": "side"}
# what she does, in the plan's words -> the animation (first matching word wins)
DO_WORDS = {"lie": "lie_down", "lies": "lie_down", "lying": "lie_down", "lay": "lie_down", "lays": "lie_down",
            "sleep": "lie_down", "sleeps": "lie_down", "kneel": "kneel", "kneels": "kneel", "point": "point",
            "points": "point", "pointing": "point", "jump": "jump", "jumps": "jump", "facepalm": "facepalm",
            "facepalms": "facepalm", "shrug": "shrug", "shrugs": "shrug", "think": "think", "thinks": "think",
            "wave": "wave", "waves": "wave", "clap": "clap", "claps": "clap", "dance": "dance", "dances": "dance",
            "celebrate": "celebrate", "celebrates": "celebrate", "cheer": "celebrate", "cheers": "celebrate",
            "sit": "sit", "sits": "sit", "spin": "spin", "spins": "spin", "nod": "nod", "nods": "nod",
            "stretch": "stretch", "stretches": "stretch", "yawn": "yawn", "yawns": "yawn", "salute": "salute",
            "salutes": "salute", "bow": "bow", "bows": "bow", "sneeze": "sneeze", "shiver": "shiver",
            "gasp": "surprised", "gasps": "surprised", "panic": "scared", "panics": "scared", "laugh": "laugh",
            "laughs": "laugh", "giggles": "laugh", "cry": "sad", "cries": "sad", "sighs": "sad", "hug": "hug",
            "hugs": "hug", "pat": "pat", "pats": "pat", "look": "look_around", "looks": "look_around",
            "show": "show_big", "shows": "show_big", "present": "show_big", "presents": "show_big",
            "count": "count_off", "counts": "count_off"}
HOLD_DO = re.compile(r"\b(hold|holds|holding|hands?|shows? off|lifts?|raises?|grabs?|picks? up|waves? (?:it|the))\b")
SKIP_DO = {"talks", "talk", "says", "say", "explains", "explain", "speaks", "smiles", "smile", "looks at the camera",
           "stands", "stand", "nothing", "none"}
STOP = {"a", "an", "the", "her", "his", "your", "my", "their", "its", "some", "this", "that", "new", "now", "one"}


def _words(text):
    # accents off first: "résumés" was the thing "r_sum_s" (production 2026-12-10)
    text = unicodedata.normalize("NFKD", str(text or "")).encode("ascii", "ignore").decode()
    return re.findall(r"[a-z0-9']+", text.lower())


ME = {"her", "she", "me", "you", "catgirl", "lavender", "herself", "us"}
FILLER = {"same", "again", "itself", "just", "simple", "whole", "still", "very", "really", "now"}
# where the thing's name ends and the plan's description of it begins ("the cable stretched to its limit")
CUT_AT = {"to", "over", "on", "in", "at", "from", "into", "onto", "against", "under", "behind", "full", "that",
          "which", "for", "by", "near", "next", "inside", "around", "across", "through", "while", "and",
          "is", "are", "was", "were", "could", "will", "would", "has", "have", "had"}   # "... call was made"
HEAPS = {"mess", "pile", "stack", "heap", "bunch", "tangle", "ball", "load", "lot", "lots", "set", "pair"}
ING_OK = {"building", "ring", "string", "spring", "painting", "ceiling", "pudding", "swing", "wing", "charging",
          "sleeping", "washing", "ironing", "fishing", "cutting", "baking", "drawing", "earring", "measuring"}
# the plan describes what happens to the thing ("snowflake flickers off", "counter reads 6", "hole drawn as circle"):
# the name ends where that starts (production 2026-12-06: a Made 3D model was made for each of those phrases)
STATE = set("""off up down out open opened closed shut away apart again back loose inside upside sideways half
drawn made broken torn shown frozen done gone seen blown grown thrown worn written hidden fallen stuck lit
reads read says shows displays glows glow flickers flicker melts melt shrinks shrink grows grow spins spin falls fall
breaks break opens closes shines shine sparkles sparkle floats float flies fly burns burn explodes explode turns
moves move drops drop bounces bounce rolls roll cracks crack pops pop blinks blink beeps beep rings buzzes buzz
starts stops resets reset wakes wake sleeps runs jumps appears appear vanishes vanish disappears disappear fades
fade lights hums hum shakes shake wobbles wobble leaks leak drips drip changes change becomes become sits stands
lies hangs hang tilts tilt cools warms heats fills empties""".split())
NUMBERS = set("""zero one two three four five six seven eight nine ten eleven twelve hundred thousand million billion
first second third fourth fifth half dozen multiple several many few""".split())
# her own body is never a separate thing ("her giant paw blocking the inch")
SPLIT = re.compile(r"\s*(?:,|;|/|\+|&|\bthen\b|\band\b|\bor\b|\bplus\b|\bnext to\b)\s*", re.I)
BODY = {"paw", "paws", "tail", "tails", "whisker", "whiskers", "fur"}


def _is_body(name):
    try:
        import direct_places
        parts = direct_places.BODY_PARTS
    except Exception:
        parts = set()
    return PW.head(name) in (parts | BODY) or name.split("_")[-1] in (parts | BODY)


def thing_name(show):
    """'a giant wireless charging bed' -> 'wireless_charging_bed', 'a bed with wheels' -> 'bed_with_wheels',
    'the cable stretched to its limit' -> 'cable', 'a tangled mess of wires' -> 'wires': articles, describing words
    (sizes, colours, looks) and the plan's description after the noun (a participle, a preposition) out, cut on a
    word boundary to the 24 characters the director keeps. It is also what the thing will look like."""
    show = SPLIT.split(str(show or ""))[0]           # "candle, then bag" / "a mug and a spoon": the first thing
    # "coin tower taller than her", "padlocks side by side": not part of the thing (production names, 2026-12-10)
    show = re.sub(r"(?i)\b(?:side by side|one by one|\w+er than\b.*|(?:more|less) \w+ than\b.*)", " ", show)
    ws = [w for w in _words(show) if (w not in STOP or w in CUT_AT) and w not in FILLER
          and not w.isdigit() and w not in NUMBERS]   # "five tools" / "meter stress 9": counts aren't the thing
    while ws and ws[0] in CUT_AT:
        ws.pop(0)
    while len(ws) > 1 and ((ws[0].endswith("ed") and len(ws[0]) > 4) or
                           (ws[0].endswith("ing") and ws[0] not in ING_OK)):
        ws.pop(0)                                        # "a sinking pillow" -> pillow
    if "of" in ws:
        i = ws.index("of")
        if i and ws[i - 1] in HEAPS and i + 1 < len(ws):
            ws = ws[i + 1:]                              # "mess of wires" -> wires
        else:
            ws = ws[:i] or ws[i + 1:]                    # "clip full of junk" -> clip full (cut below)
    cut = []
    for i, w in enumerate(ws):
        participle = i and ((w.endswith("ed") and len(w) > 4) or (w.endswith("ing") and w not in ING_OK))
        adverb = w.endswith("ly") and len(w) > 4
        if i and (w in CUT_AT or w in STATE or participle or adverb):
            break
        cut.append(w)
    ws = cut or ws
    # "can tiny" -> can; only size / look words ("tiny", "small") = no thing at all (production 2026-12-06: "small"
    # was a pirate ship and a small plate, "tiny" a Made 3D can).
    keep = [w for w in ws if (w not in PW.DESCRIBING and w not in STATE) or w == "with"]
    while keep and keep[0] == "with":
        keep.pop(0)
    while keep and keep[-1] == "with":
        keep.pop()
    if not keep:
        return ""
    if "with" in keep and keep[keep.index("with") + 1:][:1] and keep[keep.index("with") + 1] in ME:
        keep = keep[:keep.index("with")]                  # "folder icon with catgirl": she's not part of it
    if "with" in keep:            # "bed with wheels" stays; a longer "with ..." goes ("clipboard with notes on top",
        i = keep.index("with")    # "milk can with cloud shape" - cut to "clipboard_with" / "...cloud_shap", 2026-12-05).
        if len(keep) - i - 1 != 1 or len("_".join(keep)) > 24:   # The matchers read "X with Y" as X (propwords.head:
            keep = keep[:i]                                       # "bed with speaker" was a speaker, 2026-12-06)
    name = ""
    for w in keep:
        if len(name) + len(w) + 1 > 24:
            break
        name = f"{name}_{w}" if name else w
    return name or (keep[0][:24] if keep else "")


BIG = {"bed", "sofa", "couch", "car", "van", "truck", "bus", "tower", "house", "fridge", "table", "desk", "wardrobe",
       "door", "machine", "boat", "tree", "rocket", "statue", "robot", "piano", "bench", "tent", "train", "plane"}


def _stock(name):
    try:
        import stock_props
        sid = stock_props.match(name)
        return stock_props.STOCK[sid] if sid else None
    except Exception:
        return None


def _small(name):
    """Hand-sized: a stock prop that stands on a table and is small, or a word the director already holds."""
    e = _stock(name)
    if e:
        return e["on"] == "table" and e["height"] <= 0.45
    try:
        import direct_story
        return PW.head(name) in direct_story.HOLDABLE
    except Exception:
        return False


def _big(name):
    """Too big to hold: a stock prop on the floor taller than 0.6 m, or a big thing's word."""
    e = _stock(name)
    if e:
        return e["on"] == "floor" and e["height"] > 0.6
    return bool(set(_words(name)) & BIG)


def _beat_index(lines, beats):
    """Which plan beat each line was written from: line by line when the counts match, else the beat sharing the
    most word stems (2+), else none."""
    if len(lines) == len(beats):
        return list(range(len(lines)))
    st = lambda t: {w[:5] for w in _words(t) if len(w) > 2}      # noqa: E731
    out = []
    for i, ln in enumerate(lines):
        sc = [(len(st(ln) & st(b)), -abs(j - i), j) for j, b in enumerate(beats)]
        best = max(sc) if sc else (0, 0, None)
        out.append(best[2] if best[0] >= 2 else None)
    return out


def _do_word(do):
    ws = _words(do)
    if not ws or " ".join(ws) in SKIP_DO or ws[0] in SKIP_DO or HOLD_DO.search(" ".join(ws)):
        return None, False                       # holding is the thing's hold, not an action
    for w in ws:
        if w in DO_WORDS:
            anim = DO_WORDS[w]
            if anim == "lie_down" and {"bed", "sofa", "couch", "bench"} & set(ws):
                return f"lie_down {next(x for x in ws if x in ('bed', 'sofa', 'couch', 'bench'))}", False
            return anim, False
        if w in catalog.ANIMS:
            return w, False
    verb = ws[0]
    if len(verb) >= 4 and verb.isalpha():
        return f"do:{verb}", True
    return None, False


# the set's own furniture is never brought on as a thing beside her (production 2026-12-05: a "talk show desk" landed on
# her in a talk show set that has its desk; "chair with nameplate" beside it)
FURNITURE = set("""desk table chair stool bench sofa couch armchair bed door window wall floor ceiling counter shelf
bookshelf cabinet cupboard wardrobe dresser rug carpet curtain stairs staircase stage podium fireplace""".split())


# words that don't say what the thing is: "[hold: model]" became a big orange figure in her selfie (production
# "Do you know where earthquakes start?", 2026-12-05)
VAGUE = set("""model models figure figures thing things object objects item items stuff prop props piece pieces part
parts example examples sample samples shape shapes bundle bundles bunch bunches row rows collection collections
kind kinds sort sorts type types""".split())     # "they kept a whole row" was an imported row of seats


def is_vague(name):
    """True when no word of the name says what the thing is ("model", "a thing", "figure")."""
    ws = [w for w in re.findall(r"[a-z]+", str(name or "").lower()) if w not in STOP]
    return not ws or all(w in VAGUE for w in ws)


# on-screen overlays and plan words, never a model ("meter stress 9" became a Made 3D model in a selfie video)
NOT_SHOWN = set("""meter meters gauge gauges healthbar hp bar bars battery batteries counter counters score scores
tool tools contents content blend result results reaction reactions moment moments
pub bar restaurant shop store cafe school office hospital city town village street kitchen room market
answer answers recap twist summary truth lesson reason reasons secret problem solution point idea ideas question
questions theory science explanation fact facts verdict conclusion
hallway hall corridor classroom bedroom bathroom lobby library gym gymnasium playground campus yard garden park
tipping home station airport stadium theater theatre museum church factory forest beach ocean sea desert cave
country""".split())    # headings / places, not things (2026-12-06, -07)
_VOCAB = None


def is_furniture(name):
    """A plain desk / bed / chair (the set has its own) - not a "bed with wheels" (a gadget the story is about)."""
    ws = PW.words(name)
    return PW.head(name) in FURNITURE and "with" not in ws[1:]


def vocab():
    """Words for things the studio can show: the director's show words, hand-held things, animals with a body,
    every stock prop's words and the last word of the imported models' names the studio may pick."""
    global _VOCAB
    import direct_story
    mine = direct_story._imported_words()
    if _VOCAB is None or _VOCAB[0] is not mine:            # the imported models were sorted or added to since
        out = set(mine)
        try:
            out |= direct_story.SHOW_WORDS | direct_story.HOLDABLE | direct_story._animal_words()
            out |= direct_story.SHEETS | direct_story.BOOKS | set(direct_story.PACKAGES)
        except Exception:
            pass
        try:
            import stock_props
            for e in stock_props.STOCK.values():
                for ph in e.get("words") or []:
                    out.update(ph if isinstance(ph, (list, tuple)) else str(ph).split())
        except Exception:
            pass
        _VOCAB = (mine, {PW.singular(w) for w in out} | out)
    return _VOCAB[1]


def key_of(name):
    """What a thing is, for "is this the same thing again?": the main word of its cleaned name, singular
    ("snowflakes glow softly" = "snowflake melts" = "snowflake")."""
    raw = str(name or "").replace("_", " ")
    return PW.singular(PW.head((thing_name(raw) or raw).replace("_", " ")))


OVERLAYS = {"meter", "gauge", "healthbar", "hp", "pov", "header", "heading", "battery", "popup", "caption",
            "subtitle", "hud"}    # on-screen words, never a model ("POV: you are curious" became a Made 3D blob, 2026-12-07)


# computer talk: these words mean something else there ("a second shell" in a Linux video was a sea shell,
# "the loop", "the script", "the cover" all became props - production 2026-12-10)
TECH_RX = re.compile(r"\b(linux|ubuntu|debian|windows|macos|systemd|kernel|terminal|software|program(?:ming|mer)?s?|"
                     r"code|coding|coder|git|github|server|computer|pc|laptop|cpu|gpu|boot(?:s|ing)?|app|apps|"
                     r"open source|cyber\w*|hack\w*|password|malware|virus|internet|website|browser|database|"
                     r"algorithm|ai|bug|debug\w*|compile\w*|script(?:s|ing)?|command line|os)\b", re.I)
TECH_SENSES = set("""shell loop script cover command line text bug virus worm cookie cache stack thread pipe socket port
root branch tree key driver window mouse cloud field record tab cell string table menu file folder bit byte boot
process service daemon kernel container image instance node packet token session patch build release library
package module function class object variable array queue heap trash bin memory chain service step tool
terminal desktop icon cursor screenshot""".split())   # a "desktop with icons" was a yellow block (2026-12-11)


def wrong_sense(name, context=""):
    """True when `context` is computer talk and the thing's head word means something else there."""
    ws = thing_name(str(name or "").replace("_", " ")).split("_")      # "sea shell" / "computer mouse" are real things
    return bool(TECH_RX.search(str(context or ""))) and all(PW.singular(w) in TECH_SENSES for w in ws if w and w != "with")


def is_junk(name, title=""):
    """True when a planned / asked thing's name can't be shown: empty, vague, an overlay word, or one word the studio
    knows no thing for ("tiny", "keep", "dot", "drive" - 2026-12-06)."""
    ws = [w for w in re.findall(r"[a-z]+", str(name or "").lower().replace("_", " ")) if w not in STOP]
    if not ws or is_vague(name) or OVERLAYS & set(ws) or not thing_name(str(name).replace("_", " ")) \
            or PW.not_a_thing(str(name).replace("_", " ")):            # git, vim, rain...
        return True
    ws = re.findall(r"[a-z]+", thing_name(str(name).replace("_", " ")).replace("_", " "))
    k = key_of(name)
    if k in NOT_SHOWN or k in STATE or k in NUMBERS or k in PW.DESCRIBING or wrong_sense(name, title):
        return True
    if len(ws) == 1:                    # one word the studio knows no thing for: only when the title is about it
        v = vocab()
        tw = {PW.singular(w) for w in re.findall(r"[a-z]+", str(title or "").lower())}
        return bool(v) and k not in v and ws[0] not in v and k not in tw
    return False


SIMILE = re.compile(r"\b(like|basically|literally|practically|essentially|pretty much|kind of|sort of|as if|"
                    r"as though|turns? into|turned into|reminds? me of)\b", re.I)


def is_metaphor(text, name):
    """'Your scalp is basically a greasy factory', 'smells a bit like a bakery': the thing is a comparison, not
    something on screen (production 2026-12-06: a factory stood beside her in a hair video). True when the thing's
    head word comes within four words after a comparison word."""
    head = PW.head(str(name or "").replace("_", " "))
    if not head:
        return False
    t = re.sub(r"\[[^\]]*\]", " ", str(text or "")).lower()
    for m in SIMILE.finditer(t):
        rest = re.findall(r"[a-z']+", t[m.end():])[:4]
        if any(w == head or PW.singular(w) == head for w in rest):
            return True
    return False


def apply(lines, beats, visuals, log=print, title=""):
    """The script with each line's plan visuals written in as bracket words (see the module notes)."""
    if not lines or not visuals:
        return lines
    idx = _beat_index(lines, beats)
    stage, made, new_do, out = [], [], 0, []
    n_things = 0
    for li, ln in enumerate(lines):
        j = idx[li]
        v = visuals[j] if j is not None and j < len(visuals) else {}
        m = HEAD.match(ln)
        brackets, label, text = (m.group(1), m.group(2), m.group(3)) if m else ("", "", ln)
        own = " ".join(re.findall(r"\[([^\]]*)\]", brackets)).lower()
        own_toks = set(re.findall(r"[a-z_:+]+", own))
        if "@" in own:                              # a new place: the things on stage stay behind
            stage = []
        add = []
        has_cast = "+" in own or "cutaway" in own or "show:" in own or "hold:" in own
        show = (v.get("show") or "").strip()
        name = thing_name(show) if show else ""
        held = arrived = False
        if name and _is_body(name):
            log(f"  [plan] line {li + 1}: '{show}' is part of her - not brought on")
            name = ""
        if name and is_junk(name, title):
            log(f"  [plan] line {li + 1}: '{show}' doesn't say what it is - not brought on")
            name = ""
        if name and is_metaphor(text, name):
            log(f"  [plan] line {li + 1}: '{show}' is a comparison in the line - not brought on")
            name = ""
        if name and is_furniture(name):
            log(f"  [plan] line {li + 1}: '{show}' is furniture - the set has its own, not brought on")
            name = ""
        if name and not has_cast:
            import direct_story
            if not direct_story.named_in(name, text):
                log(f"  [plan] line {li + 1}: '{show}' - the line doesn't name it, not brought on")
                name = ""            # a symbol for a feeling (a cracked cup, a lock: production 2026-12-12)
        if name and not has_cast and not PW.not_a_thing(name):
            same = next((t for t in made if key_of(t) == key_of(name)), None)
            do_text = (v.get("do") or "").lower()
            if same and same in stage:
                name = same                            # still beside her
            elif not label.strip() and ((_small(name) and (HOLD_DO.search(do_text) or not do_text)) or
                                        (HOLD_DO.search(do_text) and not _big(name))):
                # (only her hands hold things: on a co-star's line it comes on beside them - production "clouds
                # milked": ratboy's [hold: drone] never showed, 2026-12-05)
                add.append(f"hold: {name.replace('_', ' ')}")
                held = True
                if not same:
                    n_things += 1
                    made.append(name)
            elif n_things < MAX_THINGS or same:
                if not same:
                    n_things += 1
                    made.append(name)
                else:
                    name = same
                if len(stage) >= MAX_ON_STAGE:
                    add.append(f"+{stage.pop(0)} vanish")
                add.append(f"+{name} appear object")
                arrived = True
                stage.append(name)
        elif name and PW.not_a_thing(name):
            log(f"  [plan] line {li + 1}: '{show}' isn't one object - not brought on")
        cam = SHOTS.get(v.get("shot") or "", "")
        hook = li == 0                  # the hook is the director's close-up push-in: the plan's "high, point" on
        #                                 line 1 filmed the opening from the ceiling (production 2026-12-07)
        if hook:
            cam = ""
        if label.strip() and cam in ("pov", "high"):
            cam = ""                    # someone else's line: the viewer's-eye / top-down shots are hers (a POV on
                                        # ratboy's line filmed him dark, from under a thing - 2026-12-05)
        if cam and not (own_toks & set(catalog.CAMERAS)):
            if cam == "medium" and not (arrived or held):
                cam = ""                               # only when it comes on: a thing still there = the director's
                                                       # camera (every line was medium - production 2026-12-04)
            if cam:
                add.append(cam)
        anim, is_new = _do_word(v.get("do"))
        if show and not (arrived or held or name in stage):
            anim = None          # its action was about the thing ("clips the papers" -> a made-up "clips" pose)
        if anim in SOCIAL and not SOCIAL_SAID.search(text):
            anim = None          # a hug / kiss only when the line says so (production 2026-12-07: "[hug]" on
                                 # "Every hallway memory gone..." - she hugged puppygirl for no reason)
        if anim and not hook and not held and not (own_toks & set(catalog.ANIMS)) and not (is_new and new_do >= MAX_NEW_DO):
            add.append(anim)
            new_do += is_new
        if add:
            ln = f"[{', '.join(add)}] {brackets}{label}{text}"
        out.append(ln)
    if made:
        log(f"  [plan] on screen: {', '.join(t.replace('_', ' ') for t in made)}")
    return out
