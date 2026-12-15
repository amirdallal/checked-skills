# Example: admin report (trimmed)

Request: "Check our shop admin. Roles: owner, finance, support, warehouse. Support should never refund. Code in
./store, test accounts for each role on staging."

```
# Admin report: Acme Teas

- Site and environment: https://staging.tea.example.com/admin, staging, audited 2026-12-14, code at 51e07c3
- Authorization: "our shop" (the user)
- Access used: source code; one test account per role (staging)
- Not checked: production role assignments (staging only)

## Summary
The menu hides refunds from support, but the server lets support refund any order, and the action is not logged.
Warehouse staff can see customers' phone numbers and emails on the packing screen, which they do not need. Role
changes and invitations are sound. Add the server-side refund check first; it is one line.

## Findings
### ADM-001 · Support can refund orders through the API
- Severity: P0 · Confidence: confirmed · Effort: XS
- Evidence: as the support test account, POST /admin/api/orders/T-1043/refund returned 200 and refunded the test-mode
  payment. Code: app/admin/api/orders/[id]/refund/route.ts:9 checks sign-in but not the refund permission.
- Scope: all orders.
- Impact: any support agent can send money back to any customer, with no record.
- Fix: require the refund permission on the server; write an audit log entry with before and after status.
- Verify the fix: repeat as support, expect 403; as finance, expect 200 and a log entry.
- Roles affected: support, warehouse (any signed-in staff) · Operator impact: none (neither role should refund)
- Key: admin/refund-ungated/orders
- Related: ADM-004 (refunds not in audit log)

## Appendix: permission matrix (excerpt)
| Action | Intended roles | Actual (server) | Confirmed | Finding |
|---|---|---|---|---|
| Refund order | owner, finance | owner, finance, support, warehouse | yes | ADM-001 |
| Change roles | owner | owner | yes | none |

## Appendix: test records created
| Record | Id | Remove from |
|---|---|---|
| Test-mode refund | on order T-1043 | payment provider test dashboard |
```
