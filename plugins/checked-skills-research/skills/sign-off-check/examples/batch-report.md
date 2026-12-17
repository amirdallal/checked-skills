# Worked example: a batch report that counted attempts

## The artifact

An agent ran a batch of twelve fixes overnight and reported:

> Batch complete. All 12 tickets done: 12 changes merged, 12 deploys run, tests green, no regressions.
> Ready to announce.

## The decision

"Tell customers the 12 fixes in the December batch are live, and close the tickets." The user confirmed this
reading before the review started.

## What the reviewer was given

A fresh subagent got the report, the decision line, the four claims below and read access to the repository and the
deploy history. It did not get the agent's run log or the user's hopes for the batch.

Claims, marked before checking: C1 merged (load-bearing), C2 deployed (load-bearing: the announcement says "live"),
C3 tests pass (not load-bearing: merged changes already passed CI to merge), C4 no regressions (load-bearing),
rewritten into a checkable claim with the report's own words kept as `original`.

## What the guards caught

- **Attempt is not outcome.** "12 deploys run" was true; three of them failed. C2 is contradicted, so F1 is `stops`.
- **Self-report is not evidence.** "No regressions" had no source. The reviewer could not reach the error dashboard,
  so C4 stays `unchecked` rather than being assumed fine or assumed broken: F2 is `shapes`.
- **No consequence, no finding.** The naming-style issue changes nothing about the announcement, so F3 is an
  `aside` and does not move the verdict.

## The report

`python scripts/verdict.py examples/batch-review.json --report` prints:

```markdown
# Sign-off check: Agent batch report: 'all 12 tickets done and live'

**Decision:** Tell customers the 12 fixes in the December batch are live, and close the tickets.
**Verdict:** Not ready
**What would change it:** Green re-runs of deploy runs 4405, 4408 and 4411 plus a clean 24-hour error check make this Ready to sign; announcing only the nine verified fixes after the error check would make that narrower decision Ready to sign today.

## Claims

| # | Claim | Load-bearing | Status | Evidence |
|---|---|---|---|---|
| C1 | All 12 tickets have a merged change. | yes | holds | Merged state of the 12 linked changes in the repository, read 2026-12-14. |
| C2 | All 12 are deployed to production. | yes | contradicted | Deploy runs 4402-4413: 9 succeeded, 3 failed at the migration step (4405, 4408, 4411); the report counted started runs. |
| C3 | Tests pass on every change. | no | holds | CI check on each merged change: green, read 2026-12-14. |
| C4 | No customer-facing errors increased in the 24 hours after the nine deploys. (was: no regressions) | yes | unchecked | No error dashboard was reachable from this session; would need the last 24 hours of production errors. |

## Findings

### Stops
- **F1** (C2) Three of the twelve fixes are not in production; the report counted deploy runs started, not finished. *Consequence:* The announcement would tell customers about three fixes they cannot see, and closing those tickets would hide the failures. *Evidence:* Deploy runs 4405, 4408 and 4411 failed at the migration step.

### Shapes
- **F2** (C4) Nobody has looked at production errors since the nine deploys. *Consequence:* Sign for the nine only after a check of the last 24 hours of errors; otherwise a regression would ship with an announcement. *Evidence:* C4 is unchecked; the report gives no source for 'no regressions'.

### Asides
- **F3** Four change titles do not follow the team's naming style.

## What holds up
All twelve changes are merged with green tests, and the nine deploys that finished did so cleanly.

## How this was reviewed
Round 1 of at most 2, by an independent reviewer. A fresh subagent with the report, the decision line and read access to the repository and deploy history; the production error dashboard was not reachable.
```
