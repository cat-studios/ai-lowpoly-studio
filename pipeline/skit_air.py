"""Skits: what one character alone is heard in, instead of music: the recorded sound of each place. Plain Python, and no picture depends on it."""

# a recording of sfx.py for each place of skit_story, "<place> at night" where night or dark sounds otherwise
BACKGROUNDS = {
    "living_room": "amb_room", "bedroom": "amb_room", "kitchen": "amb_kitchen", "office": "amb_room", "hallway": "amb_room",
    "garden": "amb_trees", "garden at night": "amb_crickets", "street": "amb_street", "space": "amb_space",
    "rain": "amb_rain", "snow": "amb_room",
}


def backgrounds(shots):
    """[[the sound of its place, start, end] of each scene], for skit_sound's "places". Rain and snow go on as long as they do in the picture
    (skit_scene.stays). An open front door changes nothing: one hears the hallway."""
    out, falls, last = [], None, None
    for shot in shots:
        place, event, night = shot["scene"]["place"], shot["scene"]["event"], shot["scene"]["light"] in ("night", "dark")
        falls = event if event in ("rain", "snow") else falls if event == "none" and place == last else None
        last = place
        name = BACKGROUNDS[falls or place] if falls or not night else BACKGROUNDS.get(f"{place} at night") or BACKGROUNDS[place]
        out.append([name, round(shot["start"], 3), round(shot["start"] + shot["dur"], 3)])
    return out
