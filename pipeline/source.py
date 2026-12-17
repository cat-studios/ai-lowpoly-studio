"""
What a factual script is written from: a link or a text you paste -> {"url", "title", "text"} ("url" is "" for your own
text). The text has one paragraph per line, like Wikipedia's own extracts (llm_writer._article_text).

A page is data from a stranger: only its words are kept, with limits on time and size, and only public addresses are
asked - a link must never reach the router, the studio itself or another PC at home. Only a generic User-Agent is sent.
"""
import http.client
import ipaddress
import re
import socket
import string
import threading
import time
import urllib.parse
from html.parser import HTMLParser

MAX_TEXT = 20000           # characters kept, cut on a paragraph
MIN_TEXT = 200             # characters in real paragraphs; less = a menu, a video or a login, not an article
MAX_BYTES = 2_000_000
MAX_REDIRECTS = 5
TIMEOUT = 20               # seconds for the whole read, redirects included
UA = {"User-Agent": "LowPolyStudio/1.0"}


class Unreadable(ValueError):
    """Its message is shown to the user as it is."""


def read(given):
    """{"url", "title", "text"} of a link (the whole message is one address) or of pasted text. Raises Unreadable."""
    given = str(given or "").strip()
    if not re.fullmatch(r"[a-z][a-z0-9+.-]*://\S+", given, re.I):
        if len(given.split()) < 2:                    # nothing, or "www.page.com": never taken for a text about it
            raise Unreadable("That isn't a whole link: copy it with https:// in front, or paste the text.")
        return {"url": "", "title": "", "text": _tidy(given)}
    got, socks, deadline = [], [], time.monotonic() + TIMEOUT

    def work():
        try:
            got.append(_page(given, socks, deadline))
        except Unreadable as exc:
            got.append(exc)
        except Exception:
            got.append(Unreadable("That page couldn't be opened. Paste the text instead."))
    # in a thread: a socket's own timeout starts again with every byte, and a name lookup has none
    t = threading.Thread(target=work, daemon=True)
    t.start()
    t.join(TIMEOUT)
    if not got:
        for s in socks:                               # wakes the thread up, so it ends too
            try:
                s.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
        raise Unreadable("That page takes too long to answer. Paste the text instead.")
    if isinstance(got[0], Unreadable):
        raise got[0]
    return got[0]


def name(src):
    """What "Source:" may say: only what was really read."""
    if not src.get("url"):
        return "your text"
    host = (urllib.parse.urlsplit(src["url"]).hostname or "").removeprefix("www.")
    return f"{src['title']} ({host})" if src.get("title") else host


def _tidy(text):
    """One paragraph per line. Square brackets are directions in a script, so a source never brings any."""
    paras = (" ".join(p.split()) for p in text.replace("[", "(").replace("]", ")").splitlines())
    text = "\n".join(p for p in paras if p)
    if len(text) <= MAX_TEXT:
        return text
    cut = text.rfind("\n", 0, MAX_TEXT + 1)
    if cut < MAX_TEXT // 2:                           # one endless paragraph: cut that one between words
        cut = text.rfind(" ", 0, MAX_TEXT + 1)
    return text[:cut if cut > 0 else MAX_TEXT]


def _public(peer):
    ip = ipaddress.ip_address(peer.split("%")[0])
    ip = getattr(ip, "ipv4_mapped", None) or ip
    return ip.is_global and not ip.is_multicast and not ip.is_reserved


class _Http(http.client.HTTPConnection):
    """Looks at who really answered before a byte is sent: a name can lead anywhere, and change between two lookups."""
    def connect(self):
        super().connect()
        if not _public(self.sock.getpeername()[0]):
            self.close()
            raise Unreadable("That link leads to a private address, not a public page. Paste the text instead.")


class _Https(http.client.HTTPSConnection, _Http):
    """In this order HTTPSConnection.connect() calls _Http.connect() first, then starts TLS (which sends the name)."""


def _split(url):
    """The address in parts, or Unreadable when it's one the studio never opens."""
    try:
        parts = urllib.parse.urlsplit(url)
        ok = parts.scheme in ("http", "https") and parts.hostname and "@" not in parts.netloc \
            and parts.port in (None, 80, 443)
    except ValueError:
        ok = False
    if not ok:
        raise Unreadable("Only normal web links (http or https) can be read. Paste the text instead.")
    return parts


def _page(url, socks, deadline):
    """The page behind a link. Every connection goes into `socks`, so read() can end it when the time is up."""
    for _ in range(MAX_REDIRECTS + 1):
        parts = _split(url)
        if parts.hostname == "en.wikipedia.org" and parts.path.startswith("/wiki/"):
            import llm_writer                         # here: llm_writer imports this module
            url, text = llm_writer._article_text(urllib.parse.unquote(parts.path[6:]).replace("_", " "))
            title = urllib.parse.unquote((url or "").rpartition("/wiki/")[2]).replace("_", " ")
            return _result(url, title, text)
        secure = parts.scheme == "https"
        conn = (_Https if secure else _Http)(parts.hostname, parts.port or (443 if secure else 80), timeout=TIMEOUT)
        conn.connect()
        socks.append(conn.sock)
        if time.monotonic() > deadline:
            conn.close()
            raise TimeoutError
        conn.request("GET", urllib.parse.quote((parts.path or "/") + (f"?{parts.query}" if parts.query else ""),
                                               safe=string.punctuation), headers=UA)
        r = conn.getresponse()
        to = r.headers.get("Location")
        if r.status in (301, 302, 303, 307, 308) and to:
            conn.close()
            url = urllib.parse.urljoin(url, to.encode("latin-1").decode("utf-8", "replace"))
            continue
        with r:
            if r.status != 200:
                raise Unreadable("That page is gone or doesn't let the studio in. Paste the text instead.")
            kind = r.headers.get_content_type() if r.headers.get("Content-Type") else ""
            if kind not in ("text/html", "text/plain") or r.headers.get("Content-Encoding", "identity") != "identity":
                raise Unreadable("That link isn't a page with text. Paste the text instead.")
            data = r.read(MAX_BYTES + 1)
        conn.close()
        if len(data) > MAX_BYTES:
            raise Unreadable("That page is too big to read. Paste the text instead.")
        text = _decode(data, r.headers.get_content_charset(), kind)
        if kind == "text/plain":
            return _result(url, "", text)
        p = _Reader()
        p.feed(text)
        p.close()
        return _result(url, p.title, "\n".join(p.article()))
    raise Unreadable("That link only leads on to other links. Paste the text instead.")


def _enough(paras):
    """Short lines don't count: a page that needs JavaScript still has its menu."""
    return sum(len(p) for p in paras if len(p) > 40) >= MIN_TEXT


def _result(url, title, text):
    text = _tidy(text)
    if not _enough(text.split("\n")):
        raise Unreadable("There is hardly any text on that page. Paste the text instead.")
    return {"url": url, "title": _tidy(title).replace("\n", " ")[:200], "text": text}


def _decode(data, charset, kind):
    if not charset and kind == "text/html":
        m = re.search(rb"<meta[^>]+charset\s*=\s*[\"']?\s*([\w-]+)", data[:4096], re.I)
        charset = m and m.group(1).decode("ascii", "replace")
    if str(charset).lower() in ("iso-8859-1", "latin1", "us-ascii"):
        charset = "cp1252"                            # what browsers do: such pages have curly quotes from Windows
    try:
        return data.decode(charset or "utf-8-sig", "replace")
    except (LookupError, ValueError):
        return data.decode("utf-8-sig", "replace")


class _Reader(HTMLParser):
    """A page's text, a paragraph per block. What's inside a SKIP tag is taken out again when that tag CLOSES, so a
    <nav> somebody forgot to close costs a few menu words and not the article."""
    SKIP = {"script", "style", "nav", "header", "footer", "aside", "form", "noscript", "template", "svg", "button",
            "select"}
    BLOCK = SKIP | set("""p div h1 h2 h3 h4 h5 h6 li ul ol dl dt dd table caption tr section article main blockquote
                       pre figure figcaption hr address details summary title head body""".split())

    def __init__(self):
        super().__init__()
        self.paras, self.buf, self.title = [], "", ""
        self.skip = []                                # (tag, how many paragraphs there were before it)
        self.start = self.end = None                  # the paragraphs inside <main>

    def article(self):
        """What <main> holds (NASA's pages start with 200 lines of menu), or everything when that's no article."""
        self.flush()
        main = self.paras[self.start:self.end]
        return main if _enough(main) else self.paras

    def flush(self):
        self.paras += [" ".join(p.split()) for p in re.split(r"\n\s*\n", self.buf) if p.strip()]
        self.buf = ""

    def handle_starttag(self, tag, attrs):
        if tag in self.BLOCK:
            self.flush()
        if tag == "main" and self.start is None:
            self.start = len(self.paras)
            self.skip.clear()                         # never part of a menu; some sites put the whole page in a <form>
        elif tag in self.SKIP:
            self.skip.append((tag, len(self.paras)))
        elif tag == "br":
            self.buf += "\n"                          # two in a row = a new paragraph
        elif tag in ("td", "th"):
            self.buf += " "                           # a row stays one line: "Weight 4 kg"

    def handle_endtag(self, tag):
        if tag not in self.BLOCK:
            return
        if tag == "title" and not self.skip:          # (a drawing has titles too)
            self.title = self.title or self.buf.strip()
            self.buf = ""
        self.flush()
        if tag == "main" and self.start is not None:
            self.end = len(self.paras)
        for i in range(len(self.skip) - 1, -1, -1):
            if self.skip[i][0] == tag:
                del self.paras[self.skip[i][1]:], self.skip[i:]
                break

    def handle_data(self, data):
        if not (self.skip and self.skip[-1][0] in ("script", "style")):
            self.buf += re.sub(r"\s+", " ", data)
