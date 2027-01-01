"""
What episodes can use: animations, expressions, cameras, camera moves, sets and their marks.
Shared by the Blender builder (which implements them), the web app (which shows them as
dropdowns) and the auto-director. Plain Python - no Blender imports.
"""

ANIMS = {
    # name: (description, moves the character to a mark?)
    "idle": ("Stand and breathe", False),
    "turn": ("Turn to face a direction (use 'face')", False),
    "walk_to": ("Walk to a mark", True),
    "run_to": ("Run to a mark", True),
    "sneak_to": ("Sneak to a mark", True),
    "jump": ("Jump (times, height)", False),
    "wave": ("Wave", False),
    "surprised": ("Jump back in surprise", False),
    "sad": ("Droop, ears down", False),
    "angry": ("Stomp, fists up", False),
    "think": ("Hand to chin", False),
    "laugh": ("Laugh, hands on belly", False),
    "dance": ("Dance", False),
    "spin": ("Spin around (turns)", False),
    "celebrate": ("Hop with arms up", False),
    "nod": ("Nod yes", False),
    "shake_head": ("Shake head no", False),
    "point": ("Point forward", False),
    "stretch": ("Cat stretch", False),
    "sit": ("Sit down", False),
    "lie_down": ("Lie down on her side (on a bed / sofa in the set with 'on')", False),
    "kneel": ("Kneel, hands together, head bowed", False),
    "kneel_place": ("Kneel and lay something down (flowers at a grave)", False),
    "look_around": ("Look left and right", False),
    "scared": ("Tremble, hands up", False),
    "fall": ("Skydive / fall through the air", False),
    "float": ("Float weightless (space, under water)", False),
    "float_up": ("Lift off the ground and float up (balloons!) - stays up until land", False),
    "land": ("Come back down to the ground", False),
    "blow_kiss": ("Blow a kiss", False),
    "clap": ("Clap hands together", False),
    "bow": ("Bow politely", False),
    "sneeze": ("Sneeze: head back, then snap forward", False),
    "facepalm": ("Hand to the forehead, a sigh", False),
    "shiver": ("Shiver from the cold, arms hugged in", False),
    # couch date (2026-12-04): with the one sitting beside her (alone: a kiss is blown to the camera)
    "kiss": ("Kiss the one beside her", False),
    "poke": ("Poke the one beside her on the cheek", False),
    "cuddle": ("Snuggle up to the one beside her", False),
    "arm_around": ("Put an arm round the one beside her", False),
    "lap_sit": ("Sit on the lap of the one beside her", False),
    # lifelike gestures (2026-12-09)
    "shrug": ("Shrug: palms up, shoulders up - who knows?", False),
    "giggle": ("Giggle behind her hand", False),
    "hands_on_hips": ("Hands on hips, chin up - proud", False),
    "impatient": ("Arms crossed, tapping her foot", False),
    "scratch_head": ("Scratch her head - confused", False),
    "phew": ("Wipe her brow, then a big sigh of relief", False),
    "fist_pump": ("Fist pump - yes!", False),
    "beckon": ("Beckon: come here", False),
    "shy": ("Shy: hands behind her back, swaying", False),
    "rub_hands": ("Rub her hands together - scheming", False),
    # more lifelike gestures (2026-12-10)
    "fan_self": ("Fan her face with her hand - hot, flustered", False),
    "hand_on_heart": ("Hand on her heart - touched, sincere", False),
    "giddy": ("Giddy: fists under her chin, bouncing", False),
    "curtsy": ("A curtsy, holding her skirt out", False),
    "cup_ear": ("Hand cupped to her ear - what? I can't hear you", False),
    "hold_up": ("Whoa, hold on: both palms up", False),
    "heart_hands": ("A big heart with her arms over her head", False),
    "ta_da": ("Ta-da! A hand swept out to the side", False),
    "beg": ("Beg: hands together, please please", False),
    "check_watch": ("Check the time on her wrist", False),
    "wave_big": ("Wave both arms high - over here!", False),
    "overwhelmed": ("Hands on her head - too much", False),
    "look_far": ("Shade her eyes and look into the distance", False),
    "sigh": ("A big sigh, shoulders dropping", False),
    "groove": ("Vibe to the music: head bobbing, swaying", False),
    "neck_rub": ("Rub the back of her neck - awkward", False),
    "jazz_hands": ("Jazz hands!", False),
    "bored": ("Bored: slouched, head lolling", False),
    "air_guitar": ("Air guitar, head banging", False),
    "swoon": ("A dramatic swoon, hand to her forehead", False),
    "salute": ("A salute", False),
    "yawn": ("A big yawn, hand over her mouth", False),
    "peek": ("Lean over to one side to peek round something", False),
    "duck_down": ("Duck! Crouch with her hands over her head", False),
    "dodge": ("Dodge: a quick lean away, hands up", False),
    "kick": ("A kick", False),
    "shoo": ("Shoo, go away: the back of her hand flicks out", False),
    "push": ("Push something heavy, leaning into it", False),
    "reach_up": ("Reach up high for something, on her toes", False),
    "tantrum": ("A tantrum: fists down, stomping her feet", False),
    "nom": ("Nom nom: quick bites of food", False),
    "stir": ("Stir a pot, hand going round and round", False),
    "march": ("March on the spot, knees high", False),
    "knee_slap": ("Bend over laughing and slap her knee", False),
    "boxing": ("Boxing: fists up, quick jabs", False),
    "swim": ("Swim in the air, breaststroke", False),
    "flap": ("Flap her elbows like a chicken", False),
    "zombie": ("A zombie: arms stiff out in front, lurching", False),
    "airplane": ("Play airplane: arms out like wings, banking", False),
    "shake_fist": ("Shake a fist at the sky", False),
    "disco": ("Disco: point up to the sky, then down across", False),
    "robot": ("Do the robot: stiff right angles, jerky", False),
    "yoga_tree": ("Yoga tree pose, hands together, one foot up", False),
    "doze": ("Nod off, then jerk awake", False),
    "air_drums": ("Play the air drums", False),
    "dj": ("DJ: headphone to her ear, scratching a record", False),
    "golf": ("A golf swing", False),
    "hula": ("Hula: hips swaying, arms flowing", False),
    "rock_baby": ("Cradle and rock a baby", False),
    "sob": ("Sob into her hands", False),
    "lasso": ("Twirl a lasso over her head", False),
    "jump_rope": ("Skip with a jump rope", False),
    "wipe": ("Wax on, wax off: wipe big circles", False),
    "rawr": ("Rawr! A monster pose with a stomp", False),
    "kayak": ("Paddle a kayak, side to side", False),
    "climb": ("Climb a ladder, hand over hand", False),
    "surf": ("Surf a wave, arms out", False),
    "tug": ("Tug of war, leaning back", False),
    "brush_teeth": ("Brush her teeth", False),
    "texting": ("Texting on her phone, head down", False),
    "surrender": ("Hands up: I give up", False),
    "side_stretch": ("Stretch side to side, an arm over", False),
    "squat": ("Do squats, arms out in front", False),
    "penguin": ("Waddle like a penguin", False),
    "sweep": ("Sweep with a broom", False),
    "cast_spell": ("Cast a magic spell", False),
    "pat_belly": ("Rub her full tummy", False),
    "jumping_jacks": ("Do jumping jacks", False),
    "dizzy": ("Dizzy, wobbling in circles", False),
    "karate_chop": ("Karate chop: hi-yah!", False),
    "hammer": ("Hammer a nail: bang, bang, bang", False),
    "throw": ("Throw something overhand", False),
    "bow_arrow": ("Draw a bow and shoot an arrow", False),
    "fishing": ("Cast a fishing line and reel it in", False),
    "sprinkler": ("The sprinkler dance", False),
    "drive": ("Drive: hands on the wheel, steering", False),
    "ride_horse": ("Ride a horse: reins in hand, bouncing", False),
    "arm_circles": ("Warm-up arm circles", False),
    "bunny_hop": ("Bunny hop: hands up as ears, hopping", False),
    "high_five": ("High five! Up top", False),
    "huff": ("Hmph: arms folded, nose up, turning away", False),
    "point_self": ("Who, me? A hand on her chest", False),
    "shimmy": ("Shimmy: shoulders shaking", False),
    "lift_weights": ("Lift a barbell over her head", False),
    "shoot_hoop": ("Shoot a basketball", False),
    "air_violin": ("Play an air violin", False),
    "dab": ("The dab", False),
    "headbang": ("Headbang to the music", False),
    "gorilla": ("Beat her chest like a gorilla", False),
    "stinky": ("Something stinks: pinching her nose", False),
    "jog": ("Jog on the spot", False),
    "hula_hoop": ("Hula hoop: hips going round", False),
    "shush": ("Shh, a finger to her lips", False),
    "tightrope": ("Balance on a tightrope", False),
    "ballet": ("A ballet move, up on her toes", False),
    "macarena": ("The macarena", False),
    "dig": ("Dig with a shovel", False),
    "itchy": ("So itchy: scratching her arm", False),
    "air_piano": ("Play an air piano", False),
    "raise_roof": ("Raise the roof", False),
    "superhero": ("Superhero pose, then up, up and away", False),
    "pom_poms": ("Cheerleader with pom-poms", False),
    "tennis": ("A tennis forehand", False),
    "peekaboo": ("Peekaboo: hands over her face, then open", False),
    "finger_poke": ("Poke her fingertips together, so shy", False),
    "belly_laugh": ("Laugh until her stomach hurts", False),
    "loser_l": ("The loser L on her forehead", False),
    "trip": ("Trip and fall flat on her face", False),
    "dust_off": ("Dust off her skirt and shoulder", False),
    "gossip_lean": ("Gossip: lean in, a hand beside her mouth, a side-eye", False),
}
MOVE_ANIMS = {k for k, (_, moves) in ANIMS.items() if moves}

# These bring a hand in front of her face. Measured on her own rig as she talks, with something in her hand and without:
# two hand joints before her face, from the front, in 8 % of the frames or more (2026-12-24)
FACE_HANDS = set("""air_drums air_violin beg blow_kiss boxing brush_teeth climb cup_ear dab dj duck_down facepalm fan_self giddy
giggle gossip_lean itchy jog kiss kneel_place look_far loser_l neck_rub nom peekaboo phew salute scared
scratch_head shush sneeze sob stinky swim swoon think wipe yawn yoga_tree""".split())
BUILTIN_ANIMS = set(ANIMS)       # hand-built in blender_build (+ animlib's built-in data ones, added below)

# other words for the built-in gestures: a script's "[cheering]" or "[do:plead]" gets the built-in one - an animation is
# made on demand only when nothing here fits (the user, 2026-12-10: "prebuilt built in animations take priority")
ANIM_SYNONYMS = {
    "celebrate": "cheer hooray yay woohoo victory rejoice", "giggle": "chuckle snicker titter teehee hehe",
    "laugh": "lol haha cackle guffaw crack_up", "wave": "hello hi hey greet bye goodbye farewell",
    "think": "ponder wonder hmm consider muse contemplate", "sad": "cry sulk mope upset",
    "surprised": "gasp shock startle astonish amaze", "scared": "fear terrify panic cower flinch afraid frighten",
    "angry": "rage fume furious mad", "clap": "applaud applause", "curtsy": "curtsey",
    "shrug": "dunno whatever", "nod": "agree yes", "shake_head": "disagree refuse deny nope",
    "point": "indicate gesture_at", "jump": "hop leap bounce_up", "spin": "twirl pirouette",
    "look_around": "search glance scan peer", "shiver": "cold freeze tremble shudder", "sneeze": "achoo",
    "facepalm": "face_palm smh", "phew": "relief wipe_brow", "fist_pump": "nailed_it", "beckon": "come_here summon",
    "shy": "bashful timid", "rub_hands": "scheme plot", "hands_on_hips": "proud sassy akimbo",
    "impatient": "tap_foot foot_tap cross_arms arms_crossed", "scratch_head": "confuse puzzle baffle",
    "fan_self": "fan overheat", "hand_on_heart": "pledge sincere", "giddy": "excite squee", "cup_ear": "hear eavesdrop",
    "hold_up": "whoa wait halt", "heart_hands": "heart love", "ta_da": "tada voila reveal present", "beg": "plead implore",
    "check_watch": "late", "wave_big": "over_here flail", "overwhelmed": "stress panic_attack",
    "look_far": "scout lookout gaze spot", "sigh": "exhale", "groove": "vibe bop head_bob jam", "neck_rub": "sheepish",
    "jazz_hands": "jazz razzle", "bored": "yawnful meh", "air_guitar": "guitar rock_out shred", "swoon": "faint",
    "salute": "attention", "yawn": "sleepy drowsy", "peek": "lean_out sneak_peek", "duck_down": "duck cover take_cover",
    "dodge": "evade sidestep", "kick": "punt", "shoo": "go_away dismiss brush_off", "push": "shove heave", "reach_up": "reach stretch_up grab_high",
    "tantrum": "throw_a_fit meltdown",
    "nom": "eat eating munch chew bite", "stir": "mix stirring cook", "march": "marching parade", "knee_slap": "rofl crack_up",
    "boxing": "box punch jab fight", "swim": "swimming paddle", "flap": "chicken flapping", "zombie": "undead",
    "airplane": "plane fly flying", "shake_fist": "curse_you",
    "disco": "boogie", "robot": "robotic", "yoga_tree": "yoga meditate balance", "doze": "nod_off drowsing snooze",
    "air_drums": "drum drumming drummer", "dj": "deejay scratch", "golf": "golfing golfer", "hula": "luau",
    "rock_baby": "cradle lullaby", "sob": "weep bawl wail",
    "lasso": "yeehaw cowgirl cowboy rodeo", "jump_rope": "skip skipping", "wipe": "clean polish wax scrub",
    "rawr": "roar monster growl", "kayak": "canoe row rowing", "climb": "climbing ladder", "surf": "surfing surfer",
    "tug": "pull pulling heave_ho", "brush_teeth": "toothbrush", "texting": "text phone scroll scrolling", "surrender": "give_up hands_up", "side_stretch": "warm_up", "squat": "squats workout", "penguin": "waddle", "sweep": "broom sweeping", "cast_spell": "spell magic abracadabra", "pat_belly": "full stuffed", "jumping_jacks": "exercise", "dizzy": "wobble", "karate_chop": "karate chop hiyah", "stinky": "smelly stink", "jog": "jogging running_in_place", "hula_hoop": "hoop hulahoop", "shush": "shh hush", "gossip_lean": "gossip gossiping lean_in spill_the_tea", "tightrope": "balancing", "ballet": "ballerina", "dig": "digging shovel", "itchy": "itch scratching", "air_piano": "piano keyboard_player", "raise_roof": "raise_the_roof", "superhero": "hero superheroine", "pom_poms": "cheerleader pompoms", "tennis": "racket", "high_five": "highfive up_top", "huff": "hmph pout pouting", "point_self": "who_me", "shimmy": "shimmying", "lift_weights": "weightlifting barbell bench_press", "shoot_hoop": "basketball hoops", "air_violin": "violin fiddle", "dab": "dabbing", "headbang": "headbanging", "gorilla": "chest_beat ape", "hammer": "hammering nail", "throw": "toss pitch", "bow_arrow": "archer archery arrow", "fishing": "fish_for reel", "sprinkler": "sprinkler_dance", "drive": "driving steer steering", "ride_horse": "horseback horse_riding", "arm_circles": "warmup", "bunny_hop": "bunny", "peekaboo": "peek_a_boo", "kneel": "pray", "lie_down": "lie sleep nap", "dance": "boogie",
    "finger_poke": "poke_fingers fidget", "belly_laugh": "hysterical burst_out", "loser_l": "loser l_sign",
    "trip": "stumble faceplant face_plant fall_over", "dust_off": "dust dust_herself brush_herself",
    "hug_you": "embrace", "blow_kiss": "kiss_you mwah", "stretch": "limber",
}
_SYN = {w: a for a, ws in ANIM_SYNONYMS.items() for w in ws.split()}


def _stems(w):
    """walking -> walk, waving -> wave, clapping -> clap, cheers -> cheer, startled -> startle."""
    out = [w]
    for end in ("ing", "ed", "es", "s"):
        if w.endswith(end) and len(w) > len(end) + 2:
            b = w[:-len(end)]
            out += [b, b + "e"] + ([b[:-1]] if len(b) > 2 and b[-1] == b[-2] else [])
    return out


def builtin_for(word):
    """The built-in gesture a word means ("cheering" -> celebrate, "plead" -> beg), or None."""
    w = str(word or "").strip().lower().replace(" ", "_").replace("-", "_")
    for c in _stems(w):
        if c in BUILTIN_ANIMS:
            return c
        if c in _SYN and _SYN[c] in BUILTIN_ANIMS:
            return _SYN[c]
    return None


def prefer_builtin(name):
    """An animation name with built-ins first: a made one a built-in covers ("cheer") becomes that built-in."""
    return name if name in BUILTIN_ANIMS else (builtin_for(name) or name)

# animations made as data (pipeline/animlib.py, assets/anims/*.json) are actions too - in script brackets, the
# Create page and the AI writer's list. The built-in "x_" examples only prove the format (they copy built-ins).
try:
    import animlib as _animlib
    for _n, _a in _animlib.library().items():
        usable = _a.get("checked") is not False or (_a.get("score") or 0) >= 5   # not ones that failed the check
        if _n in _animlib.BUILTIN and not _n.startswith("x_"):
            BUILTIN_ANIMS.add(_n)
        if not _n.startswith("x_") and _n not in ANIMS and usable and _n not in _animlib.NOT_ACTIONS:
            ANIMS[_n] = (_a["description"] or _n.replace("_", " "), False)
except Exception as _exc:          # a broken library never stops the studio
    print(f"[catalog] animations library skipped: {_exc}")

EXPRESSIONS = ["neutral", "happy", "surprised", "angry", "sad", "smug", "scared", "wink", "blush", "eyeroll"]

CAMERAS = {
    "wide": "Whole scene",
    "medium": "Knees up",
    "closeup": "Head and shoulders",
    "waist": "Waist up - the talking shot",
    "side": "From the side",
    "low": "Low heroic angle",
    "high": "From above",
    "dramatic": "Tight, off-centre",
    "back": "Over the shoulder from behind",
    "lead": "Ahead of her as she walks, looking back at her face",
    "macro": "Close-up on the eyes",
    "tiny": "Tiny figure in a big scene",
    "silhouette": "Low, from behind (a dark shape)",
    "selfie": "Her own phone camera: close, from just below, her arm reaching to the lens",
    "pov": "Through YOUR eyes: close, from below, she looks down at you (POV videos)",
    "fisheye": "Fisheye: right at her face with a wide bulging lens (winks, teasing)",
    "face_off": "Two-shot in profile: the two face each other side-on, close (needs someone with her)",
    "dutch": "Tilted: off to her side with the picture at an angle (drama, chaos)",
    "worm": "Worm's-eye: from the floor right in front of her, looking up",
    "top": "Top-down: close, straight above her, she looks up at you",
}

MOVES = {
    "static": "Camera stays still",
    "glide": "Slowly slide sideways",
    "push_in": "Slowly move closer",
    "pull_out": "Slowly move away",
    "orbit": "Circle around",
    "follow": "Follow the character",
    "shake": "Handheld shake",
}

FACING = ["camera", "left", "right", "away"]
# The finished video's language. Scripts are written in English; at render the spoken lines, captions, title and
# end card are translated (Ollama) and spoken by a voice of that language. Your cloned voice (Chatterbox) only
# speaks English, so other languages use Microsoft Edge voices: "female"/"male" below. To add a language, add an
# entry with its Edge voices (python -m edge_tts --list-voices).
LANGUAGES = {
    "en": {"name": "English", "native": "English"},
    "lt": {"name": "Lithuanian", "native": "Lietuvių", "female": "lt-LT-OnaNeural", "male": "lt-LT-LeonasNeural"},
}
# a shot can change the light from that shot on (blender_build LIGHT_KEYS): [night] in the script, or the Light picker
LIGHTS = {"day": "Day", "sunset": "Sunset", "night": "Night", "dawn": "Dawn", "stage": "Stage (dark, a spotlight on her)",
          "lamp": "Lamp light (a dark room, a warm desk lamp beside her)",
          "rays": "God rays (a dim ruin, sun shafts and floating dust)",
          "backstage": "Backstage (dark red, a warm side spotlight)"}
LIGHT_ALIASES = {"dusk": "sunset", "evening": "sunset", "sunrise": "dawn", "morning": "dawn", "midnight": "night",
                 "noon": "day", "daytime": "day", "nighttime": "night", "spotlight": "stage",
                 "lamplight": "lamp", "desk_lamp": "lamp", "godrays": "rays", "god_rays": "rays", "sunbeams": "rays",
                 "light_shafts": "rays", "sun_rays": "rays"}

# ---- the rest of the cast: other people and things that show up in a scene ("+name verb" in brackets)
# verb: (description, who can do it, seconds it takes, seconds until the "hit", default sound)
CAST_VERBS = {
    "enter":    ("Comes in from the side", "both", 1.4, None, None),
    "exit":     ("Leaves to the side", "both", 1.4, None, None),
    "crash_in": ("Smashes in fast (debris, shake)", "thing", 0.55, 0.55, "boom"),
    "fall":     ("Drops from the sky and lands", "thing", 0.8, 0.8, "stomp"),
    "fly_by":   ("Flies across and away", "thing", 1.6, None, "whoosh"),
    "appear":   ("Pops into existence", "both", 0.4, 0.0, "pop"),
    "vanish":   ("Shrinks away", "both", 0.4, 0.0, "pop"),
    "bounce":   ("Bounces on the spot", "thing", 1.2, None, None),
    "spin":     ("Spins on the spot", "both", 1.2, None, None),
    "shake":    ("Rattles on the spot", "thing", 1.0, None, None),
    "hold":     ("She holds it (balloons, a sign, a cup...)", "thing", 0.1, None, None),
    "grow":     ("Grows bigger (\"its shadow grows\")", "both", 1.2, None, None),
    "rise":     ("Lifts off and floats there (a balloon, a rocket)", "thing", 1.8, None, None),
    "shrink":   ("Shrinks smaller", "both", 1.0, None, None),
    # Party chaos (2026-12-12): anyone or anything thrown tumbling across the room, and things knocked over
    "fling":    ("Thrown tumbling across the room and out", "both", 1.1, None, "whoosh"),
    "tip_over": ("Tips over and stays down", "thing", 0.7, 0.55, "stomp"),
}
FROM_SIDES = ["left", "right", "back", "top"]
PARTICLE_ALIASES = {"water": "droplets", "drops": "droplets", "raindrops": "rain", "bubble": "bubbles",
                    "sparkle": "sparkles", "magic": "sparkles", "glitter": "sparkles", "fire": "embers",
                    "sparks": "embers", "flowers": "petals", "blossom": "petals", "autumn": "leaves",
                    "party": "confetti", "falling": "speed_lines", "speed": "speed_lines", "seeds": "specks",
                    "ash": "dust", "snowflakes": "snow", "love": "hearts", "heart": "hearts", "notes": "music_notes",
                    "music": "music_notes", "coin": "coins", "money": "coins", "candies": "candy", "sweets": "candy",
                    "clouds": "puffs", "cloud": "puffs", "sprinkle": "sprinkles", "pixel": "pixels",
                    "lightning": "bolts", "thunder": "bolts", "bat": "bats", "paw": "paws", "paw_prints": "paws"}
PARTICLE_WORDS = {   # words in a spoken line that switch an effect on (when the shot doesn't choose one)
    "stars": ("star", "stars", "starry", "constellation", "galaxy", "night sky"),
    "beams": ("beam", "beams", "sunbeam", "moonlight", "spotlight", "glowing light"),
    "rain": ("rain", "raining", "rainy", "downpour", "storm"), "snow": ("snow", "snowing", "snowy", "blizzard"),
    "bubbles": ("bubble", "bubbles", "underwater"), "confetti": ("confetti", "party", "birthday"),
    "sparkles": ("sparkle", "sparkles", "sparkly", "magic", "magical", "glitter"),
    "embers": ("fire", "burning", "flames", "lava", "embers"), "petals": ("petals", "blossom", "blossoms"),
    "leaves": ("leaves", "autumn", "fall leaves"), "dust": ("dusty", "sandstorm"),
    "fireflies": ("fireflies", "firefly"), "droplets": ("droplets", "raindrops on"),
    "hearts": ("hearts", "crush", "in love", "love you", "heart eyes"),   # not a bare "heart": "the heart of a volcano" "music_notes": ("music notes", "singing", "song"),
    "coins": ("coins", "coin", "jackpot"), "candy": ("candy", "sweets", "candies"), "puffs": ("clouds", "cloud"),
    "sprinkles": ("sprinkles", "sprinkle"), "pixels": ("pixels", "pixel", "8-bit"),
    "bolts": ("lightning", "thunder"), "bats": ("bats", "bat"), "paws": ("paws", "paw prints"),
}
PARTICLES = {   # effect: description (Blender side: blender_fx.FX)
    "rain": "Rain", "snow": "Snow", "droplets": "Floating water droplets", "bubbles": "Rising bubbles",
    "dust": "Drifting dust", "specks": "Falling specks / seeds", "sparkles": "Sparkles / magic",
    "embers": "Glowing embers", "petals": "Flower petals", "leaves": "Autumn leaves", "confetti": "Confetti",
    "stars": "Twinkling stars", "speed_lines": "Speed lines (falling)", "fireflies": "Fireflies",
    "beams": "Light beams drifting down",
    "hearts": "Love hearts", "music_notes": "Music notes", "coins": "Spinning coins", "candy": "Candy",
    "puffs": "Drifting clouds", "sprinkles": "Sprinkles", "pixels": "Pixel bits", "bolts": "Lightning bolts",
    "bats": "Bats", "paws": "Paw prints",
}
PERSON_WORDS = set("""human humans mom mum mother dad father mama papa grandma granny grandpa sister brother sis bro friend bestie
aunt auntie niece nephew stepmom stepdad godmother godfather relative relatives
boss teacher student customer waiter waitress chef cook barista man woman guy girl boy kid child baby lady gentleman
neighbor neighbour police cop officer doctor nurse alien robot ghost zombie vampire witch wizard king queen prince
princess knight pirate ninja clown stranger tourist dog_owner mailman postman delivery driver cashier manager
coworker roommate twin clone villain hero fan fans crowd person people someone visitor guest""".split())
CAST_COLORS = {
    "red": "#d94a4a", "pink": "#ff8fb8", "orange": "#f0903a", "yellow": "#f2d14e", "gold": "#e0b040",
    "green": "#4caf50", "lime": "#9fe05a", "teal": "#2fb3a3", "blue": "#4a7fd9", "navy": "#2b3a73",
    "purple": "#8a5ad9", "violet": "#9f6bff", "brown": "#7a4a2a", "black": "#26232a", "white": "#f4f2ee",
    "grey": "#8a8f99", "gray": "#8a8f99", "silver": "#c0c4cc", "blonde": "#f2d89a", "blond": "#f2d89a",
    "ginger": "#d0602a", "beige": "#d9c2a0", "tan": "#c9a27a",
}

SETS = {
    "cafe": {
        "name": "Cafe",                      # the original hand-made set (was "Legacy Cafe"; the id stays)
        "description": "Cosy cafe with counter, espresso machine and tables",
        "words": "cafe coffee coffee shop espresso latte barista tea diner restaurant brunch breakfast",
        "marks": {"door": (-5.5, -2.0), "center": (0.0, 0.0), "counter": (2.5, 2.3),
                  "table": (-2.0, 0.8), "front": (0.0, -2.5), "machine": (3.4, 2.4)},
    },
    "park": {
        "name": "Park",                      # the original hand-made set (was "Legacy Park"; the id stays)
        "description": "Sunny park with trees, a path, a bench and a pond",
        "words": "park outside outdoors garden grass tree trees pond bench walk picnic sunny nature",
        "marks": {"left": (-3.5, 0.0), "right": (3.5, 0.0), "center": (0.0, 0.0), "front": (0.0, -2.5),
                  "tree": (-2.6, 3.4), "bench": (2.8, 2.3), "pond": (4.0, 4.0), "far": (0.0, 9.0)},
    },
}


for _k, _v in SETS.items():
    _v.setdefault("name", _k.capitalize())
    _v.setdefault("theme", _k)
    _v["builtin"] = True


def all_sets():
    """Every usable set, all treated the same: the two hand-made ones (cafe, park) plus every recipe
    in sets/*.json. Sets you removed are left out. (id -> {name, description, marks, ...})"""
    import setgen
    gone = setgen.hidden()
    out = {k: dict(v, kind="ready") for k, v in SETS.items() if k not in gone}
    for sid, r in setgen.load_all().items():
        if sid in gone:
            continue
        out[sid] = {"name": r.get("name", sid), "description": r.get("description", ""), "theme": r.get("theme", ""),
                    "marks": r.get("marks", {}), "builtin": False, "light": r.get("light"),
                    "indoor": r.get("indoor"), "kind": set_kind(r), "words": r.get("words", ""),
                    **({"air": r["air"]} if r.get("air") else {}), **({"weak": r["weak"]} if r.get("weak") else {})}
    return out


def set_kind(r):
    """Which tab a set recipe belongs on (Sets page) and how it's matched to a place: ready (the hand-made places,
    ready_sets.py, and the Cafe / Park), map (from a game map, bsp_set.py), pattern (a trippy pattern world,
    opart_set.py) or made (generated by the studio). Ready places and maps are picked first (direct_places.match_set)."""
    if r.get("ready"):
        return "ready"
    if r.get("map"):
        return "map"
    if r.get("theme") == "opart" or r.get("pattern"):
        return "pattern"
    return "made"


# how a new set is made (make_set.create_set style=): the Create popup and Sets page let you pick; a random video
# picks one of base / palette / judged by chance; a series always uses base
SET_STYLES = {
    "base": "🏛 Hand-built base, dressed by the AI (hand-made quality)",
    "palette": "🎨 Free AI layout + one palette, flat colours, dressed walls",
    "judged": "⚖️ Free AI layout, judged against the Cafe / Park",
    "classic": "🎲 Classic free AI layout",
}


def as_dict():
    """JSON-friendly catalog for the web app."""
    import templates
    return {
        "templates": templates.as_list(),     # kinds of video (pacing/content - never the look)
        "set_styles": SET_STYLES,
        "anims": {k: {"description": d, "moves": m} for k, (d, m) in ANIMS.items()},
        "builtin_anims": len(BUILTIN_ANIMS),
        "expressions": EXPRESSIONS,
        "cameras": CAMERAS,
        "moves": MOVES,
        "facing": FACING,
        "lights": LIGHTS,
        "languages": {k: f"{v['native']} ({v['name']})" if v["native"] != v["name"] else v["name"]
                      for k, v in LANGUAGES.items()},
        "cast_verbs": {k: {"description": v[0], "who": v[1]} for k, v in CAST_VERBS.items()},
        "from_sides": FROM_SIDES,
        "particles": PARTICLES,
        "particle_aliases": PARTICLE_ALIASES,
        "sets": {k: {"name": v["name"], "description": v["description"], "marks": list(v["marks"])}
                 for k, v in all_sets().items()},
    }
