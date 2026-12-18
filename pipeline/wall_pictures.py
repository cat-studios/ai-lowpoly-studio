"""
The drawn pictures that hang on a set's walls (posters, neon signs, windows...): the shape of each panel, the crop that
keeps a picture from being stretched, the look check before one is used, and where a neon sign belongs.
No bpy and nothing heavy at import: Blender (blender_sets.py), setgen.py and comfy.py all use it.
"""
import base64
import re
import subprocess
from pathlib import Path

PANELS = {        # slot: (the panel's half width, half height in m), (its picture's pixels, multiples of 64)
    "poster": ((0.45, 0.6), (448, 576)),
    "neon_sign": ((1.0, 0.35), (896, 320)),
    "window": ((1.15, 0.68), (640, 384)),
    "chalkboard": ((1.9, 0.8), (768, 320)),
    "star_window": ((1.1, 0.65), (640, 384)),
}


def crop(picture, panel):
    """The share of a picture's (width, height) that a panel shows, so that nothing is stretched."""
    r = (picture[0] / picture[1]) / (panel[0] / panel[1])
    return min(1.0, 1 / r), min(1.0, r)


def panel_uv(x, z, picture, panel):
    """Where a point of the panel (x, z from -1 to 1) lies on the picture, cropped round its middle."""
    su, sv = crop(picture, panel)
    return 0.5 + x / 2 * su, 0.5 + z / 2 * sv


NEON_PLACES = re.compile(r"\b(\w*(?<!work)shop|store|boutique|bar|pub|tavern|\w*club|disco|arcade|game cent(er|re)|"
                         r"diner|caf[eé]|coffee|restaurant|bistro|pizzeria|cinema|movie theat(er|re)|casino|salon|"
                         r"barber|laundromat|laundrette|motel|karaoke|bowling|bakery|bakeries|bakehouse|patisserie|donut|"
                         r"ice cream|noodle bar|ramen)s?\b", re.I)
NEON_NEVER = re.compile(r"\b(post office|\w*(?<!old )(?<!old-)school|class(es|room)?|vault|medieval|blacksmith|library|"
                        r"hospital|church|museum)s?\b", re.I)               # also when a shop word is there too
NEON_STREETS = re.compile(r"\b(street|alley|downtown)s?\b", re.I)


def neon_fits(place, night=False):
    """Does a neon sign belong there? place: the set's name, idea and theme."""
    place = place.replace("_", " ")
    return not NEON_NEVER.search(place) and bool(
        NEON_PLACES.search(place)
        or NEON_STREETS.search(place) and (night or re.search(r"\bnight\b", place, re.I)))


# what the drawing is asked for besides its subject (never the word "subject": it drew a person for a cafe menu); a neon
# sign drawn on its own came out on a white square
ASKS = {"poster": ", portrait layout, centred, plain coloured space above and below",
        "neon_sign": ", mounted on a dark wall that fills the whole picture from edge to edge",
        "window": ", a view that fills the whole picture", "star_window": ", a view that fills the whole picture"}
CHECK_SECONDS = 120      # a look may take this long: 44-50 s is normal right after a drawing (the model loads again)
# the prompt itself wants more than one
SEVERAL = re.compile(r"\b([2-9]|two|three|four|five|six|several|many|pair|couple|rows?|group|bunch|collection|collage|"
                     r"grid|pattern|set of|doodles|drawings|sketches)\b", re.I)
REPEATED = re.compile(r"\b(identical|repeat\w*|twice|copies|duplicate\w*|collage|grid)\b", re.I)
WORDS = re.compile(r"\b(reading|says?|saying|words?|text|letters?|lettering|written|(?-i:[A-Z]{3,}))\b", re.I)
# what's wrong -> what the second drawing is asked for. Never the flaw itself: the image model has no negative prompt,
# so naming a flaw brings it back. Any other problem (a wrong subject): the subject once more.
TWICE, LETTERS = "it shows the same thing more than once", "it has fake lettering"
MELTED, WHITE_BOX = "its shapes are melted", "it has a plain white box round the thing"
FIXES = {TWICE: "one large thing in the middle, nothing else", LETTERS: "bold, simple, clean shapes",
         MELTED: "clear, solid, easily recognised shapes", WHITE_BOX: "deep, rich colours to every edge"}


def wants_words(slot, prompt):
    """May the picture have writing in it?"""
    return slot == "chalkboard" or bool(WORDS.search(prompt))


def drawing(slot, prompt, problem=""):
    """What the image model is asked for. problem: what was wrong with the first try."""
    once = ", one single picture" + ("" if SEVERAL.search(prompt) else ", shown once")
    again = f", {FIXES.get(problem) or 'a clear picture of ' + prompt}" if problem else ""
    return prompt + once + ASKS.get(slot, "") + again


def white_edge(pic):
    """Is the picture's edge really white? The small vision model also says "white box" for a street scene."""
    n = 16
    px = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(pic), "-vf", f"scale={n}:{n}:flags=area", "-f",
                         "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    edge = [min(px[3 * i:3 * i + 3]) for i in range(n * n) if i % n in (0, n - 1) or i // n in (0, n - 1)]
    return sum(v >= 235 for v in edge) > 0.5 * len(edge)           # the thing itself may touch two sides


def check(pic, slot, prompt, place, ollama):
    """(what's wrong with a drawn picture, what the vision model saw). "" = use it, None = the answer was no use.
    Raises OSError when nobody answers. Blind like make_set.judge_picture: the vision model isn't told what was asked,
    the text model compares."""
    import llm
    try:
        with llm.limit(CHECK_SECONDS):
            seen = llm.chat_json(ollama["url"], ollama.get("vision_model") or ollama["model"],
                                 "Describe one flat picture from a cartoon game. Reply with JSON only: {\"shows\": "
                                 "\"what it shows, 3-12 words\", \"copies\": how many times the same thing or picture "
                                 "is repeated in it (1 = it is there once), \"writing\": \"the letters or words in it, "
                                 "copied exactly (empty if none)\", \"broken\": true only if the shapes are melted or "
                                 "garbled so you can't tell what they are, \"white_box\": true only if the thing sits "
                                 "on a plain empty white background or in a white box}", "What is in this picture?", 0.1,
                                 images=[base64.b64encode(Path(pic).read_bytes()).decode("ascii")])
            shows, copies = str(seen.get("shows") or "").strip(), int(seen.get("copies"))
            if not shows or not isinstance(seen.get("broken"), bool) or not isinstance(seen.get("white_box"), bool):
                raise ValueError("half an answer")
            view = "window" in slot          # a street has many trees
            if not view and not SEVERAL.search(prompt) and (copies > 1 or REPEATED.search(shows)):
                return TWICE, f"{shows} (x{copies})"
            words = lambda t: set(re.findall(r"\w+", str(t or "").lower()))      # noqa: E731
            if slot != "chalkboard" and words(seen.get("writing")) - words(prompt) - {"none", "no", "text", "empty"}:
                return LETTERS, f"{shows} with the words '{str(seen['writing'])[:40]}'"
            if seen["broken"]:
                return MELTED, shows
            if seen["white_box"] and white_edge(pic):
                return WHITE_BOX, shows
            # words, after a sentence of reasoning: asked for true / false, the small model let a map pass for a pizza
            thing = slot.replace("_", " ")
            if view:                         # else "outdoor brightness in an indoor setting"
                thing += " (the view outside, seen through it)"
            r = llm.chat_json(ollama["url"], ollama["model"],
                              "You check a picture before it hangs on a wall in a cartoon set. Compare only the main "
                              "subject: style, colours and small details never matter, and what was seen is always "
                              'itself a drawing. Reply with JSON only, in this order: {"compare": "one short sentence: '
                              'the main thing asked for, the main thing seen", '
                              '"subject": "same" or "different", "place": "one short sentence: would such a picture '
                              'look out of place there?", "wall": "fits"'
                              + (' (any room of today can have posters of anything) or "clashes" (only in a place '
                                 'from before posters, like a castle or a cave)' if slot == "poster" else
                                 ' or "clashes" (the wrong era or kind of place)')
                              + ', "problem": "what is wrong, in a few words (empty if nothing)"}',
                              f"Asked for: {prompt}\nSeen (a drawing of): {shows}\nIt is a: {thing}\nPlace: {place}",
                              0.1)
    except OSError:                          # no vision model / Ollama, or too slow
        raise
    except Exception as exc:                 # an unchecked picture isn't used
        return None, f"nothing: {exc.__class__.__name__}"
    same = r.get("subject") == "same"
    if same and (slot == "neon_sign" or r.get("wall") == "fits"):       # a sign's place: neon_fits, before it's drawn
        return "", shows
    return str(r.get("problem") or ("it doesn't belong there" if same else "it shows something else"))[:120], shows
