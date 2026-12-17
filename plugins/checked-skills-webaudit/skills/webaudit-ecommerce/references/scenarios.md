# Failure scenarios

Run each in test mode where the access allows, or trace it in code. Record what actually happens, or why it was not
run. Use the payment provider's published test card numbers for declines and extra authentication; look them up in the
provider's current testing documentation rather than from memory.

| # | Scenario | What good looks like |
|---|---|---|
| 1 | Card declined | Clear message, cart and details kept, retry works, no order marked paid |
| 2 | Extra authentication required (3-D Secure) | Challenge shown; success and failure both handled |
| 3 | Customer closes the tab after paying, before the success page | Order still created from the provider's event; email sent |
| 4 | Provider event arrives twice | One order, one email, stock moved once |
| 5 | Provider event arrives before the checkout request finishes | No duplicate or orphan order |
| 6 | Last item bought by two customers at once | One succeeds; the other is told before paying, or a back-order rule applies |
| 7 | Price changes while an item sits in a cart | Customer pays the price shown at checkout, or is told it changed |
| 8 | Refund issued from the admin | Provider refund, order status, stock and customer email all updated |
| 9 | Subscription renewal fails | Customer told, retries scheduled, access follows the store's rule |
| 10 | Subscription cancelled | Access ends when it should; no further charges |
| 11 | Email provider down during an order | Order still completes; email retried or flagged |
| 12 | Delayed payment method fails days later | Order moves from pending to failed; nothing shipped; customer told |
| 13 | Customer disputes a charge | Order flagged; store notified; evidence findable |

Scenarios 4 to 6 are rarely safe to force on a shared environment. Read the code for them unless the user offers a
local or disposable environment and a way to replay events (for example the provider's CLI in test mode).
