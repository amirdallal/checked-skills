"""
harvest_net.py - the one way the site-harvest scripts read a site and name files.

Imported by crawl.py and fetch_images.py from this folder (they add it to sys.path explicitly, because `python -I`
does not). Nothing in a harvest folder is ever imported.

Two readers with one shape. `fetch(url, cap)` reads the live web. `saved_copy(root, site)` returns a reader for a
saved copy of the site in a local folder (a `wget --mirror` output, a static export, or the offline example under
examples/). Both return (status, final_url, content_type, body) and never raise.

Safety: only http(s); every host, including every redirect hop, must resolve to public addresses only (no loopback,
private, link-local or reserved ranges - a hacked site can point a link or a redirect at the machine running the
crawl). There is deliberately no switch that turns this off. Responses are capped; a saved copy is read only inside
its folder; file names are sanitised, length-capped and never a Windows reserved name.
"""

import hashlib
import http.client
import ipaddress
import mimetypes
import re
import socket
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

UA = "site-harvest/1.0 (read-only crawl for the site owner's rebuild)"
RESERVED = {"con", "prn", "aux", "nul"} | {f"com{i}" for i in range(1, 10)} | {f"lpt{i}" for i in range(1, 10)}


def public_http(url, resolve=socket.getaddrinfo):
    """True when the URL is http(s) and its host resolves only to public addresses."""
    try:
        p = urllib.parse.urlsplit(url)
        if p.scheme not in ("http", "https") or not p.hostname:
            return False
        infos = resolve(p.hostname, p.port or (443 if p.scheme == "https" else 80))
        return bool(infos) and all(ipaddress.ip_address(i[4][0].split("%")[0]).is_global for i in infos)
    except (ValueError, OSError):
        return False


class _CheckedRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not public_http(newurl):
            raise urllib.error.URLError(f"redirect to a non-public address refused: {newurl[:80]}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class _PublicPeer:
    """Checks the address actually connected to, so a name that resolves differently the second time (DNS
    rebinding) cannot reach a private address. A proxy on a private address is refused too."""

    def connect(self):
        super().connect()
        peer = self.sock.getpeername()[0].split("%")[0]
        if not ipaddress.ip_address(peer).is_global:
            self.sock.close()
            raise OSError(f"connected to a non-public address ({peer}); refused")


class _HTTPConnection(_PublicPeer, http.client.HTTPConnection):
    pass


class _HTTPSConnection(_PublicPeer, http.client.HTTPSConnection):
    pass


class _HTTPHandler(urllib.request.HTTPHandler):
    def http_open(self, req):
        return self.do_open(_HTTPConnection, req)


class _HTTPSHandler(urllib.request.HTTPSHandler):
    def https_open(self, req):
        return self.do_open(_HTTPSConnection, req, context=self._context)


_OPENER = urllib.request.build_opener(_CheckedRedirects, _HTTPHandler, _HTTPSHandler)


def fetch(url, cap, timeout=30):
    """(status, final_url, content_type, body). Never raises; status 0 means no response."""
    if not public_http(url):
        return 0, url, "refused: not a public http(s) address", b""
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with _OPENER.open(req, timeout=timeout) as r:
            return r.status, r.geturl(), r.headers.get("Content-Type", ""), r.read(cap + 1)
    except urllib.error.HTTPError as e:
        return e.code, url, "", b""
    except Exception as e:  # network trouble is reported, never fatal
        return 0, url, str(e)[:80], b""


def saved_copy(root, site):
    """A reader that answers URLs on `site`'s host from files under `root`. No network at all.

    /about is looked up as about, about.html, then about/index.html; / and /dir/ end in index.html. Query strings
    are ignored (a saved copy cannot tell them apart). Other hosts answer status 0. A path that resolves outside
    `root` (`..`, an encoded slash, a link) answers 404: nothing outside the folder is ever read. A path with a
    backslash, a colon or a NUL is refused before the file system is asked, so a crafted link can never become a
    Windows network path (`\\\\host\\share`) or a drive.
    """
    root = Path(root).resolve()
    bare = urllib.parse.urlsplit(site).netloc.lower().removeprefix("www.")

    def read(url, cap, timeout=None):
        p = urllib.parse.urlsplit(url)
        if p.scheme not in ("http", "https") or p.netloc.lower().removeprefix("www.") != bare:
            return 0, url, "offline: not in the saved copy", b""
        rel = urllib.parse.unquote(p.path).lstrip("/")
        if any(ch in rel for ch in ("\\", ":", "\x00")) or rel.startswith("/") or ".." in rel.split("/"):
            return 404, url, "", b""
        names = [rel, rel + ".html", rel.rstrip("/") + "/index.html"] if rel and not rel.endswith("/") \
            else [rel + "index.html"]
        for name in names:
            f = (root / name).resolve()
            if f.is_file() and f.is_relative_to(root):
                ctype = mimetypes.guess_type(f.name)[0] or "application/octet-stream"
                if ctype == "text/html":
                    ctype += "; charset=utf-8"
                with f.open("rb") as fh:
                    return 200, url, ctype, fh.read(cap + 1)
        return 404, url, "", b""

    return read


def safe_stem(text, limit=80):
    """A lowercase a-z0-9- file stem, length-capped (with a hash when cut), never a Windows reserved name."""
    stem = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-") or "item"
    if len(stem) > limit:
        stem = stem[:limit - 9].rstrip("-") + "-" + hashlib.sha1(text.encode()).hexdigest()[:8]
    if stem.split("-")[0] in RESERVED or stem in RESERVED:
        stem = "x-" + stem
    return stem
