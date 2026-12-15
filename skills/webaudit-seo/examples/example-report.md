# Example: SEO report (trimmed)

Request: "Why aren't our product pages showing in Google? Site is tea.example.com."

```
# SEO report: Acme Teas

- Site and environment: https://tea.example.com, production, audited 2026-12-14, no code
- Authorization: "our shop" (the user)
- Access used: public pages; 3 URLs sampled per page type (18 in all); no search console export
- Not checked: actual index coverage (no search console export; findings on indexing are `likely`)

## Summary
Every product page points its canonical at the home page, which tells search engines not to index them. The sitemap
also lists 212 preview-host URLs. Titles and structured data are otherwise good. Fix the canonical template first;
it is one line and it affects all 140 products.

## Findings
### SEO-001 · Product pages declare the home page as their canonical
- Severity: P0 · Confidence: confirmed · Effort: XS
- Evidence: https://tea.example.com/products/sencha returns 200 with
  <link rel="canonical" href="https://tea.example.com/">; same on all 6 sampled product URLs.
- Scope: all product pages (140 in the sitemap).
- Impact: search engines treat product pages as duplicates of the home page and leave them out of results.
- Fix: set each product page's canonical to its own absolute URL in the product template.
- Verify the fix: fetch three product URLs; canonical equals the URL; request indexing of one in the search console.
- Search impact: indexing · Page type: product
- Standard: search engine documentation on canonical URLs
- Key: index/canonical-wrong/product-page

## Appendix: sampled URLs
| URL | Status | Robots | Canonical | Title | H1 | Structured data |
|---|---|---|---|---|---|---|
| / | 200 | index | self | Acme Teas: loose-leaf tea | Loose-leaf tea, shipped fresh | Organization, WebSite |
| /products/sencha | 200 | index | / (wrong) | Sencha, 100 g · Acme Teas | Sencha | Product, BreadcrumbList |
```
