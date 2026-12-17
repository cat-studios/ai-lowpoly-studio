"""Guests, the part that needs no Blender: turning without a snap (Turn), and which bone of an imported person's
skeleton is which (bones_of), so blender_build.ModelRig can play every animation on it."""
import math
import re

TURN_S = 0.4                       # seconds a guest takes for a turn of up to TURN_A radians; a bigger one takes longer
TURN_A = 1.4
# our name -> the bone's name in a pack; shortcut: every rigged person in the library is Quaternius-made, so only their
# names are here - add the next maker's beside them
NAMES = {"hips": ("Body",), "spine": ("Abdomen",), "chest": ("Torso",), "neck": ("Neck",), "head": ("Head",),
         "arm": ("UpperArm.",), "forearm": ("LowerArm.",), "hand": ("Wrist.", "Palm."),
         "leg": ("UpperLeg.",), "knee": ("LowerLeg.",), "foot": ("Foot.",)}
NOT_NEEDED = {"handL", "handR"}
# gestures at the face that ended at the throat on someone whose head starts HIGH_HEAD arm lengths above the shoulders
# (the modular men 0.37; her, the Animated Men and Women 0.27) -> one with the same meaning that reads
HIGH_HEAD = 0.32
SWAP = {"facepalm": "shake_head", "scratch_head": "shrug", "neck_rub": "shrug", "look_far": "look_around", "sob": "sad",
        "giggle": "laugh", "giddy": "celebrate", "beg": "shrug", "swoon": "celebrate", "yoga_tree": "stretch"}
SWAP_ALL = {"nom": "pat_belly"}                       # (on every one of them the bites went through the chin or beside the head)


def eased(fixes, cuts, last, w):
    """{frame: a correction} for frames 1..last from the exact ones {frame: (numbers)}: the largest within w frames, then
    the average over w frames. It starts before it's needed and leaves slowly, so a hand doesn't jerk when it meets the
    head (a plain follow-up filter lagged into it). Never over a cut."""
    none, out = (0.0,) * 6, {}
    edges = [1, *sorted(c for c in cuts if 1 < c <= last), last + 1]
    for a, b in zip(edges, edges[1:]):
        near = lambda f: range(max(a, f - w), min(b, f + w + 1))
        top = {f: max((fixes.get(g, none) for g in near(f)), key=lambda v: sum(x * x for x in v)) for f in range(a, b)}
        for f in range(a, b):
            mean = tuple(sum(x) / len(near(f)) for x in zip(*(top[g] for g in near(f))))
            if any(mean):
                out[f] = mean
    return out


def bones_of(names):
    """{"armL": "UpperArm.L", ...} for a skeleton's bone names, or None: not a person we know how to move."""
    out = {}
    for part, ways in NAMES.items():
        for side in ("L", "R") if ways[0].endswith(".") else ("",):
            got = next((w + side for w in ways if w + side in names), None)
            if got:
                out[part + side] = got
            elif part + side not in NOT_NEEDED:
                return None
    return out


def finger_of(name):
    """("Index", "L") for a finger bone, else None. Some packs have one bone for all four fingers."""
    m = re.fullmatch(r"(Thumb|Index|Middle|Ring|Pinky|Fingers)[1-3]?\.([LR])", name)
    return ({"Pinky": "Little", "Fingers": "Middle"}.get(m[1], m[1]), m[2]) if m else None


def one_line(shots, info, f):
    """Frames f - 1 and f are in beats of the same script line: mostly one camera, so no cut between them."""
    a, b = (next((s.get("beat_group") for s, i in zip(shots, info) if i["f0"] <= x < i["f0"] + i["n"]), None) for x in (f - 1, f))
    return a is not None and a == b


class Turn:
    """Which way a guest faces, frame by frame. What they should face jumps where a beat, a shot or an action starts
    (`fresh`): they turn there from where they were, the short way round."""

    def __init__(self, fps):
        self.frames, self.yaw, self.off, self.k = max(1, round(TURN_S * fps)), None, 0.0, 0
        self.n = self.frames

    def step(self, want, fresh=False, settled=False):
        """settled: nobody saw them turn (they come on, a hug ended with its line, a fall with its shot) - they stand there already."""
        if self.yaw is None or settled:
            self.off = 0.0
        elif fresh:
            self.off, self.k = (self.yaw - want + math.pi) % math.tau - math.pi, 0
            self.n = max(self.frames, round(self.frames * abs(self.off) / TURN_A))     # (half a circle in 0.4 s was a spin)
        self.k += 1
        u = min(1.0, self.k / self.n)
        out = want + self.off * (1 - u * u * (3 - 2 * u))
        if self.yaw is not None:
            out += math.tau * round((self.yaw - out) / math.tau)       # (179 -> 181, never 179 -> -179)
        self.yaw = out
        return out
