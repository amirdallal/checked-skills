# Example: security report (trimmed)

Request: "Security audit of our booking site before launch. Code is in ./site, staging is staging.example.com, I own
both. Test accounts: two customers and one 'front desk' staff login."

```
# Security report: Acme Bookings

- Site and environment: https://staging.example.com, staging, audited 2026-12-14, code at 9b1d2aa
- Authorization: "I own both" (the user)
- Access used: source code; customer test accounts A and B; front-desk staff account
- Not checked: production headers (staging only); TLS of the production host

## Summary
One finding blocks launch: any signed-in customer can read another customer's booking by changing the number in
the URL. Secrets are handled well and the dependency audit is clean of reachable high items. Fix the booking lookup
first (under an hour), then add a rate limit to sign-in.

## Findings
### SEC-001 · Any customer can read another customer's booking
- Severity: P0 · Confidence: confirmed · Effort: XS
- Evidence: GET /api/bookings/311 as customer B returned customer A's booking (200). Code: src/routes/bookings.ts:48
  calls findById() with the id from the URL and no owner filter.
- Scope: all bookings; one route.
- Impact: names, phone numbers and appointment times of every customer are readable by any account holder.
- Fix: query by the booking id and the signed-in user's id together; return 404 when nothing matches.
- Verify the fix: repeat as customer B, expect 404; as customer A, expect 200.
- Attack: sign up, open your own booking, change the id in the URL.
- Standard: OWASP ASVS V8, CWE-639
- Key: authz/object-ownership/bookings

### SEC-002 · No rate limit on sign-in or password reset
- Severity: P1 · Confidence: likely · Effort: S
- Evidence: src/routes/auth.ts:12-40 has no limiter; no proxy rule found in deploy config. Not tested live, per the rules.
- ...

## What is working
- No secrets in the repository or its history; browser-exposed variables hold only the public site URL.
- Webhook from the payment provider verifies its signature (src/routes/webhooks.ts:9).

## Appendix: attack surface
| Route | Who may call | Reads or changes | Check found |
|---|---|---|---|
| GET /api/bookings/:id | signed-in customer | one booking | auth only, no owner check (SEC-001) |
| POST /api/webhooks/pay | payment provider | booking status | signature verified |
```
