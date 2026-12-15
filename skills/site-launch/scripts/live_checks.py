"""
live_checks.py - site-launch's page checks, used by check_live.py: index (noindex), robots.txt and the sitemap.

Each check takes the Checker from check_live.py (its walk() and report()) and the main address. Read-only, GET only.
"""

import re
import urllib.parse
import xml.etree.ElementTree as ET
from html.parser import HTMLParser
from xml.parsers import expat

from live_net import CAP, host_of

BOT_UA = "Mozilla/5.0 (compatible; Googlebot/2.1; +http://www.google.com/bot.html)"
BLOCKS = re.compile(r"\b(noindex|none)\b")
MAX_CHILD_SITEMAPS = 20


class _RobotsMeta(HTMLParser):
    """The content of every <meta name="robots|googlebot"> the browser would see: attributes as parsed (spaces,
    quotes and case do not matter), and nothing inside an HTML comment."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.contents = []

    def handle_starttag(self, tag, attrs):
        a = {k: (v or "") for k, v in attrs}
        if tag == "meta" and a.get("name", "").strip().lower() in ("robots", "googlebot"):
            self.contents.append(a.get("content", ""))


def robots_meta(html):
    p = _RobotsMeta()
    p.feed(html)
    p.close()
    return p.contents


def _header_values(headers, name):
    if hasattr(headers, "get_all"):
        return headers.get_all(name) or []
    value = headers.get(name)
    return [value] if value else []


def check_index(c, main, expect_noindex):
    hops, status, headers, body, problem = c.walk(main)
    meta = any(BLOCKS.search(content.lower()) for content in robots_meta(body.decode("utf-8", "replace")))
    header = any(BLOCKS.search(v.lower()) for v in _header_values(headers, "X-Robots-Tag"))
    where = ", ".join(x for x, on in (("robots meta", meta), ("X-Robots-Tag", header)) if on) or "none"
    if status != 200 or problem:
        c.report("FAIL", "index", f"{main} answered {status} {problem}".strip())
    elif (meta or header) != expect_noindex:
        c.report("FAIL", "index", f"{hops[-1][1]} noindex: {where} (expected {'noindex' if expect_noindex else 'none'})")
    else:
        c.report("PASS", "index", f"{hops[-1][1]} noindex: {where}")


def robots_groups(text):
    """[(agents, rules)] and the Sitemap lines of a robots.txt."""
    groups, agents, rules, sitemaps, in_rules = [], [], [], [], False
    for raw in text.splitlines():
        key, _, value = raw.split("#", 1)[0].strip().partition(":")
        key, value = key.strip().lower(), value.strip()
        if key == "user-agent":
            if in_rules:
                groups.append((agents, rules))
                agents, rules, in_rules = [], [], False
            agents.append(value.lower())
        elif key in ("allow", "disallow"):
            in_rules = True
            rules.append((key, value))
        elif key == "sitemap":
            sitemaps.append(value)
    groups.append((agents, rules))
    return groups, sitemaps


def check_robots(c, main):
    url = urllib.parse.urljoin(main, "/robots.txt")
    _, status, _, body, problem = c.walk(url)
    if status != 200:
        c.report("FAIL", "robots", f"{url} answered {status} {problem}".strip())
        return []
    groups, sitemaps = robots_groups(body.decode("utf-8-sig", "replace"))
    blocked = []
    for crawler in ("*", "googlebot"):
        rules = [r for agents, rs in groups if crawler in agents for r in rs]
        if any(k == "disallow" and v in ("/", "/*") for k, v in rules) and ("allow", "/") not in rules:
            blocked.append("every crawler" if crawler == "*" else "Googlebot")
    for who in blocked:
        c.report("FAIL", "robots", f"{url} disallows / for {who}")
    if not sitemaps:
        c.report("FAIL", "robots", f"{url} names no Sitemap")
    if not blocked and sitemaps:
        c.report("PASS", "robots", f"{url} allows crawling; Sitemap: {', '.join(sitemaps)}")
    return sitemaps


def _local(tag):
    return tag.rsplit("}", 1)[-1]


def _declares_dtd(body):
    """True when the XML declares a DOCTYPE or an entity, in any encoding (expat reads a UTF-16 BOM; a comment that
    mentions <!DOCTYPE is not a declaration). A sitemap never needs one, and entities can expand without bound."""
    def found(*_):
        raise _DTD()
    p = expat.ParserCreate()
    p.StartDoctypeDeclHandler = p.EntityDeclHandler = found
    try:
        p.Parse(body, True)
    except _DTD:
        return True
    except expat.ExpatError:  # malformed: the parse below says so
        pass
    return False


class _DTD(Exception):
    pass


def sitemap_locs(body):
    """(kind, [loc]) of a sitemap: kind is "urlset" or "sitemapindex". (None, why) when it is not a usable one:
    malformed, a DOCTYPE or entity (never needed, refused unparsed), another root, an entry without <loc>, or empty.
    The body is already capped by live_net, so the parse is bounded."""
    if _declares_dtd(body):
        return None, "declares a DOCTYPE or an entity (refused, not parsed)"
    try:
        root = ET.fromstring(body)
    except ET.ParseError as e:
        return None, f"is not well-formed XML ({e})"
    kind = _local(root.tag)
    if kind not in ("urlset", "sitemapindex"):
        return None, f"has the root <{kind}>, not <urlset> or <sitemapindex>"
    entry, locs = "url" if kind == "urlset" else "sitemap", []
    for e in root:
        if _local(e.tag) == entry:
            loc = next(((x.text or "").strip() for x in e if _local(x.tag) == "loc"), "")
            if not loc:
                return None, f"has a <{entry}> with no <loc>"
            locs.append(loc)
    return (kind, locs) if locs else (None, f"is an empty <{kind}>: it lists no URLs")


def _read_sitemap(c, url, main):
    """(kind, locs, ctype, note) when url is a sitemap whose every <loc> is on the main host; else (None, why)."""
    _, status, headers, body, problem = c.walk(url, BOT_UA)
    note = ""
    if status == 403:  # bot protection may refuse a claimed Googlebot from an ordinary address
        _, status, headers, body, problem = c.walk(url)
        note = " (403 to the Googlebot user agent: check the host's bot protection allows the real one)"
    ctype = str(headers.get("Content-Type", ""))
    if status != 200 or "xml" not in ctype:
        return None, f"{status} {ctype or 'no content type'} {problem}".strip()
    if len(body) >= CAP:  # cut at the read cap, so it cannot parse: read the <loc>s it holds, and say so
        kind = "sitemapindex" if re.search(rb"<(\w+:)?sitemapindex\b", body[:4096]) else "urlset"
        locs = [x.decode("utf-8", "replace") for x in re.findall(rb"<loc>\s*([^<\s]+)\s*</loc>", body)]
        if not locs:
            return None, f"is over {CAP:,} bytes and lists no <loc> in them"
        note += f" (over {CAP:,} bytes: its first {len(locs)} URLs were read, not parsed)"
    else:
        kind, locs = sitemap_locs(body)
        if kind is None:
            return None, locs
    odd = [loc for loc in locs if urllib.parse.urlsplit(loc).scheme not in ("http", "https")]
    if odd:
        return None, f"lists {odd[0][:60]}, not an http(s) URL"
    off = [loc for loc in locs if host_of(loc) != host_of(main)]
    if off:
        return None, (f"lists {host_of(off[0]) or off[0][:60]}, not {host_of(main)} ({len(off)} of {len(locs)} "
                      "URLs; is the site address still set to the preview?)")
    return kind, locs, ctype, note


def check_sitemap(c, main, sitemaps):
    """Every <loc> of the sitemap (and of each sitemap an index lists, up to MAX_CHILD_SITEMAPS) is on the main host."""
    url = sitemaps[0] if sitemaps else urllib.parse.urljoin(main, "/sitemap.xml")
    if host_of(url) not in c.named:
        c.report("FAIL", "sitemap", f"{url} is not on a host named on the command line")
        return
    got = _read_sitemap(c, url, main)
    if got[0] is None:
        c.report("FAIL", "sitemap", f"{url} {got[1]}")
        return
    kind, locs, ctype, note = got
    urls, unread = len(locs), []
    if kind == "sitemapindex":
        urls, unread = 0, locs[MAX_CHILD_SITEMAPS:]
        for child in locs[:MAX_CHILD_SITEMAPS]:
            sub = _read_sitemap(c, child, main)
            if sub[0] != "urlset":
                c.report("FAIL", "sitemap", f"{child} (listed in {url}) {sub[1] if sub[0] is None else 'is another index'}")
                return
            urls += len(sub[1])
            note = note or sub[3]
    text = f"{url} 200 {ctype}: {urls} URLs, all on {host_of(main)}{note}"
    if unread:
        c.report("WARN", "sitemap", f"{text}; {len(unread)} more sitemap(s) in the index not checked, from {unread[0]}")
    else:
        c.report("WARN" if note else "PASS", "sitemap", text)
