# Grading, guards and verdict rules

## Claim status

| Status | Means | Needs |
|---|---|---|
| `holds` | The evidence shows it is true as stated. | A pointer to what was read: file and line, run id, URL and date, command and output. |
| `contradicted` | The evidence shows it is false or overstated. | The same kind of pointer, and what is true instead. |
| `unchecked` | No evidence could be reached, or there was not time. | One line on why, and what would check it. |

A claim is `load-bearing` when the decision would fall, or change, if it were false. Mark them before checking, so
the order of checking cannot change which claims count.

## Optimism guards (claims that sound better than they are)

- **Attempt is not outcome.** "12 PRs opened" is not "12 merged"; "merged" is not "deployed"; "deployed" is not
  "working". Check the last step the decision needs, not the first step the report counts.
- **Silence is not success.** No error in the log, no complaint in the channel, an empty failure list: each needs
  a check that the thing ran at all.
- **A sample is not the total.** "Tested on three accounts" says nothing about the other 400. Name the sample.
- **Self-report is not evidence.** The author's summary, an agent's own "done", a green tick the author drew:
  find the record the system itself keeps.
- **Old evidence is not current.** A run from before the last change proves only the version before it. Check the date.
- **Totals hide failures.** "95% passed" with five failures in the payment path is a payment-path finding.
- **Wanting it to be true.** If the reviewer notices it hopes a claim holds, it checks that claim first.

## Negativity guards (objections that sound worse than they are)

- **No consequence, no finding.** Write the consequence for this decision in one sentence. If it is real but
  small (taste, style, a later improvement), the point is an `aside`. If there is none at all, drop the point.
- **Taste is labelled taste.** Naming, style, structure the reviewer would have done differently: `aside`.
- **An alternative is not a defect.** "Plan B would also work" is a finding only if plan A fails a stated need.
- **Risk needs a path.** "This could break" needs how, how likely, and what it costs here. Without those it has
  no consequence, so the rule above drops it.
- **Unknown is not wrong.** A claim the reviewer could not check is `unchecked`, not `contradicted`.
- **Volume is not rigour.** Ten asides do not add up to a `shapes`. Grade each finding on its own, keep at most
  three asides, and fold the rest into one line.
- **Say what holds.** A review that names nothing that held up has probably not looked at the evidence for it.

## Grades

| Grade | Use when | Example |
|---|---|---|
| `stops` | Signing now would be a mistake: a load-bearing claim is false, or the decision would cause harm that is hard to undo. | "Deployed" for all 12, but 3 deploy runs failed; signing would announce features users cannot reach. |
| `shapes` | Signing is right, but only with a change or a condition attached. | The rollout is sound but has no rollback step; sign with "add rollback before day 2". |
| `aside` | True and maybe worth doing, but it would not change the decision. | Two of the PR titles do not follow the naming style. |

A finding that has been fixed and re-checked is marked `fixed` and no longer counts as open.

## Verdict rules

Apply in order; the first rule that matches decides.

1. Any open `stops`, or any load-bearing claim `contradicted` → **Not ready**.
2. Stakes `high` and any load-bearing claim `unchecked` → **Not ready**.
3. Any open `shapes`, or any load-bearing claim `unchecked` → **Sign after fixes**.
4. Otherwise → **Ready to sign**.

Every claim that drives a verdict also has a finding that names it, so the report says what it means for the
decision: a contradicted claim gets a finding of any grade (`stops` if it is load-bearing), and an unchecked
load-bearing claim gets a `stops` or `shapes` finding saying what would check it. At least one claim is
load-bearing. `scripts/verdict.py` checks all of this and recomputes the verdict.

**What would change it** names the smallest piece of evidence or fix that moves the verdict one step, up or down.
"More testing" is not an answer; "a green run of the deploy job for services 4, 7 and 9" is.
