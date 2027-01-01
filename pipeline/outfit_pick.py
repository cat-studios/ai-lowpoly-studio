"""
Which outfit fits a video, by code and no AI: the words of an outfit ("rain", "cosy") against the video's weather, places,
what is said, and a little the time of year. One plain reason with it, and nothing when in doubt: a place alone is never enough.
For auto-make's skits an everyday outfit when nothing fits (`for_story`).
"""
import datetime
import random
import re

CLEAR = 4                   # what the best outfit needs. Weather that is there = 6, a place = 4, a line that says it = 2 (at most 4)

DOUBT = set("not no never without nor neither if like wish would could imagine almost t dont cant".split())      # (isn't -> isn, t)

# theme: (words of outfits, weather, whole names of places, words in lines, the reason)
THEMES = {
    "rain": ("rain rainy raincoat storm wet umbrella", "rain", "", "rain raining rainy raindrops umbrella puddle puddles thunderstorm downpour", "It rains in this story"),
    "cold": ("winter snow snowy cold ski", "snow", "snowy_village ski_lodge", "snow snowing snowy snowman blizzard freezing icy winter", "It's cold in this story"),
    "hot": ("summer beach hot swim swimming pool sun sunny holiday vacation tropical", "", "beach swimming_pool tropical_island desert", "beach sunscreen sunburn heatwave swimming summer", "This story is in the warm sun"),
    "sleep": ("sleep sleepy pyjama pyjamas pajama pajamas bedtime", "", "bedroom hotel_room", "sleep sleeping asleep bedtime pyjamas pajamas nightmare nap insomnia", "It's bedtime in this story"),
    "party": ("party festive birthday celebration dance disco glitter", "", "party nightclub", "party birthday celebrate celebration", "There is a party in this story"),
    "christmas": ("christmas xmas", "", "santa_workshop", "christmas santa xmas", "It's Christmas in this story"),
    "halloween": ("halloween spooky witch ghost", "", "haunted_house witch_cottage graveyard", "halloween pumpkin witch haunted ghost", "This story is spooky"),
    "sport": ("sport sports gym training running workout", "", "gym football_pitch skate_park bowling_alley", "gym workout training football marathon jogging", "There is sport in this story"),
    "work": ("work office business formal suit smart", "", "office", "boss meeting office coworker interview", "This story is at work"),
    "school": ("school uniform student", "", "classroom school_hallway", "school classroom teacher homework exam", "This story is at school"),
    "cosy": ("cosy cozy comfy lazy", "", "living_room bedroom ski_lodge", "cosy cozy blanket couch sofa cocoa", "They are cosy at home in this story"),
}
SEASON = {12: "cold", 1: "cold", 2: "cold", 6: "hot", 7: "hot", 8: "hot"}


def _words(text):
    return set(re.findall(r"[a-z]+", str(text or "").lower()))


def _place(name):
    """"r_post_office" / "new:post office" -> "post_office" """
    return re.sub(r"\d+$", "", re.sub(r"[^a-z0-9]+", "_", re.sub(r"^(r_|new:)", "", str(name or "").lower()))).strip("_")


def _video(ep):
    """(the lines, [(weather, place) a shot]). A skit's story has scenes instead of shots, and its weather is an event."""
    if scenes := ep.get("scenes"):
        return [ep.get("title") or "", *(x["say"] for s in scenes for x in s["lines"])], [(_words(s["event"]), s["place"]) for s in scenes]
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
                seen.append((_words(re.sub(r"@[^,\]]*", "", inside)), place))
        return said, seen
    lines = {}                                   # a line can be several shots (beats)
    for i, s in enumerate(shots):
        lines.setdefault(s.get("beat_group", f"_{i}"), []).append(str(s.get("line_src") or s.get("line") or ""))
    place, seen = ep.get("set") or "", []
    for s in shots:
        place = s.get("set") or place
        seen.append((_words(s.get("particles")), place))
    return [t for v in lines.values() if (t := " ".join(v).strip())], seen


def themes(ep, today=None, indoor=lambda place: False):
    """{theme: how much of it is in this video}. indoor(place) = no weather is shown there, whatever the shot says."""
    said, seen = _video(ep)
    said, n, got = [w for x in said if not (w := _words(x)) & DOUBT], max(1, len(seen)), {}

    def share(test):
        return sum(1 for x in seen if test(x)) / n
    for name, (_, weather, places, lines, _why) in THEMES.items():
        sky = share(lambda x: weather in x[0] and not indoor(x[1])) if weather else 0
        often = sky * n > 1.5 if ep.get("scenes") else sky >= 0.25      # (a skit in and out of the rain: two scenes of twelve are enough)
        score = (6 if often else 2 if sky else 0) + min(4, 2 * sum(1 for x in said if x & set(lines.split())))
        if score:                                # the place only adds to it, and the time of year only tips the scale
            at = share(lambda x: _place(x[1]) in places.split())
            got[name] = score + (4 if at >= 0.5 else 2 if at else 0) + (SEASON.get((today or datetime.date.today()).month) == name)
    return got


def propose(ep, outfits, worn=None, today=None, indoor=lambda place: False):
    """{"outfit": id, "why": "It rains in this story"} or None. `outfits` = what this character can wear, `worn` = what they wear anyway."""
    there, best = themes(ep, today, indoor), []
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


def for_story(story, outfits, worn, today=None, indoor=lambda place: False, rng=random):
    """What a character wears in a skit nobody picked clothes for: what the story clearly calls for (propose), else one with the word "everyday".
    Of several the one not worn for longest. None = what is usual. worn: what they wore lately, the newest first.
    Nobody looks at this choice, so a word alone isn't enough: "You were asleep!" in the kitchen is no reason for pyjamas."""
    places = [_place(s["place"]) for s in story["scenes"]]

    def called(theme):
        if theme in ("sleep", "work", "sport", "school"):      # half of it has to be there ("a film marathon" on the couch is no sport)
            return 2 * sum(p in THEMES[theme][2].split() for p in places) >= len(places)
        return theme != "cosy"                   # (every other skit has a couch or a blanket in it)
    good = {why for theme, (*_, why) in THEMES.items() if called(theme)}
    fits = [o["id"] for o in outfits if (got := propose(story, outfits, o["id"], today, indoor)) and got["outfit"] == o["id"] and got["why"] in good]
    return max(fits or [o["id"] for o in outfits if "everyday" in (o.get("words") or [])],
               key=lambda o: (worn.index(o) if o in worn else len(worn), rng.random()), default=None)
