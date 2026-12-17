# Example: performance report (trimmed)

Request: "Our product pages feel slow on phones. Site is tea.example.com, production. Code is in ./store."

```
# Performance report: Acme Teas

- Site and environment: https://tea.example.com, production, audited 2026-12-14, code at 51e07c3
- Authorization: "it's our shop" (the user)
- Access used: public pages; source code
- Not checked: checkout pages (behind a cart; not in the agreed page list)

## Summary
Product pages fail LCP for real mobile visitors (field p75 3.9 s). The product photo is lazy-loaded and 1.8 MB, and a
chat widget blocks the main thread for 600 ms during load. Fixing the photo alone should bring lab LCP from 4.4 s to
about 2.3 s.

## Findings
### PERF-001 · Product photo is lazy-loaded and four times larger than shown
- Severity: P1 · Confidence: confirmed · Effort: XS
- Evidence: lab LCP 4.4 s (median of 3, Lighthouse 13.0, mobile emulation, Slow 4G, /products/sencha, 2026-12-14);
  LCP element img.product-hero, 1.8 MB JPEG shown at 390 px wide; components/ProductHero.tsx:21 sets loading="lazy".
  Field LCP p75 3.9 s (PageSpeed Insights, Chrome UX Report, phone, 28-day window).
- Scope: all 140 product pages.
- Impact: most mobile visitors wait about 4 seconds to see the product.
- Fix: remove loading="lazy", add priority (fetchpriority high), serve AVIF or WebP at 1x and 2x of display width.
- Verify the fix: re-run the three lab runs; expect LCP under 2.5 s; check field data after 28 days.
- Metric: LCP
- Expected gain: about 2.1 s of resource load time (trace: 1.8 MB at the Slow 4G profile; resized AVIF about 90 KB).
- Key: speed/lcp-image/product-page

## Appendix: pages
| Page | Field LCP | Field INP | Field CLS | Lab LCP | Lab TBT | Lab CLS |
|---|---|---|---|---|---|---|
| / | 2.1 s | 140 ms | 0.02 | 2.6 s | 210 ms | 0.01 |
| /products/sencha | 3.9 s | 230 ms | 0.08 | 4.4 s | 640 ms | 0.11 |
```
