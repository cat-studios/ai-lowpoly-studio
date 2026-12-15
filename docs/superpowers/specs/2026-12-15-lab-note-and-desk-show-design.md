# Lab Note and Desk show: the whole plan

Status: **draft for your review, nothing is built.** Written 2026-12-15 from three Reels you sent (two "Side Quest" lab
notes, one "Project Kiri" desk video) and what we discussed.

## In one minute

Two new kinds of video. Your existing kinds don't change.

- **🧪 Lab Note:** she explains a myth, the study, the twist and the verdict, with big moving text and pictures that
  appear as she says them. Main place: a theatre stage with a screen behind her.
- **🗞 Desk show:** she sits close to the camera at a desk and tells one odd true story, with fact cards, a news ticker
  and a monitor that shows what she's talking about.

Built in six parts. You see and approve each part before the next one starts.

| Part | What you get | Size |
|---|---|---|
| 1. Text and rhythm | Sentence captions, the big last word with sparkle, a transition after each sentence | medium |
| 2. Pictures on cue | Pictures floating by her, on a board, or on the stage screen | large |
| 3. Facts and sources | Scripts built from a real source: a link or text you paste, or Wikipedia | medium |
| 4. Desk show | The desk place, fact cards, ticker, monitor with counting numbers | medium |
| 5. Lab Note | The script shape, series frame and two-sign ending | medium |
| 6. Props that act | A scale that tips, a needle that drops, places dressed for the topic | large |

## Why

Our videos tell the story with words while the picture mostly shows her standing there. In these Reels, every sentence
changes something you can see, so you can follow them with the sound off.

**It worked if:** a viewer with the sound off can say what the video was about, and you would post it without edits.

## What stays the same

- The N64 / VHS look. New text and pictures are drawn at the same low resolution, so they get the same chunky pixels.
  We borrow layout and movement, not the smooth look.
- Her close-ups. Both Side Quest videos keep their character tiny the whole time; we don't.
- Transitions are silent (your earlier decision), also when the place changes. In the two new kinds the sparkle is the only
  automatic sound; sounds you or the script ask for still play.
- Outside pictures are public domain only, nothing that needs credit.
- Nothing of theirs is copied: no names, characters, scripts or artwork.

## Not in this plan

Background music, smooth high-resolution text, real video clips, changing your existing kinds, and posting anything.

## Part 1: Text and rhythm

```
+----------------------+
| Your NOSE picks      |   small words grey, normal words white,
|  your perfect match? |   key words in colour
|  That's only         |
|  ██ HALF ██          |   the last strong word slams in: huge,
|                      |   a short glitch, particles, sparkle sound
|        (her)         |
+----------------------+
```

1. **Sentence captions** (`build`, a new caption look). Words appear as she says them and stay until the sentence ends.
   Each new line steps in slightly. Long sentences split at a pause into blocks of at most 4 lines.
2. **The big word.** One per sentence, at most. It's the last strong word; a number or a word like "no", "killed" or
   "twist" wins. Not every sentence gets one, and never two short sentences in a row. Colours come from a small fixed
   set; red is for "no", "wrong", "killed" and the twist.
3. **Sparkle.** The built-in sparkle plays, quietly, when a big word lands. You noticed it on the red words; I'd play it
   on every big word so it becomes the channel's habit, with a switch for red only.
4. **Transition after each sentence.** The picture smears sideways through dark and the next sentence starts clean:
   about 0.3 s, inside the pause that is already there, so the video gets no longer. A change of place uses falling
   pixel blocks instead.
5. **Her face stays clear.** The text block sits in the top third. On close-ups, where her face is, it moves below her
   chin.

**Who gets it:** the two new kinds, always. For any other video it's one switch in the editor (🔤 Text: "Big sentence
text"), off by default. That switch turns on captions, big word, sparkle and transitions together, and it's how we test
part 1 before the new kinds exist.

**What gives way at the top of the frame:** the title card isn't drawn when this text is on (the first sentence is the
title; the cover picture still has it). Lab Note's frame lives in thin strips at the very top and bottom edge, outside the
text block. Floating pictures stay beside her, below the text.

No 3D changes here, so changing any of it later is a quick re-render.

**Done when:** one existing script, rendered with this look, has readable text on a phone, no text over her face, and
every transition falls between sentences.

## Part 2: Pictures on cue

One picture maker, several places to show the result.

**What can be shown**

| Kind | Example | Made by |
|---|---|---|
| Icon | a pill, a heart, a nose | ComfyUI, cut out, with a soft glow |
| Photo | a volcano, a toaster | public-domain search (Openverse) |
| Big words | THE END | our code |
| Bars | two bars, almost equal | our code |
| Number | 46 %, or counting up to 4,003 | our code |
| Crossed out | a red X over any of these | our code |

All words and numbers are drawn by our code, because AI pictures get them wrong.

**Where it can be shown**

1. Floating beside or behind her, popping in on the word.
2. On a whiteboard (a taped-up photo or a marker drawing) or a blackboard (a chalk drawing).
3. On the stage screen behind her. New place: **Theatre Stage**, with red curtains, seats, aisle lights and a spotlight.
   She stands beside the screen and points at it. The camera shows her and the whole screen for two sentences, then her
   face for one.
4. On the desk monitor (part 4).

**How a picture is chosen**

1. The script is written first, as today. The writer doesn't deal with pictures.
2. A second AI step reads the finished script and picks for each sentence: a kind, a subject, and the word it appears
   on - or nothing. Code checks the answer: the word must be in the sentence, and any number must be one she says.
3. A real, concrete thing tries the photo search first. The picture model must say the photo matches. In my test
   "volcano eruption" and "brain diagram" found good ones, "human nose" found bees, "sweaty t-shirt" found nothing.
4. No good photo: ComfyUI draws it, and the picture model checks that too. Still no: big words, or nothing. A wrong
   picture is worse than none.
5. Every picture is kept and reused, with its source and licence saved beside it.

Photos showing a recognisable person are skipped. Brands and famous characters are skipped, as they are for props now.

**Who gets it:** automatic in the two new kinds only. In any other video you can add a picture to a clip by hand.

**In the editor:** each clip shows its picture, with Change (other search words), Upload my own, Move (float / board /
screen) and Remove.

**Done when:** a test video shows at least one picture in each of places 1-3, each appearing on its word, and the video
still renders with ComfyUI and the internet both off.

## Part 3: Facts and sources

Both new kinds claim true things, and the local model makes facts up when it has none. So the script starts from a source.

1. **You paste it.** A new box in the Script panel, "What is this based on?", takes a link or text. The studio reads the
   page and writes only from that. This is the reliable way.
2. **An idea brings it.** Ideas from news, Reddit and others already keep their link, so a Desk show made from one reads
   that page.
3. **Wikipedia.** With neither, we look the title up as now, but read the paragraphs about the title instead of only the
   first 1,500 characters.

I tested a free research database for finding studies automatically: 4 of 7 searches timed out and the rest mostly gave
papers about something else. It's left out.

**When there's no study in the source,** Lab Note doesn't invent one. It becomes: the claim → what we know → the catch →
the verdict. With no source at all, the editor warns you, and auto-make picks another kind.

**The "Source:" line** only names what we really read (the site or the article's title). No source, no line.

**The fact check** runs before rendering. Auto-made videos get their wrong lines rewritten, as now. For a video you make
yourself it shows the wrong lines with a fix you can accept.

This lowers the number of wrong facts but doesn't remove them. Read the script before you post.

**Done when:** a script from a pasted link uses only numbers found on that page, and a title with no source gives a
script with no made-up study.

## Part 4: Desk show

```
+----------------------+
| LAVENDER NEWS        |  small label
|                      |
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

1. **The place:** Desk Corner - a desk with a keyboard, a mug and notes, a window with city lights, posters, and a
   monitor at the side. She sits behind the desk, hands on it.
2. **Two cameras of its own:** front and close (most of the video), and from the side with the monitor in view when a
   sentence has something to show there.
3. **Fact card:** a title, one or two big numbers, what they mean, and the source. One card per fact.
4. **Ticker:** 3-5 short phrases from the script, scrolling slowly.
5. **Monitor:** shows any picture from part 2, and numbers that count up while she talks.
6. **The script:** one odd true story: what happened, the strangest detail, the number, "no, it doesn't mean...", a dry
   joke, and a question. Calm and deadpan; she barely moves.
7. **Captions:** 2-4 words in a dark box at her chest, numbers in colour, instead of part 1's big sentences: the card
   needs that space.

The label is her own name from the Characters page.

**Done when:** one Desk show made from a pasted link has no text overlapping other text, and every number on a card is one
she says.

## Part 5: Lab Note

1. **The script:** myth → "that's only half true" → the study → the catch → the twist → the verdict → a question.
   10-14 short sentences, about 45 seconds.
2. **Series frame:** her name and "LAB NOTE 11", a 03 / 12 counter, a two-word chapter name (THE MYTH, THE STUDY, THE
   TWIST) and a thin progress line. A video gets its number at its first
   full render and keeps it when you re-render. A part 2 gets the next number, a remix keeps the original's. Previews and
   tests don't use one up. Deleting a video leaves a gap; you can type another number in the editor.
3. **Places:** starts on the Theatre Stage or in a place that fits the topic, and changes at most twice: at the study and
   at the twist.
4. **Two-sign ending:** two neon signs beside her (YES / NO, LEFT / RIGHT) that light up as she says each one, and a
   comment box that types the words.
5. **One request per video:** when your Instagram keyword ("Comment GRAVITY...") is on for a video, that replaces the two
   signs. Two requests at once would confuse people, and YES / NO comments get no automatic DM.

**Done when:** one Lab Note made from a pasted source makes sense with the sound off.

## Part 6: Props that act

1. **Six props that react:** a balance scale, a needle gauge, a globe whose lights change colour, a ballot box, a thermometer
   and a row of numbered items. Each has a few states (left / level / right, or 0-100) and moves when its word is said.
2. **Places dressed for the topic:** we take one of the 114 ready places and add up to four things from the script and a
   neon sign. The laundromat for the shirt study gets five numbered T-shirts and a WASH & FOLD sign. No new AI-made rooms.

This is last because it's the hardest and parts 1-5 work without it. After part 5 we decide whether it's still worth
doing.

**Done when:** a Lab Note uses one reacting prop correctly and one dressed place, with nothing standing in front of her.

## Approaches we considered

| Approach | For | Against |
|---|---|---|
| **A. Two new kinds (my pick)** | Your current videos can't break; Stats can compare the kinds | You only see the new style when you pick it |
| B. Turn it on for every kind | Every video changes at once | Each kind has its own text and pacing that would clash; hard to undo |
| C. Draw text and pictures with a web-page renderer (HyperFrames, used for the lock screen) | Smoother motion | Adds 10-15 s a stretch and a download; looks too clean for our style |

You haven't picked yet; approving this plan picks A.

## How it gets built

1. **For each part:** a detailed build plan, then agents build it task by task with the superpowers plugin. One agent
   writes the code with its tests, a second one that didn't write it reviews it. I check the result myself.
2. **One writer at a time** where parts share the same files; separate pieces run side by side.
3. **Pictures before code:** for parts 1 and 4 you get still mock-ups in our pixel look first, so you can change sizes
   and colours cheaply.
4. **At the end of each part:** all tests pass, I commit and push to `main`, you pull and restart, I render one test video
   in production and check its frames, and you say yes or no to the next part.
5. **Auto-make leaves both kinds alone** until you have approved a finished video of each. After that they join the
   rotation.

## Where things go in the code

For the builders.

| Piece | Where | Notes |
|---|---|---|
| Caption looks | `run_episode.CAPTION_STYLES`, `write_captions` | `build` gets its own drawing function; word times come from `word_t`; widths must be measured, not guessed |
| Transitions | the ffmpeg chain in `run_episode` beside the `wipe` code | between beat groups only; an ASS / ffmpeg effect, so frames are reused |
| Sounds | beside `cue_events`, `sfx_events` | `cue_events` returns nothing in Story mode (`simple`), so the sparkle must not live behind that check; trigger-word, arrival and whoosh sounds are off in the new kinds |
| Pictures | new `pipeline/visuals.py` (choose, find, draw, cache) | shot field `visual {kind, subject, word, where}`; cache in `assets/visuals/`, gitignored |
| Photo search | `openverse.py` | add images beside sounds; licences `cc0,pdm` only |
| Icons | `comfy.object_sprite` + `sprite_cut.py` | needs `tools/voice-venv`, so production only; dev uses stand-ins |
| In the 3D scene | new `pipeline/blender_visuals.py`, `blender_sets.picture_part` | one plane per picture, shown and hidden by scale at its word |
| Screen and board sizes | a `screen` rectangle on the ready place or stock prop | `projector_screen` in `r_cinema` is usable. The `r_classroom` board (`set_bases.w_board`) and `whiteboard_stand` have drawings built in: both need a blank version |
| Cards, ticker, frame | `overlays.py` | must show even when on-screen extras are off in Settings: `hud_always` |
| New kinds | `templates.py`, `HOMES`, `EXTRAS` | new director keys must be in `MOOD_KEYS` and still work with `simple=True` |
| Script shape | `llm_writer.story_script`, `story_editor.plan` | Story mode adds its own problem / worse / turn plot to every kind outside `LIST_KINDS`, and allows one place change at most (`stay_put` removes the rest): both need an exception for these kinds |
| New places | `ready_sets.py` | Theatre Stage, Desk Corner |
| Facts | `llm_writer.research`, `factcheck.article` / `relevant`, `factcheck.TEMPLATES` | the writer keeps only the text today: title and link must travel through the API to the episode. `web/js/create.js` has its own copy of `TEMPLATES`. A fetched page is data: text only, size and time limits, public web addresses only |
| Auto-make | `server.py` idle batch, `weekly.kind_rank`, `autopick`, `randomvid`, `ideas.TEMPLATE_IDS` | the first two take every entry of `TEMPLATES`, so a "not for auto-make yet" mark must be checked there |
| The check | `review.py` | new: a chosen picture never showed, text over her face |

Frame reuse: a changed picture or place re-renders the 3D frames; a changed caption, card, ticker or transition doesn't, so
their fields go in `SHOT_SKIP` and its copy in `web/js/vtimeline.js`.
Previews make nothing new and use stand-in pictures. Old videos must render exactly as before.

## Risks

1. **Wrong or odd pictures.** The small picture model isn't a strict judge. The fallback is words or nothing, and you can
   swap any picture.
2. **Too much on screen.** Text, card, ticker and picture can fight. Rule: one big thing at a time.
3. **Longer renders.** New drawings take time on a graphics card that Blender shares. At most 8 pictures a video, and
   they're reused.
4. **The same stage every time** could get dull, which is why Lab Note may start elsewhere.

## Please decide

My pick is first. If you agree with all of them, just say "approved".

1. **Two new kinds**, or the new style everywhere?
2. **Sparkle on every big word**, or only on red ones?
3. **Names:** "Lab Note" is close to the "LUNA / LAB NOTE" in the Reel. I'd rename ours so it's yours, for example
   **"Lavender's Case File"** with "CASE 11". Or do you have a name?
4. **Skip photos with recognisable people**, or allow them?
5. **Order:** as in the table. The first new kind you could post comes after part 4. Or facts and desk show first (parts 3
   and 4, with a plain monitor)? You'd get something postable sooner, and the big text and pictures later.
