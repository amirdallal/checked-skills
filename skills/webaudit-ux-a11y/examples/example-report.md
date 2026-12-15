# Example: UX and accessibility report (trimmed)

Request: "Is our booking site accessible? Journeys: find a class, book it, sign up. https://yoga.example.com, production."

```
# UX and accessibility report: Acme Yoga

- Site and environment: https://yoga.example.com, production, audited 2026-12-14, no code
- Authorization: "our site" (the user)
- Access used: public pages; booking form filled but not submitted (production)
- Not checked: the signed-in account area (no test account); screen reader in use (accessibility tree only)

## Summary
Keyboard users cannot book: the time-slot picker is a set of clickable divs that never take focus. The sign-up form
uses placeholders as labels and announces no errors. Contrast and structure are mostly good. Fix the slot picker
first; it blocks the site's main task for everyone without a mouse.

## Findings
### UX-001 · Time slots cannot be chosen with a keyboard
- Severity: P0 · Confidence: confirmed · Effort: S
- Evidence: /classes/flow-basics: Tab moves from "Back" to "Continue", skipping all 12 slots; accessibility tree shows
  them as generic elements with no role or name. axe 4.10 (browser extension): no violation reported for them.
- Scope: every class page; the booking journey.
- Impact: keyboard and screen-reader users cannot book at all.
- Fix: render each slot as a radio input in a fieldset with a legend, or as buttons with aria-pressed.
- Verify the fix: book with the keyboard only; screen reader announces "10:00, radio button, 3 of 12".
- WCAG: 2.1.1 Keyboard (A), 4.1.2 Name, Role, Value (A)
- Who is affected: keyboard, screen reader
- Key: a11y/keyboard-unreachable/slot-picker

## Appendix: keyboard order, booking journey
1. Skip link (works) 2. Logo 3. Classes 4. Prices 5. Back 6. Continue (slots skipped) 7. Footer links
```
