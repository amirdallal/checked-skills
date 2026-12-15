# Worked example: merging three member reports

A fictional shop. The input is the request and three member reports (trimmed to the findings that merge); the output
is the master report the skill writes.

## Input

> Run security, e-commerce and code quality on shop.example.com (staging). I own it. Code is in ./shop.

Member findings received:

- `SEC-002` P1, likely: webhook handler at `app/api/pay/webhook/route.ts:22` processes events without checking the
  signature. Key `payments/webhook-signature/pay-webhook`.
- `SHOP-004` P1, confirmed: a declined test card leaves the order "pending" for ever and no email is sent. Evidence:
  staging order 1007 after the provider's published decline test card. Key `checkout/failed-payment-state/orders`.
- `SHOP-006` P0, likely: the same webhook event replayed creates a second order. Key `payments/webhook-idempotency/pay-webhook`.
- `CODE-002` P2, confirmed: 14 empty `catch {}` blocks, 5 of them in `lib/payments/`. Key `errors/swallowed-errors/payments`.
- `CODE-005` P1, likely: webhook signature not verified, `app/api/pay/webhook/route.ts:22`. Key `payments/webhook-signature/pay-webhook`.

## Output

```
# Web audit: shop.example.com

- Site and environment: https://staging.shop.example.com, staging, audited 2026-12-14, code at 4f2c9e1
- Authorization: "I own it" (the user, in the request)
- Members run: webaudit-security, webaudit-ecommerce, webaudit-code-quality
- Members not run: the other six: not chosen
- Not checked: live-mode payments (test mode only, as the rules require)
- Totals: P0 1 · P1 2 · P2 1 (after merging 5 member findings into 4)

## Summary
Payments are the weak point. The payment webhook trusts any caller and creates duplicate orders when an event is
replayed, so a forged or repeated event can create unpaid orders. Failed payments leave orders stuck with no message
to the customer. All three trace back to one handler and to errors being swallowed in the payment code. Fix the
webhook first (about half a day), then the failure path.

## Themes
### T1 · The payment webhook trusts its input and hides its failures
- Findings: W-P0-001, W-P1-001, W-P1-002, W-P2-001
- Fix the cause: verify the signature, record each event id before acting on it, and let errors reach the logs.

## Findings
### W-P0-001 · A replayed payment event creates a second order
- Severity: P0 · Confidence: likely · Effort: S
- Sources: SHOP-006
- ...
- Theme: T1

### W-P1-001 · Webhook accepts unsigned events
- Severity: P1 · Confidence: likely · Effort: XS
- Sources: SEC-002, CODE-005
- Evidence: app/api/pay/webhook/route.ts:22 parses the body and never calls the provider's signature check.
- ...
- Theme: T1

### W-P1-002 · Declined payments leave orders pending with no customer message
- Sources: SHOP-004
- ...

### W-P2-001 · Errors swallowed in payment code
- Sources: CODE-002
- ...

## Fix plan
| Batch | Findings | Why together | Effort |
|---|---|---|---|
| 1 | W-P1-001, W-P0-001 | Same handler, same pull request | S |
| 2 | W-P1-002, W-P2-001 | Failure path of the same flow | M |
```

Note the merge: `SEC-002` and `CODE-005` share a key, so they became one finding crediting both. The P0 sorts first
even though batch 1 starts with the P1, because the signature check is the smaller change in the same file.
