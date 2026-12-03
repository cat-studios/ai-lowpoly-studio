"""
What the Sets page's map spot picker draws (2026-12-03, the user: "manually set the point on the map where the video
takes place... some maps are big and I'd like to use multiple spots"): a Source map (.bsp) as
- floors seen from above (2D map: polygons in metres, their height and colour),
- walls as lines with their bottom and top (2D map; the picker's "fit the room" and camera-room checks),
- one triangle mesh with a colour per triangle (the 3D view, three.js),
- the floor levels (a multi-storey map is drawn one level at a time),
all in MAP space: metres, z up (Hammer units x UNIT). A spot goes back to bsp_set as `--center "x,y,z,yaw"` in
Hammer units (`hammer_centre`). Cached next to the map file (`<file>.view.json`).

    python pipeline/bsp_view.py map.bsp [--out view.json]
"""
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bsp_convert as BC  # noqa: E402

VIEW_V = 1                    # bump when the data changes (old caches are made again)
MAX_TRIS = 120000             # a huge map: the smallest faces go first
FLOOR_NZ = 0.7                # a face this flat is a floor
WALL_NZ = 0.3                 # this upright is a wall
LEVEL_GAP = 1.6               # floors closer than this in height are one level
LEVEL_MIN_AREA = 6.0          # m2 of floor before a height counts as a level


def _m(v):
    return round(v * BC.UNIT, 2)


def _area(pts):
    return BC._newell_area(pts) * BC.UNIT * BC.UNIT


def levels(floors):
    """Floor heights worth a level (metres), lowest first: floors grouped by height (within LEVEL_GAP), each group
    weighted by its area; its height = the group's largest floor's."""
    by = sorted(floors, key=lambda f: f["z"])
    groups, cur = [], []
    for f in by:
        if cur and f["z"] - cur[0]["z"] > LEVEL_GAP:
            groups.append(cur)
            cur = []
        cur.append(f)
    if cur:
        groups.append(cur)
    out = []
    for g in groups:
        if sum(f["a"] for f in g) >= LEVEL_MIN_AREA:
            out.append(max(g, key=lambda f: f["a"])["z"])
    return out or ([round(sum(f["z"] for f in floors) / len(floors), 2)] if floors else [0.0])


def view_data(bsp):
    """The picker's data for a Bsp (see the module doc)."""
    polys = BC.polygons(bsp, models_dir=False, log=lambda *a: None)
    texd = {BC.safe_mat(t["name"]): t["refl"] for t in BC._texdata(bsp)}
    colours, palette = {}, []

    def colour(mat):
        m = BC.safe_mat(mat)
        if m not in colours:
            colours[m] = len(palette)
            palette.append(BC.colour_for(mat, texd.get(m)))
        return colours[m]

    # triangles for the 3D view: big faces first, so a huge map drops only its smallest bits
    tri_faces = sorted(polys, key=lambda p: -BC._newell_area(p["pts"]))
    tris, tcol, n_tris = [], [], 0
    floors, walls = [], []
    xs, ys, zs = [], [], []
    for p in tri_faces:
        pts = p["pts"]
        nz = p["n"][2] / (math.sqrt(sum(c * c for c in p["n"])) or 1.0)
        ci = colour(p["mat"])
        if n_tris + len(pts) - 2 <= MAX_TRIS:
            for k in range(1, len(pts) - 1):
                for v in (pts[0], pts[k], pts[k + 1]):
                    tris += [round(v[0] * BC.UNIT * 100), round(v[1] * BC.UNIT * 100), round(v[2] * BC.UNIT * 100)]
                tcol.append(ci)
            n_tris += len(pts) - 2
        for v in pts:
            xs.append(v[0])
            ys.append(v[1])
            zs.append(v[2])
        if nz > FLOOR_NZ:
            a = _area(pts)
            if a >= 0.05:
                floors.append({"p": [[_m(v[0]), _m(v[1])] for v in pts], "z": _m(max(v[2] for v in pts)),
                               "c": ci, "a": round(a, 2)})
        elif abs(nz) < WALL_NZ:
            n = p["n"]
            h = math.hypot(n[0], n[1]) or 1.0
            tx, ty = -n[1] / h, n[0] / h                       # along the wall, level
            along = [v[0] * tx + v[1] * ty for v in pts]
            a, b = pts[along.index(min(along))], pts[along.index(max(along))]
            if (max(along) - min(along)) * BC.UNIT >= 0.1:
                walls.append([_m(a[0]), _m(a[1]), _m(b[0]), _m(b[1]),
                              _m(min(v[2] for v in pts)), _m(max(v[2] for v in pts))])
    if not xs:
        raise BC.BspError("the map has no visible faces")
    bounds = [_m(min(xs)), _m(min(ys)), _m(min(zs)), _m(max(xs)), _m(max(ys)), _m(max(zs))]
    spots = []
    for s in BC.spots(bsp):                      # origins already in metres
        spots.append({**s, "z": _floor_under(floors, s["origin"][0], s["origin"][1], s["origin"][2])})
    return {"v": VIEW_V, "unit": BC.UNIT, "bounds": bounds, "palette": palette,
            "floors": floors, "walls": walls, "levels": levels(floors),
            "mesh": {"tri": tris, "col": tcol, "dropped": max(0, sum(len(q["pts"]) - 2 for q in polys) - n_tris)},
            "spots": spots, "info": BC.info(bsp)}


def _floor_under(floors, x, y, z, above=0.25):
    """The highest floor height under (x, y) that isn't above z + `above` (metres); z when there's none."""
    best = None
    for f in floors:
        if f["z"] <= z + above and (best is None or f["z"] > best) and BC._point_in_poly2(x, y, f["p"]):
            best = f["z"]
    return round(best if best is not None else z, 2)


def hammer_centre(x, y, z, yaw):
    """A picked spot (metres, the floor's height, yaw degrees) -> bsp_set's --center "x,y,z,yaw" (Hammer units;
    a little above the floor, so region() finds that floor under the feet)."""
    u = BC.UNIT
    return f"{x / u:.1f},{y / u:.1f},{z / u + 8:.1f},{float(yaw) % 360:.1f}"


def pins(bsp, recipes, floors=()):
    """Spots of map sets already made from this map: [{set, name, x, y, z, yaw, radius}] in map metres (z = the floor
    under the spot when the view's floors are given)."""
    out = []
    for rec in recipes:
        m = rec.get("map") or {}
        try:
            origin, yaw, _label = BC.pick_centre(bsp, m.get("center") or "spawn")
        except BC.BspError:
            continue
        if origin is None:
            continue
        out.append({"set": rec.get("id"), "name": rec.get("name"), "x": _m(origin[0]), "y": _m(origin[1]),
                    "z": _floor_under(floors, _m(origin[0]), _m(origin[1]), _m(origin[2])), "yaw": round((yaw - float(m.get("turn") or 0)) % 360, 1),
                    "radius": float(m.get("radius") or 8)})
    return out


def cached(bsp_path):
    """view_data for a map file, kept as <file>.view.json while the file is unchanged."""
    p = Path(bsp_path)
    st = p.stat()
    key = f"{VIEW_V}:{st.st_size}:{int(st.st_mtime)}"
    cache = p.with_name(p.name + ".view.json")
    try:
        got = json.loads(cache.read_text(encoding="utf-8"))
        if got.get("key") == key:
            return got
    except Exception:
        pass
    data = view_data(BC.Bsp(p.read_bytes()))
    data["key"] = key
    try:
        cache.write_text(json.dumps(data, separators=(",", ":")), encoding="utf-8")
    except OSError:
        pass
    return data


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("bsp")
    ap.add_argument("--out")
    a = ap.parse_args()
    d = view_data(BC.Bsp(Path(a.bsp).read_bytes()))
    if a.out:
        Path(a.out).write_text(json.dumps(d, separators=(",", ":")), encoding="utf-8")
    print(f"{len(d['floors'])} floors, {len(d['walls'])} walls, {len(d['mesh']['col'])} triangles, "
          f"levels {d['levels']}, {len(d['spots'])} spots")
