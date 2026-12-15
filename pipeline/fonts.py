"""List installed font family names (Windows font folders) by reading each font's 'name' table."""
import os
import struct
from pathlib import Path

FONT_DIRS = [Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts",
             Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "Windows" / "Fonts"]


def _family(path):
    with open(path, "rb") as f:
        data = f.read(1 << 20)          # name table is near the start in practice; cap the read
    off = 0
    if data[:4] == b"ttcf":            # collection: use the first font
        off = struct.unpack(">I", data[12:16])[0]
    num = struct.unpack(">H", data[off + 4:off + 6])[0]
    for i in range(num):
        rec = off + 12 + i * 16
        tag, _, toff, length = struct.unpack(">4sIII", data[rec:rec + 16])
        if tag != b"name":
            continue
        if toff + length > len(data):
            with open(path, "rb") as f:
                f.seek(toff)
                table = f.read(length)
        else:
            table = data[toff:toff + length]
        count, sto = struct.unpack(">HH", table[2:6])
        best = {}
        for j in range(count):
            pid, eid, lid, nid, ln, no = struct.unpack(">HHHHHH", table[6 + j * 12:18 + j * 12])
            if nid not in (1, 16):
                continue
            raw = table[sto + no:sto + no + ln]
            if pid == 3:
                if lid not in (0x409, 0):
                    continue
                name = raw.decode("utf-16-be", "ignore")
            elif pid == 1:
                name = raw.decode("latin-1", "ignore")
            else:
                continue
            best.setdefault(nid, name)
        return best.get(1) or best.get(16)     # legacy family = what Windows/libass match on
    return None


_CACHE = None


def list_fonts():
    global _CACHE
    if _CACHE is None:
        names = set()
        for d in FONT_DIRS:
            if not d.is_dir():
                continue
            for p in d.iterdir():
                if p.suffix.lower() in (".ttf", ".otf", ".ttc"):
                    try:
                        n = _family(p)
                    except Exception:
                        n = None
                    if n and not n.startswith((".", "@")):
                        names.add(n.strip())
        _CACHE = sorted(names, key=str.lower)
    return _CACHE


FALLBACK_EM = 0.68        # width of an average letter, as a share of the font size
_METRICS = {}


def _font_file(family):
    for d in FONT_DIRS:
        if not d.is_dir():
            continue
        for p in sorted(d.iterdir()):
            if p.suffix.lower() in (".ttf", ".otf", ".ttc"):
                try:
                    if (_family(p) or "").strip().lower() == family.lower():
                        return p
                except Exception:
                    pass
    return None


def _load_metrics(path):
    """(advance of each character, average advance, windows height) in font units, from the font's tables."""
    data = Path(path).read_bytes()
    off = struct.unpack(">I", data[12:16])[0] if data[:4] == b"ttcf" else 0
    tabs = {}
    for i in range(struct.unpack(">H", data[off + 4:off + 6])[0]):
        tag, _, toff, length = struct.unpack(">4sIII", data[off + 12 + i * 16:off + 28 + i * 16])
        tabs[tag] = toff
    n_hm = struct.unpack(">H", data[tabs[b"hhea"] + 34:tabs[b"hhea"] + 36])[0]
    hm = tabs[b"hmtx"]
    adv = [struct.unpack(">H", data[hm + 4 * g:hm + 4 * g + 2])[0] for g in range(n_hm)]
    cm = tabs[b"cmap"]
    sub = None
    for i in range(struct.unpack(">H", data[cm + 2:cm + 4])[0]):
        pid, eid, o = struct.unpack(">HHI", data[cm + 4 + i * 8:cm + 12 + i * 8])
        if pid in (0, 3) and struct.unpack(">H", data[cm + o:cm + o + 2])[0] == 4:
            sub = cm + o
            break
    if sub is None:
        raise ValueError("no format 4 cmap")
    segs = struct.unpack(">H", data[sub + 6:sub + 8])[0] // 2
    ends = struct.unpack(f">{segs}H", data[sub + 14:sub + 14 + 2 * segs])
    base = sub + 16 + 2 * segs
    starts = struct.unpack(f">{segs}H", data[base:base + 2 * segs])
    deltas = struct.unpack(f">{segs}h", data[base + 2 * segs:base + 4 * segs])
    ranges_at = base + 4 * segs
    ranges = struct.unpack(f">{segs}H", data[ranges_at:ranges_at + 2 * segs])
    chars = {}
    for s in range(segs):
        for c in range(starts[s], min(ends[s], 0xFFFE) + 1):
            if ranges[s] == 0:
                g = (c + deltas[s]) & 0xFFFF
            else:
                at = ranges_at + 2 * s + ranges[s] + 2 * (c - starts[s])
                g = struct.unpack(">H", data[at:at + 2])[0] if at + 2 <= len(data) else 0
                g = (g + deltas[s]) & 0xFFFF if g else 0
            if g:
                chars[chr(c)] = adv[min(g, n_hm - 1)]
    os2 = tabs[b"OS/2"]
    height = sum(struct.unpack(">HH", data[os2 + 74:os2 + 78]))
    return chars, sum(chars.values()) / max(1, len(chars)), height


def text_width(text, family, size):
    """Width in the ASS file's pixels of `text` at ASS font size `size` (libass sizes a font by its Windows
    ascent + descent); 0.68 x size a letter when the font or its tables aren't found."""
    if family not in _METRICS:
        try:
            _METRICS[family] = _load_metrics(_font_file(family))
        except Exception:
            _METRICS[family] = None
    m = _METRICS[family]
    if not m or not m[2]:
        return FALLBACK_EM * size * len(text)
    chars, avg, height = m
    known = [chars[c] for c in text if c in chars]
    fill = sum(known) / len(known) if known else avg
    return size * sum(chars.get(c, fill) for c in text) / height


if __name__ == "__main__":
    fs = list_fonts()
    print(len(fs), "fonts:", ", ".join(fs[:40]))
