# Example: e-commerce report (trimmed)

Request: "Test our checkout end to end on staging.tea.example.com. It's in test mode. Code in ./store."

```
# E-commerce report: Acme Teas

- Site and environment: https://staging.tea.example.com, staging, test mode on, audited 2026-12-14, code at 51e07c3
- Authorization: "our store" (the user)
- Access used: storefront; source code; test-mode payments
- Not checked: scenario 6 (simultaneous last-item purchase): read in code only

## Summary
The happy path works and the confirmation email is good. Two failure paths lose money: an order is created only when
the browser reaches the success page, so a customer who closes the tab after paying gets no order; and stock is
decremented without a check, so the last item can sell twice. Move fulfilment to the provider's confirmed event first.

## Findings
### SHOP-001 · Paid orders are lost when the customer closes the tab before the success page
- Severity: P0 · Confidence: confirmed · Effort: M
- Evidence: test payment completed (provider test card), tab closed before redirect; no order in admin after 10 minutes.
  Code: app/checkout/success/page.tsx:30 creates the order; the webhook handler only logs.
- Scope: every order whose customer does not return to the site.
- Impact: customer charged, no order, no email; support cost and refunds.
- Fix: create the order in the webhook handler on the confirmed payment event; make the success page read it.
- Verify the fix: repeat the test with the tab closed; order appears within a minute, email sent once.
- Money impact: lost order · Customer sees it: yes
- Key: checkout/fulfilment-on-redirect/orders

## Appendix: test records created
| Record | Id | Remove from |
|---|---|---|
| Test order | #T-1043 | store admin, orders |
| Test customer | test+shop1@example.com | store admin, customers |
```
