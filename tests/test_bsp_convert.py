"""bsp_convert: a tiny hand-made Source map (a walled yard with a crate, a terrain patch, a tool face, a spawn point
and a static prop entry) is read, cut to a region, turned to face the spawn's view and written as OBJ + MTL."""
import io
import json
import lzma
import math
import struct
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import bsp_convert as B  # noqa: E402


def _newell(pts):
    return B._newell(pts)


def make_bsp(spawn=(0, -100, 0), yaw=90, ceiling=False, lzma_planes=False, extra_ents=()):
    """A map in Hammer units. Faces are given counter-clockwise from the front and STORED clockwise, as vbsp does."""
    W, D, H = 400, 300, 150
    faces = [  # (verts CCW from the visible side, texture, texinfo flags, displacement power or 0)
        ([(-W, -D, 0), (W, -D, 0), (W, D, 0), (-W, D, 0)], "concrete/floor01", 0, 0),
        ([(-W, D, 0), (W, D, 0), (W, D, H), (-W, D, H)], "brick/wall01", 0, 0),        # back wall, faces -y
        ([(W, -D, 0), (-W, -D, 0), (-W, -D, H), (W, -D, H)], "brick/wall01", 0, 0),     # front wall, faces +y
        ([(-W, -D, 0), (-W, D, 0), (-W, D, H), (-W, -D, H)], "brick/wall01", 0, 0),     # left wall, faces +x
        ([(W, D, 0), (W, -D, 0), (W, -D, H), (W, D, H)], "brick/wall01", 0, 0),         # right wall, faces -x
        ([(100, 100, 40), (160, 100, 40), (160, 160, 40), (100, 160, 40)], "wood/crate01", 0, 0),   # crate top
        ([(100, 100, 0), (160, 100, 0), (160, 100, 40), (100, 100, 40)], "wood/crate01", 0, 0),     # crate front (-y)
        ([(-300, 100, 0), (-200, 100, 0), (-200, 200, 0), (-300, 200, 0)], "nature/grass01", 0, 1),  # terrain patch
        ([(-W, -D, 1), (W, -D, 1), (W, D, 1), (-W, D, 1)], "TOOLS/TOOLSTRIGGER", 0, 0),
        ([(-W, -D, H), (-W, D, H), (W, D, H), (W, -D, H)], "TOOLS/TOOLSSKYBOX", 0x4, 0),
    ]
    if ceiling:
        faces.append(([(-W, -D, H), (-W, D, H), (W, D, H), (W, -D, H)], "plaster/ceiling01", 0, 0))
    names = []
    for f in faces:
        if f[1] not in names:
            names.append(f[1])
    refl = {"concrete/floor01": (0.25, 0.25, 0.25), "brick/wall01": (0.4, 0.12, 0.08),
            "wood/crate01": (0.3, 0.18, 0.08), "nature/grass01": (0.5, 0.5, 0.5),   # 0.5 grey = "no colour stored"
            "TOOLS/TOOLSTRIGGER": (0.5, 0.5, 0.5), "TOOLS/TOOLSSKYBOX": (0.5, 0.5, 0.5),
            "plaster/ceiling01": (0.6, 0.6, 0.55)}
    strdata, table = b"", []
    for n in names:
        table.append(len(strdata))
        strdata += n.encode() + b"\0"
    texdata = b"".join(struct.pack("<3fi4i", *refl[n], i, 64, 64, 64, 64) for i, n in enumerate(names))
    texinfo = b"".join(struct.pack("<16f2i", *([0.0] * 16), f[2], names.index(f[1])) for f in faces)
    planes, verts, edges, surf, facelump, dinfo, dverts = b"", [], [(0, 0)], [], b"", b"", b""
    ndisp = 0
    for fi, (pts, tex, flags, power) in enumerate(faces):
        n = _newell(pts)
        d = sum(n[k] * pts[0][k] for k in range(3))
        side = fi % 2                           # every other face is stored on the plane's back side
        planes += struct.pack("<4fi", *([-c for c in n] if side else n), -d if side else d, 0)
        stored = pts[::-1]                      # clockwise, like vbsp
        first = len(surf)
        base = len(verts)
        verts += stored
        for k in range(len(stored)):
            a, b = base + k, base + (k + 1) % len(stored)
            if k % 2:                           # some edges stored backwards: a negative surfedge
                edges.append((b, a))
                surf.append(-(len(edges) - 1))
            else:
                edges.append((a, b))
                surf.append(len(edges) - 1)
        disp = -1
        if power:
            disp = ndisp
            ndisp += 1
            vstart = len(dverts) // 20
            m = (1 << power) + 1
            info = struct.pack("<3fiiiifiHxxii", *stored[2], vstart, 0, power, 0, 0.0, 1, fi, 0, 0)
            dinfo += info + b"\0" * (B.DISPINFO_SIZE - len(info))
            for i in range(m):
                for j in range(m):
                    dist = 20.0 if (i, j) == (1, 1) else 0.0
                    dverts += struct.pack("<5f", 0.0, 0.0, 1.0, dist, 0.0)
        facelump += struct.pack(B.FACE_FMT, fi, side, 0, first, len(stored), fi, disp, 0, 0, 0, 0, 0, 0, 0.0,
                                0, 0, 0, 0, -1, 0, 0, 0)
    ents = [{"classname": "worldspawn", "skyname": "sky_day01_01"},
            {"classname": "info_player_start", "origin": " ".join(str(c) for c in spawn), "angles": f"0 {yaw} 0"},
            {"classname": "info_target", "targetname": "crate_spot", "origin": "130 130 40"}] + list(extra_ents)
    entl = "".join("{\n" + "".join(f'"{k}" "{v}"\n' for k, v in e.items()) + "}\n" for e in ents).encode() + b"\0"
    # a static prop whose model isn't packed: listed, then skipped
    sprp = struct.pack("<i", 1) + b"models/props/test_box.mdl".ljust(128, b"\0") + struct.pack("<iH", 1, 0) \
        + struct.pack("<i", 1) + struct.pack("<6fHHH", 0, 0, 0, 0, 0, 0, 0, 0, 0) + b"\0" * 30
    lumps = {B.L_ENTITIES: entl, B.L_PLANES: planes, B.L_TEXDATA: texdata,
             B.L_VERTEXES: b"".join(struct.pack("<3f", *v) for v in verts), B.L_TEXINFO: texinfo,
             B.L_FACES: facelump, B.L_EDGES: b"".join(struct.pack("<2H", *e) for e in edges),
             B.L_SURFEDGES: b"".join(struct.pack("<i", s) for s in surf), B.L_DISPINFO: dinfo,
             B.L_DISP_VERTS: dverts, B.L_TEXSTR_DATA: strdata,
             B.L_TEXSTR_TABLE: b"".join(struct.pack("<i", t) for t in table), B.L_GAME: b"GAME"}
    if lzma_planes:
        packed = lzma.compress(planes, format=lzma.FORMAT_ALONE)
        props, body = packed[:5], packed[13:]
        lumps[B.L_PLANES] = b"LZMA" + struct.pack("<II", len(planes), len(body)) + props + body
    out = bytearray(B.HEADER)
    table_entries = {}
    for i in sorted(lumps):
        if i == B.L_GAME:
            continue
        table_entries[i] = (len(out), len(lumps[i]))
        out += lumps[i]
    # game lump: count + one directory entry + the sprp data (offset from the file's start)
    gl_ofs = len(out)
    sprp_ofs = gl_ofs + 4 + 16
    game = struct.pack("<i", 1) + struct.pack("<iHHii", struct.unpack("<i", b"prps")[0], 0, 10, sprp_ofs, len(sprp)) + sprp
    table_entries[B.L_GAME] = (gl_ofs, len(game))
    out += game
    struct.pack_into("<4si", out, 0, b"VBSP", 20)
    for i, (ofs, ln) in table_entries.items():
        struct.pack_into("<iii4s", out, 8 + i * 16, ofs, ln, 0, b"\0\0\0\0")
    return bytes(out)


def _verts(obj):
    """OBJ vertices (Y-up) back in set space (Z-up), as Blender's importer reads them."""
    out = []
    for line in obj.splitlines():
        if line.startswith("v "):
            x, y, z = map(float, line.split()[1:])
            out.append((x, -z, y))
    return out


class BspConvertTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def _write(self, data, name="yard.bsp"):
        p = self.dir / name
        p.write_bytes(data)
        return p

    def test_reads_lumps_entities_and_spots(self):
        b = B.Bsp(make_bsp())
        self.assertEqual(b.version, 20)
        ents = B.entities(b)
        self.assertEqual(ents[1]["classname"], "info_player_start")
        sp = B.spots(b)
        self.assertEqual(sp[0]["label"], "Player start")
        self.assertTrue(sp[0]["spawn"])
        self.assertEqual(sp[1]["label"], "crate_spot (info_target)")
        self.assertEqual(B.static_prop_list(b), [("models/props/test_box.mdl", (0.0, 0.0, 0.0), (0.0, 0.0, 0.0))])

    def test_tool_faces_skipped_and_displacement_built(self):
        polys = B.polygons(B.Bsp(make_bsp()), models_dir=False)
        mats = {p["mat"] for p in polys}
        self.assertNotIn("TOOLS/TOOLSTRIGGER", mats)
        self.assertNotIn("TOOLS/TOOLSSKYBOX", mats)
        grass = [p for p in polys if p["mat"] == "nature/grass01"]
        self.assertEqual(len(grass), 8)                       # power 1: 2x2 quads, two triangles each
        self.assertAlmostEqual(max(q[2] for p in grass for q in p["pts"]), 20.0)
        for p in polys:                                       # every polygon counter-clockwise from its front
            n = B._newell(p["pts"])
            self.assertGreater(sum(n[k] * p["n"][k] for k in range(3)), 0.99)
        floor = next(p for p in polys if p["mat"] == "concrete/floor01")
        self.assertGreater(floor["n"][2], 0.99)               # the floor faces up whatever side it was stored on

    def test_region_scale_and_spawn_at_origin(self):
        r = B.convert(self._write(make_bsp()), self.dir / "out", radius=6, height=5)
        obj = Path(r["obj"]).read_text()
        vs = _verts(obj)
        self.assertTrue(all(abs(x) <= 6.001 and abs(y) <= 6.001 and -3.001 <= z <= 5.001 for x, y, z in vs))
        self.assertAlmostEqual(min(z for _x, _y, z in vs), 0.0, places=3)       # the floor is z = 0
        # the back wall (y = 300 units) is 400 units in front of the spawn = 7.62 m: cut away at 6 m
        self.assertAlmostEqual(max(y for _x, y, _z in vs), 6.0, places=3)
        # the front wall at y = -300 is 200 units = 3.81 m behind the spawn
        self.assertAlmostEqual(min(y for _x, y, _z in vs), -200 * B.UNIT, places=3)
        self.assertEqual(r["marks"]["center"], [0.0, 0.0])
        self.assertFalse(r["indoor"])
        mtl = Path(r["obj"]).with_suffix(".mtl").read_text()
        self.assertNotIn("map_Kd", mtl)                        # flat colours only, never a texture
        self.assertIn("newmtl brick_wall01", mtl)
        self.assertEqual(r["colours"]["nature_grass01"], "#6aa84f")      # no stored colour: from the name

    def test_marks_on_floor_in_view_and_clear_of_walls(self):
        r = B.convert(self._write(make_bsp()), self.dir / "out", radius=8)
        self.assertGreaterEqual(len(r["marks"]), 4)
        for name, (x, y) in r["marks"].items():
            if name == "center":
                continue
            self.assertTrue(B.in_view(x, y), name)
            for ox, oy, rr in r["obstacles"]:
                self.assertGreater(math.hypot(x - ox, y - oy), 0.6, name)
        # the side walls (x = +-400 units = 7.6 m) are obstacles
        self.assertTrue(any(abs(abs(o[0]) - 400 * B.UNIT) < 0.05 for o in r["obstacles"]))

    def test_spawn_yaw_turns_the_map(self):
        # looking along +x (yaw 0): the right wall (x = 400) ends up in front of the camera, along +y
        r = B.convert(self._write(make_bsp(spawn=(0, 0, 0), yaw=0)), self.dir / "out", radius=9)
        obj = Path(r["obj"]).read_text()
        vs = _verts(obj)
        self.assertAlmostEqual(max(y for _x, y, _z in vs), 400 * B.UNIT, places=2)
        self.assertAlmostEqual(max(x for x, _y, _z in vs), 300 * B.UNIT, places=2)

    def test_ceiling_means_indoor(self):
        r = B.convert(self._write(make_bsp(ceiling=True)), self.dir / "out", radius=8)
        self.assertTrue(r["indoor"])

    def test_centre_on_an_entity_and_lzma_lump(self):
        data = make_bsp(lzma_planes=True)
        b = B.Bsp(data)
        crate = next(s for s in B.spots(b) if not s["spawn"])
        r = B.convert(self._write(data), self.dir / "out", center=crate["id"], radius=4)
        self.assertEqual(r["centre"], "crate_spot")
        self.assertEqual(r["marks"]["center"], [0.0, 0.0])

    def test_rejects_other_files(self):
        with self.assertRaises(B.BspError):
            B.Bsp(b"PK\x03\x04" + b"\0" * 2000)
        with self.assertRaises(B.BspError):
            B.Bsp(struct.pack("<i", 30) + b"\0" * 2000)           # a Half-Life 1 map

    def test_map_set_recipe(self):
        import bsp_set
        bsp = self._write(make_bsp())
        rec = bsp_set.recipe_for(bsp, "Test Yard", sid="test_yard", sets_dir=self.dir / "sets", radius=7)
        self.assertEqual(rec["theme"], "map")
        self.assertEqual(rec["props"], [])
        self.assertTrue((self.dir / "sets" / "test_yard" / "map.obj").exists())
        self.assertTrue((self.dir / "sets" / "test_yard" / "source.bsp").exists())
        self.assertEqual(rec["map"]["file"], "sets/test_yard/map.obj")
        self.assertIn("center", rec["marks"])
        json.dumps(rec)


if __name__ == "__main__":
    unittest.main()
