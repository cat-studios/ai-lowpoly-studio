"""
What the character says over a gameplay video (docs/superpowers/specs/2026-12-26-gameplay-tab-design.md, "Her comments").

    watch     the finished cut, looked at again: what the viewer sees, about every 4 seconds
    write     a line about every 4 seconds from that: three drafts, a judge, then every line is checked by itself
    gestures  what she does with her hands for each line's feeling

A line that isn't sure to be true, or that could hold a name, is replaced by another draft's for that moment, else by one of REACTIONS:
those are true over any game. What was seen, the
hint and the lines go only to this PC's AI (gameplay._ask); they are never printed and never in the trace.
"""
import math
import random
import re
import unicodedata

import actors
import awake
import gameplay as G
import ideas
import llm
import llm_writer

EVERY = 4                   # seconds from one line to the next, about (it was 6: the user wants her to talk more)
LOOK_EVERY = 4              # the same for the looks at the finished cut
PICS = 4                    # stills in one look
APART = 3                   # lines are at least this many seconds apart
NEAR = 5                    # looks that end longer before the end of the video than this: the rest of it wasn't seen
BIG = ("won", "died", "hurt", "reward")
LAST = 3                    # her last line starts at least this many seconds before the end
MOST_WORDS = 12
DRAFTS = 3
WATCH_MOST = 300            # after this long the looks not made yet are left out
WRITE_MOST = 300            # the same for the drafts
CHECK_MOST = 180            # the same for the checks: what wasn't checked becomes a reaction

# feeling -> what she can do with it: standing on the spot, seen from the thighs up, hands off her eyes and mouth
FEELINGS = {
    "neutral": ("think", "nod", "shrug", "hands_on_hips"),
    "happy": ("clap", "fist_pump", "giddy", "jazz_hands", "laugh"),
    "surprised": ("surprised", "hold_up", "point_self", "scratch_head"),
    "angry": ("angry", "impatient", "shake_head", "hands_on_hips"),
    "sad": ("sad", "sigh", "neck_rub", "shake_head"),
    "smug": ("hands_on_hips", "rub_hands", "shrug", "gossip_lean"),
    "scared": ("scared", "shiver", "hold_up"),
    "wink": ("gossip_lean", "rub_hands", "hands_on_hips"),
    "blush": ("shy", "finger_poke", "neck_rub", "hand_on_heart"),
    "eyeroll": ("huff", "impatient", "sigh", "shrug"),
}

# mode -> line: feeling. True over any picture of any game, a menu or a quiet walk too: they never say that something happened
REACTIONS = {
    "player": {
        "okay. okay okay okay.": "neutral",
        "Nobody look at me right now.": "blush",
        "I have a plan. It's a bad one.": "smug",
        "This is fine. I'm fine.": "scared",
        "My hands have their own opinions.": "neutral",
        "I'm a professional. At something.": "smug",
        "My brain just left the room.": "surprised",
        "Hmm. I don't trust it.": "neutral",
        "I blame the chair.": "angry",
        "Give me a second. I'm thinking.": "neutral",
        "I thought about it. Didn't help.": "sad",
        "Wow. Okay. Rude.": "angry",
        "I'd like to speak to the manager.": "angry",
        "My mom thinks I'm good at this.": "blush",
        "I'm sweating and I can't explain why.": "scared",
        "Confidence? High. Skill? We'll see.": "smug",
        "Ha. Love that for me.": "happy",
        "I should've eaten first.": "sad",
        "Write that down. Actually, don't.": "wink",
        "What the hell am I doing?": "surprised",
        "I've got a weird feeling about this.": "scared",
        "Everything I do is on purpose. Legally.": "wink",
        "One day they'll study me.": "smug",
        "Nope. Not saying a word.": "eyeroll",
        "Shh. I'm being mysterious.": "wink",
        "I could stop any time. I won't.": "happy",
    },
    "teasing": {
        "okay. okay okay okay.": "neutral",
        "Oh, so that's the plan.": "smug",
        "I'm not judging. I'm just watching loudly.": "wink",
        "You sure about that?": "eyeroll",
        "Interesting choice. I'd never.": "smug",
        "Is this the strategy? Blink twice.": "surprised",
        "I believe in you. A little.": "happy",
        "Take your time. I've got snacks.": "neutral",
        "Well. That's a decision.": "eyeroll",
        "I'd clap, but my hands are tired.": "smug",
        "You play like nobody's watching. I am.": "wink",
        "Hmm. Bold.": "neutral",
        "Somewhere a tutorial is crying.": "sad",
        "Should I be worried? I'm worried.": "scared",
        "You've got this. Statistically, somebody does.": "wink",
        "Don't look at me. You've got the controls.": "surprised",
        "I've seen worse. Can't remember when.": "smug",
        "Is that your final answer?": "neutral",
        "I'm taking notes. What not to do.": "wink",
        "Wow. You're really going with that.": "surprised",
        "My heart can't take your style.": "scared",
        "Damn. Okay. Do your thing.": "happy",
        "I'd help, but this is funnier.": "happy",
        "So this is what freestyle looks like.": "eyeroll",
        "Ten out of ten for confidence.": "happy",
        "I'm proud. Confused, but proud.": "blush",
    },
}

WORN = re.compile(r"(?i)\b(seriously|come on|(are you|you('ve| have) got to be|you gotta be) kidding|what could (possibly )?go wrong|"
                  r"skill issue|that escalated|let's (do this|gooo*)|here we go again|epic fail|plot twist|hold my beer)\b")

# words that may have a capital letter. No list can hold them all: one that isn't here costs a line, a name that is here could slip
# through, so words that are also names (will, mark, river, sky...) stay out
ORDINARY = (llm_writer.ORDINARY - {"lavender", "will", "may", "don", "guy", "long"}) | set("""i he she we us as
well wed shell itll itd thatll therell aint gimme lemme dunno sorta cause listen hi yo sir maam lady ladies gentlemen rumor rumour mine has
had up peak absolute pure solid careful hang mind precisely currently partly nearly hardly surely sweet neat alright false odd hilarious
tall fresh hot cold warm wet dry red blue green yellow black white pink purple orange brown grey gray mental emotional spiritual
maximum minimum whatever whichever within beyond straight forward backwards upwards
ha haha hah heh hm hmm hmmm mm mmm mhm huh oh ooh oof ow ouch aw aww ah aah argh ugh eh ew eww yikes yay yep yup nah nuh uh um shh psst phew
whew whoops oops boo bah meh wowza geez gosh dang damn dammit shit shitty fuck fucking hell crap bullshit ass bro dude mate boss
walk walks walking walked run runs running ran jump jumps jumping jumped fall falls falling fell climb climbing hide hiding hid sneak
sneaking fight fights fighting fought shoot shooting shot hit hits hitting die dies dying died dead death alive kill kills killed killing
lose loses losing lost respawn respawning survive survived surviving explode explodes exploded explosion attack attacks attacking dodge
dodging aim aiming miss missed missing block blocked break breaks broke broken build building built dig digging open opens opened opening
close closes closed closing lock locks locked unlock unlocked enter entering press pressing push pushed pull pulled drop dropped throw
threw throwing grab grabbed pick picked collect collecting carry drive drives driving drove ride riding crash crashed park parked fly
flying swim swimming sink land landed move moves moving moved stand standing stood sit sitting sat sleep sleeping slept eat eating ate
drink drinking cook cooking plant planting planted harvest water watering farm farming fish fishing buy buying bought sell selling sold
spend pay paid steal stealing stole trust trusted blame blaming blink breathe breathing scream screaming cry crying laugh laughing smile
pretend pretending practice practicing train training plan plans planned planning count counting read reading write writing wrote
wish swear promise bring brought send sent hand hands foot feet leg legs arm arms eye eyes face finger fingers thumb thumbs mouth
heart brain back butt knee knees hair door doors wall walls floor roof window house shop store street road bridge tree trees grass rock
rocks sun moon night day dark darkness light lights fire ice wind sea ocean beach mountain cave village
town city castle tower room stairs ladder chest box key keys map maps menu menus button buttons screen mouse keyboard controller chair
desk headset lag internet wifi tutorial level levels quest quests mission missions boss bosses enemy enemies monster monsters zombie
zombies ghost ghosts skeleton dragon spider spiders cow cows chicken chickens pig pigs sheep horse horses dog dogs bird birds duck ducks
sword swords gun guns bow arrow arrows shield armor armour helmet weapon weapons ammo bullet bullets bomb bombs grenade gold coin coins
money loot treasure reward rewards prize trophy medal potion potions health mana stamina score points victory defeat round rounds race
lap finish checkpoint timer inventory gear car cars truck bus boat ship plane train bike wheel wheels goal ball team teammate teammates
opponent player players hero villain legend pro noob expert professional amateur coach nobody somebody anybody customer customers service
snack snacks food pizza coffee tea bread cake dinner lunch breakfast nap bed bills rent taxes insurance therapy therapist lawyer doctor
bold brave smart clever dumb stupid genius brilliant excellent fantastic awesome lovely beautiful gorgeous pretty ugly nasty gross
disgusting awful terrible horrible tragic classic iconic legendary epic smooth clean messy sloppy shaky lucky unlucky luck cursed haunted
blessed calm peaceful quiet loud silent boring bored tired hungry thirsty sleepy scary scared spooky creepy suspicious sus rude polite
kind mean evil innocent guilty proud ashamed embarrassing embarrassed awkward confused confusing nervous worried relaxed stressed
furious angry mad jealous serious ridiculous unbelievable impressive interesting important useful useless helpful expensive cheap free
poor empty safe dangerous deadly fair unfair legal illegal legally technically statistically scientifically emotionally physically
mentally spiritually financially personally professionally clearly naturally carefully slowly gently politely casually respectfully
unfortunately fortunately luckily sadly happily somehow sometimes usually rarely normally eventually immediately meanwhile otherwise
therefore hence thus unless whether despite except besides behold note notes tip warning breaking news update step rule rules lesson
question questions answer answers excuse excuses reason reasons problem problems solution mistake mistakes accident disaster chaos drama
romance comedy tragedy science physics gravity math skill skills talent style fashion strategy tactics technique choice choices
decision decisions effort confidence courage respect dignity pride shame trust patience silence violence peace war revenge justice freedom
love hate fear pain sorry excuse pardon hello bye goodbye goodnight congrats congratulations cheers bravo thank thanks please
apparently allegedly supposedly hypothetically imagine speaking according dear attention objection denied approved rejected accepted
zero one two three four five six seven eight nine ten hundred thousand million half double triple second seconds third hour hours week
weeks month months year years yesterday morning afternoon evening midnight weekend monday tuesday wednesday thursday friday saturday
sunday english gg afk npc npcs hp xp tv pc fps ok omg wtf lol lmao rip ez brb vip diy
elegant stunning majestic magnificent tragic tactical strategic fancy shiny cozy cosy adorable magical textbook priceless perfection
masterpiece nemesis panic retreat potato tomato gnome fence stair pigeon feeling vibe crop gravel mud dirt mystery suspicion betrayal
performance behaviour behavior energy commitment ambition precision improvisation cinema nailed noted cursed doomed busted dibs yoink
holy son bitch bastard asshole bloody piss pissed screw screwed suck sucks goddamn jeez balls naked headshot stealth critical reload loading rage
combo sprint parkour sniper sniped lives spawn grind trap traps crouch punch kick smash spin roll slide swing turn touch relatable rich pants
shoes hat soup cheese sandwich ledge switch lever elevator cock mommy daddy""".split())

NAMES = actors.FEMALE_NAMES | actors.MALE_NAMES | set("mohamed mohammed muhammed kimberly beverly emily sterling irving fleming ernest forrest".split())
ENDINGS = re.compile(r"\w{2,}ing|\w{4,}(?:ed|ly|est)|\w{3,}(?:less|ful|ous)")         # Nailed it. Flawless.
ORDINAL = re.compile(r"\d+(?:st|nd|rd|th|d|k|x)")
DOES = r"(?:just |really |totally |finally )?(?:got|killed|shot|beat|stole|took|won)\b"        # what players do: the word before it is one
NUMBER = re.compile(rf"(?i)\b\d+ {DOES}|\b(?:killed|shot|beaten) by \d")
# (llm.is_hate and is_explicit know slogans and porn, ideas.LOOKS_ORIGIN remarks about origin: these words were in none of them)
SLURS = re.compile(r"(?i)\b(?:retard\w*|fag(?:got\w*|s)?|nigg(?!l)\w*|trann(?:y|ies)|dykes?|kikes?|spics?|gooks?|wetbacks?|cunts?|whores?|sluts?|"
                   r"(?:that's|thats|this is|so|how|pretty) gay|suck(?:s|ing)? (?:my|your|his|a) (?:dick|cock|balls)|cum(?:s|ming)?)\b")

STAGE = re.compile(r"(?i)\*(?:sigh|gasp|giggl|laugh|cough|yawn|wink|shrug|groan|gulp|paus|snort|chuckl|smirk|blush|scream|sniff|whisper|nod|cry|cries|"
                   r"eye ?roll|facepalm)\w*\*")

DATA_NOTE = "A machine wrote down what was seen. Big blocks hide something on purpose: never talk about them."
LOOK = '''You watch a finished video of a video game. You get still pictures of one short stretch, in order. Only say what you can really see. Never write the name of a player or of any person. Big blocks of one colour hide something on purpose: ignore them.
Reply with JSON only: {"screen": "what is on screen, 5-15 words", "changed": "what changes from the first picture to the last, 5-15 words", "result": one of "won", "died", "hurt", "reward", "menu", "playing" or "unclear", "scoreboard": true if a list of player names fills the screen, else false, "exciting": 0 to 10}'''
ROLE = {
    "player": '''The character plays the game herself and talks while she plays: "I" and "my" are about her and her playing. She makes excuses and she brags. She never says "you" about the one who plays, because that is her.''',
    "teasing": '''The character does not play. She sits beside the one who plays, watches the screen and teases: "you" and "your" are about the player and the playing. "I" is only ever her, watching, never the one who plays. She teases the playing, never the person, their looks, their body or their voice.''',
}
JOKE = {
    "player": "one absurd excuse for how she plays",
    "teasing": "one absurd theory about how the player plays",
}
DRAFT = '''You write what one character says out loud over a short video of a game. {role}
Nobody talks in the recording: never write as if the player, or anyone else, said or typed something.
You get what was seen as numbered moments, in order: {n}. Write exactly {n} lines, one for each number, about what is seen there "now". What came "before" is only for you to know.
WHAT IS TRUE
- Only talk about what was seen in that moment or before it, never about what comes later. Never say that someone won, died, got hurt, fell or found something when it wasn't seen.
- Many games are calm, and that is fine: she remarks on what is on screen, or just reacts. Never make it bigger than it is.
- A moment that is unclear or wasn't seen gets a short reaction that claims nothing.
HOW IT SOUNDS
- People talking, not a narrator: contractions, half sentences, a one-word line next to a longer one. React, don't describe.
- Most lines have 1 to 7 words, none has more than {most}.
- Make up {joke} that grows out of these moments. It comes up early, once more on the way, and returns in the last line as the punchline.
- No worn-out phrases, no greeting, no goodbye, no question to the viewers, no brackets, no emojis.
- Never a name of a player or of any person.
- The viewers are adults: swearing where it is funny, dark humour and innuendo are fine. Nothing explicit, no slurs, nothing about any group of people.
Reply with JSON only: {{"lines": [{{"moment": its number, "feeling": one of {feelings}, "line": "what she says"}}]}}'''
JUDGE = '''You get several sets of lines for the same video of a game. Pick the best set. Better = it sounds like someone really talking, it is funnier, it fits what was seen and makes nothing bigger than it was, the lines don't repeat each other, and a running joke comes back in the last line.
Reply with JSON only: {"best": the number of the best set}'''
SPEAKER = {
    "player": 'true if it fits a character who plays the game herself; false if it says "you" about the one who plays',
    "teasing": 'true if it fits a character who only watches somebody else play; false if she talks as if she plays herself, or mocks the player as a person and not the playing',
}
CHECK = '''You check one line that a character says over a video of a game. You get what was seen so far, the moment she speaks in last, then what she said before, then the line.
Reply with JSON only: {{"name": true if a name of a person, a player or a user is in the line, however it is written, or the name of a game you weren't told; else false, "backed": true if what the line says happened or is there was really seen, or if it claims nothing: a sound, a feeling, an opinion, a joke, an absurd excuse or theory, also one she made before, is fine; false if it tells of a win, a death, a thing or an event that wasn't seen, or if you are not sure, "clean": false if it has a slur, something sexually explicit or anything about a group of people; else true (swearing is fine), "speaker": {speaker}}}'''


def _up(t):
    """Hundredths of a second, never earlier than t."""
    return math.ceil(round(t * 100, 4)) / 100


def watch(cut, parts, game, cfg):
    """[{"at": second of the finished video, "begin", "done", "part": index, "seen": gameplay.seen()}], in order: what this PC's picture
    model sees in the cut, so in the cropped and blurred picture the viewer gets. begin = the look's part of the video starts, at = its
    middle, done = its last still is shown: only then has all of it happened. All stills of a look lie inside one part, a part blurred
    all over isn't looked at. What it couldn't look at is missing."""
    todo, start, found = [], 0, []
    for k, p in enumerate(parts):
        length = max(1, round((p["end"] - p["start"]) * G.FPS)) / G.FPS          # as gameplay.cut makes it
        # the last look ends in time for a line about it; where the last part is too short for that, it is looked at whole
        shown = length - LAST if k == len(parts) - 1 and length - LAST >= 2 else length
        looks = 0 if p["whole"] else max(1, round(shown / LOOK_EVERY))
        todo += [(k, start + n * shown / looks, shown / looks) for n in range(looks)]
        start += length
    name = f"The game is {game}." if game else "You aren't told the game: say only what kind of game it is, never a game's name."

    def ask(look):
        k, begin, span = look
        gap = span / PICS
        pics = [pic for n in range(PICS) if (pic := G._still(cut, begin + (n + 0.5) * gap, "[in]scale=432:-2"))]
        if not pics:
            return None
        got = G.seen(G._ask(cfg, cfg.get("vision_model") or cfg["model"], LOOK,
                            f"{name} The pictures are about {gap:.1f} seconds apart. What happens here?", 0.1, pics))
        if got:
            found.append({"at": round(begin + span / 2, 2), "begin": _up(begin), "done": _up(begin + (PICS - 0.5) * gap), "part": k, "seen": got})
        return bool(got)
    G._each(todo, ask, awake.clock() + WATCH_MOST, lambda look: f"what the finished video shows at {look[1]:.0f} s")
    return sorted(found, key=lambda m: m["at"])


def _slots(seen, total):
    """[{"at": second, "look": the look or None, "all": whether all of it has happened by then}], when she speaks and about what, and
    after it the looks nothing is said about. A line comes when its look is done; the first (within 2 s) and a last one that can't wait
    only know what is on screen. A win, a death and the like go first, then the most exciting."""
    n, end = max(1, int(total / EVERY + 0.5)), max(1.0, total - LAST)      # (round(2.5) is 2: ten seconds of silence)
    first = {"at": 1.0, "look": next((m for m in seen if m["begin"] <= 1), None), "all": False}
    if n == 1:
        return [first], [m for m in seen if m["done"] <= 1]
    last = next((m for m in reversed(seen) if m["begin"] <= end), None)
    if last and total - last["done"] > NEAR:
        last = None
    slots = [first, {"at": _up(min(last["done"], end) if last else end), "look": last, "all": bool(last) and last["done"] <= end}]
    left = [m for m in seen if m is not last and m["done"] < end]

    def free(t, gap):
        return all(abs(t - s["at"]) >= gap for s in slots)

    def add(m):
        slots.append({"at": m["done"], "look": m, "all": True})
    for m in sorted((m for m in left if m["seen"]["result"] in BIG), key=lambda m: -m["seen"]["exciting"]):
        if len(slots) < n and free(m["done"], APART):
            add(m)
    stop = slots[1]["at"]
    grid = [1 + (stop - 1) * k / (n - 1) for k in range(1, n - 1)]
    # the widest gaps first: there may not be a line for each
    for t in sorted(grid, key=lambda t: -min(abs(t - s["at"]) for s in slots)):
        if len(slots) >= n:
            break
        near = [m for m in left if abs(m["done"] - t) <= EVERY * 0.75 and free(m["done"], APART)]
        if near:
            add(max(near, key=lambda m: (m["seen"]["exciting"], -abs(m["done"] - t))))
        elif free(t, APART):
            slots.append({"at": round(t, 2), "look": None, "all": False})
    slots.sort(key=lambda s: s["at"])
    told = [s["look"] for s in slots if s["all"]]
    return slots, [m for m in left if not any(m is x for x in told)]


def _told(slots, others):
    """What was seen in the words for the AI: one text for each slot. What nothing is said about is in the text of the next one (on rows
    of their own the AI wrote lines for them too, and every line after that was about the wrong moment)."""
    def text(m, whole):
        s = m["seen"]
        return f"On screen: {s['screen'] or 'unclear'}." + (f" What changes: {s['changed'] or 'unclear'}. Result: {s['result']}." if whole else "")
    rows, since = [], 0
    for k, s in enumerate(slots, 1):
        early = "".join(f"Before: {text(m, True)} " for m in others if since < m["done"] <= s["at"])
        rows.append(f"{k}. (at {s['at']:.0f} s) {early}Now: " + (text(s["look"], s["all"]) if s["look"] else "Not seen."))
        since = s["at"]
    return rows


def _words(text):
    return re.findall(r"[\w']+", str(text or "").replace("’", "'"))


def _plain(text):
    """Those words of what was seen that have no capital letter: a line may start with them."""
    return {llm_writer._fold(w) for w in _words(text) if w == w.lower()}


def _named(line, game, known):
    """Could a name be in it? A word with a capital letter that isn't an ordinary word, not from the game's name and not in `known`; one
    that looks like a user name; another alphabet. (Without any capital letter only the AI's check can tell.)"""
    own, fine = {llm_writer._fold(w) for w in _words(game)}, ORDINARY | known
    if any(c.isalpha() and not unicodedata.name(c, "").startswith("LATIN") for c in line) or NUMBER.search(line):
        return True
    for m in re.finditer(r"[\w']+", line):
        w = m.group().strip("'")
        key = llm_writer._fold(w)
        if not key or key in own or ORDINAL.fullmatch(key):
            continue
        if "_" in w or re.search(r"\d", w) and re.search(r"[^\W\d_]", w):
            return True
        if w == w.lower() or key in fine:
            continue
        # a sentence starts here, and not with somebody who does something
        starts = not re.search(r"[^.!?\s]\s*$", line[:m.start()]) and not re.match(rf"\s+{DOES}", line[m.end():], re.I)
        one = [key[:-1], key[:-2], key[:-3] + "y"] if key.endswith("ies") else [key[:-1], key[:-2]] if key.endswith("es") else [key[:-1]] if key.endswith("s") else []
        if key in NAMES or not (starts and (ENDINGS.fullmatch(key) or any(x in fine for x in one))):
            return True
    return False


def _line(raw, game, known=frozenset()):
    """A line of the AI as it can be spoken, "" = not usable."""
    line = str(raw if isinstance(raw, str) else "").replace("’", "'").replace("‘", "'")
    if STAGE.search(line):
        return ""
    line = re.sub(r"(?<=\w )\*([\w']+'\w+|\w*[^\W_s])\*", r"\1", line)      # a stressed word: "just *so* fast"
    if re.search(r"[\[({<*#@]", line):              # stage directions and the like: "*sighs*"
        return ""
    line = re.sub(r"\b(\d+)\s*/\s*(\d+)\b", r"\1 out of \2", line).replace("…", "... ").replace("/", " ")
    line = re.sub(r"\s*[—–]\s*|\s+-+\s+", ", ", line)
    line = re.sub(r"\s+([.,!?])", r"\1", " ".join(re.sub(r"[^\w\s'.,:;!?%&-]", "", line).split())).strip(" ,-")
    if (not re.search(r"[^\W\d_]", line) or len(line.split()) > MOST_WORDS or WORN.search(line) or llm.is_hate(line) or llm.is_explicit(line)
            or re.fullmatch(r"(?i)no lines?\b.*|(?:none|not seen|unclear)\W*|null\W*|n a\W*", line) or SLURS.search(line) or ideas.LOOKS_ORIGIN.search(line) or _named(line, game, known)):
        return ""
    return line


def _same(line):
    """Two lines with the same letters are one line."""
    return re.sub(r"[\W_]+", "", line.lower())


def _draft(raw, n, game, known):
    """{index of the moment: (line, feeling)} of what can be used in a draft."""
    rows, out = raw.get("lines") if isinstance(raw, dict) else None, {}
    for row in rows if isinstance(rows, list) else ():
        number = re.fullmatch(r"\s*(\d{1,3})(?:\.0)?\s*", str(row.get("moment"))) if isinstance(row, dict) else None
        k = int(number.group(1)) - 1 if number else -1
        line = _line(row.get("line"), game, known) if 0 <= k < n and k not in out else ""
        if line and _same(line) not in (_same(x) for x, _ in out.values()):
            feeling = str(row.get("feeling")).strip().lower()
            out[k] = line, feeling if feeling in FEELINGS else "neutral"
    return out


def _written(told, mode, about, game, hint, cfg):
    """{index: (line, feeling)}: the best draft's lines that passed the check, {} = none."""
    n, known = len(told), _plain(" ".join(told))         # (not the hint: names in it may be in small letters)
    facts = [f"The game is {game}." if game else "Nobody told you the game: never name one.",
             *([f"The maker of the video adds, and it is true: {hint}"] if hint else [])]
    drafts, good = [], {}
    system = DRAFT.format(n=n, role=ROLE[mode], joke=JOKE[mode], most=MOST_WORDS, feelings=", ".join(f'"{f}"' for f in FEELINGS))
    user = "\n".join([*([f"About the character: {about}"] if about else []), *facts, DATA_NOTE, "What was seen:", *told])

    def draft(_):
        got = _draft(G._ask(cfg, cfg["model"], system, user, 0.9, max_tokens=1500), n, game, known)
        if got:
            drafts.append(got)
        return bool(got)
    G._each(range(1, DRAFTS + 1), draft, awake.clock() + WRITE_MOST, lambda k: f"what she says, try {k}")
    if not drafts:
        return {}
    most = max(map(len, drafts))
    drafts = [d for d in drafts if len(d) >= 0.6 * most]
    best = max(drafts, key=len)
    if len(drafts) > 1:
        sets = [f"Set {k}:\n" + "\n".join(f"{m + 1}. {d[m][0]}" for m in sorted(d)) for k, d in enumerate(drafts, 1)]
        try:
            pick = G._ask(cfg, cfg["model"], JUDGE, "\n".join([*facts, "What was seen:", *told, "", *sets]), 0.1).get("best")
            best = {str(k): d for k, d in enumerate(drafts, 1)}.get(str(pick).strip(), best)
        except Exception as exc:
            print(f"  (the AI couldn't pick the best of its tries: {G._failed(exc)})")

    order, refused = [best, *(d for d in drafts if d is not best)], set()

    def check(which):                               # all of the best try first, then the others for the moments still without a line
        d, k = which
        said = order[d][k]
        if k in good or (k, _same(said[0])) in refused or _same(said[0]) in {_same(line) for line, _ in good.values()}:
            return None
        before = [good[x][0] for x in sorted(good) if x < k]
        got = G._ask(cfg, cfg["model"], CHECK.format(speaker=SPEAKER[mode]), "\n".join(
            [*facts, "What was seen so far:", *told[:k + 1], *([f"She said before (her jokes, not facts): {' / '.join(before)}"] if before else []),
             f"The line: {said[0]}"]), 0.1)
        if got.get("name") is False and all(got.get(x) is True for x in ("backed", "clean", "speaker")):       # unsure = no
            good[k] = said
        else:
            refused.add((k, _same(said[0])))
        return isinstance(got.get("backed"), bool)
    G._each([(d, k) for d, lines in enumerate(order) for k in sorted(lines)], check, awake.clock() + CHECK_MOST,
            lambda which: f"whether line {which[1] + 1} is right")
    return good


def write(seen, total, mode, character, game, hint, cfg):
    """([{"at": second of the finished video, "from": ..., "line": ..., "feeling": ...}], "ai" or "reactions" = the AI wrote none of
    them). Before "from" a line would tell what hasn't happened yet. seen = watch(); total = the video's seconds; mode = player /
    teasing; character = her profile (settings.load_character); hint = what the user adds, taken as true."""
    (slots, others), lines = _slots(seen, total), {}
    if seen:
        about = character.get("about") if isinstance(character, dict) else ""
        about, hint = (" ".join(str(x or "").split())[:most] for x, most in ((about, 600), (hint, 300)))
        try:
            lines = _written(_told(slots, others), mode, about, game, hint, cfg)
        except Exception as exc:                    # whatever it answered: she still says something
            print(f"  (her lines couldn't be written: {G._failed(exc)})")
    said = {_same(line) for line, _ in lines.values()}
    spare = [r for r in REACTIONS[mode].items() if _same(r[0]) not in said]
    spare, out = random.sample(spare, len(spare)), []
    known = [s["look"]["done"] for s in slots if s["all"]] + [m["done"] for m in others]
    for k, s in enumerate(slots):
        start = 0.0                                 # a reaction is true at any time
        if k in lines:                              # it may be about all that was told up to here
            start = max([0.0, *([s["look"]["begin"]] if s["look"] else []), *(t for t in known if t <= s["at"])])
        line, feeling = lines.get(k) or spare[k % len(spare)]
        out.append({"at": s["at"], "from": start, "line": line, "feeling": feeling})
    return out, "ai" if lines else "reactions"


def gestures(feelings):
    """An animation for each of these feelings, in turn: the one used least so far, never the same twice in a row."""
    out = []
    for feeling in feelings:
        out.append(min((g for g in FEELINGS[feeling] if g not in out[-1:]), key=out.count))
    return out
