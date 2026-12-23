# Performance checks

**[url]** needs the running site; **[code]** needs the source. Framework probes are examples; apply the same intent to
other stacks.

## LCP: the largest element is late

Find the LCP element in the trace, then split its time into: server response (TTFB), resource load delay (how long
before the browser starts fetching it), resource load time, and render delay.

- [url] LCP image discovered late: it is a CSS background, injected by JavaScript, or lazy-loaded. Fix: a real `<img>`
  in the HTML, `fetchpriority="high"`, no `loading="lazy"`, a preload when it is set by CSS.
- [url] LCP image too heavy: compare its bytes with its display size; AVIF or WebP with a `srcset`.
- [url] Text LCP held by a web font: `font-display: swap` or `optional`, preload the one font file it needs.
- [url, code] Render held by blocking CSS or scripts in the head.
- [url, code] Slow TTFB: see Server time.

Probes: Next.js `next/image` without `priority` on the hero; Rails or Django templates with the hero as a CSS
background; WordPress themes lazy-loading every image including the first.

## INP: interactions are slow

- [url] Long tasks over 50 ms in the trace after load and on click; attribute each to a script.
- [code] Heavy work in event handlers; large state updates re-rendering whole pages; synchronous storage or layout reads
  in loops.
- [url] Third-party tags running on every click (analytics, chat, A/B tools).

## CLS: things move

- [url] Images, video and iframes without width and height or an aspect ratio.
- [url] Banners, cookie notices or promotions inserted above content after load.
- [url] Web fonts swapping with very different metrics; use `size-adjust` or a matched fallback.

## JavaScript weight

- [url] Bytes of JavaScript per page, compressed and uncompressed. More than about 300 KB compressed on a content page
  is worth a finding; name the largest chunks.
- [code] Client-side code that could run on the server: Next.js components marked `"use client"` high in the tree,
  Nuxt or SvelteKit pages without server rendering, large charting, date or icon libraries imported whole.
- [code] No code splitting for heavy components below the fold or behind a click.

## Caching and delivery

- [url] Request only the response headers of a hashed static asset: expect `Cache-Control: public, max-age=31536000, immutable`.
- [url] HTML caching that fits the page: static or revalidated pages cached at the CDN; personal pages `private`.
- [url] Compression (`br` or `gzip`) on text; HTTP/2 or HTTP/3; no redirect chains on entry URLs.
- [code] Edge or middleware code running on static asset requests.

## Server time

- [url] TTFB per page type; compare a cached and an uncached request.
- [code] Data fetched on every request that could be cached or rendered ahead of time; sequential awaits that could
  run in parallel; N+1 queries; `select *` on wide tables.

## Third parties

- [url] For each third-party origin: bytes, main-thread time, when it loads. Tag managers count with everything they
  inject. Recommend deferring, loading on interaction, or removing; leave the business decision to the owner.

## Hosted platforms

Shopify, WordPress, Webflow and similar: theme weight, number of apps or plugins on the site that inject scripts,
image settings, and the platform's own caching. Code-level fixes may not be available; say which fixes need a theme
change and which need an app removed.
