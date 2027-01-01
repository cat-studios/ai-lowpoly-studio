# Auto-make: one page, everything in turn (Marble, 2026-12-31)

**Why.** Auto-make should be easy to read and use all the studio can do. Of the 60 newest auto-made videos 57 stay in one place, 38 have no
second main character, none is a skit, none uses the method and none has clothes picked for it.

## What the user decided
- Design A, "Now, Next, Made": a page of its own with an on / off switch. Now with its steps, the next three each with a reason and Swap, then what was made.
- One slider, skits against She talks. It starts at half and half.
- The new She talks style (the method) and the old kinds are used equally, without waiting for 3 approvals. So of 4 videos: 2 skits, 1 method, 1 old kind.
- Kisses in auto-made skits: the catgirl with the puppygirl or with the ratboy. Relatives never, as now.
- Nothing auto-made goes on the post calendar by itself. The user presses Post.
- The weekly plan goes. Postiz drafts by hand stay.
- Never gameplay. No daily limit. It pauses on low disk, no AI, gaming. No test renders without a yes.

## Approaches
1. **A small saved plan, one video at a time** (chosen): `pipeline/automake.py` keeps the next three in `build/automake.json`, says why, and hands each to what
   makes it today (`batch.py`, `skit.py`). The page only reads that file.
2. Teach `batch.py` to make skits: one list, but it would mix two ways of making a video, and "next" would still not exist.
3. Only the page, on today's rounds: least work, but a round picks and forgets, so there is nothing true to show under Next.

## How it works
- **Turns**: whatever was used least lately comes next, counted when it's tried (a round of weak scripts doesn't block the other style). The slider sets the share of skits. No percent settings.
- **She talks**: `weekly.pick`'s ideas and kinds stay, also three scripts for one video. Method and old kinds in turn.
- **Skits**: a story marked weak isn't filmed, auto-make goes on (the jokes written by hand hardly ever are: nobody judges them). Only surprise stories (the jokes written by hand, best in the trials), now and then
  texting. From ideas: later, when invented stories are better. The second character and the touch take turns. Idea and lines never in commands, logs or trace.
- **Clothes**: `outfit_pick` when something clearly fits, else an outfit with the word "everyday" not worn for longest, only ones already tried on that character.
- **Company and places**: a second main character in about half of the old kinds; the place used least lately among those that fit; a new one only when none does.
- **Looks**: only the ones ticked in Settings. The local crew works along when it's switched on.
- **Made**: ready to look at / the check found something / posted. A story that was thrown out is one quiet line.
- **Swap** plans another video in that place; the idea isn't lost.

My own calls: brain rot keeps its one percent row, beside its words in Settings; a regular joins only when the topic fits, as now;
the switch and state stay at `/api/idle`; settings that go are ignored in the user's file, not deleted.

## Not in it
Gameplay, posting, learning from skits, a daily limit, new kinds of video.

## Steps, each tested, checked by a second agent and pushed by itself
1. **The plan**: `automake.py`, turns, reasons, the next three, one video a round, method without approvals. Old settings still there.
2. **Skits by themselves**: written, weak ones skipped, filmed; second character, touches, kisses for the two pairs, texting. Skits from ideas wait
   until invented stories are better.
3. **Clothes, company, places** in turn. Clothes: done for skits; She talks gets them with its new kind (Toffee). Places: done (Sherbet).
4. **The page** (agreed with Pixel first): Now, Next, Made, Swap, slider; the moon in the top bar opens it.
5. **Tidy up and the rule**: weekly plan, percent rows and calendar rows go; one line in CLAUDE.md: anything new is built into auto-make, or it says why not.
   A test keeps the list: a new kind, staging or touch that is neither used nor excused fails. CLAUDE.md under 50,000 characters.

After step 3 and after step 4 the user updates production and tries one real video. Only the user switches auto-make on.
