"use strict";
/* Low Poly Studio - Settings page, which AI does what, idle auto-make. */

/* ------------------------------------------------------------------ SETTINGS */
// 📅 auto-made videos onto the post calendar: which platforms (Settings -> 🌙 Auto-make; weekly.calendar_for)
const CAL_CHOICES = [["", "No"], ["instagram", "Yes - Instagram"], ["facebook", "Yes - my Facebook Page"], ["youtube", "Yes - YouTube"],
  ["instagram,facebook", "Instagram + Facebook"], ["instagram,youtube", "Instagram + YouTube"], ["facebook,youtube", "Facebook + YouTube"],
  ["instagram,facebook,youtube", "Instagram + Facebook + YouTube"], ["tiktok", "Yes - TikTok (a draft in its inbox)"],
  ["instagram,facebook,youtube,tiktok", "All four"]];
const S_TABS = {
  look: ["🎨 Look", [
    ["Pixels", [
      ["render.width", "Render width", "range", { min: 144, max: 432, step: 24 }, "Internal resolution. Lower = chunkier pixels (needs a full render)."],
      ["render.height", "Render height", "range", { min: 256, max: 768, step: 32 }, "Keep 9:16 with the width (216×384, 288×512…)."],
      ["look.sharp_pixels", "Razor-sharp pixels", "bool", {}, "Turns off the softness for crisp PS1-style pixels."],
      ["look.blur", "Pixel softness", "range", { min: 0, max: 4, step: 0.1 }, "Blur after the pixel upscale."],
      ["look.color_bits", "Colour depth (bits)", "range", { min: 2, max: 8, step: 1 }, "5 = N64-style 15-bit colour, 8 = full colour."],
      ["look.dither", "Dithering", "bool", {}, "Checkerboard dithering when reducing colours."],
    ]],
    ["Colour", [
      ["look.tint", "Colour tint", "select", { options: () => META.tints }],
      ["look.saturation", "Saturation", "range", { min: 0, max: 1.6, step: 0.02 }],
      ["look.contrast", "Contrast", "range", { min: 0.5, max: 1.5, step: 0.02 }],
      ["look.black", "Black level (R G B)", "triple", { min: 0, max: 0.5, step: 0.01 }, "Raises the darkest colour - washed-out VHS feel."],
      ["look.white", "White level (R G B)", "triple", { min: 0.5, max: 1, step: 0.01 }],
    ]],
    ["Effects", [
      ["look.fringe", "Colour fringing", "range", { min: 0, max: 12, step: 1 }, "Red/blue edge offset."],
      ["look.bloom", "Glow / bloom", "range", { min: 0, max: 1, step: 0.05 }],
      ["look.grain", "Film grain", "range", { min: 0, max: 30, step: 1 }],
      ["look.scanlines", "Scanlines", "bool"],
      ["look.vignette", "Vignette", "bool"],
    ]],
    ["Camera", [
      ["look.dof", "Background blur", "bool", {}, "The camera focuses on her and the background goes soft - most in close-ups, hardly in wide shots."],
      ["look.glide", "Gliding camera", "bool", {}, "Shots where the camera would stand still slowly slide sideways instead."],
      ["look.soft_light", "Soft light and real shadows", "bool", {}, "The sun shades her and the room and casts soft shadows (off = the old flat look with round blob shadows). Needs a full render."],
      ["look.line_flash", "Dark flash between lines", "bool", {}, "A quick dip to black where each new line starts (not between the beats of one line)."],
    ]],
  ]],
  captions: ["💬 Captions & title", [
    ["Caption style", [
      ["captions.style", "Caption look", "select", { options: ["phrase", "pixel", "boxed", "highlight", "gradient", "game"], labels: { phrase: "Phrase - white sentence-case phrases cut where she pauses (default)", game: "Game - one small word, yellow to orange, watermark under it", pixel: "Pixel - 2 UPPERCASE words, colour-cycled (classic)", boxed: "Boxed subtitles - sentences on a dark box", highlight: "Highlight - a few words, one key word yellow", gradient: "Gradient - small subtitles, letters cyan to pink to yellow" } }, "The kind of video can bring its own (POV and Talk show use their own). A video keeps the look it was first made with - change it per video in ✏️ Edit → Text."],
      ["captions.mode", "Words at a time", "select", { options: ["words", "line", "off"] }, "words = a few words at a time mid-screen (how many: the Create page's caption style), line = the whole line."],
      ["captions.font", "Font", "font", {}, "Any font installed in Windows."],
      ["captions.effect", "Entrance effect", "select", { options: () => META.effects }],
      ["captions.size", "Caption size", "range", { min: 0.03, max: 0.12, step: 0.005 }],
      ["captions.position", "Caption height from bottom", "range", { min: 0.05, max: 0.7, step: 0.01 }],
      ["captions.uppercase", "UPPERCASE text", "bool"],
    ]],
    ["Caption colours", [
      ["captions.color", "Text colour", "color"],
      ["captions.shadow_color", "Shadow / outline colour", "color"],
      ["captions.outline", "Outline (0 = drop shadow)", "range", { min: 0, max: 3, step: 1 }],
    ]],
    ["Word tricks", [
      ["captions.hook_pop", "Hook word pops up big", "bool", {}, "In the first line (the hook), its key word shows twice the size with a bounce as she says it - the first seconds decide if people keep watching."],
      ["captions.word_sizes", "Important words bigger", "bool", {}, "Each line's key word (a number or year first, else its longest real word) shows bigger in the highlight colour, and small words (the, of, to, is...) a little smaller. Pixel captions with 2+ words at a time."],
      ["captions.clean_punct", "No commas or dashes in captions", "bool", {}, "Takes commas and long dashes (— –) out of the on-screen words. Hyphens inside a word stay, and the voice still pauses where they were."],
    ]],
    ["Title card", [
      ["captions.title_color", "Title line 1 colour", "color"],
      ["captions.title_color2", "Title line 2 colour", "color"],
      ["captions.title_size", "Title size", "range", { min: 0.02, max: 0.08, step: 0.005 }],
      ["captions.title_seconds", "Title shown for (s)", "range", { min: 1, max: 10, step: 0.5 }],
    ]],
  ]],
  overlays: ["🎮 On-screen extras", [
    ["Game overlays", [
      ["captions.hud", "Game overlays (meters, counters, name signs, bubbles)", "bool", {}, "What the script asks for with [meter: stress 80], [count: cookies 12], [label: SNACK-O-MATIC], [bubble: in...] - drawn in the same pixel style as the captions. Each kind can be switched off below, and per video in ✏️ Edit → Text."],
      ["captions.hud_kinds.meter", "  ↳ Meters (a bar with a %)", "bool"],
      ["captions.hud_kinds.count", "  ↳ Counters (a number that ticks up)", "bool"],
      ["captions.hud_kinds.label", "  ↳ Name signs (an orange sign when something new appears)", "bool"],
      ["captions.hud_kinds.bubble", "  ↳ Speech bubbles", "bool"],
      ["captions.hud_kinds.header", "  ↳ Section headers (\"STEP 2 / THE BIG QUESTION\" at the top)", "bool"],
      ["captions.hud_kinds.arrow", "  ↳ Arrow labels (\"MIKA'S HOUSE ↓\" pointing at something)", "bool"],
      ["captions.hud_kinds.pov", "  ↳ POV card at the start (\"POV: ...\" in a box, instead of the title)", "bool"],
      ["captions.hud_kinds.dialog", "  ↳ Dialog boxes (\"Shut down? / All open windows will be closed.\" in desktop videos)", "bool"],
      ["captions.hud_kinds.card", "  ↳ Title cards (a hard cut to one big red word on black, \"NOVEMBER\")", "bool"],
      ["captions.hud_kinds.hp", "  ↳ HP bars over a head (\"HP : 100\" with a green bar - [hp: 100])", "bool"],
      ["captions.hud_kinds.gauge", "  ↳ Risk dials over a head (a half-circle dial with a needle - [risk: high])", "bool"],
      ["captions.hud_kinds.pickup", "  ↳ Pickup rings (a glowing game ring + name tag under things shown beside her)", "bool", {}, "Only in Cosy explainer videos (or a video whose editor ticks it). Drawn in the 3D frames, so switching it re-renders them."],
      ["captions.hud_kinds.tag", "  ↳ Corner tag (\"BOSS: ME\")", "bool", {}, "Off by default - it didn't fit the videos."],
    ]],
    ["With Big sentence text", [
      ["captions.hud_kinds.status", "🏷 Status tags (a small tag that fills in as she talks: \"NIGHT 1 ✓\", \"KISS 77 / 168\")", "bool", {}, "Part of Big sentence text (✏️ Edit → Text), so Game overlays above doesn't switch them off. In a script: [status: night 1 ok / night 2 ok]."],
    ]],
    ["Sound words", [
      ["captions.stickers", "Sound words as comic stickers", "bool", {}, "Every sound effect shows its word on screen (BOOM!, WHOOSH!, NYA!), tilted, in its own colour, near the action."],
    ]],
  ]],
  sound: ["🔊 Sound & timing", [
    ["Timing", [
      ["audio.intro", "Intro before first line (s)", "range", { min: 0, max: 3, step: 0.1 }, "Calm moment at the start - she idles, the title shows."],
      ["audio.outro", "Hold after last line (s)", "range", { min: 0, max: 4, step: 0.1 }, "Lets the last reaction land before the video ends."],
      ["audio.fade", "Fade in/out (s)", "range", { min: 0, max: 1.5, step: 0.05 }, "Picture and sound fade at the very start and end."],
      ["audio.lead", "Pause before each line (s)", "range", { min: 0, max: 1, step: 0.05 }],
      ["audio.tail_pad", "Pause after each line (s)", "range", { min: 0, max: 2, step: 0.05 }],
    ]],
    ["Music", [
      ["audio.default_music", "Default music", "music", {}, "Used when an episode doesn't pick its own. Manage tracks on Assets → Music."],
      ["audio.music_volume", "Music volume", "range", { min: 0, max: 0.5, step: 0.01 }, "0.05 = 5%."],
      ["audio.music_fade", "Music fade in/out (s)", "range", { min: 0, max: 4, step: 0.1 }],
    ]],
    ["Sound effects & ambience", [
      ["sfx.auto", "Automatic sound effects", "bool", {}, "Effects from trigger words and actions. Manage sounds on Assets → Sounds."],
      ["sfx.volume", "Sound effects volume", "range", { min: 0, max: 1, step: 0.05 }],
      ["sfx.ambience_volume", "Ambience volume", "range", { min: 0, max: 1, step: 0.05 }],
      ["sfx.openverse", "🎧 Real recorded sounds from Openverse", "bool", {}, "A new sound effect or ambience (and one a script asks for that you don't have, like [sfx: purr]) is a CC0 recording from Openverse - free to use, no credit needed. Off, or nothing found: the studio synthesises one."],
    ]],
    ["Story sound cues", [
      ["sfx.cues.hook", "💥 A hit before her first word", "bool", {}, "The same few sounds on the video's shape every time, so they become part of the show. Swap any of them on Assets → Sounds (Cue: ...)."],
      ["sfx.cues.place", "💨 A whoosh into a new place", "bool"],
      ["sfx.cues.turn", "📈 A riser into the turn (“But…”, “Actually…”)", "bool"],
      ["sfx.cues.punch", "🔉 A low boom after the punchline", "bool"],
      ["sfx.sparkle", "✨ Sparkle sound", "select", { options: ["all", "big", "off"], labels: { all: "Once per line (default)", big: "Only on lines with a big word", off: "Off" } }, "A soft sparkle as a picture pops up and, in videos with Big sentence text, once per line as its big or coloured word appears."],
    ]],
    ["Her reaction sounds", [
      ["audio.reactions", "Her own reaction sounds", "bool", {}, "A little gasp, giggle, “hmm” or “yay” in her own voice just before fitting lines (up to 3 per video). Off = none at all; or switch single ones off below."],
      ["audio.reaction_sounds.gasp", "😮 Gasp (“Huh?!”) on surprised lines", "bool"],
      ["audio.reaction_sounds.giggle", "😆 Giggle (“Hehehe!”) on laughing lines", "bool"],
      ["audio.reaction_sounds.hmm", "🤔 “Hmmm...” on thinking lines", "bool"],
      ["audio.reaction_sounds.yay", "🎉 “Yaaay!” on celebrating lines", "bool"],
      ["audio.reaction_sounds.aww", "🥰 “Awww!” on blushing lines", "bool"],
      ["audio.reaction_sounds.nya", "🐱 “Nya!” on waving lines", "bool"],
    ]],
    ["Swearing", [
      ["audio.bleep", "Bleep swear words", "bool", {}, "On = a beep over each swear word and “f***” in the captions. Off = said as written (the writer writes for adults)."],
    ]],
  ]],
  voice: ["🗣 Default voice", null],
  output: ["📼 Video file & branding", [
    ["Video file", [
      ["language", "Video language", "select", { options: () => Object.keys(META.catalog.languages || { en: 1 }), labels: () => META.catalog.languages || {} },
        "The language of finished videos (voice, captions, title, end card). Scripts are still written in English. Each video can pick its own on the Create page."],
      ["render.fps", "Frame rate", "select", { options: [12, 15, 20, 24, 30] }, "30 = smooth; 15 = choppy retro."],
      ["render.crf", "Video file quality (CRF)", "range", { min: 16, max: 26, step: 1 }, "Lower = sharper but bigger files. 20 is a good balance for uploads; 18 was the old setting (about 1.5x bigger)."],
    ]],
    ["Branding", [
      ["branding.watermark", "Watermark", "text", { placeholder: "@yourhandle" }, "Small text in a corner for the whole video."],
      ["branding.watermark_corner", "Watermark corner", "select", { options: ["bottom-right", "bottom-left", "top-right", "top-left", "under-captions"] }],
      ["branding.end_text", "End card text", "text", { placeholder: "FOLLOW FOR MORE" }, "Shown over the last seconds."],
      ["branding.end_seconds", "End card length (s)", "range", { min: 1, max: 5, step: 0.5 }],
    ]],
  ]],
  brainrot: ["🧠 Brain rot mode", [
    ["Word bank", [
      ["brainrot.words", "Word bank", "list", {}, "One word or phrase per line. Each brain rot video uses a few of these at random (how many: below). Keep them family-friendly - they're spoken and shown."],
      ["brainrot.words_per_video", "Words used per video", "range", { min: 1, max: 8, step: 1 }, "How many bank words each script is asked to use."],
    ]],
    ["Pace & captions", [
      ["brainrot.beat_words", "Words per shot", "range", { min: 1, max: 6, step: 1 }, "Smaller = faster cuts (the reference video changes about every second)."],
      ["brainrot.one_word_captions", "One word on screen at a time", "bool", {}, "The captions show a single word at a time, like the reference video."],
      ["brainrot.highlight", "Bank words pop in their own colour", "bool", {}, "When a word or phrase from the bank is said, its caption shows in the colour below and a little bigger."],
      ["brainrot.highlight_color", "Bank word colour", "color"],
    ]],
    ["How it's used", [
      ["brainrot.note", "", "note", {}, "Turn it on with the 🧠 checkmark on the Create page. It applies to the videos you make there and to the ones you pick on the Ideas page. Videos made without you (idle auto-make, the weekly plan) have their own brain rot chance in their settings. Scripts are written short and chaotic, with a story that jumps about, using the words above. The checkmark is remembered in this browser."],
    ]],
  ]],
  sets: ["🏠 Sets, props & her room", [
    ["New sets", [
      ["sets.style", "How new sets are made", "select", { options: () => Object.keys(META.catalog.set_styles || {}), labels: () => META.catalog.set_styles || {} }, "The default for new places in videos and on the Sets page (you can pick another each time). Auto-made videos pick one of the first three by chance."],
      ["sets.use_ollama", "Ollama designs new sets & sounds", "bool", {}, "Off = sets and generated sounds are rolled purely at random."],
      ["sets.look_check", "Check that new sets look like the place", "bool", {}, "The picture model looks at each new set and the AI fixes ones that read as another place (adds a few minutes)."],
      ["sets.ready_variants", "Vary the ready places from video to video", "bool", {}, "Each video gets one of four versions of a ready place: as built, mirrored with other furniture colours, other wall colours, or both - so the same place doesn't look identical every time. A re-render keeps its version."],
      ["sets.made_look", "Ready-place finish for made sets and maps", "bool", {}, "Sets the studio made (and game maps) get the same light setup as the ready places - a soft fill and a rim light behind her - plus soft shadows under the furniture and textured floors and walls where ComfyUI made none."],
    ]],
    ["New props", [
      ["sets.prop_check", "Check that new props look right", "bool", {}, "Each new prop is looked at; one that fails is rebuilt, then drawn as a picture (about a minute per new prop)."],
      ["model3d.on", "🧊 Make real 3D models on this PC (TRELLIS 2)", "bool", {}, "A prop that isn't in your imported packs or the prop library is drawn, then turned into a real 3D model by TRELLIS 2 in ComfyUI (about 1-3 minutes each, on your graphics card), made blocky, and looked at by the vision model: one nobody would recognise is drawn once more, then left out. A bird, bat, butterfly or dragon that flies in a video gets a flying version with beating wings; a fish's tail sways. It's saved in Assets → Imported → Made 3D and reused in every later video. Off, or when ComfyUI / the TRELLIS 2 files aren't there = the AI builds it from simple shapes, as before."],
      ["model3d.faces", "3D model detail (faces)", "range", { min: 200, max: 12000, step: 100 }, "How many flat faces a finished model has: 500 is blocky and crisp, like the studio's own props; more = smoother."],
    ]],
    ["Her room", [
      ["home.souvenirs", "Her room keeps a souvenir from every video", "bool", {}, "After each render one thing from the video (a cutaway, something she held) is placed in “My Room” (Sets → 🏠 Her room), with a little label saying which video."],
      ["home.seasons", "Her room decorates itself for the time of year", "bool", {}, "A tree and presents in December, pumpkins for Halloween, hearts for Valentine's Day, flowers in spring, a party for Cat Day."],
      ["home.bookend", "Start or end every video in her room", "select", { options: ["", "end", "start", "both"], labels: { "": "No", end: "End - she waves bye from her room", start: "Start - a quick shot of her room first", both: "Both" } }, "A short silent shot of her in “My Room” - the channel's signature. The end card shows over the ending one. A video can choose its own in ✏️ Edit."],
    ]],
    ["🐱 Her cat", [
      ["pet.preview", "", "petpreview"],
      ["pet.on", "Her cat lives in her room", "bool", {}, "Only in “My Room” - never in other places. It sits beside her, reacts when she's surprised or laughs, and gets its own shots now and then."],
      ["pet.name", "Name", "text", { placeholder: "Mochi" }, "Say the name (or “my cat”, “kitty”) in a line and it gets its own shot with a meow. “pick up / hold / cuddle” + its name = in her arms; “pet / pat / scratch” = it bounces and meows."],
      ["pet.pattern", "Coat", "select", { options: ["plain", "tabby", "tuxedo", "calico", "siamese", "socks"], labels: { plain: "Plain", tabby: "Tabby (stripes)", tuxedo: "Tuxedo (dark with a white chest)", calico: "Calico (patches)", siamese: "Siamese (dark face, ears, paws)", socks: "White socks" } }],
      ["pet.fur", "Fur colour", "color"],
      ["pet.patch", "Patch / chest colour", "color"],
      ["pet.eyes", "Eye colour", "color"],
      ["pet.collar", "Collar colour", "color"],
      ["pet.size", "Size", "range", { min: 0.6, max: 1.6, step: 0.1 }, "1 = a normal cat (about 48 cm sitting)."],
      ["pet.chatty", "Its own shots", "select", { options: ["quiet", "normal", "lots"], labels: { quiet: "Only when she talks about it", normal: "One extra shot a video", lots: "Two extra shots a video" } }],
    ]],
  ]],
  ideas: ["💡 Ideas & fact check", [
    ["Trending sources", [
      ["ideas.google_trends", "🔥 Google Trends (US, UK, Lithuania)", "bool", {}],
      ["ideas.google_news", "📰 Google News: science, technology, health", "bool", {}],
      ["ideas.wikipedia", "📖 Wikipedia most-read pages", "bool", {}],
      ["ideas.did_you_know", "💡 Wikipedia: Did you know…", "bool", {}],
      ["ideas.on_this_day", "📅 Wikipedia: featured article and On this day", "bool", {}],
      ["ideas.holidays", "🎉 Holidays and seasons", "bool", {}],
      ["ideas.bluesky", "🦋 Bluesky trending topics", "bool", {}, "Busy and newsy - most of it gets filtered out."],
      ["ideas.hackernews", "🧡 Hacker News front page", "bool", {}, "Tech and science links."],
      ["ideas.nasa", "🔭 NASA image of the day", "bool", {}],
      ["ideas.nasa_key", "NASA API key (optional)", "password", {}, "Empty = NASA's shared demo key, which is enough for one fetch a day. A free personal key: api.nasa.gov."],
    ]],
    ["👽 Reddit", [
      ["ideas.reddit", "👽 Reddit: the day's top posts", "bool", {}, "Hypotheticals, TIL facts, ELI5 questions and shower thoughts from the subreddits listed below. Read through your own Redlib (the address below); when it doesn't answer, from Arctic Shift (a free public Reddit archive - its posts are 2-5 days old). Adult posts are included."],
      ["ideas.redlib_url", "Your Redlib address", "text", {}, "The web address of your Redlib, e.g. https://reddit.example.com - it reads the top posts of the day there. Empty = Arctic Shift only."],
      ["ideas.reddit_subs", "Subreddits", "list", {}, "One per line, without r/. Empty = hypotheticalsituation, whatif, todayilearned, interestingasfuck, explainlikeimfive, askscience, NoStupidQuestions, Showerthoughts, AskReddit (only its what-if posts)."],
    ]],
    ["▶️ YouTube", [
      ["ideas.youtube", "▶️ YouTube popular videos (needs the key below)", "bool", {}],
      ["ideas.youtube_key", "YouTube API key", "password", {}, "Free: console.cloud.google.com → new project → enable “YouTube Data API v3” → Credentials → API key. Popular Science & Tech, Education, Pets & Animals and Gaming videos in each country."],
    ]],
    ["🔎 Fact check", [
      ["facts.check", "Check the facts in fact videos and videos with a source", "bool", {}, "After directing and before rendering, each fact the video states is checked by the AI: against your source first, if it has one, then Wikipedia. It runs for the fact kinds (Quick facts, Myth or fact, How it works, Deep theory) and for every video with a source. What may be wrong shows in the Script panel and as a warning on the video's ⚠️ check. Needs Ollama; skipped if it can't run."],
      ["facts.contact", "Fact check: contact for Wikipedia (optional)", "text", { placeholder: "e.g. an email or website - empty = none" }, "Wikipedia asks tools to say who to contact and is more patient with those that do. Only sent to Wikipedia, and only if you fill it in."],
    ]],
  ]],
  gameplay: ["🎮 Gameplay", [
    ["Steam", [
      ["gameplay.steam_folder", "Steam recordings folder", "text", { placeholder: "Steam's own setting" }, "Only needed when the Gameplay page doesn't find your Steam recordings. Empty = Steam's own setting."],
    ]],
  ]],
  gaming: ["🎮 Gaming mode", [
    ["Gaming mode", [
      ["gaming.live", "", "gamelive"],
      ["gaming.now", "Gaming mode", "gameswitch", {}, "Works at once, no Save needed. On: everything stops until you switch it off. Switched off during a game: the studio works on until you close that game."],
      ["gaming.auto", "Turn on by itself when a game is running", "bool", {}, "It knows the games Windows knows, and everything from Steam, Epic, GOG, Xbox, Riot, EA and Ubisoft folders. A minute after you close the game, the studio carries on."],
      ["gaming.ignore", "These are not games", "text", { placeholder: "e.g. BongoCat, SomeTool" }, "If a program turns gaming mode on by mistake, write its name here, with commas between."],
      ["gaming.note", "", "note", {}, "While it's on: videos and everything else being made freeze where they are and carry on later, waiting ones don't start, and the AI programs on this PC give the graphics card's memory back. A picture ComfyUI is already drawing is finished first. Posts from your calendar still go out."],
    ]],
  ]],
  auto: ["🌙 Auto-make", [
    ["🌙 Auto-make (the studio keeps making videos while it is on)", [
      ["idle.live", "", "idlelive"],
      ["idle.on", "Auto-make videos", "switch", {}, "On: it makes videos from fresh ideas one round after another, for as long as it's on (each round waits for whatever is already rendering). Off: it makes nothing. The switch works at once (no Save needed); while it's on, a 🌙 shows in the top bar. It pauses when the disk has under 15 GB free. Never reaches Postiz - these stay on your Videos page."],
      ["idle.method", "", "methodgate"],
      ["idle.count", "Videos each time", "range", { min: 1, max: 3, step: 1 }, "It writes three scripts for each of these and renders only the best."],
      ["idle.random_chance", "Random videos, in %", "range", { min: 0, max: 100, step: 10 }, "Each video is a random one (a place, vibe, guest, time and length from the 🎲 cards) this often; the rest come from fresh ideas. 0 = ideas only, 100 = random only."],
      ["idle.brainrot_chance", "🧠 Brain rot videos, in %", "range", { min: 0, max: 100, step: 10 }, "This often an idle video is made in brain rot mode (words and pacing: the Brain rot mode tab). 0 = never."],
      ["idle.co_star_chance", "👯 Another main character joins, in %", "range", { min: 0, max: 100, step: 5 }, "This often one of your other main characters (the Characters page) is in the video with her and they talk to each other - Duo vibe and Conversation videos need one. 0 = never."],
      ["idle.guest_chance", "⭐ A regular joins, in %", "range", { min: 0, max: 100, step: 10 }, "This often one of your ⭐ regulars (Assets → Actors) is in the video - the one whose role fits the topic (Business Man for money, Beach Dude for the ocean...), else any of them. 0 = just her."],
      ["idle.new_set_chance", "New set, in %", "range", { min: 0, max: 100, step: 10 }, "This often a video gets a brand-new set; the rest use a set you have that fits the place. 100 = always new (slower, fills the Sets page)."],
      ["idle.calendar", "📅 Put finished videos on the post calendar", "select", { options: CAL_CHOICES.map(([k]) => k), labels: Object.fromEntries(CAL_CHOICES) }, "Each finished auto-made video gets a post on the 📅 Calendar with the AI's caption and your posting defaults (trial reel etc.) - one per platform. It goes live at its time unless you change or cancel it there. Time slots: Settings → 📸 Instagram → Post calendar."],
      ["idle.calendar_skip_warn", "  ↳ Not when the check found a problem", "bool", {}, "A video whose check after the render warns (she's missing, a lost cutaway...) stays off the calendar - you look at it first."],
    ]],
    ["🧠 Learning from your numbers", [
      ["learn.on", "Lean towards what works", "bool", {}, "Auto-made videos (idle and the weekly plan) pick kinds of video and hook styles that do better on your account more often. A length that clearly does worse gives way too, also the weekly plan's Length, and the writer may see your own best scripts as examples, once four of that kind fit. See 📊 Stats → What works best."],
      ["learn.explore", "  ↳ Still try anything, in %", "range", { min: 0, max: 100, step: 5 }, "This often the pick ignores the numbers, so new kinds and hooks keep getting tried (and a bad week doesn't lock anything out)."],
      ["learn.min_videos", "  ↳ Start after this many videos have numbers", "range", { min: 2, max: 30, step: 1 }],
    ]],
    ["📅 Weekly plan (fresh ideas → videos → Postiz drafts)", [
      ["plan.on", "Make videos every week by themselves", "bool", {}, "On the day and hour below the studio picks fresh ideas (starred first, a mix of kinds), makes one video from each, and - with Postiz set up - leaves each as a DRAFT (never posted). ▶ Run it now: Ideas page."],
      ["plan.day", "Day", "select", { options: ["mon", "tue", "wed", "thu", "fri", "sat", "sun"], labels: { mon: "Monday", tue: "Tuesday", wed: "Wednesday", thu: "Thursday", fri: "Friday", sat: "Saturday", sun: "Sunday" } }],
      ["plan.hour", "Hour (24 h)", "range", { min: 0, max: 23, step: 1 }, "The PC and the studio must be on then - it runs the first time it's on after that hour that day."],
      ["plan.count", "Videos", "range", { min: 1, max: 10, step: 1 }],
      ["plan.length", "Length", "select", { options: ["short", "medium", "long"] }, "Also for idle videos. With 🧠 Learning on, another length is used only when your numbers clearly show this one does worse or another does better."],
      ["plan.drafts", "Make Postiz drafts", "bool", {}, "Drafts only - you post them yourself."],
      ["plan.brainrot_chance", "🧠 Brain rot videos, in %", "range", { min: 0, max: 100, step: 10 }, "This often a weekly video is made in brain rot mode (words and pacing: the Brain rot mode tab). 0 = never."],
      ["plan.co_star_chance", "👯 Another main character joins, in %", "range", { min: 0, max: 100, step: 5 }, "This often one of your other main characters is in a weekly video with her. 0 = never."],
      ["plan.guest_chance", "⭐ A regular joins, in %", "range", { min: 0, max: 100, step: 10 }, "This often one of your ⭐ regulars is in a weekly video - the one whose role fits the topic, else any of them. 0 = just her."],
      ["plan.new_set_chance", "New set, in %", "range", { min: 0, max: 100, step: 10 }, "This often a weekly video gets a brand-new set; the rest use a fitting set you have."],
      ["plan.calendar", "📅 Put finished videos on the post calendar", "select", { options: CAL_CHOICES.map(([k]) => k), labels: Object.fromEntries(CAL_CHOICES) }, "Each finished weekly video gets a post on the 📅 Calendar with the AI's caption and your posting defaults (trial reel etc.) - one per platform. It goes live at its time unless you change or cancel it there. Time slots: Settings → 📸 Instagram → Post calendar."],
      ["plan.calendar_skip_warn", "  ↳ Not when the check found a problem", "bool", {}, "A video whose check after the render warns (she's missing, a lost cutaway...) stays off the calendar - you look at it first."],
    ]],
  ]],
  ai: ["🧠 AI models", [
    ["✍ How videos are made", [
      ["story.simple", "Story mode (simple, calm videos)", "bool", {}, "On: the AI writes one short story in one call, and the director only does what the script asks - no automatic props beside her, gestures on every beat, emotes, signs, cold opens, sound cues or the cat's own shots. Off: the full pipeline with every extra (plan, two drafts, review, visual plan)."],
      ["story.drafts", "  ↳ Drafts to choose from", "range", { min: 1, max: 6, step: 1 }, "Story mode writes this many versions of the script and the AI picks the best in pairs (more = better scripts, about 10-20 s more each on this PC). 1 = one draft, as before."],
    ]],
    ["Which AI to use", [
      ["ai.local", "🖥 Local AI - Ollama on this PC (and the big model server)", "switch", {}, "Free and private: nothing leaves your network. Off = never used, not even when the cloud fails. Press 💾 Save settings to apply."],
      ["ai.cloud", "☁️ Cloud AI - OpenRouter (Gemini, Claude, GPT…)", "switch", {}, "Online models - usually smarter, paid per use from your OpenRouter credit. What it works on (scripts, check pictures) is sent to OpenRouter and the model's company. With both on, the cloud does the jobs ticked below and local AI takes over whenever it fails (no credit, a limit, offline). Press 💾 Save settings to apply."],
      ["ai.summary", "", "aisummary"],
    ]],
    ["🖥 Ollama on this PC", [
      ["ollama.url", "Server URL", "text"],
      ["ollama.model", "Default model", "ollamapick", { from: "ollama.url" }, "The models your Ollama has (🔄 after changing the address)."],
      ["ollama.temperature", "Creativity", "range", { min: 0.1, max: 1.5, step: 0.05 }, "Higher = wilder ideas."],
    ]],
    ["🖧 Big model server", [
      ["ollama.big_server", "Use the big model server", "bool", {},"Off = everything runs on this PC. The address below is kept, so you can switch it back on."],
      ["ollama.design_url", "Big model server", "text", { placeholder: "empty = the server above" },"Another Ollama with bigger models (e.g. a stronger computer on your network). If it can't be reached, the server above is used."],
      ["ollama.design_model", "Model on the big server", "ollamapick", { from: "ollama.design_url", big: true, first: "✨ Automatic - whatever it has right now" }, "Automatic = the model loaded on that server right now (else its newest), so it follows when the models there change. A picked model is used only while the server still has it. If the server doesn't answer, this PC's AI does the work. Nothing is ever downloaded there."],
      ["ollama.design_scope", "Use the big server for", "select", { options: ["3d", "text"], labels: { "3d": "Only building 3D props & explainer models", text: "All the AI's writing too (scripts, titles, sets, cast, translations, captions)" } }, "Picture checks, drawings and voices always run on this PC."],
    ]],
  ]],
  cloud: ["☁️ Cloud AI", [
    ["Your OpenRouter account", [
      ["openrouter.key", "OpenRouter API key", "password", {}, "openrouter.ai → sign in → Keys → Create key, then add credit under Credits. You can give the key a spending limit there. One key covers Gemini, Claude, GPT and the rest - no separate Google key needed."],
      ["openrouter.check", "", "orcheck"],
      ["openrouter.daily_limit", "Most to spend a day ($)", "range", { min: 0, max: 20, step: 0.5 }, "Once the cloud has cost this much today, local AI does the work until midnight (with local AI off, AI steps are skipped). Counts every job, idle auto-make included. 0 = no limit. You can also give the key a limit on openrouter.ai."],
    ]],
    ["What the cloud does", [
      ["openrouter.text", "Writing - scripts, titles, ideas, sets, cast, translations, captions", "bool"],
      ["openrouter.model", "Model for writing", "ormodel", {}, "Price = dollars per million tokens in / out (a script is a few thousand). 🆓 = free (daily limits)."],
      ["openrouter.vision", "Picture checks - props, sets, covers, the check after each render", "bool", {}, "The biggest win: the local picture model is small and often misjudges props."],
      ["openrouter.vision_model", "Model for pictures", "ormodel", { vision: true }, "Only models that can see pictures (👁) are listed."],
      ["openrouter.design", "3D prop & explainer design", "bool"],
      ["openrouter.design_model", "Model for 3D design", "ormodel", { first: "Same as the writing model" }],
    ]],
  ]],
  comfy: ["🖼 ComfyUI", [
    ["Connection", [
      ["comfy.mode", "Use ComfyUI", "select", { options: ["required", "auto", "off"], labels: { required: "Required - always texture sets (floor, walls/sky, pictures)", auto: "Only when needed - just picture props", off: "Off - never" } }],
      ["comfy.url", "Server URL", "text", {}, "ComfyUI's address (ComfyUI Desktop uses port 8666; 8188 and others are tried too)."],
    ]],
    ["Pictures", [
      ["comfy.checkpoint", "Checkpoint", "comfyckpt", {}, "Empty = first available."],
      ["comfy.steps", "Steps", "range", { min: 8, max: 40, step: 1 }, "For classic checkpoints. Z-Image Turbo always uses 8 steps."],
      ["comfy.cfg", "CFG", "range", { min: 2, max: 12, step: 0.5 }, "For classic checkpoints. Z-Image Turbo always uses CFG 1."],
      ["comfy.texture_size", "Texture size (px)", "select", { options: [64, 128, 256] }, "Smaller = more N64."],
      ["comfy.style", "Style words added to every prompt", "text"],
    ]],
  ]],
  posting: ["📤 Postiz & Zipline", [
    ["Your Postiz", [
      ["postiz.url", "Postiz address", "text", { placeholder: "https://social.example.com" }, "Your self-hosted Postiz (or https://api.postiz.com for Postiz Cloud)."],
      ["postiz.api_key", "API key", "password", {}, "Postiz → Settings → Developers. Stored only on this PC; never shown again here."],
    ]],
    ["Drafts", [
      ["postiz.extra_hashtags", "Always add these hashtags", "text", { placeholder: "#catgirl #animation" }, "Added to the AI's topic hashtags (plus each platform's trending ones like #fyp / #shorts)."],
      ["postiz.max_hashtags", "Hashtags per post (at most)", "range", { min: 0, max: 15, step: 1 }, "At the end of the post: yours first, then the AI's topic ones, then trending ones (#shorts always on YouTube)."],
      ["postiz.cover", "Thumbnail", "select", { options: ["a", "b", "frame", "off"], labels: { a: "Cover A (the picture with the title)", b: "Cover B", frame: "Just its frame (no title)", off: "Let the platform pick" } }, "Instagram and YouTube get the cover picture; TikTok gets the cover's moment in the video."],
      ["postiz.first_comment_on", "Add a first comment", "bool", {}, "Instagram, Facebook, LinkedIn, Threads, Bluesky: a comment posted right under the video (YouTube and TikTok can't)."],
      ["postiz.first_comment", "First comment text", "text", { placeholder: "Empty = the AI asks the viewers a question about the video" }, "Your own text for every video; {title} = the video's title."],
      ["postiz.youtube_privacy", "YouTube visibility", "select", { options: ["public", "unlisted", "private"] }],
      ["postiz.made_with_ai", "Label as made with AI", "bool", {}, "Sets the platforms' AI-content label on the drafts."],
    ]],
    ["🔗 Zipline (links for Discord)", [
      ["zipline.url", "Zipline address", "text", { placeholder: "https://files.example.com" }, "Your Zipline file host. Discord drafts then get a link to the video (it plays right in Discord) instead of an attachment, and every video gets a 🔗 Link button."],
      ["zipline.token", "Zipline token", "password", {}, "Zipline: your avatar (top right) → Copy token. Stored only on this PC; never shown again here."],
      ["zipline.expires", "Delete the files after", "text", { placeholder: "empty = never, or e.g. 30d" }, "Zipline removes the upload after this long (its own time format: 1d, 30d...)."],
      ["zipline.folder", "Zipline folder", "text", { placeholder: "optional - its name or id" }, "Put the videos in one of your Zipline folders (type its name as Zipline shows it)."],
      ["zipline.check", "", "zipcheck"],
    ]],
  ]],
  instagram: ["📸 Instagram", [
    ["Your account", [
      ["instagram.user_id", "Instagram account id", "text", {}, "Your Instagram professional account's id (developers.facebook.com → your app → Instagram → API setup; with Instagram login it's the id \"me\" answers)."],
      ["instagram.token", "Instagram access token", "password", {}, "A long-lived token from your own Meta app. Stats needs insights; the auto-reply needs comments + messages (instagram_business_manage_comments, instagram_business_manage_messages); the 📸 Instagram button (posting) needs instagram_business_content_publish. Stored only on this PC."],
      ["instagram.app_id", "Meta app id", "text", {}, "Only for a token that starts with EAA (Facebook login): developers.facebook.com → your app → App settings → Basic → App ID. With the secret below the studio sees when the token runs out and renews it before then."],
      ["instagram.app_secret", "Meta app secret", "password", {}, "Same page → App secret (Show). Stored only on this PC, never shown again."],
      ["instagram.check", "", "igcheck"],
    ]],
    ["💬 Comment keyword auto-reply", [
      ["instagram.autoreply", "Answer keyword comments", "bool", {}, "Someone comments the video's keyword (\"Comment CAT and I'll send you...\") → they get a DM with what you promised. Instagram allows one DM per comment, within 7 days of it."],
      ["instagram.reply_every", "  ↳ Check for new comments every (minutes)", "range", { min: 1, max: 30, step: 1 }, "The studio asks Instagram for new comments while it's running (no public address needed)."],
      ["instagram.public_reply", "  ↳ Also reply under the comment", "bool", {}, "A short \"Sent! Check your DMs 📩\" under their comment - it shows others the keyword works."],
      ["instagram.autoreply_status", "", "igstatus"],
    ]],
    ["Keywords on new videos", [
      ["instagram.cta_auto", "Give new videos a keyword", "bool", {}, "Auto-made videos and the ones picked on the Ideas page take one word from the title; on the Create page you choose. The last line and the end card say \"Comment WORD...\"."],
      ["instagram.cta_chance", "  ↳ How many of them, in %", "range", { min: 0, max: 100, step: 10 }, "Only Instagram answers the keyword - on TikTok and YouTube \"Comment WORD\" gets no reply - so only this share of auto-made videos get one. 100 = every video (and the Create page's keyword starts ticked)."],
      ["instagram.cta_gift", "  ↳ What they get", "select", { options: ["text", "facts", "wallpaper", "gif"], labels: { text: "My message, or a little secret about the video", facts: "The video's facts with sources (fact videos)", wallpaper: "A phone wallpaper (the cover, via Zipline)", gif: "The video as a GIF (via Zipline)" } }],
      ["instagram.cta_message", "  ↳ The DM's message", "text", { placeholder: "Empty = every video tells its own little secret" }, "The same message for every new video, and for older ones that have none. Empty: the AI writes a short secret for each video; you can change it in the editor. {title} = the video's title, {word} = the keyword."],
    ]],
    ["📅 Post calendar", [
      ["schedule.times", "Time slots", "list", { placeholder: "12:00\n18:00" }, "One time a line (24-hour, this PC's time). 📅 Schedule offers the next free one; you can still pick any time. Scheduled posts are on the 📅 Calendar page - the studio has to be running when one is due."],
      ["schedule.days", "Days", "list", { placeholder: "Mon\nTue\nWed\nThu\nFri\nSat\nSun" }, "One a line (Mon ... Sun). Empty = every day."],
    ]],
    ["📸 Posting (the Videos page's 📸 Instagram button)", [
      ["instagram.trial_reels", "Post as trial reels", "bool", {}, "Trial reels are shown to people who don't follow you first, so a flop doesn't reach your followers. Changeable in the Post box each time."],
      ["instagram.graduation", "  ↳ When a trial reel does well", "select", { options: ["SS_PERFORMANCE", "MANUAL"], labels: { SS_PERFORMANCE: "Instagram shares it with my followers by itself", MANUAL: "I'll share it myself in the Instagram app" } }],
      ["instagram.share_to_feed", "Show Reels on my profile grid", "bool", {}],
      ["instagram.first_comment", "Add a first comment", "bool", {}, "The AI's question to the viewers (or your text from Postiz → First comment text), posted under the Reel."],
      ["instagram.cover", "Cover", "select", { options: ["a", "b", "frame", "off"], labels: { a: "Cover A (the picture with the title)", b: "Cover B", frame: "Just its frame (no title)", off: "The first frame" } }, "Cover A / B go to Instagram as a link from your Zipline."],
      ["instagram.music_auto", "🎵 Put a song on every Reel", "bool", {}, "One from your list below, the one used longest ago. You can pick another or none for each post. If Instagram refuses a song that was picked automatically, the Reel is posted without one."],
      ["instagram.music_volume", "  ↳ How loud the song is, in %", "range", { min: 1, max: 100, step: 1 }, "Her voice and the video's own sounds stay at full volume. Songs are mixed loud, so 10-20 sits under her voice."],
      ["instagram.songs", "", "igsongs"],
      ["instagram.post_note", "", "note", {}, "Instagram fetches the video from a public link, so posting needs Zipline (Settings → Postiz & Zipline) when you use an Instagram-login token. The token also needs instagram_business_content_publish. Captions use the Postiz hashtag settings."],
    ]],
  ]],
  facebook: ["📘 Facebook", [
    ["Your Page", [
      ["facebook.token_note", "", "note", {}, "Facebook uses the Facebook-login token (it starts with EAA) from 📸 Instagram → Your account. Add these permissions to your Meta app and make a new token once: pages_show_list, pages_manage_posts, pages_read_engagement, and read_insights + pages_manage_engagement for the views on the Stats page. The studio renews it like before."],
      ["facebook.page_id", "Post to the Page", "fbpage", {}, "Picked from the Pages your token can reach. Once a Page is picked here, Facebook leaves the Postiz drafts box - the 📘 Facebook button posts it."],
    ]],
    ["📘 Posting (the Videos page's 📘 Facebook button)", [
      ["facebook.as", "Post it as", "select", { options: ["video", "reel"], labels: { video: "A video post (what Postiz did)", reel: "A Reel" } }, "A video post shows in your Page's feed like the Postiz posts did; a Reel goes to Facebook's Reels feed (3-90 s, vertical). Facebook may show vertical videos as Reels either way. Changeable in the box each time."],
      ["facebook.first_comment", "Add a first comment", "bool", {}, "The AI's question to the viewers, posted under the post."],
      ["facebook.cover", "Cover", "select", { options: ["a", "b", "frame", "off"], labels: { a: "Cover A (the picture with the title)", b: "Cover B", frame: "Just its frame (no title)", off: "Facebook picks a frame" } }, "Uploaded to Facebook as the Reel's thumbnail (no Zipline needed)."],
      ["facebook.post_note", "", "note", {}, "Captions use the Postiz hashtag settings. Time slots are the same as Instagram's (📸 Instagram → Post calendar), counted for each platform on its own."],
    ]],
  ]],
  tiktok: ["🎵 TikTok", [
    ["Your TikTok app", [
      ["tiktok.client_key", "Client key", "text", {}, "developers.tiktok.com → Manage apps → your app → Credentials. The app needs the products Login Kit (platform Desktop) and Content Posting API, and the scopes user.info.basic and video.upload (posting directly also needs video.publish)."],
      ["tiktok.client_secret", "Client secret", "password", {}, "Stored only on this PC, never shown again."],
      ["tiktok.connect", "", "ttconnect"],
    ]],
    ["How it posts", [
      ["tiktok.direct", "Post straight to TikTok", "bool", {}, "Adds \"Post directly\" beside the draft in a video's TikTok box. Turn it on only when your TikTok app has Direct Post and the scope video.publish (in Sandbox or approved), else TikTok refuses the whole sign-in. Then save and press 🔑 Connect TikTok again. Until TikTok has audited your app, it only takes direct posts from a private account, as \"Only me\". Auto-made videos and Post everywhere still make drafts."],
      ["tiktok.post_note", "", "note", {}, "🎵 TikTok on a video sends it to your TikTok inbox as a draft: TikTok shows a notification in the app, and there you add the caption (the studio gives you one to copy), pick a sound and post it. TikTok lets 5 drafts wait in the inbox per day. Until TikTok approves your app it runs in Sandbox mode: only the accounts added as target users in the sandbox can connect - the drafts still arrive in your real app. Once connected, TikTok leaves the Postiz drafts box."],
    ]],
  ]],
  youtube: ["▶ YouTube", [
    ["Your channel", [
      ["youtube.channel_id", "YouTube channel id", "text", {}, "Starts with UC. YouTube Studio → Settings → Channel → Advanced settings. Filled in by itself when you connect. Stats also uses the YouTube API key from 💡 Ideas & fact check (public numbers: views, likes, comments, subscribers)."],
      ["youtube.client_id", "Google OAuth client id", "text", {}, "Google Cloud → your project → APIs & Services → Credentials → your OAuth client (Desktop app). The project needs YouTube Data API v3 (and YouTube Analytics API for retention numbers) enabled."],
      ["youtube.client_secret", "Google OAuth client secret", "password", {}, "Stored only on this PC, never shown again."],
      ["youtube.connect", "", "ytconnect"],
    ]],
    ["▶ Uploading (the Videos page's ▶ YouTube button)", [
      ["youtube.privacy", "Who can see new uploads", "select", { options: ["public", "unlisted", "private"], labels: { public: "Public", unlisted: "Unlisted (only with the link)", private: "Private (only me)" } }, "Changeable in the upload box each time."],
      ["youtube.made_for_kids", "Made for kids", "bool", {}, "YouTube's rule for videos aimed at children (comments off, no personalised ads). Your videos are for adults - leave it off."],
      ["youtube.category", "Category", "select", { options: ["24", "1", "23", "27", "28", "22", "20"], labels: { 24: "Entertainment", 1: "Film & Animation", 23: "Comedy", 27: "Education", 28: "Science & Tech", 22: "People & Blogs", 20: "Gaming" } }],
      ["youtube.first_comment", "Add a first comment", "bool", {}, "The AI's question to the viewers, posted under the video."],
      ["youtube.discord", "💬 Post the link on Discord", "bool", {}, "After each upload (now or from the 📅 Calendar) the link + a short AI message go to a Discord channel. Untick it in the upload box for one video. Private videos aren't announced."],
      ["youtube.discord_webhook", "  ↳ Discord webhook URL", "password", {}, "Discord: Server settings → Integrations → Webhooks → New Webhook → pick the channel → Copy Webhook URL. 💾 Save, then send a test."],
      ["youtube.discordtest", "", "ytdiscord"],
      ["youtube.cover", "Cover", "select", { options: ["a", "b", "off"], labels: { a: "Cover A (the picture with the title)", b: "Cover B", off: "YouTube picks a frame" } }, "Needs a verified channel (youtube.com/verify); Shorts often show a frame anyway."],
      ["youtube.post_note", "", "note", {}, "A vertical video up to 3 minutes becomes a Short by itself. YouTube allows about 6 uploads a day from apps like this one. Titles, descriptions and tags use the Postiz hashtag settings. Once connected, YouTube leaves the Postiz drafts box."],
    ]],
  ]],
  phone: ["📱 Phone & PIN", [
    ["Access", [
      ["server.pin", "PIN for other devices", "text", { placeholder: "e.g. 2468 (empty = no PIN)" }, "Phones and tablets must enter this once. This PC never needs it."],
    ]],
  ]],
  examples: ["✍ Example scripts", null],
  maintenance: ["🛠 Maintenance", null],
};
// the left-hand menu: tabs in groups
const S_NAV = [
  ["Your videos", ["look", "captions", "overlays", "sound", "voice", "output", "brainrot"]],
  ["Making videos", ["examples", "sets", "ideas", "auto", "gameplay", "gaming"]],
  ["AI & services", ["ai", "cloud", "comfy", "posting", "instagram", "facebook", "youtube", "tiktok"]],
  ["This app", ["phone", "maintenance"]],
];
// one line under each tab's heading
const S_INFO = {
  look: "How the picture looks: pixels, colour and the retro effects. Pick a preset to start from.",
  captions: "The words on screen while she talks, and the title card at the start.",
  overlays: "Game-style extras the script can ask for: meters, counters, HP bars, signs, bubbles.",
  sound: "Pauses around her lines, music, sound effects and her little reaction sounds.",
  voice: "The voice for characters that don't have their own.",
  output: "The finished video file, its language, and your watermark and end card.",
  brainrot: "Fast, chaotic videos built from your own word bank (switch it on with 🧠 on the Create page).",
  sets: "How new places and props are made, and what happens in her room.",
  ideas: "Where the Ideas page finds trending topics, and the fact check for fact videos.",
  auto: "Let the studio make videos by itself: whenever the switch is on and nothing else is running, or once a week.",
  gameplay: "Where the Gameplay page finds the games you recorded with Steam.",
  gaming: "Pause the whole studio while you play, so games get the full PC.",
  ai: "Which AI writes and checks things, and the Ollama servers it uses.",
  cloud: "Online AI models through OpenRouter - usually smarter, paid per use.",
  comfy: "ComfyUI draws textures, props and pictures, makes music and real 3D models.",
  posting: "Send finished videos to Postiz as drafts, and share links through Zipline.",
  instagram: "Your Instagram account straight from its API: numbers for Stats, and DMs for people who comment your video's keyword.",
  facebook: "Post finished videos to your Facebook Page (video posts or Reels), now or on the 📅 Calendar.",
  youtube: "Upload finished videos to your YouTube channel as Shorts, now or on the 📅 Calendar - and its numbers for 📊 Stats.",
  tiktok: "Send finished videos to your TikTok inbox as drafts, now or on the 📅 Calendar, or post one directly after you approved it.",
  phone: "Use the studio from your phone or another computer on your Wi-Fi.",
  maintenance: "Free up disk space, update or restart the app, test the connections, reset settings.",
  examples: "Scripts the AI writer imitates: for each new video it's shown the two closest ones (same kind first). Polish your best past scripts here - voice, rhythm and line length matter more than rules. With 🧠 Learning on, videos made without you may see your best-scoring scripts too, once four of that kind fit; yours of the same kind come first.",
};
let S_TAB = ({ stats: "youtube" })[localStorage.getItem("lp_stab")] || localStorage.getItem("lp_stab") || "look";   // the old 📊 Stats accounts tab is ▶ YouTube now
let S_Q = "";                 // the "Find a setting" box
let S_DIRTY = false;          // changes not saved yet
let S_NOW = {}, S_WAS = {};   // the settings as the page shows them, and as they were when it was opened or last saved
let S_EPS = [];               // rendered episodes for "Preview the look"
const S_PREVIEW_TABS = ["look", "captions", "overlays", "output"];
const getPath = (o, p) => p.split(".").reduce((a, k) => (a == null ? a : a[k]), o);
const setPath = (o, p, v) => { const ks = p.split("."); const last = ks.pop(); ks.reduce((a, k) => (a[k] ??= {}), o)[last] = v; };

async function pageSettings() {
  const st = await api("GET", "/api/settings");
  S_EPS = (await api("GET", "/api/episodes")).filter((e) => e.video);
  if (!S_TABS[S_TAB]) S_TAB = "look";
  app.innerHTML = `<div class="s-wrap">
    <nav class="s-nav" aria-label="Settings sections">
      <div class="s-search"><span aria-hidden="true">🔎</span><input id="s-q" type="search" placeholder="Find a setting…" autocomplete="off" value="${esc(S_Q)}"></div>
      <select id="s-pick" class="s-pick" aria-label="Settings section">${S_NAV.map(([g, ks]) => `<optgroup label="${esc(g)}">${ks.map((k) => `<option value="${k}">${esc(S_TABS[k][0])}</option>`).join("")}</optgroup>`).join("")}</select>
      <div class="s-navlist">${S_NAV.map(([g, ks]) => `<div class="s-navgroup"><div class="s-navlabel">${esc(g)}</div>
        ${ks.map((k) => `<button type="button" class="s-navbtn" data-stab="${k}">${esc(S_TABS[k][0])}</button>`).join("")}</div>`).join("")}</div>
    </nav>
    <div class="s-main"><div id="s-body"></div>
      <div class="s-savebar" id="s-savebar"><span class="s-state" id="s-state"></span><button class="primary" id="s-save">💾 Save settings</button></div>
    </div></div>`;
  const showTab = (k) => {
    S_TAB = k; S_Q = ""; $("#s-q").value = "";
    localStorage.setItem("lp_stab", k);
    settingsNav(); drawSettingsTab(st); window.scrollTo({ top: 0 });
  };
  $$("[data-stab]").forEach((b) => b.onclick = () => showTab(b.dataset.stab));
  $("#s-pick").onchange = (e) => showTab(e.target.value);
  $("#s-q").oninput = (e) => { S_Q = e.target.value.trim(); settingsNav(); drawSettingsTab(st); };
  $("#s-save").onclick = guard(async () => { await saveSettings(st); toast("Settings saved"); });
  S_NOW = st; S_WAS = JSON.parse(JSON.stringify(st));
  settingsDirty();
  UNSAVED = () => !!$("#s-savebar") && (S_DIRTY || !!$("#s-examples[data-dirty]"));
  settingsNav();
  drawSettingsTab(st);
}

function settingsNav() {
  $$("[data-stab]").forEach((b) => b.classList.toggle("on", !S_Q && b.dataset.stab === S_TAB));
  const pick = $("#s-pick");
  if (pick) pick.value = S_TAB;
  const bar = $("#s-savebar");
  if (bar) bar.hidden = (S_TAB === "maintenance" || S_TAB === "examples") && !S_Q;   // they save themselves
}

function settingsChanges() {
  S_WAS.idle = { ...(S_WAS.idle || {}), on: S_NOW.idle?.on };          // the 🌙 switch saves itself
  return changesOf(S_WAS, S_NOW);
}
function settingsDirty() {
  const on = S_DIRTY = Object.keys(settingsChanges()).length > 0;
  const bar = $("#s-savebar"), state = $("#s-state");
  if (!bar) return;
  bar.classList.toggle("dirty", on);
  state.textContent = on ? "● Unsaved changes" : "✓ All changes saved";
}

async function saveSettings(st) {             // only what was changed here: something else may have been saved elsewhere meanwhile
  const now = JSON.parse(JSON.stringify(st));
  META.settings = await api("PUT", "/api/settings", settingsChanges());
  S_WAS = now;
  settingsDirty();
  document.dispatchEvent(new Event("settings-saved"));
}

// every tab's rows whose name, help or group has all the typed words
function settingsSearch() {
  const words = S_Q.toLowerCase().split(/\s+/).filter(Boolean), out = [];
  for (const [k, [tl, groups]] of Object.entries(S_TABS)) {
    for (const [g, rows] of groups || []) {
      const hit = rows.filter(([, label, type, , help]) => label && type !== "note"
        && words.every((w) => `${label} ${help || ""} ${g} ${tl}`.toLowerCase().includes(w)));
      if (hit.length) out.push([g, hit, k]);
    }
  }
  return out;
}

function previewPanel() {
  return `<div class="panel"><h3>Try it on a video</h3>
    <p class="muted small" style="margin-top:0">Saves, then re-applies the look, captions and branding to a video you've already rendered (fast - no 3D render). Render size and frame rate need a full render.</p>
    <label>Video<select id="s-ep">${S_EPS.map((e) => `<option value="${esc(e.id)}">${esc(e.title || e.id)}</option>`).join("")}</select></label>
    <div class="btns"><button id="s-preview" ${S_EPS.length ? "" : "disabled"}>▶ Preview</button></div>
    <div id="s-job"></div><div id="s-result" style="margin-top:10px"></div></div>`;
}
function bindPreview(st) {
  $("#s-preview").onclick = guard(async () => {
    await saveSettings(st);
    const job = await api("POST", "/api/render", { id: $("#s-ep").value, reuse_frames: true });
    watchJob(job, $("#s-job"), (j) => {
      if (j.status === "done" && $("#s-result")) $("#s-result").innerHTML = `<video class="preview" src="${esc(j.result.video)}?t=${Date.now()}" controls autoplay muted playsinline></video>`;
    });
  });
}

function maintenanceHtml() {
  return `<div class="panel"><h3>Free up disk space</h3><div id="s-disk" class="small"><span class="muted">Measuring…</span></div></div>
    <div class="s-maint">
      <div class="panel"><h3>Restart the app</h3>
        <p class="muted small">Starts the app again with the same settings and loads new code. Anything still running stops.</p>
        <button id="s-restart">🔄 Restart the app</button><div id="s-restart-msg" class="muted small" style="margin-top:6px"></div></div>
      <div class="panel"><h3>Update the app</h3>
        <div id="s-upd" class="small" aria-live="polite"></div>
        <div class="btns" style="margin:8px 0 0"><button id="s-upd-go" disabled>⬇ Update and restart</button><button id="s-upd-check">🔄 Check again</button></div>
        <div id="s-upd-msg" class="muted small" style="margin-top:6px" aria-live="polite"></div></div>
      <div class="panel"><h3>Test the connections</h3>
        <p class="muted small">Saves first, then asks each service if it answers. The status dot at the top checks everything.</p>
        <div class="btns" style="margin:0"><button id="t-ollama">🖥 Test Ollama</button><button id="t-comfy">🖼 Check ComfyUI</button></div>
        <div id="t-out" class="small" style="margin-top:8px"></div></div>
    </div>
    <div class="panel s-danger"><h3>Reset to defaults</h3>
      <p class="muted small">Every setting goes back to its default. Your logins, keys and accounts, the AI server addresses, your active character and the phone PIN stay.</p>
      <button id="s-reset" class="danger">↩ Reset all settings</button></div>`;
}
async function reloadWhenBack(msg) {
  await new Promise((res) => setTimeout(res, 3000));     // give the old copy time to stop
  for (let i = 0; i < 60; i++) {
    try { const m = await fetch("/api/meta", { cache: "no-store" }); if (m.ok) { location.reload(); return; } } catch { /* not back yet */ }
    await new Promise((res) => setTimeout(res, 1000));
  }
  msg.textContent = "The app didn't come back - start it again by hand (start-studio.bat).";
}
async function drawUpdate() {
  const box = $("#s-upd"), go = $("#s-upd-go"), again = $("#s-upd-check");
  go.disabled = again.disabled = true;
  box.innerHTML = `<span class="muted">Looking for updates…</span>`;
  try {
    const u = await api("GET", "/api/server/update");
    const more = u.behind - u.changes.length;
    box.innerHTML = (u.behind ? `<details><summary>${u.behind} update${u.behind > 1 ? "s" : ""} waiting</summary>
        <ul style="margin:6px 0;padding-left:18px;overflow-wrap:anywhere">${u.changes.map((c) => `<li>${esc(c)}</li>`).join("")}${more ? `<li class="muted">and ${more} more</li>` : ""}</ul></details>`
        : u.reason || u.restart ? "" : "You have the newest version.")
      + (u.restart ? `<div>A newer version is already in the folder - restart the app to load it.</div>` : "")
      + (u.reason ? `<div class="err" style="overflow-wrap:anywhere">Can't update: ${esc(u.reason)}</div>` : "")
      + (u.commit ? `<div class="muted mono">${esc(u.branch)} ${esc(u.commit)}</div>` : "");
    go.disabled = !u.behind || !!u.reason;
  } catch (e) { box.innerHTML = `<span class="err">${esc(e.message)}</span>`; }
  again.disabled = false;
}
function bindMaintenance(st) {
  drawDisk();
  drawUpdate();
  $("#s-upd-check").onclick = drawUpdate;
  $("#s-upd-go").onclick = guard(async () => {
    const msg = $("#s-upd-msg"), go = $("#s-upd-go"), again = $("#s-upd-check");
    if (!(await uiConfirm("Gets the newest version and restarts the app. Your videos, characters and settings stay as they are.", { title: "Update and restart", ok: "⬇ Update and restart" }))) return;
    const run = (body) => { msg.textContent = "Updating…"; return api("POST", "/api/server/update", body); };
    go.disabled = again.disabled = true;
    let r;
    try {
      try { r = await run({}); }
      catch (e) {
        if (e.status !== 409) throw e;             // 409 = jobs still running: ask before stopping them
        msg.textContent = "";
        if (!(await uiConfirm(e.message, { title: "Update and restart", ok: "Restart anyway", danger: true }))) { go.disabled = again.disabled = false; return; }
        r = await run({ force: true });
      }
    } catch (e) {
      msg.textContent = e.message;
      await drawUpdate();                          // the same reason is in the box now: not twice
      if ($("#s-upd")?.textContent.includes(e.message)) msg.textContent = "";
      return;
    }
    if (!r.updated && !r.restarting) { msg.textContent = ""; drawUpdate(); return; }     // it says what's there
    msg.textContent = "Updated. Restarting… this page reloads when the app is back.";
    await reloadWhenBack(msg);
  });
  $("#s-restart").onclick = guard(async () => {
    const msg = $("#s-restart-msg");
    try { await api("POST", "/api/server/restart", {}); }
    catch (e) {                                    // jobs still running: ask before stopping them
      if (!(await uiConfirm(`${e.message}`, { title: "Restart the app", ok: "Restart anyway", danger: true }))) return;
      await api("POST", "/api/server/restart", { force: true });
    }
    msg.textContent = "Restarting… this page reloads when the app is back.";
    await reloadWhenBack(msg);
  });
  $("#s-reset").onclick = guard(async () => {
    if (!(await uiConfirm("Every setting goes back to its default. Auto-make and the Instagram auto-reply are switched off.\n\nThis stays: your active character, the phone PIN, the logins, keys and accounts of Instagram, Facebook, YouTube, TikTok, OpenRouter, Postiz, Zipline and the idea sources, the AI server addresses, and everything you made.\n\nA copy of your settings as they are now is kept first.", { title: "Reset ALL settings?", ok: "Reset everything", danger: true }))) return;
    const r = await api("POST", "/api/settings/reset");
    META.settings = r.settings;
    toast(r.backup ? `Defaults restored. Your old settings are in ${r.backup}` : "Defaults restored");
    refreshIdle();
    pageSettings();
  });
}
const DISK_ACTION = { delete: ["🗑 Delete", "Delete these for good?"], trash: ["Move to trash", "Move these to the trash?"],
  empty: ["🗑 Empty the trash", "Empty every trash folder for good?"] };
const DISK_GROUPS = { frames: "Render work files", old: "↳ only older videos", leftover: "↳ only videos you removed", logs: "Old logs", previous: "Earlier versions of videos", posting: "Copies made for posting", recordings: "Gameplay recordings", trash: "Trash folders",
  generated: "Everything the AI made", tts: "Voice cache", videos: "Finished videos" };      // storage_web.GROUPS
async function drawDisk() {
  const box = $("#s-disk");
  if (!box) return;
  box.innerHTML = Object.entries(DISK_GROUPS).map(([key, name]) => `<div data-disk="${key}" style="padding:6px 0;border-bottom:1px dashed var(--line)">
      <div style="display:flex;gap:8px"><b style="flex:1">${name}</b><span class="muted">Counting…</span></div></div>`).join("")
    + `<p class="muted" data-disktotal style="margin:6px 0 0">Total: still counting…</p>`;
  const total = $("[data-disktotal]", box);
  // each group by itself: the render frames can be millions of files, the others are there at once
  const sizes = await Promise.all($$("[data-disk]", box).map(async (row) => {
    try { const g = await api("GET", `/api/storage/${row.dataset.disk}`); diskRow(row, g); return g.part ? 0 : g.bytes; }
    catch (e) { row.innerHTML = `<b>${DISK_GROUPS[row.dataset.disk]}</b> <span class="err">${esc(e.message)}</span>`; return null; }
  }));
  total.textContent = sizes.includes(null) ? "Total: not everything could be counted" : `Total: ${fmtBytes(sizes.reduce((a, b) => a + b, 0))}`;
}
function diskRow(row, g) {
  row.innerHTML = `<div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap"><b style="flex:1">${esc(g.label)}</b>
        <span class="mono">${fmtBytes(g.bytes)}</span>
        ${g.action && g.bytes ? `<button data-clean="${g.key}" class="${g.action === "trash" ? "" : "danger"}">${DISK_ACTION[g.action][0]}</button>` : ""}</div>
      <div class="muted">${esc(g.note)}${(g.parts || []).length ? "<br>" + g.parts.map((p) => `${esc(p.path)}: ${fmtBytes(p.bytes)}`).join(" · ") : ""}</div>`;
  $$("[data-clean]", row).forEach((b) => b.onclick = guard(async () => {
    if (!(await uiConfirm(`${g.label}: ${fmtBytes(g.bytes)} (${g.files} files).\n\n${g.note}`,
      { title: DISK_ACTION[g.action][1], ok: DISK_ACTION[g.action][0], danger: g.action !== "trash" }))) return;
    const r = await busy(b, "Working…", () => api("POST", "/api/storage/clean", { what: g.key }));
    toast(g.action === "trash" ? "Moved to the trash" : `Freed ${fmtBytes(r.freed)}`);
    drawDisk();
  }));
}

function phoneHelp() {
  const n = META.network || {};
  const urls = (n.urls || []).map((u) => `<code style="font-size:15px">${esc(u)}</code>`).join("<br>");
  return `<div class="panel"><h3>Use it on your phone</h3>
    ${n.lan ? `<p>On your phone (same Wi-Fi), open:<br>${urls || "<span class='warn'>no network address found</span>"}</p>`
            : `<p class="warn">The app is only open to this PC right now. Start it with <code>python web/server.py --lan</code> to reach it from your phone.</p>`}
    <h3 style="margin-top:14px">Add it to your home screen (iPhone)</h3>
    <ol class="small" style="padding-left:18px;margin:0;line-height:1.7">
      <li>Open the address above in <b>Safari</b>.</li>
      <li>Tap the <b>Share</b> button (square with an arrow).</li>
      <li>Choose <b>Add to Home Screen</b> → <b>Add</b>.</li>
      <li>It opens full screen with the Low Poly icon, like an app.</li></ol>
    <p class="muted small" style="margin-top:10px">Android/Chrome: menu ⋮ → <b>Add to Home screen</b> / <b>Install app</b>.
      If the phone can't connect, allow Python through the Windows firewall for this network (see the README).</p></div>`;
}

function drawSettingsTab(st) {
  const body = $("#s-body");
  // the method in auto-make (autopick.wants_method): after your "Good method video" approvals, about half of them
  if (S_TAB === "auto" && !S_Q) api("GET", "/api/method").then((m) => { const el = $("#method-gate", body); if (el) el.textContent = m.ready
    ? `Uses the method for about half of them (${m.approved} method videos approved), spread over its stagings: Desk only for ideas with a page whose numbers she says. Mystery stories and yes-or-no questions get a Case File by themselves.`
    : `Uses the method after ${m.needed} approved method videos (${m.approved} so far): the "Good method video" button on a video.`; }, () => {});
  if (S_TAB === "auto" && !S_Q) refreshIdle().then(() => { if (IDLE) { st.idle = { ...(st.idle || {}), on: IDLE.on }; const sw = $('[data-key="idle.on"]', body); if (sw) { sw.checked = IDLE.on; sw.closest(".switch").querySelector(".sw-word").textContent = IDLE.on ? "ON" : "OFF"; } } });
  const row = ([key, label, type, o = {}, help]) => {
    if (type === "note") return `<p class="muted small">${esc(help)}</p>`;
    const v = getPath(st, key);
    let input = "", val = "";
    const opts = typeof o.options === "function" ? o.options() : o.options;
    if (type === "range") { input = `<input type="range" data-key="${key}" min="${o.min}" max="${o.max}" step="${o.step}" value="${v}">`; val = `<span class="val mono">${v}</span>`; }
    else if (type === "bool") input = `<label class="switch sm"><input type="checkbox" data-key="${key}" ${v ? "checked" : ""}><span class="sw"></span><b class="sw-word">${v ? "ON" : "OFF"}</b></label>`;
    else if (type === "switch") input = `<label class="switch"><input type="checkbox" data-key="${key}" data-now="1" ${v ? "checked" : ""}><span class="sw"></span><b class="sw-word">${v ? "ON" : "OFF"}</b></label>`;
    else if (type === "aisummary") return `<div id="ai-summary" class="idle-live small">${aiSummary(st)}</div>`;
    else if (type === "orcheck") return `<div class="row small" style="gap:8px;align-items:center;margin:4px 0 8px"><span id="or-check" class="muted">…</span><button type="button" id="or-recheck" class="ghost small" title="Check the key again">🔄</button></div>`;
    else if (type === "ormodel") input = `<div class="or-pick"><input type="search" class="or-q" placeholder="🔎 search, e.g. gemini, claude, free" style="margin-bottom:4px">
        <select data-key="${key}" data-async="ormodel" ${o.vision ? 'data-vision="1"' : ""} data-first="${esc(o.first || "")}"><option value="${esc(v)}">${esc(v || o.first || "Pick a model")}</option></select>
        <div class="or-info muted small" style="margin-top:4px"></div></div>`;
    else if (type === "igcheck") return `<div class="row small" style="gap:8px;align-items:center;margin:4px 0 8px"><span id="ig-check" class="muted">…</span><button type="button" id="ig-recheck" class="ghost small" title="Check again">🔄</button></div>`;
    else if (type === "igsongs") return `<div class="small" id="ig-songs" style="margin:4px 0 12px"></div>`;
    else if (type === "igstatus") return `<div class="small" style="margin:4px 0 8px"><div id="ig-status" class="muted">…</div><div class="btns" style="margin:6px 0 0"><button type="button" id="ig-run" class="ghost small">▶ Check comments now</button>
      <button type="button" id="ig-retry" class="ghost small" title="Keyword comments whose DM failed get another go now">🔁 Retry failed DMs</button>
      <button type="button" id="ig-forget" class="ghost small" title="Someone asked for their data to be deleted (your privacy policy)">🗑 Delete someone's data</button></div>
      <div class="muted small" style="margin-top:4px">Records of answered comments are deleted after 90 days by themselves.</div></div>`;
    else if (type === "fbpage") input = `<div><select id="fb-page" data-fbpage><option value="${esc(v || "")}">${esc(getPath(st, "facebook.page_name") || v || "Checking your token…")}</option></select>
        <div class="row small" style="gap:8px;align-items:center;margin-top:4px"><span id="fb-check" class="muted">…</span><button type="button" id="fb-recheck" class="ghost small" title="Check again">🔄</button></div></div>`;
    else if (type === "ytdiscord") return `<div class="small" style="margin:4px 0 8px"><button type="button" id="yt-dctest" class="small">📨 Send a test message</button> <span id="yt-dcline" class="muted"></span></div>`;
    else if (type === "ytconnect") return `<div class="small" style="margin:4px 0 8px"><div class="row" style="gap:8px;align-items:center"><span id="yt-check" class="muted">…</span><button type="button" id="yt-recheck" class="ghost small" title="Check again">🔄</button></div>
      <div class="btns" style="margin:6px 0 0"><button type="button" id="yt-connect" class="small">🔑 Connect YouTube</button></div>
      <div class="muted small" style="margin-top:4px">Do this on the PC the studio runs on: Google sends you back to it (127.0.0.1). 💾 Save the client id and secret first.</div></div>`;
    else if (type === "ttconnect") return `<div class="small" style="margin:4px 0 8px"><div class="row" style="gap:8px;align-items:center"><span id="tt-check" class="muted">…</span><button type="button" id="tt-recheck" class="ghost small" title="Check again">🔄</button></div>
      <div class="btns" style="margin:6px 0 0"><button type="button" id="tt-connect" class="small">🔑 Connect TikTok</button><button type="button" id="tt-disconnect" class="ghost small" title="Forget the TikTok login (TikTok is asked to remove the studio's access too) - then 🔑 Connect TikTok again">🔌 Disconnect</button></div>
      <div class="muted small" style="margin-top:4px">Do this on the PC the studio runs on: TikTok sends you back to it. In your TikTok app's Login Kit settings, add this redirect URI exactly: <code id="tt-redirect">…</code>. 💾 Save the client key and secret first.</div></div>`;
    else if (type === "zipcheck") return `<div class="row small" style="gap:8px;align-items:center;margin:4px 0 8px"><span id="zip-check" class="muted">…</span><button type="button" id="zip-recheck" class="ghost small" title="Check again">🔄</button></div>`;
    else if (type === "petpreview") return `<div class="pet-prev"><svg id="pet-svg" viewBox="-0.3 -0.56 0.6 0.6" width="180" height="180"></svg><p class="muted small" style="margin:0">Her cat from the front - the colours change as you pick them. Save to use it in the next video.</p></div>`;
    else if (type === "methodgate") return `<div id="method-gate" class="muted small"></div>`;
    else if (type === "gamelive") return `<div id="game-live" class="idle-live small">${gameText(IDLE)}</div>`;
    else if (type === "gameswitch") input = `<label class="switch"><input type="checkbox" id="game-switch" ${IDLE?.gaming?.on ? "checked" : ""}><span class="sw"></span><b class="sw-word">${IDLE?.gaming?.on ? "ON" : "OFF"}</b></label>`;
    else if (type === "idlelive") return `<div id="idle-live" class="idle-live small">${idleText(IDLE)}</div>`;
    else if (type === "select") input = `<select data-key="${key}">${options(opts.map(String), String(v), (typeof o.labels === "function" ? o.labels() : o.labels) || {})}</select>`;
    else if (type === "text") input = `<input type="text" data-key="${key}" value="${esc(v)}" placeholder="${esc(o.placeholder || "")}">`;
    else if (type === "password") input = `<input type="password" data-key="${key}" value="${esc(v || "")}" autocomplete="off" placeholder="${v ? "" : "paste your key"}">${v === "__saved__" ? '<span class="pill ok">saved</span>' : ""}`;
    else if (type === "color") { input = `<input type="color" data-key="${key}" value="${esc(v)}">`; val = `<span class="val mono">${esc(v)}</span>`; }
    else if (type === "font") input = `<input type="text" data-key="${key}" list="font-list" value="${esc(v)}"><datalist id="font-list"></datalist>`;
    else if (type === "music") input = `<select data-key="${key}" data-async="music"><option value="${esc(v)}">${esc(v || "None")}</option></select>`;
    else if (type === "ollama") input = `<select data-key="${key}" data-async="ollama"><option>${esc(v)}</option></select>`;
    else if (type === "ollamapick") input = `<div class="om-pick"><div class="row" style="gap:6px;align-items:center">
        <select data-key="${key}" data-async="ollamapick" data-from="${esc(o.from)}" ${o.big ? 'data-big="1"' : ""} data-first="${esc(o.first || "")}" style="flex:1"><option value="${esc(v)}">${esc(v || o.first || "")}</option></select>
        <button type="button" class="om-refresh" title="Look again at the server's models">🔄</button></div><div class="om-status small" style="margin-top:4px"></div></div>`;
    else if (type === "comfyckpt") input = `<select data-key="${key}" data-async="ckpt"><option value="${esc(v)}">${esc(v || "First available")}</option></select>`;
    else if (type === "list") input = `<textarea data-key="${key}" data-list="1" rows="6">${esc((v || []).join("\n"))}</textarea>`;
    else if (type === "triple") input = `<div class="triple">${[0, 1, 2].map((i) => `<input type="number" data-key="${key}" data-idx="${i}" min="${o.min}" max="${o.max}" step="${o.step}" value="${v[i]}">`).join("")}</div>`;
    const sub = label.startsWith("  ↳ "), name = sub ? label.slice(4) : label;
    const wide = ["list", "ormodel", "ollamapick"].includes(type);
    return `<div class="srow${sub ? " sub" : ""}${wide ? " wide" : ""}"><div class="s-lab"><label>${esc(name)}</label>${help ? `<div class="help">${esc(help)}</div>` : ""}</div>
      <div class="s-ctl">${input}${val}</div></div>`;
  };
  const group = ([g, rows, tab]) => `<div class="panel s-group"><h3>${tab ? `<button type="button" class="s-jump" data-jump="${tab}">${esc(S_TABS[tab][0])}</button> › ` : ""}${esc(g)}</h3>${rows.map(row).join("")}</div>`;
  let html;
  if (S_Q) {
    const found = settingsSearch(), n = found.reduce((a, [, r]) => a + r.length, 0);
    html = `<div class="s-head"><h2>🔎 “${esc(S_Q)}”</h2><p class="muted">${n ? `${n} matching setting${n === 1 ? "" : "s"} - tap a section's name to open it.` : "Nothing matches - try another word."}</p></div>`
      + found.map(group).join("");
  } else {
    const [label, groups] = S_TABS[S_TAB];
    const head = `<div class="s-head"><h2>${esc(label)}</h2><p class="muted">${esc(S_INFO[S_TAB] || "")}</p></div>`;
    if (S_TAB === "examples") {
      body.innerHTML = head + `<div id="s-examples"><p class="muted">Loading...</p></div>`;
      examplesEditor($("#s-examples"));
      return;
    }
    if (S_TAB === "voice") {   // default voice
      body.innerHTML = head + `<div class="panel"><div id="s-voice"></div></div>`;
      voiceEditor($("#s-voice"), st.voice, () => settingsDirty());
      return;
    }
    const main = S_TAB === "maintenance" ? maintenanceHtml()
      : (S_TAB === "look" ? `<div class="panel"><h3>Presets</h3><div class="look-cards">${Object.keys(META.presets).map((p) => `<div class="look-card">
            <img src="/static/looks/${p.toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "")}.jpg" alt="${esc(p)}" loading="lazy">
            <b>${esc(p)}</b><button data-preset="${esc(p)}">Use</button>
            <label class="small"><input type="checkbox" data-lrand="${esc(p)}" ${(st.looks_random || []).includes(p) ? "checked" : ""}> 🎲 Random</label></div>`).join("")}</div>
          <p class="muted small" style="margin:0">Use fills in the values below - tweak anything, then Save. Tick 🎲 Random on the looks you like: each new video then gets one of them by chance (none ticked = your look below for every video). Each video can also pick its own look.</p></div>` : "")
        + (groups || []).map(group).join("")
        + (S_TAB === "ai" ? `<div class="panel"><div class="btns" style="margin:0"><button id="t-ollama">🖥 Test Ollama</button></div><div id="t-out" class="small" style="margin-top:8px"></div></div>` : "")
        + (S_TAB === "comfy" ? `<div class="panel"><div class="btns" style="margin:0"><button id="t-comfy">🖼 Check ComfyUI</button></div><div id="t-out" class="small" style="margin-top:8px"></div></div>` : "")
        + (S_TAB === "phone" ? phoneHelp() : "")
        + (S_TAB === "posting" ? `<div class="panel"><h3>Channels</h3><p class="muted small" style="margin-top:0">Tick where drafts should go. Save your address and key first, then load the channels.</p>
          <div class="btns" style="margin:0"><button id="pz-load">🔄 Load channels from Postiz</button></div><div id="pz-chans" style="margin-top:8px"></div></div>` : "");
    html = head + (S_PREVIEW_TABS.includes(S_TAB) ? `<div class="s-cols"><div>${main}</div><aside>${previewPanel()}</aside></div>` : main);
  }
  body.innerHTML = html;
  $$("[data-jump]", body).forEach((b) => b.onclick = () => {
    S_TAB = b.dataset.jump; S_Q = ""; $("#s-q").value = ""; localStorage.setItem("lp_stab", S_TAB);
    settingsNav(); drawSettingsTab(st); window.scrollTo({ top: 0 });
  });

  $$("[data-lrand]", body).forEach((c) => c.onchange = () => {
    const keep = (st.looks_random || []).filter((x) => x !== c.dataset.lrand);
    st.looks_random = c.checked ? [...keep, c.dataset.lrand] : keep;
    settingsDirty();
  });
  const gsw = $("#game-switch", body);
  if (gsw) gsw.onchange = () => setGaming(gsw.checked);
  $$("[data-preset]", body).forEach((b) => b.onclick = () => { st.look = { ...st.look, ...JSON.parse(JSON.stringify(META.presets[b.dataset.preset])) }; settingsDirty(); drawSettingsTab(st); toast(`${b.dataset.preset} applied - Save to keep it`); });
  $$("[data-key]", body).forEach((el) => el.addEventListener(el.tagName === "SELECT" || el.type === "checkbox" ? "change" : "input", () => {
    const key = el.dataset.key;
    let v = el.type === "checkbox" ? el.checked : el.value;
    if (el.dataset.list) v = el.value.split("\n").map((s) => s.trim()).filter(Boolean);     // one per line
    if (el.type === "range" || el.type === "number" || ["render.fps", "comfy.texture_size"].includes(key)) v = Number(v);
    if (el.dataset.idx !== undefined) { const arr = [...getPath(st, key)]; arr[+el.dataset.idx] = v; v = arr; }
    setPath(st, key, v);
    const sww = el.closest(".switch")?.querySelector(".sw-word");
    if (sww) sww.textContent = v ? "ON" : "OFF";
    if (el.dataset.now && key === "idle.on") setIdle(v, el);       // the 🌙 switch: on/off right away, no Save
    else settingsDirty();
    if (/^(ai|openrouter)\./.test(key) && $("#ai-summary")) $("#ai-summary").innerHTML = aiSummary(st);
    if (/^pet\./.test(key)) drawPet(st);
    const val = el.closest(".srow")?.querySelector(".val");
    if (val) val.textContent = el.value;
  }));
  if ($("#pet-svg", body)) drawPet(st);
  // Postiz channels
  const pzl = $("#pz-load", body);
  if (pzl) {
    const draw = (r) => {
      const box = $("#pz-chans", body);
      if (!box) return;                          // the tab was left before Postiz answered
      if (!r.ok) { box.innerHTML = `<p class="small"><span class="pill err">not connected</span> ${esc(r.error || "")}</p>`; return; }
      st.postiz.channels = st.postiz.channels || {};
      box.innerHTML = r.channels.map((c) => {
        const cur = st.postiz.channels[c.id] || {};
        return `<div class="pz-chan"><label class="check"><input type="checkbox" data-pz="${esc(c.id)}" ${cur.enabled ? "checked" : ""} ${c.disabled ? "disabled" : ""}>
          ${c.picture ? `<img src="${esc(c.picture)}" alt="">` : ""} <b>${esc(c.name)}</b> <span class="muted small">${esc(c.identifier)}${c.disabled ? " · disabled in Postiz" : ""}</span></label>
          ${c.platform === "discord" ? `<input type="text" data-pzdc="${esc(c.id)}" placeholder="Discord channel ID (right-click the channel → Copy Channel ID)" value="${esc(cur.discord_channel || "")}">` : ""}</div>`;
      }).join("") || '<p class="muted small">No channels connected in Postiz yet.</p>';
      $$("[data-pz]", box).forEach((cb) => cb.onchange = () => { const k = cb.dataset.pz; st.postiz.channels[k] = { ...(st.postiz.channels[k] || {}), enabled: cb.checked }; settingsDirty(); });
      $$("[data-pzdc]", box).forEach((inp) => inp.oninput = () => { const k = inp.dataset.pzdc; st.postiz.channels[k] = { ...(st.postiz.channels[k] || {}), discord_channel: inp.value.trim() }; settingsDirty(); });
    };
    pzl.onclick = guard(async (e) => busy(e.currentTarget, "Loading…", async () => {
      await saveSettings(st);           // the server needs the address/key to ask Postiz
      draw(await api("GET", "/api/postiz/channels"));
    }));
    if (st.postiz?.url && st.postiz?.api_key) api("GET", "/api/postiz/channels").then(draw);
  }
  // async option lists
  const fl = $("#font-list", body);
  if (fl) api("GET", "/api/fonts").then((fs) => { fl.innerHTML = fs.map((f) => `<option value="${esc(f)}">`).join(""); });
  const ms = $("[data-async=music]", body);
  if (ms) api("GET", "/api/music").then((list) => { ms.innerHTML = `<option value="">None</option>` + options(list.map((m) => m.path), getPath(st, ms.dataset.key), Object.fromEntries(list.map((m) => [m.path, m.name]))); });
  const oms = [...body.querySelectorAll("[data-async=ollama]")];
  if (oms.length) api("GET", "/api/ollama/models").then((r) => {
    if (!r.ok) return;
    for (const om of oms) {
      const first = om.dataset.key === "ollama.model" ? "" : `<option value="">Same as the default model</option>`;
      om.innerHTML = first + options(r.models.map((m) => m.name), getPath(st, om.dataset.key));
    }
  });
  // the models a server already has (the address typed in its box, saved or not), with a plain
  // "connected" / "why not" line under them and 🔄 to look again - for this PC's Ollama and the big model server
  for (const pk of $$("[data-async=ollamapick]", body)) {
    const wrap = pk.closest(".om-pick"), stat = $(".om-status", wrap);
    const load = async () => {
      const cur = pk.value, url = ($(`[data-key="${pk.dataset.from}"]`, body)?.value || "").trim();
      stat.innerHTML = url ? '<span class="muted">Looking…</span>' : '<span class="muted">Type the server&#39;s address above to see its models.</span>';
      if (!url) return;
      const r = await api("GET", `/api/ollama/models${pk.dataset.big ? "/big" : ""}?url=` + encodeURIComponent(url)).catch((e) => ({ ok: false, error: e.message }));
      const names = r.ok ? r.models.map((m) => m.name) : [];
      const extra = cur && !names.includes(cur) ? `<option value="${esc(cur)}" selected>⚠ ${esc(cur)}${r.ok ? " (not on that server)" : ""}</option>` : "";
      pk.innerHTML = (pk.dataset.first ? `<option value="">${esc(pk.dataset.first)}</option>` : "") + extra
        + options(names, cur, Object.fromEntries((r.models || []).map((m) => [m.name, `${m.name}  (${m.params || m.size_gb + " GB"})`])));
      stat.innerHTML = r.ok ? `<span class="ok">✓ Connected - ${names.length} model${names.length === 1 ? "" : "s"}</span>`
        + (extra && r.ok ? ' <span class="err">- pick one of its models</span>' : "")
        : `<span class="err">✗ ${esc(r.error)}</span>`;
    };
    load();
    $(".om-refresh", wrap).onclick = guard(load);
    $(`[data-key="${pk.dataset.from}"]`, body)?.addEventListener("change", load);
  }
  // ☁️ cloud AI: the key's state, and a searchable model list per job (web/cloud_web.py)
  const orCheck = async () => {
    const box = $("#or-check", body);
    if (!box) return;
    box.innerHTML = '<span class="muted">Checking the key…</span>';
    const r = await api("GET", "/api/cloud/check").catch((e) => ({ ok: false, error: e.message }));
    const money = (x) => typeof x === "number" ? "$" + x.toFixed(2) : "";
    const t = r.today || {};
    const todayLine = t.calls || t.limit ? `<br><span class="${t.capped ? "err" : "muted"}">Today: ${money(t.spent || 0)}${t.limit ? ` of ${money(t.limit)}` : ""} · ${t.calls || 0} call${t.calls === 1 ? "" : "s"}${t.estimated ? ` (${t.estimated} estimated)` : ""}${t.capped ? " - limit reached: local AI until midnight" : ""}</span>` : "";
    box.innerHTML = (r.ok ? `<span class="ok">✓ Key works</span> <span class="muted">${esc(r.label || "")} · ${money(r.used)} used in all${r.limit != null ? ` of ${money(r.limit)} limit` : ""}${r.left != null && r.left <= 0.05 ? ' · <b class="err">out of credit</b>' : ""}</span>`
      : `<span class="err">✗ ${esc(r.error)}</span>`) + todayLine;
  };
  if ($("#or-check", body)) { orCheck(); $("#or-recheck", body).onclick = guard(orCheck); document.addEventListener("settings-saved", orCheck, { once: true }); }
  // 🔗 Zipline: does the saved address + token work?
  const zipCheck = async () => {
    const box = $("#zip-check", body);
    if (!box) return;
    box.innerHTML = '<span class="muted">Checking…</span>';
    const r = await api("GET", "/api/zipline/check").catch((e) => ({ ok: false, error: e.message }));
    box.innerHTML = r.ok ? `<span class="ok">✓ Connected as ${esc(r.user)}</span>` : r.off ? '<span class="muted">Not set up - add the address and token, then 💾 Save</span>' : `<span class="err">✗ ${esc(r.error)}</span>`;
  };
  if ($("#zip-check", body)) { zipCheck(); $("#zip-recheck", body).onclick = guard(zipCheck); document.addEventListener("settings-saved", zipCheck, { once: true }); }
  // ▶ YouTube: connected? and 🔑 Connect (Google's consent page in a new tab, back to /api/youtube/callback)
  const ytCheck = async () => {
    const box = $("#yt-check", body);
    if (!box) return;
    box.innerHTML = '<span class="muted">Checking…</span>';
    const r = await api("GET", "/api/youtube/check").catch((e) => ({ ok: false, error: e.message }));
    box.innerHTML = r.ok ? `<span class="ok">✓ Connected to ${esc(r.title)}</span><span class="muted"> · ${r.quota ? `${r.quota.uploads} upload(s) today, room for about ${r.quota.left_uploads} more` : ""}</span>`
      : `<span class="err">✗ ${esc(r.error)}</span>`;
  };
  if ($("#yt-check", body)) {
    ytCheck();
    $("#yt-recheck", body).onclick = guard(ytCheck);
    $("#yt-connect", body).onclick = guard(async () => {
      if (S_DIRTY) throw new Error("💾 Save your changes first, then connect");
      const r = await api("GET", "/api/youtube/connect");
      if (!r.ok) throw new Error(r.error);
      window.open(r.url, "_blank", "noopener");
      toast("Sign in with Google in the new tab, then come back and press 🔄");
    });
    document.addEventListener("settings-saved", ytCheck, { once: true });
  }
  if ($("#yt-dctest", body)) $("#yt-dctest", body).onclick = guard(async () => {
    if (S_DIRTY) throw new Error("💾 Save your changes first, then test");
    const line = $("#yt-dcline", body);
    line.innerHTML = '<span class="muted">Sending…</span>';
    const r = await api("POST", "/api/youtube/discord_test").catch((e) => ({ ok: false, error: e.message }));
    line.innerHTML = r.ok ? '<span class="ok">✓ Sent - look in the channel</span>' : `<span class="err">✗ ${esc(r.error)}</span>`;
  });
  // 🎵 TikTok: connected? and 🔑 Connect (TikTok's consent page in a new tab, back to /api/tiktok/callback/)
  const ttCheck = async () => {
    const box = $("#tt-check", body);
    if (!box) return;
    box.innerHTML = '<span class="muted">Checking…</span>';
    const r = await api("GET", "/api/tiktok/check").catch((e) => ({ ok: false, error: e.message }));
    if (r.redirect && $("#tt-redirect", body)) $("#tt-redirect", body).textContent = r.redirect;
    box.innerHTML = r.ok ? `<span class="ok">✓ Connected to ${esc(r.name)}</span><span class="muted"> · ${r.today || 0} draft(s) sent in the last 24 hours (5 can wait in the inbox)</span>${r.direct ? `<div class="${r.direct_off ? "err" : "ok"}">${r.direct_off ? `✗ Direct posts: ${esc(r.direct_off)}` : "✓ Direct posts allowed"}</div>` : ""}`
      : `<span class="err">✗ ${esc(r.error)}</span>`;
  };
  if ($("#tt-check", body)) {
    ttCheck();
    $("#tt-recheck", body).onclick = guard(ttCheck);
    $("#tt-connect", body).onclick = guard(async () => {
      if (S_DIRTY) throw new Error("💾 Save your changes first, then connect");
      const r = await api("GET", "/api/tiktok/connect");
      if (!r.ok) throw new Error(r.error);
      window.open(r.url, "_blank", "noopener");
      toast("Sign in to TikTok in the new tab, then come back and press 🔄");
    });
    $("#tt-disconnect", body).onclick = guard(async () => {
      if (!await uiConfirm("Disconnect TikTok? The studio forgets the login and TikTok removes its access - press 🔑 Connect TikTok to sign in again.", { title: "Disconnect TikTok", ok: "🔌 Disconnect" })) return;
      const r = await api("POST", "/api/tiktok/disconnect");
      toast(r.revoked ? "Disconnected ✓ (TikTok removed the access too)" : "Disconnected ✓");
      ttCheck();
    });
    document.addEventListener("settings-saved", ttCheck, { once: true });
  }
  // 📘 Facebook: which Pages the token reaches, and the one it posts to
  const fbCheck = async () => {
    const box = $("#fb-check", body), sel = $("#fb-page", body);
    if (!box) return;
    box.innerHTML = '<span class="muted">Checking…</span>';
    const r = await api("GET", "/api/facebook/check").catch((e) => ({ ok: false, error: e.message }));
    const pages = r.pages || [];
    const cur = getPath(st, "facebook.page_id") || "";
    sel.innerHTML = `<option value="">${pages.length === 1 ? "The only Page it reaches" : pages.length ? "Pick your Page" : "No Pages found"}</option>`
      + pages.map((p) => `<option value="${esc(p.id)}" ${p.id === cur ? "selected" : ""}>${esc(p.name)}</option>`).join("")
      + (cur && !pages.some((p) => p.id === cur) ? `<option value="${esc(cur)}" selected>${esc(getPath(st, "facebook.page_name") || cur)}</option>` : "");
    box.innerHTML = r.ok ? `<span class="ok">✓ Posts to ${esc(r.page)}</span>` : `<span class="err">✗ ${esc(r.error)}</span>`;
  };
  if ($("#fb-page", body)) {
    fbCheck();
    $("#fb-recheck", body).onclick = guard(fbCheck);
    $("#fb-page", body).onchange = (e) => {
      const o = e.target.selectedOptions[0];
      setPath(st, "facebook.page_id", e.target.value);
      setPath(st, "facebook.page_name", e.target.value ? o.textContent : "");
      settingsDirty();
    };
    document.addEventListener("settings-saved", fbCheck, { once: true });
  }
  // 📸 Instagram: does the token work, and what has the auto-reply done?
  const igCheck = async () => {
    const box = $("#ig-check", body);
    if (!box) return;
    box.innerHTML = '<span class="muted">Checking…</span>';
    const r = await api("GET", "/api/autoreply/check").catch((e) => ({ ok: false, error: e.message }));
    const day = (t) => new Date(t * 1000).toLocaleDateString([], { day: "numeric", month: "short", year: "numeric" });
    const until = r.never ? "never runs out" : r.expires ? `good until ${r.real ? "" : "about "}${day(r.expires)}` : "";
    const life = !r.ok || !until ? "" : r.never ? ` · ${until}${r.data_expires ? ` (Meta asks you to log in again for data access by ${day(r.data_expires)})` : ""}`
      : r.renewable
      ? ` · ${until}, renewed automatically while the studio runs${r.renewed ? ` (last ${day(r.renewed)})` : ""}`
      : ` · ${until} - add your Meta app id + secret above so the studio can renew it, or make a new one in Meta before then`;
    box.innerHTML = (r.ok ? `<span class="ok">✓ Connected as @${esc(r.user)}</span><span class="muted">${life}</span>`
      : `<span class="err">✗ ${esc(r.error)}</span>`)
      + (r.ok && r.warning ? `<br><span class="err">⚠ ${esc(r.warning)}</span>` : "")
      + (r.ok && r.error ? `<br><span class="err">${esc(r.error)}</span>` : "")
      + (r.ok && r.renewable ? ` <button type="button" id="ig-renew" class="ghost small" title="Renew the token now (an Instagram-login one must be a day old)">🔁 Renew now</button>` : "");
    const rn = $("#ig-renew", body);
    if (rn) rn.onclick = guard(async () => {
      const x = await api("POST", "/api/autoreply/renew");
      toast(x.ok ? `Token renewed - good until ${day(x.expires)}` : `Not renewed: ${x.error}`, !x.ok);
      igCheck();
    });
  };
  const igStatus = async () => {
    const box = $("#ig-status", body);
    if (!box) return;
    const r = await api("GET", "/api/autoreply").catch((e) => ({ error: e.message }));
    if (r.error && !r.last) { box.innerHTML = `<span class="err">${esc(r.error)}</span>`; return; }
    const last = r.last ? `Last check ${esc(new Date(r.last.at * 1000).toLocaleString())}: ${r.last.replied || 0} keyword comment(s) answered${(r.last.errors || []).length ? ` - <span class="err">${esc(r.last.errors[0])}</span>` : ""}${r.last.note ? ` (${esc(r.last.note)})` : ""}.${r.last.unseen ? `<br><span class="err">⚠ Instagram counts ${r.last.unseen} more comment(s) than it lets the studio read - comments from accounts you've restricted (and some Instagram holds back) never reach apps, so they get no DM.</span>` : ""}` : "Not run yet.";
    box.innerHTML = `${r.on ? "🟢 On" : "⚪ Off"} · ${r.videos || 0} video(s) with a keyword · ${r.sent || 0} DM(s) sent in all<br>${last}`;
  };
  if ($("#ig-songs", body)) igSongList($("#ig-songs", body));
  if ($("#ig-check", body)) { igCheck(); $("#ig-recheck", body).onclick = guard(igCheck); document.addEventListener("settings-saved", igCheck, { once: true }); }
  if ($("#ig-retry", body)) $("#ig-retry", body).onclick = guard(async (e) => busy(e.currentTarget, "🔁 Retrying…", async () => {
    const r = await api("POST", "/api/autoreply/retry");
    toast(r.retried ? `Tried ${r.retried} failed DM(s) again - see the line above` : "No failed DMs to retry");
    igStatus();
  }));
  if ($("#ig-forget", body)) $("#ig-forget", body).onclick = guard(async () => {
    const user = await uiPrompt("Delete someone's data", { label: "Their Instagram username", ok: "🗑 Delete" });
    if (!user) return;
    const r = await api("POST", "/api/autoreply/forget", { user });
    toast(`${r.deleted} record(s) of @${user.replace(/^@/, "")} deleted`);
    igStatus();
  });
  if ($("#ig-status", body)) {
    igStatus();
    $("#ig-run", body).onclick = guard(async () => {
      $("#ig-status", body).innerHTML = '<span class="muted">Checking the comments…</span>';
      await api("POST", "/api/autoreply/run").catch((e) => toast(e.message));
      igStatus();
    });
  }
  const orPicks = $$("[data-async=ormodel]", body);
  if (orPicks.length) api("GET", "/api/cloud/models").catch((e) => ({ ok: false, error: e.message, models: [] })).then((r) => {
    for (const sel of orPicks) {
      const wrap = sel.closest(".or-pick"), info = $(".or-info", wrap), q = $(".or-q", wrap);
      const list = (r.models || []).filter((m) => !sel.dataset.vision || m.vision);
      const price = (m) => m.free ? "🆓 free" : m.in == null ? "" : `$${m.in} / $${m.out} per 1M`;
      const label = (m) => `${m.id}  ·  ${price(m)}${m.vision ? "  · 👁" : ""}`;
      const describe = () => {
        const m = list.find((x) => x.id === sel.value);
        info.innerHTML = !r.ok ? `<span class="err">✗ ${esc(r.error)}</span>` : m ? `${esc(m.name)} · ${price(m)}${m.vision ? " · 👁 sees pictures" : ""}${m.context ? ` · ${Math.round(m.context / 1000)}k context` : ""}`
          : sel.value ? `<span class="err">⚠ ${esc(sel.value)} isn't on OpenRouter${sel.dataset.vision ? " (or can't see pictures)" : ""}</span>` : `<span class="muted">${list.length} models</span>`;
      };
      const fill = () => {
        const cur = sel.value, words = q.value.toLowerCase().split(/\s+/).filter(Boolean);
        const hit = list.filter((m) => words.every((w) => (m.id + " " + m.name + (m.free ? " free" : "") + (m.vision ? " vision" : "")).toLowerCase().includes(w)));
        if (cur && !hit.some((m) => m.id === cur)) hit.unshift(list.find((m) => m.id === cur) || { id: cur, name: cur });
        sel.innerHTML = `<option value="">${esc(sel.dataset.first || "Pick a model")}</option>`
          + hit.slice(0, 300).map((m) => `<option value="${esc(m.id)}" ${m.id === cur ? "selected" : ""}>${esc(m.in === undefined ? "⚠ " + m.id : label(m))}</option>`).join("");
        describe();
      };
      fill();
      q.oninput = fill;
      sel.addEventListener("change", describe);
    }
  });
  const ck = $("[data-async=ckpt]", body);
  if (ck) api("GET", "/api/comfy/status").then((r) => { if (r.ok) ck.innerHTML = `<option value="">First available</option>` + options(r.checkpoints, getPath(st, "comfy.checkpoint")); });
  const tOut = $("#t-out", body);
  const tOl = $("#t-ollama", body), tCf = $("#t-comfy", body);
  if (tOl) tOl.onclick = guard(async () => {
    await saveSettings(st);
    const r = await api("GET", "/api/ollama/models");
    tOut.innerHTML = r.ok ? `<span class="ok">✓ Ollama works - ${r.models.length} chat models.</span>` : `<span class="err">✗ ${esc(r.error)}</span>`;
  });
  if (tCf) tCf.onclick = guard(async () => {
    await saveSettings(st);
    const r = await api("GET", "/api/comfy/status");
    tOut.innerHTML = r.ok ? `<span class="ok">✓ ComfyUI works - ${esc((r.devices || []).join(", "))}; ${r.checkpoints.length} checkpoints.</span>` : `<span class="err">✗ ${esc(r.error)}</span> <span class="muted">Start ComfyUI, then check again. Sets still generate fine without it.</span>`;
  });
  if (S_TAB === "maintenance" && !S_Q) bindMaintenance(st);
  if ($("#s-preview", body)) bindPreview(st);
}

/* ---- 🧠 which AI does what (Settings -> 🧠 AI models; the routing itself is llm._chat) */
function aiSummary(st) {
  const a = st.ai || {}, o = st.openrouter || {};
  const local = a.local !== false, cloud = !!a.cloud && !!o.key;
  const jobs = [["text", "✍️ Writing", o.model], ["vision", "👁 Picture checks", o.vision_model], ["design", "🧊 3D design", o.design_model || o.model]];
  if (!local && !a.cloud) return "⚠️ <b>Both are off</b> - no AI: scripts, titles, checks and designs are skipped or must be written by hand.";
  if (a.cloud && !o.key) return "⚠️ Cloud AI is on but has no key yet - paste it below and Save." + (local ? " Until then local AI does everything." : "");
  return jobs.map(([k, name, m]) => {
    const c = cloud && o[k] && m;
    const who = c ? `☁️ cloud (${esc(m)})${local ? ", local if it fails" : ""}` : local ? "🖥 local" : "⚠️ nothing (cloud not set for this, local off)";
    return `${name}: ${who}`;
  }).join("<br>") + '<br><span class="muted">Drawings and voices always run on this PC (ComfyUI, voices).</span>';
}

/* ---- 🌙 idle auto-make (web/server.py idle_info): the top bar's moon while it's on, the Settings switch */
let IDLE = null;
function idleText(i) {
  if (!i) return "";
  if (i.making && !i.gaming?.on) return (i.on ? "🟢 <b>On</b>" : "🟢 <b>Making videos</b> (the switch is off: this round finishes)") + " - making a video now (see the jobs at the top right).";
  if (!i.on) return "⚪ <b>Off</b> - nothing is made by itself.";
  if (i.why === "gaming") return "🟡 <b>On but paused</b> - gaming mode is on. It goes on by itself afterwards.";
  if (i.why === "busy") return "🟢 <b>On</b> - waiting for the job that's running or queued, then it starts the next round.";
  if (i.why === "low disk") return `🟡 <b>On but paused</b> - only ${i.free_gb} GB free on the disk (needs 15 GB). Free up disk space on Settings → 🛠 Maintenance.`;
  if (i.why === "no AI") return "🟡 <b>On but paused</b> - no AI can write scripts right now. Start Ollama on this PC, or check the writing model on Settings → 🧠 AI models: it goes on by itself.";
  return "🟢 <b>On</b> - starting a video within a minute.";
}
function drawIdle() {
  const pill = document.getElementById("idle-pill");
  if (pill) {
    pill.hidden = !(IDLE && IDLE.on);
    if (IDLE && IDLE.on) {
      const paused = ["low disk", "no AI", "gaming"].includes(IDLE.why);
      pill.className = "idle-pill " + (IDLE.why === "gaming" ? "paused" : IDLE.making || IDLE.why === "" ? "making" : paused ? "paused" : "waiting");
      pill.title = "Auto-make is ON - " + idleText(IDLE).replace(/<[^>]+>/g, "").replace(/^\S+\s+On( but paused)? - /, "") + " (click for the switch)";
      pill.querySelector("span").textContent = IDLE.why === "gaming" ? "paused" : IDLE.making ? "making" : paused ? "paused" : "auto";
    }
  }
  const live = document.getElementById("idle-live");
  if (live) live.innerHTML = idleText(IDLE);
  drawGaming();
}
/* ---- 🎮 gaming mode (web/gaming.py): the top bar's pill while it's on, the Settings switch */
function gameText(i) {
  const g = i?.gaming;
  if (!g) return "";
  if (g.on) return `🟡 <b>On</b> - ${g.game && !g.by_hand ? `${esc(g.game)} is running. ` : ""}Everything is paused.`;
  return g.game ? `⚪ <b>Off</b> until you close ${esc(g.game)}.` : "⚪ <b>Off</b> - the studio works as usual.";
}
function drawGaming() {
  const on = !!IDLE?.gaming?.on, pill = document.getElementById("game-pill"), sw = document.getElementById("game-switch");
  if (pill) { pill.hidden = !on; pill.title = gameText(IDLE).replace(/<[^>]+>/g, "").replace(/^\S+\s+/, "Gaming mode: ") + " (click for the switch)"; }
  if (sw) { sw.checked = on; sw.closest(".switch").querySelector(".sw-word").textContent = on ? "ON" : "OFF"; }
  const live = document.getElementById("game-live");
  if (live) live.innerHTML = gameText(IDLE);
}
async function setGaming(on) {
  try { await api("PUT", "/api/gaming", { on }); await refreshIdle(); }
  catch (e) { drawGaming(); return toast("Couldn't switch gaming mode: " + e.message, true); }
  toast(on ? "Gaming mode is ON: everything is paused" : "Gaming mode is OFF: the studio carries on");
}
async function refreshIdle() {
  try { IDLE = await api("GET", "/api/idle"); } catch { return; }
  drawIdle();
}
async function setIdle(on, el) {
  try { IDLE = await api("PUT", "/api/idle", { on }); }
  catch (e) { if (el) el.checked = !on; return toast("Couldn't switch auto-make: " + e.message, true); }
  if (META.settings) META.settings.idle = { ...(META.settings.idle || {}), on: IDLE.on };
  const word = el?.closest(".switch")?.querySelector(".sw-word");
  if (word) word.textContent = IDLE.on ? "ON" : "OFF";
  drawIdle();
  toast(IDLE.on ? "Auto-make is ON: it keeps making videos until you switch it off" : "Auto-make is OFF");
}
for (const [id, tab_] of [["idle-pill", "auto"], ["game-pill", "gaming"]]) document.getElementById(id)?.addEventListener("click", () => { const tab = pageOpen("settings") && $(`[data-stab="${tab_}"]`); if (tab) return tab.click(); S_TAB = tab_; S_Q = ""; location.hash = "#settings"; });
refreshIdle();
setInterval(refreshIdle, 30000);


// Her cat's front view (pet.py's parts, drawn flat: furthest back first) - redrawn as the colours change
let PET_T = null;
function drawPet(st) {
  clearTimeout(PET_T);
  PET_T = setTimeout(async () => {
    const svg = $("#pet-svg");
    if (!svg) return;
    let r;
    try { r = await api("POST", "/api/home/pet", { pet: st.pet || {} }); } catch (e) { return; }
    const parts = [...r.parts].sort((a, b) => b.pos[1] - a.pos[1]);
    const h = r.height || 0.5, k = 0.5 / Math.max(0.3, h);
    svg.innerHTML = `<ellipse cx="0" cy="0" rx="${0.17 * k * h / 0.48}" ry="0.02" fill="rgba(0,0,0,.18)"/>` + parts.map((p) => {
      const [x, , z] = p.pos, [w, , hh] = p.size, rz = (p.rot || [0, 0, 0])[2] || 0, rx = (p.rot || [0, 0, 0])[0] || 0;
      const cx = x * k, cy = -z * k, W = w * k, H = (Math.abs(rx) > 45 ? Math.max(w, p.size[1]) : hh) * k;
      const tf = `transform="rotate(${-rz} ${cx} ${cy})"`;
      if (p.shape === "sphere" || p.shape === "cylinder" && Math.abs(rx) > 45) return `<ellipse cx="${cx}" cy="${cy}" rx="${W / 2}" ry="${H / 2}" fill="${esc(p.color)}" ${tf}/>`;
      if (p.shape === "pyramid" || p.shape === "cone") return `<polygon points="${cx - W / 2},${cy + H / 2} ${cx + W / 2},${cy + H / 2} ${cx},${cy - H / 2}" fill="${esc(p.color)}" ${tf}/>`;
      return `<rect x="${cx - W / 2}" y="${cy - H / 2}" width="${W}" height="${H}" rx="${p.shape === "cylinder" ? W / 3 : 0}" fill="${esc(p.color)}" ${tf}/>`;
    }).join("");
  }, 120);
}


// ✍ Example scripts (examples.py): the writer is shown the two closest ones for every new script
async function examplesEditor(box) {
  const r = await api("GET", "/api/examples");
  let list = r.examples || [];
  const kinds = [...(META.catalog.templates || []), ...[["explainer", "Method: explainer"], ["list", "Method: list"],
    ["fakeout", "Method: fake-out"]].map(([id, name]) => ({ id, name }))];         // a method shape's own examples (method.SHAPES)
  const draw = () => {
    box.innerHTML = `<p class="muted small">${r.mine ? "Your own list." : "The starter list (polished from your past videos) - saving makes it your own."} Write <code>{co}:</code> for the co-star's lines; those examples are only shown for videos with a co-star.</p>
      ${list.map((e, i) => `<div class="panel" data-ex="${i}">
        <div class="row" style="gap:8px;flex-wrap:wrap">
          <input data-f="title" value="${esc(e.title || "")}" placeholder="Title" style="flex:3;min-width:200px">
          <select data-f="kind" style="flex:1;min-width:140px"><option value="">Any kind</option>${kinds.map((k) => `<option value="${esc(k.id)}" ${k.id === e.kind ? "selected" : ""}>${esc(k.name || k.id)}</option>`).join("")}</select>
          <button data-del="${i}" title="Remove this example">🗑</button></div>
        <textarea data-f="script" rows="${Math.min(14, (e.script || "").split("\n").length + 1)}" style="width:100%;margin-top:6px;font-family:var(--mono, monospace)">${esc(e.script || "")}</textarea>
        ${e.from ? `<div class="muted small">From: ${esc(e.from)}</div>` : ""}</div>`).join("")}
      <div class="row" style="gap:8px"><button id="ex-add">➕ Add an example</button><button class="primary" id="ex-save">💾 Save examples</button><span id="ex-out" class="muted small"></span></div>`;
    box.querySelectorAll("[data-ex]").forEach((el) => el.addEventListener("input", (ev) => {
      const f = ev.target.dataset.f;
      if (f) { list[+el.dataset.ex][f] = ev.target.value; box.dataset.dirty = 1; }
    }));
    box.querySelectorAll("[data-del]").forEach((b) => b.addEventListener("click", async () => {
      if (!(await uiConfirm("Remove this example?"))) return;
      list.splice(+b.dataset.del, 1); box.dataset.dirty = 1; draw();
    }));
    $("#ex-add", box).addEventListener("click", () => { list.push({ title: "", kind: "", script: "" }); draw(); });
    $("#ex-save", box).addEventListener("click", guard(async () => {
      const got = await api("PUT", "/api/examples", { examples: list });
      list = got.examples; r.mine = true; delete box.dataset.dirty; draw();
      $("#ex-out", box).textContent = `✓ Saved ${list.length} example(s)`;
    }));
  };
  draw();
}

// 🎵 your Instagram songs: search its library, keep the ones you like (pipeline/igaudio.py)
async function igSongList(box) {
  const time = (s) => `${Math.floor(s / 60)}:${String(Math.round(s % 60)).padStart(2, "0")}`;
  const row = (s, mine) => `<div class="row" style="gap:8px;align-items:center;margin:4px 0" data-song="${esc(s.id)}">
    <button type="button" class="ghost small" data-play title="Listen">▶</button><span style="flex:1;min-width:0"><b>${esc(s.title)}</b> <span class="muted">${esc(s.artist)}${s.seconds ? ` · ${time(s.seconds)}` : ""}</span></span>
    ${mine ? '<button type="button" class="ghost small" data-del title="Take it off the list">🗑</button>' : '<button type="button" class="small" data-add>➕ Add</button>'}</div>`;
  box.innerHTML = `<b>Your songs</b><div data-mine></div>
    <div class="row" style="gap:8px;margin:8px 0 0"><input type="text" data-q placeholder="Search Instagram's music (empty = what's trending)" style="flex:1;min-width:0"><button type="button" data-find>🔎 Search</button></div>
    <div data-found></div><audio data-audio controls hidden style="width:100%;margin-top:6px"></audio>
    <p class="muted">Instagram only offers songs it has cleared for other apps, and doesn't let apps read the songs you saved in its app - search for them here once. It needs the Facebook-login token (EAA...).</p>`;
  let mine = [], found = [];
  const draw = () => {
    $("[data-mine]", box).innerHTML = mine.map((s) => row(s, true)).join("") || '<p class="muted" style="margin:4px 0">None yet.</p>';
    $("[data-found]", box).innerHTML = found.filter((s) => !mine.some((m) => m.id === s.id)).map((s) => row(s, false)).join("");
  };
  const find = guard(async () => busy($("[data-find]", box), "🔎 Searching…", async () => {
    found = (await api("GET", "/api/instagram/songs/search?q=" + encodeURIComponent($("[data-q]", box).value))).songs;
    draw();
    if (!found.length) $("[data-found]", box).innerHTML = '<p class="muted">Nothing found - it may not be cleared for other apps.</p>';
  }));
  $("[data-find]", box).onclick = find;
  $("[data-q]", box).onkeydown = (e) => { if (e.key === "Enter") { e.preventDefault(); find(); } };
  box.addEventListener("click", guard(async (e) => {
    const b = e.target.closest("button"), id = b?.closest("[data-song]")?.dataset.song;
    if (!id) return;
    if (b.matches("[data-add]")) { mine = (await api("POST", "/api/instagram/songs", found.find((s) => s.id === id))).songs; return draw(); }
    if (b.matches("[data-del]")) { mine = (await api("DELETE", "/api/instagram/songs/" + id)).songs; return draw(); }
    const s = found.find((x) => x.id === id) || await api("GET", "/api/instagram/songs/" + id), a = $("[data-audio]", box);
    if (s.preview) { a.hidden = false; a.src = s.preview; a.play(); }
    else if (s.link) window.open(s.link, "_blank", "noopener");
    else toast("Instagram gives no preview of this song", true);
  }));
  mine = (await api("GET", "/api/instagram/songs")).songs;
  draw();
}
