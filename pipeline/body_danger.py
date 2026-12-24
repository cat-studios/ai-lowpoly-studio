"""Is a video's topic a danger to HER OWN body (germs, no sleep, too much coffee, eating mould)? Only then a Cosy explainer
gets an HP bar and a risk dial (the user, 2026-12-24: "Is it bad to overwater houseplants?" had her health bar in it).
Code decides, not the AI, from the title, then the idea, then the source's title. Unsure = no."""
import re


def _rx(*parts):
    return re.compile(r"(?i)\b(?:" + "|".join(parts) + r")\b")


# looks like a body, isn't one: feelings, sayings, games and stories
FIGURATIVE = _rx(
    r"feelings", r"pride", r"love", r"crush", r"ghosted", r"goodbye", r"break ?up", r"broken heart", r"heart ?broken", r"heartbreak",
    r"memor(?:y|ies)", r"nostalgia", r"obsess\w*", r"toxic (?!mou?ld|fumes|gas|waste|chemicals?|food|air|plants?|berr(?:y|ies)|mushrooms?)\w+",
    r"sleep(?:ing)? on (?:it|an? (?:\w+ )?(?:decision|deal|problem|idea))", r"(?:eat|drink|swallow)\w* (?:your|my) words", r"eat(?:ing)? the rich",
    r"eat(?:ing)? (?:out|alone|together|in bed|the last|at (?:an?|the) \w+|with your elbows)", r"drink and",
    r"(?:sleep|nap|asleep)(?:ing|ping)? (?:(?:at|during) (?!night)\w+|train(?:ing)?)", r"how many people",       # work, school, a movie
    r"smok(?:e|ing) (?:an? |the |your |my |some )?(?:\w+ )?(?:brisket|meat|ribs|salmon|fish|cheese|bees|out)", r"tan(?:ning)? (?:leather|hides?)",
    r"sleep(?:ing)? (?:through|in class|in a tent)", r"licen[cs]e", r"germs? of an? \w+", r"cold feet", r"brain ?rot", r"sick (?:beats?|burns?)", r"viral",
    r"hold(?:ing)? your breath for", r"in (?:a |your |my )?(?:\w+ )?(?:games?|dreams?|films?|movies?|anime|minecraft|roblox|fortnite|deltarune|"
    r"undertale|pok[eé]mon|zelda|the sims)")
# said outright: it does something to YOU
HARMS_YOU = _rx(
    r"mak(?:e|es|ing) (?:you|us|people|humans) (?:very |really )?(?:sick|ill|throw up|vomit|faint|blind|deaf)", r"(?:kill(?:s|ing)?|poison(?:s|ing)?) you", r"(?:get|got|die) (?:sick )?from",
    r"(?:hurt|damage|ruin|harm|strain|destroy|irritate|burn)(?:s|ing)? your (?:eyes?|ears?|skin|teeth|back|neck|spine|lungs?|liver|stomach|"
    r"brain|body|hearing|heart|knees?|joints|kidneys?|gut|scalp|throat)",
    r"bad for (?:you|your (?:eyes?|ears?|skin|teeth|back|neck|spine|lungs?|liver|stomach|brain|body|hearing|heart|knees?|joints|kidneys?|gut|"
    r"scalp|throat|health))")
# the danger is somebody's or something's else: a pet, a plant, a machine, money, people long ago
NOT_HERS = _rx(
    r"(?:cat|dog|pet|puppy|kitten|hamster|rabbit|parrot|goldfish|horse|guinea pig|turtle|snake|dinosaur|dragon|villager)s?(?:['’]s?)?", r"puppies",
    r"(?:house ?)?plants?", r"cact(?:us|i)", r"succulents?", r"orchids?", r"lawns?", r"garden\w*", r"trees?", r"flowers?",
    r"(?:lap ?top|computer|pc|car|engine|batter(?:y|ies)|charger|console|server|printer|router|tv|robot|fridge|washing machine|dishwasher)s?",
    r"linux", r"windows", r"terminal", r"passwords?", r"browser", r"online", r"internet", r"bank", r"money", r"debt", r"savings", r"credit",
    r"medieval", r"romans?", r"egyptians?", r"victorians?", r"vikings?", r"knights?", r"pyramids?", r"astronauts?",
    r"space", r"mars", r"moon", r"venus", r"freezer")
# "Can sharks get sunburn?", "How long do bees sleep?": somebody else does it
OTHERS = re.compile(r"(?i)\b(?:do|does|did|can|could|will|would) (?:the )?(?!(?:humans|adults|women|girls|catgirls|this|vitamins|painkillers)\b)[a-z]+s\b|"
                    r"\b(?:do|does|did|can|could|will|would) (?:fish|sheep|geese|mice|people in)\b|"
                    r"\b(?:do|does|did|can|could|will|would) (?-i:[A-Z])[a-z]+ (?-i:[a-z])|"                       # does Finland drink
                    r"\b(?:if|when) (?:an?|the|your) (?!person|human|woman|girl|catgirl|body)\w+ ")
FOOD = r"(?:coffees?|caffeine|espressos?|energy drinks?|alcohol|sugar|salt|vitamins?|supplements?|painkillers?|melatonin|vodka|wine|beers?)"
PHONE = _rx(r"(?:smart ?)?phones?", r"screens?", r"tablets?", r"keyboards?", r"headphones?", r"earbuds?")
GERMS = _rx(r"germs?", r"bacteria", r"virus(?:es)?", r"mou?ld", r"mou?ldy", r"dust mites?", r"bed ?bugs?", r"parasites?")
ILL = _rx(
    r"sun ?burn\w*", r"sun ?stroke", r"heat ?stroke", r"hypothermia", r"frost ?bite", r"dehydrat\w+", r"food poisoning", r"salmonella",
    r"food safety", r"sleep depriv\w+", r"sleep debt", r"insomnia", r"hypervitaminosis", r"hangovers?", r"concussions?", r"carbon monoxide",
    r"second ?hand smoke", r"caffeine overdose", r"all[- ]nighters?")
# "How dirty is your pillow?": what touches her skin or her food
DIRTY = re.compile(
    r"(?i)\b(?:dirty|filthy|gross|germy)\b.{0,12}\b(?:is|are|on|in)\b (?:your|my|the|a|an) (?:[a-z]+ ){0,2}?(?:hands?|nails|ears?|belly ?button|mouth|tongue|feet|"
    r"skin|pillow\w*|sheets|beds?|mattress|blanket|towels?|sponge|cutting board|sink|floor|carpet|sofa|couch|toilet|bathroom|kitchen|shower|"
    r"(?:tooth|make ?up |hair)brush\w*|water bottle|mug|phones?|keyboard|mouse|remote|door ?(?:knob|handle)|wallet|cash|bag|backpack|shoes|socks|"
    r"headphones|earbuds|glasses|tattoo|swimming pool|hot tub|gym|ice|tap water)\b(?!['’])")
# a question about a risk ...
ASKS = re.compile(
    r"(?i)\b(?:(?:is|are|isn['’]t) (?:it|that|this|you)?\s*(?:\w+ )?(?:really |actually |ever |that )?(?:safe|bad|ok|okay|dangerous|healthy|unhealthy|harmful|"
    r"gross|risky|unsafe)|what (?:happens|would happen)|what if|should (?:you|i)|can (?:you|i)|could (?:you|i)|how (?:long|much|many|bad|dangerous|"
    r"safe)|too (?:much|many|little)|stop(?:ped)?|never|without|every (?:day|night)|all (?:day|night)|dangers?|risks?|overdo\w*|don['’]t|"
    r"didn['’]t)\b")
# (these ask about anything: "Can you eat snow?", but "Can you sleep on a train in Japan?")
WEAK = re.compile(r"(?i)\b(?:what if|should (?:you|i)|can (?:you|i)|could (?:you|i)|how (?:much|many))\b")
# ... and what she does to her own body
DOES = _rx(
    r"(?:eat|drink|lick|chew|swallow|inhal|breath|smok|vap|snort)(?:e|es|s|ing|ed)?(?! up\b)", r"ate", r"drank",
    rf"(?:too (?:much|many)|overdo(?:ing)?|tak(?:e|ing)|quit(?:ting)?) (?:\w+ )?{FOOD}", rf"{FOOD} .*(?:too much|too many|every (?:day|night))",
    r"(?:sleep(?:ing)?|slept|fall(?:ing)? asleep|nap(?:ping)?|stay(?:ing)? (?:up|awake))", r"skip(?:ping)? (?:breakfast|lunch|dinner|meals?|sleep|showers?|water)",
    r"hold(?:ing)? (?:in )?(?:your|my|a|the|in) (?:breath|pee|sneeze|fart|burp|poop)", r"hold(?:ing)? in",
    r"crack(?:ing)? (?:your|my) (?:knuckles|neck|back)", r"bit(?:e|ing) (?:your|my) nails", r"pick(?:ing)? (?:your|my) (?:nose|skin|scabs?)",
    r"pop(?:ping)? (?:your |a |my )?pimples?", r"(?:star(?:e|ing)|look(?:ing)?) (?:at|into) (?:the |an? )?(?:sun|lasers?|eclipse|screens?)",
    r"shower\w*", r"(?:wash|brush|floss)(?:ing)? (?:your|my) (?:hands?|hair|face|teeth|feet)", r"sunscreen", r"tann?(?:ing)?", r"sunbath\w*",
    r"sit(?:ting)? (?:down )?(?:all day|too much|cross-legged)", r"q-?tips?", r"cotton (?:buds?|swabs?)", r"hand sanitizer", r"wet hair",
    r"contact lenses", r"contacts", r"high heels", r"loud music", r"surviv\w+", r"freez(?:e|ing) to death", r"without (?:food|water|sleep|a (?:seat ?belt|helmet))")


def _verdict(text):
    """True = her own body, False = surely something else, None = the text doesn't say."""
    if FIGURATIVE.search(text):
        return False
    if HARMS_YOU.search(text):
        return True
    if NOT_HERS.search(text):
        return False
    if DIRTY.search(text) or GERMS.search(text):
        return True
    if OTHERS.search(text):
        return False
    if ILL.search(text):
        return True
    if PHONE.search(text) and not re.search(r"(?i)\bstar(?:e|ing) at\b", text):
        return False
    does = DOES.search(text)
    if does and (ASKS.search(WEAK.sub(" ", text)) or ASKS.search(text) and len(text[does.end():].split()) <= 3):
        return True
    return None


def to_her(title, idea="", source=""):
    """Is this video's topic a danger to her own body? The first of title, idea ("topic - angle") and source title that says."""
    for text in (title, idea, source):
        said = _verdict(re.sub(r"\s+", " ", str(text or "")))
        if said is not None:
            return said
    return False
