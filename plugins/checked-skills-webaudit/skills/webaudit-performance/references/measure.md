# How to measure

Use the first route that is available. Do not block the audit on installing tools; ask before installing anything.

| Need | Preferred | Fallback |
|---|---|---|
| Field data (real visitors) | The site's own real-user monitoring, if the user shares it | PageSpeed Insights field section (Chrome UX Report), public sites with enough traffic only |
| Lab trace | A browser performance trace (for example the Chrome DevTools MCP's trace and insight tools) | Lighthouse CLI, if installed: `npx --no-install lighthouse <url> --only-categories=performance --form-factor=mobile --output=json`; else the PageSpeed Insights page for public URLs |
| Bytes and requests | The trace's network table | Download size and time to first byte of each resource, read with any HTTP client that does not ask for compression, discarding the body |
| Bundle make-up | The framework's analyzer, if configured (`ANALYZE=true` builds, `source-map-explorer`, `vite-bundle-visualizer`) | Sizes of the built chunks in the build output |

## Recording a number

Every number carries: page URL, tool and version, device or emulation, network profile, date, lab or field, and for
lab numbers the median of three runs. Example:

> LCP 4.1 s (lab, median of 3, Lighthouse 13.0, Moto G Power emulation, Slow 4G, /products/tea-1, 2026-12-14).

## Thresholds

| Metric | Good | Needs improvement | Poor |
|---|---|---|---|
| LCP | 2.5 s or less | up to 4.0 s | over 4.0 s |
| INP | 200 ms or less | up to 500 ms | over 500 ms |
| CLS | 0.1 or less | up to 0.25 | over 0.25 |
| TTFB (guide) | 0.8 s or less | up to 1.8 s | over 1.8 s |

Core Web Vitals are judged at the 75th percentile of field data, split by mobile and desktop. A plain page-load lab
run has no interaction, so it reports no INP; Total Blocking Time and long tasks are a proxy. To measure INP in the lab,
record a trace (or a Lighthouse timespan) while performing the interaction, and report it as lab INP for that one
interaction.

Small sites often have no public field data. Then say so in the report's first line: every number is lab data.

Lighthouse scores move between runs and versions. Report the metrics, not only the score.
