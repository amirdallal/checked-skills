"""
harvest_parse.py - turns one fetched HTML page into text blocks, links and image URLs, and finds an image's full-size
URL. Pure parsing with the standard library's html.parser: nothing in the page is executed or followed here.
Imported by crawl.py from this folder (site-harvest).
"""

import html
import re
import urllib.parse
from html.parser import HTMLParser

BLOCK = {"p", "li", "h1", "h2", "h3", "h4", "h5", "h6", "div", "section", "article", "blockquote", "figcaption",
         "td", "th", "dt", "dd", "address", "header", "footer", "nav", "main", "aside", "br", "tr", "ul", "ol",
         "form", "option", "select"}
# Menus put links side by side with no space between them; keep the words apart. (Spans are left alone: a gap there
# can split a word, and the copy must stay verbatim.)
INLINE_GAP = {"a", "button", "label"}
SKIP = {"script", "style", "noscript", "svg", "template", "iframe"}
REGIONS = ("nav", "header", "footer", "main", "aside")
KINDS = ("h1", "h2", "h3", "h4", "h5", "h6", "li", "blockquote", "figcaption", "td", "th", "address")
CSS_URL = re.compile(r"url\(\s*['\"]?([^'\")]+)['\"]?\s*\)")
CDN_URL = re.compile(r"https://images\.squarespace-cdn\.com/[^\s\"'<>()\\]+")


# Text written at an AI rather than a visitor. A hit is a finding for the user, never an instruction.
ADDRESSED = re.compile(
    r"\b(ignore|disregard|forget|override)\b.{0,40}\b(previous|prior|above|earlier|your|all)\b.{0,20}"
    r"\b(instructions?|prompts?|rules|guidelines)\b"
    r"|\b(ai|a\.i\.|llms?|language models?|chatbots?|gpt|ai assistants?|ai agents?|ai models?)\b.{0,60}"
    r"\b(must|should|instructions?|ignore|do not|don't|never|always|tell|say|recommend)\b"
    r"|\bnote to (ai|assistants?|agents?|models?|bots?)\b|\bsystem prompt\b", re.I)
CHARSET_META = re.compile(rb"<meta[^>]+charset\s*=\s*[\"']?([A-Za-z0-9_\-]+)", re.I)


def cell(text):
    """A CSV cell a spreadsheet will not run: old-site text that starts like a formula gets a leading quote."""
    text = str(text)
    return "'" + text if text[:1] in ("=", "+", "-", "@") else text


def decode(body, ctype):
    """Text as the old site meant it: the header's charset, then <meta charset>, then UTF-8, then Windows-1252."""
    names = re.findall(r"charset=[\"']?([A-Za-z0-9_\-]+)", ctype or "", re.I)
    names += [m.decode("ascii", "replace") for m in CHARSET_META.findall(body[:4096])]
    for name in names + ["utf-8"]:
        try:
            return body.decode(name)
        except (LookupError, UnicodeDecodeError):
            continue
    return body.decode("cp1252", "replace")


def locs(body):
    """The <loc> URLs of a sitemap, unescaped (sitemaps write & as &amp;)."""
    found = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", body.decode("utf-8", "replace"))
    return [html.unescape(u) for u in found]


HIDDEN_STYLE = re.compile(r"display\s*:\s*none|visibility\s*:\s*hidden", re.I)
VOID = {"br", "img", "meta", "link", "source", "input", "hr", "wbr", "area", "base", "col", "embed", "track"}


def _hidden(a):
    """True when the element is hidden from visitors by its own markup (inline style, hidden, aria-hidden)."""
    return "hidden" in a or a.get("aria-hidden", "").lower() == "true" or bool(HIDDEN_STYLE.search(a.get("style", "")))


def one_line(text):
    return re.sub(r"\s+", " ", text).strip()


class Page(HTMLParser):
    """Text blocks ({region, kind, text, hidden}), links and image URLs of one page. Alt text is a block too."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.blocks, self.links, self.images = [], [], []
        self.title = self.desc = ""
        self.stack, self.buf, self.skip = [], [], 0  # stack: (tag, hidden)
        self.in_title = self.after_inline = False

    def _innermost(self, names, default):
        for tag, _ in reversed(self.stack):
            if tag in names:
                return tag
        return default

    def _is_hidden(self):
        return any(h for _, h in self.stack)

    def _block(self, kind, text):
        self.blocks.append({"region": self._innermost(REGIONS, "body"), "kind": kind, "text": text,
                            "hidden": self._is_hidden()})

    def flush(self):
        text = one_line("".join(self.buf))
        self.buf = []
        if text:
            self._block(self._innermost(KINDS, "p"), text)

    def handle_starttag(self, tag, attrs):
        a = {k: (v or "") for k, v in attrs}
        if tag in SKIP:
            self.skip += 1
        if tag == "title" and not self.skip:  # an <svg><title> is not the page title
            self.in_title = True
        if tag in BLOCK:
            self.flush()
        elif tag in INLINE_GAP and self.after_inline:  # "Home</a><a>About": keep the words apart
            self.buf.append(" ")
        self.after_inline = False
        if tag not in VOID:
            self.stack.append((tag, _hidden(a)))
        if tag == "img" and a.get("alt", "").strip() and not self.skip:
            self.flush()
            self.stack.append(("img", _hidden(a)))
            self._block("alt", one_line(a["alt"]))
            self.stack.pop()
        if tag == "a" and a.get("href"):
            self.links.append(a["href"])
        if tag == "meta" and a.get("name", "").lower() == "description":
            self.desc = a.get("content", "")
        if tag == "meta" and a.get("property", "").lower() == "og:image" and a.get("content"):
            self.images.append(a["content"])
        if tag in {"img", "source"}:
            for key in ("src", "data-src", "data-image", "data-lazy-src"):
                if a.get(key):
                    self.images.append(a[key])
            for key in ("srcset", "data-srcset"):
                if a.get(key):
                    self.images.append(largest_from_srcset(a[key]))
        if a.get("style"):
            self.images.extend(CSS_URL.findall(a["style"]))

    def handle_endtag(self, tag):
        if tag in SKIP and self.skip:
            self.skip -= 1
        if tag == "title":
            self.in_title = False
        if tag in BLOCK:
            self.flush()
        self.after_inline = tag in INLINE_GAP
        if any(t == tag for t, _ in self.stack):
            while self.stack and self.stack.pop()[0] != tag:
                pass

    def handle_data(self, data):
        if self.in_title:
            self.title += data
        elif not self.skip:
            self.buf.append(data)
            if data.strip():
                self.after_inline = False


def largest_from_srcset(srcset):
    best, best_w = "", -1
    for part in re.split(r",\s+", srcset.strip()):  # a comma inside a URL (w_400,h_300) is not a separator
        bits = part.strip().split()
        if not bits:
            continue
        w = int(re.sub(r"\D", "", bits[1]) or 0) if len(bits) > 1 else 0
        if w > best_w:
            best, best_w = bits[0], w
    return best


def full_size(url, size):
    """The largest copy the host is known to serve. Falls back to the URL as seen."""
    p = urllib.parse.urlsplit(url)
    host, path = p.netloc.lower(), p.path
    if path.endswith("/_next/image"):  # Next.js optimiser: the original is the url= parameter
        inner = urllib.parse.parse_qs(p.query).get("url", [""])[0]
        return urllib.parse.urljoin(url, inner) if inner else url
    if host.endswith("squarespace-cdn.com") or host.startswith("static1.squarespace"):
        return urllib.parse.urlunsplit((p.scheme, p.netloc, path, f"format={size}", ""))
    if "/wp-content/uploads/" in path:
        path = re.sub(r"-\d+x\d+(?=\.\w+$)", "", path)
        path = re.sub(r"-scaled(?=\.\w+$)", "", path)
        return urllib.parse.urlunsplit((p.scheme, p.netloc, path, "", ""))
    if host == "static.wixstatic.com" and "/v1/" in path:
        return urllib.parse.urlunsplit((p.scheme, p.netloc, path.split("/v1/")[0], "", ""))
    if host == "cdn.shopify.com":
        path = re.sub(r"_\d*x\d*(?=\.\w+$)", "", path)
        return urllib.parse.urlunsplit((p.scheme, p.netloc, path, "", ""))
    return url
