# Example: load and resilience report (trimmed)

Request: "We email 20,000 people about a sale on Friday. Will the shop hold? Code is in ./store. No load test, just
tell me what breaks."

```
# Load and resilience report: Acme Teas

- Site and environment: code only, audited 2026-12-14, code at 51e07c3
- Authorization: "our shop" (the user)
- Access used: source code; profile (traffic and plan limits)
- Not checked: load test (not requested); CDN hit ratio (no access)

## Summary
At the expected peak (about 3,000 visitors in the first 10 minutes, roughly 60 data requests a second), the database
connection limit is reached first: every product request opens its own connection, and the plan allows 60. Stock is
decremented without a check, so the sale items can oversell. Use the pooled connection string and a conditional stock
update before Friday; both are small changes.

## Findings
### LOAD-001 · Each request opens its own database connection
- Severity: P0 · Confidence: likely · Effort: XS
- Evidence: lib/db.ts:4 creates a client inside getProducts(); called once per product request.
  Limit: 60 direct connections (profile plan_limits, the user's plan page, read 2026-12-14).
  Peak: 3,000 visitors in 10 min = 5 visitors/s x 3 pages x 4 data requests = 60 data requests/s.
  Open connections: 60 req/s x 1.1 s average (staging logs the user shared) = about 66, above the limit of 60.
- Scope: every catalogue and product page.
- Impact: at the sale's peak, new requests fail with connection errors; customers see an error page.
- Fix: create the client once per process and use the provider's pooled connection string.
- Verify the fix: count connections during a short local test; expect a fixed pool size.
- Failure mode: errors · Bites at: about 55 data requests a second (60 / 1.1 s)
- Key: capacity/db-connections/catalog

## Appendix: limits
| Resource | Limit | Source and date | Per request | Traffic at the limit |
|---|---|---|---|---|
| Database connections | 60 | plan page, 2026-12-14 | 1 per request, held 1.1 s | about 55 req/s |
| Email API | 10 sends/s | provider docs, 2026-12-14 | 1 per order | 10 orders/s |
```
