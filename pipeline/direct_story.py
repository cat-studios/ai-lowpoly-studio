"""Auto-director, part 3: the passes over the finished shot list. Story weather, poses, fire, mood, held things,
showing the topic, gestures, eye contact, face close-ups, hugs, walk and talk, emotes, reactions, conversations,
section headers."""
import re

import catalog
import llm_lines as LL
import visual_plan
from direct_lines import (  # noqa: F401
    GROUP_WORDS, LIE_ON_WORDS, NEGATION, VERB_FORMS, _says, cast_kind)
from direct_places import (  # noqa: F401
    ABSTRACT_THINGS, BODY_PARTS, _indoor)


LOW_POSES = {"lie_down", "kneel", "kneel_place"}


# a whole day in one video: the light goes day -> sunset -> night over the lines
# (not "all day" / "one day" / "my day": "I walked all day" turned a sky set orange, then night - 2026-11-27)
DAY_ARC = re.compile(r"\b(day in the life|from morning|morning (?:till|to|until) night|(?:24|twenty-four) hours in|"
                     r"sunrise to sunset|dawn (?:till|to|until) dusk|morning to night|day to night)\b", re.I)
FESTIVE_FX = {"confetti", "hearts", "sparkles", "music_notes", "candy", "coins", "stars"}


def story_weather(shots, text, set_name):
    """Weather and time that follow the story, when the script didn't set them itself:
    - a sad line loses party confetti a word gave it
    (no more automatic rain on sad lines or confetti on celebrations - 2026-12-11: confetti in "a person vanished
    without a trace" and rain on an egg farm read as random; weather comes from the script's own words)
    - a whole day in one video ("a day in the life", "from morning to night"): the light goes day -> sunset ->
      night over the lines (only when no shot sets a light)."""
    groups = {}
    for k, s in enumerate(shots):
        groups.setdefault(s.get("beat_group", f"s{k}"), []).append(k)
    for idx in groups.values():
        line = [shots[k] for k in idx]
        sad = any(s.get("expression") == "sad" for s in line)
        if sad:            # "Nobody came to my party": the word "party" gave a sad line confetti
            for s in line:
                if s.get("particles") and set(s["particles"]) <= FESTIVE_FX:
                    s.pop("particles")
    if DAY_ARC.search(text or "") and not any(s.get("light") for s in shots):
        order = list(groups.values())
        n = len(order)
        if n >= 3:
            for j, idx in enumerate(order):
                light = "day" if j < n * 0.45 else "sunset" if j < n * 0.8 else "night"
                prev = shots[order[j - 1][0]].get("_arc") if j else "day"
                shots[idx[0]]["_arc"] = light
                if light != prev:
                    shots[idx[0]]["light"] = light
            for s in shots:
                s.pop("_arc", None)


def low_poses(shots):
    """Lying down / kneeling: a close camera aimed at standing head height loses her - medium instead, and a lie
    down on a line that names a bed / sofa lies ON it (Blender finds the set's nearest one)."""
    # a pose holds for the whole script line: she lay down on its first beat and stood straight up at the next cut
    # ("finally slept." celebrated with confetti in the middle of lying down; "I knelt" turned sad and stood up)
    for k, s in enumerate(shots):
        g = s.get("beat_group")
        if s.get("action") in LOW_POSES and g is not None and (k == 0 or shots[k - 1].get("beat_group") != g
                                                               or shots[k - 1].get("action") not in LOW_POSES):
            line = [t for t in shots[k:] if t.get("beat_group") == g]
            on = s.get("on") or next((m.group(1).lower() for t in line for m in [LIE_ON_WORDS.search(t.get("line") or "")]
                                      if m), None) if s["action"] == "lie_down" else None
            if on:
                s["on"] = on
            hold = "kneel" if s["action"] == "kneel_place" else s["action"]
            for t in line[1:]:
                if t.get("cutaway") or t.get("action") in catalog.MOVE_ANIMS:
                    break
                t["action"] = hold
                if on:
                    t["on"] = on
                if t.get("particles") and set(t["particles"]) <= FESTIVE_FX:
                    t.pop("particles")
    for s in shots:
        if s.get("action") not in LOW_POSES:
            continue
        if s.get("camera") in CLOSE_CAMS and s.get("camera") != "selfie":
            s["camera"] = "medium"
        if s.get("on") and s.get("camera") in ("low", "back", "tiny", "silhouette"):
            # on a bed a floor-level camera sees the bed's side and not her (zz_test_fire_ghost shot 16)
            s["camera"] = "high" if s.get("camera") == "low" else "medium"
        if s.get("move") == "follow":
            s["move"] = "static"
        if s["action"] == "lie_down" and "on" not in s:
            on = LIE_ON_WORDS.search(s.get("line") or "")
            if on:
                s["on"] = on.group(1).lower()
# "the house is on fire", "my toast caught fire", "the burning car", "the tree burst into flames" -> what burns
FIRE_PHRASE = re.compile(r"\b(?:(on fire|in flames|ablaze|caught fire|catch(?:es|ing)? fire|burst(?:s|ing)? into flames|"
                         r"burning (?:up|down)|went up in flames)\b|(?:a|the|my|our|your|her|his) burning ([a-z]+))", re.I)
FIRE_NOT = {"it", "this", "that", "everything", "something", "world", "heart", "soul", "i", "we", "you", "she", "he",
            "they", "mouth", "tongue", "desire", "passion", "question", "here", "there", "calories", "fat", "sensation",
            "feeling", "smell", "hatred", "rage", "need", "issue", "ambition", "curiosity", "sun", "heat", "man"}
FIRE_HERE = re.compile(r"(?:(?:^|[.!?\u2026])\W*fire!|\bthere(?:'s| is) a (?:\w+ )?fire\b|\b(?:on fire|in flames|ablaze|burst into flames))",
                       re.I)      # "Fire!", "there's a fire", not "a stove, and a fire!"

# Figures of speech are nothing to show (code check 2026-12-17: "my brain is literally on fire" burned for 42 shots,
# "oxytocin floods in" was a tsunami). Unsure = nothing.
FIGURE_SUBJECTS = FIRE_NOT - {"it", "this", "that", "everything", "something", "world", "here", "there", "sun"} | set("""
me him us them who everyone everybody someone nobody people half body brain brains head heads mind minds hair face skin
ear ears cheek cheeks eye eyes nose throat lungs stomach tummy belly gut guts blood bones nerves neurons muscles legs feet
foot hands fingers metabolism career love life relationship inbox phone dms notifications chat comments timeline feed internet
twitter tiktok sales popularity song beat track game outfit fit vibe mood party crowd team show emotions feelings memories
anxiety panic flavour flavor taste oxytocin dopamine serotonin cortisol adrenaline hormones video post""".split())
HELPERS = set("""is are was were am be been being has have had just so still now all already also too even then suddenly
finally really kind sort of like start starts started begin begins began to come comes came coming up straight right""".split())
BESIDE = set("under behind around near beside above below over inside with".split())    # "the ground under me": the ground
PRONOUNS = set("me you him her us them it".split())
NOT_REALLY = re.compile(r"\b(?:(?:feel|feels|felt|feeling|sound|sounds|sounded|as) (?:like|if|though)\b[^.!?]*|(?:almost|nearly|basically|"
                        r"practically|metaphorically|figuratively|not|never|\w+n't) (?:\w+ )?|"
                        r"\b(?:like|as) (?:an?|the|my|your|some) (?:[\w-]+ ){0,2}|"
                        r"\b(?:size|drama|force|power|energy|feeling|sound|strength) of an? (?:[\w-]+ ){0,2}|"
                        r"\b(?:i'm|you're|we're|he's|she's|they're|(?:i am|you are|we are|he is|she is|they are)) (?:\w+ )?(?:an?|the) "
                        r"(?:[\w-]+ ){0,2}|[\w-]+-shaped )$", re.I)


def _figure(before, after=""):
    """Is what comes between these words only a figure of speech ("you're a human-shaped meteor"), or part of a name
    ("Quake-Damp-O-Matic", "earthquake-proof")?"""
    return bool(NOT_REALLY.search(before) or before.endswith("-") or re.match(r"-\w|\s+of\b", after))   # "a tsunami of spam"


def _subject(before):
    """Who or what does it: the last word before the verb, past "is literally" ("" = nobody named)."""
    words = re.findall(r"[a-z][a-z-]*", re.split(r"[.!?,;:\u2026]", re.sub(r"'(?:s|re|m|ve|d|ll)\b", "", before.lower()))[-1])
    while words and (words[-1] in HELPERS or words[-1].endswith("ly") and len(words[-1]) > 6 and words[-1] != "butterfly"
                     or len(words) > 2 and words[-2] in BESIDE and words[-1] in PRONOUNS):
        del words[-1 if words[-1] not in PRONOUNS else -2:]
    return words[-1] if words else ""


def fire_of(text):
    """What a line sets burning by its words: a thing's name, "here", or None ("you're fired" isn't a fire)."""
    text = str(text or "").replace("\u2019", "'")
    figure = False
    for m in FIRE_PHRASE.finditer(text):
        w = (m.group(2) or _subject(text[:m.start()])).lower()
        if w in FIRE_NOT or w in FIGURE_SUBJECTS or NOT_REALLY.search(text[:m.start()]):
            figure = True                 # "my heart is on fire": a feeling, not flames
        elif w:
            # "the windows are on fire" -> window (the set's props are named in the singular)
            return w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith(("ss", "us", "is")) else w
    return "here" if not figure and FIRE_HERE.search(text) else None


def fire_pass(shots, cast=None):
    """Embers rise wherever something burns (on top of any particles the shot already has). The beat a thing of the cast catches
    fire in shows it, near, the next one her: "Oh no!" was on her face and the burning cake came 2.5 s later (2027-01-01). Not the hook."""
    seen = set()
    for k, s in enumerate(shots):
        new, seen = set(s.get("fire") or []) - seen, set(s.get("fire") or [])
        if any((cast or {}).get(w, {}).get("type") == "thing" for n in new for w in (n, n.split("_")[-1])) and k and not (s.get("beat_group") is not None and s.get("beat_group") == shots[0].get("beat_group")) and not _special_cam(s) \
                and len(str(s.get("line") or "").split()) <= 6:
            s["camera"], s["move"], s["_set_cam"], s["see_fire"] = "wide", "static", True, "wide"     # (blender_fire.close_up)
        if s.get("fire") and not s.get("cutaway") and "embers" not in (s.get("particles") or []):
            s["particles"] = list(s.get("particles") or []) + ["embers"]


CALM_MOVES = {"shake": "static", "orbit": "push_in"}     # a calm video never shakes; orbits read as busy


NO_WAVE = {"r_moon"}
NO_RAIN = {"r_moon", "r_campsite"}         # a kind's rain (Deep theory): none on the moon, nor on a burning campfire


def set_mood(shots, set_name, weather=None, light=None, line_voice=None, loop_end=False, calm=False):
    """A template's mood over the whole video (after the director's own choices; the script's brackets win):
    weather = particles on every shot without any (blender_fx drops weather indoors at render);
    light = the opening's light when the first shot sets none; line_voice = a shot voice on every spoken shot
    (a calm, slower voice); calm = no shaky / orbiting cameras and no hops; loop_end = the last script line goes
    back to the opening's place, light, weather and framing, so the replay starts where it ended."""
    if not shots:
        return
    if light and not shots[0].get("light"):
        shots[0]["light"] = light
    for s in shots:
        if weather and "particles" not in s and not s.get("cutaway") and (s.get("set") or set_name) not in NO_RAIN:
            s["particles"] = list(weather)
        if line_voice and s.get("line") and not s.get("voice"):
            s["voice"] = dict(line_voice)
        if calm:
            if s.get("move") in CALM_MOVES:
                s["move"] = CALM_MOVES[s["move"]]
            if s.get("action") in ("jump", "celebrate", "dance", "spin", "clap"):
                s["action"] = "idle"
    if not loop_end or len(shots) < 3:
        return
    first = shots[0]
    g = shots[-1].get("beat_group")
    last = [s for s in shots if g is not None and s.get("beat_group") == g] or [shots[-1]]
    if last[0] is first:
        return
    first_set = first.get("set", set_name)
    lit = next((s.get("light") for s in reversed(shots[: shots.index(last[0])]) if s.get("light")), None)
    for k, s in enumerate(last):
        if s.get("cutaway") or s.get("show"):
            continue
        if any(x.get("set", set_name) != first_set for x in shots):
            s["set"] = first_set               # back where it began
        if k == len(last) - 1:                 # the very last frame matches the very first
            s["camera"], s["move"] = first.get("camera", "medium"), "static"
        if s.get("action") in catalog.MOVE_ANIMS:
            s["action"] = "idle"
            s.pop("to", None)
        if "particles" in first:
            s["particles"] = list(first["particles"])
    want = first.get("light")
    if want and lit and lit != want:
        last[0]["light"] = want


# small things she can pick up and show while she talks about them ("look at this cup", "my favourite book")
HOLDABLE = set("""cup mug glass bottle book notebook phone letter card map key keys pencil pen crayon brush wand umbrella
flower rose apple banana cookie cupcake donut sandwich candy lollipop sweet icecream cone plush plushie teddy toy
ball balloon remote camera ticket coin gem crystal shell leaf feather egg potion jar box gift present spoon fork
fish magnifier compass torch flashlight lantern clock watch hat sock shoe""".split())
HOLD_CUES = {"this", "my", "holding", "hold", "grab", "grabbed", "picked", "brought", "here's", "heres", "look"}
BIG_WORDS = {"giant", "huge", "big", "massive", "enormous", "gigantic", "colossal", "entire", "whole", "large",
             "tall", "towering", "mega", "jumbo"}
MAX_HOLDS = 3
# packages with a printed label (2026-12-03, from a cinematic duo Reel: she finds a snack bag labelled "NUT" and holds
# it up to the camera): "a bag of nuts", "[hold: jar of pickles]" -> a built package (run_episode.package_def) with
# the contents written on it
PACKAGES = {"bag": "bag", "bags": "bag", "box": "box", "boxes": "box", "can": "can", "cans": "can", "tin": "can",
            "jar": "jar", "jars": "jar", "bottle": "bottle", "bottles": "bottle", "packet": "bag", "pack": "box",
            "carton": "box", "pouch": "bag", "tube": "bottle", "packets": "bag"}
LABEL_SKIP = {"the", "a", "an", "some", "my", "your", "our", "their", "this", "that", "of", "fresh", "old", "free"}


PACKAGE_END = {",", ".", ";", ":", "!", "?", "with", "and", "that", "which", "for", "to", "in", "on", "from", "but"}


def package_of(text):
    """("nuts_bag", "NUTS") for "bag of nuts" / "nuts bag" / "a can of 'soup'"; None when it isn't a package."""
    ws = [w for w in re.findall(r"[a-z0-9']+|[,.;:!?]", str(text).lower()) if w]
    for j, w in enumerate(ws):
        if w not in PACKAGES:
            continue
        kind = PACKAGES[w]
        after = []
        for x in ws[j + 2:] if j + 1 < len(ws) and ws[j + 1] == "of" else ():
            if x in PACKAGE_END:                # "a bag of sugar, with a very serious label" was "SUGAR WITH"
                break
            if x.strip("'") not in LABEL_SKIP:
                after.append(x.strip("'"))
        if j + 1 < len(ws) and ws[j + 1] == "of" and after:          # "bag of nuts"
            what = after[:2] if len(after) > 1 and len(after[0]) + len(after[1]) < 11 else after[:1]
        else:                                                         # "nuts bag", "[hold: NUT bag]"
            k = max([i for i in range(j) if not ws[i][0].isalnum()], default=-1)    # this sentence only
            what = [x.strip("'") for x in ws[k + 1:j] if x.strip("'") not in LABEL_SKIP][-2:]
            if not what or (j + 1 < len(ws) and ws[j + 1] == "of"):
                return None
        if kind == "can" and w == "can" and not (j + 1 < len(ws) and ws[j + 1] == "of") and len(ws) > j + 1:
            return None                                               # "I can see it": a verb
        label = " ".join(what).upper()[:12]
        return f"{'_'.join(what)}_{kind}"[:24], label
    return None


# things with writing on them she holds up ("[hold: paper "ETIQUETTE"]", "[show: permit "EIFFEL TOWER TEST"]")
SHEETS = set("""paper papers letter note notes permit document documents certificate contract scroll map newspaper
menu poster ticket tickets card receipt license licence passport diploma invitation page flyer leaflet form petition
list recipe memo report degree warrant bill invoice cheque check coupon voucher postcard photo photograph sign
placard badge id""".split())
BOOKS = {"book", "books", "diary", "journal", "notebook", "manual", "guidebook", "textbook", "novel", "album", "bible",
         "dictionary", "atlas", "cookbook", "magazine", "comic"}


def package_kind(thing):
    """The shape of a labelled thing's cast name: a package ("nuts_bag" -> "bag"), a sheet of paper ("permit"), a
    book ("diary"); any other thing with writing is a sheet (a card held up)."""
    last = str(thing).rsplit("_", 1)[-1]
    if last in PACKAGES:
        return PACKAGES[last]
    if last in BOOKS:
        return "book"
    return "sheet"


def labelled(asked):
    """(cast name, label) for a hold/show with quoted writing ("paper "ETIQUETTE"" -> ("paper", "ETIQUETTE"),
    "bag of "NUTS"" -> ("nuts_bag"... with the quoted label)), or None when nothing is quoted."""
    q = re.search(r"[\"“”]\s*([^\"“”]+?)\s*[\"“”]", str(asked or ""))
    if not q:
        return None
    label = re.sub(r"\s+", " ", q.group(1)).upper()[:28]
    rest = (asked[:q.start()] + " " + asked[q.end():]).strip()
    pk = package_of(rest) if rest else None
    if pk:
        return pk[0], label
    ws = [w for w in re.findall(r"[a-z0-9]+", rest.lower()) if w not in LABEL_SKIP and w not in ("with", "saying", "says")]
    noun = next((w for w in ws[::-1] if w in SHEETS or w in BOOKS or w in PACKAGES), None)
    if not noun and ws:      # writing only on papers, books, packages: a phone / suitcase / plane saying "PACKED"
        return re.sub(r"[^a-z0-9_]+", "", ws[-1])[:24], None    # was a cardboard sign over her face (2026-12-11)
    return re.sub(r"[^a-z0-9_]+", "", noun or "paper")[:24] or "paper", label


# ------------------------------------------------------------------ the magnifying glass (2026-12-05)
# From a cosy life-sim Reel: a magnifier held up shows the germs on a sleeping cat. "[magnify: germs]" or a line of
# hers about tiny things (germs, cells, atoms, dust mites...) -> she holds up a magnifying glass whose lens shows them
# (stock prop magnifying_glass, variants = what the lens shows), filmed closeup + push_in; put away at the next line.
LENSES = ("germs", "cells", "atoms", "bugs", "crystals")
LENS_FOR = {"germs": "germs", "germ": "germs", "bacteria": "germs", "bacterium": "germs", "virus": "germs",
            "viruses": "germs", "microbes": "germs", "microbe": "germs", "cells": "cells", "cell": "cells",
            "blood": "cells", "atoms": "atoms", "atom": "atoms", "molecules": "atoms", "molecule": "atoms",
            "mites": "bugs", "mite": "bugs", "lice": "bugs", "fleas": "bugs", "flea": "bugs", "bugs": "bugs",
            "crystals": "crystals", "crystal": "crystals", "snowflake": "crystals", "snowflakes": "crystals",
            "salt": "crystals", "sugar": "crystals"}
SURE_LENS = {"germs", "germ", "bacteria", "bacterium", "virus", "viruses", "microbes", "microbe", "atoms", "atom",
             "molecules", "molecule", "mites", "mite", "lice", "fleas", "flea"}
LENS_CUES = set("tiny microscopic invisible little zoom closer magnified covered crawling full".split())
MAX_MAGNIFY = 2
NOT_CELL = re.compile(r"\b(?:cell ?phones?|prison cells?|solar cells?|cell towers?|blood (?:type|moon|orange))\b")


def lens_of(text):
    """What a magnifier would show for this line ("your bed is full of germs" -> germs), else None. Cells / sugar /
    salt / blood / bugs / crystals only with a tiny-things cue - "a sugar rush" isn't a look through a lens."""
    t = NOT_CELL.sub(" ", text.lower())
    ws = re.findall(r"[a-z]+", t)
    for j, w in enumerate(ws):
        v = LENS_FOR.get(w)
        if not v:
            continue
        if w in SURE_LENS or LENS_CUES & set(ws[max(0, j - 5):j + 3]) or "up close" in t:
            return v
    return None


def magnifiers(shots, cast, text_of=lambda s: s.get("line", ""), auto=True):
    """Her lines about tiny things get a magnifying glass held up, its lens showing them (MAX_MAGNIFY a video, never
    the hook, another speaker's line, a cutaway / show / held-thing line); "[magnify: x]" always, "[magnify: off]"
    never."""
    groups, order = {}, []
    for k, s in enumerate(shots):
        g = s.get("beat_group", f"s{k}")
        if g not in groups:
            order.append(g)
        groups.setdefault(g, []).append(k)
    made = 0
    for gi, g in enumerate(order):
        idx = groups[g]
        asked = next((shots[k]["magnify"] for k in idx if shots[k].get("magnify")), None)
        if asked in ("off", "none", "no"):
            continue
        if not asked and (not auto or made >= MAX_MAGNIFY or gi == 0):
            continue
        if any(shots[k].get("speaker") or shots[k].get("cutaway") or shots[k].get("show")
               or shots[k].get("hold_thing") for k in idx):
            continue
        if any(e.get("do") == "hold" for k in idx for e in shots[k].get("events") or []):
            continue
        if asked:
            lens = LENS_FOR.get(asked) or (asked if asked in LENSES else None) or lens_of(asked) or "germs"
        else:
            lens = lens_of(" ".join(text_of(shots[k]) for k in idx))
        if not lens:
            continue
        who = f"{lens}_magnifier"        # the last word is the thing (magnifier_germs matched the germ prop)
        cast[who] = {"type": "thing", "looks": f"a magnifying glass, its lens showing {lens}", "held": True,
                     "magnifier": lens}
        shots[idx[0]].setdefault("events", []).append({"who": who, "do": "hold"})
        for j, k in enumerate(idx):           # (medium: the lens too small) - the first beat pushes in, the others
            if shots[k].get("_set_cam"):      # keep a close camera of their own (a template's tilted / floor angles)
                continue
            if j == 0:
                shots[k]["camera"], shots[k]["move"] = "closeup", "push_in"
            elif shots[k].get("camera") not in CLOSE_CAMS:
                shots[k]["camera"], shots[k]["move"] = "closeup", "static"
            if shots[k].get("action") in ("point", "walk_to", "run_to", "sneak_to"):
                shots[k]["action"] = "idle"
                for key in ("at", "to"):
                    shots[k].pop(key, None)
        if gi + 1 < len(order):
            shots[groups[order[gi + 1]][0]].setdefault("events", []).append({"who": who, "do": "vanish"})
        made += 1
    for s in shots:
        s.pop("magnify", None)


# ------------------------------------------------------------------ silly hats (2026-12-05)
# "[hat: propeller]" puts a hat on her (blender_hats) from that line on, "[hat: off]" takes it off.
HAT_WORDS = {"propeller": "propeller", "beanie": "propeller", "propeller_beanie": "propeller", "silly": "propeller",
             "party": "party", "party_hat": "party", "birthday": "party", "cone": "party",
             "crown": "crown", "king": "crown", "queen": "crown", "princess": "crown", "tiara": "crown",
             "top": "top", "top_hat": "top", "tophat": "top", "fancy": "top", "gentleman": "top", "magician": "top",
             "cowboy": "cowboy", "western": "cowboy", "stetson": "cowboy",
             "wizard": "wizard", "witch": "wizard", "magic": "wizard", "sorcerer": "wizard",
             "chef": "chef", "cook": "chef", "baker": "chef", "toque": "chef",
             "bow": "bow", "ribbon": "bow"}


def hat_kind(word):
    """"propeller beanie" -> propeller, "a tiny crown" -> crown, "off" -> "", anything else -> None."""
    w = re.sub(r"[^a-z_ ]+", "", str(word or "").lower()).strip()
    if w in ("off", "none", "no", "remove", "away"):
        return ""
    if w.replace(" ", "_") in HAT_WORDS:
        return HAT_WORDS[w.replace(" ", "_")]
    return next((HAT_WORDS[x] for x in w.split()[::-1] if x in HAT_WORDS), None)


def hats(shots):
    """Carry each asked hat on to the following shots until another hat or "off"."""
    cur = None
    for s in shots:
        if "hat" in s:
            k = hat_kind(s.pop("hat"))
            if k is not None:
                cur = k or None
        if cur:
            s["hat"] = cur


def visual_plan_vague(name):
    import visual_plan
    return visual_plan.is_junk(name)


# ------------------------------------------------------------------ how many things a video summons
# The user (2026-12-06, after a day of auto-made videos): "too many models being summoned that don't exactly fit".
# The visual plan, show_topic and held things each brought their own - 4 to 8 a video, a new one on nearly every line,
# many named after what happens to them ("snowflake melts", "snowflake flickers off", "counter reads 6", "tiny"),
# each one a Made 3D model or a loose imported match. limit_things (in direct, before place_objects) keeps the first
# MAX_VIDEO_THINGS real things; a name that says nothing is dropped, and the same thing again under another name
# ("snowflakes", "nose snowflake") is the one already made.
MAX_CUTAWAYS = 5          # different cutaway subjects a video (a Top 5 needs five)
MAX_VIDEO_THINGS = 3       # was 4 (the user, 2026-12-07: "props spawn too much")
KEEP_THINGS = ("vice", "magnifier", "place_sign", "label", "explainer", "actor", "gadget")


def named_in(name, said):
    """True when the spoken words name the thing: its head word ("game console" -> console), plurals and -ing forms
    too (a 5-letter stem)."""
    import propwords
    h = propwords.head(str(name).replace("_", " "))
    if not h:
        return True
    n = min(len(h), 5)
    return any(w[:n] == h[:n] and len(w) <= len(h) + 3 for w in re.findall(r"[a-z]+", str(said).lower()))


def limit_things(shots, cast, title="", cap=MAX_VIDEO_THINGS, log=None):
    """Drop junk-named, repeated and extra things brought on beside her / into her hand (see above). Things the
    script itself names with a verb of its own (+van crash_in), people, signs, drinks and labelled packages stay."""
    import visual_plan
    if not isinstance(cast, dict):
        return []
    first = {}
    for i, s in enumerate(shots):
        for e in s.get("events") or []:
            who = e.get("who")
            info = cast.get(who)
            if who in first or not isinstance(info, dict) or info.get("type") == "person":
                continue
            if any(info.get(k) for k in KEEP_THINGS) or info.get("style") or "balloon" in str(who):
                continue                                 # (balloons hold her up while she floats)
            if info.get("demo") or info.get("held") or (e.get("do") == "appear" and e.get("kind") == "thing") \
                    or e.get("do") == "hold":
                first[who] = i
    seen = []                                       # cutaways: MAX_CUTAWAYS different things a video ("What 5 open
    for s in shots:                                 # source tools" cut to 8, 2026-12-10)
        c = s.get("cutaway")
        if c and str(c).lower() not in seen:
            if len(seen) >= MAX_CUTAWAYS or visual_plan.wrong_sense(c, title):
                s.pop("cutaway")
                continue
            seen.append(str(c).lower())
        elif c and str(c).lower() not in seen[:MAX_CUTAWAYS]:
            s.pop("cutaway")
    kept, keys, drop = [], {}, []
    import propwords                                # "+git enter": software isn't a thing, whatever its verb
    drop += [(w, "not one solid thing") for w, i in cast.items() if isinstance(i, dict) and i.get("type") == "thing"
             and not any(i.get(k) for k in KEEP_THINGS) and propwords.not_a_thing(w.replace("_", " "))]
    # a thing comes on only when its line (or the next one) names it (the user, 2026-12-11: a game console while she
    # talked about Pikachu - "better having nothing than something")
    groups = [s.get("beat_group", i) for i, s in enumerate(shots)]
    for who, info in cast.items():
        if not isinstance(info, dict) or info.get("type") == "person" or any(info.get(k) for k in KEEP_THINGS) \
                or info.get("style") or info.get("frame") or info.get("pet") or "balloon" in str(who) \
                or any(w == who for w, _ in drop):
            continue
        evs = [(i, e) for i, s in enumerate(shots) for e in s.get("events") or [] if e.get("who") == who]
        if not evs or not (info.get("demo") or any(e.get("kind") == "thing" for _, e in evs)):
            continue                     # the script's own "+lamp enter" / "[hold: x]" is asked for: it stays
        at = evs[0][0]
        nxt = next((g for g in groups[at:] if g != groups[at]), None)
        said = " ".join(s.get("line", "") for s, g in zip(shots, groups) if g in (groups[at], nxt))
        if not named_in(who, said):
            drop.append((who, "its line doesn't name it"))
    for who in sorted(first, key=first.get):
        if any(w == who for w, _ in drop):
            continue
        name = who.replace("_", " ")
        k = visual_plan.key_of(name)
        g = shots[first[who]].get("beat_group")
        said = " ".join(s.get("line", "") for s in shots if g is not None and s.get("beat_group") == g)             or shots[first[who]].get("line", "")
        if visual_plan.is_junk(name, title):
            drop.append((who, "says nothing about what it is"))
        elif not cast[who].get("held") and visual_plan.is_metaphor(said, name):
            drop.append((who, "a comparison in the line ('basically a factory'), not a thing"))
        elif k in keys:
            drop.append((who, f"the same thing as {keys[k]}"))
        elif len(kept) >= cap:
            drop.append((who, f"{cap} things already in this video"))
        else:
            kept.append(who)
            keys[k] = who
    gone = {w for w, _ in drop}
    if not gone:
        return []
    spots = [e.get("to") for s in shots for e in s.get("events") or [] if e.get("who") in gone and e.get("to")]
    for s in shots:
        if s.get("events"):
            s["events"] = [e for e in s["events"] if e.get("who") not in gone]
            if not s["events"]:
                s.pop("events")
        at = s.get("at")
        if (isinstance(at, str) and at in gone) or (isinstance(at, list) and at in spots):
            s.pop("at", None)
            if s.get("action") == "point":
                s["action"] = "idle"
    for w in gone:
        cast.pop(w, None)
    if log:
        for w, why in drop:
            log(f"  [things] {w.replace('_', ' ')}: left out - {why}")
    return drop


# asked for as a toy, or something small that is only called a tower, a mill, a bridge
TOY_RX = re.compile(r"(?i)\b(?:toy|doll'?s?|model|miniature|play|bird|of fish|bug|ant|insect|bee|dog|cat|pet|gingerbread|cuckoo|sand|lego|jenga|blocks?|books?|coins?|cups?|"
                    r"cards?|cardboard|paper|pillow|blanket|food|cake|cupcake|ice cream|puppet|coffee|pepper|computer|server|pc|charging|docking|dental|guitar)\b")
MORE_BUILDINGS = set("""airport apartment asylum bakery bunker cathedral chapel cinema clinic courthouse farm farmhouse greenhouse home igloo inn jail
library lodge manor mausoleum mill monastery mosque motel museum prison pub restaurant shack stadium supermarket theater theatre treehouse villa
warehouse""".split())      # (imported.KIND_WORDS sorts models: not there)


def is_building(who):
    """Is a thing of this name a building ("old_barn"; not "house_key", "doll_house")?"""
    import imported
    import propwords
    big = MORE_BUILDINGS | set(imported.KIND_WORDS["Buildings"].split()) - {"hive", "hutch", "kennel", "coop", "well"}
    head = propwords.head(who)                       # (a toy shop and a pet hospital are real ones)
    return head in big and (head in ("shop", "store", "factory", "hospital", "museum") or not TOY_RX.search(str(who).replace("_", " ")))


def only_full_screen(shots, cast, log=None):
    """A building is full screen (a cutaway: she tells that line as a voice-over) or not there, in any kind of video: a thing
    is at most 0.9 m beside her (DEMO_H) and 3.5 m anywhere, so a house stood in the street like a toy. However it was
    brought on, it gets one cutaway: on the first line from there that names it, not the opening and not a busy shot when
    another will do. A set's own houses aren't cast; "[show: barn]" is a cutaway from the start (autodirect.direct)."""
    import method
    lines = _groups(shots)
    line_of = {k: li for li, idx in enumerate(lines) for k in idx}
    shown = {(s.get("show") or {}).get("who") for s in shots}      # ("[show: toy house]" is still an explainer: a toy)
    for who in [w for w, i in cast.items() if isinstance(i, dict) and i.get("type") == "thing" and is_building(w) and w not in shown
                and not any(i.get(k) for k in KEEP_THINGS if k != "explainer")]:      # (a sign that says HAUNTED HOUSE is a sign)
        name = who.replace("_", " ")
        mine = [(k, e) for k, s in enumerate(shots) for e in s.get("events") or [] if e.get("who") == who]
        if not mine:
            continue
        # (the last thing put on the spot she points at: the next one often stands where this one stood)
        last = lambda k, at: next((e.get("who") for s in shots[k::-1] for e in reversed(s.get("events") or []) if e.get("to") == at), None)      # noqa: E731
        empty = [s for k, s in enumerate(shots) if s.get("action") == "point" and s.get("at")
                 and (s["at"] in (who, name) or last(k, s["at"]) == who)]
        for s in empty:
            s["action"] = "idle"
            s.pop("at")
        for s in shots:
            if s.get("events"):
                s["events"] = [e for e in s["events"] if e.get("who") != who]
                if not s["events"]:
                    s.pop("events")
        cuts = {str(s["cutaway"]).lower() for s in shots if s.get("cutaway")}
        came = next((k for k, e in mine if e.get("do") not in OFF_VERBS), None)
        if came is None or any(named_in(name, c) for c in cuts) or len(cuts) >= MAX_CUTAWAYS:
            continue
        near = [k for k in range(came, len(shots)) if line_of[k] <= line_of[came] + 2 and not shots[k].get("cutaway")
                and (k == came or named_in(name, shots[k].get("line")))]
        busy = lambda s: bool(s.get("events") or s.get("action") in catalog.MOVE_ANIMS or any(s.get(x) for x in method.NOT_ALONE))      # noqa: E731
        k = min(near, default=None, key=lambda k: (not named_in(name, shots[k].get("line")), line_of[k] == 0, k == 0, busy(shots[k]), k))
        if k is None:
            continue
        # (cut_close: this very thing on this very line, whatever the render makes of its name; a "follow" would stay with her)
        shots[k].update(cutaway=name, cut_close=True, move="push_in")
        if log:
            log(f"  [things] {name}: a building, full screen on line {line_of[k] + 1}")


# How long a thing stays (the user, 2026-12-07: "props spawn too much and disappear too quickly"). Production that
# day: a watch held, then "+watch appear" with its put-away on the SAME shot (a one-frame flash); a dog shown on
# line 2, gone on line 3, back on line 5, gone on line 6; a school model gone, held, then appearing and vanishing on
# one shot. settle_things (end of direct, after the passes that add things): an arrival wins over a leave on the same
# shot; a leave followed by the same thing coming back within REGAP_LINES lines is dropped (it just stays); a thing
# brought on (not held) stays at least MIN_STAY_LINES script lines.
MIN_STAY_LINES = 2
REGAP_LINES = 2
ON_VERBS = ("appear", "enter", "crash_in", "hold", "fall", "fly_by")
OFF_VERBS = ("vanish", "exit")


def settle_things(shots, cast):
    """See above. Cast people and cutaway subjects are left alone."""
    if not isinstance(cast, dict):
        return
    order = []
    for k, s in enumerate(shots):
        g = s.get("beat_group", f"s{k}")
        if g not in order:
            order.append(g)
    line_of = [order.index(s.get("beat_group", f"s{k}")) for k, s in enumerate(shots)]
    first_shot = {}
    for k, li in enumerate(line_of):
        first_shot.setdefault(li, k)
    where, cur = [], None
    for sh in shots:
        cur = sh.get("set") or cur
        where.append(cur)

    def thing(who):
        info = cast.get(who)
        return isinstance(info, dict) and info.get("type") != "person" and not any(info.get(k) for k in KEEP_THINGS)

    for s in shots:                                    # 1. on and off on one shot: it stays on
        evs = s.get("events") or []
        on = {e.get("who") for e in evs if e.get("do") in ON_VERBS and not e.get("cutaway")}
        if on & {e.get("who") for e in evs if e.get("do") in OFF_VERBS}:
            s["events"] = [e for e in evs if not (e.get("do") in OFF_VERBS and e.get("who") in on and thing(e.get("who")))]
    whos = {e.get("who") for s in shots for e in s.get("events") or [] if thing(e.get("who"))}
    for who in whos:
        tl = [(k, e) for k, s in enumerate(shots) for e in s.get("events") or []
              if e.get("who") == who and not e.get("cutaway")]
        for (k1, e1), (k2, e2) in zip(tl, tl[1:]):   # 2. gone and back soon: stays
            if e1.get("do") in OFF_VERBS and e2.get("do") in ON_VERBS and line_of[k2] - line_of[k1] <= REGAP_LINES:
                shots[k1]["events"].remove(e1)
                if e2.get("do") != "hold" and e1.get("do") == "vanish":
                    shots[k2]["events"].remove(e2)
        tl = [(k, e) for k, s in enumerate(shots) for e in s.get("events") or []
              if e.get("who") == who and not e.get("cutaway")]
        for (k1, e1), (k2, e2) in zip(tl, tl[1:]):   # 3. a short stay is made longer
            if e1.get("do") != "appear" or not cast[who].get("demo") or e2.get("do") not in OFF_VERBS:
                continue                             # (only the things shown beside her: the script's own come
                                                     # and go as it says)
            if line_of[k2] - line_of[k1] >= MIN_STAY_LINES:
                continue
            want = line_of[k1] + MIN_STAY_LINES
            # never into another place (a house from the pink suburb stood in the poolrooms, 2026-12-09)
            want = next((li for li in range(line_of[k1] + 1, want) if li in first_shot
                         and where[first_shot[li]] != where[k1]), want)
            if want <= line_of[k2]:
                continue
            shots[k2]["events"].remove(e2)
            if want in first_shot:
                to = first_shot[want]
                if not any(x.get("who") == who for x in shots[to].get("events") or []):
                    shots[to].setdefault("events", []).append(e2)
            # (past the last line: it stays to the end)
    for s in shots:
        if "events" in s and not s["events"]:
            s.pop("events")


# Selfie shots: her right hand holds the phone at the lens, so anything "in her hand" sat in front of the lens and
# filled the screen (production "Do you know where earthquakes start?", 2026-12-05: a held "model" was a giant orange
# figure over the first two shots). The fisheye is just as close; from the POV camera a mug or her cat reads well.
NO_HOLD_CAMS = {"selfie", "fisheye"}


def no_close_holds(shots, cast):
    """No held things on selfie / fisheye shots: those holds (and their put-aways) go, and a cast thing left
    with nothing to do goes too."""
    dropped = set()
    for s in shots:
        if s.get("camera") in NO_HOLD_CAMS and s.get("events"):
            for e in s["events"]:
                if e.get("do") == "hold":
                    dropped.add(e.get("who"))
    if not dropped:
        return
    for s in shots:
        if s.get("events"):
            s["events"] = [e for e in s["events"] if not (e.get("who") in dropped and (
                e.get("do") in ("hold", "vanish") or s.get("camera") in NO_HOLD_CAMS))]
    for w in dropped:
        if not any(e.get("who") == w for s in shots for e in s.get("events") or []):
            cast.pop(w, None)


HOLD_CLOSE = ("closeup", "dramatic", "macro")   # head shots: a thing held at her chest is below the frame


def frame_holds(shots, cast):
    """While she holds something, her head shots become waist shots (the feature test 2026-12-09: "Coffee,
    obviously" was a close-up of her face with the mug out of frame). Not a magnifier (its close-up IS the point),
    not a camera the script asked for, not cutaways."""
    holding = set()
    for s in shots:
        for e in s.get("events") or []:
            who = e.get("who")
            if e.get("do") == "hold" and not (cast.get(who) or {}).get("magnifier"):
                holding.add(who)
            elif who in holding:
                holding.discard(who)
        if holding and s.get("camera") in HOLD_CLOSE and not s.get("_set_cam") and not s.get("cutaway"):
            s["camera"] = "waist"
            if s.get("move") == "orbit":
                s["move"] = "static"


# A meter is a big moment, not every line: production "Do you know where earthquakes start?" (2026-12-05) changed
# its MYSTERY meter on 5 of 6 lines (9, 6, 3, 1, 0) - it didn't mean anything. At most this many readings of one meter
# a video: the first, the last and the one in the middle.
MAX_METER_STEPS = 3


def limit_meters(shots):
    readings = {}
    for k, s in enumerate(shots):
        for h in s.get("hud") or []:
            if isinstance(h, dict) and h.get("kind") == "meter" and h.get("value") is not None:
                readings.setdefault(str(h.get("name", "")).lower(), []).append(k)
    for name, ks in readings.items():
        ks = sorted(set(ks))
        if len(ks) <= MAX_METER_STEPS:
            continue
        val = {k: next(h["value"] for h in shots[k]["hud"] if isinstance(h, dict) and h.get("kind") == "meter"
                       and str(h.get("name", "")).lower() == name) for k in ks}
        mid, off = ks[len(ks) // 2], lambda k: abs(val[k] - val[ks[0]])  # noqa: E731
        far = max(ks, key=off)
        if off(far) >= LL.BAR_SEEN > max(off(mid), off(ks[-1])):       # 90 20 90 20 90: the three would all say 90
            mid = far
        keep = {ks[0], mid, ks[-1]}
        for k in ks:
            if k in keep:
                continue
            shots[k]["hud"] = [h for h in shots[k]["hud"] if not (isinstance(h, dict) and h.get("kind") == "meter"
                                                                  and str(h.get("name", "")).lower() == name)]
            if not shots[k]["hud"]:
                shots[k].pop("hud")


def held_things(shots, cast, text_of=lambda s: s.get("line", ""), auto=True):
    """She picks up the small thing a line is about ("look at this cup") and holds it out for that line; it's put
    away (vanishes) at the next line. At most MAX_HOLDS per video, never on a cutaway line, never a thing the script
    already brings in itself. auto=False (Story mode): only what the script asked for with "[hold: x]"."""
    groups, order = {}, []
    for k, s in enumerate(shots):
        g = s.get("beat_group", f"s{k}")
        if g not in groups:
            order.append(g)
        groups.setdefault(g, []).append(k)
    made = 0
    for gi, g in enumerate(order):
        idx = groups[g]
        if (made >= MAX_HOLDS and not any(shots[k].get("hold_thing") for k in idx)) \
                or any(shots[k].get("cutaway") or shots[k].get("show") for k in idx):
            continue
        if any(shots[k].get("speaker") for k in idx):
            continue                                     # someone else's line: it's their cup, not hers
        if any(e.get("do") == "hold" for k in idx for e in shots[k].get("events") or []):
            continue                                     # already holding something (a drink: vices)
        asked = next((shots[k].get("hold_thing") for k in idx if shots[k].get("hold_thing")), None)
        if not asked and not auto:
            continue
        words = re.findall(r"[a-z']+", " ".join(text_of(shots[k]) for k in idx).lower())
        thing, label = None, None
        if asked:                                        # "[hold: bag of nuts]" - the script asked for it
            import visual_plan                           # whole words, describing words out ("milk can with cloud
            thing, label = labelled(asked) or package_of(asked) or (     # shap" was cut mid-word, 2026-12-05)
                visual_plan.thing_name(asked) or re.sub(r"[^a-z0-9_]+", "", asked.lower().replace(" ", "_"))[:24], None)
        for j, w in enumerate(words if not thing else []):   # a holdable noun with "this/my/holding..." before it
            pk = package_of(" ".join(words[j:j + 4])) if w in PACKAGES else None
            if pk and not BIG_WORDS & set(words[max(0, j - 2):j]):
                thing, label = pk                        # "a bag of nuts": a labelled package, held up
                break
            noun = w if w in HOLDABLE else w[:-1] if w.endswith("s") and w[:-1] in HOLDABLE else None
            if noun and BIG_WORDS & set(words[max(0, j - 2):j]):
                continue                                 # "bounce on this giant shell": not in her hand
            if noun and HOLD_CUES & set(words[max(0, j - 4):j]):
                thing = noun
                break
        if not thing or (not label and visual_plan_vague(thing)):     # writing on it = a real thing (a permit)
            continue
        if not asked and (thing in cast or any(e.get("who") == thing for s in shots for e in s.get("events") or [])):
            continue
        cast[thing] = {"type": "thing", "looks": f"a small hand-held {thing.replace('_', ' ')}", "held": True}
        if label:
            cast[thing]["label"] = label
            kind = package_kind(thing)
            cast[thing]["looks"] = (f"a {thing.replace('_', ' ')} with '{label}' written on it" if kind == "sheet"
                                    else f"a {kind} with '{label}' printed on it")
            for k in idx:                                # shown off: knees-up and pushing in, the label in frame
                if not shots[k].get("_set_cam"):         # (a wide shot can't read the words on it)
                    shots[k]["camera"], shots[k]["move"] = "medium", "push_in"
        shots[idx[0]].setdefault("events", []).append({"who": thing, "do": "hold"})
        for k in idx:                                    # she shows it in her hand - no pointing at it with that hand
            if shots[k].get("action") == "point":
                shots[k]["action"] = "idle"
                shots[k].pop("at", None)
        if gi + 1 < len(order):
            shots[groups[order[gi + 1]][0]].setdefault("events", []).append({"who": thing, "do": "vanish"})
        made += 1
    for s in shots:
        s.pop("hold_thing", None)


# ------------------------------------------------------------------ adult videos: smoking and drinks
# The audience is adults (2026-12-03). A line of hers about smoking or a drink puts it in her hand
# (run_episode.VICE_PARTS builds it - never the AI) and smoking lines get smoke puffs rising from it
# (blender_fx "smoke"). Lines in a row about the same thing keep it in her hand.
SMOKE_RX = re.compile(r"\b(cigarettes?|cigs?|ciggies?|ciggy|cigars?|smok(?:e|es|ing|ed)|vap(?:e|es|ing)|"
                      r"light (?:me|one|it) up|lighter|drag of)\b", re.I)
NOT_SMOKING = re.compile(r"\bsmoke (?:alarm|detector|signal|screen|bomb|machine|and mirrors)\b|\bholy smok|"
                         r"\bsmoking hot\b|\bwhere there's smoke\b|\bsmok\w* (?:meat|salmon|ham|brisket)|"
                         # "the pack gets lighter per watt" (a battery video lit a cigarette, 2026-12-10)
                         r"\blighter\s+(?:than|per|and|weight|load|colou?rs?|shades?)\b|"
                         r"\b(?:gets?|getting|got|is|are|was|much|way|even|bit|feels?|slightly|lot|and)\s+lighter\b", re.I)
# "smoke" alone is often not her smoking ("my card is smoking?!" lit a cigarette; "smells like smoke" - 2026-12-12):
# it counts with a cigarette / vape word, or when she's the one smoking
SMOKE_THING = re.compile(r"\b(cig\w*|vap(?:e|es|ing)|cigars?|lighter|drag of|light (?:me|one|it) up)\b", re.I)
HER_SMOKE = re.compile(r"^\W*smok|\b(?:I|I'm|I've|we|let's|let me|wanna|gonna)\s+(?:\w+\s+)?smok|\bsmok\w*\s+(?:a|one|break|weed|"
                       r"pot|joint)\b|\ba smoke\b|\bsmoke break\b", re.I)
DRINK_KINDS = [("beer", r"beers?|pints?|lager|ale"), ("wine", r"(?:red |white )?wine|ros[eé]"),
               ("champagne", r"champagne|prosecco|bubbly"), ("whiskey", r"whiske?y|bourbon|scotch|rum"),
               ("shot", r"tequila|vodka|shots? of|a shot\b|jager\w*"),
               ("cocktail", r"cocktails?|martinis?|margaritas?|mojitos?|drinks?|cheers|sips?|sipping|tipsy|drunk|"
                            r"hangover|bartender|happy hour")]
DRINK_RX = re.compile(r"\b(" + "|".join(rx for _, rx in DRINK_KINDS) + r")", re.I)
NOT_DRINKING = re.compile(r"\bdrink(?:s|ing)? (?:water|milk|juice|tea|coffee)\b|\bdrink up the\b", re.I)
MAX_VICES = 4


def vice_of(text):
    """("cigarette" | "vape" | "cigar" | a DRINK_KINDS name, smokes?) for a line of hers, or (None, False)."""
    if SMOKE_RX.search(text) and not NOT_SMOKING.search(text) and (SMOKE_THING.search(text) or HER_SMOKE.search(text)):
        low = text.lower()
        kind = "vape" if re.search(r"\bvap", low) else "cigar" if "cigar" in low and "cigarette" not in low else "cigarette"
        return kind, kind != "lighter"
    if DRINK_RX.search(text) and not NOT_DRINKING.search(text):
        for kind, rx in DRINK_KINDS:
            if re.search(r"\b(" + rx + ")", text, re.I):
                return kind, False
    return None, False


def vices(shots, cast, text_of=lambda s: s.get("line", "")):
    """Her lines about smoking / drinking: she holds the thing for the line (kept over the next lines while they're
    about the same thing), smoke puffs on smoking lines. Never on someone else's line, a cutaway or a shown object;
    at most MAX_VICES lines a video."""
    groups, order = {}, []
    for k, s in enumerate(shots):
        g = s.get("beat_group", f"s{k}")
        if g not in groups:
            order.append(g)
        groups.setdefault(g, []).append(k)
    made, holding = 0, None
    for gi, g in enumerate(order):
        idx = groups[g]
        line = [shots[k] for k in idx]
        kind, smokes = vice_of(" ".join(text_of(s) for s in line))
        mine = not any(s.get("speaker") or s.get("cutaway") or s.get("show") for s in line)
        if holding and kind != holding:                   # put away what she held on the lines before
            shots[idx[0]].setdefault("events", []).append({"who": holding, "do": "vanish"})
            holding = None
        if not kind or not mine or made >= MAX_VICES:
            continue
        if smokes:
            for s in line:
                p = s.get("particles")
                p = [p] if isinstance(p, str) else list(p or [])
                if "smoke" not in p:
                    s["particles"] = p + ["smoke"]
            line[-1]["puff"] = True                       # she breathes out a big cartoon cloud (blender_puff)
        if holding == kind:
            continue                                      # still in her hand from the line before
        if kind in cast and not cast[kind].get("held"):
            continue                                      # the script brings it in its own way
        cast.setdefault(kind, {"type": "thing", "looks": f"a {kind} in her hand", "held": True, "vice": True})
        shots[idx[0]].setdefault("events", []).append({"who": kind, "do": "hold"})
        for s in line:
            if s.get("action") == "point":                # (the holding hand)
                s["action"] = "idle"
                s.pop("at", None)
        holding, made = kind, made + 1


# ------------------------------------------------------------------ show the topic, gestures, eye contact
# A viewer (2026-12-03, on a Mars video): "demonstrate the topic with objects or movements, and look at the camera".
# Three space videos had 40+ shots each with nothing about the topic on screen, ~60 % of them her standing still
# and a third from the side or above. The AI scene step is asked for 2 cutaways at most and rarely gives any.
SHOW_WORDS = set("""planet planets mars venus jupiter saturn mercury neptune uranus pluto earth moon moons comet comets
asteroid asteroids meteor meteorite rover rovers rocket rockets spaceship telescope satellite satellites crater craters alien aliens
ufo robot robots volcano volcanoes mountain mountains iceberg glacier cave tree trees forest flower flowers cactus
mushroom mushrooms rock rocks crystal crystals diamond gem fossil fossils bone bones dinosaur dinosaurs egg eggs nest
shell seashell pearl coral island lighthouse pyramid pyramids castle tower bridge windmill igloo tent house hut
clock lamp lightbulb bulb battery magnet computer laptop phone television radio camera microscope telescope globe
toilet bathtub fridge oven toaster bed chair sofa piano guitar drum trumpet violin ball kite balloon umbrella
pizza cake cookie cookies apple apples banana bananas bread cheese donut sandwich burger carrot pumpkin strawberry
honey chocolate candy icecream popcorn coffee teapot cup mug bottle jar book books map treasure chest coin coins
sword shield crown wand potion cauldron hat boot shoe sock backpack suitcase key lock door window mirror
virus bacteria germ germs cell atom molecule snowflake snowman sandcastle anchor boat ship submarine plane airplane
helicopter train car truck bus bicycle bike tractor
octopus squid jellyfish shark whale dolphin fish crab lobster starfish turtle frog snake lizard spider bee ant beetle
butterfly snail worm bird owl penguin parrot duck chicken eagle bat cat kitten dog puppy fox wolf bear panda koala
rabbit mouse hamster horse cow pig sheep goat lion tiger elephant giraffe zebra monkey gorilla camel kangaroo sloth
hedgehog squirrel deer moose hippo rhino crocodile goldfish
cable cables wire wires charger plug socket outlet keyboard headphones speaker""".split())
SHOW_STOP = set("""world place thing things stuff part side back front home life time way day night people water air
light body mind head heart face self lot bit kind sort end start top bottom base set pack piece model version low poly
free simple small large big new old one two three left right
single double triple whole only same other last first next real true full empty perfect entire extra main
door doors window windows wall floor bed chair sofa couch table desk lamp shelf counter rug curtain stairs
does goes has was uses makes takes gives sees says gets puts wants needs feels seems means""".split())
# (verbs that look like plurals: "So why does a thought..." brought on a Made 3D doe, 2026-12-12)
# (describing words: an imported model named "Flower Single" made "every single time" bring on a flower;
# furniture is the set's own: "the windows are on fire" / "I lay down on the bed" mean the room's, not a model)
DETS = set("""a an the this that these those my your our their its his her some every each any one two three four five
six seven eight nine ten no another giant tiny huge little big old""".split())
DEMO_EVERY = 2         # at most one line in this many shows its thing (the others are her, talking to you)
MAX_TOPIC = 3          # things on screen per video, the script's own included (was 6 + the script's)
_IMPORTED_WORDS = None      # (the list's file time, words): models sorted while the studio runs count at once


def _imported_words():
    """The last word of every imported model the studio may pick (the thing itself: "Old Wooden Chair" -> chair)."""
    global _IMPORTED_WORDS
    import imported
    stamp = imported.INDEX.stat().st_mtime_ns if imported.INDEX.exists() else 0
    if _IMPORTED_WORDS is None or _IMPORTED_WORDS[0] != stamp:
        out = set()
        try:
            cats = imported.category_map()
            for p in imported.packs():
                for m in p.get("models") or []:
                    if m.get("status") != "ok" or cats.get(m["id"]) in imported.NOT_PICKED:
                        continue
                    w = re.findall(r"[a-z]+", str(m.get("name") or "").lower())
                    if w and len(w[-1]) >= 4:
                        out.add(w[-1])
        except Exception:
            pass
        _IMPORTED_WORDS = (stamp, out - SHOW_STOP)
    return _IMPORTED_WORDS[1]


def _singular(w):
    for end, rep in (("ies", "y"), ("oes", "o"), ("ses", "s"), ("s", "")):
        if w.endswith(end) and len(w) > len(end) + 2:
            return w[:-len(end)] + rep
    return w


RELATIVE = {"that", "which", "who", "it", "they", "this"}


def _animal_words():
    """Animals propgen has a body for (a horse, a platypus...) - showable even with no imported model of them."""
    try:
        import propgen
        return {w for ws in propgen.ANIMAL_FAMILIES.values() for w in ws if " " not in w}
    except Exception:
        return set()


def topic_thing(text, title="", taken=()):
    """The solid thing a line talks about that's worth showing ("the red planet" -> ("red planet", "red_planet")),
    or None. A noun needs a determiner / number before it (with one word between at most), or to be plural, or to be
    in the title - "you rock" is no rock. Things in the title win (they're the topic); a thing shown twice is done."""
    words = re.findall(r"[a-z]+", re.sub(r"\[[^\]]*\]", " ", str(text or "").lower()))
    tw = {x for w in re.findall(r"[a-z]+", str(title or "").lower()) for x in (w, _singular(w))} - SHOW_STOP - DETS
    animals = _animal_words()
    vocab = SHOW_WORDS | HOLDABLE | _imported_words() | animals
    best = None
    for j, w in enumerate(words):
        s = _singular(w) if _singular(w) in vocab else w     # volcanoes -> volcano; mars, venus stay whole
        if len(s) < 3 or s in SHOW_STOP or w in SHOW_STOP or s in BODY_PARTS or s in GROUP_WORDS \
                or s in ABSTRACT_THINGS or not (w in vocab or s in vocab):
            continue
        if cast_kind(s) == "person" or list(taken).count(s) >= 2:
            continue
        nxt = words[j + 1] if j + 1 < len(words) else ""
        if nxt and (nxt in vocab or _singular(nxt) in vocab) and nxt not in SHOW_STOP:
            continue                                  # "mantis shrimp": the last noun is the thing, this one describes it
        prev = words[j - 1] if j else ""
        noun_like = prev in DETS or (j > 1 and words[j - 2] in DETS) or w != s or s in tw or w in tw
        if not noun_like:
            continue
        adj = prev if prev and prev not in DETS and prev not in SHOW_STOP and j > 1 and words[j - 2] in DETS \
            and words[j - 2] not in RELATIVE and len(prev) > 2 and not prev.endswith("ly") \
            and (not prev.endswith("s") or prev.endswith("ous") or prev in vocab) else ""      # "that lays eggs": lays is no adjective
        phrase = f"{adj} {s}".strip()
        score = (2 if s in tw else 0) + (1 if s in SHOW_WORDS else 0) + (1.5 if s in animals else 0)             - list(taken).count(s)                    # an animal is the subject ("the platypus ... lays eggs")
        if best is None or score > best[0]:
            best = (score, phrase, re.sub(r"[^a-z0-9]+", "_", phrase).strip("_")[:24], s)
    return (best[1], best[2], best[3]) if best else None


# "[+anything fling]": a word of the instructions copied instead of the thing's name (12 of 14 party videos until 2027-01-01:
# nothing is called that, so nothing flew)
_CHAOS = {"fling": "fling", "tip_over": "tip_over", **{w: v for w, v in VERB_FORMS.items() if v in ("fling", "tip_over")}}
NAMELESS = re.compile(r"^\+\s*(?:<([^<>]*)>|(?:(?:an?|any|the|some|random)[\s_]+)?(?:anything|anyone|anybody|things?|something|objects?|"
                      r"items?|stuff|whatever))[\s_]+(" + "|".join(_CHAOS) + r")\b", re.I)
THROWABLE = {"chair", "table", "lamp"}      # the set's furniture (SHOW_STOP), but it may fly
# it happens to something in these words ("nobody brought a cake" throws none), or they are only its name ("Candles!")
HAPPENS = re.compile(r"\b(fl(?:ew|y|ies|ying|own|ung)|fling\w*|thr(?:ew|own?|ows|owing)|toss\w*|launch\w*|yeet\w*|hurl\w*|hits?|crash\w*|flip\w*|"
                     r"smash\w*|tip(?:s|ped|ping)|toppl\w+|trip(?:s|ped)|knock\w*|fell|falls|falling|land(?:s|ed)|spill\w*|explod\w*|everywhere|airborne|incoming|"
                     r"took out|next$|there goes?|go(?:es|ing)? (?:down|over))\b")
NOBODY = re.compile(r"\b(?:nobody|no one|never)\b")
WHERE_TO = {"into", "onto", "in", "on", "at", "past", "from", "off", "with", "under", "behind", "like", "as", "of", "over",
            "through", "against", "across"}
NO_NAME = {"name", "thing", "object", "item", "person", "line", "what", "who", "that", "this", "their", "anything", "anyone", "something"}


def thrown_thing(said, taken=(), where=WHERE_TO):
    """The first solid thing that flies or falls in these words ("a rogue cupcake just flew by" -> "cupcake"), or None."""
    import stock_props
    no = (SHOW_STOP - THROWABLE) | DETS | BODY_PARTS | GROUP_WORDS | ABSTRACT_THINGS
    models = _imported_words() | _animal_words()
    for part in re.split(r"[.!?,;:]", said.lower()):
        part = re.sub(r"\b(trip\w*|knock\w*|tip\w*|flip\w*|fell|falls) over\b", r"\1", part.strip())      # no place: what falls
        ws = [re.sub(r"['\u2019]s?$", "", w) for w in re.findall(r"[\w'\u2019-]+", part)]
        if NOBODY.search(part) or not HAPPENS.search(part) and len([w for w in ws if w not in DETS]) > 1:
            continue
        ok = [w.isalpha() and len(w) > 2 and w not in no and _singular(w) not in no and cast_kind(w) != "person" for w in ws]
        one = [fine and (stock_props.match(w) or w in THROWABLE or {w, _singular(w)} & models and (w != _singular(w) or DETS & set(ws[max(0, i - 2):i])))
               for i, (w, fine) in enumerate(zip(ws, ok))]
        for i, w in enumerate(ws):
            last = i + 1 == len(ws)
            both = f"{w} {ws[i + 1]}" if not last and ok[i] and ok[i + 1] else ""
            if both and stock_props.match(both) not in (None, one[i + 1]):
                w = both                        # "cake stand", "chicken wing": its own thing
            elif not one[i] or not last and one[i + 1]:
                continue                        # "flour bin": the last noun is the thing
            name = w.replace(" ", "_")
            if not {name, _singular(name)} & {*taken, *map(_singular, taken)} and not where & set(ws[max(0, i - 3):i]) and not visual_plan.is_junk(w):
                return name
    return None


def _spoken(ln):
    return re.sub(r"^\s*[A-Z][\w' ]{0,24}:\s", "", re.sub(r"\[[^\]]*\]\s*", "", ln))


def name_thrown(lines):
    """Thrown or knocked-over things without a name get the one their line names; a line that names none throws nothing."""
    out = []
    for k, ln in enumerate(lines):
        said = _spoken(ln)
        if not said.strip() and k + 1 < len(lines):
            said = _spoken(lines[k + 1])                # directions on a line of their own belong to the next one
        taken = set(re.findall(r"\+(\w+)", ln))

        def named(m):
            keep = []
            for tok in (x.strip() for x in m.group(1).split(",")):
                chaos = NAMELESS.match(tok)
                if chaos:
                    do = _CHAOS[chaos.group(2).lower()]
                    own = re.sub(r"^(?:an?|the) ", "", (chaos.group(1) or "").lower().strip()).split()      # "<chicken>": filled in
                    who = "_".join(own) if 0 < len(own) < 3 and not NO_NAME & set(own) else \
                        thrown_thing(said, taken, WHERE_TO | ({"hit", "hits"} if do == "fling" else set()))
                    if not who:
                        continue
                    taken.add(who)
                    tok = f"+{who} {do}{tok[chaos.end():]}"
                keep.append(tok)
            return f"[{', '.join(keep)}] " if keep else ""

        nameless = any(NAMELESS.match(tok.strip()) for m in re.findall(r"\[([^\]]*)\]", ln) for tok in m.split(","))
        out.append(re.sub(r"\[([^\]]*)\]\s*", named, ln) if nameless else ln)
    return out


# ------------------------------------------------------------------ cold open + deadpan beat
# The user, 2026-12-10 ("we need to hook the audience more... they can be a bit more silly"): the video opens on its
# most absurd moment for a second (TEASER_S, silent - the title card sits over it and the opening sound cue plays),
# then a hard cut to her: "Okay. Let me explain." (ASIDES), then the real hook line. And after the biggest line in
# the middle, a short silent deadpan close-up of her (DEADPAN_S) - the pause is the punchline.
TEASER_S = 1.1
DEADPAN_S = 0.7
ASIDES = ("Okay. Let me explain.", "Wait. Let me back up.", "So. How did we get here?", "Okay, rewind.")
BIG_ACTS = {"surprised", "scared", "angry", "celebrate", "tantrum", "overwhelmed", "dizzy", "facepalm", "laugh",
            "spin", "dance", "swoon", "sob", "knee_slap", "fist_pump", "jazz_hands", "rawr", "huff", "shake_fist",
            "fall", "duck_down", "dodge", "zombie", "headbang"}    # a shrug / clap / look-around isn't a cold open
TEASER_KEEP = ("set", "camera", "zoom", "move", "action", "expression", "cutaway", "cut_close", "particles", "weather", "hat",
               "face", "times", "turns", "height")


def _effective_sets(shots, base):
    out, cur = [], base
    for s in shots:
        cur = s.get("set") or cur
        out.append(cur)
    return out


def teaser(shots, title="", base=None):
    """Copy the video's most absurd moment (35-90 % in, the start place only) to the front as a silent shot, with an
    aside line after it. Only a cutaway counts (2026-12-11: a reaction teaser was her celebrating in confetti from
    far away - nothing to be curious about); a big reaction ranks among them. Returns True when it did."""
    import hashlib
    if not shots or len([g for g in _groups(shots)]) < 4 or shots[0].get("teaser"):
        return False
    eff = _effective_sets(shots, base)
    n, best = len(shots), None
    for k, s in enumerate(shots):
        if not 0.35 <= k / n <= 0.9 or eff[k] != eff[0] or s.get("speaker") or s.get("events") or s.get("seat") \
                or s.get("hug") or s.get("on") or s.get("kiss") or s.get("phone") or s.get("desk") \
                or s.get("stroll") or s.get("show") or s.get("action") in catalog.MOVE_ANIMS \
                or str(s.get("cutaway") or "").startswith("frame "):
            continue
        sc = 3 if s.get("cutaway") else 2 if s.get("action") in BIG_ACTS else 0
        sc += 1 if s.get("expression") in ("surprised", "scared", "angry") else 0
        sc += 0.5 if s.get("camera") in ("closeup", "dramatic", "low") else 0
        if s.get("cutaway") and (best is None or sc > best[0]):
            best = (sc, k)
    if not best:
        return False
    src = shots[best[1]]
    t = {key: src[key] for key in TEASER_KEEP if key in src}
    t.update(line="", sfx="", duration=TEASER_S, teaser=True)
    if src.get("cutaway"):                 # the render checks a cutaway against its line: this one's is later on
        g = src.get("beat_group")
        t["teaser_of"] = " ".join(x.get("line", "") for x in shots if x is src or (g is not None and x.get("beat_group") == g))
    aside = ASIDES[int(hashlib.md5(str(title).encode()).hexdigest(), 16) % len(ASIDES)]
    a = {"line": aside, "camera": "closeup", "move": "static", "action": "idle", "expression": "neutral",
         "sfx": "", "aside": True}
    for x in (t, a):                      # the opening's place and light (a talk show's stage light from frame 1)
        for key in ("set", "light"):
            if shots[0].get(key):
                x[key] = shots[0][key]
    shots[:0] = [t, a]
    return True


def deadpan(shots):
    """A silent deadpan close-up of her after the biggest line in the middle (the last '!' line of hers 40-80 % in;
    none = no deadpan). Returns True when it did."""
    lines = [g for g in _groups(shots) if not any(shots[k].get("teaser") or shots[k].get("aside") for k in g)]
    if len(lines) < 5 or any(s.get("deadpan") for s in shots):
        return False
    pick = [g for i, g in enumerate(lines) if 0.4 <= i / len(lines) <= 0.8]
    loud = [g for g in pick if "!" in " ".join(shots[k].get("line", "") for k in g)
            and not any(shots[k].get("speaker") for k in g)]
    if not loud:
        return False                       # only after a line that lands loud - not a formula on every video
    g = loud[-1]
    last = shots[g[-1]]
    if last.get("action") in catalog.MOVE_ANIMS or last.get("seat") or last.get("stroll"):
        return False
    d = {"line": "", "camera": "closeup", "move": "static", "action": "idle", "expression": "neutral", "sfx": "",
         "duration": DEADPAN_S, "deadpan": True}
    for key in ("set", "hat", "particles", "weather", "light"):
        if key in last and not last.get("cutaway"):
            d[key] = last[key]
    if last.get("set"):
        d["set"] = last["set"]
    shots.insert(g[-1] + 1, d)
    return True


def _groups(shots):
    groups, order = {}, []
    for k, s in enumerate(shots):
        g = s.get("beat_group", f"s{k}")
        if g not in groups:
            order.append(g)
        groups.setdefault(g, []).append(k)
    return [groups[g] for g in order]


# ------------------------------------------------------------------ place and year signs
# From a history Reel the user sent (2026-12-04): a sign in the world says where and when the story is
# ("PRAGUE / 1601"). "[sign: PRAGUE / 1601]" puts one up beside her; a script line that moves to a new place
# ("[@ Prague old town]") gets one by itself - the place's name, plus a year when the line says one.
YEAR_RX = re.compile(r"\b(\d{1,4}\s*(?:BC|BCE|AD|CE)|1\d{3}s?|20\d{2}s?)\b")
SIGN_STOP = {"the", "a", "an", "in", "at", "on", "of", "old", "new", "busy", "small", "big", "inside", "outside",
             "near", "by", "with", "and", "her", "my", "room", "place", "street", "town", "square"}
MAX_AUTO_SIGNS = 4
SIGN_LINES = 2        # a sign stays this many script lines (or until the next place / sign)
SIGN_OFF = ("off", "none", "hide", "away")


def sign_name(place, plain_ok=False):
    """The words for a place's sign: "new:Prague old town - a misty square" -> "PRAGUE"; "Ancient Rome" ->
    "ANCIENT ROME"; a description with no name in it -> "" (a sign saying "A BUSY MARKET" reads wrong; with
    plain_ok a one or two word place - "kitchen" - is used as it is)."""
    p = re.split(r"\s+[-–—]\s+|[,(;:]", re.sub(r"^new:", "", str(place or "")).strip())[0].strip()
    ws = re.findall(r"[A-Za-z][A-Za-z'.]*", p)
    names = [w for k, w in enumerate(ws) if w[0].isupper() and (k or w.lower() not in SIGN_STOP)]
    if names:
        return " ".join(names[:3]).upper()
    if plain_ok and 0 < len(ws) <= 2 and all(w.lower() not in SIGN_STOP for w in ws):
        return " ".join(ws).upper()
    return ""


def place_signs(shots, cast, auto=True, cap=MAX_AUTO_SIGNS):
    """Signs standing beside her: the script's "[sign: ...]" (any line) and, with `auto`, one where a line moves the
    story to a new place (shot `_place`, the "[@ place]" words): its name + a year the line says. The sign appears
    on the line's first shot, framed with her, and goes after SIGN_LINES lines, at the next place, or "[sign: off]"."""
    lines = _groups(shots)
    up, made = None, 0                     # (who, the line it went up on)
    for li, idx in enumerate(lines):
        ss = [shots[k] for k in idx]
        asked = next((s.pop("sign") for s in ss if "sign" in s), None)
        for s in ss:
            s.pop("sign", None)
        moved = li > 0 and ss[0].get("set") != shots[lines[li - 1][0]].get("set")
        text = None
        if asked is not None:
            text = "" if asked.strip().lower() in SIGN_OFF else asked.strip()
        elif auto and moved and made < cap and ss[0].get("_place") and not ss[0].get("cutaway") \
                and not ss[0].get("speaker"):
            words = " ".join(s.get("line", "") for s in ss)
            year = YEAR_RX.search(f"{ss[0].get('_place')} {words}")
            name = sign_name(ss[0]["_place"], plain_ok=bool(year))     # "KITCHEN" alone reads silly; "KITCHEN / 1950" not
            text = " / ".join(x for x in (name, year.group(1).upper() if year else "") if x) or None
            if text:
                made += 1
        if up and (text is not None or moved or li - up[1] >= SIGN_LINES):
            ss[0].setdefault("events", []).append({"who": up[0], "do": "vanish"})
            up = None
        if not text:
            continue
        who = "sign_" + (re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_") or "place")[:19]
        n = 2
        while who in cast and not cast[who].get("place_sign"):
            who, n = f"{who[:21]}_{n}", n + 1
        me = ss[0].get("_xy") or [0.0, 0.0]
        side = -1.0 if me[0] > 0.3 else 1.0
        at = [round(me[0] + side * 1.25, 2), round(me[1] + 0.6, 2)]
        cast[who] = {"type": "thing", "looks": f"a wooden sign that says {text.replace(' / ', ', ')}",
                     "sign_text": text, "place_sign": True}
        ss[0].setdefault("events", []).append({"who": who, "do": "appear", "to": at})
        if not ss[0].get("_set_cam") and ss[0].get("camera") not in ("wide", "medium"):
            ss[0].update(camera="medium", move="static")
        ss[0]["_set_cam"] = True
        if asked and not moved and ss[0].get("action", "idle") in ("idle", "nod") and not ss[0].get("speaker"):
            ss[0].update(action="point", at=at)        # "look where we are"
        up = (who, li)


# ------------------------------------------------------------------ framed pictures (full-screen cutaways)
# From a history Reel the user sent (2026-12-07): every few cuts the screen is a framed painting of what she's on
# about, with a small brass plate under it saying the year ("1477"). "[frame: the printing press / 1440]" asks for
# one; a line that says a year gets one by itself (story videos), about its thing or the video's topic.
MAX_FRAMES = 3
FRAME_GAP = 0         # script lines between two automatic frames at least (2 framed one invention of three, 2026-12-10)


def frame_parts(asked, line, title):
    """(what the picture shows, the plate's text) for "[frame: X / 1477]" or a line saying a year."""
    if asked:
        bits = [b.strip() for b in re.split(r"\s*[/|]\s*", asked) if b.strip()]
        subject = bits[0] if bits else ""
        plate = bits[1] if len(bits) > 1 else (YEAR_RX.search(line).group(1) if YEAR_RX.search(line) else "")
        if YEAR_RX.fullmatch(subject or ""):
            subject, plate = "", subject
    else:
        y = YEAR_RX.search(line)
        subject, plate = "", (y.group(1) if y else "")
    if not subject:
        found = topic_thing(line, title)
        said = visual_plan.thing_name(picture_words(line)).replace("_", " ")   # "the first telephone call"
        subject = found[0] if found else said or re.sub(r"^(what|why|how|when|who|where)\b.*?\b(if|is|are|did|do|does|was|were)\s+",
                                                "", str(title or ""), flags=re.I).strip(" ?!.")
    return subject[:60], str(plate).upper()[:14]


def picture_words(line):
    """What the painting shows, from the line itself ("In 1477 the first book in English was printed in London." ->
    "the first book in English was printed in London"): brackets, the year and its "in / back in" out."""
    t = re.sub(r"\[[^\]]*\]", " ", str(line or ""))
    t = re.sub(r"\b(?:back )?(?:in|around|by|since|during) (?:the )?(?:year )?" + YEAR_RX.pattern, " ", t, flags=re.I)
    t = YEAR_RX.sub(" ", t)
    t = re.sub(r"\s+", " ", t).strip(" ,.!?;:-")
    return t[:90]


def framed_pictures(shots, cast, title="", auto=True, cap=MAX_FRAMES):
    """A framed picture (run_episode.frame_def: a painting of the subject on an easel, a brass plate with the year)
    as a cutaway on the beat that says the year: "[frame: ...]" anywhere, and - with `auto` - lines that say a year
    and show nothing else. Never the hook, someone else's line or a line on the phone / desktop."""
    lines = _groups(shots)
    made, last = 0, -9
    for li, idx in enumerate(lines):
        ss = [shots[k] for k in idx]
        asked = next((s.pop("frame") for s in ss if "frame" in s), None)
        for s in ss:
            s.pop("frame", None)
        text = " ".join(s.get("line", "") for s in ss)
        if asked is None:
            if not auto or li == 0 or made >= cap or li - last <= FRAME_GAP or not YEAR_RX.search(text) \
                    or any(s.get("cutaway") or s.get("show") or s.get("speaker") or s.get("phone") or s.get("texts")
                           or any(e.get("do") not in ("vanish", "exit") for e in s.get("events") or []) for s in ss):
                continue
        elif asked.strip().lower() in SIGN_OFF:
            continue
        subject, plate = frame_parts(asked, text, title)
        if not subject:
            continue
        slug = re.sub(r"[^a-z0-9]+", "_", subject.lower()).strip("_")[:18] or "picture"
        who = f"frame_{slug}"
        y = YEAR_RX.search(plate or "") or YEAR_RX.search(text)
        k = next((k for k in idx if y and y.group(1).lower() in shots[k].get("line", "").lower()), idx[min(1, len(idx) - 1)])
        if shots[k].get("cutaway"):
            continue
        scene = picture_words(text) if not asked or "/" not in asked and not re.sub(YEAR_RX, "", asked).strip()             else subject
        cast[who] = {"type": "thing", "looks": f"a framed painting of {subject}",
                     "frame": {"picture": scene or subject, "plate": plate}}
        shots[k]["cutaway"] = who.replace("_", " ")
        shots[k].update(camera="medium", move="push_in")      # a slow push into the painting
        shots[k]["_set_cam"] = True
        made += 1
        last = li


PHONE_CAMS = ("closeup", "medium")


def phone_screens(shots):
    """Phone mode (phone.py): on the call screen she talks to you face to face - a close or medium static camera
    (unless the script chose one), no walking; the home screen hides her picture, so nothing to frame there."""
    state = ""
    for k, s in enumerate(shots):
        if "phone" in s:
            state = s["phone"]
        if state != "call" or s.get("cutaway"):
            continue
        if s.get("action") in catalog.MOVE_ANIMS:
            s["action"] = "idle"
            s.pop("to", None)
        if not s.get("_set_cam") and s.get("camera") not in PHONE_CAMS:
            s["camera"] = PHONE_CAMS[k % 2]
        if not s.get("_set_cam"):
            s["move"] = "static" if s.get("move") in ("orbit", "follow", "shake", None) else s["move"]


def show_topic(shots, cast, title="", every=DEMO_EVERY, cap=MAX_TOPIC):
    """The thing a line is about goes on screen every `every` lines: mostly a model of it standing beside her while
    she points at it and keeps talking to you (cast `demo`: blender_cast sizes it DEMO_H and frames both) - that's
    every third one; the others are cutaways (the thing alone, full screen). Never the hook, someone else's line, a line that already shows something (cutaway,
    explainer, held thing, an arrival), a walk, a place change or a two-shot."""
    import phone
    lines = _groups(shots)
    screen = phone.screen_of(shots)                   # phone mode: the screen is the picture, no demos
    gap, taken = every, []
    # one budget for the video: things the script / plan already brings on count too (the user, 2026-12-10: "too
    # many props")
    things = {e.get("who") for x in shots for e in x.get("events") or [] if e.get("kind") == "thing"}   # "+robot appear object"
    made = sum(1 for w, i in (cast or {}).items() if isinstance(i, dict) and (i.get("type") != "person" or w in things))
    for li, idx in enumerate(lines):
        ss = [shots[k] for k in idx]
        shows = any(s.get("cutaway") or s.get("show")
                    or any(e.get("do") not in ("vanish", "exit") for e in s.get("events") or []) for s in ss)
        busy = shows or any(screen[k] or shots[k].get("texts") for k in idx) \
            or any(s.get("speaker") or s.get("both") or s.get("talk_to") or s.get("want") or s.get("on")
                            or s.get("fire") or s.get("at") or s.get("action") in catalog.MOVE_ANIMS
                            or s.get("action") in ("lie_down", "kneel", "kneel_place", "sit", "trip") for s in ss)
        if li > 0 and ss[0].get("set") != shots[lines[li - 1][0]].get("set"):
            busy = True
        if shows:
            gap = every - 1                           # the script's own thing: the next line may still show one
            continue
        gap += 1
        entry = bool(HEADER_LABEL.match(" ".join(x.get("line", "") for x in ss).strip()))   # "Number 2: the platypus..."
        if li == 0 or busy or (gap < every and not entry) or made >= cap:
            continue
        found = topic_thing(" ".join(s.get("line", "") for s in ss), title, taken)
        if not found:
            continue
        phrase, who, noun = found
        import visual_plan
        if visual_plan.wrong_sense(noun, title + " " + " ".join(x.get("line", "") for x in shots)):
            continue                                  # "a second shell" in a Linux video: not a sea shell
        if visual_plan.is_metaphor(" ".join(s.get("line", "") for s in ss), noun):
            continue                                  # "a bit like a bakery": a comparison, not a thing to show
        if who in cast and not cast[who].get("demo"):
            continue                                  # the script brings it in itself
        taken.append(noun)
        made += 1
        gap = 0
        if made % 3 != 1:                             # mostly a cutaway: the thing on its own, full frame (2026-12-07,
            #                                           a Reel the user liked showed a thing full screen on most cuts;
            #                                           models beside her crowded the frame) - every third one beside her
            k = next((k for k in idx if noun in shots[k].get("line", "").lower()), idx[0])
            shots[k]["cutaway"] = phrase
            continue
        me = ss[0].get("_xy") or [0.0, 0.0]
        side = -1.0 if me[0] > 0.3 else 1.0
        at = [round(me[0] + side * 1.15, 2), round(me[1] + 0.3, 2)]
        cast[who] = {"type": "thing", "looks": phrase, "demo": True}
        ss[0].setdefault("events", []).append({"who": who, "do": "appear", "to": at})
        for n, s in enumerate(ss):
            if not s.get("_set_cam"):
                s.update(camera="medium", move="static")
                s["_set_cam"] = True                  # face_closeups / eye_contact leave it
            if n == 0:
                s.update(action="point", at=at)       # she points at it, then talks with it beside her
        if li + 1 < len(lines):
            shots[lines[li + 1][0]].setdefault("events", []).append({"who": who, "do": "vanish"})


# words -> a gesture on a beat where she'd only stand there (the "demonstrate with movements" half)
GESTURE_CUES = [
    # counting first: "First, you dig." is a count, not digging
    ("count_off", re.compile(r"^\W*(first|second|third|next|finally)\b|\b(number|step|reason|clue|round) "
                             r"(one|two|three|four|five|\d)\b", re.I)),
    ("air_violin", re.compile(r"\b(violin|fiddle|world's smallest)\b", re.I)),
    ("show_big", re.compile(r"\b(huge|giant|gigantic|enormous|massive|colossal|so big|this big|bigger|biggest|as big as|"
                            r"tall|taller|tallest|wide|everywhere|entire|whole planet|whole world)\b", re.I)),
    ("show_small", re.compile(r"\b(tiny|teeny|microscopic|miniature|little bit|smaller|smallest|so small|this small|"
                              r"a pinch|barely)\b", re.I)),
    # lifelike gestures (2026-12-09) - before the head shake, which would take "I don't know"
    ("trip", re.compile(r"\b(?<!if )(?<!when )i (?:(?!almost|nearly|never|could|would|might|may|will|always)\w+ ){0,2}"
                        r"(?:tripped(?! (?:over|on) (?:\w+ ){1,2}words?\b)(?= (?:over|on|and|again)\b|[.!?,]|$)"
                        r"|(?:fell|fall) (?:flat )?on my face\b|face-?plant)", re.I)),
    ("dust_off", re.compile(r"\b(dust(?:ing|ed)? (?:myself|yourself|me) off|brush(?:ing|ed)? myself off|"
                            r"(?:nobody|no one|you didn't) (?:saw|see) that(?=\s*(?:[.!?,]|$)))", re.I)),
    ("belly_laugh", re.compile(r"(?:^\W*|\bi )can't stop laughing\b|\b(?<!if )i(?:'m| am| was)? laugh(?:ing|ed) "
                               r"(?:so|too) (?:hard|much)\b|\bmy (?:sides|tummy|stomach) hurts? from laughing\b", re.I)),
    ("loser_l", re.compile(r"\b(sucks to be you|skill issue|(?:bye|later|see ya|nice try|what a),? losers?)\b|"
                           r"^\W*losers?\s*[!.]", re.I)),
    ("finger_poke", re.compile(r"\b(um+,? (?:can|could|may|would) (?:i|you)|i was wondering if|if that's okay with you|"
                               r"i kinda like you|would you maybe)\b", re.I)),
    ("shrug", re.compile(r"\b(who knows|no idea|i don't know|i dunno|dunno|beats me|not sure|who cares)\b", re.I)),
    ("phew", re.compile(r"\b(phew|close one|that was close|what a relief|we made it|i survived)\b", re.I)),
    ("scratch_head", re.compile(r"\b(confus\w*|makes no sense|wait,? what|how does that even)\b", re.I)),
    ("fist_pump", re.compile(r"\b(let's go|yes!|we did it|i did it|nailed it|victory)", re.I)),
    ("giggle", re.compile(r"\b(hehe+|hee hee|tee ?hee|giggl\w*)\b", re.I)),
    ("beckon", re.compile(r"\b(come here|come closer|follow me|lean in|psst)\b", re.I)),
    ("shy", re.compile(r"\b(i'm shy|so shy|embarrass\w*|i confess|a crush)\b", re.I)),
    ("rub_hands", re.compile(r"\b(evil plan|my plan|scheme|scheming|mwa+h+a+\w*|muaha\w*|devious)\b", re.I)),
    ("hands_on_hips", re.compile(r"\b(so proud|i'm proud|obviously|told you so|i told you|like a boss)\b", re.I)),
    ("impatient", re.compile(r"\b(hurry up|still waiting|took forever|any minute now|so slow|ugh,? come on)\b", re.I)),
    ("fan_self", re.compile(r"\b(so hot|it's hot|too hot|sweating|boiling|flustered|is it hot in here)\b", re.I)),
    ("hand_on_heart", re.compile(r"\b(from the bottom of my heart|i mean it|i promise|i swear|so touching|my heart)\b", re.I)),
    ("giddy", re.compile(r"\b(so excited|i can't wait|can't wait|eee+|squee+|omg omg)\b", re.I)),
    ("curtsy", re.compile(r"\b(curtsy|my lady|milady|your majesty|at your service|pleased to meet you)\b", re.I)),
    ("cup_ear", re.compile(r"\b(what did you say|i can't hear|say that again|come again|pardon|speak up)\b", re.I)),
    ("hold_up", re.compile(r"\b(hold up|hold on|wait a (second|sec|minute)|one sec\w*|not so fast|stop right there)\b", re.I)),
    ("heart_hands", re.compile(r"\b(love you all|i love you|love you guys|so much love|sending love)\b", re.I)),
    ("ta_da", re.compile(r"\b(ta-?da+|voila|behold|presenting|and here it is)\b", re.I)),
    ("beg", re.compile(r"\b(please,? please|pretty please|i beg|begging|i'm begging)\b", re.I)),
    ("wave_big", re.compile(r"\b(over here|hey you|i'm here|look over here|up here)\b", re.I)),
    ("overwhelmed", re.compile(r"\b(too much|so much to do|overwhelm\w*|i can't even|my brain hurts)\b", re.I)),
    ("look_far", re.compile(r"\b(in the distance|far away|on the horizon|i can see it|land ho|look out there)\b",
                            re.I)),
    ("sigh", re.compile(r"\b(sigh+|\*sigh\*|ugh, fine|oh well|here we go again)\b", re.I)),
    ("groove", re.compile(r"\b(this song|my jam|the beat|vibing|vibe check|bop)\b", re.I)),
    ("neck_rub", re.compile(r"\b(awkward|my bad|well, um|um,? so|that's embarrassing)\b", re.I)),
    ("jazz_hands", re.compile(r"\b(jazz hands|showtime|razzle dazzle|spectacular|magic!)", re.I)),
    ("bored", re.compile(r"\b(so bored|i'm bored|boring|nothing to do|yawn)\b", re.I)),
    ("air_guitar", re.compile(r"\b(rock and roll|rock on|guitar solo|let's rock|shred)\b", re.I)),
    ("swoon", re.compile(r"\b(i'm fainting|i think i'm in love|be still my heart|swoon\w*|i can't breathe)\b", re.I)),
    ("salute", re.compile(r"\b(salute|yes,? (sir|ma'am|captain|boss)|reporting for duty|aye aye)\b", re.I)),
    ("yawn", re.compile(r"\b(yawn\w*|so sleepy|so tired|i'm sleepy|bedtime)\b", re.I)),
    ("peek", re.compile(r"\b(peek(?!-?a-?boo)\w*|sneak a look|what's over there|take a look around)\b", re.I)),
    ("duck_down", re.compile(r"\b(duck!|get down|take cover|incoming)\b", re.I)),
    ("dodge", re.compile(r"\b(dodge\w*|missed me|whoa,? close|nearly hit)\b", re.I)),
    ("kick", re.compile(r"\b(kick(s|ed|ing)?)\b(?! off)", re.I)),
    ("shoo", re.compile(r"\b(shoo|go away|get lost|leave me alone|bye,? felicia)\b", re.I)),
    ("push", re.compile(r"\b(push(ing)? (it|harder|the|this|that)|shove|it won't budge|so heavy)\b", re.I)),
    ("reach_up", re.compile(r"\b(can't reach|reach\w* (up|for)|top shelf|so high up)\b", re.I)),
    ("tantrum", re.compile(r"\b(not fair|it's not fair|i want it|tantrum|no no no)\b", re.I)),
    ("nom", re.compile(r"\b(nom|yum+y?|delicious|tasty|so good to eat|snack time)\b", re.I)),
    ("stir", re.compile(r"\b(stir\w*|mix it|cooking up)\b", re.I)),
    ("march", re.compile(r"\b(march\w*|left,? right,? left|parade)\b", re.I)),
    ("knee_slap", re.compile(r"\b(i'm dying|i can't breathe|hilarious|so funny|lmao|rofl)\b", re.I)),
    ("boxing", re.compile(r"\b(box(ing|er)?|punch\w*|fight me|put 'em up|come at me)\b", re.I)),
    ("swim", re.compile(r"\b(swim\w*|swam|paddl\w+)\b", re.I)),
    ("flap", re.compile(r"\b(chicken|bawk|bok bok|flap\w*|cluck\w*)\b", re.I)),
    ("zombie", re.compile(r"\b(zombies?|brains+|undead)\b", re.I)),
    ("airplane", re.compile(r"\b(airplane|aeroplane|zoom zoom|i'm flying|like a plane)\b", re.I)),
    ("shake_fist", re.compile(r"\b(curse you|damn you|why me|you'll pay)\b", re.I)),
    ("disco", re.compile(r"\b(disco|boogie|stayin' alive|saturday night)\b", re.I)),
    ("robot", re.compile(r"\b(beep boop|do the robot|i am a robot|robot dance|bleep bloop)\b", re.I)),
    ("yoga_tree", re.compile(r"\b(yoga|namaste|find my balance|inner peace)\b", re.I)),
    ("doze", re.compile(r"\b(falling asleep|nodding off|dozing|zzz+|can't stay awake)\b", re.I)),
    ("air_drums", re.compile(r"\b(drums?|drumroll|ba dum tss)\b", re.I)),
    ("dj", re.compile(r"\b(dj|drop the beat|turn it up|mixtape)\b", re.I)),
    ("golf", re.compile(r"\b(golf\w*|fore!|hole in one)\b", re.I)),
    ("hula", re.compile(r"\b(hula(?! ?hoop)|aloha|hawaii\w*|luau)\b", re.I)),
    ("rock_baby", re.compile(r"\b(baby|lullaby|rock-?a-?bye|newborn)\b", re.I)),
    ("sob", re.compile(r"\b(sob\w*|boo-?hoo|i'm crying|wah+)\b", re.I)),
    ("lasso", re.compile(r"\b(yee-?haw|lasso|rodeo|giddy-?up|cowgirl|cowboy)\b", re.I)),
    ("jump_rope", re.compile(r"\b(jump(ing)? rope|skipping rope|skip rope)\b", re.I)),
    ("wipe", re.compile(r"\b(wax on|wipe it|wiping|polish(ing)? the|scrub\w*)\b", re.I)),
    ("rawr", re.compile(r"\b(rawr+|roar+|grr+|i'm a monster|dinosaur)\b", re.I)),
    ("kayak", re.compile(r"\b(kayak\w*|canoe\w*|row(ing)? the boat|row,? row)\b", re.I)),
    ("climb", re.compile(r"\b(climb\w*|ladder)\b", re.I)),
    ("surf", re.compile(r"\b(surf\w*|cowabunga|ride the wave|catch a wave)\b", re.I)),
    ("tug", re.compile(r"\b(tug of war|heave,? ho|pull harder)\b", re.I)),
    ("brush_teeth", re.compile(r"\b(brush(ing)? (my|your|her) teeth|toothbrush|toothpaste)\b", re.I)),
    ("texting", re.compile(r"\b(texting|text(ed)? (you|him|her|me) back|left on read|scrolling)\b", re.I)),
    ("surrender", re.compile(r"\b(i give up|i surrender|hands up|don't shoot|you win)\b", re.I)),
    ("side_stretch", re.compile(r"\b(warm(ing)? up|side stretch)\b", re.I)),
    ("squat", re.compile(r"\b(squats?|leg day)\b", re.I)),
    ("penguin", re.compile(r"\b(penguins?|waddl\w*)\b", re.I)),
    ("sweep", re.compile(r"\b(sweep\w*|broom)\b", re.I)),
    ("cast_spell", re.compile(r"\b(abracadabra|cast(ing)? a spell|bibbidi|hocus pocus)\b", re.I)),
    ("pat_belly", re.compile(r"\b(so full|i'm stuffed|food coma|my tummy|my belly|ate too much)\b", re.I)),
    ("jumping_jacks", re.compile(r"\b(jumping jacks?|cardio)\b", re.I)),
    ("dizzy", re.compile(r"\b(dizzy|everything'?s spinning|room is spinning|woozy)\b", re.I)),
    ("karate_chop", re.compile(r"\b(karate|hi-?yah+|kung fu|ninja)\b", re.I)),
    ("hammer", re.compile(r"\b(hammer\w*|nail (?:it|that)|bang,? bang)\b", re.I)),
    ("throw", re.compile(r"\b(throw (?:it|this|that|the|a)|toss (?:it|this|that)|pitch(?:es|ed)? (?:it|the ball))\b", re.I)),
    ("bow_arrow", re.compile(r"\b(bow and arrow|archer\w*|bullseye|shoot an arrow)\b", re.I)),
    ("fishing", re.compile(r"\b(go(?:ne|ing)? fishing|cast (?:a|my|the) line|reel(?:ing)? (?:it|him|her|them) in|caught a (?:big )?fish)\b", re.I)),
    ("sprinkler", re.compile(r"\b(sprinkler)\b", re.I)),
    ("drive", re.compile(r"\b(driving|behind the wheel|steer\w*|road trip|buckle up)\b", re.I)),
    ("ride_horse", re.compile(r"\b(ride a horse|riding a horse|horseback|saddle up|hold your horses)\b", re.I)),
    ("arm_circles", re.compile(r"\b(arm circles|loosen up|limber up)\b", re.I)),
    ("bunny_hop", re.compile(r"\b(bunny hop\w*|hop(?:pity)? hop|like a bunny|easter bunny)\b", re.I)),
    ("peekaboo", re.compile(r"\b(peek-?a-?boo)\b", re.I)),
    ("high_five", re.compile(r"\b(high[- ]?five|up top)\b", re.I)),
    ("huff", re.compile(r"\b(hmph+|humph|fine,? be that way|whatever,? i don't care|i'm not talking to you)\b", re.I)),
    ("point_self", re.compile(r"\b(who,? me|wait,? me\?|you mean me|little old me)\b", re.I)),
    ("shimmy", re.compile(r"\b(shimm(?:y|ies|ying)|shake (?:it|that))\b", re.I)),
    ("lift_weights", re.compile(r"\b(lift(?:ing)? weights|pump(?:ing)? iron|bench press|gym bro|deadlift)\b", re.I)),
    ("shoot_hoop", re.compile(r"\b(basketball|shoot(?:ing)? hoops|slam dunk|swish|three[- ]pointer)\b", re.I)),
    ("dab", re.compile(r"\b(dab(?:bing)?|dab on)\b", re.I)),
    ("headbang", re.compile(r"\b(head ?bang\w*|rock out|heavy metal|metal)\b", re.I)),
    ("gorilla", re.compile(r"\b(gorilla|ape|beat (?:my|your|his|her) chest|king kong)\b", re.I)),
    ("stinky", re.compile(r"\b(stinks?|stinky|smelly|what's that smell|pee-?yew|gross smell)\b", re.I)),
    ("jog", re.compile(r"\b(jog(?:ging)?|go for a run|cardio day|morning run)\b", re.I)),
    ("hula_hoop", re.compile(r"\b(hula ?hoop\w*)\b", re.I)),
    ("shush", re.compile(r"\b(shh+|hush|keep (?:it|this) (?:quiet|down|a secret)|don't tell (?:anyone|anybody))\b", re.I)),
    ("tightrope", re.compile(r"\b(tightrope|balanc\w+|wobbl\w+ on)\b", re.I)),
    ("ballet", re.compile(r"\b(ballet|ballerina|pirouette|tutu|gracefully)\b", re.I)),
    ("macarena", re.compile(r"\b(macarena)\b", re.I)),
    ("dig", re.compile(r"\b(dig(?:ging)?|shovel\w*|bury it|buried treasure)\b", re.I)),
    ("itchy", re.compile(r"\b(itch(?:y|ing)?|mosquito\w*|bug bites?|fleas?)\b", re.I)),
    ("air_piano", re.compile(r"\b(piano|pianist|tickle the ivories)\b", re.I)),
    ("raise_roof", re.compile(r"\b(raise the roof|turn it up|let's go+|make some noise)\b", re.I)),
    ("superhero", re.compile(r"\b(super ?hero\w*|up,? up,? and away|to the rescue|save the day|with great power)\b", re.I)),
    ("pom_poms", re.compile(r"\b(cheerlead\w*|pom-?poms?|give me an? [a-z]|go,? team)\b", re.I)),
    ("tennis", re.compile(r"\b(tennis|racket|forehand|backhand|serve it|wimbledon)\b", re.I)),
    ("check_watch", re.compile(r"\b(look at the time|what time is it|running late|we're late|i'm late|"
                               r"tick tock|any second now)\b", re.I)),
    ("shake_head", re.compile(r"\b(no|nope|never|not true|wrong|myth|doesn't|don't|can't|won't|isn't)\b", re.I)),
    ("nod", re.compile(r"\b(yes|yep|exactly|true|right|really does|it works|correct|totally)\b", re.I)),
    ("think", re.compile(r"\b(imagine|maybe|wonder|what if|picture this|think about|guess|probably|could it)\b", re.I)),
]
MAX_GESTURE_SHARE = 0.6      # at most this share of her standing beats get a gesture (some calm is fine)


def gestures(shots):
    """A gesture on a beat where she'd stand still, from its words ("huge" = arms wide, "tiny" = a small pinch,
    "no" = head shake, "first" = counting on her fingers...); never the same gesture on two beats in a row. Guests'
    and co-stars' lines too (2026-12-10: they only ever stood and talked) - Blender plays it on whoever speaks."""
    idle = [k for k, s in enumerate(shots) if s.get("action", "idle") == "idle"
            and not s.get("cutaway") and not s.get("want") and not s.get("both")]
    budget = max(3, round(len(idle) * MAX_GESTURE_SHARE))
    prev = None
    up, said = False, {}                 # in the air after this shot; each script line whole
    air = []
    for s in shots:
        up = s.get("action") == "float_up" or (up and s.get("action") != "land")
        air.append(up)
        said[s.get("beat_group")] = f"{said.get(s.get('beat_group'), '')} {s.get('line', '')}".strip()
    for k in idle:
        if budget <= 0:
            break
        text = shots[k].get("line", "")
        whole = text if shots[k].get("beat_group") is None else said[shots[k]["beat_group"]]
        line_start = k == 0 or shots[k].get("beat_group") is None \
            or shots[k - 1].get("beat_group") != shots[k].get("beat_group")
        # "first / second..." counts only at the start of a script line ("...for a second." was a count)
        g = next((g for g, rx in GESTURE_CUES if g in catalog.ANIMS and (m := rx.search(text))
                  and not (g == "count_off" and m.group(1) and not line_start)
                  # a fall: the whole line decides ("I tripped over | my words"), and never in mid-air
                  and not (g == "trip" and (air[k] or not rx.search(whole)))), None)
        if g and g != prev:
            shots[k]["action"] = g
            if g == "show_big" and shots[k].get("camera") in CLOSE_CAMS:
                shots[k]["camera"] = "medium"           # arms out wide: a close-up only sees her elbows
            budget -= 1
        prev = g or None


# ---- moves and faces that change (the user, 2026-12-28: "we need more variation of our videos"): each mood used to be one
# pose, so 48 % of the videos opened on the same one. Built-ins only, none that brings a hand before her face
# (catalog.FACE_HANDS) but the moods' own "think" and "scared"
MOVES = {      # a mood's own pose (autodirect.MOOD) first
    "scared": ("scared", "shiver", "look_around", "dodge", "peek", "hold_up", "overwhelmed", "shake_head"),
    "surprised": ("surprised", "hold_up", "look_around", "dodge", "peek", "point_self", "shake_head", "nod", "overwhelmed"),
    "angry": ("angry", "impatient", "huff", "shoo", "shake_head", "sigh", "hands_on_hips", "shake_fist"),
    "sad": ("sad", "sigh", "shake_head", "bored", "look_around", "hand_on_heart"),
    "laugh": ("laugh", "belly_laugh", "knee_slap", "clap", "nod"),
    "win": ("celebrate", "fist_pump", "ta_da", "hands_on_hips", "clap", "jazz_hands", "nod"),
    "question": ("think", "shrug", "look_around", "peek", "point_self", "beckon", "hands_on_hips"),
    "smug": ("hands_on_hips", "rub_hands", "nod", "impatient", "dust_off", "beckon"),
    "happy": ("nod", "clap", "fist_pump", "hands_on_hips", "ta_da", "laugh", "celebrate", "groove"),
    "neutral": ("nod", "hands_on_hips", "beckon", "look_around", "hand_on_heart", "rub_hands", "ta_da"),
}
QUIET_MOVES = ("look_around", "nod", "shake_head", "sigh", "think", "hand_on_heart")     # light moods, told quietly
CREEPY = re.compile(r"\b(haunt\w*|creep\w*|spooky|eerie|scream\w*|whisper\w*|footsteps?|knock(s|ed|ing)?|shadows?|curs(e|ed)|demons?|"
                    r"(empty|abandoned|dark) (room|house|hallway|building|street)s?|in the dark|(nobody|no one) (was|is) there|something moved)\b", re.I)
OPENINGS = {   # the hook is close to her face, so only what reads there: pose: (face on a question, face on a statement; None = doesn't fit)
    "think": ("smug", None), "look_around": ("surprised", "smug"), "shake_head": ("smug", None), "surprised": ("surprised", "surprised"),
    "peek": ("surprised", "smug"), "beckon": ("smug", "smug"),
    "rub_hands": ("smug", "smug"), "nod": (None, "smug"), "impatient": ("smug", "smug"), "hand_on_heart": (None, "smug"),
}
FELT = ("scared", "surprised", "angry", "sad")       # strong moods: their face stays, whatever the pose
FACES = ("smug", "neutral")      # plain lines and questions, in turn ("smug" = a soft smile, eyes open; "happy" shuts them: happy lines only)
# with a thing or her phone in her hand, sitting, walking, or this close, only the head and body move
STILL_MOVES = {"idle", "nod", "shake_head", "look_around", "laugh", "surprised", "sad", "angry", "scared", "shiver", "think"}
STILL_CAMS = ("selfie", "macro", "fisheye")
MOVE_BEATS = 2         # a move carries on over this many beats of its line (~8 words), then she just stands for one: calm


def _reads(move, s, still, calm, framed):
    """Can this move be seen, and done, in this shot as it's filmed? (The camera never changes for it.)"""
    cam = s.get("camera")
    if still:
        return move in STILL_MOVES
    if calm and (move in ROOMY or move == "dodge"):
        return False
    if move in ROOMY:
        return framed and cam in ("medium", "wide", "low")
    if move in FRAMED:
        return framed and cam == FRAMED[move]
    return not (move == "hands_on_hips" and cam in HOLD_CLOSE)      # (her hands are under the frame)


def vary_moves(shots, seed="", avoid=(), calm=False, framed=True):
    """Another move and face for every shot that only had its mood's one (its mark "_auto": [move, face, mood], from
    autodirect.direct): the one of the mood's pool used longest ago, never the same on two lines running. What the script or
    its words asked for stays, and so does every camera. The first shot takes an opening none of `avoid` had (the last
    videos', newest first); seed (the title) = where the pools start. framed = False: no move that needs a camera of its own
    (a method video has its own cameras)."""
    import autopick
    import hashlib
    start = int(hashlib.md5(str(seed).encode()).hexdigest(), 16)
    turn = lambda pool: pool[start % len(pool):] + pool[:start % len(pool)]      # noqa: E731
    groups = _groups(shots)
    said = [" ".join(str(shots[k].get("line") or "") for k in g) for g in groups]
    serious = calm or autopick.is_grim(seed) or any(map(autopick.is_grim, said))      # one such line: no smile in all of it
    scary = {i for i, g in enumerate(groups) if CREEPY.search(said[i]) or any("scared" in (s.get("expression"), *(s.get("_auto") or ())[2:])
                                                                              for s in (shots[k] for k in g))}
    used, holding, felt, faces = {}, set(), None, 0
    quiet = start % 2                                # every second plain line she just stands (calm videos: two of three)
    done = 0                                         # shots before the line at hand
    for i, line in enumerate(groups):
        beats = [shots[k] for k in line]
        dark = serious or 2 * len(scary) >= len(groups) or bool(scary & {i - 1, i, i + 1})
        moods = [s["_auto"][2] for s in beats if s.get("_auto")]
        plain = set(moods) <= {"neutral", "smug"}
        quiet += plain
        stands = plain and quiet % (3 if dark else 2) != 0
        after = next((s.get("action") for s in shots[line[-1] + 1:line[-1] + 2] if not s.get("_auto")), None)
        before, move, left = max(used, key=used.get, default=None), None, -1      # left: beats the move has, 0 = now she stands
        light = next((m for m in moods if m not in ("neutral", *FELT)), "neutral")
        asked = at = None                            # the line's own face so far, when the script gave one; the move's mood
        for n, s in enumerate(beats):
            held = set(holding)
            for e in s.get("events") or []:
                (holding.add if e.get("do") == "hold" else holding.discard)(e.get("who"))
            own, face, mood = s.get("_auto") or (None, None, None)
            opens = not done and not n
            if mood == "neutral" and light == "question":      # (only its last beat has the "?")
                mood = light
            if opens and own:                        # the hook: what the whole line is about
                mood = next((m for m in moods if m in FELT), mood)
            turned = mood in FELT and mood != at
            pool = QUIET_MOVES if dark and mood not in ("scared", "angry", "sad") or serious and mood == "angry" else MOVES[mood] if mood else ()
            still = bool(held | holding or s.get("seat") or s.get("stroll") or s.get("phone") or s.get("desk")
                         or s.get("camera") in STILL_CAMS)
            seen = not (s.get("cutaway") or s.get("big") or s.get("void") or s.get("walk_off") or s.get("flash"))
            # filmed from further back for its own wide move (steady_cameras): a wide one again, or that cut has no reason
            wide = own in ROOMY and _reads(own, s, still, dark, framed)
            free = seen and own and s.get("action") == own and not s.get("visual")      # (a picture on a board: she points at it)
            if free and opens:
                q = mood == "question"
                pool = ([m for m in pool if m not in ROOMY and m not in FRAMED and m != "point_self"] if dark or mood in FELT      # (its raised hand is at the edge)
                        else [m for m, f in OPENINGS.items() if f[not q]])
                fit = [m for m in turn(pool) if _reads(m, s, still, False, False)] or [own]
                move = next((m for m in fit if m not in avoid), None) or max(fit, key=list(avoid).index)
                if face == s.get("expression"):
                    s["expression"] = (mood if mood in FELT else "neutral" if dark else "happy" if mood in ("happy", "laugh", "win")
                                       else OPENINGS.get(move, ("smug", "smug"))[not q] or "smug")
                left, at = MOVE_BEATS - 1, mood
            elif free and not wide and not turned and (stands or not left):
                move, left = "idle", -1
            elif free and not wide and not turned and left > 0 and _reads(move, s, still, dark, framed):
                left -= 1
            elif free:
                pool = tuple(m for m in pool if m in ROOMY) if wide else pool
                fit = [m for m in turn(pool) if m not in (before, move, after) and _reads(m, s, still, dark, framed)]
                move = min(fit, key=lambda m: used.get(m, -1)) if fit else own if own != before else "idle"
                left, at = MOVE_BEATS - 1, mood
            else:
                move, left = s.get("action"), -1
            if free and move != own:
                _resound(s, own, move, not n)
                s["action"] = move
            if move != "idle":
                used[move] = done + n
            if face is None or face != s.get("expression"):
                asked = s.get("expression") if not s.get("cutaway") and s.get("expression") != "neutral" else asked
            elif not (opens and free) and mood not in FELT:
                if dark or felt:                     # never a smile on it, nor right after something sad or scary
                    s["expression"] = "neutral"
                elif asked:
                    s["expression"] = asked          # "[smug] ..." keeps it to the end of the line
                elif face == "neutral":
                    s["expression"] = FACES[(start + faces) % len(FACES)] if light in ("neutral", "question") else "smug"
        faces += 1
        felt = beats[-1].get("expression") in ("scared", "sad", "angry") and not felt      # (one line, not the rest of the video)
        done += len(beats)
    for s in shots:
        s.pop("_auto", None)


def _resound(s, was, move, first):
    """The sound of a move that changed goes with it ("boing" on a nod); one the script or a word of the line asked for stays."""
    import sfx
    if not (was in sfx.ACTION_SFX or move in sfx.ACTION_SFX) or "sfx" in s and not s.get("sfx_auto") or sfx.trigger(s.get("line")):
        return
    s["sfx"], s["sfx_auto"] = sfx.ACTION_SFX.get(move, "") if first else "", True


def _opening(ep):
    """What used_openings needs of a video: its title, its first script line (all its beats) and that one's move."""
    s = next(s for s in ep["shots"] if s.get("line") and not s.get("aside"))
    g = s.get("beat_group")
    said = " ".join(x["line"] for x in ep["shots"] if x is s or g is not None and x.get("beat_group") == g and x.get("line"))
    return ep.get("title"), " ".join(said.split()), s.get("action")


def used_openings(title="", script="", folder=None, most=5):
    """The opening moves of the newest videos (newest first), without this one: by its title, or its first line when it
    was renamed. Only names and dates are read of the others. A later save doesn't make an old one new (autopick._made)."""
    import autopick
    import settings
    files = sorted((folder or settings.ROOT / "episodes").glob("*.json"), key=autopick._made, reverse=True)
    out, script = [], " ".join(str(script or "").split())
    for path in files:
        if len(out) == most:
            break
        got = settings.glance(path, _opening)
        if got and not (title and got[0] == title) and got[1] not in script:
            out.append(got[2])
    return out


AWAY_CAMS = {"side": "dramatic", "high": "medium", "tiny": "wide", "back": "medium", "silhouette": "closeup"}
AWAY_EVERY = 6     # at most one of her talking shots in this many from a camera she isn't facing


def eye_contact(shots):
    """She talks TO you: the shots she speaks from a side / high / tiny / back camera are capped at one in
    AWAY_EVERY (spaced out); the rest get a camera in front of her. Brackets, walks, pointing, arrivals and cutaways
    keep theirs. (blender_build.look_at_lens turns her head to a side / high camera that stays.)"""
    talk = [k for k, s in enumerate(shots) if not s.get("speaker") and not s.get("cutaway") and not s.get("both")
            and s.get("action") not in catalog.MOVE_ANIMS and s.get("action") != "point"]
    allowed = len(talk) // AWAY_EVERY
    last = -99
    for k in talk:
        s = shots[k]
        cam = s.get("camera")
        if cam not in AWAY_CAMS or s.get("_set_cam") or s.get("events"):
            continue
        if allowed > 0 and k - last >= AWAY_EVERY:
            allowed -= 1
            last = k
            continue
        s["camera"] = AWAY_CAMS[cam]
        if s.get("move") == "orbit" and s["camera"] == "closeup":
            s["move"] = "push_in"


FACE_CUES = [   # close-up reactions: the face shapes she has (blender_build FACE wink / blush / eyeroll)
    ("wink", re.compile(r"\b(just kidding|kidding|jk|between (?:you and me|us)|(?:our|a) (?:little )?secret|"
                        r"trust me|wink\w*|hehe+|you know what i mean)\b", re.I)),
    ("blush", re.compile(r"\b(blush\w*|embarrass\w*|aww+|so cute|stop it|too kind|flatter\w*|crush|shy|"
                         r"compliment\w*|oh my|you think so)\b", re.I)),
    ("eyeroll", re.compile(r"\b(ugh+|seriously|whatever|obviously|as if|of course not|so boring|typical|"
                           r"here we go again|eye ?roll\w*|yeah,? right)\b", re.I)),
]
MAX_FACES = 3


def face_closeups(shots, text_of=lambda s: s.get("line", ""), cam="closeup"):
    """A wink, a blush or an eye-roll in a close-up on lines that call for it ("just kidding", "aww, stop it",
    "ugh, seriously?") - only when the script set neither the expression nor the camera; never the opening line
    (the hook), someone else's line or a cutaway; at most MAX_FACES per video."""
    groups, order = {}, []
    for k, s in enumerate(shots):
        g = s.get("beat_group", f"s{k}")
        if g not in groups:
            order.append(g)
        groups.setdefault(g, []).append(k)
    made = 0
    for gi, g in enumerate(order):
        idx = groups[g]
        if gi == 0 or made >= MAX_FACES:
            continue
        line = [shots[k] for k in idx]
        if any(s.get("speaker") or s.get("cutaway") or s.get("_set_expr") or s.get("_set_cam") for s in line):
            continue
        text = " ".join(text_of(s) for s in line)
        face = next((f for f, rx in FACE_CUES if rx.search(text)), None)
        if not face:
            continue
        # the beat with the cue word gets the close-up (the whole line keeps the face)
        hit = next((s for s in line if dict(FACE_CUES)[face].search(text_of(s))), line[0])
        for s in line:
            s["expression"] = face
        if hit.get("action") not in MOVE_ANIMS_SET:
            hit["camera"], hit["move"] = cam, "static"          # (Fake lore: the fisheye)
        made += 1


MOVE_ANIMS_SET = set(catalog.MOVE_ANIMS)
AWKWARD = re.compile(r"\b(uh[- ]?oh|oops|awkward|nervous|yikes|um+|that was bad|hehe)\b", re.I)
LOVE = re.compile(r"\b(love|so cute|adorable|best (?:puppy|kitty|friend|boy|girl)|good (?:boy|girl)|aww+)\b", re.I)
EMOTE_FOR = [   # (shot test, emote), first match wins
    (lambda s: s.get("expression") == "scared" or s.get("action") in ("scared", "shiver"), "sweat"),
    (lambda s: bool(AWKWARD.search(s.get("line") or "")), "sweat"),
    (lambda s: s.get("expression") == "angry" or s.get("action") == "angry", "anger"),
    (lambda s: s.get("expression") == "blush" or bool(LOVE.search(s.get("line") or "")), "heart"),
    (lambda s: s.get("action") == "celebrate", "sparkle"),
    (lambda s: s.get("action") == "think", "question"),
    (lambda s: s.get("expression") == "surprised", "exclaim"),
]
MAX_EMOTES, EMOTE_GAP = 5, 1
HUG_WORDS = re.compile(r"\b(hugs?|hugging|cuddles?|group hug|bear hug)\b", re.I)
KISS_RX = re.compile(r"\b(kiss(?:es|ed|ing)?|smooch\w*|mwah+|peck on the cheek|snuggl\w*|lean on me)\b", re.I)


def hugs(shots, cast, mains):
    """A hug (the user, 2026-12-03): "[hug]" / "[hug mom]", or a line of hers that says "hug" - with the person named,
    else whoever spoke the line before or after (a co-star or a cast person), else the last person who came on; with
    nobody, she hugs the camera (the viewer). A co-star: shot "hug" (blender_build walks them over). A cast person:
    shot "hug" + a "hug" event (blender_cast). The hug lasts the line (LINE_LONG); it's framed medium."""
    people = [w for w, c in cast.items() if c.get("type") == "person"]
    groups, order = {}, []
    for k, s in enumerate(shots):
        g = s.get("beat_group", f"s{k}")
        if g not in groups:
            order.append(g)
        groups.setdefault(g, []).append(k)
    seen = []
    for gi, g in enumerate(order):
        first = shots[groups[g][0]]
        for k in groups[g]:
            for e in shots[k].get("events") or []:
                if e.get("who") in people and e.get("do") in ("enter", "appear", "walk_to", "run_to") and e["who"] not in seen:
                    seen.append(e["who"])
        asked = first.get("action") == "hug" or "hug" in first
        said = not first.get("speaker") and not first.get("cutaway") and HUG_WORDS.search(first.get("line") or "")
        # a cheek kiss (adult videos, 2026-12-03: flirty, never sexual): with someone there = a hug + blush + a heart;
        # alone she blows the viewer a kiss (the blow_kiss action the line already has)
        kissed = (not asked and not said and not first.get("speaker") and not first.get("cutaway")
                  and KISS_RX.search(first.get("line") or "")
                  and not re.search(r"\bblow\w*\s+(?:\w+\s+){0,2}kiss", first.get("line") or "", re.I))
        if not (asked or said or kissed):
            continue
        who = first.get("hug") or ""
        if not who:
            near = [shots[groups[order[j]][0]].get("speaker") for j in (gi, gi - 1, gi + 1) if 0 <= j < len(order)]
            who = next((x for x in near if x and (x in mains or x in people)), "") or (seen[-1] if seen else "")
        if who and who not in mains and who not in people:
            who = ""                                    # someone not in the video: she hugs the camera instead
        if kissed:
            if not who:
                continue
            for k in groups[g]:
                if not shots[k].get("_set_expr"):
                    shots[k]["expression"] = "blush"
            first.setdefault("emote", "heart")
        for k in groups[g]:
            s = shots[k]
            if s.get("cutaway"):
                continue
            s["action"] = "hug"
            s.pop("to", None)
            if who:
                s["hug"] = who
                if s.get("camera") in ("closeup", "macro", "dramatic", "side", "back", "high", "tiny", "silhouette")                         and not s.get("_set_cam"):
                    s["camera"], s["move"] = "medium", "static"
            else:
                s.pop("hug", None)
        if who in people:                    # (a cast person who speaks is in `mains` too)
            ev = shots[groups[g][0]].setdefault("events", [])
            if not any(e.get("who") == who and e.get("do") == "hug" for e in ev):
                ev.append({"who": who, "do": "hug"})



STROLL_CAMS = [("medium", "follow"), ("wide", "follow"), ("closeup", "static")]
# no "lead": it kept filming them from behind (production 2026-12-10)


def walk_and_talk(shots, people=()):
    """Walk and talk (a stroll towards the camera, with whoever else is in the video beside her): every shot of hers
    is a "stroll" - Blender walks everyone towards the camera, starting each shot from the same spot. Her own walks
    go (the stroll is the walk); the cameras follow it, unless the script chose one. Cutaways, explainer objects
    and arrivals stay as they are. A close-up stops the walk for a moment (a reaction)."""
    n, group, here = -1, object(), set()
    for s in shots:
        g = s.get("beat_group", object())
        if g != group:
            group, n = g, n + 1                 # one camera a script line: per beat it cut every 0.3-1 s
        for e in s.get("events") or []:
            if e.get("who") in people:
                (here.discard if e.get("do") in ("exit", "vanish") else here.add)(e["who"])
        if here:
            continue                            # cast people don't stroll: she walked behind a guest (2026-12-10)
        if s.get("cutaway") or s.get("show") or any(e.get("do") in ("enter", "crash_in", "appear") for e in s.get("events") or []):
            continue
        s["stroll"] = True
        if s.get("action") in catalog.MOVE_ANIMS:
            s["action"] = "idle"
            s.pop("to", None)
        if not s.get("_set_cam"):
            cam, move = STROLL_CAMS[n % len(STROLL_CAMS)]
            if cam == "closeup" and s.get("action") not in (None, "idle", "nod", "think", "shake_head", "laugh"):
                cam, move = "medium", "static"       # a gesture: in frame
            s["camera"], s["move"] = cam, move      # (on a close-up they stop for a beat: Blender)


# ------------------------------------------------------------------ duo vibe: movement over words, a montage ending
VIBE_ACTS = ["dance", "spin", "laugh", "celebrate", "dance", "nod", "clap", "blow_kiss"]
VIBE_CAMS = [("medium", "orbit"), ("closeup", "static"), ("low", "push_in"), ("wide", "orbit"),
             ("dramatic", "static"), ("medium", "push_in"), ("fisheye", "static")]
FACE_OFF_EVERY = 2     # with a co-star: every other close shot is the profile two-shot
MONTAGE_CAMS = ["closeup", "wide", "low", "high", "dramatic", "side", "medium", "tiny"]
MONTAGE_ACTS = ["dance", "spin", "celebrate", "laugh", "jump", "clap", "wave", "blow_kiss"]


# ------------------------------------------------------------------ couch date: side by side, touches, a kiss
# From a cosy duo Reel the user sent (2026-12-04): two characters on a sofa trading short silly lines, a lot of small
# touches (a poke on the cheek, a head pat, an arm round the other, leaning together), a kiss cut from several angles,
# then a short tag scene somewhere else. Blender (blender_build seat_act / seated) does the sitting and the poses.
TOUCHES = ("pat", "poke", "cuddle", "arm_around", "lap_sit")
TOUCH_CUES = [
    ("pat", re.compile(r"\b(good (?:girl|boy|kitty|pup\w*)|head ?pats?|pat pat|pats? (?:you|your head)|there,? there)\b", re.I)),
    ("poke", re.compile(r"\b(boop\w*|poke\w*|nudge\w*)\b", re.I)),
    ("lap_sit", re.compile(r"\b(on (?:my|your) lap|lap)\b", re.I)),
    ("arm_around", re.compile(r"\b(hold me|hold you|arm around|arms around|protect you)\b", re.I)),
    ("cuddle", re.compile(r"\b(come here|cuddl\w*|snuggl\w*|lean on|so cosy|so cozy|warm)\b", re.I)),
]
AUTO_TOUCHES = ["poke", "cuddle", "pat", "arm_around"]
TOUCH_EVERY = 2          # a touch on every other line at most (the reference had one on most lines)
MAX_TOUCHES = 6
COUCH_CAMS = [("medium", "push_in"), ("closeup", "static"), ("medium", "static"), ("dramatic", "push_in"),
              ("closeup", "push_in"), ("low", "static")]
KISS_CAMS = [("face_off", "static"), ("closeup", "push_in"), ("dramatic", "static"), ("face_off", "pull_out"),
             ("low", "orbit")]
KISS_SHOT_S = 1.35       # each silent angle of the kiss
KISS_RX_LINE = re.compile(r"\[[^\]]*\bkiss\b[^\]]*\]", re.I)


def couch_date(shots, mains=()):
    """Couch date (template couch_date): every shot in the first place is on the sofa (shot "seat"), walks become
    sitting still, hugs and the script's touch words become touches between the two ("touch": {do, by, to}) with a
    two-shot, and an asked-for kiss ([kiss]) is said and then cut from several silent angles (KISS_CAMS). Lines after
    the first place change (the tag scene) are left to the usual direction. Alone (no co-star) she just sits there
    talking to the viewer and a kiss is blown to the camera."""
    import sfx as sfxlib
    others = [m for m in mains if m != "main"]
    duo = bool(others)
    first_set = shots[0].get("set") if shots else None       # (no "set" = the episode's own set)
    groups, order = {}, []
    for k, s in enumerate(shots):
        g = s.get("beat_group", f"s{k}")
        if g not in groups:
            order.append(g)
        groups.setdefault(g, []).append(k)
    out, touches, last_touch, n = [], 0, -9, 0
    tag = False
    for li, g in enumerate(order):
        line = [shots[k] for k in groups[g]]
        if any(s.get("set") and s.get("set") != first_set for s in line):
            tag = True                              # the tag scene: from here on, normal direction
        if tag:
            out += line
            continue
        who = line[0].get("speaker") or "main"
        other = (line[0].get("talk_to") if line[0].get("talk_to") in mains and line[0].get("talk_to") != who
                 else next((m for m in (["main"] + others) if m != who), None))
        text = " ".join(s.get("line") or "" for s in line)
        asked = next((s.get("action") for s in line if s.get("action") in TOUCHES + ("kiss", "hug")), None)
        if any(s.get("hug") for s in line):
            asked = "cuddle"
        do = {"hug": "cuddle"}.get(asked, asked)
        if not do and duo and li and touches < MAX_TOUCHES:
            do = next((d for d, rx in TOUCH_CUES if rx.search(text)), None)
            if not do and li - last_touch > TOUCH_EVERY:
                do = AUTO_TOUCHES[touches % len(AUTO_TOUCHES)]
        for s in line:
            if s.get("cutaway"):
                continue
            s["seat"] = "sofa"
            s.pop("hug", None)
            if s.get("particles") and not s.get("_set_fx"):
                s.pop("particles")                  # no confetti over a poke on the sofa (story_weather's)
            if s.get("action") in catalog.MOVE_ANIMS or s.get("action") in ("hug", "sit", "lie_down", "kneel",
                                                                              "kneel_place") + TOUCHES:
                s["action"] = "idle"
                s.pop("to", None)
            events = [e for e in s.get("events", []) if e.get("do") != "hug"]
            if events != s.get("events", events):
                s["events"] = events
            if not s.get("_set_cam"):
                s["camera"], s["move"] = COUCH_CAMS[n % len(COUCH_CAMS)]
            if duo and s.get("camera") in ("medium", "wide"):
                s["both"] = True
            n += 1
        if do == "kiss":
            for s in line:
                if s.get("action") == "kiss":
                    s["action"] = "idle"
            if not duo:
                line[0]["action"] = "blow_kiss"
                out += line
                continue
            for s in line:                          # said to each other first...
                s["talk_to"] = other
                if not s.get("_set_cam"):
                    s["camera"], s["move"], s["both"] = "medium", "push_in", True
            out += line
            kisser = None if who == "main" else who
            for j, (cam, move) in enumerate(KISS_CAMS):     # ...then the kiss, from one angle after another
                k_ = {"line": "", "duration": KISS_SHOT_S, "camera": cam, "move": move, "seat": "sofa",
                      "kiss": other, "action": "idle", "expression": "neutral", "sfx": "", "set": line[-1].get("set")}
                if kisser:
                    k_["speaker"] = kisser
                if j:
                    k_["flash"] = False
                out.append({k2: v for k2, v in k_.items() if v is not None})
            last_touch = li
            continue
        if do in TOUCHES and duo and other:
            for s in line:
                if s.get("cutaway"):
                    continue
                s["touch"] = {"do": do, "by": who, "to": other}
                if not s.get("_set_cam"):
                    s["camera"], s["both"] = "medium", True
            if other == "main" and not line[0].get("emote"):
                line[0]["emote"] = "heart"          # she's the one being petted
            touches += 1
            last_touch = li
        out += line
    shots[:] = out
    for s in shots:
        if s.get("seat") and "sfx" not in s:
            s["sfx"], s["sfx_auto"] = sfxlib.trigger(s.get("line") or "") or "", True     # no action sounds on every touch


def vibe(shots, mains=()):
    """Duo vibe (template duo_vibe): she keeps moving - standing beats become dance moves, the camera orbits and
    pushes in through VIBE_CAMS, the others dance while she talks, and with a co-star the wide shots hold everyone
    (`both`). The script's own actions, cameras, walks, hugs and poses stay. Sounds: only the script's own sound
    words - the dance moves' action sounds put POP / TA-DA / WHOOSH on nearly every shot (production test)."""
    import sfx as sfxlib
    n = close_n = 0
    duo = len(set(mains) - {"main"}) > 0
    for s in shots:
        if "sfx" not in s:
            s["sfx"], s["sfx_auto"] = sfxlib.trigger(s.get("line") or "") or "", True
        if s.get("cutaway") or s.get("show"):
            continue
        if s.get("action") in (None, "idle", "nod", "look_around") and "want" not in s:
            s["action"] = VIBE_ACTS[n % len(VIBE_ACTS)]
        if not s.get("_set_cam") and s.get("action") not in catalog.MOVE_ANIMS and s.get("action") != "hug":
            s["camera"], s["move"] = VIBE_CAMS[n % len(VIBE_CAMS)]
        if duo:
            s["pair"] = True                     # Blender: the co-star stands right beside her (CLOSE_PAIR)
            s.setdefault("listen", "dance")
            if s.get("camera") in ("medium", "wide") and s.get("action") != "hug":
                s["both"] = True
            elif s.get("camera") in ("closeup", "dramatic") and not s.get("_set_cam") and s.get("action") != "hug":
                close_n += 1
                if close_n % FACE_OFF_EVERY == 1:       # every other close shot: the two in profile, face to face
                    s["camera"], s["move"] = "face_off", "static"
        n += 1


def montage_end(shots, words=1):
    """A fast montage to finish (the reference Reel's last 4 s): the last script line is cut into one shot per
    `words` words, each from a new camera with a new move (MONTAGE_CAMS / MONTAGE_ACTS). The voice still says the
    line once (the pieces share its beat_group, so run_episode cuts on each word)."""
    lines = [k for k, s in enumerate(shots) if s.get("line") and not s.get("cutaway")]
    if not lines:
        return
    last = shots[lines[-1]]
    g = last.get("beat_group")
    idx = [k for k, s in enumerate(shots) if g is not None and s.get("beat_group") == g] or [lines[-1]]
    if g is None:
        g = max([s["beat_group"] for s in shots if isinstance(s.get("beat_group"), int)] or [-1]) + 1
    pieces = []
    for k in idx:
        s = shots[k]
        ws = (s.get("line") or "").split()
        for j in range(0, max(1, len(ws)), max(1, words)):
            p = {key: v for key, v in s.items() if key not in ("events", "hud", "sfx", "react", "emote") or j == 0}
            p["line"] = " ".join(ws[j:j + words])
            pieces.append(p)
    if len(pieces) < 3:
        return                                   # a one- or two-word ending: nothing to cut fast
    for n, p in enumerate(pieces):
        p["beat_group"] = g
        p["camera"], p["move"] = MONTAGE_CAMS[n % len(MONTAGE_CAMS)], "static"
        if p.get("action") not in catalog.MOVE_ANIMS and p.get("action") != "hug":
            p["action"] = MONTAGE_ACTS[n % len(MONTAGE_ACTS)]
        if p.get("action") not in catalog.MOVE_ANIMS:
            p.pop("to", None)
        p.pop("wipe", None)
        if p.get("both") and p["camera"] not in ("medium", "wide"):
            p.pop("both")                        # a two-shot only where everyone fits
        if n:
            p["flash"] = True                    # a quick dip between the pieces (look.line_flash)
            p["sfx_auto"] = "sfx" not in p or bool(p.get("sfx_auto"))
            p["sfx"] = ""                        # no action sound on every word
    shots[idx[0]:idx[-1] + 1] = pieces


def emotes(shots):
    """Comic marks over her head on fitting lines: on the first beat of her own lines, at most MAX_EMOTES a video,
    never on lines next to each other, never in a cutaway. A script's own [emote: x] (or [emote: off]) wins."""
    groups, order = {}, []
    for k, s in enumerate(shots):
        g = s.get("beat_group", f"s{k}")
        if g not in groups:
            order.append(g)
        groups.setdefault(g, []).append(k)
    made, last = sum(1 for s in shots if s.get("emote")), -99
    for gi, g in enumerate(order):
        first = shots[groups[g][0]]
        if any("emote" in shots[k] for k in groups[g]):
            last = gi
            continue
        if made >= MAX_EMOTES or gi - last <= EMOTE_GAP or first.get("speaker") or first.get("cutaway"):
            continue
        e = next((e for test, e in EMOTE_FOR if test(first)), None)
        if e:
            first["emote"] = e
            made, last = made + 1, gi


REACTION_FOR = [   # (shot test, her reaction sound) - run_episode.REACT_TEXT says them in her own voice
    (lambda s: s.get("expression") == "surprised", "gasp"),
    (lambda s: s.get("action") == "laugh", "giggle"),
    (lambda s: s.get("action") == "think", "hmm"),
    (lambda s: s.get("action") == "celebrate", "yay"),
    (lambda s: s.get("expression") == "blush", "aww"),
    (lambda s: s.get("action") == "wave", "nya"),
]
MAX_REACTIONS, REACTION_GAP = 3, 2


def reactions(shots):
    """Her own little sounds before fitting lines (a gasp when surprised, a giggle when she laughs, "hmm" when she
    thinks...): on the first beat of her own lines, at most MAX_REACTIONS per video, REACTION_GAP lines apart,
    never on a cutaway (she isn't on screen) or someone else's line."""
    groups, order = {}, []
    for k, s in enumerate(shots):
        g = s.get("beat_group", f"s{k}")
        if g not in groups:
            order.append(g)
        groups.setdefault(g, []).append(k)
    made, last = 0, -99
    for gi, g in enumerate(order):
        first = shots[groups[g][0]]
        if made >= MAX_REACTIONS or gi - last <= REACTION_GAP or first.get("speaker") or first.get("cutaway") \
                or "react" in first:
            continue
        r = next((r for test, r in REACTION_FOR if test(first)), None)
        if r:
            first["react"] = r
            made, last = made + 1, gi


TO_VIEWER = re.compile(r"\b(comment|let me know|follow|subscribe|what do you think|tell me|you guys|everyone watching|"
                       r"which (?:one|side) are you|like and)\b", re.I)


def conversations(shots, mains):
    """Two main characters talking with each other: every line of a back-and-forth gets "talk_to" (who they're
    answering, else who answers them) - Blender turns the speaker towards them - and every other line of the run
    is a two-shot of both ("both"), unless the script chose the camera. Not with a single main character."""
    if len(mains) < 2:
        return
    groups, order = {}, []
    for k, s in enumerate(shots):
        g = s.get("beat_group", f"s{k}")
        if g not in groups:
            order.append(g)
        groups.setdefault(g, []).append(k)
    who = [shots[groups[g][0]].get("speaker") or "main" for g in order]
    run = 0
    for gi, g in enumerate(order):
        sp = who[gi]
        prev = who[gi - 1] if gi else None
        nxt = who[gi + 1] if gi + 1 < len(order) else None
        to = prev if prev in mains and prev != sp else nxt if nxt in mains and nxt != sp else None
        line_text = " ".join(shots[k].get("line", "") for k in groups[g])
        if gi == 0 or sp not in mains or not to or TO_VIEWER.search(line_text):   # the hook / "comment below!"
            run = 0
            continue
        for k in groups[g]:
            shots[k]["talk_to"] = to
        first = shots[groups[g][0]]
        if run % 2 == 1 and gi and not first.get("_set_cam") and not first.get("cutaway"):
            first["both"] = True
            if first.get("camera") in ("closeup", "macro", "dramatic", "back", "tiny"):
                first["camera"] = "medium"
        run += 1
CLOSE_CAMS = ("closeup", "macro", "dramatic", "selfie", "pov", "fisheye", "dutch", "worm", "top")   # too tight to follow a walk (the camera ends up in her hair)


# "Number 5: the blue whale, ..." / "Step 2: the big question" / "Clue 3: ..." / "Myth: ..." -> a section header at
# the top for that part ("NUMBER 5 / THE BLUE WHALE"), like the storytelling Reel's "STEP 2 / THE BIG QUESTION"
# (2026-12-03). The label stays spoken; a line that already has a [header:] keeps its own.
HEADER_LABEL = re.compile(r"(?i)^((?:\[[^\]]*\]\s*)*)((?:number|no\.|step|clue|round|reason|tip|part|chapter|fact|myth|"
                          r"truth)(?:\s*#?\s*(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten))?)\s*:\s*(\S.*)$")


def auto_header(line):
    """A script line with a list label gets [header: LABEL / its subject] (the subject = the words before the first
    punctuation when that's 1-4 words, else none)."""
    m = HEADER_LABEL.match(line or "")
    if not m or re.search(r"(?i)\b(header|heading|section|chapter)\s*:", m.group(1)):
        return line
    heads, label, rest = m.group(1), re.sub(r"\s+", " ", m.group(2)).strip(), m.group(3)
    first = re.split(r"[,.;:!?—–/|()\[\]]| - ", rest)[0].strip()
    sub = first if 1 <= len(first.split()) <= 4 and not re.match(r"(?i)(i|i'm|it|it's|this|that|you|we)\b", first) else ""
    tag = f"header: {label}" + (f" / {sub}" if sub else "")
    if heads.strip():
        k = heads.index("[")
        heads = heads[:k + 1] + tag + ", " + heads[k + 1:]
    else:
        heads = f"[{tag}] "
    return heads + label + ": " + rest


def end_headers(lines):
    """After the last header, the first line that turns to the viewer (a question, "comment...", "follow...")
    takes the header off - "Which one would you keep?" isn't part of Number 1 any more."""
    last = max((i for i, l in enumerate(lines) if re.search(r"(?i)\[[^\]]*\b(header|heading|section|chapter)\s*:", l)),
               default=None)
    if last is None:
        return lines
    for i in range(last + 1, len(lines)):
        spoken = re.sub(r"\[[^\]]*\]", " ", lines[i]).strip()
        if re.search(r"(?i)\b(header|heading|section|chapter)\s*:", lines[i]) or HEADER_LABEL.match(lines[i]):
            return lines
        if spoken.endswith("?") or TO_VIEWER.search(spoken):
            out = list(lines)
            m = re.match(r"^\s*\[", out[i])
            out[i] = ("[header: off, " + out[i].lstrip()[1:]) if m else "[header: off] " + out[i]
            return out
    return lines


# ------------------------------------------------------------------ mood lights' own effects
LIGHT_FX = {"rays": "dust"}     # sun shafts through a ruin come with floating dust (blender_lights draws the shafts)


def mood_light_fx(shots):
    """Shots lit by a mood light that has its own particles (rays -> dust) get them, while that light lasts."""
    cur = None
    for s in shots:
        cur = s.get("light") or cur
        fx = LIGHT_FX.get(cur)
        if fx and not s.get("cutaway"):
            got = s.get("particles") or []
            got = [got] if isinstance(got, str) else list(got)
            if fx not in got:
                s["particles"] = got + [fx]


def recap_cutaways(shots, cast):
    """The recap (from the charger Reel the user sent, 2026-12-04: "a driving bed, an outlet robot, a cooling tower,
    your own personal electrician" - a quick cut back to each): a script line whose beats name 2+ things that were
    on screen earlier gets each of those beats as a cutaway to that thing. Her own lines only; a beat that already
    shows something keeps it."""
    seen, groups = [], {}
    _split_lists(shots, cast)
    for k, s in enumerate(shots):
        g = s.get("beat_group")
        groups.setdefault(g if g is not None else ("solo", k), []).append(k)
    done = 0
    order = sorted(groups.items(), key=lambda kv: kv[1][0])
    for _, ks in order:
        names = {}
        for k in ks:
            s = shots[k]
            if s.get("speaker") or s.get("cutaway") or s.get("events"):
                continue
            ws = {re.sub(r"s$", "", w) for w in re.findall(r"[a-z]+", str(s.get("line_src") or s.get("line") or "").lower())}
            hit = [t for t in seen if re.sub(r"s$", "", t.split("_")[-1]) in ws]
            if len(hit) == 1:
                names[k] = hit[0]
        if len(set(names.values())) >= 2:
            for k, t in names.items():
                shots[k]["cutaway"] = t.replace("_", " ")
                done += 1
        for k in ks:                              # what's been on screen up to here
            for e in shots[k].get("events") or []:
                who = e.get("who")
                if e.get("do") in ("appear", "enter", "hold", "crash_in", "fall", "fly_by") and \
                        (cast.get(who) or {}).get("type") == "thing" and who not in seen:
                    seen.append(who)
    return done


def _split_lists(shots, cast):
    """A beat that lists two earlier things ("a binder clip, an outlet robot,") is cut at its commas, so each thing
    gets its own quick cut (the same beat group: the voice is shared out by words as for any beat)."""
    things = {re.sub(r"s$", "", w.split("_")[-1]) for w in cast}
    k = 0
    while k < len(shots):
        s = shots[k]
        text = str(s.get("line") or "")
        parts = [p.strip() for p in re.split(r"(?<=,)\s+", text) if p.strip()]
        if len(parts) >= 2 and not s.get("events") and not s.get("cutaway") and not s.get("speaker")                 and not s.get("line_src")                 and sum(any(re.sub(r"s$", "", w) in things for w in re.findall(r"[a-z]+", p.lower())) for p in parts) >= 2:
            shots[k:k + 1] = [dict(s, line=p) for p in parts]
            k += len(parts)
            continue
        k += 1


def gadgets(shots, cast):
    """Invented machines stand beside her (stock_props.gadget picks the model): one the script brings on ("+sauce_o_matic")
    arrives there, and one that only got its name sign ("[label: MOO-3000]") is brought on. A new one takes the place of
    the one before."""
    import stock_props
    key = lambda w: re.sub(r"_(?:v?\d+k?|machine|device)\b", "", w)
    speaking = {s.get("speaker") for s in shots}
    now = None                                             # the gadget on stage
    for i, s in enumerate(shots):
        evs = s.get("events") or []
        mine = [e for e in evs if e.get("do") not in ("vanish", "exit") and e.get("who") not in speaking
                and (cast.get(e.get("who")) or {}).get("type") == "thing" and stock_props.gadget(e["who"])]
        if any(e.get("do") == "hold" for e in mine) or s.get("cutaway"):
            continue
        new = mine[0]["who"] if mine else None
        if not new and not s.get("phone") and not s.get("stroll") and not s.get("seat"):
            for h in s.get("hud") or []:
                w = re.sub(r"[^a-z0-9]+", "_", str(h.get("text") or "").lower()).strip("_")[:40]
                if h.get("kind") == "label" and stock_props.gadget(w):
                    new = next((c for c in cast if key(c) == key(w)), w)
        if any(e.get("who") == now and e.get("do") in ("vanish", "exit") for e in evs):
            now = None
        if not new:
            continue
        s["events"] = [e for e in evs if e not in mine]
        if now and key(new) == key(now):
            continue                                       # its sign again: it's still there
        if now:
            s["events"].append({"who": now, "do": "vanish"})
        cast[new] = {**(cast.get(new) or {}), "type": "thing", "looks": (cast.get(new) or {}).get("looks")
                     or new.replace("_", " "), "gadget": True}
        s["events"].append({"who": new, "do": "appear", "kind": "thing"})
        if s.get("camera") not in ("medium", "wide", "selfie", "pov", "fisheye"):
            s.update(camera="medium", move="static")
        now = new


def place_objects(shots, cast):
    """Things the visual plan brings on ("+bag appear object"): a demo model beside her (blender_cast sizes it DEMO_H
    and frames her with it) instead of an arrival's spot - production 2026-12-04, "Why did everyone love cheese on a
    banana?": planned things landed small and far behind her. Two on stage at once go on her two sides."""
    import propwords as PW
    from visual_plan import is_furniture
    furn = {w for w, i in (cast.items() if isinstance(cast, dict) else ())
            if isinstance(i, dict) and i.get("type") != "person" and not i.get("actor") and is_furniture(w)}
    furn = {w for w in furn if any(e.get("who") == w and e.get("kind") == "thing" and e.get("do") == "appear"
                                   for s in shots for e in s.get("events") or [])}
    for s in shots:          # the set's own furniture is never a thing beside her (a talk show desk landed on her)
        if furn and s.get("events"):
            s["events"] = [e for e in s["events"] if e.get("who") not in furn]
    for w in furn:
        cast.pop(w, None)
    speaking = {x.get("speaker") for x in shots if x.get("speaker")}
    side_of = {}                                   # who -> the side it stands on while it's on stage
    for s in shots:
        for e in s.get("events") or []:
            who = e.get("who")
            info = cast.get(who) if isinstance(cast, dict) else None
            if not isinstance(info, dict):
                continue
            if e.get("do") in ("vanish", "exit"):
                side_of.pop(who, None)
                continue
            if (e.get("kind") != "thing" or e.get("do") != "appear" or info.get("actor")
                    or who in speaking):
                continue                           # someone who speaks (a regular the plan brought on) isn't a demo
            info["type"], info["demo"] = "thing", True
            if e.get("to"):
                continue
            me = s.get("_xy") or [0.0, 0.0]
            side = -1.0 if me[0] > 0.3 else 1.0
            if side in side_of.values():
                side = -side                       # the other one is there already
            side_of[who] = side
            e["to"] = [round(me[0] + side * 1.15, 2), round(me[1] + 0.3, 2)]
            if s.get("action") == "point" and not s.get("at"):
                s["at"] = e["to"]


def point_at_things(shots, cast):
    """"[point]" on a later line about a thing that stands on stage aims at it (it pointed out front, past the thing)."""
    there, where = {}, None                        # who -> where it stands, the latest one last
    for s in shots:
        if s.get("set") and s["set"] != where:
            there, where = {}, s["set"]
        for e in s.get("events") or []:
            there.pop(e.get("who"), None)          # gone, moving, in her hand - or somewhere new
            if e.get("do") == "appear" and e.get("to") and not e.get("cutaway") and (cast.get(e.get("who")) or {}).get("type") != "person":
                there[e["who"]] = e["to"]
        if s.get("action") != "point" or s.get("at") or not there:
            continue
        said = " ".join(x.get("line") or "" for x in shots if x is s or s.get("beat_group") is not None
                        and x.get("beat_group") == s["beat_group"])
        at = next((to for who, to in reversed(there.items()) if named_in(who, said)), None)
        if at is None and re.search(r"\b(it|it's|its|this|that|that's|these|those|here|there)\b", said, re.I):
            at = list(there.values())[-1]
        if at is not None:
            s["at"] = at


# One steady camera per script line (production 2026-12-07, "Why does her sauce taste better than mine?": brain rot
# cut every 2 words and every beat got a different angle - wide, shake, dramatic, close-up, side in 3 seconds; high /
# tiny / side shots landed mid-sentence; the user: "the camera angles should be adjusted"). Like the reference Reels:
# a camera holds 1.5-3 s; inside a line the beats only punch in and out (medium <-> close-up <-> dramatic) from the
# same side; far or odd angles only where a line starts, and not on two lines in a row.
LINE_CYCLE = ("waist", "closeup", "medium")     # a line that would open like the line before: the first other one
ANGLES = ("wide", "low")                          # every ANGLE_EVERY lines one of these (in turn) opens the line
ANGLE_EVERY = 3
PUNCH = ("waist", "closeup", "dramatic")        # waist up is the talking shot (the user's pick, 2026-12-07)
LINE_START_ONLY = {"side", "high", "low", "tiny", "wide", "silhouette", "back", "macro", "top", "worm", "dutch",
                   "lead"}
FAR = {"wide", "tiny", "high", "top"}    # she's small in these: one beat, then the line cuts in to her
HOLD_WORDS = 8        # a camera holds at least this many words (~2.7 s) before the line cuts to another framing
                      # (4 = a new framing every ~1.3 s: too fast, the user 2026-12-10); and only once a line
ROOMY = ("wave", "blow_kiss", "clap", "celebrate", "point", "dance", "spin", "stretch", "show_big", "jump",
         "facepalm", "shrug", "bow", "heart_hands", "ta_da", "curtsy", "hold_up", "wave_big", "jazz_hands",
         "air_guitar", "swoon", "overwhelmed", "reach_up", "push", "kick", "tantrum", "march", "boxing", "swim", "flap", "zombie",
        "airplane", "knee_slap", "shake_fist", "disco", "robot", "air_drums",
        "golf", "hula", "lasso", "jump_rope", "rawr", "kayak", "climb", "surf", "tug",
        "surrender", "side_stretch", "squat", "penguin", "jumping_jacks", "dizzy", "karate_chop", "cast_spell",
         "bow_arrow", "arm_circles", "peekaboo",
         "high_five", "shimmy", "gorilla",
         "ballet", "macarena", "raise_roof", "superhero", "pom_poms", "tennis", "trip")
# small hand moves with one framing they read in: too small from further off, the low ones under a close-up's frame
FRAMED = {"finger_poke": "waist", "belly_laugh": "waist", "dust_off": "waist", "loser_l": "closeup"}


MOVE_FACES = {"finger_poke": "blush", "belly_laugh": "happy", "loser_l": "smug", "trip": "surprised"}


def trips(shots):
    """A fall (hers, a co-star's, a guest's) needs room: filmed whole (wide or medium) and still, even where the script
    or the template chose a close camera. She stays down for the rest of her line and is up again at the next line's cut
    (there's no getting up). The Void's moves keep their own face unless the brackets name one ("Ow!" read as happy)."""
    prev = None
    for s in shots:
        if s.get("big") or s.get("action") == "trip":
            s.pop("see_fire", None)            # the blast, the fall is the picture, not what burns
        if any(e.get("do") == "trip" for e in s.get("events") or []) and not s.get("cutaway"):
            s.update(camera=s.get("camera") if s.get("camera") in ("wide", "medium") else "medium", move="static")
        carry = (prev and s.get("beat_group") is not None and s.get("beat_group") == prev.get("beat_group")
                 and not s.get("cutaway") and s.get("speaker") == prev.get("speaker"))
        if carry:
            s.update(action="trip", camera=prev["camera"])
        elif s.get("action") == "trip":
            if s.get("camera") not in ("wide", "medium"):
                s["camera"] = "medium"
        else:
            if s.get("action") in MOVE_FACES and not s.get("_set_expr"):
                s["expression"] = MOVE_FACES[s["action"]]
            prev = None
            continue
        if carry and not s.get("_set_expr"):
            s["expression"] = prev.get("expression")
        elif not s.get("_set_expr"):
            s["expression"] = MOVE_FACES["trip"]
        s["move"] = "static"
        s.pop("to", None)
        s.pop("both", None)                      # a two-shot is filmed across the pair: could be from her feet
        prev = s


def _arrives(s):
    """Something comes on in this shot (a thing leaving needs no framing: a "vanish" kept the cycle's high camera on
    two lines in a row - she was a speck, production feature test 2026-12-10)."""
    return bool(s.get("arrive")) or any(e.get("do") not in ("vanish", "exit") for e in s.get("events") or [])


def _special_cam(s):
    """Shots whose camera means something: the script chose it, a cutaway / shown thing / arrival, a walk, a
    two-shot, a hug or kiss, a seat, a template's own camera."""
    return bool(s.get("_set_cam") or s.get("cutaway") or s.get("expression") in ("wink", "blush", "eyeroll") or s.get("show") or _arrives(s) or s.get("both")
                or s.get("hug") or s.get("kiss") or s.get("seat") or s.get("touch") or s.get("stroll")
                or s.get("action") in catalog.MOVE_ANIMS or s.get("action") in ("hug", "kiss", "lie_down", "sit")
                or s.get("camera") in ("selfie", "pov", "fisheye", "face_off", "lead"))


def steady_cameras(shots):
    groups, order = {}, []
    for k, s in enumerate(shots):
        g = s.get("beat_group")
        g = ("_", k) if g is None else g
        if g not in groups:
            order.append(g)
        groups.setdefault(g, []).append(k)
    far_line, line_cam, turn = -9, None, 0
    for li, g in enumerate(order):
        idx = groups[g]
        prev_cam, held, reframed = None, 0, False
        for n, k in enumerate(idx):
            s = shots[k]
            words = len(str(s.get("line") or "").split())
            if _special_cam(s):
                if n == 0 and s.get("camera") in LINE_START_ONLY and not s.get("_set_cam") and _arrives(s) \
                        and not s.get("cutaway") and li - far_line < 2:
                    s["camera"] = "medium"               # an arrival framed from far, but not two far lines running
                    if s.get("move") in ("orbit", "pull_out"):
                        s["move"] = "static"
                elif n == 0 and s.get("camera") in LINE_START_ONLY:
                    far_line = li
                prev_cam, held = s.get("camera"), words
                continue
            cam = s.get("camera") or "waist"
            if cam == "medium" and s.get("action") not in ROOMY:
                cam = "waist"                            # talking: waist up, her face in the top third
            if n == 0:
                if cam in LINE_START_ONLY:
                    if li - far_line < 2 or li == 0:
                        cam = "waist"                    # not two far / odd angles on lines in a row
                    else:
                        far_line = li
                elif s.get("move") == "orbit" and cam in PUNCH:
                    s["move"] = "static"
                if s.get("move") == "pull_out":
                    s["move"] = "static"                 # a pull-out ended with her a speck (2026-12-11)
                # waist / closeup / medium / dramatic are all straight-on at her: a video of only those looked like
                # one long shot (production 2026-12-08, a stomach video). Every ANGLE_EVERY lines opens on a really
                # different view, and two lines in a row never open on the same framing
                if li and cam not in LINE_START_ONLY and li - far_line >= ANGLE_EVERY:
                    cam = ANGLES[turn % len(ANGLES)]
                    turn, far_line = turn + 1, li
                elif cam == line_cam and li:
                    cam = next(c for c in LINE_CYCLE if c != line_cam)
                if cam != s.get("camera") and s.get("move") in ("orbit", "pull_out"):
                    s["move"] = "static"
            elif prev_cam == "macro":
                cam = "closeup"                          # the eyes are a flash, not a whole line (production
                s["move"] = "static"                     # 2026-12-10: three beats of eyes through a header)
            elif prev_cam and prev_cam not in FAR and (held < HOLD_WORDS or reframed):
                cam = prev_cam                           # too soon for a new framing: the same camera carries on
                s["move"] = "static"
            else:
                choices = [c for c in PUNCH if c != prev_cam] if prev_cam in PUNCH else ["waist"]
                cam = cam if cam in choices else choices[0]
                if s.get("move") not in ("static", "push_in"):
                    s["move"] = "static"
            if cam != prev_cam:
                held = 0
                reframed = reframed or n > 0
            if cam in ("closeup", "dramatic", "waist", "macro") and s.get("action") in ROOMY:
                cam = "medium"                           # a wave or a clap needs her hands in the frame
            cam = FRAMED.get(s.get("action"), cam)
            if prev_cam == cam and n:
                s["move"] = "static"                     # an unseen cut: no move restarting mid-sentence
            s["camera"] = cam
            if n == 0:
                line_cam = cam
            prev_cam, held = cam, held + words


# ----------------------------------------------------------------------------- things grow / shrink, big events
# The user (2026-12-11, "Why is he called a femboy?"): the script said the shadow grows and it didn't - "things like
# this should actually happen", e.g. "A giant wave engulfed the city". These passes turn such words into events.
GROW_RX = re.compile(r"\b(grows?|growing|grew|grown|gets? (?:bigger|huge|massive)|getting bigger|swell(?:s|ed|ing)?|"
                     r"expand(?:s|ed|ing)?)\b(?! up)", re.I)
SHRINK_RX = re.compile(r"\b(shrinks?|shrinking|shrank|shrunk|gets? (?:smaller|tiny)|getting smaller)\b", re.I)
RISE_RX = re.compile(r"\b(?:ris(?:es|ing)|rose|(?:lift|tak)(?:s|es|ing) off|lifted off|took off|(?:goes|going|went|floats|floating|floated) up)\b", re.I)
FLYERS = {"balloon", "rocket", "helicopter", "plane", "airplane", "kite", "drone", "ufo", "spaceship", "airship", "lantern", "bubble", "butterfly",
          "bird", "pigeon", "bee", "dragon", "jetpack", "hoverboard", "umbrella"}
GROW_BIG = re.compile(r"\b(fill(?:s|ed|ing)? (?:up )?the (?:whole |entire )?\w+|giant|enormous|"
                      r"massive|huge|twice|double)\b", re.I)
SHRINK_TINY = re.compile(r"\b(tiny|mouse|ant|pocket|teeny|itty)\b", re.I)
MAX_GROWS = 3


def _rises(text):
    """Who lifts off in these words ("the balloon rises" -> "balloon", "it's rising!" -> "it"), or None: a question, a maybe, long ago."""
    for m in RISE_RX.finditer(text):
        before, after = text[:m.start()].replace("\u2019", "'"), text[m.end():]
        if "?" in text or NOT_YET.search(before) or _figure(before, after) or LONG_AGO.search(text) or re.search(r"\bof (?:\w+ )?\w+\s*$", before) \
                or re.match(r" (?:in (?:flames|smoke|price)|(?:my|your|his|her|the|a|this|that|its)\b)", after, re.I):
            continue
        return _singular(_subject(re.sub(r"\bit(?:'s)?\s*$", "itself ", before, flags=re.I)).replace("itself", "it"))
    return None


def grow_shrink(shots, cast):
    """A line that says a cast member on stage grows / shrinks gets a grow / shrink event for them (named by a word
    of their name, else "it" when only one is on stage). Factor: x1.8 (x3 "fills the room", "giant"), x0.5
    (x0.3 "tiny"). "It's rising!" lifts a thing that flies (FLYERS). Her own growing ("I grew up") is left alone."""
    on, n, done, held = [], 0, set(), {w for w, c in (cast or {}).items() if (c or {}).get("held")}
    full = False                                     # a building was full screen: "it" may be that one (only_full_screen)
    for s in shots:
        full = full or bool(s.get("cutaway") and s.get("cut_close"))
        for e in s.get("events") or []:
            if e.get("cutaway"):
                continue
            if e.get("do") == "hold":
                held.add(e.get("who"))
            if e.get("do") in ON_VERBS and e.get("who") not in on:
                on.append(e.get("who"))
            elif e.get("do") in OFF_VERBS and e.get("who") in on:
                on.remove(e.get("who"))
        text = str(s.get("line") or "")
        grow, shrink, rise = _says(GROW_RX, text), _says(SHRINK_RX, text), None
        if RISE_RX.search(text):                         # (the whole line decides: "goes up | in flames")
            g = s.get("beat_group")
            rise = _rises(" ".join(str(x.get("line") or "") for x in shots if g is not None and x.get("beat_group") == g) or text)
        if n >= MAX_GROWS or not (grow or shrink or rise) or not on:
            continue
        low = text.lower()
        named = [w for w in on if any(len(p) >= 3 and re.search(rf"\b{re.escape(p.rstrip('s'))}s?\b", low)
                                      for p in str(w).split("_"))]
        who = named[0] if named else (on[-1] if len(on) == 1 and not full and re.search(r"\b(it|its|it's)\b", low) else None)
        g = s.get("beat_group")
        if not who or (g, who) in done or any(e.get("who") == who for e in s.get("events") or []):
            continue
        if rise:
            own = {_singular(w) for w in str(who).split("_")}
            if not FLYERS & own or who in held or ("up", who) in done or rise not in own | {"it"}:
                continue                                 # (the dough and the prices rise too)
            done.add(("up", who))
            s.setdefault("events", []).append({"who": who, "do": "rise"})
            if s.get("camera") in CLOSE_CAMS and not s.get("_set_cam"):
                s["camera"] = "medium"                   # (it's beside her)
            done.add((g, who))
            n += 1
            continue
        if grow:
            fac = 3.0 if GROW_BIG.search(text) else 1.8
        else:
            fac = 0.3 if SHRINK_TINY.search(text) else 0.5
        s.setdefault("events", []).append({"who": who, "do": "grow" if grow else "shrink", "factor": fac})
        if grow and not s.get("_set_cam"):
            s["camera"], s["move"] = "wide", "pull_out"     # (a side camera stood inside the grown dragon's leg)
        done.add((g, who))
        n += 1
    return shots


# shot "big": blender_events draws it. Checked on the whole script line, one a video.
BIG_EVENTS = [
    ("wave", re.compile(r"\b(tsunami|tidal wave|(?:giant|huge|massive|big|monster) wave|engulf(?:s|ed|ing)?|"
                        r"flood(?:s|ed|ing)?(?! of)|under ?water now)\b", re.I)),
    ("quake", re.compile(r"\b(earthquake|quake|(?:ground|floor|earth|everything|building) (?:is |was |starts? |started |begins? |began )?(?:to )?"
                         r"(?:shak(?:es?|ing)|shook|trembl(?:es?|ed|ing)|rumbl(?:es?|ed|ing)))\b", re.I)),
    ("meteor", re.compile(r"\b(meteor(?:ite)?s?|asteroids?|fireball|f[ae]ll(?:s|ing)? from the sky)\b", re.I)),
    ("blast", re.compile(r"\b(explo(?:de|des|ded|ding|sion)(?! of)|blows? up|blew up|ka-?boom)\b", re.I)),
    ("blackout", re.compile(r"\b(blackout|power (?:just |suddenly |all )?(?:goes|went|is) out|power cut|"
                            r"lights? (?:just |suddenly |all |flicker(?:s|ed)? and (?:then )?)?(?:go|goes|went|are) (?:out|off)|"
                            r"pitch black|(?:everything|it all) (?:goes|went) dark)\b", re.I)),
]
NOT_YET = re.compile(r"\b(could|might|may|can|not|never|n't)\s+(?:\w+\s+){0,1}$", re.I)   # "could explode any day"
BIG_SFX = {"wave": "whoosh", "quake": "stomp", "meteor": "boom", "blast": "boom", "blackout": "click"}
BUILT = ("wave", "meteor", "blast")
UNDER_THE_SKY = ("wave", "meteor")
# an old fact, a wish, a habit ("An asteroid killed the dinosaurs", "if the lights go out", "popcorn explodes at 180 degrees")
LONG_AGO = re.compile(r"\b(?:1\d{3}|20[0-2]\d)\b|\bdinosaurs?\b|\b(?:years|centuries|decades) ago\b|\bancient\b", re.I)
ONLY_IF = re.compile(r"\b(?:if|whenever|every time|unless|imagine|dream\w*|pretend)\b[^.!?\u2026]*$|\b(?:nothing|nobody|no one) (?:\w+ )?$|"
                     r"(?<!oh )\b(?:no|without) (?:an? )?$", re.I)
PAST = re.compile(r"ed\b|\b(?:went|blew|shook|was|were)\b", re.I)
AS_A_RULE = re.compile(r"^\s*(?:at \d|(?:in|on|with|into) (?:(?:my|your|the|their|his|her) )?(?:mouth|tongue|face|head|brain|mind)\b)", re.I)
WEATHER_FALLS = {"snow", "rain", "hail", "snowflakes", "raindrops", "leaves", "ash", "water", "confetti"}
NOT_HAPPENING = re.compile(r"\b(?:before|until|till|(?:about|going|threaten\w*|want\w*|ready|supposed) to|gonna) (?:\w+ )?$", re.I)
LIQUID = re.compile(r"\b(?:water|rivers?|seas?|oceans?|rain|lakes?|dam|tides?|waves?|storm|pipes?|juice|milk|lava|soup|coffee|"
                    r"tea|beer|wine|slime)\b", re.I)
FLOODABLE = re.compile(r"\b(?:streets?|city|cities|towns?|villages?|houses?|home|rooms?|basement|kitchen|bathroom|school|valley|"
                       r"land|island|cafe|shop|store|office|buildings?|highway|roads?|tunnel|subway|apartment|garage|factory|"
                       r"fields?|bridge|planet|earth)\b", re.I)
THE_FLOOD = re.compile(r"\b(?:an?|the|this|that|another)\s+(?:(?:great|flash|big|huge|massive|biblical|sudden|whole|first)\s+)?$", re.I)
BLEW_UP_NOT = re.compile(r"^\s*(?:in popularity|on (?:the internet|tiktok|twitter|youtube|instagram|social)|online|at (?:me|him|her|us)\b|"
                         r"(?:my|your|his|her) (?:mind|phone|inbox)|with (?:joy|laughter|anger|rage|messages|notifications))", re.I)
COPULA = re.compile(r"\s*(?:\b(?:is|are|was|were)|'s|'re)\s+(?:(?:an?|the)\s+)?(?:(?:total|complete|real|absolute|whole)\s+)?$", re.I)
INTO_HER = re.compile(r"^\s*(?:(?:in|into|back|through|over)\b\s*)?(?:(?:my|your|her|his|the|our)\s+)?([a-z]+)", re.I)


def _happens(kind, word, before, after):
    """Does it really happen here? before / after = the rest of the script line round the word ("my brain explodes",
    "oxytocin floods in", "before I explode": no)."""
    before, word = before.replace("\u2019", "'"), word.lower()
    if NOT_YET.search(before) or _figure(before, after) or LONG_AGO.search(f"{before} {after}") or ONLY_IF.search(before) \
            or AS_A_RULE.match(after) or re.search(r"\bwhen\b[^.!?\u2026]*$", before, re.I) and not PAST.search(word) \
            or "sky" in word and _subject(before) in WEATHER_FALLS:
        return False
    cop = COPULA.search(before)
    if cop and _subject(before[:cop.start()]) in FIGURE_SUBJECTS:
        return False                      # "my social life is a total blackout"
    if kind == "blast":
        return not (_subject(before) in FIGURE_SUBJECTS or NOT_HAPPENING.search(before) or BLEW_UP_NOT.match(after))
    if kind == "blackout":
        return not re.search(r"\b(?:social|media|news|emotional|mental|digital|dating)\s$", before, re.I)
    if word.startswith(("flood", "engulf")):
        if word in ("flood", "floods") and THE_FLOOD.search(before):
            return True
        # the water floods, or the street is flooded ("memories come flooding back", "oxytocin floods your brain": no)
        into, who = INTO_HER.match(after), _subject(before)
        what = into.group(1).lower() if into else ""
        if word.startswith("engulf"):
            return bool(LIQUID.fullmatch(who))
        return bool(LIQUID.fullmatch(who) or FLOODABLE.fullmatch(who) or FLOODABLE.fullmatch(what) or LIQUID.fullmatch(what))
    return True


def _event_of(line, allowed):
    """(kind, where its words end) of the first big event that really happens in a whole script line, or None."""
    for kind, rx in BIG_EVENTS:
        for m in rx.finditer(line) if kind in allowed else ():
            asked = re.match(r"[^.!?\u2026]*\?(?!!)", line[m.end():])                # "Is that the Great Flood?"
            if not asked and not NEGATION.search(line[:m.start()]) and _happens(kind, m.group(0), line[:m.start()], line[m.end():]):
                return kind, m.end()
    return None


def big_events(shots, cast=None, set_name="", title="", calm=False):
    """Wave / tsunami / flood, earthquake, meteor, explosion, blackout from a line's words -> shot "big" on the beat that says it
    (+ its sound unless the beat has one; a quake shakes the camera, a blast too; a blackout stays dark to the end of the line and
    the next line has the lights on again). One a video; waves and meteors only under the sky; a calm or serious video only goes dark."""
    import autopick
    if any(s.get("big") for s in shots):
        return shots
    sets = catalog.all_sets()
    quiet = calm or autopick.is_grim(title)
    seen = set()
    for s in shots:
        g = s.get("beat_group")
        if g is not None and g in seen:
            continue
        seen.add(g)
        line = [x for x in shots if x.get("beat_group") == g] if g is not None else [s]
        sky = _indoor(s.get("set") or set_name, sets) is False             # (no "set" = the video's own)
        here = {k for k, _ in BIG_EVENTS if sky or k not in UNDER_THE_SKY} - ({"wave"} if (s.get("set") or set_name) in NO_WAVE else set())
        found = _event_of(" ".join(str(x.get("line") or "") for x in line), {"blackout"} if quiet else here)
        if not found:
            continue
        kind, end = found
        for s in line:                     # the beat that says its last word ("the power goes | out")
            end -= len(str(s.get("line") or "")) + 1
            if end < 0:
                break
        k = next(i for i, x in enumerate(shots) if x is s)
        s["big"] = kind
        rx = dict(BIG_EVENTS)[kind]
        if rx.search(str(s.get("cutaway") or "")):       # a stand-in rock cutaway hid the meteor itself
            s.pop("cutaway")
        for e in list(s.get("events") or []):            # ...and a demo "meteor" beside her
            info = (cast or {}).get(e.get("who")) or {}
            if info.get("demo") and rx.search(str(e.get("who")).replace("_", " ")):
                s["events"].remove(e)
                if not any(x.get("who") == e.get("who") for t in shots for x in t.get("events") or []):
                    (cast or {}).pop(e.get("who"), None)
        if kind in BUILT and not s.get("_set_cam"):
            s["camera"] = "wide"      # far enough to see it happen (a medium shot cut the explosion off, 2026-12-15)
        if not s.get("sfx"):
            s["sfx"], s["sfx_auto"] = BIG_SFX[kind], True
        if kind in ("quake", "blast", "meteor"):
            s["move"] = "shake"
        if kind == "quake":
            s["particles"] = list(dict.fromkeys(list(s.get("particles") or []) + ["dust"]))
        if kind == "blackout":
            s["light"] = "blackout"
            rest = [x for x in shots[k + 1:] if x.get("beat_group", None) == g and g is not None]
            for x in rest:
                x["light"] = "blackout"
            j = k + 1 + len(rest)
            if j < len(shots) and not shots[j].get("light"):
                shots[j]["light"] = "lights_on"
        break
    return shots


# ------------------------------------------------------------------ Party chaos: everyone dances
# (an eggnog Reel the user sent, 2026-12-12: the whole family dancing in the background the whole video)
PARTY_DANCES = ["dance", "groove", "shimmy", "disco", "raise_roof", "hula", "penguin", "macarena"]


def party(shots):
    """Every shot is a party: the main characters who aren't talking dance ("listen"), her idle beats dance two
    times in three (never the hook), and Blender lets the cast people dance whenever they aren't talking."""
    for k, s in enumerate(shots):
        s["party"] = True
        if any(e.get("do") in ("fling", "tip_over") for e in s.get("events") or []) and not s.get("_set_cam"):
            s["camera"], s["move"], s["_set_cam"] = "wide", "static", True   # the chaos needs the room in frame
        s.setdefault("listen", PARTY_DANCES[k % len(PARTY_DANCES)])
        if k and k % 3 and s.get("action") in (None, "idle") and not s.get("cutaway") \
                and s.get("speaker") in (None, "", "main"):
            s["action"] = PARTY_DANCES[(k + 3) % len(PARTY_DANCES)]

