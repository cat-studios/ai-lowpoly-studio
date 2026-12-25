"""Props that act (part 7 of "one method"): what a reacting prop (stock_act.py) does on its words. The states her shots
name (shot "act" = {"state", "word"}) become an explainer's moves (blender_cast.explain_moves), each only on its word in
its own shot. No AI, no Blender.

States: balance_scale "level" | "left" | "right" (the pan that is down, as the camera sees it); needle_gauge and
thermometer a share "0" to "1"; number_row "1" to "5"; act_globe "spin" (once round).
"""
import math
import re

import stock_act
import stock_props
import visuals

ACT_H = 1.1                    # metres: how tall one is shown at most (she is about 1.66 m; three shirts are 1.4 m)
TILT = {"level": 0, "left": -16, "right": 16}
ROW_LOOK = {"r_laundromat": "shirt_row"}       # the row in the place's own look (same part names and moves); by hand only
NAME_MAX = 6                   # letters: a longer name, or one on two lines, can't be read on a plate at 216x384


def moves_of(prop, states):
    """[(shot, state, word)] -> the moves that take the prop from one state to the next."""
    out, at, done = [], 160 * _rest(states) if prop == "needle_gauge" else 0, set()

    def add(k, word, part, do, **how):
        pivot = stock_act.PIVOTS.get(prop, {}).get(part)
        out.append({"part": part, "do": do, "word": word, "shot": k, "strict": True, **how,
                    **({"pivot": pivot} if pivot else {})})
    for k, state, word in states:
        if prop in ("balance_scale", "needle_gauge"):
            part, to = ("beam", TILT[state]) if prop == "balance_scale" else ("needle", 160 * _share(state))
            if abs(to - at) > 0.05:
                add(k, word, part, "turn", axis="y", amount=round(to - at, 2))
                at = to
            elif prop == "balance_scale" and not at:            # even, and it was: a little shake, it stays level
                add(k, word, part, "shake")
        elif prop == "number_row" and state not in done:        # (it stays up: a second time would lift it twice)
            done.add(state)
            add(k, word, f"item{state}", "slide", dir=[0, 0, 0.12])
            add(k, word, f"glow{state}", "slide", dir=[0, -0.03, 0.12])
        elif prop == "thermometer":                             # it rests half full: hot goes up, cold goes down
            add(k, word, "column", "fill", amount=_share(state), start=0.5)
        elif prop == "act_globe":
            add(k, word, "ball", "spin", axis="z", amount=0.5, seconds=2.0)
    return out


def _share(state):
    return max(0.0, min(1.0, float(state)))


def _rest(states):
    """Where the needle waits: at nought, or in the middle when the first share is a low one (else it would hardly move,
    and go up on "drops")."""
    return 0.5 if states and _share(states[0][1]) < 0.3 else 0


def plates(names):
    """The scale's two name plates, or []: both names or neither, and only what can be read."""
    names = [str(n).strip().upper() for n in names or []]
    if len(names) != 2 or not all(0 < len(n) <= NAME_MAX for n in names):
        return []
    return stock_act.name_plates(*names)


def def_for(prop, shots, info):
    """The definition of the cast member `info` (cast "act" = prop) for these shots. Its own fields: "names" [left, right]
    (scale), "count" 3-5 and "row" (ROW_LOOK's stock prop) (row: built for her right, blender_cast.explain_moves turns it round on her left)."""
    states = [(k, str(s["act"]["state"]), s["act"].get("word") or "") for k, s in enumerate(shots) if s.get("act")]
    n = None
    if prop == "number_row":
        n = str(max(3, min(5, max([int(info.get("count") or 0)] + [int(st) for _, st, _ in states]))))
    d = stock_props.stock_def(info.get("row") or prop, variant=n)
    if prop == "balance_scale":
        d["parts"] += plates(info.get("names"))
    if prop == "needle_gauge" and _rest(states):
        x, _, z = stock_act.PIVOTS[prop]["needle"]
        hand = next(p for p in d["parts"] if p["name"] == "needle" and p["shape"] == "box")
        hand.update(pos=[x, hand["pos"][1], z + math.hypot(hand["pos"][0] - x, hand["pos"][2] - z)], rot=[0, 0, 0])
    return dict(d, explainer=True, moves=moves_of(prop, states))


def scale(d):
    """How big def_for's prop is shown."""
    return stock_act.SHIRT_SCALE[d["variant"]] if d.get("stock") == "shirt_row" else min(1.0, ACT_H / d["height"])


def in_place(cast, idxs):
    """The cast for a pass over only these shots (run_episode.segment_episode): the moves' shot numbers count from its
    first one; a move of another pass gets -1 and never plays (the next turn makes up for it: move_frames)."""
    def move(mv):
        return dict(mv, shot=idxs.index(mv["shot"]) if mv["shot"] in idxs else -1)
    return {w: dict(i, **{"def": dict(i["def"], moves=[move(mv) for mv in i["def"]["moves"]])}) if i.get("act") else i
            for w, i in cast.items()}


# ---- what a save takes out (web/js/method.js keeps it sound while you edit) ----

NAMES = {"balance_scale": "balance scale", "needle_gauge": "gauge", "thermometer": "thermometer", "number_row": "numbered row", "act_globe": "globe"}


def _state_ok(prop, state, count):
    if not isinstance(state, str):
        return False
    if prop == "balance_scale":
        return state in TILT
    if prop == "act_globe":
        return state == "spin"
    if prop == "number_row":
        return state in [str(n) for n in range(1, count + 1)]
    return bool(re.fullmatch(r"\d+(?:\.\d+)?", state)) and float(state) <= 1


def check(ep):
    """Raises ValueError (why, for the page) for a prop the render would stop at or show wrongly. A word she doesn't say any
    more is none: it stands still there, and the page says so (method.js actStill)."""
    shots = [s if isinstance(s, dict) else {} for s in ep.get("shots") or []]
    cast = ep.get("cast") if isinstance(ep.get("cast"), dict) else {}
    props = {w: i for w, i in cast.items() if isinstance(i, dict) and i.get("act")}
    on = [k for k, s in enumerate(shots) if s.get("act")]
    if not props and not on:
        return
    if len(props) != 1:
        raise ValueError("a video has one, not several" if props else "it isn't in the cast any more")
    (who, info), = props.items()
    prop, count = info["act"], info.get("count", 5)
    if not isinstance(prop, str) or prop not in NAMES or info.get("row") not in (None, *ROW_LOOK.values()):
        raise ValueError("there's no such prop")
    if not isinstance(count, int) or not 3 <= count <= 5 or not (info.get("names") is None or isinstance(info["names"], list)):
        raise ValueError(f"the {NAMES[prop]} can't be read")
    if not on:
        raise ValueError(f"the {NAMES[prop]} has no clip left where it moves")
    for k in on:
        a = shots[k]["act"]
        if not isinstance(a, dict) or not _state_ok(prop, a.get("state"), count):
            raise ValueError(f"the {NAMES[prop]} can't show what clip {k + 1} asks")
        if not isinstance(a.get("word"), str):
            raise ValueError(f"the {NAMES[prop]} has no word to move on in clip {k + 1}")
        if (shots[k].get("show") or {}).get("who") != who:
            raise ValueError(f"the camera misses the {NAMES[prop]} in clip {k + 1}")
    place = lambda k: shots[k].get("set") or ep.get("set")      # noqa: E731
    came, left = ([k for k, s in enumerate(shots) for e in s.get("events") or [] if isinstance(e, dict) and e.get("who") == who and e.get("do") == do]
                  for do in ("appear", "vanish"))
    if len(came) != 1 or came[0] > on[0] or len(left) > 1 or left and left[0] <= on[-1] or len({place(k) for k in (*came, *on, *left)}) > 1:
        raise ValueError(f"the {NAMES[prop]} comes or goes at the wrong moment")


def mend(ep):
    """Before a save: a prop that can't be shown goes, the rest of the video is saved. -> what to tell, or ""."""
    try:
        check(ep)
        return ""
    except (ValueError, TypeError, AttributeError) as exc:       # (the last two: a field of the wrong type)
        why = str(exc) if type(exc) is ValueError else "it can't be read"
    shots, cast = ep["shots"], ep.get("cast") if isinstance(ep.get("cast"), dict) else {}
    who = [w for w, i in cast.items() if isinstance(i, dict) and i.get("act")]
    for k, s in enumerate(shots):
        if not isinstance(s, dict):
            continue
        a, show, events = s.pop("act", None), s.get("show"), s.get("events")
        if a or isinstance(show, dict) and show.get("who") in who:
            s.pop("show", None)
        if isinstance(a, dict) and isinstance(a.get("visual"), dict):       # the picture it took the place of, on its sentence
            while k and s.get("beat_group") is not None and shots[k - 1].get("beat_group") == s["beat_group"]:
                k -= 1
            shots[k].setdefault("visual", a["visual"])
        if isinstance(events, list):
            left = [e for e in events if not (isinstance(e, dict) and e.get("who") in who)]
            if left != events:
                s["events"] = left
                if not left:
                    del s["events"]
    for w in who:
        del cast[w]
    if who and not cast:
        del ep["cast"]
    return f"The prop was taken out of the video: {why}. Direct the video again to get one."


# ---- which prop, on which lines, on which word (method.finish) ----

CAMS = {"stage": ("wide", "low"), "on_location": ("wide", "low")}       # the stagings with a prop, and the views that show it with her
NEAR = 0.65                                          # the wide view comes this much nearer: its writing is read on a phone
SIDEWAYS = ("side", "back", "lead", "face_off")      # from there it could stand between the lens and her
MAX_GAP = 3                                          # lines between two states: longer and it only stands about
GONE_AFTER = 2                                       # lines after its last state it leaves
BESIDE = (1.4, 0.4)                                  # metres beside her, towards the middle, and behind her shoulders

_N = {w: k for k, w in enumerate("one two three four five".split(), 1)}
ENTRY_RX = re.compile(rf"(?i)^\W*(?:and\s+)?(?:(?:number|#|no\.|rule|reason|sign|tip|step|fact|habit|way|mistake|lesson)\s*({'|'.join(_N)}|\d+)\b|(\d+)\s*[:.)]\s)")
ITEM_RX = re.compile(r"(?i)^\W*(?:and\s+)?(first|second|third|fourth|fifth|next|then|finally|last)(?:ly)?\b")
ITEMS = "first second third fourth fifth".split()

NOT_RX = re.compile(r"(?i)\b(?:not|no|never|nobody|none|nothing|neither|nor|hardly|barely|without|cannot)\b|n['’]t\b")
UNTRUE_RX = re.compile(r"(?i)\b(?:myths?|false|wrong|fake|lies?|lying|untrue|made up|pretend\w*)\b")
MAYBE_RX = re.compile(r"(?i)\b(?:if|whether|unless|thought|thinks?|believed?s?|imagined?|supposed|wish\w*|would|could|should|might|used to)\b")
# sarcasm, or what somebody else says; the line before or after that takes it back ("The rest lie about it" doesn't)
DOUBT_RX = re.compile(r"(?i)\b(?:yeah,? right|oh,? sure|as if|allegedly|supposedly|apparently|claim(?:s|ed)?|swears?|swore|insist(?:s|ed)?|"
                      r"(?:he|she|they|some|people|someone|somebody|everyone|everybody) (?:says?|said))\b|^\W*sure,")
TAKEN_BACK_RX = re.compile(r"(?i)^\W*(?:nope|nah|wrong|false|lies|actually|(?:just )?kidding|not (?:true|really|quite)|no(?=[,.!])|"
                           r"(?:that|this|it|they)(?:['’]s|['’]re| is| was| are) (?:all )?(?:not (?:true|how)|(?:a |just a )?(?:myth|lie)|false|wrong|"
                           r"fake|made up|nonsense|bullshit)\b)|\bi made (?:that|it) up\b")
MYTH_RX = re.compile(r"(?i)\b(?:myths?|false|untrue|a lie|believed?)\b")

MORE = set("""more bigger larger heavier longer taller higher older faster quicker stronger smarter better louder harder hotter
warmer richer deeper wider brighter busier scarier crazier lazier fluffier dirtier weirder funnier cuter sweeter spicier
meaner""".split())
LESS = set("less fewer smaller lighter shorter lower younger slower weaker cheaper quieter colder cooler thinner poorer softer".split())
SMALL_AS = set("few little light small short low young slow weak cheap quiet cold cool thin poor soft narrow rare".split())    # "twice as few"
PARTS = set("half third quarter fifth tenth hundredth thousandth fraction".split())                    # "a tenth as heavy"
BE = {"is", "are", "was", "were"}
FILLER = set("way much far even so a lot bit slightly still just really actually literally usually always can will do does".split())
# what may follow the second name: "than dogs do", never "than cats think" or "than humans have brain cells"
GOES_ON = BE | set("do does did can ever in on at by when while if because and but or for after before during almost these every".split())
SAME_RX = re.compile(r"(?i)\b(same|equal|equally|identical|tied)\b")

NOT_SHARE_BEFORE = re.compile(r"(?i)(?:\b(?:by|up|down|another|extra|additional|gain\w*|lost|loses?|gr[eo]ws?|r[io]ses?|drop\w*|falls?|fell|"
                              r"increas\w*|decreas\w*|jump\w*|sav\w*|cut|raise|discount)|[+-])\s*(?:of\s+)?(?:about|around|almost|nearly|over|only|just)?\s*$")
NOT_SHARE_AFTER = re.compile(r"(?i)^\s*(?:more|less|fewer|higher|lower|faster|slower|bigger|smaller|better|worse|cheaper|off|discount|"
                             r"increase|decrease|drop|rise|raise|hike|cut|growth|interest|"
                             r"(?:pay|price|tax|rent|salary)\s+(?:cut|rise|raise|hike|increase|drop)|sure|certain|ready|done|serious|points?)\b")
RATIO_RX = re.compile(r"(?i)\s(?:in|out of)\s(?:every\s|about\s)?\s*$")
NTH_RX = re.compile(r"(?i)\b(?:version|level|season|episode|part|chapter|day|week|step|page|round|room|question|slide|lesson|stage|phase|"
                    r"attempt|number)\s*$")               # "day 3 out of 30" is no share
FRACTIONS = {"half": 2, "third": 3, "quarter": 4, "fifth": 5, "tenth": 10}
FRACTION_RX = re.compile(rf"\b(?:({'|'.join(_N)}|\d)[\s-]+)?({'|'.join(FRACTIONS)})s?\s+(?:of|the|as|your|my|is|are|was|were|do|does)\b")   # "a third of", never "third, ..."
TIME_UNIT = re.compile(r"(?i)^\s*(?:seconds?|minutes?|hours?|days?|weeks?|months?|years?|inch(?:es)?|degrees?|°)")

QUANTITY = (r"(?:prices?|sales|rents?|costs?|numbers?|rates?|scores?|energy|power|battery|speed|heart ?rates?|pulse|interest|trust|"
            r"chances?|odds|population|demand|levels?|attention|stress|income|salar(?:y|ies)|wages|profits?|savings|confidence|motivation|productivity|"
            r"popularity|volume|humidity|traffic|risk|blood pressure|blood sugar|sugar|oxygen|noise|hunger|patience|focus)")
DROP = r"(?:drops?|dropped|falls?|fell|crash(?:es|ed)?|plummets?|plummeted|plunges?|plunged|sinks?|sank|tanks|tanked|collapses?|collapsed)"
RISE = (r"(?:rises?|rose|spikes?|spiked|soars?|soared|skyrockets?|skyrocketed|climbs?|climbed|doubles?|doubled|triples?|tripled|"
        r"explodes?|exploded|goes up|went up|shoots? up|shot up|max(?:es|ed) out)")
_ADV = r"(?:\s+(?:just|then|suddenly|slowly|always|quickly|usually|really|even|simply))?\s+"
DROP_RX, RISE_RX = (re.compile(rf"(?i)\b(?:{QUANTITY}|(it|they)){_ADV}({v})\b(?!\s+(?:as|a|an|the|my|her|his|its|asleep|in love|apart|over|for|behind|under|into|onto|off|out|"
                                  r"are|is|were|was|(?:on|from) (?:the|my|your|his|her)|in smoke)\b)")
                    for v in (DROP, RISE))
QUANTITY_RX = re.compile(rf"(?i)\b{QUANTITY}\b")

DEGREES_RX = re.compile(r"(?i)^\s*(?:°\s*([cf])?\b|°|degrees?(?:\s+(c|f)(?:elsius|ahrenheit)?\b)?|(c|f)(?:elsius|ahrenheit)\b)")
ANGLE_RX = re.compile(r"(?i)\b(?:turn\w*|rotat\w*|angles?|tilt\w*|spin\w*|spun|separation|latitude|longitude|north|south|view|corner|"
                      r"triangle|camera|lean\w*|bend\w*|bent|circle|head|neck|burns?|university|college)\b")
WARMER_RX = re.compile(r"(?i)^\W*(?:warmer|colder|hotter|cooler|higher|lower|more|less|apart|difference)\b")
HOT = r"(?:hot|heat|warm|boil\w*|oven|summer|fever|desert|sun|lava|burn\w*|sauna|bak\w*|melt\w*)"
COLD = r"(?:cold|freez\w*|froze|frozen|winter|ice|icy|snow\w*|fridge|freezer|chilly|frost\w*|below zero)"
STUFF = (r"(?:water|milk|soup|tea|coffee|oven|pan|lake|river|sea|ocean|pipes?|weather|air|room|planet|desert|lava|metal|engine|"
         r"kettle|sand|sauna|car|house|temperatures?)")
HEATS_RX, COOLS_RX = (re.compile(rf"(?i)\b{STUFF}{_ADV}({v})\b(?!\s+(?:down to|over with|in fear|in time))") for v in (
    r"heats? up|heated up|warms? up|warmed up|boils?(?! down)|boiled(?! down)|(?:gets?|got|is|was) (?:boiling|burning|scorching) ?(?:hot)?",
    r"freezes?|froze|cools? down|cooled down|(?:gets?|got|is|was) (?:freezing|ice cold)"))
TEMPERATURE_RX = tuple(re.compile(rf"(?i)\btemperatures?{_ADV}({v})\b") for v in (RISE, DROP))

GLOBE_RX = re.compile(r"(?i)\b(?:around|across|all over) the (?:whole |entire )?(world|globe|planet|earth)\b(?! of| cup| series| war| record|['’]s)"
                      r"|\b(?:the )?(?:earth|planet|globe)(?: \w+ly| still| always)? (spins|rotates|is spinning|is rotating|"
                      r"(?:is turning|turns)(?=\W*$|[,.]| (?:slowly|a?round|once|on|at|every|and|while|all)\b))"
                      r"|\bevery (?:single )?country (?:in the (world)|on (earth))\b")


def _verb(text):
    """The word a found verb plays on: "heats" of "heats up", "freezing" of "is freezing"."""
    first, *rest = text.split()
    return rest[0] if rest and first.lower() in ("is", "was", "get", "gets", "got") else first


def _token(line, a):
    """The one spoken word at letter a of the line, as she says it: one she said before ("One day one in ten") would play too
    early, then the next new one after it."""
    bare = lambda w: re.sub(r"^\W+|\W+$", "", w)     # noqa: E731
    k = len(re.findall(r"\s\S", " " + line[:a + 1])) - 1
    words = [bare(w) for w in line.split()]
    low = [w.lower() for w in words]
    return next((words[i] for i in range(k, len(words)) if low[i] and low[i] not in low[:i]), words[k])


def share_of(line):
    """(share 0-1, its word) of the one share a line says ("80 % of", "3 in 10"), or None: never a change ("20 % more",
    "up 5 %"), an idiom ("100 % sure"), a denial, nor two shares."""
    low, found = line.lower(), []
    nums = visuals._numbers(low)
    for n, a, b in nums:
        if re.match(r"\s*(?:%|per\s?cent\b)", low[b:]):
            rest = re.sub(r"^\s*(?:%|per\s?cent\b)", "", low[b:])
            then = re.match(r"\s*([a-z]*)", rest).group(1)
            bad = NOT_SHARE_BEFORE.search(low[:a]) or NOT_SHARE_AFTER.match(rest) or then in MORE | LESS or not 0 < n <= 100 \
                or n == 100 and not re.match(r"\s*of\b", rest)
            found.append(None if bad else (n / 100, a))
    for (n, a, b), (m, c, d) in zip(nums, nums[1:]):
        if RATIO_RX.fullmatch(low[b:c]) and 0 < n < m and not NTH_RX.search(low[:a]) and not TIME_UNIT.match(low[d:]) and not re.match(r"\s*%", low[d:]):
            found.append((n / m, a))
    if len(found) != 1 or not found[0] or NOT_RX.search(low[:found[0][1]]) or MAYBE_RX.search(low[:found[0][1]]) or UNTRUE_RX.search(low):
        return None
    share, a = found[0]
    return (round(share, 2), _token(line, a)) if share >= 0.01 else None


def _moves(line, rx):
    """The word of a rise or fall verb in the line (rx), or None. "it drops": the line before says what (see _gauge)."""
    m = rx.search(line)
    if not m or NOT_RX.search(line[:m.end()]) or UNTRUE_RX.search(line) or MAYBE_RX.search(line[:m.start()]) \
            or visuals.spoken_numbers(line):
        return None
    return m


def _gauge(line, before=""):
    """(share, word) or None: a share, else low or high for a fall or rise without a figure."""
    got = share_of(line)
    if got:
        return got
    for rx, share in ((DROP_RX, 0.1), (RISE_RX, 0.9)):
        m = _moves(line, rx)
        if m and (not m.group(1) or QUANTITY_RX.search(before)):
            return share, _verb(m.group(2))
    return None


def _near(was, now, line):
    """The needle or column shows both alike: hardly apart, or "it drops" at the bottom without a figure."""
    return abs(now - was) < 0.05 or not visuals.spoken_numbers(line) and (max(was, now) <= 0.15 or min(was, now) >= 0.85)


def says_other(prop, state, line, before=""):
    """Does the line say another amount than the prop shows (state)? Wider than what moves it: a question, a denial or a change
    beside the old value is wrong too. A row shows all its numbers and a globe has none: never."""
    low = line.lower()
    if prop == "balance_scale":
        words = [re.sub(r"^\W+|\W+$", "", w) for w in low.split()]
        ases = [i for i, w in enumerate(words) if w == "as"]
        return any(w == "than" and {*words[max(0, i - 4):i]} & (MORE | LESS) for i, w in enumerate(words)) \
            or any(2 <= b - a <= 4 for a, b in zip(ases, ases[1:])) or state != "level" and bool(SAME_RX.search(line))
    if prop not in ("needle_gauge", "thermometer"):
        return False
    was, nums = float(state), visuals._numbers(low)
    if prop == "thermometer":
        got = _thermometer(line)
        return not _near(was, got[0], line) if got else any(DEGREES_RX.match(low[b:]) for _, _, b in nums)
    said = [n / 100 for n, _, b in nums if re.match(r"\s*(?:%|per\s?cent\b)", low[b:])]
    said += [n / m for (n, a, b), (m, c, d) in zip(nums, nums[1:]) if RATIO_RX.fullmatch(low[b:c]) and 0 < n < m
             and not NTH_RX.search(low[:a]) and not TIME_UNIT.match(low[d:]) and not re.match(r"\s*%", low[d:])]
    said += [int(_N.get(m.group(1), m.group(1) or 1)) / FRACTIONS[m.group(2)] for m in FRACTION_RX.finditer(low)]
    got = None if said else _gauge(line, before)
    return any(abs(x - was) >= 0.05 for x in said) or bool(got) and not _near(was, got[0], line)


def _thermometer(line):
    """(share of -20 to 50 °C, word) or None. Without C or F only what is hot or cold either way."""
    if UNTRUE_RX.search(line):
        return None
    low = line.lower()
    nums = visuals._numbers(low)
    hits = [(k, n, a, b, m) for k, (n, a, b) in enumerate(nums) for m in [DEGREES_RX.match(low[b:])] if m]
    if hits:
        k, n, a, b, m = hits[0]
        unit, rest = next((u for u in m.groups() if u), ""), low[b + m.end():]
        if len(hits) > 1 or ANGLE_RX.search(low) or WARMER_RX.match(rest) or NOT_RX.search(low[:a]) or NOT_SHARE_BEFORE.search(
                re.sub(r"-\s*$", "", low[:a])) or k and re.fullmatch(r"\s*(?:to|and|or|-|–)\s*", low[nums[k - 1][2]:a]):
            return None
        if re.match(r"\s*below\b", rest):
            n = -abs(n)
        hot, cold = (bool(re.search(rf"\b{w}\b", low)) for w in (HOT, COLD))
        c, f = (max(0.0, min(1.0, (t + 20) / 70)) for t in (n, (n - 32) / 1.8))
        if unit:
            share = c if unit == "c" else f
        elif not re.search(rf"\b(?:{HOT}|{COLD}|temperatures?|weather|outside|body|room|water|air|thermostat)\b", low) and "°" not in low:
            return None
        else:
            share = 0.9 if not cold and (max if hot else min)(c, f) >= 0.7 else 0.1 if not hot and (min if cold else max)(c, f) <= 0.3 else 0.5
        return (round(share, 2), _token(line, a)) if abs(share - 0.5) >= 0.12 else None      # (it rests half full)
    for rx, share in ((HEATS_RX, 0.9), (COOLS_RX, 0.1), (TEMPERATURE_RX[0], 0.9), (TEMPERATURE_RX[1], 0.1)):
        m = _moves(line, rx)
        if m:
            return share, _verb(m.group(1))
    return None


def _globe(line):
    """Its word when the line is about the whole Earth: travelled round, or turning. Not "you mean the world to me"."""
    m = GLOBE_RX.search(line)
    if not m or NOT_RX.search(line[:m.end()]) or UNTRUE_RX.search(line):
        return None
    return _verb(next(g for g in m.groups() if g))


def _scale(line, visual):
    """(state, word, (left name, right name)) of a line two bars compare (visuals.choose), or None: which side is heavier
    is read from the sentence, the AI's own "more" / "less" is only believed when the two agree on "equal"."""
    bars = (visual or {}).get("bars") or []
    if (visual or {}).get("kind") != "bars" or len(bars) != 2 or visual.get("cross") or UNTRUE_RX.search(line) \
            or NOT_RX.search(line) or MAYBE_RX.search(line):
        return None
    words = line.split()
    low = [re.sub(r"^\W+|\W+$", "", w.lower()) for w in words]
    names, at = tuple(b["label"] for b in bars), []
    for n in names:                                  # where each is said: its last word
        forms = visuals._forms(visuals._parts(n)[-1])
        at.append([i for i, w in enumerate(low) for p in visuals._parts(w) if visuals._forms(p) & forms])
    if not all(at):
        return None
    clean = lambda i: re.sub(r"^\W+|\W+$", "", words[i])      # noqa: E731
    compares = [i for i, w in enumerate(low) if w in MORE | LESS]
    if not visual.get("relation"):                   # figures: exactly the two she says, on the second one's word
        nums = visuals._numbers(line.lower())
        counts = any(visuals._beside(visuals._parts(n), line.lower(), x, y)[1] for n in names for _, x, y in nums)
        # "30 teeth and 9 lives", "in 1990 a burger cost 2": no two amounts of one thing
        if compares or "than" in low or counts or re.search(r"\d", "".join(names)) or len(nums) != 2 or sorted(n for n, _, _ in nums) != sorted(b["value"] for b in bars):
            return None
        a, b = (x["value"] for x in bars)
        return "left" if a > b else "right" if a < b else "level", _token(line, nums[1][1]), names
    ases = [i for i, w in enumerate(low) if w == "as"]
    if low.count("than") == 1 and len(compares) == 1 and 0 < low.index("than") - compares[0] <= 4 \
            and not {*low[low.index("than") + 1:][:1]} & {"ever", "usual", "before", "just", "once", "half", "enough"}:
        mid, word, first = low.index("than"), compares[0], low[compares[0]] in MORE
    elif len(ases) == 2 and 2 <= ases[1] - ases[0] <= 4 and not compares:
        mid, word, first = ases[1], ases[0] + 1, None
        if ases[0] and low[ases[0] - 1] in ("twice", "times", "half"):
            word, first = ases[0] - 1, low[ases[0] - 1] != "half"
        elif ases[0] and low[ases[0] - 1] in PARTS:
            word, first = ases[0] - 1, False
        if first is not None and SMALL_AS & {*low[ases[0]:ases[1]]}:
            return None
    elif visual["relation"] == "equal" and SAME_RX.search(line) and not compares and "than" not in low:
        return "level", _token(line, SAME_RX.search(line).start()), names
    else:
        return None
    left = [all(i < mid for i in where) for where in at]
    right = [all(i > mid for i in where) for where in at]
    if not (left[0] and right[1] or left[1] and right[0]):
        return None
    names, (mine, other) = (names, at) if left[0] else (names[::-1], at[::-1])
    between = [w for w in low[mine[-1] + 1:word] if w not in FILLER]
    if mid == word + 1 and len(between) > 1 and between[0] not in BE or low[word] == "better" and mine[0] > word:
        return None                                  # "cats like dogs more than people": which two? "better late than ..."
    end, has = other[-1], ("has", "have", "had")
    after = [w for w in low[mine[-1] + 1:mine[-1] + 2] if w not in has]          # "a gold BRICK ... than a lead BRICK"
    ends = end + 1 == len(low) or re.search(r"\W$", words[end]) or re.search(r"['’]s$", words[end]) or low[end + 1] in GOES_ON
    if not ends and low[end + 1:end + 2] != after and not (low[end + 1] in has and re.search(r"\W$", words[end + 1])):
        return None
    return "level" if first is None else "left" if first else "right", clean(word), names


def _row(lines, title):
    """[(line, state, word)] of a list of 3 to 5 numbered entries, each said once, or None."""
    got = []
    for k, line in enumerate(lines):
        m = ENTRY_RX.match(line)
        if m:
            n = m.group(1) or m.group(2)
            got.append((k, _N.get(n.lower()) or int(n) if n.lower() in _N or n.isdigit() else 0, _token(line, m.start(1 if m.group(1) else 2))))
    if not got:
        import method
        m = method.LIST_RX.match(title)
        n = re.search(rf"(?i)\b(?:\d+|{'|'.join(_N)})\b", m.group()) if m else None
        items = [(k, i.group(1).lower(), _token(line, i.start(1))) for k, line in enumerate(lines) for i in [ITEM_RX.match(line)] if i]
        if not n or len(items) != (_N.get(n.group().lower()) or (int(n.group()) if n.group().isdigit() else 0)):
            return None
        if any(w in ITEMS and ITEMS.index(w) != k for k, (_, w, _) in enumerate(items)):       # (told out of order)
            return None
        got = [(k, i, word) for i, (k, _, word) in enumerate(items, 1)]
    nums = [n for _, n, _ in got]
    if not 3 <= len(nums) <= 5 or nums not in (list(range(1, len(nums) + 1)), list(range(len(nums), 0, -1))):
        return None
    return [(k, str(n), word) for k, n, word in got]


def _busy(shots, cast):
    """Per shot: (it can't be a prop line, nothing of ours can stand through it)."""
    import catalog
    import direct_story as DS
    import method
    out, holding = [], set()
    for s in shots:
        events = [e for e in s.get("events") or [] if isinstance(e, dict)]
        held = set(holding)
        for e in events:
            (holding.add if e.get("do") == "hold" else holding.discard)(e.get("who"))
        acts = {s.get("action"), *(a.get("anim") for a in s.get("actions") or [] if isinstance(a, dict))}
        moves = bool(acts & set(catalog.MOVE_ANIMS)) or any(e.get("do") == "trip" for e in events)
        through = moves or any(s.get(x) for x in ("show", "seat", "stroll", "big", "arrive", "void", "empty", "walk_off", "walk_in")) \
            or any((cast.get(e.get("who")) or {}).get("type") == "thing" and e.get("do") in DS.ON_VERBS and e["do"] != "hold" for e in events)
        out.append((bool(through or held or holding or events or acts & (visuals.BUSY_BODY | set(DS.FRAMED)) or s.get("job_mine")
                         or any(s.get(x) for x in (*visuals.BUSY, *method.NOT_ALONE, "fire", "drag"))), through))
    return out


def aside(prop, count=None, row=None):
    """How far to her side it stands: a longer row a little further, its first block comes towards the camera (a longer row
    of shirts is smaller instead)."""
    return 1.5 if row else BESIDE[0] + (0.1 * (int(count) - 3) if prop == "number_row" and count else 0)


def _her_spot(shots, k, set_id, start):
    """Where she stands (x, y) in shot k: the place's start mark, or the last one she walked to there."""
    import autodirect
    import catalog
    sid = lambda s: s.get("set") or set_id           # noqa: E731
    first = k
    while first and sid(shots[first - 1]) == sid(shots[k]):
        first -= 1
    at = shots[first].get("start") or (start if first == 0 and sid(shots[0]) == set_id else None) or "center"
    for s in shots[first:k]:
        if s.get("action") in catalog.MOVE_ANIMS and s.get("to"):
            at = s["to"]
    if isinstance(at, (list, tuple)):
        return float(at[0]), float(at[1])
    sets = catalog.all_sets()
    return autodirect._xy(sets, sid(shots[k]), at) or autodirect._xy(sets, sid(shots[k]), "center") or (0.0, 0.0)


def beside(shots, k, set_id, start, prop, count=None, row=None):
    """[x, y] where the prop that comes on in shot k stands: beside her, towards the middle, behind her shoulders."""
    x, y = _her_spot(shots, k, set_id, start)
    return [round(x + (-1 if x > 0.3 else 1) * aside(prop, count, row), 2), round(y + BESIDE[1], 2)]


def _other(shots, prop, state, k):
    """Line k says another amount than the prop still shows (says_other)."""
    said = lambda i: str(shots[i].get("line_src") or shots[i].get("line") or "")      # noqa: E731
    return says_other(prop, state, said(k), said(k - 1))


def stand(ep, who):
    """At render, for a prop whose lines moved in the editor: a place beside her (its coming has no "to" then), the row's
    look of the place it is in now, and gone before another amount (the page sets its going by the clips alone)."""
    info, shots = ep["cast"][who], ep["shots"]
    if info["act"] == "number_row":
        look = ROW_LOOK.get(next((s.get("set") for s in ep["shots"] if s.get("act")), None) or ep.get("set"))
        info.pop("row", None)
        if look:
            info["row"] = look
    last = max((k for k, s in enumerate(shots) if s.get("act")), default=len(shots))
    for k in range(last + 1, len(shots)):
        if (shots[k].get("set") or ep.get("set")) == (shots[last].get("set") or ep.get("set")) \
                and (info.get("row") and (shots[k].get("beat_group") is None or shots[k]["beat_group"] != shots[last].get("beat_group"))
                     or _other(shots, info["act"], shots[last]["act"]["state"], k)):      # (row: see put_on; a split line keeps it to its end)
            for s in shots[k:]:
                if s.get("events"):
                    s["events"] = [e for e in s["events"] if e.get("who") != who]
            shots[k].setdefault("events", []).insert(0, {"who": who, "do": "vanish", "duration": 0.01})
            break
        if any(e.get("who") == who and e.get("do") == "vanish" for e in shots[k].get("events") or []):
            break
    for k, s in enumerate(ep["shots"]):
        for e in s.get("events") or []:
            if e.get("who") == who and e.get("do") == "appear" and not e.get("to"):
                e["to"] = beside(ep["shots"], k, ep.get("set") or "cafe", ep.get("start"), info["act"], info.get("count"), info.get("row"))


def plan(shots, shape, staging, title, set_id, cast=None, asked=(), pics=None):
    """The one prop of a method video: {"prop", "states": [(shot, state, word)], "names"?, "count"?}, or None. A row for a
    list, else a scale, a gauge, a thermometer, a globe: the first that fits. asked = the shots whose camera the script chose; pics = {shot: its picture}, before a twist lost it."""
    if staging not in CAMS or shape == "fakeout":
        return None
    lines = [str(s.get("line") or "") for s in shots]
    busy = _busy(shots, cast or {})
    place = [s.get("set") or set_id for s in shots]
    # the first line is her face and the title card
    free = [k > 0 and not busy[k][0] and not (k in asked and shots[k].get("camera") not in CAMS[staging]) for k in range(len(shots))]

    def together(a, b):
        return place[a] == place[b] and not any(busy[i][1] for i in range(a, b + 1)) and len(set(place[a:b + 1])) == 1
    row = _row(lines, title) if shape == "list" else None
    if row and all(free[k] for k, _, _ in row) and together(row[0][0], row[-1][0]):
        look = ROW_LOOK.get(place[row[0][0]])
        return {"prop": "number_row", "states": row, "count": len(row), **({"row": look} if look else {})}
    ok = [free[k] and shots[k].get("job") not in ("feeling", "question") and not ln.rstrip().endswith("?") and not DOUBT_RX.search(ln)
          and not (k and MYTH_RX.search(lines[k - 1])) and not (k + 1 < len(lines) and TAKEN_BACK_RX.search(lines[k + 1]))
          and not MYTH_RX.search(title) for k, ln in enumerate(lines)]

    def run(prop, found, **more):
        """The first state and those that follow it closely, in the same place."""
        out = []
        for k, state, word in found:
            if out and prop in ("needle_gauge", "thermometer") and _near(float(out[-1][1]), float(state), lines[k]):
                continue                             # nothing left to show
            if out and (k - out[-1][0] > MAX_GAP or not together(out[-1][0], k)
                        or any(says_other(prop, out[-1][1], lines[i], lines[i - 1]) for i in range(out[-1][0] + 1, k))):
                break
            out.append((k, state, word))
        return {"prop": prop, "states": out, **more} if out else None
    got = [(k, _scale(lines[k], (pics or {}).get(k) or s.get("visual"))) for k, s in enumerate(shots) if ok[k]]
    got = [(k, g) for k, g in got if g]
    if got:
        names, states = got[0][1][2], []
        for k, (state, word, mine) in got:           # the same two later on, maybe the other way round
            same = [visuals._said(a, b) for a, b in zip(mine, names)]
            if not all(same):
                if not all(visuals._said(a, b) for a, b in zip(mine, names[::-1])):
                    continue
                state = {"left": "right", "right": "left"}.get(state, state)
            states.append((k, state, word))
        return run("balance_scale", states, names=[*names])
    got = [(k, _gauge(lines[k], lines[k - 1])) for k in range(1, len(lines)) if ok[k]]
    if any(got_ for _, got_ in got):
        return run("needle_gauge", [(k, str(g[0]), g[1]) for k, g in got if g])
    got = [(k, _thermometer(lines[k])) for k in range(len(lines)) if ok[k]]
    if any(g for _, g in got):
        return run("thermometer", [(k, str(g[0]), g[1]) for k, g in got if g])
    got = [(k, _globe(lines[k])) for k in range(len(lines)) if ok[k]]
    return run("act_globe", [(k, "spin", w) for k, w in got if w][:1])


def put_on(shots, cast, found, staging, set_id, start=None, pics=None, asked=()):
    """What plan found, onto the shots: the cast member act_<prop>, its coming (beside her, towards the middle) and going,
    and on its lines shot "act" and "show" (a view with both of them; the 2D picture waits in act "visual")."""
    import catalog
    prop, states = found["prop"], found["states"]
    who = prop if prop.startswith("act_") else f"act_{prop}"
    cast[who] = {"type": "thing", "explainer": True, "demo": True, "act": prop, **{k: found[k] for k in ("names", "count", "row") if k in found}}
    first, last = states[0][0], states[-1][0]
    to = beside(shots, first, set_id, start, prop, found.get("count"), found.get("row"))
    shots[first].setdefault("events", []).append({"who": who, "do": "appear", "to": to})
    place = lambda s: s.get("set") or set_id         # noqa: E731
    # shirts go with their last line: they hang so far to the side that a view of her alone cuts them off
    other = lambda k: found.get("row") or _other(shots, prop, states[-1][1], k)      # noqa: E731
    off = next((k for k in range(last + 1, len(shots)) if k > last + GONE_AFTER - 1 or place(shots[k]) != place(shots[last]) or other(k)
                or shots[k].get("visual") or _busy(shots[k:k + 1], cast)[0][1]), len(shots))
    if off < len(shots) and place(shots[off]) == place(shots[last]):      # (another place: it isn't there anyway)
        # (before another amount: gone at the cut, not shrinking through its words)
        shots[off].setdefault("events", []).insert(0, {"who": who, "do": "vanish", **({"duration": 0.01} if other(off) else {})})
    for k, state, word in states:
        s = shots[k]
        s["act"], s["show"] = {"state": state, "word": word}, {"who": who}
        was = s.pop("visual", None) or prop == "balance_scale" and (pics or {}).get(k)
        if was:
            s["act"]["visual"] = was
        # (a follow keeps the camera on her alone, an orbit slides a row's blocks over each other)
        if s.get("move") == "follow" or prop == "number_row" and s.get("move") == "orbit":
            s["move"] = "glide"
        if s.get("action") in catalog.FACE_HANDS:    # (small in the picture as she is: her whole face)
            s["action"] = "idle"
    on = {k for k, _, _ in states}
    for k in range(first, min(off + 1, len(shots))):
        s = shots[k]
        if s.get("cutaway") or s.get("speaker") or place(s) != place(shots[first]):
            continue
        before = shots[k - 1] if k else {}
        # calm: wide; "low" only where the staging's own turn (the stage's) or the script gave it, never twice running; shirts: never (the last sleeve is cut off)
        if k in on and k not in asked and (s.get("camera") not in CAMS[staging] or s["camera"] == "low" and (found.get("row") or before.get("camera") == "low")) \
                or s.get("camera") in SIDEWAYS:
            s["camera"] = "wide"
            s.pop("zoom", None)
        if k in on and k not in asked and s["camera"] == "wide":
            s["zoom"] = NEAR
    return who
