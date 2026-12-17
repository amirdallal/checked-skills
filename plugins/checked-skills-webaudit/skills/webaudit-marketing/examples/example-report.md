# Example: marketing report (trimmed)

Request: "Does our homepage land? We sell bookkeeping to small cafés. Competitors: two local firms and one big
online service. Voice: plain, friendly, expert."

```
# Marketing report: Acme Books

- Site and environment: https://books.example.com, production, audited 2026-12-14, no code
- Authorization: "my business" (the user)
- Access used: public pages; three competitors' home and pricing pages (read once each)
- Not checked: email flows (user to confirm which exist); conversion numbers (none supplied)

## Brief
Audience: owners of small cafés doing their own books. Goal: book a free call. Voice: plain, friendly, expert.

## Summary
The home page never says who it is for: the headline "Numbers that work for you" fits any accountant, and cafés first
appear in the fourth section. The best proof (a café owner's quote with a time saving) sits in the footer. The main
button says "Get started" and leads to a contact form, not a call booking. Lead with cafés, move the quote up, and
make the button say what happens.

## Findings
### MKT-001 · The first screen does not say the service is for cafés
- Severity: P1 · Confidence: confirmed · Effort: XS
- Evidence: home page hero, 390 px phone: headline "Numbers that work for you", subline "Modern bookkeeping for modern
  businesses". The word "café" first appears 2,400 px down.
- Scope: home page; also the landing page for paid search (/start).
- Impact: café owners cannot tell in five seconds that this is for them; all three competitors say who they serve.
- Fix: name the audience and the outcome in the headline, e.g. "Bookkeeping for cafés, done in an hour a month".
- Verify the fix: five-second test with three café owners; each can say who it is for.
- Conversion effect: reduces · Channel: paid search
- Key: message/first-screen/home
```
