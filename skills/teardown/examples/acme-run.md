# Worked example (fictional)

Every company, product, URL and number here is made up, to show the shape of a run. A real quick run has 5-8 ideas;
this one is trimmed to four for length. To try the script on it, copy the `ledger/` folder somewhere else first and
run the script on the copy, so nothing is written inside the skill.

## Input

> teardown Globex Invoicing for us. Public sources only, quick scan. Profile attached.

The user attached a filled-in copy of `assets/product.example.md` (product key `acme-books`, rule "never moves the
customer's money", code repository `../acme-books`, decisions in `docs/decisions/`).

Interview: the user answered access and depth. Lenses were not given, so the memo header says
"Lenses: onboarding, home, pricing (assumed, confirm)".

## What the skill did

1. Found one earlier run in `teardowns/ledger/runs/`, on a different company: [Initech Billing, a month
   earlier](ledger/runs/initech-billing-2026-11-03.json). No earlier Globex run, so no delta.
2. Searched `../acme-books` for import, checklist and card-payment features before writing any gap. Example memo
   line: "acme-books today: no import of past invoices (searched `import`, `csv` in `app/`: no matches outside
   tests)."
3. Read Globex's pricing page, help centre and three review sites; every claim marked claimed or observed, with the
   date read.
4. Saw that Globex's import at signup is the pattern Initech already showed, so reused its `patternKey`,
   `import-history-at-signup`.
5. Found a conflict: card payments contradict decision D-007 ("never moves the customer's money"). The idea kept its
   score, carries the flag `conflict:D-007`, and became question 2.
6. Wrote [the run file](ledger/runs/globex-invoicing-2026-12-01.json) and ran
   `python3 <skill folder>/scripts/ledger.py teardowns/ledger`.

## Output: the ranked table in LEDGER.md

| tier | priority | id | idea | company | value | effort | conf. | status | seen also at | flags |
|---|---|---|---|---|---|---|---|---|---|---|
| top | 30 | globex-invoicing-01 | Import last year's invoices from a spreadsheet during signup | Globex Invoicing | 5 | M | 3 | proposed | Initech Billing | - |
| top | 30 | initech-billing-01 | Bring in past invoices from the old tool at signup | Initech Billing | 5 | M | 3 | proposed | Globex Invoicing | - |
| top | 24 | globex-invoicing-02 | A setup checklist on the empty home screen | Globex Invoicing | 4 | S | 2 | proposed | - | - |
| later | 4 | globex-invoicing-03 | Pay invoices by card from the invoice link | Globex Invoicing | 4 | L | 1 | proposed | - | money, conflict:D-007 |
| rejected | 6 | globex-invoicing-04 | Annual plan discount shown on the trial-end screen | Globex Invoicing | 2 | S | 1 | rejected | - | - |

The import idea was scored confidence 1 in each run (vendor claims only). Because two companies share its
`patternKey`, the script raised it to 3, and it now ranks first instead of below the checklist.

## Output: the chat report

- **Top for acme-books:** import past invoices at signup (30; seen at Globex and Initech); setup checklist on the
  empty home screen (24).
- **Questions:** 1. Lenses were assumed: **keep onboarding, home, pricing** / add workflows / add AI.
  2. Card payments conflict with D-007: **keep the rule, drop the idea** / revisit the rule as its own decision.
- **Paths:** `teardowns/globex-invoicing-2026-12-01/memo.md`, `teardowns/ledger/LEDGER.md`.
- **Not checked:** the signup flow hands-on (public sources only); enterprise pricing (sales call only).
