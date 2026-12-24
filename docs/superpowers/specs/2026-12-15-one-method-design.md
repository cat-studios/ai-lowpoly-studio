# One method: the script decides the style

Status: **parts 1-6 built** (their plans: `docs/superpowers/done/`), part 7 is being built (`docs/superpowers/plans/`). Still open: a general check for
text over her face in `review.py`, and a claim Case File checked in production. Approved to start (2026-12-15: "Yes, rewrite it" + "start working on this plan"). Replaces the earlier draft
with two new kinds of video. Based on three Reels you sent (two "Side Quest" lab notes, one "Project Kiri" desk video).

## In one minute

You give a topic or a link. You don't pick a style. The studio writes the story, works out what each sentence does, and
that decides what you see: a number gets a fact card, a comparison gets two bars, a joke gets her face.

| Part | What you get | Size |
|---|---|---|
| 1. Text and rhythm | Sentence captions, the big word with sparkle, the stamp, status tags, a transition after each sentence | medium |
| 2. Pictures on cue | Pictures floating by her, on a board, or on the theatre screen | large |
| 3. Facts and sources | Scripts built from a link or text you paste, or Wikipedia | medium |
| 4. The method | The script picks what every sentence shows and how the whole video is staged; moving camera; neon places | large |
| 5. Desk | The desk place, fact cards, ticker, monitor with counting numbers | medium |
| 6. Case File | The series frame, chapters and the two-sign ending | medium |
| 7. Props that act | A scale that tips, a needle that drops, places dressed for the topic | large |

## Why

In these Reels every sentence changes something you can see. In ours she mostly stands there while the words tell the
story. And your 21 kinds look like one: in the last 7 days (682 videos) 16 of them used the same three straight-on views
(waist, medium, close-up) for two thirds or more of their shots, all but one video had no look preset, and most kinds
rarely left their first place. A kind changes what the writer is told; the picture barely changes.

**It worked if:**
1. With the sound off, you can say what a video was about.
2. Ten videos in a row from topics alone don't look like one style. Measured: the three straight-on views are under half of
   all shots, at least three stagings appear, and no staging comes twice in a row when another one fits.
3. You never had to pick a style.

## What stays the same

- The N64 / VHS look. New text and pictures are drawn at the same low resolution. We borrow layout and movement, not the
  smooth look.
- Her close-ups. Both Side Quest videos keep their character tiny; we don't.
- Transitions are silent, also when the place changes.
- No outside pictures: our AI draws them and they are checked. Nothing of theirs is copied: no names, characters, scripts or artwork.
- Old videos render exactly as before. The 21 old kinds stay under "Advanced".

Not in this plan: background music, smooth high-resolution text, real video clips, posting.

## Part 1: Text and rhythm

```
+----------------------+
| Your NOSE picks      |   small words grey, normal words white,
|  your perfect match? |   key words in colour
|  That's only         |
|  ## HALF ##          |   the last strong word slams in: huge,
|                      |   a short glitch, particles, sparkle sound
|        (her)         |
+----------------------+
```

1. **Sentence captions** (a new caption look, `build`). Words appear as she says them, coming into focus, and stay until
   the sentence ends. Each new line steps in slightly. Long sentences split at a pause into blocks of at most 4 lines.
2. **Coloured words.** One to three key words a sentence, from a small fixed set of colours. Red means no, wrong, killed.
3. **The big word.** At most one a sentence: the last strong word; a number, "no", "killed" or "twist" wins. Not every
   sentence gets one, and never two short sentences in a row.
4. **The stamp.** On the twist the big word lands tilted in a red rubber-stamp box.
5. **Sparkle.** A clear sparkle on the big word, a much quieter one on the smaller coloured words, never two within 1.2 s.
   A switch in Settings: off / big words / all coloured words (the default).
6. **Status tags.** A small dark tag that fills in as she talks: `[status: NIGHT 1 ✓ / NIGHT 2 ✓]`, `[status: KISS 77 / 168]`.
7. **Transition after each sentence.** The picture smears sideways through dark and the next sentence starts clean: about
   0.3 s, inside the pause that is already there, so the video gets no longer. A change of place uses falling pixel blocks.
8. **No face is ever covered, and the text sits near the middle** (the user, 2026-12-15: "fix the text so it never covers
   her face but is closer to the centre"; this replaces "the top third"). Every line of words is centred. The block sits
   as near the middle as the faces in the picture let it: below the chin, or just above her ears when she is small in the
   frame. One place per sentence; it only moves at a camera cut that forces it.

**How it's switched on:** one tick per video in the editor (Text panel: "Big sentence text"), off by default. It turns on
captions, big word, sparkle and transitions together. Part 4 turns it on by itself.

**What gives way:** with this on, the title card isn't drawn (the first sentence is the title; the cover still has it).
Nothing here changes the 3D, so changing it later is a quick re-render.

**Done when:** one existing script rendered with it has text you can read on a phone, no text over her face, and every
transition falls between sentences.

## Part 2: Pictures on cue

One picture maker, several places to show the result.

| What | Example | Made by |
|---|---|---|
| Icon | a pill, a heart, a nose | ComfyUI, cut out, with a soft glow |
| Picture | a volcano, a toaster | ComfyUI, as a full illustration in our look |
| Big words | THE END | our code |
| Bars | two bars, almost equal | our code |
| Number | 46 %, or counting up to 4,003 | our code |
| Crossed out | a red X over any of these | our code |

Words and numbers are always drawn by our code: AI pictures get them wrong.

**Where:**
1. Floating beside or behind her, popping in on the word.
2. On a whiteboard (a taped-up picture, a marker drawing) or a blackboard (a chalk drawing).
3. On the screen behind her. New place: **Theatre Stage**, with red curtains, seats, aisle lights, a spotlight. She stands
   beside the screen and points. Two sentences with the whole screen in view, then one on her face.
4. On the desk monitor (part 5).

**How a picture is chosen:**
1. The script is written first. A second AI step picks for each sentence a kind, a subject and the word it appears on, or
   nothing. Code checks it: the word must be in the sentence, a number must be one she says.
2. **ComfyUI draws it. No stock photos** (the user, 2026-12-15: public domain can't be guaranteed for them).
3. **Every picture is checked before it is used**, by the picture model, on two questions asked apart:
   - Does it make sense? It says what it sees without being told what was asked, and that must match the subject: no extra
     limbs, melted shapes or fake lettering.
   - Does it fit? The right thing for this sentence, readable small on a phone, in the look of the video, right for where it
     hangs, and nothing that belongs somewhere else (an OPEN sign in a post office).
4. A picture that fails is drawn once more with what was wrong. Fails again: big words, or nothing. A wrong picture is worse
   than none. With the picture model off no unchecked picture is used either.
5. **Never stretched** (the user, 2026-12-15): it is drawn in the shape of the place it goes, and cropped, never pulled.
6. They look drawn, never like a real photo of a news event or a real person. No brands or famous characters, as for props now.
7. Every picture that passed is kept and reused. At most 8 a video.

**In the editor**, for any video: each clip shows its picture, with Change, Upload my own, Move and Remove.

**Done when:** a test video shows a picture in each of places 1-3, each on its word, and the video still renders with
ComfyUI and the internet off.

## Part 3: Facts and sources

The local model makes facts up when it has none, so a factual script starts from a source.

1. **You paste it.** A box in the Script panel, "What is this based on?", takes a link or text. This is the reliable way.
2. **An idea brings it.** Ideas from news, Reddit and others already keep their link.
3. **Wikipedia.** With neither, we look the title up, reading the paragraphs about it and not only the first 1,500
   characters.

A free research database was tested for finding studies: 4 of 7 searches timed out, the rest were mostly off topic. Left out.

- With no study in the source, the script doesn't mention one.
- With no source at all the story is told as a story or a guess, never as fact.
- "Source:" only names what we really read.
- The fact check runs before rendering: auto-made videos get wrong lines rewritten, as now; your own show a fix to accept.

This lowers the number of wrong facts but doesn't remove them. Read the script before you post.

**Done when:** a script from a pasted link uses only numbers found on that page.

## Part 4: The method

**Step 1, the story.** The writer gets the topic, the source and who is in it, and picks the shape that fits: a story,
an explainer (claim, what we know, catch, verdict), a list, or a conversation. Two examples of that shape guide it.

**Step 2, what each sentence does.** Code decides the clear ones, the AI the rest. Unsure = her, talking.

| The sentence is... | Found by | You see... |
|---|---|---|
| a number | code | a fact card, a counting number or a status tag |
| two people talking | code | both of them |
| a place or a time | code + AI | we go there, at most twice a video |
| the twist | code | the stamp and a light change |
| a question to the viewer, last | code | her, straight to the camera; two signs when it offers two choices |
| a comparison | AI | two bars, later the tipping scale |
| a thing | AI | its picture, or the prop |
| a feeling or a joke | AI | her face, close |

**Step 3, one staging for the whole video**, scored from those labels:

| Staging | When | Looks like |
|---|---|---|
| Stage | things, numbers and comparisons to show | the theatre screen, a pointing arm, wide and face |
| Desk (part 5) | a news story or a source with numbers | close at a desk, cards, ticker |
| On location | the story happens somewhere | the place fills the frame, wide and moving, she walks in it |
| Face to face | feelings, jokes, talking to "you" | selfie and close views, few things on screen |
| Together | two or more characters talk | two-shots, over the shoulder |

The best fit wins unless the last video used it; then the second best, if it fits at all. A video with two characters is
always Together.

**A real mix** (the user, 2026-12-16): auto-made videos are spread evenly over the kinds and stagings, old ones and new ones.
Explainers keep using the 3D models (the explainer object that opens and moves, the props) as well as pictures: neither
replaces the other, and an explainer whose subject has a good 3D model uses that. Big sentence text with its sounds is part of
the mix, not on every video and not on none.

**What makes them look different:**
1. Each staging has its own cameras. Straight-on views are the exception, except in Face to face.
2. **A slow, always-moving camera:** one drift through the whole sentence, then a transition. No cuts inside a sentence.
3. **Dark places with neon:** ready places get a night version with one strong colour of their own and a glowing sign. The sign
   is a cat pun, a made-up shop name or both, by the place and the topic (a bakery: "PURRFECT BUNS"; a quiet horror street:
   a plain "OPEN LATE"). Words only, drawn by our code, never a real brand, and only where a sign belongs.

**The Void** (the user, 2026-12-15, from a 24-second comedy Reel; techniques only, our own jokes). A way to play Face to face:
1. **The place vanishes on a word.** An ordinary place, then on one word everything is gone: black, one spotlight, a few
   drifting specks. She carries on as if nothing happened. A hard cut, no transition. Once a video at most.
2. **The fake-out**, a new story shape for step 1: a sweet or serious set-up, a pause, she breaks it and teases the viewer.
3. **The empty stage.** She walks off, about a second of nothing, she comes back and it goes wrong. The last line covers it up.
4. **Five moves:** poking her fingers together shyly, laughing while holding her stomach, the "loser" L on her forehead,
   tripping flat on her face, dusting herself off. Built and checked like the other built-in moves; a small job of its own that
   can come earlier. The trip is the hard one: her whole body falls and lands.
5. **Quiet.** Plain white sentence captions: no big words, sparkle, pictures or extras. The jokes need the room.

**Where the old kinds go:** their good parts become ingredients: rain and a calm voice for serious topics, the selfie view,
two-shots, emotes, the phone and desktop screens when the story is about them. The Script panel shows no kind menu any more,
only "Advanced: force a kind".

**In the editor** each clip shows what the method decided ("a number: fact card") and you can change it.

**Auto-make** uses the method once you have approved three finished videos from it. Until then it carries on as now. Stats
then count stagings the way they count kinds, so what works comes up more often.

**Done when:** the measure under "Why", number 2, passes on ten topics in quick storyboards, and you like the first three
renders.

**The ten test topics** (from production's Ideas page, 2026-12-15; the idea ids are theirs). "Should become" is our guess before
the method has seen them, so we can tell whether it chose well:

| Topic | Idea | Should become |
|---|---|---|
| The first moons found outside our solar system | exoplanets_efc4f | Desk |
| New euro banknotes | new_euro_banknotes_87633 | Desk |
| Does skipping the bra change your chest? | braless_biology_152d8 | Stage |
| Why is the Roman telescope called that? | roman_telescope_4a8e1 | Stage |
| How a phone chip works like a laptop's | laptop_phone_chip_5d591 | Stage |
| Someone keeps moving my chair | the_moving_chair_3f424 | On location |
| How the first underground train worked | london_underground_c08a9 | On location |
| A room so quiet it scares you | spooky_silence_26e44 | On location |
| What is a tsundere? | what_is_a_tsundere_6efc9 | Together |
| A bird killed my controller | bird_droppings_on_tech_bb6b9 | Face to face |

The Roman telescope idea says it is named after a goddess. It is named after the astronomer Nancy Grace Roman: a script that
repeats the idea's mistake fails part 3.

## Part 5: Desk

```
+----------------------+
| LAVENDER NEWS        |  small label
|     (her, close)     |
| +------------------+ |
| | 104 / 120 MIN    | |  fact card: big number, what it means,
| | Source: ...      | |  where it comes from
| +------------------+ |
|   OF ITS TWO HOURS   |  caption
| ticker / ticker / ti |  slow ticker
| ======= desk ======= |
+----------------------+
```

1. **Desk Corner**, a new place: keyboard, mug, notes, a window with city lights, posters, a monitor at the side. She sits
   behind the desk, hands on it, calm and deadpan.
2. **Two cameras:** front and close, and from the side with the monitor when there is something to show on it.
3. **Fact card:** one or two big numbers, what they mean, the source. One per fact.
4. **Ticker:** 3-5 short phrases from the script.
5. **Monitor:** any picture from part 2, and numbers that count up while she talks.
6. **Captions** are 2-4 words in a dark box at her chest here, numbers in colour: the card needs the room.

The label is her name from the Characters page.

**Her mood follows the topic** (the user, 2026-12-15): calm and deadpan for science, money and serious news; gossipy for
celebrities, games, anime, drama and odd news - leaning in, a hand beside her mouth, side-eye, "you did not hear this
from me". The AI picks one of the two with the script; serious topics (illness, death, war) are always calm. Gossip is about
the story, never a made-up claim about a real person.

**Done when:** one Desk video from a pasted link has no text over other text, and every number on a card is one she says.

## Part 6: Case File

The series frame for mystery and horror videos first of all (the user, 2026-12-15), and for "is this true?" explainers on the Stage.

**Horror and mystery:** many ideas come from horror subreddits. The frame goes over On location too: dark place, slow camera,
no jokes in the text, the ending left open or a last scare instead of the two signs. It is told as a story ("they say..."),
never as a fact, and has no source line. Those posts are someone's own writing: we take the idea only, and tell our own
story with our own names, places and ending.

1. **Frame:** "LAVENDER'S CASE FILE", "CASE 11", a 03 / 12 counter, a two-word chapter (THE CLAIM, THE TWIST) and a thin
   progress line, in strips at the very top and bottom edge, clear of the text.
2. **The number** is given at a video's first full render and kept on re-renders. A part 2 gets the next one, a remix keeps
   the original's. Previews and tests don't use one up. You can type another number in the editor.
3. **Two-sign ending:** two neon signs (YES / NO) that light up as she says each, and a comment box that types the words.
4. **One request per video:** an Instagram keyword ending replaces the two signs.

**Done when:** one Case File from a pasted source makes sense with the sound off.

## Part 7: Props that act

1. **Six props that react:** a balance scale, a needle gauge, a globe with lights, a ballot box, a thermometer, a row of
   numbered items. Each has a few states and moves when its word is said.
2. **Places dressed for the topic:** a ready place plus up to four things from the script and a neon sign: the laundromat
   gets five numbered T-shirts. No new AI-made rooms.

Last because it's the hardest and nothing else needs it. After part 6 we decide whether it's still worth doing.

**Done when:** a video uses one reacting prop correctly and one dressed place, with nothing standing in front of her.

## Approaches we considered

| Approach | For | Against |
|---|---|---|
| **A. The script decides (picked 2026-12-15)** | No style to pick; videos differ because their stories differ | A small model mislabels some sentences |
| B. Keep the kinds, pick one automatically | Little work | Picked before the script exists, and the picture stays the same: today's problem |
| C. Two more kinds, Lab Note and Desk | Can't break anything | You still pick; 23 kinds that look alike |

## How it gets built

1. **Each part:** a detailed build plan, then superpowers agents build it task by task. One agent writes code and tests, a
   second one reviews it, I check the result.
2. **One writer at a time** on shared files.
3. **Still mock-ups** in our pixel look for parts 1 and 5, sent to you while the work goes on.
4. **End of a part:** all tests pass, I commit and push to `main`, you pull and restart, I render a test video in production
   and check its frames.

## Where things go in the code

| Piece | Where | Notes |
|---|---|---|
| Sentence text | new `pipeline/sentence_text.py`, called from `run_episode.write_captions` | word times from `word_t`; widths measured, not guessed; drawn at render resolution |
| Switch | `ep["captions"]["style"] = "build"` | `caption_look`, the title card, transitions and sparkle all follow this one value |
| Transitions | the ffmpeg chain beside the `wipe` code | between beat groups only; `look.line_flash` gives way |
| Sounds | beside `sfx_events` | `cue_events` returns nothing in Story mode (`simple`): the sparkle must not live behind that check |
| Status tags | `overlays.py` kind `status` | `hud_always` in the method |
| Pictures | new `pipeline/visuals.py`; `comfy.txt2img`, `comfy.object_sprite`; the picture model checks (as `make_set.judge_picture`) | shot `visual {kind, subject, word, where}`; cache `assets/visuals/`, gitignored; cutting needs `tools/voice-venv` (production) |
| In the scene | new `pipeline/blender_visuals.py`, `blender_sets.picture_part` | planes shown and hidden by scale at their word |
| Boards, screen | a `screen` rectangle on the place or prop | `projector_screen` is usable; `set_bases.w_board` and `whiteboard_stand` need a blank version |
| Facts | `llm_writer.research`, `factcheck.article` / `relevant` | title and link must reach the episode; fetched pages are data: text only, size and time limits, public addresses only |
| The method | new `pipeline/method.py` (labels, staging), one internal entry in `templates.TEMPLATES` | shot `job`, episode `staging`; off limits to `story_editor.plan`'s own plot and `stay_put`; must work with `simple=True` |
| Turn, numbers | `run_episode.TURN_RX` / `turn_line` | reuse |
| Moving camera | `blender_build` `GLIDE` | exists as a setting; needs one drift per sentence |
| Auto-make | `server.py` idle batch, `weekly.kind_rank`, `autopick`, `randomvid`, `ideas.TEMPLATE_IDS` | the first two take every entry of `TEMPLATES`: the new entry needs a "not yet" mark there |
| Learning | `learn.DIMS` | add staging |
| The check | `review.py` | new: text over her face, a chosen picture that never showed |

New text-only shot fields go in `SHOT_SKIP` and its copy in `web/js/vtimeline.js`, so frames are reused.

## Risks

1. **Wrong labels.** Code handles the clear ones, the rest fall back to her talking, and you can change any clip.
2. **Wrong or odd pictures.** The fallback is words or nothing.
3. **Too much on screen.** One big thing at a time; a card, a picture and a big word never share a sentence.
4. **Longer renders.** At most 8 pictures a video, reused.
