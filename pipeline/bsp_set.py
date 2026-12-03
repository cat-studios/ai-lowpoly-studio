"""
A Source engine map (.bsp - Garry's Mod, HL2...) as a Low Poly Studio set: bsp_convert cuts a region round the
spawn point (or a chosen entity) into sets/<id>/map.obj, and the set recipe (sets/<id>.json, theme "map") points
at it. blender_sets.build loads it (map_geometry) instead of making a floor, walls and props.

    python pipeline/bsp_set.py map.bsp --name "My Map" [--center spawn|ent:N|x,y,z] [--radius 8] [--height 8]
                                       [--turn 0] [--light day|sunset|night] [--models GAME_DIR] [--no-preview]
    python pipeline/bsp_set.py map.bsp --spots       # the places a region can be centred on (JSON)
--center "x,y,z,yaw" (Hammer units) is a spot picked on the Sets page's map picker (bsp_view.hammer_centre).

Only maps you made yourself, or whose license allows reuse: the map's textures are never copied (every surface
is one flat colour), but its shapes are.
"""
import argparse
import json
import random
import re
import shutil
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bsp_convert as BC  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
SETS = ROOT / "sets"


def _slug(s):
    return re.sub(r"[^a-z0-9]+", "_", s.lower()).strip("_")[:40] or "map"


def _unique(base, sets_dir):
    import catalog
    sid, n = base, 2
    while (sets_dir / f"{sid}.json").exists() or (sets_dir / sid).exists() or sid in catalog.SETS:
        sid, n = f"{base}_{n}", n + 1
    return sid


def recipe_for(bsp, name, sid=None, sets_dir=None, center="spawn", radius=8.0, height=8.0, turn=0.0, light="day",
               models=None, props=True, source_name=None, log=print):
    """Convert the region and save the recipe. Returns the recipe (also written to sets/<id>.json)."""
    sets_dir = Path(sets_dir or SETS)
    bsp = Path(bsp)
    source_name = source_name or re.sub(r"^\d{8}-\d{6}-", "", bsp.name)      # the web upload's stamp off
    seed = random.randint(1, 10 ** 9)
    sid = sid or _unique(f"{_slug(name)}_{seed % 10000}", sets_dir)
    folder = sets_dir / sid
    r = BC.convert(bsp, folder, center=center, radius=radius, height=height, turn=turn, models_dir=models,
                   name="map", props=props, log=log)
    if bsp.resolve() != (folder / "source.bsp").resolve():
        shutil.copyfile(bsp, folder / "source.bsp")         # kept with the set: a new region can be cut later
    for n in r["notes"]:
        log(f"[map] {n}")
    floor = r["floor_colour"]
    cols = sorted(set(r["colours"].values()))
    accent = next((c for c in cols if c != floor), floor)
    rad = r["radius"]
    rec = {
        "id": sid, "name": name, "theme": "map", "seed": seed, "indoor": bool(r["indoor"]),
        "light": light if light in ("day", "sunset", "night") else "day", "night": light == "night",
        "description": f"A place from the map {Path(source_name).stem} ({'inside' if r['indoor'] else 'outside'}).",
        "palette": {"accent": accent, "floor": [floor, floor], "wall": accent, "trim": accent,
                    "fog": "#2a2c38" if light == "night" else ("#ffc49a" if light == "sunset" else "#b9cbe0")},
        "floor": "map", "fog": [round(max(10.0, rad * 1.3), 1), round(max(30.0, rad * 3.5), 1)],
        "props": [], "marks": r["marks"], "ambience": "auto", "snowy": False,
        "room": [rad * 2, rad * 2],
        "map": {"file": f"sets/{sid}/map.obj", "colours": r["colours"], "obstacles": r["obstacles"],
                "source": source_name, "center": center, "centre_name": r["centre"], "radius": rad,
                "height": r["height"], "turn": turn, "faces": r["faces"], "version": r["version"]},
        "created": time.time(),
    }
    (sets_dir / f"{sid}.json").write_text(json.dumps(rec, indent=1), encoding="utf-8")
    log(f"[map] set '{name}' ({sid}): {r['faces']} faces, {len(r['marks'])} marks, "
        f"{'indoor' if r['indoor'] else 'outdoor'}, centred on {r['centre']}")
    return rec


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("bsp")
    ap.add_argument("--name")
    ap.add_argument("--center", default="spawn")
    ap.add_argument("--radius", type=float, default=8.0)
    ap.add_argument("--height", type=float, default=8.0)
    ap.add_argument("--turn", type=float, default=0.0)
    ap.add_argument("--light", default="day")
    ap.add_argument("--models")
    ap.add_argument("--no-props", action="store_true")
    ap.add_argument("--replace", help="cut a new region into this map set (same id)")
    ap.add_argument("--no-preview", action="store_true")
    ap.add_argument("--spots", action="store_true")
    ap.add_argument("--source-name", help="the map's own file name (another spot of a map set: its source.bsp)")
    a = ap.parse_args()
    if a.spots:
        b = BC.Bsp(Path(a.bsp).read_bytes())
        print(json.dumps({"info": BC.info(b), "spots": BC.spots(b)}))
        return
    import progress
    progress.report(0.05, "Reading the map")
    sid, source_name = None, (Path(a.source_name).name if a.source_name else None)
    if a.replace:
        if not re.fullmatch(r"[a-z0-9_]{1,80}", a.replace) or not (SETS / f"{a.replace}.json").exists():
            sys.exit(f"no set {a.replace}")
        old = json.loads((SETS / f"{a.replace}.json").read_text(encoding="utf-8-sig"))
        if old.get("theme") != "map":
            sys.exit(f"{a.replace} isn't a map set")
        stamp = time.strftime("%Y%m%d-%H%M%S")
        trash = SETS / ".trash" / f"replaced-{a.replace}-{stamp}"
        trash.mkdir(parents=True, exist_ok=True)
        src = SETS / a.replace / "source.bsp"
        keep = trash / "source.bsp"
        for f in [SETS / f"{a.replace}.json", SETS / f"{a.replace}.png"]:
            if f.exists():
                shutil.copy2(f, trash / f.name)
        if Path(a.bsp).resolve() == src.resolve():
            shutil.copy2(src, keep)
            a.bsp = str(keep)
        sid = a.replace
        a.name = a.name or old.get("name")
        source_name = (old.get("map") or {}).get("source")
    name = (a.name or Path(a.bsp).stem.replace("_", " ").title())[:40]
    try:
        rec = recipe_for(a.bsp, name, sid=sid, center=a.center, radius=a.radius, height=a.height, turn=a.turn,
                         light=a.light, models=a.models, props=not a.no_props, source_name=source_name)
    except BC.BspError as exc:
        sys.exit(f"Can't use that map: {exc}")
    if not a.no_preview:
        progress.report(0.5, "Drawing the preview")
        from set_preview import preview
        from run_episode import BLENDER_DEFAULT, tool
        preview(rec["id"], tool("blender", "BLENDER", BLENDER_DEFAULT))
    progress.report(1.0, "Done")
    print(f"SET_ID={rec['id']}")


if __name__ == "__main__":
    main()
