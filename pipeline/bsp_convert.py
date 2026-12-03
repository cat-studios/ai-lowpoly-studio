"""
Turn a Source engine map (.bsp, version 19-21 - Garry's Mod uses 20) into an OBJ + MTL a set can use.
Pure Python, stdlib only (like mdl_convert.py / fbx_ascii.py).

    python pipeline/bsp_convert.py map.bsp out_dir [--center spawn|ent:N|x,y,z] [--radius 8] [--height 8]
                                                   [--turn 0] [--models GAME_DIR] [--spots]

What it reads: planes, vertices, edges, surfedges, faces, texinfo, texdata (+ its string table), displacements,
entities, the static props game lump and the pakfile (a zip of the map's own extra files).

- Units: 1 Hammer unit = 0.01905 m. Source and Blender are both right-handed and Z-up.
- Only a REGION is kept: a square of +-radius metres round the centre (the spawn point by default) and up to
  `height` metres above its floor - whole maps are far bigger than a 7-14 m set. Faces crossing the edge are cut.
- The region is turned so the way the spawn point looks becomes +y (the studio's camera looks from -y), the
  floor under the centre is z = 0 and the centre is x = y = 0.
- Tool faces (nodraw, sky, skybox, trigger, clip, hint, skip...) are left out.
- No textures are written: every material gets ONE flat colour - the texture's average colour that the map
  compiler stored in texdata (`reflectivity`), else a colour guessed from the material name. That fits the
  low-poly look and means a map that uses Valve's HL2 textures never puts those pictures in a video.
- Static props (prop_static) are added when their .mdl/.vvd/.vtx are packed in the map or found under
  --models (a game or addon folder), through mdl_convert.parse_source, in a flat colour too.

Written from the published file layout (developer.valvesoftware.com "BSP (Source)") and checked against the
tiny maps tests/test_bsp_convert.py builds. Not yet checked against a real map.
"""
import io
import lzma
import math
import re
import struct
import sys
import tempfile
import zipfile
from pathlib import Path

UNIT = 0.01905                 # metres per Hammer unit
HEADER = 4 + 4 + 64 * 16 + 4   # ident, version, 64 lump entries, map revision

L_ENTITIES, L_PLANES, L_TEXDATA, L_VERTEXES = 0, 1, 2, 3
L_TEXINFO, L_FACES, L_EDGES, L_SURFEDGES = 6, 7, 12, 13
L_DISPINFO, L_DISP_VERTS, L_GAME, L_PAKFILE = 26, 33, 35, 40
L_TEXSTR_DATA, L_TEXSTR_TABLE, L_FACES_HDR = 43, 44, 58

# texinfo flags of faces nobody sees: light 0x1 stays; sky2d, sky, trigger, nodraw, hint, skip
SKIP_FLAGS = 0x2 | 0x4 | 0x40 | 0x80 | 0x100 | 0x200
TOOL_WORDS = ("nodraw", "skybox", "toolstrigger", "toolsclip", "toolsplayerclip", "toolsnpcclip", "toolsinvisible",
              "toolshint", "toolsskip", "toolsareaportal", "toolsoccluder", "toolsblocklight", "toolsblockbullets")

FACE_FMT = "<HBBihhhh4Bif2i2iiHHI"          # dface_t, 56 bytes
DISPINFO_SIZE = 176
SPAWN_CLASSES = ("info_player_start", "info_player_deathmatch", "info_player_teamspawn", "info_player_terrorist",
                 "info_player_counterterrorist", "info_player_combine", "info_player_rebel", "info_player_coop",
                 "gmod_player_start")

# a colour from the material's name when the map has no average colour for it (sRGB hex)
NAME_COLOURS = [
    (("grass", "lawn", "moss", "leaves", "foliage", "hedge"), "#6aa84f"),
    (("dirt", "mud", "soil", "ground"), "#8b6b4a"),
    (("sand", "beach", "desert"), "#d8c48a"),
    (("water", "liquid", "slime"), "#3d7fbf"),
    (("snow", "ice"), "#eef2f6"),
    (("wood", "plank", "crate", "bark"), "#9b6b43"),
    (("brick",), "#a5523d"),
    (("rock", "stone", "cliff", "cobble", "gravel"), "#888078"),
    (("concrete", "cement", "asphalt", "road", "street"), "#9a9a95"),
    (("metal", "steel", "iron", "pipe", "vent"), "#8a9099"),
    (("glass", "window"), "#a8d0e0"),
    (("tile", "ceramic"), "#c9c2b5"),
    (("carpet", "rug", "fabric", "cloth"), "#8a3d4a"),
    (("roof", "shingle"), "#7a4a3a"),
    (("plaster", "wall", "drywall", "paint"), "#d8cfc0"),
    (("dev_", "dev/", "measure", "orange"), "#e8a050"),
]


class BspError(Exception):
    pass


# ----------------------------------------------------------------------------- reading
class Bsp:
    def __init__(self, data):
        self.data = data = bytes(data)
        if len(data) < HEADER:
            raise BspError("file is too small to be a map")
        ident, self.version = data[:4], struct.unpack_from("<i", data, 4)[0]
        if ident != b"VBSP":
            if struct.unpack_from("<i", data, 0)[0] in (29, 30):
                raise BspError("this is a Quake / Half-Life 1 map - only Source maps (Garry's Mod, HL2...) work")
            raise BspError(f"not a Source engine map (header {ident!r})")
        if not 17 <= self.version <= 22:
            raise BspError(f"Source map version {self.version} isn't supported (19-21 are; Garry's Mod uses 20)")
        self.lumps = self._lump_table(swapped=False)
        if not self._sane(self.lumps):          # Left 4 Dead 2 style (version first) header
            alt = self._lump_table(swapped=True)
            if self._sane(alt):
                self.lumps = alt
            else:
                raise BspError("the map's lump table looks damaged")
        self._cache = {}

    def _lump_table(self, swapped):
        out = []
        for i in range(64):
            a, b, c, cc = struct.unpack_from("<iii4s", self.data, 8 + i * 16)
            out.append((b, c, a) if swapped else (a, b, c))      # (offset, length, version)
        return out

    def _sane(self, table):
        n = len(self.data)
        return all(ln == 0 or (HEADER <= ofs and ofs + ln <= n) for ofs, ln, _v in table if ln >= 0) and \
            all(ln >= 0 for _o, ln, _v in table)

    def lump(self, i):
        if i in self._cache:
            return self._cache[i]
        ofs, ln, _v = self.lumps[i]
        raw = self.data[ofs:ofs + ln]
        raw = _unlzma(raw)
        self._cache[i] = raw
        return raw

    def lump_version(self, i):
        return self.lumps[i][2]


def _unlzma(raw):
    """Valve's LZMA lumps: 'LZMA', real size, packed size, 5 property bytes, then the stream."""
    if raw[:4] != b"LZMA" or len(raw) < 17:
        return raw
    size, packed = struct.unpack_from("<II", raw, 4)
    props = raw[12:17]
    try:
        return lzma.decompress(props + struct.pack("<Q", size) + raw[17:17 + packed], format=lzma.FORMAT_ALONE)
    except lzma.LZMAError as exc:
        raise BspError(f"a compressed part of the map couldn't be unpacked ({exc})")


def entities(bsp):
    """[{key: value}] from the entity lump (text: { "key" "value" ... })."""
    text = bsp.lump(L_ENTITIES).split(b"\0", 1)[0].decode("utf-8", "replace")
    out = []
    for block in re.findall(r"\{([^{}]*)\}", text):
        out.append({k.lower(): v for k, v in re.findall(r'"([^"]*)"\s*"([^"]*)"', block)})
    return out


def _vec(s, n=3):
    try:
        v = [float(x) for x in str(s).split()[:n]]
    except ValueError:
        return None
    return v if len(v) == n else None


def spots(bsp):
    """Places a region can be centred on: spawn points first, then named entities (for the Sets page)."""
    out, ents = [], entities(bsp)
    spawn_n = 0
    for i, e in enumerate(ents):
        cls = e.get("classname", "")
        o = _vec(e.get("origin"))
        if o is None:
            continue
        if cls in SPAWN_CLASSES or cls.startswith("info_player_"):
            spawn_n += 1
            label = "Player start" if cls == "info_player_start" else cls.replace("info_player_", "Spawn: ")
            out.append({"id": f"ent:{i}", "label": f"{label} {spawn_n}" if spawn_n > 1 else label,
                        "spawn": True, "origin": [round(c * UNIT, 2) for c in o], "yaw": _yaw(e)})
    for i, e in enumerate(ents):
        cls = e.get("classname", "")
        o = _vec(e.get("origin"))
        if o is None or cls in SPAWN_CLASSES or cls.startswith("info_player_") or not e.get("targetname"):
            continue
        out.append({"id": f"ent:{i}", "label": f"{e['targetname']} ({cls})", "spawn": False,
                    "origin": [round(c * UNIT, 2) for c in o], "yaw": _yaw(e)})
        if len(out) >= 80:
            break
    return out


def _yaw(e):
    a = _vec(e.get("angles"))
    if a:
        return a[1]
    try:
        return float(e.get("angle", 0) or 0)
    except ValueError:
        return 0.0


def info(bsp):
    ents = entities(bsp)
    world = next((e for e in ents if e.get("classname") == "worldspawn"), {})
    nfaces = len(bsp.lump(L_FACES) or bsp.lump(L_FACES_HDR)) // 56
    return {"version": bsp.version, "faces": nfaces, "entities": len(ents),
            "sky": world.get("skyname", ""), "packed_files": len(_pak_names(bsp))}


# ----------------------------------------------------------------------------- geometry
def _texture_names(bsp):
    table = bsp.lump(L_TEXSTR_TABLE)
    data = bsp.lump(L_TEXSTR_DATA)
    names = []
    for (ofs,) in struct.iter_unpack("<i", table[:len(table) // 4 * 4]):
        end = data.find(b"\0", ofs)
        names.append(data[ofs:end if end >= 0 else len(data)].decode("utf-8", "replace"))
    return names


def _texdata(bsp):
    names = _texture_names(bsp)
    out = []
    raw = bsp.lump(L_TEXDATA)
    for i in range(len(raw) // 32):
        r, g, b, sid = struct.unpack_from("<3fi", raw, i * 32)
        out.append({"name": names[sid] if 0 <= sid < len(names) else f"tex{i}", "refl": (r, g, b)})
    return out


def _texinfo(bsp):
    raw = bsp.lump(L_TEXINFO)
    return [struct.unpack_from("<ii", raw, i * 72 + 64) for i in range(len(raw) // 72)]   # (flags, texdata)


def is_tool(name, flags=0):
    n = name.lower().replace("\\", "/")
    return bool(flags & SKIP_FLAGS) or n.startswith("tools/") or any(w in n.rsplit("/", 1)[-1] for w in TOOL_WORDS)


def _newell(pts):
    nx = ny = nz = 0.0
    for i, a in enumerate(pts):
        b = pts[(i + 1) % len(pts)]
        nx += (a[1] - b[1]) * (a[2] + b[2])
        ny += (a[2] - b[2]) * (a[0] + b[0])
        nz += (a[0] - b[0]) * (a[1] + b[1])
    ln = math.sqrt(nx * nx + ny * ny + nz * nz)
    return (nx / ln, ny / ln, nz / ln) if ln > 1e-9 else (0.0, 0.0, 0.0)


def _orient(pts, normal):
    """Counter-clockwise seen from the front (OBJ / Blender), whatever order the map stored."""
    n = _newell(pts)
    return pts if n[0] * normal[0] + n[1] * normal[1] + n[2] * normal[2] >= 0 else pts[::-1]


def polygons(bsp, models_dir=None, log=print):
    """Every visible face as {"pts": [(x,y,z) Hammer units], "mat": texture name, "n": front normal}."""
    planes = [struct.unpack_from("<4f", bsp.lump(L_PLANES), i * 20) for i in range(len(bsp.lump(L_PLANES)) // 20)]
    verts = list(struct.iter_unpack("<3f", bsp.lump(L_VERTEXES)[:len(bsp.lump(L_VERTEXES)) // 12 * 12]))
    edges = list(struct.iter_unpack("<2H", bsp.lump(L_EDGES)[:len(bsp.lump(L_EDGES)) // 4 * 4]))
    surf = [s for (s,) in struct.iter_unpack("<i", bsp.lump(L_SURFEDGES)[:len(bsp.lump(L_SURFEDGES)) // 4 * 4])]
    tex, tinfo = _texdata(bsp), _texinfo(bsp)
    faces_raw = bsp.lump(L_FACES) or bsp.lump(L_FACES_HDR)
    dinfo, dverts = bsp.lump(L_DISPINFO), bsp.lump(L_DISP_VERTS)
    out = []
    for fi in range(len(faces_raw) // 56):
        f = struct.unpack_from(FACE_FMT, faces_raw, fi * 56)
        planenum, side, _on, firstedge, numedges, ti, disp = f[0], f[1], f[2], f[3], f[4], f[5], f[6]
        if ti < 0 or ti >= len(tinfo) or numedges < 3:
            continue
        flags, td = tinfo[ti]
        name = tex[td]["name"] if 0 <= td < len(tex) else "unknown"
        if is_tool(name, flags):
            continue
        pts = []
        for k in range(firstedge, firstedge + numedges):
            if k >= len(surf):
                break
            e = surf[k]
            a, b = edges[abs(e)]
            pts.append(verts[a] if e >= 0 else verts[b])
        if len(pts) < 3:
            continue
        pn = planes[planenum][:3] if planenum < len(planes) else _newell(pts)
        normal = (-pn[0], -pn[1], -pn[2]) if side else tuple(pn)
        if disp >= 0 and len(pts) == 4 and (disp + 1) * DISPINFO_SIZE <= len(dinfo):
            out += _displacement(pts, normal, dinfo, disp, dverts, name)
            continue
        out.append({"pts": _orient(pts, normal), "mat": name, "n": normal})
    if models_dir is not False:
        out += static_props(bsp, models_dir, log=log)
    return out


def _lerp(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)


def _displacement(pts, normal, dinfo, di, dverts, name):
    """A displacement (terrain) face: a (2^power + 1)^2 grid over the face's four corners, each point pushed
    along its own vector (Source SDK CCoreDispInfo: corner 0 = the one nearest startPosition)."""
    start = struct.unpack_from("<3f", dinfo, di * DISPINFO_SIZE)
    vstart, _tri, power = struct.unpack_from("<3i", dinfo, di * DISPINFO_SIZE + 12)
    if not 1 <= power <= 4:
        return [{"pts": _orient(pts, normal), "mat": name, "n": normal}]
    k0 = min(range(4), key=lambda i: sum((pts[i][j] - start[j]) ** 2 for j in range(3)))
    c = [pts[(k0 + i) % 4] for i in range(4)]
    n = (1 << power) + 1
    grid = []
    for i in range(n):
        left, right = _lerp(c[0], c[1], i / (n - 1)), _lerp(c[3], c[2], i / (n - 1))
        for j in range(n):
            base = _lerp(left, right, j / (n - 1))
            k = vstart + i * n + j
            if (k + 1) * 20 <= len(dverts):
                vx, vy, vz, dist, _alpha = struct.unpack_from("<5f", dverts, k * 20)
                base = (base[0] + vx * dist, base[1] + vy * dist, base[2] + vz * dist)
            grid.append(base)
    out = []
    for i in range(n - 1):
        for j in range(n - 1):
            a, b, cc, d = grid[i * n + j], grid[i * n + j + 1], grid[(i + 1) * n + j + 1], grid[(i + 1) * n + j]
            for tri in ((a, b, cc), (a, cc, d)):
                tn = _newell(list(tri))
                if tn == (0.0, 0.0, 0.0):
                    continue
                if tn[0] * normal[0] + tn[1] * normal[1] + tn[2] * normal[2] < 0:
                    tri, tn = tri[::-1], (-tn[0], -tn[1], -tn[2])
                out.append({"pts": list(tri), "mat": name, "n": tn})
    return out


# ----------------------------------------------------------------------------- static props
def _pak_names(bsp):
    raw = bsp.lump(L_PAKFILE)
    if not raw:
        return []
    try:
        return zipfile.ZipFile(io.BytesIO(raw)).namelist()
    except zipfile.BadZipFile:
        return []


def _angle_matrix(pitch, yaw, roll):
    """Source's AngleMatrix (degrees): rotates a model's own axes into the map's."""
    sp, cp = math.sin(math.radians(pitch)), math.cos(math.radians(pitch))
    sy, cy = math.sin(math.radians(yaw)), math.cos(math.radians(yaw))
    sr, cr = math.sin(math.radians(roll)), math.cos(math.radians(roll))
    return [[cp * cy, sr * sp * cy - cr * sy, cr * sp * cy + sr * sy],
            [cp * sy, sr * sp * sy + cr * cy, cr * sp * sy - sr * cy],
            [-sp, sr * cp, cr * cp]]


def static_prop_list(bsp):
    """[(model path, origin, angles)] from the 'sprp' game lump (any version: the entry size is measured)."""
    raw = bsp.lump(L_GAME)
    if len(raw) < 4:
        return []
    count = struct.unpack_from("<i", raw, 0)[0]
    for i in range(min(count, 64)):
        gid, _flags, _ver, ofs, ln = struct.unpack_from("<iHHii", raw, 4 + i * 16)
        if gid != struct.unpack("<i", b"prps")[0]:          # 'sprp' as a little-endian int
            continue
        data = _unlzma(bsp.data[ofs:ofs + ln])           # game lump offsets count from the file's start
        try:
            p = 0
            (nd,) = struct.unpack_from("<i", data, p)
            p += 4
            names = [data[p + k * 128:p + k * 128 + 128].split(b"\0", 1)[0].decode("utf-8", "replace") for k in range(nd)]
            p += nd * 128
            (nl,) = struct.unpack_from("<i", data, p)
            p += 4 + nl * 2
            (npr,) = struct.unpack_from("<i", data, p)
            p += 4
            if npr <= 0:
                return []
            size = (len(data) - p) // npr
            out = []
            for k in range(npr):
                q = p + k * size
                ox, oy, oz, ap, ay, ar = struct.unpack_from("<6f", data, q)
                (mt,) = struct.unpack_from("<H", data, q + 24)
                if mt < len(names):
                    out.append((names[mt], (ox, oy, oz), (ap, ay, ar)))
            return out
        except struct.error:
            return []
    return []


def static_props(bsp, models_dir=None, log=print):
    """Static props as polygons (flat coloured, material 'prop:<model>'), for models we can find."""
    props = static_prop_list(bsp)
    if not props:
        return []
    try:
        import mdl_convert
    except ImportError:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import mdl_convert
    pak = None
    raw = bsp.lump(L_PAKFILE)
    if raw:
        try:
            pak = zipfile.ZipFile(io.BytesIO(raw))
        except zipfile.BadZipFile:
            pak = None
    paknames = {n.lower(): n for n in (pak.namelist() if pak else [])}
    meshes, missing, out = {}, set(), []
    with tempfile.TemporaryDirectory() as tmp:
        for model, origin, angles in props:
            key = model.lower().replace("\\", "/")
            if key not in meshes:
                meshes[key] = _load_prop(key, pak, paknames, models_dir, Path(tmp), mdl_convert)
                if meshes[key] is None:
                    missing.add(key)
            parts = meshes[key]
            if not parts:
                continue
            m = _angle_matrix(*angles)
            for part in parts:
                vs = []
                for bx, by, bz in part["verts"]:
                    x, y, z = by, -bx, bz                        # undo mdl_convert's Blender turn
                    vs.append((m[0][0] * x + m[0][1] * y + m[0][2] * z + origin[0],
                               m[1][0] * x + m[1][1] * y + m[1][2] * z + origin[1],
                               m[2][0] * x + m[2][1] * y + m[2][2] * z + origin[2]))
                for face in part["faces"]:
                    tri = [vs[vi] for vi, _ti in face]
                    n = _newell(tri)
                    if n != (0.0, 0.0, 0.0):
                        out.append({"pts": tri, "mat": "prop:" + key.rsplit("/", 1)[-1].rsplit(".", 1)[0], "n": n})
    if missing:
        log(f"[bsp] {len(missing)} static prop model(s) not packed in the map"
            + (" or found in the models folder" if models_dir else " (give --models <game folder> to add them)"))
    return out


def _load_prop(key, pak, paknames, models_dir, tmp, mdl_convert):
    stem = key[:-4] if key.endswith(".mdl") else key
    wanted = [stem + s for s in (".mdl", ".vvd", ".dx90.vtx", ".dx80.vtx", ".sw.vtx", ".vtx")]
    found = None
    if pak and stem + ".mdl" in paknames:
        for w in wanted:
            if w in paknames:
                dest = tmp / Path(w).name
                dest.write_bytes(pak.read(paknames[w]))
        found = tmp / Path(stem + ".mdl").name
    elif models_dir:                       # a game / addon folder: models/... under it
        found = Path(models_dir) / (stem + ".mdl")
    if not found or not found.exists():
        return None
    try:
        buf = found.read_bytes()
        if mdl_convert.flavour_of(buf) != "source":
            return None
        return mdl_convert.parse_source(buf, found)
    except Exception:
        return []


# ----------------------------------------------------------------------------- region
def _point_in_poly2(x, y, pts):
    inside = False
    j = len(pts) - 1
    for i in range(len(pts)):
        xi, yi, xj, yj = pts[i][0], pts[i][1], pts[j][0], pts[j][1]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / ((yj - yi) or 1e-12) + xi:
            inside = not inside
        j = i
    return inside


def _height_at(x, y, poly):
    """z of a (non-vertical) polygon's plane at (x, y)."""
    n, p = poly["n"], poly["pts"][0]
    if abs(n[2]) < 1e-6:
        return None
    return p[2] - (n[0] * (x - p[0]) + n[1] * (y - p[1])) / n[2]


def _clip(pts, axis, limit, keep_below):
    """Sutherland-Hodgman against one axis-aligned plane."""
    out = []
    for i, a in enumerate(pts):
        b = pts[(i + 1) % len(pts)]
        ina = a[axis] <= limit if keep_below else a[axis] >= limit
        inb = b[axis] <= limit if keep_below else b[axis] >= limit
        if ina:
            out.append(a)
        if ina != inb:
            t = (limit - a[axis]) / ((b[axis] - a[axis]) or 1e-12)
            out.append(_lerp(a, b, t))
    return out


def pick_centre(bsp, center="spawn"):
    """(origin in Hammer units, yaw degrees, label) for 'spawn', 'ent:N', 'x,y,z' or 'x,y,z,yaw'."""
    ents = entities(bsp)
    if center and center not in ("spawn", "auto"):
        m = re.fullmatch(r"ent:(\d+)", center)
        if m and int(m.group(1)) < len(ents):
            e = ents[int(m.group(1))]
            o = _vec(e.get("origin"))
            if o:
                return o, _yaw(e), e.get("targetname") or e.get("classname", "entity")
        v4 = _vec(str(center).replace(",", " "), 4)        # "x,y,z,yaw": a spot picked on the map (bsp_view)
        if v4:
            return v4[:3], v4[3], "the picked spot"
        v = _vec(str(center).replace(",", " "))
        if v:
            return v, 0.0, "the chosen point"
        raise BspError(f"no such place in the map: {center}")
    for cls in SPAWN_CLASSES:
        for e in ents:
            if e.get("classname") == cls and _vec(e.get("origin")):
                return _vec(e["origin"]), _yaw(e), cls
    for e in ents:
        if e.get("classname", "").startswith("info_player_") and _vec(e.get("origin")):
            return _vec(e["origin"]), _yaw(e), e["classname"]
    return None, 0.0, "the middle of the map"


def region(polys, origin, yaw, radius=8.0, height=8.0, turn=0.0):
    """Cut the polygons to the region and move them into set space (metres, centre at 0, floor at z 0,
    the spawn's view along +y). Returns (polys in metres, ground z in Hammer units, notes)."""
    notes = []
    if origin is None:                         # no spawn: the middle of the visible geometry's floor
        xs = [p[0] for poly in polys for p in poly["pts"]]
        ys = [p[1] for poly in polys for p in poly["pts"]]
        zs = [p[2] for poly in polys for p in poly["pts"]]
        if not xs:
            raise BspError("the map has no visible faces")
        origin = [(min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, max(zs)]
        notes.append("no spawn point: centred on the middle of the map")
    ox, oy, oz = origin
    ground = None
    for poly in polys:                         # the highest floor under the centre, not above its feet
        if poly["n"][2] < 0.7 or not _point_in_poly2(ox, oy, poly["pts"]):
            continue
        z = _height_at(ox, oy, poly)
        if z is not None and z <= oz + 12 and (ground is None or z > ground):
            ground = z
    if ground is None:
        ground = oz
        notes.append("no floor found under the centre")
    phi = math.radians(90.0 - yaw + turn)      # the spawn's view direction -> +y
    c, s = math.cos(phi), math.sin(phi)
    out = []
    for poly in polys:
        pts = []
        for x, y, z in poly["pts"]:
            dx, dy, dz = (x - ox) * UNIT, (y - oy) * UNIT, (z - ground) * UNIT
            pts.append((dx * c - dy * s, dx * s + dy * c, dz))
        for axis, lim, below in ((0, radius, True), (0, -radius, False), (1, radius, True), (1, -radius, False),
                                 (2, height, True), (2, -3.0, False)):
            pts = _clip(pts, axis, lim, below)
            if len(pts) < 3:
                break
        if len(pts) < 3:
            continue
        n = poly["n"]
        out.append({"pts": pts, "mat": poly["mat"], "n": (n[0] * c - n[1] * s, n[0] * s + n[1] * c, n[2])})
    return out, ground, notes


# ----------------------------------------------------------------------------- set helpers (metres, set space)
def indoor(polys):
    """A ceiling over the centre = an indoor map."""
    for p in polys:
        if p["n"][2] < -0.5 and _point_in_poly2(0.0, 0.0, p["pts"]):
            z = _height_at(0.0, 0.0, p)
            if z is not None and 1.8 < z < 14:
                return True
    return False


def wall_obstacles(polys, step=0.5, r=0.35, cap=400):
    """Walls at body height as a chain of circles (x, y, r) - the studio's walking routes and camera checks use
    circles (blender_build OBST)."""
    seen, out = set(), []
    for p in polys:
        if abs(p["n"][2]) > 0.35:
            continue
        zs = [q[2] for q in p["pts"]]
        if min(zs) > 1.6 or max(zs) < 0.15:
            continue
        pts = p["pts"]
        a, b = max(((u, v) for u in pts for v in pts), key=lambda uv: (uv[0][0] - uv[1][0]) ** 2 + (uv[0][1] - uv[1][1]) ** 2)
        ln = math.hypot(b[0] - a[0], b[1] - a[1])
        k = max(1, int(ln / step))
        for i in range(k + 1):
            x, y = a[0] + (b[0] - a[0]) * i / k, a[1] + (b[1] - a[1]) * i / k
            key = (round(x * 4), round(y * 4))
            if key not in seen:
                seen.add(key)
                out.append((round(x, 2), round(y, 2), r))
    out.sort(key=lambda o: o[0] ** 2 + o[1] ** 2)
    return out[:cap]


def in_view(x, y, margin=0.9):
    return abs(x) < 0.36 * (y + 6) * margin


def walkable(polys, obstacles, radius, step=0.75, clear=0.7):
    """Grid points on a floor at z ~ 0, clear of walls."""
    floors = [p for p in polys if p["n"][2] > 0.7 and min(q[2] for q in p["pts"]) < 0.5
              and max(q[2] for q in p["pts"]) > -0.5]
    out = []
    n = int(radius / step)
    for i in range(-n, n + 1):
        for j in range(-n, n + 1):
            x, y = i * step, j * step
            ok = False
            for f in floors:
                if _point_in_poly2(x, y, f["pts"]):
                    z = _height_at(x, y, f)
                    if z is not None and abs(z) <= 0.35:
                        ok = True
                        break
            if ok and all((x - ox) ** 2 + (y - oy) ** 2 >= (clear + orr - 0.35) ** 2 for ox, oy, orr in obstacles):
                out.append((round(x, 2), round(y, 2)))
    return out


def marks(points):
    """center (the spawn) + front/back/left/right near the usual places + a few spread-out spots, all on the
    floor and inside the wide shot."""
    out = {"center": [0.0, 0.0]}
    pts = [p for p in points if in_view(*p) and (p[0] or p[1])]
    for name, (tx, ty) in (("front", (0, -2.5)), ("back", (0, 3)), ("left", (-3, -0.5)), ("right", (3, -0.5))):
        best = min(pts, key=lambda p: (p[0] - tx) ** 2 + (p[1] - ty) ** 2, default=None)
        if best and math.hypot(best[0] - tx, best[1] - ty) <= 1.6 and list(best) not in out.values():
            out[name] = list(best)
    near = [p for p in pts if math.hypot(*p) <= 6 and list(p) not in out.values()]
    for k in range(4):
        if not near:
            break
        far = max(near, key=lambda p: min(math.hypot(p[0] - q[0], p[1] - q[1]) for q in out.values()))
        if min(math.hypot(far[0] - q[0], far[1] - q[1]) for q in out.values()) < 1.2:
            break
        out[f"spot_{k + 1}"] = list(far)
        near.remove(far)
    return out


# ----------------------------------------------------------------------------- colours + output
def _srgb(v):
    v = max(0.0, min(1.0, v))
    return 12.92 * v if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055


def _hex(rgb):
    return "#%02x%02x%02x" % tuple(int(round(max(0, min(1, c)) * 255)) for c in rgb)


def colour_for(name, refl=None):
    """sRGB hex: the texture's average colour (texdata reflectivity, linear), a little more saturated for the
    low-poly look; else a colour from the name."""
    if refl and any(refl) and not (abs(refl[0] - refl[1]) < 1e-4 and abs(refl[1] - refl[2]) < 1e-4
                                   and abs(refl[0] - 0.5) < 1e-3):
        rgb = [_srgb(c) for c in refl]
        m = sum(rgb) / 3
        return _hex([m + (c - m) * 1.25 for c in rgb])
    n = name.lower()
    for words, col in NAME_COLOURS:
        if any(w in n for w in words):
            return col
    h = sum(n.encode()) % 360                       # anything else: a soft colour of its own
    r, g, b = _hsv(h / 360, 0.25, 0.72)
    return _hex((r, g, b))


def _hsv(h, s, v):
    i = int(h * 6) % 6
    f = h * 6 - int(h * 6)
    p, q, t = v * (1 - s), v * (1 - f * s), v * (1 - (1 - f) * s)
    return [(v, t, p), (q, v, p), (p, v, t), (p, q, v), (t, p, v), (v, p, q)][i]


def _lin(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def safe_mat(name):
    return re.sub(r"[^A-Za-z0-9_]", "_", name.lower())[:60] or "mat"


def write_obj(out_dir, name, polys, colours):
    """polys in metres (set space, Z-up) -> out_dir/<name>.obj + .mtl (Y-up, like every OBJ), one flat-coloured
    material per map material."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    by_mat = {}
    for p in polys:
        by_mat.setdefault(safe_mat(p["mat"]), []).append(p)
    lines = [f"# converted from a Source map by pipeline/bsp_convert.py", f"mtllib {name}.mtl"]
    mtl, vo = [], 0
    for mat, ps in sorted(by_mat.items()):
        h = colours[mat].lstrip("#")
        r, g, b = (_lin(int(h[i:i + 2], 16) / 255) for i in (0, 2, 4))
        mtl += [f"newmtl {mat}", f"Kd {r:.4f} {g:.4f} {b:.4f}", ""]
        lines += [f"g {mat}", f"usemtl {mat}"]
        for p in ps:
            for x, y, z in p["pts"]:                 # OBJ is Y-up: Blender's importer turns it back to Z-up
                lines.append(f"v {x:.4f} {z:.4f} {-y:.4f}")
            lines.append("f " + " ".join(str(vo + k + 1) for k in range(len(p["pts"]))))
            vo += len(p["pts"])
    obj = out_dir / f"{name}.obj"
    obj.write_text("\n".join(lines) + "\n", encoding="utf-8")
    (out_dir / f"{name}.mtl").write_text("\n".join(mtl) + "\n", encoding="utf-8")
    return obj


def convert(bsp_path, out_dir, center="spawn", radius=8.0, height=8.0, turn=0.0, models_dir=None, name="map",
            props=True, log=print):
    """The whole job. Returns {"obj", "marks", "obstacles", "indoor", "colours", "ground", "notes", ...}."""
    bsp = Bsp(Path(bsp_path).read_bytes())
    radius = max(3.0, min(40.0, float(radius)))
    height = max(3.0, min(40.0, float(height)))
    origin, yaw, label = pick_centre(bsp, center)
    polys = polygons(bsp, models_dir=(models_dir if props else False), log=log)
    texd = {safe_mat(t["name"]): t["refl"] for t in _texdata(bsp)}
    local, ground, notes = region(polys, origin, yaw, radius, height, turn)
    if not local:
        raise BspError("nothing visible within that region - try a bigger radius or another place")
    colours = {}
    for p in local:
        m = safe_mat(p["mat"])
        if m not in colours:
            colours[m] = colour_for(p["mat"], None if p["mat"].startswith("prop:") else texd.get(m))
    obj = write_obj(out_dir, name, local, colours)
    obst = wall_obstacles(local)
    pts = walkable(local, obst, radius)
    mk = marks(pts)
    if not pts:
        notes.append("no open floor found round the centre - she may stand inside something")
    # the most used floor colour (by area) colours the ground skirt under the map
    area = {}
    for p in local:
        if p["n"][2] > 0.7:
            a = _newell_area(p["pts"])
            area[safe_mat(p["mat"])] = area.get(safe_mat(p["mat"]), 0.0) + a
    floor = colours[max(area, key=area.get)] if area else "#888888"
    return {"obj": str(obj), "marks": mk, "obstacles": [list(o) for o in obst], "indoor": indoor(local),
            "colours": colours, "floor_colour": floor, "ground": ground, "centre": label, "faces": len(local),
            "walkable": len(pts), "radius": radius, "height": height, "notes": notes, "version": bsp.version}


def _newell_area(pts):
    nx = ny = nz = 0.0
    for i, a in enumerate(pts):
        b = pts[(i + 1) % len(pts)]
        nx += a[1] * b[2] - a[2] * b[1]
        ny += a[2] * b[0] - a[0] * b[2]
        nz += a[0] * b[1] - a[1] * b[0]
    return math.sqrt(nx * nx + ny * ny + nz * nz) / 2


if __name__ == "__main__":
    import argparse
    import json
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("bsp")
    ap.add_argument("out_dir", nargs="?")
    ap.add_argument("--center", default="spawn")
    ap.add_argument("--radius", type=float, default=8.0)
    ap.add_argument("--height", type=float, default=8.0)
    ap.add_argument("--turn", type=float, default=0.0)
    ap.add_argument("--models")
    ap.add_argument("--no-props", action="store_true")
    ap.add_argument("--spots", action="store_true", help="only list the places a region can be centred on")
    a = ap.parse_args()
    if a.spots or not a.out_dir:
        b = Bsp(Path(a.bsp).read_bytes())
        print(json.dumps({"info": info(b), "spots": spots(b)}, indent=1))
    else:
        r = convert(a.bsp, a.out_dir, a.center, a.radius, a.height, a.turn, a.models, props=not a.no_props)
        r.pop("colours")
        print(json.dumps(r, indent=1))
