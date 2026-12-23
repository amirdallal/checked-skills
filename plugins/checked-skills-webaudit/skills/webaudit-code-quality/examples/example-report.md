# Example: code quality report (trimmed)

Request: "We're about to hand this codebase to a new developer. Where is the tech debt that will bite? Repo is ./app."

```
# Code quality report: Acme Rentals

- Site and environment: no URL; code only, audited 2026-12-14, code at c03aa71
- Authorization: "our own app" (the user)
- Access used: source code
- Not checked: tests needing the staging database (no credentials offered)

## Summary
Types and lint are clean, but errors are routinely swallowed: 23 empty catch blocks, 7 of them in payment and booking
code, and the database client's error result is ignored in 41 places. Payment amount calculation has no tests. Start
with the payment module: surface its errors and add tests for the price calculation (about a day).

## Findings
### CODE-001 · Payment and booking errors are swallowed
- Severity: P1 · Confidence: confirmed · Effort: M
- Evidence: 23 empty catch blocks (list in appendix), 7 under src/payments and src/bookings, e.g.
  src/payments/charge.ts:88 catches the provider error and returns null; the caller treats null as "no charge needed".
- Scope: 7 risk-path sites, 16 elsewhere.
- Impact: a failed charge can confirm a booking without payment, and nobody is told.
- Fix: rethrow or return a typed failure; report to error monitoring; let the caller show the customer a retry.
- Verify the fix: unit test charge() with a provider error; expect a failure result, not null.
- Risk kind: now
- Key: errors/swallowed-errors/payments

## Appendix: checks run
| Command | Exit | Result |
|---|---|---|
| the project's `typecheck` script | 0 | 0 errors |
| the project's `lint` script | 0 | 0 errors, 12 warnings |
| the project's `test` script | 0 | 84 passed, 3 skipped (no reason given) |
```
