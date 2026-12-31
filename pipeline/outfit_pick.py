"""
Which outfit fits a video, by code and no AI: the words of an outfit ("rain", "cosy") against the video's weather, places,
light, what is said, and a little the time of year. One plain reason with it, and nothing when nothing fits clearly.
"""
import datetime
import re

CLEAR = 4                   # what the best outfit needs. Weather that is there = 6, a place = 4, a line that says it = 2 (at most 4)

# theme: (words of outfits, weather, words of places, words in lines, the reason)
THEMES = {
    "rain": ("rain rainy raincoat storm wet umbrella", "rain", "", "rain raining rainy raindrops umbrella puddle puddles thunderstorm downpour", "It rains in this story"),
    "cold": ("winter snow snowy cold ice ski", "snow", "snow snowy ski ice frozen arctic north", "snow snowing snowy snowman blizzard freezing icy winter", "It's cold in this story"),
    "hot": ("summer beach hot swim swimming pool sun sunny holiday vacation tropical", "", "beach swimming island tropical desert poolrooms", "beach sunscreen sunburn heatwave swimming summer", "This story is in the warm sun"),
    "sleep": ("sleep sleepy pyjama pyjamas pajama pajamas night bed bedtime", "", "", "sleep sleeping asleep bedtime pyjamas pajamas nightmare nap insomnia", "It's bedtime in this story"),
    "party": ("party festive birthday celebration dance disco glitter", "confetti", "party nightclub disco", "party birthday celebrate celebration", "There is a party in this story"),
    "christmas": ("christmas xmas", "", "santa christmas", "christmas santa xmas", "It's Christmas in this story"),
    "halloween": ("halloween spooky witch ghost", "", "haunted witch graveyard", "halloween pumpkin witch haunted ghost", "This story is spooky"),
    "sport": ("sport sports gym training running workout", "", "gym football pitch skate bowling", "gym workout training football marathon jogging", "There is sport in this story"),
    "work": ("work office business formal suit smart", "", "office bank courtroom newsroom", "boss meeting office coworker interview", "This story is at work"),
    "school": ("school uniform student", "", "school classroom", "school classroom teacher homework exam", "This story is at school"),
    "cosy": ("cosy cozy home comfy lazy", "", "home living bedroom lodge", "cosy cozy blanket couch sofa cocoa", "They are cosy at home in this story"),
}
SEASON = {12: "cold", 1: "cold", 2: "cold", 6: "hot", 7: "hot", 8: "hot"}


def _words(text):
    return set(re.findall(r"[a-z]+", str(text or "").lower()))


def _video(ep):
    """(the lines, [(weather, place, light) a shot])"""
    shots = [s for s in ep.get("shots") or [] if isinstance(s, dict)]
    if not shots:                                # not directed yet: the script and its brackets
        script = str(ep.get("script") or "")
        said, seen, place = [], [], ep.get("set") or ""
        for line in script.splitlines():
            inside = " ".join(re.findall(r"\[([^\]]*)\]", line))
            if m := re.search(r"@\s*([^,\]]+)", inside):
                place = m[1]
            text = re.sub(r"\[[^\]]*\]", " ", line).strip()
            if text:
                said.append(text)
                seen.append((_words(re.sub(r"@[^,\]]*", "", inside)), place, "night" if "night" in _words(inside) else ""))
        return said, seen
    lines = {}                                   # a line can be several shots (beats)
    for i, s in enumerate(shots):
        lines.setdefault(s.get("beat_group", f"_{i}"), []).append(str(s.get("line_src") or s.get("line") or ""))
    place, seen = ep.get("set") or "", []
    for s in shots:
        place = s.get("set") or place
        seen.append((_words(s.get("particles")), place, s.get("light") or ""))
    return [t for v in lines.values() if (t := " ".join(v).strip())], seen


def themes(ep, today=None):
    """{theme: how much of it is in this video}"""
    said, seen = _video(ep)
    said, n, got = [_words(x) for x in said], max(1, len(seen)), {}

    def share(test):
        return sum(1 for x in seen if test(x)) / n
    night = share(lambda x: x[2] == "night" or "night" in _words(x[1].replace("_", " "))) >= 0.5
    for name, (_, weather, places, lines, _why) in THEMES.items():
        sky = share(lambda x: weather in x[0]) if weather else 0
        at = share(lambda x: _words(x[1].replace("_", " ")) & set(places.split()))
        score = (6 if sky >= 0.25 else 2 if sky else 0) + (4 if at >= 0.5 else 2 if at else 0)
        score += min(4, 2 * sum(1 for x in said if x & set(lines.split())))
        if name == "sleep":                      # a bedroom alone is only a room, at night it's bedtime
            score += 5 if night and share(lambda x: _words(x[1].replace("_", " ")) & {"bedroom", "hotel", "home"}) >= 0.5 else 0
        if score:                                # the time of year only tips the scale
            got[name] = score + (SEASON.get((today or datetime.date.today()).month) == name)
    return got


def propose(ep, outfits, worn=None, today=None):
    """{"outfit": id, "why": "It rains in this story"} or None. `outfits` = what this character can wear, `worn` = what they wear anyway."""
    there, best = themes(ep, today), []
    for o in outfits:
        words = _words(" ".join(o.get("words") or []))
        fits = {t: there[t] for t in there if words & set(THEMES[t][0].split())}
        if fits:
            best.append((sum(fits.values()), max(fits, key=fits.get), o["id"]))
    if not best:
        return None
    top = max(b[0] for b in best)
    first = [b for b in best if b[0] == top]
    if top < CLEAR or len({theme for _, theme, _ in first}) > 1:
        return None                              # too little, or two different things say as much
    _, theme, oid = next((b for b in first if b[2] == worn), min(first, key=lambda b: b[2]))
    return {"outfit": oid, "why": THEMES[theme][4]}
