#!/usr/bin/env python3
"""
check_live.py - site-launch's read-only checks of a live (or preview) site, and of every row of the redirect map.

  python3 -I check_live.py --main https://www.example.com
  python3 -I check_live.py --main https://www.example.com --map redirects.csv --old-host example.org --old-host www.example.org
  python3 -I check_live.py --main https://preview.example.net --map redirects.csv --base https://preview.example.net --expect-noindex

Checks, GET only, one request at a time (--delay apart):
  index     the home page carries no noindex or none (a robots or googlebot meta tag as parsed, not one inside an
            HTML comment, or X-Robots-Tag); --expect-noindex: it must
  robots    robots.txt answers 200, blocks neither all crawlers nor Googlebot from /, and names a sitemap
  sitemap   the sitemap answers 200 with an XML content type to a search-engine user agent, parses as a non-empty
            <urlset> or <sitemapindex>, and EVERY <loc> is on the main host (a preview address in a live sitemap is
            the classic launch bug); an index's sitemaps are checked the same way, up to 20 (more is a warning);
            --skip-sitemap leaves it for later (Gate 1 of "old domain main", before DNS moves)
  map       every redirects.csv row (see redirect-map.md): `keep` ends 200 on its own path on the main host; `301`
            ends 200 at new_url, through permanent hops only (301 or 308); `410` ends 404 or 410 and is not
            redirected to the home page. More than 2 hops is a warning. A 302, 303 or 307 hop fails (temporary),
            on every kind of row.
  robots and sitemap are skipped with --expect-noindex (a preview may block crawlers on purpose).

Only hosts named on the command line are requested first-hand: --main, each --old-host, and --base. A map row whose
old host is not named is SKIPPED, and a skip FAILS the run unless --allow-skips: the map is built from the old
site's own data, so it never chooses what this script contacts, and a run that proved nothing must not look green.
Redirect hops are followed by hand, at most 5; a hop to a host that is not named must be a public address.
--base replays every row's path on that host instead of its old host (a preview, before the switch).

Exit 0 when every check passes, 1 on any FAIL. Stdlib only.
"""

import argparse
import csv
import sys
import time
import urllib.parse
from pathlib import Path

sys.dont_write_bytecode = True  # no __pycache__ inside the installed skill
sys.path.insert(0, str(Path(__file__).resolve().parent))  # this skill's own helpers
from live_checks import check_index, check_robots, check_sitemap  # noqa: E402
from live_net import UA, host_of, norm, public, rebase, request  # noqa: E402

PERMANENT, TEMPORARY = {301, 308}, {302, 303, 307}
MAX_HOPS = 5


class Checker:
    def __init__(self, named, delay, get=request, is_public=public):
        self.named, self.delay, self.get, self.is_public = named, delay, get, is_public
        self.counts = {"PASS": 0, "FAIL": 0, "WARN": 0, "SKIP": 0}

    def fetch(self, url, agent=UA):
        time.sleep(self.delay)
        if host_of(url) in self.named:
            return self.get(url, agent)
        return self.get(url, agent, named=False)

    def walk(self, url, agent=UA):
        """Follow redirects by hand. Returns (hops [(status, url)], final status, headers, body, problem)."""
        hops, current = [], url
        for _ in range(MAX_HOPS + 1):
            status, headers, body = self.fetch(current, agent)
            hops.append((status, current))
            if status == 0:  # no response: the body holds the reason (DNS, TLS, refused)
                return hops, 0, headers, body, body.decode("utf-8", "replace") or "no response"
            location = headers.get("Location") if status in PERMANENT | TEMPORARY else None
            if not location:
                return hops, status, headers, body, ""
            nxt = urllib.parse.urljoin(current, location)
            if urllib.parse.urlsplit(nxt).scheme not in ("http", "https"):
                return hops, status, headers, body, f"redirect to {nxt[:60]} refused"
            if host_of(nxt) not in self.named and not self.is_public(host_of(nxt)):
                return hops, status, headers, body, f"redirect to a non-public address refused: {nxt[:60]}"
            current = nxt
        return hops, hops[-1][0], {}, b"", f"more than {MAX_HOPS} redirects"

    def report(self, level, check, text):
        self.counts[level] += 1
        print(f"{level:<5} {check:<8} {text}")


def check_map(c, main, rows, base):
    for row in rows:
        old, action, new = ((row.get(k) or "").strip().lstrip("'") for k in ("old_url", "action", "new_url"))
        action = action.lower()
        if not old.startswith(("http://", "https://")) or action not in ("301", "keep", "410") or \
                (action == "301") != bool(new):
            c.report("FAIL", "map", f"bad row: {old[:60]} action={action!r} new_url={new[:40]!r}")
            continue
        url = rebase(old, base) if base else old
        if host_of(url) not in c.named:
            c.report("SKIP", "map", f"{old} (host not named: add --old-host {host_of(url)})")
            continue
        hops, status, _, _, problem = c.walk(url)
        final = hops[-1][1]
        temporary = [s for s, _ in hops[:-1] if s in TEMPORARY]
        if action == "410":
            if temporary:
                c.report("FAIL", "map", f"{url} -> {status} {final} through a temporary {temporary[0]} hop (a removed "
                                        "page answers 404 or 410 itself, or redirects with 301 or 308)")
            elif status in (404, 410) and norm(final) != norm(urllib.parse.urljoin(base or main, "/")):
                c.report("PASS", "map", f"{url} -> {status}")
            else:
                c.report("FAIL", "map", f"{url} -> {status} {final} {problem} (expected 404 or 410, not a redirect "
                                        "home)")
            continue
        root = base or main  # where every row should land
        if action == "keep":
            target = rebase(old, root)
        else:
            target = urllib.parse.urljoin(root, new)
            if base and "://" in new:  # an absolute target names the live host: replay it on the preview
                target = rebase(new, base)
        expect = norm(urllib.parse.urldefrag(target)[0])
        if problem:
            c.report("FAIL", "map", f"{url}: {problem}")
        elif status != 200 or norm(final) != expect:
            c.report("FAIL", "map", f"{url} -> {status} {final} (expected 200 {expect})")
        elif temporary:
            c.report("FAIL", "map", f"{url} -> {final} through a temporary {temporary[0]} hop (use 301 or 308)")
        elif len(hops) - 1 > 2:
            c.report("WARN", "map", f"{url} -> {final} in {len(hops) - 1} hops (point it straight at the target)")
        else:
            c.report("PASS", "map", f"{url} -> {final} ({len(hops) - 1} hop{'s' if len(hops) != 2 else ''})")


def main(argv=None, get=request, is_public=public):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--main", required=True, help="the main address the site answers on, e.g. https://www.example.com")
    ap.add_argument("--map", help="redirects.csv")
    ap.add_argument("--old-host", action="append", default=[], help="an old hostname (or URL) to check the map on")
    ap.add_argument("--base", help="replay every map row's path on this address instead (a preview)")
    ap.add_argument("--expect-noindex", action="store_true", help="the site must still be noindex (a preview)")
    ap.add_argument("--skip-sitemap", action="store_true", help="leave the sitemap check for a later gate")
    ap.add_argument("--allow-skips", action="store_true", help="map rows on hosts not named do not fail the run")
    ap.add_argument("--delay", type=float, default=0.3, help="seconds between requests")
    args = ap.parse_args(argv)
    named = {host_of(args.main)} | {host_of(h) for h in args.old_host} | ({host_of(args.base)} if args.base else set())
    named.discard("")
    c = Checker(named, args.delay, get, is_public)
    check_index(c, args.main, args.expect_noindex)
    if args.expect_noindex:
        print("SKIP  robots   and sitemap: --expect-noindex (a preview)")
    else:
        sitemaps = check_robots(c, args.main)
        if args.skip_sitemap:
            print("SKIP  sitemap  --skip-sitemap: prove it in a later gate")
        else:
            check_sitemap(c, args.main, sitemaps)
    if args.map:
        with open(args.map, encoding="utf-8-sig", newline="") as f:
            rows = list(csv.DictReader(f))
        before = dict(c.counts)
        check_map(c, args.main, rows, args.base)
        checked = sum(c.counts[k] - before[k] for k in ("PASS", "FAIL", "WARN"))
        skipped = c.counts["SKIP"] - before["SKIP"]
        if checked == 0:
            c.report("FAIL", "map", f"no row of {args.map} was checked: name the hosts with --old-host or --base")
        elif skipped and not args.allow_skips:
            c.report("FAIL", "map", f"{skipped} row(s) skipped: name their hosts, or pass --allow-skips")
    n = c.counts
    print(f"{n['PASS']} passed, {n['FAIL']} failed, {n['WARN']} warnings, {n['SKIP']} skipped")
    return 1 if n["FAIL"] else 0


if __name__ == "__main__":
    sys.exit(main())
