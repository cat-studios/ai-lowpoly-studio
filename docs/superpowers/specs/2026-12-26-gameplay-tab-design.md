# Gameplay tab: design

Status: approved by the user on 2026-12-26, with the gameplay exception below. The trial (part 0) is done.
Parts 1 and 2 are built (2026-12-27, not run in production yet). Next: part 3.

## What it is and why

A new **Gameplay** tab. The user uploads a raw recording of a game they played. The studio finds the best moments, cuts them
together, crops them to a vertical Reel / TikTok (1080×1920), and the chosen main character comments over it from the bottom
right corner, like a VTuber. Uploading is all the user has to do. The tab is a video editor too: afterwards everything can be changed by hand.

Why: long recordings become short videos without another editing program, in the character's own voice and style.

**Goals**
- Upload and done: from raw recording to finished vertical video without another step, on the PC or the phone.
- The comments fit what really happens in the clip.
- It works by hand when every AI is off.

**Not in the first version:** live streaming, two characters at once, auto-made gameplay videos, wide (16:9) export, effects and
stickers beyond what is listed here.

**It has failed if** she talks about things that didn't happen, covers the action, or the editor loses someone's work.

## What the user decided

- The character is picked from the main characters.
- Two modes, chosen per video:
  - **Player:** it's her own gameplay. She says "I" and "my", makes excuses and brags.
  - **Teasing:** she is not the player. She watches the user play and teases them ("you").
- Bottom right corner, over the game.
- The upload is raw footage: the studio crops it and cuts it to the best moments.
- No upload limit.
- The tab is also a video editor: trim, cut, crop.
- **Upload and done:** the finished video comes out without any further step.
- The AI works out what happens in the game and writes the script itself. The user doesn't have to describe anything.
- An optional **Game** box names the game played, to help the local AI.
- **Pick a Steam recording** instead of uploading one.
- **Other players' names are blurred.**

## Approaches

| | How | Good | Bad |
|---|---|---|---|
| **A. Automatic, then editable (recommended)** | Upload, get a finished video. Open it in the editor to change a cut or a comment and make it again | No work, and mistakes can be fixed | A wrong comment is only seen in the finished video |
| B. Suggestions first | The studio stops after its suggestions and waits for a yes | Fewer wrong comments | Not "upload and done" |
| C. By hand | Cut and write everything | Always right | The most work |

A contains C: the editor works without any AI. The weak point of A is that the local picture model sees stills, not movement.
It gets several stills of each moment in order, so it can see what changed, and she only claims what is certain. A hint from the
user is possible but never needed.

## How it works for the user

```
 Gameplay
   [ Drop a recording here ]   or   [ Pick a Steam recording: game, date, length, picture ]
   Character [Lavender v]   Mode (Player) (Teasing)   Length [30-60 s v]
   Game (optional) [Minecraft v]      <- type it, or pick one used before
   > Give her a hint (closed; never needed)

   Uploading > Watching the game > Best parts > Cutting > Writing > Voice > Video        <- runs by itself

 Finished: [Watch]  [Edit]  [Post]

 Edit
   9:16 preview, her in the corner
   Recording  |----|##|-------|####|-----------|##|------|   ## = the parts used
   Video      [ clip 1 ][ clip 2      ][ clip 3 ]            drag, trim, split, delete
   Comments     "ez."      "wait no no no"    "that was lag" drag, edit, delete, + add
                                                             [Make the video again]
```

1. **Upload.** No size limit. Character, mode and length keep their last choice, so the file is the only thing needed.
2. **The rest runs by itself:** find the best parts, cut, crop to 9:16, write her comments, voice, render. The user can leave.
3. **Finished:** an ordinary video on the Videos page. Nothing is posted by itself.
4. **Edit, only if wanted.** Trim, split, reorder, delete, undo; speed and volume per clip; crop per clip by dragging the picture;
   comments with a feeling each. A comment belongs to its clip: when the clip moves, the comment moves with it.
   A small preview copy is made for this, because browsers can't play every recording (MKV).

## Steam recordings

- Steam's own game recording saves on this PC. The tab lists those recordings and the clips saved in Steam, newest first, with the
  game's name (so the Game box fills itself). The folder comes from Steam's own setting
  (`BackgroundRecordPath` in `localconfig.vdf`), or from Settings. The default folder is read too: recordings made before a move stay there.
- They are in small pieces (3 s each, HEVC); the studio joins a working copy. A long one can start later than piece 1.
  Steam's folder is **only read**: nothing in it is changed or deleted.
- Steam also notes the time of each achievement. Those are certain moments: they count before anything measured or seen. Not every
  game has them.
- A recording without sound (it happens) is said before the work starts, and the video is made without game sound.

## Other players' names

- Online games show other people's names (chat, kill list, scoreboard, over their heads). They are blurred before anything is posted.
- Blurred areas belong to a game: a ready list for well-known games, and boxes the user can draw once and that are kept for
  the next recording of that game. The vertical crop already cuts off part of them.
- On by default. For a game without areas the usual corners are blurred, and the finished video says "check for names"
  (as built: for the ready list too, most of its places are guesses).
- The limit: names that move (over a player's head) or a full-screen scoreboard aren't caught by fixed boxes. A part where the picture
  model reads a scoreboard is left out or blurred whole. It is a help, not a promise: the user looks before posting.
- The comments never say another player's name.

## How moments are found

1. **Measured, no AI:** sudden loudness, scene changes and bursts of movement (ffmpeg) give a list of candidates.
2. **Speech, if there is any:** when the user talks in the recording, words like "no way" count (Whisper, already installed in production).
3. **Watching:** the local picture model gets 4-6 stills of each candidate in order and says what is on screen, what changed and
   how it ended (won, died, fell, found something, nothing). A game named in the **Game** box is taken as
   true and given to both models, so they know its words (creeper, boss, lap). Left empty, the AI works it out: the name if a title,
   a menu or the file name says so, else only the kind of game. A name it only guesses is never said. Knowing the game never
   counts as having seen something: what happened still has to be in the stills.
4. **A choice:** the text model picks the best parts from those descriptions, so that they tell a small story: a start, trouble, an
   ending. Cuts start a little before the moment and end a little after it.

Without AI, step 1 alone chooses the parts. Crop: on the character the player controls, found by the picture model in stills about
1 s apart and followed calmly (the user, 2026-12-27: "no matter the game"); seen through its eyes = the middle. Without AI: the middle, unless the movement is
clearly elsewhere.

## Her comments

- The AI writes the whole script from what it saw, in one go, so later comments can refer to earlier ones.
- Only what was seen (and the hint, if there is one). Unsure = a reaction that fits anything ("okay. okay okay okay."), never a claim.
- **Style (the user's choice): a mix.** Mostly short, natural reactions, plus one absurd excuse or running joke that comes back at
  the end. Several drafts and a judge, as for scripts; worn-out phrases ("seriously", "oh come on") are not allowed.
- Short, about every 4 seconds (the user, 2026-12-27: she should talk more), with gaps so the game can be watched. The first within two seconds, the last on the ending.
- The usual content rules hold: adult audience, nothing explicit, no slurs. Teasing is about the play, never the person.

## Her on screen

- Rendered by Blender from the thighs up with a see-through background, in the usual low-poly look, then laid over the game in chunky pixels
  (look C, the user's choice of four examples on 2026-12-27, at the size shown).
  The game itself stays sharp: no VHS filter on it.
- She looks towards the game, plays small idle movements, and reacts with the feeling of each comment. Lip sync as today.
- Placed in the corner at the bottom edge of the picture (the user's choice with look C). Size and left / right can be changed.
  The captions stay clear of Instagram's and TikTok's buttons.
- Captions in the user's style, never over her face.

## Sound

- Her voice at the usual loudness, dry. The game gets quieter while she talks.
- Game sound: on, quiet or off. A recording with several sound tracks offers a choice per track (so a microphone can be left out);
  with one track, voice and game can't be separated.

## Constraints

- **Exception to a content rule, approved by the user:** games show copyrighted characters, which the studio otherwise never
  shows. The exception covers only gameplay recordings the user uploads or picks from Steam. The studio still never draws or models them.
- Footage stays on this PC: only the local AI sees it, also when cloud AI is switched on.
- Recordings are personal data: their own folder, in `.gitignore`. Never deleted by the studio itself; they get their own entry
  under Free up disk space.
- No upload limit still means a full disk is refused, with the space needed and the space left. A broken upload can go on where it stopped.
- The work is saved as the user goes. Editing never changes the recording.
- Gaming mode pauses these jobs like the others.
- Python stdlib and ffmpeg, no new dependency. Works at phone width.

## Order of work

Each part is usable by itself and is tested before the next one starts.

0. **Trial (done 2026-12-26, good enough to build):** 12 moments from two games, `qwen3.5:4b`. With the game's name the main thing was
   described right in 12 of 12, the exact result label in 9 of 12, 2-3 s a moment; dull menus scored 0-2 of 10 for excitement. Without
   the name it invented wrong ones. Small details are unreliable: comments keep to wins, deaths, falls, explosions, rewards. Two
   writing styles were tried on `gemma3:12b`; neither alone was good enough, hence the mix. The task was:
   let the local AI watch one or two real recordings and compare what it says with what really happens, with
   and without the game's name. Nothing is built.
   If it is too often wrong, the result goes to the user first, with the choices (a bigger picture model, or a hint).
1. **Upload and cut:** upload or a Steam recording, best parts, blurred names, crop, sound, finished video without her.
2. **Her in the corner:** written comments (Player and Teasing), voice, lip sync, feelings, captions. Now it is "upload and done".
3. **The editor:** change cuts, crop and comments, make it again.

## Left to the builder

File formats, module names, thresholds for the measurements, the exact size and position of the character (from test frames).
A finished video should be an ordinary entry on the Videos page, so posting, covers and stats work without changes.
