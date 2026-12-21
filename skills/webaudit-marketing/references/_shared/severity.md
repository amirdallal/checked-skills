<!-- GENERATED from shared/webaudit/severity.md, suite webaudit 1.0.1. Edit that file, then run python tools/build_catalog.py. -->

# Severity, effort and confidence

Every webaudit skill rates findings on these scales, so a P1 from one audit means the same as a P1 from another.

## Severity

Rate by what happens to people (customers, staff, the business) if nothing is done, not by how hard the fix is.

| Level | Name | Means | Typical examples |
|---|---|---|---|
| P0 | Critical | Harm is happening now or one step away: data exposed, money lost, the site or its main task broken, a legal duty clearly missed | Anyone can read another customer's order; checkout charges the wrong amount; the production site sends `noindex` |
| P1 | High | Real harm to many users or to revenue, but not immediate or not total | No rate limit on sign-in; the main call to action fails on mobile; a key page fails WCAG AA contrast |
| P2 | Medium | Becomes a problem with growth, or hurts some users some of the time | Unpaginated admin tables; missing structured data; duplicate code paths for one rule |
| P3 | Low | Polish and hygiene | Inconsistent button labels; a stale TODO; an image a few kilobytes too big |

Raise one level when the finding touches payments, personal data, or the site's single most important task.
Lower one level when the exposure needs an unlikely precondition the report names.
Never rate above P2 a finding whose confidence is `needs-check`.

## Effort

| Label | Means |
|---|---|
| XS | Under 30 minutes, one file or one setting |
| S | Up to 2 hours, self-contained |
| M | Up to a day, touches several files or one integration |
| L | Several days, real feature work |
| XL | More than a week, or a change of architecture or vendor |

## Confidence

| Label | Means |
|---|---|
| confirmed | Seen directly: reproduced in a browser or with a request, measured, or read in code that is certainly reached |
| likely | Read in code or configuration, not exercised |
| needs-check | Suspected from indirect signs. Says what would confirm it |

## Ordering

Within a report, order by severity, then confidence (confirmed first), then effort (smaller first). A P1 that takes
ten minutes comes before a P1 that takes a week.
