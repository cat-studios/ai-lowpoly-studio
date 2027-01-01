"""What a prop's name is ABOUT, without the describing words: "shiny_old_red_alarm_clock" -> ["alarm", "clock"].

The writer and the AI scene / cast steps pile adjectives onto simple things ("a giant glowing golden trophy"), and
every extra word used to make a brand new model when the studio already had that thing. Matching (stock props,
imported models, the prop library) looks at the thing itself: `core_words`, `head`.
"""
import re
import unicodedata

COLOURS = set("""red orange yellow green blue purple violet pink brown black white grey gray silver golden gold
beige cream teal cyan turquoise magenta maroon navy lilac lavender pastel neon rainbow colorful colourful
multicolored multicoloured dark light pale bright crimson scarlet amber emerald mint peach rose ruby sapphire""".split())
SIZES = set("""big small tiny little huge giant enormous massive large mini miniature toy baby pocket tall short long
wide narrow thick thin fat chunky oversized smol""".split())
LOOKS = set("""old new ancient vintage retro antique modern futuristic shiny glowing sparkly sparkling glittery
rusty dusty dirty clean broken cracked shattered battered worn tattered torn wet dry sticky soggy melting melted
frozen burning burnt burned smoking smoky steaming hot cold warm icy fluffy fuzzy soft hard smooth rough round square
fancy plain simple cute adorable creepy spooky scary haunted magic magical mysterious mystic cursed enchanted
lucky happy sad angry evil friendly funny silly weird strange odd giant's perfect beautiful pretty ugly gross
cool epic legendary classic cozy cosy fresh rotten ripe raw cooked delicious tasty yummy half empty full open
closed opened lit unlit floating flying spinning bouncing falling stacked heavy light-up wooden metal metallic
plastic glass paper stone steel iron copper brass velvet leather fabric woolen wool porcelain ceramic crystal
holographic digital electric electronic mechanical robotic tiny-ass extra super mega ultra mini- one two three a an
the of with some my your her his their this that""".split())
DESCRIBING = COLOURS | SIZES | LOOKS
COMPOUNDS = {("ice", "cream"), ("hot", "dog"), ("fire", "hydrant"), ("light", "bulb"), ("gold", "bar"),
             ("gold", "coin"), ("top", "hat"), ("magic", "wand"), ("crystal", "ball"), ("paper", "cup"),
             ("glass", "jar"), ("cream", "cheese"), ("hot", "chocolate"), ("red", "panda"), ("black", "hole"),
             ("hard", "hat"), ("big", "dipper"), ("little", "dipper"), ("old", "man"), ("hot", "sauce")}
KEEP = {"ice", "fire", "hot", "light", "paper", "glass", "crystal", "magic", "stone"}   # also whole-thing words:
# "ice cream", "fire hydrant", "hot dog", "light bulb", "paper bag" - kept when another word follows them


def words(kind):
    kind = unicodedata.normalize("NFKD", str(kind or "")).encode("ascii", "ignore").decode()      # "Blåhaj" = "blahaj"
    return [w for w in re.split(r"[^a-z0-9']+", kind.lower().replace("_", " ")) if w]


def singular(w):
    if len(w) > 4 and w.endswith("ies"):
        return w[:-3] + "y"
    if len(w) > 4 and w.endswith(("ches", "shes", "sses", "xes", "zzes")):
        return w[:-2]
    if len(w) > 3 and w.endswith("s") and not w.endswith(("ss", "us", "is")):
        return w[:-1]
    return w


def without_with(ws):
    """'bed with wheels' -> bed: what comes after "with" is a detail of the thing, not the thing."""
    return ws[:ws.index("with")] if "with" in ws[1:] else ws


def head(kind):
    """The thing itself: the last word, or the word before "of" / "with" ("cup of coffee" -> cup, "bag of nuts" -> bag,
    "bed with speaker" -> bed: it was matched as a speaker, production 2026-12-06)."""
    ws = without_with(words(kind))
    if "of" in ws[1:]:
        ws = ws[:ws.index("of")]
    return singular(ws[-1]) if ws else ""


def core_words(kind):
    """The name's words minus describing ones (colours, sizes, looks, materials), singular. Never empty when the
    name has a word: the head always stays. A KEEP word stays when it's part of a compound ("ice cream")."""
    ws = without_with(words(kind))
    if "of" in ws[1:]:                        # "cup of coffee": the thing + what's in it
        k = ws.index("of")
        ws = ws[:k] + ws[k + 1:]
    out = []
    kept = {i for i in range(len(ws) - 1) if (ws[i], ws[i + 1]) in COMPOUNDS}
    kept |= {i + 1 for i in kept}
    for i, w in enumerate(ws):
        last = i == len(ws) - 1
        if i in kept:
            out.append(singular(w))
            continue
        if w in DESCRIBING and not last and not (w in KEEP and i + 1 < len(ws) and ws[i + 1] not in DESCRIBING):
            continue
        out.append(singular(w))
    return out or ([singular(ws[-1])] if ws else [])


def _singular_set(text):
    return {singular(w) for w in text.split()} | set(text.split())


# Things that aren't one solid object, so no made-up model can show them (the user, 2026-12-04, about AI props
# called Birds, Orion, Rain, Review Wall, Rivet Strip, Steel Hull Panel): weather and light, the night sky, parts of a
# surface, materials, groups, ideas. A stock prop or one of your imported models still wins (a "snowflake",
# "lightning" or "star" is a stock prop); these only stop the on-demand designer.
NOT_THINGS = _singular_set("""rain raindrop drizzle snow snowfall sleet hail fog mist haze wind breeze gust storm
thunder thunderstorm hurricane tornado blizzard weather smoke steam vapor vapour sunlight sunshine moonlight
starlight shadow darkness glow shine sparkle reflection light lights sky skies horizon atmosphere air sound noise
orion constellation galaxy nebula aurora cosmos universe milky_way stars night day sunset sunrise
review rating opinion comment vibe vibes mood concept theory meme trend joke story lesson plan idea feeling memory
software app program code git github gitlab vim emacs grep linux unix kernel algorithm website internet wifi password
data file files database cloud_storage api
""") | {"milky", "way"}
# Videos may TALK about games / anime / films (the user, 2026-12-11), but a thing named after one is never built:
# a made Pikachu or Creeper would be a copy, not original content
FRANCHISE = set("""minecraft creeper enderman roblox fortnite pokemon pokeball pikachu mario luigi zelda kirby
pacman nintendo marvel avengers spiderman batman superman disney pixar mickey elsa naruto goku genshin
warcraft overwatch valorant gta halo starwars jedi lightsaber hogwarts""".split())
# real people, brands and characters a drawing mustn't be of (visuals.py); only names that mean nothing else (not apple, shell, jaguar,
# swift, drake, caesar), in lower case with spaces for hyphens. The AI looks for the rest
KNOWN = re.compile(r"\b(?:" + "|".join(w.strip() for w in """einstein|elon|isaac newton|napoleon|cleopatra|julius caesar|shakespeare|mozart|beethoven|picasso|van gogh|da vinci|
galileo|darwin|edison|marie curie|freud|gandhi|hitler|stalin|lenin|abraham lincoln|george washington|donald trump|biden|obama|putin|zelensky|
merkel|zuckerberg|bezos|bill gates|steve jobs|oprah|beyonce|beyoncé|rihanna|madonna|elvis|lennon|beatles|bowie|freddie mercury|michael jackson|
michael jordan|lebron|messi|ronaldo|beckham|taylor swift|kardashian|kanye|eminem|billie eilish|ariana grande|lady gaga|brad pitt|tom cruise|dicaprio|
keanu|schwarzenegger|marilyn monroe|charlie chaplin|bruce lee|jackie chan|chuck norris|hawking|oppenheimer|mr ?beast|joe rogan|
coca ?cola|pepsi|mcdonald|starbucks|nike|adidas|ikea|lego|barbie|ferrari|lamborghini|porsche|toyota|volkswagen|bmw|netflix|playstation|xbox|
nutella|oreo|rolex|gucci|heineken|microsoft|spotify|
spider m[ae]n|iron man|hulk|deadpool|harry potter|hermione|voldemort|hello kitty|sonic the hedgehog|simpsons?|shrek|yoda|darth vader|
star wars|star trek|gandalf|gollum|frodo|godzilla|king kong|james bond|spongebob|sponge bob|garfield|snoopy|winnie the pooh|totoro|doraemon|
smurf|tintin|asterix|lara croft|donald duck|homer simpson|sherlock|princess peach""".split("|")) + r")(?:s|es)?\b")
SURFACES = {"wall", "strip", "panel", "hull", "surface", "floor", "ceiling", "trim", "plating", "seam", "border",
            "background", "backdrop", "terrain", "ground", "texture", "pattern", "siding", "cladding", "edge", "layer",
            "coating", "finish", "paint", "wallpaper"}
SURFACE_OK = {"control", "solar", "instrument", "switch", "fuse", "circuit", "climbing", "clock", "door", "garden",
              "notice", "bulletin", "dart", "cork", "dash", "dashboard", "lab", "power", "light", "electric"}
MATERIALS = {"steel", "metal", "iron", "wood", "plastic", "glass", "rubber", "concrete", "stone", "brick", "rivet",
             "chrome", "aluminium", "aluminum", "copper", "brass", "marble", "fabric", "cloth", "leather", "paper",
             "cardboard", "foam", "goo", "slime", "liquid", "water", "lava", "fire", "flame", "flames", "dust", "sand",
             "mud", "dirt", "gas", "plasma", "energy", "magic"}
GROUPS = {"birds", "bees", "bats", "butterflies", "flies", "insects", "bugs", "ants", "fishes", "people", "crowd",
          "flock", "swarm", "herd", "army", "horde", "audience", "group",
          "clouds", "stars", "trees", "forest"}


def is_group(kind):
    """A plural / group of things ("birds", "a flock of pigeons", "bees"): not one object."""
    raw = words(kind)
    return bool(raw) and (raw[-1] in GROUPS or raw[0] in {"flock", "swarm", "herd", "army", "horde", "crowd"})


def not_a_thing(kind, looks=""):
    """True when the name isn't one solid object a model could show (NOT_THINGS / a surface part / a material /
    a group / an idea). Then nothing is made for it."""
    raw = words(kind)
    if not raw:
        return True
    core = core_words(kind)
    h = singular(raw[-1]) if "of" not in raw[1:] else singular(raw[0])
    if is_group(kind) or set(raw) & FRANCHISE:
        return True
    if all(w in NOT_THINGS or singular(w) in NOT_THINGS for w in core):
        return True
    if h in SURFACES and not (set(core) & SURFACE_OK):
        return True
    if all(w in MATERIALS for w in core):
        return True
    try:
        import direct_places
        return direct_places.is_abstract(raw)
    except Exception:
        return False


def simple_kind(kind):
    """"shiny_old_red_alarm_clock" -> "alarm_clock" (the slug of core_words)."""
    return "_".join(core_words(kind))
