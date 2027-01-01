"""
AI-made props. When a set needs something the built-in prop library can't build (a lava rock, a
cauldron, a vending machine...), Ollama designs it as a handful of low-poly primitives (boxes,
cylinders, cones, spheres, rocks) with colours. Each design is validated, saved to
assets/props/<kind>.json and reused by later sets, so the library grows every time you make a set.
Recipes embed the designs they use ("custom_props"), so a set keeps working on its own.
"""
import json
import math
import os
import re
import sys
import time
from pathlib import Path

import awake
import crew

ROOT = Path(__file__).resolve().parent.parent
LIB = ROOT / "assets" / "props"
SHAPES = {"box": "box", "cube": "box", "block": "box", "cuboid": "box",
          "cylinder": "cylinder", "cyl": "cylinder", "tube": "cylinder", "disc": "cylinder", "disk": "cylinder",
          "cone": "cone", "spike": "cone", "pyramid": "pyramid",
          "sphere": "sphere", "ball": "sphere", "dome": "sphere", "ellipsoid": "sphere",
          "rock": "rock", "ico": "rock", "blob": "rock", "lump": "rock"}
PLACES = ("near", "far", "scatter", "wall", "corner", "center")
HEX = re.compile(r"#[0-9a-fA-F]{6}")

GUIDE = (
    "You build ONE small low-poly 3D object (N64 style) out of simple primitive shapes. Reply with JSON only:\n"
    '{"parts": [{"shape": "box|cylinder|cone|pyramid|sphere|rock", "pos": [x, y, z], "size": [w, d, h], '
    '"rot": [rx, ry, rz], "color": "#rrggbb", "glow": false}], "place": "near|far|scatter|wall|corner"}\n'
    "Units are metres. z is up and the object stands on the ground at z=0, so a part's pos is its CENTRE "
    "(a 1 m tall box on the ground has z=0.5). The front faces -y (towards the camera). size is the full "
    "width (x), depth (y) and height (z). rot is in degrees (optional). glow=true for things that give off "
    "light (fire, lava, screens, lamps, magic) - they ignore shading. rock = a lumpy faceted blob.\n"
    "Use 2 to 14 parts. Keep it chunky and readable from far away: few big parts, bold distinct colours, no "
    "tiny details. Real-world scale: a person is 1.6 m tall.\n"
    "Build it like a sculpture: start with the biggest part on the ground at x=0, y=0, then attach each other "
    "part so it touches or overlaps a part already placed (stack upward, stick to the sides). Nothing floats. "
    "Solid objects only - no smoke, mist or light beams.\n"
    "place: near = a few around the stage, far = many in the background (trees, spires), scatter = small "
    "things lying around, wall = furniture that stands against a wall (inside), corner = room corner.\n"
    'Example "street lamp": {"parts": [{"shape": "cylinder", "pos": [0,0,1.5], "size": [0.12,0.12,3], '
    '"color": "#2f3440"}, {"shape": "box", "pos": [0,0,3.1], "size": [0.4,0.4,0.25], "color": "#2f3440"}, '
    '{"shape": "sphere", "pos": [0,0,2.9], "size": [0.3,0.3,0.25], "color": "#ffe7a0", "glow": true}], '
    '"place": "near"}'
)


def design_model(ollama):
    """The model that plans 3D objects (Settings -> AI; a bigger one places parts better)."""
    return (ollama or {}).get("design_model") or (ollama or {}).get("model")


_DESIGN_DOWN = []          # the separate design server didn't answer once: use the main Ollama for the rest of the run


def design_call(fn, ollama, *args, **kw):
    """llm.chat / llm.chat_json for 3D design: on the design server of Settings -> AI ("design_url", e.g. a bigger
    machine on the network) with its design model, else the main Ollama. If the design server can't be reached,
    the main Ollama + main model take over (a render never stops because that machine is off). Only 3D object
    design goes to the design server - scripts, titles, sets and pictures stay on the main one."""
    import llm
    with llm.job("design"):                                  # cloud AI may do 3D design (Settings -> AI)
        return _design_call(fn, ollama, *args, **kw)


def _design_call(fn, ollama, *args, **kw):
    import llm
    set_up = (ollama or {}).get("design_url") or ""          # a big server's address is filled in
    url = "" if (ollama or {}).get("big_server") is False else set_up
    # whatever model the big server has right now (it changes): the one named in Settings if it's still there
    big_model = llm.big_server_model(url, (ollama or {}).get("design_model")) if url and not _DESIGN_DOWN \
        and llm.local_on() else None
    if url and not _DESIGN_DOWN and llm.local_on() and not big_model:
        _DESIGN_DOWN.append("no answer / no models")
        print(f"[props] big model server {url} not answering or has no models - using the main Ollama")
    if big_model:
        try:
            return fn(url, big_model, *args, **kw)
        except (OSError, TimeoutError) as exc:      # connection refused / unreachable / timed out
            _DESIGN_DOWN.append(str(exc))
            print(f"[props] big model server {url} failed ({exc.__class__.__name__}) - using the main Ollama")
    # design_model is a model on THIS server only when no big server is set up; with one set up (switched off or down),
    # it names the big server's model, which this PC doesn't have - use the main model instead
    model = (ollama or {}).get("design_model") if not set_up else None
    return fn(ollama["url"], model or ollama["model"], *args, **kw)


def slug(name):
    s = re.sub(r"[^a-z0-9]+", "_", str(name or "").lower()).strip("_")
    return s[:28].strip("_")


def library():
    """All saved AI props: kind -> definition."""
    out = {}
    if LIB.exists():
        for p in sorted(LIB.glob("*.json")):
            try:
                d = json.loads(p.read_text(encoding="utf-8-sig"))
                if d.get("parts"):
                    if d.get("complex") and d.get("form") != "sprite" and (
                            d.get("checked") is not False or (d.get("look_score") or 0) >= SPRITE_BELOW):
                        # made before 3D-first: "complex" was the AI's guess or a 3-4/10 check - it's a 3D prop
                        # again (unchecked ones are checked on their next use; only a clear fail is a sprite)
                        d["complex"] = False
                    out[d.get("kind", p.stem)] = d
            except Exception:
                continue
    return out


def _num(v, lo, hi, default):
    try:
        v = float(v)
        return default if math.isnan(v) else max(lo, min(hi, v))
    except Exception:
        return default


def _vec(v, n, lo, hi, default):
    if isinstance(v, (int, float)):
        v = [v] * n
    if not isinstance(v, (list, tuple)):
        return list(default)
    v = list(v)[:n] + list(default)[len(v):]
    return [round(_num(x, lo, hi, d), 3) for x, d in zip(v, default)]


def _settle(parts):
    """Gravity: a part hanging in the air (nothing under it) drops onto the part below it, or the ground.
    Parts that overlap something (a canopy around a trunk, a lamp on a pole) are left alone."""
    def box(p):
        (x, y, z), (w, d, h) = p["pos"], p["size"]
        return x - w / 2, x + w / 2, y - d / 2, y + d / 2, z - h / 2, z + h / 2

    done = []
    for p in sorted(parts, key=lambda p: box(p)[4]):
        x0, x1, y0, y1, z0, z1 = box(p)
        under = [box(q) for q in done if box(q)[0] < x1 - 0.02 and box(q)[1] > x0 + 0.02
                 and box(q)[2] < y1 - 0.02 and box(q)[3] > y0 + 0.02 and box(q)[4] < z0]
        support = max([b[5] for b in under], default=0.0)
        if z0 - support > 0.05:
            p["pos"][2] = round(p["pos"][2] - (z0 - support), 3)
        done.append(p)


def clean(raw, kind, looks="", by="ollama", settle=True):
    """Validate an AI design. Returns a definition or None if nothing usable came back."""
    if not isinstance(raw, dict):
        return None
    parts_in = raw.get("parts") or raw.get("shapes") or raw.get("objects") or []
    parts = []
    for p in parts_in[:24]:
        if not isinstance(p, dict):
            continue
        shape = SHAPES.get(str(p.get("shape") or p.get("type") or "box").lower().strip())
        if not shape:
            continue
        size = _vec(p.get("size") or p.get("scale"), 3, 0.02, 14.0, (0.5, 0.5, 0.5))
        pos = _vec(p.get("pos") or p.get("position"), 3, -8.0, 16.0, (0.0, 0.0, size[2] / 2))
        rot = _vec(p.get("rot") or p.get("rotation"), 3, -360.0, 360.0, (0.0, 0.0, 0.0))
        col = str(p.get("color") or p.get("colour") or "").strip()
        part = {"shape": shape, "pos": pos, "size": size, "rot": rot,
                "color": col.lower() if HEX.fullmatch(col) else "#9a9180", "glow": bool(p.get("glow"))}
        if p.get("name"):                      # explainer objects: named parts move together, covers come off
            part["name"] = slug(p["name"]) or "body"
        if p.get("cover"):
            part["cover"] = True
        if p.get("half") in ("back", "front"):  # a round explainer section cut in half (blender_sets._half)
            part["half"] = p["half"]
        parts.append(part)
    if not parts:
        return None
    # sit it on the ground: the lowest point touches z=0 (models often forget the centre rule)
    low = min(p["pos"][2] - p["size"][2] / 2 for p in parts)
    # ...and is centred on its footprint, so placement/spacing works
    cx = (min(p["pos"][0] - p["size"][0] / 2 for p in parts) + max(p["pos"][0] + p["size"][0] / 2 for p in parts)) / 2
    cy = (min(p["pos"][1] - p["size"][1] / 2 for p in parts) + max(p["pos"][1] + p["size"][1] / 2 for p in parts)) / 2
    for p in parts:
        p["pos"] = [round(p["pos"][0] - cx, 3), round(p["pos"][1] - cy, 3), round(p["pos"][2] - low, 3)]
    if settle:                     # (an explainer's chain hangs inside its tank on purpose)
        _settle(parts)
    # footprint + height measured from the parts, not trusted from the model
    radius = max(math.hypot(abs(p["pos"][0]) + p["size"][0] / 2, abs(p["pos"][1]) + p["size"][1] / 2) for p in parts)
    height = max(p["pos"][2] + p["size"][2] / 2 for p in parts)
    if radius > 6 or height > 16:            # far too big for a prop - shrink it to a sane size
        f = min(6 / radius, 16 / height)
        for p in parts:
            p["pos"] = [round(x * f, 3) for x in p["pos"]]
            p["size"] = [round(max(0.02, x * f), 3) for x in p["size"]]
        radius, height = radius * f, height * f
    place = str(raw.get("place") or "").lower()
    if place not in PLACES:
        place = "far" if height > 3 else ("scatter" if radius < 0.4 else "near")
    return {"kind": kind, "name": kind.replace("_", " "), "looks": str(looks)[:200], "place": place,
            "radius": round(min(radius, 4.0), 2), "height": round(height, 2), "parts": parts,
            # always 3D first: only a failed look check (look_checked) or your choice on the Assets page makes
            # it a 2D sprite - the AI's own "too complex" guess made most props flat pictures
            "complex": False,
            "by": by, "created": time.time()}


# --------------------------------------------------------------------------- animals
# The AI's own animal designs come out as a few blocks (a pigeon was an upright cylinder with boxes), so animals
# are built from a body template instead: head, eyes, beak/snout, ears, legs, wings/fins, tail. The AI design (or
# the description) still gives the colours, and real_size() scales it to the real animal.
ANIMAL_FAMILIES = {
    "bird": set("""bird birds pigeon pigeons dove crow raven sparrow parrot seagull gull duck duckling chicken hen
rooster chick owl eagle hawk falcon penguin robin flamingo swan goose turkey canary budgie toucan pelican
magpie ostrich emu peacock hummingbird woodpecker kiwi heron stork vulture parakeet cockatoo puffin""".split()),
    "beast": set("""cat cats kitten kitty dog dogs puppy pup doggo fox wolf horse pony cow cows bull calf pig piglet sheep
lamb goat bear cub rabbit bunny mouse mice rat hamster deer reindeer lion tiger leopard cheetah raccoon squirrel
elephant donkey capybara panda koala otter hedgehog ferret llama alpaca camel moose zebra giraffe hippo rhino
kangaroo monkey dinosaur dino antelope kudu gazelle impala elk stag doe fawn bison buffalo ox yak boar warthog
hyena jaguar panther lynx cougar puma badger beaver skunk mole sloth armadillo anteater meerkat chimp chimpanzee
gorilla orangutan lemur gibbon baboon mammoth wombat platypus mongoose weasel tapir okapi caribou ibex chinchilla
guinea lizard gecko iguana chameleon crocodile alligator turtle tortoise frog toad newt salamander trex pronghorn
greyhound poodle beagle husky labrador retriever terrier dachshund bulldog corgi chihuahua pug hare jackrabbit
tamarin marmoset capuchin macaque mandrill axolotl""".split()),
    "fish": set("fish goldfish shark whale dolphin salmon tuna koi trout piranha orca clownfish pufferfish catfish "
                "swordfish carp guppy stingray seahorse cod shrimp prawn eel".split()),
    "bug": set("ant ants beetle ladybug ladybird bug bugs insect fly housefly cockroach cricket grasshopper "
               "firefly mosquito termite weevil butterfly moth bee bees wasp hornet spider dragonfly "
               "cicada mantis flea crab lobster scorpion".split()),
}
ANIMAL_COLORS = {   # body, wing/back, beak/snout - when the description names no colour
    "pigeon": ("#8d93a3", "#6c7282", "#3a3c44"), "dove": ("#eceef2", "#c9ccd4", "#e8a050"),
    "crow": ("#2b2b33", "#1d1d24", "#3a3a3a"), "raven": ("#2b2b33", "#1d1d24", "#3a3a3a"),
    "duck": ("#d8b46a", "#3f7a4a", "#f0a030"), "chicken": ("#f2efe6", "#e0d8c8", "#f0b030"),
    "hen": ("#b5651d", "#8a4a16", "#f0b030"), "penguin": ("#26262e", "#26262e", "#f0a030"),
    "flamingo": ("#ff8fb8", "#f2709e", "#2a2a2a"), "parrot": ("#3fb04a", "#d94a4a", "#f2d14e"),
    "owl": ("#9a7650", "#6e5236", "#d8b040"), "swan": ("#f4f4f4", "#e4e4e8", "#f08a30"),
    "cat": ("#e0a060", "#c78446", "#f2b8b0"), "kitten": ("#e0a060", "#c78446", "#f2b8b0"),
    "dog": ("#b5835a", "#8a5f3c", "#2a2a2a"), "puppy": ("#d6b07a", "#b58a58", "#2a2a2a"),
    "fox": ("#e07a30", "#f4efe6", "#2a2a2a"), "wolf": ("#8a8f99", "#6a6f78", "#2a2a2a"),
    "pig": ("#f2b0b8", "#e898a4", "#e07a8a"), "sheep": ("#f2f0ea", "#3a3a3a", "#3a3a3a"),
    "cow": ("#f4f2ee", "#2a2a2a", "#f2b8b8"), "horse": ("#8a5a36", "#5a3a22", "#3a2a1a"),
    "bear": ("#6e4a2e", "#553820", "#2a2a2a"), "panda": ("#f4f4f4", "#26232a", "#26232a"),
    "rabbit": ("#ece6dc", "#d8d0c4", "#f2b8c0"), "bunny": ("#ece6dc", "#d8d0c4", "#f2b8c0"),
    "mouse": ("#a8a4a0", "#8a8682", "#f2b8c0"), "rat": ("#8a8682", "#6e6a66", "#f2b8c0"),
    "frog": ("#5aa84a", "#3f8a3a", "#2a2a2a"), "elephant": ("#9a9aa2", "#85858d", "#9a9aa2"),
    "lion": ("#d8a050", "#a0682a", "#3a2a1a"), "tiger": ("#f08a30", "#2a2a2a", "#f4efe6"),
    "goldfish": ("#f08a30", "#f2b060", "#f4efe6"), "ladybug": ("#d93a3a", "#1a1a1a", "#1a1a1a"),
    "ladybird": ("#d93a3a", "#1a1a1a", "#1a1a1a"), "bee": ("#f2c230", "#2a2a2a", "#2a2a2a"),
    "firefly": ("#5a4a3a", "#f2e050", "#1a1a1a"), "grasshopper": ("#6aa84a", "#4a8a3a", "#2a2a2a"), "shark": ("#7a8a99", "#5a6a78", "#f4f4f4"),
    "whale": ("#4a6a8a", "#3a5470", "#d8dde4"), "dolphin": ("#8a9aaa", "#6f7f8f", "#d8dde4"),
}
FAMILY_COLORS = {"bug": ("#3a2a22", "#2a1e18", "#1a1a1a"), "bird": ("#9a8a7a", "#7a6a5a", "#e8a040"),
                 "beast": ("#a07850", "#80603c", "#2a2a2a"),
                 "fish": ("#5a8ab0", "#3f6a90", "#f4f4f4")}
FAMILY_HEIGHT = {"bird": 0.35, "beast": 0.6, "fish": 0.5, "bug": 0.05}       # without Ollama to ask (real_size)


def animal_family(kind, looks=""):
    """"bird" / "beast" / "fish" when the prop is an animal (by its name, else its description), else None.
    The name decides first: a "bird feeder" or "cat bed" isn't an animal."""
    parts = [w for w in re.split(r"[^a-z]+", str(kind).lower().replace("_", " ")) if w]
    name = set(parts)
    for fam, words in ANIMAL_FAMILIES.items():     # the LAST word is the thing: "brown dog" yes, "ant farm" no
        if parts and parts[-1] in words and not name & THING_WORDS:
            return fam
    if not str(looks).strip():
        return None
    desc = re.split(r"[^a-z]+", str(looks).lower())
    if len(name - {""}) <= 1 and not name & THING_WORDS:      # "+fluffy a fluffy grey cat" - the looks name it
        for fam, words in ANIMAL_FAMILIES.items():
            if set(desc[:4]) & words:
                return fam
    if len(name - {""}) <= 2 and not (name | set(desc)) & (THING_WORDS | MADE_THINGS):
        # an animal no list knows: its body words say what kind ("kudu: tall, antlers" was 4 grey blocks)
        for fam, words in BODY_HINTS.items():
            if set(desc) & words:
                return fam
    return None


# made things that can have "wings", "horns" or "fur" in their description (a wing chair, a horned helmet)
MADE_THINGS = set("""chair sofa couch armchair table lamp plane airplane jet aircraft rocket machine robot car truck
van bus bike kite hat helmet costume coat rug blanket boots glider drone ship boat instrument trumpet""".split())
BODY_HINTS = {
    "beast": set("antlers antler horns hooves hoof fur furry mane paws snout muzzle whiskers tusks trunk "
                 "mammal four-legged".split()),
    "bird": set("feathers feathered beak wings winged".split()),
    "fish": set("fins gills".split()),
}


THING_WORDS = set("""bed feeder food bowl cage house toy statue plush plushie poster picture painting sign tank
bath kennel hutch nest coop mask costume pillow figurine bone collar leash""".split())


NOT_REAL = set("""with teddy hot corn rocking computer ergonomic wireless gaming cardboard stuffed inflatable balloon lego
animatronic robot mechanical figurines mascot cartoon lucky piggy stone bronze ice snow wifi usb optical bluetooth wired
cordless golden gold crystal trojan glass ceramic porcelain marble metal neon clay carousel hobby""".split())


def real_animal(d):
    """Is this definition a living animal (its name AND what it's shown as), not a rubber duck, a hot dog, an ant farm or
    a "box with cat"? (No stock prop is one.)"""
    import model3d
    ws = set()
    for said in (d.get("kind"), d.get("name")):
        w = re.findall(r"[a-z]+", str(said).lower())
        ws |= set(w[:-2] if tuple(w[-2:]) in model3d.SPECIES else w)             # a golden retriever isn't made of gold
    return bool(d.get("by") != "stock" and d.get("source") != "stock" and animal_family(d.get("kind") or "")
                and animal_family(re.sub(r"[^a-z]+$", "", str(d.get("name") or "").lower()))
                and not ws & (NOT_REAL | THING_WORDS | MADE_THINGS | model3d.NOT_ALIVE))


def _shade(hexcol, f):
    c = hexcol.lstrip("#")
    r, g, b = (int(c[i:i + 2], 16) for i in (0, 2, 4))
    return "#%02x%02x%02x" % tuple(max(0, min(255, round(v * f))) for v in (r, g, b))


def _animal_colours(kind, looks, fam, ai_parts=None):
    """(body, second, accent): a colour word in the description, else the animal's usual colours, else the AI
    design's main colour, else the family's."""
    import catalog
    words = re.split(r"[^a-z]+", f"{looks}".lower())
    named = [catalog.CAST_COLORS[w] for w in words if w in catalog.CAST_COLORS]
    base = next((ANIMAL_COLORS[w] for w in re.split(r"[^a-z]+", f"{kind} {looks}".lower().replace("_", " "))
                 if w in ANIMAL_COLORS), None)
    if named:
        body = named[0]
        second = named[1] if len(named) > 1 else _shade(body, 0.78)
        return body, second, (base or FAMILY_COLORS[fam])[2]
    if base:
        return base
    if ai_parts:
        cols = {}
        for p in ai_parts:
            v = p["size"][0] * p["size"][1] * p["size"][2]
            cols[p["color"]] = cols.get(p["color"], 0) + v
        body = max(cols, key=cols.get)
        return body, _shade(body, 0.78), FAMILY_COLORS[fam][2]
    return FAMILY_COLORS[fam]


def _part(shape, pos, size, color, rot=(0, 0, 0)):
    return {"shape": shape, "pos": [round(v, 3) for v in pos], "size": [round(v, 3) for v in size],
            "rot": [float(v) for v in rot], "color": color, "glow": False}


def animal_parts(fam, body, second, accent):
    """A chunky low-poly animal facing -y (the camera), standing on z=0, about 1 unit tall."""
    eye, white = "#141418", "#f4f4f4"
    if fam == "bird":
        return [
            _part("sphere", (0, 0.02, 0.42), (0.46, 0.72, 0.46), body),                     # body
            _part("sphere", (0, -0.3, 0.74), (0.32, 0.32, 0.32), body),                     # head
            _part("cone", (0, -0.5, 0.72), (0.1, 0.1, 0.2), accent, (90, 0, 0)),             # beak
            _part("sphere", (0.12, -0.42, 0.8), (0.07, 0.07, 0.07), eye),                   # eyes
            _part("sphere", (-0.12, -0.42, 0.8), (0.07, 0.07, 0.07), eye),
            _part("sphere", (0.25, 0.06, 0.46), (0.1, 0.52, 0.3), second, (-12, 0, 0)),      # wings
            _part("sphere", (-0.25, 0.06, 0.46), (0.1, 0.52, 0.3), second, (-12, 0, 0)),
            _part("box", (0, 0.42, 0.42), (0.26, 0.3, 0.06), second, (-25, 0, 0)),          # tail
            _part("cylinder", (0.09, 0, 0.1), (0.04, 0.04, 0.2), accent),                   # legs
            _part("cylinder", (-0.09, 0, 0.1), (0.04, 0.04, 0.2), accent),
        ]
    if fam == "bug":                                                                       # six legs
        legs = []
        for k, y in enumerate((-0.18, 0.0, 0.18)):
            for sx in (1, -1):
                legs.append(_part("cylinder", (sx * 0.3, y, 0.16), (0.05, 0.05, 0.36), second, (0, sx * 55, 0)))
        return [
            _part("sphere", (0, -0.42, 0.42), (0.3, 0.3, 0.28), body),                          # head
            _part("sphere", (0, -0.1, 0.4), (0.3, 0.38, 0.28), body),                           # middle
            _part("sphere", (0, 0.36, 0.44), (0.46, 0.6, 0.42), body),                          # back end
            _part("sphere", (0.09, -0.55, 0.47), (0.07, 0.07, 0.07), "#141418"),                # eyes
            _part("sphere", (-0.09, -0.55, 0.47), (0.07, 0.07, 0.07), "#141418"),
            _part("cylinder", (0.08, -0.56, 0.68), (0.03, 0.03, 0.34), second, (25, 0, 15)),    # antennae
            _part("cylinder", (-0.08, -0.56, 0.68), (0.03, 0.03, 0.34), second, (25, 0, -15)),
        ] + legs
    if fam == "fish":
        return [
            _part("sphere", (0, 0, 0.32), (0.3, 0.9, 0.55), body),                          # body
            _part("cone", (0, 0.58, 0.32), (0.08, 0.36, 0.42), second, (-90, 0, 0)),        # tail
            _part("cone", (0, 0.02, 0.66), (0.06, 0.3, 0.22), second),                      # top fin
            _part("box", (0.17, -0.08, 0.26), (0.04, 0.2, 0.12), second, (0, 25, 0)),       # side fins
            _part("box", (-0.17, -0.08, 0.26), (0.04, 0.2, 0.12), second, (0, -25, 0)),
            _part("sphere", (0.12, -0.3, 0.4), (0.09, 0.09, 0.09), white),                  # eyes
            _part("sphere", (-0.12, -0.3, 0.4), (0.09, 0.09, 0.09), white),
            _part("sphere", (0.15, -0.33, 0.4), (0.05, 0.05, 0.05), eye),
            _part("sphere", (-0.15, -0.33, 0.4), (0.05, 0.05, 0.05), eye),
        ]
    return [                                                                                 # four legs
        _part("sphere", (0, 0.05, 0.52), (0.46, 0.9, 0.44), body),                          # body
        _part("sphere", (0, -0.5, 0.78), (0.4, 0.38, 0.38), body),                          # head
        _part("box", (0, -0.7, 0.72), (0.2, 0.16, 0.15), second),                           # snout
        _part("sphere", (0, -0.79, 0.76), (0.07, 0.05, 0.06), accent),                      # nose
        _part("sphere", (0.1, -0.67, 0.86), (0.07, 0.05, 0.07), eye),                       # eyes
        _part("sphere", (-0.1, -0.67, 0.86), (0.07, 0.05, 0.07), eye),
        _part("cone", (0.13, -0.47, 1.0), (0.13, 0.08, 0.18), second),                      # ears
        _part("cone", (-0.13, -0.47, 1.0), (0.13, 0.08, 0.18), second),
        _part("cylinder", (0.15, -0.25, 0.18), (0.12, 0.12, 0.36), body),                   # legs
        _part("cylinder", (-0.15, -0.25, 0.18), (0.12, 0.12, 0.36), body),
        _part("cylinder", (0.15, 0.32, 0.18), (0.12, 0.12, 0.36), body),
        _part("cylinder", (-0.15, 0.32, 0.18), (0.12, 0.12, 0.36), body),
        _part("cylinder", (0, 0.56, 0.68), (0.07, 0.07, 0.36), second, (-40, 0, 0)),        # tail
    ]


def make_animal(d, kind, looks, fam):
    """Replace an animal definition's parts with the body template, keeping its colours, size and the rest."""
    body, second, accent = _animal_colours(kind, looks, fam, d.get("parts"))
    parts = animal_parts(fam, body, second, accent)
    h0 = max(p["pos"][2] + p["size"][2] / 2 for p in parts)
    want = float(d.get("height") or 0) if d.get("size_checked") else FAMILY_HEIGHT[fam]
    f = (want or FAMILY_HEIGHT[fam]) / h0
    for p in parts:
        p["pos"] = [round(v * f, 3) for v in p["pos"]]
        p["size"] = [round(max(0.01, v * f), 3) for v in p["size"]]
    radius = max(math.hypot(abs(p["pos"][0]) + p["size"][0] / 2, abs(p["pos"][1]) + p["size"][1] / 2) for p in parts)
    d.update(parts=parts, height=round(h0 * f, 2), radius=round(radius, 2), animal=fam,
             complex=False)        # the look check decides if it needs a drawn picture (fails twice -> sprite)
    return d


# --------------------------------------------------------------------------- vehicles
# Only when no imported model fits (imported.match comes first, with stand-ins: a mail van -> the ambulance).
# The AI's own vehicles came out as tilted overlapping slabs; these are chunky toy-like bodies, long side to the
# camera (x), standing on their wheels.
VEHICLE_FAMILIES = {
    "car": set("car cars auto automobile sedan taxi cab jeep suv limo limousine racecar coupe hatchback cop "
               "cruiser buggy".split()),
    "van": set("van minivan camper campervan ambulance".split()),
    "truck": set("truck lorry pickup firetruck tanker dumptruck semi".split()),
    "bus": set("bus coach schoolbus tram trolley".split()),
}
VEHICLE_COLORS = {"mail": "#2b5fb3", "postal": "#2b5fb3", "taxi": "#f2c230", "cab": "#f2c230",
                  "police": "#2b3a73", "cop": "#2b3a73", "ambulance": "#f4f2ee", "fire": "#d94a4a",
                  "firetruck": "#d94a4a", "school": "#f2b030", "schoolbus": "#f2b030", "ice": "#ff8fb8",
                  "delivery": "#c9a36a", "garbage": "#3f7a4a"}
VEHICLE_SIZE = {"car": (4.2, 1.45), "van": (4.8, 2.1), "truck": (6.0, 2.7), "bus": (9.0, 3.0)}   # length, height


def vehicle_family(kind, looks=""):
    """"car" / "van" / "truck" / "bus" when the thing is a road vehicle (its name's last word decides), else None."""
    ws = [w for w in re.split(r"[^a-z]+", str(kind).lower().replace("_", " ")) if w]
    if not ws:
        return None
    for fam, names in VEHICLE_FAMILIES.items():
        if ws[-1] in names or ws[-1].rstrip("s") in names:
            return fam
    if ws[-1] in ("vehicle", "wagon"):
        return "car"
    return None


def vehicle_parts(fam, body, glass="#9fd0e8", tyre="#26232a"):
    """A toy-like vehicle, long side along x, standing on z=0, about 1 unit long."""
    light, dark = "#fff2b0", _shade(body, 0.7)
    wheel = lambda x, y, r: _part("cylinder", (x, y, r), (2 * r, 0.06, 2 * r), tyre, (90, 0, 0))   # noqa: E731
    if fam == "bus":
        parts = [_part("box", (0, 0, 0.2), (1.0, 0.28, 0.27), body),
                 _part("box", (0.03, 0, 0.27), (0.86, 0.285, 0.07), glass),                   # window strip
                 _part("box", (0.49, 0, 0.24), (0.025, 0.24, 0.12), glass)]                   # windscreen
        wheels = [wheel(0.33, s * 0.12, 0.055) for s in (-1, 1)] + [wheel(-0.3, s * 0.12, 0.055) for s in (-1, 1)]
    elif fam == "truck":
        parts = [_part("box", (-0.14, 0, 0.27), (0.7, 0.3, 0.36), body),                       # cargo box
                 _part("box", (0.36, 0, 0.21), (0.27, 0.28, 0.25), dark),                     # cab
                 _part("box", (0.43, 0, 0.27), (0.13, 0.285, 0.1), glass),
                 _part("box", (0.08, 0, 0.07), (0.92, 0.2, 0.05), "#3a3a40")]                 # chassis
        wheels = [wheel(0.35, s * 0.13, 0.07) for s in (-1, 1)] + [wheel(-0.32, s * 0.13, 0.07) for s in (-1, 1)]
    elif fam == "van":
        parts = [_part("box", (0, 0, 0.21), (1.0, 0.36, 0.3), body),
                 _part("box", (0.38, 0, 0.32), (0.2, 0.365, 0.11), glass),                    # front windows
                 _part("box", (0.495, 0, 0.13), (0.02, 0.3, 0.08), dark)]                     # grille
        wheels = [wheel(0.3, s * 0.17, 0.08) for s in (-1, 1)] + [wheel(-0.3, s * 0.17, 0.08) for s in (-1, 1)]
    else:
        parts = [_part("box", (0, 0, 0.14), (1.0, 0.42, 0.15), body),                          # lower body
                 _part("box", (-0.05, 0, 0.26), (0.5, 0.38, 0.12), body),                      # cabin
                 _part("box", (-0.05, 0, 0.265), (0.52, 0.385, 0.08), glass)]                  # windows
        wheels = [wheel(0.3, s * 0.2, 0.08) for s in (-1, 1)] + [wheel(-0.3, s * 0.2, 0.08) for s in (-1, 1)]
    lamps = [_part("sphere", (0.5, s * 0.1, 0.16), (0.03, 0.06, 0.05), light) for s in (-1, 1)]
    for p in lamps:
        p["glow"] = True
    return parts + wheels + lamps


def make_vehicle(d, kind, looks, fam):
    """Replace a vehicle definition's parts with the body template (colour from the name/looks/AI design)."""
    import catalog
    ws = re.split(r"[^a-z]+", f"{kind} {looks}".lower().replace("_", " "))
    named = [catalog.CAST_COLORS[w] for w in ws if w in catalog.CAST_COLORS]
    body = named[0] if named else next((VEHICLE_COLORS[w] for w in ws if w in VEHICLE_COLORS), None)
    if not body and d.get("parts"):
        cols = {}
        for p in d["parts"]:
            cols[p["color"]] = cols.get(p["color"], 0) + p["size"][0] * p["size"][1] * p["size"][2]
        body = max(cols, key=cols.get)
    parts = vehicle_parts(fam, body or "#d94a4a")
    length, height = VEHICLE_SIZE[fam]
    if set(ws) & {"toy", "tiny", "mini", "miniature", "model", "little"}:
        length *= 0.08                         # a toy car fits in her hand
    h0 = max(p["pos"][2] + p["size"][2] / 2 for p in parts)
    f = length / 1.0
    for p in parts:
        # built nose along +x; props face -y (moving things turn their -y to where they're going), so turn it
        x, y, z = p["pos"]
        sx, sy, sz = p["size"]
        p["pos"] = [round(y * f, 3), round(-x * f, 3), round(z * f, 3)]
        p["size"] = [round(max(0.01, sy * f), 3), round(max(0.01, sx * f), 3), round(max(0.01, sz * f), 3)]
        if p["shape"] == "cylinder":
            p["rot"] = [0.0, 90.0, 0.0]          # wheels: axle across the vehicle
    radius = max(math.hypot(abs(p["pos"][0]) + p["size"][0] / 2, abs(p["pos"][1]) + p["size"][1] / 2) for p in parts)
    d.update(parts=parts, height=round(h0 * f, 2), radius=round(radius, 2), vehicle=fam, complex=False,
             size_checked=True, on="floor", width=round(length, 2))
    return d


# ----------------------------------------------------------------------------- signs, tags, symbols
# A tag, sign or symbol is a flat shape with WRITING on it - primitive parts can't show that (a Black Friday
# "discount tag" came out as a yellow cone, two red boxes and a ball). The template is a flat board / tag / disc /
# banner, and Blender writes the text on its face (blender_sets.p_custom, d["sign"]).
SIGN_FAMILIES = {
    "tag": {"tag", "label", "sticker", "coupon", "ticket", "voucher", "receipt"},
    "board": {"sign", "signboard", "placard", "billboard", "plaque", "notice", "poster", "menu", "board"},
    "banner": {"banner", "flag"},
    "round": {"symbol", "logo", "badge", "emblem", "seal", "icon", "button"},
}
SIGN_NOT = {"dog", "name", "zodiac", "stop"}        # "dog tag"... stay as they are; a stop sign gets STOP below
SIGN_TEXT = [                                       # (words in the name/looks, what's written) - the first that fits
    (("discount", "percent", "markdown", "clearance", "off"), "-50%"),
    (("sale", "friday", "deal", "deals"), "SALE"),
    (("price", "cost", "priced"), "$9.99"),
    (("free",), "FREE"),
    (("open",), "OPEN"), (("closed",), "CLOSED"), (("stop",), "STOP"), (("exit",), "EXIT"),
    (("wanted",), "WANTED"), (("welcome",), "WELCOME"), (("danger", "warning", "caution"), "!"),
    (("question", "mystery"), "?"), (("love", "heart"), "<3"), (("winner", "first", "gold"), "#1"),
]
SIGN_COLORS = {"-50%": ("#d8262b", "#ffffff"), "SALE": ("#d8262b", "#fff2b0"), "$9.99": ("#f2c230", "#2a2320"),
               "FREE": ("#3f9a4a", "#ffffff"), "STOP": ("#c9302c", "#ffffff"), "!": ("#f2c230", "#2a2320"),
               "<3": ("#ff8fb8", "#ffffff"), "#1": ("#e0b23a", "#3a2a10")}
SIGN_FILLER = {"a", "an", "the", "big", "giant", "huge", "massive", "small", "tiny", "little", "of", "with",
               "red", "blue", "green", "yellow", "white", "black", "gold", "golden", "shiny", "glowing", "neon"}


def sign_family(kind, looks=""):
    """"tag" / "board" / "banner" / "round" when the thing is a flat sign-like object (its name's last word decides,
    as for vehicles and animals), else None."""
    ws = [w for w in re.split(r"[^a-z%$]+", str(kind).lower().replace("_", " ")) if w]
    if not ws or (len(ws) > 1 and ws[-2] in SIGN_NOT and ws[-1] != "sign"):
        return None
    last = ws[-1]
    for fam, names in SIGN_FAMILIES.items():
        if last in names or last.rstrip("s") in names:
            return fam
    if "%" in ws or last in ("percent", "percentage"):
        return "round"
    return None


def sign_text(kind, looks=""):
    """What's written on a sign: from SIGN_TEXT words in its name/looks, else its own describing words."""
    words = re.split(r"[^a-z%$0-9]+", f"{kind} {looks}".lower().replace("_", " "))
    if "%" in f"{kind} {looks}":
        return "-50%"
    for keys, text in SIGN_TEXT:
        if any(k in words for k in keys):
            return text
    nouns = {n for names in SIGN_FAMILIES.values() for n in names}
    own = [w for w in re.split(r"[^a-z0-9]+", str(kind).lower().replace("_", " "))
           if w and w not in nouns and w not in SIGN_FILLER]
    return " ".join(own[:2]).upper()[:14] or "!"


def make_sign(d, kind, looks, fam):
    """Replace a sign-like definition's parts with a flat shape and the text to write on its face."""
    import catalog
    text = sign_text(kind, looks)
    ws = re.split(r"[^a-z]+", f"{kind} {looks}".lower().replace("_", " "))
    named = [catalog.CAST_COLORS[w] for w in ws if w in catalog.CAST_COLORS]
    board, ink = SIGN_COLORS.get(text, ("#f4f0e6", "#2a2320"))
    if named and text not in SIGN_COLORS:
        board = named[0]
        ink = "#2a2320" if sum(int(board[i:i + 2], 16) for i in (1, 3, 5)) > 380 else "#ffffff"
    dark = _shade(board, 0.6)
    # sizes are in each shape's own axes before its rotation (blender_build.prim): a cylinder turned 90 deg about x
    # is (width, height, thickness) - its round face then looks at the camera (-y)
    # portrait shapes: the video is 9:16 and the cutaway camera crops wide things (a 1.4 m tag lost its right side)
    if fam == "tag":           # a hanging price tag: pointed top with the hole and string, the face 0.7 x 0.9
        parts = [_part("box", (0, 0, 0.55), (0.7, 0.04, 0.9), board),
                 _part("pyramid", (0, 0, 1.13), (0.7, 0.04, 0.26), board),                    # the pointed top
                 _part("cylinder", (0, -0.02, 1.1), (0.07, 0.07, 0.01), "#2a2320", (90, 0, 0)),  # the hole
                 _part("box", (0, 0, 1.4), (0.015, 0.015, 0.55), "#e8e0d0")]                   # the string
        face = {"z": 0.55, "w": 0.62, "h": 0.75, "x": 0.0, "front": -0.02}
    elif fam == "banner":      # a cloth between two poles
        parts = [_part("box", (0, 0, 1.3), (1.2, 0.03, 0.45), board),
                 _part("cylinder", (-0.64, 0, 0.8), (0.05, 0.05, 1.6), dark),
                 _part("cylinder", (0.64, 0, 0.8), (0.05, 0.05, 1.6), dark)]
        face = {"z": 1.3, "w": 1.1, "h": 0.38, "x": 0.0, "front": -0.015}
    elif fam == "round":       # a disc standing up, facing the camera, on a little foot
        parts = [_part("cylinder", (0, 0, 0.5), (0.8, 0.8, 0.06), board, (90, 0, 0)),
                 _part("cylinder", (0, 0.03, 0.5), (0.88, 0.88, 0.04), dark, (90, 0, 0)),    # the rim behind
                 _part("box", (0, 0.03, 0.05), (0.3, 0.2, 0.1), dark)]
        face = {"z": 0.5, "w": 0.62, "h": 0.5, "x": 0.0, "front": -0.03}
    else:                      # a board on a post
        parts = [_part("box", (0, 0, 1.15), (1.1, 0.05, 0.7), board),
                 _part("box", (0, 0.03, 1.15), (1.18, 0.03, 0.78), dark),                    # the frame behind
                 _part("cylinder", (0, 0.05, 0.45), (0.07, 0.07, 0.9), dark)]
        face = {"z": 1.15, "w": 1.0, "h": 0.6, "x": 0.0, "front": -0.025}
    front = face.pop("front")
    d.update(parts=parts, sign={"text": text, "color": ink, "y": round(front - 0.004, 3), **face}, complex=False,
             size_checked=True, on="floor", height=round(max(p["pos"][2] + p["size"][2] / 2 for p in parts), 2),
             radius={"tag": 0.36, "banner": 0.68, "round": 0.45}.get(fam, 0.6),        # its true half-width
             width={"tag": 0.7, "banner": 1.35, "round": 0.9}.get(fam, 1.2))
    d.pop("sprite", None)
    return d


def template_for(kind, looks=""):
    """("sign", family) / ("animal", family) / ("vehicle", family) when the thing gets a template, else None."""
    s = sign_family(kind, looks)
    if s:
        return "sign", s
    v = vehicle_family(kind, looks)
    if v:
        return "vehicle", v
    a = animal_family(kind, looks)
    return ("animal", a) if a else None


def apply_template(d, kind, looks, tpl):
    fn = {"sign": make_sign, "vehicle": make_vehicle}.get(tpl[0], make_animal)
    return fn(d, kind, looks, tpl[1])


def shown_as_sprite(d):
    """A made prop is EITHER a 3D model (its parts) OR a 2D sprite (its drawing) - never both. It's a sprite only
    when it has no shape parts, or its shapes failed the look check (complex): imported > 3D > sprite.
    blender_sets.p_custom uses the same rule."""
    return bool(d.get("sprite") and (ROOT / d["sprite"]).exists() and needs_picture(d))


def needs_picture(d):
    """Only objects too detailed for simple 3D shapes (or with no shape at all) get a 2D picture.
    Priority: imported model > generated 3D model > 2D picture."""
    return bool(d.get("complex") or not d.get("parts"))


def fallback(kind, looks="", colors=None):
    """No AI available (or it returned junk): a simple stand-in built from the words in the name."""
    words = f"{kind} {looks}".lower()
    c = (colors or ["#8a7f99", "#c4b6a0"])
    glow = any(w in words for w in ("lava", "fire", "glow", "magma", "neon", "lamp", "torch", "crystal", "magic"))
    if any(w in words for w in ("rock", "stone", "boulder", "lava", "magma")):
        parts = [{"shape": "rock", "pos": [0, 0, 0.45], "size": [1.4, 1.1, 0.9], "color": "#3a3438"},
                 {"shape": "rock", "pos": [0.35, -0.2, 0.75], "size": [0.5, 0.4, 0.35], "color": c[0], "glow": glow}]
    elif any(w in words for w in ("tree", "spire", "tower", "pillar", "column", "totem")):
        parts = [{"shape": "cylinder", "pos": [0, 0, 1.2], "size": [0.5, 0.5, 2.4], "color": c[1]},
                 {"shape": "cone", "pos": [0, 0, 3.0], "size": [1.6, 1.6, 1.6], "color": c[0], "glow": glow}]
    else:
        parts = [{"shape": "box", "pos": [0, 0, 0.4], "size": [0.9, 0.7, 0.8], "color": c[1]},
                 {"shape": "sphere", "pos": [0, 0, 1.0], "size": [0.6, 0.6, 0.45], "color": c[0], "glow": glow}]
    for p in parts:
        p.setdefault("rot", [0, 0, 0])
        p.setdefault("glow", False)
    return clean({"parts": parts}, kind, looks, by="fallback")


SIZE_GUIDE = ("You know the real-world size of everyday objects. Reply with JSON only: "
              '{"height_m": number, "width_m": number, "on": "floor" or "table" or "wall"}. '
              "height_m/width_m = a typical real one in metres. on = where it normally stands: floor (furniture, "
              "appliances, plants, vehicles, people-sized things), table (small things you put on a table or "
              "counter: bowls, pots, lamps, samovars, books, food), wall (things that hang).")


def real_size(d, ollama, log=print):
    """Ask once how big the real object is (one number is far more reliable than the shape design's guess) and
    scale the definition to it. Also records where it sits: floor / table / wall."""
    if not ollama or d.get("size_checked"):
        return d
    import llm
    try:
        r = llm.chat_json(ollama["url"], ollama["model"], SIZE_GUIDE,
                          f"Object: {d['kind'].replace('_', ' ')} ({d.get('looks') or ''})", temperature=0.2)
        h = _num(r.get("height_m"), 0.05, 12.0, 0.0)
        wdt = _num(r.get("width_m"), 0.03, 15.0, 0.0)
        on = r.get("on") if r.get("on") in ("floor", "table", "wall") else "floor"
    except Exception as exc:
        log(f"[props] size check for '{d['kind']}' failed ({exc.__class__.__name__})")
        return d
    if h > 0:
        f = h / max(0.05, float(d.get("height", h)))
        for p in d.get("parts", []):
            p["pos"] = [round(x * f, 3) for x in p["pos"]]
            p["size"] = [round(max(0.01, x * f), 3) for x in p["size"]]
        d["height"] = round(h, 2)
        d["radius"] = round(min(4.0, float(d.get("radius", 0.5)) * f), 2)
        if wdt > 0:
            d["width"] = round(wdt, 2)
            squeeze_to_width(d, log)
        d["on"] = on
        if on == "table":
            d["place"] = "scatter"
        d["size_checked"] = True
        log(f"[props] '{d['kind']}' is about {h:.2f} m tall, sits on the {on}")
    return d


def squeeze_to_width(d, log=print):
    """A made prop far wider than the real thing (a "flagpole" 6 m tall and 8 m wide filled a set's whole view) is
    squeezed sideways to its real width (d["width"], from real_size); the height stays. True if it changed."""
    wdt = float(d.get("width") or 0)
    # the real width is often just the main body (a flagpole's pole): allow a quarter of the height for bits that
    # stick out (the flag, a lamp's shade) - only shapes far past that are squeezed
    wdt = max(wdt, 0.25 * float(d.get("height") or 0), 0.3) if wdt > 0 else 0
    if not (wdt > 0 and d.get("parts") and 2 * float(d.get("radius", 0)) > wdt * 1.5) or d.get("model"):
        return False
    g = wdt / (2 * float(d["radius"]))
    for p in d["parts"]:
        p["pos"] = [round(p["pos"][0] * g, 3), round(p["pos"][1] * g, 3), p["pos"][2]]
        p["size"] = [round(max(0.01, p["size"][0] * g), 3), round(max(0.01, p["size"][1] * g), 3), p["size"][2]]
    d["radius"] = round(wdt / 2, 2)
    log(f"[props] '{d.get('kind')}' was far too wide - squeezed to {wdt:.2f} m")
    return True


def add_sprite(d, comfy_cfg, log=print, force=False):
    """Give a prop a picture: ComfyUI draws it and it's cut out (assets/props/<kind>.png). Blender shows the sprite
    as a camera-facing cut-out (N64 style) - much more recognisable than shapes. The shapes stay as the fallback.

    Sprites are phased out (the user, 2026-12-04): nothing draws one by itself any more - only `force` (Assets ->
    🖼 Make it a sprite, the user's own click). Pictures ON things (paintings) are stock props' textures instead."""
    if _preview() or not force:
        return d
    if not comfy_cfg or (d.get("sprite") and (ROOT / d["sprite"]).exists() and not force):
        return d
    import comfy
    kind = d["kind"]
    out = LIB / f"{kind}.png"
    try:
        info = comfy.object_sprite(kind, d.get("looks") or kind.replace("_", " "), out, comfy_cfg,
                                   seed=sum(map(ord, kind)) * 31, log=log)
    except Exception as exc:
        log(f"[props] couldn't draw '{kind}' ({exc.__class__.__name__}: {str(exc)[:80]}) - using shapes")
        info = None
    if info:
        d["sprite"] = f"assets/props/{kind}.png"
        d["sprite_aspect"] = info["aspect"]
        log(f"[props] drew '{kind}' ({info['w']}x{info['h']} px sprite)")
    return d


def _save(d):
    LIB.mkdir(parents=True, exist_ok=True)
    f = LIB / f"{d['kind']}.json"
    if not d.get("renamed") and f.exists():         # a redesign / rebuild keeps the name you gave it (Assets ✏️)
        try:
            old = json.loads(f.read_text(encoding="utf-8-sig"))
            if old.get("renamed"):
                d = dict(d, name=old.get("name") or d.get("name"), renamed=True)
        except Exception:
            pass
    f.write_text(json.dumps(d, indent=1), encoding="utf-8")


# this process = one render (or one job): how long it has spent on models that came to nothing
MAKING = {"refused": 0, "secs": 0.0, "off": ""}
MAX_REFUSED, MAX_WASTED = 2, 600


def _notes(file):
    """{name: value} from a small file beside the imported index: what's remembered about making a thing's model."""
    import imported
    try:
        d = json.loads((imported.LIB / file).read_text(encoding="utf-8"))
    except Exception:
        return {}
    return {k: v for k, v in d.items() if isinstance(v, (int, float))} if isinstance(d, dict) else {}


def _note(file, name, value):
    """Remembers value for name; nothing (None, 0) = forgets it."""
    import imported
    import settings as S
    d = _notes(file)
    d.pop(name, None)
    try:
        S.write_json(imported.LIB / file, {**d, name: value} if value else d)
    except OSError as exc:                     # locked, read-only: no render ends over a note
        print(f"[3d] couldn't save {file} ({exc})")


def refused():
    """{name: when} of the things whose model nobody recognised: not tried again until you ask (Assets -> Props)."""
    return _notes("refused.json")


def _refuse(name, on=True):
    _note("refused.json", name, on and time.time())


def _can_check(cfg):
    """Is there a picture model to check a new 3D model with? Asked once a render; no = no more 3D models in it."""
    import model3d
    if not MAKING.get("looks") and not MAKING["off"]:
        MAKING["looks"] = model3d.can_look(cfg.get("ollama") or {})
        if not MAKING["looks"]:
            MAKING["off"] = "no picture model answers, so nobody could check it"
    return bool(MAKING.get("looks"))


def _make_model(kind, looks, comfy_cfg, log=print, flying=False, keep_unchecked=False):
    """Made by model3d (drawn, TRELLIS 2, blocky, looked at) and added to the Made 3D pack: its record, or None -
    whatever goes wrong: a render never ends over one model. keep_unchecked = you asked for it yourself: a name refused
    before is tried again, and a model nobody could look at is used."""
    import tempfile
    import imported
    import model3d
    import settings as S
    name, t0, rec = f"flying_{kind}" if flying else kind, awake.clock(), None
    if MAKING.get("hangs") or not keep_unchecked and (MAKING["off"] or name in refused()):
        log(f"[3d] no model of '{name}': "
            + (MAKING["off"] or "nobody recognised it before (Assets -> Props: try it again)"))
        return None
    MAKING.setdefault("tried", set()).add(name)
    try:
        cfg = S.load_settings()
        if not keep_unchecked and not _can_check(cfg):
            log(f"[3d] no model of '{name}': {MAKING['off']}")
            return None
        with tempfile.TemporaryDirectory() as tmp:
            glb = Path(tmp) / f"{kind}.glb"
            got = model3d.make(kind, looks, comfy_cfg, glb, faces=int(cfg["model3d"]["faces"]), log=log,
                               ollama=cfg.get("ollama"), flying=flying)
            if got and flying and not got.get("motion") and not got.get("plain"):
                log(f"[3d] the flying '{kind}' has no wings to beat - not used")
                got = {"checked": False}
            if got and got["checked"] is False:
                _refuse(name)
                MAKING["refused"] += 1
            elif got and (got["checked"] or keep_unchecked) and (got["motion"] or not flying):
                rec = imported.add_made(name, glb, looks, log, **got)
                if rec and name in refused():
                    _refuse(name, False)
    except TimeoutError as exc:
        log(f"[3d] ComfyUI didn't finish the model of '{name}' in time ({exc})")
        MAKING["slow"] = MAKING.get("slow", 0) + 1
        # one slow drawing = a full card, the next thing may still work; a second one, or TRELLIS, is the end of it
        if MAKING["slow"] > 1 or not isinstance(exc, model3d.SlowDrawing):
            MAKING["off"], MAKING["hangs"] = "ComfyUI didn't answer in time before", True     # for the buttons too
    except (Exception, SystemExit) as exc:       # imported._probe: "Blender couldn't measure" is a SystemExit
        log(f"[3d] couldn't make the model of '{name}' ({exc.__class__.__name__}: {str(exc)[:160]})")
    if not rec:
        MAKING["secs"] += awake.clock() - t0
        if MAKING["refused"] >= MAX_REFUSED or MAKING["secs"] > MAX_WASTED:
            MAKING["off"] = MAKING["off"] or "enough failed models for one video"
    return rec


def _modelable(kind, log=print, asked=False):
    """Vague words ("bundle", "recap", "the real answer") came out as rainbow blobs (production 2026-12-06), a flock of
    birds as one: only things the studio can name are modelled. asked: show_def let a word it doesn't know through."""
    import visual_plan
    import propwords
    if visual_plan.is_junk(kind, kind if asked else "") or propwords.not_a_thing(kind.replace("_", " ")):
        log(f"[3d] '{kind}' isn't a thing a model can show - no 3D model made")
        return False
    return True


def shapes_chosen(*names):
    """The library's prop of one of these names that you said is right as it is (✅, or a `form`), or None. Its Made 3D
    model is still in the pack then, but isn't used."""
    lib = library()
    have = [lib.get(re.sub(r"^flying_", "", slug(n))) or {} for n in names]
    return next((d for d in have if (d.get("verified") or d.get("form")) and not d.get("made")
                 and not d.get("explainer")), None)


def made_but_unwanted(d):
    """imported.match's answer is a Made 3D model of a prop you keep as it is (shapes_chosen)."""
    import imported
    return bool(d) and str((d.get("model") or {}).get("id")).startswith(imported.MADE_PACK) \
        and bool(shapes_chosen(d["kind"], d["name"]))


def flying_def(kind, looks, comfy_cfg, log=print, like=None):
    """The flying version of a bird / bat / butterfly / dragon, wings out and able to beat (blender_cast): its own Made
    3D model, made the first time a video makes one fly. None = can't: the standing one flies as before.
    It gets the standing one's colours ("colours_of"). like = the standing one's def when both are in the video: None
    unless that is a made model too - two different-looking birds are never mixed."""
    import imported
    kind = re.sub(r"^flying_", "", slug(kind))
    if shapes_chosen(kind):
        return None
    made = [m for p in imported.packs() if p["id"] == imported.MADE_PACK for m in p.get("models", [])]
    stand = next((m for m in made if "motion" in m and not m.get("plain") and m.get("status") == "ok"
                  and (m["id"] == (like.get("model") or {}).get("id") if like else slug(m["name"]) == kind)), None)
    if like and not stand:
        return None
    rec = next((m for m in made if m.get("motion") == "flyer" and m.get("status") == "ok"
                and slug(m["name"]) == f"flying_{kind}"), None)
    rec = rec or (_make_model(kind, looks, comfy_cfg, log, flying=True) if _make_3d_on(comfy_cfg)
                  and _modelable(kind, log) else None)
    d = imported.model_def(rec["id"], kind, looks) if rec else None
    return dict(_real_size(d, kind, looks, log), made_3d=True, **({"colours_of": stand["file"]} if stand else {})) \
        if d else None


def _make_3d_on(comfy_cfg):
    try:
        import settings as S
        return bool(S.load_settings()["model3d"]["on"] and comfy_cfg and not _preview())
    except Exception:
        return False


def made_3d(kind, looks, comfy_cfg, log=print, asked=False):
    """Settings -> Making videos -> "Make real 3D models on this PC" (model3d.py: Z-Image draws it, TRELLIS 2 makes it 3D):
    a new prop becomes a low-poly GLB in the "Made 3D" pack and is used like an imported model - this time and every
    later time (imported models come first). None = off, ComfyUI / TRELLIS 2 missing, it failed, or the picture model
    didn't recognise it: shapes instead."""
    if not _make_3d_on(comfy_cfg):
        return None
    if not _modelable(kind, log, asked):
        return None
    import imported

    def use(rec):
        pack = next(p for p in imported.packs() if p["id"] == imported.MADE_PACK)
        return dict(_real_size(imported.match_model(pack, rec, kind, looks), kind, looks, log), made_3d=True)
    # made for this very name before and not sorted yet (Unknown: match() skips it): used again, not made twice
    cats = imported.category_map()
    old = next((m for p in imported.packs() if p["id"] == imported.MADE_PACK for m in p.get("models", [])
                if m.get("status") == "ok" and cats[m["id"]] == "Unknown" and slug(m["name"]) == slug(kind)), None)
    if old:
        return use(old)
    log(f"[3d] making a real 3D model of '{kind}' on this PC (a drawing, then TRELLIS 2 - a minute or two)")
    rec = _make_model(kind, looks, comfy_cfg, log)
    return use(rec) if rec else None


def imported_def(kind, looks="", setting="", log=print):
    """A real imported model (assets/imported) for `kind`, checked BEFORE anything is generated. None if no match."""
    try:
        import imported
        if imported.is_group(kind):            # "marching_soldier_group", "crowd": several models, not one
            d = imported.crowd_def(kind, looks, setting)
            if d:
                log(f"[props] '{kind}' is a crowd of {len(d['crowd'])} imported models ({d['name']})")
            return d
        if re.split(r"[_\s]+", kind.lower())[-1] in imported.PERSON_NOUNS:
            # one person in a set ("pedestrian"): one of your imported people, not a few blocks (a city's
            # pedestrian was designed from 4 boxes, failed its look check and became a flat picture)
            d = imported.crowd_def(kind, looks, setting, n=1)
            if d:
                log(f"[props] '{kind}' is an imported person ({d['crowd'][0]['name']})")
                return d
        d = imported.match(kind, looks, setting)
    except Exception as exc:
        log(f"[props] imported models unavailable ({exc.__class__.__name__}: {str(exc)[:80]})")
        return None
    if made_but_unwanted(d):
        return None
    return _real_size(d, kind, looks, log)


def _real_size(d, kind, looks, log=print):
    """An imported model's definition at the real thing's size, smaller / bigger when the words say tiny / giant."""
    import imported
    if d and d.get("needs_height"):            # not in the size table: ask once how big the real thing is
        try:
            import settings as S
            m = next(x for p in imported.packs() for x in p.get("models", []) if x["id"] == d["model"]["id"])
            if imported.ask_height(m, S.load_settings().get("ollama"), log):
                d = dict(imported.model_def(m["id"], kind, looks), stand_in=d.get("stand_in", False))
        except Exception as exc:
            log(f"[props] size of '{d['name']}' unknown ({exc.__class__.__name__}) - using its file's size")
    if d:
        ws = set(re.findall(r"[a-z]+", f"{kind} {looks}".lower().replace("_", " ")))
        f = 0.25 if ws & {"tiny", "mini", "miniature", "toy", "baby", "pocket"} else \
            0.55 if ws & {"small", "little", "smol"} else 1.8 if ws & {"giant", "huge", "enormous", "massive"} else 1.0
        if f != 1.0:
            d = dict(d, height=round(max(0.08, d["height"] * f), 3), width=round(d["width"] * f, 3),
                     radius=round(d["radius"] * f, 2))
        log(f"[props] using imported model '{d['name']}' for '{kind}' (from {d['pack']}"
            + (", the closest model there is)" if d.get("stand_in") else ")"))
    return d


def stock_for(kind, looks="", log=print):
    """A stock prop (stock_props.py: made by hand in code, never by AI / ComfyUI) for `kind`, or None. A built-in
    set prop of exactly that name (setgen.PROPS: table, crate, tv...) keeps its own build."""
    try:
        import setgen
        import stock_props
        if slug(kind) in setgen.PROPS:
            return None
        d = stock_props.find(kind, looks)
    except Exception as exc:
        log(f"[props] stock props unavailable ({exc.__class__.__name__}: {str(exc)[:80]})")
        return None
    if d:
        log(f"[props] using stock prop '{d['name']}'" + (f" ({d['variant']})" if d.get("variant") else "")
            + f" for '{kind}'")
    return d


def nothing_def(kind, looks=""):
    """An empty prop: the name isn't one solid object (rain, Orion, a hull panel, birds - propwords.not_a_thing), so
    nothing is shown rather than a made-up model. No parts; a cutaway of it is dropped (look_score 0)."""
    return {"kind": kind, "name": kind.replace("_", " "), "looks": looks, "parts": [], "nothing": True,
            "height": 0.0, "width": 0.0, "radius": 0.0, "checked": False, "look_score": 0, "by": "none"}


IS_REAL = ("Decide if a name from a short video is ONE real, physical thing that could stand in front of a camera: "
           "an object, tool, food, animal, plant, vehicle, building, body of nature, or a generic creature (a dragon, "
           "a ghost). NOT real: a video game, film, show, book, app, brand or franchise, a character from one, a named real "
           "person or band, an idea, feeling, event, process, sound, place, period of time, or anything abstract. Reply with JSON only: "
           "{\"real\": true|false}")
REAL_CACHE = LIB / ".real_check.json"


def is_real(kind, looks="", ollama=None, log=print):
    """False when the name can't be shown as a real thing (a franchise - propwords.FRANCHISE -, an idea, a game):
    then nothing is shown (the user, 2026-12-11: "it would just be better having nothing than something" - Pokemon
    game cutaways were AI-designed consoles). Asks the AI once per name (cached); no AI = True."""
    import propwords as PW
    if set(PW.words(kind)) & PW.FRANCHISE:
        return False
    if not ollama or _preview():
        return True
    try:
        seen = json.loads(REAL_CACHE.read_text(encoding="utf-8"))
    except Exception:
        seen = {}
    if kind in seen:
        return seen[kind]
    import llm
    try:
        r = llm.chat_json(ollama["url"], ollama["model"], IS_REAL,
                          f"Name: {kind.replace('_', ' ')}\nDescribed as: {looks or '-'}", temperature=0.1)
        ok = r.get("real") is not False
    except Exception as exc:
        log(f"[props] couldn't ask if '{kind}' is a real thing ({exc.__class__.__name__}) - assuming it is")
        return True
    seen[kind] = ok
    try:
        REAL_CACHE.write_text(json.dumps(seen, indent=1), encoding="utf-8")
    except Exception:
        pass
    return ok


def model_gone(d):
    """True when a def points at an imported / Made 3D model file that isn't there any more."""
    m = (d or {}).get("model") or {}
    return bool(m.get("file")) and not (ROOT / m["file"]).exists()


def fix_def(kind, d, lib=None, log=print):
    """A def embedded in a set or an older video, brought up to date: a stock prop is built again from today's code;
    a model whose file is gone (the Made 3D pack was cleared, a pack removed) becomes the library prop's own shapes,
    else a stock prop, else a simple stand-in - never a missing file for Blender. Crowds: each member the same."""
    if not isinstance(d, dict):
        return d
    if d.get("crowd"):
        members = [fix_def(m.get("kind") or kind, m, lib, log) for m in d["crowd"]]
        return dict(d, crowd=members)
    if d.get("by") == "stock" or d.get("stock"):
        try:
            import stock_props
            return stock_props.refresh(d)
        except Exception:
            return d
    if not model_gone(d):
        return d
    lib = library() if lib is None else lib
    looks = d.get("looks") or str(kind).replace("_", " ")
    have = lib.get(kind) or lib.get(d.get("library_kind") or "")
    if have and have.get("parts"):
        log(f"[props] '{kind}': its model file is gone - the library's shapes instead")
        return {k: v for k, v in have.items() if k != "made"}
    st = stock_for(kind, looks, log)
    if st:
        return dict(st, height=d.get("height") or st["height"]) if d.get("height_set") else st
    log(f"[props] '{kind}': its model file is gone - a simple stand-in")
    return dict(fallback(kind, looks), height=d.get("height") or 1.0)


def library_find(kind, lib=None):
    """The prop library's entry for `kind`, matched loosely: the exact name, else the same thing without its
    describing words ("shiny_red_alarm_clock" -> alarm_clock, and any library prop that also comes down to that).
    A verified / passed one is preferred. Matching was too strict: every new adjective designed a new model."""
    import propwords as PW
    lib = library() if lib is None else lib
    if kind in lib:
        return lib[kind]
    simple = PW.simple_kind(kind)
    if simple in lib:
        return lib[simple]
    same = [d for k, d in lib.items() if PW.simple_kind(k) == simple and not d.get("explainer")]
    same.sort(key=lambda d: (not d.get("verified"), d.get("checked") is False, -(d.get("look_score") or 0)))
    return same[0] if same else None


def made_after_all(d, comfy_cfg, log=print):
    """The library's shapes were made because 3D couldn't be made just then (a busy card, ComfyUI off...): want_3d.json
    = how many more videos ask again (not in the prop: it would change the picture's key). Never for a prop you made a
    choice about, and nothing is used up when nothing would be drawn. Returns the prop as it is in the library now:
    minutes later you may have changed it, or deleted it (None)."""
    import model3d
    import settings as S
    kind, left = d["kind"], _notes("want_3d.json").get(d["kind"])

    def yours(p):
        return p.get("verified") or p.get("form") or p.get("made")
    if not left or yours(d) or MAKING["off"] or kind in MAKING.get("tried", ()) or not _make_3d_on(comfy_cfg) \
            or not model3d.ready(comfy_cfg)[0] or not _can_check(S.load_settings()):
        return d
    _note("want_3d.json", kind, left - 1)      # first: a render that's stopped halfway has had its try
    got = made_3d(kind, d.get("looks", ""), comfy_cfg, log)
    if got or kind in refused():
        _note("want_3d.json", kind, None)
    now = library().get(kind)
    if got and now and not yours(now):
        now["made"] = {"id": got["model"]["id"], "at": time.time()}
        _save(now)
    return now


def design(kind, looks, setting="", ollama=None, log=print, save=True, comfy_cfg=None, use_imported=True):
    """Get the definition for `kind`. The order (the user, 2026-12-04): 1. your imported models and the stock props
    (an imported model named after the thing, then a stock prop, then an imported stand-in), 2. on demand: the prop
    library (matched without describing words), a real 3D model made now, the AI's shapes. A name that isn't one
    solid object (propwords.not_a_thing) gets nothing at the on-demand step. No sprites any more (add_sprite)."""
    import propwords as PW
    kind = slug(kind)
    real = imported_def(kind, looks, setting, log) if use_imported else None
    if real and not real.get("stand_in"):
        return real
    lib = library()
    have = lib.get(kind)
    if have and have.get("verified"):          # your own ✅ on a made prop wins over the stock one
        real = None
    else:
        st = stock_for(kind, looks, log) if use_imported else None
        if st:
            return st
    if not is_real(kind, looks, None if have and have.get("verified") else ollama, log):     # before a stand-in or the library (it kept old game "consoles")
        log(f"[props] '{kind}' isn't a real thing you could film (a game, a franchise, an idea) - nothing is shown")
        return nothing_def(kind, looks)
    if real:
        return real
    have = have or library_find(kind, lib)
    if have and have.get("kind") != kind:
        log(f"[props] '{kind}' is the library's '{have['kind']}' (same thing, other describing words)")
    md = made_def(have) if have else None
    if have and not md and save and not _preview():
        now = made_after_all(have, comfy_cfg, log)
        if not now:                            # you deleted it meanwhile: this video's shapes, not saved again
            return have
        have, md = now, made_def(now)
    if md:                                     # made real 3D on the Assets page: the model, not the shapes
        log(f"[props] reusing '{kind}' from the prop library (its real 3D model)")
        return md
    if have:
        lk = have.get("kind") or kind            # a loose match keeps the library's own name
        log(f"[props] reusing '{lk}' from the prop library")
        changed = False
        tpl = template_for(lk, have.get("looks", ""))
        if tpl and not have.get(tpl[0]) and have.get("source") != "imported":
            # an animal/vehicle designed before the body templates (a few blocks): rebuilt once, the old file kept
            (LIB / ".trash").mkdir(parents=True, exist_ok=True)
            (LIB / ".trash" / f"{lk}-blocks-{time.strftime('%Y%m%d-%H%M%S')}.json").write_text(
                json.dumps(have, indent=1), encoding="utf-8")
            apply_template(have, lk, have.get("looks", ""), tpl)
            log(f"[props] '{lk}' rebuilt as a {tpl[1]} (the old shape is in assets/props/.trash)")
            changed = True
        if ollama and not _preview() and not have.get("size_checked"):        # older library props get a real size...
            real_size(have, ollama, log)
            changed = have.get("size_checked", False)
        if not have.get("animal") and not have.get("vehicle") and not have.get("sign") and squeeze_to_width(have, log):
            changed = True                                   # ...the real width (older ones could be 8 m wide)...
        if ollama and _prop_check_on() and have.get("check_v", 1) < CHECK_V and have.get("parts") \
                and have.get("form") != "sprite" and have.get("source") != "imported":       # ...a look check (once)...
            have = look_checked(have, lk, have.get("looks", ""), setting, ollama, log)
            changed = True
        if changed and save:
            _save(have)
        return have
    d = None
    if PW.not_a_thing(kind, looks) and (PW.is_group(kind) or not template_for(kind, looks)):
        log(f"[props] '{kind}' isn't one solid object (weather, sky, a surface, a material, a group or an idea) - "
            "nothing is made for it")
        return nothing_def(kind, looks)
    if _preview():                            # a quick preview: a stand-in now, the real design at the render
        d = fallback(kind, looks)
        st = template_for(kind, looks)
        if st and st[0] == "sign":            # a sign costs nothing to build: the preview shows the real one
            apply_template(d, kind, looks, st)
        d["preview"] = True
        return d
    tpl = template_for(kind, looks)
    made = made_3d(kind, looks, comfy_cfg, log) if not (tpl and tpl[0] == "sign") else None
    if made:                                   # a real 3D model made on this PC (model3d.py): it's in the library now
        return made
    if ollama and not (tpl and tpl[0] == "sign"):      # a sign needs no AI shapes: its template is the whole design
        import llm
        user = (f"Object: {kind.replace('_', ' ')}\nWhat it looks like: {looks or kind.replace('_', ' ')}\n"
                + (f"It is part of this place: {setting}\n" if setting else ""))
        for attempt in range(2):
            try:
                d = clean(design_call(llm.chat_json, ollama, crew.brief("props") + GUIDE, user, temperature=0.7), kind, looks)
            except Exception as exc:
                log(f"[props] Ollama failed on '{kind}' ({exc.__class__.__name__}: {str(exc)[:80]})")
                d = None
            if d and len(d["parts"]) >= 2:
                break
    if not d:
        d = fallback(kind, looks)
        if not tpl:
            log(f"[props] '{kind}': simple stand-in shape (no usable AI design)")
    else:
        log(f"[props] designed new prop '{kind}' ({len(d['parts'])} parts, {d['radius']} m wide, {d['height']} m tall)")
    if tpl:                                    # signs, animals, vehicles: a template (coloured like the design)
        apply_template(d, kind, looks, tpl)
        log(f"[props] '{kind}' built as a {tpl[1]}")
    real_size(d, ollama, log)
    if ollama and d.get("parts") and d.get("source") != "imported" and not d.get("complex") and _prop_check_on():
        # every made prop - AI shapes or a body template (duck, van, ant) - is looked at; fails twice -> sprite
        d = look_checked(d, kind, looks, setting, ollama, log)
    if save and (d.get("by") == "ollama" or d.get("sprite") or d.get("animal") or d.get("vehicle") or d.get("sign")):
        _save(d)                               # first: the prop matters more than the note
        if not d.get("sign") and _make_3d_on(comfy_cfg) and _modelable(kind, log) and kind not in refused():
            _note("want_3d.json", kind, 2)
    return d


# ----------------------------------------------------------------------------- does it look like what it is?
# vision score (1-10) that counts as "looks like it". Back to 6 (2026-11-27): it was lowered to 5 while the check was
# judging HER instead of the prop (_is_cutaway, CHECK_V 2) - judged on itself, a 5 is worth one redesign
PROP_PASS = 6
SPRITE_BELOW = 3       # a 3D design that still scores under this after its redesign becomes a 2D sprite - the small
                       # vision model gives most fine 3D props 3-4, which made nearly everything a flat picture


def check_render(d, log=print):
    """A picture of the prop as the cutaway camera frames it (blender_build straight, no video). Path or None."""
    import os
    import shutil
    import subprocess
    import tempfile
    sys.path.insert(0, str(ROOT / "pipeline"))
    import run_episode as R
    import settings as S
    cfg = S.load_settings()
    tmp = Path(tempfile.mkdtemp(prefix="propcheck_"))
    try:
        who = d["kind"]
        ep = {"title": "", "set": "cafe", "start": "center", "music": "", "ambience": "", "co_stars": [],
              "_language": "en", "audio_lead": 0.0, "fps": 6, "render_res": [270, 480],
              "cast": {who: {"type": "thing", "def": d, "looks": d.get("looks", "")}},
              "shots": [{"action": "idle", "camera": "medium", "move": "static", "expression": "neutral",
                         "duration": 0.7, "line": "", "talk": 0.0, "lead": 0.0, "cutaway": who,
                         "events": [{"who": who, "do": "appear", "cutaway": True}]}]}
        ep["character"] = R.resolve_character(ep, cfg)
        (tmp / "ep.json").write_text(json.dumps(ep, default=str), encoding="utf-8")
        (tmp / "frames").mkdir()
        blender = os.environ.get("BLENDER", R.BLENDER_DEFAULT)
        r = subprocess.run([blender, "-b", "--factory-startup", "--python", str(ROOT / "pipeline" / "blender_build.py"),
                            "--", str(tmp / "ep.json"), str(tmp / "frames"), str(tmp / "scene.blend")],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        pngs = sorted((tmp / "frames").glob("f_*.png"))
        if r.returncode != 0 or not pngs:
            log(f"[props] look check: render failed for '{who}'")
            return None
        out = Path(tempfile.gettempdir()) / f"propcheck_{who}_{int(time.time())}.png"
        shutil.copyfile(pngs[-1], out)
        return out
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def look_score(d, ollama, log=print, preview=None):
    """(score 1-10 or None, what's wrong): the vision model looks at the check render. The render is also kept as
    the 3D prop's picture for the Assets page (assets/props/<preview or kind>.3d.png)."""
    import base64
    import shutil
    import llm
    pic = check_render(d, log)
    if not pic:
        return None, ""
    try:
        LIB.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(pic, LIB / f"{slug(preview or d['kind'])}.3d.png")
    except OSError:
        pass
    try:
        r = llm.chat_json(ollama["url"], ollama.get("vision_model") or ollama["model"],
                          "You check simple low-poly 3D props (built from a few boxes, cylinders and spheres) in a "
                          "cartoon game. Be fair: chunky is fine, but someone must be able to tell what it is. Reply "
                          'with JSON only: {"score": 1 to 10 (6 = clearly recognisable), "problem": "what is wrong '
                          'or missing (empty if none)"}',
                          f"It should be: {d['kind'].replace('_', ' ')} ({d.get('looks') or ''})", 0.1,
                          images=[base64.b64encode(pic.read_bytes()).decode("ascii")])
        return max(1, min(10, int(float(r.get("score", 0))))), str(r.get("problem") or "")[:240]
    except Exception as exc:
        log(f"[props] look check unavailable ({exc.__class__.__name__})")
        return None, ""
    finally:
        pic.unlink(missing_ok=True)               # the check render lives in %TEMP%: kept only as the .3d.png


def _preview():
    """A quick preview render (run_episode --preview): no AI design, look checks or drawings - stand-ins only."""
    return bool(os.environ.get("STUDIO_PREVIEW"))


def _prop_check_on():
    if _preview():
        return False
    try:
        import settings as S
        return bool(S.load_settings()["sets"].get("prop_check", True))
    except Exception:
        return True


# 2 = checked with her hidden: before 2026-11-26 she stood in front of every prop in its check picture and the judge
# scored her legs ("a human character wearing a skirt"), so props checked before then are checked again once
CHECK_V = 2


def set_verified(d, on):
    """Your own say over the AI's look score (Assets -> ✅ Verified, the user 2026-11-28): a verified prop counts as
    passed - never re-checked, never turned into a sprite by a score, never dropped from a cutaway. Undo = the score
    decides again (an older check is redone on its next use)."""
    if on:
        d.update(verified=True, checked=True, check_v=CHECK_V)
        if d.get("form") != "sprite" and d.get("parts"):
            d["complex"] = False
    else:
        d.pop("verified", None)
        d["checked"] = (d.get("look_score") or PROP_PASS) >= PROP_PASS if d.get("look_score") is not None else None
    return d


def look_checked(d, kind, looks, setting, ollama, log=print):
    """Check an AI design's look; if it fails, the AI redesigns it once from the critique; if that fails too, it
    becomes a drawn sprite (complex = True -> add_sprite). The best-scoring shape design is kept as the fallback."""
    import llm
    if d.get("verified"):
        return d                                   # you looked at it and said it's right
    best = d
    for attempt in (1, 2):
        score, problem = look_score(d, ollama, log)
        if score is None:                      # no vision model / render: keep it as it is
            return best
        d["look_score"] = score
        log(f"[props] '{kind}' looks like it? {score}/10" + (f" - {problem}" if problem else ""))
        if score >= best.get("look_score", 0):
            best = d
        if score >= PROP_PASS:
            d.update(checked=True, check_v=CHECK_V)
            if d.get("form") != "sprite":
                d["complex"] = False              # a bad old check had made it a picture
            return d
        if attempt == 2 or d.get("sign"):     # a sign's template (shape + its writing) isn't redesigned from shapes
            break
        user = (f"Object: {kind.replace('_', ' ')}\nWhat it looks like: {looks or kind.replace('_', ' ')}\n"
                + (f"It is part of this place: {setting}\n" if setting else "")
                + f"Your last design was checked and did NOT look like it: {problem or 'not recognisable'}. "
                  "Build it again so it clearly reads as this object.")
        try:
            nd = clean(design_call(llm.chat_json, ollama, crew.brief("props") + GUIDE, user, temperature=0.6), kind, looks)
        except Exception:
            nd = None
        if not nd or len(nd["parts"]) < 2:
            break
        f = float(best.get("height", 1.0)) / max(0.05, float(nd["height"]))   # keep the real size already found
        for part in nd["parts"]:
            part["pos"] = [round(x * f, 3) for x in part["pos"]]
            part["size"] = [round(max(0.01, x * f), 3) for x in part["size"]]
        nd.update({k: best[k] for k in ("height", "width", "on", "size_checked", "place") if k in best})
        nd["radius"] = round(min(4.0, float(nd["radius"]) * f), 2)
        d = nd
    if (best.get("look_score") or 0) < SPRITE_BELOW:     # clearly not the thing, even redesigned (no sprites since
        best = dict(best, checked=False, complex=False, check_v=CHECK_V)      # 2026-12-04: it stays 3D, and a weak
        log(f"[props] '{kind}' still doesn't look like it ({best.get('look_score')}/10)")   # cutaway is dropped)
    else:                                              # "a bit off" stays 3D
        best = dict(best, checked=False, complex=False, check_v=CHECK_V)
        log(f"[props] '{kind}' is a bit off ({best.get('look_score')}/10) but stays a 3D model")
    return best


# --------------------------------------------------------------------------- explainer objects
# "How a toilet flushes": the object she presents, built from NAMED parts that move when the narration names them
# (the chain lifts, the flap opens, the water drains), with cover panels that come off to show it cut open.
# Built by blender_sets.p_explainer, animated by blender_cast.explain_moves, put on stage by "[show: toilet]".
MOVES = ("turn", "slide", "spin", "fill", "drain", "pulse", "shake")
EXPLAIN_GUIDE = (
    "You plan a low-poly 3D EXPLAINER model (N64 style) of an object, so a narrator can show how it works: it is "
    "made of SECTIONS (hollow shells you can see into when their front is taken off) with named PARTS inside or on "
    "them, and the parts MOVE when the narration mentions them. You only say what is where - the positions are "
    "worked out for you. Reply with JSON only:\n"
    '{"sections": [{"name": "...", "shape": "box|cylinder|sphere|cone", "size": [width, depth, height], '
    '"color": "#rrggbb", "place": {"rel": "first|behind|in_front|on_top|left|right", "of": "other section", '
    '"z": 0.0}, "open": true}], '
    '"parts": [{"name": "...", "in": "section name", "shape": "box|cylinder|sphere|cone|pyramid", '
    '"at": [x, y, z], "size": [w, d, h], "color": "#rrggbb", "liquid": false}], '
    '"moves": [{"part": "part name", "do": "turn|slide|spin|fill|drain|pulse|shake", "word": "one word from the '
    'narration", "hinge": "back|front|left|right|top|bottom", "axis": "x|y|z", "amount": number, '
    '"dir": "up|down|left|right|forward|back"}]}\n'
    "SECTIONS: sizes in metres at real scale. The first has place rel \"first\". Each other one is placed against "
    "a section already listed: behind it, in front of it, on top of it, left or right of it; z = how high its "
    "bottom starts, as a fraction of that section's height (0 = on the ground, 0.5 = halfway up). open: true when "
    "the narration talks about what is INSIDE it (its front panel comes off).\n"
    "PARTS: at = where its centre is inside its section, as fractions 0 to 1: x 0 = left wall, 1 = right wall; "
    "y 0 = front, 1 = back; z 0 = floor, 1 = ceiling (use a little below 0 or above 1 for things stuck on the "
    "outside, like a handle). size = fractions of the section's size too (0.5 = half as wide). liquid: true for "
    "water, lava, blood, fuel... - a liquid fills its section's bottom: at z = half its size z.\n"
    "MOVES, one for each action the narration describes, in order: turn = rotate amount degrees about axis around "
    "the part's hinge edge (a flap lifting at its back edge: hinge back, axis x, amount -60); slide = move amount "
    "metres in dir; spin = keep turning, amount = turns per second; fill / drain = a liquid's level rises / falls "
    "to amount (0 to 1); pulse = beats bigger and smaller; shake = rattles. word = the word in the narration where "
    "it happens. 2 to 8 moves.\n"
    "Give each section the shape of the real thing - a volcano or a mountain is a cone, a heart, a ball or a head "
    "is a sphere, a tank, a pipe, a can or a tree trunk is a cylinder, a cabinet or a box is a box. Round sections "
    "are cut in half down the middle when opened, like a cross-section drawing, so put the inside parts on that "
    "middle (y = 0.5).\n"
    "Keep it simple and readable: 1 to 4 sections, 3 to 12 parts, bold colours that stand out for the moving "
    "parts.\n"
    'Example "coffee maker" (narration: the heater warms the water, it rises up the tube and drips into the pot): '
    '{"sections": [{"name": "base", "shape": "box", "size": [0.3, 0.3, 0.12], "color": "#2e2e33", '
    '"place": {"rel": "first"}, "open": true}, {"name": "tank", "shape": "box", "size": [0.3, 0.14, 0.3], '
    '"color": "#2e2e33", "place": {"rel": "on_top", "of": "base", "z": 1}, "open": true}], "parts": [{"name": '
    '"heater", "in": "base", "shape": "box", "at": [0.5, 0.5, 0.4], "size": [0.6, 0.5, 0.25], "color": "#ff5a2a"}, '
    '{"name": "water", "in": "tank", "shape": "box", "at": [0.5, 0.5, 0.35], "size": [0.9, 0.9, 0.7], '
    '"color": "#3f8fe0", "liquid": true}, {"name": "tube", "in": "tank", "shape": "cylinder", "at": [0.85, 0.7, 0.5], '
    '"size": [0.1, 0.2, 1.0], "color": "#e8e8e8"}, {"name": "pot", "in": "base", "shape": "cylinder", '
    '"at": [0.5, -0.6, 0.9], "size": [0.7, 0.9, 0.9], "color": "#a8d8ff"}], "moves": [{"part": "heater", '
    '"do": "pulse", "word": "warms"}, {"part": "water", "do": "drain", "word": "rises", "amount": 0.3}, '
    '{"part": "pot", "do": "shake", "word": "drips"}]}'
)

DIRS = {"up": (0, 0, 1), "down": (0, 0, -1), "left": (-1, 0, 0), "right": (1, 0, 0), "forward": (0, -1, 0),
        "front": (0, -1, 0), "back": (0, 1, 0), "backward": (0, 1, 0), "out": (0, -1, 0), "in": (0, 1, 0)}
WALL = 0.035                    # a hollow section's wall thickness (m)


def _shade_hex(c, f):
    c = c if HEX.fullmatch(str(c or "")) else "#9a9180"
    return "#%02x%02x%02x" % tuple(min(255, max(0, int(int(c[i:i + 2], 16) * f))) for i in (1, 3, 5))


# the main section's shape for well-known round things - the model built a volcano, a heart and an egg from boxes
# however the guide asked
ROUND_SHAPES = [("cone", "volcano mountain hill pyramid anthill termite_mound"),
                ("sphere", "heart ball planet earth globe egg eye head balloon bubble apple orange moon sun stomach "
                           "brain lung cell atom"),
                ("cylinder", "tank can bottle pipe tower rocket trunk drum battery candle thermos boiler well silo "
                             "lighthouse tube")]


def _main_shape(kind):
    ws = set(re.findall(r"[a-z]+", str(kind).lower()))
    for shape, words in ROUND_SHAPES:
        if ws & set(words.split()):
            return shape
    return None


def _layout_explainer(raw, kind=""):
    """The AI's plan (sections placed against each other, parts at fractions inside them, moves with named hinges)
    -> parts in metres + moves with real pivots. Hollow box sections get back/side/bottom walls, a lid, and a
    front panel marked cover; other shapes are one cover shape with a dark back panel behind the inside."""
    secs_in = [dict(x) for x in (raw.get("sections") or []) if isinstance(x, dict) and x.get("name")][:4]
    if not secs_in:
        return None
    hint = _main_shape(kind)
    if hint:                                   # the biggest section takes the thing's own shape
        def vol(x):
            v = _vec(x.get("size"), 3, 0.08, 6.0, (0.6, 0.6, 0.8))
            return v[0] * v[1] * v[2]
        biggest = max(secs_in, key=vol)
        biggest["shape"] = hint
        if hint == "sphere":                   # a ball is as deep as it is wide
            v = _vec(biggest.get("size"), 3, 0.08, 6.0, (0.6, 0.6, 0.8))
            biggest["size"] = [v[0], max(v[1], v[0] * 0.8), v[2]]
    secs, parts = {}, []
    for x in secs_in:
        name = slug(x["name"]) or f"section{len(secs)}"
        size = _vec(x.get("size"), 3, 0.08, 6.0, (0.6, 0.6, 0.8))
        pl = x.get("place") if isinstance(x.get("place"), dict) else {}
        rel, of = str(pl.get("rel") or "first").lower(), secs.get(slug(pl.get("of") or ""))
        if not secs or not of or rel == "first":
            c = [0.0, 0.0, size[2] / 2] if not secs else [0.0, 0.0, size[2] / 2]
            if secs and rel != "first":
                of = list(secs.values())[-1]
        if of and rel != "first":
            oc, osz = of["c"], of["size"]
            zf = _num(pl.get("z"), 0.0, 1.5, 0.0)
            bottom = (oc[2] - osz[2] / 2) + osz[2] * zf
            if rel in ("on_top", "top", "above"):
                bottom = oc[2] + osz[2] / 2
                # a cone/pyramid ends in a point and a ball curves away: sitting on its very top, the next section
                # floated above the tip (the volcano's crater) - sink it into the shape instead
                bottom -= osz[2] * {"cone": 0.35, "pyramid": 0.35, "sphere": 0.15}.get(of.get("shape"), 0.0)
            c = [oc[0], oc[1], bottom + size[2] / 2]
            if rel in ("behind", "back"):
                c[1] = oc[1] + osz[1] / 2 + size[1] / 2
            elif rel in ("in_front", "front"):
                c[1] = oc[1] - osz[1] / 2 - size[1] / 2
            elif rel == "left":
                c[0] = oc[0] - osz[0] / 2 - size[0] / 2
            elif rel == "right":
                c[0] = oc[0] + osz[0] / 2 + size[0] / 2
        col = str(x.get("color") or "#c8c8c8")
        col = col if HEX.fullmatch(col) else "#c8c8c8"
        shape = SHAPES.get(str(x.get("shape") or "box").lower(), "box")
        secs[name] = {"c": c, "size": size, "shape": shape, "open": bool(x.get("open", True)), "color": col}
        w, dd, h = size
        if shape == "box":
            t = min(WALL, w / 6, dd / 6, h / 6)
            for nm, pos, sz in (("back", [c[0], c[1] + dd / 2 - t / 2, c[2]], [w, t, h]),
                                ("left", [c[0] - w / 2 + t / 2, c[1], c[2]], [t, dd, h]),
                                ("right", [c[0] + w / 2 - t / 2, c[1], c[2]], [t, dd, h]),
                                ("bottom", [c[0], c[1], c[2] - h / 2 + t / 2], [w, dd, t]),
                                ("top", [c[0], c[1], c[2] + h / 2 - t / 2], [w, dd, t])):
                parts.append({"name": name, "shape": "box", "pos": pos, "size": sz,
                              "color": _shade_hex(col, 0.85 if nm == "back" else 1.0)})
            parts.append({"name": name + "_front", "shape": "box", "pos": [c[0], c[1] - dd / 2 + t / 2, c[2]],
                          "size": [w, t, h], "color": col, "cover": bool(x.get("open", True))})
        else:        # round: cut in half down the middle - the back half stays, the front half is the cover
            parts.append({"name": name, "shape": shape, "pos": list(c), "size": list(size), "color": col,
                          "half": "back"})
            if x.get("open", True):
                parts.append({"name": name + "_front", "shape": shape, "pos": list(c), "size": list(size),
                              "color": col, "half": "front", "cover": True})
            else:
                parts.append({"name": name, "shape": shape, "pos": list(c), "size": list(size), "color": col,
                              "half": "front"})
    for x in (raw.get("parts") or [])[:14]:
        if not isinstance(x, dict) or not x.get("name"):
            continue
        sec = secs.get(slug(x.get("in") or "")) or list(secs.values())[0]
        c0, sz0 = sec["c"], sec["size"]
        at = _vec(x.get("at"), 3, -0.6, 1.6, (0.5, 0.5, 0.5))
        fs = _vec(x.get("size"), 3, 0.02, 1.5, (0.3, 0.3, 0.3))
        size = [max(0.015, fs[k] * sz0[k]) for k in range(3)]
        if x.get("liquid"):        # fills its section from wall to wall, floor up (the AI only says how deep)
            size = [max(0.02, sz0[0] - 2.2 * WALL), max(0.02, sz0[1] - 2.2 * WALL),
                    max(0.02, min(size[2], sz0[2] - 2 * WALL))]
            pos = [c0[0], c0[1], c0[2] - sz0[2] / 2 + WALL + size[2] / 2]
        else:
            pos = [c0[0] - sz0[0] / 2 + at[0] * sz0[0], c0[1] - sz0[1] / 2 + at[1] * sz0[1],
                   c0[2] - sz0[2] / 2 + at[2] * sz0[2]]
            for k in range(3):     # meant to be inside (0..1): keep it inside the walls (a flapper floated above)
                if 0.0 <= at[k] <= 1.0:
                    inner = max(0.02, sz0[k] - 2.2 * WALL)
                    size[k] = min(size[k], inner * 0.95)
                    lo_k, hi_k = c0[k] - inner / 2 + size[k] / 2, c0[k] + inner / 2 - size[k] / 2
                    pos[k] = min(max(pos[k], lo_k), hi_k)
        col = str(x.get("color") or "#ff8a3a")
        parts.append({"name": slug(x["name"]) or "part", "shape": SHAPES.get(str(x.get("shape") or "box").lower(), "box"),
                      "pos": pos, "size": size, "color": col if HEX.fullmatch(col) else "#ff8a3a",
                      "liquid": bool(x.get("liquid"))})
    moves = []
    for mv in (raw.get("moves") or [])[:10]:
        if not isinstance(mv, dict):
            continue
        mv = dict(mv)
        name = slug(mv.get("part") or "")
        mine = [q for q in parts if q["name"] == name]
        if mine and str(mv.get("do") or "").lower() in ("turn", "rotate", "open"):
            lo = [min(q["pos"][k] - q["size"][k] / 2 for q in mine) for k in range(3)]
            hi = [max(q["pos"][k] + q["size"][k] / 2 for q in mine) for k in range(3)]
            mid = [(a + b) / 2 for a, b in zip(lo, hi)]
            edge = {"back": (1, hi), "front": (1, lo), "left": (0, lo), "right": (0, hi), "top": (2, hi),
                    "bottom": (2, lo)}.get(str(mv.get("hinge") or "").lower())
            if edge:
                mid[edge[0]] = edge[1][edge[0]]
            mv["pivot"] = mid
        if isinstance(mv.get("dir"), str):
            dv = DIRS.get(mv["dir"].lower().strip(), (0, 0, 1))
            amt = _num(mv.get("amount"), -3.0, 3.0, 0.15)
            mv["dir"] = [round(v * amt, 3) for v in dv]
        moves.append(mv)
    return {"parts": parts, "moves": moves}


def _explainer_clean(raw, kind, looks):
    if isinstance(raw, dict) and raw.get("sections"):
        raw = _layout_explainer(raw, kind) or raw
    if not isinstance(raw, dict):
        return None
    d = clean(raw, kind, looks, settle=False)
    if not d:
        return None
    # clean() centred it on its footprint and stood it on the ground: move the pivots the same way
    shift = None
    try:
        ps = [p for p in raw["parts"] if isinstance(p, dict)]
        sz = [_vec(p.get("size") or p.get("scale"), 3, 0.02, 14.0, (0.5, 0.5, 0.5)) for p in ps]
        po = [_vec(p.get("pos") or p.get("position"), 3, -8.0, 16.0, (0.0, 0.0, s[2] / 2)) for p, s in zip(ps, sz)]
        cx = (min(q[0] - s[0] / 2 for q, s in zip(po, sz)) + max(q[0] + s[0] / 2 for q, s in zip(po, sz))) / 2
        cy = (min(q[1] - s[1] / 2 for q, s in zip(po, sz)) + max(q[1] + s[1] / 2 for q, s in zip(po, sz))) / 2
        shift = [-cx, -cy, -min(q[2] - s[2] / 2 for q, s in zip(po, sz))]
    except Exception:
        pass
    names = {p.get("name") or "body" for p in d["parts"] if not p.get("cover")}
    for p in d["parts"]:
        p.setdefault("name", "body")
    d["moves"] = _clean_moves(raw.get("moves"), names)
    for m in d["moves"]:
        if shift and "pivot" in m:
            m["pivot"] = [round(a + b, 3) for a, b in zip(m["pivot"], shift)]
        if m["do"] == "slide":                 # a part slides a little, not off the model ("reseals": 2 m up)
            n = math.sqrt(sum(v * v for v in m["dir"])) or 1.0
            lim = 0.35 * float(d["height"])
            if n > lim:
                m["dir"] = [round(v * lim / n, 3) for v in m["dir"]]
    d.update(explainer=True, complex=False, place="near")
    return d


def _clean_moves(raw, names):
    out = []
    for mv in (raw or [])[:10]:
        if not isinstance(mv, dict):
            continue
        part = slug(mv.get("part") or "")
        do = str(mv.get("do") or "").lower().strip()
        do = {"rotate": "turn", "open": "turn", "move": "slide", "lift": "slide", "rise": "fill", "empty": "drain",
              "beat": "pulse", "grow": "pulse", "vibrate": "shake", "spinning": "spin"}.get(do, do)
        if part not in names or do not in MOVES:
            continue
        m = {"part": part, "do": do, "word": re.sub(r"[^a-z0-9]+", "", str(mv.get("word") or "").lower())[:20]}
        ax = str(mv.get("axis") or "").lower()
        m["axis"] = ax if ax in ("x", "y", "z") else ("x" if do == "turn" else "z")
        dflt = {"turn": 60.0, "slide": 0.15, "spin": 1.0, "fill": 1.0, "drain": 0.1, "pulse": 1.0, "shake": 1.0}[do]
        m["amount"] = round(_num(mv.get("amount"), -720.0, 720.0, dflt), 3)
        if do in ("fill", "drain"):
            m["amount"] = round(max(0.02, min(1.0, m["amount"] if m["amount"] <= 1.0 else m["amount"] / 100)), 3)
        if do == "spin":
            m["amount"] = round(max(-3.0, min(3.0, m["amount"])), 3)
        if do == "slide":
            m["dir"] = _vec(mv.get("dir"), 3, -2.0, 2.0, (0.0, 0.0, 0.15))
        if mv.get("pivot") is not None and do == "turn":
            m["pivot"] = _vec(mv.get("pivot"), 3, -8.0, 16.0, (0.0, 0.0, 0.0))
        out.append(m)
    return out


def _named_prop(kind, looks="", log=print):
    """A stock prop called exactly this, or your own ✅ prop: a body part or an unusual word then isn't in the way
    (the stock Brain, Heart and Battery were never shown)."""
    import propwords as PW
    import stock_props
    ws = PW.words(kind)
    e = stock_props.STOCK.get(stock_props.match(kind) or "")
    return (stock_for(kind, looks, log) if e and ws in e["words"] else None) or shapes_chosen(kind)


def _really(kind, d):
    """Is this stock / imported model the thing itself? Beside her for a whole explainer, a near fit is a wrong one: every
    word of the name that says which thing it is must be the model's too (a graphics card was playing cards, an ice cream
    machine a centrifuge), and a lone word that is no thing by itself can't be half of another's name (a processor was a
    food processor)."""
    import imported
    import propwords as PW
    import stock_props
    if not d or d.get("stand_in") or d.get("crowd"):
        return False
    ws = {w for w in PW.core_words(kind) if w not in PW.DESCRIBING | PW.MATERIALS} or set(PW.core_words(kind))
    e = stock_props.STOCK.get(d.get("stock") or "")
    if e:
        has = {w for ph in e["words"] for w in ph} | {w for v in e["variants"] or () for w in v.split("_")}
        if PW.words(kind)[-1] != PW.head(kind):          # asked for several: "cards". One chip isn't a bag of chips
            has |= {PW.singular(w) for w in has}
        return ws <= has
    has = {PW.singular(w) for w in imported.words(d.get("name"))}
    if any(w not in has and not imported.SYNONYMS.get(w, set()) & has for w in ws):
        return False
    if len(ws) > 1:
        return True
    phrases, name = [ph for x in stock_props.STOCK.values() for ph in x["words"]], PW.words(kind)[-1]
    return [name] in phrases or [name + "s"] not in phrases and not has - ws - PW.DESCRIBING - PW.MATERIALS   # (chip, chips)


def ready_model(kind, looks="", log=print):
    """The model the studio has of exactly this thing, without making one: an explainer that passed its check, a stock prop, your own
    ✅ one, an imported one. None = none."""
    import propwords as PW
    import visual_plan
    have = library().get("explain_" + slug(kind))
    if have and have.get("explainer") and have.get("checked") is not False:
        return have
    if PW.singular(kind) in TWO_THINGS:
        return None
    found = _named_prop(kind, looks, log)
    if not found and not visual_plan.is_junk(kind) and not visual_plan._is_body(kind.replace("_", " ")):
        found = next((d for d in (imported_def(kind, looks, "", log), stock_for(kind, looks, log)) if _really(kind, d)), None)
    if found and found.get("stock"):            # by its own name, not a word that also finds it (a token is no Coin, a form no Clipboard)
        own = {PW.singular(w) for w in PW.words(f"{found['stock'].replace('_', ' ')} {found.get('name') or ''}")}
        asked = {SAME.get(PW.singular(w), PW.singular(w)) for w in PW.words(kind)} - PW.DESCRIBING
        return found if asked and asked <= own else None
    return found


SAME = {"fridge": "refrigerator", "pc": "computer", "bike": "bicycle", "airplane": "plane", "aeroplane": "plane"}
TWO_THINGS = {"bat", "mouse", "crane", "web", "bug", "seal", "key", "pen", "card", "chip", "bar", "horn", "organ"}      # (the model is one of them)


# what follows the thing in a How it works title ("how does a toaster | know when to pop?"): without it "card readers" was a card
DOES = set("""work works run runs know knows make makes clean cleans fly flies float floats keep keeps stay stays move moves get gets turn
turns tell tells see sees hear hears play plays print prints cook cooks heat heats cool cools spin spins stop stops start starts pop pops
find finds record records measure measures store stores charge charges open opens close closes lift lifts pump pumps sound sounds glow
glows light lights count counts use uses erupt erupts burn burns grow grows form forms actually really not so without inside and from when while if on in""".split())


def thing_of(title):
    """The one thing a How it works title is about, when the studio has a model of it ("How does a washing machine work?" ->
    "washing_machine"), else None."""
    m = re.search(r"\b(?:how|inside|why)(?: (?:do|does|did|can|is|are))?(?: (?:an?|the|your|my|our|old|every|this|that))* ([a-z][a-z ]*)(?!['\u2019a-z])",
                  str(title or "").lower())
    ws = re.sub(r" works?$", "", m.group(1).strip()).split() if m else []
    if ws[:1] in (["machine"], ["thing"], ["world"], ["device"]):
        return None
    for n in range(min(3, len(ws)), 0, -1):
        thing = SAME.get("_".join(ws[:n]), "_".join(ws[:n]))
        if (n == len(ws) or ws[n] in DOES) and ready_model(thing, log=lambda *a: None):
            return thing
    return None


def only_ready_shows(lines):
    """The AI writer's How it works script without the [show: x] nothing would come for (7 of 16 finished videos stood there empty)."""
    import propwords as PW
    ready, out, kept = {}, [], False

    def have(name):
        return ready.setdefault(name, bool(ready_model(name, log=lambda *a: None)))

    def shown(tok):
        """The token as it stays ("washing machine" -> "washing_machine"), or "" = it goes."""
        nonlocal kept
        m = re.match(r"show:\s*(.+)", tok, re.I)
        if not m:
            return tok
        ws = re.sub(r"_(open|inside|part|closed)\b", r" \1", re.sub(r"[<>]", "", m[1].lower())).split()
        while len(ws) > 1 and ws[0] in PW.DESCRIBING:          # (as autodirect.direct reads it)
            ws.pop(0)
        if ws[0] in ("off", "none", "thing", "it", "model", "object", "this", "that"):      # the one on stage
            return tok if kept else ""
        two = "_".join(ws[:2])
        if not have(ws[0]) and len(ws) > 1 and have(two):
            ws[:2], tok = [two], f"show: {' '.join([two, *ws[2:]])}"
        kept = kept or have(ws[0])
        return tok if have(ws[0]) else ""
    for ln in lines:
        def drop(m):
            keep = [x for x in (shown(x.strip()) for x in m[1].split(",")) if x]
            return f"[{', '.join(keep)}] " if keep else ""
        out.append(re.sub(r"\[([^\]]*)\]\s*", drop, ln) if "show:" in ln.lower() else ln)
    return out


def show_def(kind, looks="", lines=(), ollama=None, log=print, comfy_cfg=None, title=""):
    """What "[show: x]" puts on stage: an explainer object that passed its look check, else an imported / stock model of
    exactly that thing, else your own ✅ prop, else a new explainer; when that fails its check (53 of production's 55 did)
    a whole Made 3D model, with its own check and limits, and nothing rather than a wrong one."""
    import visual_plan
    have = library().get("explain_" + slug(kind))
    if not (have and have.get("explainer") and have.get("checked") is not False):
        named = _named_prop(kind, looks, log)
        if named:
            return named
        junk = visual_plan.is_junk(kind, title)
        # a lone word the studio has no model for (cog, prism, lockpick): the script asked for it, so the AI says if it's a thing
        if junk and ollama and not visual_plan.is_junk(kind, f"{title} {kind}"):
            junk = not is_real(kind, looks, ollama, log)
        if junk or visual_plan._is_body(kind.replace("_", " ")):
            log(f"[props] '{kind}' isn't a thing to show")
            return nothing_def(kind, looks)
        plain = imported_def(kind, looks, "", log)
        plain = plain if _really(kind, plain) else stock_for(kind, looks, log)
        if _really(kind, plain):
            return plain
    d = design_explainer(kind, looks, lines, ollama, log, comfy_cfg=comfy_cfg)
    if d.get("checked") is False:
        return made_3d(kind, looks, comfy_cfg, log, asked=True) or nothing_def(kind, looks)
    return d


def design_explainer(kind, looks="", lines=(), ollama=None, log=print, save=True, reuse=True, comfy_cfg=None):
    """An explainer object for `kind`, built for these narration lines (so it has the parts and moves they talk
    about). Saved to the prop library as "explain_<kind>" and reused (its moves still play on their words; the ones
    a new script doesn't say play in turn when it's first shown). Look-checked like any made prop, but never turned
    into a flat picture (the moving parts are the point)."""
    import llm
    kind = slug(kind)
    key = "explain_" + kind
    have = library().get(key)
    if reuse and have and have.get("explainer"):
        log(f"[props] reusing explainer '{kind}' from the prop library")
        if comfy_cfg and not have.get("sprite") and (have.get("look_score") or 10) < SPRITE_BELOW:     # its 3D didn't read: drawn when closed
            have = add_sprite(dict(have, looks=have.get("looks") or kind.replace("_", " ")), comfy_cfg, log)
            if have.get("sprite") and save:
                _save(have)
        return have
    if not ollama or _preview():
        d = fallback(kind, looks)
        d.update(explainer=True, moves=[])
        return d
    narration = " / ".join(str(x) for x in lines if x)[:900]
    # think first: the real object's anatomy in plain words (sections, real sizes, how they sit, what's inside and
    # what moves) - asked straight for the plan, the model stacked every part on one spot or made a flat slab
    try:
        anatomy = design_call(llm.chat, ollama,
                           "You describe how real objects are built, for someone making a simple cut-away model. "
                           "In under 120 words: the 1 to 4 main sections (each with its real width, depth and "
                           "height in metres and where it sits against the others), what is inside each, and which "
                           "parts move and how, for this narration. Plain text, no JSON.",
                           f"Object: {kind.replace('_', ' ')}\nNarration: {narration or 'how it works'}",
                           temperature=0.3)[:1200]
    except Exception:
        anatomy = ""
    user = (f"Object: {kind.replace('_', ' ')}\n" + (f"What it looks like: {looks}\n" if looks else "")
            + (f"How the real one is built: {anatomy}\n" if anatomy else "")
            + f"Narration (what the moves must show): {narration or 'how it works'}")
    best = None
    for attempt in (1, 2):
        try:
            d = _explainer_clean(design_call(llm.chat_json, ollama, crew.brief("props") + EXPLAIN_GUIDE, user, temperature=0.5),
                                 kind, looks)
        except Exception as exc:
            log(f"[props] explainer design failed ({exc.__class__.__name__})")
            d = None
        if not d or len(d["parts"]) < 3:
            continue
        d["kind"], d["looks"] = key, looks or kind.replace("_", " ")
        log(f"[props] explainer '{kind}': {len(d['parts'])} parts "
            f"({', '.join(sorted({p['name'] for p in d['parts']}))}), {sum(1 for p in d['parts'] if p.get('cover'))} "
            f"cover, moves: {', '.join(m['part'] + ' ' + m['do'] for m in d['moves']) or 'none'}")
        score, problem = (None, "")
        if _prop_check_on():
            score, problem = look_score(dict(d, kind=kind), ollama, log, preview=key)
        if score is not None:
            d["look_score"] = score
            log(f"[props] explainer '{kind}' looks like it? {score}/10" + (f" - {problem}" if problem else ""))
        if best is None or (d.get("look_score") or 0) > (best.get("look_score") or 0):
            best = d
        if score is None or score >= PROP_PASS:
            break
        user += f"\nYour last model was checked and did NOT look like it: {problem or 'not recognisable'}. Fix that."
    if not best:
        d = fallback(kind, looks)
        d.update(explainer=True, moves=[], kind=key, checked=False)
        return d
    unseen = _prop_check_on() and best.get("look_score") is None       # the picture model didn't answer: not passed, not kept
    best["checked"] = (best.get("look_score") or (0 if _prop_check_on() else PROP_PASS)) >= PROP_PASS
    if comfy_cfg and (best.get("look_score") or 10) < SPRITE_BELOW:
        # 3D first: only when the closed model doesn't look like the real thing is it shown closed as a drawn
        # picture; "open" always swaps in the cut-away model with its moving parts (blender_sets.p_explainer /
        # blender_cast.explain_moves)
        best = add_sprite(best, comfy_cfg, log)
    if save and not unseen:
        _save(best)
    return best


def redraw(kind, looks=None, log=print):
    """Draw a library prop again (optionally from a new description) - the Assets page's Redraw button."""
    import settings as S
    d = library().get(kind)
    if not d:
        raise SystemExit(f"no prop '{kind}' in the library")
    if looks:
        d["looks"] = str(looks)[:200]
    cfg = S.load_settings()
    if cfg["comfy"].get("mode", "auto") == "off":
        cfg["comfy"]["mode"] = "auto"            # an explicit redraw always asks ComfyUI
    old = LIB / f"{kind}.png"
    if old.exists():
        (LIB / ".trash").mkdir(exist_ok=True)
        old.replace(LIB / ".trash" / f"{kind}-{time.strftime('%Y%m%d-%H%M%S')}.png")
    d.pop("sprite", None)
    from progress import report
    report(0.15, "Drawing with ComfyUI")
    add_sprite(d, cfg["comfy"], log, force=True)
    report(0.95, "Saving")
    if not d.get("sprite"):
        raise SystemExit("ComfyUI couldn't draw it (is ComfyUI running?) - the old picture is in assets/props/.trash")
    if d.get("parts") and not d.get("explainer"):
        d["complex"], d["form"] = True, "sprite"   # you asked for a drawing: a 2D sprite from now on (Assets can switch back)
    _save(d)
    log(f"[props] redrew '{kind}'")


def made_def(d):
    """A library prop that was made real 3D (Assets -> 🧊 Make it real 3D): its Made 3D model at the prop's own size,
    or None (not made, or the model is gone - its shapes are used then)."""
    made = (d or {}).get("made") or {}
    if not made.get("id"):
        return None
    try:
        import imported
        md = imported.model_def(made["id"], d.get("kind", ""), d.get("looks", ""))
    except Exception:
        return None
    if not md:
        return None
    return dict(md, height=d.get("height") or md.get("height"), made_3d=True, library_kind=d.get("kind"))


def can_make_real(d):
    """Props the button can remake: 3D ones built from shapes (not signs - their text is the point - nor explainers,
    whose parts move, nor imported or already made ones)."""
    return bool(d.get("parts")) and not d.get("sign") and not d.get("explainer") and d.get("source") != "imported" \
        and not (d.get("made") or {}).get("id") and d.get("by") != "stock"


def make_real(kind, log=print):
    """Assets -> 🧊 Make it real 3D: the library prop is drawn and made by TRELLIS 2 (model3d.py) into the Made 3D pack;
    the prop keeps its shapes and points at the model ("made"), so every set / video using it gets the real model on
    its next render (and "Use the shapes again" undoes it). True when made."""
    import settings as S
    d = library().get(kind)
    if not d:
        raise SystemExit(f"no prop '{kind}' in the library")
    rec = _make_model(kind, d.get("looks", ""), S.load_settings()["comfy"], log, keep_unchecked=True)
    if not rec:
        log(f"[3d] '{kind}' stays as it was")
        return False
    d = library().get(kind)                    # as it is now: that took minutes
    if not d:
        log(f"[3d] '{kind}' was deleted meanwhile - its model is in the Made 3D pack")
        return False
    d["made"] = {"id": rec["id"], "at": time.time(), **({} if rec.get("checked") else {"unchecked": True})}
    _save(d)
    log(f"[3d] '{kind}' is a real 3D model now - every set using it gets it on its next render")
    return True


def to_retry():
    """What Assets -> Props offers to make again: names whose model was refused, and models that stayed plain (Blender
    couldn't make them blocky)."""
    import imported
    plain = [slug(m["name"]) for p in imported.packs() if p["id"] == imported.MADE_PACK for m in p["models"]
             if m.get("plain")]
    return sorted({*refused(), *plain})


def retry_model(name, log=print):
    """🧊 Try again: a refused or plain model, made once more. True when there's a (better) one now."""
    import imported
    import settings as S
    flying, kind = name.startswith("flying_"), re.sub(r"^flying_", "", name)
    old = [m["id"] for p in imported.packs() if p["id"] == imported.MADE_PACK for m in p["models"]
           if m.get("plain") and slug(m["name"]) == name]
    d = library().get(kind) or {}
    if not flying and (can_make_real(d) or (d.get("made") or {}).get("id") in old):     # (points it at the new one)
        ok = make_real(kind, log)
    else:
        ok = bool(_make_model(kind, d.get("looks", ""), S.load_settings()["comfy"], log, flying, keep_unchecked=True))
    if ok and old:
        imported.delete_models(old)
    return ok


if __name__ == "__main__":
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import settings as S
    if len(sys.argv) > 2 and sys.argv[1] == "make3d":        # Assets: make one prop, or "all", real 3D
        from progress import report
        kinds = [k for k, d in sorted(library().items()) if can_make_real(d)] if sys.argv[2] == "all" else sys.argv[2:]
        print(f"[3d] {len(kinds)} prop(s) to make real 3D", flush=True)
        ok = 0
        for i, k in enumerate(kinds):
            report(i / max(1, len(kinds)), f"Making {k} real 3D ({i + 1}/{len(kinds)})")
            ok += bool(make_real(k))
        print(f"[3d] done: {ok} of {len(kinds)} made", flush=True)
        sys.exit(0 if ok or not kinds else 1)
    if len(sys.argv) > 2 and sys.argv[1] == "retry":         # Assets: a refused model once more
        sys.exit(0 if retry_model(sys.argv[2]) else 1)
    if len(sys.argv) > 2 and sys.argv[1] == "redraw":
        redraw(sys.argv[2], " ".join(sys.argv[3:]) or None)
        sys.exit(0)
    o = S.load_settings()["ollama"]
    print(json.dumps(design(sys.argv[1], " ".join(sys.argv[2:]), ollama=o, save=False), indent=1))
