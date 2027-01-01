"""The closet: clothes live apart from the characters, who are dressed when something is filmed.

    python pipeline/closet.py list
    python pipeline/closet.py fit <outfit id> <character id>      sews it on, takes its three pictures (the page's "Fit it")

A base model (a .vrm without clothes in it) is NEVER drawn as it is. `dress` swaps the profile's model for a dressed copy:
the episode's outfit, else the profile's, else the character's own default, else `plain`. When even that can't be sewn the
model becomes the placeholder. Models that come with clothes are left alone. When nobody can tell (merged materials, other names), the
user's answer in the profile counts ("clothes": true | false); without one the placeholder plays too.

The clothes are the user's own and private: patterns (*.py) and catalogue.json live in assets/closet/patterns/, never in the repo.
Without that folder there is nothing to wear, and the placeholder plays. An outfit = a pattern + a line in the catalogue. A dressed
model is made once per base model and outfit `version`, then kept: a changed pattern only reaches videos when its version goes
up or it's fitted again, so old videos don't change clothes behind the user's back.
"""
import contextlib
import hashlib
import json
import os
import re
import struct
import subprocess
import sys
import time
from compression import zstd
from datetime import datetime
from pathlib import Path

import awake
import settings as S

PIPE = Path(__file__).resolve().parent
CLOSET = PIPE.parent / "assets" / "closet"
PLAIN = "plain"
VIEWS = (("front", "medium", 0.72), ("back", "back", 0.72), ("close", "waist", 1.0))
CLOTHED = 50              # triangles: a base's "Onepiece" is an empty leftover of 2
SKINS = ("_Body_00_SKIN", "_Face_00_SKIN")
sew = True                # the web server turns this off: it only looks, the jobs film (and sew)
SEWING = 600              # s: longer than this and Blender hangs


# ---- what a model wears
def _materials(vrm):
    """{material: triangles} from the .vrm's own table (no Blender)."""
    with open(vrm, "rb") as f:
        if f.read(4) != b"glTF":
            raise ValueError(f"{Path(vrm).name} is not a .vrm file")
        f.read(8)
        length, _ = struct.unpack("<II", f.read(8))
        g = json.loads(f.read(length))
    out = {}
    for mesh in g.get("meshes", []):
        for p in mesh["primitives"]:
            name = g["materials"][p["material"]]["name"] if "material" in p else ""
            count = g["accessors"][p["indices"] if "indices" in p else p["attributes"]["POSITION"]]["count"]
            out[name] = out.get(name, 0) + count // 3
    return out


_seen = {}


def _once(what, path, look):
    st = Path(path).stat()
    key = (what, str(path), st.st_mtime_ns, st.st_size)
    if key not in _seen:
        _seen[key] = look(Path(path))
    return _seen[key]


def _wears(names):
    """Something over the body: shoes, a tie, ears or glasses alone aren't clothes."""
    return any(re.search(r"_(Tops|Bottoms|Onepiece)\w*_CLOTH", n) for n in names)


def bare(vrm):
    """True for a .vrm of a base model: a VRoid body without clothes."""
    def look(f):
        m = _materials(f)
        return all(any(k in n for n in m) for k in SKINS) and not _wears(n for n, t in m.items() if t > CLOTHED)
    return Path(vrm).is_file() and _once("vrm", vrm, look)


def _drawn_bare(blend):
    """True when this .blend would be drawn without clothes, False when it has some, None = can't tell. The .blend itself is asked, because that's what is filmed: its .vrm may
    be gone or already be a newer one (an upload that is still running). A one-piece dress is told from a base's empty
    leftover by the .vrm; without it nobody can tell, and then it counts as bare. Without a body and a face skin of
    their own (an export with merged materials, another maker's names) nobody can tell what's worn."""
    def look(f):
        raw = f.read_bytes()
        if raw[:4] == b"\x28\xb5\x2f\xfd":
            raw = zstd.decompress(raw)
        names = {n.decode() for n in re.findall(rb"MA(N00_\w+?_(?:CLOTH|SKIN))", raw)}
        if _wears(n for n in names if "_Onepiece_" not in n):
            return False
        if not all(any(k in n for n in names) for k in SKINS):
            return None
        return "?" if _wears(names) else True
    said = _once("blend", blend, look)
    if said == "?":
        vrm = Path(blend).with_suffix(".vrm")
        if not vrm.is_file() or vrm.stat().st_mtime > Path(blend).stat().st_mtime:        # not the one this .blend was made from
            return True
        return not any("_Onepiece_" in n and t > CLOTHED for n, t in _once("materials", vrm, _materials).items())
    return said


def base_of(profile):
    """(is it a base? None = can't tell, the .vrm to sew on or None). Sewing needs the .vrm that this .blend was made from."""
    model = str(profile.get("model") or "")
    if not model or model == "placeholder":
        return False, None
    blend = Path(model) if Path(model).is_absolute() else PIPE.parent / model
    if not blend.is_file():
        return False, None
    base = known = _drawn_bare(blend)
    if known is None and isinstance(profile.get("clothes"), bool):              # the user was asked at import
        base = not profile["clothes"]
    if not base:
        return base, None
    vrm = blend.with_suffix(".vrm")
    return True, vrm if vrm.is_file() and (known is None or bare(vrm)) else None


def is_base(cid):
    """True = a base model, False = it has clothes, None = can't tell and the user hasn't said."""
    return base_of(S.load_character(cid))[0]


# ---- the outfits
def _hidden():
    return set(S.read_json(CLOSET / ".hidden.json", []) or [])


def _catalogue():
    return S.read_json(CLOSET / "patterns" / "catalogue.json", {})


def outfits():
    """Every outfit that can be worn, as closet-format says, + "tried": the characters it has pictures on."""
    gone = _hidden()
    return [_outfit(oid, base) for oid, base in _catalogue().items() if oid not in gone]


def _outfit(oid, base):
    mine = S.read_json(CLOSET / oid / "outfit.json", {}) or {}
    tried = sorted(p.parent.name for p in (CLOSET / oid).glob("*/front.png"))
    return {"words": [], "colours": [], "slot": "outfit", "pattern": oid, "version": 1, **base, **mine, "id": oid, "tried": tried}


def get(oid):
    """One outfit, without reading the folders of all the others (pages ask for it again and again)."""
    base = _catalogue().get(oid)
    return None if base is None or oid in _hidden() else _outfit(oid, base)


def _own(cid):
    """The outfit made to be this character's default (catalogue: "default_for")."""
    gone = _hidden()
    return next((oid for oid, base in _catalogue().items() if base.get("default_for") == cid and oid not in gone), None)


def default_for(cid):
    """What this character wears when nothing else is chosen."""
    for oid in (S.load_character(cid).get("outfit"), _own(cid)):
        if oid and get(oid):
            return oid
    return PLAIN


def delete(oid):
    """Takes an outfit out of the closet: its folder goes to .trash, never gone at once. Not while somebody wears it by default."""
    o = get(oid)
    if not o:
        raise ValueError("there is no such outfit")
    if oid == PLAIN:
        raise ValueError("the plain outfit stays: it's what they wear when another one fails")
    wears = [S.load_character(c)["name"] for c in S.character_ids() if default_for(c) == oid]
    if wears:
        raise ValueError(f"{' and '.join(wears)} wear{'s' if len(wears) == 1 else ''} it by default: choose another default first")
    (CLOSET / oid).mkdir(parents=True, exist_ok=True)
    (CLOSET / ".trash").mkdir(exist_ok=True)
    (CLOSET / oid).replace(CLOSET / ".trash" / f"{oid}-{datetime.now():%Y%m%d-%H%M%S}")
    S.write_json(CLOSET / ".hidden.json", sorted(_hidden() | {oid}))


def _thrown(oid):
    """This outfit's folders in the trash, the newest last."""
    return sorted(p for p in (CLOSET / ".trash").glob(f"{oid}-*") if re.fullmatch(re.escape(oid) + r"-\d{8}-\d{6}", p.name))


def trash():
    """What was deleted and can come back: [{"id", "name", "group", "when"}] (when = "20261231-184500")."""
    cat = _catalogue()
    out = []
    for oid in sorted(_hidden() & set(cat)):
        was = _thrown(oid)
        mine = S.read_json(was[-1] / "outfit.json", {}) if was else {}
        out.append({"id": oid, "name": mine.get("name") or cat[oid]["name"], "group": cat[oid]["group"], "when": was[-1].name[-15:] if was else ""})
    return out


def restore(oid):
    """Takes a deleted outfit back into the closet, with its pictures and changes."""
    if oid not in {o["id"] for o in trash()}:
        raise ValueError("that outfit isn't in the trash")
    was = _thrown(oid)
    if was and not (CLOSET / oid).exists():
        was[-1].replace(CLOSET / oid)
    S.write_json(CLOSET / ".hidden.json", sorted(_hidden() - {oid}))


# ---- sewing
def _blender():
    import run_episode as R
    return R.tool("blender", "BLENDER", R.BLENDER_DEFAULT)


def _run(what, *args):
    for _ in range(2):                                    # a crash of Blender itself (not 1, our own errors) gets a second try
        r = awake.run([_blender(), "-b", "--factory-startup", *map(str, args)], SEWING, text=True, encoding="utf-8", errors="replace",
                      stdin=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if r.returncode in (0, 1):
            break
    if r.returncode:
        lines = [x for x in (r.stdout + r.stderr).splitlines() if "Error" in x or "can't" in x]
        raise RuntimeError(f"{what} failed: {(lines or [f'Blender stopped ({r.returncode})'])[-1].strip()[:200]}")
    return r.stdout


def _running(pid):
    r = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/FO", "CSV", "/NH"], capture_output=True, text=True, timeout=20,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    return "python" in r.stdout.lower()


@contextlib.contextmanager
def _alone(name):
    """One job sews this at a time; the others wait and then find it done. The lock holds its job's process number: a stopped
    job's lock is taken over, a paused one's never."""
    lock = CLOSET / "fitted" / f".{name}.lock"
    lock.parent.mkdir(parents=True, exist_ok=True)
    while True:
        try:
            with open(lock, "x", encoding="ascii") as f:
                f.write(str(os.getpid()))
            break
        except (FileExistsError, PermissionError):
            with contextlib.suppress(OSError):
                owner = lock.read_text(encoding="ascii")
                if not owner.isdigit():                          # being written right now, or by a job that died in that moment
                    if time.time() - lock.stat().st_mtime > 30:
                        lock.unlink()
                elif int(owner) != os.getpid() and not _running(int(owner)) and lock.read_text(encoding="ascii") == owner:
                    lock.unlink()
            time.sleep(1)
    try:
        yield
    finally:
        for _ in range(100):               # Windows can't delete it while a waiting job reads it: left behind, everybody waited for good
            try:
                if lock.read_text(encoding="ascii") == str(os.getpid()):
                    lock.unlink()
                break
            except FileNotFoundError:
                break
            except OSError:
                time.sleep(0.05)
        else:
            print(f"[closet] {lock.name} could not be removed", flush=True)


def _digest(path):
    return hashlib.sha1(Path(path).read_bytes()).hexdigest()[:10]


def fitted(vrm, outfit, again=False, log=print):
    """The dressed model (.blend, its .vrm beside it) of this base in this outfit; sewn now when it isn't there yet."""
    body = _digest(vrm)
    home = CLOSET / "fitted" / body
    out = home / f"{outfit['id']}-v{outfit['version']}.blend"
    if out.exists() and out.with_suffix(".vrm").exists() and not again:
        return out
    if not re.fullmatch(r"[a-z][a-z0-9_]*", str(outfit["pattern"])):
        raise RuntimeError(f"'{outfit['pattern']}' is not a sewing pattern")
    with _alone(f"{body}-{outfit['id']}"):
        if out.exists() and out.with_suffix(".vrm").exists() and not again:
            return out
        home.mkdir(parents=True, exist_ok=True)
        log(f"  sewing {outfit['name']} (once, up to a minute)")
        raw = home / "base.blend"
        with _alone(f"{body}-base"):
            if not raw.exists():
                tmp = home / f"base.{os.getpid()}.part.blend"
                _run("Opening the base model", "--python-exit-code", "1", "-P", PIPE / "skit_import.py", "--", vrm, tmp)
                tmp.replace(raw)
        new = home / f"{outfit['id']}.{os.getpid()}.part.vrm"
        new.unlink(missing_ok=True)
        try:
            said = _run("Sewing", raw, "--python-exit-code", "1", "-P", PIPE / "closet_sew.py", "--", CLOSET / "patterns",
                        outfit["pattern"], new)
            if not new.exists() or "SEWN" not in said or bare(new):
                raise RuntimeError("Sewing failed: the outfit came out empty")
            _run("Preparing the dressed model", "--python-exit-code", "1", "--python", PIPE / "prepare_character.py", "--", new, "--decimate", "1", "--out",
                 new.with_suffix(".blend"))
            new.replace(out.with_suffix(".vrm"))
            new.with_suffix(".blend").replace(out)                # last: a .blend means that all of it is there
        finally:
            for f in home.glob(f"{outfit['id']}.{os.getpid()}.part*"):
                f.unlink(missing_ok=True)
    return out


_failed = {}              # {(base, outfit, version): when}: not tried again by this job for a while


def dress(prof, ep=None, log=print):
    """Gives the profile a dressed model when its own is a base (prof["outfit"] = what it wears now). Everything that films a
    character comes through here (run_episode.resolve_character). prof["dressed"] = it wears what was asked for: only that is
    written into the episode, never a stand-in outfit for one that failed today."""
    base, vrm = base_of(prof)
    if base is None:
        log(f"  (nobody can tell if the model of {prof['name']} wears clothes, so a stand-in plays: answer it on the Characters page)")
        prof["model"] = "placeholder"
    if not base:
        return prof
    cid = prof.get("id") or ""
    order = [o for o in (((ep or {}).get("outfits") or {}).get(cid), prof.get("outfit"), _own(cid), PLAIN) if o]
    first = order[0]
    if not sew:
        prof["outfit"] = first
        return prof
    if not _catalogue():
        log("  (the closet is empty: the folder assets/closet/patterns is missing on this PC)")
    elif not vrm:
        log(f"  ({prof['name']}: the .vrm of this base model isn't beside it, so nothing can be sewn. Import the character again)")
    for oid in dict.fromkeys(order) if vrm else ():
        outfit = get(oid)
        if not outfit:
            log(f"  ({prof['name']}: there is no outfit '{oid}' in the closet)")
            continue
        key = (str(vrm), oid, outfit["version"])
        if time.time() - _failed.get(key, 0) < 600:
            continue
        try:
            prof["model"] = str(fitted(vrm, outfit, log=log))
        except (Exception, SystemExit) as e:
            _failed[key] = time.time()
            log(f"  ({prof['name']}: {outfit['name']} doesn't work: {e})")
            continue
        prof["outfit"] = oid
        if oid == first:
            prof["dressed"] = True
        else:
            log(f"  ({prof['name']} wears {outfit['name']} instead)")
        return prof
    log(f"  ({prof['name']} has no clothes that work: the placeholder plays instead, a base model is never shown)")
    prof["model"] = "placeholder"
    return prof


# ---- the page's "Fit it"
def pictures(oid, cid, blend, log=print):
    """front, back, close: a still of the dressed character in the park."""
    import character_preview as C
    out = CLOSET / oid / cid
    out.mkdir(parents=True, exist_ok=True)
    for name, camera, zoom in VIEWS:
        C.preview(cid, _blender(), out=out / f"{name}.png", model=str(blend), camera=camera, zoom=zoom, scale=2)


def fit(oid, cid, log=print):
    from run_episode import report
    outfit = get(oid)
    if not outfit:
        raise RuntimeError(f"There is no outfit called '{oid}'")
    if cid not in S.character_ids():
        raise RuntimeError(f"There is no character called '{cid}'")
    prof = S.load_character(cid)
    base, vrm = base_of(prof)
    if base is None:
        raise RuntimeError(f"Nobody can tell if the model of {prof['name']} wears clothes: answer that on the Characters page first")
    if not base:
        raise RuntimeError(f"{prof['name']} has clothes in the model already: only a base model can be dressed")
    if not vrm:
        raise RuntimeError(f"The .vrm of {prof['name']} isn't beside the model: import the character again")
    report(0.05, f"Sewing {outfit['name']}")
    blend = fitted(vrm, outfit, again=True, log=log)
    report(0.6, "Taking pictures")
    pictures(oid, cid, blend, log)
    report(1.0, "Done")


def main(args):
    if args[:1] == ["list"]:
        for o in outfits():
            print(f"{o['id']:<20} {o['group']:<6} {o['name']}  [{' '.join(o['words'])}]  {' '.join(o['tried'])}")
    elif args[:1] == ["fit"] and len(args) == 3:
        try:
            fit(*args[1:])
        except (Exception, SystemExit) as e:
            sys.exit(str(e))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
