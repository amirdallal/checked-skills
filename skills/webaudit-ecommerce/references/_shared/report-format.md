<!-- GENERATED from shared/webaudit/report-format.md, suite webaudit 1.0.1. Edit that file, then run python tools/build_catalog.py. -->

# Report format

Every webaudit skill writes its report in this shape, so the `webaudit` master can merge reports without rewriting
them. Rate each finding with the scales in `severity.md` (beside this file).

## A finding

```
### SEC-003 · Order details readable by any signed-in customer
- Severity: P0 · Confidence: confirmed · Effort: S
- Evidence: GET /api/orders/1042 as test customer B returned customer A's order (200, 1.2 KB). Code: src/orders/show.py:14 reads the id and never compares the owner.
- Scope: every order; one route.
- Impact: any customer can read other customers' names, addresses and items by changing a number.
- Fix: load the order with both the id and the signed-in user's id; return 404 when they do not match.
- Verify the fix: repeat the request as customer B; expect 404. Repeat as customer A; expect 200.
- Standard: OWASP ASVS V8 (authorization), CWE-639
- Key: authz/object-ownership/orders
- Related: ADM-007
```

| Field | Required | Rule |
|---|---|---|
| ID | yes | The skill's prefix and a number: `SEC`, `PERF`, `CODE`, `SHOP`, `UX`, `SEO`, `MKT`, `LOAD`, `ADM`. Numbered in report order |
| Title | yes | What is wrong, in plain words. Not the fix |
| Severity, Confidence, Effort | yes | From `severity.md` |
| Evidence | yes | Something a reader can check: a URL and what it returned, a `file:line`, or a measured number with the tool, device and network it was measured on. Never a secret or personal data value: write `[redacted]` |
| Scope | yes | How much is affected: pages, routes, records, share of users |
| Impact | yes | What goes wrong for whom if nothing is done |
| Fix | yes | A specific change. Name the file, setting or page |
| Verify the fix | yes | How to show the fix worked |
| Standard | no | WCAG success criterion, OWASP ASVS chapter, CWE, a search engine's published guideline |
| Key | yes | `area/problem/where`, lower case, from the key rules below. The master uses it to find candidate duplicates |
| Related | no | IDs of findings in this or another report that share a cause |

A skill may add fields of its own after `Standard`. Each skill lists them.

## Key rules

Keys let the master spot findings from different audits that describe one problem. Build them the same way everywhere:

- **area**, from this list only: `authz`, `authn`, `session`, `secrets`, `payments`, `webhooks`, `input`, `files`,
  `headers`, `deps`, `errors`, `logging`, `data`, `tests`, `structure`, `config`, `speed`, `cache`, `catalog`, `cart`,
  `checkout`, `orders`, `stock`, `email`, `subscriptions`, `a11y`, `usability`, `forms`, `crawl`, `index`, `metadata`,
  `schema`, `links`, `message`, `proof`, `cta`, `pricing`, `capture`, `tracking`, `claims`, `capacity`, `resilience`,
  `admin`, `audit-log`.
- **problem**: two or three words naming what is wrong, e.g. `object-ownership`, `signature-unchecked`, `lcp-image`,
  `swallowed-errors`.
- **where**: the route, page type or module, with ids and file extensions removed, e.g. `orders`, `product-page`,
  `pay-webhook`.

Keys are a hint, not proof: two audits may word the same problem differently. The master also compares findings that
share an area and a location.

## The report

```
# <Audit name> report: <site>

- Site and environment: <URL(s)>, <production | staging | preview | local>, audited <date>, code at <commit or "no code">
- Authorization: <who confirmed they may audit this site, in their words>
- Access used: <public pages | test account roles | source code | admin login>
- Not checked, and why: <each area skipped, e.g. "checkout: no test-mode payments available">

## Summary
Three to five sentences: overall state, the one finding that matters most, and what to do first.

## Findings
P0 first, then P1, P2, P3, in the order `severity.md` gives. "None found" under a level is a valid entry.

## What is working
Specific strengths with evidence. No generic praise.

## Questions for the owner
Decisions a human must make before fixing, each with the options.

## Fix order
Groups of findings to fix together, in order, with the total effort of each group.

## Appendix
The tables the skill lists as required, and the raw output of any tool run (trimmed).
```

## Numbers

A number in a finding says how it was measured: tool and version, page, device or emulation, network, and whether
it is lab data (one run on one machine) or field data (real users). Lab numbers are never presented as what users get.
