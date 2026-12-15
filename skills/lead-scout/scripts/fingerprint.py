#!/usr/bin/env python3
"""lead-scout fingerprint: one look at a small business's home page, reported as JSON.

  python3 fingerprint.py URL [--out FILE] [--history] [--refresh] [--timeout 20]

At most three GETs to the site: the home page over https, one plain-http try if https fails, and, when the page
has no viewport tag, one more GET as a phone (some builders serve phones a separate page). It never retries a
refusal (a 403 is reported as blocked), never submits a form, follows a booking flow or sends anything but plain
GETs. With --out, an existing fingerprint in that file is reused instead of fetching the site again (--refresh
fetches anew). --history adds two GETs to public services, not the site: the RDAP registration date and the
Internet Archive's first capture. Standard library only.

Output keys: url, finalUrl, status, error, httpsError, down, blocked, https, builder, diyBuilder, wordpress,
overlay, age {copyrightYear, copyrightStale, jquery, oldJquery, noViewport, fontTags, datedBuild, domainSince,
archivedSince}, links {booking, ordering, tel, mailto, forms, notKept}. `blocked` and `down` mean "not checked",
never "broken": a person confirms a broken site in a browser.

Contacts are the business's own, never a person's (scout_contacts.py): `mailto` keeps role addresses only (info@,
hello@, bookings@, orders@ ...), `tel` keeps the business numbers and drops a direct line (an extension, or a link
labelled cell, mobile, direct line or personal). `notKept` counts what was left out, so nobody goes looking for it.

Every request goes to public addresses only (scout_net.py): the site, each redirect hop and the address actually
connected to; a redirect to this machine, a private network or a cloud metadata address is refused.
"""
import argparse
import codecs
import datetime as dt
import http.client
import ipaddress
import json
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

sys.dont_write_bytecode = True  # no __pycache__ inside the installed skill
sys.path.insert(0, str(Path(__file__).resolve().parent))  # this skill's own helper, also under python -I
from scout_contacts import contacts  # noqa: E402
from scout_net import open_public  # noqa: E402

UA_BOT = "lead-scout-fingerprint/1.1 (read-only home page check, at most 3 GETs)"
UA_PHONE = ("Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/124.0 Mobile Safari/537.36")
MAX_BYTES = 3_000_000
NET_ERRORS = (urllib.error.URLError, OSError, ValueError, http.client.HTTPException)

# (name, pattern, do-it-yourself builder?)
BUILDERS = [
    ("Wix", r"wix\.com|wixstatic\.com|X-Wix", True),
    ("Squarespace", r"squarespace\.com|static1\.squarespace", True),
    ("GoDaddy", r"godaddy\.com/websites|img1\.wsimg\.com|websites\.godaddy", True),
    ("Weebly", r"weebly\.com|editmysite\.com", True),
    ("Square Online", r"square\.site|squareup\.com/online|weebly-square", True),
    ("Google Sites", r"sites\.google\.com|gstatic\.com/sites", True),
    ("Webflow", r"webflow\.(?:com|io)|data-wf-site", False),
    ("Shopify", r"cdn\.shopify\.com|Shopify\.theme", False),
    ("Duda", r"dudaone|multiscreensite\.com|dmcdn", True),
    ("Jimdo", r"jimdo", True),
    ("WordPress", r"wp-content|wp-includes|<meta[^>]+generator[^>]+WordPress", False),
]
OVERLAYS = [
    ("accessiBe", r"acsbapp\.com|accessibe"),
    ("UserWay", r"userway\.org"),
    ("AudioEye", r"audioeye\.com"),
    ("EqualWeb", r"equalweb\.com|nagich"),
    ("Max Access", r"maxaccess|accessibility-widget"),
    ("Recite Me", r"reciteme\.com"),
]
BOOKING = r"opentable\.com|resy\.com|exploretock\.com|vagaro\.com|booksy\.com|fresha\.com|glossgenius\.com|" \
          r"mindbodyonline\.com|joinblvd\.com|boulevard\.io|schedulicity\.com|calendly\.com|" \
          r"acuityscheduling\.com|squareup\.com/appointments|book\.squareup|setmore\.com|simplybook\.(?:me|it)"
ORDERING = r"toasttab\.com|chownow\.com|order\.online|doordash\.com|ubereats\.com|grubhub\.com|slicelife\.com|" \
           r"clover\.com/online|squareup\.com/store|square\.site|/cart\b|/shop\b|add-to-cart"
VIEWPORT = r"<meta[^>]+name\s*=\s*[\"']viewport"


def fetch(url, ua, timeout):
    req = urllib.request.Request(url, headers={"User-Agent": ua, "Accept": "text/html,*/*;q=0.8"})
    with open_public(req, timeout) as r:
        charset = r.headers.get_content_charset() or "utf-8"
        try:
            codecs.lookup(charset)
        except LookupError:
            charset = "utf-8"
        body = r.read(MAX_BYTES).decode(charset, errors="replace")
        headers = "\n".join(f"{k}: {v}" for k, v in r.headers.items())
        return r.status, r.geturl(), body, headers


def get(url, timeout):
    """One GET, never retried. Returns (status, final url, body, headers, error)."""
    try:
        s, final, body, headers = fetch(url, UA_BOT, timeout)
        return s, final, body, headers, None
    except urllib.error.HTTPError as e:
        return e.code, url, "", "", f"HTTP {e.code}"
    except NET_ERRORS as e:
        return None, url, "", "", str(getattr(e, "reason", e))


def json_get(url, timeout):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA_BOT, "Accept": "application/json"})
        with open_public(req, timeout) as r:
            return r.status, json.loads(r.read(500_000).decode("utf-8", errors="replace"))
    except urllib.error.HTTPError as e:
        return e.code, None
    except NET_ERRORS:
        return None, None


def history(host, timeout):
    """Registration date (RDAP) and first archive capture. Two GETs to public services; three if the host's
    own name is unknown to RDAP and one label is stripped. Skipped for IP addresses."""
    host = (host or "").lower()
    if host.startswith("www."):
        host = host[4:]
    try:
        ipaddress.ip_address(host)
        return None, None
    except ValueError:
        pass
    if "." not in host:
        return None, None
    since = None
    code, rdap = json_get(f"https://rdap.org/domain/{host}", timeout)
    if code == 404 and host.count(".") >= 2:
        code, rdap = json_get(f"https://rdap.org/domain/{host.split('.', 1)[1]}", timeout)
    for ev in rdap.get("events", []) if isinstance(rdap, dict) else []:
        if isinstance(ev, dict) and ev.get("eventAction") == "registration":
            since = str(ev.get("eventDate") or "")[:10] or None
    archived = None
    _, wb = json_get(f"https://archive.org/wayback/available?url={urllib.parse.quote(host)}&timestamp=19900101",
                     timeout)
    snap = ((wb or {}).get("archived_snapshots") or {}).get("closest") if isinstance(wb, dict) else None
    if isinstance(snap, dict) and re.match(r"^\d{8}", str(snap.get("timestamp", ""))):
        t = snap["timestamp"]
        archived = f"{t[:4]}-{t[4:6]}-{t[6:8]}"
    return since, archived


def analyse(html, headers, this_year):
    hay = html + "\n" + headers
    builder = next(((n, diy) for n, rx, diy in BUILDERS if re.search(rx, hay, re.I)), (None, False))
    overlay = next((n for n, rx in OVERLAYS if re.search(rx, hay, re.I)), None)
    years = [int(y) for y in re.findall(
        r"(?:©|&copy;|&#169;|\(c\)|copyright)\s*(?:\d{4}\s*(?:-|–|&ndash;)\s*)?((?:19|20)\d{2})", html, re.I)]
    year = max(years) if years else None
    jq = re.search(r"jquery[.-]?(\d)\.(\d+)(?:\.(\d+))?(?:\.min)?\.js", html, re.I) or \
        re.search(r"jquery(?:\.min)?\.js\?ver=(\d)\.(\d+)(?:\.(\d+))?", html, re.I)
    jquery = ".".join(g for g in jq.groups() if g) if jq else None
    hrefs = re.findall(r"href\s*=\s*[\"']([^\"']+)", html, re.I)
    web = [h for h in hrefs if not h.lower().startswith(("mailto:", "tel:"))]  # contacts: scout_contacts filters them
    kept = contacts(html, hrefs)
    return {
        "builder": builder[0], "diyBuilder": builder[1], "wordpress": builder[0] == "WordPress", "overlay": overlay,
        "age": {
            "copyrightYear": year, "copyrightStale": bool(year and this_year - year >= 3),
            "jquery": jquery, "oldJquery": bool(jquery and int(jquery.split(".")[0]) < 3),
            "noViewport": not re.search(VIEWPORT, html, re.I),
            "fontTags": len(re.findall(r"<font\b", html, re.I)),
        },
        "links": {
            "booking": sorted({h for h in web if re.search(BOOKING, h, re.I)})[:5],
            "ordering": sorted({h for h in web if re.search(ORDERING, h, re.I)})[:5],
            "tel": kept["tel"],
            "mailto": kept["mailto"],
            "forms": len(re.findall(r"<form\b", html, re.I)),
            "notKept": kept["notKept"],
        },
    }


def fingerprint(url, timeout=20, with_history=False, this_year=None):
    this_year = this_year or dt.date.today().year
    if not re.match(r"^https?://", url, re.I):
        url = "https://" + url
    status, final, html, headers, err = get(url, timeout)
    https_error = None
    if err and url.lower().startswith("https://") and status is None:  # TLS or connection failure: try http once
        https_error = err
        plain = get("http://" + url[8:], timeout)
        if not plain[4]:
            status, final, html, headers, err = plain
    out = {"url": url, "finalUrl": final, "status": status, "error": err, "httpsError": https_error,
           "down": status is None, "blocked": bool(err) or not html.strip(),
           "https": final.lower().startswith("https://")}
    if out["blocked"]:
        return out
    out.update(analyse(html, headers, this_year))
    if out["age"]["noViewport"]:
        try:
            _, _, phone_html, _ = fetch(final, UA_PHONE, timeout)
            if re.search(VIEWPORT, phone_html, re.I):
                out["age"]["noViewport"] = False
        except NET_ERRORS:
            pass
    age = out["age"]
    age["datedBuild"] = bool(age["oldJquery"] or age["fontTags"] or not out["https"])
    age["domainSince"] = age["archivedSince"] = None
    if with_history:
        age["domainSince"], age["archivedSince"] = history(urllib.parse.urlparse(final).hostname or "", timeout)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("url")
    ap.add_argument("--out")
    ap.add_argument("--history", action="store_true")
    ap.add_argument("--refresh", action="store_true", help="fetch the site again even if --out already holds it")
    ap.add_argument("--timeout", type=int, default=20)
    a = ap.parse_args(argv)
    result = None
    if a.out:
        out = Path(a.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        if out.is_file() and not a.refresh:
            try:
                saved = json.loads(out.read_text(encoding="utf-8"))
                result = saved if isinstance(saved, dict) and saved.get("url") else None
            except ValueError:
                result = None
    if result is None:
        result = fingerprint(a.url, a.timeout, a.history)
    elif a.history and not result.get("blocked") and isinstance(result.get("age"), dict):
        host = urllib.parse.urlparse(result.get("finalUrl") or "").hostname or ""
        result["age"]["domainSince"], result["age"]["archivedSince"] = history(host, a.timeout)
    text = json.dumps(result, indent=2)
    if a.out:
        Path(a.out).write_text(text + "\n", encoding="utf-8", newline="\n")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
