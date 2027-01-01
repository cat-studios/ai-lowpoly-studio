# The 3D view (step 7): how it can work without mistakes

2027-01-01. Tried out with a throwaway page, measured against Blender, not built. Nothing in the studio's code was changed.
Film of the try-out: `view3d-demo.mp4` (23 s, the real page; the wait for Blender is shortened, the page says how long it took).

## The answer
**One scene works, with one correction.** Blender builds the shot as always. The browser gets that scene *without* the changes by hand,
and both sides add the changes with the same small sum. So:
- opening a shot asks Blender once; after that every drag, Undo and Play is instant, and the file stays good while you change things;
- the sum exists twice (Python and JavaScript, about 60 lines each). That is the only second copy, and a test has to compare them.

## How it works
1. **Blender** builds the scene as for a video. A new script reads out one shot: the shapes once (`shapes.glb`) and, for every frame, where each
   thing, each of her 207 bones, her face and the camera are, and what is hidden (`tracks.bin`, `shot.json`).
2. **The browser** puts everything exactly there. It doesn't work out any movement itself and never plays between two frames.
3. **A change** is a few numbers in the shot. The page adds them on top; `blender_build` does the same after its own movement.
4. **What opens at once**: the shot's picture that the timeline already has, with "Opening in 3D…"; then the scene takes its place.

## The data (in the shot; field `hand`, missing = untouched)
```json
"hand": {
  "v": 1,
  "moves": [
    {"who": "main", "part": "all",   "by": [0.5, 0, 0], "turn": 0.6, "at": 0.4, "how": "on"},
    {"who": "main", "part": "handL", "by": [0.1, -0.3, 0.4], "at": 0.5, "how": "soft", "s": 0.6},
    {"who": "set:st_pouf:16", "part": "all", "by": [-0.5, 0.2, 0], "at": 0, "how": "on"}
  ],
  "camera": {"from": {"pos": [0.8, -2.4, 1.3], "look": [0.1, 0, 1.0]}, "to": {"pos": [-0.3, -1.9, 1.5], "look": [0.4, 0, 1.1]}}
}
```
- `who`: `main`, a co-star's id, a cast name, or `set:<kind>:<number in the place>`. `by`: metres. `turn`: radians.
- `part`: `all`, `handL/R`, `footL/R`, later `hips`, `head`, `elbowL/R`, `kneeL/R`. A part's `by` is in the body's own directions, so it stays right when she's turned.
- `at`: the moment as a share of the shot (0 to 1), so a longer or shorter voice doesn't break it. `s`: how far "softly" reaches, in seconds.
- `how`: `now` = this frame; `soft` = fades in and out around it; `on` = eases in for 0.3 s and stays to the end.
- Several changes add up, in the order made. Undo takes the last one off. "Back to the studio's own" removes `hand`.
- `camera` replaces the studio's camera move in that shot; without it the studio's own way stays. No `to` = it stands still.
  Built with three more fields: `follow` (who it goes along with; `pos` and `look` then count from where they are), `place` (the set it was put in: in another
  one it's removed) and `part` (`[0.4, 1]`: a shot that was cut has this share of the way, so the cut is exact).

## Measured
Test video: living room, 4 shots, 440 frames, the clothed catgirl, a drawn guest, a held mug. 10 moments a shot, 3,350 to 5,137 points each
(body, face, guest, mug, room, furniture), in pixels of a 1080 × 1920 picture. Blender's answer comes from `world_to_camera_view`.

| What | Largest difference | Over 2 px |
|---|---|---|
| Untouched: talking / walking / holding a mug / with a guest | 0.23 / 0.04 / 0.08 / 0.07 px | 0 |
| Changed on both sides: moved 0.5 m, turned, hand and foot pulled, pouf moved, camera from-to | 0.14 / 0.04 / 0.10 / 0.09 px | 0 |
| The changed scene read out of Blender again | the same | 0 |
| Before the fix: she's moved, the studio's camera left as it is | **36 px** | 1311 of 2150 room points |
| Ordinary glTF file with movement, default settings | up to 2.6 m wrong | most people |
| The same with two extra switches | 0.23 px, but 134 px with its own camera | 0 |

The 36 px: the studio's camera aims at her head, so it swung along when she was moved. Fix: read the camera's way first, then pin it.

| Time and size | |
|---|---|
| Open a shot from the video's saved scene | 7 to 8 s (4 s of it is the read-out; the rest is Blender starting) |
| No saved scene (never rendered, or "Free up disk space") | about 19 s more to build it |
| The computer very busy with other work | 30 to 60 s |
| The second time | 0.2 s |
| Ordinary glTF with movement, only the export | 6 to 12 s |
| Size a shot | 3.9 MB, 2.2 MB packed; shapes can be shared by the shots of one place, then about 1.4 MB a shot |
| Placing everything for one frame in the browser | 0.8 ms |

**Not measured**: a real rendered frame beside the 3D picture (no renders allowed), sitting, jumping, falling, game maps, places without ground,
imported people with a skeleton, videos with several places, fingers and phones, pulling head, hips, elbows or knees. Each needs its test before its step is done.

## What doesn't work, and why
- **What an ordinary glTF file loses**: hidden / shown, the camera's lens shift, slanted parts (a turned thing inside a stretched one), fog, see-through
  shadows, the studio's materials. Reading places out ourselves avoids the first three; the look stays "close, not the same".
- **The light isn't the video's light**: no VHS look, simpler light, no fog. Places are right, colours are not. The page has to say so.
- **Smoke, confetti, fire, rain, flying pieces** aren't shown moving. After a change they follow in the video only if the changes go in *before* they are made.
- **Hair and skirt don't swing** from a move made by hand: they keep the swing of the original movement.
- **Dragging picked-out text**: after one drag the browser grabbed text instead of the pouf and the drag got lost. Fixed in the try-out; needs a test.

## What goes wrong by hand, and what holds it
| Trap | What holds it | What the user sees |
|---|---|---|
| Feet slide (a soft 42 cm move = 88 cm of gliding) | a body move counts from the shot's start by default; mid-shot she can walk there | "She'd glide. Let her walk?" |
| Feet in the floor, floating | dragging stays on the floor; lifting is its own handle with "put down" | "On the floor" snaps |
| A held thing left behind | it follows the hand and turns with her; it can't be dragged alone | "She's holding it: pull her hand" |
| Through furniture or a person | stopped at their edge. At other moments of the walk: checked over the whole shot | "Coffee table is in the way" |
| Camera in a wall | held 35 cm in front of the wall | "The wall is there" |
| Camera under a skirt | never more than 8° up at the hem, at **every** frame, on both sides (today's low cameras: 5 to 7°). While seated or in the air also today's `SEAT_CAM_Z` and `JUMP_CAM_Z` | "Not lower: the camera never looks up her skirt" |
| A leg lifted in a skirt | feet no higher than the knee in a skirt, knees together while seated | the foot stops |
| A pose no arm can do | the arm stretches as far as it is long; the elbow keeps its way of bending | "Her arm doesn't reach further" |
| The next shot starts elsewhere | a change ends with its shot | "In the next shot she's back at her place. Move her there too?" |
| Split | each half gets its part, `at` worked out again; the camera is cut at the same point | nothing jumps |
| Joined | the first shot's changes stay, the second's are moved behind them; one camera: the first's | "The second camera was taken off. Undo brings it back" |
| Longer or shorter voice | `at` is a share of the shot | nothing |
| Directed again | changes go with the old shots | asks first: "This removes your changes by hand in 3 shots" |
| Another place, character or outfit | things that no longer exist are taken out (`episode_edit.mend`); moves and poses stay | "The pouf isn't in this place: its change was removed" |
| The check's own second try (`--redo-shots`) | leaves shots with a camera by hand alone | "Camera by hand: not changed" |

## Three ways to build it
- **A. Own read-out, the same sum on both sides (recommended).** Exact, instant while dragging, opens fastest. Cost: the sum exists twice; a test compares them.
- **B. Ordinary glTF with movement.** Less code of ours. 6 to 12 s export, no hiding, no lens shift, and two forgotten switches put people 2.6 m wrong without a warning.
- **C. Blender works out every change.** No second sum. But 7 to 60 s of waiting after every drag: no good for trying things out.

## Where it goes in the code
- New `pipeline/byhand.py` (the sum and the limits), `pipeline/shot_export.py` (the read-out), `web/shot3d_web.py`, `web/js/shot3d.js`.
- In `blender_build.py` one call right **after the cameras are made** and before particles, hidden walls, lights and the face places,
  so all of those use the new places (it also has to update `loc`, `yaw` and `CAM_POS`).
- Careful there: `blender_rooms.hide` asks each camera for its first constraint. A pinned camera has none, so it would stop the render: fix together.
- Read-outs live in `build/shot3d/`, named after the picture key without `hand`, removed by "Free up disk space". Jobs in the `scene` lane.

## Old videos and the picture key
Checked: any change to `blender_build.py` changes every video's key, so an old video rendered again would draw all its frames once more. Nothing renders by itself.
**Way round it, checked**: the new lines stand between two marks and `picture_key` leaves them out; the key is then the same as before.
`byhand.py` isn't called `blender_*` and is counted only when a shot has `hand`. One change by hand renders that whole video again (today's rule).

## The steps
**7a, 7b and 7c are built** (`docs/claude-history.md`, 2027-01-01). Different from this page in 7c: between two places that look at about the same spot the camera goes
round it, not straight past it; a limit lifts it by one height for the whole shot, or evenly along its way; somebody in the air near it raises it to their jump height for the whole shot; a way through somebody isn't taken; while looking around a drag only turns the view, a tap picks. Whole-video furniture is kept in the video's own `hand.places`, by place.

**All**: at most 2 px on the test shots, saving and opening gives the same shot, Undo gives back exactly what was there, an untouched shot has the same key,
mouse and finger, 375 px wide. The comparison of both sums runs in the unit tests with stored numbers, and once for real in Blender before each push.
- **7a. Look and play.** Open, play, strip of pictures, "Look around". Done when: sitting, jumping, a map, two places and an imported person are measured too;
  one frame rendered **by the user's yes** lies on top of the 3D picture; closing and leaving stops the job.
- **7b. People and things.** Move, turn, lift, the three ways a change counts. Done when: held things, shadows, smoke and captions follow; nobody ends in furniture;
  split, join, retime and direct again behave as in the table.
- **7c. The camera.** Starts here, ends here, nearer, further. Done when: the hem, seat, jump and wall limits hold at every frame in Blender itself, not just in the page,
  also after she is moved towards the lens; walls and ceiling lamps hide for the new camera.
- **7d. Poses.** Hands and feet first, then head and hips, then elbows and knees. Done when: no joint bends the wrong way, hands stay off her eyes, skirt limits hold
  for legs, a pose fades in and out without a jump.

## Decided by the user (2027-01-01: "Yes, build it", after the demo)
1. three.js comes with the studio (MIT, its licence file beside it), so the 3D view works without the internet. viewer.html and the map picker use it too.
2. Way A. "This moment" holds for a blink (0.2 s), else it's a flicker.
3. Moved in the middle of a shot by 30 cm or more, somebody walks there instead of gliding.
4. The first time furniture is moved it asks: only this shot, or the whole video (picked beforehand).
5. The camera stays where it was put; "Follow" (somebody who walks) is a button in 7c.
6. Limits hold in Blender itself, not only on the page: walls, the hem, seated and jumping cameras.
