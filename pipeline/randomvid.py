"""Random videos for the server: the cards the old 🎲 Make a Random Video button used (removed 2026-12-13: auto-make does it),
so an idle batch (web/server.py idle_loop) can make one with no browser open. A random item is an "idea" for
pipeline/batch.py with a "random" part: the place, vibe, guest, time and length the browser flow would pick.
"""
import random

CARDS = {
    "scene": [
        "a cozy cafe", "a haunted library", "a candy factory", "a busy train station", "a tropical beach", "a snowy mountain cabin",
        "a space station", "a giant kitchen", "a neon arcade", "a misty forest", "an underwater city", "a rooftop at night",
        "a school classroom", "a farm with a red barn", "a desert canyon", "a cloud kingdom in the sky", "a toy shop",
        "a museum after closing", "a bakery at dawn", "a pirate ship", "a bubble bath", "a laundromat", "a volcano island",
        "a supermarket", "a park in autumn", "a hospital waiting room", "a castle courtyard", "a tiny dollhouse",
        "a camping site by a lake", "a city street in the rain", "a greenhouse full of plants", "a bowling alley",
        "an old lighthouse", "a submarine", "the moon", "a music studio", "a bedroom at 3 am", "a zoo",
        # trippy pattern worlds (opart_set.wants_pattern makes them, 2026-12-04)
        "a neon tunnel", "a swirling trippy pattern void", "a psychedelic rainbow dreamscape"],
    "topic": [
        "gravity", "dreams", "black holes", "why cats purr", "the deepest ocean", "time travel", "volcanoes", "the human brain",
        "lightning", "dinosaurs", "how plants eat", "the speed of light", "money", "sleep", "ants", "chocolate",
        "the moon landing", "rainbows", "earthquakes", "memory", "yawning", "the internet", "bees", "ice ages", "magnets",
        "hiccups", "the pyramids", "octopuses", "snowflakes", "the sun", "hair", "sneezing", "coffee", "sharks", "clouds",
        "robots", "taste buds", "fireflies", "the north pole", "music"],
    "tone": [
        "funny", "wholesome", "chaotic", "dramatic", "spooky", "cute", "deadpan", "excited", "mysterious", "silly",
        "heartfelt", "sarcastic", "nervous", "proud", "motivational", "grumpy"],
    "guest": [
        "nobody - just her", "a mischievous dog", "her mom", "a lost robot", "a tiny dragon", "a grumpy pigeon", "a talking cactus",
        "a confused tourist", "a ghost", "a delivery driver", "a giant snail", "a pirate", "a scientist", "a sleepy bear",
        "an alien", "a chef", "a cow", "a mail truck", "a rubber duck", "a wizard"],
    "time": [
        "a sunny day", "a golden sunset", "a starry night", "day turning into night", "a rainy evening", "a snowy morning",
        "a foggy dawn", "a stormy night", "night turning into dawn"],
    "length": ["short (about 20 s)", "medium (about 40 s)", "long (about a minute)"],
}
LIGHT = {"day": "day", "sunny": "day", "morning": "day", "sunset": "sunset", "golden": "sunset", "evening": "sunset",
         "night": "night", "starry": "night", "stormy": "night", "dawn": "sunset", "foggy": "sunset", "rainy": "sunset",
         "snowy": "day"}
STYLES = ["base", "palette", "judged"]      # the set style is a random pick of the three, as in the browser
# What a kind is about when no unused idea suits it (videos made without you: weekly.pick). The news is rarely about a sofa.
# Only the title prompt's hint and no topic gave science questions ("How stressed are you? How do stars die?", 2026-12-16).
KIND_TOPICS = {
    # only things the studio has a real model of (7 of 16 finished ones showed nothing: login tokens, immigration... 2027-01-01)
    "how_it_works": ["how a toaster works", "how a washing machine works", "how a microwave works", "how a refrigerator works",
                     "how a bicycle works", "how a hot air balloon works", "how a helicopter works", "how a telescope works",
                     "how a piano works", "how a guitar works", "how a camera works", "how an alarm clock works",
                     "how a vending machine works", "how a sewing machine works", "how a steam train works",
                     "how a submarine works", "how an elevator works", "how a traffic light works",
                     "how a fire extinguisher works", "how a record player works", "how a cuckoo clock works",
                     "how a volcano works", "how a beehive works", "how a battery works", "how an espresso machine works",
                     "how a robot vacuum works", "how a solar panel works", "how a kettle works", "how a hair dryer works",
                     "how a violin works", "how a trumpet works", "how an hourglass works",
                     "how a pinball machine works", "how a popcorn machine works", "how a jukebox works", "how a radio works",
                     "how a light bulb works", "how a magnet works", "how a thermometer works", "how a Ferris wheel works",
                     "how a tractor works", "how a blender works", "how a rice cooker works", "how a sundial works",
                     "how a catapult works", "how a diving helmet works",
                     "how a microscope works", "how a harp works", "how an accordion works",
                     "how a saxophone works", "how a sailboat works", "how a gas pump works",
                     "how a cash machine works", "how a treadmill works", "how a trampoline works", "how a pottery wheel works"],
    "talk_to_you": ["a long tiring day", "not being able to sleep", "Sunday evening dread", "feeling lonely tonight", "a nervous first date",
                    "overthinking everything", "a bad hair day", "being bored at work", "exam stress", "missing someone",
                    "too many unread messages", "feeling behind in life", "a small win today", "social battery empty"],
    "duo_vibe": ["a night out with your bestie", "one more drink", "dancing at 3 am", "texting your ex", "a dare gone wrong",
                 "getting lost together", "matching tattoos", "the pep talk in the bathroom", "late night snacks", "a terrible idea",
                 "stealing each other's clothes", "singing badly in the car", "waiting for the last bus", "secrets between friends"],
    "couch_date": ["sharing one blanket", "choosing a movie for an hour", "the last slice of pizza", "cold feet on the sofa",
                   "who moved first", "falling asleep mid movie", "a fight over the remote", "cuddling in a heatwave", "naming the sofa pillows",
                   "stolen hoodies", "staring without blinking", "a theory about cuddles", "snacks between the cushions", "a rainy evening in"],
    "party": ["pizza", "birthday cake", "fireworks", "champagne", "popcorn", "karaoke", "beer", "pancakes", "Halloween costumes", "confetti",
              "ice cream", "April Fools' Day", "board games", "hot dogs"],
    "walk_talk": ["queuing for coffee", "sleeping with an alarm clock", "wearing socks", "selfies", "office meetings", "ironing shirts",
                  "keeping receipts", "gyms", "high heels", "small talk", "supermarket trolleys", "buying bottled water", "neckties", "umbrellas"],
    "fake_lore": ["the garlic bread", "odd socks", "the office chair", "instant noodles", "the rubber duck", "bubble wrap", "the snooze button",
                  "cheese puffs", "flip flops", "the paper clip", "energy drinks", "the traffic cone", "toast", "the shopping bag full of bags"],
    "gadget_story": ["getting out of bed", "doing the dishes", "a tangled charger cable", "losing your keys", "folding laundry", "cold pizza",
                     "a dripping tap", "opening a jar", "making the bed", "an itchy back", "burnt toast", "missing socks", "a loud neighbour",
                     "wet umbrellas"],
    "talk_show": ["don't laugh", "guess the sound", "finish my sentence", "would you rather", "two truths and a lie", "never have I ever",
                  "rate my terrible snacks", "guess the smell", "the staring contest", "tongue twisters", "the worst excuse wins",
                  "name that animal noise", "yes or no only", "draw it blindfolded"],
    "pov": ["a puppy in a thunderstorm", "the new roommate", "a plant she forgot to water", "the last cookie in the jar", "a tired night guard",
            "a lost tourist", "her alarm clock at 6 am", "a snowman in spring", "the first day at a new job", "a ghost in her flat",
            "a goldfish with opinions", "the passenger who can't sleep", "a stray kitten in the rain", "the pizza delivery at midnight"],
    "cosy_explainer": ["sleeping with your pet", "washing your pillow", "eating before bed", "showering every day", "the kitchen sponge",
                       "leftovers in the fridge", "napping after lunch", "drinking coffee too early", "cleaning your phone", "houseplants in the bedroom",
                       "walking barefoot at home", "changing the bed sheets", "chewing gum", "sharing food with your dog"],
    "desktop": ["too many open tabs", "an update at the worst time", "a full recycle bin", "the forgotten password", "a frozen mouse pointer",
                "low battery", "a messy desktop", "the loading bar stuck at 99%", "wifi gone", "autocorrect", "a pop-up that won't close",
                "storage full", "the file named final final 2", "dark mode at midnight"],
    "this_or_that": ["cats or dogs", "pizza or burgers", "tea or coffee", "sharks or crocodiles", "beach or mountains", "sleep or snacks",
                     "flying or being invisible", "owls or eagles", "pancakes or waffles", "summer or winter", "octopuses or squids",
                     "trains or planes", "early bird or night owl", "chocolate or cheese"],
    "deep_theory": ["deja vu", "living in a simulation", "why we dream", "parallel universes", "the Fermi paradox", "free will",
                    "what time really is", "the Mandela effect", "quantum immortality", "the ship of Theseus", "consciousness",
                    "the edge of the universe", "false memories", "the Boltzmann brain"],
}
NEEDS_CO_STAR = {"conversation", "duo_vibe", "couch_date"}            # kinds a random video can't be: it has no co-star to talk to


def lines_for(length):
    """Lines of script for the length card (the browser flow's numbers)."""
    return (4, 5) if length.startswith("short") else (10, 13) if length.startswith("long") else (6, 8)


def light_for(time_card):
    """The light a time card starts with (the first word that has one)."""
    return next((LIGHT[w] for w in time_card.replace("-", " ").split() if w in LIGHT), "")


def topic_for(kind, used=(), rng=random):
    """A topic of the kind's own (KIND_TOPICS; the topic cards for the kinds that can do any real thing), not one it had
    already (used: newest first). All had: a new one from the AI, else the one used longest ago."""
    mine, used = KIND_TOPICS.get(kind) or CARDS["topic"], list(used)
    new = [t for t in mine if t not in used]
    if new:
        return rng.choice(new)
    try:
        import autopick
        import ideas
        import propgen
        import settings
        import templates
        had = {t.lower() for t in mine + used}
        got = ideas.invent(settings.load_settings()["ollama"], 5, templates.get(kind)["title_hint"], used)
        new = [x["topic"] for x in got if x["topic"].lower() not in had and not autopick.SERIOUS.search(x["topic"])
               and (kind != "how_it_works" or propgen.thing_of(x["topic"]))]
    except Exception:                    # no AI
        pass
    return new[0] if new else max(mine, key=used.index)


def item(rng=random, template_ids=()):
    """One random video, as an idea for batch.py: picks the way the 🎲 card deck does."""
    pick = {k: rng.choice(v) for k, v in CARDS.items()}
    kinds = [t for t in template_ids if t not in NEEDS_CO_STAR]
    kind = rng.choice(kinds) if kinds else "what_if"
    if kind == "how_it_works":
        pick["topic"] = rng.choice(KIND_TOPICS[kind])
    lo, hi = lines_for(pick["length"])
    return {"id": None, "topic": pick["topic"], "angle": "", "trend": "", "titles": [], "template": kind, "starred": False,
            "random": {"scene": pick["scene"], "tone": pick["tone"], "guest": pick["guest"], "time": pick["time"],
                       "length": pick["length"], "lines": [lo, hi], "light": light_for(pick["time"]),
                       "style": rng.choice(STYLES)}}


def extra(r):
    """The 'extra' note the writer gets (the same words as the browser flow)."""
    guest = "" if r["guest"].startswith("nobody") else f"{r['guest']} shows up and plays a part (bring them in with +name). "
    when = (f"Time: {r['time']} - change the light along the way with [sunset], [night] or [dawn]. "
            if "turning into" in r["time"] else f"Time: {r['time']}. ")
    return f"Place: {r['scene']}. {guest}{when}".strip()
