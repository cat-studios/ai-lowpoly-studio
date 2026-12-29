"""
Animations as data: timed keyframes that name poses from a small vocabulary of poses checked by eye in renders.
Phase 1 of "animations made on the fly": the format, the pose vocabulary and the sampler. blender_build plays
every animation in the library like a built-in one (ANIMS), with the usual breathing, blinks and smoothing on top.
The AI generator (later) writes this same format, so it can only combine poses that are known to look right -
raw joint angles guessed by a model (or by hand) read as salutes and waves (see the facepalm notes in docs/claude-history.md).

An animation (assets/anims/<name>.json, or BUILTIN below):
    {"name": "shrug", "description": "...", "length": 1.2, "loop": true,
     "keys": [{"t": 0.0, "R": "rest", "L": "rest"},
              {"t": 0.35, "R": "palm_up_out", "L": "palm_up_out", "head": "head_tilt", "body": "shoulders_up"}],
     "shake": [{"channel": "turn", "amount": 0.1, "speed": 6}]}
 - t in seconds from the start (looped animations repeat every "length" seconds)
 - "R"/"L": an ARM pose for that arm (missing = it keeps the last key's pose; "rest" = hanging relaxed)
 - "head"/"body": a HEAD / BODY pose (missing = neutral); "both": an ARM pose for both arms
 - between keys every value eases smoothly; "shake" adds a small wobble (trembling, head shakes)
Pose channels (blender_build pose dict): arm = swing forward (< 0 = forward), raise = lift out to the side,
rot = twist the upper arm (< 0 turns the bent forearm in across the body, > 0 up/out), elbow = bend (0..2.7, it
only bends forward). The same values work for both arms (blender_build mirrors them). Head/body are added.
"""
import json
import os
import math
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIB = ROOT / "assets" / "anims"
# words from the AI's brackets that are never body actions - the maker turned them into poses ("nya", "fast",
# "moon", "shine", "closer"...) and then every [nya] made her do that pose (production, 2026-11-27). Never made,
# and animations already saved under these names aren't used (they stay on Assets -> Animations to delete).
NOT_ACTIONS = set("""nya meow mew purr fast faster slow slowly quick quickly closer closerup closer_up close angle shot
moon sun star stars shine shining glow glowing sparkle sparkly seed noodle hold holding omega sideside side_side loop
boom bang zoom blink blinking drool drooling intense sound micro mid goofy dreamy eager sinister celebratory spoiler
drop_spoiler whisper whispering whispers shout shouting yell yelling loud quiet quietly softly confused chaos ghost ghostly shadow silhouette transparent
celebratory""".split())

# ---------------------------------------------------------------------------- the pose vocabulary
# arm poses: (arm, raise, rot, elbow) - most taken from the built-in animations that render well
ARM = {
    "rest":            (-0.06, 0.16, 0.0, 0.12),    # hanging relaxed (default pose)
    "slump":           (-0.2, 0.08, 0.0, 0.45),     # hanging, a little bent (tired, defeated)
    "hand_to_chin":    (-0.62, 0.3, -0.55, 2.2),    # think (was at her temple, beside her eye)
    "hand_at_mouth":   (-2.3, 0.0, -0.5, 2.3),      # hand at the mouth (oops, giggle, gasp, blow kiss) - clipcheck clean (was 7 cm in)
    "hand_over_eyes":  (-0.3, 1.0, 0.6, 2.4),       # palm on the forehead, elbow out (facepalm, "oh no", crying) - clipcheck: contact only (the forearm-across-the-face pose was 6 cm in)
    "hand_to_forehead": (-0.3, 1.15, 0.6, 2.4),    # fingertips at the brow, elbow out (salute, "phew", shading the eyes) - clipcheck clean (was 3.5 cm in)
    "arm_forward":     (-1.15, 0.5, 0.2, 0.35),     # thrown forward, open hand (blow kiss, "here!", offering)
    "reach_forward":   (-1.4, 0.2, 0.0, 0.15),      # straight out in front (grab, press, push)
    "point_side":      (-0.7, 1.0, 0.25, 0.22),     # pointing out to her side
    "wave_up":         (-0.25, 1.25, 1.45, 1.35),   # forearm up beside the head (wave, "hi!", swear an oath)
    "arm_up_high":     (-0.2, 1.75, 1.3, 0.7),      # fist pumped up high (celebrate, cheer)
    "hand_by_face":    (-0.5, 0.85, 1.1, 1.9),      # hand up beside the face (surprised, scared, "eek", "hands up")
    "fist_up":         (-0.55, 0.5, 0.0, 1.4),      # fist raised in front (angry, determined, "let's go")
    "across_body":     (-0.55, 0.05, 0.0, 1.2),     # forearm across the tummy (holding the other elbow, shy)
    "palm_up_out":     (-0.5, 0.55, 0.9, 1.3),      # forearm out, palm up (shrug, "who knows?", presenting)
    "hand_on_hip":     (0.35, 1.0, -0.7, 1.6),      # hand on the hip, elbow out (sassy, proud) - clipcheck: clean (was 0.55 raise: 5 cm into her chest)
    "behind_back":     (0.45, 0.2, 0.0, 0.6),       # arm behind her back (shy, innocent, hiding something) - clipcheck clean (raise 0.1 was in her thighs)
    # both arms (use "both"), each picked from rendered variants (2026-11-25):
    "hands_on_head":   (-0.45, 1.9, 1.7, 2.4),      # hands behind/on the head, elbows out (relaxed, "oh no", stunned)
    "praying_hands":   (-0.75, 0.15, -0.5, 2.0),    # hands together under the chin (please, pleading, hoping)
    "arms_crossed":    (-0.85, 0.15, -1.2, 1.9),    # arms folded low, hands tucked (grumpy, "no", stubborn) - both arms alike read as an "X": her own gestures use blender_build.FOLDED
    "cover_ears":      (-0.15, 1.0, 1.0, 2.6),      # hands over the ears (too loud, "la la la", not listening)
    "hug_self":        (-0.95, 0.55, -1.0, 2.1),    # hands to the other shoulders (cold, scared, cosy, shy)
    # gestures for "show it, don't just say it" (a viewer, 2026-12-03), each picked from 2-3 rendered variants:
    "arms_wide":       (-0.5, 1.1, 1.0, 0.9),       # both: arms out wide, forearms up ("this big!", "huge")
    "hands_small":     (-1.0, 0.2, -0.45, 0.9),     # both: hands together in front of the chest ("tiny", a pinch)
    "finger_up":       (-0.8, 0.5, 0.9, 1.7),
    "pat_up":          (-0.95, 0.25, -0.5, 0.45),   # reaching down to you, palm down (patting: with pat_down) -
    "pat_down":        (-0.8, 0.25, -0.5, 0.3),
    "pov_pat_up":      (-1.75, 0.3, -0.85, 0.55),  # the same seen through your eyes: her palm comes down over the lens
    "pov_pat_down":    (-1.15, 0.3, -1.0, 0.45),    # (from any other camera this arm crosses her face)
    "hug_arms":        (-0.7, 1.1, 0.5, 1.2),      # both: arms round someone close in front (hands behind their back)
    "hug_open":        (-1.2, 0.85, 0.0, 0.45),    # both: arms held open to the lens ("come here", a hug for you)
    "hug_air":         (-1.25, 0.45, -0.85, 1.25),   # both: arms closed round nobody in front (hugging the viewer)
}
HEAD = {   # added to whatever the head is doing (nod > 0 = down; turn > 0 = to her left)
    "": {}, "head_down": {"nod": 0.45}, "head_back": {"nod": -0.35}, "nod_small": {"nod": 0.15},
    "head_tilt": {"tilt": 0.2}, "head_tilt_other": {"tilt": -0.2},
    "look_left": {"turn": 0.45}, "look_right": {"turn": -0.45}, "look_up": {"nod": -0.3},
}
BODY = {   # added to the body
    "": {}, "lean_forward": {"lean": 0.15}, "lean_back": {"lean": -0.12}, "slouch": {"lean": 0.1, "bob": -0.03},
    "crouch": {"bob": -0.14, "lean": 0.12}, "shoulders_up": {"bob": 0.02, "lean": -0.03},
    "twist_left": {"twist": 0.25}, "twist_right": {"twist": -0.25},
    "weight_left": {"shift": 0.03}, "weight_right": {"shift": -0.03},
}
ARM_KEYS = ("arm", "raise", "rot", "elbow")
SHAKE_CHANNELS = {"nod", "tilt", "turn", "lean", "sway", "shift", "bob"}


# ---------------------------------------------------------------------------- examples (built in)
# The hand-tuned facepalm / sneeze / blow kiss rebuilt in this format: they prove the format and teach the AI.
BUILTIN = {
    "x_facepalm": {"description": "Hand over the eyes, head drops: oh no, how embarrassing.", "length": 1.6,
                   "keys": [{"t": 0.0, "R": "rest", "L": "rest"},
                            {"t": 0.35, "R": "hand_over_eyes", "L": "slump", "head": "head_down"},
                            {"t": 1.6, "R": "hand_over_eyes", "L": "slump", "head": "head_down"}],
                   "shake": [{"channel": "nod", "amount": 0.04, "speed": 2}]},
    "x_sneeze": {"description": "Sneezes into her elbow: breath in with the head back, then snaps forward.",
                 "length": 1.6, "loop": True,
                 "keys": [{"t": 0.0, "R": "rest"}, {"t": 0.55, "R": "hand_at_mouth", "head": "head_back"},
                          {"t": 1.0, "R": "hand_at_mouth", "head": "head_back"},
                          {"t": 1.12, "R": "hand_at_mouth", "head": "head_down", "body": "lean_forward"},
                          {"t": 1.6, "R": "rest"}]},
    "x_blow_kiss": {"description": "Hand to the lips, then throws a kiss towards the camera.", "length": 0.8,
                    "loop": True,
                    "keys": [{"t": 0.0, "R": "hand_at_mouth", "head": "head_tilt"},
                             {"t": 0.3, "R": "hand_at_mouth", "head": "head_tilt"},
                             {"t": 0.5, "R": "arm_forward", "head": "head_tilt"},
                             {"t": 0.8, "R": "hand_at_mouth", "head": "head_tilt"}]},
    # talking gestures the director picks from a beat's words (autodirect.GESTURE_CUES) - real names, so they're
    # listed in catalog.ANIMS and can be written in scripts too: [show_big] ...
    "show_big": {"description": "Arms thrown out wide, leaning back a little: this big! huge!", "length": 1.4,
                 "keys": [{"t": 0.0, "both": "rest"}, {"t": 0.45, "both": "arms_wide", "body": "lean_back"},
                          {"t": 1.4, "both": "arms_wide", "body": "lean_back"}]},
    "show_small": {"description": "Hands close together in front of her chest, head tilted: tiny!", "length": 1.4,
                   "keys": [{"t": 0.0, "both": "rest"},
                            {"t": 0.4, "both": "hands_small", "head": "head_tilt", "body": "lean_forward"},
                            {"t": 1.4, "both": "hands_small", "head": "head_tilt", "body": "lean_forward"}]},
    "count_off": {"description": "One hand up by her shoulder, a little nod: number one, first...", "length": 1.4,
                  "keys": [{"t": 0.0, "R": "rest"}, {"t": 0.4, "R": "finger_up", "head": "nod_small"},
                           {"t": 1.4, "R": "finger_up", "head": "nod_small"}],
                  "shake": [{"channel": "nod", "amount": 0.05, "speed": 5}]},
    "hug": {"description": "A warm hug: arms round the one in front of her, head tilted, swaying a little",
            "length": 2.0, "hold": True, "keys": [{"t": 0.0, "both": "rest"},
                                    {"t": 0.45, "both": "hug_arms", "head": "head_tilt", "body": "lean_forward"},
                                    {"t": 2.0, "both": "hug_arms", "head": "head_tilt", "body": "lean_forward"}],
            "shake": [{"channel": "sway", "amount": 0.04, "speed": 2}]},
    "hug_you": {"description": "Arms open wide to you, then a warm squeeze in the air (a hug for the viewer)",
                "length": 2.0, "hold": True, "keys": [{"t": 0.0, "both": "rest"},
                                        {"t": 0.4, "both": "hug_open", "head": "head_tilt"},
                                        {"t": 1.2, "both": "hug_open", "head": "head_tilt"},
                                        {"t": 1.6, "both": "hug_air", "head": "head_tilt", "body": "lean_forward"},
                                        {"t": 2.0, "both": "hug_air", "head": "head_tilt", "body": "lean_forward"}],
                "shake": [{"channel": "sway", "amount": 0.04, "speed": 2}]},
    # POV videos (2026-12-03): she reaches to the lens and pats your head
    "pat": {"description": "Reaching out to you and patting your head, softly", "length": 0.6, "loop": True,
            "keys": [{"t": 0.0, "R": "pat_up", "head": "head_tilt", "body": "lean_forward"},
                     {"t": 0.3, "R": "pat_down", "head": "head_tilt", "body": "lean_forward"},
                     {"t": 0.6, "R": "pat_up", "head": "head_tilt", "body": "lean_forward"}]},
}
# "pat" on a POV shot (blender_build plays it instead)
POV_PAT = {"length": 1.0, "loop": True,
           "keys": [{"t": 0.0, "R": "pov_pat_up", "head": "nod_small", "body": "lean_forward"},
                    {"t": 0.15, "R": "pov_pat_up", "head": "nod_small", "body": "lean_forward"},
                    {"t": 0.5, "R": "pov_pat_down", "head": "nod_small", "body": "lean_forward"},
                    {"t": 0.6, "R": "pov_pat_down", "head": "nod_small", "body": "lean_forward"},
                    {"t": 1.0, "R": "pov_pat_up", "head": "nod_small", "body": "lean_forward"}]}


# ---------------------------------------------------------------------------- library
def slug(name):
    return re.sub(r"[^a-z0-9]+", "_", str(name or "").lower()).strip("_")[:32]


def validate(a, name=""):
    """A clean animation, or raises ValueError saying what's wrong (unknown pose, bad times...)."""
    if not isinstance(a, dict):
        raise ValueError("an animation is a JSON object")
    keys = a.get("keys")
    if not isinstance(keys, list) or not keys:
        raise ValueError("it needs a list of keys")
    out, last_t = [], -1.0
    for k in keys[:24]:
        if not isinstance(k, dict):
            raise ValueError("each key is an object")
        t = float(k.get("t", 0.0))
        if t < last_t:
            raise ValueError(f"key times must go up (got {t} after {last_t})")
        last_t = t
        c = {"t": round(max(0.0, min(30.0, t)), 3)}
        both = k.get("both")
        for side in ("R", "L"):
            pose = k.get(side, both)
            if pose is not None:
                if pose not in ARM:
                    raise ValueError(f"unknown arm pose '{pose}' (known: {', '.join(ARM)})")
                c[side] = pose
        for slot, table in (("head", HEAD), ("body", BODY)):
            pose = k.get(slot) or ""
            if pose not in table:
                raise ValueError(f"unknown {slot} pose '{pose}' (known: {', '.join(x for x in table if x)})")
            if pose:
                c[slot] = pose
        out.append(c)
    shakes = []
    for s in (a.get("shake") or [])[:3]:
        if isinstance(s, dict) and s.get("channel") in SHAKE_CHANNELS:
            shakes.append({"channel": s["channel"], "amount": max(0.0, min(0.3, float(s.get("amount", 0.05)))),
                           "speed": max(0.5, min(30.0, float(s.get("speed", 6))))})
    length = float(a.get("length") or out[-1]["t"] or 1.0)
    return {"name": slug(a.get("name") or name), "description": str(a.get("description") or "")[:200],
            "length": round(max(0.2, min(30.0, length)), 3), "loop": bool(a.get("loop")),
            "keys": out, "shake": shakes, **({k: a[k] for k in ("by", "checked", "created", "problem", "needs_room", "request", "score", "verified", "aliases", "hold") if k in a})}


def library():
    """name -> animation: the built-in examples, then assets/anims/*.json (a file wins over a built-in)."""
    out = {n: validate(dict(a, name=n)) for n, a in BUILTIN.items()}
    extra = os.environ.get("ANIMLIB_EXTRA")        # animgen's check render: a candidate that isn't saved yet
    files = sorted(p for p in LIB.glob("*.json") if not p.name.startswith(".")) if LIB.exists() else []   # not .not_actions.json
    for p in files + ([Path(extra)] if extra and Path(extra).exists() else []):
        try:
            a = validate(json.loads(p.read_text(encoding="utf-8-sig")), p.stem)
            out[a["name"] or p.stem] = a
        except Exception as exc:              # a broken file never breaks a render
            print(f"[anims] {p.name} skipped: {exc}")
    return out


def aliases():
    """Old name -> current name of every renamed animation (Assets -> Animations -> ✏️): old scripts still work."""
    return {old: n for n, a in library().items() for old in (a.get("aliases") or []) if old != n}


def save(a):
    a = validate(a)
    LIB.mkdir(parents=True, exist_ok=True)
    (LIB / f"{a['name']}.json").write_text(json.dumps(a, indent=1), encoding="utf-8")
    return a


# ---------------------------------------------------------------------------- sampling
def _smooth(u):
    u = max(0.0, min(1.0, u))
    return u * u * (3 - 2 * u)


def _channels(k, prev):
    """Absolute arm values + additive head/body values of one key (arms it doesn't name keep prev's pose)."""
    v = {}
    for side in ("R", "L"):
        pose = k.get(side) or prev.get(side) or "rest"
        for name, val in zip(ARM_KEYS, ARM[pose]):
            v[name + side] = val
    for slot, table in (("head", HEAD), ("body", BODY)):
        for name, val in table.get(k.get(slot, ""), {}).items():
            v[name] = v.get(name, 0.0) + val
    return v


def resolved_keys(a):
    """[(t, channel values)] with the arm poses carried forward from key to key."""
    out, prev = [], {}
    for k in a["keys"]:
        v = _channels(k, prev)
        prev = {s: k.get(s) or prev.get(s) for s in ("R", "L")}
        out.append((k["t"], v))
    return out


def joint_u(channel, a, b, u):
    """Easing per joint between two poses: an elbow that bends more gets there first, one that straightens goes
    last - moving every joint together swung the arm out straight halfway (a T-pose between rest and a hug)."""
    if not channel.startswith("elbow") or a == b:
        return u
    return u ** 0.55 if b > a else u ** 1.8


def _noise(n, seed):
    """A steady 0..1 number for (cycle, seed)."""
    x = math.sin(n * 12.9898 + seed * 78.233) * 43758.5453
    return x - math.floor(x)


def _cycle(a, t, seed):
    """(cycle number, time inside it) for a looped animation. Every cycle after the first runs a little faster or
    slower and about half start after a short pause: an exact repeat every "length" seconds read as a machine. The
    first cycle is the animation as made (and as checked)."""
    L, start, n = a["length"], 0.0, 0
    while True:
        ln = L if n == 0 else L * (0.87 + 0.26 * _noise(n, seed))
        pause = 0.0 if n == 0 else L * 0.3 * max(0.0, 2 * _noise(n + 500, seed) - 1)
        if t < start + pause + ln or n > 5000:
            return n, max(0.0, t - start - pause) * L / ln
        start += pause + ln
        n += 1


def sample(a, t, keys=None, seed=0):
    """Channel values at time t: {"armR": ..., "nod": ...}. Arm values are absolute, the rest are added.
    seed: looped animations vary from cycle to cycle (blender_build passes one per script line)."""
    keys = keys or resolved_keys(a)
    amp = 1.0
    if a["loop"] and a["length"] > 0:
        n, t = _cycle(a, t, seed)
        amp = 1.0 if n == 0 else 0.85 + 0.3 * _noise(n + 900, seed)
    if t <= keys[0][0]:
        v = dict(keys[0][1])
    elif t >= keys[-1][0]:
        v = dict(keys[-1][1])
    else:
        i = next(j for j in range(1, len(keys)) if keys[j][0] >= t)
        (t0, v0), (t1, v1) = keys[i - 1], keys[i]
        u = _smooth((t - t0) / max(1e-6, t1 - t0))
        v = {n: v0.get(n, 0.0) + (v1.get(n, 0.0) - v0.get(n, 0.0)) * joint_u(n, v0.get(n, 0.0), v1.get(n, 0.0), u)
             for n in set(v0) | set(v1)}
    if amp != 1.0:                                  # head / body (added) a little bigger or smaller this time
        v = {n: (x if n[-1] in "RL" and n[:-1] in ARM_KEYS else x * amp) for n, x in v.items()}
    for s in a.get("shake") or []:
        v[s["channel"]] = v.get(s["channel"], 0.0) + amp * s["amount"] * math.sin(t * s["speed"] * math.tau / 2)
    return v


def describe_for_ai():
    """The vocabulary as text, for the generator's prompt (phase 2)."""
    return ("arm poses (R, L or both): " + ", ".join(ARM) + "\nhead poses: " + ", ".join(x for x in HEAD if x)
            + "\nbody poses: " + ", ".join(x for x in BODY if x))
