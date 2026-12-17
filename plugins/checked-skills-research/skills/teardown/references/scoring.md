# Scoring rubric

One rubric for every run, so scores compare across companies and months. Score each idea **once per product in
scope**. If the pattern does not apply to a product, set that product to `null` (does not apply), not to a low score.

## Value (1-5): the problem it solves for that product's customer

| Value | Means |
|---|---|
| 5 | Removes a blocker to buying, starting or staying. Customers leave or never start without it. |
| 4 | A pain the customer feels every week in a daily workflow, or a clear revenue or pricing lever. |
| 3 | A real improvement to a common flow, or a meaningful gain in trust. |
| 2 | Polish, or a niche flow. Nice, but nobody asks for it. |
| 1 | Marginal. Kept so the ledger records it was considered. |

## Effort (S / M / L)

Translate to the product's own unit of work (a ticket, a sprint) in the profile; the weights stay the same.

| Effort | Means | Weight |
|---|---|---|
| S | One small change: no data-model change, no new screen. | 3 |
| M | A few changes, or a data-model change, or one new screen. | 2 |
| L | A project: new data model, a new integration, or several screens. | 1 |

## Confidence (1-3): how sure the evidence is that the pattern works

| Confidence | Means |
|---|---|
| 1 | Claimed only: vendor marketing or a help page. |
| 2 | Observed: seen in a trial account, or reported by independent reviews. |
| 3 | Seen at two or more companies in the ledger, or observed and asked for by the product's own customers. |

The script sets confidence to 3 by itself when two rows from different companies share a `patternKey`, so give the
same pattern the same key in every run.

## Priority and tier

`priority = value x effort weight x confidence` (1 to 45). A pattern seen at several companies therefore outranks
the same idea seen once. Rank by priority, then value.

- **Top:** priority 20 or more.
- **Next:** 10 to 19.
- **Later:** 9 or less.
- **Rejected:** the research's own call, with a one-line reason (`status: "rejected"`).
- **Declined:** the user said no (`status: "declined"`). Kept so a later run does not propose it again.

The script sets the tier from these numbers. An idea that moves money or needs an integration the product does not
have stays in its tier and carries a flag; the memo says what would have to be true first.

## Flags (they never change the score)

- `conflict:<decision id>`: contradicts a recorded decision. It becomes a question for the user, and the memo names
  the decision.
- `money`: touches charges, refunds, payouts or price calculation.
- `permissions`: touches who can see or change whose data.
- `ai-output`: an AI output would face a customer or set a number.
- `needs-account`: checking it hands-on needs an account the user has not created.
- `rule:<name>`: would bend one of the product's own rules from the profile. Only when the user said the rules are
  open to challenge, and only as a question.

## Status (per product)

`proposed` -> `accepted` / `declined` / `deferred` -> `planned` (`ref`: the ticket) -> `shipped` (`ref`: the
release). `rejected` is the research's own call. Only the user moves an idea out of `proposed`.

## Anti-patterns (score again if any apply)

- Rating an idea high because the company is famous, not because the user's customer has the problem.
- Scoring confidence 2 from a single glowing review.
- Two ideas that are the same pattern split to fill the list.
- A "gap" with no search behind it.
