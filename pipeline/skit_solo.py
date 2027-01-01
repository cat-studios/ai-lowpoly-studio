"""
Skits: the writer for ONE character. Everything she says is written by hand: PATTERNS hold the order, the first line, the turn and the last line, WORDS
has for every thing what is said about it. The AI only chooses which things suit the user's idea; without an AI, or without an idea, chance does.

    write(idea, name, avoid, find, log) -> a story like skit_writer.write's, mended, plus "pattern" and "things" (a later `avoid` reads them)

Why the AI writes nothing here, measured on 1 January 2027 with gemma3:12b and two judges who didn't know who wrote what: of 21 stories whose blanks it had
filled they would film none, of the 6 filled by hand all. It also finds every line good and every idea fitting when it is asked.

To switch a pattern off, its "state" becomes "off". To add words, add a row: the thing | what is said. Every thing needs a model (the tests look).
"""
import random
import re

import llm
import skit_story as S
from skit_writer import NoStory, _ask, _get

AGAIN = 12                  # so many of the last stories: their things don't come back, and the pattern told longest ago goes first
OFFER = 24                  # things shown to the AI at once, always others


def _rows(text):
    return {row[0]: row[1:] for row in ([x.strip() for x in line.split("|")] for line in text.strip().splitlines())}


WORDS = {
    # bought with good intentions. The guide of a museum says it about the thing, as if that were famous
    "planned": _rows("""
        guitar | Played once. The neighbors still talk about it.
        piano | It knows one song. Half of it.
        bicycle | It has only seen the street in pictures.
        running shoes | They have never been outside. Please don't tell them.
        paint bucket | The wall has been waiting for nine years.
        closed letter | Nobody knows what's inside. We listen to it.
        yoga mat | It's been rolled up since the first breath.
        dumbbell | It has won every time.
        book | Page one is excellent.
        calendar | It's still January in there.
        suitcase | It's packed. Nobody asked where to.
        tent | We camped once. In this room.
        camera | It has taken one picture. It's a thumb.
        watering can | The plant is no longer with us.
        cactus | Nobody has ever watered it. It prefers that.
        telescope | The neighbor watches the same shows as me.
        easel | It came with a painting. I retired at once.
        globe | I've been everywhere. With one finger.
        backpack | There is a sandwich inside. We don't open it.
        sewing machine | One button. It took the whole summer.
        toolbox | Three screws were left over. The chair knows.
        drum | It was meant for stress. It spread the stress.
        trumpet | It made one sound. A dog still answers.
        treadmill | It has a lovely view of the couch.
        hula hoop | It went round once. Then it lay down.
        frying pan | It was for pancakes. We don't discuss the ceiling.
        fishing rod | It caught one hat. My own.
        rolling pin | Bought for bread. Used against one spider.
        diary | Dear diary. That was the whole year.
        microphone | It asked for my best song. I coughed.
        tennis racket | Love means zero here. So it's full of love.
        notebook | Page one says: buy a notebook.
        vase | Somebody will bring flowers. Any day now.
        aquarium | Three fish moved in. I only bought the gravel.
        helmet | Safety first. There was no second.
        binoculars | I only ever saw my own eyelashes.
        sketchbook | Forty pages. One of them has a cloud.
        alarm clock | It's set for six. We laughed.
        briefcase | It's still waiting for its first meeting.
        chess board | White has been thinking since March."""),
    # the thing | what it does, like a job | how it does nothing, like somebody lazy
    "machine": _rows("""
        kettle | screams when the water is ready | never gets past warm
        fridge | keeps secrets. Mostly cheese | only hums
        toaster | throws bread at people | does one side only
        washing machine | dances when it's nearly done | stops to think
        radio | knows everybody's problems | only does static
        alarm clock | is hated for a living | sleeps late
        microwave | counts backwards and then cheers | goes round in circles
        television | brings us the bad news | just stares back
        printer | says no in four colors | is out of blue
        vacuum cleaner | eats what others drop | chokes on one sock
        lamp | works nights | takes breaks
        hairdryer | shouts at wet people | is cold until noon
        telephone | interrupts every dinner | never calls back
        fan | shakes its head at everybody | just moves air around
        coffee machine | runs this family | needs a coffee first
        computer | knows too much about me | is updating
        dishwasher | hides the good spoons | leaves it to soak
        oven | is warm to everybody | is still preheating
        sewing machine | holds us all together | loses the thread
        heater | hisses at the cold | starts in July
        game console | lets me win. Sometimes | is still loading
        laptop | works from the sofa | dies at forty percent
        robot | does what it's told. So far | asks why"""),
    # the thing | Next, I ... | what is wrong now
    "tried": _rows("""
        teapot | drank sleepy tea. Eleven cups | Now I know this hallway by heart.
        book | read a boring book. All of it | Now I have to know who did it.
        telephone | called a friend. At three | Now I have one less friend.
        cake | looked at the cake. Only looked | Now the cake can't keep me awake.
        warm milk | drank warm milk | Now I need cookies.
        puzzle | did a calm little puzzle | Now I'm angry at a piece of sky.
        guitar | played myself a lullaby | Now the whole house is awake.
        newspaper | read the news | Now I can never sleep again.
        television | watched one episode. Nine times | Now I miss people who don't exist.
        candle | lit a candle, to relax | Now I have to watch the candle.
        calendar | looked at tomorrow. Just quickly | Now I know why I can't sleep.
        broom | cleaned the whole kitchen | Now I can't let anybody in.
        wine bottle | had one glass of wine | Now I've written to everybody."""),
    # instead of sheep: one | many
    "counted": _rows("""
        penguin | penguins
        rubber duck | rubber ducks
        pigeon | pigeons
        garden gnome | garden gnomes
        snail | snails
        chicken | chickens
        cactus | cactuses
        toaster | toasters
        fox | foxes
        rabbit | rabbits
        pumpkin | pumpkins
        robot | robots
        ghost | ghosts
        pineapple | pineapples"""),
    "soft": _rows("teddy bear\nplush dinosaur\npillow\nbean bag"),
    # one | many | how one makes it
    "food": _rows("""
        cookie | cookies | baked
        donut | donuts | fried
        muffin | muffins | baked
        cupcake | cupcakes | baked
        croissant | croissants | baked
        burger | burgers | grilled
        pretzel | pretzels | baked
        pancake | pancakes | heated the pan
        sausage | sausages | grilled
        dumpling | dumplings | cooked
        taco | tacos | cooked
        meatball | meatballs | cooked"""),
    "suspect": _rows("spoon\ncactus\nlamp\nmirror\nbroom\ngarden gnome\nmailbox\nsnail\nchair\numbrella\nvase\nteapot\nrubber duck\nportrait\nmouse\ndoor"),
}

BIG = {x.replace("_", " ") for x in """piano bicycle tent treadmill easel telescope drum guitar hula_hoop fishing_rod suitcase aquarium fridge washing_machine dishwasher oven television
    heater vacuum_cleaner""".split()}                    # never on a desk or in her arms: beside her, and big
ALIKE = {"bicycle", "running shoes"}, {"guitar", "telescope"}, {"backpack", "frying pan"}        # the same joke: never both in one story

# A scene: place, light, view, "pose mood act" ("" = nobody there), things, event, line. A thing: "name, size, where", then maybe "alive" and "=WHAT IS WRITTEN
# ON IT" (NAME = who plays). {x} = the thing that was chosen for the blank x, {x:1} = the first of its words.
# small: the blanks whose thing she holds or puts on a desk.
PATTERNS = {
    "museum": {
        "state": "on", "title": "The museum of tomorrow", "fits": "plans, hobbies, good intentions, things one never gets done",
        "blanks": {"one": "planned", "two": "planned", "three": "planned"}, "small": ("two", "three"),
        "scenes": [
            ("hallway", "day", "one_a", "stand soft wave", "sign, normal, beside, =MUSEUM", "open", "Welcome to my museum of tomorrow."),
            ("hallway", "day", "close_a", "stand flat talk", "", "none", "Please don't touch anything. I never did."),
            ("living_room", "day", "one_a", "stand soft point", "{one}, normal, beside", "none", "Room one. The {one}."),
            ("living_room", "day", "thing", "", "{one}, normal, between", "none", "{one:1}"),
            ("bedroom", "day", "one_a", "stand amazed point", "{two}, small, floor", "none", "Room two. The {two}."),
            ("bedroom", "day", "thing", "", "{two}, normal, between, alive", "none", "{two:1}"),
            ("office", "day", "one_a", "counter scared point", "{three}, small, table", "none", "Room three. The {three}."),
            ("office", "day", "close_a", "counter scared talk", "", "none", "{three:1}"),
            ("office", "day", "thing", "", "{three}, normal, table", "shake", ""),
            ("bedroom", "evening", "one_a", "stand flat talk", "sign, normal, beside, =NAME", "none", "And this is our oldest piece."),
            ("bedroom", "evening", "close_a", "stand pleading talk", "", "none", "It was going to get up early."),
            ("bedroom", "night", "one_a", "bed asleep talk", "", "none", ""),
            ("bedroom", "night", "close_a", "bed cuddly talk", "", "none", "We open tomorrow.")]},
    "job": {
        "state": "on", "title": "Everybody has a job", "fits": "work, a home, machines, cleaning up, somebody who doesn't help",
        "blanks": {"one": "machine", "two": "machine", "lazy": "machine"}, "small": ("lazy",),
        "scenes": [
            ("kitchen", "day", "one_a", "counter flat talk", "{one}, small, table, alive", "none", "In my home, everybody has a job."),
            ("kitchen", "day", "thing", "", "{one}, normal, table, alive", "shake", "The {one} {one:1}."),
            ("kitchen", "day", "one_a", "stand soft point", "{two}, normal, beside, alive", "none", "The {two} {two:1}."),
            ("kitchen", "day", "thing", "", "{lazy}, normal, table, alive", "none", "And the {lazy} {lazy:2}."),
            ("kitchen", "day", "close_a", "stand flat talk", "", "none", ""),
            ("office", "day", "one_a", "counter flat talk", "{lazy}, small, table, alive", "none", "So we had a very serious talk."),
            ("hallway", "evening", "thing", "", "{lazy}, small, floor, alive; suitcase, small, beside", "none", ""),
            ("kitchen", "night", "one_a", "counter scared talk", "candle, small, table", "lights_off", "Then one night, the power went out."),
            ("kitchen", "dark", "thing", "", "{two}, normal, beside, alive; {one}, small, floor, alive", "none", "Nobody knew what to do."),
            ("kitchen", "dark", "one_a", "counter amazed talk", "{lazy}, small, table, alive", "none", "Only the {lazy} was calm. It had practice."),
            ("kitchen", "dark", "close_a", "counter cuddly talk", "", "none", "It taught us how to do nothing."),
            ("kitchen", "day", "one_a", "counter happy talk", "{lazy}, small, table, alive; sign, small, beside, =BOSS", "lights_on", ""),
            ("kitchen", "night", "one_a", "stand asleep hold", "{lazy}, small, hands, alive", "none", "The {lazy} does the nights.")]},
    "last": {
        "state": "on", "title": "The last {food}", "fits": "food, cooking, being alone, not wanting to share, being afraid of losing something",
        "blanks": {"food": "food", "suspect": "suspect"}, "small": (),
        "scenes": [
            ("kitchen", "day", "one_a", "counter huffy point", "{food}, small, table", "none", "This is the last {food}. It's mine."),
            ("kitchen", "day", "close_a", "counter flat talk", "", "none", "Nobody else lives here. But still."),
            ("bedroom", "night", "one_a", "bed flat talk", "{food}, small, between", "none", "At night, it sleeps in my bed."),
            ("bedroom", "dark", "close_a", "bed scared talk", "", "none", "I don't sleep. Somebody has to watch it."),
            ("hallway", "day", "thing", "", "{suspect}, normal, beside, alive", "none", "On Tuesday, the {suspect} looked at us."),
            ("space", "night", "one_a", "stand happy hold", "{food}, small, hands", "none", "By Friday, we had moved to another planet."),
            ("space", "night", "one_a", "stand soft talk", "{food}, normal, beside", "none", "No neighbors. No birds. No {suspect}."),
            ("space", "night", "thing", "", "{food}, normal, between", "fly_off", ""),
            ("space", "night", "close_a", "stand shocked talk", "", "none", "Nobody told me that things float here."),
            ("space", "night", "one_a", "stand flat wave", "", "none", "It has its own orbit now. It looks happy."),
            ("kitchen", "evening", "one_a", "counter soft talk", "mixing bowl, small, table", "none", "So I went home and {food:2}."),
            ("kitchen", "evening", "thing", "", "{food}, small, table", "multiply", ""),
            ("kitchen", "evening", "one_a", "stand happy hold", "{food}, small, hands", "none", "These are the first {food:1}. They're yours.")]},
    "sleep": {
        "state": "on", "title": "I can't sleep", "fits": "the night, being tired, worries, waiting, tomorrow, trying to relax",
        "blanks": {"counted": "counted", "tried": "tried", "friend": "soft"}, "small": (),
        "scenes": [
            ("bedroom", "night", "close_a", "bed flat talk", "", "none", "I can't sleep."),
            ("bedroom", "night", "one_a", "bed soft talk", "{counted}, small, between, alive", "none", "I counted {counted:1}. We were out of sheep."),
            ("bedroom", "night", "thing", "", "{counted}, small, floor, alive", "multiply", "One. Two. Nine."),
            ("bedroom", "dark", "close_a", "bed shocked talk", "", "none", "Then they started counting me."),
            ("kitchen", "night", "one_a", "counter flat talk", "{tried}, small, table", "none", "Next, I {tried:1}."),
            ("hallway", "night", "close_a", "stand pleading talk", "", "none", "{tried:2}"),
            ("space", "night", "one_a", "stand soft talk", "suitcase, small, beside", "none", "Then I went where it's really quiet."),
            ("space", "night", "close_a", "stand scared talk", "", "none", "You can hear yourself think there. Terrible."),
            ("bedroom", "night", "one_a", "stand amazed talk", "{friend}, small, floor, alive", "appear", ""),
            ("bedroom", "night", "one_a", "bed soft talk", "{friend}, small, between, alive", "none", "It doesn't count. It doesn't ask questions."),
            ("bedroom", "night", "close_a", "bed cuddly talk", "", "none", "It's just very good at staying."),
            ("bedroom", "dark", "one_a", "bed asleep talk", "", "none", ""),
            ("bedroom", "dark", "thing", "", "{counted}, small, floor, alive", "none", "Now the {counted:1} can't sleep.")]},
}
GAP = re.compile(r"\{(\w+)(?::(\d))?\}")

FITS = """A viewer has an idea for a tiny funny video in which one person talks. You get some kinds of stories with numbers. Which one is closest to the idea? \
Reply with JSON only: {"best": its number}"""

CHOOSE = """A viewer has an idea for a tiny funny video. You get a list of things with numbers. Which of them have to do with the idea, so that one thinks of it at \
once? Choose up to {count}, the closest first. Reply with JSON only: {{"things": [numbers]}}"""


def patterns():
    return {name: p for name, p in PATTERNS.items() if p["state"] == "on"}


def put(text, pattern, things):
    """The text with its blanks filled. things: {blank: the thing chosen for it}."""
    return GAP.sub(lambda m: WORDS[pattern["blanks"][m[1]]][things[m[1]]][int(m[2]) - 1] if m[2] else things[m[1]], text)


def scenes_of(pattern, things, name=""):
    """The scenes of a pattern as skit_story's, filled. name: who plays; one that is too long for a sign is "ME" there."""
    out, sign = [], name.upper() if 0 < len(name) <= S.TEXT else "ME"
    for place, light, view, person, there, event, say in pattern["scenes"]:
        say, found = put(say, pattern, things), []
        for thing, size, at, *more in ([x.strip() for x in t.split(",")] for t in put(there, pattern, things).split(";") if t.strip()):
            if thing in BIG:
                size, at = "big", "beside" if at in ("table", "floor") else at
            found.append({"name": thing, "looks": "", "size": size, "alive": "alive" in more, "at": at,
                          "text": next((sign if m == "=NAME" else m[1:] for m in more if m[0] == "="), "")})
        out.append({"place": place, "light": light, "view": view, "a": dict(zip(("pose", "mood", "act"), person.split())) if person else None, "b": None,
                    "things": found, "event": event, "beyond": "street" if event == "open" else None, "lines": [{"who": "a", "say": say}] if say else []})
    return out


def _asked(*question):
    """The AI's answer, {} when there is none: then chance decides."""
    try:
        return _ask(llm.chat_json, *question, .1, max_tokens=60)
    except NoStory:
        return {}


def fitting(idea):
    """The names of the patterns, the one closest to the idea first. None is so far away that it can't be told."""
    names = random.sample(list(patterns()), len(patterns()))
    if idea and len(names) > 1:
        r = _asked(FITS, f"The idea: {idea}\n" + "\n".join(f"{n}. {PATTERNS[x]['title'].replace('{food}', 'cookie')}: {PATTERNS[x]['fits']}" for n, x in enumerate(names, 1)))
        best = str(r.get("best")).strip()
        names = sorted(names, key=lambda x: str(names.index(x) + 1) != best)
    return names


def chosen(pattern, idea, late, find):
    """{blank: thing}: what has to do with the idea first, then by chance. late: the last stories' things, the newest last; they come back when nothing else is left,
    the oldest first. find: what has no model is never told."""
    out = {}
    for kind in dict.fromkeys(pattern["blanks"].values()):
        keys = sorted((k for k, x in pattern["blanks"].items() if x == kind), key=lambda k: k not in pattern["small"])        # these have less to choose from
        names = [x for x in WORDS[kind] if find(x, "")]
        names = sorted(random.sample(names, len(names)), key=lambda x: max((i for i, things in enumerate(late) if x in things), default=-1))
        fresh = sum(not any(x in things for things in late) for x in names)
        count = min(OFFER, max(fresh, 2 * len(keys)))
        names = names[:count] + [x for x in names[count:] if x not in BIG][:len(keys)]
        if len(names) < len(keys):
            raise NoStory("The studio has too few models for a story for one character.")
        picks = []
        if idea:
            r = _asked(CHOOSE.format(count=len(keys)), f"The idea: {idea}\n" + "\n".join(f"{n}. {x}" for n, x in enumerate(names, 1)))
            numbers = [int(x) for x in map(str, _get(r, "things", list)) if re.fullmatch(r"[0-9]{1,3}", x)]
            picks = [names[n - 1] for n in dict.fromkeys(numbers) if 0 < n <= len(names)][:len(keys)]
        names = picks + [x for x in names if x not in picks]
        for key in keys:
            had = set(out.values())
            out[key] = next((x for x in names if x not in had and not (key in pattern["small"] and x in BIG) and not any(x in a and had & a for a in ALIKE)),
                            next(x for x in names if x not in had))
    return {k: out[k] for k in pattern["blanks"]}


def write(idea, name, avoid, find, log=print):
    """A story for one character. name: whose; avoid: the last ones, the newest last. NoStory with a sentence for the user when every pattern is off."""
    idea = S.clean(idea)[:300]
    late = [x for x in avoid or [] if isinstance(x, dict)][-AGAIN:]
    last = [x.get("pattern") for x in late]
    names = fitting(idea)
    if not names:
        raise NoStory("There is no story for one character right now: all of them are switched off.")
    if not idea:                                            # the one told longest ago
        names.sort(key=lambda n: max((i for i, x in enumerate(last) if x == n), default=-1))
    pattern = PATTERNS[names[0]]
    things = chosen(pattern, idea, [set(map(str, x["things"].values())) if isinstance(x.get("things"), dict) else set() for x in late], find)
    log(f"  [solo] {names[0]}: {', '.join(things.values())}")
    story = S.mend({"title": put(pattern["title"], pattern, things), "scenes": scenes_of(pattern, things, name), "seed": 1}, ["a"], find)[0]
    return {**{k: v for k, v in story.items() if k not in ("characters", "seed")}, "pattern": names[0], "things": things}
