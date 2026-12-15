# Master report layout

```
# Web audit: <site>

- Site and environment: <URL(s)>, <environment>, audited <date>, code at <commit or "no code">
- Authorization: <who confirmed, in their words>
- Members run: <list>
- Members not run: <member: reason, for each>
- Not checked: <areas members could not cover, and why>
- Totals: P0 <n> · P1 <n> · P2 <n> · P3 <n> (after merging <m> member findings into <n>)

## Summary
Five to seven sentences: overall state, the biggest risks, what is strong, and what to do in the next two weeks.

## Themes
### T1 · <the cause, in plain words>
- Findings: W-P0-001, W-P1-004, W-P2-002
- Fix the cause: <one change that addresses all of them>

## Findings
### W-P0-001 · <title>
- Severity: P0 · Confidence: confirmed · Effort: S
- Sources: SEC-003, ADM-007
- Evidence: ...
- Scope: ...
- Impact: ...
- Fix: ...
- Verify the fix: ...
- Standard: ...
- Theme: T1

(P0, then P1, P2, P3. Same fields as the shared report format, plus Sources and Theme.)

## What is working
## Questions for the owner
## Fix plan
| Batch | Findings | Why together | Effort |
|---|---|---|---|

## Member reports
Each member's full report, unchanged, or a link to the file it was written to.
```
