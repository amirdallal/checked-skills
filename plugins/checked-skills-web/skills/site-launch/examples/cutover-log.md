# Worked example: a new domain becomes main

A fictional plumbing business, Acme, moves from `old-example.org` (on a site builder, with email at a separate
mail provider) to a rebuilt site on Vercel at `example.com`. The redirect map came from `site-harvest`.

## The request

> The new Acme site is signed off. Launch it on example.com tomorrow morning; the old domain should forward to it.

## Part A, as recorded the day before

**Profile (filled in):** main `example.com`, canonical apex; old `old-example.org` (apex and www) forwards;
scenario new domain main; host Vercel, preview `https://acme-site.vercel.app`, kept noindex by an unset
`SITE_INDEXABLE`; DNS for both domains at the owner's registrar, edited by the owner; mail for `old-example.org` at
its mail provider; `example.com` has no mail.

**Preconditions:** build and tests pass; no placeholder left; the map replays on the preview:

```
python3 -I scripts/check_live.py --main https://acme-site.vercel.app --base https://acme-site.vercel.app \
  --map redirects.csv --expect-noindex
```

**DNS table for `old-example.org`** (read from both of its nameservers, values illustrative):

| Host | Type | Before | After |
|---|---|---|---|
| @ | A | 198.51.100.10, 198.51.100.11 | the A value Vercel shows for this domain |
| www | CNAME | ext-sites.builder.example | the CNAME Vercel shows for this domain |
| @ | MX | 10 mx1.mail.example, 20 mx2.mail.example | unchanged |
| @ | TXT | v=spf1 include:mail.example ~all; a verification value | unchanged |

**Rollback, stated to the user in three lines:** promote nothing (no bad build yet); the owner restores the two
"before" rows above; then detach the redirect domains and unset `SITE_INDEXABLE`.

## Part B, the day

**Gate 1.** Asked: "Set `SITE_INDEXABLE=true` and `SITE_URL=https://example.com` on Production, then redeploy the
current production build. Go, Not yet, or Stop?" On "Go": set, redeployed, READY. `check_live.py --main
https://example.com --skip-sitemap` passed `index` and `robots` (the domain was already attached and served, as it
had no other site).

**Gate 2.** Asked for a go to attach `old-example.org` and `www.old-example.org` as 301 redirects to
`example.com`. Both show "Invalid Configuration" until DNS lands.

**Gate 3.** The owner entered the two rows, received and entered the registrar's security code, said "saved".

**Gate 4.** Both nameservers return the new A and CNAME, and the same two MX rows. Certificates issued for all four
hostnames after nine minutes. Then:

```
python3 -I scripts/check_live.py --main https://example.com --map redirects.csv \
  --old-host old-example.org --old-host www.old-example.org
```

```
PASS  index    https://example.com noindex: none
PASS  robots   https://example.com/robots.txt allows crawling; Sitemap: https://example.com/sitemap.xml
PASS  sitemap  https://example.com/sitemap.xml 200 application/xml
PASS  map      https://www.old-example.org/ -> https://example.com/ (1 hop)
PASS  map      https://www.old-example.org/about-us -> https://example.com/about (2 hops)
PASS  map      https://www.old-example.org/services/ -> https://example.com/services (2 hops)
PASS  map      https://www.old-example.org/contact.html -> https://example.com/contact (2 hops)
PASS  map      https://www.old-example.org/old-offer -> 410
8 passed, 0 failed, 0 warnings, 0 skipped
```

(Output shape as `check_live.py` prints it; the project's tests produce the same lines against a server on the
test machine. Two hops is the domain redirect, then the site's own redirect: search engines follow both.)

**Gate 5.** The owner submitted the sitemap, filed Change of Address from the old property, and updated the
business listing. One test enquiry reached the inbox.

**Gate 6.** Drafted the go-live summary into the project's notes, unsent. Recorded: times, the values verified,
the two redirect domains, and what is owed (cancel the old builder plan after two weeks of clean coverage, on the
date given; the plan was checked first and holds neither the domain registration, the DNS nor the mailboxes).
