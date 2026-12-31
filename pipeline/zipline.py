"""
Zipline (https://zipline.diced.sh/, the user's own file host): upload a finished video and get a link - for Discord,
where Postiz can't attach the video itself, and for the Videos page's 🔗 Link button.

    python pipeline/zipline.py check                 # is the address + token right? (prints the user name)
    python pipeline/zipline.py upload <file.mp4>     # prints ZIPLINE_URL=<link>

Settings (config/settings.json -> "zipline"): url (e.g. https://files.example.com), token (Zipline: your avatar top right ->
Copy token; a secret, never sent to the browser), expires ("" = never, else e.g. "30d"), folder (a folder id, optional).
API (v4): POST <url>/api/upload, header "authorization: <token>" (no Bearer), multipart "file" -> {"files": [{"url"}]}.
Files over CHUNK_OVER go up in pieces (POST /api/upload/partial). The links of uploaded files are remembered in
output/zipline.json (by file name, size and time), so the same video is never uploaded twice.
"""
import json
import mimetypes
import sys
import urllib.error
import urllib.request
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import settings as S  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
LINKS = ROOT / "output" / "zipline.json"
CHUNK_OVER = 90 * 1024 * 1024        # Cloudflare and most proxies stop single requests near 100 MB
CHUNK = 20 * 1024 * 1024
SMALL_CHUNK = 4 * 1024 * 1024      # the retry after a cut-off upload


class ZiplineError(RuntimeError):
    pass


def cfg():
    return S.load_settings().get("zipline") or {}


def configured(c=None):
    c = c or cfg()
    return bool(str(c.get("url") or "").strip() and str(c.get("token") or "").strip())


def base(c):
    u = str(c.get("url") or "").strip().rstrip("/")
    if not u:
        raise ZiplineError("Set your Zipline address in Settings -> Posting -> 🔗 Zipline first")
    if not u.startswith(("http://", "https://")):
        u = "https://" + u
    return u


def _req(c, method, path, data=None, headers=None, timeout=60):
    token = str(c.get("token") or "").strip()
    if not token:
        raise ZiplineError("Add your Zipline token in Settings (Zipline: your avatar, top right -> Copy token)")
    h = {"authorization": token, "Accept": "application/json", "User-Agent": "LowPolyStudio/1.0"}
    h.update(headers or {})
    req = urllib.request.Request(base(c) + path, data=data, headers=h, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        msg = exc.read().decode("utf-8", "replace")[:200].replace(token, "***")
        hint = {401: " - the token was refused: copy it again in Zipline (your avatar, top right -> Copy token), paste it in Settings -> Posting -> 🔗 Zipline and Save", 403: " - not allowed", 413: " - the file is too big for the server",
                429: " - too many uploads, try again later"}.get(exc.code, "")
        raise ZiplineError(f"Zipline said {exc.code}{hint}: {msg}") from None
    except urllib.error.URLError as exc:
        if data is not None and _cut_off(exc.reason):
            raise CutOff(str(exc.reason)) from None
        raise ZiplineError(f"Can't reach Zipline at {base(c)} ({exc.reason})") from None
    except OSError as exc:                                  # a reset while sending isn't always wrapped in URLError
        if data is not None and _cut_off(exc):
            raise CutOff(str(exc)) from None
        raise ZiplineError(f"Can't reach Zipline at {base(c)} ({exc})") from None


class CutOff(ZiplineError):
    """Zipline answered (an error) and closed the connection while the file was still being sent - Windows then only
    says "connection aborted" (10053) / "reset" (10054); the real answer can't be read."""


def _cut_off(reason):
    return isinstance(reason, (ConnectionAbortedError, ConnectionResetError, BrokenPipeError)) or \
        getattr(reason, "winerror", None) in (10053, 10054) or getattr(reason, "errno", None) in (10053, 10054, 32, 104)


def check(c=None):
    """-> the user name the token belongs to."""
    c = c or cfg()
    txt = _req(c, "GET", "/api/user", timeout=15)
    try:
        d = json.loads(txt)
    except ValueError:
        raise ZiplineError("That address doesn't answer like Zipline") from None
    u = d.get("user") if isinstance(d.get("user"), dict) else d
    return str(u.get("username") or u.get("name") or "you")


def folders(c):
    """Your Zipline folders -> [{"id", "name"}] (GET /api/user/folders)."""
    try:
        d = json.loads(_req(c, "GET", "/api/user/folders", timeout=15))
    except ValueError:
        return []
    rows = d if isinstance(d, list) else (d or {}).get("folders") or []
    return [{"id": str(f.get("id")), "name": str(f.get("name") or "")} for f in rows if isinstance(f, dict) and f.get("id")]


_FOLDER = {}


def folder_id(c):
    """Settings' folder: an id, or a folder's NAME (what people type) -> its id. None = no folder.
    An unknown one is an error that lists the folders you have."""
    want = str(c.get("folder") or "").strip()
    if not want:
        return None
    if want in _FOLDER:
        return _FOLDER[want]
    have = folders(c)
    hit = next((f["id"] for f in have if f["id"] == want), None) or \
        next((f["id"] for f in have if f["name"].strip().lower() == want.lower()), None)
    if not hit:
        names = ", ".join(f'"{f["name"]}"' for f in have) or "none yet"
        raise ZiplineError(f'There\'s no Zipline folder "{want}" (your folders: {names}). Fix "Zipline folder" in '
                           "Settings -> Posting -> 🔗 Zipline, or leave it empty")
    _FOLDER[want] = hit
    return hit


def _options(c):
    h = {}
    if str(c.get("expires") or "").strip():
        h["x-zipline-deletes-at"] = str(c["expires"]).strip()
    fid = folder_id(c)
    if fid:
        h["x-zipline-folder"] = fid
    if str(c.get("format") or "").strip():
        h["x-zipline-format"] = str(c["format"]).strip()
    return h


def link_from(txt):
    """Zipline's answer -> the file's link: {"files": [{"url"}]} (v4), {"files": ["url"]} (v3) or a plain URL."""
    txt = (txt or "").strip()
    try:
        d = json.loads(txt)
    except ValueError:
        return txt.splitlines()[0].strip() if txt.startswith("http") else None
    if isinstance(d, str):
        return d
    files = (d or {}).get("files") or []
    if files:
        f = files[0]
        return f if isinstance(f, str) else f.get("url")
    return None


def _multipart(name, mime, body):
    boundary = "----lowpoly" + uuid.uuid4().hex
    data = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{name}\"\r\n"
            f"Content-Type: {mime}\r\n\r\n").encode() + body + f"\r\n--{boundary}--\r\n".encode()
    return data, f"multipart/form-data; boundary={boundary}"


def _remembered(path):
    try:
        links = json.loads(LINKS.read_text(encoding="utf-8"))
    except Exception:
        return {}, None
    st = path.stat()
    e = links.get(path.name) or {}
    return links, (e.get("url") if e.get("size") == st.st_size and e.get("mtime") == int(st.st_mtime) else None)


_CUT_MSG = ("Zipline at {base} took the token but closed the connection during the upload (it turned the file down "
            "before it was all sent). Usual reasons: the file is bigger than its max file size, video files aren't "
            "allowed for your user, or your quota is full - try uploading the mp4 on the Zipline page to see its message")


PROBE = 32 * 1024        # small enough that Zipline's answer arrives before it can drop the connection


def why_cut(c, path, mime, log=print):
    """After a cut-off upload: send the first PROBE bytes of the same file with the same options, so Zipline's own
    error message comes back (a refusal of a big body only shows up as "connection aborted"). A probe that IS
    accepted is deleted again at once -> the reason in words."""
    with path.open("rb") as fh:
        head = fh.read(PROBE)
    data, ctype = _multipart(path.name, mime, head)
    try:
        txt = _req(c, "POST", "/api/upload", data, {**_options(c), "Content-Type": ctype}, timeout=60)
    except CutOff:
        return _CUT_MSG.format(base=base(c)) + " (even a 32 KB piece was cut off)"
    except ZiplineError as exc:
        return f"Zipline turned the video down: {exc}"
    try:
        f = (json.loads(txt).get("files") or [{}])[0]
        fid = f.get("id") if isinstance(f, dict) else None
    except (ValueError, AttributeError):
        fid = None
    if fid:
        try:
            _req(c, "DELETE", f"/api/user/files/{fid}", timeout=30)
        except ZiplineError as exc:
            log(f"[zipline] couldn't remove the 32 KB test piece ({exc}) - delete it on the Zipline page")
    return (f"Zipline at {base(c)} accepts a small piece of this video but drops the whole one, so it's the SIZE "
            f"({path.stat().st_size / 1e6:.0f} MB): your user's max file size or storage quota in Zipline, or a proxy in "
            "front of it (nginx client_max_body_size / Cloudflare) with a lower limit")


def _whole(c, path, mime):
    data, ctype = _multipart(path.name, mime, path.read_bytes())
    return link_from(_req(c, "POST", "/api/upload", data, {**_options(c), "Content-Type": ctype}, timeout=600))


def _pieces(c, path, mime, size, chunk_size=CHUNK):
    """POST /api/upload/partial, CHUNK at a time (what Zipline's own page does for big files)."""
    url, token, start = None, None, 0
    with path.open("rb") as fh:
        while start < size:
            chunk = fh.read(chunk_size)
            end = start + len(chunk) - 1
            data, ctype = _multipart(path.name, mime, chunk)
            h = {**_options(c), "Content-Type": ctype, "Content-Range": f"bytes {start}-{end}/{size}",
                 "x-zipline-p-content-length": str(size), "x-zipline-p-content-type": mime,
                 "x-zipline-p-filename": path.name, "x-zipline-p-lastchunk": "true" if end + 1 >= size else "false"}
            if token:
                h["x-zipline-p-token"] = token
            txt = _req(c, "POST", "/api/upload/partial", data, h, timeout=600)
            try:
                token = json.loads(txt).get("partialToken") or token
            except (ValueError, AttributeError):
                pass
            url = link_from(txt) or url
            start = end + 1
    return url


def upload(path, c=None, log=print, fresh=False):
    """The video's Zipline link (uploaded now, or the one from before when the file hasn't changed)."""
    c = c or cfg()
    path = Path(path)
    links, old = _remembered(path)
    if old and not fresh:
        log(f"[zipline] already uploaded: {old}")
        return old
    mime = mimetypes.guess_type(path.name)[0] or "video/mp4"
    size = path.stat().st_size
    # Zipline refuses a wrong token as soon as the upload starts and drops the connection - all Windows says then is
    # "connection aborted". A small request first gives the real reason ("the token was refused").
    who = check(c)
    log(f"[zipline] uploading {path.name} ({size / 1e6:.1f} MB) to {base(c)} as {who}")
    try:
        url = _whole(c, path, mime) if size <= CHUNK_OVER else _pieces(c, path, mime, size)
    except CutOff:
        log("[zipline] the server closed the connection - trying again in small pieces")
        try:
            url = _pieces(c, path, mime, size, SMALL_CHUNK)       # gets past a proxy with a low body limit
        except CutOff:
            raise ZiplineError(why_cut(c, path, mime, log)) from None
        except ZiplineError as exc:
            raise ZiplineError(f"Zipline turned the video down: {exc}") from None
    if not url:
        raise ZiplineError("Zipline didn't send a link back")
    st = path.stat()
    links[path.name] = {"url": url, "size": st.st_size, "mtime": int(st.st_mtime)}
    try:
        S.write_json(LINKS, links)
    except Exception:
        pass
    log(f"[zipline] {url}")
    return url


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    try:
        if sys.argv[1] == "check":
            print(f"Connected as {check()}")
        elif sys.argv[1] == "upload" and len(sys.argv) > 2:
            print("ZIPLINE_URL=" + upload(sys.argv[2], fresh="--fresh" in sys.argv))
        else:
            sys.exit(__doc__)
    except ZiplineError as exc:
        sys.exit(f"[zipline] {exc}")


if __name__ == "__main__":
    main()
