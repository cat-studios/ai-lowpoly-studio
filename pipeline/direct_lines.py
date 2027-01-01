"""Auto-director, part 1: one script line -> its directions. Bracket words, moods and actions from the words, cast
directions (+name verb), speakers and labels, cleaning a line, beats."""
import re

import catalog
import overlays
import sfx as sfxlib


# "mad" as a whole word ("was made" was angry); a curt "Fine." / "Fine!" only as its own sentence ("you're fine." and
# "Fine, but I'm hiding" were angry)
ANGRY = re.compile(r"\b(hate|ugh|stupid|seriously|enough|grr+|hiss\w*|angry|mad\b|furious|idiot)|(?:^|[.!?]\s+)fine(?:[.!]|$)",
                   re.I)
SAD = re.compile(r"\b(sorry|sad|cry|crying|alone|miss|nobody|sigh|lonely|why me)\b", re.I)
LAUGH = re.compile(r"\b(ha(ha)+|he(he)+|lol|lmao)\b", re.I)
WIN = re.compile(r"\b(yay|yes!|did it|worked|win|genius|perfect|victory|finally)\b", re.I)
SCARED = re.compile(r"\b(help|scary|scared|ghosts?|no no|monsters?)\b|\brun(!|\s+away\b|\s+for (it|your life)\b)", re.I)
# ("run" alone isn't fear: "I run the place", "run by a cat" got the scared pose)
CAPS = re.compile(r"\b[A-Z]{3,}\b")


# "I'm not mad", "don't be sad", "never scared": a mood word right after a negation isn't that mood
NEGATION = re.compile(r"(?:\bnot|n't|\bnever|\bno longer|\bno need to be)\s+(?:\w+\s+){0,2}$", re.I)


def _says(rx, text):
    """rx matches somewhere in text that isn't negated."""
    return any(not NEGATION.search(text[:m.start()]) for m in rx.finditer(text))


def mood_of(text):
    if _says(SCARED, text):
        return "scared"
    if "?!" in text or "!?" in text or CAPS.search(text):
        return "surprised"
    if _says(ANGRY, text):
        return "angry"
    if _says(SAD, text):
        return "sad"
    if LAUGH.search(text):
        return "laugh"
    if WIN.search(text):
        return "win"
    if text.rstrip().endswith("?"):
        return "question"
    if text.strip().startswith("...") or text.rstrip().endswith("..."):
        return "smug"
    if "!" in text or re.search(r"\bnya\b", text, re.I):
        return "happy"
    return "neutral"


# handling something ("turn on the machine"): she points at it - at the thing she stands by if the line names none
HANDLING = re.compile(r"\b(turn(s|ing)? (it )?on|switch(es|ing)? (it )?on|press(es|ed|ing)?|push(es|ing)? the|"
                      r"flip(s|ping)? the|button|lever|grab\w*|pick(s|ing)? up|plug\w* in)\b", re.I)

# Action words: a line that says these gets that animation (checked in order; the first match wins).
# Used when the line's mood is neutral, happy, a question or smug. Strong moods keep their own animations.
ACTION_WORDS = [
    ("sneeze", re.compile(r"\b(achoo|a-?choo|sneez\w*|atchoo)\b", re.I)),
    ("facepalm", re.compile(r"\b(facepalm|face palm|my bad|how embarrassing|ugh+|oh my|sigh+)\b", re.I)),
    ("shiver", re.compile(r"\b(shiver\w*|freezing|chilly|brr+|so cold|too cold)\b", re.I)),
    ("blow_kiss", re.compile(r"\b(kiss(es)?|mwah+|xoxo|love you|blow a kiss)\b", re.I)),
    ("clap", re.compile(r"\b(clap\w*|applause|bravo|hooray)\b", re.I)),
    ("bow", re.compile(r"\b(bow|greetings|welcome to|ladies and gentlemen|nice to meet you)\b", re.I)),
    ("point", re.compile(r"\b(point\w*|look at (that|this)|over there|that way|this way|see that)\b", re.I)),
    ("point", HANDLING),     # handling something ("turn on the machine"): she points at it
    ("dance", re.compile(r"\b(dance|dancing|boogie|groove)\b", re.I)),
    ("spin", re.compile(r"\b(spin|spinning|twirl\w*)\b", re.I)),
    ("jump", re.compile(r"\b(jump\w*|hop|hopping|bounce\w*)\b", re.I)),
    ("stretch", re.compile(r"\b(stretch\w*|yawn\w*|wake up|woke up|good morning)\b", re.I)),
    # (not "rest" / "tired": "the rest of the day", "so tired." sat her on the floor - production 2026-12-06)
    # someone sitting, not a thing ("the magma sits deep down" made her sit): a person word before it, or it opens the line
    ("sit", re.compile(r"\b(sat down|sit(?:ting)? down|take a seat|have a seat)\b|(?:^\W*|\b(?:i|i'm|im|she|she's|we|"
                       r"we're|let's|me|you|you're|to|just|and)\s+(?:\w+\s+)?)(?:sit|sits|sitting)\b", re.I)),
    ("look_around", re.compile(r"\b(look around|where is|where's|where did|looking for|searching)\b", re.I)),
    ("think", re.compile(r"\b(think|thinking|hmm+|wonder|ponder|maybe)\b", re.I)),
    ("nod", re.compile(r"\b(yes|yeah|sure|agree|nod\w*|exactly)\b", re.I)),
    ("shake_head", re.compile(r"\b(no|nope|never|nah|don't|do not)\b", re.I)),
    ("wave", re.compile(r"\b(hi|hello|hey|bye|goodbye|wave|waving)\b", re.I)),
]


# body poses the words ask for whatever the mood (a sad line at a grave still kneels) - checked before ACTION_WORDS
POSE_WORDS = [
    ("kneel_place", re.compile(r"\b(plac\w*|lay\w*|leav\w*|put\w*|set\w*) (down )?(the |some |these |a few |my |her |his )?"
                               r"(flowers?|roses?|bouquet|wreath|candles?)\b(?! (?:on|in|onto) (?:\w+ ){0,3}(?:cakes?|cupcakes?|hair|vases?|tables?)\b)", re.I)),
    ("kneel", re.compile(r"\b(kneel\w*|knelt|on (my|her|his|our|their) knees|pray(ing|ed|s)?|"
                         r"(the|a|her|his|my|their|your) grave(stone)?(?! (mistake|danger|error|concern|news|tone))|"
                         r"tombstone|headstone)\b", re.I)),
    ("lie_down", re.compile(r"\b(lie down|lying down|lay down|laid down|lies down|lie (on|in) (the|my|a|her)|"
                            r"lying (on|in) (the|my|a|her)|in bed|(go|went|going) to sleep|fall(ing)? asleep|fell asleep|"
                            r"take a nap|nap time|stretched out on)\b", re.I)),
]
LIE_ON_WORDS = re.compile(r"\b(bed|sofa|couch|bench|hammock|mattress|futon)\b", re.I)


def pose_of(text):
    for anim, rx in POSE_WORDS:
        if rx.search(text or ""):
            return anim
    return None


def action_of(text):
    """The animation a line's words ask for, or None."""
    for anim, rx in ACTION_WORDS:
        if rx.search(text):
            return anim
    return None


QUOTED = re.compile(r"[\"“”]\s*([^\"“”]+?)\s*[\"“”]")       # the writing on a thing: paper "ETIQUETTE"


def parse_directions(line, marks):
    """'[closeup, angry] text' -> ({...}, 'text')."""
    if "]" not in line:                      # (a ":)" smiley inside "[texts: ...]" is not that typo)
        line = re.sub(r"^\s*\[([^\]\)]*)\)", r"[\1]", line)      # "[nod, confident) ..." typo from the AI
    m = re.match(r"\s*\[([^\]]*)\]\s*(.*)$", line)
    if not m:
        return {}, line.strip()
    d = {}
    inner = m.group(1)
    show = re.search(r"\bshow\s*:\s*([^,\]]+)", inner, re.I)          # "show: toilet open" (explainer object)
    if show:
        if QUOTED.search(show.group(1)):     # "show: permit "EIFFEL TOWER TEST"": a thing with writing, held up
            d["hold_thing"] = show.group(1).strip()
        else:
            d["show"] = show.group(1).strip().lower()
        inner = inner[:show.start()] + inner[show.end():]
    tx = re.search(r"\b(?:texts?|texting|messages?|dms?)\s*:\s*(.+)$", inner, re.I)
    if tx:                                   # "[texts: hello?? / are u mad at me?]" (to the bracket's end: commas ok)
        import phone
        d["texts"] = phone.split_texts(tx.group(1))
        inner = inner[:tx.start()]
    hud = []
    st = re.search(r"\bstatus\s*:\s*[^,\]]+", inner, re.I)
    if st:                                   # "[status: HUG 77 / 168]": its words are text, not a hug
        hud = overlays.parse(st.group(0))[0]
        inner = inner[:st.start()] + inner[st.end():]
    ph = re.search(r"\bphone\s*:\s*([a-z_ ]+)", inner, re.I)
    if ph:                                   # "[phone: lock]" / home / call / off - phone mode (phone.py)
        import phone
        scr = phone.screen_word(ph.group(1).strip())
        if scr is not None:
            d["phone"] = scr
        inner = inner[:ph.start()] + inner[ph.end():]
    sg = re.search(r"\b(?:sign|place_sign|road_sign|signpost|town_sign)\s*:\s*([^,\]]+)", inner, re.I)
    if sg:                                   # "[sign: PRAGUE / 1601]": a real sign beside her (direct_story.place_signs)
        d["sign"] = re.sub(r"[\"“”']", "", sg.group(1)).strip()
        inner = inner[:sg.start()] + inner[sg.end():]
    fr = re.search(r"\b(?:frame|framed|portrait|painting)\s*:\s*([^,\]]+)", inner, re.I)
    if fr:                                   # "[frame: the printing press / 1440]": a framed picture, full screen
        d["frame"] = re.sub(r"[\"“”']", "", fr.group(1)).strip()      # (direct_story.framed_pictures)
        inner = inner[:fr.start()] + inner[fr.end():]
    for fm in list(re.finditer(r"\bfire\s*:\s*([^,\]]+)", inner, re.I))[::-1]:
        d.setdefault("fire", []).insert(0, fm.group(1).strip().lower())     # "fire: window", "fire: off"
        inner = inner[:fm.start()] + inner[fm.end():]
    ht = re.search(r"\b(?:hat|cap|wearing)\s*:\s*([^,\]]+)", inner, re.I)
    if ht:                                   # "[hat: propeller]" ... "[hat: off]" (direct_story.hats carries it on)
        d["hat"] = ht.group(1).strip().lower()
        inner = inner[:ht.start()] + inner[ht.end():]
    mg = re.search(r"\b(?:magnify|magnifier|magnifying_glass|zoom)\s*:\s*([^,\]]+)", inner, re.I)
    if mg:                                   # "[magnify: germs]": a magnifying glass held up, its lens full of germs
        d["magnify"] = mg.group(1).strip().lower()                 # (direct_story.magnifiers)
        inner = inner[:mg.start()] + inner[mg.end():]
    hd = re.search(r"\b(?:hold|holding|holds|show_off)\s*:\s*([^,\]]+)", inner, re.I)
    if hd:                                   # "[hold: bag of nuts]": that thing in her hand, held up (label on it)
        d["hold_thing"] = hd.group(1).strip()
        inner = inner[:hd.start()] + inner[hd.end():]
    pt = re.search(r"\b(?:pattern|world)\s*:\s*([a-z]+)", inner, re.I)
    if pt:                                   # a pattern set's world changes (blender_opart: swirl, rings, ..., next)
        d["pattern"] = pt.group(1).lower()
        inner = inner[:pt.start()] + inner[pt.end():]
    dk = re.search(r"\b(?:desktop|window)\s*:\s*(off|out|on|in)\b|\bstep[_ ]?(out|in)(?:[_ ]of[_ ](?:the[_ ])?(?:window|screen|computer))?\b", inner, re.I)
    if dk:                                   # desktop videos: "[step_out]" of the window / "[desktop: on]" back in
        d["desk"] = (dk.group(1) or dk.group(2)).lower() in ("on", "in")
        inner = inner[:dk.start()] + inner[dk.end():]
    dg = re.search(r"\bdrag(?:s|ged|ging)?\b", inner, re.I)
    if dg:                                   # a cursor drags her window around
        d["drag"] = True
        inner = inner[:dg.start()] + inner[dg.end():]
    hg = re.search(r"\bhug(?:s|ging)?\b(?:\s*:\s*|\s+)?\+?([a-z][a-z0-9_]*)?", inner, re.I)
    if hg and not re.match(r"_?self", inner[hg.end():] or "", re.I):     # "[hug mom]", "[hug: +mom]", "[hug]"
        d["action"] = "hug"
        d["hug"] = (hg.group(1) or "").lower()
        inner = inner[:hg.start()] + inner[hg.end():]
    em = re.search(r"\bemote\s*:\s*([^,\]]+)", inner, re.I)          # "emote: sweat" (over her head)
    if em:
        word = re.sub(r"[^a-z?!]+", "", em.group(1).lower())
        d["emote"] = "" if word in ("off", "none", "no") else EMOTE_WORDS.get(word, "")
        inner = inner[:em.start()] + inner[em.end():]
    more, inner = overlays.parse(inner)              # "meter: stress 99", "tag: BOSS: ME"... (game overlays)
    if hud or more:
        d["hud"] = hud + more
    cuts = list(re.finditer(r"\bcut(?:away)?\s*:\s*([^,\]]+)", inner, re.I))   # "cutaway: a plane flying past"
    if len(cuts) > 1:
        # "[cutaway: a tiebreaker sign, cutaway: a judge's gavel] Number 2: The judge's vote." - the writer lists the
        # line before's and this line's; keep the one the line names (else the last), the rest were wants ("gav")
        said = set(re.findall(r"[a-z]{3,}", m.group(2).lower()))
        keep = next((c for c in cuts if said & set(re.findall(r"[a-z]{3,}", c.group(1).lower())) - {"the", "and"}),
                    cuts[-1])
        for c in cuts[::-1]:
            if c is not keep:
                inner = inner[:c.start()] + inner[c.end():]
    cut = re.search(r"\bcut(?:away)?\s*:\s*([^,\]]+)", inner, re.I)
    if cut:
        what = cut.group(1).strip()
        cam_only = [w for w in re.split(r"[\s_-]+", what.lower()) if w]
        inner = inner[:cut.start()] + inner[cut.end():]
        if what and all(w in catalog.CAMERAS or w in catalog.MOVES or w in CAM_WORDS or w in MOVE_WORDS
                        or w in ("zoom", "in", "out", "up", "shot", "extreme") for w in cam_only):
            # "[cutaway: macro]" / "[cutaway: zoom_in]": camera words, not a thing to show (the egg video, 2026-11-27)
            inner += ", " + what.replace(" ", "_")
        else:
            d["cutaway"] = what
    snd = re.search(r"\bsfx\s*:\s*([^,\]]*)", inner, re.I)
    if snd:
        # "[sfx: cat purr]": the words split on spaces gave an empty sound + stray words "cat", "purr" (even
        # "[sfx: boom]" lost its sound) - the whole name is one sound; run_episode.real_sounds fetches a new one
        d["sfx"] = re.sub(r"[^a-z0-9]+", "_", snd.group(1).strip().lower()).strip("_")
        inner = inner[:snd.start()] + inner[snd.end():]
    sc = re.search(r"@\s*([^,\]]+)", inner)           # "@ falling through clouds" = scene change
    if sc:
        # "[@ kitchen jump, excited]" / "[@library enter]": direction words the AI glued onto the place go back to
        # the directions (the set was made for a "kitchen jump")
        ws = sc.group(1).split()
        vocab = set(catalog.ANIMS) | set(catalog.CAMERAS) | set(catalog.MOVES) | set(catalog.EXPRESSIONS) \
            | set(catalog.CAST_VERBS) | set(getattr(catalog, "LIGHTS", {}))
        vocab.discard("trip")                          # "[@ school trip]" is a place
        tail = []
        while len(ws) > 1 and ws[-1].lower() in vocab:
            tail.insert(0, ws.pop())
        d["scene"] = place_named(" ".join(ws))
        if not d["scene"]:                             # "[@ place, phone: call]": the prompt's word, we stay where we are
            d.pop("scene")
        inner = inner[:sc.start()] + (", " + ", ".join(tail) + "," if tail else "") + inner[sc.end():]
    tokens = [t.replace("-", "_") for t in re.split(r"[,\s]+", inner.strip().lower()) if t]
    tokens = _take_cast(tokens, marks, d)
    late = []                              # actions named only by the AI's own words ("floating")
    wants = []                             # unknown words that may be actions to make (animgen)
    for i, t in enumerate(tokens):
        joined = re.fullmatch(r"(walk_to|run_to|sneak_to)_(\w+)", t)   # AI often writes walk_to_center
        if joined and joined.group(2) in marks:
            d["action"], d["to"] = joined.group(1), joined.group(2)
            continue
        if t in marks and i and tokens[i - 1] in (*catalog.MOVE_ANIMS, "point"):
            d["to"] = t                    # "[run_to back]", "[point back]": the mark, not the "back" camera
        elif t in catalog.CAMERAS:
            d["camera"] = t
        elif t in catalog.MOVES:
            d["move"] = t
        elif t in catalog.ANIMS and "action" in d and t in catalog.EXPRESSIONS:
            d["expression"] = t          # "[run_to_back, scared]": second word is the mood
        elif t in catalog.ANIMS and d.get("action") not in catalog.MOVE_ANIMS:
            if d.get("action") in catalog.EXPRESSIONS:
                d.setdefault("expression", d["action"])      # "[angry, trip]": the first word is her face
            d["action"] = catalog.prefer_builtin(t)   # a made one a built-in covers ("cheer") plays the built-in
        elif t in catalog.EXPRESSIONS:
            d["expression"] = t
        elif t in marks:
            d["to"] = t
        elif t in catalog.LIGHTS or t in catalog.LIGHT_ALIASES or t.startswith("light:"):
            name = t.split(":", 1)[-1]
            name = catalog.LIGHT_ALIASES.get(name, name)
            if name in catalog.LIGHTS:
                d["light"] = name          # the light changes from this shot on: [night], [sunset], [dawn]
        elif t in FIRE_WORDS:                       # "[fire]", "[on_fire]": flames beside her (and embers)
            d.setdefault("fire", []).append("here")
        elif t in catalog.PARTICLES or t in catalog.PARTICLE_ALIASES or t.startswith("fx:") or t in ("no_fx", "nofx"):
            name = t.split(":", 1)[-1]
            if name in ("no_fx", "nofx", "none"):
                d["particles"] = []
            else:
                name = catalog.PARTICLE_ALIASES.get(name, name)
                if name in catalog.PARTICLES:
                    d.setdefault("particles", [])
                    if name not in d["particles"]:
                        d["particles"].append(name)
        elif t in sfxlib.all_slots() and t not in ("sit_down", "pick_up") or t.startswith("sfx:"):       # these two are moves
            d["sfx"] = t.split(":", 1)[-1]
        elif t.startswith("face:") or t in ("face_left", "face_right", "face_away"):
            d["face"] = t.split(":", 1)[-1].replace("face_", "")
        elif re.fullmatch(r"\d+(\.\d+)?s?", t):
            d["duration"] = float(t.rstrip("s"))
        elif t in CAM_WORDS:                        # "[mid, happy]": the AI's own camera words
            d.setdefault("camera", CAM_WORDS[t])
        elif t in MOVE_WORDS:                       # "[zoom_in]" was made into a pose by the animation maker
            d.setdefault("move", MOVE_WORDS[t])
        elif t == "walk_off":                       # a method fake-out: she walks off and comes back (the Void, later)
            d["walk_off"] = True
        elif t in catalog.CAST_VERBS or t in JUNK_WORDS or re.fullmatch(r"[a-z]+_(to|by|in|out|off)", t):
            pass      # verbs for other things ("hold", "bounce"), film words ("angle"), made-up walks ("swim_by")
        elif t in MOOD_WORDS:                       # "[jump, excited]": the AI's own mood words
            d.setdefault("expression", MOOD_WORDS[t])
        elif t in ANIM_WORDS:                       # "[floating]" - only when no real action was named
            late.append(ANIM_WORDS[t])
        elif t.startswith("do:") and (t[3:] in catalog.ANIMS or catalog.builtin_for(t[3:])):   # "[do:pat]", "[do:plead]"
            d.setdefault("action", catalog.prefer_builtin(t[3:]))
        elif t.startswith("do:") and len(t) > 3:    # "[do:salute]": an action she can't do yet - made at render
            d.setdefault("want", t[3:])
        elif catalog.builtin_for(t):                # "[cheering]", "[chuckles]": a built-in gesture by another word
            late.append(catalog.builtin_for(t))
        elif re.fullmatch(r"[a-z][a-z_]{2,23}", t):   # an unknown word: maybe an action ("[yawn]") - render decides
            wants.append(t)
    if late and "action" not in d:
        d["action"] = late[0]
    if wants and "want" not in d and "action" not in d:
        d["want"] = wants[0]
    if d.get("action") in catalog.EXPRESSIONS and pose_of(m.group(2)):
        d["expression"] = d.pop("action")  # "[sad] ...lay down on the bed": the mood is a face, the words a pose
    elif d.get("action") in catalog.EXPRESSIONS:
        d.setdefault("expression", d["action"])      # "[sad] You look so drained, nya.": "nya" made her beam
    if d.get("action") == "lie_down" and "to" not in d:
        on = LIE_ON_WORDS.search(m.group(1) if m else "")
        if on:
            d["on"] = on.group(1).lower()          # "[lie_down bed]" when the set has no mark called bed
    if "to" in d and d.get("action") == "lie_down":
        d["on"] = d.pop("to")              # "[lie_down bed]": lie ON the bed, don't walk to the mark beside it
    elif "to" in d and d.get("action") == "point":
        d["at"] = d.pop("to")              # "[point counter]": point AT it, don't walk there
    elif "to" in d and d.get("action") not in catalog.MOVE_ANIMS:
        d["action"] = d.get("action") if d.get("action") in catalog.MOVE_ANIMS else "walk_to"
    return d, m.group(2).strip()


def cast_kind(name):
    """'mom' -> person, 'car' -> thing (a guess; the episode's cast entry can say otherwise)."""
    words = set(re.split(r"[_\s]+", name.lower()))
    if words & catalog.PERSON_WORDS or name.rstrip("s") in catalog.PERSON_WORDS or words & ROLE_PEOPLE:
        return "person"
    try:                         # one of your actors has this name or role ("construction_worker"): a person
        import actors as AC
        a = AC.pick(name)
        if a and not a.get("builtin") and a.get("kind") != "thing":
            return "person"
    except Exception:
        pass
    return "thing"


ROLE_PEOPLE = set("""worker builder teacher farmer pilot captain sailor pirate knight wizard witch vampire chef baker
waiter waitress cashier clerk nurse doctor dentist firefighter fireman policeman policewoman officer guard soldier
mailman postman plumber mechanic artist singer dancer coach referee scientist astronaut neighbour neighbor
grandma grandpa auntie uncle cousin dr mr mrs ms prof""".split())


PLACE_LABEL = re.compile(r"^\s*(?:(?:new\s+)?place|location|setting|scene|set)\s*:\s*", re.I)      # "[@ place: NASA HQ]"
# the prompt's own words, filler and the stage's marks: alone they name no place
NO_PLACE = set("""place places location setting scene set somewhere anywhere nowhere elsewhere here there same other another different
new a an the some of in at on to center centre front left right back""".split())


def place_named(text):
    """The place a "[@ ...]" names, without a "place:" label; "" when it names none (prompt words, a mark, a person - but
    "the dentist" is where they work: a ready place lists them)."""
    name = PLACE_LABEL.sub("", str(text or "")).strip()
    left = set(re.findall(r"\w+", name.lower())) - NO_PLACE
    if left <= catalog.PERSON_WORDS | ROLE_PEOPLE:
        left &= {w for s in catalog.all_sets().values() if s.get("kind") == "ready" for w in str(s.get("words")).split()}
    return name if left else ""


def _known_word(t, marks):
    """A bracket word that means something on its own (a camera, verb, mark, mood...) - not part of a name."""
    return (t.startswith(("+", "from_", "to:", "fx:", "sfx:", "light:", "face:")) or t in marks
            or t in catalog.CAMERAS or t in catalog.MOVES or t in catalog.ANIMS or t in catalog.EXPRESSIONS
            or t in catalog.CAST_VERBS or t in catalog.LIGHTS or t in catalog.LIGHT_ALIASES
            or t in catalog.PARTICLES or t in catalog.PARTICLE_ALIASES or t in MOOD_WORDS or t in ANIM_WORDS)


# words the AI writes in brackets that aren't in the vocabulary, mapped onto it
CAM_WORDS = {    # -> camera ("[mid, wave]" asked the animation maker to invent a "mid" pose)
    **dict.fromkeys("mid mid_shot midshot medium_shot waist full full_shot two_shot".split(), "medium"),
    **dict.fromkeys("close close_up closeshot close_shot face closer closerup closer_up".split(), "closeup"),
    **dict.fromkeys("wide_shot long long_shot establishing far_shot".split(), "wide"),
    **dict.fromkeys("overhead aerial".split(), "high"),
    **dict.fromkeys("top_down topdown birds_eye birdseye from_above".split(), "top"),
    **dict.fromkeys("low_angle".split(), "low"),
    **dict.fromkeys("worms_eye worm_eye wormseye from_the_floor floor_cam".split(), "worm"),
    **dict.fromkeys("tilt tilted tilted_angle canted dutch_angle dutch_tilt".split(), "dutch"),
    **dict.fromkeys("phone phone_cam front_camera facecam face_cam video_call vlog".split(), "selfie"),
    **dict.fromkeys("extreme_closeup extreme_close_up eyes".split(), "macro"),
    **dict.fromkeys("first_person your_eyes viewer viewer_pov".split(), "pov"),
    **dict.fromkeys("fish_eye fisheye_lens wide_lens bulge".split(), "fisheye"),
    **dict.fromkeys("profile profile_shot face_to_face side_by_side facing_each_other".split(), "face_off"),
}
MOVE_WORDS = {"zoom_in": "push_in", "zoom": "push_in", "dolly_in": "push_in", "zoom_out": "pull_out",
              "dolly_out": "pull_out", "pan": "orbit", "circle": "orbit", "tracking": "follow", "track": "follow",
              "handheld": "shake", "shaky": "shake"}
JUNK_WORDS = set("angle shot cut scene camera cam frame focus beat pause transition fade still static_shot "
                 "background foreground center_frame mid_frame dreamy busy serious".split())
MOOD_WORDS = {   # -> expression
    **dict.fromkeys("excited joyful cheerful delighted glad thrilled giddy ecstatic playful".split(), "happy"),
    **dict.fromkeys("shocked amazed startled stunned shook astonished gasp wide_eyes wide_eyed wideeyed".split(), "surprised"),
    **dict.fromkeys("mad furious annoyed grumpy frustrated irritated".split(), "angry"),
    **dict.fromkeys("worried nervous afraid terrified panicked frightened anxious".split(), "scared"),
    **dict.fromkeys("upset gloomy disappointed sorry heartbroken".split(), "sad"),
    **dict.fromkeys("proud confident cocky sassy sly smirking".split(), "smug"),
    **dict.fromkeys("smile smiling grin grinning beaming".split(), "happy"),
    **dict.fromkeys("wink winking".split(), "wink"),
    **dict.fromkeys("blush blushing shy flustered embarrassed".split(), "blush"),
    **dict.fromkeys("eyeroll eye_roll eyerolling unimpressed".split(), "eyeroll"),
    **dict.fromkeys("frown frowning pout pouting sulk sulking teary".split(), "sad"),
    **dict.fromkeys("glare glaring scowl scowling".split(), "angry"),
    **dict.fromkeys("gasp gasping wide_eyed".split(), "surprised"),
}
ANIM_WORDS = {   # -> animation, used only when the brackets name no action of their own
    "floating": "float_up", "flying": "float_up", "hovering": "float_up", "dancing": "dance", "jumping": "jump",
    "waving": "wave", "laughing": "laugh", "giggling": "giggle", "crying": "sad", "sobbing": "sad",
    "pointing": "point", "thinking": "think", "confused": "think", "puzzled": "think", "curious": "think",
    "clapping": "clap", "bowing": "bow", "spinning": "spin", "shivering": "shiver", "sneezing": "sneeze",
    "celebrating": "celebrate", "cheering": "celebrate", "stretching": "stretch", "nodding": "nod",
    "shrug": "shrug", "shrugging": "shrug", "facepalming": "facepalm",
    "lying": "lie_down", "sleeping": "lie_down", "asleep": "lie_down", "napping": "lie_down",
    "kneeling": "kneel", "praying": "kneel",
}


# ghost and shadow people (2026-11-27, from an eerie explainer Reel): pale see-through figures for spirits, memories,
# other versions of you; flat dark silhouettes for faceless strangers. By a word after the verb, or by the name.
STYLE_OPTIONS = {"ghost": "ghost", "ghostly": "ghost", "spirit": "ghost", "transparent": "ghost",
                 "shadow": "shadow", "silhouette": "shadow", "dark": "shadow"}
GHOST_NAMES = set("ghost ghosts spirit spirits phantom phantoms specter spectre apparition memory memories echo soul "
                  "souls afterlife".split())
GHOST_PHRASES = ("past_self", "future_self", "other_me", "other_self", "past_me", "future_me", "old_me", "younger_me")
SELF_NAME = re.compile(r"^(?:(?:past|future|younger|older|old|young|little|baby|evil|mirror|other|alternate|"
                       r"dream|tomorrow|yesterday|clone)_?)+(?:self|me|myself)$")


def is_self(who):
    """A cast name that is HER in another form - past_self, future_me, evil_self: played by her own model."""
    return bool(SELF_NAME.match(str(who or "").lower()))


SHADOW_NAMES = set("shadow shadows silhouette silhouettes shade shades".split())
FIGURE_WORDS = set("figure figures stranger strangers person man woman guy girl boy kid child someone".split())


def cast_style(who, info=None, events=()):
    """"ghost", "shadow" or None for a cast member: a style its events ask for, else its name ("ghost_mom",
    "shadow_people", "past_self"), else its looks."""
    for e in events:
        if e.get("who") == who and e.get("style") in ("ghost", "shadow"):
            return e["style"]
    if (info or {}).get("style") in ("ghost", "shadow"):
        return info["style"]
    words = set(re.split(r"[_\s]+", str(who).lower()))
    looks = set(re.findall(r"[a-z]+", str((info or {}).get("looks") or "").lower()))
    if words & GHOST_NAMES or any(p in str(who).lower() for p in GHOST_PHRASES) \
            or looks & {"ghost", "ghostly", "translucent"}:
        return "ghost"
    if words & SHADOW_NAMES or looks & {"silhouette", "shadowy", "faceless"}:
        return "shadow"
    return None


def apply_styles(shots, cast):
    """Every cast member gets its "style" (cast_style); a ghost or shadow that's only a name ("+ghost", "+shadow")
    is a person - "shadow" is otherwise a thing word (NOT_PEOPLE). Changes `cast` in place."""
    evs = [e for s in shots for e in s.get("events") or []]
    objects = {e.get("who") for e in evs if e.get("kind") == "thing"}
    for who, info in list((cast or {}).items()):
        if not isinstance(info, dict):
            continue
        if who in objects and info.get("type") == "person" and not info.get("actor"):
            info["type"] = "thing"
        st = cast_style(who, info, evs)
        if not st:
            continue
        info["style"] = st
        rest = set(re.split(r"[_\s]+", who.lower())) - GHOST_NAMES - SHADOW_NAMES - {"self", "me", "past", "future",
                                                                                     "other", "old", "younger"}
        if info.get("type") != "person" and not (rest & GROUP_WORDS) and (
                not rest or rest <= FIGURE_WORDS or cast_kind("_".join(rest)) == "person"):
            info["type"] = "person"
    return cast


# the writer's other forms of the cast verbs ("+mail_truck crashes_in splashing mud" was read as a plain "enter" -
# the stand-in ambulance then drove in, 2026-11-28)
VERB_FORMS = {
    **dict.fromkeys("crashes_in crashing_in crashed_in crash crashes crashing smashes_in bursts_in".split(), "crash_in"),
    **dict.fromkeys("enters entering entered arrives arriving arrived walks_in comes_in runs_in drives_in".split(),
                    "enter"),
    **dict.fromkeys("appears appearing appeared pops_up shows_up".split(), "appear"),
    **dict.fromkeys("grows growing grew grows_big gets_bigger swells expands".split(), "grow"),
    **dict.fromkeys("rises rising lifts_off lifting_off lifted_off takes_off took_off flies_up floats_up".split(), "rise"),
    **dict.fromkeys("shrinks shrinking shrank shrunk gets_smaller".split(), "shrink"),
    **dict.fromkeys("vanishes vanishing vanished disappears disappearing disappeared".split(), "vanish"),
    **dict.fromkeys("exits exiting exited leaves leaving left_scene walks_out runs_out drives_off".split(), "exit"),
    **dict.fromkeys("falls falling fell drops_in".split(), "fall"),
    **dict.fromkeys("flies_by flying_by flew_by zooms_by zooming_by".split(), "fly_by"),
    **dict.fromkeys("flings flung flinging thrown throws yeeted yeet launched launches tumbles flies_across".split(),
                    "fling"),
    **dict.fromkeys("tips_over tipped_over tipping_over tips topples toppled falls_over fell_over knocked_over".split(),
                    "tip_over"),
    "bounces": "bounce", "bouncing": "bounce", "spins": "spin", "spinning": "spin", "shakes": "shake",
    "shaking": "shake", "holds": "hold", "holding": "hold",
}


def _take_cast(tokens, marks, d):
    """Pull '+name verb [from_side] [mark]' groups out of the token list into d['events']."""
    rest, i = [], 0
    tokens = [VERB_FORMS.get(t, t) for t in tokens]
    # "[huge_crowd enter, shocked]": the AI forgot the "+" - an unknown word right before an arrival verb is someone
    # coming on all the same (only arrival verbs: "[scared run]" is not a cast member called "scared")
    tokens = ["+" + t if (not t.startswith("+") and k + 1 < len(tokens)
                          and tokens[k + 1] in ("enter", "crash_in", "appear", "fall", "fly_by")
                          and re.fullmatch(r"[a-z][a-z0-9_]{1,23}", t) and not _known_word(t, marks)) else t
              for k, t in enumerate(tokens)]
    while i < len(tokens):
        t = tokens[i]
        if not (t.startswith("+") and len(t) > 1):
            rest.append(t)
            i += 1
            continue
        who, _, verb = t[1:].partition(":")
        who = re.sub(r"[^a-z0-9_]+", "", who)[:24]
        ev = {"who": who}
        i += 1
        if not verb:
            # "+mail van crash_in": the AI wrote a two- or three-word name - the words up to the verb are the name
            j, extra = i, []
            while j < len(tokens) and len(extra) < 2 and not _known_word(tokens[j], marks):
                extra.append(re.sub(r"[^a-z0-9_]+", "", tokens[j]))
                j += 1
            if extra and j < len(tokens) and (tokens[j] in catalog.CAST_VERBS or tokens[j] in catalog.ANIMS):
                who = "_".join([who, *extra])[:24]
                ev["who"], i = who, j
        if not verb and i < len(tokens) and (tokens[i] in catalog.CAST_VERBS or tokens[i] in catalog.ANIMS):
            verb = tokens[i]
            i += 1
        ev["do"] = verb if (verb in catalog.CAST_VERBS or verb in catalog.ANIMS) else "enter"
        while i < len(tokens):           # options that belong to this cast member
            o = tokens[i]
            if o.startswith("from_") and o[5:] in catalog.FROM_SIDES:
                ev["from"] = o[5:]
            elif ev["do"] in catalog.MOVE_ANIMS and o in marks and "to" not in ev:
                ev["to"] = o
            elif o.startswith("to:") and o[3:] in marks:
                ev["to"] = o[3:]
            elif o in STYLE_OPTIONS:          # "+mom enter ghost": she comes on as a ghost
                ev["style"] = STYLE_OPTIONS[o]
            elif o in ("object", "prop"):     # "+outlet_robot appear object": a thing, whatever its name says
                ev["kind"] = "thing"              # (visual_plan: a robot gadget isn't played by a person)
            else:
                break
            i += 1
        if who:
            d.setdefault("events", []).append(ev)
    return rest


def _stage_for_events(shot, d):
    """Things crashing or falling in need a camera that shows the room, and a bit of shake."""
    if shot.get("camera") == "selfie":
        return                        # her phone films it: an arrival doesn't move the camera (Talk to you)
    big = [e for e in shot.get("events", []) if e["do"] in ("crash_in", "fall", "fly_by")]
    if big and "camera" not in d:
        shot["camera"] = "wide"
    if any(e["do"] == "crash_in" for e in big) and "move" not in d:
        shot["move"] = "shake"
    if any(e["do"] in ("enter", "appear") and not e.get("cutaway") for e in shot.get("events", [])) \
            and "camera" not in d and shot.get("camera") not in ARRIVAL_CAMS:
        shot["camera"] = "medium"     # only these cameras pull back to show the arrival beside her (a side shot lost the dog)


GROUP_WORDS = set("army armies crowd crowds team group squad troops audience everyone everybody people herd "
                  "flock swarm gang class family".split())


SPEAKER = re.compile(r"^\s*([A-Za-z][A-Za-z '-]{0,30}?)\s*:\s+")   # "Ethan: hey there" - a named speaker


FIRE_WORDS = {"fire", "flames", "on_fire", "burning", "ablaze", "inferno"}

# Emotes over her head (the reference Reels, 2026-12-03: a sweat drop when awkward, sparkles, hearts, "?", "!").
# "[emote: sweat]" in a script, or by themselves from the line's mood (emotes); blender_build draws them.
EMOTES = ("sweat", "heart", "anger", "sparkle", "question", "exclaim")
EMOTE_WORDS = {"sweat": "sweat", "sweatdrop": "sweat", "drop": "sweat", "nervous": "sweat", "awkward": "sweat",
               "heart": "heart", "hearts": "heart", "love": "heart", "anger": "anger", "angry": "anger",
               "mad": "anger", "vein": "anger", "sparkle": "sparkle", "sparkles": "sparkle", "shine": "sparkle",
               "stars": "sparkle", "question": "question", "?": "question", "confused": "question",
               "exclaim": "exclaim", "exclamation": "exclaim", "!": "exclaim", "alert": "exclaim", "shock": "exclaim"}
CUTAWAY_MIN_WORDS = 4


def _merge_cutaway_beats(shots):
    """A cutaway on a beat of 1-3 words ("Number 5:") was on screen for half a second before cutting back to her:
    the next beats of the same line join it until it has CUTAWAY_MIN_WORDS words ("Number 5: The Cheetah!")."""
    k = 0
    while k < len(shots):
        sh = shots[k]
        g = sh.get("beat_group")
        while sh.get("cutaway") and g is not None and len(str(sh.get("line", "")).split()) < CUTAWAY_MIN_WORDS \
                and k + 1 < len(shots) and shots[k + 1].get("beat_group") == g \
                and not shots[k + 1].get("cutaway") and not shots[k + 1].get("events") \
                and not shots[k + 1].get("arrive") \
                and shots[k + 1].get("set") == sh.get("set") and shots[k + 1].get("speaker") == sh.get("speaker"):
            nxt = shots.pop(k + 1)
            sh["line"] = f"{sh.get('line', '')} {nxt.get('line', '')}".strip()
            if nxt.get("wipe"):
                sh["wipe"] = True
        k += 1


ENTER_WORDS = re.compile(r"^(?:enter|enters|entering|in comes|here comes|cue)\s+\+([A-Za-z0-9_]+)\s*[,.!:;-]?\s*", re.I)


ROUND_NOTE = re.compile(r"(\[[^\]]*\])|\([^()]*\)")     # (a "[texts: hi (lol)]" keeps its own)
ASIDE = re.compile(r"\((?![^():]*:)\s*\S+(?:\s+\S+){2,}[.!?]\s*\)")   # "(It's actually just the lamp.)": said, as before
_KEY = re.compile(r"\s*([a-z_]+)\s*:", re.I)


def carry_directions(lines):
    """A line of directions only ("[night, +lamp appear]") was a silent shot: they go to the next line, whose own words
    win. It stays a shot of its own at the end, before another place or someone else's line, or with texts to read."""
    out, carry = [], ""
    for i, raw in enumerate(lines):
        b = re.match(r"^\s*\[([^\]]*)\]\s*(.*)$", raw, re.S)
        mine, text = (b.group(1), b.group(2)) if b else ("", raw.lstrip())
        if carry:
            keys = {m.group(1).lower() for p in mine.split(",") if (m := _KEY.match(p))} - {"fire"}
            own = [p.strip().lower() for p in mine.split(",")]
            parts = [p.strip() for p in carry.split(",") if p.strip() and p.strip().lower() not in own
                     and not ((m := _KEY.match(p)) and m.group(1).lower() in keys)]
            mine = ", ".join([*parts, *([mine] if mine.strip() else [])])
            raw = f"[{mine}] {text}" if mine else text
            carry = ""
        if mine and not text.strip() and i + 1 < len(lines) and not re.search(r"\b(?:texts?|texting|messages?|dms?)\s*:", mine, re.I) \
                and not re.match(r"^\s*(?:\[[^\]]*@[^\]]*\]|(?:\[[^\]]*\]\s*)?[A-Za-z][A-Za-z '-]{0,30}?\s*:\s)", lines[i + 1]):
            carry = mine
            continue
        out.append(raw)
    return out


def tidy_line(raw):
    """Fix the AI's script slips before a line is cut into beats (cut first, half a bracket was spoken):
    "[mid, sneeze, facepalm) Ahhh!" / "(facepalm] ..." -> one bracket; "Wizard: +Wizard: This..." -> one label;
    "Enter +wizard, smug He just..." (a stage direction in the spoken words) -> "[+wizard enter] He just..."."""
    s = raw
    b = re.match(r"^\s*([\[(])([^\])\[(]{0,160})([\])])", s)
    if b and b.group(1) + b.group(3) in ("[)", "(]") \
            and not (b.group(1) == "[" and "]" in s[b.end(3):]):   # (a ":)" smiley inside "[texts: ...]")
        s = s[:b.start(1)] + "[" + b.group(2) + "]" + s[b.end(3):]
    while True:     # "[wide, scared] [+past_self appear ghost] ..." - two groups; the second was spoken
        g = re.match(r"^(\s*)\[([^\]]*)\]\s*\[([^\]]*)\]", s)
        if not g:
            break
        s = g.group(1) + "[" + ", ".join(x for x in (g.group(2).strip(), g.group(3).strip()) if x) + "]" + s[g.end():]
    m = re.match(r"^(\s*(?:\[[^\]]*\]\s*)?)(.*)$", s, re.S)
    dirs, text = m.group(1), m.group(2)
    text = re.sub(r"^\+?([A-Za-z][\w '-]{0,30}?)\s*:\s*\+?\1\s*:\s*", r"\1: ", text, flags=re.I)
    said = text                    # "(on screen: a tiny lawnmower)" is a note, never said: out before beats cut it in two
    while (cut := ROUND_NOTE.sub(lambda m: m.group(0) if m.group(1) or ASIDE.fullmatch(m.group(0)) else "", said)) != said:
        said = cut
    if said != text:
        said = re.sub(r"^([A-Za-z][\w'-]*(?: [A-Za-z][\w'-]*){0,2})\s+:\s*", r"\1: ", said)   # "Finn ( adventure man ) : ..."
        text = re.sub(r"\s{2,}", " ", said).strip()
        if re.fullmatch(r"[A-Za-z][\w '-]{0,30}:|\W*", text):
            text = ""                                  # only "Pip:" or a full stop was left
    extra = []
    while True:
        e = ENTER_WORDS.match(text)
        if not e:
            break
        extra.append(f"+{e.group(1).lower()} enter")
        text = text[e.end():]
        mood = re.match(r"([a-z]+)\s*[,.!:;-]?\s+(?=[A-Z])", text)    # "smug He just..." - how they come in
        if mood and (mood.group(1) in catalog.EXPRESSIONS or mood.group(1) in MOOD_WORDS):
            text = text[mood.end():]
    if extra:
        dirs = (dirs.rstrip()[:-1] + ", " if dirs.strip() else "[") + ", ".join(extra) + "] "
    return dirs + text


LABEL_DROP = {"the", "my", "your", "old", "young", "little", "big"} | set(STYLE_OPTIONS)


def label_speaker(label, speakers):
    """The speaker a "Name:" label means. Exact first; else a label of two or more words that names a speaker with
    her own name or a style word mixed in: "Past Lavender:" = past_self, "Ghost Mom:" = mom. Speaker names in the
    label are dropped (her name), the rest must all be words of ONE speaker's name. None = not a speaker."""
    if not speakers:
        return None
    l = re.sub(r"\s+", " ", str(label).strip().lower())
    if l in speakers:
        return speakers[l]
    words = l.split()
    if len(words) < 2:
        return None
    rest = [w for w in words if w not in speakers and w not in LABEL_DROP] or [w for w in words if w not in LABEL_DROP]
    for want in (rest, [w for w in rest if w not in speakers]):
        hits = {v for k, v in speakers.items() if want and all(w in re.split(r"[ _]+", k) for w in want)}
        if len(hits) == 1:
            return hits.pop()
    # her name isn't always among the speakers (the server only lists co-stars): "Past Lavender" - one word of the
    # label names exactly one speaker, the other words name nobody
    found = {}
    for w in rest:
        hits = {v for k, v in speakers.items() if w in re.split(r"[ _]+", k)}
        if len(hits) > 1:
            return None
        if hits:
            found[w] = hits.pop()
    return next(iter(found.values())) if len(set(found.values())) == 1 else None


def bring_labelled(lines, speakers, cast=None):
    """A "Name:" label nobody brought in ("Business Man: I run the whole kitchen" - the writer's [+business_man
    enter] got lost, Tubby Custard 2026-12-01): she read the label aloud and he never appeared. A label of 1-3 words
    that isn't a speaker, a cast member or a spoken list label ("Number 5:", "Myth:") and is a person word or used on
    two or more lines = that person, brought in on their first line."""
    import collections
    try:
        import llm
        spoken, not_sp = llm.SPOKEN_LABEL, llm.NOT_SPEAKERS
    except Exception:
        spoken, not_sp = re.compile(r"(?i)(number|clue|myth|fact|round|step|tip)\b|.*\d"), set()
    # people the script brings on itself count too: "[+past_self appear ghost] Past Lavender: ..." is that ghost
    speakers = {**{w.replace("_", " "): w for x in lines for w in re.findall(r"\+([a-z][a-z0-9_]*)", x.lower())},
                **speakers}
    known = {k.lower() for k in speakers} | {str(k).lower().replace("_", " ") for k in (cast or {})}
    labels, firsts = collections.Counter(), {}
    for i, raw in enumerate(lines):
        head = re.match(r"^\s*(\[[^\]]*\]\s*)?", raw).group(0)
        m = SPEAKER.match(raw[len(head):])
        if not m:
            continue
        l = re.sub(r"\s+", " ", m.group(1).strip().lower())
        if (not l or l in known or l in not_sp or len(l.split()) > 3 or spoken.match(l)
                or label_speaker(l, speakers)):
            continue
        labels[l] += 1
        firsts.setdefault(l, i)
    out = list(lines)
    for l, n in labels.items():
        slug = re.sub(r"[^a-z0-9]+", "_", l).strip("_")[:24]
        if not slug or (n < 2 and cast_kind(slug) != "person"):
            continue
        if any(re.search(rf"\+{re.escape(slug)}\b", x.lower()) for x in lines):
            continue                       # brought in somewhere already (a later line): the speakers pre-scan has it
        i = firsts[l]
        b = re.match(r"^\s*\[([^\]]*)\]\s*", out[i])
        out[i] = (f"[+{slug} enter, {b.group(1)}] " + out[i][b.end():]) if b else f"[+{slug} enter] {out[i].lstrip()}"
    return out


ARRIVES = re.compile(r"\+([a-z][a-z0-9_]*)\s+(?:enter|appear|walk_in|run_in|crash_in)\b[^,\]]*", re.I)


def enter_before_talking(lines):
    """Someone who says a line before the line that brings them on comes on at that first line: the camera filmed the
    empty place they would stand in (Rusty, production 2026-12-15)."""
    out, came, talks = list(lines), {}, {}
    for i, raw in enumerate(lines):
        for m in ARRIVES.finditer(raw):
            came.setdefault(m.group(1).lower(), (i, m.group(0).strip()))
        head = re.match(r"^\s*(\[[^\]]*\]\s*)*", raw).group(0)
        m = SPEAKER.match(raw[len(head):])
        if m:
            talks.setdefault(re.sub(r"[^a-z0-9]+", "_", m.group(1).strip().lower()).strip("_"), i)
    for who, (i, ev) in came.items():
        j = talks.get(who, i)
        if j >= i or re.search(rf"\+{re.escape(who)}\b", " ".join(lines[:j + 1]), re.I):
            continue
        rest = re.sub(r"\[\s*\]\s*", "", re.sub(rf"{re.escape(ev)}\s*,?\s*", "", out[i], count=1))
        out[i] = re.sub(r",\s*\]", "]", rest)
        out[j] = re.sub(r"^\s*\[", f"[{ev}, ", out[j]) if re.match(r"^\s*\[", out[j]) else f"[{ev}] {out[j].lstrip()}"
    return out


def fix_labels(lines, speakers):
    """Rewrite a label that label_speaker understands but isn't a speaker's own name ("Past Lavender:") to that
    speaker's name, so beat cutting and the director both see it (it was cut into "Past" / "Lavender: ...")."""
    out = []
    for raw in lines:
        head = re.match(r"^\s*(\[[^\]]*\]\s*)?", raw).group(0)
        m = SPEAKER.match(raw[len(head):])
        if m and m.group(1).strip().lower() not in speakers:
            who = label_speaker(m.group(1), speakers)
            if who:
                raw = head + who.replace("_", " ") + ": " + raw[len(head) + m.end():]
        out.append(raw)
    return out


def expand_beats_grouped(lines, n, speakers=None):
    """Split long lines into beats of about n words: each beat becomes its own shot, so the camera cuts about
    every two or three seconds (like the reference videos). Bracket directions stay with the first beat; a
    speaker prefix ("Ethan: ...") is repeated on every beat. n <= 1 keeps the lines as they are."""
    if not n or n < 2:
        return [(l, None) for l in lines]
    out, gid = [], 0
    for raw in lines:
        s = raw.strip()
        dirs = ""
        dm = re.match(r"^\[[^\]]*\]\s*", s)            # "[closeup] Ethan: ..." - directions come first
        if dm:
            dirs, s = dm.group(0), s[dm.end():]
        pre = ""
        m = SPEAKER.match(s)
        if m and speakers and m.group(1).strip().lower() in speakers:
            pre, s = s[:m.end()], s[m.end():]
        words = s.split()
        if len(words) <= n:
            out.append((raw, None))
            continue
        gid += 1
        chunks, cur = [], []
        for w in words:                       # cut at punctuation once a beat has two words, or at n words
            cur.append(w)
            if len(cur) >= n or (len(cur) >= 2 and re.search(r"[.!?,;:]$", w)):
                chunks.append(cur)
                cur = []
        if cur:
            chunks.append(cur)
        for i, c in enumerate(chunks):
            out.append(((dirs if i == 0 else "") + pre + " ".join(c), gid))
    return out
ARRIVAL_CAMS = ("wide", "medium", "high", "low")   # blender_build frames her + an arrival together only for these
