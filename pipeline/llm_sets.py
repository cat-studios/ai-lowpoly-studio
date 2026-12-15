"""The AI's set and scene plans: a set's design (from words or a picture), climate-coherent plans, generated themes,
the cast and scene changes a script needs, the place a title starts in."""
import json

import llm
import catalog


# what each ground looks like: its default colour, and the climates it can belong to
GROUND = {
    "snow": ("#e8f4fc", {"cold"}), "sand": ("#e6c87a", {"hot", "coast"}), "grass": ("#6fb04a", {"temperate", "wet", "cold"}),
    "dirt": ("#8b6b43", {"hot", "temperate", "dry"}), "road": ("#4a4a50", {"temperate", "hot", "cold", "wet"}),
    "stone": ("#8a8a8a", {"cold", "temperate", "hot", "dry"}),
}
CLIMATE_PARTICLES = {"snow": {"cold"}, "dust": {"hot", "dry"}, "leaves": {"temperate", "cold"},
                     "petals": {"temperate"}, "bubbles": {"underwater"}, "stars": {"space"}}


def make_coherent(plan):
    """Make a plan make sense: the ground matches the climate, its colour matches its type, and weather effects
    (snow, dust, leaves...) only appear where they can. Changes are logged in plan['_fixes']."""
    fixes = []
    climate = str(plan.get("climate") or "").lower()
    outside = plan.get("where") == "outside" or (plan.get("where") is None and not plan.get("indoor"))
    floor = str(plan.get("floor") or "")
    if outside and climate and floor in GROUND and climate not in GROUND[floor][1]:
        fallback = next((g for g, (_, ok) in GROUND.items() if climate in ok), "grass")
        fixes.append(f"floor {floor} -> {fallback} (climate {climate})")
        floor = fallback
        plan["floor"] = floor
    if outside and floor in GROUND:
        colours = dict(plan.get("colors") or {})
        colours["floor"] = colours["floor2"] = GROUND[floor][0]
        plan["colors"] = colours
    if not outside:                                  # weather doesn't happen indoors (snow fell in a post office)
        weather = {"snow", "rain", "droplets", "leaves", "petals"}
        gone = [p for p in plan.get("particles") or [] if isinstance(p, str) and p in weather]
        if gone:
            plan["particles"] = [p for p in plan.get("particles") or [] if p not in gone]
            fixes.append(f"removed {', '.join(gone)} (indoors)")
    if climate:
        keep = []
        for p in plan.get("particles") or []:
            if not isinstance(p, str):               # the model sometimes writes an object here: ignore it
                continue
            allowed = CLIMATE_PARTICLES.get(p)
            if allowed is None or climate in allowed:
                keep.append(p)
            else:
                fixes.append(f"removed {p} particles ({climate})")
        plan["particles"] = keep
    plan["_fixes"] = fixes
    return plan


def make_theme(url, model, idea):
    """Write a new theme for a place: the props that belong there, where they go, the ground and colours. It is
    checked against what the layout can build, saved to sets/themes/ and returned (its id is in theme['id'])."""
    import setgen
    import re as _re
    zones = ["wall_back", "wall_left", "corner", "hang_back", "hang_left", "center", "scatter", "grid", "near", "far"]
    outside = not any(w in idea.lower() for w in ("inside", "room", "kitchen", "cafe", "bedroom", "office", "school", "shop", "hall"))
    floors = setgen.FLOORS_OUT if outside else setgen.FLOORS_IN
    system = (
        "You design the theme of a small low-poly 3D place (N64 style) for a short video: which objects belong there and "
        "where they stand. Only things that really belong in that place. Reply with JSON only:\n"
        '{"name": "2-3 word name", "description": "one sentence", "indoor": true or false, "room": "small|medium|large" '
        '(indoor only), "floor": one of ' + ", ".join(floors) + ', '
        '"palette": {"floor": ["#rrggbb", "#rrggbb"], "wall": "#rrggbb", "trim": "#rrggbb", "accent": "#rrggbb", '
        '"fog": "#rrggbb"}, "light": "day|sunset|night", '
        '"props": [{"kind": "...", "count": [min, max], "zone": "..."}], "marks": ["short", "walk to places"]}\n'
        f"kind must be one of: {', '.join(sorted(setgen.PROPS))}.\n"
        f"zone: where it stands - {', '.join(zones)}. Walls for wall things (wall_back, wall_left), hang_* for things on "
        "the wall at window height, corner for plants and lamps, center for tables and rugs, scatter for small things "
        "on the ground, far for big things in the background (trees, hills), near for benches and lamps by the path.\n"
        "Use 5 to 9 kinds, the basics of that place first. Never put a thing where it can't be: no snow in a desert, no "
        "sand in a snowy place, no fridge outdoors."
    )
    user = f"Place: {idea}\nWrite the theme for exactly this place."
    t = llm.chat_json(url, model, system, user, 0.5)
    kinds = [p for p in (t.get("props") or []) if isinstance(p, dict) and str(p.get("kind")) in setgen.PROPS]
    if not kinds:
        raise ValueError("the AI couldn't make a theme from that place - try describing it differently")
    props = []
    for p in kinds[:9]:
        c = p.get("count") or [1, 2]
        try:                                   # [min, max], a single number, or junk from the model
            lo, hi = (int(c[0]), int(c[-1])) if isinstance(c, list) and c else (1, int(c))
        except (TypeError, ValueError):
            lo, hi = 1, 2
        zone = str(p.get("zone") or "scatter")
        props.append([str(p["kind"]), max(1, lo), max(max(1, lo), hi), zone if zone in zones else "scatter"])
    name = str(t.get("name") or idea)[:40]
    tid = _re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")[:30] or "generated_theme"
    tid = f"gen_{tid}"
    indoor = bool(t.get("indoor")) and not outside
    pal = t.get("palette") or {}
    floor = str(t.get("floor") or "")
    if floor not in floors:
        floor = floors[0]
    theme = {"id": tid, "names": ([name], [name]), "indoor": indoor, "room": (t.get("room") or "medium") if indoor else None,
             "description": str(t.get("description") or idea)[:200],
             "palettes": [{"floor": pal.get("floor") or ["#c8b48a", "#a89070"], "wall": pal.get("wall", "#eeeeee"),
                           "trim": pal.get("trim", "#999999"), "accent": pal.get("accent", "#ff8fb8"),
                           "fog": pal.get("fog", "#cfe9ff")}],
             "floor": floor, "props": props,
             "marks": [str(m) for m in (t.get("marks") or ["center"])][:6], "light": t.get("light") or "day",
             "textures": {}, "generated": True, "idea": idea}
    setgen.THEME_DIR.mkdir(parents=True, exist_ok=True)
    (setgen.THEME_DIR / f"{tid}.json").write_text(json.dumps(theme, indent=1), encoding="utf-8")
    setgen.THEMES[tid] = theme
    return theme


def design_set(url, model, idea="", where=None, light=None, temperature=1.0, image=None, feedback=""):
    """Ask the model to invent a set. It may use ready-made props, props the AI made for earlier sets,
    and describe up to a few brand-new props (designed afterwards by propgen)."""
    import propgen
    import setgen
    import sfx as sfxlib
    props_in = sorted(set(setgen.INDOOR_BIG + setgen.INDOOR_SMALL))
    props_out = sorted(set(setgen.OUT_FAR + setgen.OUT_NEAR + ["building"]))
    made = [f"{k} ({(d.get('looks') or k.replace('_', ' '))[:60]})" for k, d in sorted(propgen.library().items())][-60:]
    ambs = [f"{k} ({v['label'].replace('Ambience: ', '')})" for k, v in sfxlib.all_slots().items()
            if v["kind"] == "ambience"]
    system = (
        "You design small low-poly 3D sets (N64 style) for short videos. The jokes come from the script, NOT from "
        "the set: when the user gives an idea, build a believable, ordinary version of exactly that place, the way "
        "most people would picture it. No puns, no giant food, no surreal or whimsical twists, no wordplay on the "
        "idea - unless the idea itself asks for something strange. Example: 'Eastern European kitchen' = a homely "
        "kitchen with a stove, counter, fridge, table and chairs, shelves, pots, maybe a samovar and lace curtains. "
        "Make it unmistakable - a lava pit must have lava and volcanic rocks, not a beach. Only when NO idea is "
        "given, invent one fresh, specific, surprising place. Reply with JSON only, using exactly these keys:\n"
        '{"name": "2-3 word place name", "description": "one sentence", "where": "inside" or "outside" or "air", '
        '"air_kind": "sky" or "space" or "underwater" or "core" (only when where is air), '
        '"climate": "hot" (deserts, tropics, summer) or "cold" (snow, ice, mountains in winter) or "temperate" (ordinary '
        'countryside, towns) or "wet" (swamp, rain, marsh) or "coast" (beach, sea shore) or "dry" (rocky badlands) or '
        '"underwater" or "space" or "indoor", '
        '"room": "small" (inside only: a bathroom, toilet, closet, tiny kitchen, phone booth) or "medium" (a bedroom, a '
        'normal kitchen, a classroom, a shop, an office) or "large" (a living hall, a gym, a big open room; outside: any), '
        '"light": "day" or "sunset" or "night", '
        '"colors": {"floor": "#rrggbb", "floor2": "#rrggbb", "walls": "#rrggbb", "trim": "#rrggbb", '
        '"accent": "#rrggbb", "sky": "#rrggbb"}, '
        '"floor": "planks|checker|checker_small|metal|stone" (inside) or "grass|sand|snow|road|stone|dirt" (outside), '
        '"liquid": {"type": "water|lava|slime|acid|chocolate|honey|...", "shape": "pool|river|sea", "color": "#rrggbb", '
        '"glow": true} or null, '
        '"props": [{"kind": "...", "count": 3}], '
        '"new_props": [{"name": "short_name", "looks": "shape, parts and colours in a few words", '
        '"place": "near|far|scatter|wall|corner"}], '
        '"wall_pictures": [{"kind": "poster|window|chalkboard|neon_sign|star_window", "count": 1, "prompt": "what the picture shows"}], '
        '"particles": [], "extras": [], "ambience": "...", "new_ambience": "" , '
        '"textures": {"floor": "texture idea for the floor", "walls": "wallpaper idea", "sky": "what is on the horizon"}}\n'
        f"Ready-made props INSIDE: {', '.join(props_in)}.\n"
        f"Ready-made props OUTSIDE: {', '.join(props_out)}.\n"
        + (f"Props made for earlier sets - reuse one ONLY if it clearly belongs in this place, most won't: "
           f"{'; '.join(made)}.\n" if made else "")
        + "new_props: up to 4 everyday objects this place really needs that are NOT in the lists above (for a "
        "kitchen: stove, kitchen_cabinet, cooking_pot, samovar; for a garage: car, toolbox). An artist draws each "
        "one from your words, so describe what it really looks like in plain words: material, colour, shape "
        "(e.g. 'old white enamel stove with four black burners'). Solid objects only (no smoke, mist or light). "
        "Also list them in props with a count.\n"
        "liquid: ONLY if the place really has open liquid - a lake, sea, beach, river, swamp, lava pit, swimming "
        "pool. Rooms like kitchens, bedrooms, shops, offices and classrooms have none: use null. "
        "glow=true for lava, slime, magic.\n"
        "where = air when there is no ground to stand on: skydiving or falling through the sky (air_kind sky), "
        "floating in space (space), under the sea (underwater), falling down a hole to the centre of the earth "
        "(core). Standing on the moon or a planet is outside, not air.\n"
        "particles: effects that are always in the air there, usually none - e.g. stars (space, the moon), "
        "snow (snowy places), embers (lava, fire), bubbles (under water), petals (blossom gardens), dust (desert).\n"
        "wall_pictures only exist inside; neon_sign only in a shop, bar, club, cafe, arcade, cinema and the like. "
        "extras (outside only) may include: hills, fence.\n"
        f"ambience: one of {', '.join(ambs)}. If none of them fits, describe a new background sound in "
        "new_ambience (e.g. \"deep rumbling with slow lava bubbles\"), otherwise leave it empty.\n"
        "Use 5 to 9 different prop kinds in total, counts between 1 and 12 (trees can go up to 20). "
        "Always include the obvious basics for the place from the ready-made list first (a kitchen: counter, "
        "fridge, table, chair; a bedroom: bed, desk_pc...) and add new_props on top of them. "
        "Pick colours that fit the mood."
    )
    want = []
    if where in ("inside", "outside", "air"):
        want.append(f"It must be {where}.")
    if light in ("day", "sunset", "night"):
        want.append(f"Time of day: {light}.")
    if image:
        # a picture is the reference: copy the place it shows, closely
        import base64
        from pathlib import Path as _P
        user = ("The picture attached is the reference. Rebuild the place it shows as closely as you can: the same kind "
                "of place, its colours and light, the floor and sky/walls, and the objects you can see (use a ready-made "
                "prop when one fits, otherwise a new_props entry). COUNT what you see and use about that many: a forest "
                "has many trees (up to 20), a row of shops has several shops, one bench is one bench. Use 6 to 12 prop "
                "kinds, not 4. For every props and new_props entry also give \"side\": \"left\", \"centre\" or \"right\" "
                "- where it sits in the picture from the camera's view. Put big things that are nearer the camera in the "
                "'near' place, things far away in 'far', small things on the ground in 'scatter'. "
                + (f"The user also says: {idea}. " if idea else "") + " ".join(want))
        b64 = base64.b64encode(_P(image).read_bytes()).decode("ascii")
        return make_coherent(llm.chat_json(url, model, system, user, 0.3, images=[b64]))
    user = (f"Idea: {idea}\nBuild this place as described - realistic and ordinary. Everything must belong together: "
            "a desert has no snow, a snowy place has no sand, the weather and ground match the place.\n" if idea
            else "Surprise me with an unusual place.\n") + " ".join(want)
    if feedback:                               # make_set's look check: what was wrong with the last try
        user += (f"\nA set built from your last design was looked at and it did NOT look like this place: {feedback}"
                 "\nDesign it again so it clearly reads as this place: the props it needs, nothing that doesn't belong.")
    return make_coherent(llm.chat_json(url, model, system, user, min(temperature, 0.6) if idea else temperature))


def find_cast(url, model, lines, main_name="the main character", place="", temperature=0.4):
    """Read a script and say who/what else shows up and when: {"cast": {...}, "events": [...]}.
    The main character is never part of the cast; things only mentioned in passing are left out."""
    verbs = ", ".join(catalog.CAST_VERBS)
    system = (
        "You are the stage manager for a short animated video. One character, "
        f"{main_name}, speaks every line. Find other people, animals or objects that PHYSICALLY appear or arrive "
        "in the scene (not ones only talked about, remembered or imagined). Reply with JSON only:\n"
        '{"cast": {"short_name": {"type": "person" or "thing", "looks": "a few words: size, shape, colours"}}, '
        '"events": [{"line": 0, "who": "short_name", "do": "verb", "from": "left|right|back|top"}]}\n'
        f"Verbs for things: {verbs}. Verbs for people: enter, exit, appear, vanish, wave, angry, laugh, "
        "surprised, point, dance, scared, sad, jump, nod, shake_head.\n"
        "line is the 0-based line number where it happens. short_name: one lowercase word or two joined with _. "
        "A thing that smashes in uses crash_in, falls from above uses fall, flies past uses fly_by. "
        "Someone arriving uses enter first. If nobody else appears, return empty cast and events. Max 4 cast members."
    )
    user = (f"Place: {place}\n" if place else "") + "Script:\n" + "\n".join(f"{i}: {l}" for i, l in enumerate(lines))
    return llm.chat_json(url, model, system, user, temperature)


def place_for_title(url, model, title, temperature=0.4):
    """Where should a video with this title start? -> {"place": "...", "where": "inside|outside|air"}."""
    system = ("You are the location scout for a short animated explainer video. Given its title, pick the ONE place "
              "where the video should start - the most natural, visual setting for the topic, described plainly "
              "in 2-6 words (e.g. 'What if every ant vanished?' -> 'garden with an ant hill'; 'How heavy is a "
              "cloud?' -> 'grassy hill under big clouds'; 'Why do we dream?' -> 'cozy bedroom at night'). "
              "When the title names a place, the video starts IN that place ('What if cats ran the post office?' "
              "-> 'inside a post office', not the street outside it). "
              'Reply with JSON only: {"place": "...", "where": "inside" or "outside" or "air"}. where = air only '
              "when the place has no ground (sky, space, under the sea).")
    r = llm.chat_json(url, model, system, f"Title: {title}", temperature)
    place = str(r.get("place") or "").strip()[:80]
    where = r.get("where") if r.get("where") in ("inside", "outside", "air") else None
    return {"place": place, "where": where}


def find_scenes(url, model, lines, start_place, sets, policy="reuse", temperature=0.3):
    """Where each line happens + particle effects. sets = {id: {name, description}} the user already has.
    Returns {"scenes": [{"line", "place", "set"}], "particles": [{"line", "effect"}]}."""
    have = "; ".join(f"{k} = {v.get('name') or k}: {str(v.get('description') or '')[:70]}"
                     for k, v in list(sets.items())[:80])
    system = (
        "You are the location manager for a short animated video. Every line is one shot; the video starts in "
        f"'{start_place}'. Find the lines where the story MOVES to a different place (she jumps out of a plane "
        "-> falling through the sky; she lands on the moon -> the moon; she falls into a hole -> falling to the "
        "centre of the earth). List EVERY move, in order - a story can move several times. Only real moves, not "
        "places she just talks about. Reply with JSON only:\n"
        '{"scenes": [{"line": 2, "place": "short description of the new place", "set": "existing set id or new"}], '
        '"cutaways": [{"line": 4, "show": "what the camera shows instead of her, e.g. a plane flying past"}], '
        '"particles": [{"line": 0, "effect": "..."}]}\n'
        + (f"Existing sets you should reuse when one really fits: {have}.\n" if policy == "reuse" and have else
           "Always answer new for set.\n")
        + "cutaways: at most 2, for lines that describe a specific object or creature better shown than told "
        "(\"the plane was already 4000 metres up\" -> a plane flying past). Show exactly the thing that line names - "
        "never a comparison or a joke picture. She keeps talking over it.\n"
        + "particles: ONLY for lines where weather or a visual effect is clearly happening (rain, snow, confetti, "
        "magic sparkles, falling through the air = speed_lines). Most lines have none. effect is one of: "
        + ", ".join(catalog.PARTICLES) + "."
    )
    user = "Script:\n" + "\n".join(f"{i}: {l}" for i, l in enumerate(lines))
    return llm.chat_json(url, model, system, user, temperature)
