# Harvest outputs: shapes

File names are suggestions. Use the folder layout the user's project already has; ask when it has none.

## `existing-site-harvest.md`

```markdown
# <Business> - what the current site already says

Captured YYYY-MM-DD, read-only, from <old site URL> (<n> pages; crawl folder <path>; export: <file or "none">).
Wording below is verbatim. Facts in it are the old site's, not confirmed: see "Facts to confirm".

## 1. Footer and contact facts
<Name, address or service area, phone, email, hours, licence numbers, copyright line (note a hard-coded year),
social links. One line each, verbatim, with the page it came from.>

## 2. Reviews and testimonials
<Each one whole, with its attribution exactly as published, and where it appears. Never tidy or shorten.>

## 3. <Page name> (<path>)
<The page's text in order, verbatim. Headings as headings. Note forms (the fields asked), embeds, PDFs, image count.>

... one section per page ...

## Facts to confirm with the owner
| What the old site says | Where | Why it needs confirming |
|---|---|---|
<Contradictions between pages, dated claims ("coming in autumn"), numbers, prices, policies, staff, addresses.>

## Content nobody mentioned
<Services, pages or offers the brief for the new site does not include. The owner decides: keep, drop, merge.>

## Flagged text
<Every line of flags.txt, quoted, with the page. "None" if empty.>

## Sources
<Every URL read, with its HTTP status.>
```

## `site-inventory.md`

`URL | Status | Title | h1 | Words | Images | Notes`, one row per URL from `inventory.json`. Notes: JUNK-SKIP (and
why), duplicate of, form, PDF, redirects off-site, query URL, 404. Below it: the navigation as the old site showed it,
and the third-party integrations seen (booking, shop, newsletter, maps, chat). Each integration is "link to it, do
not rebuild it" unless the brief says otherwise.

## `images/` and `manifest.csv`

Written by `fetch_images.py`: `file, bytes, px, content_type, label, seen_on, seen_url, fetched_url`. Add
`confirmed_label` and `notes` columns by hand when needed (rendering, before photo, AI-generated, third-party
drawing, photographer's mark, stock photo, ask for the original). Re-runs keep added columns. Never delete a row:
the provenance is the point.

## `redirects.csv`

The redirect map. Its format and rules are in [redirect-map.md](redirect-map.md). `crawl.py` writes every row with
`action` `keep` (or `410` for a URL already gone); the harvest's job is to fill in `new_url` and `action` once the
new site's pages are known, and to mark each decision in `note`.

## `content-audit.md`

Written by `audit.py`: a summary line (`n MATCH, n EDITED, n MISSING`) and one row per legacy block, MISSING first,
with an empty Decision column. Decisions: "carry over verbatim", "owner confirmed new wording (date)", "dropped:
<reason, who decided>", "JUNK-SKIP". The `--reverse` table lists new prose with no legacy source; each row gets a
source or becomes a visible placeholder such as `[Owner: ...]`.

## `outgoing-host-email.md`

A draft only, from [the template](../assets/outgoing-host-email.md). The user sends it.
