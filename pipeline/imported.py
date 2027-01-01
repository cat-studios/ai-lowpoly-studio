"""
Imported real assets: free 3D model packs you downloaded (.zip files with OBJ, FBX, BLEND or MDL models,
folders inside the zip are fine). Kept apart from the AI-made props in assets/props/.

    python pipeline/imported.py import <pack.zip> [--pack NAME] [--license TEXT]
    python pipeline/imported.py list
    python pipeline/imported.py set-categories <file.json> [--dry]      [{"id": model id, "category": name}, ...]
    python pipeline/imported.py delete <pack-id>

Scenes and cast members call match() FIRST. Only when no imported model matches does the caller generate
its own prop (propgen). Matching is by words: a model called "pine_tree.fbx" or sitting in a folder called
"Trees/" matches a prop named "tree". Rename files or folders to steer it.

Every model has a category from one fixed list (CATEGORIES), set by hand on Assets -> Imported. A new import is
Unknown until you sort it; Unknown and Building parts are never picked by the studio itself.

MDL: Blender has no MDL importer, so MDL models are listed as "needs conversion" (convert to OBJ/FBX first).
"""
import argparse
import functools
import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
import time
import zipfile
from pathlib import Path, PurePosixPath

sys.path.insert(0, str(Path(__file__).resolve().parent))
import awake  # noqa: E402
import mdl_convert  # noqa: E402
import fbx_ascii  # noqa: E402
import progress  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LIB = ROOT / "assets" / "imported"
PACKS = LIB / "packs"
INDEX = LIB / "index.json"
UPLOADS = LIB / ".uploads"
PROBE = Path(__file__).resolve().parent / "imported_probe.py"
BLENDER = os.environ.get("BLENDER", r"C:\Program Files\Blender Foundation\Blender 5.3\blender.exe")
MODEL_FORMATS = {".obj": "obj", ".fbx": "fbx", ".blend": "blend", ".mdl": "mdl", ".glb": "glb"}
TEXTURE_EXT = {".mtl", ".png", ".jpg", ".jpeg", ".tga", ".bmp", ".dds"}   # textures and OBJ material libraries
# Source-engine models need these companion files next to the .mdl (".dx90.vtx" also ends in .vtx)
COMPANION_EXT = {".vvd", ".vtx", ".phy", ".ani", ".lmp"}    # .lmp: Quake's palette.lmp
MAX_TOTAL_BYTES = 3 * 1024 ** 3
DEFAULT_LICENSE = "Free for commercial use (declared on import)"
# words that describe the file type or folder layout rather than the thing itself
NOISE = {"a", "an", "the", "of", "with", "and", "low", "poly", "model", "models", "pack", "free", "obj", "fbx",
         "blend", "mdl", "texture", "textures", "mesh", "meshes", "prop", "props", "asset", "assets", "file",
         "files", "tex", "mat", "materials", "material", "source", "export", "pc"}
UNSAFE = re.compile(r'[<>:"|?*\x00-\x1f]')


# ----------------------------------------------------------------------------- names and words
def slug(s):
    return re.sub(r"[^a-z0-9]+", "_", str(s or "").lower()).strip("_")[:48] or "pack"


# what's left of a plural after its -s: "boxe", "dishe", "knive". Not axe, cloche, demitasse, stove, sleeve, shoe
_PLURAL_E = re.compile(r".*([eio]x|[nrt]ch|sh|(gl|cl|gr|p)ass|[dt]ress|cross|(pot|tom)ato)e")
_PLURAL_VE = {"knive": "knife", "wolve": "wolf", "leave": "leaf", "loave": "loaf", "scarve": "scarf", "halve": "half",
              "calve": "calf", "elve": "elf"}


def _single(w):
    """"boxe" -> box, "knive" -> knife: for new words and for the tags stored before this (2026-12-15)."""
    if w.endswith("shelve"):
        return w[:-2] + "f"                                        # bookshelves too
    return _PLURAL_VE.get(w) or (w[:-1] if _PLURAL_E.fullmatch(w) and w != "avalanche" else w)


def words(text):
    """'PineTree_01.fbx' / 'Trees/Big Oak' -> {'pine', 'tree', '01', 'big', 'oak'} (lower case, singular-ish)."""
    text = re.sub(r"([a-z])([A-Z])", r"\1 \2", str(text or ""))
    text = re.sub(r"([a-zA-Z])([0-9])", r"\1 \2", text)            # "Donut1" -> "Donut 1"
    out = set()
    for w in re.split(r"[^a-zA-Z0-9]+", text.lower()):
        if not w or w in NOISE:
            continue
        if len(w) > 3 and w.endswith("s") and not w.endswith("ss"):
            w = _single(w[:-1])
        out.add(w)
    return out


def _clean_member(name):
    """A safe relative path inside the pack folder, or None (absolute paths, '..', hidden/system files)."""
    p = PurePosixPath(str(name).replace("\\", "/"))
    if p.is_absolute() or any(part in ("..", "") for part in p.parts) or re.match(r"^[A-Za-z]:", str(name)):
        return None
    parts = [UNSAFE.sub("_", part).strip() for part in p.parts]
    if not parts or any(part.startswith(".") or part == "__MACOSX" or not part for part in parts):
        return None
    return PurePosixPath(*parts)


# ----------------------------------------------------------------------------- index
# 2026-11-28: the list of 3,462 models was lost. A delete on the Assets page (the server) and the "Make 60 props real
# 3D" job (its own process) saved at the same moment through the SAME temp file -> broken JSON; the job then read the
# broken list as EMPTY and saved one with only its own new model. Now:
#  - a broken list is never read as empty: the last good backup is used, else it stops with an error;
#  - saves take a lock (a lock file, works across processes), write their own temp file, keep the previous good list
#    as index.backup.json plus one snapshot a day (index.snapshots/, 14 kept);
#  - a save MERGES: what this process loaded is remembered, and if someone else saved since, only this process's
#    own changes (packs / models added, removed or edited) go on top of theirs - nothing of theirs is undone.
BACKUP = LIB / "index.backup.json"
SNAPS = LIB / "index.snapshots"
LOCK = LIB / "index.lock"
_BASES = {}                 # id(loaded index) -> the JSON text it was loaded from (the merge's base)


class IndexBroken(RuntimeError):
    """The model list can't be read and there's no good backup - never treated as an empty list."""


def _read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def load_index():
    if INDEX.exists():
        try:
            idx = _read(INDEX)
        except Exception as exc:
            try:
                idx = _read(BACKUP)
                print(f"[imported] the model list was unreadable ({exc.__class__.__name__}) - using its last backup",
                      flush=True)
            except Exception:
                raise IndexBroken(f"assets/imported/index.json can't be read ({exc}) and there's no good backup - "
                                  "nothing was changed; restore it before importing or deleting models")
    else:
        idx = {"packs": []}
    if not isinstance(idx, dict) or not isinstance(idx.get("packs"), list):
        raise IndexBroken("assets/imported/index.json isn't a model list")
    _BASES[id(idx)] = json.dumps(idx, sort_keys=True)
    return idx


class _Lock:
    """A lock file shared by every process (the server and its jobs); a lock older than STALE s is broken."""
    STALE = 120

    def __enter__(self):
        LIB.mkdir(parents=True, exist_ok=True)
        t0 = time.time()
        while True:
            try:
                fd = os.open(str(LOCK), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.write(fd, str(os.getpid()).encode())
                os.close(fd)
                return self
            except FileExistsError:
                try:
                    if time.time() - LOCK.stat().st_mtime > self.STALE:
                        LOCK.unlink()
                        continue
                except OSError:
                    pass
                if time.time() - t0 > 60:
                    raise TimeoutError("the model list is locked by another job for over a minute")
                time.sleep(0.05)

    def __exit__(self, *a):
        try:
            LOCK.unlink()
        except OSError:
            pass


def _by_id(items):
    return {x.get("id"): x for x in items if isinstance(x, dict)}


def merge(base, ours, theirs):
    """Three-way merge of model lists: our changes since `base` applied onto `theirs` (pack and model granularity)."""
    bp, op, tp = _by_id(base.get("packs", [])), _by_id(ours.get("packs", [])), _by_id(theirs.get("packs", []))
    out = []
    for pid, tpack in tp.items():
        if pid in bp and pid not in op:
            continue                                     # we removed this pack
        if pid not in op:
            out.append(tpack)                            # theirs, untouched by us
            continue
        opack, bpack = op[pid], bp.get(pid, {})
        pack = dict(tpack)
        for k, v in opack.items():                       # pack fields we changed
            if k != "models" and bpack.get(k) != v:
                pack[k] = v
        bm, om, tm = _by_id(bpack.get("models", [])), _by_id(opack.get("models", [])), _by_id(tpack.get("models", []))
        models = []
        for mid, m in tm.items():
            if mid in bm and mid not in om:
                continue                                 # we removed it
            if mid in om and om[mid] != bm.get(mid):
                b, o = bm.get(mid, {}), om[mid]          # we changed (or added) it: only the fields we touched, so a
                #                                          job drawing pictures doesn't undo your sorting
                models.append({k: v for k, v in m.items() if k in o or k not in b}
                              | {k: v for k, v in o.items() if k not in b or b[k] != v})
            else:
                models.append(m)
        models += [m for mid, m in om.items() if mid not in tm and mid not in bm]   # we added it
        pack["models"] = models
        out.append(pack)
    out += [p for pid, p in op.items() if pid not in tp and pid not in bp]           # packs we added
    return dict(theirs, packs=out)


def save_index(idx):
    LIB.mkdir(parents=True, exist_ok=True)
    base_text = _BASES.get(id(idx))
    with _Lock():
        current = None
        if INDEX.exists():
            try:
                current = _read(INDEX)
            except Exception:
                current = None
        result = idx
        if current is not None and base_text is not None and json.dumps(current, sort_keys=True) != base_text:
            result = merge(json.loads(base_text), idx, current)        # someone else saved since we loaded
        if current is not None:                                         # the last good list, always kept
            shutil.copyfile(INDEX, BACKUP)
            SNAPS.mkdir(exist_ok=True)
            snap = SNAPS / f"index-{time.strftime('%Y-%m-%d')}.json"
            if not snap.exists():
                shutil.copyfile(INDEX, snap)
                for old in sorted(SNAPS.glob("index-*.json"))[:-14]:
                    old.unlink()
        tmp = INDEX.with_name(f".index.{os.getpid()}.{int(time.time() * 1000)}.tmp")
        tmp.write_text(json.dumps(result, indent=1), encoding="utf-8")
        tmp.replace(INDEX)
    if result is not idx:                                               # the caller keeps working with the merged list
        idx.clear()
        idx.update(result)
    _BASES[id(idx)] = json.dumps(idx, sort_keys=True)


def rebuild_index(sources=(), log=print, measure=True):
    """The model list rebuilt from the pack folders (2026-11-28: it was lost - see save_index). Every model file gets
    the SAME id as when it was imported (pack + file name + a hash of its path), so pictures, Made 3D links and old
    videos line up again. Details are borrowed by id from `sources` (older copies of the list) and the current list;
    the rest is measured again in Blender. Converted MDL / text-FBX models point at their OBJ again.
    Returns (packs, models, measured)."""
    known, meta = {}, {}
    base = {"packs": []}                    # what others change while this measures is merged in at the end
    for src in (BACKUP, INDEX):             # (a broken list: they work on the backup, see load_index)
        try:
            base = _read(src)
        except Exception:
            pass
    # every copy of the list there is: the given ones, the current list, its backup, the daily snapshots (newest
    # first) and any index.*.json kept beside it (index.broken-..., index.recovery-...)
    extra = sorted(SNAPS.glob("index-*.json"), reverse=True) if SNAPS.exists() else []
    extra += sorted((p for p in LIB.glob("index.*.json") if p != BACKUP), key=lambda p: p.stat().st_mtime, reverse=True)
    for src in list(sources) + [INDEX, BACKUP] + extra:
        try:
            old = _read(src)
        except Exception:
            continue
        for p in old.get("packs", []):
            meta.setdefault(p["id"], {k: v for k, v in p.items() if k != "models"})
            for m in p.get("models", []):
                known.setdefault(m.get("id"), m)
    log(f"[rebuild] {len(known)} model record(s) to borrow details from")
    packs_out, todo = [], []
    for d in sorted(x for x in PACKS.iterdir() if x.is_dir() and not x.name.startswith(".")):
        pid = d.name
        files = [p for p in d.rglob("*") if p.is_file() and p.suffix.lower() in MODEL_FORMATS
                 and not any(part in ("_converted", "_duplicates", "previews") or part.startswith(".")
                             for part in p.relative_to(d).parts[:-1])]
        models = []
        for p in sorted(files):
            rel = p.relative_to(d)
            fmt = MODEL_FORMATS[p.suffix.lower()]
            stem = p.stem if pid == MADE_PACK else slug(p.stem)
            mid = f"{pid}_{stem}_{hashlib.md5(str(rel).encode('utf-8')).hexdigest()[:6]}"
            rec = dict(known.get(mid) or {})
            rec.update(id=mid, file=str(p.relative_to(ROOT)).replace("\\", "/"), format=fmt,
                       folder="/".join(rel.parts[:-1]), size_mb=round(p.stat().st_size / 1048576, 2))
            rec.setdefault("name", p.stem.replace("_", " "))
            rec.setdefault("tags", sorted(words(p.stem) | words("/".join(rel.parts[:-1]))))
            if pid == MADE_PACK:
                rec["made"] = True
            # converted copies: an MDL's OBJ, or a text FBX's OBJ (at import, or later by convert_text_fbx)
            conv = None
            if fmt == "mdl" or (fmt == "fbx" and fbx_ascii.is_ascii_fbx(p)):
                base = d / "_converted" / slug(p.stem)
                for cand in [base / mid[-6:] / f"{p.stem}.obj", base / f"{p.stem}.obj"] + sorted(base.rglob("*.obj")):
                    if cand.exists():
                        conv = cand
                        break
                if conv is None:
                    rec.update(status="failed", note="Error: ASCII FBX files are not supported" if fmt == "fbx"
                               else "could not convert")
                    models.append(rec)
                    continue
                rec.update(source_file=rec["file"], file=str(conv.relative_to(ROOT)).replace("\\", "/"), format="obj")
            if rec.get("status") == "ok" and rec.get("height"):
                pass                                          # measured before: keep it
            else:
                rec["status"] = "pending"
                todo.append(rec)
            if (PREVIEWS / f"{mid}.png").exists():
                rec["preview"] = f"/impimg/{mid}.png"
            models.append(rec)
        if not models:
            continue
        pm = meta.get(pid) or {"name": pid.replace("_zip", "").replace("_", " ").title(),
                               "license": "unknown (the list was rebuilt - check the pack's own licence)",
                               "source": "", "added": d.stat().st_mtime, "skipped": 0}
        packs_out.append(dict(pm, id=pid, models=models))
    log(f"[rebuild] {len(packs_out)} pack(s), {sum(len(p['models']) for p in packs_out)} model(s); "
        f"{len(todo)} to measure in Blender")
    measured = 0
    if measure and todo:
        for i in range(0, len(todo), 150):                    # in chunks: progress, and one bad file can't stop all
            chunk = todo[i:i + 150]
            progress.report(0.1 + 0.75 * i / len(todo), f"Measuring models {i + 1}-{i + len(chunk)} of {len(todo)}")
            got = _probe([(ROOT / r["file"], r["format"]) for r in chunk], log)
            for r in chunk:
                m = got.get(str(ROOT / r["file"]), {})
                if m.get("ok"):
                    r.update(status="ok", height=m["height"], width=m["width"], depth=m["depth"])
                    measured += 1
                else:
                    r.update(status="failed", note=m.get("error") or "could not be measured")
    for p in packs_out:
        for r in p["models"]:
            if r.get("status") == "pending":
                r["status"] = "failed"
                r.setdefault("note", "not measured yet")
            if not r.get("hash"):
                try:
                    r["hash"] = file_hash(ROOT / (r.get("source_file") or r["file"]))
                except OSError:
                    pass
    idx = {"packs": packs_out}
    if INDEX.exists():
        shutil.copyfile(INDEX, LIB / f"index.before-rebuild-{time.strftime('%Y%m%d-%H%M%S')}.json")
    _BASES[id(idx)] = json.dumps(base, sort_keys=True)
    save_index(idx)
    progress.report(0.88, "Pictures for models that have none")
    make_previews([r for p in packs_out for r in p["models"] if r.get("status") == "ok"], log)
    idx2 = load_index()
    pics = {r["id"]: r.get("preview") for p in packs_out for r in p["models"] if r.get("preview")}
    for p in idx2["packs"]:
        for r in p["models"]:
            if pics.get(r["id"]):
                r["preview"] = pics[r["id"]]
    save_index(idx2)
    log(f"[rebuild] done: {len(packs_out)} packs, {sum(len(p['models']) for p in packs_out)} models, "
        f"{measured} measured again")
    return len(packs_out), sum(len(p["models"]) for p in packs_out), measured


def packs():
    return load_index()["packs"]


def edit_model(mid, name=None, description=None, category=None):
    """Assets -> Imported -> ✏️: your own name, description and category (one of CATEGORIES) for a model. Matching
    uses the new name's words too."""
    if category is not None and category not in CATEGORIES:
        raise ValueError(f"no such category: {category!r}")
    idx = load_index()
    m = next((x for p in idx["packs"] for x in p.get("models", []) if x["id"] == mid), None)
    if not m:
        raise ValueError("no such model")
    if name is not None and str(name).strip() and str(name).strip() != m.get("name"):
        m.setdefault("original_name", m.get("name"))
        m["name"] = re.sub(r"\s+", " ", str(name)).strip()[:60]
        m["tags"] = sorted(set(m.get("tags") or []) | words(m["name"]))
    if description is not None:
        m["description"] = re.sub(r"\s+", " ", str(description)).strip()[:300]
    if category is not None:
        m["category"] = category
    save_index(idx)
    return m


def set_categories(rows, dry=False):
    """Sort many models at once: rows = [{"id": model id, "category": one of CATEGORIES}, ...]. Anything wrong in any
    row = ValueError and nothing is saved. Returns ({category: how many}, models in the list that aren't in rows)."""
    if not isinstance(rows, list) or not rows:
        raise ValueError('no models given (a list of {"id": ..., "category": ...})')
    idx = load_index()
    models = {m["id"]: m for p in idx["packs"] for m in p.get("models", [])}
    want, wrong = {}, []
    for r in rows:
        mid, cat = (r.get("id"), r.get("category")) if isinstance(r, dict) else (None, None)
        if not isinstance(mid, str) or mid not in models:
            wrong.append(f"no such model: {mid if isinstance(r, dict) else r!r}")
        elif cat not in CATEGORIES:
            wrong.append(f"{mid}: no such category: {cat!r}")
        elif want.setdefault(mid, cat) != cat:
            wrong.append(f"{mid} is there twice: {want[mid]} and {cat}")
    if wrong:
        raise ValueError(f"{len(wrong)} wrong, nothing was changed: " + "; ".join(wrong[:10])
                         + ("; ..." if len(wrong) > 10 else ""))
    if not dry:
        for mid, cat in want.items():
            models[mid]["category"] = cat
        save_index(idx)
    return {c: n for c in CATEGORIES if (n := list(want.values()).count(c))}, len(models) - len(want)


# ----------------------------------------------------------------------------- MDL flavours
def mdl_flavour(path):
    """Which engine an .mdl came from, read from its header (the file extension is the same for all of them)."""
    try:
        with open(path, "rb") as fh:
            head = fh.read(8)
    except OSError:
        return "unreadable MDL"
    magic, version = head[:4], int.from_bytes(head[4:8], "little") if len(head) == 8 else -1
    if magic == b"IDPO":
        return f"Quake 1 MDL (version {version})"
    if magic == b"IDST":
        return "Half-Life 1 / GoldSrc MDL (version 10)" if version == 10 else f"Source engine MDL (version {version})"
    if magic == b"IDSQ":
        return "Source engine animation file (not a model)"
    return "unknown MDL format (not Quake, Half-Life or Source)"


# ----------------------------------------------------------------------------- Blender probe
def _probe(models, log):
    """Measure obj/fbx/blend files in Blender. Returns {path_str: result}."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "in.json").write_text(json.dumps([{"path": str(p), "format": f} for p, f in models]), encoding="utf-8")
        cmd = [BLENDER, "-b", "--factory-startup", "--python", str(PROBE), "--", str(tmp / "in.json"),
               str(tmp / "out.json")]
        r = awake.run(cmd, text=True, encoding="utf-8", errors="replace",
                      timeout=max(300, 20 * len(models)))     # a hanging Blender; a whole pack takes longer
        for line in (r.stdout or "").splitlines():
            if line.startswith("[probe]"):
                log(line)
        out = tmp / "out.json"
        if r.returncode != 0 or not out.exists():
            raise SystemExit("Blender couldn't measure the models (is Blender installed?): " + (r.stderr or "")[-400:])
        return json.loads(out.read_text(encoding="utf-8-sig"))


# ----------------------------------------------------------------------------- pictures for the Imported tab
PREVIEWS = LIB / "previews"


def make_previews(models, log=print, only_missing=True):
    """A still picture of each model (Blender, one session for all of them) -> assets/imported/previews/<id>.png.
    Records get rec["preview"] = "/impimg/<id>.png" when a picture exists."""
    todo = [m for m in models if not (only_missing and (PREVIEWS / f"{m['id']}.png").exists())]
    if not todo:
        return
    progress.report(0.9, f"Drawing {len(todo)} picture(s) of the models")
    PREVIEWS.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "in.json").write_text(json.dumps([{"id": m["id"], "path": str(ROOT / m["file"]), "format": m["format"]}
                                                 for m in todo]), encoding="utf-8")
        cmd = [BLENDER, "-b", "--factory-startup", "--python", str(PIPE_DIR / "imported_preview.py"), "--",
               str(tmp / "in.json"), str(PREVIEWS)]
        r = awake.run(cmd, text=True, encoding="utf-8", errors="replace", timeout=max(300, 20 * len(todo)))
        for line in (r.stdout or "").splitlines():
            if line.startswith("[preview]"):
                log(line)
    for m in models:
        if (PREVIEWS / f"{m['id']}.png").exists():
            m["preview"] = f"/impimg/{m['id']}.png"


def _blank_png(path):
    """True for a PNG that is one flat colour (a model that rendered invisible). Stdlib only: the decompressed
    scanlines of a flat picture hold just a few distinct byte values, whatever filter the encoder used."""
    import struct
    import zlib
    try:
        data = Path(path).read_bytes()
    except OSError:
        return False
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        return False
    pos, idat = 8, b""
    while pos + 8 <= len(data):
        n, kind = struct.unpack(">I4s", data[pos:pos + 8])
        if kind == b"IDAT":
            idat += data[pos + 8:pos + 8 + n]
        pos += 12 + n
    try:
        raw = zlib.decompress(idat)
    except zlib.error:
        return False
    return len(set(raw)) <= 6


def previews_all():
    """Pictures for every ready model that has none yet (also used by `imported.py previews`)."""
    idx = load_index()
    models = [m for p in idx["packs"] for m in p["models"] if m.get("status") == "ok"]
    # blank pictures count as missing: models whose materials came in see-through (blender_models.fix_invisible)
    # rendered an empty white picture (not byte-identical files - their metadata differs - so look at the pixels)
    blank = [PREVIEWS / f"{m['id']}.png" for m in models if _blank_png(PREVIEWS / f"{m['id']}.png")]
    for pv in blank:
        pv.unlink()                                   # redrawn just below (a picture, not a user asset)
    if blank:
        print(f"[import] {len(blank)} blank picture(s) will be drawn again")
    make_previews(models, print)
    for p in idx["packs"]:
        for m in p["models"]:
            if (PREVIEWS / f"{m['id']}.png").exists():
                m["preview"] = f"/impimg/{m['id']}.png"
    save_index(idx)


PIPE_DIR = Path(__file__).resolve().parent


# ----------------------------------------------------------------------------- import
def import_zip(zip_path, pack_name=None, license_text=None, log=print, source_name=None):
    zip_path = Path(zip_path)
    if not zipfile.is_zipfile(zip_path):
        raise SystemExit(f"{zip_path.name} is not a zip file")
    name = (pack_name or zip_path.stem).strip()[:80] or "Pack"
    idx = load_index()
    base = slug(name)
    taken = {p["id"] for p in idx["packs"]}
    pid, n = base, 2
    while pid in taken or (PACKS / pid).exists():
        pid, n = f"{base}_{n}", n + 1
    dest = PACKS / pid

    progress.report(0.02, "Reading the zip")
    kept_models = kept_other = skipped = 0
    with zipfile.ZipFile(zip_path) as z:
        infos = [i for i in z.infolist() if not i.is_dir()]
        if sum(i.file_size for i in infos) > MAX_TOTAL_BYTES:
            raise SystemExit("this zip unpacks to more than 3 GB - split the pack")
        for i, info in enumerate(infos):
            rel = _clean_member(info.filename)
            ext = Path(info.filename).suffix.lower()
            if rel is None or (ext not in MODEL_FORMATS and ext not in TEXTURE_EXT and ext not in COMPANION_EXT):
                skipped += 1
                continue
            target = (dest / rel).resolve()
            if dest.resolve() not in target.parents:       # belt and braces against path tricks
                skipped += 1
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            with z.open(info) as src, open(target, "wb") as out:
                shutil.copyfileobj(src, out, 1 << 20)
            if ext in MODEL_FORMATS:
                kept_models += 1
            else:
                kept_other += 1
            progress.report(0.02 + 0.2 * (i + 1) / max(1, len(infos)), "Extracting")

    found = sorted(p for p in dest.rglob("*") if p.is_file() and p.suffix.lower() in MODEL_FORMATS)
    if not found:
        shutil.rmtree(dest, ignore_errors=True)
        raise SystemExit("no OBJ, FBX, BLEND or MDL models in this zip")
    log(f"[import] {pack_name or zip_path.stem}: {len(found)} models, {kept_other} textures kept, "
        f"{skipped} other files ignored")

    # the same model file twice (already imported, or twice in this zip) is skipped: identical bytes = same model
    known = known_hashes(idx)
    fresh, dupes = [], 0
    for p in found:
        h = file_hash(p)
        if h in known:
            (dest / "_duplicates").mkdir(exist_ok=True)       # kept aside, not deleted
            p.replace(dest / "_duplicates" / p.name)
            dupes += 1
            log(f"[import] {p.name}: already imported as '{known[h]}' - skipped")
            continue
        known[h] = p.stem
        fresh.append((p, h))
    # the same model saved in several formats (Female_Hairstyle_1 .fbx + .blend + .obj): one is enough
    by_stem = {}
    for p, h in fresh:
        by_stem.setdefault(p.stem.lower(), []).append((p, h))
    fresh = []
    for group in by_stem.values():
        fmts = [MODEL_FORMATS[p.suffix.lower()] for p, _ in group]
        if len(group) > 1 and len(set(fmts)) == len(fmts):
            group.sort(key=lambda ph: FORMAT_PREF.index(MODEL_FORMATS[ph[0].suffix.lower()]))
            for p, _ in group[1:]:
                (dest / "_duplicates").mkdir(exist_ok=True)
                p.replace(dest / "_duplicates" / p.name)
                dupes += 1
            group = group[:1]
        fresh += group
    found = sorted(p for p, _ in fresh)
    hashes = {str(p): h for p, h in fresh}
    if dupes:
        log(f"[import] {dupes} duplicate model(s) skipped")
    if not found:
        raise SystemExit("every model in this zip is already imported")

    # MDL files are converted to OBJ first (pipeline/mdl_convert.py), then measured like any other model
    converted = {}                                   # original .mdl path -> (obj path or None, note)
    for p in found:
        fmt = MODEL_FORMATS[p.suffix.lower()]
        text_fbx = fmt == "fbx" and fbx_ascii.is_ascii_fbx(p)     # Blender reads binary FBX only
        if fmt != "mdl" and not text_fbx:
            continue
        progress.report(0.22, f"Converting {p.name}")
        try:
            if text_fbx:
                res = fbx_ascii.convert(p, dest / "_converted" / slug(p.stem))
                converted[str(p)] = (Path(res["obj"]), res["note"])
            else:
                res = mdl_convert.convert(p, dest / "_converted" / slug(p.stem), search_root=dest)
                converted[str(p)] = (Path(res["obj"]), f"{res['note']}; {res['textures']} texture(s)")
        except Exception as exc:                    # a damaged or unsupported file must not stop the pack
            converted[str(p)] = (None, f"could not convert: {str(exc)[:160] or exc.__class__.__name__}")
            log(f"[import] {p.name}: {converted[str(p)][1]}")

    measurable = []
    for p in found:
        fmt = MODEL_FORMATS[p.suffix.lower()]
        if str(p) in converted:
            if converted[str(p)][0] is not None:
                measurable.append((converted[str(p)][0], "obj"))
        else:
            measurable.append((p, fmt))
    measured = {}
    if measurable:
        progress.report(0.3, "Measuring models in Blender")
        measured = _probe(measurable, log)

    models = []
    for p in found:
        fmt = MODEL_FORMATS[p.suffix.lower()]
        rel = p.relative_to(dest)
        rec = {"id": f"{pid}_{slug(p.stem)}_{hashlib.md5(str(rel).encode('utf-8')).hexdigest()[:6]}",
               "name": p.stem.replace("_", " "),
               "file": str((PACKS / pid / rel).relative_to(ROOT)).replace("\\", "/"), "format": fmt,
               "folder": "/".join(rel.parts[:-1]), "size_mb": round(p.stat().st_size / 1048576, 2),
               "tags": sorted(words(p.stem) | words("/".join(rel.parts[:-1]))),
               "height": None, "width": None, "depth": None, "hash": hashes.get(str(p))}
        if str(p) in converted:
            obj, note = converted[str(p)]
            if fmt == "mdl":
                rec["flavour"] = mdl_flavour(p)
            if obj is None:
                rec.update(status="failed", note=note)
                models.append(rec)
                continue
            # the model Blender loads is the converted OBJ; the original (.mdl / text .fbx) stays in the pack
            rec.update(source_file=rec["file"], file=str(obj.relative_to(ROOT)).replace("\\", "/"), format="obj",
                       note=f"{rec['flavour']} - {note}" if fmt == "mdl" else note)
            m = measured.get(str(obj), {})
        else:
            m = measured.get(str(p), {})
        if m.get("ok"):
            rec.update(status="ok", height=m["height"], width=m["width"], depth=m["depth"])
        else:
            rec.update(status="failed", note=m.get("error") or rec.get("note") or "could not be measured")
        models.append(rec)

    make_previews([m for m in models if m["status"] == "ok"], log)
    pack = {"id": pid, "name": name, "license": (license_text or DEFAULT_LICENSE).strip()[:200],
            "source": source_name or zip_path.name, "added": time.time(), "skipped": skipped, "models": models}
    idx["packs"].append(pack)
    save_index(idx)
    log(f"[import] {len(models)} new model(s) are Unknown - sort them on Assets -> Imported before videos can use them")
    progress.report(1.0, "Done")
    return pack


def convert_text_fbx(log=print):
    """Models imported before the text-FBX converter (2026-11-28: 293 in the user's "assorted" pack, "ASCII FBX
    files are not supported"): converted to OBJ (pipeline/fbx_ascii.py) next to the pack's other conversions,
    measured and pictured in Blender, and their records made usable. The original .fbx stays where it was.
    Returns (fixed, still failed)."""
    idx = load_index()
    todo = [(pk, m) for pk in idx["packs"] for m in pk["models"]
            if m.get("status") != "ok" and str(m.get("file", "")).lower().endswith(".fbx")
            and fbx_ascii.is_ascii_fbx(ROOT / m["file"])]
    log(f"[convert] {len(todo)} text FBX model(s) to convert")
    done = []
    for i, (pk, m) in enumerate(todo):
        if i % 10 == 0:
            progress.report(0.05 + 0.45 * i / max(1, len(todo)), f"Converting {i + 1}/{len(todo)}")
        src = ROOT / m["file"]
        try:
            res = fbx_ascii.convert(src, PACKS / pk["id"] / "_converted" / slug(src.stem) / m["id"][-6:])
            done.append((m, Path(res["obj"]), res["note"]))
        except Exception as exc:
            m["note"] = f"could not convert the text FBX: {str(exc)[:160] or exc.__class__.__name__}"
            log(f"[convert] {src.name}: {m['note']}")
    if done:
        progress.report(0.5, f"Measuring {len(done)} model(s) in Blender")
        measured = _probe([(obj, "obj") for _, obj, _ in done], log)
        for m, obj, note in done:
            got = measured.get(str(obj), {})
            if got.get("ok"):
                m.update(status="ok", source_file=m["file"], file=str(obj.relative_to(ROOT)).replace("\\", "/"),
                         format="obj", note=note, height=got["height"], width=got["width"], depth=got["depth"])
            else:
                m["note"] = f"converted, but Blender opened nothing: {got.get('error') or 'empty'}"
        save_index(idx)
        fixed = [m for m, _, _ in done if m.get("status") == "ok"]
        make_previews(fixed, log)
        save_index(idx)                                   # with the pictures
    fixed = [m for m, _, _ in done if m.get("status") == "ok"]
    left = len(todo) - len(fixed)
    log(f"[convert] {len(fixed)} model(s) ready to use" + (f", {left} still can't be used" if left else ""))
    progress.report(1.0, "Done")
    return len(fixed), left


MADE_PACK = "made_3d"          # models the studio made itself (model3d.py: a drawing -> TRELLIS 2 -> GLB)
HANDMADE = "handmade_videos"                         # the things of the handmade story videos: a cartoon bear is no answer to "a bear"


def add_made(kind, glb, looks="", log=print, **extra):
    """A model the studio made (model3d.make) joins the library in its own pack, "Made 3D": measured and pictured
    like an import, so it's matched by name, sized and reused in every later video. extra goes into its record
    (motion: what its body can do, checked). Returns the record (status "ok"), or None when Blender
    couldn't measure it."""
    import propgen
    glb = Path(glb)
    dest = PACKS / MADE_PACK
    dest.mkdir(parents=True, exist_ok=True)
    stem = slug(kind)[:40] or "thing"
    target, n = dest / f"{stem}.glb", 2
    while target.exists():
        target, n = dest / f"{stem}_{n}.glb", n + 1
    shutil.copyfile(glb, target)
    drawing = glb.with_suffix(".drawing.png")
    if drawing.exists():
        shutil.copyfile(drawing, target.with_suffix(".drawing.png"))
    m = _probe([(target, "glb")], log).get(str(target), {})
    if not m.get("ok"):
        log(f"[3d] Blender couldn't measure the made model for '{kind}': {m.get('error')}")
        return None
    rel = target.relative_to(dest)
    rec = {"id": f"{MADE_PACK}_{target.stem}_{hashlib.md5(str(rel).encode('utf-8')).hexdigest()[:6]}",
           "name": kind.replace("_", " "), "file": str(target.relative_to(ROOT)).replace("\\", "/"), "format": "glb",
           "folder": "", "size_mb": round(target.stat().st_size / 1048576, 2),
           # its own name only: with the words of its looks in here match() never found it again (a made model only
           # plays a name that has all its tags), so every video made the same thing once more
           "tags": sorted(words(kind)), "description": str(looks or "")[:160],
           "category": "Animals" if propgen.animal_family(kind) else
           min(kind_category(kind) - NOT_PICKED or {"Household"}),
           "height": m["height"], "width": m["width"], "depth": m["depth"], "status": "ok", "made": True,
           "hash": file_hash(target), **extra}
    make_previews([rec], log)
    idx = load_index()
    pack = next((p for p in idx["packs"] if p["id"] == MADE_PACK), None)
    if pack is None:
        pack = {"id": MADE_PACK, "name": "Made 3D (made by the studio on this PC)", "license": "Made by the studio",
                "source": "model3d.py (TRELLIS 2 in ComfyUI)", "added": time.time(), "skipped": 0, "models": []}
        idx["packs"].append(pack)
    pack["models"].append(rec)
    save_index(idx)
    log(f"[3d] '{kind}' is in your library now (Assets -> Imported -> Made 3D)")
    return rec


def delete_pack(pid):
    idx = load_index()
    pack = next((p for p in idx["packs"] if p["id"] == pid), None)
    if not pack:
        raise ValueError(f"no pack '{pid}'")
    folder = PACKS / pid
    if folder.exists():                    # never hard-delete: the pack folder goes to .trash
        (PACKS / ".trash").mkdir(parents=True, exist_ok=True)
        folder.replace(PACKS / ".trash" / f"{pid}-{time.strftime('%Y%m%d-%H%M%S')}")
    idx["packs"] = [p for p in idx["packs"] if p["id"] != pid]
    save_index(idx)
    return pack


def delete_models(ids):
    """Remove single models: their files (same name, any extension: .obj + .mtl...) and preview move to
    packs/.trash/models-<stamp>/ (never hard-deleted); they leave the index. Shared textures stay. Returns the count."""
    ids = set(ids)
    idx = load_index()
    dest = PACKS / ".trash" / f"models-{time.strftime('%Y%m%d-%H%M%S')}"
    n = 0
    for pack in idx["packs"]:
        keep = []
        for m in pack.get("models", []):
            if m["id"] not in ids:
                keep.append(m)
                continue
            f = ROOT / m["file"]
            # only this model's own file (+ an OBJ's .mtl): the same name in another format may be the copy we keep
            own = [f] + ([f.with_suffix(".mtl")] if f.suffix.lower() == ".obj" else [])
            if m.get("source_file"):
                own.append(ROOT / m["source_file"])
            for sib in [x for x in own if x.exists()]:
                rel = sib.relative_to(PACKS) if PACKS in sib.parents else Path(pack["id"]) / sib.name
                (dest / rel).parent.mkdir(parents=True, exist_ok=True)
                sib.replace(dest / rel)
            pv = PREVIEWS / f"{m['id']}.png"
            if pv.exists():
                (dest / "previews").mkdir(parents=True, exist_ok=True)
                pv.replace(dest / "previews" / pv.name)
            n += 1
        pack["models"] = keep
    save_index(idx)
    return n


# ----------------------------------------------------------------------------- duplicates
def file_hash(path):
    h = hashlib.sha1()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _model_file(m):
    return ROOT / (m.get("source_file") or m["file"])     # an MDL's original, not its converted OBJ


def known_hashes(idx):
    """hash -> model name for everything imported (hashes worked out and stored for older models)."""
    out, changed = {}, False
    for pack in idx["packs"]:
        for m in pack.get("models", []):
            if not m.get("hash"):
                f = _model_file(m)
                if not f.exists():
                    continue
                m["hash"], changed = file_hash(f), True
            out.setdefault(m["hash"], m["name"])
    if changed:
        save_index(idx)
    return out


FORMAT_PREF = ["obj", "fbx", "blend", "glb", "mdl"]          # which copy of a model saved in several formats is kept


def find_duplicates():
    """[[kept model, duplicate, ...]]: models whose files are byte-for-byte the same (the first imported is kept),
    and one model saved in several formats in the same pack (same file name, a different format each - OBJ kept,
    then FBX, then BLEND)."""
    idx = load_index()
    known_hashes(idx)
    groups, seen = [], set()
    by_hash = {}
    for pack in idx["packs"]:                      # packs are in import order: the first copy is the original
        for m in pack.get("models", []):
            if m.get("hash"):
                by_hash.setdefault(m["hash"], []).append({"id": m["id"], "name": m["name"], "pack": pack["name"],
                                                          "format": m.get("format")})
    for g in by_hash.values():
        if len(g) > 1:
            groups.append(g)
            seen |= {x["id"] for x in g}
    for pack in idx["packs"]:
        by_stem = {}
        for m in pack.get("models", []):
            if m["id"] not in seen:
                by_stem.setdefault(Path(m.get("source_file") or m["file"]).stem.lower(), []).append(m)
        for g in by_stem.values():
            fmts = [x.get("format") for x in g]
            if len(g) > 1 and len(set(fmts)) == len(fmts):
                g = sorted(g, key=lambda x: FORMAT_PREF.index(x.get("format")) if x.get("format") in FORMAT_PREF else 9)
                groups.append([{"id": x["id"], "name": x["name"], "pack": pack["name"], "format": x.get("format")}
                               for x in g])
    return groups


def remove_duplicates():
    """Every copy after the first goes to the trash (delete_models). Returns how many were removed."""
    extra = [m["id"] for g in find_duplicates() for m in g[1:]]
    return delete_models(extra) if extra else 0


# ----------------------------------------------------------------------------- categories
# One fixed list, set by hand (2026-12-15, the user: the AI's sorting and naming weren't good enough). Nothing is
# guessed: a model without one of these names stored is Unknown.
CATEGORIES = ("Building parts", "Buildings", "People", "Animals", "Dinosaurs", "Fantasy & creatures", "Vehicles",
              "Street & traffic", "Signage", "Trees", "Nature", "Food", "Utensils", "Containers", "Furniture",
              "Appliances", "Lights", "Household", "Tools", "Weapons", "Machinery", "Graves & spooky", "Shapes",
              "Unknown")
NOT_PICKED = {"Building parts", "Unknown"}      # only by hand (a model id): never matched for a video or a set


def category_map():
    """model id -> category (the same categories the Assets page shows)."""
    return {m["id"]: m["category"] if m.get("category") in CATEGORIES else "Unknown"
            for pack in packs() for m in pack.get("models", [])}


def categorised():
    """Every model with a "category" (and its pack's name/license), for the Assets page."""
    out, cats = [], category_map()
    for pack in packs():
        for m in pack.get("models", []):
            pv = PREVIEWS / f"{m['id']}.png"
            out.append({**m, "category": cats.get(m["id"], "Unknown"), "pack_id": pack["id"], "pack": pack["name"],
                        "license": pack.get("license", ""), "real_height": real_height(m),
                        "preview_v": int(pv.stat().st_mtime) if pv.exists() else 0})   # a redrawn picture shows
    return out


# ----------------------------------------------------------------------------- lookup (used by scenes and cast)
# The categories a THING ASKED FOR may be in, by its main word (never a model's own category). A word can be in
# several: a sink could be sorted under Furniture, Appliances or Household.
KIND_WORDS = {
    "Buildings": "house building tower castle cabin hut shop store church temple barn factory lighthouse skyscraper "
                 "tent school hospital hotel windmill fortress pyramid garage station shed cottage mansion palace "
                 "bridge coop hutch kennel hive henhouse silo well",
    "People": "human man woman person people boy girl guy lady worker character soldier kid child astronaut farmer "
              "king chef doctor",
    "Animals": "pug dog cat cow horse pig sheep llama zebra rat mouse frog snake spider wasp bee bat bird fish shark "
               "whale dolphin manta ray chicken duck rabbit bear fox deer lion tiger elephant monkey penguin turtle "
               "crab octopus wolf goat pigeon butterfly puppy kitten goldfish",
    "Dinosaurs": "trex triceratops stegosaurus apatosaurus parasaurolophus velociraptor dinosaur dino raptor",
    "Fantasy & creatures": "dragon slime skeleton ghost zombie monster goblin creature alien robot vampire demon "
                           "witch snowman",
    "Vehicles": "car cars taxi bus train ambulance bicycle bike suv cop police truck van boat ship plane airplane "
                "helicopter tractor motorcycle scooter tram rocket jeep schoolbus sportscar normalcar minivan lorry "
                "pickup sedan limousine firetruck racecar spaceship rover ufo submarine",
    "Street & traffic": "traffic sign cone streetlight lamppost hydrant mailbox bench fence road barrier bin dumpster",
    "Signage": "sign signpost billboard poster banner flag",
    "Trees": "tree pine oak palm birch willow log stump bush cactus",
    "Nature": "pine oak palm birch bush shrub grass rock stone boulder flower plant leaf log stump cactus mushroom "
              "fern reed lily cloud mountain hill crystal meteor asteroid",
    "Food": "food apple banana bread burger cake candy carrot cheese cherry cookie corn croissant cupcake donut "
            "doughnut egg fries grape hotdog icecream ice cream lemon meat melon orange pancake pear pepper pie "
            "pineapple pizza potato sandwich sausage steak strawberry sushi taco tomato watermelon pumpkin bottle can "
            "soda juice milk coffee tea wine beer fruit vegetable fish turkey crab avocado bacon broccoli eggplant "
            "honey ketchup onion mushroom popcorn chocolate lollipop chicken",
    "Utensils": "cup mug plate bowl fork knife spoon spatula pan chopstick tray bottle glass pot jar kettle board "
                "whisk shaker scissors cauldron",
    "Containers": "bottle can jar box crate barrel chest basket bucket bag sack pot cup mug bowl tank bin package "
                  "present gift cauldron",
    "Furniture": "chair table bed sofa couch desk shelf bookshelf bookcase cabinet cupboard drawer wardrobe closet "
                 "stool armchair nightstand dresser bench mirror door window bath bathtub shower sink toilet rug "
                 "cushion carpet curtain rack fireplace",
    "Appliances": "tv television fridge freezer oven stove microwave toaster kettle blender dishwasher computer "
                  "laptop monitor radio phone machine sink refrigerator keyboard speaker antenna",
    "Lights": "lamp light lantern candle chandelier bulb torch streetlight lamppost flashlight",
    "Household": "rug carpet curtain mirror clock painting frame pillow cushion vase pot door window bath bathtub "
                 "shower sink toilet candle towel book coin doll envelope letter key paper phone trophy umbrella",
    "Tools": "tool hammer saw wrench screwdriver shovel axe pickaxe drill ladder rope rake anvil crowbar toolbox "
             "chainsaw scissors",
    "Weapons": "weapon sword gun rifle pistol knife dagger axe shield spear bomb cannon grenade shotgun bow bullet "
               "arrow",
    "Machinery": "machine engine generator robot excavator tractor crane bulldozer forklift satellite antenna",
    "Graves & spooky": "grave gravestone tombstone tomb coffin skull skeleton ghost zombie bone pumpkin crypt",
    "Shapes": "cube sphere cylinder cone pyramid star arrow",
}
_KIND_WORDS = {name: words(ws) for name, ws in KIND_WORDS.items()}     # through words(): "cactus" is "cactu" in there


# No model with the thing's own name: the nearest stand-in the user has, by kind, best first. A near fit (an
# ambulance for a mail van) looks far better than shapes the AI makes up - but only within a kind that reads
# right: a vehicle for a vehicle, the same animal for an animal (never a cow for a cat).
NEAREST = {
    "van": ["van", "ambulance", "suv", "bus", "car", "taxi"], "minivan": ["van", "suv", "car"],
    "truck": ["truck", "lorry", "van", "ambulance", "bus", "suv", "car"], "lorry": ["truck", "van", "bus"],
    "pickup": ["truck", "suv", "car"], "firetruck": ["truck", "ambulance", "bus"],
    "delivery": ["van", "truck", "ambulance", "suv"], "postal": ["van", "truck", "ambulance"],
    "car": ["car", "taxi", "suv", "cop"], "vehicle": ["car", "van", "suv", "taxi"], "auto": ["car", "taxi"],
    "automobile": ["car", "taxi"], "sedan": ["car", "taxi"], "jeep": ["suv", "car"], "limo": ["car"],
    "limousine": ["car"], "racecar": ["sport", "car"], "police": ["cop"], "cruiser": ["cop"],
    "cab": ["taxi", "car"], "coach": ["bus"], "schoolbus": ["bus"], "tram": ["train", "bus"],
    "trolley": ["train", "bus"], "subway": ["train"], "locomotive": ["train"], "bike": ["bicycle"],
    "cycle": ["bicycle"], "ambulance": ["ambulance", "van", "suv"],
    "dog": ["dog", "pug"], "puppy": ["dog", "pug"], "doggo": ["dog", "pug"], "mouse": ["mouse", "rat"],
    "mice": ["mouse", "rat"], "goldfish": ["fish"], "koi": ["fish"], "salmon": ["fish"], "trout": ["fish"],
    "tuna": ["fish"], "orca": ["whale", "dolphin"], "dinosaur": ["trex", "triceratops", "apatosaurus"],
    "dino": ["trex", "triceratops"], "pony": ["horse"], "piglet": ["pig"], "lamb": ["sheep"],
    "toad": ["frog"], "serpent": ["snake"], "bee": ["wasp"], "hornet": ["wasp"], "monster": ["slime", "dragon"],
}


def _word_score(w, tags):
    """1 for the word itself in the model's name, less for a stand-in from NEAREST (earlier = closer), else 0."""
    if w in tags:
        return 1.0
    for i, t in enumerate(NEAREST.get(w, [])):
        if t in tags:
            return max(0.5, 0.85 - 0.07 * i)
    return 0.0


def _ordered_words(text):
    out = []
    for tok in re.split(r"[^a-zA-Z0-9]+", re.sub(r"([a-z])([A-Z])", r"\1 \2", str(text or ""))):
        for w in sorted(words(tok)):
            if w not in out:
                out.append(w)
    return out


# Where it is decides between categories: a "fish" in a kitchen is food, in an aquarium an animal.
SETTING_CATS = [
    ("kitchen restaurant cafe bakery diner market supermarket picnic food dinner lunch breakfast pizzeria buffet "
     "canteen cafeteria grocery", ["Food", "Utensils", "Containers", "Appliances"]),
    ("farm barn zoo ocean sea aquarium underwater pond lake river jungle safari reef stable", ["Animals"]),
    ("forest park garden woods meadow beach island mountain camp campsite field valley desert", ["Nature", "Trees"]),
    ("street city road town parking highway garage traffic intersection crossing downtown",
     ["Vehicles", "Street & traffic", "Signage", "Buildings"]),
    ("room bedroom living house home office school classroom library hotel apartment studio hall lobby",
     ["Furniture", "Appliances", "Lights", "Household"]),
    ("dungeon castle cave haunted graveyard crypt tomb lair", ["Fantasy & creatures", "Graves & spooky"]),
    ("museum prehistoric jurassic dinosaur", ["Dinosaurs"]),
]
INDOOR_WORDS = set(("room kitchen cafe office shop store school house home inside indoor restaurant bakery library "
                    "hall bedroom classroom museum apartment hotel lobby post diner bar gym studio basement attic "
                    "garage hospital").split())
OUTDOOR_ONLY = {"Vehicles", "Street & traffic", "Buildings", "Trees", "Dinosaurs"}    # in a room only when asked for
SYNONYMS = {"street": {"traffic", "road"}, "road": {"traffic", "street"}, "traffic": {"street", "road"},
            "sofa": {"couch"}, "couch": {"sofa"}, "kitty": {"cat"}, "doggy": {"dog"}, "lorry": {"truck"}}


def kind_category(kind):
    """The categories a thing's own name may be in (its main word first), an empty set when no word says."""
    for w in reversed(_ordered_words(kind)):
        hit = {name for name, cw in _KIND_WORDS.items() if w in cw}
        if hit:
            return hit
    return set()


# ----------------------------------------------------------------------------- crowds
# "a crowd", "an army of cats", "the audience": several imported models in a loose group instead of one made-up
# shape (four boxes for "a feline army marching"). People come from the People category (the Posed Background
# Humans pack), picked by what the crowd does; anything else ("herd of cows") is that thing's model, repeated.
GROUP_WORDS = set("army armies crowd crowds team teams group groups squad troops audience everyone everybody people "
                  "herd flock swarm gang class family families fans spectators onlookers mob horde pack band "
                  "choir parade line queue villagers tourists shoppers customers students kids children "
                  "soldiers guards".split())
PEOPLE_GROUPS = set("crowd audience everyone everybody people team squad troops gang class family fans spectators "
                    "onlookers mob horde band choir parade line queue villagers tourists shoppers customers "
                    "students kids children soldiers guards army".split())
CROWD_POSES = [      # words in the name/description -> pose words in the model names, best first
    (("cheer", "cheering", "audience", "fans", "spectators", "concert", "stadium", "party", "celebrate", "applause",
      "clap"), ("cheering", "waving", "standing")),
    (("march", "marching", "army", "soldiers", "troops", "parade", "walking", "walk", "queue", "line", "shoppers",
      "tourists"), ("walking", "standing")),
    (("run", "running", "chase", "chasing", "flee", "fleeing", "stampede", "rush", "mob", "horde"),
     ("running", "walking")),
    (("scared", "scary", "horror", "afraid", "shock", "shocked"), ("coveringeyes", "lookingup", "standing")),
    (("look", "looking", "watch", "watching", "stare", "staring", "sky", "stars"), ("lookingup", "standing")),
]
SEAT_WORDS = set("sitting seated sit bench benches stands bleachers stadium theater theatre cinema seats".split())
LIVING = {"People", "Animals", "Dinosaurs", "Fantasy & creatures"}     # an actor made from anything else keeps still
FROZEN = ("sitting", "running", "pickingup", "walking")     # a guest can't stand about like that for a whole video
CROWD_SKIP = {"hairstyle", "hair", "head", "bust"}          # parts of people, not people
ANIMAL_ALIASES = {"feline": "cat", "felines": "cat", "kitties": "cat", "kittens": "cat", "canine": "dog",
                  "puppies": "dog", "doggos": "dog", "cattle": "cow", "birds": "bird", "fishes": "fish"}


POSE_WORDS = set("marching running cheering walking waving sitting standing angry happy scared tiny giant big small "
                 "little huge loud cheerful busy".split())
# cast people by role ("Mom: ...") - played by one of the user's imported people, a woman for mom, a man for dad
FEMALE_WORDS = set("mom mum mommy mother woman women girl girls lady grandma granny grandmother aunt sister wife "
                   "queen princess daughter waitress actress she her female".split())
MALE_WORDS = set("dad daddy father man men boy boys guy grandpa grandfather uncle brother husband king prince son "
                 "waiter he him male".split())
CHILD_WORDS = set("kid kids child children boy boys girl girls baby toddler son daughter".split())
ROLE_WORDS = FEMALE_WORDS | MALE_WORDS | CHILD_WORDS | set(
    "teacher doctor nurse chef cook baker police officer cop firefighter farmer mailman postman neighbor neighbour "
    "friend boss scientist pilot driver waiter waitress cashier clerk librarian coach judge stranger".split()) \
    - {"she", "her", "he", "him", "female", "male"}
PERSON_NOUNS = set("person persons man men woman women boy boys girl girls human humans soldier kid kids child "
                   "children student students fan fans shopper shoppers tourist tourists villager villagers "
                   "guard guards customer customers pedestrian pedestrians passerby passersby commuter commuters "
                   "visitor visitors traveler travelers traveller travellers worker workers people".split()) | ROLE_WORDS


WORN = {"dress", "suit", "shirt", "hoodie"}         # what the people in the packs are named after


def is_group(name):
    """Is this cast name a group of things/people ("feline_army", "crowd")?"""
    return bool(set(re.split(r"[_\s]+", str(name).lower())) & GROUP_WORDS)


def _one_per_name(models):
    """One copy of each model name, in the preferred format (the pack has OBJ, FBX and BLEND of each)."""
    best = {}
    for pack, m in models:
        k = (pack["id"], m["name"].lower())
        rank = FORMAT_PREF.index(m["format"]) if m.get("format") in FORMAT_PREF else 9
        if k not in best or rank < best[k][0]:
            best[k] = (rank, pack, m)
    return [(p, m) for _, p, m in best.values()]


def person_def(name, looks="", setting="", seed=0):
    """One imported person for a cast member ("mom", "pedestrian"): a model definition like any imported prop
    (it moves as a whole and can't move its mouth, but speaks with its own voice), or None."""
    d = crowd_def(name, looks, setting, n=1, seed=seed)
    if not d or not d.get("crowd"):
        return None
    m = dict(d["crowd"][0])
    m.update(kind=re.sub(r"[^a-z0-9]+", "_", str(name).lower()).strip("_"), looks=looks or m.get("looks", ""),
             person=True)
    return m


def crowd_def(name, looks="", setting="", n=None, seed=0):
    """A cast/prop definition for a group: {"crowd": [member defs], "offsets": [[x, y, turn]...], ...}, or None
    when there's nothing to build it from. Members stand in two loose rows facing the camera side (-y)."""
    import random
    text = f"{name} {looks}".lower().replace("_", " ")
    ws = set(re.findall(r"[a-z]+", text))
    rng = random.Random(f"{name}|{seed}")
    # what the group is made of: the name's own words ("feline_army", "cow_herd"), or what follows "of" in the
    # description ("a herd of cows") - not every word of it ("people at the beach" isn't a group of beaches)
    src = re.findall(r"[a-z]+", str(name).lower().replace("_", " ")) + \
        re.findall(r"\bof\s+(?:the\s+|many\s+|angry\s+|happy\s+)?([a-z]+)", str(looks).lower())
    noun = [ANIMAL_ALIASES.get(w, w) for w in src if w not in GROUP_WORDS and w not in NOISE and len(w) > 2
            and w not in POSE_WORDS and w not in PERSON_NOUNS and w not in SEAT_WORDS]
    cats = category_map()
    members = []
    thing = None
    if noun:
        for w in noun:                                         # "army of cats", "herd of cows", "feline army"
            d = match(w, looks, "" if w in ("chicken", "chickens") else setting)     # a flock is alive, also in a kitchen
            # the model must BE the thing, by its name - a "wall" in a pack folder called "meow" played a talking
            # cat (the folder is one of its tags), 2026-12-11
            if d and cats.get(d["model"]["id"]) != "People" and (
                    w.rstrip("s") in {x.rstrip("s") for x in words(d.get("name") or "")} or d.get("stand_in")):
                thing = d
                break
    named = noun
    if thing:
        big = float(thing.get("width") or 1.0)          # three dinosaurs fill a set; six cats don't
        members = [dict(thing) for _ in range(n or (3 if big > 2.5 else 4 if big > 1.2 else rng.randint(4, 6)))]
    elif named:
        return None                                      # "an army of cats" with no cat model: not people
    elif not ws & PEOPLE_GROUPS and not ws & PERSON_NOUNS:
        return None                                      # "pack" alone (a sticker pack) is no group of people
    else:
        seats = bool(ws & SEAT_WORDS)                    # sitting models sit on thin air unless there are seats
        people = _one_per_name([(p, m) for p in packs() for m in p.get("models", [])
                                if m.get("status") == "ok" and cats.get(m["id"]) == "People"
                                and not words(m["name"]) & CROWD_SKIP
                                and (seats or "sitting" not in m["name"].lower())])
        if n == 1:                                       # (unless the script names that very model: "female_running")
            flat = lambda s: re.sub(r"[^a-z]", "", s.lower())
            people = [pm for pm in people if flat(pm[1]["name"]) in flat(text)
                      or not any(f in flat(pm[1]["name"]) for f in FROZEN)]
        if not people:
            return None
        # a woman for "mom", a man for "dad", a child for "kid" - when the pack names say which
        sex = "female" if ws & FEMALE_WORDS else "male" if ws & MALE_WORDS else None
        kid = bool(ws & CHILD_WORDS)
        fit = [pm for pm in people if (not sex or sex in words(pm[1]["name"]) or
                                       (sex == "female" and words(pm[1]["name"]) & {"woman", "girl", "lady"}) or
                                       (sex == "male" and words(pm[1]["name"]) & {"man", "boy", "guy"}))
               and (not kid or words(pm[1]["name"]) & {"kid", "child", "boy", "girl"})]
        people = fit or people
        want = next((poses for trig, poses in CROWD_POSES if ws & set(trig)), ("standing", "waving", "lookingup"))

        def pose_rank(pm):
            nm = pm[1]["name"].lower().replace(" ", "")
            return next((i for i, p in enumerate(want) if p in nm), len(want))
        # one person (a cast member): the plainest pose ("Female Standing", not "...CoveringEyes")
        people.sort(key=lambda pm: (pose_rank(pm), len(words(pm[1]["name"])) if n == 1 else 0, rng.random()))
        best = [pm for pm in people if pose_rank(pm) < len(want)] or people
        k = n or rng.randint(5, 7)
        pick = (best * k)[:k] if len(best) < k else best[:max(k, 1)]
        # sitting models are short and the files use any units: one scale for the whole pack, from its standing
        # people (1.72 m), so a sitting person is sitting-height, not a giant
        for pack, m in pick:
            stand = [x.get("height") for x in pack.get("models", []) if x.get("height") and
                     "standing" in x["name"].lower() and not words(x["name"]) & CROWD_SKIP]
            ref = sorted(stand)[len(stand) // 2] if stand else max(0.01, float(m.get("height") or 1.7))
            d = match_model(pack, m, m["name"], looks)
            h = float(m.get("height") or ref) * 1.72 / ref
            d.update(height=round(h, 3), width=round(max(0.45, d["width"] * h / max(d["height"], 0.01)), 3),
                     needs_height=False)
            d.pop("needs_height", None)
            members.append(d)
    if not members:
        return None
    # two loose rows, the back row shifted half a gap so heads don't hide each other
    gap = max(0.75, max(m["width"] for m in members) * 1.05)
    offsets, row_n = [], (len(members) + 1) // 2
    for i, m in enumerate(members):
        row, col = (0, i) if i < row_n else (1, i - row_n)
        cnt = row_n if row == 0 else len(members) - row_n
        x = (col - (cnt - 1) / 2) * gap + (gap / 2 if row else 0.0) + rng.uniform(-0.12, 0.12)
        y = row * gap * 0.9 + rng.uniform(-0.1, 0.1)
        offsets.append([round(x, 2), round(y, 2), round(rng.uniform(-0.35, 0.35), 2)])
    span_x = max(abs(o[0]) for o in offsets) + gap / 2
    return {"kind": re.sub(r"[^a-z0-9]+", "_", str(name).lower()).strip("_"), "looks": looks, "by": "imported",
            "source": "imported", "name": f"crowd of {members[0]['name']}", "pack": members[0].get("pack", ""),
            "crowd": members, "offsets": offsets, "parts": [],
            "height": round(max(m["height"] for m in members), 3), "width": round(span_x * 2, 2),
            "radius": round(max(span_x, gap), 2), "place": "near"}


def _setting_cats(setting):
    ws = set(re.findall(r"[a-z]+", str(setting or "").lower()))
    return {c for wl, cats in SETTING_CATS if ws & set(wl.split()) for c in cats}, bool(ws & INDOOR_WORDS)


# two words that make a different thing: a model named with one isn't the thing its last word says
COMPOUNDS = ("hot dog", "corn dog", "dog house", "dog bowl", "dog bed", "dog toy", "cat food", "cat bed", "cat toy",
             "fish food", "fish tank", "fish bowl", "bird house", "bird cage", "bird feeder", "horse shoe",
             "rocking horse", "teddy bear", "gummy bear", "jelly fish", "star fish", "sea horse", "cow boy",
             "bull dozer", "fire place", "fire truck", "fire hydrant", "lady bug", "butter fly", "dragon fly",
             "egg plant", "pine apple", "light bulb", "light house", "moon cake", "sun flower", "snow man",
             "car park", "house plant", "tree house", "bat ball", "duck tape", "baseball bat", "tissue box",
             "rice paddle", "gingerbread man", "ice cream cup", "toothbrush cup", "ferris wheel", "flower bush",
             "melon baller", "rice ball", "cognac balloon", "piggy bank", "chainsaw sword", "popsicle strawberry",
             "cannon ball", "police car", "satellite dish", "house long")   # (the space kit's long capsule)
FOOD_SAID = set("food meal dish roast roasted fried grilled baked cooked crispy golden bbq barbecue barbecued rotisserie "
                "nugget nuggets leg legs wing wings drumstick drumsticks dinner lunch".split())
DRINK_SAID = set("drink drinks drinking wine beer water champagne cocktail whiskey shot juice milk tall empty".split())
PACK_LOCK, PACK_PREFER = False, None    # make_set (style B): models for one set come from one pack


# Buildings and vehicles: a model whose name has one of these (and the thing asked for doesn't) is that big thing,
# whatever its other words say - packs name files noun-first ("tower-watch", "house-door", "ship-wheel")
BIG_NOUNS = {"tower", "house", "building", "castle", "ship", "boat", "bridge", "station", "shop", "store", "tent",
             "cabin", "hut", "truck", "bus", "train", "plane", "fortress", "temple", "church", "barn", "factory",
             "lighthouse", "skyscraper", "sawmill", "coop", "hutch", "kennel", "shed", "hive", "henhouse"}


# a holder / container named BEFORE the thing is what the model is: "shelf small candles", "crate apples", "tray
# cups" (after it, the thing is still the thing: "Gold Coin Stack" is coins)
HOLDERS = {"shelf", "shelves", "rack", "stand", "holder", "crate", "box", "chest", "cabinet", "cupboard", "cart",
           "tray", "basket", "barrel", "bucket", "display", "case", "pile", "table", "counter", "bag", "sack",
           "banner", "flag", "blender", "cooler"}


def _held_by(seen_name, head, kw):
    words = seen_name.split()
    at = next((i for i, w in enumerate(words) if w == head or w.rstrip("s") == head.rstrip("s")), None)
    return at is not None and any(w in HOLDERS and w not in kw for w in words[:at])


# Parts and places of other things: after another thing they only say which one ("lampWall" is a lamp, "machine-window"
# a machine, "bookcaseClosedDoors" a bookcase, "towelrail" a towel rail), and a thing before them stays itself
PART_WORDS = {"door", "window", "wall", "floor", "ceiling", "roof", "rail", "column", "pipe", "corner", "side", "top",
              "handle", "lid", "wheel", "lever", "button", "switch", "ramp", "hat",
              "nail"}


@functools.lru_cache(maxsize=1)
def _things():
    """Words that are a thing by themselves: the last word of every stock prop's names ("oven", "lamp", "wrench")."""
    import propwords
    import stock_props
    last = {w for e in stock_props.STOCK.values() for phrase in e["words"] for w in words(phrase[-1])}
    amounts = {"bar", "roll", "leg", "stack", "pile", "row", "gnome"}  # "Gold Coin Stack" is coins, "ChickenLeg" chicken
    return last - PART_WORDS - propwords.DESCRIBING - propwords.MATERIALS - amounts | {"character", "cross", "light"}


@functools.lru_cache(maxsize=None)
def _name_words(name):
    """A model's name in order, without numbers and copy letters ("box B")."""
    return [w for w in _ordered_words(name) if len(w) > 1 and not w.isdigit()]


def _main_noun(m, head, kw, cat=None):
    """Is `head` what this model IS? 0 = no, it is only part of another thing's name ("toaster oven" for a toaster - she
    held a 30 cm oven, production 2026-12-15), 1 = yes, with something ("Mug with office tools", "Cup of tea"), 2 = yes.
    A name that doesn't have the word ("Ks5XPumVji") goes by its folder ("Wizard Gnome"), unless it names a thing."""
    if cat == "Machinery" and head in ("gate", "door", "window", "wall"):
        return 0                                                         # a space kit's "gate simple" is a ring portal
    other = _things() - set(kw) - (BIG_NOUNS if head in BIG_NOUNS else set())      # "Cabin shed" is a cabin
    parts = re.split(r"[\s_-]+(?:with|of)[\s_-]+", m.get("name") or "", flags=re.I)

    def find(ws):
        return next((i for i, w in enumerate(ws) if _word_score(head, {w}) > 0
                     or len(head) > 3 and w.endswith(head)), None)        # "kitchentable"

    ws = _name_words(parts[0])
    at = find(ws)
    if at is None:
        if other & set(ws):
            return 0
        ws = _name_words(str(m.get("folder") or "").split("/")[-1])
        at = find(ws)
        if at is None or head in BIG_NOUNS:                              # a "factory" folder holds its machines
            return 0 if head in BIG_NOUNS else 1
        parts = ["", ""]                                                 # a model named after it comes first
    if other & set(ws[at + 1:]):
        return 0
    if head in PART_WORDS and (other & set(ws[:at]) or ws[at] != head and ws[at].endswith(head)
                                and other & words(ws[at][:-len(head)])):
        return 0
    return 1 if len(parts) > 1 else 2


def match(kind, looks="", setting=""):
    """The imported model for `kind`, as a prop definition (same shape as propgen's), or None.
    - The LAST word of the name is the thing itself ("mail van", "police car", "ice cream truck"): a model must be
      that thing or a stand-in for it (NEAREST: a van -> the ambulance). Scored over all the words (police car ->
      Cop, not SportsCar).
    - Words that disagree reject a model: a "plant pot" isn't the CookingPot (both have a describing word the other
      lacks), a "table lamp" isn't a table (no lamp = no match, it gets generated).
    - A model with every word of a longer name comes first ("teddy bear" is the Teddy Bear, not the Bear).
    - Categories (category_map): the ones the thing's own name may be in first (a carrot in a dungeon is food, not a
      carrot-headed creature), then the setting's (a kitchen's fish is the food one, elsewhere it's alive); inside a
      room a street/vehicle/building/tree model is only used when the thing asked for is one (a van crashing into a
      shop is fine, a "light" in a cafe is not the traffic light). Building parts and Unknown are never used."""
    global PACK_PREFER                      # set below: the first match picks the set's pack (style B)
    import propwords
    import stock_props
    kw = _ordered_words(" ".join(propwords.without_with(propwords.words(kind))))   # "bed with speaker" = a bed
    if not kw:
        return None
    head, lt = kw[-1], words(looks)
    core = set(propwords.core_words(kind)) | {kw[-1]}
    cats = category_map()
    want_cats, indoor = _setting_cats(setting)
    kcats = kind_category(kind)
    if head == "pot" and {"flower", "plant"} & set(kw):
        kcats = {"Household"}               # not one for cooking
    name_words = [w for w in kw if w in core]
    asked = set(re.findall(r"[a-z]+", f"{kind} {looks}".replace("_", " ").lower()))
    meal = "Food" in want_cats or bool(asked & FOOD_SAID)
    eyewear = re.search(r"glasses$", kind.strip().lower()) and not meal and not asked & DRINK_SAID

    def several(text):
        return any(t != head and words(t) == {head} for t in re.findall(r"[a-z]+", text))
    toy = bool(asked & {"toy", "plush", "plushie", "stuffed"}) or stock_props.STOCK.get(stock_props.match(kind), {}).get("category") == "Toys"     # "toy shark": not a real one
    best, best_key = None, None
    for pack in packs():
        for m in pack.get("models", []):
            mcat = cats.get(m["id"])
            if m.get("status") != "ok" or mcat in NOT_PICKED or toy and mcat in ("Animals", "Dinosaurs"):
                continue
            tags = {_single(w) for w in (m.get("tags") or []) if not w.isdigit()}
            hs = _word_score(head, tags)
            if hs <= 0:
                continue
            seen_name = re.sub(r"([a-z])([A-Z])", r"\1 \2", f"{m.get('name', '')} {m.get('original_name') or ''}")
            seen_name = seen_name.lower().replace("-", " ").replace("_", " ")     # "ChickenCoop" = chicken coop
            seen_name = seen_name.replace("ferriswheel", "ferris wheel")          # (a pack's file name) no wheel
            if any(head in cw.split() and cw in seen_name and cw not in kind.lower().replace("_", " ")
                   for cw in COMPOUNDS):
                continue                    # "Raw Hot Dog" is food, not a dog (it played the dog in a video)
            if (BIG_NOUNS & set(seen_name.split())) - set(kw) - set(NEAREST.get(head, ())) and head not in BIG_NOUNS:
                continue                    # Kenney's "tower-watch" is a watchtower, not a watch (a 15 m "watch"
                #                             filled half the frames of a production video, 2026-12-07)
            if _held_by(seen_name, head, kw):
                continue                    # "shelf small candles" is a shelf (it played a hand-held candle - a
                #                             0.88 m shelf of bottles in her hand, production 2026-12-08)
            if m.get("original_name") and m.get("name"):
                # renamed after its picture: that name wins over the file name - the file "building-structure" is a
                # "Wooden Farm Fence" and was used as a city's buildings; and the thing is before "with" ("Single
                # Bed with Pillow" is a bed, not a pillow)
                own = set(_ordered_words(re.split(r"\s+with\s+", m["name"], flags=re.I)[0]))
                if _word_score(head, own) <= 0:
                    continue
            if pack["id"] in (MADE_PACK, HANDMADE) and any(_word_score(t, set(kw)) <= 0 for t in tags if len(t) > 2):
                continue                    # a model made for another name is no stand-in: "figurines cat dog melt"
                #                             played a cat, "ink dot" a dot, "desktop screenshot" a desktop (2026-12-11)
            if head == "chicken" and mcat == "Food" and not meal:
                continue                    # the bird, not a drumstick
            if eyewear and "glasses" not in seen_name:
                continue                    # "glasses" are for her eyes, "wine glasses" for a drink
            main = _main_noun(m, head, kw, mcat)
            if not main:
                continue                    # another thing with this word in its name: a stock or built-in one is better
            if mcat == "People" and head in WORN and not PERSON_NOUNS & set(name_words):
                continue                    # "Female Dress" is a woman, not a dress
            if kcats == {"People"} and mcat not in ("People", "Fantasy & creatures"):
                continue                    # a chef isn't the chef knife
            whole = len(name_words) > 1 and tags.issuperset(name_words)
            if kcats == {"Animals"} and mcat == "Food" and not whole:
                continue                    # nor a puppy a hot dog, an octopus sushi
            if indoor and mcat in OUTDOOR_ONLY and mcat not in kcats and not whole:
                continue
            unmatched = [w for w in kw if _word_score(w, tags) <= 0 and w in core]   # describing words
            # (shiny, old, red, giant...) never reject: the writer piles them onto simple things
            expanded = set(kw) | {x for w in kw for x in SYNONYMS.get(w, ())} |                 {t for w in kw for t in NEAREST.get(w, [])}
            extra = [t for t in tags if t not in expanded and len(t) > 2 and t not in ("small", "medium", "large")]
            if unmatched and extra and not set(unmatched) & {x for t in extra for x in SYNONYMS.get(t, ())}:
                continue                    # "plant pot" vs CookingPot: each has a word the other doesn't
            if PACK_LOCK and PACK_PREFER and pack["id"] != PACK_PREFER:
                continue                    # set style B: every model from the set's one pack (styles don't clash)
            score = sum(_word_score(w, tags) for w in name_words) / max(1, len(name_words))
            alive = not (mcat == "Food" and "Animals" in kcats)        # a fish in the street isn't a fillet
            # one thing before a row or a stack of them ("Rocks", "pots stacked"), unless several were asked for
            one = several(kind.lower()) or not several(seen_name)
            key = (whole, main, mcat in kcats, one, mcat in want_cats, alive, score, hs, len(lt & tags),
                   -len(tags), m["id"])
            if best_key is None or key > best_key:
                best, best_key = (pack, m), key
    if not best:
        return None                         # nothing is that thing: the studio makes its own
    if PACK_LOCK and not PACK_PREFER:
        PACK_PREFER = best[0]["id"]         # the first match decides the set's pack
    d = match_model(*best, kind, looks)
    if best_key[7] < 1.0:
        d["stand_in"] = True               # not the thing itself: the closest model there is
    return d


def model_def(model_id, kind="", looks=""):
    """A prop definition for one specific imported model (chosen by hand in the video editor)."""
    for pack in packs():
        for m in pack.get("models", []):
            if m["id"] == model_id and m.get("status") == "ok":
                return match_model(pack, m, kind, looks)
    return None


# Real-world heights (m). Model files use any units - a Pug measured 2.65, a Cow 5.1, a Bicycle 3.1 - so a
# model is scaled to how tall the real thing is: this table by name, else Ollama's answer (cached in the index
# as "real_height"), else its own height if that's believable.
MIN_REAL_H = 0.05     # the AI once said a cloud is 0.02 m tall - a flat ribbon in a cutaway (2026-12-05)
TYPICAL_HEIGHT = [
    ({"cloud"}, 2.5), ({"rainbow"}, 3.0),
    ({"traffic", "light"}, 3.0), ({"traffic", "sign"}, 2.2), ({"traffic", "cone"}, 0.7),
    ({"ambulance"}, 2.6), ({"school", "bus"}, 3.0), ({"bus"}, 3.1), ({"train"}, 3.8), ({"tram"}, 3.4),
    ({"truck"}, 3.0), ({"van"}, 2.1), ({"suv"}, 1.8), ({"sport"}, 1.2), ({"taxi"}, 1.5), ({"cop"}, 1.5),
    ({"car"}, 1.45), ({"bicycle"}, 1.05), ({"bike"}, 1.05), ({"motorcycle"}, 1.2), ({"boat"}, 1.5),
    ({"pug"}, 0.35), ({"dog"}, 0.55), ({"cat"}, 0.3), ({"cow"}, 1.5), ({"horse"}, 1.65), ({"pig"}, 0.85),
    ({"sheep"}, 0.9), ({"llama"}, 1.8), ({"zebra"}, 1.4), ({"rat"}, 0.12), ({"frog"}, 0.1), ({"spider"}, 0.08),
    ({"wasp"}, 0.05), ({"snake"}, 0.25), ({"bat"}, 0.2), ({"slime"}, 0.5), ({"dragon"}, 3.0),
    ({"skeleton"}, 1.75), ({"trex"}, 4.5), ({"triceratops"}, 3.0), ({"stegosaurus"}, 4.0),
    ({"apatosaurus"}, 7.0), ({"parasaurolophus"}, 3.5), ({"velociraptor"}, 0.8), ({"whale"}, 4.0),
    ({"shark"}, 1.2), ({"dolphin"}, 0.9), ({"manta"}, 0.6), ({"fish"}, 0.25),
    ({"chair"}, 0.9), ({"stool"}, 0.7), ({"table"}, 0.75), ({"desk"}, 0.75), ({"bed"}, 0.6), ({"sofa"}, 0.85),
    ({"couch"}, 0.85), ({"bookshelf"}, 1.8), ({"shelf"}, 1.6), ({"wardrobe"}, 2.0), ({"lamp"}, 1.5),
    ({"door"}, 2.1), ({"fridge"}, 1.8), ({"tree"}, 5.0), ({"bush"}, 1.0), ({"rock"}, 0.8), ({"flower"}, 0.4),
    ({"crate"}, 0.6), ({"barrel"}, 0.9), ({"plant"}, 0.9),
    ({"male"}, 1.78), ({"man"}, 1.78), ({"female"}, 1.66), ({"woman"}, 1.66), ({"person"}, 1.72),
    ({"human"}, 1.72), ({"soldier"}, 1.78), ({"child"}, 1.2), ({"kid"}, 1.2),
]


def real_height(m):
    """How tall the real thing is (m), or None when only Ollama can say (see ask_height)."""
    if m.get("real_height") and float(m["real_height"]) >= MIN_REAL_H:   # older answers like a 2 cm cloud: ignored
        return float(m["real_height"])
    ws = words(m.get("name", "")) | set(m.get("tags") or [])
    for need, h in TYPICAL_HEIGHT:
        if need <= ws:
            return h
    return None


def ask_height(m, ollama, log=print):
    """Ask Ollama once how tall the real thing is; the answer is kept in the index ("real_height")."""
    if real_height(m) or not ollama:
        return real_height(m)
    try:
        import llm
        r = llm.chat_json(ollama["url"], ollama["model"],
                          'You know real-world sizes. Reply with JSON only: {"height_m": number} - how tall a '
                          "typical real one is, in metres.", f"Object: {' '.join(sorted(words(m['name'])))}",
                          temperature=0.2)
        h = float(r.get("height_m"))
        if not MIN_REAL_H <= h <= 60:
            return None
    except Exception as exc:
        log(f"[imported] couldn't ask how big '{m['name']}' is ({exc.__class__.__name__})")
        return None
    idx = load_index()
    for pack in idx["packs"]:
        for x in pack.get("models", []):
            if x["id"] == m["id"]:
                x["real_height"] = round(h, 3)
    save_index(idx)
    m["real_height"] = round(h, 3)
    log(f"[imported] '{m['name']}' is about {h:.2f} m tall in real life")
    return h


def match_model(pack, m, kind, looks=""):
    raw_h = m.get("height") if m.get("height") and 0.005 <= m["height"] <= 60 else None
    raw_w = max(m.get("width") or 0.0, m.get("depth") or 0.0)
    real = real_height(m)
    if real and raw_h:
        height, width = real, max(raw_w * real / raw_h, 0.3)    # the whole model scales with its height
    else:
        height = raw_h if raw_h and raw_h <= 4 else 1.2           # unknown: believe it only if it's plausible
        width = max(raw_w * (height / raw_h if raw_h else 1.0), 0.3)
        if not real:
            m = dict(m, _needs_height=True)
    return {"kind": kind, "looks": looks, "by": "imported", "source": "imported", "name": m["name"],
            "pack": pack["name"], "license": pack.get("license", ""),
            "model": {"id": m["id"], "file": m["file"], "format": m["format"]},
            **({"motion": m["motion"]} if m.get("motion") else {}),       # blender_cast plays it
            "height": round(height, 3), "width": round(width, 3), "radius": round(width / 2, 2),
            "place": "near", "parts": [],
            **({"needs_height": True} if m.get("_needs_height") else {})}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_imp = sub.add_parser("import")
    p_imp.add_argument("zip")
    p_imp.add_argument("--pack")
    p_imp.add_argument("--license")
    p_imp.add_argument("--source", help="the zip's original file name (shown on the Assets page)")
    sub.add_parser("list")
    sub.add_parser("previews", help="draw a picture for every model that has none")
    sub.add_parser("dedupe", help="move byte-identical copies of models to the trash")
    p_cat = sub.add_parser("set-categories", help="sort models from a JSON list of {id, category}")
    p_cat.add_argument("file")
    p_cat.add_argument("--dry", action="store_true", help="check and count only, save nothing")
    sub.add_parser("convert", help="convert text (ASCII) FBX models that failed to import into OBJ and use them")
    p_reb = sub.add_parser("rebuild", help="rebuild the model list from the pack folders (same ids)")
    p_reb.add_argument("--from", dest="sources", nargs="*", default=[], help="older copies of index.json to borrow from")
    p_reb.add_argument("--no-measure", action="store_true")
    p_del = sub.add_parser("delete")
    p_del.add_argument("pack_id")
    a = ap.parse_args(argv)
    if a.cmd == "import":
        pack = import_zip(a.zip, a.pack, a.license, source_name=a.source)
        ok = sum(1 for m in pack["models"] if m["status"] == "ok")
        print(f"IMPORTED={pack['id']} ok={ok} total={len(pack['models'])}", flush=True)
    elif a.cmd == "list":
        print(json.dumps(packs(), indent=1))
    elif a.cmd == "dedupe":
        print(f"REMOVED={remove_duplicates()}", flush=True)
    elif a.cmd == "set-categories":
        try:
            counts, rest = set_categories(_read(a.file), dry=a.dry)
        except (OSError, ValueError) as exc:
            raise SystemExit(f"{a.file}: {exc}")
        for c, n in counts.items():
            print(f"{n:6}  {c}")
        print(f"{rest} model(s) in the list aren't in the file")
        print(f"CATEGORIES={sum(counts.values())} " + ("(a check only, nothing saved)" if a.dry else "saved"),
              flush=True)
    elif a.cmd == "previews":
        previews_all()
        print("PREVIEWS=done", flush=True)
    elif a.cmd == "rebuild":
        n_p, n_m, n_meas = rebuild_index(a.sources, measure=not a.no_measure)
        print(f"REBUILT packs={n_p} models={n_m} measured={n_meas}", flush=True)
        progress.report(1.0, "Done")
    elif a.cmd == "convert":
        fixed, left = convert_text_fbx()
        print(f"CONVERTED={fixed} LEFT={left}", flush=True)
    elif a.cmd == "delete":
        delete_pack(a.pack_id)
        print(f"DELETED={a.pack_id}", flush=True)


if __name__ == "__main__":
    main()
