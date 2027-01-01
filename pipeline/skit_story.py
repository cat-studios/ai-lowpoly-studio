"""
Skits: the words a story is made of, and the code that makes any story filmable. Plain Python: the writer, the job, Blender and the
sound maker all read it.

    PLACES ... SONGS  the words; an AI picks from them, the rooms, things, scenes and sounds are built against them
    mend              any story, however broken -> one that can be filmed, and notes about what was changed
    shape_of          a story as a shape of skit_beats, so its clock, voices, captions and encoder work as they are
    moments           when the event and the act of a scene happen: seen and heard, so written once, here
    scene_cues, passages, story_cues, scene_cuts, turn_of   the sound effects, the sudden pictures and the song's turn, made from those moments

    STORY = {"title", "idea", "song", "seed": int, "characters": [id, id], "cover": number of a scene, from 1, "scenes": [SCENE],
             "weak": bool, "why", "typed": True (only when the user has changed the lines), "couple": True (only when they are one),
             "texts": True (only when they text each other)}
    SCENE = {"place", "light", "view", "a": {"pose", "mood", "act"} or None, "b": the same or None (= not there),
             "things": [up to 2 {"name", "looks", "size", "alive", "at", "text"}], "event", "beyond": place or None,
             "lines": [{"who": "a" or "b", "say"}], "touch": {"do", "by": "a" or "b"} (only in a scene of its own: no lines, no things)}

A story with "texts": they text each other from two rooms, one of them in each picture with the phone in the hands (`texting`), and every line is
a message that is also read aloud. The scenes at the end that have both are the turn: they were close all along, and talk like in any story.

A solo is a story with one id in "characters": only "a" plays and says every line, "b" is always None. Nobody to touch or to text. The functions of
`mend` know it by `cast`, who can be in a scene: "ab", or "a" in a solo.
"""
import copy
import itertools
import re
import textwrap
import unicodedata

import skit_beats as B

# ---- the words
PLACES = {
    "living_room": {"hint": "a couch, a window, a small table", "poses": ("stand", "sit", "in_box"), "inside": True},
    "bedroom": {"hint": "a bed, a window, a night table", "poses": ("stand", "bed", "in_box"), "inside": True},
    "kitchen": {"hint": "a table to stand behind, cupboards, a window", "poses": ("stand", "counter", "in_box"), "inside": True},
    "office": {"hint": "a desk to stand behind, a window, shelves", "poses": ("stand", "counter", "in_box"), "inside": True},
    "hallway": {"hint": "the front door, a small table", "poses": ("stand", "in_box"), "inside": True},
    "street": {"hint": "houses, a pavement, a lamp", "poses": ("stand", "in_box"), "inside": False},
    "garden": {"hint": "grass, bushes, a fence, sky", "poses": ("stand", "in_box"), "inside": False},
    "space": {"hint": "stars, grey ground of a small planet", "poses": ("stand", "in_box"), "inside": False},
}
LIGHTS = {
    "day": "bright and friendly", "cosy": "warm lamp light", "evening": "low orange sun", "night": "blue, moonlight",
    "dark": "almost black, only faces and things can be made out",
}
VIEWS = {
    "both": "a on the left and b on the right", "close_a": "the face of a", "close_b": "the face of b",
    "one_a": "the whole of a, alone in the picture", "one_b": "the whole of b, alone in the picture",
    "thing": "only the things, nobody in the picture; a line is a voice from off screen",
}
POSES = {
    "stand": "on their feet", "sit": "on the couch, a blanket over the lap", "bed": "in bed, under the blanket",
    "counter": "standing behind a table", "in_box": "in a cardboard box, seen from the chest up",
}
MOODS = {
    "flat": "no expression at all", "soft": "a small warm smile", "happy": "beaming", "pleading": "big begging eyes",
    "cuddly": "eyes closed, blissful", "huffy": "offended", "shocked": "frozen, eyes wide open", "asleep": "eyes closed, mouth a little open",
    "amazed": "sparkling eyes, mouth open", "scared": "small eyes, shrinking back",
}
ACTS = {
    "talk": "only talks or listens", "wave": "waves a hand", "point": "points at the first thing, else to the side",
    "hands_up": "throws both hands up", "hop": "a small hop of joy", "nod": "nods", "shake_head": "shakes the head",
    "think": "a hand on the chin", "shrug": "shrugs", "hold": "holds the first thing in both hands", "look_away": "turns the head away",
    "walk_in": "walks into the picture", "walk_off": "walks out of the picture",
    "text": "writes on the phone",
}
_IN_PLACE = tuple(a for a in ACTS if a not in ("hop", "walk_in", "walk_off", "text"))
CAN = {
    "stand": {"acts": tuple(ACTS), "views": tuple(VIEWS)},
    "sit": {"acts": (*_IN_PLACE, "text"), "views": tuple(VIEWS)},
    "bed": {"acts": _IN_PLACE, "views": ("both", "close_a", "close_b", "thing")},       # one alone would be a picture of a blanket
    "counter": {"acts": _IN_PLACE, "views": tuple(VIEWS)},
    "in_box": {"acts": _IN_PLACE, "views": tuple(VIEWS)},
}
EVENTS = {                  # "thing" = the first thing of the scene
    "none": "nothing happens",
    "appear": "the thing fades in, sparkling", "drop": "the thing falls from above and lands", "grow": "the thing gets much bigger",
    "shrink": "the thing gets tiny", "multiply": "the thing becomes many", "shake": "the thing trembles", "roll_in": "the thing comes in from the side",
    "fly_off": "the thing flies up and away", "vanish": "the thing is gone at once", "pop_up": "the thing is there at once",
    "swallow": "the first thing swallows the second", "open": "the front door opens (hallway), `beyond` is behind it",
    "close": "the front door closes (hallway), `beyond` was behind it",
    "lights_off": "the light goes out: `light` before, dark after", "lights_on": "the light goes on: dark before, `light` after",
    "rain": "it rains (outside, all the time)", "snow": "it snows (outside, all the time)", "confetti": "confetti falls", "hearts": "hearts float up",
}
SPOTS = {
    "beside": "on the floor at the right of both", "between": "on the floor between them", "table": "on the table (only inside)",
    "floor": "on the floor in front of them", "hands": "in the hands of who holds it", "behind": "behind them, in the middle", "in": "half in the first thing, looking out of it (only the second)",
    "window": "outside, looking in at the window (only inside)",
}
SIZES = {"hand": .22, "small": .35, "normal": .7, "big": 1.3, "giant": 2.4}      # metres of the largest side
TOUCHES = {                 # what the page says; `by` does it to the other one
    "hug": "They hug", "kiss": "They kiss", "cheek_kiss": "{by} kisses {other} on the cheek", "pat": "{by} pats {other} on the head",
    "boop": "{by} boops {other} on the nose", "hold_hands": "They hold hands", "high_five": "They give each other a high five",
    "lean": "They lean on each other",
}
KISSES = {"kiss", "cheek_kiss"}                         # only for a couple
WARM = KISSES | {"hug", "lean"}                         # these bring hearts
SONGS = {
    "sneaky": "tiptoe, minor", "happy": "bouncy, major", "dreamy": "slow and floating", "silly": "wobbly and proud",
    "grand": "a tiny orchestra that takes itself far too seriously",
}
# The makers (wood, slide, thud, vibe, boop, cling, air) are explained above SOUNDS in skit_beats. `long` = seconds, from the cue
STORY_SOUNDS = {
    "s_appear": "sparkles: vibe 84, 88, 91 (1.0), .07 s apart",
    "s_drop": "something falls: slide(1100, 330, .4)",
    "s_thud": "it lands: thud(90, .3)",
    "s_grow": "it gets bigger: slide(220, 660, long)",
    "s_shrink": "it gets smaller: slide(880, 294, long)",
    "s_pop": "it is there: boop(700)",
    "s_shake": "it trembles: cling 2300, 2390, 2480 round and round, .08 s apart, for long",
    "s_roll": "it comes rolling: noise under 300 Hz with 30 % tremolo at 7 Hz, for long, fades .1 in and .2 out",
    "s_fly": "it flies off: slide(400, 1600, long)",
    "s_vanish": "it is gone: boop(1300), then boop(900) .06 s later",
    "s_swallow": "gulp: slide(500, 160, .2), then thud(110, .2) .2 s later",
    "s_switch": "light switch: wood(1900), then wood(1300) .03 s later",
    "s_confetti": "party: boop(900), then vibe 79, 84 (.8) .08 s apart",
    "s_hearts": "warm: vibe 76, 79, 84 (1.2), .12 s apart",
    "s_wave": "a wave: slide(500, 700, .12), slide(700, 500, .12)",
    "s_point": "a finger: slide(500, 900, .12)",
    "s_hop": "a hop: slide(420, 820, .18)",
    "s_land": "feet after the hop: thud(120, .2)",
    "s_shock": "oh no: vibe 63 and 57 (.7) together",
    "s_turn": "a head turns: slide(600, 420, .1)",
    "s_kiss": "a tiny pop: boop(1500)",
    "s_boop": "a finger on a nose: boop(1000)",
    "s_clap": "two hands: noise 800-5000 Hz, gone in a moment",
    "s_text": "a message: boop(820)",
    "s_end": "the last joke has landed: vibe 72, 76, 79, 84 (1.4), .09 s apart",
}
# what sounds in real life is a recording of sfx.py (assets/sfx/real). Its loudest moment lies on the cue's time
RECORDED = {
    "step_wood": "a footstep indoors", "step_stone": "a footstep on tiles or the pavement", "step_grass": "a footstep in the garden",
    "step_gravel": "a footstep on a small planet", "door_open": "handle, latch and hinge", "door_close": "the door falls shut",
    "cloth": "two who hug", "amb_rain": "rain, for long", "amb_gale": "the wind in the snow, for long",
}
FLOORS = {"kitchen": "step_stone", "street": "step_stone", "garden": "step_grass", "space": "step_gravel"}        # the others: wood
# How a joke works. The jobs in order: every story does all of them
ENGINES = {
    "person": {"name": "a thing treated as a person", "jobs": {
        "setup": "a small everyday thing gets human feelings, and one of them takes that seriously",
        "step_1": "they are considerate to it", "step_2": "it gets what a person would get", "step_3": "now they give things up for it",
        "turn": "for a moment it really behaves like a person", "flip": "the last line shows that one of them had it wrong from the start"}},
    "offers": {"name": "a refusal and ever bigger offers", "jobs": {
        "setup": "somebody wants something, somebody says no", "step_1": "a small offer", "step_2": "an offer that costs something",
        "step_3": "an offer that is far too big", "turn": "the no becomes a yes, for an odd reason",
        "flip": "the last line shows what the deal really was"}},
    "belief": {"name": "a wrong belief defended with logic", "jobs": {
        "setup": "one of them explains something ordinary with a wrong idea", "step_1": "the first proof fits", "step_2": "the second proof fits even better",
        "step_3": "they act on it", "turn": "it turns out to be true, or nearly", "flip": "the last line shows the ordinary reason, too late"}},
    "possibility": {"name": "wants only the possibility", "jobs": {
        "setup": "one of them is thrilled that something might happen", "step_1": "it doesn't happen, which is wonderful too",
        "step_2": "waiting becomes their life", "step_3": "everything else gives way to it", "turn": "it happens",
        "flip": "the last line shows it was never about the thing itself"}},
    "unseen": {"name": "sees what the other can't", "jobs": {
        "setup": "one of them has seen something, the other hasn't", "step_1": "a first sign", "step_2": "a sign that is hard to explain",
        "step_3": "they go and look", "turn": "both see it", "flip": "the last line shows that they are part of it themselves"}},
    "small_win": {"name": "a small win that gets absurd", "jobs": {
        "setup": "something tiny goes well for somebody who did nothing", "step_1": "it goes a little too well", "step_2": "it overtakes the others",
        "step_3": "it is in charge now", "turn": "somebody has to ask it for a favour", "flip": "the last line shows who really lost"}},
}

# ---- what mend promises
SCENES = (8, 13)
LINES = (10, 18)
SECONDS = (30, 65)          # never shorter (the user), whatever the voices do; the real ones may make it longer
WORDS, LETTERS = 9, 54      # of one line: more letters than that are nine very long words
QUIET = 2                   # so many scenes have no line, so many have an event
MANY_PLACES = 4
TEXT = 10                   # letters written on a thing

# ---- when things happen: seconds in the scene
EVENT_AT = .4               # an event that comes before the first line (or has no line to wait for)
AFTER_LINE = .15            # an event between two lines begins this long after the first one ...
REACT = .1                  # ... and the next line waits this long after the event
EVENT_SECONDS = {"appear": .6, "drop": .7, "grow": 1.5, "shrink": 1.2, "multiply": 1.6, "shake": 1, "roll_in": 1.4, "fly_off": 1, "vanish": .3,
                 "pop_up": .3, "swallow": 1, "open": .8, "close": .5, "lights_off": .2, "lights_on": .2, "rain": .2, "snow": .2,
                 "confetti": .8, "hearts": .8}
DROP_LANDS = .6             # the falling thing touches the floor after this part of its event; the rest is the bounce
COPIES = (0, .25, .5, .75)  # multiply: the parts of the event at which another one is there
WALK, STEP = 1.5, .375      # walking in or off; a foot lands every STEP
HURRY = .27                 # the same, off screen from one place to the next
TOUCH, TOUCHING = .4, 1.2   # two who touch begin to move, and are there
TOUCH_SECONDS = 3, 3.5      # such a scene, and when it is the last one
HOP = .5                    # a hop, from the floor to the floor
FIRST_LINE, NEXT_LINE, TAIL = .3, .25, .5       # the pause before a scene's first line, before the others, and after the last one

ARRIVE = {"appear", "roll_in", "pop_up", "open", "lights_off", "lights_on"}       # the lines are about it: it comes before them
WEATHER = {"rain", "snow"}
TO_THE_END = WEATHER | {"confetti", "hearts"}
SUDDEN = {"pop_up", "vanish", "lights_off", "lights_on"}
THING_EVENTS = {"appear", "drop", "grow", "shrink", "multiply", "shake", "roll_in", "fly_off", "vanish", "pop_up", "swallow"}
DOOR_EVENTS = {"open", "close"}
NOT_HELD = {"drop", "grow", "multiply", "roll_in", "pop_up", "swallow"}           # these need the thing to stand somewhere
WIDE_ACTS = {"hold", "walk_in", "walk_off", "text"}                                       # a close view would cut them off


def guess_seconds(say):
    """How long the voices need for a line, roughly (measured on the lines of the first skit)."""
    return round(.2 + .065 * len(say) + .3 * len(re.findall(r"[.!?]+\s", say)), 3)


def seen(scene):
    """The characters that are in the picture."""
    view = scene["view"]
    return [p for p in "ab" if scene[p] and view in ("both", "close_" + p, "one_" + p)]


def texting(scene):
    """One of the two alone, with the phone: the lines are messages."""
    return bool(scene["a"]) != bool(scene["b"]) and (scene["a"] or scene["b"])["act"] == "text"


def _act_of(scene):
    """(who, act) of the act that has a moment of its own: walking counts first, then the order of the lines."""
    who = [p for p in seen(scene) if scene[p]["act"] != "talk"]
    said = [line["who"] for line in scene["lines"]]
    who.sort(key=lambda p: (scene[p]["act"] not in ("walk_in", "walk_off"), said.index(p) if p in said else 9))
    return (who[0], scene[who[0]]["act"]) if who else (None, None)


def _before(scene):
    """The event comes before the first line, not between the first and the second."""
    return scene["event"] in ARRIVE | WEATHER or len(scene["lines"]) < 2


# ---- any text and any value an AI may send
_BRACKET = re.compile(r"https?://\S+|www\.\S+|\[[^\[\]]*\]|\([^()]*\)|\{(?![ab]\})[^{}]*\}", re.I)
_SIGN = re.compile(r"[\[\]()<>*_#|`~\\]|\{(?![ab]\})|(?<!\{[ab])\}")        # what is left over; {a} and {b} stay whole


def clean(text):
    """Words only: no brackets and what is in them, no links, no emoji. The names {a} and {b} may stay."""
    text = str(text) if isinstance(text, (str, int, float)) and not isinstance(text, bool) else ""
    text = text.translate({0x2018: "'", 0x2019: "'", 0x201c: '"', 0x201d: '"', 0x2013: ", ", 0x2014: ", ", 0x2026: "..."})
    text = "".join(" " if c.isspace() else c for c in text
                   if c.isspace() or unicodedata.category(c) not in ("So", "Sk", "Cs", "Cn", "Co", "Cc", "Cf") and c not in "\ufe0f\u20e3")
    before = None
    while text != before:
        before = text
        while text != (less := _BRACKET.sub(" ", text)):        # one bracket may stand in another
            text = less
        text = _SIGN.sub(" ", text)
    text = re.sub(r"\s+([,.!?])", r"\1", " ".join(text.split()))
    return text if any(c.isalnum() for c in text) else ""


def _bad(text):
    from llm_lines import is_explicit, is_hate      # here, not above: Blender reads this file only for the tables
    return is_hate(text) or is_explicit(text)


def _label(text, letters):
    """A short text that isn't spoken, cut between two words."""
    text = textwrap.shorten(re.sub(r"[{}]", "", clean(text)), letters, placeholder="").strip(" ,")
    return "" if _bad(text) else text


def _pick(value, table, default):
    word = re.sub(r"[\s-]+", "_", value.strip().lower()) if isinstance(value, str) else None
    return word if word in table else default


def _short(say):
    """The first whole sentences that fit, "" when not even one does."""
    out = ""
    for part in re.split(r"(?<=[.!?])\s+", say):
        more = f"{out} {part}".strip()
        if len(more.split()) > WORDS or len(more) > LETTERS:
            break
        out = more
    return out


def _person(raw):
    raw = raw if isinstance(raw, dict) else {}
    return {"pose": _pick(raw.get("pose"), POSES, "stand"), "mood": _pick(raw.get("mood"), MOODS, "flat"), "act": _pick(raw.get("act"), ACTS, "talk")}


def _thing(raw):
    raw = raw if isinstance(raw, dict) else {"name": raw}
    return {"name": re.sub(r"^((an?|the) )+", "", _label(raw.get("name"), 40).lower()), "looks": _label(raw.get("looks"), 60),
            "size": _pick(raw.get("size"), SIZES, "normal"), "alive": raw.get("alive") in (True, "true", "yes"),
            "at": _pick(raw.get("at"), SPOTS, "beside"), "text": _label(raw.get("text"), TEXT)}


def _list(value):
    return value if isinstance(value, list) else []


def said_alone(text):
    """What a solo says of a line with {b}, who isn't there: only an address at its start or end goes. "" = such a line can't be said."""
    left = re.sub(r"^\{b\}\s*[,!]\s*|,\s*\{b\}(?=[.!?]*$)", "", text)
    return "" if "{b}" in left else text if left == text else left[:1].upper() + left[1:]


def _scene(raw, last, typed, say, cast="ab"):
    """One scene in known words; what is missing is as in the scene before it (last)."""
    raw = raw if isinstance(raw, dict) else {}
    lines, view = [], _pick(raw.get("view"), VIEWS, "both")
    if cast == "a" and view not in ("one_a", "close_a", "thing"):
        view = "one_a"
    for x in _list(raw.get("lines")):
        x = x if isinstance(x, dict) else {}
        who, text = _pick(x.get("who"), ("a", "b"), None), re.sub(r"^([ab]\s*:\s*)+", "", clean(x.get("say")))
        if cast == "a":                                 # everything is hers
            who, left = "a", said_alone(text)
            if text and not left:
                say("a line about somebody who isn't there is out")
                continue
            text = left
        short = text if typed else _short(text)
        if not who or not any(c.isalnum() for c in short) or _bad(text):
            say("a line that can't be said is out" if text else "an empty line is out")
            continue
        if short != text:
            say("a long line was cut")
        lines.append({"who": who, "say": short})
    if len(lines) > 3 and not typed:
        say("only three lines fit into one scene")
        lines[2:-1] = []
    things = []
    for t in map(_thing, _list(raw.get("things"))):
        if t["name"] and t["name"] not in [x["name"] for x in things]:
            things.append(t)
    return {"place": _pick(raw.get("place"), PLACES, last["place"] if last else "living_room"),
            "light": _pick(raw.get("light"), LIGHTS, last["light"] if last else "day"), "view": view,
            **{p: _person(raw[p]) if p in cast and raw.get(p) else None for p in "ab"}, "things": things[:2],
            "event": _pick(raw.get("event"), EVENTS, "none"), "beyond": _pick(raw.get("beyond"), PLACES, None), "lines": lines,
            **({"touch": raw["touch"]} if raw.get("touch") else {})}


# ---- one scene that makes sense in itself
def _spots(scene, thing):
    """Where a thing may stand, the best place first."""
    size, inside = thing["size"], PLACES[scene["place"]]["inside"]
    if thing is scene["things"][0] and scene["event"] in ("grow", "multiply"):        # it ends big: never in front of a face
        return ("behind",) if size == "giant" else ("beside", "behind")
    spots = ("behind",) if size == "giant" else ("beside", "behind") if size == "big" else ("beside", "between", "floor", "behind")
    if inside:
        spots += ("window",) if SIZES[size] > SIZES["normal"] else ("table", "window")
    return spots if thing is scene["things"][0] else (*spots, "in")


def _fit(scene, say, cast="ab"):
    """People, acts, event, things and light of one scene fit together."""
    place, lines, things = PLACES[scene["place"]], scene["lines"], scene["things"]
    event = scene["event"]
    if event in ("grow", "shrink", "multiply", "swallow") and any(x["at"] == "in" for x in things[1:]):          # the one that looks out would hang in the air
        event = scene["event"] = "none"
    if event in THING_EVENTS and len(things) < (2 if event == "swallow" else 1) or event in DOOR_EVENTS and scene["place"] != "hallway" \
            or event in WEATHER and (place["inside"] or scene["place"] == "space") or event.startswith("lights") and not place["inside"]:
        say(f"'{event}' can't happen there")
        event = scene["event"] = "none"
    scene["beyond"] = (scene["beyond"] if scene["beyond"] not in (None, "hallway") else "garden") if event in DOOR_EVENTS else None
    if event.startswith("lights") and scene["light"] == "dark":        # else nobody would see a difference
        scene["light"] = "evening" if event == "lights_off" else "cosy"

    if scene["view"] != "thing" or not things or event in DOOR_EVENTS:
        wanted = {line["who"] for line in lines} | {p for p in "ab" if scene["view"] in ("close_" + p, "one_" + p)}
        for p in sorted(wanted) or ([] if scene["a"] or scene["b"] else cast):
            scene[p] = scene[p] or _person(None)
    else:
        scene["a"] = scene["b"] = None
    people = [scene[p] for p in "ab" if scene[p]]
    held = False
    for person in people:
        if person["pose"] not in place["poses"]:
            person["pose"] = "stand"
        if person["act"] not in CAN[person["pose"]]["acts"]:
            person["act"] = "talk"
        if person["act"] == "hold":
            if held or not things or SIZES[things[0]["size"]] > SIZES["small"] or event in NOT_HELD:
                say("nothing there that can be held")
                person["act"] = "talk"
            else:
                held = True
    taken = []
    for thing in things:
        if held and thing is things[0]:
            thing["at"] = "hands"
        else:
            free = [s for s in _spots(scene, thing) if s not in taken]
            if not free:
                thing["size"] = "normal"
                free = [s for s in _spots(scene, thing) if s not in taken]
            if thing["at"] not in free:
                thing["at"] = free[0]
        taken.append(thing["at"])


def _touches(scenes, couple, say, cast="ab"):
    """A touch is a scene of its own, the last one of a story counts. Better none than a wrong one."""
    had = False
    for i, s in reversed(list(enumerate(scenes))):
        if "touch" not in s:
            continue
        raw = s.pop("touch")
        raw = raw if isinstance(raw, dict) else {}
        do = _pick(raw.get("do"), TOUCHES, None)
        if cast == "a" or not do or had or s["lines"] or any(s[p] and s[p]["mood"] == "asleep" for p in "ab"):
            say(i, "no touch there")
            continue
        if do in KISSES and not couple:
            say(i, "a hug, no kiss: they aren't a couple")
            do = "hug"
        had = True
        a, b = (s[p] or _person(None) for p in "ab")
        pose = "sit" if do == "lean" and a["pose"] == b["pose"] == "sit" else "stand"
        s.update(a={**a, "pose": pose, "act": "talk"}, b={**b, "pose": pose, "act": "talk"}, view="both", things=[], beyond=None,
                 event="hearts" if do in WARM else "none", touch={"do": do, "by": _pick(raw.get("by"), ("a", "b"), "a")})


def _two_rooms(scenes):
    """A story in which they text: up to the last scene with only one of them, each scene has the one who writes. The last joke has both."""
    end = _end(scenes)
    if scenes[end]["a"] or scenes[end]["b"]:
        for p in "ab":
            scenes[end][p] = scenes[end][p] or _person(None)
    turn = next((i for i in reversed(range(end + 1)) if bool(scenes[i]["a"]) != bool(scenes[i]["b"])), -1) + 1
    last, out = "b", []
    for s in scenes[:turn]:
        alone = [p for p in "ab" if s[p]]
        parts = [(who, list(lines)) for who, lines in itertools.groupby(s["lines"], lambda line: line["who"])] or [(alone[0] if len(alone) == 1 else last, [])]
        people = {p: s[p] or _person(None) for p in "ab"}
        if s.pop("touch", None):
            s["event"] = "none"
        for k, (last, lines) in enumerate(parts):
            part = _after(s) if k else s
            person = people[last]
            part.update(a=None, b=None, view="one_" + last, lines=lines)
            part[last] = {"pose": person["pose"] if person["pose"] == "sit" else "stand", "mood": "flat" if person["mood"] == "asleep" else person["mood"], "act": "text"}
            out.append(part)
    scenes[:turn] = out


def _allowed(scene, cast="ab"):
    """The views that show everything the scene needs, the best one first."""
    if scene.get("touch"):
        return ["both"]
    if texting(scene):
        return ["one_a" if scene["a"] else "one_b"]
    there = [p for p in "ab" if scene[p]]
    speak = {line["who"] for line in scene["lines"]}
    views = ["both"] if len(there) == 2 else []
    wide = scene["event"] in THING_EVENTS | DOOR_EVENTS
    for kind in ("one_", "close_") if wide else ("close_", "one_"):
        views += [kind + p for p in there if speak <= {p} and not (kind == "close_" and (wide or scene[p]["act"] in WIDE_ACTS))]
    views = [v for v in views if cast == "a" or all(v in CAN[scene[p]["pose"]]["views"] for p in there)]       # (a solo's bed has the camera to itself)
    return views + (["thing"] if scene["things"] and scene["event"] not in DOOR_EVENTS else [])


# ---- the whole story
def _after(scene):
    """The same scene a moment later, when its event is over, without lines."""
    s = copy.deepcopy(scene)
    if s["event"] in ("vanish", "fly_off"):
        del s["things"][:1]
    elif s["event"] == "swallow":
        del s["things"][1:]
    elif s["event"] == "lights_off":
        s["light"] = "dark"
    s.update(event="none", beyond=None, lines=[])
    s.pop("touch", None)
    for p in "ab":
        if s[p] and not texting(s):
            s[p]["act"] = "talk"
    return s


def _pause(scene, cast="ab"):
    """A scene in which nobody says anything: they only look."""
    s = _after(scene)
    if texting(s):
        return s
    alone = [p for p in "ab" if s[p]]
    if len(alone) == 1 and (cast == "a" or s[alone[0]]["pose"] != "bed"):       # who is alone stays alone: seen the other way
        s["view"] = ("one_" if scene["view"] == "close_" + alone[0] else "close_") + alone[0]
        return s
    for p in cast:
        s[p] = s[p] or _person(None)
    s["view"] = "close_b" if scene["view"] == "close_a" else "close_a"
    return s


def _length(scenes):
    return sum(shot["dur"] for shot in _shots(scenes))


def _quiet(scenes):
    return [s for s in scenes if not s["lines"]]


def _eventful(scenes):
    return [s for s in scenes if s["event"] != "none" or s.get("touch")]


def _end(scenes):
    """The number of the last joke's scene: a touch may come after it."""
    return len(scenes) - 1 - bool(scenes[-1].get("touch"))


def _count(scenes, typed, say, cast="ab"):
    while len(scenes) < SCENES[0]:
        say(None, "the story was too short: a scene in which " + ("nobody says anything" if cast == "a" else "they only look at each other"))
        at = min(2 * (len(scenes) // 2) - 1, _end(scenes)) if len(scenes) > 1 else 0
        scenes.insert(max(at, 0), _pause(scenes[max(at - 1, 0)], cast))
    while len(scenes) > SCENES[1]:
        middle = len(scenes) / 2
        out = min((s for s in scenes[1:-1] if not s.get("touch")), key=lambda s: (len(s["lines"]), abs(_at(scenes, s) - middle)))
        say(None, "too many scenes: one from the middle is out")
        del scenes[_at(scenes, out)]


def _at(scenes, scene):
    return next(i for i, s in enumerate(scenes) if s is scene)


def _enough_quiet(scenes, typed, say, cast="ab"):
    while len(_quiet(scenes)) < QUIET:
        if len(scenes) < SCENES[1] and (typed or _length(scenes) + 3 <= SECONDS[1]):
            end = _end(scenes)
            at = end if scenes[end - 1]["lines"] else len(scenes) // 2          # best right before the last joke
            scenes.insert(at, _pause(scenes[at - 1], cast))
            say(None, "a scene without words was added")
        elif typed:
            return
        else:
            min((s for s in scenes[1:-1] if s["lines"]), key=lambda s: len(s["lines"]))["lines"] = []
            say(None, "a scene lost its lines: a story needs pictures too")


def _enough_events(scenes, typed, say):
    had = set()
    for s in scenes:                                    # a thing that is there for the first time may appear
        new = s["things"] and s["things"][0]["name"] not in had
        had |= {t["name"] for t in s["things"]}
        if new and s["event"] == "none" and s is not scenes[-1] and len(_eventful(scenes)) < QUIET:
            s["event"] = "appear"
            say(_at(scenes, s), "an event was added")
    for s in scenes[len(scenes) // 2:] if not any(s.get("touch") for s in scenes) else ():       # (it has its own hearts)
        if s["event"] == "none" and len(_eventful(scenes)) < QUIET:
            s["event"] = "hearts"
            say(_at(scenes, s), "an event was added")


def _views(scenes, typed, say, cast="ab"):
    """Every scene has a view that shows it, and none comes three times in a row. In a solo it may, where no other one shows what happens
    (the front door, a walk): nobody else can be put in."""
    i = 0
    while i < len(scenes):
        s, last = scenes[i], [x["view"] for x in scenes[max(i - 2, 0):i]]
        ok = _allowed(s, cast)
        view = s["view"] if s["view"] in ok else ok[0]
        if last == [view, view] and not s.get("touch") and not texting(s):
            other = [v for v in ok if v != view]
            if not other and not all(s[p] for p in cast):
                for p in cast:
                    s[p] = s[p] or _person(None)
                other = [v for v in _allowed(s, cast) if v != view]
            if not other and cast == "ab" and (len(scenes) < SCENES[1] and _length(scenes) + 2 <= SECONDS[1] or not typed):
                first = s["lines"][0]["who"]
                k = next((k for k, line in enumerate(s["lines"]) if line["who"] != first), None)
                if k is None:                       # only one speaks: it stays a third time
                    pass
                elif len(scenes) < SCENES[1] and _length(scenes) + 2 <= SECONDS[1]:
                    rest = _after(s)
                    s["lines"], rest["lines"] = s["lines"][:k], s["lines"][k:]
                    if {line["who"] for line in rest["lines"]} != {"a", "b"}:
                        rest["view"] = "close_" + rest["lines"][0]["who"]
                    scenes.insert(i + 1, rest)
                    say(i, "a third scene from the same view became two")
                else:
                    s["lines"] = [line for line in s["lines"] if line["who"] == s["lines"][-1]["who"]]
                    say(i, "a third scene from the same view lost a line")
                other = [v for v in _allowed(s) if v != view]
            view = other[0] if other else view
        if view != s["view"]:
            say(i, f"seen from '{view}' instead of '{s['view']}'")
            s["view"] = view
        i += 1


def _trim(scenes, typed, say):
    """Not too long and not too many lines: they go out of the middle, the end stays."""
    while not typed and (_length(scenes) > SECONDS[1] or sum(len(s["lines"]) for s in scenes) > LINES[1]):
        middle = scenes[1:-1]
        spare = [s for s in middle if not s["lines"] and not s.get("touch") and (s["event"] == "none" or len(_eventful(scenes)) > QUIET)]
        if sum(len(s["lines"]) for s in scenes) <= LINES[0]:
            if len(scenes) > SCENES[0] and len(_quiet(scenes)) > QUIET and spare:
                del scenes[_at(scenes, spare[len(spare) // 2])]
                say(None, "too long: a scene without words is out")
                continue
            if len(_eventful(scenes)) > QUIET:
                happens = [s for s in _eventful(scenes) if not s.get("touch")]
                happens[len(happens) // 2]["event"] = "none"
                say(None, "too long: an event is out")
                continue
        talking = [s for s in middle if s["lines"]] or [s for s in scenes if s["lines"]]
        s, line = max(((s, line) for s in talking for line in s["lines"]), key=lambda x: len(x[1]["say"]))
        s["lines"].remove(line)
        say(None, "too long: a line from the middle is out")


FILLED = "too few lines: some were added"
FEW = "The story has too few lines:"                    # how the reason of a solo begins
FILLERS = {"a": ("I see.", "Go on.", "Interesting.", "I have questions.", "That explains a lot."),
           "b": ("Really?", "I love this!", "Look at that!", "Is this normal?", "Best day ever!")}


def _fill(scenes, typed, say):
    """At least ten lines. An answer that fits everywhere is no good joke: `mend` calls such a story weak."""
    while not typed and sum(len(s["lines"]) for s in scenes) < LINES[0]:
        quiet = len(_quiet(scenes)) > QUIET
        end = _end(scenes)
        room = [s for s in scenes[:end] if (s["lines"] or quiet) and len(s["lines"]) < 3 and not s.get("touch")] or [scenes[end]]
        s = min(room, key=lambda s: len(s["lines"]))
        who = seen(s) or ["a", "b"]
        who = next((p for p in who if s["lines"] and s["lines"][-1]["who"] != p), who[0])
        said = [line["say"] for x in scenes for line in x["lines"]]
        s["lines"].append({"who": who, "say": min(FILLERS[who], key=said.count)})
        say(None, FILLED)


def _places(scenes, say):
    """At most four places: the ones used most stay, the others become the place before them."""
    names = [s["place"] for s in scenes]
    keep = sorted(dict.fromkeys(names), key=lambda p: -names.count(p))[:MANY_PLACES]
    for i, s in enumerate(scenes):
        if s["place"] not in keep:
            say(i, f"no fifth place: '{s['place']}' is out")
            s["place"] = scenes[i - 1]["place"] if i else keep[0]


def _same_things(scenes, find, say):
    """A thing keeps its looks, can be found, and stays alive from the scene in which it comes to life."""
    looks, known, alive = {}, {}, set()
    for thing in (t for s in scenes for t in s["things"]):
        looks[thing["name"]] = looks.get(thing["name"]) or thing["looks"]
    for i, s in enumerate(scenes):
        for thing in list(s["things"]):
            name = thing["name"]
            thing["looks"] = looks[name]
            if name not in known:
                known[name] = find(name, looks[name])
                if known[name] is None:
                    say(None, f"there is no '{name}' to show")
            if known[name] is None:
                s["things"].remove(thing)
                continue
            if thing["alive"] and isinstance(known[name], dict) and known[name].get("face", 0) is None:
                say(i, f"'{name}' has no place for eyes")
                thing["alive"] = False
            if thing["alive"]:
                alive.add(name)
            thing["alive"] = name in alive


def mend(story, characters, find):
    """(a story that can be filmed, [what was changed]). Pure, and nothing an AI may send makes it stop. Every scene is possible in
    itself, who speaks is in the picture (or it's a thing view); 8 to 13 scenes, 10 to 18 lines of at most 9 words, 35 to 65 seconds by
    `guess_seconds`, two scenes without a line, two with an event, no view three times in a row, at most 4 places.
    A touch is always seen from "both", also a third time in a row, counts as an event and as a scene without a line, and is enough of an event
    alone: no hearts are put in for a second one.
    Who texts is always seen from "one_a" or "one_b", also a third time in a row; waiting for an answer is what happens there, so no event is put in.
    `find(name, looks)` -> the thing's definition or None; its "face" None = it has no place for eyes.
    A story with "typed" was changed by the user: their words stay, so no line is cut, dropped for its length or invented there, and the
    number of lines and the length are what they made them (only brackets, links, emoji and forbidden lines go).
    A solo (one character) gets nobody and no line put in: with fewer than 10 lines it is weak, and "why" says so
    (never a typed one: it is as long as the user wants it)."""
    story, notes, cast = story if isinstance(story, dict) else {}, [], "a" if len(characters) == 1 else "ab"

    def say(i, what):
        note = what if i is None else f"Scene {i + 1}: {what}"
        if note not in notes:
            notes.append(note)
    typed, scenes = story.get("typed") is True, []
    for i, raw in enumerate(_list(story.get("scenes")) or [{}]):
        scenes.append(_scene(raw, scenes[-1] if scenes else None, typed, lambda what, i=i: say(i, what), cast))
    couple, texts = (cast == "ab" and story.get(k) is True for k in ("couple", "texts"))
    for person in (s[p] for s in scenes for p in "ab" if s[p] and not texts):
        person["act"] = "talk" if person["act"] == "text" else person["act"]
    _touches(scenes, couple, say, cast)
    number = story.get("cover")
    cover = scenes[number - 1] if type(number) is int and 0 < number <= len(scenes) else None

    def fit():
        for i, s in enumerate(scenes):
            _fit(s, lambda what: say(i, what), cast)
    _same_things(scenes, find, say)
    for _ in range(30):                 # what one rule changes, another one may have to look at again
        before = copy.deepcopy(scenes)
        if texts:
            _two_rooms(scenes)
        _places(scenes, say)
        fit()
        _count(scenes, typed, say, cast)
        _enough_quiet(scenes, typed, say, cast)
        if not texts:
            _enough_events(scenes, typed, say)
        fit()
        _views(scenes, typed, say, cast)
        fit()
        _trim(scenes, typed, say)
        if cast == "ab":
            _fill(scenes, typed, say)
        if scenes == before:
            break
    if not any(s is cover for s in scenes):
        cover = scenes[0] if texts else next((s for s in scenes if s["event"] in THING_EVENTS and seen(s)), next((s for s in scenes if s["view"] == "both"), scenes[0]))
    idea, why, filled = story.get("idea"), story.get("why"), FILLED in notes
    idea = " ".join(idea.split()) if isinstance(idea, str) else ""
    weak, why = story.get("weak") is True, why if isinstance(why, str) else ""
    if cast == "a":                     # counted anew each time; another reason it is weak for stays
        count = sum(len(s["lines"]) for s in scenes)
        if why.startswith(FEW):
            weak, why = False, ""
        if not typed and count < LINES[0]:
            weak, why = True, why if weak and why else f"{FEW} {count}, and it needs at least {LINES[0]}."
    out = {"title": _label(story.get("title"), 60) or "A small problem", "idea": idea,
           "song": _pick(story.get("song"), SONGS, "silly"), "seed": story["seed"] if type(story.get("seed")) is int else 1,
           "characters": list(characters), "cover": _at(scenes, cover) + 1, "scenes": scenes,
           "weak": weak or filled,
           "why": why or ("The story had too few lines, so some were added." if filled else "")}
    if typed:
        out["typed"] = True
    if couple:
        out["couple"] = True
    if texts:
        out["texts"] = True
    return out, notes


# ---- the story as part 1 films it
def _chats(scenes):
    """What the chat shows in each scene besides the messages: "dots" = the other one is writing, "seen" = there is no answer, "" = nothing,
    None = nobody texts there. Both only while nobody says anything."""
    out, left = [], {"dots": 2, "seen": 1}
    said = [[line["who"] for line in s["lines"]] if texting(s) else [] for s in scenes]
    for i, s in enumerate(scenes):
        before, after = sum(said[:i], []), sum(said[i + 1:], [])
        shows = "" if s["lines"] or not before else "dots" if after and after[0] != before[-1] else "seen"
        if shows:
            left[shows] -= 1
        out.append(None if not texting(s) else shows if shows and left[shows] >= 0 else "")
    return out


def _gags(scenes):
    """The scenes as gags of skit_beats, with the pauses their events and walks need."""
    count, gags, chats = {"a": 0, "b": 0}, [], _chats(scenes)
    for n, scene in enumerate(scenes):
        event, lines = scene["event"], []
        long = EVENT_SECONDS.get(event, 0)
        acts = [scene[p]["act"] for p in seen(scene)]
        for k, line in enumerate(scene["lines"]):
            count[line["who"]] += 1
            pause = NEXT_LINE if k else FIRST_LINE
            if k == 0 and "walk_in" in acts:
                pause = WALK + REACT
            if long and k == (0 if _before(scene) else 1):
                pause = max(pause, (AFTER_LINE if k else EVENT_AT) + long + REACT)
            lines.append((f"{line['who']}{count[line['who']]}", round(pause, 3)))
        last = scene is scenes[-1]
        tail = WALK + .3 if "walk_off" in acts else 1.2 if last else TAIL
        least = TOUCH_SECONDS[last] if scene.get("touch") else 1.5 if lines else max(2.5, EVENT_AT + long + 1)
        gags.append({"id": f"s{n + 1:02d}", "lines": lines, "tail": tail, "least": least, "scene": {**scene, "last": last, **({} if chats[n] is None else {"chat": chats[n]})}})
    return gags


def _guessed(gags):
    return {key: guess_seconds(line["say"]) for g in gags for (key, _), line in zip(g["lines"], g["scene"]["lines"])}


def _shots(scenes):
    """The clock with guessed voices; every shot knows its scene."""
    gags = _gags(scenes)
    return [{**shot, "scene": g["scene"]} for shot, g in zip(B.clock({"gags": gags}, _guessed(gags)), gags)]


def long_enough(gags, seconds):
    """The pictures of a skit that is too short stay a little longer, all in turn. seconds: how long each line's voice is."""
    lengths, i = [s["dur"] for s in B.clock({"gags": gags}, seconds)], 0
    while sum(lengths) < SECONDS[0]:
        lengths[i % len(gags)] += B.BEAT
        gags[i % len(gags)]["least"] = lengths[i % len(gags)]
        i += 1


def _show(say):
    """A line as caption pieces: a sentence each, long ones in pieces of about the same length, no commas or full stops."""
    out = []
    for part in re.split(r"(?<=[.!?])\s+", say):
        part = " ".join(re.sub(r'[.,;:"]|(?<!\w)-+|-+(?!\w)', " ", part).split())
        if part:
            def wrap(width, part=part):
                return textwrap.wrap(part, width, break_long_words=False, break_on_hyphens=False)
            out += next(p for p in map(wrap, range(1, B.PIECE + 1)) if len(p) == len(wrap(B.PIECE)))
    return out


def shape_of(story):
    """The story (after `mend`) as a shape of skit_beats: `filled`, `clock` and `ass` take it. A gag also has its "scene", in which
    "last" says that it is the end; the job puts it into the shot. The cover's second is a guess, always inside the shot."""
    scenes = story["scenes"]
    gags = _gags(scenes)
    long_enough(gags, _guessed(gags))
    shots = [{**s, "scene": g["scene"]} for s, g in zip(B.clock({"gags": gags}, _guessed(gags)), gags)]
    lines = {key: {"say": line["say"], "show": _show(line["say"]), "seed": 1}
             for g in gags for (key, _), line in zip(g["lines"], g["scene"]["lines"])}
    n = story["cover"] - 1
    when = moments(shots[n], {})["event_end"]
    second = round(min(1 if when is None or scenes[n]["event"] in TO_THE_END else when + .2, gags[n]["least"] - .1), 3)
    return {"name": story["title"], "place": scenes[0]["place"], "roles": ("a", "b"), "cover": (gags[n]["id"], second), "lines": lines,
            "gags": gags}


# ---- the moments: the scene (Blender) and the sound both ask here
def moments(shot, at):
    """{"event", "event_end", "act", "touch"}: seconds in the shot, None = there is none. shot: one of `clock` with its "scene"; at: `pieces_at` of
    every line.
    An event begins in silence, never while somebody speaks. What arrives, the door that opens and the light come before the first line
    (the line is about it), everything else between the first and the second line (one sets it up, one reacts), before the line when there
    is only one. Rain and snow are there all the time; they, confetti and hearts last to the end.
    The act: walking in begins with the scene, walking off after the last line. Any other one begins with the first line of who does it,
    hands go up with that line's last caption, and without a line shortly after the scene began. Two acts in one scene begin together.
    A touch: when they are there. Its hearts wait for it."""
    scene, v, dur = shot["scene"], shot["v"], shot["dur"]
    start = end = act = None
    event = scene["event"]
    if event != "none":
        start = 0 if event in WEATHER else TOUCHING if scene.get("touch") else EVENT_AT if _before(scene) else round(v[0][1] + AFTER_LINE, 3)
        end = dur if event in TO_THE_END else round(min(start + EVENT_SECONDS[event], dur), 3)
    who, does = _act_of(scene)
    if does == "walk_in":
        act = 0
    elif does == "walk_off":
        act = round(v[-1][1] + .1, 3) if v else .5
    elif does:
        k = next((k for k, line in enumerate(scene["lines"]) if line["who"] == who), None)
        act = EVENT_AT if k is None else v[k][0]
        if does == "hands_up" and k is not None:
            act = round(act + max(at.get(shot["keys"][k], [0])[-1] - .12, 0), 3)
    return {"event": start, "event_end": end, "act": act, "touch": TOUCHING if scene.get("touch") else None}


def scene_cues(shot, at):
    """The sound effects of a scene, like `skit_beats.cues`, with names of STORY_SOUNDS and RECORDED. One clear sound for a thing that
    happens; a hand or a head that moves while somebody speaks makes none."""
    scene, dur, out = shot["scene"], shot["dur"], []
    m = moments(shot, at)

    def put(sound, t, loud, side=0, **long):
        if t < dur:
            out.append({"sound": sound, "t": round(t, 3), "loud": loud, "side": side, **{k: round(x, 3) for k, x in long.items()}})
    event, t, end = scene["event"], m["event"], m["event_end"]
    if event == "drop":
        put("s_drop", t, .1)
        put("s_thud", t + DROP_LANDS * EVENT_SECONDS["drop"], .5)
    elif event == "multiply":
        for part in COPIES:
            put("s_pop", t + part * EVENT_SECONDS["multiply"], .12)
    elif event != "none":
        sound, loud, has_length = {
            "appear": ("s_appear", .1, False), "grow": ("s_grow", .1, True), "shrink": ("s_shrink", .1, True), "shake": ("s_shake", .06, True),
            "roll_in": ("s_roll", .2, True), "fly_off": ("s_fly", .1, True), "vanish": ("s_vanish", .12, False), "pop_up": ("s_pop", .14, False),
            "swallow": ("s_swallow", .25, False), "open": ("door_open", .2, False), "close": ("door_close", .24, False),
            "lights_off": ("s_switch", .6, False), "lights_on": ("s_switch", .6, False), "rain": ("amb_rain", .09, True), "snow": ("amb_gale", .1, True),
            "confetti": ("s_confetti", .12, False), "hearts": ("s_hearts", .1, False)}[event]
        put(sound, t, loud, **({"long": end - t} if has_length else {}))
    if scene.get("touch"):
        sound, before, loud = {"hug": ("cloth", .1, .14), "kiss": ("s_kiss", 0, .12), "cheek_kiss": ("s_kiss", 0, .12), "boop": ("s_boop", 0, .16),
                               "high_five": ("s_clap", 0, .4)}.get(scene["touch"]["do"], (None, 0, 0))
        if sound:
            put(sound, m["touch"] - before, loud)
    for start, _ in shot["v"] if texting(scene) else ():
        put("s_text", start - B.BUBBLE_EARLY, .14)
    for p in seen(scene):
        act, side = scene[p]["act"], {"a": -.2, "b": .2}[p] if scene["view"] == "both" else 0
        if act in ("walk_in", "walk_off"):
            for k in range(int(WALK / STEP)):
                put(FLOORS.get(scene["place"], "step_wood"), m["act"] + (k + .5) * STEP, .16, side)
        elif act in ("wave", "point", "hands_up", "look_away") and not any(a - .05 < m["act"] < z for a, z in shot["v"]):
            put({"wave": "s_wave", "look_away": "s_turn"}.get(act, "s_point"), m["act"], .1, side)
        elif act == "hop":
            put("s_hop", m["act"], .1, side)
            put("s_land", m["act"] + HOP, .3, side)
    if any(scene[p]["mood"] == "shocked" for p in seen(scene)):
        put("s_shock", .1 if event in TO_THE_END or t is None else end + .1, .1)
    if scene.get("last"):
        put("s_end", (shot["v"][-1][1] if shot["v"] else dur - 1.4) + .2, .1)
    return out


def passages(shots, at):
    """Steps when somebody hurries from one place to the next: two to four round the cut, on the floor that is seen at that moment, in the
    pause between two lines and away from every other sound. None when they walk in the picture, lie, sit in a box, when nobody is in both
    scenes (two who text), or when the light says that time has passed."""
    out = []
    for old, new in zip(shots, shots[1:]):
        x, y, cut = old["scene"], new["scene"], new["start"]
        both = [p for p in seen(x) if p in seen(y)]
        if x["place"] == y["place"] or x["light"] != y["light"] or not both or any(s[p]["act"] in ("walk_in", "walk_off") or s[p]["pose"] in ("bed", "in_box") for s in (x, y) for p in both):
            continue
        before, after = ([shot["start"] + c["t"] for c in scene_cues(shot, at) if "amb_" not in c["sound"]] for shot in (old, new))
        quiet = (max([cut - .8, old["start"]] + [old["start"] + z + .1 for _, z in old["v"]] + [t + .25 for t in before]),
                 min([cut + .5, cut + new["dur"]] + [cut + a - .2 for a, _ in new["v"]] + [t - .1 for t in after]))
        count = min(4, int((quiet[1] - quiet[0]) / HURRY) + 1)
        if count >= 2:
            first = quiet[1] - (count - 1) * HURRY
            for t in (first + k * HURRY for k in range(count)):
                out.append({"sound": FLOORS.get((x if t < cut else y)["place"], "step_wood"), "t": round(t, 3), "loud": .13, "side": 0})
    return out


def story_cues(shots, at):
    """Every sound effect of the story, in seconds of the video: each scene's own, the steps between places, and rain or snow as long as it
    falls in the picture (skit_scene.stays)."""
    out, weather, last = [], None, None
    for shot in shots:
        scene, own = shot["scene"], [{**c, "t": round(shot["start"] + c["t"], 3)} for c in scene_cues(shot, at)]
        if weather and scene["place"] == last and scene["event"] in ("none", weather[0]):
            weather[1]["long"] = round(weather[1]["long"] + shot["dur"], 3)
            own = [c for c in own if c["sound"] != weather[1]["sound"]]
        else:
            weather = next(((scene["event"], c) for c in own if scene["event"] in WEATHER and "long" in c), None)
        last = scene["place"]
        out += own
    return out + passages(shots, at)


def scene_cuts(shot, at):
    """When the picture changes at once inside a scene, as in a cut: no mistake of the renderer."""
    return [moments(shot, at)["event"]] if shot["scene"]["event"] in SUDDEN else []


def turn_of(shots):
    """The second in the video when the song gets warmer: the light goes on, hearts or confetti in the second half, else the first scene
    after two thirds. None when no shot has a scene."""
    shots = [s for s in shots if "scene" in s]
    if not shots:
        return None
    total = shots[-1]["start"] + shots[-1]["dur"]
    for s in shots:
        if s["start"] >= total / 2 and s["scene"]["event"] in ("lights_on", "hearts", "confetti"):
            return round(s["start"] + moments(s, {})["event"], 3)
    return next((s["start"] for s in shots if s["start"] >= total * 2 / 3), shots[-1]["start"])
