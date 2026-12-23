# E-commerce checks

**[url]** storefront in a browser; **[code]** source code; **[login]** store admin or test customer account.

## Product pages

- [url] Price, currency, tax display and sale price consistent between listing, product page, cart and checkout.
- [url] Variant selection changes price, image, stock state and the item that lands in the cart.
- [url] Out-of-stock and low-stock states shown; add-to-cart disabled or back-in-stock offered.
- [url] Delivery cost and time, returns policy and payment options visible before the cart.
- [url] Price display follows the rules of the markets in the profile (for example, tax-inclusive prices and a
  withdrawal or cooling-off notice in the EU and UK, unit prices where required). Report gaps as questions for the
  owner, not legal verdicts.

## Cart

- [url] Cart survives reload, a new tab and signing in (guest cart merges, no duplicates or losses).
- [url] Quantity limits respect stock; removing an item really removes it.
- [code] Totals, discounts and shipping computed on the server from the catalogue, never trusted from the browser.
- [url] Discount codes: invalid, expired and stacked codes give clear messages.

## Checkout

- [url] Guest checkout available unless there is a reason; account creation optional or after payment.
- [url] Only the fields needed; address lookup or validation; correct field types and autocomplete on mobile.
- [url] Tax and shipping shown before the payment step; the total does not change at the last step without warning.
- [url] Errors (declined card, missing field) say what to do and keep what was typed.
- [url] Pay button disabled after the first click; no double charges from double clicks.

## Payment logic

- [code] The amount is built on the server. With a hosted checkout page, line items come from server-side prices.
- [code] Provider webhooks verify signatures and record each event id before acting.
- [code] Delayed payment methods (bank debits, transfers, some buy-now-pay-later): checkout can complete before the
  money arrives. Orders wait in a pending state, ship only on the provider's success event, and handle a later failure.
- [url, code] Wallets (Apple Pay, Google Pay and similar): offered where the provider supports them; shipping and tax
  recalculated when the wallet returns an address.
- [code] Disputes and chargebacks: the store is told, the order is flagged, and evidence (receipts, delivery proof) can
  be found.
- [code] Fulfilment (order paid, stock, email) runs on the provider's confirmed event, not on the browser reaching a
  success page, which can fail to happen.
- [code] Events that should be handled for the provider in use. For card payments commonly: payment succeeded, payment
  failed, checkout completed or expired, refund created, dispute opened; for subscriptions: subscription created,
  updated and deleted, invoice paid and payment failed. Check the provider's current documentation for names.

## Orders and stock

- [code] One order per payment, even when the event arrives twice or before the checkout request finishes.
- [code] Stock reserved at checkout or decremented in a transaction with a check; two buyers of the last item cannot
  both succeed without an agreed back-order rule.
- [code, login] Refunds from the admin call the provider and update the order and stock; partial refunds supported or
  clearly refused.
- [code] Abandoned checkouts release reserved stock.

## Emails and messages

- [url, code] Confirmation sent once, from an authenticated sending domain, with order number, items, total, address
  and how to get help.
- [code] Failed payment, shipping, refund and subscription renewal messages exist where the flow needs them.
- [code] Marketing consent separate from the order; unsubscribe link in marketing mail only.

## After purchase

- [url] Confirmation page shows the order and what happens next; reload does not create a second order.
- [url, login] Order history, invoices or receipts, cancellation and return routes for customers.

## Hosted platforms

On Shopify, WooCommerce, BigCommerce and similar, the core payment logic belongs to the platform. Focus on theme and
app changes to the cart and checkout, apps on the store that touch orders or stock, notification templates, shipping and
tax settings. Test orders go through a development, staging or duplicate store whose gateway is already in test mode;
never switch a live store's gateway to test mode, because real customers could not pay while it is switched.
