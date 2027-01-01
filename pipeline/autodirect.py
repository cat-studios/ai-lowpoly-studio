"""
Auto-director: plain script -> shots (camera, action, expression) using simple, predictable rules.

One line per shot. Optional directions in square brackets at the start of a line override the
guesses, in any order:

    [closeup, angry, shake] Fine. I'll hiss back!
    [wide, walk_to counter] Okay! First day at my cafe.
    [sit, sad] Nobody came today...

Words are matched against cameras, camera moves, animations, expressions and the set's marks.

Other people and things join in with "+name" followed by what they do:

    [+mom enter] Mom?! What are you doing here?
    [+mom angry] She is NOT happy about the kitchen.
    [+car crash_in from_left, surprised] A CAR just came through the window?!

People (mom, boss, robot...) get a simple low-poly body; things are designed as props (propgen).
Verbs: catalog.CAST_VERBS, plus every animation for people (wave, angry, walk_to <mark>...).

Scene changes with "@ place" - it lasts until the next one. An existing set is reused when it fits, otherwise
a new set is made for it when the video renders ("new:<place>"):

    [@ falling through the clouds, wide] So I jumped out of the plane.
    [@ on the moon] Then I landed on the moon.

Particle effects by name - [rain], [snow], [confetti], [sparkles], [no_fx] - or automatically from words in the
line ("it started raining").

Cutaways show something else instead of her while her line plays as a voice-over:

    [cutaway: a plane flying past] The plane was already 4000 metres up.
    [cut: ants marching] Every ant on Earth would just... vanish.
"""


import re
import catalog
import propwords as PW
import templates
import sfx as sfxlib


# The code lives in these modules; every name is re-exported here, so `autodirect.anything` keeps working.
import direct_lines  # noqa: E402
import direct_places  # noqa: E402
import direct_story  # noqa: E402

for _m in (direct_lines, direct_places, direct_story,):
    for _k, _v in vars(_m).items():
        if not _k.startswith("__"):
            globals().setdefault(_k, _v)
del _m, _k, _v


CAM_CYCLE = ["closeup", "medium", "side", "dramatic", "low", "macro", "high", "closeup", "medium", "tiny", "dramatic"]
WALK_GAP = 5          # an automatic walk never comes within this many shots of another walk
TIME_WORDS = re.compile(r"\b(night\w*|dark\w*|evening|sunset|dusk|dawn|sunrise|morning|noon|midday|midnight|"
                        r"afternoon|day(?:time|light|s)?|today|tonight|hours?|o'?clock|sleep\w*|asleep|"
                        r"slept|dream\w*|wak(?:e|es|ing)|woke|bed ?time|moon\w*|stars?|lights? (?:out|off|on)|"
                        r"sun (?:is )?(?:going|goes|went|coming|comes) (?:down|up)|getting dark)\b", re.I)
MAX_WALKS = 2        # walks in a whole video, the opening walk-in included (the rest become standing shots)
# a "camera beat" (move_every): instead of her walking about, the camera does something - a new angle that moves
CAMERA_BEATS = [("side", "orbit"), ("low", "push_in"), ("high", "pull_out"), ("wide", "orbit"),
                ("dramatic", "push_in"), ("side", "pull_out")]


MOOD = {  # mood: (action, expression, preferred camera, camera move)
    "scared": ("scared", "scared", "medium", "shake"),
    "surprised": ("surprised", "surprised", "medium", "shake"),
    "angry": ("angry", "angry", "low", "static"),
    "sad": ("sad", "sad", "closeup", "push_in"),
    "laugh": ("laugh", "happy", "medium", "static"),
    "win": ("celebrate", "happy", "wide", "orbit"),
    "question": ("think", "neutral", "side", "static"),
    "smug": ("idle", "smug", "closeup", "push_in"),
    "happy": ("wave", "happy", "medium", "static"),
    "neutral": ("idle", "neutral", None, "static"),
}


# words the script writer uses for "the object on stage" in [show: ...] (copied from the prompt's example)
SHOW_PLACEHOLDERS = {"thing", "it", "model", "object", "this", "that", "part"}


GENERIC_MARKS = {"center": (0, 0), "front": (0, -2.5), "left": (-3, -0.5), "right": (3, -0.5), "back": (0, 3)}


FLOAT_UP = re.compile(   # about HER going up - not "the floating latte" or a title question
    r"\b(i'?m|i am|am i|me|i|i'll|we)\b[^.!?]{0,25}?\b(float(?:s|ing)?|fly(?:ing)?|ris(?:e|ing)|go(?:ing)? up|"
    r"lift(?:ing)? off|levitat\w*|hover(?:ing)?)\b"
    r"|\b(up in the air|off the ground|lift(?:s|ed)? off|take off|taking off|gravity has left|weightless)\b", re.I)
LANDING = re.compile(r"\b(land(?:s|ed|ing)?|back down|com(?:e|ing) down|came down|touch(?:ed)? (?:the )?ground|"
                     r"pop(?:s|ped)?|fell down|crash(?:ed)? down|back on the ground)\b", re.I)
BALLOONS = re.compile(r"\bballoons?\b", re.I)
HOT_AIR = re.compile(r"\b(?:hot[ _-]air|weather)[ _-]balloons?\b", re.I)      # none she could hold
GROUND_ONLY = {"walk_to", "run_to", "sneak_to", "sit", "jump", "stretch", "lie_down", "kneel", "kneel_place", "trip"}
JUMPS = {"jump", "bunny_hop", "jumping_jacks", "jump_rope", "kick"}
FLOAT_LINES = 2       # script lines she floats with nothing holding her up (the lift-off line + one), then lands
FIRE_OFF = {"off", "out", "none", "stop", "gone"}
LINE_LONG = ("pat", "hug", "sit", "trip")    # actions that carry on over every beat of their line ("I sit down on | my chair": she stood up mid-line)


EXITS = ("door", "far")
PLAIN_MARKS = ("center", "front", "left", "right", "back", "far")   # places, not things she could point at                 # walking there mid-line looks like she's leaving
# "Bye!" lost its wave to the happy-line rotation (feature tests 2026-12-10: a laugh, a celebrate)
GREETING = re.compile(r"\b(hi|hello|hey|bye|bye-bye|goodbye|see ya|see you|wave|waving)\b", re.I)
HAPPY_ANIMS = ["nod", "laugh", "clap", "idle", "celebrate", "nod", "laugh", "idle"]   # happy lines that aren't greetings
SHOW_ANIMS = ("wave", "blow_kiss", "clap", "celebrate", "point")   # gestures that need the front and her hands
SHOW_NEVER = direct_story.CLOSE_CAMS + ("side", "back", "silhouette", "face_off")   # the views they can't be read in


def _xy(sets, set_id, name):
    """A mark's (x, y) in a set, or None. y grows away from the camera."""
    m = GENERIC_MARKS if str(set_id).startswith("new:") else (sets.get(set_id) or {}).get("marks") or {}
    try:
        v = m.get(name) if isinstance(m, dict) else None
        return float(v[0]), float(v[1])
    except (TypeError, ValueError, IndexError):
        return None


def _opening_walk(sets, set_id, marks, pos):
    """(from, to) for the opening walk, so she walks TOWARD the camera (face visible) instead of away from it:
    to a mark nearer the camera if there is one, else in from a mark further back to where she starts."""
    p = _xy(sets, set_id, pos)
    xy = {m: _xy(sets, set_id, m) for m in marks if m != pos and m not in EXITS}
    xy = {m: v for m, v in xy.items() if v}
    if p and xy:
        nearer = [m for m, v in xy.items() if v[1] < p[1] - 1.0]
        if nearer:
            return pos, min(nearer, key=lambda m: xy[m][1])
        back = [m for m, v in xy.items() if v[1] > p[1] + 1.0]
        if back:
            return ("center" if "center" in back else
                    min(back, key=lambda m: (xy[m][0] - p[0]) ** 2 + (xy[m][1] - p[1]) ** 2)), pos
    return pos, next((m for m in marks if m not in (pos, "front", "far")), "center")


def _pick_dest(marks, pos, visits):
    """Where a walk with no "to" goes: a mark she's been to least, not where she is, not an exit."""
    options = [m for m in marks if m != pos and m not in EXITS] or [m for m in marks if m != pos] or ["center"]
    return min(options, key=lambda m: (visits.get(m, 0), options.index(m)))


DAY_LIGHTS = ("day", "sunset", "night", "dawn")   # times of day; the mood lights (stage, lamp, rays, backstage) always count


def direct(script, set_name="cafe", start=None, cast=None, scene_policy="reuse", speakers=None, beat_words=0,
           beat_sets=None, walk_every=0, wipe_every=0, move_every=0, opening="hook", title="", story_fx=True,
           camera=None, weather=None, light=None, line_voice=None, loop_end=False, calm=False, topic=True,
           stroll=False, vibe=False, montage_end=False, places=None, fisheye=False, couch=False, cams=None,
           extras=None, teaser=False, deadpan=False, simple=False, party=False, cams_first=False, avoid=()):
    """weather / light / line_voice / loop_end / calm: a template's mood ("Deep theory": rain, night, a slower calm
    voice on every line, the last line back in the opening's place and framing, no gasps or comic face close-ups).
    walk_every: every Nth beat she walks, with the camera following her (0 = never), never within WALK_GAP shots
    of another walk. move_every: every Nth beat the camera moves instead (orbit / push in / pull out from a new
    angle) - she walked about too much when every 3rd beat was a walk.
    wipe_every: a blurred foreground wipe at every Nth cut (0 = never)."""
    """teaser / deadpan (on for the kinds of video, templates.pacing): the absurd moment first + "Okay. Let me
    explain.", and a silent deadpan look after the biggest line.
    cams_first (the method): the cycle in cams wins over the camera a line's mood would pick; a gesture that needs the
    front takes the cycle's next front view.
    avoid: how the last videos opened (direct_story.used_openings): this one opens another way.
    extras: the on-screen extras this kind of video may use (templates.EXTRAS) - None = all of them (old videos).
    places: [[place, light], ...] - a new place for every script line, each with its own mood light (Fake lore:
    a lamp-lit study, a backstage, a ruin with sun shafts...); the first is where it starts. fisheye: her comic face
    close-ups (wink, blush, eye-roll) use the fisheye camera.
    speakers: {lower-case name or id: character id} for the main characters in this video. A line that
    starts with one of their names ("Ethan: ...") is said by them; other lines are said by the episode's character."""
    # simple (Story mode): only what the script asks - no automatic props, gestures, emotes, signs, frames,
    # reactions, weather, cold open or deadpan; the cameras, moods, beats and the big events it names stay
    auto_fx = story_fx and not simple
    sets = catalog.all_sets()
    if str(set_name).startswith("new:"):               # made at render - it will have the standard places
        chosen = {"marks": GENERIC_MARKS}
    else:
        chosen = sets.get(set_name) or next(iter(sets.values()), {"marks": {"center": (0, 0), "front": (0, -2.5)}})
    marks = list(chosen["marks"])
    start_marks = list(marks)              # "start" belongs to the first set, even if the script moves on
    lines = [l for l in (tidy_line(l) for l in (script or "").splitlines()) if l.strip()]
    beat_lights = None
    if places and not beat_sets:
        # a new place every line (from a cinematic duo Reel, 2026-12-03): the kind's places in turn after the first
        ids = [match_set(str(p[0]), sets, scene_policy) for p in places if p and p[0]]
        lights = [(p[1] if len(p) > 1 else None) or None for p in places if p and p[0]]
        if len(ids) > 1:
            beat_sets, beat_lights = ids[1:] + ids[:1], lights[1:] + lights[:1]
    mains = speakers                       # (the cast's speakers join the list below)
    speakers = dict(speakers or {})
    try:                     # labels that aren't people ("First:", "Lavender shrugs:", "Cutaway:") - also in old scripts
        import llm
        import settings as S
        her = {k for k, v in speakers.items() if v == "main"} | {"catgirl", "main"}
        try:
            her.add(str(S.load_character(S.load_settings()["active_character"]).get("name") or "").lower())
        except Exception:
            pass
        lines = [llm.fix_label(l, her) for l in lines]
    except ImportError:
        pass
    lines = direct_story.name_thrown(carry_directions(lines))
    ok = lambda x: extras is None or x in extras          # noqa: E731
    lines = end_headers([auto_header(l) for l in lines]) if ok("header") and not simple else lines
    lines = enter_before_talking(bring_labelled(lines, speakers, cast))
    brought = [ev["who"] for l in lines for ev in parse_directions(l, marks)[0].get("events", [])]
    talkers = set()                        # brought on AND given "Name:" lines: whatever the name, they speak
    for who in brought:
        label = re.compile(r"^\s*(?:\[[^\]]*\]\s*)*" + re.escape(who.replace("_", " ")) + r"\s*:", re.I)
        if cast_kind(who) != "person" and not cast_style(who) and any(label.match(l) for l in lines):
            talkers.add(who)               # "[+meow enter] Meow: RAWR XD" - a thing never speaks, so she read it
        if cast_kind(who) == "person" or cast_style(who) or who in talkers:   # "[+mom enter] ..." then "Mom: ..."
            speakers.setdefault(who.replace("_", " "), who)
            speakers.setdefault(who, who)
    for who in (cast or {}):               # cast people can say lines too: "Clerk: ..." or "store clerk: ..."
        if ((cast or {})[who] or {}).get("type") != "thing":
            speakers.setdefault(who.replace("_", " ").lower(), who)
            speakers.setdefault(who.lower(), who)
    lines = fix_labels(lines, speakers)
    pairs = expand_beats_grouped(lines, beat_words, speakers)
    lines, line_groups = [t for t, _ in pairs], [g for _, g in pairs]
    line_text = {}                         # beat group -> the whole script line (a pointed-at thing may be named later)
    for t, g in pairs:
        if g is not None:
            line_text[g] = f"{line_text.get(g, '')} {t}"
    start = start if start in start_marks else ("front" if "front" in start_marks else start_marks[0])
    shots, prev_cam, pos = [], None, start
    visits, prev_set = {}, set_name        # where she has walked (walks spread over the set); the last shot's set
    cast = dict(cast or {})
    for who in talkers:
        cast.setdefault(who, {"type": "person", "looks": who.replace("_", " ")})
    for who in cast:                       # cast people can say lines too: "Clerk: ..." or "store clerk: ..."
        if (cast[who] or {}).get("type") != "thing":
            speakers.setdefault(who.replace("_", " ").lower(), who)
            speakers.setdefault(who.lower(), who)
    cur_set = set_name                     # scene changes ("@ place") carry on until the next one
    burning = []                           # what's on fire ("[fire: window]" ... "[fire: off]")
    shown = None                           # the explainer object on stage ("[show: toilet]"): {who, at, open}
    airborne = holding = False             # floating (float_up ... land), holding balloons
    float_line = line_no = 0               # the script line she lifted off on / this beat's script line (lines are beats)
    set_k = 0                              # beat_sets: each script line starts in the next set of the list
    for i, raw in enumerate(lines):
        starts_line = i == 0 or line_groups[i] is None or line_groups[i - 1] != line_groups[i]
        if starts_line and i > 0:
            line_no += 1
        if beat_sets and starts_line and i > 0:
            nxt = beat_sets[set_k % len(beat_sets)]
            new_light = beat_lights[set_k % len(beat_lights)] if beat_lights else None
            set_k += 1
            if nxt != cur_set:
                cur_set = nxt
                marks = list((sets.get(cur_set) or {}).get("marks") or ["center", "front", "left", "right", "back"])
                if pos not in marks:
                    pos = "center" if "center" in marks else marks[0]
        if not (beat_sets and starts_line and i > 0):
            new_light = None
        speaker = None
        head = re.match(r"^\s*(\[[^\]]*\]\s*)?", raw).group(0)     # directions may come before the name
        m = SPEAKER.match(raw[len(head):])
        if m and speakers and m.group(1).strip().lower() in speakers:
            speaker = speakers[m.group(1).strip().lower()]
            raw = head + raw[len(head) + m.end():]
        place_raw = None
        if "@" in raw[: raw.find("]") + 1 if raw.lstrip().startswith("[") else 0]:
            # peek: a scene change switches the marks this line can use
            pd, _ = parse_directions(raw, [])
            if pd.get("scene"):
                place_raw = pd["scene"]            # the words as written: its sign (direct_story.place_signs)
                cur_set = match_set(pd["scene"], sets, scene_policy)
                marks = list((sets.get(cur_set) or {}).get("marks") or ["center", "front", "left", "right", "back"])
                if pos not in marks:
                    pos = "center" if "center" in marks else marks[0]
        d, text = parse_directions(raw, marks)
        d.pop("scene", None)
        if d.get("want") in catalog.CAST_VERBS:     # "[@library enter]": a verb for other things, not a pose to make
            d.pop("want")
        # the whole script line, not this beat ("[sunset] The sun is going | down already." lost its sunset)
        whole = " ".join(re.sub(r"\[[^\]]*\]", " ", lines[j]) for j in range(len(lines))
                         if line_groups[j] is not None and line_groups[j] == line_groups[i]) or text
        if d.get("light") in DAY_LIGHTS and i and not TIME_WORDS.search(whole):
            # the AI uses [night] like a mood ("[night, surprised] Wait... why is the sun here?") - it went dark at
            # noon. The light only changes on a line that talks about the time of day (or sleep / waking up).
            d.pop("light")
        show_now, shot_events_pre = None, []
        if "show" in d:
            # "[show: toilet]" brings an explainer object on beside her (it stays until another is shown or
            # "[show: off]"); "[show: toilet open]" takes its cover off; "[show: toilet flap]" = close on that part
            ws = [w for w in re.split(r"[\s]+", re.sub(r"_(open|inside|part|closed)\b", r" \1", d.pop("show"))) if w]
            asked = "_".join(re.findall(r"[a-z]+", " ".join(w for w in ws if w not in (
                "open", "inside", "opened", "cut", "cross_section", "closed", "part"))))[:24]
            while len(ws) > 1 and ws[0] in PW.DESCRIBING and ws[1] not in ("open", "inside", "part", "closed"):      # "[show: tiny foot]" built a "tiny"
                ws.pop(0)
            if ws and ws[0] in ("off", "none", "away", "hide"):
                if shown:
                    shot_events_pre.append({"who": shown["who"], "do": "vanish"})
                shown = None
            elif ws and is_abstract(ws[:1] if len(ws) == 1 or ws[1] in ("open", "inside", "opened", "closed")
                                    else ws[:2]) and not (shown and ws[0] in SHOW_PLACEHOLDERS):
                pass               # "[show: words]", "[show: patterns]": nothing solid to build (coloured boxes)
            elif ws and (direct_story.is_building(asked) or direct_story.is_building(ws[0])
                         and not direct_story.TOY_RX.search(asked.replace("_", " "))):
                # a building is never a small model beside her: "[show: barn]" (or its door) is a "[cutaway: barn]"
                if shown:
                    shot_events_pre.append({"who": shown["who"], "do": "vanish"})
                    shown = None
                if "cutaway" not in d:
                    d.update(cutaway=asked.replace("_", " "), cut_close=True)
                    cast[asked] = {"type": "thing", "looks": asked.replace("_", " ")}
            elif ws:
                who = re.sub(r"[^a-z0-9_]+", "", ws[0])[:24]
                if shown and who in SHOW_PLACEHOLDERS:
                    who = shown["who"]             # "[show: thing part]" / "[show: it open]": the one on stage
                is_open = any(w in ("open", "inside", "opened", "cut", "cutaway", "cross_section") for w in ws[1:])
                part = next((re.sub(r"[^a-z0-9_]+", "", w) for w in ws[1:]
                             if w not in ("open", "inside", "opened", "cut", "cutaway", "cross_section", "closed")
                             and w not in SHOW_PLACEHOLDERS), None)     # "[show: eye model]": not a part
                if who and (not shown or shown["who"] != who):
                    if shown:
                        shot_events_pre.append({"who": shown["who"], "do": "vanish"})
                    at = [0.0, 0.0]                  # beside where she ends up this shot (set below)
                    shot_events_pre.append({"who": who, "do": "appear", "to": at})
                    cast[who] = {**(cast.get(who) or {}), "type": "thing", "looks": who.replace("_", " "),
                                 "explainer": True}
                    shown = {"who": who, "at": at, "open": False}
                if shown:
                    shown["open"] = shown["open"] or is_open or bool(part)    # a part close-up shows the inside
                    show_now = {"who": shown["who"], "open": shown["open"], **({"part": part} if part else {})}
        mood = mood_of(text)
        action, expr, cam, move = MOOD[mood]
        own = True                                   # the mood's one pose, not words: direct_story.vary_moves picks another
        if pose_of(text) and mood not in ("angry", "scared"):
            action, own = pose_of(text), False       # "at her grave", "lie down on the bed": whatever the mood
        elif mood in ("neutral", "happy", "question", "smug") and action_of(text):
            action, own = action_of(text), False     # the words say what she does
        elif mood in ("neutral", "happy") and not starts_line and shots \
                and shots[-1].get("beat_group") == line_groups[i] \
                and (shots[-1].get("expression") in ("angry", "surprised", "scared", "sad")
                     or shots[-1].get("action") in ("angry", "surprised", "scared", "sad")):
            # the rest of an emotional line ("Fine. I'll hiss back." ... "Hsssss!") keeps its feeling - also when
            # "[scared]" set her action and left the face neutral ("Wait... the windows are" | "on fire!" celebrated)
            action, expr = shots[-1]["action"], shots[-1]["expression"]
            if expr == "neutral" and action in catalog.EXPRESSIONS:
                expr = action
            if action in catalog.MOVE_ANIMS:
                action = "idle"
            mood = expr if expr in MOOD else action if action in MOOD else mood
            own = action in ("idle", MOOD[mood][0])  # (a "[point]" she carries on with stays)
        if action == "wave" and GREETING.search(text):
            own = False
        if mood == "happy" and action == "wave" and not GREETING.search(text):
            # a wave is a greeting (hi/bye words are caught by action_of above); other happy lines get an upbeat
            # move that changes from shot to shot - every "nya!" used to be a wave
            recent = [s.get("action") for s in shots[-2:]]
            action = next((a for a in HAPPY_ANIMS[i % len(HAPPY_ANIMS):] + HAPPY_ANIMS if a not in recent), "nod")
        shot = {}
        if i == 0 and opening == "hook" and "action" not in d and "want" not in d and not shown:
            # the hook: the first line is said straight to the camera while it pushes in on her (a walk-in spent
            # the first seconds - the ones that decide if people stay - on her feet). A close-up: a "medium" push-in
            # starts at 1.3x its 4 m, so the first test video opened on a small full-body figure
            shot.update(action=action if action not in catalog.MOVE_ANIMS else "idle", camera="closeup",
                        move="push_in", expression=expr if expr != "neutral" else "happy")
        elif i == 0 and "action" not in d and "want" not in d:
            # open by walking in, toward the camera so her face is seen (she may start further back)
            origin, dest = _opening_walk(sets, cur_set, marks, pos)
            if cur_set == set_name and origin in start_marks:
                start = pos = origin
            shot.update(action="walk_to", to=dest, camera="wide", move="static",
                        expression=expr if expr != "neutral" else "happy")
        else:
            if i == len(lines) - 1 and (action == "idle" or action == "wave" and not GREETING.search(text)) \
                    and "action" not in d \
                    and (starts_line or next((x.get("action") for x in shots if line_groups[i] is not None
                                              and x.get("beat_group") == line_groups[i]), None) not in LINE_LONG):
                # (a "Bye!" keeps its wave; "I sit down on my chair | and stare at the wall." stays seated)
                action, cam, move = "nod", "wide", "orbit"
            if cams_first or cam is None or cam == prev_cam:
                cyc = [c for c in (cams or ()) if c in catalog.CAMERAS] or CAM_CYCLE     # a template's own cycle
                never = SHOW_NEVER if cams_first and d.get("action", action) in SHOW_ANIMS else ()
                cam = next((c for c in cyc[i % len(cyc):] + cyc if c != prev_cam and c not in never), "medium")
            shot.update(action=action, camera=cam, move=move, expression=expr)
            walked = any(s.get("action") in catalog.MOVE_ANIMS for s in shots[-WALK_GAP:])
            if walk_every and i % walk_every == walk_every - 1 and action in ("idle", "wave", "nod") \
                    and "action" not in d and len(text.split()) > 2 and not walked and not shown \
                    and d.get("camera") not in CLOSE_CAMS:   # not on a short "Nya!", nor in a close shot asked for
                shot.update(action="walk_to", camera="medium", move="follow")     # a tracking shot as she walks
            elif move_every and i % move_every == move_every - 1 and move == "static" \
                    and "camera" not in d and "move" not in d:
                cb = CAMERA_BEATS[(i // move_every) % len(CAMERA_BEATS)]
                if cb[0] == prev_cam:
                    cb = CAMERA_BEATS[(i // move_every + 1) % len(CAMERA_BEATS)]
                shot.update(camera=cb[0], move=cb[1])
        hook_cam = shot.get("camera") if i == 0 and opening == "hook" and shot.get("move") == "push_in" else None
        fire_d = d.pop("fire", None)
        # read the whole script line once, on its first beat: beats cut "the windows are" | "on fire!" apart
        whole = line_text.get(line_groups[i], raw) if line_groups[i] is not None else raw
        if not fire_d and starts_line and fire_of(re.sub(r"\[[^\]]*\]", " ", whole)):
            fire_d = [fire_of(re.sub(r"\[[^\]]*\]", " ", whole))]
        for f in fire_d or []:              # what burns carries on from shot to shot until "[fire: off]"
            words = f.split()
            if f in FIRE_OFF:
                burning.clear()
            elif len(words) > 1 and words[-1] in FIRE_OFF:
                burning[:] = [b for b in burning if b != "_".join(words[:-1])]
            elif "_".join(words) not in burning:
                burning.append("_".join(words))
        shot.update(d)
        if place_raw:
            shot["_place"] = place_raw
        if new_light and "light" not in d:
            shot["light"] = new_light              # each place its own mood light (places)
        if burning:
            shot["fire"] = list(burning)
        if "expression" in d:
            shot["_set_expr"] = True     # the script chose it: face_closeups leaves it
        if "camera" in d:
            shot["_set_cam"] = True
        if hook_cam and shot.get("camera") in ("wide", "high", "tiny", "side", "back", "low"):
            shot["camera"], shot["move"] = hook_cam, "push_in"   # the first seconds are on her face
        if shot_events_pre:
            shot["events"] = shot_events_pre + list(shot.get("events") or [])
        for ev in shot_events_pre:
            if ev.get("do") == "appear" and shown and ev["who"] == shown["who"]:
                # beside where she stands at the end of this shot (the opening line may walk her in), on the
                # side towards the middle of the set
                end = shot.get("to") if shot.get("action") in catalog.MOVE_ANIMS and shot.get("to") else pos
                me = (list(end) if isinstance(end, (list, tuple)) else _xy(sets, cur_set, end)) or (0.0, 0.0)
                side = -1.0 if me[0] > 0.3 else 1.0
                ev["to"][:] = [round(me[0] + side * 1.5, 2), round(me[1] + 0.35, 2)]
        if shown:
            # an explainer object is on stage: every shot carries it (its parts move on their words in any shot)
            shot["show"] = show_now or {"who": shown["who"], "open": shown["open"]}
            if show_now and show_now.get("part") and "camera" not in d:
                shot.update(camera="closeup", move="push_in")          # close on the part being talked about
            elif show_now and "camera" not in d:
                shot.update(camera="medium", move="static")            # her and the object, side by side
                if "action" not in d and "want" not in d and shot.get("action") not in catalog.MOVE_ANIMS:
                    shot.update(action="point", at=shown["at"])   # she points at it (an opening walk-in stays a walk)
            elif "camera" not in d and shot.get("camera") in ("side", "back", "silhouette", "tiny", "macro"):
                shot["camera"] = "medium"     # cameras that would lose the object
        if shot.get("action") in catalog.MOVE_ANIMS and shot.get("camera") in CLOSE_CAMS and "camera" not in d:
            shot.update(camera="medium", move="follow")      # a walk gets a tracking shot, not an eye close-up
        if shot.get("action") in SHOW_ANIMS and "camera" not in d \
                and shot.get("camera") in SHOW_NEVER:
            shot["camera"] = "medium"     # a wave seen from the front with her hands in frame (closeups cut them off)
        if i and cur_set != prev_set and "camera" not in d:
            shot.update(camera="wide", move="static")        # a new place opens on a wide shot of it
        prev_set = cur_set
        if wipe_every and i and i % wipe_every == 0:
            shot["wipe"] = True                  # a blurred foreground wipe covers this cut (run_episode)
        if line_groups[i] is not None:
            shot["beat_group"] = line_groups[i]      # beats of one script line share one voice recording
        if speaker:
            shot["speaker"] = speaker
        if cur_set != set_name:
            shot["set"] = cur_set
        if "particles" not in shot:
            # embers come with real fire now (fire_pass): "The fire just... stopped." rained embers after [fire: off]
            if simple:                     # Story mode: only weather the line says is there, from that word on
                fx = weather_said(" ".join(SPEAKER.sub("", re.sub(r"\[[^\]]*\]", " ", l)) for j, l in enumerate(lines[:i + 1])
                                           if j == i or line_groups[i] is not None and line_groups[j] == line_groups[i]))
            else:
                fx = [f for f in particles_for(text) or []
                      if f != "embers" or re.search(r"\b(lava|embers?|volcano\w*)\b", text, re.I)]
            if fx:
                shot["particles"] = fx
        # balloons + floating: she gets the balloons, lifts off, stays up, comes down
        if BALLOONS.search(text) and not HOT_AIR.search(f"{title} {script}") and not holding and not any(e["who"] == "balloons" for e in shot.get("events", [])):
            shot.setdefault("events", []).append({"who": "balloons", "do": "hold"})
            holding = True
        if any(e["who"] == "balloons" and e["do"] == "hold" for e in shot.get("events", [])):
            holding = True
        if not airborne and FLOAT_UP.search(text) and "action" not in d and not shot.get("set"):
            shot["action"] = "float_up"
        elif airborne and LANDING.search(text) and "action" not in d:
            shot["action"] = "land"
            if holding and re.search(r"\bpop", text, re.I):
                shot.setdefault("events", []).append({"who": "balloons", "do": "vanish"})
                holding = False
        elif airborne and not holding and line_no >= float_line + FLOAT_LINES and "action" not in d:
            # nothing holds her up: she comes down after the lift-off line and the next one. Writers ask for
            # [float_up] and never land her - she floated the rest of the video (two production videos, 2026-11-27)
            shot["action"] = "land"
        if shot.get("action") == "float_up":
            airborne = True
            float_line = line_no
        elif shot.get("action") == "land":
            airborne = False
        elif airborne and shot.get("action") in GROUND_ONLY:
            shot["action"] = "idle"          # up in the air: no sitting or walking - just hover
            shot.pop("to", None)
        _stage_for_events(shot, d)
        for ev in shot.get("events", []):
            if ev["who"] not in cast:
                cast[ev["who"]] = {"type": cast_kind(ev["who"]), "looks": ev["who"].replace("_", " ")}
        if shot.get("action") in catalog.MOVE_ANIMS:
            shot.setdefault("to", _pick_dest(marks, pos, visits))
            a_, b_ = _xy(sets, cur_set, pos), _xy(sets, cur_set, shot["to"]) if isinstance(shot["to"], str) else None
            if a_ and b_ and b_[1] - a_[1] > 1.0 and abs(b_[1] - a_[1]) > abs(b_[0] - a_[0]) \
                    and shot.get("camera") not in ("lead", "back", "side", "silhouette", "tiny"):
                # walking away from the camera: from the front that's her back for the whole line - a camera
                # ahead of her looking back shows her face (side still showed her three-quarters from behind).
                # Also when the script named the camera: "[mid, run_to, center]" was her back (2026-11-27)
                shot.update(camera="lead", move="follow")
            pos = shot["to"]
            visits[pos] = visits.get(pos, 0) + 1
        elif shot.get("action") == "point":
            # what she points at: "[point machine]", else a place named in the line, else the thing she stands at
            whole = line_text.get(line_groups[i], raw) if line_groups[i] is not None else raw
            words = set(re.findall(r"[a-z]+", re.sub(r"\[[^\]]*\]", " ", whole.lower())))
            named = [m for m in marks if m not in PLAIN_MARKS and set(m.split("_")) <= words]
            near = pos if pos in marks and pos not in PLAIN_MARKS and HANDLING.search(text) else None
            at = shot.get("at") or shot.pop("to", None) or (named[0] if named else None) or near
            if at:
                shot["at"] = at
                a_ = _xy(sets, cur_set, pos)
                b_ = at if isinstance(at, (list, tuple)) else _xy(sets, cur_set, at)
                if a_ and b_ and b_[1] - a_[1] > 1.0 and abs(b_[0] - a_[0]) < b_[1] - a_[1] \
                        and "camera" not in d:
                    # it's behind her: from the front no arm pose reads as "back there" (her arm only swings out
                    # sideways), from the side the arm reaching back and the thing itself are both in frame
                    shot.update(camera="side", move="static")
        else:
            shot.pop("to", None)
        # "+mom enter from_left Mom! You're..." - a stage direction the AI wrote after the brackets: it was spoken
        # and captioned ("from left mom"). A leading +name followed by verbs / from_x / places is a direction.
        lead = re.match(r"\s*\+([A-Za-z0-9_]+)((?:\s+[a-z_]+)*)", text)
        if lead:
            words = lead.group(2).split()
            n = 0
            while n < len(words) and (words[n] in catalog.CAST_VERBS or words[n] in catalog.ANIMS
                                      or words[n].startswith("from_") or words[n] in marks):
                n += 1
            if n:
                who = lead.group(1).lower()[:24]
                ev = {"who": who, "do": next((w for w in words[:n] if w in catalog.CAST_VERBS or w in catalog.ANIMS), "enter")}
                side = next((w[5:] for w in words[:n] if w.startswith("from_") and w[5:] in catalog.FROM_SIDES), None)
                if side:
                    ev["from"] = side
                if not any(e["who"] == who and e.get("do") == ev["do"] for e in shot.get("events") or []):
                    shot.setdefault("events", []).append(ev)
                cast.setdefault(who, {"type": cast_kind(who), "looks": who.replace("_", " ")})
                rest = lead.group(2).split(None, n)
                text = (rest[n] if len(rest) > n else "") + text[lead.end():]
        for who in re.findall(r"\+([a-z0-9_]+)", text, re.I):    # "Hi there, +tiny_dragon!" (outside the brackets)
            who = who.lower()[:24]
            if who not in cast and not any(e["who"] == who for s in shots for e in s.get("events", [])):
                shot.setdefault("events", []).append({"who": who, "do": "enter"})
                cast[who] = {"type": cast_kind(who), "looks": who.replace("_", " ")}
        text = re.sub(r"\+([A-Za-z0-9_]+)", lambda m: m.group(1).replace("_", " "), text)   # said as "tiny dragon"
        shot["line"] = re.sub(r"\s{2,}", " ", re.sub(r"\[[^\]]*\]|\([^)]*\)", "", text)).strip() or text
        if "sfx" not in shot:
            # a trigger word always counts; the action's sound only on a line's first beat, and never the same
            # sound twice in a row inside one line ("" = none, so the render doesn't add it back)
            fx = sfxlib.trigger(text) or (sfxlib.ACTION_SFX.get(shot.get("action") or "") if starts_line else None)
            same_line = not starts_line and shots and shots[-1].get("beat_group") == shot.get("beat_group")
            if fx and same_line and shots[-1].get("sfx") == fx:
                fx = None
            if fx or sfxlib.suggest(text, shot.get("action")):
                shot["sfx"], shot["sfx_auto"] = fx or "", True      # not asked for: a fall still thuds beside it
        prev_cam = shot["camera"]
        if not airborne and shot.get("action") != "land" and not (
                AIR_WORDS.search(cur_set) if str(cur_set).startswith("new:") else (sets.get(cur_set) or {}).get("air")):
            shot["_auto"] = [action if own and "action" not in d and "want" not in d else None,
                             None if "expression" in d else shot.get("expression"), mood]
        me = list(pos) if isinstance(pos, (list, tuple)) else _xy(sets, cur_set, pos)
        shot["_xy"] = [float(me[0]), float(me[1])] if me else None       # where she ends this shot (show_topic)
        shots.append(shot)
    take_arrivals(shots, cast, mains, set_name)
    # someone who walks in and talks in the same shot says the line walking, often with their back to the camera:
    # they arrive during the shot before instead, so they're there and turned to her when they speak
    for k in range(1, len(shots)):
        sp = shots[k].get("speaker")
        evs = shots[k].get("events") or []
        arrive = [e for e in evs if e["who"] == sp and e.get("do") in ("enter", "run_to", "walk_to", "crash_in")]
        if not arrive or shots[k - 1].get("set", set_name) != shots[k].get("set", set_name) \
                or any(e["who"] == sp for e in shots[k - 1].get("events") or []) or shots[k - 1].get("cutaway"):
            continue
        for e in arrive:
            evs.remove(e)
            shots[k - 1].setdefault("events", []).append(e)
        if shots[k - 1].get("camera") not in ARRIVAL_CAMS:
            shots[k - 1]["camera"] = "medium"            # wide enough to see them arrive beside her
        if not evs:
            shots[k].pop("events")
    # she walks too much (the user, twice): at most MAX_WALKS walks in a video, the opening walk-in included -
    # later ones stay where she is and the camera does the moving
    walks = [k for k, s in enumerate(shots) if s.get("action") in catalog.MOVE_ANIMS]
    for k in walks[MAX_WALKS:]:
        s = shots[k]
        s["action"] = "look_around" if s.get("expression") in ("surprised", "scared") else "idle"
        s.pop("to", None)
        if s.get("move") == "follow":
            s["move"] = "push_in"
        if k:                     # she stays where she was until her next real walk
            j = k
            while j < len(shots) and (j == k or shots[j].get("action") not in catalog.MOVE_ANIMS):
                shots[j]["_xy"] = shots[k - 1].get("_xy")
                j += 1
    if auto_fx:
        story_weather(shots, f"{title} {script}", set_name)
        vices(shots, cast)
    magnifiers(shots, cast, auto=auto_fx)       # "[magnify: germs]" always; by itself only with auto_fx
    held_things(shots, cast, auto=auto_fx)      # "[hold: toaster]" always; from the line's words only with auto_fx
    hats(shots)                                 # "[hat: propeller]" stays on until "[hat: off]"
    place_signs(shots, cast, auto=auto_fx and ok("signs"))     # "[sign: PRAGUE / 1601]" and a sign where the story moves on
    if auto_fx:
        if not calm:
            face_closeups(shots, cam="fisheye" if fisheye else "closeup")
    if fisheye:              # a wink / blush / eye-roll the script asked for: straight into the fisheye too
        for s in shots:
            if s.get("expression") in ("wink", "blush", "eyeroll") and not s.get("_set_cam") \
                    and not s.get("speaker") and s.get("action") not in catalog.MOVE_ANIMS and not s.get("cutaway"):
                s["camera"], s["move"] = "fisheye", "static"
    conversations(shots, {"main"} | set((speakers or {}).values()))
    # a framed painting with a year plate, full screen, on a line that says a year (or "[frame: ...]")
    direct_story.framed_pictures(shots, cast, title, auto=auto_fx and camera not in catalog.CAMERAS and not vibe
                                 and ok("frames"))
    if auto_fx:
        if topic and camera not in catalog.CAMERAS and not stroll and not vibe and ok("things"):   # (selfie / walking / dancing duo)
            show_topic(shots, cast, title)
        gestures(shots)
    if story_fx:
        eye_contact(shots)
    hugs(shots, cast, set((speakers or {}).values()))
    for k, s in enumerate(shots[1:], 1):          # a head pat lasts the whole line (one beat was a second of reaching)
        prev = shots[k - 1]
        if prev.get("action") in LINE_LONG and s.get("beat_group") is not None \
                and s.get("beat_group") == prev.get("beat_group") and s.get("action") in ("idle", None) \
                and not s.get("speaker"):
            s["action"] = prev["action"]
    for k, s in enumerate(shots[1:], 1):          # a window drag (desktop videos) lasts its line too
        prev = shots[k - 1]
        if prev.get("drag") and s.get("beat_group") is not None and s.get("beat_group") == prev.get("beat_group"):
            s["drag"] = True
    if auto_fx and not calm:
        reactions(shots)
        if ok("emotes"):
            emotes(shots)
    for s in shots:
        if s.get("emote") == "":
            s.pop("emote")            # "[emote: off]" kept the automatic ones away; nothing to draw
    low_poses(shots)
    fire_pass(shots, cast)
    set_mood(shots, set_name, weather=weather, light=light, line_voice=line_voice, loop_end=loop_end, calm=calm)
    direct_story.mood_light_fx(shots)
    if stroll:
        walk_and_talk(shots, {w for w, c in (cast or {}).items() if c.get("type") == "person"})
    if party:                              # Party chaos: everyone dances
        direct_story.party(shots)
    if couch:                              # Couch date: on the sofa, touches, a kiss from several angles
        direct_story.couch_date(shots, ["main"] + [v for v in dict.fromkeys((speakers or {}).values()) if v != "main"])
    if vibe:                               # Duo vibe: movement over words
        direct_story.vibe(shots, {"main"} | set((speakers or {}).values()))
    if montage_end:                        # the last line as a burst of quick cuts
        direct_story.montage_end(shots)
    if camera in catalog.CAMERAS:          # a template that films the whole video one way ("Talk to you": selfie)
        for s in shots:                    # - also over the writer's own camera words ([wide] broke the phone call)
            if not s.get("cutaway") and not s.get("show"):
                s["camera"], s["move"] = camera, "static"
                if s.get("action") in catalog.MOVE_ANIMS:
                    s["action"] = "idle"
                    s.pop("to", None)
    phone_screens(shots)                   # phone mode: the call screen frames her close
    direct_story.gadgets(shots, cast)      # invented machines: on stage beside her, also from their name sign alone
    direct_story.limit_things(shots, cast, title)   # 3 things a video at most, none named "tiny" / "melts"
    direct_story.only_full_screen(shots, cast)      # a building: a cutaway, never small beside her
    direct_story.place_objects(shots, cast)   # "+x appear object" (the visual plan): beside her, demo-sized
    direct_story.no_close_holds(shots, cast)  # nothing in her hand on selfie shots (it filled the lens)
    direct_story.settle_things(shots, cast)   # things stay 2 lines at least, no same-shot flashes
    if camera != "pov":
        direct_story.point_at_things(shots, cast)
    direct_story.limit_meters(shots)          # a meter changes 3 times a video at most
    direct_story.grow_shrink(shots, cast)     # "the shadow grows": it really grows
    if extras is not None:                     # the other on-screen extras stay out, the script's own too
        for s in shots:
            if s.get("hud"):
                s["hud"] = [h for h in s["hud"] if not isinstance(h, dict) or h.get("kind") in extras
                            or h.get("kind") not in templates.HUD_EXTRAS]
                if not s["hud"]:
                    s.pop("hud")
    if auto_fx and camera != "pov":             # a recap line cuts back to each thing it names
        direct_story.recap_cutaways(shots, cast)
    if camera not in catalog.CAMERAS and not vibe and not montage_end and not cams:
        direct_story.steady_cameras(shots)     # one camera a line: beats punch in / out, no angle every 2 words
        direct_story.frame_holds(shots, cast)  # a close-up while she holds something cut the thing out of frame
    if story_fx:                           # "a giant wave engulfed the city": it happens (after the cameras: a quake shakes)
        direct_story.big_events(shots, cast, set_name, title, calm)
    direct_story.trips(shots)              # last: whatever chose the camera, a fall is filmed whole
    if camera == "pov":                    # POV videos: you look through your own eyes to the end, whatever happens
        for s in shots:
            if s.get("cutaway") or s.get("show"):
                continue
            s["camera"], s["move"] = "pov", "shake" if s.get("big") else "static"
            for k in ("both", "pair", "stroll", "talk_to"):     # (a two-shot is filmed from 4 m, talk_to = her profile)
                s.pop(k, None)
            if s.get("action") in JUMPS:   # (from this low a jump shows up her skirt: Blender lifts the camera)
                s["action"] = "celebrate"
    if vibe or party:                      # (they dance)
        for s in shots:
            s.pop("_auto", None)
    elif not cams_first:                   # (a method video: method.finish, when its cameras and pictures are there)
        direct_story.vary_moves(shots, title or script, avoid, calm)
    for s in shots:
        s.pop("_set_expr", None)
        s.pop("_set_cam", None)
        s.pop("_xy", None)
        s.pop("_place", None)
    _merge_cutaway_beats(shots)
    settle_arrivals(shots)
    tidy_events(shots, cast)
    apply_styles(shots, cast)
    if auto_fx and not calm and not vibe and not stroll and not couch and camera not in catalog.CAMERAS \
            and not any(s.get("phone") or s.get("desk") for s in shots):
        if deadpan:
            direct_story.deadpan(shots)        # a silent deadpan look after the biggest line
        if teaser:
            direct_story.teaser(shots, title, set_name)   # the absurd moment first, then "Okay. Let me explain."
    return {"start": start,
            "shots": shots,
            "cast": in_use_cast(shots, cast)}


if __name__ == "__main__":
    import json
    demo = """Okay! First day running my very own cafe. Nya!
How hard can making coffee be?
Step one. Turn on the big shiny machine.
Why is it HISSING at me?!
[low, angry] Fine. I'll hiss back. Hsssss!
It worked. I am a genius barista.
[+mom enter] Mom?! Why are you here?
[+car crash_in from_left] AND WHY IS THERE A CAR IN MY CAFE?!"""
    print(json.dumps(direct(demo, "cafe", "door"), indent=1))


def characters_named(script, main, co=()):
    import settings as S
    """Your other characters the script brings in by name ("[+rosie enter] Rosie: ..." - the puppygirl profile's name
    is Rosie) without being picked as co-stars: they're co-stars, not a cast thing to design (2026-12-10)."""
    out = []
    low = str(script or "").lower()
    for cid in S.character_ids():
        if cid == main or cid in co:
            continue
        try:
            names = [n.lower() for n in S.speaker_names(S.load_character(cid)) + [cid]]
        except Exception:
            continue
        for n in names:
            slug = re.sub(r"[^a-z0-9]+", "_", n).strip("_")
            if slug and re.search(rf"(?m)\+{re.escape(slug)}\b|^(?:\[[^\]]*\]\s*)*{re.escape(n)}\s*:", low):
                out.append(cid)
                break
    return out
