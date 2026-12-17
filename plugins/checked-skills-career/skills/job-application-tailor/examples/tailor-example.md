# Example: one CV, one post

Everything here is fictional.

## Input

**Job post (excerpt):** Senior Product Manager, Billing · Example Corp. You have 5+ years in B2B product management,
experience with pricing and packaging, and you work closely with finance. SQL a plus. Healthcare experience a bonus.

**CV (excerpt):**

> Product Manager, Acme Analytics (analytics software for retailers), 2019-2025
> - Worked on the plan change in 2024
> - Managed the reporting roadmap
> - Helped finance with invoicing issues

The skill asks four questions. The candidate answers:

1. The 2024 plan change: "I owned it end to end. We replaced three plans with two and moved 3,000 business accounts
   onto them. Churn in the following quarter was under 2%."
2. Pricing: "I set the new plan prices with the CFO." So pricing and packaging is direct, from the candidate's own
   words, and the customers were businesses (B2B).
3. SQL: "I wrote SQL weekly for usage reports."
4. Healthcare: "None. Leave it out."

## Output: requirement-to-evidence map

| Requirement | Weight | Evidence | Match |
|---|---|---|---|
| 5+ years B2B product | must | Product Manager 2019-2025 (at least 5 years, from the dates); retail businesses as customers (CV) | direct |
| Pricing and packaging | must | 2024 plan change (CV); set prices with the CFO, three plans to two (answers 1-2) | direct |
| Works closely with finance | must | "Helped finance with invoicing issues" (CV); prices set with the CFO (answer 2) | transferable |
| SQL | nice | Weekly usage reports (answer 3) | direct |
| Healthcare | nice | none | gap: left out (candidate's choice) |

Fit: all three must-haves supported. Worth applying.

## Output: change table (excerpt)

| Section | Original | Revised | Why |
|---|---|---|---|
| Experience | Worked on the plan change in 2024 | Owned the 2024 pricing and packaging change: set prices with the CFO, cut three plans to two, and moved 3,000 business accounts with under 2% churn the next quarter | The post's second must-have; every figure from answers 1-2 |
| Experience | Helped finance with invoicing issues | Worked with finance to resolve invoicing issues | Uses the post's "work closely with finance"; the candidate did not say they led it, so "worked with", not "led" |
| Skills | (none) | SQL (weekly usage reporting) | Answer 3 |
| Experience | Managed the reporting roadmap | (moved below the billing bullets) | Less relevant to billing |

## Output: what it did not do

- It did not write "led a cross-functional billing team": nothing supports it.
- It did not add "healthcare" or "HIPAA" to the skills, although the post mentions healthcare.
- It did not put a figure on the invoicing work: the candidate gave none.

Trace check run on the CV, the letter and these notes: every title, date and number appears in the CV or the
candidate's answers, or follows from the dates.
