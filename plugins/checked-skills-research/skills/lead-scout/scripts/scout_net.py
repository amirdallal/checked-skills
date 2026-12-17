"""
scout_net.py - the one way lead-scout's fingerprint.py reaches the web: public addresses only.

A business's site is untrusted: its redirect can name any host, including the machine running the scout or a cloud
metadata address. So the first host, every redirect hop and the address actually connected to must be public
(globally routable); loopback, private, link-local and reserved ranges are refused. The last check catches a name
that resolves differently the second time (DNS rebinding) and a proxy on a private address. There is deliberately
no switch that turns this off. Standard library only.
"""

import http.client
import ipaddress
import socket
import ssl
import urllib.error
import urllib.parse
import urllib.request


NAT64 = ipaddress.ip_network("64:ff9b::/96")


def peer_ok(address):
    """True for a public (globally routable, unicast) IP address. An IPv6 address that carries an IPv4 one (mapped,
    or the NAT64 prefix) is judged by the IPv4 address inside it."""
    ip = ipaddress.ip_address(address.split("%")[0])
    if ip.version == 6:
        inner = ip.ipv4_mapped or (ipaddress.IPv4Address(int(ip) & 0xFFFFFFFF) if ip in NAT64 else None)
        if inner:
            return peer_ok(str(inner))
        if ip.is_site_local:
            return False
    return ip.is_global and not ip.is_multicast


def public_http(url, resolve=socket.getaddrinfo):
    """True when the URL is http(s) and its host resolves only to public addresses."""
    try:
        p = urllib.parse.urlsplit(url)
        if p.scheme not in ("http", "https") or not p.hostname:
            return False
        infos = resolve(p.hostname, p.port or (443 if p.scheme == "https" else 80))
        return bool(infos) and all(peer_ok(i[4][0]) for i in infos)
    except (ValueError, OSError):
        return False


class _CheckedRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not public_http(newurl):
            raise urllib.error.URLError(f"redirect to a non-public address refused: {newurl[:80]}")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


class _PublicPeer:
    def connect(self):
        super().connect()
        peer = self.sock.getpeername()[0]
        if not peer_ok(peer):
            self.sock.close()
            raise OSError(f"connected to a non-public address ({peer.split('%')[0]}); refused")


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


# No proxies: a proxy would be the address connected to, so the peer check would test the proxy, not the site.
_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}), _CheckedRedirects, _HTTPHandler,
                                      _HTTPSHandler(context=ssl.create_default_context()))


def open_public(req, timeout):
    """urlopen for a Request, refused (URLError) unless every host on the way is public."""
    if not public_http(req.full_url):
        raise urllib.error.URLError(f"refused: not a public http(s) address: {req.full_url[:80]}")
    return _OPENER.open(req, timeout=timeout)
