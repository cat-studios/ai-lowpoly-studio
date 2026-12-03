"""
Trippy pattern sets (the user, 2026-12-03, from a duo Reel whose world was a moving black-and-white marble swirl):
a floor and a dome all round covered in an animated op-art pattern (blender_opart.py). No props - the pattern is the
place. The pattern can change during the video: a shot's "pattern" (script [pattern: rings]) or, by itself, every
`change_every` script lines through the recipe's `kinds`.

    python pipeline/opart_set.py [--name "Marble Dream"] [--kind swirl|rings|stripes|checker|zebra]
                                 [--palette mono|candy|toxic|sunset|ice|lilac|neon] [--shape dome|tunnel]
                                 [--change-every 4] [--no-preview]

Recipe: theme "opart", `pattern {kinds: [...], colors: [dark, light], speed, scale, change_every}`.
"""
import argparse
import json
import random
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

ROOT = Path(__file__).resolve().parent.parent
SETS = ROOT / "sets"

KINDS = {   # what each pattern looks like (blender_opart builds them)
    "swirl": "liquid marble swirls",
    "rings": "rings rippling out from the middle",
    "stripes": "wavy stripes drifting past",
    "checker": "a warped, breathing checkerboard",
    "zebra": "fine zebra lines bending round each other",
}
PALETTES = {   # dark, light
    "mono": ["#121216", "#f1f0ec"],
    "candy": ["#e0418a", "#ffe6f2"],
    "toxic": ["#0d1a10", "#9dff5a"],
    "sunset": ["#3a1252", "#ff9a4a"],
    "ice": ["#10263f", "#d8f2ff"],
    "lilac": ["#3b2a5c", "#e8dcff"],
    # more than two colours = a rainbow ramp across the pattern (the neon corridor of a duo Reel, 2026-12-03)
    "neon": ["#14052e", "#ff2fd6", "#2fe6ff", "#fff03a", "#7a2cff", "#14052e"],
}
SHAPES = {"dome": "a floor and a dome all round", "tunnel": "a long round tunnel (a corridor)"}
MARKS = {"center": [0.0, 0.0], "front": [0.0, -2.5], "left": [-3.0, -0.5], "right": [3.0, -0.5],
         "back": [0.0, 3.0], "far": [0.0, 6.0]}


def _slug(s):
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")[:40] or "pattern"


def recipe(name=None, kind="swirl", palette="mono", change_every=4, speed=1.0, seed=None, shape="dome"):
    """A pattern set's recipe (not saved). `kind` first, then the others it changes to. shape: dome | tunnel."""
    kind = kind if kind in KINDS else "swirl"
    shape = shape if shape in SHAPES else "dome"
    palette = palette if palette in PALETTES else "mono"
    seed = seed or random.randint(1, 10 ** 9)
    others = [k for k in KINDS if k != kind]
    random.Random(seed).shuffle(others)
    cols = PALETTES[palette]
    dark, light = cols[0], cols[len(cols) // 2] if len(cols) > 2 else cols[1]
    name = (name or f"{palette.title()} {kind.title()} {'Tunnel' if shape == 'tunnel' else 'World'}")[:40]
    return {
        "name": name, "theme": "opart", "seed": seed, "indoor": False, "light": "day", "night": False,
        "description": (f"A trippy, dreamlike {'tunnel' if shape == 'tunnel' else 'void'}: "
                        f"{'walls' if shape == 'tunnel' else 'floor and sky'} covered in moving {KINDS[kind]} "
                        f"({palette} colours)."),
        "palette": {"accent": light, "floor": [dark, light], "wall": dark, "trim": light, "fog": dark},
        "floor": "pattern", "fog": [60.0, 120.0], "props": [], "marks": dict(MARKS), "ambience": "",
        "snowy": False, "room": [14, 14],
        "pattern": {"kinds": [kind] + others[:2], "colors": list(cols), "speed": float(speed), "scale": 1.0,
                    "change_every": int(change_every), "shape": shape},
        "created": time.time(),
    }


def save(rec, sets_dir=None):
    """Write sets/<id>.json under a new id (never over another set). Returns the id."""
    sets_dir = Path(sets_dir or SETS)
    import catalog
    base = f"{_slug(rec['name'])}_{rec['seed'] % 10000}"
    sid, n = base, 2
    while (sets_dir / f"{sid}.json").exists() or sid in catalog.SETS:
        sid, n = f"{base}_{n}", n + 1
    rec["id"] = sid
    sets_dir.mkdir(parents=True, exist_ok=True)
    (sets_dir / f"{sid}.json").write_text(json.dumps(rec, indent=1), encoding="utf-8")
    return sid


PATTERN_WORDS = re.compile(r"\b(trippy|psychedelic|neon tunnel|rainbow tunnel|op[- ]?art|hypnoti[cs]\w*|swirl\w*|marbled? (?:void|world|dream)|"
                           r"pattern(?:ed)? (?:void|world|room|dimension)|optical illusion|dream ?void|vaporwave void)\b",
                           re.I)
KIND_WORDS = [("rings", r"rings?|ripples?|circles?|target|spiral"), ("stripes", r"stripes?|stripy|lines"),
              ("checker", r"checker\w*|chessboard|squares"), ("zebra", r"zebra|tiger")]
SHAPE_WORDS = r"tunnel|corridor|hallway|tube|wormhole"
PALETTE_WORDS = [("neon", r"neon|rainbow|rave|disco|glowing"), ("candy", r"pink|candy|bubblegum|cute"), ("toxic", r"green|toxic|acid|slime"),
                 ("sunset", r"sunset|orange|warm"), ("ice", r"blue|ice|icy|frozen|cold"),
                 ("lilac", r"lilac|lavender|purple|violet")]


def wants_pattern(idea):
    """A place description that asks for a trippy pattern world ("a psychedelic swirling void")."""
    return bool(PATTERN_WORDS.search(str(idea or "")))


def make_for(idea, name=None, with_preview=False, log=print):
    """make_set.create_set's way in: a pattern set for the words of the idea (kind and colours from its words)."""
    text = str(idea or "")
    kind = next((k for k, rx in KIND_WORDS if re.search(rf"\b({rx})\b", text, re.I)), "swirl")
    pal = next((p for p, rx in PALETTE_WORDS if re.search(rf"\b({rx})\b", text, re.I)), "mono")
    shape = "tunnel" if re.search(rf"\b({SHAPE_WORDS})\b", text, re.I) else "dome"
    rec = recipe(name or text.strip().title()[:40] or None, kind, pal, shape=shape)
    sid = save(rec)
    log(f"[opart] '{rec['name']}' ({sid}): a {pal} {kind} pattern world")
    if with_preview:
        try:
            from set_preview import preview
            from run_episode import BLENDER_DEFAULT, tool
            preview(sid, tool("blender", "BLENDER", BLENDER_DEFAULT))
        except Exception as exc:                       # a missing picture never stops the set
            log(f"[opart] no preview ({exc.__class__.__name__})")
    return rec


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--name")
    ap.add_argument("--kind", default="swirl", choices=list(KINDS))
    ap.add_argument("--palette", default="mono", choices=list(PALETTES))
    ap.add_argument("--shape", default="dome", choices=list(SHAPES))
    ap.add_argument("--change-every", type=int, default=4, help="script lines between pattern changes (0 = never)")
    ap.add_argument("--speed", type=float, default=1.0)
    ap.add_argument("--no-preview", action="store_true")
    a = ap.parse_args()
    import progress
    progress.report(0.05, "Writing the pattern set")
    rec = recipe(a.name, a.kind, a.palette, a.change_every, a.speed, shape=a.shape)
    sid = save(rec)
    print(f"[opart] set '{rec['name']}' ({sid}): {', '.join(rec['pattern']['kinds'])}")
    if not a.no_preview:
        progress.report(0.4, "Drawing the preview")
        from set_preview import preview
        from run_episode import BLENDER_DEFAULT, tool
        preview(sid, tool("blender", "BLENDER", BLENDER_DEFAULT))
    progress.report(1.0, "Done")
    print(f"SET_ID={sid}")


if __name__ == "__main__":
    main()
