"""Part 7, C: a method video filmed On location in a ready room gets up to four things its script names, behind her: a
video about lost socks in the Laundromat gets a pile of socks. Code only, no AI. `plan` picks the things (stock props the
spoken lines really name, that belong in that place) and a free spot for each; ready_sets.dress puts them into the recipe
at render. Better nothing than something wrong: a word that may mean something else, an animal, the room's own furniture,
a thing too small to be seen or without a free spot is left out.
"""
import math
import re

import propwords as PW
import stock_props as SP

MAX_DRESS = 4
MAX_H = 2.2                            # metres: taller things don't fit a room
SMALL = 0.6                            # a table thing up to this comes on its own side table
CAM = {"wide": (0.36, 4.3), "waist": (0.289, 1.55)}      # half the picture's width at depth y = a * (y + b), her camera_scale
#                                                          (0.72, settings) counted: at 1.0 there's more room, never less
MIN_SEEN = 0.2                         # smaller than this on every side it's a few pixels in the video: left out
# every 0.25 m, y 1.6 to 3.35 (at 0.5 m a third of the rooms had no free spot at all, and only two had four)
GRID = [(k * 0.25, round(1.6 + j * 0.25, 2)) for k in range(-12, 13) for j in range(8)]

# never put in a room: body parts, the sky, what stands outside
NOT_IN = {"Body", "Space", "Weather", "Symbols", "Buildings", "Vehicles", "Trees", "Construction", "Town", "Harbour",
          "Water", "Desert", "Playground"}
# one word that, spoken, mostly means something else than the stock prop with that name
OTHER_SENSE = set("""aisle art bags bar bat bats batter bill blade blocks boardroom booth bow bowling bridge bug building bust cab
cabin canon capsule card cards change checkout church circus clay cloud clouds coach column controls court courtroom crane
creepers crops cycle dart date debris deliveries delivery dentist display dock dollar dollars drip drummer dummy euro euros exhibit falls fan files
fishing float form fort frame genes heating heather hive hoard home homework house idea infection iron item jab jail judge
justice key keys knitting letter light lineup loot mail map meat medicine meeting menu meter mind mobile money mount needle note outlet palm papers
paperwork peak penny photo photos photograph picture pin pipes pod police portal portrait post posts present presents prison
prize puzzle quarter range reactor reception recycling register reports riches rift rock rocks ruins rushes sack safe salon
samples scale scales screen server servers shades shake shed shell shells shop shot showcase sketch skip slice slide
spotlight stable staff stall star stars steps stone stones store sub sunshine swing swings tape teller tips toast token
tools tracks train trash treasure vault vet virus web weeds weights well wheel world wrap wreck
anchor arrow ball bath bomb bot bureau bush cart chest chip chips closet die gate grass grave honey jam log medusa nest package pearl
plank pot radar roast rocker scroll seat shower speaker tablet toro vanity wagon""".split())
# the thing's word in a saying: "he kicked the bucket", "a smart cookie", "around the clock"
SAYING = re.compile(r"""\b(?:kick\w* the bucket|on (?:my|your|his|her|their|our) plate|eggs in (?:one|the same) basket|cake and eat|(?:icing|cherry) on the cake
|piece of cake|(?:walk|step)\w* on eggs|nail in the coffin|thr[eo]w\w* in the towel|hit\w* the (?:bottle|hay)|br(?:ing\w*|ought) home the bacon|(?:by|in|thr[eo]w\w*) the book
|(?:against|around|fight|beat) the clock|outside (?:of )?the box|(?:smart|tough) cookie|hot potato|in a vacuum|but the kitchen sink
|(?:spill\w*|spilt|have|has|had|got|here's) the tea|g[eo]ts? the axe|(?:wears?|wore) the crown|spil\w+ milk|on a pedestal|(?:corporate|career|social|property|housing) ladder
|(?:bad|rotten) apple|apple of|say cheese|big cheese|r[iau]ngs? a bell|saved by the bell|(?:red|white|raise the) flags?|mightier than the sword|pen is mightier
|sour grapes|gives? you lemons|carrot and (?:the )?stick|nest egg)\b""".replace("\n", ""))
# just before it: there is none ("I don't have a phone", "without a pillow", "I wish I had a piano")
NONE = re.compile(r"\b(?:(?:never|not|nobody|no one|none|cannot|\w+n't)(?: \w+)? (?:have|has|had|own|owns|owned|got|get|need|needs|find|found|see|saw|"
                  r"want|buy|bought|bring|brought|a single|one|any)|nobody has|without|instead of|wish|if only|if i had)(?: [\w'-]+){0,3} $|\bno(?: [\w'-]+)? $")
DETERMINERS = set("""a an the my your his her its our their this that these those some every each another one two three four
five six seven eight nine ten both""".split())
# (the word before a bare plural: with one of these it's a verb, or there are none)
NOT_BARE = set("i you he she it we they who that to no without zero any never not can will would could should must".split())
SMALL_WORDS = NOT_BARE | set("""and or but so then than as at by for from in into of off on onto out over under up with is
are was were be been am do does did has have had if when while because about after before like just""".split())
# the word after it: then the name is only half of the thing's ("the coffee shop", "my phone call")
HALF = set("""shop store place room party time day night club guy man woman lady owner company call number game star light
side top line maker making test court case fight break juice sauce oil code word name season show emoji logo joke hunt match trick scene cut brand app
drama effect trap days girl boy wife husband war""".split())
# after a plural: then it's a verb ("my neighbour drums at midnight", "my boss phones me")
OBJECT = set("a an the me him her us them it at my your his their our".split())
ONE = set("a an this that each every another one".split())           # (never before a plural: "that bombs")
# before the name: what something is called or compared with, not a thing standing there
IS = {"is", "was", "are", "were", "be", "been", "it's", "that's", "he's", "she's", "become", "becomes", "became",
      "than", "as"}                    # ("smaller than an apple")


def _tokens(line):
    """(the line in small letters, its words, which of them are names: a capital inside the sentence, "the Apple logo")"""
    text = str(line or "").replace("\u2019", "'")
    toks = list(re.finditer(r"[a-z0-9']+", text.lower()))
    return text.lower(), toks, {k for k, t in enumerate(toks) if k and re.match(r"[A-Z][a-z]", text[t.start():])
                                and not re.search(r"[.!?:\"]\s*$", text[:t.start()])}


def _phrases():
    """[(words, stock id)], the longest first."""
    return sorted(((ph, sid) for sid, e in SP.STOCK.items() for ph in e["words"]), key=lambda x: -len(x[0]))


def _meant(text, toks, i, n):
    """Do the n words from i on mean the thing itself: "the lamp", "my old lamp", "socks" - not "to lamp", "no socks", "the
    lamp shop", "the moon is a lamp" (but "there is a lamp"), "a lamp-shaped", "I don't have a lamp"?"""
    import direct_story as DS
    import visual_plan as VP
    last = toks[i + n - 1]
    if DS._figure(text[:toks[i].start()], text[last.end():]) or NONE.search(text[:toks[i].start()]) or \
            any(m.start() < last.end() and toks[i].start() < m.end() for m in SAYING.finditer(text)):
        return False
    after = toks[i + n].group() if i + n < len(toks) and not text[last.end():toks[i + n].start()].strip() else ""
    if after and after not in SMALL_WORDS and (after in HALF or PW.singular(after) in VP.vocab() | VP.NOT_SHOWN):
        return False
    before = []                                      # the words before it in the same clause, the nearest first
    for k in range(i - 1, max(-1, i - 6), -1):
        if text[toks[k].end():toks[k + 1].start()].strip():
            break
        before.append(toks[k].group())
    k = next((k for k, w in enumerate(before[:3]) if w in DETERMINERS or w in SMALL_WORDS), None)
    said = before[k] in DETERMINERS if k is not None else False
    rest = before[k + 1:] if said else before
    if rest and rest[0] in IS and rest[1:2] != ["there"]:
        return False
    many = last.group() != PW.singular(last.group())
    if many and before and (before[0] in ONE or before[0] not in DETERMINERS and after in OBJECT):
        return False
    return said or many and not (before and before[0] in NOT_BARE)


def named(lines, title=""):
    """[(stock id, what she called it)] in the order the lines name them, one prop a phrase, each once."""
    import propgen
    import visual_plan as VP
    out, phrases = [], _phrases()
    for line in lines or ():
        text, toks, names = _tokens(line)
        said = [t.group() for t in toks]
        used, hits = set(), []
        for ph, sid in phrases:
            for i in range(len(said) - len(ph) + 1):
                span = range(i, i + len(ph))
                if used & set(span) or any(w not in (said[k], PW.singular(said[k])) for w, k in zip(ph, span)):
                    continue
                if {*said[max(0, i - 1):i], *said[i + len(ph):i + len(ph) + 1]} & SP.STOCK[sid]["not"]:
                    continue
                name = " ".join(said[i:i + len(ph)])
                used |= set(span)
                if names & set(span) or SP.STOCK[sid]["category"] in NOT_IN or name in OTHER_SENSE or PW.singular(name) in OTHER_SENSE \
                        or VP.is_junk(name, title) or VP.is_furniture(name) \
                        or PW.not_a_thing(name) or VP.is_metaphor(text, name) or propgen.real_animal({"kind": name, "name": name}) \
                        or not _meant(text, toks, i, len(ph)):
                    continue
                hits.append((i, sid, name))
        for _, sid, name in sorted(hits):
            if sid not in {s for s, _ in out}:
                out.append((sid, name))
    return out


def _there(rec):
    """(stock ids, the last word of every name) of what the place has already."""
    ids, heads = set(), set()
    for p in rec["props"]:
        d = rec["custom_props"].get(p["kind"]) or {}
        ids.add(d.get("stock"))
        names = [" ".join(w) for w in SP.STOCK[d["stock"]]["words"]] if d.get("stock") else \
            [re.sub(r"^base_|_[lr]\d+$", "", p["kind"])]
        heads |= {PW.head(n) for n in names}
    return ids, heads


def belongs(sid, name, rec):
    """Does it fit this place: a thing of its category stands there, the place's words name it, or it's small and comes on
    its own side table."""
    e = SP.STOCK[sid]
    cats = {SP.STOCK[i]["category"] for i in _there(rec)[0] if i}
    one = lambda t: f" {' '.join(map(PW.singular, PW.words(t)))} "      # noqa: E731 - (a sock: its words say "socks")
    return e["category"] in cats or one(name) in one(rec.get("words")) or (e["on"] == "table" and e["height"] <= SMALL)


def things(lines, rec, title="", cast=None, log=print):
    """[(stock id, name)]: at most MAX_DRESS things the lines name, in script order, that this place may get."""
    ids, heads = _there(rec)
    brought = [str(w).replace("_", " ") for w in cast or {}]
    ids |= {SP.match(w) for w in brought}
    heads |= {PW.head(w) for w in brought}
    out = []
    for sid, name in named(lines, title):
        e = SP.STOCK[sid]
        if sid in ids or PW.head(name) in heads or e["height"] > MAX_H:
            continue
        d = SP.stock_def(sid)
        if max(d["width"], d["height"]) < MIN_SEEN:
            continue
        if not belongs(sid, name, rec):
            log(f"  [dress] {name}: doesn't belong in {rec.get('name')}, left out")
            continue
        out.append((sid, name))
    return out[:MAX_DRESS]


def check(ep):
    """Raises ValueError for dressed things the render couldn't put in the room."""
    d = ep.get("dress")
    num = lambda v: isinstance(v, (int, float)) and abs(v) <= 360      # noqa: E731
    if d is not None and not (isinstance(d, dict) and isinstance(d.get("place"), str) and isinstance(d.get("things"), list) and len(d["things"]) <= MAX_DRESS and all(
            isinstance(t, dict) and isinstance(t.get("kind"), str) and t["kind"] in SP.STOCK and num(t.get("rot") or 0) and isinstance(t.get("v"), (str, type(None)))
            and isinstance(t.get("pos"), list) and len(t["pos"]) == 2 and all(map(num, t["pos"])) for t in d["things"])):
        raise ValueError("they can't be read")


def mend(ep):
    """Before a save: things that can't be put in the room go, the rest of the video is saved. -> what to tell, or ""."""
    try:
        check(ep)
        return ""
    except ValueError as exc:
        del ep["dress"]
        return f"The things in the room were taken out: {exc}. Direct the video again to get some."


def _path(x, y, m):
    """How far (x, y) is from the straight walk from the middle of the room to mark m."""
    t = max(0.0, min(1.0, (x * m[0] + y * m[1]) / (m[0] ** 2 + m[1] ** 2 or 1.0)))
    return math.hypot(x - t * m[0], y - t * m[1])


def _cut(cam, x, y, r):
    """Is a thing at (x, y) cut by the edge of that camera's picture (her in the middle of the room)?"""
    a, b = CAM[cam]
    return abs(x) - r < a * (y + b) <= abs(x) + r


# (x from, x to, y up to) kept free: the only clear view of the camera ahead of her (lead) there
KEEP_FREE = {"r_museum": (-9.0, 0.0, 2.0)}


def _hides(x, y, r, q):
    """Would one of the two hide most of the other from the front?"""
    near, far = sorted(((x, y, r), q), key=lambda t: t[1])
    b = CAM["wide"][1]
    return abs(near[0] * (far[1] + b) / (near[1] + b) - far[0]) < 0.6 * (r + q[2])


def _sign(rec):
    """The place's neon spot [x, z] (method.neon_for may hang a sign there), or None."""
    import ready_sets
    return (ready_sets.PLACES.get(rec.get("id")) or {}).get("neon_spot")


def _half(d):
    """Half a thing's footprint on its longer side. (A def's "radius" goes to the corner of the box round it, 1.4 x a round
    thing's: with it hardly a room had space for two.)"""
    x0, x1, y0, y1 = SP._measure(d["parts"])[:4]
    return max(x1 - x0, y1 - y0) / 2


def spots(rec, half=0.26, height=1.0, taken=()):
    """The free floor spots [(x, y)] for a thing this wide (half) and high, nearest to the middle first (ones the waist shot
    cuts last): behind her, whole in the wide shot, clear of every prop, of what's `taken` [(x, y, half)], and of every mark
    and the walk to it (so nothing pushes a mark away: blender_build.WALK_MARGIN); a tall thing never in front of the neon
    sign."""
    import ready_sets
    import setgen
    props = [(p["pos"][0], p["pos"][1], float((rec["custom_props"].get(p["kind"]) or {}).get("radius") or setgen.PROPS.get(p["kind"], 0.0))
              * p.get("scale", 1.0)) for p in rec["props"]]
    props = [p for p in props if p[2]] + list(taken)
    sign, out = _sign(rec), []
    x0, x1, y1 = KEEP_FREE.get(rec.get("id"), (0.0, 0.0, 0.0))
    for x, y in GRID:
        if x0 < x < x1 and y < y1:
            continue
        if not 1.6 <= y <= 3.5 or y + half > ready_sets.HD - 0.35 or abs(x) + half >= CAM["wide"][0] * (y + CAM["wide"][1]):
            continue                                 # (0.35: a shelf or window sill on the back wall)
        if abs(x) < half + 0.6:                      # hidden behind her, or growing out of her side
            continue
        if any(_path(x, y, m) < max(0.9, half * 1.42 + 0.55) for m in rec["marks"].values()) or \
                any(math.hypot(x - px, y - py) < pr + half + 0.25 for px, py, pr in props) or \
                any(_hides(x, y, half, q) for q in taken):
            continue
        if sign and height > sign[1] - 0.6 and abs(x - sign[0]) < ready_sets.NEON_SIZE[0] / 2 + half:
            continue
        out.append((x, y))
    return sorted(out, key=lambda q: (_cut("waist", *q, half), abs(q[0]), q[1]))


def _box(rec, p):
    """What a prop at the back wall covers: (x0, x1, z0, z1)."""
    d, s = rec["custom_props"].get(p["kind"]) or {}, p.get("scale", 1.0)
    x, z = p["pos"][0], p.get("z", 0.0)
    if d and not d.get("stock"):                     # a wall piece of the room (a window, a shelf): its own boxes, unturned
        bs = d["parts"]
        return (x + min(b["pos"][0] - b["size"][0] / 2 for b in bs), x + max(b["pos"][0] + b["size"][0] / 2 for b in bs),
                min(b["pos"][2] - b["size"][2] / 2 for b in bs), max(b["pos"][2] + b["size"][2] / 2 for b in bs))
    half = (d["radius"] if p.get("rot") else d["width"] / 2) if d else 0.8          # (a built-in: a guess on the big side)
    return x - half * s, x + half * s, z, z + d.get("height", 2.0) * s


def wall_spots(rec, width, height, taken=()):
    """The free spots [(x, z of its bottom)] on the back wall, never behind her head or over anything on or against the wall."""
    import ready_sets
    boxes = [_box(rec, p) for p in rec["props"] if p["pos"][1] > 2.6 and p["kind"] != "base_lamps"] + list(taken)
    sign = _sign(rec)
    if sign:
        w, h = ready_sets.NEON_SIZE
        boxes.append((sign[0] - w / 2, sign[0] + w / 2, sign[1] - h / 2, sign[1] + h / 2))
    out = []
    for z in (1.5, 2.0, 2.5):
        for x in sorted({q[0] for q in GRID}, key=abs):
            x0, x1, z1 = x - width / 2, x + width / 2, z + height
            if abs(x) - width / 2 >= 0.7 and abs(x) + width / 2 <= 2.9 and z1 <= 3.6 and \
                    not any(x0 < b[1] + 0.1 and x1 > b[0] - 0.1 and z < b[3] + 0.1 and z1 > b[2] - 0.1 for b in boxes):
                out.append((x, z))
    return out


def plan(lines, set_id, title="", cast=None, log=print):
    """{"place", "things": [{"kind", "v", "pos", "rot", "on_table"}]} for the spoken lines of a video in this ready room,
    or None. pos = [x, y] on the floor, a wall thing's [x, z of its bottom]. Never outdoors, in her room or your edited copy."""
    import ready_sets
    import setgen
    p = ready_sets.PLACES.get(set_id)
    path = setgen.recipe_path(set_id) if p else None
    if not p or not p["indoor"] or p.get("home") or not path or path.parent != setgen.READY_DIR:
        return None
    rec = ready_sets.recipe(set_id)
    table = SP.stock_def("side_table")
    out, floor, wall, side = [], [], [], -1
    for sid, name in things(lines, rec, title, cast, log):
        v = SP.pick_variant(sid, name)
        d = SP.stock_def(sid, sid, "", v)
        on_wall, on_table = d["on"] == "wall", d["on"] == "table"
        r = max(_half(d), _half(table)) if on_table else _half(d)
        h = d["height"] + (table["height"] if on_table else 0.0)
        free = wall_spots(rec, d["width"], d["height"], wall) if on_wall else spots(rec, r, h, floor)
        if not free:
            log(f"  [dress] {name}: no free spot in {p['name']}, left out")
            continue
        x, y = next((q for q in free if q[0] * side > 0), free[0])         # left and right in turn
        side = -1 if x > 0 else 1
        if on_wall:
            wall.append((x - d["width"] / 2, x + d["width"] / 2, y, y + d["height"]))
        else:
            floor.append((x, y, r))
        out.append({"kind": sid, "v": v, "pos": [x, round(y, 2)], "rot": 0 if on_wall else -15 if x > 0 else 15, "on_table": on_table})
    if not out:
        return None
    log(f"  [dress] {p['name']} gets " + ", ".join(t["kind"] for t in out))
    return {"place": set_id, "things": out}
