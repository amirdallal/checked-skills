# SEO checks

**[url]** needs the site; **[code]** needs the source. The standard is the search engines' own documentation (for
Google: Search Central; for structured data: schema.org plus each engine's rich-result rules). Look up current rules
there rather than from memory; they change.

## Fetching

- Raw HTML as a crawler gets it: one plain request that follows redirects and runs no JavaScript, with the user agent
  `Mozilla/5.0 (compatible; audit)`. Compare with the rendered DOM from a browser. Main content, links, title,
  canonical and structured data should be in the raw HTML, or the site depends on rendering.
- Headers: request only the response headers, without following redirects, for status, redirects, `X-Robots-Tag`,
  `Link: rel=canonical`.
- One request at a time, a few seconds apart, a sample of each page type.

## Crawling and robots

- [url] `robots.txt` returns 200 with plain text, or 404 (which means "crawl everything"); a 5xx or a timeout can make
  crawlers stop crawling the site. When present, it blocks only what should be blocked (admin, cart, internal search,
  account). It never blocks CSS or JavaScript the pages need to render.
- [url] Rules for named crawlers, including AI crawlers, match what the owner intends; report them and ask, rather than
  recommending a choice.
- [url] Staging and preview hosts send `noindex` or require a login; production never does on pages meant to rank.
- [url] Status codes: removed pages 404 or 410, moved pages 301 in one hop; no soft 404s (200 with "not found").

Probes: Next.js `app/robots.ts` and `app/sitemap.ts` or `public/robots.txt`; WordPress reading settings ("discourage
search engines") and the SEO plugin's rules; Shopify's `robots.txt.liquid`.

## Indexing signals

- [url] Every indexable page has a self-referencing canonical with the absolute production URL (https, preferred host,
  trailing-slash rule applied consistently).
- [url] Parameter URLs (sort, filter, tracking) canonicalise to the clean URL or are kept out of the crawl.
- [url] Pagination pages are indexable with their own canonical; do not canonicalise page 2 to page 1.
- [url] No conflict between `noindex`, canonical, sitemap inclusion and robots rules for the same URL.

## On-page

- [url] Title: unique per page and describes the page; long titles are cut in results. Where the brand goes is a
  style choice, not a rule.
- [url] Meta description: unique, describes the page and its offer; it may be rewritten by the engine, so treat it as a
  click-through aid, not a ranking factor.
- [url] One main heading that names the page's subject; headings follow the content's outline.
- [url] Content answers what a searcher for that page's subject needs; thin or duplicated pages (near-identical
  location or product pages) are flagged.
- [url] Images: descriptive file names and `alt`; product images crawlable.

## Structured data

- [url] Extract JSON-LD blocks; parse them; list types per page type.
- Home: Organization (name, url, logo, sameAs) and WebSite.
- Product pages: Product with name, image, description, and Offer (price, priceCurrency, availability), plus
  aggregateRating or review only when real reviews are shown on the page. For merchant listings also check
  identifiers (GTIN, MPN or brand), shipping details and return policy, in the page markup or the merchant account.
- FAQ markup: rich results for it are limited to a few kinds of authoritative sites; do not recommend adding it for
  rich results on a shop or business site.
- Categories and deep pages: BreadcrumbList matching the visible breadcrumb.
- Articles: Article with headline, author, datePublished, dateModified, image.
- Local businesses: LocalBusiness with address, opening hours, phone, matching the page and listings elsewhere.
- [url] Values match the visible page (price, stock, rating); mismatches are findings, and marked-up content that is not
  visible can be treated as spam.
- [code] Structured data built from the same data as the page, not hard-coded.

## Sitemaps

- [url] Discoverable: named in robots.txt (optional but useful) or submitted in the search console; XML valid; under 50,000 URLs and 50 MB per file, or split with an index.
- [url] Lists only canonical, indexable URLs that return 200, on the production host.
- [url] `lastmod` reflects real content changes, not the build time on every URL.
- [url] Every key page type is present (products, categories, articles, locations).

## Links and architecture

- [url] Key pages reachable through a few internal links from the home page (shallow beats deep; there is no fixed
  click count); crawlable `<a href>` links, not script-only navigation.
- [url] Orphans: sitemap URLs that no sampled page links to.
- [url] Broken internal links and redirect chains on internal links.
- [url] Anchor text says what the target is; no "click here" for key links.

## International

- [url] Each language or region version lists all versions, itself included, with `hreflang`, and each pair links
  back. An `x-default` is recommended for a language picker or fallback page, not required.
- [url] `lang` on the page matches the content; currency and units match the market.

## Sharing previews

- [url] `og:title`, `og:description`, `og:image` (at least 1200 by 630), `og:url`, and a card type, per page type;
  product pages show the product.

## Mobile parity

- [url] Search engines index the mobile version: the mobile page has the same main content, headings, structured data,
  links and metadata as the desktop page; nothing important is removed or hidden behind taps that never load.

## Local businesses

- [url] Name, address and phone the same on the site, in LocalBusiness markup and on the business's map listings (ask
  the user for the listings; do not search for them at scale). One page per real location.

## Other engines and AI search

- [url] The checks above serve every engine. Where the owner cares about other engines, check their webmaster tools
  and, for faster discovery of changed URLs, IndexNow support.
- [url] AI search features use the same crawl and index signals; check that robots rules for AI crawlers match the
  owner's intent, and that key facts (prices, hours, what is offered) are in the page text, not only in images.

## Sensitive topics

Sites about health, money, law or safety are held to a higher bar for trust: named authors or reviewers with
credentials, sources, clear ownership and contact details, and accurate claims. Report gaps; do not invent credentials.
