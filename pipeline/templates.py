"""Video templates: the KIND of video and its pacing - never its look (the N64/VHS look is the same for all).

A template steers three steps:
- titles  (llm.generate_titles: which starts fit, plus a hint; when a statement is due only those that don't ask: title_forms)
- script  (llm.generate_script: extra rules for the writer, a default tone and length)
- shots   (autodirect.direct: how often it cuts, walks, moves the camera, wipes)
Used by the video editor's Script panel (the kind), batches and auto-make (pipeline/batch.py).
"""
import body_danger

TEMPLATES = {
    "what_if": {
        "name": "What if…",
        "icon": "💭",
        "about": "A silly 'what if' story: she imagines it and acts it out (the classic).",
        "title_starts": ["What if", "What would happen if"],
        "title_hint": "an impossible or silly situation to imagine",
        "script": "",                      # the writer's normal rules
        "tone": "funny",
        "lines": (6, 8),
        "direct": {"beat_words": 4, "walk_every": 0, "move_every": 3, "wipe_every": 4},
    },
    "how_it_works": {
        "name": "How it works",
        "icon": "🔧",
        "about": "She presents a model of one real thing, opens it up and shows how its parts work.",
        "title_starts": ["How does", "How do", "What happens inside", "How can"],
        "title_hint": "how one real machine, body part or natural thing works inside",
        "script": ("This is an explainer: she shows how ONE real thing works, step by step, with a model of it beside "
                   "her. Choose the ONE solid object the title is most about and call it by its plain name (with _ "
                   "between two words). Start with [show: <that object's name>], then [show: <the same name> open] when "
                   "you talk about the inside, and [show: <the same name> <a part's name>] for close-ups of the parts "
                   "that matter. Say what each part DOES in plain "
                   "words, in the order it happens. Keep the facts "
                   "true and simple, add a joke or two, and end with a short fun wrap-up after [show: off]."),
        "tone": "excited",
        "lines": (6, 9),
        "direct": {"beat_words": 4, "walk_every": 0, "move_every": 3, "wipe_every": 5},
    },
    "quick_facts": {
        "name": "Quick facts",
        "icon": "⚡",
        "about": "Fast cuts: a few surprising true facts, each shown with a cutaway.",
        "title_starts": ["Why do", "Why is", "How big is", "How much", "How long", "Is it possible"],
        "title_hint": "a topic with surprising true facts",
        "script": ("Give 3 to 5 surprising TRUE facts about the topic, one fact per line, building up to the most "
                   "amazing one last. Show each fact with a cutaway at the start of its line - the cutaway shows "
                   "the very thing that line names, about the video's topic, never a comparison or a joke picture. "
                   "Short, punchy lines; a one-line hook "
                   "first."),
        "tone": "excited",
        "lines": (5, 7),
        "direct": {"beat_words": 3, "walk_every": 0, "move_every": 2, "wipe_every": 3},
    },
    "mini_story": {
        "name": "Mini story",
        "icon": "📖",
        "about": "A little story with a problem and a twist: two places and someone who drops in.",
        "title_starts": ["What if", "What would happen if", "What happens if"],
        "title_hint": "a small adventure with a problem to solve",
        "script": ("Tell a tiny story with a beginning, a problem and a twist at the end. It moves to a second place "
                   "halfway with [@ place], and someone drops in with +name (they may say a line). Every line moves "
                   "the story on."),
        "tone": "wholesome",
        "lines": (7, 10),
        "direct": {"beat_words": 4, "walk_every": 0, "move_every": 3, "wipe_every": 4},
    },
    "top_five": {
        "name": "Top 5",
        "icon": "🏆",
        "about": "A countdown of five things, from number 5 to the most amazing number 1.",
        "title_starts": ["What are the 5", "Which 5", "What are the five"],
        "title_hint": "five real things of one kind to count down (animals, places, inventions, foods...)",
        "script": ("This is a TOP 5 COUNTDOWN. First line: a one-line hook that says what is being counted. Then one "
                   "line per entry, counting DOWN: each starts with a [cutaway: the thing] that shows exactly that "
                   "entry, then the number (\"[cutaway: <the entry>] Number 5: <the entry>...\"), then one true, "
                   "surprising reason it is on the list. Number 1 is the most amazing and gets a big reaction ([surprised] or [celebrate]). "
                   "End with a short line asking which one the viewer would pick. Keep every fact true."),
        "tone": "excited",
        "lines": (7, 8),
        "direct": {"beat_words": 3, "walk_every": 0, "move_every": 2, "wipe_every": 3},
    },
    "myth_or_fact": {
        "name": "Myth or fact?",
        "icon": "🤔",
        "about": "She reads out things people believe, asks 'myth or fact?' and reveals the truth.",
        "title_starts": ["Is it true that", "Do", "Can", "Does"],
        "title_hint": "a common belief people are not sure about",
        "script": ("This is MYTH OR FACT. First line: a hook. Then 3 claims about the topic, each in TWO lines. "
                   "Line A says the claim as a plain sentence and ends with the words \"Myth or fact?\" - e.g. "
                   "\"[think] <the claim>. Myth or fact?\". Line B is the answer and STARTS with the spoken word "
                   "\"Myth!\" or \"Fact!\" (outside the brackets) followed by the real reason - e.g. \"[closeup, "
                   "surprised] Myth! <what is really true>.\". One of the claims is the title's own question, and "
                   "its answer is the true, well-known one. Only use claims you are SURE about; never invent a fact "
                   "for a joke - the joke goes in how she reacts. No labels like \"Claim 1:\" and nobody else comes "
                   "in. End with one short line asking the viewer which one fooled them."),
        "tone": "silly",
        "lines": (7, 8),
        "direct": {"beat_words": 4, "walk_every": 0, "move_every": 2, "wipe_every": 4},
    },
    "this_or_that": {
        "name": "This or that?",
        "icon": "⚖️",
        "about": "Two things side by side: she weighs them up and asks the viewer to pick.",
        "title_starts": ["Which is better", "Would you rather", "Which would win"],
        "title_hint": "two real things to compare (two animals, foods, places, superpowers...)",
        "script": ("This is THIS OR THAT: two things compared. First line: the question, naming both. Then she "
                   "takes turns: a line for the first thing with a [cutaway: first thing], a line for the second "
                   "with a [cutaway: second thing], two or three rounds, each round a different point (speed, size, "
                   "taste, how fun...). Use true facts and fair points. She ends by saying which she would pick and "
                   "asking the viewer to say theirs."),
        "tone": "silly",
        "lines": (6, 8),
        "direct": {"beat_words": 4, "walk_every": 0, "move_every": 2, "wipe_every": 4},
    },
    "guess_what": {
        "name": "Guess what?",
        "icon": "🔍",
        "about": "Clues one at a time, from hard to easy - then the big reveal at the end.",
        "title_starts": ["Can you guess", "What could", "Can you tell what"],
        "title_hint": "one real thing (an animal, an object, a place) to guess from clues",
        "script": ("This is GUESS WHAT: the viewer guesses a thing from clues. Never name the thing until the reveal. "
                   "First line: a hook (\"I'm thinking of something...\"). Then 4 to 5 clues, one per line, from "
                   "hardest to easiest, each a true fact ([think], [look_around], [closeup] on the trickiest). One "
                   "line tells the viewer to guess now. The LAST line is the reveal: it starts with [cutaway: the "
                   "thing] [surprised] and says what it is with one last amazing fact."),
        "tone": "mysterious",
        "lines": (6, 8),
        "direct": {"beat_words": 4, "walk_every": 0, "move_every": 3, "wipe_every": 4},
    },
    "conversation": {
        "name": "Conversation",
        "icon": "💬",
        "about": "She and a co-star talk WITH each other (pick one under 'Also in it'): a funny back-and-forth.",
        "title_starts": ["What if", "Who would win", "Which is better", "Why do"],
        "title_hint": "a question two friends would argue about or figure out together",
        "script": ("This is a CONVERSATION: the main character and the other main character talk TO EACH OTHER, "
                   "not to the camera - a quick back-and-forth where each line answers the one before (questions, "
                   "disagreements, a joke at the other's expense, a twist). Every line of the other character starts "
                   "with their name and a colon. Only the first line (the hook) and the last line speak to the "
                   "viewer. About half the lines each."),
        "tone": "funny",
        "lines": (7, 9),
        "direct": {"beat_words": 6, "walk_every": 0, "move_every": 0, "wipe_every": 5},
    },
    "talk_to_you": {
        "name": "Talk to you",
        "icon": "🤳",
        "about": "She talks straight to you through her phone camera - comfort, a pep talk, a little challenge - "
                 "with a meter on screen that changes as she helps.",
        "title_starts": ["Are you", "Is your", "Do you", "How tired", "How stressed", "Feeling",
                         "For everyone who's", "This one is for"],
        "title_hint": "something the viewer feels right now (stressed, tired, bored, nervous, sad) that she helps with",
        "script": ("She talks TO THE VIEWER (\"you\") the whole time, like a video call on her phone: warm, calm, "
                   "kind and a little playful. Pick ONE feeling to track and show it with a meter that really MOVES, from 0 to "
                   "100, always with the same word, at the START of three lines: [meter: <feeling> 85] on the first line, "
                   "about half of that on the line in the middle where something really helps (say what helps), and "
                   "[meter: <feeling> 10] on the last line, almost gone (the other way round for a good feeling). "
                   "Never on every line. Don't make her hold things (her hand holds the phone). "
                   "For a breathing or counting moment use a small bubble: [bubble: in...] then [bubble: ...out]. "
                   "No walking, no cutaways, no other people, no scene changes, no camera words (her phone films "
                   "it all), and she never gives herself a new name. The last line is a kind, warm goodbye to the "
                   "viewer."),
        "tone": "warm",
        "story_tools": "[meter:] and [bubble:]",
        "lines": (8, 11),
        "direct": {"beat_words": 4, "walk_every": 0, "move_every": 0, "wipe_every": 0, "camera": "selfie"},
    },
    # from the reference Reels the user sent (2026-12-03): "POV: you're a scared puppy in a storm", "POV: you had a
    # long day" - the viewer IS someone in the story, she looks down at them, pats them, fixes their problem
    "pov": {
        "name": "POV",
        "icon": "🎴",
        "about": "\"POV: you're...\" - the viewer is someone in the story (a scared pet, a tired friend) and she "
                 "looks after them: a POV card, a meter or battery that changes as she helps, head pats.",
        "title_starts": ["POV:", "POV: you're", "POV: you are", "When you"],
        "title_hint": "a cosy or funny situation the VIEWER is in (a scared puppy in a thunderstorm, a long day, "
                      "first day at a new school) that she makes better",
        "script": ("The viewer IS a character: the FIRST line's brackets start with the POV card, "
                   "[pov: you are <who the viewer is> / <the situation>], e.g. [pov: you are a scared puppy / in a "
                   "thunderstorm] - the part after the slash is highlighted. She talks TO the viewer (\"you\") the "
                   "whole time, caring and a little playful: she comforts them, tries 2-3 small fixes that get "
                   "bigger and sillier (name a gadget with [label: <NAME>-O-MATIC] if she builds one), and it ends "
                   "happy. Track how the viewer feels with ONE of these on screen, the same one the whole video, at the "
                   "START of its lines: [battery: you <low number>] on the first line, a higher number on a line in the "
                   "middle where something helps, 100 on the last line - or [meter: fear <number>] that may go OVER 100 on "
                   "the line where things get scary, then falls to almost 0 on the last line. When she comforts them write [do:pat] (she pats their head). Use "
                   "[emote: sweat] once when something goes wrong and [emote: heart] once when it's sweet. No "
                   "walking, no other people, no scene changes, no camera words. The last line is warm and short."),
        "tone": "warm and cute",
        "story_tools": "[pov:], [battery:], [meter:], [emote:] and [do:pat]",
        "lines": (8, 11),
        "caption_style": "highlight",
        "direct": {"beat_words": 5, "walk_every": 0, "move_every": 0, "wipe_every": 0, "camera": "pov"},
    },
    # from a cosy life-sim Reel the user sent (2026-12-05): an everyday question answered point by point, each point in
    # its own little place, game HUD over her head (HP bar, risk dial), a magnifier full of germs, a silly hat,
    # quick cuts, tilted / floor / top-down angles and one-word yellow game captions
    "cosy_explainer": {
        "name": "Cosy explainer",
        "icon": "🎮",
        "about": "An everyday question (is it OK to sleep with your cat? how dirty is your phone?) answered like a "
                 "cosy life-sim game: a new little place for each point, a magnifying glass full of germs, a silly hat, "
                 "fast cuts and one-word game captions. When the topic is a danger to her own body (germs, no sleep, "
                 "too much coffee), an HP bar and a risk dial over her head too.",
        "title_starts": ["Is it safe to", "Is it bad to", "How dirty is your", "What happens if you", "Should you"],
        "title_hint": "an everyday habit or worry about home, pets, food, sleep or cleaning that everyone has wondered "
                      "about",
        "script": ("A cosy life-sim style EXPLAINER of 3-4 points, each with a real fact. Line 1 is the hook and "
                   "starts with [hat: propeller] (a silly hat). Every point starts in "
                   "its OWN little place: [@ <a cosy place that fits the point: a bedroom, a kitchen, a bathroom, a "
                   "garden...>]. For tiny things (germs, bacteria, dust mites, "
                   "cells) put [magnify: germs] (or cells, bugs, atoms, crystals) at the start of that line - she "
                   "holds up a magnifying glass showing them. Short punchy lines (5-12 words). Camera words are "
                   "welcome here: [dutch] (tilted, when something goes wrong), [worms_eye] (from the floor), "
                   "[top_down] (from right above her). The last line is the verdict with a cosy twist."),
        "tone": "cosy, curious and a little dramatic",
        "lines": (8, 12),
        "caption_style": "game",
        "direct": {"beat_words": 2, "walk_every": 0, "move_every": 2, "wipe_every": 0,
                   "cams": ["closeup", "dutch", "medium", "worm", "closeup", "top", "dramatic", "low", "medium"]},
    },
    # from a reference Reel (2026-12-03): an AI talk show host plays a game with "the guests" - a pun, an awkward
    # silence, a creepy-cute ending ("Nobody leave.") - on a dark stage with a spotlight
    "talk_show": {
        "name": "Talk show",
        "icon": "🎙️",
        "about": "She hosts a tiny late-night talk show with YOU as the guest: a game with silly stakes, jokes or "
                 "riddles, awkward silences, and a creepy-cute last line. Dark stage, spotlight.",
        "title_starts": ["Can you", "I bet you can't", "Let's play", "Would you rather", "Guess"],
        "title_hint": "a little game she plays with the viewer (don't laugh, guess the sound, would you rather, "
                      "finish my sentence)",
        "script": ("She is the HOST of a tiny late-night talk show and the viewer is her guest. The FIRST line's "
                   "brackets start with a POV card, [pov: your <cute host title> / wants to play a game] (the part "
                   "after the slash is highlighted), and she greets \"guests\" and sets the game with silly, "
                   "cute-creepy stakes (\"if you don't laugh, you stay here forever\"). Then two or three jokes, "
                   "riddles or questions - clean puns are great - each answer on its own short line. After a joke "
                   "that flops, an awkward short line with [emote: sweat] (\"...Okay, that was bad.\"); when she's "
                   "proud of one, [emote: sparkle]. Talk TO the viewer. No walking, no other people, no scene "
                   "changes, no camera words. The LAST line is a short creepy-cute twist (\"Nobody leave.\")."),
        "tone": "playful and a little creepy-cute",
        "lines": (5, 8),
        "caption_style": "highlight",
        "place": "a late-night talk show stage with a host desk, a guest couch and a city skyline backdrop",
        "direct": {"beat_words": 5, "walk_every": 0, "move_every": 2, "wipe_every": 0, "light": "stage"},
    },
    # from a reference Reel (2026-12-03): two characters strolling towards the camera down a street, one telling
    # funny "lore" about how humans used to live, the other reacting in a cute way
    "walk_talk": {
        "name": "Walk and talk",
        "icon": "🚶",
        "about": "A stroll towards the camera while she chats - best with a co-star walking beside her: one tells "
                 "funny \"history\" of how humans used to live, the other reacts in a cute way. Subtitles in a box.",
        "title_starts": ["Humans used to", "Did you know humans", "Back in the old days", "Remember when",
                         "Why did humans"],
        "title_hint": "something ordinary humans do or did, seen from the future as funny old history",
        "script": ("They are WALKING and talking, like friends on a stroll. One of them tells funny made-up "
                   "\"history\" about how humans used to live (from the far future, looking back at our ordinary "
                   "habits - always clearly a joke, gentle, never mean, no real brands or people); the other asks "
                   "short curious questions and reacts in a cute, over-the-top way (\"That's so fluff!\"). If a "
                   "co-star is in the video, they take turns and every line the co-star says "
                   "starts with who they are and a colon; alone, she tells it to the viewer. "
                   "Short lines. No walking or camera words (they walk the whole time), no scene changes. The last "
                   "line is a sweet little punchline between them."),
        "tone": "cute and funny",
        "lines": (7, 10),
        "caption_style": "boxed",
        "direct": {"beat_words": 6, "walk_every": 0, "move_every": 0, "wipe_every": 0, "stroll": True},
    },
    "gadget_story": {
        "name": "Gadget story",
        "icon": "🛠️",
        "about": "A small problem, then one silly invention after another, each bigger - with name signs, "
                 "a counter that climbs and a twist ending.",
        "title_starts": ["What if", "What would happen if", "How do you", "What if you built"],
        "title_hint": "a small everyday problem that silly inventions could solve",
        "script": ("Tell it as an escalating GADGET story: the first line is the problem; then 3 or 4 inventions, "
                   "each sillier and bigger than the last. When an invention appears, bring it in with +name (one "
                   "word or words_joined) and show its name sign: [label: <NAME>-O-MATIC] or [label: <NAME> 3000] - "
                   "names you invent, never a real brand. Keep score with a counter that climbs: "
                   "[count: <what you count> 0] early, much bigger numbers later. The LAST line is a twist that flips "
                   "the whole idea (the helper becomes the boss, the pet owns the house)."),
        "tone": "funny",
        "lines": (7, 9),
        "direct": {"beat_words": 4, "walk_every": 0, "move_every": 3, "wipe_every": 4},
    },
    "deep_theory": {
        "name": "Deep theory",
        "scenes": "stay",        # one moody place (a jealousy theory cut to the Vending Hall, 2026-12-12)
        "icon": "🌧️",
        "about": "A slow, serious explainer of a big idea (simulation theory, déjà vu, quantum immortality): calm "
                 "voice, longer shots, rain and night, and an ending that loops back to the opening.",
        "title_starts": ["What if", "Why do we", "Is it possible that", "What is", "Are we"],
        "title_hint": "a famous mind-bending theory or mystery of the mind, time or reality",
        "script": ("This is a slow, SERIOUS explainer of one big idea: calm, quiet, full of wonder, no jokes, no "
                   "\"nya\", no exclamation marks. Explain it step by step in plain words: what the idea says, where "
                   "it comes from (a scientist or thinker by name only if you are sure), the strongest reason people "
                   "believe it, and what it would mean for the viewer. Say honestly that it is a theory, never a fact. "
                   "Use one or two [cutaway: ...] to show what a line talks about, and you may move once with "
                   "[@ place] to somewhere quiet. Lines are a little longer and slower than usual. The LAST line "
                   "repeats the FIRST line's words (or nearly), so the video loops seamlessly."),
        "tone": "calm and mysterious",
        "lines": (8, 11),
        "direct": {"beat_words": 7, "walk_every": 0, "move_every": 2, "wipe_every": 0,
                   "weather": ["rain"], "light": "night", "loop_end": True, "calm": True,
                   "line_voice": {"rate": "-12%", "exaggeration": 0.3, "cfg_weight": 0.3}},
    },
    # from a reference Reel (2026-12-03; the user: "use a made up desktop"): she lives in a window on a computer
    # desktop of a made-up system (PurrOS, desktop.py); an alert pops up, someone drags her window, she steps out
    "desktop": {
        "name": "Desktop meme",
        "icon": "🖥️",
        "about": "She lives inside a window on a made-up computer desktop (PurrOS): alerts pop up, someone drags "
                 "her window around, and in the end she steps out of the screen.",
        "title_starts": ["When your computer", "POV: your", "Me when", "When the", "Nobody:"],
        "title_hint": "a funny everyday computer or phone moment, seen by someone who lives inside the screen",
        "script": ("She lives INSIDE a window on a computer desktop (a made-up system called PurrOS - never name a "
                   "real one or a real app). Something happens to her window: a dialog pops up - write it as "
                   "[dialog: <short title> / <one sentence>] in the line's brackets, like [dialog: Shut down? / All "
                   "open windows will be closed.] - and she reacts to it; once in the video the viewer's cursor "
                   "grabs her window: [drag] in that line's brackets, and she complains. Near the end she escapes: "
                   "[step_out] in the brackets of that line, then a shy or smug last line ([blush] or [smug]). Talk "
                   "TO the viewer (they are the one using the computer). No walking, no other people, no scene "
                   "changes, no camera words."),
        "tone": "funny and a little dramatic",
        "lines": (5, 8),
        "caption_style": "highlight",
        "desktop": True,
        "place": "a cozy pastel bedroom with a desk and a glowing computer",
        "direct": {"teaser": False, "beat_words": 5, "walk_every": 0, "move_every": 0, "wipe_every": 0, "topic": False},
    },
    # the user, 2026-12-03, from a polished duo Reel: two friends in a moving op-art world, more movement than words
    "duo_vibe": {
        "name": "Duo vibe",
        "icon": "💞",
        "about": "Two friends in a trippy moving pattern world - more dancing, hugging and teasing than talking, "
                 "gradient subtitles and a fast montage at the end. Best with a co-star (pick one under 'Also in it').",
        "title_starts": ["When your bestie", "POV: you and your", "Me and my", "Us when", "Nobody:"],
        "title_hint": "a relatable moment between two close friends (a night out, a dare, a bad idea, a pep talk)",
        "script": ("This is a DUO VIBE video: two close friends hanging out in a dreamy, trippy pattern world - "
                   "more movement and mood than talking. Very short lines (2-7 words): teasing, flirty banter, "
                   "inside jokes, little dares, sweet moments (a hug, a cheek kiss, leaning on each other). Drinks or "
                   "a smoke are fine if they fit. If a co-star is in the video they say about half the lines and each of "
                   "those starts with who they are and a colon; alone, she talks to the viewer like her best friend. No scene changes, no camera "
                   "words. The last line calls back to the first."),
        "tone": "flirty and chill",
        "lines": (6, 9),
        "caption_style": "gradient",
        "place": "a trippy swirling op-art pattern void",
        "direct": {"beat_words": 3, "walk_every": 0, "move_every": 0, "wipe_every": 0, "vibe": True,
                   "montage_end": True},
    },
    # from a cinematic duo Reel (2026-12-03): dead-serious made-up "history" of something silly - a cold open with a
    # labelled thing in her hand, a one-word title card, a new moody place every line, fisheye winks
    "fake_lore": {
        "name": "Fake lore",
        "icon": "📜",
        "about": "The dead-serious made-up history of something silly (\"Ancient scholars believed...\"): a cold "
                 "open with a labelled thing in her hand, a big one-word title card, a new moody place every line "
                 "(lamp-lit study, backstage, sunlit ruin, neon tunnel) and fisheye winks.",
        "title_starts": ["The forbidden history of", "The ancient lore of", "Why ancient people feared",
                         "The secret origin of", "The lost legend of"],
        "title_hint": "an everyday thing, snack, meme or habit that gets a fake ancient history",
        "script": ("This is FAKE LORE: the made-up 'ancient history' of an everyday thing, snack, meme or habit, told "
                   "in a dead-serious documentary voice (\"Ancient scholars believed...\", \"In the year 1200, the "
                   "elders...\") - the joke is the serious tone about something silly. It is clearly made up: never "
                   "present it as real facts. Line 1 is a COLD OPEN. When the subject is a thing you can hold (a snack, an "
                   "object), she finds it and holds it up, shocked - start with [hold: bag of <the thing>] (a bag, "
                   "box, can, jar or bottle; its contents get printed on the label). When it's a person, band, place "
                   "or event, hold nothing: open on the legend's boldest claim about them - never put a person or a "
                   "body part in a jar. The lore stays about the title's subject and what it's really known for. Once, on the line where the lore names its big word, add "
                   "[card: WORD] (one or two words: the name of the legend) - it flashes up full screen. Each line "
                   "is a new chapter of the lore. If a co-star is in the video they doubt it, gasp or add to the lore, "
                   "and every line they say starts with who they are and a colon. The last line brings it back to today with a punchline. No scene changes "
                   "(every line already gets a new place), no camera words."),
        "tone": "deadpan and dramatic",
        "lines": (8, 11),
        "caption_style": "gradient",
        "cold_open": True,
        "place": "a dim antique study with a wooden desk and a desk lamp",
        "direct": {"beat_words": 5, "walk_every": 0, "move_every": 2, "wipe_every": 0, "light": "lamp",
                   "fisheye": True,
                   "places": [["a dim antique study with a wooden desk and a desk lamp", "lamp"],
                              ["a dark theatre backstage with red velvet curtains", "backstage"],
                              ["a ruined stone hall with a broken roof", "rays"],
                              ["a neon psychedelic tunnel", "day"]]},
    },
    # the user, 2026-12-04, from a cosy duo Reel: two on a sofa, silly sweet talk, touches, a kiss, a tag scene
    "couch_date": {
        "name": "Couch date",
        "icon": "🛋️",
        "about": "Two characters cuddled up on a sofa trading silly, sweet lines - cheek pokes, head pats, an arm "
                 "round each other, a kiss from several angles - then a short tag scene somewhere else. Pick a "
                 "co-star under 'Also in it'.",
        "title_starts": ["When your", "Me and my", "POV: your", "Us after", "When she says"],
        "title_hint": "a cute, absurd moment between two close friends or a couple on the sofa",
        "script": ("This is a COUCH DATE: two characters sitting close together on a sofa, being silly and sweet "
                   "with each other. They talk TO EACH OTHER (not to the viewer) about half the lines each, "
                   "and every line the other one says starts with who they are and a colon. "
                   "Very short lines (2-9 words): a whimsical idea one of them is obsessed with (a made-up theory, a "
                   "game, 'magical thinking'), teasing, pet names, playful confusion. Touch words make them touch: "
                   "'boop' = a poke on the cheek, 'good girl / head pat' = a head pat, 'come here / cuddle' = they "
                   "snuggle, 'hold me' = an arm round the other. Around two thirds in, one says something absurd "
                   "that builds up to a kiss: put [kiss] at the start of the line just before it (that line is said, "
                   "then they kiss for a few seconds without words). After it: a dazed, happy reaction ('my brain is "
                   "mush'). The LAST one or two lines are a short tag scene in another place: start the first of "
                   "them with [@ <a cosy place: a tea room, a kitchen, a balcony at night>] - tea, a drink or a "
                   "smoke fit there, and a callback to the joke. A kiss stays a kiss: nothing more. No camera words."),
        "tone": "cute, silly and flirty",
        "lines": (8, 12),
        "caption_style": "gradient",
        "place": "a cosy pastel bedroom with a big sofa, paw print posters and fairy lights",
        "direct": {"beat_words": 4, "walk_every": 0, "move_every": 0, "wipe_every": 0, "couch": True},
    },
    # from an eggnog Reel the user sent (2026-12-12: "making errors and issues chaotic and fun"): a get-together that
    # spirals while the true facts land as big text - everyone dancing, people and things flying through the room
    "party": {
        "name": "Party chaos",
        "icon": "🎉",
        "about": "A get-together about the topic spirals out of control: everyone dances, people and things go "
                 "flying, something tips over - while the real facts land as big text on screen.",
        "title_starts": ["What is", "Why do we", "What's actually in", "The chaotic history of", "What happens when"],
        "title_hint": "a food, drink, holiday, tradition or party thing everyone knows but few know the history of",
        "script": ("PARTY CHAOS: she tells, in the present tense, a get-together that gets crazier line by line while "
                   "the real facts about the title come out. Bring on 2-3 people in the first lines ([+aunt enter], "
                   "[+uncle enter], [+grandma enter] - anyone who fits) and let them talk now and then ('Grandma: ...'). "
                   "Every second line has ONE short true fact as big text at the start: [header: RAW EGGS + SUGAR] "
                   "or [header: WEST POINT 1826] (2-5 words, no commas: a number, a year or a list). Line 2 may open with "
                   "[search: <the title as someone would search it>]. The chaos gets bigger: [+<anyone or anything> "
                   "fling] throws them tumbling across the room (a person, a chicken, a fish, a chair - whatever the "
                   "line names), [+<a thing> tip_over] knocks something over. Two or three chaos moments a video, "
                   "the biggest near the end. The last line is a dry punchline about the topic. Short lines "
                   "(4-12 words), a bouncy rhythm."),
        "tone": "chaotic, funny and fast",
        "lines": (10, 14),
        "hud_always": ("header", "search"),
        "story_tools": "[header: FACT], [search: question], [+name enter], [+<who or what this line names> fling], [+<that object's name> tip_over]",      # the facts as big text, even with Settings' extras off
        "direct": {"beat_words": 4, "walk_every": 0, "move_every": 0, "wipe_every": 0, "party": True,
                   "teaser": False},
    },
    # the method (pipeline/method.py): the script decides the style - its shape is picked when it's written
    "method": {
        "name": "The method",
        "icon": "✨",
        "about": "The script decides the style",
        "title_starts": [],
        "title_hint": "",
        "script": "",
        "tone": "funny",
        "lines": (6, 8),
        "scenes": "move",                  # method.cap_places keeps two place changes at most
        "direct": {},
    },
}
DEFAULT = "what_if"
# kinds auto-make, the weekly plan and the topic rules never pick by themselves (only the Script panel forces them)
INTERNAL = {"method"}
# twist endings (the user, 2026-11-27, from game-HUD Reels): story kinds end on a line that flips the premise
TWIST = ("End on a TWIST: the last line flips the whole idea around (who's in charge, who's the pet, what was "
         "really going on) - set it up quietly earlier so it lands.")
for _k in ("what_if", "mini_story", "conversation"):
    TEMPLATES[_k]["script"] = (TEMPLATES[_k]["script"] + " " + TWIST).strip()


# Made-up kinds: the writer doesn't look the title up on Wikipedia first (a Duo vibe title, "Remember how we got
# here", found an album, and the video became its sales figures - production test, 2026-12-03)
MADE_UP = {"mini_story", "talk_to_you", "pov", "talk_show", "walk_talk", "gadget_story", "desktop", "duo_vibe",
           "fake_lore", "couch_date"}


# List kinds keep their own shape (entries, rounds, clues); everything else is planned as one game with one turn
# (llm_writer.game_rule - the reel-factory guide, 2026-12-08)
LIST_KINDS = {"quick_facts", "top_five", "myth_or_fact", "this_or_that", "guess_what"}


# kinds that tell a story: only they get the fix-makes-it-worse chain (on facts, debates and chats it turned
# "Which is better for starting CTFs?" into a mouse, a wrist rest and a keyboard eating a button - 2026-12-11)
CHAIN_KINDS = {"what_if", "gadget_story", "mini_story"}


def wants_game(tid):
    """Plan this kind as one game, the ending first and an over-the-top middle? "chain" = also the chain of fixes."""
    tid = str(tid or DEFAULT)
    return False if tid in LIST_KINDS else ("chain" if tid in CHAIN_KINDS else True)


def wants_facts(tid):
    """Should the writer research the title first?"""
    return str(tid or DEFAULT) not in MADE_UP


# Home places per kind (the user, 2026-12-10: "same few places, one look per kind" - a recognisable channel): when
# the set is "auto", one of these (the one used least lately) is where the video starts. Ready place ids. One or two more each since
# 2027-01-01: 61 of 118 ready places had never been in a video.
HOMES = {
    "quick_facts": ["r_lab", "r_classroom", "r_museum", "r_newsroom", "r_jungle"],
    "how_it_works": ["r_garage_workshop", "r_lab", "r_art_studio"],
    "top_five": ["r_museum", "r_library", "r_crystal_cave", "r_amusement_park"],
    "myth_or_fact": ["r_library", "r_courtroom", "r_dungeon", "r_graveyard"],
    "this_or_that": ["r_gaming_room", "r_living_room", "r_pizzeria", "r_candy_land"],
    "guess_what": ["r_museum", "r_classroom", "r_pet_shop", "r_post_office"],
    "deep_theory": ["home", "r_study", "r_attic", "r_moon", "r_campsite"],
    "talk_show": ["r_talk_show"],
    "talk_to_you": ["home"],
    "pov": ["home", "r_living_room", "r_hotel_room", "r_airplane"],
    "conversation": ["cafe", "r_living_room", "r_pub", "r_bookstore"],
    "gadget_story": ["r_garage_workshop", "r_lab", "r_art_studio"],
    "walk_talk": ["park", "r_city_street", "r_suburb_street", "r_night_market", "r_harbour"],
}


def get(tid):
    """The template for an id (unknown / empty = the default)."""
    return TEMPLATES.get(str(tid or ""), TEMPLATES[DEFAULT])


# The on-screen extras a kind of video may use - two at most (the user, 2026-12-10: videos "feel a bit all over the
# place": every video had meters, emotes, headers, sound words, framed pictures, signs and things beside her at
# once). HUD kinds (overlays.KINDS: meter, count, tag, label, bubble, header, arrow, pov, dialog, card, hp, gauge)
# and studio additions: emotes (automatic ones), stickers (sound words), things (show_topic), frames (automatic
# framed pictures), signs (automatic place signs). Everything else is left out of that video - the script's own
# brackets too. The kind's content itself (Top 5 cutaways, How it works models, cosy hats / magnifiers) isn't an extra.
EXTRAS = {
    "what_if": ("emotes", "things"), "how_it_works": ("emotes", "stickers"), "quick_facts": ("header", "things"),
    "mini_story": ("emotes", "signs"), "top_five": ("header", "things"), "myth_or_fact": ("header", "things"),
    "this_or_that": ("things", "stickers"), "guess_what": ("header", "things"), "conversation": ("emotes", "stickers"),
    "talk_to_you": ("meter", "bubble"), "pov": ("pov", "meter"), "cosy_explainer": ("hp", "gauge"),
    "talk_show": ("pov", "emotes"), "walk_talk": ("emotes", "stickers"), "gadget_story": ("label", "count"),
    "deep_theory": ("frames", "things"), "desktop": ("dialog", "emotes"), "duo_vibe": ("emotes", "stickers"),
    "fake_lore": ("card", "things"), "couch_date": ("emotes", "stickers"), "party": ("header", "search"),
}
HUD_EXTRAS = ("meter", "count", "tag", "label", "bubble", "header", "arrow", "pov", "dialog", "card", "hp", "gauge",
              "search")


def extras(tid):
    """The extras a kind of video uses (unknown / empty = the default kind's)."""
    return set(EXTRAS.get(str(tid or "") if str(tid or "") in TEMPLATES else DEFAULT, ()))


MOOD_KEYS = ("camera", "weather", "light", "line_voice", "loop_end", "calm", "stroll", "vibe", "montage_end",
             "places", "fisheye", "couch", "cams", "topic", "extras", "teaser", "deadpan", "party")   # kept with beats off too


# Cosy explainer, only when the topic is a danger to her own body (body_danger.to_her; the user, 2026-12-24: her health bar
# made no sense in "Is it bad to overwater houseplants?")
HER_BARS = ("The topic is a danger to her own body, so she has an HP bar and a risk dial over her head: line 1 also has "
            "[hp: 100] (full). Both really CHANGE during the video, at the START of the line that says why: [hp: 60] or lower "
            "on the line where it does something bad to her body, [hp: 100] again on the last line; [risk: low], "
            "[risk: medium] or [risk: high] on the lines that say how risky it is, at least two different ones.")
HER_TOOLS = "[hat:], [magnify:], [hp:] and [risk:]"         # (Story mode's own rules say no meters)


def for_writer(tid, title="", idea="", source=""):
    """(the kind's rules, its on-screen extras, its story_tools) as the writer gets them for this topic. What the script asks for by hand
    is not decided here: pacing() lets every extra of the kind through."""
    rules, own, tools = get(tid)["script"], extras(tid), get(tid).get("story_tools") or ""
    if tid == "how_it_works":
        import propgen
        thing = propgen.thing_of(title) or propgen.thing_of(idea)
        if thing:                               # (the writer's own choice was the topic's least showable word)
            rules = f"{rules} The object is the {thing.replace('_', ' ')}: start with [show: {thing}] and use exactly that name."
    if tid == "cosy_explainer":
        if body_danger.to_her(title, idea, source):
            rules, tools = f"{rules} {HER_BARS}", HER_TOOLS
        else:
            own -= {"hp", "gauge"}
    return rules, own, tools


def pacing(tid, beats_on=True):
    """autodirect.direct keyword arguments for a template (beats off = one shot per line, no walks/beats)."""
    d = dict(get(tid)["direct"])
    d["extras"] = sorted(extras(tid))
    d.setdefault("teaser", True)           # the absurd moment first (direct_story.teaser) - Desktop meme: off
    d.setdefault("deadpan", True)
    if not beats_on:
        d = {"beat_words": 0, "walk_every": 0, "move_every": 0, "wipe_every": 0,
             **{k: d[k] for k in MOOD_KEYS if d.get(k) or (k == "topic" and k in d)}}
    return d


def as_list():
    """For the web app's pickers."""
    return [{"id": k, "name": t["name"], "icon": t["icon"], "about": t["about"], "tone": t["tone"],
             "lines": list(t["lines"]), "made_up": k in MADE_UP} for k, t in TEMPLATES.items()]
