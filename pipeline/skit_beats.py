"""
Skits: when everything happens. Plain Python without Blender or numpy: the job, Blender and the sound maker all read it, so a
moment that is seen and heard is written once, here.

    SHAPES     the stories: which gags in which order, and the lines (role "a" = the main character, "b" = the other one)
    filled     a shape with the characters' names in its lines
    clock      how long each shot is: every cut lands on a beat, a longer line makes its shot longer by whole beats
    pieces_at  when each caption piece of a line begins
    cues       every sound effect of a shot, SOUNDS says what each one is
    turn       when the song changes from sneaky to cosy
    ass        the subtitle file (captions and watermark), laid out at 216x384
"""
import copy
import math
import textwrap
import unicodedata

BEAT = .5                   # seconds: 120 beats a minute
FPS = 30
PIECE = 20                  # letters a caption piece may have
STAY = .2                   # seconds a caption stays after the voice
NEAR = .3                   # seconds: a caption piece moves at most so far to the pause it begins after
CHAT = 230, 322             # the picture's rows between which messages stand: who texts has face and phone above them (skit_scene)
BUBBLE_EARLY = .12          # seconds a message is there before it is read aloud
BUBBLE, SMALL = 16, 12      # the size of a message's letters, and of "Seen"
BUBBLE_WIDE, PAD = 180, 4   # pixels a row of it may have, and round the rows


def _gag(id, *lines, tail, least):
    """lines: (key, pause before it); tail: seconds after the last one; least: the shortest the shot may be."""
    return {"id": id, "lines": list(lines), "tail": tail, "least": least}


def _line(say, *show, seed=1):
    """show: the same words as captions; seed: which take of the voice."""
    return {"say": say, "show": list(show), "seed": seed}


SHAPES = {
    "cake_heist": {
        "name": "The 3 AM cake heist", "place": "kitchen", "roles": ("a", "b"),
        "cover": ("peek", 2),                     # the gag and its second that become the cover
        "gags": [
            _gag("clock", ("a1", .5), tail=.6, least=3),
            _gag("peek", ("b1", .9), tail=.4, least=3),
            _gag("ask", ("a2", .35), tail=.2, least=1.5),
            _gag("me", ("b2", .15), tail=.4, least=2),
            _gag("can", ("a3", .25), tail=.2, least=1.5),
            _gag("yes", ("b3", .1), tail=.5, least=2),
            _gag("laser", ("a4", .3), tail=2.4, least=5),
            _gag("dot", ("b4", 1.2), ("a5", .4), tail=.4, least=4.5),
            _gag("pounce", tail=0, least=3),
            _gag("pointer", tail=0, least=2),
            _gag("fridge", ("a6", 1.6), ("b6", .8), tail=.9, least=6),
            _gag("lights", ("b7", 1.2), ("a7", .5), tail=.5, least=6),
            _gag("cereal", ("a8", .7), ("b8", .35), tail=1.6, least=5),
        ],
        "lines": {
            "a1": _line("Three in the morning. One target.", "Three in the morning", "One target"),
            "b1": _line("The last slice of cake!", "The last slice", "of cake!", seed=3),
            "a2": _line("Any guard dogs?", "Any guard dogs?"),
            "b2": _line("Just one. Me!", "Just one", "Me!"),
            "a3": _line("Can you be bribed?", "Can you be bribed?", seed=2),
            "b3": _line("Yes! With cake!", "Yes!", "With cake!"),
            "a4": _line("Lasers. Stay low.", "Lasers", "Stay low"),
            "b4": _line("{a}, don't.", "{a} don't", seed=3),
            "a5": _line("Relax. I'm a professional.", "Relax", "I'm a professional"),
            "a6": _line("{b}. Where is the cake?", "{b}", "Where is the cake?"),
            "b6": _line("I guarded it. With my tummy!", "I guarded it", "With my tummy!", seed=2),
            "b7": _line("Why are we sneaking? We live here!", "Why are we sneaking?", "We live here!", seed=3),
            "a7": _line("It's more fun this way.", "It's more fun", "this way"),
            "a8": _line("Tomorrow, the cookie jar.", "Tomorrow", "the cookie jar"),
            "b8": _line("Yes! Woof, woof!", "Yes!", "Woof woof!"),
        },
    },
}

# ---- moments that are seen AND heard: seconds in the shot. The gag named behind each one reads it, cues() too
TICK = BEAT                 # clock: the red hand jumps a step
TARGET_EARLY = .08          # clock: the cake is there this long before the line's second caption ("One target")
POPUP_AT = (.15, .60)       # peek: a, then b starts to come up behind the table
HAND_EARLY = .12            # me: b's hand starts to go up this long before the second caption ("Me!")
STEP = BEAT                 # laser: a foot lands (a whole walk cycle = 2 steps)
HOP_AT = 1.875              # laser: b is at the top of the jump over the beam ...
HOP_HALF = .34              # laser: ... and leaves / touches the floor this long before / after it
LASER_CUTS = (1, 2.5)       # laser: the camera shows all of them from here to here, only while a is down
DOT_AT = .10                # dot: the red dot flies in
JUMPS = 6                   # pounce: so many jumps ...
JUMP = BEAT                 # pounce: ... one each
JUMP_LAND = .275            # pounce: hands on the floor, this long after each jump began; then the dot slips away
CLICK_AT = (.12, 1.10)      # pointer: the light pen clicks; at the second one b winks
DOOR_AT = .03               # fridge: the door starts to open, the light with it
GONE_AT = .95               # fridge: they see the empty plate, their faces fall
LIGHT_AT = .50              # lights: the lamp goes on (squinting too, and the song turns cosy)
LEAN_AFTER = .20            # cereal: after the last line they lean together
RATTLE_AFTER = .50          # cereal: after the last line the cookie jar starts to shake

# ---- the sounds. "wood", "slide", "thud", "vibe", "boop", "cling", "hum" and "air" are the makers of the handmade sound.py:
#   wood(f)       knock .18 s: sin f + .5 sin 2.71f, fading e^-42t, + .25 noise 600-4000 Hz e^-90t
#   slide(f0,f1,d) whistle from f0 to f1 Hz in d s (even in pitch), 1.2 % vibrato at 7 Hz, .03 s fades
#   thud(f,d)     sin that drops from 1.9f to f Hz (f + .9f e^-18t), fading e^-7t, + .5 noise under 260 Hz e^-14t
#   vibe(m,d)     vibraphone note m (MIDI): sin f + .25 sin 4f e^-9t, fading e^-2.6t, 35 % tremolo at 5.5 Hz
#   boop(f)       .12 s, f Hz rising by 480 Hz a second, e^-24t
#   cling(f)      glass .12 s: sin f, e^-45t
# Straight fades in / out against clicks: wood .0008 / .01 s, vibe .003 / .08, thud and boop .004 / .01, cling .001 / .01.
# Noise bands are soft: gain 1/sqrt(1+(low/f)^6) and 1/sqrt(1+(f/high)^6). Each sound is made at full level, the cue's `loud` scales it.
SOUNDS = {
    "tick": "clock tick, wood(1200)",
    "tock": "clock tock, wood(1500)",
    "target_1": "the target's chord, note 1: vibe(69, 1.3)",
    "target_2": "the target's chord, note 2: vibe(72, 1.3)",
    "target_3": "the target's chord, note 3: vibe(76, 1.3)",
    "target_4": "the target's chord, note 4: vibe(81, 1.3)",
    "target_thud": "deep thud under the target's chord, thud(60, .5)",
    "popup_low": "a pops up, slide(340, 612, .16)",
    "popup_high": "b pops up, slide(460, 828, .16)",
    "hand_up": "a hand goes up, slide(500, 900, .12)",
    "hum": "electric hum as long as the cue's `long`: sin 110 + .5 sin 220.7 + .3 sin 331 Hz, 30 % tremolo at 9 Hz, fades .15 in and .2 out",
    "step_low": "tiptoe step, wood(210)",
    "step_high": "tiptoe step, wood(250)",
    "hop_up": "jump over the beam, slide(330, 760, .3)",
    "hop_land": "landing after the hop, thud(120, .25)",
    "dot_in": "the red dot flies in, slide(1800, 900, .35)",
    "pounce_up": "a pounce begins, slide(420, 820, .18)",
    "pounce_land": "hands on the floor, thud(110, .22)",
    "pounce_miss": "the dot got away, boop(1300)",
    "pointer_click": "the light pen's click, wood(2400)",
    "fridge_air": "the fridge opens: noise 120-900 Hz, .6 s, swelling and fading (Hann window)",
    "glow_1": "fridge light, note 1: vibe(72, 1.2)",
    "glow_2": "fridge light, note 2: vibe(76, 1.2)",
    "glow_3": "fridge light, note 3: vibe(79, 1.2)",
    "glow_4": "fridge light, note 4: vibe(84, 1.2)",
    "oh_no_1": "the cake is gone, note 1: vibe(63, .9)",
    "oh_no_2": "the cake is gone, note 2: vibe(60, .9)",
    "oh_no_3": "the cake is gone, note 3: vibe(57, .9)",
    "click_high": "light switch, wood(1900)",
    "click_low": "light switch, its lower second half, wood(1300)",
    "sweet_1": "happy end, note 1: vibe(84, 1.0)",
    "sweet_2": "happy end, note 2: vibe(88, 1.0)",
    "sweet_3": "happy end, note 3: vibe(91, 1.0)",
    "rattle_1": "cookie jar, cling(2300)",
    "rattle_2": "cookie jar, cling(2390)",
    "rattle_3": "cookie jar, cling(2480)",
}


def filled(shape, names):
    """A copy of the shape with the names in its lines; captions without commas and full stops, none over PIECE letters.
    shortcut: a single word over PIECE letters stays whole, cut it when a character really has such a name."""
    shape = copy.deepcopy(shape)

    def put(text):
        for role, name in names.items():
            text = text.replace("{%s}" % role, " ".join(name.split()))
        return text
    for line in shape["lines"].values():
        line["say"] = put(line["say"])
        line["show"] = [p for piece in line["show"] for p in textwrap.wrap(put(piece).replace(",", "").replace(".", ""), PIECE,
                                                                         break_long_words=False, break_on_hyphens=False)]
    return shape


def clock(shape, seconds):
    """[{"id", "start", "dur", "v": [[start, end] of each line, in the shot], "keys"}]; seconds: how long each line's voice is."""
    shots, start = [], 0
    for gag in shape["gags"]:
        x, v = 0, []
        for key, pause in gag["lines"]:
            end = x + pause + seconds[key]
            v.append([round(x + pause, 3), round(end, 3)])
            x = end
        # rounded first: a hair over a beat is no reason for one more
        dur = math.ceil(round(max(gag["least"], x + gag["tail"]) / BEAT, 6)) * BEAT
        shots.append({"id": gag["id"], "start": start, "dur": dur, "v": v, "keys": [k for k, _ in gag["lines"]]})
        start += dur
    return shots


def pieces_at(pieces, starts, seconds, sounds=()):
    """When each caption piece begins in its line. starts: when each spoken word begins (`run_episode.word_starts`), or None.
    Not one time per word, or times that make no sense: the line is shared out by letters.
    sounds: [(when the voice begins again, how long it was quiet before)]: a piece begins there when one is near, word times are
    up to .3 s off beside a pause. The first piece begins with the first sound."""
    at = _by_words(pieces, starts, seconds)
    if not sounds:
        return at
    out = [sounds[0][0]]
    for t in at[1:]:
        # the longer the pause, the further it may be: a word goes on after a tiny one
        near = max(sounds[1:], key=lambda s: 2 * s[1] - abs(s[0] - t), default=(t, 0))
        out.append(near[0] if abs(near[0] - t) < min(NEAR, 2 * near[1]) else t)
    return out if _long_enough(out, seconds) else at


def _long_enough(at, seconds):
    return all(b - a >= .1 for a, b in zip(at, at[1:] + [seconds]))       # (shorter = it would only flash)


def _by_words(pieces, starts, seconds):
    words = [len(p.split()) for p in pieces]
    if starts and len(starts) == sum(words):
        at = [0] + [starts[sum(words[:i])] for i in range(1, len(pieces))]
        if _long_enough(at, seconds):
            return at
    letters = [len(p.replace(" ", "")) for p in pieces]
    return [seconds * sum(letters[:i]) / sum(letters) for i in range(len(pieces))]


def cues(shot, at):
    """The sound effects of a shot: [{"sound" (in SOUNDS), "t" seconds in the shot, "loud", "side" -1 left to 1 right, "long"}],
    `long` only for a hum. at: `pieces_at` of every line."""
    out, id, dur, v = [], shot["id"], shot["dur"], shot["v"]

    def put(sound, t, loud, side=0, **long):
        out.append({"sound": sound, "t": round(t, 3), "loud": loud, "side": side, **long})

    def second():           # when the first line's last caption comes
        return v[0][0] + at[shot["keys"][0]][-1]
    if id == "clock":
        target = second() - TARGET_EARLY
        for k in range(math.ceil(target / TICK)):
            put("tock" if k % 2 else "tick", k * TICK, .22)
        for i in range(4):
            put(f"target_{i + 1}", target + i * .03, .12)
        put("target_thud", target, .5)
    elif id == "peek":
        put("popup_low", POPUP_AT[0] + .05, .10)
        put("popup_high", POPUP_AT[1] + .05, .10)
    elif id == "me":
        put("hand_up", second() - HAND_EARLY, .10, .2)
    elif id == "laser":
        put("hum", 0, .035, long=dur)
        for k in range(int(dur / STEP) - 1):      # none in the last half second
            put("step_high" if k % 2 else "step_low", .05 + k * STEP, .13, -.2)
        put("hop_up", HOP_AT - .275, .12, .2)
        put("hop_land", HOP_AT + HOP_HALF + .005, .4, .2)
    elif id == "dot":
        put("dot_in", DOT_AT - .05, .06, .4)
    elif id == "pounce":
        for k in range(JUMPS):
            put("pounce_up", k * JUMP, .10)
            put("pounce_land", k * JUMP + JUMP_LAND - .005, .55)
            put("pounce_miss", k * JUMP + JUMP_LAND + .065, .12)
    elif id == "pointer":
        for t in CLICK_AT:
            put("pointer_click", t, .35)
    elif id == "fridge":
        put("fridge_air", DOOR_AT - .01, .25)
        for i in range(4):
            put(f"glow_{i + 1}", DOOR_AT + .27 + i * .06, .09)
        for i in range(3):
            put(f"oh_no_{i + 1}", GONE_AT + .03 + i * .16, .11)
        put("hum", DOOR_AT + .37, .018, long=round(dur - DOOR_AT - .37, 3))
    elif id == "lights":
        put("click_high", LIGHT_AT, .8)
        put("click_low", LIGHT_AT + .03, .4)
    elif id == "cereal":
        for i in range(3):
            put(f"sweet_{i + 1}", v[-1][1] + LEAN_AFTER + .05 + i * .09, .09)
        for k in range(8):
            put(f"rattle_{k % 3 + 1}", v[-1][1] + RATTLE_AFTER + .05 + k * .12, .06)
    return out


def turn(shots):
    """The second in the video when the song changes from sneaky to cosy."""
    return next(s["start"] for s in shots if s["id"] == "lights") + LIGHT_AT


STYLES = "Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY," \
         "Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding"
HEAD = f"""[Script Info]
ScriptType: v4.00+
PlayResX: 216
PlayResY: 384
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: {STYLES}
Style: C,Arial Black,19,&H00FFFFFF,&H00FFFFFF,&H00181010,&H00181010,-1,0,0,0,100,100,1,0,1,2,1,2,6,6,62,1
Style: Mark,Arial Black,11,&H40FFFFFF,&H40FFFFFF,&H80000000,&H80000000,-1,0,0,0,100,100,0,0,1,0,1,3,5,5,12,1

[Events]
Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text
"""


def _time(t):
    c = round(t * 100)
    return f"{c // 360000}:{c // 6000 % 60:02d}:{c // 100 % 60:02d}.{c % 100:02d}"


def _plain(text):
    """Nothing in a name or a line can be a subtitle command."""
    return " ".join(text.translate(str.maketrans("", "", "{}\\")).split())


def _wide(text, size):
    """Pixels, by the font's own widths; letters as wide as they are high (Japanese) come from another font."""
    from fonts import text_width
    full = [c for c in text if unicodedata.east_asian_width(c) in "WF"]
    return text_width("".join(c for c in text if c not in full), "Arial Black", size) + size * len(full)


def _rows(text, size):
    """The text in rows of a message; a word that is too long goes on in the next one."""
    rows = [""]
    for word in text.split():
        if rows[-1] and _wide(f"{rows[-1]} {word}", size) <= BUBBLE_WIDE:
            rows[-1] += f" {word}"
            continue
        rows += [""] if rows[-1] else []
        for c in word:
            if rows[-1] and _wide(rows[-1] + c, size) > BUBBLE_WIDE:
                rows.append("")
            rows[-1] += c
    return rows


def _fitted(text, room):
    """(size, rows) of a message in so many rows of pixels: three rows of the usual size at most, else as large as all of it fits."""
    rows = _rows(text, BUBBLE)
    if len(rows) <= 3 and len(rows) * BUBBLE + 2 * PAD <= room:
        return BUBBLE, rows
    return next((size, rows) for size in reversed(range(1, BUBBLE)) for rows in [_rows(text, size)] if len(rows) * size + 2 * PAD <= room)


def _bubble(who, y, w, h, colour, new, letters, ink="&H101018&"):
    """A message with its lower edge at y: [the shape, `letters` (their tags, and themselves)], as the texts of subtitle events. a = left, b = right."""
    x = 10 if who == "a" else 200 - w
    corners = [(0, 3), (3, 0), (w - 3, 0), (w, 3), (w, h - 3), (w - 3, h), (3, h), (0, h - 3)]
    corners[6:] = [(8, h), (-4, h + 2), (0, h - 6)] if who == "a" else corners[6:]            # the tip, down at who wrote it
    corners[4:6] = [(w, h - 6), (w + 4, h + 2), (w - 8, h)] if who == "b" else corners[4:6]
    tags, text = letters

    def put(left, top):
        return f"{{\\an7\\q2\\fsp0\\shad0" + (f"\\move({left},{top + 5},{left},{top},0,90)" if new else f"\\pos({left},{top})")
    shape = "m " + " l ".join(f"{a} {b}" for a, b in corners)
    return [put(x, y - h) + f"\\bord1\\1c{colour}\\p1}}{shape}",
            put(x + PAD + 2, y - h + PAD) + f"\\bord0\\1c{ink}\\clip({x},{y - h},{x + w},{y}){tags}}}{text}"]


def _chat(shots, lines, colours):
    """The messages of the scenes in which they text (skit_story: a "chat" in the scene), as subtitle events: the newest at the bottom, the one before it
    above it and dimmer when there is room, a left and b right. An empty list for any other story."""
    marks, texts, out = [], [], []                          # marks: [(second, what is there from then on, the newest first)]
    for shot in shots:
        shows = shot.get("scene", {}).get("chat")
        if shows is None:
            marks += [(shot["start"], [])] if texts else []
            texts = []
            continue
        if shows:
            marks.append((shot["start"] + .4, [shows, *texts[:1]]))
        for key, (start, _) in zip(shot["keys"], shot["v"]):
            texts = [(key[0], _plain(lines[key]["say"])), *texts[:1]]
            marks.append((shot["start"] + start - BUBBLE_EARLY, texts))
    marks.append((shots[-1]["start"] + shots[-1]["dur"], []))

    def event(layer, a, z, text):
        out.append(f"Dialogue: {layer},{_time(a)},{_time(z)},C,,0,0,0,,{text}\n")

    def tint(who, k=1):
        return "&H%02X%02X%02X&" % tuple(round(k * int(colours[who][i:i + 2], 16)) for i in (5, 3, 1))
    for (a, there), (z, _) in zip(marks, marks[1:]):
        y, shows = CHAT[1], there[0] if there and isinstance(there[0], str) else ""
        messages = there[1:] if shows else there
        if shows == "seen":
            left = messages[0][0] == "a"
            event(1, a, z, f"{{\\an{1 if left else 3}\\pos({12 if left else 198},{y})\\fs{SMALL}\\fsp0\\shad0}}Seen")
            y -= SMALL + 2
        elif shows:
            who, h = "ba"["ab".index(messages[0][0])], 19
            for n in range(int((z - a) / .3) + 1):          # one dot, two, three, and again
                dots = " ".join(f"m {x} 3 l {x + 5} 3 l {x + 5} 8 l {x} 8" for x in range(0, 9 * (n % 3 + 1), 9))
                if _time(begin := a + .3 * n) < _time(z):
                    for layer, text in enumerate(_bubble(who, y, 36, h, tint(who), not n, ("\\p1", dots))):
                        event(layer, begin, min(begin + .3, z), text)
            y -= h + 5
        for i, (who, say) in enumerate(messages):
            size, rows = _fitted(say, y - CHAT[0]) if not i else (BUBBLE, _rows(say, BUBBLE))
            h = len(rows) * size + 2 * PAD
            if y - h < CHAT[0]:
                break
            w = math.ceil(max(_wide(row, size) for row in rows)) + 2 * PAD + 4
            for layer, text in enumerate(_bubble(who, y, w, h, tint(who, .45 if i else 1), not i and not shows, (f"\\fs{size}", "\\N".join(rows)),
                                                  "&HFFFFFF&" if i else "&H101018&")):
                event(layer, a, z, text)
            y -= h + 5
            if size < BUBBLE:                               # a long one is alone
                break
    return out


def ass(shots, shape, at, seconds, watermark, colours):
    """The subtitle file. Captions pop in, white, from the second piece on in the speaker's colour ("#rrggbb" a role).
    An empty watermark = none. Where they text, the lines are messages."""
    out = HEAD
    if watermark:
        out += f"Dialogue: 2,{_time(0)},{_time(shots[-1]['start'] + shots[-1]['dur'])},Mark,,0,0,0,,{_plain(watermark)}\n"
    out += "".join(_chat(shots, shape["lines"], colours))
    for shot in shots:
        if shot.get("scene", {}).get("chat") is not None:
            continue
        for key, (start, _) in zip(shot["keys"], shot["v"]):
            r, g, b = (colours[key[0]][i:i + 2].upper() for i in (1, 3, 5))
            begins = [start + t for t in at[key]]
            ends = begins[1:] + [min(start + seconds[key] + STAY, shot["dur"])]
            for i, (a, z, piece) in enumerate(zip(begins, ends, shape["lines"][key]["show"])):
                colour = "{\\c&H%s%s%s&}" % (b, g, r) if i else ""
                out += f"Dialogue: 0,{_time(shot['start'] + a)},{_time(shot['start'] + z)},C,,0,0,0,," \
                       f"{{\\fscx80\\fscy80\\t(0,90,\\fscx100\\fscy100)}}{colour}{_plain(piece)}\n"
    return out
