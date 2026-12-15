"""
The drawn pictures that hang on a set's walls (posters, neon signs, windows...): the shape of each panel, the crop that
keeps a picture from being stretched, the look check before one is used, and where a neon sign belongs.
No bpy and nothing heavy at import: Blender (blender_sets.py), setgen.py and comfy.py all use it.
"""
import base64
import re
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


NEON_PLACES = re.compile(r"\b(\w*(?<!work)shop|store|boutique|bar|pub|tavern|\w*club|disco|arcade|game cent(er|re)|"
                         r"diner|caf[eé]|coffee|restaurant|bistro|pizzeria|cinema|movie theat(er|re)|casino|salon|"
                         r"barber|laundromat|laundrette|motel|karaoke|bowling)s?\b", re.I)
NEON_STREETS = re.compile(r"\b(street|alley|downtown)s?\b", re.I)


def neon_fits(place, night=False):
    """Does a neon sign belong there? place: the set's name, idea and theme."""
    place = place.replace("_", " ")
    return bool(NEON_PLACES.search(place)
                or NEON_STREETS.search(place) and (night or re.search(r"\bnight\b", place, re.I)))


def check(pic, slot, prompt, place, ollama):
    """(what's wrong with a drawn picture, what the vision model saw). "" = use it, None = nobody could look at it.
    Blind like make_set.judge_picture: the vision model isn't told what was asked, the text model compares."""
    import llm
    try:
        seen = llm.chat_json(ollama["url"], ollama.get("vision_model") or ollama["model"],
                             "Describe one flat picture from a cartoon game. Reply with JSON only: {\"shows\": \"what "
                             "it shows, 3-12 words\", \"writing\": \"the letters or words in it, copied exactly (empty "
                             "if none)\", \"broken\": true only if the shapes are melted or garbled so you can't tell "
                             "what they are, \"white_box\": true only if the thing sits on a plain empty white "
                             "background or in a white box}", "What is in this picture?", 0.1,
                             images=[base64.b64encode(Path(pic).read_bytes()).decode("ascii")])
        shows = str(seen.get("shows") or "").strip()
        if not shows:
            raise ValueError("it saw nothing")
        words = lambda t: set(re.findall(r"\w+", str(t or "").lower()))      # noqa: E731
        writing = words(seen.get("writing"))
        if writing - words(prompt) - {"none", "no", "text", "empty"}:        # every drawing is asked for without text
            return "it has fake lettering", f"{shows} with the words '{str(seen['writing'])[:40]}'"
        if seen.get("broken") is not False:
            return "its shapes are melted", shows
        if seen.get("white_box") is not False:
            return "it has a plain white box round the thing", shows
        # words, after a sentence of reasoning: asked for true / false, the small model said a map matched "a pizza"
        r = llm.chat_json(ollama["url"], ollama["model"],
                          "You check a picture before it hangs on a wall in a cartoon set. Compare only the main "
                          "subject: style, colours, count and small details never matter. Reply with JSON only, in "
                          'this order: {"compare": "one short sentence: the main thing asked for, the main thing '
                          'seen", "subject": '
                          '"same" or "different", "place": "one short sentence: would such a picture look out of place '
                          'there?", "wall": "fits" (ordinary rooms can have pictures of anything) or "clashes" (the '
                          'wrong era or kind of place), "problem": "what is wrong, in a few words (empty if nothing)"}',
                          f"Asked for: {prompt}\nSeen: {shows}\nIt is a: {slot.replace('_', ' ')}\nPlace: {place}", 0.1)
    except Exception as exc:                 # no vision model / Ollama: an unchecked picture isn't used
        return None, f"nothing: {exc.__class__.__name__}"
    same, fits = r.get("subject") == "same", r.get("wall") == "fits"
    if same and fits:
        return "", shows
    return str(r.get("problem") or ("it doesn't belong there" if same else "it shows something else"))[:120], shows
