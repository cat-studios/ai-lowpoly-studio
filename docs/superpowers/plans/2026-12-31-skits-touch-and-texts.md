# Skits part 3: they touch, and they text

> For agentic workers: task by task, each with its own tests, a second agent checks each task. The constraints of `2026-12-30-skits.md` and
> `2026-12-30-skits-new-stories.md` still hold (look, voice, sound, modesty, privacy, no `blender_*` name, Cake heist stays as it is).
> The user said to go on (2026-12-31). Corrected the same day after a second agent had read it against the code.

**Goal (the user, 2026-12-31):** "look at the videos made by claude for advice"; "the ability for two characters to hug and kiss and such should be
possible. The text message idea I do like too".

## What the videos made by hand teach
- They touch after the last line, in silence; one touch a video, and it answers the joke. Hearts come with it, not in the middle.
- The camera is close, both faces in the picture. An arm across is nearly straight, so no elbow hides a face.
- The one who is touched reacts. When one pose hands over to another, both match at that moment.
- Stills showed that hug, kiss, kiss on the cheek, high five and holding hands work for two VRoid characters of different height: code moves
  the two until the points meet. Still to do there: hands that lie on the back, both faces to be seen in a hug.

## 1. Done: turning
`Person` sets the armature to XYZ; who is huffy and looks away keeps the face.

## 2. A touch is a scene of its own
`SCENE["touch"] = {"do": ..., "by": "a" | "b"}` or None. Such a scene has no lines, no things, view "both", both standing (`lean`: as the scene before,
standing or sitting), act "talk", event "none" or "hearts". So no act, line, blanket or thing is in its way.

`TOUCHES`: `hug`, `kiss` (short, on the mouth, eyes closed), `cheek_kiss` (`by` kisses, the other is surprised, then soft), `pat` (`by` on the head), `boop` (`by`, a
finger on the nose), `hold_hands`, `high_five`, `lean` (what two who are "cuddly" do already).

- **Clock:** 3 s, 3.5 as the last scene. Moment `"touch"`: they move from .4 s, are there at 1.2 s and stay until the end. High five and boop: a short touch, then back.
- **Hearts** (hug, kiss, cheek_kiss, lean) begin when they are there and rise above the heads, never across the faces.
- **`mend`:** `_scene` keeps the field; `_after` and `_pause` don't copy it; `_allowed` gives only "both", also a third time in a row; `_eventful` counts it;
  `_count`, `_trim`, `_enough_quiet` and `_enough_events` never remove, fill or change it; `_enough_events` adds no hearts to a story with a touch. At most one a story.
  With lines in the same scene the touch goes, not the lines. A place where nobody can stand: `lean`.
- **Never:** `kiss` and `cheek_kiss` when `story["couple"]` isn't true (they become `hug`); any touch of somebody asleep. A kiss is one short, sweet
  moment: clothes and hands stay where they are, hands only on back, shoulder, cheek, head or hand.
- **Edit page:** the scene says "They hug" instead of "Nobody says anything".

**Poses, `skit_touch.py`:** every touch has goals in the world (mouth, cheek, crown, nose, palm); a few rounds of moving spot, knees and head bring the points
together once a scene. It blends from the pose `Actor.play` gives to its own. Eyes and heads look at each other, `_focus` doesn't turn them to the camera.
Tests: points at most 2 cm apart for pairs of the same height and 10 and 20 cm apart; no jump over .06 m between two pictures (as slow as that needs);
no hand in a head or body; feet on the floor; camera above the hips; both heads in the picture. Stills of every touch with real characters, looked at.

**Sounds:** new names in `STORY_SOUNDS` and `skit_sound.py` (`s_hug` soft cloth, `s_kiss` tiny pop, `s_boop`, `s_clap`), made in code. Not `s_pop`: `skit.py` takes that for a cut.

## 3. Who may touch, and when (`skit_writer.py`, page)
- **Couple:** a box on the Skits page, "They're a couple (they may kiss)", unticked at first, remembered in the browser, stored in the story, through POST, `write` and "New story". An
  idea in which the two plainly kiss counts as ticked. A relative (sister, mother, cousin...) in the idea or a profile: never.
- **The idea names a touch** of the two (hug, kiss, cuddle, pat, boop, high five, hold hands): it is the last scene. A thing that is hugged ("hugs a cactus") isn't one of the two.
- **The idea says no to it** (not, never, hates, refuses, without, stop...): no touch at all in this story. Better none than a wrong one.
- **Else** the AI is asked in the question that already asks for faces: `"touch"`, one of the list or "none", only when the last line ends warmly. Code checks the answer.
- **Hand-built jokes:** a mark such as `(hug)` after the last line; `parse` keeps it. About ten get one where it answers the last line.

## 4. Texting skits
Story field `"texts": true`: a box on the page, "They text each other", or an idea that says text, message or chat.
- They are in two rooms. Every scene has one of them, view `one_a` / `one_b`, a phone in hand: new act `text` (stand, sit; both hands low, eyes on the phone, up at the
  viewer now and then). `_fit`, `_pause` and `_views` don't put the other one into the room, and turn-taking may repeat a view.
- **Every text is a bubble and is read aloud by who wrote it.** Bubbles stand where the captions stand, at the bottom, so never over a face: the newest, and the one before it
  above it, dimmer, when there is room. a left, b right, in their caption colours; at most three rows, else the newest alone in smaller letters. Drawn by `skit_beats.ass`
  at the same 216x384. A made-up app: no logo, no name of one. A soft pop (`s_text`) with each.
- Three dots before an answer, at most twice; "Seen" under a text without an answer, once, as a joke.
- **The turn:** they were close all along (next door, on the same couch). The last scenes have both, talk aloud with normal captions, and may end with a touch.
- Eight hand-built jokes; the AI fits the blanks as in the others. With an idea: the AI writes it as texts, same checks as any own story.
- The texts are lines: only in the skit's file, never in commands, logs or trace.

## 5. Together
All tests, stills of one touching and one texting skit from hand-written stories (no AI, no voices, no full render), docs, push. The user makes the first real one.

## Not in it
Red cheeks (skits have none), touches on the couch or in bed other than leaning, handing things over, a TV, hiding under a blanket, touches in the normal videos (they have hug and kiss of their own).
