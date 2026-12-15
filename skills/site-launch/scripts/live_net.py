"""
live_net.py - how check_live.py makes one request, and the URL helpers it shares with live_checks.py.

GET only, no redirect following (check_live.py walks every hop itself), a capped body, and never an exception.
A host the user named on the command line is requested as given: it may be a preview on this machine. Any other
host (one a redirect pointed at) is reached only at a public address: checked by name before, and by the address
actually connected to after, so a name that resolves differently the second time (DNS rebinding) is refused.
"""

import http.client
import ipaddress
import socket
import urllib.error
import urllib.parse
import urllib.request

UA = "site-launch-check/1.0 (read-only launch verification)"
CAP = 2_000_000


def host_of(url):
    """The hostname of a URL, or of a bare name such as `www.example.org`."""
    return (urllib.parse.urlsplit(url if "://" in url else "https://" + url).hostname or "").lower()


def norm(url):
    """Compare URLs without case in the host, a trailing slash or a fragment."""
    p = urllib.parse.urlsplit(url)
    path = p.path.rstrip("/") or "/"
    return urllib.parse.urlunsplit((p.scheme.lower(), p.netloc.lower(), path, p.query, ""))


def rebase(url, base):
    """The same path and query on another host (the preview)."""
    p, b = urllib.parse.urlsplit(url), urllib.parse.urlsplit(base)
    return urllib.parse.urlunsplit((b.scheme, b.netloc, p.path or "/", p.query, ""))


def public(host):
    """True when every address the host resolves to is public."""
    try:
        infos = socket.getaddrinfo(host, None)
        return bool(infos) and all(ipaddress.ip_address(i[4][0].split("%")[0]).is_global for i in infos)
    except (ValueError, OSError):
        return False


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None  # every hop is walked by hand


class _PublicPeer:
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


class _PublicHTTP(urllib.request.HTTPHandler):
    def http_open(self, req):
        return self.do_open(_HTTPConnection, req)


class _PublicHTTPS(urllib.request.HTTPSHandler):
    def https_open(self, req):
        return self.do_open(_HTTPSConnection, req, context=self._context)


# No proxies: a proxy would be the address connected to, so the peer check would test the proxy, not the site.
_NAMED = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect)
_PUBLIC_ONLY = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect, _PublicHTTP, _PublicHTTPS)


def request(url, agent=UA, named=True):
    """One GET: (status, headers, body). Status 0 means no response; the body then holds the reason."""
    req = urllib.request.Request(url, headers={"User-Agent": agent})
    try:
        with (_NAMED if named else _PUBLIC_ONLY).open(req, timeout=30) as r:
            return r.status, r.headers, r.read(CAP)
    except urllib.error.HTTPError as e:  # redirects and errors land here: no redirect handler follows them
        with e:
            return e.code, e.headers, b""
    except Exception as e:
        return 0, {}, str(e)[:80].encode()
