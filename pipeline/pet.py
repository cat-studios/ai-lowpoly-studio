"""Her cat (2026-12-07, the user: "it'll be a cat and make it only show inside her bedroom and make sure it's
interactable" - from a Reel where a cat sat beside the presenter, blinked and mrrp'd and got its own shots).

The cat is built here from a few parts (no AI, like the stock props) from Settings `pet` (name, coat pattern, fur /
patch / eye / collar colours, size) and only ever shows in her room (set `home`). `add_to_episode` runs at render,
after her room's bookends are added (run_episode):
- it appears beside her on the first shot of every stretch in her room;
- a line of hers that names it ("Mochi", "my cat", "kitty") gives it its own shot (a cutaway) with a meow;
- "pick up / hold / cuddle / snuggle" (+ the cat) puts it in her arms for that line, then it's set down again;
- "pet / pat / scratch / good kitty" makes it purr-bounce and meow;
- her surprised / laughing lines make it jump (bounce) or turn (spin) - it reacts to her;
- `chatty` (quiet / normal / lots) adds its own shots on lines that don't mention it (0 / 1 / 2 a video)."""
import re

DEFAULTS = {"on": True, "name": "Mochi", "pattern": "tabby", "fur": "#e8954a", "patch": "#fff4e6", "eyes": "#6fd26a",
            "collar": "#e0457a", "size": 1.0, "chatty": "normal"}
PATTERNS = ("plain", "tabby", "tuxedo", "calico", "siamese", "socks")
CHATTY = {"quiet": 0, "normal": 1, "lots": 2}
POINTS = re.compile(r"\b(this|that|that's|these|those|here|there|look|see|my)\b", re.I)
MAX_REACTS = 3          # bounces / spins to her lines a video
DARK = "#2b2320"
PINK = "#ff8fa8"

CAT_WORDS = r"(?:my |the |our |a )?(?:cat|kitty|kitten|kitteh|furball|fluffball)"
PICK_RX = re.compile(r"\b(pick(?:s|ing|ed)? (?:\w+ ){0,3}up|hold(?:s|ing)?|cuddl\w*|snuggl\w*|carry|carrying|hug(?:s|ging)?)\b", re.I)
PAT_RX = re.compile(r"\b(pet(?:s|ting)?|pat(?:s|ting)?|stroke|stroking|scratch\w*|scritch\w*|boop|good (?:kitty|boy|girl)|"
                    r"who'?s a good)\b", re.I)


def config(cfg):
    """Settings `pet` over DEFAULTS (cfg = the whole settings dict or just its `pet` part)."""
    p = (cfg or {}).get("pet", cfg) if isinstance(cfg, dict) else {}
    out = dict(DEFAULTS)
    out.update({k: v for k, v in (p or {}).items() if v not in (None, "")})
    out["pattern"] = out["pattern"] if out["pattern"] in PATTERNS else "tabby"
    try:
        out["size"] = max(0.6, min(1.6, float(out["size"])))
    except (TypeError, ValueError):
        out["size"] = 1.0
    return out


def slug(name):
    s = re.sub(r"[^a-z0-9]+", "_", str(name or "").lower()).strip("_")[:18]
    return s or "cat"


def who_of(cfg):
    """The cat's cast name: "pet_<name>" (never clashes with a person or thing the script brings in)."""
    return "pet_" + slug(config(cfg)["name"])


def _p(shape, pos, size, color, rot=(0, 0, 0), glow=False):
    return {"shape": shape, "pos": [round(v, 4) for v in pos], "size": [round(v, 4) for v in size],
            "rot": list(rot), "color": color, "glow": glow}


def cat_def(cfg):
    """A sitting cat facing the camera (-y), ~0.42 m tall at size 1, in its coat pattern."""
    c = config(cfg)
    pat = c["pattern"]
    fur, patch, eyes, collar = c["fur"], c["patch"], c["eyes"], c["collar"]
    body, chest, face, paws, ears, tail, muzzle = fur, fur, fur, fur, fur, fur, patch
    if pat == "tuxedo":
        body = face = ears = tail = DARK if fur.lower() == DEFAULTS["fur"] else fur
        chest = paws = muzzle = patch
    elif pat == "socks":
        paws = chest = patch
    elif pat == "siamese":
        body = chest = patch
        face_mask, ears, paws, tail = DARK, DARK, DARK, DARK
    elif pat == "calico":
        body, chest, paws, muzzle = patch, patch, patch, patch
    elif pat == "plain":
        muzzle = fur
    parts = [
        _p("sphere", (0, 0.04, 0.15), (0.24, 0.3, 0.28), body),                 # haunches
        _p("sphere", (0, -0.02, 0.22), (0.18, 0.16, 0.26), chest),              # chest
        _p("cylinder", (-0.055, -0.08, 0.07), (0.05, 0.05, 0.14), paws),        # front legs
        _p("cylinder", (0.055, -0.08, 0.07), (0.05, 0.05, 0.14), paws),
        _p("sphere", (-0.055, -0.1, 0.015), (0.06, 0.07, 0.03), paws),          # front paws
        _p("sphere", (0.055, -0.1, 0.015), (0.06, 0.07, 0.03), paws),
        _p("sphere", (0, -0.04, 0.36), (0.2, 0.17, 0.165), face),               # head
        _p("pyramid", (-0.06, -0.035, 0.455), (0.06, 0.035, 0.075), ears, rot=(0, 0, 12)),
        _p("pyramid", (0.06, -0.035, 0.455), (0.06, 0.035, 0.075), ears, rot=(0, 0, -12)),
        _p("pyramid", (-0.06, -0.05, 0.45), (0.03, 0.01, 0.045), PINK, rot=(0, 0, 12)),      # inner ears
        _p("pyramid", (0.06, -0.05, 0.45), (0.03, 0.01, 0.045), PINK, rot=(0, 0, -12)),
        _p("sphere", (0, -0.115, 0.335), (0.09, 0.05, 0.06), muzzle),           # muzzle
        _p("sphere", (0, -0.14, 0.35), (0.022, 0.015, 0.016), PINK),            # nose
        _p("sphere", (-0.042, -0.115, 0.38), (0.04, 0.02, 0.042), eyes, glow=True),
        _p("sphere", (0.042, -0.115, 0.38), (0.04, 0.02, 0.042), eyes, glow=True),
        _p("box", (-0.042, -0.126, 0.38), (0.008, 0.006, 0.03), "#141010"),     # slit pupils
        _p("box", (0.042, -0.126, 0.38), (0.008, 0.006, 0.03), "#141010"),
        _p("cylinder", (0, -0.03, 0.29), (0.13, 0.11, 0.025), collar),          # collar
        _p("sphere", (0, -0.088, 0.275), (0.025, 0.02, 0.025), "#f2c840", glow=True),   # its bell
        # the tail curls round the front paws on the floor
        _p("cylinder", (0.13, 0.06, 0.03), (0.05, 0.05, 0.2), tail, rot=(90, 0, -20)),
        _p("cylinder", (0.12, -0.08, 0.025), (0.045, 0.045, 0.16), tail, rot=(90, 0, 70)),
    ]
    if pat == "tabby":                      # darker stripes on the forehead and the back
        stripe = _shade(fur, 0.6)
        parts += [_p("box", (dx, -0.12, 0.425), (0.012, 0.006, 0.035), stripe) for dx in (-0.02, 0, 0.02)]
        parts += [_p("box", (0, 0.03 + 0.06 * k, 0.29 - 0.03 * k), (0.2, 0.02, 0.012), stripe) for k in range(3)]
    elif pat == "calico":
        parts += [_p("sphere", (-0.07, 0.08, 0.2), (0.12, 0.12, 0.12), fur),
                  _p("sphere", (0.06, 0.04, 0.12), (0.12, 0.14, 0.1), DARK),
                  _p("sphere", (-0.05, -0.08, 0.41), (0.08, 0.04, 0.06), fur),
                  _p("sphere", (0.05, -0.08, 0.41), (0.08, 0.04, 0.06), DARK)]
    elif pat == "siamese":
        parts.append(_p("sphere", (0, -0.1, 0.355), (0.12, 0.04, 0.1), face_mask))
    f = c["size"]
    for p in parts:
        p["pos"] = [round(v * f, 4) for v in p["pos"]]
        p["size"] = [round(v * f, 4) for v in p["size"]]
    return {"kind": who_of(c), "name": c["name"], "parts": parts, "height": round(0.48 * f, 3),
            "radius": round(0.2 * f, 3), "width": round(0.3 * f, 3), "exact": True, "on": "floor",
            "complex": False, "size_checked": True, "checked": True, "by": "pet", "pet": True}


def _shade(hexc, k):
    h = str(hexc).lstrip("#")
    try:
        r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return DARK
    return "#%02x%02x%02x" % (int(r * k), int(g * k), int(b * k))


def _names(c):
    n = re.escape(str(c["name"]).strip())
    return re.compile(rf"\b(?:{n}|{CAT_WORDS})\b" if n else rf"\b{CAT_WORDS}\b", re.I)


def _sfx(s, name="meow"):
    cur = s.get("sfx")
    if cur is None:
        s["sfx_auto"] = True                 # not asked for: a fall still thuds beside it
    if cur in (None, ""):
        s["sfx"] = name
    elif isinstance(cur, list):
        if name not in cur:
            cur.append(name)
    elif cur != name:
        s["sfx"] = [cur, name]


def add_to_episode(ep, cfg, log=print):
    """Bring her cat into the shots set in her room (see the module notes). Returns the number of shots it's in.
    An episode's own `"pet": false` keeps it out; Settings pet.on off = never."""
    c = config(cfg)
    if not c.get("on") or ep.get("pet") is False or ep.get("desktop"):
        return 0
    if any(s.get("void") for s in ep.get("shots") or []):
        return 0                                  # the Void (method.void): her room is gone, the cat would float in it
    shots = ep.get("shots") or []
    cur, home = ep.get("set"), []
    for s in shots:
        cur = s.get("set") or cur
        home.append(cur == "home")
    if not any(home):
        return 0
    who = who_of(c)
    cast = ep.setdefault("cast", {})
    if who in cast and not cast[who].get("pet"):
        return 0                              # the script has its own thing by that name
    cast[who] = {"type": "thing", "looks": f"her cat {c['name']}", "pet": True, "scale": 1.0}
    names = _names(c)
    # a plain "cat" thing the director brought on in her room IS her cat (a stock cat stood beside the real one)
    for k in [k for k, v in cast.items() if k != who and not v.get("pet") and v.get("type") != "person"
              and names.fullmatch(k.replace("_", " "))]:
        uses = [i for i, s in enumerate(shots) if any(e.get("who") == k for e in s.get("events") or [])
                or str(s.get("cutaway") or "").replace("_", " ").lower() == k.replace("_", " ").lower()]
        if uses and all(home[i] for i in uses):
            for i in uses:
                shots[i]["events"] = [e for e in shots[i].get("events") or [] if e.get("who") != k]
                if str(shots[i].get("cutaway") or "").replace("_", " ").lower() == k.replace("_", " ").lower():
                    shots[i].pop("cutaway")
                if shots[i].get("action") == "point" and shots[i].get("at"):
                    shots[i]["action"] = "idle"
                    shots[i].pop("at", None)
            cast.pop(k)
            log(f"  her cat: plays '{k}' too")
    pov = ep.get("template") == "pov"         # the viewer's eyes: no full-screen cat shots the script didn't ask for
    own_shots = 0 if ep.get("simple") or pov else CHATTY.get(c.get("chatty"), 1)   # Story mode: no shots of its own
    reacts, holding, cut_lines, busy = 0, False, set(), set()
    groups, order = {}, []
    for k, s in enumerate(shots):
        g = s.get("beat_group", ("_", k))
        if g not in groups:
            order.append(g)
        groups.setdefault(g, []).append(k)
    on_stage = False
    for g in order:
        idx = groups[g]
        first = idx[0]
        if not home[first]:
            on_stage, holding = False, False   # another set: its own Blender pass, the cat isn't built there
            continue
        ss = [shots[k] for k in idx]
        evs = lambda k: shots[k].setdefault("events", [])     # noqa: E731
        if not on_stage:
            evs(first).append({"who": who, "do": "appear"})
            on_stage = True
        if holding:                            # the line after she held it: set down beside her again
            evs(first).append({"who": who, "do": "appear"})
            holding = False
        text = " ".join(str(s.get("line_src") or s.get("line") or "") for s in ss)
        hers = not any(s.get("speaker") for s in ss) and not any(s.get("cutaway") for s in ss)
        named = bool(names.search(text))
        if hers and named and PICK_RX.search(text) and not any(s.get("action") in ("walk_to", "run_to") for s in ss):
            evs(first).append({"who": who, "do": "hold"})
            _sfx(shots[first])
            for s in ss:
                if s.get("camera") in ("closeup", "dramatic", "macro", "selfie", "fisheye"):
                    s["camera"] = "waist"
                if s.get("action") in ("point", "wave", "clap", "celebrate", "show_big", "count_off"):
                    s["action"] = "idle"           # "pick up" read as pointing; her hands are full
            holding = True
            busy.add(g)
            log(f"  her cat: in her arms on '{text[:40]}'")
            continue
        if hers and named and PAT_RX.search(text):
            evs(idx[-1]).append({"who": who, "do": "bounce"})
            _sfx(shots[idx[-1]])
            busy.add(g)
            continue
        if hers and named and not pov and len(idx) >= 1 and g not in cut_lines:
            k = idx[-1] if len(idx) > 1 else idx[0]
            shots[k]["cutaway"] = who.replace("_", " ")
            _sfx(shots[k])
            cut_lines.add(g)
            if k + 1 < len(shots) and home[k + 1]:
                evs(k + 1).append({"who": who, "do": "appear"})     # back beside her after its own shot
            continue
        expr = " ".join(str(s.get("expression") or "") + " " + str(s.get("action") or "") for s in ss)
        if hers and reacts < MAX_REACTS and re.search(r"surprised|scared|laugh|celebrate|angry", expr):
            evs(idx[0]).append({"who": who, "do": "spin" if "laugh" in expr or "celebrate" in expr else "bounce"})
            reacts += 1
            busy.add(g)
    if own_shots:                              # its own shots on lines that don't mention it (the middle ones)
        cands = [g for g in order[1:-1] if home[groups[g][0]] and g not in cut_lines | busy and len(groups[g]) > 1
                 and not any(shots[k].get("cutaway") or shots[k].get("speaker") or shots[k].get("bookend")
                             for k in groups[g])
                 # not a line about something else: "That's my desk where the magic happens", "my chair and stare at
                 # the wall" cut to the cat instead (feature tests 2026-12-10)
                 and not POINTS.search(" ".join(str(shots[k].get("line") or "") for k in groups[g]))]
        step = max(1, len(cands) // (own_shots + 1))
        for g in cands[step - 1::step][:own_shots]:
            k = groups[g][-1]
            if any(e.get("who") == who for e in shots[k].get("events") or []):
                continue
            shots[k]["cutaway"] = who.replace("_", " ")
            _sfx(shots[k])
            if k + 1 < len(shots) and home[k + 1]:
                shots[k + 1].setdefault("events", []).append({"who": who, "do": "appear"})
    n = sum(home)
    log(f"  her cat {c['name']}: in {n} shot(s) in her room")
    return n
