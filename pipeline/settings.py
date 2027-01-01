"""
Global settings (config/settings.json) and character profiles (assets/characters/<id>.json).
Everything here can be edited from the web app's Settings and Characters pages.
"""
import contextlib
import copy
import json
import os
import re
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SETTINGS_FILE = ROOT / "config" / "settings.json"
CHAR_DIR = ROOT / "assets" / "characters"

DEFAULTS = {
    "review_v": 1,
    "looks_random": [],                  # look presets a new video picks one of by chance ([] = Settings' own look)                       # settings changes from reviews applied once (load_settings)
    "active_character": "catgirl",
    "language": "en",                     # the finished videos' language (catalog.LANGUAGES); episodes can override
    "render": {"width": 216, "height": 384, "fps": 30,
               "crf": 20},                # x264 quality of the finished mp4: lower = bigger and sharper (18 = ~1.6x size)
    "look": {
        "blur": 1.6,                     # softness after the pixel upscale (0 = razor sharp)
        "fringe": 4,                     # red/blue channel offset in output pixels
        "saturation": 0.78,
        "contrast": 0.9,
        "black": [0.18, 0.17, 0.21],     # output black level per R,G,B (lifted, slightly purple)
        "white": [0.96, 0.94, 0.98],
        "grain": 7,
        "scanlines": True,
        "vignette": True,
        "color_bits": 5,                 # bits per channel before upscale (5 = N64-like 15-bit colour)
        "dither": False,                 # ordered (Bayer) dithering before colour reduction - PS1 style
        "bloom": 0.0,                    # glow around bright areas (0-1)
        "tint": "none",                  # none, warm, cool, purple, sepia, noir, gameboy, sunset
        "sharp_pixels": False,           # True = crisp nearest-neighbour pixels, no blur at all
        "line_flash": False,             # a quick dark flash at the cut where a new line starts (read as a glitch)
        "dof": False,                    # background blur: the camera focuses on her (stronger in close-ups)
        "glide": False,
        "soft_light": True,              # the sun shades her and casts real shadows (2026-12-11, a lit reference Reel)                  # shots that would stand still slowly slide sideways instead
    },
    "captions": {
        "style": "phrase",               # phrase / pixel / boxed / highlight... (run_episode.CAPTION_STYLES)
        "mode": "words",                 # "words" = a few words at a time mid-screen, "line" = whole line
        "group": 2,                      # words shown together in "words" mode (1 = one at a time)
        "cycle": ["#ffffff", "#f0e060", "#ff8fb8", "#8fe6ff"],   # word colours, cycling (empty = one colour)
        "font": "Arial Black",
        "size": 0.06,                    # fraction of frame height
        "position": 0.33,                # distance from the bottom, fraction of frame height
        "uppercase": True,
        "title_size": 0.04,
        "title_seconds": 3.0,
        "title_outline": 1,              # the title's dark outline (low-res pixels) - it sits over pale skies/walls
        "color": "#dcf5fa",
        "shadow_color": "#302040",
        "outline": 0,                    # 0 = drop shadow only; 1-3 = outline thickness (low-res pixels)
        "title_color": "#f0f0f0",
        "title_color2": "#f0e060",       # second line of the title
        "effect": "pop",                 # none, pop (scale in), bounce, fade
        "hud": True,                     # [meter:] [count:] [tag:] [label:] [bubble:] game overlays (overlays.py)
        "stickers": True,                # every sound effect shows its word as a comic sticker ("BOOM!")
        # each kind on its own (Settings -> Look & text, and per video in the editor's Text tab); the corner tag
        # ("BOSS: ME") is off: the user, 2026-11-28 - "it really doesn't fit"
        "hud_kinds": {"meter": True, "count": True, "tag": False, "label": True, "bubble": True, "header": True,
                      "arrow": True, "pov": True, "dialog": True, "card": True, "hp": True, "gauge": True,
                      "pickup": True, "status": True},
        "hook_pop": True,                # the first line's key word pops up big as it's said (the hook)
        "word_sizes": True,              # small words smaller, each line's key word bigger + in the highlight colour
        "clean_punct": True,             # no commas or dashes (em/en dash) in the captions; the voice keeps its pauses
    },
    "branding": {
        "watermark": "",                 # e.g. "@mychannel" - small text in a corner
        "watermark_corner": "bottom-right",
        "end_text": "",                  # e.g. "FOLLOW FOR MORE" - shown at the very end
        "end_seconds": 2.0,
    },
    "voice": {"engine": "edge", "name": "en-US-AnaNeural", "rate": "+8%", "pitch": "+15Hz"},
    "audio": {"lead": 0.15, "tail_pad": 0.25, "pause_v": 2, "music_volume": 0.05, "default_music": "",
              "intro": 0.7,               # seconds of calm before the first line (character idles, title shows)
              "reactions": True,          # her own gasps / giggles / "hmm" before fitting lines (autodirect.reactions)
              # each reaction on its own (Settings -> Sound & voice): off = that sound is never said
              "reaction_sounds": {"gasp": True, "giggle": True, "hmm": True, "yay": True, "aww": True, "nya": True},
              "bleep": False,             # swear words: True = a beep + "f***" in the captions, False = said as written
              "outro": 1.3,               # seconds held after the last line
              "fade": 0.35,               # video + audio fade in/out at the very start and end
              "music_fade": 1.5},         # music fade in/out
    "sfx": {"auto": True,                 # add effects from trigger words / actions when a shot has none set
            "volume": 0.55,
            "ambience": "auto",           # "auto" = from the set's theme, "" = off, or a slot name
            "ambience_volume": 0.35,
            "openverse": True,            # new sounds are real CC0 recordings from Openverse first (openverse.py)
            # structural cues, the same every video (run_episode.cue_events): a hit before the first word, a whoosh
            # into a new place, a riser into the turn, a low boom after the punchline
            "cues": {"hook": True, "place": True, "turn": True, "punch": True},
            "sparkle": "all"},            # one a video: "all" = anywhere, "big" = only on a big word or a picture, or "off"
    "ollama": {"url": "http://127.0.0.1:11434", "model": "gemma3:12b",
               "temperature": 0.85,
               "vision_model": "qwen3.5:4b",         # reads pictures (scene from a picture); must support images
               "critic_model": "",                   # picks between scripts and reads them (crew.py; "" = "model")
               "design_model": "",                   # builds props / explainer models in 3D ("" = "model")
               "design_url": "",                     # another Ollama just for that ("" = "url"; unreachable = "url")
               "big_server": True,                   # off = never use design_url (the address is kept)
               "design_scope": "3d"},                # "3d" = only 3D design goes there; "text" = all the AI's writing
    # which AI runs: local = Ollama on this PC (+ the big server above), cloud = OpenRouter. Both on = the cloud does
    # the jobs ticked below and local takes over when it fails; one on = only that one
    "ai": {"local": True, "cloud": False},
    # OpenRouter (openrouter.ai: online models - Gemini, Claude, GPT... - one key, paid per use from credits).
    # Jobs: text = all the AI's writing, vision = the picture checks, design = 3D props ("" model = the writing one)
    "openrouter": {"key": "", "text": True, "model": "", "vision": True, "vision_model": "",
                   "design": True, "design_model": "",
                   "daily_limit": 2.0},     # dollars a day; reached = local AI until midnight (0 = no limit)
    "server": {"pin": ""},                 # optional PIN for phones on your network (empty = no PIN)
    # her room: souvenirs from the videos, decorations for the time of year, and (bookend "start" / "end" / "both")
    # a short silent shot of her there at the start or the end of every video - the channel's signature
    "home": {"souvenirs": True, "seasons": True, "bookend": ""},
    # her cat (pet.py): only in her room; she picks it up / pats it, it reacts and gets its own shots
    "pet": {"on": True, "name": "Mochi", "pattern": "tabby", "fur": "#e8954a", "patch": "#fff4e6", "eyes": "#6fd26a",
            "collar": "#e0457a", "size": 1.0, "chatty": "normal"},
    # Instagram straight from its API: Stats numbers + the comment-keyword auto-reply (igreply.py)
    "instagram": {"token": "", "user_id": "", "app_id": "", "app_secret": "", "autoreply": False, "reply_every": 3, "public_reply": True,
                  "cta_auto": False, "cta_chance": 30, "cta_gift": "text", "cta_message": "",
                  # the Videos page's 📸 Instagram button (igpost.py): the Post box starts with these
                  "trial_reels": True, "graduation": "SS_PERFORMANCE", "share_to_feed": True, "first_comment": True,
                  "cover": "a",
                  "music_auto": True, "music_volume": 15},    # 🎵 a song from your Instagram list (igaudio.py)
    # 📘 the Facebook Page (fbpost.py): a video post (as Postiz did) or a Reel, with the Instagram section's Facebook-login token. page_id ""
    # = the only Page the token reaches; once a Page is picked, Facebook leaves the Postiz drafts box
    "facebook": {"page_id": "", "page_name": "", "as": "video", "first_comment": True, "cover": "a"},
    # 🧠 learning from the numbers (learn.py): auto-made videos lean towards what does well on your account
    "learn": {"on": True, "explore": 30, "min_videos": 6},
    # 📅 the post calendar (schedule.py): the time slots "next free slot" picks from, local time; days 0 = Monday
    "schedule": {"times": ["12:00", "18:00"], "days": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]},
    # Stats: YouTube numbers. The API key is ideas.youtube_key. client/refresh = optional OAuth for retention numbers
    # ▶ uploading (ytpost.py, 🔑 Connect YouTube writes refresh_token + connected_as) uses the same OAuth client
    "youtube": {"channel_id": "", "client_id": "", "client_secret": "", "refresh_token": "", "connected_as": "",
                "privacy": "public", "made_for_kids": False, "first_comment": True, "cover": "a", "category": "24",
                # 💬 after each upload: the link + a short message in a Discord channel (its webhook URL)
                "discord": True, "discord_webhook": ""},
    # 🎵 TikTok drafts (ttpost.py): the user's own TikTok developer app; 🔑 Connect TikTok writes refresh_token,
    # connected_as, open_id and scopes (what TikTok allowed). direct = "Post directly" beside the draft: asks for one more scope
    "tiktok": {"client_key": "", "client_secret": "", "refresh_token": "", "connected_as": "", "open_id": "", "scopes": "",
               "direct": False},
    "facts": {"check": True,             # Quick facts / Myth or fact: claims checked on Wikipedia before the render
              "contact": ""},            # optional contact in the Wikipedia User-Agent (higher limits); empty = none
    # the weekly plan (pipeline/weekly.py): on that day + hour, fresh ideas -> a batch of videos -> Postiz drafts
    # 🧠 brain rot mode (the Create page's checkmark): the word bank and how it's made (Settings -> Making videos -> Brain rot mode)
    # Story mode (the user, 2026-12-12: "too many checks and issues now that has degraded the output"): one short
    # story, one writing call, the director's automatic extras off. Off = the full pipeline (plan, drafts, review,
    # visual plan, gestures, emotes, demo props, cold open...).
    "story": {"simple": True, "drafts": 4, "varied": False},
    "crew": {"on": False},                   # each role's character and notes in its prompts (crew.py)
    "brainrot": {"words": ["skibidi", "rizz", "sigma", "ohio", "aura", "mewing", "fanum tax", "bussin", "no cap",
                           "lowkey", "sus", "it's giving", "delulu", "npc", "main character energy", "goofy", "chat",
                           "unhinged", "gigachad", "on god"],
                 "words_per_video": 3, "beat_words": 2, "one_word_captions": True,
                 "highlight": True, "highlight_color": "#ffe14d"},      # the bank's words in their own colour
    # auto-make: while on and nothing is running, make `count` videos from fresh ideas
    # brainrot_chance (here and in "plan"): how often (0-100 %) a video made without you is in brain rot mode
    # guest_chance: how often (0-100 %) one of your regulars joins (the one who fits the topic); new_set_chance: how often
    # a video gets a NEW set instead of a fitting one you have (pipeline/autopick.py); co_star_chance: how often another
    # of your main characters (Characters page) is in it with her - Duo vibe / Conversation need one
    "idle": {"on": False, "skits": 50, "random_chance": 50, "brainrot_chance": 0,   # no daily limit
             "guest_chance": 40, "new_set_chance": 30, "co_star_chance": 25,
             "calendar": "", "calendar_skip_warn": True},   # "instagram" = finished videos go on the post calendar
    "gaming": {"auto": True, "ignore": ""},     # freeze everything while a game runs (web/gaming.py); ignore = programs that aren't games
    "plan": {"on": False, "day": "mon", "hour": 3, "count": 5, "length": "medium", "drafts": True,
             "brainrot_chance": 0, "guest_chance": 40, "new_set_chance": 30, "co_star_chance": 25,
             "calendar": "", "calendar_skip_warn": True},
    "gameplay": {"steam_folder": ""},           # Steam's recordings (steamrec.py); empty = where Steam says
    # her room (sets/home.json) keeps one thing from every video
    "sets": {"style": "base",            # how new sets are made: base (hand-built, A) / palette / judged / classic
             "use_ollama": True,           # let Ollama design new sets (falls back to pure random)
             "look_check": True,           # the picture model checks new sets (and redesigns ones that don't fit)
             "prop_check": True,           # ...and new props (a redesign, then a drawn picture) - slower, better
             "ready_variants": True,       # each video sees a ready place a little differently (mirrored / colours)
             "made_look": True},           # made sets + game maps get the ready places' lights, shadows, materials
    # the Ideas page's trend sources (pipeline/ideas.py): each can be switched off; keys are optional
    "ideas": {"google_trends": True, "google_news": True, "wikipedia": True, "did_you_know": True,
              "on_this_day": True, "nasa": True, "holidays": True, "bluesky": True, "hackernews": True,
              "youtube": True, "youtube_key": "", "nasa_key": "",
              # Reddit: your Redlib's address (empty = Arctic Shift only); empty subs = ideas.REDDIT_SUBS
              "reddit": True, "redlib_url": "", "reddit_subs": []},
    # Postiz (self-hosted or cloud): finished videos are sent as DRAFTS only
    "postiz": {"url": "", "api_key": "", "channels": {}, "youtube_privacy": "public", "made_with_ai": False,
               "extra_hashtags": "#catgirl #animation #lowpoly", "max_hashtags": 5,
               # the drafts' thumbnail: "a" = the cover picture, "b" = cover B, "frame" = only its frame time, "off"
               "cover": "a",
               # a first comment under Instagram / Facebook / LinkedIn / Threads / Bluesky posts ("" = the AI writes one)
               "first_comment_on": True, "first_comment": "",
               # Instagram trial reels: shown to non-followers first; SS_PERFORMANCE = Instagram shares it with your
               # followers by itself when it does well, MANUAL = you do that in the app (the user, 2026-12-05)
               "trial_reels": False, "graduation": "SS_PERFORMANCE"},
    # the user's Zipline file host (zipline.py): Discord posts get a link to the video instead of an attachment
    "zipline": {"url": "", "token": "", "expires": "", "folder": ""},
    # ComfyUI: "required" = always texture sets (pictures + floor + walls/sky), "auto" = only when a set
    # has picture props, "off" = never. ComfyUI Desktop listens on 8666 (comfy.find_server also tries 8188...)
    # real 3D models made on this PC (model3d.py): a drawing -> TRELLIS 2 in ComfyUI -> a low-poly GLB in "Made 3D"
    "model3d": {"on": True, "faces": 500, "faces_v": 2},
    "comfy": {"mode": "auto", "url": "http://127.0.0.1:8666", "checkpoint": "", "steps": 20, "cfg": 6.5,
              "texture_size": 128, "style": "low poly retro game texture, simple shapes, flat colors"},
}

# One-click looks for the Settings page and per-episode overrides (only keys listed are changed).
LOOK_PRESETS = {
    "N64 Haze": {"blur": 1.6, "fringe": 4, "saturation": 0.78, "contrast": 0.9, "black": [0.18, 0.17, 0.21],
                 "white": [0.96, 0.94, 0.98], "grain": 7, "scanlines": True, "vignette": True, "color_bits": 5,
                 "dither": False, "bloom": 0.0, "tint": "none", "sharp_pixels": False},
    "Clean Retro": {"blur": 0.6, "fringe": 1, "saturation": 1.0, "contrast": 1.0, "black": [0.03, 0.03, 0.04],
                    "white": [1.0, 1.0, 1.0], "grain": 2, "scanlines": False, "vignette": False, "color_bits": 6,
                    "dither": False, "bloom": 0.1, "tint": "none", "sharp_pixels": False},
    "VHS Tape": {"blur": 2.6, "fringe": 8, "saturation": 0.65, "contrast": 0.85, "black": [0.2, 0.18, 0.2],
                 "white": [0.94, 0.92, 0.9], "grain": 16, "scanlines": True, "vignette": True, "color_bits": 6,
                 "dither": False, "bloom": 0.25, "tint": "warm", "sharp_pixels": False},
    "PS1 Crunch": {"blur": 0.0, "fringe": 0, "saturation": 1.05, "contrast": 1.05, "black": [0.02, 0.02, 0.03],
                   "white": [1.0, 1.0, 1.0], "grain": 0, "scanlines": False, "vignette": False, "color_bits": 5,
                   "dither": True, "bloom": 0.0, "tint": "none", "sharp_pixels": True},
    "Dreamy Pastel": {"blur": 1.8, "fringe": 2, "saturation": 0.9, "contrast": 0.85, "black": [0.22, 0.2, 0.26],
                      "white": [1.0, 0.97, 1.0], "grain": 4, "scanlines": False, "vignette": True, "color_bits": 6,
                      "dither": False, "bloom": 0.45, "tint": "purple", "sharp_pixels": False},
    "Spooky Night": {"blur": 1.4, "fringe": 5, "saturation": 0.55, "contrast": 1.1, "black": [0.06, 0.07, 0.1],
                     "white": [0.85, 0.9, 0.95], "grain": 12, "scanlines": True, "vignette": True, "color_bits": 5,
                     "dither": False, "bloom": 0.2, "tint": "cool", "sharp_pixels": False},
    # the storyboard preview's look (the user, 2026-11-27: "looks really cute"): the low-res render as it is -
    # full colour, no haze, grain, lines or tint - just crisp big pixels
    "Toy Box": {"blur": 0.0, "fringe": 0, "saturation": 1.0, "contrast": 1.0, "black": [0.0, 0.0, 0.0],
                "white": [1.0, 1.0, 1.0], "grain": 0, "scanlines": False, "vignette": False, "color_bits": 8,
                "dither": False, "bloom": 0.0, "tint": "none", "sharp_pixels": True},
    # a smooth, higher-resolution look (the user, 2026-12-03, from a polished anime-style duo Reel): rendered at
    # 540x960 with anti-aliasing (`hd_res`, `samples` - run_episode / blender_build), soft bloom, full colour.
    # Her model's textures are still the importer's 128 px ones, so close-ups stay a little soft.
    "HD Anime": {"blur": 0.5, "fringe": 0, "saturation": 1.08, "contrast": 1.02, "black": [0.0, 0.0, 0.0],
                 "white": [1.0, 1.0, 1.0], "grain": 0, "scanlines": False, "vignette": False, "color_bits": 8,
                 "dither": False, "bloom": 0.35, "tint": "none", "sharp_pixels": False,
                 "hd_res": [540, 960], "samples": 16},
    # soft, glowing and pink (the user, 2026-12-04, from a cosy duo Reel): HD Anime with a strong glow, lifted
    # rosy blacks and a pink grade. Picked per video like any look - Couch date doesn't force it.
    "Dreamy Pink": {"blur": 0.6, "fringe": 0, "saturation": 1.04, "contrast": 0.94, "black": [0.07, 0.03, 0.06],
                    "white": [1.0, 0.97, 1.0], "grain": 0, "scanlines": False, "vignette": False, "color_bits": 8,
                    "dither": False, "bloom": 0.65, "tint": "pink", "sharp_pixels": False,
                    "hd_res": [540, 960], "samples": 16},
    # crisp, colourful and detailed (the user, 2026-12-05, from a cosy life-sim Reel): sharp pixels at a higher
    # render size (360x640: the textures and props read), richer colour, a touch of glow, no haze / lines / grain
    "Cosy Game": {"blur": 0.0, "fringe": 0, "saturation": 1.14, "contrast": 1.06, "black": [0.02, 0.02, 0.03],
                  "white": [1.0, 1.0, 1.0], "grain": 2, "scanlines": False, "vignette": False, "color_bits": 8,
                  "dither": False, "bloom": 0.15, "tint": "none", "sharp_pixels": True,
                  "hd_res": [360, 640], "samples": 4},
}
# the look before soft light (2026-12-11, the user: "add the old style as a classic filter"): N64 Haze, flat-lit,
# round blob shadows. Every other preset turns soft light (back) on, so picking one after Classic doesn't keep it off.
LOOK_PRESETS["Classic"] = {**LOOK_PRESETS["N64 Haze"], "soft_light": False}
for _p in LOOK_PRESETS.values():
    _p.setdefault("soft_light", True)
TINTS = ["none", "warm", "cool", "purple", "sunset", "pink", "sepia", "noir", "gameboy"]
CAPTION_EFFECTS = ["none", "pop", "bounce", "fade"]

CHARACTER_DEFAULTS = {
    "name": "",
    "about": "",
    "sheet": {},                 # who they are, as far as the user says it (persona.py)
    "model": "",                 # .blend made by the importer; empty = built-in placeholder
    "voice": {},
    "tail": False,
    "tail_color": "#c9aed8",
    "tail_tip": False,
    "camera_scale": 0.72,
}


def write_json(path, data, indent=2):
    """Write JSON atomically (temp file + rename): a crash or a second writer can't leave half a file behind."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.{os.getpid()}-{threading.get_ident()}.tmp")
    tmp.write_text(json.dumps(data, indent=indent, ensure_ascii=False), encoding="utf-8")
    for k in range(20):
        try:
            tmp.replace(path)
            return
        except PermissionError:                      # Windows: another thread / process is reading it right now
            if k == 19:
                raise
            time.sleep(0.05)


@contextlib.contextmanager
def locked(path):
    """One at a time over all processes, to read a shared list, change it and write it back. Windows lets go when the holder dies."""
    import msvcrt
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path.with_name(f".{path.name}.lock"), "ab") as fh:
        for k in range(200):
            try:
                msvcrt.locking(fh.fileno(), msvcrt.LK_NBLCK, 1)
                break
            except OSError:
                if k == 199:
                    raise
                time.sleep(0.02)
        try:
            yield
        finally:
            msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)


class BrokenFile(ValueError):
    """One of the studio's own lists can't be read; a copy is kept and the file is left as it is."""


_GLANCED = {}


def glance(path, pick, st=None):
    """pick(the JSON in `path`), remembered until the file changes (`st`: its stat, when the folder's listing gave it): the
    pages that show every video read thousands of files. Missing or broken = None. `pick` is a named function that
    takes only the few fields it needs; what comes back is shared, so never change it."""
    key = str(path), pick
    try:
        st = st or os.stat(path)
        mark = st.st_mtime_ns, st.st_size                # (before the read: written in between = read again next time)
        if key not in _GLANCED or _GLANCED[key][0] != mark:
            _GLANCED[key] = mark, pick(json.loads(Path(path).read_text(encoding="utf-8-sig")))
        return _GLANCED[key][1]
    except Exception:
        return None


def read_json(path, default, must=False):
    """The one way to read a list the studio keeps itself. Missing = `default`; in use by another process = tried again
    (an error after a second, never "empty"); broken = a copy is kept beside it (once, named by the file's own time),
    then `default` - or BrokenFile with `must`, for lists where "empty" would do something twice (posts, replies)."""
    path = Path(path)
    for k in range(20):
        try:
            raw = path.read_bytes()
            break
        except FileNotFoundError:
            return copy.deepcopy(default)
        except PermissionError:
            if k == 19:
                raise
            time.sleep(0.05)
    try:
        data = json.loads(raw.decode("utf-8-sig"))
        if isinstance(data, type(default)):
            return data
    except ValueError:
        pass
    when = time.strftime("%Y%m%d-%H%M%S", time.localtime(path.stat().st_mtime))
    kept = path.with_name(f"{path.stem}.broken-{when}{path.suffix}")
    if not kept.exists():
        kept.write_bytes(raw)
        print(f"!! {path.name} can't be read (damaged) - a copy is kept as {kept.name}")
    if must:
        raise BrokenFile(f"{path.parent.name}/{path.name} is damaged, so nothing was done with it. A copy is kept beside "
                         f"it ({kept.name}). Put a good copy back, or move {path.name} away to start an empty list.")
    return copy.deepcopy(default)


def deep_merge(base, over):
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = deep_merge(out[k], v)
        else:
            out[k] = v
    return out


def load_settings():
    data = {}
    if SETTINGS_FILE.exists():
        data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8-sig"))
    out = deep_merge(DEFAULTS, data)
    a = out.get("audio") or {}
    if (data.get("audio") or {}).get("pause_v", 1) < 2 and a.get("tail_pad") == 0.6:
        a["tail_pad"] = 0.25   # the old default 0.6 s after each line (2026-12-08: 0.25, faster pace); a picked value stays
    if int(data.get("review_v", 0) or 0) < 1:
        # the 2026-12-11 review against a reference Reel: white sentence-case phrases instead of 2 colour-cycled
        # UPPERCASE words, no dark flash between lines, a short end card - applied once over the saved choices
        # (Settings' Save then writes review_v 1, and anything picked after that stays)
        if (out.get("captions") or {}).get("style") == "pixel":
            out["captions"]["style"] = "phrase"
        out.setdefault("look", {})["line_flash"] = False
        b = out.setdefault("branding", {})
        b["end_seconds"] = min(float(b.get("end_seconds") or 2), 2.0)
    m = out["model3d"]
    if (data.get("model3d") or {}).get("faces_v", 1) < 2 and m["faces"] == 3000:
        m["faces"] = 500       # the old default (2026-12-15: blocky models); a picked value stays, as with pause_v
    o = out.get("ollama") or {}
    for k in ("url", "model", "vision_model", "critic_model", "design_url", "design_model"):
        if isinstance(o.get(k), str):     # typed by hand: " qwen3-coder-next:latest" was "no such model" on the server
            o[k] = o[k].strip().rstrip("/") if k.endswith("url") else o[k].strip()
    return out


MASK = "__saved__"   # stands in for secrets in anything sent to the browser


def public_settings(data=None):
    """Settings for the web page: secrets replaced by MASK (or "" when not set)."""
    out = copy.deepcopy(data or load_settings())
    for group, key in SECRETS:
        g = out.get(group) or {}
        if g.get(key):
            g[key] = MASK
    return out


SECRETS = [("postiz", "api_key"), ("ideas", "youtube_key"), ("ideas", "nasa_key"), ("instagram", "token"), ("instagram", "app_secret"),
           ("youtube", "client_secret"), ("youtube", "refresh_token"), ("youtube", "discord_webhook"), ("openrouter", "key"),
           ("tiktok", "client_secret"), ("tiktok", "refresh_token"),
           ("zipline", "token")]   # never sent to the browser


# Written by the studio itself (🔑 Connect YouTube), never by the Settings page: a page opened before connecting
# still holds "" and its 💾 Save wiped the new login (production, 2026-12-06).
SERVER_OWNED = [("youtube", "refresh_token"), ("youtube", "connected_as"),
                ("tiktok", "refresh_token"), ("tiktok", "connected_as"), ("tiktok", "open_id"),
                ("tiktok", "scopes")]


def save_settings(data):
    data = copy.deepcopy(data)
    stored = None
    for group, key in SECRETS:
        g = data.get(group)
        if isinstance(g, dict) and g.get(key) == MASK:          # unchanged secret: keep the stored one
            stored = stored or load_settings()
            g[key] = (stored.get(group) or {}).get(key, "")
    for group, key in SERVER_OWNED:                            # always the stored value
        g = data.get(group)
        if isinstance(g, dict):
            stored = stored or load_settings()
            g[key] = (stored.get(group) or {}).get(key, "")
    write_json(SETTINGS_FILE, deep_merge(DEFAULTS, data))


_SAVING = threading.Lock()


def merge_patch(base, patch):
    """`base` with only what `patch` names changed: groups key by key, anything else (lists too) as a whole, None = the key goes."""
    out = dict(base)
    for k, v in patch.items():
        if v is None:
            out.pop(k, None)
        elif isinstance(v, dict):
            out[k] = merge_patch(out[k] if isinstance(out.get(k), dict) else {}, v)
        elif isinstance(out.get(k), dict):
            raise ValueError(f"the setting {k} has to be a group")
        else:
            out[k] = v
    return out


def patch_settings(patch):
    """What a page changed, into the settings as they are now: a page opened earlier never puts old values back.
    Auto-make on / off has its own switch (PUT /api/idle), so a save never touches it."""
    if not isinstance(patch, dict):
        raise ValueError("the settings have to be a group")
    with _SAVING:
        cur = load_settings()
        new = merge_patch(cur, patch)
        new["idle"] = {**(new.get("idle") or {}), "on": cur["idle"]["on"]}
        save_settings(new)


# Settings -> This PC -> Maintenance -> Reset keeps these: every login, key and account, and who the star is
RESET_KEEPS = {"postiz": None, "zipline": None, "server": None,                               # None = the whole group
               "tiktok": ("client_key", "client_secret", "refresh_token", "connected_as", "open_id", "scopes"),
               "instagram": ("token", "user_id", "app_id", "app_secret"), "facebook": ("page_id", "page_name"),
               "youtube": ("channel_id", "client_id", "client_secret", "refresh_token", "connected_as", "discord_webhook"),
               "openrouter": ("key",), "ollama": ("url", "design_url"), "ideas": ("youtube_key", "nasa_key", "redlib_url"), "facts": ("contact",),
               "gameplay": None}


def reset_settings():
    """Everything else back to its default; the settings as they were go to a dated file in .trash beside them first."""
    with _SAVING:
        cur, kept = load_settings(), None
        if SETTINGS_FILE.exists():
            bin_ = SETTINGS_FILE.parent / ".trash"
            bin_.mkdir(exist_ok=True)
            kept = bin_ / f"settings-{time.strftime('%Y%m%d-%H%M%S')}.json"
            kept.write_bytes(SETTINGS_FILE.read_bytes())
        new = {"active_character": cur["active_character"]}
        for group, keys in RESET_KEEPS.items():
            new[group] = {k: v for k, v in cur[group].items() if keys is None or k in keys}
        save_settings(new)
    return f"{SETTINGS_FILE.parent.name}/.trash/{kept.name}" if kept else ""


def valid_id(cid):
    return bool(re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,40}", cid or ""))


def character_ids():
    return sorted(p.stem for p in CHAR_DIR.glob("*.json")
                  if not p.stem.endswith(".report") and valid_id(p.stem))


def load_character(cid):
    """Profile with defaults filled in. Unknown id -> placeholder profile."""
    data = {}
    path = CHAR_DIR / f"{cid}.json"
    if valid_id(cid) and path.exists():
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    prof = deep_merge(CHARACTER_DEFAULTS, data)
    prof["id"] = cid
    prof["name"] = prof["name"] or cid
    # older profiles had no "model" key: the convention is <id>.blend next to the profile
    if not prof["model"] and (CHAR_DIR / f"{cid}.blend").exists():
        prof["model"] = f"assets/characters/{cid}.blend"
    return prof


def speaker_names(prof):
    """Every name a script may use for a character: its id, its name, and a "Name: ..." line in its about text
    (the AI writer reads that and uses it, e.g. a profile called Pokemon whose about says "Name: Ethan")."""
    names = {str(prof.get("id") or ""), str(prof.get("name") or "")}
    m = re.search(r"(?im)^\s*name\s*:\s*([^\n(,]+)", str(prof.get("about") or ""))
    if m:
        names.add(m.group(1).strip())
    return [n for n in names if n and len(n) <= 31]


CHANGING = threading.RLock()       # held from reading a profile to writing it: two saves at once lose nothing


def save_character(cid, data):
    if not valid_id(cid):
        raise ValueError("Character id must be lowercase letters, numbers, - or _")
    data = {k: v for k, v in data.items() if k != "id"}
    write_json(CHAR_DIR / f"{cid}.json", data)


def layered_voice(*layers):
    """Merge voice dicts; a layer naming a different engine replaces the ones before it."""
    out = {}
    for layer in layers:
        if not layer:
            continue
        if layer.get("engine") and layer["engine"] != out.get("engine"):
            out = {}
        out.update(layer)
    return out
